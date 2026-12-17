# Xác thực trường phụ thuộc và điều kiện giữa nhiều trường

> **Trọng tâm:** Quy tắc liên trường thuộc về cả tập đầu vào, không thuộc riêng ô đang hiển thị lỗi. Hãy xác định phụ thuộc, một chủ sở hữu thông báo và thứ tự xóa lỗi cũ rồi tính lại trước khi quyết định bộ dữ liệu có thể chốt hay không.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập bảng đầu vào, điều kiện áp dụng và control nhận lỗi cho từng quy tắc liên trường.
- Phân biệt lỗi native của control với lỗi của bộ dữ liệu, tránh suy ra lỗi tổng từ đầu vào còn thiếu.
- Cài đặt một vòng đồng bộ duy nhất để gỡ custom error cũ và cập nhật mọi trường chịu ảnh hưởng.
- Tách hàm đánh giá thuần khỏi DOM, phản hồi trong lúc sửa và thao tác chốt snapshot nguyên thủy.
- Kiểm tra đổi mode, thay giá trị bằng mã, reset, phiên composition và dispose mà không để trạng thái cũ quay lại.
- Thiết kế ma trận thử có giá trị biên và kết quả mong đợi; phân biệt bằng chứng hàm thuần với hành vi trình duyệt thật.

Một kế hoạch đọc có thể có số buổi hợp lệ, thời lượng hợp lệ và quỹ thời gian hợp lệ nhưng vẫn không thực hiện được: tổng thời lượng vượt quỹ. Đổi một lựa chọn khác cũng có thể làm quy tắc của ô đang giữ nguyên giá trị thay đổi.

Bài này xây một bộ kiểm tra cho kế hoạch học cục bộ. Trọng tâm không phải thêm nhiều lệnh `if` vào từng handler, mà là xác định **đầu vào của mỗi quy tắc, nơi nhận lỗi và lúc phải tính lại**. Ví dụ chỉ dùng lựa chọn và con số giả, không gửi mạng, không lưu thiết bị và không nhận thông tin cá nhân.

Kiến thức nền cần có: đọc property của control, phân biệt `input` với `change`, hiểu `ValidityState` và `setCustomValidity()`. Những thuộc tính HTML như `required`, `min`, `max`, `step` vẫn đảm nhiệm phần việc của chúng; quy tắc liên trường bổ sung ý nghĩa nghiệp vụ.

## 1. Từ một ô hợp lệ đến một bộ dữ liệu nhất quán

Giả sử bộ kế hoạch có bốn trường:

| Khóa | Ý nghĩa và đơn vị | Ràng buộc riêng của control |
| --- | --- | --- |
| `mode` | `self`: tự học; `workshop`: thực hành theo nhóm mẫu | Bắt buộc chọn một trong hai mã |
| `sessions` | Số buổi trong tuần | Số nguyên từ 1 đến 7 |
| `minutes` | Số phút mỗi buổi | Từ 15 đến 60, bước 15 |
| `capacity` | Quỹ phút trong tuần | Từ 30 đến 300, bước 15 |

Các quy tắc **của bài mẫu**, không phải giới hạn của trình duyệt:

1. Nếu chọn `workshop`, phải có ít nhất hai buổi.
2. Nếu chọn `workshop`, mỗi buổi phải dài ít nhất 30 phút.
3. Tổng `sessions × minutes` không vượt `capacity`.

Với `self, 4, 45, 120`, mỗi control có thể đạt ràng buộc HTML nhưng bộ dữ liệu không đạt quy tắc thứ ba: cần 180 phút. Với `workshop, 1, 15, 120`, quỹ đủ nhưng hai điều kiện của chế độ workshop chưa đạt.

Có hai lớp khác nhau:

- **Lớp control:** dữ kiện có thể đọc được đúng kiểu, đúng miền và có tham gia xác thực không?
- **Lớp bộ dữ liệu:** các dữ kiện đủ điều kiện đó có cùng thỏa mãn hợp đồng của kế hoạch không?

Không dùng phép nhân với một đầu vào còn thiếu rồi trình bày kết quả như thể đó là một kế hoạch. `Number("")` cho ra `0` không có nghĩa người dùng đã chọn số buổi bằng không. Ví dụ dùng `valueAsNumber` và chỉ chuyển sang số khi control cùng giá trị có thể dùng được. [MDN: valueAsNumber](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/valueAsNumber)

## 2. Viết bảng phụ thuộc và chọn một chủ sở hữu lỗi

Mỗi quy tắc cần một địa chỉ lỗi rõ ràng. Trong bài này, giao diện hướng người dùng tới nơi có thể sửa phù hợp, nhưng thông báo vẫn nói tới các trường liên quan.

| Quy tắc | Đầu vào cần đọc | Ô giữ lỗi tùy chỉnh | Ví dụ hướng sửa |
| --- | --- | --- | --- |
| Workshop cần ít nhất hai buổi | `mode, sessions` | `sessions` | Tăng số buổi hoặc đổi chế độ |
| Workshop cần ít nhất 30 phút/buổi | `mode, minutes` | `minutes` | Tăng phút/buổi hoặc đổi chế độ |
| Tổng không vượt quỹ | `sessions, minutes, capacity` | `capacity` | Tăng quỹ hoặc giảm buổi/phút |

Như vậy, thay `sessions` phải cập nhật không chỉ lỗi ở chính nó mà cả lỗi quỹ. Đổi `mode` phải xét lại số buổi và thời lượng, dù người dùng không hề focus vào hai ô đó.

**Địa chỉ hiển thị không phải quan hệ phụ thuộc.** Lỗi ở ô quỹ không có nghĩa chỉ cần lắng nghe ô quỹ. Đây là nguyên nhân phổ biến của hiện tượng “đã sửa số buổi nhưng quỹ vẫn báo sai”.

Một control chỉ có một chuỗi custom validity. Nếu ba thành phần cùng gọi `setCustomValidity()` độc lập, thành phần chạy sau có thể xóa lỗi của thành phần trước. Trong demo, một bộ điều khiển sở hữu toàn bộ custom message của bốn control; các quy tắc chỉ trả dữ liệu, không tự ghi DOM. Khi tích hợp thư viện khác, cần thống nhất chủ sở hữu hoặc một bộ tổng hợp thông báo, không thêm một bộ ghi thứ hai vào cùng slot.

Với bốn trường, tính lại cả bộ quy tắc rất dễ kiểm chứng. Không cần sớm tối ưu thành đồ thị phức tạp. Khi số trường lớn, có thể tính tập quy tắc bị ảnh hưởng từ bảng phụ thuộc, nhưng vẫn phải xử lý cả việc **xóa kết quả của quy tắc không còn áp dụng**.

## 3. Thứ tự kiểm tra quyết định khả năng sửa lỗi

### Xóa lỗi do mình sở hữu trước khi đọc lớp native

Một vòng đồng bộ dùng thứ tự:

1. Xóa các custom message do bộ điều khiển này sở hữu.
2. Đọc trạng thái native hiện tại thành dữ kiện nguyên thủy.
3. Tính các quy tắc từ một bộ giá trị hiện tại.
4. Đặt lại custom message đang thực sự áp dụng.
5. Cập nhật phản hồi; chỉ chốt snapshot khi toàn bộ hợp đồng đạt.

Chuỗi rỗng trong `setCustomValidity("")` xóa custom error, **không** xóa `required`, `rangeUnderflow` hay lỗi bước. Nếu đọc `validity.valid` trước khi xóa custom error cũ rồi bỏ tính toán vì nó đang false, mã có thể tự giữ lỗi mãi sau khi người dùng đã sửa đúng. [MDN: setCustomValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)

### Không suy ra lỗi thứ cấp từ đầu vào chưa sẵn sàng

Nếu số buổi để trống, báo thiếu số buổi. Quy tắc tổng tạm chưa có kết luận, không báo “quỹ không đủ” từ dữ liệu thiếu. Điều này không có nghĩa bộ kế hoạch hợp lệ: lỗi nền vẫn chặn chốt.

Các quy tắc workshop đọc phần dữ liệu chúng cần. Nếu số buổi hợp lệ nhưng phút còn trống, vẫn có thể nói “workshop cần hai buổi”; không cần chờ mọi trường cùng đầy mới cập nhật một quy tắc đã đủ đầu vào.

### Đánh giá không đồng nghĩa yêu cầu trình duyệt hiện hộp lỗi

Đọc `validity` không phải lệnh hiện tooltip. Demo đồng bộ custom validity và đoạn lỗi trong lúc sửa, còn `reportValidity()` chỉ chạy khi người dùng bấm nút chốt. Đối tượng `ValidityState` là live; nếu cần giữ lịch sử phải chép các Boolean/chuỗi cần thiết, không giữ object đó rồi coi như ảnh chụp. [HTML Standard: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api)

### Luồng phụ thuộc và quyền chốt

Sơ đồ thể hiện đường dữ liệu, không phải thứ tự phát sự kiện bắt buộc của mọi trình duyệt. Các mũi tên từ ba trường số đi vào cùng phép tính nhắc rằng đổi một nguồn phải cập nhật cả lỗi ở quỹ.

```mermaid
flowchart TD
  A["Đổi control hoặc nạp mẫu"] --> B["Xóa custom message do mình sở hữu"]
  B --> C{"Đang composition?"}
  C -->|Có| D["Hoãn đánh giá và không chốt"]
  C -->|Không| E["Đọc native và model hiện tại"]
  E --> M["mode và đầu vào đủ điều kiện"]
  E --> S["sessions đủ điều kiện"]
  E --> T["minutes đủ điều kiện"]
  E --> Q["capacity đủ điều kiện"]
  M --> W["Đánh giá điều kiện workshop"]
  S --> W
  T --> W
  S --> U["Tính tổng khi đủ buổi và phút"]
  T --> U
  U --> V["So tổng với quỹ khi quỹ hợp lệ"]
  Q --> V
  W --> F["Một bộ điều khiển đặt lỗi và phản hồi"]
  V --> F
  F --> G{"Có yêu cầu chốt rõ ràng?"}
  G -->|Không| H["Chỉ cập nhật preview"]
  G -->|Có| I["reportValidity và đọc lại model"]
  I --> J{"Không đổi dữ kiện và mọi điều kiện đạt?"}
  J -->|Không| K["Giữ snapshot cũ"]
  J -->|Có| L["Chép snapshot primitive mới"]
```

## 4. Ví dụ hoàn chỉnh: kế hoạch đọc có ba quy tắc liên trường

Tạo một file `dependent-plan.html` bằng toàn bộ mã dưới đây rồi mở trong môi trường phát triển web có JavaScript. Mẫu chỉ chốt một snapshot trong bộ nhớ trang; tải lại sẽ mất snapshot đó.

Mặc định là `self, 2, 30, 120`: tổng 60 phút. Hai nút nạp mẫu dùng giá trị giả cố định. Nút khôi phục chỉ đưa **các control** về mặc định HTML; không xóa snapshot đã chốt trước đó. Nút gỡ kết thúc bộ điều khiển và khóa phần thử, không xóa file hay nội dung bài.

### Hợp đồng đầu vào và đầu ra của tình huống

Tình huống là kế hoạch học giả trong một tuần, không phải lịch của người thật. Các bộ dưới đây theo thứ tự `mode, sessions, minutes, capacity`; “được chốt” chỉ có nghĩa khi bấm nút chốt và bộ vẫn không đổi trong lúc kiểm tra.

| Đầu vào | Kết quả cần quan sát | Quyết định khi yêu cầu chốt |
| --- | --- | --- |
| `self, 2, 30, 120` | Tổng 60; không có lỗi | Tạo snapshot self/2/30/120, total 60 |
| `workshop, 1, 15, 120` | Tổng 15; hai lỗi riêng ở sessions và minutes | Không thay snapshot đã có |
| `workshop, 3, 30, 120` | Tổng 90; không có lỗi | Tạo snapshot workshop/3/30/120, total 90 |
| `workshop, 5, 30, 120` | Tổng 150; lỗi ở capacity dù vừa sửa sessions | Không thay snapshot đã có |
| `workshop, 4, 30, 120` | Tổng đúng bằng quỹ 120; lỗi quỹ được gỡ | Tạo snapshot total 120 |
| `self, rỗng, 30, 120` | Lỗi required của sessions; chưa có tổng, không giữ lỗi quỹ cũ | Không tạo snapshot mới |

**Hai trường hợp biên cần tách riêng:** tổng bằng quỹ được phép vì quy tắc dùng `>`, không dùng `>=`; phút bằng 20 vẫn sai bước HTML dù là một con số. Ở ca thứ hai, không tính tổng bằng 20 rồi dùng nó như dữ kiện hợp lệ. Không phụ thuộc vào câu chữ thông báo native vì ngôn ngữ và UI khác nhau giữa trình duyệt.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kế hoạch đọc có trường phụ thuộc</title>
<style>
  body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem;
    font: 1rem/1.6 system-ui, sans-serif; color: #172a3a; }
  fieldset { padding: 1rem; }
  .field { margin-block: 1rem; }
  label { display: block; font-weight: 600; }
  input, select, button { font: inherit; }
  input, select { max-width: 100%; padding: .35rem; }
  [aria-invalid="true"] { border: 2px solid #a62036; }
  .hint { margin: .15rem 0; color: #405566; }
  .error { margin: .2rem 0; color: #a62036; min-height: 1.6em; }
  button { margin: .3rem .3rem .3rem 0; padding: .45rem .7rem; }
  pre { padding: 1rem; background: #eef3f6; white-space: pre-wrap;
    overflow-wrap: anywhere; }
  :focus-visible { outline: 3px solid #176db2; outline-offset: 3px; }
</style>
<main id="lab">
  <h1>Kế hoạch đọc thử</h1>
  <p id="rules">Workshop cần ít nhất 2 buổi và 30 phút mỗi buổi.
    Với mọi chế độ, tổng phút không vượt quỹ. Tất cả trường đều bắt buộc.
    Không nhập dữ liệu cá nhân; trang không lưu hoặc gửi dữ liệu.</p>

  <form id="plan" method="dialog" aria-describedby="rules">
    <fieldset id="controls">
      <legend>Các lựa chọn của kế hoạch</legend>
      <div class="field">
        <label for="mode">Chế độ</label>
        <select id="mode" name="mode" required
          aria-describedby="mode-help mode-error">
          <option value="self" selected>Tự học</option>
          <option value="workshop">Workshop mẫu</option>
        </select>
        <p class="hint" id="mode-help">Đổi chế độ sẽ xét lại hai trường bên dưới.</p>
        <p class="error" id="mode-error"></p>
      </div>
      <div class="field">
        <label for="sessions">Số buổi trong tuần</label>
        <input id="sessions" name="sessions" type="number"
          min="1" max="7" step="1" required value="2"
          aria-describedby="sessions-help sessions-error">
        <p class="hint" id="sessions-help">Số nguyên 1–7; workshop cần ít nhất 2.</p>
        <p class="error" id="sessions-error"></p>
      </div>
      <div class="field">
        <label for="minutes">Phút mỗi buổi</label>
        <input id="minutes" name="minutes" type="number"
          min="15" max="60" step="15" required value="30"
          aria-describedby="minutes-help minutes-error">
        <p class="hint" id="minutes-help">15, 30, 45 hoặc 60; workshop cần ít nhất 30.</p>
        <p class="error" id="minutes-error"></p>
      </div>
      <div class="field">
        <label for="capacity">Quỹ phút trong tuần</label>
        <input id="capacity" name="capacity" type="number"
          min="30" max="300" step="15" required value="120"
          aria-describedby="capacity-help capacity-error">
        <p class="hint" id="capacity-help">30–300, bước 15; có thể sửa quỹ hoặc sửa buổi/phút.</p>
        <p class="error" id="capacity-error"></p>
      </div>
      <p id="preview">Chưa đọc kế hoạch.</p>
      <button id="accept" type="button">Chốt cục bộ</button>
      <button id="bad-sample" type="button">Nạp mẫu workshop chưa đạt</button>
      <button id="good-sample" type="button">Nạp mẫu workshop đạt</button>
      <button id="defaults" type="button">Khôi phục control mặc định</button>
    </fieldset>
  </form>
  <button id="dispose" type="button">Gỡ bộ điều khiển</button>
  <p id="status" role="status">Chưa chốt snapshot nào.</p>
  <h2>Snapshot gần nhất đã chốt</h2>
  <pre id="accepted">Chưa có.</pre>
</main>
<script>
(() => {
  "use strict";
  const root = document.getElementById("lab");
  const form = root.querySelector("#plan");
  const fieldset = root.querySelector("#controls");
  const names = ["mode", "sessions", "minutes", "capacity"];
  const fields = Object.fromEntries(
    names.map(name => [name, root.querySelector("#" + name)])
  );
  const errors = Object.fromEntries(
    names.map(name => [name, root.querySelector("#" + name + "-error")])
  );
  const preview = root.querySelector("#preview");
  const status = root.querySelector("#status");
  const acceptedOutput = root.querySelector("#accepted");
  const disposeButton = root.querySelector("#dispose");
  const fieldSet = new Set(Object.values(fields));
  const keyFor = new Map(names.map(name => [fields[name], name]));
  const revealFrom = {
    mode: ["mode", "sessions", "minutes"],
    sessions: ["sessions", "capacity"],
    minutes: ["minutes", "capacity"],
    capacity: ["capacity"]
  };
  const revealed = new Set();
  const composing = new Set();
  const registry = [];
  let attempted = false;
  let disposed = false;
  let checking = false;
  let resetTimer = null;
  let lastSignature = "";
  let revision = 0;
  let acceptedCount = 0;

  function listen(target, type, callback) {
    target.addEventListener(type, callback);
    registry.push([target, type, callback]);
  }

  function blankIssues() {
    return { mode: "", sessions: "", minutes: "", capacity: "" };
  }

  // Hàm thuần: nhận số hoặc null, không đọc và không sửa control.
  function assess(model) {
    const issues = blankIssues();
    const modeOK = model.mode === "self" || model.mode === "workshop";
    const sessionsOK = Number.isInteger(model.sessions) &&
      model.sessions >= 1 && model.sessions <= 7;
    const minutesOK = Number.isInteger(model.minutes) &&
      model.minutes >= 15 && model.minutes <= 60 && model.minutes % 15 === 0;
    const capacityOK = Number.isInteger(model.capacity) &&
      model.capacity >= 30 && model.capacity <= 300 && model.capacity % 15 === 0;

    if (!modeOK) issues.mode = "Chọn một chế độ của phòng thử.";
    if (!sessionsOK) issues.sessions = "Cần số buổi nguyên từ 1 đến 7.";
    if (!minutesOK) issues.minutes = "Cần 15, 30, 45 hoặc 60 phút mỗi buổi.";
    if (!capacityOK) issues.capacity = "Cần quỹ 30–300 phút, bước 15.";

    if (model.mode === "workshop" && sessionsOK && model.sessions < 2) {
      issues.sessions = "Workshop cần ít nhất 2 buổi; tăng số buổi hoặc đổi chế độ.";
    }
    if (model.mode === "workshop" && minutesOK && model.minutes < 30) {
      issues.minutes = "Workshop cần ít nhất 30 phút mỗi buổi; tăng thời lượng hoặc đổi chế độ.";
    }

    const total = sessionsOK && minutesOK ? model.sessions * model.minutes : null;
    if (total !== null && capacityOK && total > model.capacity) {
      issues.capacity = "Kế hoạch cần " + total + " phút nhưng quỹ chỉ có " +
        model.capacity + ". Tăng quỹ hoặc giảm số buổi/phút.";
    }
    return { issues, total };
  }

  function clearOwnedMessages() {
    for (const name of names) fields[name].setCustomValidity("");
  }

  function clearFeedback() {
    for (const name of names) {
      errors[name].textContent = "";
      fields[name].removeAttribute("aria-invalid");
    }
  }

  function signature() {
    return JSON.stringify(names.map(name => fields[name].value));
  }

  function reconcile() {
    if (disposed) return null;
    const currentSignature = signature();
    if (currentSignature !== lastSignature) {
      lastSignature = currentSignature;
      revision += 1;
    }
    clearOwnedMessages();

    if (composing.size > 0) {
      clearFeedback();
      preview.textContent = "Đang biên tập; chưa tính lại quy tắc và chưa thể chốt.";
      return null;
    }

    const nativeErrors = blankIssues();
    let configurationOK = true;
    for (const name of names) {
      const field = fields[name];
      if (field.form !== form || !field.willValidate) {
        configurationOK = false;
        nativeErrors[name] = "Cấu hình mẫu đã đổi: control phải thuộc form và tham gia xác thực.";
      } else if (!field.validity.valid) {
        nativeErrors[name] = field.validationMessage || "Sửa giá trị theo hướng dẫn của ô.";
      }
    }
    function numberFor(name) {
      if (nativeErrors[name]) return null;
      const number = fields[name].valueAsNumber;
      return Number.isFinite(number) ? number : null;
    }
    const model = {
      mode: nativeErrors.mode ? "" : fields.mode.value,
      sessions: numberFor("sessions"),
      minutes: numberFor("minutes"),
      capacity: numberFor("capacity")
    };
    const result = assess(model);
    const messages = blankIssues();

    for (const name of names) {
      // Không chuyển lỗi native thành customError.
      if (!nativeErrors[name]) {
        fields[name].setCustomValidity(result.issues[name]);
      }
      messages[name] = nativeErrors[name] || result.issues[name];
      const visible = attempted || revealed.has(name);
      errors[name].textContent = visible ? messages[name] : "";
      if (visible && messages[name]) {
        fields[name].setAttribute("aria-invalid", "true");
      } else {
        fields[name].removeAttribute("aria-invalid");
      }
    }

    const ok = configurationOK && names.every(name => messages[name] === "");
    preview.textContent = result.total === null
      ? "Chưa đủ số buổi và phút hợp lệ để tính tổng."
      : "Tổng đang tính: " + result.total + " phút. " +
        (ok ? "Bộ hiện tại đạt quy tắc mẫu; chưa tự chốt."
          : "Bộ hiện tại chưa đạt; xem lỗi ở các trường liên quan.");

    return { model, messages, ok, signature: currentSignature, revision };
  }

  function revealDependencies(name) {
    for (const affected of revealFrom[name]) revealed.add(affected);
  }

  function onEdit(event) {
    if (disposed || !fieldSet.has(event.target)) return;
    const name = keyFor.get(event.target);
    revealDependencies(name);
    if (event.isComposing === true) composing.add(event.target);
    reconcile();
  }

  function onCompositionStart(event) {
    if (disposed || !fieldSet.has(event.target)) return;
    composing.add(event.target);
    reconcile();
  }

  function onCompositionEnd(event) {
    if (disposed || !fieldSet.has(event.target)) return;
    composing.delete(event.target);
    revealDependencies(keyFor.get(event.target));
    reconcile();
  }

  function accept() {
    if (disposed || checking) return;
    if (composing.size > 0) {
      status.textContent = "Hoàn tất phiên biên tập trước khi chốt.";
      return;
    }
    checking = true;
    try {
      attempted = true;
      const before = reconcile();
      if (!before) return;
      const reported = form.reportValidity();
      if (disposed) return;
      const after = reconcile();
      if (!after) {
        status.textContent = "Đang biên tập; snapshot cũ được giữ nguyên.";
        return;
      }
      if (before.signature !== after.signature) {
        status.textContent = "Giá trị đổi trong lúc kiểm tra; xem lại rồi chốt lần nữa.";
        return;
      }
      if (!reported || !after.ok) {
        status.textContent = "Chưa chốt. Sửa các trường đang có lỗi; snapshot cũ vẫn còn.";
        return;
      }
      // Tất cả trường ở đây là primitive; bản chốt không giữ control/ValidityState.
      const accepted = {
        ...after.model,
        total: after.model.sessions * after.model.minutes,
        revision: after.revision
      };
      acceptedCount += 1;
      acceptedOutput.textContent = JSON.stringify(accepted, null, 2);
      status.textContent = "Đã chốt cục bộ lần " + acceptedCount +
        ". Chưa lưu hoặc gửi tới nơi nào.";
    } finally {
      checking = false;
    }
  }

  function loadSample(sample) {
    if (disposed || composing.size > 0) return;
    for (const name of names) fields[name].value = String(sample[name]);
    for (const name of names) revealed.add(name);
    reconcile();
    status.textContent = "Đã nạp lựa chọn giả; chưa chốt snapshot.";
  }

  function onReset(event) {
    if (disposed || event.target !== form) return;
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => {
      resetTimer = null;
      if (disposed) return;
      // Đọc trạng thái thực sau reset; vẫn đúng nếu handler khác đã hủy reset.
      composing.clear();
      attempted = false;
      revealed.clear();
      reconcile();
      status.textContent = "Đã đọc lại control sau yêu cầu reset; snapshot chốt không đổi.";
    }, 0);
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    clearTimeout(resetTimer);
    resetTimer = null;
    composing.clear();
    for (const [target, type, callback] of registry) {
      target.removeEventListener(type, callback);
    }
    registry.length = 0;
    clearOwnedMessages();
    clearFeedback();
    fieldset.disabled = true;
    disposeButton.disabled = true;
    preview.textContent = "Bộ điều khiển đã gỡ; phần dữ kiện còn để đọc.";
    status.textContent = "Đã gỡ. Snapshot cuối được giữ, không còn nhận lệnh của mẫu.";
  }

  listen(form, "input", onEdit);
  listen(form, "change", onEdit);
  listen(form, "compositionstart", onCompositionStart);
  listen(form, "compositionend", onCompositionEnd);
  listen(form, "reset", onReset);
  listen(form, "submit", event => {
    event.preventDefault(); // Phòng thử không gửi form, kể cả đường Enter.
  });
  listen(root.querySelector("#accept"), "click", accept);
  listen(root.querySelector("#bad-sample"), "click", () => {
    loadSample({ mode: "workshop", sessions: 1, minutes: 15, capacity: 120 });
  });
  listen(root.querySelector("#good-sample"), "click", () => {
    loadSample({ mode: "workshop", sessions: 3, minutes: 30, capacity: 120 });
  });
  listen(root.querySelector("#defaults"), "click", () => {
    if (!disposed && composing.size === 0) form.reset();
  });
  listen(disposeButton, "click", dispose);
  reconcile();
})();
</script>
</html>
```

### Cách quan sát kết quả

Mẫu chưa đạt có hai lỗi riêng: số buổi và phút/buổi của workshop. Đổi chế độ về tự học mà không sửa hai con số phải xóa **cả hai** custom message, vì hai điều kiện đó không còn áp dụng. Không đợi người học quay lại từng ô mới xóa lỗi.

Từ mẫu đạt `workshop, 3, 30, 120`, đổi số buổi thành `5`: tổng là 150 phút, lỗi xuất hiện ở quỹ. Giữ quỹ nguyên và đưa số buổi về `4`: tổng bằng 120, lỗi quỹ phải biến mất. Cả hai lần đều là thay đổi ở số buổi, không phải ở control giữ thông báo lỗi.

Khi xóa số buổi, lỗi native của số buổi được giữ. Tổng chuyển sang chưa đủ dữ kiện, custom error “quỹ không đủ” từ phép tính cũ không được tồn tại. Sau khi điền lại, tổng và lỗi liên quan được tính từ bộ hiện tại.

### Những lựa chọn thiết kế có ý nghĩa

- **Một vòng đồng bộ, một chủ sở hữu:** thứ tự xóa–đọc–tính–đặt diễn ra trong cùng hàm. Custom error cũ không lọt vào điều kiện “đủ dữ liệu” của vòng mới.
- **Hàm quy tắc không viết DOM:** `assess()` có thể thử bằng object thuần. Việc gắn lỗi vào control là phần adapter riêng.
- **Chốt khác preview:** các lần sửa làm đổi preview và revision, không sửa snapshot đã nhận. Người học có thể đối chiếu hai thời điểm.
- **Không ghi ngược dữ liệu để sửa lỗi:** bộ kiểm tra không tự tăng quỹ, đổi mode, làm tròn phút hoặc cắt số buổi.
- **Báo lỗi và quyền chốt tách riêng:** lỗi có thể đã được tính nhưng chỉ hiện theo vùng vừa bị ảnh hưởng; bấm chốt mở toàn bộ phản hồi. Tooltip native không xuất hiện trên mỗi phím.

Mã gọi `reportValidity()` trên yêu cầu rõ ràng. Giá trị trả về diễn tả kết quả xác thực của lời gọi, không phải biên nhận lưu dữ liệu. Việc hiển thị UI và di chuyển focus tùy nền tảng; các đoạn lỗi liên kết bằng `aria-describedby` vẫn là phản hồi cần kiểm tra bằng bàn phím và công nghệ hỗ trợ. [MDN: reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity)

## 5. Đổi A phải làm lỗi B đổi, nhưng không nhất thiết xóa giá trị B

Khi quy tắc không còn áp dụng, có ít nhất ba quyết định riêng:

1. Giá trị người học đã nhập có nên còn trong control không?
2. Field có được tính vào model của chế độ hiện tại không?
3. Custom message, trạng thái hiển thị và quyền chốt cần thay thế như thế nào?

Trong mẫu, đổi `workshop` sang `self` giữ số buổi và thời lượng. Chỉ các yêu cầu bổ sung của workshop được gỡ. Đây là lựa chọn sản phẩm để không làm mất thao tác nhập.

Với một form khác, nếu chọn “không dùng phần mở rộng” thì có thể disable cả nhóm. Khi đó cần quy định model bỏ nhóm hay giữ bản nháp riêng; không dùng việc control bị ẩn bằng CSS để tự suy ra nó đã hết tham gia. Demo này không có nhánh disable phụ thuộc; `willValidate` false được coi là thay đổi cấu hình ngoài hợp đồng, không được chốt lặng lẽ.

Cũng đừng dùng `FormData` như bộ kiểm tra nghiệp vụ. Danh sách entry và việc một nhóm trường đồng nhất là hai câu hỏi khác nhau. Sau khi có dữ kiện, vẫn cần quy tắc của kế hoạch và lớp kiểm tra ở bên tiếp nhận nếu ứng dụng thật gửi dữ liệu. Bài mẫu không gọi bên tiếp nhận nào.

### Nhiều lỗi cùng lúc cần thứ tự trình bày, không phải thứ tự sửa độc đoán

Với `workshop, 1, 15, 30`, có lỗi workshop ở số buổi và phút/buổi. Quỹ chưa thiếu vì 15 không vượt 30. Nếu người học tăng buổi lên 3, lỗi số buổi hết, lỗi thời lượng còn và quỹ giờ thiếu: 45 > 30. Đó là **kết quả đúng của dữ kiện mới**, không phải lỗi nhấp nháy do validator.

Không hứa “sửa một ô sẽ luôn làm giảm đúng một lỗi”. Hãy nói rõ mỗi thông báo tương ứng với quan hệ nào. Thông báo quỹ đưa cả hai cách sửa: đổi quỹ hoặc thay kế hoạch; không ép người học phải sửa đúng control đang mang lỗi.

## 6. Đồng bộ giá trị bằng mã, reset và phiên biên tập

Gán `field.value` không tự tạo một lần `input` của người dùng. Hai nút nạp mẫu vì vậy gọi `reconcile()` trực tiếp sau khi đặt đủ bốn property. Không phát một loạt sự kiện giả để làm bộ kiểm tra tưởng mỗi trường đã được người dùng sửa riêng. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

`change` bổ sung một ranh giới chốt theo loại control, không thay thế mọi lần cập nhật cần thiết trong lúc sửa. Mẫu nghe cả `input` và `change`; tính lại cùng bộ dữ kiện là an toàn, vì vòng đồng bộ không tăng số lần chốt và không sửa control. [MDN: change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event)

Lệnh `reset()` phục hồi mặc định của control, không hiểu các biến `attempted`, tập vùng lỗi đã mở hay snapshot nghiệp vụ. Handler của mẫu xếp một lần đọc sau lượt reset, xóa trạng thái hiển thị cũ rồi tính lại theo control thực. Nó không đoán rằng reset chắc chắn đã diễn ra: handler khác có thể hủy yêu cầu. [MDN: reset](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset), [HTML Standard: resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form)

Trong phiên composition, mẫu không tính lại quan hệ và không cho chốt; nó không ghi lại `value`, thay node hoặc điều khiển vùng chọn. Sau `compositionend`, bộ kiểm tra đọc lại giá trị hiện tại. Không suy một chuỗi event tuyệt đối giống nhau trên mọi bộ gõ; phần kiểm thử trình duyệt phải tách khỏi thử hàm quy tắc bằng object.

## 7. Ma trận thử độc lập và tầng bằng chứng

Mỗi dòng dưới là một ca mới. Nạp lại trang hoặc đưa các field về đúng bộ dữ kiện được nêu; không cộng dồn bộ đếm chốt giữa các ca.

| Ca | Bộ đầu vào hoặc thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| Mặc định | `self, 2, 30, 120` | Tổng 60, không lỗi; chỉ chốt sau nút riêng |
| Đổi điều kiện | `workshop, 1, 15, 120` rồi đổi `self` | Hai lỗi workshop biến mất, số 1 và 15 còn nguyên |
| Sửa nguồn của lỗi ở ô khác | `self, 5, 30, 120` rồi đổi buổi thành 4 | Lỗi quỹ hết dù không chạm ô quỹ |
| Thiếu đầu vào | Xóa số buổi sau một ca quỹ thiếu | Lỗi nền ở buổi; không còn custom quỹ từ tổng cũ |
| Hai quy tắc độc lập | `workshop, 1, 15, 120` rồi chỉ sửa buổi thành 2 | Lỗi buổi hết, lỗi phút còn |
| Bằng biên | `workshop, 4, 30, 120` | Tổng đúng bằng quỹ, đạt |
| Vượt bước | Phút = 20 | Lỗi native về bước; không lấy 20 để kết luận tổng mẫu |
| Chốt rồi sửa | Chốt mẫu đạt, sau đó đổi phút | Preview thay đổi; JSON chốt cũ không tự đổi |
| Reset | Sau chốt, sửa và bấm khôi phục control | Control trở về mặc định; snapshot vẫn là bản đã chốt |
| Gỡ | Có lỗi rồi gỡ bộ điều khiển | Listener bị gỡ, custom message của mẫu được xóa, vùng thử bị khóa |

**Thử hàm thuần:** đưa object vào `assess()`, so chuỗi lỗi và total. Nó chứng minh công thức và chính sách chia lỗi, không chứng minh trình duyệt tạo `stepMismatch` đúng hay tooltip xuất hiện.

**Thử tích hợp có kiểm soát:** mô phỏng control, native-state, sự kiện và timer để xem thứ tự xóa lỗi, cập nhật phụ thuộc, reset và cleanup. Kết quả chỉ có ý nghĩa với hợp đồng mô phỏng đã nêu.

**Thử trình duyệt thật:** gõ/xóa số, đổi select, dùng Tab/Shift+Tab, bấm chốt và reset; đối chiếu nhãn, vị trí focus, error text và native UI trên môi trường được hỗ trợ. Nếu thử composition, dùng bộ gõ thật chứ không chỉ dispatch event tên giống.

Ca số vượt bước do mã gán và do người nhập cũng cần ghi rõ cách tạo; không dùng mock validity làm bằng chứng cho thuật toán nền tảng. Với mẫu số này, nghiệm thu toàn bộ giao diện đòi hỏi thử control native; bài không đưa ra số đo hiệu năng hay cam kết về hình thức tooltip.

## 8. Quy tắc phụ thuộc lớn lên: giữ ranh giới đánh giá

### Tránh vòng phản hồi do chính validator sửa dữ kiện

Nếu validator quỹ tự nâng quỹ lên bằng tổng, rồi validator chế độ tự hạ thời lượng, kết quả cuối phụ thuộc thứ tự hai bộ ghi. Người học mất cơ hội quyết định điều muốn sửa.

Giữ các tầng:

- Đọc dữ liệu một lần.
- Đánh giá các điều kiện.
- Thu thập thông báo.
- Ghi phản hồi.
- Đổi dữ liệu chỉ khi có lệnh sản phẩm riêng, được đặt tên rõ.

Hai điều kiện có thể đọc cùng trường mà không tạo vòng lặp. Vòng lặp thường xuất hiện khi kết quả của một quy tắc bị dùng để tự sửa đầu vào của quy tắc khác và kích hoạt lại đường cập nhật.

### Thêm nhóm lặp phải định danh theo record, không chỉ theo vị trí

Nếu sau này kế hoạch gồm nhiều hàng, một lỗi “hàng 2” gắn với index có thể chuyển sang hàng khác sau khi xóa hoặc sắp xếp. Quy tắc tổng cần ID và snapshot của những hàng hiện hành. Chỉ field còn thuộc hàng và lần mount hiện tại mới được nhận thông báo.

Không cache mãi một mảng control rồi dùng nó làm danh sách hàng sống. Chọn cách chụp thành viên hiện tại hoặc cập nhật registry theo vòng đời; xác nhận cả lỗi của hàng vừa bị bỏ được gỡ khỏi tổng hợp.

### Công việc chậm cần quyền cập nhật riêng

Ba quy tắc của bài là đồng bộ, nên không cần gửi dữ liệu hoặc debounce chúng. Nếu ứng dụng thật kiểm tra một lịch bên ngoài, kết quả thuộc **bộ đầu vào đã chụp**, không thuộc riêng control hiển thị lỗi.

Ví dụ: kết quả về quỹ phải gắn ít nhất mode, buổi, phút, quỹ và phiên/revision có liên quan. Khi một trong các phụ thuộc đổi, kết quả cũ không được gắn lại lên giá trị mới. Hủy request là hợp tác dừng công việc; vẫn cần kiểm tra quyền nhận kết quả khi Promise tiếp tục. Không để `finally` của lượt cũ xóa trạng thái bận của lượt mới.

Đây là ranh giới thiết kế cho phần mở rộng, không phải một tính năng mạng bị giấu trong demo. Nếu không cần dữ kiện ngoài, giữ kiểm tra cục bộ là lựa chọn đơn giản hơn.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo đường dữ liệu trước khi thêm validator hoặc thêm listener. Mỗi cách sửa dưới đây vẫn giữ một bộ điều khiển duy nhất sở hữu custom validity.

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa cụ thể |
| --- | --- | --- |
| Đổi mode về self nhưng lỗi workshop còn | Chỉ xét ô đang sửa hoặc chỉ có nhánh đặt lỗi | Cho đổi mode chạy lại bộ quy tắc; xóa lỗi đã sở hữu trước khi đánh giá để điều kiện không còn áp dụng không giữ thông báo |
| Sửa đúng rồi mà valid luôn false | Đọc custom error cũ như điều kiện chặn tính lại | Gọi `setCustomValidity("")` trên các slot mình sở hữu trước khi đọc cờ native; sau đó tính và đặt kết quả mới |
| Xóa số buổi mà tổng thành 0 | Dùng `Number("")` trước khi xác nhận control hợp lệ | Kiểm tra lỗi native, đọc `valueAsNumber`, chuyển dữ kiện chưa dùng được thành `null` và chỉ nhân khi hai toán hạng sẵn sàng |
| Thông báo của quy tắc khác biến mất | Nhiều bộ ghi cùng một custom-message slot | Để các quy tắc trả issues; tổng hợp ưu tiên trong một hàm và chỉ adapter của bộ điều khiển gọi `setCustomValidity()` |
| Mỗi lần sửa có tooltip hoặc focus nhảy | Đường preview gọi `reportValidity()` | Chỉ đọc validity và cập nhật đoạn lỗi lúc sửa; chuyển report tương tác sang thao tác chốt rõ ràng |
| Nạp mẫu bằng mã nhưng lỗi không đổi | Chờ sự kiện người dùng sau khi gán property | Sau khi gán đủ bốn giá trị, gọi `reconcile()` một lần; không phát sự kiện change giả trên ô giữ lỗi |
| Reset xong lỗi thuộc dữ kiện cũ | Đọc control trong reset trước hành vi mặc định hoặc quên UI state | Lên lịch đọc lại sau yêu cầu reset, dùng giá trị thực kể cả khi reset bị hủy; đồng thời đặt lại attempted và revealed |
| Snapshot đã chốt tự đổi khi sửa tiếp | Lưu control, Event hoặc object live thay cho dữ liệu | Chép các trường primitive vào object mới tại ranh giới chốt; không đọc control để dựng lại “snapshot cũ” |
| Gỡ view rồi phản hồi cũ quay lại | Timer hay công việc chậm vẫn giữ quyền ghi | Hủy reset timer, tháo listener, đánh dấu disposed và kiểm tra trạng thái trước callback; mở rộng bất đồng bộ phải kiểm tra thêm phiên/revision |
| Các cờ native đều đạt nhưng bộ dữ liệu sai | HTML không diễn tả tổng hoặc miền mã nghiệp vụ | Giữ ràng buộc HTML; thêm `assess(model)` cho điều kiện liên trường và kiểm tra đồng thời messages cùng cấu hình trước khi chốt |

Khi báo lỗi cho người dùng, đặt hướng sửa cạnh field và liên kết thông báo với control. Không chỉ dùng màu và không xóa nhãn/hướng dẫn cũ khi thay lỗi. Chọn thời điểm thông báo để người học có thể sửa, thay vì đọc lại toàn bộ form trên mọi thay đổi. [WAI: validating input](https://www.w3.org/WAI/tutorials/forms/validation/), [WAI: user notifications](https://www.w3.org/WAI/tutorials/forms/notifications/)

## Bài thực hành

### Bài 1. Theo dấu điều kiện bị gỡ

Dùng trang mới. Nạp mẫu `workshop, 1, 15, 120` rồi đổi chế độ về `self`, không sửa con số.

Ghi lại custom error của số buổi, phút và quỹ trước/sau. Giải thích vì sao giữ giá trị cũ nhưng xóa hai thông báo không phải là bỏ qua quy tắc đang áp dụng.

Đầu ra cần có: bảng hai thời điểm, tổng 15 phút và kết luận có thể chốt ở bộ self đó.

### Bài 2. Lỗi ở field không nhận thao tác sửa

Dùng ca mới `self, 5, 30, 120`. Chỉ đổi số buổi thành `4`. Sau đó đổi thành `6`.

Dự đoán total và thông báo quỹ qua ba thời điểm; chỉ ra hai phụ thuộc khác ngoài quỹ cần có trong quy tắc đó.

Đầu ra cần có: tổng 150 → 120 → 180, lỗi thiếu quỹ → hết → thiếu quỹ; không cần tạo sự kiện change giả ở capacity.

### Bài 3. Đầu vào thiếu không được coi như một kế hoạch 0 phút

Dùng ca mới `self, 5, 30, 120` rồi xóa số buổi. Nêu đầu vào primitive mà `numberFor("sessions")` trả về, điều `assess()` có thể kết luận và lý do snapshot chốt cũ phải giữ nguyên nếu bấm chốt.

Đầu ra cần có: `null`, total chưa có, lỗi nền ở sessions, không có custom message quỹ của tổng 150 cũ; không tăng số lần chốt.

### Bài 4. Thêm điều kiện mà không tạo chủ sở hữu thứ hai

Trên bản sao mới, thêm quy tắc: khi mode là workshop, quỹ không thấp hơn 90 phút, kể cả khi tổng nhỏ hơn. Chọn cách ưu tiên giữa “quỹ tối thiểu workshop” và “tổng vượt quỹ”.

Yêu cầu: cập nhật hàm quy tắc, bảng phụ thuộc và hướng dẫn tương ứng; thêm `capacity` vào `revealFrom.mode` vì chế độ nay ảnh hưởng cả lỗi quỹ. Không thêm một handler tự ghi custom message ngoài bộ điều khiển. Thử `workshop, 2, 30, 60`; `workshop, 4, 30, 90`; `self, 2, 30, 60`.

Đầu ra cần có: bảng chính sách thông báo cho ba ca; giải thích trường hợp nhiều lý do cùng tác động capacity và xác nhận đổi mode cập nhật được lỗi.

### Bài 5. Chứng minh snapshot và vòng đời tách khỏi control

Dùng bản mới, chốt mẫu workshop đạt `3 × 30, quỹ 120`. Sửa phút thành 45 để bộ hiện tại không đạt, rồi khôi phục control mặc định. Cuối cùng gỡ bộ điều khiển.

Ghi JSON snapshot ở cả ba thời điểm sau chốt, sau sửa và sau reset/gỡ. Chỉ ra timer nào cần hủy nếu dispose được gọi ngay sau yêu cầu reset.

Đầu ra cần có: snapshot vẫn là workshop/3/30/120 với total 90; control mặc định là self/2/30/120; callback reset cũ không được cập nhật sau dispose. Không dùng một Event hoặc ValidityState giữ lại làm bằng chứng snapshot.

### Đáp án và hướng dẫn bài thực hành

<details>
<summary>Đáp án bài 1: điều kiện hết áp dụng</summary>

| Thời điểm | Lỗi custom sessions | Lỗi custom minutes | Lỗi custom capacity | Tổng |
| --- | --- | --- | --- | --- |
| Workshop, 1, 15, 120 | Cần ít nhất 2 buổi | Cần ít nhất 30 phút/buổi | Không | 15 |
| Self, 1, 15, 120 | Không | Không | Không | 15 |

Các con số không đổi; điều kiện `mode === "workshop"` đã false. Vì thế xóa hai lỗi là áp dụng đúng hợp đồng mới, không phải miễn kiểm tra. Bốn control vẫn đạt miền riêng, tổng không vượt 120; bấm chốt có thể tạo snapshot self/1/15/120 với total 15. Việc đổi mode tự nó chưa tạo snapshot.

</details>

<details>
<summary>Đáp án bài 2: sửa nguồn chứ không sửa nơi giữ lỗi</summary>

Với sessions lần lượt 5, 4, 6, tổng lần lượt là 150, 120, 180. Ở capacity 120, kết quả lần lượt là lỗi vượt quỹ, không lỗi, lỗi vượt quỹ; bằng quỹ là hợp lệ. Quy tắc đọc cả `sessions` và `minutes` ngoài `capacity`.

`onEdit` gọi `reconcile()` cho thay đổi sessions; hàm đánh giá lại tổng từ bộ hiện tại rồi đặt thông báo vào capacity. `revealFrom.sessions` còn đưa capacity vào tập lỗi được hiển thị. Không cần và không nên giả vờ người dùng đã đổi capacity.

</details>

<details>
<summary>Đáp án bài 3: chưa đủ dữ kiện không phải 0 phút</summary>

Sau khi xóa sessions, ràng buộc required tạo lỗi native. `numberFor("sessions")` trả `null`, `assess()` nhận sessions chưa hợp lệ và trả total là `null`. Do không có total, quy tắc vượt quỹ không đặt issues.capacity; thông báo quỹ từ tổng 150 của vòng trước đã bị xóa từ đầu vòng đồng bộ.

Lỗi hiển thị ở sessions lấy từ native, không biến thông báo required thành customError. Bấm chốt cho kết quả không đạt, số lần chốt không tăng và JSON đã chốt trước đó không bị viết lại. Nếu chưa chốt lần nào thì phần kết quả vẫn là “Chưa có.”

</details>

<details>
<summary>Đáp án bài 4: một slot quỹ với ưu tiên xác định</summary>

Một chính sách nhất quán là ưu tiên “quỹ workshop tối thiểu 90” trước “tổng vượt quỹ”; lỗi native vẫn được adapter ưu tiên trước cả hai. Trong `assess()`, thay khối kiểm tra vượt quỹ hiện có bằng khối sau, giữ nguyên các khai báo và quy tắc khác:

```js
if (model.mode === "workshop" && capacityOK && model.capacity < 90) {
  issues.capacity = "Workshop cần quỹ ít nhất 90 phút; tăng quỹ hoặc đổi chế độ.";
} else if (total !== null && capacityOK && total > model.capacity) {
  issues.capacity = "Kế hoạch cần " + total + " phút nhưng quỹ chỉ có " +
    model.capacity + ". Tăng quỹ hoặc giảm số buổi/phút.";
}
```

| Đầu vào | Tổng | Thông báo capacity theo chính sách |
| --- | --- | --- |
| workshop, 2, 30, 60 | 60 | Quỹ workshop ít nhất 90 |
| workshop, 4, 30, 90 | 120 | Tổng vượt quỹ 90 |
| self, 2, 30, 60 | 60 | Không có lỗi |
| workshop, 4, 30, 60 | 120 | Quỹ workshop ít nhất 90 được ưu tiên; sau khi tăng quỹ phải tính lại điều kiện tổng |

Bổ sung hàng phụ thuộc `mode, capacity → capacity`, cập nhật hướng dẫn quỹ, và đổi `revealFrom.mode` thành `["mode", "sessions", "minutes", "capacity"]`. Không thêm bộ ghi lỗi khác. Thử đổi workshop/2/30/60 sang self: lỗi quỹ tối thiểu phải gỡ. Riêng workshop/4/30/60 đổi sang self vẫn vượt tổng, vì điều kiện tổng không phụ thuộc mode; không được xóa mọi lỗi capacity một cách vô điều kiện.

</details>

<details>
<summary>Đáp án bài 5: bản chốt tồn tại độc lập với phiên sửa</summary>

Ngay sau chốt, JSON chứa mode workshop, sessions 3, minutes 30, capacity 120, total 90 và revision tại thời điểm nhận. Sau sửa minutes thành 45, bộ hiện tại cần 135 phút nên lỗi capacity xuất hiện, nhưng JSON đó không đổi. Sau reset, control trở về self/2/30/120, tổng hiện tại 60; JSON vẫn là bộ workshop cũ, kể cả revision trong JSON. Dispose cũng không viết lại phần accepted.

Timer cần hủy là `resetTimer` được tạo trong `onReset`. Dispose gọi `clearTimeout`, xóa registry listener và đóng quyền bằng `disposed`; callback còn kiểm tra disposed trước khi cập nhật. Chụp JSON ở từng bước rồi so sánh chính chuỗi đó, không so qua một control hoặc ValidityState đang sống. Đọc snapshot không có nghĩa dữ liệu đã được lưu ngoài trang.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao control giữ lỗi không quyết định những trường phải lắng nghe?
2. Vì sao phải xóa custom message cũ trước khi đọc validity, và thao tác đó có xóa lỗi required không?
3. Nếu sessions hợp lệ bằng 1, mode là workshop nhưng minutes còn trống, có nên hoãn mọi quy tắc workshop không?
4. `reportValidity() === true` có đủ để khẳng định snapshot đã được chốt không? Demo kiểm tra thêm gì?
5. Khi reset bị một handler khác hủy, callback của demo phải đọc mặc định HTML hay giá trị thực còn lại?
6. Thử hàm thuần bằng object có chứng minh được tooltip, focus, bước nhập số và composition thực tế trên trình duyệt không?

### Đáp án tự kiểm tra

<details>
<summary>Đáp án câu 1: nơi báo lỗi khác nguồn dữ kiện</summary>

Lỗi tổng đặt ở capacity để có địa chỉ sửa rõ ràng, nhưng kết quả đọc sessions, minutes và capacity. Đổi bất kỳ nguồn nào đều có thể làm lỗi xuất hiện hoặc biến mất; chỉ nghe capacity sẽ giữ kết quả cũ. Bảng phụ thuộc quyết định đường tính lại, còn địa chỉ lỗi quyết định nơi trình bày.

</details>

<details>
<summary>Đáp án câu 2: tránh vòng tự giữ lỗi</summary>

Một custom message khác rỗng tự làm control không hợp lệ. Nếu dùng validity.valid false đó để bỏ qua lần đánh giá mới, thông báo không bao giờ được gỡ dù dữ liệu đã đúng. Chuỗi rỗng chỉ xóa custom error trong quyền sở hữu của bộ điều khiển; required, giới hạn và bước HTML vẫn được trình duyệt đánh giá riêng.

</details>

<details>
<summary>Đáp án câu 3: điều kiện nào đủ đầu vào thì xét điều kiện đó</summary>

Không hoãn tất cả. Quy tắc ít nhất hai buổi đã có mode và sessions hợp lệ để kết luận, nên có thể báo lỗi sessions. Quy tắc phút cần chờ dữ liệu phút; lỗi native của minutes vẫn tồn tại. Quy tắc tổng chưa tính được nên không đặt lỗi vượt quỹ dựa trên số 0 hay tổng cũ.

</details>

<details>
<summary>Đáp án câu 4: xác thực không phải biên nhận</summary>

Không. Giá trị trả về chỉ thuộc lần xác thực của lời gọi. Demo còn xác nhận bộ điều khiển chưa dispose, không composition, đọc lại model, so signature trước/sau và kiểm tra after.ok. Chỉ sau đó mới chép primitive vào accepted và tăng bộ đếm. Không có bước lưu hoặc gửi mạng nào trong mẫu.

</details>

<details>
<summary>Đáp án câu 5: tôn trọng trạng thái sau hành vi mặc định</summary>

Phải đọc giá trị thực. Sự kiện reset có thể bị hủy trước khi thuật toán reset control chạy, nên không được tự giả định mọi trường đã về mặc định. Callback sau yêu cầu reset đặt lại trạng thái hiển thị của bộ điều khiển rồi reconcile từ control đang có; snapshot cũ vẫn giữ nguyên.

</details>

<details>
<summary>Đáp án câu 6: mỗi tầng có phạm vi bằng chứng riêng</summary>

Không. Kiểm tra object thuần xác nhận miền giá trị, điều kiện và vị trí issues. Mô phỏng DOM có kiểm soát có thể kiểm tra đường đồng bộ và cleanup, nhưng không thay máy nhập liệu, native validity, UI focus hay công nghệ hỗ trợ thật. Cần thử trang trên trình duyệt mục tiêu bằng bàn phím và phương thức nhập thực tế; ghi rõ ca nào chưa được xác minh.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê từng quy tắc cùng toàn bộ phụ thuộc và control giữ lỗi trong một bảng.
- [ ] Kiểm tra mọi con số chỉ dùng khi đạt native và miền dữ liệu; dữ kiện thiếu là null, không phải 0.
- [ ] Xác nhận chỉ một bộ điều khiển sở hữu mỗi custom-message slot và xóa lỗi cũ trước khi đánh giá.
- [ ] Thử đổi mode rồi kiểm tra điều kiện không còn áp dụng đã gỡ lỗi mà không tự sửa giá trị.
- [ ] Sửa sessions hoặc minutes và kiểm tra capacity cập nhật dù người dùng không thao tác capacity.
- [ ] Thử tổng nhỏ hơn, bằng và lớn hơn quỹ, cùng ca thiếu trường và sai bước.
- [ ] Nạp mẫu bằng property rồi gọi đồng bộ trực tiếp; không dựa vào sự kiện giả.
- [ ] Thử reset bình thường và reset bị hủy, đọc dữ kiện thực sau yêu cầu và giữ nguyên snapshot.
- [ ] Kiểm tra composition không bị ghi đè dữ liệu, không chốt giữa phiên; thử lại trên trình duyệt và bộ gõ mục tiêu.
- [ ] Chốt một bộ hợp lệ rồi sửa, reset và dispose; so sánh JSON để xác nhận snapshot không biến đổi.
- [ ] Gỡ bộ điều khiển khi reset timer còn chờ; xác nhận listener và quyền cập nhật đã được thu hồi.
- [ ] Kiểm tra nhãn, liên kết mô tả, văn bản lỗi bằng bàn phím/công nghệ hỗ trợ; giữ mẫu ngoại tuyến, không thu dữ liệu thật và ghi rõ tầng thử đã làm.

## Kết luận

Trường phụ thuộc cần được kiểm tra theo **tập dữ kiện của quy tắc**, không theo riêng ô đang được sửa. Một bộ điều khiển đáng tin có đường xóa kết quả cũ, đầu vào đủ điều kiện, một chủ sở hữu phản hồi và ranh giới chốt snapshot rõ ràng.

Với form nhỏ, tính lại đầy đủ sau mọi nguồn thay đổi thường dễ đúng hơn tối ưu sớm. Khi mở rộng, giữ nguyên hợp đồng đó rồi mới thu hẹp tập quy tắc hoặc thêm công việc chậm.

## Tài liệu tham khảo

- [WHATWG HTML: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api): chuẩn cho custom validity, trạng thái live và các phương thức xác thực.
- [MDN: Using HTML form validation and the Constraint Validation API](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): hướng dẫn các ràng buộc phức tạp kết hợp nhiều field; dùng cùng đặc tả cho chi tiết.
- [MDN: HTMLInputElement.setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): hợp đồng chuỗi thông báo và việc xóa lỗi tùy chỉnh.
- [MDN: HTMLInputElement.valueAsNumber](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/valueAsNumber): đọc số và xử lý giá trị không chuyển được thành số.
- [MDN: HTMLFormElement.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): kết quả trả về và bước báo vấn đề tương tác.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event), [change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event): chọn nguồn đồng bộ theo ý nghĩa sự kiện.
- [MDN: HTMLFormElement.reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset), [WHATWG: resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form): tách mặc định control khỏi trạng thái UI của ứng dụng.
- [W3C WAI: Validating Input](https://www.w3.org/WAI/tutorials/forms/validation/): ràng buộc và hướng dẫn nhập liệu có thể tiếp cận.
- [W3C WAI: User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/): phản hồi lỗi và phản hồi hoàn tất rõ cho người dùng.
