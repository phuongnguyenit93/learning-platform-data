# Thiết kế đổi phím và cấu hình độ nhạy

> **Trọng tâm bài học:** thiết kế đổi phím và độ nhạy như một giao dịch có thể xem trước, hủy và kiểm chứng khi quay lại gameplay. **Nguyên tắc cốt lõi:** chỉ bàn giao cấu hình hợp lệ tại một ranh giới rõ ràng; không biến phím đang giữ, bản nháp hoặc phản hồi lưu chưa xác nhận thành ý định chơi mới.

Đổi phím không chỉ là thay `KeyE` bằng `KeyJ`. Người chơi phải còn khả năng mở cài đặt, hiểu phím mới làm gì, hủy một lựa chọn nhầm và quay lại game mà không vô tình thực hiện hành động. Tương tự, thanh “độ nhạy” chỉ có ý nghĩa khi biết nó biến đổi đại lượng nào: độ dời con trỏ, tốc độ quay từ cần analog, vùng chết hay đường đáp ứng.

Bài học xây dựng một lõi cài đặt cho nguyên mẫu giao kiện cục bộ. Lõi minh họa thao tác đổi phím theo giao dịch, xử lý xung đột, thử độ nhạy, lưu cấu hình và bàn giao lại đầu vào. Các giá trị số, miền tham số và chính sách xung đột trong bài là lựa chọn dạy học, không phải giá trị tối ưu cho mọi trò chơi.

## Mục tiêu học tập

- Tách định danh hành động, định danh điều khiển và nhãn hiển thị để đổi phím không làm đổi luật chơi.
- Thiết kế phiên bắt phím có chờ thả, hủy, xác nhận xung đột và phạm vi tiếp nhận rõ ràng.
- Phân biệt hệ số trên độ dời chuột với tốc độ quay từ cần analog, kèm đơn vị và vị trí dùng delta time.
- Quản lý bản nháp, áp dụng, lưu và khôi phục mặc định mà không để cấu hình dở dang trở thành cấu hình đang chơi.
- Lập phép thử cho phím bị giữ, lưu lỗi, hồ sơ hỏng và thay đổi cấu hình khi quay lại gameplay.

## 1. Xác định hợp đồng của một mục cài đặt

### Hành động, điều khiển và nhãn là ba lớp khác nhau

Một luật giao kiện cần biết người chơi yêu cầu `interact`, không cần biết yêu cầu đến từ `E`, nút phía nam của tay cầm hay nút cảm ứng. Vì vậy, luồng dữ liệu nên có dạng:

```mermaid
flowchart LR
    D["Sự kiện thiết bị và người chơi"] --> C["Chọn ngữ cảnh đang nhận đầu vào"]
    C --> B["Binding đang có hiệu lực"]
    B --> A["Hành động có ngữ nghĩa"]
    A --> G["Luật xác nhận yêu cầu"]
    B --> L["Nhãn hoặc biểu tượng hướng dẫn"]
    S["Bản nháp cài đặt"] --> V["Kiểm tra và áp dụng nguyên khối"]
    V --> B
    V --> P["Hồ sơ được lưu theo phiên bản"]
```

Một bản ghi có thể cần các trường sau:

| Dữ kiện | Ví dụ | Vai trò |
|---|---|---|
| Action ID ổn định | `player.interact` | Được luật và hệ thống hướng dẫn tham chiếu |
| Binding ID ổn định | `interact.keyboard.primary` | Chỉ đúng ô đang đổi, kể cả khi thứ tự hàng thay đổi |
| Định danh điều khiển | `keyboard:KeyE` | Được adapter đối chiếu với sự kiện thiết bị |
| Nhãn theo thiết bị/bố cục | Chữ trên phím hoặc biểu tượng | Giúp người chơi nhận ra điều phải bấm |
| Ngữ cảnh | `gameplay`, `inventory`, `menu` | Quyết định hai binding có thể tranh nhau hay không |
| Người chơi/hồ sơ | `local-player-1` | Tránh người thứ hai sửa cấu hình của người thứ nhất |
| Phiên bản schema | `1` | Chọn cách đọc và di chuyển dữ liệu đã lưu |

Không lưu mỗi dòng chữ “Nhặt: E” rồi dùng nó như khóa nghiệp vụ. Bản dịch, cách sắp hàng và ký hiệu thiết bị đều có thể đổi mà hành động vẫn là hành động cũ.

Trên web, `KeyboardEvent.code` mô tả vị trí phím, không phải ký tự được tạo ra. Nếu một game chọn cách bố trí vật lý, không nên tự đổi `KeyQ` thành nhãn “Q” trên mọi bàn phím. Việc hiển thị có thể dùng ánh xạ bố cục khi API hỗ trợ, hoặc một nhãn dự phòng được giải thích rõ; không làm tính năng đổi phím phụ thuộc hoàn toàn vào API ánh xạ đó. Xem [MDN về `code`](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code) và [MDN về `getLayoutMap()`](https://developer.mozilla.org/en-US/docs/Web/API/Keyboard/getLayoutMap).

### Xung đột được xét trên phạm vi hoạt động

Cùng phím `E` có thể là tương tác trong gameplay và xác nhận trong một menu đã chiếm toàn bộ đầu vào. Điều đó không nhất thiết là lỗi. Ngược lại, `move_left` và `interact` cùng nhận `E` trong một ngữ cảnh có thể khiến nhân vật vừa bước vừa giao kiện.

Cần chốt ít nhất:

- Những ngữ cảnh nào có thể cùng hoạt động?
- Hành động nào độc quyền và hành động nào được phép dùng chung?
- Phím đơn có xung đột với tổ hợp chứa nó không?
- Nhiều người chơi được ghép với thiết bị theo quy tắc nào?
- Một hành động có bao nhiêu ô binding thay thế?

Mẫu trong bài cố ý thu hẹp: ba hành động gameplay, mỗi hành động có một phím bàn phím và không được trùng nhau. Điều hướng menu là đường riêng, không thuộc bảng này. Từ đó có thể triển khai giao dịch đổi chỗ dễ kiểm chứng trước khi hỗ trợ nhiều slot hoặc tổ hợp phím.

## 2. Bắt phím là một phiên tương tác có vòng đời

### Không bắt ngay sự kiện vừa mở hộp thoại

Giả sử người chơi giữ `E` để mở menu rồi chọn “Đổi phím tương tác”. Nếu hệ thống dùng trạng thái đang giữ làm ứng viên, nó có thể tự gán lại `E` mà người chơi chưa chọn gì. Nút chuột vừa bấm vào hàng cài đặt cũng có thể bị nhận nhầm làm phím mới.

Một phiên bắt phím rõ ràng có các mốc:

1. Tạm ngừng định tuyến hành động gameplay, xóa các cạnh nhấn đang chờ.
2. Ghi nhận các điều khiển đang giữ hoặc yêu cầu adapter cung cấp snapshot đầu vào.
3. Chờ chúng trở về trung tính trước khi nhận một thao tác mới.
4. Chỉ nhận loại điều khiển được phép cho ô đang đổi.
5. Trình bày ứng viên và xung đột, không sửa cấu hình đang chơi ngay.
6. Hủy hoặc cập nhật bản nháp nguyên khối.
7. Khi rời menu, chặn các phím vẫn đang giữ cho tới khi nhận lần thả tương ứng.

Đối với gamepad, “về trung tính” cần ngưỡng và có thể cần thời gian ổn định; không chỉ kiểm tra bằng đúng số 0. Một trục trôi nhẹ không được tự thắng phiên bắt nút. Cần phân biệt binding kiểu nút, trục, hướng của trục và tổ hợp hai trục. Nút hủy hoặc nút áp dụng của giao diện phải có đường dùng được ngay cả khi gameplay đang bị chặn.

### Hủy, hết hạn và mất thiết bị

Hủy phiên bắt phím chỉ hủy ứng viên của lần bắt đó. Nó không nên tự xóa những thay đổi khác người chơi đã thực hiện trong bản nháp. Hủy toàn bộ màn cài đặt là một hành động khác: bỏ cả bản nháp để quay lại cấu hình đang chơi.

Nếu mất tiêu điểm hoặc thiết bị bị tháo trong khi bắt, một chính sách dễ giải thích là hủy phiên bắt hiện tại, giữ bản nháp trước đó và yêu cầu chọn lại. Nếu muốn tiếp tục chờ, phải thay lại snapshot phím giữ và không sử dụng callback từ thiết bị/phiên cũ. Khi có timeout, giao diện phải nói timeout là hủy hay giữ ứng viên; không âm thầm áp dụng.

### Không tự giải quyết thay người chơi

Với xung đột `interact -> KeyA`, trong khi `left -> KeyA`, có thể đưa ra:

| Phương án | Kết quả | Điều kiện cần kiểm tra |
|---|---|---|
| Chọn phím khác | Chưa đổi bản nháp | Vẫn còn trong phiên bắt hoặc bắt lại rõ ràng |
| Đổi chỗ | `interact` nhận A, `left` nhận phím cũ của `interact` | Phím cũ hợp lệ với hành động kia; không tạo xung đột mới |
| Ghi đè | Gỡ binding khỏi hành động cũ | Không làm hành động bắt buộc mất mọi đường điều khiển |
| Hủy | Không đổi binding | Không mất những chỉnh sửa khác trong bản nháp |

Mẫu chỉ hỗ trợ đổi chỗ hoặc hủy. Nó từ chối ghi đè vì chỉ có một binding cho mỗi hành động và cả ba đều bắt buộc. Đây là ràng buộc của mẫu, không phải lệnh cấm game thật hỗ trợ bỏ gán.

## 3. Độ nhạy cần có đại lượng và đơn vị

### Độ dời con trỏ và tốc độ từ cần analog

Với adapter đã cung cấp độ dời chuột `dx` theo **đơn vị đầu vào đã quy ước**, có thể tính:

\[
\Delta yaw = dx \cdot g_{pointer}
\]

Nếu `g_pointer = 0,2 độ/đơn vị`, độ dời 100 đơn vị tạo 20 độ. Không nhân thêm delta time: `dx` đã là độ dời tích lũy giữa các mẫu, không phải vận tốc. Chia cùng 100 đơn vị thành mười sự kiện 10 đơn vị vẫn phải tạo tổng 20 độ khi không có xử lý phi tuyến khác.

Đối với cần analog điều khiển tốc độ quay:

\[
\Delta yaw = f(x) \cdot \omega_{stick} \cdot \Delta t
\]

Ở đây `x` là trục không đơn vị, `f(x)` là đáp ứng đã xử lý, `omega_stick` có đơn vị độ/giây và `delta t` tính bằng giây. Cần được giữ ở cùng mức trong một giây phải tạo cùng góc tổng khi số lần cập nhật thay đổi, trong giới hạn của mô hình đã chọn.

Không ghi “chuột dùng pixel” rồi mặc định mọi đường nhận đầu vào đều cùng đơn vị. MDN ghi nhận khác biệt đơn vị giữa trình duyệt/hệ điều hành cho `movementX`; adapter cần chọn, kiểm tra và ghi lại đường đo của mình. Bài dùng độ dời tổng hợp, không khẳng định chuyển động vật lý trên mọi thiết bị sẽ giống nhau. Tham khảo [MDN về `movementX`](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/movementX).

### Vùng chết, đường cong và độ nhạy không thay thế nhau

Một phép xử lý **một trục quay** có thể là:

\[
f(x)=\begin{cases}
0 & |x| \le d \\
\operatorname{sign}(x)\left(\frac{|x|-d}{1-d}\right)^p & |x|>d
\end{cases}
\]

- `d` là vùng chết: bỏ dao động nhỏ quanh trung tâm.
- `p` là số mũ đường đáp ứng: lớn hơn 1 làm vùng gần trung tâm chậm hơn tương đối; nhỏ hơn 1 làm vùng đó mạnh hơn.
- `omega` là tốc độ quay khi trục hết biên.
- Đảo trục Y chỉ thay dấu thành phần đó, không phải thay vùng chết.

Với `d = 0,2`, `p = 1`, `x = 0,6`, ta được `f(x) = 0,5`. Nếu tốc độ tối đa 180 độ/giây và bước cập nhật `1/60` giây, góc của bước ấy là 1,5 độ. Đổi số mũ lên 2 làm `f(x) = 0,25`, chứ không làm tốc độ hết biên giảm xuống 90 độ/giây.

Mẫu xử lý từng trục **quay camera** độc lập; nó không phải vùng chết tròn của vector di chuyển. Với di chuyển, phải quyết định xử lý vector, giữ độ lớn analog và chặn đường chéo theo hợp đồng khác. Không áp dụng công thức này cho mọi thiết bị chỉ vì đầu vào đều có hai số.

### Một menu hữu ích cần cho thử và khôi phục

Giao diện nên hiển thị cả giá trị và phản ứng mẫu: quãng đường con trỏ, góc quay dự kiến hoặc ô thử camera không ảnh hưởng ván chính. Thay đổi độ nhạy trong bản nháp chỉ tác động ô thử nếu chính sách là “áp dụng khi xác nhận”. Không tuyên bố đã áp dụng cho gameplay khi chỉ đang xem trước.

Các mục nên được tách theo thiết bị và công dụng. Độ nhạy camera không tự làm đổi tốc độ con trỏ menu. Nếu có cấu hình riêng cho từng chế độ, cần nói rõ cấu hình nào đang được chỉnh và cách nhân với mức cơ sở; tránh nhiều hệ số nhân ẩn khiến con số trên thanh không còn giải thích được.

Đổi phím cũng không giải quyết mọi rào cản đầu vào. Giữ/chuyển trạng thái, nhấn lặp nhanh, tổ hợp nhiều nút và yêu cầu thời gian là các vấn đề riêng. Không nên gộp chúng thành một “độ nhạy” chung. [XAG 107: Input](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/107) là bản lưu của hướng dẫn Microsoft, hữu ích để rà khả năng thao tác và điều hướng cài đặt; nó không quy định các miền số của nguyên mẫu này.

## 4. Bản nháp, áp dụng và lưu là các trạng thái khác nhau

Một mô hình đơn giản có ba dữ kiện:

- **Mặc định:** cấu hình đi cùng phiên bản game.
- **Đang dùng:** cấu hình mà bộ định tuyến đọc trong gameplay.
- **Bản nháp:** bản sao do màn cài đặt sở hữu trong một lần mở.

Khôi phục mặc định thường nên thay bản nháp trước, cho người chơi xác nhận hoặc hủy. Nếu game chọn áp dụng tức thì, phải có cách hoàn tác và phản hồi đúng về trạng thái đã lưu. Không sửa trực tiếp object mặc định rồi dùng nó như nơi chứa lựa chọn cá nhân.

Khi áp dụng theo giao dịch, hãy kiểm tra cả hồ sơ hoàn chỉnh: action ID còn được hỗ trợ, binding hợp lệ, hành động bắt buộc còn đường dùng, không xung đột bị cấm, số hữu hạn và trong miền cho phép. JSON parse thành công chưa chứng minh cấu hình hợp lệ. Có thể đọc được `{ "pointerGain": null }` nhưng nó không phải hệ số hợp lệ.

Mẫu dùng kho đồng bộ với hợp đồng **ghi thành công toàn bộ hoặc ném lỗi trước khi thay giá trị**. Chỉ sau khi ghi được, bộ định tuyến mới đổi cấu hình đang dùng. Nếu ghi thất bại, bản nháp còn nguyên để thử lại; gameplay cũ chưa thay. Với kho mạng bất đồng bộ hoặc trường hợp không biết ghi đã thành công hay chưa, cần thiết kế thêm trạng thái đang lưu, mã phiên bản và đối soát; không coi timeout là chứng cứ chắc chắn chưa ghi.

Khi nạp hồ sơ hỏng, game có thể chạy bằng mặc định tạm thời và báo lý do, nhưng không tự ghi mặc định đè lên hồ sơ hỏng. Người chơi có thể cần khôi phục hoặc gửi bản cấu hình đó để chẩn đoán. Phiên bản schema mới cần migration được kiểm tra; không gọi một object cũ “đã được nâng cấp” chỉ vì nó parse được.

## 5. Ví dụ hoàn chỉnh: bàn thử cài đặt của xe giao kiện

### Phạm vi và tiêu chí nghiệm thu

Bàn thử có ba hành động gameplay: trái, phải và giao kiện. Bàn phím mặc định là A/D/E. Menu được mở bằng lời gọi của adapter giao diện; Escape là đường hủy riêng, không cho người chơi gán nó vào ba hành động này. Mẫu chứng minh lõi cấu hình, không cung cấp GUI, trình đọc màn hình hoặc kết nối thiết bị thật.

Cần bảo vệ các điều kiện:

- Mở menu khi giữ phím không làm sinh thêm yêu cầu giao kiện.
- Phím đang giữ trước phiên bắt phải được thả; auto-repeat không trở thành ứng viên mới.
- Xung đột chỉ thay bản nháp sau khi xác nhận đổi chỗ.
- Lưu lỗi không thay cấu hình đang dùng; thử lại thành công lưu được toàn bộ hồ sơ.
- Sau khi rời menu, phím còn giữ bị chặn tới khi thả rồi nhấn lại.
- Độ dời chuột không nhân delta time; cần analog có tốc độ theo thời gian.
- Nạp lại cùng hồ sơ phục hồi đúng binding và tham số; dữ liệu hỏng không ghi đè dữ liệu đã lưu.

### Mã chạy độc lập bằng Node.js

Lưu nguyên khối sau thành `settings-lab.cjs`, chạy `node settings-lab.cjs`. Mẫu chỉ dùng thư viện assertion có sẵn. Kho lưu là bộ nhớ trong tiến trình để thử thất bại có kiểm soát; nó không ghi tệp hay thay cài đặt máy. Các API UI sẽ gọi lớp này tại những ranh giới được mô tả bên dưới.

```javascript
"use strict";
const assert = require("node:assert/strict");

const ACTIONS = ["left", "right", "interact"];
const CONTROLS = new Set([
  "KeyA", "KeyD", "KeyE", "KeyJ", "KeyK", "KeyL",
  "ArrowLeft", "ArrowRight", "Space"
]);
const copy = value => JSON.parse(JSON.stringify(value));
const defaults = () => ({
  version: 1,
  bindings: { left: "KeyA", right: "KeyD", interact: "KeyE" },
  look: {
    pointerGain: 0.2, stickRate: 180,
    stickDeadzone: 0.2, stickExponent: 1, invertY: false
  }
});
const LOOK_KEYS = Object.keys(defaults().look);
function check(condition, message) {
  if (!condition) throw new Error(message);
}
function exactKeys(value, keys, name) {
  check(value !== null && typeof value === "object" &&
        !Array.isArray(value), `invalid ${name}`);
  const actual = Object.keys(value).sort();
  check(actual.length === keys.length &&
        actual.every((key, i) => key === [...keys].sort()[i]),
        `invalid ${name} keys`);
}
function range(value, min, max, name) {
  check(Number.isFinite(value) && value >= min && value <= max,
        `invalid ${name}`);
}
function validate(value) {
  exactKeys(value, ["version", "bindings", "look"], "profile");
  check(value.version === 1, "unsupported profile version");
  exactKeys(value.bindings, ACTIONS, "bindings");
  const controls = ACTIONS.map(action => value.bindings[action]);
  check(controls.every(code => CONTROLS.has(code)), "unsupported control");
  check(new Set(controls).size === ACTIONS.length, "binding conflict");
  exactKeys(value.look, LOOK_KEYS, "look");
  const s = value.look;
  range(s.pointerGain, 0.02, 1, "pointerGain");
  range(s.stickRate, 30, 360, "stickRate");
  range(s.stickDeadzone, 0, 0.4, "stickDeadzone");
  range(s.stickExponent, 0.5, 3, "stickExponent");
  check(typeof s.invertY === "boolean", "invalid invertY");
  return copy(value);
}
function decode(text) {
  check(typeof text === "string" && text.length <= 16000,
        "invalid profile text");
  return validate(JSON.parse(text));
}
function pointerDelta(dx, dy, look) {
  check(Number.isFinite(dx) && Number.isFinite(dy), "invalid pointer delta");
  const yaw = dx * look.pointerGain;
  const pitch = dy * look.pointerGain * (look.invertY ? -1 : 1);
  check(Number.isFinite(yaw) && Number.isFinite(pitch), "pointer overflow");
  return { yaw, pitch };
}
function stickDelta(x, y, dt, look) {
  range(x, -1, 1, "stick x");
  range(y, -1, 1, "stick y");
  range(dt, 0, 0.25, "simulation dt");
  const curve = raw => {
    const magnitude = Math.abs(raw);
    if (magnitude <= look.stickDeadzone) return 0;
    const t = (magnitude - look.stickDeadzone) / (1 - look.stickDeadzone);
    return Math.sign(raw) * t ** look.stickExponent;
  };
  return {
    yaw: curve(x) * look.stickRate * dt,
    pitch: curve(y) * look.stickRate * dt * (look.invertY ? -1 : 1)
  };
}
function memoryStore(initial = null) {
  let saved = initial;
  return {
    fail: false,
    read() { return saved; },
    write(text) {
      if (this.fail) throw new Error("storage unavailable");
      saved = text;
    }
  };
}

class SettingsRouter {
  #store; #live; #draft = null; #capture = null;
  #mode = "gameplay"; #held = new Set(); #blocked = new Set();
  #commands = []; #closed = false;
  constructor(store) {
    this.#store = store;
    this.#live = defaults();
    this.loadIssue = null;
    try {
      const text = store.read();
      if (text !== null) this.#live = decode(text);
    } catch {
      this.loadIssue = "saved profile could not be loaded";
    }
  }
  #open() { check(!this.#closed, "router closed"); }
  #editing() {
    this.#open();
    check(this.#mode === "settings", "not in settings");
  }
  get mode() { return this.#mode; }
  live() { return copy(this.#live); }
  draft() { return this.#draft === null ? null : copy(this.#draft); }
  openSettings() {
    this.#open();
    check(this.#mode === "gameplay", "already editing");
    this.#commands = [];
    this.#draft = copy(this.#live);
    this.#mode = "settings";
  }
  beginCapture(action) {
    this.#editing();
    check(ACTIONS.includes(action), "unknown action");
    this.#capture = {
      action, armed: this.#held.size === 0, proposal: null
    };
    this.#mode = "capture";
    return this.#capture.armed ? "ready" : "release-held-controls";
  }
  keyUp(code) {
    this.#open();
    this.#held.delete(code);
    this.#blocked.delete(code);
    if (this.#capture && this.#held.size === 0)
      this.#capture.armed = true;
  }
  keyDown(code, repeat = false) {
    this.#open();
    check(typeof repeat === "boolean", "invalid repeat flag");
    if (code === "Escape") {
      if (!repeat) this.cancel();
      return "ui-cancel";
    }
    if (!CONTROLS.has(code)) return "unsupported";
    if (repeat) return "held";
    const alreadyHeld = this.#held.has(code);
    this.#held.add(code);
    if (alreadyHeld) return "held";
    if (this.#mode === "capture") {
      const c = this.#capture;
      if (!c.armed) return "release-held-controls";
      if (c.proposal !== null) return "decide-conflict-first";
      const other = ACTIONS.find(action => action !== c.action &&
        this.#draft.bindings[action] === code);
      if (other) {
        c.proposal = { code, other };
        return `conflict:${other}`;
      }
      const next = copy(this.#draft);
      next.bindings[c.action] = code;
      this.#draft = validate(next);
      this.#capture = null;
      this.#mode = "settings";
      return "draft-rebound";
    }
    if (this.#mode !== "gameplay" || this.#blocked.has(code))
      return "suppressed";
    if (this.#live.bindings.interact === code) this.#commands.push("interact");
    return "gameplay";
  }
  resolveConflict(decision) {
    this.#open();
    check(this.#mode === "capture" && this.#capture.proposal !== null,
          "no conflict to resolve");
    check(decision === "swap" || decision === "cancel", "unsupported resolution");
    const c = this.#capture;
    if (decision === "swap") {
      const next = copy(this.#draft);
      next.bindings[c.proposal.other] = next.bindings[c.action];
      next.bindings[c.action] = c.proposal.code;
      this.#draft = validate(next);
    }
    this.#capture = null;
    this.#mode = "settings";
  }
  setLook(patch) {
    this.#editing();
    check(patch !== null && typeof patch === "object" && !Array.isArray(patch),
          "invalid look patch");
    check(Object.keys(patch).every(key => LOOK_KEYS.includes(key)),
          "unknown look setting");
    const next = copy(this.#draft);
    next.look = { ...next.look, ...patch };
    this.#draft = validate(next);
  }
  resetDraft() {
    this.#editing();
    this.#draft = defaults();
  }
  #leave() {
    this.#blocked = new Set(this.#held);
    this.#commands = [];
    this.#capture = null;
    this.#draft = null;
    this.#mode = "gameplay";
  }
  apply() {
    this.#editing();
    const next = validate(this.#draft);
    try { this.#store.write(JSON.stringify(next)); }
    catch { return { ok: false, reason: "save-failed" }; }
    this.#live = next;
    this.#leave();
    return { ok: true };
  }
  cancel() {
    this.#open();
    if (this.#mode === "capture") {
      this.#capture = null;
      this.#mode = "settings";
    } else if (this.#mode === "settings") {
      this.#leave();
    }
  }
  focusLost() {
    this.#open();
    this.#held.clear();
    this.#blocked.clear();
    this.#commands = [];
    if (this.#mode === "capture") this.cancel();
  }
  movement() {
    this.#open();
    if (this.#mode !== "gameplay") return 0;
    const active = action => {
      const code = this.#live.bindings[action];
      return this.#held.has(code) && !this.#blocked.has(code) ? 1 : 0;
    };
    return active("right") - active("left");
  }
  drainCommands() {
    this.#open();
    const result = this.#commands;
    this.#commands = [];
    return result;
  }
  close() {
    if (this.#closed) return;
    this.#commands = [];
    this.#held.clear();
    this.#blocked.clear();
    this.#capture = null;
    this.#draft = null;
    this.#mode = "closed";
    this.#closed = true;
  }
}

const storage = memoryStore();
const router = new SettingsRouter(storage);
router.keyDown("KeyA");
assert.equal(router.movement(), -1);
router.openSettings();
assert.equal(router.movement(), 0);
assert.equal(router.beginCapture("interact"), "release-held-controls");
assert.equal(router.keyDown("KeyD"), "release-held-controls");
router.keyUp("KeyA");
router.keyUp("KeyD");
assert.equal(router.keyDown("KeyA"), "conflict:left");
assert.equal(router.draft().bindings.interact, "KeyE");
router.resolveConflict("swap");
assert.deepEqual(router.draft().bindings,
  { left: "KeyE", right: "KeyD", interact: "KeyA" });
router.setLook({ pointerGain: 0.4 });
assert.equal(pointerDelta(100, 0, router.draft().look).yaw, 40);
assert.equal(pointerDelta(100, 0, router.live().look).yaw, 20);
storage.fail = true;
assert.deepEqual(router.apply(), { ok: false, reason: "save-failed" });
assert.equal(router.live().bindings.interact, "KeyE");
assert.equal(router.mode, "settings");
storage.fail = false;
assert.deepEqual(router.apply(), { ok: true });
assert.equal(router.movement(), 0);
assert.equal(router.keyDown("KeyA"), "held");
assert.deepEqual(router.drainCommands(), []);
router.keyUp("KeyA");
router.keyDown("KeyA");
assert.deepEqual(router.drainCommands(), ["interact"]);
router.keyUp("KeyA");
router.keyDown("KeyE");
assert.equal(router.movement(), -1);
router.keyUp("KeyE");

const reloaded = new SettingsRouter(storage);
assert.equal(reloaded.live().bindings.interact, "KeyA");
assert.equal(reloaded.live().look.pointerGain, 0.4);
reloaded.openSettings();
reloaded.resetDraft();
reloaded.cancel();
assert.equal(reloaded.live().bindings.interact, "KeyA");
const badStorage = memoryStore('{"version":99}');
const fallback = new SettingsRouter(badStorage);
assert.notEqual(fallback.loadIssue, null);
assert.deepEqual(fallback.live(), defaults());
assert.equal(badStorage.read(), '{"version":99}');

const near = (actual, expected) =>
  assert.ok(Math.abs(actual - expected) <= 1e-9);
for (const hz of [30, 60, 120]) {
  let angle = 0;
  for (let i = 0; i < hz; i++)
    angle += stickDelta(0.6, 0, 1 / hz, defaults().look).yaw;
  near(angle, 90);
}
near(pointerDelta(100, 0, defaults().look).yaw, 20);
near(Array.from({ length: 10 }, () => pointerDelta(10, 0, defaults().look).yaw)
  .reduce((sum, x) => sum + x, 0), 20);
assert.throws(() => decode(JSON.stringify({
  ...defaults(), bindings: { left: "KeyA", right: "KeyA", interact: "KeyE" }
})));
assert.throws(() => stickDelta(0, 0, -0.01, defaults().look));
router.close(); router.close();
assert.throws(() => router.keyDown("KeyE"));
console.log("PASS: draft, conflict, save, release gate and sensitivity");
```

### Đọc dấu vết thay vì chỉ nhìn thông báo PASS

| Mốc | Đang dùng | Bản nháp/trạng thái | Hệ quả cần thấy |
|---|---|---|---|
| Giữ A rồi mở menu | Trái=A, giao=E | `settings` | Trục gameplay về 0 |
| Bắt phím giao khi A còn giữ | Chưa đổi | Chờ thả | Không tự dùng A làm ứng viên |
| Thả A/D rồi nhấn A | Chưa đổi | Xung đột với trái | Không phát lệnh gameplay |
| Xác nhận đổi chỗ | Chưa đổi | Trái=E, giao=A | Cả ba hành động vẫn có binding riêng |
| Đổi gain bản nháp 0,2 thành 0,4 | Vẫn 0,2 | Xem trước 100 đơn vị thành 40 độ | Gameplay chưa bị đổi lén |
| Kho lưu báo lỗi | Vẫn cấu hình cũ | Giữ bản nháp | Có thể thử lại, không báo đã lưu |
| Lưu được khi A đang giữ | Trái=E, giao=A | Về gameplay, A bị chặn | A chưa tạo lệnh giao |
| Thả A rồi nhấn A | Cấu hình mới | Cạnh nhấn mới | Đúng một lệnh giao kiện |

Năm lựa chọn thiết kế đáng chú ý:

1. **Mọi chỉnh sửa dùng bản sao.** Getter không đưa object cấu hình nội bộ cho UI sửa trực tiếp. `validate()` được gọi trước khi gán bản nháp mới, nên thay đổi sai không để lại nửa hồ sơ.
2. **Xung đột không được giải quyết bằng thứ tự kiểm tra hành động.** Thứ tự của `ACTIONS` không quyết định cái nào mất phím. Đổi chỗ là thao tác riêng có xác nhận.
3. **Menu chặn gameplay nhưng vẫn theo dõi key-up.** Nếu bỏ qua cả sự kiện thả trong menu, bộ định tuyến có thể tưởng phím được giữ vĩnh viễn.
4. **Lưu và áp dụng có thứ tự rõ.** Thất bại của kho mẫu giữ nguyên cấu hình đang dùng. Cấu hình đang dùng được thay một lần sau khi kho xác nhận thành công.
5. **Quay lại yêu cầu thao tác mới.** Phím ứng viên còn giữ không trở thành hành động dưới binding mới. Đây là điều kiện bàn giao ngữ cảnh, không phải cooldown gameplay.

`focusLost()` xóa trạng thái đầu vào và hủy phiên bắt đang chạy. Adapter khi lấy lại tiêu điểm phải không diễn giải phím đang giữ như cạnh nhấn mới; chỉ gửi sự kiện nhấn mới sau bàn giao trung tính hoặc chờ thả theo chính sách của nền tảng. Không gọi `keyDown()` tổng hợp cho mọi phím vật lý đang giữ rồi coi đó là input mới. `close()` giải phóng trạng thái của lõi; adapter vẫn phải tháo listener mà nó đã đăng ký.

Hàm tính độ nhạy nhận `look` đã được kiểm tra từ `live()` hoặc `draft()`. Không gọi chúng trực tiếp bằng JSON chưa kiểm tra. Giới hạn `dt <= 0,25` là hàng rào của phòng thử; một vòng lặp có khung chậm phải xử lý chính sách thời gian trước, không âm thầm ném bỏ thời gian trong hàm độ nhạy.

## 6. Ghép lõi vào engine và giao diện

### Adapter sở hữu thiết bị, lõi sở hữu cấu hình

Trong một bản game thực, có thể giữ chuỗi trách nhiệm:

| Lớp | Việc nên làm | Việc không tự quyết |
|---|---|---|
| Adapter thiết bị | Chuẩn hóa key/button/axis, đơn vị, người chơi, repeat, focus | Không tự sửa action ID hoặc lưu hồ sơ |
| Màn cài đặt | Chọn ô, bắt đầu/hủy capture, hiện xung đột và giá trị xem trước | Không tự biến bản nháp thành đang dùng |
| Bộ cấu hình | Kiểm tra hồ sơ, áp dụng giao dịch, reset có xác nhận | Không phát luật giao kiện hoặc điểm thưởng |
| Bộ định tuyến | Đọc binding hiệu lực và ngữ cảnh, sinh ý định | Không khẳng định hành động đã thành công |
| Luật gameplay | Kiểm tra trạng thái và quyền thực hiện | Không đọc trực tiếp phím A/E |
| Lưu trữ | Lưu/nạp theo khóa người chơi, schema và kết quả ghi | Không sửa miền tham số để “cho nạp được” |

Trên Unity Input System, rebind có thể được triển khai bằng override thay vì sửa dữ liệu asset gốc; có API cho thao tác bắt phím, chuỗi hiển thị và lưu/nạp override. Phiên bắt cần được giải phóng sau dùng, và tham số processor không nên bị mặc định là đã được lưu cùng binding. Trước khi dùng mã API, đối chiếu đúng phiên bản package, control scheme và người chơi. Xem [Input Bindings của Input System 1.12](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.12/manual/ActionBindings.html).

Trong Godot, `InputMap` cung cấp thao tác thêm/bỏ event cho action và chỉnh deadzone. Các thao tác ấy không tự thay cho thiết kế bản nháp, chính sách xung đột hoặc hồ sơ lưu cá nhân. Nếu thay map đang dùng, cần kiểm soát thời điểm chuyển để không giữ lại trạng thái action cũ ngoài ý muốn. Tham khảo [Godot InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html).

### Các giới hạn phải nói rõ khi mở rộng

- Mẫu chỉ có một người chơi và một slot/phím cho mỗi action. Với nhiều slot, dùng binding ID thay vì chỉ tên action; xóa một slot không được xóa các slot khác.
- Mẫu không bắt mouse/gamepad thật. Bắt analog cần bộ lọc loại control, ngưỡng kích hoạt và quay về trung tâm; một gamepad đang trôi không được chiếm phiên bắt bàn phím.
- Mẫu không có modifier/chord. `Shift+E` cần chính sách xác nhận tổ hợp và giải quyết sự nhập nhằng với `E`; không chỉ ghép hai tên thành chuỗi tùy ý.
- Kho mẫu không lưu xuyên tiến trình. Adapter tệp hoặc lưu cục bộ phải kiểm chứng ghi/nạp thực sự, xử lý quyền truy cập và không trộn hồ sơ hai người.
- Bố cục bàn phím, cỡ chữ, focus giao diện và trình đọc màn hình cần thử trên UI thật. Lõi chạy đúng không chứng minh menu thao tác được bằng thiết bị mà người chơi cần.

Một UI nên cho thấy “Đang chỉnh bản nháp” và “Đã lưu” ở những thời điểm tương ứng; hướng dẫn đang chơi phải đọc binding hiệu lực sau commit. Nếu cho phép mở cửa sổ cài đặt lần thứ hai hoặc đồng bộ hồ sơ từ nơi khác, thêm revision và phát hiện bản nháp cũ, thay vì ghi đè bằng last-write-wins không được giải thích.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao có vấn đề | Cách tiếp cận tốt hơn |
|---|---|---|
| Phím dùng mở menu tự trở thành phím mới | Phiên bắt nhận cả input tồn đọng | Chờ trung tính và chỉ bắt cạnh mới sau khi arm |
| Bấm đổi phím làm nhân vật giao kiện | UI và gameplay cùng sở hữu sự kiện | Chọn ngữ cảnh nhận input trước khi phân giải action |
| Đổi sang phím khác nhưng nhân vật còn đi | Mất key-up hoặc giữ trạng thái action theo map cũ | Bàn giao rõ: xóa cạnh, trung tính hành động và theo dõi thả |
| Lưu “E” như tên action | Nhãn bị trộn với định danh nghiệp vụ | Giữ action/binding ID ổn định; hiển thị là lớp riêng |
| Thêm delta time cho mọi độ nhạy | Nhầm độ dời với tốc độ | Ghi đơn vị ở ranh giới adapter; chỉ tích phân đại lượng theo thời gian |
| Tăng deadzone để thay cho giảm độ nhạy | Mất thao tác nhỏ nhưng tốc độ biên không đổi | Cho chỉnh riêng vùng chết, curve và tốc độ cực đại |
| JSON lỗi được thay bằng mặc định rồi tự lưu | Làm mất cấu hình cũ và dấu vết phục hồi | Dùng mặc định tạm, báo lỗi và chờ reset có chủ đích |
| Trên thanh ghi 1 nhưng camera quá nhanh | Nhiều processor/gain nối chồng mà không có hợp đồng | Liệt kê từng tầng, đo góc từ một input mẫu trước khi chỉnh |

Khi thử, hãy ghi cả bảng binding trước/sau, phím vật lý đang giữ, ngữ cảnh và revision cấu hình. Chỉ ghi ảnh chụp menu sau thao tác không đủ tái hiện lỗi cạnh nhấn hoặc mất key-up.

## Bài thực hành

### Bài 1. Xung đột và phím bị giữ

Dùng đúng cấu hình mặc định của mã mẫu. Thực hiện:

1. Nhấn và giữ `KeyD` trong gameplay.
2. Mở cài đặt, bắt phím cho `left`.
3. Gửi thêm key-down `KeyD` có `repeat=true`, rồi thả D.
4. Nhấn `KeyE`, xác nhận đổi chỗ và áp dụng thành công khi E vẫn giữ.
5. Đọc trục di chuyển và lệnh đang chờ; sau đó thả E rồi nhấn E lại.

Lập bảng cho từng mốc: mode, phím đang giữ, binding đang dùng, binding bản nháp, trục và số lệnh tương tác. Vì sao bước 4 không được làm nhân vật đi trái ngay, dù E đã là phím trái?

### Bài 2. Chọn đúng độ nhạy và đơn vị

Một hồ sơ có `pointerGain=0,15`, `stickRate=200`, `stickDeadzone=0,2`, `stickExponent=2`, `invertY=false`.

- Chuột gửi tổng `dx=80`, `dy=-20` đơn vị. Tính yaw/pitch. Nếu chia thành bốn sự kiện bằng nhau, tổng góc phải thế nào?
- Cần phải có `x=0,6`, `y=0`, giữ nguyên 0,5 giây. Tính góc tổng khi cập nhật 60 Hz hoặc 120 Hz.
- Chỉ đổi `stickExponent` từ 2 thành 1. Tính lại góc cần, nêu đại lượng nào ở trên không đổi.

Không thay giá trị raw, không dùng phép chuẩn hóa vector di chuyển cho bài này.

### Bài 3. Hồ sơ hỏng và áp dụng lỗi

Kho lưu ban đầu chứa hồ sơ phiên bản 1 hợp lệ: binding J/L/K, `pointerGain=0,3`; các mục khác giống mặc định.

- Nạp, mở cài đặt, khôi phục mặc định vào bản nháp, sau đó hủy toàn bộ màn cài đặt.
- Mở lại, sửa `pointerGain=0,5`, cho kho ném lỗi khi ghi.
- Sau thất bại, thử đặt `stickRate=Infinity`, rồi thử đặt `pointerGain=-1`.
- Cho kho hoạt động lại, áp dụng, nạp một bộ định tuyến mới từ cùng kho.

Nêu cấu hình đang dùng, bản nháp và dữ liệu đã lưu sau từng bước. Bổ sung hai ca hồ sơ lúc khởi động cần bị từ chối: một ca sai schema và một ca đúng schema nhưng sai ràng buộc nghiệp vụ. Không đổi hồ sơ hỏng thành mặc định bằng thao tác ghi ngầm.

### Bài 4. Hai bản nháp và phản hồi lưu đến muộn

Đây là phần **thiết kế mở rộng**, không phải tính năng đã có của `SettingsRouter` đồng bộ ở trên. Một kho mô phỏng dùng cho cùng hồ sơ người chơi P có phiên bản dữ liệu `revision=12`: binding J/L/K, `pointerGain=0,25`, `stickRate=180`, `stickDeadzone=0,2`, `stickExponent=1`, không đảo Y. Có thể mở hai màn cài đặt A và B, mỗi màn giữ bản nháp và token vòng đời riêng.

Chốt hợp đồng kho trước khi giải: yêu cầu chứa `requestId`, `expectedRevision` và **toàn bộ** hồ sơ đề nghị. Kho kiểm tra request ID đã biết trước; cùng ID và cùng nội dung thì trả lại kết quả đã lưu, không ghi thêm. Với ID mới, kho chỉ ghi nguyên khối nếu revision khớp, rồi tăng revision một đơn vị; nếu không khớp thì trả xung đột, không ghi. Dùng lại ID với nội dung khác là lỗi. Bộ quản lý hồ sơ chỉ đổi cấu hình gameplay khi nhận một kết quả được xác minh có revision mới hơn; nó không coi timeout là ghi thất bại. Token màn hình quyết định UI nào còn được nhận callback, không phải danh tính giao dịch lưu.

Thực hiện đúng thứ tự:

1. A và B mở từ revision 12. A đổi gain thành 0,4; B đổi rate thành 240. A gửi `RA`, B gửi `RB`, cả hai kỳ vọng 12; hồ sơ gameplay chưa đổi.
2. Kho xử lý RB trước, ghi revision 13 và trả kết quả được xác minh. Bộ quản lý cập nhật gameplay; B đóng.
3. Người chơi đóng A khi RA vẫn đang chờ, rồi mở C từ cấu hình gameplay hiện tại. C đổi gain thành 0,5. Việc đóng A không được coi là bằng chứng RA đã bị hủy ở kho.
4. Kho xử lý RA, trả xung đột revision. Callback này tới sau khi C đã mở.
5. C gửi `RC` với revision kỳ vọng hiện tại. Kho ghi thành công nhưng phản hồi bị mất.
6. Thử lại **cùng RC, cùng nội dung**. Kho phát lại kết quả đã lưu; bộ quản lý nhận và xác minh nó, C đóng.
7. Một bản phản hồi RB được gửi lặp đến sau cùng.

Nộp bảng sau mỗi bước: revision/gain/rate ở kho, revision/gain/rate gameplay đã xác nhận, trạng thái A/B/C, và việc được phép làm với callback. Nêu khi nào phải giữ trạng thái “chưa biết kết quả”, vì sao không tự ghép A vào B, và cách tránh callback A đóng nhầm C. Cuối cùng tính yaw của chuột `dx=50` và cần `x=0,6` giữ `0,25` giây với cấu hình gameplay cuối. Đề xuất ít nhất bốn ca hồi quy, bao gồm việc phát lại RC không tăng revision lần hai.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Dấu vết, với binding viết theo thứ tự trái/phải/giao; số lệnh là hàng đợi chưa tiêu thụ:

| Mốc sau sự kiện | Mode | Phím đang giữ | Đang dùng | Bản nháp | Trục | Số lệnh |
|---|---|---|---|---|---:|---:|
| Nhấn D | gameplay | D | A/D/E | Không có | +1 | 0 |
| Mở menu | settings | D | A/D/E | A/D/E | 0 | 0 |
| Bắt cho trái | capture, chờ thả | D | A/D/E | A/D/E | 0 | 0 |
| D repeat | capture, chờ thả | D | A/D/E | A/D/E | 0 | 0 |
| Thả D | capture, sẵn sàng | Rỗng | A/D/E | A/D/E | 0 | 0 |
| Nhấn E | capture, chờ giải quyết | E | A/D/E | A/D/E | 0 | 0 |
| Đổi chỗ | settings | E | A/D/E | E/D/A | 0 | 0 |
| Áp dụng được | gameplay | E, bị chặn | E/D/A | Không có | 0 | 0 |
| Thả E, nhấn lại E | gameplay | E | E/D/A | Không có | −1 | 0 |

Sau khi giữ D: gameplay, trục +1, không có lệnh interact. Mở menu làm trục được trả về 0 và bản nháp bắt đầu A/D/E. Capture chưa arm vì D còn giữ; repeat không được làm ứng viên. Sau key-up D, capture mới sẵn sàng. Nhấn E tạo xung đột với interact; chưa có binding đang dùng nào đổi. Sau swap, bản nháp là left=E, right=D, interact=A. Áp dụng ghi được hồ sơ đó, quay về gameplay nhưng E vẫn nằm trong tập bị chặn, nên trục 0 và hàng đợi rỗng. Khi nhận key-up E rồi key-down E mới, trục -1; đó là giữ trái, không phát lệnh interact. Nguyên nhân cần chặn là cạnh nhấn E thuộc phiên chọn phím, không thuộc một ý định đi trái mới.

**Bài 2.** Chuột tạo yaw `80 × 0,15 = 12 độ`, pitch `-20 × 0,15 = -3 độ`; bốn sự kiện cho tổng cùng 12 và -3 khi không có tầng phi tuyến/giới hạn khác. Cần `0,6` được rescale thành `(0,6−0,2)/0,8 = 0,5`, rồi bình phương thành `0,25`. Tốc độ quay 50 độ/giây, nên nửa giây là 25 độ ở cả 60 và 120 Hz. Với exponent=1, đáp ứng thành 0,5 và tốc độ thành 100 độ/giây; tổng là 50 độ. Góc chuột không đổi vì nó đọc `pointerGain`, không đọc exponent của cần. Tốc độ khi cần hết biên vẫn 200 độ/giây trong cả hai hồ sơ.

**Bài 3.** Hủy sau reset chỉ bỏ bản nháp mặc định; đang dùng và kho vẫn J/L/K, gain 0,3. Sau sửa gain 0,5 nhưng ghi lỗi, đang dùng và kho vẫn gain 0,3; bản nháp gain 0,5 còn để thử lại. Hai patch số không hợp lệ phải ném lỗi trước khi gán, vì thế không làm đổi bản nháp hợp lệ vừa có. Khi kho hoạt động lại, apply lưu J/L/K cùng gain 0,5; bộ định tuyến mới phải nạp đúng các giá trị đó. Ca sai schema có thể là version=2 chưa có migration hoặc thiếu `look`. Ca sai nghiệp vụ có thể là left và right cùng `KeyJ`, hoặc `stickRate=0` nằm ngoài miền mẫu. Mỗi lần fallback khi khởi động chỉ thay cấu hình trong bộ nhớ và ghi nhận `loadIssue`; nội dung nguồn hỏng phải được giữ nguyên.

**Bài 4.** Phải tách trạng thái đã ghi ở kho khỏi cấu hình đang được gameplay sử dụng. Bảng dùng bộ ba `revision / gain / rate`:

| Sau bước | Kho có thẩm quyền | Gameplay đã xác nhận | UI và callback |
|---|---|---|---|
| Ban đầu | 12 / 0,25 / 180 | 12 / 0,25 / 180 | Chưa mở màn |
| 1 | 12 / 0,25 / 180 | 12 / 0,25 / 180 | A chờ RA với gain 0,4; B chờ RB với rate 240 |
| 2 | 13 / 0,25 / 240 | 13 / 0,25 / 240 | RB được xác minh, B đóng; RA chưa có kết quả |
| 3 | 13 / 0,25 / 240 | 13 / 0,25 / 240 | A đã đóng; C có token mới, bản nháp gain 0,5 và rate 240 |
| 4 | 13 / 0,25 / 240 | 13 / 0,25 / 240 | RA xung đột; không ghi và không được sửa/đóng C |
| 5 | 14 / 0,5 / 240 | 13 / 0,25 / 240 | C đang lưu, kết quả chưa biết ở máy khách; giữ RC và nội dung để đối soát |
| 6 | 14 / 0,5 / 240 | 14 / 0,5 / 240 | Phát lại RC trả revision 14; xác minh rồi bàn giao và đóng C |
| 7 | 14 / 0,5 / 240 | 14 / 0,5 / 240 | RB revision 13 là cũ; không lùi gameplay, không tác động UI mới |

Không gán gain 0,4 từ A vào revision 13: RA đề nghị **toàn bộ hồ sơ** dựa trên 12, nên nếu ghi mù sẽ đưa rate trở lại 180 và làm mất lựa chọn của B. Xung đột đòi hỏi một lần đối chiếu/tạo bản nháp mới có chủ đích; không tự coi hai patch chắc chắn độc lập. Bảng cũng không cho phép C bắt đầu từ bản nháp A chưa được xác nhận.

Mỗi callback UI cần so token màn hiện hành với token tại lúc gửi trước khi cập nhật focus, thông báo hoặc đóng màn. Bộ quản lý hồ sơ tồn tại lâu hơn UI vẫn theo dõi request ID và revision; không bỏ giao dịch chỉ vì màn A đóng. Ở bước 5, không gửi ID mới để “thử lại từ đầu” và không báo chắc chắn chưa lưu. Kho mẫu đã ghi nhưng máy khách chưa biết; hợp đồng phát lại RC giải quyết sự bất định mà không tăng revision lên 15. Một hệ thống thật không có hợp đồng này phải tra cứu kết quả hoặc đọc lại có đối soát thay vì suy ra từ timeout.

Sau bước 6–7, yaw chuột là `50 × 0,5 = 25 độ`. Trục cần được rescale thành `(0,6−0,2)/(1−0,2)=0,5`; yaw là `0,5 × 240 × 0,25 = 30 độ`. Không dùng gain 0,4 của A hoặc nhân thêm delta time vào độ dời chuột.

Bốn ca hồi quy tối thiểu:

1. Phát lại RC hai lần với cùng nội dung vẫn chỉ có một lần ghi và revision 14; kiểm tra kết quả, không chỉ thông báo UI.
2. Dùng lại RC với gain khác phải bị từ chối; kho và gameplay đều không đổi.
3. Cho callback RA tới khi C đang chỉnh: C giữ token/bản nháp, không bị đóng hoặc đổi gain thành 0,4.
4. Gửi RB revision 13 sau khi gameplay đã ở 14: không lùi rate/gain, không sinh sự kiện đổi cấu hình lần nữa. Bổ sung phép thử phím đang giữ qua commit để đảm bảo profile manager vẫn gọi đúng bàn giao trung tính.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần kiểm tra phím đang giữ cả khi bắt đầu capture lẫn khi rời menu?
2. Khi nào hai action dùng chung một phím chưa tạo xung đột, và cần dữ liệu gì để chứng minh điều đó?
3. Vì sao cùng con số “độ nhạy 2” không thể dùng làm hợp đồng chung cho chuột và cần analog?
4. Mở game bằng mặc định sau khi nạp lỗi có đồng nghĩa với việc người chơi đã chọn reset không?
5. Nếu capture bị hủy sau khi người chơi đã chỉnh độ nhạy trong bản nháp, dữ liệu nào nên còn lại và dữ liệu nào phải bị bỏ?
6. Một yêu cầu lưu đã timeout và màn cài đặt đã đóng: có thể kết luận chưa ghi, hoặc chỉ dùng token UI làm ID thử lại được không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đầu capture cần loại thao tác tồn đọng khỏi tập ứng viên. Khi rời menu, phím vừa chọn vẫn có thể còn giữ nhưng mang nghĩa cũ; phải chờ thả trước khi coi nó là ý định gameplay mới. Hai cổng bảo vệ hai thời điểm khác nhau.
2. Có thể không xung đột nếu hai ngữ cảnh loại trừ nhau hoặc hợp đồng cho phép cùng nhận. Cần đồ thị ngữ cảnh đồng thời, chính sách ưu tiên/tiêu thụ, kiểu control và phạm vi người chơi; chỉ so hai tên action không đủ chứng minh.
3. Chuột có thể cung cấp độ dời, còn cần cung cấp mức điều khiển tốc độ. Hệ số độ/đơn vị và tốc độ độ/giây khác đơn vị, nên chỉ đại lượng sau mới tích phân theo delta time; còn phải ghi vùng chết và đường đáp ứng.
4. Không. Mặc định tạm là đường phục hồi để game còn dùng được; reset là lựa chọn thay dữ liệu của người chơi. Giữ nguồn hỏng và báo lỗi giúp đối chiếu, thay vì tự ghi đè rồi mất khả năng khôi phục.
5. Bỏ ứng viên/xung đột và token của lần capture; giữ bản nháp độ nhạy đã có trước capture. Hủy toàn màn mới bỏ toàn bộ bản nháp. Mẫu thể hiện hai phạm vi bằng hai lần xử lý `cancel()` tùy mode, không gộp chúng thành một thao tác.
6. Không. Timeout chỉ nói chưa nhận được kết quả xác nhận; tác vụ có thể đã ghi. Request ID theo giao dịch dùng để đối soát/phát lại, token UI theo vòng đời dùng để không sửa nhầm màn mới; hai danh tính có mục đích và thời gian sống khác nhau.

</details>

## Checklist nghiệm thu đổi phím và độ nhạy

- [ ] Action ID/binding ID được giữ ổn định; đổi nhãn hoặc ngôn ngữ hiển thị không đổi luật.
- [ ] Phiên capture chờ điều khiển đang giữ về trung tính; repeat không trở thành ứng viên mới.
- [ ] Menu chiếm đúng ngữ cảnh và vẫn nhận key-up/cancel để không giữ trạng thái kẹt.
- [ ] Xung đột được hiển thị trước commit; swap hoặc bỏ gán được kiểm tra toàn bộ hồ sơ.
- [ ] Rời menu khi phím còn giữ không sinh chuyển động hay lệnh gameplay dưới map mới.
- [ ] Bản nháp, cấu hình hiệu lực và dữ liệu đã lưu được phân biệt trong UI và log.
- [ ] Lưu lỗi hoặc kết quả chưa biết không bị báo như đã lưu thành công; có đường thử lại/đối soát rõ ràng.
- [ ] Hồ sơ sai schema, số không hữu hạn và binding trùng bị từ chối mà không ghi đè nguồn hỏng.
- [ ] Chuột và cần có đơn vị riêng; thử cùng độ dời hoặc cùng thời lượng ở nhiều nhịp cập nhật.
- [ ] Reset/hủy, mất tiêu điểm và callback từ màn cũ giữ đúng phạm vi dữ liệu cùng đường quay lại dùng được.
- [ ] Đã kiểm chứng nạp lại, nhãn bố cục và thao tác menu trên UI/thiết bị đích; các phần chưa thử được ghi rõ, không suy từ mô phỏng.

## Ghi nhớ

Một cấu hình điều khiển đáng tin phải trả lời được ba câu hỏi: người chơi đang chỉnh gì, thay đổi có hiệu lực lúc nào, và họ quay lại một trạng thái dùng được bằng cách nào. Hãy kiểm chứng bằng dấu vết đầu vào, cấu hình và đầu ra theo thời gian; một bảng phím trông đúng chưa chứng minh thao tác đổi phím là an toàn.

## Tài liệu tham khảo

- [Unity Input System 1.12 — Input Bindings](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.12/manual/ActionBindings.html): tra binding override, phiên bắt tương tác, chuỗi hiển thị và lưu/nạp rebind. Đây là tài liệu package được chốt phiên bản; không suy API của phiên bản khác từ mã minh họa trong bài.
- [Godot Engine — InputMap](https://docs.godotengine.org/en/stable/classes/class_inputmap.html): đối chiếu action, event và deadzone khi ghép hồ sơ điều khiển với engine. Nhánh stable có thể cập nhật, dự án cần kiểm chứng đúng phiên bản dùng.
- [MDN — KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): phân biệt định danh vị trí phím với ký tự/ngôn ngữ nhập, làm cơ sở chọn cách lưu binding bàn phím.
- [MDN — Keyboard.getLayoutMap()](https://developer.mozilla.org/en-US/docs/Web/API/Keyboard/getLayoutMap): tra cách tra nhãn theo bố cục cùng điều kiện hỗ trợ, để có phương án hiển thị dự phòng.
- [MDN — MouseEvent.movementX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/movementX): đối chiếu độ dời giữa các sự kiện và lưu ý đơn vị theo môi trường trước khi đặt hệ số chuột.
- [Microsoft — XAG 107: Input, bản lưu](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/107): rà yêu cầu thao tác và khả năng dùng giao diện cài đặt. Trang được nhà cung cấp đánh dấu là bản lưu; không coi các ví dụ đầu vào của nó là ngưỡng bắt buộc cho nguyên mẫu.
