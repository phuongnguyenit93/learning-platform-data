# Dùng inert và kiểm soát vùng giao diện không tương tác

> **Trọng tâm bài học:** Chọn đúng vùng `inert` và điều phối focus, thông báo cùng đường khôi phục của một tác vụ giao diện. **Nguyên tắc cốt lõi:** Một vùng tạm ngừng phải luôn có lý do và đường tiếp tục ở bên ngoài; `inert` không thay thế quy tắc dữ liệu, hủy tác vụ hay kiểm tra quyền.

Một vùng giao diện có thể vẫn nằm trên trang nhưng chưa nên nhận thao tác: bảng tùy chọn đang được thay bằng kết quả mới, bản xem trước chưa sẵn sàng, hoặc một bước của bài thực hành tạm thời không hoạt động. Chỉ làm vùng đó mờ đi chưa giải quyết được việc người dùng tiếp tục dùng bàn phím đi vào các điều khiển bên trong.

Bài học này thuộc nhóm **Khả năng tiếp cận** của JavaScript Browser Platform. Ta sẽ dùng `inert` cho đúng phạm vi, điều phối focus khi chuyển trạng thái và khôi phục đường đi bình thường sau khi hoàn tất, hủy hoặc gặp lỗi. Ví dụ thực hành chỉ tạo bản xem trước trong bộ nhớ của trang; không gọi API, không lưu dữ liệu và không thay đổi tài nguyên bên ngoài.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt một vùng tạm thời không tương tác với một nội dung cần ẩn hoặc một điều khiển riêng lẻ bị vô hiệu hóa.
- Bật, tắt `inert` mà không nhầm giá trị chuỗi với giá trị boolean.
- Chọn vị trí cho thông báo, nút hủy và focus trước khi khóa một vùng.
- Dùng một đường kết thúc chung để mở lại vùng sau thành công, lỗi và hủy.
- Nhận ra giới hạn của kiểm thử DOM thuần túy và thiết kế bước kiểm thử bằng bàn phím, trình duyệt và công nghệ hỗ trợ.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết HTML ngữ nghĩa, `querySelector()`, sự kiện biểu mẫu, `document.activeElement`, `focus()` và `setTimeout()`. Ví dụ không yêu cầu framework, bundler, máy chủ hoặc thư viện ngoài.

**Câu hỏi dẫn đường:** Khi một phần trang tạm ngừng hoạt động, người dùng còn làm được gì, biết trạng thái ở đâu và tiếp tục công việc bằng cách nào?

## 2. Hiểu đúng trạng thái inert

### 2.1. Phạm vi là một vùng, không chỉ một nút

`inert` là thuộc tính HTML toàn cục. Khi được áp dụng, phần tử cùng các hậu duệ trong **flat tree** thuộc phạm vi của nó trở nên inert, ngoại trừ các trường hợp thoát inertness được chuẩn quy định. Nó không tự tạo kiểu hiển thị “đang khóa”. Nội dung và điều khiển thiết yếu cho phần trang vẫn hoạt động phải nằm ngoài vùng này. [HTML Standard: inert](https://html.spec.whatwg.org/multipage/interaction.html#the-inert-attribute).

Ví dụ cấu trúc:

```html
<section aria-labelledby="practice-title">
  <h2 id="practice-title">Tùy chọn bài thực hành</h2>
  <p id="practice-state" role="status">Đang chuẩn bị tùy chọn.</p>
  <button type="button">Hủy chuẩn bị</button>

  <div inert>
    <label>
      Chủ đề
      <input value="DOM">
    </label>
    <a href="#practice-title">Quay về tiêu đề</a>
    <button type="button">Áp dụng</button>
  </div>
</section>
```

Đoạn này chỉ minh họa vị trí các thành phần, chưa phải ứng dụng hoàn chỉnh: chưa có logic hủy hoặc kiểu hiển thị. Thông báo và nút hủy là anh em của vùng inert, không phải con của nó. Nếu đặt nút “Mở lại” vào chính vùng đã inert, bạn đã đặt đường thoát ở nơi người dùng không thao tác được.

Tài liệu triển khai của WebKit mô tả các tác động đến focus, hit testing của con trỏ, chỉnh sửa, chọn văn bản và khả năng tiếp cận của nội dung. Vì vậy đừng xem `inert` đơn thuần là cách rút ngắn việc gán `tabindex="-1"` cho nhiều nút. [WebKit: Non-interactive Elements](https://webkit.org/blog/12578/non-interactive-elements-with-the-inert-attribute/).

### 2.2. Không tương tác không đồng nghĩa với ẩn

Hãy tách ba câu hỏi:

1. **Trình bày:** Người nhìn trang có thấy vùng này không?
2. **Thao tác:** Người dùng có được đi vào và sử dụng vùng này trong trạng thái hiện tại không?
3. **Thông tin:** Điều gì cần tiếp tục được thông báo khi vùng này tạm thời không sử dụng được?

Trong ví dụ của bài, biểu mẫu đang tạo bản xem trước sẽ bị che bằng một lớp có dòng “Tạm dừng chỉnh sửa”. Trạng thái tiến trình và nút hủy vẫn ở ngoài. Không dùng màu xám như tín hiệu duy nhất; cũng không che luôn thông báo giải thích lý do.

Nội dung inert không thích hợp làm nơi đặt hướng dẫn mà người dùng buộc phải đọc để điều khiển phần còn lại. Chẳng hạn, một lỗi “Hãy chọn tệp khác để tiếp tục” phải xuất hiện ở khu vực người dùng còn tiếp cận được, không chỉ ở giữa biểu mẫu đang bị khóa.

### 2.3. Flat tree và thuộc tính trên chính phần tử là hai chuyện khác nhau

Flat tree là mô hình có xét đến việc phân bố nội dung qua Shadow DOM và slot, không chỉ danh sách con nhìn thấy trong light DOM. Khi tích hợp Web Components, đừng suy ra phạm vi tương tác chỉ từ `querySelectorAll("*")`. [CSS Shadow: flat tree](https://drafts.csswg.org/css-shadow-1/#flat-tree).

Trong ví dụ thông thường:

```html
<div id="outer" inert>
  <button id="inner" type="button">Bên trong</button>
</div>
```

```js
const outer = document.querySelector("#outer");
const inner = document.querySelector("#inner");

console.log(outer.inert); // true
console.log(inner.inert); // false: inner không có thuộc tính inert riêng

inner.inert = false;
// Không mở được nút khi outer vẫn inert.
```

Thuộc tính DOM `inner.inert` phản chiếu thuộc tính của chính `inner`, không phải phép truy vấn tổng quát “hiện giờ người dùng có thao tác được phần tử này không”. Đừng viết hàm `isUsable(element)` chỉ bằng `!element.inert`. Các tổ tiên, cách hiển thị và trạng thái riêng của điều khiển đều có thể liên quan.

Ví dụ đầy đủ bên dưới cố ý chỉ dùng light DOM, không có iframe, slot hoặc Shadow DOM. Nhờ giới hạn rõ ràng đó, `form.contains(document.activeElement)` đủ để nhận diện focus trong biểu mẫu của ví dụ; đây không phải hàm quản lý focus tổng quát cho mọi Web Component.

## 3. Cú pháp và lỗi boolean phổ biến

Theo cú pháp thuộc tính boolean trong HTML, **có mặt** biểu thị true, **vắng mặt** biểu thị false. Chuỗi `"false"` không phải cách biểu diễn false cho loại thuộc tính này. [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes).

```html
<!-- Đúng: đang inert -->
<div inert>Vùng A</div>
<div inert="">Vùng B</div>

<!-- Sai về ý định: vẫn có thuộc tính inert -->
<div inert="false">Vùng C không được mở lại bằng cách này</div>

<!-- Không có thuộc tính inert riêng -->
<div>Vùng D</div>
```

Trong JavaScript, ưu tiên giá trị boolean thực:

```js
const region = document.querySelector("#region");

// Bật:
region.inert = true;

// Tắt thuộc tính inert trên chính region:
region.inert = false;

// Cách dùng thuộc tính tương đương về ý định:
region.toggleAttribute("inert", true);
region.removeAttribute("inert");
```

Đừng đưa chuỗi dữ liệu thẳng vào phép gán boolean:

```js
const fromStorage = "false";

// Sai: chuỗi không rỗng được chuyển thành true.
region.inert = fromStorage;

// Chỉ làm thế này khi hợp đồng dữ liệu quy định đúng hai chuỗi:
// "true" nghĩa là khóa, "false" nghĩa là không khóa.
region.inert = fromStorage === "true";
```

Nếu nguồn dữ liệu có thể sai định dạng, hãy xác thực rõ hai giá trị được chấp nhận và báo lỗi cho giá trị khác. Việc “mặc định mọi thứ lạ đều là false” có thể làm giao diện mở sai trạng thái.

Đối với một ứng dụng có nhiều thành phần, nên chọn một nơi làm chủ trạng thái rồi render `inert` từ trạng thái đó. Đừng để CSS class, thuộc tính DOM và biến `loading` được cập nhật độc lập ở ba đường khác nhau.

## 4. Chọn công cụ theo ý định

Bảng dưới là hướng chọn thiết kế, không phải công thức thay thế qua lại giữa các thuộc tính.

| Ý định | Lựa chọn phù hợp để bắt đầu | Điều cần tránh |
| --- | --- | --- |
| Tạm ngừng cả một vùng có nhiều loại điều khiển | `inert` cùng thông báo và kiểu trình bày thích hợp | Chỉ phủ một lớp chặn chuột |
| Một nút HTML chưa được phép dùng | `disabled` trên nút đó | Gán inert cho cả khu vực chỉ để khóa một nút |
| Nội dung không còn liên quan và cần được ẩn | `hidden` theo thiết kế của thành phần | Để nó chỉ trượt ra ngoài màn hình nhưng vẫn đi vào được |
| Văn bản cần giữ để đọc và sao chép nhưng không sửa | Xem xét `readonly` ở điều khiển có hỗ trợ | Làm cả vùng inert rồi mong người dùng vẫn đọc nó bằng công nghệ hỗ trợ |
| Loại bỏ biểu tượng trang trí dư thừa khỏi accessibility API | `aria-hidden="true"` đúng ngữ cảnh | Dùng aria-hidden làm khóa thao tác |
| Công bố đang cập nhật một vùng | `aria-busy` nếu phù hợp | Cho rằng aria-busy tự vô hiệu hóa vùng |

### 4.1. Những cách trông giống khóa nhưng chưa đủ

- `pointer-events: none` không giải quyết đường đi bằng bàn phím.
- `tabindex="-1"` trên một container không loại các điều khiển con khỏi thứ tự Tab; phần tử có giá trị này còn có thể được focus theo chương trình.
- Một lớp phủ nhìn thấy được không tự chứng minh rằng người dùng công nghệ hỗ trợ không đi vào phần phía dưới.

Đây là các khác biệt quan trọng được WebKit phân tích khi giới thiệu `inert`. [WebKit: các giải pháp trước inert](https://webkit.org/blog/12578/non-interactive-elements-with-the-inert-attribute/).

`aria-hidden` mô tả việc phơi bày nội dung qua accessibility API; nó không phải cơ chế thực thi khóa tương tác. `aria-disabled` và `aria-busy` cũng không tự viết logic JavaScript cho ứng dụng. Không đặt `aria-hidden="true"` lên nhánh vẫn chứa các điều khiển đang có thể nhận focus. [WAI-ARIA 1.2](https://www.w3.org/TR/wai-aria-1.2/#aria-hidden).

### 4.2. inert không thay thế quy tắc dữ liệu biểu mẫu

`disabled` có quy tắc riêng đối với điều khiển, constraint validation và việc tạo danh sách dữ liệu biểu mẫu. `inert` không đồng nghĩa với “loại mọi trường trong vùng ra khỏi FormData”. [HTML Standard: form control infrastructure](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fe-disabled).

Thử nghiệm riêng sau tạo dữ liệu trong bộ nhớ, không gửi đi đâu:

```js
const form = document.createElement("form");
form.innerHTML = `
  <input name="kept" value="A">
  <input name="omitted" value="B" disabled>
`;
form.inert = true;

console.log([...new FormData(form)]);
// [["kept", "A"]]
```

Bài học thiết kế: quyết định dữ liệu nào được gửi phải được thực hiện trong hợp đồng dữ liệu và logic xử lý. Đừng dựa vào diện mạo hay khả năng Tab tới một trường để suy ra trường đó có nằm trong dữ liệu hay không.

## 5. Hợp đồng chuyển trạng thái trước khi viết mã

Ta xây dựng một bảng tùy chọn cho bản xem trước của bài thực hành DOM.

**Dữ kiện của ví dụ:**

- Người học nhập tên bản xem trước và chọn mức độ.
- “Tạo bản xem trước” chụp dữ liệu hiện tại rồi chạy bộ hẹn giờ mô phỏng 2,5 giây.
- Trong khoảng chờ, biểu mẫu tạm không tương tác.
- “Hủy mô phỏng” ở ngoài biểu mẫu luôn là đường thoát khi đang chạy.
- Một checkbox cho phép cố ý tạo kết quả lỗi cục bộ.
- Kết quả chỉ là văn bản trong trang. Không tải tài nguyên, không dùng Fetch hoặc storage.

Ta chọn khóa vùng vì đây là bài tập về một bản xem trước nhất quán với một bộ tùy chọn. Trong sản phẩm thật, có thể cho phép tiếp tục sửa và đánh dấu kết quả cũ thay vì khóa. `inert` là lựa chọn phục vụ yêu cầu, không phải nghi thức bắt buộc cho mọi tác vụ bất đồng bộ.

| Trạng thái | Biểu mẫu | Điều khiển bên ngoài | Kết thúc bằng |
| --- | --- | --- | --- |
| Sẵn sàng | Tương tác bình thường | Nút hủy disabled | Submit hợp lệ |
| Đang mô phỏng | Inert, được che và có giải thích | Nút hủy hoạt động, liên kết vẫn dùng được | Thành công, lỗi hoặc hủy |
| Trở lại sẵn sàng | Khôi phục thuộc tính trước khi chạy | Nút hủy disabled trở lại | Có thể thử lại |

Các điều kiện bất biến của bộ điều khiển:

1. Không giữ focus trong biểu mẫu rồi mới làm nó inert.
2. Không đưa thông báo và nút hủy vào vùng bị khóa.
3. Cả ba kết quả thành công, lỗi, hủy cùng đi qua một hàm mở lại.
4. Callback của lượt cũ không được kết thúc lượt mới.
5. Chỉ trả focus tự động nếu người dùng vẫn ở nút hủy do bộ điều khiển quản lý.
6. Không có thành phần khác cùng ghi `inert` hoặc `aria-busy` của biểu mẫu trong thời gian ví dụ hoạt động.

Điều kiện cuối là **hợp đồng sở hữu**. Việc lưu giá trị cũ rồi khôi phục là hợp lý trong hợp đồng này; nó không tự giải quyết xung đột với nhiều tác nhân cùng sửa một thuộc tính.

### 5.1. Sơ đồ vòng đời của một lượt

```mermaid
flowchart TD
  A["Submit hợp lệ"] --> B{"API có sẵn và form chưa bị khóa?"}
  B -->|"Không"| C["Thông báo lý do, không nhận lượt"]
  B -->|"Có"| D["Chụp dữ liệu và trạng thái cũ"]
  D --> E{"Focus đang ở trong form?"}
  E -->|"Có"| F["Bật và focus nút hủy bên ngoài"]
  F --> G{"Chuyển focus thành công?"}
  G -->|"Không"| C
  G -->|"Có"| H["Nhận token lượt và bật inert"]
  E -->|"Không"| H
  H --> I["Chờ thành công, lỗi hoặc hủy"]
  I --> J{"Token còn là lượt hiện tại?"}
  J -->|"Không"| K["Bỏ qua callback cũ"]
  J -->|"Có"| L["Khôi phục form và cập nhật kết quả"]
  L --> M{"Focus vẫn ở nút hủy?"}
  M -->|"Có"| N["Thử trả focus rồi dùng đích dự phòng"]
  M -->|"Không"| O["Giữ vị trí người dùng đã chọn"]
  N --> P["Đưa nút hủy về disabled"]
  O --> P
```

Sơ đồ mô tả **logic ứng dụng**; nó không thay cho kiểm thử cơ chế inert của trình duyệt. Việc xác thực dữ liệu HTML diễn ra trước sự kiện submit thông thường. Trong tệp mẫu độc lập, không có tổ tiên inert hay bộ điều khiển khác cùng quản lý vùng.

## 6. Ví dụ hoàn chỉnh chạy cục bộ

Lưu toàn bộ đoạn sau thành `inert-preview.html`, mở trong trình duyệt có hỗ trợ `inert`. Có thể dùng tên bất kỳ thay cho tên tệp này. Không cần nhập dữ liệu cá nhân.

Thử lần lượt ba nhánh: chạy bình thường, chọn “Mô phỏng lỗi”, và bấm “Hủy mô phỏng” trong lúc chờ. Trình tự bàn phím được hướng dẫn kỹ hơn ở phần kiểm thử.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành inert: bản xem trước cục bộ</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, sans-serif;
      line-height: 1.6;
      color: #172033;
      background: #f4f6fa;
    }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1.25rem;
    }

    h1, h2 { line-height: 1.25; }

    a { color: #154c9e; }

    button, input, select { font: inherit; }

    button, input:not([type="checkbox"]), select {
      padding: 0.55rem 0.75rem;
      border: 1px solid #54637b;
      border-radius: 0.3rem;
    }

    button { cursor: pointer; }

    button:disabled { cursor: default; }

    :focus-visible, #demo-heading:focus {
      outline: 3px solid #b34500;
      outline-offset: 4px;
    }

    .notice, .panel-shell, .result {
      padding: 1rem;
      border: 1px solid #8b98ac;
      border-radius: 0.5rem;
      background: white;
      margin-block: 1rem;
    }

    .panel-shell { position: relative; }

    form {
      display: grid;
      gap: 1rem;
    }

    .field {
      display: grid;
      gap: 0.3rem;
    }

    .check {
      display: flex;
      align-items: start;
      gap: 0.5rem;
    }

    .cover {
      position: absolute;
      inset: 0;
      display: grid;
      place-items: center;
      padding: 1rem;
      border: 2px solid #54637b;
      border-radius: 0.5rem;
      background: rgb(244 246 250 / 96%);
      color: #172033;
      font-weight: 700;
      text-align: center;
    }

    .cover[hidden] { display: none; }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      font: inherit;
    }

    @media (forced-colors: active) {
      .cover {
        background: Canvas;
        color: CanvasText;
        border-color: CanvasText;
      }
    }
  </style>
</head>
<body>
  <main>
    <h1 id="demo-heading" tabindex="-1">Tạo bản xem trước</h1>
    <p>
      Ví dụ chỉ chạy trong trang này. Mỗi lượt chờ khoảng 2,5 giây.
      Trong lúc chờ, biểu mẫu tạm ngừng tương tác.
    </p>

    <div class="notice">
      <p id="state" role="status" aria-atomic="true">
        Sẵn sàng. Bạn có thể sửa tùy chọn.
      </p>
      <button id="cancel" type="button" disabled>Hủy mô phỏng</button>
      <p><a href="#notes">Đọc ghi chú trong lúc chờ</a></p>
    </div>

    <section aria-labelledby="options-heading">
      <h2 id="options-heading">Tùy chọn bản xem trước</h2>
      <div class="panel-shell">
        <form id="options">
          <label class="field" for="preview-name">
            Tên bản xem trước
            <input id="preview-name" name="name"
              value="Bài thực hành DOM" required maxlength="80">
          </label>

          <label class="field" for="level">
            Mức độ
            <select id="level" name="level">
              <option value="Cơ bản">Cơ bản</option>
              <option value="Mở rộng">Mở rộng</option>
            </select>
          </label>

          <label class="check" for="simulate-error">
            <input id="simulate-error" name="simulateError"
              type="checkbox">
            <span>Mô phỏng lỗi ở lượt chạy tiếp theo</span>
          </label>

          <button id="start" type="submit">Tạo bản xem trước</button>
        </form>

        <div id="cover" class="cover" hidden aria-hidden="true">
          Tạm dừng chỉnh sửa
        </div>
      </div>
    </section>

    <section class="result" aria-labelledby="result-heading">
      <h2 id="result-heading">Kết quả cục bộ</h2>
      <pre id="result">Chưa có bản xem trước.</pre>
    </section>

    <section id="notes" tabindex="-1" aria-labelledby="notes-heading">
      <h2 id="notes-heading">Ghi chú</h2>
      <p>
        Liên kết, ghi chú và nút hủy nằm ngoài biểu mẫu bị khóa.
        Không có dữ liệu nào được gửi hoặc lưu.
      </p>
    </section>
  </main>

  <script>
    "use strict";

    const form = document.querySelector("#options");
    const startButton = document.querySelector("#start");
    const cancelButton = document.querySelector("#cancel");
    const state = document.querySelector("#state");
    const cover = document.querySelector("#cover");
    const result = document.querySelector("#result");
    const heading = document.querySelector("#demo-heading");

    const supportsInert = "inert" in HTMLElement.prototype;
    let currentRun = null;

    // Hợp đồng của trang: bộ điều khiển này là nơi duy nhất
    // ghi inert và aria-busy của form trong mỗi lượt chạy.
    function restoreAttribute(element, name, previous) {
      if (previous === null) {
        element.removeAttribute(name);
      } else {
        element.setAttribute(name, previous);
      }
    }

    function restoreFocus(run) {
      const target = run.returnTo;

      // Ví dụ chỉ có input, select và button trong light DOM.
      // Nếu đích cũ đã biến mất hoặc không focus được, dùng tiêu đề.
      if (target instanceof HTMLElement &&
          target.isConnected &&
          form.contains(target)) {
        target.focus({ preventScroll: true });
        if (document.activeElement === target) return;
      }

      heading.focus();
    }

    function finish(run, outcome) {
      // Token chính là object của lượt chạy, không chỉ một boolean.
      if (currentRun !== run) return;

      const shouldRestoreFocus =
        document.activeElement === cancelButton;

      currentRun = null;
      clearTimeout(run.timer);

      // Mở lại vùng trước khi thử trả focus vào bên trong.
      form.inert = run.previousInert;
      restoreAttribute(form, "aria-busy", run.previousBusy);
      cover.hidden = true;

      if (outcome === "success") {
        result.textContent =
          "Tên: " + run.data.name +
          "\nMức độ: " + run.data.level +
          "\nBản xem trước được tạo trong bộ nhớ của trang.";
        state.textContent =
          "Đã tạo bản xem trước. Tùy chọn đã hoạt động trở lại.";
      } else if (outcome === "error") {
        state.textContent =
          "Lỗi mô phỏng. Tùy chọn đã được mở lại; bạn có thể thử lại.";
      } else {
        state.textContent =
          "Đã hủy mô phỏng. Tùy chọn đã hoạt động trở lại.";
      }

      // Không giành focus nếu người dùng đã tự đi sang nơi khác.
      if (shouldRestoreFocus) restoreFocus(run);

      // Làm sau bước trả focus để không bỏ mặc focus ở nút vừa disabled.
      cancelButton.disabled = true;
    }

    function begin() {
      if (!supportsInert) {
        state.textContent =
          "Trình duyệt này chưa hỗ trợ inert. Mô phỏng khóa không chạy.";
        return;
      }

      if (currentRun !== null) return;

      if (form.inert) {
        state.textContent =
          "Biểu mẫu đã inert trước lượt này; mô phỏng không nhận quyền mở nó.";
        return;
      }

      const active = document.activeElement;
      const data = new FormData(form);
      const run = {
        timer: 0,
        previousInert: form.inert,
        previousBusy: form.getAttribute("aria-busy"),
        returnTo: form.contains(active) ? active : null,
        data: {
          name: String(data.get("name") ?? ""),
          level: String(data.get("level") ?? ""),
          shouldFail: data.has("simulateError")
        }
      };

      cancelButton.disabled = false;

      // Chuyển focus trước khi khóa, không chờ trình duyệt tự chọn đích.
      if (form.contains(active)) {
        cancelButton.focus({ preventScroll: true });

        if (document.activeElement !== cancelButton) {
          cancelButton.disabled = true;
          state.textContent =
            "Chưa thể đặt focus vào nút hủy. Mô phỏng không bắt đầu.";
          return;
        }
      }

      currentRun = run;
      form.inert = true;
      form.setAttribute("aria-busy", "true");
      cover.hidden = false;
      state.textContent =
        "Đang mô phỏng. Tùy chọn tạm ngừng; bạn có thể hủy hoặc đọc ghi chú.";

      run.timer = setTimeout(() => {
        finish(run, run.data.shouldFail ? "error" : "success");
      }, 2500);
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      begin();
    });

    cancelButton.addEventListener("click", () => {
      if (currentRun !== null) finish(currentRun, "cancel");
    });

    if (!supportsInert) {
      startButton.disabled = true;
      state.textContent =
        "Trình duyệt này chưa hỗ trợ inert. Mô phỏng khóa không chạy.";
    }
  </script>
</body>
</html>
```

### 6.1. Tại sao cấu trúc DOM lại quan trọng?

`inert` được đặt trên `form`, không đặt lên `main`, cả section hoặc `body`. Nhờ vậy tiêu đề, trạng thái, nút hủy, liên kết và kết quả vẫn ở ngoài vùng tạm ngừng.

Lớp `.cover` là anh em của biểu mẫu. Dòng chữ trên lớp phủ chỉ là biểu diễn thị giác của thông tin đã có ở `#state`, nên dùng `aria-hidden="true"` cho lớp phủ để không công bố trùng lặp. Lớp này không có nút, không có `tabindex`, không giữ thông tin duy nhất cần để dùng trang.

`aria-busy` được cập nhật để mô tả trạng thái của biểu mẫu, nhưng thông báo tiến trình nằm ngoài cả biểu mẫu inert lẫn phạm vi busy. Không hứa trình đọc màn hình sẽ đọc chính xác từng câu, ngay lập tức, với mọi tổ hợp trình duyệt và thiết lập; đó là một phần cần kiểm tra thực tế.

### 6.2. Tại sao chụp dữ liệu trước khi khóa?

`run.data` là bản chụp của lượt chạy. Nếu mã khác sửa `input.value` trong lúc chờ, bản xem trước vẫn dùng dữ liệu đã nhận ở đầu lượt. Điều đó giữ ví dụ dễ giải thích: kết quả thuộc về bộ tùy chọn tại thời điểm bắt đầu.

Đây là quyết định của ứng dụng. `inert` không đóng băng object JavaScript, không đóng băng DOM và không dừng bộ hẹn giờ. Trong ví dụ, callback vẫn cần chạy để mở lại biểu mẫu.

Kết quả được gán qua `textContent`, vì tên bản xem trước là văn bản, không phải HTML để thực thi. Không có lý do biến tên người nhập thành markup.

### 6.3. Focus được chuyển thế nào?

Trường hợp thường gặp là người dùng nhấn nút submit hoặc Enter khi đang ở input:

1. Lưu phần tử đang focus.
2. Bật nút hủy bên ngoài.
3. Đưa focus sang nút hủy và kiểm tra đã chuyển được.
4. Chỉ sau đó mới bật `form.inert`.
5. Khi kết thúc, mở lại form.
6. Nếu focus vẫn ở nút hủy, thử trả về phần tử đã lưu; nếu không được, focus tiêu đề ngoài form.
7. Sau cùng mới disabled nút hủy.

Nếu người dùng đã Tab đến liên kết ghi chú, ta không kéo họ ngược về form khi bộ hẹn giờ hoàn tất. Khôi phục focus phải hỗ trợ dòng công việc hiện tại, không phải thực hiện máy móc một lệnh `focus()` sau mọi tác vụ.

Các kiểm tra của `restoreFocus()` có chủ ý hẹp. Nó thử focus rồi xác nhận kết quả, thay vì giả định rằng chỉ cần `isConnected` là chắc chắn thành công. Trong ứng dụng phức tạp, đích có thể bị ẩn bởi tổ tiên hoặc bị một lớp giao diện khác quản lý; cần một chính sách focus ở cấp thành phần.

### 6.4. Tại sao cần object của từng lượt?

Xét chuỗi hành động:

```text
Lượt A bắt đầu
  → hủy A
  → lượt B bắt đầu
  → một callback còn giữ tham chiếu của A được gọi
```

Nếu callback chỉ thực hiện `form.inert = false`, nó có thể mở form trong lúc B đang chạy. Hàm `finish()` kiểm tra `currentRun !== run`, nên object của A không còn quyền thay đổi giao diện của B.

`clearTimeout()` là cách hủy bộ hẹn giờ của ví dụ. So sánh object là lớp bảo vệ logic bổ sung cho quyền sở hữu lượt. Khi đổi sang Fetch, việc hủy có thể dùng `AbortController`, nhưng vẫn nên xác định kết quả thuộc lượt nào trước khi cập nhật UI. Không được coi việc gửi tín hiệu abort là bằng chứng rằng mọi callback liên quan đã biến mất.

### 6.5. Tại sao lưu cả giá trị aria-busy cũ?

Trước lượt chạy, `aria-busy` có thể chưa tồn tại hoặc có một giá trị sẵn. Ví dụ lưu bằng `getAttribute()`, nhờ đó phân biệt được vắng mặt với chuỗi `"false"`. Khi trả trạng thái, nó phục hồi đúng hình thức trước đó thay vì luôn gán một giá trị mới.

Với `inert`, ví dụ từ chối bắt đầu nếu form đã có thuộc tính này. Nó không tự cho mình quyền mở một vùng vốn đã khóa vì lý do khác. Khi đã nhận lượt, hợp đồng vẫn yêu cầu không có bộ điều khiển thứ hai cùng sửa các thuộc tính của form.

Nếu nhiều tác vụ thật sự cùng cần khóa một vùng, hãy để một bộ quản lý trung tâm giữ tập các lý do hoặc token khóa. Chỉ mở vùng khi không còn lý do nào. Không dùng hai câu lệnh độc lập `taskA.finally(() => region.inert = false)` và `taskB.finally(() => region.inert = false)` rồi mong chúng tự phối hợp.

## 7. Đừng biến inert thành một cam kết không có thật

### 7.1. Không phải ranh giới bảo mật hay cơ chế phân quyền

Không đưa nội dung bí mật vào DOM rồi dùng `inert` để “bảo vệ”. Không thay kiểm tra quyền ở máy chủ bằng một vùng giao diện không tương tác. Người dùng có thể thay thuộc tính qua công cụ phát triển; mã đang chạy trong trang vẫn có thể đọc và sửa dữ liệu mà nó được quyền truy cập.

Thí nghiệm cục bộ sau chỉ dùng một nút tách rời, không gây thao tác ngoài trang:

```js
const box = document.createElement("div");
const button = document.createElement("button");
button.type = "button";
box.append(button);
box.inert = true;

let count = 0;
button.addEventListener("lesson-probe", () => {
  count += 1;
});

button.dispatchEvent(new Event("lesson-probe"));
console.log(count); // 1
```

Đây là sự kiện do script phát, không phải thao tác người dùng được trình duyệt định tuyến qua con trỏ hay bàn phím. `dispatchEvent()` có cơ chế dispatch riêng; không dùng nó để kết luận rằng người dùng thật bấm được vùng inert. [DOM Standard: dispatchEvent](https://dom.spec.whatwg.org/#dom-eventtarget-dispatchevent).

Cũng không đảo ngược suy luận: việc người dùng không bấm được không có nghĩa mọi đường gọi hàm nghiệp vụ đã bị chặn. Điều kiện hợp lệ của hành động vẫn thuộc logic ứng dụng.

### 7.2. Không mặc định hủy mọi hoạt động nền

Nếu vùng có animation, âm thanh, Web Worker, bộ hẹn giờ hoặc yêu cầu mạng, hãy định nghĩa vòng đời của chúng riêng. Ví dụ bài này tự hủy timer khi nhận nút hủy. Không có lệnh tổng quát nào trong `form.inert = true` thay cho logic đó.

Đặc biệt, chỉ gỡ lớp phủ mà quên `inert = false` sẽ tạo một biểu mẫu nhìn bình thường nhưng không dùng được. Chỉ gỡ `inert` mà quên lớp phủ lại tạo trạng thái ngược lại. Một hàm kết thúc chung giảm nguy cơ hai phần này lệch nhau.

### 7.3. Không khóa văn bản vẫn cần đọc

Một trạng thái “không được sửa” chưa chắc là “không được tiếp cận”. Nếu người dùng phải đọc hướng dẫn, so sánh số liệu hoặc sao chép một mã, việc làm cả vùng inert có thể loại bỏ chính khả năng họ cần.

Trong trường hợp đó hãy thay đổi thiết kế: giữ vùng thông tin đọc được ở ngoài, chỉ vô hiệu hóa hành động không hợp lệ, hoặc dùng trạng thái chỉ đọc của loại điều khiển phù hợp. Đừng cố khắc phục bằng một phần tử con `inert = false` dưới tổ tiên vẫn inert.

## 8. Quan hệ với dialog và các thành phần khác

### 8.1. Modal không chỉ là “nền inert”

Với native `<dialog>` mở bằng `showModal()`, trình duyệt áp dụng cơ chế làm phần còn lại của tài liệu inert; dialog modal có quy tắc thoát inertness của tổ tiên. Gắn `inert` trực tiếp lên dialog lại là chuyện khác. Không suy diễn quy tắc đặc biệt này cho một `div` tự vẽ. [HTML Standard: modal dialogs and inert subtrees](https://html.spec.whatwg.org/multipage/interaction.html#modal-dialogs-and-inert-subtrees).

Một modal còn cần tên truy cập được, đích focus ban đầu, đường đóng và cách trả focus hợp lý. WAI-ARIA APG mô tả đường đi Tab bên trong modal và hành vi đóng, trả focus. Bật `aria-modal="true"` trên một phần tử tự tạo không tự cài đặt những hành vi đó. [WAI-ARIA APG: Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Bài này không xây dựng modal tùy chỉnh và không cài focus trap. Liên kết ghi chú ở ngoài vẫn dùng được trong lúc form bị khóa, nên bản xem trước của bài không phải một tình huống modal.

### 8.2. Ngăn kéo và nội dung ngoài màn hình

Với một ngăn điều hướng đang đóng bằng transform, cần kiểm tra xem liên kết bên trong còn xuất hiện trong đường Tab hay không. Nếu thiết kế cần giữ DOM để chuyển động, `inert` có thể là một phần của trạng thái đóng. Khi mở lại, phải phối hợp với trạng thái hiển thị và focus.

Đừng lấy đoạn `panel.inert = !open` làm toàn bộ bộ điều khiển ngăn kéo. Hãy xác định thêm: nút mở ở đâu, thông tin mở/đóng công bố thế nào, khi đóng trong lúc focus đang ở bên trong thì focus đi đâu, và có cần modal hay chỉ disclosure không.

### 8.3. Nhiều vùng độc lập

Không khóa cả trang chỉ vì một bảng đang xử lý. Trong nền tảng học tập, người học có thể vẫn cần mở mục lục, đọc mô tả bài hoặc hủy tiến trình. Thu hẹp vùng inert giúp hợp đồng dễ hiểu và kiểm thử được.

Ngược lại, cũng không nên tách thành hàng chục phần tử inert riêng nếu chúng thật sự cùng là một vùng có một vòng đời. Hãy chọn biên giới từ ý nghĩa của công việc, rồi mới ánh xạ sang cây DOM.

## 9. Kiểm thử: phải quan sát hơn một thuộc tính

Các bước sau là **kế hoạch kiểm thử dành cho người học**, không phải tuyên bố ví dụ đã đạt trên mọi trình duyệt hoặc trình đọc màn hình.

### 9.1. Ma trận thao tác thủ công

| Ca | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Ban đầu | Dùng Tab/Shift+Tab qua trang | Các trường, select, checkbox và nút tạo dùng được; nút hủy bỏ qua vì disabled |
| Bắt đầu từ input | Nhập tên, nhấn Enter | Nếu dữ liệu hợp lệ, focus rời form sang nút hủy trước khi vùng khóa |
| Bắt đầu từ nút | Tab đến nút tạo, nhấn Enter hoặc Space | Có chỉ báo focus ở nút hủy, thông báo tiến trình ở ngoài |
| Đang chạy | Tab và Shift+Tab, thử con trỏ vào form | Không đi vào điều khiển của form; liên kết bên ngoài vẫn hoạt động |
| Thành công | Không rời nút hủy, chờ kết thúc | Form mở lại; focus trả về đích đã lưu, kết quả cập nhật |
| Hủy | Bắt đầu rồi kích hoạt nút hủy | Mở lại ngay; kết quả trước đó không bị ghi đè bởi lượt đã hủy |
| Lỗi mô phỏng | Chọn checkbox lỗi và chạy | Có thông báo lỗi, form được mở lại và có thể thử lại |
| Người dùng đi nơi khác | Trong lúc chạy, Tab sang liên kết | Kết thúc không giành focus khỏi vị trí người dùng đã chọn |
| Chạy lại nhanh | Hủy A rồi bắt đầu B | B không bị callback cũ mở sớm |
| Dữ liệu không hợp lệ | Xóa tên rồi submit | Constraint validation bình thường; không bắt đầu lượt mô phỏng |
| Sau nhiều lượt | Chạy xen kẽ thành công, hủy, lỗi | Không còn inert, lớp phủ hoặc aria-busy bị bỏ quên |

Trên một số hệ điều hành và cấu hình trình duyệt, cách Tab đi qua các loại điều khiển phụ thuộc thiết lập bàn phím. Ghi rõ môi trường và thiết lập khi báo lỗi, thay vì chỉ viết “Tab không chạy”.

### 9.2. Công nghệ hỗ trợ và accessibility tree

Dùng công cụ kiểm tra accessibility tree của trình duyệt để xem vùng form khi đang inert và khi đã khôi phục. Sau đó dùng tổ hợp trình duyệt, hệ điều hành và trình đọc màn hình mà sản phẩm thực sự hỗ trợ để kiểm tra:

- Tên và vai trò của các điều khiển ngoài vùng có rõ không?
- Thông báo đang chạy, lỗi, hủy và hoàn tất có được tiếp nhận hợp lý không?
- Người dùng có hiểu lý do biểu mẫu tạm ngừng không?
- Sau khi mở lại, điều khiển có quay lại khả năng điều hướng không?
- Thao tác đọc không dùng Tab có đưa tới nội dung đang tạm ngừng một cách gây nhầm lẫn không?
- Tín hiệu hiển thị có còn rõ ở zoom cao, chế độ tương phản hoặc forced colors không?

Không dùng một ảnh chụp accessibility tree làm bằng chứng toàn bộ trải nghiệm đọc đã đúng. Cũng không đánh đồng “thuộc tính đã đổi” với “mọi thông báo đều đã được người dùng nghe”.

### 9.3. Kiểm tra DOM tự động được gì?

Sau một lượt đã kết thúc, có thể quan sát trực tiếp:

```js
const form = document.querySelector("#options");

console.assert(form.inert === false, "Form chưa được mở lại");
console.assert(
  document.querySelector("#cover").hidden === true,
  "Lớp phủ chưa được gỡ"
);
console.assert(
  document.querySelector("#cancel").disabled === true,
  "Nút hủy chưa trở về trạng thái nghỉ"
);
console.assert(
  !form.hasAttribute("aria-busy"),
  "aria-busy chưa trở về trạng thái ban đầu của ví dụ"
);
```

Các assertion này phụ thuộc trạng thái khởi tạo trong tệp mẫu: form ban đầu không có `aria-busy` và không inert. Với thành phần khác, cần so sánh snapshot trước/sau thay vì mặc định mọi giá trị phải là false hoặc vắng mặt.

Môi trường mô phỏng DOM có thể kiểm tra token lượt, chuỗi trạng thái, việc hủy timer và nhánh khôi phục thuộc tính. Nó không chứng minh cơ chế inert native, hit testing, thứ tự Tab thực tế, chuyển focus của trình duyệt hay trải nghiệm trình đọc màn hình.

Nếu dùng công cụ tự động hóa trình duyệt, ưu tiên thao tác bàn phím và con trỏ thật của công cụ cho bài kiểm tra tương tác. `dispatchEvent()`, gọi thẳng handler hoặc sửa `activeElement` trong mock không thay thế những thao tác đó.

### 9.4. Feature detection không phải chứng nhận trải nghiệm

Ví dụ dùng:

```js
const supportsInert = "inert" in HTMLElement.prototype;
```

Nếu không có API, nó không giả vờ đã khóa vùng; nút tạo bị disabled và có giải thích. Form vẫn có thể hiển thị để đọc và thay đổi dữ liệu mẫu, nhưng mô phỏng khóa không chạy.

Với sản phẩm cần hỗ trợ môi trường cũ, hãy chọn yêu cầu trình duyệt, chiến lược nâng cấp hoặc polyfill đã được đánh giá. Không quảng bá một polyfill tự viết bằng cách chỉ đổi `tabindex` là tương đương đầy đủ với inert. Cần kiểm tra riêng nội dung sinh động, focus theo chương trình, Shadow DOM, accessibility tree và dọn dẹp trạng thái.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gán `inert="false"` mà vùng vẫn khóa | Thuộc tính boolean vẫn hiện diện | Gỡ thuộc tính hoặc gán `region.inert = false`; kiểm tra lại trạng thái nguồn |
| Chỉ đặt `pointer-events: none` hay phủ lớp mờ | Mới xử lý một phần tương tác; đường bàn phím vẫn có thể đi vào | Dùng inert cho đúng vùng, đồng thời giữ thông báo ngoài vùng và thử bàn phím thật |
| Đặt nút hủy hoặc câu lỗi cần đọc trong form inert | Đường thoát và lý do bị khóa theo form | Chuyển chúng thành phần tử anh em; không khóa cả `main` |
| Làm inert khi focus vẫn nằm trong form | Ứng dụng chưa xác định nơi tiếp tục thao tác | Bật và focus nút hủy, xác nhận thành công rồi mới nhận lượt |
| Chỉ mở lại ở nhánh thành công | Lỗi hoặc hủy để lại form bị khóa vĩnh viễn | Cho mọi kết quả đi qua `finish()`, phục hồi inert, busy và lớp phủ cùng nhau |
| Callback A mở lại form khi B đang chạy | Một biến boolean không xác định ai sở hữu kết quả | So sánh token/object lượt trước mọi thay đổi UI; callback cũ chỉ được bỏ qua |
| Luôn trả focus về input sau khi xong | Giành lại focus dù người dùng đã chọn đọc ghi chú | Chỉ trả khi focus vẫn ở nút hủy; thử đích cũ rồi mới dùng dự phòng |
| Hai tác vụ tự gán `inert = false` độc lập | Lượt xong trước có thể mở vùng của lượt còn lại | Một bộ quản lý giữ token khóa và trạng thái ban đầu; tập rỗng mới khôi phục |

Các lỗi về dữ liệu biểu mẫu và ranh giới bảo mật cần được sửa tại đúng tầng như phần 4 và 7 đã phân tích, không chữa bằng một thuộc tính ARIA khác.

## Bài thực hành

Các bài độc lập dưới đây dùng dữ liệu giả lập và bản sao cục bộ của tệp mẫu. Giải xong hãy mở đáp án để đối chiếu; không cần máy chủ hay dịch vụ bên ngoài.

### Bài 1: sửa một biên giới sai

Một lập trình viên chuyển `inert` từ form lên `main` để “khóa chắc hơn”.

1. Liệt kê các thành phần trong tệp mẫu bị khóa ngoài ý muốn.
2. Giải thích vì sao nút hủy không còn là đường thoát.
3. Nộp cây DOM tối thiểu thể hiện trạng thái, nút hủy, form, lớp phủ và kết quả; đánh dấu đúng một vùng cần tạm dừng.

Không cần viết lại toàn bộ HTML. Cây phải cho thấy quan hệ cha/con, không chỉ danh sách tên.

### Bài 2: thêm một điều khiển mới

Trong form, thêm `textarea` có nhãn “Ghi chú bản xem trước”, `id="preview-note"`, `name="note"`, giá trị thử là “Ôn DOM\nThử bàn phím”.

Yêu cầu đầu ra:

- Chụp ghi chú cùng dữ liệu của lượt; hiển thị nguyên xuống dòng như văn bản khi thành công.
- Không thêm vòng lặp gán tabindex cho textarea.
- Dữ liệu đã nhập còn nguyên sau lỗi và hủy; kết quả cũ không bị thay bằng kết quả của lượt hủy.
- Nộp phần HTML và phần thay đổi snapshot/kết quả, kèm ba ca đối chiếu thành công, lỗi, hủy.

Enter trong textarea thường là xuống dòng. Dùng Tab đến nút tạo rồi kích hoạt, không chiếm Enter để giả lập hành vi của input một dòng.

### Bài 3: đích trả focus đã bị gỡ

Trong bản sao dùng để thử, bắt đầu lượt từ nút tạo. Trong lúc chờ, mô phỏng mã ứng dụng gỡ chính nút tạo khỏi DOM, không gỡ nút hủy hay tiêu đề.

Nộp kết quả dự kiến cho hai ca:

- Focus vẫn ở nút hủy khi kết thúc.
- Người dùng đã Tab đến liên kết ghi chú trước khi kết thúc.

Giải thích nhánh nào của `restoreFocus()` chạy và thời điểm mở lại form. Đây là tình huống mở rộng; tệp mẫu gốc không tự xóa điều khiển khi chạy. Nếu mô phỏng bằng DOM mock, phải ghi rõ chưa chứng minh focus native.

### Bài 4: hai lý do cùng khóa

Thiết kế bằng mã giả một bộ quản lý có `acquire(reason)` trả về hàm `release()` cho mỗi lượt. Giả định vùng không nằm dưới tổ tiên inert, có một nơi điều phối focus, và không có tác nhân ngoài bộ quản lý sửa inert.

Yêu cầu:

- A và B có token riêng kể cả khi dùng cùng chuỗi reason.
- Release A hai lần không xóa token B.
- Vùng chỉ khôi phục khi token cuối cùng được release.
- Lưu đúng giá trị thuộc tính inert trước lần acquire đầu; nếu vốn inert thì sau cùng vẫn inert.
- Không tự focus từ mỗi hàm release.
- Nộp mã giả và bảng trạng thái cho chuỗi acquire A → acquire B → release A → release A → release B; thử cả trạng thái đầu có và không có inert.

Đây là bài sở hữu trạng thái UI, không phải công cụ phân quyền hay cách mở vùng chịu inert của tổ tiên.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**1. Biên giới cần thu hẹp.** Đặt inert trên main làm tiêu đề, thông báo, nút hủy, liên kết ghi chú, kết quả và form cùng thuộc vùng tạm ngừng. Không còn nút hủy dùng được để kết thúc sớm. Một cây phù hợp:

```text
main
├─ h1: đích focus dự phòng
├─ notice
│  ├─ status
│  ├─ button: hủy
│  └─ link: ghi chú
├─ section: tùy chọn
│  └─ panel-shell
│     ├─ form: chỉ nhánh này nhận inert khi chạy
│     └─ cover: biểu diễn thị giác, không tương tác
├─ section: kết quả
└─ section: ghi chú
```

Cây này khớp vòng đời của tác vụ: chỉ đầu vào tạm dừng, còn lý do, đường hủy và nơi đọc tiếp vẫn ở ngoài.

**2. Chụp dữ liệu thay vì đọc muộn.** HTML bổ sung nằm trong form:

```html
<label class="field" for="preview-note">
  Ghi chú bản xem trước
  <textarea id="preview-note" name="note">Ôn DOM
Thử bàn phím</textarea>
</label>
```

Thêm `note: String(data.get("note") ?? "")` vào `run.data` lúc bắt đầu. Trong nhánh thành công, nối `"\nGhi chú: " + run.data.note` vào chuỗi gán cho `result.textContent`. Có thể cho textarea dùng `font: inherit` và kiểu ô nhập trong CSS; không cần một cơ chế tabindex riêng.

Thành công phải hiện hai dòng ghi chú; lỗi chỉ đổi thông báo và giữ kết quả trước; hủy cũng giữ kết quả trước và callback cũ không được ghi đè. Cả ba ca giữ giá trị textarea vì không nhánh nào reset form. Chụp vào snapshot tránh việc mã khác sửa giá trị giữa lượt làm kết quả mất nhất quán.

**3. Hai kết quả focus khác nhau.** Nếu còn ở nút hủy, `finish()` mở form trước rồi gọi `restoreFocus()`. Đích cũ không còn `isConnected`, nên hàm dùng tiêu đề ngoài form; sau đó mới disabled nút hủy. Nếu người dùng đã tới liên kết, `shouldRestoreFocus` là false: không thử đích cũ, không focus tiêu đề, liên kết giữ vị trí hiện tại. Kiểm thử phải phân biệt hai ca này vì cùng một sự kiện xóa DOM nhưng ý định hiện tại của người dùng khác nhau.

**4. Token là định danh, reason chỉ là nhãn.** Mã giả sau chỉ lo thuộc tính của vùng; bộ điều phối riêng phải chuyển focus an toàn trước khi gọi acquire đầu tiên:

```text
tokens := tập rỗng
previous := chưa chụp

acquire(reason):
    nếu tokens rỗng:
        previous := region.getAttribute("inert")
    token := object mới chứa reason
    thêm token vào tokens
    đặt region.inert = true
    released := false

    trả về release():
        nếu released: kết thúc
        released := true
        xóa đúng token khỏi tokens
        nếu tokens không rỗng: kết thúc
        nếu previous là null:
            gỡ thuộc tính inert của region
        ngược lại:
            đặt thuộc tính inert về previous
        xóa snapshot previous
```

| Bước | Token còn giữ | Nếu ban đầu không có inert | Nếu ban đầu có inert |
| --- | --- | --- | --- |
| Acquire A | A | Inert | Inert |
| Acquire B | A, B | Inert | Inert |
| Release A | B | Inert | Inert |
| Release A lần nữa | B | Inert | Inert |
| Release B | Rỗng | Gỡ inert | Khôi phục giá trị ban đầu, vẫn inert |

Lưu giá trị bằng getAttribute phân biệt vắng mặt với chuỗi rỗng; cờ released làm release có tính lặp an toàn. Một reason trùng tên không được coi là cùng token, nếu không lượt A có thể giải phóng phần của B.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào nên chọn disabled cho một nút thay vì làm cả vùng inert?
2. Vì sao `inner.inert === false` chưa chứng minh một nút bên trong đang dùng được?
3. Có thể suy ra những trường nào nằm trong FormData chỉ bằng việc quan sát vùng inert không?
4. Vì sao thông báo tiến trình cần ở ngoài form inert, kể cả khi form đã có aria-busy?
5. Vì sao hủy bộ hẹn giờ và kiểm tra token là hai trách nhiệm khác nhau?
6. Nếu một mock kiểm tra thuộc tính và chuỗi callback đều đạt, điều gì còn cần thử bằng trình duyệt và công nghệ hỗ trợ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chọn disabled khi một điều khiển HTML có hỗ trợ nó chưa được dùng, còn phần khác vẫn phải tiếp cận được. Khóa cả vùng sẽ mở rộng phạm vi không cần thiết và có thể làm mất hướng dẫn hay đường hủy.
2. Thuộc tính phản chiếu trạng thái riêng của phần tử, không tổng hợp tổ tiên hay toàn bộ khả năng tương tác. Cần xem biên giới vùng và trạng thái thực tế, không chỉ một phép đọc property.
3. Không. Hợp đồng dữ liệu, name và các quy tắc điều khiển quyết định entry; inert không phải bộ lọc dữ liệu gửi đi.
4. Nội dung quan trọng cho việc dùng phần còn lại không được khóa cùng vùng. Busy là thông tin ngữ nghĩa về cập nhật, không tạo đường thông báo bên ngoài hay tự vô hiệu hóa thao tác.
5. Hủy timer ngừng lịch gọi của cơ chế mô phỏng; token xác định callback còn được cập nhật lượt hiện tại không. Callback cũ được giữ ở nơi khác vẫn phải bị bỏ qua sau khi lượt mới nhận quyền sở hữu.
6. Còn cơ chế inert native, hit testing, Tab/Shift+Tab, focus thực, cây khả năng tiếp cận và việc người dùng tiếp nhận thông báo. Mock chỉ chứng minh các nhánh logic đã mô phỏng, không chứng minh những hành vi nền tảng này.

</details>

## Checklist trước khi xuất bản

- [ ] Biên giới inert chỉ bao vùng cần tạm ngừng; tiêu đề, trạng thái, nút hủy và ghi chú nằm ngoài.
- [ ] Có chỉ báo thị giác rõ cho vùng tạm ngừng, không dùng màu đơn độc để giải thích trạng thái.
- [ ] Dùng boolean thật hoặc thao tác có/vắng thuộc tính, không dùng chuỗi false để mở lại.
- [ ] Focus rời form trước khi inert; nếu không chuyển được thì không nhận lượt.
- [ ] Dữ liệu được chụp đúng đầu lượt và kết quả được gán như văn bản.
- [ ] Thành công, lỗi và hủy đều phục hồi inert, aria-busy, lớp phủ và nút hủy.
- [ ] Callback cũ không sửa UI của lượt mới; release hoặc kết thúc lặp không phá trạng thái.
- [ ] Chỉ trả focus khi chính sách cho phép; đã thử đích cũ bị gỡ và người dùng đi nơi khác.
- [ ] Chỉ một bộ điều khiển làm chủ thuộc tính, hoặc có hợp đồng nhiều token được kiểm tra.
- [ ] Nhánh API không hỗ trợ có giải thích thật, không tuyên bố đã khóa bằng một mock/polyfill chưa đánh giá.
- [ ] Đã chạy hoặc ghi rõ chưa chạy ma trận bàn phím, con trỏ, zoom/forced colors và tổ hợp trình duyệt/AT mục tiêu.
- [ ] Tài liệu không mô tả inert là phân quyền, bộ lọc FormData hay lệnh hủy hoạt động nền.

## 10. Chốt lại quyết định thiết kế

Trước khi thêm `inert`, hãy hoàn thành ba câu:

> Vùng này tạm ngừng vì…  
> Trong lúc đó, người dùng vẫn có thể…  
> Khi hoàn tất, lỗi hoặc hủy, giao diện sẽ…

Một lời giải tốt không dừng ở `region.inert = true`. Nó có biên giới đúng, lý do được công bố ở nơi còn tiếp cận được, đường thoát không bị khóa, đích focus rõ ràng và đường khôi phục dùng chung.

Trong ví dụ của bài, **trạng thái ứng dụng quyết định vòng đời; inert thực thi trạng thái tương tác của một vùng; thông báo và focus giúp người dùng hiểu và tiếp tục công việc**. Ba phần này phải đi cùng nhau, nhưng không thay thế nhau.

## Tài liệu tham khảo

- [HTML Standard: inert và inert subtrees](https://html.spec.whatwg.org/multipage/interaction.html#inert-subtrees): Tra phạm vi flat tree, tác động của inert và ngoại lệ dialog modal.
- [HTML Standard: cú pháp thuộc tính boolean](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes): Đối chiếu ý nghĩa có/vắng thuộc tính và vì sao chuỗi false không tắt inert.
- [HTML Standard: disabled và hạ tầng biểu mẫu](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fe-disabled): Phân biệt quy tắc của điều khiển disabled với vòng đời vùng giao diện.
- [WebKit: Non-interactive Elements with the inert attribute](https://webkit.org/blog/12578/non-interactive-elements-with-the-inert-attribute/): Xem giải thích từ nhóm triển khai về focus, con trỏ, lựa chọn văn bản và dấu hiệu thị giác; không dùng bảng hỗ trợ lịch sử của bài làm dữ liệu phiên bản hiện tại.
- [WAI-ARIA 1.2: aria-hidden](https://www.w3.org/TR/wai-aria-1.2/#aria-hidden) và [aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy): Tra ngữ nghĩa accessibility và cập nhật vùng, không coi ARIA là cơ chế khóa tương tác.
- [WAI-ARIA APG: Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): Đối chiếu yêu cầu focus, thao tác bàn phím và đường đóng khi lựa chọn thiết kế thật sự là modal.
- [CSS Shadow Module Level 1: flat tree](https://drafts.csswg.org/css-shadow-1/#flat-tree): Tra khái niệm cây phẳng khi có Shadow DOM/slot; đây là Editor’s Draft, không phải chứng nhận ứng dụng đã hỗ trợ mọi cấu trúc shadow.
- [DOM Standard: dispatchEvent](https://dom.spec.whatwg.org/#dom-eventtarget-dispatchevent): Phân biệt phát sự kiện bằng script với thao tác người dùng do trình duyệt định tuyến.
