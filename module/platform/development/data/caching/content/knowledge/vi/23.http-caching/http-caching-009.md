# Vary và thiết kế khóa theo các biến thể phản hồi

## 1. Một URL, nhiều biểu diễn: vì sao HTTP cache dễ trả nhầm?

Trong chương **Cache HTTP** của module **DATA_CACHING**, chúng ta học cách giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Ở lớp HTTP, một resource URL có thể có nhiều **biểu diễn phản hồi (representations)** khác nhau: cùng `GET /products/42` nhưng nội dung được bản địa hóa, nén khác nhau, hoặc có định dạng JSON/HTML khác nhau theo header của request.

Ví dụ hai người dùng truy cập cùng một URL:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept

{"id":42,"name":"Bàn phím"}
~~~

Và:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: en-US
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept

{"id":42,"name":"Keyboard"}
~~~

Nếu một cache trung gian chỉ dùng URL làm key và trả ngay bản tiếng Việt cho yêu cầu tiếng Anh, cache có **HIT nhưng sai nội dung**. Header phản hồi `Vary` cho biết **những request header nào đã tham gia chọn biểu diễn**, để cache biết khi nào một bản lưu có thể được dùng lại.

**Ý tưởng cốt lõi:** cache đúng không phải chỉ có hit rate cao; cần bảo đảm **hai request chỉ dùng chung bản cache khi phản hồi có thể thay thế cho nhau an toàn**.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích ngữ nghĩa `Vary` và cách cache đối sánh request với bản response đã lưu.
2. Phân biệt khóa cơ sở của HTTP cache với **secondary key / request-header dimensions** do `Vary` chỉ ra.
3. Thiết kế biến thể theo `Accept-Language`, `Accept-Encoding`, `Accept`, `Origin` và các header khác mà không tạo key cardinality vô hạn.
4. Chọn giữa **Vary trên header** và **URL biểu diễn rõ biến thể** (locale, format, currency).
5. Phân biệt cache công khai với phản hồi cá nhân hóa dùng Cookie/Authorization và kiểm soát nguy cơ rò dữ liệu.
6. Thiết kế `ETag`/`Last-Modified` và xử lý `304 Not Modified` đúng theo từng biến thể.
7. Áp dụng trong Spring MVC/Spring Boot, phân biệt với `@Cacheable`/Redis/Caffeine và kiểm thử browser/CDN.
8. Đo hit rate theo biến thể, p95/p99, DB QPS, bytes, memory và freshness.

## 2. Vary là gì và không phải là gì?

### 2.1. Định nghĩa theo HTTP semantics

`Vary` là **response header**. Nó liệt kê các trường request header ảnh hưởng tới **việc chọn representation** của phản hồi. Khi xem xét tái sử dụng một response đã lưu, cache phải so sánh giá trị các request header được nêu ở `Vary` giữa request ban đầu và request hiện tại theo ngữ nghĩa HTTP tương ứng.

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Nghĩa là, khi cân nhắc một response đã lưu cho một URL, cache cần xét thêm giá trị của `Accept-Language` và `Accept-Encoding` ở request đã tạo ra response đó.

**Không có nghĩa** Redis sẽ tự tạo nhiều key, Spring Cache sẽ tự thêm tham số vào SpEL, hay CDN chắc chắn sẽ tuân thủ đúng mọi biến thể bất kể cấu hình. `Vary` là **chỉ dẫn lựa chọn/đối sánh representation tại tầng HTTP cache**; từng hệ cache khác có key contract riêng.

### 2.2. Khóa cơ sở và thứ cấp

Tư duy đơn giản hóa:

~~~text
HTTP cache lookup:

  primary lookup:
      request method + target URI (scheme/host/path/query phù hợp)
  secondary selection:
      so sánh các request header mà response đã lưu liệt kê trong Vary

  Ví dụ:
      GET https://api.example.test/products/42
      + Accept-Language: vi-VN
      + Accept-Encoding: gzip

  -> response phù hợp cho biến thể vi-VN/gzip
~~~

Mô tả trên là mô hình học tập; key nội bộ thực tế phụ thuộc RFC và cache implementation. Đặc biệt, key chính/secondary selection không nhất thiết là **một chuỗi nối header**, và một CDN có thể dùng custom cache key theo cấu hình của mình.

Để đánh giá một stored response, **giá trị Vary của response đó** quyết định các request fields được so. Nếu cache có nhiều response cho cùng URL, mỗi response có metadata selection riêng; đừng coi toàn bộ tập có chung một chuỗi key theo công thức cứng.

### 2.3. Ví dụ đối sánh

| Request | URL | Accept-Language | Accept-Encoding | Có thể tái sử dụng entry `vi-VN / gzip`? |
| --- | --- | --- | --- | --- |
| A | `/products/42` | `vi-VN` | `gzip` | Có, nếu còn fresh và các điều kiện khác đạt |
| B | `/products/42` | `en-US` | `gzip` | Không, vì ngôn ngữ khác |
| C | `/products/42` | `vi-VN` | `br` | Không, nếu value mã hóa là gzip mà cache không biến đổi hợp lệ |
| D | `/products/43` | `vi-VN` | `gzip` | Không, URI khác |
| E | `/products/42` | `vi-VN` | `gzip` | Không nếu response đã stale và cần validation |

“Có thể” không đồng nghĩa luôn HIT: còn `Cache-Control`, freshness, authentication, status code, revalidation và chính sách cache.

### 2.4. Vary không tự bảo mật nội dung

Một response cá nhân hóa không trở thành an toàn cho shared CDN chỉ bằng:

~~~http
Vary: Cookie
~~~

Vì Cookie có thể chứa session IDs, và CDN có thể không xem Cookie là chiều phân tách hoặc cấu hình sai; hơn nữa cache authorization không được thay thế bằng so khớp header. Khi response chứa dữ liệu người dùng, quyết định đầu tiên là **có được shared-cache không**, sau đó mới nghĩ đến `Vary`.

## 3. HTTP request header nào cần đưa vào biến thể?

Chỉ liệt kê request header trong `Vary` khi **server thực sự thay đổi response representation** dựa vào nó hoặc sự phân biệt đó cần cho việc tái sử dụng an toàn.

| Header của request | Biến thể có thể tạo | Có cần Vary? | Rủi ro |
| --- | --- | --- | --- |
| `Accept-Language` | Tiếng Việt/Anh/Nhật | Có khi nội dung thực sự khác ngôn ngữ | Rất nhiều chuỗi preference khác nhau |
| `Accept-Encoding` | gzip/br/identity | Có khi response mã hóa khác nhau | Cache trả sai Content-Encoding gây lỗi decode |
| `Accept` | JSON/HTML/CSV | Có khi content negotiation làm thay format | Media ranges, q-values và wildcard đa dạng |
| `Origin` | CORS response reflect origin từ allowlist | Cần khi Access-Control-Allow-Origin khác theo Origin | Sai CORS metadata giữa origins |
| `User-Agent` | Device-specific representation | Chỉ khi thật sự khác và không có cách khác | Cardinality khổng lồ, spoofing |
| Client Hints | Viewport/DPR/device variant | Chỉ những hints thực sự ảnh hưởng response | Quá nhiều tổ hợp, privacy |
| `Cookie` | Nội dung tùy session/user | Thường **không phù hợp shared cache** | Rò dữ liệu, cache fragmentation |
| `Authorization` | Nội dung phụ thuộc quyền | Không dùng Vary làm thay thế access control | Shared cache vô tình phục vụ nội dung riêng |
| Custom `X-...` | Tenant/channel/feature variant | Cân nhắc cẩn trọng, chỉ nếu trusted và forwarded | Poisoning, miss do edge loại header |

Nếu response **không thay đổi** theo `Accept-Language`, đừng thêm header đó vào `Vary` chỉ vì request có gửi: làm tăng phân mảnh cache mà không cải thiện tính đúng đắn.

### 3.1. Header field name không phân biệt hoa-thường

~~~http
Vary: Accept-Language
~~~

không yêu cầu request phải viết đúng ký tự hoa-thường như vậy; HTTP field names là case-insensitive. Tuy nhiên **field values** phải được so theo ngữ nghĩa của từng trường, không mặc định mọi value đều case-insensitive hoặc cứ cắt khoảng trắng tùy ý.

Một cache phù hợp chuẩn có thể thực hiện một số normalization an toàn (ví dụ whitespace nơi được phép) trong quá trình so; đừng tự xây logic `value.toLowerCase()` cho mọi header rồi coi là đúng.

### 3.2. Header vắng mặt cũng là một trạng thái

Request A không có `Accept-Language` và request B gửi `Accept-Language: vi-VN` có thể được server xử lý khác nhau. Khi response Vary theo header đó, **không tự coi absent và vi-VN là đồng nghĩa** nếu chưa chuẩn hóa hợp lệ tại phía tạo response và tầng cache.

### 3.3. Vary: * là trường hợp đặc biệt

~~~http
Vary: *
~~~

`Vary: *` báo rằng selection phụ thuộc yếu tố không thể mô tả bằng cách đối sánh request fields trong danh sách cố định. Theo semantics HTTP, **stored response với Vary: * không thể đáp ứng một request mới bằng phép so khớp Vary thông thường** (đối sánh luôn thất bại).

Đừng dùng `Vary: *` như mẹo phổ thông để làm cache riêng người dùng. Với dữ liệu cần tránh lưu, dùng `Cache-Control: no-store`; với dữ liệu chỉ private cache được lưu, cân nhắc `private` và policy cụ thể.

## 4. Accept-Language: thiết kế biến thể ngôn ngữ

### 4.1. Cùng biểu diễn dữ liệu nhưng nhãn hiển thị khác

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bàn phím"}
~~~

Một request khác:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: en-US,en;q=0.9
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: en
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Keyboard"}
~~~

`Vary: Accept-Language` giúp cache không dùng lại phản hồi tiếng Việt cho request tiếng Anh nếu sự khác biệt phải được tôn trọng.

### 4.2. Bẫy cardinality

Các chuỗi sau **có thể đều được server ánh xạ về tiếng Việt**:

~~~text
Accept-Language: vi
Accept-Language: vi-VN
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
Accept-Language: vi;q=1.0,en;q=0.8
Accept-Language: vi-VN, en-US;q=0.7
~~~

Nếu cache phân biệt theo giá trị header thô, cùng một bản tiếng Việt có thể tạo nhiều variant entries. Với 10.000 sản phẩm × 20 chuỗi language preferences × 3 encodings, số tổ hợp tiềm năng là **600.000**, chưa tính các chiều khác; không có nghĩa tất cả đều được lưu nhưng khả năng phân mảnh rõ rệt.

**Vary đúng về semantics chưa chắc đã tối ưu capacity.** Cần chọn một trong những chiến lược:

1. Chấp nhận Vary theo raw Accept-Language nếu traffic/pattern đủ đơn giản.
2. Chuẩn hóa tập locale được hỗ trợ ở tầng ứng dụng/edge **và** bảo đảm HTTP caches nhìn thấy selection đúng.
3. Đưa locale vào URL rõ ràng, ví dụ `/vi/products/42` và `/en/products/42`.
4. Trả payload trung lập ngôn ngữ và bản địa hóa ở client, nếu nghiệp vụ cho phép.

### 4.3. Đưa locale vào URL thường dễ kiểm soát

~~~http
GET /vi/products/42 HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60

{"id":42,"name":"Bàn phím"}
~~~

Ở URL này, **ngôn ngữ được chọn bởi path**. Nếu representation không thay đổi theo `Accept-Language` nữa, **không cần Vary: Accept-Language**. Browser/CDN có thể dùng URI khác nhau làm khóa cơ sở; keyspace cũng dễ thống kê, purge và warm riêng.

Đổi sang URL có locale cần chính sách canonical URLs, redirect, backward compatibility và SEO nếu là website. Không áp dụng máy móc khi API bắt buộc content negotiation theo Accept-Language.

### 4.4. Chỉ cần một biến thể khi response không khác

Nếu endpoint trả IDs/price raw không chứa text đa ngôn ngữ:

~~~json
{"id":42,"stockStatus":"IN_STOCK"}
~~~

thì `Accept-Language` có thể không ảnh hưởng value; không thêm nó vào `Vary` để tránh phân mảnh. **Cache key phải xuất phát từ các chiều có tác động thực lên response, không phải danh sách mọi request headers.**

## 5. Accept-Encoding: đúng Content-Encoding mới dùng lại được body

### 5.1. Nội dung logic giống nhau nhưng bytes khác nhau

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Encoding: gzip, br
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: public, max-age=120

[binary bytes đã được nén Brotli]
~~~

Nếu client chỉ hỗ trợ `gzip` hoặc `identity` mà cache trả thẳng bytes của bản `br`, response có thể không giải mã được. `Vary: Accept-Encoding` cho cache biết coding được chấp nhận ở request là một chiều chọn representation.

| Field | Vai trò | Ví dụ |
| --- | --- | --- |
| `Accept-Encoding` | Coding mà client chấp nhận | `gzip, br` |
| `Content-Encoding` | Coding của response thực tế | `br` |
| `Accept` | Media type client yêu cầu | `application/json` |
| `Content-Type` | Media type trả về | `application/json` |
| `Vary` | Request fields cần đối sánh khi cache reuse | `Accept-Encoding` |

Một response có thể cần đồng thời:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Tuy nhiên, **nếu Redis/Spring Cache lưu DTO/JSON chưa nén**, còn reverse proxy/CDN mới nén HTTP response, đừng tự động thêm Accept-Encoding vào **Redis business key**. Cấu trúc cache bên trong khác representation được truyền trên mạng.

### 5.2. Kiểm thử coding thật

~~~bash
curl -i -H 'Accept-Encoding: gzip' https://api.example.test/products/42
curl -i -H 'Accept-Encoding: br' https://api.example.test/products/42
curl -i -H 'Accept-Encoding: identity' https://api.example.test/products/42
~~~

Đối chiếu `Content-Encoding` và `Vary`, không chỉ nhìn status 200. `curl --compressed` có thể yêu cầu/giải nén các coding mà phiên bản curl đó hỗ trợ. Một số CDN chuẩn hóa `Accept-Encoding` thành số lượng coding hữu hạn, nhưng phải xác minh theo cấu hình; không mặc định CDN nào cũng xử lý như nhau.

### 5.3. Tránh nhân số biến thể vô ích

Nếu ứng dụng lưu `gzip`, `br` và `identity` riêng cho từng sản phẩm × từng ngôn ngữ × từng định dạng, số entry tiềm năng tăng theo tích số chiều. Đo phân bố request thật; chọn cơ chế compression tại gateway và HTTP cache hợp lý thay vì luôn lưu mọi tổ hợp trên tất cả các tầng.

## 6. Accept: JSON, HTML và cách chọn media type

### 6.1. Cùng URI có thể trả hai định dạng

~~~http
GET /reports/7 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"reportId":7,"state":"READY"}
~~~

So với:

~~~http
GET /reports/7 HTTP/1.1
Accept: text/html
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Vary: Accept
Cache-Control: public, max-age=60

<html><body>Report 7: READY</body></html>
~~~

Nếu cache không xét `Accept`, JSON client có thể nhận HTML. Khi content negotiation làm đổi representation, `Vary: Accept` là lựa chọn thường phù hợp.

### 6.2. Không nối thẳng raw Accept rồi coi là canonical

~~~text
Accept: application/json
Accept: application/*;q=0.8,text/html;q=0.3
Accept: */*
Accept: text/html;q=0.5,application/json;q=1.0
~~~

Media ranges, q-values và wildcard có ngữ nghĩa; một số request khác chuỗi text vẫn chọn cùng JSON. Tự chuẩn hóa `Accept` bằng “lấy token đầu tiên” hoặc bỏ quality values có thể sai. Nếu server không cung cấp được representation phù hợp, thiết kế cách trả `406 Not Acceptable` rõ ràng.

### 6.3. URI có format có thể giảm số chiều Vary

~~~text
/reports/7.json
/reports/7.html
/reports/7?format=csv
~~~

Nếu URI thể hiện đầy đủ format và server không chọn representation dựa trên `Accept` nữa, không cần thêm `Vary: Accept`. Nhưng cấu hình CDN **phải phân biệt path/query format**; nếu bỏ qua query param `format`, nó vẫn có thể trả CSV cho JSON client.

Spring MVC `@GetMapping(produces="application/json")` giúp chọn handler theo media type, **không tự cấu hình cache key trong CDN**. Khi có nhiều format ở cùng endpoint và nội dung phụ thuộc `Accept`, kiểm tra response `Vary` thực tế qua proxy.

## 7. Origin và CORS: biến thể header có thể khác dù body giống nhau

### 7.1. Khi Access-Control-Allow-Origin thay đổi theo Origin

~~~http
GET /public-products/42 HTTP/1.1
Host: api.example.test
Origin: https://store-a.example.test
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://store-a.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"name":"Keyboard"}
~~~

Nếu request từ `https://store-b.example.test` cũng được cho phép, server có thể trả `Access-Control-Allow-Origin` khác. Một cache trả lại CORS metadata cho origin A ở request từ B có thể khiến browser chặn response dù body giống nhau. Khi header CORS **phụ thuộc Origin**, `Vary: Origin` là một thành phần quan trọng để ngăn tái sử dụng sai.

### 7.2. Vary không thay thế allowlist hoặc authentication

CORS là cơ chế browser kiểm soát script có thể đọc cross-origin response, **không phải cơ chế authorization ở backend**. Không phản chiếu mọi `Origin` vô điều kiện chỉ để giải quyết lỗi CORS. Khi có credentials, `Access-Control-Allow-Origin: *` không được dùng theo cách tùy tiện; phải áp policy phù hợp.

Nếu server luôn gửi `Access-Control-Allow-Origin: *` hợp lệ cho public GET và không thay đổi theo request Origin, thông tin CORS không có biến thể theo header này. Không thêm `Vary: Origin` khi không có yêu cầu thực tế.

### 7.3. Preflight khác HTTP response cache

CORS preflight `OPTIONS` và `Access-Control-Max-Age` liên quan tới **preflight cache riêng của browser**. Không đồng nhất `Access-Control-Max-Age` với `Cache-Control: max-age` dành cho HTTP cache GET. Khi Spring Web hoặc reverse proxy tự xử lý CORS, cần xem response thực ở browser, origin, CDN thay vì chỉ nhìn source code.

## 8. Cookie, Authorization và dữ liệu riêng tư: tránh cache nhầm người

### 8.1. Đầu tiên hãy quyết định response có được chia sẻ không

Một sản phẩm công khai, không cá nhân hóa:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json

{"id":42,"name":"Keyboard"}
~~~

có thể là ứng viên shared cache phù hợp nếu toàn bộ nội dung và quyền truy cập đều cho phép. `max-age` quy định freshness lifetime; `s-maxage` áp cho shared caches theo semantics HTTP.

Một hồ sơ riêng tư:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"userId":"u42","shippingAddress":"..."}
~~~

được đánh dấu không được lưu ở HTTP caches bằng `no-store`; `private` thể hiện đây không phải response dành cho shared cache. Dùng `Vary: Cookie` thay cho chính sách này có nguy cơ sai và dễ làm nổ key cardinality.

### 8.2. Phân biệt Cache-Control directives

| Directive | Ý nghĩa ngắn gọn | Sai lầm phổ biến |
| --- | --- | --- |
| `public` | Cho biết shared cache có thể lưu/reuse nếu điều kiện khác cho phép | Gửi cho nội dung cá nhân hóa |
| `private` | Shared cache không được lưu response tương ứng | Tưởng private browser cache cũng tuyệt đối không lưu |
| `no-store` | Cache không được lưu response/request tương ứng | Nhầm với `no-cache` |
| `no-cache` | Có thể lưu nhưng phải validate trước khi reuse | Tưởng là lệnh “không ghi cache” |
| `max-age=60` | Response còn fresh trong 60 giây theo HTTP | Coi là chứng minh DB chưa đổi |
| `s-maxage=300` | Freshness lifetime riêng cho shared cache | Mong browser sử dụng như private max-age |
| `must-revalidate` | Bắt buộc revalidation khi stale theo semantics | Coi là đảm bảo read-after-write |
| `no-transform` | Hạn chế intermediary biến đổi representation | Quên kiểm tra hành vi compression |

### 8.3. Authorization không an toàn chỉ nhờ Vary

Với HTTP cache semantics, shared cache thường không được tái sử dụng response của request mang `Authorization` nếu response không có directives rõ ràng cho phép loại shared reuse đó. Dù gửi:

~~~http
Vary: Authorization
~~~

thì **không tạo ra một lớp phân quyền đáng tin**. Security cần được thực thi trước khi trả dữ liệu, cache policy cần giới hạn nơi lưu và tái sử dụng, và mọi biến thể theo tenant/user cần key scoped ở cache nội bộ.

Nếu API cần login để truy cập dữ liệu riêng, không đặt `Cache-Control: public` cho response chứa danh tính, giá riêng, entitlement hoặc token chỉ để tăng CDN hit rate.

### 8.4. Cookie raw có cardinality rất lớn

~~~http
Cookie: session=abc123; cart=xy9; analytics=experimentA
~~~

`Vary: Cookie` thường làm một sản phẩm công khai bị phân mảnh theo session/cart/tracking cookie dù body không hề khác. Nếu CDN bỏ qua Cookie hoặc chỉ forward một tập con, logic của bạn còn có thể giả định sai về cache separation.

Nếu thực sự cần một biến thể A/B công khai:

1. Định nghĩa tập biến thể **hữu hạn** (A, B, ...).
2. Xác định biến thể từ nguồn tin cậy và tránh raw session token trong key.
3. Cache public representation theo URL/edge key chính xác.
4. Dùng `private`/`no-store` cho những response có user-specific data.
5. Test hai tài khoản khác nhau qua cùng CDN, kể cả sau login/logout.

### 8.5. Set-Cookie tự nó không bảo đảm response không được cache

Một response có `Set-Cookie` **không tự động bị mọi HTTP cache coi là private/no-store**. Vì vậy không dựa vào sự tồn tại của cookie header để ngăn CDN lưu response. Các endpoint công khai có thể cache nên tách việc cấp cookie/session khỏi response shared cacheable; nếu response riêng tư, gửi directives rõ và kiểm tra CDN policy.

### 8.6. Vary không khắc phục mọi lỗi ranh giới bảo mật

Nếu CDN bỏ qua một chiều key quan trọng, hoặc backend trả cùng key cho hai tenant dù authorization khác nhau, một Vary thêm sau đó không chắc đã cứu được. Xác định rõ dữ liệu nào được **public shared-cache**, dữ liệu nào chỉ **private browser cache**, dữ liệu nào **không được HTTP cache**, và dữ liệu nào chỉ cache nội bộ theo tenant/user có kiểm soát.

## 9. Vary cùng ETag, Last-Modified và 304 Not Modified

### 9.1. Vary chọn biến thể, validator kiểm tra tính mới

`Vary` và `ETag` trả lời hai câu hỏi khác nhau:

- **Vary:** Stored representation nào phù hợp request hiện tại?
- **ETag/Last-Modified:** Representation đã chọn có thay đổi kể từ lần trước không?

Một bản tiếng Việt đã lưu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "p42-vi-r10"

{"id":42,"name":"Bàn phím"}
~~~

Khi response stale, browser/cache có thể revalidate:

~~~http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept-Language: vi-VN
If-None-Match: "p42-vi-r10"
~~~

Nếu biểu diễn tiếng Việt **được chọn** chưa thay đổi, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "p42-vi-r10"
Vary: Accept-Language
Cache-Control: public, max-age=60
Date: Sat, 05 Dec 2026 02:00:00 GMT
~~~

`304` không mang response body; cache có thể cập nhật metadata theo HTTP caching semantics và dùng lại body đã lưu. **Không áp ETag của tiếng Việt cho representation tiếng Anh** chỉ vì cùng URL/product ID.

### 9.2. Strong ETag cần phù hợp representation bytes

Các bản sau có thể khác nhau dù DB row revision giống nhau:

~~~text
Product 42, revision 10:
  vi JSON identity
  en JSON identity
  vi JSON gzip
  vi HTML identity
~~~

**Strong ETag** biểu thị validator ở mức representation data đủ mạnh cho việc so sánh byte theo HTTP semantics. Đừng gán cùng một strong ETag cho gzip và identity với octets khác nhau rồi dùng như thể chúng là cùng một representation. Có thể phân biệt:

~~~text
"p42-r10-vi-json-identity"
"p42-r10-en-json-identity"
"p42-r10-vi-json-gzip"
~~~

Các chuỗi chỉ minh họa: production phải bảo đảm validator phản ánh đúng representation, có thể hash bytes sau khi tạo/nén. **Weak ETag** có dạng `W/"..."`, chỉ thể hiện equivalence yếu khi hợp lệ, không dùng thay strong validator cho mọi trường hợp range/byte identity.

### 9.3. Thay đổi template cũng phải cập nhật validator

Nếu DB revision vẫn 10 nhưng template, localizer hoặc format output đổi, biểu diễn có thể khác. ETag chỉ lấy từ DB row revision có thể khiến origin trả `304` sai, làm client tiếp tục dùng bản dịch/schema cũ.

### 9.4. Last-Modified và 304 vẫn cần đúng Vary

`Last-Modified` và `If-Modified-Since` cung cấp conditional request theo thời gian, nhưng **không thay Vary**. Server vẫn cần chọn đúng representation, áp điều kiện và tạo `304` có metadata tương ứng. Metadata trên 304 thường cần đồng bộ `ETag`, `Cache-Control`, `Vary`, `Date` theo semantics. Khi origin đổi `Vary` giữa các bản, cần kiểm tra kỹ behavior của intermediary.

**Kiểm thử cả 200 và 304 theo nhiều ngôn ngữ, format và encoding.** Chỉ nhìn body của response 200 chưa đủ chứng minh HTTP cache không tái sử dụng sai.

## 10. CDN cache key và Vary: origin gửi header chưa đủ

### 10.1. Một request có thể qua nhiều lớp cache

~~~mermaid
flowchart TD
    U[Browser] --> B{Browser HTTP cache}
    B -- MISS --> E{CDN / edge cache}
    E -- MISS --> G[API gateway / reverse proxy]
    G --> O[Spring Boot origin]
    O --> R[(Redis/Caffeine cache nội bộ)]
    R -. MISS .-> D[(Database)]
~~~

Mỗi tầng có **storage, key, TTL và invalidation riêng**:

- Browser cache tuân theo HTTP caching semantics và browser policy.
- CDN có thể dùng custom cache key, header allowlist và normalization.
- Reverse proxy có thể nén body, chọn content encoding, hoặc thay metadata.
- Spring `@Cacheable` lưu method result theo key riêng, **không tự dùng `Vary` tạo key Redis**.

Nếu CDN bỏ qua `Accept-Language` hoặc `Origin` dù origin gửi `Vary`, việc dùng lại response sai có thể xảy ra tùy sản phẩm và cấu hình. **Phải xác minh CDN thực sự hỗ trợ/tôn trọng chiều cần thiết**, không dừng ở việc code có `response.setHeader("Vary", ...)`.

### 10.2. Mô hình cache key được mong muốn ở edge

~~~text
{
  method: GET,
  scheme: https,
  host: api.example.test,
  path: /products/42,
  relevant_query_parameters: ...,
  resolved_public_locale: vi,
  format_variant: json,
  content_encoding: gzip
}
~~~

Đây là **mô hình tư duy**, không phải cú pháp cấu hình của một CDN cụ thể. Cần trả lời:

1. CDN forward những request headers nào tới origin?
2. Cache key có xét header và query parameter nào?
3. CDN chuẩn hóa q-values, Accept-Encoding, language preferences ra sao?
4. CDN tôn trọng `Vary` đầy đủ hay giới hạn/tùy chỉnh?
5. Request có Cookie/Authorization được bypass hay tách một cách an toàn?
6. Purge một URL có loại mọi biến thể đang lưu không?
7. Multi-POP/cluster propagation có độ trễ đến đâu?
8. CDN có sửa `Cache-Control`, `Set-Cookie`, `Vary` hoặc `Content-Encoding` không?

### 10.3. Chuẩn hóa phải trùng với representation được tạo

Nếu API chỉ hỗ trợ `vi`, `en`, `ja`, các raw preferences có thể cùng ra tiếng Việt:

~~~text
Accept-Language: vi-VN,vi;q=0.9
Accept-Language: vi;q=1.0,en;q=0.5
Accept-Language: vi-VN
~~~

Một CDN có thể muốn **canonicalize** chúng thành `vi` để giảm cache fragmentation. Nhưng không được đổi cache key thành `vi` trong khi origin vẫn chọn response khác nhau theo raw request. Cần dùng cùng quy tắc negotiation an toàn ở edge/origin và bảo đảm `Vary` cho downstream caches.

Một cách dễ kiểm soát hơn là URL:

~~~text
/vi/products/42
/en/products/42
/ja/products/42
~~~

Khi path đã xác định locale và response không còn tùy `Accept-Language`, không cần đưa header này vào secondary key. Nếu API vẫn yêu cầu negotiation theo header, phải test CDN normalization với các preference strings thực tế.

### 10.4. Age và X-Cache giúp chẩn đoán nhưng không chứng minh mọi thứ

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
Age: 37
X-Cache: HIT
~~~

`Age` là HTTP response field có semantics về tuổi response trong cache. `X-Cache` là **provider-specific debug field**, có thể có giá trị, tên hoặc tầng đo khác nhau. `Age: 0` không chứng minh DB vừa được đọc: CDN có thể nạp từ Redis hoặc validate ở origin. Chỉ một `X-Cache: HIT` cũng không chứng minh representation đúng và mới.

Quan sát **headers + CDN logs/metrics + origin traces + source QPS**, không chỉ một indicator.

### 10.5. Purge theo URL có thể ảnh hưởng nhiều hoặc ít biến thể

Nếu product cập nhật, cần loại bỏ các bản vi/en, gzip/br, HTML/JSON đã lưu nếu chúng phụ thuộc dữ liệu cũ. Mỗi CDN có API purge/normalization khác nhau. Kiểm tra **purge by URL, cache tag/surrogate key, prefix hoặc variant selection** theo provider; không tự suy rằng một purge luôn xóa toàn bộ variants hoặc chỉ đúng một variant.

Purge ồ ạt có thể tạo:

~~~text
CDN entries bị xóa
   -> nhiều edge MISS
   -> request đến origin tăng
   -> Redis/DB misses và loaders tăng
   -> API p95/p99, timeout xấu
~~~

Hạn chế bằng cache warming có ngân sách, rate limiting, request collapsing nếu provider hỗ trợ, single-flight cho source và rollout theo từng phần. **Đúng dữ liệu và giữ nguồn hoạt động ổn định** quan trọng hơn nâng hit rate sau purge ngay tức thì.

## 11. Spring MVC: tạo Vary phù hợp với representation trả về

### 11.1. Public endpoint chọn nội dung theo Accept-Language

Một endpoint công khai có thể trả tên sản phẩm tiếng Việt hoặc Anh. Cần một chính sách ngôn ngữ **có tập locale được hỗ trợ hữu hạn**, áp dụng nhất quán ở mọi instance.

~~~java
@RestController
@RequestMapping("/public")
public class PublicProductController {

    private final PublicProductService productService;
    private final SupportedLocaleSelector localeSelector;

    public PublicProductController(
            PublicProductService productService,
            SupportedLocaleSelector localeSelector) {
        this.productService = productService;
        this.localeSelector = localeSelector;
    }

    @GetMapping(
        value = "/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<ProductDto> get(
            @PathVariable long id,
            @RequestHeader(
                name = HttpHeaders.ACCEPT_LANGUAGE,
                required = false
            ) String acceptLanguage) {

        String language = localeSelector.resolve(acceptLanguage);
        ProductDto dto = productService.getPublicProduct(id, language);

        return ResponseEntity.ok()
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
            .header(HttpHeaders.CONTENT_LANGUAGE, language)
            .header(
                HttpHeaders.CACHE_CONTROL,
                "public, max-age=60, s-maxage=120"
            )
            .body(dto);
    }
}
~~~

Đây là **mã khung**, lược imports, implementation repository/service và exception handling. Chỉ đánh dấu `public` nếu value hoàn toàn công khai và không phụ thuộc user, session hay tenant riêng.

`Vary: Accept-Language` cần vì response được chọn từ request field đó. Không bắt buộc thêm `Vary: Accept` chỉ vì Spring `produces = application/json` khi route này luôn trả JSON và không có biến thể theo Accept. Nếu gateway nén theo `Accept-Encoding`, nó cần giữ hoặc bổ sung đúng `Vary: Accept-Encoding` mà không ghi đè giá trị `Vary` ứng dụng đã tạo.

### 11.2. Chuẩn hóa locale có xét q-values

~~~java
@Component
public class SupportedLocaleSelector {

    private static final List<Locale> SUPPORTED =
        List.of(
            Locale.forLanguageTag("vi"),
            Locale.forLanguageTag("en")
        );

    public String resolve(String rawHeader) {
        if (rawHeader == null || rawHeader.isBlank()) return "en";
        if (rawHeader.length() > 512) return "en";

        try {
            List<Locale.LanguageRange> ranges =
                Locale.LanguageRange.parse(rawHeader);

            Locale selected = Locale.lookup(ranges, SUPPORTED);
            return selected == null
                ? "en"
                : selected.toLanguageTag();
        } catch (IllegalArgumentException invalid) {
            return "en";
        }
    }
}
~~~

Đây là một **policy ví dụ**, không phải thuật toán localization bắt buộc. Một ứng dụng có thể cần `vi-VN`/`en-US` exact locales, ngôn ngữ mặc định khác, hoặc Spring `LocaleResolver`. Điều quan trọng là không cắt raw header tại dấu phẩy rồi bỏ qua q-values tùy tiện, vì có thể chọn sai preference.

### 11.3. Kiểm thử response thực

~~~bash
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42

curl -i \
  -H 'Accept-Language: en-US,en;q=0.9' \
  https://api.example.test/public/products/42
~~~

Kiểm tra body, `Content-Language`, `Vary`, `Cache-Control` và sau đó so behavior qua CDN. Nếu database cập nhật tên sản phẩm, cả biến thể `vi` và `en` đều có thể cần purge/invalidation theo dependency.

### 11.4. Private endpoint phải có cache policy riêng

Một endpoint `/me/profile` phụ thuộc người dùng có thể dùng:

~~~java
return ResponseEntity.ok()
    .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
    .body(profile);
~~~

Không đưa public cache directives lên mọi controller toàn cục rồi cố dùng `Vary: Cookie` để phân tách hồ sơ. Nếu cache nội bộ cần lưu profile, key phải theo trusted user/tenant scope và có TTL/invalidation phù hợp; HTTP response vẫn có thể `no-store`.

## 12. HTTP Vary khác khóa Redis/Spring Cache và Caffeine

### 12.1. Vary không tự thêm chiều ngôn ngữ vào @Cacheable

Giả sử controller trả `Vary: Accept-Language` chuẩn, nhưng service nội bộ:

~~~java
@Cacheable(
    cacheNames = "publicProduct",
    key = "#p0"
)
public ProductDto getPublicProduct(long productId, String language) {
    return repository.loadLocalized(productId, language);
}
~~~

Lúc gọi `getPublicProduct(42,"vi")` và `getPublicProduct(42,"en")`, cả hai dùng **cache key = 42**. Redis hoặc Caffeine có thể trả ProductDto tiếng Việt cho yêu cầu tiếng Anh, dù CDN có Vary đúng. Đây là **mismatch giữa HTTP representation selection và cache key ở tầng service**.

Sửa:

~~~java
@Cacheable(
    cacheNames = "publicProduct",
    key = "#p0 + ':' + #p1"
)
public ProductDto getPublicProduct(long productId, String language) {
    return repository.loadLocalized(productId, language);
}
~~~

`language` phải được canonicalize **trước khi gọi method**; đừng để raw Accept-Language vô hạn đi vào key Redis. Nếu value thực sự phụ thuộc tenant, currency hoặc scope, những chiều đó cũng phải có trong key hoặc projection phải được tách.

### 12.2. Bốn tầng có key contracts riêng

| Tầng | Cách xác định entry | Lưu gì? |
| --- | --- | --- |
| Browser HTTP cache | URI + metadata Vary + HTTP cache conditions | HTTP response/representation |
| CDN cache | Effective edge key + provider Vary/cache policy | HTTP response tại edge |
| Spring RedisCacheManager | Cache name, SpEL/KeyGenerator, prefix, serializer | DTO/result của method |
| Caffeine | Cache name, Java key/value trong JVM | Object graph local |

Redis `@Cacheable` không tự xem header `Vary` mà Spring MVC gửi. Ngược lại, CDN không tự xem cấu hình SpEL `key = "#p0 + ':' + #p1"` của service. Hai tầng phải dùng **các chiều tương thích về ngữ nghĩa**, dù representation có thể khác nhau.

### 12.3. Khi nào một DTO trong Redis dùng chung cho nhiều HTTP variants?

Nếu Redis lưu **dữ liệu nghiệp vụ trung lập**:

~~~java
record ProductBase(long id, String translationKey, long revision) {}
~~~

và gateway/controller chọn ngôn ngữ rồi dịch `translationKey` thành text khi tạo HTTP response, Redis key có thể chỉ là product ID (nếu base DTO không phụ thuộc locale), trong khi HTTP vẫn cần `Vary: Accept-Language`. Không phải mọi HTTP header đều phải nhân số Redis entries.

Ngược lại, nếu Redis lưu `ProductLocalizedDto` chứa `name` tiếng Việt/Anh, key Redis **phải tách locale**. Thiết kế theo **điểm mà nội dung thực sự bắt đầu biến đổi**.

### 12.4. Các ví dụ mapping

~~~text
Public localized product:
  HTTP URL = /products/42
  HTTP Vary = Accept-Language
  Redis result key = product:v4:id=42:lang=vi

Public product với locale trong URL:
  HTTP URL = /vi/products/42
  HTTP Vary theo Accept-Language = không cần nếu không negotiate
  Redis result key = product:v4:id=42:lang=vi

Công khai JSON và HTML:
  HTTP URL = /reports/7
  HTTP Vary = Accept
  Redis có thể lưu domain DTO chung, gateway render JSON/HTML

Tenant-specific price:
  HTTP Cache-Control = private/no-store nếu riêng tư
  Redis key = tenant=t17:product=42:currency=VND
  Authorization/tenant scope luôn phải đúng ở backend
~~~

### 12.5. TTL nhiều tầng không đơn giản bằng TTL nhỏ nhất

Giả sử:

~~~text
CDN: s-maxage = 120 giây
Redis: TTL = 600 giây
DB: Product được update tại giây thứ 30
Không có invalidation tới Redis và CDN
~~~

Ở giây 120, CDN hết freshness và fetch lại origin. Origin có thể HIT Redis dữ liệu cũ rồi trả 200 và **CDN bắt đầu một freshness window mới trên value stale**. Vì vậy độ mới tổng thể không tự được giới hạn bởi TTL 120 của CDN.

Phải xác định:

- Writer commit xong, tầng nào cần invalidation (Redis, Caffeine, CDN)?
- Source/Redis có revision check để ngăn populate/serve stale không?
- Có loader cũ put sau purge/evict không?
- Khi sự kiện invalidation mất, có outbox/replay/bypass/version watermark không?
- SLO độ mới có tính từ **thời điểm DB commit**, không chỉ từ thời điểm HTTP response được cache?

Với giá chốt giao dịch, quyền truy cập hoặc tồn kho quyết định đơn hàng, cân nhắc bypass cache và đọc nguồn authoritative khi không thể đáp ứng consistency contract.

## 13. Thiết kế khóa theo biến thể: quyết định giữ ở URL, header hay nội bộ

### 13.1. Một quy trình lựa chọn thực tế

Với mỗi field ảnh hưởng response, trả lời theo thứ tự:

1. **Nó có làm body hoặc metadata tái sử dụng khác đi không?** Nếu không, đừng thêm vào `Vary`/key.
2. **Nó có chứa thông tin riêng tư/phân quyền không?** Nếu có, xét khả năng response không được shared cache trước khi thiết kế Vary.
3. **Biến thể có tập giá trị hữu hạn, ổn định và có thể đưa vào URL không?** Locale/format đôi khi nên được mã hóa trong path/query.
4. **Nếu phải content-negotiate theo header, origin gửi Vary nào?** Chỉ liệt kê request header thực sự tham gia selection.
5. **CDN/cache có tôn trọng Vary hoặc edge key tương đương không?** Cần test qua cache thực tế.
6. **Có thể normalize an toàn không?** Chỉ khi mọi request cùng canonical value thực sự cho cùng representation.
7. **Có invalidate/purge được toàn bộ biến thể khi nguồn đổi không?** Không để bản cũ nằm ở một edge key ít gặp.
8. **Kích thước tập biến thể và hit rate có hợp lý không?** Đo p95/p99, cache memory, origin QPS.

### 13.2. Ma trận lựa chọn

| Dữ liệu khác theo | Phương án ưu tiên khi hợp lệ | `Vary` có thể cần | Cảnh báo |
| --- | --- | --- | --- |
| Locale công khai | URL locale hoặc negotiate `Accept-Language` | `Accept-Language` nếu negotiate | Raw header cardinality |
| JSON/HTML/CSV | URL format hoặc negotiate `Accept` | `Accept` nếu negotiate | Query/path bị CDN bỏ qua |
| Compression | Proxy/CDN content coding | `Accept-Encoding` | Không trả bytes sai coding |
| CORS allowlisted origin | CORS policy rõ ràng | `Origin` nếu ACAO thay đổi | Không dùng Vary thay allowlist |
| Currency công khai | Canonical URL/query hoặc explicit header policy | Header thực sự quyết định currency nếu dùng | Giá/đơn vị không được lẫn |
| Device theme | URL/theme cookie policy hay client render | Header nếu có representation variant | User-Agent/Cookie cardinality |
| Tenant hoặc user | **Không public shared cache** nếu dữ liệu riêng | Không thay thế `private/no-store` | Authorization, key scope |
| Role/entitlement | Backend auth và private/no-store | Chỉ khi có cache riêng và safe policy | Rò quyền nghiêm trọng |
| Feature flag/experiment | Tập variant công khai nhỏ, trusted edge key | Header chỉ nếu thực sự ảnh hưởng | Untrusted header poisoning |
| Schema version | URL/API version hoặc namespace cache | Không mặc định cần Vary | Rolling deploy có thể mixed DTO |

### 13.3. Cardinality tăng theo tích số chiều

Giả sử có:

~~~text
20.000 URLs công khai
× 3 locales
× 2 media formats
× 3 content encodings
= 360.000 variant slots tiềm năng
~~~

Nếu thêm 100 User-Agent classes không được kiểm soát, tiềm năng thành 36 triệu. Không phải hệ thống sẽ thực sự lưu đủ tổ hợp, nhưng **working set có thể tăng rất nhanh**, làm hit rate giảm và tăng storage/metadata/eviction.

Chỉ dùng các chiều thực sự tạo khác biệt; canonicalize khi hợp lệ; hạn chế `User-Agent` raw, Cookie/session IDs và client hints quá chi tiết. Chọn một cache key có hiệu quả nhưng **không gộp hai biểu diễn không tương đương**.

### 13.4. Key normalization cũng có thể gây collision

Ví dụ tùy tiện lowercase mọi query/header value:

~~~text
Path=/files/Report.csv  -> /files/report.csv
Currency=USD            -> usd
ProductCode=Ab12        -> ab12
~~~

Nếu resource IDs hoặc chữ hoa-thường mang ngữ nghĩa, những normalization này có thể làm hai request khác nhau chọn chung entry. Chỉ chuẩn hóa theo **quy tắc đã kiểm chứng của từng field và API**. HTTP field names case-insensitive không có nghĩa mọi URI path, query value hay token nghiệp vụ đều được lowercase tùy ý.

### 13.5. Không để header không được key hóa ảnh hưởng output

Một dạng cache poisoning thường gặp:

~~~text
CDN cache key: /products/42
Origin response thay đổi theo: X-Preview-Mode: true
CDN không đưa X-Preview-Mode vào key
~~~

Kẻ gửi request với header không đáng tin có thể khiến edge lưu bản preview rồi trả lại cho request không có header (nếu policy/cacheability cho phép). Cách sửa **không chỉ là thêm mọi header vào Vary**:

- Không cho header không đáng tin thay đổi public representation một cách tùy tiện.
- Dùng URL/resource riêng hoặc header được gateway thiết lập từ nguồn tin cậy.
- Đảm bảo cache key/Vary/forwarding tương thích và response không mang secrets.
- Đánh giá cache poisoning bằng test của security team trước khi mở public caching.

Header như `X-Forwarded-Host` cũng không được tin vô điều kiện để tạo link/redirect trong public response; cấu hình trusted proxy và kiểm tra Host forwarding theo hạ tầng.

## 14. Theo dõi hiệu quả và độ đúng theo từng biến thể

### 14.1. Cần đo đúng các lớp

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| CDN/edge | HIT/MISS/BYPASS theo route và variant class | Tầng nào phục vụ response |
| HTTP client | API p50/p95/p99, bytes, timeout/5xx | Trải nghiệm request thật |
| Representation | Content-Language/Type/Encoding, Vary correctness | Response có phù hợp request? |
| Revalidation | 200/304 counts, ETag mismatch, validation latency | Freshness/conditional GET có hiệu quả? |
| Origin | Request QPS tới Spring và DB QPS | CDN có giảm tải nguồn? |
| Redis/Caffeine | Cache HIT/MISS, memory, eviction, TTL | Internal cache có key đúng và đủ chỗ? |
| Security | Cross-tenant/cross-user failures, cache poisoning tests | Không reuse sai dữ liệu riêng |
| Freshness | Commit-to-invalidation lag, stale-read violations | Không chỉ cache HIT mà còn đúng |
| Cost | CDN storage, egress/network, Redis RAM/GC | Hiệu quả kinh tế tổng |

Không đưa raw Cookie, Authorization, IP cá nhân, user ID, full `Accept-Language` hoặc raw URL với query nhạy cảm vào metrics labels; cardinality và privacy có thể xấu. Ưu tiên **route template**, normalized locale, cache outcome và format là tập labels hữu hạn.

### 14.2. Vì sao hit rate chung che lỗi?

Giả sử:

~~~text
Locale vi:  100.000 requests, hit 95%
Locale en:   10.000 requests, hit 30%
Locale ja:    2.000 requests, hit 5%
~~~

Global hit rate có thể trông tốt vì traffic `vi` chiếm đa số, nhưng `en/ja` bị fragmentation hoặc config sai. Đo hit rate **theo normalized variant** (đừng tạo label cho toàn bộ raw header) để phát hiện cache thrash.

Tương tự, hit rate 99% không đủ nếu một HIT sai ngôn ngữ hoặc lộ dữ liệu user; correctness checks phải độc lập với hiệu năng.

### 14.3. Phân biệt Age, CDN metadata và backend HIT

~~~http
HTTP/1.1 200 OK
Age: 45
Cache-Control: public, s-maxage=120
Vary: Accept-Language
X-Cache: HIT
~~~

`Age` và `X-Cache` có thể hỗ trợ xem đường đi nhưng không biết Redis ở origin đã HIT hay MISS trước đó. Một `304` từ origin có thể làm edge cập nhật freshness mà body vẫn là bản cache cũ hợp lệ. Dùng distributed traces, CDN analytics và Redis metrics để xác định request thực sự được xử lý ở lớp nào.

### 14.4. So sánh nhiều chiến lược trên cùng workload

~~~text
A. Không HTTP caching
B. CDN cache theo URI, public resource không có variant
C. CDN + Vary đúng Accept-Language/Encoding
D. URL canonical locale + CDN key ít chiều hơn
E. Redis/Caffeine internal cache + CDN variant-aware
~~~

So sánh cùng traffic mix, raw Accept-Language distributions, update rate, response sizes, number of edge locations và TTL/validation policy. Quan sát cả cold start, warm steady-state, purge burst và thay đổi template/ETag.

**Không giả định chiến lược ít key nhất luôn là tốt nhất** nếu nó gộp sai người dùng/ngôn ngữ. Đúng và an toàn là ràng buộc trước, rồi mới tối ưu hit rate/memory/p99.

## 15. Kiểm thử Vary, HTTP cache và Redis key cùng nhau

### 15.1. Một GET 200 đúng chưa chứng minh cache đúng

Cần kiểm tra **hai request khác nhau trên cùng URL sau khi một biến thể đã được cache**. Nếu chỉ gửi `Accept-Language: vi-VN` một lần và thấy tiếng Việt, bạn chưa kiểm tra khả năng cache phục vụ sai sang tiếng Anh.

Ma trận đề xuất:

| Kịch bản | Request đầu | Request sau | Kỳ vọng |
| --- | --- | --- | --- |
| Khác ngôn ngữ | `vi-VN` | `en-US` | Body/Content-Language đúng theo từng request |
| Khác encoding | `gzip` | `identity` | Không trả gzip bytes cho identity-only |
| Khác media type | `Accept: application/json` | `Accept: text/html` | Content-Type/body đúng |
| Khác Origin | Origin A | Origin B (được phép) | ACAO đúng origin, Vary Origin khi cần |
| Origin không cho phép | Origin A hợp lệ | Origin lạ | Không reflect/allow origin lạ |
| Không Accept-Language | Header absent | `vi-VN` | Default và selected language đúng |
| Raw header cùng canonical language | `vi` | `vi-VN,vi;q=0.9` | Không trả sai, quan sát fragmentation |
| Khác query format | `?format=json` | `?format=csv` | Key/response không bị lẫn |
| Cookie user A/B | A có session | B có session | Không shared-cache response riêng |
| Authorization A/B | User A | User B | Không trả representation private qua CDN |
| Bản 200 sang 304 | ETag của vi | Revalidate vi | 304 không dùng sai ETag/body |
| ETag giữa ngôn ngữ | ETag vi | GET en với validator vi | Không coi nhầm vi và en đồng nhất |
| DB update | Các variants đã cache | Commit rev mới và invalidate | Không dùng bản cũ vượt freshness SLO |
| CDN purge | Vi/en + gzip/br đều có | Purge resource | Các variants phụ thuộc được xử lý đúng |
| Cache-control riêng | Public product | Private profile | Chỉ product được shared-cache |
| Tải cao/purge burst | Warm CDN | Purge diện rộng | DB QPS/timeout trong budget |

### 15.2. Kiểm thử curl theo thứ tự

Ví dụ với **CDN test hoặc staging có cache thật**:

~~~bash
# Nạp và xem bản tiếng Việt.
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42

# Nạp hoặc đọc bản tiếng Anh.
curl -i \
  -H 'Accept-Language: en-US,en;q=0.9' \
  https://api.example.test/public/products/42

# Đọc lại bản tiếng Việt sau khi bản tiếng Anh có mặt.
curl -i \
  -H 'Accept-Language: vi-VN,vi;q=0.9' \
  https://api.example.test/public/products/42
~~~

Điều cần ghi lại: body, `Content-Language`, `Vary`, `Cache-Control`, `ETag`, `Age` và provider-specific cache diagnostic header **nếu có**. Không nên dựa chỉ vào `X-Cache`: nó có thể vắng mặt hoặc có nhiều tầng.

Lặp lại với `Accept-Encoding`, `Accept` và `Origin`. Đối với origin không cho phép, không phải cứ status 200 là sai CORS: browser có thể nhận HTTP response nhưng không cho script đọc nó. Kiểm tra `Access-Control-Allow-Origin` cùng CORS policy.

### 15.3. Test conditional GET theo từng biến thể

~~~bash
# Dùng ETag đã đọc được từ response vi, giả sử là "p42-vi-r10".
curl -i \
  -H 'Accept-Language: vi-VN' \
  -H 'If-None-Match: "p42-vi-r10"' \
  https://api.example.test/public/products/42

# Không tự suy ETag vi cũng là ETag của response en.
curl -i \
  -H 'Accept-Language: en-US' \
  -H 'If-None-Match: "p42-vi-r10"' \
  https://api.example.test/public/products/42
~~~

Kiểm chứng `304` chỉ được trả khi conditional request **tương ứng với selected representation** và validation thực sự thành công. Nếu server trả 304 sai cho tiếng Anh dựa trên ETag vi, browser/cache có thể tiếp tục giữ body không phù hợp.

### 15.4. Spring MockMvc kiểm tra origin headers, chưa phải CDN test

Một khung integration test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PublicProductHttpCacheTest {

    @Autowired MockMvc mockMvc;

    @Test
    void vietnameseVariantHasVaryAndLanguage() throws Exception {
        mockMvc.perform(get("/public/products/42")
                .header(HttpHeaders.ACCEPT_LANGUAGE, "vi-VN"))
            .andExpect(status().isOk())
            .andExpect(
                header().string(
                    HttpHeaders.VARY,
                    containsString(HttpHeaders.ACCEPT_LANGUAGE)))
            .andExpect(
                header().string(
                    HttpHeaders.CONTENT_LANGUAGE, "vi"))
            .andExpect(
                jsonPath("$.name").value("Bàn phím"));
    }
}
~~~

Ví dụ lược imports/Test beans, giả định dataset sản phẩm 42 có bản dịch tiếng Việt. `MockMvc` kiểm tra HTTP response từ Spring, **không chứng minh CDN tôn trọng Vary**. Cần thêm end-to-end test qua edge thực, với cache key/cookie normalization của deployment thật.

### 15.5. Test Spring @Cacheable không bị thiếu locale

Ngoài HTTP test, test hai lời gọi:

~~~java
ProductDto vi = productService.getPublicProduct(42, "vi");
ProductDto en = productService.getPublicProduct(42, "en");

assertNotEquals(vi.name(), en.name());
~~~

Quan trọng hơn, kiểm tra repository cache miss count và Redis key namespace: hai locale phải có key khác khi DTO localized khác nhau. Nếu `@Cacheable` key chỉ chứa `productId`, test qua Spring proxy sẽ phát hiện bản `en` HIT nhầm `vi`. Test trực tiếp object tạo bằng `new` có thể bỏ qua proxy và **không kiểm tra được cache integration**.

### 15.6. Không dùng sleep ngẫu nhiên để test TTL và invalidation

TTL/CDN propagation là yếu tố thời gian. Trên môi trường test, dùng clock/test-controlled cache nếu có, hoặc chờ có timeout và poll điều kiện thay vì `Thread.sleep(100)` rồi kỳ vọng chính xác. Với event invalidation bất đồng bộ, assert **độ trễ nằm trong freshness bound**, không đòi hoàn tất ở một mili giây cố định khi contract không nói như vậy.

Đặt giới hạn thực nghiệm rõ: URL/variant count, cache size, request concurrency và load nguồn; không gửi test attack traffic vào CDN production hoặc quét tất cả Redis keys để xác nhận purge.

## 16. Bài thực hành tổng hợp và checklist thiết kế biến thể

### 16.1. Bối cảnh

Một hệ thống Spring Boot phục vụ sản phẩm công khai và thông tin người dùng riêng:

~~~text
GET /products/{id}                public product
GET /reports/{id}                 JSON hoặc HTML
GET /me/profile                   authenticated private
GET /categories/{id}/products     product list
PATCH /products/{id}/name         writer thay source
~~~

Hệ thống chạy nhiều JVM, có Redis CacheManager ở backend và CDN ở phía trước. Sản phẩm có bản địa hóa `vi`/`en`; gateway có thể nén HTTP response thành `gzip`/`br`. Database là nguồn chính thức; Redis chỉ là cache nội bộ, CDN lưu các HTTP representations công khai.

### 16.2. Nhiệm vụ thiết kế

1. **Vẽ dữ liệu đi qua các tầng:** browser cache → CDN → gateway → Spring → Redis → database. Chỉ rõ tầng nào tạo representation và tầng nào lưu DTO.
2. **Thiết kế product locale:** chọn `Vary: Accept-Language` trên `/products/{id}` hoặc URL `/vi/products/{id}`; nêu lý do, migration/SEO/API compatibility.
3. **Chuẩn hóa ngôn ngữ:** hỗ trợ tập `vi`/`en` hữu hạn, giải quyết q-values và fallback. Đảm bảo CDN/origin/Redis dùng chung ngữ nghĩa canonical locale.
4. **Định dạng:** kiểm tra `Accept` cho JSON/HTML nếu cùng URL; hoặc dùng `?format=`/extension được CDN key hóa chính xác.
5. **Compression:** kiểm tra response `Content-Encoding` và `Vary: Accept-Encoding` ở gateway, không lưu sai coding cho request khác.
6. **CORS:** nếu phản hồi `Access-Control-Allow-Origin` khác theo allowed Origin, thêm `Vary: Origin` và xác minh origin ngoài allowlist không được cho phép.
7. **Privacy:** `/me/profile` gửi policy `private, no-store` phù hợp và backend kiểm tra quyền trên mọi request; không dựa vào `Vary: Cookie` để shared-cache.
8. **Redis internal key:** nếu ProductDto localized, dùng `productId:resolvedLocale`; nếu ProductBase trung lập ngôn ngữ, giải thích vì sao không cần locale trong key DTO.
9. **Freshness:** cấu hình HTTP max-age/s-maxage và TTL nội bộ, event invalidation khi DB commit, ETag/304 cho đúng variant.
10. **Purge:** chứng minh update sản phẩm xử lý mọi HTTP variants liên quan, kể cả các cache POPs; đặt giới hạn source load sau purge.
11. **Stale-fill:** gây race loader nạp rev10, writer commit rev11 + evict, loader put muộn; áp version/generation guard nếu contract cần.
12. **Test bảo mật:** hai tài khoản, tenant, Origin, Cookie/Authorization khác nhau không được nhận response private của nhau từ CDN.
13. **Load test:** raw Accept-Language strings khác nhau cùng canonical locale, đo số variant entries, hit-rate, CDN/origin QPS, Redis memory và API p95/p99.
14. **Fault test:** Redis timeout, CDN bypass, TTL burst, invalidation lag, schema rollout, response 304 sai; không để lỗi làm DB quá tải.
15. **Báo cáo kiến trúc:** ghi rõ tập key dimensions hữu hạn, cache policies, các trường hợp không cache, giới hạn freshness, cách rollback và bằng chứng đo.

### 16.3. Bảng so sánh nên điền bằng số liệu thực

| Chỉ số | Không HTTP cache | CDN + Vary theo header | URL locale/format canonical |
| --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo |
| HTTP request errors/timeouts | Đo | Đo | Đo |
| CDN HIT/MISS/BYPASS | Không áp dụng | Đo | Đo |
| Origin QPS và DB read QPS | Đo | Đo | Đo |
| Redis hit rate, memory/eviction | Đo | Đo | Đo |
| Biến thể HTTP được giữ | Đo | Đo | Đo |
| Payload bytes/egress | Đo | Đo | Đo |
| Conditional 304 rate | Đo | Đo | Đo |
| Invalidation/purge lag | Đo | Đo | Đo |
| Stale response vượt SLO | Đo | Đo | Đo |
| Cross-user/cross-language incidents | Đo | Đo | Đo |
| CDN storage/operational cost | Đo | Đo | Đo |

Các ô “Đo” không phải kết quả benchmark có sẵn. Đo riêng cold cache, warm steady-state, nhiều edge locations, rolling deployment, update burst và purge lớn. Không kết luận từ average latency hoặc từ số HIT nếu chưa kiểm correctness.

### 16.4. Bảng lỗi thường gặp

| Lỗi | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Cùng URI khác body nhưng thiếu `Vary` | Cache trả nhầm ngôn ngữ/format | Gửi Vary đúng và kiểm CDN |
| Vary quá nhiều header không liên quan | Cardinality, low hit rate, memory tăng | Chỉ chọn chiều ảnh hưởng representation |
| Cache key edge bỏ qua `format` query | HTML/CSV/JSON bị lẫn | Cấu hình effective key đúng |
| Origin dùng `Accept-Language` nhưng Redis key chỉ có ID | Origin trả bản dịch sai dù HTTP Vary đúng | Key Redis chứa resolved locale |
| Compression không có Vary | Client nhận bytes sai content coding | Vary Accept-Encoding/edge policy |
| Reflect CORS Origin không có Vary | CORS metadata sai giữa sites | Vary Origin + allowlist |
| Dùng `Vary: Cookie` thay private policy | Rò nội dung hoặc keyspace lớn | private/no-store và authorization |
| Public response chứa Set-Cookie riêng | Shared cache có thể phát nhầm cookie | Tách cookie khỏi public cached response |
| ETag giống nhau cho representations khác | 304/range semantics sai | Validator đúng theo variant |
| Purge chỉ một variant | Còn bản cũ ở CDN | Purge theo resource/all dependencies |
| CDN xóa nhưng Redis chưa evict | Origin nạp lại stale vào CDN | Invalidation/version ở mọi tầng |
| CDN key normalization sai | Cache collision/cache poisoning | Trusted canonicalization và tests |
| `Vary: *` để xử lý mọi thứ | Không tái sử dụng được như mong muốn | Chọn cụ thể hoặc no-store/private |
| Đo chỉ `X-Cache: HIT` | Không biết backend stale/error | CDN + origin + freshness metrics |
| Purge toàn bộ cùng lúc | Cache stampede và DB outage | Rate-limited warmup và source budget |

### 16.5. Câu hỏi tự kiểm tra

- `Vary` là request header hay response header?
- Vary tham gia chọn **stored representation** như thế nào?
- Vì sao hai request cùng URL không nhất thiết dùng chung entry?
- Khi `Vary: Accept-Language`, những request fields nào được so?
- Vì sao raw `Accept-Language` tạo nhiều biến thể không cần thiết?
- Đưa locale vào URL khi nào giảm được số chiều header?
- `Accept` và `Accept-Encoding` khác nhau như thế nào?
- Tại sao gzip body không được trả tùy tiện cho identity-only client?
- Khi nào phải dùng `Vary: Origin` với CORS?
- Vì sao CORS Vary không tự trở thành authorization?
- `Vary: *` có nghĩa gì đối với reuse?
- Vì sao `Vary: Cookie` không thay thế `Cache-Control: private/no-store`?
- `no-cache` có đồng nghĩa không được lưu response không?
- Header `Set-Cookie` tự nó có bảo đảm không được shared-cache không?
- Strong ETag của JSON gzip và identity có thể dùng như thể bytes giống nhau không?
- Khi nhận `304`, cache phải dùng đúng biến thể như thế nào?
- CDN custom cache key có tự tôn trọng mọi `Vary` không?
- Tại sao một CDN HIT vẫn có thể là HTTP response sai hoặc stale?
- Khi Redis dùng `@Cacheable(key="#id")` cho DTO localized, `Vary` ở controller có sửa được lỗi không?
- Vì sao TTL CDN ngắn hơn Redis không tự bảo đảm độ mới sau DB commit?
- Một purge theo URL có chắc đã xóa hết biến thể trên mọi CDN không?
- Những metric nào đo được đúng hit rate, cardinality, p99 và stale-read rate cho từng biến thể?

**Kết luận:** Trong **Cache HTTP**, `Vary` cho cache biết **những request headers tham gia chọn biểu diễn**, giúp tránh dùng lại response sai khi cùng URL trả nhiều ngôn ngữ, media types, content codings hoặc CORS metadata. Nhưng `Vary` **không tự cấu hình CDN custom cache key, không tự thêm biến thể vào Redis/Spring Cache, không bảo đảm authorization và không thay thế TTL/invalidation**. Hãy quyết định biến thể nào nên nằm trong URL, header hay key nội bộ; chuẩn hóa tập giá trị an toàn, bảo vệ dữ liệu riêng bằng cache policy phù hợp, và thiết kế validator/304/purge theo từng representation. Đo **hit rate, variant cardinality, API p95/p99, origin/DB QPS, memory và freshness** cùng nhau để DATA_CACHING giảm độ trễ và tải nguồn mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**.
