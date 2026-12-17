# Xử lý kết nối, ngắt kết nối và thay đổi thiết bị

> **Trọng tâm bài học:** phân biệt sự hiện diện của thiết bị với quyền điều khiển một người chơi, để kết nối lại hoặc đổi nguồn không tạo hành động ngoài ý muốn. **Nguyên tắc cốt lõi:** khi kết nối hay quyền gán thay đổi, kết thúc quyền cũ, hủy đầu vào chưa xác nhận và chỉ nhận thao tác mới sau quy trình bàn giao rõ ràng; giữ nguyên kết quả gameplay đã được luật chấp nhận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thiết bị được hệ thống phát hiện, thiết bị dùng được và thiết bị đã gán cho một người chơi.
- Thiết kế cách hủy thao tác đang giữ khi mất kết nối mà không biến việc hủy thành một hành động gameplay.
- Tách danh tính người chơi, địa chỉ thiết bị và thế hệ kết nối để từ chối kết quả đến muộn.
- Xây dựng quy trình đổi thiết bị có chờ trung tính và xác nhận tiếp tục, không tạo thao tác ngoài ý muốn.
- Lập dấu vết kiểm tra cắm/rút, nối lại, đổi nguồn và thiết bị không hỗ trợ trong cùng một phiên chơi.

## 1. Bốn trạng thái cần được hỏi riêng

“Có tay cầm” là một thông tin quá thô để quyết định cho nhân vật di chuyển. Một đường xử lý đầy đủ cần trả lời bốn câu hỏi:

| Câu hỏi | Ví dụ dữ kiện | Không được suy ra ngay |
| --- | --- | --- |
| Hệ thống có phát hiện không? | Adapter thấy gamepad ở slot 0 | Nó thuộc người chơi số 1 |
| Ứng dụng có đọc được không? | API được hỗ trợ, quyền cho phép, mẫu hiện tại hợp lệ | Mọi mapping đều tương thích |
| Thiết bị có được gán không? | Người chơi P1 xác nhận dùng một kết nối | Nó được nhận input ở mọi màn hình |
| Ngữ cảnh có cho phép hành động không? | Phiên đang chơi, không có cửa sổ chặn | Tín hiệu đang giữ từ trước là một lần nhấn mới |

Một thiết bị có thể vẫn kết nối nhưng ứng dụng không nên tiếp nhận dữ liệu của nó: cửa sổ vừa mất tiêu điểm, đang đổi người dùng, giao diện bắt phím đang mở hoặc mapping không được hỗ trợ. Ngược lại, việc không thấy gamepad trong một lần truy vấn chưa luôn chứng minh người dùng đã rút cáp: ứng dụng có thể chưa được tiếp cận thiết bị, API không có hoặc môi trường đang hạn chế quyền. Adapter cần phân loại kết quả; giao diện tránh khẳng định một nguyên nhân phần cứng mà chương trình không biết.

Bài này dùng nguyên mẫu **một người chơi cục bộ**. Chính sách là chọn thiết bị công khai, dừng nhận gameplay khi đổi hoặc mất thiết bị, chờ các điều khiển về trung tính rồi yêu cầu một lần xác nhận tiếp tục. Đây là quyết định thiết kế của nguyên mẫu, không phải hành vi mặc định của mọi engine.

### Danh tính nào sống lâu hơn?

Giữ ba lớp riêng:

- **Người chơi/seat:** P1 và tiến độ trong phiên. Không biến mất chỉ vì cáp bị rút.
- **Kết nối thiết bị:** một lần adapter nhận biết thiết bị đang có mặt. Có thể kết thúc và được thay bằng kết nối mới.
- **Quyền gán:** một khoảng thời gian kết nối được phép gửi lệnh cho P1. Có thể kết thúc dù thiết bị vẫn kết nối.

Ví dụ slot 0 từng chứa tay cầm A rồi chứa tay cầm B. Địa chỉ giống nhau không cho phép một callback của A sửa trạng thái của B. Nhãn sản phẩm cũng không đủ chứng minh người cầm hay tài khoản: hai thiết bị có thể cùng model, một thiết bị có thể được người khác sử dụng. Dữ liệu đăng nhập và quyền sở hữu nhân vật cần một quy trình khác.

## 2. Thiết kế chính sách trước callback kết nối

### Kết nối mới không tự giành quyền

Khi một tay cầm được phát hiện, thêm nó vào danh sách có thể chọn và hiện trạng thái khả dụng. Không tự chuyển nhân vật sang tay cầm đó vì nó đang giữ một trục lớn: người dùng có thể vừa đặt tay cầm lên bàn, đang điều khiển người chơi khác hoặc dùng một thiết bị hỗ trợ.

Với menu “nhấn nút để tham gia”, đó là một thao tác gán có chủ đích. Cạnh nhấn dùng để tham gia phải được tiêu thụ tại menu, không đồng thời trở thành lệnh nhảy hoặc xác nhận mua trong màn sau. Với game một người cho phép chuyển nguồn tự động, vẫn cần tiêu chí hoạt động thực sự và cơ chế bàn giao; không coi mọi rung nhiễu trục hoặc dịch chuyển chuột do hệ điều hành là quyết định đổi nguồn.

### Mất kết nối phải kết thúc quyền đang giữ

Giả sử người chơi đang giữ `MoveRight` và nút tích lực. Thiết bị biến mất trước khi gửi thả:

1. Hủy các phần đóng góp của đúng kết nối ấy.
2. Đặt giá trị chuyển động mà nó sở hữu về 0.
3. Hủy thao tác tích lực theo lý do `device-lost`.
4. Xóa những lệnh chưa được mô phỏng chấp nhận, theo chính sách đã công bố.
5. Giữ nguyên kết quả gameplay đã được xác nhận trước đó.
6. Hiện cách tiếp tục bằng thiết bị còn dùng được.

**Hủy không đồng nghĩa với thả.** Nếu luật bắn tên khi người chơi thả nút, việc rút tay cầm không nên tự bắn. Đường gọi cần mang lý do `cancelled` riêng, hoặc hủy toàn bộ tương tác trước khi tầng action tổng hợp cạnh thả. Cùng nguyên tắc áp dụng cho kéo vật, thao tác nạp, nhấn giữ để xác nhận và kéo thanh chọn.

Việc hủy đầu vào không nhất thiết ép vận tốc vật lý về 0. Một xe đã có quán tính có thể tiếp tục trượt theo luật; mẫu dưới đây tạm dừng mô phỏng cục bộ nên vị trí được giữ. Phải phân biệt **ý định điều khiển**, **vận tốc trong trạng thái vật lý** và **chế độ chạy phiên**.

### Nối lại là một cuộc bàn giao

Không mặc định mọi nút đều thả ngay khi thiết bị trở lại. Người dùng có thể đang giữ nút để bật tay cầm. Quy trình an toàn cho nguyên mẫu:

```mermaid
stateDiagram-v2
    [*] --> ChuaGan
    ChuaGan --> ChoTrungTinh: Chọn kết nối khả dụng
    ChoTrungTinh --> ChoTiepTuc: Trục trong vùng trung tính và các nút đã thả
    ChoTiepTuc --> ChoTrungTinh: Điều khiển gameplay lại lệch hoặc được giữ
    ChoTiepTuc --> SanSang: Cạnh nhấn tiếp tục hợp lệ
    SanSang --> ChoTrungTinh: Mất focus hoặc lỗi hàng chờ
    SanSang --> ChuaGan: Mất kết nối đang gán
    SanSang --> ChoTrungTinh: Đổi sang thiết bị khác
    ChoTrungTinh --> ChuaGan: Kết nối bị mất
    ChoTiepTuc --> ChuaGan: Kết nối bị mất
    ChuaGan --> Dong: Đóng phiên
    ChoTrungTinh --> Dong: Đóng phiên
    ChoTiepTuc --> Dong: Đóng phiên
    SanSang --> Dong: Đóng phiên
    Dong --> [*]
```

“Trung tính” cần định nghĩa theo điều khiển đang được theo dõi. Với cần analog, đó thường là một miền có dung sai chứ không phải số thực bằng 0. Với trigger, cần kiểm tra vị trí nghỉ theo mapping. Một thiết bị có nút đặc biệt luôn báo giữ hoặc trục phụ không dùng tới không nên khiến quy trình chờ vô hạn; xác định tập điều khiển liên quan và cung cấp đường thay thế có thể tiếp cận.

Nếu game đang chờ thao tác “tiếp tục”, thông báo phải chỉ rõ điều gì còn thiếu: “Thả nút tương tác và đưa cần về giữa”, “Nhấn Tiếp tục” hoặc “Chọn một thiết bị”. Đừng gộp mọi trường hợp thành “Không tìm thấy tay cầm”.

## 3. Tách registry, quyền gán và nguồn hiển thị

### Registry kết nối

Registry lưu các kết nối adapter đang nhận biết: slot, loại thiết bị, khả năng hỗ trợ, trạng thái kết nối và một **thế hệ do ứng dụng cấp**. Khi slot được dùng lại sau một lần ngắt đã quan sát, thế hệ mới phải khác thế hệ cũ.

Thế hệ nội bộ không phải mã phần cứng bền vững. Nó chỉ giúp trả lời: “callback này có thuộc kết nối mà ứng dụng đang quản lý không?”. Nếu adapter không quan sát được việc thay thiết bị, không thể dùng bộ đếm nội bộ để phát hiện một sự thật chưa có bằng chứng. Khi danh tính không chắc, chuyển về chờ chọn/xác nhận thay vì khẳng định đã nhận lại đúng thiết bị cũ.

### Bảng gán người chơi

Bảng gán nối một seat với một hay nhiều kết nối. Trong game nhiều người cục bộ, thêm ràng buộc không gán cùng tay cầm độc quyền cho hai seat. Việc P1 mất thiết bị không được xóa đầu vào của P2. Bàn phím có thể là thiết bị chung theo cấu hình; khi đó cần phân chia nhóm điều khiển rõ, không sao chép chính sách tay cầm sang bàn phím một cách máy móc.

Một game chơi đơn có thể gộp bàn phím và chuột thành một **nguồn logic desktop**. Nguồn này không chứng minh rằng hệ điều hành cung cấp sự kiện cắm/rút đáng tin cho từng bàn phím hoặc chuột vật lý. Tầng web thông thường xử lý sự kiện phím/pointer và vòng đời cửa sổ, không nên hứa nhận diện từng thiết bị bàn phím như một gamepad riêng.

### Nguồn gợi ý giao diện

Nguồn dùng để chọn biểu tượng hướng dẫn có thể khác nguồn đang sở hữu gameplay. Có ba lựa chọn thường gặp:

| Chính sách | Phù hợp | Điều phải tránh |
| --- | --- | --- |
| Khóa biểu tượng theo cấu hình đã chọn | Người dùng muốn hướng dẫn ổn định | Tự đổi glyph vì tay cầm rung nhiễu |
| Đổi theo hoạt động có ý nghĩa | Người dùng chuyển bàn phím/tay cầm trong game đơn | Dao động liên tục giữa hai bộ biểu tượng |
| Hiển thị đồng thời hai cách | Giao diện ít nút hoặc nhiều người cùng xem | Quá tải thị giác, tên phím không đúng binding |

Chuyển glyph không tự cấp lại quyền gán. Mất tay cầm cũng không nên làm một thao tác chuột đang kéo trên menu được xác nhận ngoài ý muốn. Xem phần giao diện như một bên đọc chính sách, không phải nơi bí mật thay đổi seat.

## 4. Ví dụ hoàn chỉnh: một kiện thư qua hai kết nối

### Hợp đồng của phòng thử

“Kiện thư qua cổng” là một mô hình dòng lệnh tự xây dựng. Không cần cắm tay cầm để chạy bài này; các bản chụp thiết bị được đưa vào theo dấu vết xác định.

- Một seat P1, một kiện thư, điểm ban đầu bằng 0, vị trí ban đầu `x = 0` trên đoạn `[0, 4]`.
- Khi sẵn sàng, trục `x` điều khiển vận tốc tối đa 4 đơn vị/giây. Vùng chết là 0,15; phần còn lại được ánh xạ lại về `[0, 1]`.
- Cạnh nhấn `action` tạo ý định giao kiện. Trong tick, nếu vị trí sau chuyển động ít nhất 2 thì kiện được giao, điểm tăng đúng một lần.
- Mỗi bản chụp có số thứ tự nguyên tăng dần trong một quyền gán. Bản cũ, trùng, sai kết nối hoặc sai quyền gán bị bỏ qua.
- Đổi thiết bị, mất focus hoặc hàng chờ quá đầy đều xóa input chưa xác nhận và quay về chờ trung tính. Kết quả gameplay đã chốt không bị hoàn tác.
- Kết nối mới không tự gán. Sau khi gán phải có một mẫu trung tính, rồi một cạnh `resume` khi trục vẫn trung tính và `action` đang thả.
- `resume` chỉ mở cổng điều khiển, không giao kiện. Mỗi tick nhận `0 < dt <= 0,1` giây; đây là giới hạn của phòng thử, không phải một bộ giải vật lý tổng quát.

Giới hạn bốn lệnh chờ giúp ví dụ có một chính sách quá tải cụ thể. Trong sản phẩm thật, chọn dung lượng từ tốc độ nhận, tốc độ tiêu thụ và khả năng phục hồi; không dùng việc tăng bộ nhớ vô hạn để che một vòng lặp bị kẹt.

### Mã JavaScript tự chứa

Lưu khối sau thành `device-handoff.mjs` rồi chạy bằng một phiên bản Node.js hiện đại hỗ trợ ES module. Các API `connect`, `disconnect`, `sample` trong lớp là API dạy học, không phải API của Node, Unity hoặc Godot.

```javascript
import assert from "node:assert/strict";

const DEAD_ZONE = 0.15;
const MAX_QUEUE = 4;
const raw = (x = 0, action = false, resume = false) => ({ x, action, resume });

function validSample(s) {
  return s !== null && typeof s === "object" &&
    Number.isFinite(s.x) && Math.abs(s.x) <= 1 &&
    typeof s.action === "boolean" && typeof s.resume === "boolean";
}
function shapedAxis(x) {
  const a = Math.abs(x);
  return a <= DEAD_ZONE ? 0 : Math.sign(x) * (a - DEAD_ZONE) / (1 - DEAD_ZONE);
}
function sameDevice(a, b) {
  return a !== null && b !== null && typeof a === "object" && typeof b === "object" &&
    a.slot === b.slot && a.generation === b.generation;
}
function sameBinding(a, b) {
  return sameDevice(a, b) && a.lease === b.lease;
}

class LocalSeat {
  #devices = new Map();
  #generations = new Map();
  #lease = 0;
  #active = null;
  #queue = [];
  #axis = 0;
  #paused = true;
  #reason = "choose-device";
  #closed = false;
  #game = { x: 0, score: 0, delivered: false };

  #open() {
    if (this.#closed) throw new Error("seat-closed");
  }
  #device(handle) {
    if (handle === null || typeof handle !== "object") return null;
    const d = this.#devices.get(handle.slot);
    return d && sameDevice(d, handle) ? d : null;
  }
  #freshLease() {
    if (this.#lease >= Number.MAX_SAFE_INTEGER) throw new Error("lease-exhausted");
    return this.#lease + 1;
  }
  #arm(device, reason) {
    const lease = this.#freshLease();
    this.#lease = lease;
    this.#active = {
      device, lease, stage: "neutral", seq: -1,
      previous: raw()
    };
    this.#queue.length = 0;
    this.#axis = 0;
    this.#paused = true;
    this.#reason = reason;
  }
  #clear(reason) {
    this.#queue.length = 0;
    this.#axis = 0;
    this.#paused = true;
    this.#reason = reason;
  }
  binding() {
    const a = this.#active;
    return a ? Object.freeze({
      slot: a.device.slot, generation: a.device.generation, lease: a.lease
    }) : null;
  }
  connect(slot, label) {
    this.#open();
    if (typeof slot !== "string" || slot.length === 0 ||
        typeof label !== "string" || label.length === 0) {
      throw new TypeError("invalid-device-description");
    }
    if (this.#devices.has(slot)) throw new Error("slot-already-connected");
    const generation = (this.#generations.get(slot) ?? 0) + 1;
    if (!Number.isSafeInteger(generation)) throw new Error("generation-exhausted");
    const device = Object.freeze({ slot, label, generation });
    this.#generations.set(slot, generation);
    this.#devices.set(slot, device);
    return Object.freeze({ slot, generation });
  }
  assign(handle) {
    this.#open();
    const device = this.#device(handle);
    if (!device) throw new Error("device-not-connected");
    if (this.#active && sameDevice(this.#active.device, device)) return this.binding();
    this.#arm(device, this.#active ? "device-switch" : "device-assigned");
    return this.binding();
  }
  disconnect(handle) {
    this.#open();
    const device = this.#device(handle);
    if (!device) return false;
    this.#devices.delete(device.slot);
    if (this.#active && sameDevice(this.#active.device, device)) {
      this.#active = null;
      this.#clear("device-lost");
    }
    return true;
  }
  suspend(reason = "focus-lost") {
    this.#open();
    if (typeof reason !== "string" || reason.length === 0) throw new TypeError("invalid-reason");
    if (this.#active) this.#arm(this.#active.device, reason);
    else this.#clear(reason);
    return this.binding();
  }
  sample(binding, seq, s) {
    this.#open();
    const a = this.#active;
    if (!sameBinding(this.binding(), binding)) return "ignored-binding";
    if (!Number.isSafeInteger(seq) || seq < 0 || !validSample(s)) {
      throw new TypeError("invalid-sample");
    }
    if (seq <= a.seq) return "ignored-sequence";
    const neutral = Math.abs(s.x) <= DEAD_ZONE && !s.action && !s.resume;
    const risingAction = s.action && !a.previous.action;
    if (a.stage === "ready" && risingAction && this.#queue.length === MAX_QUEUE) {
      this.#arm(a.device, "queue-overflow");
      return "rearmed-overflow";
    }
    a.seq = seq;
    if (a.stage === "neutral") {
      if (neutral) a.stage = "resume";
      a.previous = { ...s };
      return "waiting";
    }
    if (a.stage === "resume") {
      if (Math.abs(s.x) > DEAD_ZONE || s.action) {
        a.stage = "neutral";
      } else if (s.resume && !a.previous.resume) {
        a.stage = "ready";
        this.#paused = false;
        this.#reason = "playing";
      }
      a.previous = { ...s };
      return a.stage === "ready" ? "ready" : "waiting";
    }
    this.#axis = shapedAxis(s.x);
    if (risingAction) this.#queue.push({ lease: a.lease, seq, type: "deliver" });
    a.previous = { ...s };
    return "accepted";
  }
  tick(dt) {
    this.#open();
    if (!Number.isFinite(dt) || dt <= 0 || dt > 0.1) throw new RangeError("invalid-dt");
    if (this.#paused) return [];
    const a = this.#active;
    assert(a && a.stage === "ready");
    this.#game.x = Math.max(0, Math.min(4, this.#game.x + this.#axis * 4 * dt));
    const commands = this.#queue.splice(0);
    const results = [];
    for (const c of commands) {
      if (c.lease !== a.lease) continue;
      if (this.#game.delivered) results.push("already-delivered");
      else if (this.#game.x < 2) results.push("outside-gate");
      else {
        this.#game.delivered = true;
        this.#game.score += 1;
        results.push("delivered");
      }
    }
    return results;
  }
  snapshot() {
    const a = this.#active;
    return {
      game: { ...this.#game }, paused: this.#paused, reason: this.#reason,
      stage: a ? a.stage : "unassigned", axis: this.#axis,
      pending: this.#queue.length,
      activeLabel: a ? a.device.label : null, binding: this.binding(),
      devices: [...this.#devices.values()].map(d => ({ ...d })), closed: this.#closed
    };
  }
  close() {
    if (this.#closed) return;
    this.#active = null;
    this.#devices.clear();
    this.#clear("closed");
    this.#closed = true;
  }
}

// Kịch bản xác định: A mất kết nối, B dùng lại cùng slot.
const seat = new LocalSeat();
const keyboard = seat.connect("desktop", "Bàn phím + chuột");
const padA = seat.connect("pad:0", "Tay cầm A");
const bindA = seat.assign(padA);
assert.equal(seat.sample(bindA, 0, raw(1, true)), "waiting");
assert.equal(seat.snapshot().stage, "neutral");
seat.sample(bindA, 1, raw());
assert.equal(seat.sample(bindA, 2, raw(0, false, true)), "ready");
seat.sample(bindA, 3, raw(1));
seat.tick(0.1);
assert.equal(seat.snapshot().game.x, 0.4);

// Ý định giao đang chờ nhưng chưa được tick xác nhận.
seat.sample(bindA, 4, raw(1, true));
assert.equal(seat.snapshot().pending, 1);
assert.equal(seat.disconnect(padA), true);
assert.equal(seat.snapshot().axis, 0);
assert.equal(seat.snapshot().pending, 0);
seat.tick(0.1);
assert.deepEqual(seat.snapshot().game, { x: 0.4, score: 0, delivered: false });

const padB = seat.connect("pad:0", "Tay cầm B");
assert.notEqual(padB.generation, padA.generation);
const bindB = seat.assign(padB);
assert.equal(seat.sample(bindA, 5, raw(1, true)), "ignored-binding");
assert.equal(seat.disconnect(padA), false); // Không được rút nhầm B.
seat.sample(bindB, 0, raw(1, false, true)); // Đang giữ khi mới gán.
assert.equal(seat.snapshot().stage, "neutral");
seat.sample(bindB, 1, raw());
seat.sample(bindB, 2, raw(0, false, true));
seat.sample(bindB, 3, raw(1));
for (let i = 0; i < 5; i += 1) seat.tick(0.1);
assert(Math.abs(seat.snapshot().game.x - 2.4) < 1e-10);
seat.sample(bindB, 4, raw(0, true));
assert.deepEqual(seat.tick(0.1), ["delivered"]);
assert.equal(seat.snapshot().game.score, 1);

// Đổi sang desktop không tự xóa điểm hoặc tự tiếp tục.
const bindKeys = seat.assign(keyboard);
assert.equal(seat.snapshot().paused, true);
assert.equal(seat.snapshot().game.score, 1);
assert.equal(seat.sample(bindB, 5, raw(1, true)), "ignored-binding");
seat.sample(bindKeys, 0, raw());
seat.sample(bindKeys, 1, raw(0, false, true));
seat.sample(bindKeys, 2, raw(0, true));
assert.deepEqual(seat.tick(0.1), ["already-delivered"]);
assert.equal(seat.snapshot().game.score, 1);
seat.close();
seat.close();
assert.equal(seat.snapshot().closed, true);
assert.throws(() => seat.sample(bindKeys, 3, raw()), /seat-closed/);
console.log("PASS: mất kết nối, thay slot, bàn giao và điểm một lần");
```

Kết quả cuối phải là dòng `PASS`; một assertion sai làm tiến trình thất bại. Toàn bộ ví dụ là mô phỏng chính sách trong bộ nhớ. Nó không chứng minh trình duyệt hay hệ điều hành đã phát đúng sự kiện trên một tay cầm thật.

### Đọc dấu vết quan trọng

| Mốc | Quyền được nhận | Trạng thái input | Trạng thái game |
| --- | --- | --- | --- |
| Gán A khi đang giữ | `bindA`, nhưng chưa mở cổng | Chờ trung tính, trục gameplay 0 | `x=0`, điểm 0 |
| A trung tính rồi xác nhận | Cùng `bindA`, giai đoạn ready | Sẵn sàng nhận các mẫu tiếp | Chưa tự di chuyển hoặc giao kiện |
| A di chuyển một tick | `bindA` hợp lệ | Trục 1 | `x=0,4`, điểm 0 |
| A có lệnh giao chưa tick rồi bị rút | Không còn quyền | Hàng chờ rỗng, axis 0 | Giữ `x=0,4`, điểm 0 |
| B chiếm slot 0 | Thế hệ B khác A | Chờ trung tính mới | Không nhận callback cũ của A |
| B di chuyển rồi giao | `bindB` hợp lệ | Giao đúng một lần | `x≈2,4`, điểm 1 |
| Chọn desktop | Quyền mới, đang chờ | Callback B bị loại | Điểm 1 vẫn giữ |

### Vì sao tách các cơ chế này?

**Thứ nhất, kết nối chỉ tạo khả năng lựa chọn.** `connect()` không đụng tiến độ và không đổi thiết bị đang điều khiển. Điều này tránh người cắm thiết bị phụ chiếm nhân vật.

**Thứ hai, thế hệ kết nối và lease gán bảo vệ hai loại thay đổi khác nhau.** Thế hệ ngăn một kết nối cũ dùng lại slot. Lease ngăn input cũ tiếp tục sau đổi nguồn hoặc sau `suspend()`, kể cả phần cứng chưa từng bị rút. Số thứ tự chỉ giúp loại mẫu cũ trong cùng lease; nó không thay thế hai lớp kia.

**Thứ ba, cổng trung tính không sinh cạnh gameplay.** Khi mở cổng, nút `resume` được tiêu thụ bởi quy trình bàn giao. Giá trị `action` đang giữ từ trước không được diễn giải thành nhấn mới. Nếu người dùng thao tác gameplay trong lúc chờ xác nhận, mẫu lại yêu cầu trung tính.

**Thứ tư, gameplay và quyền điều khiển có vòng đời độc lập.** Mất thiết bị không xóa kiện đã giao. Lệnh còn trong hàng chờ chưa phải giao dịch gameplay thành công, nên được hủy theo chính sách; renderer phải hiện “chưa xác nhận” nếu muốn báo trước hoạt ảnh.

**Thứ năm, lỗi quá tải có đường phục hồi hữu hạn.** Khi hàng chờ vượt giới hạn, mẫu cấp lease mới, đưa axis về 0 và quay về handshake. Adapter phải lấy `binding()` mới; không thử gửi lại vô hạn bằng lease cũ. Người chơi cần thông báo lỗi đầu vào và cách tiếp tục, không một phiên chạy với các lệnh quan trọng âm thầm bị cắt.

**Thứ sáu, đóng phiên kết thúc mọi quyền.** `close()` gọi lặp an toàn; các lời gọi thao tác sau đóng báo lỗi. Trong game thật, chủ phiên cũng tháo listener, hủy polling và dừng các đầu ra như rung nếu chúng thuộc quyền của phiên đó.

## 5. Nối mô hình với API thật

### Trình duyệt

Gamepad API có thông báo kết nối/ngắt kết nối và cách truy vấn bản chụp qua `navigator.getGamepads()`. Adapter nên lấy trạng thái mới khi polling, không giữ mãi một object lấy từ sự kiện. Slot `index` có thể được dùng lại sau ngắt; chuỗi `id` phục vụ nhận diện/mapping, không phải tài khoản người chơi. Đây là lý do mô hình dùng thế hệ và xác nhận gán riêng, thay vì chỉ so chuỗi tên.

Một adapter thực tế có thể làm theo các bước:

1. Kiểm tra API và trạng thái được phép truy cập trước khi hiện cách chọn gamepad.
2. Khi phát hiện một kết nối mới dùng được, cấp handle nội bộ; không tự gán seat.
3. Poll bản chụp mới, kiểm tra `null`, cờ kết nối, mapping và số control trước khi đọc chỉ số.
4. Biến trục và nút liên quan thành mẫu chuẩn hóa; gắn lease hiện tại ở thời điểm thu nhận.
5. Khi mất kết nối, chỉ hủy handle đã quan sát tương ứng; đối soát registry với trạng thái mới.
6. Khi mất focus/ẩn trang, làm sạch input theo chính sách cửa sổ. Không chờ một `keyup` mà ứng dụng có thể không nhận.
7. Sau khi trở lại, lấy binding mới và đi qua handshake; cập nhật thông báo nhưng không tự nhấn “tiếp tục”.

Cắm tay cầm trước khi mở trang không bảo đảm trang đã thấy nó ngay; điều kiện tương tác và môi trường trình duyệt có thể ảnh hưởng việc công bố thiết bị. Không lặp thông báo “cắm lại” nếu điều cần làm thực ra là người dùng tương tác với tay cầm trên trang đang hiển thị.

`gamepaddisconnected` cũng có điều kiện về quyền/chính sách của tài liệu. Nếu API không có hoặc bị hạn chế, đưa ra phương thức điều khiển khác và trạng thái không hỗ trợ rõ ràng; đừng tạo tay cầm ảo để giả rằng đường thật đã được kiểm chứng.

Đối với pointer, kết thúc một lần chạm bằng `pointercancel` là hủy, không phải thả để xác nhận kéo. Mã nhận pointer cần lưu `pointerId` theo vòng thao tác, xử lý mất capture phù hợp và không đem giá trị đó làm danh tính người chơi.

### Godot và Unity

Trong Godot, `Input.joy_connection_changed(device, connected)` báo thay đổi kết nối tay cầm; có thể dùng danh sách tay cầm kết nối để dựng phần chọn nguồn. Những dữ kiện này chưa tự giải quyết seat, lease hoặc cách tiếp tục phiên. Mã đọc action tổng hợp cần cẩn thận khi muốn xóa riêng đóng góp của một thiết bị, tránh giải phóng nhầm một action vẫn được nguồn khác giữ.

Unity Input System có thông báo thay đổi thiết bị và cơ chế quản lý thiết bị mất/nối lại; các lớp quản lý người dùng/player là nơi tích hợp gán quyền thay vì coi `Gamepad.current` là P1. Cần đọc đúng phiên bản package, phân biệt thiết bị bị ngắt, bị loại khỏi hệ thống và bị reset. Chính sách giữ tiến độ, yêu cầu xác nhận và hủy interaction vẫn phải được kiểm chứng ở cấp game.

Không sao chép số thứ tự callback của một API sang API khác. Một bộ chuyển đổi tốt giữ **ý nghĩa**: sự hiện diện, mẫu mới, quyền sở hữu và lý do hủy. Nó không giả định mọi nền tảng có cùng loại mã định danh hoặc cùng mức báo cáo ngắt phần cứng.

## 6. Ma trận kiểm tra và các giới hạn cần nói thật

Kiểm tra đường đi bình thường là chưa đủ. Tối thiểu hãy lưu đầu vào, handle kết nối, lease, stage, số lệnh chờ và kết quả mô phỏng ở các điểm sau:

| Ca | Cách tạo | Điều cần chứng minh |
| --- | --- | --- |
| Thiết bị có từ trước | Mở ứng dụng khi tay cầm đã cắm | Có cách phát hiện/khởi tạo registry, không phụ thuộc một callback đã qua |
| Rút lúc giữ | Giữ trục và action rồi ngắt | Không kẹt ý định; không tự xác nhận hành động do thả giả |
| Nối lại lúc giữ | Giữ nút trong khi bật/nối lại | Chờ trung tính; không tự tiếp tục |
| Tái sử dụng địa chỉ | A rút, B vào cùng slot | Callback A không xóa hoặc điều khiển B |
| Mất thiết bị không hoạt động | P1 đang dùng desktop, rút tay cầm phụ | P1 không bị hủy nhầm hoặc mất điểm |
| Đổi khi có lệnh chờ | Nhấn action rồi đổi trước tick | Chính sách hủy/giữ được thực thi một lần và có dấu vết |
| Bản chụp trùng/cũ | Gửi lại cùng seq, hoặc seq giảm | Không nhân đôi cạnh hoặc tiến độ |
| Cấu hình không hỗ trợ | Không có mapping đã kiểm chứng | Không đọc sai chỉ số, không báo “sẵn sàng” giả |
| Mất focus rồi trả input cũ | Đưa cửa sổ ra nền trong khi giữ | Quyền cũ vô hiệu; yêu cầu bàn giao lại |
| Đóng phiên | Đóng rồi callback thiết bị đến | Không sửa game hoặc phát rung/âm thanh của phiên đã đóng |

Cần thử cả thiết bị vật lý, kết nối không dây và điều kiện pin yếu nếu sản phẩm hỗ trợ chúng. Bản chụp giả lập kiểm tra được state machine nhưng không đo được độ trễ driver, thứ tự thông báo trên hệ điều hành, cách một tay cầm được công bố hay lỗi của layout đặc biệt. Ghi rõ lớp đã thử và lớp chưa thử; không dùng hàng nghìn assertion trong mô hình để thay cho một ca phần cứng chưa chạy.

Một trình tự triển khai có ích là: xác nhận core bằng dấu vết xác định → adapter với input giả → phần cứng thật theo ma trận → chơi thử khả năng hiểu thông báo và tiếp tục. Mỗi tầng có điều kiện đạt riêng.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gán P1 bằng slot cố định hoặc tên sản phẩm | Slot có thể được dùng lại; nhãn sản phẩm trùng khiến callback A tác động B hoặc giao diện nhận sai người | Giữ seat riêng, cấp thế hệ cho kết nối đã quan sát và yêu cầu xác nhận gán; không dùng nhãn làm bằng chứng tài khoản |
| Dùng nguồn phát tín hiệu gần nhất làm chủ gameplay | Nhiễu trục hoặc chuột dịch nhẹ tự cướp quyền và làm biểu tượng đổi liên tục | Tách nguồn glyph khỏi quyền gán; chỉ bàn giao theo chính sách hoạt động có ý nghĩa hoặc lựa chọn công khai |
| Chờ sự kiện thả sau khi thiết bị mất | Callback thả có thể không tới; ý định chuyển động hoặc tích lực bị giữ vô hạn | Hủy đóng góp của đúng handle ngay ở đường mất thiết bị, đặt ý định về 0 và kết thúc interaction với lý do riêng |
| Biến mọi thao tác clear thành release bình thường | Luật xác nhận khi thả có thể giao kiện, bắn vật ảo hoặc chốt kéo chỉ vì cáp bị rút | Truyền lý do hủy tới interaction; loại callback release của lease cũ trước khi xử lý luật |
| Tự tiếp tục khi nối lại và đang giữ nút | Nút bật tay cầm hoặc xác nhận menu xuyên vào gameplay | Chờ tập điều khiển liên quan về trung tính, tiêu thụ cạnh resume ở bàn giao rồi mới mở input gameplay |
| Xóa mọi input khi một thiết bị phụ biến mất | P2 hoặc desktop đang hợp lệ bị mất điều khiển do lỗi của nguồn không sở hữu nó | Đối chiếu handle/thế hệ và bảng gán, chỉ hủy phần đóng góp bị mất; kiểm tra ngắt thiết bị không active giữ nguyên binding hiện tại |
| Sửa điểm hoặc vị trí trực tiếp từ callback kết nối | Vòng đời thiết bị bị trộn với kết quả gameplay; reconnect có thể mất hoặc cấp thêm tiến độ | Để callback đổi registry/quyền/chế độ theo chính sách; chỉ tick luật chốt kết quả và giữ điểm đã xác nhận qua bàn giao |
| Khi hàng chờ đầy, tiếp tục gửi bằng lease cũ hoặc chỉ tăng dung lượng | Mẫu cũ tiếp tục xuyên qua trạng thái phục hồi, hoặc bộ nhớ lớn chỉ che việc tiêu thụ đang kẹt | Hủy batch chưa chốt theo chính sách, cấp lease mới, đưa axis về 0 và hiện handshake; adapter lấy binding mới và đo lại tốc độ nhận/tiêu thụ |

## Bài thực hành

### Bài 1. Theo dõi một địa chỉ được dùng lại

P1 dùng tay cầm A ở `pad:0`, thế hệ 4, lease 12. Trục đang 1 và có một lệnh giao kiện chưa tick. Trạng thái game là `x=1,6`, điểm 0. Theo thứ tự:

1. Nhận ngắt A với handle thế hệ 4.
2. Nhận kết nối B cũng ở `pad:0`, được cấp thế hệ 5.
3. Người chơi chọn B, nhận lease 13.
4. Callback mẫu của A mang thế hệ 4, lease 12, trục 1 và action đang nhấn tới muộn.
5. B gửi mẫu trung tính rồi một mẫu `resume=true`, action thả và trục 0.

Lập bảng active handle, stage, axis và số lệnh chờ sau mỗi bước. Vị trí và điểm có được đổi không? Một sự kiện ngắt A trùng ở sau bước 5 có được xóa B không?

### Bài 2. Tách hủy khỏi thả

Một cung đồ chơi trong game bắt đầu tích lực khi `Charge` được nhấn và phóng một mũi tên ảo khi người chơi thả. Trước sự cố, action được giữ bởi tay cầm đã gán, thời gian tích lực 0,7 giây. So sánh hai đường:

- Người chơi thả nút trong cùng kết nối, cùng lease hợp lệ.
- Tay cầm mất kết nối trong khi nút vẫn giữ.

Viết hợp đồng kết thúc interaction gồm lý do, có phóng hay không, số liệu tích lực và điều kiện khởi động lượt mới. Nêu cách xử lý khi một callback thả của lease cũ đến sau khi người chơi đã đổi sang bàn phím.

### Bài 3. Thiết bị phụ và đổi nguồn có chủ đích

P1 đang chơi bằng nguồn desktop, lease 20. Một tay cầm phụ đã kết nối nhưng chưa được gán. Game ở `x=2,4`, điểm 1, kiện đã giao. Thực hiện:

1. Tay cầm phụ báo trục `0,04` trong ba mẫu liên tiếp.
2. Tay cầm phụ ngắt kết nối.
3. Một tay cầm mới được kết nối và người chơi chủ động chọn nó.
4. Nó gửi `x=0`, `action=true`, `resume=false`; sau đó gửi mẫu trung tính; cuối cùng nhấn `resume` khi action thả.

Nêu lần nào làm pause P1, lần nào đổi bộ biểu tượng theo chính sách khóa theo thiết bị đã chọn, và liệu điểm có tăng/xóa không. Đề xuất ít nhất ba điều kiện kiểm tra có thể tự động hóa mà không cần phần cứng.

### Bài 4. Hàng chờ đầy trước lần giao đầu tiên

Đây là ca độc lập. P1 đang ready bằng tay cầm A, kết nối generation 1, lease ký hiệu **L**. Game ở `x≈2,4`, điểm 0 và chưa giao kiện. Hàng chờ đã có **4 lệnh giao chưa được tick chấp nhận**, số thứ tự cuối là 11 và mẫu trước có action thả. Cấu hình vẫn `MAX_QUEUE=4`, `DEAD_ZONE=0.15`; mọi tick dưới đây có `dt=0.1` giây. L' là lease mới sau overflow, L'' là lease mới sau suspend; không đoán giá trị số của chúng.

Thực hiện đúng thứ tự, mỗi mẫu có resume=false nếu không ghi khác:

1. Nhận mẫu `(L, seq=12, x=0, action=true)`.
2. Gọi tick trong trạng thái vừa nhận được.
3. Callback cũ `(L, seq=100, x=1, action=true)` tới muộn.
4. Nguồn lấy L', gửi seq=0 với x=0, action=false, resume=true.
5. Nguồn gửi seq=1 trung tính hoàn toàn.
6. Nguồn gửi seq=2 với x=0, action=false, resume=true.
7. Nguồn gửi seq=3 với x=0, action=true. Ngay sau đó nhận thêm mẫu **cùng seq=3**, x=-1, action=false.
8. Gọi tick.
9. Cùng L', gửi seq=4 trung tính rồi seq=5 với action=true; gọi tick lần nữa.
10. Gọi `suspend("menu-open")`, nhận L''; callback `(L', seq=6, x=1, action=true)` tới sau đó.
11. Cùng L'', gửi seq=0 trung tính, seq=1 với resume=true, seq=2 với action=true; gọi tick.
12. Đóng seat hai lần; sau đó một callback sample của L'' tới.

Lập bảng lease hiện hành, stage, paused, axis, pending và điểm sau từng bước. Ghi kết quả trả về của mẫu/tick quan trọng. Vì sao bốn lệnh ban đầu không làm tăng điểm? Mẫu seq=100 có thắng được việc lease đã hết hiệu lực không? Đề xuất bốn kiểm tra hồi quy, trong đó có giữ action liên tục khi hàng chờ đã đầy.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau ngắt A: không còn active, stage `unassigned`, axis 0, pending 0, game vẫn `x=1,6`, điểm 0. Kết nối B chưa tự gán nên vẫn như vậy. Sau chọn B: active `pad:0/generation=5/lease=13`, stage `neutral`, axis/pending bằng 0. Callback của A bị từ chối trước khi xử lý tín hiệu; không đổi dữ kiện. Mẫu trung tính của B đưa sang `resume`; mẫu xác nhận đưa sang `ready`, axis vẫn 0 và không có lệnh giao. Sự kiện ngắt A trùng không khớp thế hệ hiện tại nên không xóa B. Không có tick hợp lệ nhận trục mới hoặc cạnh action nên vị trí/điểm không đổi.

| Sau bước | Active / stage | axis | pending | Vì sao |
| --- | --- | --- | --- | --- |
| 1 | Không còn / unassigned | 0 | 0 | Đúng handle bị mất; hủy ý định chưa tick |
| 2 | Không còn / unassigned | 0 | 0 | B hiện diện nhưng chưa được chọn |
| 3 | B, generation 5, lease 13 / neutral | 0 | 0 | Bắt đầu bàn giao mới |
| 4 | B, generation 5, lease 13 / neutral | 0 | 0 | A không khớp quyền hiện tại |
| 5, sau mẫu trung tính | B, generation 5, lease 13 / resume | 0 | 0 | Chờ cạnh tiếp tục |
| 5, sau mẫu xác nhận | B, generation 5, lease 13 / ready | 0 | 0 | Mở cổng nhưng không giao kiện |
| Ngắt A trùng tới sau | B, generation 5, lease 13 / ready | 0 | 0 | Registry hiện giữ B, không còn thế hệ A |

**Bài 2.** Thả thật kết thúc với `released`, có thể phóng theo luật nếu interaction còn thuộc cùng lease và mọi điều kiện phóng được đáp ứng; thời gian 0,7 giây là dữ kiện để tính kết quả đã chốt. Mất kết nối kết thúc với `cancelled/device-lost`, không phóng và xóa trạng thái tích lực đang chờ; có thể ghi lại 0,7 giây để chẩn đoán nhưng không giữ một interaction lơ lửng chờ release. Lượt mới chỉ bắt đầu sau quy trình bàn giao và một cạnh nhấn hợp lệ mới. Callback thả của lease cũ bị loại; nó không có quyền phóng interaction mới của bàn phím. Nếu thiết kế cố ý cho phép tích lực xuyên đổi thiết bị, đó là một hợp đồng khác cần ID interaction độc lập và xác nhận rõ, không suy ra từ việc nối lại.

**Bài 3.** Nhiễu của nguồn phụ không giành quyền và không đổi glyph theo chính sách khóa. Ngắt nguồn phụ cũng không pause desktop vì nó không sở hữu input của P1. Chọn tay cầm mới mới pause P1 và đổi bộ hướng dẫn đã chọn; stage chờ trung tính. Mẫu action giữ chưa mở cổng. Mẫu trung tính chuyển sang chờ xác nhận; mẫu resume mở cổng mà không giao thêm kiện. Điểm vẫn 1 trong toàn bộ chuỗi. Có thể tự động kiểm tra: ngắt handle không active giữ nguyên binding/paused; callback lease desktop sau đổi bị từ chối; action giữ không đưa stage sang ready; resume không thêm lệnh gameplay; game snapshot giữ nguyên điểm và cờ delivered.

**Bài 4.** Overflow là một lần hủy quyền input, không phải giao kiện thành công. Trong bảng dưới, vị trí vẫn x≈2,4 ở mọi hàng; không bước nào nhận trục hợp lệ khác 0 trong stage ready trước tick. Mẫu seq=100 cũ bị chặn bằng lease trước khi xét số thứ tự.

| Sau bước | Lease / stage | paused | axis | pending | Điểm | Kết quả và lý do |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | L' / neutral | true | 0 | 0 | 0 | rearmed-overflow; cạnh thứ năm vượt dung lượng, xóa cả batch chưa chốt và cấp quyền mới |
| 2 | L' / neutral | true | 0 | 0 | 0 | tick trả []; đang pause nên không di chuyển hoặc giao |
| 3 | L' / neutral | true | 0 | 0 | 0 | ignored-binding; seq lớn không làm sống lại L |
| 4 | L' / neutral | true | 0 | 0 | 0 | waiting; đang giữ resume nên chưa từng có mẫu trung tính hoàn toàn |
| 5 | L' / resume | true | 0 | 0 | 0 | waiting; đã quan sát trung tính, chờ cạnh resume mới |
| 6 | L' / ready | false | 0 | 0 | 0 | ready; resume chỉ mở cổng, không tạo deliver |
| 7 | L' / ready | false | 0 | 1 | 0 | Mẫu đầu accepted; mẫu trùng ignored-sequence, không đổi axis hoặc previous |
| 8 | L' / ready | false | 0 | 0 | 1 | tick trả ["delivered"]; giao lần đầu tại x≥2 |
| 9 | L' / ready | false | 0 | 0 | 1 | tick trả ["already-delivered"]; cạnh mới không tạo phần thưởng mới |
| 10 | L'' / neutral | true | 0 | 0 | 1 | suspend cấp quyền mới; callback L' trả ignored-binding; điểm đã chốt giữ nguyên |
| 11 | L'' / ready | false | 0 | 0 | 1 | handshake không giao; tick sau cạnh action vẫn trả ["already-delivered"] |
| 12 | Không còn / unassigned | true | 0 | 0 | 1 | close lặp an toàn; sample sau đóng ném seat-closed, không mở lại phiên |

Bốn lệnh ban đầu mới là ý định trong queue, chưa có tick hợp lệ chấp nhận. Chính sách overflow của mẫu chủ động hủy chúng và bắt bàn giao lại; nếu giao diện đã báo “đã nhận điểm” trước tick, lỗi nằm ở giao diện dự đoán quá sớm, không được sửa bằng cách cấp bù bốn lần.

Bốn ca hồi quy cụ thể:

- Khi queue có 4 lệnh nhưng previous.action=true, một mẫu vẫn giữ action=true không tạo cạnh thứ năm; pending giữ 4 và lease không đổi. Chỉ sau một mẫu thả rồi nhấn mới mới chạm nhánh overflow.
- Khi queue có 4 lệnh và action trước đã thả, cạnh nhấn mới phải trả rearmed-overflow, tăng lease, xóa queue, axis=0 và paused=true cùng một lần xử lý.
- Với lease cũ dù seq=100, không thay đổi stage/seq của quyền mới. Sau đó L' vẫn được bắt đầu seq=0 vì không gian seq thuộc lease, không thuộc toàn bộ đời thiết bị.
- Đã giao một lần, thực hiện overflow, suspend hoặc một vòng handshake khác không xóa delivered/score; mọi deliver tiếp theo chỉ trả already-delivered. Chạy riêng ca chưa giao để xác nhận pause không tự cấp điểm.

</details>

## Câu hỏi tự kiểm tra

Thử trả lời sáu câu sau mà không nhìn mã; các câu này kiểm tra khái niệm, không thay thế bảng dấu vết của Bài thực hành:

1. Tại sao địa chỉ slot và tên sản phẩm không đủ để xác nhận ai đang điều khiển P1?
2. Vì sao một hệ thống đã xóa trục về 0 vẫn có thể gây hành động ngoài ý muốn lúc rút thiết bị?
3. Vì sao sau `suspend()` một callback cùng thiết bị nhưng lease cũ vẫn cần bị loại?
4. Trong game trực tuyến, tại sao mất thiết bị cục bộ không tự cho phép máy khách dừng đồng hồ trận đấu của mọi người?
5. Vì sao cần cả generation, lease và seq thay vì chỉ tăng một bộ đếm seq cho mọi callback?
6. Một lần polling không thấy gamepad có đủ để thông báo “bạn đã rút cáp” không? Nêu cách phản hồi khi nguyên nhân chưa được xác định.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Slot có thể được dùng lại và tên sản phẩm có thể trùng; người chơi/seat là một danh tính và quyền gán riêng. Cần sự kiện vòng đời cùng xác nhận thích hợp, không chỉ so một nhãn.
2. Nếu tầng interaction coi việc clear nút là thả thật, nó có thể phóng hoặc xác nhận thao tác đang tích lực. Phải truyền lý do hủy và kết thúc đúng interaction, không chỉ sửa giá trị vector.
3. Cùng phần cứng không có nghĩa cùng quyền sử dụng theo thời gian. Lease mới cắt những mẫu đã thu trước mất focus/đổi ngữ cảnh; nếu không, mẫu cũ có thể xuyên qua handshake.
4. Đồng hồ trận đấu và quyền pause có thể thuộc máy chủ hoặc quy tắc chung. Máy khách chỉ có thể vô hiệu hóa đầu vào cục bộ và báo trạng thái; quyết định tạm dừng cả trận cần hợp đồng mạng, không suy từ callback thiết bị.
5. Generation xác định kết nối được quan sát ở một slot; lease xác định một lần trao quyền trong kết nối đó; seq chỉ sắp các mẫu trong cùng lease. Một seq rất lớn của quyền đã mất không được có tác dụng. Nếu chỉ dùng seq, callback cũ có thể bị nhận sau đổi nguồn hoặc ngăn nguồn mới bắt đầu lại.
6. Không. Có thể do API không hỗ trợ, quyền/chính sách tài liệu, thiết bị chưa được công bố hoặc một lần đọc không dùng được. Hiện trạng thái mà ứng dụng biết như “chưa đọc được tay cầm”, giữ đường điều khiển thay thế và thực hiện đối soát/khởi tạo theo API; chỉ khẳng định nguyên nhân khi có bằng chứng phù hợp.

</details>

## Checklist nghiệm thu kết nối và bàn giao thiết bị

- [ ] Tách seat, handle kết nối và lease; không dùng slot hoặc nhãn sản phẩm làm tài khoản.
- [ ] Kết nối mới chỉ vào danh sách có thể chọn; không giành input hoặc tự tăng điểm.
- [ ] Ngắt đúng handle đang active đưa axis/queue về trạng thái an toàn và giữ kết quả game đã chốt.
- [ ] Ngắt handle cũ khi slot đã dùng lại không xóa hoặc điều khiển kết nối mới.
- [ ] Callback đúng thiết bị nhưng sai lease bị loại trước khi xử lý seq hoặc hành động.
- [ ] Nối lại lúc giữ nút phải qua trung tính và cạnh resume riêng; resume không lọt thành deliver.
- [ ] Seq trùng/giảm không đổi axis, previous hoặc số lệnh đã xếp trong quyền hiện tại.
- [ ] Overflow có nhánh phục hồi hữu hạn: hủy batch chưa chốt, cấp lease mới và hiển thị bước tiếp tục.
- [ ] Hủy interaction có lý do riêng; rút cáp không bị biến thành thả để xác nhận.
- [ ] Mất nguồn phụ không hủy nguồn hợp lệ của người chơi khác; glyph và quyền gameplay có chính sách riêng.
- [ ] Close lặp an toàn, callback cũ sau đóng không đổi luật; ghi rõ ca mô phỏng và ca API/phần cứng thật còn phải thử.

## Ghi nhớ

Điểm cần giữ là **hiện diện không phải quyền điều khiển, hủy không phải thả, nối lại không phải tiếp tục**. Khi ba khác biệt này được biểu diễn trong trạng thái và dấu vết, việc thử một tay cầm mới hoặc chuyển sang bàn phím không còn phụ thuộc vào may mắn của thứ tự callback.

## Tài liệu tham khảo

Các API và liên kết được đối chiếu khi soạn bài; nhánh `stable` và trang trình duyệt có thể cập nhật. Khi triển khai, chốt phiên bản engine/package và thử trên tổ hợp hệ điều hành–thiết bị thực mà sản phẩm cam kết hỗ trợ. State machine, ngưỡng 0,15, lease và luật giao kiện là thiết kế riêng của ví dụ.

- [MDN — Using the Gamepad API](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad_API/Using_the_Gamepad_API): tra phát hiện thiết bị, polling bản chụp mới, ý nghĩa `index`/`id` và mapping trước khi viết adapter trình duyệt.
- [MDN — Window: gamepaddisconnected event](https://developer.mozilla.org/en-US/docs/Web/API/Window/gamepaddisconnected_event): tra thông báo ngắt kết nối và giới hạn liên quan tới Permissions Policy; không suy mọi trạng thái không đọc được thành rút cáp.
- [MDN — Element: pointercancel event](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event): tra các trường hợp kết thúc luồng pointer bằng hủy; dùng để giữ ranh giới hủy và thả trong thao tác kéo.
- [Godot Engine — Input](https://docs.godotengine.org/en/stable/classes/class_input.html): tra `joy_connection_changed`, danh sách tay cầm và action tổng hợp khi tích hợp registry và quyền gán của game.
- [Unity Input System 1.11 — Devices](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Devices.html): tra vòng đời, thay đổi, reset và thiết bị ngắt/nối lại.
- [Unity Input System 1.11 — User Management](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/UserManagement.html): tra lớp user và quan hệ gán thiết bị, không dùng con trỏ thiết bị hiện tại làm danh tính tài khoản.
