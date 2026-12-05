# Phản hồi 304 và tái sử dụng biểu diễn đã lưu

> **Module:** DATA_CACHING · **Chương:** Cache HTTP
>
> Khi trình duyệt hoặc CDN đã lưu một biểu diễn HTTP của tài nguyên, việc tải lại toàn bộ body có thể lãng phí băng thông và thời gian. Cơ chế **conditional request** cho phép client hỏi máy chủ: “Biểu diễn tôi đang giữ có còn dùng được không?”. Nếu điều kiện phù hợp, máy chủ trả **`304 Not Modified`** thay vì gửi lại body; HTTP cache dùng **body đã lưu trước đó**, cập nhật metadata thích hợp và cung cấp kết quả cho người dùng. Điều quan trọng: **304 không chứa biểu diễn mới, không phải bằng chứng tài nguyên chưa bao giờ thay đổi và không thay thế cơ chế kiểm soát độ mới, quyền truy cập hoặc transaction nguồn**.

Trong DATA_CACHING, HTTP cache là một tầng bên ngoài Caffeine, Redis và database: nó giúp giảm dung lượng truyền, có thể giảm tải origin khi kết hợp freshness policy đúng, nhưng cũng có rủi ro serving stale, sai variant, rò dữ liệu người dùng và ghi nhận sai hiệu quả vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **`304 Not Modified`** và điều kiện tiên quyết để tái sử dụng một **stored response/representation**.
2. Phân biệt **fresh cache hit** (không cần gửi request), **validation bằng 304** (có request, thường không có response body) và **200 với body mới**.
3. Sử dụng đúng `ETag`/`If-None-Match` và `Last-Modified`/`If-Modified-Since`; biết sự khác nhau giữa strong và weak validators.
4. Giải thích thứ tự ưu tiên `If-None-Match` so với `If-Modified-Since`, và vì sao `304` chủ yếu liên quan conditional GET/HEAD, không phải mọi phương thức ghi.
5. Chọn `Cache-Control`, `Vary`, mức cache private/shared và validator theo đặc tính nội dung, auth, tenant, locale, compression, dữ liệu thay đổi.
6. Thiết kế Spring MVC endpoint kiểm tra metadata/version trước khi sinh body; phân biệt ETag sâu và `ShallowEtagHeaderFilter`.
7. Kiểm thử luồng 200 → conditional GET → 304 → tái sử dụng body → thay đổi nguồn → 200, cùng lỗi validator, stale metadata và quyền.
8. Theo dõi request 200/304, bytes saved, RTT, origin QPS, CDN hit, response age và freshness violations thay vì chỉ nhìn tỉ lệ 304.

**Câu hỏi trung tâm:** Khi nhận `304`, **client đang dùng lại chính xác body nào, cho variant nào, và điều gì bảo đảm việc dùng lại vẫn phù hợp với quyền và độ mới nghiệp vụ?**

## 2. HTTP cache là một tầng khác với application cache

~~~mermaid
flowchart LR
    U["Browser / Mobile HTTP client"] --> B["Browser private HTTP cache"]
    B --> C["CDN / Reverse proxy shared HTTP cache (nếu có)"]
    C --> S["Spring API / Origin"]
    S --> L1["Caffeine trong JVM"]
    L1 --> L2["Redis cache"]
    L2 --> DB["DB / API nguồn"]
~~~

Các tầng không tự đồng bộ với nhau. Ví dụ Redis L2 đã xóa sản phẩm sau commit nhưng CDN vẫn giữ một bản HTTP response được phép dùng cho tới khi hết freshness; hoặc browser có cached response từ request trước và dùng nó mà không liên hệ Redis hay Spring.

| Tầng | Đơn vị được giữ | Quyết định tái sử dụng |
| --- | --- | --- |
| Browser HTTP cache | Stored HTTP response: status, header metadata, representation data | Request method, URI, `Vary`, freshness, validators, directives |
| CDN/Reverse proxy | Stored HTTP response chung cho nhiều clients theo cache key/policy | Cache key, request headers, privacy, TTL, revalidation, purge |
| Spring Cache/Caffeine/Redis | Value/DTO theo application key | `@Cacheable`, TTL, eviction, invalidation, version |
| DB/API nguồn | Dữ liệu có thẩm quyền | Transaction, isolation, revision, authorization |

**Ví dụ:** API `GET /api/catalog/products/982?lang=vi` trả JSON product card. ETag của HTTP biểu diễn JSON **không bắt buộc trùng** revision Redis key hay version DB: nó phải phản ánh **selected representation** mà HTTP client đang giữ, bao gồm những chiều ảnh hưởng nội dung được gửi.

## 3. Ba đường đi: cache fresh, trả 304 và gửi 200 mới

### 3.1. Cache còn fresh: không cần hỏi origin

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "product-982-v7-json-vi"
Content-Type: application/json
Vary: Accept-Language, Accept-Encoding

{"id":982,"name":"Bàn làm việc","revision":7}
~~~

Trong 60 giây freshness của response theo policy này, một HTTP cache phù hợp có thể phục vụ ngay bản đã lưu cho một request tương đương, **không gửi conditional GET**. Các yếu tố như `Age`, thời gian lưu trữ, response date, cache directives và intermediary policies có thể khiến thời gian còn fresh thực tế nhỏ hơn 60 giây tại một hop.

### 3.2. Cache đã cũ hoặc phải xác minh: conditional GET nhận 304

~~~http
GET /api/catalog/products/982?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "product-982-v7-json-vi"
~~~

Nếu biểu diễn đang được chọn ở origin vẫn có ETag khớp theo quy tắc `If-None-Match`:

~~~http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:00:00 GMT
ETag: "product-982-v7-json-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
~~~

`304` **không gửi representation body**. Cache xác định stored response tương ứng và tái sử dụng body JSON `revision=7` đã lưu, đồng thời cập nhật metadata theo HTTP caching rules. Nếu trước đó browser không có bản body thích hợp, `304` đơn độc **không thể tái tạo nội dung sản phẩm**.

### 3.3. Nguồn đã đổi: conditional GET nhận 200 với body mới

~~~http
GET /api/catalog/products/982?lang=vi HTTP/1.1
Host: api.example.test
If-None-Match: "product-982-v7-json-vi"
~~~

~~~http
HTTP/1.1 200 OK
ETag: "product-982-v8-json-vi"
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json

{"id":982,"name":"Bàn làm việc mới","revision":8}
~~~

Khi ETag của biểu diễn được chọn đã đổi, server phải gửi kết quả bình thường phù hợp, thường là `200 OK` kèm body mới cho GET thành công. Những status khác như `404`, `403`, `500` vẫn có thể phát sinh theo resource/auth/error contract; không giả mọi conditional request chỉ có 200 hoặc 304.

### 3.4. Dòng thời gian trực quan

~~~mermaid
sequenceDiagram
    participant B as Browser HTTP Cache
    participant O as Spring / Origin
    participant D as DB
    B->>O: GET /products/982
    O->>D: Load revision 7
    D-->>O: Body rev7 + metadata
    O-->>B: 200 + ETag "v7" + body
    Note over B: Cache lưu selected response
    B->>B: Cache fresh: phục vụ ngay, không HTTP request
    Note over B: Cache stale hoặc cần validation
    B->>O: GET + If-None-Match "v7"
    O->>D: Kiểm tra revision hiện tại
    D-->>O: Vẫn revision 7
    O-->>B: 304 + metadata, không body
    B->>B: Ghép metadata và dùng lại body rev7
    Note over D: Writer commit revision 8
    B->>O: GET + If-None-Match "v7"
    O->>D: Kiểm tra revision
    D-->>O: Revision 8
    O-->>B: 200 + ETag "v8" + body mới
~~~

**Lợi ích của 304:** tiết kiệm body bytes khi resource không đổi. Nhưng một conditional request vẫn tốn **network RTT, xử lý request và có thể một lần kiểm tra version ở nguồn**. Nếu mục tiêu là giảm DB QPS, cần xem origin có thể kiểm tra version rẻ hơn việc tái sinh body hay không; 304 không tự làm source lookup miễn phí.

## 4. Stored representation được tái sử dụng như thế nào?

### 4.1. 304 là một tín hiệu cập nhật metadata, không phải body thay thế

Một HTTP cache phù hợp có thể giữ thông tin của response trước:

~~~text
Primary cache key:
  GET https://api.example.test/api/catalog/products/982?lang=vi
Secondary selection:
  Accept-Language: vi
  Accept-Encoding: gzip

Stored response:
  status: 200
  Content-Type: application/json
  Content-Encoding: gzip  (nếu thực tế lưu encoded variant)
  ETag: "product-982-v7-json-vi-gzip"
  Cache-Control: public, max-age=60
  Vary: Accept-Language, Accept-Encoding
  body: <bytes đã được lưu từ response 200>
~~~

Khi cache gửi `If-None-Match` và nhận `304`, nó cần:

1. **Tìm đúng stored response** liên quan đến điều kiện được xác minh; không lấy body tùy ý có cùng URI nhưng khác variant.
2. **Cập nhật stored response header fields/metadata** theo quy tắc HTTP cache validation, bao gồm các header được cung cấp bởi response 304 khi áp dụng.
3. **Tính lại freshness/tuổi** từ metadata có hiệu lực (ví dụ `Date`, `Age`, `Cache-Control`), không đơn giản giả “304 = luôn fresh thêm 1 giờ”.
4. **Phục vụ representation body đã lưu** cho yêu cầu phù hợp; server không cần truyền body lần nữa.

Một HTTP client chưa có stored response/biểu diễn thích hợp **không thể hiển thị JSON chỉ từ `304`**. Nếu client tự dựng `If-None-Match` bằng token lưu riêng nhưng đã làm mất body, nó cần một GET không điều kiện hoặc một chiến lược phục hồi rõ.

### 4.2. Cache không chỉ lưu mỗi ETag

ETag **không phải** body và không thay thế response metadata. Nếu chỉ lưu ETag vào localStorage rồi xóa cached response body, nhận 304 sẽ không đủ dữ liệu để trả cho caller. Cần lưu **toàn bộ representation tương ứng** hoặc để HTTP cache của browser/CDN quản lý nó.

### 4.3. Có thể có nhiều stored responses cho cùng URI

Hai request cùng `/products/982` có thể chọn nội dung khác nhau do `Accept-Language`, `Accept-Encoding`, `Accept`, authorization context hay query params. Không được ghép body tiếng Anh với validator của tiếng Việt. `Vary` và cache key strategy phải phản ánh các chiều content negotiation thực sự ảnh hưởng representation.

### 4.4. Nếu không có stored response thì sao?

Một client tự gửi:

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "product-982-v7"
~~~

nhưng không lưu body version 7 thì origin **có thể hợp lệ trả 304** nếu điều kiện của request thỏa. Vấn đề là ở client: nó **đã tự hứa đang có một representation dùng lại được** nhưng thực tế đã mất. Giải pháp: đồng bộ vòng đời validator với body; khi body mất thì bỏ conditional header và yêu cầu full response.

## 5. ETag và If-None-Match: validator theo biểu diễn

`ETag` là một **opaque entity tag** do origin cung cấp, ví dụ `"p982-r7-vi-json"`. Client không cần hiểu cách máy chủ tính nó; chỉ cần lưu cùng representation và gửi lại qua `If-None-Match` khi cần validation.

### 5.1. Strong ETag

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p982-vi-json-rev7"
Cache-Control: public, max-age=30

{"id":982,"name":"Bàn làm việc"}
~~~

Một strong ETag phải thể hiện **byte-level equivalence** của selected representation theo HTTP validator semantics. Nếu server thay đổi bytes có ý nghĩa với strong comparison (chẳng hạn serializer thêm field, đổi thứ tự field, khác encoding representation) nhưng vẫn giữ một strong ETag cũ, client có thể nhận `304` sai.

Không bắt buộc hash toàn bộ body: dùng revision/phiên bản build đủ chắc chắn rằng bất kỳ thay đổi nào của **representation data** cũng đổi tag. Cần xét tất cả nguồn phụ thuộc: sản phẩm, category name nhúng vào DTO, locale, projection, API schema version, content coding.

### 5.2. Weak ETag

~~~http
ETag: W/"p982-semantic-rev7"
~~~

Tiền tố `W/` biểu thị **weak validator**. Nó cho phép server nói rằng hai biểu diễn có thể được xem là tương đương về mặt ngữ nghĩa cho mục đích cache validation ngay cả khi bytes không hoàn toàn giống. Ví dụ JSON khác whitespace nhưng ý nghĩa business không đổi.

| Tiêu chí | Strong ETag | Weak ETag |
| --- | --- | --- |
| Ký hiệu | `"abc"` | `W/"abc"` |
| Strong comparison | Có thể match nếu tag và strength đáp ứng điều kiện | Không đạt strong comparison |
| Weak comparison | Có thể match cùng opaque tag | Có thể match cùng opaque tag |
| `If-None-Match` khi GET/HEAD | Dùng **weak comparison** | Dùng **weak comparison** |
| `If-Match` để chặn lost update | Yêu cầu **strong comparison** | Weak validator không đủ |
| `If-Range` cho byte ranges | Strong validator phù hợp | Weak ETag không phù hợp |

**Quan trọng:** `If-None-Match` với GET dùng weak comparison, nên request `If-None-Match: W/"abc"` có thể match current ETag `"abc"`. Nhưng `If-Match` trong optimistic concurrency control có mục đích khác, không được đánh đồng.

### 5.3. If-None-Match có thể chứa nhiều ETag

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "p982-v6", W/"p982-v7", "p982-alt-v7"
~~~

Origin xác định **selected representation hiện tại** và so với danh sách theo weak comparison. Khi có một tag phù hợp, điều kiện `If-None-Match` là **false** (“không thực hiện method bình thường vì representation chưa khác đối với điều kiện”), với GET/HEAD server có thể trả `304` thay body. Nếu không tag nào match, xử lý request bình thường.

~~~http
If-None-Match: *
~~~

Dạng `*` có ý nghĩa “nếu resource hiện có representation”, thường liên quan precondition cho các phương thức khác; **không** coi nó là ETag literal của một đối tượng. Với GET/HEAD và resource đang tồn tại, có thể nhận `304` theo semantics điều kiện; với thao tác ghi có thể là `412 Precondition Failed` thay vì 304.

### 5.4. 304 không chứng minh DB không đổi

Một ETag có thể dựa vào revision của **HTTP representation đã chọn**. DB row thay đổi một trường nội bộ không ảnh hưởng representation đó thì ETag có thể giữ nguyên và trả 304 đúng về HTTP. Ngược lại, một thay đổi serializer/UI projection không đổi row revision nhưng đổi JSON bytes có thể cần ETag khác.

Chọn validator từ **đầu ra theo contract API**, không mặc định tái sử dụng Redis cache version hoặc DB timestamp của một row bất kỳ là đủ.

### 5.5. ETag không phải bí mật hay chữ ký bảo mật

ETag có thể xuất hiện trong DevTools, logs, CDN và được client gửi lại. Không đưa token, user ID, email, secrets hoặc hash không được xem xét về tính riêng tư vào ETag. Một opaque version string theo resource/schema là đủ. ETag chỉ là validator, **không cấp quyền** đọc tài nguyên.

## 6. Last-Modified và If-Modified-Since

Một cơ chế validator khác là thời điểm cập nhật representation:

~~~http
HTTP/1.1 200 OK
Last-Modified: Fri, 04 Dec 2026 10:30:00 GMT
Cache-Control: public, max-age=30
Content-Type: application/json

{"id":982,"name":"Bàn làm việc"}
~~~

Khi cần xác minh:

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-Modified-Since: Fri, 04 Dec 2026 10:30:00 GMT
~~~

Nếu selected representation chưa được sửa sau thời điểm đó theo quy tắc HTTP, server có thể trả `304` cho GET/HEAD.

### 6.1. Last-Modified có độ phân giải giới hạn

HTTP-date thường có độ phân giải **giây**, trong khi dữ liệu DB có thể cập nhật nhiều lần trong cùng giây. Ví dụ:

~~~text
10:30:00.100: product rev 7, Last-Modified 10:30:00 GMT
10:30:00.900: product rev 8, Last-Modified 10:30:00 GMT
10:30:01.100: client If-Modified-Since 10:30:00 GMT
~~~

Nếu origin chỉ so sánh Last-Modified làm tròn giây, nó **có thể trả 304 sai** dù JSON đã thay đổi trong cùng giây. Giải pháp thường là dùng **ETag gắn với revision/representation**, và chỉ dùng Last-Modified làm validator phụ khi thích hợp.

### 6.2. Nếu có cả hai điều kiện

~~~http
GET /api/catalog/products/982 HTTP/1.1
If-None-Match: "p982-r7"
If-Modified-Since: Fri, 04 Dec 2026 10:30:00 GMT
~~~

**`If-None-Match` có ưu tiên so với `If-Modified-Since`**. Khi `If-None-Match` hiện diện, recipient phải bỏ qua `If-Modified-Since` cho việc đánh giá điều kiện này. Vì vậy một ETag **không match** không được bị biến thành 304 chỉ vì timestamp trông có vẻ giống.

### 6.3. Chọn timestamp chính xác cho resource tổng hợp

Nếu một JSON card chứa product title + brand name + localized price, timestamp `product.updated_at` **không đủ** nếu brand đổi tên hoặc price index cập nhật. Có thể dùng revision của materialized view hoặc timestamp đại diện cho **toàn bộ dependency graph**. Đồng hồ nguồn lệch nhau giữa services cũng khiến Last-Modified khó đáng tin.

## 7. Thứ tự xử lý preconditions và các mã trạng thái

Một origin thực hiện:

1. Xác định resource, authorization và **selected representation** theo request.
2. Đánh giá preconditions theo HTTP semantics. Trong đường GET/HEAD đơn giản: ưu tiên `If-None-Match` nếu có; nếu không có mới xét `If-Modified-Since`.
3. Nếu điều kiện cho thấy representation không đổi đối với GET/HEAD phù hợp, trả `304 Not Modified` với metadata cần thiết; nếu đã đổi, xử lý request bình thường (`200`/status phù hợp).
4. Với những phương thức khác, `If-None-Match` false thường dẫn tới **`412 Precondition Failed`**, **không** là 304. Các preconditions khác như `If-Match`/`If-Unmodified-Since` có semantics và precedence riêng.

| Request | Resource hiện tại | Kết quả điển hình |
| --- | --- | --- |
| GET, không điều kiện | Có thể đọc | `200 OK` và body |
| GET, `If-None-Match` khớp | Biểu diễn hiện tại phù hợp validator | `304 Not Modified`, không body |
| GET, `If-None-Match` không khớp | Selected representation đã khác | `200 OK` và body mới |
| GET, chỉ `If-Modified-Since`, không sửa kể từ mốc | Điều kiện hợp lệ | `304 Not Modified` |
| GET, có cả hai header, ETag không khớp | Timestamp cũ có thể trùng | Xét `If-None-Match`; không trả 304 vì timestamp |
| HEAD, validator khớp | Cùng logic validation | Có thể `304`; HEAD cũng không gửi body |
| PUT, `If-None-Match: *` và resource đã có | Điều kiện “chỉ tạo khi chưa có” không đạt | `412 Precondition Failed` |
| PUT, `If-Match` không khớp | Optimistic precondition fail | `412 Precondition Failed` |
| GET, không có quyền | Không được xem representation | `401`/`403`/status bảo vệ quyền phù hợp; không dùng 304 để bypass auth |
| GET, resource không tồn tại | Không có selected 200 representation hiện hành | Thường `404` theo contract, không “304 vì có token cũ” |

**Lưu ý:** Bảng là các trường hợp thông thường, không thay thế toàn bộ HTTP conditional request evaluation (các điều kiện đồng thời, resource state và phương thức cụ thể). Cần dùng HTTP framework đúng semantics thay vì tự viết so sánh chuỗi tùy tiện.

### 7.1. If-None-Match không phải If-Match

`If-None-Match` thường phục vụ **cache revalidation** và một số conditional writes; với GET nó khớp thì dẫn đến 304. `If-Match` dùng **strong comparison** để bảo vệ conditional updates: “chỉ cập nhật nếu resource vẫn ở phiên bản tôi thấy”. Nếu nó không khớp, kết quả thường là `412`.

~~~http
PUT /api/catalog/products/982 HTTP/1.1
If-Match: "product-982-r7"
Content-Type: application/json

{"name":"Bàn làm việc mới"}
~~~

Ở đường write, server phải kiểm tra điều kiện và thực hiện update có tính nguyên tử tại **nguồn có thẩm quyền** (ví dụ conditional UPDATE theo revision). Chỉ đọc ETag rồi `SET Redis` không chống được lost updates của DB.

### 7.2. Không gán 304 cho mọi “không có gì xảy ra”

`304` có nghĩa đặc biệt với **conditional requests** và stored representation. Nó **không** phải thông báo chung cho “không có dữ liệu mới trong queue”, “đã gửi POST nhưng không đổi row”, “cache Redis hit”, hay “DB transaction commit không thay dữ liệu”. Với GET của API trả danh sách rỗng hợp lệ, status thường vẫn là `200` với body danh sách rỗng; nếu body đó chưa đổi và client có validator, 304 có thể phù hợp.

## 8. Cache-Control quyết định khi nào cần tái xác minh

Validator là **cách** so sánh nội dung; cache directive là một phần của **chính sách khi nào** cache được phép tái sử dụng mà không hỏi origin.

| Header trên response | Ý nghĩa quan trọng | Quan hệ với 304 |
| --- | --- | --- |
| `Cache-Control: public, max-age=60` | Cache phù hợp có thể tái sử dụng khi response còn fresh, kể cả shared cache nếu các điều kiện khác cho phép | Khi stale, cache có thể validation bằng ETag/Last-Modified |
| `Cache-Control: private, max-age=60` | Response dành cho private cache; shared cache không được lưu | Browser có thể lưu và revalidate sau khi stale |
| `Cache-Control: no-cache` | Cache có thể lưu nhưng **phải revalidate** trước khi dùng lại theo directive | Rất phù hợp với validator khi muốn xác minh mỗi lần |
| `Cache-Control: no-store` | Cache tuân thủ không được lưu request/response trong phạm vi directive | Thường không có stored representation để ghép body 304 |
| `Cache-Control: max-age=0` | Response có freshness lifetime bằng 0; có thể được giữ nhưng thường lập tức stale | Có thể dẫn đến validation, không phải đồng nghĩa tuyệt đối với no-store |
| `Cache-Control: must-revalidate` | Khi stale, không được tùy tiện dùng lại nếu chưa validation thành công theo rules | Không được xem lỗi origin như chấp thuận dùng stale vô hạn |
| `Cache-Control: s-maxage=120` | Shared cache có freshness lifetime riêng, thường ưu tiên hơn max-age cho shared cache | Browser/private không được hiểu là s-maxage cho mình |
| `stale-while-revalidate`/`stale-if-error` | Cho phép một số stale reuse trong cửa sổ được khai báo và khi điều kiện phù hợp | Không tự tạo quyền stale cho dữ liệu nhạy; hỗ trợ tùy cache |

### 8.1. no-cache khác no-store

~~~http
Cache-Control: private, no-cache
ETag: "profile-v12"
~~~

Private cache có thể lưu response nhưng cần liên hệ origin để **revalidate trước khi tái sử dụng**. Điều này có thể cho 304 và tiết kiệm body, nhưng vẫn có network request. Ngược lại:

~~~http
Cache-Control: private, no-store
~~~

là yêu cầu không lưu; không nên kỳ vọng 304 body reuse. `no-store` không tự bảo đảm xóa một bản cũ đã được lưu trước khi response mới đến; khi đổi chính sách bảo mật, cân nhắc purge/versioning và các bước bảo vệ bổ sung.

### 8.2. max-age không phải cam kết dữ liệu nghiệp vụ mới nhất

`max-age=60` cho phép browser/cache phục vụ bản đã lưu trong cửa sổ freshness. Nếu DB commit sản phẩm mới ở giây 5, browser có thể vẫn hiện bản cũ trong phần thời gian còn lại mà **không hề gửi request** để server có cơ hội trả 304 hay 200.

Vì vậy HTTP caching phải xuất phát từ **freshness budget**. Với read-your-writes hoặc quyền nhạy, dùng cache bypass, revision token, cache invalidation/purge, hoặc no-store/validation theo contract. **ETag không “đẩy” thay đổi từ server tới client.**

### 8.3. Một lần 304 có thể cập nhật freshness metadata

Origin trả `304` kèm `Cache-Control`, `ETag`, `Date` và các header áp dụng; cache dùng chúng để cập nhật stored response theo rules. Nếu response 304 thay đổi `max-age`, cache phải xử lý header metadata mới theo semantics, không mặc định giữ TTL cũ hoặc reset bằng một con số hardcode bất kể `Age` và response date.

### 8.4. Đừng để cache nhiều tầng tự “nhân TTL”

Ví dụ origin để `max-age=60`, CDN nhận response đã có `Age: 40` rồi chuyển tới browser; browser không được giả response vừa ra lò với full 60 giây nguyên vẹn nếu metadata tuổi cho thấy đã qua 40 giây. Tương tự CDN có chính sách edge TTL riêng phải kiểm tra còn đáp ứng contract công bố. Việc kiểm tra revalidation qua 304 cần quan sát **từng hop**, không chỉ header ở origin.

## 9. Vary: tái sử dụng đúng selected representation

HTTP cache không chỉ kiểm tra URI. Nếu origin chọn representation theo một số request headers, `Vary` nói cho cache biết những chiều nào ảnh hưởng lựa chọn.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept-Encoding
ETag: "product-982-v7-vi-identity"
Cache-Control: public, max-age=60

{"id":982,"name":"Bàn làm việc"}
~~~

Nếu sau đó client gửi `Accept-Language: en`, cache không được tái sử dụng nguyên body tiếng Việt chỉ vì path và database revision giống nhau. Origin có thể tạo variant en với ETag khác:

~~~http
HTTP/1.1 200 OK
Content-Language: en
Vary: Accept-Language, Accept-Encoding
ETag: "product-982-v7-en-identity"
Cache-Control: public, max-age=60

{"id":982,"name":"Desk"}
~~~

### 9.1. Vary và ETag phải thống nhất với nhau

Hai phép kiểm tra có trách nhiệm khác nhau:

- **`Vary`** giúp cache chọn **stored response phù hợp request headers**.
- **`ETag`/`Last-Modified`** giúp xác minh **stored response đã chọn còn tương đương với selected representation hiện tại hay không**.

Nếu variant en và vi có cùng strong ETag nhưng bytes khác nhau, server đã phá giả định strong validator. Với gzip và identity content coding, khi representation data bytes khác nhau, không nên dùng chung một **strong** ETag không phân biệt variant; có thể dùng validator riêng hoặc chiến lược weak validator phù hợp với HTTP semantics. Khi cấu hình CDN nén hoặc biến đổi nội dung, phải kiểm tra ETag thực trên đường đi.

### 9.2. Content negotiation có thể phức tạp hơn locale

| Yếu tố request | Ví dụ biến thể | Thiết kế |
| --- | --- | --- |
| `Accept-Language` | Bản tiếng Việt vs tiếng Anh | `Vary` phù hợp và validator per variant |
| `Accept-Encoding` | gzip/br/identity | Không dùng strong validator sai khi content coding khác |
| `Accept` | JSON vs XML | Vary theo request header được dùng nếu cùng URI |
| Query string | `?lang=vi&currency=VND` | URI thường là thành phần của primary cache key |
| Tenant/principal | Giá, visibility, permission | Ưu tiên private/no-store; **không tin Vary làm biện pháp kiểm soát quyền** |
| Thiết bị/experiments | Mobile view vs desktop, feature variant | Tránh Vary theo header có cardinality quá lớn nếu không cần |

### 9.3. Vary: * không giống một Vary header cụ thể

`Vary: *` biểu thị sự lựa chọn representation không thể được xác định bằng cách so khớp các request headers được liệt kê theo cách thông thường; cache không thể dùng bản lưu này cho một request sau chỉ bằng tiêu chí matching thông thường. Không dùng `Vary: *` như cách “cache cho mọi biến thể”.

### 9.4. Vary: Cookie không giải quyết bảo mật

`Vary: Cookie` có thể làm cache key liên quan tới toàn bộ Cookie header, gây tăng cardinality và giảm hit rate; nó **không phải cơ chế xác thực hay cách ngăn rò dữ liệu được bảo đảm**. Đối với response cá nhân, dùng `Cache-Control: private` hoặc `no-store` tùy contract, kiểm tra quyền tại origin và cấu hình CDN/shared cache không lưu/không phục vụ nhầm.

## 10. Response 304 nên chứa header nào?

Một response `304` phải mang đủ thông tin để cache đánh giá và cập nhật stored response theo HTTP semantics. Các header thường có:

~~~http
HTTP/1.1 304 Not Modified
Date: Sat, 05 Dec 2026 03:01:00 GMT
ETag: "product-982-v7-vi-identity"
Cache-Control: public, max-age=60
Last-Modified: Fri, 04 Dec 2026 10:30:00 GMT
Vary: Accept-Language, Accept-Encoding
~~~

### 10.1. Bản chất của những header

| Header | Tác dụng |
| --- | --- |
| `Date` | Thông tin thời điểm phát sinh response, cần thiết cho tính tuổi/freshness |
| `ETag` | Validator của selected representation đang được xác nhận |
| `Last-Modified` | Validator thời gian, bổ trợ nếu có ý nghĩa |
| `Cache-Control` | Freshness và quy tắc lưu/tái sử dụng |
| `Expires` | Freshness kiểu HTTP-date khi được dùng |
| `Vary` | Tiêu chí chọn đúng stored response variant |
| `Content-Location` (nếu áp dụng) | Thông tin định danh selected representation ở các trường hợp phù hợp |

Không phải mọi header bắt buộc xuất hiện trên mọi `304`, nhưng origin nên cung cấp các header có ý nghĩa cho việc **cache update** và metadata nhất quán với response 200 tương ứng, theo HTTP specifications. Đừng gửi một bộ header cache policy khác nhau ngẫu nhiên giữa 200 và 304.

### 10.2. Tuyệt đối không gửi JSON body của 304

~~~http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: no-cache
~~~

Đây là một response không có representation body. Không viết:

~~~http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"id":982,"revision":7}
~~~

với kỳ vọng client sẽ parse JSON. HTTP `304` là **bodyless status**; payload như vậy không có ý nghĩa body theo protocol và có thể làm lỗi clients/proxies. Không được gọi `ResponseEntity.status(304).body(dto)` hoặc write trực tiếp output stream như thể status là 200.

### 10.3. Content-Length trên 304

Không gửi `Content-Length` bằng độ dài “0” chỉ để nói 304 không có body, và đừng tùy tiện giữ content length từ response khác. HTTP quy định trường hợp được gửi `Content-Length` trên 304 rất hạn chế: giá trị phải bằng số octet **đáng lẽ được gửi trong body của 200 tương ứng**. Đối với API ứng dụng đơn giản, thường **bỏ header này** trên 304 để tránh nhầm lẫn; framework/proxy được phép xử lý các header representation có ngữ nghĩa thích hợp.

### 10.4. Metadata khác phải xem quy tắc kết hợp

Khi cache nhận 304, nó không chỉ lấy `Date` mới rồi giữ nguyên mọi header cũ một cách vô điều kiện. Các trường metadata có mặt trong 304 có thể **thay thế/cập nhật** các trường tương ứng trên stored response theo quy tắc cache update; nếu có nhiều stored responses và validators, cache phải chọn đúng những stored responses được xác minh để cập nhật.

Ví dụ origin đổi `Cache-Control` từ `max-age=300` sang `max-age=30` mà vẫn trả 304 vì representation bytes không đổi: cache cần cập nhật freshness policy, không mặc định tiếp tục phục vụ 5 phút vì body không đổi.

### 10.5. HEAD và GET: dùng đúng thứ có thể tái sử dụng

HEAD cho phép nhận metadata tương ứng GET mà không nhận body. Một response HEAD có thể giúp xác minh/cập nhật cached GET response khi điều kiện phù hợp theo HTTP caching rules, nhưng HEAD **không cung cấp body mới**. Nếu browser chưa giữ body thích hợp, chỉ dựa vào HEAD hay 304 không đủ để hiển thị dữ liệu.

## 11. Thiết kế endpoint Spring MVC: kiểm tra version trước khi tạo body

Đối với API có body nặng, kiểm tra ETag bằng **metadata rẻ** trước khi serialize toàn bộ JSON mới là lợi ích lớn. Ví dụ sau giả định Java 17, Spring MVC, database primary là nguồn có thẩm quyền cho `revision` và `updatedAt`.

### 11.1. Key, snapshot và repository contract

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}
~~~

~~~java
// ProductCard.java
public record ProductCard(
        long productId,
        String name,
        String locale,
        long revision
) {}
~~~

~~~java
// ProductVersion.java
import java.time.Instant;

public record ProductVersion(
        long revision,
        Instant lastModified
) {}
~~~

~~~java
// ProductHttpRepository.java
import java.util.Optional;

public interface ProductHttpRepository {
    // Nguồn có thẩm quyền; kiểm tra scope/visibility riêng.
    Optional<ProductVersion> findVersion(ProductKey key);

    // Phải đọc cùng snapshot/revision đã được xác minh
    // hoặc retry khi revision thay đổi.
    Optional<ProductCard> findCardAtRevision(
            ProductKey key, long revision);
}
~~~

**Hợp đồng rất quan trọng:** `findVersion` và `findCardAtRevision` phải có semantics đủ chặt để tránh việc source đổi giữa kiểm tra validator và đọc body. Nếu repository không thể đọc snapshot theo revision, service cần transaction consistent snapshot hoặc retry metadata/body khi phát hiện thay đổi.

### 11.2. Tạo validator ổn định cho selected representation

~~~java
// ProductHttpValidators.java
public final class ProductHttpValidators {
    private ProductHttpValidators() {}

    public static String etag(ProductKey key, long revision) {
        // Strong validator CHỈ đúng nếu revision thay đổi
        // với mọi thay đổi bytes của representation JSON này.
        String opaque = "card-json-v3-"
                + key.tenantId() + "-"
                + key.productId() + "-"
                + key.locale() + "-r" + revision;
        return "\"" + opaque + "\"";
    }
}
~~~

Ví dụ đưa `tenantId` vào opaque tag để minh họa scope; trong production không nên để lộ mã định danh nhạy/PII trong validator. Có thể dùng một opaque, non-reversible identifier hoặc per-resource version token thay thế. `json-v3` là contract serializer/projection version; nếu body khác theo currency/content negotiation, validator phải phản ánh thêm những chiều đó.

### 11.3. Controller xử lý GET conditional

~~~java
// ProductHttpController.java
import java.time.Instant;
import java.util.Optional;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public final class ProductHttpController {
    private final ProductHttpRepository repository;

    public ProductHttpController(ProductHttpRepository repository) {
        this.repository = repository;
    }

    @GetMapping(
        path = "/api/public/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> getCard(
            @PathVariable("id") long id,
            @RequestHeader(value = "Accept-Language",
                           defaultValue = "vi") String locale,
            WebRequest webRequest) {

        // API công khai minh họa; nếu có tenant/auth, xác định
        // từ trusted security context trước khi checkNotModified.
        ProductKey key = new ProductKey(1L, id, locale);
        Optional<ProductVersion> found =
                repository.findVersion(key);
        if (found.isEmpty()) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).build();
        }

        ProductVersion version = found.get();
        String etag = ProductHttpValidators.etag(
                key, version.revision());
        long lastModified = version.lastModified().toEpochMilli();

        CacheControl policy = CacheControl.maxAge(
                java.time.Duration.ofSeconds(30))
                .cachePublic();

        // Spring WebRequest kiểm tra If-None-Match /
        // If-Modified-Since theo HTTP conditional semantics.
        if (webRequest.checkNotModified(etag, lastModified)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                    .eTag(etag)
                    .lastModified(lastModified)
                    .cacheControl(policy)
                    .varyBy("Accept-Language", "Accept-Encoding")
                    .build();
        }

        ProductCard card = repository.findCardAtRevision(
                key, version.revision()).orElseThrow(
                () -> new IllegalStateException(
                        "Snapshot changed during representation read"));

        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModified)
                .cacheControl(policy)
                .varyBy("Accept-Language", "Accept-Encoding")
                .body(card);
    }
}
~~~

**Các giả định phải nói rõ trước khi dùng mẫu này:**

1. Endpoint minh họa dữ liệu **công khai**. Nếu là dữ liệu user/tenant riêng tư, cần xác thực, kiểm tra quyền **trước** khi xét validator và dùng policy `private`/`no-store` phù hợp. Không hardcode tenant 1 trong app đa tenant thật.
2. `locale` lấy từ request header là ví dụ đơn giản; thực tế phải chuẩn hóa locale, giới hạn accepted values, map vào representation đúng. Nếu API luôn cố định ngôn ngữ theo query param thì `Vary` có thể khác.
3. `ProductHttpRepository` trong ví dụ là **interface**, không có implementation; nó phải bảo đảm version và card thuộc cùng snapshot. Nếu chưa hỗ trợ đọc theo revision, cân nhắc transaction snapshot/đọc object rồi hash, nhưng việc đọc object có thể làm giảm lợi ích CPU của 304.
4. Java class `ProductKey`, `ProductCard`, `ProductVersion`, validator, repository và controller được đặt ở các file riêng khi biên dịch. Dependency Spring Web phải có trong project.
5. Strong ETag từ revision chỉ hợp lệ nếu **mọi biến thể byte-level representation** dùng tag này được version hóa đầy đủ. HTTP compression/serialization/proxy transformation có thể đòi chiến lược ETag và `Vary` điều chỉnh.
6. `WebRequest.checkNotModified` được dùng để tránh tự cài sai precedence/weak comparison. Cần integration test thật để xác minh response headers/status với phiên bản Spring đang sử dụng.

### 11.4. Vì sao không chỉ gọi DB để lấy body rồi hash?

Nếu API phải dựng một báo cáo JSON 5 MB từ nhiều query trước khi tạo ETag, origin vẫn chịu phần lớn chi phí CPU/DB; 304 chỉ tiết kiệm body truyền qua mạng. Với representation lớn và có revision metadata đáng tin, kiểm tra revision trước giúp **tránh serialization và một số source reads**.

### 11.5. Chú ý cuộc đua giữa kiểm tra version và gửi body

~~~text
t0 GET metadata -> revision 7
t1 Writer COMMIT revision 8
t2 Controller đọc body revision 8
t3 Server trả 200 body rev8 nhưng ETag "rev7"
~~~

Nếu `findCardAtRevision` không thực sự giữ snapshot, đây là lỗi HTTP validator: lần tới client có thể nhận 304 dựa vào tag không tương ứng body đã lưu. Phải đọc cùng transaction snapshot, dùng revision-specific read hoặc so lại version sau khi tạo body và retry có giới hạn. **HTTP 304 không thay thế database consistency**.

## 12. ETag sâu và ShallowEtagHeaderFilter trong Spring

Có hai cách tạo ETag phổ biến cần phân biệt theo **chi phí thực sự tiết kiệm**:

| Lựa chọn | Cách làm | Đổi lại |
| --- | --- | --- |
| **ETag từ revision/metadata** | Xác định validator trước khi dựng body; nếu khớp thì trả 304 sớm | Cần nguồn revision/snapshot đúng và bao phủ mọi thay đổi biểu diễn |
| **Shallow ETag** | Framework tạo body rồi tính ETag trên output để quyết định có thể bỏ việc truyền body không | Có thể tiết kiệm bandwidth nhưng vẫn trả chi phí controller, DB và serialization |

### 12.1. Spring ShallowEtagHeaderFilter minh họa

~~~java
// ShallowEtagConfig.java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ShallowEtagHeaderFilter;

@Configuration
public class ShallowEtagConfig {
    @Bean
    FilterRegistrationBean<ShallowEtagHeaderFilter>
    shallowEtagRegistration() {
        FilterRegistrationBean<ShallowEtagHeaderFilter> registration =
                new FilterRegistrationBean<>();
        registration.setFilter(new ShallowEtagHeaderFilter());
        registration.addUrlPatterns("/api/public/legacy/*");
        registration.setOrder(100);
        return registration;
    }
}
~~~

Đây là **ví dụ giới hạn trên một prefix legacy**. Không bật blanket filter cho mọi endpoint, đặc biệt response streaming, tệp quá lớn, API nhạy, hoặc khi ứng dụng đã tạo ETag từ metadata.

**Cơ chế tổng quát:** Shallow ETag filter phải có nội dung output của response để tạo hash/validator; do đó thường **không giúp tránh truy vấn DB** hoặc công việc tạo body bên trong controller. Nó có thể giúp tiết kiệm body bytes trên wire cho những response lặp lại, đổi lại memory buffering/CPU hashing. Khi có compression filter/proxy, cần test thứ tự xử lý và validator cho content-coding variants, không giả mọi bytes sau nén vẫn khớp cùng strong ETag.

### 12.2. Khi nào deep ETag thật sự hữu ích?

Ví dụ report JSON tổng hợp từ nhiều bảng, mỗi bản có `reportSnapshotId` được commit atomically. Nếu chỉ cần đọc snapshot ID từ bảng metadata rẻ và dựng report mới tốn 500 ms, origin có thể xử lý conditional GET bằng 304 mà không dựng report. Nếu snapshot ID không bảo đảm mọi dependency đã cập nhật, optimization này có thể trả 304 sai.

### 12.3. Với static assets đã có content hash trong URL

~~~text
/assets/app.4d9fa1e2.js
/assets/app.92b74c1d.js
~~~

Khi filename fingerprint thay đổi mỗi lần bytes đổi, có thể dùng:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

cho asset thực sự immutable và không chứa dữ liệu cá nhân. Browser thường không cần revalidate trong freshness interval; đây là tối ưu khác với **304 thường xuyên**. Nếu deploy thay nội dung của cùng URL đã được đánh dấu immutable, client có thể bị kẹt bản cũ rất lâu. Chỉ dùng khi pipeline đảm bảo tên URL đổi theo content/build.

## 13. Browser, CDN và reverse proxy nhìn thấy 304 như thế nào?

Một browser có private cache; CDN là shared HTTP cache. Trong một request, có thể không chỉ **một** lượt revalidation:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN
    participant O as Origin Spring
    Note over B: B có stored rev7, cần revalidate
    B->>C: GET + If-None-Match "rev7"
    Note over C: CDN có rev7 nhưng cũng stale
    C->>O: GET + If-None-Match "rev7"
    O-->>C: 304 + cache metadata
    Note over C: CDN xác minh stored rev7
    C-->>B: 304 + metadata phù hợp
    Note over B: Browser dùng body rev7 đã lưu
~~~

Đây là **một lịch hợp lệ** khi cache mỗi tầng có stored response thích hợp. CDN cũng có thể trả **200** từ bản đang fresh, hoặc yêu cầu origin rồi trả 200 cho browser; mã status và header thực tế phụ thuộc cache key, freshness, validator và chính sách mỗi hop. Vì thế không suy từ `304` ở origin rằng browser cũng thấy `304`, hoặc ngược lại.

### 13.1. 304 tiết kiệm bandwidth nhưng không nhất thiết giảm origin QPS

Nếu cache edge của CDN stale theo chu kỳ 10 giây và nhiều client cùng revalidate:

- CDN có thể gộp một số yêu cầu theo chính sách implementation, nhưng không được **mặc định** mọi client chỉ dẫn tới một origin request.
- Origin vẫn phải xử lý version lookup hoặc validation logic.
- 304 giảm body payload tới CDN; từ CDN tới browser còn phụ thuộc browser validator và cache freshness.
- HTTP/2/HTTP/3 multiplexing giảm một phần chi phí mạng nhưng không biến conditional GET thành local cache hit.

Muốn giảm source QPS, nên phân biệt **origin requests** và **database requests**; một ETag lookup từ metadata có thể nhẹ, nhưng nếu mỗi lần validation vẫn SELECT nhiều bảng thì hệ thống vẫn chịu tải.

### 13.2. CDN purge không xóa browser cache đã lưu

~~~text
DB commit rev 8
Redis cache invalidated
CDN purge /products/982 -> done
Browser response rev 7 vẫn còn fresh (max-age còn 40 giây)
Browser có thể phục vụ rev 7 mà không liên hệ CDN
~~~

Đây là hành vi nhất quán với chính sách HTTP freshness đã phát hành. Nếu nghiệp vụ đòi nhìn thấy revision mới ngay, browser cần chiến lược bypass/versioned URL/minimum revision hoặc cache directives chặt hơn từ đầu; **purge CDN không thể ép mọi browser lập tức quên cached response**.

### 13.3. Cache key ở edge không phải chỉ URI khi có biến thể

Nếu CDN không đưa ngôn ngữ, currency hoặc các chiều cần thiết vào cache key/Vary matching, nó có thể phục vụ sai representation cho client. Một số CDN chuẩn hóa query params, bỏ request headers hoặc áp custom cache key; cần kiểm tra cấu hình thực, không dựa vào giả định “trình duyệt gửi Vary thì edge chắc chắn làm đúng”.

### 13.4. Transformations thay đổi body có thể ảnh hưởng ETag

CDN có thể nén gzip/br, tối ưu ảnh hoặc chỉnh sửa response. Nếu bytes biểu diễn mà client nhận khác với origin strong ETag, hãy kiểm tra việc edge điều chỉnh/loại bỏ/đổi validator phù hợp. `Cache-Control: no-transform` có thể được dùng theo contract khi không muốn intermediary thay đổi representation data, nhưng không thay thế kiểm thử compression/ETag và đúng thiết lập CDN.

## 14. Quyền truy cập và dữ liệu cá nhân khi dùng 304

**304 không thay cho authorization.** Một client gửi `If-None-Match` chính xác không có nghĩa người đó còn quyền truy cập body đã lưu.

### 14.1. Một lỗi nghiêm trọng

~~~text
t0  User A có quyền, cache response hồ sơ ETag "profile-v7".
t1  Admin thu hồi quyền của A.
t2  User A gửi GET + If-None-Match "profile-v7".
t3  Origin chỉ so ETag và trả 304 mà bỏ qua auth.
t4  Browser tiếp tục dùng body profile đã lưu.
~~~

**Sai về bảo mật:** Server phải xác thực/kiểm tra quyền theo hợp đồng **trước khi xác nhận representation được phép tái sử dụng**. Một client có sẵn bản cũ có thể xem nội dung đã lưu trước đó theo hành vi bộ nhớ/cache; không thể dựa vào 304 để “xóa ký ức” của client. Đối với dữ liệu phải hạn chế lưu, cần `no-store` và cơ chế hủy phiên/quyền hợp lý từ đầu.

### 14.2. Chọn policy theo loại response

| Dữ liệu | Chính sách khởi đầu đáng cân nhắc | Ghi chú |
| --- | --- | --- |
| Ảnh/logo, JS/CSS immutable có hash URL | `public, max-age dài, immutable` | Nội dung thật sự immutable; không có PII |
| Catalog công khai, sai lệch vài chục giây chấp nhận | `public, max-age=30` + ETag/version | CDN/shared caching hợp lý nếu Vary đúng |
| Trang hồ sơ riêng, cho phép browser lưu nhưng phải xác minh mỗi lần | `private, no-cache` + validator sau auth | Browser có thể giữ body; không dùng shared cache |
| Thông tin thanh toán/token/phiên nhạy | `no-store` | Không kỳ vọng 304 body reuse; vẫn cần auth |
| Quyền đã thu hồi/cấu hình bảo mật | Thường `no-store` hoặc policy có minimum revision mạnh | Không dùng 304 để bỏ qua kiểm tra hiện hành |
| Giá hiển thị | TTL/validator theo stale budget | Giá cuối giao dịch vẫn xác minh nguồn |

### 14.3. Authorization và shared cache

HTTP shared caches có hạn chế riêng với response cho request mang `Authorization`; một số response có directive cho phép shared storage/use theo HTTP rules, nhưng **không mặc định public-cache dữ liệu user chỉ vì origin có ETag**. Với dữ liệu cá nhân, ưu tiên `private` hoặc `no-store` tùy yêu cầu. Nếu cần shared cache cho public resource dù client gửi auth header, phải thiết kế rõ cách bỏ ảnh hưởng của auth khỏi representation, policy headers và kiểm thử cross-user không có rò rỉ.

### 14.4. ETag có thể tiết lộ thông tin phụ

Một ETag dễ đoán theo `userId`, số lần sửa và profile type có thể để lộ metadata hoặc hỗ trợ theo dõi không mong muốn. Không dùng ETag làm tracking identifier gắn người dùng qua domain/phiên, không nhét PII/secrets vào tag, và cân nhắc response `no-store` khi đối tượng nhạy.

### 14.5. CORS và 304 không tự khắc phục quyền

Một response 304 trong luồng CORS vẫn phải tương thích với quy tắc HTTP/CORS của browser và cấu hình origin/edge. Nếu các header kiểm soát truy cập thay đổi, cần giữ metadata/cache variant nhất quán; không dùng status 304 để bỏ qua kiểm tra `Origin` hoặc policy security hiện tại.

## 15. 304 và consistency: stale ở đâu, ai chịu trách nhiệm?

Một biểu diễn HTTP có thể đổi ngay sau một lần kiểm tra validator; điều đó không làm response 304 vừa tạo trở thành giao dịch cam kết rằng “server sẽ không bao giờ đổi”. Freshness là **hợp đồng chấp nhận độ trễ quan sát** của client.

### 15.1. Nguyên tắc thời điểm quan sát

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant O as Origin
    participant D as DB
    B->>O: GET If-None-Match "rev7"
    O->>D: Kiểm tra revision
    D-->>O: rev7
    Note over D: Writer commit rev8 ngay sau snapshot kiểm tra
    O-->>B: 304 rev7 theo snapshot đã kiểm tra
    Note over B: Browser tái dùng body rev7
    B->>O: Lần validation tiếp theo
    O->>D: Kiểm tra rev mới
    D-->>O: rev8
    O-->>B: 200 body rev8
~~~

Nếu HTTP GET đã đánh giá đúng snapshot rev7 trước commit rev8, `304` có thể phù hợp cho **thời điểm xử lý đó**. Nhưng nếu nghiệp vụ có yêu cầu linearizable/read-your-writes đối với một thay đổi vừa commit, client cần cơ chế xác định minimum revision và nguồn read consistency đủ mạnh, không chỉ ETag theo cache hiện hành.

### 15.2. HTTP revalidation không cứu được Redis/Caffeine source stale

~~~text
DB primary: revision 8
Redis L2:   revision 7
Caffeine:   revision 7
HTTP ETag:  "revision-7"
Browser:    stored body revision 7
~~~

Nếu origin chỉ kiểm tra ETag từ **Caffeine L1 stale**, nó có thể trả `304` dù DB đã commit revision 8. HTTP server đã đưa một quyết định validation dựa trên **nguồn không đủ mới**; không có cơ chế HTTP nào tự biết DB revision 8. Cần version/epoch/invalidation đúng tầng, kiểm tra nguồn có thẩm quyền theo freshness contract, hoặc chấp nhận stale trong giới hạn được công bố.

### 15.3. Nguy cơ stale repopulation ở cache ứng dụng

~~~text
Reader A: DB SELECT rev7 (đang chờ trước bước put)
Writer B: DB COMMIT rev8 và invalidate Redis
Reader A: put rev7 vào Redis sau invalidation
HTTP controller: GET revision từ Redis -> rev7
Origin: trả 304 cho browser đang giữ rev7
~~~

Mọi thao tác HTTP có thể đúng theo **snapshot mà origin thấy** nhưng nguồn cache ứng dụng đã ghi lùi dữ liệu. Khi cần mạnh hơn, dùng revision fence, versioned key, điều kiện nạp theo source version và test race có barrier. `304` không phải cơ chế sửa stale-write race.

### 15.4. Một thay đổi representation không đồng nghĩa một row đổi

Một product JSON nhúng category name, rating summary và localized currency. Origin chỉ tạo `ETag: "product-rev8"` từ row `products`; category đổi tên nhưng product revision không thay đổi. Client gửi `If-None-Match: "product-rev8"` và nhận 304 sai vì **body JSON đáng lẽ khác**.

Để validator có ý nghĩa, cần revision của materialized projection, dependency version vector, content hash từ snapshot nhất quán, hoặc một phép tính đảm bảo mọi thay đổi ảnh hưởng output đều làm tag khác. Nếu không có metadata như vậy, đừng tạo strong ETag từ một trường không bao phủ đủ dependency.

### 15.5. Conditional GET không phải optimistic concurrency write

`If-None-Match` khi GET giúp kiểm tra lại bản cache. `If-Match` khi PUT/PATCH nhằm bảo vệ cập nhật từ snapshot cũ, nhưng chỉ có giá trị nếu server kiểm tra điều kiện và commit **atomically** theo nguồn. Có thể dùng ETag logic chung từ source revision cho cả hai trường hợp, nhưng ngữ nghĩa và comparison là khác nhau. Không lấy 304 để kết luận người dùng có thể ghi đè phiên bản hiện tại.

### 15.6. Negative cache và response lỗi cũng cần chính sách

HTTP `404` có thể cache theo rules nếu response cho phép; nhưng nếu một tài nguyên vừa được tạo sau khi browser/CDN lưu 404, người dùng có thể tiếp tục thấy NotFound cũ. Với resource dễ CREATE, nên đặt `Cache-Control` phù hợp cho 404, không phát ETag/304 dựa trên false NotFound từ database replica lag. `500`/timeout không nên được biến thành 304 hay 404 chỉ để tăng hit rate.

## 16. Đo hiệu quả của 304 bằng băng thông, độ trễ và nguồn QPS

304 có ích khi **biểu diễn đã lưu còn hợp lệ** và giá trị tiết kiệm body lớn hơn chi phí validation. Một con số “304 rate 90%” không đủ cho quyết định cache tốt.

### 16.1. Phân loại traffic trước khi tính toán

| Loại lượt đọc | Có request tới origin? | Có body response qua chặng đang xét? | Lợi ích |
| --- | --- | --- | --- |
| Fresh browser cache hit | Không tới edge/origin cho lượt đó | Không tải mới body | Tiết kiệm cả network round trip |
| Fresh CDN hit | Tới CDN, không cần origin | CDN có thể gửi body cho browser | Giảm origin load; chưa chắc giảm edge egress |
| Conditional GET → 304 | Có validation tới một hop hoặc origin | Không gửi body cho 304 | Tiết kiệm body bytes, vẫn tốn request/RTT |
| Conditional GET → 200 | Có | Gửi body mới | Đảm bảo nhận representation hiện tại |
| Unconditional GET → 200 | Có | Gửi body | Cold cache hoặc client không gửi validator |
| Cache disabled/no-store | Thường có lượt đọc mạng | Thường cần body cho mỗi GET | Ưu tiên bảo mật/độ mới theo policy |

### 16.2. Ước tính bytes tiết kiệm có điều kiện

Giả sử JSON response 180 KB, response 304 có 0 KB **representation body** (nhưng header vẫn có bytes). Trong 10.000 conditional requests, 6.000 trả 304:

~~~text
Body bytes không truyền lại (ước tính):
  6.000 × 180 KB = khoảng 1.080.000 KB, tức ~1,08 GB (hệ thập phân)

Nhưng:
  HTTP headers vẫn được truyền.
  Server vẫn nhận/đánh giá requests.
  Caching intermediaries có thể ảnh hưởng chặng truyền.
  Compression khiến kích thước body on-wire thấp hơn 180 KB gốc.
~~~

Đây là số minh họa theo **kích thước 180 KB giả định**. Để đo thực tế, dùng compressed bytes qua từng hop và phân biệt edge/origin egress. 304 có thể giảm băng thông nhưng vẫn không tránh DB query nếu origin tạo validator bằng việc dựng full body.

### 16.3. Những chỉ số tối thiểu

| Nhóm | Metric | Câu hỏi |
| --- | --- | --- |
| HTTP status | `http_200`/`http_304`/`http_412` theo endpoint group | Client có được full body hay chỉ validation? |
| Cache phía client/CDN | Fresh hit, stale hit, revalidation count, cache bypass | Bao nhiêu lượt **không cần origin**? |
| Validator | ETag match/mismatch, Last-Modified-only path | Có đang đánh giá nhầm condition không? |
| Body/bytes | Uncompressed size, encoded response bytes, header bytes | Thực sự tiết kiệm bao nhiêu băng thông? |
| Origin | Request count, controller p95/p99, version lookup latency | 304 có rẻ hơn 200 ở backend không? |
| Source | DB QPS, query/serialization CPU, Redis/Caffeine hit/miss | Tầng HTTP có giảm tải nguồn dữ liệu không? |
| Freshness | Source revision vs observed version, stale duration | Có trả 304 sai sau commit hay không? |
| Security | Authorization decision, cross-user cache leakage tests | Có dùng body không còn được phép không? |
| CDN | Edge hit ratio, origin shield requests, Age, purge latency | Shared cache còn hoạt động đúng sau publish không? |

### 16.4. Không đặt raw ETag/URI user-specific làm nhãn metric

Những nhãn theo productId, userId, raw path, tenantId hoặc ETag riêng lẻ có thể tạo hàng triệu time series và lộ thông tin. Dùng endpoint template, cache policy class, status family, layer, variant group, boolean validator match. Khi cần debug một resource, dùng tracing sampled, hash/ẩn danh và phân quyền.

### 16.5. Tối ưu nhầm 304 rate có thể làm UX xấu

Nếu đặt `Cache-Control: no-cache` cho cả static CSS/JS immutable, browser có thể phải revalidate thường xuyên và nhận rất nhiều 304, nhưng page load vẫn chịu network RTT. Một fingerprinted asset có `max-age` dài có thể **không tạo request nào** mà nhanh hơn. Ngược lại, kéo TTL dài cho quyền nhạy chỉ để giảm 304 là sai mục tiêu correctness. Hãy tối ưu **time-to-content, origin load và freshness SLO**, không riêng một tỉ lệ.

## 17. Kiểm thử conditional GET và 304

Test đúng 304 cần xác minh **mã trạng thái + body rỗng + metadata đúng + loader không bị gọi khi có thể trả 304 sớm**, rồi xác minh có bản mới sau thay đổi revision.

### 17.1. Dùng curl minh họa một chuỗi request

Các lệnh dưới dùng một Spring API đang chạy trong **môi trường test** ở `localhost:8080`; đây là câu lệnh minh họa cho người học, không phải việc bài học tự khởi chạy server.

~~~bash
# Lần đầu: yêu cầu full response (ví dụ nhận 200 + ETag).
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  'http://localhost:8080/api/public/products/982'

# Revalidate đúng ETag đã lưu: nếu chưa đổi, nhận 304 không body.
curl -i \
  -H 'If-None-Match: "card-json-v3-1-982-vi-r7"' \
  -H 'Accept-Language: vi' \
  'http://localhost:8080/api/public/products/982'

# Gửi ETag cũ khi DB đã tăng revision: nhận 200 với ETag/body mới.
curl -i \
  -H 'If-None-Match: "card-json-v3-1-982-vi-r7"' \
  'http://localhost:8080/api/public/products/982'
~~~

Khi dùng `curl` thủ công, lệnh thứ hai chỉ nhận **304 không body**; curl không tự luôn ghép body từ một cache HTTP persistent giống trình duyệt. Muốn chứng minh **tái sử dụng stored representation**, dùng browser/HTTP cache implementation hoặc một test client chủ động lưu cả body và validator.

**Không nhầm:** `curl -I` gửi request HEAD, không phải GET; nó hữu ích để xem headers nhưng không chứng minh body của GET được cache/reused. Một request với `If-None-Match` tự dựng nhưng không có stored body vẫn có thể nhận 304 mà không thể hiển thị JSON.

### 17.2. Test MockMvc: ETag khớp trả 304 và không load body

Ví dụ JUnit 5, Mockito, Spring MVC Test; dùng `ProductHttpController`, `ProductHttpRepository` và các record ở mục 11. Các class cần đặt trong package/test source thích hợp:

~~~java
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

public class ProductHttpCacheTest {
    @Test
    void unchangedRepresentationReturns304WithoutLoadingBody()
            throws Exception {
        ProductHttpRepository repository =
                mock(ProductHttpRepository.class);
        ProductKey key = new ProductKey(1L, 982L, "vi");
        when(repository.findVersion(key)).thenReturn(
                Optional.of(new ProductVersion(
                        7L, Instant.parse("2026-12-04T10:30:00Z"))));
        MockMvc mvc = MockMvcBuilders.standaloneSetup(
                new ProductHttpController(repository)).build();

        mvc.perform(get("/api/public/products/982")
                .header("Accept-Language", "vi")
                .header(HttpHeaders.IF_NONE_MATCH,
                        "\"card-json-v3-1-982-vi-r7\""))
            .andExpect(status().isNotModified())
            .andExpect(header().string(
                    HttpHeaders.ETAG,
                    "\"card-json-v3-1-982-vi-r7\""))
            .andExpect(content().string(""));

        verify(repository).findVersion(key);
        verify(repository, never()).findCardAtRevision(
                any(ProductKey.class), anyLong());
    }
}
~~~

Khi ứng dụng dùng security filters, nên test qua Spring context/slice test có security thực, không chỉ standalone MockMvc. Test này chỉ chứng minh status/header và việc không dựng body trong một controller minh họa; nó không chứng minh browser đã có stored representation tương ứng.

### 17.3. Test ETag không match thì trả 200 dù timestamp gợi ý không đổi

~~~java
@Test
void ifNoneMatchTakesPrecedenceOverIfModifiedSince()
        throws Exception {
    ProductHttpRepository repository =
            mock(ProductHttpRepository.class);
    ProductKey key = new ProductKey(1L, 982L, "vi");
    when(repository.findVersion(key)).thenReturn(
            Optional.of(new ProductVersion(
                    8L, Instant.parse("2026-12-04T10:30:00Z"))));
    when(repository.findCardAtRevision(key, 8L)).thenReturn(
            Optional.of(new ProductCard(
                    982L, "Bàn mới", "vi", 8L)));

    MockMvc mvc = MockMvcBuilders.standaloneSetup(
            new ProductHttpController(repository)).build();

    mvc.perform(get("/api/public/products/982")
            .header("Accept-Language", "vi")
            .header(HttpHeaders.IF_NONE_MATCH,
                    "\"card-json-v3-1-982-vi-r7\"")
            .header(HttpHeaders.IF_MODIFIED_SINCE,
                    "Sat, 05 Dec 2026 03:00:00 GMT"))
        .andExpect(status().isOk())
        .andExpect(header().string(
                HttpHeaders.ETAG,
                "\"card-json-v3-1-982-vi-r8\""))
        .andExpect(jsonPath("$.revision").value(8));

    verify(repository).findCardAtRevision(key, 8L);
}
~~~

Method trên được đặt bên trong class `ProductHttpCacheTest`, dùng các import của test trước. Nó cố tình dùng một `If-Modified-Since` có thể khiến server trả 304 **nếu bỏ qua ETag**, từ đó kiểm chứng ưu tiên `If-None-Match`. Trong môi trường production, version của selected representation cũng phải đổi khi bytes đổi; timestamp không đủ nếu nhiều cập nhật cùng giây.

### 17.4. Test toàn bộ vòng đời validator và stored body

~~~text
Step 1: GET không điều kiện -> 200, ETag "rev7", body rev7.
        HTTP cache lưu body, status, headers, variant.

Step 2: GET khi response còn fresh -> cache phục vụ body rev7
        mà không có request mới tới origin.

Step 3: Cache stale, GET + If-None-Match "rev7".
        Origin -> 304 không body, có metadata liên quan.
        Client dùng lại chính body rev7 đã lưu.

Step 4: DB COMMIT rev8.
        Nếu client vẫn còn freshness budget, có thể chưa hỏi origin.

Step 5: Khi cần validation, If-None-Match "rev7".
        Origin -> 200, ETag "rev8", body rev8.
        Client thay stored response tương ứng.
~~~

Step 2 và việc ghép body ở Step 3 cần một **HTTP cache thực** (browser, proxy/cache integration) hoặc test double hiện thực cache state. `MockMvc` chỉ gọi controller, không tự chứng minh private/browser cache đã tái sử dụng body cũ.

### 17.5. Ma trận kiểm thử các điều kiện khó

| Trường hợp | Kỳ vọng |
| --- | --- |
| Không có stored body nhưng client tự gửi ETag | Server có thể trả 304; client không được coi đó là JSON đầy đủ |
| ETag khớp | 304, không body, metadata cache chính xác |
| ETag không khớp | GET thành công trả 200/body mới theo selected representation |
| Có cả `If-None-Match` và `If-Modified-Since` | `If-None-Match` thắng; không trả 304 sai dựa vào timestamp |
| Chỉ có `If-Modified-Since` | 304 khi điều kiện thời gian thực sự đáp ứng |
| Two updates trong cùng một giây | ETag revision đổi; không trông cậy Last-Modified đơn độc |
| Weak vs strong ETag | GET/`If-None-Match` dùng weak comparison; `If-Match` strong |
| PUT/`If-None-Match: *` với resource đã có | 412, không phải 304 |
| GET tiếng Việt vs tiếng Anh | `Vary`/validator không trộn body của hai ngôn ngữ |
| gzip vs identity encoding | Strong ETag không gắn sai cho bytes biểu diễn khác |
| User khác/đã thu hồi quyền | Không trả 304 để xác nhận cached body không còn được phép |
| Resource DELETE sau khi client lưu 200 | Không cố 304 từ ETag của object đã bị xóa |
| CDN purge nhưng browser còn fresh | Browser có thể chưa gửi request; test đúng stale budget |
| Proxy thay đổi `Cache-Control` trên 304 | Stored response cập nhật metadata phù hợp |
| Shallow ETag filter | 304 tiết kiệm wire bytes nhưng controller/DB vẫn có thể chạy |
| Out-of-order revision: Redis stale | Origin không phát validator cũ ngoài mức cho phép |
| HEAD conditional | Không gửi body, headers/status theo semantics |
| Response có `no-store` | Cache tuân thủ không lưu body để tái sử dụng |
| File streaming lớn | Không áp blanket shallow buffering/filter |

### 17.6. Không dùng công cụ DevTools sai cách

Trong Chrome/Firefox DevTools, thao tác reload, hard reload, disable cache, service worker hoặc proxy có thể thay đổi request headers và cách cache hoạt động. Khi thấy status `304` trên Network tab, kiểm tra **request headers** (`If-None-Match`, `If-Modified-Since`), response cache headers, `Age` và **transferred bytes**. Một UI có thể hiển thị payload đã ghép từ cache dù response mạng là 304; không diễn giải rằng 304 tự gửi JSON body.

Để kiểm chứng browser fresh hit, xem có network request tới origin không; để kiểm chứng 304, xem request đã đi và response không có body; để kiểm chứng edge hit, xem CDN diagnostics/metrics. Ba phép đo đó không thay thế nhau.

## 18. Tình huống thực hành: giải thích 304 và chọn chính sách

### A. API trả 304 nhưng frontend báo “không có JSON”

Frontend tự lưu ETag `"v7"` trong một biến local, sau đó gửi `If-None-Match` nhưng không giữ body version 7. Server trả `304`; code fetch cố parse JSON từ response 304 và nhận empty body.

**Phân tích:** 304 dựa trên **stored representation** mà client được kỳ vọng có, không tự chứa JSON mới. Nếu tự quản cache, lưu cùng lúc body + ETag + key/variant/expiry hoặc bỏ conditional header khi body mất. Với browser HTTP cache, hãy để hệ thống quản lý việc tái sử dụng body thay vì tự đọc 304 như 200.

### B. Dữ liệu không đổi nhưng request nào cũng lên server

Origin đặt `Cache-Control: no-cache` + ETag. Mỗi lần người dùng chuyển trang, browser gửi conditional GET và nhận `304`. Đội thấy 304 rate cao nên cho rằng đã đạt tối ưu tối đa.

**Phân tích:** `no-cache` cho phép lưu nhưng buộc revalidate trước reuse, do đó request/RTT vẫn tồn tại. Nếu dữ liệu công khai có thể stale 30 giây, cân nhắc `max-age=30` để tạo fresh hits không network. Nhưng nếu dữ liệu cần luôn xác minh, 304 là trade-off có chủ đích.

### C. 200 trả gzip, 304 trả validator của identity

Origin tạo strong ETag từ body chưa nén, CDN dùng gzip và giữ nguyên tag. Client có bản gzip, kiểm tra ETag nhưng validator không phản ánh đúng representation data bytes.

**Phân tích:** Strong validator phải nhất quán với selected representation, bao gồm content coding khi phù hợp. Cần kiểm tra cấu hình nén, `Vary: Accept-Encoding`, ETag của mỗi biến thể và cách CDN xử lý. Không mặc định strong ETag của JSON identity cũng mạnh với JSON gzip.

### D. Người dùng chuyển ngôn ngữ vẫn thấy body tiếng Việt

API trả `Accept-Language: vi` và en nhưng quên `Vary: Accept-Language`, dùng cùng URL. Browser/proxy có thể chọn lại cached response vi khi request en đến.

**Phân tích:** Khai báo Vary nhất quán với content negotiation, tạo ETag đúng variant, test cả hai thứ tự vi → en và en → vi. Nếu ngôn ngữ nằm trong URL/query, cache key cũng cần đúng URI normalization.

### E. Admin cập nhật sản phẩm nhưng browser tiếp tục hiển thị bản cũ

DB và Redis đã revision 8; CDN purge xong; browser vẫn còn response `max-age=300` fresh của rev 7. Browser không gửi request nên origin không thể trả 200 hay 304.

**Phân tích:** Purge CDN không cưỡng bức private browser cache hết freshness. Với yêu cầu nhìn thấy thay đổi ngay, dùng URL version/epoch, cache directives chặt hơn, hoặc request bypass/revision-aware sau mutation. Không chỉ thêm ETag vì ETag không tự phát sự kiện tới browser.

### F. Chỉ đổi category name nhưng ETag product không đổi

Body JSON của product gồm `category.name`, nhưng ETag chỉ lấy `product.updated_at`. Category rename không tăng timestamp product, server trả 304 cho representation đã khác.

**Phân tích:** Validator phải bao phủ mọi dependency ảnh hưởng body. Dùng materialized snapshot revision, dependency version hoặc tính hash trên representation nhất quán; không dùng một timestamp row không đủ. Cache app Caffeine/Redis cũng phải invalidate đúng các derived values.

### G. Hai update trong một giây và Last-Modified bằng nhau

Product rev 7 và rev 8 được commit trong cùng giây. `Last-Modified` được làm tròn theo giây, request với `If-Modified-Since` cũ nhận `304` dù body mới.

**Phân tích:** Dùng ETag revision riêng, đảm bảo `If-None-Match` có ưu tiên đúng và test updates liên tiếp trong cùng một giây. Timestamp chỉ có độ phân giải giây không phải nguồn validator đủ mạnh cho dữ liệu ghi nhanh.

### H. Client dùng If-None-Match để cập nhật nguồn

Developer muốn chống lost update cho PUT, nhưng copy logic GET: nếu validator khớp thì trả 304; nếu không khớp thì ghi DB.

**Phân tích:** Đây là đảo ngược semantics. PUT thường dùng `If-Match` strong validator để “chỉ ghi khi phiên bản còn đúng” và trả `412` khi precondition fail. Với `If-None-Match: *`, chỉ tạo mới khi resource chưa tồn tại, fail thường là `412`. Cần cập nhật atomically tại DB/source.

### I. Cùng ETag nhưng người dùng đã mất quyền

User được phép xem hồ sơ version 7, sau đó quyền bị thu hồi. User gửi `If-None-Match: "profile-v7"`; origin không kiểm tra authorization và trả `304`.

**Phân tích:** 304 không là bằng chứng quyền hiện hành. Kiểm tra xác thực/ủy quyền **trước** chọn representation và đánh giá conditional request. Với dữ liệu nhạy, cân nhắc `no-store` và quy trình revoke session/credentials, không xem ETag là token bảo mật.

### J. CDN trả stale JSON trong khi origin đã rev mới

Origin DB revision 42, nhưng một service dùng Caffeine L1 revision 41 để sinh ETag. Browser có rev 41 và nhận `304` từ origin. Header HTTP trông hợp lệ nhưng business data stale.

**Phân tích:** Sai nằm ở nguồn dùng để tạo validator. Cần revision check theo source of truth, hard stale age, invalidation đa pod hoặc conditional read đúng mức; 304 không tự sửa consistency của Redis/Caffeine.

### K. Shallow ETag giảm băng thông nhưng DB không giảm tải

API Spring sinh báo cáo JSON 3 MB bằng 15 truy vấn DB. Sau khi bật `ShallowEtagHeaderFilter`, nhiều response thành `304` nhưng CPU/DB QPS hầu như không giảm.

**Phân tích:** Filter vẫn phải có body để tính hash; tiết kiệm phần truyền body nhưng không loại bỏ công việc tạo body. Muốn giảm nguồn, đưa revision/snapshot ID có thẩm quyền lên trước bước query/serialize và dùng deep ETag để trả 304 sớm nếu phù hợp.

### L. Response 304 chứa JSON, client parse lỗi

Controller trả `ResponseEntity.status(304).body(dto)` vì muốn “giữ format nhất quán”. Proxy bỏ body hoặc client nhận framing lỗi.

**Phân tích:** `304` không có representation body. Giữ headers cần thiết như ETag, Date, Vary, Cache-Control theo contract. Body chỉ gửi cùng response phù hợp như `200 OK`; nếu cần thông báo trạng thái JSON mới, đó là một API representation khác, không phải 304.

### M. Browser chỉ thấy 304, nhưng URL không hề có body được lưu

Ứng dụng lưu ETag vào localStorage để giảm requests sau reload, nhưng browser HTTP cache đã bị dọn sạch. Server vẫn trả 304 cho ETag gửi thủ công.

**Phân tích:** Validator và body phải được quản lý cùng vòng đời. Khi thiếu body, gọi lại GET không điều kiện. Không lấy `304` làm “response JSON rỗng có nghĩa dữ liệu không đổi” nếu không có bản cũ.

### N. Đổi Cache-Control trên 304 nhưng CDN vẫn giữ TTL cũ

Origin đã giảm `max-age` từ 300 xuống 30 vì catalog giờ cập nhật nhanh. CDN nhận `304` có Cache-Control mới nhưng custom edge logic chỉ cập nhật ETag, không cập nhật freshness metadata.

**Phân tích:** HTTP cache cần áp dụng các header metadata thích hợp từ 304 theo caching rules. Kiểm tra `Date`, `Age`, Cache-Control và edge overrides; không mặc định “body không đổi thì TTL không đổi”.

### O. CDN trả nội dung user A cho user B

API dùng `Cache-Control: public` cho endpoint hồ sơ đăng nhập, key CDN chỉ dựa vào URL, nghĩ `Vary: Cookie` là đủ bảo mật. User B có thể bị phục vụ một representation của A.

**Phân tích:** Đây là rò dữ liệu. Phân loại dữ liệu riêng tư, dùng `private`/`no-store` phù hợp, loại endpoint khỏi shared cache khi cần và kiểm tra auth mỗi lần. Đừng dùng ETag/Vary để thay thế authorization. Test chéo nhiều người dùng, token và logout.

### P. Header 304 đúng nhưng body cached từ schema cũ

API deploy v4 thay JSON schema mà vẫn tạo ETag chỉ từ `productId + rowRevision`. Browser có v3 cùng revision, origin trả 304 và browser tiếp tục dùng v3 dù JavaScript cần v4.

**Phân tích:** ETag phải phản ánh **selected representation**, không chỉ database row. Khi đổi serializer/schema có tác động bytes/semantics, tăng representation version trong validator/URL và xem xét cache migration. Dùng test deploy xen kẽ version trên nhiều pod để kiểm chứng.

## 19. Checklist thiết kế và kiểm thử HTTP 304

### 19.1. Stored representation và validators

- [ ] Có một **stored response body** tương ứng; không chỉ lưu ETag mà mất body.
- [ ] Hiểu fresh cache hit không gửi network request, còn 304 luôn có một conditional request/response tại chặng đang xét.
- [ ] Khi ETag khớp, GET/HEAD trả 304 **không body** và có metadata thích hợp; khi không khớp trả response hiện hành.
- [ ] ETag được tạo từ selected representation, phản ánh schema, locale, projection, encoding và dependency thay đổi.
- [ ] Nếu strong ETag, đã xác minh byte-level equivalence; dùng weak ETag khi chỉ có semantic equivalence.
- [ ] `If-None-Match` được xử lý bằng weak comparison phù hợp, được ưu tiên hơn `If-Modified-Since`.
- [ ] `Last-Modified` có ý nghĩa đối với toàn representation và đã xét cập nhật nhiều lần trong cùng giây.
- [ ] Không dùng `If-None-Match` GET thay cho `If-Match` strong precondition khi PUT/PATCH.
- [ ] Cần dùng GET đầy đủ khi client không còn stored body phù hợp; không parse 304 như JSON.

### 19.2. Freshness, metadata và Vary

- [ ] `Cache-Control` phân biệt rõ `public`/`private`, `no-cache`/`no-store`, `max-age`/`s-maxage`/`must-revalidate`.
- [ ] `Vary` bao phủ các request headers ảnh hưởng representation; không trộn locale, encoding và content type.
- [ ] Query parameters/cache key ở CDN được chuẩn hóa không làm mất những chiều ảnh hưởng body.
- [ ] Response 200 và 304 dùng metadata tương thích: `ETag`, `Last-Modified`, `Date`, `Cache-Control`, `Vary` theo rules.
- [ ] HTTP cache xử lý metadata từ 304, tính tuổi qua `Age`/Date và không reset TTL tùy tiện.
- [ ] CDN/publisher có kế hoạch purge/versioning; hiểu browser cache fresh có thể tiếp tục phục vụ sau CDN purge.
- [ ] Static fingerprinted assets được cân nhắc `immutable`/TTL dài thay vì revalidate liên tục.
- [ ] Không bật shallow ETag với streaming/giá trị rất lớn mà chưa đo chi phí memory/CPU.

### 19.3. Spring/API và source consistency

- [ ] Spring endpoint kiểm tra authorization, resource existence và selected representation trước conditional validation.
- [ ] `WebRequest.checkNotModified`/HTTP framework được dùng đúng semantics, không tự so sánh chuỗi ETag thô bỏ qua weak/strong.
- [ ] Nếu trả 304 sớm, nguồn revision metadata đủ tin cậy và bao trùm mọi dependency của body.
- [ ] Body và ETag của response 200 được tạo từ cùng snapshot/revision; test thay đổi đồng thời.
- [ ] Nếu GET có cả If-None-Match và If-Modified-Since, test ưu tiên ETag.
- [ ] Response 304 không có JSON body; không gán Content-Length=0 chỉ theo cảm tính.
- [ ] Nếu dùng `ShallowEtagHeaderFilter`, đã đo số lần repository/serialization có còn chạy không.
- [ ] Redis/Caffeine/DB có cơ chế invalidation/epoch theo stale budget; origin không tạo 304 từ cache app stale quá hạn.
- [ ] Không dùng 304 thay transaction/cas condition ở nguồn; PUT/PATCH kiểm tra `If-Match`/precondition phù hợp.

### 19.4. Bảo mật, đo lường và kiểm thử

- [ ] Dữ liệu user/tenant riêng tư dùng policy `private`/`no-store` phù hợp; shared cache không làm rò response.
- [ ] Server không xác nhận ETag bằng 304 khi caller không còn quyền; kiểm tra quyền trước cache validator.
- [ ] ETag không chứa PII/secrets hoặc tracking ID không mong muốn.
- [ ] Đã test browser GET 200 → stored body → 304 → reused body → update → GET 200 mới.
- [ ] Đã test Last-Modified cùng giây, gzip/identity, vi/en, If-None-Match yếu/mạnh, HEAD và PUT/412.
- [ ] Đã test API trả 404/401/403 hoặc lỗi nguồn đúng semantics, không đổi thành 304 cho dễ cache.
- [ ] Đã test CDN purge nhưng browser còn fresh, edge cache key và reverse proxy header update.
- [ ] Đo fresh browser hit, CDN hit, origin conditional request, 200/304 counts, compressed bytes và source DB QPS **riêng**.
- [ ] Có metrics/tracing về stale violations, revision gap, p95/p99; không log raw ETag/URI user-specific làm nhãn cardinality cao.
- [ ] Có owner và quy trình rollback cache headers/validator sau deploy nếu phát hiện stale hoặc rò dữ liệu.

## 20. Tổng kết: đọc đúng ý nghĩa của “Not Modified”

Một conditional GET đúng cần cả **ba lớp kiến thức**:

~~~text
1. HTTP cache có gì?
   Stored response body + headers + cache key/variant + ETag.

2. Origin xác minh điều gì?
   Selected representation hiện tại có còn khớp
   với validator theo HTTP precondition semantics không?

3. Nếu 304?
   Không có body mới. Cache áp metadata cập nhật
   và dùng lại body cũ đã lưu, nếu đủ điều kiện tái sử dụng.

Nếu representation đã đổi -> 200 với body/validator mới.
Nếu không có body cũ -> không thể dùng 304 làm dữ liệu.
Nếu không có quyền -> không dùng 304 để bypass authorization.
Nếu nguồn cache ứng dụng stale -> HTTP validator có thể sai.
~~~

### 20.1. Bốn điều dễ nhầm nhất

| Nhận định sai | Nhận định đúng |
| --- | --- |
| “304 có JSON body rỗng là dữ liệu rỗng” | 304 không mang body; client dùng lại body 200 đã lưu |
| “ETag làm browser biết dữ liệu đổi ngay lập tức” | ETag chỉ được kiểm tra khi có request validation; response còn fresh có thể được dùng không hỏi origin |
| “Nhiều 304 tức là không tốn DB” | Origin vẫn nhận request; nếu tạo validator đắt, DB/CPU vẫn có thể cao |
| “ETag khớp nên không cần check quyền” | 304 không cấp quyền; security phải được thực thi trước validation |

**Ghi nhớ:** `304 Not Modified` là cơ chế **xác nhận rằng một representation đã lưu còn có thể được tái sử dụng**, không phải cơ chế đồng bộ dữ liệu theo sự kiện. Muốn đạt hiệu quả, hãy tạo validator đúng variant và snapshot, dùng `Cache-Control`/`Vary` phù hợp, không gửi body trên 304 và bảo đảm browser/CDN có stored response tương ứng. Khi kết hợp Caffeine, Redis và Spring, kiểm soát stale ở **toàn bộ đường dữ liệu từ DB đến client**. Đánh giá thành công bằng **độ trễ, băng thông, tải nguồn, quyền truy cập và độ mới**, không chỉ bằng tỉ lệ 304.
