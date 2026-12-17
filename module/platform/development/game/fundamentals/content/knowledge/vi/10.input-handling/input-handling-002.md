# Phân biệt nhấn, giữ, thả và trục đầu vào

> **Trọng tâm bài học:** phân biệt cạnh nhấn/thả, mức đang giữ và giá trị trục theo cửa sổ đầu vào mà mô phỏng thật sự tiêu thụ. **Nguyên tắc cốt lõi:** giữ đúng thứ tự, danh tính nguồn và quyền tiêu thụ của dữ kiện; hủy ngữ cảnh không được biến thành một lần thả xác nhận mà người chơi chưa thực hiện.

## Mục tiêu học tập

- Phân biệt nhấn mới, đang giữ, thả mới và hủy đầu vào bằng một dấu vết cụ thể.
- Tính các cạnh từ một chuỗi chuyển trạng thái, kể cả khi nhấn và thả cùng nằm giữa hai bước cập nhật.
- Chọn kiểu đọc phù hợp cho hành động một lần, hành vi liên tục và giá trị trục có độ lớn.
- Giải thích vì sao lặp phím, nhiều nguồn cùng điều khiển và nhiều nhịp cập nhật có thể gây phát lệnh sai.
- Xây dựng một bộ đệm đầu vào có thể kiểm thử, để mô phỏng nhận một ảnh chụp nhất quán cho mỗi tick.

Một nút tương tác phải phát lệnh đúng một lần khi được nhấn, còn hướng di chuyển phải có tác dụng trong nhiều bước mô phỏng khi người chơi vẫn giữ. Nếu hai trường hợp này cùng được viết thành “nếu phím đang xuống thì làm”, nguyên mẫu có thể di chuyển được nhưng lại bật đèn nhiều lần, mở rồi đóng menu liên tục hoặc bỏ qua một thao tác chạm nhanh. Ngược lại, chỉ phản ứng trong callback nhấn sẽ làm chuyển động phụ thuộc vào tốc độ lặp phím của hệ điều hành.

Bài học xây dựng một hợp đồng đầu vào nhỏ cho game: tách **cạnh chuyển trạng thái** khỏi **trạng thái đang hoạt động**, giữ ý nghĩa của **giá trị trục**, và chuyển dữ liệu ấy sang đúng bước mô phỏng. Các quy ước thời gian, cách gộp nguồn và tình huống của ví dụ là lựa chọn dạy học riêng, không phải hành vi mặc định của mọi engine.

## 1. Bốn câu hỏi không thể thay thế nhau

Trong bài này, một **nguồn vật lý** là một phím, nút tay cầm hoặc nút cảm ứng đã được định danh. Một **hành động** là ý nghĩa gameplay, chẳng hạn `signal` để phát tín hiệu và `brake` để phanh. Nhiều nguồn có thể cùng ánh xạ tới một hành động.

| Câu hỏi | Dữ liệu phù hợp | Thời điểm có ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- | --- |
| Hành động vừa trở nên hoạt động? | Cạnh `pressed` | Lần chuyển không hoạt động → hoạt động | Mở tương tác, phát một tín hiệu |
| Hành động hiện còn hoạt động? | Mức `held` | Trạng thái sau các sự kiện thuộc lần lấy mẫu | Giữ phanh, giữ ngắm, duy trì một tư thế |
| Hành động vừa hết hoạt động do thả? | Cạnh `released` | Lần chuyển hoạt động → không hoạt động thông thường | Kết thúc kéo vật, chốt một thao tác giữ–thả |
| Giá trị điều khiển hiện là bao nhiêu? | Trục scalar/vector | Giá trị đã đọc và xử lý theo hợp đồng | Hướng trái/phải, độ nghiêng cần, mức bóp cò |

Tên API có thể gây nhầm. Có engine dùng “pressed” để chỉ trạng thái đang giữ, rồi dùng “just pressed” cho cạnh. Vì vậy cần đọc nghĩa của API, không suy từ tên tiếng Anh. Trong nội dung và mã riêng của bài, `pressed` luôn chỉ **cạnh mới**, `held` chỉ **mức hiện tại**.

### 1.1. Cạnh là một thay đổi, mức là một trạng thái

Nếu mỗi lần lấy mẫu chỉ có tối đa một thay đổi và không mất sự kiện, có thể dùng hai mẫu liên tiếp:

```text
pressed[n]  = held[n] AND NOT held[n - 1]
released[n] = NOT held[n] AND held[n - 1]
```

Bảng cho một nguồn được giữ qua ba tick:

| Tick | Mức trước | Dữ kiện mới | Mức sau | Nhấn mới | Thả mới |
| --- | --- | --- | --- | --- | --- |
| 1 | Không giữ | Nhấn | Giữ | Có | Không |
| 2 | Giữ | Không đổi | Giữ | Không | Không |
| 3 | Giữ | Không đổi | Giữ | Không | Không |
| 4 | Giữ | Thả | Không giữ | Không | Có |
| 5 | Không giữ | Không đổi | Không giữ | Không | Không |

`held` không có nghĩa là “đã giữ đủ lâu”. Ngay tại tick có cạnh nhấn, mức cuối có thể đã là giữ. Muốn nhận diện **long press**, cần thêm đồng hồ và ngưỡng. Muốn lặp hành động khi giữ, cần lịch lặp của gameplay. Cả hai đều không tự xuất hiện chỉ vì đọc một boolean.

### 1.2. Nhấn và thả có thể cùng đúng trong một cửa sổ

Giả sử tick trước kết thúc ở trạng thái không giữ. Giữa hai tick, nguồn gửi:

```text
nhấn → thả
```

Mức đầu và cuối đều là không giữ. So sánh hai mức sẽ cho không có cạnh nào, mặc dù một thao tác chạm đã diễn ra. Nếu nền tảng cung cấp cả hai sự kiện, bộ đệm có thể giữ chúng và xuất:

```text
pressed = 1
released = 1
held = false
edges = [pressed, released]
```

Không có mâu thuẫn: các cạnh nói về **những gì đã xảy ra trong cửa sổ**, còn mức nói về **trạng thái tại cuối cửa sổ**. Nếu có hai lần chạm, một boolean `pressed = true` vẫn không cho biết có một hay hai lần. Dùng bộ đếm hoặc danh sách cạnh nếu luật cần phân biệt số lượng và thứ tự.

Khả năng giữ cạnh trong phần mềm không khôi phục được dữ kiện chưa từng được thiết bị hoặc backend báo. Nếu chỉ polling một nút gamepad ở hai thời điểm mà thao tác ngắn nằm hoàn toàn ở giữa, không thể suy ra chắc chắn đã có thao tác. Muốn kiểm tra độ tin cậy phải xét cả đường thu nhận, không chỉ thuật toán cuối.

## 2. Xác định cửa sổ lấy mẫu và người được tiêu thụ

Dữ liệu đầu vào đi qua ít nhất ba nhịp:

1. Thiết bị/backend phát sự kiện hoặc được polling.
2. Lớp đầu vào gom thay đổi và tạo ảnh chụp.
3. Mô phỏng nhận ảnh chụp để quyết định hành vi.

Renderer có thể chạy nhiều lần trước khi mô phỏng chạy tiếp, hoặc một callback dựng hình phải chạy bù nhiều tick. Nếu mỗi nơi tự hỏi “vừa nhấn chưa?” mà không chung hợp đồng tiêu thụ, cùng một cạnh có thể bị xóa quá sớm hoặc dùng lặp.

```mermaid
flowchart LR
    A["Thiết bị và backend"] --> B["Adapter định danh nguồn"]
    B --> C["Bộ đệm thay đổi có thứ tự"]
    C --> D["Gộp nguồn thành hành động"]
    D --> E["Ảnh chụp của một tick"]
    E --> F["Luật chơi tiêu thụ một lần"]
    F --> G["Trạng thái game mới"]
    G --> H["Renderer đọc để trình bày"]
    H --> H
```

### 2.1. Một ảnh chụp của tick không phải một sự kiện toàn cục

Hợp đồng của ví dụ:

- Adapter được phép thêm sự kiện bất kỳ lúc nào giữa hai tick.
- `sample(n)` lấy hết thay đổi đã được nhận, gán chúng cho tick `n` và xóa phần đã tiêu thụ khỏi hàng đợi.
- Chỉ mô phỏng gọi `sample`. Renderer không gọi nó.
- Tick kế tiếp không có sự kiện vẫn giữ mức và giá trị trục trước, nhưng số cạnh trở về 0.
- Nếu chưa có tick, không gọi `sample`, vì vậy không làm mất cạnh đang chờ.
- Nếu chạy bù hai tick mà không có sự kiện mới, chỉ tick đầu nhận cạnh; tick sau có thể tiếp tục thấy `held = true`.
- Ảnh chụp được đóng băng và có số tick; đưa lại ảnh chụp vào trạng thái game đã tiến qua tick đó sẽ bị từ chối.

Đây là cách gán theo **thời điểm đã nhận vào bộ đệm**. Mẫu không mang timestamp thiết bị và không phân phối ngược sự kiện vào lịch sử tick. Game cần replay theo thời gian, rollback hoặc đo độ trễ phải bổ sung chính sách timestamp, ánh xạ đồng hồ và lệnh đến muộn; không được coi thứ tự trong queue này là bằng chứng về thời gian vật lý chính xác.

### 2.2. Thứ tự cạnh và trạng thái cuối phục vụ hai loại luật

Một tick có `pressed = 2`, `released = 2`, `held = false`:

- Phát tín hiệu hai lần: có thể dùng `pressed` làm số lệnh.
- Tính phanh tại đầu bước: dùng mức được chốt cho bước theo hợp đồng.
- Tính chính xác đã giữ phanh bao nhiêu mili giây trong tick: ảnh chụp này **không đủ**.
- Nhận dạng nhấn–thả–nhấn: cần đọc danh sách `edges` theo thứ tự, không chỉ hai bộ đếm.

Ví dụ lấy mức cuối để điều khiển cả bước 20 ms. Một lần phanh rất ngắn giữa hai tick có thể tạo cạnh nhưng không làm phanh cả bước. Đây là độ phân giải của mô hình đã chọn, không phải lý do để xóa cạnh. Nếu thiết kế yêu cầu tích phân thời lượng giữ trong từng đoạn, cần giữ thời điểm các cạnh và chia đoạn cập nhật, hoặc nâng tần suất mô phỏng với hợp đồng tương ứng.

## 3. Gộp nguồn và đọc trục mà không mất ý nghĩa

### 3.1. Một hành động có thể do nhiều nguồn giữ cùng lúc

Giả sử Space và nút A trên tay cầm cùng ánh xạ tới `signal`. Trong ví dụ, mức hành động là phép OR của các nguồn:

```text
held(signal) = Space đang giữ OR A đang giữ OR nút cảm ứng đang giữ
```

| Chuỗi thay đổi | Số nguồn đang giữ | Cạnh hành động |
| --- | --- | --- |
| Nhấn Space | 1 | `pressed` |
| Nhấn thêm A | 2 | Không có cạnh mới |
| Thả Space, A vẫn giữ | 1 | Không có cạnh thả |
| Thả A | 0 | `released` |

Nếu callback `keyup Space` trực tiếp gán `signal = false`, người chơi sẽ bị thả hành động dù A vẫn giữ. Nếu mỗi `keydown` đều phát `pressed`, một hành động giữ chung sẽ có thêm cạnh khi đổi nguồn. Cần chốt ý nghĩa: bài này gộp theo mức hành động; một game khác có thể chủ đích xem từng lần nhấn vật lý là một lệnh độc lập. Hai chính sách đều phải được mô tả, không trộn trong cùng tên trường.

### 3.2. Lặp phím không phải một lần nhấn mới

Hệ điều hành có thể tạo các sự kiện keydown lặp khi giữ phím. Chúng hữu ích cho nhập văn bản, nhưng không nên mặc nhiên quyết định tần suất gameplay. Có hai lớp phòng vệ:

- Adapter bàn phím có thể bỏ sự kiện tự lặp cho hành động một lần.
- Bộ đệm so sánh trạng thái của từng nguồn: `down` khi nguồn đã `down` không tạo cạnh mới.

Muốn menu di chuyển liên tục sau khi giữ một lúc, hãy định nghĩa độ trễ ban đầu và nhịp lặp của menu. Muốn một kỹ năng lặp khi giữ, hãy để luật kiểm tra lịch và điều kiện. Không đo độ dài giữ bằng số callback keydown, vì số đó phụ thuộc cài đặt, thiết bị và lịch xử lý.

### 3.3. Trục mang độ lớn, không chỉ đúng/sai

Trục một chiều có thể có miền `[-1, 1]`: âm là trái, dương là phải, 0 là trung tính. Hai phím số có thể tạo trục:

```text
keyboardAxis = rightHeld - leftHeld
```

Cần quyết định hai phím đối nhau có triệt tiêu hay ưu tiên phím cuối. Mẫu chọn triệt tiêu. Trục analog `0.4` vẫn khác `1`; nếu biến mọi giá trị dương thành `1`, nhân vật không còn điều khiển được tốc độ bằng độ nghiêng.

Trong ví dụ, chỉ có trục ngang. Khi ít nhất một phím hướng đang giữ, bàn phím có quyền điều khiển trục; hai phím cùng giữ cho 0, không nhường cho tay cầm. Khi không phím hướng nào giữ, dùng trục tay cầm. Cần có chính sách như vậy để tránh đổi nguồn liên tục do nhiễu nhỏ.

Bài dùng một vùng chết minh họa đơn giản: độ lớn dưới `0.2` cho 0, còn lại giữ nguyên giá trị. Cách cắt này tạo bước nhảy tại ngưỡng và chưa hiệu chỉnh tay cầm. Các kỹ thuật vùng chết liên tục, vector hai chiều, đổi phím và độ nhạy thuộc các hợp đồng tiếp theo; không nên thêm chúng ngầm vào ví dụ chỉ để cho cảm giác “mượt”.

| Đại lượng | Ý nghĩa | Cách dùng điển hình |
| --- | --- | --- |
| Trục di chuyển không đơn vị | Mức ý định theo hướng | Nhân với tốc độ rồi với thời gian mô phỏng |
| Độ dời con trỏ theo điểm ảnh | Dịch chuyển đã tích lũy trong một khoảng | Chuyển qua độ nhạy/phép chiếu, không mặc định nhân `dt` lần nữa |
| Vị trí con trỏ | Tọa độ trong một không gian | Đổi sang tọa độ giao diện/thế giới thích hợp |
| Cò analog | Mức bóp theo miền backend | Dùng giá trị hoặc chuyển thành nút với ngưỡng đã định |

Biến một trục thành nút còn cần chính sách ngưỡng: khi nào coi là nhấn, khi nào coi là thả, có hai ngưỡng để tránh rung cạnh hay không. Một `if (axis != 0)` không tự tạo ra bộ phân loại đáng tin trên mọi phần cứng.

## 4. Ví dụ hoàn chỉnh: bảng thử “Xe đèn bốn mét”

### 4.1. Luật và phạm vi

Xe bắt đầu ở `x = 0`, nằm trên đoạn đường thẳng từ 0 đến 4 m. Mỗi tick mô phỏng đúng 20 ms, tốc độ tối đa 2 m/s. Trục quyết định vận tốc ngang. Giữ phanh cho vận tốc bằng 0. Mỗi cạnh nhấn hành động tín hiệu tăng bộ đếm đèn một lần; giữ tín hiệu không tăng liên tục. Thả chỉ được ghi nhận để quan sát, không tạo thêm tín hiệu.

Có hai nguồn tín hiệu là Space và A, cùng một nút cảm ứng; cả ba gộp OR. Dữ kiện được cấp bằng chương trình để tái lập các ca đầu vào ngắn. Không cần cài engine hay gắn thiết bị thật. Tên nguồn chỉ là danh tính trong phòng thử, chưa phải driver bàn phím/gamepad.

Hủy đầu vào khác thả chủ động. `cancel(reason)` bỏ queue chưa tiêu thụ, rồi chốt về trung tính ở tick tiếp theo. Hành động đang giữ tạo cạnh `canceled`, không tạo `released`. Nhờ đó mất tiêu điểm không bị diễn giải thành thao tác “thả để xác nhận”. Adapter ngoài bộ lõi phải ngừng chuyển sự kiện gameplay trong khi mất tiêu điểm và có chính sách tái kích hoạt; mẫu không tự quan sát cửa sổ hệ điều hành.

### 4.2. Mã chạy độc lập

Lưu khối sau thành `input-phases.cjs` trong thư mục thực hành riêng và chạy `node input-phases.cjs`. Mã chỉ dùng thư viện chuẩn Node, không đọc/ghi tệp hoặc kết nối mạng.

```javascript
'use strict';
const assert = require('node:assert/strict');

const bindings = Object.freeze({
  'kbd:Space': 'signal',
  'pad:A': 'signal',
  'touch:signal': 'signal',
  'kbd:Shift': 'brake',
  'kbd:ArrowLeft': 'left',
  'kbd:ArrowRight': 'right'
});
const actions = Object.freeze(['signal', 'brake', 'left', 'right']);
const finite = x => typeof x === 'number' && Number.isFinite(x);

class InputBuffer {
  #queue = [];
  #down = new Map(Object.keys(bindings).map(s => [s, false]));
  #analog = 0;
  #tick = 0;
  #capacity;
  #closed = false;

  constructor(capacity = 1024) {
    if (!Number.isSafeInteger(capacity) || capacity < 1) {
      throw new TypeError('capacity must be a positive safe integer');
    }
    this.#capacity = capacity;
  }
  #open() {
    if (this.#closed) throw new Error('input buffer is closed');
  }
  #push(event) {
    this.#open();
    if (this.#queue.length >= this.#capacity) {
      throw new Error('input buffer full: producer must recover explicitly');
    }
    this.#queue.push(Object.freeze(event));
  }
  button(source, down) {
    if (!Object.hasOwn(bindings, source) || typeof down !== 'boolean') {
      throw new TypeError('unknown button source or invalid down value');
    }
    this.#push({ kind: 'button', source, down });
  }
  axis(value) {
    if (!finite(value) || value < -1 || value > 1) {
      throw new TypeError('axis must be finite and in [-1, 1]');
    }
    this.#push({ kind: 'axis', value });
  }
  cancel(reason) {
    this.#open();
    if (typeof reason !== 'string' || reason.length === 0) {
      throw new TypeError('cancel requires a reason');
    }
    // Cancellation is an explicit barrier, not a normal release.
    this.#queue = [Object.freeze({ kind: 'cancel', reason })];
  }
  #held(action) {
    for (const [source, down] of this.#down) {
      if (down && bindings[source] === action) return true;
    }
    return false;
  }
  sample(tick) {
    this.#open();
    if (!Number.isSafeInteger(tick) || tick !== this.#tick + 1) {
      throw new TypeError('sample requires exactly the next tick');
    }
    const edges = [];
    const result = Object.fromEntries(actions.map(a => [a, {
      held: false, pressed: 0, released: 0, canceled: false
    }]));
    for (const event of this.#queue) {
      if (event.kind === 'axis') {
        this.#analog = Math.abs(event.value) < 0.2 ? 0 : event.value;
        continue;
      }
      if (event.kind === 'cancel') {
        for (const action of actions) {
          if (this.#held(action)) {
            result[action].canceled = true;
            edges.push(Object.freeze({
              action, type: 'canceled', source: null, reason: event.reason
            }));
          }
        }
        for (const source of this.#down.keys()) this.#down.set(source, false);
        this.#analog = 0;
        continue;
      }
      const action = bindings[event.source];
      const before = this.#held(action);
      this.#down.set(event.source, event.down);
      const after = this.#held(action);
      if (before !== after) {
        const type = after ? 'pressed' : 'released';
        result[action][type]++;
        edges.push(Object.freeze({ action, type, source: event.source }));
      }
    }
    this.#queue = [];
    this.#tick = tick;
    for (const action of actions) {
      result[action].held = this.#held(action);
      Object.freeze(result[action]);
    }
    const keyboardActive = result.left.held || result.right.held;
    const keyboardAxis = Number(result.right.held) - Number(result.left.held);
    const move = keyboardActive ? keyboardAxis : this.#analog;
    return Object.freeze({
      tick, actions: Object.freeze(result), move, edges: Object.freeze(edges)
    });
  }
  close() {
    if (this.#closed) return;
    this.#queue = [];
    for (const source of this.#down.keys()) this.#down.set(source, false);
    this.#analog = 0;
    this.#closed = true;
  }
}

function initialState() {
  return Object.freeze({ tick: 0, x: 0, signals: 0, releases: 0, cancels: 0 });
}
function step(state, input) {
  if (input.tick !== state.tick + 1) throw new Error('duplicate or skipped tick');
  const dt = 0.02;
  const velocity = input.actions.brake.held ? 0 : input.move * 2;
  return Object.freeze({
    tick: input.tick,
    x: Math.max(0, Math.min(4, state.x + velocity * dt)),
    signals: state.signals + input.actions.signal.pressed,
    releases: state.releases + input.actions.signal.released,
    cancels: state.cancels + Number(input.actions.signal.canceled)
  });
}
function near(actual, expected) {
  assert.ok(Math.abs(actual - expected) <= 1e-10, `${actual} != ${expected}`);
}

const input = new InputBuffer();
let state = initialState();
const rows = [];
function tick() {
  const frame = input.sample(state.tick + 1);
  state = step(state, frame);
  rows.push({
    tick: frame.tick,
    move: frame.move,
    signal: `${frame.actions.signal.pressed}/${frame.actions.signal.released}`,
    held: frame.actions.signal.held,
    canceled: frame.actions.signal.canceled,
    brake: frame.actions.brake.held,
    x: Number(state.x.toFixed(3)),
    signals: state.signals
  });
  return frame;
}

input.button('kbd:ArrowRight', true);
input.button('kbd:Space', true);
let frame = tick();
assert.equal(frame.actions.signal.pressed, 1);
assert.equal(state.signals, 1);
near(state.x, 0.04);

// No event: level persists, edge does not.
input.button('kbd:Space', true); // Redundant keydown, not a new press.
frame = tick();
assert.equal(frame.actions.signal.pressed, 0);
assert.equal(frame.actions.signal.held, true);
near(state.x, 0.08);

input.button('pad:A', true);
input.button('kbd:Space', false);
frame = tick();
assert.equal(frame.actions.signal.released, 0);
assert.equal(frame.actions.signal.held, true);

input.button('pad:A', false);
input.button('kbd:Space', true);
input.button('kbd:Space', false);
input.button('kbd:Space', true);
input.button('kbd:Space', false);
frame = tick();
assert.equal(frame.actions.signal.pressed, 2);
assert.equal(frame.actions.signal.released, 3);
assert.equal(frame.actions.signal.held, false);
assert.equal(state.signals, 3);
near(state.x, 0.16);
assert.deepEqual(frame.edges.map(e => e.type), [
  'released', 'pressed', 'released', 'pressed', 'released'
]);

input.axis(0.6);
input.button('kbd:ArrowRight', false);
input.button('kbd:Shift', true);
frame = tick();
assert.equal(frame.move, 0.6);
near(state.x, 0.16); // Brake uses a level, not just a press edge.

input.button('kbd:Shift', false);
input.button('kbd:Space', true);
frame = tick();
assert.equal(state.signals, 4);
near(state.x, 0.184);

input.button('kbd:Space', false); // This pending release is discarded.
input.cancel('focus-lost');
frame = tick();
assert.equal(frame.actions.signal.canceled, true);
assert.equal(frame.actions.signal.released, 0);
assert.equal(frame.actions.signal.held, false);
assert.equal(frame.move, 0);
assert.equal(state.signals, 4);
assert.equal(state.cancels, 1);
near(state.x, 0.184);

frame = tick();
assert.equal(frame.edges.length, 0);
assert.equal(frame.actions.signal.canceled, false);
assert.throws(() => input.sample(frame.tick));
assert.throws(() => step(state, frame));
assert.throws(() => input.axis(NaN));
assert.throws(() => input.axis(1.1));
assert.throws(() => input.button('kbd:Unknown', true));
assert.ok(Object.isFrozen(frame));
assert.ok(Object.isFrozen(frame.actions.signal));

const shortTap = new InputBuffer();
shortTap.button('touch:signal', true);
shortTap.button('touch:signal', false);
const shortFrame = shortTap.sample(1);
assert.equal(shortFrame.actions.signal.pressed, 1);
assert.equal(shortFrame.actions.signal.released, 1);
assert.equal(shortFrame.actions.signal.held, false);
assert.equal(shortTap.sample(2).actions.signal.pressed, 0);
shortTap.close();
shortTap.close();
assert.throws(() => shortTap.sample(3));

const tiny = new InputBuffer(1);
tiny.button('kbd:Space', true);
assert.throws(() => tiny.button('kbd:Space', false));
tiny.cancel('recover-full-buffer');
assert.equal(tiny.sample(1).actions.signal.pressed, 0);
input.close();
tiny.close();
console.table(rows);
console.log('PASS: edges, levels, axes, aggregation, cancellation and lifecycle');
```

### 4.3. Đọc kết quả thay vì chỉ nhìn dòng PASS

Cột `signal` có dạng `số nhấn/số thả` trong tick, không phải mã trạng thái:

| Tick | Trục | Cạnh signal | Signal còn giữ | Phanh | x sau bước (m) | Tổng tín hiệu |
| --- | ---: | --- | --- | --- | ---: | ---: |
| 1 | 1 | 1/0 | Có | Không | 0.040 | 1 |
| 2 | 1 | 0/0 | Có | Không | 0.080 | 1 |
| 3 | 1 | 0/0 | Có | Không | 0.120 | 1 |
| 4 | 1 | 2/3 | Không | Không | 0.160 | 3 |
| 5 | 0.6 | 0/0 | Không | Có | 0.160 | 3 |
| 6 | 0.6 | 1/0 | Có | Không | 0.184 | 4 |
| 7 | 0 | 0/0 và `canceled` | Không | Không | 0.184 | 4 |
| 8 | 0 | 0/0 | Không | Không | 0.184 | 4 |

Ba chi tiết cần giải thích được:

- **Tick 3 không có cạnh thả:** Space thả nhưng A còn giữ. Một nguồn hết hoạt động không đồng nghĩa toàn hành động hết hoạt động.
- **Tick 4 có ba cạnh thả:** A thả kết thúc lượt giữ cũ, sau đó có hai lần chạm Space. Nếu chỉ giữ một boolean `released`, sẽ mất số lượng này. Danh sách còn bảo toàn thứ tự để bộ nhận thao tác phức tạp dùng tiếp.
- **Tick 7 không phải một lần thả xác nhận:** cancel xóa sự kiện thả đang chờ, tạo dấu hủy cho trạng thái đã được tick trước ghi nhận và đưa trục về 0. Bộ đếm tín hiệu không tăng, bộ đếm thả không tăng.

Năm lựa chọn thiết kế làm ví dụ có thể kiểm tra:

1. **Danh tính nguồn cố định:** chỉ nguồn đã khai báo mới được nhận. Cùng một nguồn không thể tự đổi sang hành động khác qua payload, còn bàn phím và tay cầm không đè một boolean chung.
2. **Mức và lịch sử cùng tồn tại:** trạng thái nguồn phục vụ `held`; cạnh được sinh khi OR của hành động đổi, rồi được ghi vào danh sách của đúng tick.
3. **Giá trị trục được chốt riêng:** bỏ vùng nhiễu nhỏ nhưng không biến `0.6` thành `1`. Khi hai phím hướng cùng giữ, chính sách bàn phím vẫn cho 0 thay vì ngẫu nhiên nhường tay cầm.
4. **Mô phỏng không biết phím nào:** nó chỉ đọc `signal`, `brake`, `move`. Renderer có thể đọc cùng trạng thái bao nhiêu lần tùy ý mà không phát thêm lệnh.
5. **Hủy và đóng có ý nghĩa riêng:** cancel phục hồi một scope đầu vào đang dùng; close kết thúc hẳn bộ đệm, làm sạch dữ liệu và từ chối nhận/lấy mẫu về sau. Không dùng một `keyup` giả để thay cả hai.

Giới hạn của phép thử cũng quan trọng. Queue được tiêu thụ theo thứ tự nhận, không mô phỏng tốc độ thiết bị, mất gói, độ trễ Bluetooth hoặc chu kỳ quét phím. Tick là độ phân giải gameplay; tốc độ xe không phải phép đo độ đáp ứng trên màn hình. Những kiểm tra Node xác nhận logic dữ liệu và vòng đời, không xác nhận driver hay cảm giác của người chơi.

## 5. Ghép hợp đồng vào một engine hoặc ứng dụng thật

### 5.1. Adapter chỉ chuyển dữ kiện, không quyết định hệ quả

Ở đầu đường, adapter xác định nguồn và chuyển đổi đúng kiểu:

- Phím được ánh xạ sang hành động hoặc phím hướng. Lọc lặp phím cho hành động một lần; giữ danh tính riêng của từng nguồn.
- Nút gamepad có thể được báo bằng event hoặc polling. Với polling, so sánh **chính nguồn ấy** với lần đọc trước, rồi cấp thay đổi cho buffer. Không tạo nhấn mới mỗi lần thấy `true`.
- Cảm ứng có danh tính con trỏ: hai ngón tay không nên dùng chung một cờ nếu hợp đồng cho nhiều nguồn. `pointercancel`/mất capture cần chính sách hủy, không tự xác nhận thao tác.
- Trục gamepad được kiểm tra hữu hạn, miền giá trị và định danh người chơi trước khi đi vào lớp hành động.

Đối với input buffer của bài, **không gọi `sample` ở cả vòng render lẫn vật lý**. Chọn một nơi làm chủ. Nếu engine đã cung cấp trạng thái cạnh theo nhịp cập nhật đã chọn, có thể dùng adapter nhỏ thay vì triển khai lại toàn bộ queue. Dù chọn đường nào, cần kiểm tra đúng chuỗi: callback thu nhận → tick tiêu thụ → luật áp dụng → hình ảnh phản hồi.

Godot có các truy vấn riêng cho trạng thái giữ và cạnh vừa nhấn/thả. Tài liệu `Input` cũng lưu ý một cạnh vừa nhấn có thể vẫn được ghi nhận dù nguồn đã thả nhanh trong cùng cửa sổ; không suy từ “vừa nhấn” rằng nó còn giữ. Khi đọc bên trong callback sự kiện, cần phân biệt trạng thái của chính event với truy vấn tổng hợp của nhịp cập nhật. [Tài liệu Godot Input](https://docs.godotengine.org/en/stable/classes/class_input.html) là nơi tra hợp đồng cụ thể của phiên bản dùng.

Với Unity Input System 1.11, một action tách mục đích điều khiển khỏi thiết bị. Các phương thức kiểm tra mức/cạnh và các phase của action không phải những nhãn đồng nghĩa: interaction và loại action ảnh hưởng khi nào callback được thực hiện. Không ánh xạ mọi `performed` thành “phím vừa nhấn” hoặc mọi `canceled` thành “người chơi thả để xác nhận”. Đối chiếu [InputAction của gói 1.11](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/api/UnityEngine.InputSystem.InputAction.html) và thiết lập nhịp xử lý thực tế trước khi viết cầu nối.

### 5.2. Hủy khi đổi ngữ cảnh không phải một reset tùy tiện

Mất tiêu điểm, mở menu, đổi người chơi đang sở hữu tay cầm, ngắt thiết bị hoặc đổi màn có thể làm cặp down/up không còn nguyên vẹn. Một hợp đồng an toàn cho nguyên mẫu là:

1. Chặn việc nhận lệnh gameplay từ ngữ cảnh không còn quyền.
2. Hủy dữ liệu đang chờ và đưa mức về trung tính theo chính sách đã chọn.
3. Đánh dấu nguyên nhân để bộ giữ–thả biết phải bỏ thao tác, không xác nhận nó.
4. Khi trở lại, không tự coi một phím đang giữ từ trước là lần nhấn chủ động mới nếu thiết kế yêu cầu thả rồi nhấn lại.
5. Đồng bộ điều kiện ấy với UI hướng dẫn và thiết bị analog. Không chờ một `keyup` chắc chắn sẽ đến mới cho phép dọn trạng thái.

Bộ đệm mẫu làm bước 2–3; adapter và lớp quản lý ngữ cảnh phải làm các bước còn lại. Nếu bỏ sự kiện vì queue đầy, không được báo tiếp rằng đầu vào vẫn nguyên vẹn. Mẫu ném lỗi để người điều phối chọn phục hồi rõ ràng; một game thật có thể có bộ đệm vòng, telemetry và giới hạn theo loại dữ liệu, nhưng không nên lặng lẽ bỏ riêng cạnh thả rồi để nhân vật kẹt giữ.

### 5.3. Muốn thời lượng giữ, đo thời gian chứ không đếm callback

Một kỹ năng giữ–thả có thể có trạng thái:

```text
Idle --pressed--> Charging
Charging --released chủ động--> Commit hoặc Reject theo luật
Charging --canceled--> Abort
```

Khi bắt đầu, lưu mốc trên đồng hồ có nghĩa rõ ràng. Khi thả, tính thời lượng trên cùng đồng hồ. Nếu game pause, cần định nghĩa thời gian pause có được tính hay không. Nếu sử dụng cạnh có timestamp để nhận một thao tác rất ngắn giữa hai tick, phải bảo toàn timestamp đó trong quá trình chuyển đổi, không thay nó bằng thời điểm mô phỏng cuối cùng xử lý.

Không suy từ `held` cuối tick rằng hành động đã giữ trọn tick. Cũng không suy rằng mọi release đều phải tạo một hệ quả: nguồn thả không có lần nhấn hợp lệ trước, thao tác thuộc UI hoặc ngữ cảnh đã bị hủy đều cần được xử lý theo quyền sở hữu và trạng thái của chính hành động.

## Lỗi thường gặp và cách sửa

| Cách làm | Dấu hiệu lỗi | Cách kiểm tra và hướng sửa |
| --- | --- | --- |
| Tăng điểm mỗi tick khi `held` | Giữ một lần làm điểm tăng liên tục | Ghi cạnh và mức; dùng cạnh cho hành động một lần, lịch riêng cho hành vi lặp |
| Chuyển động chỉ trong keydown | Tốc độ khác nhau theo hệ điều hành hoặc bị ngắt quãng | Chốt mức/trục rồi cập nhật theo thời gian mô phỏng |
| Thả một nguồn gán cả hành động false | Giữ tay cầm nhưng thả bàn phím làm hành động dừng | Lưu mức từng nguồn, tính lại mức hành động theo chính sách |
| Chỉ so sánh hai mức cuối | Chạm nhanh không được nhận | Thu cả cạnh khi backend cung cấp, hoặc ghi rõ giới hạn polling |
| Đọc cạnh trong mọi tick bù từ cùng một cờ frame | Một nhấn phát nhiều lệnh trong khung bị khựng | Gán cạnh cho tick một lần; mức được phép tiếp tục tồn tại |
| Biến analog thành dấu âm/dương ngay ở adapter | Cần nghiêng nhẹ vẫn chạy hết tốc độ | Giữ độ lớn đến nơi luật chủ đích diễn giải nó |
| Dùng release giả khi mất tiêu điểm | Kỹ năng tự xác nhận, kéo vật tự thả vào đích | Phân biệt hủy và thả chủ động; dọn theo scope |

Log tốt cho bài này gồm số tick, nguồn, hành động, loại cạnh, mức cuối và giá trị trục. Chưa cần ghi dữ liệu cá nhân hay toàn bộ hoạt động bàn phím ngoài game. Chỉ thu dữ kiện phục vụ ca thử, tránh biến công cụ chẩn đoán đầu vào thành ghi lại việc gõ của người chơi ở ngữ cảnh khác.

## Bài thực hành

### Bài 1. Chạm nhanh và gộp nguồn

Một hành động `confirm` có hai nguồn K và P, gộp OR, ban đầu đều không giữ. Tick 1 tiêu thụ `K down`. Tick 2 tiêu thụ `P down`, `K up`. Tick 3 tiêu thụ `P up`, `K down`, `K up`. Tick 4 không có sự kiện.

Lập bảng `held`, số `pressed`, số `released` và danh sách cạnh của từng tick. Nếu một đối tượng chỉ phản ứng ở cạnh nhấn, có bao nhiêu lần kích hoạt? Nêu vì sao cách gán boolean từ callback `K up` cho kết quả sai ở tick 2.

### Bài 2. Trục, phanh và đơn vị

Xe ở `x = 1 m`, tốc độ tối đa 3 m/s, mỗi tick 0,1 s. Dùng chính sách trục của mã mẫu. Trục tay cầm đã là `-0.5`. Tick 1 nhấn phải; tick 2 nhấn thêm trái; tick 3 thả phải; tick 4 thả trái và nhấn phanh; tick 5 giữ phanh; tick 6 thả phanh. Không có sự kiện khác.

Tính trục được chọn và vị trí sau từng tick, bỏ qua giới hạn đường. Vì sao không được tính chuyển động theo số sự kiện keydown? Nếu yêu cầu hai phím đối nhau phải nhường cho tay cầm, cần đổi điều kiện nào trong bộ đệm?

### Bài 3. Cạnh qua hai nhịp cập nhật

Mô phỏng đang ở tick 10 và `fire` không giữ. Một callback render không chạy tick nào nhưng nhận `down`, `up`. Callback render kế tiếp chạy bù tick 11 và 12; không có sự kiện mới. Sau tick 12, một `down` mới được nhận. Tick 13 xử lý nó, rồi ứng dụng mất tiêu điểm trước tick 14.

Mô tả ảnh chụp đầu vào của tick 11–14 theo hợp đồng mẫu; giả sử mất tiêu điểm gọi cancel và không nhận thêm lệnh. Hành động một lần phát ở tick nào? Vì sao không được xóa cạnh ở cuối callback render đầu tiên? Cần đổi mô hình dữ liệu thế nào nếu luật muốn tính chính xác thời lượng giữ từ down đầu đến up đầu?

### Bài 4. Giữ–thả, đổi nguồn và hủy giữa chừng

Xét một nhánh luật **độc lập** với bộ đếm đèn của sản phẩm mẫu. Dùng cùng `InputBuffer`, nhưng hành động `signal` nay điều khiển bộ nạp: cạnh `pressed` khi đang rảnh lưu tick bắt đầu; cạnh `released` khi đang nạp chỉ cấp một gói nếu `tickThả - tickBắtĐầu >= 2`, nếu ngắn hơn thì từ chối. Cả hai trường hợp đều trở về rảnh. Cạnh `canceled` bỏ lượt nạp và về rảnh, không cấp gói. Không tính thời gian thiết bị hay render; đây là luật theo **chênh lệch chỉ số tick**. Xử lý các cạnh theo đúng thứ tự trong ảnh chụp.

K là `kbd:Space`, P là `pad:A`, cùng gộp OR; bắt đầu trung tính, chưa cấp gói. Mỗi dòng dưới đây kết thúc bằng đúng một lần `sample` của tick đó:

| Tick | Dữ kiện trước khi lấy mẫu |
| --- | --- |
| 1 | K down |
| 2 | P down rồi K up |
| 3 | P up đã vào queue, sau đó gọi `cancel('focus-lost')`; adapter chặn mọi sự kiện mới |
| 4 | Đã trở về ngữ cảnh chơi với các nguồn trung tính; không có sự kiện |
| 5 | P down mới |
| 6 | P up |
| 7 | K down mới |
| 8 | Không có sự kiện |
| 9 | K up |

Lập bảng `held/pressed/released/canceled`, tick bắt đầu còn lưu và tổng gói sau từng dòng. Nêu dòng nào hủy, dòng nào từ chối do quá ngắn, dòng nào cấp gói. Viết giả mã bộ nhận cạnh và bốn ca hồi quy bảo vệ các quyết định đó. Giải thích vì sao không được dùng một `keyup` giả thay cho cancel ở dòng 3.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Kết quả:

| Tick | Held | Pressed | Released | Cạnh theo thứ tự |
| --- | --- | ---: | ---: | --- |
| 1 | Có | 1 | 0 | pressed từ K |
| 2 | Có | 0 | 0 | Không có |
| 3 | Không | 1 | 2 | released từ P, pressed từ K, released từ K |
| 4 | Không | 0 | 0 | Không có |

Có hai lần kích hoạt: một ở tick 1 và một ở tick 3. Ở tick 2, P còn giữ; `K up` chỉ thay đổi một thành viên của phép OR. Gán trực tiếp false cho cả hành động làm mất trạng thái của P. Chênh lệch mức đầu/cuối tick 3 chỉ cho biết đã hết giữ, không đủ thấy lần chạm mới ở giữa; phải giữ cả cạnh trung gian để đếm đúng lần kích hoạt.

**Bài 2.** Mức trái/phải được chốt cho mỗi bước:

| Tick | Trục | Phanh | Vị trí sau bước (m) |
| --- | ---: | --- | ---: |
| 1 | 1 | Không | 1.30 |
| 2 | 0 | Không | 1.30 |
| 3 | -1 | Không | 1.00 |
| 4 | -0.5 | Có | 1.00 |
| 5 | -0.5 | Có | 1.00 |
| 6 | -0.5 | Không | 0.85 |

Hai phím cùng giữ vẫn thuộc quyền điều khiển của bàn phím nên trục là 0. Tốc độ được tính từ mức/trục và giây mô phỏng, không phụ thuộc có bao nhiêu callback. Muốn nhường tay cầm khi hai phím triệt tiêu, có thể chọn bàn phím khi `keyboardAxis !== 0` thay vì khi `leftHeld || rightHeld`; đó là một thay đổi chính sách cần kiểm thử và mô tả lại, không chỉ tối ưu mã tương đương.

**Bài 3.** Tick 11 có pressed 1, released 1, held false. Tick 12 có pressed 0, released 0, held false. Tick 13 có pressed 1, released 0, held true. Tick 14 có canceled true, held false, không có released chủ động. Hành động một lần phát tại tick 11 và 13. Callback render đầu không tiêu thụ mô phỏng nên phải giữ cặp cạnh cho tick đầu có quyền nhận chúng. Nếu cuối mỗi render xóa cờ, thao tác đầu mất hoàn toàn. Muốn tính thời lượng thật của chạm ngắn, cần thời điểm down/up trên một đồng hồ đã chốt, cùng chính sách gán vào tick; hai bộ đếm và mức cuối không cung cấp thời lượng ấy.

**Bài 4.** Chỉ cạnh tổng hợp của hành động làm đổi bộ nạp; chuyển K sang P không bắt đầu lượt khác:

| Tick | Held | Pressed | Released | Canceled | Tick bắt đầu sau xử lý | Tổng gói |
| --- | --- | ---: | ---: | --- | --- | ---: |
| 1 | Có | 1 | 0 | Không | 1 | 0 |
| 2 | Có | 0 | 0 | Không | 1 | 0 |
| 3 | Không | 0 | 0 | Có | Không có | 0 |
| 4 | Không | 0 | 0 | Không | Không có | 0 |
| 5 | Có | 1 | 0 | Không | 5 | 0 |
| 6 | Không | 0 | 1 | Không | Không có | 0 |
| 7 | Có | 1 | 0 | Không | 7 | 0 |
| 8 | Có | 0 | 0 | Không | 7 | 0 |
| 9 | Không | 0 | 1 | Không | Không có | 1 |

Tick 3 hủy lượt đã bắt đầu ở tick 1. `cancel` thay toàn bộ queue bằng hàng rào hủy: P up đang chờ không trở thành `released`; trạng thái P mà lần lấy mẫu trước đã ghi nhận bị đưa về false. Tick 6 từ chối vì `6 - 5 = 1`. Tick 9 cấp đúng một gói vì `9 - 7 = 2`. Mức held ở tick 8 duy trì nạp nhưng không khởi động lại đồng hồ và không tự cấp gói.

Giả mã cho **luật của bài 4**, không phải thay đổi ngầm hàm `step` của sản phẩm mẫu:

```text
startTick = none; packages = 0
for each snapshot in increasing tick order:
    for each edge in snapshot.edges in original order:
        if edge.action != signal: continue
        if edge.type == canceled:
            startTick = none
        else if edge.type == pressed and startTick is none:
            startTick = snapshot.tick
        else if edge.type == released and startTick is not none:
            if snapshot.tick - startTick >= 2:
                packages = packages + 1
            startTick = none
```

Bốn ca hồi quy tối thiểu:

1. **Đổi nguồn:** K down ở tick 1, P down/K up ở tick 2, P up ở tick 3 phải cấp một gói từ lượt bắt đầu ở 1, không bắt đầu lại ở 2. Đây là kiểm tra hợp đồng gộp OR.
2. **Hủy thắng release đang chờ:** chính trace tick 1–3 của đề phải tạo cancel, tổng gói 0. Nếu thay cancel bằng release, phép đo `3 - 1` đủ ngưỡng sẽ cấp gói sai ngay khi mất tiêu điểm.
3. **Ngắn và vừa đủ:** hai trace mới nhấn ở 5/thả ở 6 và nhấn ở 7/thả ở 9 phải lần lượt cấp 0 và 1 gói; lưu tick thực của mô phỏng, không đếm số callback keydown.
4. **Lặp và tick không có cạnh:** chèn K down lặp ở tick 8 vào lượt bắt đầu tại 7 không thay startTick; thả ở 9 vẫn cấp đúng một gói. Lấy mẫu tick 10 không sự kiện không được cấp thêm.

Điều kiện trung tính khi quay lại ở tick 4 là một đầu vào đã được đề chốt cho adapter. Không được suy rằng lõi tự biết trạng thái vật lý của phím sau khi cửa sổ lấy lại tiêu điểm.

</details>

## Câu hỏi tự kiểm tra

1. Một ảnh chụp có pressed 1, released 1 và held false có mâu thuẫn không? Nó khác gì một ảnh chụp không có cạnh và held false?
2. Với nguồn gộp OR, vì sao thả Space chưa chắc tạo released của hành động khi nút A còn giữ?
3. Vì sao cùng một ảnh chụp cạnh không nên được dùng lại cho hai tick bù? Mức held ở tick sau có nhất thiết phải false không?
4. Giá trị trục 0.4, vị trí con trỏ và độ dời con trỏ khác nhau thế nào về ý nghĩa? Có được mặc định nhân tất cả với delta time không?
5. Tại sao canceled không thể luôn được thay bằng released? Nêu một hệ quả sai ngoài chuyện nhân vật bị kẹt giữ.
6. Backend chỉ polling thấy false ở hai đầu một khoảng: có thể chắc chắn khẳng định người chơi không chạm nút ở giữa không? Bộ đệm cạnh có sửa được giới hạn ấy không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không mâu thuẫn.** Cạnh mô tả lịch sử trong cửa sổ, held mô tả mức cuối. Ảnh chụp đầu có một lần chạm mà luật một lần có thể tiêu thụ; ảnh không cạnh không chứa bằng chứng về thao tác đó. Nếu cần thời lượng chạm, phải có timestamp cùng hợp đồng đồng hồ.
2. **Một nguồn thả không làm OR tổng hợp chuyển false khi nguồn khác vẫn true.** Phải lưu mức của từng nguồn trước khi tính cạnh hành động. Nếu gán trực tiếp false từ callback Space up, việc đổi thiết bị giữa một lượt giữ bị hiểu sai thành kết thúc lượt.
3. **Cạnh thuộc một lần tiêu thụ của tick.** Phát lại cùng cạnh sẽ nhân đôi lệnh một lần; snapshot nên có tick và bộ nhận từ chối tick trùng. Mức held có thể vẫn true ở tick sau nếu chưa có thả/hủy; nó là dữ liệu tiếp diễn, không phải cạnh cần phát lại.
4. **Trục 0.4 là mức ý định; vị trí là tọa độ; độ dời là lượng đã thay đổi trong một khoảng.** Di chuyển từ trục thường dùng tốc độ nhân giây mô phỏng. Độ dời con trỏ đã tích lũy mà bị nhân dt thêm sẽ đổi nghĩa; vị trí cần phép chuyển không gian chứ không tự trở thành vận tốc. Chốt đơn vị trước khi chọn công thức.
5. **Hủy chấm dứt quyền của thao tác mà không xác nhận ý định thả.** Nếu kỹ năng giữ–thả tự cấp phần thưởng hoặc kéo vật thả vào ô khi mất focus, người chơi có thể nhận một kết quả họ không chủ động gửi. Bộ nhận cần nhánh abort riêng và adapter phải ngừng chuyển lệnh từ ngữ cảnh không còn quyền.
6. **Không thể kết luận chắc chắn.** Một lần down/up có thể nằm trọn giữa hai lần polling. Bộ đệm chỉ giữ dữ kiện mà backend đã báo; nó không tái tạo được lịch sử bị thiếu. Cần đo hoặc kiểm tra toàn đường thu nhận và ghi rõ giới hạn đó.

</details>

## Checklist nghiệm thu nhấn, giữ, thả và trục

- [ ] Ghi rõ tên nào là cạnh mới, mức giữ, giá trị trục và hủy; không suy nghĩa chỉ từ tên API.
- [ ] Chạm down/up giữa hai tick vẫn tới đúng một tick nếu backend cung cấp đủ sự kiện.
- [ ] Hai lần chạm trong một cửa sổ được đếm đúng khi luật yêu cầu số lượng, không rút còn một boolean.
- [ ] Keydown tự lặp không tạo thêm cạnh cho hành động một lần; lịch lặp chủ đích có đồng hồ riêng.
- [ ] Thả một nguồn không kết thúc hành động gộp OR khi nguồn khác còn giữ.
- [ ] Chỉ một nơi có quyền tiêu thụ queue; không xóa cạnh ở render không có tick và không nhân cạnh qua các tick bù.
- [ ] Giá trị analog, ngưỡng vùng chết và chính sách ưu tiên nguồn khớp đặc tả, có ca đúng tại ngưỡng.
- [ ] Mất focus/đổi ngữ cảnh hủy đúng scope, không sinh release xác nhận, và có quy tắc tái kích hoạt.
- [ ] Queue đầy, input sai và tick trùng/nhảy đều được xử lý rõ; không báo giữ nguyên lịch sử sau khi đã làm rơi cạnh.
- [ ] Snapshot không bị renderer sửa; đóng bộ đệm hai lần an toàn và sử dụng sau close bị từ chối.
- [ ] Ghi rõ phần mới kiểm thử logic Node và phần còn phải nghiệm thu bằng engine/thiết bị thật.

## Ghi nhớ trước khi nối một điều khiển mới

Hãy viết một câu cho từng hợp đồng: hành động cần cạnh hay mức; trục có đơn vị và miền nào; nhiều nguồn gộp ra sao; dữ liệu được tiêu thụ ở nhịp nào; hủy có tạo hệ quả giống thả hay không. Sau đó thử chạm nhanh, giữ qua nhiều tick, hai nguồn chồng nhau, hai tick trong một render, không tick trong một render và đổi ngữ cảnh khi còn giữ.

Một nguyên mẫu đáp ứng tốt không chỉ “nhận được phím”. Nó phải diễn giải đúng điều người chơi đã làm, giữ dữ kiện đủ lâu để luật nhận, và không tạo thêm ý định mà người chơi chưa gửi.

## Tài liệu tham khảo

- [Godot Engine — Input](https://docs.godotengine.org/en/stable/classes/class_input.html): tra mức giữ, cạnh vừa nhấn/thả, phạm vi frame/physics tick và cách phân biệt truy vấn tổng hợp với event đang xử lý. Dự án thật cần đối chiếu phiên bản engine đã chốt vì nhánh `stable` có thể thay đổi.
- [MDN — KeyboardEvent.repeat](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/repeat): tra dấu hiệu tự lặp của sự kiện bàn phím; lịch lặp menu hoặc gameplay trong bài là chính sách riêng, không phải cấu hình của hệ điều hành.
- [Unity Input System 1.11 — InputAction](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/api/UnityEngine.InputSystem.InputAction.html): tra truy vấn mức/cạnh, phase, ngưỡng và ảnh hưởng của cấu hình cập nhật trước khi nối action tới mô phỏng.
- [Unity Input System 1.11 — Actions](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Actions.html): đối chiếu việc tách mục đích hành động khỏi control/binding. Ví dụ Node của bài là mô hình riêng, không phải bản cài đặt lại Input System.
