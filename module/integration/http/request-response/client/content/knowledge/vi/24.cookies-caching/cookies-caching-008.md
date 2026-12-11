# Vary, Authorization và tránh chia sẻ sai bản cache

Một API tích hợp trả thông tin đơn hàng theo Bearer token. Service gọi `GET /v1/orders/42` với token của tenant A; response chứa thông tin người mua, địa chỉ giao hàng và `ETag`. Một reverse proxy/CDN hoặc application cache lưu response đó. Sau đó request của tenant B tới cùng URL, nhưng cache trả lại bản đã lưu của tenant A. HTTP status vẫn là `200 OK`, JSON vẫn hợp lệ, latency còn nhanh hơn, nhưng dữ liệu đã vượt qua ranh giới phân quyền.

Lỗi này thường xuất hiện khi hệ thống chỉ dùng URL làm cache key, bỏ qua `Authorization`, `Cookie`, tenant, locale, media type hoặc các request headers làm thay đổi representation. Header `Vary` được thiết kế để HTTP cache phân biệt các representation theo request headers; tuy nhiên **`Vary` không tự cấp quyền chia sẻ response có xác thực**. Shared cache còn phải tuân thủ các quy tắc `Cache-Control` cho request mang `Authorization`.

Bài thuộc chương **Cookie và cache** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy từ URI, headers, methods và responses tới authentication, timeout, retry, connection pooling, quan sát và kiểm thử các tình huống mạng bất thường. Bài này phân biệt HTTP cache với application cache, giải thích `Vary` và `Authorization`, rồi xây dựng cách cache representation đúng security context bằng Java/Spring.

## 1. Hai request cùng URL chưa chắc cùng representation

Giả sử một API hỗ trợ:

- `Accept: application/json` hoặc `Accept: application/xml`.
- `Accept-Language: vi` hoặc `Accept-Language: en`.
- `Accept-Encoding: gzip` hoặc `identity`.
- `Origin: https://portal.partner.example` để tạo CORS response khác nhau.
- `Authorization: Bearer ...` để xác định người dùng, tenant và quyền.
- `Cookie: session=...` để xác định session.

Hai request có cùng method và URL nhưng khác một trong những thông tin trên có thể nhận **nội dung, status, headers hoặc quyền truy cập khác nhau**.

```http
GET /v1/catalog/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
Authorization: Bearer <token-A>
```

Request khác:

```http
GET /v1/catalog/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
Accept-Language: en
Accept-Encoding: gzip
Authorization: Bearer <token-B>
```

URL giống nhau, nhưng representation có thể khác ngôn ngữ, tenant, quyền hoặc dữ liệu cá nhân. Nếu cache key chỉ gồm `GET + URL`, response có thể bị dùng lại sai ngữ cảnh.

### 1.1. Mô hình một HTTP cache

Một HTTP cache có thể xem việc tìm response qua hai lớp:

1. **Primary cache key:** tối thiểu gắn với request method và target URI theo quy tắc HTTP cache.
2. **Secondary key / variant selection:** các request fields được nêu trong response `Vary` giúp chọn đúng representation đã lưu.

```mermaid
flowchart TD
    A["Incoming request"] --> B["Primary key<br/>method + target URI"]
    B --> C{"Có stored response?"}
    C -->|Không| M["Forward tới origin"]
    C -->|Có| D{"Fresh hoặc được phép reuse?"}
    D -->|Không| V["Revalidate / fetch origin"]
    D -->|Có| E["Đọc Vary từ stored response"]
    E --> F{"Request fields khớp<br/>variant đã lưu?"}
    F -->|Không| M
    F -->|Có| G{"Authorization/shared-cache<br/>rules cho phép?"}
    G -->|Không| V
    G -->|Có| H["Reuse representation"]
    M --> I["Lưu response nếu policy cho phép"]
    V --> J["Origin response / 304"]
    J --> I
```

Sơ đồ là mô hình khái niệm. HTTP cache thực tế còn xét method được phép cache, freshness, validators, request/response directives, `Age`, `Date`, `Warning` và các quy tắc cập nhật stored response. **Không phải cứ key khớp là response được phép trả lại.**

### 1.2. HTTP cache và application cache không phải một thứ

| Loại cache | Ví dụ | Quy tắc áp dụng |
| --- | --- | --- |
| Browser/private HTTP cache | Cache riêng cho một user-agent | HTTP caching semantics, cookie/auth context của người dùng |
| Shared HTTP cache | CDN, reverse proxy, forward proxy | RFC 9111 shared-cache rules, đặc biệt với `Authorization` |
| HTTP cache trong client library | Transport/cache module có triển khai HTTP semantics | Tùy thư viện; cần kiểm tra RFC behavior và cấu hình |
| Application cache | Caffeine, Redis, Spring Cache | Ứng dụng tự thiết kế key, isolation, TTL, invalidation |
| Data/query cache | Cache DTO/entity hoặc kết quả nghiệp vụ | Phải partition theo tenant/principal/authorization context khi dữ liệu phụ thuộc quyền |

Một `@Cacheable` hoặc `Map<URI, DTO>` không tự hiểu `Vary`, `Cache-Control`, `ETag` hay `Authorization`. Ngược lại, một CDN tuân thủ HTTP cache semantics không biết mọi quy tắc tenant/role nội bộ nếu origin không thể hiện chúng đúng cách.

**Đừng dùng cụm “cache key đúng theo Vary” để biện minh cho một application cache không có authorization partition.** Hai tầng cần được thiết kế và kiểm thử riêng.

## 2. Vary: chọn representation theo request headers

`Vary` là response header chỉ ra những request header fields có thể ảnh hưởng tới representation. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60

{"message":"Xin chào"}
```

Cache lưu response như một variant gắn với giá trị `Accept-Language` và `Accept-Encoding` của request đã tạo ra response đó. Request sau muốn dùng variant phải khớp theo semantics của các field được liệt kê.

### 2.1. Các Vary fields thường gặp

| Response header | Request field được dùng để chọn variant | Ví dụ lý do |
| --- | --- | --- |
| `Vary: Accept` | `Accept` | JSON và XML |
| `Vary: Accept-Language` | `Accept-Language` | Nội dung vi/en |
| `Vary: Accept-Encoding` | `Accept-Encoding` | gzip/br/identity |
| `Vary: Origin` | `Origin` | CORS `Access-Control-Allow-Origin` phản ánh origin request |
| `Vary: X-Api-Version` | `X-Api-Version` | Contract/API version khác nhau |
| `Vary: X-Region` | `X-Region` | Representation theo vùng nếu contract cho phép |
| `Vary: Cookie` | `Cookie` | Representation thực sự phụ thuộc cookie |
| `Vary: Authorization` | `Authorization` | Representation phụ thuộc credentials; thường cần xem xét lại cache design |

### 2.2. Vary không có nghĩa “cache mọi header”

Ví dụ response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
```

Cache cần phân biệt `Accept-Language: vi` và `Accept-Language: en`. Nó không tự phân biệt mọi request headers khác, trừ những trường đã được `Vary` chỉ định hoặc những yếu tố nằm trong primary key/cache policy khác.

Nếu representation còn phụ thuộc `X-Tenant-Id` nhưng response chỉ có `Vary: Accept-Language`, một shared HTTP cache có thể reuse response giữa các tenant khi các điều kiện cache khác cho phép. Đó là lỗi contract ở origin/cache configuration.

**Hãy liệt kê mọi request input thực sự ảnh hưởng đến response**: authorization, cookie, tenant, role, locale, content negotiation, API version, region, feature flags và headers custom. Sau đó quyết định response có nên được shared cache hay chỉ private/no-store.

### 2.3. Quy tắc variant matching

- `Vary` names là tên header fields; so sánh tên field không phân biệt hoa thường.
- Cache phải đánh giá giá trị request fields theo quy tắc matching của HTTP và field đó; không tự giả định mọi header có thể normalize tùy ý.
- Request không có field được nêu trong `Vary` không tương đương request có field đó với giá trị rỗng.
- Một response có nhiều `Vary` field phải thỏa **tất cả** điều kiện matching.
- Nếu response có `Vary: *`, cache không thể dùng nó như một variant khớp với request khác; response đó không được tái sử dụng theo cơ chế variant thông thường.
- Nếu representation thay đổi theo request field mới, origin phải cập nhật `Vary` nhất quán cho các response liên quan; nếu cache giữ metadata cũ, variant selection có thể sai.

### 2.4. Ví dụ Vary: Origin cho CORS

Một API phản ánh origin được phép:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal-a.example
Vary: Origin
Cache-Control: public, max-age=60
```

Nếu response này bị cache rồi trả cho `Origin: https://portal-b.example` mà không kiểm tra variant, browser có thể nhận CORS headers không đúng. `Vary: Origin` giúp cache phân biệt các variants; allowlist CORS vẫn phải được thực hiện ở origin/gateway.

Nếu server luôn trả `Access-Control-Allow-Origin: *` cho tài nguyên public không credential, response có thể không cần vary theo Origin. Quyết định `Vary` phải phù hợp **cách server tạo response**, không thêm tùy tiện để “bảo mật hơn”.

## 3. Authorization và shared cache theo RFC 9111

HTTP caching có quy tắc đặc biệt cho request chứa `Authorization`. Theo RFC 9111 `3.2, **shared cache MUST NOT reuse a response to a request containing Authorization unless the response explicitly permits shared caching** bằng một trong các response directives:

- `public`
- `s-maxage`
- `must-revalidate`

Quy tắc này bảo vệ việc response của một request authenticated bị dùng lại cho request khác qua cache dùng chung. Tuy nhiên, việc thêm directive cho phép shared caching là **quyết định của origin** và chỉ an toàn nếu representation thật sự được phép chia sẻ.

### 3.1. Vary: Authorization không thay thế quy tắc Authorization

Ví dụ:

```http
HTTP/1.1 200 OK
Vary: Authorization
Cache-Control: max-age=60
```

`Vary: Authorization` nói rằng representation phụ thuộc request Authorization. Nhưng response không có directive cho phép shared reuse đối với request có Authorization; shared cache vẫn phải tuân thủ quy tắc trên. **Vary không tự override authorization restriction.**

Ngay cả khi response có `public` hoặc `s-maxage`, việc dùng token nguyên văn làm secondary cache key có thể:

- Tạo số lượng variants rất lớn vì token thường xuyên rotate.
- Lưu credential trong cache index/metadata, backup, debug dump hoặc observability.
- Làm invalidation khi logout/revoke/role change khó kiểm soát.
- Tạo false isolation nếu cache implementation/configuration bỏ qua `Vary`.

Không chọn `Vary: Authorization` như giải pháp mặc định cho personalized API. Với dữ liệu theo user, thường nên dùng `Cache-Control: private` hoặc `no-store` tùy sensitivity; nếu application cache cần lưu, partition theo stable principal/tenant/authorization version và TTL ngắn.

### 3.2. Shared cache và private cache

| Loại | Có thể lưu representation authenticated? | Điều kiện |
| --- | --- | --- |
| Private HTTP cache (ví dụ cache riêng của user-agent) | Có thể | Theo freshness, request/response directives và credential context riêng |
| Shared HTTP cache/CDN | Có giới hạn | Request có `Authorization` chỉ được reuse nếu response có directive cho phép shared caching |
| Application cache dùng chung nhiều users | Do ứng dụng quyết định, nhưng rủi ro tương tự shared cache | Key phải partition theo authorization/tenant; không suy ra từ HTTP `Vary` |
| Cache chỉ lưu public catalog | Thường có thể | Response thật sự giống nhau cho mọi caller và directives/variant đúng |

`private` chỉ cấm **shared HTTP cache** lưu response; nó vẫn cho phép private cache lưu nếu các điều kiện khác cho phép. Trong application cache phía server, annotation `private` không tự động được diễn giải — code phải tuân thủ.

## 4. Cache-Control: chọn đúng chính sách chia sẻ

| Directive | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `no-store` | Cache không được lưu response/request theo quy tắc áp dụng | Dữ liệu nhạy cảm, bí mật, response không được persist |
| `private` | Shared cache không được lưu response; private cache có thể | Dữ liệu user-specific nhưng client private có thể cache |
| `no-cache` | Có thể lưu nhưng phải validate trước khi reuse | Muốn cache giữ bản cũ để revalidate với origin |
| `public` | Explicitly cho phép shared caching trong các trường hợp bị hạn chế, gồm request có Authorization | Representation authenticated nhưng origin xác nhận có thể chia sẻ |
| `max-age=N` | Freshness lifetime cho cache | TTL chung theo response |
| `s-maxage=N` | Freshness lifetime cho shared cache, override `max-age` ở shared cache và có hiệu lực như `proxy-revalidate` | CDN/reverse proxy có TTL riêng |
| `must-revalidate` | Khi stale phải validate trước reuse; không tự phục vụ stale theo ngoại lệ thông thường | Dữ liệu cần đúng hạn |
| `proxy-revalidate` | Quy tắc revalidation cho shared caches | Kiểm soát stale trong shared cache |
| `immutable` | Trong freshness lifetime, biểu thị representation không đổi | Static versioned assets; hỗ trợ tùy cache |

### 4.1. no-cache không phải no-store

```http
Cache-Control: no-cache
```

Response có thể được lưu, nhưng phải validate trước khi reuse. Ngược lại:

```http
Cache-Control: no-store
```

Response không được lưu theo HTTP cache rules. Nếu response chứa access token, thông tin tài chính, dữ liệu sức khỏe, session secrets hoặc dữ liệu nhạy cảm không nên persist, `no-store` thường là lựa chọn phù hợp hơn `no-cache`.

`no-store` là chỉ thị cho cache tuân thủ HTTP; nó không phải bảo đảm chống một intermediary độc hại hoặc một ứng dụng cố tình ghi dữ liệu ra nơi khác. Vẫn cần kiểm soát logging, tracing, crash dumps, telemetry và storage của chính ứng dụng.

### 4.2. private và no-store cho response cá nhân

Response của hồ sơ user:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"account":"user-specific-data"}
```

`private` là lớp cấm shared cache; `no-store` ngăn lưu cả ở private HTTP cache theo semantics của directive. Không cần thêm `public`, `s-maxage` hoặc `Vary: Authorization` để “bảo mật hơn”.

Nếu client có application cache riêng theo user, đó là một quyết định khác; `no-store` nên được coi là tín hiệu không lưu ở các tầng ứng dụng nếu hợp đồng yêu cầu. Không ghi đè directive này chỉ để tăng cache hit rate.

### 4.3. Public response có request Authorization

Một API có thể nhận Bearer token chỉ để kiểm tra quota/entitlement nhưng trả representation công khai giống nhau cho mọi caller. Khi origin thực sự cho phép shared reuse, response có thể khai báo rõ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, s-maxage=30
Vary: Accept-Encoding
```

Đây là quyết định **rất cần review**: body, status và các headers có ý nghĩa bảo mật phải độc lập với user/tenant/role; response không phải public chỉ vì người triển khai thêm directive. Shared cache có thể phục vụ response mà không gọi origin cho từng user. Không sử dụng ví dụ này cho API trả dữ liệu riêng.

### 4.4. Set-Cookie không tự động ngăn cache

Không dựa vào việc response có `Set-Cookie` để suy ra shared cache sẽ không lưu. HTTP caching rules không coi `Set-Cookie` là chỉ thị cấm lưu thay cho `Cache-Control`. Một response có Set-Cookie vẫn cần directives phù hợp, thường là `private` hoặc `no-store` khi gắn session/personalized content.

## 5. Vary và Cookie: cẩn trọng với session-specific representation

Cookie request có thể ảnh hưởng representation:

```http
GET /dashboard HTTP/1.1
Host: app.example
Cookie: session=<session-A>
```

Server trả dashboard của user A. Nếu response chỉ có:

```http
Cache-Control: public, max-age=120
```

shared cache có thể lưu và reuse theo cache key hiện tại nếu không có chỉ thị ngăn. Cookie không tự động được đưa vào mọi cache key của mọi CDN/proxy. Đó là nguy cơ rò dữ liệu.

### 5.1. Vary: Cookie có phải giải pháp?

```http
HTTP/1.1 200 OK
Vary: Cookie
Cache-Control: public, max-age=60
```

Về mặt variant selection, cache được yêu cầu phân biệt theo Cookie field. Nhưng `Vary: Cookie`:

- Có thể tạo một variant cho mỗi session/cookie combination, khiến cache hit rate rất thấp.
- Làm cache metadata chứa giá trị cookie hoặc dấu vết nhận dạng nhạy cảm.
- Không tự giải quyết authorization revocation, logout hay tenant permission changes.
- Không bảo vệ nếu một tầng cache cấu hình sai, bỏ qua `Vary` hoặc custom cache key.

Đối với dashboard, profile, account và nội dung cá nhân, chọn `private`/`no-store` phù hợp hơn. Chỉ dùng `Vary: Cookie` cho representation được thiết kế có thể cache và có policy kiểm soát rõ.

### 5.2. Cookie và Authorization có thể cùng xuất hiện

Một request có thể có cả:

- `Authorization: Bearer ...` — credential cho API.
- `Cookie: session=...` — browser/session state.
- `X-Tenant-Id: ...` — context tenant.

Không nên giả định một trong các header là nguồn sự thật duy nhất. Nếu response phụ thuộc bất kỳ input nào, cache cần hiểu đúng context; với shared HTTP cache, request có Authorization còn chịu quy tắc RFC 9111 độc lập. Với application cache, key phải chứa security partition tương ứng hoặc không cache.

## 6. Vary không thay thế authorization và tenant isolation

Một hệ thống multi-tenant có thể trả cùng URL nhưng khác nội dung theo:

- Tenant ID lấy từ JWT claim, session hoặc routing context.
- Role/permission, feature entitlements hoặc authorization policy version.
- User ownership của resource.
- Region/data residency hoặc locale.
- API version, `Accept` và content encoding.

Nếu tenant context được suy ra từ claim trong Authorization mà response cần shared caching, thêm `Vary: Authorization` **không phải lựa chọn tốt mặc định**. Nên cân nhắc `private`/`no-store`; hoặc thiết kế public representation thực sự độc lập với user. Nếu cache ở application layer, tạo key partition theo **tenant + principal/security context + representation dimensions**.

### 6.1. Không lấy X-Tenant-Id từ request làm bằng chứng phân quyền

Cache key có `tenantId` không tự bảo đảm request được phép truy cập tenant đó. Trình tự đúng:

1. Xác thực principal/token.
2. Xác minh principal có quyền truy cập tenant/resource.
3. Xác định authorization context/version.
4. Tạo cache key từ context đã được server xác minh, không lấy một header user tùy ý làm authority.
5. Cache lookup trong partition tương ứng.

Nếu cache lookup xảy ra trước authorization check, attacker có thể thử đoán key/resource ID và lấy dữ liệu từ tenant khác.

## 7. Cache key cho application cache

Một cache key cho remote GET có thể chứa:

| Thành phần | Lý do |
| --- | --- |
| Partner/service ID | Tách các upstream có cùng URI path |
| HTTP method | GET và HEAD hoặc operation khác không được trộn |
| Canonical resource URI/path/query | Xác định tài nguyên và query parameters |
| Tenant ID đã xác minh | Tách dữ liệu tenant |
| Principal/user partition nếu dữ liệu user-specific | Tách nội dung riêng |
| Authorization/permission version | Invalidate khi role/scope thay đổi |
| `Accept`/API version | Phân biệt representation |
| Locale/region | Phân biệt nội dung được cá nhân hóa theo locale/region |
| Feature/config version nếu ảnh hưởng body | Ngăn reuse representation từ cấu hình cũ |

**Không dùng raw Bearer token hoặc Cookie làm cache key.** Token rotate dù user/permissions không đổi; cache hit rate giảm và secret có thể lọt vào cache index, dump hoặc log. Hash token cũng không phải giải pháp mặc định: nó vẫn là định danh dẫn xuất từ credential, khó audit và không giải quyết invalidation theo authorization changes. Ưu tiên stable principal/tenant identifiers đã được xác minh cùng version của quyền; với dữ liệu quá nhạy cảm, không cache.

### 7.1. Ví dụ cache key bất biến

```java
import java.util.Locale;
import java.util.Objects;

public record RepresentationKey(
        String partnerId,
        String method,
        String resourceKey,
        String tenantId,
        String principalPartition,
        long authorizationVersion,
        String accept,
        String language,
        String apiVersion) {

    public RepresentationKey {
        Objects.requireNonNull(partnerId);
        Objects.requireNonNull(method);
        Objects.requireNonNull(resourceKey);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(principalPartition);
        method = method.toUpperCase(Locale.ROOT);
        accept = accept == null ? "" : accept;
        language = language == null ? "" : language;
        apiVersion = apiVersion == null ? "" : apiVersion;
    }
}
```

`principalPartition` nên là ID nội bộ ổn định hoặc opaque partition ID, không phải raw access token, email hoặc secret. `resourceKey` phải được tạo từ URI đã validate và canonicalize theo contract của API; nếu query chứa signed URL/token, không đưa raw query vào key hoặc logs. `authorizationVersion` tăng khi quyền hoặc membership thay đổi, giúp tách các representation đã cache theo policy cũ.

### 7.2. Cách tạo key và lookup sau authorization

```java
public OrderDto getOrder(
        AuthenticatedPrincipal principal,
        String tenantId,
        String orderId,
        Locale locale) {

    authorization.requireCanReadOrder(
        principal, tenantId, orderId);

    long authzVersion = authorization.versionFor(
        principal, tenantId);

    RepresentationKey key = new RepresentationKey(
        "orders-partner",
        "GET",
        "/v1/orders/" + validateOrderId(orderId),
        tenantId,
        principal.cachePartitionId(),
        authzVersion,
        "application/json",
        locale.toLanguageTag(),
        "v1");

    return orderCache.get(key, ignored ->
        partnerGateway.fetchOrder(
            tenantId, orderId, locale));
}
```

`AuthenticatedPrincipal`, `authorization`, `orderCache`, `partnerGateway` và `validateOrderId` là abstractions của ứng dụng. Ví dụ đặt **authorization check trước cache lookup**; không lấy tenant ID trực tiếp từ header rồi tin tưởng. Nếu resource là public cho toàn tenant, có thể partition theo tenant thay vì principal; nếu dữ liệu phụ thuộc user thì cần principal partition hoặc không cache.

### 7.3. Method và body

HTTP caches tiêu chuẩn thường tập trung vào GET/HEAD; caching response của POST cần quy tắc và key riêng theo method/body semantics, và không nên tự mở rộng một cache GET thành cache mọi operation.

Nếu application cache kết quả POST search, key phải bao gồm một canonical representation của request body/filter đã xác thực, method, tenant, principal/permission context và version; tránh raw PII hoặc secret trong key. Không cache POST mutation/payment theo cách cache query result.

## 8. Cache-Control theo loại dữ liệu

| Loại response | Chính sách thường phù hợp | Lưu ý |
| --- | --- | --- |
| Static asset có content hash | `public, max-age=31536000, immutable` | URL đổi khi nội dung đổi |
| Public catalog giống nhau cho mọi caller | `public, s-maxage=60, max-age=30` | `Vary` theo Accept/Language/Encoding nếu thực sự khác |
| Public endpoint nhưng request có Authorization | Chỉ `public`/`s-maxage` khi origin xác nhận response độc lập với user | Shared-cache reuse phải được explicit cho phép |
| User profile/account | `private, no-store` hoặc `private, no-cache` tùy policy | Không share giữa users |
| Session dashboard | Thường `private, no-store` | Không dựa vào `Vary: Cookie` thay thế |
| API response chứa secret/one-time token | `no-store` | Không persist ở HTTP cache |
| Personalized response cần private cache validation | `private, no-cache` | Private cache phải validate trước reuse |
| Public response có validator | `public, max-age=0, must-revalidate` | Có thể revalidate bằng ETag/Last-Modified |

Đây là hướng dẫn thiết kế, không phải directive áp dụng cho mọi API. Origin phải quyết định nội dung có được chia sẻ không, và kiểm tra CDN/reverse proxy có tuân thủ header không. Một CDN có thể có custom rules override origin headers; phải test effective policy ở edge.

## 9. ETag, Last-Modified và revalidation không xóa bỏ authorization

Cache có thể giữ một response stale và hỏi origin xem representation có thay đổi không:

```http
GET /v1/catalog/42 HTTP/1.1
If-None-Match: "catalog-42-v7"
Accept-Language: vi
```

Nếu representation chưa đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-42-v7"
Cache-Control: public, max-age=60
Vary: Accept-Language
```

`304` không chứa representation body mới; cache dùng body đã lưu và cập nhật metadata theo quy tắc HTTP caching. `ETag` là validator cho representation, **không phải credential và không phải authorization decision**.

### 9.1. Request authenticated cần revalidate trong đúng security context

Một private cache lưu response của tenant A và gửi conditional request với `If-None-Match`. Origin vẫn phải xác thực caller và kiểm tra quyền trước khi trả `304`. Không coi `304` là quyền tiếp tục dùng body đã lưu nếu principal đã logout, role bị thu hồi hoặc tenant membership thay đổi.

Nếu application cache không có HTTP semantics, không tự diễn giải `304` như DTO rỗng hay cache miss bình thường. Adapter cần giữ stored body, kiểm tra status/validator, cập nhật metadata và đảm bảo request revalidation dùng đúng credential context.

### 9.2. ETag không nên là hash của secret

ETag có thể là opaque validator hoặc hash của representation. Không nhúng raw token, user email, tenant secret hoặc dữ liệu nhạy cảm vào ETag. Nếu validator phụ thuộc user/tenant, đảm bảo response không bị shared reuse sai; dùng `private`/`no-store` hoặc thiết kế variant/public representation phù hợp.

## 10. CDN và reverse proxy: cache key phải khớp contract của origin

Một CDN có thể có cấu hình cache key riêng:

- Chỉ dùng host/path, bỏ query hoặc chỉ giữ một số query params.
- Bỏ qua một số request headers để tăng cache hit rate.
- Cache hoặc bypass khi request có Cookie/Authorization theo rule.
- Override `Cache-Control`/TTL theo route.
- Chuẩn hóa `Accept-Encoding` hoặc locale theo cấu hình.

Do đó, `Vary` ở response **không bảo đảm** CDN custom configuration đã đưa các dimensions đó vào key. Cần kiểm tra effective cache key, bypass rules và origin response headers tại edge.

### 10.1. Hai pattern an toàn

**Public catalog:**

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=60, max-age=30
Vary: Accept-Encoding, Accept-Language
Content-Type: application/json
```

Origin cam kết body không phụ thuộc user/tenant; CDN key theo URI + các variants được khai báo. Request có Authorization nếu có chỉ được shared reuse khi response explicit cho phép và authorization không làm thay đổi representation.

**Private account:**

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json
```

CDN không lưu response user-specific; application không ghi vào shared Redis/Caffeine cache. Nếu private client cache được cho phép, policy riêng phải được xác định rõ.

### 10.2. Purge/invalidation là một phần của thiết kế

Khi catalog cập nhật, purge theo surrogate key/resource ID có thể hữu ích. Khi user bị revoke quyền, purge hoặc partition-version bump cần diễn ra theo authorization model. TTL ngắn **không thay thế** invalidation khi dữ liệu bị thu hồi khẩn cấp. Không dùng token làm surrogate key; dùng stable resource/tenant identifiers được kiểm soát và không nhạy cảm.

## 11. Spring Cache/Caffeine: application cache phải tự partition

Spring `RestClient` và `WebClient` là HTTP client APIs; bản thân việc dùng chúng **không tự động cung cấp một shared HTTP cache tuân thủ đầy đủ RFC 9111**. Spring Cache cũng không tự suy ra `Vary` hay Authorization semantics từ request/response. Nếu dùng `@Cacheable`, Caffeine hoặc Redis để cache DTO từ partner, ứng dụng chịu trách nhiệm thiết kế key, authorization order, TTL, invalidation và xử lý lỗi.

### 11.1. Cấu hình Caffeine bounded cache

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class PartnerCacheConfiguration {
    @Bean
    Cache<RepresentationKey, OrderDto> partnerOrderCache() {
        return Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();
    }
}
```

`maximumSize` giới hạn entry count, không giới hạn chính xác byte heap; DTO lớn cần size/weight policy. `expireAfterWrite` là TTL cứng theo thời điểm ghi, không phải HTTP freshness algorithm. Nếu cần tôn trọng `Cache-Control`, `Age`, `ETag`, `Vary` hoặc `304`, phải lưu và thực thi metadata tương ứng hoặc dùng HTTP cache implementation đã được kiểm định.

### 11.2. Lookup sau authorization với key theo context

```java
import com.github.benmanes.caffeine.cache.Cache;
import java.util.Locale;

public record FetchedOrder(
        OrderDto body,
        boolean applicationStorageAllowed) {}

public final class CachedOrderService {
    private final Cache<RepresentationKey, OrderDto> cache;
    private final OrderAuthorization authorization;
    private final PartnerOrderGateway gateway;

    public CachedOrderService(
            Cache<RepresentationKey, OrderDto> cache,
            OrderAuthorization authorization,
            PartnerOrderGateway gateway) {
        this.cache = cache;
        this.authorization = authorization;
        this.gateway = gateway;
    }

    public OrderDto find(
            AuthenticatedPrincipal principal,
            String tenantId, String orderId, Locale locale) {
        authorization.requireRead(
            principal, tenantId, orderId);

        long policyVersion =
            authorization.versionFor(principal, tenantId);
        RepresentationKey key = new RepresentationKey(
            "orders-partner", "GET",
            "/v1/orders/" + validateOrderId(orderId),
            tenantId, principal.cachePartitionId(),
            policyVersion, "application/json",
            locale.toLanguageTag(), "v1");

        OrderDto cached = cache.getIfPresent(key);
        if (cached != null) {
            return cached;
        }

        FetchedOrder fetched =
            gateway.fetch(tenantId, orderId, locale);
        // Gateway/policy evaluator phải trả false nếu response có
        // Cache-Control: no-store hoặc application storage bị cấm.
        if (fetched.applicationStorageAllowed()) {
            cache.put(key, fetched.body());
        }
        return fetched.body();
    }
}
```

`AuthenticatedPrincipal`, `OrderAuthorization`, `PartnerOrderGateway` và `validateOrderId` là types của ứng dụng. `FetchedOrder` là record gồm DTO và quyết định `applicationStorageAllowed` đã được tính từ response directives cùng policy nội bộ; gateway trả record này thay vì chỉ trả `OrderDto`. Ví dụ chỉ ghi khi policy cho phép; response `no-store` phải trả thẳng cho caller và không gọi `cache.put`. Đường get-then-fetch-then-put này có thể tạo duplicate fetch khi nhiều threads cùng miss; nếu cần coalesce, bổ sung single-flight theo key nhưng vẫn phải giữ khả năng từ chối lưu response. Cần bảo đảm authorization check chạy **trên mỗi call**, kể cả cache hit; cache không thay thế quyền truy cập. Nếu policy version thay đổi, key mới tự tách entry cũ; vẫn cần eviction để giải phóng memory và purge ngay khi dữ liệu phải bị thu hồi khẩn cấp.

### 11.3. Khi nào dùng @Cacheable?

```java
@Cacheable(
    cacheNames = "publicCatalog",
    key = "#tenantPartition + ':' + #catalogId + ':' + #locale",
    unless = "#result == null")
public CatalogItem loadPublicCatalog(
        String tenantPartition, String catalogId, Locale locale) {
    return partnerGateway.fetchCatalog(catalogId, locale);
}
```

Đây là minh họa cú pháp Spring Cache, không phải lời khuyên dùng SpEL ghép key chuỗi cho mọi ứng dụng. `tenantPartition` phải được tạo từ context đã xác thực; key nên là type bất biến hoặc custom `KeyGenerator` nếu có thể để tránh va chạm do ghép chuỗi. Nếu dữ liệu thật sự public và không phụ thuộc tenant, bỏ tenant khỏi key để tăng reuse. Nếu response phụ thuộc role/user, thêm security partition/version hoặc không cache.

Tránh đưa `Authentication`, raw JWT, cookie, API key hoặc toàn bộ `HttpServletRequest` vào SpEL key. Các object này có thể chứa secret, không ổn định và khó serialize/distribute.

## 12. Xây dựng HTTP-aware cache: tôn trọng Vary và freshness

Nếu ứng dụng tự viết một HTTP cache, tối thiểu phải quản lý:

1. Primary key theo method + target URI.
2. Stored response headers/body/status và thời điểm nhận.
3. `Vary` fields và giá trị request tương ứng lúc lưu.
4. Freshness calculation từ `Date`, `Age`, `Cache-Control`, `Expires` và resident time.
5. Request directives như `no-cache`, `no-store`, `max-age`, `min-fresh`, `max-stale` theo phạm vi hỗ trợ.
6. Response directives như `private`, `no-store`, `no-cache`, `public`, `s-maxage`, `must-revalidate`.
7. Validators `ETag`, `Last-Modified` và cách merge metadata từ `304`.
8. Authorization restriction cho shared cache.
9. Invalidation/purge và giới hạn dung lượng.
10. Redaction của headers/keys/metrics có chứa credential.

Đây là một giao thức có nhiều góc cạnh. Nếu chỉ cần cache một số GET của partner, thường nên chọn **application cache có key rõ ràng và TTL nghiệp vụ**, hoặc HTTP cache implementation đã được kiểm thử, thay vì tự triển khai một RFC cache nửa vời.

### 12.1. Vary metadata phải gắn với response đã lưu

Giả sử cache nhận:

```http
GET /catalog/42
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60
```

Cache phải giữ được variant context của request ban đầu. Nếu chỉ lưu body và TTL mà bỏ `Vary`, request `Accept-Language: en` có thể nhận body tiếng Việt.

Một implementation đơn giản có thể lưu metadata dạng:

```text
primaryKey:
  method: GET
  uri: https://catalog.example/v1/items/42
variant:
  varyNames:
    - accept-language
    - accept-encoding
  requestValues:
    accept-language: vi
    accept-encoding: gzip
response:
  status: 200
  cacheControl: public, max-age=60
  etag: "item-42-v7"
  storedAt: <timestamp>
  bodyRef: <opaque-body-reference>
```

Đây là schema minh họa, không phải chuẩn lưu trữ. Không đưa raw `Authorization` hoặc `Cookie` vào metadata khi không cần; nếu representation phụ thuộc chúng, chọn private partition hoặc không cache.

### 12.2. Không đơn giản hóa Vary thành map string

Một cache custom cần xử lý:

- Nhiều field names trong một `Vary`.
- Header name case-insensitive.
- Field có thể lặp nhiều dòng; cách hợp nhất/so khớp phụ thuộc field definition.
- Request field vắng mặt và field có giá trị rỗng là khác nhau.
- `Vary: *` không khớp request khác.
- Response mới có thể thay đổi `Vary`; stored metadata phải cập nhật đúng.
- `Accept-Encoding` có thể được transport tự thêm hoặc chuẩn hóa; cache phải nhìn request thực sự gửi trên wire.

Nếu không thể triển khai và test đầy đủ, đừng tự viết `VaryMatcher` chỉ bằng `Map<String,String>` rồi đưa vào shared cache production.

## 13. Cache-Control và request directives: các tình huống dễ nhầm

### 13.1. Request Cache-Control: no-cache

Caller có thể yêu cầu cache revalidate với origin trước khi reuse:

```http
GET /v1/catalog/42 HTTP/1.1
Cache-Control: no-cache
```

Đây không có nghĩa origin phải bỏ qua cache ở mọi tầng; nó yêu cầu cache không dùng stored response mà không validation theo semantics HTTP. Application cache custom phải tự diễn giải nếu muốn hỗ trợ request directive này.

### 13.2. max-age=0 và conditional validation

```http
GET /v1/catalog/42 HTTP/1.1
Cache-Control: max-age=0
If-None-Match: "catalog-42-v7"
```

Request có thể buộc response cần revalidate ngay, và `If-None-Match` cho phép origin trả `304` nếu validator còn phù hợp. Không nhầm `max-age=0` với `no-store`: response vẫn có thể được lưu nhưng không fresh để reuse mà không validation.

### 13.3. Stale response và stale-while-revalidate

Một số cache hỗ trợ extension directives:

```http
Cache-Control: public, max-age=30, stale-while-revalidate=60
```

Trong khoảng stale được cho phép, cache có thể trả bản cũ trong lúc revalidate nền theo semantics extension. Đây không phải directive nên bật tùy tiện cho account, inventory, authorization-sensitive data hoặc dữ liệu có thể bị revoke. Hỗ trợ phụ thuộc cache/CDN; kiểm tra cấu hình thực tế.

### 13.4. s-maxage không phải authorization bypass

```http
Cache-Control: public, max-age=10, s-maxage=60
```

`s-maxage` điều khiển freshness ở shared cache và có thể explicit cho phép shared reuse response chứa Authorization theo RFC. Nó **không** có nghĩa bỏ qua `Vary`, tenant isolation hoặc quyền truy cập. Nếu response cá nhân bị đánh dấu như vậy, hậu quả có thể là cross-user data disclosure trong suốt TTL.

## 14. Xử lý lỗi cache và invalidation

| Sự kiện | Cần làm |
| --- | --- |
| User logout/session revoked | Xóa partition private tương ứng hoặc tăng session/auth version; không để entry cũ được dùng lại |
| Role/scope thay đổi | Tăng authorization policy version hoặc purge các entries liên quan |
| User bị chuyển tenant | Tạo partition mới, invalidate partition cũ theo policy |
| Partner sửa representation | Purge theo resource/surrogate key hoặc chờ validator/TTL đúng |
| Locale/API version đổi | Cache key hoặc Vary phải tách representation |
| `Cache-Control: no-store` xuất hiện | Không lưu response ở tầng HTTP cache; application cache cần tuân thủ hợp đồng |
| Response `401`/`403` | Không biến lỗi auth thành một cached success; tránh cache negative auth result rộng |
| `304 Not Modified` | Dùng stored body đúng variant và cập nhật metadata; không coi 304 là body mới |
| Cache backend lỗi | Fail theo policy; không bypass authorization để đọc entry khác |
| Redis key bị lộ | Xem như metadata exposure; không đặt raw credential/PII trong key |

### 14.1. Cache miss không được làm mất authorization

Khi cache miss, gateway gọi partner. Khi cache hit, không gọi partner. Nhưng **cả hai đường phải đi qua cùng authorization check của service**. Nếu authorization chỉ được kiểm tra trong downstream API call, cache hit sẽ bỏ qua kiểm tra đó và tạo lỗ hổng.

### 14.2. Negative caching

Cache `404` hoặc `410` có thể hữu ích nếu contract cho phép, nhưng phải partition theo tenant/authorization context khi resource visibility khác nhau. Một tenant không nhìn thấy resource có thể nhận `404` trong khi tenant khác được phép; cache negative result theo URL chung có thể che resource hoặc tạo side channel.

Không cache `401`/`403` chung giữa principals. Token hết hạn, quyền thay đổi và challenge có thể khác theo user/tenant. Tôn trọng directives của origin và đặt TTL ngắn/partition đúng nếu có lý do rõ.

## 15. Observability: đo cache hit mà không làm lộ credential

Các metric có thể theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| `http_cache_lookup_total{cache, outcome}` | hit, miss, stale, bypass |
| `http_cache_variant_miss_total{reason}` | Không khớp `Vary` field |
| `http_cache_authorization_bypass_total` | Request authenticated không được shared cache reuse |
| `http_cache_private_response_total` | Response private/no-store |
| `http_cache_revalidation_total{outcome}` | 304, 200 modified, failure |
| `http_cache_eviction_total{reason}` | TTL, size, purge, auth version |
| `http_cache_partition_count` | Số partition theo loại, không dùng raw principal làm label |
| `http_cache_entry_age_seconds` | Tuổi entry khi reuse |
| `http_cache_cross_tenant_reject_total` | Phát hiện key/context không khớp tenant |

Đây là metric names minh họa, không mặc định được cung cấp bởi Spring/Caffeine/CDN. Không dùng access token, cookie, email, raw user ID hoặc full URL query làm labels. Dùng cache name, outcome/reason enum và partner alias hữu hạn.

### 15.1. Log an toàn khi variant miss

```text
cache=partner-orders
method=GET
route=/v1/orders/{id}
cache_outcome=miss
variant_dimensions=accept,accept-language,tenant-partition
authorization_partition=opaque
authorization_version=17
response_cache_control=private,no-store
trace_id=<trace-id>
```

Đây là log minh họa. `authorization_partition=opaque` chỉ là nhãn scope, không phải raw principal/token. Không log header values của Authorization/Cookie hoặc cache key đầy đủ nếu key chứa PII/signed query.

## 16. Kiểm thử application cache: cùng URI nhưng khác tenant không được trộn

Unit test cần chứng minh cache key thực sự khác khi security context hoặc representation dimension khác. Test không nên chỉ kiểm tra một method helper trả về string; hãy đưa các key vào cache và chứng minh mỗi partition nhận đúng giá trị.

### 16.1. JUnit 5 + Caffeine: tách tenant, principal và authorization version

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class RepresentationCacheIsolationTest {
    @Test
    void sameUriDoesNotShareAcrossTenantsOrPrincipals() {
        Cache<RepresentationKey, String> cache =
            Caffeine.newBuilder()
                .maximumSize(100)
                .expireAfterWrite(Duration.ofMinutes(1))
                .build();

        RepresentationKey tenantA = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 7,
            "application/json", "vi", "v1");
        RepresentationKey tenantB = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-B", "principal-B", 7,
            "application/json", "vi", "v1");

        cache.put(tenantA, "private-A");
        cache.put(tenantB, "private-B");

        assertEquals("private-A", cache.getIfPresent(tenantA));
        assertEquals("private-B", cache.getIfPresent(tenantB));
        assertEquals(2, cache.estimatedSize());
    }

    @Test
    void authorizationVersionSeparatesOldAndNewPermissions() {
        RepresentationKey beforeChange = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 7,
            "application/json", "vi", "v1");
        RepresentationKey afterChange = new RepresentationKey(
            "orders", "GET", "/v1/orders/42",
            "tenant-A", "principal-A", 8,
            "application/json", "vi", "v1");

        assertNotEquals(beforeChange, afterChange);
    }

    @Test
    void localeAndRepresentationVersionArePartOfTheKey() {
        RepresentationKey vietnamese = new RepresentationKey(
            "catalog", "GET", "/v1/items/42",
            "public", "public", 1,
            "application/json", "vi", "v1");
        RepresentationKey english = new RepresentationKey(
            "catalog", "GET", "/v1/items/42",
            "public", "public", 1,
            "application/json", "en", "v1");

        assertNotEquals(vietnamese, english);
    }
}
```

Các test này xác minh **application cache key design** dựa trên record ở phần 7. Chúng không chứng minh một CDN/HTTP cache tuân thủ `Vary`; cần test riêng edge configuration. Nếu dữ liệu public thực sự không phụ thuộc principal, hãy dùng public partition chung thay vì tạo partition theo từng user.

### 16.2. MockWebServer: conditional GET và ETag

Ví dụ test transport gửi validator và nhận `304`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class ConditionalGetTest {
    @Test
    void sendsIfNoneMatchForStoredRepresentation()
            throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse()
            .setResponseCode(304)
            .addHeader("ETag", "\"catalog-42-v7\"")
            .addHeader("Cache-Control", "private, no-cache")
            .addHeader("Vary", "Accept-Language"));
        origin.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(origin.url("/v1/catalog/42").toString()))
                .header("Accept-Language", "vi")
                .header("If-None-Match", "\"catalog-42-v7\"")
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(304, response.statusCode());
            assertEquals(
                "\"catalog-42-v7\"",
                response.headers().firstValue("ETag").orElseThrow());

            RecordedRequest recorded = origin.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals(
                "\"catalog-42-v7\"",
                recorded.getHeader("If-None-Match"));
            assertEquals("vi",
                recorded.getHeader("Accept-Language"));
        } finally {
            origin.shutdown();
        }
    }
}
```

Đây là test **conditional request trên wire**. Nó không phải HTTP cache đầy đủ và không kiểm tra merge stored body/metadata; adapter thật phải giữ body cũ đúng variant, xác thực caller, cập nhật freshness và trả representation phù hợp khi nhận `304`.

### 16.3. Kiểm thử shared-cache authorization policy

Nếu dùng CDN/reverse proxy thật, tạo test matrix với hai credentials khác nhau nhưng cùng URL:

1. Request A có Authorization A nhận response riêng A.
2. Request B có Authorization B tới cùng edge.
3. Assert edge không trả body A cho B.
4. Kiểm tra origin response directives và edge cache status.
5. Lặp lại khi response có `Vary: Authorization` nhưng **không** có directive cho phép shared reuse; cache phải tuân thủ RFC 9111.
6. Chỉ thử `public`/`s-maxage` trong fixture representation đã được xác minh public, và assert variant behavior.
7. Kiểm tra cookie/session variants và custom cache key rules.

MockWebServer không mô phỏng một CDN shared cache đầy đủ. Với cache appliance/edge thật, test phải chạy trên staging cùng cấu hình cache key, bypass rules và response-header overrides giống production.

## 17. Ma trận test và fault injection

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng URI, khác `Accept-Language`, response có `Vary` tương ứng | Chọn đúng variant |
| Cùng URI, khác `Accept-Encoding` | Không trả body encoding không phù hợp |
| Response thay đổi theo Origin/CORS | `Vary: Origin` hoặc cache policy phù hợp |
| `Vary: *` | Không reuse như variant bình thường |
| Request có Authorization qua shared cache, response không explicit allow | Không shared reuse |
| `Vary: Authorization` nhưng thiếu `public`/`s-maxage`/`must-revalidate` | Vary không bypass shared-cache restriction |
| Authenticated response có `Cache-Control: private` | Shared cache không lưu/reuse response |
| Response `no-store` | HTTP cache không lưu; app cache tuân thủ policy |
| Response `no-cache` | Có thể lưu nhưng phải revalidate trước reuse |
| Response có `Set-Cookie` nhưng không có cache directives | Không giả định Set-Cookie tự ngăn cache |
| Hai tenant cùng URL | Cache partition khác hoặc không cache |
| Cùng tenant, quyền tăng/giảm | Authorization version/invalidation đúng |
| User logout/revoke | Entry riêng không còn được dùng |
| `304 Not Modified` | Stored body đúng variant được giữ; metadata cập nhật |
| 401/403 | Không cache success của principal khác |
| Negative 404 | Partition theo visibility/tenant nếu cần |
| CDN bỏ qua Vary header | Test phát hiện edge key sai |
| Cache backend outage | Không bỏ qua authorization hoặc đọc nhầm partition |
| Raw token/cookie trong cache key | Test/log audit phát hiện và loại bỏ |
| Cache key chứa signed query/PII | Redact hoặc dùng opaque resource key |
| HTTP/2/gzip content negotiation | Variant encoding đúng với request thực trên wire |

## 18. Quy trình xử lý sự cố: user nhận dữ liệu của tenant khác

**Tình huống:** sau khi bật CDN cache cho `GET /v1/orders/{id}`, khách hàng A báo đôi lúc nhìn thấy thông tin của khách hàng B.

1. **Giảm rủi ro trước:** bypass/purge route có dữ liệu cá nhân ở shared cache; chuyển response sang `private, no-store` cho tới khi xác minh xong.
2. **Giữ bằng chứng an toàn:** cache status, edge POP, route template, tenant partition alias, trace ID và timestamps; không thu thập raw token/cookie để debug.
3. **Kiểm tra response origin:** `Cache-Control`, `Vary`, `Set-Cookie`, `ETag`, `Age` và mọi header có thể thay đổi representation.
4. **Kiểm tra effective edge key:** method, host, path, query, Vary fields, Authorization/Cookie bypass rules và custom cache policies.
5. **Kiểm tra origin inputs:** tenant lấy từ JWT claim, session hay request header? Role/ownership có làm thay đổi body/status không?
6. **Kiểm tra application cache:** key có chỉ dùng URI/resource ID không? Authorization check có chạy trước cache lookup không?
7. **Kiểm tra stale/invalidation:** logout, role change, tenant switch, partner update và purge có đồng bộ giữa các instances không?
8. **Tái hiện bằng hai principals:** cùng URI, hai tenant, hai role, hai locale và hai cookies; assert body/cache hit đúng partition.
9. **Sửa contract:** chọn `private`/`no-store` cho personalized data hoặc định nghĩa public representation thực sự; khai báo Vary cho đúng dimensions và cấu hình edge key tương ứng.
10. **Regression + rollout:** test edge staging, purge dữ liệu đã cache sai, kiểm tra audit/credential exposure và theo dõi cross-tenant rejection.

Nếu dữ liệu đã được trả sai user, xử lý như **data disclosure incident**: đánh giá phạm vi người nhận, thời gian, dữ liệu, log/audit và yêu cầu ứng phó nội bộ. Purge cache ngăn reuse tiếp theo nhưng không thu hồi bản dữ liệu đã được người khác nhận.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng URL làm key cho mọi response | Trộn locale, tenant, role hoặc user | Key theo representation/security context |
| Nghĩ `Vary` tự bảo vệ mọi dữ liệu Authorization | Shared cache có thể vi phạm authorization rules hoặc custom key | Tuân RFC 9111 và directives explicit |
| Dùng `Vary: Authorization` cho mọi personalized endpoint | Variant bùng nổ, lưu dấu credential, invalidation khó | Private/no-store hoặc app partition |
| Nghĩ request có Authorization thì cache tuyệt đối không được reuse trong mọi trường hợp | Bỏ qua các explicit shared-cache directives hợp lệ | Hiểu `public`, `s-maxage`, `must-revalidate` và review nội dung |
| Dùng `Vary: Cookie` như lớp authorization | Session variants lớn, cache config sai vẫn leak | `private`/`no-store` cho nội dung cá nhân |
| Nghĩ `Set-Cookie` tự động cấm cache | Shared cache có thể vẫn lưu response | Set Cache-Control phù hợp |
| Nhầm `no-cache` với `no-store` | Lưu response nhạy cảm ngoài ý muốn | Chọn directive đúng sensitivity |
| Coi `private` ngăn application cache server lưu | Annotation/header không điều khiển Caffeine/Redis tự động | App cache tự enforce policy |
| Dùng raw Bearer token làm cache key | Secret exposure, low hit rate | Principal/tenant + auth version |
| Hash token để thay raw token mà không xét quyền | Key vẫn phụ thuộc credential rotation, khó invalidation | Stable security context hoặc không cache |
| Cache lookup trước authorization check | Cache hit bypass permission check | Authorize trên mỗi call trước lookup |
| Dùng X-Tenant-Id do user gửi làm partition authority | User có thể chọn partition khác | Lấy tenant từ authenticated context |
| Bỏ qua locale/Accept/API version | Representation sai ngôn ngữ/format | Key/Vary đúng dimension |
| Dùng TTL dài cho quyền có thể revoke | User tiếp tục đọc dữ liệu đã mất quyền | Auth version/purge/no-store |
| Coi 304 là response body rỗng | Mất body hoặc trả DTO sai | Merge stored body và metadata đúng variant |
| Coi ETag là quyền truy cập | Validator không chứng minh authorization | Reauthorize khi revalidate |
| Cache 401/403 chung | Một principal ảnh hưởng principal khác | Partition hoặc không cache auth errors |
| Tin CDN tự tôn trọng Vary khi custom key bỏ header | Cross-user/locale leak | Kiểm tra effective edge configuration |
| Log cache key/URL query đầy đủ | Lộ PII/signed URL | Opaque key, route template, redaction |

## 20. Bài tập tình huống

**Tình huống 1.** Response có `Vary: Accept-Language` và `Cache-Control: public, max-age=60`. Request tiếng Việt và tiếng Anh có được dùng chung một variant không?

**Đáp án:** Không. Cache phải chọn variant theo Accept-Language; cùng URL không có nghĩa cùng representation.

**Tình huống 2.** Response có `Vary: Authorization` nhưng chỉ `Cache-Control: max-age=60`. Shared cache có được reuse response cho request chứa Authorization không?

**Đáp án:** Không. Vary không override shared-cache Authorization restriction; cần directive explicit cho phép shared reuse theo RFC 9111.

**Tình huống 3.** Response có `Cache-Control: public, s-maxage=30` và request chứa Bearer token. Có thể shared cache reuse không?

**Đáp án:** Về protocol có thể được explicit cho phép, nhưng chỉ an toàn nếu response thực sự không phụ thuộc user/tenant/role hoặc có variant contract đã được xác minh. Không gắn public/s-maxage vào personalized body.

**Tình huống 4.** Response có `Set-Cookie` nhưng không có `Cache-Control`. Có chắc CDN sẽ bỏ qua cache?

**Đáp án:** Không. Set-Cookie không tự thay thế cache directives; phải đặt private/no-store theo sensitivity và kiểm tra edge rules.

**Tình huống 5.** `Cache-Control: no-cache` có cấm lưu không?

**Đáp án:** Không. Response có thể được lưu nhưng phải revalidate trước khi reuse. `no-store` mới là directive cấm lưu theo HTTP cache rules.

**Tình huống 6.** Service dùng Caffeine cache theo orderId. Authorization check nằm trong partner gateway nên cache hit không gọi gateway. Lỗ hổng gì?

**Đáp án:** Cache hit bỏ qua authorization check. Kiểm tra quyền trên mỗi request trước cache lookup và partition key đúng tenant/principal.

**Tình huống 7.** Access token rotate mỗi 10 phút, team dùng raw token làm cache key. Vấn đề?

**Đáp án:** Hit rate giảm, cache entry tăng và token có thể xuất hiện trong metadata/dump/log. Dùng stable principal/tenant partition cùng authorization version hoặc không cache.

**Tình huống 8.** Origin trả `304 Not Modified` sau conditional request. Có thể trả body rỗng cho caller không?

**Đáp án:** Không nếu cache có stored body hợp lệ. 304 chỉ xác nhận representation chưa đổi; cache cần dùng body đã lưu đúng variant và cập nhật metadata.

**Tình huống 9.** Hai tenants cùng URL nhưng khác quyền. `Vary: X-Tenant-Id` có đủ để cache an toàn?

**Đáp án:** Chưa đủ. Header tenant phải được xác thực/ủy quyền; shared cache auth rules vẫn áp dụng. Với dữ liệu cá nhân, private/no-store hoặc application cache partition theo tenant/principal/authz version.

**Tình huống 10.** CDN cache public catalog nhưng bỏ qua Accept-Language trong custom key dù origin gửi Vary. Kết quả?

**Đáp án:** Edge có thể trả sai ngôn ngữ. Phải sửa effective cache key hoặc bỏ biến thể đó nếu representation không thực sự thay đổi.

## 21. Checklist triển khai production

### HTTP cache semantics

- [ ] Đã xác định cache là private HTTP, shared HTTP, transport cache hay application cache.
- [ ] Primary key và secondary variant dimensions được xác định đúng.
- [ ] `Vary` liệt kê mọi request header thực sự ảnh hưởng representation; `Vary: *` được xử lý đúng.
- [ ] Request chứa Authorization không bị shared cache reuse nếu response chưa explicit cho phép theo RFC 9111.
- [ ] `Vary: Authorization` không bị dùng như cách thay thế authorization/shared-cache directives.
- [ ] `public`, `s-maxage`, `must-revalidate`, `private`, `no-cache`, `no-store` được chọn theo sensitivity và contract.
- [ ] Không dựa vào Set-Cookie để tự ngăn cache.
- [ ] ETag/Last-Modified/304 được xử lý đúng; revalidation vẫn xác thực caller.

### Tenant, user và application cache

- [ ] Authorization chạy trước cache lookup trên mọi request, kể cả hit.
- [ ] Key có partner/resource/method và representation dimensions cần thiết.
- [ ] Tenant/principal partition lấy từ context đã xác minh, không tin header tùy ý.
- [ ] Authorization/permission version hoặc invalidation xử lý role/revoke/logout/tenant switch.
- [ ] Không đưa raw token, cookie, API key, PII hoặc signed query vào key/log/metric.
- [ ] Cookie store/cache được cô lập theo session/tenant khi cần; hiểu cookie domain/path/secure và không có port scoping.
- [ ] Response private/no-store không bị ghi vào shared application cache trái policy.
- [ ] Negative caching không làm lẫn visibility giữa principals.

### Edge, test và vận hành

- [ ] CDN/reverse proxy effective cache key khớp Vary và query/header policy của origin.
- [ ] Đã test hai Authorization principals cùng URL trên staging edge.
- [ ] Unit test Caffeine key partition theo tenant, principal, authorization version, locale/API version.
- [ ] Mock HTTP test conditional GET, If-None-Match và 304 handling.
- [ ] Test Set-Cookie, Vary: Cookie, Vary: Origin và Vary: Accept-Encoding.
- [ ] Test no-store/no-cache/private/public/s-maxage theo từng loại response.
- [ ] Có purge/invalidation cho update, logout, revoke và permission changes.
- [ ] Metrics phân biệt hit/miss/variant miss/revalidation/bypass mà không lộ credential.
- [ ] Có playbook xử lý cross-tenant cache leak và quy trình data disclosure incident.

**Ghi nhớ:** `Vary` giúp HTTP cache chọn đúng representation theo request headers; nó **không thay thế authorization**. Shared cache không được reuse response cho request có `Authorization` trừ khi origin explicit cho phép theo RFC 9111. Dữ liệu user/tenant thường nên dùng `private` hoặc `no-store`; application cache phải tự partition theo context đã xác thực, chạy authorization trước lookup và invalidate khi quyền đổi. Không dùng raw token/cookie làm key. Hãy kiểm thử **hai principals cùng URL trên cache thật**, vì một cache hit nhanh nhưng sai tenant là lỗi bảo mật dữ liệu.
