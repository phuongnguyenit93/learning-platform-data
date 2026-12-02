# Kiểm thử lưu đệm, Vary và yêu cầu có điều kiện

Khi client gọi `GET /articles/42`, dữ liệu không nhất thiết đến trực tiếp từ origin server. Browser, proxy hoặc CDN có thể trả biểu diễn đã lưu, gửi một yêu cầu xác thực lại bằng `If-None-Match`, hoặc chọn bản lưu khác tùy `Accept-Language` và `Accept-Encoding`. Chỉ kiểm tra rằng cuối cùng nhận `200 OK` và JSON đúng là chưa đủ: hệ thống vẫn có thể trả nội dung đã quá hạn, nhầm ngôn ngữ, lộ dữ liệu giữa người dùng hoặc làm mất cập nhật đồng thời.

Bài này thuộc chương **Kiểm thử giao tiếp**, trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu của module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Trọng tâm ở đây là **HTTP caching**, **`Vary`**, **validator** và **conditional request**.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt cache hit, cache miss, fresh, stale và revalidation bằng dấu vết request thực nhận ở origin.
2. Phân tích `Cache-Control`, `Date`, `Age`, `Expires`; phân biệt `no-cache` với `no-store`, `private` với `public`, `max-age` với `s-maxage`.
3. Kiểm thử chọn biến thể bằng `Vary: Accept-Language`, `Vary: Accept-Encoding`, `Vary: Accept` và `Vary: *`.
4. Dùng `ETag`, `Last-Modified` và các điều kiện `If-None-Match`, `If-Modified-Since`, `If-Match`, `If-Unmodified-Since` đúng mục đích.
5. Phân biệt `200 OK`, `304 Not Modified`, `412 Precondition Failed` và `428 Precondition Required`.
6. Viết test có khả năng lặp lại bằng fixture, clock có thể điều khiển, `curl` và Java `HttpClient`/JUnit 5.

## 2. Cache nằm ở đâu trong hành trình request–response?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP Cache
    participant O as Origin
    C->>K: GET /articles/42
    Note over K: Chưa có bản lưu (miss)
    K->>O: GET /articles/42
    O-->>K: 200 + JSON + ETag + Cache-Control
    K-->>C: 200 + JSON
    C->>K: GET /articles/42
    Note over K: Bản lưu còn fresh
    K-->>C: 200 + JSON (không gọi origin)
    Note over K: Sau khi bản lưu stale
    C->>K: GET /articles/42
    K->>O: GET + If-None-Match
    O-->>K: 304 Not Modified (không body)
    Note over K: Giữ body cũ, cập nhật metadata
    K-->>C: 200 + JSON đã lưu
~~~

Sơ đồ mô tả một proxy/cache trung gian được cấu hình tái xác thực và không sử dụng ngoại lệ cho phép trả dữ liệu stale. Nếu **client tự gửi conditional GET trực tiếp** đến origin, nó có thể nhận 304. Nếu **cache trung gian** gửi điều kiện trong khi client chỉ gửi GET thông thường, cache có thể nhận 304 từ origin nhưng trả 200 kèm body đã lưu cho client.

| Khái niệm | Ý nghĩa | Dấu hiệu cần đo |
| --- | --- | --- |
| **Cache miss** | Cache không tìm được response đã lưu phù hợp | Origin thường nhận request mới |
| **Cache hit** | Cache dùng response đã lưu | Có thể không phát sinh request đến origin |
| **Fresh** | Bản lưu còn trong freshness lifetime | Có thể phục vụ mà không revalidate |
| **Stale** | Freshness lifetime đã hết | Phải tuân thủ quy tắc dùng stale hoặc revalidate |
| **Revalidation** | Cache kiểm tra lại bản lưu với origin | Có conditional request, thường với ETag hoặc Last-Modified |
| **Cache key** | Thông tin chọn bản lưu | Method, target URI và các request field theo `Vary` |
| **Validator** | Thông tin so sánh phiên bản | `ETag` hoặc `Last-Modified` |

**Không kết luận có cache hit chỉ vì client nhận 200.** Có thể origin vừa trả 200 mới. Hãy thu thập **origin request count**, log proxy/CDN hoặc capture mạng để xác minh. Các header không chuẩn như `X-Cache` có thể hỗ trợ chẩn đoán nếu hạ tầng phát ra, nhưng không phải mọi cache đều có.

## 3. Quy tắc lưu response và freshness

### 3.1. Private cache và shared cache

- **Private cache** dành cho một người dùng hoặc ngữ cảnh client cụ thể, ví dụ browser cache.
- **Shared cache** có thể phục vụ nhiều người dùng, như reverse proxy hoặc CDN. Nó phải tuân thủ chỉ thị `private`, các quy tắc với `Authorization` và các điều kiện lưu trữ của HTTP.
- **Application cache** hoặc Service Worker có thể triển khai thêm logic riêng; không đánh đồng cách chúng lưu dữ liệu với việc mọi HTTP cache đều hành xử như nhau.

GET/HEAD là các method thường được cache. Những method khác chỉ được cache khi thỏa các điều kiện đặc biệt; không giả định POST được lưu như GET. Ngay cả với GET 200, response chỉ được lưu/tái sử dụng nếu thỏa điều kiện cache tương ứng. Ngược lại, một số response đủ điều kiện có thể được cache với **heuristic freshness** ngay khi thiếu `max-age`, vì vậy “không có Cache-Control” chưa đủ để kết luận “không cache”.

### 3.2. Các chỉ thị quan trọng

| Chỉ thị trong response | Ý nghĩa | Test nên kiểm tra |
| --- | --- | --- |
| `public` | Cho phép shared cache lưu khi các điều kiện khác được đáp ứng | Có thể dùng qua shared cache theo hợp đồng |
| `private` | Response dành cho private cache; shared cache không được lưu toàn bộ response | Không phục vụ bản riêng giữa người dùng |
| `no-store` | Cache không được lưu response này | Request sau không dùng bản lưu vừa bị cấm |
| `no-cache` | **Được phép lưu**, nhưng cần revalidate trước khi dùng lại | Request thứ hai có tái xác thực |
| `max-age=60` | Freshness lifetime 60 giây theo phép tính tuổi HTTP | Hit khi fresh; stale tại ngưỡng |
| `s-maxage=120` | Chỉ thị freshness cho shared cache, ưu tiên hơn `max-age` và `Expires` tại shared cache | Private/shared cache có hành vi tương ứng |
| `must-revalidate` | Khi đã stale, không được tùy tiện dùng lại nếu chưa revalidate thành công | Khi mất origin, không trả stale trái phép |
| `immutable` | Khi còn fresh, có thể tránh việc revalidate không cần thiết theo cơ chế hỗ trợ | Không gọi origin thừa khi reload thông thường |
| `stale-while-revalidate=30` | Cho phép phục vụ stale trong cửa sổ thích hợp khi tái xác thực | Stale có thời hạn, sau đó cập nhật |
| `stale-if-error=60` | Cho phép phục vụ stale trong phạm vi chính sách khi xảy ra lỗi | Không dùng stale quá thời hạn cho phép |

Điểm dễ nhầm:

**`no-cache` không có nghĩa “không lưu”.** Response được lưu nhưng phải được xác thực lại trước khi tái sử dụng. **`no-store`** mới là chỉ thị cấm lưu response. **`max-age=0`** làm response trở nên stale ngay về mặt freshness, nhưng response vẫn có thể được lưu để revalidate; nó không đồng nghĩa với `no-store`.

Phía request cũng có `Cache-Control`. Chẳng hạn, `Cache-Control: no-cache` yêu cầu cache xác thực lại trước khi trả response đã lưu. `Cache-Control: no-store` trên request nói về việc không lưu request và response của lần trao đổi này, **không xóa các entry đã lưu từ trước**. Test cần có cách làm sạch cache hoặc đổi cache key thật sự, thay vì mặc định gửi một header là đã reset cache.

### 3.3. Age, Date và Expires

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=120
ETag: "article-v1"
Content-Type: application/json

{"id":42,"title":"HTTP cache"}
~~~

Nếu cache vừa nhận response và chưa mất nhiều thời gian truyền/lưu, response có thể còn fresh khoảng hai phút. Nhưng công thức **current age** của HTTP cache xét thông tin `Date`, `Age`, độ trễ truyền và thời gian cư trú trong cache. Không dùng duy nhất hiệu `now - Date` để quyết định chuẩn xác mọi response có fresh không.

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Age: 45
Cache-Control: public, max-age=120
Content-Type: application/json

{"id":42,"title":"HTTP cache"}
~~~

`Age: 45` cho biết ước lượng tuổi response theo giây do cache báo, không phải thời gian server xử lý hay số lần cache hit. `Expires` là thời điểm hết hạn tuyệt đối, nhưng `max-age`/`s-maxage` thích hợp có độ ưu tiên cao hơn trong tính freshness. Thử ranh giới này bằng **clock giả hoặc kiểm soát thời gian của cache**, tránh các bài test chờ bằng `sleep(61)` vì chậm và dễ lỗi ngẫu nhiên.

## 4. Vary: cùng URL, nhiều representation

### 4.1. Ví dụ với ngôn ngữ

Hai request cùng URI nhưng khác header lựa chọn:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language
ETag: "article-v1-vi"

{"id":42,"title":"Giới thiệu HTTP"}
~~~

Request với `Accept-Language: en` có thể nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=120
Vary: Accept-Language
ETag: "article-v1-en"

{"id":42,"title":"Introduction to HTTP"}
~~~

`Vary: Accept-Language` yêu cầu cache cân nhắc header `Accept-Language` của request khi chọn response đã lưu. Cache key thường được mô hình hóa theo method và target URI cùng thông tin chọn biến thể theo `Vary`:

~~~text
GET /articles/42 + Accept-Language: vi -> bản tiếng Việt
GET /articles/42 + Accept-Language: en -> bản tiếng Anh
~~~

Cache chuẩn có thể chuẩn hóa một số giá trị request field trong phép matching theo quy tắc cho phép. Vì vậy, test nên khẳng định **representation đúng và origin hit hợp lý**, thay vì cứng nhắc so raw string của header.

### 4.2. Các biến thể cần quan tâm

| Request field quyết định response | Hai dạng ví dụ | `Vary` thường dùng | Rủi ro nếu sai |
| --- | --- | --- | --- |
| `Accept-Language` | `vi` / `en` | `Vary: Accept-Language` | Trả sai ngôn ngữ |
| `Accept-Encoding` | `gzip` / `identity` | `Vary: Accept-Encoding` | Trả byte nén cho client không hỗ trợ |
| `Accept` | `application/json` / `text/html` | `Vary: Accept` | Trả sai media type |
| Kết hợp nhiều field | `Accept` và `Accept-Language` | `Vary: Accept, Accept-Language` | Lẫn chéo nhiều biến thể |

`Content-Encoding: gzip` là **content coding**, không phải charset. HTTP client có thể tự giải nén response trước khi trả body cho ứng dụng; khi test gzip/identity, kiểm tra cả `Content-Encoding` và byte ở đúng tầng giao thức.

`Vary: *` cho biết cache không thể dùng phép so khớp các request field để xác nhận bản lưu phù hợp với một request mới. Response có `Vary: *` không thể dùng để thỏa mãn request kế tiếp bằng cơ chế matching thông thường. Nhưng `Vary` **không phải lớp bảo vệ dữ liệu nhạy cảm duy nhất**: cần kiểm tra `private`, `no-store`, xác thực và chính sách lưu tại shared cache.

### 4.3. Ca kiểm thử Vary

1. Cache lưu bản `vi`. Client gọi `en`: phải nhận body và `Content-Language` tiếng Anh, không tái dùng bản vi.
2. Client gọi `vi` lần hai khi bản vi còn fresh: cache có thể dùng bản vi, không tạo thêm origin hit.
3. Cache lưu gzip. Client chỉ nhận identity: không trả body gzip sai khai báo hoặc không thể giải mã.
4. Server thực sự đổi body theo `Accept` nhưng quên `Vary: Accept`: test phải phát hiện thiếu header và hành vi cache không đúng.
5. Response có `Vary: *`: request sau không được dùng bản lưu đó như cache hit thông thường.
6. Response riêng cho hai user: dùng principal khác nhau để xác minh không rò body, dù `Vary` đã có.

## 5. ETag mạnh/yếu và Last-Modified

Validator giúp client/cache hỏi origin xem representation đang có còn tương ứng với bản hiện tại hay không.

| Validator | Ví dụ | Ý nghĩa thực dụng | Điều cần kiểm thử |
| --- | --- | --- | --- |
| **Strong ETag** | `ETag: "article-v3"` | Phiên bản theo quy tắc so sánh mạnh | Thay khi biểu diễn thay đổi theo yêu cầu strong validator |
| **Weak ETag** | `ETag: W/"article-v3"` | Hai representation có thể tương đương ở mức ngữ nghĩa dù bytes khác | Phân biệt weak và strong comparison |
| **Last-Modified** | `Last-Modified: Sun, 29 Nov 2026 10:00:00 GMT` | Mốc resource sửa lần cuối | Độ phân giải thường đến giây; hai thay đổi gần nhau |

~~~http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json
ETag: "article-v3"
Last-Modified: Sun, 29 Nov 2026 10:00:00 GMT

{"id":42,"title":"Bản mới"}
~~~

**ETag là validator của selected representation.** Nếu cùng resource có biến thể theo ngôn ngữ, encoding hoặc media type, cần phối hợp validator với `Vary` đúng cách. Không tự coi mọi representation của cùng resource ID có cùng ETag mạnh.

- `If-None-Match` sử dụng **weak comparison**. Một strong tag và weak tag có cùng opaque tag có thể được coi là match cho điều kiện này.
- `If-Match` sử dụng **strong comparison**. `W/"v3"` không strong-match với `"v3"`, dù opaque tag giống nhau.
- ETag là giá trị của giao thức: giữ nguyên dấu nháy kép và tiền tố `W/` khi gửi trong conditional header, không tự loại chúng đi.
- `Last-Modified` có độ phân giải thời gian hạn chế hơn ETag và chịu ảnh hưởng quy tắc thời gian HTTP; cần fixture có mốc rõ ràng.

## 6. Conditional GET và response 304

### 6.1. Revalidate bằng If-None-Match

Lần GET đầu:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "article-v1-vi"
Content-Type: application/json

{"id":42,"title":"Giới thiệu HTTP"}
~~~

Khi cần revalidate:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi
If-None-Match: "article-v1-vi"

HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:02:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "article-v1-vi"

~~~

**304 không có response content**, không được gửi body hoặc trailer. Cache cập nhật metadata phù hợp từ 304 rồi tiếp tục sử dụng body đã lưu. Nếu client gửi conditional GET trực tiếp mà không có bản đã lưu, body của 304 không đủ để dựng tài nguyên; client cần một bản lưu hợp lệ hoặc GET lại không điều kiện.

Nếu representation thay đổi thành v2, request chứa ETag cũ nhận một response phù hợp, thường `200 OK` với body mới và ETag mới:

~~~http
HTTP/1.1 200 OK
ETag: "article-v2-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language
Content-Type: application/json

{"id":42,"title":"Nội dung đã cập nhật"}
~~~

**Lưu ý `Content-Length` trên 304:** Header này được phép xuất hiện trên 304 trả lời conditional GET **chỉ nếu** nó bằng độ dài nội dung sẽ có trong 200 tương ứng. Giá trị đó không chứng tỏ 304 mang body. Không tự kiểm tra `Content-Length: 0` chỉ vì client đọc được 0 byte.

### 6.2. Conditional GET bằng If-Modified-Since

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sun, 29 Nov 2026 10:00:00 GMT
~~~

Nếu thời điểm sửa đổi của selected representation không mới hơn mốc áp dụng, origin có thể trả 304; nếu đã thay đổi, trả representation mới. Để test tin cậy, fixture dùng thời điểm cách nhau đủ giây, không phụ thuộc đồng hồ CI.

Nếu request chứa **cả** `If-None-Match` và `If-Modified-Since`, **If-None-Match ưu tiên** và server bỏ qua `If-Modified-Since`. Test bẫy:

~~~http
GET /articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "old-version"
If-Modified-Since: Wed, 31 Dec 2099 00:00:00 GMT
~~~

Khi ETag hiện tại là `"new-version"`, server không được trả 304 chỉ vì ngày tương lai có vẻ cho thấy tài nguyên chưa sửa. Nó phải xử lý ưu tiên ETag và trả biểu diễn mới nếu điều kiện tương ứng thỏa.

Với request không phải GET/HEAD, `If-None-Match` không thỏa có thể dẫn tới **412 Precondition Failed**; không được dùng 304 như một mã thành công cho cập nhật POST/PUT.

## 7. Conditional write: If-Match và chống mất cập nhật

Hai client A và B cùng GET tài nguyên ở version v5:

~~~http
HTTP/1.1 200 OK
ETag: "article-v5"
Content-Type: application/json

{"id":42,"title":"Ban đầu"}
~~~

A cập nhật trước:

~~~http
PUT /articles/42 HTTP/1.1
Host: api.example.test
If-Match: "article-v5"
Content-Type: application/json

{"id":42,"title":"Bản sửa của A"}

HTTP/1.1 204 No Content
ETag: "article-v6"

~~~

B vẫn dùng ETag cũ:

~~~http
PUT /articles/42 HTTP/1.1
Host: api.example.test
If-Match: "article-v5"
Content-Type: application/json

{"id":42,"title":"Bản sửa của B"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412}
~~~

Nếu điều kiện không thỏa, không được ghi đè version mới. `412` biểu thị precondition của request không thỏa; `409 Conflict` có thể dùng cho xung đột trạng thái khác. Nếu API **yêu cầu bắt buộc** client gửi conditional header khi cập nhật, request thiếu `If-Match` có thể nhận **428 Precondition Required** theo chính sách endpoint; HTTP không bắt mọi PUT đều trả 428 khi thiếu header.

Các điều kiện khác:

- `If-None-Match: *` hữu ích khi **chỉ tạo tài nguyên nếu chưa có**. Nếu selected representation đã tồn tại, precondition thất bại và request thay đổi tài nguyên thường nhận 412.
- `If-Match: *` kiểm tra representation hiện hữu, nhưng không khóa vào một version cụ thể nên không thay thế ETag phiên bản trong optimistic locking.
- `If-Unmodified-Since` kiểm tra mốc sửa đổi; nếu có `If-Match` thì bỏ qua `If-Unmodified-Since` theo thứ tự ưu tiên.
- `If-Range` đi cùng `Range` để tiếp tục lấy một phần dữ liệu khi validator còn phù hợp. Nó thuộc bài toán riêng về partial content, không phải cách khác để sinh 304.

Đừng dùng conditional header để vượt qua phân quyền: trước khi đánh giá những điều kiện có thể áp dụng, server vẫn phải tuân thủ luồng kiểm tra hợp lệ của request, gồm xác thực và quyền truy cập.

## 8. Thứ tự ưu tiên precondition

Với request đủ điều kiện được xử lý, thứ tự quan trọng theo HTTP Semantics là:

1. Nếu có `If-Match`, đánh giá bằng **strong comparison**; thất bại thường trả 412.
2. Nếu **không có** `If-Match`, xét `If-Unmodified-Since` khi áp dụng; thất bại thường 412.
3. Nếu có `If-None-Match`, dùng **weak comparison**; khi điều kiện thất bại thì GET/HEAD trả 304, method khác trả 412.
4. Nếu **không có** `If-None-Match`, GET/HEAD có thể dùng `If-Modified-Since`; chưa thay đổi thì 304.
5. `If-Range` được xét trong xử lý `Range` khi phù hợp; nó không thay thế các điều kiện phía trên.

Server không được đánh giá tất cả các header này như một phép AND tùy tiện. Hai ca có khả năng phát hiện lỗi triển khai nhanh là (a) If-None-Match cũ kèm If-Modified-Since ngày tương lai và (b) `If-Match: W/"v5"` khi ETag hiện tại là `"v5"`. Trường hợp (b) không strong-match.

## 9. Thiết kế fixture: kiểm tra được cả cache và origin

Nên có những thành phần độc lập:

| Thành phần | Cấu hình cần có | Bằng chứng thu thập |
| --- | --- | --- |
| Origin có version điều khiển được | `GET /articles/42` trả JSON v1/v2, ETag và Last-Modified ổn định | Request count, method, conditional headers, status |
| Cache hoặc proxy thử nghiệm | Hỗ trợ Cache-Control, Vary, revalidation | Hit/miss, cache key, request ra origin, Age |
| Clock có thể điều khiển | Chuyển t=0, t=10s, t=61s | Đúng ranh giới fresh/stale, không chờ thật |
| Origin hỗ trợ variant | vi/en, gzip/identity, JSON/HTML theo hợp đồng | Body, Content-Language, Content-Encoding, Vary |
| Endpoint ghi có điều kiện | PUT yêu cầu If-Match và đổi version | 204/412, không có lost update |
| Request recorder | Capture từng hop đã lọc credential | Chứng minh request đã đi đến origin hay không |

Một kịch bản chuẩn:

~~~text
T0: Cache trống
    GET -> origin 200 v1, ETag "v1", max-age=60
    Origin count = 1

T0 + 10s: GET cùng URI, cùng variant
    Cache dùng bản fresh v1
    Origin count vẫn = 1

T0 + 61s: GET, cache stale
    Cache gửi If-None-Match: "v1"
    Origin trả 304, không body
    Cache tái dùng body v1, cập nhật metadata

Sau đó origin đổi sang v2; cache được đưa tới trạng thái cần revalidate
    Cache gửi If-None-Match: "v1"
    Origin trả 200 v2, ETag "v2"
    Cache thay bản tương ứng; client nhận v2
~~~

Cần reset cache, version, clock và counter trước từng test. Khi test revalidation, giữ `Accept-Language` và `Accept-Encoding` nhất quán; nếu thay chúng giữa các lần GET, có thể bạn đang kiểm tra `Vary` thay vì validator.

## 10. Ma trận kiểm thử đề xuất

Fixture mặc định: `GET /articles/42` có JSON, `ETag`, `Last-Modified`, `Cache-Control`; body phụ thuộc `Accept-Language`. `PUT /articles/42` yêu cầu `If-Match`. Các status chi tiết dưới đây thuộc **hợp đồng fixture**, không mặc định cho mọi API.

| ID | Điều kiện/thao tác | Kỳ vọng | Lỗi phát hiện |
| --- | --- | --- | --- |
| CA01 | Cache trống, GET | Origin nhận GET, trả 200 v1 | Không gọi origin khi miss |
| CA02 | GET lặp trong max-age | Origin count giữ nguyên | Bỏ lỡ cache hit |
| CA03 | Stale, origin vẫn v1 | Cache revalidate, origin 304, client có body v1 | Dùng body rỗng của 304 |
| CA04 | Stale, origin đổi v2 | Origin 200 v2, cache thay body/ETag | Trả version cũ |
| CA05 | `Cache-Control: no-cache` | Revalidate trước khi tái dùng | Nhầm no-cache/no-store |
| CA06 | `Cache-Control: no-store` | Cache không lưu response | Lưu dữ liệu bị cấm |
| CA07 | `private` qua shared cache | Không phục vụ response private cho user khác | Rò dữ liệu |
| CA08 | `s-maxage=120` và `max-age=60` | Shared cache áp s-maxage khi phù hợp | Sai TTL ở shared cache |
| CA09 | `Expires` mâu thuẫn với `max-age` | `max-age` có độ ưu tiên | Chọn sai expiry |
| CA10 | `Age` sau nhiều hop | Tuổi tăng hợp lý theo implementation | Tính TTL đơn giản sai |
| CA11 | Origin down, stale + `must-revalidate` | Không tự tiện trả stale khi không được phép | Vi phạm freshness policy |
| CA12 | `stale-if-error`/`stale-while-revalidate` | Stale chỉ dùng trong phạm vi policy | Phục vụ stale quá hạn |
| CA13 | `vi` rồi `en`, Vary language | Nhận hai body/ngôn ngữ đúng | Sai cache key |
| CA14 | `vi` lặp lại khi fresh | Có thể dùng bản vi đã lưu | Hit bị bỏ qua |
| CA15 | `gzip` rồi `identity` | Content coding phù hợp từng client | Dùng nhầm byte nén |
| CA16 | JSON rồi HTML theo `Accept` | Media type đúng và `Vary: Accept` | Sai variant |
| CA17 | `Vary: *` | Không tái dùng bản lưu qua matching | Tái sử dụng trái quy tắc |
| CA18 | Body phụ thuộc language nhưng thiếu `Vary` | Test phát hiện lỗi header/hit | Không công bố cache key |
| CA19 | `If-None-Match` trùng ETag | 304, không body | Trả body thừa |
| CA20 | `If-None-Match` cũ | 200 v2, ETag mới | Trả 304 sai |
| CA21 | Weak tag trong If-None-Match tương đương | 304 theo weak comparison | So sánh quá chặt |
| CA22 | `If-Modified-Since` hợp lệ | 304/200 theo mốc sửa đổi | Sai logic ngày |
| CA23 | If-None-Match cũ + ngày tương lai | Ưu tiên ETag, trả 200 khi khác | Sai thứ tự điều kiện |
| CA24 | 304 có Content-Length | Giá trị mô tả 200 tương ứng, không body | Lấy độ dài body 304 |
| CA25 | PUT với strong If-Match hiện tại | Cập nhật thành công, ETag đổi | Bỏ qua precondition |
| CA26 | PUT dùng If-Match cũ | 412, không ghi đè | Lost update |
| CA27 | PUT dùng weak If-Match | Không strong-match, 412 theo fixture | Dùng weak comparison sai |
| CA28 | PUT thiếu If-Match với API yêu cầu | 428 theo hợp đồng | Ghi đè không điều kiện |
| CA29 | Tạo mới với If-None-Match * | Chỉ tạo nếu chưa tồn tại | Ghi đè resource có sẵn |
| CA30 | Hai user qua shared cache | Không lộ response có Authorization | Lộ dữ liệu |
| CA31 | Request có Range/If-Range | Đúng 206/200 theo điều kiện; không ghép sai part | Trả part như full body |
| CA32 | Client trực tiếp không dùng cache | Request đến origin dù có max-age | Nhầm client tự có cache |

Với mỗi ca, thu thập ba nhóm bằng chứng: **response client nhận**, **request origin nhận**, **trạng thái cache/fixture**. Ví dụ CA03 chưa đạt chỉ vì client nhận JSON v1: origin có thể vừa trả 200 v1 đầy đủ, trong khi bài test đang muốn xác minh cơ chế 304.

## 11. Thực hành với curl

Giả định fixture chạy ở `http://localhost:8080`, có GET và PUT đối với article 42. Các lệnh theo shell POSIX; ETag mẫu `"article-v1-vi"` phải được **thay bằng giá trị đọc được từ GET thật** khi dùng dự án thực.

~~~bash
BASE=http://localhost:8080

# 1. Đọc metadata và body của GET.
curl -sS -i "$BASE/articles/42" -H 'Accept-Language: vi'

# 2. Conditional GET: trả 304 nếu chưa đổi.
curl -sS -i "$BASE/articles/42" \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-v1-vi"'

# 3. Yêu cầu cache tái xác thực.
curl -sS -i "$BASE/articles/42" \
  -H 'Accept-Language: vi' \
  -H 'Cache-Control: no-cache'

# 4. Đổi biến thể ngôn ngữ, xem Content-Language và Vary.
curl -sS -i "$BASE/articles/42" -H 'Accept-Language: en'

# 5. Thử thứ tự ưu tiên ETag và Last-Modified.
curl -sS -i "$BASE/articles/42" \
  -H 'If-None-Match: "old-version"' \
  -H 'If-Modified-Since: Wed, 31 Dec 2099 00:00:00 GMT'

# 6. PUT đúng ETag hiện hành (đổi thành ETag thực tế khi chạy).
curl -sS -i -X PUT "$BASE/articles/42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "article-v1-vi"' \
  --data-binary '{"id":42,"title":"Bản mới"}'

# 7. Thử lại ETag cũ sau khi thành công: kỳ vọng 412.
curl -sS -i -X PUT "$BASE/articles/42" \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "article-v1-vi"' \
  --data-binary '{"id":42,"title":"Bản cũ"}'
~~~

`curl` thông thường **không duy trì bộ nhớ đệm HTTP như browser giữa những lần chạy lệnh độc lập**. Hai lần gọi trực tiếp đến origin đều nhận 200 không chứng minh header cache sai. Muốn kiểm tra hit/miss, chuyển sang một proxy/cache đang chạy, quan sát origin recorder và có cách reset cache.

Ví dụ với proxy đã được cấu hình từ trước ở `http://localhost:8081`:

~~~bash
CACHE_BASE=http://localhost:8081

curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: vi'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: vi'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: en'
curl -sS -i "$CACHE_BASE/articles/42" -H 'Accept-Language: en'
~~~

Kỳ vọng khi cache trống và các response được phép lưu: vi lần đầu miss, vi lần hai có thể hit; en lần đầu phải chọn hoặc lấy bản en, en lần hai có thể hit. **Đếm origin request** để chứng minh, đừng chỉ so sánh status. Với biến thể nén, `curl --compressed` có thể tự giải nén; khi cần kiểm tra raw byte `gzip` trên wire, dùng capture tầng giao thức phù hợp.

## 12. Integration test Java HttpClient/JUnit 5

Ví dụ JDK 17+ và JUnit Jupiter 5 dưới đây giả định:

- `GET /articles/42` trả 200, ETag và các biểu diễn `vi`/`en` khác nhau, có `Vary: Accept-Language`.
- Conditional GET có `If-None-Match` trùng validator trả 304 không body.
- `PUT /articles/42` nhận JSON, yêu cầu `If-Match`; update thành công trả 204 và đổi ETag; dùng ETag cũ nhận 412.

**Java `HttpClient` không tự đóng vai trò browser cache.** Các test dưới chỉ xác minh conditional request và metadata origin; muốn kiểm tra cache hit, freshness và Vary matching, thêm proxy cache cùng origin request counter như phần 9–11.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConditionalCacheTest {
    private static final URI ARTICLE =
            URI.create("http://localhost:8080/articles/42");
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private HttpResponse<byte[]> send(HttpRequest req) throws Exception {
        return client.send(req, HttpResponse.BodyHandlers.ofByteArray());
    }

    private static HttpRequest.Builder request(String lang) {
        return HttpRequest.newBuilder(ARTICLE)
                .timeout(Duration.ofSeconds(5))
                .header("Accept-Language", lang);
    }

    @Test
    void sameEtagReturns304WithNoBody() throws Exception {
        var get = send(request("vi").GET().build());
        assertEquals(200, get.statusCode());
        assertTrue(get.body().length > 0);
        String etag = get.headers().firstValue("ETag").orElseThrow();

        var revalidate = send(request("vi")
                .header("If-None-Match", etag).GET().build());
        assertEquals(304, revalidate.statusCode());
        assertEquals(0, revalidate.body().length);
        assertEquals(etag,
                revalidate.headers().firstValue("ETag").orElseThrow());
        revalidate.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(get.body().length, Long.parseLong(length)));
    }

    @Test
    void originAdvertisesAndServesLanguageVariants() throws Exception {
        var vi = send(request("vi").GET().build());
        var en = send(request("en").GET().build());

        assertEquals(200, vi.statusCode());
        assertEquals(200, en.statusCode());
        assertEquals("vi",
                vi.headers().firstValue("Content-Language").orElseThrow());
        assertEquals("en",
                en.headers().firstValue("Content-Language").orElseThrow());
        assertTrue(vi.headers().allValues("Vary").stream()
                .flatMap(value -> Arrays.stream(value.split(",")))
                .anyMatch(value ->
                        value.trim().equalsIgnoreCase("Accept-Language")));
        assertFalse(Arrays.equals(vi.body(), en.body()));
    }

    @Test
    void staleIfMatchDoesNotOverwriteUpdatedResource() throws Exception {
        // Dùng fixture riêng, tránh test khác sửa article 42 cùng lúc.
        var first = send(request("vi").GET().build());
        assertEquals(200, first.statusCode());
        String oldEtag = first.headers().firstValue("ETag").orElseThrow();

        var updated = send(request("vi")
                .header("If-Match", oldEtag)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        "{\"id\":42,\"title\":\"Bản mới\"}",
                        StandardCharsets.UTF_8))
                .build());
        assertEquals(204, updated.statusCode());

        var stale = send(request("vi")
                .header("If-Match", oldEtag)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        "{\"id\":42,\"title\":\"Ghi đè\"}",
                        StandardCharsets.UTF_8))
                .build());
        assertEquals(412, stale.statusCode());
    }
}
~~~

Khi đưa vào dự án:

- Các test GET/304 cần tài nguyên ổn định; test PUT phải reset hoặc cấp riêng resource cho mỗi test.
- Nếu `Content-Length` xuất hiện trên 304, đối chiếu với GET 200 **cùng variant**, và lưu ý tầng client có thể tự giải nén response.
- `204` có thể có ETag nhưng không có body và không được có `Content-Length`; nên có test giao thức riêng.
- Test `Vary` ở đây chỉ chứng minh origin **công bố và phát đúng biến thể**, chưa chứng minh một shared cache thực sự chọn đúng entry. Cần test qua cache có origin counter.
- Body tiếng Việt/Anh trong fixture phải khác nhau để kiểm tra bằng bytes có ý nghĩa; ở ứng dụng thật, parse JSON rồi đối chiếu trường theo hợp đồng.

## 13. An toàn dữ liệu và các lỗi khó chẩn đoán

### 13.1. Dữ liệu theo người dùng

Một shared cache phải cẩn trọng với response cho request chứa `Authorization`. RFC 9111 quy định hạn chế mặc định và các trường hợp được phép lưu/tái sử dụng với directive thích hợp; không được tự sao chép response của user A cho user B chỉ vì URL giống nhau.

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"userId":101,"name":"Người dùng A"}
~~~

Fixture an toàn nên cho hai principal A và B gọi `GET /me` qua cùng shared cache, xác nhận A chỉ thấy dữ liệu A và B chỉ thấy dữ liệu B. Khi logout hoặc token hết hạn, cache không được tự biến response cũ thành quyền truy cập mới. `Vary: Authorization` hoặc `Vary: Cookie` **không thay thế** policy lưu trữ và phân quyền.

### 13.2. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| Đổi vi→en nhưng vẫn hiện tiếng Việt | Thiếu Vary hoặc matching sai | Kiểm tra cache key và origin recorder |
| Deploy v2 nhưng CDN trả v1 | TTL dài hoặc invalidation chưa tới | Kiểm tra Age, freshness, purge |
| Origin trả 304, UI trống | Client dùng body rỗng của 304 thay bản lưu | Kiểm tra cache reuse |
| Có max-age nhưng origin nhận request mọi lần | Cache không lưu, bị bypass hoặc no-cache | Xem response headers, log policy |
| Có no-cache mà browser vẫn lưu bản | Hiểu sai no-cache là no-store | Chỉnh hợp đồng cache phù hợp |
| Origin lỗi nhưng cache trả stale | Policy stale-if-error hoặc cấu hình sai | Kiểm tra cửa sổ stale và must-revalidate |
| PUT của B ghi đè của A | Không xử lý If-Match hoặc so sánh yếu sai | Test hai writer với cùng ETag cũ |
| ETag đúng nhưng ngôn ngữ sai | Ghép metadata/body từ variant khác | Kiểm tra Vary + validator từng bản |
| Hai lần curl đều gọi origin | curl trực tiếp không duy trì browser cache | Test qua proxy có bộ đếm |

## 14. Quy trình kiểm thử lặp lại

1. **Định nghĩa hợp đồng:** endpoint, method, status, headers, validator, các variant, phạm vi private/shared.
2. **Cô lập fixture:** mỗi test có version, body, timestamp và counter ổn định; reset trạng thái trước/sau test.
3. **Cô lập cache:** purge hoặc khởi tạo mới; chủ động kiểm soát thời gian thay vì sleep lâu.
4. **Quan sát hai phía:** response client nhận và request origin thực nhận; ghi cả status 304 trung gian khi kiểm tra revalidation.
5. **Thay một yếu tố tại một thời điểm:** thời gian, ETag, language, encoding hoặc danh tính user.
6. **Thử biên:** ngay trước/sau khi stale, weak/strong ETag, header Vary thiếu, origin timeout, conditional write đồng thời.
7. **Thu thập bằng chứng:** số hop/request, Age, cache key, validator và byte body thực, đã che credential.
8. **Dọn sạch:** khôi phục dữ liệu, cache và đồng hồ để test khác không bị ảnh hưởng.

## 15. Câu hỏi tự kiểm tra

1. `Cache-Control: no-cache` có cấm lưu không? **Không.** Nó yêu cầu revalidation trước khi dùng lại.
2. Cùng URL nhưng `Accept-Language` khác nhau có thể tạo bản lưu khác không? **Có.** `Vary: Accept-Language` hướng dẫn cache chọn variant phù hợp.
3. Origin trả 304 cho proxy, browser gọi GET thông thường có bắt buộc thấy 304 không? **Không.** Proxy có thể trả 200 với body đã lưu.
4. Gửi cả `If-None-Match` cũ và `If-Modified-Since` ngày tương lai thì header nào ưu tiên? **If-None-Match**.
5. `If-Match: W/"v5"` có strong-match với `ETag: "v5"` không? **Không.**
6. `304` có được mang `Content-Length` không? **Có thể**, nếu bằng độ dài nội dung của 200 tương ứng; bản thân 304 không mang body.
7. PUT không gửi `If-Match` vào API yêu cầu bắt buộc precondition có thể trả mã nào? **428 Precondition Required**.
8. PUT dùng ETag cũ sẽ gặp gì? **412 Precondition Failed** trong trường hợp precondition không thỏa; server không được ghi đè bản mới.
9. Hai lần chạy curl đều nhận 200 có chứng minh cache lỗi không? **Không.** Phải có cache thực và dấu vết request origin.
10. `Vary: Authorization` đủ chống lộ dữ liệu trên shared cache chưa? **Chưa.** Cần chính sách private/no-store, kiểm soát quyền truy cập và các quy tắc shared cache tương ứng.

**Tài liệu chuẩn tham khảo:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (validator, conditional requests, Vary, 304, 412); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (storage, freshness, Age, cache key, revalidation); [RFC 6585 – Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html) (428 Precondition Required); [RFC 5861 – HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html) (stale-while-revalidate và stale-if-error).
