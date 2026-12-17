# Kiểm tra và hiển thị lỗi bằng checkValidity và reportValidity

> **Trọng tâm bài học:** Phân biệt kết quả Boolean, sự kiện `invalid` và đường báo lỗi của `checkValidity()` với `reportValidity()` trên đúng phạm vi control hoặc form. **Nguyên tắc cốt lõi:** Chọn phạm vi và thời điểm kiểm tra có chủ đích, giữ phản hồi khớp dữ kiện hiện tại, không xem kết quả native là bằng chứng đã lưu hay gửi thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt việc đọc `validity`/`willValidate` với lời gọi kiểm tra và lời gọi đề nghị báo lỗi native.
- Dự đoán Boolean và số lượt `invalid` trong các ca một field, toàn form và hai lần gọi liên tiếp với dữ kiện cố định.
- Chọn điểm đăng ký sự kiện đúng theo cây DOM và form owner, kể cả control đặt ngoài node form.
- Cài đặt phản hồi lỗi inline, tổng hợp lỗi và thông báo trạng thái mà không giành focus sau `reportValidity()`.
- Đồng bộ rồi xóa đúng custom message của quy tắc phụ thuộc, đồng thời vô hiệu hóa kết quả kiểm tra đã cũ khi dữ kiện đổi.
- Kiểm chứng riêng logic wrapper, trải nghiệm native và cleanup, nêu rõ điều mà mỗi loại bằng chứng chưa chứng minh được.

Một trang chọn kế hoạch học có thể cần ba thao tác khác nhau: đọc xem một trường đang sai ở đâu, kiểm tra cả form mà chưa chuyển tiêu điểm, hoặc yêu cầu trình duyệt đưa người học tới lỗi cần sửa. Nếu cả ba đều gọi `reportValidity()` sau mỗi lần nhập, giao diện sẽ liên tục chen vào việc gõ. Nếu chỉ đọc `validity.valid` rồi coi như đã thông báo xong, người dùng lại không biết cần sửa gì.

Bài này xây một phòng thử JavaScript trong trình duyệt để tách **kết quả kiểm tra**, **sự kiện invalid**, **phản hồi nhìn thấy được** và **quyết định nghiệp vụ**. Các giá trị đều là dữ kiện học tập giả. Ví dụ không gửi mạng, không lưu dữ liệu và không yêu cầu nhập thông tin cá nhân.

## 1. Chọn câu hỏi trước khi chọn phương thức

`checkValidity()` và `reportValidity()` đều trả về Boolean. Điểm khác biệt quan trọng không nằm ở kiểu trả về mà ở trách nhiệm báo lỗi.

| Nhu cầu | Công cụ phù hợp | Điều không nên suy ra |
| --- | --- | --- |
| Quan sát cờ ở thời điểm hiện tại | `control.validity` và `control.willValidate` | Đọc property không đồng nghĩa đã có một lượt kiểm tra hay đã hiển thị lỗi |
| Kiểm tra một control | `control.checkValidity()` | Kết quả của một trường không đại diện toàn form |
| Kiểm tra các control thuộc form | `form.checkValidity()` | Không có mặc định mở thông báo lỗi native cho phương thức này |
| Kiểm tra và đề nghị nền tảng báo lỗi | `control.reportValidity()` hoặc `form.reportValidity()` | Không có bảo đảm mọi lỗi đều được mở thành từng tooltip cùng lúc |
| Xác nhận một quy tắc ngoài HTML | Hàm kiểm tra model của ứng dụng | Hai phương thức trên không tự biết quy tắc chưa được khai báo |

Với một input đang là ứng viên kiểm tra và đang vi phạm ràng buộc, `checkValidity()` trả `false` và phát `invalid`. Khi không thuộc tập ứng viên, phương thức có thể trả `true` dù ứng dụng chưa có dữ liệu mình muốn. Vì vậy `true` phải được hiểu trong **phạm vi kiểm tra của nền tảng**, không phải một chứng nhận chung. [MDN: input.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity)

Với form, phạm vi là các control được gắn với form theo quan hệ chủ sở hữu. Đây không chỉ là phép duyệt mọi input con bằng selector. `form.checkValidity()` cũng không phải một lệnh gửi. [MDN: form.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity)

Trong bài, “kiểm tra không báo native” chỉ nói rằng phương thức không có mặc định mở UI báo lỗi. Nó **không** nói phương thức không có tác dụng phụ: listener `invalid` vẫn có thể chạy. Cũng không có lời hứa tuyệt đối về mọi hiệu ứng trình bày, vì CSS và mã ứng dụng có thể phản ứng với trạng thái đó.

### Một ví dụ đọc tối thiểu

```js
const field = document.querySelector("#lesson-code");

const before = {
  candidate: field.willValidate,
  valid: field.validity.valid,
  missing: field.validity.valueMissing
};

// Đây mới là lời gọi API kiểm tra một trường.
const acceptedByNativeCheck = field.checkValidity();

console.log(before, acceptedByNativeCheck);
```

Đặt tên `acceptedByNativeCheck` thay vì `saved` hoặc `sent`. Chưa có nơi nào trong đoạn này lưu hay gửi một kế hoạch học. Kết quả `true` cũng có thể trở nên cũ ngay sau khi người dùng sửa trường.

## 2. reportValidity bổ sung đường báo lỗi, không bổ sung một bộ quy tắc mới

`reportValidity()` thực hiện kiểm tra và cho trình duyệt cơ hội báo vấn đề chưa được ứng dụng nhận xử lý qua việc hủy `invalid`. Nền tảng có thể chuyển focus hoặc cuộn để thu hút chú ý tới control. Đối với form, không viết tiêu chí kiểm thử rằng cả ba trường lỗi phải đồng thời có ba bóng thông báo: cách trình bày và việc gộp lỗi phụ thuộc môi trường. [MDN: form.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity), [HTML Standard: Constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraint-validation)

Dùng phương thức một trường khi ý định thật sự là “xem lỗi của mã bài này”. Dùng phương thức form khi ý định là “kiểm tra cả kế hoạch”. Nếu tự gọi từng `field.reportValidity()` trong một vòng lặp, nhiều lần yêu cầu focus có thể tranh nhau trong cùng thao tác. Một lời gọi cấp form giúp giao phần báo native cho nền tảng thay vì tự dựng một cuộc chạy đua tooltip. [MDN: input.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity)

Hai mẫu nên phân biệt:

```js
// Một lượt có UI native nếu cần.
const ok = form.reportValidity();
if (ok) {
  showLocalMessage("Các ràng buộc HTML trong phạm vi hiện tại đã đạt.");
}
```

```js
// Hai lượt kiểm tra khi dữ liệu sai: một check rồi một report.
// Không cần cách này nếu mục đích ngay từ đầu là báo lỗi native.
const firstResult = form.checkValidity();
if (!firstResult) {
  form.reportValidity();
}
```

Mẫu thứ hai không phải lúc nào cũng sai. Một ứng dụng có thể cố ý làm hai lượt ở hai thời điểm khác nhau. Nhưng trong cùng một nút “Kiểm tra và báo lỗi”, nó thường phát `invalid` lặp mà không thêm thông tin. Nếu đang đếm sự kiện để chẩn đoán, hãy đếm **số lời gọi API**, không chỉ số lần người dùng bấm.

`reportValidity()` cũng không sửa chuỗi người dùng đang nhập, không tự chuẩn hóa model và không đợi một yêu cầu bất đồng bộ. Hãy gọi nó ở thời điểm hợp lý, chẳng hạn khi người dùng chủ động yêu cầu xem lỗi. Không dùng nó như một vòng thông báo lặp trong mỗi `input`.

## 3. invalid là sự kiện của control và phải được quan sát đúng phạm vi

Trong các lượt kiểm tra đang xét, `invalid` được phát tại control lỗi. Sự kiện không bubble. Một listener trên form có thể quan sát sự kiện của control con ở **capture**, nhưng không phải nhờ listener bubble mặc định. [MDN: invalid event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event)

```js
form.addEventListener("invalid", (event) => {
  const field = event.target;
  if (!(field instanceof HTMLInputElement)) return;
  if (field.form !== form) return;

  // Chỉ ghi nhãn kỹ thuật, không ghi giá trị người dùng.
  console.log("Control lỗi:", field.id);
}, { capture: true });
```

Không gọi `checkValidity()` hoặc `reportValidity()` ngay trong chính handler này. Một control còn lỗi sẽ lại phát `invalid`, khiến mã có thể tự đi vào chuỗi gọi lồng nhau. Handler nên thu dữ kiện hoặc đánh dấu công việc hiển thị; nơi bắt đầu lượt kiểm tra giữ quyền tổng hợp kết quả.

**Phạm vi sự kiện khác với phạm vi form owner.** Giả sử có một control ngoài cây con nhưng mang thuộc tính `form="study-plan"`. Nó có thể được tính trong kiểm tra của `study-plan`, trong khi đường sự kiện của nó không đi qua node form ấy. Listener capture trên form vì thế không tự nhận được `invalid` của control bên ngoài. Trong một màn hình có cấu trúc đó, đăng ký trực tiếp trên những control được giao, hoặc chọn một tổ tiên DOM chung với kiểm tra owner chặt chẽ. Ví dụ đầy đủ bên dưới cố ý đặt ba control trong cùng form để phạm vi dễ kiểm chứng.

Việc hủy `invalid` không biến dữ liệu sai thành đúng và không đổi `false` thành `true`. Với đường báo native, ứng dụng hủy sự kiện đang nhận trách nhiệm trình bày vấn đề. Bài mẫu không hủy `invalid`; nó giữ đường báo của trình duyệt và thêm văn bản bền vững bên cạnh. Chưa cần xây một hệ thống thông báo riêng thay toàn bộ nền tảng.

### Đọc trạng thái mà không kích hoạt một lượt mới

Hàm render nên dùng property thay vì kiểm tra lại:

```js
function inspectField(field) {
  const state = field.validity;
  return {
    id: field.id,
    candidate: field.willValidate,
    valid: state.valid,
    missing: state.valueMissing,
    pattern: state.patternMismatch,
    custom: state.customError
  };
}
```

Record này sao chép các Boolean cần dùng. Giữ object `ValidityState` rồi gọi nó là lịch sử sẽ gây nhầm vì trạng thái liên quan control tiếp tục thay đổi. Record cũng không có giá trị nhập; nhật ký kỹ thuật của bài không cần bản sao nội dung người dùng.

## 4. Phản hồi phải khớp dữ liệu hiện tại và quy tắc đang sở hữu

`willValidate` trả lời control có tham gia constraint validation hay không. Control bị disabled hoặc một số loại input không thuộc tập ứng viên. Không dùng việc không thấy tooltip làm bằng chứng rằng mọi quy tắc đã đạt. [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate)

`validationMessage` là chuỗi do nền tảng cung cấp cho trạng thái hiện tại; có thể rỗng khi control không cần báo vấn đề. Ngôn ngữ và cách diễn đạt của chuỗi native không phải dữ kiện cố định của bài kiểm thử. Không parse câu thông báo để phân loại lỗi, và không so nó với một chuỗi tiếng Anh cứng. [MDN: validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage)

Nếu ứng dụng dùng `setCustomValidity()`, nó phải cập nhật hoặc xóa thông báo mình sở hữu khi đầu vào liên quan thay đổi. Chuỗi khác rỗng tạo lỗi custom cho tới lúc được thay bằng chuỗi rỗng. Việc người dùng gõ một số mới không tự xóa quy tắc cũ của JavaScript. [MDN: setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)

Phòng thử dùng một quy tắc nhỏ: hình thức “Theo cặp” cần ít nhất hai buổi. Quy tắc chỉ thêm vào trường số buổi sau khi các ràng buộc cơ bản của chính trường đó đã đạt. Nếu số buổi đang rỗng, để `required` giải thích vấn đề trước; không thay nó bằng lời nhắc phụ thuộc vào một con số chưa tồn tại.

Phản hồi của ứng dụng có thể gồm ba lớp:

- Hướng dẫn luôn có trước khi nhập: mã nào được chấp nhận, miền số ra sao.
- Văn bản lỗi gắn với trường sau khi trường được yêu cầu kiểm tra.
- Thông báo kết quả của thao tác, không tự nhận là dữ liệu đã được lưu.

Đó là quyết định trải nghiệm của ví dụ, không phải tính năng tự động của `checkValidity()`. Màu đỏ đơn lẻ không đủ chỉ ra lỗi; người đọc cần tên trường và hướng sửa bằng chữ. Có thể gắn mô tả lỗi bằng `aria-describedby`, và đưa đường đi rõ từ bản tổng hợp tới trường tương ứng. [WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/), [W3C: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)

### Sơ đồ chọn một lượt kiểm tra chủ động

Sơ đồ mô tả wrapper của phòng thử ở mục 5, không phải thuật toán đầy đủ của trình duyệt. Nhánh dừng trước API không tạo ra một kết quả native mới; nhánh dữ kiện đổi không được công bố Boolean cũ như kết quả hiện tại.

```mermaid
flowchart TD
  start["Người dùng chọn lệnh kiểm tra"] --> guard{"Instance còn hoạt động, không IME, không có lượt đang chạy?"}
  guard -- "Không" --> stop["Dừng lệnh, không gọi API"]
  guard -- "Có" --> sync["Đồng bộ custom rule và ghi revision"]
  sync --> intent{"Phạm vi và ý định?"}
  intent -- "Cả form, chưa báo native" --> check["form.checkValidity()"]
  intent -- "Cả form, có báo native" --> report["form.reportValidity()"]
  intent -- "Chỉ mã bài, có báo native" --> field["code.reportValidity()"]
  check --> result["Nhận Boolean và ghi invalid thuộc lượt gọi"]
  report --> result
  field --> result
  result --> current{"Revision còn khớp và chưa gỡ view?"}
  current -- "Không" --> discard["Không giữ kết quả cũ làm kết quả hiện tại"]
  current -- "Có" --> review["Đánh dấu đúng phạm vi đã review"]
  review --> render["Đọc state để render, không kiểm tra lần nữa"]
  render --> local["Chỉ kết luận kiểm tra cục bộ, chưa lưu hoặc gửi"]
```

Ở các nhánh report, trình duyệt có thể báo lỗi trong lúc phương thức chạy; hộp “render” chỉ là phần phản hồi do ứng dụng sở hữu. Không thêm bước focus lại nút lệnh ở cuối luồng.

## 5. Ví dụ hoàn chỉnh: cùng dữ liệu, ba phạm vi kiểm tra có thể đối chiếu

### Mục đích và cách chạy

Tạo file `validity-methods-lab.html` bằng toàn bộ mã dưới đây và mở trong trình duyệt hiện đại. Mẫu không dùng thư viện hay tài nguyên ngoài. Chỉ nhập mã học tập `DOM`, `CSS`, `API` và số buổi giả; không nhập dữ liệu riêng tư.

Ba control ban đầu đều trống:

| Control | Ràng buộc của bài | Phản hồi mong muốn |
| --- | --- | --- |
| Mã bài | Bắt buộc, đúng một trong DOM/CSS/API | Mã khác hoặc rỗng là lỗi của mã bài |
| Số buổi | Bắt buộc, số nguyên 1–6 | Rỗng, vượt miền hoặc sai bước là lỗi số buổi |
| Hình thức | Bắt buộc chọn một mục | Placeholder chưa phải một lựa chọn |
| Quan hệ bổ sung | Theo cặp cần từ 2 buổi | Thông báo custom gắn với số buổi |

Ba nút chính gọi đúng **một** phương thức trong mỗi thao tác: check toàn form, report toàn form, report riêng mã bài. Hai nút nạp mẫu chỉ thay giá trị rồi cập nhật phần đọc; chúng không tự kiểm tra bằng hai phương thức đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử checkValidity và reportValidity</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 1.5rem auto;
      padding: 0 1rem; max-width: 58rem; color: #172334; }
    label, input, select { display: block; }
    input, select { font: inherit; padding: .4rem; max-width: 100%; }
    button { font: inherit; padding: .45rem .7rem; margin: .2rem; }
    .field { margin: 1rem 0; }
    .hint { margin: .25rem 0; }
    .error { color: #8c1a16; margin: .25rem 0; min-height: 1.5em; }
    [aria-invalid="true"] { outline: 2px solid #a2251f; outline-offset: 2px; }
    :focus-visible { outline: 3px solid #185ca8; outline-offset: 3px; }
    #summary { border: 2px solid #8c1a16; padding: .7rem 1rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #edf2f8; padding: .8rem; }
  </style>
</head>
<body>
  <main id="lab">
    <h1>Kiểm tra khác với yêu cầu báo lỗi</h1>
    <p>Chỉ dùng dữ kiện học tập giả. Không gửi mạng, không lưu bản nháp.</p>
    <section id="summary" hidden aria-labelledby="summary-title">
      <h2 id="summary-title">Trường đã kiểm tra cần sửa</h2>
      <ul id="error-list"></ul>
    </section>

    <form id="study-plan" method="dialog" aria-label="Kế hoạch học thử">
      <div class="field">
        <label for="lesson-code">Mã bài (bắt buộc)</label>
        <p id="code-hint" class="hint">Dùng đúng DOM, CSS hoặc API, viết hoa.</p>
        <input id="lesson-code" name="lessonCode" required pattern="DOM|CSS|API"
          autocomplete="off" spellcheck="false"
          aria-describedby="code-hint code-error">
        <p id="code-error" class="error"></p>
      </div>
      <div class="field">
        <label for="sessions">Số buổi (bắt buộc)</label>
        <p id="sessions-hint" class="hint">Số nguyên 1–6; theo cặp cần từ 2 buổi.</p>
        <input id="sessions" name="sessions" type="number" required
          min="1" max="6" step="1"
          aria-describedby="sessions-hint sessions-error">
        <p id="sessions-error" class="error"></p>
      </div>
      <div class="field">
        <label for="mode">Hình thức (bắt buộc)</label>
        <p id="mode-hint" class="hint">Chọn Tự học hoặc Theo cặp.</p>
        <select id="mode" name="mode" required
          aria-describedby="mode-hint mode-error">
          <option value="">Chưa chọn</option>
          <option value="solo">Tự học</option>
          <option value="pair">Theo cặp</option>
        </select>
        <p id="mode-error" class="error"></p>
      </div>
      <p id="composition-note">Không có phiên ghép văn bản đang biết.</p>
      <div aria-label="Lệnh kiểm tra">
        <button type="button" id="check-all">Check cả form, không báo native</button>
        <button type="button" id="report-all">Report cả form</button>
        <button type="button" id="report-code">Report riêng mã bài</button>
      </div>
      <div aria-label="Dữ kiện thử">
        <button type="button" id="fill">Nạp DOM, 2 buổi, theo cặp</button>
        <button type="button" id="clear">Đưa ba trường về trống</button>
      </div>
    </form>
    <p id="status" role="status" aria-atomic="true">Chưa gọi phương thức kiểm tra.</p>
    <h2>Dữ kiện kỹ thuật, không chứa giá trị nhập</h2>
    <pre id="diagnostics"></pre>
    <button type="button" id="dispose">Gỡ hành vi của phòng thử</button>
  </main>

  <script>
  (() => {
    "use strict";
    const lab = document.querySelector("#lab");
    const form = lab.querySelector("#study-plan");
    const code = lab.querySelector("#lesson-code");
    const sessions = lab.querySelector("#sessions");
    const mode = lab.querySelector("#mode");
    const controls = [code, sessions, mode];
    const allowed = new Set(controls);
    const byId = new Map(controls.map(field => [field.id, field]));
    const labels = new Map([
      [code, "Mã bài"], [sessions, "Số buổi"], [mode, "Hình thức"]
    ]);
    const errors = new Map([
      [code, lab.querySelector("#code-error")],
      [sessions, lab.querySelector("#sessions-error")],
      [mode, lab.querySelector("#mode-error")]
    ]);
    const checkAll = lab.querySelector("#check-all");
    const reportAll = lab.querySelector("#report-all");
    const reportCode = lab.querySelector("#report-code");
    const fill = lab.querySelector("#fill");
    const clear = lab.querySelector("#clear");
    const disposeButton = lab.querySelector("#dispose");
    const commands = [checkAll, reportAll, reportCode, fill, clear];
    const summary = lab.querySelector("#summary");
    const errorList = lab.querySelector("#error-list");
    const status = lab.querySelector("#status");
    const diagnostics = lab.querySelector("#diagnostics");
    const compositionNote = lab.querySelector("#composition-note");
    const host = new AbortController();
    const reviewed = new Set();
    const composing = new Set();
    let disposed = false;
    let revision = 0;
    let activeRun = null;
    let last = null;
    let outsideInvalid = 0;

    function listen(target, type, handler, options = {}) {
      target.addEventListener(type, handler, { ...options, signal: host.signal });
    }

    function owns(field) {
      return allowed.has(field) && field.form === form;
    }

    function syncCustomRule() {
      // Chỉ quy tắc của instance này sở hữu thông báo custom trên sessions.
      sessions.setCustomValidity("");
      if (sessions.validity.valid && mode.value === "pair"
          && sessions.valueAsNumber < 2) {
        sessions.setCustomValidity("Theo cặp cần ít nhất 2 buổi; chọn 2–6 hoặc Tự học.");
      }
    }

    function fieldMessage(field) {
      if (!field.willValidate || field.validity.valid) return "";
      const v = field.validity;
      if (v.valueMissing) return `${labels.get(field)}: cần cung cấp một giá trị.`;
      if (v.badInput) return "Số buổi: nhập một số nguyên từ 1 đến 6.";
      if (v.patternMismatch) return "Mã bài: dùng đúng DOM, CSS hoặc API.";
      if (v.rangeUnderflow || v.rangeOverflow) return "Số buổi: chọn trong khoảng 1–6.";
      if (v.stepMismatch) return "Số buổi: chọn một số nguyên, không dùng phần thập phân.";
      if (v.customError) return field.validationMessage;
      return field.validationMessage || `${labels.get(field)}: kiểm tra lại dữ kiện.`;
    }

    function fieldRecord(field) {
      const v = field.validity;
      return {
        id: field.id,
        candidate: field.willValidate,
        valid: v.valid,
        missing: v.valueMissing,
        pattern: v.patternMismatch,
        badInput: v.badInput,
        underflow: v.rangeUnderflow,
        overflow: v.rangeOverflow,
        step: v.stepMismatch,
        custom: v.customError
      };
    }

    function renderFeedback() {
      const fragment = document.createDocumentFragment();
      let errorCount = 0;
      for (const field of controls) {
        const show = reviewed.has(field) && !composing.has(field);
        const message = show ? fieldMessage(field) : "";
        errors.get(field).textContent = message;
        if (message) {
          field.setAttribute("aria-invalid", "true");
          const item = document.createElement("li");
          const link = document.createElement("a");
          link.href = `#${field.id}`;
          link.dataset.field = field.id;
          link.textContent = message;
          item.append(link);
          fragment.append(item);
          errorCount += 1;
        } else {
          field.removeAttribute("aria-invalid");
        }
      }
      errorList.replaceChildren(fragment);
      summary.hidden = errorCount === 0;
      const busy = composing.size > 0 || activeRun !== null;
      for (const button of commands) button.disabled = disposed || busy;
      compositionNote.textContent = composing.size > 0
        ? "Đang ghép văn bản: chưa nhận lệnh kiểm tra hoặc nạp giá trị."
        : "Không có phiên ghép văn bản đang biết.";
    }

    function renderDiagnostics() {
      diagnostics.textContent = JSON.stringify({
        revision,
        lastExplicitCall: last,
        invalidOutsideExplicitCall: outsideInvalid,
        controls: controls.map(fieldRecord)
      }, null, 2);
    }

    function render() {
      if (disposed) return;
      renderFeedback();
      renderDiagnostics();
    }

    function onInvalid(event) {
      if (disposed || !owns(event.target)) return;
      const run = activeRun;
      if (run && run.scope.has(event.target)) {
        run.invalidIds.push(event.target.id);
      } else {
        outsideInvalid += 1;
      }
      // Không gọi lại phương thức kiểm tra, không sửa control, không hủy event.
    }

    function runValidation(kind) {
      if (disposed || activeRun || composing.size > 0) return;
      syncCustomRule();
      const scope = kind === "report-code" ? [code] : controls;
      const run = { kind, revision, scope: new Set(scope), invalidIds: [] };
      activeRun = run;
      let result;
      let failure = false;
      try {
        if (kind === "check-all") result = form.checkValidity();
        else if (kind === "report-all") result = form.reportValidity();
        else result = code.reportValidity();
      } catch {
        failure = true;
      } finally {
        if (activeRun === run) activeRun = null;
      }
      if (disposed) return;
      if (failure) {
        last = null;
        status.textContent = "Không hoàn tất được lời gọi; chưa công bố kết quả mới.";
        render();
        return;
      }
      if (run.revision !== revision || composing.size > 0) {
        last = null;
        status.textContent = "Dữ kiện đã đổi trong lượt; yêu cầu kiểm tra lại.";
        render();
        return;
      }
      for (const field of scope) reviewed.add(field);
      last = {
        method: kind,
        revision,
        returned: result,
        invalidCount: run.invalidIds.length,
        invalidIds: run.invalidIds.slice()
      };
      const label = kind === "report-code" ? "Riêng mã bài" : "Cả form";
      status.textContent = result
        ? `${label}: đạt kiểm tra native của lượt này; chưa có thao tác lưu hoặc gửi.`
        : `${label}: còn lỗi. Xem hướng dẫn cạnh trường hoặc dùng các liên kết tổng hợp.`;
      render();
      // Với report, không giành focus lại từ control mà trình duyệt vừa chọn.
    }

    function invalidateLast() {
      revision += 1;
      if (last !== null) {
        last = null;
        status.textContent = "Dữ liệu đã thay đổi; kết quả lượt trước không còn áp dụng.";
      }
    }

    function onEdit(event) {
      if (disposed || !owns(event.target)) return;
      if (event.isComposing) composing.add(event.target);
      invalidateLast();
      syncCustomRule();
      render();
    }

    function onCompositionStart(event) {
      if (disposed || !owns(event.target)) return;
      composing.add(event.target);
      invalidateLast();
      render();
    }

    function onCompositionEnd(event) {
      if (disposed || !owns(event.target)) return;
      composing.delete(event.target);
      invalidateLast();
      syncCustomRule();
      render();
    }

    function loadSample(valid) {
      if (disposed || activeRun || composing.size > 0) return;
      code.value = valid ? "DOM" : "";
      sessions.value = valid ? "2" : "";
      mode.value = valid ? "pair" : "";
      revision += 1;
      last = null;
      reviewed.clear();
      syncCustomRule();
      status.textContent = "Đã thay dữ kiện mẫu; chưa gọi checkValidity hoặc reportValidity.";
      render();
    }

    function onSummaryClick(event) {
      if (disposed || !(event.target instanceof Element)) return;
      const link = event.target.closest("a[data-field]");
      if (!link || !errorList.contains(link)) return;
      const field = byId.get(link.dataset.field);
      if (!field || !owns(field)) return;
      event.preventDefault();
      field.focus();
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      revision += 1;
      activeRun = null;
      last = null;
      composing.clear();
      reviewed.clear();
      host.abort();
      sessions.setCustomValidity("");
      for (const field of controls) {
        field.removeAttribute("aria-invalid");
        errors.get(field).textContent = "";
      }
      errorList.replaceChildren();
      summary.hidden = true;
      for (const button of [...commands, disposeButton]) button.disabled = true;
      status.textContent = "Đã gỡ hành vi. Giữ giá trị và ràng buộc HTML; không còn quy tắc custom của demo.";
      compositionNote.textContent = "Phòng thử đã gỡ.";
      diagnostics.textContent = "Không nhận lượt kiểm tra mới từ instance đã gỡ.";
    }

    listen(form, "invalid", onInvalid, { capture: true });
    listen(form, "input", onEdit);
    listen(form, "change", onEdit);
    listen(form, "compositionstart", onCompositionStart);
    listen(form, "compositionend", onCompositionEnd);
    listen(form, "submit", event => event.preventDefault());
    listen(checkAll, "click", () => runValidation("check-all"));
    listen(reportAll, "click", () => runValidation("report-all"));
    listen(reportCode, "click", () => runValidation("report-code"));
    listen(fill, "click", () => loadSample(true));
    listen(clear, "click", () => loadSample(false));
    listen(errorList, "click", onSummaryClick);
    listen(disposeButton, "click", dispose);
    syncCustomRule();
    render();
  })();
  </script>
</body>
</html>
```

### Vì sao ví dụ tách các quyết định này?

**Ba nút, ba ý định rõ ràng.** `runValidation()` không kiểm tra trước rồi report lần nữa. Với form ba trường cùng đang rỗng, một check toàn form trong đúng bản mẫu tạo ba ID lỗi; report riêng mã bài chỉ tạo ID của mã bài. Phần nhật ký không đo số tooltip. Nó đo những sự kiện thuộc đúng lời gọi đang sở hữu `activeRun`.

**Một vùng phản hồi bền vững, nhưng không đánh lỗi mọi trường ngay khi tải.** `reviewed` giữ phạm vi từng được người dùng yêu cầu xem. Sau report riêng mã bài, lỗi số buổi và hình thức chưa được công bố như thể chúng cũng vừa qua một lượt form-wide. Khi đã review toàn form, sửa dữ kiện sẽ cập nhật thông báo cạnh trường từ property hiện tại, không phát thêm `invalid` bằng một phương thức kiểm tra nữa.

**Quy tắc phụ thuộc được đồng bộ trước khi kiểm tra.** Chọn `pair` với số buổi `1` tạo custom error; chuyển về `solo` phải xóa nó. Hàm đồng bộ không sửa `value`, không đổi mã đang gõ và không gọi phương thức kiểm tra. Chỉ thông báo custom trên `sessions` thuộc quyền của instance này; nếu tích hợp nhiều bộ quy tắc, cần một nơi phối hợp thay vì nhiều nơi ghi đè thông báo của nhau.

**Báo native không bị focus của logger che mất.** Sau `reportValidity()`, mã chỉ cập nhật văn bản. Không gọi `.focus()` trên status hay quay lại nút vừa bấm. Người dùng vẫn có thể chủ động chọn một liên kết lỗi để đi tới trường; đó là lệnh focus có nguồn rõ ràng, khác với logger tự chuyển focus trong mỗi lần render.

**Một kết quả gắn với một revision.** Đây không phải giao dịch khóa toàn trang. Nếu mã khác làm thay đổi đầu vào trong thời gian callback chạy, kết quả đã lấy không nên được kể như phán quyết cho dữ kiện mới. Các đường chỉnh sửa của mẫu tăng `revision`; trường hợp tích hợp thêm mã ghi property phải đi qua cùng hợp đồng cập nhật. Không có observer bí mật tự nhận biết mọi phép gán ngoài mẫu.

**Kết thúc gỡ cả quyền cập nhật lẫn thông báo mình đã đặt.** Gỡ demo không xóa file và không xóa dữ liệu đang thấy. Nó bỏ 13 listener do `host` sở hữu, xóa các dấu lỗi của chính mình, dừng lệnh mới và xóa custom message do mình tạo. Ràng buộc HTML vẫn thuộc markup; không mô tả cleanup thành việc làm mọi giá trị “hợp lệ”.

## 6. Các ca thử độc lập và giới hạn của bằng chứng

Mỗi hàng dùng một lần tải mới, trừ khi cột chuẩn bị nêu chuỗi thao tác trong cùng ca. Dùng nút nạp/trống theo hướng dẫn; không mang bộ đếm từ hàng trước sang hàng sau.

| Ca | Chuẩn bị và thao tác | Kết quả có thể kiểm chứng |
| --- | --- | --- |
| Check form rỗng | Tải mới; bấm Check cả form | Trả `false`; invalidIds gồm lesson-code, sessions, mode; văn bản cạnh ba trường xuất hiện; không yêu cầu bóng native qua phương thức check |
| Report form rỗng | Tải mới; bấm Report cả form | Trả `false`; cùng phạm vi lỗi; trình duyệt xử lý báo native với giao diện riêng, có thể đổi focus |
| Report một trường | Tải mới; bấm Report riêng mã bài | Trả `false`; chỉ lesson-code trong invalidIds; reviewed không tự mở lỗi hai trường còn lại |
| Đúng cả ba | Nạp DOM, 2, pair; bấm Check cả form | Trả `true`; invalidCount bằng 0; thông báo nói đạt native, không nói đã lưu |
| Quan hệ phụ thuộc | Nạp mẫu; sửa số buổi thành 1 rồi Check | Trả `false`; sessions có customError; đổi hình thức sang solo thì customError được xóa trước lượt sau |
| Sai mã | Nạp mẫu; thay DOM bằng BAD; Report riêng mã bài | Trả `false`; patternMismatch của mã bài; không dựa vào câu tooltip cố định |
| Kết quả cũ | Check một mẫu đúng rồi sửa số buổi | lastExplicitCall về null; cần lượt mới, dù các cờ hiện tại có thể vẫn valid |
| Nạp mẫu không gọi phương thức | Tải mới; bấm Nạp mẫu | lastExplicitCall vẫn null; không tự tạo lượt invalid; UI mới có dữ liệu chứ chưa có kết quả check |
| Gỡ | Tạo lỗi theo cặp rồi gỡ | Giá trị vẫn còn, custom message của demo được xóa; các nút lệnh bị khóa; không có callback mới của instance |

Các con số về `invalidIds` áp dụng cho đúng cấu trúc ba control này, không áp đặt cho một nhóm radio lớn hoặc form có control động. `invalid` có thể xuất hiện qua đường kiểm tra khác của nền tảng; mẫu tách chúng vào `invalidOutsideExplicitCall` thay vì gộp vào lượt đang đo. Khi thử, chỉ dùng nút được nêu; không thêm một chuỗi gửi ngầm bằng bàn phím rồi so bộ đếm như thể vẫn có một lời gọi duy nhất.

Kiểm tra bằng JavaScript mô phỏng có thể chứng minh rằng wrapper gọi một method, không gọi lại trong logger, giữ `reviewed`, đồng bộ custom rule và gỡ listener. Nó **không** chứng minh tooltip thật, thứ tự focus trên mọi engine, hành vi bàn phím của hệ điều hành hay cách trình đọc màn hình đọc thông báo. Các phần đó cần trình duyệt và công nghệ hỗ trợ thực tế; ghi rõ môi trường đã thử và điều quan sát được.

Không dựng sự kiện `invalid` tổng hợp để chứng minh một control thật đang sai. Phát một Event chỉ chạy listener phù hợp; nó không làm nền tảng thực hiện quy trình kiểm tra thay cho `checkValidity()`/`reportValidity()`.

## 7. Khi đưa vào luồng ứng dụng, giữ ranh giới native, model và bất đồng bộ

Phòng thử không có nút gửi. Trong ứng dụng có gửi form thật, đường kích hoạt native hoặc `requestSubmit()` có thể kiểm tra ràng buộc trước khi có `submit`. Vì vậy listener `submit` không phải nơi duy nhất có thể bắt đầu nhìn thấy lỗi. Đừng thêm `reportValidity()` vào mọi handler mà không vẽ lại đường gọi; người dùng có thể bị báo cùng vấn đề nhiều lần. [MDN: requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)

Sau khi native trả `true`, ứng dụng vẫn cần đọc model đúng schema. Ví dụ, native pattern cho phép ba mã trong bài nhưng một catalog vừa thay đổi có thể khiến một mã không còn được chọn trong nghiệp vụ. Hãy từ chối bằng phản hồi rõ ràng của chủ sở hữu model; không đổi định nghĩa của Boolean trả về thành “máy chủ đã chấp nhận”. Client validation hỗ trợ thao tác tại chỗ, không thay thế xác thực ở bên nhận. [MDN: Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation)

Nếu có kiểm tra bất đồng bộ, tách các thời điểm:

1. Đọc dữ kiện hiện tại thành snapshot tối thiểu sau khi phù hợp với bước đang làm.
2. Bắt đầu công việc thuộc một ticket hoặc revision.
3. Chỉ nhận kết quả nếu view còn sống và dữ kiện vẫn thuộc lượt ấy.
4. Cập nhật lỗi ứng dụng theo chính sách của field, rồi mới báo ở thời điểm không phá việc nhập.

Không cố làm `invalid` listener thành hàm `async` để phương thức native “chờ” máy chủ. Boolean của phương thức đã được trả đồng bộ. Một lời `await` trong callback không mở rộng hợp đồng đó.

Không giữ một chuỗi lỗi cũ trong control khi model liên quan đã thay đổi. Cũng không tự gọi `reportValidity()` ngay khi một phản hồi muộn trở về nếu người dùng đang gõ trường khác. Nhiều trường hợp nên cập nhật văn bản lỗi, thông báo trạng thái ngắn và chờ lần yêu cầu rõ ràng tiếp theo.

Thông báo trạng thái không cần giành focus chỉ để được phát hiện. Dùng một vùng phù hợp, câu chữ đúng kết quả và thử với công nghệ hỗ trợ; đừng biến toàn bộ bảng dữ kiện cập nhật liên tục thành live region. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

### Chú ý với phần biểu mẫu đang ẩn

Control không nhìn thấy bằng CSS không tự đồng nghĩa được loại khỏi constraint validation. Một form nhiều bước phải thiết kế rõ bước nào đang được xét và nơi đặt thông báo. Không gọi report toàn form khi còn một lỗi không thể tiếp cận rồi chữa bằng cách làm biến mất dấu hiệu lỗi. Chọn phạm vi thao tác phù hợp, đưa người dùng tới bước có trường lỗi nếu đó là chính sách sản phẩm, và giữ đường sửa có thể sử dụng.

Đối với bài này, cả ba control luôn ở cùng trang và có thể focus. Những khác biệt của `disabled`, `readonly`, loại control hay form-associated custom element là lý do cần đọc `willValidate` và hợp đồng thành phần, không phải lý do bỏ qua xác thực ở bên nhận.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo trách nhiệm bị nhầm: đếm lời gọi trước khi sửa sự kiện, kiểm tra owner trước khi suy từ vị trí hiển thị. Mỗi hàng dưới đây nêu biểu hiện, nguyên nhân hoặc hệ quả và một cách sửa có thể kiểm chứng.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Bấm một lần nhưng logger nhận `invalid` hai đợt | Cùng handler gọi check rồi report; render có thể gọi check thêm, hoặc vừa lặp field vừa check form | Với nút muốn báo native ngay, chỉ gọi `form.reportValidity()` một lần. Render chỉ đọc property; spy số lần method được gọi trước khi đổi listener. |
| Nút Check không mở bóng lỗi nên bị coi là hỏng | `checkValidity()` không có mặc định báo UI native như report; chỉ nhìn bóng làm bỏ qua Boolean và phản hồi ứng dụng | Kiểm tra `returned`, `invalidCount` và văn bản lỗi. Nếu yêu cầu thực sự là báo native, chọn report ngay ở điểm khởi động, không thêm report vào logger. |
| Report trả false nhưng không có ba tooltip nên suy hai field còn lại đã đạt | Số control lỗi không phải cam kết số bóng đồng thời; UI phụ thuộc nền tảng, khả năng hiển thị/focus và việc hủy `invalid` | Đối chiếu các ID lỗi, trạng thái từng field, khả năng hiển thị/focus và listener có nhận trách nhiệm báo lỗi không; thử native trên môi trường đích, không suy đạt từ việc thiếu tooltip. |
| Form có lỗi nhưng listener `invalid` trên form không chạy | Sự kiện không bubble; hoặc control có cùng owner nhưng nằm ngoài đường DOM của form; control con cũng có thể có owner khác | Dùng capture cho hậu duệ phù hợp, hoặc đăng ký trực tiếp trên tập control sở hữu. Lọc `field.form === form` và bỏ cách đăng ký cũ để tránh đếm đôi. |
| Sửa dữ kiện đúng mà `customError` vẫn true | Custom message không tự biến mất khi value đổi; chỉ xóa chữ ngoài DOM để lại trạng thái native cũ | Chủ sở hữu gọi `setCustomValidity("")`, rồi tính lại quy tắc phụ thuộc khi bất kỳ đầu vào liên quan đổi; chỉ đặt lỗi quan hệ sau khi ràng buộc nền đã đạt. |
| Thông báo kiểm tra đúng trước lúc gõ nhưng bị dùng lại sau khi sửa | Trộn lịch sử kiểm tra với trạng thái hiện tại, hoặc code khác ghi value mà không báo cho wrapper | Tăng revision và vô hiệu hóa `last` ở đường cập nhật được sở hữu. Sau ghi bằng script, gọi rõ luồng đồng bộ; render đọc state mới chứ không tái dùng Boolean cũ. |
| Focus vừa tới field lại nhảy về nút hoặc field của instance khác | Logger/render/cuối lệnh gọi focus thêm, hoặc liên kết lỗi không giới hạn owner | Không focus sau report. Chỉ focus khi người dùng chọn liên kết lỗi và ID thuộc instance hiện tại; không dùng selector toàn trang để chọn field đầu tiên bị lỗi. |
| Gõ bằng bộ gõ bị ngắt bởi báo lỗi native | Report liên tục ở `input` hoặc ghi lại value để “làm sạch” trong composition | Không report trong luồng gõ; giữ control native và value đang soạn. Trong mẫu, khóa lệnh chủ động khi composition diễn ra, mở lại sau `compositionend` rồi đồng bộ lỗi mà không tự báo native. |

## Bài thực hành

Các bài dùng các phiên phòng thử độc lập, chỉ với dữ kiện học tập giả ở máy hiện tại. Bắt đầu từ dự đoán event/Boolean, rồi xử lý lỗi phụ thuộc, thay đổi cấu trúc owner và nghiệm thu teardown; không gửi form tới dịch vụ thật.

### Bài 1. Một thao tác hay hai lượt kiểm tra?

Dùng một fixture có hai control ứng viên đang lỗi, mỗi control có một listener đếm `invalid`. So sánh hai phiên độc lập:

- Phiên A gọi `form.reportValidity()` đúng một lần.
- Phiên B gọi `form.checkValidity()`, thấy false rồi gọi `form.reportValidity()`.

Giả định handler không sửa ràng buộc, không hủy sự kiện và không gọi lại method. Ghi số lần invalid trên từng field trong mỗi phiên, kết quả Boolean và điều không thể kết luận về số tooltip. Sau đó sửa wrapper để nút muốn báo native chỉ làm một lượt.

### Bài 2. Phạm vi một trường không phải phạm vi cả kế hoạch

Dùng bản mới của HTML trong bài, giữ mã `DOM` nhưng để số buổi và hình thức rỗng. Bấm Report riêng mã bài, rồi đối chiếu `lastExplicitCall`. Dự đoán `returned`, `invalidCount` và nội dung nào chưa được review. Trong một bản khác cùng dữ kiện, bấm Check cả form. Giải thích vì sao hai kết quả khác nhau không mâu thuẫn.

### Bài 3. Giữ quyền sở hữu custom message

Dùng bản mới, nạp DOM/2/pair. Đổi số buổi thành 1 rồi Check cả form. Ghi field có customError và lời hướng sửa. Chuyển hình thức về solo, kiểm tra lại; tiếp đó chuyển pair và đưa số buổi về trống. Chứng minh thông báo quan hệ không che lỗi thiếu giá trị. Không sửa trực tiếp validity và không chỉ xóa đoạn chữ ngoài DOM.

### Bài 4. Control ngoài form trong cây nhưng có cùng owner

Trong một bản riêng, chuyển khối select hình thức ra ngoài `</form>` nhưng còn trong `main`, thêm `form="study-plan"` cho select. Cập nhật đúng phần đăng ký `input`, `change` và `invalid` để control đó vẫn được quản lý, không đăng ký trùng control bên trong. Với ba trường trống, chứng minh check form vẫn có phạm vi ba control, còn capture trên node form cũ không đủ quan sát invalid của select ngoài. Đầu ra cần là cùng ba ID theo chính sách đếm của wrapper sau khi sửa; giải thích riêng owner và đường DOM.

### Bài 5. Gỡ không để một quy tắc riêng sống sót

Dùng bản mới, tạo lỗi theo cặp ở số buổi 1. Gỡ phòng thử rồi kiểm tra bằng đọc property rằng giá trị vẫn là dữ kiện cuối, còn custom message do demo đặt đã được xóa. Dùng spy trong fixture để xác nhận mỗi đăng ký được gỡ theo signal; đừng chỉ nhìn nút bị disabled rồi kết luận không còn listener. Bổ sung một control thử độc lập bên ngoài instance và chứng minh cleanup không thay đổi nó. Nêu vì sao ràng buộc HTML còn trong markup không mâu thuẫn với việc gỡ hành vi JavaScript.

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

### Đáp án Bài 1

Phiên A: mỗi field nhận **1** `invalid`, tổng cộng **2** sự kiện; `reportValidity()` trả `false`. Phiên B: mỗi field nhận **2** sự kiện, tổng cộng **4**; cả check và report đều trả `false`. Đây là hai lượt gọi đồng bộ với ràng buộc và dữ kiện không đổi theo giả định, không phải một sự kiện tự bubble hai lần. Không thể suy có hai hoặc bốn tooltip đồng thời.

Wrapper của nút chỉ cần báo native có thể dùng đoạn sau, không gọi check trước và không kiểm tra lại trong handler `invalid`:

```js
function inspectAndReport(form) {
  const acceptedByNativeCheck = form.reportValidity();
  return acceptedByNativeCheck;
}
```

Giữ việc đồng bộ quy tắc phụ thuộc trước lời gọi này nếu wrapper đang sở hữu quy tắc đó. Boolean vẫn chỉ nói về phạm vi native, không phải thao tác lưu.

### Đáp án Bài 2

- **Report riêng mã bài:** `returned: true`, `invalidCount: 0`, `invalidIds: []`. Chỉ mã bài được thêm vào `reviewed`; số buổi và hình thức vẫn chưa review, nên không mở lỗi inline cho chúng trong phiên mới.
- **Check cả form ở phiên độc lập:** `returned: false`, `invalidCount: 2`; tập ID lỗi là `sessions` và `mode`. Cả ba control được review; mã hợp lệ không có lỗi inline, hai trường rỗng có lỗi thiếu giá trị.

Không có mâu thuẫn vì phương thức cấp input chỉ kiểm tra input đó, còn phương thức cấp form xét các ứng viên thuộc form owner. Không lấy thành công của mã bài để tuyên bố kế hoạch đã hoàn chỉnh.

### Đáp án Bài 3

Với `DOM/1/pair`, số 1 đạt `min/max/step` nhưng không đạt quy tắc học theo cặp, nên `sessions.validity.customError` là `true`; check trả `false` và hướng sửa là dùng **2–6 buổi** hoặc chọn học một mình. Khi đổi về `solo`, `syncCustomRule()` xóa thông báo mình sở hữu trước khi tính lại; customError thành `false` và check trả `true` nếu các dữ kiện khác vẫn như trên.

Khi chuyển lại `pair` rồi xóa số buổi, custom message cũ được xóa, `valueMissing: true` và `customError: false`. Do ràng buộc nền chưa đạt, hàm không gắn lỗi quan hệ vào giá trị rỗng. Check vẫn trả `false` nhưng lỗi đúng lúc này là thiếu số buổi. Cờ validity là read-only; sửa bằng API custom message và dữ kiện thực, không gán vào cờ hoặc chỉ thay chữ lỗi bên ngoài.

### Đáp án Bài 4

Giữ `id="mode"`, `required`, các option và `form="study-plan"` của select. Các tham chiếu lấy bằng `lab.querySelector` và danh sách `controls` trong mẫu vẫn dùng được vì select vẫn nằm trong `main#lab`, còn `mode.form === form` vẫn đúng. Thay **năm đăng ký** invalid/input/change/compositionstart/compositionend trên form bằng các đăng ký trực tiếp dưới đây, không giữ bản cũ song song:

```js
for (const field of controls) {
  listen(field, "invalid", onInvalid);
  listen(field, "input", onEdit);
  listen(field, "change", onEdit);
  listen(field, "compositionstart", onCompositionStart);
  listen(field, "compositionend", onCompositionEnd);
}
```

Giữ listener `submit` trên form, các listener nút, errorList và dispose như cũ. Dùng chung `listen` để tất cả đăng ký mới vẫn thuộc `host.signal`; guard `owns` tiếp tục giới hạn instance. Việc chuyển cả hai listener composition giúp chính sách đăng ký đồng nhất, dù select ở tình huống này không phải trường soạn văn bản.

Khi ba trường trống, form check vẫn trả `false` và wrapper ghi tập ID `lesson-code`, `sessions`, `mode`, mỗi ID một lần trong lượt gọi. Nếu chỉ giữ capture cũ trên node form thì chỉ thấy hai ID ở bên trong, vì đường DOM của select ngoài không đi qua form. **Quan hệ owner quyết định phạm vi kiểm tra; đường DOM quyết định listener nào quan sát sự kiện.** So sánh tập ID và số lần, không gắn tính đúng đắn với thứ tự tooltip.

### Đáp án Bài 5

Sau khi gỡ ở dữ kiện `DOM/1/pair`, ba value vẫn lần lượt là `DOM`, `1`, `pair`. `sessions.validity.customError` là `false`; do 1 còn đạt required/min/max/step, riêng các ràng buộc native đang cài trên số buổi không lỗi. Điều này **không** chứng minh quy tắc “pair cần ít nhất 2” đã đạt: quy tắc JavaScript đó đã được tháo khỏi demo.

Trong fixture của bản gốc, spy ghi đủ **13** lần đăng ký listener dùng cùng signal. Sau `host.abort()`, phát các sự kiện tương ứng không gọi callback cũ; chỉ nút disabled là bằng chứng chưa đủ. Gọi lại hàm dispose trong fixture không gây cập nhật thêm vì có guard `disposed`. Không thêm API công khai chỉ để thử trong bản dùng thật.

Control độc lập ngoài `controls` giữ nguyên value, custom message và listener riêng trước/sau cleanup. Các thuộc tính HTML như `required` vẫn còn trên form mẫu vì demo chỉ thu hồi listener, trạng thái hiển thị và custom message do nó sở hữu; nó không xóa dữ kiện hay ràng buộc do markup khai báo. Việc phát sự kiện trong fixture chỉ kiểm tra callback/cleanup, không chứng minh native UI đã chạy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một control không là ứng viên kiểm tra có thể trả `true` từ check, nhưng ứng dụng chưa thể kết luận dữ liệu đầy đủ?
2. Đọc `field.validity.valid` có phát `invalid` hoặc tự mở giao diện báo lỗi không? Khi nào nên dùng cách đọc này?
3. Nếu listener gọi `preventDefault()` trên `invalid`, ràng buộc có trở nên hợp lệ và report có trả `true` chỉ vì thế không?
4. Vì sao không dùng chuỗi `validationMessage` làm mã lỗi hoặc lưu thẳng đối tượng `ValidityState` làm ảnh chụp lịch sử?
5. Có thể `await form.reportValidity()` để chờ một quy tắc bất đồng bộ trong handler `invalid` không? Cần ranh giới nào thay thế?
6. Một spy chứng minh wrapper gọi report đúng một lần đã đủ xác nhận trải nghiệm bàn phím và trình đọc màn hình chưa? Cần thêm bằng chứng gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Chưa đủ.** Boolean phản ánh kiểm tra trong phạm vi nền tảng; một control bị loại khỏi constraint validation không được chứng nhận đã có dữ kiện nghiệp vụ. Đọc `willValidate` để hiểu phạm vi rồi kiểm tra model riêng theo yêu cầu ứng dụng.
2. **Không.** Đó là đọc state hiện tại, phù hợp khi render feedback hay chụp các cờ sau một đường cập nhật đã đồng bộ. Nó không tạo một lượt kiểm tra API, không thay thế hành động báo lỗi và không làm quy tắc custom tự tính lại.
3. **Không.** Hủy sự kiện có thể nhận trách nhiệm trình bày thay native, không sửa value hay ràng buộc. Nếu control còn sai thì Boolean vẫn false; ứng dụng phải cung cấp phản hồi có thể nhận biết khi chủ động hủy đường báo lỗi.
4. Chuỗi thông báo phụ thuộc ngôn ngữ và trình duyệt, không phải mã máy ổn định. `ValidityState` là đối tượng live nên tham chiếu giữ lại có thể phản ánh lần sửa sau; hãy chụp các cờ primitive cần thiết cùng ID/revision, không ghi giá trị cá nhân vào log.
5. **Không.** Report trả Boolean đồng bộ; `await` lên Boolean không khiến nó chờ công việc của listener async. Luồng ứng dụng phải quản lý tác vụ riêng bằng snapshot/revision hoặc ticket và quyền sở hữu; chỉ áp dụng kết quả còn đúng dữ kiện và thông báo ở thời điểm thích hợp, không report muộn để giật focus.
6. **Chưa đủ.** Spy chỉ xác nhận đường gọi và đối số của wrapper. Phải thử native trong trình duyệt đích với bàn phím, khả năng đi từ tổng hợp lỗi tới field, nội dung lỗi được liên kết và cách công cụ hỗ trợ đọc thông báo; ghi rõ môi trường, không suy số tooltip hoặc trải nghiệm hỗ trợ từ mock.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ lệnh nào kiểm tra một control, lệnh nào kiểm tra các ứng viên thuộc form owner; không suy phạm vi từ selector hậu duệ.
- [ ] Xác nhận một nút cần báo native chỉ gọi report một lần; logger, render và handler invalid không gọi check/report lồng nhau.
- [ ] Chạy ca trống, ca một field hợp lệ và ca toàn form hợp lệ với đầu vào cố định; đối chiếu Boolean, tập ID invalid và phạm vi reviewed.
- [ ] Kiểm tra listener invalid đúng capture/đăng ký trực tiếp và đúng owner, kể cả biến thể control đặt ngoài form; không đếm trùng.
- [ ] Kiểm tra cả hai chiều đổi pair/solo và ca số buổi rỗng: xóa custom message cũ rồi mới xét lỗi quan hệ trên ràng buộc nền hợp lệ.
- [ ] Sau mỗi đường cập nhật được sở hữu, vô hiệu hóa kết quả lịch sử; nếu code ghi value trực tiếp, có bước đồng bộ rõ ràng trước khi công bố kết quả mới.
- [ ] Thử composition với bộ gõ: không ghi lại value hoặc report trong lúc soạn; lệnh chủ động được mở lại sau compositionend.
- [ ] Thử lỗi bằng bàn phím trên trình duyệt đích; không giành focus sau report, các liên kết lỗi chỉ tới field của instance hiện tại.
- [ ] Xác nhận lỗi có văn bản, liên kết aria-describedby và aria-invalid phù hợp; thông báo trạng thái không chỉ dùng màu sắc hoặc chuyển focus.
- [ ] Tách kiểm thử wrapper bằng mock khỏi quan sát native/assistive technology; báo rõ phạm vi bằng chứng, không cam kết số tooltip đồng thời.
- [ ] Thử dispose lặp và cleanup signal: hết callback cũ, xóa custom message được sở hữu, không đổi value hay control độc lập.
- [ ] Xác nhận phòng thử vẫn chỉ dùng dữ kiện giả offline, không gửi/lưu dữ liệu và không diễn giải native true thành thành công nghiệp vụ.

## Kết luận

Chọn phạm vi kiểm tra trước, rồi mới chọn có báo native hay không. `checkValidity()` cho kết quả nhưng vẫn có sự kiện; `reportValidity()` thêm đường báo lỗi của nền tảng, không thêm một bảo đảm lưu/gửi. Người viết ứng dụng phải giữ thông báo gắn với dữ kiện hiện tại, tránh kiểm tra lặp trong logger, và thu hồi đúng công việc mình sở hữu khi view kết thúc.

Một bài thử có giá trị không phải vì có nhiều tooltip. Nó có đầu vào rõ, chỉ ra phương thức được gọi mấy lần, phân biệt event với state và cho người dùng một đường sửa lỗi sử dụng được.

## Tài liệu tham khảo

- [HTML Standard: Constraint validation và API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraint-validation): thuật toán nền tảng cho phạm vi form, invalid, static/interactive validation và giới hạn báo lỗi.
- [MDN: HTMLFormElement.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity): Boolean và việc phát sự kiện trên control của form.
- [MDN: HTMLFormElement.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): trách nhiệm báo native của phương thức cấp form.
- [MDN: HTMLInputElement.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity) và [reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity): đối chiếu phương thức cho một input với phạm vi toàn form.
- [MDN: invalid event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event): đích sự kiện và cách quan sát không dựa vào bubbling.
- [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate) và [validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage): phân biệt tư cách ứng viên, trạng thái và chuỗi thông báo hiện tại.
- [MDN: setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): vòng đời thông báo custom, đặc biệt việc xóa bằng chuỗi rỗng.
- [MDN: Constraint validation guide](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation) và [requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): đặt kiểm tra vào đường form và phân biệt với kết quả nghiệp vụ.
- [WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/): văn bản cạnh field, tổng hợp lỗi và liên kết tới trường cần sửa.
- [W3C: Understanding Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) và [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): mục đích phản hồi có thể nhận biết, không chỉ màu sắc hoặc chuyển focus.
