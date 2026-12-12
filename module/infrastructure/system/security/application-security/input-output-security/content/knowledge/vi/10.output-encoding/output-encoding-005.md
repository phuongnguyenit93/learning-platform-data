# Đặt encoder ngay tại output sink

## Mục tiêu

Dữ liệu không tin cậy có thể được lưu trong database, nhận từ API hoặc tạo bởi một tác vụ nội bộ, nhưng chỉ trở nên nguy hiểm khi được đưa vào một ngữ cảnh có khả năng diễn giải nó như cú pháp. Một chuỗi có thể an toàn khi hiển thị như văn bản HTML nhưng nguy hiểm khi được nối vào JavaScript, URL, CSS, SQL hoặc lệnh shell. Vì vậy, hãy chọn encoder hoặc API an toàn tại đúng output sink — nơi dữ liệu được đưa vào trình thông dịch hoặc định dạng đích.

Sau bài học này, bạn có thể:

- Xác định output sink và ngữ cảnh mà dữ liệu sẽ được diễn giải.
- Chọn encoding phù hợp cho HTML text, HTML attribute, URL, JavaScript, CSS và JSON.
- Kết hợp nhiều lớp xử lý khi một giá trị đi qua các ngữ cảnh lồng nhau.
- Phân biệt output encoding với validation, canonicalization, sanitization và parameterized query.
- Tránh lỗi stored XSS, double encoding, unsafe DOM insertion và injection khi xuất dữ liệu.

## 1. Output sink là gì?

Output sink là vị trí ứng dụng đưa dữ liệu vào một đầu ra mà thành phần khác sẽ phân tích hoặc diễn giải. Ví dụ:

- Template tạo nội dung HTML gửi tới trình duyệt.
- Thuộc tính `href`, `src`, `title` hoặc `data-*` của một phần tử HTML.
- Đoạn JavaScript hoặc dữ liệu được nhúng trong tài liệu HTML.
- URL và query string được tạo từ dữ liệu người dùng.
- Khối CSS, thuộc tính `style` hoặc giá trị được đưa vào stylesheet.
- JSON response, CSV export, log hoặc tệp cấu hình.
- Câu truy vấn SQL hoặc đối số truyền cho một tiến trình hệ điều hành.

Khi dữ liệu đi từ nguồn đến sink, ứng dụng phải biết chính xác định dạng và vị trí nhận dữ liệu. “Đã escape” không phải một thuộc tính an toàn vĩnh viễn của chuỗi. Một chuỗi HTML-escaped có thể hiển thị đúng trong HTML text nhưng không phải cách biểu diễn đúng cho JavaScript, URL hay SQL.

Ví dụ, giá trị `O'Reilly` có thể là văn bản hợp lệ. Trong HTML text, dấu nháy đơn không cần xử lý đặc biệt; trong một chuỗi JavaScript dùng dấu nháy đơn, nó có ý nghĩa cú pháp; trong SQL, nó có thể phá vỡ câu lệnh nếu được ghép trực tiếp. Cùng một dữ liệu cần cách xử lý khác nhau tại mỗi sink.

**Nguyên tắc:** giữ dữ liệu ở dạng dữ liệu trong suốt quá trình xử lý và áp dụng biện pháp dành riêng cho ngữ cảnh ngay trước khi xuất ra sink. Ưu tiên API hoặc template tự xử lý đúng ngữ cảnh thay vì tự nối chuỗi.

## 2. Vì sao encoding phải theo ngữ cảnh

Mỗi parser có quy tắc cú pháp riêng. Trình duyệt phân tích HTML trước, sau đó có thể phân tích URL, JavaScript hoặc CSS tùy vị trí. JSON parser có quy tắc escape riêng; SQL parser và shell có quy tắc khác hoàn toàn.

| Ngữ cảnh đích | Rủi ro khi ghép dữ liệu trực tiếp | Biện pháp chính |
| --- | --- | --- |
| HTML text | Nội dung bị phân tích thành markup hoặc script | HTML text encoding hoặc template auto-escape |
| HTML attribute | Dữ liệu thoát khỏi thuộc tính và tạo thuộc tính mới | Attribute encoding, thuộc tính có dấu nháy và kiểm tra URL nếu cần |
| URL | Giá trị làm thay đổi cấu trúc URL hoặc scheme/host | URL parser, kiểm tra scheme/host và encode từng thành phần |
| JavaScript | Dữ liệu kết thúc chuỗi hoặc trở thành mã thực thi | Tránh nhúng; dùng JSON serializer phù hợp hoặc truyền qua API |
| CSS | Dữ liệu tạo thêm khai báo, selector hoặc hàm CSS nguy hiểm | Tránh CSS động; allowlist giá trị có kiểu và dùng API an toàn |
| JSON | Dấu nháy/ký tự điều khiển làm hỏng cấu trúc JSON | JSON serializer chuẩn |
| SQL | Dữ liệu thay đổi cú pháp câu truy vấn | Prepared statement/parameterized query |
| Shell | Dữ liệu trở thành toán tử hoặc cú pháp lệnh | API tiến trình với mảng đối số, tránh shell |

HTML encoding không bảo vệ SQL. JSON serialization không làm an toàn cho việc đưa chuỗi JSON vào `innerHTML`. URL encoding không ngăn một URL có scheme nguy hiểm. Cần chọn đúng biện pháp theo sink cuối cùng.

## 3. HTML text và HTML attribute

### 3.1. HTML text

Khi hiển thị văn bản bên trong nội dung HTML, các ký tự có ý nghĩa cú pháp như dấu nhỏ hơn, dấu lớn hơn và dấu và cần được encode theo quy tắc HTML text. Dấu nháy thường không cần encode trong text node, nhưng dùng encoder chuẩn của framework sẽ giảm nguy cơ sai sót.

Ví dụ template:

```html
<p>{{ user.displayName }}</p>
```

Nếu template engine tự escape theo ngữ cảnh, giá trị được hiển thị như văn bản. Tránh dùng cú pháp đánh dấu nội dung an toàn như `raw`, `safe`, `html` hoặc API tương đương cho dữ liệu không tin cậy.

Nếu cập nhật DOM bằng JavaScript và chỉ cần hiển thị văn bản, dùng `textContent`:

```javascript
nameElement.textContent = user.displayName;
```

Không dùng `innerHTML` để hiển thị chuỗi văn bản:

```javascript
// Không an toàn với dữ liệu không tin cậy
nameElement.innerHTML = user.displayName;
```

`textContent` tạo nội dung văn bản; `innerHTML` yêu cầu trình duyệt phân tích chuỗi thành HTML. Nếu sản phẩm thực sự cần cho phép HTML do người dùng tạo, phải áp dụng sanitizer HTML có allowlist rõ ràng và chỉ đưa kết quả đã làm sạch vào sink HTML được thiết kế cho nội dung đó.

### 3.2. HTML attribute

Khi đặt dữ liệu trong thuộc tính, hãy dùng dấu nháy quanh toàn bộ giá trị và attribute encoding phù hợp. Ví dụ:

```html
<input value="{{ user.displayName }}">
<div data-label="{{ item.label }}"></div>
```

Không tạo thuộc tính bằng cách nối chuỗi. Tránh đưa dữ liệu không tin cậy vào thuộc tính sự kiện như `onclick`, `onerror` hoặc `onload`, vì giá trị ở đó được diễn giải như JavaScript. Cũng tránh các thuộc tính có khả năng thực thi hoặc tải nội dung chủ động nếu không có nhu cầu rõ ràng.

Một thuộc tính `href` hoặc `src` cần thêm kiểm tra riêng về URL. Attribute encoding bảo vệ ranh giới cú pháp HTML, nhưng không biến scheme như `javascript:` thành URL an toàn. Hãy parse URL, kiểm tra scheme và đích đến theo chính sách, rồi mới đặt vào thuộc tính đã được encode.

## 4. URL và các ngữ cảnh lồng nhau

URL có nhiều thành phần: scheme, hostname, port, path, query và fragment. Khi tạo URL từ dữ liệu, hãy dùng thư viện URL thay vì nối chuỗi thủ công. Encode từng thành phần theo vai trò của nó; không encode toàn bộ URL như một chuỗi duy nhất nếu ứng dụng cần giữ cấu trúc URL.

Ví dụ tạo query string:

```javascript
const url = new URL("https://app.example/search");
url.searchParams.set("q", userSearchTerm);
```

Nếu URL sau đó được đưa vào thuộc tính HTML, cần xử lý cả hai ngữ cảnh:

1. Phân tích và kiểm tra URL, ví dụ chỉ cho phép scheme `https` và host phù hợp chính sách.
2. Encode query/path component bằng API URL.
3. Đưa URL hoàn chỉnh vào thuộc tính HTML có dấu nháy và dùng attribute encoding của template.

Đây là ví dụ nhiều lớp: URL component encoding bảo vệ cấu trúc bên trong URL; HTML attribute encoding bảo vệ cú pháp của tài liệu HTML bao quanh URL. Thứ tự xử lý phải theo cấu trúc: tạo URL hợp lệ trước, sau đó encode giá trị URL khi đặt vào HTML.

Không dùng URL encoding như biện pháp xác thực URL. Nếu người dùng được phép cung cấp địa chỉ đích, hãy kiểm tra scheme, hostname, port và chính sách redirect. Tránh kiểm tra host bằng cách tìm chuỗi con; `trusted.example.attacker.invalid` không phải hostname `trusted.example`.

## 5. JavaScript context

### 5.1. Tránh đưa dữ liệu vào mã JavaScript

JavaScript có nhiều vị trí nhận dữ liệu khác nhau: string literal, template literal, biểu thức, tên thuộc tính, giá trị trong HTML event handler và nội dung của thẻ `script`. Một encoder chung không bảo vệ tất cả các vị trí này.

Mẫu an toàn hơn là tải dữ liệu qua endpoint JSON rồi xử lý như dữ liệu:

```javascript
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
```

Không nối dữ liệu vào mã nguồn rồi thực thi bằng `eval`, `Function`, `setTimeout` dạng chuỗi hoặc event handler nội tuyến. Không đặt dữ liệu không tin cậy trực tiếp vào JavaScript template literal rồi giả định rằng HTML escaping là đủ.

### 5.2. Khi bắt buộc nhúng dữ liệu vào script

Một số trang cần nhúng trạng thái ban đầu vào HTML. Hãy dùng serializer được thiết kế cho việc nhúng JSON trong tài liệu HTML, có xử lý an toàn các ký tự có thể kết thúc thẻ `script` hoặc làm sai cú pháp JavaScript, theo hướng dẫn của framework. JSON serialization thông thường tạo JSON hợp lệ nhưng không mặc nhiên bảo đảm an toàn khi kết quả được chèn trực tiếp vào HTML `<script>`.

Ưu tiên một trong các cách sau:

- Tải dữ liệu từ endpoint JSON riêng.
- Dùng cơ chế framework cung cấp để truyền dữ liệu ban đầu.
- Đặt JSON trong vùng dữ liệu không thực thi với serializer và encoding phù hợp cho HTML, rồi parse bằng JSON parser chuẩn.

Không đặt dữ liệu trong thuộc tính sự kiện HTML. Nếu cần xử lý tương tác, gắn event listener bằng JavaScript và lấy dữ liệu từ DOM/API như dữ liệu thông thường.

## 6. CSS context và style injection

CSS cũng là một ngôn ngữ có cú pháp. Nếu dữ liệu không tin cậy được nối vào stylesheet, selector, khai báo hoặc thuộc tính `style`, nó có thể thay đổi cách trình duyệt diễn giải CSS. Trong một số ứng dụng, CSS động còn có thể tạo yêu cầu tải tài nguyên ngoài, che nội dung giao diện hoặc làm giả thành phần hiển thị.

Tránh xây dựng CSS bằng cách nối chuỗi với dữ liệu tùy ý:

```javascript
// Không an toàn: dữ liệu được ghép trực tiếp vào CSS
element.setAttribute("style", "color: " + userColor);
```

Nếu chỉ cần chọn một màu hoặc kích thước, parse thành kiểu dữ liệu cụ thể và dùng allowlist:

```javascript
const allowedColors = new Set(["navy", "teal", "gray"]);
const color = allowedColors.has(userColor) ? userColor : "gray";
element.style.color = color;
```

Với giá trị số như chiều rộng, hãy parse thành số, kiểm tra miền hợp lệ và gán qua property DOM phù hợp; không nhận chuỗi chứa đơn vị hoặc cú pháp CSS tùy ý nếu không cần thiết. Ví dụ, nhận `widthPercent` trong khoảng 0–100 rồi gán một giá trị phần trăm do ứng dụng tạo ra.

Nếu sản phẩm cho phép người dùng tùy chỉnh stylesheet hoặc CSS phức tạp, hãy dùng parser/sanitizer CSS chuyên dụng có allowlist property, value, function và URL policy. Không dùng regex đơn giản để lọc CSS. CSS escaping chỉ giải quyết một phần cú pháp token và không thay thế kiểm tra property/value hay chính sách tài nguyên ngoài.

Tránh đưa dữ liệu không tin cậy vào `@import`, `url()`, selector, tên property hoặc custom property có thể được dùng ở nơi khác. Đặt Content Security Policy phù hợp như một lớp phòng vệ bổ sung, nhưng không dựa vào CSP để hợp thức hóa việc chèn CSS tùy ý.

## 7. JSON output

Khi trả dữ liệu từ API, dùng JSON serializer của framework:

```javascript
res.type("application/json; charset=utf-8").send(
  JSON.stringify({ displayName: user.displayName })
);
```

Trong ứng dụng thực tế, ưu tiên response API chuẩn của framework thay vì tự đặt header và nối chuỗi. Serializer xử lý dấu nháy, dấu gạch chéo ngược và ký tự điều khiển theo JSON. Gửi đúng `Content-Type: application/json` để client biết cách diễn giải response.

JSON là định dạng dữ liệu, không phải HTML. Không dùng HTML escaping để tạo JSON và không nối thủ công dấu nháy quanh giá trị. Ở phía client, sau khi parse JSON, các trường vẫn là dữ liệu không tin cậy. Nếu đưa chúng vào DOM, dùng `textContent` hoặc template auto-escape; nếu đưa vào URL, áp dụng URL policy; nếu đưa vào SQL, dùng parameterized query.

## 8. SQL, shell và các sink không phải trình duyệt

Output encoding thường được nhắc tới trong phòng chống XSS, nhưng các sink khác cũng cần biện pháp đúng. Với SQL, không có một phép “SQL escape” thủ công đáng tin cậy thay cho truy vấn có tham số:

```sql
SELECT id, display_name
FROM users
WHERE account_id = ?;
```

Giá trị được bind riêng khỏi cú pháp truy vấn. Nếu cần chọn tên cột hoặc từ khóa sắp xếp, dùng allowlist định danh cố định; placeholder thường không thay thế được tên bảng/cột.

Với shell, tránh tạo một chuỗi lệnh rồi thực thi qua shell. Gọi API tạo tiến trình với executable cố định và mảng đối số riêng biệt. Nếu phải lựa chọn executable hoặc subcommand, dùng allowlist và kiểm tra quyền. Việc quote shell phụ thuộc shell và nền tảng, vì vậy không dùng một hàm escape chung cho mọi môi trường.

Đối với log, dùng logging có cấu trúc, ghi dữ liệu thành trường riêng, giới hạn độ dài và xử lý ký tự điều khiển để tránh giả mạo dòng log. Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm chỉ vì giá trị đã được encode cho một sink khác.

## 9. Output encoding không thay thế các biện pháp khác

Các kỹ thuật sau giải quyết những câu hỏi khác nhau:

| Kỹ thuật | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| Validation | Giá trị có đúng hợp đồng nghiệp vụ không? | `pageSize` là số nguyên trong khoảng cho phép |
| Canonicalization | Các biểu diễn tương đương đã được đưa về dạng thống nhất chưa? | Chuẩn hóa Unicode hoặc URL trước khi kiểm tra |
| Sanitization | Nội dung có cấu trúc có thể được giới hạn về tập con cho phép nào? | Cho phép một số thẻ HTML bằng sanitizer có allowlist |
| Output encoding | Làm sao để dữ liệu được hiểu là dữ liệu trong ngữ cảnh đích? | HTML-escape văn bản trước khi hiển thị |
| Parameterized query | Làm sao tách giá trị khỏi cú pháp SQL? | Bind tham số vào prepared statement |
| Authorization | Người gọi có quyền đọc hoặc thực hiện hành động này không? | Kiểm tra quyền đối với từng bản ghi |

Validation không làm cho chuỗi an toàn để ghép vào HTML. Sanitization HTML không làm chuỗi an toàn cho JavaScript hoặc SQL. Output encoding cũng không xác nhận URL có scheme hợp lệ hay người dùng có quyền truy cập dữ liệu.

## 10. Những lỗi thường gặp tại output sink

### 10.1. Encode quá sớm rồi lưu vào database

Không lưu nội dung đã HTML-escape như dạng dữ liệu chuẩn để dùng ở mọi nơi. Một trường có thể được hiển thị trong HTML, trả về JSON, gửi email hoặc xuất CSV. Nếu lưu sẵn HTML encoding, các nơi khác có thể hiển thị sai hoặc bị double encoding. Hãy lưu dữ liệu theo dạng nghiệp vụ; áp dụng encoding khi xuất ra từng sink.

### 10.2. Double encoding

Nếu một giá trị đã được HTML-encode rồi lại encode lần nữa, người dùng có thể nhìn thấy chuỗi như `&amp;lt;` thay vì ký tự dự kiến. Double encoding thường là dấu hiệu không rõ ràng về ranh giới xử lý. Xác định dữ liệu nào là raw text, dữ liệu nào là nội dung HTML đã sanitize theo chính sách và chỉ encode đúng một lần tại sink tương ứng.

### 10.3. Dùng encoder sai ngữ cảnh

HTML text encoding không phải JavaScript string encoding. URL encoding không phải HTML attribute encoding. JSON serialization không phải CSS encoding. Khi một giá trị nằm trong nhiều ngữ cảnh, xử lý từng lớp theo đúng thứ tự cấu trúc, ví dụ tạo URL an toàn trước rồi encode URL đó như giá trị thuộc tính HTML.

### 10.4. Tắt auto-escape hoặc dùng raw HTML không kiểm soát

Template engine thường escape dữ liệu theo mặc định. Tắt auto-escape, đánh dấu dữ liệu là “safe” hoặc chèn HTML thô làm mất lớp bảo vệ quan trọng. Chỉ dùng raw HTML khi dữ liệu đã qua sanitizer phù hợp và sink được giới hạn rõ ràng.

### 10.5. Dựa vào CSP thay cho encoding

Content Security Policy giúp giảm tác động của một số lỗi XSS và hạn chế nguồn script/style, nhưng không thay thế output encoding. CSP có thể bị cấu hình yếu, có ngoại lệ hoặc không bao phủ mọi sink. Vẫn phải encode và dùng API DOM an toàn.

## 11. Ví dụ một luồng dữ liệu qua nhiều sink

Giả sử hồ sơ có trường `displayName` do người dùng nhập và lưu trong database. Trang hồ sơ cần hiển thị tên, API cần trả JSON, và người dùng có thể chọn màu giao diện.

```text
Database value: displayName (raw application data)

HTML page:
  render displayName in text node using template auto-escape

JSON API:
  serialize { displayName } with the framework JSON serializer

Client DOM:
  assign response.displayName to element.textContent

Theme color:
  validate against an allowlist, then assign element.style.color
```

Giá trị tên được lưu ở dạng dữ liệu và được xử lý riêng tại mỗi sink. Màu giao diện được kiểm tra theo miền giá trị cụ thể vì đây là một thuộc tính CSS, không phải văn bản tự do. Nếu tên được dùng trong URL hoặc thuộc tính HTML, phải áp dụng thêm chính sách và encoding tương ứng.

## 12. Kiểm thử output sink

Hãy kiểm thử theo từng vị trí xuất dữ liệu, không chỉ theo từng trường đầu vào. Cùng một payload có thể an toàn ở text node nhưng nguy hiểm ở thuộc tính, script hoặc CSS.

| Sink | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| HTML text | Dấu `<`, `>`, `&` và chuỗi trông giống thẻ | Hiển thị như văn bản, không tạo phần tử |
| HTML attribute | Dấu nháy kép, nháy đơn và ký tự điều khiển | Không thoát khỏi thuộc tính hoặc tạo thuộc tính mới |
| URL | Query chứa `&`, `=`, `#`; scheme hoặc host ngoài policy | Component được encode; scheme/host không hợp lệ bị từ chối |
| JavaScript | Dấu nháy, backslash, newline và chuỗi giống thẻ kết thúc script | Dữ liệu không trở thành mã thực thi |
| CSS | Dấu `;`, `}`, `url()`, giá trị ngoài allowlist | Giá trị bị từ chối hoặc thay bằng giá trị mặc định an toàn |
| JSON | Dấu nháy, backslash, newline, Unicode | Serializer tạo JSON hợp lệ; client tiếp tục xử lý như dữ liệu |
| SQL | Dấu nháy và chuỗi có vẻ giống cú pháp SQL | Truy vấn tham số giữ nguyên cấu trúc và coi giá trị là dữ liệu |
| Shell | Khoảng trắng, dấu phân tách và ký tự điều khiển | Đối số không làm thay đổi executable hoặc cấu trúc lệnh |
| Double encoding | Dữ liệu chứa chuỗi giống entity HTML | Hiển thị đúng một lần theo hợp đồng, không bị encode lặp |

Kiểm tra cả đường render server-side, thao tác DOM client-side, email, báo cáo và trang quản trị. Với template engine, xác nhận auto-escape đang bật ở đúng context và các helper raw/safe được rà soát. Với URL và CSS, kiểm tra cả policy lẫn encoding; với SQL và shell, kiểm tra việc dùng API tham số/đối số riêng.

## 13. Danh sách rà soát khi triển khai

- Mỗi trường dữ liệu có được theo dõi tới tất cả output sink không?
- Sink có được phân loại rõ là HTML text, attribute, URL, JavaScript, CSS, JSON, SQL, shell hay log không?
- Encoder hoặc API chuyên dụng có được áp dụng ngay tại sink không?
- Template auto-escape có được bật và các đường raw HTML có được kiểm soát không?
- URL đã được parse, kiểm tra scheme/host và encode từng thành phần chưa?
- Dữ liệu có được truyền vào JavaScript như dữ liệu thay vì nối vào mã nguồn không?
- Giá trị CSS có được parse theo kiểu và allowlist property/value không?
- JSON có dùng serializer chuẩn và đúng content type không?
- SQL dùng prepared statement; shell dùng executable cố định và mảng đối số không?
- Dữ liệu có bị encode trước khi lưu hoặc encode nhiều lần không?
- Bộ kiểm thử có kiểm tra từng sink và các ngữ cảnh lồng nhau không?

Đặt encoder ngay tại output sink giúp mỗi giá trị được xử lý theo đúng cách mà thành phần nhận nó sẽ diễn giải. Khi kết hợp template auto-escape, API an toàn, validation theo nghiệp vụ và kiểm soát quyền, ứng dụng giảm nguy cơ XSS và injection mà vẫn giữ dữ liệu gốc nhất quán giữa các nơi sử dụng.
