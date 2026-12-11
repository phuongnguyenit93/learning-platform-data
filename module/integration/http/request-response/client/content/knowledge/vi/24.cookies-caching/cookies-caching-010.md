# Phân biệt HTTP cache, cache ứng dụng và khả năng hỗ trợ của từng client

## 1. Một request giống nhau có thể có ba kiểu “cache” hoàn toàn khác

Một ứng dụng Java gọi `GET https://catalog.partner.example.invalid/v1/products/p-42` mỗi khi người dùng mở trang sản phẩm. Đối tác trả JSON và:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=60
ETag: "product-p42-v8"
Content-Type: application/json

{"id":"p-42","price":129000}
```

Lập trình viên thấy `max-age=60` và kỳ vọng những lần `RestClient.get()` hoặc `HttpClient.send()` tiếp theo sẽ không đi mạng. Thực tế có thể **mọi request vẫn tới upstream**, vì:

- `Cache-Control` chỉ mô tả **chính sách HTTP caching** mà một cache phù hợp có thể thực thi; header không tự tạo bộ nhớ cache.
- JDK `java.net.http.HttpClient` mặc định **không có HTTP response cache** tích hợp cho request.
- Spring `RestClient` và `WebClient` là API gửi request/nhận response, **không tự cung cấp cache HTTP đầy đủ** chỉ vì response có `Cache-Control`.
- Một gateway/CDN ở giữa có thể cache HTTP, trong khi chính JVM không lưu gì.
- Ứng dụng có thể dùng `@Cacheable` hoặc Caffeine/Redis để cache DTO `ProductDto`, nhưng lúc đó cache theo **business key** và **TTL do ứng dụng định nghĩa**, không mặc nhiên theo `Vary`, `ETag`, `Age` hay `Cache-Control`.

Một sự cố khó hơn: service cache dữ liệu đơn hàng bằng key `orderId` nhưng quên `tenantId` và phân quyền. User B có thể nhận một DTO của tenant A, dù HTTP server đã trả `Cache-Control: private, no-store`. Lý do: **application cache được viết độc lập** có thể bỏ qua chỉ thị cache của HTTP.

Bài này thuộc chương **Cookie và cache** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu module là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, method, response, xác thực, timeout, retry, pooling, quan sát và kiểm thử các trường hợp mạng bất thường. Nội dung tập trung đúng đề bài **phân biệt HTTP cache, cache ứng dụng và khả năng hỗ trợ của từng client**.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt browser/private HTTP cache, shared proxy/CDN cache, application cache, memoization và connection pool.
2. Đọc các directives `Cache-Control`, `Expires`, `Date`, `Age`, `ETag`, `Last-Modified`, `Vary` và `304 Not Modified` theo RFC 9111.
3. Giải thích `fresh`, `stale`, `revalidation`, negative caching, invalidation và cache key.
4. Phân biệt **cookie expiry** với **HTTP response freshness** và **application cache TTL**.
5. Biết chính xác khả năng mặc định/cấu hình của JDK HttpClient, Apache HttpClient 5 caching module, Spring RestClient, Spring WebClient, Reactor `Mono.cache` và OkHttp.
6. Thiết kế application cache dùng Spring `@Cacheable`/Caffeine/Redis với key đúng tenant, scope, locale và version.
7. Tránh rò dữ liệu qua `Authorization`, `Cookie`, `Set-Cookie`, `Vary` và các shared cache.
8. Kiểm thử hit/miss/revalidation bằng HTTP stub, đếm request thực và xác minh đúng dữ liệu trên nhiều identities.
9. Quyết định khi nào **không cache**: thông tin cá nhân, credentials, state quá nhạy cảm hoặc tác vụ có side effect.

**Phạm vi ví dụ:** Java 17; Spring Framework 6.1–6.2, Spring Boot 3.x; Apache HttpClient 5.x với module cache riêng; OkHttp 4.x/5.x; Project Reactor 3.x; Caffeine/Redis khi được chọn. API và semantics phụ thuộc version cụ thể. Hostnames `example.invalid` chỉ để minh họa, không phải endpoint có thể gọi.

## 2. Bốn lớp “cache” trong một đường đi HTTP

```mermaid
flowchart LR
    A["Business operation"] --> B["Application cache: DTO / business key"]
    B -->|"Miss"| C["JVM HTTP client cache (nếu cấu hình)"]
    C -->|"Miss"| D["Shared proxy / CDN cache (nếu có)"]
    D -->|"Miss"| E["Origin API"]
    C -. "Không đồng nghĩa" .-> F["Connection pool / DNS / TLS session"]
    A -. "State khác" .-> G["Cookie jar / session"]
```

### 2.1. HTTP response cache

Lưu **HTTP response representation và metadata** theo HTTP semantics:

- Target URI, request method đủ điều kiện, `Vary`.
- HTTP status, headers, body bytes.
- Freshness lifetime và current age.
- Validators để revalidate: `ETag` và/hoặc `Last-Modified`.
- Invalidation khi gặp unsafe methods trong những điều kiện chuẩn.
- Directives bảo mật như `private`, `no-store` và Authorization sharing restrictions.

Ví dụ: cùng một `GET /products/p-42` được phục vụ từ disk cache trong 60 giây. Khi stale, HTTP cache gửi `If-None-Match` và nhận 304 rồi tái sử dụng body cũ.

### 2.2. Application cache

Lưu **kết quả nghiệp vụ/DTO/derived value** theo key, TTL và invalidation do ứng dụng quyết định:

```text
cache key: (partner, tenantId, productId, locale, priceListVersion)
cache val: ProductDto(id, price, displayName, ...)
TTL: 30 seconds
Invalidate: after product update, permission change, or event
```

Application cache không tự biết request `Vary`, response `ETag` hay `no-store` trừ khi code tích hợp những rules đó vào chính sách. Bù lại, nó có thể cache kết quả hợp nhất **nhiều API calls**, kết quả deserialize hoặc phép tính rất tốn kém.

### 2.3. Shared HTTP cache

CDN/reverse proxy/forward proxy có thể lưu response phục vụ **nhiều user agents**. Caching ở đây phải tuân thủ `private` và yêu cầu đặc biệt đối với `Authorization`. Vì một cache được **chia sẻ**, sai cache key hoặc cacheability policy có nguy cơ trả nội dung user A cho B.

### 2.4. Cookie jar, connection pool và request coalescing không phải response cache

| Thành phần | Lưu gì? | Có tránh gọi HTTP request tới upstream? |
|---|---|---|
| Cookie jar | Session cookie và Domain/Path/Secure/expiry | Không, chỉ gắn credential cho request |
| Connection pool | TCP/TLS connections để reuse | Tránh handshake mới, **không tự tránh HTTP request** |
| DNS cache | Hostname → IP với TTL | Giảm lookup, **không cache JSON response** |
| HTTP response cache | Status, representation, validators, freshness | Có nếu hit/fresh/allowed |
| Application cache | DTO/aggregated result theo business key | Có nếu hit |
| Reactor `Mono.cache` | Signals của **một Mono instance** | Có thể reuse một kết quả, nhưng không phải HTTP RFC cache |
| Request coalescing/single-flight | Nhiều misses cùng key chia sẻ **một** load đang chạy | Giảm đồng thời; không nhất thiết giữ cache sau load |

**Không dùng cache hit của Caffeine làm bằng chứng RFC 9111 đã được thực thi**, hoặc dùng pool reuse làm bằng chứng một HTTP response được lấy từ cache.

## 3. HTTP cache theo RFC 9111: store, fresh, stale và revalidate

Một HTTP cache có hai nhóm quyết định khác nhau:

1. **Storable?** Response có được phép lưu không?
2. **Reusable?** Tại thời điểm request mới, cache có được phép phục vụ response đã lưu không?

```mermaid
flowchart TD
    A["GET request đến HTTP cache"] --> B{"Có entry với URI/method/Vary hợp lệ?"}
    B -->|"Không"| C["Gửi request đến origin"]
    C --> D{"Response được phép lưu?"}
    D -->|"Có"| E["Lưu status/headers/body/validators"]
    D -->|"Không"| F["Chỉ trả response, không lưu"]
    B -->|"Có"| G{"Entry fresh theo Age / max-age / Expires?"}
    G -->|"Có"| H["Trả cached response"]
    G -->|"Không"| I{"Cho phép serving stale theo policy?"}
    I -->|"Có"| J["Trả stale theo allowance"]
    I -->|"Không"| K{"Có validator?"}
    K -->|"Có"| L["Gửi If-None-Match / If-Modified-Since"]
    L --> M{"304 Not Modified?"}
    M -->|"Có"| N["Cập nhật metadata, dùng stored body"]
    M -->|"Không"| C
    K -->|"Không"| C
```

Sơ đồ khái quát; RFC có những quy tắc chi tiết cho status, request directives, Age, authorization, invalidation, conditional requests và exceptions. Một implementation còn phải bảo vệ cache corruption/partial writes và business trust boundary.

### 3.1. Cacheable không có nghĩa body chắc chắn được lưu

`Cache-Control: public, max-age=60` có thể cho phép một HTTP cache lưu response, **nhưng không buộc mọi client có cache**. Client có thể không bật cache, cache capacity đã đầy, response vượt max object size hoặc request có điều kiện khác ngăn lưu.

### 3.2. Fresh không có nghĩa “dữ liệu đúng tại origin”

Một cached response fresh nghĩa **HTTP caching policy cho phép dùng** mà không liên hệ origin, không phải origin chưa từng thay đổi. Ví dụ giá mới có thể đã cập nhật, nhưng `max-age=60` cho phép client sử dụng bản cũ trong cửa sổ 60 giây. Chọn TTL dựa trên mức độ stale chấp nhận được và correctness requirements.

### 3.3. Stale không có nghĩa “bắt buộc bỏ”

Nếu entry stale có `ETag`, cache có thể revalidate: server trả 304 để tránh tải lại body. Một số policy như `stale-while-revalidate` cho phép dùng stale có giới hạn; nhưng `no-cache` hoặc `must-revalidate` có yêu cầu chặt hơn. Không tự phục vụ stale vô hạn khi mạng lỗi nếu server không cho phép và không có contract out-of-band phù hợp.

## 4. Cache-Control trong response: đọc đúng từng directive

| Response directive | Ý nghĩa theo HTTP | Sai lầm thường gặp |
|---|---|---|
| `public` | Response được đánh dấu có thể lưu ở shared cache nếu các điều kiện khác hợp lệ | Tưởng đảm bảo mọi proxy đã cache |
| `private` | Shared cache không được lưu response theo semantics của directive (có biến thể field-name); private cache có thể | Tưởng nghĩa “không cache ở đâu cả” |
| `no-store` | Cache không được lưu response/request tương ứng theo chuẩn | Tưởng chỉ cần `no-cache` để bảo vệ bí mật |
| `no-cache` | Có thể lưu, nhưng **không được reuse nếu chưa revalidate thành công** | Tưởng không được lưu |
| `max-age=60` | Response có freshness lifetime 60 giây theo tuổi HTTP | Tưởng bắt đầu lại mỗi khi đọc từ cache |
| `s-maxage=30` | Freshness lifetime dành cho **shared caches**; ưu tiên hơn max-age/Expires ở shared | Tưởng áp đồng thời cho mọi private caches |
| `must-revalidate` | Sau khi stale, không phục vụ nếu chưa revalidate thành công | Tưởng bắt buộc revalidate cả khi fresh |
| `proxy-revalidate` | Như must-revalidate nhưng cho **shared caches** | Tưởng mọi client đều phải tuân |
| `immutable` | Extension hữu ích cho tài nguyên có URL version/hash ổn định | Tưởng file không bao giờ cần đổi version |
| `stale-while-revalidate=30` | Extension (RFC 5861): cho dùng stale trong cửa sổ nhất định khi revalidate | Tưởng không cần fetch lại |
| `stale-if-error=60` | Extension (RFC 5861): cho dùng stale có giới hạn khi gặp lỗi | Tưởng áp dù có no-store |
| `must-understand` | Yêu cầu cache hiểu semantics của status theo RFC 9111 | Tưởng tương đương no-store |

**Không trộn ý nghĩa response directives với request directives**. Client gửi `Cache-Control: no-cache` trong **request** để yêu cầu validation/không dùng cached response không được xác minh; server trả `Cache-Control: no-cache` trong **response** để yêu cầu revalidation trước khi reuse.

### 4.1. Chính sách hợp lý cho ba kiểu tài nguyên

```http
# Public catalog image versioned by hash
Cache-Control: public, max-age=31536000, immutable

# Public catalog JSON có thể thay đổi
Cache-Control: public, max-age=30, must-revalidate
ETag: "catalog-v24"

# User-specific order detail/session/credential
Cache-Control: private, no-store
```

Đây là ví dụ **policy đề xuất theo dữ liệu**, không phải mọi API phải dùng cùng TTL. `no-store` không bảo đảm xóa những bản đã bị copy ra bên ngoài; dữ liệu bí mật còn cần authorization, TLS, redaction và storage controls.

### 4.2. Response no-store không tự điều khiển custom @Cacheable

Nếu upstream trả `Cache-Control: no-store` mà service gọi `@Cacheable` rồi lưu DTO, custom application cache **không tự nghe header này** khi DTO đã được deserialize. Việc lưu dữ liệu có thể trái yêu cầu bảo mật/hợp đồng upstream. Với sensitive data, policy ứng dụng phải **tôn trọng dữ liệu/các nghĩa vụ bảo quản** ngay cả khi không dùng một HTTP RFC cache.

## 5. Request Cache-Control và yêu cầu từ caller

Một cache có thể bị điều khiển bởi **request** từ caller:

| Request directive | Ý định |
|---|---|
| `Cache-Control: no-cache` | Không dùng response đã lưu nếu chưa validate |
| `Cache-Control: no-store` | Cache không được lưu request/response theo yêu cầu |
| `Cache-Control: max-age=0` | Chỉ chấp nhận entry có tuổi tối đa 0s, thường dẫn tới revalidation |
| `Cache-Control: max-stale=60` | Có thể chấp nhận response stale đến 60s nếu server policy cho phép |
| `Cache-Control: min-fresh=30` | Muốn response còn ít nhất 30s freshness |
| `Cache-Control: only-if-cached` | Yêu cầu cache không truy cập origin; nếu không đáp ứng thường là 504 |
| `Pragma: no-cache` | Compatibility cho request HTTP/1.0; không thay Cache-Control hiện đại |

Một method `client.get().header("Cache-Control", "no-cache")` **không biến client thành cache**. Header này chỉ có tác dụng khi có cache ở client/gateway và/origin xử lý semantics tương ứng.

### 5.1. Force network không đồng nghĩa “bỏ qua tất cả network caches”

Một số libraries có convenience API FORCE_NETWORK/FORCE_CACHE, nhưng behavior phụ thuộc HTTP cache của thư viện. Origin vẫn có thể nằm sau CDN/proxy với rules riêng. Muốn consistency mạnh, cần API/ETag contract rõ, không chỉ gắn query `?t=timestamp` để phá cache; cache-buster query làm tăng cardinality và có thể che lỗi key/policy.

## 6. Freshness: Date, Age, max-age và Expires

Cache cần phân biệt **thời gian đã trôi qua kể từ response gốc** với **thời điểm entry mới được lưu ở cache này**. RFC 9111 định nghĩa tính `current_age` có xét `Date`, `Age`, request/response transit time và thời gian lưu tại cache.

Một mô hình tư duy đơn giản:

\[
\operatorname{FreshRemaining} \approx
\operatorname{FreshnessLifetime} - \operatorname{CurrentAge}.
\]

Nếu origin trả `Cache-Control: max-age=120`, CDN lưu 90 giây rồi trả response với `Age: 90`, thì private cache/client phía sau **không có thêm 120 giây mới**. Thời gian fresh còn lại khoảng 30 giây, bỏ qua network transit/clock corrections. Cách tính thực tế dùng thuật toán RFC 9111, không chỉ `now - receivedAt`.

### 6.1. Thứ tự chọn freshness lifetime

Đối với response phổ biến:

1. Shared cache có `s-maxage` hợp lệ → dùng `s-maxage`.
2. Nếu có `max-age` hợp lệ → dùng `max-age`.
3. Nếu có `Expires` hợp lệ → xét `Expires - Date` theo quy tắc.
4. Nếu không có explicit freshness, một số responses có thể được heuristic caching theo RFC — tùy status và metadata như `Last-Modified`.
5. Nếu không có thông tin cho phép, không tự suy “mọi GET 200 được cache 5 phút”.

### 6.2. Expires của HTTP response khác Expires của Cookie

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Expires: Fri, 11 Dec 2026 03:10:00 GMT
Set-Cookie: LANG=vi; Path=/; Max-Age=2592000
```

- `Cache-Control: max-age=60` điều khiển **HTTP response freshness** (ưu tiên Expires ở response).
- `Set-Cookie: ... Max-Age=2592000` điều khiển **cookie lifetime**, không phải cache lifetime.
- `Expires` top-level là HTTP cache date; `Expires` nằm **bên trong Set-Cookie** là cookie expiry attribute.
- `Set-Cookie` **không tự làm response noncacheable** theo RFC 9111.

### 6.3. Clock skew và Age

Nếu system clocks của origin/CDN/client lệch nhau, một implementation RFC cache dùng `Date`/`Age` corrections; custom `@Cacheable` TTL cố định không làm tương tự. Time-sensitive data cần test với fake clocks và proxy Age header, không chỉ `Thread.sleep(60000)`.

## 7. ETag và If-None-Match: revalidation không tải lại body

Server phát một validator:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=20
ETag: "product-p42-v8"
Content-Type: application/json

{"id":"p-42","price":129000}
```

Khi entry stale, HTTP cache/client có thể gửi:

```http
GET /v1/products/p-42 HTTP/1.1
If-None-Match: "product-p42-v8"
Accept: application/json
```

Nếu resource representation vẫn khớp, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v8"
Cache-Control: private, max-age=20
Date: Fri, 11 Dec 2026 03:02:00 GMT
```

**304 không có representation body**. Một HTTP cache có stored representation phù hợp có thể cập nhật metadata rồi **trả body đã cache** cho caller theo rules. Nhưng nếu bạn **tự gửi conditional request bằng RestClient/JDK** mà không có response cache, application sẽ nhận status `304` **với body rỗng** và phải tự lấy stored DTO/bytes ở app cache. Không gọi `.body(ProductDto.class)` trên 304 rồi mặc định DTO đã được phục hồi.

```mermaid
sequenceDiagram
    participant S as Business service
    participant C as HTTP cache
    participant O as Origin
    S->>C: GET /products/p-42
    C->>O: GET /products/p-42
    O-->>C: 200 + ETag v8 + body + max-age 20
    C-->>S: 200 + body v8
    Note over C: 20s freshness trôi qua
    S->>C: GET /products/p-42
    C->>O: GET + If-None-Match v8
    O-->>C: 304 Not Modified + metadata
    Note over C: Reuse stored body, update metadata
    C-->>S: 200 + cached body v8
```

### 7.1. Strong và weak ETag

- `ETag: "v8"`: strong validator, hữu ích cho byte-for-byte representation comparisons/Range handling.
- `ETag: W/"v8"`: weak validator, cho biết representations tương đương ngữ nghĩa theo server.
- `If-None-Match` dùng weak comparison cho cache validation theo HTTP semantics.
- `If-Match` thường dùng strong comparison cho optimistic concurrency của write operations.

**Không** nhầm `If-None-Match` phục vụ conditional GET với `If-Match` của optimistic locking trên PUT/PATCH. Cache revalidation không chứng minh một write operation idempotent.

### 7.2. ETag phải tương ứng với representation được trả

Nếu response khác nhau theo `Accept-Language`/`Accept-Encoding`, ETag/`Vary` phải được thiết kế tương thích để không trả sai ngôn ngữ/compression. Nếu API dùng cùng ETag cho nhiều DTO shapes có business semantics khác nhau mà không gắn Vary hoặc endpoint version, client cache có thể tái sử dụng representation sai.

## 8. Last-Modified và If-Modified-Since

Không phải origin nào cũng dùng ETag. Một response có thể trả:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 08 Dec 2026 10:00:00 GMT
Cache-Control: private, max-age=30
```

Khi stale, client gửi:

```http
GET /v1/products/p-42 HTTP/1.1
If-Modified-Since: Tue, 08 Dec 2026 10:00:00 GMT
```

Server có thể trả 304 nếu resource chưa thay đổi kể từ timestamp. `Last-Modified` có độ chính xác thời gian, nên **không chắc phân biệt hai cập nhật trong cùng một giây**; ETag thường tốt hơn khi backend có revision version rõ. Nếu có cả ETag và Last-Modified, HTTP cache thường ưu tiên If-None-Match để validate theo semantics chuẩn.

### 8.1. Không lấy 304 làm lời cam kết dữ liệu toàn cục

Server và cache phải có validator đúng cho **một representation/variant**. Nếu origin không tính ETag sau khi resource thay đổi hoặc proxy cache ghép sai Vary, 304 có thể duy trì dữ liệu cũ lâu hơn dự kiến. Cần test update → new ETag/200 và tình huống 304 đúng.

## 9. Vary: cache key không chỉ là URI

Một server có thể trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
```

HTTP cache cần phân biệt representations theo những **request headers được liệt kê trong `Vary`**. Một `GET /catalog` với `Accept-Language: vi` không được dùng nhầm representation tiếng Anh của `Accept-Language: en` khi response yêu cầu Vary tương ứng.

| Vary | Biến thể cần xét | Điểm dễ sai |
|---|---|---|
| `Accept-Encoding` | gzip/br/identity | Dùng compressed body sai |
| `Accept-Language` | vi/en/... | Trả sai locale |
| `Accept` | application/json, vendor media | Sai content negotiation |
| `Origin` | CORS-related response variant | Dùng lại Allow-Origin sai |
| `Cookie` | Cookie-dependent representations | Key rủi ro/cao cardinality; cần isolation và no-store khi riêng tư |
| `Authorization` | Auth-dependent variant | Không thay yêu cầu shared-cache authorization |
| `Vary: *` | Không thể match một request mới để reuse | Không coi như wildcard “match all” |

### 9.1. Vary không tự giải quyết multi-tenant cache leakage

Ngay cả khi server trả `Vary: Authorization`, shared-cache requirements và lưu dữ liệu nhạy cảm vẫn phải được kiểm. Nếu logic ứng dụng có `@Cacheable(key="#productId")`, annotation **không biết Vary** và vẫn có thể trả nhầm product variant theo locale/user.

### 9.2. URI normalization và query order

HTTP cache key thường dựa trên target URI cùng method/`Vary` theo HTTP semantics. Một application cache tự viết cần định nghĩa rõ:
- Host/scheme/port/base path version; không dùng path đơn thuần nếu có nhiều partners.
- Query parameters có ảnh hưởng representation, ví dụ `currency`, `locale`, `includeDeleted`.
- Thứ tự query parameters có hay không có ngữ nghĩa theo upstream; **không tự sort khi API xử lý thứ tự**.
- Identity/tenant/entitlements khi representation private.
- API version, feature flags hoặc schema version ảnh hưởng DTO shape.

“Cùng productId” chưa đủ để khẳng định cùng dữ liệu.

## 10. HTTP cache bảo vệ Authorization và Cookie thế nào?

HTTP caching có quy tắc đặc biệt đối với shared caches khi request chứa `Authorization`. Theo RFC 9111 `3.5`, shared cache **không được dùng cached response tới một request có Authorization** cho request tiếp theo, trừ khi có response directive cho phép shared caching (ví dụ `public`, `s-maxage` hoặc `must-revalidate` theo điều kiện RFC).

Điều này là **rào chắn của HTTP shared cache**; nó không tự áp lên Caffeine `Cache<String,OrderDto>` của bạn.

### 10.1. Cookie và Set-Cookie khác với Authorization về quy tắc HTTP cache

- Request `Cookie` **không tự tương đương** `Authorization` theo RFC shared-cache exception rule.
- Response `Set-Cookie` **không tự cấm** response được cache (RFC 9111 `7.3`).
- Một CDN/reverse proxy tùy cấu hình có thể cache trang mang Cookie hoặc response Set-Cookie nếu directives và behavior cho phép.
- Dữ liệu cá nhân/session/credential nên có `Cache-Control: private, no-store` và shared-cache rules rõ.
- Nếu HTML personalized hoặc API riêng user bị đánh dấu `public`, nguy cơ cache leak rất lớn.

### 10.2. Private HTTP cache trong service nhiều users

Một “private cache” theo HTTP nhằm dành cho **một user agent**. Nếu một HTTP client/cache instance bên trong multi-tenant Java service được dùng chung cho nhiều người, thì “private” của HTTP library **không tự thành private của từng user nghiệp vụ**.

**Không** cache authenticated API responses trên một HTTP cache chung nếu chưa có proof isolation theo user/tenant, authorization context và storage. Cách bảo thủ: disable HTTP cache cho APIs nhạy cảm và dùng per-identity application cache có key/permissions rõ, hoặc không cache.

### 10.3. Cache-Control không phải authorization

Nếu user A có quyền xem đơn hàng ở t=0, quyền đó bị thu hồi ở t=10, nhưng ứng dụng cache DTO 5 phút mà không kiểm quyền lại, user A có thể tiếp tục nhận dữ liệu. Cache hit phải tuân theo **authorization policy hiện tại**; hoặc key/cache invalidation phải bao gồm permission version và revocation SLA.

## 11. HTTP statuses và methods được cache thế nào?

| HTTP status/method | Caching theo chuẩn | Lưu ý |
|---|---|---|
| `GET 200 OK` | Trường hợp phổ biến nhất | Cần storage/freshness eligibility |
| `GET 301/308` | Có thể cache redirects theo rules | Cẩn thận destination/trust boundary |
| `GET 404 Not Found` | Có thể cacheable/heuristically cacheable | Negative-cache TTL phải ngắn nếu resource sắp xuất hiện |
| `GET 410 Gone` | Có thể cacheable | Không đồng nghĩa mọi service nên giữ lâu |
| `GET 206 Partial Content` | Có rule riêng cho partial representations | ETag/range combination phức tạp |
| `GET 304 Not Modified` | Response revalidation không mang body | Cập nhật stored metadata |
| `HEAD 200` | Có HTTP semantics liên quan stored GET response | Không tự lấy lại body từ HEAD |
| `POST 200` | HTTP semantics có **điều kiện đặc biệt** để cache được | Không mặc định mọi client cache POST |
| `PUT/PATCH/DELETE` | Unsafe methods có khả năng invalidation | Không phục vụ write từ cache như GET |

HTTP caching không chỉ “GET 200”; RFC cho phép cả 404, redirect, một số POST responses và partial content với constraints. Nhưng một client implementation có thể **chỉ hỗ trợ subset**. Đừng ép HTTP caching cho POST payment/update vì “header max-age có sẵn”.

### 11.1. Negative caching 404

Một `GET /products/new-sku` trả 404 và được lưu 10 phút. Sau 2 phút, đối tác tạo product mới nhưng client vẫn nhận 404 fresh. Đây là **negative cache staleness**. Với product discovery liên tục cập nhật, negative TTL thường cần ngắn hoặc invalidation event. Với security/authorization errors, tránh cache 401/403 một cách chung chung vì privileges/token có thể thay đổi.

### 11.2. Unsafe methods và invalidation

HTTP caches cần xử lý invalidation theo RFC khi requests với unsafe methods nhận non-error response trong điều kiện phù hợp. Nhưng application cache không tự nhận biết `POST /products` đã làm GET DTO stale; cần explicit `@CacheEvict`/event/invalidate version.

### 11.3. “POST không bao giờ được cache” là quy tắc sai ở mức RFC

Một số client HTTP cache chọn không cache POST thực tế; nhưng RFC 9110 cho phép POST responses có caching theo **explicit freshness và điều kiện thích hợp**. Phân biệt **khả năng của giao thức** với **giới hạn của library**. Không dùng HTTP response cache như một công cụ idempotency cho thanh toán/đặt hàng.

## 12. Serving stale: dùng khi nào và rủi ro gì?

`RFC 5861` đưa hai extension phổ biến:

```http
Cache-Control: public, max-age=60,
               stale-while-revalidate=30,
               stale-if-error=120
```

- Trong 60 giây đầu: bản cache có thể được dùng khi fresh.
- Trong cửa sổ stale-while-revalidate có giới hạn: cache được phép phục vụ bản stale khi thực hiện revalidation phù hợp.
- Trong cửa sổ stale-if-error được cho phép: có thể dùng stale khi lỗi thích hợp xảy ra.

**Không** mặc định mọi Apache/OkHttp/CDN library hỗ trợ các directives này đầy đủ. Cần test ở cache cụ thể. `must-revalidate`/`no-cache` và yêu cầu policy khác có thể cấm serving stale; hiểu precedence và RFC extension trước khi cấu hình.

### 12.1. Stale catalog khác stale quyền truy cập

Một public catalog description stale 20 giây có thể chấp nhận được. Nhưng cached “account disabled=false” hoặc “order paid=false” stale có thể gây hậu quả lớn. Chọn theo:

- Maximum tolerated staleness của business field.
- Data sensitivity và authorization.
- Đối tác có cung cấp validators/invalidation events không.
- Expected origin outage duration.
- Fallback có cần ghi nhãn “stale” cho người sử dụng không.
- Audit/reconciliation khi data bị stale.

Không bật stale-if-error toàn cục cho mọi endpoint chỉ để giảm 5xx.

## 13. Cache key: HTTP key và business key là hai bài toán khác

Một HTTP response cache thường dùng target URI, method và request header fields do `Vary` chỉ định để phân biệt representations. Một application cache có thể cache **đối tượng đã được tổng hợp** từ nhiều endpoints và cần key theo business context.

Ví dụ API:

```text
GET /v1/prices/p-42?currency=VND
Authorization: Bearer [tenant A]

GET /v1/prices/p-42?currency=USD
Authorization: Bearer [tenant B]
```

Nếu application cache key chỉ là `productId=p-42`, kết quả có thể sai **currency, tenant, price-list, quyền truy cập**, dù HTTP origin có trả `Cache-Control: private, no-store`.

### 13.1. Thiết kế key theo bất biến nghiệp vụ

| Dữ liệu | Những phần của key có thể bắt buộc |
|---|---|
| Public catalog item | `partnerId, productId, apiVersion, locale` |
| Public FX quote | `baseCurrency, quoteCurrency, quoteTimeWindow/source` |
| Tenant-specific price | `partnerId, tenantId, productId, priceListVersion, currency` |
| User-specific order | `tenantId, authorizedUserId, orderId, permissionVersion` — hoặc **không cache** |
| Feature flags | `tenantId, environment, featureSetVersion` |
| Search result | `normalizedQuery, filters, sort, page, tenantId, entitlement` |
| Localization | `resourceId, language, translationVersion` |

**Không đưa raw bearer token, cookie SID, private access key hoặc PII vào cache key/logs** chỉ để “phân biệt users”. Sử dụng internal opaque authenticated principal/tenant IDs và policy version từ trusted context, có encryption/access control nếu cache key còn nhạy cảm.

### 13.2. Stale permission là một lỗi correctness và security

Một user mất quyền `read-orders` nhưng cache key không đổi theo quyền có thể vẫn nhận dữ liệu. Giải pháp tùy hệ thống: không cache data nhạy cảm, kiểm authorization **trước mỗi hit**, invalidate theo permission change event, hoặc gắn permission version vào key. Không coi TTL 60 giây là thay thế cho yêu cầu thu hồi quyền tức thì.

### 13.3. Key collision do tự ghép chuỗi

Sai:

```java
String key = tenantId + productId;  // ("ab","c") == ("a","bc")
```

Tốt hơn dùng typed composite key:

```java
record ProductCacheKey(
    String partnerId,
    String tenantId,
    String productId,
    String currency,
    long priceListVersion) {
}
```

Record có `equals/hashCode` theo từng field. Với Redis, xây serialization key rõ có version, namespace, escaping/encoding, tránh collision và không để tenant input tạo Redis key kiểu wildcard xóa dữ liệu của tenants khác.

## 14. Bảng năng lực của từng client: HTTP caching có mặc định không?

| Client / layer | HTTP response cache mặc định? | Cách dùng cache | Điều cache hiểu |
|---|---|---|---|
| **JDK `java.net.http.HttpClient` Java 17** | **Không** | Dùng cache phía proxy hoặc tự xây application/conditional cache | Không tự xử lý toàn RFC 9111 |
| **Spring `RestClient`** | **Không ở abstraction** | Dùng backend HTTP client có caching hoặc Spring Cache | Phụ thuộc backend; Spring Cache là business method cache |
| **Spring `RestTemplate`** | **Không ở abstraction** | Request factory/backend hoặc Spring Cache | Phụ thuộc backend |
| **Spring `WebClient` / Reactor Netty** | **Không có general HTTP response cache mặc định** | Tạo application/reactive cache, sử dụng proxy/CDN | `Mono.cache` **không** là RFC HTTP cache |
| **Apache HttpClient 5 classic** | **Không ở ordinary `HttpClients.createDefault()`** | Thêm `httpclient5-cache` và `CachingHttpClients`/builder | HTTP headers, validation và HTTP caching semantics theo implementation |
| **OkHttp 4/5** | **Không khi chưa cấu hình Cache** | `new Cache(directory, maxSize)` rồi `new OkHttpClient.Builder().cache(...)` | HTTP cache policy/conditional revalidation theo implementation |
| **Spring `@Cacheable`** | Không phải HTTP cache | CacheManager/Caffeine/Redis | Method key, value và provider TTL |
| **Reactor `Mono.cache(ttl)`** | Không phải HTTP cache | Cache last signals trong một publisher instance | TTL signals, kể cả error/empty (theo overload) |
| **CDN / reverse proxy / gateway** | Tùy hạ tầng | Cache rules tại proxy | HTTP cache directives/variants tùy implementation |
| **Browser HTTP cache** | Có theo browser settings/policy | Tự động theo web fetch | HTTP semantics + browser privacy/security policies |

**Không có công thức “thêm Cache-Control vào GET là Spring tự cache”.** Nếu một RestClient sử dụng Apache caching transport, việc cache hoạt động là do **Apache caching layer**. Nếu một WebClient method được bọc `@Cacheable`, đó là **application cache**, không phải một cache biết HTTP `Vary/304`.

### 14.1. “Hỗ trợ cache” có nhiều mức

Một client có thể hỗ trợ:

1. **Gửi headers cache-control/conditional** — hầu như mọi HTTP client đều làm được.
2. **Tự động lưu/reuse response theo HTTP RFC** — chỉ khi có caching layer phù hợp.
3. **Tự động gửi If-None-Match và merge 304** — tính năng HTTP cache cụ thể, không có trong mọi client.
4. **Application object caching** — dùng library/method wrappers, không tự hiểu RFC.
5. **Cache offline/stale-if-error** — tùy API, policy và có thể không support extension.

Khi đánh giá thư viện, xác nhận **mức nào** và với **phiên bản nào**, không chỉ câu marketing “supports caching”.

## 15. JDK HttpClient 17: không có HTTP response cache tích hợp

`java.net.http.HttpClient` cho phép tạo requests có headers `If-None-Match`, `Cache-Control` và đọc `ETag`/`Age`. Nhưng Java 17 `HttpClient.Builder` không cung cấp `cache(...)` hoặc `cacheDirectory(...)` tương đương OkHttp.

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://catalog.partner.example.invalid/v1/products/p-42"))
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());

String cacheControl = response.headers()
    .firstValue("Cache-Control").orElse("");

String etag = response.headers()
    .firstValue("ETag").orElse("");
```

Đọc được `Cache-Control` hoặc `ETag` **không làm request được cache**. Gọi `client.send(request, ...)` lần nữa có thể thực hiện một HTTP exchange nữa ngay cả khi server trả `max-age=3600`.

### 15.1. ResponseCache của java.net không tự gắn vào java.net.http

`java.net.ResponseCache`/`URL.openConnection()` là API của kiến trúc `URLConnection` truyền thống. Không mặc định `ResponseCache.setDefault(...)` sẽ biến Java 17 `java.net.http.HttpClient` thành HTTP response cache chuẩn. Đây là hai client families khác nhau, có cấu hình và lifecycle riêng.

### 15.2. Những lựa chọn phù hợp với JDK

- **Không cache:** dùng khi dữ liệu riêng tư, thay đổi nhanh hoặc chưa có invalidation contract.
- **Gửi conditional requests thủ công:** lưu body/ETag/Last-Modified trong application store và xử lý 304.
- **Application cache:** Spring Cache/Caffeine/Redis quanh lời gọi `HttpClient` với key/TTL/invalidation rõ.
- **Network HTTP cache:** dùng proxy/CDN được kiểm soát và không có bypass.
- **Chuyển sang client có built-in caching layer:** Apache HC5 `httpclient5-cache` hoặc OkHttp Cache khi HTTP semantics tự động là yêu cầu chính.

**Không** đổi HTTPS URI thành IP literal hoặc bỏ TLS verification chỉ để cố làm HTTP cache hit.

## 16. JDK HttpClient: conditional GET thủ công với ETag

Ví dụ này minh họa **một tài nguyên cố định** `/products/p-42`. Nó không phải HTTP cache engine tổng quát, không parse full Cache-Control/Vary/Age và không dùng cho dữ liệu nhiều tenants.

```java
record ProductDto(String id, long price) {}

record StoredProduct(ProductDto value, String etag) {}

final class ConditionalCatalogReader {
    private final HttpClient client;
    private final ObjectMapper mapper;
    private StoredProduct stored; // demo single-thread only

    ConditionalCatalogReader(
            HttpClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    ProductDto read() throws IOException, InterruptedException {
        URI uri = URI.create(
            "https://catalog.partner.example.invalid"
            + "/v1/products/p-42");

        HttpRequest.Builder request = HttpRequest.newBuilder(uri)
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(5))
            .GET();

        if (stored != null &&
                stored.etag() != null &&
                !stored.etag().isBlank()) {
            request.header(
                "If-None-Match", stored.etag());
        }

        HttpResponse<String> response = client.send(
            request.build(),
            HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 304) {
            if (stored == null) {
                throw new IOException(
                    "304 without stored representation");
            }
            return stored.value();
        }

        if (response.statusCode() == 200) {
            ProductDto value = mapper.readValue(
                response.body(), ProductDto.class);
            String etag = response.headers()
                .firstValue("ETag").orElse(null);
            stored = new StoredProduct(value, etag);
            return value;
        }

        throw new IOException(
            "Unexpected HTTP " + response.statusCode());
    }
}
```

Code dùng Jackson `ObjectMapper` và Java record, không hoàn chỉnh cho production vì:

- `stored` chỉ có **một** entry; không an toàn khi dùng cho hai resources/tenants.
- Không xét `Cache-Control: no-store`, `private`, `Age`, `Vary`, `Expires` hoặc content negotiation.
- Không merge caching metadata từ 304 theo RFC 9111.
- Không đồng bộ khi concurrent callers/race; nhiều requests có thể cùng revalidate.
- Không có policy cho 404, 401/403, errors, redirects, timeout hay size limits.
- Không có durable/secure persistence.
- Cần server-side ETag đúng contract và đúng representation.

**Mục đích duy nhất:** thấy rõ **304 trả body rỗng** và chính application phải giữ `stored.value()` để phục hồi DTO nếu không có HTTP cache layer. Đối với nhu cầu production, hãy dùng cache library phù hợp hoặc thực hiện full HTTP semantics với tests, không mở rộng sơ sài record trên thành shared cache.

### 16.1. If-Modified-Since cũng là một lựa chọn

Nếu upstream chỉ phát `Last-Modified`, lưu timestamp đó và gửi `If-Modified-Since` trong request sau; nếu 304, lấy body từ store. Đừng tự lấy local last-request time thay `Last-Modified` của origin: timestamp đó có ngữ nghĩa khác.

### 16.2. Conditional GET không giống application TTL

Adapter trên **luôn gửi network request** để xác nhận ETag, nên nó giảm response bytes nhưng không giảm số calls. Nếu business cho phép TTL 30 giây, có thể kết hợp cache freshness trước bước revalidation: trong cửa sổ fresh, trả DTO không gọi mạng; sau đó conditional GET. Khi kết hợp, phải quy định precedence với upstream `Cache-Control` và security policy.

## 17. Apache HttpClient 5: cần module caching riêng

Apache HttpClient classic thông thường không tự cache responses. Apache cung cấp module **`httpclient5-cache`** với `CachingHttpClients`/`CachingHttpClientBuilder`:

```xml
<!-- Dependencies minh họa; dùng cùng Apache HttpClient BOM/version -->
<dependency>
  <groupId>org.apache.httpcomponents.client5</groupId>
  <artifactId>httpclient5-cache</artifactId>
</dependency>
```

Trong Maven project, version phải được quản lý bởi dependency management/BOM tương ứng; nếu không có, thêm **cùng major/minor phù hợp với httpclient5**. Không trộn `org.apache.httpcomponents:httpclient` 4.5 với `httpclient5-cache` 5.x.

### 17.1. CachingHttpClients tạo client HTTP cache-capable

```java
CloseableHttpClient cachingHttp =
    CachingHttpClients.createMemoryBound();

HttpGet get = new HttpGet(
    "https://catalog.partner.example.invalid"
    + "/v1/products/p-42");

String json = cachingHttp.execute(get, response -> {
    if (response.getCode() != 200) {
        throw new IOException(
            "Unexpected status " + response.getCode());
    }
    return EntityUtils.toString(
        response.getEntity(),
        StandardCharsets.UTF_8);
});
```

`CachingHttpClients.createMemoryBound()` là shortcut cho **in-memory HTTP response cache**. `CachingHttpClients.createFileBound(File)` có filesystem-bound variant. Dù builder hỗ trợ HTTP caching, **chỉ response đủ điều kiện** mới được lưu, và việc có cache object không bảo đảm request thứ hai luôn hit.

`CloseableHttpClient` cần được đóng theo application lifecycle (Spring Bean `destroyMethod="close"` hoặc try-with-resources trong job). `EntityUtils` phải được dùng với đúng package Apache HttpCore5; response handler xử lý resource closure. Hãy thêm timeout/proxy/TLS/pool settings theo SLO.

### 17.2. Tùy biến builder và vị trí cache

```java
File cacheDir =
    new File("/var/cache/partner-public-http");

CloseableHttpClient cachingHttp =
    CachingHttpClients.custom()
        .setCacheDir(cacheDir)
        .disableRedirectHandling()
        .build();
```

Đây là ví dụ sử dụng `org.apache.hc.client5.http.impl.cache.CachingHttpClients` (Apache caching module). `setCacheDir` chỉ được dùng với directory có ownership, permissions, quota, cleanup và isolation phù hợp. Đừng chia cùng một directory giữa những processes khác nhau nếu implementation không bảo đảm multi-process locking.

Nếu cần chính sách object size/storage/validation cụ thể, Apache có `CacheConfig` và `CachingHttpClientBuilder.setCacheConfig`/`setHttpCacheStorage`; kiểm API của **version đang dùng**. Không tự suy dự án có disk cache chỉ vì có dependency `httpclient5-cache`; chính instance phải được dựng từ caching builder/shortcut.

**Quan trọng về phạm vi:** `CacheConfig` của Apache HttpClient 5 mặc định xem caching module là **shared cache** (`sharedCache=true`), nên thông thường không lưu response mang `Cache-Control: private` hoặc request có `Authorization` nếu thiếu điều kiện cho phép. Chỉ chuyển sang private-cache mode khi client/cache thực sự thuộc **một logical user**; trong gateway đa tenant, đổi cờ này trên một singleton cache có thể khiến dữ liệu riêng bị chia sẻ sai. Kiểm cấu hình `CacheConfig.isSharedCache()`/builder theo đúng Apache version.

### 17.3. Một connection pool khác một HTTP cache

`HttpClients.createDefault()` giữ/reuse connections nhưng không tự lưu HTTP responses. `CachingHttpClients...` thêm caching execution layer phía trên HTTP network exchange. Connection pool controls còn cần cho cache misses và revalidations; cache hits vẫn cần count/metrics riêng.

## 18. Apache cache trong Spring RestClient

`RestClient` có thể dùng `HttpComponentsClientHttpRequestFactory` bọc một Apache caching client:

```java
@Configuration(proxyBeanMethods = false)
class CatalogHttpConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient publicCatalogCachingClient() {
        return CachingHttpClients.createMemoryBound();
    }

    @Bean
    RestClient catalogRestClient(
            @Qualifier("publicCatalogCachingClient")
                CloseableHttpClient apache) {

        return RestClient.builder()
            .baseUrl(
                "https://catalog.partner.example.invalid")
            .requestFactory(
                new HttpComponentsClientHttpRequestFactory(
                    apache))
            .build();
    }
}
```

`RestClient` vẫn trả `ProductDto` qua message converters, nhưng HTTP response caching được thực thi **bên trong Apache transport**. Khi entry fresh và allowed, request có thể được phục vụ từ cache; khi stale và có validator, Apache caching layer có thể revalidate. Spring `RestClient` **không tự biết** đây là một hit nếu bạn chỉ đo REST method invocations.

**Chỉ dùng cấu hình này cho public catalog hoặc data đã được xét cache policy.** Một singleton Apache cache trong multi-tenant integration gateway có thể là một HTTP “private cache” ở cấp JVM, **không phải per-user**. Không bật chung cho authenticated personalized APIs mà không có isolation/behavior tests đầy đủ.

### 18.1. Tương tác với Spring Boot auto-configuration

Spring Boot có thể cung cấp `RestClient.Builder` được customizers/observability/proxy/timeout áp sẵn. Nếu bạn tự tạo `RestClient.builder()`, có thể bỏ qua những customizations của Boot. Khi gắn `RestClientSsl.fromBundle(...)` sau custom request factory, Boot có thể **thay request factory** đã cấu hình, khiến caching layer biến mất.

Một production configuration phải xác nhận cùng lúc:

- RestClient dùng **đúng Apache caching instance**.
- TLS/mTLS/hostname verification đúng.
- HTTP proxy/egress policy và DNS resolver đúng.
- Connection pool, timeouts, retry/redirect settings đúng.
- Observation/tracing và error handling vẫn hoạt động.
- Cache store cách ly và capacity/expiry policy đúng.

Test phải đếm **HTTP calls tại server stub** chứ không chỉ đếm `RestClient.get()` calls.

### 18.2. Không gắn caching transport cho toàn bộ service

Sai thiết kế: một `@Bean RestClient` có Apache caching cache dùng cho **mọi partner endpoints**, cả `/session/login`, `/orders/me`, `/admin`. Tốt hơn tạo clients và cache policy riêng:

```text
PublicCatalogRestClient  -> Apache caching transport, public-only
OrdersRestClient         -> No HTTP response cache, per-user auth
PaymentRestClient        -> No cache, strict idempotency/timeout
MetadataRestClient       -> Explicit business cache with validation
```

Một response `no-store` sẽ được một compliant HTTP cache tôn trọng, nhưng không nên để toàn bộ security model phụ thuộc partner headers luôn được set đúng.

## 19. OkHttp: disk HTTP cache được bật tường minh

OkHttp có `okhttp3.Cache` và `OkHttpClient.Builder.cache(Cache)`. Không truyền `Cache` thì client không có automatic HTTP response caching, dù origin trả max-age.

Ví dụ Java OkHttp 4.x:

```java
File cacheDir = new File(
    "/var/cache/okhttp-public-catalog");

long cacheBytes = 64L * 1024 * 1024;

Cache cache = new Cache(
    cacheDir, cacheBytes);

OkHttpClient client = new OkHttpClient.Builder()
    .cache(cache)
    .followRedirects(false)
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(5))
    .build();

Request request = new Request.Builder()
    .url("https://catalog.partner.example.invalid/v1/products/p-42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException(
            "HTTP " + response.code());
    }

    String json = Objects.requireNonNull(
        response.body()).string();

    // Decode json bằng Jackson/Gson/Kotlin serialization.
}
```

`Cache` ghi responses hợp lệ xuống disk và có size limit. Production phải quản lý lifecycle `cache.close()` khi shutdown, quyền thư mục, capacity, journaling và không để hai cache instances dùng cùng directory đồng thời nếu library không hỗ trợ. `OkHttpClient` có thể dùng lại cho nhiều requests; không tạo client/cache/directory mới ở mỗi call.

### 19.1. Mức độ hit từ response metadata

OkHttp có thể cung cấp:

```java
try (Response response =
         client.newCall(request).execute()) {

    Response fromCache = response.cacheResponse();
    Response fromNetwork = response.networkResponse();

    boolean cacheWasInvolved = fromCache != null;
    boolean networkWasUsed = fromNetwork != null;

    // fromCache != null, fromNetwork == null: cache-only hit.
    // Cả hai != null: conditional validation/combined response.
    // network != null, cache == null: network response.
}
```

Đây là tín hiệu hữu ích trong test/observability, không nên log raw cache content hay serialized Response object. Metrics nội bộ còn có `cache.hitCount()`, `networkCount()`, `requestCount()` tùy phiên bản API.

### 19.2. Cache-Control request cho offline/force refresh

OkHttp có `CacheControl.FORCE_CACHE` và `CacheControl.FORCE_NETWORK` (theo Java-facing API/version) để chọn hành vi:

```java
Request cacheOnly = request.newBuilder()
    .cacheControl(CacheControl.FORCE_CACHE)
    .build();
```

Khi không có entry phù hợp mà request chỉ cho cached response, cache có thể trả `504 Unsatisfiable Request (only-if-cached)` theo implementation. Đó không phải lỗi upstream 504; phân biệt trong metrics.

**Không** dùng `FORCE_CACHE` để vượt `no-store` hoặc auth isolation. Các chính sách của HTTP caching vẫn áp theo implementation; không có bảo đảm stale response luôn được phục vụ nếu server cấm.

### 19.3. OkHttp caching khác app DTO cache

OkHttp lưu **response bytes và HTTP metadata**. Nếu bạn còn bọc lời gọi bằng Caffeine `ProductDto` TTL 10 phút, một DTO hit sẽ **bỏ qua toàn bộ** HTTP caching layer, kể cả HTTP ETag đã stale. Hai caches chồng nhau có thể có freshness và invalidation lệch nhau; cần một **owner consistency** rõ.

### 19.4. User-specific data và cache directory

Disk HTTP cache là một storage boundary. Nếu nhiều user accounts dùng cùng client/cache directory, **không** cho phép private responses của A bị tái sử dụng bởi B, kể cả khi cả hai dùng cùng URI. Với authenticated operations, dễ kiểm chứng nhất là không bật caching HTTP trên client chứa user-bound credentials hoặc cache riêng đúng identity với policy test rõ ràng.

## 20. Spring WebClient: mặc định không có general RFC HTTP cache

Spring `WebClient` kết hợp exchange filters, codecs và `ClientHttpConnector` như Reactor Netty. API `WebClient.get().retrieve()` không tự lưu body của `200 max-age=60` và không tự merge `304` qua một response cache chuẩn.

```java
WebClient catalog = WebClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .build();

Mono<ProductDto> first = catalog.get()
    .uri("/v1/products/{id}", "p-42")
    .retrieve()
    .bodyToMono(ProductDto.class);
```

Đây thường là **cold publisher**: mỗi subscription tạo HTTP exchange mới, nếu không có một tầng proxy/cache khác và không cache publisher. Cùng cấu hình URI không tự làm `first` phát lại kết quả giữa hai subscriptions.

### 20.1. Reactor Mono.cache(Duration) là memoization signal

```java
Mono<ProductDto> memoized = catalog.get()
    .uri("/v1/products/{id}", "p-42")
    .retrieve()
    .bodyToMono(ProductDto.class)
    .cache(Duration.ofSeconds(30));
```

Nếu nhiều subscribers subscribe **cùng `memoized` object** trong 30 giây, một signal được cache/replay; nếu source gặp lỗi, `Mono.cache(Duration)` cũng có thể cache/replay **error** tới khi TTL hết; completion rỗng cũng có thể được cache.

Điểm rất quan trọng:

- `memoized` là **một publisher instance**, không phải một map toàn cục theo URL.
- Nếu method `getProduct(String id)` dựng `new Mono.cache(...)` **mỗi lần gọi**, cache có thể không được reuse giữa method calls.
- `Mono.cache` không đọc `Cache-Control`, `ETag`, `Age` hoặc `Vary`; TTL là từ code.
- `Mono.cache` tạo hot/replaying source theo subscription; in-flight load có thể **không bị hủy** chỉ vì subscriber đầu cancel (theo Reactor semantics).
- Không cache một `Mono` trả **user-specific DTO** rồi chia sẻ giữa users.
- Không cache `ClientResponse` hoặc pooled `DataBuffer` raw; nên cache **immutable decoded DTO** với lifetime/ownership rõ.

### 20.2. Dùng Mono.defer không tạo cache tự động

`Mono.defer(() -> catalog.get()...bodyToMono(...))` cho phép tạo lại pipeline theo subscription; nó **không** tự cache HTTP response. Nếu cần per-ID cache lâu dài, có thể dùng Caffeine asynchronous cache/Redis cache và compose reactive flows, nhưng phải xác định concurrency, invalidate, TTL và error caching.

### 20.3. Flux.cache và dữ liệu streaming

`Flux.cache()` có thể giữ lại **nhiều signals** theo history/time bounds và có rủi ro memory nếu stream lớn. Không dùng `Flux<DataBuffer>.cache()` cho tải tệp hàng trăm MiB: pooled buffers/ownership, heap/direct memory và cancellation có thể sai. Với download large files, stream tới disk/object store và cache **file reference/checksum** theo ứng dụng nếu cần.

## 21. WebClient conditional GET: chọn một tầng làm chủ storage

Có thể dùng `exchangeToMono` để đọc status và ETag:

```java
Mono<ProductDto> readConditionally(
        WebClient client,
        String id,
        String previousEtag,
        ProductDto previousValue) {

    return client.get()
        .uri("/v1/products/{id}", id)
        .headers(headers -> {
            if (previousEtag != null) {
                headers.setIfNoneMatch(previousEtag);
            }
        })
        .exchangeToMono(response -> {

            if (response.statusCode().value() == 304) {
                if (previousValue == null) {
                    return response.releaseBody()
                        .then(Mono.error(
                            new IllegalStateException(
                                "304 without prior body")));
                }
                return response.releaseBody()
                    .thenReturn(previousValue);
            }

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(ProductDto.class);
            }

            return response.createException()
                .flatMap(Mono::error);
        });
}
```

**Lưu ý:** code chỉ minh họa cách xử lý **304 với stored body** và release response body. Nó không cập nhật ETag, Date, Age, freshness metadata hoặc bảo vệ key/user/tenant; giá trị `previousEtag`/`previousValue` phải đến từ cache entry **của đúng resource/identity**. Để dùng production:

1. Store chứa `(key, value, etag, lastModified, freshness, receivedAt, version)`.
2. Trước gọi HTTP, kiểm fresh và authorization/invalidation policy.
3. Khi stale, conditional GET theo validator tương ứng.
4. Với 304, merge metadata và gia hạn freshness theo **hợp đồng/RFC**.
5. Với 200, parse body mới, kiểm cacheability và replace entry atomically.
6. Với 401/403/404/5xx, xử lý đúng error/negative-cache/stale policy, không trả dữ liệu user khác.
7. Giới hạn concurrent refresh, cancellation, body size và retry.

Nếu không muốn tự xây HTTP semantics phức tạp, chọn **application cache có TTL đơn giản và business invalidation** cho một tập DTO public hoặc dùng HTTP caching layer ở gateway.

## 22. Spring Cache: @Cacheable lưu kết quả phương thức

`@EnableCaching` + `@Cacheable` của Spring hoạt động ở **method interception**, không tự hiểu HTTP caching headers. Một method public catalog:

```java
@Configuration(proxyBeanMethods = false)
@EnableCaching
class CatalogCacheConfiguration {}

@Service
class CatalogService {
    private final RestClient restClient;

    CatalogService(
            @Qualifier("catalogRestClient")
            RestClient restClient) {
        this.restClient = restClient;
    }

    @Cacheable(
        cacheNames = "publicCatalogProducts",
        key = "#productId",
        sync = true)
    public ProductDto product(String productId) {
        return restClient.get()
            .uri("/v1/products/{id}", productId)
            .retrieve()
            .body(ProductDto.class);
    }
}
```

**Giả định:** phương thức phục vụ **public product representation có cùng nội dung cho mọi callers**, và `CacheManager` đã được cấu hình TTL/size phù hợp. `sync=true` yêu cầu cache provider hỗ trợ phối hợp load cùng key; không bảo đảm single-flight **giữa nhiều JVM pods**.

Nếu sản phẩm có giá/locale/entitlements theo tenant, **key này sai**. Cần typed business key hoặc phương thức nhận tham số đầy đủ.

### 22.1. Caffeine/Redis mới quyết định TTL thực tế

`@Cacheable` không có `max-age`/`expiresAfter` generic riêng tương đương HTTP `Cache-Control`. TTL/eviction nằm ở provider/cache configuration, hoặc custom logic của app. Chỉ thêm annotation **không có nghĩa cache sẽ expire sau upstream max-age**.

### 22.2. Self-invocation là bẫy AOP

Nếu `CatalogService.product()` được gọi từ một method khác **trong cùng object** bằng `this.product(id)`, Spring proxy-based cache advice có thể không chạy; không có cache hit. Gọi qua bean/proxy được quản lý hoặc tách facade/load service đúng architecture. Test phải đếm actual HTTP calls, không chỉ method invocation count.

### 22.3. Cache null, exceptions và negative outcomes có policy khác

Spring Cache có behavior provider-specific cho null/empty values; exceptions thường không được lưu theo đường `@Cacheable` sync thông thường, nhưng reactive/provider behavior có caveats. Không tự cache `401/403` user-bound, các transient 503 hoặc business invalid states như thành công. Nếu cache 404, định nghĩa negative TTL ngắn và invalidation rõ.

## 23. Spring Boot + Caffeine: cấu hình application cache bounded

Thêm dependency `spring-boot-starter-cache` và `com.github.ben-manes.caffeine:caffeine` tương thích BOM. Spring Boot 3.x có thể auto-configure `CaffeineCacheManager` khi dependency và `@EnableCaching` phù hợp:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - publicCatalogProducts
    caffeine:
      spec: maximumSize=2000,expireAfterWrite=30s
```

**Đây là TTL và size của application cache**: tối đa khoảng 2.000 entries trong process (theo Caffeine policy), expire-after-write 30s. Không đọc `Cache-Control` từ partner. Với distributed pods, mỗi pod có entries khác nhau; invalidate một pod không tự invalidate các pod còn lại.

### 23.1. Chọn expireAfterWrite hay expireAfterAccess?

- `expireAfterWrite=30s`: một value tối đa khoảng 30s kể từ write/update; hit không gia hạn TTL.
- `expireAfterAccess=30s`: mỗi access có thể gia hạn entry; một product nhiều người xem có thể giữ dữ liệu lâu hơn dự kiến nếu không có invalidation.
- `maximumSize`/`maximumWeight`: giới hạn số entries/tổng trọng số, tránh unbounded heap.
- `refreshAfterWrite`: làm mới theo Caffeine loader/async policy; khác expiration, cần xử lý background refresh/error/stale rõ.

Với dữ liệu mà freshness correctness quan trọng, expire-after-write thường dễ giải thích hơn expire-after-access. Không chọn TTL một lần rồi quên monitoring/invalidation.

### 23.2. Đo hit/miss ở lớp nào?

Micrometer có thể gắn stats của Caffeine khi được bật, nhưng CacheManager method-level metrics khác HTTP network hit/miss. Đếm **cả** cache hit ratio, actual outbound requests, response status và upstream latency để đánh giá hiệu quả.

## 24. Spring Cache + Redis: chia sẻ application cache giữa nhiều pods

Nếu hệ thống chạy 10 service instances, mỗi instance có Caffeine riêng có thể tạo 10 bản sao của một product, 10 TTL clocks và 10 vòng refresh. Redis/another distributed cache cho phép chia sẻ entries, nhưng không tự giải quyết quyền, consistency và eviction.

Ví dụ cấu hình Spring Boot 3.x:

```yaml
spring:
  cache:
    type: redis
    cache-names:
      - publicCatalogProducts
      - publicExchangeRates
    redis:
      time-to-live: 30s
      use-key-prefix: true
```

Đây là cú pháp thuộc Spring Boot 3.x; provider cần dependency `spring-boot-starter-data-redis` và `@EnableCaching` hoặc cấu hình cache manager tương ứng. Redis connection authentication, TLS, cluster topology, TTL và serialization cần được quản lý riêng.

Với cấu hình dạng `.properties`, các đường dẫn tương đương gồm `spring.cache.redis.time-to-live=30s` và `spring.cache.redis.use-key-prefix=true`. Đây vẫn là **application cache TTL**, không phải HTTP `Cache-Control: max-age`.

### 24.1. Key prefix không tự là tenant isolation

Spring Boot khuyến nghị giữ prefix cho Redis caches. Tuy nhiên, prefix `publicCatalogProducts::` chỉ ngăn collision giữa **tên caches**, không tự phân chia tenant. Nếu dữ liệu personalized, key vẫn phải chứa authenticated tenant/user scope phù hợp. Redis ACL/network segmentation/encryption at rest là các lớp độc lập.

### 24.2. Redis serialization là security decision

Nếu cache DTO dạng Java native serialized objects, khả năng đổi class version, deserialize dữ liệu không tin cậy và schema compatibility có thể gây rủi ro. Ưu tiên serialization schema rõ (JSON/CBOR/Protobuf) với type allowlist, không cho untrusted bytes quyết định arbitrary Java classes. Có versioning cho payload/schema, không dùng Redis làm nơi lưu bearer tokens/PII không được phê duyệt.

### 24.3. Distributed cache không tự đạt strong consistency

Giả sử service cập nhật price ở database/partner:

```mermaid
sequenceDiagram
    participant W as Write API
    participant O as Origin / DB
    participant R as Redis Cache
    participant A as Reader A
    participant B as Reader B
    W->>O: Update price to 130000
    O-->>W: Commit success
    Note over W,R: Race window until invalidation
    A->>R: GET price key
    R-->>A: Old value 129000
    W->>R: Invalidate / update key
    B->>R: GET price key
    R-->>B: Miss then fetch 130000
```

Ngay cả khi Redis được chia sẻ, có một **race window** giữa DB commit và cache invalidation. Nếu TTL 30s, đó có thể là eventual consistency đã được chấp nhận; nếu nghiệp vụ yêu cầu strong consistency, cần thiết kế khác (read-through với version checks, transactional outbox/invalidation, authoritative reads, fencing/version keys).

### 24.4. Khi cache backend down

Application cần policy: fail open bằng cách gọi origin, fail closed nếu không thể đảm bảo quyền, circuit breaker cho Redis, timeouts và rate-limiting. Không để Redis outage làm **mọi requests đồng loạt** đổ về origin không có bulkhead. Một stale fallback chỉ dùng cho data đã xác định có thể stale, không phải session/authorization/transaction correctness.

## 25. Cache trong Spring reactive methods: khác Mono.cache

Spring Framework từ dòng 6.1 có hỗ trợ cache annotations với `CompletableFuture`, `Mono` và `Flux` dưới những điều kiện CacheManager tương ứng. Nhưng `@Cacheable` cho method reactive:

- Lưu **giá trị emit ra** từ một `Mono`, hoặc aggregate `Flux` theo implementation — không cache full HTTP response headers/ETag theo RFC.
- Cần cache provider hỗ trợ asynchronous retrieval; Spring `CaffeineCacheManager` có async cache mode.
- Reactive context/identity phải được đưa vào method **arguments hoặc trusted key** nếu ảnh hưởng result, không dựa vào `ThreadLocal` mơ hồ.
- Với `sync=true`, cách subscription/context propagation có khác biệt; cần xác minh version/CacheManager và test user isolation.
- Nếu `Flux` dài/vô hạn, cache annotations có thể collect hoặc giữ quá nhiều data; không dùng cho file streaming hoặc event streams.
- Method self-invocation vẫn có caveat của proxy-based AOP.

### 25.1. Caffeine async cache mode

Ví dụ cấu hình Spring Framework 6.2:

```java
@Bean
CaffeineCacheManager cacheManager() {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("publicCatalogProducts");

    manager.setCaffeine(
        Caffeine.newBuilder()
            .maximumSize(2_000)
            .expireAfterWrite(Duration.ofSeconds(30)));

    manager.setAsyncCacheMode(true);
    return manager;
}
```

`setAsyncCacheMode(true)` cần Framework/provider versions có API tương ứng. Không vừa auto-configure Boot Caffeine manager vừa tự tạo manager khác mà không xác định bean nào được dùng. Cấu hình cache size/TTL có thể khác khi dùng `spring.cache.caffeine.spec`, tùy cách tạo CacheManager.

### 25.2. Khóa và context trong reactive flow

Sai:

```java
@Cacheable("orders")
public Mono<OrderDto> getOrder(String orderId) {
    // Security identity chỉ nằm trong Reactor Context.
    // Cache key mặc định chỉ có orderId: nguy cơ cross-user.
    return webClient.get()
        .uri("/orders/{id}", orderId)
        .retrieve()
        .bodyToMono(OrderDto.class);
}
```

Tốt hơn truyền **identity đã xác thực** và entitlement version vào method arguments, hoặc không cache:

```java
@Cacheable(
    cacheNames = "tenantOrderSummaries",
    key = "T(java.util.List).of(#tenantId, #userId, #orderId, #policyVersion)")
public Mono<OrderSummary> getSummary(
        String tenantId,
        String userId,
        String orderId,
        long policyVersion) {

    return orderWebClient.get()
        .uri("/orders/{id}/summary", orderId)
        .retrieve()
        .bodyToMono(OrderSummary.class);
}
```

Đoạn này minh họa key; **tenantId/userId phải được xác minh từ authenticated caller** ở application boundary, không được để user gửi tùy ý. Nếu cùng order summary nhưng quyền thay đổi giữa TTL, phải có revocation/invalidation hoặc không cache. `List.of` tạo một composite key theo SpEL; provider/serialization phải xử lý kiểu key đúng.

## 26. Caffeine trực tiếp: typed keys, loaders và single-flight

Khi cần kiểm soát typed keys/values tốt hơn annotations, có thể dùng Caffeine trực tiếp:

```java
record PublicProductKey(
    String partnerId, String productId, String locale) {}

LoadingCache<PublicProductKey, ProductDto> cache =
    Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats()
        .build(key -> loadProductFromApprovedPartner(key));

ProductDto product = cache.get(
    new PublicProductKey("catalog", "p-42", "vi"));
```

`loadProductFromApprovedPartner` là function do app định nghĩa gọi HTTP client đã cấu hình fixed partner. Caffeine `LoadingCache.get(key)` có behavior coordination theo key trong một process, giảm duplicate concurrent loads, nhưng không bảo đảm single-flight giữa nhiều pods.

### 26.1. Blocking loader không chạy trên event-loop

Nếu loader dùng `RestClient` blocking, không gọi `cache.get` trực tiếp trên Netty/Reactor event-loop. Với reactive app, chọn async cache/`AsyncLoadingCache` và phối hợp từ `Mono.fromFuture(...)` hoặc chuyển blocking work sang scheduler bounded với capacity policy. Đừng “chữa” bằng `Mono.just(cache.get(key))` trong event-loop, vì `cache.get` đã chạy trước khi Mono được tạo.

### 26.2. Cache admission và max-weight

Khi dữ liệu item có sizes khác nhau, `maximumSize` có thể không giới hạn byte usage. Chọn `maximumWeight` + weigher hoặc object-size cap nếu cần. Một cached response 500 MiB có thể làm heap OOM ngay cả khi cache chỉ có 20 entries.

### 26.3. Negative caching hợp lý

Nếu product không tồn tại, có thể dùng một typed result:

```java
sealed interface LookupResult
        permits Found, Missing {}

record Found(ProductDto product) implements LookupResult {}
record Missing() implements LookupResult {}
```

Lưu `Missing` với TTL ngắn khi được phép. Tránh cache exception 500/timeout như “Missing”, vì khi upstream phục hồi cache vẫn trả sai 404. Nếu trạng thái authorization thay đổi theo user, không dùng Missing toàn cục để che thông tin hoặc bypass quyền.

## 27. Ghép HTTP ETag với application cache: tránh hai TTL không cùng nguồn

Nhiều dịch vụ muốn:
- Trong 30s: trả nhanh từ app cache, không network.
- Sau 30s: conditional GET với ETag.
- Với 304: giữ body cũ và làm mới freshness.
- Với 200: thay DTO/ETag.
- Với 503: stale fallback có hạn nếu business cho phép.

Một entry hợp lý:

```java
record CacheEntry<T>(
    T value,
    String etag,
    Instant receivedAt,
    Duration freshness,
    String representationKey,
    long dataVersion) {
}
```

`representationKey` có thể là typed key gồm partner/URI/locale/tenant (nếu cho cache). `receivedAt` phải có nghĩa rõ: local receive time có thể không phản ánh HTTP `Age` đã tích lũy qua CDN; nếu thực thi RFC đầy đủ, cần lưu corrected initial age và Date/response delay.

### 27.1. Thuật toán ứng dụng có chủ đích

```text
read(key):
  assert caller authorized for key
  entry = cache.get(key)

  if entry exists and fresh_by_business_policy:
      return entry.value

  request = GET approved URL for key
  if entry and etag:
      add If-None-Match: entry.etag

  response = send request once within remaining deadline

  if status == 304 and entry exists:
      validate metadata and scope
      update freshness/etag metadata
      return entry.value

  if status == 200:
      decode typed value and validate
      if cacheable by security/business policy:
          atomically replace entry
      else:
          invalidate entry
      return value

  if status == 404 and negative caching allowed:
      store Missing with short TTL
      return NotFound

  if status == 401 or 403:
      do not serve cached private value as fallback
      invalidate/recheck credentials and authorization
      raise authorization failure

  if status == 5xx:
      use stale only under explicitly approved staleness policy
      otherwise propagate failure
```

Đây là **pseudocode application cache**; không phải đầy đủ thuật toán RFC 9111. Nó cần xử lý `Vary`/headers/Date/Age nếu muốn tương đương HTTP cache, và timeouts/multi-caller coordination.

### 27.2. Nếu origin trả no-store

Nếu backend biết dữ liệu là nhạy cảm và upstream trả `Cache-Control: no-store`, không lưu body/DTO trong application cache trừ khi có một **hợp đồng và security review riêng** thực sự cho phép lưu. Một helper `@Cacheable` nằm ngoài HTTP adapter có thể vô tình bỏ qua response headers; cần đưa quyết định canStore vào logic thiết kế.

### 27.3. Dùng một nguồn chính cho TTL

Đừng đặt đồng thời:

```text
CDN max-age = 120s
Apache HTTP cache = derived max-age 120s
Caffeine TTL = 10min
Client-side result memoize = 1h
```

rồi kỳ vọng dữ liệu được làm mới sau 120 giây. **Lớp ngoài cùng có TTL dài nhất** có thể che hoàn toàn các lớp bên trong. Quyết định freshness owner, theo dõi TTL hiệu dụng từ request đến business result, và test end-to-end.

## 28. Cache invalidation khi origin cập nhật

Invalidation khó hơn cache hit:

- Update thành công ở origin nhưng client cache chưa biết.
- Ứng dụng phát event invalidate nhưng event bị mất.
- Event đến lệch thứ tự khi có nhiều writes.
- Một pod invalidate nhưng pod khác còn entry cũ.
- Cached DTO dùng query projection/aggregate nên một update làm stale nhiều keys.
- OAuth/tenant permissions đổi trong khi cache vẫn giữ dữ liệu cũ.
- Redis unavailable tại lúc update, invalidation không được phát lại.

### 28.1. Ba mô hình thường gặp

| Mô hình | Cách hoạt động | Tradeoff |
|---|---|---|
| TTL-only | Cho phép stale đến expiry | Đơn giản, nhưng correctness bound theo TTL |
| Explicit eviction | Sau write/event, xóa keys ảnh hưởng | Fresh hơn, nhưng cần xử lý event loss/races |
| Versioned keys | Gắn dataVersion/ETag vào key | Dễ tránh đọc entry cũ khi biết version mới, nhưng cần source-of-truth version |
| Write-through | Ghi source và update cache theo workflow | Có race/failure nếu không transactional |
| Read-through | Loader tự fetch khi miss/stale | Có stampede và backend outage concerns |
| Stale-while-revalidate | Trả value cũ trong cửa sổ được phép và refresh async | Đòi policy và coordination |

### 28.2. Spring @CacheEvict và @CachePut

```java
@CacheEvict(
    cacheNames = "publicCatalogProducts",
    key = "#productId")
public void productChanged(String productId) {
    // Được gọi sau khi source-of-truth commit thành công.
}
```

Với `@Cacheable` và `@CacheEvict`, tên cache và key phải nhất quán. `@CacheEvict` có thể không chạy nếu method được gọi qua `this.method(...)` cùng bean (proxy self-invocation). Nếu update xảy ra bên ngoài JVM/đối tác, local event invalidation phải được gửi tới các pods hoặc dùng distributed cache/key version.

### 28.3. Transaction ordering

Sai: invalidate trước DB transaction commit, rồi cache miss đọc lại **giá trị cũ** từ DB và cache nó lâu hơn. Đúng hơn: dùng after-commit notification hoặc transactional outbox để phát event sau source-of-truth commit; với distributed flow cần reconciliation/version ordering. Không lạm dụng `@CacheEvict(beforeInvocation=true)` khi cần consistency sau commit.

### 28.4. Invalidation và URL versioning

Với static assets `/images/logo.abc123.png` gắn content hash trong URL, có thể dùng TTL dài và đổi URL khi content thay đổi. Với `/products/p-42` cố định, không có version trong URL nên cần TTL/ETag/invalidation.

## 29. Stampede, hot keys, TTL jitter và bounded refresh

Khi `max-age=60` hoặc Caffeine TTL 60s hết cùng lúc trên 100 instances:

```text
t=60s:
  Pod-1 ... Pod-100 all miss same key
  -> 100 simultaneous origin requests
  -> origin overload
  -> 503/retry storms
```

Biện pháp:

1. **Single-flight/collapsed forwarding** cho cùng key trong một process.
2. Distributed lock/lease/collapsed refresh nếu thật sự cần giữa pods; lease phải có deadline/fencing.
3. **TTL jitter** cho application cache để giảm đồng bộ expiry, không tự sửa HTTP `Cache-Control` tùy tiện ở một compliant HTTP cache.
4. Per-origin concurrency bulkhead/RateLimiter.
5. Bounded backoff/retry budget và overall deadline cho refresh.
6. stale fallback chỉ khi business/data classification cho phép.
7. Negative caching ngắn cho repeated not-found, không cache auth errors/503 như thành công.
8. Max cache size/weight và hot-key telemetry.

### 29.1. Không chia sẻ một cached Error quá lâu

`Mono.cache(Duration)` cache cả `onError` theo một số overloads. Nếu first subscription gặp 503, tất cả callers trong TTL có thể tiếp tục nhận 503 **mà không gọi origin lại**, dù upstream đã phục hồi. Dùng overload TTL riêng cho value/error/empty hoặc một cache abstraction biết phân loại errors; không sử dụng blanket error caching cho transient failures.

### 29.2. Cache hot key có thể che authorization issue

Một cached public key không sao khi nhiều users đọc. Một “orders/current” cached key có thể bị truy cập bởi nhiều users nếu không gắn identity; single-flight thậm chí làm **mọi users cùng nhận kết quả của user đầu**. Cache key và authorization là điều kiện tiên quyết, không phải phần tối ưu có thể để sau.

## 30. Caching với HTTP connection pool, DNS, proxy và retry

| Cơ chế | Làm gì? | Cache tương tác ra sao? |
|---|---|---|
| Connection pool | Reuse HTTP/1.1 hoặc HTTP/2 TLS connections | Cache miss/revalidate dùng pool; hit có thể không mở request |
| DNS cache | Reuse hostname resolution | Không đảm bảo cached response freshness |
| TLS session resumption | Giảm handshake | Không cache HTTP body |
| Proxy/CDN | Có thể trả cached response | Client vẫn gửi request tới proxy nhưng origin có thể không thấy |
| HTTP retry | Gửi lại network attempt khi eligible | Cache hit không cần retry; revalidation errors cần policy |
| Circuit breaker | Chặn attempts tới dependency khi lỗi | Có thể trả cache hit ngoài network nếu kiến trúc cho phép, nhưng không vi phạm no-store/auth |
| Timeout | Giới hạn network phases/business deadline | Cache hit nhanh nhưng stale refresh vẫn chịu timeout |
| RateLimiter | Giới hạn attempts | Cần định nghĩa tính request ở logical layer hay network layer |
| HTTP cache | Reuse representation | Không thay auth, idempotency, resource validation |

### 30.1. Cache hit có thể xảy ra trước HTTP interceptor

Trong một HTTP caching transport, requests có thể được đáp lại bởi cache execution layer mà không tạo socket; network-level metrics/interceptors có thể không thấy origin request. Nếu instrument tại RestClient method, bạn vẫn thấy logical API call. Phân biệt **logical call**, **cache lookup**, **upstream network exchange**.

### 30.2. Retry 304 và lỗi revalidation

Nếu cached entry stale và conditional GET timeout, ứng dụng không được tự động trả stale cho mọi resource. Tôn trọng `must-revalidate`, `no-cache` và business staleness policy. Retry conditional GET trong budget có thể được nếu GET safe; tránh retry storms khi CDN/origin đang overload.

### 30.3. Proxies có thể cache dù JVM không cache

Ngay cả khi JDK HttpClient gửi mọi request ra socket, corporate HTTP proxy/CDN có thể trả cached response. Vì vậy “server stub nhận một request” có thể do **client-side cache** hoặc **proxy cache**. Test trực tiếp bằng local server khi muốn cô lập client cache; test proxy riêng khi đo cache gateway.

## 31. Streaming responses và cache: khi nào cần tránh?

Một WebClient có thể download file nhiều GiB như `Flux<DataBuffer>`. Nếu cố cache bằng `Mono<byte[]>` hay `Flux.cache()`:

- Toàn body có thể bị giữ trong heap/direct memory.
- Pooled `DataBuffer` ownership/ref-counting có thể sai.
- Cancellation/partial downloads có thể tạo corrupt cache entries.
- ETag mạnh/Range 206 cần rules phức tạp.
- Disk quota, encryption at rest và file lifetime không được quản lý.

### 31.1. Caching file tham chiếu thay bytes

Một pattern an toàn hơn cho file lớn:

```text
GET file by approved ID
  -> check per-tenant authorization
  -> lookup manifest (fileId, sha256, storagePath, size, etag)
  -> validate manifest freshness
  -> stream existing local/object-storage file
     or download to staging file with temp name
  -> verify length/checksum
  -> atomically publish immutable file + manifest
  -> expire/invalidate per policy
```

Không expose arbitrary local filesystem path cho caller; không cache file có chứa PII vào shared disk directory nếu chưa có encryption/tenant isolation.

### 31.2. 206 Partial Content và Range

HTTP cache có quy định riêng cho `206`, `Content-Range` và strong validators để ghép partial representations. Không nối hai byte ranges vào một body rồi tự gọi nó là full file nếu chưa xác minh cùng representation/ETag và phạm vi liền kề hợp lệ.

Với presigned URL/object storage, URL query có thể chứa credential; không đưa raw query/capability token vào shared cache key logs hoặc metrics, và kiểm expiration/permissions khi reuse.

## 32. Security: cache poisoning, key confusion và dữ liệu riêng tư

Một cache đem lại **tốc độ** bằng việc trả lại dữ liệu cũ; vì thế mọi sai lệch ở cache key/admission/lookup sẽ bị khuếch đại.

### 32.1. Cross-tenant data leak

```java
// Chống mẫu: tenant/user không nằm trong key.
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderDto getOrder(
        String tenantId, String orderId) {
    return origin.getOrder(tenantId, orderId);
}
```

Hai tenants cùng `orderId=42` có thể chia sẻ entry. Nếu người gọi có quyền truy cập khác nhau, còn phải kiểm authorization tại hit và cache invalidation sau khi quyền bị thu hồi.

### 32.2. Cache poisoning qua Host/URI/request headers

Một CDN/proxy có thể bị ảnh hưởng bởi untrusted `Host`, `X-Forwarded-Host`, query normalization, content negotiation, `Vary` hoặc response status. Nếu cached response sinh ra URL/redirect độc hại hoặc body chứa nội dung của attacker, nhiều users tiếp theo có thể nhận cùng nội dung. Phòng thủ:
- Trusted host/origin allowlist, sanitize forwarded headers tại ingress.
- Định nghĩa canonical request URI và cache keys rõ ràng.
- Không cache responses có user-controllable security-sensitive headers khi chưa review.
- Dùng `Vary` đúng cho representations thực sự khác nhau.
- Tắt shared caching cho user-bound HTML/API.
- Kiểm `Cache-Control` trên 3xx, 404, 206 và errors.

### 32.3. Tránh caching secrets và tokens

- Không lưu `Authorization`, API keys, session IDs, OTP, password-reset tokens, signed URLs trong shared cache.
- Không cache responses có `Set-Cookie`/PII chỉ dựa vào “cookie là text header”; chọn private/no-store.
- Encrypt cache persistence nếu policies yêu cầu; set filesystem permissions.
- Không log cache keys/values chứa tenant names hoặc secrets.
- Cẩn trọng `@Cacheable` trên login/token acquisition: token lifetime/revocation/audience/identity cần logic chuyên biệt, không dùng public catalog caching settings.

### 32.4. SSRF và cache

Cache có thể giảm số outbound attempts, **không thay** URL allowlist, DNS rebinding protection, IP restrictions hoặc egress firewall. Nếu một user-controlled URL lần đầu gây fetch internal metadata, sau đó cache lưu response, rủi ro chuyển thành **data exfiltration lặp lại qua cache**. Thực thi destination policy trước mọi cache lookup khi key/scope không bảo đảm, và không cho arbitrary untrusted URLs dùng privileged shared cache.

### 32.5. Cache-Control từ untrusted origin có phải chính sách bắt buộc?

HTTP cache tuân thủ các header theo HTTP semantics, nhưng một application cache không thể tin mọi `Cache-Control: public` từ một endpoint thiếu bảo đảm để quyết định dữ liệu PII được chia sẻ. **Business data classification và authorization** phải là điều kiện độc lập. Với nội dung có tính nhạy cảm, private/no-store là baseline an toàn hơn.

## 33. Observability: đo cả cache và mạng

Một dashboard cần có ba đơn vị đo:

1. **Logical business calls** tới adapter.
2. **Cache lookups** (hit, miss, stale, revalidation, evict).
3. **Actual outbound network requests** tới partner/proxy/origin.

| Metric đề xuất | Mục đích |
|---|---|
| `app.cache.lookups.total{outcome}` | Hit/miss/stale theo cache name |
| `app.cache.load.duration` | Thời gian load DTO khi miss |
| `app.cache.entry.count` | Sức chứa và retention |
| `app.cache.evictions.total{cause}` | TTL, size, manual invalidation |
| `http.cache.hit.total` | HTTP response được reuse |
| `http.cache.revalidate.total{status}` | 304, 200, error sau conditional |
| `http.cache.age.seconds` | Response age khi phục vụ |
| `http.cache.vary.mismatch.total` | Cache miss do representations |
| `http.cache.negative.hit.total` | 404/410 cache hits |
| `outbound.http.network.requests.total` | Calls thực tới upstream |
| `outbound.http.response.duration` | p95/p99 network latency |
| `cache.refresh.concurrent` | Thấy stampede/hot key |
| `cache.stale.served.total{reason}` | Stale fallback có được phép không |
| `cache.security.blocked.total{reason}` | Chặn cross-tenant/invalid key |
| `cache.storage.bytes` | Bounded disk/heap usage |
| `cache.invalidation.lag` | Thời gian source commit → eviction |

Đây là **gợi ý metric**, không phải các metrics mọi library tự sinh. Không đưa raw URI query, Cookie, Authorization, user IDs hay cache keys tùy ý vào labels. Dùng upstream enum, cache name allowlist, status class, result category và bounded reason.

### 33.1. Hit rate cao có thể là dấu hiệu sai

Hit rate 99% nghe hấp dẫn, nhưng nếu price đã đổi mà cache vẫn trả giá cũ 2 giờ, hit rate cao là **một lỗi consistency**. Theo dõi thêm:
- Staleness vượt SLO.
- Cross-tenant reads blocked/audit.
- Validation 304/200 ratio.
- Origin read QPS and data freshness.
- Manual invalidation success/lag.
- Failed refresh duration.
- Error amplification khi cache down.

### 33.2. Cache stampede và traffic spikes

Một cache miss của một hot key có thể kéo hàng trăm concurrent outbound requests. Đo số outstanding loads theo cache key class (không dùng raw key nhạy cảm làm label), per-origin requests và retry rate. Một circuit breaker có thể ngăn storm, nhưng nếu bị cấu hình sai và phục vụ stale dữ liệu quyền truy cập, nó tạo lỗi bảo mật.

## 34. Ma trận kiểm thử HTTP caching và application caching

| Kịch bản | Kỳ vọng |
|---|---|
| Không bật HTTP cache trên JDK | Hai calls → hai requests tới stub, dù max-age > 0 |
| OkHttp không có Cache | Không có automatic hit |
| OkHttp có Cache + `max-age=60` | Request thứ hai fresh → không gọi stub |
| Apache caching module + fresh response | Request thứ hai có thể hit theo policy |
| Response `no-store` | Không lưu/reuse trong compliant HTTP cache |
| Response `no-cache` + ETag | Mỗi reuse phải revalidate |
| Response stale + ETag unchanged | Conditional request, server 304, client cache trả stored body |
| Response stale + changed ETag | Server 200 body mới; replace entry |
| `Vary: Accept-Language` | vi/en là hai variants |
| `Vary: *` | Không reuse cho request mới bằng matching |
| Response `Set-Cookie` | Không coi tự no-store; kiểm explicit policy |
| Auth request + shared cache | Không reuse trái RFC auth restrictions |
| User A/B cùng URI | Không cross-user data leak |
| `private, no-store` user order | Không lưu vào shared/http/app cache trái policy |
| Negative-cache 404 | Revalidate/expire đúng TTL khi object xuất hiện |
| Unsafe write invalidates GET | Origin/app invalidation theo contract |
| Multi-pod cache | Không assume invalidation local lan toàn bộ pods |
| Two simultaneous misses | Kiểm single-flight/bounded duplicate loads |
| TTL 30s vs origin max-age 10s | Đo effective freshness, tìm stale mismatch |
| Cache backend down | Fallback/fail policy, no origin stampede |
| Huge response | Bounded object size; không OOM |
| Redirect cross-origin | Không leak credentials/cache poisoning |
| Request cancelled mid-body | Không ghi partial corrupt response |
| Conditional GET nhận 304 không có stored body | Fail/re-fetch theo policy, không return null như success |

### 34.1. Test cần kiểm server request count

Mock một method trả DTO không chứng minh HTTP cache hoạt động. Để kiểm HTTP caching, dùng **HTTP test server thực** và đếm calls tới origin/stub; cùng một logical client call có thể:
- Hit local cache không tạo network request.
- Gửi conditional request rồi nhận 304.
- Đi qua proxy cache (client vẫn tạo socket tới proxy) nhưng origin không nhận request.

Phân biệt **client cache test** (không qua proxy), **proxy cache test** và **application cache test**.

## 35. MockWebServer: chứng minh một cache miss, một cache hit

Ví dụ dùng OkHttp 4.x/MockWebServer ở môi trường test. Cache directory nằm trong test-controlled temporary folder; code cần imports tương ứng và JUnit `@TempDir`.

```java
@Test
void okhttpCacheAvoidsSecondNetworkCall(
        @TempDir Path tempDir) throws Exception {

    try (MockWebServer origin = new MockWebServer()) {
        origin.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Cache-Control", "public, max-age=120")
            .setHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"p-42\"}"));

        origin.start();

        Cache cache = new Cache(
            tempDir.resolve("okhttp-cache").toFile(),
            10L * 1024 * 1024);

        OkHttpClient http = new OkHttpClient.Builder()
            .cache(cache)
            .build();

        Request request = new Request.Builder()
            .url(origin.url("/products/p-42"))
            .get()
            .build();

        try (Response first =
                 http.newCall(request).execute()) {
            assertEquals(200, first.code());
            assertNotNull(first.body());
            first.body().string(); // Consume body so cache can store.
        }

        try (Response second =
                 http.newCall(request).execute()) {
            assertEquals(200, second.code());
            assertNotNull(second.body());
            assertEquals(
                "{\"id\":\"p-42\"}",
                second.body().string());
        }

        assertEquals(1, origin.getRequestCount());
        cache.close();
    }
}
```

Đây là **illustrative integration test**. Phụ thuộc MockWebServer 4.x, OkHttp 4.x và JUnit version tương ứng; MockWebServer 5 có artifact/package thay đổi. Khi dùng OkHttp Cache, **phải đọc/đóng response body** để entry được commit đúng; test không được chỉ đọc status rồi bỏ body. Trong production, nên quản lý Cache/client lifecycle ở beans thay vì close cache giữa requests.

### 35.1. Test ETag/304 khi stale

Stub trả:

1. `200 + Cache-Control: max-age=0 + ETag: "v1" + JSON body`.
2. `304 + ETag: "v1" + Cache-Control: max-age=60`.

Client caching layer sẽ gửi conditional GET `If-None-Match: "v1"` khi revalidate và có thể trả body cached ban đầu cho caller. Assert:
- Origin nhận hai HTTP requests.
- Request thứ hai có `If-None-Match` đúng.
- Response caller sau revalidation có JSON body hợp lệ, **không phải rỗng**.
- Lần gọi thứ ba (fresh theo response metadata) không tạo network request.
- Nếu server thay ETag thành v2 và trả 200, cache thay body.

Với raw JDK HttpClient **không có HTTP cache**, request thứ hai 304 sẽ là `HttpResponse` status 304 với body không có JSON; ứng dụng phải xử lý như mục 16.

### 35.2. Test Vary và Authorization

Tạo stub trả `Vary: Accept-Language`, GET với vi và en. Assert cached vi không được phục vụ cho en; sau đó vi có thể hit nếu policy cho phép. Với user-bound content, thử A/B cùng URI, khác Authorization/Cookie; assert **không có response body leak**, kể cả khi mã cache chia sẻ instance.

### 35.3. Test no-store và Set-Cookie

- Response `Cache-Control: no-store`: hai GETs phải tạo hai requests.
- Response chỉ có `Set-Cookie` và explicit `public, max-age=60`: một compliant HTTP cache **có thể cache**; test để chứng minh **Set-Cookie không tự chặn**.
- Nếu response chứa session credentials/PII, **không** thử làm nó shared-cacheable chỉ để tăng hit rate.
- Test application `@Cacheable` trên upstream no-store phải fail theo **business policy** hoặc explicit decision không cache, chứ không mong annotation tự đọc HTTP header.

## 36. Những tình huống production điển hình

### 36.1. “Tại sao Java client vẫn gọi API dù response max-age=3600?”

**Nguyên nhân:** JDK HttpClient/RestClient/WebClient không có HTTP response cache mặc định, hoặc RestClient dùng backend ordinary HttpClient, không dùng caching layer.

**Xử lý:** chọn Apache `httpclient5-cache`/OkHttp Cache phù hợp hoặc application `@Cacheable` với contract rõ; xác minh bằng số requests thực ở origin.

### 36.2. “Tại sao phía CDN cache nhưng RestClient vẫn chậm?”

**Nguyên nhân:** response cache nằm ở CDN; mỗi client call vẫn cần TCP/TLS/network round trip tới CDN, hoặc Caffeine/HTTP client cache ở JVM chưa bật. Cần đo latency từng hop, origin hit ratio và client-side transport.

**Xử lý:** nếu business cho phép, cache immutable DTO gần caller; không tự tăng TTL cho dữ liệu quyền/trạng thái nhạy cảm.

### 36.3. “Vì sao response 304 khiến JSON decoder lỗi?”

**Nguyên nhân:** ứng dụng gửi `If-None-Match` thủ công bằng JDK/WebClient mà không lưu body trước; 304 không có representation body.

**Xử lý:** giữ stored body cùng validator/identity key và merge metadata; hoặc dùng HTTP caching client tự xử lý 304.

### 36.4. “Vì sao giá sản phẩm không cập nhật dù upstream có ETag?”

**Nguyên nhân:** Caffeine TTL 10 phút nằm ngoài Apache HTTP cache TTL 30 giây. Trong 10 phút, service trả từ Caffeine và không hề hỏi Apache cache/ETag.

**Xử lý:** xác định một freshness owner hoặc tích hợp app cache invalidation với HTTP validators; test từ business method tới origin.

### 36.5. “Vì sao user B thấy đơn hàng của A?”

**Nguyên nhân:** `@Cacheable(key="#orderId")` thiếu tenant/user/authorization scope, hoặc shared HTTP cache dùng lại personalized response sai.

**Xử lý:** ngừng caching sensitive resource, sửa key/authorization và purge leaked entries; kiểm CDN/proxy, audit mọi cache layers và xử lý sự cố rò dữ liệu.

### 36.6. “Cache-Control: no-cache có khiến mọi request đều tải full JSON?”

**Nguyên nhân hiểu nhầm:** no-cache cho phép lưu nhưng yêu cầu revalidation; nếu có ETag, server có thể trả **304** không có JSON body. Nếu không có validator hoặc server luôn thay representation, sẽ phải tải lại.

**Xử lý:** test conditional requests và 304 ratio, đừng thay no-cache bằng public max-age dài nếu dữ liệu cần xác minh mỗi lần.

### 36.7. “Tại sao API mới tạo product trả 404 liên tục?”

**Nguyên nhân:** negative caching 404 với TTL quá dài ở CDN/OkHttp/application cache.

**Xử lý:** giảm negative TTL, invalidate 404 khi create event, phân biệt temporary not found với permanent gone.

### 36.8. “Tại sao 500 requests đồng thời cùng tải một key sau TTL?”

**Nguyên nhân:** cache stampede, synchronized expiry và không có single-flight.

**Xử lý:** Caffeine loader coordination, cache collapse ở proxy, per-key bounded refresh, TTL jitter cho app cache, rate limiter/bulkhead. Không block global lock trên Netty event-loop.

### 36.9. “Mono.cache khiến lỗi 503 lặp trong 60 giây”

**Nguyên nhân:** Reactor `Mono.cache(Duration)` lưu cả error signals trong TTL.

**Xử lý:** không cache transient errors; dùng TTL per signal overload hay cache provider có error classification. Không dùng cùng Mono instance chung cho users khác nhau.

### 36.10. “Lệnh logout xóa SID nhưng dữ liệu dashboard vẫn còn”

**Nguyên nhân:** cookie jar/session state đã xóa, nhưng cached DTO còn trong application/HTTP/proxy cache. Cookie expiry không tự invalidate representation cache.

**Xử lý:** session/authorization invalidation phải kéo theo purge/short TTL/no-store data cá nhân và server-side auth checks. Đừng chỉ clear CookieStore rồi coi toàn bộ state đã hết.

## 37. Checklist ra production

- [ ] Đã phân biệt HTTP response cache, CDN/proxy cache, application cache, Mono.cache và connection pool.
- [ ] Có bản đồ cache locations trong request path và owner của từng cache.
- [ ] Xác định rõ resources nào được phép cache, resources nào tuyệt đối không cache.
- [ ] Với sensitive/user-specific content: `Cache-Control: private, no-store` và application storage policy tương ứng.
- [ ] Không nhầm `no-cache` với `no-store`.
- [ ] Biết `max-age`, `s-maxage`, `Age`, `Date` và `Expires` precedence.
- [ ] Hiểu `ETag`/`Last-Modified`, `If-None-Match`/`If-Modified-Since` và bodyless 304.
- [ ] `Vary` được áp cho Accept/Language/Encoding và những dimensions cần thiết.
- [ ] Không dùng `Vary: Cookie` như lời giải duy nhất cho shared user data.
- [ ] `Set-Cookie` không bị nhầm là tự ngăn HTTP caching.
- [ ] `Authorization` shared cache policy được tuân thủ theo RFC 9111.
- [ ] App cache key chứa đầy đủ authenticated tenant/user/scope/locale/version khi cần.
- [ ] Không dùng raw bearer token/cookie SID/PII làm cache key hay labels.
- [ ] Đã chọn HTTP client cache support đúng version: JDK không mặc định; Apache module riêng; OkHttp explicit Cache.
- [ ] RestClient/WebClient không bị hiểu nhầm có cache response mặc định.
- [ ] Apache caching transport được gắn vào đúng RestClient request factory, không bị SSL bundle/customizer overwrite.
- [ ] OkHttp cache directory/private permissions, max size, lifecycle và một owner rõ.
- [ ] HTTP client private cache không bị share cho nhiều users nếu có authenticated representations.
- [ ] Spring Cache/Caffeine/Redis TTL/size/serialization/invalidation được cấu hình.
- [ ] Reactive `Mono.cache` được giới hạn instance/scope, không cache errors hoặc pooled DataBuffers vô hạn.
- [ ] Spring reactive @Cacheable có provider/context/key phù hợp và tests.
- [ ] Cache invalidation sau writes có transaction/version/outbox policy.
- [ ] Multi-pod caches có consistency requirement và propagation rõ.
- [ ] Có anti-stampede, bounded refresh, TTL jitter (app) và origin bulkhead.
- [ ] Không serve stale user permissions/financial state trái SLO.
- [ ] Negative caching 404/410 có TTL và invalidation phù hợp.
- [ ] 206/Range, streaming large file và response size limits được xử lý an toàn.
- [ ] Proxy/CDN/egress cache được kiểm riêng, không mặc định network request count = origin request count.
- [ ] Có metrics hit/miss/304/stale/evict/network QPS, freshness và invalidation lag.
- [ ] Logging không chứa cache bodies, Authorization, Cookie, tokens hay arbitrary query.
- [ ] Tests với HTTP stub verify hit count, 304, Vary, no-store, authenticated isolation.
- [ ] Có tests failover, timeout, refresh storms và cache backend outage.
- [ ] Trước deploy, xác minh startup/dependency profile có đúng provider và cache policies.

## 38. Câu hỏi tự kiểm tra và bài tập thực hành

1. HTTP cache khác application cache ở nội dung lưu, cache key và TTL thế nào?
2. Tại sao `Cache-Control: max-age=60` không làm JDK HttpClient Java 17 tự cache?
3. `java.net.ResponseCache` có tự áp vào `java.net.http.HttpClient` không?
4. `Set-Cookie` response có làm shared cache tự dừng caching theo RFC không?
5. Phân biệt `private`, `no-cache` và `no-store` bằng ví dụ.
6. `s-maxage` khác `max-age` ở audience/cache type nào?
7. Nếu CDN trả `Age: 90` cho `max-age=120`, thời gian fresh còn xấp xỉ bao nhiêu?
8. Vì sao `ETag` và `If-None-Match` giúp giảm bytes nhưng không nhất thiết giảm số requests?
9. Khi nhận `304` bằng raw JDK client, ứng dụng lấy JSON body ở đâu?
10. Strong ETag và weak ETag có khác biệt gì khi dùng `If-Match` so với `If-None-Match`?
11. `Vary: Accept-Language` yêu cầu cache làm gì?
12. `Vary: *` có nghĩa “match every request” không?
13. Khi request có `Authorization`, RFC 9111 áp giới hạn gì với **shared cache**?
14. Một HTTP private cache dùng chung trong Java multi-tenant service có thật sự private theo user không?
15. Vì sao Cookie/Set-Cookie expiry không tương đương HTTP cache freshness?
16. Một 404 có thể bị cache không? Điều gì xảy ra nếu product xuất hiện sau đó?
17. POST response có thể cache theo HTTP spec trong những trường hợp nào? Implementation có nhất thiết support không?
18. Apache HC5 cần dependency/module nào để tự động caching HTTP responses?
19. Trong Spring RestClient, tại sao ordinary `HttpClients.createDefault()` không giống `CachingHttpClients`?
20. Việc áp SSL bundle/custom request factory có thể ảnh hưởng caching transport ra sao?
21. Cần gì để bật OkHttp disk cache, và tại sao phải consume/close response body?
22. `response.cacheResponse()` và `networkResponse()` trong OkHttp có ích gì khi test?
23. WebClient `Mono.cache(Duration)` khác HTTP RFC cache về TTL, error và instance scope thế nào?
24. Tại sao `Mono.defer` không tự tạo cache?
25. `@Cacheable` có tự tôn trọng upstream `no-store` hay `ETag` không?
26. Vì sao `@Cacheable(key="#productId")` nguy hiểm cho tenant-specific prices?
27. Caffeine `expireAfterWrite` và `expireAfterAccess` khác nhau thế nào?
28. Redis shared cache có tự cung cấp strong consistency giữa DB commit và cache invalidation không?
29. Vì sao `@CacheEvict` có thể không chạy khi self-invocation?
30. Khi partner update product, invalidation event đến muộn, hệ thống nên có version/TTL policy gì?
31. Vì sao 100 pods cùng TTL có thể tạo refresh stampede?
32. Vì sao cache hit rate 99% có thể là dấu hiệu dữ liệu stale?
33. Với upload/download streaming, tại sao không nên cache raw pooled `DataBuffer`?
34. Đề xuất cách test `304`, `Vary` và `no-store` với MockWebServer.
35. Thiết kế một catalog client có public product cache 30s nhưng personalized price API no-store.
36. Phác thảo policy cho cache khi Redis down: đâu là fail-open hợp lệ và đâu phải fail-closed?
37. Hãy tìm toàn bộ cache layers từ user → API gateway → integration worker → partner, nêu TTL hiệu dụng.
38. Hãy đề xuất cache key và invalidation plan cho một search endpoint có tenant, currency, locale, sort và page.

## 39. Tài liệu tham khảo

- **RFC 9111 — HTTP Caching:** requirements về storage/reuse, freshness, validation, Vary, Authorization, Age và Cache-Control directives. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 9110 — HTTP Semantics:** ETag, Last-Modified, conditional requests, 304/206, POST caching và unsafe methods. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 5861 — HTTP Cache-Control Extensions for Stale Content:** stale-while-revalidate và stale-if-error. https://www.rfc-editor.org/rfc/rfc5861
- **RFC 6265 — HTTP State Management:** Cookie/Set-Cookie và expiry khác HTTP cache. https://www.rfc-editor.org/rfc/rfc6265
- **MDN — HTTP caching:** private/shared caching, revalidation và examples. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- **Java SE 17 — HttpClient.Builder Javadoc:** API không có built-in HTTP cache builder. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Java SE 17 — HttpRequest.Builder:** request headers/If-None-Match. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java SE 17 — ResponseCache:** URLConnection response caching API không mặc định là java.net.http client cache. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ResponseCache.html
- **Apache HttpClient 5.6 — CachingHttpClients:** in-memory/file-bound HTTP response cache và builder. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClients.html
- **Apache HttpClient 5.6 — CachingHttpClientBuilder:** CacheConfig, storage, cache directory. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CachingHttpClientBuilder.html
- **Apache HttpClient 5.6 — CacheConfig:** HTTP cache options and limits. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5-cache/apidocs/org/apache/hc/client5/http/impl/cache/CacheConfig.html
- **Spring Framework — Rest Clients:** request factories và HTTP client integrations. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP exchange and response handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — Cache Abstraction:** @Cacheable, @CacheEvict, @CachePut, keys, sync và reactive caveats. https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html
- **Spring Boot 3.5 — Caching:** provider selection, Caffeine, Redis và cache configuration. https://docs.spring.io/spring-boot/3.5/reference/io/caching.html
- **Project Reactor — Mono Javadoc:** cache(Duration), error/empty caching, hot signals, cancellation semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Caffeine — User Guide:** loading, expiration, eviction, refresh, statistics. https://github.com/ben-manes/caffeine/wiki
- **OkHttp — Caching:** disk Cache, Cache-Control, revalidation, cacheResponse/networkResponse. https://square.github.io/okhttp/features/caching/
- **OkHttp — Cache Javadoc:** size/hits and disk journal lifecycle. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cache/
- **OWASP — Session Management Cheat Sheet:** cookie/session protections và privacy. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- **OWASP — Web Cache Deception / Cache Poisoning (research context):** cần kết hợp cache key normalization, authentication và no-store policies. https://owasp.org/www-community/attacks/Cache_Poisoning

**Ghi nhớ:** **HTTP cache** tái sử dụng *HTTP response representation* theo `Cache-Control`, `Age`, `Vary`, `ETag`/`Last-Modified` và HTTP status/method semantics. **Application cache** lưu *DTO/business result* theo key, TTL, authorization và invalidation do code/provider kiểm soát; nó **không tự tuân RFC 9111**. JDK HttpClient, Spring RestClient và WebClient **không có general HTTP response caching mặc định**; Apache cần `httpclient5-cache`, OkHttp cần cấu hình `Cache`; Reactor `Mono.cache` chỉ memoize signals. Trước khi bật bất kỳ cache nào, phải xác định **dữ liệu được phép lưu, đúng identity/tenant, freshness bound, cache key, invalidation và layers đang thực sự cache** — nếu không, cache nhanh có thể trả dữ liệu sai hoặc gây rò dữ liệu.
