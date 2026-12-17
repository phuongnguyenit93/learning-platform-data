# Ánh xạ hành động độc lập với thiết bị

> **Trọng tâm bài học:** giữ ý nghĩa, kiểu giá trị và thời điểm tiêu thụ của hành động ổn định khi đổi nguồn điều khiển. **Nguyên tắc cốt lõi:** tổng hợp tín hiệu trong một ngữ cảnh có quyền trước khi tạo lệnh; binding chỉ diễn đạt ý định, không cấp quyền thay đổi luật chơi.

## Mục tiêu học tập

- Phân biệt tín hiệu thiết bị, binding, giá trị hành động và lệnh gameplay.
- Đặt tên, kiểu dữ liệu và chính sách kích hoạt cho một tập hành động nhỏ.
- Tổng hợp nhiều binding mà không tạo nhấn lặp hoặc thả sớm.
- Tách ngữ cảnh chơi, menu và quyền sử dụng thiết bị của từng người chơi.
- Kiểm chứng cùng một luật bằng các chuỗi đầu vào từ bàn phím, tay cầm và điều khiển chạm giả lập.

Một luật tương tác như “nhận gói khi đứng trong vùng giao” không nên phải biết người chơi vừa bấm phím E, nút phía dưới của tay cầm hay nút chạm trên màn hình. Ba thao tác có thể cùng diễn đạt một ý định, nhưng chúng khác cách đọc trạng thái, đặt tên, hủy và hiển thị lời nhắc. Lớp ánh xạ hành động nằm giữa hai phía đó: nhận dữ liệu từ thiết bị và cung cấp một hợp đồng ổn định cho mã trò chơi.

Điều cần giữ độc lập là **ý nghĩa mà hệ thống gameplay sử dụng**, không phải một lời hứa rằng mọi thiết bị đều có thể thực hiện mọi kiểu tương tác giống hệt nhau. Chuột có dịch chuyển tương đối, cần analog có độ lệch liên tục, còn phím thường chỉ có hai trạng thái. Nếu ép tất cả thành một giá trị mà không ghi đơn vị và chính sách, ta chỉ chuyển sự phụ thuộc sang chỗ khó nhìn hơn.

## 1. Bốn lớp không nên nhập làm một

Một đường đi có thể được mô tả như sau:

| Lớp | Ví dụ | Câu hỏi mà lớp đó trả lời |
| --- | --- | --- |
| Tín hiệu thiết bị | `KeyE` xuống; nút nam của tay cầm đang giữ; con trỏ số 12 được hủy | Điều khiển nào vừa thay đổi? |
| Binding | E hoặc nút nam hoặc nút chạm `use` nối với `interact` | Tín hiệu này được diễn giải thành hành động nào trong ngữ cảnh hiện tại? |
| Hành động đầu vào | `interact.pressed`; `move_x = -0.6` | Người chơi đang biểu đạt loại ý định nào, với giá trị gì? |
| Lệnh và luật gameplay | Yêu cầu giao gói; luật từ chối vì ngoài vùng | Ý định có hợp lệ trong trạng thái game này không, và hệ quả là gì? |

`interact.pressed` chưa phải bằng chứng đã giao thành công. Người chơi có thể đang ở quá xa, phiên đã kết thúc hoặc không còn vật để giao. Lớp ánh xạ không tự sửa điểm số, không tìm vật phẩm gần nhất và không chạy hoạt ảnh nhận thưởng. Nó chỉ cung cấp dữ liệu đủ rõ để bộ điều khiển tạo lệnh. Luật trả kết quả; hình ảnh và âm thanh phản ánh kết quả ấy.

Ví dụ không nên lan khắp game:

```text
Nếu phím E đang xuống hoặc gamepad button 0 đang xuống:
    cộng điểm giao hàng
```

Cách viết này gộp mã thiết bị, cách giữ/nhấn và nghiệp vụ. Đổi phím phải sửa logic điểm; giữ nút có thể cộng nhiều lần; số thứ tự nút chưa chắc có nghĩa trên mọi thiết bị.

Ranh giới mong muốn:

```text
Adapter thiết bị -> ActionFrame -> Điều khiển nhân vật -> Lệnh giao -> Luật
```

Một `ActionFrame` được hiểu là gói giá trị và cạnh hành động mà mô phỏng sẽ tiêu thụ tại một lần cập nhật đã xác định. Nó không nhất thiết trùng một sự kiện hệ điều hành hoặc một khung dựng hình.

### 1.1. Đặt tên theo ý định đúng mức trừu tượng

`press_e` vẫn là tên phím, không phải hành động độc lập thiết bị. `receive_reward_and_play_sound` lại quá sát một chuỗi nghiệp vụ cụ thể. Các tên như `move`, `interact`, `jump`, `pause`, `ui_confirm` thường dễ dùng hơn, nhưng vẫn phải có định nghĩa trong dự án.

Không nên đặt một `confirm` duy nhất cho tất cả những việc từ đóng hướng dẫn, mua vật phẩm đến nhận phần thưởng mà không xét ngữ cảnh. Tên giống nhau không đồng nghĩa quyền thực hiện giống nhau. Cùng nút có thể nối tới `interact` khi chơi và `confirm` trong menu, nhưng chỉ hành động của ngữ cảnh có quyền mới được xuất ra.

## 2. Thiết kế hợp đồng hành động trước bảng binding

Một danh mục hành động có ích cần nêu ít nhất kiểu giá trị, thời điểm tiêu thụ và cách kết hợp các nguồn.

| Hành động mẫu | Kiểu và miền giá trị | Cách dùng | Điều phải chốt |
| --- | --- | --- | --- |
| `move_x` | Scalar từ -1 đến 1 | Đọc trạng thái mỗi tick | Hai phím trái/phải; gộp với cần analog thế nào? |
| `interact` | Button | Tạo lệnh từ cạnh nhấn | Hai binding cùng giữ có tạo hai lần nhấn không? |
| `look_delta` | Vector dịch chuyển | Tiêu thụ một lượng thay đổi | Đơn vị, độ nhạy và khoảng tích lũy |
| `look_rate` | Vector tốc độ mong muốn | Tích phân theo thời gian | Có phải nhân delta time; hệ trục nào? |
| `ui_confirm` | Button | Duyệt UI trong ngữ cảnh menu | Ai sở hữu sự kiện; có chuyển tiếp xuống gameplay không? |

Không dùng chung tên và cách tính cho `look_delta` của chuột với `look_rate` của cần phải nếu một bên là lượng dịch chuyển đã tích lũy còn bên kia là tốc độ. Việc đầu ra đều có hai số chưa làm chúng có cùng ý nghĩa. Có thể tạo một lớp điều khiển camera hiểu cả hai hợp đồng, rồi tạo ra cùng kiểu lệnh camera sau khi đã xử lý thời gian và đơn vị.

### 2.1. Giá trị, cạnh nhấn và thao tác giữ là ba dữ kiện

Giả sử một button có trạng thái `down` bằng 0 hoặc 1:

- `pressed` xuất hiện khi trạng thái tổng hợp chuyển từ 0 sang 1.
- `released` xuất hiện khi trạng thái tổng hợp chuyển từ 1 sang 0.
- `down = 1` diễn tả trạng thái còn giữ, không tự tạo thêm cạnh nhấn.

Một thao tác chạm xuống rồi nhấc lên giữa hai tick có thể bắt đầu và kết thúc khi mô phỏng chưa đọc. Nếu chỉ giữ snapshot cuối bằng 0, thao tác sẽ biến mất. Vì vậy, với hành động theo cạnh, hệ thống thường cần hàng chờ hoặc latch phù hợp. Trong ví dụ ở phần sau, cả `pressed` và `released` đều được giữ theo thứ tự đến cho đến lần `drain` kế tiếp.

Chính sách “giữ một giây mới xác nhận”, “nhấn hai lần” hay “lặp menu sau một khoảng trễ” là tầng diễn giải thời gian bổ sung. Nó cần đồng hồ, ngưỡng và quy tắc hủy riêng. Không lấy sự kiện lặp bàn phím của hệ điều hành làm cách thực hiện dùng chung cho mọi thiết bị.

### 2.2. Composite không giống danh sách các nút thay thế

Hai phím trái và phải có thể tạo một composite một chiều:

\[
x_\text{keyboard}=\operatorname{clamp}(D-A,-1,1)
\]

Nếu cả A và D cùng xuống thì kết quả bằng 0 theo chính sách của ví dụ. Đây là **chính sách thiết kế**, không phải cách giải quyết đối nghịch bắt buộc của mọi trò chơi. Một trò chơi khác có thể chọn hướng được nhấn sau cùng, nhưng cần ghi rõ cách quyết định khi timestamp bằng nhau hoặc khi thay thiết bị.

Trong khi đó, E và nút nam cùng nối với `interact` thường là các cách thay thế để yêu cầu cùng một hành động. Tổng hợp chúng bằng OR sẽ giữ `interact = 1` chừng nào còn ít nhất một nguồn xuống. Thả E khi tay cầm vẫn giữ không được làm phát `released` cho toàn bộ hành động.

### 2.3. Không cộng mọi nguồn analog một cách tùy tiện

Giả sử bàn phím đang cho +1 và cần analog cho +0.7. Cộng thành +1.7 có thể làm nhân vật đi nhanh hơn chỉ vì dùng hai thiết bị. Trong nguyên mẫu này:

1. Tính mỗi composite trong phạm vi thiết bị của nó.
2. Giới hạn kết quả từng composite vào [-1, 1].
3. Chọn nguồn có độ lớn tuyệt đối lớn nhất.
4. Nếu bằng nhau, nhóm đứng trước trong cấu hình thắng.

Khi bàn phím cho +1 và tay cầm cho -1, bàn phím thắng vì được liệt kê trước. Điều này không phải một định luật về trải nghiệm; đó là một quy tắc quyết định có thể viết test. Nếu dự án chỉ cho một sơ đồ thiết bị hoạt động mỗi thời điểm, hãy làm việc chuyển sơ đồ thành một quyết định rõ ràng thay vì dựa vào thứ tự callback.

## 3. Ngữ cảnh và vòng đời là một phần của ánh xạ

Một lớp input đúng trong màn chơi vẫn có thể sai khi mở menu, đổi người chơi hoặc rút tay cầm. Bảng binding không đủ để mô tả những thời điểm đó.

```mermaid
flowchart LR
    D["Adapter bàn phím, tay cầm, cảm ứng"] --> N["Tín hiệu chuẩn hóa có danh tính nguồn"]
    N --> O["Chọn nguồn thuộc người chơi"]
    O --> C["Chọn ngữ cảnh có quyền"]
    C --> B["Binding và composite"]
    B --> A["Trạng thái cùng cạnh hành động"]
    A --> F["ActionFrame của tick"]
    F --> L["Lệnh và luật gameplay"]
    C --> R["Hủy và chờ nguồn về trung tính"]
    R --> B
```

### 3.1. Mở menu không nên làm nút đang giữ bấm xác nhận luôn

Tình huống:

1. Người chơi giữ nút nam để tương tác.
2. Game chuyển sang màn chọn.
3. Nút nam cũng được gán cho `confirm`.

Nếu chỉ tính lại binding từ trạng thái vật lý đang giữ, `confirm` có thể lập tức chuyển 0 sang 1. Người chơi chưa thực hiện một thao tác mới để chọn mục đó.

Ví dụ dùng chính sách **chờ về trung tính**: khi đổi ngữ cảnh, đánh dấu các nguồn đang khác 0 là bị chặn; chỉ bỏ chặn một nguồn khi nhận được giá trị 0 của chính nguồn đó. Sau đó, lần nhấn hoặc lệch cần mới được tính. Các cạnh chưa tiêu thụ của ngữ cảnh cũ bị hủy, không phát lại trong menu. Hành động cũ đang hoạt động được trả dưới dạng `canceled`, không giả làm một lần thả vật lý bình thường.

Đây là chính sách bảo thủ cho nguyên mẫu. Một menu điều chỉnh thanh trượt có thể muốn giữ giá trị analog xuyên ngữ cảnh; khi đó phải thiết kế và kiểm tra một chính sách khác. Không âm thầm thay đổi quy tắc giữa các thiết bị.

### 3.2. Mất tiêu điểm và mất thiết bị cần đường hủy

Khi cửa sổ không còn nhận đầu vào, sự kiện thả phím có thể không tới theo đường mà code mong đợi. Khi tay cầm bị rút, nó không có nghĩa mọi button đều gửi một sự kiện release như bình thường. Hãy quy định:

- Hủy các hành động đang chờ khi ngữ cảnh không còn quyền.
- Chốt lại trạng thái từ adapter khi nguồn có thể được đọc lại.
- Không chấp nhận callback có token thiết bị/phiên cũ sau khi đã ghép lại.
- Không giữ một trục khác 0 mãi do không nhận lần lấy mẫu kế tiếp.
- Với nút chạm, xử lý cả đường cancel, không chỉ đường nhấc tay thành công.

Lõi ví dụ không theo dõi phần cứng thật. Nó cung cấp `boundary` để minh họa điểm hủy và chặn nguồn đang giữ. Adapter của ứng dụng thật còn phải quy định khi nào được nhận tín hiệu trở lại, cách gửi trung tính khi rút thiết bị, cách xử lý key repeat và cách nhận biết đúng thiết bị đã kết nối lại.

### 3.3. Độc lập thiết bị không đồng nghĩa mọi người chơi dùng chung input

Trong chơi hai người, không được cho toàn bộ gamepad cùng đổ vào một `move`. Cần có lớp ghép người chơi với nguồn trước ánh xạ hành động: người chơi P1 nhận tay cầm nào, bàn phím có dùng chung hay không, khi mất tay cầm thì ai được quyền nhận thiết bị thay thế.

Nguyên mẫu chỉ có một người chơi và nguồn `pad1` đã được chọn trước. Các chuỗi ID là tên nội bộ của adapter, **không phải chuẩn chỉ số của Gamepad API, SDL hoặc một engine**. Một adapter thật chịu trách nhiệm dịch đường điều khiển hợp lệ của nền tảng vào ID đã đăng ký.

## 4. Ví dụ hoàn chỉnh: ba cách gửi cùng một gói

### 4.1. Phạm vi và điều kiện nghiệm thu

Ta có một đoạn đường biểu diễn trên một trục từ x = 0 đến x = 2, tính bằng đơn vị thế giới. Nhân vật di chuyển với tốc độ tối đa 1 đơn vị/giây. Tại x = 2, cạnh nhấn `interact` có thể giao một gói; giữ nút không giao thêm. Sau khi đã giao, trạng thái không đổi vì thao tác tương tác lặp lại.

Bàn phím, tay cầm và nút chạm là **dữ liệu giả lập** đi vào cùng một mapper. Chương trình không đọc bàn phím hệ điều hành, không mở cửa sổ và không kết nối tay cầm. Đầu ra là log cùng assertion chạy được trong Node.js có hỗ trợ private class fields. Lưu toàn bộ đoạn sau thành `action-map.cjs`, chạy `node action-map.cjs`. Không cần package ngoài.

Quy tắc của mapper:

- Chỉ nhận nguồn đã đăng ký; nguồn không biết trả `false`, không lưu vào bảng trạng thái.
- Nguồn button chỉ nhận 0 hoặc 1; trục nhận số hữu hạn trong [-1, 1].
- Cạnh button được tính trên trạng thái tổng hợp, không theo số sự kiện thô.
- Hàng chờ cạnh tối đa 64; đầy thì báo lỗi trước khi cập nhật trạng thái.
- `boundary` hủy cạnh cũ, xuất danh sách hủy và chặn các nguồn đang khác 0 cho tới trung tính.
- Đóng mapper là kết thúc vòng đời; không dùng lại cho phiên sau.

```javascript
'use strict';
const assert = require('node:assert/strict');

function requireObject(value, label) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new TypeError(label);
  }
}
function compile(profile) {
  requireObject(profile, 'profile');
  requireObject(profile.controls, 'controls');
  requireObject(profile.contexts, 'contexts');
  const controls = new Map();
  for (const [id, type] of Object.entries(profile.controls)) {
    if (!id || !['button', 'axis'].includes(type)) {
      throw new TypeError('invalid control');
    }
    controls.set(id, type);
  }
  if (!controls.size) throw new TypeError('empty controls');
  const contexts = new Map();
  for (const [context, definitions] of Object.entries(profile.contexts)) {
    if (!/^[a-z][a-z0-9_]*$/.test(context)) throw new TypeError('context id');
    requireObject(definitions, 'action definitions');
    const actions = new Map();
    const used = new Set();
    function claim(id, buttonOnly = false) {
      if (!controls.has(id) || used.has(id) ||
          (buttonOnly && controls.get(id) !== 'button')) {
        throw new TypeError('unknown, repeated or incompatible binding');
      }
      used.add(id);
      return id;
    }
    for (const [name, spec] of Object.entries(definitions)) {
      if (!/^[a-z][a-z0-9_]*$/.test(name)) throw new TypeError('action id');
      requireObject(spec, 'action specification');
      if (spec.type === 'button') {
        if (!Array.isArray(spec.sources) || !spec.sources.length) {
          throw new TypeError('button sources');
        }
        actions.set(name, { type: 'button',
          sources: spec.sources.map(id => claim(id, true)) });
      } else if (spec.type === 'axis') {
        if (!Array.isArray(spec.groups) || !spec.groups.length) {
          throw new TypeError('axis groups');
        }
        const groups = spec.groups.map(group => {
          if (!Array.isArray(group) || !group.length) throw new TypeError('group');
          return group.map(part => {
            requireObject(part, 'axis part');
            if (part.weight !== 1 && part.weight !== -1) {
              throw new TypeError('axis weight');
            }
            return { source: claim(part.source), weight: part.weight };
          });
        });
        actions.set(name, { type: 'axis', groups });
      } else {
        throw new TypeError('action type');
      }
    }
    if (!actions.size) throw new TypeError('empty context');
    contexts.set(context, actions);
  }
  if (!contexts.size) throw new TypeError('empty contexts');
  return { controls, contexts };
}

class ActionMapper {
  #profile; #raw = new Map(); #blocked = new Set();
  #context; #values; #edges = []; #closed = false;
  constructor(profile, context) {
    this.#profile = compile(profile);
    if (!this.#profile.contexts.has(context)) throw new TypeError('context');
    this.#context = context;
    this.#values = this.#evaluate(this.#raw, this.#blocked);
  }
  #checkOpen() {
    if (this.#closed) throw new Error('mapper closed');
  }
  #evaluate(raw, blocked) {
    const read = id => blocked.has(id) ? 0 : (raw.get(id) ?? 0);
    const result = {};
    for (const [name, spec] of this.#profile.contexts.get(this.#context)) {
      if (spec.type === 'button') {
        result[name] = spec.sources.some(id => read(id) === 1) ? 1 : 0;
      } else {
        let best = 0;
        for (const group of spec.groups) {
          const sum = group.reduce((s, p) => s + read(p.source) * p.weight, 0);
          const value = Math.max(-1, Math.min(1, sum));
          if (Math.abs(value) > Math.abs(best)) best = value;
        }
        result[name] = best === 0 ? 0 : best;
      }
    }
    return result;
  }
  write(source, value) {
    this.#checkOpen();
    const type = this.#profile.controls.get(source);
    if (!type) return false;
    if (typeof value !== 'number' || !Number.isFinite(value) ||
        value < -1 || value > 1 ||
        (type === 'button' && value !== 0 && value !== 1)) {
      throw new TypeError('invalid normalized value');
    }
    const raw = new Map(this.#raw);
    const blocked = new Set(this.#blocked);
    if (value === 0) { raw.delete(source); blocked.delete(source); }
    else raw.set(source, value);
    const next = this.#evaluate(raw, blocked);
    const edges = [];
    for (const [name, spec] of this.#profile.contexts.get(this.#context)) {
      if (spec.type === 'button' && next[name] !== this.#values[name]) {
        edges.push(Object.freeze({ action: name,
          phase: next[name] ? 'pressed' : 'released' }));
      }
    }
    if (this.#edges.length + edges.length > 64) {
      throw new RangeError('action edge queue full');
    }
    this.#raw = raw;
    this.#blocked = blocked;
    this.#values = next;
    this.#edges.push(...edges);
    return true;
  }
  boundary(nextContext) {
    this.#checkOpen();
    if (!this.#profile.contexts.has(nextContext)) throw new TypeError('context');
    const canceled = Object.entries(this.#values)
      .filter(([, value]) => value !== 0)
      .map(([action, value]) => Object.freeze({
        context: this.#context, action, phase: 'canceled', value
      }));
    this.#blocked = new Set([...this.#raw]
      .filter(([, value]) => value !== 0).map(([id]) => id));
    this.#edges = [];
    this.#context = nextContext;
    this.#values = this.#evaluate(this.#raw, this.#blocked);
    return Object.freeze(canceled);
  }
  drain() {
    this.#checkOpen();
    const frame = Object.freeze({ context: this.#context,
      values: Object.freeze({ ...this.#values }),
      edges: Object.freeze([...this.#edges]) });
    this.#edges = [];
    return frame;
  }
  close() {
    if (this.#closed) return;
    this.#closed = true;
    this.#raw.clear();
    this.#blocked.clear();
    this.#edges = [];
    this.#values = {};
  }
}

const PROFILE = {
  controls: {
    'kbd:KeyA': 'button', 'kbd:KeyD': 'button', 'kbd:KeyE': 'button',
    'pad1:lx': 'axis', 'pad1:south': 'button',
    'touch:left': 'button', 'touch:right': 'button', 'touch:use': 'button'
  },
  contexts: {
    play: {
      move_x: { type: 'axis', groups: [
        [{ source: 'kbd:KeyD', weight: 1 }, { source: 'kbd:KeyA', weight: -1 }],
        [{ source: 'pad1:lx', weight: 1 }],
        [{ source: 'touch:right', weight: 1 }, { source: 'touch:left', weight: -1 }]
      ] },
      interact: { type: 'button',
        sources: ['kbd:KeyE', 'pad1:south', 'touch:use'] }
    },
    menu: {
      confirm: { type: 'button', sources: ['kbd:KeyE', 'pad1:south', 'touch:use'] }
    }
  }
};

function updateDelivery(state, frame, dt) {
  if (frame.context !== 'play') return state;
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) throw new RangeError('dt');
  if (state.delivered) return state;
  const x = Math.max(0, Math.min(2, state.x + frame.values.move_x * dt));
  const wantsDelivery = frame.edges.some(e =>
    e.action === 'interact' && e.phase === 'pressed');
  return Object.freeze({ x, delivered: wantsDelivery && x === 2 });
}

function runRoute(moveSource, useSource) {
  const mapper = new ActionMapper(PROFILE, 'play');
  let state = Object.freeze({ x: 0, delivered: false });
  mapper.write(moveSource, 1);
  state = updateDelivery(state, mapper.drain(), 1);
  assert.equal(state.x, 1);
  state = updateDelivery(state, mapper.drain(), 1);
  assert.equal(state.x, 2);
  mapper.write(moveSource, 0);
  mapper.write(useSource, 1);
  state = updateDelivery(state, mapper.drain(), 0);
  assert.equal(state.delivered, true);
  const afterHold = updateDelivery(state, mapper.drain(), 1);
  assert.equal(afterHold, state);
  mapper.close();
  assert.throws(() => mapper.write(moveSource, 1), /closed/);
  return state;
}

const routes = [
  runRoute('kbd:KeyD', 'kbd:KeyE'),
  runRoute('pad1:lx', 'pad1:south'),
  runRoute('touch:right', 'touch:use')
];
assert.deepEqual(routes[0], routes[1]);
assert.deepEqual(routes[1], routes[2]);

const m = new ActionMapper(PROFILE, 'play');
m.write('kbd:KeyE', 1);
m.write('kbd:KeyE', 1); // cùng trạng thái: không tạo cạnh mới
m.write('pad1:south', 1);
m.write('kbd:KeyE', 0); // tay cầm vẫn giữ
assert.deepEqual(m.drain().edges, [{ action: 'interact', phase: 'pressed' }]);
assert.equal(m.drain().values.interact, 1);
m.write('pad1:south', 0);
assert.deepEqual(m.drain().edges, [{ action: 'interact', phase: 'released' }]);

m.write('kbd:KeyD', 1);
m.write('kbd:KeyA', 1);
assert.equal(m.drain().values.move_x, 0);
m.write('pad1:lx', 0.6);
assert.equal(m.drain().values.move_x, 0.6);
m.write('kbd:KeyA', 0);
m.write('pad1:lx', -1);
assert.equal(m.drain().values.move_x, 1); // hòa độ lớn: nhóm bàn phím đứng trước

m.write('pad1:south', 1);
const canceled = m.boundary('menu');
assert.ok(canceled.some(e => e.action === 'interact' && e.phase === 'canceled'));
assert.equal(m.drain().values.confirm, 0);
m.write('pad1:south', 1); // vẫn giữ: không xác nhận menu
assert.deepEqual(m.drain().edges, []);
m.write('pad1:south', 0);
m.write('pad1:south', 1); // thao tác mới sau trung tính
assert.deepEqual(m.drain().edges, [{ action: 'confirm', phase: 'pressed' }]);

m.boundary('play');
m.write('touch:use', 1);
m.write('touch:use', 0); // chạm ngắn giữa hai lần drain
const tap = m.drain();
assert.equal(tap.values.interact, 0);
assert.deepEqual(tap.edges, [
  { action: 'interact', phase: 'pressed' },
  { action: 'interact', phase: 'released' }
]);
assert.equal(m.write('unknown:control', 1), false);
const beforeInvalid = m.drain();
assert.throws(() => m.write('pad1:lx', NaN), /normalized/);
assert.throws(() => m.write('kbd:KeyE', 0.5), /normalized/);
assert.deepEqual(m.drain(), beforeInvalid);
m.close();
m.close();
console.log(JSON.stringify({ routes, checks: 'PASS' }, null, 2));
```

Kết quả cuối của cả ba tuyến đều là `{ "x": 2, "delivered": true }` và dòng `checks` là `PASS`. Điều đó chứng minh lõi minh họa cho cùng kết quả với ba tập tín hiệu được cung cấp; **không chứng minh** cảm giác điều khiển, lời nhắc hoặc phần cứng của ba thiết bị đã được kiểm tra.

### 4.2. Các lựa chọn thiết kế cần nhìn thấy trong mã

**Thứ nhất, gameplay không nhận tên nguồn.** `updateDelivery` chỉ đọc `context`, `move_x` và cạnh `interact`. Đổi KeyE thành một binding khác không đổi luật đứng ở x = 2. Giới hạn x và điều kiện giao vẫn thuộc gameplay, không chuyển vào cấu hình input.

**Thứ hai, cạnh tính sau tổng hợp.** Hai nguồn `interact` cùng giữ chỉ làm một hành động đang xuống. Khi một nguồn thả, mapper vẫn đọc trạng thái nguồn còn lại trước khi tạo cạnh. Điều này tránh việc giao diện báo “đã thả” trong khi người chơi vẫn giữ tay cầm.

**Thứ ba, nhóm thiết bị có thứ tự xác định.** Composite bàn phím xử lý đối nghịch trong chính nó; sau đó các nhóm cạnh tranh bằng độ lớn. Sự kiện đến sau không tự trở thành nguồn thắng khi hai giá trị bằng nhau. Nếu thay chính sách, hãy sửa cả đặc tả và các assertion tương ứng.

**Thứ tư, đổi ngữ cảnh là một ranh giới rõ.** `boundary` không biến mọi nguồn đang giữ thành một loạt nút nhấn mới. Nó hủy cạnh chưa dùng và đòi trung tính trước khi nhận lại nguồn đó. Bộ gọi có thể dùng danh sách `canceled` để dừng một thao tác nạp đang chờ. Một lần hủy không mặc nhiên bằng thao tác thả để xác nhận hành động.

**Thứ năm, cấu hình được biên dịch thành bản riêng.** Các bảng nguồn và nhóm binding được sao chép thành cấu trúc mapper sở hữu. Sửa object `PROFILE` sau khi tạo mapper không âm thầm thay đổi hợp đồng giữa tick. Mẫu không cung cấp API đổi phím trực tiếp; một quy trình thay cấu hình thật cần validate bản mới và chuyển tại ranh giới đã chốt.

**Thứ sáu, đầy hàng chờ không được làm mất một nửa thay đổi.** `write` tính trạng thái và cạnh kế tiếp trong dữ liệu tạm, kiểm tra giới hạn, rồi mới gán. Nếu đầy, bộ gọi phải xử lý lỗi, thường bằng cách đưa hệ input về ranh giới an toàn và báo dấu vết chẩn đoán. Không bắt lỗi rồi tiếp tục giả vờ rằng lần thả đã được tiếp nhận.

### 4.3. Giới hạn và nhánh biên của sản phẩm mẫu

Mẫu chủ ý chỉ có axis một chiều và button; không có chord, gesture, nhiều người chơi, lưu đổi phím hay phân biệt tap/hold theo thời gian. Nó còn cấm một nguồn được dùng cho hai hành động khác nhau trong cùng ngữ cảnh để tránh nhập nhằng. Đó là giới hạn của mẫu, không phải giới hạn chung của action mapping.

Khi nguồn analog đi về 0.01 thay vì 0, chính sách chờ trung tính của ví dụ vẫn chặn nó. Trong ứng dụng thật, adapter nên xác định trung tính sau deadzone theo hợp đồng, đồng thời dùng ngưỡng ổn định thích hợp khi cần. Không thêm epsilon vào mọi nguồn một cách tùy tiện; phím số và trục analog không có cùng ý nghĩa sai số.

`updateDelivery` là một nguyên mẫu nhỏ: mỗi lần cập nhật chỉ dùng việc có ít nhất một cạnh nhấn để tạo tối đa một yêu cầu giao. Nếu game cần đếm hai lần nhấn nhanh trước tick, bộ điều khiển phải chuyển từng cạnh thành lệnh riêng theo thứ tự, rồi để luật xử lý. Mapper đã giữ thứ tự cạnh; gameplay mẫu đã chọn gộp theo nhu cầu của một gói duy nhất.

## 5. Nối adapter thật mà không kéo tên thiết bị vào gameplay

### 5.1. Bàn phím và văn bản không phải một đường dùng chung

Adapter bàn phím có thể dịch sự kiện xuống/lên vào `write('kbd:KeyD', 1/0)`. Cần chọn rõ ánh xạ theo vị trí vật lý hay ký tự theo bố cục. Với Web, `KeyboardEvent.code` dùng cho vị trí phím, còn `key` liên quan tới giá trị phím được diễn giải. Tên nội bộ `KeyA` không đủ để in chữ “A” cho mọi bố cục. Hãy giữ lớp nhãn hiển thị riêng và kiểm tra API cùng khả năng tương thích trên môi trường đích.

Khi người chơi đang nhập tên, không nên coi chữ A, D hoặc E là lệnh di chuyển/tương tác. UI cần sở hữu ngữ cảnh nhập văn bản hoặc chặn đường gameplay phù hợp. Với composition/IME, không dùng một phép lọc phím đơn giản thay cho hệ nhập văn bản của nền tảng.

### 5.2. Tay cầm cần hồ sơ điều khiển, không chỉ số thứ tự

Adapter cần biết nguồn nào thuộc người chơi và cách chuẩn hóa nút, trục, deadzone, trigger. Không mặc định một button index luôn là cùng tên hoặc cùng vị trí trên mọi thiết bị. Nếu API cung cấp mapping chuẩn, dùng theo hợp đồng API; với thiết bị khác, cần đường cấu hình hoặc từ chối hỗ trợ có thông báo rõ.

Chỉ gán `pad1:lx` sau khi đã chốt dấu: giá trị dương có phải ý định sang phải trong game không? Trục Y của thiết bị và trục Y thế giới có thể khác dấu. Đảo trục thuộc cấu hình xử lý input, không nên nằm rải rác trong code di chuyển từng nhân vật.

### 5.3. Nút chạm là một nguồn trạng thái có vòng đời

Một nút ảo có thể giữ nhiều pointer. Nếu người chơi đặt hai ngón lên cùng nút rồi nhấc một ngón, adapter không được phát 0 khi ngón kia vẫn còn giữ. Hãy tổng hợp pointer trong phạm vi nút, sau đó mới ghi một nguồn `touch:use` vào mapper. Điều này tương tự việc nhiều binding cùng nối một hành động nhưng xảy ra ở tầng adapter thấp hơn.

Cần chốt pointer rời vùng nút có tiếp tục giữ không, capture có hiệu lực đến đâu và cancel có giải phóng nguồn không. Mẫu không có giao diện touch, nên kiểm tra tín hiệu giả lập không thay thế việc thử thao tác ngón tay trên thiết bị thật.

### 5.4. Lời nhắc và ghi nhận hành vi

Gameplay yêu cầu hiển thị hành động `interact`; UI tìm binding và nhãn tương ứng với sơ đồ đang dùng. Nếu lưu chuỗi “Nhấn E” trong logic nhiệm vụ, việc đổi phím hoặc chuyển tay cầm sẽ làm hướng dẫn sai. Nếu đổi lời nhắc chỉ vì một cần analog trôi nhẹ, giao diện có thể nhấp nháy giữa hai bộ biểu tượng. Nên dùng dấu hiệu hoạt động có ý nghĩa và chính sách ổn định riêng cho việc chọn bộ nhãn.

Để phát lại lỗi gameplay, ghi lệnh hoặc `ActionFrame` cùng tick, cấu hình binding/phiên và chính sách điều khiển cần thiết. Không cần thu toàn bộ phím thô ngoài phạm vi game. Cùng tín hiệu vật lý với cấu hình khác có thể mang ý nghĩa khác; vì vậy “đã bấm nút 0” thường là dấu vết kém hơn một lệnh đã chuẩn hóa có ngữ cảnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao gây sai | Hướng sửa có thể kiểm tra |
| --- | --- | --- |
| `interact` có tên đẹp nhưng trong luật vẫn hỏi KeyE | Nhánh đặc biệt của bàn phím vẫn quyết định nghiệp vụ | Chạy cùng test gameplay bằng ba nguồn giả lập mà không đổi code luật |
| Mỗi keydown đều sinh `pressed` | Lặp hệ điều hành hoặc sự kiện trùng trở thành nhiều yêu cầu | Tính cạnh từ trạng thái tổng hợp; thử hai lần ghi 1 liên tiếp |
| Thả một binding làm thả cả hành động | Không giữ trạng thái từng nguồn đang đóng góp | Thử E và tay cầm cùng giữ; chỉ có release khi nguồn cuối về 0 |
| Cộng các trục rồi quên giới hạn hoặc chính sách | Dùng hai thiết bị làm tăng tốc hoặc hướng nhảy khó đoán | Tách composite theo nhóm; ghi rõ cách chọn và ca hòa |
| Mở menu trong khi giữ nút liền xác nhận một mục | Ngữ cảnh mới được kích hoạt bởi thao tác cũ | Hủy cạnh cũ, chặn nguồn đang giữ tới trung tính hoặc đặc tả chính sách khác |
| Thấy `interact.pressed` là cộng điểm ngay | Ánh xạ bị nhầm với quyền gameplay | Tạo yêu cầu; luật kiểm tra vị trí, phiên và vật đang có |
| Cùng giá trị vector nên dùng cùng công thức cho chuột/cần | Dịch chuyển và tốc độ bị trộn đơn vị | Tách `look_delta` và `look_rate`, chuyển về lệnh camera ở tầng có hiểu thời gian |

## Bài thực hành

### Bài 1. Đối soát nhiều binding của một button

Trong ngữ cảnh `play`, ban đầu mọi nguồn là 0. Không gọi `drain` cho đến hết chuỗi sau:

1. E xuống.
2. Nút `pad1:south` xuống.
3. E được báo xuống lần nữa.
4. E thả.
5. Nút tay cầm thả.
6. `touch:use` xuống rồi thả trước lần cập nhật kế tiếp.

Hãy lập bảng trạng thái `interact` sau từng bước và danh sách cạnh mà `drain` phải trả. Giải thích vì sao số nguồn từng tham gia không phải số lần gameplay nhận yêu cầu giao.

### Bài 2. Tìm một quy tắc chọn trục có thể giải thích

Giữ chính sách của mẫu: composite bàn phím trước, tay cầm sau, touch cuối. Xét bốn trường hợp độc lập, mỗi trường hợp bắt đầu từ trung tính:

| Ca | Bàn phím | Tay cầm | Touch |
| --- | --- | --- | --- |
| A | A và D cùng giữ | +0.4 | 0 |
| B | D giữ | -1 | 0 |
| C | A giữ | +0.7 | nút phải giữ |
| D | không giữ | -0.3 | nút trái và phải cùng giữ |

Tính `move_x` của mỗi ca. Sau đó đề xuất một test để chứng minh thả phím D không làm xóa đóng góp còn giữ của cần tay cầm. Không thay chính sách chỉ để khớp kết quả mong muốn.

### Bài 3. Đổi ngữ cảnh với đầu vào còn giữ

Ban đầu ở `play`, `pad1:south = 1` và mapper có một cạnh `interact.pressed` chưa tiêu thụ. Gọi `boundary('menu')`, rồi lần lượt ghi các giá trị cho cùng nguồn: 1, 0, 1. Gọi `drain` ngay sau boundary và sau từng lần ghi.

Nộp bốn `ActionFrame` ở menu, danh sách hủy của boundary và giải thích việc thiếu một thao tác mới sẽ gây ra điều gì nếu không có chính sách chờ trung tính. Nêu thêm cách kiểm tra tương tự khi rút rồi ghép lại tay cầm mà không giả định chỉ số thiết bị cũ vẫn còn hợp lệ.

### Bài 4. Thay hồ sơ binding mà không mang thao tác cũ sang bản mới

Xét một mapper độc lập chỉ có ngữ cảnh `play` và hành động button `interact`. Hồ sơ P khai báo ba nguồn button `kbd:KeyE`, `kbd:KeyF`, `pad:south`; ban đầu `interact.sources = ['kbd:KeyE', 'pad:south']`. Mapper M1 được tạo từ P. Sau **mỗi hàng** dưới đây, đọc `drain` của mapper đang có quyền và ghi giá trị `interact` cùng các cạnh; ban đầu mọi nguồn trung tính.

| Hàng | Dữ kiện và thao tác |
| --- | --- |
| 1 | M1 nhận `kbd:KeyE = 1` |
| 2 | Sửa object P bên ngoài để sources là `['kbd:KeyF', 'pad:south']`; M1 nhận `kbd:KeyE = 0` |
| 3 | M1 nhận `kbd:KeyF = 1` |
| 4 | Chuẩn bị M2 từ P đã sửa. Trước khi công bố M2, nạp snapshot vật lý E = 0, F = 1, pad = 0 bằng `write`, rồi gọi `boundary('play')`. Đổi routing từ revision 1 sang revision 2 và đóng M1. Không đưa cạnh trong lúc chuẩn bị vào gameplay |
| 5 | Một callback trễ mang revision 1 và E = 1 tới router; sau đó M2 được lấy mẫu lại với F = 1 |
| 6 | M2 nhận F = 0 |
| 7 | M2 nhận F = 1 |
| 8 | M2 nhận pad = 1, rồi F = 0; không drain ở giữa hai lần ghi này |
| 9 | M2 nhận pad = 0 |

Nộp bảng chín kết quả, danh sách hủy trong bước chuẩn bị M2 và quy tắc router xử lý callback cũ. Giải thích vì sao chỉ sửa P không đổi được M1; vì sao snapshot F đang giữ không được xác nhận tương tác ngay; và phải giữ bản đang chạy ra sao nếu P mới sai cấu trúc. Không cần thêm API đổi binding vào lớp `ActionMapper`.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau E xuống là 1 và có `pressed`. Nút tay cầm xuống không đổi tổng hợp. E xuống trùng không đổi. E thả vẫn là 1. Tay cầm thả làm trạng thái về 0 và có `released`. Touch xuống rồi thả tạo tiếp `pressed`, `released`, trạng thái cuối bằng 0. Danh sách cạnh theo thứ tự là `pressed, released, pressed, released`. Có hai khoảng hoạt động tách rời, không phải ba lần nhấn theo ba thiết bị. Trong gameplay mẫu chỉ có một gói và bộ điều khiển gộp các cạnh nhấn trong một frame thành tối đa một yêu cầu; một game đếm nhấn cần chính sách tiêu thụ khác.

| Bước | `interact` sau bước | Cạnh mới thêm vào hàng chờ |
| --- | ---: | --- |
| 1: E xuống | 1 | `pressed` |
| 2: pad xuống | 1 | Không |
| 3: E xuống trùng | 1 | Không |
| 4: E thả | 1 | Không |
| 5: pad thả | 0 | `released` |
| 6: touch xuống rồi thả | 0 | `pressed`, rồi `released` |

Hai thay đổi trong bước 6 được giữ đủ cạnh dù giá trị cuối bước bằng 0; bảng dùng trạng thái cuối mỗi bước chứ không bỏ qua trạng thái 1 trung gian.

**Bài 2.** Ca A: bàn phím triệt tiêu về 0, nên +0.4 của tay cầm được chọn. Ca B: +1 và -1 bằng độ lớn; bàn phím đứng trước nên kết quả +1. Ca C: -1 bàn phím và +1 touch bằng độ lớn; bàn phím đứng trước nên kết quả -1. Ca D: composite touch triệt tiêu về 0, cần còn -0.3 nên kết quả -0.3. Một test độc lập: ghi D = 1, cần = +0.4, đọc được +1; ghi D = 0, đọc được +0.4. Không ghi 0 vào toàn bộ hành động vì chỉ một nguồn vừa thả.

**Bài 3.** Boundary trả một phần tử hủy `interact` có giá trị 1 trong ngữ cảnh `play`; cạnh nhấn chưa tiêu thụ bị bỏ. Bốn lần drain ở menu lần lượt có `confirm = 0`, `0`, `0`, `1`; chỉ lần cuối có `confirm.pressed`. Nguồn vẫn là 1 sau boundary không được tính như thao tác mới. Với thiết bị kết nối lại, tạo hoặc xác minh token nguồn mới, hủy quyền của adapter cũ và thử callback cũ đến sau; đầu vào thiết bị cũ không được điều khiển người chơi mới. Chính sách chờ trung tính của thiết bị mới cần được kiểm tra bằng trạng thái lấy mẫu thật, không chỉ bằng việc tên index giống nhau.

| Lần drain ở menu | `context` | `values` | `edges` |
| --- | --- | --- | --- |
| Ngay sau boundary | `menu` | `{ confirm: 0 }` | `[]` |
| Sau ghi 1 còn giữ | `menu` | `{ confirm: 0 }` | `[]` |
| Sau ghi 0 trung tính | `menu` | `{ confirm: 0 }` | `[]` |
| Sau ghi 1 mới | `menu` | `{ confirm: 1 }` | `[{ action: 'confirm', phase: 'pressed' }]` |

Danh sách hủy đầy đủ là `[{ context: 'play', action: 'interact', phase: 'canceled', value: 1 }]`. Không có `move_x` trong các frame menu vì ngữ cảnh này chỉ khai báo `confirm`.

**Bài 4.** Kết quả của hợp đồng đã cho:

| Hàng | Mapper có quyền | `interact` | Cạnh trả về | Lý do |
| --- | --- | ---: | --- | --- |
| 1 | M1 | 1 | `pressed` | E thuộc hồ sơ đã biên dịch của M1 |
| 2 | M1 | 0 | `released` | M1 vẫn theo hồ sơ cũ; đổi object P không thay bản đã biên dịch |
| 3 | M1 | 0 | Không | F đã đăng ký làm nguồn nhưng chưa là binding của M1 |
| 4 | M2 | 0 | Không | Cạnh do nạp snapshot bị hủy; F đang giữ bị chặn tới trung tính |
| 5 | M2 | 0 | Không | Router bỏ revision 1 trước khi gọi mapper; F = 1 vẫn đang bị chặn |
| 6 | M2 | 0 | Không | F về 0 chỉ gỡ chặn, không tạo một lần thả của hành động vốn đang bằng 0 |
| 7 | M2 | 1 | `pressed` | Đây là thao tác mới sau trung tính trong revision 2 |
| 8 | M2 | 1 | Không | Pad tiếp tục giữ cùng hành động khi F thả, nên không có release sớm |
| 9 | M2 | 0 | `released` | Nguồn cuối cùng trở về 0 |

`boundary('play')` trong bước chuẩn bị M2 trả `[{ context: 'play', action: 'interact', phase: 'canceled', value: 1 }]`. M2 đã đọc được F đang giữ trong snapshot, nên phải hủy và chặn **trước** khi công bố nó. Nếu không nạp snapshot, M2 tưởng ban đầu F = 0 và lần lấy mẫu F = 1 kế tiếp có thể trở thành nhấn mới ngoài ý muốn. Snapshot và việc đổi routing cần thuộc cùng một ranh giới cập nhật, không cho callback xen vào phần chuẩn bị.

Router chỉ chấp nhận callback có revision bằng revision đang hoạt động và thuộc nguồn đã ghép cho người chơi. Không đổi nhãn callback cũ thành revision mới hoặc chuyển nó sang M2. `M1.close()` giúp phát hiện việc gọi nhầm sau thu hồi, nhưng lỗi `closed` không thay thế kiểm tra quyền ở router. Mẫu không tự triển khai router; đây là hợp đồng adapter cần bổ sung khi ghép vào ứng dụng.

Tạo và kiểm tra M2 trong vùng chuẩn bị riêng; chỉ hoán đổi routing sau khi profile và snapshot hợp lệ. Nếu `new ActionMapper(P_mới, 'play')` thất bại, không đóng M1 và không thay cấu hình đã công bố. Giữ hồ sơ đang chạy, báo lỗi cấu hình có đường dẫn rõ, sửa dữ liệu rồi thử lại. Cách này tránh việc chọn một phím không hợp lệ làm mất toàn bộ điều khiển hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `interact.pressed` chưa phải bằng chứng một gói đã được giao hoặc điểm đã được cộng?
2. Tại sao `look_delta` từ chuột và `look_rate` từ cần phải không nên dùng cùng một phép nhân delta time chỉ vì đều có hai thành phần?
3. Nếu một thao tác nhấn–thả hoàn tất giữa hai tick, snapshot cuối bằng 0 có đủ không? Lớp nào cần giữ thông tin còn thiếu?
4. Vì sao `canceled` khi đổi context không nên luôn được xử lý như `released` của một hành động giữ để xác nhận?
5. Một mapper cung cấp cùng `ActionFrame` từ ba thiết bị có chứng minh hỗ trợ phần cứng và lời nhắc của cả ba đã tốt chưa? Nêu điều còn phải thử.
6. Tại sao tên `pad1` hay chỉ số thiết bị giống nhau sau kết nối lại chưa đủ cho phép callback cũ điều khiển người chơi hiện tại?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nó mới xác nhận ý định đầu vào theo hợp đồng mapper. Luật còn phải kiểm tra vị trí, phiên, trạng thái vật phẩm và điều kiện giao; chỉ kết quả đã được luật xác nhận mới được làm nguồn cho điểm hoặc hiệu ứng thành công.
2. `look_delta` là lượng dịch chuyển đã tích lũy trong một cửa sổ; `look_rate` là tốc độ cần tích phân theo thời gian. Nhân thời gian lần nữa cho delta hoặc bỏ thời gian của rate sẽ làm camera thay đổi theo lịch lấy mẫu. Cần giữ đơn vị và cửa sổ tiêu thụ riêng trước khi tạo lệnh camera.
3. Không. Snapshot 0 không phân biệt “chưa nhấn” với “đã nhấn rồi thả”. Adapter/mapper phải giữ cạnh theo thứ tự hoặc cơ chế latch đã đặc tả, và chỉ bộ tiêu thụ có quyền mới drain chúng; engine có cơ chế riêng cần đối chiếu đúng hợp đồng.
4. Hủy nghĩa là context hoặc quyền đã hết, không phải người chơi chủ động kết thúc thao tác. Nếu thả được dùng để phóng hoặc xác nhận, coi hủy như thả có thể làm hành động xảy ra lúc mở menu, mất focus hoặc mất thiết bị; cần nhánh dọn thao tác không thực hiện hệ quả đó.
5. Chưa. Đó là bằng chứng cho logic với tín hiệu đã chuẩn hóa. Còn phải thử đọc thiết bị, dấu trục, deadzone, cancel, hot-plug, nhãn theo bố cục, khả năng thao tác và cảm giác trên thiết bị/engine đích; ghi rõ phạm vi đã kiểm chứng thay vì coi test giả lập là test phần cứng.
6. Chỉ số có thể được dùng lại và không diễn tả quyền sở hữu hay vòng đời lần kết nối. Router cần danh tính/phiên hoặc generation do ứng dụng quản lý, ghép đúng người chơi và bỏ callback từ lần kết nối cũ trước khi nó ghi vào mapper đang hoạt động.

</details>

## Checklist nghiệm thu ánh xạ hành động

- [ ] Tên hành động mô tả ý định, không chứa mã phím hoặc lệnh cộng thưởng.
- [ ] Mỗi hành động có kiểu, miền giá trị, đơn vị và cửa sổ tiêu thụ được ghi rõ.
- [ ] Chạy cùng một luật bằng bàn phím, tay cầm và touch giả lập cho cùng kết quả đã kỳ vọng.
- [ ] Nhiều binding của button dùng trạng thái tổng hợp; thả một nguồn không làm thả sớm nguồn khác.
- [ ] Composite đối nghịch và ca hòa giữa các nhóm có kết quả xác định, được kiểm tra bằng dấu vết.
- [ ] Thao tác nhấn–thả ngắn được giữ đủ cạnh và chỉ tiêu thụ ở tick có quyền.
- [ ] Đổi context hủy dữ liệu cũ và thực thi chính sách trung tính đã chọn, không tự xác nhận menu.
- [ ] Adapter chặn gameplay trong ngữ cảnh nhập văn bản và xử lý cancel/mất focus theo hợp đồng.
- [ ] Nguồn thuộc đúng người chơi/lần kết nối; callback cũ không được ghi vào phiên mới.
- [ ] Thay profile theo ranh giới đã kiểm tra, giữ bản đang chạy nếu dữ liệu mới không hợp lệ.
- [ ] Test phân biệt logic giả lập với thử thiết bị thật; lời nhắc được suy từ binding/nhãn hiện tại, không từ chuỗi cố định trong luật.

## Ghi nhớ khi đưa ánh xạ vào nguyên mẫu

Một lớp action mapping đáng dùng không được đánh giá chỉ bằng số thiết bị nhận được. Nó cần giữ được ý nghĩa, kiểu giá trị, thời gian, ngữ cảnh và danh tính của người gửi. Bảng binding đưa ra khả năng diễn đạt; hợp đồng tổng hợp quyết định dữ liệu nào thực sự đến gameplay; luật mới quyết định hệ quả.

Hãy bắt đầu bằng một số ít hành động cần cho vòng chơi hiện tại. Viết dấu vết có thể dự đoán cho nhấn trùng, nhiều binding, thao tác ngắn, trục đối nghịch và đổi ngữ cảnh. Chỉ khi các ranh giới đó rõ mới mở rộng sang nhiều người chơi, đổi phím có lưu, chord hay gesture. Một hệ thống nhỏ với chính sách minh bạch có ích hơn một lớp “đa nền tảng” mà mỗi thiết bị lặng lẽ thực hiện một bộ luật khác.

## Tài liệu tham khảo

- [Godot Engine — InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html): API chính thức cho hành động có tên và các sự kiện được gắn vào hành động; đối chiếu thao tác quản lý binding, không coi quy tắc tổng hợp tự xây trong ví dụ là hành vi mặc định của Godot.
- [Unity Input System 1.11 — Actions](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Actions.html): tài liệu theo phiên bản về action, binding, map và việc bật/tắt xử lý; dùng khi nối kiến trúc ý định vào dự án Unity, không ánh xạ cơ học mọi phase của engine sang hai cạnh trong mẫu.
- [Godot Engine — Input examples](https://docs.godotengine.org/en/stable/tutorials/inputs/input_examples.html): phân biệt xử lý sự kiện và hỏi trạng thái khi sử dụng input theo hành động; tham khảo cách đặt lời gọi vào đường cập nhật phù hợp.
- [MDN — KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): tra khác biệt giữa vị trí phím với ký tự, giới hạn việc dùng tên code làm nhãn và khả năng tương thích trình duyệt.

Các URL nhánh `stable` có thể thay đổi theo tài liệu nhà cung cấp. Khi thực hiện trên engine hoặc thiết bị thật, ghi lại phiên bản và những đường đã được kiểm chứng. Mapper, luật giao gói và bộ dữ kiện ở đây là ví dụ dạy học tự xây, không phải triển khai lại toàn bộ Input System của một engine.
