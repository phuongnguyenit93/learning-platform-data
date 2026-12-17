# Hỗ trợ nhiều thiết bị và nhiều người chơi cục bộ

> **Trọng tâm bài học:** quản lý người tham gia và quyền đọc từng nguồn để hai người cùng máy không điều khiển lẫn nhân vật, menu hoặc tiến độ. **Nguyên tắc cốt lõi:** giữ ghế ổn định, vô hiệu handle của lần nối cũ và chỉ ghép nguồn thay thế sau xác nhận; một chỉ số mảng được tái sử dụng không chứng minh ai được lấy lại quyền.

## Mục tiêu học tập

- Tách danh tính người chơi cục bộ, nhân vật và lần kết nối thiết bị.
- Thiết kế quy tắc tham gia, rời sảnh, mất thiết bị và ghép lại có xác nhận.
- Định tuyến bàn phím chia vùng và các tay cầm vào cùng hợp đồng hành động mà không làm hai người điều khiển lẫn nhau.
- Giữ nguyên tiến độ và số ghế khi thứ tự kết nối thay đổi.
- Kiểm chứng trường hợp giữ nút khi tham gia, mất tiêu điểm và input đến từ thiết bị đã bị thay thế.

## 1. Bắt đầu bằng quan hệ sở hữu, không bằng số bộ điều khiển

“Có hai tay cầm” chưa trả lời ai điều khiển ai. Trong một game cùng máy, vẫn cần một lớp quản lý người tham gia: nhận yêu cầu Join, cấp chỗ, ghép nguồn đầu vào, rồi tạo hoặc nối tới nhân vật. Lớp này khác lớp đọc nút và cũng khác luật xử lý hành động của nhân vật.

Ví dụ hai người ngồi cùng màn hình điều khiển hai xe giao thư. Người thứ nhất dùng nửa trái bàn phím; người thứ hai dùng tay cầm. Hai nguồn có cách lấy mẫu khác nhau, nhưng mô phỏng chỉ cần nhận hai lệnh có chủ sở hữu:

| Lệnh đã chuẩn hóa | Chủ sở hữu | Ý nghĩa |
| :--- | :--- | :--- |
| Di chuyển sang phải | P1 | Xe thứ nhất tiến một bước nếu luật cho phép |
| Tương tác vừa được nhấn | P2 | Xe thứ hai thử giao kiện |
| Nguồn điều khiển không còn khả dụng | P2 | Thực hiện chính sách mất thiết bị, không tự coi là rời trận |

Một action tên chung như `Move` không đủ phân biệt hai người. Cần thêm ngữ cảnh người chơi hoặc một instance action riêng đã lọc thiết bị. Nếu mọi nhân vật cùng đọc một biến toàn cục `moveAxis`, cả hai có thể chạy theo thiết bị được lấy mẫu sau cùng.

### Những danh tính không được dùng thay thế nhau

| Dữ kiện | Vòng đời và trách nhiệm | Không nên suy ra |
| :--- | :--- | :--- |
| `playerId`, ví dụ P2 | Ghế người chơi trong phiên hiện tại | Số tay cầm đang cắm |
| `avatarId` | Nhân vật mà người đó được điều khiển | Danh tính tài khoản ngoài game |
| Handle lần kết nối, ví dụ `pad:0:g2` | Một lần thiết bị được bộ đọc công nhận | Người sở hữu vật lý hoặc tài khoản |
| Chỉ số thiết bị do nền tảng cấp | Tìm dữ liệu trong API tương ứng | Quyền khôi phục một ghế |
| Bộ binding/control scheme | Diễn giải nút và trục thành hành động | Người chơi đã sẵn sàng vào trận |
| Vùng hiển thị và camera | Người đó nhìn phần nào | Thiết bị nào được phát lệnh cho họ |

Một người có thể dùng bàn phím và chuột như một tập thiết bị. Hai người có thể chia một bàn phím. Quan hệ tổng quát là **người chơi sở hữu một tập quyền đọc nguồn đầu vào**, không phải “mỗi số thứ tự thiết bị là một người”.

Trong nguyên mẫu nhỏ, chọn một handle logic cho mỗi người giúp kiểm tra rõ ràng. Khi mở rộng thành bàn phím cộng chuột, cần ghép hai nguồn vào cùng người có chủ đích; không để di chuột tự giành quyền từ người khác. Tài khoản và khách cục bộ cũng cần chính sách riêng; không suy tài khoản từ tên tay cầm.

### Bất biến nên viết trước

1. Một nguồn độc quyền không đồng thời thuộc hai người.
2. Mọi hành động gameplay được nhận đều xác định được ghế và phiên.
3. Mất thiết bị không làm đổi `playerId`, điểm hoặc nhân vật của người khác.
4. Lệnh từ lần kết nối cũ không áp dụng sau khi ghép lại.
5. Nút dùng để tham gia/ghép lại không đồng thời thực hiện hành động trong trận.
6. Những nguồn được chia sẻ phải có luật phân vùng; chia sẻ không phải mọi action nhận mọi nút.

Đây là các hợp đồng do thiết kế sản phẩm chọn, không phải cơ chế tự có của mọi API.

## 2. Thiết kế vòng đời từ sảnh tới ghép lại

### Kết nối, tham gia và sẵn sàng là ba mốc khác nhau

Một tay cầm vừa xuất hiện có thể đang nằm trên bàn hoặc nút còn bị giữ. Đừng tạo người chơi chỉ vì có thông báo cắm thiết bị. Một đường đi rõ hơn là:

1. Nhận diện nguồn khả dụng.
2. Chờ nguồn về trung tính theo ngưỡng đã chọn.
3. Nhận cạnh Join mới.
4. Kiểm tra sảnh cho tham gia và còn ghế.
5. Ghép quyền nguồn với ghế.
6. Bỏ mẫu Join khỏi luồng gameplay.
7. Chờ thả lại trước khi nhận hành động.
8. Bắt đầu khi điều kiện sẵn sàng của trận đạt.

Trung tính của bàn phím là không giữ các phím thuộc sơ đồ điều khiển. Với tay cầm, cần có ngưỡng cho cần/triggers thay vì yêu cầu số thực đúng bằng 0. Cạnh Join là chuyển từ chưa nhấn sang nhấn, không phải mọi mẫu polling có `pressed=true`.

```mermaid
flowchart TD
    A["Nguồn được phát hiện"] --> B["Chờ trung tính"]
    B --> C["Nhận cạnh Join mới"]
    C --> D{"Sảnh cho tham gia và còn ghế?"}
    D -->|Không| E["Thông báo, không đổi quyền"]
    D -->|Có| F["Ghép handle với playerId"]
    F --> G["Tiêu thụ Join và chờ thả"]
    G --> H["Định tuyến hành động trong trận"]
    H --> I{"Nguồn mất kết nối?"}
    I -->|Không| H
    I -->|Có| J["Hủy đầu vào, giữ ghế và tiến độ"]
    J --> K["Chọn ghế và nguồn thay thế có xác nhận"]
    K --> B
```

Sơ đồ mô tả hợp đồng. UI ghép lại có thể cần nhiều bước hơn để người dùng thấy rõ nguồn đang được gán cho ghế nào.

### Chọn chính sách khi mất thiết bị

| Chính sách | Phù hợp khi | Giá phải trả |
| :--- | :--- | :--- |
| Dừng toàn trận, mở bảng ghép lại | Game hợp tác, mỗi người giữ vai trò thiết yếu | Người còn thiết bị cũng phải chờ |
| Chỉ khóa nhân vật mất điều khiển | Màn cho phép tiếp tục an toàn | Cần quy định va chạm, sát thương, vị trí người bị khóa |
| Chuyển thành AI/điều khiển thay thế | Có thiết kế và phản hồi rõ cho việc chuyển quyền | Cần xử lý trạng thái AI và quyền trở lại |

Không có chính sách luôn đúng. Mẫu dưới chọn dừng toàn trận: không chạy tick luật khi có người thiếu nguồn. Điều này khác với chỉ đặt `axis=0` nhưng vẫn để đồng hồ thua và vật lý trôi.

Mất pin và chủ động Leave là hai sự kiện khác nhau. Mất pin giữ ghế/tiến độ; xác nhận rời sảnh giải phóng ghế. Với trận đang chạy, cần quy trình rời riêng. Đừng biến thông báo ngắt thành tự động xóa nhân vật.

### Ghép lại là một thao tác có ý nghĩa

Nếu hai người cùng mất nguồn, “bộ điều khiển đầu tiên được phát hiện” không cho biết ai muốn lấy lại P1. Có thể cho chọn thẻ P1/P2 rồi xác nhận bằng nguồn đang cầm. Hiển thị nhãn ghế, biểu tượng nguồn và trạng thái chờ thả.

Nguồn đang thuộc P1 không được tự chiếm P2. Đổi chéo cần giao dịch riêng: xác nhận, hủy input cũ, kiểm tra nguồn còn khả dụng rồi đổi cả ánh xạ. Không đổi nửa chừng khiến hai người cùng điều khiển một ghế.

Một tài khoản nền tảng có thể có yêu cầu xác nhận khác với khách cục bộ. Việc khôi phục tài khoản và quyền lưu ngoài phạm vi mẫu này.

## 3. Đọc nhiều loại thiết bị mà không đánh mất người sở hữu

### Bàn phím chia vùng

Một cấu hình minh họa:

| Nguồn logic | Trái/phải | Tương tác | Join |
| :--- | :--- | :--- | :--- |
| `kb:left` | A / D | F | G |
| `kb:right` | Mũi tên trái / phải | Enter | NumpadEnter hoặc phím khác đã thử |

Cần cho đổi binding và thử đúng bàn phím đích; không mặc định mọi tổ hợp giữ đồng thời đều được phần cứng nhận. Cho P1 giữ di chuyển/tương tác trong khi P2 cũng làm như vậy, ghi tổ hợp mất tín hiệu để đổi layout hoặc thiết bị.

`KeyboardEvent.code` mô tả vị trí phím, khác ký tự theo layout. Chọn `code` hay `key` ảnh hưởng gợi ý và đổi phím; không hiển thị theo một layout nhưng xử lý như layout khác. Xem [MDN — KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code).

Hai bàn phím USB trên trình duyệt thông thường không tự thành hai nguồn riêng qua `KeyboardEvent`. Chia vùng ở đây chia **tập phím**, không xác định ai đang đặt tay trên bàn phím nào. Nếu cần phân biệt bàn phím vật lý, phải đánh giá API và quyền của nền tảng cụ thể.

Đừng dùng biến `keyboardOwner` đổi theo phím cuối để phân chia bàn phím. Cùng lúc có thể có ý định cả hai người; bộ đọc nên duy trì hai snapshot logic.

### Nhiều tay cầm

Đọc danh sách thiết bị không được biến thành dồn lại số ghế. `navigator.getGamepads()` có thể chứa `null` ở vị trí tay cầm đã rút; phải kiểm tra từng phần tử, không lấy `length` làm số người. [MDN — Navigator.getGamepads()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getGamepads).

Đặc tả Gamepad cho phép tái sử dụng chỉ số đã trống cho lần nối sau. Do đó `index=0` là vị trí tra nguồn hiện tại, không chứng minh quyền lấy lại P1. Adapter nên tạo handle mới cho mỗi lần nối quan sát được, lưu thế hệ và hủy handle cũ khi ngắt. Sau khoảng không quan sát được kết nối, đối soát; nếu không chắc quan hệ cũ còn đúng, yêu cầu ghép lại thay vì đoán. [W3C — Gamepad, thuộc tính index](https://w3c.github.io/gamepad/#dom-gamepad-index).

| Mốc | Index nền tảng | Handle ứng dụng | Quyền |
| :--- | :--- | :--- | :--- |
| Kết nối đầu được quan sát | 0 | `pad:0:g1` | Sau Join thuộc P2 |
| Ngắt | Vị trí trống | g1 bị vô hiệu | P2 giữ ghế nhưng chờ |
| Nối nguồn sau | 0 | `pad:0:g2` | Chưa thuộc ai |
| Chọn P2 và xác nhận | 0 | `pad:0:g2` | P2 có binding mới |

Tên thiết bị là nhãn hữu ích, không thay xác nhận người dùng; hai tay cầm cùng loại có thể giống tên. Một số môi trường cần tương tác người dùng hoặc có giới hạn quyền trước khi công khai dữ liệu. Màn “chưa thấy tay cầm” nên phân biệt chưa tương tác, không được phép và ngắt thật, khi có bằng chứng tương ứng.

Chỉ áp mapping nút chuẩn khi thiết bị/API xác nhận hỗ trợ. Với nguồn chưa biết, cần cấu hình hoặc thông báo, không đoán nút số 0 luôn có cùng chức năng.

### Chuột và cảm ứng

Một con trỏ dùng chung có thể điều khiển menu phòng nhưng không mặc định là hai con trỏ độc lập. Nếu hai menu riêng cùng đọc một tọa độ và nút nhấp, cả hai có thể đổi lựa chọn.

Với màn cảm ứng chia vùng, chọn người sở hữu lúc chạm bắt đầu, giữ đến khi kết thúc/hủy. Không đổi người vì ngón tay qua đường giữa. ID lần chạm thuộc tiếp xúc đang sống, không phải danh tính bền của người. Khi mất focus/cancel, bỏ ý định giữ của đúng lần chạm; không tự phát “thả để thực hiện” nếu cần lần thả chủ đích.

### Tổng hợp nguồn trong từng ghế

Nếu P1 có cả bàn phím và tay cầm, cần biết đó là chủ ý hay pairing sai. Nếu chủ ý:

- Button có thể OR giữa nguồn nhưng cạnh phát từ trạng thái tổng hợp.
- Axis có thể lấy nguồn ưu tiên hoặc độ lớn lớn nhất; không cộng bừa làm tốc độ gấp đôi.
- Bỏ một nguồn cần tính lại từ nguồn còn sống, không xóa mọi ý định của ghế.
- Đổi control scheme chỉ đổi gợi ý nút, không đổi người.
- Nguồn dự phòng đang giữ nút không được âm thầm kích hoạt ngay khi nguồn chính mất.

Mẫu tiếp theo giới hạn mỗi người **một nguồn logic** để làm rõ quyền. Thêm nhiều nguồn cho một người là thay tầng tổng hợp, không sửa luật giao kiện.

## 4. Sản phẩm mẫu: hai xe, hai quyền điều khiển

### Hợp đồng “Hai kiện về trạm”

Đây là mô phỏng Node, không phải game đã nhận phần cứng thật.

- Tối đa hai ghế P1/P2; một nguồn logic chỉ thuộc một ghế.
- Hai xe trên hai làn riêng, miền `x=0..4`; không tranh chấp va chạm.
- Mỗi tick, trục có độ lớn từ 0,5 đi một ô theo dấu; nhỏ hơn thì đứng.
- Đến ô 2 lấy kiện riêng; một cạnh act ở ô 4 khi mang kiện mới giao được.
- Hai xe giao xong thì kết thúc; không thêm điểm sau kết thúc.
- Kết nối chưa tạo người: cần trung tính rồi cạnh Join mới.
- Sau Join, bắt đầu, mất focus và ghép lại đều chờ trung tính trước hành động.
- Có người thiếu nguồn thì dừng tick toàn trận, giữ vị trí/kiện/ID.
- Ghép lại là lời gọi UI đã xác nhận. Nguồn cũ hoặc nguồn đang có chủ không được nhận quyền mới.
- Chỉ Leave ở sảnh. Chơi lại bằng đóng phòng rồi tạo instance mới.

Ngưỡng trung tính 0,12 và ngưỡng bước 0,5 là dữ kiện của bài, không phải calibration mặc định. Di chuyển theo ô/tick, không phải điều khiển tốc độ analog theo giây.

### Mã hoàn chỉnh

Lưu nguyên khối thành `local-room.mjs`, chạy với Node hiện đại có ES module:

```bash
node local-room.mjs
```

Tệp là đầu ra để người học tự tạo khi thực hành. Mã có kiểm tra tích hợp, không tải package hay dùng mạng.

```js
import assert from "node:assert/strict";

const blank = () => ({ axis: 0, join: false, act: false });
const isNeutral = s => Math.abs(s.axis) <= 0.12 && !s.join && !s.act;
function checkedSample(s) {
  if (!s || Object.keys(s).sort().join(",") !== "act,axis,join" ||
      !Number.isFinite(s.axis) || Math.abs(s.axis) > 1 ||
      typeof s.join !== "boolean" || typeof s.act !== "boolean") {
    throw new TypeError("Cần axis trong [-1,1], join và act dạng boolean");
  }
  return { axis: s.axis, join: s.join, act: s.act };
}

export function createRoom() {
  const devices = new Map();
  const slots = ["P1", "P2"].map(id => ({
    id, status: "empty", token: null, binding: 0,
    x: 0, carrying: false, delivered: false
  }));
  let phase = "lobby", focused = true, tick = 0, teamScore = 0;

  const missing = () => slots.some(p => p.status === "missing");
  const slotOf = token => slots.find(p => p.token === token);
  const clear = d => {
    d.armed = false;
    d.last = blank();
    d.frame = blank();
    d.pendingAct = false;
  };
  const clearAll = () => { for (const d of devices.values()) clear(d); };
  const alive = () => phase !== "closed";
  const bind = (p, d) => {
    p.token = d.token;
    p.status = "active";
    p.binding += 1;
    clear(d); // Cần thả sau cả Join lẫn ghép lại.
  };

  return Object.freeze({
    connect(token, label) {
      if (!alive()) return "closed";
      if (typeof token !== "string" || token.length < 1 || token.length > 80 ||
          typeof label !== "string" || label.length > 80) {
        throw new TypeError("Token/nhãn không hợp lệ");
      }
      // Token là handle của MỘT lần kết nối, không tái dùng trong phiên.
      if (devices.has(token)) return "token-already-seen";
      if (devices.size >= 16) return "device-budget";
      const d = { token, label, connected: true };
      clear(d);
      devices.set(token, d);
      return "connected";
    },

    sample(token, raw) {
      if (!alive()) return { kind: "closed" };
      const d = devices.get(token);
      if (!d?.connected) return { kind: "stale-device" };
      const s = checkedSample(raw); // Kiểm tra trước mọi sửa trạng thái.
      const old = d.last;
      d.last = s;
      const p = slotOf(token);
      if (!focused || (phase === "playing" && missing() && p)) {
        clear(d);
        return { kind: "blocked" };
      }
      if (!d.armed) {
        if (isNeutral(s)) d.armed = true;
        d.frame = blank();
        return { kind: "neutral-gate" };
      }
      const joinEdge = s.join && !old.join;
      const actEdge = s.act && !old.act;
      if (!p) {
        if (!joinEdge) return { kind: "unpaired" };
        if (phase !== "lobby") return { kind: "joining-locked" };
        const empty = slots.find(x => x.status === "empty");
        if (!empty) return { kind: "room-full" };
        bind(empty, d);
        // Mẫu gây Join bị tiêu thụ: không thành lệnh gameplay.
        return { kind: "joined", slot: empty.id };
      }
      d.frame = s;
      if (phase === "playing") d.pendingAct ||= actEdge;
      return { kind: "routed", slot: p.id, binding: p.binding };
    },

    begin() {
      if (phase !== "lobby" || !focused ||
          !slots.every(p => p.status === "active")) return false;
      phase = "playing";
      clearAll();
      return true;
    },

    disconnect(token) {
      if (!alive()) return "closed";
      const d = devices.get(token);
      if (!d?.connected) return "already-absent";
      const p = slotOf(token);
      d.connected = false;
      clear(d);
      if (p) {
        p.token = null;
        p.status = "missing"; // Giữ ID, vị trí và tiến độ, không dồn số ghế.
        clearAll();
      }
      return p ? "player-missing" : "unpaired-removed";
    },

    recover(slotId, token) {
      if (!alive()) return "closed";
      if (!focused || !["lobby", "playing", "finished"].includes(phase)) {
        return "blocked";
      }
      const p = slots.find(x => x.id === slotId);
      const d = devices.get(token);
      if (!p || p.status !== "missing") return "not-missing";
      if (!d?.connected || slotOf(token)) return "device-unavailable";
      if (!d.armed || !isNeutral(d.last)) return "release-controls";
      // Chỉ UI ghép lại đã xác nhận gọi API này, không auto theo index/id.
      bind(p, d);
      clearAll(); // Bỏ mọi lệnh trong thời gian chờ.
      return "recovered";
    },

    leave(slotId) {
      if (!alive() || phase !== "lobby") return false;
      const p = slots.find(x => x.id === slotId);
      if (!p || p.status === "empty") return false;
      if (p.token) clear(devices.get(p.token));
      p.token = null;
      p.status = "empty";
      p.x = 0;
      p.carrying = false;
      p.delivered = false;
      return true;
    },

    setFocused(value) {
      if (typeof value !== "boolean") throw new TypeError("focused là boolean");
      if (!alive() || focused === value) return;
      focused = value;
      clearAll();
    },

    step() {
      if (phase !== "playing" || !focused || missing()) {
        for (const p of slots) {
          if (p.token) clear(devices.get(p.token));
        }
        return { kind: "frozen", events: [] };
      }
      tick += 1;
      const events = [];
      for (const p of slots) {
        const d = devices.get(p.token);
        const act = d.pendingAct;
        d.pendingAct = false; // Một cạnh chỉ tiêu thụ ở một tick.
        if (!d.armed || p.delivered) continue;
        const dx = Math.abs(d.frame.axis) >= 0.5 ? Math.sign(d.frame.axis) : 0;
        p.x = Math.max(0, Math.min(4, p.x + dx));
        if (p.x === 2 && !p.carrying) {
          p.carrying = true;
          events.push({ type: "Picked", player: p.id });
        }
        if (act && p.x === 4 && p.carrying) {
          p.carrying = false;
          p.delivered = true;
          teamScore += 1;
          events.push({ type: "Delivered", player: p.id, teamScore });
        }
      }
      if (teamScore === 2) phase = "finished";
      return { kind: "advanced", events };
    },

    snapshot() {
      return {
        phase, focused, tick, teamScore, waitingForDevice: missing(),
        players: slots.map(p => ({ ...p })),
        devices: [...devices.values()].map(d => ({
          token: d.token, label: d.label, connected: d.connected,
          owner: slotOf(d.token)?.id ?? null, armed: d.armed
        }))
      };
    },

    close() {
      if (!alive()) return;
      clearAll();
      devices.clear();
      for (const p of slots) {
        p.token = null; p.status = "empty";
        p.x = 0; p.carrying = false; p.delivered = false;
      }
      teamScore = 0;
      tick = 0;
      phase = "closed";
    }
  });
}

// Adapter thử bằng dữ liệu: không nhận thiết bị thật hay tạo tệp.
const room = createRoom();
const N = blank();
const send = (token, patch = {}) => room.sample(token, { ...N, ...patch });
assert.equal(room.connect("kb:left", "Bàn phím trái"), "connected");
assert.equal(room.connect("pad:0:g1", "Tay cầm lần nối 1"), "connected");
for (const token of ["kb:left", "pad:0:g1"]) {
  send(token); // Trung tính trước Join.
  const result = send(token, { join: true, act: true });
  assert.equal(result.kind, "joined");
}
assert.equal(room.begin(), true);
for (const token of ["kb:left", "pad:0:g1"]) send(token);
send("kb:left", { axis: 1 });
send("pad:0:g1", { axis: 1 });
room.step();
room.step(); // P1 và P2 cùng lấy kiện tại x=2.
assert.equal(room.snapshot().players[0].carrying, true);

assert.equal(room.disconnect("pad:0:g1"), "player-missing");
const frozenTick = room.snapshot().tick;
send("kb:left", { axis: 1, act: true });
assert.equal(room.step().kind, "frozen");
assert.equal(room.snapshot().tick, frozenTick);
assert.equal(room.connect("pad:0:g2", "Tay cầm mới ở cùng index 0"), "connected");
send("pad:0:g2", { join: true }); // Đang giữ: chưa được ghép lại.
assert.equal(room.recover("P2", "pad:0:g2"), "release-controls");
send("pad:0:g2");
assert.equal(room.recover("P2", "pad:0:g2"), "recovered");
assert.equal(send("pad:0:g1", { act: true }).kind, "stale-device");
for (const token of ["kb:left", "pad:0:g2"]) send(token);
send("kb:left", { axis: 1 });
send("pad:0:g2", { axis: 1 });
room.step();
room.step(); // Đến x=4; không giao chỉ vì lần ghép lại trước đó.
assert.equal(room.snapshot().teamScore, 0);
send("kb:left", { act: true });
send("pad:0:g2", { act: true });
const delivered = room.step();
assert.equal(delivered.events.filter(e => e.type === "Delivered").length, 2);
assert.equal(room.snapshot().phase, "finished");
assert.equal(room.snapshot().teamScore, 2);
assert.equal(room.step().kind, "frozen");
console.log("PASS: hai người giữ đúng ghế, phục hồi thiết bị và giao hai kiện.");
console.log(JSON.stringify(room.snapshot().players, null, 2));
```

Chạy thành công in PASS và hai bản ghi người chơi. Cuối chuỗi mẫu: P1 giữ `binding=1`, P2 có `binding=2`; cả hai ở ô 4, giao xong, điểm 2. Binding tăng mô tả thay quyền nguồn, không tạo người mới hay tăng điểm.

### Đọc dấu vết đầu-cuối

| Mốc | P1 | P2 | Tick/điểm được bảo vệ |
| :--- | :--- | :--- | :--- |
| Join sảnh | `kb:left`, x=0 | `pad:0:g1`, x=0 | Join bị tiêu thụ, chưa có điểm |
| Hai tick di chuyển | x=2, mang kiện | x=2, mang kiện | tick=2, điểm=0 |
| P2 mất nguồn | Giữ ghế/tiến độ | missing, không token | Không chạy tick luật |
| P1 giữ phải/act trong lúc chờ | Ý định bị bỏ | Chờ ghép | Không đi lén hoặc giữ backlog |
| Nguồn mới cùng index còn giữ Join | Không đổi | Chưa được ghép | Cổng trung tính chưa đạt |
| Thả và xác nhận P2 | Input cũ bị xóa | Binding mới, x vẫn 2 | Không tự giao kiện |
| Hai tick tiếp | x=4, mang kiện | x=4, mang kiện | Điểm vẫn 0 |
| Mỗi người nhấn act mới | Giao một kiện | Giao một kiện | Điểm 2, kết thúc |

Hai người được xét lần lượt trong tick nhưng hai làn/kiện độc lập nên không tranh chấp. Nếu mở rộng thành cùng nhặt một vật, cần luật phân giải riêng. Không lấy thứ tự ghế trong vòng `for` làm đáp án mặc định cho công bằng.

### Vì sao chọn các ranh giới này?

**Ghế ổn định, binding thay đổi.** Mất nguồn không biến P2 thành P1, không đổi điểm người còn lại. HUD, camera và luật tiếp tục tham chiếu cùng chủ thể. Nhân vật cũng nên có ID riêng thay vì được tìm lại bằng chỉ số thiết bị.

**Handle theo lần nối.** Mẫu gửi bằng `pad:0:g1` sau ngắt trả `stale-device`. Mã không chứng minh phần cứng nối lại có phải cái cũ; nó chỉ biết thế hệ cũ hết quyền. Adapter thật phải giữ hợp đồng bằng sự kiện kết nối và đối soát khi resume.

**Join không phải act.** Ngay cả khi mẫu tham gia có cả hai cờ true, hàm trả ngay sau bind; còn thêm cổng thả. Tầng nhận vào chặn hành động thừa, thay vì mọi luật gameplay đều phải nhớ bỏ nút đầu.

**Dừng có chủ sở hữu.** `missing()` chặn tick. Ngắt, ghép lại và đổi focus hủy input tồn đọng; không đợi sự kiện thả từ nguồn đã rút. P1 cũng không được giữ sẵn phải trong lúc ghép rồi bất ngờ chạy khi P2 trở lại.

**Lõi không phụ thuộc API phần cứng.** Bàn phím chia vùng, hai tay cầm hoặc kết hợp đều gọi `sample(token, {axis, join, act})`. Luật không cần tên phím/số nút nhưng vẫn cần nguồn thông qua pairing. Độc lập thiết bị không có nghĩa bỏ nguồn gốc.

**Snapshot không cho sửa luật.** Kết quả là bản sao, không trả Map hay object nội bộ. HUD sửa bản sao không được đổi trận. Bản hiển thị thực còn cần nhãn ghế và trạng thái chờ, không chỉ màu xe.

### Giới hạn có chủ đích

- `pendingAct` giữ tối đa một cạnh giữa hai tick. Bấm nhiều lần nhanh cùng cửa sổ được gộp; game cần đếm đủ phải dùng queue có giới hạn/số thứ tự.
- Phòng giữ tối đa 16 handle từng thấy, cả handle đã ngắt. Đây là ngân sách mẫu; phiên dài cần chính sách thu hồi/thế hệ khác, không chỉ tăng giới hạn vô hạn.
- Mẫu không có tài khoản, lưu đĩa, mạng, renderer, UI chọn ghế hay API rung.
- Di chuyển một ô mỗi tick do host cho chạy. Đừng lấy nó làm bộ điều khiển tốc độ liên tục theo FPS.
- Sau kết thúc, đóng phòng và tạo instance mới để chơi lại; không dùng handle cũ như danh tính tài khoản.
- `recover` là API luồng quản lý đã xác nhận, không tự gọi theo mọi tín hiệu thô.

Các giới hạn làm mẫu nhỏ và kiểm chứng được. Chúng là đầu vào cho kế hoạch mở rộng, không phải điều cần giấu trong bản mô tả.

## 5. Ghép lõi vào engine, UI và thiết bị thật

### Adapter có hợp đồng rõ

| Trách nhiệm | Dữ liệu vào | Kết quả |
| :--- | :--- | :--- |
| Theo dõi vòng đời | Sự kiện/polling nền tảng | Kết nối handle mới hoặc ngắt handle cũ |
| Giải mã control scheme | Phím, nút, trục hỗ trợ | Trục hữu hạn, cờ Join/act |
| Hủy theo phạm vi | Blur, cancel, disconnect, đổi context | Xóa giữ, khóa tới trung tính |
| Định tuyến | Handle còn quyền | Tìm đúng ghế, không broadcast |
| Trình bày | Snapshot/lý do từ chối | Nhãn nguồn, lời mời Join/ghép lại đúng người |

Host cần chốt thứ tự thay đổi topology so với tick. Ví dụ: xử lý kết nối/ngắt đã xếp trước biên tick → cập nhật pairing → lấy mẫu → chạy luật. Nếu callback nền tảng có thể xen giữa đang duyệt người, đưa thay đổi vào queue để nửa tick không dùng topology cũ và nửa tick dùng topology mới.

Các hàm mẫu hoàn tất đồng bộ trong một event loop nên có thứ tự rõ. Điều đó không tự giải quyết race đa luồng; khi chuyển môi trường cần một chủ sở hữu dữ liệu hoặc cơ chế thông điệp tương ứng.

### Unity Input System

Trong tài liệu Input System 1.11.2, `PlayerInput` gắn action/thiết bị với một người, có lọc nguồn và bản action riêng. Theo quy trình đó, đọc action của instance, không lấy action toàn cục điều khiển mọi nhân vật. Chia bàn phím là pairing có chủ ý, không phải mặc định hai người dùng cùng mọi control. [Unity — Player Input](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInput.html).

`PlayerInputManager` có cách Join theo nút, action hoặc thủ công, giới hạn người và tùy chọn chia màn. Chọn cơ chế phù hợp sảnh, nghiệm thu Join không lọt vào gameplay. Có camera chia màn không thay luật pairing/UI. [Unity — Player Input Manager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInputManager.html).

Đây là tham chiếu package cụ thể, không cam kết mọi bản Unity có cùng Inspector/hành vi. Ghi lại engine, package, control scheme đã thử.

### Godot và luồng sự kiện chung

`InputEvent.device` mang định danh nguồn; tài liệu có trường hợp ID đặc biệt cho input giả lập. Phân loại event và nguồn trước, không coi mọi số device là tay cầm. [Godot — InputEvent](https://docs.godotengine.org/en/stable/classes/class_inputevent.html).

Một action toàn cục tiện cho một người không tự tạo quyền cho nhiều nhân vật. Polling/action dùng chung cần action tách người, cấu hình lọc hoặc router nguồn đã thử. Tránh xử lý chạm hai lần khi nền tảng sinh chuột giả lập. Nhánh stable có thể đổi; đối chiếu đúng bản engine, không sao chép hằng số theo trí nhớ.

### Menu chung và menu riêng

- Menu toàn phòng cần chỉ rõ ai được Start và đổi thiết lập chung.
- Chọn nhân vật riêng từng người cần focus/chỉ số chọn riêng.
- Pause của một người có thể dừng toàn trận nhưng không nhất thiết cho mọi người cùng xác nhận đóng.
- Back/Cancel không được vừa đóng menu vừa thực hiện hành động nhân vật trong cùng mẫu.
- Chuyển UI sang gameplay cần hủy hoặc chờ trung tính các hành động nhạy cạnh.
- Gợi ý nút thuộc control scheme từng ghế; P2 dùng tay cầm không làm gợi ý P1 liên tục đổi.

Dùng chữ/biểu tượng ghế cùng màu; không chỉ dựa đỏ/xanh. Khi mất nguồn, hiện “P2 đang chờ thiết bị”, thay vì thông báo chung không biết ai bị ảnh hưởng.

### Chia màn là một lớp khác

Cùng màn hình có thể là camera chung, chia đôi hoặc nhiều vùng nhỏ. Mỗi vùng cần gắn với `playerId`, không index nguồn. Khi P1 mất tay cầm, không tự đổi viewport P2 sang nhân vật P1. Ngược lại, thay bố cục khi P2 rời sảnh không được tự ghép lại thiết bị.

Với chuột hoặc chạm, chuyển tọa độ màn hình vào đúng viewport trước hit-test. Một nút ở menu P2 có thể nằm ở vị trí khác sau đổi bố cục; ID người sở hữu vẫn không đổi. Mẫu Node không có renderer nên việc này cần một lớp tích hợp và phép thử riêng.

## 6. Kiểm chứng bằng dấu vết và tình huống biên

Trước cảm giác điều khiển, cần chứng minh quyền đúng. Dấu vết tối thiểu: phiên, tick, handle nguồn, thế hệ binding, ghế đích, action và kết quả. Không cần thu số định danh phần cứng nhạy cảm chỉ để biết P2 nhận lệnh nào.

```text
session=S07 tick=18 source=pad:0:g2 player=P2 binding=2 action=Interact result=Delivered
```

Nếu g1 vẫn tạo lệnh được nhận sau thay nguồn, lỗi ở hợp đồng nguồn cũ, không phải hiệu ứng chậm. Nếu một input phát cho cả P1/P2, kiểm tra pairing/router trước tốc độ nhân vật.

| Ca độc lập | Thao tác | Điều kiện đạt |
| :--- | :--- | :--- |
| Hai vùng bàn phím | Hai người cùng giữ di chuyển/tương tác | Không lẫn ghế, không làm nguồn kia dừng |
| Hai tay cầm | Join B trước A | Ghế theo quy tắc tham gia, không tên model |
| Bàn phím và tay cầm | Hai hướng cùng lúc | Có hai snapshot hành động riêng |
| Giữ nút khi cắm | Nối lúc Join/act giữ | Không Join trước trung tính, không act thừa |
| Join lặp | Giữ Join/key repeat | Không thêm người từ cùng handle |
| Nguồn thứ ba | Hai ghế đầy rồi Join | Không chiếm ghế/đổi binding |
| Rút lúc di chuyển | Ngắt nguồn đang giữ phải | Hủy giữ, tick theo chính sách chờ |
| Tái dùng index | Handle mới rồi gửi bằng handle cũ | Mẫu cũ bị từ chối |
| Đổi focus | Trở lại vẫn giữ act | Không cạnh mới trước trung tính/nhấn lại |
| Ghép nguồn có chủ | Dùng nguồn P1 recover P2 | Từ chối, giữ quyền P1 |
| Mất cả hai | Nối thứ tự ngược | Chọn lại đúng ghế; không tráo điểm/vị trí |
| Kết thúc/close | Gửi input tiếp | Không tăng điểm, không nhận lệnh sau close |

Pass dữ liệu giả lập chỉ chứng minh hợp đồng lõi với đầu vào ấy. Nó không chứng minh bàn phím nhận mọi tổ hợp, mapping tay cầm đúng hay menu dùng được bằng trình đọc màn hình. Các phần đó cần thử trên thiết bị mục tiêu.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa và phép thử cụ thể |
| :--- | :--- | :--- |
| Cả hai xe đi theo tay cầm được polling cuối | Dùng biến trục toàn cục; mẫu của một người ghi đè mẫu người kia | Router tra handle → ghế rồi giữ snapshot riêng. Cho P1 giữ trái, P2 giữ phải trong cùng tick; hai xe phải đi ngược nhau. |
| Rút P2 khiến P1 đổi số hoặc camera nhảy sang xe khác | Dồn lại danh sách thiết bị rồi coi index là danh tính người chơi | Giữ P1/P2 và avatarId qua mất nguồn; chỉ bỏ binding. Rút/nối ngược hai nguồn và đối chiếu cả ID, vị trí lẫn viewport. |
| Cắm lại hoặc Join lập tức giao kiện | Mẫu tham gia lọt vào gameplay, hoặc nguồn mới đang giữ nút mà không qua cổng trung tính | Tiêu thụ mẫu Join, xóa cạnh chờ và chờ thả sau bind. Thử Join với act cùng true; điểm phải giữ nguyên cho tới một cạnh act mới đủ điều kiện. |
| Người còn nguồn tiếp tục mất lượt khi chờ ghép | Chỉ đặt axis=0 nhưng vẫn chạy tick luật và timer của trận | Áp đúng chính sách đã chọn: mẫu này chặn toàn bộ step khi còn ghế missing. Gọi nhiều step trong lúc chờ; tick, kiện và điểm không được đổi. |
| Menu P2 đổi lựa chọn của P1 | Hai menu cùng đọc action/focus toàn cục, bỏ qua chủ sở hữu | Lưu focus và action theo ghế; kiểm tra cả Join, Back và Confirm. Một thao tác chỉ đến menu đã được cấp quyền, không vừa đóng menu vừa act trong trận. |
| Một số phím mất khi hai người cùng giữ | Bàn phím/layout có thể không phát đủ tổ hợp; lỗi nằm trước router | Ghi event nhận thật và tổ hợp gây mất, rồi đổi layout hoặc thiết bị. Phân biệt “không có event” với “event có nhưng định tuyến sai” trước khi sửa code. |
| Ghép lại vẫn kẹt hướng hoặc nhận callback của nguồn cũ | Chờ key-up từ nguồn đã rút, hoặc giữ quyền theo index tái sử dụng | Ngắt phải clear input và vô hiệu handle; nguồn mới nhận thế hệ khác. Gửi lại bằng g1 sau recover g2 phải bị từ chối mà không đổi trận. |
| Ngón tay qua đường giữa làm đổi người | Mỗi lần move chọn ghế theo tọa độ hiện tại thay vì quyền của lần chạm | Chốt ghế ở pointer-down, giữ theo pointerId đến up/cancel; mất focus hủy, không coi cancel là thả để thực hiện. Thử kéo qua ranh giới và hủy giữa chừng. |

Đừng sửa mọi lỗi bằng `if playerIndex == 0` trong callback nhân vật. Cần sơ đồ quyền duy nhất mà các tầng cùng tôn trọng; điều kiện sửa phải có dấu vết chứng minh đã hết lẫn nguồn.

## Bài thực hành

Bốn tình huống độc lập, không cộng tiến độ. Ngưỡng và quy tắc là dữ kiện của đề.

### Bài 1. Ai được nhận input?

Sảnh có P1/P2. P1 sở hữu `kb:left`, P2 sở hữu `pad:1:g4`; hai nguồn đã arm sau Join. Nguồn mới `pad:0:g8` đã trung tính. Điền bảng đích/kết quả/quyền sau mỗi thao tác:

1. `kb:left` gửi trục +1.
2. `pad:0:g8` nhấn Join.
3. `pad:1:g4` ngắt.
4. Nguồn mới được thả; UI xác nhận ghép lại P2.
5. Callback cũ `pad:1:g4` gửi act.

Giữ chính sách mẫu: ghế đầy không bị chiếm, ngắt giữ ghế, nguồn cũ hết quyền. Không chạy gameplay khi còn sảnh.

### Bài 2. Không phát lệnh tồn đọng khi tiếp tục

Đang chơi, P1/P2 đều ở x=2 và mang kiện, điểm 0, tick 2; hai nguồn đã arm, không có act chờ. P1 dùng `kb:left`, P2 dùng `pad:0:g1`.

1. P2 ngắt nguồn.
2. P1 gửi trục +1/act=true rồi gọi step.
3. Nối `pad:0:g2`, gửi Join=true; thử recover P2.
4. Nguồn mới gửi trung tính; recover P2 thành công.
5. Sau recover, cả hai gửi trục +1 nhưng chưa trung tính; gọi step.
6. Cả hai trung tính rồi giữ +1 trong hai step.
7. Cả hai nhấn act mới ở x=4; gọi step.

Tính tick, x, kiện và điểm sau mốc 2, 3, 5, 6, 7. Giải thích vì sao tick có thể tăng nhưng xe chưa đi ở mốc 5.

### Bài 3. Adapter hai vùng và tay cầm

Cho phép hai vùng bàn phím, hai tay cầm hoặc một vùng cộng một tay cầm. Dữ kiện: vùng trái dùng A/D, F, G; vùng phải dùng ArrowLeft/ArrowRight, Enter, NumpadEnter tương ứng trái/phải, act, Join. Tay cầm đã xác nhận standard mapping dùng trục ngang số 0, nút 0 cho act, nút 9 cho Join; cần áp ngưỡng trung tính 0,12 và ngưỡng bước 0,5 như mẫu. Nguồn chưa xác nhận mapping phải yêu cầu cấu hình, không áp bừa sơ đồ này. Không nhận dạng người theo model. Mất focus buộc mọi gameplay chờ trung tính lại.

Nộp:

- Bảng control và cách tạo handle, chỉ rõ nguồn logic/phần cứng; xuất hai mẫu `{axis, join, act}` khi đồng thời giữ A+F và ArrowRight trên bàn phím.
- Quy tắc thế hệ gamepad, có null và index tái sử dụng.
- Thứ tự kết nối, Join, lấy mẫu, tick.
- Ba phép thử phần cứng, điều kiện pass/fail quan sát được.

Không cần renderer. Không giả định mỗi bàn phím USB có ID riêng qua `KeyboardEvent`.

### Bài 4. Hai người mất nguồn, nối lại theo thứ tự ngược

Dùng một phòng mới theo đúng mã mẫu. Đầu tình huống: phase=playing, focused=true, tick=2, điểm=0; P1 dùng A=`pad:0:g1`, binding=1, x=1, chưa mang kiện; P2 dùng B=`pad:1:g1`, binding=1, x=2, đang mang kiện. Hai nguồn đang được arm; không có act chờ. Có thể dựng trạng thái này bằng hai tick: tick đầu cả hai giữ +1; tick sau P1 trung tính còn P2 giữ +1.

Nguồn mới X=`pad:0:g2` được người dùng xác nhận dành cho P2; Y=`pad:1:g2` dành cho P1. Đây là quyết định UI trong đề, không suy từ index. Trong mỗi mẫu, thuộc tính không được nêu có giá trị mặc định axis=0, join=false, act=false; nếu không gửi mẫu mới thì giữ frame của tick trước.

| Bước | Lời gọi theo đúng thứ tự trong ô |
| :--- | :--- |
| 1 | disconnect A, rồi disconnect B |
| 2 | connect X và Y; gửi mẫu trung tính từ cả hai |
| 3 | UI gọi recover P2 bằng X |
| 4 | UI thử recover P1 bằng X đang thuộc P2 |
| 5 | Y gửi act=true rồi thử recover P1 bằng Y; X gửi axis=+1, act=true; gọi step |
| 6 | Y trung tính; UI recover P1 bằng Y |
| 7 | A và B mỗi nguồn gửi act=true; gọi step |
| 8 | X gửi axis=+1; Y gửi axis=+1, act=true; gọi step |
| 9 | X và Y cùng trung tính, rồi cùng gửi axis=+1; gọi step |
| 10 | Không gửi mẫu mới; gọi step |
| 11 | X và Y cùng gửi act=true với axis=0; gọi step |
| 12 | Y trung tính rồi gửi axis=+1, act=true; gọi step |
| 13 | Gọi step và thử lại act từ A |

Nộp bảng kết quả recover/sample quan trọng, tick, binding/nguồn của từng ghế, x, mang kiện/giao xong và điểm sau mỗi bước. Chỉ rõ khi nào thứ tự nguồn mới đã đảo nhưng ghế không đổi, và vì sao bước 8 chưa di chuyển. Nêu bốn kiểm tra hồi quy bảo vệ quyền, hủy backlog, tiến độ và kết thúc; không khẳng định đã thử phần cứng thật.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Thao tác | Kết quả | Quyền sau đó |
| :--- | :--- | :--- |
| 1 | Định tuyến P1, còn sảnh nên không chạy luật di chuyển | P1 vẫn có `kb:left` |
| 2 | room-full | Nguồn mới chưa ghép |
| 3 | P2 missing, token ghế rỗng | P2 giữ ID/tiến độ, g4 hết quyền |
| 4 | Recover nếu nguồn mới còn nối/chưa có chủ/trung tính | P2 có g8, binding tăng |
| 5 | stale-device | Không đổi ghế/điểm |

Bước 4 cần mẫu trung tính sau Join trước. Từng trung tính trong quá khứ không đủ nếu hiện còn giữ Join.

**Bài 2.**

| Mốc | Tick | P1/P2 | Điểm |
| :--- | :--- | :--- | :--- |
| Sau 2 | 2 | Cùng x=2/mang kiện, P2 thiếu nguồn | 0 |
| Sau 3 | 2 | Không đổi, recover trả release-controls | 0 |
| Sau 5 | 3 | Cùng x=2/mang kiện | 0 |
| Sau 6 | 5 | Cùng x=4/mang kiện | 0 |
| Sau 7 | 6 | Cùng x=4, delivered=true, không mang | 2 |

Recover reset cổng thả của cả hai. Mẫu giữ phải ở bước 5 chưa arm, nên tick luật chạy nhưng ý định trung tính. Không giữ backlog. Thả/nhấn lại ở bước 6 mới đi; cạnh act mới ở bước 7 chỉ giao một lần.

**Bài 3.** Có thể dùng `kb:left`, `kb:right` cho miền phím không giao; `pad:<index>:g<counter>` cho mỗi lần nối quan sát được. Nhãn model chỉ hiển thị. Ngắt vô hiệu token, ghế thành missing. Lần nối sau tăng thế hệ kể cả index giống. Resume không đủ bằng chứng thì ghép lại.

Bảng control đáp ứng dữ kiện:

| Nguồn | Handle logic | Trái/phải | act / Join |
| :--- | :--- | :--- | :--- |
| Một bàn phím, tập trái | `kb:left` | A / D | F / G |
| Cùng bàn phím, tập phải | `kb:right` | ArrowLeft / ArrowRight | Enter / NumpadEnter |
| Tay cầm standard đã xác nhận | `pad:<index>:g<counter>` | Trục 0, ngưỡng như đề | Nút 0 / nút 9 |

Khi A+F và ArrowRight cùng giữ, xuất riêng `kb:left={axis:-1, join:false, act:true}` và `kb:right={axis:1, join:false, act:false}`; không cộng hai trục thành 0. Với tay cầm chưa biết mapping, đầu ra là yêu cầu cấu hình hoặc trạng thái chưa khả dụng, không phải lệnh gameplay đoán.

Một thứ tự: xử lý topology đã xếp → cập nhật pairing ở biên tick → chuyển phím/polling thành mẫu theo nguồn → xử lý Join hoặc recover đã xác nhận → tick nếu được phép → dựng snapshot/nhãn. UI và gameplay cần luật tiêu thụ riêng.

Ba phép thử phần cứng: (a) hai vùng giữ mọi tổ hợp thực dùng, không mất phím/lẫn người; (b) hai tay cầm cùng model ngắt/nối ngược, người chọn đúng ghế trước điều khiển; (c) mất focus lúc giữ nút rồi trở lại, không di chuyển/giao cho đến trung tính và tác động lại. Nếu bàn phím không phát tín hiệu một tổ hợp, ghi tổ hợp và đổi layout/thiết bị; không kết luận router sai khi nó không hề nhận event.


**Bài 4.** Ở bảng dưới, K=đang mang kiện, D=đã giao; dấu “—” nghĩa là không có nguồn hiện hành. Hai ghế luôn là P1/P2, không đổi theo thứ tự index.

| Sau bước | Kết quả nổi bật | P1: nguồn/binding; x; tiến độ | P2: nguồn/binding; x; tiến độ | Tick / điểm |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Cả hai player-missing | —/1; 1; chưa có kiện | —/1; 2; K | 2 / 0 |
| 2 | Nguồn mới chỉ connected, đều chưa có chủ | —/1; 1; chưa có kiện | —/1; 2; K | 2 / 0 |
| 3 | recovered P2; clearAll làm cả hai nguồn chờ trung tính lại | —/1; 1; chưa có kiện | X/2; 2; K | 2 / 0 |
| 4 | device-unavailable, không cướp X từ P2 | —/1; 1; chưa có kiện | X/2; 2; K | 2 / 0 |
| 5 | Y qua neutral-gate nhưng chưa arm; recover trả release-controls; X blocked, step frozen | —/1; 1; chưa có kiện | X/2; 2; K | 2 / 0 |
| 6 | recovered P1, cả hai nguồn bị clear lần nữa | Y/2; 1; chưa có kiện | X/2; 2; K | 2 / 0 |
| 7 | A/B stale-device; step advanced nhưng nguồn chưa arm | Y/2; 1; chưa có kiện | X/2; 2; K | 3 / 0 |
| 8 | Cả hai mẫu giữ chỉ tới neutral-gate, act không được lưu | Y/2; 1; chưa có kiện | X/2; 2; K | 4 / 0 |
| 9 | Trung tính arm rồi nhận +1; P1 lấy kiện ở ô 2 | Y/2; 2; K | X/2; 3; K | 5 / 0 |
| 10 | Tick đọc lại frame +1 đã giữ | Y/2; 3; K | X/2; 4; K | 6 / 0 |
| 11 | Cạnh act nhận cho cả hai; chỉ P2 đủ điều kiện giao | Y/2; 3; K | X/2; 4; D | 7 / 1 |
| 12 | Y đã thả rồi act mới; đi tới 4 và giao trong cùng tick | Y/2; 4; D | X/2; 4; D | 8 / 2 |
| 13 | step frozen do finished; A vẫn stale-device | Y/2; 4; D | X/2; 4; D | 8 / 2 |

Ở bước 6, index 1 điều khiển P1 và index 0 điều khiển P2 là hợp lệ vì UI đã xác nhận quyền; nó không đổi danh tính xe. Cổng trung tính sau recover không có nghĩa dừng tick vô hạn: khi không còn missing, step có thể tăng tick với ý định trống. Đó là lý do bước 7–8 tăng tick nhưng không tạo bước đi hoặc cạnh act. Ở bước 11, act của P1 bị tiêu thụ dù chưa ở ô giao; không được giữ ngầm để tự giao sau này. Bước 12 cần thả và nhấn mới như đề.

Bốn ca hồi quy cụ thể: (a) recover P1 bằng X đã thuộc P2 phải trả device-unavailable và giữ snapshot quyền; (b) sau recover gửi giữ mà chưa trung tính không được đi/giao; (c) đổi thứ tự X/Y vẫn giữ vị trí, kiện và binding riêng từng ghế, A/B không còn quyền; (d) sau điểm 2, mọi step và act cũ không tăng tick/điểm. Đây là nghiệm thu lõi giả lập; thử thiết bị thật vẫn cần bước riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai tay cầm có cùng tên model hoặc dùng lại index không đủ để khôi phục ghế P2?
2. Một phòng có hai người và một bàn phím chia vùng: phần nào là nguồn vật lý, phần nào là nguồn logic, phần nào cần độc quyền?
3. Tại sao tiêu thụ mẫu Join vẫn chưa thay thế được cổng trung tính sau khi bắt đầu hoặc ghép lại?
4. Khi mất nguồn, đặt axis=0 có luôn tương đương chính sách dừng toàn trận không? Nêu một dữ kiện còn có thể trôi nếu chỉ làm vậy.
5. Vì sao một action Move toàn cục hoặc một menu có focus duy nhất có thể sai dù đã có hai nhân vật và hai camera?
6. Mã mẫu trả snapshot là bản sao và kiểm tra input trước sửa trạng thái bảo vệ điều gì? Những kiểm tra đó chưa chứng minh được khả năng nào của bàn phím thật?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Model mô tả loại sản phẩm, index là chỗ tra dữ liệu hiện hành, không phải xác nhận người cầm hoặc quyền ghế. Cần handle theo lần nối, vô hiệu nguồn cũ và xác nhận ghép vào playerId; như vậy nguồn mới không thừa hưởng lệnh hoặc tiến độ sai người.
2. Chỉ có một bàn phím vật lý trong API thông thường, còn hai tập phím là hai nguồn logic. Quyền của từng tập phải không giao nhau ngoài phần chia sẻ được thiết kế; cùng một nút không được phát lệnh riêng đồng thời cho cả P1/P2 một cách ngẫu nhiên. Không tự khẳng định hai bàn phím USB có hai ID trong KeyboardEvent.
3. Tiêu thụ Join loại riêng mẫu gây tham gia; các mẫu giữ tiếp theo hoặc một nút act khác vẫn có thể còn giữ. Cổng trung tính buộc bắt đầu lại từ trạng thái thả, rồi mới có cạnh hành động mới trong đúng chế độ; nó ngăn lệnh xuyên từ sảnh/ghép lại vào trận.
4. Không. Timer thua, vật lý và tick luật vẫn có thể tiến dù nhân vật không nhận hướng. Nếu hợp đồng là dừng toàn trận như mẫu thì phải chặn step khi còn missing, không chỉ làm input bằng 0. Game chọn chính sách khóa riêng một người phải đặc tả hệ quả khác rõ ràng.
5. Nhân vật/camera chỉ là đối tượng hiển thị và mô phỏng; chúng không tự tạo bộ lọc quyền input. Trục toàn cục có thể bị nguồn cuối ghi đè, còn focus chung có thể gửi Confirm/Back sai menu. Cần action/snapshot và trạng thái UI theo playerId hoặc một router chứng minh được quyền tương đương.
6. Bản sao chặn tầng HUD sửa nhầm object nội bộ; validation trước cập nhật giữ một mẫu sai khỏi để lại sửa dở. Chúng không chứng minh tổ hợp nhiều phím có thực sự được phần cứng phát, mapping tay cầm đúng, hay menu dùng được bằng công nghệ hỗ trợ; các khả năng đó cần nghiệm thu tích hợp trên mục tiêu.

</details>

## Checklist nghiệm thu nhiều người chơi cục bộ

- [ ] Mỗi ghế/nhân vật giữ ID qua ngắt và ghép lại; không dồn ghế theo danh sách thiết bị.
- [ ] Một nguồn độc quyền chỉ có một chủ; thử ghép nguồn đang có chủ không làm đổi quyền nào.
- [ ] Handle của lần nối cũ bị từ chối kể cả khi API tái sử dụng index.
- [ ] Join/recover không tạo act; mẫu giữ bị chặn tới khi trung tính rồi tác động mới.
- [ ] Chính sách thiếu nguồn ghi rõ tick, timer và người còn nguồn có được tiếp tục hay không.
- [ ] Mất focus/cancel xóa giữ và backlog, không biến hủy thành một lần thả để thực hiện.
- [ ] Bàn phím chia vùng, tay cầm cùng loại và kết hợp hai loại đều có dấu vết định tuyến theo ghế.
- [ ] UI/focus, gợi ý nút và viewport liên kết với playerId, không liên kết ngầm với index nguồn.
- [ ] Snapshot không lộ object có thể sửa luật; mẫu sai không cập nhật một phần trạng thái.
- [ ] Khi kết thúc/close, lệnh trễ và step lặp không cấp thêm kiện, điểm hoặc quyền.
- [ ] Ghi riêng kết quả test lõi giả lập và thử phần cứng/UI thật, bao gồm tổ hợp phím và khả năng tiếp cận.

## Ghi nhớ trước khi mở rộng

Phòng nhiều người là hệ quản lý quyền đầu vào: ai tham gia, nguồn nào được dùng, quyền còn sống không và khi nào được thay đổi. Tên model, thứ tự cắm và độ dài mảng không đủ trả lời.

Bắt đầu bằng ghế ổn định, handle theo lần nối, action theo người và chính sách mất nguồn có thể thử lại. Giữ Join, recover, focus UI và gameplay ở ranh giới đã kiểm chứng. Khi quyền đúng mới mở rộng camera riêng, nhiều nguồn một ghế hoặc tài khoản.

## Tài liệu tham khảo

- [Unity Input System 1.11.2 — Player Input](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInput.html): action riêng, lọc nguồn, ghép thiết bị và mất/khôi phục kết nối.
- [Unity Input System 1.11.2 — Player Input Manager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInputManager.html): Join, giới hạn người và chia màn; không thay luật sảnh sản phẩm.
- [W3C — Gamepad](https://w3c.github.io/gamepad/): đặc tả index, vòng đời và snapshot; kiểm tra giả định tái sử dụng chỉ số.
- [MDN — Navigator.getGamepads()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getGamepads): danh sách có null và giới hạn truy cập của adapter trình duyệt.
- [MDN — KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): vị trí phím so với ký tự/layout khi chia bàn phím.
- [Godot Engine — InputEvent](https://docs.godotengine.org/en/stable/classes/class_inputevent.html): nguồn event và input giả lập trước định tuyến. Đối chiếu đúng bản engine vì nhánh stable có thể đổi.

