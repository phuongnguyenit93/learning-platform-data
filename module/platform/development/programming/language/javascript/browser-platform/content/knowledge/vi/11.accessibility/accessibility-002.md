# Quản lý accessible name, label và mô tả hỗ trợ

> **Trọng tâm bài học:** Chọn nguồn tên truy cập phù hợp với chữ nhìn thấy, rồi liên kết hướng dẫn và lỗi bằng các quan hệ có thể kiểm tra. **Nguyên tắc cốt lõi:** Ưu tiên HTML gốc và giữ tên nhận diện ổn định; khi JavaScript đổi trạng thái, cập nhật đồng bộ lỗi, trạng thái invalid và mô tả, không dùng thêm ARIA để che một liên kết sai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nhãn nhìn thấy, accessible name, accessible description và giá trị hiện tại.
- Gắn nhãn cho control HTML bằng cơ chế gốc trước khi cân nhắc ARIA.
- Dùng `aria-labelledby` để đặt tên theo văn bản có sẵn, và `aria-describedby` để liên kết thông tin bổ sung.
- Giữ tên ngắn, khớp giao diện và không bị ghi đè ngoài ý muốn.
- Cập nhật quan hệ mô tả khi có lỗi, khi lỗi được sửa và khi biểu mẫu được làm lại.
- Tách kết quả kiểm tra DOM khỏi bằng chứng kiểm thử trình duyệt và công nghệ hỗ trợ.

## 1. Bối cảnh và kiến thức chuẩn bị

Một ô nhập có chữ “JS-101” bên trong chưa chắc có tên truy cập. Một nút nhìn thấy chữ “Tạo bản tóm tắt” vẫn có thể bị lập trình thành tên hoàn toàn khác. Khi giao diện thay đổi bằng JavaScript, cả nội dung nhìn thấy và các quan hệ ngữ nghĩa phải tiếp tục mô tả đúng điều người dùng đang thao tác.

Trong bài này, ta xây dựng một biểu mẫu luyện tập chạy hoàn toàn trong trình duyệt. Trọng tâm không phải thêm nhiều ARIA, mà là chọn đúng nguồn tên, liên kết đúng hướng dẫn và cập nhật lỗi mà không làm mất nhãn.

Bạn cần biết HTML biểu mẫu cơ bản, `id`, `querySelector`, `textContent` và sự kiện `submit`/`input`. Không cần framework, máy chủ hay API ngoài.

## 2. Bốn loại thông tin không được đánh đồng

Xét một ô nhập mã bài học:

| Thành phần | Câu hỏi nó trả lời | Nội dung trong ví dụ |
| --- | --- | --- |
| Nhãn nhìn thấy | Người nhìn giao diện biết ô này dùng làm gì? | Mã bài học (bắt buộc) |
| Accessible name, tên truy cập | Control này được nhận diện bằng tên nào qua giao diện truy cập? | Dự kiến lấy từ nhãn trên |
| Accessible description, mô tả truy cập | Có hướng dẫn bổ sung nào cần liên kết với control? | Quy tắc nhập mã và ví dụ JS-101 |
| Giá trị | Người dùng đang nhập/chọn gì? | JS-101 |

Tên dùng để nhận diện; mô tả cung cấp thêm ngữ cảnh. Vai trò như textbox hoặc button và trạng thái như required/invalid là các thông tin khác nữa. Không cần nhồi tất cả vào một tên dài. Cách trình bày bằng giọng nói phụ thuộc công nghệ hỗ trợ và thiết lập của người dùng; mô tả có thể không tự được đọc trong mọi cấu hình. Xem [WAI APG: Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/).

Một mô hình để thiết kế, không phải thuật toán mô phỏng trình duyệt:

```text
Văn bản nhận diện  ── label / nội dung nút / labelledby ──> tên
Hướng dẫn, lỗi    ── describedby ────────────────────────> mô tả
Dữ liệu hiện tại ── value / checked / lựa chọn ─────────> giá trị
Ngữ nghĩa HTML   ── input / button / required ──────────> vai trò, trạng thái
```

`id="lesson-code"` là định danh DOM. `name="lessonCode"` là tên trường khi thu thập dữ liệu biểu mẫu. Cả hai không tự trở thành accessible name chỉ vì có chữ “name”.

## 3. Chọn nguồn tên: đi từ HTML gốc

### 3.1. Dùng label cho control có thể gắn nhãn

```html
<label for="lesson-code">Mã bài học</label>
<input id="lesson-code" name="lessonCode" type="text">
```

`for` trỏ đến `id`, không phải thuộc tính `name`. Đích phải là phần tử labelable trong cùng cây. Cũng có thể đặt control bên trong `label`:

```html
<label>
  <input type="checkbox" name="showHints">
  Hiện gợi ý khi luyện tập
</label>
```

HTML định nghĩa cả hai cách liên kết này. `label` không phải cách đặt tên tùy ý cho mọi `div` hay vùng trang. Tránh đặt liên kết/nút trợ giúp bên trong nhãn vì chúng có hành vi tương tác riêng; đặt chúng cạnh nhãn hoặc trong phần hướng dẫn. Căn cứ: [HTML Standard: label](https://html.spec.whatwg.org/multipage/forms.html#the-label-element).

Trong giao diện sinh bằng JavaScript, nên dùng `id` riêng cho từng instance, ví dụ `draft-a-code` và `draft-b-code`. Sao chép cả hàng mà giữ nguyên `id` làm quan hệ nhãn không còn đáng tin cậy. Đặt nhãn sát control về mặt thị giác và liên kết bằng markup, không chỉ bằng vị trí. [WAI: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/) trình bày các mẫu này.

### 3.2. Nút thường lấy tên từ chính nội dung nút

```html
<button type="button">
  <span aria-hidden="true">✓</span>
  Tạo bản tóm tắt
</button>
```

Biểu tượng trang trí không cần trở thành một phần tên; chữ nhìn thấy đã diễn đạt hành động. Không thêm `aria-label="Xác nhận thông tin"` vào nút trên: bạn sẽ tạo hai cách gọi không khớp nhau.

Nếu thiết kế chỉ có biểu tượng, control vẫn cần tên. Ví dụ dưới chỉ minh họa cách đặt tên, chưa triển khai hành động đóng:

```html
<button type="button" aria-label="Đóng trợ giúp">
  <span aria-hidden="true">×</span>
</button>
```

`aria-label` không tạo ra nhãn nhìn thấy. Nếu có thể, giữ cả chữ “Đóng trợ giúp” trên giao diện. Theo [WCAG 2.2, Label in Name](https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html), khi control có nhãn chữ nhìn thấy, tên phải chứa chữ của nhãn đó. Đặt chữ nhìn thấy ở đầu tên là cách dễ dự đoán. Điều này đặc biệt hữu ích khi người dùng ra lệnh bằng giọng nói.

### 3.3. Khi cần ghép tên từ văn bản có sẵn

Giả sử hai thẻ bài đều có nút “Mở bài”. Muốn tên phân biệt rõ mà không sao chép tiêu đề vào `aria-label`:

```html
<article>
  <h2 id="dom-heading">Thực hành DOM</h2>
  <button type="button" aria-labelledby="dom-open dom-heading">
    <span id="dom-open">Mở bài</span>
  </button>
</article>

<article>
  <h2 id="events-heading">Thực hành sự kiện</h2>
  <button type="button" aria-labelledby="events-open events-heading">
    <span id="events-open">Mở bài</span>
  </button>
</article>
```

Với các nút và đích văn bản đơn giản này, tên dự kiến lần lượt là “Mở bài Thực hành DOM” và “Mở bài Thực hành sự kiện”. Thứ tự token ID trong `aria-labelledby` quyết định thứ tự ghép. Đây là hai mẫu quan hệ ngữ nghĩa; bạn vẫn phải viết hành vi mở bài trong ứng dụng thật.

Trên control cho phép đặt tên, một `aria-labelledby` hợp lệ thường được xét trước `aria-label` và nguồn tên HTML thông thường. Không coi `aria-label` là “phần bổ sung” được tự động cộng sau nhãn. Thuật toán còn xét role, nguồn văn bản, nội dung ẩn và trường hợp tham chiếu đặc biệt. Không phải role nào cũng cho phép đặt tên. [Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/) là tài liệu thuật toán; tại thời điểm đối chiếu tài liệu này là Working Draft, không nên gọi là Recommendation. Bài này tránh các trường hợp chuỗi tham chiếu phức tạp.

## 4. Đưa hướng dẫn vào mô tả, không kéo dài tên

```html
<label for="practice-code">Mã bài học</label>
<input id="practice-code" type="text"
       aria-describedby="practice-code-help">
<p id="practice-code-help">
  Nhập hai chữ cái in hoa, dấu gạch nối và ba chữ số. Ví dụ: JS-101.
</p>
```

Ở đây, tên vẫn là “Mã bài học”; hướng dẫn được liên kết thành mô tả. Nếu có hai đoạn hướng dẫn liên quan, dùng danh sách ID cách nhau bằng khoảng trắng. Không thêm dấu `#` trước ID.

`aria-describedby` tạo quan hệ mô tả, không làm đoạn văn trở thành control và không tự tạo thông báo trực tiếp khi nội dung thay đổi. Với mô tả dài có tiêu đề, danh sách hoặc liên kết cần tương tác, để nội dung có cấu trúc dễ đọc trên trang; không trông chờ một chuỗi mô tả phẳng thay thế mọi cấu trúc. Xem [WAI-ARIA 1.2: aria-describedby](https://www.w3.org/TR/wai-aria-1.2/#aria-describedby).

Placeholder chỉ nên là ví dụ phụ, không thay nhãn hay hướng dẫn lâu dài. Chữ biến mất sau khi nhập khiến người dùng khó đối chiếu. `title` cũng không phải lựa chọn chính cho hướng dẫn cần được mọi người tìm thấy. Hãy hiển thị điều kiện quan trọng bên cạnh trường và liên kết nó khi cần. [WAI: Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/) phân biệt các kiểu hướng dẫn trong và ngoài nhãn.

## 5. Quản lý lỗi như một chuyển trạng thái

Không đổi nhãn từ “Mã bài học” thành “Sai rồi, nhập lại!”. Người dùng cần biết **đang ở trường nào** ngay cả khi trường đó có lỗi.

Trong ví dụ của bài, ta đặt ba bất biến:

1. Nhãn của ô mã không đổi khi dữ liệu sai.
2. Khi chưa có lỗi: mô tả chỉ trỏ đến hướng dẫn thường trực.
3. Khi có lỗi: hiện thông báo có cách sửa, đặt `aria-invalid="true"` và thêm ID lỗi sau ID hướng dẫn. Khi hết lỗi: bỏ token lỗi và trạng thái invalid.

```text
Ban đầu       → describedby="code-help"
Kiểm tra sai  → describedby="code-help code-error" + invalid=true
Sửa đúng      → describedby="code-help"            + bỏ invalid
Làm lại       → describedby="code-help"            + bỏ invalid
```

Sơ đồ sau mô tả luồng của ví dụ, không thay thuật toán tính tên của trình duyệt. Nhãn vẫn giữ nguyên ở mọi nhánh.

```mermaid
flowchart TD
  A["Ban đầu: chỉ liên kết hướng dẫn"] --> B["Người dùng bấm tạo"]
  B --> C["Ẩn kết quả cũ và kiểm tra mã"]
  C --> D{"Mã hợp lệ?"}
  D -->|Không| E["Hiện lỗi, đặt invalid và liên kết help cùng error"]
  E --> F["Đưa focus về ô mã"]
  D -->|Có| G["Bỏ invalid và chỉ giữ liên kết help"]
  G --> H["Hiện tóm tắt và cập nhật status"]
  F --> I["Người dùng sửa mã"]
  H --> I
  I --> J["Ẩn tóm tắt cũ, cập nhật lỗi mà không chuyển focus"]
  J --> B
  J --> K["Bấm Làm lại: xóa dữ liệu, lỗi và kết quả"]
  K --> A
```

Chỉ ẩn đoạn lỗi bằng CSS chưa đủ để bảo đảm nó không còn tham gia mô tả nếu control vẫn tham chiếu trực tiếp đến nó. Vì vậy ví dụ **gỡ tham chiếu lỗi khi không áp dụng**, thay vì dựa vào `hidden` như một cơ chế xóa mô tả. Quy tắc tính văn bản có ngoại lệ cho nội dung ẩn được tham chiếu; xem [AccName: computation](https://www.w3.org/TR/accname-1.2/#computation-steps).

Lỗi cần nói được vấn đề và cách sửa, không chỉ đổi màu viền. Trong biểu mẫu ngắn này, khi người dùng bấm kiểm tra sai, ta đưa focus về ô sai. Không đồng thời biến cùng lỗi thành `role="alert"` để tránh tự tạo nhiều kênh thông báo lặp. Với biểu mẫu dài, cần thiết kế thêm phần tổng hợp lỗi và đường quay về trường tương ứng. Đây là lựa chọn triển khai của ví dụ, không phải mẫu duy nhất. Tham khảo [WAI: User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/).

## 6. Ví dụ hoàn chỉnh: tạo bản tóm tắt luyện tập offline

### Tình huống và quy tắc

Bạn có một công cụ nhỏ lập bản nháp luyện tập. Công cụ nhận:

- Mã bài học bắt buộc, dạng hai chữ cái ASCII in hoa, dấu gạch nối và ba chữ số, ví dụ `JS-101`.
- Mức luyện tập, chọn trong ba giá trị có sẵn.
- Khoảng trắng ở hai đầu mã được bỏ qua khi kiểm tra.

Nút “Tạo bản tóm tắt” chỉ dựng văn bản trên trang. Không gửi dữ liệu, không ghi bộ nhớ trình duyệt và không gọi mạng. Dùng dữ liệu hư cấu; đây không phải hệ thống đăng ký khóa học.

Lưu toàn bộ đoạn sau thành `accessible-labels.html`, rồi mở bằng trình duyệt. JavaScript chạy một lần ở cuối trang. Nếu tắt JavaScript, có nhãn và hướng dẫn HTML, nhưng chức năng tạo tóm tắt không hoạt động; thông báo `noscript` nói rõ giới hạn đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Luyện tập tên và mô tả truy cập</title>
  <style>
    body {
      max-width: 42rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17212b;
      background: #fff;
    }
    .field { margin-block: 1.25rem; }
    label { display: block; font-weight: 700; }
    input, select, button {
      font: inherit;
      padding: .5rem;
      max-width: 100%;
      box-sizing: border-box;
    }
    input { width: 20rem; }
    .help { margin-block: .3rem; }
    .error { color: #9c1414; font-weight: 700; }
    [aria-invalid="true"] { border: 2px solid #9c1414; }
    :focus-visible { outline: 3px solid #005fcc; outline-offset: 3px; }
    button { margin: .25rem .5rem .25rem 0; cursor: pointer; }
    #preview { padding: 1rem; border: 2px solid #294967; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <main>
    <h1>Tạo bản nháp luyện tập</h1>
    <p>Chỉ trường ghi “bắt buộc” phải được điền. Không có dữ liệu nào được gửi đi.</p>
    <noscript>
      <p>Cần bật JavaScript để kiểm tra mã và tạo bản tóm tắt trong ví dụ này.</p>
    </noscript>

    <form id="draft-form" novalidate>
      <div class="field">
        <label for="lesson-code">Mã bài học (bắt buộc)</label>
        <input id="lesson-code" name="lessonCode" type="text"
               required autocomplete="off" spellcheck="false"
               aria-describedby="code-help">
        <p class="help" id="code-help">
          Nhập hai chữ cái in hoa, dấu gạch nối và ba chữ số, ví dụ JS-101.
          Khoảng trắng ở hai đầu được bỏ qua khi kiểm tra.
        </p>
        <p class="error" id="code-error" hidden></p>
      </div>

      <div class="field">
        <label for="practice-level">Mức luyện tập</label>
        <select id="practice-level" name="practiceLevel"
                aria-describedby="level-help">
          <option value="basic">Cơ bản</option>
          <option value="guided">Có hướng dẫn</option>
          <option value="independent">Tự thực hành</option>
        </select>
        <p class="help" id="level-help">
          Chọn mức bạn muốn ghi trong bản tóm tắt; mặc định là Cơ bản.
        </p>
      </div>

      <button type="submit">
        <span aria-hidden="true">✓</span>
        Tạo bản tóm tắt
      </button>
      <button id="clear-draft" type="button">Làm lại</button>
    </form>

    <p id="notice" role="status"></p>

    <section id="preview" aria-labelledby="preview-heading" hidden>
      <h2 id="preview-heading">Bản tóm tắt</h2>
      <p id="summary-text"></p>
    </section>
  </main>

  <script>
    const form = document.querySelector("#draft-form");
    const codeInput = document.querySelector("#lesson-code");
    const levelSelect = document.querySelector("#practice-level");
    const errorText = document.querySelector("#code-error");
    const clearButton = document.querySelector("#clear-draft");
    const notice = document.querySelector("#notice");
    const preview = document.querySelector("#preview");
    const summaryText = document.querySelector("#summary-text");

    let hasChecked = false;

    function getCodeError(rawValue) {
      const value = rawValue.trim();
      if (value === "") {
        return "Hãy nhập mã bài học, ví dụ JS-101.";
      }
      if (!/^[A-Z]{2}-[0-9]{3}$/u.test(value)) {
        return "Mã chưa đúng định dạng. Dùng hai chữ cái in hoa, dấu gạch nối và ba chữ số, ví dụ JS-101.";
      }
      return "";
    }

    function renderCodeState() {
      const message = hasChecked ? getCodeError(codeInput.value) : "";
      errorText.textContent = message;
      errorText.hidden = message === "";

      // Ví dụ này sở hữu toàn bộ danh sách describedby của ô mã.
      if (message !== "") {
        codeInput.setAttribute("aria-invalid", "true");
        codeInput.setAttribute("aria-describedby", "code-help code-error");
      } else {
        codeInput.removeAttribute("aria-invalid");
        codeInput.setAttribute("aria-describedby", "code-help");
      }
      return message;
    }

    function hideOldPreview() {
      preview.hidden = true;
      summaryText.textContent = "";
      notice.textContent = "";
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      hasChecked = true;
      hideOldPreview();

      if (renderCodeState() !== "") {
        codeInput.focus();
        return;
      }

      const code = codeInput.value.trim();
      codeInput.value = code;
      const levelLabel = levelSelect.selectedOptions[0].textContent.trim();
      summaryText.textContent = "Bài " + code + " · Mức: " + levelLabel + ".";
      preview.hidden = false;
      notice.textContent = "Đã tạo bản tóm tắt bên dưới. Không có dữ liệu nào được gửi đi.";
    });

    codeInput.addEventListener("input", () => {
      hideOldPreview();
      // Sau lần kiểm tra đầu, lỗi theo sát dữ liệu; không chuyển focus khi gõ.
      renderCodeState();
    });

    levelSelect.addEventListener("change", hideOldPreview);

    clearButton.addEventListener("click", () => {
      hasChecked = false;
      codeInput.value = "";
      levelSelect.value = "basic";
      hideOldPreview();
      renderCodeState();
      codeInput.focus();
    });
  </script>
</body>
</html>
```

### Đọc thiết kế ngữ nghĩa của ví dụ

| Phần tử | Nguồn tên dự kiến | Mô tả/trạng thái cần chú ý |
| --- | --- | --- |
| Ô mã | `label[for="lesson-code"]` | `code-help` luôn có; `code-error` chỉ khi sai |
| Select mức | `label[for="practice-level"]` | `level-help`; lựa chọn hiện tại là giá trị, không phải tên |
| Nút tạo | Chữ bên trong nút | Dấu ✓ trang trí được loại khỏi thông tin truy cập |
| Nút làm lại | “Làm lại” | Không cần `aria-label` trùng chữ |
| Vùng tóm tắt | Tiêu đề `preview-heading` | Vùng ẩn khi bản tóm tắt cũ không còn khớp dữ liệu |

Đây là **kỳ vọng theo markup**, chưa phải bản chụp accessibility tree hay câu đọc quan sát được từ screen reader.

### Ba quyết định thiết kế và giới hạn

1. `required` diễn tả yêu cầu nhập của HTML; chữ “bắt buộc” giúp người nhìn giao diện biết yêu cầu đó. `novalidate` tắt bước chặn submit bằng giao diện kiểm tra tương tác mặc định của form, để ví dụ tự trình bày lỗi nhất quán. Nó không xóa ý nghĩa của `required`. Ví dụ chỉ kiểm tra một định dạng học tập ở phía client, không thay kiểm tra phía server trong một ứng dụng có máy chủ.

2. `textContent` được dùng để dựng lỗi và tóm tắt. Không đưa dữ liệu người dùng vào `innerHTML`. Khi sửa mã hoặc đổi mức, bản tóm tắt cũ được ẩn ngay: không để kết quả nhìn thấy trở thành thông tin sai về dữ liệu hiện tại.

3. Thông báo thành công nằm trong vùng `role="status"` đã tồn tại sẵn. Trong ví dụ không có thao tác chuyển focus khi thành công. Việc thông báo được đọc lúc nào, có bị rút gọn hay không, vẫn cần thử bằng tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu; không suy ra điều đó chỉ từ DOM.

## 7. Dữ liệu thử và kết quả đối chiếu

Làm từng ca độc lập hoặc bấm “Làm lại” giữa các ca. Chữ in hoa/thường được coi khác nhau trong quy tắc mã.

| Ca | Thao tác | Kết quả giao diện và DOM mong đợi |
| --- | --- | --- |
| A | Để rỗng rồi bấm tạo | Hiện lỗi nhập bắt buộc; focus về ô mã; invalid=true; mô tả có cả help và error; chưa có tóm tắt |
| B | Nhập `js-101` rồi bấm tạo | Lỗi định dạng có ví dụ sửa; nhãn vẫn là Mã bài học (bắt buộc) |
| C | Nhập `JS-101`, chọn Có hướng dẫn, bấm tạo | Tóm tắt: `Bài JS-101 · Mức: Có hướng dẫn.`; bỏ invalid; mô tả chỉ còn help |
| D | Sau ca C, sửa mã thành `J` | Tóm tắt cũ biến mất; lỗi định dạng xuất hiện; không tự giật focus khỏi ô đang gõ |
| E | Từ ca D, sửa thành `AB-007` | Lỗi và invalid được gỡ; chưa tự tạo tóm tắt mới; bấm tạo mới có kết quả |
| F | Nhập `  AB-007  ` rồi bấm tạo | Sau kiểm tra, ô còn `AB-007`; tóm tắt dùng mã đã bỏ khoảng trắng hai đầu |
| G | Sau khi có lỗi hoặc tóm tắt, bấm Làm lại | Ô rỗng; mức Cơ bản; không lỗi/invalid/tóm tắt; focus về ô mã |

Các ca trên còn bắt một lỗi quản lý trạng thái thường bị bỏ sót: “sửa đúng” không có nghĩa được phép giữ tóm tắt cũ. Dữ liệu và các thông tin hỗ trợ phải cùng phản ánh một trạng thái.

## 8. Kiểm tra theo từng lớp, không đánh đồng bằng chứng

### Lớp 1: cấu trúc DOM

Sau khi mở ví dụ, có thể chạy đoạn chẩn đoán sau trong Console. Nó kiểm tra ID trùng, label bị đứt và tham chiếu ARIA không tìm thấy. Nó **không tính accessible name/description** và không đánh giá chất lượng tên.

```js
const issues = [];
const seenIds = new Set();

for (const node of document.querySelectorAll("[id]")) {
  if (seenIds.has(node.id)) issues.push("ID trùng: " + node.id);
  seenIds.add(node.id);
}

for (const label of document.querySelectorAll("label[for]")) {
  if (!label.control) issues.push("Label không có control: " + label.htmlFor);
}

for (const node of document.querySelectorAll(
  "[aria-labelledby], [aria-describedby]"
)) {
  for (const attr of ["aria-labelledby", "aria-describedby"]) {
    const tokens = (node.getAttribute(attr) || "").trim().split(/\s+/u).filter(Boolean);
    for (const id of tokens) {
      if (!document.getElementById(id)) {
        issues.push(attr + " tham chiếu thiếu: " + id);
      }
    }
  }
}

console.table(issues.map((message) => ({ message })));
console.log(issues.length === 0 ? "Không phát hiện lỗi cấu trúc đã kiểm tra." : "Cần sửa.");
```

Chạy lại sau khi hiện lỗi và sau khi làm lại. Kiểm tra không có ID thiếu vẫn chưa chứng minh rằng control có tên phù hợp: một ID có thể trỏ đến đoạn văn sai nội dung.

Có thể thử riêng quy tắc mã của ví dụ trong Console:

```js
console.assert(getCodeError("") !== "", "Phải báo mã rỗng");
console.assert(getCodeError("js-101") !== "", "Không chấp nhận chữ thường");
console.assert(getCodeError("JS-101") === "", "Chấp nhận mã đúng");
console.assert(getCodeError("  AB-007  ") === "", "Bỏ khoảng trắng hai đầu");
console.assert(getCodeError("JS-101x") !== "", "Không nhận hậu tố thừa");
```

Các assertion này chỉ chứng minh những đầu vào của hàm thuần đã kiểm tra, không chứng minh hành vi focus, HTML validation hay cách AT đọc lỗi.

### Lớp 2: accessibility tree trong trình duyệt thật

Chọn từng control bằng công cụ kiểm tra của trình duyệt, tìm phần Accessibility hoặc bảng tương đương. Đối chiếu:

1. Role có đúng control HTML không?
2. Name lấy từ nguồn nào? Có chữ nhìn thấy bị `aria-label` ghi đè không?
3. Description có đúng hướng dẫn và lỗi hiện tại không?
4. Khi lỗi biến mất, mô tả có còn nội dung lỗi cũ không?
5. Required/invalid có phản ánh đúng trạng thái không?

Tên bảng và khả năng hiển thị nguồn tính toán thay đổi theo trình duyệt. Đừng dùng `element.textContent` làm “kết quả accessible name”: thuộc tính đó không chạy thuật toán tên truy cập.

### Lớp 3: thao tác bàn phím và công nghệ hỗ trợ thật

- Dùng Tab đi qua biểu mẫu; dùng bàn phím nhập mã, đổi mức và kích hoạt hai nút.
- Thử bấm nhãn ô mã và quan sát hành vi liên kết nhãn của trình duyệt.
- Với screen reader mục tiêu, kiểm tra có thể nhận diện ô mã, mức luyện tập và hành động của từng nút.
- Gây lỗi, quay lại trường và xác nhận hướng dẫn/lỗi được tìm thấy; sửa đúng rồi kiểm tra nội dung lỗi không còn áp dụng.
- Nếu hỗ trợ điều khiển bằng giọng nói, thử gọi control bằng chữ nhìn thấy.
- Ghi lại trình duyệt, phiên bản, hệ điều hành, công nghệ hỗ trợ, chế độ đọc và hành vi quan sát được.

Không yêu cầu mọi screen reader đọc cùng một câu hay cùng thứ tự từ. Mục tiêu là thông tin đúng, tìm được và thao tác được. Trong tài liệu này, danh sách trên là **quy trình cần thực hiện**, không phải tuyên bố đã chạy kiểm thử trình duyệt hoặc AT.

## 9. Khi ghép vào giao diện JavaScript lớn hơn

### Giữ một nguồn sự thật cho nhãn

Nếu tiêu đề thẻ đã hiện trên trang, tham chiếu nó bằng `aria-labelledby` thường dễ bảo trì hơn sao chép chuỗi sang nhiều `aria-label`. Khi dịch ngôn ngữ, cập nhật cả phần nhìn thấy và các tên chỉ có trong thuộc tính. Đừng để màn hình hiện “Lưu bản nháp” trong khi tên truy cập vẫn là “Submit”.

Với nút đổi hành động, cập nhật chữ nhìn thấy và hành vi cùng lúc. Với nút bật/tắt có tên ổn định, cân nhắc biểu diễn trạng thái bằng thuộc tính phù hợp thay vì nhét “đang bật/đang tắt” vào tên. Chọn mẫu theo hành vi thật, không thêm `aria-pressed` cho nút hành động thông thường.

### Phân định quyền sở hữu danh sách ID

Hàm `renderCodeState` ghi toàn bộ `aria-describedby` vì trong ví dụ nó sở hữu cả hướng dẫn lẫn lỗi. Nếu một component khác còn gắn ID hỗ trợ riêng, ghi đè cả chuỗi có thể xóa mô tả của component đó. Khi tích hợp, hãy quy định rõ thành phần nào tạo danh sách hoàn chỉnh, hoặc quản lý token để chỉ thêm/bỏ ID mình sở hữu.

Không chỉ nối chuỗi ở mỗi lần gõ:

```js
// Tránh: có thể lặp token hoặc làm mất quy tắc thứ tự.
input.setAttribute(
  "aria-describedby",
  input.getAttribute("aria-describedby") + " code-error"
);
```

Trong danh sách nhiều bản nháp, mỗi bộ label/help/error phải có ID độc nhất. Khi xóa một hàng, gỡ quan hệ từ control còn tồn tại trước khi bỏ phần tử làm đích; đừng để tham chiếu cũ đi lạc sang hàng mới.

### Giới hạn với Web Components

Không mặc định cho rằng `label for` hoặc chuỗi ID ARIA sẽ xuyên qua mọi shadow root. Ví dụ hoàn chỉnh dùng một cây DOM thông thường. Nếu chuyển sang control tùy biến trong Shadow DOM, cần chọn cơ chế liên kết/form-associated phù hợp và kiểm thử riêng; dán nguyên ID ở bên ngoài không tự giải quyết ranh giới đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ô chỉ có placeholder, mất chữ nhận diện sau khi gõ | Placeholder bị dùng thay nhãn lâu dài; người dùng khó biết đang sửa trường nào | Thêm `label for` trỏ đúng ID; giữ ví dụ ở help và liên kết bằng `aria-describedby` |
| Nhìn thấy “Tạo bản tóm tắt” nhưng tên lại là “Xác nhận thông tin” | `aria-label` ghi đè nguồn tên từ nội dung; lệnh giọng nói theo chữ nhìn thấy có thể không khớp | Bỏ thuộc tính ghi đè không cần thiết; dùng nội dung nút làm tên |
| Mã đã đúng nhưng mô tả vẫn chứa lỗi | Chỉ ẩn đoạn lỗi trong khi `aria-describedby` vẫn tham chiếu nó; văn bản ẩn được tham chiếu có thể còn tham gia tính mô tả | Gỡ token lỗi cùng lúc gỡ invalid và xóa nội dung lỗi; giữ lại token hướng dẫn |
| Tên trường dài cả đoạn quy tắc nhập | Đưa hướng dẫn vào label hoặc `aria-labelledby`; tên nhận diện bị trộn với mô tả | Giữ label ngắn như “Mã bài học”; chuyển quy tắc sang đoạn help được describedby liên kết |
| Hai hàng được gọi bằng nhãn hoặc hướng dẫn của nhau | ID bị nhân đôi hoặc tham chiếu trỏ sai instance; quan hệ không còn xác định như ý định | Tạo bộ ID riêng cho từng hàng và cập nhật đồng bộ `for`, labelledby, describedby |
| Tên tự chứa “nút” và bị nghe lặp vai trò | Tác giả nhét vai trò vào tên dù HTML đã cung cấp vai trò button | Dùng tên hành động “Làm lại”, không viết “Nút làm lại”; không giả định mọi AT đọc giống nhau |
| Kiểm tra tồn tại ID không báo lỗi nên kết luận AT đã dùng được | Kiểm tra cấu trúc bị nhầm với kết quả tính và trải nghiệm thực; ID có thể trỏ đến văn bản sai | Xem Name/Description trong accessibility tree, rồi kiểm thử bàn phím và AT mục tiêu, ghi lại môi trường |
| Sau render, mô tả của một component khác biến mất | Hàm cập nhật ghi đè toàn bộ describedby dù không sở hữu cả danh sách | Quy định một nơi dựng danh sách hoàn chỉnh hoặc chỉ thêm/bỏ token mình sở hữu; không nối lặp token ở mỗi input |

## Bài thực hành

Làm các bài độc lập với dữ liệu hư cấu. Các yêu cầu “tên/mô tả dự kiến” là dự đoán theo markup, không phải kết quả AT đã đo.

### Bài 1: sửa mà không đổi tên trường

Đầu vào:

```html
<span>Mã bài học</span>
<input id="exercise-code" placeholder="JS-101"
       aria-label="Nhập đúng định dạng hai chữ hoa và ba số">
<p id="exercise-help">Ví dụ JS-101.</p>
```

Đầu ra: đoạn HTML đã sửa có nhãn nhìn thấy liên kết đúng; tên nhận diện là “Mã bài học”, không phải cả hướng dẫn. Liên kết ví dụ thành mô tả, không dựa vào placeholder làm nhãn duy nhất. Ghi nguồn tên và nguồn mô tả dự kiến.

### Bài 2: phân biệt hai nút cùng hành động

Đầu vào: hai thẻ có tiêu đề nhìn thấy “Thực hành DOM” và “Thực hành sự kiện”, mỗi thẻ có nút chữ “Mở bài”. Chưa có ID hay thuộc tính ARIA.

Đầu ra: viết HTML đặt tên phân biệt hai nút bằng cách tham chiếu chữ đã có, không sao chép tiêu đề sang aria-label. Giữ nguyên chữ nhìn thấy; ghi thứ tự token và hai tên dự kiến bắt đầu bằng “Mở bài”. Không cần triển khai hành vi mở trang.

### Bài 3: gỡ lỗi đúng lúc

Đầu vào: một ô mã có nhãn “Mã bài học”, help ID `task-help`, error ID `task-error`. Giá trị ban đầu rỗng. Sau submit rỗng, người dùng nhập `AB-007`, rồi bấm Làm lại. Quy tắc mã giống bài học; chỉ kiểm tra sau lần submit đầu.

Đầu ra: bảng bốn trạng thái ban đầu, submit sai, sửa đúng, làm lại; ghi text lỗi/hidden, aria-invalid, describedby và quyết định focus ở mỗi trạng thái. Tên trường phải ổn định. Giải thích vì sao chỉ đặt hidden cho lỗi chưa đủ.

### Bài 4: hai bản nháp trên cùng trang

Đầu vào: bản nháp A có mã `js-101`, bản nháp B có mã `AB-007`; mỗi bản có ô mã, label, help, error và nút kiểm tra riêng. Chỉ A được bấm kiểm tra. Hai instance chạy trong cùng cây DOM thông thường.

Đầu ra: lập bảng bộ ID không giao nhau cho hai instance và bảng nguồn tên/mô tả/trạng thái sau thao tác. Mô tả cách giới hạn truy vấn và cập nhật vào đúng instance để lỗi của A không đổi nhãn, hướng dẫn hay invalid của B. Không cần nhân đôi toàn bộ file demo.

### Bài 5: xác định loại bằng chứng

Đầu vào: bài kiểm tra JavaScript tìm thấy `aria-describedby="help error"` và hai ID đều tồn tại. Báo cáo viết “screen reader đã đọc lỗi chính xác”, nhưng không ghi trình duyệt, AT hay quan sát nào.

Đầu ra: viết lại kết luận đúng phạm vi bằng chứng trong hai câu; lập kế hoạch kiểm tra tiếp theo gồm accessibility tree và một luồng gây lỗi/sửa lỗi với AT. Liệt kê thông tin môi trường và kết quả cần ghi, không bịa lời đọc.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

```html
<label for="exercise-code">Mã bài học</label>
<input id="exercise-code" type="text" aria-describedby="exercise-help">
<p id="exercise-help">
  Dùng hai chữ cái in hoa, dấu gạch nối và ba chữ số. Ví dụ JS-101.
</p>
```

Tên dự kiến lấy từ label qua for/id; mô tả lấy từ exercise-help. Bỏ aria-label chứa quy tắc để nó không ghi đè nhãn nhìn thấy. Placeholder có thể dùng làm ví dụ phụ nhưng không cần trong lời giải này.

### Đáp án bài 2

```html
<article>
  <h2 id="task-dom-title">Thực hành DOM</h2>
  <button type="button" aria-labelledby="task-dom-open task-dom-title">
    <span id="task-dom-open">Mở bài</span>
  </button>
</article>
<article>
  <h2 id="task-events-title">Thực hành sự kiện</h2>
  <button type="button" aria-labelledby="task-events-open task-events-title">
    <span id="task-events-open">Mở bài</span>
  </button>
</article>
```

Với các đích văn bản đơn giản này, thứ tự hành động rồi tiêu đề cho tên dự kiến “Mở bài Thực hành DOM” và “Mở bài Thực hành sự kiện”. Chữ nhìn thấy được giữ ở đầu; cập nhật tiêu đề sẽ không đòi sao chép thêm một chuỗi aria-label. Kiểm chứng kết quả tính thực trong trình duyệt mục tiêu.

### Đáp án bài 3

| Trạng thái | Lỗi và hidden | aria-invalid | describedby | Focus do ứng dụng chủ động đặt |
| --- | --- | --- | --- | --- |
| Ban đầu | Rỗng; hidden=true | Không có | task-help | Không ép focus |
| Submit rỗng | Có hướng dẫn nhập mã; hidden=false | true | task-help task-error | Về ô mã |
| Nhập AB-007 sau lỗi | Rỗng; hidden=true | Gỡ thuộc tính | task-help | Không chuyển focus khi gõ |
| Làm lại | Rỗng; hidden=true | Không có | task-help | Về ô mã theo hành động Làm lại |

Nhãn vẫn “Mã bài học” ở cả bốn trạng thái. Nội dung ẩn được tham chiếu trực tiếp có ngoại lệ trong thuật toán tính văn bản; gỡ ID lỗi khỏi describedby khi lỗi không còn áp dụng, không chỉ ẩn hình ảnh của nó. Sửa đúng cũng phải ẩn kết quả tóm tắt cũ nếu có.

### Đáp án bài 4

| Instance | Input / label for | Help ID | Error ID | Mô tả và invalid sau khi chỉ kiểm tra A |
| --- | --- | --- | --- | --- |
| A | draft-a-code | draft-a-help | draft-a-error | draft-a-help draft-a-error; invalid=true vì mã chữ thường |
| B | draft-b-code | draft-b-help | draft-b-error | draft-b-help; không invalid vì chưa kiểm tra |

Mỗi label có chữ “Mã bài học” và trỏ đúng input của mình; có thể phân biệt ngữ cảnh bản nháp bằng tiêu đề nhóm. Nguồn tên từng ô là label tương ứng; nguồn mô tả là các ID trong hàng của nó. Truy vấn input/help/error từ container của instance hoặc truyền các node vào hàm tạo bộ điều khiển, giữ cờ đã kiểm tra riêng. Chỉ đổi ID input mà quên for, ID help/error hoặc token tham chiếu chưa phải lời giải đầy đủ. B có dữ liệu hợp lệ không phải lý do để handler A tự cập nhật B.

### Đáp án bài 5

“Kết quả mới chứng minh các đích tham chiếu tồn tại trong DOM đã kiểm tra. Nó chưa chứng minh nội dung mô tả phù hợp, kết quả tính trong accessibility tree hay lời đọc của AT.”

Tiếp theo, xem role/name/description/invalid của ô trong cây truy cập khi chưa lỗi, có lỗi và đã sửa. Sau đó dùng bàn phím với AT mục tiêu để gây lỗi, quay về ô, tìm hướng dẫn/cách sửa rồi sửa đúng; xác nhận lỗi cũ không còn áp dụng. Ghi trình duyệt và phiên bản, hệ điều hành, AT/phiên bản, chế độ đọc, bước thao tác và hành vi quan sát. Không yêu cầu mọi AT đọc cùng câu và không đánh dấu đạt khi chưa chạy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `id="lesson-code"` và `name="lessonCode"` chưa tự tạo tên truy cập?
2. Một nút có chữ “Lưu bản nháp” nhưng aria-label là “Submit” gặp vấn đề gì, và sửa ưu tiên thế nào?
3. Trên nút cho phép đặt tên, aria-labelledby hợp lệ và aria-label cùng xuất hiện có thường được cộng nối thành một tên không?
4. aria-describedby có tự biến nội dung thay đổi thành thông báo live ngay lập tức không? Khi nào cần kiểm thử riêng?
5. Vì sao `textContent` không phải công cụ đọc accessible name, dù ví dụ dùng nó để dựng tóm tắt?
6. Nếu chuyển ô mã vào Shadow DOM, có được giả định label for và các ID ARIA ngoài cây vẫn liên kết như cũ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. ID định danh phần tử trong DOM, còn name là tên trường khi thu thập dữ liệu form. Chúng không thay quan hệ nhãn; dùng label hoặc cơ chế đặt tên phù hợp để control được nhận diện.
2. Tên có thể bị aria-label ghi đè và không chứa chữ nhìn thấy, gây khó cho điều khiển giọng nói và đối chiếu nghe/nhìn. Ưu tiên bỏ aria-label thừa để lấy tên từ chữ nút; chỉ thêm cơ chế khác khi có nhu cầu rõ ràng.
3. Không. Với các trường hợp đơn giản trong bài, aria-labelledby hợp lệ thường có ưu tiên trước aria-label; không coi aria-label là hậu tố. Thuật toán có điều kiện theo role và tham chiếu, nên kiểm tra nguồn tính thực khi gỡ lỗi.
4. Không. Đó là quan hệ mô tả, không phải cơ chế live region. Nếu muốn thông báo trạng thái như vùng status của ví dụ, phải thiết kế riêng và thử tổ hợp trình duyệt/AT mục tiêu thay vì suy ra lời đọc từ thuộc tính.
5. textContent lấy văn bản DOM, không áp dụng thuật toán tính tên với nguồn HTML, ARIA và quy tắc ẩn. Dùng nó để chèn văn bản tránh phân tích HTML là mục đích khác với kiểm tra Name trong cây truy cập.
6. Không. Quan hệ dựa ID và nhãn có giới hạn cây; phải chọn cơ chế phù hợp cho control tùy biến/form-associated và kiểm thử riêng. Sao chép chuỗi ID qua ranh giới shadow root không tự chứng minh quan hệ hoạt động.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi input/select cần nhãn có label liên kết đúng với phần tử labelable trong cùng cây.
- [ ] Toàn trang không trùng ID; mọi token labelledby/describedby và mọi for đều có đúng đích.
- [ ] Tên dự kiến chứa chữ nhãn nhìn thấy; không có aria-label thừa ghi đè tên từ nội dung.
- [ ] Tên nhận diện không chứa cả đoạn quy tắc; hướng dẫn lâu dài vẫn nhìn thấy và được liên kết làm mô tả khi cần.
- [ ] Nút biểu tượng có tên có nghĩa; biểu tượng thuần trang trí không làm tên bị nhiễu.
- [ ] Submit mã rỗng hoặc sai tạo lỗi có cách sửa, đặt invalid và liên kết đúng ID lỗi.
- [ ] Sửa đúng và Làm lại cùng xóa lỗi, gỡ token lỗi và trạng thái invalid; nhãn không thay đổi.
- [ ] Sau thay đổi dữ liệu, tóm tắt cũ biến mất; không tự chuyển focus khi người dùng gõ.
- [ ] Nhiều instance dùng bộ ID và trạng thái riêng; cập nhật mô tả không xóa token của thành phần khác.
- [ ] Demo dùng dữ liệu hư cấu, textContent cho đầu ra; không có gửi mạng, ghi bộ nhớ hay thu thập dữ liệu cá nhân.
- [ ] Đã kiểm tra Name/Description/required/invalid trong cây truy cập và ghi riêng kết quả với kiểm tra DOM.
- [ ] Đã chạy luồng bàn phím và AT mục tiêu với môi trường ghi rõ; mục chưa chạy được đánh dấu chưa kiểm thử, không kết luận đạt.

## 10. Điểm chốt

Tên trả lời “đây là control nào”; mô tả trả lời “cần biết thêm gì để dùng nó”. Hãy bắt đầu bằng nhãn HTML và chữ thật trên nút, chỉ thêm cơ chế ARIA khi nó giải quyết một quan hệ rõ ràng. Khi JavaScript đổi trạng thái, cập nhật cả thông báo nhìn thấy, thuộc tính trạng thái và danh sách tham chiếu. Cuối cùng, kiểm tra cấu trúc là một lớp bằng chứng, không phải giấy chứng nhận trải nghiệm truy cập.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element): Tra cơ chế label/for, phần tử labelable và giới hạn cùng cây DOM.
- [W3C Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/): Tra thứ tự nguồn tên và trường hợp văn bản ẩn được tham chiếu. Bản đối chiếu ngày 17/12/2026 là Working Draft, không phải Recommendation.
- [W3C WAI-ARIA 1.2 — aria-describedby](https://www.w3.org/TR/wai-aria-1.2/#aria-describedby): Tra quan hệ mô tả và danh sách ID, phân biệt với aria-labelledby.
- [WAI APG — Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/): Tra cách chọn nguồn tên, mô tả và các lỗi đặt tên trong mẫu giao diện.
- [WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): Tra hướng dẫn luôn nhìn thấy, nhãn và việc liên kết thông tin hỗ trợ cho biểu mẫu.
- [WAI — User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/): Tra hướng dẫn thông báo lỗi/thành công và giúp người dùng tìm trường cần sửa.
