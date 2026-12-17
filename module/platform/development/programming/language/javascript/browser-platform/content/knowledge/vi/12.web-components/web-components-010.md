# Custom element tham gia biểu mẫu với ElementInternals

> **Trọng tâm bài học:** Kết nối một custom element với biểu mẫu bằng ElementInternals, đồng thời giữ giá trị, validity và giao diện nhất quán qua các lần chọn, khóa, reset và phục hồi. **Nguyên tắc cốt lõi:** Thiết kế một hợp đồng trạng thái rồi đồng bộ từ đó, thay vì coi việc có getter value hoặc thuộc tính ARIA là đã hoàn thành hành vi biểu mẫu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giá trị hiện tại, mặc định, giá trị đóng góp và state phục hồi của một form-associated custom element.
- Thiết kế đường đồng bộ giao diện, setFormValue và setValidity từ cùng trạng thái ứng dụng.
- Xử lý reset, đổi mặc định sau khi dirty và vô hiệu hóa hiệu lực từ fieldset mà không làm mất lựa chọn.
- Kiểm chứng sự khác nhau giữa tạo FormData thô và tạo bản chụp sau khi kiểm tra hợp lệ.
- Giải thích trách nhiệm riêng của nhãn, câu lỗi, ARIA và validation anchor trong demo dùng select gốc.
- Viết báo cáo tách kiểm thử logic có kiểm soát khỏi native form association, bàn phím và công nghệ hỗ trợ chưa được quan sát.

## 1. Bối cảnh và phạm vi

Một phần tử có giao diện đẹp chưa chắc là một điều khiển biểu mẫu. Bạn có thể chọn một mức luyện tập trên màn hình nhưng khi trang tạo dữ liệu biểu mẫu, giá trị ấy lại không xuất hiện. Đến lúc đặt lại biểu mẫu, giao diện vẫn giữ lựa chọn cũ. Đây là lỗi thiếu hợp đồng với nền tảng, không phải lỗi CSS.

Bài này xây dựng một phần tử `<study-level>` trong ứng dụng học JavaScript Browser Platform. Nó có giá trị, quy tắc bắt buộc chọn, trạng thái vô hiệu hóa và cách đặt lại. Mục đích là quan sát mối quan hệ giữa giao diện bên trong với biểu mẫu bên ngoài; không xây dựng máy chủ, không gửi thông tin và không lưu dữ liệu cá nhân.

Bạn cần biết class, custom element, Shadow DOM, sự kiện và cách dùng một biểu mẫu HTML thông thường. Sau bài học, bạn nên tự phân biệt được ba câu hỏi:

- Điều khiển đang giữ giá trị nào?
- Biểu mẫu đang có dữ liệu nào để thu thập?
- Người dùng có đang được phép tương tác và có lỗi cần sửa không?

Nếu một `select`, `input` hoặc nhóm radio gốc đã giải quyết được yêu cầu, ưu tiên giải pháp đó. Demo cố ý dùng một `select` gốc bên trong để tập trung học cầu nối biểu mẫu. Nó không phải lý do phải bọc mọi `select` thành custom element.

## 2. Cầu nối biểu mẫu không phải bộ máy giao diện

Một autonomous custom element khai báo `static formAssociated = true` có thể tham gia cơ chế biểu mẫu của HTML. Trình duyệt đọc khai báo khi đăng ký class. `ElementInternals` là đối tượng để phần tử cung cấp giá trị và trạng thái kiểm tra hợp lệ cho cơ chế ấy. Đây không phải cách kế thừa toàn bộ hành vi của `HTMLInputElement`. [WHATWG: Form-associated custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-elements-face-example)

Giữ bốn lớp trách nhiệm riêng trong thiết kế:

| Lớp | Trong ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Giao diện | `select`, nhãn, hướng dẫn, câu lỗi trong shadow root | Người học nhìn và thao tác thế nào? |
| Trạng thái ứng dụng | `_value`, `_dirty`, `_showError` | Giá trị nào là hiện tại, cái gì là mặc định? |
| Cầu nối | Đối tượng `_internals` | Đã cập nhật giá trị biểu mẫu và validity chưa? |
| Biểu mẫu | `form`, `fieldset`, bản chụp `FormData` | Trường có thuộc biểu mẫu và được tính vào dữ liệu không? |

Một lỗi phổ biến là cập nhật hai lớp đầu nhưng quên lớp thứ ba. Giao diện trông đúng, getter trả đúng, nhưng dữ liệu vẫn cũ. Chiều ngược lại cũng có thể xảy ra: đã gọi API biểu mẫu nhưng chưa cập nhật lựa chọn nhìn thấy.

`attachInternals()` trả về đối tượng cần giữ cho cả đời instance; không gọi lại mỗi lần kết nối. API có thể báo lỗi nếu gắn internals lần thứ hai hoặc dùng trên đối tượng không phù hợp. [MDN: attachInternals](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/attachInternals)

Trong thiết kế của bài:

- Constructor tạo shadow tree và giữ các tham chiếu cần dùng.
- Một hàm `_sync()` đưa trạng thái hiện tại ra tất cả đầu ra.
- Callback biểu mẫu không dựng lại component.
- Không đăng ký listener trên `document` hoặc ghi nhớ một form owner cố định.
- Trang ngoài dùng API công khai, không sửa trực tiếp `select` trong shadow root.

Đây là hợp đồng do ta chọn cho component này. Không suy từ tên `ElementInternals` rằng trình duyệt sẽ tự hoàn thành những phần chưa được viết.

## 3. Tách giá trị hiện tại, mặc định, giá trị thu thập và state

### 3.1. Bốn giá trị có thể giống nhau nhưng không phải cùng khái niệm

Demo nhận bốn chuỗi:

| Chuỗi | Chữ nhìn thấy | Ý nghĩa |
| --- | --- | --- |
| `""` | Chưa chọn | Chưa có mức luyện tập |
| `foundation` | Củng cố nền tảng | Một lựa chọn hợp lệ |
| `practice` | Thực hành | Một lựa chọn hợp lệ |
| `challenge` | Thử thách | Một lựa chọn hợp lệ |

`value` property là lựa chọn hiện tại. Thuộc tính HTML `value` được bài này quy ước làm mặc định để reset. Cờ `_dirty` ghi nhận giá trị đã được người dùng hoặc mã ứng dụng thay đổi chưa.

Ví dụ:

1. Markup có `value="foundation"`.
2. Người học chọn `challenge`.
3. `control.value` là `"challenge"`, còn `getAttribute("value")` vẫn là `"foundation"`.
4. Reset đưa giá trị hiện tại về `"foundation"`.

Không sửa thuộc tính mặc định mỗi lần người dùng chọn. Nếu sửa, reset sẽ quay về chính lựa chọn mới nhất và khó còn ý nghĩa.

### 3.2. Giá trị để thu thập được cập nhật chủ động

`setFormValue(value, state)` cho phép tách dữ liệu thu thập khỏi dữ liệu phục hồi giao diện. Dữ liệu có thể là chuỗi, `File` hoặc `FormData`; demo chỉ dùng chuỗi. Bỏ đối số `state` thì state dùng cùng giá trị. [MDN: setFormValue](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/setFormValue)

Bài này chọn:

- Đang hoạt động: giá trị thu thập và state cùng là mã mức học.
- Đang vô hiệu hóa: giá trị thu thập là `null`, state vẫn giữ mã mức học.
- Không có `name`: không trông đợi một mục dữ liệu chuỗi mang tên trường.
- Chuỗi rỗng không bị đồng nhất với `null`: trong hợp đồng này, rỗng vẫn là một giá trị; việc nó hợp lệ hay không do quy tắc `required` quyết định.

Theo WHATWG, giá trị thu thập `null` làm phần tử không đóng góp dữ liệu khi nộp biểu mẫu. [WHATWG: ElementInternals.setFormValue](https://html.spec.whatwg.org/multipage/custom-elements.html#dom-elementinternals-setformvalue)

Ở sản phẩm có điều khiển nhiều phần, có thể cung cấp một `FormData` riêng chứa nhiều cặp tên/giá trị. Khi ấy phải thiết kế tên các mục rõ ràng, tránh trùng dữ liệu với input ẩn. Không mở rộng demo này sang nhiều trường trước khi hiểu đường đi một giá trị.

### 3.3. Không đọc lại giao diện làm nguồn sự thật

Sau thao tác của người dùng, handler đọc `select.value` một lần để tiếp nhận đầu vào, rồi cập nhật `_value`. Từ đó `_sync()` ghi ra giao diện và cầu nối. Ngược lại, setter công khai nhận chuỗi từ ứng dụng rồi đi cùng đường đồng bộ.

Nếu trang ngoài đổi `select.value` trong shadow root mà không cập nhật component, nó đã vi phạm hợp đồng. Đây là ranh giới tổ chức mã, không phải ranh giới bảo mật hay phân quyền.

## 4. Validity là trạng thái của host, thông báo là trải nghiệm của người dùng

Thêm `required` vào một custom element không tự viết quy tắc kiểm tra cho nó. Demo tự tính điều kiện “bắt buộc nhưng chuỗi rỗng”, rồi cập nhật `ElementInternals`.

`setValidity({valueMissing: true}, message, anchor)` đặt lỗi; `setValidity({})` xóa các cờ lỗi. Khi có cờ lỗi, phải cung cấp thông báo không rỗng. `anchor` hỗ trợ trình duyệt chỉ ra vị trí có vấn đề, không thay cho nhãn hoặc kế hoạch kiểm thử. [MDN: setValidity](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/setValidity)

Bài dùng một anchor là `select` nằm trong shadow root của chính phần tử. Không truyền một nút bất kỳ ở trang ngoài. API yêu cầu anchor thuộc quan hệ hậu duệ bao gồm shadow phù hợp. [WHATWG: setValidity](https://html.spec.whatwg.org/multipage/custom-elements.html#dom-elementinternals-setvalidity)

Có ba đầu ra khác nhau:

1. **Validity của host:** phục vụ cơ chế kiểm tra biểu mẫu.
2. **Câu lỗi nhìn thấy:** giúp người học biết cần chọn gì.
3. **Quan hệ hỗ trợ trên select:** `aria-describedby`, `aria-invalid`, `aria-required`.

Không dùng `aria-invalid` để thay API validity. Không coi việc API trả `false` là bằng chứng trình đọc màn hình đã đọc câu lỗi. Hai lớp phục vụ những quan sát khác nhau.

Bài không hiện lỗi đỏ ngay khi trang mở. Cờ `_showError` chỉ bật sau thay đổi lựa chọn hoặc khi host nhận sự kiện `invalid`. Reset xóa dấu hiệu đã thử, nhưng vẫn tính lại quy tắc. Như vậy “chưa hiển thị lỗi” không bị hiểu thành “không có ràng buộc”.

Nhãn của điều khiển gốc dùng `label` và `for/id` trong cùng shadow root; câu hướng dẫn và câu lỗi cũng ở đó. Việc đặt tên cho form control cần có liên kết thực sự, không chỉ một đoạn chữ gần nó. [WAI: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/)

## 5. Callback biểu mẫu là các điểm chuyển trạng thái

Bốn callback liên quan gồm:

| Callback | Việc demo cần làm |
| --- | --- |
| `formAssociatedCallback(form)` | Đồng bộ; không giữ một bản form owner có thể lỗi thời |
| `formDisabledCallback(disabled)` | Cập nhật trạng thái vô hiệu hóa hiệu lực cho UI bên trong |
| `formResetCallback()` | Trở về mặc định, xóa dirty và dấu hiệu đã thử |
| `formStateRestoreCallback(state, mode)` | Chỉ tiếp nhận state có kiểu và giá trị được hỗ trợ |

Callback disabled không chỉ phản ánh thuộc tính trên host. Thay đổi `fieldset[disabled]` ở tổ tiên cũng có thể làm trạng thái hiệu lực đổi. Vì thế chỉ quan sát thuộc tính `disabled` của host sẽ thiếu một đường cập nhật. [web.dev: Lifecycle callbacks](https://web.dev/articles/more-capable-form-controls#lifecycle_callbacks)

Form-associated host và điều khiển gốc trong shadow root là hai đối tượng. Demo phải gán `select.disabled` theo callback; đừng suy rằng giao diện tùy biến sẽ tự khóa đầy đủ. Đặc biệt, nút mở khóa của phòng thực hành nằm ngoài fieldset để người dùng còn đường mở lại.

Reset không được ngầm chuyển thành “xóa tất cả”. Giá trị mặc định có thể không rỗng. Còn phục hồi state không đồng nghĩa reset: nó mang dữ liệu một phiên sử dụng trước, với mode `restore` hoặc `autocomplete`. Trình duyệt có thể phục hồi theo cơ chế của nó; không hứa mọi môi trường sẽ gọi callback trong cùng tình huống. [WHATWG: Custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions)

### Sơ đồ các đường thay đổi và một điểm đồng bộ

Sơ đồ mô tả hợp đồng của demo, không cam kết thứ tự callback native trên mọi trình duyệt. Các nhánh khác nhau chỉ được hợp nhất sau khi đã áp dụng chính sách riêng về dirty, mặc định và trạng thái hiệu lực.

```mermaid
flowchart TD
  A["Người dùng chọn hoặc mã gán value"] --> B["Kiểm tra tập giá trị được hỗ trợ"]
  B -->|"Sai ở setter"| C["Ném TypeError, giữ trạng thái trước"]
  B -->|"Đúng"| D["Nhận currentValue và đặt dirty"]
  E["Đổi mặc định"] --> F{"Đã dirty?"}
  F -->|"Chưa"| G["Nhận mặc định làm currentValue"]
  F -->|"Rồi"| H["Chỉ đổi mặc định cho lần reset sau"]
  I["Form reset"] --> J["Xóa dirty và dấu hiệu lỗi, nhận mặc định"]
  K["Disabled hiệu lực đổi"] --> L["Nhận trạng thái từ callback, giữ currentValue"]
  M["Restore state"] --> N{"Kiểu, mã và mode được hỗ trợ?"}
  N -->|"Không"| O["Bỏ qua state ngoài hợp đồng"]
  N -->|"Có"| P["Nhận currentValue, dirty và bỏ dấu hiệu lỗi"]
  D --> Q["Đồng bộ UI, dữ liệu biểu mẫu và validity"]
  G --> Q
  H --> Q
  J --> Q
  L --> Q
  P --> Q
  Q --> R{"Đang disabled?"}
  R -->|"Có"| S["Giá trị đóng góp null, state vẫn giữ lựa chọn"]
  R -->|"Không"| T["Giá trị đóng góp là chuỗi hiện tại"]
```

Không có mũi tên từ lỗi setter tới đường cập nhật: dữ liệu không được chấp nhận thì không được biến thành một lựa chọn khác một cách im lặng. Nhánh disabled cũng không đi qua reset, vì khóa tương tác không mang ý nghĩa xóa lựa chọn.

## 6. Ví dụ hoàn chỉnh: mức luyện tập chỉ xử lý ngoại tuyến

### 6.1. Hợp đồng của phòng thực hành

Lưu toàn bộ khối thành `study-level-form.html` và mở trong trình duyệt hỗ trợ các API được phát hiện ở đầu script.

Dữ liệu chỉ là các mã mức luyện tập hư cấu. Không có Fetch, lưu trữ, tài khoản hay URL đích để nộp dữ liệu. Mọi nút xử lý mang `type="button"` hoặc `type="reset"`; listener `submit` luôn chặn hành động nộp ngoài ý muốn trong trang chạy JavaScript này.

Kỳ vọng:

- “Kiểm tra rồi xem dữ liệu” dùng validity của biểu mẫu trước khi tạo bản chụp.
- “Xem dữ liệu thô” cố ý bỏ bước kiểm tra để thấy việc thu thập và kiểm tra là hai thao tác.
- “Đặt bằng mã: Thực hành” đi qua setter, không giả làm thao tác người dùng.
- “Khóa/mở nhóm” thay trạng thái fieldset; UI và dữ liệu phải cùng phản ánh.
- Reset đưa lựa chọn về `foundation`, không đổi fieldset đang khóa hay mở.
- Không có API cần thiết: demo giữ vùng thử nghiệm bị ẩn và giải thích, không tuyên bố thành công.

**Đầu vào cụ thể:** host có name là studyLevel, mặc định foundation, required có mặt; nhóm ban đầu được mở. Chỉ bốn chuỗi trong bảng ở mục 3 được chấp nhận. Chạy một bản trang độc lập, không gán property trước khi đăng ký phần tử và không sửa shadow DOM từ ngoài.

**Đầu ra cần đối chiếu:** chọn challenge rồi xem bản chụp sẽ có currentValue là challenge, defaultValue vẫn foundation và entries chỉ có một cặp studyLevel/challenge. Khóa nhóm phải giữ currentValue nhưng bỏ cặp đó; mở nhóm làm cặp xuất hiện lại; reset quay về foundation. Đây là kỳ vọng để thử, không phải kết quả browser đã được ghi nhận trong bài.

Ba quyết định thiết kế cần giữ khi sửa lab:

| Quyết định | Lý do | Dấu hiệu lệch hợp đồng |
| --- | --- | --- |
| Một nguồn _value và một đường _sync | Tránh UI và dữ liệu của internals đi theo hai nhánh cập nhật độc lập | Getter đổi nhưng bản chụp mới vẫn có mã cũ |
| Tách current/default bằng dirty | Đổi mặc định không được ghi đè công việc đang làm; reset vẫn có đích rõ ràng | Chọn challenge rồi đổi defaultValue làm mất ngay lựa chọn |
| Chỉ host đóng góp dữ liệu; select gốc lo thao tác | Giảm công việc widget tự viết và tránh nộp hai mục cho một lựa chọn | Thêm input ẩn cùng tên hoặc một điểm Tab dư trên host |

Các nhánh ngoại lệ được giải thích ở mục 6.6: setter sai phải giữ trạng thái, restore lạ phải bị bỏ qua, thiếu API phải dừng có thông báo. Với trường rỗng required, đường kiểm tra dừng nhưng đường thu thập thô vẫn có thể cho thấy chuỗi rỗng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Mức luyện tập và biểu mẫu ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 48rem; margin: 2rem auto; padding: 0 1rem; }
    button, select { font: inherit; }
    button { margin: .35rem .35rem .35rem 0; padding: .45rem .7rem; }
    button:focus-visible { outline: 3px solid #164c99; outline-offset: 3px; }
    fieldset { padding: 1rem; border: 1px solid #6b7280; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #eef2f6; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <h1>Mức luyện tập</h1>
  <p>Trang chỉ minh họa dữ liệu trong bộ nhớ, không gửi và không lưu.</p>
  <p id="support" role="status">Đang kiểm tra khả năng chạy demo.</p>

  <section id="lab" hidden>
    <form id="practice-form">
      <fieldset id="level-group">
        <legend>Cấu hình buổi luyện tập</legend>
        <study-level id="level" name="studyLevel"
                     value="foundation" required></study-level>
      </fieldset>

      <p>
        <button id="preview" type="button">Kiểm tra rồi xem dữ liệu</button>
        <button id="raw" type="button">Xem dữ liệu thô</button>
        <button id="set-practice" type="button">Đặt bằng mã: Thực hành</button>
        <button id="toggle-group" type="button">Khóa/mở nhóm</button>
        <button type="reset">Đặt lại lựa chọn</button>
      </p>
    </form>
    <p id="message" role="status"></p>
    <h2>Bản chụp gần nhất</h2>
    <pre id="snapshot">Chưa tạo bản chụp.</pre>
  </section>

  <script>
  (() => {
    "use strict";

    const support = document.getElementById("support");
    const lab = document.getElementById("lab");
    const form = document.getElementById("practice-form");
    const group = document.getElementById("level-group");
    const snapshot = document.getElementById("snapshot");
    const message = document.getElementById("message");

    // Đăng ký trước khi mở giao diện thử nghiệm.
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      message.textContent = "Demo ngoại tuyến: không nộp biểu mẫu.";
    });

    const capable =
      "customElements" in window &&
      typeof HTMLElement.prototype.attachInternals === "function" &&
      "ElementInternals" in window &&
      typeof ElementInternals.prototype.setFormValue === "function" &&
      typeof ElementInternals.prototype.setValidity === "function" &&
      typeof HTMLFormElement.prototype.reportValidity === "function";

    if (!capable) {
      support.textContent =
        "Môi trường thiếu API cần thiết. Demo chưa chạy; dùng điều khiển HTML gốc cho nhu cầu thực tế.";
      return;
    }

    const allowed = new Set(["", "foundation", "practice", "challenge"]);

    class StudyLevel extends HTMLElement {
      static formAssociated = true;
      static observedAttributes = ["value", "required"];

      constructor() {
        super();
        this._internals = this.attachInternals();
        this._value = "";
        this._dirty = false;
        this._showError = false;
        this._disabled = false;

        const root = this.attachShadow({ mode: "open" });
        // Hằng markup do tác giả kiểm soát, không nội suy dữ liệu.
        root.innerHTML = [
          "<style>",
          ":host { display:block; }",
          "label, select { display:block; }",
          "select { font:inherit; max-width:100%; padding:.45rem; }",
          "select:focus-visible { outline:3px solid #164c99; outline-offset:3px; }",
          "p { margin:.5rem 0; }",
          "#error { color:#8b1a1a; font-weight:600; }",
          "[hidden] { display:none !important; }",
          "</style>",
          '<label for="choice">Mức luyện tập <span id="required-note"></span></label>',
          '<select id="choice" aria-describedby="hint">',
          '<option value="">Chưa chọn</option>',
          '<option value="foundation">Củng cố nền tảng</option>',
          '<option value="practice">Thực hành</option>',
          '<option value="challenge">Thử thách</option>',
          "</select>",
          '<p id="hint">Chọn một mức cho buổi học hư cấu.</p>',
          '<p id="error" hidden></p>'
        ].join("");

        this._select = root.getElementById("choice");
        this._error = root.getElementById("error");
        this._requiredNote = root.getElementById("required-note");

        this._select.addEventListener("change", (event) => {
          // Phát một change trên host theo hợp đồng, không phát hai lần.
          event.stopPropagation();
          if (this._disabled) {
            this._sync();
            return;
          }
          this._value = this._select.value;
          this._dirty = true;
          this._showError = true;
          this._sync();
          this.dispatchEvent(new Event("change", { bubbles: true }));
        });

        this.addEventListener("invalid", () => {
          this._showError = true;
          this._sync();
        });
      }

      connectedCallback() {
        this._disabled = this.matches(":disabled");
        if (!this._dirty) this._value = this.defaultValue;
        this._sync();
      }

      attributeChangedCallback(name, oldValue, newValue) {
        if (oldValue === newValue) return;
        if (name === "value" && !this._dirty) {
          this._value = this.defaultValue;
        }
        this._sync();
      }

      get value() { return this._value; }
      set value(next) {
        if (typeof next !== "string" || !allowed.has(next)) {
          throw new TypeError("Giá trị mức luyện tập không được hỗ trợ.");
        }
        this._value = next;
        this._dirty = true;
        this._sync();
      }

      get defaultValue() {
        const raw = this.getAttribute("value") ?? "";
        return allowed.has(raw) ? raw : "";
      }

      set defaultValue(next) {
        if (typeof next !== "string" || !allowed.has(next)) {
          throw new TypeError("Giá trị mặc định không được hỗ trợ.");
        }
        this.setAttribute("value", next);
      }

      get required() { return this.hasAttribute("required"); }
      set required(flag) { this.toggleAttribute("required", Boolean(flag)); }
      get disabled() { return this.hasAttribute("disabled"); }
      set disabled(flag) { this.toggleAttribute("disabled", Boolean(flag)); }
      get name() { return this.getAttribute("name") ?? ""; }
      set name(next) { this.setAttribute("name", String(next)); }

      get form() { return this._internals.form; }
      get validity() { return this._internals.validity; }
      get validationMessage() { return this._internals.validationMessage; }
      get willValidate() { return this._internals.willValidate; }
      get labels() { return this._internals.labels; }

      checkValidity() { return this._internals.checkValidity(); }
      reportValidity() { return this._internals.reportValidity(); }

      formAssociatedCallback(_form) {
        this._sync();
      }

      formDisabledCallback(disabled) {
        this._disabled = disabled;
        this._sync();
      }

      formResetCallback() {
        this._dirty = false;
        this._showError = false;
        this._value = this.defaultValue;
        this._sync();
      }

      formStateRestoreCallback(state, mode) {
        const knownMode = mode === "restore" || mode === "autocomplete";
        if (!knownMode || typeof state !== "string" || !allowed.has(state)) return;
        this._value = state;
        this._dirty = true;
        this._showError = false;
        this._sync();
      }

      _sync() {
        this._select.value = this._value;
        this._select.disabled = this._disabled;
        this._select.setAttribute("aria-required", String(this.required));
        this._requiredNote.textContent = this.required ? "(bắt buộc)" : "(tùy chọn)";

        // null loại phần đóng góp; state vẫn giữ lựa chọn để phục hồi.
        this._internals.setFormValue(
          this._disabled ? null : this._value,
          this._value
        );

        const missing = this.required && this._value === "";
        const errorText = missing ? "Chọn một mức luyện tập trước khi tiếp tục." : "";
        if (missing) {
          this._internals.setValidity(
            { valueMissing: true },
            errorText,
            this._select
          );
        } else {
          this._internals.setValidity({});
        }

        const exposeError = missing && this._showError && !this._disabled;
        this._error.textContent = exposeError ? errorText : "";
        this._error.hidden = !exposeError;
        this._select.setAttribute("aria-invalid", String(exposeError));
        this._select.setAttribute(
          "aria-describedby",
          exposeError ? "hint error" : "hint"
        );
      }
    }

    const tag = "study-level";
    if (customElements.get(tag)) {
      support.textContent = "Tên study-level đã có định nghĩa; không chạy chồng demo.";
      return;
    }
    customElements.define(tag, StudyLevel);
    const control = document.getElementById("level");

    function clearSnapshot(text) {
      snapshot.textContent = "Trạng thái đã đổi. Tạo bản chụp mới để đối chiếu.";
      message.textContent = text;
    }

    function showSnapshot(label) {
      const entries = Array.from(new FormData(form).entries());
      const diagnostic = {
        route: label,
        currentValue: control.value,
        defaultValue: control.defaultValue,
        hostDisabledAttribute: control.disabled,
        effectiveDisabled: control.matches(":disabled"),
        willValidate: control.willValidate,
        missing: control.validity.valueMissing,
        entries: entries
      };
      snapshot.textContent = JSON.stringify(diagnostic, null, 2);
    }

    document.getElementById("preview").addEventListener("click", () => {
      if (!form.reportValidity()) {
        snapshot.textContent = "Chưa tạo bản chụp qua đường có kiểm tra.";
        message.textContent = "Còn trường cần sửa; chọn mức luyện tập rồi thử lại.";
        return;
      }
      showSnapshot("Đã qua kiểm tra");
      message.textContent = "Đã tạo bản chụp trong bộ nhớ, không gửi đi.";
    });

    document.getElementById("raw").addEventListener("click", () => {
      showSnapshot("Thu thập thô, không kiểm tra validity");
      message.textContent = "Bản chụp thô không chứng minh dữ liệu hợp lệ.";
    });

    document.getElementById("set-practice").addEventListener("click", () => {
      control.value = "practice";
      clearSnapshot("Mã ứng dụng đã đặt giá trị Thực hành.");
    });

    document.getElementById("toggle-group").addEventListener("click", () => {
      group.disabled = !group.disabled;
      clearSnapshot(group.disabled ? "Nhóm đã khóa." : "Nhóm đã mở lại.");
    });

    form.addEventListener("change", (event) => {
      if (event.target === control) clearSnapshot("Lựa chọn đã đổi.");
    });

    form.addEventListener("reset", () => {
      clearSnapshot("Đã yêu cầu đặt lại lựa chọn về mặc định; trạng thái khóa nhóm giữ nguyên.");
    });

    support.textContent = "Demo đã khởi tạo. Không có thao tác mạng hoặc lưu trữ.";
    lab.hidden = false;
  })();
  </script>
</body>
</html>
```

### 6.2. Vì sao demo có hai đường xem dữ liệu?

`new FormData(form)` thu thập dữ liệu hiện tại của các control đủ điều kiện; nó không phải lệnh “chạy mọi quy tắc kiểm tra rồi mới cho tạo object”. Mục có tên, trạng thái disabled và giá trị đóng góp ảnh hưởng đến kết quả. [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData)

Do đó, với mức rỗng và bắt buộc:

- Đường có `reportValidity()` dừng trước khi tạo bản chụp.
- Đường thô vẫn có thể hiển thị một cặp `studyLevel` / chuỗi rỗng.
- Sự khác nhau này là chủ đích giảng dạy, không phải bằng chứng một trong hai nút bị hỏng.

Không dùng `FormData` làm thước đo validity. Cũng không coi “không có mục dữ liệu” là “không có giá trị trong component”: một component đang disabled có thể vẫn giữ lựa chọn.

### 6.3. Vì sao chọn select gốc trong shadow root?

Một phần tử tương tác tự viết từ các `div` sẽ kéo thêm công việc bàn phím, trạng thái lựa chọn và ngữ nghĩa. Bài chọn select gốc để không biến bài về biểu mẫu thành bài xây widget.

Host không được gán thêm `role="combobox"` và `tabindex="0"` trong demo. Điều khiển được người dùng thao tác là select bên trong; tránh tạo thêm một điểm Tab và hai lớp vai trò tương tác cạnh tranh. Nhãn, mô tả và lỗi thuộc cùng root với select. Getter `labels` của host vẫn được bọc để minh họa API; nó không biến nhãn trong shadow root thành label của host.

Đây là một lựa chọn kiến trúc cụ thể, chưa phải một chứng nhận khả năng tiếp cận. Cần kiểm tra cây accessibility, thao tác select và cách đọc lỗi trên các tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu.

### 6.4. Vì sao không thêm input ẩn làm cầu nối thứ hai?

Bài chỉ để host đóng góp dữ liệu qua internals. Select bên trong không có name và không phải một trường light DOM riêng trong form ngoài. Nếu thêm một input ẩn cùng tên rồi vẫn gọi `setFormValue()`, có thể tạo hai mục dữ liệu cho một lựa chọn.

Trong kế hoạch fallback thực tế, hãy chọn rõ nhánh hoạt động:

- Nhánh HTML gốc: một control gốc có name, label và constraint riêng.
- Nhánh custom element: host chịu trách nhiệm dữ liệu.
- Chỉ mở một nhánh đóng góp dữ liệu tại một thời điểm.

Demo hiện dừng có giải thích nếu thiếu API, không cài một bản mô phỏng vòng đời biểu mẫu và không gọi nó là tương đương native.

### 6.5. Các bất biến giúp đọc mã

| Bất biến | Nơi duy trì |
| --- | --- |
| Giá trị hiện tại luôn thuộc tập bốn chuỗi | Setter, handler select, restore guard, chuẩn hóa mặc định |
| Setter công khai không âm thầm nhận giá trị lạ | Kiểm tra trước mọi thay đổi |
| Giao diện và internals cùng đọc `_value` | `_sync()` |
| Reset không giữ cờ dirty | `formResetCallback()` |
| Khóa UI không xóa lựa chọn | `formDisabledCallback()` và state |
| Một thay đổi chọn của người dùng phát một change trên host | Listener select dừng sự kiện bên trong rồi phát sự kiện theo hợp đồng |
| Đặt bằng mã không giả sự kiện người dùng | Setter không dispatch |
| Bản chụp cũ không được trình bày như dữ liệu mới | `clearSnapshot()` sau các thao tác trong trang |

Tên getter `disabled` ở đây phản ánh **thuộc tính trên host**, không phản ánh mọi nguyên nhân vô hiệu hóa. Bản chụp có cả `hostDisabledAttribute` và `effectiveDisabled` để quan sát riêng hai câu hỏi. Khi khóa fieldset, hai giá trị này có thể khác nhau.

### 6.6. Ngoại lệ thuộc hợp đồng, không được giấu đi

- **Thuộc tính value lạ:** `defaultValue` xem là chuỗi rỗng. Nếu required, nó không tạo được một lựa chọn hợp lệ. Đây là chính sách của component, không phải quy tắc chung mọi FACE phải áp dụng.
- **Property value lạ:** setter ném TypeError trước khi đổi trạng thái. Giá trị trước đó được giữ nguyên.
- **Đổi mặc định sau khi đã chọn:** cập nhật defaultValue không ghi đè giá trị hiện tại khi dirty; reset mới dùng mặc định mới.
- **Disable khi đang rỗng:** dấu hiệu lỗi nhìn thấy được giấu, lựa chọn vẫn rỗng. Cờ missing có thể còn phản ánh quy tắc, trong khi `willValidate` cho biết phần tử có đang là ứng viên kiểm tra không.
- **Mở lại:** phải tính lại dữ liệu và khả năng tương tác; không dùng bản chụp từ lúc bị khóa.
- **Restore có state lạ:** callback bỏ qua, không ép một object bất kỳ thành chuỗi và không dựng lại giao diện từ dữ liệu không nhận diện.
- **Gán property trước khi định nghĩa:** không nằm trong hợp đồng demo. Ứng dụng phải chờ định nghĩa trước khi dùng setter; nếu cần nâng cấp property gán sớm, thiết kế cơ chế đó riêng.
- **Trang ngoài sửa shadow DOM:** không được hỗ trợ. Muốn mở API cấu hình thì bổ sung property/attribute và quy tắc đồng bộ, không chỉ hướng dẫn người dùng chọc vào node nội bộ.

## 7. Đọc đúng quan hệ với form và trạng thái disabled

`internals.form`, `validity`, `validationMessage`, `willValidate` và `labels` là các đầu mối quan sát do API cung cấp. Chúng không tự tạo các getter trùng tên trên class; ví dụ đã bọc những gì muốn công khai. [MDN: ElementInternals](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals)

Không giữ `this._form = this.closest("form")` làm nguồn sự thật lâu dài. Cách này dễ sai khi phần tử được chuyển hoặc liên kết bằng thuộc tính `form`. Trong bài, getter đọc internals mỗi lần; callback association không gắn một listener mới vào form cũ.

Đối với fieldset bị disabled, phải xem quy tắc HTML, gồm ngoại lệ vùng legend đầu tiên; không diễn giải rằng mọi hậu duệ của fieldset luôn có cùng trạng thái trong mọi vị trí. Phòng thực hành đặt host sau legend và giữ nút mở khóa bên ngoài vùng bị khóa. [WHATWG: The fieldset element](https://html.spec.whatwg.org/multipage/form-elements.html#the-fieldset-element)

Thử một chuỗi để tách trạng thái:

1. Chọn `challenge`.
2. Khóa nhóm và xem dữ liệu thô.
3. Quan sát UI bị vô hiệu hóa nhưng currentValue vẫn là `challenge`; entries không có mức học.
4. Mở nhóm và tạo bản chụp mới.
5. Giá trị mức học xuất hiện trở lại, không cần chọn lại.

Nếu bước 4 bị mất lựa chọn, hãy kiểm tra xem mã disable có nhầm thành mã reset hoặc có xóa `_value` không.

## 8. Phục hồi không phải tự lưu trạng thái

Đối số state của `setFormValue()` là thông tin cho cơ chế phục hồi của trình duyệt, không phải lệnh ghi cơ sở dữ liệu, localStorage hay đồng bộ tài khoản. Demo không thêm bất kỳ kho lưu nào.

Ta chọn state cũng là mã mức học vì giao diện chỉ có một lựa chọn. Nếu sau này có nhiều chế độ nhập cho cùng một giá trị, cần một định dạng state có phiên bản và bộ giải mã rõ ràng. Không tự nhét thông tin nhạy cảm vào state chỉ vì nghĩ nó “không được gửi”.

Kế hoạch thử restore phải ghi rõ cơ chế gây phục hồi, phiên bản trình duyệt và kết quả. Gọi thẳng `formStateRestoreCallback("practice", "restore")` trong một kiểm thử chỉ chứng minh nhánh xử lý hàm chấp nhận dữ liệu đó; nó không chứng minh trình duyệt sẽ phục hồi phiên thật.

Demo cũng không mô phỏng autofill bằng cách phát một sự kiện có tên giống trình duyệt. Mỗi khẳng định phải đi cùng loại bằng chứng thật sự đã thu được.

## 9. Kiểm tra theo từng lớp, không nhập chung một chữ PASS

### 9.1. Kiểm tra thuần và kiểm tra logic có kiểm soát

Có thể kiểm tra setter, dirty/default/reset, bộ lọc restore và đối số gọi internals bằng mock. Với loại kiểm tra này, những thứ như “trình duyệt tự đưa host vào form.elements” chưa hề được thực hiện.

Các kết quả có thể kỳ vọng ở lớp logic:

- Setter nhận `"practice"` rồi trả lại cùng chuỗi.
- Setter từ chối `"unknown"` và giữ giá trị trước.
- Đổi mặc định không ghi đè giá trị dirty.
- Reset dùng mặc định mới và xóa dirty.
- Disabled giữ state nhưng cung cấp giá trị thu thập null.
- Restore không nhận object, mã lạ hoặc mode lạ.
- `_sync()` xóa validity khi lựa chọn đã có giá trị.
- Setter không phát change thay người dùng.

### 9.2. Ma trận phải chạy trong trình duyệt thật

Bảng dưới là **kế hoạch kiểm tra**, không phải kết quả đã chạy:

| Ca | Hành động | Điều cần quan sát |
| --- | --- | --- |
| Khởi tạo | Mở trang, xem bản chụp | Giá trị foundation và một mục studyLevel |
| Rỗng bắt buộc | Chọn Chưa chọn, dùng nút có kiểm tra | Không tạo bản chụp qua đường hợp lệ; có lỗi để sửa |
| Thu thập thô | Giữ rỗng, dùng nút thô | Có thể thấy chuỗi rỗng mà không được kết luận hợp lệ |
| Chọn hợp lệ | Chọn Thử thách rồi xem | Giá trị UI, getter và dữ liệu cùng là challenge |
| Setter | Bấm Đặt bằng mã | UI và dữ liệu thành practice, không giả change |
| Reset | Đổi lựa chọn rồi reset | Quay về foundation |
| Khóa tổ tiên | Chọn hợp lệ rồi khóa nhóm | Select disabled, host effectiveDisabled đúng, dữ liệu không có mức |
| Mở lại | Mở nhóm, tạo bản chụp mới | Giá trị đã giữ xuất hiện trở lại |
| Mặc định mới | Sau khi dirty, đặt defaultValue bằng DevTools rồi reset | Không ghi đè ngay; reset mới dùng mặc định mới |
| Không có name | Trên bản sao, bỏ name rồi xem | Không có mục chuỗi tương ứng với host |
| Reconnect | Trên bản sao, tháo rồi gắn lại host | Không tạo thêm listener; không mất currentValue dirty |
| Liên kết form | Trên lab mở rộng có hai form, đổi form owner | Getter form và dữ liệu của từng form khớp association |

Ở ca rỗng, quan sát riêng câu lỗi trong trang, vị trí focus, UI validation của trình duyệt và cây accessibility. Không mặc định một bong bóng validation sẽ có cùng cách hiển thị ở mọi tổ hợp.

### 9.3. Bàn phím và công nghệ hỗ trợ

Dùng bàn phím thuần để tới select, đổi lựa chọn, tới nút kiểm tra, reset và khóa/mở. Ghi nhận thứ tự Tab, focus nhìn thấy, trạng thái disabled và đường quay lại sau lỗi.

Sau đó dùng tổ hợp trình duyệt/trình đọc màn hình mục tiêu để kiểm tra:

- Select có tên “Mức luyện tập” rõ ràng không?
- Trạng thái bắt buộc và lựa chọn được truyền đạt thế nào?
- Sau lần kiểm tra thiếu lựa chọn, câu lỗi có thể tìm và hiểu được không?
- Host và select có tạo ra trải nghiệm lặp hoặc khó hiểu không?
- Khóa nhóm có được nhận diện, và người dùng còn tìm được nút mở lại không?

Một kiểm thử DOM không thay cho các quan sát này. Không gán chứng nhận WCAG chỉ từ việc syntax, mock hoặc một đường thao tác thành công.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả dễ thấy | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Chỉ viết value getter | UI đúng nhưng dữ liệu biểu mẫu cũ hoặc thiếu | Cập nhật internals trong đường đồng bộ |
| Quên formAssociated | Có class nhưng không có tích hợp FACE như mong muốn | Khai báo trước define, đọc lỗi API cụ thể |
| Gọi attachInternals trong connectedCallback mỗi lần | Lỗi khi kết nối lại | Gắn một lần trong constructor |
| Đổi attribute value theo mọi thao tác | Reset thành lựa chọn cuối cùng | Tách current/default và dirty |
| Chỉ nhìn host.hasAttribute("disabled") | Khóa fieldset không khóa UI | Dùng trạng thái hiệu lực từ callback |
| Xóa value khi disable | Mở lại mất dữ liệu người dùng | Giữ currentValue, chỉ đổi tương tác và phần đóng góp |
| Chỉ đặt aria-invalid | Biểu mẫu không có validity tương ứng | Đồng bộ cả API validity và thông báo |
| Truyền lỗi không có message | API báo lỗi, đồng bộ bị dở | Cờ lỗi đi cùng câu hướng dẫn không rỗng |
| Dùng anchor ngoài component | Lỗi API hoặc chỉ dẫn sai vị trí | Chọn phần tử nội bộ phù hợp |
| Coi new FormData là validation | Dữ liệu rỗng vẫn được trình bày như đã qua kiểm tra | Tách đường kiểm tra và thu thập |
| Thêm input ẩn cùng tên | Một lựa chọn thành nhiều mục dữ liệu | Chỉ một cơ chế chịu trách nhiệm đóng góp |
| Dùng mock callback làm bằng chứng native | Báo cáo quá mức đã kiểm tra | Ghi riêng unit/mock, browser và AT |

Kiểm tra phía client là hỗ trợ trải nghiệm. Ở ứng dụng có máy chủ, việc chấp nhận dữ liệu và quy tắc nghiệp vụ vẫn phải được kiểm tra tại nơi xử lý; demo ngoại tuyến không tạo một cơ chế phân quyền. [WHATWG: Constraint validation, security](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#security-forms)

Trong ứng dụng thật muốn đi theo quy trình nộp biểu mẫu, `requestSubmit()` có hành vi kiểm tra và phát submit phù hợp hơn việc gọi `submit()` trực tiếp. Phòng thực hành không sử dụng cả hai vì mục tiêu chỉ là quan sát cục bộ. [MDN: requestSubmit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao độc lập của phòng thực hành với mặc định foundation, required có mặt và nhóm đang mở, trừ khi đề nêu khác. Chỉ dùng dữ liệu hư cấu, không bổ sung gửi mạng. Khi cần chạy lệnh ở Console sau khi trang khởi tạo, lấy host bằng document.getElementById("level") và form bằng document.getElementById("practice-form"); biến control/form bên trong IIFE của demo không phải biến toàn cục.

### Bài 1. Lập bảng chuyển trạng thái

Với chuỗi khởi tạo → người dùng chọn challenge → khóa nhóm → mở nhóm → reset, lập năm dòng có currentValue, defaultValue, dirty dự kiến, trạng thái disabled hiệu lực và entries kỳ vọng. Bấm nút thu thập thô để đối chiếu ở mỗi mốc; sau khi mở lại, thử thêm nút có kiểm tra. Nêu rõ bảng dirty là suy luận theo hợp đồng, không phải field công khai trong bản chụp. Đầu ra gồm bảng, loại đường thu thập đã dùng và phần chưa quan sát nếu chưa có browser.

### Bài 2. Đổi mặc định mà không ghi đè lựa chọn

Nhánh A: từ trang mới, chọn challenge rồi đặt defaultValue của host thành practice bằng API công khai; ghi currentValue và defaultValue trước/sau reset. Nhánh B: từ trang mới khác, chưa đổi lựa chọn, đặt defaultValue thành practice rồi xem hai giá trị. Yêu cầu giải thích vì sao hai nhánh khác nhau; không sửa trực tiếp _dirty và không yêu cầu property value phản chiếu ngược vào attribute.

### Bài 3. Tách tùy chọn khỏi chính sách đóng góp

Trên một bản mới, bỏ required bằng property công khai, đặt value thành chuỗi rỗng rồi dùng nút có kiểm tra. Ghi currentValue, cờ valueMissing và entries kỳ vọng. Đầu ra phải giải thích vì sao không còn lỗi missing nhưng cặp tên/chuỗi rỗng vẫn tồn tại, và điều gì cần thiết kế lại nếu sản phẩm muốn bỏ mục khi chưa chọn.

### Bài 4. Từ chối sai kiểu theo kiểu nguyên tử

Trên trang mới, đặt value thành practice, giữ mặc định foundation. Đăng ký một bộ đếm change trên host rồi thử gán lần lượt chuỗi unknown và một object bằng try/catch. Đầu ra gồm loại lỗi mỗi lần, value/defaultValue sau mỗi lần, số change do hai lần gán sai và giải thích vì sao không cần sửa UI để quay về trạng thái cũ. Không gọi handler sự kiện riêng để giả một thao tác người dùng.

### Bài 5. Viết báo cáo đúng bằng chứng

Chọn ít nhất bốn ca: rỗng bắt buộc, fieldset disabled, reset sau đổi mặc định và restore có state ngoài hợp đồng. Với mỗi ca, ghi tiền điều kiện, thao tác, kỳ vọng, loại bằng chứng, quan sát và phần chưa chạy. Tách một kiểm thử gọi callback có kiểm soát khỏi một lần trình duyệt tự phục hồi phiên. Đầu ra là mẫu báo cáo có kết luận giới hạn; không tự điền PASS cho browser, focus hay AT chưa quan sát.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Mốc | currentValue | defaultValue | dirty dự kiến | disabled hiệu lực | entries kỳ vọng khi thu thập thô |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo | foundation | foundation | false | false | Một cặp studyLevel/foundation |
| Chọn challenge | challenge | foundation | true | false | Một cặp studyLevel/challenge |
| Khóa nhóm | challenge | foundation | true | true | Không có mục studyLevel |
| Mở nhóm | challenge | foundation | true | false | Một cặp studyLevel/challenge |
| Reset | foundation | foundation | false | false | Một cặp studyLevel/foundation |

Dirty được suy từ các đường cập nhật trong class; API chụp của lab không xuất nó. Khóa chỉ đổi tương tác và phần đóng góp, không đi qua reset. Các giá trị không rỗng ở nhánh mở đều qua được quy tắc required của demo; bản chụp qua nút thô vẫn không tự mang bằng chứng đã chạy validation. Sau mỗi thay đổi, tạo bản chụp mới thay vì dùng dữ liệu cũ trên màn hình.

### Bài 2

Nhánh A: trước reset, currentValue là challenge và defaultValue là practice; sau reset cả hai là practice. Setter value hoặc thao tác chọn đã đặt dirty, nên attributeChangedCallback không lấy mặc định mới ghi lên _value. Reset xóa dirty rồi nhận defaultValue hiện hành.

Nhánh B: khi chưa dirty, đổi defaultValue làm attribute value đổi; callback nhận practice làm currentValue ngay, nên cả hai là practice. Đây là chính sách của lab, không phải hành vi tự động được ElementInternals viết thay. Hai nhánh phải bắt đầu từ hai trang mới hoặc được reset đúng tiền điều kiện.

### Bài 3

CurrentValue là chuỗi rỗng, valueMissing là false và entries vẫn có một cặp studyLevel/chuỗi rỗng khi host có name và không disabled. _sync tính missing theo required, nhưng vẫn truyền chuỗi vào setFormValue cho phần tử đang hoạt động. Nếu muốn bỏ mục khi rỗng, phải công bố chính sách đóng góp null riêng, rồi thử lại reset, restore, required và trường hợp mở/khóa; không coi bỏ required là đã đổi chính sách ấy.

### Bài 4

Cả hai lần phải là TypeError theo setter của class; sau mỗi lần value vẫn practice và defaultValue vẫn foundation. Bộ đếm change do hai lần gán sai là 0, vì kiểm tra kiểu/tập giá trị đứng trước mọi ghi trạng thái và setter không dispatch. Có thể dùng đoạn sau trong Console sau khi trang đã khởi tạo:

```js
const control = document.getElementById("level");
control.value = "practice";
let changes = 0;
const countChange = () => { changes += 1; };
control.addEventListener("change", countChange);
const before = { value: control.value, defaultValue: control.defaultValue };
for (const candidate of ["unknown", { level: "practice" }]) {
  let typeErrorSeen = false;
  try { control.value = candidate; }
  catch (error) {
    if (!(error instanceof TypeError)) throw error;
    typeErrorSeen = true;
  }
  console.assert(typeErrorSeen, "Setter phải từ chối dữ liệu.");
  console.assert(control.value === before.value, "Không đổi value sau lỗi.");
  console.assert(control.defaultValue === before.defaultValue, "Không đổi mặc định.");
}
console.assert(changes === 0, "Không có change giả.");
control.removeEventListener("change", countChange);
```

Đoạn này kiểm tra hợp đồng setter và sự kiện trên bản trang đang chạy, không chứng minh form association hay bàn phím native. Trong mock, phải ghi rõ đó là đối tượng mô phỏng; không dùng câu console.assert không báo lỗi để suy ra công nghệ hỗ trợ đã đọc đúng.

### Bài 5

Một mẫu khởi đầu hợp lệ có thể là:

| Ca | Tiền điều kiện và thao tác | Kỳ vọng | Bằng chứng/quan sát ban đầu |
| --- | --- | --- | --- |
| Required rỗng | Trang mới; chọn rỗng; bấm nút có kiểm tra | Không tạo bản chụp qua đường hợp lệ; có lỗi hướng dẫn | NOT_RUN cho browser, focus và AT đến khi chạy thật |
| Fieldset khóa | Chọn challenge; khóa; xem thô | Giữ value; không có mục studyLevel; select bị disabled | NOT_RUN cho native disabled/thu thập đến khi quan sát |
| Reset | Chọn challenge; đổi defaultValue sang practice; reset | Current/default thành practice | Có thể kiểm tra logic bằng mock; ghi riêng kết quả browser |
| Restore lạ | Kiểm thử có kiểm soát với object hoặc mode lạ | Callback giữ nguyên trạng thái | Chỉ kết luận về guard; native restore vẫn NOT_RUN |

Báo cáo thực tế thêm phiên bản trình duyệt/hệ điều hành/AT, mã bản nội dung, ngày chạy và quan sát thật. Nếu chỉ test mock thì kết luận “logic nhận/từ chối đầu vào trong harness đạt các ca đã chạy”; không kết luận “trình duyệt phục hồi phiên đúng” hoặc “đạt WCAG”. Một mẫu với NOT_RUN trung thực có giá trị hơn các ô PASS không có bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Khai báo formAssociated và một getter value có tự tạo mọi hành vi của HTMLInputElement không? Thành phần nào vẫn do tác giả viết?
2. Trong setFormValue, null khác chuỗi rỗng ở điểm nào? Quy tắc required nằm ở đâu trong demo?
3. Vì sao form.reportValidity và new FormData(form) là hai thao tác cần phân biệt?
4. Getter disabled trên host có đủ để biết fieldset đã vô hiệu hóa UI bên trong chưa? Vì sao không nên xóa _value khi khóa?
5. Vì sao state phục hồi không phải một kho lưu do ứng dụng kiểm soát, và gọi thẳng callback restore chỉ cho bằng chứng hạn chế?
6. Validation anchor có thay cho tên truy cập và liên kết câu lỗi được không? Chọn select gốc trong shadow root đã đủ để khẳng định trải nghiệm AT đúng chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Form association cho phép dùng cầu nối nền tảng; tác giả vẫn thiết kế UI, API giá trị, tính validity và xử lý reset/disabled/restore. Getter đơn lẻ không cập nhật submission value.
2. Null làm phần tử không đóng góp dữ liệu; chuỗi rỗng vẫn là dữ liệu chuỗi trong hợp đồng lab. Required được _sync diễn giải thành valueMissing và message; có/không đóng góp không phải cùng câu hỏi với hợp lệ.
3. ReportValidity yêu cầu kiểm tra và báo cáo ràng buộc; FormData tạo danh sách mục từ các control đủ điều kiện, không tự biến danh sách ấy thành dữ liệu đã kiểm tra. Lab giữ hai nút riêng để người học nhìn thấy ranh giới đó.
4. Không. Getter của class chỉ phản ánh attribute trên host; trạng thái hiệu lực còn có thể đến từ fieldset và được callback disabled chuyển cho select. Giữ _value giúp mở khóa quay lại công việc đang làm, còn reset là thao tác riêng có chủ đích.
5. State là dữ liệu gửi cho cơ chế phục hồi của user agent, không phải cam kết tự ghi DB hay storage. Gọi callback trực tiếp chỉ kiểm tra cách hàm tiếp nhận đối số; nó không chạy quá trình điều hướng/restore native của trình duyệt.
6. Không. Anchor gợi vị trí báo lỗi cho validation; label và mô tả hỗ trợ vẫn phải liên kết với đúng control. Select gốc giảm phần việc widget tự viết nhưng còn phải kiểm tra bàn phím, cây accessibility và cách AT tiếp nhận lỗi trên tổ hợp mục tiêu.

</details>

## Checklist trước khi xuất bản

- [ ] Class khai báo formAssociated trước khi define; mỗi instance chỉ attachInternals một lần.
- [ ] Hợp đồng phân biệt currentValue, defaultValue, submission value và state bằng các ca cụ thể.
- [ ] Mọi đường thay đổi trạng thái dùng cùng cơ chế đồng bộ UI, setFormValue và setValidity.
- [ ] Setter từ chối giá trị ngoài tập cho phép trước mọi thay đổi; gán bằng mã không giả change người dùng.
- [ ] Required rỗng tạo cờ lỗi cùng message không rỗng; chọn hợp lệ xóa validity đúng lúc.
- [ ] Validation anchor thuộc phạm vi hợp lệ của host, còn label/hint/error liên kết riêng với select.
- [ ] Fieldset disabled được phản ánh vào select nhưng không xóa lựa chọn; nút mở khóa vẫn dùng được.
- [ ] Đổi mặc định khi dirty không ghi đè lựa chọn, và reset nhận mặc định mới rồi xóa dirty.
- [ ] Restore chỉ nhận kiểu, mã và mode đã công bố; không đưa dữ liệu nhạy cảm vào state.
- [ ] Chỉ một nhánh đóng góp dữ liệu; không có input ẩn cùng tên làm nhân đôi mục.
- [ ] Thiếu API hoặc trùng tên đăng ký được báo rõ; không trình bày demo bị dừng như đã chạy thành công.
- [ ] Báo cáo ghi riêng syntax/mock, native form/keyboard, AT và các ca chưa chạy; không suy ra conformance từ mock.

## 10. Điểm cần mang theo

Form-associated custom element chỉ đáng tin khi UI, giá trị hiện tại, giá trị đóng góp, validity và vòng đời reset/disabled cùng tuân theo một hợp đồng. ElementInternals cung cấp cầu nối; phần tử của bạn vẫn phải quyết định cách nối các trạng thái đó.

Đi từ điều khiển HTML gốc, chỉ thêm mức tùy biến thật sự cần. Khi buộc phải dùng FACE, thiết kế rõ current/default/state, có một đường đồng bộ, thử cả thao tác bằng mã lẫn thao tác người dùng và báo cáo đúng lớp bằng chứng. Một bản chụp dữ liệu đúng là một dấu hiệu tốt, chưa phải toàn bộ trải nghiệm biểu mẫu đã đúng.

## Tài liệu tham khảo

- [WHATWG HTML: Custom elements và ElementInternals](https://html.spec.whatwg.org/multipage/custom-elements.html#the-elementinternals-interface): quy tắc nền tảng cho form-associated element, callback và anchor.
- [MDN: attachInternals](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/attachInternals): vòng đời đối tượng internals và lỗi sử dụng.
- [MDN: setFormValue](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/setFormValue): dữ liệu thu thập và state phục hồi.
- [MDN: setValidity](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/setValidity): cập nhật cờ hợp lệ, message và anchor.
- [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): tạo bản chụp dữ liệu biểu mẫu.
- [WAI Forms Tutorial: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/): gắn nhãn đúng cho điều khiển người dùng thao tác.
- [WHATWG: The fieldset element](https://html.spec.whatwg.org/multipage/form-elements.html#the-fieldset-element): quy tắc vô hiệu hóa nhóm, gồm ngoại lệ legend.
