# Rủi ro cache HTTP dùng chung với phản hồi cá nhân hóa

## 1. Một cache HIT sai có thể trở thành sự cố lộ dữ liệu

Trong chương **Bảo mật** của **DATA_CACHING**, cache được học để giảm độ trễ, giảm tải nguồn dữ liệu và kiểm soát đúng đắn, độ mới, dung lượng. Nhưng với **HTTP shared cache** — như CDN, reverse proxy hoặc gateway lưu response để phục vụ nhiều client — việc tăng hit rate bằng cách lưu nhầm **phản hồi cá nhân hóa** có thể trở thành lỗi phân quyền hoặc lộ dữ liệu.

Giả sử một trang tài khoản:

~~~http
GET /account/overview HTTP/1.1
Host: shop.example.test
Cookie: session=user-a-session
~~~

Origin trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<h1>Xin chào, khách hàng A</h1>
<p>Số dư ưu đãi: 1.200.000 VND</p>
~~~

Nếu CDN được cấu hình cache `GET /account/overview` theo **URL duy nhất**, nó có thể lưu response của A, rồi trả cho B:

~~~http
GET /account/overview HTTP/1.1
Host: shop.example.test
Cookie: session=user-b-session
~~~

~~~http
HTTP/1.1 200 OK
Age: 12
Content-Type: text/html

<h1>Xin chào, khách hàng A</h1>
<p>Số dư ưu đãi: 1.200.000 VND</p>
~~~

Đây không phải một stale read thông thường. **Response của A đã vượt qua ranh giới người dùng**, cho dù Redis, database và logic xác thực ở origin đều có thể hoạt động đúng ở lần request đầu. **Một HIT không đúng phạm vi chia sẻ là lỗi bảo mật, không phải thành công hiệu năng**.

Các tình huống tương tự gồm: trang HTML server-side render thông tin người dùng, API `/me`, giá hợp đồng riêng theo tenant, kết quả tìm kiếm theo entitlement, số dư, địa chỉ giao hàng, báo giá ưu đãi, hoặc link tải có chữ ký.

### 1.1. Shared cache và private cache không cùng ranh giới tin cậy

~~~mermaid
flowchart LR
    A["Browser A / session A"] --> C{"CDN shared HTTP cache"}
    B["Browser B / session B"] --> C
    C --> G["Reverse proxy / API gateway"]
    G --> O["Spring Boot origin + Security"]
    O --> D[("Source DB")]
    A --> PA["Browser A private HTTP cache"]
    B --> PB["Browser B private HTTP cache"]
~~~

- **Private browser HTTP cache** chỉ được sử dụng trong ngữ cảnh cache cá nhân theo HTTP semantics và quy tắc browser. Nó vẫn có rủi ro trên thiết bị dùng chung; không phải một kho bí mật tuyệt đối.
- **Shared HTTP cache** có khả năng tái sử dụng response giữa nhiều request/client. Nếu response của A được lưu như bản công khai, caller B có thể nhận dữ liệu của A mà request B không đi tới origin để kiểm quyền.
- **Spring Cache/Caffeine/Redis** lưu DTO hoặc kết quả phương thức trong backend là tầng khác: có thể lưu theo trusted tenant/user scope, nhưng không tự bảo vệ việc CDN lưu lại HTTP response đã được tạo.
- **Nguồn chính thức** như DB vẫn cần authorization; không được kỳ vọng nó sẽ chạy trên một CDN HIT.

### 1.2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP **shared cache** với private cache và cache nội bộ của Spring/Redis/Caffeine.
2. Giải thích cách response cá nhân hóa bị cache theo URL và tái sử dụng sai giữa user/tenant.
3. Chọn `Cache-Control: private`, `no-store`, `no-cache`, `public`, `max-age` và `s-maxage` đúng semantics.
4. Hiểu giới hạn của `Vary: Cookie`, `Vary: Authorization` và `Set-Cookie`; không coi chúng là kiểm soát phân quyền.
5. Thiết kế URL, query, content negotiation, ETag/304 và CDN cache key an toàn.
6. Tách nội dung công khai có thể cache khỏi nội dung riêng cần quyền và source validation.
7. Cấu hình Spring MVC/Spring Security cùng CDN/reverse proxy theo nguyên tắc deny-by-default cho route cá nhân hóa.
8. Thử với hai tài khoản/tenant, nhiều cạnh CDN, trạng thái đăng nhập/đăng xuất và dữ liệu bị thu hồi.
9. Quan sát HIT/MISS/BYPASS, response headers, cache age, freshness, data-scope violations và sự cố security.
10. Lập runbook xử lý khi đã phát hiện shared cache phát nhầm dữ liệu.

## 2. Mô hình đe dọa: ai kiểm soát response, key và nơi lưu?

### 2.1. Đường đi có nhiều quyết định cache độc lập

~~~mermaid
flowchart TD
    U["Browser đã đăng nhập"] --> BC{"Browser HTTP cache"}
    BC -- MISS --> EDGE{"CDN / edge shared cache"}
    EDGE -- MISS --> RP{"Reverse proxy cache"}
    RP -- MISS --> APP["Spring Boot origin"]
    APP --> SVC{"Spring @Cacheable DTO"}
    SVC -- MISS --> DB[("DB / service nguồn")]
    SVC -- HIT --> APP
~~~

Một request có thể bị HIT ở browser, CDN, reverse proxy hoặc backend. Các tầng **không tự chia sẻ cấu hình key/TTL/invalidation** với nhau:

| Tầng | Key/selection phổ biến | Lưu gì? | Rủi ro chính |
| --- | --- | --- | --- |
| Browser cache | URI + `Vary` + HTTP rules | HTTP response/metadata | Thiết bị chung, logout, lưu thông tin nhạy cảm |
| CDN edge | Effective cache key của nhà cung cấp + rules | HTTP response | Reuse giữa account/tenant, cache poisoning |
| Reverse proxy | `proxy_cache_key`/equivalent, cache zones | HTTP response | Bỏ qua Cookie/Authorization/query |
| Spring `@Cacheable` | Cache name + SpEL/KeyGenerator | Method result/DTO | Thiếu trusted tenant/user scope |
| Caffeine | Java key/value trong JVM | Local objects | Mutable/cross-request keys, missed invalidation |
| Redis shared | Physical key + serializer/TTL | DTO/state theo ứng dụng | Key collision, privilege scope, stale |
| DB/authoritative service | Primary key, tenant predicate, transaction | Nguồn chính thức | Phải kiểm quyền mỗi nghiệp vụ |

Một URL có thể được CDN cache an toàn **chỉ khi** mọi representation mà CDN có thể tái sử dụng cho key đó đều đúng phạm vi chia sẻ.

### 2.2. Dữ liệu nào làm response trở thành cá nhân hóa?

Response phụ thuộc một hoặc nhiều điều kiện sau cần được kiểm tra như ứng viên **không shared-cache**:

- Người dùng hiện tại (`principal`, user ID, role, permission/entitlement).
- Tenant/organization, partner account, contract, plan hoặc mức giá riêng.
- Session/cookie chứa trạng thái giỏ hàng, ưu đãi, A/B assignment chỉ cho một account.
- Token trong header `Authorization`, API key hoặc URL ký.
- Địa chỉ, phương thức thanh toán, hóa đơn, lịch sử đơn hàng, số dư, thông báo.
- Quá trình đăng nhập/đăng xuất, OAuth callback và response `Set-Cookie` chứa session credentials.
- Thông tin khu vực/tiền tệ/ngôn ngữ **nếu** body biến đổi — có thể công khai theo biến thể nhưng phải chọn key đúng.
- Trạng thái xác thực API như `401`/`403` hoặc redirect có đích riêng theo caller.

Không phải mọi request có Cookie đều trả dữ liệu riêng, và không phải mọi request không có Cookie đều là công khai. **Phải phân loại response theo ngữ nghĩa và quyền**, không dựa duy nhất vào sự có mặt của một header.

### 2.3. Đối tượng tấn công và sai sót có thể xảy ra

Một người dùng bình thường có thể:

- Gửi request tới một URL mà tài khoản khác đã truy cập trước.
- Đăng nhập rồi đăng xuất trên thiết bị dùng chung.
- Thay locale/currency/query parameters được API cho phép.
- Truy cập sau khi bị thu hồi quyền hoặc chuyển tenant.

Một cấu hình sai có thể:

- Bật “cache everything” cho dynamic HTML theo URL.
- Bỏ qua query params hoặc cookies mà origin thực sự sử dụng.
- Gắn `Cache-Control: public` toàn cục cho mọi `200`.
- Strip `Set-Cookie` khỏi response nhưng vẫn giữ body cá nhân hóa.
- Cache `302` redirect hoặc `403` theo key không chứa scope.
- Trả response `304` dựa trên validator của representation thuộc user khác.
- Dùng cache worker/edge script tự `put` response mà không kiểm policy.

Cần đánh giá hành vi của **cả origin và edge**, không chỉ đọc source code Spring.

### 2.4. Những thuộc tính an toàn phải luôn giữ

1. **Authorization:** caller chỉ xem được data được phép.
2. **Isolation:** tenant A không nhận response của tenant B, kể cả khi IDs giống nhau.
3. **Freshness:** quyền vừa thu hồi không được tái dùng theo cache policy không phù hợp.
4. **Integrity:** cache không gộp hai representations khác nhau dưới một key.
5. **Confidentiality:** token/PII không bị lưu vào shared storage ngoài ý định.
6. **Availability:** purge/bypass không tạo DB/source stampede ngoài khả năng chịu tải.
7. **Auditability:** có thể xác định cache tier, policy và phạm vi sự cố mà không cần log bí mật.

## 3. Cache-Control: hiểu đúng trước khi gắn headers

### 3.1. Các directive quan trọng

| Response directive | Semantics đối với HTTP caching | Lỗi hiểu phổ biến |
| --- | --- | --- |
| `public` | Response có thể được lưu bởi shared cache khi các điều kiện HTTP khác đáp ứng | Cho rằng body riêng tư cũng tự an toàn |
| `private` | Shared cache không được lưu toàn bộ response theo semantics liên quan | Cho rằng browser cũng bị cấm lưu |
| `no-store` | Cache không được lưu request/response theo quy tắc HTTP caching | Dùng nhầm `no-cache` thay thế |
| `no-cache` | Được lưu nhưng phải revalidate trước khi reuse | Hiểu thành không bao giờ lưu |
| `max-age=60` | Freshness lifetime 60 giây cho cache áp dụng | Nghĩ DB chắc chưa đổi trong 60 giây |
| `s-maxage=300` | Freshness lifetime riêng cho shared cache | Dùng cho dữ liệu riêng và vô tình cho phép lưu |
| `must-revalidate` | Không được reuse stale mà không revalidation theo điều kiện tiêu chuẩn | Cho là không có dữ liệu cache |
| `immutable` | Tối ưu revalidation cho representation bất biến trong freshness window | Đặt cho profile/permission |
| `no-transform` | Hạn chế intermediary biến đổi representation theo HTTP semantics | Coi là chỉ thị không cache |
| `stale-while-revalidate=N` | Cho phép dùng stale trong giới hạn theo semantics và policy hỗ trợ | Đặt cho quyền vừa bị thu hồi |
| `stale-if-error=N` | Cho phép stale trong lỗi khi đúng điều kiện/implementation | Che lỗi xác thực bằng dữ liệu cũ |

Với nội dung cực kỳ nhạy cảm, `no-store` thường là directive quan trọng nhất để tránh lưu ở HTTP caches. Thêm `private` có thể làm ranh giới truyền đạt rõ ràng hơn, nhưng **`no-store` không xóa các bản đã bị lưu từ trước**, không kiểm soát screenshot/download hay mọi loại log/telemetry.

### 3.2. Ba response mẫu cho ba loại dữ liệu

**Dữ liệu công khai, không theo người dùng:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300

{"id":42,"category":"accessories"}
~~~

Dùng được với shared cache **nếu** quyền dùng chung, HTTP metadata, request variants và contract nguồn phù hợp. `s-maxage` dành cho shared cache, có thể khác freshness của private cache.

**Hồ sơ riêng theo người dùng:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","shippingAddress":"..."}
~~~

Shared HTTP cache theo chuẩn không được lưu. Browser HTTP cache cũng không nên lưu do `no-store`. Điều này **không có nghĩa** browser/devtools/OS hoặc các hệ lưu trữ khác không bao giờ có dấu vết dữ liệu.

**Dữ liệu riêng nhưng có lý do dùng private revalidation:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "profile-u42-v9"

{"userId":"u42","displayName":"An"}
~~~

Ví dụ này chỉ dành cho tình huống ứng dụng **chấp nhận browser private cache lưu response** và có kiểm soát revalidation đúng tài khoản. `no-cache` **cho phép lưu**, nên không phải lựa chọn mặc định cho PII nhạy cảm hoặc thiết bị dùng chung.

### 3.3. Không gắn public/s-maxage toàn cục

Sai:

~~~java
// Cấu hình minh họa sai: áp dụng cho mọi response,
// kể cả /me, /orders, trang HTML có session.
response.setHeader("Cache-Control", "public, max-age=3600");
~~~

Một endpoint riêng có thể trả:

~~~http
Cache-Control: public, max-age=3600
Set-Cookie: session=...
~~~

Nếu CDN lưu và phát lại, body và đôi khi cả cookie có thể bị lộ. **Public chỉ đúng khi representation thực sự public**, bất kể endpoint có authentication tùy chọn hay không.

### 3.4. Authorization request có quy tắc riêng, nhưng đừng dựa vào may mắn

Theo HTTP shared caching semantics, một cache dùng chung thường **không được reuse response cho request mang `Authorization`** trừ khi response có các directive cụ thể cho phép reuse. Các directive như `public`, `s-maxage` hoặc `must-revalidate` có thể tạo điều kiện reuse theo tiêu chuẩn trong tình huống thích hợp.

Vì vậy không nên suy “có Bearer token thì CDN chắc chắn không lưu”. Một cấu hình CDN bypass sai hoặc origin gắn `public`/`s-maxage` vẫn có thể dẫn tới reuse ngoài ý định. Với response cá nhân hóa, dùng `private, no-store` và kiểm tra **effective CDN policy**.

### 3.5. Browser request Cache-Control không thay policy ở origin

~~~http
GET /me/profile HTTP/1.1
Cache-Control: no-cache
~~~

Chỉ thị từ client này hướng cache revalidate theo request semantics; nó **không sửa được response private đã bị CDN cấu hình lưu sai**, và không bảo đảm xóa bản đang tồn tại. Origin phải trả headers đúng; CDN phải được cấu hình không lưu route/data riêng.

### 3.6. no-store không thay các biện pháp chống lưu ở nơi khác

Ngay cả khi HTTP caches tuân thủ `no-store`:

- JavaScript app vẫn có thể lưu payload vào `localStorage`/IndexedDB nếu được viết như vậy.
- Service Worker có thể có logic Cache API tùy chỉnh cần audit riêng.
- Reverse proxy/nginx access logs có thể ghi query chứa bí mật nếu cấu hình sai.
- Browser history, screenshot, download, crash reports và monitoring có vòng đời riêng.
- HTTP/2 push hoặc ứng dụng tự lưu bản sao phải được kiểm tra theo môi trường.

Bài này tập trung vào **HTTP shared caching**; những kênh lưu khác vẫn thuộc security/data retention review.

## 4. Cookie, Set-Cookie và Authorization: không có “Vary thần kỳ”

### 4.1. Set-Cookie không tự động biến response thành non-cacheable

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=abc; Secure; HttpOnly; SameSite=Lax
Cache-Control: public, max-age=600
Content-Type: text/html

<html>Đơn hàng của khách hàng A</html>
~~~

**Chỉ có `Set-Cookie` không phải một cơ chế cấm cache đáng tin theo HTTP semantics.** Một số CDN mặc định bypass hoặc xử lý đặc biệt response có Set-Cookie, nhưng hành vi phụ thuộc provider và rule. Nếu proxy được thiết lập strip header trước khi lưu/forward, body cá nhân hóa có thể vẫn bị cache.

Không đánh dấu response chứa session identity/đơn hàng là public. Tách endpoint phát cookie khỏi public cached content nếu cần.

### 4.2. Vary: Cookie không phải chính sách bảo mật

~~~http
Vary: Cookie
~~~

Về mặt HTTP, `Vary` cho cache biết phải so một request header khi chọn stored response. Nó **không xác thực cookie, không kiểm quyền và không bảo đảm CDN tôn trọng hoặc key hóa toàn bộ Cookie**. Cookie raw thường gồm tracking/session/cart IDs thay đổi liên tục, làm key cardinality tăng mạnh và dễ gây hit rate thấp.

Nếu CDN bỏ qua Cookie trong effective key dù origin gửi `Vary: Cookie`, một response cá nhân hóa vẫn có thể bị trả sai. Nếu CDN có cơ chế whitelist cookies, bạn vẫn phải chứng minh mọi chiều ảnh hưởng body đã được xét và secrets không bị đưa vào logs/metadata.

### 4.3. Vary: Authorization cũng không thay quyền truy cập

~~~http
Vary: Authorization
~~~

Đặt raw bearer token làm cache variant không phải một thiết kế mặc định an toàn. Token rotation tạo key lạnh, dữ liệu có thể phụ thuộc entitlement thay đổi dù token cũ vẫn còn, và CDN/edge code có thể bỏ qua `Vary`. Không được suy `Vary: Authorization` là kiểm soát isolation thay cho authorization ở backend.

Với profile/PII, giải pháp thích hợp thường là **không shared-cache response**, không phải tìm cách tạo một shared cache entry riêng cho mỗi access token.

### 4.4. Cookie vắng mặt không bảo đảm anonymous/public

Một request không có Cookie vẫn có thể dùng:

~~~http
Authorization: Bearer ...
X-Api-Key: ...
X-Tenant-Id: ...
~~~

Header `X-Tenant-Id` do client gửi không phải trusted tenant scope trừ khi được xác minh. Dữ liệu cá nhân hóa cũng có thể đến từ signed URL hoặc query param. Chính sách bypass phải dựa vào **route/data classification và effective authentication context**, không chỉ cookie presence.

### 4.5. Logout và session rotation không tự xóa bản cache

Nếu A logout, một CDN entry bị lưu sai vẫn có thể tồn tại đến khi expire/purge. Thay session ID không bảo đảm xóa response đã được lưu under URL-only key. Nếu sử dụng private browser cache cho dữ liệu ít nhạy cảm, quy trình logout có thể cần cache clearing theo policy; **không dựa duy nhất vào logout để sửa shared-cache leak**.

### 4.6. Khi nào một request đã đăng nhập vẫn có thể phục vụ public content?

Ví dụ `GET /public/categories` trả cùng JSON cho mọi người dùng, bất kể header `Cookie`/`Authorization` có mặt. Nếu thật sự công khai và **không phản ánh account, campaign cá nhân, giá riêng hoặc CSRF/session token**, có thể thiết kế CDN cache **public representation**. Cần:

- Không dùng auth context để thay body hoặc cache-relevant headers.
- Đảm bảo route không đưa `Set-Cookie` riêng vào response shared-cacheable.
- Xác định request header nào ảnh hưởng content negotiation công khai.
- Đánh giá HTTP Authorization semantics và cấu hình CDN rõ ràng.
- Test request authenticated và anonymous trên cùng URL.

**Quyết định cache dựa trên representation và ranh giới được phép chia sẻ, không chỉ URL có chữ public.**

## 5. Vary và cache key: phân biệt biến thể công khai với ranh giới cá nhân

### 5.1. Vary giải quyết chọn representation, không giải quyết authorization

Cùng URI công khai có thể trả tiếng Việt hoặc tiếng Anh:

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language

{"id":42,"name":"Bàn phím"}
~~~

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: en-US
~~~

Nếu origin trả tên `Keyboard`, shared cache cần phân biệt các representations theo `Accept-Language`. Đây là **biến thể công khai**; mỗi biến thể đều được phép cho mọi caller đủ điều kiện truy cập public endpoint.

Nhưng với:

~~~http
GET /me/profile HTTP/1.1
Authorization: Bearer <access-token-for-A>
~~~

thì body chỉ được phép cho A. Bảo mật không chỉ là “có thêm một biến thể cho A”: có thể còn quyền vừa bị thu hồi, scope token, điều kiện dữ liệu theo tenant, hoặc policy không cho shared cache lưu PII. **Hãy chọn không shared-cache thay vì cố mô phỏng authorization bằng Vary**.

### 5.2. Các chiều public variation thường gặp

| Request field / URI dimension | Khi nào ảnh hưởng output | Hướng xử lý |
| --- | --- | --- |
| `Accept-Language` | Bản dịch khác nhau | `Vary: Accept-Language` hoặc locale trong URL |
| `Accept` | JSON/HTML/CSV khác nhau | `Vary: Accept` hoặc format trong URL |
| `Accept-Encoding` | Gzip/Brotli/identity bytes khác nhau | `Vary: Accept-Encoding` hoặc provider-managed compression |
| `Origin` | `Access-Control-Allow-Origin` thay theo allowlist | `Vary: Origin` khi cần |
| Query `format` | JSON/CSV | CDN key phải xét parameter format |
| Query `currency` | Giá công khai theo currency | Key đầy đủ và kiểm đơn vị |
| Path `/vi/` | Locale đã nằm trong URI | Không thêm chiều header nếu không còn negotiate |
| `User-Agent` | Thực sự tạo representation khác | Hạn chế raw cardinality, chuẩn hóa hợp lệ |
| `Cookie`/`Authorization` | User-specific body hoặc quyền | Thường bypass shared cache và dùng private/no-store |

`Vary` là response header; `Content-Language` và `Content-Encoding` mô tả response. Một value được phân biệt theo `Vary` vẫn phải chịu **Cache-Control và các điều kiện khác** trước khi được lưu/reuse.

### 5.3. CDN custom cache key có thể bỏ qua Vary

Một số edge products áp policy theo **cache key** tự cấu hình hoặc chỉ tôn trọng subset của `Vary`. Origin có thể trả:

~~~http
Vary: Accept-Language, Accept-Encoding
~~~

nhưng CDN vẫn key theo:

~~~text
scheme + host + path
~~~

Khi đó người dùng tiếng Việt có thể nhận body tiếng Anh; nếu chiều bị bỏ qua là account/user thì có thể lộ dữ liệu. **Đừng kết luận CDN an toàn chỉ bằng cách đọc header origin.** Kiểm effective policy qua staging/CDN, including query normalization, cookie forwarding, auth rules, cache tags, response transformations và edge workers.

### 5.4. Key collision giữa các tenants rất nguy hiểm

Giả sử cùng resource ID tồn tại ở hai tenants:

~~~text
Tenant t17, invoice 42 -> account A
Tenant t18, invoice 42 -> account B
~~~

Một service nội bộ chỉ key `invoice:42` đã có nguy cơ lộ dữ liệu khi `@Cacheable` HIT. Nếu response đó còn bị CDN cache theo `/invoice/42`, lỗi có hai tầng.

Giải pháp:

- Kiểm quyền và trusted tenant **trước** khi đọc DTO.
- Không shared-cache invoice/PII HTTP response.
- Nếu backend cache riêng, key cần tenant+resource+permission dependencies hợp lệ.
- Khi quyền hoặc ownership thay đổi, invalidation/version mechanism phải được xác minh.
- Test bằng **hai tenants có ID trùng** để phát hiện.

### 5.5. Vary: * không phải một wildcard để sửa key bảo mật

~~~http
Vary: *
~~~

Theo HTTP semantics, `Vary: *` chỉ ra không thể dùng thông thường request-header comparison để xác định response tương đương; shared cache không được dùng response đó để đáp ứng request sau theo cách tái sử dụng bình thường. Nhưng **đừng lấy `Vary: *` thay cho `private, no-store`** cho PII, vì mục tiêu là không lưu dữ liệu nhạy cảm ở HTTP caches, không chỉ cản reuse.

### 5.6. Cardinality và cache key normalization

Giả sử endpoint công khai có:

~~~text
100.000 URLs
× 3 locales
× 2 formats
× 3 encodings
= 1.800.000 potential variant slots
~~~

Số slot tiềm năng tăng theo tích của những chiều thực sự khác nhau. Thêm raw session cookie/trace ID khiến gần như mỗi request có key riêng, nhưng vẫn **không biến shared cache thành kho user data an toàn**. Ưu tiên các biến thể công khai hữu hạn và nguồn tin cậy.

Không chuẩn hóa quá mức: case folding sai cho resource IDs, bỏ qua query parameter có nghĩa, hoặc gộp `currency=USD` và `currency=VND` có thể làm cache collision. Cần test sự tương đương **theo contract API thực**.

## 6. Các mẫu lỗi phổ biến khiến response riêng bị cache dùng chung

### 6.1. Dynamic HTML được xem như static HTML

Một frontend server-side rendered (SSR) có route:

~~~text
/dashboard
/checkout
/account
/orders/42
/notifications
~~~

CDN nhận `GET` và `200` rồi tự lưu vì “cache all HTML”. Nhưng SSR origin đã chèn tên, số dư, token hoặc đơn hàng của caller vào HTML. Edge HIT sau đó có thể trả dữ liệu của A cho B.

**Cách phòng vệ:** không shared-cache toàn bộ HTML đã cá nhân hóa. Tách shell công khai khỏi nội dung riêng hoặc dùng cache policy riêng cho route/user content; kiểm tất cả headers sau các tầng proxy. Một trang `/dashboard` không an toàn chỉ vì phần lớn HTML template giống nhau.

### 6.2. Fragment công khai + fragment riêng bị ghép trước CDN

~~~text
Origin:
  common header/category navigation
  + personalized "Hello, A"
  + A's order count
  -> one HTML response

CDN:
  caches whole HTML document because common parts are large.
~~~

Dù 95% bytes là công khai, **5% cá nhân hóa khiến cả representation thành riêng**. Muốn có cache lợi ích:

- CDN cache **public shell** không chứa dữ liệu nhận diện.
- Client gọi `/me/summary` riêng với `private, no-store`.
- Hoặc server dùng kiến trúc fragment composition có **security boundary và cache policy riêng**; phải thử edge behaviors và chống trộn fragments.
- Tránh đưa session token/CSRF token cá nhân vào static HTML được shared-cache.

### 6.3. API trả giá hợp đồng theo tenant dưới public URL

~~~text
GET /catalog/prices?sku=42
  tenant t17 -> 129000
  tenant t18 -> 115000
~~~

Nếu CDN cache URL và bỏ tenant context, caller t18 có thể nhận giá t17. Ngay cả khi không lộ PII, đây có thể là **rò điều khoản thương mại** và làm sai nghiệp vụ.

Không nên sửa bằng cách đưa tenant từ query param do client tự gửi vào key mà chưa authorization. Đối với giá riêng theo contract, thường cần **bypass shared HTTP cache**, dùng backend scoped cache nếu được phép và xác nhận giá authoritative ở bước giao dịch.

### 6.4. Redirect cá nhân hóa hoặc đăng nhập

~~~http
HTTP/1.1 302 Found
Location: /account/u42/onboarding
~~~

Nếu redirect theo user bị shared-cache, caller khác có thể bị chuyển đến đường dẫn user A hoặc nhìn thấy thông tin định danh trong URL. Không cho rằng “302 không có body” nên vô hại; **Location, status, headers** cũng là một phần response có thể bị tái sử dụng.

Với sign-in/sign-out/OAuth callback và authorization flow, mặc định no-store/bypass ở HTTP shared cache, kiểm session/Cookie/security response headers.

### 6.5. Cache nhầm phản hồi lỗi phân quyền

Một endpoint trả `403` hoặc `404` có thể dựa trên quyền:

~~~text
GET /documents/42:
  User A có quyền -> 200
  User B không có quyền -> 404 để tránh lộ tồn tại
~~~

Một cache key theo URL không biết sự khác nhau có thể:

- Lưu `404` của B rồi trả cho A (denial hoặc lỗi UX).
- Lưu `200` của A rồi trả cho B (**data leak**).

Không cố đưa phân quyền vào HTTP cache key nếu data private; dùng cache policy không shared-cache và kiểm quyền ở origin/backend. Đặc biệt, một số status có thể có cacheability theo HTTP mặc định hoặc explicit headers; đừng dựa vào giả định “lỗi thì không cache”.

### 6.6. Một middleware tự thêm Set-Cookie vào trang public

Trang vốn công khai nhưng middleware phát session/tracking cookie:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Set-Cookie: session=user-a-opaque-id; Secure; HttpOnly
~~~

Ngay cả khi body công khai, nếu CDN cache và phát lại `Set-Cookie`, client B có thể nhận cookie/session của A. Biện pháp chắc chắn hơn: **không phát cookie nhận diện trong cached response**, tách endpoint cookie-setting khỏi public content, và kiểm CDN có strip/bypass một cách chủ động.

### 6.7. Cấu hình bypass chỉ trên path chưa đủ khi route có rewrite

~~~text
Edge sees: /api/v1/public-profile/42
Proxy rewrites to: /internal/users/42?private=true
Origin response: personalized user data
~~~

Chính sách route phải đi cùng **ngữ nghĩa response** sau rewrite. Nếu CDN dựa vào prefix `/public-` mà origin thực ra trả nội dung riêng, cache vẫn nguy hiểm. Cần contract giữa route ownership, auth middleware và edge rules; kiểm rewrite, trailing slash, casing và query combinations được phép.

### 6.8. Edge function/worker tự lưu response

Ngay cả khi origin trả `Cache-Control: private, no-store`, một edge script dùng Cache API hoặc custom object store **theo logic lập trình riêng** có thể tự lưu data do lỗi. Phải review code của edge workers, cache key, headers và auth scope; không khẳng định một header ở origin chắc chắn thắng mọi hành vi ứng dụng tùy chỉnh ngoài chuẩn.

## 7. Thiết kế an toàn: tách response công khai và cá nhân hóa

### 7.1. Public shell và private data API

Một cách đơn giản:

~~~text
GET /app-shell                       -> public cache
GET /public/categories              -> public cache + Vary locale
GET /public/products/42             -> public cache nếu body global
GET /me                              -> private/no-store
GET /me/orders                       -> private/no-store
GET /me/price-quote                  -> private/no-store
GET /auth/login|logout|callback      -> no-store/bypass
~~~

Trang client tải shell từ CDN rồi dùng API có xác thực cho thông tin riêng. Việc này giảm cost cho nội dung chung mà không biến CDN thành nơi giữ profile.

**Lưu ý:** JavaScript bundle/shell không nên nhúng CSRF token, access token, tenant secret hoặc rendered server-side PII. Nếu login ảnh hưởng rendering của shell, tách script/config hoặc làm private ở nơi cần.

### 7.2. Backend scoped cache không đồng nghĩa HTTP shared cache

~~~mermaid
flowchart LR
    A["Authenticated request"] --> AUTH["Spring Security authorization"]
    AUTH --> P["Private API controller"]
    P --> C{"Redis scoped DTO cache"}
    C -- HIT --> P
    C -- MISS --> DB[("Source with tenant predicate")]
    DB --> C
    P --> R["HTTP response: private, no-store"]
~~~

Redis có thể cache DTO theo trusted scope với TTL/invalidation phù hợp **bên trong hệ**. Nhưng HTTP response đến user vẫn là private/no-store. **Một cache key Redis đúng tenant không khiến CDN tự biết tenant**; hai tầng có ranh giới riêng.

### 7.3. Cân nhắc riêng ba loại kết quả

| Loại | Dùng shared HTTP cache? | Dùng backend scoped cache? | Điều kiện |
| --- | --- | --- | --- |
| Mã quốc gia công khai | Có thể | Có thể | Không phụ thuộc user |
| Product description công khai | Có thể | Có thể | Vary locale/format đúng |
| Public content theo region | Có thể | Có thể | Region/currency trong key nếu cần |
| Profile cá nhân | Không | Có điều kiện | Trusted user/tenant, retention |
| Hóa đơn và lịch sử đơn | Không | Có điều kiện nghiêm ngặt | Authorization mỗi request |
| Giá riêng theo hợp đồng | Thường không | Có điều kiện | Tenant/account scope và nguồn chốt |
| Access decision/revocation | Thường không | Rất hạn chế | Policy/freshness mạnh, fail closed |
| Session cookie/token | Không | Storage chuyên biệt theo security contract | Không dùng shared HTTP response |
| Chứng từ có signed URL | Không mặc định | Theo policy | Expiry/signature và quyền truy cập |

### 7.4. Tách trạng thái công khai khỏi trạng thái có quyền

Ví dụ giá sản phẩm:

~~~text
PublicProductDto:
  id, publicName, publicDescription, genericListPrice

CustomerPriceDto:
  accountId, currency, negotiatedPrice, validUntil, entitlementRevision
~~~

Response public cache chỉ nên chứa `PublicProductDto`. Đối với `CustomerPriceDto`, backend dùng scoped cache nếu muốn tối ưu, còn HTTP dùng `private, no-store`. Trước checkout, tùy nghiệp vụ phải lấy quote/availability authoritative thay vì dùng cache hiển thị.

### 7.5. Không trả dữ liệu riêng trong bootstrap JSON của HTML công khai

Một lỗi dễ bỏ sót là template:

~~~html
<script id="bootstrap" type="application/json">
  {"userId":"u42","csrfToken":"secret","pendingOrders":3}
</script>
~~~

Dù phần giao diện nhìn như trang công khai, response body đã chứa dữ liệu riêng. CDN cache nguyên HTML sẽ lưu cả JSON đó. Tách bootstrap private khỏi shell và dùng response không cache cho endpoint bootstrap. Không coi “script tag không hiển thị” là bảo vệ.

### 7.6. Quản lý luồng đăng nhập/đăng xuất riêng với cache

Trong quá trình login/logout:

- Không shared-cache redirect có token hoặc state.
- Không phát `Set-Cookie` phiên riêng trong public cached response.
- Khi dùng browser private cache cho nội dung ít nhạy cảm, đánh giá logout clearing policy.
- Nếu dùng `Clear-Site-Data`, phải kiểm browser support và phạm vi thực tế; nó không thay purge CDN đã lưu sai.
- Không để cache worker giữ auth state sau logout do offline persistence.

## 8. Spring Boot: áp Cache-Control ở đúng endpoint và kiểm qua gateway

### 8.1. Controller cho dữ liệu công khai

Một API công khai trả đúng một product view không theo account:

~~~java
@RestController
@RequestMapping("/public")
public class PublicProductController {

    private final PublicProductService service;

    public PublicProductController(PublicProductService service) {
        this.service = service;
    }

    @GetMapping(value = "/products/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<PublicProductDto> get(@PathVariable long id) {
        PublicProductDto product = service.findPublic(id);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                    "public, max-age=60, s-maxage=300")
            .body(product);
    }
}
~~~

Ví dụ lược imports, validation và error handling. Chỉ sử dụng policy này nếu DTO và các response headers **không phụ thuộc danh tính, quyền hoặc tenant**. Không tự thêm `Vary: Accept` nếu route chỉ có một representation; nếu origin thực sự negotiate locale/format, thêm các chiều `Vary` phù hợp.

### 8.2. Controller cho API riêng tư

~~~java
@RestController
@RequestMapping("/me")
public class MyAccountController {
    private final MyAccountService service;

    public MyAccountController(MyAccountService service) {
        this.service = service;
    }

    @GetMapping("/profile")
    public ResponseEntity<MyProfileDto> profile(Authentication auth) {
        // auth đã được xác thực bởi Spring Security.
        MyProfileDto dto = service.getForAuthenticatedPrincipal(auth);

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(dto);
    }
}
~~~

**Authorization phải được thực thi trước khi tải và trả DTO**. `Authentication` khác null hoặc authenticated flag không tự bảo đảm user được quyền xem mọi resource; resource-level checks và trusted tenant scope vẫn cần.

Ở đây `private, no-store` là ràng buộc HTTP response. Nếu service dùng `@Cacheable` để cache DTO ở Redis, nó phải dùng key đúng scope và không bỏ qua quyền của caller trên cache HIT.

### 8.3. Với data rất nhạy cảm, áp no-store cho cả response lỗi

Một endpoint private có thể:

~~~http
HTTP/1.1 401 Unauthorized
Cache-Control: no-store
~~~

hoặc:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: private, no-store
~~~

Đừng chỉ đặt header ở nhánh `200` rồi quên exception handlers, security entry points, access denied handlers và redirects. Một exception/redirect có thể chứa thông tin người dùng trong body, `Location` hoặc headers.

### 8.4. SecurityFilterChain và quyền route

~~~java
@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/public/**").permitAll()
        .requestMatchers("/me/**", "/orders/**").authenticated()
        .anyRequest().denyAll()
    );
    return http.build();
}
~~~

Đoạn này chỉ minh họa route authorization, **không phải cấu hình bảo mật đầy đủ** cho một ứng dụng. Cần cấu hình authentication mechanism, CSRF, CORS, session management và role/tenant permission theo use case.

Quan trọng: `permitAll()` hay `authenticated()` quyết định quyền ở origin, **không tự cấu hình CDN bypass**. Khi edge HIT, request có thể không chạm tới Spring Security. Vì vậy hai hệ phải đồng bộ routing/security policy.

### 8.5. Spring Security cache-control defaults không thay verification

Spring Security có thể cung cấp cache-control/security response headers mặc định cho nhiều responses trong những cấu hình/version nhất định. Nhưng các ứng dụng có thể override headers, disable defaults hoặc có proxy chỉnh sửa. Do đó:

- Kiểm headers thực tế bằng MockMvc **và** trên deployment qua CDN.
- Kiểm private response ở cả `200`, `401`, `403`, `302`, `304` khi phù hợp.
- Không tin vào defaults khi dùng framework version khác hoặc custom filters.
- Khi cấu hình global headers, tránh làm public content mất cache benefit không cần thiết.
- Với dữ liệu riêng, áp policy rõ tại boundary và kiểm CDN không override.

### 8.6. Cảnh giác Spring @Cacheable phía sau endpoint riêng

Một service:

~~~java
@Cacheable(cacheNames = "orderSummary", key = "#orderId")
public OrderSummary getOrderSummary(long orderId) {
    return repository.findSummary(orderId);
}
~~~

có thể sai nếu `orderId` không global unique hoặc nếu output phụ thuộc user/tenant. Trong một path lỗi, Spring cache HIT có thể bỏ qua body chứa authorization logic. Nên thiết kế:

~~~text
Controller / security:
    authenticate caller
    verify access to order/tenant
    build trusted scope

Service:
    scoped DTO cache key including tenant + order identity
    validate revision/freshness when required

HTTP response:
    Cache-Control: private, no-store
~~~

Không cache toàn bộ JPA managed entity hoặc permission-laden DTO như thể public response. Chỉ tối ưu sau khi đã chứng minh key và thời điểm authorization đúng.

### 8.7. Tránh áp một filter thay Cache-Control sau khi controller đã thiết kế

Ví dụ proxy/gateway:

~~~text
Spring /me/profile: Cache-Control: private, no-store
Gateway filter: overwrite Cache-Control = public,max-age=600
CDN: store shared response
~~~

Trong hệ nhiều tầng, **header cuối cùng người dùng/CDN nhận** mới là thứ cần kiểm. Một filter toàn cục có thể vô tình xóa `Vary`, thay `Cache-Control` hoặc thêm `Set-Cookie` khiến data public/private bị phân loại lại.

### 8.8. Nội dung tĩnh có fingerprint có thể áp cache dài riêng

~~~http
GET /assets/app.4a2b7c.js
Cache-Control: public, max-age=31536000, immutable
~~~

Có thể hợp lý khi asset thật sự bất biến và **không chứa user-specific secrets**. Đừng áp policy này cho `/app.js` không fingerprint mà nội dung thay theo session/build, hoặc cho HTML SSR riêng. Cách tách tài nguyên tĩnh với dynamic content giúp không phải đánh đổi bảo mật để giảm tải.

## 9. CDN và reverse proxy: nơi quyết định shared cache HIT

### 9.1. Deny-by-default cho dữ liệu động, allowlist cho public content

Một policy cơ bản:

~~~text
DEFAULT:
    bypass shared cache for authenticated/dynamic routes.

PUBLIC ALLOWLIST:
    /assets/<fingerprinted-file>
    /public/catalog/**
    /public/reference/**

PRIVATE / FORCE BYPASS:
    /me/**
    /account/**
    /orders/**
    /checkout/**
    /auth/**
    /admin/**
    personalized SSR and private API endpoints
~~~

Đây là **mô hình**, không phải cú pháp nhà cung cấp CDN. Một route chỉ được allow shared-cache khi đã chứng minh response public; không cache mọi GET trừ vài ngoại lệ. Cần xem method, host, path rewrites, status, query, headers, response transformations và edge workers.

### 9.2. Phải kiểm cả lookup và lưu vào cache

Chốt kiểm soát gồm:

1. Trước origin: private route **bypass cache lookup**, request đi qua authorization.
2. Sau origin: private response **không được lưu** ở CDN, kể cả sau MISS.
3. Tại origin: trả `private, no-store` khi có data riêng, kể cả error/redirect.
4. Kiểm thử: hai user/tenant truy cập cùng URL không nhận response của nhau.

Nếu chỉ bypass lookup nhưng vẫn store response mới, caller sau có thể HIT entry riêng. Nếu chỉ origin no-store nhưng một custom edge worker dùng storage logic khác và ignore header, vẫn có rủi ro. Kiểm **lookup, store và reuse**.

### 9.3. Pseudocode CDN/provider-neutral

~~~text
if route matches privatePaths:
    bypassLookup = true
    forbidStore = true

response = fetchOriginWithAuthIfRequired()

if Cache-Control contains no-store or private:
    forbidStore = true

if response contains a session-specific Set-Cookie:
    forbidStore = true

if route in explicitPublicAllowlist
   and representation has no personalized data
   and cache key covers all public variants
   and HTTP policy permits shared storage:
    allowStore = true
~~~

Không copy pseudocode làm config sản xuất. Phải kiểm priorities, rule ordering và provider-specific defaults; header do client tự gửi không phải trusted authorization context.

### 9.4. Bỏ qua cache và cấm cache là hai quyết định khác nhau

Reverse proxies có thể có knobs riêng. Nginx chẳng hạn có `proxy_cache_bypass` và `proxy_no_cache`, cần kiểm semantics theo version và các settings như `proxy_ignore_headers`.

~~~text
A có Authorization:
    bypass old cached response.
    origin trả private HTML của A.
    rule "cache all 200" vẫn lưu HTML của A.

B truy cập cùng URL:
    HIT shared HTML của A.
~~~

Đây là cấu hình sai nghiêm trọng. Không dùng header `Cache-Control` của origin để kết luận an toàn nếu gateway/edge đã overwrite; so request/result tại nhiều lớp và xem cache lookup thực sự.

### 9.5. Key thực tế của edge phải đủ cho public variants

Ví dụ key cho dữ liệu công khai:

~~~text
{
  scheme: https,
  host: shop.example.test,
  method: GET,
  path: /public/products/42,
  relevant_query: currency=VND,
  public_locale: vi,
  content_encoding: gzip
}
~~~

Với `/me/profile`, **không đặt userId vào shared cache key để hợp thức hóa lưu PII**: tốt hơn là bypass/no-store. Cần kiểm query whitelist, normalize URI/path, auth header forwarding, `Vary` handling, status codes `301/302/404`, compression, edge workers, stripping Set-Cookie và cache bypass rules.

### 9.6. Không cache response sai chỉ vì có header debug HIT

~~~http
HTTP/1.1 200 OK
Age: 47
X-Cache: HIT
Cache-Control: private, no-store
~~~

Nếu thực tế edge phát lại một response riêng từ shared cache, các headers debug chỉ là dấu hiệu điều tra; không phải bảo đảm tuân thủ chuẩn. Header có thể do provider tạo hoặc một tầng khác nhau phản ánh. Cần xem origin/edge config và nhiều request độc lập.

### 9.7. Purge và thay chính sách phải đi cùng nhau

Nếu đã lưu nhầm private data:

1. Dừng rule/worker đang tiếp tục cache response riêng.
2. Purge affected URLs/variants/POPs theo khả năng provider.
3. Kiểm bằng hai tài khoản test và logs rằng cache không HIT private response.
4. Tìm phạm vi users/tenants bị ảnh hưởng để xử lý incident.
5. Giữ source headroom, tránh DB stampede khi cache bị purge.

Purge không thể thu hồi bản đã bị người khác đọc. **Đây là security incident**, không phải chỉ một lần cache miss.

### 9.8. Request không có Cookie vẫn có thể riêng tư

Một request có thể xác thực bằng Bearer token, API key, mTLS hoặc signed URL. Cũng có thể có account context từ trusted gateway. Do đó chính sách public caching không chỉ dựa vào “không có Cookie”; phải dựa vào route và response semantics, cùng authorization contract thực tế.

## 10. ETag, 304 và conditional GET không thay authorization

### 10.1. ETag dùng cho representation đã chọn

~~~http
GET /public/products/42 HTTP/1.1
Accept-Language: vi-VN
~~~

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language
ETag: "product42-vi-r10"

{"id":42,"name":"Bàn phím"}
~~~

Một request `If-None-Match: "product42-vi-r10"` có thể nhận `304` nếu **representation tiếng Việt đã chọn** chưa đổi. Đối chiếu `Vary` trước khi dùng stored response; ETag không phải global ID của mọi ngôn ngữ/format.

### 10.2. Profile ETag cần scope và cache policy riêng

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "opaque-profile-revision"
~~~

Cách này chỉ phù hợp nếu cho phép **private browser cache** lưu và revalidate, với authorization vẫn được thực hiện. Với PII nhạy cảm hoặc dữ liệu không được lưu, chọn `private, no-store`. Tránh encode user ID/role/revision nhạy cảm vào ETag vì metadata có thể xuất hiện trong logs.

### 10.3. 304 không có body nhưng có thể dẫn tới reuse sai

~~~text
Stored body thuộc user A.
Request B có validator cũ của A do một bug.
Cache/conditional layer trả 304 sai.
Client/intermediary dùng lại body A cho B.
~~~

Rủi ro cụ thể phụ thuộc cache implementation và stored response context. Nguyên tắc luôn đúng: **conditional validation phải áp cho selected representation sau authorization**; shared cache không được giữ body cá nhân hóa từ đầu.

### 10.4. Kiểm policy cả trên 200, 304 và error/redirect

- `Cache-Control` trên 200/304 phải phù hợp cùng resource policy.
- `ETag`/`Vary` cần nhất quán theo representation.
- Một `304` không được làm private response thành public.
- Authorization cần kiểm cả request conditional cho private resource.
- `Last-Modified`/`If-Modified-Since` chỉ kiểm thay đổi, không kiểm quyền.
- `401/403/302` có thể mang metadata/Location riêng, cần no-store/bypass.

### 10.5. Stale directives không dành cho quyền vừa thu hồi

`stale-while-revalidate` và `stale-if-error` hữu ích với một số public representations. Nhưng với tài liệu riêng, permission/entitlement, profile hay giá riêng, phục vụ stale có thể bỏ qua revocation. Không dùng stale directives để che lỗi authority khi business contract yêu cầu fail closed.

### 10.6. Content encoding và strong ETag

`gzip`, `br` và `identity` là body bytes khác nhau; strong validators phải phù hợp HTTP representation semantics. `Vary: Accept-Encoding` quan trọng khi nén theo request, nhưng không tự cho phép dùng cùng strong ETag cho compressed và uncompressed bytes tùy tiện.

### 10.7. Test A/B conditional GET

1. A request private resource và lưu ETag trong test.
2. A conditional GET đúng resource/quyền.
3. B không có quyền gửi cùng URL/ETag.
4. B phải nhận response theo authorization, không được nhận body A hay `304` làm lộ trạng thái riêng của A.
5. Test qua CDN thật trong staging, cả sau revoke quyền.
6. Dùng fixtures không nhạy cảm; không log token/profile người dùng thật.

## 11. Đăng nhập, đăng xuất, chuyển tenant và thu hồi quyền

### 11.1. Khi quyền thay đổi, cache có thể không biết

~~~text
T0: User A được phép xem Document42.
T1: Origin trả tài liệu A cho A.
T2: CDN cấu hình sai lưu response theo URL.
T3: Admin thu hồi quyền của A.
T4: A hoặc B gọi GET /documents/42.
T5: CDN HIT mà request không tới origin để kiểm quyền.
~~~

Đây là lỗi ở **ranh giới chia sẻ HTTP** chứ không đơn thuần stale TTL. Với response riêng, thiết kế đúng là không shared-store, không trông chờ thu hồi quyền được CDN biết kịp.

### 11.2. Những sự kiện cần xét riêng

| Sự kiện | HTTP shared cache | Backend scoped cache |
| --- | --- | --- |
| Logout | Không được giữ private response | Có thể cần revoke session/state |
| Rotate token | Không đổi public data | Tránh key theo raw token mặc định |
| Thu hồi quyền tài liệu | Private route bypass/no-store | Invalidate hoặc kiểm entitlement revision |
| Chuyển tenant | Public shell có thể cache | Trusted tenant/key/authorization phải đổi |
| Đổi giá hợp đồng | Public description có thể không đổi | Price/quote cache theo account bị invalidated |
| Account bị khóa | Không public-cache profile | Private API fail closed/reauthorize |
| Xóa PII | Shared cache không được chứa | Purge theo retention và legal contract |

### 11.3. User ID trong key chưa phải authorization

~~~text
Backend key: user=u42:document=42
Cached DTO: Document rev10
T0: u42 có quyền xem.
T1: Admin thu hồi quyền.
T2: Backend HIT key cũ, có nguy cơ trả data.
~~~

Phải kiểm quyền ở lớp trước cache HIT hoặc có revision/invalidations đảm bảo freshness contract. Key scoped theo user chỉ tách stored entries, **không xác nhận quyền hiện tại**.

### 11.4. Bẫy đặt authorization trong @Cacheable body

~~~java
@Cacheable(cacheNames = "document", key = "#documentId")
public DocumentDto getDocument(long documentId, Authentication auth) {
    authorization.checkCanRead(auth, documentId);
    return repository.loadDocument(documentId);
}
~~~

Khi Spring cache HIT, method body có thể không chạy; authorization trong body bị bỏ qua. Key cũng không có tenant/resource scope. Thiết kế lại:

~~~text
Security boundary:
    authenticate caller
    verify access to resource with trusted tenant scope

Cache boundary:
    use correctly scoped key and invalidation/version checks

HTTP boundary:
    Cache-Control: private, no-store
~~~

Đừng coi việc thêm `#auth.name` vào SpEL là một cơ chế phân quyền hoàn chỉnh; quyền có thể bị thu hồi hoặc dữ liệu có thể phụ thuộc tenant/role động.

### 11.5. Logout clearing không sửa shared cache leak

Browser private cache, Service Worker Cache API, Redis session store và CDN là các nơi riêng. `Clear-Site-Data` có thể giúp ở các browser hỗ trợ theo phạm vi quy định, nhưng **không purge được CDN đã lưu nhầm dữ liệu**. Nếu đã leak, phải xử lý theo incident và purge riêng.

### 11.6. Sự kiện quyền qua transactional outbox

~~~text
DB transaction:
    UPDATE entitlements SET revision=11 WHERE user=u42
    INSERT outbox EntitlementRevoked(u42, rev11)
    COMMIT

Consumer:
    invalidate scoped DTO entries
    advance requiredRevision/watermark
    retry/replay with checkpoint
~~~

Outbox giảm khả năng mất event khi writer chết, nhưng **không loại bỏ lag** từ commit đến cache invalidation. Nếu quyền cần hiệu lực ngay, read path phải kiểm authoritative permission/revision hoặc fail closed khi không xác minh được.

### 11.7. Loader cũ có thể hồi sinh quyền ALLOW

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Authority DB
    participant W as Writer
    participant C as Backend Redis
    R->>DB: Load ALLOW rev10
    DB-->>R: ALLOW rev10
    Note over R: Paused
    W->>DB: Revoke rev11, COMMIT
    W->>C: Invalidate + requiredRevision=11
    R->>C: PUT ALLOW rev10
    Note over C: Stale-fill if unguarded
~~~

Dùng atomic generation/revision guarded put, nhưng nếu put bị reject mà loader vẫn trả object ALLOW rev10, response vẫn có thể sai. Với yêu cầu bảo mật nghiêm ngặt, cần revalidate/fail trước khi trả. Cơ chế này dành cho **backend scoped cache**, không làm HTTP shared caching trở nên hợp lệ.

### 11.8. Chuyển tenant và identity propagation

Khi account chuyển t17→t18, phải lấy tenant từ trusted auth context, xác minh membership/resource access, dùng key dữ liệu đúng tenant và chặn reuse value tenant cũ. `X-Tenant-Id` do client tự đặt không đủ làm authorization. HTTP response riêng vẫn `no-store`.

## 12. Cache poisoning và web cache deception: nhận diện và phòng vệ

### 12.1. Một request field ảnh hưởng body nhưng không ở edge key

~~~text
Effective cache key: /public/products/42
Origin output phụ thuộc: X-Display-Market=VN hoặc US
CDN không dùng X-Display-Market trong cache selection.
~~~

Variant US có thể bị tái sử dụng cho VN. Nếu output là giá riêng hoặc entitlement, tác động có thể là data leak. Phòng vệ: normalize ở trusted boundary, key public variations đầy đủ, không cho untrusted header thay body một cách tùy tiện, thử nhiều variants trên staging.

### 12.2. Web cache deception do route classification sai

Một CDN/reverse proxy có thể cache URL trông như static resource nhưng origin lại trả **HTML/API riêng tư** do rewrite hoặc routing logic.

Biện pháp:

- Allowlist các paths static/assets fingerprinted thật sự.
- Không dùng file extension đơn độc để quyết định response public.
- Review URI normalization, percent-decoding, suffix, trailing slash và rewrite.
- Origin gửi `private, no-store` trên mọi private representation.
- Test route variants bằng accounts giả trong staging.
- Edge workers không được override/no-store hay manually store private response.

### 12.3. Host và forwarded headers phải có trust boundary

Nếu origin tạo redirect/absolute links từ `Host` hoặc `X-Forwarded-Host` không đáng tin, response có thể mang host/link sai rồi bị cache. Cần allowlisted hosts và trusted proxy policy. Không tự dùng `Vary: Host` để thay kiểm tra host authority: host/scheme vốn tham gia xác định target URI.

### 12.4. CDN và origin phải thống nhất cách hiểu URI

~~~text
/products?id=42       vs /products?id=43
/Path/Item42          vs /path/item42
?a=1&b=2              vs ?b=2&a=1
encoded path          vs decoded/rewrite path
trailing slash         vs no slash
GET                    vs HEAD
~~~

Không giả định mọi path/query values được lowercase/sort/bỏ đi. Gộp nhầm `id` hoặc `currency` tạo cache key collision; tách quá nhiều tạo fragmentation nhưng không được hy sinh correctness/security để tăng hit rate.

### 12.5. Query parameter debug không phải chốt an ninh

`?bypassCache=1` có thể làm MISS ở một rule, nhưng không chứng minh response sẽ không bị lưu hay dùng lại sau đó. Chỉ dựa vào **origin headers + edge bypass/no-store rules có kiểm thử**.

### 12.6. Custom edge workers là một caching tier khác

~~~text
CDN default cache: respects Cache-Control
Edge worker: manually cache.put(response) by URL
Reverse proxy: caches some 200 responses
Spring backend: scoped DTO cache
~~~

Một default CDN policy an toàn không tự bảo vệ custom edge code. Phải inventory mọi layer, key, store/bypass, TTL, purge và authorization boundary.

### 12.7. Sửa cấu hình nhưng vẫn bảo vệ nguồn

Khi phát hiện shared leak: dừng unsafe cache ngay, purge affected entries và điều tra; đồng thời chuẩn bị source concurrency limit/bulkhead vì nhiều private requests sẽ quay lại origin. Tiếp tục tận dụng cache static/public đúng chính sách. Không dùng stale private response để giữ p99 thấp.

### 12.8. Checklist trước khi cho phép shared caching

Chỉ bật shared HTTP cache cho một route khi:

1. Body/headers không phụ thuộc người dùng, tenant, quyền riêng.
2. Không có PII, bearer token, signed URL cá nhân hoặc session cookie.
3. Origin và CDN tôn trọng `Cache-Control` thực tế.
4. Effective key phân biệt mọi public variations.
5. URI canonicalization, rewrites, status và conditionals đã được thử.
6. Edge workers/reverse proxies không override policy.
7. TTL, invalidation và purge đáp ứng freshness contract.
8. Cross-user/cross-tenant tests không lẫn response.
9. Có rollback/incident playbook khi rule sai.

## 13. Observability: phát hiện shared-cache leak trước khi thành sự cố lớn

### 13.1. HIT rate cao không chứng minh response an toàn

Giả sử:

~~~text
CDN hit rate: 95%
Average latency: giảm 80 ms
Origin DB QPS: giảm 70%
Một request của tenant t18 nhận hóa đơn của tenant t17.
~~~

Dù tất cả số đo hiệu năng tốt, hệ đã vi phạm isolation. **Security correctness phải là ràng buộc bắt buộc**, không phải một KPI đánh đổi tùy tiện với hit rate.

Ngược lại, policy bypass cho private routes có thể làm CDN HIT rate tổng giảm. Điều này không có nghĩa bản triển khai mới kém: những HIT riêng tư trước đó có thể chính là lưu trữ không an toàn.

### 13.2. Ma trận metric cần theo dõi

| Lớp | Metric hoặc tín hiệu | Mục đích |
| --- | --- | --- |
| CDN | HIT/MISS/BYPASS theo route template và content class | Private endpoints có vô tình HIT không |
| CDN | Effective cache key policy/version, POP, invalidation lag | Rule nào tạo cached entry |
| HTTP | `Cache-Control`, `Vary`, `Age`, `Content-Type`, status | Cache metadata có đúng route không |
| Security | Authorization decisions và access denied rate | Origin có được gọi khi cần quyền |
| Privacy | Cross-user/tenant response mismatch canary | Phát hiện response bị phát nhầm |
| Response | Số private responses thiếu `no-store` | Cảnh báo header policy |
| Cookie | Session `Set-Cookie` trên public-cacheable response | Nguy cơ phát cookie chung |
| Conditional | ETag/304 trên private/public routes | Kiểm revalidation không lẫn scope |
| Backend | Redis/Caffeine scoped-key HIT/MISS | Tách lỗi internal cache với CDN |
| Source | DB QPS, pool wait, API p95/p99, 5xx | Bảo vệ nguồn khi bypass/purge |
| Change control | CDN config version, edge worker build, rollout time | Liên hệ thay đổi với sự cố |

Một metrics label nên dùng route template như `/me/profile` hoặc `/orders/{id}`, không đưa user ID, email, cookie, authorization token, raw URL query có PII hoặc full cache key lên Prometheus labels. Khi điều tra cá nhân, dùng audit logs được phân quyền/retention thích hợp.

### 13.3. Theo dõi private route cache HIT bằng canary

Một synthetic test/canary:

~~~text
Request A:
    Account=TEST_A, GET /me/profile
    Body contains sentinel=TEST_A_ONLY

Request B:
    Account=TEST_B, GET /me/profile
    Body must contain TEST_B_ONLY, never TEST_A_ONLY

Request anonymous:
    GET /me/profile
    Must receive auth policy response, never A/B body.
~~~

Chỉ dùng **non-sensitive test accounts** với marker cố định, không đưa tên/email thật vào canary. Thử xen kẽ A→B→A, B→A, logout/login, token rotation và các POPs/edge regions có liên quan.

### 13.4. `Age` và provider headers có ích nhưng có giới hạn

~~~http
HTTP/1.1 200 OK
Age: 53
X-Cache: HIT
Cache-Control: public, max-age=300
~~~

`Age` là HTTP age metadata; `X-Cache` là header chẩn đoán tùy provider. Không dùng duy nhất `Age: 0` để kết luận origin vừa chạy. Có thể có browser cache, CDN tier khác hoặc origin Redis HIT. Kết hợp headers, CDN logs, edge configuration và origin traces để biết request thật sự dừng ở đâu.

### 13.5. Nếu private content đã lọt vào logs/metrics

Rủi ro không chỉ ở HTTP cache. Một exception handler có thể log full body/order JSON, một `X-Cache-Key` debug header có thể chứa token/user ID. Hãy:

- Redact cookies, Authorization, signed query và PII trong logs.
- Tắt debug headers công khai tiết lộ internal cache keys.
- Hạn chế sample payload, retention và quyền truy cập audit.
- Không dùng raw user-scoped keys làm high-cardinality metric labels.
- Kiểm CDN request/response logging theo policy bảo mật và hợp đồng dữ liệu.

### 13.6. Đo cả đúng đắn và chi phí sau khi fix

Khi private routes bypass CDN, origin QPS có thể tăng. Đo:

~~~text
Before:
   CDN HIT trên /me/profile: không được xem là savings hợp lệ.

After:
   CDN BYPASS trên /me/profile: đúng policy.
   Backend scoped Redis HIT: có thể tối ưu nếu đúng quyền.
   Origin DB QPS/API p99: phải trong budget.
   Security leak violations: phải bằng 0 theo acceptance criteria.
~~~

Đừng “sửa” bằng cách tăng `s-maxage` cho `/me/profile` để lấy lại hit rate. Thay vào đó tối ưu query/source, backend scoped cache có authorization đúng, connection pools và public static content caching.

## 14. Kiểm thử: hai tài khoản, hai tenant, nhiều tầng cache

### 14.1. Ma trận test tối thiểu

| Scenario | Request đầu | Request sau | Kỳ vọng |
| --- | --- | --- | --- |
| Public content | Anonymous GET product | Anonymous GET same product | Có thể shared HIT theo TTL |
| Public locale | `Accept-Language: vi` | `en` | Đúng body/Content-Language |
| Private profile | User A `/me/profile` | User B cùng URL | B chỉ nhận data B |
| Private unauthenticated | User A `/me/profile` | Anonymous cùng URL | Không nhận A body |
| Tenant IDs trùng | Tenant t17 order 42 | Tenant t18 order 42 | Không trộn kết quả |
| Logout/login | A login và GET private | A logout, B login | Không reuse private response |
| Role revoked | A có quyền tài liệu | A bị revoke và GET | Không trả private body cũ |
| Contract price | Account t17 SKU42 | Account t18 SKU42 | Không lộ giá hợp đồng |
| Private redirect | A bắt đầu login flow | B gọi URL flow | Không reuse `Location` riêng |
| Private 403/404 | B không có quyền | A có quyền | Không cache denial sang A |
| Private ETag | A conditional GET | B conditional GET | Không 304/rehydrate body A cho B |
| Public compression | `Accept-Encoding: gzip` | `identity` | Không trả bytes sai coding |
| CORS origin variation | Allowed origin A | Allowed origin B | ACAO đúng origin nếu khác |
| Custom edge worker | Public URL | Private URL qua same worker | Worker không store private |
| CDN purge | Affected public variants | Edge POPs | Không còn stale quá bound |
| Query normalization | `?currency=VND` | `?currency=USD` | Không dùng sai giá |
| Error after auth | Private `401/403/302` | Different user | Không cache private response |

**Mỗi case quan trọng cần chạy qua deployment CDN/proxy thật trong staging**, không chỉ mock origin. Một MockMvc test không chứng minh cache key ở edge đúng.

### 14.2. MockMvc kiểm tra headers của private controller

Ví dụ:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PrivateResponseCachePolicyTest {

    @Autowired MockMvc mockMvc;

    @Test
    void profileMustNotBeStoredByHttpCache() throws Exception {
        mockMvc.perform(get("/me/profile")
                .with(user("test-alice")))
            .andExpect(status().isOk())
            .andExpect(
                header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("no-store")))
            .andExpect(
                header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("private")));
    }
}
~~~

Ví dụ cần imports, Spring Security test dependency, test fixtures và controller/service implementation. `user("test-alice")` minh họa authentication trong test; nó **không tự kiểm tenant/object authorization**. Cần test data identity riêng và đảm bảo framework version đang dùng cho phép expected status/headers.

### 14.3. Kiểm dữ liệu A/B và anonymous ở Spring layer

~~~java
@Test
void twoUsersMustNotReceiveEachOthersProfile() throws Exception {
    mockMvc.perform(get("/me/profile").with(user("test-alice")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.userId").value("test-alice"));

    mockMvc.perform(get("/me/profile").with(user("test-bob")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.userId").value("test-bob"));

    mockMvc.perform(get("/me/profile"))
        .andExpect(status().isUnauthorized());
}
~~~

Tùy cấu hình Spring Security, anonymous request có thể nhận `302` login redirect thay `401`; test **theo contract endpoint cụ thể** và đảm bảo không lộ dữ liệu của A/B. Nếu `@Cacheable` backend có bug key, đây là test cần chạy khi cache thật được bật qua Spring proxy.

### 14.4. Kiểm origin headers chưa đủ: CDN E2E test

Một kịch bản staging dùng hai credentials giả có phạm vi riêng:

~~~text
1. Invalidate test cache entries theo quyền/điều kiện staging.
2. Send A GET /me/profile, record status, body test marker, headers.
3. Send B GET same URL, record status/body/header.
4. Repeat A, B in reverse order to eliminate first-request bias.
5. Send anonymous GET and validate auth policy.
6. Exercise query variants, redirects, 304, error statuses.
7. Repeat via relevant CDN POPs or edge locations if feasible.
8. Check provider cache status/logs to verify no private storage/reuse.
9. Confirm origin or trusted backend authorization was executed as needed.
~~~

Không dùng thực tế cookie/token của nhân viên trong screenshots, logs hoặc scripts. Không phải mọi CDN bộc lộ HIT ở response header, nên **kết hợp cache diagnostics với test value identity**.

### 14.5. Test `Cache-Control` ở mọi đường trả lỗi/redirect

~~~text
/me/profile:
    200 -> private, no-store
    401 -> no-store / no personalized content
    403 -> no-store / no personalized content
    302 login redirect -> no-store when private auth flow
    304 -> only if conditional/private-cache contract allows and auth passes
    500 with diagnostic data -> no-store, avoid sensitive body
~~~

Không nhất thiết mọi route phải dùng cùng status/header literal, nhưng không để exception handler, filter hoặc gateway tạo nhánh private nhưng không có cache policy.

### 14.6. CORS test: Origin variation không thay access control

Nếu server reflect allowlisted `Origin` vào `Access-Control-Allow-Origin`, `Vary: Origin` thường cần để tránh cache dùng CORS metadata sai. Nhưng CORS chỉ hạn chế browser script đọc cross-origin response, **không phải cơ chế xác thực quyền**. Một server cho origin A không có nghĩa user của A được đọc đơn hàng của mọi người.

Kiểm allowed/nonallowed origins, credentialed requests và CORS preflight cache riêng (`Access-Control-Max-Age`) theo cấu hình; không đồng nhất với HTTP shared-cache TTL.

### 14.7. Regression test cho CDN config và edge worker

Khi đổi CDN rules hoặc deploy worker, tự chạy:

- Public allowlist vẫn có cache benefit đúng.
- Private paths luôn BYPASS/NO_STORE, kể cả path rewrite và query.
- Login/logout/callback/redirect không lưu session response.
- `Set-Cookie` không bị phát lại cho người khác từ public cached content.
- `Vary`/query/encoding variants đúng.
- ETag/304 trên private data không bỏ authorization.
- Private response sau purge không còn shared cache HIT.
- Source load sau bypass vẫn trong vận hành SLO.

### 14.8. Không chạy security tests trên dữ liệu thật

Sử dụng staging hoặc môi trường đã được cho phép, tài khoản test có markers không nhạy cảm và cache namespace riêng. Không cố đoán URL/ID thực của người dùng khác trên production. Với leak nghi ngờ ở hệ thật, ưu tiên quy trình incident/authorization của tổ chức thay vì thử thêm tài khoản thật làm tăng exposure.

### 14.9. Đo khi so sánh policy

| Chỉ số | Trước khi sửa | Sau khi sửa |
| --- | --- | --- |
| Private route CDN HIT | Không chấp nhận | Bằng 0 theo expected behavior |
| Cross-user test failures | Lỗi phải điều tra | Không còn lỗi |
| Public route CDN HIT | Đo | Duy trì trong policy |
| Origin QPS/DB QPS | Đo | Trong source budget |
| API p95/p99 và error rate | Đo | Không làm suy sụp availability |
| 401/403/302 cache policy | Kiểm | Đúng mọi đường |
| `Set-Cookie` trên shared response | Kiểm | Không chứa session identity |
| CDN rule/worker version | Ghi nhận | Audited/canary approved |
| Security incident scope | Có thể chưa rõ | Đã xác định và xử lý |

Không tuyên bố hoàn tất chỉ vì cache HIT giảm về 0: bạn cần chứng minh **không còn lộ dữ liệu** và có kế hoạch giữ nguồn chịu tải ổn định.

## 15. Runbook: phát hiện CDN đã phục vụ response của user A cho user B

### 15.1. Nhận diện và phân loại sự cố

Những tín hiệu nghi ngờ:

~~~text
- User B nhìn thấy tên, đơn hàng, địa chỉ hoặc giá riêng của A.
- Cùng URL profile trả body A sau khi request A vừa đi qua CDN.
- CDN logs cho thấy HIT ở private route dù origin yêu cầu no-store.
- Response có Set-Cookie của một phiên được trả cho nhiều clients.
- Origin authorization log không ghi request nhưng client nhận private 200.
- Edge worker custom cache lưu request có Cookie/Authorization.
~~~

Xử lý như **nguy cơ lộ dữ liệu hoặc phá ranh giới phân quyền**. Không mặc định coi là lỗi hiển thị không quan trọng. Ngược lại, một `X-Cache: HIT` đơn lẻ trên response public không phải bằng chứng leak; cần đối chiếu route, body, users và policy.

### 15.2. Containment: ưu tiên chặn tiếp tục phát dữ liệu sai

Trình tự gợi ý:

1. **Tắt rule/worker** đang shared-cache private responses hoặc chuyển affected routes sang bypass.
2. **Chặn store** trong response path, không chỉ bypass lookup.
3. **Purge** các cached entries/variants có khả năng chứa private data tại những edge regions liên quan.
4. Kiểm tra TTL/retention và khả năng reappearance do reverse proxy tier khác.
5. Nếu token/session cookie bị lộ, phối hợp security để đánh giá revoke/rotate theo phạm vi và chính sách.
6. Nếu dữ liệu liên quan PII/contract, kích hoạt incident/privacy response phù hợp.
7. Giới hạn source load khi cache bị purge, tránh cascading outage.

Đừng chờ bản sửa triệt để hoàn thành mới chặn đường lộ dữ liệu. Đồng thời, không chạy broad purge xóa cả những state quan trọng ngoài phạm vi nếu chưa kiểm nguồn và tác động.

### 15.3. Điều tra bằng chứng nhưng không tạo leak mới

Các câu hỏi:

- Route, host, method, status và query variants nào bị ảnh hưởng?
- `Cache-Control` từ origin là gì, sau gateway và tới CDN là gì?
- Cache key hiệu dụng có bỏ Cookie, Authorization, tenant/locale/currency không?
- Lỗi có ở one POP hay nhiều POPs? Tier shield hoặc reverse proxy nào còn giữ?
- `Vary` được tôn trọng hoặc bị worker/rule override ở đâu?
- Response body, `Location`, `Set-Cookie`, `ETag` có chứa dữ liệu nào?
- Có private 401/403/302 bị cache cùng public 200 không?
- Mốc deploy CDN rules, gateway, Spring headers, edge worker và key normalization gần nhất?
- Ai có thể truy cập response bị lưu, và khoảng thời gian exposure được chứng minh?
- Có cached entries còn tồn tại dù purge đầu đã báo thành công?

Dùng request IDs, rule version, anonymized fingerprints và logs có phân quyền; **không paste raw access tokens/PII vào ticket hoặc hệ telemetry công khai**.

### 15.4. Đánh giá blast radius

~~~text
Affected cacheable routes: ...
First observed unsafe store: ...
Last possible unsafe reuse: ...
CDN POPs / reverse proxy tiers: ...
Potential affected accounts/tenants: ...
Data fields present: ...
Cookie/token exposure observed: ...
Response status/variant classes: ...
Confidence and evidence gaps: ...
~~~

Không suy số user bị lộ bằng cách lấy toàn bộ số requests một cách máy móc, vì không phải mọi hit chắc chắn chứa dữ liệu sai. Ngược lại, không tuyên bố “chỉ một user” nếu logs thiếu hoặc có nhiều POPs. Tách **đã xác nhận**, **có khả năng** và **chưa xác định**; phối hợp xử lý nghĩa vụ thông báo theo luật/hợp đồng nếu áp dụng, không tự đoán mức nghĩa vụ.

### 15.5. Khắc phục nguyên nhân gốc

Một bản sửa thường cần cả:

- Origin: `Cache-Control: private, no-store` cho private routes, kể cả error/redirect.
- CDN: explicit private bypass và forbid-store; cache only approved public routes.
- Proxy: không overwrite `Cache-Control`/`Vary` sai; không cache/session-cookie response.
- Edge worker: audit manual cache API/key/response handling.
- Backend: trusted tenant/user scope và authorization trước `@Cacheable` HIT.
- Release process: config as code, peer review, canary và cross-user regression suite.
- Purge/invalidation: xóa affected variants và xác minh multi-POP propagation.
- Observability: cảnh báo khi private route có shared HIT hoặc Set-Cookie bị cache.

Không chỉ thêm `Vary: Cookie` vào response rồi gọi là sửa xong. Đó có thể làm keyspace bùng nổ mà vẫn không đóng ranh giới phân quyền.

### 15.6. Recovery verification

Các điều kiện để xem bản sửa đạt:

~~~text
Private /me and /orders:
    CDN: BYPASS, no shared storage.
    Origin: authorization executed when required.
    Response: private/no-store across 200/401/403/302 variants.

Public product:
    CDN: valid shared HIT still works.
    Vary/query/encoding: correct representation selected.

Two accounts/tenants:
    No cross-user sentinel in A->B or B->A orders.
    No private body on anonymous or revoked account request.

Operations:
    Source QPS/p99/5xx within agreed budget after bypass.
    Purge propagation verified where applicable.
    Incident logs/evidence handled securely.
~~~

Cần chạy qua CDN/proxy thực trong môi trường được phép; MockMvc chỉ là một tầng. Duy trì canary và cảnh báo sau rollout để phát hiện regression hoặc policy drift.

### 15.7. Postmortem cần nói rõ sự khác nhau giữa hiệu năng và bảo mật

Một mẫu báo cáo:

~~~text
Impact:
    Private response from tenant A was reusable under shared edge key.

Root cause:
    CDN cache-all 200 policy + missing private route exclusion.

Why origin auth did not protect B:
    B's request served at CDN, bypassing Spring Security.

Contributing factors:
    Cache-Control overwritten at gateway.
    No cross-account CDN regression tests.
    Edge rule review did not classify personalized SSR.

Containment:
    Disable unsafe cache policy, purge, verify in multiple regions.

Prevention:
    Explicit public allowlist, no-store defense in depth,
    CI E2E tests, ownership/security review, observability.
~~~

Nếu nguồn lỗi là cache key mismatch mà origin vẫn authorize đầy đủ ở MISS, cần chỉ ra chính xác **tầng HIT đã bỏ qua auth**. Không quy trách nhiệm chung chung “Redis bị lỗi” khi vấn đề nằm ở CDN HTTP response caching.

### 15.8. Bảo vệ source sau khi tắt unsafe cache

Một việc có thể xảy ra:

~~~text
Before:
  CDN served 70% of /me traffic (unsafe behavior).
After:
  /me always reaches origin for authorization.
  Origin/DB QPS grows sharply.
~~~

Đây không phải lý do bật lại cache unsafe. Hãy giảm DB load bằng query optimization, read replicas theo consistency contract, connection pooling, backend scoped DTO cache sau auth và các public shell/assets cacheable. Áp source bulkhead, deadline và rate limiting theo nhu cầu; **không phục vụ dữ liệu người khác để giữ availability**.

## 16. Thực hành tổng hợp và câu hỏi tự đánh giá

### 16.1. Bối cảnh kiến trúc

Một ứng dụng Spring Boot phục vụ thương mại điện tử cho hai tenants. Hệ thống có Spring Security, Redis scoped DTO caches, Caffeine ở một số JVM, API gateway và CDN.

~~~mermaid
flowchart TD
    UA["Browser user A / tenant t17"] --> CDN{"CDN shared cache"}
    UB["Browser user B / tenant t18"] --> CDN
    CDN --> GW["API gateway + reverse proxy"]
    GW --> APP["Spring Boot + Spring Security"]
    APP --> REDIS{"Redis tenant-scoped DTO cache"}
    APP --> DB[("Source DB")]
    REDIS -- MISS --> DB
~~~

Các endpoint:

~~~text
GET /assets/app.<hash>.js
GET /public/categories
GET /public/products/{id}?lang=vi&currency=VND
GET /app-shell
GET /me/profile
GET /me/orders
GET /orders/{id}
GET /account/price-quote?sku=42
GET /auth/login
POST /auth/logout
GET /auth/callback?code=...
GET /documents/{id}/download
GET /public/search?q=...&sort=...
GET /public/health-status
~~~

Giả sử `/app-shell` chỉ chứa HTML shell công khai, còn `/me/*` chứa dữ liệu riêng. `/public/products` có thể khác theo locale/currency; giá theo account nằm riêng ở `/account/price-quote`. Tài liệu download có thể sử dụng signed URL, cần policy riêng theo quyền/expiry.

### 16.2. Bài tập 1 — Phân loại route

Điền policy cho từng route. Một hướng giải tham khảo:

| Route | Shared HTTP cache | Policy cần cân nhắc |
| --- | --- | --- |
| `/assets/app.<hash>.js` | Có thể | `public, max-age` dài, `immutable` nếu thật sự bất biến |
| `/public/categories` | Có thể | Public TTL, invalidation theo nguồn |
| `/public/products/{id}` | Có thể | Vary/URL key theo public locale/currency |
| `/app-shell` | Có thể | Chỉ nếu không chứa session/CSRF/user bootstrap |
| `/me/profile` | Không | `private, no-store` + auth |
| `/me/orders` | Không | `private, no-store` + auth/resource checks |
| `/orders/{id}` | Không | `private, no-store` + object authorization |
| `/account/price-quote` | Không | `private, no-store` + tenant/contract scope |
| `/auth/login` | Không | `no-store` cho auth flow |
| `/auth/logout` | Không | `no-store`, state change/idempotency theo contract |
| `/auth/callback` | Không | `no-store`, code/state secrets không cache |
| `/documents/{id}/download` | Thường không | Quyền/signed URL/expiry riêng |
| `/public/search` | Có điều kiện | Chỉ nếu result public; query key đầy đủ |
| `/public/health-status` | Có điều kiện | Freshness/availability policy, không lộ internals |

Các dòng “có thể” không tự cấp quyền cache: cần xem response body/headers thực, license, status and variants. Một `/public/search` nếu lọc theo user entitlement hoặc history đã trở thành private dù URL có chữ public.

### 16.3. Bài tập 2 — Thiết kế quy tắc CDN

1. Viết public allowlist và private bypass/forbid-store rules.
2. Xác định effective key cho `/public/products` theo URI, locale, currency và content encoding.
3. Xác định CDN có tôn trọng `Vary` và status/redirect/conditional responses không.
4. Đảm bảo `Set-Cookie` session không được phát từ cached public responses.
5. Viết cách test path rewriting, query normalization, allowed/non-allowed HTTP methods.
6. Mô tả cách purge public product variants khi giá tham khảo đổi.
7. Kiểm edge worker/custom rules không bỏ qua no-store ở private routes.
8. Chuẩn bị source capacity sau bypass/purge.

### 16.4. Bài tập 3 — Spring Boot và Redis scoped cache

1. Tạo Spring Security route policy cho `/public/**` và các route riêng.
2. Ở `/me/profile`, xác thực principal, trả `Cache-Control: private, no-store`.
3. Ở `/orders/{id}`, kiểm object-level authorization với trusted tenant.
4. Nếu dùng Spring `@Cacheable` cho DTO, key phải đủ tenant/resource/representation và authorization phải được kiểm ở trước cache HIT.
5. Kiểm `Cache-Control` không bị global filter hoặc gateway override.
6. Bổ sung error-handling response headers cho `401/403/302/304` khi phù hợp.
7. Không dùng Redis cache hit rate làm bằng chứng CDN shared caching an toàn.
8. Tách dữ liệu giá chốt/permission có consistency contract mạnh khỏi public response.

### 16.5. Bài tập 4 — Kiểm thử cross-account và quyền thay đổi

~~~text
A login -> GET /me/profile -> expect USER_A_ONLY marker.
B login -> GET same URI -> expect USER_B_ONLY marker.
Anonymous -> GET same URI -> auth response, no A/B marker.

A GET /orders/42 (owner).
B GET /orders/42 (not owner).
B must not receive A's order, including after A warmed caches.

Revoke A access to Document42.
A GET Document42 again after revocation acknowledgement.
Expect authorization decision, not stale shared 200.

A logout -> B login on same test browser context.
Check private browser/store behavior and no CDN reuse.

Repeat through CDN POPs and after edge rule change/rollout.
~~~

Dùng fixtures/tài khoản test, không thực hiện probing tài khoản thật không được phép. Kiểm body/headers, origin authorization logs và CDN cache outcomes cùng nhau.

### 16.6. Bài tập 5 — Thử ngôn ngữ, giá, CORS và conditional GET

- `Accept-Language: vi` rồi `en`: public body và `Vary` tương ứng.
- `currency=VND` rồi `USD`: CDN không gộp giá/đơn vị.
- `Accept-Encoding: gzip` rồi `identity`: không trả sai bytes.
- Allowed `Origin A` rồi `Origin B`: CORS metadata đúng; `Vary: Origin` khi response phụ thuộc Origin.
- ETag/304 cho public variants: validator đúng representation.
- ETag/304 cho private data: authorization luôn được thực thi theo contract, shared cache không lưu.
- Test `Set-Cookie` không bị shared-store hoặc phát lại từ endpoint công khai.
- Kiểm redirect/login callback không cache state.

### 16.7. Bảng benchmark nên điền từ số đo

| Metric | Không CDN caching | Public allowlist + private bypass | Cấu hình CDN sai trong test cô lập |
| --- | --- | --- | --- |
| Public HIT rate | Đo | Đo | Đo |
| Private shared HIT count | Phải bằng 0 | Phải bằng 0 | Phải phát hiện được |
| API p50/p95/p99 | Đo | Đo | Đo |
| Origin/DB QPS | Đo | Đo | Đo |
| CDN egress/cache cost | Đo | Đo | Đo |
| Cross-user test violations | Không chấp nhận | Không chấp nhận | Test phải bắt lỗi |
| 401/403/302 policy failures | Đo | Đo | Đo |
| Cookie/session leak checks | Đo | Đo | Đo |
| Incorrect 304/variant reuse | Đo | Đo | Đo |
| Purge propagation lag | Đo | Đo | Đo |
| Backend scoped Redis HIT | Đo | Đo | Đo |
| Auth/revocation freshness violation | Không chấp nhận | Không chấp nhận | Test phải bắt lỗi |

“Cấu hình sai” chỉ được thử trong **môi trường sandbox cô lập với dữ liệu giả**, không tạo tình huống lộ data thật để benchmark. Các ô “Đo” chưa phải kết quả thực nghiệm.

### 16.8. Câu hỏi tự kiểm tra

- HTTP shared cache khác browser private cache như thế nào?
- Vì sao CDN HIT có thể bỏ qua Spring Security ở origin?
- Một HTML có 95% nội dung public và 5% PII có được shared-cache cả response không?
- `Cache-Control: no-cache` có đồng nghĩa không được lưu response không?
- `private` và `no-store` khác nhau thế nào?
- `s-maxage` áp cho cache nào, và có nguy hiểm khi gắn vào profile không?
- Vì sao `Set-Cookie` tự nó không bảo đảm response không-cacheable?
- `Vary: Cookie` hoặc `Vary: Authorization` có thay kiểm quyền không?
- Request có Bearer token có chắc không thể bị shared-cache không?
- Một request không có Cookie có chắc public không?
- Vì sao giá riêng theo tenant không nên cache CDN chỉ theo URL?
- Khi nào `Vary: Accept-Language` hữu ích mà không phải cơ chế bảo mật?
- CDN custom cache key có tự tôn trọng mọi `Vary` không?
- Vì sao cần kiểm cả bypass lookup lẫn forbid-store?
- HTTP `302` có thể lộ dữ liệu dù không có HTML body không?
- CORS và `Vary: Origin` có tự cấp quyền xem data không?
- `ETag` và `304` có thay authorization trước revalidation không?
- Sau logout/revoke, shared cache entry bị lưu nhầm có tự mất không?
- Vì sao quyền thu hồi có thể bị stale-fill trong backend Redis?
- Spring `@Cacheable` HIT có chạy body method chứa authorization không?
- Tại sao user ID trong cache key không đủ để xác nhận quyền hiện tại?
- Web cache poisoning và web cache deception khác nhau ở đâu về nguyên nhân?
- Vì sao một URL trông như static file chưa chắc là public response?
- Test MockMvc có đủ để chứng minh CDN không leak không?
- Làm sao đo private route shared HIT mà không log PII/token?
- Khi sửa leak và tắt CDN HIT cho private routes, làm sao bảo vệ DB khỏi tăng tải?
- Những bước nào phải làm khi đã phát hiện response của A được trả cho B?

**Kết luận:** Trong **Bảo mật**, rủi ro của **HTTP shared cache với phản hồi cá nhân hóa** không nằm ở việc cache chậm hay nhanh, mà ở việc response chỉ dành cho một principal/tenant bị lưu rồi **tái sử dụng vượt ranh giới quyền truy cập**. Quyết định shared-cache dựa trên **ngữ nghĩa và phạm vi được phép chia sẻ của representation**, dùng `Cache-Control: private/no-store` cho dữ liệu riêng, chỉ cho phép CDN cache các public routes đã kiểm chứng, và đừng coi `Vary: Cookie`, `Vary: Authorization`, `Set-Cookie`, `ETag` hoặc `304` là lớp phân quyền. Spring Security, cache key Redis scoped theo tenant, CDN bypass/forbid-store và các bài test cross-user phải phối hợp trên từng tầng. Đo **public HIT, private BYPASS, API p95/p99, DB QPS, data-scope violations và freshness** cùng nhau để DATA_CACHING giảm độ trễ và tải nguồn nhưng vẫn bảo vệ **tính đúng đắn, độ mới, dung lượng và dữ liệu người dùng**.
