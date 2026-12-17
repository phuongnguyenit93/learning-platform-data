# Ưu tiên phần tử HTML có ngữ nghĩa và hành vi bàn phím sẵn có

> **Trọng tâm bài học:** Chọn phần tử HTML theo ý định của người dùng để giữ ngữ nghĩa và hành vi bàn phím trình duyệt cung cấp sẵn. **Nguyên tắc cốt lõi:** JavaScript bổ sung logic ứng dụng, không xây lại liên kết, nút hay checkbox khi điều khiển native đã đáp ứng yêu cầu; vẫn phải kiểm tra tên, trạng thái, focus và phản hồi thực tế.

## Mục tiêu học tập

- Phân biệt liên kết điều hướng, nút lệnh và điều khiển nhập liệu.
- Giải thích vì sao `role="button"` và `tabindex="0"` không biến `<div>` thành nút HTML hoàn chỉnh.
- Thêm xử lý `click` cho nút native mà không tự xử lý lại Enter/Space.
- Thiết kế thứ tự focus hợp lý, tên điều khiển rõ ràng và đường điều hướng gốc.
- Viết một trang thực hành cục bộ, sau đó phân loại kiểm tra logic, kiểm tra bàn phím và kiểm tra công nghệ hỗ trợ.
- Kiểm chứng nhánh thiếu phần tử hoặc tắt JavaScript mà không để lộ nút tăng cường chưa hoạt động.

Một thẻ bài học có thể chứa hai việc nhìn khá giống nhau: **đi đến nội dung** và **thực hiện một lệnh**. Nếu cả hai đều được làm bằng `<div>` có trình xử lý chuột, giao diện có thể trông đúng nhưng người dùng bàn phím không biết đến đâu, kích hoạt thế nào và điều gì sẽ xảy ra.

Trong ứng dụng JavaScript chạy trong trình duyệt, hãy chọn HTML theo công việc trước, thêm CSS để trình bày, rồi dùng JavaScript cho phần hành vi còn thiếu. Đừng bắt đầu bằng phần tử trung tính rồi tự xây lại một điều khiển mà trình duyệt đã có.

## 1. HTML có ngữ nghĩa cung cấp điều gì?

**Ngữ nghĩa** là ý nghĩa của phần tử trong tài liệu: đây là liên kết, nút, tiêu đề hay ô chọn. **Hành vi native** là hành vi trình duyệt cung cấp sẵn cho phần tử đó, thay vì do ứng dụng tự mô phỏng.

Ví dụ, với điều khiển HTML chuẩn và liên kết, trình duyệt cung cấp thao tác bàn phím và ánh xạ thông tin phù hợp sang accessibility API để công nghệ hỗ trợ sử dụng. Tên, vai trò và trạng thái không được quyết định chỉ bởi hình dạng nhìn thấy. [W3C, kỹ thuật H91](https://www.w3.org/WAI/WCAG22/Techniques/html/H91)

Hãy tách ba câu hỏi khi thiết kế:

1. **Ý nghĩa:** Người dùng đang đi đâu, thực hiện lệnh gì hay thay đổi lựa chọn nào?
2. **Thao tác:** Họ có đến và sử dụng được điều khiển mà không cần chuột không?
3. **Phản hồi:** Sau thao tác, họ có nhận ra kết quả và tiếp tục công việc được không?

Chọn đúng thẻ giúp trả lời hai câu đầu với ít mã hơn. Câu thứ ba vẫn cần thiết kế nội dung và cập nhật giao diện cẩn thận. Một nút HTML có nhãn “OK” mơ hồ hoặc liên kết dẫn sai đích vẫn là trải nghiệm kém.

### Chọn theo ý định, không theo hình dạng

| Ý định trong trang bài học | Điểm xuất phát phù hợp | Quyết định của ứng dụng |
| --- | --- | --- |
| Đi đến phần luyện tập hoặc một bài khác | `<a href="…">` | Đích đến có thật, nội dung liên kết mô tả đích |
| Tính tổng các mục tự đánh giá | `<button type="button">` | Hàm tính và thông báo kết quả |
| Gửi biểu mẫu | `<button type="submit">` trong biểu mẫu thích hợp | Quy trình gửi, lỗi và kết quả gửi |
| Chọn hoặc bỏ chọn một mục độc lập | `<input type="checkbox">` với `<label>` | Mục đó có ý nghĩa gì |
| Chọn một trong nhiều khả năng loại trừ nhau | Nhóm `<input type="radio">` có cùng `name` | Danh sách lựa chọn và tên nhóm |
| Mở/đóng phần giải thích bổ sung đơn giản | `<details>` với `<summary>` | Nội dung tóm tắt và nội dung mở rộng |
| Chia tài liệu thành các phần có tiêu đề | `<h1>`–`<h6>` theo cấu trúc | Cấp độ và văn bản tiêu đề |

Bảng là cách áp dụng cho ví dụ học tập của bài này, không phải danh sách toàn bộ điều khiển HTML. Khi yêu cầu khác đi, cần xem lại ý nghĩa trước khi chọn thẻ.

### Luồng chọn phần tử và kiểm chứng

```mermaid
flowchart TD
  A{"Ý định chính là gì?"}
  A -->|Đến địa chỉ| B["Liên kết a có href thật"]
  A -->|Thực hiện lệnh| C["Nút button có type rõ ràng"]
  A -->|Chọn độc lập| D["Checkbox và label"]
  A -->|Mở gợi ý| E["Details và summary"]
  B --> F["Giữ hành vi bàn phím native"]
  C --> F
  D --> F
  E --> F
  F --> G["JavaScript bổ sung logic và phản hồi"]
  G --> H["Kiểm tra focus, tên và trạng thái"]
  H --> I{"Thử bàn phím và công nghệ hỗ trợ đạt?"}
  I -->|Chưa| J["Sửa lỗi tìm được"]
  J --> H
  I -->|Đạt kịch bản| K["Ghi bằng chứng và phạm vi đã kiểm tra"]
```

Sơ đồ dành cho các tương tác đơn giản trong bài; không dùng nó để suy ra cấu trúc của menu ứng dụng hay widget phức tạp. Nhánh cuối là kết quả kiểm tra theo kịch bản và cấu hình đã ghi, không phải chứng nhận cho mọi người dùng hoặc toàn bộ sản phẩm.

## 2. Những khác biệt nhỏ nhưng quyết định hành vi

### 2.1. Đi đến một nơi: dùng liên kết có `href`

```html
<a href="#luyen-tap">Đến phần luyện tập</a>
```

`<a>` có `href` biểu diễn một hyperlink. Bỏ `href` không tạo ra một liên kết điều hướng tương đương. Không dùng `href="#"` làm đích giả cho lệnh “Tính kết quả”. [WHATWG, phần tử a](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)

Với liên kết thật, không thay toàn bộ hành vi bằng `location.href` trong một trình xử lý chuột. Hãy để trình duyệt xử lý điều hướng, lịch sử và các thao tác người dùng chọn như mở đích ở thẻ khác. Với liên kết fragment trong bài này, mã không can thiệp việc cuộn hoặc vị trí focus sau điều hướng. Không giả định mọi trình duyệt sẽ đưa focus vào tiêu đề theo cùng một cách.

```html
<!-- Không nên: hành vi điều hướng chỉ nằm trong JavaScript. -->
<div onclick="location.href = '#luyen-tap'">Đến phần luyện tập</div>

<!-- Nên: đích điều hướng hiện diện ngay trong HTML. -->
<a href="#luyen-tap">Đến phần luyện tập</a>
```

Đoạn thứ nhất là ví dụ để nhận diện lỗi, không phải cách triển khai cần sao chép. Cải thiện ở đây là thay cấu trúc, không phải thêm nhiều phím tắt vào `<div>`.

### 2.2. Thực hiện một lệnh: dùng nút với loại rõ ràng

```html
<button type="button" id="tong-hop">Tổng hợp tự đánh giá</button>
```

`type="button"` dành cho nút không tự gửi hoặc reset biểu mẫu. Trong biểu mẫu thông thường, bỏ `type` có thể khiến nút trở thành nút gửi; vì vậy hãy khai báo rõ `button`, `submit` hoặc `reset` theo ý định. Bài này không cần gửi dữ liệu nên dùng `button`. [WHATWG, phần tử button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)

Với nút native, đặt công việc ứng dụng trong trình xử lý `click`. Không gắn thêm `keydown` cho Enter/Space để gọi lại cùng công việc. Cách kích hoạt bằng bàn phím của nút có thể tạo `click`; tự gọi thêm dễ gây xử lý hai lần. Mẫu nút của APG xác định cả Enter và Space là phím kích hoạt khi nút có focus. [WAI, Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/)

```js
const button = document.querySelector("#tong-hop");

if (button instanceof HTMLButtonElement) {
  button.addEventListener("click", () => {
    // Đặt logic ứng dụng ở đây, không tự tạo lại hành vi bàn phím của nút.
  });
}
```

`click` ở đây không đồng nghĩa “chỉ chuột”. Cũng không nên thay bằng riêng `pointerdown`, `mousedown` hay `touchstart` để thực hiện lệnh, rồi bỏ quên các cách kích hoạt còn lại.

### 2.3. Lựa chọn: điều khiển native và nhãn nhìn thấy

```html
<input type="checkbox" id="phan-biet" name="tu-kiem">
<label for="phan-biet">Tôi phân biệt được liên kết và nút lệnh</label>
```

`for` của nhãn trỏ đúng `id` duy nhất của điều khiển. Nhãn mô tả mục đích và tạo vùng tương tác gắn với điều khiển, thay vì chỉ đặt một dòng chữ bên cạnh. Không dùng placeholder hay biểu tượng không chú thích thay cho nhãn cần thiết. [WAI, Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/)

Với nhóm lựa chọn liên quan, dùng `<fieldset>` và `<legend>` để thể hiện nhóm và tên nhóm trong mã. Trong ví dụ hoàn chỉnh, hai mục tự đánh giá nằm chung một nhóm. [WAI, Grouping Controls](https://www.w3.org/WAI/tutorials/forms/grouping/)

### 2.4. Cấu trúc nội dung cũng cần ngữ nghĩa

Tiêu đề thật giúp biểu đạt tổ chức tài liệu; chỉ làm chữ to bằng CSS không có cùng ý nghĩa. Chọn cấp heading theo quan hệ nội dung, không theo cỡ chữ mong muốn. [WAI, Headings](https://www.w3.org/WAI/tutorials/page-structure/headings/)

Phần gợi ý có thể dùng `<details><summary>…</summary>…</details>`. Đây là disclosure cho nội dung bổ sung, không phải một cách thay thế tùy tiện cho tab, menu ứng dụng hay hộp thoại. Với trường hợp đơn giản đó, không cần tự đồng bộ `aria-expanded` bằng JavaScript. [WHATWG, details và summary](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-details-element)

## 3. ARIA và `tabindex` không phải bộ máy hành vi

Xét đoạn mã chưa hoàn thiện:

```html
<div role="button" tabindex="0">Tổng hợp tự đánh giá</div>
```

Nó đặt ra kỳ vọng đây là một nút, nhưng `role` không tự thêm xử lý phím hay kiểu hiển thị. Nếu dùng một phần tử tự chế, tác giả vẫn phải thực hiện đầy đủ lời hứa của vai trò đó. Khi `<button>` đã phù hợp, đổi sang `<button>` thường đơn giản và ít lỗi hơn. [WAI APG, Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/)

`tabindex="0"` có thể đưa phần tử vào thứ tự focus tuần tự; `tabindex="-1"` thường dùng khi muốn focus bằng mã mà không thêm vào thứ tự Tab. Cả hai không tạo ra ngữ nghĩa hoặc xử lý kích hoạt. Đừng dùng giá trị dương để vá thứ tự đọc và thứ tự DOM không hợp lý. [WHATWG, tabindex](https://html.spec.whatwg.org/multipage/interaction.html#the-tabindex-attribute)

Ba điều nên tránh trong trang đơn giản này:

- Thêm `tabindex="0"` vào mọi đoạn văn, thẻ nội dung và heading. Người dùng Tab cần đến các điều khiển, không cần đi qua từng câu để tìm nút tiếp theo.
- Thêm `role="button"` vào nút vốn đã là `<button>`, hoặc đổi liên kết điều hướng thành nút chỉ vì muốn nó có hình chữ nhật.
- Chèn điều khiển tương tác vào trong một điều khiển khác, chẳng hạn đặt nút vào trong liên kết của cả thẻ bài học. Hãy bố trí liên kết và nút thành các phần tử ngang hàng thay vì chồng hai công việc lên nhau.

ARIA vẫn có vai trò khi HTML chưa diễn tả đủ thông tin. Ví dụ dưới đây dùng `role="status"` cho kết quả tổng hợp thay đổi sau thao tác, không dùng ARIA để giả làm nút hay checkbox.

## 4. Ví dụ hoàn chỉnh: thẻ học tập và nhóm tự đánh giá

Lưu đoạn sau thành một tệp HTML UTF-8 và mở bằng trình duyệt. Không cần thư viện hoặc máy chủ. Đây là ví dụ cục bộ: không gọi mạng, không ghi storage, không gửi lựa chọn đi đâu và không thu thập phím người dùng gõ.

**Bối cảnh và đầu vào:** Một trang luyện tập giả định có hai liên kết nội trang, một phần gợi ý và hai lựa chọn tự đánh giá độc lập. Đầu vào của phép tổng hợp là trạng thái `checked` hiện tại của hai checkbox, không phải số lần bấm hoặc kết quả thi.

**Đầu ra:** Một tệp HTML hoàn chỉnh dưới đây. Người học đọc nội dung, mở gợi ý, chọn các mục rồi yêu cầu tổng hợp; trang chỉ thay văn bản trong `#ket-qua`, không chuyển trang hay ghi nhận hoàn thành khóa học.

| Điều kiện đầu vào và thao tác | Kết quả chấp nhận cần tự kiểm chứng |
| --- | --- |
| Không chọn mục nào, kích hoạt Tổng hợp | Có `0/2` và lời nhắc đây là tự đánh giá |
| Chỉ chọn một mục bất kỳ, kích hoạt Tổng hợp | Có `1/2`; chọn mục còn lại thay thế cũng cho cùng số đếm |
| Chọn cả hai mục, kích hoạt Tổng hợp | Có `2/2`, không đổi thành chứng nhận đã kiểm thử |
| Kích hoạt hai lần mà không đổi lựa chọn | Số đếm không tăng; mã không chủ động di chuyển focus |
| Script không chạy hoặc JavaScript bị tắt từ trước khi tải | Lớp HTML nền còn dùng được; `#bo-tong-hop` vẫn ẩn |
| Thiếu `#ket-qua` trước khi khởi tạo | Guard kết thúc trước khi gắn listener và hiện nút; cần sửa HTML rồi tải lại |

Đây là **tiêu chí mong đợi**, không phải biên bản kiểm thử trình duyệt hay trình đọc màn hình. Trường hợp thiếu phần tử là lỗi cấu trúc dùng để luyện kiểm tra nhánh bảo vệ, không phải cấu hình xuất bản hợp lệ.

Trang có ba lớp riêng biệt:

1. Nội dung, liên kết, checkbox và phần gợi ý dùng HTML.
2. CSS chỉ trình bày, giữ dấu hiệu focus nhìn thấy.
3. JavaScript chỉ tổng hợp lựa chọn khi người dùng kích hoạt nút.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành chọn phần tử HTML</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, sans-serif;
      color: #172033;
      background: #ffffff;
    }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      line-height: 1.6;
    }

    a {
      color: #164b9b;
      text-underline-offset: 0.2em;
    }

    nav ul {
      padding-inline-start: 1.4rem;
    }

    section {
      margin-block: 2rem;
    }

    fieldset, details {
      border: 2px solid #64748b;
      padding: 1rem;
    }

    legend {
      font-weight: 700;
      padding-inline: 0.3rem;
    }

    .choice {
      margin-block: 0.75rem;
    }

    input, button {
      font: inherit;
    }

    button {
      border: 2px solid #164b9b;
      border-radius: 0.3rem;
      padding: 0.6rem 1rem;
      color: #ffffff;
      background: #164b9b;
    }

    summary {
      cursor: pointer;
    }

    :focus-visible {
      outline: 3px solid #5b21b6;
      outline-offset: 4px;
    }

    #ket-qua {
      border-inline-start: 4px solid #64748b;
      padding-inline-start: 0.75rem;
    }
  </style>
</head>
<body>
  <header>
    <h1>Thực hành chọn phần tử HTML</h1>
    <nav aria-label="Trong trang thực hành">
      <ul>
        <li><a href="#noi-dung">Đọc nguyên tắc</a></li>
        <li><a href="#luyen-tap">Đến phần tự đánh giá</a></li>
      </ul>
    </nav>
  </header>

  <main>
    <section id="noi-dung">
      <h2>Nguyên tắc lựa chọn</h2>
      <p>Đi đến một nơi dùng liên kết; thực hiện một lệnh dùng nút.</p>
      <details>
        <summary>Xem gợi ý về lựa chọn độc lập</summary>
        <p>Dùng checkbox có nhãn nếu từng mục có thể chọn hoặc bỏ riêng.</p>
      </details>
    </section>

    <section id="luyen-tap">
      <h2>Tự đánh giá sau khi đọc</h2>
      <p>Các dấu chọn chỉ phục vụ luyện tập, không xác nhận bạn đã kiểm thử.</p>
      <fieldset>
        <legend>Những điều tôi có thể giải thích</legend>
        <div class="choice">
          <input type="checkbox" id="hieu-link" name="tu-kiem">
          <label for="hieu-link">Phân biệt liên kết và nút lệnh</label>
        </div>
        <div class="choice">
          <input type="checkbox" id="hieu-nhan" name="tu-kiem">
          <label for="hieu-nhan">Giải thích cách gắn nhãn cho checkbox</label>
        </div>
      </fieldset>

      <div id="bo-tong-hop" hidden>
        <p>
          <button type="button" id="tong-hop" aria-controls="ket-qua">
            Tổng hợp tự đánh giá
          </button>
        </p>
      </div>
      <p id="ket-qua" role="status" aria-atomic="true">
        Bạn có thể chọn hoặc bỏ từng mục ở trên.
      </p>
      <noscript>
        <p>JavaScript đang tắt. Bạn vẫn có thể đọc, mở gợi ý và tự đánh dấu;
          nút tổng hợp không được hiển thị.</p>
      </noscript>
    </section>
  </main>

  <footer>
    <p>Trang minh họa cục bộ, không gửi dữ liệu.</p>
  </footer>

  <script>
    (() => {
      "use strict";

      const root = document.querySelector("#luyen-tap");
      if (!(root instanceof HTMLElement)) return;

      const enhancement = root.querySelector("#bo-tong-hop");
      const button = root.querySelector("#tong-hop");
      const result = root.querySelector("#ket-qua");
      const checks = Array.from(
        root.querySelectorAll('input[name="tu-kiem"]')
      );

      if (
        !(enhancement instanceof HTMLElement) ||
        !(button instanceof HTMLButtonElement) ||
        !(result instanceof HTMLParagraphElement) ||
        checks.length === 0 ||
        checks.some((item) =>
          !(item instanceof HTMLInputElement) || item.type !== "checkbox"
        )
      ) {
        return;
      }

      function summarize() {
        const completed = checks.filter((item) => item.checked).length;
        result.textContent =
          `Bạn đã tự đánh dấu ${completed}/${checks.length} mục. ` +
          "Đây là tự đánh giá, không phải kết quả kiểm thử.";
      }

      button.addEventListener("click", summarize);
      enhancement.hidden = false;
    })();
  </script>
</body>
</html>
```

### Vì sao ví dụ không cần xử lý bàn phím riêng?

- Liên kết giữ `href` và không có trình xử lý can thiệp điều hướng.
- Các ô chọn là `input` thật. JavaScript chỉ đọc thuộc tính `checked` khi tổng hợp, không tự vẽ lại dấu chọn.
- Nút có đúng một trình xử lý `click`. Không có listener `keydown`, không chặn Tab, không tạo `click` giả.
- Phần gợi ý dùng `details`/`summary`, không có biến JavaScript cạnh tranh với trạng thái `open` của phần tử.

Mã được thiết kế chạy **một lần** khi trang tải, với cấu trúc HTML cố định. Không chạy lặp lại đoạn khởi tạo trong Console: làm vậy có thể gắn nhiều listener. Trong ứng dụng có mount/unmount, cần đặt việc gắn và tháo listener theo vòng đời thành phần, thay vì sao chép nguyên đoạn khởi tạo nhiều lần.

### Vì sao nút bị ẩn lúc đầu?

Phần tổng hợp là tính năng tăng cường bằng JavaScript. Nút chỉ xuất hiện sau khi mã đã tìm đúng các phần tử và gắn listener. Nếu script không chạy hoặc thiếu phần tử bắt buộc, ví dụ giữ lớp HTML nền thay vì hiển thị một nút tổng hợp chưa hoạt động. Checkbox và nội dung vẫn hiện diện.

Không dùng CSS ghi đè `display` cho phần tử `[hidden]` ở đây. Cũng không dùng `aria-hidden="true"` như cách vô hiệu hóa một điều khiển vẫn có thể nhận focus.

### Phản hồi động mà không giật focus

Kết quả được ghi bằng `textContent`, không thay cả section hay dựng lại nút. Mã không gọi `focus()` hoặc `blur()`, nên thao tác tổng hợp bằng bàn phím không chủ động chuyển focus khỏi nút.

`role="status"` diễn tả thông tin tư vấn, có `aria-live="polite"` và `aria-atomic="true"` ngầm định. Ví dụ ghi rõ `aria-atomic` và dùng `aria-controls` để chỉ vùng nút cập nhật. Không chuyển focus sang status chỉ vì nội dung đổi. Cách thông báo thực tế vẫn cần kiểm tra với cấu hình công nghệ hỗ trợ mục tiêu. [WAI-ARIA 1.2, status](https://www.w3.org/TR/wai-aria-1.2/#status)

Nếu bấm lại mà lựa chọn không đổi, nội dung kết quả cũng không đổi về ý nghĩa. Không thêm bộ đếm vô nghĩa hoặc xóa/điền lại liên tục chỉ để ép trình đọc màn hình lặp thông báo. Người dùng vẫn có thể đọc vùng kết quả theo cách thông thường.

Đây là tính tổng tại chỗ, không phải lưu tiến độ học tập. Mã không bảo đảm lựa chọn sẽ tồn tại qua lần mở trang sau; một số trình duyệt có thể khôi phục trạng thái biểu mẫu khi điều hướng lại. Ứng dụng thật phải xác định riêng yêu cầu lưu trữ và quyền riêng tư.

## 5. Focus nhìn thấy, thứ tự hợp lý và không bẫy bàn phím

**Focus** là nơi đang nhận tương tác bàn phím, không phải trạng thái đã chọn của checkbox. Dấu chọn cho biết giá trị; đường viền focus giúp biết Space hoặc thao tác tiếp theo tác động vào đâu.

Người dùng cần có dấu hiệu nhìn thấy cho phần tử đang nhận focus bàn phím. Đừng xóa outline mặc định mà không có thay thế phù hợp. CSS của ví dụ thêm `:focus-visible`, không dùng `outline: none`. Màu, độ rõ và nguy cơ bị cắt viền vẫn phải kiểm tra trong bối cảnh hiển thị thực tế. [WAI, Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)

Với trang này, giữ trình tự DOM là cách thiết kế dễ hiểu: điều hướng trước, nội dung và gợi ý sau, rồi các mục tự đánh giá và nút tổng hợp. Tab/Shift+Tab dùng để đi giữa các điểm tương tác; không cần biến mọi khối thành điểm dừng. Quy ước focus và phím trong widget phức tạp cần được thiết kế riêng, không được suy ra rằng phím mũi tên phải chuyển giữa mọi nút độc lập. [WAI APG, Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)

Không thực hiện lệnh chỉ vì người dùng Tab đến nút. Nhận focus không đồng nghĩa yêu cầu đổi ngữ cảnh, chuyển trang hay gửi biểu mẫu. [WAI, On Focus](https://www.w3.org/WAI/WCAG22/Understanding/on-focus.html)

Không chặn Tab để giữ người dùng trong nhóm tự đánh giá. Họ phải ra được khỏi thành phần bằng bàn phím; nếu một thành phần thực sự cần cách thoát khác chuẩn, phải có thiết kế và hướng dẫn tương ứng. Trang minh họa không có lý do để bẫy focus. [WAI, No Keyboard Trap](https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap.html)

## 6. Thực hành kiểm tra: tách kỳ vọng khỏi kết quả đã đo

Các bước dưới đây là **quy trình người học cần chạy**, không phải tuyên bố trang đã được kiểm thử trên trình duyệt hoặc trình đọc màn hình. Việc cú pháp JavaScript hợp lệ, unit test tính đúng số mục hay công cụ quét không báo lỗi không chứng minh toàn bộ hành vi tiếp cận đã đúng.

### 6.1. Kiểm tra chỉ bằng bàn phím

Mở trang trong cấu hình trình duyệt mục tiêu. Ghi lại hệ điều hành, phiên bản trình duyệt và thiết lập điều hướng bàn phím có ảnh hưởng. Bắt đầu không dùng công nghệ hỗ trợ để quan sát hành vi native trước; khi bật trình đọc màn hình, cần phân biệt chế độ đọc với chế độ tương tác.

| Thao tác cần tự thực hiện | Kết quả cần quan sát trong ví dụ |
| --- | --- |
| Dùng Tab và Shift+Tab đi qua trang | Đến được liên kết, summary, hai checkbox và nút tổng hợp; thấy focus và thoát được khỏi nhóm |
| Enter trên liên kết đến phần tự đánh giá | Điều hướng đến đúng fragment; không có script thay thế điều hướng |
| Space trên một checkbox đang có focus | Chỉ mục đó đổi trạng thái; kiểm tra lại cả khi bấm nhãn |
| Mở rồi đóng phần gợi ý bằng bàn phím | Nội dung mở/đóng được, thao tác tiếp tục không bị mắc kẹt |
| Enter, rồi thử riêng Space trên nút tổng hợp | Mỗi lần kích hoạt cập nhật một kết quả đúng với lựa chọn hiện tại, không nhảy trang |
| Chỉ Tab đến nút, chưa kích hoạt | Không tự tổng hợp, không tự gửi hay chuyển focus |
| Đánh dấu 0, 1, rồi 2 mục và tổng hợp từng lần | Kết quả lần lượt là `0/2`, `1/2`, `2/2`, không giả thành chứng nhận hoàn thành |
| Tắt JavaScript rồi tải lại | Nội dung, liên kết, gợi ý và checkbox còn dùng được; nút tổng hợp không hiện |

Space là thao tác đổi trạng thái của checkbox theo mẫu APG. Không yêu cầu nó kích hoạt liên kết như nút; đây là hai loại điều khiển khác nhau. Khi ghi lỗi, ghi rõ phần tử và phím, không chỉ ghi “bàn phím không chạy”. [WAI, Checkbox Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/)

Mục tiêu là sử dụng được chức năng bằng giao diện bàn phím, không phải bắt người dùng mô phỏng đường đi của con trỏ. Với các công việc đơn giản trong ví dụ này, không có lý do nghiệp vụ nào để yêu cầu chuột. [WAI, Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)

### 6.2. Kiểm tra thông tin tiếp cận và công nghệ hỗ trợ

Trong công cụ phát triển của trình duyệt, đối chiếu accessibility tree với ý định thiết kế:

- Liên kết có tên mô tả và đích đúng.
- Nút có vai trò button và tên “Tổng hợp tự đánh giá”.
- Checkbox có nhãn tương ứng và trạng thái phản ánh lựa chọn hiện tại.
- Nhóm có tên “Những điều tôi có thể giải thích”.
- Các heading thể hiện đúng hai phần nội dung chính.

Sau đó thử tổ hợp trình duyệt và trình đọc màn hình mà sản phẩm thực sự hỗ trợ. Kiểm tra tên/vai trò/trạng thái, đường đọc nội dung và cách nhận biết kết quả sau khi tổng hợp. Không yêu cầu một câu đọc thành tiếng giống hệt trên mọi tổ hợp; điều cần xác minh là thông tin có ý nghĩa và thao tác hoàn thành được.

Nếu chỉ kiểm tra được DOM hoặc logic, hãy ghi “đã kiểm tra DOM/logic; chưa kiểm tra trình đọc màn hình”, không ghi “đạt accessibility”. Khi báo lỗi, kèm các bước tái hiện ngắn, mong đợi, thực tế và cấu hình đã dùng. Không ghi âm hay thu thập thao tác của người khác khi chưa có sự cho phép.

## Lỗi thường gặp và cách sửa

| Cách sửa tưởng như vô hại | Vấn đề cần phát hiện | Hướng sửa cho tình huống này |
| --- | --- | --- |
| Đổi `<button>` thành `<div>` để dễ CSS | Mất nền tảng nút native | Giữ nút, chỉnh CSS của nút |
| Gắn Enter/Space và `click` cùng gọi hàm | Có thể chạy lệnh lặp | Giữ một đường kích hoạt ứng dụng qua `click` |
| Gán `innerHTML` cho cả vùng luyện tập | Có thể thay mất điều khiển đang focus và listener | Chỉ cập nhật văn bản kết quả cần đổi |
| Cho cả thẻ bài học thành một liên kết chứa nút | Hai mục đích tương tác lồng nhau | Tách link và button thành phần tử ngang hàng |
| Dùng `tabindex` dương để đổi thứ tự | Thứ tự Tab khó khớp với nội dung | Sắp xếp DOM theo trình tự sử dụng |
| Xóa đường viền focus cho “gọn” | Không biết đang thao tác ở đâu | Giữ dấu hiệu focus đủ rõ |
| Ghi mọi thay đổi vào vùng thông báo lớn | Phản hồi dễ dài dòng, khó tìm kết quả chính | Chỉ thông báo kết quả ngắn sau yêu cầu rõ ràng |
| Đổi `id` checkbox nhưng quên sửa `label for` | Nhãn không còn gắn đúng điều khiển, bấm chữ có thể không đổi mục dự kiến | Giữ `id` duy nhất và cho `for` trùng chính xác; kiểm tra cả bấm nhãn và tên trong accessibility tree |

## Bài thực hành

### Bài 1: Chọn đúng phần tử

Với mỗi yêu cầu, chọn HTML trước khi nghĩ đến listener:

1. “Đến mục giải thích event bubbling”.
2. “Tổng hợp số mục đã tự đánh dấu”.
3. “Tôi có thể giải thích `label for`”, chọn độc lập với các mục khác.
4. “Xem ví dụ bổ sung”, chỉ mở một đoạn hướng dẫn ngay tại chỗ.
5. Một nhóm “Cách hiển thị ví dụ” chỉ được chọn “Ngắn” hoặc “Đầy đủ”.

**Đầu ra cần nộp:** Năm lựa chọn HTML, kèm một câu giải thích cho mỗi lựa chọn. Với mục 1, dùng đích nội trang `#event-bubbling` và tạo heading đích tương ứng; với nhóm radio, khai báo tên nhóm và tên riêng cho hai lựa chọn. Giải thích vì sao lựa chọn vẫn hợp lý khi bỏ toàn bộ CSS. Không trả lời bằng “vì trông giống nút”.

### Bài 2: Mở rộng mà không tạo điều khiển giả

Thêm mục tự đánh giá thứ ba: “Tôi không xử lý lại Enter/Space của nút native”.

Yêu cầu:

- Mục mới dùng checkbox thật, có `id` riêng và nhãn liên kết đúng.
- Giữ cùng `name="tu-kiem"` để đoạn mã tổng hợp hiện có nhận mục mới khi trang tải.
- Đặt HTML mới trước khi tải trang, không thêm điều khiển động sau khởi tạo trong bài tập này.
- Không thêm listener bàn phím, không dùng `role="checkbox"` để vẽ dấu chọn giả.
- Tự thử kết quả `0/3` và `3/3`, đồng thời kiểm tra mục thứ ba bằng bàn phím.

### Bài 3: Phân tích nhánh tăng cường bị lỗi

**Đầu vào:** Dùng trang mẫu làm bản nền cho ba bản sao độc lập, mỗi bản đều bắt đầu bằng `#bo-tong-hop hidden`: (A) tắt JavaScript từ trước khi tải; (B) bỏ hẳn phần tử `#ket-qua` trước khi tải; (C) giữ mọi thứ nhưng đổi checkbox `#hieu-link` thành `input type="text"` trước khi tải. Không gộp ba lỗi vào một bản, không thay đổi HTML sau khi script đã khởi tạo.

**Đầu ra cần nộp:** Bảng ba hàng với các cột: mã có chạy đến bước gắn listener không, nút tổng hợp có được hiện không, phần nội dung nào vẫn còn, cách phục hồi. Tách rõ “dự đoán từ mã” với “đã quan sát trên trình duyệt”. Nêu vì sao test gọi trực tiếp listener `click` trên đối tượng giả không xác minh được phím Space của checkbox.

### Bài 4: Rà lại một thẻ giao diện

Tạo trên giấy một thẻ bài học có tiêu đề, liên kết “Đọc bài” và nút “Tổng hợp”. Viết cấu trúc HTML để hai hành động không lồng nhau. Mô tả thứ tự Tab dự kiến và những điều bạn **chưa thể kết luận** chỉ từ việc đọc HTML.

**Đầu vào cụ thể:** Tiêu đề thẻ là “Sự kiện trong DOM”; liên kết dẫn đến một phần nội trang có `id="bai-dom"`; nút sẽ dùng cho lệnh tổng hợp tại chỗ, không gửi biểu mẫu. **Đầu ra cần nộp:** Một đoạn HTML gồm thẻ và phần đích có heading, bảng thứ tự các điểm Tab trong đoạn đó khi chưa thêm JavaScript, cùng ba kiểm tra phải thực hiện thật trước khi nghiệm thu. Bài này yêu cầu thiết kế cấu trúc và kế hoạch kiểm tra, chưa yêu cầu triển khai logic của nút.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Điểm xuất phát lần lượt là liên kết có đích thật, nút lệnh, checkbox có nhãn, disclosure native và nhóm radio. Cấu trúc tối thiểu có thể là:

```html
<a href="#event-bubbling">Đến mục giải thích event bubbling</a>
<h2 id="event-bubbling">Event bubbling</h2>

<button type="button">Tổng hợp số mục đã tự đánh dấu</button>

<input type="checkbox" id="biet-label">
<label for="biet-label">Tôi có thể giải thích label for</label>

<details>
  <summary>Xem ví dụ bổ sung</summary>
  <p>Ví dụ bổ sung về cách gắn nhãn cho một điều khiển.</p>
</details>

<fieldset>
  <legend>Cách hiển thị ví dụ</legend>
  <input type="radio" id="ngan" name="cach-hien-thi" value="ngan">
  <label for="ngan">Ngắn</label>
  <input type="radio" id="day-du" name="cach-hien-thi" value="day-du">
  <label for="day-du">Đầy đủ</label>
</fieldset>
```

Liên kết biểu diễn đích đến; nút biểu diễn yêu cầu thực hiện lệnh và cần logic ứng dụng để tính tổng. Checkbox biểu diễn một lựa chọn độc lập; `details` diễn tả mở nội dung bổ sung; hai radio cùng `name` trong nhóm này chỉ cho chọn một giá trị. Bỏ CSS không làm mất các quan hệ đó. Đoạn trên minh họa lựa chọn phần tử, không triển khai phép tổng hợp.

**Bài 2.** Thêm ngay trong fieldset, trước khi tải trang:

```html
<div class="choice">
  <input type="checkbox" id="hieu-native" name="tu-kiem">
  <label for="hieu-native">Tôi không xử lý lại Enter/Space của nút native</label>
</div>
```

Không cần sửa công thức đếm: danh sách được lấy khi khởi tạo từ các input cùng `name`, nên có ba mục và kết quả biên là `0/3`, `3/3`. Nếu chỉ thêm sau khởi tạo, mảng `checks` cũ không tự cập nhật; đó là yêu cầu thành phần động khác, ngoài phạm vi bài này. `for` đúng giúp nhãn gắn với checkbox; thao tác bàn phím vẫn phải kiểm tra thật.

**Bài 3.** Kết quả dự đoán từ luồng mã:

| Bản sao | Đến bước gắn listener? | Nút tổng hợp hiện? | Phần còn lại và phục hồi |
| --- | --- | --- | --- |
| A: tắt JavaScript | Không, script không thực thi | Không | Nội dung, liên kết, disclosure và hai checkbox còn; bật JavaScript và tải lại nếu muốn dùng tổng hợp |
| B: thiếu kết quả | Không, guard gặp `result` không đúng kiểu | Không | Nội dung và checkbox còn nhưng mất vùng kết quả; khôi phục đúng `p#ket-qua` và tải lại |
| C: một input là text | Không, guard phát hiện `type !== "checkbox"` | Không | Nội dung còn, nhưng một lựa chọn đã thành ô text sai yêu cầu; sửa lại `type="checkbox"` và tải lại |

Guard chỉ ngăn tăng cường bị hỏng; nó không tự sửa HTML hoặc bảo đảm các nội dung còn lại đều tiếp cận được. Gọi listener trên đối tượng giả chỉ kiểm tra logic tổng hợp; đối tượng đó không có cơ chế kích hoạt native, thứ tự Tab hay accessibility tree thật. Chỉ ghi “đã quan sát” sau khi thực hiện trên cấu hình trình duyệt đã nêu.

**Bài 4.** Một cấu trúc đáp ứng yêu cầu:

```html
<article aria-labelledby="the-dom">
  <h2 id="the-dom">Sự kiện trong DOM</h2>
  <a href="#bai-dom">Đọc bài: Sự kiện trong DOM</a>
  <button type="button">Tổng hợp</button>
</article>
<section aria-labelledby="bai-dom">
  <h2 id="bai-dom">Nội dung bài: Sự kiện trong DOM</h2>
  <p>Giải thích về lan truyền sự kiện trong cây DOM.</p>
</section>
```

| Thứ tự dự kiến trong đoạn HTML | Điểm tương tác |
| --- | --- |
| 1 | Liên kết Đọc bài |
| 2 | Nút Tổng hợp |

Liên kết và nút là hai phần tử ngang hàng trong thẻ, không chứa nhau; heading và đoạn văn không cần thêm vào thứ tự Tab. Phải thử thật (1) Tab/Shift+Tab và dấu hiệu focus trong bố cục cuối, (2) đích fragment và khả năng tiếp tục điều hướng, (3) tên/vai trò/đường đọc bằng công nghệ hỗ trợ mục tiêu. Không kết luận nút đã tính tổng chỉ từ HTML này; cần logic ứng dụng và kiểm tra riêng.

</details>

## Câu hỏi tự kiểm tra

1. Một liên kết được CSS vẽ giống nút có bắt buộc phải đổi thành `button` không? Tiêu chí quyết định là gì?
2. `tabindex="0"` và `role="button"` mỗi thuộc tính giải quyết phần nào, và còn thiếu điều gì?
3. Vì sao listener `click` không có nghĩa là ứng dụng chỉ hỗ trợ chuột?
4. Trạng thái checkbox đã chọn khác focus bàn phím như thế nào?
5. Vì sao cập nhật `role="status"` không đòi hỏi chuyển focus sang kết quả trong ví dụ?
6. Một bộ test dùng DOM giả đều đạt và không có lỗi cú pháp cho phép khẳng định những gì về khả năng tiếp cận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Nếu mục đích là đi đến một địa chỉ, giữ liên kết có `href` thật; nếu là thực hiện lệnh, chọn nút. Hình dáng không quyết định ý nghĩa.
2. `tabindex="0"` có thể thêm điểm focus tuần tự; `role="button"` mô tả vai trò cho công nghệ hỗ trợ. Chúng không tự cung cấp xử lý kích hoạt bàn phím, tên rõ ràng hay phản hồi; nút HTML thật thường là lựa chọn ít lỗi hơn.
3. Nút native có thể phát sinh `click` khi kích hoạt bằng bàn phím và các cơ chế khác. Ứng dụng nên dùng một đường xử lý lệnh đó, tránh gọi lại cùng logic ở `keydown`; vẫn thử thật các cách kích hoạt mục tiêu.
4. Dấu chọn là giá trị dữ liệu của checkbox, còn focus là nơi nhận thao tác tiếp theo. Checkbox có thể vẫn được chọn sau khi focus đã sang nút khác, nên cần phân biệt cả hai dấu hiệu.
5. Đây là thông tin tư vấn sau thao tác tại chỗ, không mở ngữ cảnh tương tác mới. Giữ focus giúp tiếp tục công việc; vùng status diễn tả cập nhật cho công nghệ hỗ trợ, nhưng cách thông báo thực tế cần kiểm tra theo tổ hợp hỗ trợ.
6. Chỉ khẳng định các nhánh logic đã được mô hình và kiểm tra, cùng khả năng phân tích cú pháp của mã đó. Chưa chứng minh thứ tự Tab native, khả năng nhìn thấy focus, tên trong accessibility tree hoặc thông báo của trình đọc màn hình; cần kiểm tra trên môi trường thật.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu từng tương tác: đích đến dùng `a[href]`, lệnh dùng `button`, lựa chọn dùng điều khiển phù hợp.
- [ ] Kiểm tra mỗi liên kết có đích thật; các fragment trỏ tới `id` hiện diện và duy nhất.
- [ ] Kiểm tra nút tổng hợp khai báo `type="button"`, không vô tình gửi/reset biểu mẫu.
- [ ] Đối chiếu `label for` với `id` checkbox và tên nhóm trong `legend`.
- [ ] Xác nhận không có điều khiển tương tác lồng trong liên kết/nút và không thêm `tabindex` dương để vá thứ tự.
- [ ] Đi hết và quay ngược bằng Tab/Shift+Tab trên cấu hình mục tiêu; không mắc kẹt trong nhóm.
- [ ] Quan sát dấu hiệu focus ở từng điểm tương tác trong bố cục thực, kể cả khi cuộn đến rìa vùng chứa.
- [ ] Thử Enter/Space trên nút và Space trên checkbox; không có listener phím gọi trùng công việc.
- [ ] Kiểm tra các kết quả `0/2`, `1/2`, `2/2` và kích hoạt lặp; chỉ vùng kết quả đổi, mã không chủ động giật focus.
- [ ] Tắt JavaScript trước khi tải lại để kiểm tra lớp nền; thử riêng lỗi cấu trúc trước khởi tạo trên bản sao rồi sửa lại.
- [ ] Kiểm tra tên/vai trò/trạng thái và phản hồi status bằng tổ hợp trình duyệt/công nghệ hỗ trợ đã chọn.
- [ ] Ghi cấu hình, bước thử và kết quả thực tế; đánh dấu mục chưa chạy, không coi test logic là chứng nhận accessibility.

## Kết luận

Hãy xem phần tử HTML đúng nghĩa là nền móng của tương tác, không phải lớp trang trí sau cùng. Dùng liên kết cho đích đến, nút cho lệnh và điều khiển native cho dữ liệu; JavaScript bổ sung công việc ứng dụng thay vì xây lại thao tác bàn phím có sẵn. Sau đó kiểm tra phần còn lại: nhãn, phản hồi, focus, khả năng thoát và trải nghiệm thực tế. “Dùng native” là một quyết định kỹ thuật tốt, không phải giấy chứng nhận rằng cả trang đã tiếp cận được.

## Tài liệu tham khảo

1. [WHATWG HTML — Phần tử a](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element). Tra ngữ nghĩa của hyperlink có `href` và giới hạn nội dung tương tác lồng bên trong.
2. [WHATWG HTML — Phần tử button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element). Tra các loại nút và hành vi gửi/reset để khai báo `type` đúng ý định.
3. [WAI APG — Read Me First](https://www.w3.org/WAI/ARIA/apg/practices/read-me-first/). Tra giới hạn của ARIA, trách nhiệm đi kèm vai trò và yêu cầu kiểm tra tương thích công nghệ hỗ trợ.
4. [WAI APG — Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/). Đối chiếu cách kích hoạt nút bằng Enter/Space và quyết định focus theo công việc của nút.
5. [WAI — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/). Tra cách gắn nhãn tường minh và lý do `for` phải trùng `id` của điều khiển.
6. [WAI-ARIA 1.2 — Vai trò status](https://www.w3.org/TR/wai-aria-1.2/#status). Tra ngữ nghĩa thông tin tư vấn, giá trị live-region ngầm định và quan hệ với điều khiển cập nhật.
