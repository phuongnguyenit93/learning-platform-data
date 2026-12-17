# Nối tệp JavaScript vào trang HTML, cập nhật văn bản khi bấm nút và tìm lỗi đường dẫn trong Network

> **Trọng tâm:** Nối đúng tài nguyên, chọn đúng phần tử và đăng ký đúng hàm xử lý là ba điều kiện riêng của một nút tương tác. Nguyên tắc cốt lõi là chẩn đoán theo bằng chứng từ URL, phản hồi mạng, Console và DOM, rồi chỉ đổi một yếu tố mỗi lần.

## Mục tiêu học tập

- Nối một tệp classic JavaScript ngoài bằng `script[src]` có `defer` và giải thích thời điểm mã đọc DOM.
- Dự đoán URL từ `src` tương đối hoặc từ gốc origin, rồi đối chiếu với Request URL.
- Tạo handler đọc giá trị nhập tại lúc bấm và cập nhật đúng vùng bằng `textContent`.
- Phân biệt lỗi tải mã, lỗi selector, lỗi đăng ký listener và nhánh dữ liệu không hợp lệ.
- Kiểm chứng chuỗi bấm, nhập trống và reset bằng kết quả quan sát được, không dựa riêng vào trạng thái HTTP.

Một nút đã xuất hiện trên trang chưa chứng minh tệp JavaScript đã được tải, và tệp đã tải cũng chưa chứng minh trình xử lý cú bấm đã được đăng ký. Bài học này đi hết một vòng nhỏ của ứng dụng trình duyệt: nối hai tệp, lấy phần tử, nhận sự kiện, đổi văn bản và dùng bằng chứng để tìm đúng lớp lỗi.

Sản phẩm thực hành là bảng bắt đầu bài học. Người dùng nhập tên bài, bấm nút và nhìn thấy một thông báo có số lượt hợp lệ. Dữ liệu chỉ nằm trên trang, không gửi ra mạng, không cần thư viện hay API phía máy chủ. Qua ví dụ này, ta tạo nền để sau đó tích hợp biểu mẫu, Fetch và các tính năng khác mà không nhầm lỗi nạp mã với lỗi nghiệp vụ.

## 1. Tách ba hợp đồng của một tương tác

Hãy viết ra ba điều kiện trước khi sửa một trang “bấm không chạy”:

| Hợp đồng | Điều cần khớp trong bài thử | Bằng chứng có thể thu thập |
| --- | --- | --- |
| HTML ↔ tài nguyên | `src` trỏ tới URL trả về đúng mã của `app.js` | Network: Request URL, Status, Headers, Response |
| HTML ↔ JavaScript | Các `id` được mã tìm kiếm tồn tại trong tài liệu khi khởi tạo | Elements, kết quả truy vấn, thông báo thiếu phần tử |
| Sự kiện ↔ hành vi | Nút có listener, listener đọc dữ liệu và ghi đúng vùng kết quả | Bấm nút, breakpoint hoặc log trong handler, thay đổi văn bản |

Cách chia này là một chiến lược chẩn đoán. Ví dụ, khi máy chủ trả trang HTML thay cho `app.js`, sửa phép nối chuỗi trong handler không thay đổi được kết quả. Khi tên `id` sai, chuyển `src` từ tương đối sang tuyệt đối cũng không giải quyết được selector trả `null`.

Đừng bắt đầu bằng cách đồng thời đổi tên file, thêm thời gian chờ và chép script vào HTML. Khi nhiều biến cùng thay đổi, một lần chạy thành công không cho biết lỗi ban đầu nằm ở đâu.

### Luồng cần kiểm chứng

Sơ đồ mô tả các chặng của bài thử, không yêu cầu một lần mạng thành công đồng nghĩa mọi chặng sau đều đã hoàn tất.

```mermaid
flowchart TD
    HTML["HTML khai báo script src"] --> URL["Trình duyệt phân giải URL"]
    URL --> Response["Nhận phản hồi mã JavaScript"]
    Response --> Execute["Thực thi sau khi phân tích HTML"]
    Execute --> Find{"Đủ phần tử bắt buộc?"}
    Find -->|Không| Error["Báo lỗi cấu trúc rồi dừng"]
    Find -->|Có| Listen["Đăng ký listener một lần"]
    Listen --> Click["Người học bấm Bắt đầu"]
    Click --> Validate{"Tên sau trim có nội dung?"}
    Validate -->|Không| Prompt["Yêu cầu nhập tên; giữ số đếm"]
    Validate -->|Có| Render["Tăng số đếm và cập nhật văn bản"]
```

## 2. Nối tệp và chọn thời điểm truy vấn DOM

Một tệp ngoài được gắn vào HTML bằng phần tử `script` có `src` và thẻ đóng:

```html
<script defer src="./assets/app.js"></script>
```

Ví dụ sử dụng **classic script ngoài có `defer`**. Trình duyệt có thể tải mã trong lúc phân tích HTML; mã được thực thi sau khi việc phân tích tài liệu kết thúc. Vì vậy các phần tử được viết sẵn trong `body` của chính tài liệu có thể được truy vấn khi `app.js` khởi tạo. Không thêm `async` cho bài thử này, vì điều đó thay đổi bảo đảm thời điểm thực thi. [HTML Standard mô tả các chế độ nạp script](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element).

`defer` không sửa được đường dẫn sai, cú pháp JavaScript sai hay một phần tử không hề có trong HTML. Nó cũng không có nghĩa mọi dữ liệu của ứng dụng đã tải xong. Trong ví dụ không có thao tác bất đồng bộ nào cần đợi sau khi DOM ban đầu sẵn sàng.

File `app.js` chứa **mã JavaScript**, không chứa thêm cặp thẻ `<script>`. Bên trong HTML cũng không cần một bản sao của cùng đoạn mã. Chỉ gắn tệp một lần để tránh vô tình đăng ký nhiều listener.

Khi chuyển sang `type="module"`, ta cần xem lại chế độ nạp và quy tắc phạm vi của module. Bài này giữ một kiểu script duy nhất để dễ đối chiếu kết quả.

## 3. Sản phẩm mẫu: bảng bắt đầu bài học

### Cấu trúc và cách mở

Tạo một thư mục thử nghiệm có đúng cấu trúc sau:

```text
lesson-board/
├── index.html
└── assets/
    └── app.js
```

Mở thư mục bằng máy chủ phát triển hoặc máy chủ HTTP tĩnh của môi trường đang dùng. Trong các phép tính dưới đây, giả sử máy chủ phục vụ `lesson-board` tại `http://localhost:8000/`, nên địa chỉ trang là `http://localhost:8000/index.html`. Đây là địa chỉ minh họa, không phải yêu cầu phải dùng một cổng cố định.

Nếu công cụ của bạn chọn cổng khác hoặc đặt thư mục dưới một tiền tố, lấy **URL thực tế trên thanh địa chỉ** để kiểm tra. Không dán đường dẫn ổ đĩa Windows như `C:\projects\lesson-board\assets\app.js` vào thuộc tính `src` của ứng dụng HTTP.

### File `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng bắt đầu bài học</title>
  <script defer src="./assets/app.js"></script>
</head>
<body>
  <main>
    <h1>Bảng bắt đầu bài học</h1>
    <p>Nhập tên một bài rồi bấm Bắt đầu.</p>

    <label for="lesson-title">Tên bài</label>
    <input id="lesson-title" type="text" value="DOM và sự kiện">

    <button id="start-lesson" type="button">Bắt đầu</button>
    <button id="reset-board" type="button">Đặt lại</button>

    <p id="lesson-message" role="status">Chưa bắt đầu bài nào.</p>
    <noscript>Hãy bật JavaScript để sử dụng hai nút của bảng thử nghiệm.</noscript>
  </main>
</body>
</html>
```

### File `assets/app.js`

```javascript
(() => {
  "use strict";

  console.info("[lesson-board] script started");

  const titleInput = document.querySelector("#lesson-title");
  const startButton = document.querySelector("#start-lesson");
  const resetButton = document.querySelector("#reset-board");
  const message = document.querySelector("#lesson-message");

  if (!titleInput || !startButton || !resetButton || !message) {
    console.error("[lesson-board] Thiếu phần tử bắt buộc; chưa gắn listener.");
    return;
  }

  const defaultTitle = "DOM và sự kiện";
  const initialMessage = message.textContent;
  let validStarts = 0;

  function startLesson() {
    const title = titleInput.value.trim();

    if (title === "") {
      message.textContent = "Hãy nhập tên bài trước khi bắt đầu.";
      titleInput.focus();
      return;
    }

    validStarts += 1;
    message.textContent = `Bắt đầu "${title}". Số lượt hợp lệ: ${validStarts}.`;
  }

  function resetBoard() {
    validStarts = 0;
    titleInput.value = defaultTitle;
    message.textContent = initialMessage;
    titleInput.focus();
  }

  startButton.addEventListener("click", startLesson);
  resetButton.addEventListener("click", resetBoard);

  console.info("[lesson-board] listeners ready");
})();
```

Giữ nguyên dấu ngoặc, dấu nháy và tên `id` ở lần chạy đầu. Hãy làm ví dụ hoạt động trước rồi mới thay đổi từng yếu tố để học cách đọc bằng chứng.

### Kết quả chấp nhận

Các kết quả sau là kỳ vọng của mã mẫu, không phải số liệu đo trên một máy cụ thể:

| Thao tác | Văn bản cần thấy |
| --- | --- |
| Vừa mở trang | `Chưa bắt đầu bài nào.` |
| Bấm Bắt đầu với tên mặc định | `Bắt đầu "DOM và sự kiện". Số lượt hợp lệ: 1.` |
| Đổi tên thành `Fetch cơ bản`, bấm tiếp | `Bắt đầu "Fetch cơ bản". Số lượt hợp lệ: 2.` |
| Nhập ba dấu cách rồi bấm | `Hãy nhập tên bài trước khi bắt đầu.` |
| Nhập `Biểu mẫu`, bấm sau lần nhập trống | `Bắt đầu "Biểu mẫu". Số lượt hợp lệ: 3.` |
| Bấm Đặt lại | `Chưa bắt đầu bài nào.`; ô nhập về tên mặc định |
| Bấm Bắt đầu sau Đặt lại | Số lượt hợp lệ là `1`, không phải `4` |

Mở Console để tìm hai dấu mốc `script started` và `listeners ready`. Chúng phục vụ hai câu hỏi khác nhau: mã đã bắt đầu thực thi chưa, và đường khởi tạo có đi tới chỗ đăng ký listener hay chưa. Nếu Console đang lọc mất thông báo mức Info, bỏ bộ lọc trước khi kết luận.

### Vì sao thiết kế theo cách này?

1. **HTML giữ cấu trúc, JavaScript giữ hành vi.** Có thể kiểm tra riêng URL của mã và các phần tử trên trang. Không cần tìm hành vi trong chuỗi thuộc tính `onclick`.
2. **Một lần khởi tạo, nhiều lần xử lý sự kiện.** `addEventListener` ở ngoài `startLesson`, nên mỗi lượt bấm không tự gắn thêm một listener mới. Hàm reset chỉ đổi trạng thái, không khởi tạo lại trang.
3. **Trạng thái đếm độc lập với dòng thông báo.** `validStarts` là số, không phải một con số phải tách ngược từ nội dung đang hiển thị. Nhánh nhập trống trả về trước phép tăng.
4. **Kết quả là văn bản.** Gán `textContent` cho vùng kết quả khiến tên bài được hiển thị như chuỗi. Không cần diễn giải tên bài thành HTML. Việc gán cũng thay nội dung con của vùng đó, nên không đặt các nút cần giữ bên trong chính vùng thông báo. [DOM Standard định nghĩa sự kiện và `textContent`](https://dom.spec.whatwg.org/).
5. **Lỗi cấu trúc dừng ở chỗ dễ thấy.** Nếu đổi `id="lesson-message"` thành tên khác trong một bản sao, mã thông báo thiếu phần tử rồi dừng. Nó không báo sẵn sàng và không để một lỗi `null` xuất hiện mãi tới lần người dùng bấm nút.

Hai nút dùng `type="button"` để ý định của ví dụ rõ ràng, kể cả khi sau này người học đặt chúng vào một biểu mẫu. Bài thử này không xử lý việc gửi form.

## 4. Đọc đường dẫn như URL, không như vị trí của tab biên tập

Giả sử trang hiện tại là `http://localhost:8000/courses/browser/index.html` và không có phần tử `base` thay đổi URL nền. Ta có các kết quả dự kiến:

| Giá trị `src` trong HTML | URL được phân giải |
| --- | --- |
| `./assets/app.js` | `http://localhost:8000/courses/browser/assets/app.js` |
| `assets/app.js` | `http://localhost:8000/courses/browser/assets/app.js` |
| `../assets/app.js` | `http://localhost:8000/courses/assets/app.js` |
| `/assets/app.js` | `http://localhost:8000/assets/app.js` |

Dấu `/` ở đầu chọn đường dẫn từ gốc của origin, không phải từ thư mục dự án bạn đang mở trong trình soạn thảo. Đường dẫn tương đối được giải với URL nền; khi cần kiểm chứng, dùng URL API thay vì đếm thư mục bằng mắt. [URL Standard định nghĩa phân tích và phân giải URL](https://url.spec.whatwg.org/).

Trong Console của đúng trang, chạy:

```javascript
const scriptElement = document.querySelector("script[src]");
console.table({
  page: window.location.href,
  base: document.baseURI,
  writtenSrc: scriptElement?.getAttribute("src"),
  resolvedSrc: scriptElement?.src
});
```

Có thể dự đoán độc lập với trang đang mở:

```javascript
const page = "http://localhost:8000/courses/browser/index.html";
console.log(new URL("./assets/app.js", page).href);
console.log(new URL("/assets/app.js", page).href);
```

`resolvedSrc` cho biết URL của thuộc tính đã được phân giải, **không phải bằng chứng nội dung tệp đã thực thi**. Ta vẫn cần Network và kết quả tương tác.

Đặc biệt, đừng bỏ qua dấu `/` cuối một địa chỉ thư mục. URL `http://localhost:8000/courses/browser` và `http://localhost:8000/courses/browser/` có thể cho cơ sở phân giải khác nhau. Máy chủ có thể chuyển hướng về địa chỉ có dấu `/`; hãy đọc URL cuối cùng thực sự được tải, không chỉ URL vừa gõ.

Với cấu trúc `lesson-board` ở ví dụ, nếu `src` đã phân giải thành `/assets/app.js` nhưng máy chủ chỉ xuất bản `/lesson-board/assets/app.js`, lỗi nằm ở sự không khớp giữa cấu hình phục vụ và URL. Không chữa bằng cách ghi cứng đường dẫn ổ đĩa.

## 5. Tìm lỗi nạp mã bằng Network trước khi sửa handler

Trong Chrome DevTools, Network ghi các yêu cầu khi công cụ đang mở. Mở bảng này **trước khi tải lại trang**; chọn yêu cầu `app.js`, đọc Headers để xem URL và trạng thái, rồi đọc Response để xem nội dung nhận được. Tham khảo [hướng dẫn quan sát Network](https://developer.chrome.com/docs/devtools/network/) và [tài liệu tham chiếu Network](https://developer.chrome.com/docs/devtools/network/reference).

Một lượt điều tra có kiểm soát:

1. Giữ bản HTML và JavaScript đang cần kiểm tra, mở Network, bảo đảm đang ghi, bỏ bộ lọc cũ.
2. Tải lại trang rồi lọc theo `app.js`. Nếu lọc theo tên không ra, xem lại danh sách đầy đủ trước.
3. Đối chiếu **Request URL** với URL bạn tính từ `src` và `document.baseURI`.
4. Đọc trạng thái và phản hồi thực tế. Đừng ghi “mã đã đúng” chỉ vì thấy một dòng `200`.
5. Quay lại Console và thao tác với bảng để kiểm chứng phần thực thi.

Bảng sau là những tình huống chẩn đoán giả định dành cho chính bài thử:

| Bằng chứng | Giả thuyết nên kiểm tra tiếp | Thao tác kiểm chứng |
| --- | --- | --- |
| URL chứa `/asset/app.js`, trong cây thư mục là `assets/app.js` | Viết thiếu chữ `s` ở HTML | Sửa riêng `src`, tải lại và so URL |
| URL đúng nhưng phản hồi `404` | Máy chủ không xuất bản tệp tại URL đó | Đối chiếu gốc phục vụ, tên file và cấu hình tuyến |
| URL đúng, trạng thái `200`, Response bắt đầu bằng HTML của trang chủ | Máy chủ đã trả fallback HTML thay cho mã | Sửa tuyến tài nguyên tĩnh; kiểm tra lại nội dung phản hồi |
| Response là đúng JS, Console có lỗi cú pháp | Tải tài nguyên thành công nhưng mã không thể được đánh giá | Sửa lỗi tại dòng Console nêu, không đổi đường dẫn |
| Có `script started`, rồi báo thiếu phần tử | Một hoặc nhiều selector không khớp HTML | Đối chiếu bốn `id` trong Elements |
| Có cả hai log, tên nhập trống chỉ hiện yêu cầu nhập | Nhánh kiểm tra dữ liệu đang hoạt động | Nhập tên hợp lệ và thử lại |
| Tệp nhận được còn chứa câu log cũ | Có thể đang nhận bản lưu cũ hoặc phục vụ thư mục khác | Kiểm tra bản Response; thử Disable cache khi DevTools mở và tải lại |

Ở tình huống trả HTML, Console có thể báo lỗi phân tích hoặc từ chối loại nội dung tùy phản hồi và chính sách. Đừng dựa vào duy nhất tên lỗi để kết luận. Kiểm tra cả `Content-Type` và Response; máy chủ nên phục vụ JavaScript với kiểu nội dung thích hợp, chẳng hạn `text/javascript`. Không tắt các cơ chế bảo vệ để buộc một phản hồi sai được chạy.

Nếu thấy `304` hoặc dấu hiệu dùng cache, không tự kết luận tài nguyên bị hỏng. Hãy kiểm tra mã hiện được dùng và hành vi. Việc tắt cache chỉ là một cách tách biến trong lúc chẩn đoán, không phải giải pháp cho đường dẫn sai.

Một lỗi phân biệt chữ hoa/thường có thể bị che trên môi trường này nhưng lộ ở môi trường khác. Giữ cách viết `assets/app.js` thống nhất thay vì dựa vào việc `App.js` tình cờ vẫn được máy chủ phát triển tìm thấy.

## 6. Khi script đã chạy nhưng nút chưa cho đúng kết quả

### Đăng ký hàm, không gọi hàm khi đăng ký

Trong mã mẫu, ta truyền tham chiếu `startLesson`:

```javascript
startButton.addEventListener("click", startLesson);
```

Không đổi thành:

```javascript
startButton.addEventListener("click", startLesson());
```

Ở cách thứ hai, biểu thức gọi hàm được tính ngay lúc khởi tạo; kết quả trả về của nó được dùng làm đối số. Trong ví dụ, việc đó làm thay đổi bảng sớm và không đăng ký hành vi như người viết mong muốn. Khi cần truyền đối số của riêng mình, có thể dùng một hàm bọc rõ ràng thay vì gọi ngay trong biểu thức đăng ký.

### Selector và giá trị nhập là hai loại lỗi khác nhau

`document.querySelector("#lesson-title")` tìm phần tử; `titleInput.value` đọc dữ liệu hiện tại của phần tử đã tìm. Đổi tên ô nhập không có nghĩa đã đổi tên selector trong JavaScript. Nhập chuỗi rỗng không làm phần tử biến mất.

Vì `startLesson` đọc `.value` **trong handler**, lần bấm tiếp theo thấy tên mới người học vừa nhập. Nếu lấy tên một lần khi khởi tạo rồi luôn dùng biến đó, nội dung sau này sẽ không phản ánh thay đổi trong ô nhập.

### Đổi đúng vùng văn bản

Gán kết quả cho `message.textContent`, không phải `document.textContent` hay phần tử `main` bao quanh cả bảng. Dùng mục tiêu nhỏ giúp tránh xóa các phần tử giao diện mà mã vẫn đang giữ tham chiếu.

Thử nhập tên bài là `<strong>DOM</strong>`. Kỳ vọng chuỗi dấu ngoặc và tên thẻ xuất hiện như văn bản trong thông báo; không kỳ vọng một đoạn chữ đậm mới được tạo. Đây là phép thử hợp đồng hiển thị, không phải lý do đổi sang `innerHTML`.

### Một cú bấm không được tính hai lần

Trong ví dụ, mỗi lần bấm hợp lệ tăng đúng một. Nếu thấy số tăng hai, kiểm tra xem HTML có gắn cùng tệp hai lần, hay mã khởi tạo đã được gọi lặp hay không. Đừng chữa bằng cách chia số đếm cho hai; điều đó che lỗi đăng ký listener và làm kết quả sai khi đường khởi tạo thay đổi.

Dòng log ở đầu tệp giúp phát hiện một số trường hợp khởi tạo lặp. Với một ứng dụng lớn, cần quản lý vòng đời khởi tạo và hủy listener rõ ràng; trong bài thử tĩnh này, giữ một thẻ script và một lượt khởi tạo là đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Viết `./asset/app.js` trong khi máy chủ có thư mục `assets`. | URL được phân giải hợp lệ nhưng trỏ sai tài nguyên; mã không tới bước khởi tạo. | Sửa riêng tên thư mục trong `src`, tải lại và kiểm tra Request URL cùng Response. |
| Thấy `200` nên kết luận JavaScript đã chạy. | Máy chủ có thể trả HTML fallback; tải thành công không bảo đảm loại nội dung và mã đúng. | Đọc Response, kiểm tra Content-Type và các log thực thi; sửa tuyến phục vụ tài nguyên thay vì tắt bảo vệ trình duyệt. |
| Đổi `id` trong HTML nhưng không đổi selector. | Truy vấn trả `null`; gọi phương thức trên giá trị đó có thể dừng khởi tạo. | Đối chiếu đúng tài liệu trong Elements, sửa cặp id–selector và giữ kiểm tra thiếu phần tử trước khi gắn listener. |
| Đăng ký bằng `addEventListener("click", startLesson())`. | Hàm chạy ngay khi khởi tạo và giá trị trả về được dùng thay cho handler mong muốn. | Truyền `startLesson` hoặc một hàm bọc; kiểm chứng bảng không đổi trước cú bấm đầu. |
| Đọc `.value` một lần ở đầu file rồi dùng mãi. | Dữ liệu bị chụp trước tương tác; tên nhập sau đó không xuất hiện trong kết quả. | Đọc giá trị trong handler và thử hai tên khác nhau ở hai lần bấm liên tiếp. |
| Gắn tệp hai lần rồi chữa số đếm tăng hai bằng phép chia. | Mỗi lần khởi tạo tạo một bộ listener mới; sửa kết quả che lỗi vòng đời. | Bỏ khai báo trùng, tải lại, kiểm tra log khởi tạo và chứng minh một cú bấm hợp lệ chỉ tăng một. |
| Gán `textContent` cho `main` chứa toàn bộ bảng. | Các phần tử con của vùng đích bị thay bằng văn bản; giao diện và nút biến mất. | Chỉ ghi vào `#lesson-message`, kiểm tra ô nhập và hai nút vẫn dùng được sau nhiều lần cập nhật. |

## Bài thực hành

Mỗi bài dùng một bản sao riêng. Đầu vào và kết quả dưới đây là tình huống kiểm thử, không phải số đo thực tế. Ghi URL trang, `src`, phản hồi và Console trước khi sửa; chỉ đổi một yếu tố ở mỗi lượt.

1. **Lần theo đường dẫn sai.** Trang ở `http://localhost:8000/lab/index.html`, không có phần tử `base`; máy chủ phục vụ tệp tại `/lab/assets/app.js`. HTML lại ghi `./asset/app.js`. Hãy nộp URL dự kiến trước khi mở Network, URL sau khi sửa, và ba bằng chứng cho thấy tài nguyên đúng đã tới được bước khởi tạo. Không giả định máy chủ phải trả một mã lỗi cố định.
2. **Tách lỗi cấu trúc khỏi lỗi mạng.** Trong bản mẫu đang hoạt động, chỉ đổi `id="start-lesson"` thành `id="start-course"`; không đổi JavaScript. Nộp các dấu mốc Console còn có hoặc không có, trạng thái listener kỳ vọng, và một thay đổi nhỏ nhất để khôi phục. Sau sửa, kiểm tra một cú bấm tăng đúng một.
3. **Kiểm chứng nhánh dữ liệu biên.** Dùng nguyên bản mẫu với số đếm ban đầu bằng 0. Nhập ba dấu cách rồi bấm, sau đó nhập `Biểu mẫu` và bấm hai lần. Nộp ba thông báo theo thứ tự, vị trí cần nhận focus ở lượt nhập trống, và giải thích dòng nào ngăn lần nhập trống tăng số.
4. **Thiết kế phép thử reset đầu-cuối.** Dùng nguyên bản mẫu: bấm hai lần với tên mặc định, bấm Đặt lại, nhập `Fetch cơ bản`, rồi bấm Bắt đầu. Nộp bảng kỳ vọng sau từng chặng gồm giá trị ô nhập, dòng thông báo và số đếm. Nếu lượt cuối hiện số 3 hoặc tên mặc định, chỉ ra đúng trách nhiệm cần sửa cho từng lỗi, không khởi tạo lại listener.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. URL sai là `http://localhost:8000/lab/asset/app.js`; sửa `src` thành `./assets/app.js` cho URL `http://localhost:8000/lab/assets/app.js`. Ba bằng chứng là Request URL trùng dự đoán, Response thực sự chứa mã JavaScript mong muốn, và Console có `script started` rồi `listeners ready`. Phản hồi lỗi hoặc HTML fallback đều có thể xảy ra ở URL sai, nên không dùng một mã trạng thái duy nhất để đoán nguyên nhân. Sau sửa vẫn phải bấm thử để kiểm chứng hành vi.
2. Khi không có lỗi khác, `script started` xuất hiện rồi có thông báo thiếu phần tử; `listeners ready` không xuất hiện. Kiểm tra bảo vệ trả về trước cả hai lệnh gắn listener, nên không có listener của ví dụ được đăng ký. Khôi phục riêng id thành `start-lesson` là đủ; hoặc chủ động sửa selector tương ứng nếu tên mới là quyết định thiết kế. `defer` không thể sửa một tên id không khớp.
3. Ba thông báo là `Hãy nhập tên bài trước khi bắt đầu.`, `Bắt đầu "Biểu mẫu". Số lượt hợp lệ: 1.`, rồi `Bắt đầu "Biểu mẫu". Số lượt hợp lệ: 2.`. Lượt trống đưa focus về ô tên bài. `trim()` biến chuỗi toàn dấu cách thành chuỗi rỗng; `return` trong nhánh rỗng kết thúc handler trước `validStarts += 1`, nên đây là xử lý dữ liệu hợp lệ chứ không phải lỗi tải script.
4. Sau hai cú bấm: ô là `DOM và sự kiện`, thông báo có tên đó và số 2. Sau reset: ô trở về `DOM và sự kiện`, thông báo là `Chưa bắt đầu bài nào.`, số nội bộ bằng 0. Sau đổi tên và bấm: ô là `Fetch cơ bản`, thông báo là `Bắt đầu "Fetch cơ bản". Số lượt hợp lệ: 1.`. Nếu số là 3, kiểm tra việc đặt `validStarts = 0` ở reset. Nếu tên cũ xuất hiện dù ô đã có tên mới, kiểm tra việc đọc `.value` bên trong handler. Reset chỉ đổi dữ liệu, không cần thêm listener.

</details>

## Câu hỏi tự kiểm tra

Hãy trả lời bằng cách chỉ ra URL, mã, phản hồi hoặc trạng thái DOM cụ thể trước khi xem phần gợi ý.

1. Vì sao Request URL đúng và phản hồi `200` vẫn chưa đủ chứng minh handler hoạt động?
2. Khi thiếu phần tử vì id viết sai, `defer` có thể tự sửa không? Điều kiện nào mà `defer` thực sự giúp bảo đảm trong bài này?
3. Vì sao nên mở Network rồi tải lại thay vì kết luận từ một bảng trống sau khi trang đã nạp?
4. Hai dòng `script started` và `listeners ready` phân biệt được hai chặng nào? Có cả hai thì dữ liệu nhập có chắc hợp lệ không?
5. Với trang `/courses/browser/index.html`, vì sao `/assets/app.js` có thể sai trong khi `./assets/app.js` đúng?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. URL và trạng thái chỉ nói về yêu cầu–phản hồi. Nội dung có thể là HTML fallback, JavaScript có thể lỗi cú pháp, selector có thể thiếu phần tử hoặc handler được đăng ký sai. Cần xem nội dung mã, Console và kết quả bấm để kiểm chứng các chặng sau mạng.
2. Không. Một id sai vẫn sai sau khi parser hoàn tất. Với classic script ngoài trong ví dụ, `defer` giúp mã thực thi sau khi HTML đã được phân tích, nên các phần tử khai báo trong tài liệu có cơ hội tồn tại; vẫn phải truy vấn đúng và xử lý phần tử thiếu.
3. Network ghi các yêu cầu trong lúc công cụ đang mở và đang ghi. Một bảng trống có thể chỉ là không ghi được lần tải cần quan sát, hoặc bộ lọc đang che dữ liệu. Mở đúng bảng, bỏ bộ lọc cần thiết rồi tải lại giúp thu được lượt yêu cầu có thể đối chiếu.
4. Dòng đầu cho biết mã đã bắt đầu thực thi; dòng sau cho biết đường khởi tạo đã vượt qua kiểm tra phần tử và đăng ký listener. Chúng không kiểm tra tên được nhập ở các lần bấm sau. Nhánh nhập trống vẫn cần chạy bình thường và không tăng số.
5. Dấu `/` đầu dẫn tới gốc origin, tạo URL có đường dẫn `/assets/app.js`; dấu `./` giữ thư mục của tài liệu, tạo `/courses/browser/assets/app.js` nếu không có base khác. Nếu máy chủ chỉ phục vụ tệp dưới thư mục trang, tham chiếu từ gốc sẽ trỏ sai chỗ dù tên file giống nhau.

</details>

## Checklist nghiệm thu

- [ ] HTML chỉ nối một lần tới tệp JavaScript ngoài và có thẻ đóng `script`.
- [ ] `defer` được dùng trên classic script ngoài; không vô tình thêm `async` làm đổi thời điểm.
- [ ] Request URL khớp URL tính từ `src` và URL nền thực tế.
- [ ] Response chứa đúng JavaScript, không phải HTML fallback hoặc bản mã cũ ngoài dự kiến.
- [ ] Console không có lỗi cú pháp; hai dấu mốc khởi tạo xuất hiện theo đúng nhánh.
- [ ] Các selector khớp id của chính tài liệu đang kiểm tra, và nhánh thiếu phần tử dừng trước khi gắn listener.
- [ ] Mỗi lần bấm với tên hợp lệ tăng đúng một; lần nhập toàn dấu cách không tăng số.
- [ ] Tên bài được đọc tại lúc bấm và được hiển thị dưới dạng văn bản trong vùng kết quả riêng.
- [ ] Sau reset, số đếm là 0 và lần hợp lệ kế tiếp có số 1 với tên hiện tại, không có listener trùng.

## Ghi nhớ

Kiểm tra lần lượt tài nguyên, DOM và hành vi; bằng chứng của chặng trước không tự chứng minh chặng sau. Khi đã chỉ ra được URL cần tải, phần tử cần tìm và trạng thái cần đổi, ta có thể sửa đúng chỗ và lặp lại phép thử mà không thêm thư viện hay thời gian chờ tùy ý.

## Tài liệu tham khảo

- [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — tra cách nối tệp và khác biệt giữa classic script, `defer`, `async`, module.
- [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) — tra hợp đồng đăng ký và xử lý sự kiện.
- [DOM Standard: textContent](https://dom.spec.whatwg.org/#dom-node-textcontent) — tra cách đọc, thay nội dung văn bản của một node.
- [URL Standard](https://url.spec.whatwg.org/) — tra URL nền và phép phân giải đường dẫn tương đối bằng URL API.
- [Chrome DevTools: Inspect network activity](https://developer.chrome.com/docs/devtools/network/) — hướng dẫn mở Network và quan sát yêu cầu khi tải trang.
- [Chrome DevTools: Network features reference](https://developer.chrome.com/docs/devtools/network/reference) — tra Headers, Response, cache và thông tin khởi tạo yêu cầu.
