# Origin, site và ranh giới truy cập giữa các tài liệu

> **Trọng tâm:** Phân loại origin và site trước khi chọn cách tích hợp, rồi kiểm tra quyền của đúng thao tác: đọc DOM, đọc phản hồi, nhắn tin hay lưu dữ liệu. Cùng site không cấp thêm quyền đọc giữa các tài liệu khác origin; tham chiếu đến một cửa sổ cũng không thay thế việc xác minh tài liệu và dữ liệu đang trao đổi.

## Mục tiêu học tập

- Tính origin của URL HTTP(S) bằng URL parser, có xét cổng mặc định và loại bỏ path khỏi phép so sánh.
- Phân biệt cùng origin với cùng site theo scheme, registrable domain và port trong những tình huống cụ thể.
- Chọn đúng giữa truy cập DOM, Fetch/CORS, chính sách nhúng và hợp đồng thông điệp.
- Thiết kế bộ nhận thông điệp kiểm tra đồng thời origin, cửa sổ gửi, kiểu dữ liệu và yêu cầu đang chờ.
- Kiểm chứng nhánh dữ liệu không hợp lệ, phản hồi trễ và thay đổi phạm vi lưu trữ mà không nới quyền truy cập.

Một ứng dụng học tập có thể đặt giao diện ở `https://app.example.com`, API ở `https://api.example.com` và công cụ xem trước trong một iframe. Người dùng nhìn thấy một sản phẩm thống nhất, nhưng JavaScript không vì thế mà có quyền đọc mọi tài liệu trong sản phẩm.

Bài này giúp xác định ranh giới trước khi chọn API: đọc DOM, đọc phản hồi mạng, gửi thông điệp và dùng bộ nhớ trình duyệt là các thao tác khác nhau. Cần gọi đúng tên thao tác bị giới hạn để sửa cấu hình ở đúng nơi, thay vì gom mọi lỗi tích hợp thành “lỗi CORS”.

## 1. Origin: nhận diện một miền quyền hạn của trình duyệt

Với các URL HTTP và HTTPS thông thường, hãy bắt đầu bằng ba thành phần:

- **Scheme**: `http` hay `https`.
- **Host**: tên máy chủ đã được URL parser chuẩn hóa.
- **Port**: cổng, có tính đến cổng mặc định của scheme.

Đường dẫn, query và fragment không tạo origin mới. `https://app.example.com/courses?id=7#quiz` và `https://app.example.com/profile` có cùng origin. Ngược lại, đổi subdomain, scheme hoặc cổng có thể tạo origin khác.

Không tách URL bằng `split(":")` hoặc so khớp chuỗi đầu URL. Để phân tích URL HTTP(S), dùng `URL`:

```js
const a = new URL("https://app.example.com/courses?id=7#quiz");
const b = new URL("https://app.example.com:443/profile");
const c = new URL("https://app.example.com:8443/profile");

console.log(a.origin);              // https://app.example.com
console.log(a.origin === b.origin); // true
console.log(a.origin === c.origin); // false
```

Cổng 443 được chuẩn hóa thành cổng mặc định của HTTPS; khai báo tường minh `:443` không làm origin khác đi. Tương tự, HTTP dùng cổng mặc định 80. Phép so sánh phải dựa trên kết quả phân tích, không dựa trên cách người dùng viết URL. [URL Standard](https://url.spec.whatwg.org/#concept-url-origin) quy định việc lấy origin từ URL.

Bảng dưới dùng tài liệu gốc `https://app.example.com/courses` và giả định các tài liệu HTTP(S) thông thường, không có sandbox làm đổi origin:

| Địa chỉ còn lại | Quan hệ origin | Lý do |
| --- | --- | --- |
| `https://app.example.com/profile` | Cùng | Chỉ đổi path |
| `https://app.example.com:443/profile` | Cùng | Cổng HTTPS mặc định được chuẩn hóa |
| `https://app.example.com:8443/profile` | Khác | Cổng khác |
| `https://api.example.com/courses` | Khác | Host khác |
| `http://app.example.com/courses` | Khác | Scheme khác |
| `https://example.com/courses` | Khác | Host gốc khác subdomain |

“Cùng origin” không đồng nghĩa với “mọi thao tác chắc chắn thành công”. Vẫn có thể có CSP, chính sách sandbox, quyền người dùng hoặc lỗi ứng dụng. Nó xác định một điều kiện nền, không phải cam kết rằng tài liệu đã tải đúng hay API tồn tại.

## 2. Site: nhóm rộng hơn origin, không phải giấy phép đọc DOM

Trong nghĩa **schemeful same-site** được dùng ở đây, site của origin thông thường được xác định từ scheme và registrable domain. Khi host không có registrable domain, mô hình dùng host đó. Port không tham gia phép so sánh site này.

Với các host dưới `example.com`:

| Cặp URL | Cùng origin? | Cùng site theo mô hình trên? |
| --- | --- | --- |
| `https://app.example.com` và `https://api.example.com` | Không | Có |
| `https://app.example.com` và `https://app.example.com:8443` | Không | Có |
| `https://app.example.com` và `http://app.example.com` | Không | Không |
| `https://app.example.com` và `https://other.example.org` | Không | Không |

Không tính registrable domain bằng cách luôn lấy hai nhãn cuối. Các public suffix như `co.uk` khiến cách đó cho kết quả sai; hệ thống host nhiều người thuê còn có các trường hợp khác. Muốn tính site phục vụ một tính năng cụ thể, dùng thư viện cập nhật theo Public Suffix List hoặc cơ chế của nền tảng, không tự chế quy tắc bằng thao tác chuỗi.

Cũng không có thuộc tính chuẩn `new URL(address).site`. `hostname` và `origin` có sẵn, nhưng phép tính site cần dữ liệu public suffix và ngữ cảnh phù hợp. Định nghĩa origin, site và same-site được mô tả trong [HTML Standard: Origins và Sites](https://html.spec.whatwg.org/multipage/browsers.html#origins).

Điểm quan trọng khi thiết kế là: **hai subdomain cùng site vẫn có thể là hai origin khác nhau**. Đưa API sang `api.example.com` không làm mã ở `app.example.com` được miễn CORS; nhúng một widget ở subdomain khác không cấp quyền đọc DOM của widget.

## 3. Tài liệu, URL và tham chiếu cửa sổ không phải một thứ

Trong một trang có iframe, có ít nhất ba câu hỏi riêng:

1. Trang cha đang giữ tham chiếu đến cửa sổ nào?
2. Tài liệu hiện tại trong cửa sổ đó có origin nào?
3. Tài liệu đã tải nội dung ứng dụng cần dùng hay chưa?

`iframe.contentWindow` có thể tồn tại dù tài liệu con khác origin. Tham chiếu đó cho phép một số thao tác giới hạn, chẳng hạn gửi thông điệp, nhưng không trao toàn quyền DOM.

Với iframe cùng origin, mã cha có thể đọc tài liệu con khi tài liệu phù hợp đã sẵn sàng:

```js
const preview = document.querySelector("#preview");

preview.addEventListener("load", () => {
  const childDocument = preview.contentDocument;
  if (!childDocument) {
    console.info("Không có quyền đọc DOM hoặc tài liệu không khả dụng.");
    return;
  }

  const heading = childDocument.querySelector("h1");
  console.log(heading?.textContent ?? "Chưa có tiêu đề xem trước");
});
```

Không dùng đoạn mã này để phát hiện rằng một dịch vụ ngoài “đã hỏng”. `contentDocument` có thể là `null` do ranh giới truy cập; iframe tải một trang lỗi cùng origin cũng có thể cho đọc DOM nhưng không chứa giao diện mong đợi. Khi cần xác nhận chức năng, hãy dùng dấu hiệu của chính ứng dụng, không chỉ sự tồn tại của một `Document`.

Đọc `preview.contentWindow.document` khi không được phép có thể ném `SecurityError`. Bọc `try...catch` giúp giao diện báo lỗi phù hợp, nhưng không mở rộng quyền truy cập.

Khi iframe điều hướng, tài liệu bên trong có thể được thay thế. Một biến giữ node của tài liệu cũ không tự chuyển thành node tương ứng trong tài liệu mới. Cần đọc lại tài liệu và trạng thái ứng dụng sau lần điều hướng, thay vì giữ vĩnh viễn tham chiếu DOM con.

### Những trường hợp không thể suy origin chỉ từ thanh địa chỉ

- `about:blank` và `about:srcdoc` có quy tắc kế thừa theo ngữ cảnh tạo tài liệu. Không coi các chuỗi URL đó là một origin dùng chung.
- Iframe có `sandbox` mà không có quyền `allow-same-origin` có thể bị gán opaque origin, ngay cả khi URL của nó trông cùng host với trang cha.
- URL `data:` thường tạo tài liệu có opaque origin.
- Cách xử lý `file:` có khác biệt giữa môi trường; thử nghiệm tích hợp web nên dùng HTTP(S), không dựa vào việc mở hai file bằng cách nhấp đôi.

Opaque origin có thể được biểu diễn thành chuỗi `"null"`. Hai giá trị chuỗi bằng `"null"` không chứng minh hai tài liệu là cùng origin hoặc cùng một bên đáng tin. Vì thế, không dùng `urlA.origin === urlB.origin` như một bộ kiểm tra tổng quát cho mọi loại tài liệu. Trong helper dành riêng cho HTTP(S), hãy kiểm tra scheme đầu vào trước.

## 4. Tách đọc DOM, đọc phản hồi Fetch và nhúng tài nguyên

Same-origin policy là tên chung cho các ranh giới giữa các origin. Kết quả cụ thể phụ thuộc thao tác:

| Nhu cầu của trang cha | Cơ chế cần xét | Điều không được suy ra |
| --- | --- | --- |
| Đọc hoặc sửa node trong iframe | Origin tài liệu, sandbox và chính sách liên quan | Iframe hiển thị được không có nghĩa đọc được DOM |
| Đọc dữ liệu từ API bằng Fetch | CORS và các kiểm tra của Fetch | API trả HTTP 200 không có nghĩa JavaScript đọc được phản hồi |
| Hiển thị ảnh hoặc tài liệu nhúng | Loại tài nguyên, chính sách nhúng, CSP và các ràng buộc tương ứng | Hiển thị được không cấp quyền đọc toàn bộ dữ liệu bằng JavaScript |
| Trao đổi dữ liệu đã thống nhất giữa hai cửa sổ | `postMessage` và kiểm tra phía nhận | Có `contentWindow` không có nghĩa bên nhận là tài liệu mong đợi |
| Dùng dữ liệu lưu trên trình duyệt | Origin, storage key, phân vùng và chính sách riêng tư | Cùng site không có nghĩa dùng chung `localStorage` |

### Chọn cơ chế từ thao tác cần thực hiện

```mermaid
flowchart TD
    A["Ghi URL và ngữ cảnh tài liệu"] --> B["Xác định origin; ghi riêng site"]
    B --> C{"Thao tác cần thực hiện?"}
    C -->|"Đọc DOM"| D{"Cùng origin và được chính sách cho phép?"}
    D -->|"Có"| E["Đọc tài liệu hiện tại sau khi sẵn sàng"]
    D -->|"Không"| F["Thống nhất dữ liệu qua thông điệp"]
    C -->|"Đọc phản hồi Fetch"| G["Kiểm tra CORS và credentials tại hai đầu"]
    C -->|"Nhúng tài liệu"| H["Kiểm tra chính sách nhúng và tài nguyên"]
    C -->|"Dùng bộ nhớ"| I["Kiểm tra origin, storage key và chính sách"]
    F --> J["Kiểm tra origin, source và schema"]
    J --> K["Ghép yêu cầu rồi cập nhật UI bằng văn bản"]
```

Sơ đồ không khẳng định rằng một phép kiểm tra thành công sẽ cấp mọi quyền khác. Chẳng hạn, phản hồi Fetch đã được CORS cho đọc vẫn không cấp quyền truy vấn DOM của tài liệu ở origin đó.

### CORS giải quyết một quyền đọc mạng, không giải quyết mọi quyền

Xét giao diện ở `https://app.example.com` và API do cùng nhóm phát triển cung cấp ở `https://api.example.com`:

```js
async function loadPublicCourses() {
  const response = await fetch("https://api.example.com/public/courses", {
    mode: "cors",
    credentials: "omit"
  });

  if (!response.ok) {
    throw new Error(`API trả HTTP ${response.status}`);
  }

  return response.json();
}
```

API cần trả header cho phép origin giao diện đọc phản hồi. Việc đặt `Access-Control-Allow-Origin` trong JavaScript phía client không cấp quyền đó; đây là header phản hồi do máy chủ quyết định.

Đừng đổi sang `mode: "no-cors"` để “sửa lỗi đọc JSON”. Phản hồi opaque không cung cấp nội dung JSON cho mã gọi theo cách này. Cũng cần phân biệt lỗi đọc phản hồi với việc yêu cầu có được gửi ra mạng hay không: một số yêu cầu có thể được gửi trước khi kết quả CORS chặn quyền đọc; một số khác cần preflight. Không dùng CORS thay cho xác thực, phân quyền và kiểm tra yêu cầu ở server. Các vai trò này được tách trong [Fetch Standard: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol).

Khi tích hợp API có phiên đăng nhập, `credentials: "include"` chỉ là một phần cấu hình. Máy chủ còn phải cho phép origin cụ thể và credentials khi thích hợp; cookie vẫn chịu các điều kiện riêng của nó. Không thêm tùy chọn này mặc định cho mọi endpoint.

### Quyền nhúng là câu hỏi khác quyền đọc

Server của iframe có thể giới hạn ai được nhúng nó bằng CSP `frame-ancestors`. Trang cha có thể giới hạn nguồn khung được tải bằng chính sách của mình. Mở rộng CORS trên API không sửa một lần nhúng bị các chính sách này chặn. Tham khảo [CSP Level 3: frame-ancestors](https://www.w3.org/TR/CSP3/#directive-frame-ancestors) khi triển khai widget hợp tác giữa các hệ thống.

## 5. Tích hợp khác origin bằng một hợp đồng thông điệp nhỏ

Khi hai tài liệu do các nhóm hợp tác vận hành cần giao tiếp, hãy truyền dữ liệu nghiệp vụ thay vì cố đọc DOM lẫn nhau. Một hợp đồng tốt xác định:

- Hai origin tham gia.
- Cửa sổ nào được phép gửi thông điệp.
- Loại thông điệp và phiên bản dữ liệu.
- Dữ liệu đầu vào hợp lệ và giới hạn kích thước.
- Cách ghép phản hồi với yêu cầu hiện tại.
- Cách giao diện phản hồi khi bên kia chưa sẵn sàng hoặc không trả lời.

Ở phía gửi, truyền `targetOrigin` chính xác. Ở phía nhận, kiểm tra `event.origin`, `event.source` và hình dạng `event.data`. Chuỗi origin không gồm path hoặc dấu gạch chéo cuối.

Ví dụ, `https://preview.example.com/lesson` là URL trang; target origin tương ứng là `https://preview.example.com`. So sánh “host có chứa `example.com`” không thay thế phép so sánh origin chính xác.

`postMessage` dùng structured clone cho dữ liệu được hỗ trợ. Có thể gửi một object nhỏ mà không tự biến chuỗi thành mã. Đưa nội dung nhận được lên giao diện bằng `textContent` khi mục tiêu là hiển thị văn bản. [HTML Standard: Cross-document messaging](https://html.spec.whatwg.org/multipage/web-messaging.html#crossDocumentMessages) mô tả API và yêu cầu kiểm tra nguồn cùng dạng dữ liệu.

## 6. Sản phẩm mẫu: gửi tiêu đề bài học cho khung xem trước

### Mục tiêu và môi trường thử

Trang điều phối gửi một tiêu đề cho widget. Widget hiển thị tiêu đề và xác nhận đúng số yêu cầu. Hai bên không truy cập DOM của nhau.

Dùng hai địa chỉ thử nghiệm trên máy của người học:

- Trang cha: `http://localhost:8080/parent.html`.
- Trang con: `http://localhost:8081/child.html`.

Cấu hình máy chủ tĩnh của môi trường học tập để phục vụ hai file tương ứng. Giữ đúng host `localhost` ở cả hai; không thay một bên bằng `127.0.0.1` mà quên cập nhật cấu hình. Hai cổng tạo hai origin khác nhau. Ví dụ không cần cookie, tài khoản, CORS hay API backend.

### File parent.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Điều phối bản xem trước</title>
</head>
<body>
  <h1>Điều phối bản xem trước</h1>
  <label>
    Tiêu đề bài học
    <input id="title" maxlength="80" value="Sự kiện trong trình duyệt">
  </label>
  <button id="send" type="button" disabled>Gửi bản xem trước</button>
  <p id="status" role="status">Đang chờ widget sẵn sàng.</p>
  <iframe id="preview" title="Bản xem trước bài học"></iframe>

  <script>
    const childOrigin = "http://localhost:8081";
    const frame = document.querySelector("#preview");
    const input = document.querySelector("#title");
    const send = document.querySelector("#send");
    const status = document.querySelector("#status");

    let ready = false;
    let nextRequest = 0;
    let pendingRequest = 0;
    let replyTimer;

    function isObject(value) {
      return value !== null &&
        typeof value === "object" &&
        !Array.isArray(value);
    }

    window.addEventListener("message", (event) => {
      if (event.origin !== childOrigin) return;
      if (event.source !== frame.contentWindow) return;

      const data = event.data;
      if (!isObject(data) || data.version !== 1) return;

      if (data.type === "preview:ready") {
        ready = true;
        pendingRequest = 0;
        clearTimeout(replyTimer);
        send.disabled = false;
        status.textContent = "Widget đã sẵn sàng.";
        return;
      }

      if (data.type !== "preview:updated") return;
      if (!Number.isSafeInteger(data.requestId)) return;
      if (pendingRequest === 0 || data.requestId !== pendingRequest) return;
      if (typeof data.title !== "string") return;
      if (data.title.trim().length === 0 || data.title.length > 80) return;

      clearTimeout(replyTimer);
      pendingRequest = 0;
      send.disabled = false;
      status.textContent = "Đã hiển thị: " + data.title;
    });

    send.addEventListener("click", () => {
      const title = input.value.trim();

      if (!ready || pendingRequest !== 0) return;
      if (title.length === 0 || title.length > 80) {
        status.textContent = "Nhập tiêu đề từ 1 đến 80 ký tự.";
        return;
      }

      const requestId = ++nextRequest;
      pendingRequest = requestId;
      send.disabled = true;
      status.textContent = "Đang chờ widget xác nhận.";

      frame.contentWindow.postMessage({
        type: "preview:set-title",
        version: 1,
        requestId,
        title
      }, childOrigin);

      replyTimer = setTimeout(() => {
        if (pendingRequest !== requestId) return;
        pendingRequest = 0;
        send.disabled = false;
        status.textContent = "Chưa nhận xác nhận. Kiểm tra khung và thử lại.";
      }, 2500);
    });

    // Đăng ký bộ nhận trước khi yêu cầu tải trang con.
    frame.src = childOrigin + "/child.html";
  </script>
</body>
</html>
```

### File child.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Widget xem trước</title>
</head>
<body>
  <h1 id="lesson-title">Chưa chọn bài</h1>
  <p id="state" role="status">Đang chờ tiêu đề từ trang điều phối.</p>

  <script>
    const parentOrigin = "http://localhost:8080";
    const heading = document.querySelector("#lesson-title");
    const state = document.querySelector("#state");

    window.addEventListener("message", (event) => {
      if (event.origin !== parentOrigin || event.source !== parent) return;

      const data = event.data;
      if (data === null || typeof data !== "object" || Array.isArray(data)) return;
      if (data.type !== "preview:set-title" || data.version !== 1) return;
      if (!Number.isSafeInteger(data.requestId) || data.requestId < 1) return;
      if (typeof data.title !== "string") return;

      const title = data.title.trim();
      if (title.length === 0 || title.length > 80) return;

      heading.textContent = title;
      state.textContent = "Đã cập nhật từ trang điều phối.";

      event.source.postMessage({
        type: "preview:updated",
        version: 1,
        requestId: data.requestId,
        title
      }, parentOrigin);
    });

    if (parent !== window) {
      parent.postMessage({
        type: "preview:ready",
        version: 1
      }, parentOrigin);
    }
  </script>
</body>
</html>
```

### Quan sát kết quả

1. Mở trang cha đúng địa chỉ cổng 8080. Widget cổng 8081 gửi `preview:ready` sau khi bộ nhận của nó đã được đăng ký.
2. Nút được bật khi trang cha nhận đúng thông điệp từ đúng khung và origin.
3. Nhập “Biểu mẫu” rồi gửi. Tiêu đề chỉ đổi trong iframe; trang cha hiển thị xác nhận.
4. Nhập toàn dấu cách. Trang cha báo cần tiêu đề hợp lệ và không gửi yêu cầu.
5. Thử ngắt máy chủ trang con rồi tải lại trang cha. Việc không có thông điệp ready không được diễn giải thành một lần khởi tạo thành công.
6. Khi điều tra lỗi, chọn đúng context của trang cha hoặc con trong Console; hai context có `location.origin` khác nhau.

### Vì sao thiết kế này có các bước kiểm tra?

**Thông điệp ready biểu đạt trạng thái ứng dụng.** Sự kiện tải iframe không tự mô tả rằng widget đã cài đặt xong giao thức nghiệp vụ. Ví dụ đợi chính widget thông báo sẵn sàng.

**Origin và cửa sổ được kiểm tra độc lập.** Origin xác định nguồn tài liệu gửi; source giúp ràng buộc vào iframe đang được tích hợp. Một trang khác cùng origin không tự được coi là widget này.

**requestId ngăn ghép nhầm phản hồi.** Chỉ xác nhận đang chờ mới được cập nhật trạng thái. Timeout hết hạn thì phản hồi muộn không hoàn tất một yêu cầu khác.

**UI chỉ nhận văn bản đã được kiểm tra.** Widget không nhận đoạn HTML, selector hoặc câu lệnh từ bên ngoài. Hợp đồng chỉ yêu cầu một tiêu đề và mã yêu cầu, nên không cần cấp quyền sửa DOM từ xa.

Ví dụ này chưa phải một SDK tổng quát: chưa có cơ chế tự phục hồi vô hạn, xác thực người dùng hoặc phân quyền server. Nếu thay URL iframe trong ứng dụng thật, cần đặt lại trạng thái ready, hủy yêu cầu đang chờ và thực hiện lại bắt tay với cấu hình mới. Không đổi `targetOrigin` thành `"*"` chỉ để làm thông điệp tới được trang bất kỳ.

### Trường hợp biên để tự nghiệm thu sản phẩm

Hợp đồng ví dụ dùng `String.length`, nên giới hạn 80 là **80 đơn vị mã UTF-16**, không phải 80 ký tự mà người dùng luôn nhìn thấy. Trong Console của trang cha ở môi trường học tập, đặt giá trị input thành `"A".repeat(80)` rồi gửi: yêu cầu được nhận. Đặt thành `"A".repeat(81)` rồi gửi: trang cha phải báo dữ liệu không hợp lệ và không tạo yêu cầu mới. Cách đặt giá trị bằng mã giúp kiểm tra nhánh này ngay cả khi thao tác nhập thông thường bị `maxlength` giới hạn.

Nếu widget không gửi ready vì trang con chưa tải, nút vẫn tắt và thông báo chờ không được đổi thành thành công. Khi một xác nhận đến sau timeout, bộ nhận phải bỏ qua nó vì `pendingRequest` đã về 0. Hai tình huống là kết quả kiểm thử của trạng thái giao thức, không phải lý do bỏ kiểm tra origin hoặc tăng quyền truy cập.

## 7. Cookie và bộ nhớ: đừng dùng site thay cho mọi khóa dữ liệu

Các kho dữ liệu không dùng chung một quy tắc phạm vi:

- `localStorage` được gắn với origin; thay cổng hoặc subdomain thường đưa mã sang kho khác. Quyền truy cập còn có thể bị hạn chế theo chính sách người dùng và ngữ cảnh nhúng.
- `sessionStorage` còn gắn với ngữ cảnh duyệt cấp cao nhất; hai tab không đơn giản là một kho phiên chung vì chúng cùng origin.
- Cookie có quy tắc host/domain, path, `Secure`, `HttpOnly`, `SameSite` và các điều kiện liên quan. Phạm vi cookie không đồng nhất với origin, và cookie không được phân chia theo port giống origin.
- Các cơ chế phân vùng và hạn chế nội dung bên thứ ba có thể làm kết quả trong iframe khác kết quả khi mở cùng trang ở tab riêng.

Vì vậy, đừng thiết kế giao tiếp giữa các subdomain bằng giả định chúng sẽ đọc chung `localStorage`. Hãy dùng một API hay thông điệp có hợp đồng, với một bên sở hữu dữ liệu rõ ràng. Đồng thời, cùng site không phải căn cứ để bỏ kiểm tra quyền tại API.

Khi kiểm thử, ghi đầy đủ URL của trang cấp cao nhất và iframe, trình duyệt, trạng thái cho phép cookie và chế độ riêng tư nếu có. Một lỗi lưu trữ không nhất thiết là một lỗi origin; API cũng có thể ném ngoại lệ khi người dùng chặn lưu trữ. Xem [HTML Standard: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html) để tra cứu phạm vi và điều kiện truy cập.

## 8. Quy trình chẩn đoán một lỗi tích hợp

Bắt đầu bằng câu “thao tác nào thất bại?” rồi thu thập chứng cứ tương ứng.

### Nếu không đọc được DOM con

- Ghi `location.origin` của từng tài liệu trong đúng context của Console.
- Kiểm tra iframe có điều hướng hoặc chuyển hướng sang host khác không.
- Kiểm tra `sandbox` và xem tài liệu hiện tại có đúng trang ứng dụng không.
- Phân biệt `contentDocument === null` với việc selector trả `null` trong một tài liệu đọc được.
- Chọn `postMessage` nếu hai bên chủ ý khác origin; không tìm cách tắt ranh giới trình duyệt.

### Nếu Fetch không đưa được dữ liệu vào giao diện

- Trong Network, đối chiếu URL cuối, method, status, phản hồi và preflight nếu có.
- Xem chính sách phản hồi ở máy chủ, không chỉ dòng gọi `fetch`.
- Kiểm tra credentials theo đúng nhu cầu, không giả định “cùng site nên mặc định gửi phiên”.
- Phân biệt HTTP lỗi, JSON sai định dạng và lỗi CORS; chúng cần cách xử lý khác nhau.
- Không kết luận API chưa nhận yêu cầu chỉ vì JavaScript không đọc được phản hồi.

### Nếu postMessage không cập nhật UI

- Kiểm tra receiver đã được đăng ký trước lúc gửi chưa.
- So sánh target origin với origin thật sau khi tải và chuyển hướng.
- Kiểm tra tên type, version, kiểu dữ liệu, giới hạn chuỗi và requestId.
- Đảm bảo đang gửi tới `contentWindow` của đúng iframe.
- Giữ dữ liệu chẩn đoán ở mức cần thiết; không ghi nội dung riêng tư hoặc token phiên vào log.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả | Cách sửa |
| --- | --- | --- |
| Hai URL cùng đuôi domain nên cùng origin | Đọc DOM bị chặn dù widget hiển thị được | Lấy `new URL(address).origin` cho URL HTTP(S), rồi so đủ scheme, host, port; nếu chủ ý khác origin thì dùng thông điệp. |
| Chuyển API sang subdomain cùng site sẽ hết CORS | Giao diện vẫn không đọc được phản hồi | Cấu hình CORS cho origin giao diện ở server |
| HTTP 200 là bằng chứng JavaScript đọc được dữ liệu | Bỏ qua CORS hoặc lỗi xử lý phản hồi | Đối chiếu cả Network và kết quả Fetch |
| Thêm `no-cors` để lấy JSON | Nhận opaque response thay vì dữ liệu mong muốn | Giữ luồng CORS đúng hợp đồng API |
| Chỉ kiểm tra `event.data.type` | Nhận dữ liệu từ nhầm nguồn hoặc cửa sổ | Kiểm tra origin, source và schema |
| Hai opaque origin đều có chuỗi `"null"` nên đáng tin như nhau | Áp dụng sai kiểm tra nguồn | Không dùng chuỗi này làm định danh tin cậy |
| Cùng site nên dùng chung `localStorage` | Không thấy dữ liệu đã lưu ở subdomain khác | Đọc kho của đúng origin sở hữu; dùng API hoặc hợp đồng thông điệp để chuyển đúng trường dữ liệu cần thiết. |

## Bài thực hành

Các dữ kiện dưới đây là tình huống kiểm thử giả định. Mỗi bài có đầu ra riêng; hãy ghi kết quả trước khi mở đáp án.

1. **Lập ma trận origin và site.** Trang gốc là `https://class.example.edu:443/learn`. So sánh với A: `https://class.example.edu/profile?view=short`, B: `https://class.example.edu:8443/learn`, C: `https://notes.example.edu/learn`, D: `http://class.example.edu/learn`. Các tài liệu đều HTTP(S) thông thường, không sandbox, không chuyển hướng. Nộp bảng bốn dòng gồm origin đã chuẩn hóa, cùng/khác origin, cùng/khác site với trang gốc và lý do ngắn.
2. **Chọn nơi sở hữu tùy chọn học tập.** Ứng dụng đang lưu `theme=dark` trong `localStorage` của `https://learn.example.org`; giao diện mới chạy ở `https://learn.example.org:8443`, còn widget ở `https://preview.example.org`. Giả định lưu trữ được người dùng cho phép. Nộp bảng cho biết hai bên mới có đọc trực tiếp được kho cũ bằng `localStorage.getItem` của chính chúng hay không, rồi đề xuất một luồng chuyển tùy chọn có chủ sở hữu rõ ràng và hai tiêu chí nghiệm thu. Không giả định dữ liệu tự sao chép giữa origin.
3. **Kiểm tra hợp đồng thông điệp.** Bộ nhận chỉ nhận từ origin `https://preview.example.net`, source là `frame.contentWindow`, dữ liệu là object không phải array, `type="preview:updated"`, `version=1`, `requestId=12` đang chờ và tiêu đề dài 1–80 đơn vị mã UTF-16. Có bốn ca: A đáp ứng đủ và title là “Biểu mẫu”; B giống A nhưng source là cửa sổ `otherFrame.contentWindow`; C giống A nhưng version là 2; D giống A nhưng requestId là 11. Nộp bảng nhận/loại cùng điều kiện quyết định cho từng ca. Với ca bị loại, UI và yêu cầu đang chờ phải giữ nguyên.
4. **Theo dõi phản hồi đến muộn.** Trong mô hình ví dụ, ready đã đúng và requestId=7 được gửi ở mốc 0 ms; không có xác nhận trước khi timer 2500 ms chạy. Xác nhận số 7 tới ở 2700 ms. Người dùng gửi yêu cầu số 8 ở 3000 ms và nhận xác nhận số 8 hợp lệ ở 3300 ms. Giả định callback timer chạy đúng tại các mốc nêu trên. Nộp bảng `pendingRequest`, trạng thái nút và thông báo sau bốn mốc 2500, 2700, 3000, 3300 ms, rồi giải thích vì sao phản hồi 7 không hoàn tất yêu cầu 8.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Trang gốc chuẩn hóa về origin `https://class.example.edu`. A có cùng origin và cùng site vì chỉ đổi path/query; B có origin `https://class.example.edu:8443`, khác origin nhưng cùng site vì port không tham gia phép tính site; C có origin `https://notes.example.edu`, khác origin nhưng cùng site `https://example.edu`; D có origin `http://class.example.edu`, khác cả origin lẫn site do scheme đổi. Cổng 443 khai báo tường minh ở trang gốc không tạo origin mới.
2. Cả hai bên mới đều không đọc được kho cũ bằng getter `localStorage` của chính chúng: một bên đổi port, một bên đổi host. Có thể để ứng dụng cũ đọc tùy chọn của nó, chỉ chia sẻ trường `theme` qua một hợp đồng thông điệp với origin đích cụ thể; bên nhận kiểm tra origin, source và giá trị được cho phép rồi lưu bản riêng nếu người dùng mong muốn. Một API tài khoản cũng có thể sở hữu tùy chọn thay cho truyền giữa cửa sổ. Hai tiêu chí nghiệm thu là: không có dữ liệu thì giao diện dùng mặc định thay vì lỗi; giá trị hợp lệ được áp dụng ở origin mới mà không đọc hay sao chép các khóa ngoài hợp đồng. Hai kho vẫn độc lập, không được diễn giải thành đã hợp nhất.
3. A được nhận và hoàn tất yêu cầu 12 vì mọi điều kiện khớp. B bị loại do sai cửa sổ, dù origin đúng; C bị loại do sai phiên bản; D bị loại do không khớp yêu cầu đang chờ. Cả ba ca bị loại không được xóa pending hay đổi thông báo. Bảng kiểm tra tách ba nhóm điều kiện độc lập: danh tính bên gửi, cấu trúc dữ liệu và trạng thái giao thức.
4. Ở 2500 ms: pending về 0, nút bật, thông báo chưa nhận xác nhận. Ở 2700 ms: vẫn pending=0 và không đổi UI, vì xác nhận 7 không còn một yêu cầu đang chờ để ghép. Ở 3000 ms: pending=8, nút tắt, thông báo đang chờ. Ở 3300 ms: pending=0, nút bật, thông báo đã hiển thị tiêu đề do phản hồi 8 trả về. Bộ nhận so requestId với pending hiện tại, nên phản hồi cũ không thể hoàn tất lượt mới chỉ vì nó đến sau.

</details>

## Câu hỏi tự kiểm tra

Hãy thử lập luận trước khi mở phần gợi ý.

1. Giao diện ở `https://app.example.com` gọi API ở `https://api.example.com:8443`. Hãy phân loại cùng/khác origin, cùng/khác site và nêu cơ chế cần xét để đọc phản hồi bằng Fetch.
2. Một iframe có cùng URL host với trang cha nhưng dùng sandbox không cho giữ cùng origin. Vì sao nhìn URL không đủ để quyết định quyền đọc DOM?
3. Hai iframe đều được phục vụ từ `https://preview.example.com`. Vì sao kiểm tra origin chưa đủ để ghép một thông điệp với đúng widget trên trang?
4. Trong ví dụ hai file, phản hồi đến sau khi timeout hết hạn có làm giao diện báo thành công không? Chỉ ra điều kiện quyết định.
5. Một ứng dụng tách giao diện quản trị sang subdomain mới và không thấy cấu hình cũ trong `localStorage`. Hãy nêu giả định sai cần kiểm tra trước khi sửa code đọc JSON.

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Khác origin do host và port; cùng site theo scheme HTTPS và domain example.com. Quyền đọc phản hồi được xét qua Fetch/CORS, không qua quyền đọc DOM.
2. Sandbox có thể làm tài liệu mang opaque origin. Cần xem ngữ cảnh tài liệu thực, không chỉ cú pháp URL.
3. Cả hai cùng origin nhưng không phải cùng cửa sổ widget. So sánh thêm event.source với contentWindow của khung được giao.
4. Không. Timeout đặt pendingRequest về 0, nên bộ nhận loại phản hồi không còn ghép được với yêu cầu đang chờ.
5. Subdomain mới có origin mới. Đọc đúng JSON không khiến hai kho localStorage thành một; cần xác định dữ liệu sẽ do bên nào quản lý và trao đổi qua giao thức nào.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi origin chuẩn hóa của từng tài liệu HTTP(S), không dùng path làm ranh giới origin.
- [ ] Phân loại site có xét scheme và registrable domain, không dùng phép lấy hai nhãn cuối tùy tiện.
- [ ] Mỗi lỗi được gắn với thao tác cụ thể: DOM, Fetch, nhúng, thông điệp hoặc lưu trữ.
- [ ] Bộ gửi dùng target origin cụ thể của bên nhận đã cấu hình, không nới thành wildcard để che lỗi.
- [ ] Bộ nhận đối chiếu cả origin và source với đúng iframe được tích hợp.
- [ ] Dữ liệu nhận được kiểm tra type, version, requestId và giới hạn tiêu đề trước khi cập nhật UI.
- [ ] Đã thử tiêu đề rỗng, tiêu đề 80 và 81 đơn vị mã UTF-16; kết quả khớp hợp đồng.
- [ ] Đã thử nhánh chưa ready và phản hồi quá hạn; giao diện không báo hoàn tất nhầm lượt yêu cầu.
- [ ] Đã ghi nhận ảnh hưởng của sandbox hoặc chính sách lưu trữ nếu môi trường thực tế sử dụng chúng.

## Ghi nhớ

Nhớ tách ba câu hỏi khi làm việc với nhiều tài liệu: **ai đang chạy mã, ai sở hữu dữ liệu và cơ chế nào cho phép trao đổi dữ liệu đó**. Gọi đúng origin hay site là bước đầu; kiểm tra đúng thao tác mới giúp triển khai chính xác.

## Tài liệu tham khảo

- [URL Standard: Origin](https://url.spec.whatwg.org/#concept-url-origin): Chuẩn hóa URL và lấy origin từ các loại URL.
- [HTML Standard: Origins và Sites](https://html.spec.whatwg.org/multipage/browsers.html#origins): Phân biệt tuple origin, opaque origin và khái niệm site.
- [HTML Standard: Cross-document messaging](https://html.spec.whatwg.org/multipage/web-messaging.html#crossDocumentMessages): Tra cứu postMessage, target origin và thông tin của sự kiện.
- [Fetch Standard: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): Phân biệt quyền chia sẻ phản hồi với cấu hình credentials.
- [HTML Standard: Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): Phạm vi localStorage, sessionStorage và các giới hạn riêng tư.
- [Content Security Policy Level 3](https://www.w3.org/TR/CSP3/#directive-frame-ancestors): Tra cứu chính sách cho phép một tài liệu được nhúng.
