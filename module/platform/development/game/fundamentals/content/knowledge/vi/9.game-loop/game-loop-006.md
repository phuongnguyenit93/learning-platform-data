# Tích lũy thời gian và nội suy trạng thái hiển thị

> **Trọng tâm bài học:** nối sổ thời gian, hai snapshot mô phỏng và ảnh nội suy để chuyển động được trình bày liên tục mà không đổi luật chơi. **Nguyên tắc cốt lõi:** mọi thời gian phải có nơi đối soát, mọi đầu mút phải cùng danh tính và hệ quy chiếu, còn renderer chỉ đọc kết quả chứ không ghi ngược hoặc tự cấp sự kiện.

Một mô phỏng cập nhật theo bước cố định có thể cho kết quả luật ổn định mà hình chuyển động vẫn giật. Nguyên nhân là thời điểm có trạng thái mới không nhất thiết trùng với thời điểm cần dựng một khung hình. Bộ tích lũy giải quyết việc **khi nào chạy thêm một tick**; nội suy giải quyết việc **nên vẽ gì giữa hai snapshot đã được xác nhận**. Đây là hai trách nhiệm liên quan, nhưng không thay thế nhau.

Bài học dùng xe giao đèn di chuyển trên một đường thẳng. Xe chỉ nhận thay đổi trạng thái tại tick mô phỏng; renderer đọc hai snapshot để tạo tọa độ nhìn thấy. Các số về bước thời gian, tốc độ, giới hạn và vị trí nhận đèn là giả định dạy học, không phải cấu hình tối ưu cho mọi trò chơi.

## Mục tiêu học tập

- Tính được số tick, phần thời gian dư và hệ số nội suy sau một chuỗi thời lượng khung hình.
- Duy trì được hai snapshot độc lập, đúng thứ tự trước–sau của tick gần nhất.
- Giải thích được độ trễ một tick của cách nội suy giữa hai trạng thái quá khứ.
- Phân biệt tọa độ mô phỏng, tọa độ hiển thị và dữ liệu rời rạc không được trộn tuyến tính.
- Kiểm chứng được việc giới hạn công việc, bỏ thời gian, pause và teleport bằng sổ đối soát thời gian cùng dấu vết trạng thái.

## 1. Đặt ba mốc thời gian trước khi viết vòng lặp

Giả sử bước mô phỏng là `h = 20 ms`, tương đương 50 tick mỗi giây được mô phỏng. Tần suất renderer có thể là 60, 120 hoặc thay đổi theo tải. Một callback dựng hình có thể không chạy tick nào, chạy một tick, hoặc chạy nhiều tick trước khi tạo ảnh.

Cần phân biệt:

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `rawDelta` | Khoảng giữa hai lần quan sát đồng hồ của adapter | 31 ms từ callback trước |
| `acceptedDelta` | Phần thời gian chính sách cho phép đưa vào mô phỏng | 31 ms, hoặc bị giới hạn còn 25 ms |
| `tick * h` | Thời gian đã được các tick xử lý | 4 tick × 20 ms = 80 ms |
| `accumulator` | Thời gian đã nhận nhưng chưa xử lý | 5 ms |
| Thời điểm trình bày | Mốc mà snapshot pha trộn đang đại diện | 65 ms trong ví dụ 80 ms + dư 5 ms |

`rawDelta` không phải thời gian CPU cần để chạy hàm `update`. Đo chi phí tính toán là một phép đo khác. Chạy năm tick trong một callback có thể tiêu tốn 2 ms CPU nhưng vẫn mô phỏng 100 ms của thế giới game.

Một sổ thời gian đơn giản khi không pause, không bỏ hay giới hạn thời gian là:

```text
Tổng thời gian đã nhận = tick × h + accumulator
```

Sau khi xử lý đủ mọi tick có thể chạy, ta muốn:

```text
0 <= accumulator < h
```

Điều kiện này không tự đúng nếu đã đặt giới hạn số tick cho một khung rồi giữ lại nợ. Đó là vấn đề quan trọng ở phần quá tải.

### 1.1. Vì sao giữ lại phần dư?

Nếu mỗi callback nhận 16 ms mà ta chỉ gọi `update(20 ms)` khi chính callback đó dài ít nhất 20 ms, mô phỏng có thể không chạy. Nếu làm tròn mỗi callback thành một tick, nó lại chạy quá nhanh. Bộ tích lũy cộng phần chưa đủ bước qua nhiều callback:

```text
accumulator += acceptedDelta
while accumulator >= h:
    update(h)
    accumulator -= h
```

Không thay lần chạy cuối bằng `update(accumulator)` chỉ để làm hết số dư. Làm vậy đã thêm một bước biến đổi vào chuỗi được gọi là cố định. Phần dư cần được giữ để kết hợp với thời gian tới, hoặc được xử lý theo một chính sách bỏ thời gian có tên rõ ràng.

## 2. Hai snapshot tạo ra trạng thái nhìn thấy như thế nào?

Gọi `current` là trạng thái sau tick mới nhất, còn `previous` là trạng thái ngay trước tick ấy. Sau khi đã đưa phần dư xuống dưới một bước:

```text
alpha = accumulator / h
renderX = previous.x + (current.x - previous.x) * alpha
```

`alpha` là một tỷ lệ không có đơn vị. Với `0 <= alpha < 1`, `renderX` nằm giữa hai vị trí đã biết. Nó không phải vận tốc, không phải phần trăm CPU đã làm xong và không phải tỷ lệ số tick trên số khung hình.

Khi chưa có tick đầu tiên, khởi tạo `previous` và `current` từ cùng trạng thái xuất phát. Nếu điểm đầu là 0 thì vẽ 0 cho đến lúc có đủ hai mốc khác nhau để trộn. Không tự bịa một vị trí trước đó bằng cách lấy vận tốc nhân với thời gian lùi.

### 2.1. Một bảng có thể tính tay

Xe bắt đầu ở 0 mm, đi phải 40 mm mỗi tick 20 ms, tương đương 2 m/s. Chuỗi thời lượng khung là 12, 18, 55 và 15 ms. Không giới hạn công việc, không bỏ thời gian:

| Callback | Delta mới | Số tick chạy trong callback | Tổng tick | Dư sau xử lý | `previous.x` | `current.x` | `alpha` | `renderX` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Khởi tạo | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | 12 ms | 0 | 0 | 12 ms | 0 | 0 | 0,60 | 0 mm |
| 2 | 18 ms | 1 | 1 | 10 ms | 0 | 40 | 0,50 | 20 mm |
| 3 | 55 ms | 3 | 4 | 5 ms | 120 | 160 | 0,25 | 130 mm |
| 4 | 15 ms | 1 | 5 | 0 ms | 160 | 200 | 0 | 160 mm |

Ở callback thứ ba phải giữ cặp **120 và 160**, không phải 40 và 160. Nếu chỉ chép `previous` một lần trước cả vòng `while`, renderer đang trộn xuyên qua nhiều tick bằng một hệ số dành cho một tick; tốc độ nhìn thấy sẽ sai.

### 2.2. Mốc hiển thị chậm một bước là hệ quả có chủ đích

Sau tick `n`, `previous` đại diện cho `(n - 1)h`, `current` đại diện cho `nh`. Phần dư là `A`. Với nội suy tuyến tính, mốc được trình bày là:

```text
presentationTime = (n - 1)h + A
acceptedTimeline = nh + A
acceptedTimeline - presentationTime = h
```

Công thức áp dụng cho trạng thái đã có ít nhất một tick và một đường thời gian liên tục; lúc khởi tạo chỉ có một trạng thái để vẽ. Nó cũng không mô tả trực tiếp các lần snap ở pause hay teleport.

Đổi lại cho việc không đoán tương lai, renderer thường trình bày chậm một tick so với đường thời gian đã nhận. Khi `A = 0`, vẽ `previous`, không phải `current`; đây không phải bằng chứng `alpha` bị đảo. Vừa có trạng thái mới, cặp đầu mút tiến lên, và hệ số trở về đầu khoảng kế tiếp.

Nếu muốn luôn vẽ từ `current` hướng ra trước bằng vận tốc, đó là **ngoại suy**. Ngoại suy có thể giảm cảm giác trễ ở một số trường hợp nhưng phải dự đoán tương lai và có thể sai khi va chạm, đổi hướng hoặc kết thúc. Không gọi nó là cùng thuật toán rồi bỏ qua chính sách sửa sai.

## 3. Quyền sở hữu snapshot và ranh giới với luật chơi

```mermaid
flowchart TD
    A["Đồng hồ cung cấp khoảng thời gian"] --> B["Chính sách nhận và tích lũy"]
    B --> C{"Đủ một tick và còn ngân sách?"}
    C -- Có --> D["Giữ snapshot trước tick"]
    D --> E["Đọc lệnh của tick và cập nhật luật"]
    E --> F["Lưu snapshot mới và sự kiện xác nhận"]
    F --> C
    C -- Không --> G["Xử lý nợ theo chính sách"]
    G --> H{"Dư nhỏ hơn bước?"}
    H -- Có --> I["Tính alpha và tạo trạng thái hiển thị"]
    H -- Không --> J["Báo nợ; không dùng alpha như nội suy"]
    I --> K["Renderer chỉ đọc và dựng hình"]
    J --> K
```

Các mũi tên từ luật tới renderer không có nghĩa renderer được ghi trở lại vào trạng thái mô phỏng. Đối với xe giao đèn:

- Vị trí va chạm, việc đã nhặt đèn, điểm và điều kiện kết thúc đọc từ `current` của mô phỏng.
- Tọa độ sprite được tạo từ `previous` và `current`.
- Renderer không kiểm tra nhặt đèn chỉ vì sprite nhìn thấy vừa chạm một biểu tượng.
- Âm báo nhận đèn gắn với một sự kiện luật, không phát lại mỗi lần render cùng snapshot.

### 3.1. Chép giá trị, không chép nhầm quyền sửa

Nếu `previous = current` rồi hàm mô phỏng sửa trực tiếp object đó, cả hai tên có thể trỏ tới một giá trị đã bị đổi. Ví dụ sau không tạo được hai snapshot độc lập:

```text
previous = current
current.position.x += 40
```

Nếu hàm cập nhật trả về một object bất biến mới, phép gán tham chiếu `previous = current` lại hợp lệ: object cũ không bị sửa và object mới được gán cho `current`. Nếu dùng dữ liệu mutable hay buffer tái sử dụng, phải chép sâu đủ các trường hiển thị cần giữ, hoặc dùng hai buffer với quy tắc đổi vai rõ ràng.

Không nhất thiết sao chép cả thế giới cho mỗi tick. Có thể chỉ lưu vị trí, góc quay và các trường liên tục của những thực thể đang được trình bày. Tuy vậy, mỗi snapshot phải đi kèm danh tính thực thể và phiên; không trộn một slot vừa được tái sử dụng cho nhân vật khác.

### 3.2. Không phải trường nào cũng lerp được

| Dữ liệu | Cách trình bày nên xác định |
| --- | --- |
| Vị trí liên tục trong cùng không gian | Có thể lerp nếu không có bước nhảy chủ đích |
| Góc 359° sang 1° | Dùng hiệu góc đã chọn cung, không lerp số thô qua 180° |
| Quaternion đơn vị | Dùng phép nội suy tư thế phù hợp và quy tắc dấu của API |
| Điểm, số mạng, đã sở hữu vật phẩm | Chọn trạng thái rời rạc theo hợp đồng, không tạo 0,5 mạng |
| Thực thể bị hủy hoặc mới sinh | Chốt mốc xuất hiện/biến mất và reset lịch sử |
| Sự kiện nhận vật phẩm | Xử lý theo danh tính sự kiện, không coi là giá trị cần lerp |

Ví dụ trong bài hiển thị điểm đã xác nhận của `current` ngay lập tức, trong khi tọa độ xe chậm một tick. Vì vậy biểu tượng hoặc âm nhận đèn có thể thay đổi trước khi sprite nội suy chạm đúng vị trí nhận. Đây là một chính sách đơn giản được công bố, không phải lỗi số học. Một trò chơi cần khớp chặt hình và âm có thể thêm lịch trình bày sự kiện theo timestamp; vẫn không được cấp điểm lần nữa từ timeline trình bày.

## 4. Nợ thời gian, pause và các bước nhảy trạng thái

### 4.1. Giới hạn số tick không tự xóa nợ

Giả sử nhận 250 ms, bước 20 ms, chỉ được chạy 5 tick. Sau 100 ms mô phỏng vẫn còn 150 ms trong bộ tích lũy. Tính `alpha = 150 / 20 = 7,5` rồi gọi lerp đã biến nội suy thành ngoại suy ngoài khoảng.

Có hai chính sách minh họa:

1. **Giữ nợ:** giữ 150 ms để các callback sau xử lý. Cần công bố mô phỏng đang tụt sau. Ví dụ của bài tạm vẽ `current` bằng chế độ `backlog`, không xuất một `alpha` giả. Một callback nhận delta bằng 0 vẫn có thể chạy tiếp các tick đã nợ.
2. **Bỏ số bước nợ nguyên:** loại 140 ms, giữ 10 ms. `alpha = 0,5` lại hợp lệ nhưng thế giới đã không mô phỏng 140 ms của đường thời gian đầu vào. Phải ghi phần bỏ vào sổ, không nói game đã bắt kịp thời gian thật.

Lấy `accumulator % h` mà không ghi lượng bỏ là che mất chính sách, không phải một cách tối ưu không đổi nghĩa. Tương tự, clamp `alpha` về 1 chỉ che triệu chứng nợ; nó không trả công việc còn thiếu cho mô phỏng.

Giới hạn `rawDelta` được nhận cũng là một loại bỏ thời gian khác. Ví dụ nhận 310 ms nhưng chỉ nhận tối đa 250 ms, rồi bỏ nợ như trên:

```text
310 ms = 100 ms đã mô phỏng + 10 ms dư
       + 140 ms bỏ do ngân sách + 60 ms loại ở đầu vào
```

Đây là chính sách của một phòng thử offline. Không tự áp dụng nó cho mô phỏng máy chủ, replay chuẩn hóa hoặc phiên nhiều người mà không xác định quyền bỏ thời gian. Nội suy renderer không sửa được mô phỏng thiếu công suất; cần đo chi phí tick, giảm tải hoặc chọn chính sách khác cho sản phẩm.

### 4.2. Pause phải nói rõ phần dư và ảnh bị đóng băng

Có thể giữ nguyên ảnh nội suy cuối cùng trong pause, hoặc snap tới trạng thái mới nhất rồi đóng băng. Phòng thử dưới đây chọn cách thứ hai:

- Khi vào pause, bỏ phần dư chưa mô phỏng và ghi vào `resetDroppedUs`.
- Đặt `previous = current`, để ảnh đứng tại tọa độ đã xác nhận.
- Delta tới trong khi pause được ghi vào `pausedUs`, không đưa vào accumulator.
- Khi tiếp tục, bắt đầu tích lũy từ phần dư bằng 0; không chạy bù thời gian pause.

Ảnh có thể nhảy tới trước tối đa gần một tick chuyển động khi nhấn pause. Nếu điều đó không phù hợp, hãy giữ riêng snapshot trình bày để đóng băng, thay vì lén đưa giá trị trình bày vào state của luật.

Ở browser, callback dựng hình có thể tạm ngừng khi tab ẩn. Adapter cần đo lại mốc đồng hồ khi trở lại, hoặc chủ động coi khoảng vắng là pause theo hợp đồng. Không bỏ qua vấn đề chỉ vì nút pause trong game chưa được bấm.

### 4.3. Teleport không phải một đoạn đường cần đi qua

Đặt xe từ 200 mm sang 1.500 mm bằng teleport mà giữ `previous = 160` sẽ làm sprite quét ngang phần không gian xe không thật sự đi qua. Cách đơn giản cho một thực thể là đặt cả hai snapshot vị trí bằng vị trí mới. Lịch sử cũ đã không còn là đầu mút hợp lệ của chuyển động liên tục.

Reset cặp transform không bắt buộc phải reset bộ tích lũy toàn thế giới. Ví dụ bên dưới giữ lại phần dư nhưng cho hai vị trí bằng nhau, nên mọi `alpha` hợp lệ đều vẽ đúng vị trí teleport. Luật nhận vật phẩm do teleport có kích hoạt hay không phải được quy định riêng; bài này chỉ cấp đèn khi một bước di chuyển bình thường vượt qua mốc, không cấp qua thao tác teleport.

## 5. Ví dụ hoàn chỉnh: xe giao đèn với hai timeline

### 5.1. Hợp đồng của phòng thử

Lưu toàn bộ khối JavaScript dưới đây thành `accumulator-lab.cjs`, sau đó chạy `node accumulator-lab.cjs`. Không cần thư viện ngoài Node.js. Mẫu dùng lịch callback giả lập và xuất số để kiểm tra thuật toán; nó không mở cửa sổ và không đo GPU hay độ mượt thực tế trên màn hình.

Luật và chính sách:

- Đường thẳng từ 0 đến 2.000 mm; xe đi 40 mm mỗi tick 20.000 µs.
- Hướng là `-1`, `0` hoặc `1`. Nếu cần đổi hướng, kế hoạch gắn hướng với tick đích, không gắn với số thứ tự render.
- Khi bước đi bình thường lần đầu vượt mốc 1.000 mm từ bên trái, cấp một đèn, tăng điểm lên 1 và phát một sự kiện. Mỗi phiên chỉ cấp một lần.
- `frame(deltaUs)` nhận số nguyên không âm; số tick mỗi callback có giới hạn.
- `drop` bỏ phần nợ nguyên sau khi đạt giới hạn; `carry` giữ nợ và công bố chế độ trình bày khác.
- Tọa độ mô phỏng dùng mm nguyên trong đúng phòng thử này. Snapshot bất biến; renderer chỉ nhận một object giá trị mới.
- Một sự kiện xác nhận có khóa theo phiên và tick. Trong mẫu chỉ lưu nhật ký; nếu đưa ra âm thanh thật, consumer cần cursor hoặc khóa để tránh phát lại nhật ký mỗi render.

```javascript
'use strict';
const assert = require('node:assert/strict');

const H_US = 20_000;
const STEP_MM = 40;
const ROAD_MM = 2_000;
const LIGHT_MM = 1_000;

function integer(value, name, min, max) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(`${name} out of range`);
  }
  return value;
}

function frozenState(tick = 0, xMm = 0, dir = 1, picked = false) {
  return Object.freeze({ tick, xMm, dir, picked, score: picked ? 1 : 0 });
}

function simulate(state, plannedDirection) {
  const tick = state.tick + 1;
  const dir = plannedDirection ?? state.dir;
  const xMm = Math.max(0, Math.min(ROAD_MM, state.xMm + dir * STEP_MM));
  const collected = !state.picked && state.xMm < LIGHT_MM && xMm >= LIGHT_MM;
  return Object.freeze({
    state: frozenState(tick, xMm, dir, state.picked || collected),
    collected
  });
}

class AccumulatorLab {
  #current = frozenState();
  #previous = this.#current;
  #aUs = 0;
  #rawUs = 0;
  #clampedUs = 0;
  #budgetDroppedUs = 0;
  #resetDroppedUs = 0;
  #pausedUs = 0;
  #paused = false;
  #events = [];
  #plan = new Map();
  #maxSteps;
  #maxFrameUs;
  #overload;
  #session;

  constructor({ maxSteps = 5, maxFrameUs = 250_000,
                overload = 'drop', plan = [], session = 'S1' } = {}) {
    this.#maxSteps = integer(maxSteps, 'maxSteps', 1, 1_000);
    this.#maxFrameUs = integer(maxFrameUs, 'maxFrameUs', 0, 1_000_000_000);
    if (overload !== 'drop' && overload !== 'carry') {
      throw new RangeError('unknown overload policy');
    }
    if (typeof session !== 'string' || session.length === 0) {
      throw new TypeError('session must be a nonempty string');
    }
    if (!Array.isArray(plan)) throw new TypeError('plan must be an array');
    for (const item of plan) {
      if (!Array.isArray(item) || item.length !== 2) {
        throw new TypeError('plan item must be [tick, direction]');
      }
      const [tick, dir] = item;
      integer(tick, 'planned tick', 1, 1_000_000);
      integer(dir, 'direction', -1, 1);
      if (this.#plan.has(tick)) throw new RangeError('duplicate planned tick');
      this.#plan.set(tick, dir);
    }
    this.#session = session;
    this.#overload = overload;
  }

  frame(deltaUs) {
    integer(deltaUs, 'deltaUs', 0, 1_000_000_000);
    if (!Number.isSafeInteger(this.#rawUs + deltaUs)) {
      throw new RangeError('time ledger capacity exceeded');
    }
    // Validation above happens before any counters or snapshots change.
    this.#rawUs += deltaUs;
    if (this.#paused) {
      this.#pausedUs += deltaUs;
      return Object.freeze({ steps: 0, view: this.view(), ledger: this.ledger() });
    }

    const acceptedUs = Math.min(deltaUs, this.#maxFrameUs);
    this.#clampedUs += deltaUs - acceptedUs;
    this.#aUs += acceptedUs;
    let steps = 0;
    while (this.#aUs >= H_US && steps < this.#maxSteps) {
      this.#previous = this.#current; // Old state remains immutable.
      const nextTick = this.#current.tick + 1;
      const result = simulate(this.#current, this.#plan.get(nextTick));
      this.#current = result.state;
      this.#aUs -= H_US;
      steps += 1;
      if (result.collected) {
        this.#events.push(Object.freeze({
          id: `${this.#session}:${nextTick}:light`,
          type: 'LightCollected', tick: nextTick, score: this.#current.score
        }));
      }
    }

    if (this.#overload === 'drop' && this.#aUs >= H_US) {
      const droppedUs = Math.floor(this.#aUs / H_US) * H_US;
      this.#aUs -= droppedUs;
      this.#budgetDroppedUs += droppedUs;
    }
    return Object.freeze({ steps, view: this.view(), ledger: this.ledger() });
  }

  view() {
    const c = this.#current;
    if (this.#aUs >= H_US) {
      return Object.freeze({ mode: 'backlog', alpha: null,
        xMm: c.xMm, tick: c.tick, score: c.score });
    }
    const alpha = this.#aUs / H_US;
    const xMm = this.#previous.xMm + (c.xMm - this.#previous.xMm) * alpha;
    return Object.freeze({ mode: this.#paused ? 'paused' : 'interpolated',
      alpha, xMm, tick: c.tick, score: c.score });
  }

  pause() {
    if (this.#paused) return;
    this.#resetDroppedUs += this.#aUs;
    this.#aUs = 0;
    this.#previous = this.#current;
    this.#paused = true;
  }

  resume() {
    this.#paused = false;
  }

  teleport(xMm) {
    integer(xMm, 'teleport xMm', 0, ROAD_MM);
    const c = this.#current;
    this.#current = frozenState(c.tick, xMm, c.dir, c.picked);
    this.#previous = this.#current;
    // No movement event, no score grant, no change to the global time ledger.
  }

  inspect() {
    return Object.freeze({ current: this.#current, previous: this.#previous,
      accumulatorUs: this.#aUs, paused: this.#paused });
  }

  events() {
    return Object.freeze([...this.#events]);
  }

  ledger() {
    const simulatedUs = this.#current.tick * H_US;
    const accountedUs = simulatedUs + this.#aUs + this.#clampedUs +
      this.#budgetDroppedUs + this.#resetDroppedUs + this.#pausedUs;
    assert.equal(accountedUs, this.#rawUs, 'time must be accounted for');
    return Object.freeze({ rawUs: this.#rawUs, simulatedUs,
      accumulatorUs: this.#aUs, clampedUs: this.#clampedUs,
      budgetDroppedUs: this.#budgetDroppedUs,
      resetDroppedUs: this.#resetDroppedUs, pausedUs: this.#pausedUs });
  }
}

function near(a, b) {
  assert.ok(Math.abs(a - b) <= 1e-8, `${a} != ${b}`);
}

function partitions(totalUs, count) {
  return Array.from({ length: count }, (_, i) =>
    Math.floor((i + 1) * totalUs / count) - Math.floor(i * totalUs / count));
}

function playSchedule(deltas, options) {
  const lab = new AccumulatorLab(options);
  for (const dt of deltas) lab.frame(dt);
  return lab;
}

// A. Exact hand-calculated trace; each while iteration updates both endpoints.
const trace = new AccumulatorLab();
const rows = [12_000, 18_000, 55_000, 15_000].map(dt => {
  const f = trace.frame(dt);
  const s = trace.inspect();
  return [dt, f.steps, s.current.tick, s.accumulatorUs,
    s.previous.xMm, s.current.xMm, f.view.alpha, f.view.xMm];
});
assert.deepEqual(rows, [
  [12_000, 0, 0, 12_000, 0, 0, 0.6, 0],
  [18_000, 1, 1, 10_000, 0, 40, 0.5, 20],
  [55_000, 3, 4, 5_000, 120, 160, 0.25, 130],
  [15_000, 1, 5, 0, 160, 200, 0, 160]
]);
console.table(rows.map(r => ({ deltaUs: r[0], steps: r[1], tick: r[2],
  remainderUs: r[3], previousMm: r[4], currentMm: r[5], alpha: r[6], viewMm: r[7] })));

// B. Same tick plan, same total time, no overload: same final law state.
const plan = [[31, -1], [41, 1]];
const a60 = playSchedule(partitions(1_000_000, 60), { plan });
const a120 = playSchedule(partitions(1_000_000, 120), { plan });
assert.deepEqual(a60.inspect(), a120.inspect());
assert.equal(a60.inspect().current.tick, 50);
assert.equal(a60.inspect().current.xMm, 1_200);
assert.equal(a60.inspect().current.score, 1);
near(a60.view().xMm, 1_160);
assert.equal(a60.events().length, 1);
assert.equal(a60.events()[0].tick, 25);

// Rendering repeatedly cannot move the cart or grant another light.
const beforeRender = a60.inspect();
for (let i = 0; i < 200; i += 1) a60.view();
assert.deepEqual(a60.inspect(), beforeRender);
assert.equal(a60.events().length, 1);

// C. Explicit overload policies, with an independent input clamp.
const drop = new AccumulatorLab({ maxSteps: 5, overload: 'drop' });
const droppedFrame = drop.frame(310_000);
assert.equal(droppedFrame.steps, 5);
assert.deepEqual(drop.ledger(), {
  rawUs: 310_000, simulatedUs: 100_000, accumulatorUs: 10_000,
  clampedUs: 60_000, budgetDroppedUs: 140_000,
  resetDroppedUs: 0, pausedUs: 0
});
near(drop.view().xMm, 180);

const carry = new AccumulatorLab({ maxSteps: 5, overload: 'carry' });
carry.frame(310_000);
assert.equal(carry.view().mode, 'backlog');
assert.equal(carry.view().alpha, null);
assert.equal(carry.inspect().accumulatorUs, 150_000);
carry.frame(0); // Spend CPU on debt without claiming new elapsed time.
assert.equal(carry.inspect().accumulatorUs, 50_000);
assert.equal(carry.view().mode, 'backlog');
carry.frame(0);
assert.equal(carry.inspect().current.tick, 12);
assert.equal(carry.inspect().accumulatorUs, 10_000);
near(carry.view().xMm, 460);
assert.equal(carry.ledger().budgetDroppedUs, 0);

// D. Teleport resets history, not the world's partial time.
const jumped = new AccumulatorLab();
jumped.frame(30_000);
near(jumped.view().xMm, 20);
jumped.teleport(1_500);
near(jumped.view().xMm, 1_500);
assert.equal(jumped.inspect().accumulatorUs, 10_000);
assert.equal(jumped.inspect().current.score, 0);
jumped.frame(10_000);
near(jumped.view().xMm, 1_500);
assert.equal(jumped.inspect().current.xMm, 1_540);

// E. Pause drops residual explicitly and does not simulate time away.
const paused = new AccumulatorLab();
paused.frame(30_000);
paused.pause();
near(paused.view().xMm, 40);
paused.pause(); // Idempotent: no residual gets counted twice.
paused.frame(1_000_000);
paused.resume();
paused.frame(10_000);
paused.frame(10_000);
assert.equal(paused.inspect().current.tick, 2);
assert.deepEqual(paused.ledger(), {
  rawUs: 1_050_000, simulatedUs: 40_000, accumulatorUs: 0,
  clampedUs: 0, budgetDroppedUs: 0,
  resetDroppedUs: 10_000, pausedUs: 1_000_000
});

// F. Invalid input leaves both the time ledger and snapshots unchanged.
const unchanged = trace.inspect();
const oldLedger = trace.ledger();
assert.throws(() => trace.frame(-1), RangeError);
assert.throws(() => trace.frame(0.5), RangeError);
assert.throws(() => trace.frame(NaN), RangeError);
assert.throws(() => trace.teleport(2_001), RangeError);
assert.deepEqual(trace.inspect(), unchanged);
assert.deepEqual(trace.ledger(), oldLedger);
assert.throws(() => { trace.inspect().current.xMm = 999; }, TypeError);

console.log('PASS: trace, schedules, render-only view, overload, teleport, pause, input');
console.log('50 ticks:', a60.inspect().current);
console.log('rendered position:', a60.view().xMm, 'mm');
console.log('confirmed events:', a60.events());
```

### 5.2. Đọc kết quả theo đúng phạm vi

Bảng đầu phải khớp dấu vết tính tay. Dòng cuối cho 50 tick, xe ở 1.200 mm, điểm 1; vị trí nội suy là 1.160 mm vì phần dư cuối bằng 0. Hướng đã đổi ở tick 31 và 41 nên xe không đi một mạch tới cuối đường. Sự kiện nhận đèn ở tick 25 chỉ xuất hiện một lần dù có 60 hay 120 callback.

Đây là so sánh **hai lịch callback giả lập**, không phải benchmark 60 FPS và 120 FPS trên hai thiết bị. Cả hai tổng thời gian đầu vào đều đúng 1.000.000 µs, kế hoạch lệnh theo tick giống nhau và mỗi callback không gây bỏ thời gian. Đổi một trong các điều kiện ấy thì không được tiếp tục viện dẫn kết quả này như bảo đảm mọi phiên chạy đều giống nhau.

### 5.3. Những lựa chọn thiết kế đáng giữ lại

1. **Số nguyên cho sổ thời gian:** lịch thử dùng µs nguyên nên các đẳng thức bảo toàn thời gian có thể đối chiếu trực tiếp. Đây không phải tuyên bố đồng hồ thực có độ chính xác tuyệt đối tới µs. Adapter thực phải chuyển từ timestamp sang đơn vị phù hợp và tính cả sai số lượng tử hóa, tránh làm tròn mỗi frame gây lệch tích lũy.
2. **Snapshot bất biến:** `simulate` trả object mới, nên `previous = current` giữ được ảnh trước tick mà không cần chép toàn bộ thế giới. Renderer nhận giá trị mới và không có đường gọi cấp điểm.
3. **Hai lớp bỏ thời gian có tên riêng:** clamp đầu vào và bỏ nợ do ngân sách được đếm khác nhau. Nhìn số tick ít hơn dự kiến có thể truy lại nguyên nhân, thay vì chỉ thấy game chậm.
4. **Kế hoạch đầu vào theo tick:** đổi tần suất render không tự đổi tick áp dụng lệnh. Mẫu không giải quyết việc gán timestamp thiết bị tới tick trong game thật; đó phải là một chính sách của adapter, đặc biệt khi đang nợ thời gian.
5. **Reset lịch sử ở đúng ranh giới:** teleport sửa cặp snapshot nhưng giữ clock; pause chọn reset dư và ghi lượng bỏ. Hai thao tác không bị gộp vào một hàm “reset tất cả” khó kiểm tra.

### 5.4. Những giới hạn không được che giấu

Mẫu không có va chạm liên tục, mạng, renderer, âm thanh thật hay một tiến trình bất đồng bộ khác ghi vào state. Chính sách nhận vật phẩm bằng vượt mốc chỉ phù hợp đường một chiều trong một bước cụ thể của phòng thử. Trong game 2D/3D cần xử lý quỹ đạo, vùng giao nhau, vật cản và thứ tự luật bằng hệ mô phỏng đã chọn; không dùng sprite nội suy thay collider.

Với backlog, mẫu tạm vẽ `current` nên có thể nhìn thấy giật; đây là lựa chọn trung thực hơn xuất `alpha > 1` rồi gọi là làm mượt. Muốn tránh giật trong sản phẩm phải xử lý nguyên nhân hoặc chọn một chiến lược trình bày khác có giới hạn rõ, không chỉ đổi tên chế độ.

## 6. Đưa thuật toán vào renderer và engine

### 6.1. Adapter đồng hồ nên làm ít việc

Một adapter browser thường giữ timestamp trước đó, tính delta cho bộ điều phối và dựng ảnh từ giá trị trả về. Callback đầu tiên chỉ thiết lập mốc. Khi quay lại từ tab ẩn theo chính sách pause, cần thiết lập lại mốc trước khi tính delta mới.

Nếu mỗi delta mili giây có phần lẻ được đổi sang µs, có thể lượng tử hóa timestamp tuyệt đối rồi lấy hiệu các mốc đã lượng tử hóa, hoặc giữ phần lẻ chưa chuyển đổi. Không mặc định `Math.round(deltaMs * 1000)` trên từng frame là không có sai số. Chọn giới hạn kiểu số, bảo vệ khoảng âm/không hữu hạn và ghi nhận thời gian bị bỏ.

`requestAnimationFrame` là yêu cầu một callback trước repaint tiếp theo, không phải hứa sẽ được gọi chính xác mỗi 16,666 ms. Đo bằng timestamp thay vì đếm số callback. Nếu renderer tự bỏ một khung mà không có callback, phần thời gian ấy vẫn cần được chính sách lần quan sát tiếp theo giải thích.

### 6.2. Giữ không gian của hai đầu mút tương thích

Hai vị trí cùng đơn vị nhưng khác parent không đủ điều kiện lerp với nhau. Ví dụ chuyển vật từ local của một xe đang xoay sang local của sân sẽ làm cùng cặp số mang nghĩa khác nhau. Trước khi trộn, cần:

- Giữ cùng danh tính và thế hệ của đối tượng.
- Giữ cùng hệ quy chiếu, hoặc chuyển cả hai snapshot sang một không gian chung.
- Chốt parent/transform cha ứng với timeline nào.
- Reset lịch sử khi reparent hoặc teleport là bước nhảy chủ đích.

Camera bám sprite nội suy nhưng lại lấy vật nền từ transform cập nhật rời rạc có thể tạo rung tương đối. Cần xác định nhóm đối tượng nào cùng dùng timeline trình bày, thay vì làm mượt từng đối tượng một cách tách rời.

### 6.3. Không lồng thêm bộ mô phỏng chỉ vì engine có hai callback

Nếu engine đã sở hữu physics tick và cung cấp nội suy, ưu tiên dùng đúng hợp đồng của engine. Không mặc định tạo thêm một `while accumulator` quanh API mô phỏng đang tự chạy, vì có thể cập nhật vật lý hai lần, lệch sự kiện hoặc nội suy chồng hai lớp.

Tài liệu Godot mô tả việc cập nhật transform ở physics tick khi dùng nội suy tự động và reset lịch sử khi teleport. Khi áp dụng, kiểm tra đúng phiên bản engine và các thuộc tính đang tham gia nội suy; không suy ra mọi tween, UI hay camera đều phải có cùng đồng hồ. Tài liệu Unity về giới hạn delta cũng giúp nhận biết khác biệt giữa thời gian thật và thời gian game đã được nhận. Các tài liệu là nền đối chiếu API, không phải chứng cứ chương trình Node đã chạy trong engine.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Vật đứng nhiều frame rồi nhảy, dù renderer chạy nhanh | Chỉ vẽ `current`, không tạo giá trị giữa hai tick | Giữ hai snapshot và thử render-only interpolation trên trường liên tục |
| Tick nhiều trong một frame làm chuyển động nhìn quá nhanh | `previous` chỉ được chép trước cả vòng `while` | Chuyển snapshot trước mỗi tick, sau đó dùng cặp sát nhau cuối cùng |
| Bật nội suy nhưng hai tọa độ luôn bằng nhau | Hai biến cùng trỏ object đang bị sửa tại chỗ | Trả state mới hoặc sao chép/buffer theo quyền sở hữu rõ ràng |
| Hệ số lớn hơn 1 sau một khung giật | Giữ nợ nhưng dùng công thức chỉ hợp lệ khi dư nhỏ hơn bước | Chọn giữ nợ có chế độ trình bày riêng hoặc bỏ số bước có ghi sổ |
| Xe nhận vật phẩm khác đi khi đổi FPS | Collision hoặc cấp điểm đang dùng vị trí render | Chuyển quyết định về tick mô phỏng; render chỉ phản ánh kết quả |
| Teleport tạo vệt trượt xuyên màn | Lịch sử trước teleport vẫn được dùng làm đầu mút | Reset lịch sử của thực thể và các phần phụ thuộc phù hợp |
| Sau pause, game lao qua nhiều tick | Thời gian tab vắng được tính như game vẫn chạy | Chọn clock/pause policy, reset baseline đồng hồ hoặc ghi thời gian bị loại |
| Âm nhận vật phẩm phát nhiều lần trong một tick | Consumer đọc lại sự kiện mỗi render mà không có cursor | Phân phối theo danh tính sự kiện/phiên, không suy ra phát âm từ giá trị điểm |

Một phép thử cố ý giảm tick rate để lộ bậc thang có ích cho việc quan sát, nhưng phải giữ rõ đây là cấu hình chẩn đoán. Đổi tick rate có thể thay đổi số học hoặc hành vi mô phỏng; không lấy kết quả gameplay ở mức tick thấp làm bằng chứng mô phỏng sản phẩm vẫn tương đương.

## Bài thực hành

### Bài 1. Lập sổ thời gian và hai snapshot

Dùng bước 20 ms, vị trí đầu 0 mm và chuyển động 40 mm mỗi tick. Chạy các delta `7, 16, 44, 13 ms`, không bỏ thời gian, không giới hạn số tick. Hãy lập bảng sau mỗi callback gồm: số tick mới, tổng tick, phần dư, hai vị trí đầu mút, `alpha` và vị trí vẽ. Đối soát tổng 80 ms ở cuối.

### Bài 2. Chẩn đoán nội suy qua ba tick

Một hệ thống bắt đầu với `previous.x = current.x = 100`. Mỗi tick thêm 20. Bộ tích lũy sau khi nhận frame là 75 ms, bước 20 ms. Người viết chép `previous = current` một lần trước vòng `while`; sau vòng lặp lấy phần dư để tính `alpha`.

Hãy tính vị trí render của cách làm đó, vị trí đúng nếu chép trước từng tick và giải thích vì sao sai lệch không được sửa bằng cách đổi tốc độ di chuyển. Giả định snapshot là giá trị độc lập, chưa có lỗi alias.

### Bài 3. Phân biệt nợ, thời gian bỏ và teleport

Dùng đúng lớp `AccumulatorLab` trong mẫu: bước 20 ms, tối đa 5 tick/frame, tối đa nhận 250 ms/frame, xe đi phải. Mỗi trường hợp khởi tạo lab mới:

- A: `overload: 'drop'`, nhận 310 ms rồi render.
- B: `overload: 'carry'`, nhận 310 ms rồi render, sau đó gọi thêm hai frame có delta 0.
- C: không gây quá tải, nhận 30 ms rồi teleport tới 1.500 mm, render ngay và nhận thêm 10 ms.

Với A/B, nộp số tick, phần dư, phần clamp, phần bỏ do ngân sách và chế độ render. Với C, nộp hai snapshot, vị trí nhìn thấy và điểm trước/sau tick tiếp theo. Giải thích vì sao teleport không tự cấp đèn trong luật đã công bố.

### Bài 4. Nội suy trong cây cha–con và chuyển cha giữa hai tick

Bài này dùng một renderer riêng, **không dùng tốc độ hay đơn vị mm của `AccumulatorLab`**. Xét cùng thực thể `E7`, thế hệ `g3`, trong phiên `S2`. Chỉ có tịnh tiến trên một trục X, đơn vị px; bước mô phỏng là 20 ms. Snapshot trước tick 10 ghi local X = 10 và gốc cha P ở world X = 100. Snapshot sau tick 10 ghi local X = 14 và gốc cha P ở world X = 120. Phần dư là 5 ms. Hai đầu mút chứa dữ liệu cha ở đúng thời điểm của chúng.

1. Tính hai đầu mút world và vị trí nội suy world. So với cách sai: lerp hai local X rồi cộng gốc cha mới nhất 120.
2. Ngay sau ảnh đó, thực thể được chuyển sang cha Q có gốc world X = 50, giữ world X mới nhất là 134. Quy ước của phép thử là **snap và reset lịch sử khi đổi cha**, không mô phỏng việc đổi cha như một đường đi. Tính local X mới và hai đầu mút hiển thị sau reset. Phần dư 5 ms được giữ. Callback tiếp nhận thêm 15 ms; cha Q đứng yên và tick 11 di chuyển thực thể thêm 4 px theo world X. Nộp `previous`, `current`, dư, `alpha` và vị trí vẽ lúc reset và sau callback.
3. Đề xuất ba điều kiện để từ chối một cặp snapshot không tương thích. Một vùng nhận hàng bắt đầu ở world X = 136: trước và sau tick 11, renderer có được dùng vị trí nội suy để tự cấp hàng không? Nêu tầng nào được quyết định và vì sao.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Các trạng thái lần lượt là:

| Delta | Tick mới | Tổng tick | Dư | `previous` | `current` | `alpha` | Render |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 7 ms | 0 | 0 | 7 ms | 0 | 0 | 0,35 | 0 mm |
| 16 ms | 1 | 1 | 3 ms | 0 | 40 | 0,15 | 6 mm |
| 44 ms | 2 | 3 | 7 ms | 80 | 120 | 0,35 | 94 mm |
| 13 ms | 1 | 4 | 0 | 120 | 160 | 0 | 120 mm |

Ở cuối `4 × 20 + 0 = 80 ms`. Vị trí mô phỏng 160 mm không bằng vị trí render 120 mm, vì render đang ở đầu khoảng trước–sau cuối cùng khi phần dư bằng 0.

**Bài 2.** Chạy ba tick, dư 15 ms, `alpha = 0,75`, `current = 160`. Cách sai giữ `previous = 100`, nên render `100 + (160 - 100) × 0,75 = 145`. Cách đúng dùng `previous = 140`, nên render `140 + 20 × 0,75 = 155`. Thời gian dư thuộc một khoảng 20 ms, không phải cả ba khoảng đã xử lý. Đổi tốc độ chỉ làm sai cả quy tắc chuyển động để che một lỗi quản lý snapshot.

**Bài 3.** A chạy 5 tick, còn 10 ms, clamp 60 ms, bỏ ngân sách 140 ms, render `interpolated`, `alpha = 0,5`, vị trí 180 mm. B ngay sau frame đầu chạy 5 tick nhưng còn 150 ms, clamp 60 ms, không bỏ ngân sách, render `backlog`, `alpha = null`. Hai frame delta 0 lần lượt chạy 5 và 2 tick; cuối cùng tổng tick 12, dư 10 ms, render 460 mm, không có thời gian mới được nhận thêm.

C sau 30 ms có `previous=0`, `current=40`, dư 10 ms, render 20 mm. Teleport đặt cả hai đầu mút 1.500 mm và giữ dư 10 ms nên render 1.500 mm ngay. Sau 10 ms tiếp theo, tick 2 có `previous=1.500`, `current=1.540`, dư 0 và vẫn render 1.500 mm. Điểm luôn 0: teleport không phải bước đi bình thường vượt từ trái qua mốc 1.000 mm; tick tiếp theo cũng bắt đầu ở bên phải mốc. Nếu sản phẩm muốn spawn trong vùng được nhận đèn, phải đổi đặc tả và thêm kiểm thử, không để renderer tự quyết định.

**Bài 4.** Hai đầu mút world là `100 + 10 = 110` và `120 + 14 = 134`. Với `alpha = 5/20 = 0,25`, vị trí đúng là `110 + (134 - 110) × 0,25 = 116 px`. Cách sai cho local `11`, rồi cộng cha mới nhất thành `131 px`; nó dùng timeline cũ cho con nhưng timeline mới cho cha, nên không tương ứng với hai snapshot đã công bố.

Sau chuyển cha, local mới là `134 - 50 = 84 px`. Vì chính sách chọn snap, ảnh nhảy có chủ đích từ 116 tới 134 px. Không giữ 116 làm đầu mút luật, cũng không trộn local 14 của P với local 84 của Q.

| Mốc | World `previous` | World `current` | Dư | `alpha` | World nhìn thấy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reset sau đổi cha, vẫn ở tick 10 | 134 | 134 | 5 ms | 0,25 | 134 px |
| Sau nhận 15 ms, hoàn tất tick 11 | 134 | 138 | 0 ms | 0 | 134 px |

Tại tick 11, local của thực thể dưới Q là `138 - 50 = 88 px`. Ba điều kiện từ chối là khác phiên, khác ID/thế hệ thực thể, hoặc khác không gian/đơn vị mà chưa có phép chuyển đúng thời điểm. Hết thế hệ g3 rồi tái sử dụng slot E7 cho g4 không cho phép nối đường từ g3 sang g4. Với đổi cha có thể biến đổi cả hai đầu mút sang một world chung nếu thiết kế muốn liên tục, nhưng bài này đã chọn reset nên không dùng phương án ấy thay đáp án.

Trước tick 11, world mô phỏng là 134 nên chưa vào vùng. Sau tick 11, luật có thể xác nhận bước 134 → 138 vượt mốc 136 và cấp đúng một lần theo điều kiện vùng đã đặc tả, dù ảnh đang vẽ 134. Renderer không được cấp trước, cấp lại hoặc trì hoãn quyền nghiệp vụ theo sprite: nó chỉ trình bày kết quả của mô phỏng; nếu cần đồng bộ hiệu ứng với ảnh, hãy lập lịch sự kiện trình bày riêng.

</details>

## Câu hỏi tự kiểm tra

1. Khi bộ tích lũy nhỏ hơn một bước và chưa có tick đầu tiên, vì sao hai snapshot nên cùng là trạng thái khởi tạo thay vì đoán một vị trí quá khứ?
2. Vì sao phải đổi `previous` trước **từng tick**, không chỉ một lần trước vòng `while`?
3. Khi phần dư bằng 0 sau tick mới nhất, thuật toán này vẽ đầu mút nào? Điều đó nói gì về timeline trình bày, và có phải mô phỏng bị chạy chậm không?
4. Giữ nợ 150 ms với bước 20 ms thì vì sao không thể gọi `alpha = 7,5` là nội suy? Clamp `alpha` về 1 đã giải quyết được nợ chưa?
5. Vì sao điểm và âm báo nhận đèn không nên được tính lại từ tọa độ sprite trên từng frame? Có thể chấp nhận điểm và sprite dùng hai mốc thời gian khác nhau không?
6. Teleport và pause đều có thể đặt hai snapshot bằng nhau, vậy vì sao không gộp chúng thành thao tác luôn xóa toàn bộ accumulator?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Chưa có trạng thái mô phỏng trước đó để làm bằng chứng. Dùng cùng trạng thái khởi tạo tạo một ảnh hợp lệ khi chưa chạy tick; đoán từ vận tốc là thêm giả định ngoại suy có thể sai ở vật cản hoặc điểm xuất phát.
2. Sau nhiều tick, renderer cần cặp kề nhau cuối cùng, cách nhau đúng một bước. Chép một lần làm hai đầu mút cách nhau nhiều bước trong khi phần dư và hệ số chỉ mô tả một khoảng, gây sai quỹ đạo nhìn thấy.
3. Vẽ `previous`, tương ứng đầu khoảng ngay trước `current`. Khi đường thời gian liên tục và đã có ít nhất một tick, timeline trình bày chậm một bước so với thời gian đã nhận; mô phỏng vẫn xử lý đủ tick, chỉ ảnh đang dùng lịch sử thay vì đoán tương lai.
4. Phần dư đang chứa hơn bảy bước chưa xử lý, nên hệ số ấy vượt ngoài hai snapshot. Clamp chỉ chọn một ảnh và che con số lớn, không chạy thêm tick hay ghi lượng thời gian bị loại; phải xử lý nợ bằng chính sách được công bố và đối soát riêng.
5. Luật cần một nguồn xác nhận và danh tính sự kiện để không cấp hoặc phát lặp do render lại. Có thể hiển thị điểm của `current` và sprite nội suy như mẫu, miễn công bố đánh đổi; nếu muốn hình–âm khớp timeline thì lập lịch trình bày, không phát sinh lại giao dịch từ ảnh.
6. Teleport đổi transform của thực thể, còn accumulator có thể là đồng hồ chung cho nhiều thực thể. Mẫu giữ dư khi teleport nhưng chọn bỏ dư có ghi sổ khi pause; gộp thành reset toàn cục sẽ tự bỏ thời gian chưa mô phỏng và có thể làm đổi tick/lệnh của phần còn lại thế giới.

</details>

## Checklist nghiệm thu tích lũy và nội suy

- [ ] Ghi rõ đơn vị của delta, bước mô phỏng, vị trí và tất cả khoản trong sổ thời gian.
- [ ] Kiểm tra callback không chạy tick nào và khởi tạo hai snapshot bằng cùng trạng thái hợp lệ.
- [ ] Kiểm tra callback nhiều tick; hai snapshot cuối phải kề nhau và không cùng trỏ dữ liệu mutable bị sửa.
- [ ] Chỉ dùng công thức nội suy khi phần dư nằm trong `[0, h)`; backlog có chế độ hiển thị riêng.
- [ ] Đối soát tổng raw bằng mô phỏng, dư, clamp, bỏ ngân sách, reset và pause sau mỗi phép thử.
- [ ] Xác nhận renderer chỉ đọc, không đổi collider, điểm, tick hoặc phát sinh lại sự kiện nghiệp vụ.
- [ ] Công bố độ trễ một tick và cách trình bày dữ liệu rời rạc so với transform liên tục.
- [ ] Kiểm tra teleport, reparent và tái sử dụng thực thể không nối lịch sử khác phiên/thế hệ/không gian.
- [ ] Kiểm tra pause và quay lại tab nền theo chính sách đồng hồ đã chốt, không tự chạy bù thời gian vắng.
- [ ] So sánh các lịch render trên cùng tổng thời gian và lệnh theo tick; ghi riêng trường hợp có bỏ thời gian.
- [ ] Kiểm tra đầu vào âm, lẻ hoặc không hữu hạn bị từ chối mà snapshot và sổ thời gian không thay đổi.

## Ghi nhớ khi đưa nội suy vào một vòng lặp

Bộ tích lũy giữ một nghĩa vụ thời gian; snapshot giữ một lịch sử có danh tính; renderer chỉ tạo một cách nhìn từ lịch sử ấy. Chỉ khi ba hợp đồng đồng ý với nhau, “mượt hơn” mới không kéo theo thay đổi luật.

Trước khi kết luận thuật toán đúng, ít nhất phải nhìn được một frame không có tick, một frame có nhiều tick, một frame quá tải, một lần teleport và một lần pause. Với mỗi trường hợp hãy chỉ ra thời gian đi đâu, hai snapshot nào đang được dùng và ai có quyền phát sự kiện. Một ảnh chuyển động đẹp không tự trả lời được các câu hỏi đó.

## Tài liệu tham khảo

- [Godot Engine — Introduction: Physics ticks and rendered frames](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): đối chiếu hai nhịp cập nhật và ý nghĩa của việc giữ transform trước–sau để nội suy; các con số và lớp `AccumulatorLab` trong bài là mô hình riêng.
- [Godot Engine — Using physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/using_physics_interpolation.html): tra cập nhật transform trong physics tick và reset lịch sử khi đặt vị trí tức thời. Nhánh `stable` có thể đổi; kiểm tra phiên bản đang dùng trước khi áp dụng API.
- [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations): tra sự khác nhau giữa thời gian thật, thời gian game và giới hạn delta khi khung hình bị chậm; không coi clamp là mô phỏng đầy đủ thời gian đã trôi qua.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra timestamp callback, cách yêu cầu khung tiếp theo và việc callback có thể ngừng khi tab ở nền; dùng khi viết adapter browser chứ không thay cho hợp đồng tick của game.
