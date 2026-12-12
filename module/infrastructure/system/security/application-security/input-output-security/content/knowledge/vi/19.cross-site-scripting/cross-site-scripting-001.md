# Reflected XSS từ request vào response ngay lập tức

## Mục tiêu

Reflected cross-site scripting (reflected XSS) xảy ra khi ứng dụng nhận dữ liệu không tin cậy từ một request rồi đưa dữ liệu đó vào response ngay trong cùng luồng xử lý, khiến trình duyệt diễn giải nội dung như HTML, JavaScript hoặc cú pháp có thể thực thi. Dữ liệu thường đến từ query string, path, form field hoặc header; người dùng có thể bị dẫn tới một URL được tạo sẵn để kích hoạt lỗi khi mở trang.

Sau bài học này, bạn có thể:

- Mô tả luồng dữ liệu từ request source tới response sink trong reflected XSS.
- Nhận diện các điểm phản chiếu phổ biến trong trang tìm kiếm, thông báo lỗi, trang đăng nhập và trang xác nhận.
- Chọn output encoding hoặc API an toàn theo đúng ngữ cảnh HTML, attribute, URL, JavaScript và CSS.
- Phân biệt reflected XSS với stored XSS và DOM-based XSS.
- Kiểm thử đường đi của dữ liệu và áp dụng CSP cùng các lớp phòng vệ bổ sung.

## 1. Reflected XSS hình thành như thế nào?

Một request có thể chứa dữ liệu do người gọi kiểm soát. Nếu server chèn dữ liệu đó vào response mà không mã hóa theo ngữ cảnh, trình duyệt có thể phân tích nó thành phần tử HTML hoặc mã thực thi thay vì văn bản thông thường.

Luồng cơ bản:

```text
Request không tin cậy
  query / path / form / header
          |
          v
Ứng dụng đọc và xử lý giá trị
          |
          v
Giá trị được phản chiếu vào response
          |
          v
Trình duyệt phân tích HTML / JavaScript
          |
          v
Nội dung ngoài ý muốn được thực thi trong origin của ứng dụng
```

Ví dụ, một trang tìm kiếm nhận `q` từ query string rồi hiển thị lại nội dung tìm kiếm. Nếu template ghép trực tiếp giá trị vào HTML, người dùng có thể tạo một URL chứa markup hoặc event handler. Khi nạn nhân mở URL trong trình duyệt, response của website đáng tin cậy có thể chứa nội dung được trình duyệt diễn giải như mã.

Đặc điểm quan trọng của reflected XSS là dữ liệu thường không cần được lưu lâu dài trong database. Request mang dữ liệu và response phản chiếu dữ liệu đó gần như ngay lập tức. Lỗi vẫn có thể xuất hiện trong trang tìm kiếm, trang báo lỗi, trang đăng nhập, trang xác nhận, trang preview hoặc trang hiển thị tham số redirect.

## 2. Các nguồn dữ liệu thường bị phản chiếu

Không chỉ query string mới là nguồn không tin cậy. Bất kỳ thành phần request nào mà người gọi có thể kiểm soát hoặc tác động đều cần được xem xét:

| Request source | Ví dụ sử dụng trong ứng dụng | Rủi ro khi phản chiếu |
| --- | --- | --- |
| Query parameter | Từ khóa tìm kiếm, bộ lọc, thông báo trạng thái | Nội dung được đưa vào heading hoặc thông báo HTML |
| Path segment | Slug, tên tài nguyên, route không tìm thấy | Giá trị xuất hiện trong breadcrumb hoặc trang 404 |
| Form field | Tên đăng nhập, email, dữ liệu xác nhận | Giá trị sai được hiển thị lại trong form hoặc lỗi validation |
| HTTP header | `User-Agent`, `Referer`, `Host` hoặc header tùy chỉnh | Header được đưa vào trang debug, email hoặc trang lỗi |
| Cookie | Giá trị tùy chỉnh hoặc dữ liệu phiên | Cookie bị hiển thị trong response hoặc trang quản trị |
| Giá trị do proxy chuyển tiếp | Header `X-Forwarded-*` nếu proxy không lọc | Host hoặc scheme không đáng tin được dùng để tạo liên kết |

Không giả định header là dữ liệu đáng tin vì nó được gửi bởi trình duyệt. Client có thể tự tạo request; proxy và gateway cũng có thể chuyển tiếp header theo cấu hình. Với các header chỉ được tin khi đến từ proxy đáng tin, cần cấu hình danh sách proxy và quy tắc ghi đè rõ ràng.

## 3. Ví dụ lỗi trong trang tìm kiếm

Giả sử endpoint nhận query parameter `q` và hiển thị kết quả tìm kiếm:

```javascript
const query = request.query.q || "";
response.send("<h1>Kết quả cho: " + query + "</h1>");
```

Đoạn code nối trực tiếp dữ liệu request vào HTML. Nếu `query` chứa cú pháp HTML, trình duyệt có thể tạo phần tử thay vì hiển thị chuỗi như văn bản. Khi URL được gửi cho nạn nhân, dữ liệu được phản chiếu trong response của chính website.

Mẫu an toàn hơn là dùng template engine có auto-escape:

```html
<h1>Kết quả cho: {{ query }}</h1>
```

Template phải escape biến theo ngữ cảnh HTML text. Không dùng helper `raw`, `safe`, `html` hoặc cơ chế tắt auto-escape cho giá trị request. Nếu framework không tự escape, hãy dùng encoder HTML text đáng tin cậy tại đúng vị trí xuất.

Một lựa chọn khác là tạo DOM node và gán văn bản:

```javascript
const heading = document.createElement("h1");
heading.textContent = `Kết quả cho: ${query}`;
container.append(heading);
```

`textContent` yêu cầu trình duyệt coi nội dung là văn bản. Không dùng `innerHTML` cho trường hợp chỉ cần hiển thị text.

## 4. Sink quyết định cách bảo vệ

Không có một encoder dùng được cho mọi vị trí. Hãy lần theo dữ liệu tới sink cuối cùng và xác định parser sẽ diễn giải nó theo ngữ cảnh nào.

| Vị trí trong response | Biện pháp chính | Điều cần tránh |
| --- | --- | --- |
| HTML text node | Template auto-escape hoặc HTML text encoding | Ghép trực tiếp vào markup hoặc dùng raw HTML |
| HTML attribute | Attribute encoding, giá trị có dấu nháy, tên thuộc tính cố định | Đưa dữ liệu vào event handler hoặc thuộc tính không kiểm soát |
| `href` / `src` | Parse URL, allowlist scheme/host theo policy, sau đó attribute-encode | Chỉ HTML-escape rồi chấp nhận URL bất kỳ |
| JavaScript | Không nhúng dữ liệu request vào mã; truyền qua JSON/API | Nối chuỗi vào script, `eval` hoặc event handler nội tuyến |
| CSS / `style` | Dùng class cố định hoặc giá trị có kiểu đã kiểm tra | Ghép dữ liệu vào stylesheet, selector hoặc CSS value tùy ý |
| JSON response | JSON serializer và `application/json` | Nối chuỗi JSON hoặc dùng HTML encoder thay JSON serializer |

HTML encoding không bảo vệ JavaScript. JSON serialization không làm an toàn cho việc chèn JSON vào `innerHTML`. URL encoding không xác nhận scheme. Nếu một giá trị đi qua nhiều ngữ cảnh lồng nhau, cần áp dụng chính sách cho từng lớp theo đúng cấu trúc, ví dụ kiểm tra URL trước rồi attribute-encode khi đặt URL vào HTML.

## 5. Các ngữ cảnh thường gây reflected XSS

### 5.1. HTML text

Đây là trường hợp đơn giản nhất: dữ liệu được đặt giữa các thẻ HTML. Dùng auto-escape mặc định của template hoặc HTML text encoder. Với DOM, dùng `textContent` hoặc `createTextNode`.

```html
<p>Giá trị bạn nhập: {{ submittedValue }}</p>
```

Không cần loại bỏ mọi ký tự đặc biệt khỏi dữ liệu đầu vào chỉ để hiển thị văn bản. Hãy giữ dữ liệu theo dạng nghiệp vụ và encode khi xuất.

### 5.2. HTML attribute

Một trang có thể phản chiếu dữ liệu vào `value`, `title` hoặc `data-*`:

```html
<input name="email" value="{{ email }}">
```

Dùng attribute encoding và đặt giá trị trong dấu nháy. Tên thuộc tính nên cố định trong template. Không đưa dữ liệu vào thuộc tính sự kiện như `onclick`, `onerror` hoặc `onload`, vì các vị trí này được diễn giải như JavaScript.

Nếu giá trị nằm trong `href` hoặc `src`, cần parse và kiểm tra URL riêng. Attribute encoding chỉ bảo vệ ranh giới cú pháp HTML; nó không chặn `javascript:` hoặc URL ngoài policy.

### 5.3. JavaScript context

Một lỗi thường gặp là nhúng tham số request trực tiếp vào script:

```html
<script>
  const searchTerm = "{{ query }}";
</script>
```

HTML auto-escape không nhất thiết an toàn cho JavaScript string hoặc vị trí script. Dấu nháy, dấu gạch chéo ngược, newline và chuỗi có thể kết thúc phần tử script cần được xử lý theo đúng quy tắc của ngữ cảnh.

Ưu tiên không nhúng dữ liệu request vào mã JavaScript. Hãy tải dữ liệu qua API JSON rồi xử lý như dữ liệu:

```javascript
const response = await fetch("/api/search?q=" + encodeURIComponent(query));
const result = await response.json();
document.querySelector("#search-term").textContent = result.query;
```

Nếu cần truyền trạng thái ban đầu vào trang, dùng cơ chế framework được thiết kế cho việc serialize dữ liệu vào HTML/JavaScript. JSON serialization thông thường không mặc nhiên an toàn khi kết quả được chèn trực tiếp vào `<script>`; phải tuân theo cơ chế escape dành cho HTML script context của framework.

### 5.4. URL context

Nếu request value được dùng để tạo liên kết, hãy parse URL bằng thư viện chuẩn và chỉ cho phép scheme, host hoặc origin phù hợp. Sau đó, khi đưa URL vào `href`, vẫn cần attribute encoding.

Không dùng dữ liệu request để tạo `href` hoặc `src` bằng cách nối chuỗi mà không kiểm tra. Tránh scheme thực thi như `javascript:` và nội dung nhúng không được phép như `data:` ở những sink không cần chúng.

### 5.5. CSS context

Không ghép dữ liệu request vào `style`, `<style>` hoặc selector. Nếu người dùng chọn một trạng thái giao diện, ánh xạ sang class cố định. Nếu cần số hoặc màu, parse và kiểm tra theo miền giá trị rồi gán qua DOM style property cụ thể.

```javascript
const themes = new Map([
  ["light", "theme--light"],
  ["dark", "theme--dark"]
]);

const themeClass = themes.get(requestedTheme);
if (!themeClass) {
  throw new Error("Unsupported theme");
}
document.body.classList.add(themeClass);
```

## 6. Không phản chiếu request vào trang lỗi một cách tùy tiện

Trang lỗi là nguồn reflected XSS thường bị bỏ sót. Ví dụ, route không tìm thấy có thể hiển thị path đã yêu cầu; trang xác thực có thể hiển thị username sai; reverse proxy có thể đưa header hoặc URL vào trang debug.

Các nguyên tắc cần áp dụng:

- Dùng thông báo lỗi cố định hoặc mã lỗi thay vì chèn nguyên request vào HTML.
- Nếu cần hiển thị giá trị người dùng đã gửi, dùng template auto-escape tại đúng context.
- Không phản chiếu header `Host`, `Referer`, `User-Agent` hoặc `X-Forwarded-*` vào HTML mà không xác định nguồn tin cậy và encoding.
- Tắt debug page, stack trace và trang exception chi tiết ở môi trường production.
- Không đưa toàn bộ request hoặc token vào thông báo lỗi hay log chỉ để thuận tiện gỡ lỗi.

Một trang 404 có thể hiển thị path như văn bản đã escape. Không nên cố tạo lại một liên kết từ path đó nếu chưa parse và kiểm tra theo policy URL.

## 7. Phân biệt reflected XSS, stored XSS và DOM-based XSS

| Loại | Nguồn dữ liệu | Thời điểm phản chiếu/đưa vào sink | Ví dụ |
| --- | --- | --- | --- |
| Reflected XSS | Dữ liệu trong request hiện tại | Server đưa dữ liệu vào response của request đó | Query tìm kiếm xuất hiện trong trang kết quả |
| Stored XSS | Dữ liệu được lưu lại | Một request sau đọc dữ liệu và hiển thị cho người khác | Bình luận được lưu rồi xuất hiện trong trang quản trị |
| DOM-based XSS | Dữ liệu mà JavaScript phía client đọc được | JavaScript đưa dữ liệu vào DOM sink không an toàn | Script đọc `location.hash` rồi gán vào `innerHTML` |

Ba loại có thể giao nhau trong một ứng dụng. Một request có thể kích hoạt server phản chiếu dữ liệu, hoặc JavaScript phía client có thể đọc dữ liệu request rồi đưa vào DOM. Nếu fragment URL (`#...`) được JavaScript đọc và đưa vào DOM, fragment không được gửi trong HTTP request thông thường; trường hợp này thường được phân loại là DOM-based XSS, không phải server-reflected XSS.

Điểm chung là phải xác định nguồn dữ liệu, luồng truyền và sink. Đừng chỉ tìm query parameter hoặc chỉ kiểm tra template server-side; ứng dụng có thể có nhiều đường xuất dữ liệu khác nhau.

## 8. Validation và output encoding có vai trò khác nhau

Input validation xác nhận dữ liệu phù hợp với hợp đồng nghiệp vụ: kiểu, độ dài, định dạng, phạm vi và quyền. Nó hữu ích để từ chối request không hợp lệ, nhưng không thay thế output encoding. Một từ khóa tìm kiếm hợp lệ vẫn có thể chứa ký tự cần encode khi hiển thị HTML.

| Biện pháp | Vai trò | Ví dụ |
| --- | --- | --- |
| Input validation | Giới hạn dữ liệu theo yêu cầu nghiệp vụ | Giới hạn query tìm kiếm 200 ký tự |
| Canonicalization | Đưa biểu diễn tương đương về dạng nhất quán trước khi kiểm tra | Chuẩn hóa Unicode hoặc URL theo policy |
| Sanitization | Giới hạn nội dung có cấu trúc về tập con cho phép | HTML sanitizer khi sản phẩm cho phép rich text |
| Output encoding | Giữ dữ liệu là dữ liệu trong ngữ cảnh đích | HTML-escape query khi hiển thị trong text node |

Không lưu sẵn giá trị đã HTML-escape như dạng dữ liệu chuẩn. Một trường có thể được dùng trong HTML, JSON, email hoặc log; mỗi sink có quy tắc riêng. Hãy giữ dữ liệu theo dạng nghiệp vụ và encode ở điểm xuất.

## 9. CSP và các lớp phòng vệ bổ sung

Content Security Policy (CSP) có thể giảm tác động của XSS bằng cách giới hạn nguồn script và cách script được phép thực thi. Một chính sách hiện đại thường ưu tiên nonce hoặc hash cho script cần thiết, tránh `unsafe-inline` và hạn chế nguồn tài nguyên theo nhu cầu.

Ví dụ minh họa header CSP dùng nonce:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random-per-response}'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
```

Nonce phải được tạo ngẫu nhiên cho từng response, đủ mạnh và được gắn nhất quán vào đúng thẻ script được phép. Không dùng một nonce cố định trong cấu hình. Chính sách thực tế cần điều chỉnh theo ứng dụng, đồng thời kiểm tra báo cáo vi phạm trước khi triển khai enforcement.

CSP là lớp phòng vệ bổ sung. Nó không sửa lỗi phản chiếu dữ liệu vào HTML, không thay thế output encoding và có thể bị suy yếu bởi cấu hình quá rộng hoặc nguồn script không an toàn. Các biện pháp khác gồm:

- Cookie phiên có `HttpOnly`, `Secure` và `SameSite` phù hợp. `HttpOnly` hạn chế JavaScript đọc cookie nhưng không ngăn XSS thực hiện mọi hành động thay người dùng.
- Giảm quyền của tài khoản và giới hạn dữ liệu mà trang có thể truy cập.
- Dùng framework/template có auto-escape và rà soát các API chèn HTML thô.
- Cập nhật thư viện, framework và các thành phần xử lý HTML.
- Có thể dùng Trusted Types ở trình duyệt hỗ trợ để kiểm soát một số DOM XSS sink.

## 10. Kiểm thử reflected XSS

Kiểm thử phải theo dõi dữ liệu từ request tới response và quan sát cách trình duyệt phân tích kết quả. Chỉ tìm chuỗi trong response text là chưa đủ; cần xác định dữ liệu xuất hiện trong text node, attribute, script, URL hay CSS.

Các trường hợp cần kiểm tra:

| Điểm vào | Vị trí phản chiếu | Kiểm tra |
| --- | --- | --- |
| Query `q` | Heading kết quả tìm kiếm | Nội dung được hiển thị như text |
| Form field | Giá trị `value` trong form sau validation lỗi | Attribute được quote và encode đúng |
| Path không hợp lệ | Trang 404 hoặc breadcrumb | Path không trở thành markup |
| Header tùy chỉnh | Trang debug hoặc thông báo lỗi | Không phản chiếu header thô; debug tắt ở production |
| URL ngoài | `href` hoặc `src` | Scheme/host được kiểm tra, attribute được encode |
| Script bootstrap | Biến JavaScript khởi tạo | Dùng serializer an toàn hoặc tải JSON riêng |
| DOM update | `innerHTML`, `insertAdjacentHTML` hoặc API tương tự | Thay bằng `textContent`/API an toàn khi chỉ cần text |

Một bộ kiểm thử có thể dùng chuỗi đánh dấu vô hại chứa dấu nháy, dấu ngoặc nhọn, dấu nhỏ hơn/lớn hơn và ký tự điều khiển. Xác nhận response đã encode theo đúng context và không tạo node, attribute hoặc script ngoài dự kiến. Khi kiểm thử XSS trong môi trường được phép, dùng payload kiểm tra an toàn và không thu thập dữ liệu thật của người dùng.

Rà soát thêm:

- Tìm mọi nơi đọc `query`, `params`, `body`, `headers` và cookie.
- Tìm các API render như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và template raw/safe.
- Kiểm tra response HTML, trang lỗi, email HTML và trang quản trị.
- Kiểm tra content type và CSP trên response thực tế.
- Kiểm thử cả request GET và POST; không giả định dữ liệu POST luôn an toàn.
- Xác nhận dữ liệu không bị encode hai lần hoặc encode ở một context rồi tái sử dụng ở context khác.

## 11. Ví dụ luồng xử lý an toàn

Giả sử trang tìm kiếm nhận query `q`, giới hạn độ dài và trả về kết quả:

```text
1. Parse request theo giao thức.
2. Xác nhận q là chuỗi và không vượt giới hạn độ dài.
3. Dùng q như giá trị tham số trong truy vấn tìm kiếm.
4. Tạo response bằng template có auto-escape.
5. Render q trong HTML text node; không chèn q vào script hoặc raw HTML.
6. Đặt Content-Type: text/html; charset=utf-8.
7. Áp dụng CSP phù hợp như lớp phòng vệ bổ sung.
```

Ví dụ minh họa:

```javascript
const q = typeof request.query.q === "string"
  ? request.query.q
  : "";

if (q.length > 200) {
  return response.status(400).render("error", {
    message: "Từ khóa tìm kiếm quá dài"
  });
}

const results = await searchRepository.findByTerm(q);
return response.status(200).render("search", {
  query: q,
  results
});
```

Template `search` cần auto-escape `query` và mọi trường dữ liệu hiển thị. Nếu repository dùng SQL, `findByTerm` phải bind `q` như một tham số; parameterized query bảo vệ SQL, còn template auto-escape bảo vệ HTML. Đây là hai ranh giới khác nhau.

## 12. Danh sách rà soát khi triển khai

- Có xác định tất cả request source và response sink không?
- Giá trị request có được encode theo đúng HTML, attribute, URL, JavaScript hoặc CSS context không?
- Template auto-escape có bật và các đường raw HTML có được kiểm soát không?
- Có tránh `innerHTML`, `document.write`, `eval` và event handler nội tuyến cho dữ liệu không tin cậy không?
- URL có được parse và kiểm tra scheme/host trước khi đưa vào `href` hoặc `src` không?
- Input validation có được thực hiện ở server nhưng không bị nhầm là biện pháp thay output encoding không?
- Dữ liệu có được giữ ở dạng nghiệp vụ và encode ngay tại sink không?
- Trang lỗi, debug page và response từ proxy có tránh phản chiếu request thô không?
- CSP có được triển khai như lớp phòng vệ bổ sung với nonce/hash phù hợp không?
- Cookie và quyền ứng dụng có giới hạn tác động nếu XSS xảy ra không?
- Bộ kiểm thử có theo dõi luồng source-to-sink và quan sát DOM thực tế không?

Reflected XSS xuất hiện khi dữ liệu trong request được phản chiếu vào response và trình duyệt diễn giải nó như nội dung chủ động. Xác định source và sink, dùng output encoding theo ngữ cảnh, tránh thực thi dữ liệu và kiểm thử toàn bộ đường response giúp ngăn dữ liệu không tin cậy trở thành mã trong origin của ứng dụng.
