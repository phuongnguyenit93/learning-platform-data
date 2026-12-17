# Cập nhật với bước thời gian biến đổi và bước thời gian cố định

> **Trọng tâm bài học:** bước thời gian là khoảng thời gian mà một lần cập nhật **được phép mô phỏng**, không phải thời gian CPU đã tiêu tốn để chạy hàm đó. Chọn bước biến đổi hay cố định làm thay đổi số lần áp dụng luật, sai số tích phân, thời điểm nhận đầu vào và cách ứng xử khi máy không theo kịp. **Nguyên tắc cốt lõi:** chốt cách nhận, tích lũy và bỏ thời gian trước khi đối chiếu kết quả; không dùng ảnh vẽ để sửa ngược trạng thái mô phỏng. Đây là một hợp đồng của vòng lặp game, không chỉ là lựa chọn giữa hai giá trị truyền vào `update`.

## Mục tiêu học tập

- Phân biệt thời gian thực đo được, thời gian mô phỏng và thời gian dùng để trình bày.
- Giải thích khi nào nhân với `delta` giúp chuyển động đúng đơn vị nhưng chưa làm kết quả độc lập với cách chia bước.
- Xây dựng bộ tích lũy cho bước cố định, kể cả khung không có tick và khung có nhiều tick.
- Đối chiếu hai chính sách quá tải bằng số bước thực hiện và lượng thời gian bị bỏ, thay vì chỉ nhìn vị trí cuối.
- Thiết kế ca thử để tách lỗi của thuật toán tích phân khỏi lỗi điều phối hoặc lỗi đầu vào.

## 1. Đặt tên cho ba đường thời gian

### 1.1. Thời gian đo được giữa hai khung

Giả sử hai lần dựng hình nhận mốc thời gian đơn điệu `t0` và `t1`. Khoảng đo `wallDelta = t1 - t0` cho biết bao nhiêu thời gian thực đã trôi qua giữa chúng. Đơn vị đầu vào phải được chốt: mili giây từ một API cần được đổi thành giây trước khi nhân với vận tốc tính theo mét/giây.

Khoảng này có thể thay đổi vì tải CPU/GPU, lịch của hệ điều hành hoặc việc ứng dụng không được gọi trong một thời gian. Nó không chứng minh rằng game đã mô phỏng đầy đủ khoảng ấy. Một lần gọi sau khi tạm dừng cũng không tự cho biết có nên chạy bù toàn bộ thời gian nghỉ hay không.

### 1.2. Thời gian game chấp nhận mô phỏng

Có thể quyết định:

- Chấp nhận toàn bộ khoảng đo để mô phỏng.
- Chặn khoảng quá lớn theo giới hạn đã đặt.
- Chạy một số bước rồi giữ phần còn nợ cho khung sau.
- Chạy một số bước rồi bỏ phần nợ nguyên bước để tránh tiếp tục nghẽn.
- Khi đang pause, không đưa thời gian thực vào đồng hồ gameplay.

Các phương án này tạo ra **đường thời gian game khác nhau**. Nếu thực tế trôi qua một giây nhưng game chỉ mô phỏng 0,8 giây, không được báo rằng hệ thống đã giữ đúng tốc độ thời gian thực. Một giới hạn có ích vẫn cần được quan sát và kiểm thử.

### 1.3. Thời gian dùng để vẽ

Vẽ có thể lấy trạng thái mới nhất, hoặc nội suy giữa hai trạng thái mô phỏng để chuyển động bớt giật. Giá trị vẽ không trở thành vị trí có thẩm quyền của vật lý. Việc vẽ được nhiều ảnh trung gian không có nghĩa mô phỏng đã chạy thêm nhiều tick.

Trong mô hình nội suy hai snapshot của bài này, ảnh thường biểu diễn một thời điểm lùi lại gần một bước so với thời gian đã tích lũy. Đây là đánh đổi độ mượt với độ trễ trình bày, không phải một phép dự đoán tương lai miễn phí.

| Đại lượng | Câu hỏi cần trả lời | Chủ sở hữu |
| --- | --- | --- |
| Khoảng thời gian thực | Giữa hai lần được gọi đã trôi qua bao lâu? | Lớp nhận timestamp |
| Thời gian được chấp nhận | Game có định chạy theo toàn bộ khoảng đó không? | Chính sách vòng lặp |
| Thời gian mô phỏng | Đã thực hiện bao nhiêu bước và mỗi bước dài bao nhiêu? | Bộ cập nhật luật |
| Phần dư | Chưa đủ một bước cố định còn lại bao nhiêu? | Bộ tích lũy |
| Thời gian bị bỏ | Không mô phỏng phần nào, vì lý do gì? | Chính sách quá tải và số đo |
| Tư thế hiển thị | Vẽ vị trí nào từ snapshot đã có? | Lớp trình bày |

## 2. Bước biến đổi: truyền khoảng được chấp nhận vào một lần cập nhật

Với bước biến đổi, một vòng khung hình thường làm:

```text
đo khoảng thực
chọn khoảng được chấp nhận
đọc hoặc chuẩn hóa đầu vào
cập nhật mô phỏng một lần với khoảng ấy
vẽ kết quả
```

Nếu chấp nhận toàn bộ thời gian, `dt` có thể lần lượt là 0,016; 0,017; 0,015 rồi 0,250 giây. Hàm cập nhật cần có hợp đồng cho toàn bộ miền đó. Một thuật toán chỉ được thử ở 0,016 giây chưa có bằng chứng sẽ hoạt động tốt với bước lớn hơn nhiều.

### 2.1. Điều nhân với delta làm được

Với vận tốc **không đổi** `v`, cập nhật:

```text
x_mới = x_cũ + v × dt
```

cho độ dời đúng đơn vị. Nếu không có thay đổi vận tốc, va chạm, giới hạn hay sai số đáng kể, tổng độ dời phụ thuộc vào tổng thời gian. Thực hiện hai bước 0,01 giây có cùng công thức tổng như một bước 0,02 giây.

Nếu thay bằng `x += 0.1` mỗi khung, máy dựng nhiều khung hơn sẽ làm nhân vật đi xa hơn trên cùng thời gian thực. Nhân delta giải quyết lỗi “mét mỗi khung” bị nhầm thành “mét mỗi giây”.

### 2.2. Điều nhân với delta chưa bảo đảm

Xét cập nhật Euler bán ẩn với gia tốc không đổi:

```text
v_mới = v_cũ + a × dt
x_mới = x_cũ + v_mới × dt
```

Từ `x0 = 0`, `v0 = 0`, sau các bước `dt_i` có tổng `T`, kết quả vị trí là:

```text
x = (a / 2) × (T² + tổng(dt_i²))
```

Đây là suy ra trực tiếp từ quy tắc cập nhật của ví dụ, không phải công thức tổng quát cho mọi bộ tích phân. Nghiệm liên tục trong trường hợp này là `x_exact = a × T² / 2`. Phần chênh `a × tổng(dt_i²) / 2` cho thấy hai lịch khung có cùng tổng thời gian vẫn có thể cho vị trí khác nhau.

Với `a = 4 m/s²`, chạy trong một giây:

| Cách chia | Số lần cập nhật | Vị trí theo quy tắc trên | Nghiệm liên tục |
| --- | ---: | ---: | ---: |
| Một bước 1 giây | 1 | 4 m | 2 m |
| 10 bước 0,1 giây | 10 | 2,2 m | 2 m |
| 100 bước 0,01 giây | 100 | 2,02 m | 2 m |

Không sửa sai lệch này bằng cách bỏ delta. Cần chọn bộ tích phân, kích thước bước và yêu cầu sai số thích hợp. Trong một trường hợp đơn giản có nghiệm giải tích, ta có thể dùng công thức chính xác; game nhiều ràng buộc và tương tác không phải lúc nào cũng có lựa chọn ấy.

### 2.3. Bước lớn còn đổi thứ tự các cơ hội tương tác

Một vật di chuyển qua vùng tương tác rồi ra khỏi vùng trong cùng bước có thể không được phát hiện nếu luật chỉ kiểm tra vị trí cuối bước. Giảm bước có thể giảm nguy cơ, nhưng không chứng minh đã loại bỏ hoàn toàn. Khi luật yêu cầu bắt mọi giao cắt, cần phép kiểm tra trên đường đi hoặc một kỹ thuật phù hợp khác.

Tương tự, bộ đếm thời gian có thể vượt nhiều mốc trong một bước. Nếu code chỉ dùng một `if` để phát một sự kiện mỗi khung, game có thể bỏ sót các mốc. Ngược lại, dùng `while` không có giới hạn có thể phát một đợt hiệu ứng khổng lồ sau khi ứng dụng trở lại. Bước thời gian và chính sách sự kiện phải được thiết kế cùng nhau.

## 3. Bước cố định: tích lũy thời gian và chạy từng tick

Chọn `h = 0,01 giây` nghĩa là **mỗi lần mô phỏng** dùng đúng 0,01 giây. Nó không có nghĩa CPU gọi hàm theo lịch thời gian thực chính xác từng 10 mili giây, cũng không buộc game dựng hình ở 100 FPS.

Bộ tích lũy có thể được mô tả bằng:

```text
accumulator += khoảng_được_chấp_nhận
while accumulator >= h:
    simulate(h)
    accumulator -= h
render(trạng_thái_đã_có)
```

- Khung ngắn hơn `h` có thể không tạo tick nào.
- Khung dài có thể tạo nhiều tick trước khi vẽ một lần.
- Phần dư không bị tự động xóa; nó được chuyển sang khung sau.
- Số tick sau tổng thời gian đủ điều kiện là phần nguyên của `thời_gian / h`.

Ví dụ `h = 10 ms`, các khoảng vào là `[6, 6, 23] ms`:

| Khung | Phần dư trước | Thêm vào | Số tick | Phần dư sau |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0 | 6 | 0 | 6 |
| 2 | 6 | 6 | 1 | 2 |
| 3 | 2 | 23 | 2 | 5 |

Tổng 35 ms tạo ba tick, mô phỏng 30 ms và giữ 5 ms. Nếu mỗi khung đều bỏ phần chưa đủ 10 ms, cả hai khung đầu bị mất thời gian, kết quả thay đổi theo cách chia khung.

```mermaid
flowchart TD
    A["Nhận khoảng thời gian thực"] --> B["Xác minh đơn vị và miền giá trị"]
    B --> C["Áp dụng giới hạn thời gian nhận"]
    C --> D["Cộng vào bộ tích lũy"]
    D --> E{"Đủ một tick và còn ngân sách?"}
    E -->|Có| F["Giữ snapshot trước, mô phỏng đúng h"]
    F --> G["Trừ h và tăng số tick"]
    G --> E
    E -->|Không| H["Xử lý nợ theo chính sách đã chốt"]
    H --> I["Tính phần dư và tư thế hiển thị"]
    I --> J["Vẽ một lần, không sửa lại trạng thái luật"]
    J --> A
```

### 3.1. Cố định thời gian không đồng nghĩa kết quả chính xác tuyệt đối

Quay lại gia tốc 4 m/s²: 100 tick dài 0,01 giây vẫn cho `x = 2,02 m` theo quy tắc đã chọn. Kết quả này ổn định giữa các lịch dựng hình khi số tick và dữ kiện đầu vào giống nhau; nó vẫn khác nghiệm liên tục 2 m.

Cũng không thể từ “cùng h” suy ra tái lập bit-for-bit trên mọi nền tảng. Thứ tự xử lý, số thực, nguồn ngẫu nhiên, callback ngoài mô phỏng và đầu vào còn phải được kiểm soát. Bước cố định là một điều kiện thuận lợi để xây dựng replay; nó không tự hoàn tất thiết kế replay hoặc multiplayer.

### 3.2. Bước cuối rút ngắn là một lựa chọn khác

Có thể chia khoảng 35 ms thành `[10, 10, 10, 5] ms` để mô phỏng hết ngay. Thuật toán ấy có giới hạn trên cho bước nhưng không còn “mọi tick đều đúng 10 ms”. Nếu gọi đoạn 5 ms là tick giống các tick còn lại, các điều kiện dựa vào số tick có thể bị hiểu sai.

Cách chia thành bước nhỏ có phần cuối ngắn có thể phù hợp một bài toán. Cần gọi đúng hợp đồng, thay vì dùng nó như bằng chứng đã có một lịch fixed-tick thuần túy.

## 4. Quá tải là bài toán chính sách, không phải một vòng while dài hơn

Giả sử mô phỏng một tick mất trung bình `c` giây CPU và tick đại diện `h` giây game. Chỉ xét phần mô phỏng, để theo kịp lâu dài cần có năng lực xử lý trung bình tốt hơn lượng thời gian nó đại diện. Còn phải dành chỗ cho dựng hình, âm thanh và các công việc khác.

Khi một khung bị chậm, vòng lặp cố chạy nhiều tick bù. Nếu chạy bù làm khung sau lại chậm, nợ tiếp tục tăng. Một giới hạn số tick mỗi khung ngăn một lượt chiếm quá lâu, nhưng chưa quyết định phần nợ đi đâu.

| Chính sách | Điều giữ được | Điều phải chấp nhận |
| --- | --- | --- |
| Chạy hết nợ | Không chủ động bỏ thời gian đã nhận | Có thể chặn dựng hình quá lâu |
| Giới hạn lượt, giữ nợ | Có thể bù dần khi tải giảm | Game có thể tụt sau thời gian thực, độ trễ tăng |
| Giới hạn lượt, bỏ nợ nguyên tick | Không tích tụ vô hạn trong bộ tích lũy | Chủ động bỏ một phần thời gian gameplay |
| Chặn khoảng nhận đầu vào | Hạn chế tác động của một gián đoạn lớn | Một phần thời gian thực chưa từng được mô phỏng |
| Pause và đặt lại mốc đo | Không chạy bù thời gian được định nghĩa là nghỉ | Cần quy tắc pause/resume riêng |

Trong sản phẩm thật, lựa chọn phụ thuộc game. Một màn chơi cục bộ có thể chấp nhận ngắn hạn chạy chậm; một hệ thống đối chiếu thời gian bên ngoài có thể cần cách khôi phục khác. Không tự kéo dài đồng hồ gameplay để giả vờ đã xử lý đầy đủ một lượt đồng bộ mạng.

Mẫu dưới đây cố ý dùng **chặn khoảng nhận + giới hạn lượt + bỏ nợ nguyên tick**. Đây là chính sách minh họa, không phải khuyến nghị dùng nguyên xi cho mọi engine. Nó đếm riêng hai lượng bị bỏ để người học không nhầm kết quả thiếu thời gian thành lỗi tích phân.

## 5. Ví dụ hoàn chỉnh: phòng thử thời gian “Xe kéo đèn”

### 5.1. Hợp đồng của phép thử

Xe bắt đầu ở `x = 0 m`, `v = 0 m/s`, nhận gia tốc không đổi `a = 4 m/s²`. Chưa có va chạm, ngẫu nhiên, đầu vào người chơi hay giới hạn tốc độ. Cả hai chế độ dùng cùng Euler bán ẩn; khác biệt cần quan sát chỉ là cách chia thời gian.

Đầu vào của bộ điều phối là số **micro giây nguyên**. Lựa chọn này giúp phép đếm tick và phần dư của phòng thử rõ ràng; vị trí/vận tốc vẫn là số thực. Khi nối vào trình duyệt hoặc engine, lớp chuyển đổi timestamp phải có quy tắc giữ phần lẻ, không làm tròn độc lập mỗi khung rồi mặc định tổng thời gian vẫn giữ nguyên.

Các ca gồm:

1. Một giây chia thành 60 khung.
2. Cũng một giây chia thành 120 khung.
3. Một giây có một lần gián đoạn 250 ms.
4. Ca 3 nhưng giới hạn nhận 100 ms, tối đa năm tick 10 ms mỗi khung và bỏ nợ nguyên tick.
5. Một dãy chưa đủ tick, kiểm tra tư thế vẽ không sửa dữ liệu luật.
6. Đầu vào âm, không hữu hạn, không nguyên hoặc khác kiểu số phải bị từ chối trước khi đổi trạng thái. Một số nguyên ghi nhầm đơn vị vẫn có thể vượt qua kiểm tra kiểu, nên lớp tích hợp phải bảo vệ hợp đồng đơn vị.

Tất cả con số cấu hình của “Xe kéo đèn” là dữ liệu dạy học do bài tự đặt. Phòng thử không đo hiệu năng CPU, không có renderer và không mô phỏng một động cơ vật lý hoàn chỉnh.

### 5.2. Chương trình Node tự chứa

Lưu khối dưới thành `time-step-lab.cjs` trong thư mục thực hành của bạn và chạy `node time-step-lab.cjs`. Chương trình dùng thư viện chuẩn `node:assert/strict`, không cần package ngoài. Các lệnh lưu/chạy là hướng dẫn cho người học, không tác động tới kho nội dung.

```javascript
'use strict';
const assert = require('node:assert/strict');

const US_PER_SECOND = 1_000_000;
const MAX_CLOCK_US = 60 * US_PER_SECOND;

function integer(value, min, max, name) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(`${name} must be an integer in [${min}, ${max}]`);
  }
  return value;
}

function checkedAcceleration(value) {
  if (!Number.isFinite(value) || Math.abs(value) > 1000) {
    throw new RangeError('acceleration must be finite and within +/-1000');
  }
  return value;
}

function checkDelta(deltaUs, wallUs) {
  integer(deltaUs, 0, MAX_CLOCK_US, 'deltaUs');
  integer(wallUs + deltaUs, 0, MAX_CLOCK_US, 'wallUs');
}

function near(actual, expected, tolerance = 1e-9) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `expected ${actual} to be near ${expected}`);
}

// Chia chính xác tổng micro giây; các phần khác nhau tối đa 1 micro giây.
function distribute(totalUs, frames) {
  integer(totalUs, 0, MAX_CLOCK_US, 'totalUs');
  integer(frames, 1, 100_000, 'frames');
  const base = Math.floor(totalUs / frames);
  const remainder = totalUs % frames;
  return Array.from({ length: frames }, (_, i) => base + (i < remainder ? 1 : 0));
}

function makeVariable(acceleration = 4) {
  const a = checkedAcceleration(acceleration);
  let wallUs = 0;
  let updates = 0;
  let x = 0;
  let v = 0;

  function snapshot() {
    return Object.freeze({ wallUs, simulatedUs: wallUs, updates, x, v });
  }

  return Object.freeze({
    frame(deltaUs) {
      checkDelta(deltaUs, wallUs);
      const dt = deltaUs / US_PER_SECOND;
      v += a * dt;
      x += v * dt;
      wallUs += deltaUs;
      updates += 1;
      return snapshot();
    },
    snapshot
  });
}

function makeFixed({
  stepUs = 10_000,
  maxFrameUs = 1_000_000,
  maxSteps = 100,
  acceleration = 4
} = {}) {
  integer(stepUs, 1, MAX_CLOCK_US, 'stepUs');
  integer(maxFrameUs, 1, MAX_CLOCK_US, 'maxFrameUs');
  integer(maxSteps, 1, 100_000, 'maxSteps');
  const a = checkedAcceleration(acceleration);
  const h = stepUs / US_PER_SECOND;

  let wallUs = 0;
  let ticks = 0;
  let accumulatorUs = 0;
  let droppedFrameUs = 0;
  let droppedBacklogUs = 0;
  let x = 0;
  let v = 0;
  let previousX = 0;

  function snapshot() {
    return Object.freeze({
      wallUs,
      simulatedUs: ticks * stepUs,
      ticks,
      accumulatorUs,
      droppedFrameUs,
      droppedBacklogUs,
      x,
      v,
      previousX
    });
  }

  function sample() {
    const alpha = accumulatorUs / stepUs;
    return Object.freeze({
      alpha,
      x: previousX + (x - previousX) * alpha
    });
  }

  return Object.freeze({
    frame(deltaUs) {
      checkDelta(deltaUs, wallUs);
      wallUs += deltaUs;
      const acceptedUs = Math.min(deltaUs, maxFrameUs);
      droppedFrameUs += deltaUs - acceptedUs;
      accumulatorUs += acceptedUs;

      let stepsThisFrame = 0;
      while (accumulatorUs >= stepUs && stepsThisFrame < maxSteps) {
        previousX = x;
        v += a * h;
        x += v * h;
        ticks += 1;
        accumulatorUs -= stepUs;
        stepsThisFrame += 1;
      }

      // Chính sách của phòng thử: không giữ nợ nguyên tick sau giới hạn lượt.
      const wholeTicksLeft = Math.floor(accumulatorUs / stepUs);
      const skippedUs = wholeTicksLeft * stepUs;
      accumulatorUs -= skippedUs;
      droppedBacklogUs += skippedUs;

      assert.equal(wallUs,
        ticks * stepUs + accumulatorUs + droppedFrameUs + droppedBacklogUs);
      assert.ok(accumulatorUs >= 0 && accumulatorUs < stepUs);
      return Object.freeze({ stepsThisFrame, state: snapshot(), view: sample() });
    },
    snapshot,
    sample
  });
}

function runSchedule(loop, schedule) {
  for (const deltaUs of schedule) loop.frame(deltaUs);
  return loop.snapshot();
}

function variableExpected(schedule, a = 4) {
  const seconds = schedule.map(us => us / US_PER_SECOND);
  const total = seconds.reduce((sum, dt) => sum + dt, 0);
  const squares = seconds.reduce((sum, dt) => sum + dt * dt, 0);
  return a * (total * total + squares) / 2;
}

const sixty = distribute(1_000_000, 60);
const oneTwenty = distribute(1_000_000, 120);
const hitch = distribute(750_000, 45);
hitch.splice(20, 0, 250_000);
assert.equal(hitch.reduce((sum, value) => sum + value, 0), 1_000_000);

const rows = [];
for (const [name, schedule] of [
  ['60 render frames', sixty],
  ['120 render frames', oneTwenty],
  ['one 250 ms hitch', hitch]
]) {
  const variable = runSchedule(makeVariable(), schedule);
  const fixed = runSchedule(makeFixed(), schedule);
  near(variable.x, variableExpected(schedule));
  near(variable.v, 4);
  assert.equal(fixed.ticks, 100);
  assert.equal(fixed.simulatedUs, 1_000_000);
  assert.equal(fixed.accumulatorUs, 0);
  assert.equal(fixed.droppedFrameUs + fixed.droppedBacklogUs, 0);
  near(fixed.x, 2.02);
  near(fixed.v, 4);
  rows.push({
    schedule: name,
    renderFrames: schedule.length,
    variableX: variable.x.toFixed(9),
    fixedTicks: fixed.ticks,
    fixedX: fixed.x.toFixed(9)
  });
}
console.table(rows);

const limited = runSchedule(makeFixed({
  maxFrameUs: 100_000,
  maxSteps: 5
}), hitch);
assert.equal(limited.ticks, 80);
assert.equal(limited.simulatedUs, 800_000);
assert.equal(limited.droppedFrameUs, 150_000);
assert.equal(limited.droppedBacklogUs, 50_000);
assert.equal(limited.accumulatorUs, 0);
near(limited.x, 1.296);
near(limited.v, 3.2);
console.log('Limited policy:', limited);

const fractions = makeFixed();
assert.equal(fractions.frame(6000).stepsThisFrame, 0);
assert.equal(fractions.frame(6000).stepsThisFrame, 1);
assert.equal(fractions.frame(23_000).stepsThisFrame, 2);
assert.equal(fractions.snapshot().accumulatorUs, 5000);
const beforeSample = fractions.snapshot();
const view = fractions.sample();
near(view.alpha, 0.5);
near(view.x, 0.0018);
near(beforeSample.x, 0.0024);
assert.deepEqual(fractions.snapshot(), beforeSample);
assert.ok(Object.isFrozen(view));

for (const factory of [makeVariable, makeFixed]) {
  const loop = factory();
  const before = loop.snapshot();
  for (const invalid of [-1, NaN, Infinity, 0.5, '10000']) {
    assert.throws(() => loop.frame(invalid), RangeError);
    assert.deepEqual(loop.snapshot(), before);
  }
}
assert.throws(() => makeFixed({ stepUs: 0 }), RangeError);
assert.throws(() => makeFixed({ maxSteps: 0 }), RangeError);
assert.throws(() => makeVariable(Infinity), RangeError);
console.log('PASS: schedules, overload ledger, remainders, pure rendering and rejection');
```

### 5.3. Đọc kết quả thay vì chọn con số đẹp hơn

Trong ba ca không bỏ thời gian, chế độ fixed đều chạy 100 tick và cho vị trí 2,02 m. Bảng variable có vị trí khác giữa các lịch. Ca có gián đoạn làm `tổng(dt²)` lớn lên, nên chênh lệch của quy tắc Euler đang dùng tăng. Không vì fixed ổn định hơn ở phép thử này mà kết luận mọi thuật toán variable đều sai hoặc fixed đã có độ chính xác tuyệt đối.

Ca giới hạn cố ý cho kết quả:

| Số đo | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Thời gian thực đầu vào | 1.000 ms | Tổng lịch vẫn là một giây |
| Tick thực hiện | 80 | Mỗi tick đại diện 10 ms |
| Thời gian mô phỏng | 800 ms | Chỉ phần này tác động vào `x`, `v` |
| Bị chặn trước tích lũy | 150 ms | Từ khoảng 250 ms chỉ nhận 100 ms |
| Nợ nguyên tick bị bỏ | 50 ms | Sau khi đạt giới hạn năm lượt |
| Phần dư cuối | 0 ms | Tổng sau cùng rơi đúng biên tick |
| Vị trí cuối | 1,296 m | Kết quả của 80 tick, không phải 100 |

Đẳng thức kiểm tra là:

```text
thực_đo = đã_mô_phỏng + phần_dư + bỏ_trước_tích_lũy + bỏ_do_ngân_sách
```

Đẳng thức này không chứng minh luật chuyển động đúng; nó chỉ phát hiện thời gian biến mất hoặc được đếm thêm trong bộ điều phối. Cần cả đối chiếu vị trí/vận tốc và đối chiếu sổ thời gian.

### 5.4. Vì sao thiết kế mẫu như vậy?

**Cùng bộ tích phân ở hai chế độ:** nếu một bên dùng nghiệm giải tích và bên kia dùng Euler, khác biệt kết quả sẽ không chỉ đến từ cách chia bước. Giữ cùng công thức giúp thu hẹp câu hỏi thử.

**Lịch thời gian là dữ liệu:** không dùng thời gian CPU để chạy bài kiểm tra. Máy nhanh hay chậm đều cung cấp cùng một dãy số vào bộ điều phối. Ca thử vì thế kiểm tra thuật toán chứ không phải vô tình benchmark máy đang chạy.

**Đếm tick/phần dư bằng số nguyên:** mốc như 35 ms được đối chiếu chính xác với tick 10 ms trong miền phòng thử. Không cần thêm một epsilon tùy tiện vào điều kiện `while` để vô tình mô phỏng trước thời gian đã nhận. Việc chuyển timestamp thực thành đơn vị nguyên vẫn là một trách nhiệm riêng khi tích hợp.

**Trạng thái không bị vẽ sửa:** `sample()` trả kết quả mới và không ghi vào `x`. Điều này giữ được phép đối chiếu fixed ở các tốc độ render khác nhau. Phần mềm có renderer thật phải giữ cùng ranh giới, kể cả khi đối tượng hiển thị trông giống đối tượng mô phỏng.

**Giới hạn rõ phạm vi:** mẫu giới hạn tổng đồng hồ trong 60 giây, gia tốc trong ±1000 và cấu hình số bước trong miền nhỏ để minh họa an toàn. Đây không phải giới hạn engine. Nếu bỏ các ràng buộc, cần kiểm tra lại tràn số, độ chính xác và chính sách tài nguyên chứ không chỉ xóa kiểm tra đầu vào.

### 5.5. Trường hợp biên cần nhận diện

- `deltaUs = 0`: không tiến thời gian; variable vẫn có một lần gọi, fixed không chạy tick mới. Không được dùng số lần gọi variable làm đồng hồ gameplay.
- `deltaUs < 0`, `NaN` hoặc `Infinity`: từ chối trước khi thay đổi `wallUs`, tích lũy hoặc trạng thái chuyển động.
- Chưa đủ một tick: giữ phần dư; không tạo một bước ngắn giả làm tick cố định.
- Nhiều tick trong một khung: mỗi tick có snapshot trước/sau riêng; không chỉ tăng bộ đếm rồi mô phỏng một lần với `h × số_tick`.
- Hết ngân sách: sổ thời gian phải cho thấy lượng bị bỏ. Nếu thay thành giữ nợ, điều kiện `accumulator < h` và cách tính `alpha` cần được thiết kế lại.
- Pause/resume: mẫu chưa có API pause. Lớp tích hợp phải loại thời gian nghỉ hoặc đặt lại mốc đo theo luật; không cứ truyền khoảng nghỉ vào rồi gọi nó là một hitch thông thường.

## 6. Đầu vào, sự kiện và renderer cần cùng tôn trọng tick

### 6.1. Một lần nhấn không phải một lần mỗi tick chạy bù

Nếu một khung nhận thao tác “mở cửa” và chạy bốn tick bù, không được vô tình mở cửa bốn lần. Cần phân biệt:

- **Trạng thái giữ:** ví dụ trục di chuyển đang là `+1`, có thể được dùng cho các tick cho tới khi thay đổi.
- **Lệnh cạnh:** một lần nhấn tương ứng một lệnh có danh tính/đích tick theo chính sách đã chọn.
- **Sự kiện kết quả:** luật đã chấp nhận hành động ở tick nào và tạo hệ quả gì.

Phép thử xe trong bài không có đầu vào để tránh che khuất sai lệch do bước thời gian. Khi thêm đầu vào, cần cung cấp cùng **lịch lệnh mô phỏng**, không chỉ cùng thao tác theo từng render frame. Nếu lấy đầu vào ở khung render khác nhau, số liệu khác có thể đến từ cách lấy mẫu chứ không phải bộ tích phân.

### 6.2. Sự kiện gameplay không chạy lại khi nội suy

Nếu một tick đã ghi nhận nhặt vật phẩm, vẽ năm ảnh trung gian không tạo thêm năm quyền thưởng. Hiệu ứng có thể được làm mượt riêng, còn điểm số đọc từ snapshot mới nhất. Một snapshot trình bày ở quá khứ không được ghi lùi số dư hay trạng thái nhiệm vụ.

### 6.3. Dùng lịch của engine thay vì vô tình dựng hai đồng hồ mô phỏng

Godot phân biệt physics tick với khung dựng hình và có cơ chế nội suy giữa trạng thái trước/sau. Khi dùng vật lý của engine, cần đặt phần luật liên quan vào luồng cập nhật thích hợp và đọc tài liệu đúng phiên bản, không tự lấy render delta để bước vật lý thêm lần nữa. [Tài liệu Godot về physics tick và rendered frame](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html).

Unity có các giá trị thời gian theo game và theo thời gian thực, cùng giới hạn cho những biến thiên được báo cáo. Khi so sánh số đo hoặc xử lý pause, cần xác định đại lượng đang dùng có chịu time scale và giới hạn hay không, thay vì coi mọi delta là số đo thực chưa qua xử lý. [Unity 6.0: Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations).

Trong trình duyệt, `requestAnimationFrame` là lịch gọi trước repaint, không phải bảo đảm fixed tick. Callback có thể ngừng khi tab ở nền. Khi trở lại, ứng dụng cần chính sách với khoảng gián đoạn và mốc đo cũ; không nên mặc định toàn bộ thời gian vắng mặt là thời gian gameplay phải chạy bù. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame).

## 7. Chọn chiến lược theo loại công việc

Không nhất thiết mọi hệ thống trong game phải dùng cùng một kiểu delta. Điều cần giữ là ai sở hữu trạng thái và khi nào dữ liệu được trao đổi.

| Loại công việc | Hướng lựa chọn cần xem xét | Câu hỏi phải kiểm chứng |
| --- | --- | --- |
| Luật/vật lý có tương tác nhạy với bước | Fixed tick hoặc cơ chế bước của engine | Kích thước bước có đủ cho tốc độ, ràng buộc và khả năng xử lý không? |
| Chuyển động rất đơn giản, không tương tác | Variable có thể đủ | Công thức và giới hạn có giữ đúng hành vi khi khung chậm không? |
| Camera/hiệu ứng theo hình ảnh | Theo render, có thể làm mượt | Có đang sửa ngược trạng thái luật hoặc phụ thuộc FPS ngoài ý muốn không? |
| UI khi gameplay pause | Đồng hồ không bị pause theo chính sách UI | Người dùng có còn thao tác được và có nhầm với thời gian trận không? |
| Replay | Tick/lệnh/nguồn dữ liệu được chốt | Cùng dữ liệu có tái tạo cùng kết quả trong miền đã cam kết không? |
| Đếm hạn theo một dịch vụ bên ngoài | Mốc thời gian có thẩm quyền riêng | Có đang suy thời gian bên ngoài từ số tick bị chậm hoặc bị bỏ không? |

Một nguyên mẫu có thể bắt đầu đơn giản. Khi đổi chiến lược, lưu lại cấu hình, kết quả chuẩn và ca khung chậm. Không đổi `h` giữa phiên chỉ vì máy yếu rồi giả định tất cả thông số lực, damping, đếm tick và replay vẫn giữ nghĩa.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng thời gian CPU chạy hàm cập nhật làm bước mô phỏng | Máy tính nhanh tạo bước ngắn hơn dù cùng khoảng thời gian thực đã trôi qua; kết quả phụ thuộc chi phí tính toán | Nhận timestamp đơn điệu ở ranh giới vòng lặp; tách thời gian đo giữa khung khỏi số đo chi phí chạy hàm |
| Bỏ delta để hai lịch Euler có cùng vị trí | Trộn sai số tích phân với lỗi đơn vị; vật lại tiến theo số lần gọi thay vì thời gian | Giữ đơn vị vận tốc/gia tốc, so cùng tổng thời gian và cùng bộ tích phân; đổi bước hoặc thuật toán theo yêu cầu sai số |
| Gọi một tick cố định cho mỗi render frame | Nhầm tần số gọi với kích thước bước; 120 khung tạo gấp đôi thời gian game so với 60 khung | Tích lũy khoảng được chấp nhận, chạy không/một/nhiều tick rồi vẽ một lần; thử hai lịch có cùng tổng thời gian |
| Xóa phần dư sau mỗi khung hoặc mô phỏng phần dư như một tick đầy đủ | Làm mất thời gian hoặc mô phỏng trước lượng đã nhận; các mốc theo tick mất nghĩa | Giữ phần chưa đủ bước cho khung sau; nếu muốn bước cuối rút ngắn thì ghi rõ đó là hợp đồng khác |
| Chặn delta hoặc bỏ nợ nhưng chỉ báo tổng thời gian thực | Vị trí chậm bị chẩn đoán nhầm thành lỗi vật lý; không biết phần thời gian nào biến mất | Ghi riêng thời gian thực, đã mô phỏng, phần dư và từng loại bị bỏ; kiểm tra đẳng thức sổ thời gian |
| Khi giữ nợ, dùng ngay phần tích lũy chia h làm alpha | Bộ tích lũy có thể lớn hơn h, khiến alpha vượt 1; phép vẽ trở thành ngoại suy ngoài hai snapshot | Thiết kế riêng cách trình bày khi tụt sau; không áp công thức nội suy dựa trên bất biến phần dư nhỏ hơn h khi bất biến ấy không còn đúng |
| Áp một lần nhấn hoặc một quyền thưởng ở mọi tick chạy bù và mọi lần vẽ | Nhầm ý định một lần với trạng thái giữ; hệ quả xuất hiện nhiều lần chỉ vì render chậm hoặc vẽ nhiều ảnh | Xếp lệnh cạnh vào hàng chờ, tiêu thụ theo chính sách tick một lần; phát sự kiện từ mô phỏng, renderer chỉ đọc snapshot |
| Truyền cả khoảng pause vào như khung gameplay kế tiếp | Chạy bù thời gian nghỉ ngoài ý định, có thể hết lượt hoặc phát hàng loạt sự kiện ngay khi tiếp tục | Chốt đồng hồ nào dừng; đặt lại mốc đo ở resume và giữ/xóa phần dư theo chính sách đã công bố; thử một khoảng nghỉ dài |

## Bài thực hành

### Bài 1. Đối soát bộ tích lũy

Một bộ fixed dùng `h = 20 ms`, không chặn thời gian và không giới hạn số tick. Các khung nhận `[7, 18, 45, 10] ms`. Hãy lập bảng phần dư trước/sau và số tick của từng khung; nêu tổng thời gian mô phỏng và phần dư cuối. Nếu chương trình xóa phần dư sau mỗi khung, hãy tính tổng tick sai và giải thích vì sao kết quả phụ thuộc render.

### Bài 2. Phân biệt sai số chia bước với thiếu thời gian

Một vật bắt đầu `x = 0`, `v = 0`, gia tốc `a = 2 m/s²`, cập nhật Euler bán ẩn như bài. So sánh lịch A `[0,5; 0,5] giây` với lịch B `[0,25; 0,25; 0,25; 0,25] giây`.

1. Tính `v` và `x` cuối của từng lịch.
2. Đối chiếu nghiệm liên tục sau một giây.
3. Nếu fixed dùng `h = 0,25 giây` và không bỏ thời gian, số tick/vị trí cuối của cả hai lịch render là gì?
4. Nêu vì sao cùng vị trí fixed ở câu 3 chưa chứng minh độ chính xác tuyệt đối.

### Bài 3. Chốt chính sách khi khung bị chậm

Bộ fixed có `h = 10 ms`, `maxFrame = 100 ms`, `maxSteps = 4`, phần dư ban đầu `7 ms`. Nó nhận hai khoảng liên tiếp `[145, 8] ms`, không có pause. Dùng chính sách bỏ nợ nguyên tick của chương trình mẫu.

Lập bảng gồm: thời gian được nhận, thời gian bị chặn đầu vào, tick thực hiện, nợ nguyên tick bị bỏ, phần dư. Kiểm tra đẳng thức thời gian cho cả hai khung, có tính phần dư 7 ms ban đầu. Sau đó nêu điều gì phải đổi nếu nhóm quyết định **giữ nợ** thay vì bỏ nợ; không cần viết một engine mới.

### Bài 4. Lệnh một lần, pause và nội suy

Một nguyên mẫu khác dùng fixed tick dài **10 ms**, không chặn khoảng nhận và không giới hạn số tick. Xe chuyển động với vận tốc không đổi **2 m/s**, ban đầu vị trí mô phỏng và snapshot trước đều bằng 0; bộ tích lũy rỗng. Bốn khoảng gameplay lần lượt là **[6, 6, 28, 5] ms**.

- Trước xử lý khung 1, lệnh cạnh E1 được đưa vào hàng chờ. Trước xử lý khung 3, lệnh E2 được đưa vào. Mỗi lệnh được áp dụng đúng một lần ở tick đầu tiên sau khi nó vào hàng chờ. Hai lệnh chỉ ghi sự kiện đổi biểu tượng, không đổi chuyển động.
- Giữa khung 2 và 3 có **2.000 ms pause**. Bộ nhận thời gian đặt lại mốc ở resume, loại hoàn toàn thời gian nghỉ và giữ nguyên phần dư 2 ms. Khoảng 28 ms đã là phần gameplay sau khi loại nghỉ, không phải toàn bộ khoảng timestamp thô.
- Cuối mỗi khung, renderer đọc một lần theo công thức `previousX + (x - previousX) × alpha`, với `alpha = phần_dư / h`. Sau lần vẽ khung 3, gọi thêm `sample()` hai lần mà không nhận thời gian hay lệnh mới.

Yêu cầu:

1. Lập bảng tick mới, tổng tick, phần dư, vị trí mô phỏng, vị trí vẽ và tick nhận E1/E2 ở từng khung.
2. Đếm tổng tick, số lần áp lệnh và số lần đọc trình bày. Nêu trạng thái nào không được đổi do hai lần đọc thêm.
3. Nếu lỗi resume đưa thêm 2.000 ms pause vào gameplay, tính số tick và vị trí mô phỏng cuối bị sai, với giả định vẫn không chặn/giới hạn. Đề xuất ba assertion hồi quy để bắt ba loại lỗi: pause, lệnh bị lặp và renderer sửa mô phỏng.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.**

| Khung | Dư trước | Thêm | Tick | Dư sau |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0 ms | 7 ms | 0 | 7 ms |
| 2 | 7 ms | 18 ms | 1 | 5 ms |
| 3 | 5 ms | 45 ms | 2 | 10 ms |
| 4 | 10 ms | 10 ms | 1 | 0 ms |

Tổng đầu vào 80 ms, bốn tick mô phỏng 80 ms, không còn dư. Nếu mỗi khung bắt đầu từ dư 0 và bỏ phần dư, số tick là `[0, 0, 2, 0]`, tổng hai tick/40 ms. Không phải máy đã nhận ít thời gian hơn, mà bộ điều phối tự làm mất những phần lẻ đáng lẽ phải cộng dồn.

**Bài 2.** Với A: sau bước đầu `v = 1`, `x = 0,5`; sau bước sau `v = 2`, `x = 1,5`. Với B: vận tốc lần lượt `0,5; 1; 1,5; 2`, các độ dời là `0,125; 0,25; 0,375; 0,5`; tổng `x = 1,25 m`. Nghiệm liên tục là `x = aT²/2 = 1 m`, `v = 2 m/s`.

Fixed có h bằng 0,25 giây thực hiện bốn tick ở cả hai lịch, cho `x = 1,25 m`. Hai kết quả fixed giống nhau vì cùng chuỗi bốn bước, nhưng vẫn lệch nghiệm liên tục 0,25 m. Nếu h nhỏ hơn hoặc bộ tích phân khác, cần dự đoán và thử lại theo thuật toán mới.

**Bài 3.**

| Khung | Nhận sau chặn | Bỏ trước tích lũy | Tick | Bỏ nợ | Dư sau |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1: 145 ms | 100 ms | 45 ms | 4 | 60 ms | 7 ms |
| 2: 8 ms | 8 ms | 0 ms | 1 | 0 ms | 5 ms |

Khung 1 bắt đầu có 7 ms, nên sau cộng nhận là 107 ms; mô phỏng 40 ms còn 67 ms; bỏ sáu tick/60 ms, giữ 7 ms. Khung 2 có 15 ms nên chạy thêm một tick và giữ 5 ms.

Kiểm tra cả đoạn: `7 + 145 + 8 = 50 + 5 + 45 + 60 = 160 ms`. Vế trái gồm phần dư đầu cùng tổng thực đo; vế phải gồm mô phỏng mới, phần dư cuối và hai loại bị bỏ. Nếu giữ nợ, sau khung đầu còn 67 ms chứ không còn 7 ms. Cần cho phép bộ tích lũy lớn hơn h, theo dõi độ tụt sau và thiết kế việc trình bày; không lấy `alpha = 67/10 = 6,7` rồi gọi đó là nội suy giữa hai snapshot kề nhau. Cũng phải quyết định cách cấp tick/lệnh khi khung sau vẫn còn nợ.

**Bài 4.** Mỗi tick tăng vị trí đúng `2 × 0,010 = 0,020 m`. Vị trí trước được giữ ngay trước từng tick, không giữ nguyên từ đầu render frame có nhiều tick.

| Khung | Khoảng gameplay | Tick mới | Tổng tick | Dư cuối | x mô phỏng | previousX | alpha | x vẽ | Lệnh được áp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 6 ms | 0 | 0 | 6 ms | 0 m | 0 m | 0,6 | 0 m | Chưa có; E1 còn chờ |
| 2 | 6 ms | 1 | 1 | 2 ms | 0,020 m | 0 m | 0,2 | 0,004 m | E1 ở tick 1 |
| 3 | 28 ms | 3 | 4 | 0 ms | 0,080 m | 0,060 m | 0 | 0,060 m | E2 ở tick 2; tick 3–4 không áp lại |
| 4 | 5 ms | 0 | 4 | 5 ms | 0,080 m | 0,060 m | 0,5 | 0,070 m | Không có |

Tổng cộng có **4 tick**, **2 lần áp lệnh** và **6 lần đọc trình bày**: bốn lần ở cuối khung cùng hai lần thêm. Hai lần đọc thêm sau khung 3 đều trả x vẽ 0,060 m; không được đổi số tick, x mô phỏng, phần dư, hàng chờ hay số sự kiện đã xác nhận. Vẽ chậm hơn trạng thái mới nhất một phần bước là tính chất của sơ đồ nội suy đang chọn, không phải lý do ghi x vẽ trở lại mô phỏng.

Thời gian gameplay đúng là `6 + 6 + 28 + 5 = 45 ms = 4 × 10 + 5`. Nếu cộng cả nghỉ, tổng sai là 2.045 ms, tạo **204 tick**, còn dư 5 ms và x mô phỏng **4,080 m**; tức 200 tick thừa so với kết quả đúng. Lỗi này không cần máy xử lý chậm để xuất hiện: chỉ cần lớp nhận thời gian đưa sai khoảng vào.

Ba assertion hồi quy có thể viết theo hợp đồng của nguyên mẫu:

- Sau lịch có pause, `ticks === 4`, `accumulatorMs === 5` và x gần 0,080 m; so thêm với lịch tương đương không pause. Điều này bắt việc tính cả thời gian nghỉ.
- Nhật ký nhận lệnh phải đúng `[{ id: 'E1', tick: 1 }, { id: 'E2', tick: 2 }]`; số lần nhận E2 không đổi khi khung 3 chạy ba tick. Điều này bắt việc dùng lại cờ nhấn cho mỗi tick chạy bù.
- Lấy snapshot mô phỏng trước hai lần `sample()`, rồi đối chiếu snapshot sau bằng so sánh sâu; cả hai kết quả đọc là x gần 0,060 m. Điều này bắt renderer làm thay đổi trạng thái thay vì chỉ tính giá trị vẽ.

</details>

## Câu hỏi tự kiểm tra

1. Nếu mỗi lời gọi cập nhật đều nhận h bằng 10 ms, vì sao chưa thể kết luận game chạy đúng tốc độ khi render tăng từ 60 lên 120 khung mỗi giây?
2. Vì sao nhân vận tốc với delta sửa được lỗi đơn vị nhưng không làm mọi mô phỏng gia tốc độc lập với cách chia khung?
3. Bỏ nợ nguyên tick khác gì với giữ nợ, và chỉ số nào phải được công bố để phân biệt hai chính sách?
4. Nếu tổng thời gian được mô phỏng bằng nhau và h bằng nhau, đã đủ để cam kết replay bit-for-bit trên mọi nền tảng chưa? Vì sao?
5. Trong nội suy hai snapshot, khi phần dư bằng 0, vì sao renderer trả vị trí trước thay vì vị trí mới nhất? Nó có được ghi vị trí ấy vào dữ liệu luật không?
6. Một khung nhận một lần nhấn và cần chạy bốn tick bù. Vì sao chỉ chuyển cờ nhấn từ render sang mô phỏng mà không có quy tắc tiêu thụ vẫn có thể sai?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. h chỉ xác định thời gian **một tick đại diện**, không xác định số tick được cấp. Nếu cứ chạy một tick mỗi render frame, tổng thời gian mô phỏng tăng theo số khung. Cần bộ tích lũy hoặc lịch engine phù hợp để cấp số tick từ khoảng gameplay được chấp nhận.
2. Nhân delta làm vận tốc có đơn vị mét/giây tạo độ dời tính theo mét. Nhưng trong Euler bán ẩn, vận tốc mới đã tăng trước khi nhân với bước; tổng sai số vị trí phụ thuộc tổng bình phương các bước. Tương tác, giới hạn và lấy mẫu đầu vào còn có thể làm kết quả khác thêm.
3. Giữ nợ để lại phần chưa mô phỏng cho các khung sau và có thể làm game tụt sau; bỏ nợ chủ động không mô phỏng phần ấy. Phải công bố thời gian thực, tick/thời gian đã mô phỏng, nợ hoặc phần dư còn lại và các lượng bị bỏ. Chỉ số tick hoặc FPS riêng lẻ không mô tả đầy đủ chính sách.
4. Chưa. Còn cần cùng trạng thái ban đầu, lệnh theo tick, thứ tự xử lý, nguồn ngẫu nhiên, cách tính số và các dữ kiện ngoài mô phỏng trong miền cam kết. h cố định giúp chốt chuỗi bước nhưng không tự đồng nhất các nguồn sai khác ấy.
5. Công thức đang vẽ giữa snapshot trước và hiện tại bằng alpha; alpha bằng 0 chọn đầu trước của đoạn. Đây là lựa chọn trình bày có độ trễ để nối các tick, không phải một tick mới hay thay đổi luật. Ghi ngược kết quả ấy sẽ làm mô phỏng lùi lại và phụ thuộc số lần vẽ.
6. Nếu bốn tick cùng đọc cờ còn bật, một ý định sẽ thành bốn hành động. Cần phân biệt trạng thái giữ với lệnh cạnh, xác định tick nhận và xóa/đánh dấu lệnh sau lần tiêu thụ. Hiệu ứng tiếp nhận sự kiện kết quả cũng không được tạo lại quyền hành động.

</details>

## Checklist nghiệm thu bước thời gian

- [ ] Ghi rõ đơn vị và ý nghĩa của timestamp, delta được nhận và h; không dùng chi phí CPU thay cho thời gian gameplay.
- [ ] Từ chối delta âm, không hữu hạn hoặc sai miền trước khi thay đổi đồng hồ hay trạng thái.
- [ ] Thử lịch có tổng thời gian như nhau ở nhiều tốc độ render và đối chiếu số tick theo chính sách đã chốt.
- [ ] Có ca chưa đủ h và ca nhiều tick; giữ phần dư và cập nhật snapshot trước ở từng tick.
- [ ] Đối chiếu kết quả tích phân với công thức hoặc trace chuẩn, tách sai số chia bước khỏi thời gian bị bỏ.
- [ ] Ghi và kiểm tra đẳng thức thời gian gồm mô phỏng, dư/nợ và từng loại bị bỏ.
- [ ] Giới hạn công việc khi khung chậm có chính sách giữ/bỏ nợ rõ, kèm ca gián đoạn lớn.
- [ ] Xác định pause/time scale/resume tác động tới đồng hồ nào; thử nghỉ dài mà không vô tình chạy bù.
- [ ] Lệnh cạnh được tiêu thụ theo tick đúng một lần, không bị lặp trong khung chạy bù.
- [ ] Renderer chỉ đọc snapshot; gọi thêm nội suy không đổi luật, số tick hoặc số sự kiện.
- [ ] Khi nối engine, lưu h, phiên bản và lịch cập nhật thực tế; không vô tình bước vật lý engine thêm bằng render delta.

## Ghi nhớ trước khi tích hợp

Bước biến đổi đưa kích thước khoảng được chấp nhận vào từng lần cập nhật. Bước cố định chia thời gian thành các tick có kích thước đã chốt và cần quản lý phần dư. Cả hai đều phải có miền delta hợp lệ, chính sách khi quá tải và ranh giới với đầu vào/trình bày.

Khi một kết quả khác dự kiến, hãy hỏi theo thứ tự: đã nhận bao nhiêu thời gian, đã bỏ bao nhiêu, đã thực hiện bao nhiêu tick, dùng bộ tích phân nào, nhận lệnh ở đâu, và renderer có sửa luật hay không. Chỉ nhìn FPS hoặc chỉ thấy nhân vật “có vẻ mượt” không trả lời đủ các câu hỏi ấy.

## Tài liệu tham khảo

- [Godot Engine — Introduction: Physics ticks and rendered frames](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): đối chiếu tick vật lý, khung render và nội suy giữa snapshot. Nhánh `stable` có thể đổi; khi áp dụng cần chọn đúng phiên bản dự án.
- [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations): đối chiếu thời gian game, thời gian thực và chính sách giới hạn biến thiên; không suy rằng code phòng thử tái hiện nguyên vòng lặp của Unity.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra cách nhận timestamp, tính chất callback theo repaint và hành vi khi tab ở nền; dùng để xây lớp nhận thời gian cho một nguyên mẫu web.
