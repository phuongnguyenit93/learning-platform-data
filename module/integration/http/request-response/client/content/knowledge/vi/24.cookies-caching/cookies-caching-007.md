# Xử lý 304 Not Modified cùng dữ liệu đã lưu

## 1. Vấn đề thực tế: server nói “không đổi”, client phải làm gì?

Trong chương **Cookie và cache** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chúng ta thiết kế HTTP client tin cậy khi kết nối tới dịch vụ khác: từ URI, headers, phương thức và response đến xác thực, timeout, retry, pool kết nối, quan sát và kiểm thử lỗi mạng. Khi một ứng dụng thường xuyên tải cùng tài nguyên — bảng giá, cấu hình, catalog, ảnh hoặc tài liệu — có thể tối ưu bằng **HTTP conditional requests** và dùng lại **dữ liệu đã lưu**.

Tình huống thường gặp:

1. Client GET `/v1/catalog`, nhận `200 OK` cùng JSON và `ETag`.
2. Client lưu JSON kèm validator đó vào một cache đúng phạm vi người dùng/đối tác.
3. Khi phải hỏi server lại, client gửi `If-None-Match`.
4. Nếu representation chưa thay đổi, server trả `304 Not Modified` và **không gửi lại body JSON**.
5. Client lấy **body cũ tương ứng** từ cache, cập nhật metadata được phép và cung cấp cho nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant App as Adapter / business service
    participant Cache as Local cache
    participant HTTP as HTTP client
    participant Origin as Catalog upstream
    App->>Cache: Lookup catalog entry
    Cache-->>App: Miss
    App->>HTTP: GET /v1/catalog
    HTTP->>Origin: GET
    Origin-->>HTTP: 200 + ETag "cat-v7" + JSON body
    HTTP-->>App: Status + headers + body
    App->>Cache: Save body and validator
    Note over App,Cache: Later, revalidation is required
    App->>Cache: Lookup matching entry
    Cache-->>App: Stored body + ETag "cat-v7"
    App->>HTTP: GET + If-None-Match: "cat-v7"
    HTTP->>Origin: Conditional GET
    Origin-->>HTTP: 304 + updated cache metadata, no body
    HTTP-->>App: 304 headers
    App->>Cache: Select/update matching stored entry
    Cache-->>App: Original JSON body
    App-->>App: Use cached representation
~~~

**Quy tắc trọng tâm:** `304` không có nghĩa “nội dung rỗng” hay “request thất bại”. Nó báo **có thể tái sử dụng representation tương ứng đã lưu**, với điều kiện tìm đúng entry và áp dụng quy tắc HTTP cache validation. Nếu client **không còn body đã lưu**, bản thân `304` không thể tạo ra dữ liệu mới.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

- Diễn giải `200`, `304` và các lỗi khác trong flow revalidation.
- Phân biệt `ETag`, `Last-Modified`, `If-None-Match` và `If-Modified-Since`.
- Thiết kế cache key đúng URI, `Vary`, principal, tenant và authentication scope.
- Biết khi nào được reuse body và metadata nào cần cập nhật từ `304`.
- Xử lý cache miss/eviction, validator sai, concurrent requests, 5xx, timeout và redirects.
- Triển khai JDK `HttpClient`, Spring `RestClient` và `WebClient` không nhầm `304` với body rỗng.
- Phân biệt cache tự quản với transparent HTTP cache trong OkHttp/Apache hoặc gateway.
- Viết kiểm thử xác nhận body cũ không bị ghi đè bằng body rỗng, và dữ liệu không rò giữa người dùng.

Bài dùng Java 17+, Spring Framework 6.1+ và RFC 9110/9111; ví dụ mã giới hạn cho JSON nhỏ để tập trung vào conditional GET. Với file lớn, kết hợp streaming, checksum, temp file và atomic publish.

## 2. Ý nghĩa chính xác của HTTP 304 theo RFC 9110

Theo [RFC 9110, mục 15.4.5](https://www.rfc-editor.org/rfc/rfc9110#section-15.4.5), `304 Not Modified` xuất hiện khi server nhận **conditional GET hoặc HEAD** và điều kiện về bản đã lưu không yêu cầu gửi lại representation; nếu không có điều kiện đó, server sẽ trả `200 OK` với representation tương ứng.

Một response minh họa:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:31:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=120
Vary: Accept-Language

~~~

**Không có HTTP response content sau phần headers.** RFC 9110 quy định 304 kết thúc ở cuối header section, không thể có content hoặc trailers. Đừng gọi body decoder rồi trông đợi JSON tài nguyên.

### 2.1. 304 không phải redirect

Dù `304` nằm trong nhóm mã 3xx, nó **không** yêu cầu đi theo một `Location` như `301`/`302`/`307`. Nó là tín hiệu cache validation; automatic redirect và HTTP cache revalidation là hai cơ chế khác nhau.

### 2.2. 304 không phải 200 với body rỗng

So sánh:

| Response | Body của HTTP response hiện tại | Client nên làm gì |
| --- | --- | --- |
| `200 OK` + JSON | Có body mới | Thay nội dung cache nếu đủ điều kiện |
| `200 OK` + body rỗng | Body mới thực sự rỗng | Xử lý theo contract; không tự coi là 304 |
| `204 No Content` | Không có body | Nghiệp vụ riêng; không tự dùng body cũ |
| `304 Not Modified` | Không có body | Dùng **đúng stored representation** sau validation |
| `404 Not Found` | Có thể có error body | Không tự dùng cache cũ nếu policy cấm |
| `412 Precondition Failed` | Precondition không đạt | Xử lý contract, không suy là “không đổi” |

### 2.3. 304 có thể có những metadata nào?

Server tạo 304 phải phát các trường quan trọng như `Date`, `ETag`, `Vary`, `Cache-Control`, `Expires` và `Content-Location` nếu những trường ấy sẽ xuất hiện trên 200 tương ứng. `Last-Modified` cũng hữu ích trong các trường hợp phù hợp. Nhưng 304 **không mang một representation mới** và không nên được xử lý như full resource response.

Dữ liệu nội dung cũ nằm trong cache, còn metadata được freshen theo quy tắc [RFC 9111, mục 4.3.4](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.4).

## 3. Full GET lần đầu: lưu body và validator

Lần đầu client chưa có cached representation:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Language: vi
Authorization: Bearer <redacted>
~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=120
ETag: "catalog-v7"
Last-Modified: Mon, 09 Nov 2026 14:00:00 GMT
Vary: Accept-Language

{"version":7,"currency":"VND","items":[{"sku":"P17","price":125000}]}
~~~

Ứng dụng cần lưu nhiều thứ hơn JSON:

| Nhóm | Ví dụ dữ liệu lưu |
| --- | --- |
| Cache identity | Method GET, origin, path, query, tenant, principal, content variant |
| Representation | Raw bytes/parsed DTO, content type, content encoding |
| Validators | `ETag: "catalog-v7"`, `Last-Modified` |
| Cache policy | `Cache-Control`, `Expires`, `Date`, `Age`, `Vary` |
| Storage metadata | Stored time, integrity check, size, version, TTL/quota |
| Security scope | Service account/authorization context, environment, visibility |

Nếu server trả `Cache-Control: no-store`, một compliant HTTP cache không được lưu response để reuse. Một lớp caching tùy biến cũng cần tôn trọng ràng buộc dữ liệu/contract; không coi `ETag` là giấy phép tự lưu dữ liệu nhạy cảm.

### 3.1. Chọn “raw body” hay parsed DTO?

- **Raw bytes**: phù hợp HTTP cache đúng nghĩa khi cần trả representation nguyên vẹn; phải giữ Content-Type/Content-Encoding.
- **Parsed DTO**: phù hợp domain cache nội bộ, nhưng phải version schema, không suy rằng DTO bằng bytes cũ nếu serializer mới đổi.
- **File/storage object**: phù hợp body lớn, lưu kèm metadata, checksum và atomic storage commit.

Đối với ví dụ JSON nhỏ trong bài, có thể lưu chuỗi UTF-8 hoặc DTO bất biến, kèm validator để xử lý 304. Đối với proxy HTTP cho người dùng cuối, ưu tiên cache semantics của HTTP đầy đủ hơn là tự triển khai.

## 4. If-None-Match với ETag: cách revalidation thường được ưu tiên

`ETag` là **entity tag**, một validator opaque do origin định nghĩa. Ví dụ `"catalog-v7"` hoặc `W/"catalog-v7"`. Client không nên giả định tag là SHA-256, số phiên bản tuần tự hay dữ liệu có thể tự tính từ JSON.

Flow:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-v7"
~~~

Nếu selected representation khớp điều kiện theo quy tắc GET:

~~~http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: private, max-age=120
Date: Tue, 10 Nov 2026 09:31:00 GMT
Vary: Accept-Language

~~~

Nếu nội dung thay đổi:

~~~http
HTTP/1.1 200 OK
ETag: "catalog-v8"
Content-Type: application/json
Cache-Control: private, max-age=120
Vary: Accept-Language

{"version":8,"currency":"VND","items":[{"sku":"P17","price":130000}]}
~~~

### 4.1. Strong và weak ETag

| ETag | Kiểu | Ý nghĩa cho validation |
| --- | --- | --- |
| `"v7"` | Strong | Validator có strong comparison semantics |
| `W/"v7"` | Weak | Có thể biểu thị representations tương đương về semantics dù bytes khác |
| `"v8"` | Strong, khác v7 | Không match theo nội dung ETag |
| `v7` không có dấu nháy | Cú pháp không hợp lệ | Không tự thêm dấu nháy nếu không có contract |

Với `If-None-Match` của GET/HEAD, chuẩn dùng **weak comparison**; weak ETag có thể dùng cho cache revalidation. Ngược lại, `If-Range` trong resume download yêu cầu cơ chế validator mạnh phù hợp; không tự dùng weak ETag để nối chunks.

### 4.2. Không tự diễn giải nội dung ETag

Sai:

~~~java
// Không suy ETag là số phiên bản và tự tăng/giảm.
int version = Integer.parseInt(etag.replace("\"", ""));
~~~

Đúng: giữ giá trị ETag theo header semantics và gửi lại qua `If-None-Match` khi cached entry thực sự phù hợp.

### 4.3. Khi có cả ETag và Last-Modified

Có thể gửi cả hai conditional headers để tương thích server/proxy cũ, nhưng **`If-None-Match` được ưu tiên**; recipient phải bỏ qua `If-Modified-Since` khi có `If-None-Match` hợp lệ theo RFC 9110. Một ứng dụng đơn giản thường chỉ gửi ETag nếu có; fallback sang Last-Modified khi không có ETag.

## 5. If-Modified-Since với Last-Modified: fallback có độ chính xác khác

Nếu response ban đầu không có ETag nhưng có:

~~~http
Last-Modified: Mon, 09 Nov 2026 14:00:00 GMT
~~~

Client có thể gửi:

~~~http
GET /v1/catalog?region=vn HTTP/1.1
Host: catalog.partner.example
If-Modified-Since: Mon, 09 Nov 2026 14:00:00 GMT
~~~

Server đánh giá thời điểm selected representation được sửa. Nếu chưa sửa sau thời điểm nêu trong điều kiện, có thể trả 304; nếu đã sửa, trả 200 với nội dung mới.

### 5.1. Hạn chế của timestamp validators

- HTTP-date thường có độ chính xác theo giây; nhiều updates trong một giây có thể khó phân biệt.
- Clock của origin/proxy có thể sai hoặc metadata không ổn định.
- “Last-Modified cũ hơn” không tự chứng minh representations **byte-for-byte giống nhau**.
- API có thể chọn Last-Modified theo dữ liệu liên quan tới representation, không phải thời điểm sửa record thô.
- `If-Modified-Since` nhận HTTP-date đúng chuẩn; đừng thay bằng epoch millis hoặc ISO 8601 nếu upstream không định nghĩa khác.

**Ưu tiên ETag khi có** vì nó được thiết kế để nhận diện selected representation. Tuy nhiên chất lượng validator vẫn phụ thuộc server; một ETag do upstream tạo sai có thể làm client dùng body cũ sai.

## 6. Từ 200 sang 304: hai nhánh dữ liệu khác nhau

~~~mermaid
flowchart TD
    A["Need representation"] --> B{"Cache entry phù hợp và còn fresh?"}
    B -- "Có" --> C["Use stored body: cache hit"]
    B -- "Không" --> D{"Có stored body + validator?"}
    D -- "Không" --> E["Unconditional GET"]
    D -- "Có" --> F["Conditional GET với ETag / Last-Modified"]
    E --> G["Receive response"]
    F --> G
    G --> H{"Status?"}
    H -- "200" --> I["Validate/cache new body"]
    H -- "304" --> J{"Có đúng matching stored entry?"}
    J -- "Có" --> K["Freshen metadata, reuse stored body"]
    J -- "Không" --> L["Contract error / one safe unconditional fetch"]
    H -- "4xx/5xx" --> M["Error policy; stale only if allowed"]
    H -- "redirect" --> N["Origin/redirect policy"]
    I --> O["Serve representation"]
    K --> O
~~~

### 6.1. Khi còn fresh, có nhất thiết gọi mạng không?

Không. Nếu cache entry còn fresh theo Cache-Control/freshness policy, client có thể dùng ngay, tùy request directives/authorization/ứng dụng. Conditional GET thường xuất hiện khi entry **stale**, request yêu cầu revalidation (ví dụ `Cache-Control: no-cache`), hoặc business muốn xác minh lại.

### 6.2. 304 là cache revalidation hit, không phải body download

Quan sát nên phân biệt:

- `CACHE_HIT_FRESH`: trả từ cache, không tạo network call.
- `CACHE_REVALIDATED_304`: đã gọi server, dùng body cũ.
- `CACHE_REPLACED_200`: server gửi body mới.
- `CACHE_MISS_200`: lần đầu tải.
- `CACHE_MISSING_ON_304`: không còn body phù hợp, phải fail/fetch lại.
- `REVALIDATION_ERROR`: DNS/TLS/timeout/5xx, xử lý stale theo policy.

Tỉ lệ 304 cao không tự chứng minh mọi request nhanh: vẫn có DNS/TCP/TLS, network latency và server processing.

## 7. 304 không body: lỗi thường gặp ở client code

### 7.1. Lỗi: ghi body rỗng đè cached body

~~~java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// Sai: 304 không có body JSON mới.
cache.put(key, response.body());
~~~

Khi server trả 304, `response.body()` có thể là chuỗi rỗng, null hoặc kết quả decoder không chứa representation, tùy API. Nếu ghi đè cache bằng đó, các request sau sẽ thấy dữ liệu mất.

### 7.2. Lỗi: coi 304 là lỗi 3xx cần redirect

~~~java
// Sai: không phải mọi 3xx đều phải follow Location.
if (status >= 300 && status < 400) {
    redirectTo(response.headers().firstValue("Location"));
}
~~~

`304` có semantics riêng, không phải redirect. Phân nhánh `304` trước mọi xử lý redirect status.

### 7.3. Lỗi: decode JSON trực tiếp từ 304

~~~java
// Không định nghĩa giá trị 304 là một JSON document mới.
Catalog catalog = mapper.readValue(
        response.body(), Catalog.class);
~~~

Nếu `304`, phải lấy đúng cached DTO/bytes rồi chỉ cập nhật metadata được phép.

### 7.4. Lỗi: “304 nghĩa là success, trả null cũng được”

Với application cache, trả `null` có thể khiến tầng nghiệp vụ xóa dữ liệu, gửi 204 sai, hoặc ghi database null. Hãy dùng kiểu kết quả thể hiện rõ:

~~~java
sealed interface FetchOutcome {
    record FreshBody(byte[] body) implements FetchOutcome {}
    record ReusedStoredBody(byte[] body) implements FetchOutcome {}
}
~~~

Trong ứng dụng lớn, còn có `NotFound`, `RateLimited`, `Unavailable`, `CorruptCache`, hoặc metadata `source=NETWORK/CACHE_REVALIDATED`; không dùng `null` để biểu đạt nhiều trạng thái.

## 8. Cache key: tìm đúng stored representation mới được reuse

Một cache entry không được định danh chỉ bằng đường dẫn `/v1/catalog`. HTTP representation có thể phụ thuộc những điều kiện của request và authorization.

| Thành phần | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Scheme/host/port | `https://catalog.partner.example:443` | Origin khác có dữ liệu khác |
| Method | `GET` | Tránh reuse sai method |
| Raw path/query | `/v1/catalog?region=vn` | Thay region có thể đổi body |
| Headers được Vary nêu | `Accept-Language: vi` | Representation theo ngôn ngữ |
| Principal/tenant | tenant A vs B | Tránh rò dữ liệu riêng |
| Authorization scope | service account/scope version | Representation có thể thay theo quyền |
| Content coding | identity vs gzip | Bytes/hash không tương đương |
| API/schema version | v1 vs v2 | Không parse dữ liệu theo schema sai |
| Environment | staging vs prod | Tuyệt đối không trộn datasets |

### 8.1. Vary tác động tới cache key

Server có thể gửi:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

Cache phải lưu những request header values thích hợp để phân biệt variants khi chọn stored response. Nếu request A là `Accept-Language: vi` nhưng request B là `en`, **không reuse body của A** sau 304 cho request B.

`Vary: *` có semantics đặc biệt: không thể chọn một stored response bằng matching dựa trên request headers thông thường; một HTTP cache không được coi wildcard Vary là biến thể tái sử dụng đơn giản.

### 8.2. Authorization và tenant isolation

Ngay cả khi upstream không trả `Vary: Authorization`, cache dữ liệu cá nhân hóa **phải** phân tách bằng identity/tenant/scope theo policy của ứng dụng. Đừng dùng raw Bearer token/cookie value làm metric label hoặc key đưa vào logs. Có thể dùng stable internal authenticated principal ID cùng version scope và quyền truy cập bảo vệ cache.

### 8.3. Không reuse cross-origin

Cached content của `catalog.partner.example` không được dùng để thỏa response 304 từ `catalog-preview.example` hay redirected endpoint không nằm trong allowed origin. HTTP clients có proxy/CDN phải tuân cache key/redirect/auth trust boundaries.

## 9. Cache-Control: fresh, stale, no-cache và no-store

Các directives thường gặp:

| Directive | Khái quát cho private/client cache |
| --- | --- |
| `Cache-Control: max-age=120` | Representation được coi fresh trong freshness lifetime 120 giây theo age calculation |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải revalidate trước reuse theo điều kiện chuẩn |
| `Cache-Control: no-store` | Không lưu response/request để reuse trong HTTP cache |
| `Cache-Control: private` | Shared cache không được lưu nội dung private, private cache có thể theo quy tắc khác |
| `Cache-Control: public` | Có thể cho shared cache lưu khi thỏa điều kiện; không tự bỏ auth policy |
| `Cache-Control: must-revalidate` | Khi stale, cache không được dùng lại nếu chưa validate thành công trừ khi rule cho phép khác |
| `Cache-Control: stale-while-revalidate` | Cho phép dùng stale trong thời gian nhất định khi revalidate bất đồng bộ nếu được hỗ trợ |
| `Cache-Control: stale-if-error` | Có thể serve stale trong một cửa sổ khi gặp lỗi hợp lệ, nếu được hỗ trợ |
| `Age` | Phản ánh tuổi được ước tính của response qua cache chain |
| `Date` / `Expires` | Metadata thời gian phục vụ freshness calculation |

### 9.1. Không đơn giản “nhận 304 → thêm max-age giây”

Ví dụ response mới có:

~~~http
Date: Tue, 10 Nov 2026 09:31:00 GMT
Age: 30
Cache-Control: max-age=120
~~~

Bỏ qua network transit, khi nhận response này, estimated remaining freshness có thể khoảng **90 giây**, không phải đầy đủ 120. Cache chuẩn tính `current_age` theo RFC 9111, có xét Date/Age và thời gian local/resident. Một `304` có Date/Cache-Control mới cần được cập nhật metadata đúng, không tự tạo `expiresAt = now + maxAge` vô điều kiện.

### 9.2. 304 không làm một response no-store trở nên cacheable

Nếu entry gốc bị cấm lưu theo `no-store`, ứng dụng không nên tạo body cache trái policy chỉ vì về sau có 304. Nếu 304 cập nhật policy thành `no-store`, phải xử lý lại cache admission/eviction theo security rule.

### 9.3. Stale-if-error không phải fallback mặc định

Khi revalidation nhận 503 hoặc timeout, client **không được mặc nhiên** trả cached data cũ vô hạn. Việc phục vụ stale phải được HTTP caching rules và business contract cho phép, có max stale age, quyền truy cập, telemetry và mức độ criticality phù hợp. Với số dư hoặc quyền truy cập, stale có thể không chấp nhận được.

## 10. 304 xác thực lại cached response, không thay thế body

RFC 9111 §4.3.4 quy định khi nhận 304, cache phải tìm **stored response có thể được chọn cho request đó**, sau đó mới cập nhật metadata từ 304 theo các quy tắc của §3.2.

Ví dụ cache đang có:

~~~http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=60
Vary: Accept-Language
Content-Type: application/json

{"version":7,"label":"Xin chào"}
~~~

Một lát sau origin trả:

~~~http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:02:00 GMT
ETag: "cat-v7"
Cache-Control: private, max-age=300
Vary: Accept-Language

~~~

**Body vẫn là JSON phiên bản 7.** Cache có thể cập nhật Date, Cache-Control, ETag và những metadata được 304 cung cấp; không được ghi file/body của 304 đè lên representation đã lưu.

### 10.1. Quy tắc chọn entry theo validator

1. Chỉ xét các entry khớp cache key/request và `Vary`, bỏ qua điều kiện freshness.
2. Nếu 304 có strong validator, phải khớp strong validator với stored response; nếu không khớp, không được cập nhật.
3. Nếu không có strong validator nhưng có weak validator, áp rule chọn stored response khớp phù hợp gần nhất.
4. Nếu 304 không có validator, chỉ được cập nhật trong các tình huống rất hạn chế do RFC 9111 quy định, không phải cứ cùng path là đủ.
5. Với entry được xác định, update headers theo RFC 9111 §3.2; không trộn tùy ý response fields.

Một domain cache tự xây có thể chọn quy tắc **chặt hơn**: từ chối mọi 304 nếu không thể xác minh snapshot/validator/Vary đầy đủ. Điều đó an toàn hơn việc reuse body thuộc biến thể hoặc người dùng khác.

### 10.2. Metadata cần chú ý

| Header | Cần xem xét |
| --- | --- |
| `ETag` | Xác nhận entry; không tự biến tag thành content hash |
| `Last-Modified` | Validator thời gian, có thể cập nhật |
| `Date`/`Age` | Tuổi response và freshness |
| `Cache-Control`/`Expires` | Thời hạn, quyền lưu, quyền phục vụ stale |
| `Vary` | Biến thể nào có thể dùng lại |
| `Content-Location` | Metadata representation, không biến thành redirect |
| `Content-Type` | Đừng decode body cũ dưới schema mới nếu không tương thích |
| `Set-Cookie` | Quản lý session riêng, không là cache key tự động |

Ví dụ chống lỗi:

~~~java
if (status == 304) {
    CachedEntry selected = findMatchingEntry(request, response);
    if (selected == null || !selected.bodyExists()) {
        throw new CacheValidationException(
                "304 without valid stored representation");
    }
    // Update validated metadata atomically; keep original body.
    return selected.body();
}
~~~

`CachedEntry`, `findMatchingEntry` và `CacheValidationException` là các abstraction ứng dụng, không phải API JDK/Spring có sẵn.

## 11. Khi 304 tới nhưng cache đã mất nội dung

Một race hay gặp:

1. Worker A lấy ETag từ cache và gửi If-None-Match.
2. Eviction job hoặc worker B xóa body của entry.
3. Origin trả 304 vì validator vẫn đúng.
4. Worker A chỉ còn ETag, không còn JSON/file để trả cho caller.

Không thể tự dựng nội dung từ 304. Có hai cách hợp lệ:

- Báo lỗi `CACHE_MISSING_ON_304` và để caller retry ở cấp nghiệp vụ.
- **Unconditional GET có giới hạn một lần** (bỏ cả If-None-Match và If-Modified-Since), nhận 200 full body rồi lưu entry mới sau validation.

~~~mermaid
flowchart TD
    A["Conditional GET → 304"] --> B{"Có body đúng cache key/identity?"}
    B -- "Có" --> C["Update metadata; return stored body"]
    B -- "Không" --> D["Invalidate broken entry"]
    D --> E{"Còn deadline và recovery budget?"}
    E -- "Có" --> F["Unconditional GET, không gửi validators"]
    F --> G{"200 + body hợp lệ?"}
    G -- "Có" --> H["Atomic store new entry"]
    G -- "Không" --> I["Error, no empty body"]
    E -- "Không" --> I
~~~

**Không gửi lại cùng conditional request mãi**, vì origin có thể tiếp tục trả 304 và client tiếp tục không có nội dung.

### 11.1. Phân biệt miss và corruption

- Cache miss: không có entry.
- Broken entry: metadata còn nhưng blob/file bị mất.
- Corrupt entry: blob có nhưng hash/size/storageVersion không khớp.
- Variant mismatch: dữ liệu tồn tại nhưng khác request principal, language, encoding hoặc Vary.

Tất cả đều **không đủ** để trả nội dung khi nhận 304. Với cache disk, kiểm checksum/manifest và dùng atomic body+metadata commit.

## 12. Ma trận điều kiện và kết quả

| Local state | Request | Server | Quyết định |
| --- | --- | --- | --- |
| Empty cache | Normal GET | 200 | Validate, có thể lưu |
| Body v7 | If-None-Match v7 | 304 v7 | Reuse v7 và freshen metadata |
| Body v7 | If-None-Match v7 | 200 v8 | Replace với v8 |
| Body v7 | If-None-Match v7 | 304 validator mâu thuẫn | Reject/re-fetch, không blind reuse |
| Body vừa bị evict | Conditional GET đang chạy | 304 | Một unconditional GET hoặc fail |
| Body v7 nhưng principal đổi | Conditional request cũ | 304 | Không dùng entry khác identity |
| Cache stale | Conditional GET | 503 | Stale chỉ khi contract cho phép |
| Cache stale | Conditional GET | 401/403 | Không dùng cache để vượt authorization |
| Body v7 | Conditional GET | 404/410 | Invalidate/negative cache theo policy |
| Body v7 | Conditional GET | 429 | Retry-After và budget; stale riêng |
| Cache fresh | Không cần network | — | Serve nếu policy cho phép |
| Cache không có body | Normal GET | 304 bất ngờ | Protocol failure / unconditioned recovery |
| Cached partial file | If-None-Match | 304 | Không tuyên bố partial file hoàn chỉnh |
| GET stale | Conditional GET | 302 | Redirect/origin policy, không coi là 304 |

## 13. JDK HttpClient: ví dụ lưu JSON và xử lý 304

Ví dụ này là **cache nghiệp vụ giản lược**, dùng cho **một service account** gọi fixed origin và JSON nhỏ (64 KiB). Nó luôn revalidate, không tự tính RFC Age/freshness, không phục vụ nhiều tenants và không xử lý Vary tổng quát. Dùng `synchronized` để minh họa tránh race trong một instance; production nên dùng single-flight **theo key**.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public final class ConditionalCatalogClient {
    private static final int MAX_BYTES = 64 * 1024;

    private record Entry(
            String json, String etag, String lastModified) {}

    private final HttpClient http;
    private final Map<String, Entry> cache = new HashMap<>();

    public ConditionalCatalogClient(HttpClient http) {
        this.http = http;
    }

    public synchronized String get(String region)
            throws IOException, InterruptedException {

        if (region == null || !region.matches("[a-z]{2}")) {
            throw new IllegalArgumentException("Invalid region");
        }

        Entry stored = cache.get(region);
        URI target = URI.create(
                "https://catalog.partner.example/v1/catalog?region="
                        + region);

        HttpRequest.Builder request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Accept-Encoding", "identity")
                .GET();

        if (stored != null && stored.etag() != null) {
            request.header("If-None-Match", stored.etag());
        } else if (stored != null && stored.lastModified() != null) {
            request.header("If-Modified-Since",
                    stored.lastModified());
        }

        HttpResponse<InputStream> response = http.send(
                request.build(),
                HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream stream = response.body()) {
            int code = response.statusCode();

            if (code == 304) {
                if (stored == null) {
                    throw new IOException(
                            "304 without stored JSON body");
                }

                String tag = response.headers()
                        .firstValue("ETag").orElse(null);

                // Chính sách conservative: reject tag khác.
                if (tag != null &&
                        !tag.equals(stored.etag())) {
                    cache.remove(region);
                    throw new IOException(
                            "Unexpected 304 validator");
                }

                String cc = response.headers()
                        .firstValue("Cache-Control")
                        .orElse("")
                        .toLowerCase(Locale.ROOT);
                if (cc.contains("no-store")) {
                    cache.remove(region);
                    throw new IOException(
                            "Cache reuse not permitted");
                }

                // Chỉ reuse body, chưa implement RFC metadata
                // freshening; production phải dùng cache layer chuẩn.
                return stored.json();
            }

            if (code != 200) {
                throw new IOException(
                        "Unexpected HTTP status " + code);
            }

            String coding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(coding)) {
                throw new IOException(
                        "Unexpected content coding");
            }

            byte[] data = stream.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IOException("Response is too large");
            }

            String json = new String(
                    data, StandardCharsets.UTF_8);

            String cc = response.headers()
                    .firstValue("Cache-Control")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            String vary = response.headers()
                    .firstValue("Vary").orElse("");

            // Chỉ hỗ trợ không Vary hoặc fixed Accept.
            boolean simpleVary =
                    vary.isEmpty() ||
                    vary.equalsIgnoreCase("Accept");

            if (!cc.contains("no-store") && simpleVary) {
                cache.put(region, new Entry(
                        json,
                        response.headers().firstValue("ETag")
                                .orElse(null),
                        response.headers()
                                .firstValue("Last-Modified")
                                .orElse(null)));
            } else {
                cache.remove(region);
            }
            return json;
        }
    }
}
~~~

Tạo transport dùng chung:

~~~java
HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

ConditionalCatalogClient catalog =
        new ConditionalCatalogClient(transport);
~~~

### 13.1. Hạn chế cần ghi rõ khi đưa vào sản phẩm

1. Không có Date/Age/cache freshness calculation; nhánh 304 mới chỉ minh họa **reuse body**.
2. Chỉ một trusted principal, request headers và fixed Accept; không được reuse cho nhiều tenants.
3. `Vary` được giới hạn rất hẹp. Nếu response Vary có header khác, không lưu.
4. So ETag bằng equality string chặt hơn weak comparison của If-None-Match; có thể bỏ lỡ hit hợp lệ nhưng không chọn nhầm nội dung.
5. Không có single-flight per key, distributed eviction hay CAS.
6. Không kiểm JSON schema, expected digest, Content-Type và business identity.
7. Với `no-store`, không cho reuse. Nếu cache mất body giữa các lần đọc, cần recovery như mục 11.
8. `readNBytes` cho JSON nhỏ có cap; binary/file lớn nên dùng streaming temp-file pipeline.
9. Cần quản lý toàn bộ deadlines, connection life cycle, auth/redirect/error policy và metrics.
10. Không coi class minh họa là implementation đầy đủ RFC 9111.

**Điểm học:** status 304 trả `stored.json()`; tuyệt đối không lấy response body rỗng ghi đè cache.

## 14. Thiết kế cache production: body, validator và storage version là một

Một cache entry thực tế có thể gồm:

~~~java
record CacheKey(
        String upstream,
        String tenantId,
        String authorizationVersion,
        String method,
        String rawPathAndQuery,
        String language,
        String contentCoding) {}

record CachedRepresentation(
        byte[] rawBody,
        String etag,
        String lastModified,
        String contentType,
        Map<String, String> cacheMetadata,
        long storageVersion,
        String sha256Hex) {}
~~~

`CacheKey` phải lấy tenant/principal từ **authenticated context**, không nhận raw tenantId do caller tự khai. Một `byte[]` nằm trong record vẫn mutable; trong production cần defensive copy hoặc immutable blob handle.

### 14.1. Atomic publication của body và metadata

Nếu metadata ETag v7 được lưu nhưng body file không tồn tại, client có thể gửi conditional GET và nhận 304 mà không có dữ liệu để trả. Đối với file/object store, commit body + metadata + version theo giao thức atomic logical unit: temp file, manifest hoặc transaction.

### 14.2. Khi nhiều requests cùng thấy stale

Dùng **single-flight per cache key** để 100 callers không gửi 100 conditional GET và phá upstream quota. Hạn thời gian mỗi caller vẫn phải được tôn trọng; hủy một caller không nhất thiết hủy shared revalidation mà callers khác còn cần.

### 14.3. 304 đến muộn sau 200 mới

Giả sử A gửi If-None-Match v7; B nhận 200 v8 và commit trước; sau đó A nhận 304 cho v7. Nếu A cập nhật freshness metadata của v8 dựa trên v7, cache có thể sai. Cache commit cần compare-and-swap theo storageVersion/ETag hoặc re-check candidate trước update.

## 15. Spring RestClient: nhánh 304 trong exchange()

Spring `RestClient.exchange((request, response) -> ...)` cho phép đọc status và headers trước khi quyết định trả stored representation. **Các status handlers của `retrieve()` không áp dụng trong `exchange()`**, vì callback tự xử lý HTTP response.

Ví dụ một method trong gateway có `RestClient` đã gắn trusted base URL và một snapshot của cùng resource:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CachedJson(String json, String etag) {}

String fetchWithRestClient(
        RestClient client,
        String resourceId,
        CachedJson snapshot) {

    if (resourceId == null ||
            !resourceId.matches("[A-Za-z0-9_-]{1,48}")) {
        throw new IllegalArgumentException("Invalid ID");
    }

    return client.get()
            .uri("/v1/config/{id}", resourceId)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> {
                if (snapshot != null && snapshot.etag() != null) {
                    h.setIfNoneMatch(snapshot.etag());
                }
            })
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();

                if (status == 304) {
                    if (snapshot == null) {
                        throw new IOException(
                                "304 without matching cached body");
                    }
                    // Trước khi reuse ở production:
                    // verify validator + Vary + storage version.
                    return snapshot.json();
                }

                if (status == 200) {
                    byte[] data = response.getBody()
                            .readNBytes(64 * 1024 + 1);
                    if (data.length > 64 * 1024) {
                        throw new IOException(
                                "Response too large");
                    }
                    return new String(
                            data, StandardCharsets.UTF_8);
                }

                throw new IOException(
                        "Unexpected HTTP status " + status);
            });
}
~~~

`CachedJson` là record ứng dụng. Code tập trung **điểm phân nhánh**, chưa thực hiện cache update sau 200 hoặc freshening metadata trên 304; caller/store owner cần thực hiện những bước đó theo transaction/version check.

### 15.1. Với retrieve().toEntity(...)

Nếu dùng:

~~~java
ResponseEntity<String> entity = client.get()
        .uri("/v1/config/{id}", resourceId)
        .headers(h -> {
            if (etag != null) h.setIfNoneMatch(etag);
        })
        .retrieve()
        .toEntity(String.class);
~~~

Cần kiểm `entity.getStatusCode().value() == 304` **trước** khi sử dụng `entity.getBody()`. Trên 304, body có thể null/không tồn tại; không tự hiểu là JSON rỗng. Với `retrieve()`, status 4xx/5xx thông thường kích hoạt error handlers.

### 15.2. Response lifecycle

Trong `exchange()`, đọc body bên trong callback theo ownership của request factory; không giữ `response.getBody()` để đọc sau khi callback đã kết thúc. Với HTTP errors, đọc error payload có giới hạn hoặc đóng/cancel theo contract để không rò connection.

### 15.3. Client theo upstream và identity

Cấu hình `RestClient` cho một trusted upstream với TLS, redirect policy và auth riêng. Base URL không phải security boundary nếu code cho caller cung cấp absolute URI. Nếu dùng shared HTTP cache dưới RestClient, có thể nhận **logical 200 body** đã được cache xử lý thay vì raw network 304.

## 16. Spring WebClient: exchangeToMono cho 304 và response body ownership

Với reactive WebClient, `retrieve().bodyToMono(Dto.class)` thuận tiện nhưng không đủ rõ khi cần phân biệt 200 và 304. Sử dụng `exchangeToMono`:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record CachedJson(String json, String etag) {}

Mono<String> fetchWithWebClient(
        WebClient client,
        String resourceId,
        CachedJson snapshot) {

    if (resourceId == null ||
            !resourceId.matches("[A-Za-z0-9_-]{1,48}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid ID"));
    }

    return Mono.defer(() -> client.get()
            .uri("/v1/config/{id}", resourceId)
            .headers(headers -> {
                if (snapshot != null && snapshot.etag() != null) {
                    headers.setIfNoneMatch(snapshot.etag());
                }
            })
            .exchangeToMono(response -> {
                int status = response.statusCode().value();

                if (status == 304) {
                    if (snapshot == null) {
                        return response.releaseBody()
                                .then(Mono.error(
                                    new IllegalStateException(
                                        "No cached representation")));
                    }
                    // Verify cache key, ETag, Vary/version
                    // then freshen metadata atomically.
                    return response.releaseBody()
                            .thenReturn(snapshot.json());
                }

                if (status == 200) {
                    // Chỉ dùng cho JSON nhỏ có configured codec cap.
                    return response.bodyToMono(String.class);
                }

                return response.createException()
                        .flatMap(Mono::error);
            }));
}
~~~

**Điểm cần hiểu:**

- `exchangeToMono` kiểm status 304 trước khi body decode.
- `response.releaseBody()` xử lý lifecycle ở nhánh không dùng body; 304 chuẩn không có content.
- Với `exchangeToMono`, Spring cũng release unconsumed content khi publisher hoàn tất, nhưng explicit handling giúp dễ review.
- `Mono.empty()` vì body rỗng ở 200 không đồng nghĩa 304; không thay bằng `switchIfEmpty(Mono.just(oldBody))` vô điều kiện.
- `bodyToMono(String.class)` chỉ phù hợp nội dung nhỏ; cấu hình `maxInMemorySize` và response size limits.

### 16.1. Lấy snapshot đúng lúc subscribe

Ở ví dụ trên, `snapshot` đã được cung cấp từ bên ngoài. Nếu cache biến đổi giữa subscriptions hoặc retry, nên lấy snapshot trong `Mono.defer`:

~~~java
return Mono.defer(() -> {
    CachedJson current = cacheForAuthorizedUser.get(resourceId);
    return buildConditionalRequestAndHandle(
            resourceId, current);
});
~~~

`cacheForAuthorizedUser` và `buildConditionalRequestAndHandle` là abstraction ứng dụng. Dù lấy snapshot mỗi subscription, cập nhật cache vẫn cần compare-and-swap hoặc single-flight để chống 304 cũ overwrite metadata mới.

### 16.2. Cancellation

Caller cancel khi revalidation đang chờ thì publisher và HTTP exchange phải ngừng theo connector contract. Không tự `subscribe()` ẩn vào WebClient trong gateway để chạy tiếp một request có thể lấy dữ liệu của user đã logout. Nếu single-flight được chia sẻ, ownership/cancel phải được thiết kế để một caller cancel không làm mất kết quả của callers khác đang hợp lệ.

## 17. Manual domain cache hay transparent HTTP cache?

Có hai cách vận hành khác nhau:

| Kiểu caching | Ai lưu body? | Ai diễn giải 304? | Business nhìn thấy |
| --- | --- | --- | --- |
| Manual/domain cache | Application code | Application code | 200/304 raw network status |
| Transparent HTTP cache | HTTP caching transport | Cache implementation | Có thể nhận lại body với logical status 200 |
| Shared reverse-proxy/CDN cache | Gateway/CDN | Cache phía trung gian | Phụ thuộc policy/headers |
| Không có cache | Không ai | Không ai | 304 không đủ để cung cấp data |

### 17.1. Không trộn hai owners vô tình

Nếu OkHttp/Apache đã có caching module, application không nên tự gắn `If-None-Match` rồi tự diễn giải một 304 mà không hiểu caching layer. Request headers tự đặt có thể thay đổi cache strategy. Chọn rõ **owner của HTTP revalidation** hoặc thiết kế giao thức giữa hai tầng với test thực.

### 17.2. JDK HttpClient

JDK `java.net.http.HttpClient` không tự cung cấp general-purpose persistent RFC 9111 HTTP response cache chỉ vì được khởi tạo. Nó có thể gửi conditional headers và trả status 304; caller/cache library quyết định cách lưu body và metadata. `CookieManager` của JDK lưu cookies, **không** phải response cache.

## 18. OkHttp Cache: network 304 có thể trở thành logical 200

OkHttp có `okhttp3.Cache` độc lập với `CookieJar`. Ví dụ dùng disk cache riêng cho một trusted service account:

~~~java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

Cache cache = new Cache(
        new File("/var/app/private-cache/catalog"),
        32L * 1024 * 1024);

OkHttpClient client = new OkHttpClient.Builder()
        .cache(cache)
        .followRedirects(false)
        .build();
~~~

Cần bảo vệ filesystem permissions, tránh dùng cùng cache với các principals không tương thích và đóng resources ở cuối lifecycle.

Khi caching layer đã lưu 200 với body, lần revalidation có thể gửi conditional GET và nhận **network response 304**; caching layer sẽ kết hợp metadata với body cũ rồi trả **response hiệu dụng 200** cho business code theo cache behavior. Có thể quan sát:

~~~java
try (Response response = client.newCall(request).execute()) {
    int visibleStatus = response.code();

    Response cacheSide = response.cacheResponse();
    Response networkSide = response.networkResponse();

    // cacheSide != null: cached response tham gia.
    // networkSide != null: có network exchange.
    // Một conditional hit có thể:
    //   visibleStatus == 200
    //   networkSide.code() == 304
}
~~~

Đừng lập luận “upstream trả 304 nhưng business không bao giờ thấy 304 là bug” khi client có transparent HTTP cache. Kiểm `cacheResponse()`, `networkResponse()` và đúng dependency version.

### 18.1. Khi cache không đủ điều kiện lưu

`Cache-Control: no-store`, request Authorization hoặc các rules khác có thể khiến response không được cache. Không ép cache nhận private data để đạt 304 hit-rate cao. Cache miss sẽ nhận 200 full content (nếu server hợp lệ), không tự tạo 304.

## 19. Apache HttpClient 5 caching khác CookieStore

Apache HC5 có module riêng `httpclient5-cache`. Caching client có thể revalidate stale responses và cập nhật metadata; `BasicCookieStore` chỉ lưu cookie, không lưu body và ETag.

~~~java
import org.apache.hc.client5.http.impl.cache.CachingHttpClients;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

try (CloseableHttpClient client =
             CachingHttpClients.createMemoryBound()) {
    // Gọi GET với HTTP response handler phù hợp.
    // Caching layer xử lý việc lưu và validation theo policy.
}
~~~

### 19.1. Shared cache hay private cache?

Apache `CacheConfig` có cấu hình `sharedCache`: default của caching module ở một số phiên bản là shared, không lưu response có Authorization hoặc `Cache-Control: private` theo các điều kiện như private browser cache. Nếu muốn dùng cho một logical principal, cân nhắc private cache config **và** per-principal isolation, không chỉ chuyển `sharedCache=false` rồi dùng chung toàn ứng dụng.

### 19.2. Cấu hình cần review

- Cache entry size, max entries và disk/heap quota.
- Quy tắc fresh/stale, Date/Age và validation.
- `Vary`, Authorization, no-store/no-cache/private.
- Async stale-while-revalidate nếu bật, owner của background tasks.
- Cache directory / identity scope và cleanup khi logout/rotation.
- Hiệu năng connection pool và response body lifecycle.

RestClient khi dùng Apache caching request factory có thể nhận logical body đã được caching transport cung cấp, chứ không phải 304 network raw.

## 20. Cookies, Authorization và 304 không được phá isolation

Một cache key chỉ dựa trên URL là **không đủ** khi nội dung phụ thuộc người dùng. Ví dụ:

~~~http
GET /v1/profile HTTP/1.1
Host: portal.partner.example
Cookie: SID=session-A
If-None-Match: "user-A-v2"
~~~

Nếu tenant B tái sử dụng ETag/body của tenant A, một response 304 có thể khiến B nhận profile A từ cache — lỗ hổng bảo mật nghiêm trọng dù cache “hoạt động đúng” theo một key sai.

### 20.1. Quy tắc isolation

1. Lấy principal/tenant từ authentication layer, không tin raw tenantId do input tùy ý.
2. Mỗi private cached representation thuộc một identity/scope/version xác định.
3. Khi logout, role downgrade hoặc token scope thay đổi, invalidate các entries không còn được phép truy cập.
4. Nếu dùng `Cookie` cho session, không gửi cached representation của SID A cho SID B.
5. Nếu upstream có HTTP response cache dùng chung/CDN, áp `Cache-Control: private/no-store`, `Vary` và shared cache rules phù hợp.
6. Không dùng raw bearer token/cookie làm metric label; nếu bắt buộc lưu credentials ở key, bảo vệ secret và lifecycle rõ.
7. Một 304 **không chứng minh** caller vẫn có authorization nếu upstream cache/auth implementation lỗi; kiểm access control phía application trước khi trả cached body.

### 20.2. Cache key và Vary không thay authorization

Vary cho biết request headers ảnh hưởng representation selection. Nó **không thay thế** permission checks. Một server có thể quên `Vary: Cookie`; client vẫn phải cô lập dữ liệu private theo security contract.

## 21. Retry, 5xx, timeout và stale data

Trong quá trình revalidation, network có thể trả:

- `304`: dùng stored body nếu hợp lệ.
- `200`: cập nhật content.
- `5xx`: upstream không thể hoàn tất request.
- `429`: quota/rate limit.
- DNS/TCP/TLS/timeout: chưa có HTTP response hợp lệ.
- Cancel: caller không còn cần kết quả.

Stale fallback có thể hữu ích cho dữ liệu ít thay đổi như danh mục công khai, nhưng nguy hiểm cho balance, authorization, quotas, policy và cấu hình bảo mật.

| Loại dữ liệu | Stale khi lỗi? | Ghi chú |
| --- | --- | --- |
| Catalog sản phẩm public | Có thể, giới hạn tuổi | Nêu rõ last-validated time |
| Tài liệu static public | Có thể theo cache policy | Check content identity |
| Bảng giá có hiệu lực theo giờ | Tùy SLA/contract | Có thể sai giá nếu stale |
| Profile private | Chỉ khi authorization và policy cho phép | Bảo vệ identity, no-store |
| Số dư tài khoản | Thường không | Gây quyết định sai |
| Quyền truy cập/feature security flag | Thường không | Không dùng stale để bypass auth |
| Token/secret/revocation list | Không theo default | Cần freshness nghiêm |

### 21.1. Không retry vô hạn một 304 khi không có cached body

Nếu cache đã mất, một lần unconditional GET có budget thường hợp lý hơn retry conditional mãi. Nếu 200 mới không đến trước deadline, trả failure, không phát dữ liệu rỗng giả.

### 21.2. Tổng deadline

Logical deadline bao trùm: cache lookup, DNS/connect, GET, response body (nếu 200), validation, storage commit và backoff/retry. Không đặt timeout riêng cho từng attempt rồi cho phép một operation chạy vô hạn qua nhiều attempts.

### 21.3. Cancellation và background revalidation

Nếu dùng stale-while-revalidate background, phải có owner rõ cho tasks, deduplication, concurrency, budget và cancellation. Không bắt một WebClient subscription giữ credential/session của người đã logout chỉ vì background job tiếp tục không kiểm scope.

## 22. Đừng nhầm 304 với HEAD, 206 hoặc 412

### 22.1. Conditional HEAD có thể trả 304

`If-None-Match` hoặc `If-Modified-Since` cũng áp cho HEAD theo HTTP semantics. Một HEAD có thể dùng để kiểm metadata khi chưa cần tải body. Nhưng:

- HEAD bình thường không có body, ngay cả khi status 200.
- HEAD 200 không tự chứa nội dung để thay một GET cache entry bị mất.
- 304 cho conditional HEAD không phải body rỗng cần lưu.
- HTTP cache có thêm quy tắc freshening response qua HEAD (§4.3.5 RFC 9111); đừng viết logic “HEAD 200 ⇒ GET body empty”.

Nếu đã mất file, muốn nhận lại full representation phải dùng GET phù hợp, không chỉ HEAD.

### 22.2. If-Match khác If-None-Match

| Header | Mục tiêu | Status thường gặp |
| --- | --- | --- |
| `If-None-Match` với GET | Tái dùng representation khi không đổi | 304 hoặc 200 |
| `If-Modified-Since` với GET | Revalidation dựa trên modification date | 304 hoặc 200 |
| `If-Match` với PUT/PATCH/DELETE | Chặn lost update, yêu cầu precondition mạnh phù hợp | 412 nếu không khớp |
| `If-Unmodified-Since` | Precondition sửa/xóa theo thời gian | 412 nếu thất bại |
| `If-Range` cùng Range | Resume/partial data nếu validator còn phù hợp | 206 hoặc 200 |
| `Range` | Yêu cầu một phần representation | 206 nếu được chấp nhận |

Không coi `412 Precondition Failed` của update là một `304 Not Modified` khác dạng. 304 báo revalidation của retrieval; 412 báo một precondition của method không đạt và có thể cần conflict resolution.

### 22.3. Partial file và Content-Range

Nếu đã lưu 20 MiB trong một download 80 MiB, một 304 cho If-None-Match **không chứng minh 60 MiB còn thiếu đã có ở cache**. Resume cần request Range, validator phù hợp (thường strong ETag), kiểm 206/Content-Range/actual bytes, rồi xác minh toàn bộ file trước publish. Không ghép body của 200 vào partial file nếu server bỏ qua Range.

## 23. Storage consistency: body, metadata và version phải commit cùng nhau

Một cache có thể nằm trong RAM, disk, database, Redis hoặc object store. Khi nhận 304, phải giữ **entry identity** nhất quán:

~~~text
CacheKey (origin + path/query + Vary + principal)
    |
    +-- blob/ref + checksum/size
    +-- ETag / Last-Modified
    +-- Date / Age / Cache-Control / Expires
    +-- Vary request selectors
    +-- storageVersion / validatedAt / access policy
~~~

### 23.1. Quy trình update transaction

1. Lookup snapshot, kiểm cache key, principal và content present.
2. Gửi conditional request từ validator của **snapshot đó**.
3. Nhận 304 và verify validator/variant theo RFC/policy.
4. Dựng metadata mới từ 304, không thay blob contents.
5. Commit metadata bằng compare-and-swap trên `storageVersion`.
6. Nếu compare-and-swap thất bại, đọc entry mới, không ghi metadata cũ lên representation mới.
7. Nếu blob không tồn tại hoặc checksum fail, invalidate entry và unconditional GET có budget.

### 23.2. Vấn đề ABA

Entry v7 có thể bị xóa rồi một entry mới cũng được lưu với ETag v7 nhưng có principal/schema khác. Chỉ so ETag **không đủ** xác minh identity; cần cache key và storageVersion monotonic hoặc một content-addressed object ID phù hợp.

### 23.3. Cache trên disk

Dùng staging temp + atomic metadata manifest hoặc transaction để tránh:

- Body đã cập nhật nhưng metadata vẫn gắn ETag cũ.
- Metadata đã được freshen nhưng file blob bị cleanup.
- Hai worker ghi đè file cùng path.
- Một 304 tới muộn cập nhật metadata của body mới hơn.
- Cache corruption khiến file trả sai dù checksum của 304 không có.

### 23.4. Eviction và quota

Các entry phải có dung lượng/TTL/quota phù hợp. Revalidation request đang chạy có thể giữ reference tới blob; nếu eviction xóa blob giữa chừng, phải detect và recover/fail. Không giữ mọi historical representation để tránh cache miss; storage tăng vô hạn cũng là lỗi vận hành.

## 24. Unit tests cho nhánh 304: kiểm nguyên tắc trước network

Có thể tách quyết định về body thành một hàm **thuần** để test, trước khi nối transport và storage thực.

~~~java
import java.util.Objects;

record StoredBody(String json, String etag) {}

final class CacheResultSelector {
    static String chooseBody(
            int status,
            String networkBody,
            String networkEtag,
            StoredBody stored) {

        if (status == 200) {
            if (networkBody == null) {
                throw new IllegalStateException(
                        "200 missing expected representation");
            }
            return networkBody;
        }

        if (status == 304) {
            if (stored == null || stored.json() == null) {
                throw new IllegalStateException(
                        "304 but no stored body");
            }
            if (networkEtag != null &&
                    !Objects.equals(
                            networkEtag, stored.etag())) {
                throw new IllegalStateException(
                        "304 validator mismatch");
            }
            return stored.json();
        }

        throw new IllegalStateException(
                "Unexpected status " + status);
    }
}
~~~

Đây là một **policy kiểm tra conservative** cho demo JSON, chưa xử lý weak ETag matching, Vary, cache metadata hay HTTP protocol đầy đủ. Mục tiêu của hàm là test đúng body selection.

### 24.1. JUnit 5: không ghi đè bằng rỗng

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CacheResultSelectorTest {

    @Test
    void notModifiedReusesStoredBody() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        String result = CacheResultSelector.chooseBody(
                304, "", "\"v7\"", saved);

        assertEquals("{\"version\":7}", result);
    }

    @Test
    void new200ReplacesOldBody() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        String result = CacheResultSelector.chooseBody(
                200, "{\"version\":8}", "\"v8\"", saved);

        assertEquals("{\"version\":8}", result);
    }

    @Test
    void noBodyOn304MustNotLookLikeSuccess() {
        assertThrows(IllegalStateException.class, () ->
                CacheResultSelector.chooseBody(
                        304, "", "\"v7\"", null));
    }

    @Test
    void mismatchedValidatorIsRejected() {
        StoredBody saved =
                new StoredBody("{\"version\":7}", "\"v7\"");

        assertThrows(IllegalStateException.class, () ->
                CacheResultSelector.chooseBody(
                        304, "", "\"v8\"", saved));
    }
}
~~~

Hàm test này không quyết định liệu raw `304` network response có được caching proxy xử lý thành logical 200 hay không; đó là trách nhiệm integration tests ở tầng transport.

## 25. Ma trận HTTP integration tests

Dùng local HTTP test server như MockWebServer, WireMock hoặc `com.sun.net.httpserver.HttpServer`; không gọi production provider để tạo lỗi giả.

| Nhóm | Kịch bản | Điều cần assert |
| --- | --- | --- |
| First fetch | 200 + body v7 + ETag | Store body và validator |
| Revalidate | If-None-Match v7 → 304 | Dùng body v7, body không bị thay bằng rỗng |
| Updated | If-None-Match v7 → 200 v8 | Replace body/validator v8 |
| Legacy | Last-Modified + If-Modified-Since | 304 được xử lý đúng khi không có ETag |
| Both headers | If-None-Match + If-Modified-Since | Precedence theo RFC 9110 |
| Weak tag | W/"v7" trên GET | Không tự cấm weak validation |
| Strong mismatch | 304 mang validator không khớp | Không update entry sai |
| Eviction | Body bị xóa giữa request và 304 | Unconditional GET một lần hoặc fail |
| No conditional | Unexpected 304 | Không trả empty body |
| Missing header | 304 thiếu một vài metadata | Quyết định theo validator selection rules |
| Vary | Accept-Language vi/en | Không reuse chéo language |
| Vary star | Vary: * | Không chọn stored response như variant thường |
| Auth | User A/B cùng URL | Không trả body A cho B |
| Authorization changes | Role/token scope đổi | Invalidate private entry |
| No-store | 200/no-store hoặc 304 thay no-store | Không lưu/trả trái chính sách |
| No-cache | Stored entry phải revalidate | Không serve stale tùy ý |
| Age | Date/Age/max-age khác nhau | Không reset freshness đơn giản |
| 404/410 | Resource removed | Không giả cache hit |
| 401/403 | Session invalid | Không dùng cache để né auth |
| 429/503 | Revalidation lỗi | Retry/stale theo policy |
| Timeout | No response hoặc body ngắt | Không sửa cache entry cũ thành empty |
| Redirect | 302 host khác | Origin policy, không leak credentials |
| HEAD | Conditional HEAD 304 | Không mất stored GET body |
| Range | Partial file và 304 | Không coi partial complete |
| Concurrency | A 304 v7 tới sau B 200 v8 | Không ghi metadata v7 lên v8 |
| Corruption | Blob size/checksum mismatch | Reject, repair/fetch |
| Cache eviction | Chỉ còn ETag metadata | Không tự coi 304 là success |
| Transparent cache | OkHttp cache 200 + network 304 | Dữ liệu cũ và status đúng tầng |
| Logging | HTTP diagnostics | Không log token/cookie/raw private body |

### 25.1. Golden HTTP conversation

Test fixture có thể mô tả:

~~~yaml
name: catalog-revalidation
initialResponse:
  status: 200
  etag: '"catalog-v7"'
  cacheControl: 'private, max-age=0'
  body: '{"version":7}'
nextRequest:
  method: GET
  ifNoneMatch: '"catalog-v7"'
validationResponse:
  status: 304
  etag: '"catalog-v7"'
  body: ''
expected:
  logicalBody: '{"version":7}'
  logicalResult: CACHE_REVALIDATED_304
~~~

Golden fixture không tự chứng minh full RFC cache behavior; thêm cases Vary, Date/Age và tenant isolation với real transport.

## 26. Kiểm thử connector thật thay vì chỉ mock service

### 26.1. Spring RestClient

Với `MockRestServiceServer`, có thể kiểm conditional header được gắn, 200/304 được phân nhánh và body cũ không bị xóa. Tuy nhiên mock tầng RestClient có thể bỏ qua redirect/cookie/cache behavior của underlying JDK/Apache transport; cần test local server thật cho các trường hợp đó.

### 26.2. WebClient

Dùng fake `ExchangeFunction` cho các unit tests với `ClientResponse` 200/304, và Reactor `StepVerifier` để kiểm:

- 304 publisher emit đúng cached DTO/body.
- Nếu không có cached entry, emit error, không emit empty success.
- 200 body update được store đúng scope.
- Request bị cancel trước khi validation xong không commit metadata không hợp lệ.
- Một subscription mới lấy snapshot/ETag mới qua `Mono.defer`.
- Cache key/tenant được validate trước khi serve stored body.

### 26.3. OkHttp và Apache caching

Dùng local test server phục vụ 200 + validator rồi 304. Quan sát HTTP network requests và logical application response **riêng biệt**. Với OkHttp, response có thể có `cacheResponse()` và `networkResponse()`; kiểm cả body và cache metadata. Với Apache HC5 kiểm private/shared cache configuration và Authorization/no-store.

### 26.4. Test concurrency bằng barrier

Dùng fake server trì hoãn 304 v7. Trong lúc đó, request khác trả 200 v8 và commit. Giải phóng 304 v7 và assert storage vẫn là body v8 cùng metadata v8. Nếu code chỉ `cache.put(key, old.withNewExpiry())` không CAS, test sẽ bắt bug này.

## 27. Bảo mật: cache cá nhân hóa và session cookies

### 27.1. Đừng gửi nhầm validators sang upstream khác

`If-None-Match` có thể tiết lộ thông tin về bản nội dung đã thấy (tracking/fingerprinting) nếu client gửi sang origin khác ngoài dự kiến. Kiểm origin/scheme/port trước khi gắn validator. Chỉ dùng stored metadata của đúng upstream, version và principal.

### 27.2. Cookies và Authorization

Nếu server dùng `Cookie: SESSION=...` hoặc `Authorization: Bearer ...` để tạo response cá nhân hóa, cache key/permission cần gắn với danh tính đúng. Dù RFC 9111 có quy tắc hạn chế shared cache cho request có Authorization, domain cache tự xây **không tự được bảo vệ** nếu lưu bằng Map keyed URL.

### 27.3. Trạng thái logout hoặc hạ quyền

Khi user logout, session bị revoke hoặc roles thay đổi, không được tiếp tục trả profile từ cache cũ chỉ vì chưa hết max-age. Chính sách application có thể yêu cầu invalidate ngay mọi private entries theo principal/version để đảm bảo không dùng dữ liệu không còn quyền truy cập.

### 27.4. Redirect/SSRF

Một `302` trong revalidation không phải `304`. Nếu follow redirect thủ công, kiểm lại scheme/host/port/IP và auth headers. Không cho input URL tùy ý gây DNS rebinding hay chuyển conditional headers, cookies hoặc bearer token sang origin ngoài phạm vi.

### 27.5. Không lưu credential trong logs/cache keys công khai

Cache keys có thể cần auth scope nhưng không nên log raw Cookie hoặc Bearer token. Dùng authenticated internal principal ID và scope version được kiểm quyền, cùng storage ACL và encryption nếu cached body nhạy cảm.

## 28. Observability: phân biệt network 304 và logical cache hit

Một event có cấu trúc:

~~~json
{
  "dependency": "catalog-partner",
  "operation": "getCatalog",
  "routeTemplate": "/v1/catalog",
  "cacheOutcome": "CACHE_REVALIDATED_304",
  "networkHttpStatus": 304,
  "logicalBodySource": "STORED_RESPONSE",
  "bytesDownloaded": 0,
  "cacheMetadataUpdated": true,
  "elapsedMillis": 74,
  "attemptCount": 1
}
~~~

### 28.1. Metrics nên có

| Metric | Ý nghĩa |
| --- | --- |
| `http_cache_lookup_total` | Hit/miss theo dependency và scope class |
| `http_cache_revalidation_total` | 304, replaced-200, errors |
| `http_cache_stored_body_bytes` | Disk/heap capacity |
| `http_cache_eviction_total` | Eviction nguyên nhân/size |
| `http_cache_missing_on_304_total` | Dấu hiệu race hoặc store corruption |
| `http_cache_validator_mismatch_total` | Protocol/implementation drift |
| `http_cache_stale_served_total` | Serve stale có policy |
| `http_cache_revalidation_duration_seconds` | Network validation latency |
| `http_cache_bytes_saved_total` | Ước tính bandwidth tiết kiệm |
| `http_cache_cas_conflicts_total` | Concurrent updates bỏ vì version thay đổi |

Không đưa raw URL query có PII, ETag giá trị ngẫu nhiên, session cookie, user ID hoặc tenant ID có cardinality cao làm metric labels.

### 28.2. Không nhầm tỷ lệ 304 cao với đúng đắn

Một hệ thống có thể có hit-rate rất cao nhưng phục vụ sai dữ liệu giữa hai tenants. Cần đo cả validator mismatch, auth denial, cache cross-talk tests, corruption và freshness policy. 304 chỉ là optimization khi dữ liệu phù hợp vẫn được giữ.

### 28.3. Tracing

Một logical span có thể gồm cache lookup, revalidation exchange và metadata commit. Với transparent caching, network span có thể nhận 304 còn business span nhận 200. Tách rõ `network.status` và `logical.result` để không kết luận nhầm rằng origin trả body mới.

## 29. Bài tập tổng hợp: cache catalog theo ngôn ngữ và tenant

Một gateway gọi Catalog API:

- `GET /v1/catalog?region=vn` với `Accept-Language: vi/en`.
- Mỗi tenant có visibility khác nhau do bearer token/scope.
- Server trả `ETag` và `Cache-Control: private, max-age=120`.
- Sau một số thời gian, revalidation có thể trả 304 hoặc 200.
- Cache nằm trên disk/Redis, có eviction và nhiều gateway replicas.
- Network đôi khi trả timeout/429/503.
- Người dùng có thể logout, đổi scope hoặc xóa quyền.

Yêu cầu thực hành:

1. Định nghĩa CacheKey gồm region, language, authenticated tenant, scope version và upstream origin.
2. Định nghĩa CachedRepresentation gồm body bytes, ETag, Last-Modified, Date/Age/Cache-Control/Vary và storageVersion.
3. Khi miss, GET không condition rồi lưu body+metadata atomically nếu cache policy cho phép.
4. Khi fresh, dùng cache mà không tạo network call theo cache policy.
5. Khi stale, ưu tiên If-None-Match, fallback If-Modified-Since.
6. Nhận 304: xác minh validator/candidate, giữ nguyên body, freshen metadata đúng RFC.
7. Nhận 200 mới: verify content/body, replace cùng versioning logic.
8. Nếu 304 nhưng blob mất: invalidate và unconditional GET một lần theo deadline.
9. Test hai languages và hai tenants dùng cùng raw URL nhưng không thấy nhầm dữ liệu.
10. Test 304 v7 tới trễ sau 200 v8, xác minh CAS chống overwrite.
11. Test 401/403 và logout không dùng cached private data để bypass quyền.
12. Test 429/503 với stale policy rõ, không fallback vô hạn.
13. Test transparent OkHttp Cache hoặc Apache caching nếu được chọn, không trộn manual validators.
14. Thu thập outcome, latency, bytes saved, mismatch và cleanup metrics.
15. Tạo runbook cho cache corruption, validator drift, failover và invalidation.

**Tiêu chí đạt:** 304 luôn reuse **đúng** stored body và metadata, không bao giờ thay bằng rỗng, không cross-tenant, không bypass authorization, và các race/update đều có kết quả xác định.

## 30. Những sai lầm phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xem 304 như 200 có body mới | Ghi đè cache bằng rỗng | Reuse existing representation |
| Xem mọi 3xx là redirect | Xử lý 304 sai | Branch 304 riêng |
| Deserialize JSON của 304 | Parser error/empty DTO | Lấy stored body |
| Trả null cho 304 | Mất dữ liệu ở tầng nghiệp vụ | Typed cache result |
| Cache key chỉ là URL | Lộ dữ liệu giữa tenants/languages | Key + Vary + principal/scope |
| So ETag như SHA-256 | Diễn giải validator sai | Treat as opaque |
| Gửi If-Modified-Since thay ETag khi có ETag | Revalidation không tối ưu | If-None-Match ưu tiên |
| Reset full max-age sau 304 | Freshness sai Age/Date | RFC 9111 age calculation |
| Dùng no-store entry | Vi phạm cache policy | Reject/evict |
| Dùng 304 dù body đã bị evict | Không thể dựng content | Unconditional GET hoặc fail |
| 304 v7 cập nhật entry v8 | Race stale metadata | CAS/storageVersion |
| Không kiểm ETag trên 304 | Có thể chọn sai entry | Validator selection rules |
| 304 làm file partial “hoàn thành” | File hỏng | Range/206/integrity riêng |
| Trả stale sau 401/403 | Vượt access control | Invalidate/deny theo policy |
| Không phân biệt cache và cookie | Session/cached body lẫn scope | Separate stores/ownership |
| Dùng transparent cache cùng manual conditional logic không test | Nhiều layers hiểu status khác | Một owner của revalidation |
| Log full cached body/ETag/token | Rò thông tin | Redacted metadata |
| Không quota cached files | Full disk/OOM | Size/TTL/eviction |
| Retry conditional GET mãi khi cache trống | 304 loop | Unconditional recovery có budget |
| Bật auto redirects tới host bất kỳ | SSRF và credential leak | Fixed origin/redirect policy |

## 31. Checklist production

1. Dữ liệu có phù hợp caching không hay `no-store` bắt buộc?
2. Nếu cache, owner là domain service hay transparent HTTP cache?
3. Cache key có method, origin, path/query, Vary selectors và principal/scope không?
4. Cookie/Authorization private data có được cô lập trong cache và khi serve không?
5. Có phân biệt fresh hit, revalidated 304, replaced 200 và miss không?
6. Có dùng If-None-Match khi ETag tồn tại, fallback If-Modified-Since phù hợp không?
7. Có phân biệt strong/weak ETag và không tự tính tag từ body không?
8. Status 304 có được xử lý như không body và không redirect không?
9. Khi 304, có kiểm đúng stored representation trước reuse không?
10. Metadata 304 có được cập nhật theo RFC 9111, không reset age tùy tiện không?
11. Vary/Cache-Control/Date/Age/Expires/no-store có được xử lý đúng không?
12. Nếu body bị evict/corrupt, có unconditional recovery một lần hoặc fail không?
13. Body+metadata+storageVersion được commit atomically không?
14. Có CAS/single-flight cho revalidation đồng thời không?
15. Một 304 cũ có thể ghi đè 200 mới hơn không?
16. Login/logout/scope change có invalidate private entries không?
17. HTTP 401/403 có bị cache stale fallback che giấu không?
18. Stale-if-error có giới hạn thời gian, quyền và contract rõ không?
19. Timeout/retry/cancellation có total deadline không?
20. 301/302/307/308 có redirect/origin policy tách khỏi 304 không?
21. Với blob lớn, có streaming, byte cap, checksums và temp atomic publish không?
22. OkHttp Cache/Apache caching có được cấu hình private/shared chính xác không?
23. Logs/traces/metrics có phân biệt network 304 với logical 200 không?
24. Có tests 200→304→200, Vary, tenant, eviction, CAS race, 401/503 không?
25. Có runbook cache corruption, mismatched validator và logout invalidation không?

## 32. Tài liệu chuẩn và API chính thức

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, ETag, Last-Modified, 304, 412, Range.
- [RFC 9110 §15.4.5 — 304 Not Modified](https://www.rfc-editor.org/rfc/rfc9110#section-15.4.5): 304 không có content, headers cần có.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, Vary, Age, freshness, validation.
- [RFC 9111 §4.3.4 — Freshening Stored Responses](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.4): chọn entry và cập nhật metadata sau 304.
- [RFC 9111 §4.3.5 — Freshening via HEAD](https://www.rfc-editor.org/rfc/rfc9111#section-4.3.5): HEAD metadata.
- [RFC 5861 — HTTP Cache-Control Extensions](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate, stale-if-error.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): request/response, redirects và lifecycle.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream và response body.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient.exchange, status handling, headers.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): exchangeToMono và response lifecycle.
- [OkHttp — Caching](https://square.github.io/okhttp/features/caching/): HTTP Cache, conditional requests, cacheResponse/networkResponse.
- [OkHttp — Cache class](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cache/): cache storage/lifecycle theo version.
- [Apache HttpClient 5 — CachingHttpClients](https://hc.apache.org/components/httpcomponents-client-5.1.x/5.1.4/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClients.html): HTTP caching client.
- [Apache HC5 — CacheConfig](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CacheConfig.html): shared/private và revalidation policy.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session cookies, authentication scope, logout.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): không cho cached private data vượt quyền truy cập.

Nếu triển khai bằng thư viện, cần kiểm version của JDK, Spring, OkHttp/Apache và HTTP proxy thật trước khi coi một behavior là mặc định. Code minh họa trong bài **không thay thế HTTP cache implementation tuân thủ RFC đầy đủ**.

## 33. Ghi nhớ

1. **304 Not Modified không có response body mới.** Phải dùng đúng representation cũ đã lưu.
2. **200 khác 304:** 200 có thể thay body; 304 chỉ revalidate và freshen metadata.
3. **If-None-Match ưu tiên ETag**, fallback If-Modified-Since với Last-Modified khi phù hợp.
4. **ETag là opaque validator**, strong/weak có semantics khác nhau; không tự suy là SHA-256.
5. **Cache key phải xét URI, Vary, principal/tenant và auth scope**; không cache chỉ theo path.
6. **304 có thể cập nhật Date/Age/Cache-Control/ETag/Vary**, không tự reset max-age từ thời điểm local.
7. **Mất body nhưng có 304 là lỗi/inconsistency**, cần unconditional GET có budget hoặc fail.
8. **Metadata và body phải atomic**, 304 cũ không được ghi đè 200 mới; dùng CAS/single-flight.
9. **no-store/private/no-cache/stale-if-error có ý nghĩa riêng**, không “cố cache” mọi thứ để đạt hit-rate.
10. **JDK HttpClient không tự lưu response cache**, Spring RestClient/WebClient xử lý status nếu application làm manual cache.
11. **OkHttp/Apache transparent caches có thể xử lý network 304 thành logical body/status khác**, nên xác định tầng chịu trách nhiệm.
12. **304 không phải redirect, 204 hay 412**, và không chứng minh file partial đã hoàn thành.
13. **Retry, timeout, HTTP errors và stale fallback phải theo contract**, không dùng cache cũ để né 401/403.
14. **Kiểm thử cả response selection và mạng thật**, đặc biệt 200→304→200, Vary, tenant isolation, eviction và race.
15. **Đo cache đúng đắn trước khi tối ưu hit-rate**: một hit sai danh tính nguy hiểm hơn một request 200 tốn thêm băng thông.

Một HTTP client đáng tin cậy không chỉ biết gửi `If-None-Match` và nhận `304`. Nó phải **giữ đúng body cùng validator và security scope, chỉ reuse dữ liệu đã được xác minh, cập nhật metadata theo HTTP caching rules và xử lý rõ các tình huống mất cache, concurrent requests, lỗi mạng**. Khi những điều kiện đó được kiểm thử, 304 Not Modified trở thành một cơ chế tiết kiệm băng thông an toàn thay vì nguồn gây thiếu dữ liệu hoặc rò thông tin giữa các phiên.







