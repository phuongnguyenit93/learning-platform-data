# Duy trì thứ tự tab và sử dụng tabindex đúng mục đích


> **Trọng tâm bài học:** Duy trì hành trình Tab theo thứ tự tác vụ có nghĩa và phân biệt điểm dừng tuần tự với đích được chuyển focus bằng mã. **Nguyên tắc cốt lõi:** Ưu tiên HTML gốc, không dùng `tabindex` dương để vá bố cục và chỉ chuyển focus khi hành động của người dùng cần một vị trí tiếp tục rõ ràng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt khả năng nhận focus, thứ tự Tab và cách trình đọc màn hình duyệt nội dung.
- Chọn giữa không khai báo `tabindex`, giá trị `0` và `-1` cho một yêu cầu giao diện cụ thể.
- Sửa hành trình bàn phím lệch tác vụ bằng DOM và bố cục thay vì ưu tiên bằng số dương.
- Tạo một đích tóm tắt có thể nhận focus sau hành động xem, kèm đường quay lại vùng nhập liệu.
- Xử lý trường hợp tên trống, thiếu JavaScript hoặc phần tử đang có focus bị xóa trong một ví dụ ngoại tuyến.
- Thiết kế kiểm thử riêng cho cấu trúc mã, bàn phím trong trình duyệt và công nghệ hỗ trợ.

Một trang học trực tuyến có thể dùng chuột rất thuận tiện nhưng lại khó sử dụng bằng bàn phím: người học đang nhập tên thì lần nhấn `Tab` tiếp theo đưa họ đến nút cuối trang, rồi quay lại một liên kết trên đầu trang. Lỗi thường nằm ở thứ tự nội dung hoặc ở những giá trị `tabindex` được thêm để “sửa nhanh” giao diện.

Bài học này tập trung vào hành trình đó trong ứng dụng JavaScript chạy trên trình duyệt: xây dựng DOM theo trình tự hợp lý, chỉ thêm điểm dừng bàn phím khi có lý do và chuyển focus bằng mã khi hành động của người dùng thực sự cần điều đó. Bạn cần biết HTML cơ bản, cách chọn phần tử DOM và `addEventListener()`.

## Phân biệt ba việc thường bị gọi chung là focus

- **Nhận focus:** một phần tử trở thành nơi tiếp nhận tương tác bàn phím hiện tại.
- **Nằm trong thứ tự điều hướng tuần tự:** người dùng có thể đi tới phần tử trong hành trình thường dùng `Tab`, đi ngược bằng `Shift+Tab`.
- **Đọc nội dung bằng công nghệ hỗ trợ:** trình đọc màn hình còn có các lệnh duyệt tiêu đề, vùng, văn bản và liên kết. Hành trình đọc này không đồng nhất với hành trình Tab.

Ví dụ, một tiêu đề tóm tắt có thể nhận focus sau một lệnh “Xem tóm tắt” nhưng không cần trở thành điểm dừng ở mọi lần người học đi qua trang. Ngược lại, ô nhập tên cần có mặt trong hành trình bàn phím thông thường.

Đừng biến mọi đoạn văn thành điểm dừng để trình đọc màn hình đọc được chúng. Mục tiêu là người học tiếp cận nội dung có cấu trúc và thao tác hiệu quả, không phải nhấn Tab qua từng câu.

[WCAG 2.4.3 về thứ tự focus](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html) yêu cầu thứ tự điều hướng giữ được ý nghĩa và khả năng thao tác. Không phải mọi giao diện đều chỉ có một thứ tự đúng, cũng không có quy tắc chung bắt focus phải đi chính xác theo từng tọa độ trên màn hình.

## Bắt đầu bằng HTML và thứ tự DOM

Trong một tài liệu HTML thông thường, hãy để liên kết có `href`, nút và trường biểu mẫu sử dụng hành vi bàn phím sẵn có. Không cần thêm `tabindex="0"` cho mọi nút.

```html
<section aria-labelledby="profile-title">
  <h2 id="profile-title">Thông tin học viên</h2>

  <label for="display-name">Tên hiển thị</label>
  <input id="display-name" name="displayName" autocomplete="nickname">

  <label for="study-session">Buổi học</label>
  <select id="study-session" name="studySession">
    <option value="morning">Buổi sáng</option>
    <option value="evening">Buổi tối</option>
  </select>

  <button type="button">Xem tóm tắt</button>
</section>
```

Thứ tự tác vụ ở đây là nhập tên, chọn buổi rồi xem lại. Tiêu đề và nhãn cung cấp ngữ cảnh; chúng không cần là các điểm dừng Tab riêng.

Khi nội dung thay đổi trên máy tính và điện thoại, hãy kiểm tra lại chính tác vụ đó. Dùng `order` trong Flexbox, `grid-area`, định vị tuyệt đối hoặc `row-reverse` có thể tạo bố cục nhìn khác thứ tự DOM. Đừng giả định thứ tự focus tự động đổi theo hình ảnh. Cách sửa dễ duy trì là tổ chức DOM hợp lý rồi thiết kế bố cục quanh cấu trúc đó, không đánh số Tab cho từng ô. [Kỹ thuật C27 của WAI](https://www.w3.org/WAI/WCAG22/Techniques/css/C27) trình bày việc giữ thứ tự DOM và thứ tự thị giác thống nhất.

**Ví dụ quyết định thiết kế:** nếu thẻ “Thông tin cá nhân” phải hoàn thành trước thẻ “Lịch học”, hãy đặt cả hai nhóm theo quan hệ này trong nguồn HTML. Đừng đặt nút của thẻ thứ hai chen giữa hai ô của thẻ thứ nhất chỉ vì CSS khiến chúng nằm trên cùng một hàng.

## Đọc đúng ý nghĩa của tabindex

`tabindex` trong HTML nhận giá trị số nguyên. Các trường hợp cần nhớ:

| Cách dùng | Ý nghĩa thực dụng |
|---|---|
| Không khai báo | Giữ quyết định mặc định theo loại phần tử, nền tảng và trình duyệt. |
| `tabindex="0"` | Cho một phần tử tham gia điều hướng tuần tự ở vị trí tự nhiên trong phạm vi điều hướng của nó. |
| `tabindex="-1"` | Cho phép nhận focus, thường không tham gia hành trình Tab thông thường; phù hợp với đích được focus bằng mã. |
| `tabindex="1"`, `"2"`… | Đặt ưu tiên trước nhóm mặc định/`0` trong cùng phạm vi; số nhỏ đi trước số lớn. Không dùng để sửa bố cục. |

Các quy tắc chính xác có phạm vi điều hướng và ngoại lệ theo người dùng/nền tảng; đặc biệt, đừng coi giá trị âm là một hàng rào tuyệt đối. [HTML Living Standard: tabindex](https://html.spec.whatwg.org/multipage/interaction.html#the-tabindex-attribute) là nguồn chuẩn cho các quy tắc này.

### Giá trị 0 không biến một div thành nút

```html
<!-- Không dùng cách này chỉ để có một nút. -->
<div tabindex="0" onclick="console.log('Mở phần gợi ý')">
  Mở phần gợi ý
</div>

<!-- Đúng loại phần tử cho một hành động. -->
<button type="button">Mở phần gợi ý</button>
```

Trong phiên bản thứ nhất, khả năng nhận focus chưa cung cấp đầy đủ ngữ nghĩa và hành vi kích hoạt của một nút. Với hành động thông thường, chọn phần tử gốc giúp tránh phải tự viết các quy ước bàn phím. Tham khảo [hướng dẫn tabindex của MDN](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex).

Giá trị `0` có thể cần khi thiết kế một thành phần tùy biến thực sự, nhưng khi đó bạn còn phải xác định vai trò, tên truy cập và các phím tương tác. “Tab tới được” chỉ là một phần của công việc.

### Giá trị -1 không có nghĩa là vô hiệu hóa

```html
<h2 id="result-title" tabindex="-1">Tóm tắt kế hoạch</h2>
```

```js
const resultTitle = document.getElementById("result-title");
// Chỉ gọi trong một hành động có chủ đích, không chạy ngay lúc tải trang.
function showResultLocation() {
  resultTitle.focus();
}
```

Ví dụ này tạo một đích focus không phải là nút. Đừng thay trường nhập đang cần dùng bằng `tabindex="-1"` rồi cho rằng người dùng bàn phím vẫn dễ tìm thấy nó.

Cũng đừng dùng thuộc tính này như cơ chế phân quyền, khóa thao tác hoặc che nội dung. Nó không loại phần tử khỏi DOM hay ngăn mọi cách tương tác. Nếu một nút thực sự chưa dùng được, hãy cân nhắc trạng thái `disabled` của nút cùng lời giải thích thích hợp, thay vì chỉ bỏ nút khỏi hành trình Tab.

### Số dương tạo ra món nợ bảo trì

```html
<!-- Phản ví dụ, không chép vào giao diện thực hành. -->
<a href="#help" tabindex="3">Hướng dẫn</a>
<input aria-label="Tên hiển thị" tabindex="1">
<button type="button" tabindex="2">Xem tóm tắt</button>
```

Trong trường hợp tài liệu đơn giản này, nhóm đánh số sẽ đi theo `1 → 2 → 3`, không theo thứ tự xuất hiện trong nguồn. Khi thêm một trường mới, người viết phải sửa các con số ở nhiều nơi; khi ghép hai thành phần độc lập, mỗi thành phần có thể cùng bắt đầu từ `1`.

**Cách sửa:** bỏ các số dương, đưa nhãn và trường về cấu trúc phù hợp rồi sắp xếp DOM theo tác vụ. Không đổi cả trang thành `tabindex="0"`: những phần tử vốn đã tương tác không cần khai báo thừa, còn văn bản tĩnh không tự nhiên trở thành điều khiển.

## Chỉ chuyển focus khi có lý do rõ ràng

Trong bài thực hành dưới đây, người dùng chủ động chọn “Xem tóm tắt”, vì vậy đưa focus tới tiêu đề kết quả là một lựa chọn thiết kế có chủ đích. Trái lại, không nên kéo focus khỏi ô tên chỉ vì một bộ đếm thời gian vừa cập nhật nội dung khác.

Trước một lời gọi `.focus()`, trả lời ba câu hỏi:

1. Người dùng vừa làm gì khiến vị trí mới trở nên hợp lý?
2. Phần tử đích đã tồn tại, đang hiển thị và có thể nhận focus chưa?
3. Sau khi đến đó, người dùng tiếp tục bằng Tab hoặc quay lại tác vụ cũ ra sao?

`focus()` thường cuộn đích vào tầm nhìn. Chỉ dùng `focus({ preventScroll: true })` nếu bạn đã bảo đảm đích vẫn nhìn thấy; tránh chuyển focus ra ngoài màn hình rồi không cho trình duyệt cuộn tới. Xem [tài liệu focus() của MDN](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus).

Không dùng `blur()` như cách kết thúc tác vụ và để người dùng mất dấu vị trí. Không tự động focus mỗi khi render lại DOM hoặc mỗi lần người dùng gõ. Với cập nhật nền, mặc định giữ nguyên nơi họ đang làm việc.


### Sơ đồ quyết định khi nội dung thay đổi

Sơ đồ sau chọn chính sách focus, không phải thuật toán tìm mọi phần tử Tab tới được. Cả nhánh giữ nguyên lẫn nhánh chuyển focus đều phải được kiểm tra ở giao diện thật.

```mermaid
flowchart TD
  A["Nội dung hoặc trạng thái giao diện thay đổi"] --> B{"Người dùng yêu cầu đến vị trí mới?"}
  B -->|"Không"| C["Giữ focus tại tác vụ đang dở"]
  B -->|"Có"| D{"Đích đã tồn tại và đang hiển thị?"}
  D -->|"Chưa"| E["Hoàn tất render hoặc chọn đích dự phòng có nghĩa"]
  E --> D
  D -->|"Rồi"| F{"Đích vốn là điều khiển HTML gốc?"}
  F -->|"Có"| G["Giữ khả năng focus tự nhiên"]
  F -->|"Không, là tiêu đề đích"| H["Dùng tabindex âm cho đích có chủ đích"]
  G --> I["Cập nhật nội dung rồi gọi focus"]
  H --> I
  I --> J["Kiểm tra viền, cuộn và đường đi tiếp hoặc quay lại"]
  C --> K["Kiểm thử riêng bàn phím và công nghệ hỗ trợ"]
  J --> K
```

Nhánh “chưa” không có nghĩa là chạy một vòng lặp đồng bộ chờ DOM. Hoàn tất thay đổi giao diện trong luồng xử lý của tác vụ rồi quyết định lại; nếu tác vụ không còn hợp lệ, không tự động giành focus về sau.

## Ví dụ hoàn chỉnh: kế hoạch học có đích tóm tắt

**Bối cảnh và đầu vào:** người học có tên mặc định `An`, chọn `Buổi sáng` hoặc `Buổi tối`, rồi chủ động xem kế hoạch. Đầu ra gồm một câu tóm tắt dạng `An chọn buổi sáng.`, focus ở tiêu đề tóm tắt và một nút đưa người học về ô tên để sửa. Đây là một trang tác vụ bình thường, không phải modal hay widget tổng hợp.

Lưu toàn bộ đoạn sau thành `tab-order-demo.html` ở một thư mục thực hành riêng và mở bằng trình duyệt. Không cần thư viện, máy chủ, kết nối mạng hay dữ liệu thật. Mã không gửi biểu mẫu và không ghi dữ liệu vào bộ nhớ cục bộ.

Hai nút chỉ xuất hiện sau khi JavaScript gắn xong trình xử lý. Khi JavaScript bị tắt, nhãn, ô nhập, lựa chọn và các liên kết nội trang vẫn tồn tại; trang không hiển thị các nút không làm được gì.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành thứ tự Tab</title>
  <style>
    body {
      max-width: 44rem;
      margin: 0 auto;
      padding: 1.25rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17212b;
      background: #fff;
    }
    section {
      border-block-start: 1px solid #9ba7b4;
      margin-block-start: 1.5rem;
      padding-block-start: 0.5rem;
    }
    label { display: block; margin-block-start: 0.75rem; }
    input, select, button { font: inherit; padding: 0.4rem; }
    input, select { max-width: 100%; box-sizing: border-box; }
    button { margin-block-start: 1rem; }
    nav a { margin-inline-end: 1rem; }
    a { color: #064e9b; }
    [hidden] { display: none !important; }
    :focus { outline: 3px solid #8a2600; outline-offset: 4px; }
    h1:focus, h2:focus { background: #fff0c2; }
    .skip-link {
      position: absolute;
      inset-inline-start: -10000px;
      inset-block-start: 0.5rem;
    }
    .skip-link:focus {
      position: static;
      display: inline-block;
      padding: 0.5rem;
      background: #fff0c2;
    }
    @media (forced-colors: active) {
      :focus { outline-color: Highlight; }
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#plan-title">Bỏ qua phần giới thiệu</a>
  <header>
    <p>Phòng thực hành JavaScript trong trình duyệt</p>
    <nav aria-label="Liên kết trong bài thực hành">
      <a href="#instructions">Cách thử bằng bàn phím</a>
      <a href="#practice">Bài tập cuối trang</a>
    </nav>
  </header>

  <main>
    <h1 id="plan-title" tabindex="-1">Kế hoạch học ngắn</h1>

    <section aria-labelledby="inputs-title">
      <h2 id="inputs-title">Thông tin kế hoạch</h2>
      <label for="learner-name">Tên hiển thị</label>
      <input id="learner-name" autocomplete="nickname" value="An">

      <label for="session">Buổi học</label>
      <select id="session">
        <option value="morning">Buổi sáng</option>
        <option value="evening">Buổi tối</option>
      </select>

      <button id="preview" type="button" hidden>Xem tóm tắt</button>
    </section>

    <section aria-labelledby="summary-title">
      <h2 id="summary-title" tabindex="-1">Tóm tắt kế hoạch</h2>
      <p id="summary">Chưa cập nhật tóm tắt từ thông tin bên trên.</p>
      <button id="return-to-name" type="button" hidden>
        Quay lại ô tên
      </button>
    </section>

    <section aria-labelledby="instructions">
      <h2 id="instructions" tabindex="-1">Cách thử bằng bàn phím</h2>
      <p>
        Dùng Tab và Shift+Tab để đi qua các điều khiển.
        Kích hoạt Xem tóm tắt để đến tiêu đề kết quả.
        Tiếp tục bằng Tab để đến nút quay lại ô tên.
      </p>
    </section>

    <section aria-labelledby="practice">
      <h2 id="practice" tabindex="-1">Bài tập cuối trang</h2>
      <p>Đổi tên, chọn buổi khác rồi kiểm tra lại hành trình focus.</p>
      <a href="#plan-title">Về đầu kế hoạch</a>
    </section>
  </main>

  <script>
    "use strict";
    const nameInput = document.getElementById("learner-name");
    const session = document.getElementById("session");
    const previewButton = document.getElementById("preview");
    const returnButton = document.getElementById("return-to-name");
    const summary = document.getElementById("summary");
    const summaryTitle = document.getElementById("summary-title");

    previewButton.addEventListener("click", () => {
      const name = nameInput.value.trim() || "Bạn";
      const sessionText = session.options[session.selectedIndex].text;
      summary.textContent = `${name} chọn ${sessionText.toLowerCase()}.`;
      summaryTitle.focus();
    });

    returnButton.addEventListener("click", () => {
      nameInput.focus();
    });

    previewButton.hidden = false;
    returnButton.hidden = false;
  </script>
</body>
</html>
```

### Những quyết định cần quan sát

- **Liên kết vẫn là liên kết:** các `href="#..."` dùng điều hướng phân mảnh mặc định; mã không hủy sự kiện click hay tự thay lịch sử trang.
- **Tiêu đề đích dùng `-1`:** chúng phục vụ việc đến một vị trí có ngữ cảnh, không thêm một chuỗi điểm dừng chỉ để đọc văn bản.
- **Nút vẫn là nút:** trình xử lý `click` nhận hành động kích hoạt nút; không cần viết thêm bộ giả lập Enter/Space cho nút HTML.
- **Cập nhật trước, focus sau:** khi đến tiêu đề kết quả, đoạn tóm tắt đã có dữ liệu mới. Không thêm live region đọc trùng nội dung chỉ để chứng minh focus hoạt động.
- **Không chặn Tab:** không có vòng lặp đưa focus từ nút cuối về nút đầu. Người dùng được phép rời trang và đi tới các điều khiển của trình duyệt.
- **Không giành focus khi tải:** trang không có `autofocus` và không gọi `.focus()` ở cấp đầu của script.

Mã chọn hiển thị viền cho mọi trạng thái `:focus`, kể cả khi click. Đây là quyết định phục vụ quan sát trong phòng thực hành, không phải yêu cầu phải sao chép đúng màu hay độ dày này. Quan trọng là vị trí focus đủ rõ và không bị cắt mất. [WCAG 2.4.7: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html) giải thích yêu cầu về chỉ báo focus khi thao tác bằng bàn phím.

### Hành trình dự kiến trong phạm vi trang

Với JavaScript đã chạy và cấu hình trình duyệt cho phép Tab tới liên kết, nút và trường nhập, các điểm tương tác trong DOM lần lượt là:

1. Bỏ qua phần giới thiệu.
2. Cách thử bằng bàn phím.
3. Bài tập cuối trang.
4. Ô tên hiển thị.
5. Danh sách buổi học.
6. Xem tóm tắt.
7. Quay lại ô tên.
8. Về đầu kế hoạch.

Đây là kịch bản để kiểm tra, không phải lời bảo đảm về điểm nhận focus đầu tiên của toàn bộ cửa sổ trình duyệt. Thanh địa chỉ, cấu hình bàn phím của hệ điều hành, trạng thái focus trước đó và công nghệ hỗ trợ có thể ảnh hưởng trải nghiệm. Khi một liên kết nội trang vừa được kích hoạt, điểm tiếp tục còn liên quan tới đích điều hướng; hãy ghi nhận hành trình thực tế ở môi trường hỗ trợ của sản phẩm.

Sau khi kích hoạt **Xem tóm tắt**, kiểm tra tiêu đề “Tóm tắt kế hoạch” có viền, rồi nhấn Tab để đến “Quay lại ô tên”. Kích hoạt nút quay lại và kiểm tra ô tên nhận focus. Bấm Tab tiếp để về danh sách buổi học, không phải nhảy tới nút cuối trang.


### Trường hợp biên và giới hạn đầu ra

- **Tên chỉ gồm khoảng trắng:** nhánh `trim() || "Bạn"` cho kết quả `Bạn chọn buổi sáng.` khi giữ lựa chọn mặc định. Đây là lời chào dự phòng, không phải lỗi xác thực; không cần chuyển focus ngược về ô tên. Khi chọn buổi tối, câu kết quả thay đổi tương ứng.
- **JavaScript không chạy:** hai nút nâng cao vẫn mang `hidden`; ô nhập, danh sách lựa chọn và liên kết nội trang còn dùng được. Không hứa rằng người học vẫn tạo được câu tóm tắt động khi thiếu mã xử lý.
- **Tên có ký tự đặc biệt:** `textContent` đưa giá trị vào đoạn văn như văn bản, không phân tích nó thành phần tử HTML. Hãy kiểm thử bằng một tên có dấu và dấu `&`, không cần dữ liệu cá nhân thật.
- **Focus không đồng nghĩa đọc hết kết quả:** đích của lệnh là tiêu đề, không phải toàn bộ đoạn tóm tắt. Người dùng công nghệ hỗ trợ có thể cần lệnh đọc tiếp; không khẳng định mọi tổ hợp trình duyệt/trình đọc màn hình tự đọc nguyên câu kết quả.
- **Đích hoặc nơi quay lại bị thay thế trong ứng dụng lớn hơn:** demo giữ các nút và tiêu đề cố định nên không gặp nhánh này. Nếu mở rộng bằng việc xóa/render lại thành phần, cần chọn một đích còn tồn tại và có nghĩa trước khi làm mất phần tử đang nhận focus; bài thực hành 4 mô tả một chính sách cụ thể.

## Kiểm thử theo từng lớp, không đánh đồng kết quả

### Rà soát cấu trúc và mã

Trong Console của trang thực hành, có thể kiểm tra các khai báo mà không thay đổi focus:

```js
const declaredTabIndexes = [
  ...document.querySelectorAll("[tabindex]")
].map((element) => ({
  tag: element.tagName.toLowerCase(),
  id: element.id,
  declared: element.getAttribute("tabindex"),
  property: element.tabIndex
}));
console.table(declaredTabIndexes);
```

Ở bản demo nguyên vẹn, bảng có bốn tiêu đề đích với giá trị `-1`. Không có giá trị dương. Kiểm tra thêm trong mã nguồn: không có trình xử lý `keydown` chặn Tab, không có lệnh focus tự chạy khi tải, và nhãn trỏ đúng ID trường nhập.

**Giới hạn:** `querySelectorAll("[tabindex]")` chỉ tìm khai báo tường minh, bỏ qua nút hoặc ô nhập không có thuộc tính này. `element.tabIndex >= 0` cũng không đủ làm thuật toán xác định phần tử đang Tab tới được. Trạng thái hiển thị, `disabled`, các nhóm điều khiển và phạm vi như Shadow DOM/iframe cần được xét riêng. Một danh sách DOM không mô phỏng người dùng bấm bàn phím.

### Thử trên trình duyệt thật

| Ca thử | Cách thực hiện | Điều cần quan sát |
|---|---|---|
| Đi tới | Tải lại trang; dùng Tab qua các điều khiển | Các nhóm tác vụ theo thứ tự có nghĩa; không dừng ở mọi tiêu đề. |
| Đi ngược | Dùng Shift+Tab qua vùng kế hoạch | Có thể quay lại; không bị giữ trong một vùng. |
| Đến kết quả | Sửa tên, chọn buổi rồi kích hoạt nút xem | Văn bản đúng dữ liệu; focus đến tiêu đề tóm tắt; tiêu đề nhìn thấy. |
| Quay lại nhập | Kích hoạt nút quay lại | Focus đến ô tên; các phím nhập liệu vẫn hoạt động bình thường. |
| Liên kết nội trang | Kích hoạt liên kết bỏ qua và liên kết cuối | Đến vị trí được đặt tên; điều hướng mặc định không bị hủy. |
| Trang dài/hẹp | Thu hẹp cửa sổ, tăng mức phóng đại | Không có bước nhảy khó theo dõi hoặc focus bị che ngoài vùng nhìn. |
| Rời trang | Tab tới hết, đi ngược trở lại | Không có mã bắt focus quay vòng trong tài liệu. |
| Không JavaScript | Tắt JavaScript rồi tải lại | Hai nút nâng cao không hiện; nội dung và liên kết nền tảng vẫn dùng được. |

Trong Windows, có thể thử trình duyệt được dự án hỗ trợ với cấu hình bàn phím mặc định. Nếu sản phẩm hỗ trợ nền tảng khác, kiểm tra cả thiết lập điều hướng bàn phím tương ứng; đừng kết luận mọi trình duyệt phải phản ứng giống hệt chỉ từ một máy.

### Thử cùng công nghệ hỗ trợ

Dùng một tổ hợp thuộc phạm vi hỗ trợ thực tế, chẳng hạn NVDA và Firefox trên Windows, rồi ghi rõ phiên bản trong biên bản kiểm thử. Kiểm tra tên của trường/nút, ngữ cảnh khi đến tiêu đề tóm tắt và khả năng đọc đoạn kết quả tiếp theo. Thử cả điều hướng Tab lẫn các lệnh duyệt nội dung của trình đọc màn hình; không coi hai cách đó là một.

Ghi kết quả thành các dòng riêng: **kiểm tra cấu trúc**, **bàn phím trong trình duyệt**, **trình đọc màn hình**. Nếu mới rà mã hoặc chạy môi trường DOM mô phỏng, chỉ ghi đã kiểm tra lớp đó. Chưa thử trên trình duyệt/công nghệ hỗ trợ thì ghi “chưa kiểm thử”, không ghi “đạt khả năng tiếp cận”.

## Khi nào mới cần roving tabindex?

Một thanh công cụ hoặc bộ tab tùy biến có thể cần một điểm vào bằng Tab, còn các phím mũi tên di chuyển bên trong thành phần. Trong chiến lược **roving tabindex**, một mục mang `0`, các mục còn lại mang `-1`; khi đổi mục đang hoạt động, mã cập nhật các giá trị và chuyển focus tương ứng.

Đây là mẫu tương tác cho thành phần tổng hợp, không phải phương pháp rút gọn tùy tiện một danh sách liên kết hoặc một biểu mẫu. Mẫu còn phải quy định phím nào được xử lý, điểm vào khi quay lại, vai trò và trạng thái. Hãy theo đúng mẫu thành phần trong [WAI-ARIA APG về giao diện bàn phím](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/), không chỉ chép hai giá trị thuộc tính.

Demo của bài này không phải một widget tổng hợp. Các ô và nút của nó là những điểm tương tác độc lập, vì vậy giữ hành trình Tab tự nhiên thay vì viết bộ điều khiển phím mũi tên.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Focus nhảy lên đầu trang giữa một nhóm ô | Một thành phần khác có `tabindex` dương nên được ưu tiên trước nhóm mặc định; hành trình bị tách khỏi tác vụ. | Bỏ ưu tiên bằng số; đặt DOM theo nhóm thông tin và kiểm tra lại cả Tab lẫn Shift+Tab. |
| Phải Tab hai lần mới qua một nút | Wrapper và nút con cùng nhận focus dù chỉ có một hành động; người dùng gặp điểm dừng không làm được gì. | Bỏ `tabindex="0"` ở wrapper nếu wrapper không có tương tác riêng, giữ nút HTML gốc. |
| Click được nhưng Enter/Space không hoạt động như nút | Phần tử tùy biến chỉ có `onclick` hoặc `role`; ngữ nghĩa và xử lý phím không tự được bổ sung đầy đủ. | Chuyển hành động thông thường sang `button type="button"`; không viết bộ giả lập phím không cần thiết. |
| Trường nhập bị bàn phím bỏ qua | Thêm `tabindex="-1"` nhằm che lỗi bố cục làm mất đường vào tuần tự dự kiến của trường. | Bỏ thuộc tính thừa, trả hành vi tự nhiên và sửa cấu trúc/bố cục thay vì giấu điểm dừng. |
| Đến kết quả nhưng không biết đang ở đâu | Viền focus bị xóa hoặc đích nằm ngoài vùng nhìn; lệnh `focus()` thành công chưa bảo đảm vị trí nhìn thấy. | Giữ chỉ báo rõ; kiểm tra che phủ, cuộn và phóng đại; không dùng `preventScroll` nếu chưa bảo đảm đích nhìn thấy. |
| Đang gõ thì bị đưa sang vùng khác | Gọi focus trong mỗi lần cập nhật dữ liệu hoặc tự lưu; con trỏ nhập và mạch làm việc bị gián đoạn. | Tách cập nhật nền khỏi hành động xem có chủ đích; giữ vị trí khi người học còn nhập. |
| Hành trình khác hẳn giữa hai kích thước màn hình | CSS đổi thứ tự thị giác nhưng quan hệ trong nguồn không đổi; focus có thể trông như nhảy qua lại giữa nhóm. | Thiết kế lại cấu trúc và bố cục theo tác vụ, kiểm thử cả hai kích thước; không thêm số dương để vá từng breakpoint. |

Không thêm một bộ bắt Tab toàn trang để chữa những triệu chứng này. Việc giữ focus có chủ đích trong một hộp thoại modal là chủ đề có phạm vi và quy tắc riêng, không áp dụng cho trang kế hoạch bình thường.

## Bài thực hành

Các bài dùng dữ liệu giả và hoạt động ngoại tuyến. Với phần yêu cầu kiểm thử giao diện thật, hãy ghi môi trường và kết quả quan sát; nếu chưa thử thì ghi rõ chưa thử, không suy ra kết quả từ lời giải.

### Bài 1: bỏ cách sửa bằng số

Một giao diện có DOM theo thứ tự `Tên → Buổi học → Xem tóm tắt`, nhưng người viết thêm lần lượt `tabindex="2"`, `tabindex="3"`, `tabindex="1"`.

- Dự đoán điểm đến trước tiên trong nhóm đánh số khi điều hướng tới từ trước nhóm.
- Viết thứ tự DOM và thay đổi thuộc tính cần có để người học nhập thông tin trước khi xem lại.
- Nêu một kiểm tra thủ công mà việc tìm kiếm `tabindex` trong nguồn không thể thay thế.

### Bài 2: phân biệt điểm đến và điểm dừng

Trong một bản sao riêng của demo, đổi duy nhất `tabindex` của tiêu đề tóm tắt từ `-1` thành `0`. Đầu vào vẫn là `An` và `Buổi sáng`.

- Trước khi kích hoạt nút xem, đi qua vùng này bằng Tab và ghi khác biệt giữa hai bản.
- Kích hoạt nút xem ở mỗi bản; ghi đích được mã yêu cầu focus.
- Nộp một bảng hai hàng gồm giá trị thuộc tính, điểm dừng tuần tự dự kiến và lý do chọn giá trị cho bản cuối. Trả mã về `-1` khi xong.

### Bài 3: không giành focus từ tác vụ đang dở

Giả sử ứng dụng cập nhật trạng thái tự lưu sau mỗi lần đổi tên. Không triển khai lưu trữ hay gọi mạng trong bài này. Đầu vào là hai sự kiện độc lập: người học đang gõ và nhận kết quả lưu; người học bấm “Xem tóm tắt”.

Hãy tạo bảng hai hàng, chỉ rõ mỗi sự kiện cập nhật phần nào, có gọi `summaryTitle.focus()` không và vì sao. Nêu thêm cách ghi nhận vị trí nhập trước/sau để chứng minh một bản triển khai không giành focus khi tự lưu. Thông báo trạng thái cho công nghệ hỗ trợ là yêu cầu thiết kế riêng, không được thay bằng việc focus mọi lần.

### Bài 4: xóa phần tử đang có focus

Cho một giao diện độc lập với đúng cấu trúc sau; mọi phần tử đều đang hiển thị, các nút không bị vô hiệu hóa, không có render bất đồng bộ hay vùng ẩn:

```html
<h2 id="drafts-title" tabindex="-1">Bản nháp kế hoạch</h2>
<ul id="drafts">
  <li id="draft-1">
    <button type="button">Xóa bản nháp 1</button>
  </li>
  <li id="draft-2">
    <button type="button">Xóa bản nháp 2</button>
  </li>
</ul>
```

Viết JavaScript cho mỗi nút để xóa đúng hàng của nó. Chính sách đầu ra: ưu tiên nút ở hàng kế tiếp; nếu không có thì nút ở hàng trước; nếu không còn hàng thì focus tiêu đề “Bản nháp kế hoạch”. Xác định đích trước khi xóa hàng, sau đó mới gọi focus lên đích còn tồn tại. Không thêm `tabindex` dương hay chặn Tab.

Nộp mã hoàn chỉnh cho cấu trúc trên và hai dấu vết: xóa hàng 1 rồi hàng 2; tải lại rồi xóa hàng 2 trước. Nêu vì sao không gọi lại `focus()` trên chính nút vừa bị xóa.

### Bài 5: thiết kế tiêu chí nghiệm thu một bản responsive

Một bản mở rộng có tác vụ `Tên → Buổi học → Xem tóm tắt → Quay lại ô tên`. DOM đang đúng thứ tự này, nhưng CSS màn hình hẹp đưa nút xem lên trước các trường. Một bộ đếm tiến độ nền cập nhật đoạn văn mỗi vài giây, không yêu cầu người học đến đó.

Đề xuất cách sửa quan hệ DOM/bố cục, chính sách focus cho nút xem và bộ đếm, rồi viết ít nhất sáu ca nghiệm thu. Mỗi ca có thao tác, kết quả dự kiến và lớp kiểm thử. Bắt buộc phủ chiều tới/ngược, màn hình hẹp hoặc phóng đại, cập nhật nền, hành động xem/quay lại và một ca với công nghệ hỗ trợ. Không nộp một chuỗi `tabindex="1"…"4"` thay cho thiết kế.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Nút xem tóm tắt có ưu tiên `1`, nên trong nhóm đánh số nó đi trước ô tên có `2`, rồi mới đến buổi học có `3`. Bỏ ba thuộc tính đánh số; giữ DOM `Tên → Buổi học → Xem tóm tắt` với nhãn và điều khiển HTML gốc. Không cần đổi cả ba sang `0` vì chúng vốn có hành vi tuần tự thích hợp.

Thử Tab/Shift+Tab thật và quan sát viền focus ở bố cục hẹp là một kiểm tra cần thiết. Tìm kiếm mã chỉ cho biết khai báo, không cho biết đích có bị che, hành trình có dễ theo dõi hay thiết lập nền tảng đang ảnh hưởng thế nào.

### Đáp án bài 2

| Giá trị | Trong hành trình tuần tự dự kiến của tài liệu đơn giản | Lý do |
|---|---|---|
| `0` | Tiêu đề có thêm một điểm dừng ở vị trí DOM. | Phù hợp nếu có yêu cầu rõ để chính phần tử này là điểm vào tuần tự; demo không có yêu cầu đó. |
| `-1` | Tiêu đề thường không nằm trong hành trình Tab, nhưng vẫn là đích `focus()`. | Phù hợp với tiêu đề kết quả chỉ cần đến sau lệnh xem có chủ đích. |

Ở cả hai bản, trình xử lý nút vẫn yêu cầu focus tiêu đề tóm tắt sau khi cập nhật câu kết quả. Đổi sang `0` không làm nút xem “hoạt động hơn”; nó thay đổi chính sách điểm dừng. Đây là dự kiến theo cấu trúc và quy tắc thông thường; bảng quan sát của người học cần ghi tổ hợp trình duyệt, nền tảng thực tế.

### Đáp án bài 3

| Sự kiện | Cập nhật | Chính sách focus |
|---|---|---|
| Kết quả lưu khi đang gõ | Trạng thái lưu trong một khu vực riêng, không thay phần tử ô nhập. | Không gọi `summaryTitle.focus()`; giữ mạch nhập và vị trí con trỏ. |
| Kích hoạt “Xem tóm tắt” | Câu kế hoạch từ dữ liệu hiện tại, rồi đưa đến tiêu đề kết quả. | Có thể gọi focus theo thiết kế demo vì đây là yêu cầu xem có chủ đích. |

Trong trình duyệt thật, đặt con trỏ giữa một tên dài, ghi `document.activeElement`, `selectionStart` và `selectionEnd` của ô nhập trước cập nhật; sau đó xác nhận ô vẫn đang nhận focus và vị trí chọn không bị thay đổi khi trạng thái lưu cập nhật. Đồng thời thử tiếp tục gõ. Chỉ so sánh `activeElement` chưa đủ để phát hiện việc mã đã viết lại giá trị ô và đưa con trỏ về cuối. Xem [MDN — selectionStart](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/selectionStart) để đối chiếu ý nghĩa vị trí chọn và phạm vi loại ô nhập hỗ trợ.

Giữ người học trong ô nhập không có nghĩa là bỏ mọi phản hồi lưu. Cách cung cấp thông báo không gây gián đoạn cần được thiết kế và thử riêng; việc nội dung đổi không tự nó là lý do chuyển focus.

### Đáp án bài 4

Với đúng cấu trúc và giả định đề bài, có thể gắn mỗi nút với hàng của nó:

```js
const draftList = document.getElementById("drafts");
const draftsTitle = document.getElementById("drafts-title");

for (const row of [...draftList.children]) {
  const removeButton = row.querySelector("button");
  removeButton.addEventListener("click", () => {
    const nextRow = row.nextElementSibling || row.previousElementSibling;
    const nextButton = nextRow ? nextRow.querySelector("button") : null;
    const target = nextButton || draftsTitle;
    row.remove();
    target.focus();
  });
}
```

- Xóa hàng 1 trước: đích đã chọn là nút trong hàng 2; sau khi hàng 1 bị xóa, nút hàng 2 nhận focus. Xóa hàng 2 tiếp: không còn hàng lân cận, nên tiêu đề nhận focus.
- Tải lại rồi xóa hàng 2 trước: không có hàng kế tiếp, nên nút trong hàng 1 nhận focus. Xóa nốt hàng 1 thì đến tiêu đề.
- Không focus nút vừa bị xóa vì nó không còn trong tài liệu để làm vị trí tiếp tục hữu ích. Chọn đích trước thay đổi DOM giữ được thông tin hàng lân cận.

Đây là chính sách cho danh sách đồng nhất đang hiển thị, không phải hàm tìm phần tử focus được dùng cho mọi trang. Nếu thêm hàng ẩn, nút `disabled`, phân trang hoặc cập nhật bất đồng bộ, phải mở rộng chính sách chọn đích và kiểm tra lại sự tồn tại/khả năng tương tác trước khi chuyển focus. Không lấy kết quả mô phỏng lời gọi `focus()` làm bằng chứng về Tab thật.

### Đáp án bài 5

Giữ DOM theo tác vụ và sửa CSS màn hình hẹp để quan hệ nhìn thấy không đặt hành động xem trước dữ liệu cần nhập. Không dùng số dương để tạo một thứ tự riêng. Nút xem cập nhật kết quả rồi chuyển focus có chủ đích; bộ đếm chỉ cập nhật thông tin nền và không di chuyển focus.

Một bộ ca nghiệm thu có thể là:

| Ca | Thao tác | Kết quả dự kiến | Lớp kiểm thử |
|---|---|---|---|
| Đi tới | Tab qua bốn điều khiển từ đầu vùng nhập. | Tên, buổi, xem, quay lại theo tác vụ; vị trí focus thấy rõ. | Bàn phím trong trình duyệt thật. |
| Đi ngược | Shift+Tab từ nút quay lại. | Quay về nút xem rồi vùng nhập; không có điểm giữ focus. | Bàn phím trong trình duyệt thật. |
| Bố cục hẹp | Thu hẹp cửa sổ và thử tăng phóng đại. | Thứ tự nhìn thấy vẫn có nghĩa với tác vụ; đích không bị che/cắt. | Bố cục và bàn phím thật. |
| Cập nhật nền | Đặt con trỏ giữa tên, chờ bộ đếm đổi. | Không đổi focus, không mất vị trí nhập; tiếp tục gõ được. | Tương tác trong trình duyệt thật. |
| Xem và quay lại | Đổi buổi, kích hoạt xem rồi nút quay lại. | Câu kết quả đúng; đến tiêu đề kết quả rồi về ô tên khi được yêu cầu. | Logic mã và bàn phím thật. |
| Duyệt nội dung | Dùng tổ hợp trình đọc màn hình thuộc phạm vi hỗ trợ. | Tên điều khiển và ngữ cảnh tiêu đề có nghĩa; đọc được nội dung kết quả bằng cách phù hợp. | Công nghệ hỗ trợ thật, ghi rõ phiên bản. |

Kiểm tra mã bổ sung có thể xác nhận không xuất hiện `tabindex` dương và không có bộ chặn Tab toàn trang. Chưa chạy ca nào thì ghi ca đó “chưa kiểm thử”; một ca DOM đạt không thay thế sáu quan sát trên.

</details>

## Câu hỏi tự kiểm tra

1. Có thể coi `tabindex="-1"` là cơ chế vô hiệu hóa một nút không? Vì sao?
2. Một nút HTML không có thuộc tính `tabindex` nhưng thuộc tính JavaScript `tabIndex` trả về `0`. Điều đó có bất thường không, và có chứng minh nút đang Tab tới được không?
3. Thêm `role="button"` và `tabindex="0"` lên một phần tử có tự cung cấp đầy đủ cách kích hoạt bằng bàn phím không?
4. Vì sao không thêm `tabindex="0"` vào mọi đoạn văn để hỗ trợ người dùng trình đọc màn hình?
5. Một lệnh `focus({ preventScroll: true })` đã chạy nhưng người dùng không nhìn thấy đích. Cần kiểm tra điều gì trước khi coi hành trình là đạt?
6. Khi nào roving tabindex phù hợp hơn một danh sách điểm dừng tự nhiên, và vì sao không áp dụng nó cho mọi biểu mẫu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Giá trị âm chủ yếu biểu đạt mong muốn không tham gia điều hướng tuần tự; phần tử vẫn có thể nhận focus theo cách khác và không bị vô hiệu hóa. Với nút chưa dùng được, dùng cơ chế phù hợp như `disabled` kèm giải thích, thay vì lấy thứ tự Tab làm khóa chức năng.
2. Không bất thường: thuộc tính DOM có giá trị mặc định theo loại phần tử, không chỉ phản chiếu việc có khai báo thuộc tính trong HTML. Tuy nhiên giá trị này không kiểm tra đầy đủ trạng thái hiển thị, vô hiệu hóa hay ngữ cảnh; không dùng riêng nó để chứng minh nút thực sự Tab tới được.
3. Không. Vai trò và khả năng focus không tự viết xử lý phím, trạng thái hay chính sách tương tác. Hành động thông thường nên dùng nút gốc; thành phần tùy biến cần triển khai toàn bộ mẫu bàn phím tương ứng.
4. Vì trình đọc màn hình có chế độ/lệnh duyệt nội dung riêng ngoài Tab. Thêm mọi đoạn văn vào hành trình tuần tự tạo nhiều điểm dừng thừa mà không thay thế được cấu trúc tiêu đề, vùng và nhãn có nghĩa.
5. Kiểm tra đích còn tồn tại, đang hiển thị và không bị che; kiểm tra cuộn và chỉ báo focus ở mức phóng đại cần hỗ trợ. `preventScroll` cố tình ngăn cuộn mặc định, nên chỉ dùng khi đã có cách bảo đảm người dùng nhìn thấy vị trí mới.
6. Với một thành phần tổng hợp có mô hình phím quy định rõ, có thể dùng một mục `0`, các mục khác `-1` và di chuyển nội bộ theo mẫu. Biểu mẫu thông thường gồm các điều khiển độc lập cần đường vào tự nhiên, không phải một widget chỉ có một điểm Tab chung.

</details>

## Checklist trước khi xuất bản

- [ ] Viết được thứ tự tác vụ dự kiến và đối chiếu nó với DOM của từng nhóm điều khiển.
- [ ] Tìm mọi khai báo `tabindex` dương; loại bỏ cách đánh số để vá thứ tự hoặc giải thích được ngoại lệ đã được rà soát.
- [ ] Dùng liên kết có `href` cho điều hướng và nút HTML cho hành động thông thường; không để wrapper tạo điểm dừng trùng.
- [ ] Chỉ thêm `0` khi phần tử thực sự cần tham gia hành trình tuần tự, không rải lên văn bản chỉ để đọc.
- [ ] Mỗi đích tiêu đề dùng `-1` có một lý do chuyển focus cụ thể và một vị trí tiếp tục/quay lại có nghĩa.
- [ ] Không chuyển focus lúc tải hoặc trong cập nhật nền khi người học đang làm việc ở vùng khác.
- [ ] Cập nhật nội dung trước khi chuyển focus; xác nhận đích tồn tại, nhìn thấy và còn phù hợp với tác vụ.
- [ ] Giữ viền hoặc chỉ báo focus rõ; thử che phủ, cuộn, màn hình hẹp và phóng đại, không chỉ kiểm tra màu trong mã.
- [ ] Đi hết chiều Tab và Shift+Tab trong trình duyệt thật; không có bộ chặn Tab hay vòng giữ focus toàn trang.
- [ ] Thử tên chỉ có khoảng trắng, tên có dấu và dấu `&`; bản demo hiển thị văn bản dự phòng hoặc nguyên văn đúng như thiết kế.
- [ ] Thử bản không JavaScript và, nếu có xóa/render lại, thử cả nhánh còn đích lân cận lẫn nhánh danh sách rỗng.
- [ ] Ghi tách kết quả rà mã, bàn phím thật và công nghệ hỗ trợ; nêu phiên bản/môi trường và không đánh dấu đạt cho lớp chưa thử.

## Chốt lại

Hãy viết thứ tự tác vụ bằng HTML trước, dùng điều khiển gốc và để trình duyệt xử lý hành trình bình thường. Khi cần thêm `tabindex`, xác định rõ đó là điểm vào tuần tự (`0`) hay đích focus có chủ đích (`-1`); tránh ưu tiên bằng số dương. Cuối cùng, đi hết cả chiều tới lẫn chiều lui trong trình duyệt và kiểm tra cùng công nghệ hỗ trợ thuộc phạm vi sản phẩm. Cấu trúc đúng là nền tảng, không phải bằng chứng đã kiểm thử toàn bộ trải nghiệm.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — tabindex và focus](https://html.spec.whatwg.org/multipage/interaction.html#the-tabindex-attribute): tra ý nghĩa các giá trị thuộc tính, phạm vi thứ tự focus và ngoại lệ theo nền tảng; phần Focus management APIs trên cùng chương quy định `focus()`.
- [W3C WAI — Understanding Focus Order, SC 2.4.3](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html): đối chiếu yêu cầu giữ ý nghĩa và khả năng thao tác khi điều hướng tuần tự; không suy thành một thứ tự tọa độ duy nhất cho mọi trang.
- [W3C WAI — Technique C27](https://www.w3.org/WAI/WCAG22/Techniques/css/C27): tham khảo kỹ thuật giữ quan hệ giữa thứ tự DOM và trình bày thị giác, cùng cách kiểm tra; đây là kỹ thuật hướng dẫn, không phải cách đáp ứng duy nhất.
- [W3C WAI — Understanding Focus Visible, SC 2.4.7](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html): tra mục đích và các cách duy trì chỉ báo focus khi thao tác bàn phím, tách biệt với việc phần tử có nhận focus được hay không.
- [W3C WAI-ARIA APG — Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/): tra quy ước di chuyển giữa các thành phần, di chuyển trong widget tổng hợp và chiến lược roving tabindex.
- [MDN — tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex) và [MDN — HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus): đối chiếu cú pháp, ví dụ sử dụng thuộc tính và tùy chọn cuộn khi gọi focus; vẫn cần thử trải nghiệm trong môi trường sản phẩm.

