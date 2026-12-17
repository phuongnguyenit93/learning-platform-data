# Xử lý khung hình chậm và giới hạn số bước bù

> **Trọng tâm bài học:** tách khoảng thời gian được tiếp nhận, số bước mô phỏng được chạy và phần nợ còn lại khi một khung hoàn tất muộn. **Nguyên tắc cốt lõi:** giới hạn công việc bằng chính sách có sổ đối soát; không thay đổi độ dài tick hoặc âm thầm coi thời gian chưa mô phỏng là đã xử lý.

Một khung hình chậm không chỉ làm hình ảnh cập nhật muộn. Nếu vòng lặp cố chạy mọi bước mô phỏng bị thiếu ngay trong callback kế tiếp, chính công việc bù đó có thể làm khung kế tiếp chậm hơn. Ngược lại, nếu bỏ phần thời gian còn thiếu mà không có chính sách rõ, nhân vật, bộ đếm và các sự kiện trong game có thể không còn đi cùng đồng hồ mà người chơi tưởng đang được dùng.

Bài học này tập trung vào **quyền tiếp nhận thời gian, ngân sách chạy bù và cách xử lý phần còn nợ** trong một nguyên mẫu game. Mục tiêu không phải chọn một con số `maxSteps` dùng cho mọi thiết bị. Mục tiêu là làm cho mỗi quyết định khi quá tải đều có thể giải thích, đo và kiểm tra lại.

## Mục tiêu học tập

- Phân biệt một lần khựng hình, tải kéo dài và quãng ứng dụng không còn hoạt động.
- Tính số tick cần chạy từ bộ tích lũy và xác định phần thời gian còn lại khi chạm giới hạn bước bù.
- Đối chiếu chính sách giữ nợ với chính sách bỏ nợ theo ảnh hưởng lên trạng thái, độ trễ và đồng hồ trò chơi.
- Thiết kế sổ thời gian để phát hiện thời gian bị bỏ âm thầm hoặc bị mô phỏng hai lần.
- Lập phép thử khung chậm có dữ kiện rõ thay vì chỉ quan sát bộ đếm FPS.

## 1. Nhận diện đúng nguyên nhân trước khi chọn cách bù

### 1.1. Một lần khựng và tải kéo dài không giống nhau

Hãy xét một nguyên mẫu thường nhận callback mỗi 20 ms. Có ba tình huống khác nhau:

| Tình huống | Dấu vết có thể thấy | Câu hỏi phải trả lời |
| --- | --- | --- |
| Một lần khựng 250 ms, sau đó trở lại 20 ms | Một cột thời gian lớn, hàng đợi có thể giảm sau vài khung | Có đủ năng lực dư để bù dần mà vẫn nhận input và dựng hình không? |
| Mỗi khung đều mất khoảng 100 ms | Nhiều cột thời gian lớn liên tiếp | Tốc độ xử lý có đủ cho nhu cầu mô phỏng đang đến không? |
| Tab ẩn hoặc ứng dụng bị treo nền trong vài giây | Khoảng cách giữa hai callback rất lớn | Có được phép coi quãng vắng mặt là thời gian gameplay cần mô phỏng không? |

Giới hạn số bước bù có thể ngăn một callback làm quá nhiều việc. Nó không làm một hệ thống vốn xử lý không đủ nhanh trở thành đủ nhanh. Với tải kéo dài, cần giảm công việc, thay cấu hình có kiểm chứng, tạm dừng có thông báo hoặc chuyển sang một đường phục hồi phù hợp. Với quãng ẩn nền, thường cần chính sách vòng đời riêng, không chỉ tăng giới hạn để “chạy cho kịp”.

Một callback `requestAnimationFrame` cũng không phải một lần trình bày đã hoàn tất trên màn hình. Callback có thể bị trì hoãn và thường bị tạm ngưng khi tab chạy nền. Vì vậy, phải đo khoảng thời gian được cung cấp, đồng thời biết callback đó thuộc phiên nào và ứng dụng đang ở trạng thái nào.

### 1.2. Ba số thời gian cần đặt tên riêng

Trong một vòng có bước cố định, dùng ba khái niệm:

- **Thời gian đo được:** khoảng giữa hai mốc đồng hồ phù hợp, trước khi áp chính sách game.
- **Thời gian được tiếp nhận:** phần khoảng đo mà phiên quyết định đưa vào bộ tích lũy.
- **Thời gian đã mô phỏng:** tổng các bước cố định thật sự đã chạy.

Các số này có thể khác nhau mà không phải lỗi, nhưng sự khác nhau phải có lý do và dấu vết. Ví dụ, đo được 250 ms nhưng chỉ tiếp nhận 100 ms là một quyết định bỏ 150 ms trước bộ tích lũy. Chạy 60 ms rồi bỏ thêm 40 ms còn nợ là một quyết định khác. Gộp cả hai thành một biến tên `delta` sẽ làm mất khả năng phân tích.

Với game trực tuyến, đồng hồ máy chủ và tick có thẩm quyền còn là một phạm vi riêng. Máy khách bỏ thời gian hiển thị không được tự suy ra quyền bỏ giao dịch, kết quả hoặc tick do máy chủ quản lý.

## 2. Vì sao một vòng bù có thể tự làm vấn đề nặng hơn?

### 2.1. Bộ tích lũy không tạo ra năng lực xử lý

Gọi:

- `h`: thời lượng mô phỏng của một tick.
- `A`: thời gian được tiếp nhận ở khung hiện tại.
- `B`: lượng thời gian chưa mô phỏng đang giữ.
- `N`: số tick thực sự chạy ở khung hiện tại.
- `D`: thời gian bỏ khỏi phần nợ theo chính sách.

Sau một khung:

```text
B_mới = B_cũ + A - N × h - D
```

Nếu mỗi khung tiếp nhận 100 ms, bước cố định là 20 ms và chỉ chạy tối đa ba tick, mỗi khung chỉ phục vụ 60 ms. Khi không bỏ nợ, lượng nợ tăng thêm 40 ms mỗi khung. Sau mười khung, mô phỏng mới tiến 600 ms trong khi đã tiếp nhận 1.000 ms, còn nợ 400 ms.

Không được mô tả kết quả đó là “đã bù đủ nhưng hình hơi giật”. Mô phỏng đang trễ so với phần thời gian đã được tiếp nhận.

### 2.2. Vòng xoáy bù quá mức

Một cách triển khai dễ gặp là:

```text
cộng toàn bộ khoảng đo vào accumulator
trong khi accumulator còn đủ một bước:
    chạy một bước mô phỏng
    trừ một bước khỏi accumulator
sau cùng mới dựng hình
```

Nếu lượng nợ lớn, vòng `while` có thể chiếm luồng chính quá lâu. Input mới chưa được xử lý, dựng hình chưa được gọi và khoảng đo của khung sau tiếp tục lớn. Khi chi phí mô phỏng gần hoặc vượt khả năng phục vụ nhu cầu theo thời gian, hệ thống có thể bị cuốn vào việc chỉ bù rồi lại bù.

Điểm cần tránh không phải bản thân `while`, mà là **không có giới hạn công việc và không có chính sách cho phần chưa xử lý**.

```mermaid
flowchart TD
    A["Khung trước hoàn tất muộn"] --> B["Khoảng đo khung mới tăng"]
    B --> C["Bộ tích lũy có nhiều tick đến hạn"]
    C --> D{"Có giới hạn công việc không?"}
    D -->|"Không"| E["Chạy bù dài trên luồng chính"]
    E --> F["Input và dựng hình tiếp tục bị chậm"]
    F --> A
    D -->|"Có"| G["Chạy tối đa ngân sách đã chọn"]
    G --> H["Ghi rõ giữ nợ, bỏ nợ hoặc phục hồi"]
    H --> I["Đo chi phí và mức quá tải tiếp theo"]
```

### 2.3. Điều kiện về chi phí chỉ là điểm bắt đầu

Nếu một tick mô phỏng cần nhiều thời gian CPU hơn chính thời lượng `h` mà nó đại diện, một luồng xử lý tuần tự không thể mãi theo kịp bằng cách gọi thêm tick. Ngay cả khi một tick rẻ hơn `h`, vẫn còn input, âm thanh, UI, đồng bộ, tạo dữ liệu render và các việc nền khác.

Có thể dùng dự toán CPU ban đầu:

```text
ngân sách mô phỏng ≈ ngân sách CPU khung
                      - phần công việc khác
                      - khoảng dự phòng
```

Ví dụ giả định:

- Mục tiêu ngân sách CPU là 16,67 ms mỗi khung.
- Input và các việc cố định khác dự toán 1 ms.
- Chuẩn bị dữ liệu hiển thị dự toán 4 ms.
- Khoảng dự phòng 3 ms.
- Một tick mô phỏng ở ca tải đang xét tốn 2,4 ms.

Phần còn lại là 8,67 ms; ba tick tốn khoảng 7,2 ms, bốn tick tốn khoảng 9,6 ms. Vì vậy, ba là một ứng viên cần đo, không phải bảo đảm khung luôn đạt 16,67 ms. Khi tick tăng lên 4 ms trong một cảnh khác, cùng giới hạn ba tick đã có thể dùng 12 ms.

Đây là dự toán công việc trên CPU. Không cộng trừ nó như thể CPU và GPU luôn chạy nối tiếp hoàn toàn, và không suy ra một giới hạn số bước có thể chặn thời gian thực thi của một tick đang bị kẹt. Một tick đơn lẻ quá đắt vẫn phải được chẩn đoán riêng.

## 3. Ba giới hạn cần tách rời

### 3.1. Giới hạn khoảng tiếp nhận

```text
accepted = min(rawElapsed, maxFrameTime)
clampLost = rawElapsed - accepted
```

Giới hạn này quyết định bao nhiêu thời gian đo được đi vào game. Nó có thể bảo vệ khỏi một khoảng bất thường rất lớn, nhưng không chứng minh lượng thời gian tiếp nhận đó có thể được mô phỏng trong ngân sách khung.

Nếu tiếp nhận tối đa 100 ms với bước 20 ms thì vẫn có thể có năm tick mới đến hạn trong một khung, chưa kể nợ cũ. Nếu ngân sách chỉ cho ba tick, cần bước xử lý tiếp theo.

### 3.2. Giới hạn số tick trong một callback

```text
steps = min(floor(accumulator / fixedStep), maxStepsPerFrame)
```

Giới hạn này giữ số lần gọi mô phỏng không vượt quá mức đã chọn. Nó không đổi thời lượng của mỗi tick. Không lấy toàn bộ phần nợ rồi chia cho ba để tạo ra ba tick lớn hơn; làm vậy thay đổi bước thời gian và có thể đổi hành vi vật lý, thứ tự va chạm hoặc điều kiện luật.

Nếu engine đã quản lý fixed update và giới hạn bù, phải hiểu cấu hình đó trước khi đặt thêm một bộ tích lũy bên trong callback. Hai bộ bù lồng nhau dễ làm sai tần suất và khiến cùng một khoảng thời gian bị tính hai lần.

### 3.3. Giới hạn ngân sách công việc thực tế

Một phiên có thể đặt thêm hạn mức thời gian CPU cho vòng bù. Ví dụ, trước khi bắt đầu tick tiếp theo, kiểm tra ngân sách đã dùng. Cần nhớ:

- Kiểm tra trước tick không thể hủy an toàn một tick đang chạy giữa chừng.
- Chi phí tick biến thiên; dự toán phải có dự phòng.
- Đo bằng đồng hồ thích hợp, không dùng thời gian mô phỏng để tính CPU đã dùng.
- Dùng deadline theo máy có thể làm số tick mỗi khung khác nhau giữa các lần chạy. Phải lưu dấu vết chính sách nếu cần tái lập bộ điều phối.
- Tính đúng của từng tick vẫn cần bảo toàn; không cắt một nửa giao dịch luật để kịp vẽ.

Trong ví dụ hoàn chỉnh dưới đây, chỉ dùng giới hạn **số tick** để kết quả có thể tính chính xác và kiểm thử ổn định. Khi đưa vào dự án thật, ngân sách CPU là một lớp bổ sung cần đo, không phải một lời hứa có sẵn từ chương trình mẫu.

## 4. Chọn cách xử lý phần còn nợ

### 4.1. Giữ nợ để bù dần

Sau khi hết ngân sách, giữ nguyên `accumulator`. Khung sau cộng thời gian mới rồi tiếp tục chạy.

Ưu điểm là không âm thầm loại bỏ phần thời gian đã tiếp nhận. Nếu khựng chỉ xảy ra một lần và các khung sau có năng lực dư, mô phỏng có thể theo kịp dần. Nhược điểm là độ trễ và lượng nợ có thể lớn lên liên tục khi tải kéo dài.

Cần định nghĩa điểm xem lại: nợ vượt bao nhiêu tick, kéo dài bao nhiêu khung, hoặc chi phí nào đòi hỏi giảm tải/tạm dừng/phục hồi. Một biến tích lũy không giới hạn không phải kế hoạch vận hành dài hạn.

### 4.2. Bỏ các tick nợ nguyên, giữ phần lẻ

Sau khi chạy tối đa số bước, bỏ phần nợ đủ một tick và giữ phần dưới một tick:

```text
wholeDebt = floor(accumulator / fixedStep) × fixedStep
accumulator -= wholeDebt
discardedBacklog += wholeDebt
```

Chính sách này tránh mang một hàng nợ dài sang khung kế tiếp, nhưng mô phỏng tiến ít hơn thời gian đã tiếp nhận. Nếu bộ đếm nhiệm vụ dùng tick game, nó cũng tiến chậm tương ứng. Nếu bộ đếm dùng đồng hồ ngoài game, hai hệ thống có thể lệch nhau nếu không được thiết kế từ đầu.

Bỏ nợ thời gian **không có nghĩa tăng tick ID mà không chạy luật**, và không có nghĩa tự cấp các sự kiện lẽ ra xảy ra trong các tick bị bỏ. Trong mẫu của bài, tick chỉ tăng khi một bước mô phỏng thực sự chạy. Đó là một lựa chọn đồng hồ game cụ thể, không phải cách thay thế cho máy chủ có thẩm quyền.

### 4.3. Không chấp nhận tự sửa sai ở mọi loại game

| Hoàn cảnh | Hướng xử lý cần xem xét | Điều không được kết luận tự động |
| --- | --- | --- |
| Nguyên mẫu chơi đơn, không có ràng buộc đồng hồ thực | Giữ nợ ngắn hoặc bỏ nợ có ghi nhận | Không nói thời gian game vẫn đúng bằng thời gian thực |
| Mô phỏng phát lại cần đủ từng tick | Giữ lịch tick, giảm hiển thị/công việc phụ hoặc chấp nhận chạy chậm | Không bỏ tick chỉ vì khung hiển thị quá chậm |
| Máy khách trực tuyến mất theo kịp | Xin snapshot/phục hồi theo giao thức đã thiết kế | Không tự bỏ kết quả có thẩm quyền hoặc giả tick mới |
| Ứng dụng trở lại sau ẩn nền | Xử lý resume, đồng hồ và input theo chính sách vòng đời | Không mô phỏng hàng giây vắng mặt như một khung thường |
| Một tick đơn lẻ có chi phí tăng đột biến | Đo hotspot và dữ liệu gây tải; đổi cách chia việc nếu phù hợp | Không coi `maxSteps = 1` là bảo đảm hết đứng hình |

Nội suy chỉ làm rõ chuyển động giữa các snapshot đã có. Nó không giải quyết nợ mô phỏng. Khi `accumulator >= h`, lấy `alpha = accumulator / h` rồi lerp trực tiếp có thể tạo `alpha >= 1`, tức không còn nội suy trong đoạn mong muốn. Có thể hiển thị snapshot hiện tại kèm dấu vết đang trễ, hoặc dùng một đường trình bày khác đã được quy định. Không ghi vị trí đã nội suy trở lại nguồn trạng thái luật.

## 5. Ví dụ hoàn chỉnh: phòng thử “Xe thư qua khung khựng”

### 5.1. Hợp đồng của phòng thử

Đây là mô hình dòng lệnh tự xây dựng để học chính sách quá tải, không phải benchmark của một engine.

- Bước mô phỏng cố định `h = 20.000 µs`, tương đương 20 ms.
- Mỗi tick thật sự chạy, xe tiến 20 mm. Tốc độ tương ứng là 1 m/s theo thời gian mô phỏng.
- Gói thư nằm ở mốc 100 mm. Lần đầu xe đi qua mốc đó, điểm tăng đúng một và phát một sự kiện nhận thư.
- Giới hạn tiếp nhận mỗi khung là 100.000 µs.
- Tối đa ba tick mô phỏng mỗi lần gọi `frame`.
- Hai chính sách được chạy trên cùng lịch: `keep` giữ nợ; `drop` bỏ các tick nợ nguyên sau khi hết ngân sách.
- Đơn vị bộ điều phối là số nguyên microsecond để nhìn sổ thời gian rõ. Không khẳng định mọi giá trị thời gian thực có thể được biểu diễn chính xác bằng số nguyên microsecond.

Bộ điều phối giữ bốn tổng: khoảng đo, phần bỏ trước tích lũy, phần bỏ khỏi nợ và thời gian đã mô phỏng. Bất biến sau mỗi lần gọi là:

```text
tổng đo = tổng bỏ trước tích lũy
          + tổng bỏ khỏi nợ
          + tổng đã mô phỏng
          + accumulator hiện tại
```

Một snapshot trả về cho bên ngoài là bản sao. Hàm dựng dữ liệu trình bày không được sửa trạng thái mô phỏng. Input sai phải bị từ chối trước khi bộ điều phối thay đổi các tổng.

### 5.2. Chương trình Node tự chứa

Lưu mã dưới đây thành `slow-frame-lab.cjs` trên máy học tập rồi chạy `node slow-frame-lab.cjs`. Không cần package ngoài. Việc người học tự lưu chương trình là hướng dẫn sử dụng ví dụ; bài này không yêu cầu tạo thêm file trong bộ dữ liệu của module.

```javascript
'use strict';
const assert = require('node:assert/strict');

const MAX_INPUT_US = 1_000_000_000;

function integer(name, value, min, max = Number.MAX_SAFE_INTEGER) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(`${name} must be an integer in [${min}, ${max}]`);
  }
  return value;
}

function addSafe(a, b) {
  const result = a + b;
  if (!Number.isSafeInteger(result)) throw new RangeError('counter overflow');
  return result;
}

function copyState(s) {
  return { tick: s.tick, xMm: s.xMm, collected: s.collected, score: s.score };
}

function stepState(before) {
  const after = copyState(before);
  after.tick = addSafe(after.tick, 1);
  after.xMm = addSafe(after.xMm, 20);
  const events = [];
  if (!after.collected && after.xMm >= 100) {
    after.collected = true;
    after.score = 1;
    events.push({ type: 'ParcelCollected', tick: after.tick, score: 1 });
  }
  return { after, events };
}

function createClock({
  stepUs = 20_000,
  maxSteps = 3,
  maxFrameUs = 100_000,
  policy = 'keep'
} = {}) {
  integer('stepUs', stepUs, 1, MAX_INPUT_US);
  integer('maxSteps', maxSteps, 1, 1_000);
  integer('maxFrameUs', maxFrameUs, stepUs, MAX_INPUT_US);
  if (policy !== 'keep' && policy !== 'drop') {
    throw new RangeError('policy must be keep or drop');
  }

  let accumulatorUs = 0;
  let current = { tick: 0, xMm: 0, collected: false, score: 0 };
  let previous = copyState(current);
  let totals = { rawUs: 0, clampLostUs: 0, backlogLostUs: 0, simUs: 0 };

  function ledgerOK(t, accumulator) {
    const accounted = addSafe(
      addSafe(t.clampLostUs, t.backlogLostUs),
      addSafe(t.simUs, accumulator)
    );
    if (accounted !== t.rawUs) throw new Error('time ledger mismatch');
  }

  function snapshot() {
    return {
      policy, stepUs, maxSteps, maxFrameUs, accumulatorUs,
      current: copyState(current), previous: copyState(previous),
      totals: { ...totals }
    };
  }

  function renderData() {
    const behindTicks = Math.floor(accumulatorUs / stepUs);
    if (behindTicks > 0) {
      return {
        mode: 'current_due_to_debt', alpha: null,
        xMm: current.xMm, score: current.score, behindTicks
      };
    }
    const alpha = accumulatorUs / stepUs;
    return {
      mode: 'interpolated', alpha,
      xMm: previous.xMm + (current.xMm - previous.xMm) * alpha,
      score: current.score, behindTicks: 0
    };
  }

  function frame(rawUs) {
    integer('rawUs', rawUs, 0, MAX_INPUT_US);
    const acceptedUs = Math.min(rawUs, maxFrameUs);
    const clampLostUs = rawUs - acceptedUs;
    let nextAccumulator = addSafe(accumulatorUs, acceptedUs);
    const dueTicks = Math.floor(nextAccumulator / stepUs);
    const steps = Math.min(dueTicks, maxSteps);
    const simulatedUs = steps * stepUs;
    integer('simulatedUs', simulatedUs, 0);

    // Stage all work first. No user callback runs inside this scheduler.
    let nextCurrent = copyState(current);
    let nextPrevious = copyState(previous);
    const events = [];
    for (let i = 0; i < steps; i += 1) {
      nextPrevious = copyState(nextCurrent);
      const result = stepState(nextCurrent);
      nextCurrent = result.after;
      events.push(...result.events);
    }
    nextAccumulator -= simulatedUs;

    let backlogLostUs = 0;
    if (policy === 'drop') {
      backlogLostUs = Math.floor(nextAccumulator / stepUs) * stepUs;
      nextAccumulator -= backlogLostUs;
    }

    const nextTotals = {
      rawUs: addSafe(totals.rawUs, rawUs),
      clampLostUs: addSafe(totals.clampLostUs, clampLostUs),
      backlogLostUs: addSafe(totals.backlogLostUs, backlogLostUs),
      simUs: addSafe(totals.simUs, simulatedUs)
    };
    ledgerOK(nextTotals, nextAccumulator);

    current = nextCurrent;
    previous = nextPrevious;
    accumulatorUs = nextAccumulator;
    totals = nextTotals;
    return {
      rawUs, acceptedUs, clampLostUs, dueTicks, steps,
      hitCap: dueTicks > steps,
      backlogLostUs, accumulatorUs,
      events: events.map(e => ({ ...e })),
      state: copyState(current), render: renderData()
    };
  }

  return { frame, snapshot, renderData };
}

function run(schedule, policy) {
  const clock = createClock({ policy });
  let parcelEvents = 0;
  const rows = schedule.map((rawUs, index) => {
    const r = clock.frame(rawUs);
    parcelEvents += r.events.length;
    assert.ok(r.steps <= 3);
    assert.ok(r.events.every(e => e.type === 'ParcelCollected'));
    return {
      frame: index + 1,
      rawMs: r.rawUs / 1_000,
      acceptedMs: r.acceptedUs / 1_000,
      steps: r.steps,
      debtMs: r.accumulatorUs / 1_000,
      droppedMs: r.backlogLostUs / 1_000,
      tick: r.state.tick,
      xMm: r.state.xMm,
      score: r.state.score
    };
  });
  return { clock, rows, parcelEvents };
}

const schedule = [20_000, 20_000, 250_000, 20_000, 20_000];
const kept = run(schedule, 'keep');
const dropped = run(schedule, 'drop');

assert.deepEqual(kept.rows.map(r => r.steps), [1, 1, 3, 3, 1]);
assert.deepEqual(dropped.rows.map(r => r.steps), [1, 1, 3, 1, 1]);
assert.equal(kept.clock.snapshot().current.tick, 9);
assert.equal(dropped.clock.snapshot().current.tick, 7);
assert.equal(kept.parcelEvents, 1);
assert.equal(dropped.parcelEvents, 1);
assert.deepEqual(kept.clock.snapshot().totals, {
  rawUs: 330_000, clampLostUs: 150_000, backlogLostUs: 0, simUs: 180_000
});
assert.deepEqual(dropped.clock.snapshot().totals, {
  rawUs: 330_000, clampLostUs: 150_000, backlogLostUs: 40_000, simUs: 140_000
});

const slowKeep = run(Array(10).fill(100_000), 'keep');
const slowDrop = run(Array(10).fill(100_000), 'drop');
assert.equal(slowKeep.clock.snapshot().accumulatorUs, 400_000);
assert.equal(slowDrop.clock.snapshot().totals.backlogLostUs, 400_000);
assert.equal(slowKeep.clock.snapshot().current.tick, 30);
assert.equal(slowDrop.clock.snapshot().current.tick, 30);

const invalid = createClock();
const beforeInvalid = invalid.snapshot();
for (const value of [-1, 0.5, NaN, Infinity, MAX_INPUT_US + 1]) {
  assert.throws(() => invalid.frame(value), RangeError);
  assert.deepEqual(invalid.snapshot(), beforeInvalid);
}

const detached = kept.clock.snapshot();
detached.current.score = 999;
detached.totals.rawUs = 0;
assert.equal(kept.clock.snapshot().current.score, 1);
const beforeRender = kept.clock.snapshot();
kept.clock.renderData();
kept.clock.renderData();
assert.deepEqual(kept.clock.snapshot(), beforeRender);

console.log('KEEP');
console.table(kept.rows);
console.log('DROP');
console.table(dropped.rows);
console.log('PASS: accounting, cap, one-time score, overload and invalid input');
```

### 5.3. Đọc kết quả, không chỉ đọc chữ PASS

| Khung | Khoảng đo | Tiếp nhận | Tick `keep` | Nợ sau `keep` | Tick `drop` | Bỏ nợ ở `drop` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 20 ms | 20 ms | 1 | 0 ms | 1 | 0 ms |
| 2 | 20 ms | 20 ms | 1 | 0 ms | 1 | 0 ms |
| 3 | 250 ms | 100 ms | 3 | 40 ms | 3 | 40 ms |
| 4 | 20 ms | 20 ms | 3 | 0 ms | 1 | 0 ms |
| 5 | 20 ms | 20 ms | 1 | 0 ms | 1 | 0 ms |

Cả hai lượt chạy đều đo 330 ms và bỏ 150 ms trước tích lũy. Chính sách `keep` kết thúc ở tick 9, vị trí 180 mm. Chính sách `drop` kết thúc ở tick 7, vị trí 140 mm. Không nên so hai trạng thái này rồi kết luận một bộ tích phân sai: hai lượt đã chấp nhận chính sách đồng hồ khác nhau.

Ở khung thứ ba, cả hai đã chạy tới tick 5 và nhận thư đúng một lần. `keep` còn nợ hai tick, nên `renderData()` trả snapshot hiện tại và báo `behindTicks = 2`, không dùng hệ số nội suy bằng 2. `drop` bỏ nợ nguyên, giữ phần lẻ bằng 0 và dùng cặp snapshot trước/cuối tick. Vị trí hiển thị nội suy tại hệ số 0 là vị trí tick trước; nó có độ trễ trình bày theo thiết kế, không thay cho vị trí luật hiện tại.

Một hệ thống thật có thể chọn quy ước hiển thị khác, nhưng phải đặt tên riêng cho vị trí luật và vị trí vẽ. Điểm số là dữ kiện rời rạc nên trong mẫu không nội suy điểm.

### 5.4. Những lựa chọn thiết kế cần giữ khi mở rộng

1. **Đơn vị số nguyên ở ranh giới lịch giả lập:** phép kiểm tra sổ thời gian không phụ thuộc việc cộng nhiều số thập phân gần ngưỡng. Khi nối đồng hồ thực, chuyển đơn vị có chính sách và không nhầm microsecond với millisecond.
2. **Giới hạn tiếp nhận và giới hạn bước độc lập:** có thể quan sát phần bị loại ở mỗi tầng thay vì dùng một số “mất thời gian” không rõ nguồn.
3. **Bước mô phỏng không đổi khi khung chậm:** mỗi lần cập nhật vẫn tiến 20 ms của mô hình. Không dùng tick cuối khổng lồ để xóa nợ cho đẹp báo cáo.
4. **Sự kiện phát từ điều kiện luật được xác nhận:** đi qua mốc một lần thì cấp điểm một lần, dù ba tick nằm trong một callback. Renderer không tự cấp lại điểm khi vẽ cùng snapshot nhiều lần.
5. **Lưu tạm rồi mới chốt:** với các phép tính thuần của mẫu, input sai hoặc bộ đếm vượt miền bị phát hiện trước khi thay bộ điều phối. Nếu thay `stepState` bằng một callback engine có tác dụng phụ, tính nguyên khối này không tự được giữ; cần thiết kế ranh giới riêng.

Các giới hạn quan trọng: mô hình không có solver vật lý, giao thức mạng hoặc input thiết bị thật. Nó đo số bước và sổ thời gian, không đo chi phí CPU/GPU. Chạy PASS không chứng minh game thật đạt FPS mục tiêu hoặc rằng một tick nặng không làm đứng hình.

## 6. Ghép với input, tạm dừng và hiển thị

### 6.1. Đừng nhân một lần nhấn thành nhiều hành động

Khi một callback chạy ba tick, trạng thái **đang giữ** có thể được dùng trong cả ba tick theo chính sách điều khiển. Nhưng một hành động dạng cạnh nhấn, như dùng một vật phẩm, thường chỉ nên được tiêu thụ một lần. Nếu mỗi tick đều hỏi “phím vừa nhấn trong frame này?” từ cùng một cờ không được tiêu thụ, một lần nhấn có thể phát ba lệnh.

Có thể gán lệnh cho tick hoặc chuyển input thành hàng đợi, nhưng phải chốt cách gán khi đang trễ:

- Gắn vào tick mô phỏng kế tiếp đang được chạy sẽ phản ứng trên một trạng thái cũ hơn đồng hồ thực.
- Gắn theo thời điểm phát sinh cần cơ chế ánh xạ giữa đồng hồ input và timeline mô phỏng.
- Bỏ nợ thời gian không tự cho phép bỏ các lệnh đã nhận; cần quy tắc giữ, gộp hoặc hủy theo từng loại lệnh.
- Không áp dụng trạng thái input mới nhất ngược vào mọi tick cũ rồi gọi đó là phát lại chính xác lịch sử.

Với phát lại có yêu cầu xác định, lưu tick của lệnh và dữ liệu cần thiết, không chỉ lưu thứ tự callback render. Với game mạng, việc dự đoán và đồng bộ lại cần theo giao thức có thẩm quyền của dự án.

### 6.2. Resume cần mốc nền mới

Một adapter trình duyệt thường giữ mốc timestamp trước để tính khoảng. Nếu tab ẩn năm giây rồi callback trở lại, chính sách của nguyên mẫu có thể là không đưa năm giây đó vào gameplay.

Đoạn dưới là phác thảo hợp đồng adapter, không phải chương trình thay thế mẫu Node:

```text
khi phiên bắt đầu:
    giữ token của phiên hiện tại
    previousTimestamp = chưa có

khi ứng dụng chuyển sang trạng thái không hoạt động:
    ngừng nhận input gameplay theo chính sách
    previousTimestamp = chưa có
    xóa trạng thái phím giữ nếu nó không còn đáng tin

khi callback tới:
    nếu token không còn thuộc phiên sống: bỏ callback
    nếu ứng dụng không hoạt động: không gọi clock.frame
    nếu chưa có previousTimestamp:
        đặt mốc nền mới; chưa mô phỏng khoảng vắng mặt
    ngược lại:
        đo khoảng hoạt động, đổi đơn vị và gọi clock.frame
    chỉ lên lịch tiếp nếu phiên còn sống
```

Đặt lại mốc đo không đồng nghĩa tự xóa mọi `accumulator` cũ. Nếu đang giữ nợ trước khi pause, phải quyết định giữ hoặc bỏ nợ đó riêng và ghi vào sổ. Nếu có cooldown, đồng hồ nhiệm vụ hoặc phần thưởng offline theo thời gian thực, chúng cần hợp đồng riêng; không dùng đường bỏ khoảng vắng mặt của renderer làm bằng chứng rằng không có thời gian thực trôi qua.

### 6.3. Đồng hồ hết hạn không được vô tình đổi nghĩa

Một nhiệm vụ “hoàn tất trong 10 giây” có thể mang ít nhất hai nghĩa:

- 10 giây mô phỏng: kết thúc theo số tick đã chạy.
- 10 giây của một đồng hồ thực hoặc máy chủ: kết thúc dù máy khách hiển thị chậm.

Hai nghĩa dẫn đến kết quả khác nhau khi bỏ nợ. Trước khi áp chính sách, viết rõ đồng hồ nào quyết định luật, ai xác nhận hết hạn và input đến ở ranh giới được xét theo thời điểm nào. Không chọn đồng hồ sau khi đã thấy một ca thắng/thua không mong muốn.

## 7. Đo và kiểm tra chính sách quá tải

### 7.1. Dấu vết tối thiểu của một khung

Một bản ghi hữu ích có thể gồm:

```text
session, frame, rawElapsed, acceptedElapsed, clampLost,
stepsDue, stepsExecuted, capHit,
backlogBefore, backlogAfter, backlogDiscarded,
simulationTick, simulationCpuTime, otherCpuTime, renderMode
```

Không cần ghi mọi dữ kiện ở tốc độ tối đa mãi mãi. Có thể lấy mẫu hoặc bật chế độ chẩn đoán, miễn việc ghi log không trở thành nguyên nhân tạo khung chậm mới. Khi so bản dựng, giữ cùng thiết bị, cấu hình, cảnh và cách tạo tải để kết luận có nghĩa.

`capHit = true` là bằng chứng nhu cầu của khung vượt số bước được cho chạy. Nó không tự chỉ ra vì sao: có thể khung trước bị I/O chặn, solver nặng hơn hoặc một khoảng vắng mặt đã lọt qua adapter. Kết hợp số bước, nợ và chi phí từng nhóm công việc trước khi đổi giới hạn.

### 7.2. Ma trận phép thử

| Phép thử | Điều cần giữ cố định | Dấu vết phải kiểm tra |
| --- | --- | --- |
| Lịch đều với cùng tổng thời gian | Bước, chính sách input, cấu hình luật | Kết quả tick phù hợp và sổ thời gian cân bằng |
| Một hitch 250 ms | Hợp đồng clamp và giới hạn bước | Không khung nào vượt cap, phần bỏ/giữ đúng dữ kiện |
| Mười khung 100 ms | Chi phí giả lập hoặc cảnh tải cố định | Nợ tăng hay phần bỏ tăng đúng chính sách |
| Không đủ một bước | Phần dư hiện có | Không sinh tick ma, không mất phần lẻ |
| Đúng ngưỡng cap và hơn một tick | Bước, cap | Phân biệt vừa đủ phục vụ với thật sự còn tick nợ |
| Vẽ cùng snapshot nhiều lần | Trạng thái mô phỏng | Không thêm điểm hoặc phát lại hành động luật |
| Ẩn nền rồi resume | Chính sách đồng hồ và token phiên | Không bù cả quãng vắng mặt nếu hợp đồng cấm |
| Input sai hoặc khoảng âm | Snapshot trước gọi | Bị từ chối, không cập nhật dở các tổng |

Khi thử nội suy, kiểm tra cả snapshot trước và sau một tick, trường hợp không có tick mới, teleport/đổi scene và khi đang còn nợ nguyên tick. Không chỉ nhìn một video “có vẻ mượt”.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tăng cap ngay khi thấy giật, không đo chi phí một tick. | Số lần gọi tăng làm luồng chính bận lâu hơn; một tick vốn quá đắt vẫn có thể chặn cả khung. | Đo chi phí tick và các việc khác trên cảnh đại diện; đặt cap từ ngân sách có dự phòng, rồi thử một lần khựng lẫn tải kéo dài. |
| Xóa toàn bộ accumulator sau khi chạm cap. | Xóa cả phần lẻ dưới một tick, khiến sổ thời gian mất dữ liệu và lịch mô phỏng đổi theo cách khó phát hiện. | Nếu chọn bỏ nợ nguyên, chỉ trừ số nguyên lần bước; giữ phần lẻ và cộng đúng lượng bỏ vào bộ đếm riêng. |
| Dùng phép chia dư để giảm nợ nhưng không ghi phần bị loại. | Game tiến chậm hơn khoảng đã tiếp nhận mà báo cáo vẫn như đã theo kịp. | Lưu riêng lượng bỏ trước tích lũy và lượng bỏ khỏi nợ; kiểm tra đẳng thức sổ sau mỗi lần gọi. |
| Chạy một tick lớn bằng toàn bộ nợ để kịp dựng hình. | Thay hợp đồng bước thời gian; vật thể có thể vượt vùng kiểm tra và thứ tự điều kiện có thể đổi. | Giữ nguyên bước của từng tick; chỉ đổi số bước được phép chạy và chính sách cho phần chưa xử lý. |
| Giới hạn số tick nhưng phát lại phần thưởng hoặc hiệu ứng luật ở mỗi lần vẽ. | Renderer và mô phỏng cùng nhận quyền quyết định; nhiều lần vẽ hoặc bù nhiều tick làm lặp hệ quả. | Tạo sự kiện từ chuyển trạng thái đã xác nhận, nhận diện theo phiên và sự kiện; renderer chỉ đọc snapshot và tiêu thụ phản hồi đúng vòng đời. |
| Dùng hệ số accumulator chia bước khi vẫn còn nợ nguyên tick, rồi nói đó là nội suy. | Hệ số có thể vượt một, nên vị trí được kéo ra ngoài cặp snapshot; nội suy cũng không làm luật tiến nhanh hơn. | Khi còn nợ nguyên, chọn chế độ hiển thị đã công bố như snapshot hiện tại; khi dùng nội suy, bảo đảm hệ số nằm trong đoạn hợp lệ và không ghi ngược vào mô phỏng. |
| Đưa cả quãng tab ẩn vào callback đầu sau resume. | Bộ tích lũy nhận hàng giây mà chính sách gameplay vốn không cho phép, đồng thời phím giữ cũ có thể còn hiệu lực. | Kiểm tra token và trạng thái hoạt động; lập lại mốc timestamp, vô hiệu input cũ và xử lý nợ trước pause bằng một quyết định riêng. |
| Áp chính sách bỏ thời gian chơi đơn để bỏ cả kết quả máy chủ hoặc lịch phát lại. | Đồng nhất thời gian trình bày với đồng hồ có thẩm quyền; mất sự kiện, sai hết hạn hoặc không tái lập được phiên. | Chốt nguồn thời gian của từng luật; phục hồi snapshot hoặc phát lại theo giao thức, không tự bỏ kết quả đã được bên có thẩm quyền xác nhận. |

## Bài thực hành

### Bài 1. Đối soát một lần khựng

Dùng đúng cấu hình mẫu: `h = 20 ms`, `maxSteps = 3`, `maxFrameTime = 100 ms`; accumulator ban đầu bằng 0. Lịch khoảng đo là `20, 20, 250, 20, 20 ms`.

Lập bảng từng khung cho cả `keep` và `drop`, gồm thời gian tiếp nhận, tick chạy, phần nợ còn lại và phần bỏ nợ. Tính tick cuối, vị trí xe, điểm, lượng bỏ trước tích lũy và lượng bỏ khỏi nợ. Viết hai phép đẳng thức sổ thời gian cho kết quả cuối.

### Bài 2. Nhận diện tải không thể hết nhờ chờ thêm

Giữ cùng bước 20 ms và giới hạn ba bước. Tiếp nhận mười khoảng liên tiếp, mỗi khoảng 100 ms; không có phần clamp. Sau đó có năm khoảng 20 ms.

1. Tính accumulator và tick sau mười khoảng đầu nếu dùng `keep`.
2. Tính số nợ giảm ở từng khung trong năm khung sau. Nợ đã hết chưa? Nếu chưa, cần thêm bao nhiêu khung 20 ms để hết?
3. Nếu thay bằng `drop`, tính tổng thời gian bị bỏ sau mười khoảng đầu.
4. Nêu hai nhóm dữ kiện cần đo trước khi quyết định tăng `maxSteps`.

### Bài 3. Trở lại từ nền và input dùng một lần

Một adapter có callback đầu ở mốc 0 để đặt nền, callback ở 20 ms để chạy game rồi tab ẩn ngay sau callback đó. Tab hiện lại và callback đầu ở 5.020 ms chỉ đặt nền mới; callback kế ở 5.040 ms hoạt động bình thường. Không có nợ trước khi ẩn. Chính sách là không mô phỏng thời gian chạy nền.

- Với bước 20 ms, tổng có bao nhiêu tick thực sự chạy?
- Cần xử lý mốc timestamp và trạng thái phím giữ như thế nào?
- Vì sao token phiên vẫn cần thiết dù đã có kiểm tra tab hiện/ẩn?
- Nếu một lần nhấn “dùng pin” đang chờ và callback kế chạy ba tick, hãy nêu một hợp đồng tránh dùng ba pin.

### Bài 4. Giữ phần lẻ khi tạm dừng và từ chối callback cũ

Một bộ điều phối mới bắt đầu ở tick 0 và accumulator 0, bước 25 ms, cap hai tick mỗi callback, giới hạn tiếp nhận 90 ms. Mỗi tick vẫn đi **20 mm** như hàm `stepState` của mẫu; vì đổi bước nên tốc độ mô phỏng của bài này là 0,8 m/s. Gói ở 100 mm chỉ được cấp một lần.

Chạy hai bản độc lập `keep` và `drop` theo thứ tự sau, cùng token phiên đang sống S1:

| Lượt | Dữ kiện adapter đã phân loại |
| --- | --- |
| F1 | Callback hợp lệ S1, khoảng hoạt động 15 ms |
| F2 | Callback hợp lệ S1, khoảng hoạt động 90 ms |
| F3 | Callback hợp lệ S1, khoảng hoạt động 10 ms |
| P | Tạm dừng, không gọi `frame`; giữ nguyên nợ và phần lẻ trước pause |
| R | Resume; callback đầu chỉ đặt mốc nền, không gọi `frame` |
| F4 | Callback hợp lệ S1, khoảng hoạt động mới 55 ms |
| Cũ | Callback token S0 mang khoảng 500 ms; adapter từ chối trước khi gọi `frame` |
| F5 | Callback hợp lệ S1, khoảng hoạt động 20 ms |

1. Lập bảng số bước chạy, tick tích lũy, accumulator sau khung, lượng bỏ nợ tại khung và chế độ hiển thị cho F1–F5 ở mỗi bản. Không đưa P, R hoặc callback cũ vào tổng khoảng của bộ điều phối.
2. Tính sổ thời gian cuối, vị trí luật, điểm và khung phát sự kiện nhận gói cho từng bản. Tính cả vị trí vẽ của F2 để chỉ ra vì sao vị trí luật khác vị trí hiển thị.
3. Adapter nhận lại cùng thông điệp phản hồi nhận gói hai lần. Nêu khóa nhận diện và chính sách giúp âm thanh không phát lại, nhưng không làm mất điểm khi tắt âm thanh.
4. Đề xuất ba ca hồi quy bảo vệ ranh giới pause, callback cũ và phần lẻ sau khi bỏ nợ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng ở phần 5.3 là dấu vết chuẩn. `keep` chạy tổng 9 tick, đi 180 mm, điểm 1, không còn accumulator; bỏ trước tích lũy 150 ms, không bỏ nợ. `drop` chạy 7 tick, đi 140 mm, điểm 1, không còn accumulator; bỏ trước tích lũy 150 ms và bỏ nợ 40 ms. Hai sổ là `330 = 150 + 0 + 180 + 0` và `330 = 150 + 40 + 140 + 0`, đơn vị ms. Không cộng lượng nợ 40 ms của `keep` ở khung 3 vào tổng bỏ, vì nó đã được phục vụ ở khung sau.

**Bài 2.** Sau mười khoảng đầu, `keep` chạy 30 tick tương ứng 600 ms và giữ 400 ms nợ. Năm khung sau mỗi khung thêm 20 ms, chạy 60 ms nên nợ giảm 40 ms: lần lượt 360, 320, 280, 240 và 200 ms. Nợ chưa hết sau năm khung, tổng tick lúc này là 45. Nếu tiếp tục nhận 20 ms, cần thêm năm khung như vậy để nợ từ 200 về 0; ở khung cuối vẫn có 60 ms khả dụng trước chạy nên đủ ba tick. Sau đó mỗi khung 20 ms thường chỉ chạy một tick. `drop` bỏ 40 ms mỗi khung tải đầu, tổng 400 ms, và đã chạy cùng 30 tick tại mốc đó. Trước khi tăng cap cần đo chi phí/tick theo cảnh cùng phần ngân sách CPU còn lại; đồng thời kiểm tra nguồn tạo khoảng lớn, mức nợ và ảnh hưởng tới input/dựng hình. Chỉ nhìn FPS trung bình không đủ.

**Bài 3.** Có hai tick: một ở 20 ms và một ở 5.040 ms. Callback 0 và 5.020 ms chỉ lập nền; quãng ẩn không đi vào bộ tích lũy. Khi ngừng hoạt động, xóa hoặc vô hiệu hóa mốc đo; khi hoạt động lại, lập mốc mới. Nếu không biết trạng thái phím còn đúng, xóa cờ giữ để tránh xe tự đi do thiếu sự kiện nhả. Token phiên loại callback của phiên đã bị đóng hoặc thay mới; tab đang hiện không chứng minh callback thuộc đúng phiên. Lệnh dùng pin có thể có ID và được gán một tick rồi tiêu thụ một lần; mỗi tick bù không được tái đọc cùng cờ cạnh nhấn như một lệnh mới. Giữ phím di chuyển là một hợp đồng khác với nhấn dùng vật phẩm.


**Bài 4.** Cả hai bản chỉ nhận năm khoảng F1–F5, tổng `15 + 90 + 10 + 55 + 20 = 190 ms`. Không khoảng nào vượt 90 ms nên lượng bỏ trước tích lũy bằng 0. Pause và callback lập nền không thay đổi bộ điều phối; callback S0 bị chặn trước khi biến đổi bất cứ tổng nào.

| Bản / khung | Bước chạy | Tick sau khung | Accumulator | Bỏ nợ tại khung | Chế độ hiển thị |
| --- | ---: | ---: | ---: | ---: | --- |
| keep F1 | 0 | 0 | 15 ms | 0 | Nội suy, hệ số 0,6 |
| keep F2 | 2 | 2 | 55 ms | 0 | Snapshot hiện tại, còn nợ 2 tick |
| keep F3 | 2 | 4 | 15 ms | 0 | Nội suy, hệ số 0,6 |
| keep F4 | 2 | 6 | 20 ms | 0 | Nội suy, hệ số 0,8 |
| keep F5 | 1 | 7 | 15 ms | 0 | Nội suy, hệ số 0,6 |
| drop F1 | 0 | 0 | 15 ms | 0 | Nội suy, hệ số 0,6 |
| drop F2 | 2 | 2 | 5 ms | 50 ms | Nội suy, hệ số 0,2 |
| drop F3 | 0 | 2 | 15 ms | 0 | Nội suy, hệ số 0,6 |
| drop F4 | 2 | 4 | 20 ms | 0 | Nội suy, hệ số 0,8 |
| drop F5 | 1 | 5 | 15 ms | 0 | Nội suy, hệ số 0,6 |

Hai sổ cuối, cùng đơn vị ms:

- `keep: 190 = 0 + 0 + 175 + 15`. Vị trí luật 140 mm, điểm 1; tick 5 nằm trong F4 nên sự kiện nhận gói phát ở F4.
- `drop: 190 = 0 + 50 + 125 + 15`. Vị trí luật 100 mm, điểm 1; tick 5 chỉ chạy ở F5 nên sự kiện phát ở F5.

Tại F2, cả hai có vị trí luật 40 mm, snapshot trước là 20 mm. Bản `keep` chọn vẽ snapshot hiện tại 40 mm vì còn nợ nguyên; bản `drop` vẽ `20 + (40 − 20) × 0,2 = 24 mm`. Không dùng vị trí vẽ để kiểm tra đã đi tới gói hay chưa. Việc bỏ 50 ms không tăng tick ID và không tự sinh sự kiện cho phần thời gian bị bỏ.

Điểm do mô phỏng xác nhận, độc lập với audio. Một consumer âm thanh có thể nhận khóa `(sessionId, eventId)`, ví dụ `(S1, parcel-01-collected)`; ghi nhận đã tiêu thụ theo hợp đồng khi thông điệp được xử lý, kể cả khi đang tắt âm. Thông điệp gửi lại cùng khóa bị bỏ; đổi phiên không dùng chung tập khóa như thể đó vẫn là cùng sự kiện. Không dùng số callback render làm ID, không để âm thanh thành công rồi mới cấp điểm. Nếu cần thử lại do lỗi audio, quy tắc thử lại phải riêng và có giới hạn, không phát lại lệnh luật.

Ba ca hồi quy tối thiểu:

- Sau F3, pause/resume chỉ lập nền phải giữ nguyên snapshot và accumulator 15 ms; không có tick hoặc tổng thời gian mới.
- Chụp snapshot trước callback S0, từ chối nó rồi đối chiếu toàn bộ snapshot không đổi, không chỉ so điểm. Adapter không được gọi `frame(500 ms)` rồi hy vọng clamp sửa token sai.
- Tại `drop` F2, kiểm tra chính xác 50 ms bị bỏ và còn 5 ms, không về 0. Bổ sung ca accumulator vừa đúng hai bước: được chạy đủ hai bước, không ghi bỏ nợ và không báo chạm giới hạn theo nghĩa còn bước đến hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã đo 250 ms” không đủ để suy ra bộ điều phối phải chạy đúng 250 ms mô phỏng ngay trong khung ấy?
2. Nếu đặt `maxSteps = 1`, có thể cam kết callback không gây đứng hình không? Cần đo thêm điều gì?
3. Với bước 20 ms và cap ba bước, accumulator trước chạy đúng 60 ms thì có phải báo `hitCap` theo mẫu không? Vì sao?
4. Vì sao `alpha = accumulator / h` không được dùng như một hệ số nội suy thông thường khi còn nợ nguyên tick?
5. Cùng chính sách `drop`, bộ đếm hết hạn theo tick và bộ đếm theo máy chủ có thể cho kết quả khác nhau ra sao? Điều đó có cho phép máy khách bỏ kết quả máy chủ không?
6. Vì sao dùng ngân sách CPU để quyết định có chạy tick tiếp theo có thể làm số bước mỗi callback khác nhau giữa hai lần chạy, dù bước mô phỏng không đổi?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Khoảng đo chưa bao gồm quyết định tiếp nhận, ngân sách công việc và chính sách nợ. Trong mẫu, 250 ms chỉ được tiếp nhận 100 ms; phần còn lại bị ghi vào lượng bỏ trước tích lũy. Mô phỏng nhiều hay ít trong khung còn phụ thuộc nợ cũ và cap, nên phải đối chiếu toàn bộ sổ thay vì mặc định chạy đủ ngay.
2. Không. Một tick có thể tự mất quá nhiều CPU, bị chặn I/O hoặc gọi công việc không có giới hạn. Cần đo chi phí một tick theo ca tải, các phần việc còn lại và nguyên nhân khoảng đo lớn; giới hạn số lần gọi không phải giới hạn cứng thời gian chạy của mỗi lần gọi.
3. Không. Có đúng ba bước đến hạn và chạy đủ ba bước, không còn bước nguyên nào đang chờ. Mẫu đặt `hitCap = dueTicks > steps`; nếu chỉ dùng `steps === maxSteps` để suy ra đang thiếu năng lực thì sẽ báo quá tải giả cho trường hợp vừa đủ này.
4. Vì hệ số có thể bằng hoặc vượt 1, không còn biểu diễn phần nằm giữa hai snapshot theo hợp đồng của mẫu. Nó cũng không tạo thêm trạng thái luật. Chọn rõ chế độ khi đang trễ, chẳng hạn vẽ snapshot hiện tại, rồi chỉ nội suy khi phần dư dưới một tick và không ghi ngược vị trí vẽ vào mô phỏng.
5. Bộ đếm theo tick chỉ giảm khi tick thật chạy, nên bỏ thời gian làm nó tiến chậm so với đồng hồ ngoài. Bộ đếm có thẩm quyền ở máy chủ có thể vẫn hết hạn trong lúc máy khách chưa theo kịp. Máy khách phải xử lý xác nhận/phục hồi theo giao thức, không lấy việc bỏ nợ mô phỏng cục bộ làm quyền bỏ kết quả máy chủ.
6. Chi phí CPU và lịch hệ điều hành có thể thay đổi giữa các lần chạy; cùng số tick có thể dùng các lượng CPU khác nhau. Bước mô phỏng vẫn cố định nhưng cách nhóm tick vào callback khác nhau. Khi cần tái lập bộ điều phối, lưu hoặc kiểm soát cả chính sách, đầu vào và quyết định ngân sách, không chỉ lưu một giá trị `h`.

</details>

## Checklist nghiệm thu chính sách khung chậm

- [ ] Ghi rõ đơn vị, đồng hồ và miền hợp lệ của khoảng đo; input âm, không hữu hạn hoặc không đúng miền bị từ chối trước khi ghi trạng thái.
- [ ] Tách giới hạn tiếp nhận thời gian, giới hạn số tick và ngân sách CPU thành các quyết định độc lập có tên rõ.
- [ ] Mỗi tick giữ nguyên thời lượng mô phỏng; không dùng một tick lớn để xóa nợ khi chạm cap.
- [ ] Đối chiếu sổ sau mỗi khung: tổng đo bằng phần bỏ trước tích lũy cộng phần bỏ nợ cộng phần đã mô phỏng cộng phần còn giữ.
- [ ] Kiểm tra phần dư dưới một tick được bảo toàn đúng chính sách, kể cả ca vừa đúng cap và ca hơn cap một tick.
- [ ] Thử cả một lần khựng và tải kéo dài; theo dõi nợ hoặc lượng bỏ thay vì chỉ nhìn FPS trung bình.
- [ ] Từ chối dùng nội suy vượt miền khi còn nợ nguyên; vẽ nhiều lần cùng snapshot không thay đổi tick, điểm hoặc sự kiện luật.
- [ ] Một cạnh nhấn hoặc một quyền nhận vật phẩm chỉ được tiêu thụ theo hợp đồng một lần, dù callback chạy nhiều tick bù.
- [ ] Pause/resume lập lại mốc đo theo chính sách và xử lý riêng nợ trước pause; không vô tình đưa cả quãng ẩn nền vào gameplay.
- [ ] Callback phiên cũ và phản hồi gửi lại được nhận diện trước khi cập nhật; trạng thái khóa phản hồi không thay nguồn điểm có thẩm quyền.
- [ ] Báo rõ mô hình đã kiểm tra và phần chưa đo trên thiết bị/engine thật; chốt phiên bản tài liệu và đo chi phí tick trước khi cam kết ngân sách.

## Ghi nhớ trước khi đặt một giới hạn mới

Giới hạn số bước bù là một **hợp đồng điều phối**, không phải mẹo để làm biến mất thời gian chậm. Một giải pháp có thể kiểm tra cần nói rõ thời gian nào đi vào game, bao nhiêu công việc được chạy mỗi khung, phần nợ đi đâu và đồng hồ nào quyết định luật.

Giữ cố định từng bước không có nghĩa phải chạy vô hạn bước trong một callback. Bỏ phần nợ cũng không có nghĩa được bỏ sự kiện hoặc giả vờ mô phỏng đã theo kịp. Nội suy phục vụ trình bày, còn năng lực xử lý và chính sách quá tải quyết định tốc độ tiến triển của luật.

Khi nguyên mẫu khựng, hãy lưu một dấu vết ngắn có sổ thời gian, số tick và chi phí. Dấu vết đó hữu ích hơn việc thay một hằng số cho tới khi cảnh thử duy nhất trông ổn.

## Tài liệu tham khảo

- [Godot Engine — Introduction: Physics ticks and rendered frames](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): đối chiếu hai nhịp mô phỏng/hiển thị và vai trò của cặp snapshot trong nội suy. Nhánh `stable` có thể thay đổi; khi triển khai cần chốt phiên bản engine. Bộ điều phối và chính sách nợ trong bài là thiết kế học tập riêng.
- [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations): tham khảo cách giới hạn biến thiên thời gian và phân biệt game time với unscaled time. Không coi tham số của Unity là phép ánh xạ một-một với mọi bộ tích lũy tự viết.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra hợp đồng callback, timestamp và việc callback thường bị tạm ngưng khi tab chạy nền; dùng khi thiết kế adapter pause/resume, không dùng số callback làm bằng chứng số lần màn hình đã trình bày.
