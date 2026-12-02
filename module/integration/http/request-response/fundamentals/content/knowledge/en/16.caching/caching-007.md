# Phân biệt no-cache với no-store

Một API trả dữ liệu JSON. Developer muốn dữ liệu **luôn được kiểm tra lại trước khi dùng**, nhưng vẫn muốn tiết kiệm băng thông nếu nội dung không đổi. Người khác lại muốn **không một HTTP cache nào được lưu response** vì đó là thông tin nhạy cảm. Hai mục tiêu hoàn toàn khác nhau — dù trong đời thường đều có thể bị gọi nhầm là “tắt cache”.

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "catalog-v3"
Content-Type: application/json

{"version":3,"items":[]}
```

Với response này, HTTP cache **có thể lưu** body và metadata. Tuy nhiên, trước khi **dùng response đã lưu để đáp một request khác**, nó phải **revalidate thành công**. Nếu representation không đổi, một phản hồi `304 Not Modified` có thể giúp cache dùng lại body cũ mà không tải lại JSON.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accessToken":"demo-only"}
```

Với response thứ hai, một HTTP cache tuân thủ **không được lưu** response để tái sử dụng. Không có stored body hợp lệ để “kiểm tra lại rồi dùng tiếp”. `no-store` không có nghĩa backend không được lưu dữ liệu vào database, cũng không bảo đảm bytes không xuất hiện trong logs, memory hay các cơ chế lưu trữ khác.

**Thông điệp cốt lõi: `no-cache` = có thể lưu nhưng phải kiểm tra trước khi tái sử dụng; `no-store` = không được lưu vào HTTP cache.** Tên gọi dễ gây hiểu nhầm vì `no-cache` **không** có nghĩa “không lưu”.

Bài thuộc chương **Bộ nhớ đệm**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Bài tập trung vào chủ đề trực tiếp **“Phân biệt no-cache với no-store”**.

## 1. Mục tiêu học tập và từ vựng quan trọng

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **storage** (*lưu*) và **reuse** (*tái sử dụng*) HTTP response.
2. Đọc chính xác `Cache-Control: no-cache` và `Cache-Control: no-store` **trên response**, đồng thời phân biệt hai directives **trên request**.
3. Hiểu vì sao response `no-cache` vẫn có thể tạo stored entry và vì sao `ETag`/`304` giúp tránh tải lại body.
4. Phân biệt `no-cache` với `max-age=0`, `must-revalidate`, `private` và `no-store`.
5. Lựa chọn chính sách cho public JSON, user profile, account balance, login, static assets và personalized HTML.
6. Dự đoán hành vi browser/private cache, CDN/shared cache, proxy khi online, offline và revalidation thất bại.
7. Xác minh hành vi qua `curl`, Browser DevTools, Java HttpServer và Java HttpClient mà không suy cache HIT chỉ từ status `200` hoặc `304`.
8. Nhận diện nguy cơ cross-user leak, dữ liệu stale và giới hạn bảo mật thực tế của HTTP cache directives.

### 1.1. Bốn thuật ngữ không được nhầm lẫn

| Thuật ngữ | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Store** | Response này có được cache giữ lại không? | `no-store` cấm storing |
| **Select / match** | Stored response nào phù hợp request mới? | Method + URI + `Vary` |
| **Reuse** | Stored response đã chọn có được dùng ngay không? | `no-cache` buộc validation trước reuse |
| **Revalidate** | Stored representation có còn hợp lệ không? | Conditional GET + `304` |

Để reuse thành công, phải đi qua **tất cả những ràng buộc áp dụng**, không chỉ tìm ra entry cùng URL. Một response `no-cache` có thể stored nhưng **chưa reusable** cho request mới nếu chưa validation. Một response `no-store` không được tạo stored entry HTTP ngay từ đầu.

### 1.2. Mô hình ngắn: hai nhánh khác nhau

```mermaid
flowchart TD
    O["Origin trả HTTP response"] --> D{"Response Cache-Control?"}
    D -- "no-store" --> N["Không lưu vào HTTP cache"]
    D -- "no-cache" --> S["Có thể lưu status, headers, body, validator"]
    S --> R["Một GET mới đến"]
    R --> M{"Matching URI, method, Vary và scope?"}
    M -- "Không" --> F["Fetch như cache MISS"]
    M -- "Có" --> V["Bắt buộc revalidation trước reuse"]
    V --> C{"Validation result?"}
    C -- "304 phù hợp" --> U["Cập nhật metadata; dùng stored body"]
    C -- "200 mới" --> W["Dùng response mới; xét điều kiện store lại"]
    C -- "Lỗi/không thành công" --> X["Không tự dùng bản cũ trái no-cache"]
```

Sơ đồ mô tả nguyên tắc; một cache vẫn có thể từ chối storing `no-cache` vì method/status, `private`, `Authorization`, quota hoặc policy. `304` chỉ hữu ích nếu đang có **stored response matching**.

### 1.3. Bảng phân biệt trong một phút

| Khía cạnh | Response `no-cache` | Response `no-store` |
| --- | --- | --- |
| Được tạo stored entry HTTP? | **Có thể**, nếu các điều kiện khác cho phép | **Không được** |
| Có thể giữ body + ETag? | Có thể | Không được lưu để reuse |
| Có thể reuse trực tiếp ở request mới? | **Không**, trước successful validation | Không có stored body hợp lệ để reuse |
| Có thể tiết kiệm body bytes nhờ `304`? | **Có**, nếu stored body matching | Không qua stored HTTP body từ exchange này |
| Cache còn fresh theo `max-age` có đổi yêu cầu không? | Không; vẫn phải validate | Không; vẫn không được lưu |
| Browser/private HTTP cache | Có thể store, phải validate | Không store |
| CDN/shared HTTP cache | Có thể store nếu đủ eligibility, phải validate | Không store |
| Khi upstream offline | Không được tự reuse chưa validated | Không được dùng response đã bị cấm lưu |
| Có ngăn logs, screenshots, JavaScript state? | Không | **Cũng không** |
| Mục tiêu điển hình | Ưu tiên dữ liệu mới, vẫn muốn conditional reuse | Không cho HTTP caches giữ dữ liệu nhạy cảm |

**Từ khóa “được phép” rất quan trọng.** `no-cache` không buộc browser/CDN phải lưu. Tương tự, `no-store` không cấm server xử lý request hoặc trả response `200` bình thường.

## 2. `no-cache` trên response: được lưu nhưng phải revalidate

### 2.1. Cách đọc đúng một response

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, no-cache
ETag: "catalog-v7"
Content-Type: application/json; charset=utf-8

{"revision":7}
```

Một HTTP cache đủ điều kiện có thể lưu representation. Nhưng khi GET matching tiếp theo tới, `no-cache` yêu cầu **validation thành công trước khi dùng stored response**. Đây là yêu cầu **dù entry còn mới theo một freshness directive khác**.

Đường đi có thể là:

1. Lần đầu: origin gửi `200` và body.
2. Cache lưu body, metadata và `ETag: "catalog-v7"`.
3. Lần sau: cache gửi conditional request `If-None-Match: "catalog-v7"` đến upstream/origin thích hợp để validation.
4. Nếu origin xác nhận representation không đổi bằng `304` hợp lệ, cache update metadata và có thể dùng **stored body**.
5. Nếu origin trả `200` mới, cache xử lý representation mới, và phải xét lại điều kiện storing.
6. Nếu validation không thành công, **không tự trả body cũ** như thể đã validated.

### 2.2. Vì sao tên “no-cache” không có nghĩa “không được lưu”?

Trong tên `no-cache`, ý nghĩa là không được **dùng lại response đã lưu mà bỏ qua validation**, chứ không phải cấm storage. Nó cho phép một mô hình đặc biệt hữu ích:

- Thời gian mạng để gửi request validation vẫn tồn tại.
- Origin/cache upstream vẫn xử lý một conditional request.
- Nếu body chưa đổi, không phải truyền lại toàn bộ HTML/JSON/image bytes.
- Nếu body đổi, client nhận representation mới.
- Với một response rất lớn ít đổi, tiết kiệm **bandwidth** có thể đáng kể.
- Với response rất nhỏ, RTT/CPU revalidation vẫn có thể chiếm phần lớn latency.

**`no-cache` ưu tiên kiểm tra tính hiện hành hơn là tránh mọi network request**. Nó không phải cách làm browser offline-friendly mà vẫn tuân HTTP cache semantics khi upstream không thể validate.

### 2.3. `no-cache` có thể kết hợp `private`

```http
Cache-Control: private, no-cache
ETag: "profile-v13"
```

Hai directives **không mâu thuẫn**:

- `private`: shared cache không được lưu full response; browser/private cache có thể lưu nếu đủ điều kiện.
- `no-cache`: private cache đã lưu vẫn phải validate trước reuse.

Đây có thể phù hợp cho user profile **không quá nhạy cảm để cấm local HTTP storage**, nhưng cần validation khi sử dụng lại. Với password reset token, session credential, số dư nhạy cảm hoặc API chỉ cần trả kết quả mới nhất mà không muốn browser cache lưu, hãy cân nhắc `no-store`.

### 2.4. `no-cache` có thể kết hợp `public`, nhưng phải thật sự public-safe

```http
Cache-Control: public, no-cache
ETag: "news-v42"
```

Shared CDN có thể lưu nếu các điều kiện khác thỏa, nhưng **phải validate trước reuse**. Vì thế `public, no-cache` không nhất thiết làm giảm **số origin requests** mạnh như fresh HIT với `max-age` dương; nó có thể giảm **origin body bytes** khi upstream thường trả `304`.

Không dùng `public` cho dữ liệu theo user/tenant chỉ vì có `no-cache`. Một CDN lưu response theo user A rồi validation logic/cache-key sai vẫn có thể gây rò rỉ; **revalidation không phải authorization**.

### 2.5. Đừng coi `ETag` là bắt buộc để có `no-cache`

Một response `no-cache` không nhất thiết có `ETag` hoặc `Last-Modified`. Cache vẫn có thể lưu khi phù hợp, nhưng nếu không có usable validator, revalidation có thể cần **fetch full representation mới**, thường là `200`. Không được đoán rằng “GET trùng URI chắc nội dung chưa đổi”.

`ETag` giúp **validation hiệu quả**, không tự định nghĩa `max-age`, không tạo quyền shared caching và không tự chứng minh body an toàn cho người khác.

## 3. `no-store` trên response: không được lưu trong HTTP cache

### 3.1. Ngữ nghĩa lưu trữ

```http
GET /v1/account/balance HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-token-a

```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json; charset=utf-8

{"balance":"100000","currency":"VND"}
```

Một HTTP cache tuân thủ không được lưu response này, hoặc dùng nó đáp request sau. Theo semantics của response `no-store`, cache cũng không nên lưu phần request liên quan của exchange đó như cache storage.

Điều này áp dụng cho:

- Browser/private HTTP cache.
- Shared CDN/forward proxy/reverse proxy **khi đang đóng vai HTTP cache**.
- Các HTTP cache tiers ở giữa client và origin tuân thủ directive.

Không phải `no-store` yêu cầu **không được hiển thị** response; browser vẫn nhận và xử lý body theo giao thức, Java/JavaScript application vẫn có thể đọc dữ liệu đã trả về.

### 3.2. Vì sao `no-store` phù hợp với dữ liệu nhạy cảm?

Nếu response chứa access token, one-time code, personal financial balance hoặc authorization decision, giữ một stored response trong browser/CDN có thể:

- Làm lộ dữ liệu khi đổi tài khoản trên cùng browser profile.
- Tạo rủi ro shared-cache leak nếu CDN bị cấu hình sai.
- Làm client dùng lại kết quả phân quyền cũ khi quyền đã thay đổi.
- Kéo dài lifetime của response chứa secrets trên local disk.

`no-store` thu hẹp một rủi ro cụ thể: **HTTP response caching storage**. Tuy nhiên bảo mật thực tế còn cần HTTPS/TLS, authentication, authorization, CSRF/session security khi áp dụng, logging redaction, application state cleanup và storage protections.

### 3.3. `no-store` không đồng nghĩa “xóa mọi bản sao”

**Không suy ra** từ `no-store` rằng:

- Response chưa bao giờ đi vào RAM/socket buffers.
- JavaScript variable, Redux store, service worker code tùy biến hoặc application database không thể chứa dữ liệu.
- Logs, analytics, error reporting, crash dumps và backups tự động không có dữ liệu.
- Browser history, bfcache, screenshots hoặc UI snapshots chắc chắn đã bị xóa.
- HTTPS/TLS được bật, token hợp lệ hoặc API đã xác minh quyền.
- Một HTTP cache không tuân chuẩn hoặc bị compromise nhất định sẽ tôn trọng directive.
- Các stored entries từ **response cũ trước khi thay policy** đều bị xóa trên mọi thiết bị.

`no-store` là **quy tắc cho HTTP caches tuân thủ**; không phải remote deletion API, encryption guarantee hoặc chính sách data retention của toàn bộ hệ thống.

### 3.4. ETag có mặt không làm `no-store` cacheable

```http
HTTP/1.1 200 OK
Cache-Control: no-store
ETag: "balance-v5"
Content-Type: application/json

{"balance":"demo"}
```

Dù có ETag, một HTTP cache vẫn không được lưu response này làm stored entry để lần sau reuse. ETag là **validator**, không có quyền override `no-store`.

Application có thể tự gửi conditional request theo các điều kiện phù hợp của API, nhưng nếu không có body đã lưu hợp lệ trong HTTP cache thì `304` **không tự tạo lại JSON**. Khi muốn bảo đảm client luôn nhận full body, cần thiết kế request/conditional handling rõ thay vì tự phát một `If-None-Match` ngẫu nhiên.

### 3.5. Không nên kết hợp `no-store` với directives đối nghịch

```http
Cache-Control: public, max-age=3600, no-store
```

`no-store` vẫn cấm storage. `public` và `max-age` không làm hợp lệ một cached entry bị cấm. Header này **mâu thuẫn về ý định**, dễ khiến developers/caches triển khai sai; nên sửa server để phát policy không mơ hồ.

Nếu dữ liệu không được lưu, thường chỉ cần policy rõ:

```http
Cache-Control: no-store
```

Có thể thêm các security headers khác theo nhu cầu ứng dụng, nhưng không cần thêm một TTL dài “cho chắc” vào cùng response.

## 4. Trong request: `no-cache` và `no-store` là chỉ thị từ client

Cùng một tên directive có thể xuất hiện **trong request** hoặc **trong response**, nhưng không được đọc hai chiều như nhau. Request header thể hiện yêu cầu của client **đối với các HTTP caches xử lý exchange đó**; response header là chính sách về response do source tạo.

### 4.1. Request `Cache-Control: no-cache`

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
Accept: application/json

```

Request `no-cache` yêu cầu cache **không dùng một stored response để đáp request này nếu chưa revalidate thành công**. Nếu cache có một body fresh với `max-age=600`, nó cũng phải tôn trọng yêu cầu revalidation này.

**Không có nghĩa:**

- Xóa stored entries đang có.
- Cấm store response mới của exchange nếu các conditions khác cho phép.
- Origin bắt buộc phát response `Cache-Control: no-cache`.
- Bắt buộc luôn tải lại **toàn bộ** body.
- Bắt buộc mọi request sau của người dùng khác cũng phải revalidate.

Cơ chế này hữu ích khi client muốn refresh dữ liệu mà vẫn để caching layers có thể dùng conditional validation.

### 4.2. Request `Cache-Control: no-store`

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

Request `no-store` yêu cầu caches **không lưu bất kỳ phần nào của request và response của exchange này** theo semantics HTTP. Nhưng phải phân biệt:

- Nó không sửa `Cache-Control` trong response do origin phát.
- Nó không phải lệnh purge existing stored entries của cùng URI.
- Nó không tuyên bố resource từ nay chỉ phục vụ private users.
- Nó không tự ngăn một application riêng ghi data vào logs/DB.
- Nó không phải biện pháp duy nhất bảo đảm quyền riêng tư trên mạng.

Response origin hoàn toàn có thể vẫn là:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120

{"catalog":"demo"}
```

Điều quan trọng là **cache xử lý request** phải tôn trọng request no-store đối với exchange đó, không phải origin bắt buộc đổi header.

### 4.3. Bốn trường hợp request/response

| Request Cache-Control | Response Cache-Control | Một HTTP cache tuân thủ nên hiểu |
| --- | --- | --- |
| Không có | `no-cache` | Có thể store response, nhưng lần muốn reuse phải validate |
| Không có | `no-store` | Không được store response này |
| `no-cache` | `public, max-age=600` | Request này không thể được đáp từ stored response **chưa validated**; response mới có thể được lưu nếu đủ điều kiện |
| `no-store` | `public, max-age=600` | Không lưu request/response **của exchange này**, dù response policy nói public |
| `no-cache` | `no-cache` | Có thể store nếu đủ điều kiện, reuse cần successful validation |
| `no-store` | `no-store` | Không được store exchange/response |
| `no-cache` | `no-store` | Request bắt validation nếu định dùng stored response; response này không được lưu |
| `no-store` | `no-cache` | Không lưu exchange này; response `no-cache` không làm mất ràng buộc của request |

**Chú ý:** Cache thực còn phải xét method, status, `Authorization`, URI/`Vary`, storage scope, response freshness và các constraints khác. Bảng tập trung vào ý nghĩa khác nhau của hai directives.

### 4.4. Hai bên ai có quyền ra chỉ thị?

- **Client** gửi `Cache-Control` trong request để ảnh hưởng cách một cache xử lý request đó.
- **Origin/response source** phát `Cache-Control` trong response để quyết định những cách storing và reuse được phép cho response.
- **CDN/proxy** phải tôn trọng HTTP caching rules; nếu có vendor override, cần xét tính tương thích và an toàn.
- **Server application** không nên dựa vào client request `no-store` thay cho response `no-store` nếu muốn tất cả clients/caches đều không lưu tài nguyên nhạy cảm.

Một malicious client không thể làm response private thành public bằng cách gửi:

```http
Cache-Control: public
```

trên request. `public` có ngữ nghĩa response directive; server và cache không nên xem một request-supplied header như phân loại dữ liệu có thẩm quyền.

## 5. Revalidation: cơ chế khiến `no-cache` hữu ích

### 5.1. Dòng thời gian khi content không đổi

Giả sử origin trả body JSON 200 KB cùng ETag, response `no-cache`:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v8"
Content-Type: application/json

...200 KB JSON...
```

Cache có thể lưu body. Request matching tiếp theo đến:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v8"

```

Nếu representation vẫn tương đương theo điều kiện:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v8"
Date: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, no-cache

```

`304` **không mang response content mới**. Cache update metadata theo HTTP rules, rồi có thể dùng **body 200 KB đã lưu** để đáp request cần representation. Ở lần sử dụng tiếp theo, do `no-cache` vẫn áp dụng, nó sẽ lại phải revalidate trước reuse.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as HTTP cache
    participant O as Origin
    B->>C: GET /catalog
    C->>O: MISS: GET /catalog
    O-->>C: 200 + no-cache + ETag v8 + body
    C-->>B: 200 + body
    Note over C: Có thể giữ body + ETag
    B->>C: GET /catalog lần sau
    C->>O: GET + If-None-Match v8
    O-->>C: 304 Not Modified
    Note over C: Validation thành công
    C-->>B: 200 + stored body phù hợp
```

Sơ đồ có một cache trung gian và browser chưa có stored body riêng trong lần hai; status downstream có thể khác trong kiến trúc thực. Nếu browser tự giữ cached body, nó cũng có thể trực tiếp nhận `304` và dùng body local.

### 5.2. Nếu origin đã cập nhật representation

Stored body và ETag cũ:

```text
body: {"revision":8}
ETag: "catalog-v8"
```

Origin đổi nội dung sang revision 9. Conditional GET với ETag v8 sẽ không được xác nhận là “not modified”; origin có thể trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v9"
Content-Type: application/json

{"revision":9}
```

Cache phải **xét điều kiện lưu đối với response mới**, thay/cập nhật stored response phù hợp theo implementation, không tiếp tục dùng body v8 chỉ vì cùng URI.

### 5.3. `ETag` không phải TTL hoặc cache key

`ETag` mô tả một **representation validator**; nó không đặt freshness lifetime và không thay thế primary cache key. Muốn chọn stored response còn cần method/target URI và những request headers nằm trong `Vary`.

Ví dụ origin có:

```http
Vary: Accept-Language
ETag: "catalog-vi-v8"
Content-Language: vi
```

Một request `Accept-Language: en` cần representation en thích hợp. Không được dùng ETag của variant vi để coi en chắc chắn unchanged. Nếu server biến đổi gzip/br/identity, việc quản lý validators cho coded representations cũng cần đúng semantics.

### 5.4. Weak và strong ETags

Hai cách viết:

```http
ETag: "product-v5"
ETag: W/"product-v5"
```

Dòng đầu minh họa strong ETag, dòng sau weak ETag; **chúng là hai response examples riêng, không phải bảo server đồng thời phát hai trường ETag**.

Trong HTTP conditional GET/HEAD, `If-None-Match` sử dụng weak comparison theo quy tắc. Những tình huống yêu cầu byte-identity mạnh hơn, ví dụ `If-Range` với partial content, cần thận trọng khi dùng weak validator. Không tự dùng `W/"..."` để kết luận mọi byte streams giống hệt nhau.

### 5.5. `Last-Modified` và `If-Modified-Since`

Nếu không có ETag, origin có thể phát:

```http
Last-Modified: Sun, 29 Nov 2026 08:30:00 GMT
Cache-Control: public, no-cache
```

Cache có thể gửi:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:30:00 GMT

```

Nếu server đánh giá representation chưa đổi, nó có thể trả `304`. Nhưng `Last-Modified` thường có precision thời gian theo giây, có thể không phân biệt tốt thay đổi nhanh; server phải duy trì validator nhất quán với dữ liệu.

Nếu request chứa cả `If-None-Match` và `If-Modified-Since`, **HTTP định nghĩa thứ tự ưu tiên**; server không tự kết hợp hai điều kiện tùy hứng.

### 5.6. Một `304` không tự có JSON để client parse

Bạn có thể chạy:

```bash
curl -i -H 'If-None-Match: "catalog-v8"' \
  https://example.com/v1/catalog
```

`example.com/v1/catalog` là URI minh họa, không cam kết endpoint này tồn tại. Nếu nhận `304`, `curl` **không tự có body cũ** từ một persistent HTTP response cache. Cần một cache/client application đã lưu body hợp lệ mới tái dựng representation.

**Không gọi `response.body()` của `304` rồi parse JSON**. Với status 304, body không phải một JSON document rỗng mới; nó không có response content.

### 5.7. Validation thất bại và stale body

Nếu cache giữ response `no-cache` và origin không kết nối được, **không được dùng body chưa validated làm response bình thường chỉ vì nó vẫn nằm trên disk**. Đó là lý do `no-cache` phù hợp với nhu cầu ưu tiên tính hiện hành nhưng **có thể giảm khả năng hoạt động offline** nếu ứng dụng không có contract ngoài HTTP cache.

Nếu sản phẩm muốn hiển thị “Bản đã xem gần đây — offline”, có thể thiết kế application/offline storage riêng với thông báo rõ về độ cũ, nhưng **không được gọi đó là reuse `no-cache` hợp lệ trong HTTP cache**.

## 6. Freshness directives: `max-age=0` không phải từ đồng nghĩa

### 6.1. Response `max-age=0`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=0
ETag: "catalog-v8"

{"revision":8}
```

`max-age=0` đặt **freshness lifetime bằng 0 giây**. Cache vẫn có thể lưu response; do current age ở lần dùng lại thường không nhỏ hơn 0, entry thường stale và cần validation/fetch theo conditions. Nhưng về mặt semantics nó **không giống hoàn toàn `no-cache`**:

- `max-age=0` là **điều kiện về tuổi/freshness**, không phải lệnh validation độc lập bất kể tuổi.
- `no-cache` là **yêu cầu validation trước reuse**, kể cả một response có freshness khác trông vẫn còn hạn.
- Các tình huống stale allowances và những request directives khác có semantics riêng.
- Không dùng `max-age=0` làm cách tuyệt đối thay `no-cache` mà không xét hệ thống cần hành vi gì.

### 6.2. Response `no-cache, max-age=600`

```http
Cache-Control: public, no-cache, max-age=600
```

Có freshness metadata 600 giây, nhưng `no-cache` **vẫn buộc successful validation trước khi reuse**. Không có xung đột cú pháp bắt buộc, nhưng nếu ý định “phục vụ ngay 10 phút không hỏi origin” thì cấu hình này **không đạt mục tiêu**.

### 6.3. Response `no-store, max-age=600`

```http
Cache-Control: no-store, max-age=600
```

`no-store` **vẫn cấm lưu**, nên freshness lifetime ở đây không thể hợp thức hóa HTTP cache storage. Đó là một cấu hình dễ gây hiểu nhầm và nên sửa.

### 6.4. Response `private, no-cache` so với `private, max-age=0`

| Response policy | Browser/private có thể store? | Lúc muốn reuse |
| --- | --- | --- |
| `private, no-cache` | Có thể | Validation thành công **bắt buộc** |
| `private, max-age=0` | Có thể | Thường stale ngay; xét validation/fetch và stale policies theo rules |
| `private, max-age=60` | Có thể | Có thể fresh HIT theo current age/conditions |
| `no-store` | Không | Không có stored response hợp lệ |

Trong cả ba dòng `private`, **shared cache không được lưu full response**. Với `no-store`, cả private lẫn shared HTTP caches đều không được lưu.

### 6.5. `must-revalidate` giải quyết trạng thái *stale*, không phải storage

```http
Cache-Control: public, max-age=60, must-revalidate
```

Entry có thể fresh trong freshness lifetime và reuse nếu các điều kiện khác thỏa. Khi stale, `must-revalidate` **cấm dùng body chưa successful validation**, ngay cả khi origin lỗi. Nó không tự buộc validation khi entry **còn fresh**, khác với `no-cache`.

Đừng thay `private` bằng `must-revalidate`: một directive điều khiển **phạm vi storage**, directive còn lại điều khiển **reuse khi stale**.

### 6.6. `Expires` và heuristic freshness

Một response có thể có:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Nếu applicable và không có freshness directive ưu tiên, `Expires` có thể tạo freshness lifetime khoảng 120 giây. `max-age` có độ ưu tiên tương ứng cao hơn `Expires`, `s-maxage` ưu tiên cho shared cache. Nhưng `no-cache` **vẫn buộc validation trước reuse**; `no-store` **vẫn cấm storage**.

Heuristic freshness chỉ được tính trong điều kiện HTTP cho phép; **không có công thức mặc định “mọi 200 đều fresh một giờ”** để override cache directives.

## 7. Browser/private cache và CDN/shared cache khác nhau thế nào?

### 7.1. Hai nơi lưu, cùng semantics `no-cache`/`no-store`

```mermaid
flowchart LR
    B["Browser / private HTTP cache"] --> E["CDN / shared HTTP cache"]
    E --> O["Origin server"]
    O --> D[("Data source")]
    B -. "Local body chỉ khi được phép store" .-> B
    E -. "Shared body chỉ khi được phép store" .-> E
```

| Response policy | Browser/private cache | CDN/shared cache |
| --- | --- | --- |
| `public, max-age=120` | Có thể store và fresh HIT khi hợp lệ | Có thể store và fresh HIT khi hợp lệ |
| `private, max-age=120` | Có thể store và fresh HIT | **Không được lưu full private response** |
| `public, no-cache` | Có thể store; phải validate trước reuse | Có thể store nếu đủ điều kiện; phải validate trước reuse |
| `private, no-cache` | Có thể store; phải validate trước reuse | **Không được lưu full response** |
| `no-store` | **Không store** | **Không store** |
| `public, max-age=30, s-maxage=300` | Freshness theo `max-age` | Freshness theo `s-maxage` |

Trong dòng `private, no-cache`, hai directives bổ sung cho nhau: một điều chỉnh **loại cache được lưu**, một điều chỉnh **việc reuse**. Không bao giờ suy từ tên `private` rằng browser được bảo đảm xóa data khi user logout.

### 7.2. `no-cache` vẫn có thể tạo upstream network traffic

Một CDN lưu `public, no-cache` có thể nhận yêu cầu từ 1000 users. Mỗi lần muốn reuse, nó phải làm validation phù hợp. Vì vậy:

- Có thể tiết kiệm **representation body bytes** khi upstream trả `304`.
- Vẫn có thể tiêu tốn upstream request/RTT và validator evaluation.
- Cache có thể triển khai request collapsing/coalescing theo điều kiện để tránh nhiều validations đồng thời.
- Hiệu năng không giống `public, max-age=300`, nơi fresh shared HIT có thể tránh hẳn origin exchange.

Đặt `no-cache` cho public asset rất lớn ít thay đổi **không tự vô lý**, nhưng hãy đo tỷ lệ `304`/bytes saved và RTT so với một freshness window ngắn có chấp nhận được không.

### 7.3. `no-store` có thể tăng chi phí network/origin

Nếu API `GET /me` mang `no-store`, mỗi lần browser thực sự tạo một HTTP GET, HTTP caches không được trả lại stored response của chính endpoint đó. CDN vẫn có thể là reverse proxy/router và HTTP connection pooling, nhưng **không có shared response HIT hợp lệ** từ những exchanges `no-store`.

Tuy nhiên, điều này **không buộc backend phải query database từng lần**; origin có thể có application cache được kiểm soát access rights. HTTP response caching và backend data caching là hai lớp riêng.

### 7.4. Sự khác nhau khi browser đã có body

Hai trường hợp `no-cache`:

- **Browser có stored body:** có thể gửi conditional request, nhận `304` và render stored body.
- **Browser không có stored body, nhưng CDN có stored body:** CDN cần revalidate theo `no-cache` response, rồi nếu thành công có thể trả `200` với cached body cho browser.
  
Hai trường hợp `no-store`:

- Browser/CDN tuân chuẩn không có HTTP stored body từ response `no-store` để reuse.
- Origin vẫn có thể trả body mới `200` qua mọi request cần thiết, và browser đọc/render như bình thường.

### 7.5. `Age` và `Date` vẫn quan trọng

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Cache-Control: public, no-cache, max-age=600
```

Mặc dù tuổi response ~90 giây **nhỏ hơn** freshness lifetime 600 giây, `no-cache` vẫn buộc validation trước reuse. `Age` là tuổi tính bằng **giây**, không phải độ trễ của request.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: no-store
```

Có `Date` vẫn không cho cache quyền store. `Date` là HTTP metadata, **không phải cache permission**.

## 8. Browser reload, offline, service worker và bfcache

### 8.1. Reload thường có thể gửi request `no-cache`

Khi người dùng bấm Reload, browser có thể gửi:

```http
GET /catalog HTTP/1.1
Host: example.com
Cache-Control: no-cache

```

hoặc các request directives/conditional headers khác tùy browser, phiên bản, cách reload và cache state. **Không nên tuyên bố mọi browser luôn gửi y hệt một bộ headers**.

Nếu response gốc là `Cache-Control: max-age=3600` mà browser gửi request `no-cache`, cache phải xét request directive và validation; nó không thể nói “vẫn còn TTL nên trả ngay không kiểm tra”.

### 8.2. Hard reload và Disable cache

Browser DevTools có các chế độ như “Disable cache”, hard reload hoặc empty cache and hard reload. Hành vi có thể bỏ qua hoặc xóa local HTTP cache, khác với `Cache-Control` response. Không dùng một lần hard reload để kết luận response `public`/`no-cache` không bao giờ được cache.

**Khi muốn quan sát HTTP cache tự nhiên, tắt tùy chọn Disable cache** và ghi request headers thực, status, transferred size và origin/cache telemetry.

### 8.3. Offline không làm `no-cache` thành `max-stale`

Một HTTP cache giữ body `no-cache` nhưng không liên lạc được nơi cần validation **không được tự dùng body chưa validated** chỉ vì browser đang offline. Với response `no-store`, HTTP cache còn **không được giữ body** ngay từ đầu.

Nếu ứng dụng muốn có UX offline-first:

- Dùng một feature/application storage độc lập theo contract rõ ràng.
- Thể hiện trạng thái “Dữ liệu lần cuối lưu” và timestamp, tránh gọi là dữ liệu mới nhất.
- Không phục vụ quyền truy cập, xác thực hoặc số dư nhạy cảm từ local stale copy nếu không có mô hình an toàn.
- Xem sự tương tác của service worker Cache API với HTTP caching và data-protection policy.
- Không giả định extension stale cho phép bỏ qua `no-cache`/`no-store`.

### 8.4. Bfcache không phải HTTP response cache

**Back/forward cache** (bfcache) có thể giữ trạng thái trang để khôi phục khi điều hướng Back/Forward. Đây **không đồng nghĩa** browser HTTP cache stored response theo `Cache-Control`. Nếu UI hiển thị một form/profile cũ khi bấm Back, nguồn có thể là bfcache, SPA state hoặc một mechanism khác, không nhất thiết do `no-cache` bị vi phạm.

`Cache-Control: no-store` có thể ảnh hưởng một số browser bfcache eligibility theo browser/version và chính sách hiện hành, nhưng **không cam kết phổ quát** rằng mọi trang sẽ không bao giờ được khôi phục hoặc mọi dữ liệu app đã bị xóa.

### 8.5. Service worker Cache API là một cơ chế khác

Một service worker có thể triển khai offline caching thông qua APIs dành cho ứng dụng. Đừng nhầm **service worker Cache API** với HTTP cache tự động. Chính code service worker và chính sách data retention/authorization của app phải được kiểm thử; không dựa vào `no-store` như một lệnh duy nhất kiểm soát mọi storage mà code tùy biến có thể tạo.

Nếu response là sensitive, thiết kế client cần **tránh cố ý persisting** dữ liệu và dọn state theo session. Chỉ dẫn HTTP là một phần của chính sách, không thay security review.

## 9. Chọn directive theo nghiệp vụ: mục đích mới quyết định

### 9.1. Bảng quyết định

| Dữ liệu/tình huống | Policy tham khảo | Vì sao |
| --- | --- | --- |
| Public JS/CSS có hash URL, bytes không đổi | `public, max-age=31536000, immutable` | Fresh HIT nhanh, đổi URL khi version đổi |
| Public catalog cần cập nhật mỗi lượt đọc | `public, no-cache` + ETag | Cho phép stored body nhưng buộc validation |
| Public article có thể cũ 60 giây | `public, max-age=60` + ETag | Cho fresh HIT trong TTL, revalidate khi stale |
| Profile ít nhạy cảm nhưng cần cập nhật mỗi lần | `private, no-cache` + ETag | Browser có thể store, CDN không, reuse phải validate |
| Profile ít nhạy cảm cho local TTL ngắn | `private, max-age=30` | Browser fresh HIT khi matching, cần logout handling |
| Profile nhạy cảm, balance, one-time token | `no-store` | Không cho HTTP caches giữ response |
| Login/logout và kết quả mang session token | `no-store` | Tránh stored response thuộc phiên xác thực |
| Public status page luôn cần đối chiếu mới | `public, no-cache` + validator phù hợp | Validation request vẫn cần upstream |
| Report download chỉ được phép trong một user | `private` hoặc `no-store` tùy độ nhạy | Không shared-cache full user response |
| API POST mutation | Thiết kế method/idempotency riêng | `no-cache` không chống retry tạo side effect trùng |

**Đây là ví dụ lựa chọn, không phải bắt buộc mọi sản phẩm dùng đúng directive.** Business tolerance, quyền riêng tư, storage scope, validator reliability, browser behavior và cache vendor config quyết định chính sách cuối cùng.

### 9.2. Khi `no-cache` là lựa chọn phù hợp

Dùng `no-cache` khi:

1. Nội dung **được phép lưu** ở một hoặc nhiều HTTP caches.
2. Người dùng cần **validation trước khi dùng bản cũ**.
3. Có validator đáng tin, ví dụ `ETag` thay khi representation thay.
4. Độ trễ một conditional request có thể chấp nhận.
5. Muốn tiết kiệm representation bytes khi origin trả `304`.
6. Không cần cấm disk storage theo yêu cầu bảo mật/tuân thủ.

Ví dụ danh mục công khai có thể ít đổi nhưng user muốn biết khi có update. Nếu dữ liệu bắt buộc fresh đúng thời gian giao dịch, HTTP conditional validation cũng có thể chưa đủ nếu origin đọc application cache đã cũ; vẫn cần business consistency design.

### 9.3. Khi `no-store` là lựa chọn phù hợp

Dùng `no-store` khi:

1. Response chứa token/secrets, dữ liệu tài chính nhạy cảm hoặc thông tin theo user mà **không nên giữ trong HTTP cache**.
2. Rủi ro local/shared storage lớn hơn lợi ích caching.
3. Các kết quả gắn với authentication/session cần tránh lưu trữ qua HTTP caches.
4. UX có thể chấp nhận việc request mới cần response mới qua network.
5. Đã có security controls ngoài HTTP cache cho logs, state, database và network.

**`no-store` không phải một cơ chế strong consistency toàn hệ thống**: nếu origin trả dữ liệu cũ từ Redis hoặc replica chậm, response mới vẫn có thể stale về nghiệp vụ.

### 9.4. Cân nhắc `private` trước khi dùng `no-cache`

Nếu user profile được phép private-cache nhưng không shared-cache, hãy phát **`private`** để ràng buộc loại cache. Chỉ dùng `no-cache` riêng lẻ **không ngăn shared cache lưu** khi các điều kiện khác cho phép; một response `no-cache` vẫn có thể được CDN lưu. Đây là lỗi thiết kế thường gặp.

```http
Cache-Control: private, no-cache
ETag: "profile-user-a-v8"
```

Không nên ghi raw PII, session token hoặc bí mật vào ETag/logs. ETag nên ổn định theo representation/version và phù hợp cách origin quản lý dữ liệu.

### 9.5. `no-store` không cần ETag để có “đảm bảo hơn”

```http
Cache-Control: no-store
ETag: "token-result-v1"
```

ETag không làm `no-store` an toàn hơn. Nó cũng không tự giải quyết data confidentiality, và đôi khi có thể tiết lộ metadata liên quan version/state nếu thiết kế kém. Với sensitive APIs, hãy quyết định rõ response có cần conditional semantics thực sự không, thay vì phát validator theo thói quen.

## 10. `Authorization`, Cookie và bảo mật shared caching

### 10.1. Authenticated requests có ràng buộc shared caching riêng

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

```

Một shared HTTP cache chịu giới hạn khi xử lý responses cho requests chứa `Authorization`. Một số response directives như `public`, `s-maxage` và `must-revalidate` có thể cho phép shared caching trong các điều kiện được HTTP quy định. **Không lấy chúng làm bằng chứng user data an toàn để chia sẻ**.

Cấu hình nguy hiểm:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache, s-maxage=300
Content-Type: application/json

{"user":"A"}
```

`no-cache` **không làm việc shared store trở nên an toàn**. Cache vẫn có thể lưu response được cho phép, và nếu selection/auth logic sai, nó có thể validation hoặc trả nhầm identity. Với user-specific content, ưu tiên `private, no-cache` hoặc `no-store` theo độ nhạy.

### 10.2. Cookie và Set-Cookie không tạo `no-store` ngầm định

Request:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Response:

```http
HTTP/1.1 200 OK
Set-Cookie: session=demo-a; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, no-cache

<html>Welcome user A</html>
```

Đây là **rủi ro** nếu body và session header thực sự theo user mà shared cache được phép lưu. Theo HTTP, chỉ riêng `Cookie` request hoặc `Set-Cookie` response **không tạo một lệnh cấm cache phổ quát**. Nhiều CDN vendors có defaults bypass, nhưng không nên dựa vào đó thay chính sách tại origin.

Với nội dung session-specific:

- `Cache-Control: private, no-cache` khi private storage được phép.
- `Cache-Control: no-store` khi không muốn HTTP caches lưu.
- Không phát `public` chỉ để giảm origin traffic.
- Kiểm tra logout, user switch, browser profile sharing và client-side state.

### 10.3. `Vary: Cookie` không thay thế access control

`Vary: Cookie` hoặc `Vary: Authorization` có thể giúp **secondary matching** trong những caches được phép lưu, nhưng:

- Không tự kiểm tra credential có hợp lệ.
- Không tự giới hạn response chỉ được gửi cho người đã xác thực.
- Không sửa lỗi application auth/tenant isolation.
- Không khiến `private` được shared-cache.
- Có thể gây rất nhiều variants và tạo rủi ro logs/keys chứa credentials.

**Nếu không có thiết kế phân quyền/cache-key end-to-end được chứng minh an toàn, đừng dùng shared HTTP cache cho personalized response.**

### 10.4. Cross-user leakage qua cached 304 cũng cần xét

Giả sử CDN lưu body user A dưới URI `/me` và một client khác gửi conditional request. Nếu implementation chọn stored response/validator không dựa trên đúng authentication scope, nó có thể gửi `304` hoặc body sai cho B.

**Revalidation không phải authorization.** Origin và cache phải thực hiện HTTP conditional logic trên đúng **selected representation của người gọi hiện tại**. Nếu không chứng minh được isolation, không shared-cache resource theo user. Security tests phải dùng **ít nhất hai identities/tenants**, không chỉ GET thành công một account.

### 10.5. Bảo mật của `no-store` có giới hạn

Một response `no-store` có thể vẫn:

- Đi qua proxy trên đường truyền như traffic **không cache**, theo đường đi hợp lệ.
- Được ghi vào logs ứng dụng nếu logging thiếu redaction.
- Bị lưu vào Redis/application store độc lập nếu code thiết kế như vậy.
- Bị client cố ý screenshot/copy/export.
- Bị lộ do authorization failure ở origin.

Muốn bảo vệ dữ liệu, kết hợp **authentication, authorization, TLS, cookie/session security, data minimization, log redaction, client state hygiene** với HTTP caching policy.

## 11. Method, status, redirects và HTTP/1.1–HTTP/3 vẫn phải đúng

### 11.1. GET là trường hợp thường gặp, không phải mọi HTTP method

| Method | Liên hệ với `no-cache`/`no-store` |
| --- | --- |
| **GET** | Dễ quan sát storing/revalidation với ETag/304 |
| **HEAD** | Response không có content; metadata có thể liên quan cached GET theo rules |
| **POST** | Caching chỉ có ở những điều kiện đặc biệt; `no-cache` không thay thế idempotency |
| **PUT/DELETE** | Unsafe methods; cache phải xét invalidation khi có response phù hợp; không dùng cached GET body thay mutation |
| **PATCH** | Update semantics; một response `no-cache` không làm PATCH trở thành GET |
| **OPTIONS** | Semantics riêng; không coi mọi status 200 từ OPTIONS là GET representation |

Request method cùng URL **không tự là cùng operation**. Nếu client gửi `POST /payments` rồi timeout, `no-cache` không ngăn side effect thanh toán bị thực hiện lặp lại. Cần **idempotency key** hoặc transaction/retry contract riêng trong application layer.

### 11.2. Cache không chỉ xử lý status 200

Một số HTTP status khác cũng có semantics caching trong các điều kiện phù hợp:

| HTTP status | Liên quan tới bài |
| --- | --- |
| `200 OK` | Có thể store nếu đủ điều kiện, `no-cache` phải validate trước reuse |
| `204 No Content` | Không có body để parse; caching semantics xét riêng |
| `206 Partial Content` | Partial caching/reassembly chịu quy tắc strict validators/ranges |
| `301`/`308` | Redirect response có thể cache; `no-cache` buộc validation trước reuse |
| `304 Not Modified` | Không chứa content; giúp cập nhật stored response matching |
| `404 Not Found` | Có thể negative-cache; `no-store` ngăn lưu lỗi nhạy cảm |
| `401`/`403` | Error bodies có thể chứa thông tin liên quan quyền; không public-cache tùy tiện |
| `5xx` | Xử lý lỗi/stale reuse theo directives, không coi origin lỗi là quyền bỏ qua `no-cache` |

`1xx` informational như `100 Continue`/`103 Early Hints` không phải final representation để stored/reuse như một `200` sau đó.

### 11.3. `Pragma: no-cache` là tương thích lịch sử, không là `no-store`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Pragma: no-cache

```

`Pragma: no-cache` là cơ chế lịch sử cho **requests** HTTP/1.0; hiện nay ưu tiên `Cache-Control: no-cache` trong HTTP/1.1+ để diễn đạt request muốn validation. Đừng nhầm:

- Request `Pragma: no-cache` với response `Cache-Control: no-store`.
- Response `Pragma: no-cache` với một policy được định nghĩa thay thế đầy đủ cho response `Cache-Control`.
- `Expires: 0` với một cách viết chuẩn và hoàn toàn tương đương `no-store`.

Đối với API hiện đại, **phát response `Cache-Control` rõ ràng**. Nếu cần tương thích hệ thống legacy, kiểm tra thật browser/proxy cần hỗ trợ gì, không rải nhiều headers mâu thuẫn tùy tiện.

### 11.4. HTTP/2 và HTTP/3 không đổi nghĩa directives

HTTP/1.1 dùng request/status lines dạng text. HTTP/2 biểu diễn thông điệp qua HEADERS/DATA với pseudo-fields như `:method`/`:status`. HTTP/3 dùng QUIC streams và QPACK. **`Cache-Control: no-cache` và `no-store` vẫn mang cùng HTTP semantics**.

HTTP/2 HPACK và HTTP/3 QPACK là nén **header blocks** trên wire; không có nghĩa browser/CDN đã cache response body. HTTP/3 connection reuse không tự cho phép shared-cache một response `no-store`.

### 11.5. Redirect tạo request mới

Origin có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/new-path
Cache-Control: no-cache

```

Một cache có thể lưu redirect response theo điều kiện, nhưng **phải validate trước khi reuse**. Client sau đó follow `Location` bằng **request mới** với target URI và caching policy riêng. Nếu redirect response thay thành `no-store`, cache tuân thủ không được lưu redirect đó.

Cached redirects có thể làm users tiếp tục đến destination cũ sau khi deploy, nên TTL/validator/invalidation phải được xem như các resources khác.

### 11.6. `no-cache` không bảo đảm đúng nếu origin validator sai

Nếu origin thay JSON nhưng không đổi ETag (hoặc xử lý `If-None-Match` sai) và trả `304` dù body khác, cache có thể tiếp tục dùng representation cũ. **Validation semantics chỉ chính xác khi origin thực hiện đúng**.

Với strong ETag, representation content coding và các selected variants phải nhất quán. Không nên tái sử dụng một strong validator cho hai byte representations khác nhau mà không xét content coding semantics.

## 12. Quan sát bằng curl và DevTools, không nhầm policy với cache HIT

### 12.1. Đọc response headers

**Linux/macOS:**

```bash
# GET: xem cả response headers và body.
curl -i https://example.com/

# HEAD thật, không phải GET không hiển thị body.
curl -I https://example.com/

# Đo thời gian và bytes (không đo tuổi response).
curl -sS -o /dev/null \
  -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`example.com` dùng minh họa, không cam kết có `no-cache` hay `no-store` trong response. Muốn kết quả xác định, dùng localhost lab ở phần sau hoặc endpoint được phép kiểm thử.

**`-I` gửi HEAD**, nên không lấy response HEAD làm bằng chứng chắc chắn về GET cache HIT.

### 12.2. Gửi request no-cache

```bash
curl -i -H 'Cache-Control: no-cache' https://example.com/
```

Nếu cache có stored entry, nó phải xử lý request `no-cache` bằng validation trước reuse. Origin **không bị bắt buộc** trả `Cache-Control: no-cache` trong response. Nếu không có caching intermediary, request vẫn tới origin như một GET thường.

### 12.3. Gửi request no-store

```bash
curl -i -H 'Cache-Control: no-store' https://example.com/
```

Directive yêu cầu caches không lưu **exchange hiện tại**, không purge các entries từ trước. Response có thể vẫn hiển thị `public` nếu origin đã phát như vậy; đó là hai phía khác nhau. Không tự kết luận CDN đã vi phạm nếu không thấy response header đổi.

### 12.4. Gửi conditional GET không đồng nghĩa curl có HTTP cache

```bash
curl -i -H 'If-None-Match: "catalog-v3"' \
  https://example.com/catalog
```

Server có thể trả `304` nếu có resource và ETag matching. Nhưng `curl` thông thường **không tự giữ một persistent HTTP response cache giữa các lần gọi độc lập**. Việc gửi ETag thủ công không chứng minh client đã từng lưu JSON, không chứng minh CDN HIT và không cho bạn full body từ `304`.

### 12.5. Đọc bốn nhóm headers

| Header/quan sát | Điều cho biết | Không thể suy ra |
| --- | --- | --- |
| `Cache-Control: no-cache` trên response | Có thể store, phải validate trước reuse | Không có bản sao trong browser/CDN |
| `Cache-Control: no-store` trên response | HTTP cache không được store | Không có logs, JS state hoặc bfcache |
| `Cache-Control` trên request | Yêu cầu của client đối với caches | Origin response header chắc chắn đổi |
| `ETag` / `Last-Modified` | Validators | Cache có stored body hoặc HTTP cache HIT |
| `If-None-Match` / `If-Modified-Since` | Conditional request | Client có persistent response cache |
| `304 Not Modified` | Validation response không có content | Tất cả hops đều nhận `304` |
| `Age` | Tuổi ước lượng của response (giây) | Latency, DB duration hoặc HIT tuyệt đối |
| `Date` | Thời gian metadata response | Dữ liệu database mới nhất |
| `Vary` | Request fields dùng chọn stored variants | Response an toàn cho mọi user |
| `Cache-Status` (nếu có) | Cache hop có thể báo forward/hit/TTL | Mọi caches hỗ trợ/ghi giống nhau |
| Vendor `X-Cache` hoặc tương đương | Implementation-specific cache diagnostic | Một tiêu chuẩn chung mọi sản phẩm |
| Browser “from memory/disk cache” | Local browser HTTP cache đã dùng | CDN cũng có HIT trong cùng request |

### 12.6. Browser DevTools: quan sát khác nhau trên hai endpoints

Một quy trình:

1. Dùng hai endpoints public thử nghiệm: một phát `no-cache` + ETag, một phát `no-store`.
2. Mở DevTools → Network, **tắt Disable cache** để browser có thể dùng caching bình thường.
3. Load endpoint `no-cache` lần đầu; ghi response status, `ETag`, Cache-Control.
4. Load lại; xem có conditional request và `304` không, hoặc origin trả full `200`.
5. Load endpoint `no-store`; không mong browser HTTP cache tạo stored entry hợp lệ cho response này.
6. Thử normal reload/hard reload; xem request Cache-Control khác nhau thế nào.
7. Nếu có CDN, đối chiếu telemetry để xác định nó có lưu `no-cache` response và revalidate upstream không.
8. Ghi `Vary`, `Age`, origin logs và response sizes; không kết luận chỉ từ một status.

**Các browsers khác nhau có thể xử lý navigation reload, cache partitioning và bfcache khác nhau.** Cần dựa trên request thực, cache logs và policy, không dùng một vài lần reload làm chuẩn tuyệt đối.

### 12.7. Khi kiểm tra CDN/staging

Chỉ kiểm thử trên origin/edge được phép quản trị. Đảm bảo:

- Proxy không override `no-store` hoặc `private`.
- Endpoint `no-cache` có thể được store nhưng mỗi reuse phải valid đúng.
- Endpoint `no-store` không tạo shared stored entry/HIT.
- Variants theo `Vary` không bị trộn.
- Responses theo user/tenant không bị shared-cache sai.
- Logs không ghi raw tokens/PII khi debug cache key.
- Cache telemetry đo **store, HIT, revalidation và origin offload** ở đúng hop.

Nếu phát hiện shared cache trả response user A cho B, đó là **sự cố bảo mật**: ưu tiên tắt route/purge và điều tra, không tiếp tục tối ưu tỷ lệ HIT.

## 13. Lab Java HttpServer: hai endpoints, hai chính sách đối lập

Lab chạy với JDK 11+ và `com.sun.net.httpserver.HttpServer` trên loopback `127.0.0.1:8097`. Đây là **origin HTTP server**, không phải browser/CDN/reverse proxy cache. Lab chỉ phát response headers và mô phỏng conditional validation đơn giản.

Các endpoints:

| Route | Response policy | Ý nghĩa muốn quan sát |
| --- | --- | --- |
| `GET /catalog` | `public, no-cache` + `ETag` | HTTP cache có thể lưu, nhưng phải revalidate trước reuse |
| `GET /sensitive` | `no-store` | HTTP cache không được lưu response |
| `GET /profile` | `private, no-cache` + ETag theo user demo | Chỉ private cache có thể lưu; trước reuse phải validate |
| `GET /fresh` | `public, max-age=60` | So sánh một response có freshness lifetime mà không có no-cache |
| `GET /missing` | `404` + `no-store` | Tránh negative caching của lỗi demo |
| Method khác GET | `405` + `no-store` | Không nhầm GET cache với unsafe method |

**Giới hạn bảo mật:** `Bearer demo-a` và `Bearer demo-b` chỉ là hai **chuỗi giả lập**, không phải authentication hoặc authorization production. Không có TLS, identity provider, token verification, rate limit, request/headers parser đầy đủ hoặc persistent data. Chỉ chạy trên localhost và dùng data giả lập.

### 13.1. Tạo `NoCacheNoStoreLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class NoCacheNoStoreLab {
    private static final AtomicInteger REQUESTS =
            new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8097), 0);
        server.createContext("/", NoCacheNoStoreLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8097");
    }

    private static void handle(HttpExchange x) throws IOException {
        int count = REQUESTS.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Count", Integer.toString(count));

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            switch (x.getRequestURI().getPath()) {
                case "/catalog":
                    x.getResponseHeaders().set(
                            "Cache-Control", "public, no-cache");
                    x.getResponseHeaders().set(
                            "ETag", "\"catalog-v1\"");

                    if (etagMatches(x, "\"catalog-v1\"")) {
                        noContent304(x);
                    } else {
                        sendJson(x, 200,
                                "{\"catalog\":\"demo\",\"version\":1}");
                    }
                    break;

                case "/sensitive":
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 200,
                            "{\"one_time_code\":\"demo-only\"}");
                    break;

                case "/profile":
                    profile(x);
                    break;

                case "/fresh":
                    x.getResponseHeaders().set(
                            "Cache-Control", "public, max-age=60");
                    x.getResponseHeaders().set(
                            "ETag", "\"fresh-v1\"");
                    sendJson(x, 200,
                            "{\"resource\":\"public\",\"version\":1}");
                    break;

                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void profile(HttpExchange x)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");
        String user;

        if ("Bearer demo-a".equals(token)) {
            user = "A";
        } else if ("Bearer demo-b".equals(token)) {
            user = "B";
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(x, 401,
                    "{\"error\":\"demo_authorization_required\"}");
            return;
        }

        String etag = "\"profile-" + user + "-v1\"";
        x.getResponseHeaders().set(
                "Cache-Control", "private, no-cache");
        x.getResponseHeaders().set(
                "Vary", "Authorization");
        x.getResponseHeaders().set("ETag", etag);

        if (etagMatches(x, etag)) {
            noContent304(x);
        } else {
            sendJson(x, 200,
                    "{\"user\":\"" + user +
                    "\",\"displayName\":\"Demo\"}");
        }
    }

    private static boolean etagMatches(
            HttpExchange x, String expected) {
        String provided = x.getRequestHeaders()
                .getFirst("If-None-Match");
        // Chỉ so một strong ETag string, không phải RFC parser.
        return expected.equals(provided);
    }

    private static void noContent304(HttpExchange x)
            throws IOException {
        x.sendResponseHeaders(304, -1);
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 13.2. Biên dịch và khởi động

Trong thư mục thực hành riêng của người học:

```bash
javac NoCacheNoStoreLab.java
java NoCacheNoStoreLab
```

Chương trình chạy cho tới khi dừng thủ công, ví dụ `Ctrl+C` trong terminal. Trong môi trường Java modular cần explicit module, có thể dùng `--add-modules jdk.httpserver` khi compile/run theo cấu hình JDK. Nếu port 8097 đã bận, đổi port trong code và URLs thử.

### 13.3. Những giới hạn cố ý của Java lab

1. **Không triển khai HTTP response cache**: server không cài đặt store/lookup/reuse/eviction hay xử lý request `Cache-Control` như một caching proxy.
2. `If-None-Match` được so một string chính xác. HTTP production phải hỗ trợ weak comparisons, lists, wildcard `*`, conditional precedence và method semantics.
3. `304` được gửi không có content; đây là validation response, không phải JSON rỗng.
4. `/profile` chỉ mô phỏng two-user content bằng fake token; không có security-grade authentication.
5. `Vary: Authorization` minh họa secondary matching nhưng không cho phép shared-cache profile vì response là `private`.
6. `Content-Length` do `bytes.length` UTF-8 quyết định khi gửi response body; số ký tự Unicode không phải số byte truyền.
7. `X-Lab-Origin-Count` là header chẩn đoán **tự đặt**; khi một proxy lưu response, nó có thể replay nguyên giá trị count cũ. Không phải hit counter của CDN.
8. `Executors.newCachedThreadPool()` chỉ phù hợp demo, không là cấu hình production resource control.
9. Server loopback không có TLS; không dùng credentials/data thật hoặc triển khai public.

### 13.4. Vì sao lab không tự chứng minh no-cache được lưu?

Vì không có browser HTTP cache hoặc caching proxy trong đường đi của `curl`, **mọi request từ curl trực tiếp đều tới origin**. Lệnh thứ hai nhận `304` **chỉ vì bạn đã gửi `If-None-Match`**, chứ không chứng minh Java server hoặc curl đã lưu stored body.

Nếu cần quan sát storing thật, phải dùng một browser HTTP cache hoặc một caching proxy staging được cấu hình đúng semantics và xem logs/status của chính cache đó.

## 14. Chạy curl với Java lab và dự đoán kết quả

### 14.1. Response `no-cache` đầu tiên

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8097/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8097/catalog"
```

Dự kiến:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
Etag: "catalog-v1"
Content-Type: application/json; charset=utf-8

{"catalog":"demo","version":1}
```

Thứ tự và chữ hoa/thường tên response headers có thể khác theo Java HTTP server implementation. Body và header `X-Lab-Origin-Count` cũng có thể được kèm theo; ví dụ trên chỉ nêu các trường quan trọng.

**Đọc đúng:** Caches có thể store response, nhưng muốn reuse phải validate. Đây không phải chỉ thị buộc Java origin **tự giữ body**.

### 14.2. Gửi conditional GET và nhận 304

```bash
curl -i \
  -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8097/catalog
```

Windows:

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8097/catalog"
```

Dự kiến status `304 Not Modified` với ETag và `Cache-Control: public, no-cache`, **không JSON body**. Đây là một phép thử conditional GET, không phải chứng cứ có stored response ở curl.

Thử validator sai:

```bash
curl -i \
  -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8097/catalog
```

Server lab trả `200` và JSON v1 vì ETag không khớp.

### 14.3. `no-store` không được lưu

```bash
curl -i http://127.0.0.1:8097/sensitive
```

Dự kiến:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json; charset=utf-8

{"one_time_code":"demo-only"}
```

Một HTTP cache tuân thủ không được lưu response này. Dù body không đổi qua các lần GET của lab, **content ổn định không override `no-store`**.

### 14.4. `private, no-cache` với hai users

```bash
curl -i \
  -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8097/profile

curl -i \
  -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8097/profile

curl -i http://127.0.0.1:8097/profile
```

Kỳ vọng:

| Request | Status | Response policy | Body |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, no-cache`, ETag `"profile-A-v1"` | `{"user":"A","displayName":"Demo"}` |
| Bearer demo-b | `200` | `private, no-cache`, ETag `"profile-B-v1"` | `{"user":"B","displayName":"Demo"}` |
| Không bearer | `401` | `no-store` | Error JSON |

**Không dùng shared cache cho hai private responses này.** Trong private cache, lần reuse vẫn phải validate và matching đúng identity/variant.

### 14.5. Validator của user A không đúng với user B

```bash
curl -i \
  -H 'Authorization: Bearer demo-a' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8097/profile

curl -i \
  -H 'Authorization: Bearer demo-b' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8097/profile
```

User A với ETag A nhận `304`; user B với ETag A nhận `200` và body B. Đoạn so sánh đơn giản của lab cố tình gắn ETag với demo user để nhấn mạnh **validator phải thuộc selected representation**, không dùng ETag của một tài khoản cho tài khoản khác.

### 14.6. Response `max-age=60` để so sánh

```bash
curl -i http://127.0.0.1:8097/fresh
```

Dự kiến `public, max-age=60` và `200` JSON. Một HTTP cache thực có thể fresh HIT cho GET matching trong freshness window, **khác** với `public, no-cache` cần validation trên mỗi lần reuse.

**curl trực tiếp vẫn đi origin mỗi lần**, vì lab không có cache layer. Không đo nhầm thời gian chạy JVM nhanh hơn thành HTTP cache HIT.

### 14.7. Request `no-cache` và `no-store` tới origin lab

```bash
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8097/fresh

curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8097/fresh
```

Cả hai có thể nhận response `Cache-Control: public, max-age=60` vì **origin không viết lại response policy theo request Cache-Control**.

Khi một HTTP cache thực nhận request:

- Với request `no-cache`, nó không dùng stored response trước successful validation.
- Với request `no-store`, nó không lưu request/response **của exchange hiện tại**; đây không phải lệnh xóa toàn bộ existing stored entries.
- Origin vẫn xử lý GET và trả body phù hợp nếu request tới nó.

### 14.8. Windows PowerShell tương đương

```powershell
curl.exe -i "http://127.0.0.1:8097/catalog"
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8097/catalog"
curl.exe -i "http://127.0.0.1:8097/sensitive"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8097/profile"
curl.exe -i -H "Authorization: Bearer demo-b" "http://127.0.0.1:8097/profile"
curl.exe -i "http://127.0.0.1:8097/fresh"
```

Những token trong lệnh đều là fake/demo. Không dán access token thật vào ví dụ, log hoặc screenshot.

### 14.9. Origin counter và quan sát cache tier

Chạy:

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8097/catalog
curl -sS -D - -o /dev/null http://127.0.0.1:8097/catalog
```

`X-Lab-Origin-Count` tăng vì cả hai GET vào Java origin. Khi đặt một caching proxy thực trước lab:

- `no-cache` có thể store nhưng lần reuse phải validate, nên origin counter thường tiếp tục tăng do conditional validations.
- `no-store` không được store, nên không có shared response HIT hợp lệ.
- `max-age=60` có thể fresh shared HIT không gọi origin khi đáp các điều kiện khác.
- Origin counter có thể được **replay như cached header**, vì vậy đối chiếu origin logs và proxy cache diagnostics chứ không chỉ nhìn giá trị hiển thị.

## 15. Java HttpClient: tự giữ body để hiểu `304`, không tự tạo HTTP cache

JDK `java.net.http.HttpClient` có thể reuse **network connections**, nhưng không vì thế mặc nhiên có persistent HTTP **response cache** như browser. Ví dụ sau dùng biến Java giữ body `/catalog` và ETag, rồi tự gửi conditional GET.

Tạo `ManualNoCacheClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualNoCacheClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        URI uri = URI.create("http://127.0.0.1:8097/catalog");

        HttpRequest get = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                get, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200; got " + first.statusCode());
        }

        // Application memory, KHÔNG phải HTTP cache chuẩn.
        String storedBody = first.body();
        String storedEtag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("First status: " +
                first.statusCode());
        System.out.println("Cache-Control: " +
                first.headers()
                     .firstValue("Cache-Control").orElse("(none)"));
        System.out.println("ETag: " + storedEtag);

        HttpRequest validate = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", storedEtag)
                .GET()
                .build();

        HttpResponse<String> second = client.send(
                validate, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println(
                    "304: representation không đổi");
            System.out.println(storedBody);
        } else if (second.statusCode() == 200) {
            storedBody = second.body();
            storedEtag = second.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("200: body mới");
            System.out.println(storedBody);
        } else {
            System.out.println("Unexpected status: " +
                    second.statusCode());
        }

        // Nhận no-store, không tạo cached body của endpoint này.
        HttpRequest secretGet = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:8097/sensitive"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> secret = client.send(
                secretGet, HttpResponse.BodyHandlers.ofString());

        System.out.println("Sensitive status: " +
                secret.statusCode());
        System.out.println("Sensitive policy: " +
                secret.headers()
                      .firstValue("Cache-Control").orElse("(none)"));
        // Không in hoặc persist response body nhạy cảm.
    }
}
```

Chạy sau khi `NoCacheNoStoreLab` đã khởi động:

```bash
javac ManualNoCacheClient.java
java ManualNoCacheClient
```

Dự kiến:

- `GET /catalog` đầu trả `200` + `ETag: "catalog-v1"`.
- GET thứ hai gửi `If-None-Match`, origin lab trả `304`.
- Java in lại `storedBody`, vì `304` không có JSON mới.
- `GET /sensitive` trả `no-store`; ví dụ không cố ý lưu body của endpoint ấy vào application cache.
- **Ba HTTP requests đều tới origin**, dù connection có thể được tái sử dụng.

### 15.1. Đây là demo validation, không phải cache production

Hai biến `storedBody` và `storedEtag` không implement storage eligibility, URI/method/`Vary` matching, scope private/shared, freshness theo `Date`/`Age`, `max-age`/`s-maxage`, Authorization, `304` metadata merge, 206 partial content, HEAD, encoding, eviction, concurrency hay persistent storage.

Đừng biến snippet thành cache chung cho nhiều users. Khi cần một HTTP cache production, ưu tiên implementation đã được kiểm thử theo semantics HTTP, cộng cấu hình session/tenant isolation.

### 15.2. `BodyHandlers.ofString()` có vi phạm `no-store` không?

**Không tự động.** Nhận response vào RAM để **xử lý request hiện tại** không đồng nghĩa tạo một persistent HTTP response cache entry. Tuy nhiên, ứng dụng vẫn phải tránh cố ý lưu/in dữ liệu nhạy cảm vào logs hoặc storage riêng nếu security requirements không cho phép.

`no-store` không thay HTTPS/TLS hoặc kiểm tra authorization. Trong bài tập chỉ dùng fake data; không đưa token/PII thật vào terminal output.

## 16. Tình huống thực tế: chọn sai directive thì chuyện gì xảy ra?

### 16.1. Public JSON lớn, hiếm khi đổi, nhưng phải kiểm tra mỗi lần

Origin phát `Cache-Control: public, no-cache` + ETag. CDN giữ 2 MB body; phần lớn validations được origin đáp bằng `304`.

**Phân tích:** Tiết kiệm upstream body bytes nhưng vẫn có conditional request/RTT. Không giống fresh shared HIT `max-age` dương có thể tránh origin exchange.

### 16.2. Public image 20 MB bị `no-store` chỉ để tránh stale

Browser/CDN không được lưu response, nhiều request phải tải lại image.

**Phân tích:** Nếu không có yêu cầu cấm storage, `no-cache` + ETag hoặc TTL phù hợp có thể tiết kiệm bandwidth hơn. Đừng chọn `no-store` chỉ vì nó “nghe mạnh hơn”.

### 16.3. Token đăng nhập trả `no-cache`

Server phát access token với `no-cache`, developer tin browser không lưu token.

**Phân tích:** Sai. HTTP cache có thể lưu body `no-cache` để validation sau. Nếu muốn cấm HTTP cache lưu token, cần `no-store` cùng TLS/auth/log hygiene.

### 16.4. Profile không quá nhạy cảm và cần kiểm tra khi reuse

`Cache-Control: private, no-cache` + ETag.

**Phân tích:** Private cache có thể giữ body; shared cache không được lưu full response; khi reuse phải validate. Logout/user switch vẫn cần quản lý state.

### 16.5. Request no-cache nhưng origin response max-age=3600

Client gửi `Cache-Control: no-cache`; origin trả `Cache-Control: public, max-age=3600`.

**Phân tích:** Hai directives thuộc hai hướng. Cache cần validation trước reuse cho **request này**; response policy định freshness cho các exchanges sau nếu có storing hợp lệ.

### 16.6. Request no-store được xem như purge CDN

Client gửi `Cache-Control: no-store` và mong mọi CDN edge xóa stored copies cũ.

**Phân tích:** Request no-store cấm storing exchange hiện tại, không là thao tác purge. Dùng invalidation/URL versioning khi cần xóa stored entries cũ.

### 16.7. Offline với stored body no-cache

Browser đã giữ body nhưng không thể revalidate vì mất mạng.

**Phân tích:** HTTP cache không được dùng body chưa validated theo response `no-cache`. Ứng dụng offline-first có thể hiển thị bản cũ từ storage riêng với nhãn stale/offline theo contract, nhưng đó không phải HTTP reuse hợp lệ.

### 16.8. CDN lưu user profile vì `public, no-cache`

Origin trả `/v1/me` theo bearer token nhưng phát `public, no-cache`; CDN lưu theo URL rồi trả A cho B.

**Phân tích:** `no-cache` không cấm storing và không làm authorization. Đó là security incident: bypass/purge, điều tra người dùng bị ảnh hưởng, sửa policy, cache key và access control.

### 16.9. Origin đổi body nhưng giữ ETag cũ

Cache giữ v7 và validate; origin đã có v8 nhưng trả `304` cho ETag v7.

**Phân tích:** Validator của origin sai. Cache có thể tiếp tục dùng body cũ; cần ETag/representation regression tests.

### 16.10. Java client parse JSON từ `304`

Client nhận `304` rồi dùng `response.body()` như một JSON mới.

**Phân tích:** `304` không có response content. Cần stored body matching từ cache hoặc application state đã lưu hợp lệ.

### 16.11. Hard reload vượt qua fresh max-age

Asset có `max-age=600`, nhưng browser hard reload vẫn gửi network request.

**Phân tích:** Reload mode và request `Cache-Control` có thể buộc validation hoặc bypass local cache. Đọc DevTools request headers, không suy từ TTL một mình.

### 16.12. CDN luôn MISS dù response `public, no-cache`

CDN bypass vì `Set-Cookie` vendor policy, quá nhiều variants hoặc quota.

**Phân tích:** “Được phép store” không có nghĩa cache thực sự store. Kiểm tra method/status/auth, `Vary`, cache key và vendor diagnostics.

### 16.13. Response `no-store` vẫn chứa dữ liệu cũ

Origin nhận GET mới, phát `no-store`, nhưng lấy body từ Redis application cache đã stale.

**Phân tích:** HTTP cache storage khác backend data cache. Cần sửa Redis TTL/invalidation/replication; `no-store` không làm database tự mới nhất.

### 16.14. Cached `404` che tài nguyên mới tạo

`GET /reports/42` lúc job chưa xong trả `404` cacheable. File được tạo nhưng client vẫn thấy cached 404.

**Phân tích:** Negative caching có thể hợp lệ; thiết kế TTL, validators, `no-cache`/`no-store` hoặc job-status resource tùy business workflow.

### 16.15. Cached redirect dẫn sang URL cũ

Origin trả `308`, sau deploy thay `Location` nhưng client còn cached redirect.

**Phân tích:** Redirect responses có caching semantics. `no-cache` buộc validation trước reuse; `no-store` ngăn lưu response mới. Entries cũ có thể cần purge.

### 16.16. `Pragma: no-cache` bị dùng như response no-store

Team bỏ `Cache-Control` và phát `Pragma: no-cache` trên response.

**Phân tích:** Legacy Pragma chủ yếu dành cho request, không thay response `Cache-Control: no-store`. Phát response policy đúng và test caches.

### 16.17. HTTP/3 rất nhanh dù no-store

Client dùng QUIC tới CDN, TTFB thấp; developer kết luận CDN HIT.

**Phân tích:** Connection reuse và đường truyền tốt có thể nhanh dù origin xử lý. `no-store` không đổi nghĩa theo HTTP version. Kiểm tra cache telemetry.

### 16.18. Đổi public thành no-store nhưng browser còn entry cũ

Origin từng phát `public, max-age=3600` và browser lưu. Hôm nay origin đổi response thành `no-store`.

**Phân tích:** Browser có thể còn dùng entry fresh **theo metadata cũ** trước khi có network exchange mới. Đổi header không tự xóa từ xa mọi cached copy; cần purge/versioning và xử lý incident nếu nhạy cảm.

### 16.19. Dùng `max-age=0` thay `no-cache` ở mọi API

Team coi chúng hoàn toàn tương đương, kể cả khi stale allowances áp dụng.

**Phân tích:** `max-age=0` đặt freshness lifetime 0, còn `no-cache` đòi successful validation trước reuse. Không hoán đổi tùy tiện.

### 16.20. Stored entry cũ gặp request `no-store`

Client yêu cầu URI đã có stored body từ trước, gửi request `Cache-Control: no-store`.

**Phân tích:** Request no-store quy định **không lưu exchange hiện tại**, không tự xóa stored response trước đó. Nếu muốn buộc validation trước reuse, dùng semantics request `no-cache`; đừng mặc định hai directives giống nhau.

### 16.21. Dùng `must-revalidate` để thay private

Server trả `Cache-Control: must-revalidate, max-age=60` cho user profile để “cấm CDN lưu”.

**Phân tích:** `must-revalidate` điều khiển reuse khi stale, không thay `private` hoặc `no-store`. Authorization có rules shared caching riêng, cần security review đúng.

### 16.22. `Age: 90` với `no-cache, max-age=600`

Cache thấy tuổi 90 giây, lifetime 600 giây, nhưng response cũng mang `no-cache`.

**Phân tích:** Dù entry còn fresh theo tuổi, `no-cache` vẫn yêu cầu validation trước reuse. `Age` không phải cache permission.

## 17. Câu hỏi tự kiểm tra và giải đáp

### Câu 1. Response `no-cache` có bị cấm lưu vào browser HTTP cache không?

**Không.** Cache có thể store khi đủ điều kiện; chỉ **reuse trước successful validation** mới bị cấm.

### Câu 2. Response `no-store` khác `no-cache` ở câu hỏi nào?

`no-store` trả lời **có được lưu hay không** (không được), còn `no-cache` chủ yếu trả lời **có được reuse mà chưa validation hay không** (không được).

### Câu 3. `no-cache` có nghĩa client luôn phải tải lại toàn bộ JSON?

**Không.** Nếu cache có body và validator đúng, `304` có thể giúp reuse body cũ sau validation mà không truyền lại JSON.

### Câu 4. Response `no-store` có ETag thì cache có thể giữ body không?

**Không.** Validator không override chỉ thị cấm HTTP storage.

### Câu 5. `304 Not Modified` có JSON body mới không?

**Không.** Nó không có response content; cache dùng stored body matching.

### Câu 6. Gửi `If-None-Match` thủ công qua curl chứng minh curl có persistent HTTP cache?

**Không.** Đó chỉ là conditional HTTP request. Cần implementation lưu body hợp lệ để reuse.

### Câu 7. `private, no-cache` là hai directives mâu thuẫn?

**Không.** `private` giới hạn storage ở private caches; `no-cache` buộc validation trước reuse.

### Câu 8. `public, no-cache` có thể được CDN/shared cache lưu?

**Có thể**, nếu đủ method/status/Authorization/cacheability conditions, nhưng phải validate trước reuse.

### Câu 9. `no-store` có bắt origin phải trả lỗi thay vì `200`?

**Không.** Origin vẫn có thể xử lý GET và trả body `200`; directive điều khiển HTTP cache storage.

### Câu 10. Response `no-store` có cấm JavaScript đọc JSON trả về không?

**Không.** Nó không cấm xử lý response của request hiện tại, nhưng cần quản lý logging, state và dữ liệu nhạy cảm.

### Câu 11. `no-store` tự xóa mọi logs hoặc screenshots?

**Không.** HTTP caching policy không thay logging/data-retention controls.

### Câu 12. Request `no-cache` buộc origin phát response `no-cache`?

**Không.** Request directive không tự đổi response header do origin tạo.

### Câu 13. Request `no-store` là lệnh xóa cached entries có từ trước?

**Không.** Nó ngăn storing exchange hiện tại; purge/invalidation phải xử lý riêng.

### Câu 14. `max-age=0` hoàn toàn đồng nghĩa với response `no-cache`?

**Không.** Một cái đặt freshness lifetime bằng 0; một cái buộc validation trước reuse. Có khác biệt ở các điều kiện và chính sách stale.

### Câu 15. `no-cache, max-age=600` có cho HIT không validation trong 600 giây?

**Không.** `no-cache` vẫn yêu cầu successful validation trước reuse.

### Câu 16. `no-store, max-age=600` có cho cache lưu 600 giây?

**Không.** `no-store` cấm lưu; cấu hình này dễ gây hiểu nhầm và nên sửa.

### Câu 17. `must-revalidate` khác `no-cache` ở đâu?

`must-revalidate` cấm reuse **khi stale** trước validation; `no-cache` yêu cầu validation **mỗi lần muốn reuse**, kể cả nếu freshness metadata còn hiệu lực.

### Câu 18. `Pragma: no-cache` response có thay hoàn toàn `Cache-Control: no-store`?

**Không.** `Pragma` là cơ chế tương thích lịch sử hướng request; hãy phát response Cache-Control rõ.

### Câu 19. `no-cache` response khi offline có được trả stored body chưa validated?

**Không** theo HTTP cache semantics. Offline app có thể có feature riêng và gắn nhãn stale, nhưng đó không phải HTTP reuse hợp lệ.

### Câu 20. Response `no-store` có thể cũ từ Redis không?

**Có.** Origin có thể tạo response mới từ application cache stale; HTTP no-store không kiểm soát data freshness của Redis.

### Câu 21. Có `Vary: Accept-Language`, cache dùng bản vi cho request en được không?

**Không tùy tiện.** Variant phải matching; validation không thay nghĩa request selection.

### Câu 22. `Age: 90` là 90 milliseconds TTFB?

**Không.** `Age` là tuổi ước lượng tính bằng **giây** của response.

### Câu 23. CDN có HIT trên `/v1/me` là thành công về hiệu năng?

**Không thể kết luận.** Nếu data theo user bị shared-cache sai, đây là security incident dù hit ratio cao.

### Câu 24. HTTP/3 có thay ngữ nghĩa `no-cache`/`no-store`?

**Không.** HTTP version/transport khác nhau nhưng caching semantics HTTP vẫn áp dụng.

### Câu 25. Browser local `no-store` được phép lưu để revalidate lần sau?

**Không.** Nếu muốn giữ body để revalidate, cần một response cacheable như `no-cache` (và đủ điều kiện khác), không phải `no-store`.

### Câu 26. Một response `no-cache` có thể vẫn gây rò rỉ dữ liệu qua CDN?

**Có.** Nó không cấm shared storage, không làm authorization và không bảo vệ cache key khỏi cross-user mistakes. Với dữ liệu riêng, cần `private/no-store` và security controls.

## 18. Checklist thiết kế và chẩn đoán

### 18.1. Trước khi chọn `no-cache`

1. **Được phép lưu?** Body/headers có chứa token, PII hoặc thông tin không nên nằm trong HTTP caches không?
2. **Scope:** Public resource hay user/tenant-specific? Có cần `private` để ngăn shared storage không?
3. **Validator:** ETag/Last-Modified có đúng theo selected representation và đổi khi content đổi không?
4. **Method/status:** GET/HEAD và response status có caching semantics phù hợp không?
5. **Cache key:** Method + target URI + `Vary` có phân biệt đúng ngôn ngữ, coding và identity?
6. **Latency:** Chấp nhận conditional network request ở mỗi reuse không?
7. **Bytes:** Body đủ lớn/ít đổi để lợi từ `304` không?
8. **Offline:** Ứng dụng có cần đọc bản cũ không, và có offline storage contract riêng?
9. **Auth:** `Authorization`/Cookie/session có được bảo vệ trước shared caching không?
10. **Observability:** Có đo revalidation rate, `304` ratio, upstream bytes và p95 latency không?

### 18.2. Trước khi chọn `no-store`

1. **Mục đích:** Có thật sự cần cấm cả private và shared HTTP caches lưu response không?
2. **Dữ liệu:** Token, balance, session-sensitive payload, quyền truy cập hoặc PII nhạy cảm?
3. **Client:** Có state/service worker/offline code nào còn cố ý persist dữ liệu ngoài HTTP cache không?
4. **Network:** HTTPS/TLS, auth và session protection có đúng không?
5. **Logging:** Server/edge/client logs có redaction data, token/query/cookie không?
6. **Consistency:** Origin có còn lấy data stale từ application/Redis cache không?
7. **Performance:** Chấp nhận không có response HIT hoặc conditional reuse body qua HTTP cache không?
8. **Legacy:** Có caches/proxies không tuân chuẩn hoặc vendor overrides cần kiểm chứng?
9. **Migration:** Đã từng cache public/private response ở URL này chưa; có cần purge/versioning không?
10. **Tests:** Có thử response qua browser, CDN và direct origin ở staging không?

### 18.3. Khi nghi `no-cache` bị “bỏ qua”

- Kiểm tra request/response `Cache-Control` ở **đúng hop**, không chỉ DevTools response summary.
- Xem `Cache-Status`/vendor logs: cache thật sự store, revalidate, HIT hay MISS?
- Xem origin logs/conditional `If-None-Match`/`304`; có request tới origin/upstream không?
- Kiểm tra `Vary`, URI/query, status, request `Authorization` và validator correctness.
- Phân biệt **fresh HIT** với **revalidated reuse**; hai trường hợp có thể đều trả `200` xuống browser.
- Nếu origin không nhận request, xem có cache upstream khác được phép validation hoặc vendor behavior nào cần kiểm tra.
- Kiểm tra stale extensions và các response directives có mâu thuẫn với yêu cầu validation không.
- Không tự kết luận từ TTFB thấp, `Age: 0` hoặc browser GET trả `200`.

### 18.4. Khi nghi `no-store` bị vi phạm

1. Xác nhận response `Cache-Control: no-store` **thực sự tới cache tier** đang xét.
2. Xác định stored entry có phải từ **response cũ trước khi đổi policy** không.
3. Tách HTTP cache khỏi service worker Cache API, SPA state, bfcache, Redis và logs.
4. Nếu shared proxy thật sự lưu response `no-store`, **bypass/tắt cached route** và điều tra ngay.
5. Purge đúng keys/variants/regions; không coi request no-store là purge.
6. Kiểm tra vendor cache-everything/override và quyền của người vận hành.
7. Dùng hai user/tenant giả lập để thử cross-user reuse.
8. Review sensitive response types: `200`, `401`, `403`, `404`, redirect, error bodies.
9. Review logging/PII retention và session logout/client cleanup.
10. Thêm regression tests cho storage/response headers sau khi khắc phục.

### 18.5. Bảng chọn nhanh

| Mục tiêu | Response policy cần xét | Cảnh báo |
| --- | --- | --- |
| Muốn giữ body và kiểm tra mỗi lần | `no-cache` + validator | Vẫn có validation latency |
| Muốn chỉ browser được lưu, nhưng phải validate | `private, no-cache` | Logout/switch-user vẫn cần client hygiene |
| Muốn public CDN lưu nhưng phải validate | `public, no-cache` | Chỉ public-safe data, auth/cache-key đúng |
| Muốn browser/CDN không lưu body | `no-store` | Không cấm logs/app state |
| Muốn fresh HIT trong 60 giây | `max-age=60` (và `public` nếu shared-safe) | Có thể phục vụ data cũ trong freshness window |
| Muốn chặn reuse khi stale | `must-revalidate` cùng freshness policy | Khác no-cache khi entry còn fresh |
| Muốn giới hạn response theo user | `private` hoặc `no-store` | `Vary: Authorization` không tự là security |
| Muốn không dùng existing entry trước validation ở request hiện tại | Request `Cache-Control: no-cache` | Không xóa entry |
| Muốn không store exchange hiện tại từ client | Request `Cache-Control: no-store` | Không purge entries đã có |
| Muốn browser đọc bản offline | App-level offline policy có dấu stale rõ | Không gọi là reuse no-cache/no-store HTTP hợp lệ |

## 19. Tổng kết: chọn theo câu hỏi “lưu hay dùng lại?”

**Response `Cache-Control: no-cache`** không cấm một HTTP cache lưu status, headers, body và validator khi các điều kiện khác cho phép. Nó yêu cầu **successful validation trước khi dùng stored response để đáp một request khác**. Khi origin xác nhận không đổi bằng `304`, cache có thể dùng body cũ và tránh tải lại toàn bộ representation.

**Response `Cache-Control: no-store`** yêu cầu HTTP caches **không lưu request/response của exchange để tái sử dụng**. Nó phù hợp khi không muốn dữ liệu nhạy cảm xuất hiện trong HTTP cache, nhưng không tự xóa các bản sao cũ, ngăn logs, giải quyết stale Redis data hay thay authentication/authorization.

Những điểm nhớ nhanh:

- **`no-cache`: được phép lưu nhưng không được reuse khi chưa validation.**
- **`no-store`: không được lưu vào HTTP cache.**
- **Request directive và response directive cùng tên không cùng vai trò.**
- **`max-age=0` không đồng nghĩa hoàn toàn `no-cache`; `must-revalidate` áp khi stale.**
- **`private` giới hạn shared storage; `public` không biến dữ liệu theo user thành public-safe.**
- **`ETag` là validator; `304` không có response content.**
- **Browser local HIT, CDN shared HIT, revalidation `304` và connection reuse là bốn hiện tượng khác nhau.**
- **HTTP/1.1, HTTP/2 và HTTP/3 không thay đổi caching semantics cốt lõi.**
- **Bảo mật cần TLS, auth, đúng scope/cache key, logging hygiene và client-state controls**, không chỉ một header.

Nếu phân vân giữa hai directives, hãy hỏi chính xác: **“Tôi có cho phép HTTP cache giữ body này không?”** Nếu **có** nhưng cần kiểm tra lại trước mỗi lần dùng, cân nhắc `no-cache` với validator phù hợp. Nếu **không**, dùng `no-store` và tiếp tục kiểm soát những nơi lưu trữ dữ liệu ngoài HTTP cache. Đó là nền tảng để giảm băng thông mà vẫn giữ giao tiếp HTTP request–response đúng ngữ nghĩa và đúng phạm vi dữ liệu.
