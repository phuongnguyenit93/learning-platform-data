# Ưu tiên đầu vào giữa giao diện, nhân vật và chế độ chơi

> **Trọng tâm bài học:** xác định ngữ cảnh nào được diễn giải từng đầu vào và giữ quyền ấy nhất quán qua thao tác nhấn, giữ, thả hoặc hủy. **Nguyên tắc cốt lõi:** chốt một chủ sở hữu cho mỗi thao tác trong đúng phạm vi người chơi, rồi hủy quyền đã mất hiệu lực và chờ điều kiện nhận mới; thứ tự vẽ hay một cờ UI không thay thế hợp đồng này.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả quyền nhận đầu vào của giao diện, nhân vật và chế độ chơi bằng ngữ cảnh có phạm vi rõ ràng.
- Phân biệt nhận sự kiện, chặn truyền tiếp, giữ quyền trong một thao tác và kiểm tra quyền thực hiện luật chơi.
- Thiết kế chuyển ngữ cảnh không làm một lần nhấn tác động lên hai nơi hoặc để lại trạng thái giữ bị kẹt.
- Viết dấu vết kiểm thử cho menu xếp chồng, đổi chế độ, mất tiêu điểm và nhiều nguồn đầu vào.
- Ánh xạ chính sách của nguyên mẫu sang hệ thống input của engine mà không giả định các API có cùng ngữ nghĩa.

## 1. Một nút có nhiều nghĩa, nhưng không nên có nhiều chủ sở hữu ngoài ý muốn

Trong màn chơi đi bộ, phím E có thể là tương tác với một bảng chỉ dẫn. Khi mở túi đồ, E lại là dùng vật phẩm đang chọn. Khi hộp xác nhận nằm trên túi đồ, E có thể là đồng ý. Đây không phải ba sự kiện vật lý khác nhau: một cạnh nhấn đã đi vào hệ thống có ba nơi sẵn sàng diễn giải nó.

Nếu mỗi nơi tự đọc trạng thái phím toàn cục, một lần nhấn có thể vừa dùng vật phẩm vừa tương tác với thế giới. Nếu các script cạnh tranh bằng thứ tự cập nhật không được ghi thành hợp đồng, bản chạy có thể thay đổi chỉ vì thêm một widget hoặc đổi thứ tự khởi tạo.

Câu hỏi thiết kế trước tiên là: **với một nguồn, một thao tác và một thời điểm, ai được quyền diễn giải đầu vào này?** Sau đó mới chọn callback, action map hay cờ `handled`.

Cần tách bốn tầng trách nhiệm:

| Tầng | Quyết định chính | Ví dụ trong nguyên mẫu |
| --- | --- | --- |
| Adapter thiết bị | Dữ kiện nào vừa xuất hiện? | `keyboard:0`, `KeyE`, cạnh nhấn, số thứ tự 41 |
| Bộ định tuyến | Ngữ cảnh nào nhận dữ kiện? | Hộp xác nhận, không phải túi đồ hoặc nhân vật |
| Bộ điều khiển ngữ cảnh | Dữ kiện mang ý định gì? | `ConfirmChoice` |
| Luật có thẩm quyền | Ý định có hợp lệ với trạng thái hiện tại? | Chỉ đồng ý khi hộp còn thuộc đúng phiên và lựa chọn còn hiệu lực |

Ưu tiên input không thay thế kiểm tra luật. Một lệnh hợp lệ lúc được tạo vẫn có thể tới hàng đợi sau khi nhân vật đã vào trạng thái kết thúc. Ngược lại, luật từ chối tương tác không có nghĩa bộ định tuyến nên tự gửi cùng đầu vào ấy sang một hệ thống khác để thử vận may.

### 1.1. Ba loại ưu tiên thường bị trộn

- **Ưu tiên hiển thị:** phần tử nào được vẽ trên cùng.
- **Ưu tiên hit-test hoặc focus:** phần tử nào là ứng viên tại vị trí con trỏ hoặc đang nhận bàn phím.
- **Ưu tiên ngữ cảnh hành động:** UI, người đi bộ, phương tiện hay chế độ xây dựng nào có quyền chuyển input thành ý định.

Chúng có liên quan nhưng không đồng nhất. Một lớp ảnh trang trí vẽ trên cùng có thể hoàn toàn không nhận input. Một ô nhập tên có thể giữ focus bàn phím dù con trỏ đang nằm trên nền màn chơi. Một menu không có ảnh nền vẫn có thể là modal và phải ngăn thao tác xuyên xuống nhân vật.

Không đặt quy tắc chung “UI luôn thắng tất cả”. Hãy viết phạm vi: UI nào, nhóm input nào, người chơi nào và lúc nào. Một menu của người chơi thứ nhất không mặc nhiên tước quyền điều khiển của người chơi thứ hai trên cùng máy.

## 2. Viết ngữ cảnh và hàng rào trước khi gán số ưu tiên

Ngữ cảnh là tập khả năng diễn giải đầu vào đang có hiệu lực. Ví dụ: `Walking`, `Vehicle`, `Inventory`, `PauseMenu`, `RebindCapture`, `NameEntry`. Ngữ cảnh không nhất thiết là một scene hay một action map riêng; đó là khái niệm thiết kế mà công cụ cần hiện thực đúng.

Mỗi ngữ cảnh nên có ít nhất:

1. Chủ sở hữu và phạm vi, chẳng hạn người chơi P1, phiên S7, bảng túi đồ B2.
2. Điều kiện bật/tắt và thời điểm áp dụng thay đổi.
3. Các hành động hoặc kênh thiết bị mà nó nhận.
4. Chính sách với input không có ánh xạ: cho đi tiếp hay chặn.
5. Cách kết thúc các thao tác đang giữ khi mất quyền.
6. Cách khôi phục focus, con trỏ và điều kiện nhận lần nhấn tiếp theo.

### 2.1. Một bảng chính sách nhỏ

Giả sử trò chơi có đi bộ, lái xe, túi đồ và menu tạm dừng. Các con số sau chỉ là quy ước của bài, không phải mức mặc định của engine.

| Ngữ cảnh | Mức | Nhận | Input còn lại | Khi mất quyền |
| --- | ---: | --- | --- | --- |
| Menu tạm dừng | 300 | Điều hướng, xác nhận, quay lại | Chặn nhóm điều khiển trò chơi | Hủy giữ/nhắc lặp của menu |
| Túi đồ | 200 | Chọn ô, dùng vật phẩm, đóng túi | Chặn nhóm điều khiển trò chơi | Hủy thao tác kéo và chọn đang dở |
| Đi bộ hoặc lái xe | 100 | Tập hành động của chế độ hiện tại | Có thể cho qua tới shortcut được phép | Phát hủy cho hành động liên tục |
| Lớp hiển thị chỉ đọc | Không tham gia | Không nhận | Cho qua | Không sở hữu thao tác |

Chỉ một trong `Walking` và `Vehicle` được kích hoạt như chế độ điều khiển nền của cùng người chơi. Có thể hiện thực bằng thay ngữ cảnh, thay controller hoặc bật action map tương ứng. Không nên để cả hai tồn tại rồi hy vọng chúng sẽ tự hiểu phím W thuộc về ai.

Với hai lớp cùng mức, phải có quy tắc ổn định: chẳng hạn lớp được mở sau đứng trước. Tuy nhiên, quy tắc hòa chỉ giúp kết quả tái lập; nó không chứng minh hai lớp ấy được cấu hình đúng. Nếu hai chế độ nền đáng lẽ loại trừ nhau cùng được bật, cần phát hiện lỗi cấu hình chứ không biến thứ tự mở thành luật chơi bí mật.

### 2.2. Nhận, bỏ qua và chặn là ba kết quả khác nhau

**Nhận:** ngữ cảnh hiểu input và chịu trách nhiệm xử lý nó. Ví dụ E được đổi thành `UseSelectedItem`.

**Bỏ qua:** ngữ cảnh không quan tâm và cho lớp tiếp theo xem xét. Ví dụ một lớp tooltip không xử lý phím W.

**Chặn:** không có hành động ở lớp này, nhưng cũng không cho lớp thấp hơn nhận. Ví dụ đang nhập tên mà W không phải phím điều hướng riêng của widget; W vẫn không được làm nhân vật bước đi.

Vì vậy, không thể biểu diễn mọi quyết định bằng `handled = hasBinding(key)`. Modal cần một hàng rào cho cả trường hợp chưa có binding. Quy tắc này đặc biệt quan trọng sau khi người dùng đổi phím: input không còn khớp nút menu nào không được tự rơi xuống hành động trong thế giới.

```mermaid
flowchart TD
    A["Sự kiện thiết bị và nguồn"] --> B["Kiểm tra phiên và trạng thái nhận input"]
    B --> C["Cạnh thả hoặc hủy của thao tác cũ?"]
    C -->|"Có"| D["Kết thúc đúng chủ sở hữu đã ghi"]
    C -->|"Không"| E{"Còn ngữ cảnh có hiệu lực?"}
    E -->|"Có"| N["Chọn ngữ cảnh cao nhất chưa xét"]
    E -->|"Không"| L["Không phát hành động"]
    N --> F["Có ánh xạ phù hợp?"]
    F -->|"Có"| G["Ghi chủ sở hữu rồi phát ý định"]
    F -->|"Không"| H["Ngữ cảnh có hàng rào?"]
    H -->|"Có"| I["Chặn, không phát lệnh nền"]
    H -->|"Không"| J["Xét ngữ cảnh tiếp theo"]
    J --> E
    G --> K["Luật kiểm tra ý định với trạng thái hiện tại"]
```

## 3. Quyền sở hữu kéo dài qua cả một thao tác

Chỉ xét ưu tiên tại cạnh nhấn là chưa đủ. Một thao tác thường có vòng đời: bắt đầu, thay đổi khi giữ, kết thúc bình thường hoặc bị hủy. Nếu gửi cạnh nhấn tới nhân vật nhưng gửi cạnh thả tới menu vừa mở, nhân vật có thể giữ trạng thái di chuyển vô hạn.

### 3.1. Ghép cạnh thả với cạnh nhấn đã được nhận

Với mỗi kênh vật lý đang hoạt động, lưu chủ sở hữu của thao tác:

```text
(session, source, control) -> (contextHandle, logicalAction, interactionMode)
```

`source` phân biệt bàn phím, từng tay cầm hoặc từng pointer; `control` phân biệt phím/nút. `contextHandle` phải phân biệt hai lần mở của cùng một tên menu. Lưu chuỗi `inventory` đơn lẻ không đủ nếu bảng cũ đã đóng rồi một bảng mới dùng lại tên đó.

Một cạnh thả kết thúc thao tác đã bắt đầu, không phải một cơ hội mới để tìm chủ sở hữu hiện tại. Nếu thao tác đã bị hủy lúc đổi ngữ cảnh, cạnh thả sau đó chỉ làm trung tính hóa kênh vật lý; không được trở thành một hành động của lớp mới.

### 3.2. Khi modal xuất hiện, hủy trước khi cho vòng mô phỏng tiếp theo chạy

Giả sử W đang làm nhân vật đi. Túi đồ mở giữa hai tick. Chính sách an toàn của bài là:

1. Chốt túi đồ vào tập ngữ cảnh tại một ranh giới đã quy định.
2. Phát `canceled` cho mọi thao tác của lớp thấp hơn đã mất quyền.
3. Bộ điều khiển nhân vật xóa nguồn đang giữ tương ứng.
4. Không chuyển W còn đang giữ thành lệnh điều hướng túi đồ.
5. Chỉ một lần thả rồi nhấn mới tạo hành động mới.

Đây là chính sách **chờ về trung tính**. Nó tránh việc vừa đóng menu là nhân vật lập tức chạy vì tay còn đặt trên W. Một số game chọn nối tiếp trục giữ khi đóng bản đồ hoặc tiếp tục di chuyển; đó cũng có thể là thiết kế hợp lệ, nhưng phải mô tả riêng cho từng loại hành động. Không tự áp “nối tiếp giữ” cho xác nhận, dùng vật phẩm hoặc thực hiện một hành động tiêu hao.

Một giá trị trục tay cầm có thể được lấy lại mỗi khung; nếu chỉ dựa vào việc tắt callback, trục ấy sẽ lập tức tái xuất hiện khi map nền được bật. Adapter cần cổng chờ trung tính theo dead zone/hysteresis đã chọn, không chỉ một cờ bỏ qua `keydown` lặp.

### 3.3. Không để cùng input đi qua hai lần sau khi đổi UI

Chuỗi sai thường gặp:

1. Escape đóng hộp xác nhận.
2. Hộp biến mất khỏi danh sách nhận input.
3. Cùng sự kiện Escape tiếp tục tới túi đồ và đóng túi.
4. Sự kiện lại tới chế độ chơi và mở menu tạm dừng.

Cách đúng là chốt một kết quả cho sự kiện đang xét, sau đó thực hiện thay đổi ngữ cảnh. Không khởi động lại định tuyến sự kiện ấy chỉ vì danh sách lớp đã đổi. Lần Escape tiếp theo là một cạnh nhấn mới sau khi đã thả.

Với hàng đợi có nhiều sự kiện trong một khung, hãy ghi thứ tự. Ví dụ: nhấn I mở túi, sau đó nhấn E trong cùng khung phải tới túi nếu chính sách là áp đổi ngữ cảnh sau từng sự kiện. Nếu dự án chỉ chốt ngữ cảnh ở đầu tick thì cả lô dùng một snapshot ngữ cảnh. Cả hai cách đều cần công bố; không trộn chúng tùy callback.

### 3.4. Hủy không phải kết thúc thành công

Một thao tác nhấn–giữ để xác nhận không được hoàn tất vì menu bị đóng hoặc cửa sổ mất tiêu điểm. `canceled` chỉ giải phóng trạng thái tạm và phản hồi giữ. Điều kiện cấp thưởng, dùng vật phẩm hoặc gửi lựa chọn cần dựa trên ngữ nghĩa hành động đã xác nhận, không dựa vào việc bất kỳ sự kiện kết thúc nào xuất hiện.

## 4. Ví dụ hoàn chỉnh: bảng điều phối “Túi thư trên xe”

### 4.1. Bối cảnh và đầu ra cần có

Nguyên mẫu dòng lệnh kiểm tra cùng phím trên ba ngữ cảnh, không tạo một game có đồ họa:

- Chế độ đi bộ nhận W để giữ di chuyển, E để tương tác, Q để hành động nhanh và Escape để yêu cầu mở pause.
- Túi đồ nhận E để dùng vật phẩm và Escape để đóng; W không có binding nhưng vẫn bị chặn.
- Chế độ lái xe nhận W để giữ lái. Chuyển từ đi bộ sang lái xe phải hủy thao tác cũ, không kế thừa lần giữ W.
- Bàn phím và tay cầm là hai nguồn độc lập. Ngắt một nguồn không được xóa hành động còn được giữ bởi nguồn khác.
- Mất tiêu điểm hủy hành động đang có, nhưng không biến các nút vẫn giữ thành lần nhấn mới khi trở lại.
- Một router đã đóng không nhận sự kiện cũ và không được mở thêm ngữ cảnh.

Các phím trong ví dụ đã được adapter chuẩn hóa thành tên `KeyW`, `KeyE` và `Escape`. Đây là tên minh họa của kênh, không phải mã phần cứng dùng chung cho mọi engine. Mẫu tập trung vào nút hai trạng thái; chưa triển khai hit-test con trỏ, nhập văn bản, trục analog hoặc thiết bị vật lý.

### 4.2. Mã chạy độc lập

Lưu toàn bộ khối sau thành `input-priority.mjs`, chạy bằng một bản Node.js hỗ trợ ES module và private fields:

```javascript
import assert from "node:assert/strict";

class InputRouter {
  #session;
  #layers = [];
  #held = new Map();
  #captures = new Map();
  #serial = 0;
  #suspended = false;
  #closed = false;

  constructor(session) {
    if (typeof session !== "string" || session.length === 0) {
      throw new TypeError("session must be a non-empty string");
    }
    this.#session = session;
  }

  #key(source, control) {
    return JSON.stringify([source, control]);
  }

  #pick(control) {
    for (const layer of this.#layers) {
      const binding = layer.bindings[control];
      if (binding) return { layer, binding };
      if (layer.barrier) return null;
    }
    return null;
  }

  #output(cap, phase, reason) {
    return Object.freeze({
      session: this.#session,
      owner: cap.handle.id,
      ownerSerial: cap.handle.serial,
      source: cap.source,
      control: cap.control,
      action: cap.binding.action,
      mode: cap.binding.mode,
      phase,
      reason
    });
  }

  #cancelWhere(predicate, reason) {
    const events = [];
    for (const [key, cap] of this.#captures) {
      if (!predicate(cap)) continue;
      this.#captures.delete(key);
      events.push(this.#output(cap, "canceled", reason));
    }
    return events;
  }

  #reconcile(reason) {
    return this.#cancelWhere(cap => {
      const current = this.#pick(cap.control);
      return !current || current.layer.handle !== cap.handle;
    }, reason);
  }

  push({ id, priority, barrier = false, bindings }) {
    if (this.#closed) throw new Error("router is closed");
    if (typeof id !== "string" || id.length === 0 ||
        !Number.isSafeInteger(priority) || typeof barrier !== "boolean" ||
        !bindings || typeof bindings !== "object" || Array.isArray(bindings)) {
      throw new TypeError("invalid context");
    }
    if (this.#layers.some(layer => layer.handle.id === id)) {
      throw new Error("context id is already active");
    }
    const checked = Object.create(null);
    for (const [control, b] of Object.entries(bindings)) {
      if (control.length === 0 || !b || typeof b.action !== "string" ||
          b.action.length === 0 || !["press", "hold"].includes(b.mode)) {
        throw new TypeError("invalid binding");
      }
      checked[control] = Object.freeze({ action: b.action, mode: b.mode });
    }
    const handle = Object.freeze({ id, serial: ++this.#serial });
    const layer = Object.freeze({
      handle, priority, barrier, bindings: Object.freeze(checked)
    });
    this.#layers.push(layer);
    this.#layers.sort((a, b) => b.priority - a.priority ||
      b.handle.serial - a.handle.serial);
    return { handle, events: this.#reconcile("context-pushed") };
  }

  remove(handle) {
    const index = this.#layers.findIndex(layer => layer.handle === handle);
    if (index < 0) return [];
    this.#layers.splice(index, 1);
    return this.#reconcile("context-removed");
  }

  route({ session, source, control, kind }) {
    if (this.#closed || session !== this.#session) return [];
    if (typeof source !== "string" || source.length === 0 ||
        typeof control !== "string" || control.length === 0 ||
        !["down", "up"].includes(kind)) {
      throw new TypeError("invalid device event");
    }
    const key = this.#key(source, control);
    if (kind === "up") {
      this.#held.delete(key);
      const cap = this.#captures.get(key);
      this.#captures.delete(key);
      return cap ? [this.#output(cap, "ended", "physical-up")] : [];
    }
    if (this.#held.has(key)) return []; // Không nhận lặp khi đang giữ.
    this.#held.set(key, { source, control });
    if (this.#suspended) return [];
    const selected = this.#pick(control);
    if (!selected) return [];
    const cap = {
      source, control,
      handle: selected.layer.handle,
      binding: selected.binding
    };
    this.#captures.set(key, cap);
    return [this.#output(cap, "started", "physical-down")];
  }

  suspend() {
    if (this.#closed) return [];
    this.#suspended = true;
    // Giữ dữ kiện vật lý: chưa thấy up thì chưa nhận một down mới.
    return this.#cancelWhere(() => true, "suspended");
  }

  resume() {
    if (!this.#closed) this.#suspended = false;
  }

  releaseSource(source) {
    const result = this.#cancelWhere(cap => cap.source === source,
      "source-released");
    for (const [key, physical] of this.#held) {
      if (physical.source === source) this.#held.delete(key);
    }
    return result;
  }

  close() {
    if (this.#closed) return [];
    const result = this.#cancelWhere(() => true, "router-closed");
    this.#held.clear();
    this.#layers.length = 0;
    this.#closed = true;
    return result;
  }
}

const router = new InputRouter("S1");
const holds = new Map();
const trace = [];
const totals = { interact: 0, use: 0, quick: 0, pause: 0,
  walkSteps: 0, driveSteps: 0 };

function apply(events) {
  for (const e of events) {
    trace.push(`${e.owner}:${e.action}:${e.phase}`);
    const key = JSON.stringify([e.ownerSerial, e.source, e.control]);
    if (e.mode === "hold") {
      if (e.phase === "started") holds.set(key, e.action);
      else holds.delete(key);
    } else if (e.phase === "started" && Object.hasOwn(totals, e.action)) {
      totals[e.action]++;
    }
  }
  return events;
}
function event(control, kind, source = "keyboard:0") {
  return apply(router.route({ session: "S1", source, control, kind }));
}
function step() {
  // Chỉ là một bước minh họa quyền giữ; không phải công thức tốc độ.
  const active = new Set(holds.values());
  if (active.has("walk")) totals.walkSteps++;
  if (active.has("drive")) totals.driveSteps++;
}
const press = action => ({ action, mode: "press" });
const hold = action => ({ action, mode: "hold" });
const walking = router.push({
  id: "walking", priority: 100,
  bindings: { KeyW: hold("walk"), KeyE: press("interact"),
    KeyQ: press("quick"), Escape: press("pause") }
});
apply(walking.events);
event("KeyW", "down");
step();
assert.equal(totals.walkSteps, 1);

const bag = router.push({
  id: "bag", priority: 200, barrier: true,
  bindings: { KeyE: press("use"), Escape: press("closeBag") }
});
apply(bag.events);
assert.equal(holds.size, 0); // W của nhân vật đã bị hủy.
assert.deepEqual(event("KeyW", "down"), []); // W vẫn đang giữ.
event("KeyW", "up");
assert.deepEqual(event("KeyW", "down"), []); // Barrier chặn dù không map.
event("KeyW", "up");
event("KeyQ", "down");
event("KeyQ", "up");
assert.equal(totals.quick, 0);
event("KeyE", "down");
event("KeyE", "up");
assert.equal(totals.use, 1);
assert.equal(totals.interact, 0);

const back = event("Escape", "down");
assert.equal(back[0].action, "closeBag");
// Controller xử lý yêu cầu đóng sau khi định tuyến xong sự kiện này.
apply(router.remove(bag.handle));
assert.equal(totals.pause, 0);
assert.deepEqual(event("Escape", "down"), []);
event("Escape", "up");
event("Escape", "down");
event("Escape", "up");
assert.equal(totals.pause, 1); // Lần nhấn mới thuộc chế độ nền.

// Đổi chế độ không chuyển quyền của lần giữ W đang có.
event("KeyW", "down");
apply(router.remove(walking.handle));
const vehicle = router.push({
  id: "vehicle", priority: 100,
  bindings: { KeyW: hold("drive") }
});
apply(vehicle.events);
assert.equal(holds.size, 0);
assert.deepEqual(event("KeyW", "down"), []);
event("KeyW", "up");
event("KeyW", "down");
step();
assert.equal(totals.driveSteps, 1);

// Hai nguồn giữ cùng hành động: mất một nguồn không xóa nguồn kia.
event("KeyW", "down", "pad:1@connection-3");
assert.equal(holds.size, 2);
apply(router.releaseSource("keyboard:0"));
assert.equal(holds.size, 1);
assert.equal([...holds.values()][0], "drive");

// Mất tiêu điểm: hủy hành động, không tự kích lại khi trở về.
apply(router.suspend());
assert.equal(holds.size, 0);
router.resume();
assert.deepEqual(event("KeyW", "down", "pad:1@connection-3"), []);
event("KeyW", "up", "pad:1@connection-3");
event("KeyW", "down", "pad:1@connection-3");
assert.equal(holds.size, 1);
apply(router.close());
assert.equal(holds.size, 0);
assert.deepEqual(router.close(), []);
assert.deepEqual(event("KeyW", "up", "pad:1@connection-3"), []);
assert.throws(() => router.push({ id: "late", priority: 1, bindings: {} }));

console.log("PASS", JSON.stringify(totals));
console.log("Last transitions:", trace.slice(-6).join(" | "));
```

Kết quả dòng đầu:

```text
PASS {"interact":0,"use":1,"quick":0,"pause":1,"walkSteps":1,"driveSteps":1}
```

Trong bản game thật, `pause` ở ví dụ phải trở thành một yêu cầu mở menu và điều khiển đồng hồ theo chính sách của phiên. Bộ đếm `pause` không tự dừng vật lý. Tương tự, một `UseItem` từ UI vẫn phải đi qua luật về số lượng, mục tiêu, cooldown và phiên hiện tại; router không tự cấp kết quả.

### 4.3. Vì sao chọn cách tổ chức này?

**Thứ nhất, dữ kiện vật lý và quyền hành động là hai kho riêng.** `#held` ghi đã thấy cạnh nhấn mà chưa thấy cạnh thả. `#captures` ghi thao tác nào thật sự có chủ sở hữu. Khi một modal chặn phím không có binding, phím đó vẫn được ghi trong `#held`, nhờ vậy đóng modal lúc còn giữ không biến nó thành một cạnh nhấn mới.

**Thứ hai, handle giữ danh tính của một lần mở.** Hai lớp có thể lần lượt cùng dùng tên `bag`, nhưng handle cũ không thể gỡ lớp mới. `ownerSerial` cũng giúp bộ giữ hành động không trộn thao tác của hai lần mở. Router thuộc một session riêng; controller không tái dùng session ID khi dữ kiện phiên cũ còn có thể tới.

**Thứ ba, định tuyến không chạy callback của ngữ cảnh.** Nó trả dữ kiện cho controller, nên một lớp biến mất sau khi nhận Escape không làm vòng xét lớp chạy lại trong cùng lời gọi. Controller áp các thay đổi theo thứ tự đã chọn trước khi xử lý sự kiện kế tiếp.

**Thứ tư, hủy là dữ kiện bắt buộc phải được tiêu thụ.** `push`, `remove`, `suspend`, `releaseSource` và `close` có thể trả sự kiện `canceled`. Bỏ qua mảng trả về là một lỗi tích hợp, dù thuật toán chọn lớp đúng. Bộ điều khiển trong ví dụ xóa đúng nguồn giữ chứ không đặt mọi hành động về 0 vô điều kiện.

**Thứ năm, xung đột được giải trước lệnh, không sau hiệu ứng.** E thuộc túi đồ nên không phát `interact` tới thế giới. Cách “cho cả hai chạy rồi hoàn tác hành động nền” có thể không khôi phục được âm thanh, mạng, tài nguyên đã tiêu hoặc callback đã lên lịch.

### 4.4. Các nhánh biên và giới hạn có chủ đích

- **Nhấn lặp do hệ điều hành:** down thứ hai của cùng nguồn/kênh không phát hành động. UI cần key-repeat thì xây lịch lặp từ quyền giữ hợp lệ; không mở lại đường truyền xuống gameplay.
- **Mở modal khi giữ di chuyển:** thao tác nền bị hủy, nhưng phím vẫn phải được thả trước lần bắt đầu mới. Đây là chính sách nguyên mẫu, không phải một yêu cầu bắt buộc cho mọi game.
- **Mất cạnh thả ở nền:** mẫu giữ trạng thái vật lý bảo thủ. Nếu không thấy up, lần down kế tiếp bị bỏ cho tới khi nhận up. Adapter có khả năng đọc trạng thái trung tính có thể dùng xác nhận ấy để giải phóng nguồn; không gọi `releaseSource` vô điều kiện khi vừa lấy lại focus.
- **Tay cầm ngắt rồi nối lại:** adapter đổi mã thế hệ kết nối, ngừng gửi từ kết nối cũ và thiết lập baseline trung tính cho kết nối mới. Mẫu không tự xác thực thiết bị; ID nguồn do adapter đáng tin cậy cấp.
- **UI có nhiều focus hoặc nhiều người chơi:** cần một router/scope theo người chơi và vùng UI, hoặc thêm trường phạm vi vào sự kiện. Không gộp tất cả tay cầm vào một chuỗi `gamepad`.
- **Hành động chỉ phát khi thả:** mã dùng `started` cho `press`; không mô phỏng charge/release trigger. Khi mở rộng, một `canceled` không được gọi cùng hàm với `performed` lúc thả hợp lệ.
- **Lệnh đã nằm trong hàng đợi mô phỏng:** hủy input không thu hồi phép thay đổi luật đã được commit. Hàng đợi lệnh cần session/ngữ cảnh/tick hoặc một chính sách làm mất hiệu lực phù hợp trước khi xử lý.

## 5. Ghép với giao diện, con trỏ và chế độ thực tế

### 5.1. UI bàn phím, tay cầm và nhập văn bản

Focus quyết định widget nào diễn giải điều hướng và xác nhận, nhưng không nên là nguồn sự thật duy nhất của việc gameplay còn được nhận input hay không. Một menu modal có thể vừa mở, chưa kịp đặt focus vào nút đầu tiên; khoảng trống một khung ấy vẫn cần hàng rào.

Nhập văn bản không phải là “lấy mọi `keydown` rồi ghép ký tự”. Bàn phím ảo, bộ gõ và composition có vòng đời riêng. Khi textbox đang nhập tên, chặn nhóm phím gameplay và dùng cơ chế văn bản của nền tảng cho nội dung. Quy tắc Escape có thể là hủy composition trước, sau đó mới đóng textbox hoặc menu; không giả định một lần Escape luôn phải đóng cả bảng.

Một shortcut toàn cục có thể được cho phép qua modal, nhưng phải được liệt kê. Ví dụ nút mở lớp trợ năng có thể còn hoạt động trong pause. Không đặt bộ nhận toàn cục cao hơn tất cả chỉ để sửa một trường hợp: nó có thể cướp input khỏi hộp xác nhận quan trọng hoặc màn đổi phím.

### 5.2. Con trỏ cần chọn mục tiêu, không chỉ chọn action map

Đối với chuột hoặc cảm ứng, cần thêm câu hỏi: thao tác bắt đầu trên phần tử nào? Một UI nhỏ ở góc màn hình có thể chặn click trong vùng của nó nhưng vẫn cho điều khiển camera ngoài vùng. Ngược lại, một màn hình modal chặn toàn viewport dù phần giữa bảng trong suốt.

Quy trình điển hình:

1. Hit-test theo vùng người chơi/viewport và lớp UI đang có hiệu lực.
2. Khi down được nhận, ghi pointer ID, nút, chủ sở hữu và chính sách kéo.
3. Trong thao tác kéo, tiếp tục giao move/up/cancel cho chủ sở hữu phù hợp, kể cả khi con trỏ rời hình của nó.
4. Khi đóng UI, phát hủy cho thao tác kéo; không biến up trên nền thành một click mới vào thế giới.
5. Xác nhận click theo quy tắc của widget, chẳng hạn bắt đầu/kết thúc trên cùng nút; không chỉ dùng vị trí lúc up.

Pointer capture của nền tảng hỗ trợ chuyển các sự kiện pointer tiếp theo tới một đích, nhưng không thay thế chính sách UI/gameplay. Mất capture hoặc nhận `pointercancel` cần kết thúc thao tác đang dở. Với đa chạm, quyết định theo từng pointer thay vì một biến `mouseIsOverUI` dùng chung. Không đồng thời nhận cả luồng pointer và luồng chuột tương thích để thực hiện cùng một hành động hai lần.

### 5.3. Chuyển chế độ không chỉ đổi tên W

Khi người chơi lên xe, có thể phải đổi đồng thời:

- Ngữ cảnh hành động và target của các lệnh.
- Chính sách con trỏ/camera.
- Gợi ý nút trên HUD.
- Trạng thái giữ hoặc cổng trung tính.
- Quyền của UI đang mở trong chế độ ấy.

Thay đổi nên có một điểm commit. Nếu rời bộ điều khiển đi bộ thành công nhưng khởi tạo xe thất bại, không để trò chơi nằm ở trạng thái vừa không có controller vừa vẫn hiển thị gợi ý lái. Có thể chuẩn bị controller mới trước, chốt target, hủy input cũ và đặt ngữ cảnh mới tại ranh giới mô phỏng; lỗi cần khôi phục về một cấu hình điều khiển được.

Một menu có thể ngăn input nhân vật mà không tạm dừng thế giới. Điều này phù hợp với túi đồ thời gian thực hoặc chơi mạng. `UI mở`, `gameplay input bị chặn` và `simulation bị pause` là ba trạng thái riêng. Đừng dùng `timeScale == 0` làm điều kiện duy nhất của router, hoặc dùng `isMenuVisible` làm điều kiện duy nhất của luật.

## 6. Đưa chính sách vào engine mà không suy từ tên API

Các ghi chú sau dựa trên tài liệu chính thức được liệt kê cuối bài. Chúng chỉ nêu vị trí tích hợp, không thay thế việc kiểm tra đúng phiên bản engine, package UI và cấu hình player của dự án.

### Godot

Trong Godot 4.5, `_input` diễn ra trước bước GUI; `_unhandled_input` cho phép UI nhận và đánh dấu đã xử lý trước khi gameplay xem sự kiện còn lại. `Control.accept_event()` và `Viewport.set_input_as_handled()` liên quan tới truyền sự kiện trong viewport. Không suy ra rằng gọi chúng sẽ xóa trạng thái nút trong API polling toàn cục. Vì thế, chuyển động đọc bằng polling vẫn cần cổng gameplay/ngữ cảnh riêng và đường hủy giữ khi UI mở.

### Unity Input System

Tài liệu Input System 1.19.0 phân biệt đường UI và gameplay; không có bảo đảm chung rằng UI nhận một click sẽ tự ngăn code gameplay cùng thấy input. Tùy thiết kế, dùng chế độ UI/gameplay rõ ràng, action map được bật đúng scope, hoặc một bộ phân xử chung. Kiểm tra cả cạnh `canceled` khi đổi map. Không coi việc con trỏ nằm trên UI, focus UI hay action map bị disable là ba phép thử đồng nghĩa.

### Unreal Engine

Enhanced Input của Unreal 5.5 hỗ trợ thêm/bỏ Mapping Context theo local player và dùng ưu tiên để giải quyết va chạm giữa các ánh xạ. Cần kiểm tra thêm consume, trigger và đường xử lý UI của chính dự án. Một mức priority trong context gameplay không tự định nghĩa focus của widget hoặc toàn bộ vòng đời modal. Tách quyết định ngữ cảnh, input mode/cursor và trạng thái điều khiển của Pawn để kiểm tra chúng phối hợp đúng.

Mẫu JavaScript ở trên là mô hình riêng. Các pha `started`, `ended`, `canceled` trong mẫu không phải lời hứa rằng mọi engine phát callback cùng tên vào cùng thời điểm.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Mỗi script tự polling cùng phím rồi tự đoán UI có mở hay không | Một press vừa xác nhận UI vừa tác động thế giới | Một chính sách quyền chung; chỉ phát lệnh tới chủ được chọn |
| Modal chỉ consume các phím có binding | Phím chưa map rơi xuống nhân vật | Có kết quả chặn cho cả nhóm input, không chỉ `handled` khi có action |
| Up được định tuyến lại theo lớp hiện tại | Controller cũ giữ di chuyển hoặc charge vô hạn | Ghép up/cancel với chủ của down; hủy chủ cũ lúc mất quyền |
| Đóng UI rồi xét lại cùng sự kiện | Escape đóng nhiều lớp hoặc mở pause ngay lập tức | Chốt một lần định tuyến; áp thay đổi trước sự kiện mới, không phát lại sự kiện cũ |
| Bật map nền là cho dùng ngay mọi nút đang giữ | Nhân vật hành động ngoài ý muốn khi thoát menu | Cổng trung tính theo kênh; nối tiếp chỉ khi chính sách đã cho phép |
| Dùng một biến giữ cho nhiều thiết bị | Rút tay cầm làm mất W bàn phím, hoặc ngược lại | Theo dõi nguồn đóng góp, rồi tổng hợp theo hành động |
| Hủy UI gọi cùng nhánh với thả để hoàn tất | Thao tác giữ bị coi là xác nhận thành công | Tách `canceled` khỏi kết thúc có điều kiện thực hiện |
| UI chặn input được coi là đã pause thế giới | Đồng hồ tiếp tục hoặc lệnh cũ vẫn chạy trái kỳ vọng | Kiểm tra riêng quyền input, hàng đợi lệnh và đồng hồ mô phỏng |

Một dấu vết đủ hữu ích thường gồm: session, sequence của sự kiện, nguồn/kênh, ngữ cảnh đang xét, kết quả nhận/bỏ/chặn, handle chủ sở hữu, hành động phát ra và lý do hủy. Khi báo lỗi, lưu cả chuyển ngữ cảnh xen giữa down và up. Chỉ chụp trạng thái cuối “menu mở” thường không tái lập được lỗi.

## Bài thực hành

### Bài 1. Dự đoán quyền nhận trước khi chạy

Dùng đúng nguyên mẫu ở mục 4, nhưng tạo một router mới và ngữ cảnh đi bộ như mã mẫu. Bắt đầu không có phím giữ. Thực hiện lần lượt:

1. W down.
2. Mở túi đồ modal có E dùng vật phẩm, Escape đóng; không map W.
3. W down lặp.
4. W up.
5. W down mới.
6. Đóng túi bằng một nút UI riêng, trong khi W vẫn giữ.
7. W down lặp.
8. W up.
9. W down mới.

Lập bảng cho từng bước: sự kiện logic được phát, số nguồn giữ hành động đi bộ, và liệu một tick sau bước đó có được bước đi hay không. Giải thích tại sao bước 5 và bước 7 không tương đương với bước 9.

### Bài 2. Escape qua hai lớp UI

Có hộp xác nhận mức 300 nằm trên túi đồ mức 200 và chế độ đi bộ mức 100. Cả hộp và túi đều map Escape thành đóng chính nó; chế độ đi bộ map Escape thành yêu cầu pause. Mọi lớp UI đều modal. Mỗi sự kiện được định tuyến một lần, rồi controller mới áp thay đổi.

Cho chuỗi: Escape down, down lặp, up, down, up, down. Đầu ra phải cho biết sau từng cạnh lớp nào còn mở và lúc nào `pause` được phát. Nêu hai lỗi có thể xảy ra nếu chỉ xóa UI khỏi danh sách mà không lưu trạng thái vật lý của Escape.

### Bài 3. Hai nguồn giữ và một màn đổi chế độ

P1 đang đi bộ. Bàn phím K và tay cầm G cùng giữ hành động tiến; hệ thống lưu hai nguồn đóng góp độc lập. K được thả, rồi người chơi lên xe. Sau đó G vẫn giữ, G về trung tính, rồi G nghiêng tiến lần nữa. Chính sách là đổi chế độ phải hủy mọi giữ cũ và chờ trung tính, không tự chuyển nó sang lái.

Lập bảng số nguồn tiến đi bộ/lái xe sau mỗi mốc. Sau đó thiết kế ba ca thử thêm: ngắt G trong lúc menu mở; một nguồn của P2 vẫn hoạt động; callback của controller đi bộ cũ đến sau khi xe đã được chốt. Với mỗi ca, ghi điều kiện đạt chứ không chỉ nêu tên sự kiện.

### Bài 4. Hai bảng cùng mức và handle của lần mở cũ

Tạo một router mới cho phiên S9 và nguồn duy nhất K. Nó dùng chính sách sau: ưu tiên lớn hơn đứng trước; bằng mức thì lớp mở sau đứng trước; lớp không có binding cho qua nếu không modal, còn modal chặn; down lặp không phát lại; mọi mảng hủy phải được controller tiêu thụ. Cấu hình ban đầu, theo thứ tự mở:

| Lớp | Mức | Modal? | Binding |
| --- | ---: | --- | --- |
| walking | 100 | Không | W giữ `walk`; E nhấn `interact` |
| panelA | 200 | Có | E nhấn `inspectA` |
| tooltip | 400 | Không | Q nhấn `hint` |

Lưu handle A1 khi mở panelA. Bắt đầu mọi phím ở trạng thái thả, bộ giữ đi bộ rỗng, các bộ đếm `inspectA`, `inspectB`, `hint`, `interact` đều bằng 0. Chỉ pha `started` của binding nhấn tăng bộ đếm; pha `ended` hoặc `canceled` không tăng. Thực hiện đúng thứ tự các giao dịch dưới đây; các thao tác trong cùng một dòng cũng theo thứ tự trái sang phải:

| Dòng | Thao tác |
| --- | --- |
| 1 | E down |
| 2 | Mở panelB mức 200, modal, E nhấn `inspectB`; lưu handle B1 |
| 3 | E down lặp |
| 4 | E up, rồi E down |
| 5 | E up, Q down, Q up |
| 6 | W down |
| 7 | Gỡ B1 |
| 8 | E down, E up |
| 9 | Gỡ A1; mở lại cùng cấu hình panelA và lưu handle A2 |
| 10 | Một callback UI cũ gọi gỡ A1 |
| 11 | E down, E up |
| 12 | Gỡ A2, rồi W down lặp |
| 13 | W up, rồi W down |
| 14 | Q down, Q up |
| 15 | Nguồn K ngắt kết nối; adapter ngừng sự kiện cũ và giải phóng K |

Đầu ra cần nộp: bảng sự kiện logic sau từng dòng, số nguồn giữ `walk`, bốn bộ đếm cuối; giải thích vì sao Q được tooltip nhận dù bảng modal đang mở, còn W không xuống tới walking, và vì sao gỡ A1 ở dòng 10 không được gỡ A2. Nêu ba ca hồi quy khi thay đổi quy tắc hòa mức, khi quên tiêu thụ hủy, hoặc khi tái sử dụng mã kết nối sau khi ngắt. Đây là bài kiểm tra định tuyến; không coi tăng bộ đếm UI là bằng chứng luật game đã chấp nhận một tương tác.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng dưới chỉ đếm giữ đi bộ. “Được bước” nghĩa là có nguồn giữ hợp lệ; không khẳng định luật di chuyển chắc chắn chấp nhận mọi vị trí.

| Bước | Logic phát ra | Nguồn giữ đi bộ | Tick được xin bước? |
| --- | --- | ---: | --- |
| 1 | `walk started` | 1 | Có |
| 2 | `walk canceled` | 0 | Không |
| 3 | Không | 0 | Không |
| 4 | Không; chỉ xóa held vật lý | 0 | Không |
| 5 | Không; modal chặn và vẫn ghi W held | 0 | Không |
| 6 | Không có capture W để kết thúc | 0 | Không |
| 7 | Không; W của bước 5 chưa được thả | 0 | Không |
| 8 | Không; trung tính hóa W | 0 | Không |
| 9 | `walk started` | 1 | Có |

Bước 5 xảy ra dưới hàng rào nên không tạo quyền đi bộ, còn bước 7 vẫn thuộc cùng lần giữ vật lý ấy. Chỉ bước 9 là cạnh nhấn mới khi lớp đi bộ có quyền.

**Bài 2.** Bảng dưới ghi trạng thái sau khi controller đã áp việc đóng do từng cạnh yêu cầu. Up chỉ trung tính hóa Escape nếu capture cũ đã bị hủy.

| Cạnh | Lớp UI còn mở | Kết quả mới |
| --- | --- | --- |
| Down 1 | Túi đồ | Yêu cầu đóng hộp xác nhận; không tới túi |
| Down lặp | Túi đồ | Không phát mới |
| Up | Túi đồ | Không phát mới |
| Down 2 | Không | Yêu cầu đóng túi; chưa pause |
| Up | Không | Không phát mới |
| Down 3 | Không | Phát đúng một yêu cầu pause tới controller nền |

Down đầu đóng hộp xác nhận và bị kết thúc/hủy theo vòng đời lớp đó; không chạy tới túi. Down lặp không tạo sự kiện mới. Up giải phóng Escape. Down thứ hai đóng túi, không yêu cầu pause. Sau up tiếp theo, down thứ ba mới phát pause. Khi đóng lớp mà quên trạng thái vật lý, một bản polling có thể xem Escape còn giữ là press của lớp nền; một bộ duyệt động có thể gửi lại chính sự kiện down đang xử lý tới lớp vừa lộ ra. Cả hai lỗi đều bị bắt bằng khẳng định “một lần nhấn vật lý chỉ đóng tối đa một lớp trong chính sách này”.

**Bài 3.** Mỗi dòng dưới là trạng thái sau khi đã tiêu thụ hủy/kết thúc do chuyển chế độ; không phải số thiết bị còn cắm vào máy.

| Mốc | Nguồn tiến đi bộ | Nguồn tiến lái xe |
| --- | ---: | ---: |
| K và G cùng giữ khi đi bộ | 2 | 0 |
| K được thả | 1 | 0 |
| Chốt chuyển sang xe, hủy quyền G cũ | 0 | 0 |
| G vẫn nghiêng, chưa qua trung tính | 0 | 0 |
| G về trung tính | 0 | 0 |
| G nghiêng tiến mới | 0 | 1 |

Ban đầu đi bộ có 2 nguồn, lái có 0. Thả K còn 1/0. Chốt lên xe phát hủy G ở controller đi bộ, nên thành 0/0. G vẫn nghiêng không tạo lái; về trung tính vẫn là 0/0. Nghiêng mới tạo 0/1. Ngắt G phải dọn đúng nguồn/connection của G và không phát hành động nhận thưởng hoặc xác nhận UI. Thử với P2 cần chứng minh router/scope của P2 không bị xóa khi P1 đổi chế độ. Callback cũ cần bị từ chối bằng generation/target/session hoặc không còn được tạo lệnh; vị trí xe và trạng thái nhân vật đi bộ không bị cập nhật bởi một quyền đã mất hiệu lực.

**Bài 4.** Ký hiệu `A1:start` là `inspectA started` của handle A1, không phải tên lớp không có thế hệ. Bảng chỉ liệt kê sự kiện được router trả về; việc tăng bộ đếm hoặc bỏ giữ diễn ra khi controller tiêu thụ chúng.

| Dòng | Sự kiện logic theo thứ tự | Nguồn giữ walk |
| --- | --- | ---: |
| 1 | A1:start | 0 |
| 2 | A1:canceled, lý do ngữ cảnh mới giành quyền E | 0 |
| 3 | Không: E vẫn giữ từ dòng 1 | 0 |
| 4 | B1:start; up đầu dòng chỉ xóa giữ vật lý cũ | 0 |
| 5 | B1:ended; tooltip hint:started; tooltip hint:ended | 0 |
| 6 | Không: panelB chặn W nhưng W vẫn được ghi là đang giữ | 0 |
| 7 | Không: B1 không còn capture sau dòng 5 | 0 |
| 8 | A1:start; A1:ended | 0 |
| 9 | Không: gỡ A1 cũ và mở A2 khi không có capture E | 0 |
| 10 | Không: handle A1 không phải handle A2 | 0 |
| 11 | A2:start; A2:ended | 0 |
| 12 | Không: W còn giữ từ dòng 6, không trở thành lần nhấn mới | 0 |
| 13 | walking walk:started; up đầu dòng chỉ trung tính hóa W | 1 |
| 14 | tooltip hint:started; tooltip hint:ended; walk vẫn giữ | 1 |
| 15 | walking walk:canceled, lý do nguồn được giải phóng | 0 |

Các bộ đếm cuối là `inspectA=3`, `inspectB=1`, `hint=2`, `interact=0`. Pha hủy của A1 tại dòng 2 không hoàn tác lần inspect đã phát và cũng không tăng bộ đếm lần nữa. Tooltip có mức 400 và binding Q nên **nhận Q trước khi** việc định tuyến có thể gặp panelA/B mức 200; không phải Q xuyên qua một modal đã xét. Với W, tooltip bỏ qua, sau đó modal hiện tại chặn. Gỡ B1 không xóa W trong kho vật lý, còn callback gỡ A1 không khớp danh tính A2 dù chúng cùng tên `panelA`.

Ba ca hồi quy:

1. Đổi thứ tự mở hai bảng bằng mức, thả E trước mỗi lần nhấn: lớp mở sau phải nhận E theo chính sách hiện tại. Nếu sản phẩm muốn ngược lại, cập nhật đặc tả và bảng kỳ vọng cùng lúc, không để thứ tự không ổn định tự chọn chủ.
2. Đang giữ walk rồi mở một bảng modal không map W: ngay sau khi controller tiêu thụ mảng từ `push`, số nguồn giữ walk phải về 0; một tick tiếp không được tạo lệnh di chuyển từ quyền cũ. Ca này bắt lỗi gọi router đúng nhưng bỏ quên sự kiện hủy.
3. Ngắt K khi đang giữ, ngừng nguồn cũ, rồi nối lại bằng một mã thế hệ mới ở trung tính: callback từ mã cũ phải bị adapter loại trước router. Nguyên mẫu chỉ tin chuỗi nguồn được truyền vào, nên không thể tự bảo vệ nếu tích hợp tiếp tục gửi down cũ dưới một mã được coi là đang hoạt động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tooltip được vẽ trên cùng không nhất thiết phải chặn bàn phím của nhân vật?
2. Bỏ qua và chặn khác nhau thế nào khi ngữ cảnh không có binding cho phím vừa nhấn?
3. Vì sao cạnh up không được tìm một chủ sở hữu mới sau khi UI mở giữa down và up?
4. Disable action map của gameplay có chứng minh thế giới đã tạm dừng và hàng đợi lệnh cũ đã mất hiệu lực không?
5. Vì sao chỉ dùng tên lớp `panelA` không đủ để một callback gỡ đúng lần mở?
6. Nếu hai thiết bị đang giữ cùng một hành động, tại sao mất một thiết bị không nên đặt một biến `isMoving` dùng chung về false?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Thứ tự vẽ quyết định hình ảnh, còn quyền input được xác định bằng hit-test, focus và ngữ cảnh có phạm vi. Tooltip chỉ đọc hoặc không modal có thể cho qua phím không liên quan; cần ghi chính sách thay vì suy quyền từ hình ảnh.
2. Bỏ qua cho lớp thấp hơn tiếp tục xem xét; chặn kết thúc định tuyến mà không phát hành động ở chính lớp đó. Một textbox hay modal có thể chặn W dù không map W, để tránh nhân vật vẫn đi khi người chơi tương tác UI.
3. Up kết thúc thao tác đã được down chấp nhận, không phải một yêu cầu mới. Nếu UI đã làm thao tác cũ bị hủy, up chỉ giải phóng trạng thái vật lý; định tuyến lại có thể bỏ quên giữ của controller cũ hoặc kích hoạt kết thúc ở lớp chưa từng nhận down.
4. Không. Quyền input, đồng hồ mô phỏng và tính hợp lệ của lệnh đã xếp hàng là ba hợp đồng khác nhau. Phải kiểm tra riêng phạm vi pause và session/ngữ cảnh/tick của lệnh trước khi luật thực thi.
5. Hai lần mở có thể dùng cùng tên nhưng sở hữu dữ liệu và thao tác khác nhau. Handle theo lần mở cho phép gỡ A1 cũ trở thành no-op thay vì đóng A2 mới; callback bất đồng bộ còn cần scope/phiên phù hợp ở điểm tích hợp.
6. Trạng thái hành động là kết quả tổng hợp các nguồn đang được phép giữ. Chỉ xóa đóng góp của nguồn đã mất, rồi tính lại; nếu nguồn kia còn hợp lệ, hành động vẫn có thể tiếp tục. Khi cả ngữ cảnh mất quyền thì phải hủy mọi nguồn của ngữ cảnh ấy theo chính sách.

</details>

## Checklist nghiệm thu ưu tiên đầu vào

- [ ] Ghi phạm vi người chơi, phiên và target của mỗi ngữ cảnh; UI của P1 không sửa quyền của P2.
- [ ] Phân biệt thứ tự vẽ, focus/hit-test và ưu tiên action; không suy quyền từ vị trí trên màn hình.
- [ ] Xác định thứ tự hòa mức có thể tái lập và phát hiện hai chế độ nền loại trừ nhau cùng bật.
- [ ] Kiểm tra riêng kết quả nhận, bỏ qua và chặn cho cả input không có binding.
- [ ] Lưu chủ sở hữu theo thao tác; up/cancel kết thúc đúng down thay vì định tuyến lại.
- [ ] Tiêu thụ mọi mảng hủy khi push/remove/suspend/releaseSource/close; không để controller giữ lệnh cũ.
- [ ] Chứng minh một sự kiện đóng tối đa một lớp UI theo chính sách, kể cả khi danh sách lớp đổi trong khung.
- [ ] Thử đóng modal trong lúc phím còn giữ; chỉ nhận lại sau điều kiện trung tính đã công bố.
- [ ] Tách nguồn đóng góp và thế hệ kết nối; ngắt một thiết bị không xóa nguồn còn hiệu lực hoặc nhận lại callback cũ.
- [ ] Kiểm tra riêng UI mở, gameplay bị chặn, mô phỏng pause và hàng đợi lệnh đã có; không dùng một cờ thay cả bốn.
- [ ] Lưu trace session/nguồn/chủ sở hữu/pha/lý do cho menu lồng, đổi chế độ, mất focus và callback gỡ handle cũ.

## Ghi nhớ khi thêm một lớp nhận input

Bắt đầu từ một câu: “Ngữ cảnh này được nhận nhóm đầu vào nào, trong phạm vi người chơi nào, và khi đóng nó sẽ xử lý thao tác đang giữ ra sao?”. Sau đó kiểm tra đường down–đổi ngữ cảnh–up, không chỉ đường bấm rồi thả khi mọi thứ đứng yên.

Một thiết kế ưu tiên tốt giữ được ba điều cùng lúc: người chơi đoán được ý nghĩa của nút trong tình huống hiện tại, controller không giữ quyền quá vòng đời của mình, và luật chơi vẫn là nơi xác nhận kết quả. Con số priority, event consumption hay action map chỉ là phương tiện để duy trì ba điều ấy.

## Tài liệu tham khảo

- [Godot 4.5 — Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html): tra thứ tự truyền sự kiện trong viewport, GUI và các callback unhandled; dùng để chọn điểm tích hợp UI/gameplay phù hợp, không suy nó thành việc xóa trạng thái input toàn cục.
- [Unity Input System 1.19.0 — UI support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.19/manual/UISupport.html): tra sự mơ hồ giữa UI và gameplay cùng các kiểu tổ chức chế độ; đối chiếu package thực tế của dự án trước khi triển khai.
- [Unreal Engine 5.5 — Enhanced Input](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.5): tra Input Mapping Context, hành động có ngữ cảnh, ưu tiên và vòng đời trigger; không coi bảng chính sách riêng của bài là mặc định của engine.
- [W3C — Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/): tra pointer identity, capture, cancel và kết thúc luồng pointer khi mở rộng bộ phân xử sang chuột, bút và đa chạm. Những chính sách chờ trung tính và giữ quyền trong mẫu là thiết kế dạy học riêng.
