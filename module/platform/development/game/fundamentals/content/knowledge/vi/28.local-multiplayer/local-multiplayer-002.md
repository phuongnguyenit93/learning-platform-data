# Gán thiết bị điều khiển và định danh từng người chơi

> **Trọng tâm bài học:** Gán nguồn đầu vào cho đúng người tham gia phiên bằng một quan hệ có xác nhận, độc lập với avatar, hồ sơ và thứ tự thiết bị trong danh sách. **Nguyên tắc cốt lõi:** Chụp connection, binding generation và context ngay khi xếp mẫu, rồi kiểm tra lại trước khi phát; mất hoặc đổi nguồn phải trung tính hóa đầu vào chứ không chuyển danh tính hay phát lại một lần nhấn cũ.

## Mục tiêu học tập

1. Phân biệt ID thiết bị runtime, ô tham gia, avatar instance và hồ sơ lưu.
2. Xây dựng quan hệ gán độc quyền có xác nhận, không để nguồn mới chiếm nhầm P1.
3. Đóng dấu lệnh khi xếp hàng và từ chối lệnh thuộc quan hệ gán cũ.
4. Xử lý mất kết nối bằng đầu vào trung tính mà không tự xóa điểm hoặc tạo người chơi mới.
5. Đòi hỏi nhả control sau gán lại, đổi context hay phục hồi khỏi quá tải.
6. Tách bằng chứng từ mô hình khỏi những gì phải kiểm tra bằng phần cứng thật.

Một tay cầm vừa được nhận không có nghĩa là trò chơi đã biết người đang cầm nó là ai. Một sự kiện mang số thiết bị `8` cũng chưa đủ để khẳng định nó thuộc ô P2 đang hiện trên màn hình. Trong một phiên nhiều người cục bộ, ta phải nối có chủ đích bốn điều: nguồn đầu vào, người tham gia phiên, thực thể trò chơi và quyền thực hiện hành động.

Bài này xây dựng phép nối đó cho một trò chơi nhà kính hai người. Không cần mạng, tài khoản thật hay một hệ thống điều khiển nhân vật hoàn chỉnh. Ta tập trung thiết kế một bộ định tuyến đầu vào có thể giải thích, kiểm thử và thay adapter engine mà không lẫn danh tính với phần cứng.

Quy ước:

- **Thiết bị** là nguồn đầu vào runtime do backend biểu diễn.
- **Ô người chơi** là người tham gia logic của phiên, như P1 và P2.
- **Avatar** là thực thể do ô đó điều khiển.
- **Binding** là quan hệ gán đang có hiệu lực, không phải thuộc tính vĩnh viễn của tay cầm.
- **Mẫu đầu vào** là ảnh chụp các control đã chuẩn hóa; nó chưa phải kết quả gameplay.

## 1. Bối cảnh và phạm vi

Cần biết map/dictionary, trạng thái instance, cạnh nhấn nút, vòng cập nhật và queue. Không cần Unity/Godot để chạy JavaScript; phần engine là bản đồ trách nhiệm khi chuyển mô hình sang dự án.

Phạm vi có chủ đích:

- Tối đa bốn ô, số thiết bị và queue hữu hạn.
- Một gamepad cho tối đa một ô; một ô có tối đa một gamepad hoạt động.
- Mẫu gồm trục ngang và nút `use` đã được ánh xạ.
- Gán lại cần xác nhận rõ ô đích, không tự suy đoán chủ tay cầm.
- Score/avatar thuộc trạng thái trò chơi; router không cấp điểm.
- Keyboard–mouse, bàn phím chia đôi và nhiều nguồn hỗ trợ một người được thảo luận nhưng chưa được giả vờ hỗ trợ trong mã.

Đây là mô hình thuần bộ nhớ. Nó không chứng minh thứ tự callback native, độ trễ USB/Bluetooth, hỗ trợ mọi gamepad, tài khoản nền tảng hay tính tiếp cận của màn hình thực tế.

## 2. Bốn loại danh tính không dùng thay nhau

### 2.1. ID nguồn khác ID người tham gia

Bảng đầu phiên:

| Ô | Avatar instance | Điểm đã xác nhận | Thiết bị runtime |
|---|---|---:|---:|
| P1 | `robot-blue` | 2 | 7 |
| P2 | `robot-yellow` | 4 | 8 |

Khi tay cầm P2 mất kết nối, chính sách mẫu giữ P2, avatar và 4 điểm, nhưng không cho ô đó phát đầu vào gameplay. UI phải nói rõ đang chờ thiết bị được xác nhận.

“Mất nguồn 8” không tự có nghĩa “P2 rời phiên”. Game khác có thể kết thúc lượt khi mất thiết bị, nhưng phải định nghĩa thành luật, không để đó là tác dụng phụ của việc mảng thiết bị bị thu gọn.

Danh sách `[7,8]` đổi thành `[8]` cũng không cho phép dùng chỉ số mảng mới `0` để biến nguồn 8 thành P1. Danh sách khám phá phần cứng và danh sách người tham gia là hai dữ liệu khác nhau.

### 2.2. Avatar instance khác loại nhân vật

Hai người có thể chọn cùng kiểu robot nhưng cần hai instance. Trong bài, `robot-blue` và `robot-yellow` là ID instance, không phải tên asset mesh. Nếu dùng tên asset `gardener_robot` làm khóa sở hữu duy nhất, hai thực thể cùng loại dễ dùng chung input hoặc túi đồ.

Phép nối thường dùng là `participantId → entityId`. Field appearance/asset đặt riêng. Đổi mũ hay màu không làm đổi chủ điều khiển.

Mô hình không cho hai ô nhận cùng avatar instance. Game đồng điều khiển một thực thể có thể chọn luật khác, nhưng phải bổ sung hợp nhất input, ưu tiên và UI tương ứng.

### 2.3. Hồ sơ lưu không phải ô P1

P1 là vai trò trong phiên. P1 sau khi trở về màn chọn người không đương nhiên là hồ sơ đã dùng P1 trong lượt trước. Một khách chơi tạm cũng có thể tham gia mà không đăng nhập.

| Field | Vòng đời | Trách nhiệm |
|---|---|---|
| `participantId` | Phiên cục bộ | Input, HUD, quyền trong lượt |
| `entityId` | Instance thế giới/lượt | Vị trí, hoạt ảnh, trạng thái thực thể |
| `profileId` hoặc `guest` | Chính sách lưu | Tùy chọn và tiến trình được phép ghi |

Không chọn file save chỉ từ số hoặc tên thiết bị. Nếu tích hợp hồ sơ nền tảng, dùng API/luồng lựa chọn của nền tảng. Mã bài này không xác thực người thật hay xử lý tài khoản.

### 2.4. Tên và GUID giúp mô tả, không xác nhận chủ

Tên giúp nhận ra nguồn; layout/control scheme giúp chọn mapping và biểu tượng nút. Hai gamepad cùng loại có thể có tên/mapping giống nhau hoặc backend thiếu chi tiết. Vì vậy:

- Dùng tên để hiển thị, không làm khóa sở hữu.
- Dùng loại/layout để biết control tồn tại.
- Dùng binding đã xác nhận để xác định ô nhận input.
- Dùng định danh hồ sơ riêng nếu thật sự cần lưu theo người.

Godot mô tả `get_joy_guid()` trong ngữ cảnh mapping. SDL mô tả `SDL_GetGamepadID` là ID instance của gamepad mở. Không mô tả nào biến chúng thành danh tính con người. Xem [Godot Input](https://docs.godotengine.org/en/stable/classes/class_input.html) và [SDL_GetGamepadID](https://wiki.libsdl.org/SDL3/SDL_GetGamepadID).

## 3. Hợp đồng gán và bất biến

### 3.1. Định nghĩa đơn vị gán trước khi vẽ UI

Trong mẫu, đơn vị gán là **một nguồn gamepad**. Game khác có thể gán nhóm keyboard–mouse, một nửa bàn phím, nhiều thiết bị hỗ trợ cho một người hoặc một tay cầm luân phiên.

Đây không chỉ là đổi một field ID. Bàn phím chia đôi cần lọc control vì nguồn vật lý chung. Keyboard–mouse cần chính sách mất một thành phần. Nhiều nguồn cho một người cần phép hợp nhất trạng thái và quy tắc nhả từng nguồn.

Unity `InputUser` cho phép cùng thiết bị được gán tới nhiều user. Nếu game muốn độc quyền, game phải kiểm tra, không suy từ tên API “pair”. [InputUser 1.14](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.Users.InputUser.html).

### 3.2. Bất biến hai chiều

Với `owner(connection)` trả một participant hoặc rỗng:

1. Một connection có tối đa một owner.
2. Một ô có tối đa một binding hoạt động.
3. Nếu connection có owner P2, binding P2 trỏ ngược đúng connection đó.
4. Không có binding hợp lệ thì đầu ra gameplay phải trung tính.
5. Đổi trạng thái thiết bị không tự đổi score/avatar.

Kiểm tra hai chiều bắt được lỗi “đổi `deviceToPlayer` nhưng quên `playerToDevice`”. Mọi mutation topology trong mã đi qua `LocalRoutes`; view là bản sao, không là cửa cho UI sửa map nội bộ.

### 3.3. Xác nhận nói rõ đích và tác động

Luồng:

1. Chọn ô P2 trong màn gán/khôi phục.
2. Nguồn phát tín hiệu nhận diện.
3. UI trình bày ô đích, avatar, nguồn sắp nhận.
4. Người chơi xác nhận hoặc hủy.
5. Game kiểm tra lại nguồn còn tồn tại, không bị ô khác nhận, plan chưa cũ.
6. Commit rồi yêu cầu trung tính trước gameplay.

Press nhận diện không được đồng thời gieo hạt. Nếu press đóng màn gán lại bị dùng làm `use` trong thế giới, ta có “hành động ma” dù owner đã đúng.

Xác nhận trong bài là quyết định UI, không phải xác thực người thật. Ticket nội bộ chỉ chống việc commit một đề xuất cũ/sai instance trong mô hình. Adapter phải đưa đúng ticket tới đúng màn hình.

### 3.4. Không commit một màn xác nhận đã cũ

UI đang nói “gán nguồn 9 cho P2”, nhưng trước lúc đồng ý, nguồn 9 bị rút hoặc topology đổi. Nếu chỉ tra số 9 ở commit, thông tin màn hình không còn mô tả tác động.

Plan mẫu giữ ticket, revision topology, context epoch, participant và handle đã nhìn thấy. Đổi topology hủy mọi plan đang chờ. Đây là chính sách bảo thủ: thay đổi không liên quan cũng bắt đề xuất lại. Dự án lớn có thể dùng revision theo ô/nguồn nhưng phải kiểm tra đủ các phụ thuộc mà UI dựa vào.

Hủy không bỏ gán nguồn hiện tại. Chỉ commit hợp lệ mới thay owner. Đóng hộp thoại và mất quan hệ điều khiển là hai tác động khác nhau.

## 4. Ba lớp thế hệ chặn đầu vào cũ

### 4.1. Connection: lần xuất hiện của nguồn

Cùng numeric device ID chưa chắc cùng lần kết nối. Test cố ý cho số 8 được dùng lại như một trường hợp bất lợi; đây không là khẳng định mọi engine/hệ điều hành cấp lại ID như vậy.

Lần cũ có handle `{deviceId:8, connection:2}`, lần mới có thể là `{deviceId:8, connection:3}`. Callback disconnect cũ không được xóa lần mới. Callback input còn giữ handle cũ bị bác trước queue.

Adapter phải giữ handle của nguồn sinh callback, không lấy callback muộn rồi gắn connection “mới nhất” theo số 8. Nếu làm vậy, bằng chứng phân biệt đã bị xóa.

Nếu API không cho quan sát đủ lịch sử của một loại callback, token tự tạo không thể sửa điều không thể biết. Cần đóng subscription cũ, flush bằng API được hỗ trợ hoặc lấy snapshot sau barrier, rồi kiểm tra thứ tự native trên build đích. Mô hình bắt đầu tại ranh giới adapter đã có connection handle đúng.

### 4.2. Binding generation: lần gán cho ô

Thiết bị vẫn đang nối có thể bị bỏ gán rồi được P2 nhận lại. Connection không đổi nhưng quyền điều khiển đã đổi, nên mỗi commit gán có generation mới.

Bộ đếm binding thuộc toàn router, không về 1 khi xóa P2. Nếu một P2 mới dùng lại generation của P2 vừa rời, lệnh cũ có thể tác động người mới.

Thay vì tìm xóa mọi bản sao lệnh ở mọi chỗ, mỗi lệnh phải chứng minh nó vẫn thuộc binding hiện tại trước khi có hiệu lực.

### 4.3. Context epoch: nơi nhận input hiện tại

Thiết bị và binding không đổi nhưng nút có thể được dùng ở gameplay, menu, màn kết quả hay suspend. Mẫu xếp trước menu không được sống lại sau khi menu đóng.

Epoch tăng khi context đổi. Mô hình dùng một epoch toàn router vì ví dụ có gameplay chung. Game cho phép P2 mở menu riêng trong khi P1 tiếp tục cần gate/epoch theo participant hoặc tầng context; không lấy cách gộp trong bài làm quy tắc cho mọi game.

### 4.4. Đóng dấu lúc xếp, kiểm lại lúc phát

| Field gói nội bộ | Ý nghĩa |
|---|---|
| `playerId` | Ô được xác định tại lúc nhận |
| `deviceId, connection` | Lần xuất hiện nguồn |
| `generation` | Lần gán nguồn cho ô |
| `epoch` | Context lúc xếp |
| `seq` | Thứ tự mẫu trong connection |
| `x, pressed` | Giá trị chụp riêng, không giữ object sống |

Không chỉ lưu device ID rồi tra owner ở dequeue. Ví dụ sai: nhận input của P2, gán nguồn sang ô khác, dequeue và tra owner mới. Mẫu chưa từng thuộc ô mới vẫn có thể làm ô ấy hành động.

```mermaid
flowchart TD
    A["Adapter nhận mẫu và handle nguồn"] --> B{"Connection hiện tại?"}
    B -- "Không" --> X["Bỏ callback cũ"]
    B -- "Có" --> C{"Có owner và gameplay context?"}
    C -- "Không" --> Y["Không tạo lệnh thế giới"]
    C -- "Có" --> D["Chụp participant, binding generation, epoch và seq"]
    D --> E["Hàng đợi hữu hạn"]
    E --> F{"Mọi định danh vẫn khớp?"}
    F -- "Không" --> Z["Bỏ route cũ"]
    F -- "Có" --> G{"Đã qua trung tính?"}
    G -- "Chưa" --> H["Giữ đầu ra bằng không"]
    G -- "Rồi" --> I["Phát trạng thái và cạnh use cho đúng ô"]
    I --> J["Mô phỏng kiểm tra luật và xác nhận kết quả"]
```

Nhánh bỏ không tự đổi avatar hoặc cấp điểm. Debug có thể đếm loại từ chối; không cần toast cho từng mẫu trục cũ.

## 5. Trung tính, cạnh nút và thứ tự mẫu

### 5.1. Đặt trục về 0 một lần chưa đủ

P2 đang giữ phải + `use` khi nối lại. Snapshot kế tiếp vẫn có thể là `x=1, pressed=true`. Nếu nhận nó như bình thường, game tự khởi động lại chuyển động và tạo cạnh nhấn mới dù người chơi chưa nhả.

Gate cần là `WAIT_NEUTRAL → READY`. Khi vừa gán/trở lại gameplay, đầu ra bằng 0 và chưa phát cạnh; chỉ mở sau snapshot đủ trung tính, và chính snapshot mở gate không phải hành động.

Mẫu dùng `abs(x) ≤ 0.10` và nút đã nhả. Deadzone chuyển động là 0.24. Đây là thông số minh họa, không là cấu hình tốt nhất cho mọi thiết bị/người chơi.

Drift 0.15 có thể khiến gate không mở. Đó không phải người chơi “làm sai”. Game cần hướng dẫn, chọn lại nguồn, hiệu chuẩn hoặc phương án thay thế. Không âm thầm sửa ngưỡng rồi tuyên bố hỗ trợ mọi phần cứng.

### 5.2. Cạnh nhấn khác trạng thái held

Với hai snapshot hợp lệ liên tiếp của cùng binding đã sẵn sàng:

`useEdge = pressedNow AND NOT pressedBefore`

Giữ nút qua năm mẫu không tạo năm cạnh. Kiểu giữ/bật-tắt/lặp thuộc tầng ý định riêng, không nên lẫn vào việc nhận chủ nguồn.

`useEdges` trong ví dụ là diagnostic route, không phải điểm. Mô phỏng còn có thể từ chối vì hết lượt, thiếu tài nguyên hay không có chậu cây. Chỉ kết quả gameplay được xác nhận mới đổi điểm.

### 5.3. Sequence không thay timestamp

Adapter cấp seq tăng trong connection để bác lặp/đảo thứ tự. Timestamp hữu ích để đo nhưng không xác định owner hoặc thay thế seq.

Ví dụ cho nhảy từ seq 1 tới seq 8 vì mẫu là snapshot đầy đủ. Nó không bảo toàn mọi nhấn rất ngắn giữa hai snapshot. Nếu cần mọi cạnh, adapter phải có kênh edge đáng tin và chính sách overflow riêng. Lấy state cuối không thể làm sự kiện đã mất xuất hiện lại.

Seq được giữ ở nguồn sau bỏ gán/gán lại trong cùng connection; mẫu cũ không trở thành mới chỉ vì mở lại màn chọn thiết bị.

### 5.4. Queue đầy là trạng thái thiết kế

Bỏ im lặng mẫu cũ có thể mất release; bỏ im lặng mẫu mới có thể giữ held mãi. Mẫu chọn:

1. Queue hữu hạn.
2. Vượt giới hạn thì hủy batch chưa phát.
3. Tăng epoch, hủy plan.
4. Đưa mọi output về 0 và yêu cầu nhả lại.
5. Trả `OVERFLOW_RESET` cho điều phối/UI.

Lựa chọn này bảo thủ nhưng gián đoạn cả hai người. Sản phẩm có thể coalesce analog và giữ queue edge/lifecycle riêng, miễn kiểm tra lại quan hệ press/release/context; không dùng “giữ mẫu cuối” cho mọi event.

## 6. Sản phẩm mẫu: P2 đổi tay cầm mà không đổi người

### 6.1. Dữ kiện và đầu ra

P1 có 2 điểm trên nguồn 7, P2 có 4 điểm trên nguồn 8. Cả hai được gán và nhả control. P2 nhấn/giữ phải + use, rồi một mẫu tiếp theo nằm trong queue. Nguồn P2 mất kết nối. Nguồn thay thế được xác nhận cho P2, dùng số 8 hoặc số 9.

Ta dequeue mẫu cũ, gọi lại callback cũ, thử giữ trước trung tính, nhả, rồi nhấn mới. Kết quả cần thấy:

- `oldQueued: STALE_ROUTE`.
- `oldCallback: STALE_CONNECTION`.
- P2 vẫn là `robot-yellow` và có 4 điểm.
- `useEdges=2`: một cạnh trước mất và một cạnh sau nhả–nhấn mới.
- `p1Unchanged=true`.

Phải chạy cả số 8 và số 9. Chỉ thử số 9 có thể để kiểm tra yếu theo numeric ID vô tình qua test.

### 6.2. Những quyết định thiết kế

**Giữ slot, không tự join.** Điểm/avatar thuộc participant; không “tặng” chúng cho gamepad mới chỉ vì nó xuất hiện.

**Thế hệ mới, không tin ID giống nhau.** Mẫu cũ phải bị loại dù numeric ID trùng.

**Stamp trước queue.** Nguồn gốc mẫu không bị giải thích lại bằng topology mới.

**Đợi trung tính.** Press nhận diện không tái sử dụng thành hành động trong thế giới.

**Score ngoài router.** Điều khiển hợp lệ không thay thế luật tương tác hoặc cấp thưởng.

**Giới hạn bộ nhớ.** Queue/plan không tăng vô hạn qua nhiều lần rút cắm. Counter tăng nhưng không lưu lịch sử connection; cần tạo lại phiên trước khi counter hết miền số an toàn, không cho quay vòng.

## 7. Chương trình JavaScript tự chứa

Dùng Node.js hiện đại hỗ trợ private class fields, chẳng hạn Node.js 18 trở lên. Sao chép toàn bộ khối mã thành `local-routes.js` và chạy `node local-routes.js`. Không có truy cập mạng, file save, engine, thiết bị hay rung. Các số 7, 8, 9 là nguồn giả lập.

`send`, `assign` và `twoPlayers` là tiện ích test. Trong engine, UI/adapter làm phần việc tương ứng. Không dùng hàm test “đề xuất rồi confirm ngay” để thay màn xác nhận thật.

```javascript
"use strict";

let checks = 0;
function ok(value, message) {
  checks++;
  if (!value) throw new Error("FAIL: " + message);
}
function eq(actual, expected, message) {
  ok(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function mustThrow(fn, message) {
  let thrown = false;
  try { fn(); } catch { thrown = true; }
  ok(thrown, message);
}
const clone = value => JSON.parse(JSON.stringify(value));
const plain = value =>
  value !== null && typeof value === "object" &&
  Object.getPrototypeOf(value) === Object.prototype;
const exactKeys = (value, keys) =>
  plain(value) &&
  Object.keys(value).sort().join(",") === keys.slice().sort().join(",");
function integer(value, low, high, name) {
  if (!Number.isSafeInteger(value) || value < low || value > high)
    throw new Error("Invalid " + name);
  return value;
}
function textId(value, name) {
  if (typeof value !== "string" || !/^[A-Za-z0-9_-]{1,32}$/.test(value))
    throw new Error("Invalid " + name);
  return value;
}
function axis(raw) {
  const deadzone = 0.24;
  const a = Math.abs(raw);
  return a <= deadzone ? 0 :
    Math.sign(raw) * (a - deadzone) / (1 - deadzone);
}

class LocalRoutes {
  #players = new Map();
  #devices = new Map();
  #plans = new Map();
  #queue = [];
  #connection = 0;
  #binding = 0;
  #ticket = 0;
  #revision = 0;
  #epoch = 1;
  #context = "gameplay";
  #limits;

  constructor({ maxPlayers = 4, maxDevices = 8,
                maxQueue = 32, maxPlans = 8 } = {}) {
    this.#limits = Object.freeze({
      maxPlayers: integer(maxPlayers, 1, 4, "maxPlayers"),
      maxDevices: integer(maxDevices, 1, 32, "maxDevices"),
      maxQueue: integer(maxQueue, 1, 128, "maxQueue"),
      maxPlans: integer(maxPlans, 1, 32, "maxPlans")
    });
  }
  #next(field) {
    const n = {
      connection: this.#connection,
      binding: this.#binding,
      ticket: this.#ticket,
      revision: this.#revision,
      epoch: this.#epoch
    }[field];
    if (!Number.isSafeInteger(n) || n >= Number.MAX_SAFE_INTEGER)
      throw new Error("Counter exhausted; recreate the session");
    return n + 1;
  }
  #changed() {
    this.#revision = this.#next("revision");
    this.#plans.clear();
  }
  #zero(p) {
    p.x = 0;
    p.pressed = false;
    p.needsNeutral = true;
  }
  #device(handle) {
    if (!exactKeys(handle, ["deviceId", "connection"])) return null;
    const d = this.#devices.get(handle.deviceId);
    return d && d.connection === handle.connection ? d : null;
  }
  #handle(d) {
    return Object.freeze({
      deviceId: d.deviceId, connection: d.connection
    });
  }
  addPlayer(playerId, avatarId, score = 0) {
    textId(playerId, "playerId");
    textId(avatarId, "avatarId");
    integer(score, 0, 1000000, "score");
    if (this.#players.has(playerId)) return "PLAYER_EXISTS";
    if (this.#players.size >= this.#limits.maxPlayers) return "FULL";
    if ([...this.#players.values()].some(p => p.avatarId === avatarId))
      return "AVATAR_IN_USE";
    this.#players.set(playerId, {
      playerId, avatarId, score, status: "unassigned",
      binding: null, x: 0, pressed: false, needsNeutral: true,
      useEdges: 0
    });
    this.#changed();
    return "JOINED";
  }
  leavePlayer(playerId) {
    const p = this.#players.get(playerId);
    if (!p) return "NO_PLAYER";
    if (p.binding) {
      const d = this.#device(p.binding.handle);
      if (d && d.owner === playerId) d.owner = null;
    }
    this.#players.delete(playerId);
    this.#changed();
    return "LEFT";
  }
  connect(deviceId) {
    integer(deviceId, 0, 65535, "deviceId");
    if (this.#devices.has(deviceId)) throw new Error("Already connected");
    if (this.#devices.size >= this.#limits.maxDevices)
      throw new Error("Device capacity reached");
    const connection = this.#next("connection");
    this.#connection = connection;
    const d = { deviceId, connection, owner: null, lastQueuedSeq: 0 };
    this.#devices.set(deviceId, d);
    this.#changed();
    return this.#handle(d);
  }
  disconnect(handle) {
    const d = this.#device(handle);
    if (!d) return "STALE_CONNECTION";
    if (d.owner !== null) {
      const p = this.#players.get(d.owner);
      this.#zero(p);
      p.binding = null;
      p.status = "missing";
    }
    this.#devices.delete(d.deviceId);
    this.#changed();
    return "DISCONNECTED";
  }
  proposeAssignment(playerId, handle) {
    const p = this.#players.get(playerId);
    const d = this.#device(handle);
    if (!p) return { result: "NO_PLAYER" };
    if (!d) return { result: "STALE_CONNECTION" };
    if (d.owner !== null && d.owner !== playerId)
      return { result: "DEVICE_IN_USE" };
    if (p.binding &&
        p.binding.handle.connection === d.connection &&
        p.binding.handle.deviceId === d.deviceId)
      return { result: "ALREADY_BOUND" };
    if (this.#plans.size >= this.#limits.maxPlans)
      return { result: "PLAN_LIMIT" };
    this.#ticket = this.#next("ticket");
    const ticket = "assign-" + this.#ticket;
    this.#plans.set(ticket, {
      playerId, handle: this.#handle(d),
      revision: this.#revision, epoch: this.#epoch
    });
    return Object.freeze({
      result: "CONFIRM_REQUIRED", ticket, playerId,
      avatarId: p.avatarId, deviceId: d.deviceId,
      connection: d.connection
    });
  }
  cancelAssignment(ticket) {
    return this.#plans.delete(ticket) ? "CANCELLED" : "STALE_PLAN";
  }
  confirmAssignment(ticket) {
    const plan = this.#plans.get(ticket);
    if (!plan) return "STALE_PLAN";
    this.#plans.delete(ticket);
    const p = this.#players.get(plan.playerId);
    const d = this.#device(plan.handle);
    if (!p || !d || plan.revision !== this.#revision ||
        plan.epoch !== this.#epoch ||
        (d.owner !== null && d.owner !== p.playerId))
      return "STALE_PLAN";
    const generation = this.#next("binding");
    if (p.binding) {
      const old = this.#device(p.binding.handle);
      if (old && old.owner === p.playerId) old.owner = null;
    }
    this.#binding = generation;
    d.owner = p.playerId;
    p.binding = Object.freeze({
      generation, handle: this.#handle(d)
    });
    p.status = "connected";
    this.#zero(p);
    this.#changed();
    return "BOUND";
  }
  unassign(playerId) {
    const p = this.#players.get(playerId);
    if (!p) return "NO_PLAYER";
    if (!p.binding) return "ALREADY_UNASSIGNED";
    const d = this.#device(p.binding.handle);
    if (d && d.owner === playerId) d.owner = null;
    p.binding = null;
    p.status = "unassigned";
    this.#zero(p);
    this.#changed();
    return "UNASSIGNED";
  }
  setContext(context) {
    if (!["gameplay", "menu", "suspended"].includes(context))
      throw new Error("Invalid context");
    if (context === this.#context) return "UNCHANGED";
    const epoch = this.#next("epoch");
    this.#context = context;
    this.#epoch = epoch;
    this.#plans.clear();
    for (const p of this.#players.values()) this.#zero(p);
    return "CONTEXT_CHANGED";
  }
  enqueue(handle, sample) {
    // sample là snapshot đầy đủ của trục và nút, không phải delta.
    if (!exactKeys(sample, ["seq", "x", "pressed"]) ||
        !Number.isSafeInteger(sample.seq) || sample.seq <= 0 ||
        !Number.isFinite(sample.x) || sample.x < -1 || sample.x > 1 ||
        typeof sample.pressed !== "boolean")
      throw new Error("Invalid sample");
    const d = this.#device(handle);
    if (!d) return "STALE_CONNECTION";
    if (sample.seq <= d.lastQueuedSeq) return "OLD_SEQUENCE";
    if (d.owner === null) return "UNASSIGNED_DEVICE";
    if (this.#context !== "gameplay") return "WRONG_CONTEXT";
    const p = this.#players.get(d.owner);
    if (!p || !p.binding) throw new Error("Broken route invariant");
    d.lastQueuedSeq = sample.seq;
    if (this.#queue.length >= this.#limits.maxQueue) {
      // Không âm thầm làm mất một cạnh nút rồi tiếp tục.
      this.#epoch = this.#next("epoch");
      this.#queue = [];
      this.#plans.clear();
      for (const player of this.#players.values()) this.#zero(player);
      return "OVERFLOW_RESET";
    }
    this.#queue.push(Object.freeze({
      playerId: p.playerId,
      deviceId: d.deviceId,
      connection: d.connection,
      generation: p.binding.generation,
      epoch: this.#epoch,
      seq: sample.seq, x: sample.x, pressed: sample.pressed
    }));
    return "QUEUED";
  }
  #deliver(e) {
    const p = this.#players.get(e.playerId);
    const d = this.#devices.get(e.deviceId);
    if (this.#context !== "gameplay" || e.epoch !== this.#epoch ||
        !p || !p.binding || !d ||
        d.connection !== e.connection ||
        d.owner !== e.playerId ||
        p.binding.generation !== e.generation ||
        p.binding.handle.deviceId !== e.deviceId ||
        p.binding.handle.connection !== e.connection)
      return "STALE_ROUTE";
    if (p.needsNeutral) {
      this.#zero(p);
      if (Math.abs(e.x) <= 0.10 && !e.pressed) {
        p.needsNeutral = false;
        return "ARMED";
      }
      return "WAIT_NEUTRAL";
    }
    p.x = axis(e.x);
    const edge = e.pressed && !p.pressed;
    p.pressed = e.pressed;
    if (edge) p.useEdges++;
    return edge ? "USE_EDGE" : "STATE";
  }
  drain() {
    const batch = this.#queue;
    this.#queue = [];
    return batch.map(e => this.#deliver(e));
  }
  view(playerId) {
    const p = this.#players.get(playerId);
    return p ? clone(p) : null;
  }
  debugCounts() {
    return {
      players: this.#players.size, devices: this.#devices.size,
      plans: this.#plans.size, queued: this.#queue.length,
      epoch: this.#epoch, revision: this.#revision
    };
  }
}

// Tiện ích test không thuộc adapter của engine.
function assign(r, playerId, handle) {
  const plan = r.proposeAssignment(playerId, handle);
  eq(plan.result, "CONFIRM_REQUIRED", "cần xác nhận rõ ô chơi");
  eq(r.confirmAssignment(plan.ticket), "BOUND", "xác nhận còn hiệu lực");
}
function send(r, handle, seq, x, pressed) {
  eq(r.enqueue(handle, { seq, x, pressed }), "QUEUED", "xếp mẫu");
  return r.drain()[0];
}
function twoPlayers(options) {
  const r = new LocalRoutes(options);
  eq(r.addPlayer("P1", "robot-blue", 2), "JOINED", "tạo P1");
  eq(r.addPlayer("P2", "robot-yellow", 4), "JOINED", "tạo P2");
  const a = r.connect(7), b = r.connect(8);
  assign(r, "P1", a);
  assign(r, "P2", b);
  eq(send(r, a, 1, 0, false), "ARMED", "P1 trung tính");
  eq(send(r, b, 1, 0, false), "ARMED", "P2 trung tính");
  return { r, a, b };
}
function reconnectCase(replacementId) {
  const { r, a, b } = twoPlayers();
  eq(send(r, b, 2, 1, true), "USE_EDGE", "P2 giữ nút");
  const p1Before = r.view("P1");
  eq(r.enqueue(b, { seq: 3, x: -1, pressed: true }),
     "QUEUED", "có mẫu cũ chờ xử lý");
  eq(r.disconnect(b), "DISCONNECTED", "mất kết nối");
  eq(r.view("P2").x, 0, "xóa trục tức thì");
  eq(r.view("P2").pressed, false, "xóa held tức thì");
  eq(r.view("P2").score, 4, "không mất điểm");
  eq(r.view("P2").status, "missing", "giữ ô thiếu thiết bị");
  const c = r.connect(replacementId);
  assign(r, "P2", c);
  eq(r.drain(), ["STALE_ROUTE"], "mẫu xếp từ binding cũ bị loại");
  eq(r.enqueue(b, { seq: 4, x: 1, pressed: true }),
     "STALE_CONNECTION", "callback còn handle cũ cũng bị loại");
  eq(r.disconnect(b), "STALE_CONNECTION",
     "callback mất kết nối cũ không phá kết nối mới");
  eq(send(r, c, 1, 1, true), "WAIT_NEUTRAL", "không hành động vì còn giữ");
  eq(send(r, c, 2, 0.11, false), "WAIT_NEUTRAL", "chưa qua ngưỡng nhả");
  eq(send(r, c, 3, 0.10, false), "ARMED", "ngưỡng nhả được tính");
  eq(send(r, c, 4, 1, true), "USE_EDGE", "nhấn mới hợp lệ");
  eq(send(r, c, 5, 1, true), "STATE", "giữ không nhân đôi cạnh");
  eq(r.view("P2").useEdges, 2, "một cạnh cũ và một cạnh mới");
  eq(r.view("P2").score, 4, "router không tự cấp điểm");
  eq(r.view("P1"), p1Before, "P1 không bị đổi danh tính/đầu vào");
  return {
    replacementId,
    player: r.view("P2").playerId,
    avatar: r.view("P2").avatarId,
    score: r.view("P2").score,
    useEdges: r.view("P2").useEdges,
    oldQueued: "STALE_ROUTE",
    oldCallback: "STALE_CONNECTION",
    p1Unchanged: true
  };
}

const sameId = reconnectCase(8);
const newId = reconnectCase(9);

// Một thiết bị không tự chiếm ô người khác.
{
  const { r, a, b } = twoPlayers();
  const before = r.view("P2");
  eq(r.proposeAssignment("P2", a).result, "DEVICE_IN_USE", "không cướp P1");
  eq(r.view("P2"), before, "từ chối không đổi P2");
  eq(r.proposeAssignment("P2", b).result, "ALREADY_BOUND", "idempotent");
  const c = r.connect(9);
  const plan = r.proposeAssignment("P2", c);
  eq(r.cancelAssignment(plan.ticket), "CANCELLED", "hủy chọn thiết bị");
  eq(r.confirmAssignment(plan.ticket), "STALE_PLAN", "không tái dùng hủy");
  eq(r.view("P2"), before, "hủy không đổi tuyến hiện tại");
  const stale = r.proposeAssignment("P2", c);
  r.connect(10); // thay đổi topology làm màn xác nhận cũ mất hiệu lực.
  eq(r.confirmAssignment(stale.ticket), "STALE_PLAN", "plan topology cũ");
}

// Thay thiết bị khi thiết bị cũ còn nối: binding generation vẫn phải đổi.
{
  const { r, a, b } = twoPlayers();
  r.enqueue(b, { seq: 2, x: 1, pressed: true });
  const c = r.connect(9);
  assign(r, "P2", c);
  eq(r.drain(), ["STALE_ROUTE"], "thay tuyến bác mẫu cũ dù nguồn còn nối");
  eq(r.enqueue(b, { seq: 3, x: 1, pressed: true }),
     "UNASSIGNED_DEVICE", "nguồn cũ đã được bỏ gán");
  eq(r.view("P1").binding.handle.connection, a.connection, "P1 giữ tuyến");
}

// Menu và quay lại gameplay không được giải phóng lệnh cũ.
{
  const { r, a } = twoPlayers();
  r.enqueue(a, { seq: 2, x: 1, pressed: true });
  eq(r.setContext("menu"), "CONTEXT_CHANGED", "vào menu");
  eq(r.view("P1").x, 0, "menu xóa trạng thái");
  eq(r.setContext("gameplay"), "CONTEXT_CHANGED", "trở lại");
  eq(r.drain(), ["STALE_ROUTE"], "mẫu trước menu hết epoch");
  eq(send(r, a, 3, 1, true), "WAIT_NEUTRAL", "nhả trước khi chơi");
  eq(send(r, a, 4, 0, false), "ARMED", "đã nhả");
  eq(send(r, a, 5, 1, true), "USE_EDGE", "cạnh mới sau menu");
  eq(r.setContext("gameplay"), "UNCHANGED", "không reset bởi cùng context");
}

// Sequence là thứ tự nguồn trong một connection, không dùng timestamp.
{
  const { r, a } = twoPlayers();
  eq(send(r, a, 8, 0, true), "USE_EDGE", "snapshot cho phép khoảng seq");
  eq(r.enqueue(a, { seq: 8, x: 0, pressed: true }),
     "OLD_SEQUENCE", "bác lặp");
  eq(r.enqueue(a, { seq: 7, x: 0, pressed: false }),
     "OLD_SEQUENCE", "bác đảo thứ tự");
  const before = r.view("P1");
  mustThrow(() => r.enqueue(a, { seq: 9, x: NaN, pressed: false }), "bác NaN");
  mustThrow(() => r.enqueue(a, { seq: 9, x: 0, pressed: 0 }), "bác sai kiểu");
  eq(r.view("P1"), before, "mẫu lỗi không làm đổi trạng thái");
  eq(send(r, a, 9, 0, false), "STATE", "seq chưa bị đốt bởi mẫu lỗi");
}

// Hàng đợi đầy: reset hữu hạn, không tự tiếp tục held input.
{
  const { r, a, b } = twoPlayers({ maxQueue: 2 });
  r.enqueue(a, { seq: 2, x: 1, pressed: true });
  r.enqueue(b, { seq: 2, x: 1, pressed: true });
  eq(r.enqueue(a, { seq: 3, x: -1, pressed: false }),
     "OVERFLOW_RESET", "tràn phải hiện thành kết quả riêng");
  eq(r.debugCounts().queued, 0, "đã xóa batch quá tải");
  eq(r.view("P1").useEdges, 0, "không phát nửa batch");
  eq(r.view("P2").useEdges, 0, "P2 cũng không phát nửa batch");
  eq(send(r, a, 4, 1, true), "WAIT_NEUTRAL", "quá tải cần nhả lại");
  eq(send(r, a, 5, 0, false), "ARMED", "rearm sau tràn");
}

// Rời ô và dùng lại tên P2 không làm lệnh cũ nhận danh tính mới.
{
  const { r, b } = twoPlayers();
  r.enqueue(b, { seq: 2, x: 1, pressed: true });
  eq(r.leavePlayer("P2"), "LEFT", "rời rõ ràng, khác mất thiết bị");
  eq(r.addPlayer("P2", "robot-green", 0), "JOINED", "tạo instance mới");
  assign(r, "P2", b);
  eq(r.drain(), ["STALE_ROUTE"], "binding toàn phiên không reset theo tên");
  eq(r.view("P2").score, 0, "không thừa kế điểm của ô đã rời");
}

// Snapshot trả ra là bản sao, không phải cửa ghi vào runtime.
{
  const { r } = twoPlayers();
  const v = r.view("P1");
  v.score = 999;
  v.binding.handle.deviceId = 99;
  eq(r.view("P1").score, 2, "view không đổi score");
  eq(r.view("P1").binding.handle.deviceId, 7, "view không đổi binding");
}

// Nhiều vòng mất/nối: registry và queue hữu hạn, callback cũ vô hiệu.
{
  const { r, a } = twoPlayers();
  let handle = r.view("P2").binding.handle;
  const p1 = r.view("P1");
  for (let i = 0; i < 300; i++) {
    eq(send(r, handle, 2, 1, true), "USE_EDGE", "cạnh trước rút");
    const old = handle;
    r.enqueue(old, { seq: 3, x: -1, pressed: true });
    eq(r.disconnect(old), "DISCONNECTED", "rút vòng");
    handle = r.connect(i % 2 ? 8 : 9);
    assign(r, "P2", handle);
    eq(r.drain(), ["STALE_ROUTE"], "batch cũ vòng");
    eq(r.disconnect(old), "STALE_CONNECTION", "disconnect cũ vòng");
    eq(send(r, handle, 1, 0, false), "ARMED", "rearm vòng");
    eq(r.view("P2").score, 4, "điểm vòng");
    eq(r.view("P1"), p1, "P1 vòng");
    eq(r.debugCounts().devices, 2, "registry không tích lũy kết nối cũ");
    eq(r.debugCounts().plans, 0, "không tích lũy plan đã xác nhận");
    eq(r.debugCounts().queued, 0, "không tích lũy batch");
    eq(r.view("P1").binding.handle.connection, a.connection, "connection P1");
  }
}

// Tương đương thứ tự giữa các nguồn độc lập; không hứa giao hoán
// giữa hai mẫu khác thứ tự trên cùng một nguồn.
function independentOrder(order) {
  const { r, a, b } = twoPlayers();
  for (const id of order) {
    const h = id === "P1" ? a : b;
    eq(r.enqueue(h, { seq: 2, x: id === "P1" ? -1 : 1, pressed: true }),
       "QUEUED", "xếp độc lập");
  }
  r.drain();
  return ["P1", "P2"].map(id => {
    const p = r.view(id);
    return [id, p.avatarId, p.score, p.x, p.pressed, p.useEdges];
  });
}
eq(independentOrder(["P1", "P2"]), independentOrder(["P2", "P1"]),
   "đổi thứ tự hai nguồn độc lập không đổi route result");

console.log(JSON.stringify({ sameId, newId, checks }, null, 2));
```

### 7.1. Kết quả dự kiến

```json
{
  "sameId": {
    "replacementId": 8,
    "player": "P2",
    "avatar": "robot-yellow",
    "score": 4,
    "useEdges": 2,
    "oldQueued": "STALE_ROUTE",
    "oldCallback": "STALE_CONNECTION",
    "p1Unchanged": true
  },
  "newId": {
    "replacementId": 9,
    "player": "P2",
    "avatar": "robot-yellow",
    "score": 4,
    "useEdges": 2,
    "oldQueued": "STALE_ROUTE",
    "oldCallback": "STALE_CONNECTION",
    "p1Unchanged": true
  },
  "checks": 4725
}
```

`checks` là số assertion của đúng chương trình in trong bài. Nó không phải số thiết bị đã thử, số lần thử người thật hoặc xác suất hệ thống không bao giờ lỗi. Nếu sửa thêm test, con số sẽ đổi.

### 7.2. Đọc mã theo đường đi dữ liệu

**Nguồn.** `connect` tạo handle có số connection mới, không tự tạo participant. Một nguồn chưa gán trả `UNASSIGNED_DEVICE` khi thử đưa input thế giới vào queue.

**Đề xuất.** `proposeAssignment` kiểm tra nguồn còn hiện diện, ô tồn tại và nguồn không thuộc ô khác. Plan chỉ giữ ý định. `cancelAssignment` không đụng binding hiện tại.

**Commit.** `confirmAssignment` kiểm tra ticket/revision/epoch rồi mới thay owner. Thế hệ binding mới làm mẫu của quan hệ cũ vô hiệu, kể cả nguồn cũ còn cắm.

**Capture.** `enqueue` kiểm tra shape, miền số, sequence và handle. Nó chụp participant/generation/epoch ngay lúc xếp. Payload được sao chép thành primitive, không giữ tham chiếu đến object input có thể bị backend tái sử dụng.

**Delivery.** `drain` xử lý batch hữu hạn. `#deliver` kiểm tra lại route vì topology có thể đổi giữa enqueue và drain. Mẫu có nguồn gốc đúng nhưng đã hết hiệu lực vẫn không được phát.

**Ý định.** Sau gate trung tính, trục được remap deadzone và nút tạo cạnh. Trong engine, kết quả này nên được đưa tới command/state input của participant tương ứng, không gọi thẳng một hàm cấp thưởng.

**Đầu ra.** `view` trả bản sao. UI có thể hiển thị binding/status mà không được ghi trực tiếp vào runtime. Trong game thật, nên tách view tối thiểu cho UI khỏi debug chứa ID kỹ thuật.

### 7.3. Những lựa chọn bảo thủ dễ bị hiểu nhầm

Mô hình hủy plan khi bất kỳ topology nào đổi. Điều này giảm nguy cơ xác nhận sai nhưng không tối ưu trải nghiệm một lobby đông. Có thể tinh chỉnh bằng dependency revision, không bằng bỏ kiểm tra plan.

Mô hình reset toàn router khi queue đầy. Điều này giữ tính chủ đích của nút nhưng có thể khiến P1 phải nhả lại vì P2 có quá nhiều mẫu. Một phiên bản sản phẩm có thể cấp budget theo nguồn, coalesce state và dành riêng chỗ cho lifecycle; phải định nghĩa rõ công bằng khi nguồn phát quá nhanh.

Mô hình không tự gán nguồn “vừa quay lại”. Khả năng backend nhận diện lại thiết bị chỉ là một tín hiệu cho chính sách game. Nếu game cho phép tự phục hồi một binding tương đương, vẫn phải vô hiệu stamp cũ, đưa input về trung tính và hiển thị ô nào được phục hồi. Chính sách này cần kiểm tra trên nền tảng đích.

Mô hình cho phép thêm participant qua API nhưng không tự lưu guest/profile. Hãy giữ việc ghép thiết bị và việc chọn nơi ghi tiến trình thành hai bước khác nhau.

## 8. Đưa hợp đồng sang engine

### 8.1. Unity Input System: dùng abstraction nhưng giữ luật phiên

`PlayerInput` là điểm tích hợp cho tập action của mỗi người; thông báo mất/lấy lại thiết bị phụ thuộc cấu hình notification. Với chế độ C# events, tài liệu mô tả `onDeviceLost` và `onDeviceRegained`. Đây là nơi gọi adapter lifecycle, không phải nơi mặc định xóa nhân vật hoặc score.

Luồng đề xuất của bài:

1. Một participant của game giữ ID riêng và tham chiếu tới input adapter.
2. Adapter nhận sự kiện lifecycle từ `PlayerInput` hoặc lớp quản lý tương ứng.
3. Game quyết định giữ slot, tạm dừng hay hiển thị khôi phục.
4. Khi pairing được chấp nhận, tạo route generation mới ở tầng game.
5. Input tới action của player được chụp thành mẫu/command của đúng participant.

Không dùng `PlayerInput.all` hoặc vị trí phần tử đang enabled làm danh sách người tham gia bền. Đừng để đổi control scheme tự động của một luồng solo vô tình quyết định quyền sở hữu trong lobby cục bộ. Khóa cấu hình theo phiên bản package, đối chiếu [PlayerInput 1.14](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html).

`InputUser` là tầng pairing thấp hơn. Nếu đã dùng `PlayerInput` làm chủ vòng đời, cần xác định chỗ duy nhất được thay pairing, tránh UI gọi tầng thấp và gameplay gọi tầng cao mà không đồng bộ. Quan hệ độc quyền trong mẫu là policy của game, không là giới hạn chung của API.

`PlayerInputManager` có các cơ chế quản lý việc join. Chọn một cơ chế join phù hợp rồi nối sự kiện của nó với mô hình participant. Đừng vừa tự join khi nhận “bất kỳ nút nào”, vừa để manager tự join cho cùng press. [PlayerInputManager 1.14](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html).

Đoạn JavaScript không phải wrapper hoàn chỉnh cho Unity. Những việc còn phải làm gồm action maps riêng, UI input modules theo người, scene lifetime và thứ tự enable/disable subscription. Các đề xuất trên là cách triển khai hợp đồng bài học, không phải đoạn cấu hình có thể sao chép nguyên sang mọi dự án.

### 8.2. Godot: không nhầm input toàn cục với input từng người

`Input` cung cấp trạng thái toàn cục. Dùng cùng tên action chứa nhiều gamepad rồi gọi một global query trong cả hai script nhân vật có thể khiến cả hai nhận cùng một nút. Cần scope theo nguồn/control hoặc action map của từng ô.

Đường event có `InputEvent.device`; adapter có thể dùng nó để tìm connection/owner hiện tại tại ranh giới capture. Tín hiệu `joy_connection_changed` cung cấp thay đổi kết nối. Hãy tách registry thiết bị và registry participant, thay vì coi event connect là một người tự join.

Một hướng là nhận event ở một router trung tâm, kiểm tra device/context, chuẩn hóa và đóng stamp. Một hướng khác là action riêng theo participant, với adapter chịu trách nhiệm lọc và rebind khi topology đổi. Dù chọn hướng nào, không trộn cả hai để cùng phát hai command cho một press.

Godot cũng nêu global input state không bị việc đánh dấu event đã handled trong cây UI làm thay đổi. Vì vậy “menu đã consume event” chưa đủ nếu gameplay vẫn polling action toàn cục. Gameplay cần gate/context riêng. Xem [Input](https://docs.godotengine.org/en/stable/classes/class_input.html) và [InputEvent](https://docs.godotengine.org/en/stable/classes/class_inputevent.html).

Deadzone và analog normalization là một trách nhiệm riêng. Khi dùng vector nhiều trục, kiểm tra độ dài đường chéo và deadzone theo API phù hợp; không kéo công thức một trục của ví dụ thành bộ chuẩn hóa hai chiều hoàn chỉnh. [Hướng dẫn gamepad Godot](https://docs.godotengine.org/en/stable/tutorials/inputs/controllers_gamepads_joysticks.html).

### 8.3. Ranh giới adapter phải được viết thành hợp đồng

Trước khi kết nối engine, trả lời bằng văn bản:

| Câu hỏi | Câu trả lời cần có |
|---|---|
| Callback nguồn cũ được nhận diện bằng gì? | Lifecycle handle do adapter giữ, không chỉ số thiết bị mới nhất |
| Control nào là sample đầy đủ? | Trục/nút nào được lấy cùng nhau và ở tick nào |
| Cạnh nhấn ngắn có cần được bảo toàn? | Nếu có, kênh edge và budget riêng |
| Menu nào chặn ai? | Toàn phiên hay từng participant |
| Ai được thay pairing? | Một chủ sở hữu duy nhất |
| Sau focus loss cần làm gì? | Hủy/gate/nhả, không tự catch-up input |
| Khi backend nhận lại nguồn tương đương? | Kiểm tra policy và tạo generation mới |
| Khi unknown source phát input? | Luồng join/nhận diện, không đi thẳng vào gameplay |

Nếu adapter không thực hiện được một cam kết, thay đổi policy hoặc phạm vi chứng minh. Không bổ sung một comment “đã an toàn” vào router rồi bỏ qua phần không quan sát được ở nền tảng.

## 9. Từ độc quyền đơn giản đến cấu hình nhiều nguồn

### 9.1. Bàn phím và chuột là một nhóm có chủ

Nếu cùng một người dùng bàn phím để di chuyển và chuột để chọn, group gán có thể gồm hai nguồn. Phải định nghĩa:

- Mất chuột có làm ô hoàn toàn mất khả năng tương tác không?
- Người chơi có thể chọn một ánh xạ không dùng chuột không?
- Một nút keyboard có được nhận diện như join trong khi keyboard đã thuộc group không?
- Menu và gameplay dùng cùng group nhưng có context nào khác?
- Thay một thành phần làm generation cả group đổi hay chỉ kênh đó?

Một thiết kế đơn giản là group có ID và generation riêng; input chụp cả source connection lẫn group binding. Không dùng một ID tùy ý “keyboardMouse=0” rồi bỏ qua lifecycle hai thành phần.

### 9.2. Bàn phím chia đôi không được bảo vệ chỉ bằng device ID

Nếu P1 dùng WASD, P2 dùng phím mũi tên, cả hai đến từ một keyboard. Độc quyền phải định nghĩa theo tập control hoặc logical partition, không theo physical source.

Giữ mapping disjoint cho những command riêng, hoặc có policy rõ khi hai binding trùng. Phím mở menu toàn cục cần một chủ điều phối, không vừa pause toàn game vừa activate nút của P2. Việc hệ điều hành gộp nhiều keyboard hay giới hạn rollover là vấn đề nền tảng; mô hình logic không chứng minh phần cứng nhận được mọi tổ hợp.

### 9.3. Nhiều nguồn hỗ trợ một người

Đổi từ một nguồn sang một nhóm không có nghĩa cộng boolean tùy tiện. Nếu cả hai nguồn đang giữ use rồi một nguồn nhả, trạng thái hợp nhất vẫn phải phản ánh nguồn còn giữ. Nếu lấy release cuối làm release toàn action, một thiết bị có thể hủy ý định của thiết bị khác.

Cần chọn phép hợp nhất:

- Boolean held có thể là OR trên nguồn đang hợp lệ.
- Analog có thể ưu tiên nguồn hoạt động, chọn độ lớn lớn nhất hoặc gộp có giới hạn.
- Edge được tạo từ state hợp nhất hoặc từ command nguồn với policy chống lặp.
- Một control nhả không được xóa trạng thái của mọi nguồn.

Sự lựa chọn phụ thuộc gameplay và cách điều khiển thay thế. Không có một phép gộp phổ quát. Mẫu một gamepad giúp ta nhìn rõ ownership trước khi giải bài toán nhiều nguồn.

### 9.4. Một thiết bị dùng theo lượt

Hotseat có thể dùng một nguồn cho nhiều participant về mặt danh sách, nhưng tại mỗi thời điểm chỉ một lượt được quyền tạo command. Turn generation phải nằm trong stamp tương tự context epoch. Nhấn lúc kết thúc lượt không được trở thành hành động mở đầu lượt sau.

Nếu UI yêu cầu xác nhận “đã chuyển tay cầm”, press đó thuộc context handoff; sau handoff vẫn cần trung tính trước gameplay. Một physical device không tự biết ai đang cầm.

## 10. Hiển thị danh tính để người chơi tự kiểm tra

Một bảng pairing rõ không chỉ ghi “Controller 1”. Nên hiển thị đồng thời ô, avatar và trạng thái đủ hiểu:

- “P2 · Robot vàng · Chưa gán thiết bị”.
- “P2 · Robot vàng · Đã nhận, hãy nhả các nút”.
- “P2 · Robot vàng · Sẵn sàng”.
- “P2 · Robot vàng · Mất kết nối, 4 điểm được giữ”.

Màu chỉ là tín hiệu bổ sung. Dùng chữ P1/P2, biểu tượng/mẫu hình hoặc nhãn tên tự chọn không trùng để phân biệt. Không bắt người chơi đọc số connection nội bộ.

Cho phép hủy nhận diện và quay lại cách điều khiển hiện có. Một thiết bị trợ năng có thể không có đúng nút ghi trên tài liệu gamepad tiêu chuẩn; UI nên diễn đạt theo action và hỗ trợ ánh xạ phù hợp. Việc mô hình có nhãn chữ không chứng minh UI đã dùng được với trình đọc màn hình.

Các thông báo thừa cũng gây hại. Một stream analog không gán có thể gửi hàng trăm mẫu. Đừng làm UI hoặc narration đọc liên tục “thiết bị chưa gán”. Chuyển thành trạng thái ổn định và thông báo một lần theo thay đổi có ý nghĩa.

Đối với game cùng màn hình, có thể cần menu riêng của từng người hoặc một lobby owner. Điều này là policy của phiên. “Tay cầm nào nhấn gần nhất thì điều khiển toàn bộ menu” dễ làm người khác mất focus; không nên áp dụng vô thức từ thiết kế solo.

## 11. Chẩn đoán và bộ kiểm thử

### 11.1. Log nguồn gốc, không ghi mọi lần polling

Một record chẩn đoán hữu ích có loại sự kiện, participant, connection, binding generation, context epoch, seq và lý do từ chối. Không cần log raw input liên tục hoặc dữ liệu hồ sơ người thật để tìm lỗi route.

Ví dụ:

`P2 / connection 3 / binding 4 / epoch 1 / seq 3 / ARMED`

và

`P2 / connection 2 / binding 2 / epoch 1 / seq 3 / STALE_ROUTE`

Hai dòng này cho biết mẫu bị bác đúng do thuộc quá khứ. “P2 không nhận input” không có provenance thì không phân biệt được stale callback, chưa qua trung tính và một action map bị tắt.

Log phải có giới hạn vòng hoặc sampling. Counter tăng không đồng nghĩa cần lưu mọi bản ghi vĩnh viễn. Mẫu code chỉ giữ live registry, plan còn chờ và queue hữu hạn.

### 11.2. Ma trận kiểm tra tối thiểu

| Nhánh | Bất biến cần kiểm |
|---|---|
| Hai nguồn cùng loại | Không route theo tên mẫu thiết bị |
| P2 mất khi giữ nút | Input P2 trung tính ngay, score/avatar giữ |
| Nối lại cùng numeric ID | Mẫu/callback cũ vẫn bị bác |
| Nguồn thay thế mang ID khác | Chỉ P2 đổi binding |
| Đổi nguồn cũ còn nối | Connection cũ không đủ quyền nếu binding đã đổi |
| Hủy xác nhận | Binding hiện tại không thay |
| Plan cũ sau topology đổi | Không commit được |
| Mở/đóng menu | Mẫu trước menu không sống lại |
| Rời rồi dùng lại tên P2 | Generation mới không nhận lệnh của instance cũ |
| Duplicate/out-of-order seq | Không tạo lại cạnh |
| Queue đầy | Kết quả riêng, không áp nửa batch âm thầm |
| Chạy nhiều vòng rút/nối | Registry/plan/queue hữu hạn |

Mỗi test kiểm input **và** state không được phép đổi. Ví dụ reconnect chỉ assert “P2 nhận nút lại” là quá yếu; phải assert cả “P1 không đổi”, “điểm không tăng từ router” và “lệnh cũ không tác động”.

### 11.3. Phần phải thử bằng build và thiết bị thật

Kiểm tra ít nhất các nhóm điều kiện thực sự nằm trong phạm vi hỗ trợ:

- Hai gamepad cùng mẫu cắm đồng thời.
- Mất/nối khi nút hoặc stick còn giữ.
- Thay gamepad bằng một loại/layout khác.
- Mở menu, chuyển focus, suspend/resume theo nền tảng.
- Trình tự disconnect, action cancellation và device regain thực tế.
- Cấu hình keyboard–mouse hoặc thiết bị hỗ trợ đã công bố.
- Tên, biểu tượng và prompt đọc được với ngôn ngữ/font/cỡ chữ đích.
- Không tự đổi quyền sở hữu khi có input từ nguồn chưa gán.

Mô hình không thực hiện các kiểm tra này. Hãy ghi phần cứng, hệ điều hành, phiên bản engine/package, kịch bản và kết quả. Không biến một dòng “PASS 4725” thành nhãn tương thích phần cứng.

## Lỗi thường gặp và cách sửa

| Triệu chứng / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cần kiểm lại |
|---|---|---|
| Rút P1 thì nguồn P2 thành P1 | Dùng chỉ số mảng thiết bị; reindex chuyển nhầm owner | Giữ registry participant độc lập, route theo binding |
| Hai robot cùng đi | Global action polling hoặc shared state; hai thực thể nhận cùng ý định | Scope nguồn/action theo participant và tách state instance |
| Tay cầm mới chiếm người đang chơi | Auto-assign theo input gần nhất; nguồn chưa xác nhận đổi quyền | Chỉ đề xuất ở luồng join/rebind có owner rõ |
| Nối lại lập tức tương tác | Dùng press nhận diện làm use; tạo hành động ngoài chủ đích | Context gate và neutral barrier |
| Chỉ lỗi khi ID được dùng lại | Chỉ so numeric device ID; callback thuộc lần kết nối cũ được tin nhầm | Connection handle và binding generation |
| Input cũ tới người mới | Tra owner ở dequeue; mẫu quá khứ bị gán cho owner hiện tại | Chụp owner/generation lúc enqueue |
| Disconnect cũ làm mất nguồn mới | Lifecycle callback không gắn connection; lần mất cũ xóa tuyến mới | Kiểm handle trước khi xóa registry |
| Hủy popup vẫn mất nguồn cũ | Mutation ở bước đề xuất; hủy không khôi phục được tuyến cũ | Chỉ thay binding trong commit được kiểm lại |
| Từ menu trở lại bị chạy tiếp | Queue/context held cũ; thao tác trước menu sống lại | Epoch mới, output trung tính và rearm |
| Không thoát được “hãy nhả” | Drift vượt release threshold; gate không mở dù ý định đã nhả | Chẩn đoán/hiệu chuẩn hoặc lựa chọn nguồn, không quy lỗi người chơi |
| Mất release sau lag | Queue drop không có policy; mất release có thể giữ held | Tách state/edge hoặc reset có báo, kiểm press–release |
| Mỗi lần nối lại tăng bộ nhớ | Lưu vô hạn handle/plan/log; bộ nhớ tăng theo lịch sử | Live maps hữu hạn, cancel/invalidate, ring buffer nếu cần |
| Lưu sai hồ sơ | Đồng nhất thiết bị với account; ghi nhầm nơi lưu tiến trình | Tách profile selection khỏi participant/binding |
| Người chơi không biết ai đang điều khiển | Chỉ dùng màu hoặc số nguồn kỹ thuật; người chơi khó kiểm tra owner | P1/P2, avatar, nhãn chữ và trạng thái ổn định |

Đừng sửa mọi triệu chứng bằng cách “reset toàn bộ game”. Reset che được lỗi nhưng có thể làm mất điểm, lựa chọn hoặc tiến trình không liên quan. Cần xác định tầng nào đã mất hiệu lực và reset đúng phần thuộc tầng đó.

## Bài thực hành

Mỗi bài dưới đây độc lập. Nếu dùng mã mẫu, tạo instance router mới theo dữ kiện của từng bài; không lấy score/seq/binding còn lại từ bài trước.

### Bài 1 — Chọn khóa danh tính

Một game có hai người cùng chọn asset `gardener_robot`. Ô P1 dùng instance `r-a`, ô P2 dùng instance `r-b`. Nguồn runtime 7 và 8 đều có tên hiển thị “Garden Pad”. P2 là khách, còn P1 chọn hồ sơ `profile-alan`.

Lập bảng ít nhất năm loại định danh/trạng thái và vị trí lưu hợp lý. Trả lời:

1. Field nào dùng route input?
2. Field nào có thể dùng tìm avatar instance?
3. Có được dùng tên “Garden Pad” làm khóa gán độc quyền không?
4. Khi nguồn 8 mất, những field nào phải giữ và field nào mất hiệu lực?
5. Có được tự ghi tiến trình của P2 vào `profile-alan` chỉ vì cùng máy không?

### Bài 2 — Cùng số thiết bị, khác nguồn gốc

Khởi tạo hai người như `twoPlayers()`: score P1=2, P2=4; cả hai đã sẵn sàng. Với handle cũ của nguồn 8:

- seq 2: `x=1, pressed=true` và drain.
- seq 3: `x=-1, pressed=true`, chỉ enqueue.
- Disconnect nguồn 8; connect lại số 8 rồi xác nhận cho P2.
- Drain mẫu còn chờ.
- Gửi callback với handle cũ, seq 4.
- Handle mới lần lượt gửi: seq 1 `x=0.11, false`; seq 2 `x=0.10, false`; seq 3 `x=1, true`.

Ghi kết quả từng giai đoạn, `useEdges`/score/avatar cuối của P2 và điều phải so với snapshot P1. Không viện lý do “cùng số 8 nên vẫn là cùng binding”.

### Bài 3 — Thay nguồn mà không rút nguồn cũ

Tạo `twoPlayers()` mới. Enqueue từ nguồn 8 seq 2 `x=1, pressed=true` nhưng chưa drain. Connect nguồn 9, đề xuất và xác nhận nó cho P2. Sau đó:

1. Drain.
2. Gửi từ nguồn 8 seq 3 `x=1, pressed=true`.
3. Gửi nguồn 9 seq 1 trung tính, rồi seq 2 `x=-1, pressed=true`.

Cho biết connection generation có đủ để chặn mẫu đã xếp từ nguồn 8 không, kết quả các thao tác và số cạnh P2. Giải thích vì sao P1 không cần mất binding chỉ vì P2 thay nguồn.

### Bài 4 — Queue quá tải

Dùng `twoPlayers({maxQueue:2})` mới. Chưa drain các mẫu sau:

- P1 seq 2 `x=1, pressed=true`.
- P2 seq 2 `x=-1, pressed=true`.
- P1 seq 3 `x=0, pressed=false`.

Tính kết quả enqueue thứ ba, số mẫu còn queue và số cạnh đã phát. Sau đó P1 gửi/drain seq 4 `x=1,true`, seq 5 `x=0,false`, seq 6 `x=1,true`. Cho kết quả và state cần giữ của P2. Nêu một đánh đổi của chính sách reset toàn router.

### Bài 5 — Ngưỡng nhả khác deadzone

Một ô đang ở READY, chạy từng mẫu qua `axis` của mã. Tính đầu ra với raw `0.24`, `0.62`, `-0.62` và `0.10`.

Sau khi context đổi rồi trở lại gameplay, cùng ô chưa qua trung tính. Nếu snapshot `x=0.11, pressed=false` tới trước `x=0.10, pressed=false` thì mẫu nào mở gate? Tại sao một trục cho đầu ra chuyển động bằng 0 vẫn có thể chưa đủ điều kiện rearm?

Đưa một cách giải thích UI hoặc lựa chọn phục hồi cho thiết bị có drift, thay vì tự khẳng định mọi gamepad dùng được.

### Bài 6 — Thiết kế một bàn phím chia đôi

P1 muốn WASD và F; P2 muốn phím mũi tên và Enter. Escape mở menu chung. Đây là keyboard nguồn vật lý chung, không phải hai gamepad.

Viết thiết kế ngắn gồm:

- Khóa nào thể hiện partition/participant thay vì tạo hai physical device giả.
- Bảng control–action–context, cách phát hiện một phím vô tình bị gán vào hai action gameplay của hai người.
- Ai sở hữu Escape, cách chặn command thế giới sau mở/đóng menu.
- Cách hủy hoặc đổi mapping và khi nào tăng generation.
- Ít nhất bốn test logic và hai test cần phần cứng/UI thật.

Không tuyên bố chương trình `LocalRoutes` hiện tại đã hỗ trợ partition chỉ bằng truyền thêm một numeric ID.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** Có thể dùng bảng:

| Dữ kiện | Vai trò | Vòng đời |
|---|---|---|
| P1/P2 | Participant trong phiên | Đến khi leave/end session |
| `r-a`/`r-b` | Avatar instance | Instance thế giới/lượt |
| `gardener_robot` | Asset/loại ngoại hình | Catalog nội dung |
| `7,connection-a`/`8,connection-b` | Nguồn runtime | Lần kết nối |
| Binding generation | Quyền nguồn → participant | Một lần gán |
| `profile-alan`/`guest` | Đích lưu được chọn | Chính sách hồ sơ |

Route cần handle + binding/participant/context hợp lệ; tìm thực thể bằng instance ID. Tên thiết bị không đủ độc quyền. Mất nguồn 8 làm connection/binding hoạt động hết hiệu lực và input về 0; P2, `r-b` và trạng thái gameplay cần giữ theo policy. Không được tự ghi khách P2 vào hồ sơ P1.

**Bài 2.** Seq 2 cũ sinh `USE_EDGE`, P2 có một cạnh. Mẫu seq 3 xếp trước khi mất trở thành `STALE_ROUTE` khi drain sau gán lại. Callback giữ handle cũ trả `STALE_CONNECTION`. Với handle mới: seq 1 trả `WAIT_NEUTRAL`, seq 2 `ARMED`, seq 3 `USE_EDGE`. Cuối: `useEdges=2`, score=4, avatar `robot-yellow`. Snapshot P1 phải bằng snapshot trước mất nguồn, không chỉ có score bằng 2.

**Bài 3.** Drain trả `["STALE_ROUTE"]`. Nguồn 8 vẫn connected nên connection stamp riêng không đủ diễn tả quyền đã thay. Binding generation/owner hiện tại mới bác đúng lệnh cũ. Mẫu mới từ nguồn 8 trả `UNASSIGNED_DEVICE`; nguồn 9 trung tính trả `ARMED`, nhấn mới trả `USE_EDGE`. P2 có một cạnh, score vẫn 4. Binding P1 không thay. Mất connection và đổi binding là hai sự kiện khác nhau.

**Bài 4.** Enqueue thứ ba trả `OVERFLOW_RESET`, queue bằng 0, cạnh cả hai bằng 0 vì chưa drain hai mẫu đầu. Mẫu P1 seq 4 trả `WAIT_NEUTRAL`, seq 5 `ARMED`, seq 6 `USE_EDGE`; P1 có một cạnh nhưng score vẫn 2. P2 giữ score/avatar/binding nhưng needsNeutral=true và output bằng 0. Đánh đổi: sự cố queue có thể buộc người không gây quá tải cũng phải nhả lại; giải pháp khác cần budget/coalescing cụ thể và test lại edge/lifecycle.

**Bài 5.** Deadzone 0.24 cho lần lượt `0, 0.5, -0.5, 0`. Với raw 0.62: `(0.62−0.24)/(1−0.24)=0.5`. Ngưỡng rearm là 0.10, nên raw 0.11 dù nằm trong deadzone chuyển động vẫn chưa mở gate. Raw 0.10 và nút nhả mở gate; nó không tạo cạnh use. UI có thể nói “Chưa về trung tính, chọn hiệu chuẩn hoặc thiết bị khác”, đi cùng lựa chọn điều khiển thay thế đã thật sự hỗ trợ. Không tự coi drift là input chủ đích hay lỗi người chơi.

**Bài 6.** Bảng mapping tối thiểu có thể là:

| Control / partition | Action | Context và owner |
|---|---|---|
| WASD / P1 | Di chuyển P1 | Gameplay của partition P1 |
| F / P1 | Use P1 | Gameplay của partition P1 |
| Phím mũi tên / P2 | Di chuyển P2 | Gameplay của partition P2 |
| Enter / P2 | Use P2 | Gameplay của partition P2 |
| Escape / chung | Mở hoặc đóng menu | Điều phối phiên, không đồng thời phát use |

Trước commit, kiểm giao nhau của tập control đang cùng context; F bị đưa thêm vào Use P2 phải trả xung đột, không ghi đè âm thầm. Hủy chỉ bỏ proposal, không đổi mapping đã commit. Một phương án là route theo `keyboardConnection + partitionId`, mapping revision và context; không sửa physical ID của backend. Các tập WASD/F và arrows/Enter thuộc hai partition disjoint. Escape chỉ tạo command menu của điều phối chung, không phát `use`. Context đổi vô hiệu stamp cũ và yêu cầu neutral của control liên quan. Thay mapping chỉ commit sau xác nhận, tăng generation của partition bị ảnh hưởng; policy trùng phím phải từ chối hoặc có phép hợp nhất công khai.

Bốn test logic gợi ý: nhấn F không phát P2; Enter không phát P1; hủy remap không đổi tuyến; input xếp trước Escape không tác động sau đóng menu. Có thể thêm test thay mapping khi còn held và kiểm old generation. Hai test thực tế: keyboard rollover cho tổ hợp hai người và điều hướng/focus/prompt trên build đích với người dùng phù hợp. Logic đúng không chứng minh bàn phím thật báo đủ phím hoặc UI đọc được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thứ tự gamepad trong danh sách không nên quyết định P1/P2?
2. Connection generation và binding generation giải hai vấn đề khác nhau nào?
3. Vì sao đóng stamp ở dequeue là quá muộn?
4. Có phải thấy `pressed=false` là đủ để cho ô đi lại ngay?
5. Vì sao router đếm use edge nhưng không thay score?
6. Xác nhận ticket có chứng minh đúng con người đang cầm tay cầm không?
7. Một numeric ID không đổi có làm test binding generation dư thừa không?
8. Chương trình 4.725 assertion không chứng minh điều gì về Unity/Godot và phần cứng?

<details>
<summary>Gợi ý trả lời các câu tự kiểm tra</summary>

1. Danh sách phần cứng có thể thêm/bớt/đổi thứ tự, trong khi participant có vòng đời riêng. Reindex không phải một quyết định chuyển quyền.
2. Connection nhận biết lần xuất hiện của nguồn; binding nhận biết lần nguồn được giao quyền tới một ô. Nguồn có thể còn nối nhưng quan hệ gán đổi.
3. Topology có thể đổi sau nhận mẫu. Tra owner mới sẽ gán lại quá khứ cho participant chưa từng phát mẫu đó.
4. Gate còn kiểm analog trung tính và context/binding hợp lệ. Trong ví dụ raw 0.11 chưa qua ngưỡng nhả dù output sau deadzone có thể bằng 0.
5. Một edge chỉ là ý định được route; mô phỏng còn kiểm mục tiêu, tài nguyên và lượt. Score phải đến từ kết quả được xác nhận.
6. Không. Ticket kiểm proposal của model còn hiệu lực, không xác thực danh tính vật lý hoặc tài khoản.
7. Không. Cùng nguồn vẫn có thể bị bỏ gán hoặc đổi owner/participant. Test cùng số ID là một nhánh quan trọng chứ không là bằng chứng không cần generation.
8. Không chứng minh native callback order, phần cứng, actual pairing configuration, latency, font/focus/narration, actual accessibility hay hồ sơ/persistence. Những ranh giới ấy cần test riêng.

</details>

## Checklist nghiệm thu

Trước khi đưa vào một prototype nhiều người cục bộ, kiểm từng hợp đồng và ghi bằng chứng:

- [ ] Vẽ được tuyến nguồn → binding → participant → avatar; profile/guest là đích lưu được chọn riêng, không suy từ tay cầm.
- [ ] Từ chối nguồn đã thuộc ô khác; gán lại chỉ có hiệu lực sau xác nhận còn đúng ticket, revision và context.
- [ ] Hủy proposal giữ nguyên tuyến hiện tại và không tạo use edge hoặc thay đổi score.
- [ ] Rút P2 lúc giữ nút đưa output P2 về 0 ngay, nhưng giữ participant, avatar và score theo policy đã công bố.
- [ ] Input và callback cũ mang numeric ID được tái dùng đều bị bác; thử cả cùng ID và nguồn thay thế khác ID.
- [ ] Mỗi mẫu giữ participant, connection, binding generation, epoch và giá trị riêng từ lúc enqueue; không tra lại owner để diễn giải quá khứ.
- [ ] Sau rebind, đổi context hoặc overflow, gate chỉ mở khi nút đã nhả và analog đạt ngưỡng rearm; mẫu mở gate không phát hành động.
- [ ] Rời rồi dùng lại tên ô không tái sử dụng binding generation; callback disconnect cũ không xóa nguồn mới.
- [ ] Queue, plan và registry có giới hạn; test overflow không phát nửa batch, test nhiều vòng reconnect không tăng lịch sử vô hạn.
- [ ] So toàn bộ snapshot P1 trước/sau sự cố P2; score chỉ đổi bởi mô phỏng đã xác nhận, không do router hoặc view.
- [ ] UI hiển thị P1/P2, avatar và trạng thái trung tính/mất nguồn bằng nhãn ngoài màu; menu có owner và barrier rõ, view không ghi vào runtime.
- [ ] Phân biệt test logic đã chạy với kiểm tra engine, phần cứng, callback native, drift, font/focus/narration và người dùng còn phải thực hiện trên build đích.

Một adapter đạt các điều trên trong mô hình mới là đầu vào tốt cho prototype. Bước sau là kiểm hợp đồng đó trong engine và thiết bị đích, không phải thêm tính năng để che lỗi route.

## Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Unity được dẫn theo Input System 1.14.2 tại nhánh 1.14; Godot dùng tài liệu stable được kiểm tra tại thời điểm đọc. Khóa engine/package của dự án trước khi áp dụng API. Mã `LocalRoutes`, số liệu nhà kính, thông số ngưỡng và bài tập là ví dụ tự xây dựng, không sao chép pipeline của các nguồn.

1. [Unity Input System 1.14 — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html): điểm tích hợp input theo player và thông báo device lost/regained; đọc đúng notification behavior.
2. [Unity Input System 1.14 — InputUser](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.Users.InputUser.html): pairing nguồn/user, bao gồm trường hợp một nguồn có thể gán cho nhiều user. Độc quyền trong bài là policy của game.
3. [Unity Input System 1.14 — PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html): quản lý các luồng join ở tầng engine; không thay thế identity model của trò chơi.
4. [Godot — Input](https://docs.godotengine.org/en/stable/classes/class_input.html): trạng thái global, `joy_connection_changed` và truy vấn gamepad; phân biệt event propagation với global state.
5. [Godot — InputEvent](https://docs.godotengine.org/en/stable/classes/class_inputevent.html): field nguồn thiết bị trên event; phải ghép với context/ownership của game.
6. [Godot — Controllers, gamepads, and joysticks](https://docs.godotengine.org/en/stable/tutorials/inputs/controllers_gamepads_joysticks.html): input actions, analog/deadzone và khác biệt nền tảng; không bảo đảm mọi thiết bị ở mọi build.
7. [SDL3 — SDL_GetGamepadID](https://wiki.libsdl.org/SDL3/SDL_GetGamepadID): nghĩa của gamepad instance ID. Không dùng nó làm định danh hồ sơ hoặc bằng chứng người cầm.
