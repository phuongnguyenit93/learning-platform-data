# Cache-Control, Expires, Age và điều kiện cache phản hồi

> **Chương:** Cookie và cache  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** HTTP caching ở phía client, forward proxy, gateway và CDN; cách quyết định **lưu**, **tái sử dụng**, **làm mới (revalidate)** hoặc **không lưu** response. Ví dụ minh họa Java 17+, JDK HttpClient, Spring Framework 6.1+ (RestClient) và WebClient; quy tắc ngữ nghĩa dựa trên HTTP caching (RFC 9111) và HTTP semantics (RFC 9110). Mỗi transport/library và cache intermediary có thể hỗ trợ một tập tính năng khác nhau.

## 1. Một response 200 không có nghĩa request sau phải ra mạng

Ứng dụng tích hợp gọi Inventory API để lấy thông tin sản phẩm:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Host: catalog.partner.example
Accept: application/json

HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=120
ETag: "catalog-p42-v7"
Content-Type: application/json
Content-Length: 46

{"sku":"P-42","name":"Bàn phím","active":true}
```

Một HTTP cache tương thích, đã lưu response hợp lệ và được phép tái sử dụng, có thể trả lại response cho GET cùng cache key trong khoảng response còn fresh **mà không gửi request mới tới origin**. Điều này giảm network latency, số kết nối, chi phí rate limit và tải upstream.

Nhưng thay header thành:

```http
Cache-Control: private, no-store
```

thì cache chuẩn không được lưu response đó. Nếu response chứa thông tin tài khoản cá nhân mà một shared CDN vô tình lưu và trả cho user khác, vấn đề không còn là hiệu năng mà là **rò rỉ dữ liệu xuyên người dùng/tenant**.

Và nếu response là:

```http
Cache-Control: no-cache
ETag: "catalog-p42-v7"
```

thì `no-cache` **không có nghĩa không được lưu**. Cache có thể giữ representation, nhưng phải revalidate với origin trước khi dùng lại để đáp ứng request.

### Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Xác định các loại cache: browser/private, shared proxy, CDN và application cache.
2. Giải thích `Cache-Control`, `Expires`, `Age`, `Date`, `ETag`, `Last-Modified`, `Vary` và thứ tự ưu tiên giữa chúng.
3. Phân biệt **cacheable**, **fresh**, **stale**, **reusable**, **requires revalidation** và **not storable**.
4. Tính current age và freshness lifetime, không nhầm `Age` với TTL còn lại.
5. Phân loại status/method có thể cache, xử lý `Authorization` và `Cookie` đúng ranh giới bảo mật.
6. Tái xác thực bằng `If-None-Match`/`If-Modified-Since` và xử lý `304 Not Modified`.
7. Biết JDK HttpClient/RestClient/WebClient **không tự trở thành HTTP cache** nếu không có cache implementation/layer thích hợp.
8. Thiết kế cache key có xét `Vary`, identity/tenant và URI; không trộn dữ liệu riêng tư.
9. Viết và kiểm thử conditional GET, 304, cache policy và response headers qua HTTP server giả lập.
10. Quan sát cache hits, misses, stale, revalidations và rủi ro dữ liệu cũ trong production.

## 2. HTTP cache nằm ở đâu trong chuỗi request/response?

```mermaid
flowchart LR
    A["OrderService HTTP client"] --> B["Private/client cache<br/>nếu được cấu hình"]
    B --> C["Forward proxy / gateway cache<br/>shared"]
    C --> D["CDN/reverse proxy<br/>shared"]
    D --> E["Catalog API origin"]
    E -. "Cache-Control, ETag, Expires" .-> D
    D -. "Age / cache status" .-> C
    C -. "cached response" .-> B
    B -. "response" .-> A
```

Một đường đi thực tế có thể có nhiều tầng cache hoặc không có tầng nào. Một ứng dụng Java gọi API qua reverse proxy có thể nhận response từ CDN mà không biết origin không được gọi.

| Loại cache | Ví dụ | Ranh giới chia sẻ | Rủi ro |
| --- | --- | --- | --- |
| Private HTTP cache | Browser profile, cache của một HTTP client dành riêng cho một principal | Một người dùng hoặc một phạm vi riêng được cô lập | Dữ liệu nhạy cảm bị giữ quá lâu trên máy |
| Shared HTTP cache | Corporate forward proxy, CDN, reverse proxy cache | Nhiều callers | Rò dữ liệu user A sang user B |
| Application data cache | Caffeine/Redis keyed bởi service hoặc domain | Tùy thiết kế ứng dụng | Không tự áp RFC 9111, dễ đặt key sai |
| API gateway response cache | Gateway quản lý caching theo route/policy | Thường chia sẻ | Query/cookie/Authorization/Vary bị bỏ qua |
| Cache trong SDK | Thư viện có cấu hình cache riêng | Thường theo instance/disk | Hành vi có thể khác HTTP cache chuẩn |

### 2.1. Cache key: không chỉ là path

HTTP caching mặc định xác định response theo **target URI** và request method (cộng các yếu tố của `Vary`, nếu có). URI gồm scheme, authority/host, path, query; hai URI khác query có thể là hai tài nguyên khác nhau:

```text
GET https://api.example.test/items?locale=vi
GET https://api.example.test/items?locale=en
GET https://api.example.test/items?page=1
GET https://api.example.test/items?page=2
```

Một cache tùy biến chỉ lấy `/items` làm key sẽ trả sai dữ liệu. Một cache tùy biến chỉ dùng URL nhưng bỏ tenant/principal có thể nghiêm trọng hơn: trả dữ liệu của người dùng khác.

`Vary` bổ sung các request header cần xét để chọn stored representation. Nó không thay thế cơ chế cache isolation cho thông tin nhạy cảm. Sự khác biệt giữa **cache key theo HTTP** và **business authorization boundary** phải được thiết kế rõ.

### 2.2. Cache policy có thể bị nhiều lớp diễn giải

Origin phát:

```http
Cache-Control: max-age=60
```

CDN có thể lưu response nếu cacheable và policy cho phép, proxy có thể lưu hoặc không, còn JDK HttpClient thuần thường vẫn gửi GET mới mỗi lần nếu không được ghép với cache. Header không phải yêu cầu “mọi client phải lưu”. Nó điều khiển **những cache có triển khai cơ chế cache**.

### 2.3. Các câu hỏi trước khi bật cache

- Resource có được phép dùng lại sau một thời gian không?
- Dữ liệu có khác theo principal, tenant, locale, content encoding, query hay scope?
- Có yêu cầu nhất quán mạnh (giá/tồn kho/chính sách quyền) không?
- Một response chứa `Set-Cookie` hoặc `Authorization` có thể bị shared cache lưu nhầm không?
- Ai sở hữu invalidation sau mutation?
- Stale response có làm sai nghiệp vụ hay chỉ làm giảm độ tươi?
- Cần đo cache hits ở client, gateway hay cả origin?

**Cacheability là vấn đề ngữ nghĩa và bảo mật trước khi là tối ưu hiệu năng.**

## 3. Ba quyết định riêng biệt của một cache

Đừng dùng một boolean `cacheable` để gộp mọi điều kiện.

```mermaid
flowchart TD
    A["Received response"] --> B{"Có được lưu? (store)"}
    B -- "Không" --> X["Không lưu"]
    B -- "Có" --> C["Lưu representation + metadata"]
    C --> D{"Request sau khớp key/Vary/scope?"}
    D -- "Không" --> E["Cache miss / đi origin"]
    D -- "Có" --> F{"Fresh và được reuse trực tiếp?"}
    F -- "Có" --> G["Cache hit, không gọi origin"]
    F -- "Không" --> H{"Được dùng stale theo policy?"}
    H -- "Có" --> I["Serve stale / revalidate phù hợp"]
    H -- "Không" --> J["Revalidate / fetch lại"]
    J --> K{"304 Not Modified?"}
    K -- "Có" --> L["Update metadata; trả body đã lưu"]
    K -- "Không" --> M["Dùng response mới / xử lý lỗi"]
```

1. **Store:** cache có được phép giữ response và metadata không?
2. **Select:** có entry phù hợp URI, method, `Vary` và authorization boundary không?
3. **Reuse:** entry có đủ fresh hoặc được phép serve stale, hay bắt buộc revalidate?

Ví dụ:

| Header | Được lưu? | Dùng lại ngay? |
| --- | --- | --- |
| `Cache-Control: no-store` | Không | Không có stored entry mới để dùng |
| `Cache-Control: private, max-age=120` | Private cache có thể | Trong 120s nếu khớp request; shared cache không lưu |
| `Cache-Control: no-cache` | Có thể | Không; phải validate trước khi reuse |
| `Cache-Control: public, max-age=120` | Cache có thể | Có nếu các điều kiện khác phù hợp và response fresh |
| `Cache-Control: max-age=0` | Có thể | Thường phải revalidate ngay vì freshness lifetime bằng 0 |
| `Cache-Control: max-age=60, must-revalidate` | Có thể | Khi fresh có thể dùng; khi stale phải revalidate thành công |

Các hàng trên giả định method/status được cache hỗ trợ, không có `Vary: *`, không có directive mâu thuẫn và không có quy tắc khác cấm store/reuse.

## 4. Cache-Control của response: từng directive có nghĩa gì?

`Cache-Control` chứa danh sách directives, ví dụ:

```http
Cache-Control: public, max-age=600, s-maxage=60
```

### 4.1. `max-age=N`

Thời gian fresh tối đa **N giây** theo tuổi response trong HTTP cache. Không phải “N giây kể từ lúc client vừa nhận response” nếu response đã nằm tại proxy trước đó; `Age` và `Date` có thể làm response gần hết freshness khi tới client.

```http
Cache-Control: max-age=300
```

Cache có thể tái sử dụng response trong freshness window, nếu không có yêu cầu revalidation và các điều kiện khác phù hợp.

### 4.2. `s-maxage=N`

Chỉ dành cho **shared caches**, thường cho phép đặt lifetime khác private cache:

```http
Cache-Control: public, max-age=600, s-maxage=30
```

- Private cache dùng freshness 600 giây.
- Shared cache dùng freshness 30 giây.

`s-maxage` thay thế `max-age` và `Expires` khi shared cache xác định freshness; nó cũng có tác động revalidation tương ứng theo chuẩn đối với shared cache. Không dùng `s-maxage` để “giảm TTL của browser” vì browser private cache sẽ không lấy nó làm freshness chính.

### 4.3. `public`

Chỉ ra rằng shared cache có thể lưu response, ngay cả trong những trường hợp mặc định bị hạn chế, **nếu không có quy tắc cấm khác** và cache hỗ trợ response. Không có nghĩa “nội dung không nhạy cảm” theo đánh giá bảo mật tự động. Một lập trình viên thêm `public` lên response cá nhân là rủi ro nghiêm trọng.

```http
Cache-Control: public, max-age=86400
```

Thích hợp hơn cho danh mục công khai hoặc asset versioned; không áp dụng bừa cho `/users/me`, sao kê hoặc token endpoints.

### 4.4. `private`

**Shared cache không được lưu** response; private cache dành riêng cho người dùng có thể lưu nếu không có `no-store` và các quy tắc khác cho phép.

```http
Cache-Control: private, max-age=60
```

Nội dung có thể được lưu trên client trong 60 giây, không phải tại CDN dùng chung. `private` **không có nghĩa không lưu trên browser**. Nếu chính sách yêu cầu không lưu dữ liệu nhạy cảm, xem `no-store` và storage policies khác.

### 4.5. `no-store`

Chỉ thị cache **không lưu response/request liên quan** theo semantics, kể cả private/shared cache áp dụng. Dùng với nội dung như access token, thông tin tài chính nhạy cảm hoặc dữ liệu mà policy không cho phép caching:

```http
Cache-Control: no-store
```

**Không nên hiểu quá mức:**

- `no-store` không đảm bảo xóa ngay dữ liệu đã được lưu trước khi policy đổi.
- Nó không kiểm soát logs, heap dump, application database, browser history hoặc cache tùy biến không tuân thủ.
- Nó không mã hóa dữ liệu trên đường truyền; vẫn dùng HTTPS và giới hạn logging.

### 4.6. `no-cache`

Cho phép lưu nhưng **không được tái sử dụng để đáp ứng request tiếp theo nếu chưa xác thực thành công với origin**:

```http
Cache-Control: no-cache
ETag: "v17"
```

Một conditional GET có thể nhận `304 Not Modified` và sử dụng lại body đã lưu. Vì thế `no-cache` có thể giảm bandwidth mà vẫn xác minh tính mới mỗi lần.

**Cảnh báo thuật ngữ:** `no-cache` không đồng nghĩa “không có cache”, `no-store` mới là lựa chọn rõ khi không muốn cache lưu response.

### 4.7. `must-revalidate`

Khi entry trở thành stale, cache không được dùng lại để đáp ứng request nếu chưa revalidate thành công (theo semantics chuẩn). Trên những tuyến mạng bị ngắt, **không** suy rằng có thể serve stale vô điều kiện.

```http
Cache-Control: private, max-age=30, must-revalidate
```

Trong 30 giây fresh, private cache có thể reuse. Sau đó, cần conditional GET hoặc tải lại representation; nếu origin không thể xác thực, cache không tự đưa stale data khi directive này đang ràng buộc.

### 4.8. `proxy-revalidate`

Tương tự yêu cầu revalidation khi stale nhưng chỉ áp dụng cho **shared caches**. Nó không làm private cache bắt buộc revalidate theo cùng cách. Khi dùng, cần hiểu hành vi CDN/proxy cụ thể; nhiều hệ thống chỉ cấu hình một nhóm directives quen thuộc.

### 4.9. `immutable`

Gợi ý rằng representation sẽ **không thay đổi trong thời gian còn fresh**, giảm những lần revalidation không cần thiết do request reload/refresh. Thường hợp lý cho asset có content hash trong URL:

```http
Cache-Control: public, max-age=31536000, immutable
```

Không áp dụng cho URL sản phẩm không versioned nếu nội dung có thể đổi trong TTL. `immutable` không biến file thành bất biến và không kéo dài freshness quá `max-age`.

### 4.10. `stale-while-revalidate` và `stale-if-error`

Các extensions cho phép dùng response đã stale có kiểm soát, **khi cache hỗ trợ và các ràng buộc cache khác cho phép**:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Sau 60 giây freshness, một cache hỗ trợ có thể serve stale trong cửa sổ thêm 30 giây trong khi revalidate (thường ở background), giúp giảm latency. Không bảo đảm mọi HTTP client/proxy đều hỗ trợ.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

Một cache hỗ trợ có thể trả stale trong một khoảng cho phép khi gặp lỗi phù hợp ở origin/đường đi. Đây là tradeoff availability–freshness; dữ liệu giá/tồn kho/thanh toán có thể không được phép stale như ảnh/logo.

**Tránh ghép tùy tiện** `must-revalidate` với policy serve-stale: các directive có ràng buộc không được serve stale nếu chưa validate; phải kiểm tra ngữ nghĩa và hỗ trợ triển khai thực tế thay vì tự giả định extension vượt quyền.

### 4.11. `no-transform`

Yêu cầu intermediary không chuyển đổi payload theo những cách nhất định (ví dụ tối ưu nén/định dạng ảnh) khi xử lý response; không phải directive làm response fresh hay stale. Nó không có tác dụng chống caching hoặc đảm bảo dữ liệu bí mật không lộ.

### 4.12. Tổng hợp những chỉ thị dễ nhầm

| Directive response | Ai áp dụng? | Store? | Fresh/reuse |
| --- | --- | --- | --- |
| `public` | Private/shared | Có thể | Không tự xác định TTL |
| `private` | Shared bị cấm; private có thể | Private có thể | Phụ thuộc freshness |
| `no-store` | Caches phù hợp | Không | Không lưu entry mới |
| `no-cache` | Caches phù hợp | Có thể | Revalidate trước khi reuse |
| `max-age=120` | Private/shared | Có thể | Freshness 120s nếu không bị ghi đè |
| `s-maxage=30` | Shared | Có thể | Shared freshness 30s |
| `must-revalidate` | Private/shared | Có thể | Khi stale phải validate thành công |
| `proxy-revalidate` | Shared | Có thể | Khi stale phải validate thành công |
| `immutable` | Cache hiểu extension | Có thể | Không thay TTL, hạn chế revalidate khi fresh |
| `stale-while-revalidate=30` | Cache hỗ trợ | Có thể | Cửa sổ serve-stale có điều kiện |
| `stale-if-error=120` | Cache hỗ trợ | Có thể | Có thể stale khi lỗi, có ràng buộc |

Không đọc bảng như một whitelist tuyệt đối: method/status, `Authorization`, `Vary`, request directives và response metadata đều có thể làm thay đổi kết luận.

## 5. Cache-Control của request: caller cũng có tiếng nói

Client có thể đưa các directives vào **request** để yêu cầu cache điều chỉnh cách phục vụ; request directives **không tự sửa cache policy của response đã lưu**.

| Directive request | Ý nghĩa thực tế |
| --- | --- |
| `Cache-Control: no-cache` | Yêu cầu không dùng cached response để đáp ứng nếu chưa validate thành công |
| `Cache-Control: no-store` | Yêu cầu cache không lưu request hoặc response liên quan |
| `Cache-Control: max-age=N` | Chỉ chấp nhận response có tuổi không quá N giây theo semantics |
| `Cache-Control: min-fresh=N` | Yêu cầu còn fresh thêm ít nhất N giây |
| `Cache-Control: max-stale=N` | Cho phép một số stale entries trong giới hạn N nếu policy khác không cấm |
| `Cache-Control: only-if-cached` | Không truy cập origin; nếu không đáp ứng từ cache, có thể trả `504 Gateway Timeout` |

Ví dụ muốn kiểm tra lại representation:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Cache-Control: no-cache
```

Một cache tuân thủ sẽ tìm cách revalidate thay vì đơn giản trả stored entry dù đang fresh (khi phù hợp). Ở tầng Java application, chỉ thêm header không làm một transport vốn **không có cache** tự tạo cache hoặc validation engine.

### 5.1. `max-age=0` và `no-cache` khác nhau

`max-age=0` yêu cầu tuổi response không quá 0; response thực tế thường bị xem không đủ fresh và phải revalidate. `no-cache` diễn đạt trực tiếp yêu cầu xác thực trước khi reuse. Đừng coi chúng là hai cách viết **hoàn toàn đồng nghĩa trong mọi edge case**.

### 5.2. `Pragma: no-cache` và tương thích cũ

`Pragma: no-cache` là cơ chế lịch sử liên quan HTTP/1.0 requests; nó không thay `Cache-Control` hiện đại. Nếu cần nói chuyện với proxy cũ, có thể bổ sung vì compatibility, nhưng chính sách mới nên dựa trên HTTP caching semantics của `Cache-Control`.

### 5.3. `only-if-cached` không phải offline storage magic

Nếu cache không có representation phù hợp, một implementation hỗ trợ `only-if-cached` có thể trả `504` mà không đi origin. JDK HttpClient/RestClient/WebClient thuần không có cache engine mặc định để hiểu rằng request “chỉ dùng cache” phải trả dữ liệu cục bộ.

## 6. Expires và Date: lifetime bằng mốc thời gian tuyệt đối

`Expires` là HTTP-date thể hiện thời điểm response hết fresh:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 03:05:00 GMT
```

Nếu không có freshness directives được ưu tiên, freshness lifetime từ explicit expiry xấp xỉ:

\[
freshness\_lifetime=\max(0,\ Expires-Date)
\]

Trong ví dụ: lifetime 300 giây. Nhưng **response không tự fresh đến 03:05 chỉ vì client nhận lúc 03:04**: thời gian nó ở intermediary phải được tính vào current age.

### 6.1. Thứ tự ưu tiên freshness lifetime

Thông thường:

1. **Shared cache** có `s-maxage` hợp lệ → dùng nó.
2. Nếu không, có `max-age` hợp lệ → dùng nó.
3. Nếu không, có `Expires` hợp lệ → dùng `Expires` tương ứng với `Date` theo semantics HTTP.
4. Nếu không có explicit freshness → **có thể** dùng heuristic freshness trong một số trường hợp được phép, không phải mọi response.

```http
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 04:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=10
```

- Shared cache: freshness lifetime **10 giây**.
- Private cache: freshness lifetime **60 giây**.
- `Expires` một giờ **không thắng** `max-age` hoặc `s-maxage` tương ứng.

### 6.2. Expires trong quá khứ

`Expires` ở thời điểm trước hoặc bằng `Date` thường biểu thị response stale ngay. Tuy nhiên, nếu `max-age` hợp lệ được ưu tiên, `Expires` quá khứ không thể tự ghi đè max-age; phải áp dụng precedence.

### 6.3. Đồng hồ và HTTP-date

`Date` và `Expires` là timestamp dạng HTTP-date. Cache không nên chỉ lấy wall-clock local và trừ thẳng theo cách bỏ qua network transit/`Age`. Clock skew giữa origin, proxy và client là một trong những lý do chuẩn dùng **corrected age** thay vì so sánh đồng hồ ngây thơ.

## 7. Age: response này đã “già” bao nhiêu?

`Age` là header phản ánh **ước lượng tuổi response tính bằng giây** theo HTTP caching, thường được cache intermediary cập nhật khi gửi stored response:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: max-age=120
Age: 75
```

Không thể kết luận “còn 120 giây nữa” sau khi nhận header. Nếu current age xấp xỉ 75 giây, freshness còn khoảng **45 giây** (trước khi cộng thời gian truyền/đợi và những hiệu chỉnh khác).

### 7.1. Age không phải thời gian sống còn lại

| Header | Ý nghĩa |
| --- | --- |
| `max-age=120` | Freshness lifetime 120 giây |
| `Age: 75` | Ước lượng response đã có tuổi 75 giây ở thời điểm liên quan |
| `Expires` | Mốc hết fresh, không phải age |
| `Date` | Thời gian message được tạo tại origin hoặc theo semantics HTTP |

Một response có `Age: 0` không tự động cacheable. Một response không có `Age` cũng **không đảm bảo mới được tạo ngay bây giờ**; cần cân nhắc `Date`, network delay và trạng thái cache.

### 7.2. Công thức tính current age theo mô hình HTTP caching

Trong mô hình RFC 9111, ký hiệu các mốc tại cache:

- `request_time`: lúc cache gửi request tới upstream.
- `response_time`: lúc cache nhận response từ upstream.
- `date_value`: giá trị `Date` (nếu có).
- `age_value`: giá trị `Age` (nếu không có, xử lý theo chuẩn).
- `now`: thời điểm hiện tại tại cache.

\[
apparent\_age=\max(0,\ response\_time-date\_value)
\]

\[
response\_delay=response\_time-request\_time
\]

\[
corrected\_age\_value=age\_value+response\_delay
\]

\[
corrected\_initial\_age=
\max(apparent\_age,\ corrected\_age\_value)
\]

\[
resident\_time=now-response\_time
\]

\[
current\_age=corrected\_initial\_age+resident\_time
\]

Các đại lượng thời gian được quy đổi cùng đơn vị, thường là giây. Công thức phản ánh **tuổi tối thiểu hợp lý** và thời gian response đã sống trong cache, không chỉ phép trừ `now - Date`.

### 7.3. Ví dụ tính tay

Một proxy gửi request lúc 10:00:01; nhận response lúc 10:00:02. Header:

```http
Date: Fri, 11 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Age: 30
```

Tại 10:00:22 (20 giây sau khi proxy nhận):

```text
apparent_age        = max(0, 10:00:02 - 10:00:00) = 2s
response_delay      = 10:00:02 - 10:00:01 = 1s
corrected_age_value = 30s + 1s = 31s
corrected_initial_age = max(2s, 31s) = 31s
resident_time       = 20s
current_age         = 31s + 20s = 51s
freshness_lifetime  = 60s
remaining_freshness ≈ 9s
```

Response có thể còn fresh khoảng 9 giây trong giả thiết này. Nếu còn muốn chắc chắn dữ liệu mới nhất, caller có thể yêu cầu revalidation theo contract.

### 7.4. Đừng lấy Age của nhiều lớp rồi tự cộng lại

Nếu một reverse proxy trả `Age: 30` và forward proxy giữ response 20 giây, forward proxy cập nhật tuổi theo đúng HTTP caching semantics. Client phía sau **không tự cộng 30 + 20 thêm một lần nữa** khi đã nhận `Age` được cập nhật đầy đủ, rồi cộng tiếp `Date` một cách cơ học. Phải dùng cùng một thuật toán và biết mốc thời gian đang đo.

### 7.5. Freshness ở shared cache và private cache có thể khác nhau

```http
Cache-Control: public, max-age=600, s-maxage=60
Age: 45
```

Giả định các điều kiện reuse đều phù hợp:

- Shared cache: 60 − 45 ≈ **15 giây** freshness còn lại.
- Private cache: 600 − 45 ≈ **555 giây** freshness còn lại.

`Age` là thuộc tính tuổi response, còn `s-maxage`/`max-age` xác định **ngưỡng freshness khác nhau** theo loại cache.

## 8. Điều kiện cơ bản để lưu và dùng response từ HTTP cache

Một cache không nên dựa vào đúng một header `Cache-Control`. Cần xét **method, status, directives, authorization và việc hiểu nội dung**, đồng thời kiểm soát cache key.

### 8.1. Những điều kiện lưu trữ thường phải đáp ứng

Một cache chuẩn kiểm tra các điều kiện tương tự:

- HTTP method của request được cache hiểu và cho phép lưu.
- Response có final status mà cache hiểu và được phép lưu.
- Không có `Cache-Control: no-store` trên request/response liên quan.
- Nếu là shared cache, response không chứa `private` cấm shared storage.
- Nếu request có `Authorization`, shared cache phải tuân thủ quy tắc chặt hơn; xem mục 10.
- Response có thể được lưu theo explicit freshness, default cacheability hoặc điều kiện được HTTP semantics định nghĩa; không tự cache mọi status vô điều kiện.
- Cache phải lưu metadata cần thiết như method/URI, `Date`, `Age`, `Vary`, validators và cache directives.

### 8.2. Điều kiện tái sử dụng còn nghiêm ngặt hơn

Dù đã lưu, cache chỉ reuse nếu:

1. Request method/target URI và các trường chọn representation phù hợp.
2. `Vary` cho phép match, không có `Vary: *` ngăn lựa chọn response.
3. Response không bị invalidated bởi unsafe request liên quan hoặc thay đổi chính sách.
4. Response đủ fresh **hoặc** được serve stale hợp lệ.
5. Các request/response directives không buộc revalidation trước reuse.
6. Scope principal/tenant/authorization không bị vượt qua.

### 8.3. Status code và khả năng caching

Các status thường có **default cacheability theo HTTP semantics** bao gồm 200, 203, 204, 206, 300, 301, 308, 404, 405, 410, 414 và 501 (điều kiện method/metadata vẫn phải phù hợp). Không nên suy rộng thành “mọi 2xx cacheable” hoặc “chỉ 200 mới cacheable”.

| Response | Ý nghĩa cache quan trọng |
| --- | --- |
| `200 OK` | Thường có thể cache nếu request và directives cho phép |
| `203 Non-Authoritative Information` | Có thể cache theo semantics; chú ý nội dung đã bị biến đổi |
| `204 No Content` | Có default cacheability phù hợp, **không có body để tái sử dụng** |
| `206 Partial Content` | Có thể cache theo các quy tắc **range/partial response** riêng, không coi là full body |
| `301/308 Redirect` | Có default cacheability; redirect đích cũng cần security policy |
| `302/307` | Không có cùng default cacheability với 301/308; có thể lưu nếu explicit policy đáp ứng quy tắc |
| `304 Not Modified` | Dùng để cập nhật/validate stored response, không phải representation mới có body |
| `404 Not Found` | Có default cacheability; có nguy cơ **negative caching** sau khi resource mới được tạo |
| `410 Gone` | Có default cacheability; TTL dài có thể giữ trạng thái gone cũ |
| `429 Too Many Requests` | Không mặc nhiên cacheable chỉ vì có `Retry-After` |
| `500/502/503/504` | Không mặc nhiên cacheable; có thể có stale-on-error policy phù hợp từ entry cũ |

### 8.4. 404 cũng có thể gây stale dữ liệu

Giả sử `GET /items/new-product` trả 404 có `max-age=300`. Hai phút sau sản phẩm được tạo, shared cache có thể vẫn phục vụ 404 từ cache cho tới khi hết freshness hoặc có invalidation/revalidation. Điều này gọi là **negative caching**.

Với tài nguyên thường xuyên mới được tạo, cần chọn policy 404 phù hợp (ví dụ TTL ngắn hoặc `no-store` tùy use case) và thiết kế invalidation sau mutation. Không chỉ tối ưu cache 200.

## 9. Không có max-age/Expires: heuristic freshness có thể xuất hiện

Không phải response thiếu `Cache-Control` đều tuyệt đối không cache được. HTTP cho phép **heuristic freshness** trong những điều kiện nhất định, đặc biệt với responses mà status/semantics cho phép cache mặc định và không có explicit freshness.

Một cache có thể tính một thời gian fresh ước lượng từ `Date` và `Last-Modified`; ví dụ chọn một phần nhỏ tuổi tài nguyên như 10%:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Last-Modified: Wed, 02 Dec 2026 03:00:00 GMT
ETag: "catalog-v9"
```

Đây là **một heuristic có thể được cache áp dụng**, không phải thuật toán HTTP bắt buộc mọi cache phải lấy 10% hoặc phải cache entry. Cần xem các giới hạn/`Warning` (nếu dùng theo version) và thông báo freshness theo cache triển khai.

### 9.1. Tại sao không nên dựa vào heuristic cho dữ liệu nghiệp vụ?

- CDN A có heuristic khác proxy B hoặc client C.
- 404 cũ có thể bị negative-cache khi resource mới xuất hiện.
- Tồn kho và giá thường có yêu cầu freshness ngắn, không phù hợp suy từ `Last-Modified`.
- API `/users/me` có thể chứa dữ liệu cá nhân và không nên để heuristic quyết định privacy.

Nếu producer kiểm soát API, hãy đặt explicit `Cache-Control` phù hợp và validator như `ETag`; nếu không muốn lưu, dùng `no-store` thay vì chỉ bỏ mọi freshness header.

### 9.2. Query string không phải công tắc tắt cache

```text
GET /products?category=keyboard
GET /products?category=mouse
```

Query parameters thường thuộc target URI/cache key. Đừng giả định cứ có `?` là response không thể cache. Ngược lại, khi xử lý URL có signed token/PII trong query, dữ liệu nhạy cảm có thể xuất hiện trong cache/logs; nên thiết kế API không đưa secret vào URL và dùng `no-store` cùng data minimization khi cần.

### 9.3. Cache entry không phải bản sao vô hạn

Ngay cả khi response cacheable, cache có thể:

- Không lưu vì resource limit, policy nội bộ hoặc cache disabled.
- Evict sớm vì thiếu dung lượng.
- Chỉ lưu một phần khi streaming/range protocol cho phép.
- Revalidate thường xuyên hơn mức freshness tối đa.
- Không hỗ trợ một extension như `immutable` hoặc `stale-while-revalidate`.

Do vậy **producer không được thiết kế chức năng đúng đắn dựa trên giả định cache chắc chắn có mặt**. Bản chất cache là optimization với semantics đã xác định.

## 10. Authorization, Cookie và dữ liệu cá nhân

Đây là phần quan trọng nhất khi triển khai shared cache cho outbound API integrations.

### 10.1. Request mang Authorization

Theo HTTP caching, **shared cache** không được sử dụng một stored response cho request mang `Authorization` trừ khi response chứa directive cho phép theo quy tắc chuẩn, như `public`, `s-maxage` hoặc `must-revalidate` trong những trường hợp tương ứng.

Điều này không có nghĩa: “thêm `public` vào response có bearer token thì đã an toàn”. Ngược lại, nếu API trả dữ liệu khác nhau theo principal, `public` có thể khiến shared cache được phép lưu/dùng response theo cách rất nguy hiểm nếu cache key và policy không cô lập identity.

Ví dụ rủi ro:

```http
GET /v1/account/summary HTTP/1.1
Authorization: Bearer <token-of-user-A>

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"accountId":"A","balance":12345}
```

Nếu shared cache trả representation của A cho B, đây là incident privacy/security nghiêm trọng. Với API cá nhân hoặc tài chính, default an toàn thường là:

```http
Cache-Control: private, no-store
```

Directive cụ thể phụ thuộc threat model và yêu cầu nghiệp vụ: `private` cấm shared cache nhưng private cache vẫn có thể lưu; `no-store` là lựa chọn khi **không muốn cache giữ response**. Không dùng `Vary: Authorization` để tự hợp thức hóa dữ liệu nhạy cảm trong CDN shared cache nếu không có thiết kế authorization/cache isolation được kiểm chứng.

### 10.2. Cookie không tự làm response uncacheable

HTTP không nói cứ có `Cookie` hoặc `Set-Cookie` thì mọi cache phải bỏ qua response. Một proxy/CDN có thể lưu nội dung nếu các điều kiện khác cho phép. Vì vậy:

- Response cá nhân có cookie/session phải phát explicit policy phù hợp (`private`/`no-store`).
- Không dùng shared cache key chỉ theo path khi nội dung thay đổi theo session.
- Không tự gắn `public` để “sửa cache miss” của endpoint có cookie.
- Kiểm tra caching behavior cụ thể của CDN/gateway; nhiều vendor áp policy riêng với Set-Cookie.
- Không cache phản hồi chứa access token, session secret hoặc refresh token trong shared cache.

### 10.3. Cookie jar khác HTTP response cache

Cookie jar lưu thông tin `Set-Cookie` và tự gửi `Cookie` cho requests phù hợp domain/path/security attributes. HTTP response cache lưu **representation** và có cơ chế freshness/revalidation.

| Thành phần | Lưu gì? | Dùng để làm gì? |
| --- | --- | --- |
| CookieHandler/CookieManager | Cookies/session state | Gửi cookies theo scope trong requests sau |
| HTTP response cache | Response body + cache metadata | Tái sử dụng representation hoặc revalidate |
| Access-token cache | Token/expiry/scope/audience | Tránh gọi IdP quá thường xuyên |
| Domain data cache | DTO/bảng dữ liệu | Giảm calls/DB theo application policy |

Một `CookieManager` trên JDK HttpClient **không tự bật HTTP response caching**; ngược lại, cache thư viện HTTP không mặc nhiên quản lý login session.

### 10.4. Tenant isolation trong service-to-service HTTP

Giả sử OrderService dùng một shared HTTP client gọi:

```http
GET /v1/stock?sku=P-42
Authorization: Bearer <service-token>
X-Tenant-ID: tenant-A
```

Và tenant B gọi cùng URL với `X-Tenant-ID: tenant-B`. Nếu server trả stock theo tenant mà cache key bỏ `X-Tenant-ID`, B có thể nhận dữ liệu A. Một response có `Vary: X-Tenant-ID` có thể giúp selection đúng hơn trong HTTP cache, nhưng:

- Header tenant phải được xác thực, không tin tùy ý từ caller.
- Cache phải thực sự honor Vary và không key normalization sai.
- Shared cache có thể vẫn không phù hợp với dữ liệu nhạy cảm.
- Authorization/quyền truy cập phải được kiểm tra ở upstream, không giao cho cache.

**Lựa chọn thực tế:** các endpoint tenant/user-specific thường dùng `private`/`no-store` hoặc cache ứng dụng phân vùng rõ ràng theo identity, tenant, scopes, resource và invalidation có kiểm soát.

### 10.5. Phản mẫu `defaultHeader("Authorization", ...)` và cache dùng chung

Một HTTP client có default bearer token toàn cục được reuse cho nhiều downstream vừa có nguy cơ leak token vừa gây sai cache partition:

```java
// Phản mẫu: token rộng, cache không partition, dùng cho nhiều origins.
RestClient shared = RestClient.builder()
        .defaultHeader("Authorization", "Bearer shared-admin-token")
        .build();
```

Nên dùng typed clients/gateways theo service và audience; response cache của mỗi service (nếu cần) phải có namespace và permission boundaries phù hợp.

## 11. Vary: nhiều representation của cùng URL

Origin có thể trả nội dung khác nhau cho cùng target URI tùy request headers:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
ETag: "p42-vi-gzip-v2"
```

Nếu lần sau caller gửi `Accept-Language: en`, cache không được tùy tiện tái sử dụng representation tiếng Việt. Header `Vary` cho biết những request fields nào ảnh hưởng selection.

### 11.1. Cùng URL, nhiều variants

| URI | Accept-Language | Accept-Encoding | Representation |
| --- | --- | --- | --- |
| `/items/P-42` | vi | gzip | JSON tiếng Việt, compressed |
| `/items/P-42` | en | gzip | JSON tiếng Anh, compressed |
| `/items/P-42` | vi | identity | JSON tiếng Việt, không compressed |

Cache phải tính request header values đúng theo semantics tương đương được HTTP cho phép. Một application cache tự viết thường **không tự honor Vary** nếu chỉ key theo URI.

### 11.2. `Vary: *`

```http
Vary: *
```

Ý nghĩa: cache không thể dùng một incoming request thông thường để xác định stored response phù hợp theo quy tắc Vary. Không dùng `Vary: *` như một thay thế cho `Cache-Control: no-store` nếu chính sách là **không lưu**.

### 11.3. `Vary: Authorization` không phải phép màu bảo mật

Đặt `Vary: Authorization` có thể khiến cache phân biệt các request có giá trị header khác nhau, nhưng:

- Shared cache vẫn chịu quy tắc riêng cho `Authorization`.
- Một bearer token bị log vào cache key/metrics có thể là lỗ hổng.
- Token refresh khiến key thay đổi, dù cùng principal.
- Scope/tenant khác nhau có thể không biểu diễn đúng bằng một header.
- Một vendor cache có thể được cấu hình bỏ qua `Vary` hoặc `Authorization`.

Với dữ liệu cá nhân, **chính sách không shared-cache** hoặc phân vùng cache theo identity tại tầng ứng dụng có audit thường đơn giản, an toàn và đáng tin hơn.

### 11.4. Vary và CORS/Origin

Nếu response khác nhau theo `Origin` do CORS, `Vary: Origin` có thể cần thiết khi cache có thể chia sẻ response giữa nhiều origins. Tuy nhiên, CORS policy cho browser không tương đương authorization cho server-to-server client. Không dùng CORS headers làm cơ chế phân quyền HTTP API ở server.

### 11.5. Vary và invalidation

Nếu một resource đổi, không chỉ variant tiếng Việt cần cập nhật. Có thể cần invalidate tất cả variants (vi/en, gzip/identity, tenant segmentation) theo origin policy. Nếu không, có thể thấy một số client nhận dữ liệu mới, số khác vẫn dùng dữ liệu cũ.

## 12. ETag và Last-Modified: xác thực một bản đã lưu

`Cache-Control` xác định khi nào có thể dùng/revalidate; **validators** giúp hỏi origin representation có thay đổi không mà không tải lại body.

### 12.1. Strong và weak ETag

```http
ETag: "catalog-p42-v8"
```

ETag mạnh là opaque validator cho representation cụ thể; ví dụ ở trên không bắt buộc phải là hash thực. Weak ETag:

```http
ETag: W/"catalog-p42-semantic-v8"
```

Weak validator phù hợp những trường hợp tương đương ngữ nghĩa nhưng không nhất thiết byte-for-byte identical. **Không tự suy ETag luôn là SHA-256 của JSON** hoặc file. Server có thể thay representation encoding, serializer, versioning scheme và validator.

### 12.2. Conditional GET với If-None-Match

Lần đầu:

```http
GET /v1/catalog/items/P-42 HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=30
ETag: "p42-v8"
Content-Type: application/json

{"sku":"P-42","price":120}
```

Khi cần revalidate:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
If-None-Match: "p42-v8"
```

Nếu representation chưa đổi:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 11 Dec 2026 03:03:00 GMT
ETag: "p42-v8"
Cache-Control: public, max-age=30
```

Không có representation body mới. Cache update metadata theo `304` và tái sử dụng body đã lưu để đáp ứng caller theo policy. Nếu đã đổi, origin trả `200` với representation và validator mới.

### 12.3. Conditional GET với If-Modified-Since

Nếu không có ETag nhưng có Last-Modified:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
If-Modified-Since: Wed, 09 Dec 2026 05:00:00 GMT
```

Server có thể trả 304 khi representation không được sửa sau thời điểm nêu ra. Timestamp có độ phân giải hạn chế, có thể không phát hiện thay đổi nhiều lần trong một giây; khi có ETag phù hợp, thường ưu tiên dùng `If-None-Match` cho conditional GET.

### 12.4. Nếu gửi cả hai conditional headers

```http
If-None-Match: "p42-v8"
If-Modified-Since: Wed, 09 Dec 2026 05:00:00 GMT
```

Trong điều kiện thích hợp, `If-None-Match` được ưu tiên hơn `If-Modified-Since` theo HTTP semantics. Client không nên cộng hai kết quả kiểm tra rồi tự suy response changed/not changed; origin là bên đánh giá preconditions.

### 12.5. `If-None-Match: *` không giống ETag equality trên GET thông thường

`If-None-Match: *` dùng để chỉ điều kiện về việc representation hiện có của target resource, có ứng dụng trong một số thao tác tạo tài nguyên có điều kiện. Đừng dùng ký tự `*` làm “ETag wildcard” để luôn nhận 304 hoặc để bypass check. Semantics phụ thuộc method và state của resource.

### 12.6. ETag và optimistic concurrency là hai use case khác nhau

- `If-None-Match` trên GET thường kiểm tra **cached representation có còn dùng được không**.
- `If-Match` trên PUT/PATCH thường dùng **precondition để tránh ghi đè** version đã thay đổi.

Hai cơ chế có liên quan validators nhưng mục tiêu khác: một cái tối ưu đọc, một cái bảo vệ write concurrency. Không đổi `If-None-Match` thành `If-Match` tùy tiện.

## 13. 304 Not Modified: nhận metadata, dùng body cũ

### 13.1. 304 không phải empty JSON

`304 Not Modified` là response cho conditional request, **không mang representation content body của 200**. Code:

```java
// Phản mẫu: coi 304 là một DTO rỗng và ghi đè cache.
if (response.statusCode() == 304) {
    cache.put(key, "");
}
```

...sẽ phá cached representation. Đúng hơn:

1. Xác định stored response mà conditional request đang validate.
2. Giữ nguyên **stored body**.
3. Dùng các fields thích hợp của 304 để **cập nhật metadata** entry được nhận diện đúng.
4. Cập nhật freshness/age theo quy tắc cache và tiếp tục phục vụ response từ stored representation.

### 13.2. 304 có thể cập nhật cache directives

Một origin có thể đổi TTL mà không đổi representation:

```http
GET /items/P-42
If-None-Match: "v12"

HTTP/1.1 304 Not Modified
ETag: "v12"
Cache-Control: public, max-age=120
Date: Fri, 11 Dec 2026 03:04:00 GMT
```

Nếu stored response trước đó có `max-age=30`, cache chuẩn có thể cập nhật metadata theo response 304 tương ứng; không giữ cứng `max-age=30` trong ứng dụng tùy biến mà bỏ qua policy mới từ origin.

### 13.3. 304 không có stored body thì sao?

Nếu client gửi `If-None-Match` nhưng **không giữ representation phù hợp**, 304 không cho phép dựng lại body. Điều này có thể xảy ra khi:

- Cache bị evict giữa việc tạo conditional request và xử lý 304.
- Conditional validator thuộc principal/tenant khác.
- Application restart làm mất body nhưng vẫn giữ ETag.
- Sai `Vary` variant.

Ứng dụng phải **không trả body rỗng và nói thành công**. Theo policy, thực hiện GET vô điều kiện trong remaining deadline hoặc trả lỗi phù hợp; không lặp vô hạn 304.

### 13.4. Race giữa 200 và 304

Hai requests đồng thời revalidate cùng key:

```text
T0: cache chứa body v1, ETag "v1"
T1: revalidation A gửi If-None-Match "v1"
T2: request B nhận 200 body v2, cập nhật cache
T3: revalidation A nhận 304 cho "v1" (theo trạng thái quan sát trước)
```

Nếu A ghi metadata v1 lên entry v2 mà không kiểm tra **ETag/version và generation**, cache có thể trở nên sai. Một cache thực cần atomic update/CAS hoặc single-flight theo key, và kiểm tra validator nhận về phù hợp entry đang validate.

### 13.5. 304, 412 và 428 không hoán đổi nhau

| Status | Ý nghĩa chính |
| --- | --- |
| `304 Not Modified` | Response cho conditional GET/HEAD xác thực representation, không có body |
| `412 Precondition Failed` | Một precondition request không thỏa khi xử lý method tương ứng |
| `428 Precondition Required` | Server yêu cầu client cung cấp precondition thích hợp |

Đừng coi mọi status có liên quan ETag là cache hit; `412` của PUT/PATCH là tín hiệu bảo vệ đồng thời, không thay cho 304 GET.

## 14. Khi stale: phục vụ dữ liệu cũ hay gọi origin?

**Stale** nghĩa `current_age ≥ freshness_lifetime` (nói đơn giản), không có nghĩa data đã sai về nghiệp vụ; nó chỉ không còn đáp ứng freshness promise của cache. Cache có thể:

- Revalidate bằng conditional request.
- Fetch mới nếu không có validator hoặc request yêu cầu.
- Serve stale khi có policy/extension cho phép, đúng giới hạn.
- Trả lỗi nếu không thể thỏa yêu cầu và stale bị cấm.

### 14.1. Các chính sách freshness theo use case

| Resource | Policy ví dụ | Giải thích |
| --- | --- | --- |
| JS/CSS có filename hash | `public, max-age=31536000, immutable` | URL mới khi nội dung đổi |
| Public catalog ít thay đổi | `public, max-age=300`, ETag | Giảm GET, cho revalidation sau TTL |
| Danh mục theo locale | `public, max-age=300` + `Vary: Accept-Language` | Nhiều representations của cùng URI |
| User preferences | `private, max-age=30` hoặc `no-store` tùy độ nhạy | Không chia sẻ qua CDN |
| Personal account statement | `private, no-store` | Tránh lưu dữ liệu nhạy cảm trong HTTP caches |
| Payment response | `no-store` | Không lưu trạng thái/secret nhạy cảm |
| Inventory để đặt hàng | Thường `no-store` hoặc TTL rất ngắn kèm xác nhận server khi commit | Không tin cached stock làm bảo đảm giữ hàng |
| Search suggestion công khai | TTL ngắn + stale extension nếu cho phép | Degraded UX có thể chấp nhận |
| 404 resource đang được tạo | TTL ngắn hoặc `no-store` | Tránh negative-cache gây khó quan sát sản phẩm mới |

Đây chỉ là **gợi ý thiết kế**, không phải quy tắc bắt buộc cho mọi đối tác. Server/provider contract và yêu cầu business consistency mới quyết định liệu dữ liệu có được cache/stale không.

### 14.2. `stale-if-error` không thay circuit breaker

Khi upstream 503, một cache hỗ trợ `stale-if-error` có thể dùng stored body cũ trong một khoảng cho phép. Nhưng:

- Chỉ nếu response cũ được lưu hợp lệ.
- Không được vượt policy/các directive cấm stale.
- Không làm status của origin thực sự trở thành 200 ở metrics origin.
- Có thể trả dữ liệu lỗi thời cho inventory hoặc price, gây sai business decisions.
- Cần metric degraded/stale riêng.

Circuit breaker bảo vệ caller trước upstream đang hỏng; cache stale giúp giảm tác động nhưng **không sửa dữ liệu và không xác nhận side effects**. Nếu cache trả stale cho inventory read, bước đặt hàng vẫn phải xác nhận tồn kho ở server.

### 14.3. `stale-while-revalidate` và cache stampede

Khi entry hết fresh, 1.000 concurrent calls cùng revalidate có thể đánh sập origin. Các cache hỗ trợ có thể dùng:

- `stale-while-revalidate` trong cửa sổ phù hợp.
- Single-flight: một request revalidation cho cùng key, các request khác chờ kết quả hoặc nhận stale theo policy.
- Request coalescing/collapsed forwarding của CDN.
- Jitter TTL ở application cache (không vi phạm HTTP directives).
- Rate/bulkhead/timeout cho revalidation.

Không thiết kế infinite stale fallback hoặc thả 1.000 background revalidations cho cùng key.

### 14.4. Invalidation sau write

Một API mutation làm thay đổi product:

```text
PUT /v1/catalog/items/P-42  -> 200
GET /v1/catalog/items/P-42  -> trước đây được cache 300s
```

HTTP cache có quy tắc invalidation đối với unsafe methods và URIs liên quan, nhưng ứng dụng vẫn cần kiểm tra:

- Request PUT có đi qua **cùng cache** không? Nếu đi đường khác, cache có biết mutation không?
- CDN có API purge/invalidate không?
- Các representations theo `Vary`, locale hoặc endpoints aggregate có cùng resource dependency không?
- Độ nhất quán sau write có cần read-your-writes không?

Không dựa vào TTL dài của một cache độc lập nếu nghiệp vụ yêu cầu thấy thay đổi ngay. Có thể cần event-based invalidation, versioned URLs, explicit revalidation hoặc không cache dữ liệu đó.

## 15. Các trường hợp đặc biệt: HEAD, POST, Range, redirect và lỗi

### 15.1. HEAD và cached GET metadata

HEAD thường giống GET về response headers liên quan representation nhưng **không có message body**. Một cache có thể dùng HEAD để cập nhật metadata của stored GET response trong những điều kiện nhất định; không nên coi HEAD response là body JSON rỗng để ghi đè dữ liệu GET đã lưu.

```http
HEAD /v1/catalog/items/P-42 HTTP/1.1

HTTP/1.1 200 OK
ETag: "v22"
Cache-Control: public, max-age=60
Content-Type: application/json
```

Nếu HEAD trả ETag khác stored GET, cache phải xử lý invalidation/update theo HTTP caching semantics; không tự ghép metadata v22 với body v21.

### 15.2. POST không phải “GET có body”

HTTP cho phép caching POST responses trong một số điều kiện rõ ràng, ví dụ **explicit freshness** và `Content-Location` phù hợp target URI theo semantics liên quan, nhưng không nên giả định bất kỳ shared proxy nào cũng hỗ trợ replay POST. Rất nhiều cache thực tế tập trung GET/HEAD.

Đặc biệt:

- Không tự cache response tạo payment/order.
- Không suy `POST + Cache-Control: max-age=60` đủ để response có thể được tái sử dụng như GET ở mọi cache.
- Nếu provider muốn expose kết quả computation có thể cache, xem thiết kế GET resource mới với stable URI và explicit cache policy.
- HTTP POST có side effects và retry/idempotency semantics riêng, không được suy từ cacheability của GET.

### 15.3. HTTP 206 Partial Content và Range requests

`GET` có `Range` thường yêu cầu một phần representation:

```http
GET /videos/tutorial.mp4 HTTP/1.1
Range: bytes=0-999

HTTP/1.1 206 Partial Content
Content-Range: bytes 0-999/100000
ETag: "file-v3"
```

Một cache hỗ trợ range có thể lưu/ghép partial responses theo các quy tắc của HTTP caching, có kiểm tra validators và completeness. **Không lấy 1.000 bytes của 206 và cho rằng đã có full 100.000 bytes** chỉ vì URI/ETag trùng.

Khi tải file có resume, `Range`/`If-Range` là cơ chế đọc partial representation; nó **khác** resumable upload của POST/PATCH, và có rủi ro nếu file thay đổi giữa các ranges.

### 15.4. Cache redirect có thể tạo routing cũ

Response `301` hoặc `308` có khả năng được lưu mặc định theo HTTP semantics trong điều kiện thích hợp. Nếu upstream thay endpoint và cache vẫn giữ redirect cũ, client có thể bị dẫn tới URL đã lỗi thời.

Với HTTP client tích hợp dịch vụ:

- Không tự follow redirect tới origin chưa phê duyệt.
- Không forward Bearer token sang host khác.
- Kiểm tra ảnh hưởng của redirect caching đến cache key, authentication và URI allowlist.
- Test redirect 301/302/307/308 sau khi upgrade HTTP client hoặc proxy.
- Đừng dùng redirect cache để thay thế service discovery/egress policy.

### 15.5. `Retry-After` không phải cache TTL

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

`Retry-After` hướng dẫn caller chờ trước request tiếp theo theo semantics của response; nó không tự tương đương `Cache-Control: max-age=30`. Không cache 429 chỉ vì có Retry-After hoặc dùng `Age` để tính retry backoff. Retry và caching là hai chính sách liên quan nhưng khác trách nhiệm.

## 16. Có HTTP client ≠ có HTTP response cache tự động

### 16.1. JDK HttpClient

JDK `java.net.http.HttpClient` cung cấp connection pooling theo runtime, HTTP/1.1/HTTP/2, TLS, redirect, CookieHandler và request body handling. Nó **không cung cấp một general-purpose HTTP response cache tự động** để tự xử lý `Cache-Control`, `Vary`, `304` và freshness cho mọi GET chỉ vì bạn gọi:

```java
HttpClient client = HttpClient.newHttpClient();
client.send(request, HttpResponse.BodyHandlers.ofString());
```

Nếu cần caching, lựa chọn:

- Đặt cache HTTP đúng chuẩn ở forward proxy/CDN được kiểm soát.
- Dùng một HTTP caching implementation phù hợp đã được kiểm thử.
- Hoặc viết **application cache** có hợp đồng business riêng; nhưng khi đó phải chủ động xử lý cache key, freshness, validators và security.

Không nói “JDK luôn gửi request tới origin”: request có thể được proxy/CDN trả từ cache dù JDK không có local cache.

### 16.2. Spring RestClient/RestTemplate

Spring `RestClient` là API HTTP client đồng bộ. Caching không tự bật chỉ vì dùng `RestClient.builder()`, và hành vi cụ thể phụ thuộc `ClientHttpRequestFactory` cùng transport đi kèm. Một `ClientHttpRequestInterceptor` có thể implement cache logic nhưng phải được thiết kế như một cache thực, không chỉ lưu String theo URL.

### 16.3. Spring WebClient

`WebClient` là reactive HTTP client; có Reactor Netty connection pool, nhưng connection reuse **không phải response reuse**. Gọi `Mono.cache()` cũng **không phải HTTP cache chuẩn**: nó cache tín hiệu publisher theo semantics Reactor, không tự xử lý `Cache-Control`, `Age`, `Vary`, `Authorization` hoặc 304 metadata.

```java
// Đây là Reactor signal caching, KHÔNG phải RFC 9111 HTTP cache.
Mono<ProductDto> cachedPublisher =
        webClient.get()
                .uri("/v1/catalog/items/P-42")
                .retrieve()
                .bodyToMono(ProductDto.class)
                .cache(Duration.ofSeconds(60));
```

Nếu publisher này được chia sẻ giữa các principals/tenants, dữ liệu có thể bị reuse sai scope. `Mono.cache` còn có semantics riêng cho success/error/empty tín hiệu; không thể suy nó tương đương `Cache-Control` của origin.

### 16.4. CookieStore và connection pool không phải cache body

| Thành phần | Giữ gì? |
| --- | --- |
| HTTP connection pool | Socket/kết nối để tái sử dụng, không phải JSON response body |
| JDK `CookieManager` | Cookie/session state, không tự lưu GET response |
| Reactor Netty pool | HTTP connections, không tự lưu representation |
| Spring Cache abstraction | Application values theo key ứng dụng |
| HTTP cache implementation | Response/metadata/freshness/revalidation/Vary/authorization rules |

Trước khi triển khai, cần nói rõ **tầng nào chịu trách nhiệm caching**. Nếu cả CDN, gateway và app cùng có cache không phối hợp, khó xác định tại sao data cũ còn được trả.

## 17. JDK HttpClient: conditional GET minh họa, không giả vờ có full cache engine

Một client có thể tối ưu bandwidth bằng cách giữ **một representation đã xác nhận** và gửi validator trong GET tiếp theo. Đây là bước thực hành quan trọng, nhưng code bên dưới **không triển khai đầy đủ RFC 9111 cache** (chưa quản lý Age, Vary variants, Authorization partition, eviction, 206, concurrent writes).

### 17.1. DTO lưu body và validator

```java
public record StoredCatalogItem(
        String json,
        String etag,
        String lastModified,
        String cacheControl) {}
```

Một implementation production sẽ cần thêm key, tenant/principal scope nếu có, `Vary` data, `Date`, `Age`, request/response times, generation và những metadata khác. Trong ví dụ này, object chỉ dùng cho **một fixed public resource**.

### 17.2. Gửi If-None-Match và phân biệt 200/304

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ConditionalCatalogClient {
    private final HttpClient http;
    private final URI uri;

    public ConditionalCatalogClient(HttpClient http, URI uri) {
        this.http = http;
        this.uri = uri; // URI lấy từ approved configuration.
    }

    public StoredCatalogItem revalidate(StoredCatalogItem previous)
            throws IOException, InterruptedException {
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET();

        if (previous != null
                && previous.etag() != null) {
            builder.header("If-None-Match", previous.etag());
        } else if (previous != null
                && previous.lastModified() != null) {
            builder.header(
                    "If-Modified-Since",
                    previous.lastModified());
        }

        HttpResponse<String> response = http.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 304) {
            if (previous == null) {
                throw new IllegalStateException(
                        "304 without a stored representation");
            }
            // Giữ body cũ; cập nhật validator/cache metadata có mặt.
            return new StoredCatalogItem(
                    previous.json(),
                    response.headers().firstValue("ETag")
                            .orElse(previous.etag()),
                    response.headers().firstValue("Last-Modified")
                            .orElse(previous.lastModified()),
                    response.headers().firstValue("Cache-Control")
                            .orElse(previous.cacheControl()));
        }

        if (response.statusCode() == 200) {
            return new StoredCatalogItem(
                    response.body(),
                    response.headers().firstValue("ETag")
                            .orElse(null),
                    response.headers().firstValue("Last-Modified")
                            .orElse(null),
                    response.headers().firstValue("Cache-Control")
                            .orElse(null));
        }

        throw new IOException(
                "Unexpected catalog status: "
                + response.statusCode());
    }
}
```

### 17.3. Giải thích những gì code làm và không làm

Code làm:

- Gửi `GET` tới URI đã được cấu hình.
- Nếu có ETag, gửi `If-None-Match`; nếu không có nhưng có Last-Modified, gửi `If-Modified-Since`.
- Nhận 200 thì tạo representation mới.
- Nhận 304 thì **giữ body cũ** và cập nhật một số metadata được trả về.
- Không lưu body từ 304 dưới dạng chuỗi rỗng.

Code **không** làm:

- Xác định cacheability hoặc freshness bằng `Cache-Control`/`Date`/`Age`/`Expires`.
- Xử lý `no-store`: **không lưu object này trong hệ thống thực nếu response có no-store**.
- Xử lý `Vary` hoặc partition theo tenant/Authorization.
- Merge toàn bộ metadata 304 theo HTTP caching algorithm.
- Đồng bộ concurrent updates từ nhiều revalidations.
- Xử lý 404/429/503, retry, redirect, size limits và trust policy.

**Do đó đây là ví dụ conditional HTTP request, không phải một implementation cache RFC 9111 có thể dùng trực tiếp trong production.**

### 17.4. Kết hợp với cache implementation thực

Một full HTTP cache phù hợp cần giữ:

```text
primaryKey:
  target URI + method
varySelection:
  selected request headers + values
securityScope:
  private/shared + principal/tenant/audience policy
storedResponse:
  status + headers + body bytes/representation
validators:
  ETag + Last-Modified
timing:
  Date + Age + requestTime + responseTime + residentTime
state:
  generation + invalidation + freshness + concurrency control
```

Tự xây đúng đầy đủ các trường hợp này có chi phí cao hơn nhiều một `Map<String, String>`. Nếu chỉ cần cache business DTO, hãy định nghĩa **domain cache contract** riêng, tránh gọi nó là HTTP cache đúng RFC khi chưa đáp ứng các semantics.

## 18. Spring RestClient: kiểm tra status và ETag ở client đồng bộ

Spring `RestClient` có thể gửi request headers và nhận status/headers qua `ResponseEntity`. Ví dụ **không có local caching tự động**:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class RestCatalogGateway {
    private final RestClient rest;

    public RestCatalogGateway(RestClient rest) {
        this.rest = rest;
    }

    public ResponseEntity<String> conditionalRead(
            String sku, String previousEtag) {
        return rest.get()
                .uri("/v1/catalog/items/{sku}", sku)
                .headers(headers -> {
                    headers.setAccept(
                            java.util.List.of(
                                    org.springframework.http.MediaType
                                            .APPLICATION_JSON));
                    if (previousEtag != null) {
                        headers.set(
                                HttpHeaders.IF_NONE_MATCH,
                                previousEtag);
                    }
                })
                .retrieve()
                .toEntity(String.class);
    }
}
```

Caller xử lý:

```java
ResponseEntity<String> response =
        gateway.conditionalRead("P-42", oldEtag);

if (response.getStatusCode().value() == 304) {
    // Dùng cached body phù hợp, KHÔNG ghi body=null thành representation.
    // Revalidation metadata cần merge theo cache policy.
} else if (response.getStatusCode().value() == 200) {
    // Có body mới; đánh giá Cache-Control/Vary/scope trước khi store.
} else {
    // 4xx/5xx thường đi qua RestClient exception handling mặc định.
}
```

`RestClient.retrieve()` mặc định có error handling với HTTP 4xx/5xx; 304 không thuộc 4xx/5xx, nhưng mọi behavior cụ thể phải được xác minh theo version/request factory. `toEntity(String.class)` giúp phân biệt status và đọc headers hơn là chỉ gọi `body(String.class)`.

### 18.1. Nếu API cá nhân trả no-store

Ứng dụng không nên đưa response vào application HTTP cache chỉ vì đã nhận `200`. Trước khi dùng một generic caching interceptor, kiểm tra:

```http
Cache-Control: private, no-store
```

Khi `no-store` xuất hiện, **không lưu response trong HTTP cache**. Nếu ứng dụng nghiệp vụ chủ động lưu dữ liệu vào database theo mục đích khác, đó là data retention/access-control riêng, không được giả định `Cache-Control` tự quản lý.

### 18.2. Không thêm Cache-Control request để sửa origin policy

```java
rest.get()
    .uri("/v1/catalog/items/P-42")
    .header(HttpHeaders.CACHE_CONTROL, "no-cache");
```

Header này là **request directive**, có thể khiến intermediary phải revalidate; nó không bắt origin đổi `Cache-Control` của response thành `no-cache`, không làm client tự có body cache, và không thay service-side access control.

## 19. Spring WebClient: reactive conditional GET mà không block event-loop

Khi cần phân biệt response 304 không có body và 200 có JSON, `exchangeToMono` có thể biểu đạt rõ status-driven flow:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

sealed interface ConditionalCatalogResult
        permits CatalogUnchanged, CatalogModified {}

record CatalogUnchanged(
        String etag, String cacheControl)
        implements ConditionalCatalogResult {}

record CatalogModified(
        String body, String etag, String cacheControl)
        implements ConditionalCatalogResult {}

public final class ReactiveCatalogGateway {
    private final WebClient client;

    public ReactiveCatalogGateway(WebClient client) {
        this.client = client;
    }

    public Mono<ConditionalCatalogResult> revalidate(
            String sku, String previousEtag) {
        return client.get()
                .uri("/v1/catalog/items/{sku}", sku)
                .headers(headers -> {
                    if (previousEtag != null) {
                        headers.set(
                                HttpHeaders.IF_NONE_MATCH,
                                previousEtag);
                    }
                })
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    HttpHeaders h = response.headers().asHttpHeaders();
                    String etag = h.getETag();
                    String policy = h.getFirst(
                            HttpHeaders.CACHE_CONTROL);

                    if (status == 304) {
                        return Mono.just(
                                new CatalogUnchanged(etag, policy));
                    }
                    if (status == 200) {
                        return response.bodyToMono(String.class)
                                .<ConditionalCatalogResult>map(
                                        body -> new CatalogModified(
                                                body, etag, policy));
                    }
                    return response.createException()
                            .flatMap(Mono::error);
                });
    }
}
```

**Giải thích:**

- `exchangeToMono` cho phép phân nhánh status trước khi cố decode body.
- `304` trả một signal thể hiện **unchanged** để lớp cache giữ body cũ và xử lý metadata.
- `200` decode body mới; empty body bất ngờ cần được kiểm tra theo API contract.
- Các status khác được chuyển thành error signal của WebClient.
- Không dùng `block()` trong WebFlux event-loop.
- `exchangeToMono` quản lý body chưa consume theo semantics WebClient sau khi publisher hoàn tất; với APIs cấp thấp hơn hoặc streaming body tùy chỉnh, vẫn phải kiểm tra release/discard.

### 19.1. Không tự `subscribe()` để “làm mới cache”

Phản mẫu:

```java
Mono<ConditionalCatalogResult> pending =
        gateway.revalidate("P-42", previousEtag);

pending.subscribe();    // Fire-and-forget không rõ ownership.
return pending;         // Framework subscribe thêm lần nữa.
```

Hai subscriptions của một cold Mono thường tạo **hai HTTP GET**. Cần một lifecycle/owner rõ ràng cho revalidation, có single-flight theo cache key nếu nhiều requests chờ cùng entry.

### 19.2. `Mono.cache(Duration)` không honor HTTP directives

```java
Mono<ProductDto> product =
        sourceMono.cache(Duration.ofMinutes(5));
```

Đây là tín hiệu được Reactor giữ và phát lại, không phải metadata cache theo `Age`/`Date`/`max-age` hay phân vùng theo `Vary`. Nếu source trả 401/500/error, caching signal còn có semantics riêng; cần tránh cache lỗi ngoài ý muốn và phải tách theo caller identity.

### 19.3. Deadline và revalidation

Revalidation không nên giữ toàn inbound request vô hạn. Cần:

- Connect/response timeout cho WebClient connector.
- Deadline tổng bao gồm auth token, network, revalidation và decode.
- Retry chỉ cho transient transport/HTTP failures với idempotent GET, jitter và retry budget.
- Không retry `CallNotPermittedException`/`BulkheadFullException` mù.
- Khi deadline hết, cancel HTTP subscription và phản ánh outcome/fallback theo business policy.
- Không return stale tài khoản/cá nhân chỉ vì origin lỗi nếu caching policy cấm.

## 20. OkHttp và Apache HttpClient 5: cache là một thành phần riêng

### 20.1. OkHttp Cache (minh họa)

Khi dùng OkHttp, một disk cache có thể được cấu hình cho client:

```java
import java.io.File;
import java.io.IOException;
import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

File directory = new File("/var/app/cache/http-public");
Cache cache = new Cache(directory, 20L * 1024 * 1024);

OkHttpClient http = new OkHttpClient.Builder()
        .cache(cache)
        .build();

Request request = new Request.Builder()
        .url("https://catalog.partner.example/v1/public/items/P-42")
        .get()
        .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    String json = response.body() == null
            ? ""
            : response.body().string();
    // Cache dùng response HTTP headers; không bỏ qua privacy/scope.
}
```

Lưu ý:

- `Cache` phải được quản lý lifecycle và disk directory có permissions riêng; không dùng cùng directory cho nhiều cache instances/processes không được thư viện hỗ trợ.
- Với dữ liệu riêng tư, không đặt response vào cache dùng chung nhiều principals/tenants.
- Không tự coi việc có disk cache là đã support mọi extension hoặc stale policy.
- `Response.cacheResponse()` và `networkResponse()` trong OkHttp có thể giúp phân biệt cache/network contributions; 304 revalidation có thể dùng cả cached representation và network validation.
- Luôn đóng response body để connection được giải phóng.
- Chọn thư viện/version theo BOM và security patch policy.

Nếu không cần HTTP caching của client, không tạo `Cache` chỉ để “thử hiệu năng”, vì lưu dữ liệu trên disk mở thêm rủi ro privacy và vòng đời xóa dữ liệu.

### 20.2. Apache HttpClient 5

Apache HttpClient 5 có thể được sử dụng như HTTP transport với pooling/TLS/redirect. **HTTP response caching thường cần caching module/layer riêng**; dùng `CloseableHttpClient` thường không đồng nghĩa mọi GET được cache tự động. Nếu chọn caching implementation, cần kiểm tra:

- Module/version tương thích với HC5 core và request factory.
- Cache key/Vary/Authorization handling.
- Disk/memory storage, eviction, max object size.
- Age/Date/Expires/max-age/s-maxage, 304 merge và heuristic policy.
- Invalidation cho unsafe methods.
- Security và egress boundary.

Một connection pool có 100 keep-alive connections **không thay** response cache; nó tái sử dụng sockets nhưng không tái sử dụng JSON bodies.

## 21. Quan sát HTTP caching tại client, proxy và origin

### 21.1. Không đo mỗi “response 200”

Một caller có thể thấy HTTP 200 trong cả ba tình huống:

1. Origin thật sự trả HTTP 200, client nhận body qua mạng.
2. Shared cache phục vụ một stored 200 còn fresh, không gọi origin.
3. Shared cache revalidate với origin (origin trả 304) rồi phục vụ stored 200 cho caller.

Nếu chỉ đo status trên client, cả ba đều là thành công nhưng latency, upstream load, cache hit và freshness khác nhau.

### 21.2. Các metrics hữu ích

| Metric/event | Ý nghĩa |
| --- | --- |
| `logical_requests_total` | Số operations ở ứng dụng |
| `http_attempts_total` | Số HTTP attempts tại connector |
| `cache_hit_total` | Số response lấy hoàn toàn từ cache |
| `cache_miss_total` | Không có stored entry phù hợp |
| `cache_revalidation_total` | Số conditional requests tới upstream |
| `cache_revalidation_304_total` | Origin xác nhận representation không đổi |
| `cache_stale_served_total` | Số stale responses được dùng theo policy |
| `cache_bypass_total` | Requests bị bypass vì policy, auth, no-store hoặc explicit request |
| `cache_eviction_total` | Evicted vì dung lượng/TTL/quy tắc riêng |
| `age_seconds` | Ước lượng tuổi response theo cache đang quan sát |
| `remaining_freshness_seconds` | Freshness còn lại theo lifetime và current age |
| `origin_requests_total` | Số requests thực tới origin, đo từ server hoặc proxy |
| `conditional_status_304_total` | Số 304 nhận thực từ origin |

Tên metrics ở bảng là **gợi ý**, không phải tên meter chuẩn có sẵn trong mọi SDK. Dùng tên thực của Micrometer/CDN/Envoy/OkHttp và giới hạn label cardinality.

### 21.3. Các cache headers để chẩn đoán

- `Age`: ước lượng tuổi response do cache intermediary chuyển tiếp.
- `Date`: mốc reference thời gian.
- `Cache-Control`, `Expires`: freshness policy.
- `ETag`, `Last-Modified`: validators.
- `Vary`: selection theo request header.
- `Cache-Status`: một số cache/gateway triển khai để mô tả cách response được phục vụ, theo chuẩn và vendor support.
- `Via`: một số proxies thêm để mô tả intermediary theo HTTP semantics.
- Header vendor như `X-Cache` có thể hữu ích nhưng **không chuẩn hóa đồng nhất**; không hardcode mọi logic nghiệp vụ theo chuỗi “HIT” của một vendor.

### 21.4. Cache hit không nên thay authentication

Nếu origin kiểm tra quyền khi xử lý GET, nhưng proxy trả cached response **trước khi authz được áp đúng**, caller mới có thể nhận dữ liệu cũ của user khác. Trong tracing cần biết authentication decision được thực hiện ở đâu và cache selection có partition theo security scope không.

### 21.5. Không ghi URL chứa secrets vào metrics/log

Một URL có query parameters `token`, `signature`, `key` hoặc PII sẽ tạo high-cardinality labels và rò dữ liệu nếu lưu nguyên vẹn:

```json
{
  "operation": "catalog.read",
  "cache_layer": "shared-gateway",
  "cache_outcome": "revalidated",
  "http_status_to_caller": 200,
  "origin_validation_status": 304,
  "age_seconds": 15,
  "freshness_lifetime_seconds": 120,
  "target_alias": "catalog-partner",
  "request_id": "redacted-correlation-id"
}
```

Dùng alias service và route templates, không dùng raw Authorization, Cookie, session ID, signed URL, ETag có chứa bí mật hoặc nguyên response body. `ETag` thường opaque; không nên mặc định nó không nhạy cảm trong logs.

### 21.6. Cache hit ratio cao không phải mục tiêu tuyệt đối

Hit ratio cao có thể đến từ TTL quá dài, làm giá/tồn kho sai. Một số dữ liệu phải luôn mới hoặc không được lưu. Theo dõi đồng thời:

- Hit/miss/revalidate/304.
- p95/p99 latency end-to-end.
- Origin load và error rates.
- Business freshness violations và read-your-writes correctness.
- Stale served do outage.
- Security incidents/cross-tenant leakage.

**Hiệu năng chỉ là một chiều của cache design; tính chính xác và tính riêng tư phải được bảo vệ trước.**

## 22. Kiểm thử freshness math mà không cần network

Trước khi test HTTP connector, tách logic tính `current_age` thành một hàm có thể kiểm thử được. Hàm dưới dùng các đại lượng đúng theo phần 7 và chỉ minh họa **đã có dữ liệu thời gian/headers hợp lệ**:

```java
import java.time.Duration;
import java.time.Instant;

public final class CacheAgeMath {
    private CacheAgeMath() {}

    public static long currentAgeSeconds(
            Instant requestTime,
            Instant responseTime,
            Instant dateValue,
            long ageValueSeconds,
            Instant now) {

        long apparentAge = Math.max(0,
                Duration.between(
                        dateValue, responseTime).toSeconds());
        long responseDelay = Math.max(0,
                Duration.between(
                        requestTime, responseTime).toSeconds());
        long correctedAgeValue =
                Math.max(0, ageValueSeconds) + responseDelay;
        long correctedInitialAge =
                Math.max(apparentAge, correctedAgeValue);
        long residentTime = Math.max(0,
                Duration.between(
                        responseTime, now).toSeconds());

        return correctedInitialAge + residentTime;
    }

    public static boolean fresh(
            long currentAgeSeconds,
            long freshnessLifetimeSeconds) {
        return currentAgeSeconds < freshnessLifetimeSeconds;
    }
}
```

Hàm chưa giải quyết parse `Cache-Control`, malformed/duplicate directives, thiếu `Date`, tuổi quá lớn và integer overflow; một cache production cần handling đúng HTTP semantics và giới hạn các giá trị không tin cậy. Mục đích của ví dụ là **kiểm thử công thức**, không phải thay caching library.

### 22.1. JUnit kiểm tra ví dụ Age 51 giây

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class CacheAgeMathTest {
    @Test
    void ageIncludesUpstreamAgeTransitAndResidentTime() {
        Instant date = Instant.parse(
                "2026-12-11T10:00:00Z");
        Instant request = Instant.parse(
                "2026-12-11T10:00:01Z");
        Instant response = Instant.parse(
                "2026-12-11T10:00:02Z");
        Instant now = Instant.parse(
                "2026-12-11T10:00:22Z");

        long currentAge = CacheAgeMath.currentAgeSeconds(
                request, response, date, 30, now);

        assertEquals(51, currentAge);
        assertTrue(CacheAgeMath.fresh(currentAge, 60));
        assertFalse(CacheAgeMath.fresh(currentAge, 30));
    }
}
```

Đây là unit test deterministic, không chờ `Thread.sleep` và không gọi mạng. Nó chứng minh cần cộng `Age` từ upstream, network response delay và resident time đúng công thức đã chọn.

### 22.2. Test precedence s-maxage/max-age/Expires

Thiết kế bộ kiểm thử riêng cho parser/freshness policy:

```text
Headers:
  Date: 10:00 GMT
  Expires: 11:00 GMT
  Cache-Control: public, max-age=600, s-maxage=60
  Age: 45

Expected:
  shared lifetime = 60s
  private lifetime = 600s
  Expires is not selected
  at age 45:
    shared remaining ≈ 15s
    private remaining ≈ 555s
```

Đặc biệt test các trường hợp:

- Không có `Date` hoặc `Expires` sai định dạng.
- `Age` bị thiếu, không hợp lệ hoặc vượt miền số được hỗ trợ.
- `Cache-Control` lặp lại/conflicting directives.
- `no-store` và `private` cùng xuất hiện.
- `no-cache` với `ETag`: có thể store nhưng không reuse trước revalidation.
- `max-age=0` và `must-revalidate`.
- `Expires` quá khứ nhưng `max-age` hợp lệ.

Không thiết kế parser theo `split(",")` đơn giản nếu có quoted field values/extension parameters; dùng implementation đúng HTTP field grammar.

## 23. Kiểm thử JDK HttpClient: 200 → conditional GET → 304

Một test đáng tin nên thực sự chạy HTTP server loopback, kiểm tra **request header và status** chứ không chỉ mock method Java.

### 23.1. JUnit + JDK HttpServer

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class ConditionalCatalogClientHttpTest {
    @Test
    void conditionalGetKeepsOldBodyOn304AndRefreshesOn200()
            throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        AtomicInteger requests = new AtomicInteger();
        AtomicReference<String> currentEtag =
                new AtomicReference<>("\"v1\"");
        AtomicReference<String> currentBody =
                new AtomicReference<>("{\"name\":\"v1\"}");

        server.createContext("/catalog", exchange -> {
            try {
                requests.incrementAndGet();
                String actualValidator =
                        exchange.getRequestHeaders()
                                .getFirst("If-None-Match");

                exchange.getResponseHeaders()
                        .set("ETag", currentEtag.get());
                exchange.getResponseHeaders()
                        .set("Cache-Control",
                                "public, max-age=30");

                if (currentEtag.get().equals(actualValidator)) {
                    exchange.sendResponseHeaders(304, -1);
                } else {
                    byte[] body = currentBody.get()
                            .getBytes(StandardCharsets.UTF_8);
                    exchange.getResponseHeaders().set(
                            "Content-Type", "application/json");
                    exchange.sendResponseHeaders(
                            200, body.length);
                    exchange.getResponseBody().write(body);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/catalog");
            HttpClient http = HttpClient.newBuilder()
                    .followRedirects(
                            HttpClient.Redirect.NEVER)
                    .build();
            ConditionalCatalogClient gateway =
                    new ConditionalCatalogClient(http, uri);

            StoredCatalogItem first =
                    gateway.revalidate(null);
            assertEquals("{\"name\":\"v1\"}", first.json());
            assertEquals("\"v1\"", first.etag());

            StoredCatalogItem unchanged =
                    gateway.revalidate(first);
            assertEquals(first.json(), unchanged.json());
            assertEquals(2, requests.get());

            // Simulate change at origin.
            currentEtag.set("\"v2\"");
            currentBody.set("{\"name\":\"v2\"}");
            StoredCatalogItem changed =
                    gateway.revalidate(unchanged);
            assertEquals("{\"name\":\"v2\"}", changed.json());
            assertEquals("\"v2\"", changed.etag());
            assertEquals(3, requests.get());
        } finally {
            server.stop(0);
        }
    }
}
```

**Điều test chứng minh:** với một resource public, first GET nhận 200/body/ETag; second GET gửi validator, nhận 304 và giữ body; khi origin đổi ETag thì GET tiếp nhận 200/body mới.

**Điều test chưa chứng minh:** automatic HTTP caching, Age/Expires đúng, Vary variants, shared cache security, proxy caching, retention no-store hoặc concurrent revalidation. Nó chỉ test **conditional GET logic** của ví dụ.

### 23.2. Đối chứng không có ETag và Last-Modified

Nếu origin không trả validator, client không có `If-None-Match`/`If-Modified-Since` hữu ích để revalidate. Cache có thể tải lại response mới khi stale. Test:

```text
Origin 200:
  Cache-Control: max-age=0
  (no ETag, no Last-Modified)

Expected:
  - Client cannot create a meaningful conditional validator.
  - On required refresh, fetch a full representation.
  - Do not invent an ETag from local JSON bytes and assume origin understands it.
```

### 23.3. 304 không có stored entry

Nếu app giữ ETag nhưng mất body sau restart, test server trả 304 cho validator:

```text
Client storage:
  etag="v1"
  body=null
Server:
  304 Not Modified

Expected:
  - Do not return body=null as successful JSON.
  - Perform unconditional GET within deadline or report cache-state error.
  - Never loop indefinitely between missing body and 304.
```

## 24. Kiểm thử cache thực: OkHttp + MockWebServer + Vary

Để chứng minh một **cache implementation** thực sự tái sử dụng response mà không gọi origin, có thể dùng OkHttp disk cache trong test cô lập. Ví dụ với OkHttp 4.x, MockWebServer 4.x và JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Path;
import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CacheVaryHttpTest {
    @TempDir Path tempDir;

    @Test
    void reusesViButNotEnRepresentation() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Cache-Control",
                        "public, max-age=60")
                .addHeader("Vary", "Accept-Language")
                .setBody("{\"lang\":\"vi\"}"));
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Cache-Control",
                        "public, max-age=60")
                .addHeader("Vary", "Accept-Language")
                .setBody("{\"lang\":\"en\"}"));
        server.start();

        Cache cache = new Cache(
                tempDir.resolve("http-cache").toFile(),
                5L * 1024 * 1024);
        OkHttpClient client = new OkHttpClient.Builder()
                .cache(cache)
                .build();

        try {
            String url = server.url("/catalog").toString();
            Request vi = new Request.Builder()
                    .url(url)
                    .header("Accept-Language", "vi")
                    .build();
            Request en = new Request.Builder()
                    .url(url)
                    .header("Accept-Language", "en")
                    .build();

            try (Response a = client.newCall(vi).execute()) {
                assertEquals(200, a.code());
                assertEquals("{\"lang\":\"vi\"}",
                        a.body().string());
            }
            try (Response b = client.newCall(vi).execute()) {
                assertEquals(200, b.code());
                assertEquals("{\"lang\":\"vi\"}",
                        b.body().string());
                assertNotNull(b.cacheResponse());
            }
            try (Response c = client.newCall(en).execute()) {
                assertEquals(200, c.code());
                assertEquals("{\"lang\":\"en\"}",
                        c.body().string());
            }

            // Chỉ 2 HTTP requests đi qua mock server.
            assertEquals(2, server.getRequestCount());
        } finally {
            cache.close();
            server.shutdown();
        }
    }
}
```

Trong test này:

- Request vi đầu tiên: network miss, cache có thể lưu response.
- Request vi thứ hai: fresh cache hit; origin **không** nhận HTTP request thứ hai.
- Request en: `Vary: Accept-Language` không khớp stored vi representation, phải đi network.

Không lấy test này để suy toàn bộ CDN/shared cache được bảo vệ. OkHttp cache là **local client cache**, không mô phỏng shared proxy với nhiều users, Authorization policy hoặc gateway rewrites.

### 24.1. Test no-store

Fixture khác:

```text
Response #1:
  HTTP 200
  Cache-Control: no-store
  Body: {"version":1}

Response #2:
  HTTP 200
  Cache-Control: no-store
  Body: {"version":2}

Client:
  two identical GETs, same configured OkHttp disk cache

Expected:
  - Second GET receives version 2.
  - Origin requestCount == 2.
  - No first response stored for reuse by compliant cache.
```

### 24.2. Test private và user isolation

Không chỉ test `Cache-Control: private` bằng OkHttp local cache rồi tuyên bố shared cache an toàn. Cần một HTTP proxy/CDN fixture hoặc môi trường staging thực:

1. Caller A có token riêng, request `/account/summary`.
2. Caller B có token riêng, cùng URL và header khác.
3. Response A chứa dữ liệu duy nhất A.
4. Shared cache **không** được lưu/reuse A response cho B khi `private`/`no-store` áp dụng.
5. Verify upstream authentication và logs/cache status, không chỉ final HTTP status.
6. Nếu có `Set-Cookie`, xác minh cookie/session không leak qua cache.
7. Lặp lại với `Vary: Authorization` và cache configuration sai để đảm bảo test bắt được lỗi.

### 24.3. Test 304 từ origin nhưng 200 tới caller

Với cache implementation có ETag:

```text
Origin response #1: 200, ETag "v1", max-age=0, body B
Caller request #1: receives 200, body B
Caller request #2: same URI
Cache -> origin: If-None-Match "v1"
Origin response #2: 304 Not Modified, Cache-Control max-age=60
Caller request #2: receives stored body B (often as 200 response)
Origin requestCount == 2
Bytes downloaded from origin on validation << full body length
```

Kiểm tra `Age`/freshness metadata sau 304, không chỉ body. Response 304 không chứa representation body mới, nhưng caller có thể nhận một **200 representation được cache phục vụ**.

### 24.4. Test stale-on-error nếu policy cho phép

Nếu feature `stale-if-error` được bật và có thể quan sát:

```text
Origin #1: 200, public, max-age=1, stale-if-error=30
Wait until stale using fake clock / deterministic scheduler if possible
Origin #2: 503

Expected:
  - Cache may serve stored body during allowed stale-if-error window.
  - Mark response degraded/stale in observability.
  - After stale window, cache must not serve stale merely by wishful thinking.
```

Không test với `Thread.sleep` sát ngưỡng TTL trên CI nếu có thể dùng fake clock hoặc margin ổn định. Cách xử lý `stale-if-error` còn phụ thuộc implementation và các directives khác; không coi một cache không hỗ trợ extension là lỗi HTTP protocol tự động.

## 25. Ma trận điều kiện cache phản hồi và kiểm thử lỗi

| Kịch bản | Headers/status từ origin | Cache action kỳ vọng |
| --- | --- | --- |
| Catalog public fresh | 200, `public, max-age=120` | Có thể lưu và reuse khi còn fresh |
| Shared cache ẩn/riêng | 200, `private, max-age=60` | Shared cache không lưu; private cache có thể |
| Không lưu | 200, `no-store` | Không lưu representation vào HTTP cache |
| Luôn xác thực lại | 200, `no-cache`, ETag | Có thể lưu, nhưng trước reuse phải validate |
| Shared TTL khác client | 200, `max-age=600, s-maxage=30` | Shared lifetime 30s; private 600s |
| Expires thắng khi thiếu Cache-Control freshness | `Date` + `Expires` hợp lệ | Lifetime tính từ các mốc này |
| Cache-Control thắng Expires | `max-age=60`, `Expires` sau 1 giờ | Dùng 60s, không dùng 1 giờ |
| Age lớn hơn max-age | `max-age=60, Age: 90` | Stale; phải kiểm tra có được revalidate/serve stale |
| Missing Age | `Date` cũ | Không tự coi là mới; tính age theo metadata |
| Stale + ETag | `If-None-Match` → 304 | Giữ body cũ, cập nhật metadata đúng |
| Stale + Last-Modified | `If-Modified-Since` → 304 | Giữ body cũ sau validation |
| ETag đã thay đổi | Conditional GET → 200 body mới | Thay representation và metadata tương ứng |
| 304 nhưng entry đã evict | 304 không có stored body | Không trả empty success; fetch unconditional hoặc error |
| Vary theo ngôn ngữ | `Vary: Accept-Language` | vi/en không dùng nhầm variant |
| Vary theo encoding | `Vary: Accept-Encoding` | Không trả gzip body cho client không hỗ trợ |
| `Vary: *` | 200 + `Vary: *` | Không match stored response để reuse thông thường |
| Authenticated request | `Authorization` và private data | Không shared-store/reuse trái chính sách |
| Set-Cookie cùng public caching | 200, `Set-Cookie`, `public` | **Security review**: cookie không tự cấm caching |
| 404 negative cache | 404 + freshness | Có thể giữ 404; kiểm tra TTL sau resource creation |
| 302 redirect | `302` không có explicit freshness | Không giả định cacheable mặc định |
| 301/308 redirect | Default cacheability | Có thể cache, nhưng phải kiểm tra destination policy |
| 206 partial | `Content-Range` | Không coi partial body là full resource |
| 429 + Retry-After | 429, `Retry-After: 30` | Retry delay ≠ freshness TTL |
| 503 khi có stale-if-error entry | Origin lỗi | Serve stale chỉ trong cửa sổ/policy cho phép |
| 503 khi must-revalidate nghiêm ngặt | Stored response đã stale | Không tự serve stale trái directive |
| GET với request no-cache | `Cache-Control: no-cache` | Revalidate thay vì reuse entry chưa validate |
| GET với only-if-cached | Request `only-if-cached` | Không đi origin; nếu không đáp ứng được có thể 504 |
| PUT sửa item | Unsafe request + cache liên quan | Invalidation/revalidation theo HTTP rules và architecture |
| Shared cache sai tenant key | Tenant A/B cùng URI | Không được trả dữ liệu A cho B |
| Concurrent 200/304 | Hai revalidations race | Không overwrite entry mới bằng metadata cũ |

### 25.1. Nguồn lỗi do origin và local cache khác nhau

Để điều tra đúng cần phân biệt:

```text
ORIGIN_503            : Origin thực sự trả HTTP 503
REVALIDATION_304      : Origin xác thực representation không đổi
CACHE_MISS            : Không có stored entry phù hợp
CACHE_STALE           : Có entry nhưng chưa đủ điều kiện reuse
LOCAL_CACHE_ERROR     : Cache store/disk/serialization lỗi
CACHE_POLICY_BYPASS   : no-store/private/auth/no-cache policy
PROXY_DENIED          : Gateway/egress policy từ chối, không có origin response
UPSTREAM_TIMEOUT      : HTTP transport timeout khi gọi origin
```

Không gộp `CACHE_STALE` thành “origin down” hoặc xem `304` là lỗi HTTP. Một response `504` có thể phát từ intermediary do `only-if-cached` hoặc timeout proxy; cần xác định layer nào sinh status.

### 25.2. Kiểm thử với chính proxy/CDN sẽ triển khai

MockWebServer/HttpServer chứng minh headers và flow Java. Nhưng nếu production dùng CDN hoặc gateway response caching, cần integration tests trên **cùng loại proxy/cache**:

1. Xác minh default behavior của status 200, 404, 301, 302.
2. Xác minh `s-maxage` và `max-age` khác nhau trên shared/private cache.
3. Xác minh `Authorization` và `Cookie` không gây cross-user leakage.
4. Xác minh `Vary: Accept-Language, Accept-Encoding`.
5. Xác minh Age được cập nhật khi served from cache.
6. Xác minh 304 merge/cache revalidation và ETag changes.
7. Xác minh mutation hoặc purge invalidates đúng variants.
8. Xác minh stale extensions chỉ hoạt động trong ngưỡng được phép.
9. Xác minh policy không bị route override/normalization/regex làm sai.
10. Đo network request count ở origin, không suy từ caller statuses.

## 26. Các phản mẫu thường gặp

### 26.1. “no-cache là không lưu”

```http
Cache-Control: no-cache
```

**Sai:** “Bật no-cache nên browser/CDN không lưu dữ liệu”.  
**Đúng:** Cache có thể lưu; trước reuse phải revalidate. Nếu policy không cho lưu, dùng `no-store`.

### 26.2. “private nghĩa là browser không giữ”

```http
Cache-Control: private, max-age=3600
```

**Sai:** “private chặn mọi cache”.  
**Đúng:** Shared cache không lưu nhưng private cache có thể giữ body một giờ nếu còn đủ điều kiện freshness. Xem `no-store` cho nội dung nhạy cảm cần không lưu.

### 26.3. “Age 90, max-age 120 nghĩa còn 120 giây”

**Sai:** TTL reset mỗi khi client nhận response.  
**Đúng:** Age là thời gian đã trôi qua theo HTTP caching; lifetime 120 giây trừ current age xấp xỉ 90 giây còn khoảng 30 giây (trước các hiệu chỉnh).

### 26.4. “Expires luôn thắng max-age”

```http
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 04:00:00 GMT
Cache-Control: max-age=60
```

**Sai:** Cache fresh đến 04:00.  
**Đúng:** `max-age=60` là explicit freshness được ưu tiên so với `Expires`.

### 26.5. “Đặt public lên endpoint có Bearer token để CDN nhanh hơn”

Đây có thể gây rò dữ liệu theo principal, tenant và scope. Shared cache permissions liên quan `Authorization` là quy tắc giao thức, **không** thay audit quyền truy cập. Chọn cache policy theo độ nhạy, partition và provider contract.

### 26.6. “Có Set-Cookie, cache sẽ tự hiểu là private”

Không có quy tắc HTTP tổng quát khiến mọi `Set-Cookie` response bị cấm cache. Đặt `private`/`no-store` đúng và kiểm thử shared proxy/CDN.

### 26.7. “URL giống nhau thì response giống nhau”

`Vary: Accept-Language` hoặc `Vary: Accept-Encoding` tạo nhiều representations. Tenant/resource permissions có thể đòi partition mạnh hơn Vary. Cache key chỉ theo path là nguy hiểm.

### 26.8. “304 nên lưu body rỗng”

`304` xác nhận stored representation không đổi, không cung cấp body mới. Phải giữ body cũ và merge metadata đúng. Nếu body đã evict thì cần unconditional GET hoặc báo lỗi.

### 26.9. “Nếu ETag giống nhau thì không cần kiểm tra principal/variant”

ETag là validator do origin tạo cho representation. Nó không tự chứng minh caller được phép đọc resource, không thay `Vary` và không thay authorization.

### 26.10. “Tôi đã set Cache-Control nhưng JDK HttpClient vẫn gọi lại”

JDK HttpClient thuần không tự có general-purpose HTTP response cache. Header chỉ có hiệu lực nếu một cache thực được triển khai ở client hoặc intermediary.

### 26.11. “Mono.cache tương đương HTTP Cache-Control”

Reactor `Mono.cache` giữ publisher signal, không tự honor HTTP freshness/304/Vary/Authorization. Dùng nó có thể chia sẻ DTO nhạy cảm hoặc cache lỗi ngoài ý muốn.

### 26.12. “404 không cần cache hoặc cache bao lâu cũng được”

404 có thể cache theo semantics, dẫn đến negative caching khi resource được tạo sau đó. Chọn TTL/invalidation theo lifecycle tài nguyên.

### 26.13. “stale-if-error cho phép trả dữ liệu cũ mãi”

Extension có cửa sổ và policy cụ thể; shared/private restrictions, revalidation directives và business consistency vẫn tồn tại. Không sử dụng indefinite stale cho quyết định thanh toán hoặc stock reservation.

### 26.14. “Response header Age từ CDN là nguồn duy nhất cần biết”

Age có thể thiếu hoặc phải được hiệu chỉnh bằng network delay, `Date` và resident time. Các lớp proxy có thể xử lý khác nhau; muốn accuracy cần đúng thuật toán.

### 26.15. “Cache hit có nghĩa TLS/auth không còn cần”

Không. Caching không thay network security, origin authorization, tenant isolation, TLS/mTLS và egress policy. Nếu cache phục vụ response trước khi authz hợp lệ, đó là lỗi thiết kế.

### 26.16. “PUT thành công sẽ tự làm sạch mọi CDN cache ở mọi nơi”

HTTP caches có quy tắc invalidation, nhưng đường mutation, cache topology và related URLs có thể khác nhau. Cần xác minh purge/versioning/invalidation qua CDN/gateway thật, đặc biệt aggregate resources và `Vary` variants.

### 26.17. “Chỉ bật cache ở proxy là đủ, không cần test”

CDN có thể normalize query, strip headers hoặc override TTL; rule có thể vô tình public hóa dữ liệu private. Cần negative tests với hai principals/tenants, cookie và authorization.

### 26.18. “Cache 206 có thể dùng để đáp ứng GET full”

Một partial response chỉ chứa một byte range. Nó không thể thay full body nếu không ghép đủ ranges với validators và cache range semantics thích hợp.

## 27. Bài tập tình huống có đáp án

### Bài A — max-age và Age

Origin gửi `Cache-Control: public, max-age=180`. Một shared cache trả `Age: 150`. Bỏ qua chênh lệch network nhỏ.

**Đáp án:** Freshness còn khoảng 30 giây, không phải 180 giây. Sau đó cần revalidation/fetch mới hoặc stale theo policy hợp lệ.

### Bài B — s-maxage và browser

Response chứa:

```http
Cache-Control: public, max-age=1200, s-maxage=45
```

**Đáp án:** Shared cache freshness lifetime 45 giây; private cache 1200 giây. Không dùng `s-maxage` để đặt browser TTL thấp hơn `max-age`.

### Bài C — Expires khác max-age

`Date` 10:00, `Expires` 11:00, `Cache-Control: max-age=90`.

**Đáp án:** Với private/shared cache không có `s-maxage`, freshness lifetime chọn từ `max-age=90`; không dùng một giờ.

### Bài D — no-cache và no-store

Một API profile cần client tái xác thực mỗi lần nhưng chấp nhận private cache giữ representation; một API trả refresh token cấm lưu trên HTTP caches.

**Đáp án:** Profile có thể dùng `private, no-cache` nếu security policy cho phép; token endpoint dùng `no-store` (có thể kèm `private`, nhưng `no-store` là trọng tâm). HTTPS và secret redaction vẫn cần.

### Bài E — 304 sau khi cache bị evict

Ứng dụng chỉ giữ ETag `"v5"`, body đã xóa. Conditional GET nhận 304.

**Đáp án:** Không thể dựng representation từ 304. Gửi GET vô điều kiện trong deadline hoặc trả lỗi cache-state; không trả body rỗng.

### Bài F — Vary theo ngôn ngữ

Hai GET cùng URI, một request `Accept-Language: vi`, request còn lại `Accept-Language: en`. Response có `Vary: Accept-Language`.

**Đáp án:** Cache phải giữ/so sánh variants, không reuse body tiếng Việt cho yêu cầu tiếng Anh. Application cache chỉ key theo path là sai.

### Bài G — Cookie và public response

`GET /account/summary` trả thông tin user A kèm `Set-Cookie` và `Cache-Control: public, max-age=300`.

**Đáp án:** Nguy cơ shared-cache leak. `Set-Cookie` không tự cấm caching. Cần sửa origin policy, thường `private, no-store` cho thông tin nhạy cảm, và test A/B qua shared proxy.

### Bài H — 404 sau khi tạo resource

Lúc 09:00 GET `/items/new` trả 404 được cache 10 phút. Lúc 09:02 admin tạo resource. Lúc 09:03 GET vẫn trả 404.

**Đáp án:** Negative caching. Xem TTL của 404, cache invalidation sau create, revalidation hoặc no-store cho lifecycle có tạo resource nhanh.

### Bài I — 503 và stale-if-error

Cache có stored public catalog `max-age=60, stale-if-error=120`. Entry đã 90 giây tuổi. Origin trả 503.

**Đáp án:** Entry stale 30 giây, nằm trong cửa sổ stale-if-error 120 giây. Cache hỗ trợ **có thể** serve stale nếu không bị directive khác cấm; ghi degraded metric. Không áp cho dữ liệu phải fresh tuyệt đối.

### Bài J — must-revalidate khi offline

Entry có `max-age=30, must-revalidate`, đã stale; origin không liên lạc được.

**Đáp án:** Không dùng stale trái với `must-revalidate`. Trả lỗi hoặc áp một business fallback độc lập và minh bạch, không giả gọi đó là HTTP cache hit hợp lệ.

### Bài K — JDK HttpClient không có cache hit

Hai GET giống nhau cùng `HttpClient`, origin trả `Cache-Control: max-age=300` nhưng origin request count là hai.

**Đáp án:** JDK HttpClient thuần không tự lưu HTTP response cache. Cần cache implementation hoặc proxy; không phải bug của `Cache-Control`.

### Bài L — Age 0 nhưng Date cũ

Response trả `Age: 0` nhưng `Date` cách hiện tại nhiều giờ. Cache proxy/client có các mốc request/response time.

**Đáp án:** Không lấy Age 0 và kết luận fresh. Dùng apparent_age, response_delay, corrected_initial_age và resident_time để tính current age; kiểm tra clock skew và upstream behavior.

### Bài M — Conditional GET giữa hai tenants

Cache A và B cùng URI, validator A là `"v1"`. Tenant B gửi `If-None-Match: "v1"` và server trả 304 mà không kiểm tra scope.

**Đáp án:** B không được dùng body A; authorization, tenant partition và validator selection phải ràng buộc đúng. Không cho ETag thay authentication. Security incident cần được điều tra.

### Bài N — CDN hit ratio cao nhưng giá sai

Catalog có `max-age=3600`. Giá khuyến mãi đổi nhiều lần mỗi giờ, hệ thống tính đơn hàng từ dữ liệu cached.

**Đáp án:** TTL không phù hợp business freshness; tách public catalog metadata và pricing/checkout validation, dùng TTL ngắn/revalidation/invalidation hoặc no-store cho bước quyết định giá. Hit ratio không phải KPI duy nhất.

### Bài O — Response 206 cho download file

Client có cached `206 Content-Range: bytes 0-999/50000`, sau đó GET full URI.

**Đáp án:** 206 không đủ bytes để đáp ứng full GET. Chỉ có thể ghép ranges theo cache/range rules khi đủ và validators hợp lệ; nếu không, tải full hoặc các ranges còn thiếu.

### Bài P — Retry và cache 429

Origin trả 429 với `Retry-After: 30`. Developer muốn lưu response 30 giây và tự retry sau 1 giây.

**Đáp án:** `Retry-After` không phải TTL; không tự cache 429 như một representation thông thường. Retry policy phải xét thời gian server yêu cầu, deadline, retry budget và idempotency.

### Bài Q — HTTP cache 304 nhưng caller thấy 200

Proxy có cached 200 và ETag; proxy gửi conditional GET tới origin và nhận 304. Client nhận 200.

**Đáp án:** Hoàn toàn có thể đúng: proxy revalidate rồi dùng stored 200 body cho caller. Đo origin validation status và cache outcome riêng thay vì cho rằng mọi 200 đến từ origin.

### Bài R — Cache hit nhưng quyền đã bị thu hồi

User từng có quyền truy cập tài liệu, proxy cache response công khai 10 phút. Sau 1 phút quyền user bị thu hồi nhưng proxy vẫn trả body.

**Đáp án:** Thiết kế sai authorization/cache boundary. Response riêng tư phải không được shared-cache tùy tiện; khi quyền thay đổi phải có enforcement/invalidation thích hợp. Không sử dụng `public` trên nội dung cần kiểm tra permission theo từng request.

## 28. Checklist thiết kế HTTP cache cho outbound client

### Cache scope và dữ liệu

- [ ] Xác định rõ private HTTP cache, shared proxy/CDN hay application data cache.
- [ ] Không nhầm CookieManager/connection pool/Mono.cache với HTTP response cache.
- [ ] Có policy cho dữ liệu cá nhân, financial, token, PII và tenant-sensitive resources.
- [ ] Shared cache không được phục vụ dữ liệu user/tenant A cho B.
- [ ] Cache key bao gồm URI/method/`Vary` và identity scope khi phù hợp.
- [ ] Không cho phép một bearer token có quyền rộng làm default header của cache client dùng chung.
- [ ] Không log secret URLs, tokens, cookies hoặc private response bodies.

### Cache-Control và Expires

- [ ] Phân biệt `no-store` với `no-cache` và `private`.
- [ ] Hiểu `public` là quyền cache theo semantics, không phải kết luận dữ liệu public an toàn.
- [ ] `max-age` tính theo tuổi response, không reset tại mỗi cache hop.
- [ ] Shared cache ưu tiên `s-maxage` hơn `max-age`/`Expires`.
- [ ] Khi có `max-age` hợp lệ, không dùng `Expires` ghi đè.
- [ ] `must-revalidate`/`proxy-revalidate` được áp khi stale đúng scope.
- [ ] Không bật stale extensions nếu nghiệp vụ yêu cầu freshness tuyệt đối.
- [ ] Nếu không có explicit freshness, kiểm tra heuristic policy, không suy mọi response không-cache.
- [ ] Không dùng `Retry-After` làm freshness TTL.

### Age và freshness

- [ ] Tính current age có `Date`, `Age`, response delay và resident time.
- [ ] Không coi `Age: 0` là bằng chứng response vừa được tạo.
- [ ] Không tự cộng nhiều tầng `Age` rồi nhân đôi tuổi response.
- [ ] Có tests deterministic cho freshness lifetime và `current_age`.
- [ ] Dùng clock/time values phù hợp, xử lý skew và malformed timestamps.
- [ ] Không phục vụ stale vượt policy hoặc vô hạn vì upstream outage.

### Validation và representation

- [ ] Dùng `ETag`/`If-None-Match` khi phù hợp; fallback `Last-Modified`/`If-Modified-Since`.
- [ ] `304` giữ stored body, cập nhật metadata chứ không lưu body rỗng.
- [ ] Không reuse validator/body giữa principals, tenants hoặc `Vary` variants.
- [ ] Nếu stored body mất mà nhận 304, có unconditional fetch/error path an toàn.
- [ ] Revalidation concurrent dùng single-flight/CAS/generation để tránh ghi metadata cũ đè content mới.
- [ ] `206` được xử lý như partial response, không coi là full resource.
- [ ] `404` negative caching được thiết kế TTL/invalidation theo resource lifecycle.
- [ ] Mutation/unsafe request và CDN purge có test để kiểm soát stale data.

### Java và Spring implementation

- [ ] Biết JDK HttpClient không tự bật general-purpose HTTP response cache.
- [ ] RestClient request factory/transport và proxy cache layer được xác nhận.
- [ ] WebClient không dùng `Mono.cache` thay cho RFC 9111 cache khi cần HTTP semantics.
- [ ] Conditional GET phân biệt 200, 304, 4xx, 5xx và outcome khi không có stored body.
- [ ] Có HTTP timeout, retry policy phù hợp GET, connection pooling và response body cleanup.
- [ ] Cache implementation được patch/version quản lý và không chia sẻ disk cache giữa scopes không an toàn.
- [ ] Các handlers/interceptors không bỏ qua `Vary`, `no-store` hoặc Authorization semantics.

### Kiểm thử và vận hành

- [ ] Test 200→304 giữ body, update ETag/Cache-Control và 200 mới khi resource thay đổi.
- [ ] Test `Age` 30 + network delay + resident time, freshness còn lại.
- [ ] Test `s-maxage` và `max-age` khác nhau giữa shared/private.
- [ ] Test `no-store` không được cache; `no-cache` revalidate.
- [ ] Test `Vary` cho language/encoding/Origin nếu có.
- [ ] Test hai principals/tenants qua shared proxy/CDN thực hoặc fixture tương đương.
- [ ] Test 404 negative-cache, 301/308 redirect và invalidation sau writes.
- [ ] Test stale-if-error, must-revalidate và disconnect theo policy thực.
- [ ] Quan sát hit, miss, revalidation, 304, stale served, origin attempts và business freshness errors.
- [ ] Có khả năng purge/invalidate khi phát hiện cache data leak hoặc policy sai.
- [ ] Rollout cache TTL/policy theo canary và đo p95/p99 lẫn privacy/correctness.

## 29. Sơ đồ quyết định cuối: lưu, dùng, validate hay bỏ qua?

```mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Method/status có thể lưu theo policy?"}
    B -- "Không" --> X["Không cache response"]
    B -- "Có" --> C{"no-store?"}
    C -- "Có" --> X
    C -- "Không" --> D{"Shared cache?"}
    D -- "Có" --> E{"private hoặc Authorization rule cấm?"}
    E -- "Có" --> X
    E -- "Không" --> F["Lưu representation + metadata"]
    D -- "Không" --> F
    F --> G["Request sau: select URI/method/Vary/security scope"]
    G --> H{"Stored entry phù hợp?"}
    H -- "Không" --> I["Fetch từ origin"]
    H -- "Có" --> J{"Fresh và không buộc validate?"}
    J -- "Có" --> K["Serve cached representation"]
    J -- "Không" --> L{"Stale được phép trong tình huống này?"}
    L -- "Có" --> M["Serve stale theo giới hạn + observe"]
    L -- "Không" --> N["Conditional GET nếu có validator"]
    N --> O{"Origin trả 304?"}
    O -- "Có" --> P["Giữ body, cập nhật metadata"]
    O -- "Không" --> Q["200 mới hoặc xử lý 4xx/5xx"]
    P --> K
```

Các bước trong sơ đồ là **mô hình học tập**, không phải bản sao đầy đủ của từng điều kiện RFC 9111. Một implementation thực cần xét cache directives ở cả request và response, default cacheability, validation rules, partial responses, invalidation và auth/tenant isolation.

**Kết luận:** HTTP cache an toàn không chỉ là đặt `max-age`. Phải tách ba quyết định **có được lưu**, **có khớp representation cần tìm** và **có được tái sử dụng ở thời điểm hiện tại**. `Cache-Control` đặt chính sách, `Expires` cho freshness bằng thời điểm tuyệt đối khi không có chỉ thị ưu tiên, `Age` cho biết response đã có tuổi bao nhiêu, còn `ETag`/`Last-Modified` và `304` cho phép xác thực mà không tải lại body. Caching có thể giảm latency và tải upstream, nhưng **không được vượt ranh giới Authorization/Cookie/tenant**, không được coi stale dữ liệu là fresh cho quyết định nghiệp vụ, và không được nhầm connection pooling hay `Mono.cache` với một HTTP cache đúng semantics. Hãy kiểm chứng bằng HTTP request count, freshness calculations, conditional GET, shared-cache negative tests và quan sát cache thực ở production.
