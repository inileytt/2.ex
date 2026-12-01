
const fs = require('fs');
const readline = require('readline');

const [input = 'ips.txt', output = 'sorted.txt'] = process.argv.slice(2);
const SIZE = 2 ** 29;                       // մեկ խմբի IP-ների քանակը
const bitmap = new Uint8Array(SIZE / 8);    // 64 ՄԲ
const out = fs.openSync(output, 'w');

async function main() {
  for (let b = 0; b < 8; b++) {             // 8 խումբ, ամեն մեկի համար ֆայլը կարդում ենք նորից
    bitmap.fill(0);

    const rl = readline.createInterface({ input: fs.createReadStream(input) });
    for await (const line of rl) {
      const p = line.split('.');
      if (p.length !== 4 || (p[0] >>> 5) !== b) continue;  // այս խմբից չէ
      const n = ((p[0] & 31) << 24) | (p[1] << 16) | (p[2] << 8) | p[3]; // դիրքը խմբում
      bitmap[n >>> 3] |= 1 << (n & 7);      // նշում ենք «կա»
    }

    let buf = '';
    for (let i = 0; i < bitmap.length; i++) {
      if (!bitmap[i]) continue;
      for (let k = 0; k < 8; k++) {
        if (bitmap[i] & (1 << k)) {
          const n = b * SIZE + i * 8 + k;
          buf += `${n >>> 24}.${(n >>> 16) & 255}.${(n >>> 8) & 255}.${n & 255}\n`;
        }
      }
      if (buf.length > 65536) { fs.writeSync(out, buf); buf = ''; }
    }
    fs.writeSync(out, buf);
  }
  fs.closeSync(out);
}

main();
