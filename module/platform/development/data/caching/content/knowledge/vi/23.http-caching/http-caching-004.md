# Phân biệt no-cache, no-store, private và public

## Mục tiêu học tập

Trong chương **Cache HTTP** của module **DATA_CACHING**, bài học này làm rõ bốn chỉ thị `Cache-Control` rất dễ nhầm: `no-cache`, `no-store`, `private` và `public`. Đây không chỉ là vấn đề cú pháp HTTP. Một header sai có thể khiến CDN phục vụ dữ liệu người dùng A cho người dùng B, khiến browser dùng dữ liệu cũ quá mức cho phép, hoặc làm mọi request đi về origin dù ứng dụng tưởng đã bật cache.

Module **DATA_CACHING** hướng tới giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; HTTP cache là một tầng khác bên cạnh Caffeine trong JVM, Redis dùng chung và Spring Cache. Muốn phối hợp các tầng đó, trước tiên phải hiểu **cache nào được phép lưu**, **khi nào được dùng lại** và **ai phải xác nhận giá trị còn hợp lệ**.

Sau bài học, bạn có thể:

- Giải thích chính xác: **`no-cache` cho phép lưu nhưng phải xác thực lại trước khi tái sử dụng**, còn **`no-store` yêu cầu không lưu**.
- Phân biệt **`private` cấm shared cache lưu response** với **`public` cho phép shared cache lưu response** khi các điều kiện khác phù hợp.
- Nhận diện **browser/private cache**, **proxy/CDN/shared cache**, **reverse proxy**, **origin** và **application cache**; không đánh đồng các phạm vi.
- Chọn header cho **tài nguyên công khai, profile đăng nhập, hóa đơn, token, dữ liệu cá nhân, kết quả tìm kiếm, file tĩnh có fingerprint** và kết quả dễ thay đổi.
- Kết hợp các chỉ thị với `max-age`, `s-maxage`, `must-revalidate`, `ETag`, `Last-Modified`, `Vary`, `Age` và conditional requests.
- Mô tả đường **GET → cached response → revalidation → 304 Not Modified hoặc 200 OK**, và biết giới hạn tiết kiệm tải nguồn.
- Cấu hình HTTP cache policy bằng Spring MVC/`ResponseEntity`, kiểm tra header sau middleware/security filters và hiểu rằng `@Cacheable` **không tự gửi** header HTTP phù hợp.
- Kiểm thử với `curl`, MockMvc và qua CDN/browser, đo hit/miss, 304 ratio, origin QPS, p95/p99, bytes tiết kiệm và sự cố lộ dữ liệu.
- Xác định lúc nào cần **purge/invalidation/versioning** thay vì chỉ dựa vào TTL, nhất là với tài nguyên cần thu hồi quyền hoặc thông tin mới ngay.

## 1. Ba nơi cache có thể xuất hiện trên một đường HTTP

Một request `GET /catalog/products/SKU-123` có thể đi qua nhiều tầng:

```mermaid
flowchart LR
    A[Browser / private cache] --> B[CDN hoặc proxy / shared cache]
    B --> C[Origin: Spring Boot API]
    C --> D[Caffeine L1]
    D --> E[Redis L2]
    E --> F[(Database / API nguồn)]
```

Mỗi tầng có **khóa, thời hạn và quyền lưu riêng**.

| Tầng | Ai dùng chung dữ liệu? | Cơ chế thường gặp | Phạm vi của `Cache-Control` |
| --- | --- | --- | --- |
| Browser HTTP cache | Thường gắn với trình duyệt/người dùng | HTTP caching, disk/memory | **Được điều chỉnh** bởi response/request HTTP cache directives |
| CDN/shared proxy | Nhiều client hoặc nhiều người dùng | Reverse proxy, edge caching | **Được điều chỉnh** bởi HTTP directives và cấu hình CDN |
| Spring application | Các lời gọi server trong một JVM hoặc cụm | Spring Cache abstraction | **Không tự được điều khiển** bởi HTTP response header |
| Caffeine L1 | Một JVM/pod | Native Java cache | TTL/eviction riêng của Caffeine |
| Redis L2 | Nhiều pod/service | Redis keys, EXPIRE, maxmemory | TTL/eviction riêng của Redis |
| Database | Nguồn có thẩm quyền | Transaction, version | Không phải HTTP cache |

Nếu response gửi `Cache-Control: no-store`, trình duyệt và shared HTTP caches phải tuân theo ngữ nghĩa HTTP. Nhưng một `@Cacheable` trong Spring hoặc entry Redis **không tự biến mất** chỉ vì controller gửi header đó.

**HTTP Cache-Control là hợp đồng của tầng HTTP cache, không phải lệnh purge toàn bộ cache trong backend.**

### 1.1. Hai trục cần tách

Một phản hồi có hai câu hỏi độc lập:

1. **Có được lưu không?** Và nếu có, lưu ở browser/private cache hay cả CDN/shared cache?
2. **Có được dùng lại ngay không?** Hay phải liên hệ origin để xác thực trước khi dùng?

Chỉ thị `private`/`public` chủ yếu nói về **phạm vi được lưu**; `no-cache` nói về **điều kiện tái sử dụng**; `no-store` **ngăn lưu**.

## 2. Bảng so sánh nhanh bốn chỉ thị

| Response directive | Browser/private cache được lưu? | CDN/shared cache được lưu? | Dùng lại không xác thực? | Ý nghĩa chính |
| --- | --- | --- | --- | --- |
| `no-cache` | **Có thể** | **Có thể**, nếu không bị quy tắc khác cấm | **Không**; phải revalidate thành công | Lưu được, nhưng mỗi lần reuse phải kiểm tra |
| `no-store` | **Không được** theo HTTP cache semantics | **Không được** | Không có stored response hợp lệ để reuse | Không lưu request/response như cache |
| `private` | **Có thể** | **Không được** | Có thể, nếu response còn fresh và không có ràng buộc khác | Chỉ cho phép cache riêng tư |
| `public` | **Có thể** | **Có thể** theo quy tắc khác | Có thể nếu fresh và không có ràng buộc khác | Cho phép chia sẻ response qua shared cache |

**Điều dễ nhớ nhất:**

- `no-cache` **không có nghĩa** “không cache”.
- `no-store` **không đồng nghĩa** “chỉ lưu ở browser”.
- `private` **không có nghĩa** “dữ liệu được mã hóa” hoặc “không lưu ở đâu”.
- `public` **không có nghĩa** “mọi người đều có quyền đọc” hoặc “CDN chắc chắn sẽ lưu”.

Khi một response có nhiều chỉ thị, phải xét **tất cả**: `public, no-cache` có thể cho phép shared cache lưu nhưng buộc xác thực lại trước khi tái sử dụng; `private, max-age=60` cho phép browser lưu và dùng trong 60 giây nhưng cấm shared cache lưu.

## 3. `no-cache`: được lưu, nhưng không được dùng lại nếu chưa xác thực

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-cache
ETag: "product-v42"

{"sku":"SKU-123","sourceVersion":42}
```

Một HTTP cache **có thể lưu** response và body. Nhưng khi request sau muốn dùng stored response đó, cache **không được tái sử dụng mà chưa có successful validation với origin** theo ngữ nghĩa `no-cache`.

Nếu có validator như `ETag` hoặc `Last-Modified`, nó có thể gửi **conditional request** để tránh tải lại body khi không đổi.

### 3.1. Timeline khi nội dung không thay đổi

```text
T0   Browser GET /products/SKU-123
     Origin -> 200 OK, ETag "product-v42", Cache-Control: no-cache
     Browser có thể lưu body v42 và ETag.

T1   Browser lại GET /products/SKU-123
     Browser -> If-None-Match: "product-v42"
     Origin -> 304 Not Modified
     Browser dùng lại body đã lưu sau validation thành công.

T2   Browser lại GET, nguồn đã thành v43
     Browser -> If-None-Match: "product-v42"
     Origin -> 200 OK, ETag "product-v43", body mới
     Browser cập nhật stored response theo HTTP caching rules.
```

Nếu **không có validator** phù hợp, cache không thể chỉ giả định body còn đúng; nó thường phải lấy response mới từ origin thay vì dùng lại entry theo `no-cache`.

### 3.2. Điều `no-cache` giúp và không giúp

**Có thể giúp:**

- Tránh truyền lại body lớn khi content không thay đổi: request vẫn tới origin nhưng response `304` không có representation body.
- Tận dụng stored payload khi validator được xác minh.
- Không phục vụ dữ liệu cũ theo quyết định TTL thuần túy mà không liên hệ origin.

**Không tự giúp:**

- Loại trừ hoàn toàn request về origin.
- Bảo đảm origin xử lý revalidation rẻ; nếu server vẫn query DB đắt tiền để tính ETag, chi phí nguồn có thể cao.
- Bảo đảm data source thật sự mới nếu origin dùng Caffeine/Redis stale mà không kiểm tra version.
- Xóa dữ liệu nhạy cảm khỏi disk cache; **`no-cache` vẫn cho phép lưu**.
- Tự bảo đảm read-after-write nếu origin/replica chưa thấy commit mới.

### 3.3. Khi nào chọn `no-cache`?

Thích hợp với representation **được phép lưu** nhưng phải được xác nhận lại khi sử dụng, ví dụ tài liệu cấu hình hoặc kết quả HTML có validator ổn định và cần kiểm tra phiên bản trên mỗi lần reuse.

Nếu nội dung chứa **token, thông tin cực nhạy cảm hoặc không được lưu trên thiết bị**, chọn `no-store` thay vì hy vọng `no-cache` ngăn việc lưu.

## 4. `no-store`: không được lưu như một HTTP cache entry

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"oneTimeCode":"[REDACTED]"}
```

Đối với HTTP cache tuân chuẩn, `no-store` yêu cầu **không lưu bất kỳ phần nào của request/response liên quan để phục vụ từ cache**. Điều này phù hợp với dữ liệu có rủi ro nếu lưu trên browser disk hoặc shared cache.

### 4.1. Những nội dung thường cần no-store

- Token làm mới/one-time token, mã xác thực, thông tin đặt lại mật khẩu.
- Thông tin thanh toán hoặc dữ liệu cá nhân có yêu cầu không giữ HTTP cache.
- Hồ sơ tài chính/khám chữa bệnh có chính sách bảo mật chặt.
- Response chứa secrets hoặc credentials.
- Kết quả phụ thuộc quyền truy cập cần được kiểm tra và không được giữ trên thiết bị theo hợp đồng.

**Không phải mọi endpoint cần đăng nhập đều bắt buộc `no-store`.** Một profile không quá nhạy cảm có thể được cache riêng theo chính sách sản phẩm. Nhưng với dữ liệu nhạy cảm, `no-store` là lựa chọn bảo thủ để **giảm lưu trữ HTTP cache**.

### 4.2. Giới hạn của no-store

`no-store` không phải một cơ chế bảo mật tuyệt đối:

- Không có nghĩa browser chắc chắn không giữ dữ liệu trong memory runtime, tab hiện tại, devtools, history hoặc các cơ chế không phải HTTP cache.
- Không xóa các bản sao đã được lưu **trước khi** server bắt đầu gửi `no-store`.
- Không bảo đảm xóa log, analytics, disk swap, proxy được cấu hình sai hoặc service worker tự lưu ngoài cơ chế cache HTTP.
- Không thay authentication/authorization, TLS, data minimization hay chính sách xóa dữ liệu.
- Không tự xóa dữ liệu đã cache trong Caffeine/Redis/DB của server.

Nếu trước đây CDN đã lưu một response nhạy cảm do header sai, **chỉ đổi header trên origin là chưa chắc đủ**. Cần **purge/invalidate stored object, kiểm tra cache key và quyền truy cập**, đồng thời đánh giá sự cố bảo mật.

### 4.3. Có nên gửi `no-cache, no-store` cùng nhau?

Trong nhiều trường hợp, `no-store` đã truyền tải ý định **không được lưu**. Thêm `no-cache` không làm dữ liệu được bảo vệ hơn theo ý nghĩa cốt lõi của lưu trữ; nó có thể xuất hiện trong một số cấu hình compatibility/security nhưng dễ làm người đọc nhầm nghĩa.

Nếu yêu cầu duy nhất là **không lưu**, `Cache-Control: no-store` thường rõ ràng hơn. Nếu yêu cầu phục vụ browser/legacy client phức tạp, kiểm tra hành vi thật thay vì ghép header theo thói quen.

## 5. `private`: chỉ browser/private cache được lưu

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60

{"displayName":"User A","unreadCount":12}
```

Theo HTTP caching semantics:

- **Shared cache** như CDN/reverse proxy dùng chung giữa người dùng **không được lưu** response vì `private`.
- **Private cache** như browser cache **có thể lưu**, sau đó tái sử dụng trong thời gian fresh theo các chỉ thị khác.
- Nếu có `max-age=60`, browser có thể sử dụng lại trong khoảng freshness đó mà không cần gọi origin, trừ khi có các ràng buộc khác.

### 5.1. Private không có nghĩa “luôn mới”

```text
T0     User A đọc /me/notifications, unreadCount=12
       Cache-Control: private, max-age=60

T+10s  Server cập nhật unreadCount=13

T+20s  Browser có thể dùng response cũ 12 từ private cache
       vì entry còn fresh theo cache policy.
```

Nếu nghiệp vụ cần cập nhật ngay, cần TTL phù hợp, validator/revalidation, client refresh hoặc cơ chế invalidation. `private` chỉ quy định **ai được lưu**, không buộc request mới tới server.

### 5.2. Private không có nghĩa dữ liệu “bí mật tuyệt đối”

Browser vẫn có thể lưu trên disk/cache theo cấu hình. Người dùng trên thiết bị chia sẻ, profile browser hoặc phần mềm kiểm tra cache có thể có khả năng đọc dữ liệu tùy môi trường.

Nếu hợp đồng không cho lưu local HTTP cache, dùng **`no-store`**, không chỉ `private`.

### 5.3. `private, no-cache` có hợp lý?

Có. Ví dụ:

```http
Cache-Control: private, no-cache
ETag: "profile-v27"
```

Ý nghĩa:

- Shared CDN không được lưu.
- Browser có thể lưu representation.
- Browser phải revalidate trước khi dùng lại.

Phù hợp nếu dữ liệu có thể lưu riêng trên thiết bị nhưng cần kiểm tra phiên bản với origin ở mọi lần reuse.

### 5.4. Khi nào private chưa đủ?

Nếu user B dùng **chung browser profile** với user A sau khi A logout, private cache không tự bảo đảm việc phân vùng theo account trong mọi ứng dụng. Đừng dựa vào `private` thay cho logout cleanup, authentication và thiết kế URL/cache key phù hợp. Dữ liệu có nguy cơ cao nên xem xét `no-store` và giao thức revocation.

## 6. `public`: cho phép shared cache lưu, không phải cho mọi người quyền đọc

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-page-v23"

{"category":"keyboards","products":[...]}
```

Ý nghĩa:

- Response được **cho phép lưu trong shared cache** nếu các điều kiện HTTP khác không ngăn.
- Khi response còn fresh, shared cache có thể phục vụ nhiều request tương đương mà không gọi origin.
- Browser cũng có thể lưu nếu phù hợp.
- CDN có thể tiết kiệm bandwidth, request latency và origin QPS cho **dữ liệu thực sự công khai**.

### 6.1. Public không phải lệnh bắt buộc CDN phải cache

Một CDN còn có thể quyết định không lưu vì:

- Quy tắc cache key/route/provider.
- Response quá lớn, status hoặc method không phù hợp.
- Header khác cấm hoặc bắt revalidation.
- `Vary` làm variants không khớp.
- TTL quá ngắn hoặc cache capacity hạn chế.
- Cookie/auth/config làm CDN bỏ qua cache theo chính sách riêng.

Do đó **có `public` không đồng nghĩa nhìn thấy `X-Cache: HIT`**. Phải kiểm tra hành vi của provider.

### 6.2. Public có thể gây lộ dữ liệu nếu đặt sai

Nguy hiểm:

```http
GET /me/orders
Authorization: Bearer <user-token>

HTTP/1.1 200 OK
Cache-Control: public, max-age=600

{"orders":[... dữ liệu riêng của User A ...]}
```

`public` có thể **cho phép shared cache lưu response vốn không được chia sẻ**, kể cả trong một số ngữ cảnh có `Authorization`. Nếu CDN dùng cache key không chứa đúng security scope, user B có thể nhận response của A.

**Không gắn `public` chỉ để “tăng hit rate” cho endpoint authenticated.** Trước hết phải chứng minh payload giống nhau với mọi caller được phục vụ trong cùng cache key và không chứa dữ liệu riêng tư; cần thiết kế authorization và cache key an toàn.

### 6.3. Tài nguyên phù hợp

- File tĩnh có content hash trong URL.
- Catalog công khai không cá nhân hóa.
- Tài liệu public, ảnh sản phẩm public.
- Public API response có freshness/variant rõ.
- Các endpoint anonymous mà kết quả thực sự giống nhau trong cùng ngôn ngữ/encoding.

## 7. Nhìn bốn chỉ thị theo hai trục độc lập

```text
                          CÓ ĐƯỢC LƯU KHÔNG?
                            |
           +----------------+-----------------+
           |                                  |
       KHÔNG LƯU                         ĐƯỢC LƯU
        no-store                              |
                              +---------------+---------------+
                              |                               |
                        BROWSER RIÊNG                   CDN CHIA SẺ
                          private                         public
                              |                               |
                   +----------+----------+        +-----------+---------+
                   |                     |        |                     |
              Có thể reuse        Cần revalidate  Có thể reuse      Cần revalidate
                khi fresh            no-cache       khi fresh          no-cache
```

Sơ đồ là **mô hình học**, không thay toàn bộ quy tắc HTTP caching: các chỉ thị có thể kết hợp, một response không có `private/public` vẫn có thể cache theo mặc định tùy method/status/headers/auth, và những chỉ thị khác có thể thay đổi điều kiện lưu/dùng lại.

### 7.1. Cặp nào là cùng một loại ý nghĩa?

- `no-store` đối lập với khả năng **storage**.
- `no-cache` điều khiển **reuse** thông qua validation.
- `private` cấm **shared storage**.
- `public` mở khả năng **shared storage**.

Vì vậy không thể nói `no-cache` là một phiên bản “nhẹ hơn” của `private`: chúng giải quyết **hai câu hỏi khác nhau**.

### 7.2. Một số kết hợp hợp lệ

| Header | Browser | Shared cache | Dùng lại |
| --- | --- | --- | --- |
| `Cache-Control: no-cache` | Có thể lưu | Có thể lưu nếu các rule khác cho phép | Phải revalidate |
| `Cache-Control: no-store` | Không được lưu theo HTTP cache | Không được lưu | Không reuse stored object |
| `Cache-Control: private, max-age=60` | Có thể lưu | Cấm lưu | Browser có thể reuse trong 60s khi fresh |
| `Cache-Control: public, max-age=300` | Có thể lưu | Có thể lưu | Reuse khi fresh |
| `Cache-Control: public, no-cache` | Có thể lưu | Có thể lưu | Shared/private đều phải revalidate |
| `Cache-Control: private, no-cache` | Có thể lưu | Cấm lưu | Browser phải revalidate |
| `Cache-Control: private, no-store` | Không được lưu | Không được lưu | `no-store` làm storage không còn phù hợp |

**Lưu ý:** tổ hợp `public, private` có thông điệp đối nghịch về shared storage và nên **tránh**. Một cache policy nên gửi ý định rõ, ít chỉ thị thừa hoặc mâu thuẫn.

## 8. Cùng tên nhưng request Cache-Control và response Cache-Control khác nhau

Các ví dụ trên là **response directives** do origin gửi. Client cũng có thể gửi **request directives**:

```http
GET /catalog/products/SKU-123 HTTP/1.1
Host: api.example.test
Cache-Control: no-cache
```

Khi client gửi `no-cache` trong request, nó yêu cầu cache **không dùng stored response để đáp ứng request nếu chưa xác thực thành công với origin**. Điều đó không mặc nhiên xóa cache entry.

### 8.1. Request `no-store`

```http
Cache-Control: no-store
```

Đối với request, `no-store` yêu cầu cache **không lưu request hoặc response tương ứng**. Nó **không phải lệnh purge mọi response đã lưu từ trước**, và việc một request thỏa mãn từ entry đã có có những semantics cụ thể trong chuẩn.

Nếu server muốn response không bị lưu, phải gửi **response `Cache-Control: no-store`**; không trông chờ browser tự gửi request no-store.

### 8.2. Request `max-age=0`

```http
Cache-Control: max-age=0
```

Client yêu cầu response có tuổi không vượt 0 giây theo freshness constraint. Điều này thường thúc đẩy revalidation/refetch, nhưng **không giống hệt** chỉ thị request `no-cache` trong mọi trường hợp, đặc biệt ở ranh giới thời gian và các điều kiện cache khác.

Không đồng nhất “người dùng nhấn reload” với “đã xóa cache” hoặc “bỏ qua mọi tầng cache server”.

### 8.3. Pragma: no-cache

```http
Pragma: no-cache
```

Đây là cơ chế lịch sử tương thích HTTP/1.0 thường xuất hiện trên request. Khi thiết kế mới, dùng **`Cache-Control`** làm nguồn semantics chính; `Pragma` không thay `Cache-Control: no-store` cho response bảo mật.

## 9. Freshness: `max-age` và `Age` trả lời một câu hỏi khác

Một response có thể được phép lưu nhưng câu hỏi tiếp theo là: **nó còn fresh bao lâu?**

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=120
Age: 40
```

Mô hình đơn giản:

```text
freshness_lifetime = 120 giây
current_age        ≈ 40 giây (theo Age và ước lượng tuổi hợp lệ)
remaining          ≈ 80 giây
```

Trong thực tế HTTP caching tính tuổi response có thể xét `Date`, `Age`, độ trễ truyền và thời điểm response được nhận; công thức **120 - Age** chỉ là cách giải thích nhanh khi thông tin nhất quán.

### 9.1. Response fresh không có nghĩa source chưa thay đổi

```text
T0     CDN cache Product v41, max-age=120s.
T+20s  Database commit Product v42.
T+30s  CDN có thể tiếp tục trả v41 do response còn fresh.
```

HTTP freshness không tự theo dõi mọi database commit. Nếu SLO yêu cầu thấy v42 trong 2 giây, `max-age=120` thiếu invalidation/revalidation sẽ không đáp ứng.

### 9.2. Hết freshness không nhất thiết xóa entry

Một response **stale** có thể còn stored trong cache. Cache có thể revalidate; `304` cho phép dùng lại body đã lưu sau xác thực phù hợp.

Đừng đánh đồng:

- **Storage retention:** còn bytes trong cache.
- **Freshness:** được phép dùng lại không revalidate.
- **Eviction:** entry bị bỏ do capacity.
- **Invalidation:** cache/edge chủ động purge hoặc đổi version.

### 9.3. Không có max-age thì sao?

`public`/`private` không tự đưa ra một TTL cụ thể. Cache có thể dùng `Expires` hoặc heuristic freshness cho một số response theo quy tắc HTTP và policy provider.

Nếu hệ thống cần giới hạn stale rõ, hãy **cấu hình freshness tường minh** và kiểm thử. Không suy rằng response không có max-age sẽ luôn không cache, hoặc luôn cache mãi.

## 10. Conditional GET: ETag, If-None-Match và 304

Với `no-cache`, validation là phần quan trọng nhất. Ví dụ tuần tự:

```mermaid
sequenceDiagram
    participant B as Browser HTTP cache
    participant C as CDN/shared cache
    participant O as Spring origin
    B->>C: GET /catalog/SKU-123
    C->>O: GET /catalog/SKU-123
    O-->>C: 200 OK, ETag "v42", no-cache, body v42
    C-->>B: 200 OK, ETag "v42", body v42
    Note over B,C: Có thể lưu body, nhưng phải revalidate khi dùng lại
    B->>C: GET với If-None-Match "v42"
    C->>O: Conditional GET / If-None-Match "v42"
    O-->>C: 304 Not Modified
    C-->>B: 304 hoặc response đã cập nhật metadata theo cache behavior
    Note over B: Sau successful validation có thể dùng body v42 đã lưu
```

Đường đi chi tiết qua browser và CDN có thể được tối ưu/điều chỉnh theo request và cache state, nhưng nguyên tắc không đổi: **validator** cho phép xác minh representation có thay đổi mà không nhất thiết tải lại body.

### 10.1. ETag là validator của representation, không phải “cứ có ETag là cache đúng”

```http
ETag: "product-v42-vi-VN-json"
```

Một ETag có thể gắn với:

- Source version.
- Representation/projection version.
- Locale/content encoding.
- Schema/version của response.
- Một hash của bytes khi phù hợp.

**Không dùng `sourceVersion` đơn độc làm ETag** nếu body còn phụ thuộc dữ liệu khác (translation, giá theo currency, feature flags) có thể thay đổi khi sourceVersion của product chưa đổi.

Strong và weak ETag có semantics so sánh khác nhau. Ví dụ `W/"v42"` là weak entity tag; server/framework phải tuân thủ quy tắc validator của HTTP, không chỉ dùng phép so chuỗi tùy tiện.

### 10.2. 304 không trả body representation

Nếu validator khớp theo điều kiện HTTP:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v42"
Cache-Control: no-cache
```

Response 304 **không mang representation body**. Cache có thể cập nhật metadata của stored response theo quy tắc rồi dùng body đã có. 304 **không có nghĩa** database không được đọc; server có thể phải lấy version authoritative để biết ETag có còn khớp.

### 10.3. Last-Modified và If-Modified-Since

```http
Last-Modified: Sat, 05 Dec 2026 03:00:00 GMT
```

Client có thể gửi:

```http
If-Modified-Since: Sat, 05 Dec 2026 03:00:00 GMT
```

Mốc timestamp có hạn chế về độ phân giải, độ chính xác đồng hồ và thay đổi nhiều lần trong cùng khoảng thời gian. Với response có ETag đáng tin, `If-None-Match` thường là validator rõ hơn cho phiên bản representation.

**Khi request có cả If-None-Match và If-Modified-Since, HTTP có quy tắc ưu tiên**; không tự kết hợp chúng bằng logic “cả hai cùng phải đúng” tùy tiện.

## 11. `Vary`: hai request cùng URL không chắc cùng response

Một response public có thể khác theo:

- `Accept-Language`.
- `Accept-Encoding`.
- Media type qua `Accept`.
- Một header biểu diễn variant được thiết kế có kiểm soát.

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
```

Shared cache phải xét request header `Accept-Language` theo `Vary` khi quyết định stored response có phù hợp với request sau không.

### 11.1. Nếu thiếu Vary

```text
User A: Accept-Language: vi -> body tiếng Việt
CDN cache key chỉ dựa trên URL
User B: Accept-Language: en -> có nguy cơ nhận body tiếng Việt
```

Với response có biến thể, phải thiết kế cache key/`Vary` đúng, hoặc dùng URL riêng rõ như `/vi/products/...`.

### 11.2. Vary không phải hệ thống phân quyền

`Vary: Cookie` hoặc `Vary: Authorization` có thể tạo nhiều cache variants và một số hệ thống CDN có xử lý riêng, nhưng **không phải phép bảo đảm tự động tránh lộ dữ liệu**. Cookie/token thay đổi thường xuyên, dễ tạo cardinality lớn; một cấu hình cache key hoặc bypass sai vẫn có thể gây lộ dữ liệu.

Nếu response chứa profile/order/user-specific fields, **`private` hoặc `no-store`** thường rõ ràng và an toàn hơn thay vì gắn `public` rồi cố biến mọi cookie thành cache key.

### 11.3. Vary và ETag phải đồng nhất

Nếu một URL phục vụ JSON tiếng Việt và JSON tiếng Anh, ETag nên biểu diễn đúng version của từng representation. Không nên trả `304` cho một variant mà cache đang lưu body của variant khác.

Test phải gồm cả **locale, encoding, scope và key matching**.

## 12. Authorization: shared cache có quy tắc riêng, không tự coi là an toàn

Một request:

```http
GET /api/catalog HTTP/1.1
Authorization: Bearer <token>
```

Có header `Authorization` làm shared caching bị **hạn chế theo HTTP caching rules**; tuy nhiên các chỉ thị response như `public`, `s-maxage` hoặc `must-revalidate` có thể tạo ngoại lệ cho phép shared cache xử lý response nếu điều kiện chuẩn được đáp ứng.

### 12.1. Bẫy “đã có Authorization nên CDN chắc chắn không cache”

Sai. Không được dựa vào riêng việc request có bearer token để khẳng định CDN không bao giờ lưu. Một server vô tình gửi:

```http
Cache-Control: public, max-age=300
```

cho response riêng tư có thể mở đường cho shared caching nguy hiểm.

**Quy tắc ứng dụng:** Nếu response phụ thuộc identity/permission của người dùng, phải có thiết kế security scope và cache policy rõ; với dữ liệu nhạy cảm, **`Cache-Control: no-store`** thường là lựa chọn an toàn, còn dữ liệu ít nhạy có thể dùng `private` theo policy.

### 12.2. Public authenticated content là ngoại lệ có thể tồn tại

Ví dụ một API yêu cầu API key cho quota nhưng trả **cùng một tài liệu công khai** cho mọi caller. Có thể thiết kế public cache nếu:

- Payload thật sự giống nhau trong cùng cache key và không chứa thông tin caller.
- Authentication/authorization/quota cần chạy ở ranh giới phù hợp hoặc edge được cấu hình có thể kiểm tra trước khi phục vụ response.
- Cache không làm bypass yêu cầu audit/entitlement.
- Headers/cookies/user-specific metadata không biến response thành riêng tư.
- CDN cache key, invalidation và provider behavior được kiểm chứng.

**Đừng suy rằng response công khai về nội dung thì bỏ qua mọi yêu cầu xác thực trên đường phân phối là chấp nhận được.** Có thể cần private response hoặc edge auth trước cache hit.

### 12.3. Cache-Control không thay quyền

`private`/`no-store` chỉ điều khiển HTTP caching; cả hai **không xác thực user**. Một origin trả tài liệu riêng cho user không có quyền vẫn sai dù gửi `no-store`.

## 13. Set-Cookie, Cookie và response cá nhân hóa

Một response chứa:

```http
Set-Cookie: sessionId=...; Secure; HttpOnly; SameSite=Lax
```

cần được đánh giá rất cẩn thận nếu muốn shared caching. `Set-Cookie` **không phải lúc nào cũng là chỉ thị HTTP chuẩn tự động cấm cache ở mọi hệ thống**, nhưng nhiều CDN/proxy có quy tắc bypass riêng; và cookie có thể là dấu hiệu response riêng tư hoặc thay đổi theo user.

### 13.1. Tình huống nguy hiểm

```text
GET /home
User A được gắn greeting "Chào A" và Set-Cookie riêng.
Origin gửi Cache-Control: public, max-age=600.
CDN lưu response không phân biệt user.
User B có nguy cơ nhận greeting/metadata của A.
```

Cần:

- Tách nội dung public và cá nhân hóa thành endpoint/component riêng.
- Không cache shared response chứa cookie/session/token riêng.
- Dùng `private` hoặc `no-store` cho response phụ thuộc người dùng.
- Xác nhận CDN có loại bỏ/tránh lưu Set-Cookie theo quy tắc thật, không dựa vào “CDN chắc hẳn biết”.
- Kiểm tra cache key gồm những request headers/variants nào và các header nào đi theo cached response.

### 13.2. Public shell và private data endpoint

Một pattern an toàn hơn:

```text
GET /assets/app.4f7c.js        -> public, max-age rất dài, immutable
GET /catalog/categories       -> public, max-age vừa phải
GET /me/profile               -> private hoặc no-store
GET /me/orders                -> no-store nếu dữ liệu nhạy cảm
```

Browser có thể tải static/public content từ CDN, còn dữ liệu riêng được cấp theo session/token và xử lý ở đường phù hợp.

## 14. `max-age`, `s-maxage` và `must-revalidate` đặt đúng vai trò

Bốn chỉ thị chủ đề thường xuất hiện cùng các chỉ thị về freshness.

| Chỉ thị | Ý nghĩa chính | Ghi chú quan trọng |
| --- | --- | --- |
| `max-age=N` | Freshness lifetime theo tuổi response | Áp dụng cho cache phù hợp theo HTTP rules |
| `s-maxage=N` | Freshness lifetime dành cho **shared caches** | Có thể mở điều kiện shared caching với authenticated response; cần thận trọng |
| `must-revalidate` | Khi stale, không được tái sử dụng mà chưa validate thành công | Không ngăn dùng khi response vẫn fresh |
| `no-cache` | Không được tái sử dụng stored response nếu chưa validate thành công | Kể cả đang ở giai đoạn mà người viết tưởng “còn TTL” |
| `stale-while-revalidate=N` | Một số cache có thể phục vụ stale trong cửa sổ khi revalidate theo extension policy | Không thay quyền và không nên coi là cách vượt `no-cache` |
| `immutable` | Gợi ý representation không đổi trong freshness lifetime | Phù hợp với tài nguyên gắn content hash trong URL |

### 14.1. Ví dụ browser và CDN có TTL khác nhau

```http
Cache-Control: public, max-age=60, s-maxage=600
```

- Browser/private cache có thể coi response fresh khoảng **60 giây**.
- Shared cache có thể coi response fresh khoảng **600 giây** theo `s-maxage` nếu các điều kiện khác phù hợp.

Dùng cho dữ liệu công khai mà việc đặt CDN freshness dài hơn là an toàn. **Không dùng cho dữ liệu cần nhìn thấy cập nhật gần thời gian thực** nếu không có purge/versioning hợp đồng.

### 14.2. `max-age=0` không phải `no-store`

```http
Cache-Control: max-age=0
```

Nó làm response rất nhanh trở thành stale theo freshness lifetime, nhưng **không cấm lưu**. Cache có thể giữ body để revalidate.

`no-store` ngăn storage; `max-age=0` chủ yếu đặt freshness thấp. Đây là hai cơ chế khác nhau.

### 14.3. `max-age=0, must-revalidate` khác gì `no-cache`?

Cả hai thường tạo cảm giác “cần kiểm tra lại”, nhưng semantics không hoàn toàn tương đương. `max-age=0` quy định response stale gần như ngay lập tức; `must-revalidate` xử lý việc reuse khi stale. `no-cache` trực tiếp buộc validation trước khi dùng stored response.

Nếu yêu cầu “mỗi lần dùng stored response phải xác thực”, dùng **`no-cache`** để diễn đạt rõ hơn. Nếu yêu cầu “có freshness trong N giây, sau đó bắt buộc validate”, chọn `max-age=N, must-revalidate`.

### 14.4. Stale-while-revalidate không phải mặc định an toàn

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Trong những cache hỗ trợ, response có thể được phục vụ stale thêm một khoảng khi background revalidation chạy. Có lợi cho latency nhưng **có thể làm tăng cửa sổ dữ liệu cũ**.

Đừng dùng cho thông tin phân quyền/thanh toán/giá tại điểm quyết định khi nghiệp vụ không cho stale; đừng cho rằng extension này có tác dụng đồng nhất trên mọi browser/CDN.

## 15. Chọn policy theo loại endpoint

| Endpoint/tài nguyên | Ví dụ header đề xuất để bắt đầu đánh giá | Vì sao |
| --- | --- | --- |
| Tệp JS/CSS có content hash trong URL | `public, max-age=31536000, immutable` | URL đổi khi content đổi, tái sử dụng cao |
| Ảnh sản phẩm công khai có URL versioned | `public, max-age=86400` hoặc lâu hơn nếu có fingerprint | CDN giảm bandwidth |
| Catalog công khai cập nhật định kỳ | `public, max-age=60, s-maxage=300` | Shared cache hấp thụ request; kiểm tra stale SLA |
| Public document cần kiểm tra từng lần | `public, no-cache` + `ETag` | Lưu body nhưng revalidate |
| Profile người dùng không quá nhạy | `private, max-age=30` nếu policy cho phép | Chỉ browser lưu, có cửa sổ stale ngắn |
| Profile cần xác thực luôn | `private, no-cache` + validator khi lưu được chấp nhận | Browser lưu nhưng revalidate |
| Hóa đơn/billing nhạy cảm | `no-store` | Không lưu trên HTTP caches |
| OTP, reset-token, credentials | `no-store` | Giảm rủi ro giữ secrets |
| Search result công khai thay đổi nhanh | `public, max-age=10` + đúng `Vary`/key | TTL ngắn, cân bằng freshness và QPS |
| Response cá nhân hóa theo user/role | `private` hoặc `no-store` theo rủi ro | Tránh chia sẻ sai qua CDN |
| Health/status nội bộ có thông tin nhạy | `no-store` khi phù hợp | Không giữ output nhạy về trạng thái |
| Redirect công khai ổn định | Đặt freshness theo hợp đồng | Redirect cũng có thể bị cache, cần kiểm thử |

**Đây là điểm khởi đầu theo risk profile, không phải header cố định cho mọi dự án.** TTL thực tế phải dựa trên tần suất thay đổi, độ cũ chấp nhận được, cơ chế purge, quyền, cache key và đo đạc origin/CDN/browser.

### 15.1. Status code cũng ảnh hưởng cacheability

Đừng chỉ nhìn `Cache-Control`. HTTP còn quy tắc theo:

- Method (`GET`/`HEAD` là trường hợp điển hình).
- Response status và khả năng cache theo mặc định/explicit policy.
- Authorization, validators và metadata.
- Cache provider behavior.

Một số response như `404` hoặc redirect có thể được cache theo các điều kiện cụ thể, làm “không tìm thấy” hoặc redirect cũ tồn tại lâu hơn dự kiến. Với endpoint dễ thay đổi, nên đặt policy rõ cho **cả response lỗi và response thành công**.

### 15.2. Đối với API write

`POST/PATCH/DELETE` không nên được xem như đường read caching thông thường. Bản thân lệnh ghi phải thực thi, kèm xác thực/authorization, transaction và invalidation. Đừng dùng caching của response write làm “thay thế” thao tác ghi nguồn.

Nếu response của lệnh ghi chứa thông tin nhạy cảm, áp policy HTTP phù hợp cho response đó; nhưng **cache-control không tạo transaction**.

## 16. Spring MVC: gửi Cache-Control qua ResponseEntity

Ví dụ Spring Boot/Java trả một danh mục **thực sự công khai**, không có cookie hay user-specific content:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicCatalogController {
    private final PublicCatalogService catalogService;

    public PublicCatalogController(
            PublicCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping("/catalog/categories")
    public ResponseEntity<CategoryListView> categories() {
        CategoryListView body = catalogService.listPublicCategories();

        return ResponseEntity.ok()
                .cacheControl(
                    CacheControl.maxAge(Duration.ofSeconds(60))
                            .cachePublic())
                .body(body);
    }
}
```

`PublicCatalogService`/`CategoryListView` là các kiểu ứng dụng minh họa. Phương thức trên thiết kế response tương đương ý định:

```http
Cache-Control: max-age=60, public
```

Thứ tự các token có thể khác vì thứ tự chỉ thị trong header không phải ý nghĩa nghiệp vụ chính.

### 16.1. Một endpoint nhạy cảm với no-store

```java
@GetMapping("/me/billing")
public ResponseEntity<BillingView> billing(
        java.security.Principal principal) {

    BillingView body = billingService.readFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
}
```

Header ý định:

```http
Cache-Control: no-store
```

Tầng controller vẫn phải được bảo vệ bởi cơ chế authentication/authorization phù hợp. Header no-store **không thay** `billingService` kiểm tra người gọi có quyền xem dữ liệu hay không.

### 16.2. Private với freshness ngắn

```java
@GetMapping("/me/preferences")
public ResponseEntity<PreferencesView> preferences(
        java.security.Principal principal) {

    PreferencesView view = preferencesService.readFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofSeconds(30))
                        .cachePrivate())
            .body(view);
}
```

Ý định: browser có thể lưu tối đa khoảng 30 giây theo freshness; CDN/shared cache không được lưu. Nếu logout/revoke cần bảo mật cao hơn mức stale window, cân nhắc `no-store` hoặc thay đổi hợp đồng.

### 16.3. No-cache bằng Spring

```java
@GetMapping("/public/config")
public ResponseEntity<PublicConfigView> config() {
    PublicConfigView view = configService.currentPublicConfig();

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noCache())
            .body(view);
}
```

Nếu muốn có lợi ích tiết kiệm body khi response không đổi, cần **validator** như `ETag`/`Last-Modified` được sinh đúng cho representation.

**Không phải cứ gọi `CacheControl.noCache()` là Spring tự tính ETag và trả `304`.** Conditional request handling phải được triển khai/đăng ký với đúng framework facility.

## 17. Spring: tạo ETag và phản hồi conditional GET đúng hợp đồng

Một response có thể dùng ETag dựa trên **phiên bản của representation**. Ví dụ ý tưởng:

```text
GET /catalog/products/SKU-123
  -> load or cheaply determine sourceVersion + projectionVersion
  -> generate ETag "product-SKU-123-v42-vi"
  -> If-None-Match matches?
       yes -> 304 Not Modified (không có body)
       no  -> 200 OK + body + ETag
```

### 17.1. Ví dụ dùng WebRequest.checkNotModified

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.context.request.WebRequest;
import java.time.Duration;

@GetMapping("/catalog/products/{sku}")
public ResponseEntity<ProductView> getPublicProduct(
        @PathVariable String sku, WebRequest request) {

    ProductView snapshot = productService.getPublicSnapshot(sku);
    String etag = "\"product-" + sku
            + "-v" + snapshot.sourceVersion() + "\"";

    CacheControl policy = CacheControl.maxAge(
            Duration.ofSeconds(30)).cachePublic();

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
```

**Đây là ví dụ định hướng cho synchronous Spring MVC.** Phải xác minh cách framework/controller xử lý conditional requests và tạo response headers trong phiên bản Spring thực tế (tránh tự thêm body vào `304` hoặc tạo metadata không nhất quán).

Các giới hạn quan trọng:

- `productService.getPublicSnapshot` trong ví dụ vẫn được gọi trước khi xác định `304`. Vì vậy **không được khẳng định chắc chắn đã tránh mọi database query**.
- Nếu representation còn phụ thuộc `locale`, `currency`, `schemaVersion`, danh mục hoặc giá index khác, ETag phải phản ánh những phụ thuộc đó.
- Nếu body có trường thay đổi theo request như `requestId`, ETag chỉ dựa trên product version có thể không đủ.
- Cần kiểm thử ETag cùng `Vary` và các trường hợp nhiều validators/weak ETags.
- Nếu có HTTP security filters/middleware, kiểm tra **wire response cuối cùng** thay vì chỉ code controller.

### 17.2. ShallowEtagHeaderFilter không tự làm origin rẻ

Spring có hỗ trợ ETag filter cho response body ở một số cách cấu hình. Nếu filter phải để controller/repository **tạo đầy đủ body trước rồi hash**, nó có thể giảm network transfer khi `304` nhưng **không tránh chi phí tạo body**.

Nếu mục tiêu giảm database load khi revalidation, nên có **cheap version lookup** hoặc origin cache với sourceVersion/freshness đúng, để quyết định nhanh mà không dựng lại toàn snapshot.

## 18. Spring @Cacheable và HTTP Cache-Control là hai cơ chế độc lập

Ví dụ:

```java
@Cacheable(cacheNames = "publicCatalog", key = "#p0")
public CategoryListView listPublicCategories(String locale) {
    return repository.loadLocalizedCategories(locale);
}
```

Đây là **Spring method cache**. Nếu dùng `CaffeineCacheManager` hoặc `RedisCacheManager`, nó lưu result trong backend server. Nó không tự:

- Gắn `Cache-Control: public` lên HTTP response.
- Biết response có PII hoặc Set-Cookie không.
- Xác định ETag/304.
- Purge CDN khi cache Spring evict.
- Đồng bộ TTL giữa browser, CDN, Caffeine và Redis.

Ngược lại, controller có thể gửi `Cache-Control: no-store` cho response, nhưng body vẫn có thể được lấy từ Caffeine method cache nếu application thiết kế như vậy.

### 18.1. Một chính sách nhiều tầng minh họa

```text
Public catalog:
  Browser HTTP: max-age=30
  CDN shared:  s-maxage=120
  Caffeine L1: expireAfterWrite(20s)
  Redis L2:    SET EX 60
  Source SLA:  không stale quá 120s hoặc event purge
```

**Các TTL trên chỉ là giả định để thảo luận** và không tự chứng minh freshness SLO: CDN có thể giữ snapshot được lấy từ Caffeine/Redis đã cũ trước đó.

### 18.2. “TTL từng tầng nhỏ hơn freshness SLA” chưa chắc đủ

Giả sử Redis L2 giữ value v41 từ T0, CDN lấy v41 ở T+50s rồi cấp `s-maxage=120` mới. Nếu source hard deadline cho v41 là T+120s, CDN có thể phục vụ v41 tới T+170s, vượt hợp đồng.

Cần:

- Dùng **remaining hard freshness TTL** khi đưa snapshot lên tầng mới.
- Purge/invalidate CDN khi nguồn đổi nếu cam kết yêu cầu.
- Versioned URL/key hoặc validators phù hợp.
- Kiểm tra end-to-end stale window thay vì chỉ từng TTL cấu hình.

### 18.3. HTTP no-store không giảm nhu cầu invalidation server

Một user có thể được trả HTTP `no-store` nhưng method `@Cacheable` vẫn dùng Redis L2 chung để lấy snapshot. Nếu Redis đã stale, response vẫn sai. Bảo mật HTTP cache và tính mới của dữ liệu server cần được quản lý **đồng thời nhưng độc lập**.

## 19. CDN và proxy: không cấu hình “public” bằng suy đoán

CDN có thể thêm/chỉnh cache behaviors tùy provider. Những yếu tố thường ảnh hưởng:

- Cache key: path/query/selected headers/cookies.
- Cache policy theo route, status code và content type.
- Header ưu tiên giữa origin và CDN configuration.
- Cách xử lý `Authorization`/`Set-Cookie`.
- `Vary` và content negotiation.
- Purge API, tag-based invalidation, URL versioning.
- Stale serving khi origin không sẵn sàng.
- Cache status/diagnostic headers (provider-specific).

### 19.1. Quy tắc tránh leak

Trước khi cache shared một response, kiểm tra:

1. **Payload thật sự giống nhau** cho tất cả request có thể cùng cache key?
2. Có cookie, token, user ID hoặc PII trong body/headers không?
3. Authentication/authorization phải chạy ở đâu trước khi shared cache trả HIT?
4. Những headers ảnh hưởng representation đã được tách đúng bằng URL/key/`Vary`?
5. CDN có override origin `Cache-Control` không?
6. TTL và purge có đáp ứng freshness/permission revocation không?
7. Các lỗi 401/403/404/500 có thể bị cache nhầm không?
8. Có test với **hai tài khoản khác nhau** và cache đã được làm nóng không?

**Nếu không chứng minh được isolation, đừng bật shared caching để tăng hit rate.** Chọn `private`/`no-store` hoặc refactor thành public phần chung + private phần riêng.

### 19.2. Cache status headers là công cụ hỗ trợ, không phải chuẩn cố định

Một số CDN sử dụng `X-Cache`, `CF-Cache-Status`, `Age` hoặc các header riêng để báo HIT/MISS/BYPASS. Không có một header provider-specific chung cho mọi CDN.

Phải biết hệ thống thật dùng nhà cung cấp nào, cách router/edge thiết lập cache policy và ý nghĩa các header đó. Không suy mỗi response có `Age` đều chắc chắn đang phục vụ body mới nhất của database.

## 20. Kiểm thử bằng curl: đọc header và conditional request

Trong ví dụ dưới đây, `https://api.example.test` là địa chỉ giả; khi chạy thật hãy thay bằng endpoint trong **môi trường kiểm thử có quyền truy cập**. Không đưa token thật vào lịch sử shell/log chia sẻ.

### 20.1. Kiểm tra response headers

```bash
curl -sS -D - -o /dev/null \
  "https://api.example.test/catalog/products/SKU-123"
```

Quan sát:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30
ETag: "product-v42"
Vary: Accept-Language
```

Nếu response body thay đổi theo `Accept-Language`, thử request ít nhất hai ngôn ngữ.

### 20.2. Gửi conditional GET thủ công

```bash
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-v42"' \
  "https://api.example.test/catalog/products/SKU-123"
```

Kỳ vọng trong tình huống unchanged representation:

```http
HTTP/1.1 304 Not Modified
ETag: "product-v42"
```

Nếu origin trả `200`, đó **không mặc định là lỗi**: ETag có thể không còn khớp, route không hỗ trợ conditional request hoặc cache/proxy đang thay representation. Cần kiểm tra content và server behavior.

### 20.3. Yêu cầu cache revalidate

```bash
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://api.example.test/catalog/products/SKU-123"
```

Request directive yêu cầu caches tuân theo ngữ nghĩa revalidation. Nhưng **một lệnh curl riêng** không tự tái hiện browser disk cache, vì curl thông thường không tự tạo shared/browser cache để giữ response giữa các lần gọi.

Muốn kiểm chứng browser cache, dùng browser DevTools. Muốn kiểm chứng CDN, gọi đúng edge route và quan sát cache status/Age nhiều lần theo provider.

### 20.4. So sánh hai tài khoản trên môi trường test

```text
1. Gọi /me/profile bằng tài khoản test A; kiểm tra no-store/private.
2. Gọi lại qua cùng CDN route; quan sát cache status.
3. Gọi /me/profile bằng tài khoản test B.
4. Xác minh body và headers không chứa data A.
5. Logout A, kiểm tra khả năng phục vụ từ private browser cache theo hợp đồng.
```

**Không dùng dữ liệu cá nhân thật** trong test leak. Khi phát hiện lộ dữ liệu, cần xử lý như security incident, không chỉ giảm `max-age`.

## 21. MockMvc: test chính sách Cache-Control ở controller

Với Spring MVC, có thể viết controller test để xác nhận header. Ví dụ JUnit 5/MockMvc dưới đây giả định đã có controller và service test fixture.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class HttpCachePolicyTest {
    private MockMvc mockMvc; // Inject hoặc tạo bằng MockMvcBuilders.

    @Test
    void billingMustNotBeStored() throws Exception {
        mockMvc.perform(get("/me/billing")
                .principal(() -> "user-test"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")));
    }

    @Test
    void publicCatalogHasSharedCachePolicy() throws Exception {
        mockMvc.perform(get("/catalog/categories"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("public")))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("max-age=60")));
    }
}
```

Đây là **sườn test có chủ đích**: cần tạo/inject `MockMvc`, mock service và thiết lập security context theo test stack thật. Không coi đoạn class trên là test tự chạy nếu `mockMvc` chưa được gán.

### 21.1. Test qua security middleware

Một số ứng dụng dùng Spring Security/filter chain có thể thêm hoặc đổi headers. Test controller standalone có thể không chạy filter chain như production.

Vì vậy cần ít nhất:

- Một test controller logic (MockMvc).
- Một integration test có filter/security config gần production.
- Một smoke test trực tiếp vào **wire response** qua reverse proxy/CDN khi deploy.

**Ưu tiên kiểm tra header cuối cùng thực đến client**, nhất là khi framework có cache-control defaults hoặc CDN override.

### 21.2. Các assertion quan trọng hơn chuỗi header order

Trong HTTP, thứ tự `public, max-age=60` và `max-age=60, public` không làm thay đổi ý nghĩa. Test nên kiểm tra token/policy semantics thay vì so full string theo thứ tự dễ vỡ, trừ khi format cụ thể là yêu cầu.

## 22. Kiểm thử ETag, 304, Age và Vary

Một test suite có thể lập ma trận:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Request đầu tới public product | `200`, body và cache policy đúng |
| Conditional GET ETag đúng | `304` không có representation body |
| Conditional GET ETag cũ | `200` với version/body mới |
| Response `no-cache` có ETag | Client cache có thể lưu nhưng phải revalidate |
| Response `no-store` | Không được lưu theo HTTP cache semantics |
| `private, max-age=30` | Browser có thể cache, shared CDN không lưu |
| `public, max-age=300` | CDN có thể cache nếu các quy tắc khác cho phép |
| Locale vi/en | Không phục vụ nhầm representation, `Vary`/key đúng |
| Request có Authorization | Shared cache không vượt ranh giới bảo mật |
| Response có Set-Cookie | CDN không cache nhầm nội dung riêng |
| `Age` tăng theo edge cache | Freshness được tính/diễn giải đúng |
| Source commit v43 | Purge/revalidate theo freshness SLA |
| Logout/revoke quyền | Không serve profile/order trái phép từ cache |
| CDN không kết nối origin | Hành vi stale/error phù hợp hợp đồng |
| 404 của SKU chưa tồn tại | Negative HTTP cache TTL/invalidation phù hợp |
| Cache purge | Key cũ không được tái sử dụng do edge stale object |
| Multiple cache layers | Browser/CDN/Caffeine/Redis không kéo dài source TTL sai |
| Header bị security filter override | Wire response đạt security policy |
| Compression/gzip variant | `Vary: Accept-Encoding`/ETag phù hợp |
| No-cache response không có validator | Cache không âm thầm reuse body |
| no-store xuất hiện sau khi từng public | Phải xử lý stored objects cũ riêng |

### 22.1. Test revalidation có ý nghĩa hơn test một lần GET

Chỉ thấy `Cache-Control: no-cache` trên response đầu **không chứng minh** browser sẽ xử lý conditional GET đúng. Cần test ít nhất:

1. GET lần đầu nhận body/ETag.
2. Lần kế gửi If-None-Match.
3. Không đổi dữ liệu → 304.
4. Đổi dữ liệu → 200 + ETag mới/body mới.
5. Kiểm tra stale/tenant/locale/authorization scope.

### 22.2. Fake clock và test CDN thực tế

Trong unit test, có thể dùng Clock giả để kiểm tra logic version/deadline của application. Nhưng cache freshness của browser/CDN tuân theo implementation của HTTP cache; không thể kết luận toàn đường edge chỉ bằng một fake Clock ở Spring service.

Cần integration/load test theo thời gian thật hoặc mô phỏng cache HTTP đáng tin trong staging.

## 23. Bảo vệ dữ liệu: cache poisoning, cache key confusion và leak

HTTP cache đưa thêm một shared storage layer có thể phục vụ người dùng khác. Các tình huống nguy hiểm:

- Response private bị đánh `public`.
- Cache key thiếu user/tenant khi body phụ thuộc identity.
- Không thêm `Vary` cho một header làm thay đổi representation.
- CDN bỏ qua Authorization/Host/query params quan trọng.
- Query parameter do attacker điều khiển được origin dùng để tạo body nhưng CDN không đưa vào cache key.
- Redirect/404/500 bị cache theo policy không dự kiến.
- Header `Set-Cookie`/`Access-Control-Allow-Origin` được dùng lại sai scope.
- Origin có `no-store` nhưng CDN override theo rule ép cache.
- Sau logout hoặc xóa tài khoản, stored response cũ chưa purge.

### 23.1. Ví dụ cache key confusion

```text
GET /products/SKU-123?currency=USD -> body giá USD
GET /products/SKU-123?currency=VND -> body giá VND

Nếu CDN key chỉ dựa vào path và bỏ query currency:
  Một body có thể được phục vụ cho request còn lại.
```

Cần đảm bảo **cache key chứa mọi tham số ảnh hưởng response**, hoặc normalization/URL design làm kết quả không bị mơ hồ.

### 23.2. Vary không cứu được một response đã public sai

Nếu body chứa order/entitlement riêng, chỉ thêm `Vary: Authorization` vẫn có thể tạo rủi ro do CDN configuration, credential handling hoặc thiếu kiểm tra quyền ở edge. Với tài liệu nhạy cảm, chọn `no-store` và không phân phối qua shared cache theo key user một cách ngẫu hứng.

### 23.3. Không biến HTTP response cache thành kho dữ liệu phân quyền

HTTP caching hữu ích cho representation, nhưng **quyết định cho phép truy cập** thường phải được thực thi theo security architecture trên mọi đường hợp lệ. `Cache-Control` không thay thế source-of-truth permissions, revocation hoặc audit.

## 24. Quan hệ giữa HTTP cache và invalidation nhiều tầng

Giả sử product v41 đang ở:

```text
Browser cache       -> v41
CDN edge            -> v41
Caffeine L1 Pod A   -> v41
Redis L2            -> v41
Database            -> v42 sau update
```

Một `@CacheEvict` trên Caffeine Pod A **không tự xóa**:

- Browser cache trên thiết bị.
- CDN edge trên nhiều PoP.
- Redis L2.
- Caffeine L1 Pod B/C/D.

Muốn freshness sau update phải có **end-to-end invalidation plan**:

1. Domain command commit v42 trong nguồn.
2. Phát event/version có thể theo dõi và retry nếu yêu cầu.
3. Invalidate/conditional update Redis/L1 theo scope.
4. Purge CDN key/tag hoặc chuyển sang URL/generation mới khi cần.
5. Với browser, dùng URL versioned, no-cache revalidation hoặc freshness budget phù hợp.
6. Đo **stale served** và invalidation lag từ event nguồn tới các lớp.

### 24.1. Purge không phải giao dịch ACID toàn hệ thống

Một CDN purge thành công ở PoP A nhưng PoP B chưa cập nhật, hoặc browser vẫn giữ response fresh cũ, sẽ tạo cửa sổ eventual consistency. Nếu nghiệp vụ đòi nhìn thấy giá mới ngay lập tức, cần thiết kế thêm bước authoritative validation tại nơi ra quyết định.

### 24.2. Khi nào dùng URL versioned?

Cho assets bất biến:

```text
/app.css         -> khó cache lâu nếu nội dung tại URL này thay đổi
/app.2c4a.css    -> URL mới khi nội dung đổi, có thể cache rất lâu
```

Với public asset fingerprinted, `public, max-age=31536000, immutable` thường hiệu quả. Nhưng **HTML entry point** tham chiếu asset mới có thể cần TTL ngắn/revalidation, nếu không browser vẫn trỏ vào phiên bản cũ.

### 24.3. Last-mile freshness

Người dùng có thể thấy giá hiển thị cũ từ CDN nhưng khi xác nhận thanh toán, backend phải tính giá theo source/consistency contract tại điểm quyết định. Đừng dùng một HTTP cache HIT làm bằng chứng dữ liệu giao dịch đã được xác nhận.

## 25. Tối ưu hiệu năng: đo cùng lúc bandwidth, origin QPS và độ mới

Một response `no-cache` với ETag có thể giảm bytes truyền nhưng vẫn có request tới origin mỗi lần reuse. Một response `public, max-age=300` có thể tránh nhiều origin requests nhưng có stale window.

### 25.1. Mô hình minh họa

Giả sử endpoint public có 10.000 requests/phút, body 50 KiB:

- Không shared caching: origin có thể nhận gần 10.000 requests/phút (trừ các tầng khác).
- `public, max-age=60`: shared cache có thể giảm nhiều lượt tới origin với hot URL, nhưng mức giảm phụ thuộc số distinct keys, PoPs và requests.
- `no-cache` + ETag: vẫn có validation thường xuyên, nhưng khi unchanged có thể trả 304 thay vì 50 KiB body.
- `no-store`: không có lợi ích lưu ở HTTP caches, nhưng Caffeine/Redis server vẫn có thể tối ưu truy cập nguồn nếu được thiết kế.

**Không tính chính xác hit rate hoặc origin QPS chỉ từ TTL**: cần request distribution, cache capacity, CDN topology, request headers và invalidation policy.

### 25.2. Chỉ số nên theo dõi

| Metric | Câu hỏi vận hành |
| --- | --- |
| Browser/CDN HIT/MISS/BYPASS | Shared policy có thực sự được dùng không? |
| `304` / conditional request rate | Revalidation tiết kiệm body đến mức nào? |
| Origin requests/s | `no-cache` có giữ request load cao không? |
| Origin compute/database QPS | ETag lookup có giảm chi phí nguồn không? |
| Response bytes transferred | CDN/304 có giảm network/bandwidth không? |
| API p50/p95/p99 | Client có thấy giảm độ trễ không? |
| `Age` / freshness remaining | Cache có phục vụ trong hạn được phép không? |
| Stale served/version lag | Có trả value cũ vượt hợp đồng không? |
| Cache key cardinality/variants | `Vary`/queries có làm cache phân mảnh không? |
| Edge purge/invalidation lag | Cập nhật có lan kịp nhiều PoPs không? |
| Redis/Caffeine L1/L2 hit rates | Tầng server còn có tác dụng không? |
| Security/leak tests | Cache HIT có vượt tenant/user scope không? |

### 25.3. Ví dụ chọn policy dựa trên SLO

| Tình huống | Yêu cầu | Hướng thiết kế |
| --- | --- | --- |
| Ảnh tĩnh công khai | URL đổi khi file đổi | `public` + TTL dài + fingerprint |
| Danh mục public | Có thể cũ tối đa 2 phút | `public` + freshness tối đa phù hợp + purge nếu cần |
| Tài liệu public lớn | Muốn bytes nhỏ, phải kiểm tra cập nhật mỗi lần | `public, no-cache` + ETag |
| Trang profile | Chỉ browser được lưu, stale ≤30s | `private, max-age=30` nếu policy cho phép |
| Response chứa OTP | Không lưu | `no-store` |
| Giá tại lúc thanh toán | Phải xác nhận nguồn/giao dịch | Không dùng cache HIT như quyết định cuối |
| Kết quả phân quyền | Thu hồi cần hiệu lực nhanh | Không rely vào browser/shared cache; auth check đúng boundary |

**Tối ưu HTTP cache phải đi sau kiểm tra đúng dữ liệu và không rò thông tin.**

## 26. Những nhầm lẫn phổ biến

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “`no-cache` nghĩa là cấm lưu body” | Cache có thể lưu nhưng phải revalidate trước reuse |
| “`no-store` bảo đảm xóa mọi bản đã lưu trước đó” | Không có hiệu lực xóa hồi tố; cần purge/cleanup riêng |
| “`private` nghĩa là không cache” | Browser/private cache có thể lưu |
| “`private` nghĩa là mã hóa dữ liệu” | Không, cần TLS/security/storage policy riêng |
| “`public` nghĩa là mọi người có quyền truy cập” | Không, chỉ mở shared caching khi các quy tắc khác cho phép |
| “`public` buộc CDN phải cache” | Provider vẫn có policy, capacity, header và method constraints |
| “Authorization header chắc chắn cấm mọi shared caching” | Có những chỉ thị phản hồi tạo ngoại lệ; phải thiết kế thận trọng |
| “Set-Cookie tự làm response không cache trên mọi CDN” | Không nên tin như một bảo đảm phổ quát |
| “`max-age=0` giống `no-store`” | Cái đầu đặt freshness thấp; cái sau cấm storage |
| “`no-cache` giảm mọi origin QPS” | Revalidation thường vẫn tạo requests tới origin |
| “ETag luôn làm DB không phải đọc” | Phải xem ETag được tính thế nào |
| “304 có body JSON mới” | 304 không mang representation body |
| “`Vary` là cơ chế authorization” | Chỉ giúp khớp representation variants |
| “Không có max-age thì không thể cache” | Có heuristic freshness trong một số trường hợp |
| “HTTP private cache tự tách an toàn hai user chung browser profile” | Không được mặc định như vậy |
| “@Cacheable tự đặt Cache-Control” | Spring method cache và HTTP cache độc lập |
| “Cache-Control: no-store tự xóa Redis” | Không tác động server-side cache theo cách đó |
| “CDN purge lập tức xóa browser cache” | Browser cache có policy/TTL riêng |
| “TTL CDN < SLA nên source freshness luôn đúng” | Dữ liệu có thể đã cũ khi CDN populate |
| “Chỉ test controller headers là đủ” | Security filters/CDN có thể thay headers |
| “Cứ thêm public để tăng hit rate” | Có thể gây lộ data, cache poisoning |
| “Age thấp chắc chắn origin DB là mới nhất” | Age là tuổi HTTP response, không biết DB commit mới |

## 27. Checklist triển khai an toàn

Trước khi đưa một response vào HTTP cache, trả lời:

1. **Representation có thật sự công khai không?** Có token/cookie/user-specific fields/PII không?
2. **Ai được phép lưu?** Browser, CDN/shared cache, hay không cache ở HTTP?
3. **Có được reuse không validation không?** Nếu không, chọn `no-cache` và validator phù hợp.
4. **Nếu không được lưu, có gửi `no-store` ở response cuối không?**
5. **Nếu chỉ browser lưu, có `private` và freshness budget đúng không?**
6. **Nếu CDN được lưu, `public` có an toàn với Authorization/Set-Cookie không?**
7. **URL/query/headers nào làm body khác đi?** `Vary` và CDN cache key đã đầy đủ chưa?
8. **Có ETag/Last-Modified đúng representation không?** 304 có thực sự được xử lý?
9. **Status code/method/redirect/error response** có policy rõ chưa?
10. **max-age/s-maxage** có phù hợp với độ mới nguồn và nguy cơ stale không?
11. **Database commit và edge purge** có quy trình rõ chưa? Nếu CDN mất event, có TTL fallback không?
12. **HTTP cache và Caffeine/Redis** có cùng hard freshness contract không?
13. **Bất kỳ user nào có thể nhận nhầm dữ liệu user khác khi cache HIT không?** Đã test hai tài khoản?
14. **Security filter/CDN** có thay header không? Đã kiểm tra wire response chưa?
15. **Browser logout/revocation** có được xử lý ngoài cơ chế HTTP cache không?
16. **Có metrics** về 304, HIT, MISS, BYPASS, origin QPS, bytes, p99 và stale served không?
17. **Có kế hoạch purge/rollback** nếu một response private từng bị public cache nhầm không?
18. **Có test các path lỗi** 401/403/404/500, validators và multi-variant không?
19. **Tài nguyên có fingerprinted URL** nếu muốn `immutable`/TTL rất dài không?
20. **Nếu tắt mọi HTTP cache**, nghiệp vụ vẫn đúng và bảo mật không? Nếu không, xem lại ranh giới dữ liệu và kiểm tra quyền.

## 28. Bài tập tình huống tổng hợp

Một ứng dụng Spring Boot có **Caffeine L1** trong mỗi pod, **Redis L2** dùng chung, API phục vụ qua CDN và browser. Công ty muốn giảm origin QPS nhưng đang thấy ba hiện tượng:

1. Một vài người dùng đôi khi nhận JSON profile của tài khoản khác.
2. Đội ngũ đặt `no-cache` cho danh mục công khai nhưng origin vẫn thấy rất nhiều request, dù network bytes có giảm.
3. Giá public được cập nhật trong DB nhưng CDN vẫn phục vụ bản cũ tới khi TTL hết.

Các endpoint và header hiện tại:

```text
GET /assets/app.45ac.js
  Cache-Control: no-store

GET /catalog/products/SKU-123
  Cache-Control: public, max-age=600
  ETag: "product-v41"

GET /me/profile
  Cache-Control: public, max-age=300
  Authorization: Bearer <token>

GET /me/billing
  Cache-Control: private, max-age=3600

GET /public/config
  Cache-Control: no-cache
  ETag: "config-v12"

GET /catalog/search?sort=price&currency=USD
  Cache-Control: public, max-age=120
  CDN cache key hiện chỉ dùng URL path, bỏ query parameters.
```

### 28.1. Câu hỏi

1. Trong bốn chỉ thị `no-cache`, `no-store`, `private`, `public`, chỉ thị nào **cho phép lưu nhưng buộc revalidate trước reuse**?
2. Chỉ thị nào **cấm HTTP cache lưu response** và có tự xóa entry cũ đã lưu không?
3. Nếu `/me/profile` dùng `public, max-age=300`, rủi ro chính là gì? Vì sao Authorization không đủ để kết luận an toàn?
4. Nếu muốn browser có thể lưu profile tối đa 30 giây, nhưng CDN không lưu, chọn header nào? Có cần xem xét logout/revocation không?
5. Nếu `/me/billing` thực sự nhạy cảm và không cho lưu trên thiết bị, `private, max-age=3600` có phù hợp không? Header nào an toàn hơn?
6. Vì sao `/assets/app.45ac.js` có thể cân nhắc `public, max-age=31536000, immutable` nếu URL thay đổi khi bytes thay đổi?
7. Với `/public/config` và ETag không đổi, browser thường gửi conditional header nào? Origin trả status nào?
8. Nếu origin trả `304`, nó có giảm số HTTP requests tới origin hay chủ yếu giảm representation bytes? Còn phụ thuộc gì để giảm DB query?
9. `public, max-age=600` cho product giá có tự bảo đảm giá mới ngay sau DB commit không?
10. Nếu hard freshness SLA là 60 giây, `max-age=600` có thể gây vấn đề gì nếu không purge?
11. Tại sao cache key CDN chỉ dựa path có thể trả giá USD cho request VND?
12. Nêu ít nhất ba biến/headers phải xét khi chọn key/`Vary` cho localized product response.
13. Có thể dùng `Vary: Cookie` để biến mọi response cá nhân hóa thành shared cache an toàn không? Vì sao?
14. `Cache-Control: max-age=0` có giống `no-store` không?
15. `Cache-Control: private, no-cache` có cho browser lưu body không? CDN có được lưu không?
16. Nếu server chuyển `/me/profile` từ public sang no-store, cần làm gì với bản đã nằm ở CDN?
17. Nếu Caffeine/Redis đang giữ snapshot giá v41, controller gửi `no-cache` nhưng ETag vẫn tạo từ v41, response có chắc mới không?
18. Vì sao `@Cacheable` của Spring không tự gửi `Cache-Control: private` cho HTTP response?
19. Khi request có `Cache-Control: no-cache`, cache có nhất thiết xóa entry không?
20. Nêu tám metrics/tests để xác minh giải pháp mới giảm origin load, không lộ dữ liệu và không phục vụ stale vượt SLO.

### 28.2. Gợi ý đối chiếu

1. **`no-cache`**; lưu được nhưng phải successful validation trước khi reuse.
2. **`no-store`**; không xóa hồi tố, cần purge/cleanup và xử lý incident nếu leak.
3. Shared cache có thể giữ/serving dữ liệu riêng user A cho B; `public` có thể tạo ngoại lệ shared caching ngay cả với Authorization.
4. **`private, max-age=30`** nếu chính sách cho phép lưu browser; cần phân tích logout/revoke. Với rủi ro cao có thể chọn `no-store`.
5. Không nếu policy cấm lưu; chọn **`no-store`**.
6. Content-addressed URL làm tài nguyên bất biến tại URL; dài TTL tăng CDN/browser hits nhưng HTML entrypoint vẫn cần refresh.
7. `If-None-Match: "config-v12"`; nếu không đổi origin trả **`304 Not Modified`**.
8. Vẫn có revalidation request tới origin; giảm body/network bytes. Giảm DB query phụ thuộc cách tính validator rẻ.
9. Không. Shared cache có thể giữ fresh entry cũ tới deadline; cần purge/revalidation/versioning.
10. Có thể phục vụ v cũ tối đa tới 600 giây và vượt hard freshness 60 giây nếu không có invalidation.
11. USD và VND cùng path nhưng representation khác; CDN key thiếu `currency`, gây cache key confusion.
12. Tenant nếu có, locale/Accept-Language, currency, Accept-Encoding, media type, visibility scope hoặc URL params ảnh hưởng body.
13. Không mặc định. Cardinality/credential semantics/CDN config và security boundaries vẫn có thể sai; nên tách public/private.
14. Không. `max-age=0` làm stale gần ngay; body vẫn có thể lưu để revalidate.
15. Browser có thể lưu, phải revalidate; CDN bị `private` cấm lưu.
16. **Purge/invalidate CDN stored objects**, đánh giá leak, kiểm tra header ở edge và cache key.
17. Không. HTTP revalidation với stale origin snapshot vẫn có thể xác nhận sai theo dữ liệu nguồn; phải giữ sourceVersion/freshness ở backend.
18. `@Cacheable` điều khiển cache trong ứng dụng; `ResponseEntity`/HTTP filters/security/CDN quyết định response headers.
19. Không. Nó yêu cầu revalidation trước reuse, không tự purge.
20. Ví dụ: CDN HIT/MISS/BYPASS, origin QPS, 304 rate, bytes transferred, API p95/p99, stale/version lag, edge purge delay, cross-account leak tests, Vary/key correctness, Redis/Caffeine age/TTL, header wire tests.

## Ghi nhớ

**`no-cache`, `no-store`, `private` và `public` không phải bốn mức “độ mạnh của cache”.** Chúng trả lời các câu hỏi khác nhau: **`no-cache` cho phép lưu nhưng buộc revalidate trước khi tái sử dụng; `no-store` yêu cầu không lưu; `private` cho phép cache riêng như browser nhưng cấm shared cache; `public` cho phép shared cache lưu nếu các điều kiện khác phù hợp.** `max-age`/`s-maxage` quyết định freshness, `ETag`/`Last-Modified` giúp conditional request và 304, còn `Vary`/cache key giúp tránh nhầm representation. **Không dùng `public` cho dữ liệu user-specific khi chưa chứng minh security scope**, không nhầm `private` với `no-store`, và không coi ETag/304 là bằng chứng database đã mới. Trong hệ thống có **browser → CDN → Spring → Caffeine → Redis → nguồn**, từng tầng có TTL/invalidation riêng; cần sourceVersion, hard freshness, purge/event khi thay đổi và metrics về **origin QPS, bytes, p95/p99, stale served, privacy leaks**. Đặt tính đúng đắn và bảo mật lên trước hit rate để cache thực sự giảm độ trễ **mà không đánh đổi dữ liệu người dùng**.
