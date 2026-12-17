# Kiểm tra độ ổn định, tính xác định và chi phí mô phỏng

> **Trọng tâm bài học:** xây dựng bằng chứng riêng cho độ ổn định, tính xác định và chi phí của một mô phỏng trò chơi, thay vì đánh giá bằng hình ảnh hoặc FPS trung bình. **Nguyên tắc cốt lõi:** chốt mô hình, miền đầu vào và tiêu chí đạt trước khi chạy; chỉ tối ưu sau khi kiểm tra tính đúng, phát lại và khôi phục đều đạt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ổn định số, độ chính xác và tính đúng của luật chơi.
- Viết hợp đồng kiểm thử cho một cảnh vật lý, gồm cấu hình, thời gian mô phỏng, giới hạn và cách so sánh kết quả.
- Kiểm tra phát lại, lưu/khôi phục trạng thái và tìm tick đầu tiên bị lệch.
- Đo chi phí mỗi tick bằng nhiều mẫu, phân biệt phân vị thời gian từng tick với phân vị trung bình theo lô.
- Giải thích vì sao giảm chi phí bằng cách tăng bước thời gian có thể làm hỏng cả chất lượng lẫn khả năng phát lại.
- Chuyển một phép đo nhỏ sang kế hoạch kiểm chứng trên thiết bị và engine mục tiêu mà không suy rộng quá mức.

Một mô phỏng chạy đẹp trong vài giây chưa chắc đủ tin cậy để trở thành luật chơi. Cảnh có thể mất ổn định sau khi tạm dừng, bản phát lại có thể lệch sau vài nghìn tick, hoặc một nhóm vật thể đang thức có thể dùng hết ngân sách CPU dù số khung hình trung bình vẫn cao. Ba vấn đề này phải được đo riêng, rồi đánh giá cùng nhau.

Bài học dùng một **mô phỏng đồ chơi gồm các hạt nối bằng lò xo ảo về vị trí gốc**, không có va chạm và không mô phỏng thiết bị ngoài đời. Mục tiêu là xây dựng cách kiểm chứng dùng được khi làm nguyên mẫu trò chơi: xác định điều kiện đạt, tái hiện lỗi bằng dữ liệu, đo đúng phần việc và quyết định dựa trên bằng chứng.

## 1. Bối cảnh và kiến thức đầu vào

Bạn cần biết biến vị trí, vận tốc, gia tốc; vòng lặp cập nhật; bước thời gian cố định; mảng, hàm và kiểm tra điều kiện trong JavaScript. Ví dụ chạy bằng Node.js có các mô-đun tích hợp `node:assert/strict` và `node:perf_hooks`, không cần thư viện ngoài. Không cần giao diện đồ họa để chạy bộ kiểm tra này.

## 2. Ba câu hỏi không được trộn lẫn

| Thuộc tính | Câu hỏi cần trả lời | Dữ liệu quan sát | Điều không được kết luận vội |
|---|---|---|---|
| Ổn định | Trong miền đầu vào đã định, trạng thái có duy trì giới hạn hợp lý không? | Giá trị không hữu hạn, biên độ, năng lượng, độ xuyên hoặc độ giãn ràng buộc | Không phát nổ không có nghĩa là chính xác |
| Tính xác định | Cùng trạng thái ban đầu và cùng chuỗi đầu vào, có tạo cùng chuỗi trạng thái theo hợp đồng không? | So sánh snapshot từng tick, vị trí lệch đầu tiên | Cùng seed chưa đủ bảo đảm |
| Chi phí | Để thực hiện lượng công việc đã định, cần bao nhiêu thời gian và bộ nhớ? | ms/tick, phân vị, số vật thể đang thức, số cặp tiếp xúc, cấp phát | FPS cao không chứng minh bước vật lý rẻ |

Một kết quả có thể xác định nhưng sai: cùng một lỗi cập nhật vị trí lặp lại giống nhau trong mọi lần chạy. Một kết quả có thể ổn định nhưng không xác định: các vật thể vẫn nằm trong vùng chơi nhưng vị trí khác nhau giữa hai bản phát lại. Một cấu hình có thể chính xác hơn nhưng quá chậm để dùng trong trò chơi.

**Tính xác định luôn có phạm vi.** Hãy ghi rõ đang yêu cầu lặp lại trong cùng tiến trình, cùng bản dựng trên cùng thiết bị, giữa các luồng thực thi hay giữa nhiều nền tảng. Không mặc định mọi engine đều có cùng bảo đảm. Ví dụ, FAQ chính thức của Box2D phân biệt khả năng xác định theo đầu vào/bản thực thi, đa luồng, đa nền tảng và khả năng rollback; đây không phải những khái niệm đồng nghĩa. Khi dùng engine, kiểm tra đúng phiên bản và điều kiện bảo đảm của engine đó. [Box2D FAQ: Determinism](https://box2d.org/documentation/md_faq.html)

## 3. Viết hợp đồng kiểm chứng trước khi bấm chạy

Một hợp đồng tốt không chỉ ghi “chạy 60 FPS”. Nó mô tả được cả việc cần làm và cách bác bỏ kết quả.

| Thành phần | Hợp đồng mẫu cho bài này |
|---|---|
| Mô hình | Hạt độc lập chuyển động một chiều, mỗi hạt có khối lượng 1 kg, được kéo về gốc bằng lò xo và giảm chấn |
| Trạng thái | Tick nguyên, trạng thái PRNG, cấu hình và danh sách hạt có ID ổn định |
| Đơn vị | Vị trí m, vận tốc m/s, thời gian s, độ cứng N/m, giảm chấn N·s/m |
| Bước mặc định | `h = 1/120` s; hằng số trong một lượt chạy |
| Miền thử thụ động | Không nhiễu, không lệnh tác động, 60 giây mô phỏng |
| Tiêu chí thụ động | Mọi giá trị hữu hạn; biên độ, vận tốc và năng lượng nằm dưới giới hạn cụ thể |
| Phát lại | Hai world độc lập có snapshot bằng nhau sau mọi tick trong cùng lần chạy chương trình |
| Khôi phục | Snapshot giữa lượt chạy tạo được phần tiếp diễn giống world không bị ngắt |
| Phép đo tốc độ | Warm-up riêng, 40 mẫu, mỗi mẫu 300 tick, không render, không ghi log trong vùng đo |
| Giới hạn suy luận | Chỉ kiểm tra mô hình và cách triển khai trong bài, không chứng nhận một engine hay thiết bị khác |

Thời gian mô phỏng và thời gian đồng hồ là hai đại lượng khác nhau. Với `h = 1/120`, chạy 7.200 tick nghĩa là mô phỏng 60 giây, dù máy tính hoàn thành trong thời gian ngắn hơn. Một phép thử dựa trên tick không cần đợi 60 giây ngoài đời.

Các giới hạn trong hợp đồng phải theo mục tiêu của cảnh. Không dùng một ngưỡng năng lượng của lò xo thụ động để đánh giá cảnh đang được người chơi tiếp thêm lực. Không dùng một khoảng chênh vị trí phù hợp với hiệu ứng trang trí để đánh giá việc nhân vật có đi qua cửa hẹp hay không.

```mermaid
flowchart TD
    A["Chốt mô hình và miền đầu vào"] --> B["Đặt tiêu chí ổn định và sai số"]
    B --> C["Chạy kiểm tra tính đúng cơ bản"]
    C --> D{"Đạt điều kiện?"}
    D -- Không --> E["Lưu seed, cấu hình và tick lỗi"]
    E --> F["Tạo ca tái hiện nhỏ"]
    F --> C
    D -- Có --> G["So sánh phát lại và khôi phục"]
    G --> H["Đo nhiều mẫu sau warm-up"]
    H --> I["Đối chiếu ngân sách thiết bị"]
    I --> J["Lưu báo cáo và kiểm tra hồi quy"]
```

## 4. Kiểm tra ổn định không chỉ là tìm NaN

### 4.1. Mô hình nhỏ có lời giải để đối chiếu

Với một hạt có vị trí lệch gốc `x` và vận tốc `v`:

\[
\dot{x}=v, \qquad m\dot{v}=-kx-cv+f.
\]

Ở đây `m = 1`, `k = 16`, `c = 0,8`; `f` là nhiễu ảo tùy chọn. Trong ca thụ động, `f = 0` và không có lệnh thay đổi vận tốc. Năng lượng cơ học liên tục là:

\[
E=\frac12 mv^2+\frac12 kx^2,
\qquad \frac{dE}{dt}=-cv^2 \leq 0.
\]

Đây là đặc tính của **mô hình liên tục thụ động**. Phương pháp tích phân rời rạc không tự động giữ đúng bất đẳng thức ấy ở từng bước. Vì vậy, bộ kiểm tra bên dưới đo năng lượng lớn nhất trên cả lượt chạy và cho phép một biên sai số nhỏ đã nêu rõ. Nó không khẳng định năng lượng của mọi bộ giải luôn phải giảm sau từng tick.

Dùng Euler bán ẩn, cập nhật vận tốc trước rồi mới cập nhật vị trí:

\[
a_n=(-kx_n-cv_n+f_n)/m,
\quad v_{n+1}=v_n+a_nh,
\quad x_{n+1}=x_n+v_{n+1}h.
\]

Việc dùng `v_n` hay `v_(n+1)` trong dòng cuối tạo ra hai phương pháp khác nhau. Đổi thứ tự hai dòng cập nhật không phải một chỉnh sửa vô hại.

### 4.2. Cần ít nhất ba tầng kiểm tra

1. **Tính hợp lệ:** các giá trị đều hữu hạn; khối lượng dương; bước thời gian dương; tick và ID hợp lệ. Chặn đầu vào xấu trước khi sửa world.
2. **Giới hạn hành vi:** không vượt biên vị trí, vận tốc, năng lượng hoặc độ giãn mà cảnh cho phép trong khoảng thời gian quy định.
3. **Độ chính xác:** so với nghiệm giải tích, ca chuẩn hoặc kết quả tham chiếu đáng tin; giảm `h` có làm sai số giảm trong miền thử hay không?

Chỉ kiểm tra `Number.isFinite` là quá yếu. Một hạt chạy xa gấp hàng nghìn lần vùng chơi vẫn hữu hạn. Ngược lại, một kiểm tra “năng lượng phải bằng ban đầu” sẽ sai với mô hình có giảm chấn.

### 4.3. Thay từng yếu tố, giữ các yếu tố khác

Để so sánh `h = 1/30`, `1/60`, `1/120`, giữ nguyên trạng thái vật lý ban đầu và **cùng thời điểm mô phỏng cuối**, không giữ nguyên số tick. Ở thời điểm 2 giây, ba lượt cần lần lượt 60, 120 và 240 bước.

Nếu cảnh có lệnh ở tick 60, khi thay `h` bạn cũng thay thời điểm lệnh theo giây. Muốn nghiên cứu ảnh hưởng của bước thời gian, phải chuyển lịch lệnh theo thời gian mô phỏng hoặc dùng ca không có lệnh. Bài này chọn cách thứ hai cho phép so sánh với nghiệm giải tích.

Bước cố định là điều kiện quan trọng để kiểm soát thí nghiệm, không phải bùa bảo đảm ổn định. Tài liệu Box2D khuyến nghị bước cố định và giải thích sub-step giúp tăng độ chi tiết của việc giải ràng buộc. Giá trị phù hợp vẫn cần được thử với cảnh và ngân sách của bạn. [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html)

## 5. Kiểm tra tính xác định bằng trạng thái và lịch đầu vào

### 5.1. Một seed không đại diện cho toàn bộ thí nghiệm

Một bản phát lại cần đủ dữ liệu để xác định mọi cập nhật có ảnh hưởng đến luật chơi:

- Trạng thái ban đầu và phiên bản định dạng snapshot.
- Phiên bản mô hình, cấu hình bước thời gian và các hệ số.
- Trạng thái hiện tại của bộ sinh số giả ngẫu nhiên, không chỉ seed ban đầu.
- Tick mà mỗi lệnh được áp dụng, ID đích và thứ tự lệnh tại cùng tick.
- Thứ tự tạo, duyệt và hủy đối tượng nếu chúng ảnh hưởng kết quả.
- Những trạng thái nội bộ khác mà bộ giải thật sự sử dụng.

Nếu khôi phục giữa lượt chạy rồi chỉ đặt lại seed ban đầu, chuỗi số giả ngẫu nhiên sẽ quay về đầu chứ không tiếp tục từ điểm đã lưu. Nếu chỉ lưu vị trí mà quên vận tốc, cùng một ảnh chụp màn hình có thể tạo hai tương lai khác nhau.

Trong engine thật, cache tiếp xúc, trạng thái ngủ, dữ liệu warm-start hoặc bộ đếm riêng cũng có thể ảnh hưởng phần tiếp diễn. Không mặc định “lưu mọi transform” đồng nghĩa lưu đầy đủ mô phỏng. Ví dụ độc lập bên dưới có trạng thái nhỏ và đã liệt kê hết; điều đó không chứng minh một phương pháp chụp transform sẽ đủ cho engine khác.

### 5.2. Thứ tự đầu vào là một phần của hợp đồng

Hai lệnh cùng tick phải có thứ tự xác định, chẳng hạn cặp `(tick, seq)` với `seq` duy nhất trong tick. Khi nguồn nhận lệnh có thứ tự đến khác nhau, hệ thống chuẩn hóa theo `seq` trước khi áp dụng. Trùng `seq` là lỗi dữ liệu, không tùy ý chọn một lệnh.

Thứ tự cộng số dấu phẩy động có thể ảnh hưởng kết quả. Ví dụ `1e16 + (-1e16 + 1)` và `(1e16 - 1e16) + 1` không nhất thiết cho cùng giá trị trong JavaScript. Vì vậy, đổi thứ tự cộng lực, sắp xếp lại đối tượng hoặc thay phép giảm tổng song song có thể làm thay đổi kết quả ngay cả khi không dùng số ngẫu nhiên.

### 5.3. So sánh chính xác và so sánh có dung sai phục vụ hai mục tiêu

- **Chính xác theo snapshot:** phù hợp để tìm lỗi phát lại trong cùng cấu hình và môi trường đã chọn. Thất bại ngay tại tick đầu khác nhau, không đợi đến khung hình cuối.
- **Có dung sai:** phù hợp với đối chiếu nghiệm giải tích hoặc đánh giá sai lệch được phép giữa các cách tính. Dùng tiêu chí có đơn vị, không gộp vị trí và vận tốc trực tiếp vào một tổng vô nghĩa.

Một công thức thường dùng cho đại lượng cùng đơn vị là:

\[
|a-b|\leq \varepsilon_{abs}+\varepsilon_{rel}\max(|a|,|b|).
\]

Gần số không cần phần sai số tuyệt đối; với đại lượng lớn, phần tương đối giúp diễn đạt tỷ lệ. Vẫn phải đặt ngưỡng theo ý nghĩa trò chơi. Hai nhân vật chênh vị trí rất nhỏ nhưng nằm ở hai phía một ranh giới kích hoạt có thể tạo hai kết quả luật chơi khác nhau.

Checksum hoặc hash giúp xác định nhanh tick cần kiểm tra, nhưng không thay thế dữ liệu trạng thái khi điều tra lỗi. Hash bằng nhau cũng không phải chứng minh toán học rằng hai trạng thái bằng nhau. Ví dụ này so sánh trực tiếp snapshot đầy đủ thay vì dùng hash làm tiêu chí duy nhất.

## 6. Ví dụ hoàn chỉnh: bộ kiểm tra từ mô hình đến báo cáo thời gian

Kịch bản là một nguyên mẫu hiệu ứng hạt lò xo ảo cần được duyệt trước khi tích hợp vào game. Đầu vào gồm 16 hạt, seed `12345`, 1.200 tick cho phát lại và checkpoint ở tick 517; ca thụ động dùng 32 hạt, seed `42`, không nhiễu trong 7.200 tick; ca sai số dùng một hạt với `x0 = 0,5 m`, `v0 = 0,3 m/s` tại thời điểm 2 giây. Đầu ra là các assertion đạt hoặc lỗi có vị trí, bảng giới hạn trạng thái, bảng sai số và ba dòng benchmark cho 32, 256, 1.024 hạt.

### 6.1. Cách chạy và phạm vi của chương trình

Lưu **toàn bộ khối JavaScript duy nhất bên dưới** thành `simulation-check.cjs`, rồi chạy `node simulation-check.cjs`. Đoạn mã chỉ sử dụng CPU, không gọi mạng, không tạo đồ họa, không kết nối engine. Các giá trị thời gian được đo ngay trên máy đang chạy; không có bảng tốc độ được gán sẵn.

`noise` là biên độ lực ảo có đơn vị N. Bộ PRNG dùng số nguyên 32-bit để tạo chuỗi lặp lại. Mục đích là dữ liệu kiểm thử, không dùng cho bảo mật. Mỗi hạt tiêu thụ một giá trị PRNG mỗi tick, kể cả khi `noise = 0`; đây cũng là một phần của quy ước cập nhật trong ví dụ.

```javascript
'use strict';
const assert = require('node:assert/strict');
const { performance } = require('node:perf_hooks');

const VERSION = 'toy-spring-v1';
const EMPTY = Object.freeze([]);
const BASE = Object.freeze({ h: 1 / 120, k: 16, c: 0.8, noise: 0.02 });

function checkConfig(cfg) {
  for (const name of ['h', 'k', 'c', 'noise']) {
    assert(Number.isFinite(cfg[name]), `non-finite ${name}`);
  }
  assert(cfg.h > 0 && cfg.h <= 1, 'h out of accepted range');
  assert(cfg.k > 0 && cfg.c >= 0 && cfg.noise >= 0, 'bad coefficient');
}

function random01(w) {
  w.rng = (Math.imul(1664525, w.rng) + 1013904223) >>> 0;
  return w.rng / 4294967296;
}

function makeWorld(count, seed, cfg = BASE) {
  checkConfig(cfg);
  assert(Number.isInteger(count) && count > 0 && count <= 65536);
  assert(Number.isInteger(seed) && seed >= 0 && seed <= 0xffffffff);
  const w = { version: VERSION, tick: 0, rng: seed >>> 0,
    cfg: { ...cfg }, bodies: [] };
  for (let id = 0; id < count; id++) {
    w.bodies.push({ id, x: random01(w) - 0.5, v: 0 });
  }
  return w;
}

// Snapshots own their arrays and objects; they do not alias the live world.
function snapshot(w) {
  return {
    version: w.version, tick: w.tick, rng: w.rng,
    cfg: { ...w.cfg }, bodies: w.bodies.map(b => ({ ...b }))
  };
}

// This loader accepts snapshots produced by this example, not untrusted files.
function restore(s) {
  assert.equal(s.version, VERSION, 'incompatible model version');
  checkConfig(s.cfg);
  assert(Number.isSafeInteger(s.tick) && s.tick >= 0);
  assert(Number.isInteger(s.rng) && s.rng >= 0 && s.rng <= 0xffffffff);
  assert(Array.isArray(s.bodies) && s.bodies.length > 0);
  assert(s.bodies.length <= 65536);
  s.bodies.forEach((b, i) => {
    assert.equal(b.id, i, 'body IDs must be contiguous and ordered');
    assert(Number.isFinite(b.x) && Number.isFinite(b.v));
  });
  return snapshot(s);
}

function step(w, commands = EMPTY) {
  // Validate the entire command batch before changing any state.
  assert(Array.isArray(commands));
  assert(Number.isSafeInteger(w.tick) && w.tick < Number.MAX_SAFE_INTEGER);
  const ordered = commands.length ? commands.slice().sort((a, b) => a.seq - b.seq) : EMPTY;
  let lastSeq = -1;
  for (const q of ordered) {
    assert.equal(q.tick, w.tick, 'command at wrong tick');
    assert(Number.isSafeInteger(q.seq) && q.seq >= 0 && q.seq > lastSeq);
    assert(Number.isInteger(q.id) && q.id >= 0 && q.id < w.bodies.length);
    assert(Number.isFinite(q.dv) && Math.abs(q.dv) <= 1, 'bad delta velocity');
    lastSeq = q.seq;
  }
  for (const q of ordered) w.bodies[q.id].v += q.dv;
  const { h, k, c, noise } = w.cfg;
  for (const b of w.bodies) {
    const force = noise * (2 * random01(w) - 1);
    const a = -k * b.x - c * b.v + force; // mass = 1 kg
    b.v += a * h;
    b.x += b.v * h;
    assert(Number.isFinite(b.x) && Number.isFinite(b.v), 'non-finite state');
  }
  w.tick++;
}

function makeInputs(ticks, count) {
  return Array.from({ length: ticks }, (_, tick) => tick % 60 === 0 ? [
    { tick, seq: 0, id: tick % count, dv: 0.15 },
    { tick, seq: 1, id: tick % count, dv: -0.05 }
  ] : EMPTY);
}

function runRange(w, inputs, endTick) {
  while (w.tick < endTick) step(w, inputs[w.tick]);
}

function energy(w) {
  return w.bodies.reduce((sum, b) => sum + 0.5 * b.v * b.v
    + 0.5 * w.cfg.k * b.x * b.x, 0);
}

function testReplayAndRestore() {
  const ticks = 1200;
  const inputs = makeInputs(ticks, 16);
  const a = makeWorld(16, 12345);
  const b = makeWorld(16, 12345);
  for (let t = 0; t < ticks; t++) {
    step(a, inputs[t]);
    step(b, [...inputs[t]].reverse());
    assert.deepEqual(snapshot(a), snapshot(b), `first replay mismatch after tick ${t}`);
  }
  const original = makeWorld(16, 12345);
  runRange(original, inputs, 517);
  const saved = snapshot(original);
  const resumed = restore(saved);
  runRange(original, inputs, ticks);
  runRange(resumed, inputs, ticks);
  assert.deepEqual(snapshot(original), snapshot(resumed), 'restore mismatch');
  assert.equal(saved.tick, 517, 'snapshot was mutated through aliasing');
  assert.deepEqual(snapshot(original), snapshot(a), 'uninterrupted replay mismatch');
}

function testRejectedInputIsAtomic() {
  const w = makeWorld(4, 7);
  const before = snapshot(w);
  const badBatch = [
    { tick: 0, seq: 0, id: 0, dv: 0.5 },
    { tick: 0, seq: 1, id: 1, dv: NaN }
  ];
  assert.throws(() => step(w, badBatch));
  assert.deepEqual(snapshot(w), before, 'invalid input partially changed world');
  assert.throws(() => makeWorld(4, 7, { ...BASE, h: 0 }));
  assert.throws(() => step(w, [
    { tick: 0, seq: 0, id: 0, dv: 0.1 },
    { tick: 0, seq: 0, id: 1, dv: 0.1 }
  ]));
  assert.deepEqual(snapshot(w), before, 'duplicate sequence changed world');
}

function testPassiveStability() {
  const w = makeWorld(32, 42, { ...BASE, noise: 0 });
  const initialEnergy = energy(w);
  let maxEnergy = initialEnergy;
  let maxX = 0;
  let maxV = 0;
  for (let t = 0; t < 7200; t++) {
    step(w);
    maxEnergy = Math.max(maxEnergy, energy(w));
    for (const b of w.bodies) {
      maxX = Math.max(maxX, Math.abs(b.x));
      maxV = Math.max(maxV, Math.abs(b.v));
    }
  }
  assert(maxX <= 0.75 && maxV <= 3, 'passive scene escaped its envelope');
  assert(maxEnergy <= 1.05 * initialEnergy, 'excess energy growth');
  assert(energy(w) < initialEnergy * 1e-6, 'damping did not settle scene');
  return { maxX, maxV, energyRatio: maxEnergy / initialEnergy };
}

// Exact solution for this underdamped, unforced oscillator, mass = 1.
function exactState(t, x0, v0, k, c) {
  const alpha = c / 2;
  const wd = Math.sqrt(k - alpha * alpha);
  assert(wd > 0, 'this formula requires the underdamped case');
  const e = Math.exp(-alpha * t);
  const cs = Math.cos(wd * t);
  const sn = Math.sin(wd * t);
  return {
    x: e * (x0 * cs + (v0 + alpha * x0) * sn / wd),
    v: e * (v0 * cs - (alpha * v0 + k * x0) * sn / wd)
  };
}

function testAccuracy() {
  const T = 2;
  const x0 = 0.5;
  const v0 = 0.3;
  const ref = exactState(T, x0, v0, BASE.k, BASE.c);
  const errors = [30, 60, 120].map(hz => {
    const w = makeWorld(1, 1, { ...BASE, h: 1 / hz, noise: 0 });
    w.bodies[0].x = x0;
    w.bodies[0].v = v0;
    for (let t = 0; t < T * hz; t++) step(w);
    const b = w.bodies[0];
    // v / sqrt(k/m) has the same unit as position.
    const errorM = Math.hypot(b.x - ref.x, (b.v - ref.v) / Math.sqrt(BASE.k));
    return { hz, errorM };
  });
  assert(errors[1].errorM < errors[0].errorM);
  assert(errors[2].errorM < errors[1].errorM);
  assert(errors[2].errorM < 0.02, 'fine-step error exceeds toy-scene tolerance');
  return errors;
}

function percentileNearestRank(values, p) {
  assert(values.length > 0 && p > 0 && p <= 1);
  const a = [...values].sort((x, y) => x - y);
  return a[Math.ceil(p * a.length) - 1];
}

function benchmark(count) {
  const w = makeWorld(count, 2026);
  const warmupTicks = 1000;
  const batchTicks = 300;
  const samples = 40;
  for (let t = 0; t < warmupTicks; t++) step(w);
  const meanMsPerTick = [];
  for (let s = 0; s < samples; s++) {
    const start = performance.now();
    for (let t = 0; t < batchTicks; t++) step(w);
    const elapsedMs = performance.now() - start;
    meanMsPerTick.push(elapsedMs / batchTicks);
  }
  // Reading the result happens after timing, not inside the hot loop.
  assert(Number.isFinite(energy(w)));
  return {
    count, warmupTicks, samples, batchTicks,
    medianBatchMeanMsPerTick: percentileNearestRank(meanMsPerTick, 0.5),
    p95BatchMeanMsPerTick: percentileNearestRank(meanMsPerTick, 0.95),
    finalTick: w.tick
  };
}

// Correctness gates run before performance measurements.
testReplayAndRestore();
testRejectedInputIsAtomic();
const stability = testPassiveStability();
const accuracy = testAccuracy();
console.log('PASS: replay, restore, input validation, stability, accuracy');
console.table([stability]);
console.table(accuracy);
console.log({ node: process.version, platform: process.platform, arch: process.arch });
console.table([32, 256, 1024].map(benchmark));
```

### 6.2. Những gì bộ kiểm tra đã và chưa chứng minh

Nếu mọi assertion đạt, dòng `PASS` xuất hiện trước các bảng. Cột `errorM` phải giảm qua ba tần số đã chọn và giá trị ở 120 Hz phải dưới 0,02 m theo chuẩn sai số trong chương trình. Mỗi dòng benchmark kết thúc tại tick 13.000, gồm 1.000 tick warm-up và 12.000 tick được đo. Các thời gian không được kỳ vọng giống nhau giữa hai lượt chạy.

| Phép thử | Bằng chứng nhận được | Giới hạn |
|---|---|---|
| Phát lại hai world | Cùng seed/cấu hình/lệnh đã chuẩn hóa cho cùng snapshot sau mỗi tick thử | Không chứng minh mọi seed hoặc mọi phiên bản JavaScript |
| Khôi phục ở tick 517 | Đã lưu đủ trạng thái cho mô hình nhỏ và đường chạy này | Không suy ra snapshot transform đủ cho engine khác |
| Lệnh sai và trùng thứ tự | Cả lô bị từ chối trước khi cập nhật world | Không bảo đảm khôi phục khi lỗi tính toán phát sinh giữa vòng tích phân |
| 7.200 tick thụ động | Cảnh tham số đã chọn nằm trong envelope đã định | Không phải chứng minh ổn định cho mọi `h`, `k`, `c` |
| Nghiệm giải tích | Có tham chiếu độc lập và xu hướng giảm sai số ở ba bước thử | Không xác nhận va chạm, ma sát, ràng buộc hay mạng |
| Benchmark theo lô | Đo thời gian cập nhật mô hình không render trong tiến trình hiện tại | Không phải thời gian một khung hình của trò chơi hoàn chỉnh |

`step` chấp nhận `h` thông qua cấu hình world, không thông qua delta khung hình. Không sửa cấu hình khi lượt chạy đang diễn ra. Nếu muốn đổi cấu hình, tạo lượt thử mới và ghi cấu hình mới vào báo cáo.

Giới hạn `h <= 1` trong `checkConfig` chỉ là **rào chắn dữ liệu của ví dụ**, không phải kết luận rằng mọi `h` trong khoảng đó ổn định. Tương tự, kiểm tra `k > 0` không nói rằng mọi độ cứng dương đều phù hợp với `h = 1/120`.

`restore` được viết cho snapshot nội bộ của chương trình. Nếu nhận file lưu hoặc dữ liệu mạng không đáng tin, cần một lớp xác thực schema, giới hạn kích thước và xử lý lỗi riêng trước khi đưa vào mô phỏng. Đừng coi ví dụ này là bộ phân tích file lưu hoàn chỉnh.

### 6.3. Vì sao kiểm tra đầu vào phải xong trước khi cập nhật?

Trong `badBatch`, lệnh đầu hợp lệ nhưng lệnh sau có `NaN`. Nếu vừa duyệt vừa áp dụng, hạt 0 có thể đổi vận tốc trước khi hàm báo lỗi ở hạt 1. World khi ấy đã bị sửa một phần, khiến lần thử lại không bắt đầu từ cùng trạng thái.

Chương trình tách hai vòng: xác nhận toàn bộ lô, rồi mới áp dụng. Kiểm tra snapshot trước/sau chứng minh tính không-thay-đổi trong **nhánh từ chối đầu vào** đó. Nó không tuyên bố toàn bộ `step` là một giao dịch có thể rollback. Nếu phép tích phân gặp số không hữu hạn giữa bước, chương trình dừng để giữ bằng chứng; việc khôi phục từ checkpoint là chính sách khác.

### 6.4. Phân tích thiết kế và nhánh ngoại lệ

1. **Chọn hạt độc lập có nghiệm đối chiếu:** loại va chạm và render để phân biệt lỗi tích phân với lỗi tích hợp engine. Đổi lại, không dùng kết quả này để dự báo chi phí tiếp xúc hoặc ràng buộc.
2. **Snapshot chứa tick, RNG, cấu hình và ID theo thứ tự:** phần tiếp diễn cần đủ trạng thái, không chỉ một ảnh vị trí. Sao chép mảng và đối tượng tránh checkpoint bị world đang chạy sửa theo.
3. **Chuẩn hóa toàn bộ lệnh trước khi tích phân:** sắp theo `seq` khiến thứ tự đến khác nhau không đổi luật chơi; xác thực cả lô khiến một lệnh xấu không để lại tác động của các lệnh trước đó.
4. **Cổng chất lượng chạy trước benchmark:** không chấp nhận một bản nhanh hơn vì làm sai hoặc ít việc hơn. Đo theo lô và đặt tên thống kê đầy đủ để giảm nhiễu đồng hồ mà không giả vờ đã đo phân vị từng tick.

**Nhánh ngoại lệ cụ thể:** lô tick 0 có lệnh hợp lệ `dv = 0,5` rồi lệnh `dv = NaN` bị từ chối; snapshot trước và sau phải bằng nhau. Trùng `seq`, `h = 0` và snapshot sai phiên bản cũng là lỗi cần dừng, không tự sửa ngầm. Nếu số không hữu hạn xuất hiện giữa tích phân, hợp đồng từ chối đầu vào không bảo đảm rollback; giữ checkpoint hợp lệ và báo ca thất bại thay vì tiếp tục benchmark.

## 7. Đọc số đo mà không tự đánh lừa mình

### 7.1. Đơn vị cơ bản là ms/tick, không phải FPS

Giả sử một cấu hình trò chơi đặt vật lý ở 120 Hz và hiển thị ở 60 Hz. Trong điều kiện bình thường, mỗi khung hình cần khoảng hai tick vật lý. Nếu ngân sách CPU dành cho vật lý là 4 ms/khung hình, ngân sách bình quân danh nghĩa tương ứng là 2 ms/tick. Đây là **giả định lập kế hoạch**, không phải kết quả đo từ đoạn mã.

Một khung hình có thể cần nhiều tick hơn sau khi bị chậm. Với bốn tick phải bù, chi phí 2 ms/tick thành khoảng 8 ms trước các việc khác. Vậy một ngân sách chỉ vừa đủ ở trạng thái đều đặn có thể không để lại chỗ phục hồi.

Với chi phí trung bình `C` ms/tick và tần số `f` tick/giây mô phỏng:

\[
C_{1s}=C\,f \quad \text{ms CPU để mô phỏng một giây}.
\]

Chẳng hạn `C = 0,4` và `f = 120` cho 48 ms CPU mỗi giây mô phỏng đối với phần việc đang đo. Không được diễn giải thành “trò chơi chỉ dùng 4,8% toàn bộ máy” khi còn render, âm thanh, logic khác, nhiều lõi, chờ đồng bộ và hệ điều hành.

### 7.2. P95 của trung bình theo lô không phải P95 của từng tick

Chương trình đo một lô 300 tick rồi chia tổng thời gian cho 300. Vì vậy:

- Median thể hiện trung vị của 40 **trung bình theo lô**.
- P95 dùng quy tắc hạng gần nhất, lấy phần tử thứ 38 trong danh sách 40 mẫu đã sắp tăng dần.
- Một tick bị khựng mạnh có thể bị làm mờ khi chia đều vào 300 tick.

Cách đo theo lô giảm tỷ lệ nhiễu do thao tác đọc đồng hồ và hợp với mô hình rất nhỏ. Để tìm khựng trong game thật, cần thêm trace theo tick hoặc theo frame, với số mẫu đủ lớn và đánh giá chi phí của chính công cụ đo. Không đổi nhãn cột thành `p95TickMs`, vì dữ liệu không hỗ trợ tên gọi ấy.

`performance.now()` trả thời gian độ phân giải cao theo mili giây trong API đo hiệu năng của Node.js; chương trình lấy hiệu hai lần đọc để đo khoảng thời gian. [Node.js: Performance measurement APIs](https://nodejs.org/api/perf_hooks.html#performancenow)

### 7.3. Giữ cùng lượng công việc khi so sánh

Giả sử bản B nhanh hơn bản A 25%. Trước khi chấp nhận, hỏi:

1. Hai bản có cùng số tick và cùng cấu hình không?
2. Số đối tượng hoạt động có giống nhau không? Có bản nào vô tình cho nhiều vật thể ngủ hơn?
3. Có cùng dữ liệu đầu vào, số tiếp xúc, số ràng buộc và miền chuyển động không?
4. Các kiểm tra chất lượng và phát lại có còn đạt không?
5. Đã đo nhiều lượt, thay đổi thứ tự A/B và ghi điều kiện thiết bị chưa?

Ví dụ trong bài không có chế độ ngủ, nên không vô tình chuyển từ cảnh hoạt động sang cảnh ngủ. Tuy nhiên, nó cũng không đại diện cho chi phí đánh thức vật thể, tạo tiếp xúc hay xây broad phase trong một engine va chạm.

### 7.4. Đo đúng phần việc cần tối ưu

Benchmark hiện tại có chi phí PRNG, cập nhật vật lý và kiểm tra hữu hạn trong `step`. Nó không đo tạo world, snapshot, so sánh replay, `console.table`, truyền dữ liệu sang GPU hay âm thanh.

Đây không phải ưu điểm hay khuyết điểm tự thân; đó là **ranh giới đo**. Nếu nút thắt của game nằm ở cấp phát snapshot cho rollback, một benchmark loại snapshot ra ngoài không trả lời được câu hỏi đó. Hãy đo riêng ít nhất:

| Vùng đo | Câu hỏi |
|---|---|
| Tạo và hủy world | Màn chơi tải hoặc khởi động lại có bị khựng không? |
| Tick vật lý | Chi phí cập nhật trạng thái và giải tương tác là bao nhiêu? |
| Snapshot/restore | Lưu trạng thái và phục hồi có vừa ngân sách không? |
| Cập nhật hiển thị | Đồng bộ transform và nội suy tốn bao nhiêu? |
| Toàn frame | Người chơi thật sự nhận thời gian khung hình thế nào? |

Không cộng máy móc mọi thời gian CPU và GPU nếu chúng chạy chồng nhau. Khi đánh giá frame, cần hiểu vùng nào nối tiếp trên đường găng và vùng nào được thực thi song song.

## 8. Ma trận tình huống cho nguyên mẫu trò chơi

Bộ kiểm tra nhỏ là điểm bắt đầu. Với engine thật, xây các cảnh kiểm tra độc lập thay vì nhồi mọi thứ vào một cảnh quá khó hiểu.

| Nhóm ca | Biến cần thay | Quan sát chính | Cách giới hạn kết luận |
|---|---|---|---|
| Chuyển động cơ bản | Tần số mô phỏng, trạng thái ban đầu | Sai số ở cùng thời điểm mô phỏng | Không có tiếp xúc nên không đánh giá va chạm |
| Nghỉ lâu | Thời gian chạy, ngưỡng ngủ | Rung, trôi, số lần thức/ngủ | Phân biệt ổn định với việc khóa chuyển động bằng ngủ |
| Ràng buộc | Độ cứng, tỷ lệ khối lượng, số sub-step | Sai số ràng buộc lớn nhất và chi phí | Chỉ thay một tham số mỗi lần |
| Mật độ tương tác | Số đối tượng gần nhau, hình dạng | Tiếp xúc, số cặp ứng viên, bộ nhớ | Cùng tổng số đối tượng không có nghĩa cùng tải |
| Tạo/hủy | Số lượng mỗi đợt, vòng đời ID | Đỉnh thời gian, thứ tự sự kiện | Không chỉ đo trạng thái đều đặn |
| Tạm dừng/tiếp tục | Khoảng dừng và cách xử lý backlog | Số tick bù, độ trễ điều khiển | Không đổ delta lớn vào một bước nếu hợp đồng dùng bước cố định |
| Phát lại | Seed, thứ tự lệnh, phiên bản bản dựng | Tick đầu lệch, trường đầu lệch | Lặp cùng máy chưa đủ kết luận đa nền tảng |
| Chạy kéo dài | Nhiều seed cố định, nhiều thời lượng | Biên xấu nhất, xu hướng bộ nhớ | Có kế hoạch giới hạn thời gian kiểm thử |

Khi kiểm tra nhiều seed, giữ danh sách seed có thể lặp lại. Một lần thử thất bại phải in đủ seed, tick, cấu hình và dữ liệu đầu vào để tái hiện chính xác. “Lỗi chỉ thỉnh thoảng xảy ra” thường là dấu hiệu chưa lưu đủ dữ liệu, không phải lý do bỏ qua.

### 8.1. Cảnh tương tác dày khác cảnh nhiều đối tượng rời nhau

N hạt lò xo độc lập trong ví dụ cập nhật gần tuyến tính theo N vì mỗi hạt làm lượng việc cố định. Cảnh va chạm có thể thêm chi phí tìm cặp, quản lý tiếp xúc và giải ràng buộc. Không lấy tỷ lệ thời gian giữa 32 và 1.024 hạt trong ví dụ để dự đoán số vật thể va chạm mà engine thật chịu được.

Một cảnh 500 đối tượng nằm xa nhau và một cảnh 500 đối tượng dồn trong vùng nhỏ có thể có chi phí rất khác. Báo cáo nên ghi cả số đối tượng đang hoạt động, số tiếp xúc hoặc ràng buộc, không chỉ tổng số đối tượng.

### 8.2. Quá tải là một chính sách trò chơi, không chỉ là tham số vật lý

Nếu mô phỏng tạo backlog nhanh hơn khả năng xử lý, tăng số tick bù không giới hạn có thể làm thời gian frame tiếp tục dài thêm. Các lựa chọn gồm giới hạn số tick bù, giảm độ phức tạp cảnh, giảm tần số một nhóm mô phỏng hoặc chủ động làm chậm thời gian trò chơi.

Mỗi lựa chọn thay đổi ý nghĩa trải nghiệm. Bỏ bớt thời gian tích lũy khác với mô phỏng đầy đủ mọi tick. Đổi `h` giữa lượt chạy có thể thay kết quả và hợp đồng replay. Với chơi nhiều người, mọi phía phải thống nhất tick có thẩm quyền và cách gắn lệnh vào tick; không để từng máy tự thay luật vật lý theo FPS.

Bài này không triển khai giao thức mạng hay bộ lập lịch khung hình. Bộ kiểm tra theo tick giúp tách lỗi mô hình khỏi lỗi lập lịch, trước khi ghép chúng vào nguyên mẫu có điều khiển, hình ảnh và âm thanh.

## 9. Điều tra khi một kiểm tra thất bại

### 9.1. Trạng thái vượt giới hạn

Đừng lập tức tăng damping để che hiện tượng. Trước hết kiểm tra đơn vị, dấu lực, công thức cập nhật và độ lớn `h`. Chạy lại một hạt không nhiễu, không lệnh. Nếu ca đó vẫn sai, chưa cần điều tra cảnh đông đối tượng.

Nếu giảm `h` cải thiện rõ rệt nhưng chi phí tăng quá cao, hãy ghi đường đánh đổi chất lượng/chi phí. Có thể cần đổi mô hình, phương pháp tích phân hoặc miền tham số, không chỉ chỉnh một con số đến khi trông tạm ổn.

### 9.2. Phát lại lệch

Lưu snapshot trước tick lỗi và hai snapshot sau tick đó. So sánh lần lượt:

1. Tick, phiên bản và cấu hình.
2. Danh sách lệnh đã chuẩn hóa.
3. Trạng thái PRNG trước/sau.
4. ID và thứ tự đối tượng.
5. Giá trị vị trí, vận tốc và trạng thái nội bộ của đối tượng đầu khác nhau.

Tìm tick đầu lệch có giá trị hơn ảnh chụp sau hàng nghìn tick. Chênh nhỏ ban đầu có thể đã được khuếch đại, khiến vị trí cuối không còn chỉ ra nguồn lỗi.

Không nới dung sai của bài kiểm tra phát lại chính xác chỉ để chuyển báo cáo sang màu xanh. Nếu quyết định đổi hợp đồng sang tương đương có dung sai, phải chứng minh các kết quả luật chơi liên quan vẫn tương đương, và ghi rõ đã đổi yêu cầu.

### 9.3. Thời gian tăng đột biến

Đọc trace để phân biệt: tạo tiếp xúc hàng loạt, cấp phát và thu gom bộ nhớ, xử lý sự kiện, đồng bộ luồng hay công việc ngoài mô phỏng. Đo thêm vùng nghi ngờ, nhưng hạn chế ghi log trong vòng nóng vì log có thể làm thay đổi điều đang đo.

Nếu số trung bình tốt nhưng người chơi vẫn thấy khựng, xem phân bố từng frame/tick và các đỉnh tải. P95 của trung bình theo lô không thể thay thế điều tra này.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây kết luận sai | Cách sửa và bằng chứng cần thấy |
|---|---|---|
| So hai bước thời gian với cùng số tick | Hai lượt đã mô phỏng thời lượng khác nhau | So ở cùng T; ghi số tick tương ứng |
| Dùng seed nhưng quên trạng thái PRNG trong snapshot | Khôi phục không tiếp tục đúng chuỗi ngẫu nhiên | Thử khôi phục giữa lượt và đối chiếu phần tiếp diễn |
| Chỉ so vị trí cuối | Bỏ sót thời điểm và trường trạng thái bắt đầu lệch | So snapshot sau từng tick trong ca ngắn |
| Gọi mọi chênh nhỏ là “lỗi float” | Che lỗi thứ tự lệnh, phiên bản hoặc dữ liệu thiếu | Tái hiện tick đầu lệch và so đầu vào trước phép tính |
| Đo cùng lúc kiểm tra replay, log và mô phỏng | Không biết phần nào tạo chi phí | Đặt ranh giới đo và báo tên phần được đo |
| Chỉ chạy benchmark một lần | Dễ nhầm nhiễu hệ thống với cải tiến | Nhiều mẫu và nhiều lượt tiến trình, ghi điều kiện |
| Tối ưu bằng cách bỏ kiểm tra chất lượng | Bản nhanh có thể đang làm ít việc hoặc làm sai | Chạy lại các cổng tính đúng trước khi chấp nhận |
| Dùng một ngưỡng sai số cho mọi đại lượng | Đơn vị và ý nghĩa khác nhau | Ngưỡng riêng cho vị trí, vận tốc, ràng buộc và luật chơi |
| Khẳng định ổn định vì không có NaN | Biên độ sai rất lớn vẫn là số hữu hạn | Kiểm tra envelope và so tham chiếu |
| Dùng benchmark headless để hứa FPS | Thiếu render, âm thanh, input và công việc tích hợp | Đo thêm trên bản dựng và thiết bị mục tiêu |

## Bài thực hành

Bốn bài độc lập dưới đây đi từ tính ngân sách, chuẩn hóa thời gian đến thiết kế kiểm tra trạng thái và thử nghiệm chèn lỗi. Mỗi đầu ra cần ghi rõ đơn vị hoặc quy ước tick.

### Bài 1: Ngân sách khi có tick bù

Một nguyên mẫu đặt vật lý 120 Hz. Đội dự kiến cấp 3,6 ms CPU cho vật lý ở một frame hiển thị 60 Hz. Giả sử chi phí mỗi tick bằng 1,2 ms trong tình huống đang xét.

1. Hai tick thông thường dùng bao nhiêu ms và còn dư bao nhiêu ngân sách?
2. Frame cần bốn tick dùng bao nhiêu ms, vượt ngân sách bao nhiêu?
3. Vì sao không thể kết luận nguyên mẫu luôn đạt 60 FPS từ các dữ kiện này?

### Bài 2: Sửa một phép so sánh sai

Bạn A chạy `h = 1/30` trong 120 tick, bạn B chạy `h = 1/120` trong 120 tick. A kết luận bước nhỏ sai hơn vì vị trí cuối khác rất xa vị trí của A.

1. Hai lượt đã mô phỏng bao lâu?
2. Cần bao nhiêu tick ở `1/120` để so tại thời điểm của A?
3. Nếu có lệnh tại tick 60 trong cả hai lượt, còn vấn đề nào phải sửa?

### Bài 3: Ca khôi phục bị lệch

Một hệ thống lưu `tick`, `x`, `v`, cấu hình và seed ban đầu. Sau khi khôi phục ở tick 500, vị trí bắt đầu khác sau bước có nhiễu đầu tiên. Nêu dữ liệu còn thiếu có khả năng liên quan nhất và thiết kế kiểm tra để xác nhận. Không sửa bằng cách tắt nhiễu trong sản phẩm. Đầu ra: một trường cần bổ sung vào snapshot và quy trình so sánh từng tick có điều kiện đạt rõ ràng.

### Bài 4: Thiết kế phép thử không bị che lỗi

Dùng ca độc lập gồm 16 hạt, seed `12345`, cấu hình `BASE`, lịch `makeInputs(1200, 16)` và checkpoint sau 517 bước. Trong bản sao chương trình, mô phỏng lỗi chỉ lưu seed ban đầu bằng cách gán `resumed.rng = 12345` ngay sau `restore(saved)`. So snapshot sau từng bước tiếp diễn với world không ngắt, thay vì chỉ so ở cuối. Đầu ra: tên kiểm tra phải thất bại, `snapshot.tick` đầu lệch và ít nhất một trường lệch; cuối cùng phục hồi bản đúng và xác nhận ca đạt.

Đây là thử nghiệm trên mô phỏng đồ chơi. Không dùng thay đổi cố ý sai trong một dự án đang có người chơi hoặc trong file lưu thực tế.

<details>
<summary>Gợi ý đối chiếu sau khi tự làm</summary>

**Bài 1:** Hai tick dùng 2,4 ms, dư 1,2 ms. Bốn tick dùng 4,8 ms, vượt 1,2 ms. Chưa biết phân bố thời gian thực, chi phí các hệ thống còn lại, chờ đồng bộ, thiết bị hoặc số tick bù ở các frame khác. Con số mỗi tick trong đề là giả định của bài toán, không phải kết quả benchmark đã kiểm chứng.

**Bài 2:** A mô phỏng 4 giây; B mô phỏng 1 giây. B cần 480 tick để tới 4 giây. Lệnh tick 60 xảy ra ở 2 giây trong lượt A nhưng 0,5 giây trong lượt B; cần đặt lại lịch lệnh theo thời gian mô phỏng hoặc dùng ca không lệnh để nghiên cứu riêng sai số tích phân.

**Bài 3:** Trạng thái PRNG tại tick 500 có khả năng bị thiếu. Chạy hai world giống nhau đến tick đó, chụp đủ trạng thái, khôi phục một bản rồi so sau từng tick với bản chạy liên tục. So cả trạng thái PRNG trước/sau khi sinh nhiễu. Nếu chỉ thêm RNG vẫn lệch, kiểm tra các trạng thái khác chứ không mặc định đã giải quyết toàn bộ.

**Bài 4:** Kiểm tra khôi phục phải thất bại vì RNG bị đưa về đầu chuỗi. Với đúng dữ kiện và phép gán đã nêu, snapshot sau bước tiếp diễn đầu có `tick = 518`; trạng thái RNG và vị trí hạt ID 0 đã khác world chạy liên tục. Đó là bước xử lý lệnh ở tick 517, không phải lệnh tick 518. Hai world phát lại từ đầu vẫn có thể khớp, nên riêng kiểm tra ấy không bắt được lỗi khôi phục. Bỏ phép gán sai phải đưa ca về trạng thái đạt; tick cụ thể này không đại diện mọi kiểu hỏng snapshot.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mô phỏng có thể xác định nhưng vẫn sai luật chơi hoặc sai nghiệm vật lý?
2. Không có `NaN` sau 60 giây đã đủ chứng minh ổn định chưa? Cần thêm loại giới hạn nào?
3. Vì sao hash snapshot bằng nhau không thay thế hoàn toàn việc so trạng thái khi điều tra lỗi?
4. Với 40 mẫu, mỗi mẫu là trung bình 300 tick, P95 hạng gần nhất chọn mẫu thứ mấy sau sắp xếp? Nó có cho biết P95 của từng tick không?
5. Giảm `h` một nửa có tự động giữ nguyên thời điểm tác động của lịch lệnh theo tick không? Vì sao?
6. Vì sao cảnh 1.024 hạt độc lập không đủ làm bằng chứng hiệu năng cho 1.024 vật thể va chạm trong engine?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Tính xác định chỉ yêu cầu cùng dữ liệu tạo cùng diễn biến trong phạm vi đã chốt. Công thức tích phân hoặc luật sai vẫn có thể lặp lại chính xác; cần nghiệm đối chiếu và tiêu chí luật chơi riêng.
2. Chưa đủ: số hữu hạn vẫn có thể vượt xa miền chơi. Cần đo biên độ, vận tốc, năng lượng hoặc sai số ràng buộc trong thời lượng và miền đầu vào đã quy định; với ca này còn có kiểm tra sai số giải tích.
3. Hash rút gọn có khả năng trùng và không chỉ ra trường khác nhau. Dùng nó để khoanh tick, rồi đọc snapshot trước/sau và đầu vào để xác định nguyên nhân.
4. Chọn phần tử thứ `ceil(0,95 × 40) = 38`. Đó là P95 của trung bình theo lô; một tick chậm bị chia đều trong lô nên không suy ra phân vị từng tick.
5. Không. Thời điểm lệnh là `tick × h`; giữ nguyên tick trong khi giảm `h` khiến lệnh xảy ra sớm hơn theo giây mô phỏng. Cần chuẩn hóa lịch theo thời gian hoặc tách ca không lệnh khi so sai số.
6. Ví dụ không có tìm cặp, tiếp xúc, ràng buộc, ngủ/thức hay đồng bộ render. Cùng số lượng không đồng nghĩa cùng công việc; phải đo các cảnh tương tác đại diện trên bản dựng và thiết bị đích.

</details>

## Checklist nghiệm thu

- [ ] Ghi phiên bản mô hình, runtime, seed, trạng thái đầu và phạm vi yêu cầu tính xác định.
- [ ] Chốt đơn vị, `h`, hệ số, miền đầu vào và thời lượng bằng cả tick lẫn giây mô phỏng.
- [ ] Kiểm tra dữ liệu không hợp lệ và trùng `seq` bị từ chối trước khi thay đổi world.
- [ ] So snapshot sau từng tick của hai world độc lập với cùng lịch lệnh đã chuẩn hóa.
- [ ] Khôi phục checkpoint giữa lượt rồi kiểm tra phần tiếp diễn, bao gồm RNG và tính độc lập của bản sao.
- [ ] Đo giá trị lớn nhất của vị trí, vận tốc, năng lượng và so với envelope đã công bố.
- [ ] So các bước thời gian ở cùng thời điểm cuối; tách lịch lệnh khỏi biến nghiên cứu sai số.
- [ ] Chạy toàn bộ assertion chất lượng trước khi dùng bất kỳ số đo tốc độ nào để quyết định.
- [ ] Tách warm-up, ghi số mẫu, số tick mỗi lô và đặt tên đúng cho phân vị trung bình theo lô.
- [ ] Ghi ranh giới đo, điều kiện thiết bị và dữ liệu cần lưu khi lỗi; không suy benchmark đồ chơi thành FPS của engine.

## 10. Mẫu báo cáo ngắn nhưng đủ để tái hiện

Một báo cáo tốt có thể ngắn, miễn chứa những gì người khác cần để chạy lại. Mẫu đã điền dưới đây ghi một lượt kiểm chứng mã đồ chơi trong Node vm; các giá trị trạng thái là kết quả của ca cố định, không phải cam kết cho mọi engine. Muốn chấp nhận hiệu năng sản phẩm phải thêm cấu hình CPU, hệ điều hành cụ thể, chế độ nguồn và số đo từ tiến trình/bản dựng đích:

```text
Tên ca: toy-spring-passive-60s
Phiên bản mô hình: toy-spring-v1; mã ví dụ nguyên vẹn trong bài
Môi trường chạy minh họa: Node.js v24.24.0, Linux x64, ngữ cảnh Node vm
CPU và chế độ nguồn: không thu thập; không dùng ca này duyệt hiệu năng
Cấu hình: h=1/120, m=1, k=16, c=0.8, noise=0
Đầu vào: 32 hạt, seed=42, không có lệnh
Thời lượng: 7200 tick = 60 giây mô phỏng
Điều kiện đạt: hữu hạn, max|x|<=0.75m, max|v|<=3m/s,
               maxE/E0<=1.05, Ecuối/E0<1e-6
Kết quả một lượt kiểm chứng: max|x|=0.49408468168539305m,
  max|v|=1.7093281006843173m/s, maxE/E0=1; assertion Ecuối đạt
Phát lại/khôi phục: ca riêng 16 hạt, seed=12345, 1200 tick;
  so từng tick đạt, khôi phục checkpoint tick 517 đạt
Ranh giới benchmark: chỉ step, gồm PRNG và kiểm tra hữu hạn
Thống kê benchmark riêng: 40 trung bình theo lô, 300 tick/lô,
  warm-up 1000 tick; không công bố kết luận tốc độ thiết bị từ ngữ cảnh vm
Giới hạn: không va chạm, không render, chưa thử thiết bị khác
Ca trên không có assertion thất bại; nếu tái hiện lỗi, lưu seed,
  tick đầu lỗi, cấu hình và snapshot trước/sau vào báo cáo của lượt đó
```

Không chép kết quả của máy khác vào dòng “kết quả đo” của máy mình. Giữ lại cả ca thất bại đã được sửa như một kiểm tra hồi quy. Khi thay `h`, cách sắp thứ tự, công thức tích phân hoặc định dạng snapshot, chạy lại bộ kiểm tra trước khi so tốc độ.

## 11. Tổng kết

Độ ổn định trả lời “cảnh có giữ hành vi hợp lệ trong miền thử không”; tính xác định trả lời “cùng dữ liệu có tái tạo được cùng diễn biến theo hợp đồng không”; chi phí trả lời “mỗi lượng công việc đó tốn bao nhiêu tài nguyên”. Không thuộc tính nào thay thế hai thuộc tính còn lại.

Quy trình thực dụng là: chốt hợp đồng, dùng một mô hình nhỏ có tham chiếu, xác nhận đầu vào và giới hạn, kiểm tra phát lại cùng khôi phục, rồi mới đo nhiều mẫu. Sau cùng, lặp lại trên nguyên mẫu đầy đủ và thiết bị đích. Mục tiêu không phải một con số đẹp, mà là một quyết định có thể giải thích và kiểm chứng lại.

## Tài liệu tham khảo

- [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html): bước cố định, sub-step và trình tự mô phỏng; dùng để đối chiếu nguyên tắc khi tích hợp engine, không phải mã nguồn của mô hình đồ chơi.
- [Box2D FAQ: Determinism](https://box2d.org/documentation/md_faq.html): phạm vi bảo đảm tính xác định và lưu ý riêng về rollback. Luôn đối chiếu phiên bản engine đang sử dụng.
- [Node.js: Performance measurement APIs](https://nodejs.org/api/perf_hooks.html): API `performance.now()` được dùng để đo thời gian trong ví dụ.
