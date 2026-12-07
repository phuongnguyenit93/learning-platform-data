# Kiểm tra nén, kiểu nội dung và diễn giải nội dung của trình duyệt

Một endpoint trả dữ liệu người dùng tải lên có thể phát HTTP `200 OK`, nhưng trình duyệt lại mở nội dung đó như **HTML có khả năng hoạt động** thay vì tệp văn bản. Một API khác gửi `Content-Type: application/json` đúng như thiết kế, song reverse proxy nén chung **bí mật và chuỗi do người gọi điều khiển** trong cùng response; kích thước bản mã hóa có thể trở thành một kênh quan sát ngoài ý muốn. Ngược lại, scanner báo “thiếu nén”, “không đúng MIME” hoặc “MIME sniffing” chưa chắc là lỗ hổng: cần biết **ngữ cảnh**, **hành vi trình duyệt**, **loại dữ liệu** và **chính sách của hệ thống**.

Bài thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là biết đọc đúng chuỗi **HTTP request → ứng dụng/proxy → Content-Type/Content-Encoding → giải nén và diễn giải trong browser**, phân biệt lỗi cấu hình với cảnh báo sai, kiểm chứng bằng DAST (OWASP ZAP và trình duyệt thực), tìm điểm tạo header/nội dung bằng SAST (Semgrep, CodeQL) và đưa các phép kiểm tra vào CI/CD.

> **Phạm vi:** Chỉ thử trên môi trường lab/staging được cho phép, dùng HTML marker vô hại và dữ liệu giả. Không tạo thử nghiệm đo đạc nhằm rút trích token hoặc dữ liệu bí mật từ người dùng thật; không fuzz hoặc gây tải nén/giải nén lớn trên production. Đường dẫn, tên miền và số liệu ở dưới là ví dụ, không phải bằng chứng từ ứng dụng đang chạy.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **Content-Type**, **charset**, **Content-Encoding**, **Accept-Encoding**, **Transfer-Encoding**, **Accept** và **Content-Disposition**.
2. Xác định khi nào nén `gzip`, `br` hoặc cơ chế khác là cải thiện hiệu năng, khi nào nén response có thể tạo **compression side channel**.
3. Kiểm tra **MIME type** của HTML, JSON, JavaScript, CSS, SVG, text và nội dung tải xuống trên đúng route/status.
4. Hiểu trình duyệt xử lý **navigation**, **script/style subresource**, **image/iframe**, **fetch** và **download** không giống nhau.
5. Rà `X-Content-Type-Options: nosniff` mà không gán cho nó những khả năng không có như sanitize HTML hay chặn mọi loại navigation.
6. Thiết kế policy cho **tệp không tin cậy**, including HTML/SVG uploads, download headers và tách origin lưu tệp.
7. Dùng ZAP/proxy và browser tests để xem header lẫn hành vi thật; tách lỗi cấu hình, false positive, false negative và coverage gap.
8. Xây quality gate CI/CD gắn với **route × loại nội dung × trạng thái × browser context × auth**.

## 2. Mô hình tư duy: hai lần “biến đổi” độc lập

Một response đi từ server tới trình duyệt qua hai bước có bản chất khác nhau:

- **Biến đổi biểu diễn ở tầng HTTP:** response body có thể được **nén**. Client phải giải nén theo `Content-Encoding` để khôi phục nội dung.
- **Diễn giải loại dữ liệu:** browser xác định nội dung là **HTML, JavaScript, CSS, JSON, text, image hoặc một tệp cần download** dựa trên `Content-Type`, ngữ cảnh tải, các chính sách và trong một số trường hợp **MIME sniffing**.

```mermaid
flowchart TD
    A["Client gửi request\nAccept / Accept-Encoding"] --> B["App/controller hoặc static server"]
    B --> C["Response body + Content-Type\ncharset, Content-Disposition"]
    C --> D["Proxy/CDN/HTTP server\ncó thể nén hoặc cache"]
    D --> E["Content-Encoding + Vary\nencoded bytes trên wire"]
    E --> F["Browser giải nén\nnếu coding được hỗ trợ"]
    F --> G{"Request context?"}
    G -->|"Navigation/iframe"| H["Phân tích document theo MIME\nvà chính sách browser"]
    G -->|"Script/CSS/Image"| I["Áp dụng MIME checks,\nnosniff và các policy"]
    G -->|"Fetch/XHR"| J["JS đọc decoded body\nvà xử lý tiếp"]
    H --> K["DOM / rendering / security result"]
    I --> K
    J --> K
```

**Sai lầm thường gặp:** chỉ nhìn một header và kết luận an toàn. `Content-Encoding: gzip` nói về **mã hóa/nén biểu diễn**, không nói nội dung sau giải nén là text hay executable. `Content-Type: text/plain` nói về loại nội dung được công bố, không đảm bảo tất cả middleware và browser sẽ xử lý đúng nếu nơi khác thay header hoặc frontend tự gán dữ liệu vào `innerHTML`.

### 2.1. Một ví dụ HTTP để phân tích

```http
GET /api/reports/qa-427 HTTP/1.1
Host: staging.example.test
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <qa-token>
```

Response giả lập:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

<gzip-compressed-bytes>
```

Giải thích:

- `Accept: application/json` diễn tả một **ưu tiên loại biểu diễn** của client, **không phải** Content-Type của request.
- `Accept-Encoding` nói client có thể chấp nhận các content codings nêu ra; `br` có mặt **không bắt buộc** server phải chọn Brotli.
- `Content-Type` công bố JSON và charset; server vẫn phải thực sự gửi **JSON hợp lệ**.
- `Content-Encoding: gzip` cho biết body trên wire được gzip; trình duyệt thường **giải nén tự động** trước khi code gọi `response.json()`.
- `Vary: Accept-Encoding` giúp cache phân biệt các variant được chọn theo request header này.
- `private, no-store` phù hợp với ví dụ có dữ liệu private, hạn chế lưu trong cache; cần đối chiếu chính sách thực tế.
- `nosniff` cung cấp một lớp bảo vệ MIME-type checking trong các ngữ cảnh nhất định; nó **không thay thế** đúng Content-Type, authorization hoặc kiểm soát dữ liệu JSON.

## 3. Phân biệt các header và khái niệm nền tảng

| Thành phần | Đi từ đâu? | Chức năng | Nhầm lẫn cần tránh |
|---|---|---|---|
| `Content-Type` | Response hoặc request | Media type của **nội dung** như `application/json`, `text/html` | Nghĩ tên file `.json` quyết định media type |
| `charset` | Tham số Content-Type khi phù hợp | Cách giải mã ký tự của một số media type | Nghĩ charset là gzip hoặc là bộ lọc XSS |
| `Content-Encoding` | Response/request có encoded body | Biểu diễn body đã qua `gzip`, `br`, v.v. | Nhầm với cách browser parse HTML |
| `Accept-Encoding` | Request | Danh sách content codings client chấp nhận | Nghĩ header này bật/tắt nén bắt buộc |
| `Accept` | Request | Media types client mong muốn | Nghĩ server sẽ tự động tuân mọi giá trị |
| `Transfer-Encoding` | HTTP message framing (ngữ cảnh giao thức hỗ trợ) | Cách chuyển message body, ví dụ `chunked` ở HTTP/1.1 | Nhầm chunked với gzip |
| `Content-Disposition` | Response | Định hướng `inline`/`attachment`, filename tải xuống | Nghĩ attachment là sanitizer |
| `X-Content-Type-Options` | Response | `nosniff` để giới hạn MIME sniffing ở một số request contexts | Nghĩ chặn mọi HTML injection |
| `Vary` | Response | Chỉ ra request headers ảnh hưởng chọn representation cho cache | Nghĩ tự chặn rò dữ liệu user |
| `Content-Length` | Response khi có | Số octet của message content theo framing tương ứng | So trực tiếp với JSON đã giải nén |
| `Cache-Control` | Response/request | Chỉ dẫn cache/revalidation | Nghĩ `Vary` thay thế quyền user |

**Quan trọng:** `Content-Encoding` không giống `Content-Transfer-Encoding` trong email/MIME, không phải “HTML encoding”, không phải URL encoding, cũng không phải `charset`. Các phép biến đổi này ở **những tầng khác nhau**.

### 3.1. `Accept` không thay thế `Content-Type`

Một API có thể nhận request `Accept: application/json` nhưng trả trang login HTML do session hết hạn. Nếu DAST chỉ nhìn HTTP `200` sau redirect rồi coi JSON hợp lệ, test đã sai lớp quan sát. Cần kiểm cả **URL cuối, Content-Type và JSON parse result**.

Tương tự, server có thể trả `406 Not Acceptable` khi không đáp ứng được media types chấp nhận theo chính sách negotiation; đây không tự là vấn đề bảo mật.

### 3.2. `Content-Type` của upload cũng không đáng tin

`Content-Type` trong multipart upload hoặc header gửi bởi client có thể bị caller tự đặt. Server **không được tin đó là bằng chứng file thật là ảnh/PDF an toàn**. Cần kiểm loại file theo policy, kích thước, nội dung/magic bytes khi thích hợp, và lưu tệp ngoài vùng có thể thực thi. Nội dung có thể là **polyglot** được nhiều parser hiểu khác nhau.

## 4. HTTP response compression: vận hành đúng trước khi nói tới lỗ hổng

### 4.1. Vì sao nén thường hữu ích?

HTML, CSS, JavaScript và JSON chứa nhiều cấu trúc lặp; `gzip` hoặc `br` có thể giảm bytes truyền. Client công bố codings chấp nhận, server chọn một coding được hỗ trợ hoặc trả dạng không nén (**identity**).

```text
Request A:
  Accept-Encoding: gzip, br
Response A:
  Content-Encoding: br
  body là bytes Brotli

Request B:
  Accept-Encoding: identity
Response B:
  Không có Content-Encoding (body không nén)

Logical content:
  Có thể tương đương sau giải nén;
  độ lớn bytes truyền và cache variant khác nhau.
```

Không phải mọi server đều hỗ trợ `br` hoặc mọi response đều đủ lớn để nén. Việc không nén response nhỏ hoặc loại dữ liệu đã nén sẵn như JPEG/PNG/ZIP **không mặc định là lỗ hổng**.

### 4.2. `Content-Encoding` phải khớp bytes thực

Ví dụ sai:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip

{"ok":true}
```

Nếu các bytes sau header là JSON plain text chứ không phải gzip, client có thể báo lỗi giải nén. Ngược lại, nếu body bị nén mà không công bố `Content-Encoding`, client có thể xử lý bytes nén như dữ liệu không hợp lệ.

Một reverse proxy/CDN có thể **nén, giải nén hoặc nén lại** response so với upstream. Kiểm tra source code ứng dụng chưa chắc nói được header cuối trên wire. DAST cần đo **tại điểm người dùng thực nhận**, không chỉ gọi trực tiếp backend.

### 4.3. `Transfer-Encoding: chunked` không phải nén

Trong HTTP/1.1, `Transfer-Encoding: chunked` là cơ chế **framing**; nội dung từng chunk có thể là JSON rõ hoặc dữ liệu nén. Ví dụ response có thể dùng `Content-Encoding: gzip` **đồng thời** chunked transfer ở những điều kiện thích hợp.

Trong HTTP/2 và HTTP/3, framing/transport khác HTTP/1.1; đừng mong nhìn thấy `Transfer-Encoding: chunked` trong response HTTP/2 chuẩn rồi coi thiếu là lỗi. **HTTP header compression** của HTTP/2/3 cũng là cơ chế khác với **body compression**.

### 4.4. `Content-Length` và body sau giải nén

Khi `Content-Encoding: gzip`, `Content-Length` (nếu được dùng đúng) phản ánh số bytes của representation đã encoded trên message body; nó **không nhất thiết bằng** kích thước chuỗi JSON/HTML sau giải nén. Một HTTP client như browser hoặc `curl --compressed` có thể tự giải nén trước khi trả body cho test code.

Để so kích thước trên wire, dùng công cụ có khả năng quan sát **encoded bytes**, không lấy độ dài từ `response.text()` và gọi đó là compressed length.

### 4.5. Caching theo variant

Nếu origin có hai biến thể của cùng URL (gzip và identity), cache cần phân biệt theo `Accept-Encoding` khi header này ảnh hưởng response.

```http
Vary: Accept-Encoding
```

Thiếu cấu hình cache phù hợp có thể khiến người dùng nhận body nén sai hoặc representation không hợp lệ. Nhưng **`Vary: Accept-Encoding` không phân tách dữ liệu theo user/tenant**; response nhạy cảm cần cache policy và cache key phù hợp, có thể dùng `Cache-Control: private, no-store` theo threat model.

### 4.6. Các response đặc biệt

- `HEAD` thường chỉ trả headers; **không có body** để giải nén. Không test compression chỉ bằng HEAD.
- `304 Not Modified` không có representation body; cần xem semantics revalidation thay vì kết luận nén hỏng.
- `204 No Content` không có response content; đừng kỳ vọng gzip bytes.
- `206 Partial Content` và Range requests có ngữ nghĩa phức tạp với encoded representations. Khi ứng dụng hỗ trợ tải range, kiểm tra byte ranges, content codings và caching theo thiết kế.
- Proxy errors có thể trả HTML thay vì JSON; phải xác định response do **lớp nào** tạo ra.

## 5. Nén và rò rỉ kích thước: mô hình BREACH

**TLS mã hóa nội dung, không nhất thiết che được toàn bộ kích thước hay mẫu thời gian truyền.** Nếu ứng dụng nén cùng lúc một **bí mật** và **chuỗi do kẻ tấn công có khả năng điều khiển** trong một response, sự khác biệt về tỉ lệ nén có thể trở thành tín hiệu suy luận bí mật trong những mô hình tấn công nhất định. Đây là lớp **compression side-channel**, tiêu biểu được thảo luận qua BREACH đối với HTTP response compression trên TLS.

### 5.1. Điều kiện rủi ro cần xác minh

Một môi trường có thể đáng quan tâm khi **đồng thời** tồn tại:

1. Response được **nén** trong đường đi thực tới client.
2. Response chứa **bí mật** riêng của session/người dùng (ví dụ token nhạy cảm nằm trong body).
3. Người không được phép có khả năng **tác động vào một phần nội dung được phản chiếu trong cùng response**.
4. Có cách **kích hoạt lặp lại** request/response tương tự trong mô hình được xem xét.
5. Đối tượng tấn công có thể **quan sát tín hiệu kích thước** đủ liên quan để phân biệt các trường hợp, dù không đọc được plaintext.
6. Các yếu tố ngẫu nhiên, padding, rate limits, kiến trúc caching và cơ chế bảo vệ khác không làm mô hình đó trở nên bất khả thi.

Không nên báo “BREACH confirmed” chỉ vì `Content-Encoding: gzip` tồn tại. **Nén HTML tĩnh không có bí mật cùng dữ liệu phản chiếu khác với nén response chứa CSRF token và chuỗi do attacker điều khiển.**

### 5.2. Sơ đồ điều kiện

```mermaid
flowchart TD
    A["Body chứa bí mật theo session?"] --> B{"Có?"}
    B -->|"Không"| L["Không đủ điều kiện BREACH kiểu này"]
    B -->|"Có"| C["Body đồng thời chứa input\nngoài quyền kiểm soát tin cậy?"]
    C --> D{"Có và phản chiếu\ntrong cùng nén?"}
    D -->|"Không"| L
    D -->|"Có"| E["Response nén và gửi qua TLS"]
    E --> F["Có kênh đo kích thước,\nrequest lặp lại phù hợp?"]
    F --> G{"Đủ điều kiện?"}
    G -->|"Chưa rõ"| H["REVIEW_REQUIRED\nThreat-model + evidence"]
    G -->|"Có"| I["Rủi ro compression oracle\nCần giảm thiểu và xác minh"]
```

Sơ đồ mang tính **phân loại rủi ro**, không phải quy trình khai thác hoặc một phép thử tự động trích xuất secret.

### 5.3. Biện pháp giảm thiểu theo threat model

- **Không đưa bí mật phản hồi vào cùng vùng nén với dữ liệu do bên không tin cậy điều khiển** nếu nghiệp vụ không cần; cân nhắc tách endpoint/representation.
- **Tắt response compression có chọn lọc** cho những response thực sự có điều kiện rủi ro, cả tại ứng dụng và các tầng proxy/CDN có thể nén lại.
- Kiểm soát chặt việc phản chiếu input, giảm dữ liệu bí mật xuất hiện trong HTML response; không dùng token ở những nơi không cần.
- Dùng CSRF/origin protections, rate limiting và session policies phù hợp để giảm bề mặt thao tác; **không coi chúng là giải pháp trực tiếp cho mọi compression oracle**.
- Xem xét randomization/padding/rotating token khi phù hợp, nhưng phải đánh giá đúng hiệu quả và tác dụng phụ thay vì tự tin “thêm padding là xong”.
- Giữ compression cho tài nguyên tĩnh đã phân loại an toàn khi hợp lý; **không cần vô hiệu gzip toàn hệ thống** nếu chưa có căn cứ.

**Không kiểm chứng bằng cách dò bí mật thật.** Trong lab, có thể dùng phản hồi tạo từ chuỗi giả và đo đặc tính nén để chứng minh hiện tượng ở mức khái niệm, không trích xuất credential/tokens.

### 5.4. CRIME, BREACH và body compression không giống nhau

- **CRIME** thường được nhắc tới với các kiểu nén ở tầng giao thức/TLS lịch sử.
- **BREACH** liên quan đặc biệt tới **nén nội dung HTTP response** cùng bí mật/attacker-controlled text trong mô hình có thể quan sát kích thước.
- **HPACK/QPACK** là cơ chế nén HTTP header theo phiên bản giao thức, **khác Content-Encoding cho response body**; cần threat model và biện pháp riêng nếu nghiên cứu side channels trong header compression.

Không áp một finding “gzip” thành lỗ hổng giao thức TLS hoặc header compression mà không biết thực tế tầng nào đang nén.

## 6. Content-Type: media type và ngữ cảnh diễn giải

`Content-Type` cho biết loại biểu diễn được trả. Một số media types quen thuộc:

| Dữ liệu | Content-Type kỳ vọng trong nhiều thiết kế | Cần quan tâm |
|---|---|---|
| Trang web | `text/html; charset=utf-8` | Browser parse HTML/DOM; có thể thực thi script theo policy |
| Văn bản thuần | `text/plain; charset=utf-8` | Không nên bị diễn giải như HTML khi chỉ muốn text |
| JSON API | `application/json` | Không tự trở thành HTML; frontend vẫn có thể render sai |
| Problem detail JSON | `application/problem+json` | Đừng trả stack trace/secret qua error |
| CSS | `text/css` | Browser kiểm MIME, nhất là khi nosniff |
| JavaScript | `text/javascript` | Dùng media type JavaScript phù hợp; tránh legacy/inconsistent types |
| SVG image | `image/svg+xml` | SVG là XML có khả năng hành vi active trong một số ngữ cảnh |
| PNG | `image/png` | Bytes phải tương ứng định dạng |
| JPEG | `image/jpeg` | Không tin extension `.jpg` của upload |
| PDF | `application/pdf` | Có thể mở inline; policy download/preview cần riêng |
| Download không tin cậy | `application/octet-stream` trong mô hình download chung | Dùng thêm `Content-Disposition: attachment` và origin tách biệt |
| CSV | `text/csv; charset=utf-8` | Excel/formula injection là rủi ro khác khi file được mở trong spreadsheet |
| XML | `application/xml` hoặc media type chuyên biệt | Parser XML và browser/stylesheet có ngữ cảnh riêng |

**Một media type không đủ để quyết định rủi ro nếu thiếu ngữ cảnh.** Ví dụ `image/svg+xml` dùng làm ảnh trong `<img>` thường có hạn chế thực thi khác với SVG **được điều hướng như một document**. Không coi mọi SVG upload là script execution, nhưng cũng không xem SVG là ảnh bitmap vô hại.

### 6.1. Content-Type không được quyết định bởi tên tệp

`report.txt` có thể chứa HTML; `avatar.png` có thể chứa bytes không phải PNG; `sample.svg` có thể có nội dung khác. Extension và client-uploaded `Content-Type` là **dữ liệu kiểm tra**, không phải nguồn tin cậy cuối cùng.

Nếu ứng dụng trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

cho một file upload chứa văn bản người dùng, browser có thể parse nội dung như HTML khi điều hướng. Đây là lỗi thiết kế representation nếu chính sách phải là **hiển thị/tải dữ liệu thuần**.

### 6.2. JSON đúng type nhưng frontend dùng HTML sink

```javascript
const response = await fetch("/api/comments");
const comments = await response.json();

// Không an toàn nếu user có thể điều khiển comments[0].text:
document.querySelector("#comment").innerHTML = comments[0].text;
```

Dù response có `Content-Type: application/json` và `nosniff`, frontend vẫn **tự dùng dữ liệu** làm HTML. Lỗi này nằm ở **DOM source→sink**, không phải MIME sniffing của HTTP response.

Cách an toàn hơn cho text:

```javascript
document.querySelector("#comment").textContent = comments[0].text;
```

Nếu nghiệp vụ cần rich HTML, phải sanitize và kiểm ngữ cảnh phù hợp; không đổi JSON media type rồi cho rằng đã sửa DOM XSS.

### 6.3. Charset khác media type và khác nén

`charset=utf-8` hướng dẫn giải mã ký tự khi phù hợp với media type. Nó **không** nén body và **không** HTML-escape nội dung. Với HTML, sự khác nhau giữa charset trong header, BOM, metadata trong trang và logic parser có thể ảnh hưởng cách hiển thị các chuỗi byte.

Những điều cần kiểm:

- Server công bố charset tương thích với bytes thực được trả.
- Không tự tin mọi client luôn bỏ qua meta charset khi header khác; phải thử trình duyệt mục tiêu.
- User input được encode đúng **ngữ cảnh đầu ra** (HTML text, attribute, JS, URL, CSS), không chỉ “đúng UTF-8”.
- API JSON/HTML qua proxy không bị đổi Content-Type/charset bất ngờ.
- Test unicode/diacritics là positive control để phát hiện lỗi representation trước khi gán nhãn XSS.

## 7. MIME sniffing và `X-Content-Type-Options: nosniff`

**MIME sniffing** là tập hành vi mà user agent có thể dùng bytes và ngữ cảnh request để xác định/điều chỉnh cách hiểu loại nội dung, nhất là khi Content-Type thiếu, sai hoặc mơ hồ. Hành vi cụ thể chịu ảnh hưởng **chuẩn, browser, context và headers**.

### 7.1. Rủi ro điển hình

Một ứng dụng phục vụ file do user upload như:

```text
GET /uploads/qa-note.txt
Content-Type: (thiếu hoặc sai)
Body:
  <strong data-qa="marker-427">LAB_MARKER_427</strong>
```

Nếu browser **diễn giải dữ liệu như HTML document** trong một ngữ cảnh, nội dung không tin cậy có thể trở thành DOM nodes. Marker `<strong>` ở trên hoàn toàn vô hại; nó chỉ giúp kiểm xem browser render như **markup** hay **text**.

**Tạo một HTML node chưa tự chứng minh thực thi JavaScript.** Phân loại nghiêm túc cần xem khả năng code execution với policy/browser cụ thể, nhưng không phải dùng mã đánh cắp dữ liệu để chứng minh parser đang xử lý sai loại tệp.

### 7.2. `nosniff` có tác dụng gì?

```http
X-Content-Type-Options: nosniff
```

Trong các browser hiện đại, `nosniff` đặc biệt quan trọng để thực thi MIME-type checks cho **script/style requests**, giúp chặn một số tài nguyên được tải dưới media type không phù hợp. Một số browser cũng dùng policy này trong các biện pháp bảo vệ đọc nội dung cross-origin.

**Giới hạn bắt buộc ghi nhớ:**

- `nosniff` **không tự biến HTML do user tạo thành văn bản an toàn** nếu server cố tình trả `text/html`.
- Không bảo đảm mọi top-level navigation/iframe/download đều có hành vi giống script/style subresources.
- Không thay thế `Content-Security-Policy`, output encoding, HTML sanitizer hoặc authorization.
- Không tự chứng minh browser đã chạy hoặc chưa chạy JavaScript; cần test theo context.
- Không có nghĩa mọi HTML injection bị chặn; frontend `innerHTML` vẫn có thể xử lý JSON/text theo cách nguy hiểm.

### 7.3. Matrix theo ngữ cảnh tải

| Ngữ cảnh | Cần xác minh | Vì sao khác nhau |
|---|---|---|
| Top-level navigation tới upload | Trang được render text, HTML, image hay download? | Browser có cơ chế document navigation riêng |
| `<script src="...">` | Media type thực và nosniff behavior | Các kiểm tra strict MIME cho script |
| `<link rel="stylesheet">` | CSS media type và nosniff | Style loader có yêu cầu khác HTML document |
| `<img src="...">` | MIME/bytes là ảnh hợp lệ; SVG embedding policy | Nội dung SVG trong image context có hạn chế khác document |
| `<iframe src="...">` | Loại document và sandbox/CSP | Frame có ngữ cảnh thực thi/navigation |
| `fetch()/XHR` | Response headers và dữ liệu JS đưa vào sink nào | Fetch không tự làm response thành HTML document |
| Download link | `Content-Disposition`, filename, browser download | Tải file khác với inline rendering |
| Cross-origin subresource | CORS/CORP/CORB/ORB hoặc browser policy | Không thay thế kiểm tra quyền server-side |

### 7.4. Ví dụ sai: trả script dưới type `text/plain`

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Content-Type-Options: nosniff

console.log("lab-script");
```

Nếu tài nguyên này được dùng qua `<script src>` trong browser thực thi MIME checks, nó có thể bị chặn vì MIME không phải JavaScript phù hợp. Đây có thể là **lỗi tính năng do Content-Type sai**, không phải một “lỗ hổng XSS” chỉ vì có nosniff.

Cách sửa phải là trả **media type chính xác cho tài nguyên tin cậy**, không phải vô hiệu `nosniff` để browser tự đoán.

## 8. Content-Disposition: hiển thị inline hay buộc tải về?

Header:

```http
Content-Disposition: attachment; filename="report.txt"
```

gợi ý browser tải response như tệp, thay vì mở inline. Đây là kiểm soát hữu ích khi phục vụ nội dung **do user kiểm soát** hoặc định dạng không mong muốn thực thi trong origin ứng dụng.

### 8.1. Chính sách theo loại tài nguyên

| Loại | Hành vi mong muốn | Cách tiếp cận |
|---|---|---|
| API JSON | JS client tiêu thụ | `application/json`, no-store nếu private, nosniff |
| Trang HTML do app sở hữu | Hiển thị như document | `text/html; charset=utf-8`, output encoding + CSP |
| User plain text | Hiển thị text hoặc download | `text/plain` + nosniff; attachment nếu policy cần |
| File upload tùy ý | Download, không chạy trong app origin | `attachment` + media type phù hợp, ưu tiên domain lưu tệp riêng |
| SVG do user upload | Không cho thực thi active content trong app origin | Policy nghiêm hơn: reject/sanitize/rasterize hoặc download riêng |
| Tệp preview tin cậy | Inline nếu thiết kế cho phép | Content-Type chính xác, sandbox/CSP/origin theo threat model |

**Attachment không phải sanitizer.** Người dùng có thể tự mở tệp đã tải trong ứng dụng khác; cũng có hành vi browser khác nhau theo cấu hình. Không đưa tệp HTML không tin cậy dưới cùng origin rồi chỉ dựa một header để bảo vệ tuyệt đối.

### 8.2. Tên tệp cần xử lý đúng

`Content-Disposition` có thể có `filename` và dạng `filename*` để thể hiện tên Unicode theo quy tắc tương ứng. Không xây chuỗi header bằng cách nối trực tiếp tên tệp client cung cấp:

```java
// Mẫu thiếu an toàn: tên do client cung cấp đi thẳng vào header.
response.setHeader(
    "Content-Disposition",
    "attachment; filename=\"" + originalFilename + "\""
);
```

Vấn đề gồm: ký tự đặc biệt, khả năng bị xử lý header không đúng, tên/path nhạy cảm và kết quả download bất ngờ. Dùng **header builder/library** phù hợp, giới hạn độ dài/ký tự tên hiển thị, không sử dụng tên file làm storage path hay ID ủy quyền.

### 8.3. Tách origin phục vụ untrusted uploads

Một kiến trúc có thể:

```text
app.staging.example.test       ← application origin, session auth
files.staging.example.test     ← origin riêng phục vụ file do user tạo

File storage:
  storage key do server sinh
  metadata + owner/tenant policy
  no execution/hosting under app path
  download defaults và restrictive headers
```

**Origin separation** giúp giảm rủi ro một tệp HTML/SVG được diễn giải như document trong origin chính, nhưng cần thêm:

- Không dùng chung session cookies một cách ngoài ý muốn trên toàn domain.
- Domain file không có quyền truy cập nội dung nhạy cảm hoặc APIs của app theo chính sách.
- Authorization/quyền tải file phải được thực thi trước phát nội dung.
- CORS/CORP/CSP được cấu hình theo loại tài nguyên.
- Cache policies không làm lộ nội dung user này cho user khác.
- Signed URLs/capability links phải có thời hạn và scope phù hợp nếu dùng.

**Không coi tách origin là đủ** nếu dùng cookie `Domain=.example.test` trên cả hai host và app tin các nguồn không nên tin.

## 9. Upload/file serving: sai Content-Type có thể thành vấn đề bảo mật

### 9.1. Quy trình an toàn hơn

```mermaid
flowchart TD
    A["Multipart upload\nfilename + claimed Content-Type"] --> B["Authentication + authorization"]
    B --> C["Validation chính sách\ntype, size, extension, content"]
    C --> D["Lưu object bằng key do server sinh\nngoài executable webroot"]
    D --> E["Metadata owner/tenant\nvà allowed use"]
    E --> F["Download request"]
    F --> G["Authorize object\nchoose safe representation"]
    G --> H["Content-Type hợp lệ\nnosniff + disposition"]
    H --> I["Browser xử lý\ntrong origin/context kiểm soát"]
```

Không dùng `Content-Type` do client khai trong upload làm quyết định duy nhất khi **phục vụ lại**. Loại dữ liệu cần được xác minh theo business policy; riêng các định dạng có khả năng active như HTML, SVG, XML, PDF có thể cần chính sách xử lý khác nhau.

### 9.2. Các ví dụ cần review

| Hành vi | Nguy cơ | Kiểm tra đúng |
|---|---|---|
| Upload `note.txt` chứa HTML marker và server trả `text/html` | Có thể tạo document HTML không tin cậy trong app origin | Kiểm MIME thật, text/download behavior |
| Upload SVG được mở trực tiếp qua navigation | Có ngữ cảnh active-document tùy browser | Policy reject/sanitize/serve riêng; browser test |
| JSON endpoint thực trả HTML error page | Frontend parse hỏng; scanner nhầm output | Test cả error status, redirects và response type |
| API nhận `Content-Type: image/png` nhưng bytes không phải PNG | Content type từ client bị tin | File validation ở server |
| File download gắn inline tên lấy từ input | Header/filename handling không đúng | Dùng ContentDisposition builder |
| CDN đoán type theo extension khác backend | MIME không nhất quán theo đường đi | DAST qua final public URL |
| Tệp private bị cache công khai | Lộ giữa user/tenant không do MIME trực tiếp | Cache-Control và authorization test |

### 9.3. Polyglot và bộ phân tích khác nhau

Một tệp có thể bị **nhiều parser** diễn giải thành những định dạng khác nhau. Kiểm tra magic bytes hoặc extension **có ích** nhưng không đủ làm mọi nội dung trở nên an toàn. Với file upload cần:

1. Giới hạn định dạng thực sự cần cho nghiệp vụ.
2. Phân tích/tái tạo (ví dụ rasterize ảnh) nếu phù hợp.
3. Lưu và phục vụ từ môi trường/origin tách biệt.
4. Không cho thực thi code/HTML trong application origin theo policy.
5. Kiểm tra trình duyệt hoặc viewer cuối cùng.
6. Có test regression khi đổi converter, CDN hoặc browser.

## 10. Java/Spring: cấu hình header đúng lớp

### 10.1. API JSON và file download là hai loại response khác nhau

Ví dụ Spring MVC:

```java
@RestController
@RequestMapping("/api")
class ExampleResponseController {
    private final DocumentService documents;

    ExampleResponseController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping(path = "/status", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Map<String, Object>> status() {
        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of("status", "ok"));
    }

    @GetMapping("/documents/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id,
                                      Principal principal) {
        // Phải xác minh caller có quyền với đúng object.
        AuthorizedDownload file = documents.authorizedDownload(id, principal);

        String safeDisplayName = file.safeDisplayName();
        String disposition = ContentDisposition.attachment()
            .filename(safeDisplayName, StandardCharsets.UTF_8)
            .build()
            .toString();

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_OCTET_STREAM)
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition)
            .header("X-Content-Type-Options", "nosniff")
            .cacheControl(CacheControl.noStore())
            .body(file.resource());
    }
}
```

Đoạn trên là **ví dụ cấu trúc**, cần các imports, beans, xử lý lỗi và version Spring phù hợp. `AuthorizedDownload` là kiểu minh họa do dự án tự định nghĩa; nó phải bảo đảm:

- File path/storage key **do server kiểm soát**, không lấy trực tiếp từ URL/filename do client gửi.
- Caller có quyền trên đúng object/tenant.
- `safeDisplayName()` đã giới hạn tên hiển thị hợp lệ và không chứa dữ liệu nhạy cảm.
- Resource được stream hoặc giới hạn kích thước phù hợp; không đọc hết file lớn vào RAM.
- Không vô tình chuyển response sang `text/html` do middleware hoặc error handler.
- Với yêu cầu preview inline hoặc media type khác, có **policy riêng**, không dùng `application/octet-stream` cho mọi tài nguyên bất chấp nhu cầu.

**Content-Disposition và nosniff không sửa được lỗi phân quyền hoặc path traversal**. Đây là những ranh giới độc lập cần test riêng.

### 10.2. Spring Security response headers

Trong nhiều cấu hình Spring Security Servlet hiện đại, các header bảo mật phổ biến, trong đó có `X-Content-Type-Options: nosniff`, được đưa vào theo mặc định. Khi dự án tùy biến header/filter chains, cần kiểm chứng **header thực tế tại response**.

Một ví dụ diễn đạt rõ chủ đích:

```java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated()
        )
        .headers(headers -> headers
            .contentTypeOptions(Customizer.withDefaults())
        );

    return http.build();
}
```

**Không chỉ đọc bean rồi kết luận header có trên mọi response.** Nhiều `SecurityFilterChain` với `securityMatcher`, lỗi do reverse proxy tạo, CDN/static assets ở host khác hoặc filter bị bypass có thể tạo đường response không đi qua chain này. Test cả **2xx, 3xx, 4xx, 5xx và static/download responses** tùy phạm vi.

### 10.3. Response compression trong Spring Boot

Một số phiên bản Spring Boot Servlet hỗ trợ cấu hình như:

```properties
# Chỉ là cấu hình minh họa; xác minh theo Boot/container đang dùng.
server.compression.enabled=true
server.compression.mime-types=application/json,text/css,text/javascript,text/plain
server.compression.min-response-size=2KB
```

Chú ý:

- Giá trị được áp dụng theo **phiên bản Boot/container** và có thể bị proxy/CDN override.
- Danh sách ở đây không mặc nhiên bảo đảm `text/html` không bị nén bởi server/proxy khác.
- Không nên nén toàn bộ response nhạy cảm chỉ vì MIME `text/html` hoặc `application/json` được đưa vào allowlist chung.
- Cần kiểm tra body có secret và attacker-controlled reflection theo **endpoint-specific threat model**.
- Không suy “bật nén” là một security improvement; đây chủ yếu là tính năng **hiệu năng**, có trade-off bảo mật.

### 10.4. Reverse proxy/CDN có thể thay đổi hành vi

Một origin trả `Content-Type: application/octet-stream`, nhưng CDN có rule đoán type từ extension; hoặc origin trả identity nhưng proxy nén response. Kiểm tra đúng đường đi:

```text
Spring service → ingress → reverse proxy → CDN → browser

So:
  Origin response
  Proxy/CDN response
  Browser-observed headers/decoded DOM
```

**Đường phản hồi tới client** là bề mặt DAST quan trọng. Một test gọi trực tiếp container/service có thể không thấy cấu hình phát sinh trên public entrypoint. Ngược lại, khi proxy trả error page khác, phải truy ra lớp nào sinh response trước khi sửa code ứng dụng.

### 10.5. Ví dụ Nginx mang tính minh họa

```nginx
# Chỉ ví dụ về các lớp cấu hình, không phải file production hoàn chỉnh.
server {
    listen 443 ssl;
    server_name staging.example.test;

    # Nén các nội dung phù hợp theo chính sách, không bao gồm
    # mọi response nhạy cảm một cách máy móc.
    gzip on;
    gzip_types text/css application/json application/javascript;

    location /api/private/ {
        # Nếu threat model yêu cầu: tắt nén tại tầng Nginx cho route này.
        gzip off;
        proxy_pass http://app_upstream;
    }
}
```

**Giới hạn quan trọng:** `gzip off` ở Nginx không giải nén một body đã được **upstream nén sẵn**, và CDN phía sau vẫn có thể nén lại. Một cấu hình Nginx cần server TLS thực, upstream, proxy headers và chính sách khác. Với Nginx, `text/html` có thể nằm trong nhóm được nén mặc định khi `gzip on`; đừng suy từ `gzip_types` rằng chỉ có ba type được nén. Phải xác minh **wire response cuối** của route nhạy cảm.

## 11. Kiểm thử bằng HTTP client: quan sát header, không đánh lừa mình

### 11.1. Hai request so biến thể nén

Trên môi trường test đã được phép:

```bash
# Đề nghị response identity nếu server hỗ trợ.
curl --silent --show-error \
  -H "Accept-Encoding: identity" \
  -D - -o /dev/null \
  "https://staging.example.test/api/status"

# Đề nghị gzip; curl tự giải nén khi dùng --compressed.
curl --silent --show-error --compressed \
  -H "Accept-Encoding: gzip" \
  -D - -o /dev/null \
  "https://staging.example.test/api/status"
```

Cần đọc:

- `Content-Type` có đúng representation?
- `Content-Encoding` có phản ánh body encoded không?
- `Vary: Accept-Encoding` có phù hợp với cache/negotiation?
- Có redirect/proxy error không?
- Response đã được trả cho đúng principal/endpoint?
- Có đủ điều kiện rủi ro nén dữ liệu nhạy cảm trong trường hợp đang review không?

**Cảnh báo về test:** `--compressed` khiến curl thương lượng và **tự giải nén response**. Kích thước file output do curl tạo có thể là kích thước **sau giải nén**; không suy ra compressed length trực tiếp từ bytes ở output này. Muốn so bytes truyền, cần quan sát ở tầng wire/proxy có hỗ trợ.

### 11.2. Không chỉ dùng HEAD

```bash
curl --head "https://staging.example.test/api/status"
```

HEAD hữu ích để xem metadata nếu server hỗ trợ đúng, nhưng không có body. Một response HEAD khác GET về compression/headers trong triển khai thực tế cần được điều tra; **không dùng HEAD làm bằng chứng duy nhất** cho MIME sniffing hoặc giải nén thành công.

### 11.3. Dùng `Content-Type` và parser cùng nhau

Ví dụ API kỳ vọng JSON:

```javascript
const response = await fetch("/api/status", { credentials: "include" });
const contentType = response.headers.get("content-type") || "";

if (!contentType.toLowerCase().startsWith("application/json")) {
  throw new Error("Unexpected media type");
}

const payload = await response.json();
if (payload.status !== "ok") {
  throw new Error("Unexpected response data");
}
```

Đây là kiểm chứng format **ở client**, không thay cho bảo mật server. Với JSON vendor media types như `application/problem+json` hoặc `application/vnd.example+json`, application policy phải mở rộng danh sách hợp lệ. Một trang login HTML sau redirect có thể phá JSON parse — cần phân loại là **AUTH/REDIRECT** trước khi gọi lỗ hổng MIME.

### 11.4. Header browser thấy có thể khác proxy thấy

Browser/fetch thường xử lý content encoding tự động và có các giới hạn đọc header khi gọi cross-origin. Proxy DAST nhìn request/response HTTP, còn JS dùng `fetch` có thể nhận body **đã giải nén** và headers bị giới hạn bởi CORS.

Vì thế, với câu hỏi “trên wire có gzip không?”, dùng network/proxy evidence. Với câu hỏi “HTML upload được trình duyệt parse thành DOM không?”, dùng browser evidence. Một công cụ đơn lẻ hiếm khi chứng minh hết cả hai.

## 12. Browser test với marker HTML vô hại

### 12.1. Fixture để kiểm MIME interpretation

Tạo tệp giả:

```text
Tên file: qa-note.txt
Nội dung:
<strong data-qa-marker="mime-427">LAB_MIME_427</strong>
```

Dấu `strong` là HTML markup **vô hại**. Mục tiêu là phát hiện nội dung **có bị parse như HTML** hay chỉ hiển thị dạng text, không thực thi mã.

Chuẩn bị hai route trong lab:

```text
GET /lab/plain-note
  Content-Type: text/plain; charset=utf-8
  X-Content-Type-Options: nosniff
  Body: <strong data-qa-marker="mime-427">LAB_MIME_427</strong>

GET /lab/html-note
  Content-Type: text/html; charset=utf-8
  X-Content-Type-Options: nosniff
  Body: <strong data-qa-marker="mime-427">LAB_MIME_427</strong>
```

**Chỉ dùng trong môi trường do nhóm sở hữu.** Nếu trình duyệt mở `/lab/plain-note` như text, marker không được tạo thành phần tử `strong` như nội dung HTML app. Với `/lab/html-note`, việc tạo element là hành vi dự kiến của `text/html`; không gán nhãn “XSS confirmed” chỉ vì marker vô hại được parse.

### 12.2. Kiểm bằng Playwright

```javascript
import { test, expect } from "@playwright/test";

test("plain text route does not interpret HTML markup", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/plain-note");

  // Positive control: marker thực sự có trong nội dung hiển thị.
  const visibleText = await page.locator("body").innerText();
  expect(visibleText).toContain("LAB_MIME_427");

  // Không được tạo HTML node do user markup trong plain-text context.
  await expect(
    page.locator('[data-qa-marker="mime-427"]')
  ).toHaveCount(0);
});

test("HTML route parses harmless markup in the lab", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/html-note");

  // Đối chứng cho thấy cùng bytes được diễn giải khác khi là text/html.
  await expect(
    page.locator('[data-qa-marker="mime-427"]')
  ).toHaveCount(1);
});
```

**Điều test chứng minh:** sự khác biệt trong browser/build cụ thể của hai route lab. **Điều chưa chứng minh:** browser nào cũng xử lý như nhau, mọi file upload an toàn, hoặc code execution xảy ra. Trên browser có chế độ trình bày text/plain khác, cần đối chiếu DOM thực và kỳ vọng tương ứng.

### 12.3. Kiểm download behavior tách khỏi MIME

Nếu ứng dụng có nút “Download lab file”:

```javascript
test("untrusted file is downloaded instead of inline-rendered", async ({ page }) => {
  await page.goto("https://staging.example.test/lab/download-page");

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download lab file" }).click();
  const download = await downloadPromise;

  expect(download.suggestedFilename()).toBe("qa-note.txt");
});
```

Test giả định có UI và endpoint lab tương ứng. Cần bổ sung HTTP assertion về `Content-Disposition: attachment` và `Content-Type`; **download event không chứng minh header đúng trên mọi browser**. Nếu link có thuộc tính `download` ở frontend, event có thể đến từ thuộc tính này chứ không phải header; muốn kiểm server policy phải gọi endpoint riêng hoặc loại yếu tố frontend đó trong bài test phù hợp.

### 12.4. Xác minh response header bằng API test

```javascript
test("download endpoint declares defensive response headers", async ({ request }) => {
  const response = await request.get(
    "https://staging.example.test/lab/download/qa-note.txt"
  );

  expect(response.status()).toBe(200);

  const headers = response.headers();
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["content-disposition"]).toContain("attachment");
  expect(headers["content-type"]).toContain("application/octet-stream");
});
```

Cần đổi type theo **download policy cụ thể**; ví dụ này giả định `application/octet-stream`. Nếu trả file `text/plain` với attachment theo chính sách, đó vẫn có thể là cấu hình đúng. Với file private, test cần auth và authorization; không hardcode token thật trong source.

## 13. ZAP/DAST: đo cả header và hành vi

### 13.1. Phân biệt các chế độ quan sát

| Công cụ/điểm nhìn | Có thể quan sát | Giới hạn cần nhớ |
|---|---|---|
| ZAP proxy/history | HTTP headers, status, URL, body decoded/encoded tùy cấu hình | Không tự biết ngữ cảnh client sẽ dùng response |
| ZAP passive scan | Dấu hiệu header thiếu/khác policy từ traffic đã thấy | Không chứng minh mọi route/status đã được thăm |
| ZAP active scan | Thử biến thể request trong scope | Có thể gây side effect; không tự kiểm mọi browser context |
| Browser DevTools/network | Header từ final response, decoded content, redirect chain | Không mặc định giữ chứng cứ tự động/đầy đủ |
| Playwright/Selenium | Điều hướng, download event, DOM và kết quả render | Không cho thấy toàn bộ wire-level compression mặc định |
| Semgrep/CodeQL | Config/header setters, file-serving code, nguồn dữ liệu | Không tự biết proxy/CDN cuối thực sự sửa gì |
| API integration test | Status/header/body theo hợp đồng | Không thay browser MIME parsing test |

### 13.2. Scope contract cho DAST

```yaml
service: document-portal
environment: staging
origin: https://staging.example.test
allowedRoutes:
  - GET /api/status
  - GET /api/private/report
  - GET /uploads/qa-note.txt
  - GET /downloads/qa-note.txt
  - GET /lab/plain-note
  - GET /lab/html-note
identities:
  - anonymous
  - qa-viewer-alpha
restrictions:
  - no-production
  - no-third-party-active-scan
  - no-large-compression-workload
  - no-secret-extraction-tests
  - fixture-only
```

Đây là **mẫu hợp đồng phạm vi**, không phải cấu hình ZAP Automation Framework được hỗ trợ nguyên xi. Với endpoint private phải chứng minh scanner đã đăng nhập và truy cập đúng representation; không lấy HTML `/login` trả `200` để kết luận JSON/report type sai.

### 13.3. Đọc đúng cảnh báo `nosniff`

Nếu ZAP phát hiện thiếu `X-Content-Type-Options` trên một response:

1. Xác minh **URL, status, header, endpoint owner và lớp trả response**.
2. Có phải response từ Spring app, CDN/static host hay reverse proxy error page không?
3. Trình duyệt tải nó như script, style, document, image, fetch hay download?
4. Response có dữ liệu không tin cậy có thể bị diễn giải sai loại không?
5. Các response tương tự ở nhiều host/status có được bảo vệ không?
6. Kiểm setting Spring Security/proxy và thực thi bản sửa; không đóng finding chỉ vì có code config mà runtime thiếu header.
7. Nếu response là một loại tài nguyên không chịu rủi ro đáng kể theo policy, ghi severity/exception **có căn cứ**.

**Thiếu header là một finding cấu hình**, chưa tự chứng minh có executable XSS. Ngược lại, nếu browser diễn giải file user-controlled như HTML trong app origin, phải điều tra rủi ro ngay cả khi `nosniff` đã có.

### 13.4. DAST baseline không đủ cho các ngữ cảnh bị thiếu

Nếu crawler chỉ khám phá `/index.html` mà không truy cập upload/download endpoints, báo cáo không nói gì về MIME handling của các endpoint này. Nếu chỉ có request `HEAD`, không thể chứng minh browser đã nhận và parse body đúng. Cần **seed route, API contract, authenticated URL, file fixture và browser test**.

### 13.5. Không active fuzz vào endpoint upload/convert tùy tiện

Một số scanner có thể thử upload nhiều định dạng, gửi archive lớn hoặc tạo output file. Không cho generic active scan tác động endpoint xử lý tệp nếu chưa có isolation, giới hạn quota và cleanup. Với MIME/sniffing, thường **request chuẩn tới fixture giả** và browser assertions đã đủ để đánh giá cấu hình, không cần nội dung nguy hiểm.

## 14. Ma trận kiểm tra bắt buộc

Đối với từng loại response quan trọng, ghi **route, status, identity, Content-Type, Content-Encoding, nosniff, disposition, cache và browser behavior**.

| ID | Test | Expected | Bằng chứng |
|---|---|---|---|
| `CFG-01` | JSON API thành công | JSON type đúng, body parse được | Headers + JSON parser |
| `CFG-02` | JSON API chưa đăng nhập | Error/redirect theo contract; không nhận private JSON | Principal + chain |
| `CFG-03` | JSON API lỗi 4xx/5xx | Format/error không rò stack/secret | Headers + sanitized body |
| `CFG-04` | Plain text user fixture | Không bị parse như HTML | Browser DOM marker |
| `CFG-05` | HTML lab fixture | Browser parse theo text/html có chủ đích | DOM positive control |
| `CFG-06` | User file download | Attachment behavior + policy MIME | Header + browser download |
| `CFG-07` | JS/CSS static assets | Media type đúng, nosniff không phá tính năng | Browser load console + network |
| `CFG-08` | SVG upload | Không thực thi active content trong app origin theo policy | Browser context tests/serve policy |
| `CFG-09` | gzip/identity negotiation | Representation phù hợp, decoded body đúng | Proxy headers + client parser |
| `CFG-10` | Cache variant | `Vary`/cache controls đúng | Two requests, cache evidence |
| `CFG-11` | Sensitive reflected response | Rà điều kiện side-channel, nén theo policy | Threat model + end-to-end headers |
| `CFG-12` | 304/204/HEAD | Body/headers theo semantics | Protocol-aware assertions |
| `CFG-13` | Reverse proxy error | Header/MIME của error page theo chính sách | Request qua final origin |
| `CFG-14` | Signed/private download | Owner/tenant authorization và cache | A/B fixture, response ownership |
| `CFG-15` | Browser fetch → DOM | Không chèn JSON/text bằng HTML sink | Frontend SAST + browser test |
| `CFG-16` | HTTP/2/3 | Không nhầm framing/header compression với gzip body | Protocol/network evidence |

Với mỗi case, phân biệt **PASS**, **FAIL**, **INCONCLUSIVE**, **NOT_RUN** và **COVERAGE_GAP**. Không tự chuyển `NOT_RUN` sang PASS vì ZAP báo 0 alerts.

## 15. Kiểm tra MIME và nén theo status code, không chỉ HTTP 200

Một hệ thống có thể cấu hình header đúng cho `200` nhưng sai trên đường lỗi, redirect hoặc static hosting.

### 15.1. Ma trận trạng thái

| Response | Điều cần kiểm | Cạm bẫy |
|---|---|---|
| `200 OK` | Type đúng, body đúng, content coding đúng | 200 từ trang login bị nhầm với API JSON |
| `201 Created` | Response format của create endpoint | Body lỗi hoặc URL tham chiếu sai |
| `204 No Content` | Không có content; cache/header theo policy | Yêu cầu gzip body không tồn tại |
| `206 Partial Content` | Range và representation semantics | Lấy compressed length so với decoded data |
| `301/302/303/307/308` | `Location` và origin cuối | Chỉ nhìn initial URL, bỏ host bên thứ ba |
| `304 Not Modified` | Revalidation/cache metadata | Khẳng định thiếu body là lỗi encoding |
| `401/403` | Không rò dữ liệu; response đúng hợp đồng | Chỉ thấy bị chặn và kết luận MIME không có lỗ hổng |
| `404` | App/framework/proxy error type | HTML error bị API client coi JSON |
| `500/502/503` | Error body và headers không lộ stack/secret | Proxy tạo response, không qua security filter |

Với Content-Type khác giữa các tầng, cần biết **ai sinh response**. Ví dụ Spring Security đưa `nosniff` cho response do app tạo, nhưng một CDN trả `503 text/html` tự sinh có thể không có header đó. Sửa phải ở lớp phù hợp.

## 16. Cross-origin response: CORS, CORP và browser protections

MIME sniffing không đứng riêng: browser có những chính sách cross-origin nhằm giới hạn kiểu tài nguyên được tải hoặc đọc. Cần phân biệt chính sách thay vì coi mọi header “cross-origin” tương đương.

### 16.1. CORS không xác thực user

`Access-Control-Allow-Origin` cùng các header CORS khác cho phép browser quyết định JavaScript của origin nào có thể **đọc response** trong trường hợp phù hợp. CORS **không thay** authentication/authorization ở server và không nên được dùng như biện pháp duy nhất để bảo vệ tài liệu private.

Nếu response cho phép credentials, cấu hình wildcard và giá trị origin phải tuân theo quy tắc browser/CORS; không phản chiếu bất kỳ `Origin` nào theo yêu cầu mà không kiểm allowlist.

### 16.2. CORP, COEP, CORB/ORB có bối cảnh riêng

- `Cross-Origin-Resource-Policy` (CORP) có thể hạn chế các ngữ cảnh tải tài nguyên cross-origin nhất định.
- `Cross-Origin-Embedder-Policy` (COEP) điều phối chính sách nhúng tài nguyên theo chế độ hỗ trợ.
- **CORB/ORB** là các cơ chế bảo vệ trong browser nhằm ngăn một số loại response nhạy cảm bị lộ qua cross-origin subresource loading; hành vi phụ thuộc browser/context.

Những cơ chế này **không biến một JSON API thiếu authorization thành an toàn**. Đồng thời có thể làm hỏng việc embed ảnh/fonts hợp lệ nếu policy đặt quá chặt, vì vậy cần test cả chức năng và bảo mật.

### 16.3. CORS và MIME không sửa DOM XSS

Một frontend cùng origin có thể gọi JSON API hợp lệ rồi chèn trường user-controlled vào `innerHTML`. CORS cho phép request, `Content-Type: application/json` đúng, `nosniff` đúng, nhưng **DOM XSS vẫn có thể tồn tại**. SAST cần rà source→sink, browser DAST cần kích hoạt đúng route/interaction.

### 16.4. CSP và iframe sandbox

- **CSP** có thể giới hạn thực thi script và nguồn tài nguyên theo directive; là defense in depth cho HTML/DOM injection.
- `sandbox` của iframe giúp cô lập nội dung được nhúng nếu sử dụng đúng các flags; không gắn bừa `allow-scripts`/`allow-same-origin` khi không hiểu mô hình.
- Các policy này cần browser tests và phiên bản thực tế. Chúng không thay cho MIME type/Content-Disposition và storage origin đúng.

## 17. SAST: tìm nơi gán header, lưu file và biến đổi response

SAST (Semgrep/CodeQL) không chỉ tìm “có một header” mà cần điều tra **request source → file/content generation → response sink → framework/proxy layer**.

### 17.1. Các điểm code quan trọng

| Tầng | Dấu hiệu trong code/config | Câu hỏi |
|---|---|---|
| Spring Controller | `ResponseEntity`, `produces`, `HttpServletResponse.setContentType` | Nội dung và Content-Type có khớp nhau? |
| File upload | `MultipartFile.getContentType`, `getOriginalFilename` | Client metadata có bị tin trực tiếp? |
| File download | `Resource`, `ContentDisposition`, `Content-Type` | Có auth/attachment/nosniff/root containment? |
| Static resources | `ResourceHandlerRegistry`, SPA asset pipeline | JS/CSS đúng type, có response headers? |
| Error handlers | `@ControllerAdvice`, proxy fallback | JSON error có bị trả HTML không? |
| Spring Security | `headers().contentTypeOptions(...)` | Chain thực nào áp dụng? Header có bị tắt? |
| Boot compression | `server.compression.*` | Loại response nào bị nén, có secret+reflection? |
| Reverse proxy | Nginx/ingress/CDN rules trong phạm vi được cấp quyền | Có rewrite MIME/nén lại hoặc bỏ header? |
| Frontend | `innerHTML`, `dangerouslySetInnerHTML`, `v-html` | JSON/text được biến thành HTML hoạt động? |
| Cache | `Vary`, `Cache-Control`, CDN behavior | Response private hoặc variant có bị chia sẻ sai? |

**SAST nhìn code/config** có thể phát hiện một pattern đáng ngờ, nhưng không tự thấy CDN override, actual browser navigation hoặc full compression side-channel conditions. Vì vậy cần DAST/runtime evidence.

### 17.2. Rule Semgrep audit Content-Type

Một rule minh họa tìm assignment vào `text/html` trong Servlet response:

```yaml
rules:
  - id: java-review-inline-html-response
    languages: [java]
    severity: WARNING
    message: >
      Rà soát HTML response: nội dung có do người dùng kiểm soát,
      đã output-encode/sanitize đúng hay cần text/download?
    pattern: $RESPONSE.setContentType("text/html")
```

Đây là **pattern cho code review**, không phải rule chứng minh XSS. Nó có thể:

- Gắn cờ HTML page hợp lệ và được render an toàn (false positive đối với cáo buộc lỗ hổng).
- Bỏ sót `ResponseEntity.contentType(...)`, template/view resolver, Kotlin hoặc config CDN.
- Bỏ sót overload có `charset` hoặc constant `MediaType.TEXT_HTML_VALUE`.
- Không biết dữ liệu có do attacker điều khiển hay HTML đã được encode đúng.

Muốn nâng chất lượng, thêm sources (upload metadata, user input, filename), propagators, sinks (response/body/header) và các guard/allowlist được mô hình hóa theo **ngữ cảnh thực**. Đừng coi một method tên `sanitize` tự đủ loại khỏi finding.

### 17.3. Rule audit cách gán filename

```yaml
rules:
  - id: java-review-raw-content-disposition
    languages: [java]
    severity: WARNING
    message: >
      Kiểm tra filename/header construction; dùng builder và
      xác minh dữ liệu từ client có được chuẩn hóa đúng không.
    pattern: $RESPONSE.setHeader("Content-Disposition", $VALUE)
```

Rule này cũng chỉ tạo **review candidates**; một `$VALUE` hằng hoặc được builder tạo đúng có thể hoàn toàn hợp lệ. Việc không match không chứng minh không có lỗi download, vì có nhiều APIs đặt header khác.

### 17.4. CodeQL: trace trường hợp MIME confusion

Một ý tưởng phân tích mã (không khẳng định query pack mặc định nào cũng có):

```text
Source:
  MultipartFile.getOriginalFilename()
  MultipartFile.getContentType()
  RequestParameter / database-stored user content

Propagation:
  upload metadata / service / storage / ContentType resolver

Response sinks:
  HttpServletResponse.setContentType
  ResponseEntity.header(Content-Disposition)
  File/resource streaming
  UI raw-HTML rendering

Guards:
  validated allowed media type
  server-controlled storage key
  download/attachment policy
  output encoding and browser context
```

CodeQL cho Java/JavaScript có hỗ trợ AST/dataflow/taint phù hợp, nhưng **không biết đầy đủ browser MIME behavior và CDN config** nếu thiếu dữ liệu ngoài code. Query phù hợp với tổ chức có thể cần custom models cho Spring MVC, reverse proxy và thư viện upload.

### 17.5. Đánh giá BREACH bằng static review đúng cách

Một static scan tìm `server.compression.enabled=true` hoặc `gzip on` **không đủ để kết luận** có compression oracle. Cần điều tra **response body chứa secret** và **reflection/attacker control trong cùng response**, cùng cơ chế truyền cuối cùng, quyền kích hoạt và khả năng quan sát kích thước.

SAST có thể chỉ ra endpoint có token trong HTML + reflection input hoặc template có cả hai nguồn, nhưng DAST thường chỉ giúp xác minh **compression policy** và response behavior trong sandbox; không nên thực hiện thử nghiệm rút trích bí mật thật.

## 18. Triage false positive, false negative và coverage gap

### 18.1. False positive thường gặp

**Case A — ZAP báo “nén thiếu”.** Endpoint trả ảnh PNG hoặc response chỉ vài bytes, đã nén sẵn hoặc không đáng nén. Đây có thể là khuyến nghị hiệu năng không áp dụng, **không tự là lỗ hổng bảo mật**.

**Case B — Rule Semgrep báo `setContentType("text/html")`.** Endpoint là trang HTML được server tạo với template escaping đúng, không render dữ liệu không tin cậy sai ngữ cảnh. Pattern audit không đủ chứng minh XSS.

**Case C — Thiếu `nosniff` trên response khác context.** Một static export hoặc browser download từ origin cô lập có thể có risk profile thấp hơn script/style. Phải đánh giá chính sách toàn cục và browser context trước khi gắn severity; không đóng tự động vì “chỉ là file”.

**Case D — SVG được xem như ảnh trong `<img>`.** Script execution bị hạn chế trong ngữ cảnh ảnh ở browser hiện đại, khác với điều hướng SVG như document. Không đánh đồng mọi SVG MIME với “confirmed script execution”.

**Case E — `Content-Length` nhỏ hơn body sau giải nén.** Đây là hành vi có thể **đúng** khi encoded representation được nén. Không coi chênh lệch này là response splitting.

### 18.2. False negative/coverage gap

**Case F — Spring Security có nosniff nhưng CDN error page không có.** SAST đọc cấu hình app và kết luận có header, nhưng response thực do CDN sinh không qua chain.

**Case G — DAST chỉ gửi HEAD.** Không quan sát bytes/body và browser rendering; không xác minh được MIME sniffing.

**Case H — Upload endpoint ngoài Context.** ZAP báo 0 findings nhưng chưa bao giờ tải `/uploads/qa-note.txt`, nên đây là **coverage gap**.

**Case I — Chỉ xem header, không mở browser.** Response `text/html` chứa user markup trong app origin nhưng scanner không điều hướng tới route; thiếu browser-context check.

**Case J — Nén bị tắt ở ứng dụng nhưng được bật lại ở CDN.** SAST pass; kiểm thử trực tiếp service pass; public response vẫn nén.

**Case K — API trả JSON, JS dùng innerHTML.** MIME type đúng khiến header scanner xanh, nhưng DOM XSS ở lớp frontend không được kiểm tra.

### 18.3. Quy tắc phân loại

| Trạng thái | Khi nào dùng |
|---|---|
| `PASS` | Đúng build, route, principal, representation và browser context; các assertions đã chạy |
| `FAIL_CONFIRMED` | Có bằng chứng trái policy với file/route test: render HTML ngoài ý định, MIME/nén sai gây tác động hoặc lỗi bảo mật đã xác minh |
| `REVIEW_REQUIRED` | Header/pattern đáng ngờ nhưng thiếu ngữ cảnh để xác định tác động |
| `FALSE_POSITIVE` | Cáo buộc cụ thể bị bác bằng evidence và policy rõ |
| `INCONCLUSIVE` | Response/body/proxy/browser hoặc auth không đủ để đánh giá |
| `NOT_RUN` | Test không chạy hoặc bị skip có lý do |
| `COVERAGE_GAP` | Route, status, content type, identity hoặc browser context bắt buộc bị bỏ |
| `AUTH_NOT_VERIFIED` | Scanner chưa chứng minh principal cho response private |

Đối với “lộ dữ liệu qua compression”, nếu chỉ quan sát `gzip` mà không xác nhận điều kiện threat model, dùng **REVIEW_REQUIRED** thay vì confirmed vulnerability.

## 19. CI/CD: chất lượng không chỉ là số lượng header

### 19.1. Pipeline đề xuất

```mermaid
flowchart TD
    A["PR/commit"] --> B["SAST Semgrep/CodeQL\nheader setters, upload/download,\nconfig, DOM sinks"]
    A --> C["Build + unit/integration tests\ncontent types, response formats"]
    C --> D["Deploy staging\nproxy/CDN test config"]
    D --> E["Seed fixtures\nplain text, HTML marker, JSON,\nSVG policy, private download"]
    E --> F["HTTP client tests\nAccept-Encoding, Content-Encoding,\nVary, nosniff, cache"]
    E --> G["Browser tests\nnavigation, image/script/style,\ndownload, DOM"]
    F --> H["Evidence so với policy\nroute/status/identity"]
    G --> H
    B --> I["Triage code findings"]
    H --> J["Coverage và risk gate"]
    I --> J
    J --> K["Đánh giá PASS/FAIL/INCONCLUSIVE\ncleanup + artifacts redact"]
```

### 19.2. Phân tầng kiểm tra

| Thời điểm | Công việc | Điều kiện không được bỏ qua |
|---|---|---|
| Mỗi PR | SAST về upload/header/DOM sinks, unit test media type | Không có source files quan trọng bị bỏ scan mà không ghi |
| Build integration | API JSON và download behavior bằng MockMvc | Cả 2xx và error paths đúng policy |
| Preview/staging | Response qua proxy/ingress/CDN | Header/nén được kiểm **tại final origin** |
| Browser CI | Text vs HTML marker, script/style load, download | Test có positive controls và browser version |
| DAST pre-release | ZAP Context/auth/route scope | Không tự chuyển thiếu route thành 0 finding an toàn |
| Theo lịch | Browser matrix, CDN rule changes, sensitive endpoint compression review | Mọi exception được xem lại |

### 19.3. Quality gate hai phần

**Trục A — Integrity/coverage:**

- Đúng build/commit và final host.
- Inventory response route × status × content type × auth đã có.
- JSON/script/style/static assets/download/error pages đều được kiểm theo phạm vi.
- Browser navigation và download tests thật sự chạy.
- Content-Encoding/Content-Type không mâu thuẫn với decoded representation.
- Header `nosniff` và disposition được xét theo policy.
- Cache variant và dữ liệu private không bị dùng chung sai.
- Không có request active ngoài scope.
- Những test thiếu có `NOT_RUN`/`COVERAGE_GAP` và owner.

**Trục B — Security findings:**

- Không có confirmed unsafe inline rendering từ untrusted upload theo policy.
- Không có confirmed unauthorized file access/cache leak.
- Có triage cho response compression với secret + attacker-controlled reflection khi liên quan.
- SAST findings được map tới route/config và runtime evidence.
- `REVIEW_REQUIRED` không bị xóa để đạt “0 critical”.
- Thay đổi proxy/CDN/Boot version tạo test hồi quy trước release.

### 19.4. Mẫu báo cáo CI

```yaml
assessment:
  service: portal-api
  environment: staging
  buildId: preview-427
  commit: abc1234
  publicOrigin: https://staging.example.test
  policyVersion: header-and-download-policy-v2

sast:
  engines: [Semgrep, CodeQL]
  pathsReviewed: [controllers, file-storage, frontend-renderers]
  scopeVerified: true
  candidatesReviewed: true

httpChecks:
  - id: CFG-01
    route: GET /api/status
    expectedType: application/json
    decodedBodyParsed: true
    status: PASS
  - id: CFG-06
    route: GET /downloads/qa-note.txt
    expectedDisposition: attachment
    expectedNosniff: true
    status: PASS
  - id: CFG-11
    route: GET /api/private/report
    threatModel: secret-and-user-reflection
    finalProxyCompressionChecked: false
    status: NOT_RUN

browserChecks:
  - id: CFG-04
    route: GET /lab/plain-note
    markerRenderedAsHtml: false
    positiveControl: PASS
    status: PASS

coverage:
  requiredCases: 16
  executedCases: 15
  missingCases: 1
  scopeVerified: false

decision:
  securityReview: INCONCLUSIVE
  reason: sensitive endpoint compression check pending
evidence: redacted/response-representation-report.json
```

Đây là **báo cáo minh họa**, không phải kết quả thực thi. Không lưu cookie, token, response secret, tệp người dùng hoặc raw private HTML vào artifact CI. Các trường số lượng cần được sinh từ test results, không nhập tay để làm đẹp dashboard.

## 20. Bài tập thực hành và đáp án định hướng

### Bài 1 — Đọc header chính xác

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
X-Content-Type-Options: nosniff
```

**Câu hỏi:** Body trên wire là JSON rõ hay bytes gzip? Browser/fetch đọc `response.json()` sau bước gì? `nosniff` có ngăn code JS chèn dữ liệu JSON vào `innerHTML` không?

**Gợi ý:** Body là gzip-encoded representation; browser giải nén trước khi parse JSON. `nosniff` không ngăn một DOM sink nguy hiểm do frontend chủ động dùng.

### Bài 2 — Kiểu nội dung sai trên tệp văn bản

Tệp `qa-note.txt` chứa marker HTML vô hại; download endpoint trả `Content-Type: text/html` và cho điều hướng inline.

**Yêu cầu:** Phân loại rủi ro và đề xuất thay đổi.

**Gợi ý:** Browser có thể parse file thành HTML document cùng origin. Nếu policy chỉ cho text/download, dùng `text/plain` hoặc `application/octet-stream` với `attachment` theo mục đích, `nosniff`, storage/serve origin riêng; test browser DOM. Không nói đã có XSS executable chỉ vì `strong` được tạo.

### Bài 3 — Header đã có nhưng vẫn không an toàn

Endpoint trả `X-Content-Type-Options: nosniff` và `Content-Type: text/html`, body là HTML do user upload.

**Câu hỏi:** `nosniff` đã giải quyết an toàn chưa?

**Gợi ý:** Chưa. Header không “sanitizes” HTML được khai báo rõ là HTML. Phải thiết kế chính sách file, download/isolated origin, sanitization nếu cần preview và CSP như lớp bổ sung.

### Bài 4 — BREACH hay chỉ là gzip?

Một trang HTML tĩnh public được nén. Một trang khác chứa CSRF token giả lập và reflection của query do caller kiểm soát trong cùng body nén.

**Yêu cầu:** Phân loại hai threat models, nêu bằng chứng còn thiếu và các biện pháp giảm thiểu.

**Gợi ý:** Trang public tĩnh không đủ điều kiện secret+reflection. Trang thứ hai đáng review compression side-channel, nhưng cần xem khả năng kích hoạt/quan sát thực và response cuối. Có thể tách secret/input hoặc tắt nén có chọn lọc; không trích xuất token thật trong test.

### Bài 5 — DAST báo thiếu nén

ZAP phát hiện ảnh PNG 800 byte không có gzip và một JSON private endpoint lớn có gzip.

**Câu hỏi:** Có nên bật gzip cho mọi response để loại finding?

**Gợi ý:** Không. PNG nhỏ/đã nén thường không cần gzip; JSON private cần xét có secret cùng attacker-controlled reflection hay không. Nén là trade-off hiệu năng/bảo mật, không phải security header bắt buộc.

### Bài 6 — Proxy sinh HTML error

API Spring có `@GetMapping(produces="application/json")`, nhưng qua CDN khi lỗi `502` trả HTML. Frontend gọi `response.json()` và thất bại.

**Yêu cầu:** Tìm lớp tạo response và đề xuất kiểm tra.

**Gợi ý:** Test final public URL, status, Content-Type, redirect/error bodies, CDN/proxy response; parser cần xử lý non-JSON error. Không sửa đơn giản bằng cách đặt `nosniff` ở controller nếu response không đi qua app.

### Bài 7 — Phân biệt Content-Encoding và chunked

Response HTTP/1.1 có `Transfer-Encoding: chunked` nhưng không có `Content-Encoding`.

**Câu hỏi:** Có thể kết luận body đã nén không? Cần nhìn gì?

**Gợi ý:** Không. Chunked nói về framing; body có thể là JSON rõ. Xem representation bytes/Content-Encoding và client decode. Với HTTP/2/3 không dùng chunked giống HTTP/1.1.

### Bài 8 — Kiểm download bằng browser

Một file API trả `attachment`, trang UI chứa link có thuộc tính `download`. Playwright thấy download event.

**Câu hỏi:** Điều này có chứng minh server header đúng không?

**Gợi ý:** Chưa. Link frontend có thể kích hoạt download; kiểm header bằng request trực tiếp và browser behavior riêng, xác minh URL cuối, MIME và origin.

### Bài 9 — Content-Type upload do client cung cấp

Một client gửi file tên `invoice.png`, khai `Content-Type: image/png`; nội dung bytes không phải PNG. Server lưu và phát lại theo type client khai.

**Yêu cầu:** Phân tích nguồn tin cậy và các phép kiểm.

**Gợi ý:** Filename và upload Content-Type không đáng tin; server kiểm allowed format/content, lưu storage key do server tạo, tách origin, trả type/disposition theo policy; test cả file sai type và file hợp lệ.

### Bài 10 — Thiết kế gate

Một release có 20 response cases bắt buộc, ZAP thấy 14, browser tests chạy 10; hai test private download mất auth. Báo cáo 0 high alerts.

**Câu hỏi:** Được đánh “response security PASS” chưa?

**Gợi ý:** Không. Coverage, auth verification và browser behavior chưa đủ. Ghi `AUTH_NOT_VERIFIED`, `COVERAGE_GAP`, test chưa chạy; bổ sung fixture và đúng identity trước khi kết luận.

## 21. Checklist vận hành trước khi kết luận

- [ ] Có quyền kiểm thử URL/môi trường, tài khoản, file fixtures và proxy/CDN liên quan.
- [ ] Đã xác nhận đúng build/commit và final public origin mà browser dùng.
- [ ] Đã phân biệt Content-Type, charset, Content-Encoding, Accept-Encoding, Transfer-Encoding, Content-Disposition.
- [ ] Đã kiểm JSON/HTML/CSS/JS/image/download có media type hợp lý và decoded body tương ứng.
- [ ] Đã thử cùng route với Accept-Encoding phù hợp (identity/gzip khi được hỗ trợ).
- [ ] Đã xác minh Content-Encoding khớp bytes cuối và không nhầm Content-Length sau giải nén.
- [ ] Đã kiểm `Vary: Accept-Encoding` khi negotiation ảnh hưởng cache; cache private theo policy.
- [ ] Không báo nén thiếu là lỗ hổng nếu không có threat model cụ thể.
- [ ] Đã review response chứa secret + attacker-controlled reflection trong cùng nén.
- [ ] Không thử rút trích token/secret thật để kiểm side-channel.
- [ ] Đã xem `Content-Type` trên 2xx, 3xx, 4xx, 5xx cùng error pages do proxy/CDN tạo.
- [ ] Đã kiểm `X-Content-Type-Options: nosniff` trên các response cần bảo vệ.
- [ ] Không coi nosniff là sanitizer HTML hoặc thay thế CSP/authorization.
- [ ] Đã phân biệt navigation, script, style, image, iframe, fetch và download contexts.
- [ ] Đã thử plain text marker như text và HTML marker như HTML **chỉ trong lab**.
- [ ] Đã kiểm file uploads không tin client MIME/filename và không chạy trong app origin.
- [ ] Đã xét SVG/HTML/polyglot, tách origin và quyền download/preview theo policy.
- [ ] `Content-Disposition` đúng, tên file được xây bằng builder và không chứa dữ liệu ngoài ý muốn.
- [ ] Đã kiểm CORS/CORP/CSP/iframe sandbox đúng vai trò, không coi chúng thay object authorization.
- [ ] Frontend không dùng JSON/text từ response làm raw HTML mà thiếu xử lý đúng.
- [ ] ZAP có scope/auth đúng; không nhầm trang login hoặc error page với endpoint cần kiểm.
- [ ] Browser automation có positive controls chứng minh DOM/render/download flow thật sự chạy.
- [ ] Semgrep/CodeQL quét header setters, upload/download, frontend sinks, proxy config trong phạm vi được giao.
- [ ] Các nguồn phát header ngoài code app (CDN/proxy/static host) đã được kiểm bằng runtime evidence.
- [ ] Đã phân loại rõ false positive, false negative, REVIEW_REQUIRED và COVERAGE_GAP.
- [ ] `INCONCLUSIVE`, `NOT_RUN` và `AUTH_NOT_VERIFIED` không được tự chuyển thành PASS.
- [ ] Báo cáo gồm route/status/identity/media type/content encoding/browser context/expected–actual.
- [ ] Không lưu token/cookie, bí mật hay nội dung private vào log và CI artifacts.
- [ ] Đã dọn file fixtures, tài khoản test và artifact theo quy trình.

**Kết luận:** Bảo mật response cần hiểu **dữ liệu được truyền đi như thế nào** (nén và cache), **server công bố đó là loại gì** (Content-Type, charset), và **browser cuối cùng diễn giải nó trong ngữ cảnh nào** (navigation, subresource, fetch, download). Một header `nosniff` không khử mọi nguy cơ từ HTML do người dùng tải lên; một response `gzip` không tự là BREACH; một JSON API có Content-Type đúng vẫn có thể tạo DOM XSS nếu frontend dùng sink không an toàn. SAST với **Semgrep/CodeQL** giúp tìm code/config đáng review, DAST với **ZAP và browser tests** xác minh hành vi qua toàn bộ đường HTTP, còn **CI/CD** phải giữ được bằng chứng, policy và coverage theo từng loại response thay vì chỉ đếm alerts.

## Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — media type, content coding, negotiation, representation và message semantics.
- [MDN — Content-Type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type) — media type và charset.
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding) và [Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding) — response compression/negotiation.
- [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options) — MIME sniffing defense và giới hạn.
- [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition) — inline/attachment và tên file.
- [WHATWG MIME Sniffing Standard](https://mimesniff.spec.whatwg.org/) — cơ chế phân loại MIME và các trường hợp sniffing.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — kiểm soát upload, type, storage và file serving.
- [OWASP HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) — cách đọc header bảo mật theo ngữ cảnh.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding/sanitization và giới hạn của header.
- [BREACH — Compression Side Channel](https://breachattack.com/) — mô hình rủi ro nén nội dung có secret và reflection.
- [Spring Security Reference — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — response headers trên Spring Security Servlet.
- [Spring Boot Reference](https://docs.spring.io/spring-boot/reference/) — cấu hình server/compression theo phiên bản.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active scanning, Context và authentication.
- [Playwright API Testing](https://playwright.dev/docs/api-testing) và [Playwright Downloads](https://playwright.dev/docs/downloads) — API header assertions, browser navigation/download.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — SAST rules, dataflow và triage.

