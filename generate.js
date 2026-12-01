
const fs = require('fs');

const COUNT = Number(process.argv[2] || 4_000_000_000);
const CHUNK = 10_000;
const out = fs.createWriteStream('ips.txt');

// Պատահական թվեր (կենտ բազմապատկիչներ) — ամեն գործարկման ժամանակ տարբեր,
// որպեսզի ամեն անգամ այլ հերթականություն ստացվի
const rnd32 = () => (Math.random() * 2 ** 32) >>> 0;
const A = rnd32() | 1;   // կենտ
const B = rnd32() | 1;   // կենտ
const C = rnd32();

// i -> IP թիվ: ամեն քայլ փոխադարձ միարժեք է (bijection),
// այսինքն տարբեր i-երը միշտ տալիս են տարբեր արդյունք
function mix(i) {
  let x = (Math.imul(i, A) + C) >>> 0;  // (A*i + C) mod 2^32
  x ^= x >>> 16;                        // խառնում ենք բիթերը
  x = Math.imul(x, B) >>> 0;
  x ^= x >>> 13;
  return x >>> 0;
}

function intToIp(n) {
  return `${n >>> 24}.${(n >>> 16) & 255}.${(n >>> 8) & 255}.${n & 255}`;
}

let i = 0;
function write() {
  let ok = true;
  while (i < COUNT && ok) {
    let buf = '';
    for (let k = 0; k < CHUNK && i < COUNT; k++, i++) {
      buf += intToIp(mix(i)) + '\n';
    }
    ok = out.write(buf);
    if (i % 100_000_000 === 0) console.log(`Գրված է ${i} / ${COUNT}`);
  }
  if (i < COUNT) out.once('drain', write);
  else out.end(() => console.log(`Պատրաստ է՝ ips.txt (${COUNT} եզակի IP)`));
}
write();
