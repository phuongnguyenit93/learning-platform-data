# Phân biệt cache dữ liệu ứng dụng với cache phản hồi HTTP

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **cache dữ liệu ứng dụng** trong Caffeine/Redis với **cache phản hồi HTTP** trong browser, proxy hoặc CDN.
- Vẽ đường đi browser → CDN → Spring API → Caffeine/Redis → database, nhận diện nơi request được trả mà không đến tầng tiếp theo.
- Giải thích đúng `Cache-Control`, `Age`, `Expires`, `Vary`, `ETag`, `Last-Modified`, conditional GET và `304 Not Modified`.
- Phân biệt `no-store`, `no-cache`, `private`, `public`, `max-age`, `s-maxage`, `must-revalidate`, `stale-while-revalidate` và `stale-if-error`.
- Thiết kế cache an toàn theo tenant, locale, currency, `Authorization`, cookie và business deadline, không làm lộ response cá nhân hóa.
- Phân biệt invalidation ở Redis/Caffeine với purge CDN và HTTP revalidation, bảo vệ các race đọc/ghi giữa nhiều tầng.
- Tích hợp Spring Cache và Spring MVC đúng trách nhiệm, đo riêng hit ratio, độ trễ, băng thông, truy vấn nguồn và độ mới.

## 1. Hai loại cache, hai điểm chặn trong đường đọc

Trong module **DATA_CACHING**, mục tiêu cache là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn giữ tính đúng đắn, độ mới và dung lượng. Caffeine hoặc Redis thường giúp service tránh lặp lại truy vấn database. Khi API phục vụ qua HTTP, còn một cơ chế khác: **HTTP response caching** có thể chặn request ngay ở trình duyệt hoặc CDN trước khi Java service được gọi.

Ví dụ request:

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1
Host: shop.example
Accept: application/json
```

Hai loại bản sao có thể xuất hiện:

1. **Application data cache:** key `product:t9:vi:42` chứa `ProductView` hoặc snapshot với `sourceVersion`, `hardExpiresAt` trong Caffeine/Redis. Spring service dùng bản sao thay vì đọc Catalog database.
2. **HTTP response cache:** browser/CDN lưu một HTTP response phù hợp gồm status, headers và body JSON. Request sau có thể được đáp ứng **mà Spring controller không được gọi**.

```mermaid
flowchart LR
    U[Client] --> B[Browser HTTP cache]
    B --> E[CDN / proxy HTTP cache]
    E --> A[Spring API controller]
    A --> L1[Caffeine L1 dữ liệu]
    L1 --> L2[Redis L2 dữ liệu]
    L2 --> DB[(Database nguồn chuẩn)]
    B -.local hit.-> U
    E -.HTTP hit.-> B
```

Không phải request nào cũng đi hết chuỗi trên. Nếu browser hit, CDN không biết request ấy. Nếu CDN hit, Spring không được gọi. Một Caffeine hit chỉ có thể xảy ra **sau khi request đến ứng dụng**. Redis hit ratio của service không đo được mức độ CDN đã tiết kiệm HTTP origin requests.

## 2. So sánh theo đối tượng, vị trí và quyền kiểm soát

| Tiêu chí | Cache dữ liệu ứng dụng | Cache phản hồi HTTP |
| --- | --- | --- |
| **Thứ được lưu** | Object, DTO, snapshot, query result hoặc bytes nghiệp vụ | HTTP representation: body, status và metadata/header cần thiết |
| **Vị trí** | RAM JVM, Redis, service tier | Browser, reverse proxy, gateway, CDN |
| **Thành phần điều khiển** | Business code, Caffeine, Redis, `CacheManager` | HTTP semantics, cache directives và chính sách proxy/CDN |
| **Cache key** | Tenant, resource ID, locale, version, các tham số nghiệp vụ | URI/method và các request header ảnh hưởng representation theo `Vary`; có thể có CDN cache-key policy |
| **Thời hạn** | `expireAfterWrite`, Redis EX/PX, soft/hard deadline | `Cache-Control`, `Expires`, tuổi `Age` và HTTP freshness rules |
| **Kiểm tra bản mới** | SourceVersion, CAS, generation, invalidation event | Conditional request qua `ETag`/`Last-Modified` |
| **Xóa bản sao** | Evict key, DEL, generation, event L1 | Revalidation, expire, purge CDN, URL versioning; không có lệnh xóa mọi browser tùy ý |
| **Tính riêng tư** | Key và loader phải cách ly tenant/user và phân quyền | `private/public/no-store`, `Authorization`/cookie và cache key đúng |
| **Metric** | L1/L2 hit, DB QPS, heap/eviction | Browser/CDN HIT/MISS, 304, Age, origin HTTP QPS, bytes/egress |

Một Java object có thể được cache trong Redis **mà HTTP response lại không được phép lưu ở CDN**. Ví dụ Spring dùng Redis để cache bảng giá cơ sở theo tenant nhưng response của khách đã áp mã giảm giá riêng phải đặt `Cache-Control: private, no-store`.

## 3. Đừng cộng hit ratio của các tầng

Với một request:

```text
Client
  -> Browser HIT?        Nếu có, dừng.
  -> CDN HIT?            Nếu có, dừng.
  -> Caffeine HIT?       Nếu có, Spring trả từ RAM.
  -> Redis HIT?          Nếu có, không gọi DB.
  -> Database            Chỉ khi những tầng trước không phục vụ được.
```

Gọi:

- `R` là tổng request của client trong kỳ.
- `hB` là tỷ lệ browser valid hit trên các request ấy.
- `hC` là tỷ lệ CDN valid hit **trên browser miss**.
- `h1` là tỷ lệ Caffeine valid hit **trên request đến Spring**.
- `h2` là tỷ lệ Redis valid hit **trên Caffeine miss**.

Trong mô hình đơn giản một key/request:

\[
\begin{aligned}
R_{\mathrm{CDN}} &=R(1-h_B),\\
R_{\mathrm{Spring}} &=R(1-h_B)(1-h_C),\\
R_{\mathrm{Redis}} &=R(1-h_B)(1-h_C)(1-h_1),\\
R_{\mathrm{DB,miss}} &=R(1-h_B)(1-h_C)(1-h_1)(1-h_2).
\end{aligned}
\]

Giả sử `R=10.000 request/giây`, `hB=30%`, `hC=60%`, `h1=75%`, `h2=90%`:

| Đích | Số lượt/giây |
| --- | ---: |
| Browser tự phục vụ | 3.000 |
| CDN nhận request | 7.000 |
| CDN phục vụ từ cache | 4.200 |
| Spring API nhận request | **2.800** |
| Redis được tra | **700** |
| Database do miss | **70** |

Đây là ước lượng cho trạng thái bình thường, **chưa tính HTTP revalidation, background refresh, cache stampede, retry và nhiều key/request**. Một phản hồi `304` vẫn có thể là HTTP request tới Spring và một kiểm tra nguồn, nên đo actual origin QPS thay vì suy toàn bộ từ tỷ lệ hit.

## 4. HTTP lưu representation, không lưu Java entity

Một HTTP response cacheable có thể có dạng:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: W/"catalog-42-vi-v18"

{"id":42,"name":"Bàn làm việc","version":18}
```

HTTP cache lưu body và metadata của **một representation cụ thể**. Trong khi đó, Caffeine có thể lưu một `ProductSnapshot` gồm những trường nội bộ không xuất hiện trong response JSON.

Cùng một database row có thể tạo nhiều representations: JSON tiếng Việt/tiếng Anh, khác API schema, content encoding, market hoặc currency. Vì vậy:

- Key ứng dụng phải có đủ tham số tạo ra kết quả nghiệp vụ.
- HTTP key và `Vary` phải có đủ các tham số khiến representation HTTP khác nhau.
- ETag phải phản ánh representation được chọn, không chỉ biết “database row chưa đổi”.
- Invalidation của database projection và HTTP response cache có **phạm vi khác nhau**.

Không dùng cache HTTP như nơi lưu kết quả phép tính bên trong business logic hoặc coi HTTP response body là nguồn chuẩn giao dịch.

## 5. Browser, CDN, gateway và service: ai sở hữu bản sao?

**Browser private HTTP cache** thường lưu response theo chính sách giao thức; nếu vẫn fresh, browser có thể không gửi request nào. Browser back/forward cache (bfcache) là cơ chế khác, có thể lưu trạng thái document/page; không đồng nhất bfcache với HTTP cache.

**CDN/shared reverse proxy** có thể chia sẻ một response cho nhiều client. Nó phải xử lý `Authorization`, `Cookie`, URL/headers, biến thể nội dung và caching policy. CDN còn có rules riêng như bypass, cache-key customization, purge, stale serve và request collapsing. Không giả định mọi CDN hành xử giống nhau trong mọi cấu hình.

**API gateway/service mesh** có thể thực hiện HTTP caching khi được cấu hình. Sự hiện diện của gateway không có nghĩa gateway mặc định lưu response.

**Application service** sử dụng `@Cacheable`, Redis hoặc Caffeine để cache kết quả đọc nguồn; việc đó **không tự đặt `Cache-Control`, `ETag` hay `Vary`** trên response.

Muốn đánh giá cache nhiều tầng phải biết thật sự có bao nhiêu nơi đang lưu, policy của từng nơi, nguồn nào có thẩm quyền và TTL được tính từ mốc nào.

## 6. Cache-Control: no-store và no-cache không giống nhau

| Response directive | Ý nghĩa | Nhầm lẫn phổ biến |
| --- | --- | --- |
| `no-store` | Cấm cache tuân thủ chỉ thị lưu response cho mục đích tái sử dụng | “Đây chỉ là TTL bằng 0” |
| `no-cache` | Có thể lưu response nhưng phải validate với origin trước khi tái sử dụng | “Không được lưu gì” |
| `private` | Private cache được phép lưu; shared cache không được lưu toàn response | “Header này đã mã hóa body” |
| `public` | Cho phép shared cache lưu khi đáp ứng các điều kiện khác | “CDN chắc chắn HIT” |
| `max-age=60` | Freshness lifetime 60 giây cho cache áp dụng | “Sau 60 giây bản sao tự bị xóa ở mọi nơi” |
| `s-maxage=300` | Freshness lifetime 300 giây cho shared cache, ưu tiên hơn max-age khi áp dụng | “Browser cũng dùng 300 giây” |
| `must-revalidate` | Khi response stale phải revalidate thành công trước khi tái sử dụng theo semantics liên quan | “Hit fresh vẫn luôn gọi origin” |

Ví dụ response tài khoản không được lưu:

```http
Cache-Control: private, no-store
```

Ví dụ được lưu nhưng cần kiểm tra trước mỗi lần tái sử dụng:

```http
Cache-Control: no-cache
ETag: W/"product-v18"
```

Với `no-cache`, browser có thể giữ body, gửi `If-None-Match` rồi nhận `304` để tái sử dụng; không nhất thiết tải lại body. Với `no-store`, không được diễn giải là yêu cầu chỉ xóa entry Redis; đây là chỉ thị HTTP cho cache tuân thủ giao thức, không bảo đảm xóa các bản sao đã có trong log, screenshot hoặc storage ngoài HTTP.

### Khi chọn private hay public?

Một endpoint trả dữ liệu cho **mọi người như nhau** trong một variant có thể cân nhắc `public`. Một endpoint cá nhân hóa theo user/permission nên tránh shared cache bằng `private` hoặc `no-store` theo yêu cầu; nếu dữ liệu không được lưu HTTP thì `no-store` rõ ràng hơn chỉ `private`.

## 7. max-age, s-maxage, Age và deadline nguồn

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: W/"catalog-v18"
```

Khi không có ràng buộc khác:

- Browser private cache có freshness lifetime 60 giây từ `max-age`.
- Shared cache có lifetime 300 giây từ `s-maxage`.
- `Age` biểu thị tuổi response theo tính toán HTTP caching, không phải số giây còn lại.
- `Expires` có thể đặt mốc hết fresh dạng HTTP-date; freshness directives của `Cache-Control` phù hợp được ưu tiên theo quy tắc giao thức.

Nếu CDN trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Age: 120
ETag: W/"catalog-v18"
```

CDN có thể còn coi response fresh với lifetime 300 giây, nhưng browser nhận một response có `Age: 120` **không nên tự reset tuổi về 0** rồi coi còn đủ 60 giây `max-age`. Tính freshness thực tế xét tuổi đã hiệu chỉnh, thời gian lưu cư trú và các metadata liên quan.

### TTL ứng dụng không điều khiển TTL CDN

Giả sử Redis có `hardExpiresAt=10:02:00` vì bản sản phẩm chỉ được phép dùng đến thời điểm đó, trong khi HTTP CDN `s-maxage=300` tính từ `10:00:00`. Lúc `10:03:00` CDN vẫn có thể trả JSON cũ **mà không hề gọi Redis**, dù Redis entry đã hết hạn.

Nếu nghiệp vụ cấm trả bản cũ sau hard deadline, **HTTP freshness phải được giới hạn tương thích với business validity** hoặc có cách purge/validator/bypass đủ đáng tin. Đặt Redis TTL 120 giây không tự ép CDN hết hạn sau 120 giây.

## 8. Fresh, stale và revalidation

```mermaid
flowchart TD
    R[HTTP request] --> A{Có stored response khớp key/Vary?}
    A -->|Không| O[Forward tới HTTP origin]
    A -->|Có| F{Response còn fresh?}
    F -->|Có| H[Trả cached body]
    F -->|Không| V{Có validator phù hợp?}
    V -->|Có| Q[Conditional GET tới origin]
    V -->|Không| O
    Q --> T{304 Not Modified?}
    T -->|Có| U[Cập nhật metadata; dùng stored body]
    T -->|Không| N[Nhận representation mới nếu hợp lệ]
    O --> N
```

Một HTTP response hết fresh không nhất thiết bị xóa khỏi disk/RAM ngay; nó có thể được giữ để **revalidate**. HTTP response 304 giúp tái sử dụng stored body, có thể giảm byte truyền và công dựng body.

**Nhưng 304 vẫn là một request tới HTTP origin** trong trường hợp revalidation phải đến Spring. Controller hoặc validator service vẫn có thể gọi Redis/DB để xác nhận version. Do đó cần đo riêng **HTTP origin request count**, **304 count**, **origin DB read count** và **bytes sent**.

## 9. ETag, conditional GET và 304 Not Modified

ETag là validator của một representation, ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: W/"product-42-vi-v18"
Content-Type: application/json

{"id":42,"name":"Bàn làm việc"}
```

Client/cache có thể gửi:

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1
Host: shop.example
If-None-Match: W/"product-42-vi-v18"
```

Khi điều kiện phù hợp và representation chưa thay đổi, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: W/"product-42-vi-v18"
Cache-Control: public, max-age=60
```

Response `304` **không mang toàn bộ body JSON**; cache/client dùng body phù hợp đã lưu và cập nhật metadata theo giao thức. Nếu client chưa lưu body, một response 304 đơn lẻ không cung cấp body cần thiết.

### Strong và weak validator

| Loại | Ví dụ | Phù hợp |
| --- | --- | --- |
| Strong ETag | `ETag: "hash-of-exact-representation"` | So sánh representation theo strong validator semantics |
| Weak ETag | `ETag: W/"product-42-v18"` | Cùng nghĩa nhưng bytes có thể khác; revalidation GET/HEAD |

`If-None-Match` dùng weak comparison cho kiểm tra phù hợp; `If-Match` dùng strong comparison cho precondition của cập nhật. Không dùng weak ETag như thể nó xác thực chính xác bytes hoặc làm fencing token của database.

Nếu body khác theo locale, schema, compression hoặc field selection, validator phải đại diện đúng **representation**; một strong ETag chỉ chứa database row version có thể sai nếu bytes thay đổi mà version DB không đổi.

ETag **không phải authorization**. Server không được trả 304 cho người đã mất quyền chỉ vì ETag trùng, nếu hợp đồng đòi kiểm tra quyền cho request ấy.

## 10. Last-Modified và If-Modified-Since

Một response có thể dùng timestamp validator:

```http
HTTP/1.1 200 OK
Last-Modified: Sat, 05 Dec 2026 01:59:00 GMT
Cache-Control: public, max-age=60
```

Lần sau:

```http
GET /api/v1/public/products/42 HTTP/1.1
If-Modified-Since: Sat, 05 Dec 2026 01:59:00 GMT
```

`Last-Modified` phụ thuộc độ tin cậy của `updatedAt` và độ phân giải giây của HTTP-date. Hai cập nhật liên tiếp trong cùng giây có thể khó phân biệt; thay đổi logic dựng response dù row không đổi cũng có thể làm representation khác.

Nếu `If-None-Match` xuất hiện trong request, HTTP có quy tắc ưu tiên validator ETag tương ứng, không nên tự viết code chỉ xét `If-Modified-Since` trước. Với snapshot có `sourceVersion` tăng sau commit, ETag được xây dựng đúng theo representation thường dễ quản lý hơn thời gian; nhưng sourceVersion cũng cần xét locale/schema.

## 11. Vary và nhiều biến thể của cùng URI

Nếu cùng URL trả body khác nhau theo `Accept-Language`:

```http
GET /api/v1/products/42 HTTP/1.1
Accept-Language: vi
```

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
Content-Type: application/json

{"name":"Bàn làm việc"}
```

`Vary` chỉ ra các request header ảnh hưởng việc chọn representation, giúp HTTP cache tránh dùng lại bản tiếng Việt cho request tiếng Anh.

Các ví dụ phổ biến là `Vary: Accept`, `Vary: Accept-Language` và `Vary: Accept-Encoding` theo cách service chọn representation. Nếu locale nằm ở URI query `?locale=vi`, URI thường đã phân biệt variant; cần kiểm tra CDN **không bỏ query parameter ấy** trong cache key.

**Vary không thay thế phân quyền.** `Vary: Authorization` hoặc `Vary: Cookie` có thể làm cardinality bùng nổ, rò thông tin khi cache key/log không được bảo vệ và vẫn phụ thuộc rules của shared cache. Với response cá nhân hóa, ưu tiên policy `private/no-store` thích hợp.

`Vary: *` có nghĩa đặc biệt đối với việc match lại request, không dùng thay `no-store` như một biện pháp bảo mật.

## 12. Các HTTP method và status có khả năng cache khác nhau

| Method/status | Trường hợp | Điều cần lưu ý |
| --- | --- | --- |
| `GET 200` | Phổ biến nhất cho HTTP caching | Vẫn cần policy, variant và authorization đúng |
| `HEAD 200` | Metadata response | Không có body GET để lưu thay thế một cách tùy tiện |
| `304 Not Modified` | Revalidation | Không phải body mới; dùng stored response phù hợp |
| `301/308 redirect` | Có khả năng cache theo semantics | Tránh lưu redirect nhầm tenant/environment |
| `GET 404` | Có thể được cache nếu hợp lệ | Resource vừa tạo có thể bị che bởi negative cache |
| `GET 206` | Partial Content và range | Cần quy tắc riêng cho range/validator |
| `POST` | Có trường hợp cacheable theo điều kiện giao thức | Không mặc định CDN cache mọi POST |
| `PUT/PATCH/DELETE` | Thay đổi trạng thái | Không mặc nhiên purge mọi URL danh mục/search liên quan |

Một `POST /products` tạo sản phẩm không tự giúp CDN suy ra phải purge `/products?category=desk` hoặc `/search?q=desk`. Tương tự, cache 404 quá lâu có thể khiến một ID vừa được tạo vẫn bị xem là không tồn tại. Cần thiết kế **HTTP invalidation, TTL, revisioned URLs và negative cache** phù hợp với dependency thực tế.

## 13. Authorization, Cookie, Set-Cookie và an toàn dữ liệu

**Ranh giới bảo mật của shared HTTP cache khác với private application cache.** Một Redis cache do service quản lý có thể lưu một phần dữ liệu dùng chung với key theo tenant; nhưng response HTTP có thể đã ghép thêm discount, giỏ hàng, thông tin tài khoản hoặc quyền truy cập của người gọi.

### 13.1. Endpoint công khai

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=180
Content-Type: application/json

{"id":42,"name":"Bàn làm việc"}
```

Chỉ phù hợp khi cùng URI/variant thật sự có cùng nội dung cho mọi caller được phép tái sử dụng và CDN không bỏ sót cache-key input. `public` không có nghĩa CDN chắc chắn cache khi provider có rule bypass.

### 13.2. Endpoint cá nhân hóa

```http
GET /api/v1/me/orders HTTP/1.1
Authorization: Bearer <redacted-token>

HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"orders":[{"id":"o-123"}]}
```

Theo HTTP caching semantics, shared cache có ràng buộc với response của request chứa `Authorization`, trừ trường hợp response chỉ rõ có thể tái sử dụng theo những điều kiện chuẩn định. Nhưng **được phép ở mức giao thức không đồng nghĩa an toàn về nghiệp vụ**: với đơn hàng, số dư và quyền truy cập, không bật shared response caching.

### 13.3. Cookie và Set-Cookie

- `Cookie` có thể làm thay đổi representation; nếu body phụ thuộc session thì không cache public bằng key chung.
- `Set-Cookie` **không tự động cấm caching trong mọi trường hợp theo HTTP semantics**. Không lấy sự xuất hiện của header ấy làm biện pháp bảo vệ duy nhất.
- Không đưa raw cookie, access token, user ID hoặc session ID vào CDN cache key, metrics hoặc logs không kiểm soát.
- `Vary: Cookie` có thể tách variant nhưng cardinality cao và không thay thế `private/no-store` đối với response nhạy cảm.
- Trước khi bật HTTP caching trên API dùng cookie, kiểm tra rule của CDN có bỏ cookie/Authorization ra khỏi cache key hay bypass không.

**Không lưu response có thông tin người dùng ở shared cache chỉ vì endpoint dùng GET.** Nếu request trả 304, server vẫn phải áp dụng chính sách authorization phù hợp trước khi xác nhận representation cho caller.

## 14. Cache key ở ứng dụng và HTTP cache key phải đồng bộ ngữ nghĩa

Ví dụ dữ liệu nội bộ cần:

```text
ProductDataKey:
  tenantId = tenant-9
  productId = 42
  locale = vi
  currency = VND
  schemaVersion = 3
```

Ở HTTP layer, một URI có thể phản ánh các tham số:

```text
/api/v3/tenants/tenant-9/products/42?locale=vi&currency=VND
```

Nhưng nếu tenant trong URI do client gửi tùy ý, cần **xác thực quyền truy cập tenant trước khi tạo response**. Cùng product ID giữa hai tenant có thể trả các dữ liệu khác nhau; CDN/provider không được gộp chúng vào một shared entry.

| Đầu vào | Lỗi nếu bỏ sót |
| --- | --- |
| Tenant/market | Trả nhầm dữ liệu giữa khách hàng hoặc vùng |
| Currency | Hiển thị giá VND cho request USD |
| Locale | Trả sai ngôn ngữ |
| Authorization/role | Rò dữ liệu hoặc cho phép dùng response đã hết quyền |
| API schema/version | Client cũ và mới nhận JSON không tương thích |
| Query filter/sort/page | Trả danh sách sai cho URL khác |
| Content negotiation | Trả sai media type hoặc encoding |

Với HTTP cache, URI và `Vary` là thành phần tiêu chuẩn; nhiều CDN còn cho phép tùy chỉnh key. **Cấu hình CDN bỏ query string không có nghĩa application key cũng bỏ query string**, nên kiểm thử toàn bộ các biến thể thực.

Không coi `Vary` là giải pháp cho một response lẽ ra không được chia sẻ. Cách ly user không nên phụ thuộc vào một header do người dùng tự chọn.

## 15. Stale-while-revalidate và stale-if-error ở HTTP

Hai directive có thể cho phép xử lý stale có giới hạn khi HTTP cache hỗ trợ:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Sau lifetime 60 giây, cache hỗ trợ có thể phục vụ response stale trong cửa sổ 30 giây **trong khi revalidate**; nó không có nghĩa được phục vụ stale mãi nếu origin luôn chậm.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

Cache hỗ trợ có thể dùng response stale thêm một khoảng khi origin gặp lỗi phù hợp với directive và chính sách triển khai. Đây **không** phải quyền vượt qua business hard deadline, thu hồi quyền hoặc cho phép stale đối với quyết định thanh toán.

### Hai cơ chế SWR khác nhau

| HTTP SWR | Caffeine refresh |
| --- | --- |
| Caching representation tại browser/proxy/CDN | Caching application object tại JVM |
| Revalidate HTTP origin, ví dụ Spring API | Loader đọc Redis L2 hoặc database |
| Dựa trên HTTP cache directives/validator | Dựa trên `refreshAfterWrite`, executor và policy |
| Có thể tránh gửi request đồng bộ đến origin nếu stale được phép | Có thể tránh chờ loader nếu value cũ được phép trả |
| Không tự kiểm tra sourceVersion trong Redis | Không tự sinh `ETag` và `Vary` |

Một CDN request revalidation có thể đến Spring, nhưng Spring lại trả từ Caffeine/Redis cũ. Vì vậy **HTTP revalidation thành công không tự chứng minh database mới nhất đã được đọc**. Thiết kế freshness end-to-end phải xác định cache nào là nguồn validator đáng tin và lúc nào phải truy vấn authoritative source.

## 16. Invalidation: Redis DEL không purge CDN hoặc browser

Giả sử mọi tầng đang có version 17:

```mermaid
sequenceDiagram
    participant W as Write API A
    participant DB as Database
    participant R as Redis L2
    participant L as Caffeine L1 B
    participant C as CDN
    participant U as Browser
    W->>DB: COMMIT Product version 18
    W->>R: Evict product key
    Note over L: Instance B vẫn giữ version 17
    Note over C: CDN vẫn có HTTP response version 17
    U->>C: GET product
    C-->>U: 200 v17 nếu CDN còn fresh
    Note over W: Redis DEL không tự purge CDN/browser
```

| Nơi có bản sao | Cách làm mới/invalidate | Giới hạn |
| --- | --- | --- |
| Database nguồn | Commit version mới | Không tự cập nhật các cache |
| Redis data cache | DEL, version floor, generation | Event trễ; loader cũ có thể refill sau evict |
| Caffeine L1 | Local invalidate, fan-out event, TTL, version check | JVM offline có thể bỏ lỡ pub/sub |
| CDN/reverse proxy | TTL/revalidation, purge theo provider hoặc revision URL | Purge có thể trễ; không xóa browser private cache |
| Browser | Freshness timeout, validator, chuyển sang URL mới | Origin không có quyền buộc mọi browser xóa tức thời |

### Commit trước rồi invalidate vẫn có cửa sổ

```text
T1: Database v17, Redis/Caffeine/CDN v17
T2: Writer COMMIT v18
T3: HTTP client có thể vẫn HIT CDN v17
T4: Outbox consumer evict Redis và báo L1
T5: CDN purge/revalidate theo policy
T6: Browser có thể vẫn HIT private cache trong lifetime của nó
```

**Phải xác định giới hạn stale được chấp nhận trên từng đường đọc.** Với catalog mô tả sản phẩm có thể cho phép vài chục giây; với thu hồi quyền hoặc giá chốt đơn, dùng nguồn có thẩm quyền/bypass cache HTTP theo hợp đồng.

Nếu bắt buộc không mất ý định invalidation sau database commit, `@TransactionalEventListener(AFTER_COMMIT)` chỉ là callback trong process; transactional outbox/CDC cho phép lưu sự kiện cùng DB transaction, retry khi publisher chết. Tuy nhiên **outbox cũng không tạo commit nguyên tử giữa database và mọi CDN/browser**, và vẫn cần xử lý event trễ/đảo thứ tự.

## 17. Cache stampede và stale refill có thể lan từ app lên CDN

Một race nguy hiểm khi ứng dụng cache-aside:

```text
T1 Reader R: Redis MISS, đọc source version 17.
T2 Writer W: COMMIT version 18, invalidate Redis và L1.
T3 Reader R: bị pause trước SET, rồi PUT Redis value version 17.
T4 Spring controller trả HTTP body version 17.
T5 CDN lưu response version 17 với max-age/s-maxage.
```

Vậy lỗi ở cache dữ liệu ứng dụng có thể được **khuếch đại** thành bản HTTP cache sai với lifetime dài hơn.

Các biện pháp tùy consistency contract:

- **Version floor/tombstone:** khi commit v18, ghi nhận minimum acceptable sourceVersion 18 ở nơi được bảo vệ; reject loader v17.
- **Generation:** request/loader dùng generation đúng, không cho worker thế hệ cũ put vào key thế hệ mới.
- **CAS tại cache sink:** so version và ghi nguyên tử trên Redis slot phù hợp; chỉ `GET` rồi `SET` từ client không đủ.
- **Source read đủ mới:** khi read replica lag, chờ/đọc primary hoặc trả lỗi nếu yêu cầu v18.
- **Single-flight/backpressure:** tránh hàng nghìn loader trùng key khi CDN/L1/L2 cùng miss.
- **TTL/validator:** không cho HTTP response sống lâu hơn độ mới nghiệp vụ cho phép.

Một Redis key bị DEL sẽ **không còn value để so version**; vì vậy giải pháp chỉ so với entry đang tồn tại không chặn được mọi stale refill. Version floor/generation cần có vòng đời, độ bền và failure handling thích hợp.

HTTP `ETag` không tự làm CAS cho Redis; nó là validator cho **conditional HTTP requests**, không phải guard chống ghi lùi trong cache dữ liệu.

## 18. Spring Cache: cache object ở service

Một service có thể dùng Spring Cache để lưu snapshot đã công khai:

```java
@Service
public class PublicCatalogService {
    private final CatalogRepository repository;

    public PublicCatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicCatalogData",
        key = "#productId + ':' + #locale",
        unless = "#result == null"
    )
    public CatalogSnapshot getSnapshot(long productId, String locale) {
        return repository.loadPublishedSnapshot(productId, locale);
    }
}
```

`@Cacheable` tác động đến `CacheManager` được cấu hình (Caffeine/Redis tùy hệ thống). Ví dụ này **giả định product snapshot công khai**, không phụ thuộc tenant/currency. Nếu ứng dụng multi-tenant hoặc trả giá theo market, key phải bổ sung đầy đủ scope. `CatalogRepository` và `CatalogSnapshot` là kiểu domain do ứng dụng tự định nghĩa.

`@Cacheable` **không tự sinh `Cache-Control`, `Vary` hay `ETag`**. Không gọi một cache manager là “HTTP cache” chỉ vì method cuối cùng được controller gọi qua HTTP.

## 19. Spring MVC: controller quyết định HTTP policy

Controller trả response public và HTTP validator:

```java
@RestController
@RequestMapping("/api/v1/public/catalog")
public class PublicCatalogController {
    private final PublicCatalogService catalog;

    public PublicCatalogController(PublicCatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}")
    public ResponseEntity<CatalogSnapshot> get(
            @PathVariable long id,
            @RequestParam(defaultValue = "vi") String locale,
            WebRequest request) {
        CatalogSnapshot snapshot = catalog.getSnapshot(id, locale);

        // Weak ETag theo representation công khai, locale và schema.
        // Nếu body đổi do logic DTO mà sourceVersion không đổi,
        // phải đổi schema key/version tương ứng.
        String etag = "W/\"catalog-v3-" + locale
            + "-" + id + "-v" + snapshot.sourceVersion() + "\"";

        CacheControl policy = CacheControl
            .maxAge(Duration.ofSeconds(60))
            .cachePublic()
            .sMaxAge(Duration.ofSeconds(180));

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .cacheControl(policy)
                .eTag(etag)
                .build();
        }

        return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(etag)
            .body(snapshot);
    }
}
```

Đoạn mã minh họa Spring MVC `WebRequest.checkNotModified` và `ResponseEntity`, chưa cung cấp đủ imports/bean/domain để chạy độc lập. Test với Spring MVC thực tế và các header conditional, filter/security và compression là bắt buộc trước production.

### Giới hạn của ví dụ

1. `locale` ở **query string**, nên URI phân biệt representation; phải xác minh CDN không bỏ tham số này. Nếu dùng `Accept-Language` thay cho query, thêm `Vary: Accept-Language` phù hợp.
2. Weak ETag phải đổi khi **representation** đổi theo schema, locale hoặc sourceVersion; một strong ETag phải có strong comparison semantics phù hợp với bytes.
3. Ví dụ chỉ phù hợp cho **public Catalog** có hợp đồng stale cho phép `max-age=60` và `s-maxage=180`; không sao chép policy vào response đơn hàng.
4. Lần revalidation vẫn gọi `catalog.getSnapshot` trước khi so ETag, dù method có thể hit Redis/Caffeine. 304 không đồng nghĩa DB read bằng 0 nếu cache miss.
5. Application data cache TTL được cấu hình **riêng** trong Caffeine/Redis; controller không tự điều chỉnh chúng.
6. Khi có quyền truy cập, phải kiểm tra quyền và tenant trước bước quyết định trả 304; validator không chứng minh authorization.
7. Nếu nguồn data hard deadline ngắn hơn 180 giây, không được dùng policy CDN này khi business cấm stale quá deadline.

### Controller trả response cá nhân hóa

```java
@GetMapping("/api/v1/me/orders")
public ResponseEntity<OrderSummary> myOrders(
        Authentication authentication) {
    OrderSummary data = orderService.forUser(authentication);
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(data);
}
```

`CacheControl.noStore()` điều khiển **response HTTP**; Spring service vẫn có thể cache dữ liệu phụ trợ không nhạy cảm trong Redis theo policy riêng. Không dùng shared HTTP cache cho response phụ thuộc user/permission.

## 20. Invalidation với Spring @Transactional: không có transaction xuyên CDN

Giả sử writer đổi mô tả sản phẩm:

```java
@Transactional
public void renameProduct(long id, String name) {
    catalogRepository.updateName(id, name);
    events.publishEvent(new CatalogChanged(id));
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void afterCommit(CatalogChanged event) {
    applicationCache.evict(event.productId());
}
```

Đây là ví dụ **hậu commit trong process**. Nó không tự:

- Purge CDN.
- Invalidate Caffeine L1 ở những JVM khác.
- Bảo đảm event không mất khi process crash sau commit.
- Ngăn stale refill sau eviction.
- Thêm HTTP headers cho browser.

Khi yêu cầu chịu crash, lưu ý định thay đổi trong **transactional outbox** cùng transaction nguồn, cho publisher/consumer retry idempotent. Nếu CDN cần purge ngay, phải có consumer/adapter gọi API purge theo nhà cung cấp với retry, quan sát lag và phương án khi purge chưa thành công. Dùng event `sourceVersion` và guard nhằm chặn bản cũ nạp lại.

Một response có `Cache-Control: no-store` không có nghĩa database/app cache đã bị xóa; nó chỉ điều khiển HTTP cache tại tầng giao thức.

## 21. Điều tra HTTP caching bằng curl và DevTools

### Bước 1. Lấy response và headers

```bash
curl -i "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

Kiểm tra `Cache-Control`, `ETag`, `Vary`, `Age`, `Content-Type` và tình huống xuất hiện `Set-Cookie` ngoài ý muốn. Header `X-Cache`, `CF-Cache-Status` hoặc `Cache-Status` có thể hỗ trợ điều tra nếu proxy/CDN cụ thể trả chúng; không giả định mọi hệ thống có tên/semantics giống nhau.

### Bước 2. Gửi If-None-Match

Giả sử response thật ở bước trước có `ETag: W/"catalog-42-vi-v18"`:

```bash
curl -i \
  -H 'If-None-Match: W/"catalog-42-vi-v18"' \
  "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

Khi representation chưa đổi và condition hợp lệ, có thể nhận `304 Not Modified` **không kèm body JSON**. Khi đã đổi, origin trả response thích hợp có representation mới. Tránh lấy ETag mẫu làm giá trị thật khi thực hành; copy validator thực tế.

### Bước 3. Yêu cầu cache revalidate

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

`Cache-Control: no-cache` ở request yêu cầu cache tuân thủ không tái sử dụng stored response nếu chưa validation phù hợp. Nó không tự `DEL` Redis, không có nghĩa force database query và không phải cách purge CDN.

### Bước 4. Kiểm tra variant, session và layer

```bash
curl -i "https://shop.example/api/v1/public/catalog/42?locale=vi"
curl -i "https://shop.example/api/v1/public/catalog/42?locale=en"
```

So body, validator, status và HTTP cache hit. Với UI browser, quan sát tab Network và dấu hiệu memory/disk cache. Chế độ **Disable cache** khi mở DevTools không đại diện hành vi browser bình thường. Một request 304 trong Network có thể là revalidation, không phải fetch body mới.

Muốn kết luận **CDN HIT**, kết hợp provider logs/metrics và origin HTTP request count; response nhanh một mình không chứng minh hit ở CDN hay Caffeine.

## 22. Metric: giảm bytes khác với giảm database QPS

| Metric | Tầng | Câu hỏi |
| --- | --- | --- |
| Browser HTTP hit (nếu đo được) | Client | Bao nhiêu request không gửi lên mạng? |
| CDN `HIT/MISS/BYPASS` | CDN/shared cache | Bao nhiêu request được đáp ứng tại edge? |
| HTTP revalidation/`304` | CDN → origin hoặc browser → origin | Bao nhiêu lượt stale cần xác thực? |
| Response `Age` và freshness | HTTP | Bản sao được phục vụ đã bao nhiêu tuổi? |
| `HTTP origin requests` | Spring | Có bao nhiêu request thật đến API? |
| `HTTP 200/304/4xx/5xx` | HTTP origin | Revalidation, lỗi, body mới phân bố thế nào? |
| `response_bytes_sent` / egress | HTTP | Tiết kiệm bandwidth có thật? |
| Caffeine valid hit ratio | JVM | Tỷ lệ hit trên request đến app có đáp ứng deadline/version? |
| Redis hit ratio given L1 miss | Shared data cache | Hiệu quả của L2 trên lượt L1 miss |
| DB read QPS/CPU/p99 | Nguồn chuẩn | DB có giảm tải thực sự? |
| Commit→invalidation lag | App & CDN | Nguồn đổi bao lâu thì từng tầng thôi trả bản cũ? |
| `sourceVersion mismatch/stale_response_rate` | End-to-end | Có trả sai version/business deadline không? |
| Redis eviction/heap/GC, CDN storage | Hạ tầng | Chi phí giữ bản sao có phù hợp không? |

**HTTP 304 vẫn có thể làm Spring xử lý validator và gọi Redis/DB**; nó chủ yếu tránh truyền body mới. Ngược lại, CDN 200 HIT có thể không chạm Spring. Không gộp hai tình huống thành một “cache hit” duy nhất khi định lượng tiết kiệm.

Tránh đưa bearer token, cookie, user ID, product ID hoặc cache key không giới hạn vào metric label. Dùng cache namespace, tier, outcome, endpoint class, instance/shard và HTTP status; với một key cụ thể dùng trace/log lấy mẫu được bảo vệ.

## 23. Lỗi thiết kế thường gặp và cách phát hiện

| Sai lầm | Tác hại | Hướng sửa |
| --- | --- | --- |
| Nghĩ `@Cacheable` tự bật HTTP caching | Client vẫn gửi toàn bộ HTTP requests | Set đúng policy HTTP ở controller/gateway |
| Nghĩ `Redis DEL` xóa luôn CDN/browser | Response cũ vẫn fresh ở edge/client | HTTP TTL/revalidation, purge/version URL |
| Dùng `no-cache` để cấm lưu dữ liệu bí mật | Body vẫn có thể được lưu/revalidate | `no-store` theo hợp đồng bảo mật |
| `public` trên user-specific response | Rò dữ liệu giữa người dùng | `private/no-store`, authorization và CDN bypass |
| Bỏ `Vary` cho representation theo header | Trả sai ngôn ngữ/encoding | Vary phù hợp hoặc variant trong URL |
| CDN bỏ query parameter tiền tệ/locale | Cache collision | Cấu hình key đầy đủ, thử nghiệm đa variant |
| Strong ETag không theo bytes representation | Conditional request/304 sai | Hash representation hoặc dùng weak validator thích hợp |
| Cho rằng 304 đồng nghĩa DB không bị gọi | QPS nguồn vẫn có thể cao | Đo HTTP QPS và DB QPS riêng |
| HTTP TTL dài hơn hard deadline nghiệp vụ | Bản hết hiệu lực vẫn được CDN phục vụ | TTL theo contract, purge/bypass/validator |
| Cache 404 quá lâu | Record vừa tạo vẫn bị “không tồn tại” | Negative TTL nhỏ, invalidate sau create |
| Dùng `stale-if-error` cho quyết định quyền | Trả bản đã mất quyền | Fail closed hoặc đọc source đủ mới |
| Bật HTTP SWR và Caffeine refresh mà không kiểm soát version | Nhiều tầng dùng lại dữ liệu cũ | SourceVersion/generation/CAS và tests |
| Test khi cache warm, không test cold/expiry | Bỏ qua stampede và origin overload | Fault injection/scale-out/load test |

## 24. Bộ kiểm thử end-to-end

| Test | Dựng tình huống | Điều cần xác nhận |
| --- | --- | --- |
| **L1 hit** | Warm Caffeine, gọi Spring trực tiếp | Không gọi Redis/DB khi L1 valid hit |
| **L2 hit** | Xóa L1, Redis còn hợp lệ | Không gọi DB; L1 refill không gia hạn hard deadline nguồn |
| **Browser hit** | Lặp lại request trên cùng browser với response fresh | Không gửi request mạng nếu browser cache phục vụ |
| **CDN hit** | Hai client gọi cùng URL public | Có provider HIT; không gọi Spring trên lượt ấy |
| **304** | Gửi If-None-Match khớp | Không body; metadata cập nhật đúng, không lẫn 200 |
| **Validator thay đổi** | Commit version mới | ETag phản ánh representation mới |
| **Vary/locale** | Query hoặc Accept-Language khác | Không trả nhầm variant |
| **User isolation** | User A/B và token khác nhau | Không có shared HTTP cache trả dữ liệu của A cho B |
| **Set-Cookie** | Response chứa cookie phiên | Có policy rõ để không lưu nhầm tại shared cache |
| **404 → tạo record** | Cache NOT_FOUND rồi tạo resource | Record xuất hiện trong giới hạn độ mới cho phép |
| **Commit → CDN** | DB v18, Redis evict, CDN còn v17 | Bản cũ không vượt freshness/business contract |
| **Stale refill** | Loader v17 pause, writer commit v18 và evict | Guard từ chối loader v17 |
| **Replica lag** | Primary v18, replica v17 | Read path cần v18 không nhận v17 |
| **CDN failure** | Bypass cache edge | HTTP origin chịu tải tăng trong ngân sách |
| **Redis failure** | App miss L1/L2, Redis timeout | Source fallback bounded, không trả stale cấm |
| **SWR/stale-if-error** | Origin chậm/lỗi sau HTTP TTL | Stale đúng cửa sổ và behavior provider |
| **Header middleware** | Chạy qua auth filter/compression/gateway | Header cuối đến client đúng như thiết kế |
| **Cache poisoning** | Thay query/host/variant header | Response attacker điều khiển không bị dùng cho user khác |

### Test hard deadline xuyên tầng

```text
Given:
  Product v18 chỉ hợp lệ tới 10:02:00
  Redis hardExpiresAt = 10:02:00
  CDN s-maxage = 300 giây kể từ 10:00:00

When:
  10:03:00 client GET qua CDN, vẫn có CDN HIT v18

Then:
  Nếu nghiệp vụ cấm phục vụ v18 sau 10:02:00, đây là FAIL.
  Redis đã expire đúng không giúp vì request không đến Redis.
  Phải giảm HTTP freshness, purge/version URL hoặc bypass
  với đường đọc đòi hỏi dữ liệu hiện hành.
```

## 25. Bài tập thực hành: Product API và Orders API

Một hệ thống có **6 Spring Boot instances** với Caffeine L1, Redis L2, PostgreSQL Catalog và CDN trước API. Product description là public, thay đổi vài lần mỗi giờ. Orders API trả dữ liệu riêng theo bearer token.

Team đề xuất:

```http
GET /api/v1/public/products/42?locale=vi
Cache-Control: public, max-age=60, s-maxage=300
ETag: W/"product-42-vi-v18"
```

Trong khi Redis data cache có hard deadline 120 giây và Caffeine L1 TTL 20 giây.

**Yêu cầu:**

1. Vẽ browser → CDN → Spring → Caffeine → Redis → PostgreSQL, phân biệt bốn loại hit.
2. Vì sao `@Cacheable` trên service không tự làm CDN cache HTTP response?
3. Vì sao HTTP `s-maxage=300` có thể vi phạm hard deadline 120 giây của dữ liệu nguồn? Thiết kế lại chính sách độ mới.
4. Phân biệt `no-cache` và `no-store`. Orders API nên dùng policy nào?
5. Nếu locale nằm ở query, CDN cache key phải giữ gì? Nếu chọn theo `Accept-Language`, cần `Vary` nào?
6. Tạo ETag version 18 theo product, locale và schema. Khi nào dùng weak hoặc strong validator?
7. Viết `If-None-Match` và giải thích khi nào nhận 304, khi nào 200. Vì sao 304 chưa chắc tiết kiệm DB CPU?
8. Writer commit v19, evict Redis, nhưng Caffeine B và CDN còn v18: cần làm gì với từng tầng?
9. Loader lấy v18 trước commit v19, put sau eviction: thiết kế sourceVersion floor/generation/CAS và test bằng latch.
10. Với 10.000 request/giây, browser hit 30%, CDN hit 60% trên browser miss, L1 hit 75% trên request vào app, L2 hit 90% trên L1 miss: tính Spring QPS, Redis QPS và DB miss QPS.
11. Vì sao `Vary: Authorization` không được coi là biện pháp bảo mật thay cho việc không shared cache response Orders?
12. Thiết kế dashboard kết hợp CDN HIT, HTTP 304, byte egress, Redis/L1 hit, DB QPS, version mismatch và API p99.

**Đáp án gợi ý câu 10:** 7.000 request/giây tới CDN, 2.800 tới Spring, 700 tra Redis và 70 miss xuống nguồn, **chưa cộng refresh/retry**.

## 26. Checklist trước khi triển khai

- [ ] Đã xác định thứ được lưu là application object hay HTTP response representation.
- [ ] Có sơ đồ browser/CDN/Spring/Caffeine/Redis/source và metric riêng từng tầng.
- [ ] Biết `@Cacheable` không tự tạo `Cache-Control` hoặc purge CDN.
- [ ] Hit ratio có mẫu số rõ, chỉ tính valid hit đạt độ mới/permission.
- [ ] Dữ liệu public được đánh dấu `public` chỉ khi mọi request cùng variant được phép chia sẻ.
- [ ] Dữ liệu cá nhân/permission dùng `private`/`no-store` theo policy và không shared cache.
- [ ] `no-cache` không bị nhầm với cấm lưu; `no-store` không bị nhầm với Redis DEL.
- [ ] `max-age`, `s-maxage`, `Age` và `Expires` được kiểm tra trên response thực.
- [ ] HTTP freshness không vượt business hard deadline theo hợp đồng.
- [ ] `Vary` hoặc URI/CDN key phản ánh locale, currency, schema và các variant liên quan.
- [ ] Không dùng raw Authorization/Cookie làm metric label hoặc proxy key không an toàn.
- [ ] ETag/Last-Modified đúng representation; 304 không mang body đầy đủ.
- [ ] Negative 404 và redirect có TTL/invalidation phù hợp.
- [ ] SWR/stale-if-error chỉ bật khi provider hỗ trợ và nghiệp vụ cho phép stale.
- [ ] Có invalidation riêng cho Redis, nhiều JVM Caffeine và CDN nếu cần.
- [ ] Có version/generation/CAS chống stale refill và xử lý replica lag.
- [ ] Đã kiểm tra commit→invalidation lag theo tầng và thiết kế outbox nếu cần độ bền event.
- [ ] Endpoint chốt tồn kho, giá, số dư và quyền vẫn xác nhận tại nguồn có thẩm quyền.
- [ ] Đã test browser/CDN hits, 304, 200, Vary, cookie, authorization, cold start, failover.
- [ ] Dashboard đo bytes, HTTP origin QPS, DB QPS, p95/p99, staleness và chi phí.

## Kết luận

**Cache dữ liệu ứng dụng và cache phản hồi HTTP là hai lớp tối ưu độc lập, có thể cùng xuất hiện trên một đường đọc.** Caffeine và Redis lưu giá trị nghiệp vụ để giảm truy vấn nguồn khi request đã đến Spring, còn HTTP cache lưu response representation để browser, proxy hoặc CDN có thể phục vụ **trước cả ứng dụng**. Vì thế Redis eviction không tự xóa HTTP response, `@Cacheable` không tự tạo HTTP caching policy và HTTP ETag/304 không thay thế sourceVersion/CAS của dữ liệu cache. Muốn tối ưu mà không trả sai, phải thiết kế key, TTL, validator, authorization và invalidation **theo từng tầng**, rồi đo cả HTTP QPS, DB QPS, bytes, latency và độ mới; những quyết định nghiệp vụ quan trọng vẫn thuộc về nguồn có thẩm quyền.
