# Xử lý invalid event và thời điểm xác thực

> **Trọng tâm bài học:** Phân biệt trạng thái không hợp lệ, sự kiện `invalid` của một lượt kiểm tra và thời điểm ứng dụng cho hiện thông báo. **Nguyên tắc cốt lõi:** Chỉ khởi động validation từ một điểm rõ ràng; handler nhận thông báo không tự kiểm tra lại, không sửa dữ liệu và không giành focus của người đang nhập.

## Mục tiêu học tập

- Phân biệt việc đọc `validity` với thao tác kiểm tra có thể phát `invalid`, bằng số event của một ca cụ thể.
- Xác định đúng target, currentTarget và đường capture của control bên trong hoặc bên ngoài cây form.
- Giải thích tác dụng và giới hạn của `preventDefault()` đối với Boolean và phần báo lỗi tương tác.
- Thiết kế chính sách `visited`/`attempted` để cập nhật lỗi mà không kiểm tra lại trên từng phím.
- Kiểm chứng phòng thử với đầu vào rỗng, dữ liệu đạt và các lỗi khoảng/bước số; không cộng nhầm ca độc lập.
- Dọn listener và chặn callback đến muộn, đồng thời giữ ổn định dữ liệu, focus và phiên composition.

## 1. Một ô đang sai chưa có nghĩa một sự kiện vừa được phát

Một biểu mẫu có thể chứa trường bắt buộc đang trống ngay từ lúc trang được mở. Điều đó không có nghĩa trình duyệt vừa phát một lượt `invalid`. Cần tách ba lớp:

- **Trạng thái ràng buộc:** dữ kiện hiện tại của control có thỏa các điều kiện áp dụng không?
- **Thao tác kiểm tra:** ai vừa yêu cầu nền tảng kiểm tra một control hoặc toàn form?
- **Chính sách phản hồi:** lúc nào ứng dụng cho hiện lỗi, hiện ở đâu và ai điều hướng focus?

Nếu gộp ba lớp vào một handler, các lỗi quen thuộc xuất hiện: trang vừa mở đã đỏ toàn bộ, rời ô không cập nhật gì, một lần bấm cho ra hai đợt thông báo, hoặc handler tự gọi lại chính quá trình đã kích hoạt nó.

Trong mô hình của HTML, `invalid` là thông báo từ một lần kiểm tra ràng buộc thất bại trên control tham gia kiểm tra. Đọc `validity.valid` để quan sát khác với gọi `checkValidity()` để khởi động một thao tác có thể phát sự kiện. Đây là điểm xuất phát để thiết kế thời điểm xác thực. [HTML Standard: Constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraint-validation)

Bài này dùng một phòng thử cục bộ cho kế hoạch đọc bài. Không tạo tài khoản, không gửi dữ liệu, không lưu bản nháp và không đọc nội dung của các vùng ngoài phòng thử. Các mã bài và con số đều là dữ kiện học tập giả.

## 2. Hợp đồng của invalid: đích, đường truyền và khả năng hủy

### Đích là control bị kiểm tra, không phải form

Khi form có ba control không đạt điều kiện, một lần kiểm tra toàn form có thể phát ba sự kiện riêng. Mỗi sự kiện có đích là một control. Không có thêm một `invalid` tổng hợp ở chính form để đại diện kết quả chung.

`event.target` cho biết control của lượt đang quan sát. `event.currentTarget` là nơi handler được đăng ký. Vì vậy handler đặt ở form vẫn có thể thấy target là input.

### Không bubble không có nghĩa tổ tiên không thể quan sát

`invalid` không nổi bọt. Với control nằm trong cây con của form, listener ở form cần lựa chọn capture:

```js
function onInvalid(event) {
  const field = event.target;
  if (!(field instanceof HTMLInputElement)) return;
  if (field.form !== form) return;

  // Chỉ quan sát control thuộc hợp đồng của thành phần này.
}

form.addEventListener("invalid", onInvalid, { capture: true });

// Khi kết thúc thành phần:
form.removeEventListener("invalid", onInvalid, { capture: true });
```

Capture ở đây chỉ chọn lượt tham gia đường sự kiện. Nó không thay đổi tính hợp lệ, không biến form thành target và không làm sự kiện bắt đầu bubble.

Có một ranh giới quan trọng: control có thể thuộc form qua thuộc tính `form` nhưng nằm ngoài cây con DOM của form. Quan hệ chủ sở hữu dùng cho thu dữ liệu và xác thực không tự đưa form vào đường truyền DOM của control bên ngoài. Phòng thử dưới đây cố ý đặt cả ba control trong form; khi tích hợp control ngoài cây, đăng ký trực tiếp hoặc đặt listener capture ở tổ tiên DOM thật được phép quản lý, kèm bộ lọc owner và danh tính control. Không suy rằng chỉ cần listener trên form là đã bao phủ mọi control có cùng owner. [MDN: invalid event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event), [HTML Standard: Form ownership](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#association-of-controls-and-forms)

### Hủy phản hồi không sửa dữ kiện

`invalid` là sự kiện có thể hủy. Khi ứng dụng gọi `preventDefault()` trong lượt này, ứng dụng có thể nhận trách nhiệm về phần báo lỗi tương tác thay cho trình duyệt. Tuy nhiên:

- Giá trị không tự đổi.
- Các điều kiện HTML không tự biến mất.
- `validity.valid` không trở thành true chỉ vì sự kiện đã bị hủy.
- `checkValidity()` hoặc `reportValidity()` vẫn trả false cho lần kiểm tra thất bại.

Riêng `checkValidity()` không có bước trình duyệt hiện giao diện báo lỗi tương tác để việc hủy làm biến mất. Cùng một lời gọi `preventDefault()` vì vậy không đồng nghĩa cùng một hiệu ứng giao diện trên mọi đường kiểm tra. [MDN: checkValidity trên input](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity), [MDN: reportValidity trên input](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity)

Đừng dùng việc hủy làm cách “cho form qua”. Nếu tự quản lý phản hồi, bạn cần thật sự cung cấp thông báo có ích, đường tới trường lỗi và thời điểm cập nhật phù hợp.

## 3. Ai khởi động lượt kiểm tra, và ai không?

| Đường đi | Có thể phát invalid? | Kết quả cần hiểu đúng |
| --- | --- | --- |
| Đọc `field.validity.valid` | Không khởi động sự kiện này | Quan sát trạng thái tại lúc đọc |
| Đọc `field.willValidate` | Không | Control có là ứng viên cho constraint validation không |
| Gọi `field.checkValidity()` | Có, trên control không đạt và là ứng viên | Boolean của một control; không phải kết quả công việc nghiệp vụ |
| Gọi `form.checkValidity()` | Có, trên từng control không đạt của lượt | Boolean tổng hợp; bản thân form không nhận một invalid riêng |
| Gọi `reportValidity()` | Có khi kiểm tra thất bại | Thêm đường báo lỗi tương tác nếu chưa bị ứng dụng nhận trách nhiệm |
| Quy trình gửi native có áp dụng validation | Có trước submit khi không đạt | Không thể chờ handler submit để biết mọi lần người dùng thử gửi |
| Chỉ gõ hoặc rời ô | Không nên coi là yêu cầu tự động phát invalid | Ứng dụng tự chọn cách phản hồi theo input/change/focusout |

Các API trên form xem các control được form sở hữu và tham gia kiểm tra; không phải mọi node có tên input trên trang. `willValidate` và `validity.valid` trả lời hai câu khác nhau, nhất là khi một control không thuộc tập ứng viên. [MDN: form.checkValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity), [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate)

Đối với quy trình gửi, kiểm tra tương tác diễn ra trước sự kiện submit. Nếu kiểm tra đó không đạt, handler submit không phải điểm tổng kết chắc chắn cho lần thử ấy. Một form thực tế có thể cần listener invalid capture để ghi nhận việc người dùng đã thử, đồng thời chỉ nhận ý định thành công ở submit. Phải phân biệt thất bại ràng buộc với thất bại gọi dịch vụ sau đó. [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event)

Phòng thử không dựa vào submit để chạy. Mọi nút kiểm tra là type button và form dùng method dialog như hàng rào không gửi mạng bổ sung; handler submit vẫn hủy mặc định nếu một đường kích hoạt hợp lệ dẫn tới đó. Không có action dịch vụ, fetch hoặc cơ chế gửi ngầm.

## 4. Chọn thời điểm: chính sách giao diện không phải thuộc tính của invalid

Một chiến lược dễ giải thích cho form nhập liệu thông thường là:

1. **Lúc mở:** có nhãn và hướng dẫn, chưa rải lỗi bắt buộc lên tất cả các ô.
2. **Sau khi rời một ô:** ô đó được coi là đã ghé qua; cho hiện lỗi có thể sửa tại chỗ.
3. **Sau khi sửa ô đã hiện lỗi:** đọc trạng thái mới và gỡ thông báo cũ khi phù hợp, không mở tooltip trên từng phím.
4. **Sau một yêu cầu kiểm tra rõ ràng:** cho hiện đủ các lỗi của phạm vi được kiểm tra.
5. **Khi đang composition:** không thay value, không áp quy tắc “mỗi phím là một ký tự”, không cố kéo focus khỏi ô.
6. **Khi gỡ thành phần:** mọi callback đã xếp mất quyền cập nhật.

Đó là lựa chọn của ứng dụng mẫu, không phải một quy định rằng mọi form phải có cùng UX. Trường mật khẩu, mã định dạng dài, chọn ngày hay bài tập tương tác có thể cần điểm phản hồi khác. Điều cần giữ là người dùng hiểu thông báo thuộc dữ kiện nào và có cách sửa nó.

WAI phân biệt phản hồi cạnh control với thông báo tổng hợp. Một dòng lỗi nên nêu việc cần làm, liên hệ tới control và không chỉ thay màu viền. Không cần làm mọi dòng trên trang thành live region. Một thông báo ngắn sau hành động rõ ràng thường ít gây nhiễu hơn đọc lại cả danh sách trên từng lần input. [WAI: User notifications](https://www.w3.org/WAI/tutorials/forms/notifications/)

Trong mẫu, `visited` và `attempted` là trạng thái trình bày do thành phần sở hữu. Chúng không được dùng làm nguồn chân lý thay cho ràng buộc HTML. Lỗi biến mất vì dữ kiện hiện tại hợp lệ hoặc không còn được phép trình bày ở thời điểm đó, không phải vì mảng lỗi lịch sử đã bị xóa.

### Sơ đồ: tách đường đọc giao diện khỏi đường khởi động kiểm tra

```mermaid
flowchart TD
  A["input, change hoặc focusout trong phạm vi"] --> B["focusout đánh dấu visited; thao tác sửa chỉ yêu cầu đọc"]
  B --> C["Đọc flags của dữ kiện hiện tại"]
  C --> D["Áp dụng attempted, visited và composition"]
  D --> E["Cập nhật inline errors và summary nếu còn sống"]
  F["Bấm một nút kiểm tra"] --> G{"Instance còn sống và không composition?"}
  G -->|Không| H["Dừng lượt; nếu đang nhập thì hướng dẫn hoàn tất"]
  G -->|Có| I["Đặt attempted và gọi đúng một API"]
  I --> J{"Có control ứng viên không đạt?"}
  J -->|Có| K["Phát invalid riêng trên mỗi control sai"]
  K --> L["Capture nhận đúng danh tính và ghi metadata"]
  L --> M["Tự quản lý thì preventDefault; không đổi ràng buộc"]
  M --> N["API trả false"]
  J -->|Không| O["API trả true"]
  N --> C
  O --> C
  L --> P["Gộp một microtask cập nhật có chốt vòng đời"]
  P --> C
```

Sơ đồ mô tả bộ điều khiển của phòng thử, không gán thêm hành vi mặc định cho `blur`. Với `reportValidity()`, phần báo lỗi tương tác của trình duyệt còn phụ thuộc những `invalid` chưa bị hủy; `checkValidity()` không có bước báo tương tác đó. Mũi tên từ microtask là cập nhật UI, không phải một lần kiểm tra thứ hai.

## 5. Ví dụ hoàn chỉnh: phòng thử invalid có phạm vi và thời điểm rõ ràng

### Đầu vào và giới hạn của bài mẫu

Tạo file `invalid-timing.html` với toàn bộ mã sau, mở trong trình duyệt hiện đại có hỗ trợ các API biểu mẫu thông dụng.

Ba control của kế hoạch:

- Mã bài: bắt buộc, chỉ nhận DOM, FORMS hoặc EVENTS viết hoa.
- Số phiên: số nguyên từ 1 đến 4, bắt buộc.
- Xác nhận đây là dữ liệu mẫu: checkbox bắt buộc được chọn.

Nút “Chỉ kiểm tra” gọi checkValidity; nút “Kiểm tra và báo” gọi reportValidity. Nút “Nạp mẫu đạt” gán giá trị bằng mã rồi tự đồng bộ giao diện, không phát input giả. Nút “Về trạng thái đầu” là lệnh của ứng dụng, không phải một bài trình diễn reset native.

Checkbox chính sách “Tự quản lý báo lỗi” mặc định tắt. Khi bật, handler invalid nhận trách nhiệm báo lỗi tương tác; inline errors và danh sách nút đến lỗi vẫn phải hoạt động. Không có đường nào trong mẫu tạo yêu cầu mạng.

### Sản phẩm cần nghiệm thu và nhánh biên

Sản phẩm là một trang HTML tự chạy cục bộ: ba đầu vào giả, hai lệnh kiểm tra, lỗi cạnh ô, danh sách điều hướng và trace có giới hạn. Đầu ra quan sát được gồm Boolean của lượt, số `invalid` của lượt/tích lũy và các chỉ dẫn hiện tại; không có kết quả gửi hay dữ liệu dịch vụ.

- **Đang dùng bộ gõ:** nếu còn composition, lệnh kiểm tra và lệnh nạp mẫu dừng với hướng dẫn hoàn tất nhập. Sau `compositionend`, đọc lại dữ kiện thật; không biến chuỗi ngoài ba mã cho phép thành hợp lệ.
- **Đã gỡ bộ điều khiển:** callback cũ không được khôi phục lỗi hoặc trace. `dispose()` gỡ đăng ký và làm mất hiệu lực microtask đã xếp; trang còn nhãn và hướng dẫn HTML, không còn là instance có thể chạy tiếp.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thời điểm invalid trong một phòng thử local</title>
  <style>
    body {
      font: 1rem/1.55 system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #182331;
      background: #fff;
    }
    fieldset { padding: 1rem; border: 1px solid #748399; }
    .field { margin-block: 1rem; }
    label { display: block; font-weight: 600; }
    .check-label { display: flex; gap: .5rem; align-items: start; }
    input:not([type="checkbox"]) {
      display: block;
      font: inherit;
      padding: .4rem;
      max-width: 100%;
      box-sizing: border-box;
    }
    input[aria-invalid="true"] { outline: 2px solid #9b2020; }
    input:focus-visible, button:focus-visible { outline: 3px solid #1d5da8; }
    .help { margin: .2rem 0; color: #3d4f65; }
    .error { min-height: 1.5em; margin: .2rem 0; color: #8c1616; }
    .actions { display: flex; flex-wrap: wrap; gap: .5rem; margin-block: 1rem; }
    button { font: inherit; padding: .4rem .65rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eff3f7; padding: 1rem; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <main id="lab">
    <h1>Phòng thử invalid</h1>
    <p>Chỉ nhập mã bài giả. Không có gửi mạng, lưu trữ hoặc thu dữ liệu ngoài phòng thử.</p>

    <label class="check-label">
      <input id="custom-ui" type="checkbox">
      <span>Tự quản lý báo lỗi thay cho giao diện báo lỗi của trình duyệt</span>
    </label>

    <form id="plan" method="dialog">
      <fieldset>
        <legend>Kế hoạch đọc thử</legend>
        <div class="field">
          <label for="lesson-code">Mã bài, bắt buộc</label>
          <p id="code-help" class="help">DOM, FORMS hoặc EVENTS, viết hoa.</p>
          <input id="lesson-code" name="lessonCode" type="text"
            required pattern="DOM|FORMS|EVENTS"
            aria-describedby="code-help code-error" autocomplete="off">
          <p id="code-error" class="error"></p>
        </div>
        <div class="field">
          <label for="sessions">Số phiên, bắt buộc</label>
          <p id="sessions-help" class="help">Một số nguyên từ 1 đến 4.</p>
          <input id="sessions" name="sessions" type="number"
            required min="1" max="4" step="1"
            aria-describedby="sessions-help sessions-error">
          <p id="sessions-error" class="error"></p>
        </div>
        <div class="field">
          <label class="check-label">
            <input id="sample-only" name="sampleOnly" type="checkbox" required
              aria-describedby="sample-error">
            <span>Tôi đang thử dữ liệu mẫu, bắt buộc</span>
          </label>
          <p id="sample-error" class="error"></p>
        </div>
      </fieldset>

      <div class="actions">
        <button id="check" type="button">Chỉ kiểm tra</button>
        <button id="report" type="button">Kiểm tra và báo</button>
        <button id="fill" type="button">Nạp mẫu đạt</button>
        <button id="clear" type="button">Về trạng thái đầu</button>
      </div>
    </form>

    <section id="summary" aria-labelledby="summary-title" hidden>
      <h2 id="summary-title">Các mục cần sửa</h2>
      <p>Mỗi nút dưới đây đưa focus tới đúng control, không tự thay dữ liệu.</p>
      <ul id="error-list"></ul>
    </section>

    <p id="status" role="status">Chưa yêu cầu kiểm tra.</p>
    <p id="counters"></p>
    <h2>Trace gần nhất, chỉ có metadata</h2>
    <pre id="trace">Chưa có invalid.</pre>
    <p><button id="dispose" type="button">Gỡ bộ điều khiển</button></p>
  </main>

  <script>
  (() => {
    "use strict";

    const root = document.getElementById("lab");
    const form = document.getElementById("plan");
    const customUi = document.getElementById("custom-ui");
    const code = document.getElementById("lesson-code");
    const sessions = document.getElementById("sessions");
    const sampleOnly = document.getElementById("sample-only");
    const checkButton = document.getElementById("check");
    const reportButton = document.getElementById("report");
    const fillButton = document.getElementById("fill");
    const clearButton = document.getElementById("clear");
    const disposeButton = document.getElementById("dispose");
    const summary = document.getElementById("summary");
    const errorList = document.getElementById("error-list");
    const status = document.getElementById("status");
    const counters = document.getElementById("counters");
    const trace = document.getElementById("trace");

    const fields = [
      { element: code, label: "Mã bài", error: document.getElementById("code-error") },
      { element: sessions, label: "Số phiên", error: document.getElementById("sessions-error") },
      { element: sampleOnly, label: "Xác nhận dữ liệu mẫu", error: document.getElementById("sample-error") }
    ];
    const byElement = new Map(fields.map(field => [field.element, field]));
    const byId = new Map(fields.map(field => [field.element.id, field]));
    const visited = new Set();
    const composing = new Set();
    const removers = [];
    const history = [];

    let disposed = false;
    let attempted = false;
    let runNumber = 0;
    let invalidCount = 0;
    let submitCount = 0;
    let activeRun = null;
    let refreshPending = false;
    let refreshGeneration = 0;
    let summaryKey = "";

    function listen(target, type, handler, options = false) {
      target.addEventListener(type, handler, options);
      const capture = typeof options === "boolean" ? options : Boolean(options.capture);
      removers.push(() => target.removeEventListener(type, handler, capture));
    }

    function ownedField(target) {
      const field = byElement.get(target);
      return field && field.element.form === form && form.contains(field.element)
        ? field
        : null;
    }

    function read(field) {
      const element = field.element;
      const validity = element.validity;
      return {
        id: element.id,
        label: field.label,
        candidate: element.willValidate,
        valid: validity.valid,
        valueMissing: validity.valueMissing,
        patternMismatch: validity.patternMismatch,
        badInput: validity.badInput,
        rangeUnderflow: validity.rangeUnderflow,
        rangeOverflow: validity.rangeOverflow,
        stepMismatch: validity.stepMismatch
      };
    }

    function messageFor(state) {
      if (!state.candidate || state.valid) return "";
      if (state.badInput) return "Hãy nhập một số mà trình duyệt đọc được.";
      if (state.valueMissing) {
        return state.id === "sample-only"
          ? "Hãy chọn ô xác nhận dữ liệu mẫu."
          : "Hãy điền mục bắt buộc này.";
      }
      if (state.patternMismatch) return "Dùng đúng DOM, FORMS hoặc EVENTS viết hoa.";
      if (state.rangeUnderflow || state.rangeOverflow) return "Chọn số phiên trong khoảng 1 đến 4.";
      if (state.stepMismatch) return "Số phiên cần là số nguyên.";
      return "Kiểm tra lại dữ liệu theo hướng dẫn của mục này.";
    }

    function render() {
      if (disposed) return;
      const visibleErrors = [];

      for (const field of fields) {
        const state = read(field);
        const reveal = (attempted || visited.has(field.element))
          && !composing.has(field.element);
        const message = reveal ? messageFor(state) : "";
        field.error.textContent = message;
        if (message) {
          field.element.setAttribute("aria-invalid", "true");
          visibleErrors.push({ id: state.id, label: state.label, message });
        } else {
          field.element.removeAttribute("aria-invalid");
        }
      }

      const nextSummaryKey = JSON.stringify(visibleErrors);
      if (nextSummaryKey !== summaryKey) {
        const fragment = document.createDocumentFragment();
        for (const item of visibleErrors) {
          const li = document.createElement("li");
          const button = document.createElement("button");
          button.type = "button";
          button.dataset.fieldId = item.id;
          button.textContent = item.label + ": " + item.message;
          li.append(button);
          fragment.append(li);
        }
        errorList.replaceChildren(fragment);
        summaryKey = nextSummaryKey;
      }
      summary.hidden = visibleErrors.length === 0;
      counters.textContent = "Lượt API: " + runNumber
        + "; invalid đã nhận: " + invalidCount
        + "; submit đã chặn tại phòng thử: " + submitCount + ".";
      trace.textContent = history.length ? history.join("\n") : "Chưa có invalid.";
    }

    function queueRefresh() {
      if (disposed || refreshPending) return;
      refreshPending = true;
      const ticket = refreshGeneration;
      queueMicrotask(() => {
        if (disposed || ticket !== refreshGeneration) return;
        refreshPending = false;
        render();
      });
    }

    function onInvalid(event) {
      if (disposed) return;
      const field = ownedField(event.target);
      if (!field) return;

      attempted = true;
      invalidCount += 1;
      if (activeRun) activeRun.invalidEvents += 1;

      // Chỉ nhận trách nhiệm báo lỗi; không sửa validity và không kiểm tra đệ quy.
      if (customUi.checked && event.cancelable) event.preventDefault();

      const source = activeRun ? activeRun.kind : "ngoài lượt API được mẫu gắn nhãn";
      history.push(
        "target=" + field.element.id
        + "; currentTarget=plan"
        + "; phase=" + event.eventPhase
        + "; bubbles=" + event.bubbles
        + "; cancelable=" + event.cancelable
        + "; defaultPrevented=" + event.defaultPrevented
        + "; nguồn=" + source
      );
      if (history.length > 12) history.shift();
      queueRefresh();
    }

    function onInput(event) {
      if (disposed) return;
      const field = ownedField(event.target);
      if (!field) return;
      if (event.isComposing || composing.has(field.element)) return;
      // Chỉ đọc. Không gọi checkValidity/reportValidity và không viết value.
      queueRefresh();
    }

    function onFocusOut(event) {
      if (disposed) return;
      const field = ownedField(event.target);
      if (!field) return;
      visited.add(field.element);
      queueRefresh();
    }

    function onCompositionStart(event) {
      if (disposed) return;
      const field = ownedField(event.target);
      if (!field) return;
      composing.add(field.element);
      queueRefresh();
    }

    function onCompositionEnd(event) {
      if (disposed) return;
      const field = ownedField(event.target);
      if (!field) return;
      composing.delete(field.element);
      // Đọc lại trạng thái hiện tại ở microtask, không dựng text từ event.data.
      queueRefresh();
    }

    function runValidation(kind) {
      if (disposed || activeRun) return;
      if (composing.size) {
        status.textContent = "Hãy kết thúc nhập bằng bộ gõ trước khi yêu cầu kiểm tra.";
        return;
      }

      attempted = true;
      runNumber += 1;
      const run = { id: runNumber, kind, invalidEvents: 0 };
      activeRun = run;
      try {
        const ok = kind === "checkValidity"
          ? form.checkValidity()
          : form.reportValidity();

        // invalid của lời gọi đồng bộ đã được giao trước khi đọc dòng này.
        if (disposed || activeRun !== run) return;
        render();
        status.textContent = kind + " trả " + ok
          + "; lượt này nhận " + run.invalidEvents + " invalid."
          + (ok ? " Đạt các ràng buộc HTML của phòng thử; chưa gửi gì."
            : " Dữ liệu chưa đạt; dùng hướng dẫn cạnh control hoặc nút đến lỗi.");
      } finally {
        if (activeRun === run) activeRun = null;
      }
    }

    function onSummaryClick(event) {
      if (disposed || !(event.target instanceof Element)) return;
      const button = event.target.closest("button[data-field-id]");
      if (!button || !errorList.contains(button)) return;
      const field = byId.get(button.dataset.fieldId);
      if (!field || !ownedField(field.element)) return;
      // Chỉ người dùng bấm nút đến lỗi mới yêu cầu chuyển focus ở đường này.
      field.element.focus();
    }

    function onSubmit(event) {
      event.preventDefault();
      if (disposed || event.target !== form) return;
      submitCount += 1;
      attempted = true;
      render();
      status.textContent = "Đã chặn submit tại phòng thử. Không có gửi mạng hoặc lưu dữ liệu.";
    }

    function setExample(valid) {
      if (disposed || activeRun) return;
      if (composing.size) {
        status.textContent = "Kết thúc composition trước khi thay dữ liệu bằng nút.";
        return;
      }
      code.value = valid ? "DOM" : "";
      sessions.value = valid ? "2" : "";
      sampleOnly.checked = valid;
      if (!valid) {
        attempted = false;
        visited.clear();
        history.length = 0;
        invalidCount = 0;
        runNumber = 0;
        submitCount = 0;
      }
      render();
      status.textContent = valid
        ? "Đã nạp mẫu DOM, 2 phiên, đã xác nhận. Chưa gọi API kiểm tra."
        : "Đã về trạng thái đầu; chưa yêu cầu kiểm tra.";
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      refreshGeneration += 1;
      refreshPending = false;
      activeRun = null;
      composing.clear();
      visited.clear();
      history.length = 0;
      for (const remove of removers.splice(0)) remove();

      for (const field of fields) {
        field.element.removeAttribute("aria-invalid");
        field.error.textContent = "";
      }
      errorList.replaceChildren();
      summaryKey = "";
      summary.hidden = true;
      trace.textContent = "Đã xóa trace của bộ điều khiển.";
      for (const button of root.querySelectorAll("button")) button.disabled = true;
      customUi.disabled = true;
      status.textContent = "Đã gỡ bộ điều khiển; control và hướng dẫn HTML vẫn còn.";
    }

    listen(form, "invalid", onInvalid, true);
    listen(form, "input", onInput);
    listen(form, "change", onInput);
    listen(form, "focusout", onFocusOut);
    listen(form, "compositionstart", onCompositionStart);
    listen(form, "compositionend", onCompositionEnd);
    listen(form, "submit", onSubmit);
    listen(checkButton, "click", () => runValidation("checkValidity"));
    listen(reportButton, "click", () => runValidation("reportValidity"));
    listen(fillButton, "click", () => setExample(true));
    listen(clearButton, "click", () => setExample(false));
    listen(customUi, "change", () => {
      if (!disposed) {
        status.textContent = customUi.checked
          ? "Mẫu sẽ tự báo lỗi; việc này không thay đổi ràng buộc."
          : "Mẫu để trình duyệt báo lỗi tương tác khi được yêu cầu.";
      }
    });
    listen(errorList, "click", onSummaryClick);
    listen(disposeButton, "click", dispose);
    render();
  })();
  </script>
</body>
</html>
```

### Dự đoán đường chuẩn trước khi bấm

Mở trang mới, không ghé control, bấm “Chỉ kiểm tra”:

1. Mẫu đặt attempted thành true.
2. form.checkValidity kiểm tra ba control.
3. Mỗi control trống/chưa chọn làm phát một invalid trên chính nó.
4. Listener capture ghi metadata, tổng cộng ba lượt; không gọi API kiểm tra khác.
5. checkValidity trả false.
6. Mẫu cho hiện ba dòng cần sửa và ba nút đến lỗi. Không có tooltip bắt buộc từ checkValidity.

Bấm lại khi dữ liệu không đổi là một lượt kiểm tra khác: bộ đếm API tăng một, bộ đếm invalid tăng thêm ba. Không nên lấy số event tích lũy làm số lỗi hiện tại.

Nạp mẫu đạt bằng nút rồi bấm “Chỉ kiểm tra”: lượt đó trả true và nhận không invalid. Các ràng buộc HTML của phòng thử đạt, nhưng không có bản ghi server, giao dịch hay kết quả gửi nào được tạo ra. Giao diện nói rõ giới hạn này.

### Vì sao một listener capture đi cùng một bộ lọc danh tính?

Kiểm tra type chung như input chưa đủ cho một trang có nhiều widget. byElement chỉ nhận ba object đã được instance giữ lúc mount; kiểm tra form owner và contains bảo vệ hợp đồng cấu trúc của demo.

Nếu thay toàn bộ node input bằng node mới có cùng id, registry vẫn giữ node cũ. Điều đó không phải một cơ chế tự mount lại. Chủ sở hữu phải gỡ bộ điều khiển cũ, dựng registry mới và tạo phiên mới. Một id giống nhau không chứng minh một control còn thuộc cùng vòng đời.

### Vì sao onInvalid không gọi render ngay rồi focus từng ô?

Một lần check toàn form có nhiều callback liên tiếp. Nếu mỗi callback focus target, người dùng có thể bị đưa qua nhiều control trong cùng một hành động; trình duyệt còn có thể tự điều hướng khi reportValidity đang thực hiện phần báo lỗi.

Mẫu chỉ thu metadata ở invalid. render của lời gọi API chạy khi API trả về; microtask gộp là đường cập nhật cho thông báo đã nhận và cho các sự kiện chỉnh sửa. Nút trong danh sách lỗi cho người học tự chọn nơi đến. Không có cuộc đua giữa ba lệnh focus trong ba handler.

### Vì sao chỉ thay danh sách lỗi khi nội dung thực sự đổi?

Một lần chuyển focus có thể xếp render trước khi click trên nút đến lỗi được giao. Nếu mỗi render đều xóa rồi dựng lại toàn bộ danh sách, chính nút người học đang định bấm có thể bị tháo. summaryKey so nội dung thông báo; khi danh sách không đổi, các nút giữ nguyên danh tính DOM. Đây là tối ưu về hợp đồng tương tác, không chỉ về tốc độ. Đừng dùng khóa này để giữ thông báo lỗi cũ khi dữ kiện đã khác.

### Vì sao trace chỉ là chuỗi nhỏ?

Event chứa ngữ cảnh thay đổi theo quá trình phân phối. Sau callback, currentTarget không nên được dùng như một ảnh chụp lịch sử. Mẫu chuyển các dữ kiện nhỏ sang chuỗi ngay trong callback, không lưu object Event, node hay giá trị nhập. Chỉ mười hai dòng gần nhất được giữ và chúng bị xóa khi gỡ.

Nhãn nguồn cũng là dữ liệu của ứng dụng mẫu. Nền tảng không có thuộc tính `event.validationSource` để tự phân biệt người dùng bấm nút nào. Khi invalid đến ngoài lời gọi được mẫu gắn nhãn, trace nói đúng rằng không biết nguồn cụ thể, không đoán là blur hay submit.

### Vì sao giao diện đọc trạng thái hiện tại thay vì replay lịch sử invalid?

Giả sử một control từng sai, sau đó người dùng sửa đúng. Không có “valid event” đối xứng để xóa nó khỏi mảng lỗi cũ. onInput chỉ yêu cầu đọc hiện tại; messageFor không gọi checkValidity nên không khởi động một vòng thông báo mới.

Ngược lại, nếu một lần kiểm tra kết thúc rồi người dùng thay dữ kiện ngay sau đó, một render đến muộn phải mô tả trạng thái hiện tại, không nạp lại ảnh cũ vào control. Mẫu không có thao tác ghi value nào trong đường render.

## 6. Ma trận thử theo thời điểm và bằng chứng

Mỗi hàng dưới là một ca độc lập bắt đầu từ trang mới, trừ khi cột dữ kiện nói rõ bước chuẩn bị. Không cộng số liệu giữa các hàng.

| Ca | Dữ kiện và thao tác | Điều cần thấy |
| --- | --- | --- |
| Mở form | Không bấm gì, không focus control | Chưa có invalid và chưa hiện danh sách lỗi |
| Rời một ô | Focus mã bài trống, bấm sang số phiên | Mã bài hiện hướng dẫn bắt buộc; trace invalid vẫn rỗng |
| Sửa sau khi rời | Sau ca riêng có mã trống đã ghé, nhập DOM | Lỗi mã bài biến mất mà không tăng invalid |
| Một lần check | Giữ cả ba đầu vào ban đầu, bấm Chỉ kiểm tra | false, ba invalid, danh sách ba mục |
| Một lần report | Đầu vào ban đầu, chính sách tự quản lý tắt, bấm Kiểm tra và báo | false, ba invalid; trình duyệt có đường báo lỗi tương tác, chi tiết UI tùy môi trường |
| Report tự quản lý | Đầu vào ban đầu, bật tự quản lý, bấm Kiểm tra và báo | false, ba invalid có defaultPrevented true, các chỉ dẫn inline còn dùng được |
| Mẫu đạt | Bấm Nạp mẫu đạt rồi Chỉ kiểm tra | true, không invalid của lượt, không có gửi mạng |
| Hai lỗi | Điền DOM và 2 nhưng không chọn xác nhận, sau đó xóa DOM; bấm Chỉ kiểm tra | false, hai invalid: mã bài và xác nhận; số phiên không báo sai |
| Một lỗi miền số | DOM, 5, đã chọn xác nhận; bấm Chỉ kiểm tra | false, một invalid của số phiên; hướng dẫn khoảng 1–4 |
| Một lỗi bước | DOM, 2.5, đã chọn xác nhận; bấm Chỉ kiểm tra | false, một invalid của số phiên; yêu cầu số nguyên |
| Đến lỗi | Sau một check thất bại, bấm nút Số phiên trong danh sách | Focus tới control số phiên, không thay dữ liệu |
| Gỡ | Gây một đợt lỗi rồi bấm Gỡ bộ điều khiển | Trace xóa, danh sách ẩn, các nút bị khóa; callback đã xếp không ghi lại UI |

Tooltip, vị trí cuộn, cách công cụ hỗ trợ đọc và cách nhập số thập phân cần thử trong browser thật. Không dùng mock của validity để kết luận nền tảng hiển thị đúng tooltip. Với số 2.5, cần môi trường có cách nhập dấu thập phân thích hợp; nếu browser biểu diễn thành badInput thì đó là nhánh khác với một value số 2.5 đã được chấp nhận vào control.

Khi thử tiếng Việt, chỉ dùng nội dung mẫu. Mục tiêu của mã bài không phải nhập câu tiếng Việt hợp lệ theo pattern; mục tiêu là kiểm chứng ứng dụng không thay value hoặc kéo focus khi phiên composition đang diễn ra. Sau khi bộ gõ kết thúc, ràng buộc mã bài vẫn chỉ cho phép ba mã đã công bố. Không mô tả việc giữ ổn định bộ gõ như một thay đổi phạm vi dữ liệu hợp lệ.

## 7. Những đường tích hợp dễ tạo vòng lặp hoặc báo lỗi hai lần

### Không gọi lại validation trong handler invalid

Luồng nguy hiểm là: check khởi động invalid, invalid lại gọi check trên control đó. Cùng một điều kiện sai có thể tiếp tục kích hoạt cùng handler. Cách sửa không phải thêm delay vô hạn; cần tách điểm khởi động kiểm tra khỏi điểm nhận thông báo.

Trong mẫu, runValidation là cổng duy nhất gọi hai API. messageFor, read và render chỉ đọc trạng thái. Khi muốn tổng hợp lỗi, đọc flags hoặc giữ danh tính control của lượt, không khởi động một lượt kiểm tra mới chỉ để “lấy thêm thông tin”.

### Không gọi checkValidity rồi reportValidity chỉ để lấy cùng một Boolean

Hai lời gọi đều kiểm tra. Nếu form còn sai, chúng có thể tạo hai đợt invalid cho cùng một lần bấm. Khi muốn vừa biết kết quả vừa để trình duyệt báo, dùng kết quả trả về của chính reportValidity. Khi chỉ muốn báo inline mà không mở đường UI native, chọn một check rõ ràng và đảm nhận thông báo.

Đây là lý do demo có hai nút tách biệt. Người học có thể thấy mỗi nút tương ứng một yêu cầu, thay vì hiểu lầm hai API là cặp “đọc trước, hiển thị sau” bắt buộc. [MDN: form.reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity)

### Không thay yêu cầu nghiệp vụ bằng màu CSS

Một ô có viền thường không xác nhận form hợp lệ; một ô có viền đỏ có thể chỉ phản ánh state trình bày cũ. Nếu CSS dùng :invalid ngay từ đầu, dữ kiện ràng buộc có thể làm form trông như người dùng đã mắc lỗi trước khi họ thử gì.

Mẫu dùng aria-invalid theo chính sách reveal, nhưng không dùng thuộc tính ARIA để quyết định có nhận dữ liệu không. ARIA mô tả trải nghiệm; native validity và kiểm tra model vẫn có trách nhiệm khác.

### Không sửa dữ liệu trong khi đang thông báo lỗi

Tự trim, đổi hoa, cắt ký tự hoặc thay node trong invalid làm lẫn nguyên nhân với phản hồi. Người dùng khó biết họ nhập gì và vì sao đầu vào đổi. Với quy tắc cần chuẩn hóa, dùng lệnh riêng có giải thích hoặc một bước chuyển đổi được phép, sau đó đồng bộ model và UI.

Một lỗi cũng không phải lý do để xóa bản nháp. Trong form thật có gọi API, phản hồi dịch vụ thuộc snapshot đã gửi; cần kiểm tra revision trước khi gắn lỗi lên bản người dùng đang sửa. Bài mẫu không có lớp mạng, nên không tự giả lập những lỗi đó bằng invalid.

### Không coi dữ liệu hợp lệ ở client là quyền truy cập

Constraint validation hỗ trợ sửa dữ liệu trên giao diện. Dịch vụ nhận dữ liệu vẫn cần xác thực schema, quyền và quy tắc của mình. Bài này không hướng dẫn thay đổi kiểm tra để vượt quy tắc; nó chỉ tách rõ trách nhiệm của phần trình duyệt với nơi nhận. [HTML Standard: Constraint validation security](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#security-forms)

## Lỗi thường gặp và cách sửa

Bảng này là dấu hiệu chẩn đoán nhanh cho các đường tích hợp ở trên. Mỗi cách sửa giữ nguyên ràng buộc của dữ liệu mẫu.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Form có lỗi nhưng listener mặc định ở form không chạy | `invalid` không bubble; đăng ký không capture bỏ lỡ control con | Dùng capture cho control trong cây form; kiểm tra target và danh tính được quản lý. |
| Control ngoài cây form bị bỏ sót dù có cùng owner | Form owner không tạo quan hệ tổ tiên DOM; event không đi qua form | Gắn listener trực tiếp lên control ngoài hoặc tổ tiên DOM thật có phạm vi, kèm owner/allowlist và cleanup. |
| Rời ô mà chờ `invalid` tự hiện lỗi | Nhầm sự kiện thông báo của lượt kiểm tra với chính sách UI; người học không thấy hướng dẫn đúng lúc | Dùng `focusout` đánh dấu visited rồi đọc flags; dùng `input`/`change` cập nhật lỗi đã được phép hiện. |
| Một lần bấm làm đếm lỗi hai lần hoặc lặp mãi | Gọi check rồi report, hoặc gọi validation từ chính invalid | Chọn đúng một API cho mỗi ý định; handler invalid chỉ thu dữ kiện, không gọi lại validation. |
| Đã `preventDefault()` nên coi kết quả là đạt | Hủy phần báo lỗi không sửa dữ kiện; luồng tiếp theo chấp nhận nhầm đầu vào | Vẫn dùng Boolean của API và flags hiện tại; cung cấp thông báo có thể sửa khi tự quản lý UI. |
| Sửa đúng rồi danh sách vẫn đỏ hoặc số lỗi cứ tăng | Replay lịch sử event thành trạng thái form; bộ đếm tích lũy không phản ánh lỗi hiện tại | Dựng lỗi từ `read()` sau chỉnh sửa; giữ bộ đếm chỉ làm trace và dùng từng ca mới khi so sánh. |
| Bấm đến lỗi bị mất nút, hoặc đang gõ bị kéo focus | Dựng lại summary không cần thiết hay focus từng callback; tương tác đang diễn ra bị ngắt | Chỉ thay danh sách khi khóa nội dung đổi; để người học chọn nút đến lỗi, không ghi value trong render/composition. |
| Gỡ giao diện xong lỗi xuất hiện lại | Chỉ tháo DOM mà quên listener hoặc callback đã xếp; instance cũ còn ghi UI | Lưu callback/capture để remove đúng, đặt disposed, đổi generation và kiểm tra chúng trước cập nhật; mount mới dùng state mới. |

## Bài thực hành

### Bài 1. Chứng minh lỗi hiện ra không đồng nghĩa invalid đã phát

Dùng trang mới. Focus ô mã bài trống rồi bấm ô số phiên. Ghi ba dữ kiện: dòng lỗi mã bài, tổng invalid, trạng thái attempted có được dùng để hiện toàn form không.

Sau đó gõ DOM vào mã bài và rời ô. Không bấm nút API trong cả hai bước. Giải thích vì sao dòng lỗi thay đổi dù tổng invalid không tăng. Chỉ ra hai hàm trong ví dụ chịu trách nhiệm cho việc đó.

### Bài 2. So sánh hủy phản hồi với sửa điều kiện

Dùng hai bản mới độc lập. Cả hai giữ cả ba đầu vào ban đầu. Bản A để tự quản lý tắt, bản B bật tự quản lý. Mỗi bản chỉ bấm Kiểm tra và báo một lần.

Đối chiếu Boolean trả về, số invalid của lượt, defaultPrevented trong metadata và cách người dùng tới trường cần sửa. Không yêu cầu tooltip giống nhau giữa hai hệ điều hành. Kết quả bài cần nói rõ dữ kiện nào không đổi và trách nhiệm nào đã chuyển từ trình duyệt sang ứng dụng.

### Bài 3. Một form có nhiều loại phản hồi theo thời điểm

Trong bản riêng, chọn chính sách: sau khi rời một ô mới cho hiện lỗi của ô đó; sau yêu cầu kiểm tra rõ ràng thì hiện đủ. Giữ nguyên ràng buộc HTML.

Với đầu vào DOM, 5, chưa chọn xác nhận:

1. Chỉ rời ô mã bài.
2. Rời ô số phiên.
3. Bấm Chỉ kiểm tra.
4. Sửa số phiên thành 3.
5. Chọn ô xác nhận.

Ghi danh sách lỗi hiện tại và số invalid sau mỗi bước. Không tái sử dụng tổng event như số lỗi hiện tại. Đưa ra một assertion cho sự khác nhau giữa bước 3 và bước 5.

### Bài 4. Control thuộc form nhưng nằm ngoài cây form

Dùng một file thử mới dựa trên kiến thức, không sửa bản demo đang dùng để kiểm tra số liệu trước. Đặt một input required ngoài form và liên kết nó tới form bằng thuộc tính form. Giữ listener invalid ở form với capture.

Dự đoán điều gì xảy ra khi yêu cầu kiểm tra form trong lúc control ngoài vẫn trống. Tách hai câu hỏi: control có được kiểm tra theo owner không, và listener ở form có nằm trên đường DOM của nó không? Thiết kế một cách đăng ký có phạm vi giải quyết đúng cả hai mà không nghe mọi input của cả trang. Mỗi đăng ký mới phải có đường cleanup tương ứng.

### Bài 5. Callback đến sau khi giao diện đã được gỡ

Dùng một fixture mới có queueMicrotask được kiểm soát. Gây onFocusOut hoặc onInvalid để queueRefresh xếp callback, nhưng chưa chạy callback. Gọi dispose, sau đó cho callback cũ chạy.

Đầu ra yêu cầu: không render lại summary, không tái tạo trace, không focus control và không khôi phục listener. Chỉ ra hai chốt trong mã mẫu chặn cập nhật đến muộn. Nếu muốn mount lại, nêu vì sao phải tạo state và đăng ký của instance mới, không đổi disposed về false trên instance cũ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Sau khi rời mã trống, dòng mã yêu cầu nhập, tổng invalid vẫn bằng 0 và `attempted` vẫn false; chỉ mã đã được visited. Sau khi nhập DOM, dòng lỗi mã rỗng và tổng vẫn 0. `onFocusOut()` đánh dấu visited; `onInput()` yêu cầu đọc lại, còn `render()` dùng `read()`/`messageFor()` để đổi UI. Không hàm nào trong đường này gọi API kiểm tra.

2. **Bài 2:** Cả A và B trả false, có 3 invalid và vẫn có 3 control không đạt. Metadata A có `defaultPrevented=false`, B có `defaultPrevented=true`. A để trình duyệt báo tương tác và vẫn có chỉ dẫn inline/summary; B nhận trách nhiệm bằng những chỉ dẫn ấy và nút đến lỗi. Không thể suy B hợp lệ hay đòi tooltip giống nhau, vì điều kiện nhập không đổi còn cách báo đã đổi.

3. **Bài 3:** Chuẩn bị giá trị giả bằng lệnh của fixture trước khi chạy chuỗi, chưa đánh dấu visited và chưa gọi validation; sau mỗi bước cho microtask cập nhật xong. Các kết quả là:

   | Bước | Lỗi được trình bày sau cập nhật | Tổng invalid |
   | --- | --- | --- |
   | 1. Rời mã DOM | Không có, vì mã đã đạt | 0 |
   | 2. Rời số phiên 5 | Số phiên ngoài khoảng 1–4 | 0 |
   | 3. Chỉ kiểm tra | Số phiên và xác nhận | 2 |
   | 4. Sửa số phiên thành 3 | Chỉ xác nhận | 2 |
   | 5. Chọn xác nhận | Không có | 2 |

   Assertion cần tách hai đại lượng: `errorList.children.length` là 2 sau bước 3, là 0 sau bước 5; phần tổng invalid trong counters vẫn là 2 ở cả hai. Chỉnh sửa chỉ đọc lại trạng thái, không sinh thêm lượt kiểm tra. Nếu tự nhập bằng tay trong bước chuẩn bị đã làm blur các ô, cần mở ca mới hoặc ghi rõ visited trước bước 1 để không trộn tiền điều kiện.

4. **Bài 4:** Input ngoài cây vẫn là ứng viên thuộc form nên bị kiểm tra và phát invalid khi trống; listener ở form không bắt được chính event đó vì form không phải tổ tiên DOM. Một phương án có phạm vi là giữ tham chiếu `outside`, đăng ký trực tiếp `outside.addEventListener("invalid", onOutside)`; trong handler chỉ nhận `event.target === outside` và `outside.form === form`. Khi dispose gọi `outside.removeEventListener("invalid", onOutside)` với cùng callback và capture mặc định. Cách này không thu các input không liên quan; nếu đưa control vào registry của UI thì phải khai báo nhãn/error node và hợp đồng phạm vi mới, không bỏ bộ lọc `contains` của demo một cách ngầm định.

5. **Bài 5:** Sau dispose, flush hàng đợi phải giữ summary ẩn, trace ở thông báo đã xóa, focus không đổi và tổng listener của instance bằng 0. Chốt thứ nhất là `disposed` trong callback queued và trong `render()`; chốt thứ hai là ticket so với `refreshGeneration` đã tăng lúc dispose. Mọi đăng ký đã được remove bằng callback/capture tương ứng. Đổi disposed ngược lại có thể trao quyền cho callback cũ nên mount mới phải tạo closure, registry, generation và đăng ký riêng.

</details>

## Câu hỏi tự kiểm tra

1. Hai lần đọc liên tiếp `field.validity.valid` đều ra false có chứng minh đã có hai invalid không? Muốn biết số lượt thông báo cần quan sát gì?
2. Một control có `willValidate=false` có nên được cộng vào tập lỗi ứng viên của lượt form không? Vì sao không thay câu hỏi này bằng việc nhìn viền CSS?
3. Khi input là con của form và listener capture đặt ở form, target, currentTarget và eventPhase đại diện cho ba dữ kiện nào?
4. Vì sao nhãn nguồn như “checkValidity” trong trace phải do ứng dụng ghi, thay vì đọc một thuộc tính `validationSource` của Event?
5. Có thể chờ submit để xử lý mọi lần thử gửi thất bại vì ràng buộc không? Sự vắng mặt của submit cho phép và không cho phép kết luận điều gì?
6. Nếu mã bài, số phiên và ô xác nhận đều đạt phía trình duyệt, có thể kết luận hệ thống đã lưu hoặc cấp quyền cho kế hoạch không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Đó là hai lần quan sát cùng trạng thái; getter không khởi động kiểm tra. Đếm callback invalid trong phạm vi được quản lý và tách số lượt gọi API khỏi số event của từng control.
2. **Không cộng như một control ứng viên thất bại.** `willValidate` cho biết có tham gia constraint validation hay không; CSS là trình bày và không thay được phép xác định tập ứng viên. Ví dụ một control disabled có thể còn hiển thị nhưng không tham gia lượt kiểm tra.
3. **Target là input bị báo sai; currentTarget là form đang chạy listener; eventPhase là CAPTURING_PHASE ở tổ tiên.** Ba dữ kiện không đồng nghĩa; capture không biến form thành target hay làm invalid bubble.
4. **Không có thuộc tính nền tảng đó.** Bộ điều khiển giữ `activeRun` quanh lời gọi đồng bộ để gắn nhãn của chính mình; nếu không có nhãn thì ghi không biết. Suy nguồn từ target hoặc từ việc control vừa blur sẽ tạo trace sai.
5. **Không.** Native validation không đạt có thể dừng trước submit. Không thấy submit không chứng minh người dùng chưa thử gửi, cũng không đủ để chẩn đoán lỗi mạng; cần quan sát riêng ý định và invalid đúng phạm vi.
6. **Không.** Kết quả chỉ nói ràng buộc hiện tại phía client đã đạt trong lượt đó. Demo hoàn toàn offline, không lưu dữ liệu; hệ thống thật còn cần xử lý phía nhận và kiểm tra quyền riêng của nó.

</details>

## Checklist trước khi xuất bản

- [ ] Mở trang mới xác nhận chưa có invalid, summary ẩn và nhãn/hướng dẫn vẫn đọc được.
- [ ] Kiểm tra required, pattern ba mã và min/max/step của số phiên khớp đúng đề bài.
- [ ] Rời mã trống rồi sửa DOM: lỗi đổi theo visited nhưng tổng invalid vẫn 0.
- [ ] Bấm Chỉ kiểm tra với đầu vào ban đầu: một lời gọi API, false, đúng ba invalid và ba mục lỗi.
- [ ] Thử report riêng ở hai chính sách: hủy làm đổi metadata/phần báo, không đổi false hay dữ kiện ràng buộc.
- [ ] Xác nhận handler invalid, read, messageFor và render không gọi lồng validation, không sửa value.
- [ ] Rà listener capture, danh tính và owner; nếu thêm control ngoài cây, có đăng ký và cleanup đúng phạm vi.
- [ ] Sửa lần lượt hai lỗi về hợp lệ: summary lấy trạng thái hiện tại, không dùng tổng event làm số lỗi.
- [ ] Thử bàn phím và nút đến lỗi; summary không tháo nút khi nội dung không đổi, focus không bị giành trong handler.
- [ ] Thử bộ gõ thật bằng dữ liệu giả: không đổi value/kéo focus giữa composition, kết thúc rồi mới đọc và kiểm tra lại.
- [ ] Xếp callback rồi dispose trước khi flush: không ghi UI muộn, không khôi phục trace/listener; mount mới dùng state mới.
- [ ] Xác nhận không có submit mạng, fetch hay lưu trữ; ghi rõ môi trường đã thử và phần tooltip/AT/IME còn cần kiểm chứng thật.

## Kết luận

Một handler invalid tốt không cố làm toàn bộ form trong mỗi callback. Nó nhận đúng control, giữ đúng trách nhiệm báo lỗi và không khởi động lại chính lượt validation. Điểm gọi API, dữ kiện ràng buộc, chính sách hiện lỗi và vòng đời UI được tách ra thì việc thử bằng đầu ra cụ thể trở nên dễ hơn.

Khi đọc lỗi “form không chạy submit”, hãy kiểm tra xem quy trình native đã dừng ở ràng buộc trước đó chưa. Khi đọc lỗi “blur không phát invalid”, hãy kiểm tra lại giả định về thời điểm. Khi “báo hai lần”, hãy đếm yêu cầu kiểm tra và handler thật sự chạy, thay vì chỉ nhìn một tooltip.

## Tài liệu tham khảo

- [WHATWG HTML: Constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constraint-validation): thuật toán kiểm tra, sự kiện trên control và trách nhiệm báo lỗi tương tác.
- [MDN: invalid event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event): trường hợp phát thông báo và điểm phân biệt với blur.
- [MDN: input.checkValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity): hợp đồng Boolean của một control và sự kiện đi kèm.
- [MDN: input.reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity): báo lỗi tương tác khi invalid chưa được hủy.
- [MDN: form.checkValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity): phạm vi control thuộc form và kết quả tổng hợp.
- [MDN: form.reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity): một lần gọi vừa kiểm tra vừa yêu cầu báo.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event): vị trí submit so với bước kiểm tra ràng buộc.
- [MDN: willValidate](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/willValidate): ứng viên constraint validation khác với một state valid đơn lẻ.
- [MDN: validity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validity): đọc flags và chụp những giá trị cần dùng.
- [WAI: User notifications](https://www.w3.org/WAI/tutorials/forms/notifications/): kết nối thông báo với control, phản hồi cạnh ô và phản hồi tổng hợp.
- [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): ranh giới kết thúc phiên nhập bằng bộ gõ, không thay cho việc đọc toàn control.
- [WHATWG HTML: Form ownership](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#association-of-controls-and-forms): phạm vi chủ sở hữu không đồng nhất với quan hệ tổ tiên DOM.

- [WHATWG DOM: Firing events](https://dom.spec.whatwg.org/#concept-event-fire): mặc định cờ của Event và đường phân phối capture/bubble.
- [MDN: queueMicrotask](https://developer.mozilla.org/en-US/docs/Web/API/Window/queueMicrotask): cách xếp một cập nhật sau phần đồng bộ, không phải cách hủy lỗi native đã xảy ra.
- [MDN: removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): giữ đúng callback và capture khi dọn đăng ký.
