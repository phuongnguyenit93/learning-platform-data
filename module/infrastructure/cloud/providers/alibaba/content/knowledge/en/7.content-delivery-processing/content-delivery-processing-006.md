# Tối ưu tăng tốc nội dung tĩnh và nội dung động

## 1. Vì sao cần tách hai loại nội dung?

Một website thương mại điện tử có thể trả về ảnh sản phẩm, CSS, JavaScript, trang giới thiệu, danh sách sản phẩm, giá tồn kho theo thời gian thực và thông tin giỏ hàng của từng người. Những nội dung này khác nhau về **tần suất thay đổi**, **quyền truy cập**, **khả năng dùng chung** và **độ trễ chấp nhận được**. Nếu mọi yêu cầu đều được chuyển về máy chủ ứng dụng, người dùng ở xa origin sẽ chịu thêm round-trip, còn ECS hoặc ALB và cơ sở dữ liệu phải xử lý nhiều lưu lượng lặp lại. Ngược lại, nếu cache nhầm dữ liệu giỏ hàng hoặc giá vừa thay đổi, hệ thống có thể trả thông tin sai hoặc làm lộ dữ liệu riêng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện, đồng thời thiết kế hệ thống an toàn, mở rộng được, có giám sát và kiểm soát chi phí. Bài thuộc chương **Phân phối và xử lý nội dung** này giải thích cách lựa chọn và tối ưu **Alibaba Cloud CDN, Dynamic Content Delivery Network (DCDN) và Edge Security Acceleration (ESA)** theo tính chất nội dung, kết hợp với OSS, ALB/ECS hoặc backend API khi cần.

Sau bài học, người học có thể:

- Phân biệt nội dung **tĩnh**, **động có thể chia sẻ** và **động cá nhân hóa**; xác định yêu cầu nào an toàn để cache.
- Giải thích luồng **client → edge point of presence (POP) → origin** và khác biệt giữa cache acceleration với dynamic route/transport acceleration.
- Thiết kế TTL, `Cache-Control`, `ETag`, cache key, purge/prefetch và chiến lược version hóa tài nguyên.
- Cấu hình phân phối ảnh/CSS/JS từ OSS và xử lý API Spring Boot từ ALB/ECS qua edge mà không cache dữ liệu nhạy cảm.
- Đo latency, TTFB, cache hit ratio, byte hit ratio, origin load, lỗi và chi phí trước/sau tối ưu.
- Lập kế hoạch rollout, kiểm thử và xử lý sự cố cache sai, nội dung cũ, origin lỗi hoặc tăng chi phí.

## 2. Phân loại nội dung theo đặc tính, không chỉ theo phần mở rộng

| Loại | Ví dụ | Có thể cache tại edge? | Chiến lược điển hình |
|---|---|---|---|
**Tĩnh, có version** | `/assets/app.a1b2c3.js`, ảnh có hash | Có, nếu tài nguyên công khai và bất biến | TTL dài, tên có hash, cache tại browser và POP |
**Tĩnh nhưng cùng tên có thể thay đổi** | `/logo.png`, `/manual.pdf` | Có, với chính sách freshness | TTL hợp lý, purge khi xuất bản |
**Động công khai, ít thay đổi** | Danh mục sản phẩm, bài viết mới | Có điều kiện, nếu cùng response cho mọi client | TTL ngắn, key đúng, chủ động invalidation khi cập nhật |
**Động theo khu vực/ngôn ngữ** | Giá theo quốc gia, content theo locale | Có nếu phân vùng cache chính xác và cho phép công khai | Cache key bao gồm biến thể đáng tin cậy, TTL ngắn |
**Động riêng cho người dùng** | Hồ sơ, giỏ hàng, lịch sử đặt hàng | Mặc định **không cache chia sẻ** | Bypass edge cache, `Cache-Control: private/no-store` theo yêu cầu |
**Giao dịch/thay đổi trạng thái** | `POST /orders`, thanh toán, đổi mật khẩu | Không cache response chung theo mặc định | Đi origin, xác thực, idempotency, bảo vệ chống lặp |
**Streaming/WebSocket/gRPC** | Chat realtime, luồng thông báo | Không xử lý bằng cách cache file HTTP thông thường | Kết nối liên tục/transport optimization nếu sản phẩm hỗ trợ |

**Tĩnh** không đồng nghĩa **không bao giờ thay đổi**. Một tệp JavaScript có thể cập nhật mỗi lần deploy nhưng vẫn là tài nguyên tĩnh. **Động** không đồng nghĩa **luôn không thể cache**: một trang danh mục được dựng từ database nhưng có cùng kết quả cho hàng triệu người vẫn có thể cache ngắn hạn nếu thiết kế nghiệp vụ cho phép.

Quyết định đầu tiên cần trả lời là **response này có chứa dữ liệu được cá nhân hóa hoặc phụ thuộc quyền truy cập không?** Nếu có, mặc định bypass shared cache cho đến khi có chứng minh và ràng buộc cache key/authorization an toàn.

## 3. Kiến trúc phân phối nội dung trên Alibaba Cloud

### 3.1. Mô hình hai origin: OSS và backend động

```mermaid
flowchart TB
    USERS["Người dùng web / mobile nhiều khu vực"]
    DNS["DNS: static.example.com / api.example.com"]
    EDGE["CDN / DCDN / ESA edge POPs"]
    CACHE{"Phân loại request và chính sách cache"}
    OSS[("OSS bucket: ảnh, CSS, JS, tệp")]
    ALB["ALB / điểm vào API"]
    APP["Spring Boot trên ECS / ACK / SAE"]
    DB[("RDS / cache / queue")]

    USERS --> DNS --> EDGE --> CACHE
    CACHE -- "HIT: tài nguyên public" --> USERS
    CACHE -- "MISS: static" --> OSS
    OSS --> CACHE
    CACHE -- "Dynamic / bypass" --> ALB --> APP --> DB
    DB --> APP --> ALB --> CACHE
    CACHE --> USERS
```

Sơ đồ thể hiện **hai luồng logic**; một request cụ thể chỉ đi theo nhánh phù hợp. Có thể cấu hình hai tên miền và hai sản phẩm riêng biệt hoặc dùng ESA/DCDN theo khả năng của từng gói và rule. Không mặc định mọi edge sản phẩm Alibaba Cloud hỗ trợ mọi loại origin, giao thức, cache key và gói bảo mật như nhau.

**Static flow:**

1. Client resolve hostname phân phối tĩnh; hệ thống DNS/edge đưa request tới POP phù hợp.
2. Nếu POP có bản hợp lệ (cache HIT), trả file tại edge, giảm đường về origin.
3. Nếu MISS hoặc EXPIRED, POP yêu cầu object từ OSS/origin, cache theo chính sách rồi trả về client.
4. Những lần sau có thể được phục vụ từ POP trong thời gian TTL; browser cũng có thể cache riêng.

**Dynamic flow:**

1. Client gọi API với dữ liệu có thể thay đổi theo user hoặc thời điểm.
2. Edge xác định yêu cầu thuộc nhóm bypass cache hoặc dynamic acceleration.
3. ESA/DCDN (nếu được bật và hỗ trợ) chọn đường truyền/định tuyến tối ưu về origin; backend vẫn phải xử lý và trả dữ liệu mới.
4. Edge chuyển kết quả về client mà không lưu vào shared cache khi policy yêu cầu.

### 3.2. Phân biệt edge, origin và database

| Lớp | Trách nhiệm | Không nên nhầm với |
|---|---|---|
Browser cache | Lưu tài nguyên ở thiết bị người dùng theo header | POP cache dùng chung cho nhiều người |
Edge POP cache | Phục vụ bản sao tài nguyên có thể chia sẻ gần người dùng | Database hoặc nguồn dữ liệu chính |
Dynamic acceleration | Chọn đường truyền/transport tốt hơn cho request cần tới origin | Tạo bản sao kết quả nghiệp vụ không được phép cache |
OSS origin | Lưu object tĩnh và metadata | Máy chủ chạy transaction/logic nghiệp vụ |
ALB + backend | Xử lý API/HTTP, xác thực, dữ liệu thay đổi | POP chỉ có vai trò truyền tải/cache theo policy |
RDS/Redis | Nguồn dữ liệu giao dịch và cache ứng dụng | Edge cache công khai |

Không coi CDN/ESA là một bản backup bền vững: POP có thể evict tài nguyên hoặc mất cache; origin và quy trình backup vẫn phải tồn tại.

## 4. Chọn dịch vụ phù hợp: CDN, DCDN hay ESA

### 4.1. Định hướng quyết định

| Sản phẩm / phương án | Phù hợp nhất khi | Cần đánh giá |
|---|---|---|
**Alibaba Cloud CDN** | Phần lớn lưu lượng là file tĩnh có thể cache, origin từ OSS/web server | TTL, cache rules, origin pull, băng thông, purge/prefetch |
**Dynamic Content Delivery Network (DCDN)** | Cần tăng tốc cả file tĩnh và request động qua đường mạng được tối ưu | Dynamic acceleration, rule phân loại request, request fee, origin routing |
**Edge Security Acceleration (ESA)** | Cần edge acceleration kết hợp cache, dynamic routing và các chính sách bảo mật/rule hiện đại | Gói sản phẩm, vùng tăng tốc, cache eligibility, rule quota, WAF/bot/transport features |
**CDN riêng cho static + ALB trực tiếp cho API** | Cần đơn giản hóa lần triển khai đầu, API chủ yếu phục vụ vùng gần origin | API ở xa vẫn có RTT; phải vận hành hai hostname/cấu hình |
**Global Accelerator hoặc thay đổi vị trí origin** | Độ trễ mạng và địa lý là điểm nghẽn chính của dịch vụ không cache được | Loại ứng dụng, TCP/UDP/HTTP, khả năng hỗ trợ và chi phí |

Về nguyên tắc, **CDN thông thường tối ưu tài nguyên tĩnh qua cache**, còn **DCDN/ESA bổ sung khả năng tối ưu luồng động về origin** và các chức năng theo cấu hình sản phẩm. ESA là sản phẩm có các quy tắc cache, origin, network optimization và security; không nên áp đặt mặc định rằng mọi tính năng đều có trong mọi plan hoặc mọi region.

### 4.2. Quy trình ra quyết định

```mermaid
flowchart TD
    REQ["Một nhóm request cần tối ưu"]
    SAFE{"Có thể chia sẻ response cho mọi client trong cùng cache key?"}
    STATIC{"Dữ liệu thay đổi ít và có freshness rõ ràng?"}
    CACHE["Cache tại POP: TTL + key + invalidation"]
    DYNAMIC["Bypass shared cache; tối ưu đường về origin"]
    GEO{"User xa origin gây RTT/transport cao?"}
    ESA["Đánh giá DCDN / ESA dynamic acceleration"]
    ORIGIN["Tối ưu backend / DB / ALB và code"]
    REQ --> SAFE
    SAFE -- "Có" --> STATIC
    STATIC -- "Có / có giới hạn" --> CACHE
    STATIC -- "Không" --> DYNAMIC
    SAFE -- "Không" --> DYNAMIC
    DYNAMIC --> GEO
    GEO -- "Có" --> ESA
    GEO -- "Không hoặc chưa rõ" --> ORIGIN
    ESA --> ORIGIN
```

Mô hình này không loại bỏ cache ở application/database: một endpoint dynamic có thể không cache tại edge nhưng vẫn dùng Redis ở backend khi tính nhất quán và bảo mật cho phép.

## 5. Hiểu HIT, MISS, EXPIRED, BYPASS và origin fetch

### 5.1. Vòng đời một tài nguyên trong POP

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge POP
    participant O as Origin OSS / API
    C->>E: GET /assets/app.a1b2c3.js
    E->>E: Tra cache key và TTL
    alt Có bản hợp lệ (HIT)
        E-->>C: 200 từ cache
    else Không có / đã hết hạn (MISS hoặc EXPIRED)
        E->>O: GET object, có thể kèm điều kiện revalidation
        O-->>E: 200 / 304 tùy ngữ cảnh, cache headers
        E->>E: Lưu hoặc cập nhật bản cache nếu được phép
        E-->>C: Response
    end
```

Trong các sản phẩm Alibaba Cloud, cache status có thể hiển thị các trạng thái như `HIT`, `MISS`, `EXPIRED`, `BYPASS`, `DYNAMIC` tùy dịch vụ và cách ghi log:

- **HIT:** POP đang có bản hợp lệ, trả từ edge.
- **MISS:** POP chưa có tài nguyên; phải về origin hoặc tầng cache phía sau.
- **EXPIRED:** bản cache đã quá TTL, cần fetch hoặc revalidate.
- **BYPASS:** rule/chính sách bỏ qua cache để lấy response trực tiếp.
- **DYNAMIC:** nội dung được phân loại luồng động, đi origin theo cơ chế acceleration.

Một request có thể trải qua nhiều tầng cache (browser, POP L1, POP L2). Do đó “MISS tại một POP” không nhất thiết tương đương “request chắc chắn tới máy chủ origin”. Đọc log đúng tầng trước khi kết luận.

### 5.2. Vì sao tỷ lệ HIT quan trọng?

Đặt:

```text
Request cache-hit ratio = số request HIT / tổng request cache-eligible
Origin request reduction ≈ tổng cache-eligible requests - số lần phải về origin
```

Ví dụ minh họa: một triệu lượt tải tệp tĩnh với **80% HIT ở edge** thì ước tính tối đa khoảng **200.000 lượt MISS/EXPIRED cần xử lý phía sau cache**; số request thật sự tới origin có thể ít hơn nhờ tầng L2, coalescing hoặc tăng bởi prefetch/revalidate. Không áp công thức này máy móc cho toàn bộ HTTP traffic, vì request động bypass không thuộc mẫu đo cache-eligible.

**Byte hit ratio** khác request hit ratio: nếu 90% request nhỏ đều HIT nhưng một file video lớn liên tục MISS, số byte đi origin vẫn có thể rất cao. Luôn theo dõi cả **request-hit** và **byte-hit**.

## 6. HTTP caching: chỉ dẫn từ origin và rule tại edge

### 6.1. Header quan trọng

| Header | Ý nghĩa điển hình | Lưu ý thực hành |
|---|---|---|
`Cache-Control: public` | Response được phép chia sẻ ở cache trung gian theo ngữ nghĩa HTTP | Chỉ dùng với dữ liệu thực sự public |
`Cache-Control: private` | Chỉ dành cho cache riêng của client, không shared cache | Cân nhắc thêm `no-store` cho dữ liệu nhạy cảm |
`Cache-Control: no-store` | Không lưu bản response ở cache tuân thủ chỉ dẫn | Phù hợp thông tin nhạy cảm / token |
`Cache-Control: no-cache` | Có thể lưu nhưng phải revalidate trước khi dùng lại | **Không đồng nghĩa** với `no-store` |
`Cache-Control: max-age=300` | Freshness 300 giây ở cache HTTP áp dụng | Edge có thể có override theo cấu hình sản phẩm |
`Cache-Control: s-maxage=60` | Freshness cho shared cache, ưu tiên so với `max-age` theo HTTP | Cần kiểm tra edge có honor origin TTL |
`Cache-Control: immutable` | Tài nguyên không thay đổi trong lifetime dự kiến | Dùng với file đã gắn version/hash |
`ETag` | Mã xác nhận phiên bản đại diện của resource | Hữu ích cho revalidation `If-None-Match` |
`Last-Modified` | Thời điểm sửa tài nguyên | Cho phép request điều kiện `If-Modified-Since` |
`Vary` | Khai báo request header ảnh hưởng representation | Không coi đây là bảo đảm tùy sản phẩm edge tự thêm mọi biến thể vào cache key |

Các chỉ dẫn `stale-while-revalidate`, `stale-if-error` có thể nâng trải nghiệm khi origin chậm, nhưng **khả năng áp dụng khác nhau theo CDN/ESA và rule**. Chỉ bật phục vụ bản cũ với dữ liệu mà nghiệp vụ cho phép; không dùng cho số dư tài khoản, quyền truy cập hoặc giá thanh toán cần nhất quán.

### 6.2. Ba ví dụ response

**Tệp JS có hash:**

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-sha256-example"
```

**Danh mục công khai có thể trễ tối đa một phút (giả định nghiệp vụ):**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=60
ETag: "catalog-revision-184"
```

**Thông tin giỏ hàng cá nhân:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
```

Các response là mẫu **hành vi HTTP** để hiểu, không phải lời đảm bảo mặc định Alibaba Cloud CDN/ESA sẽ áp dụng header y nguyên. Trong Alibaba Cloud CDN, **rule cache expiration**, lựa chọn **Honor Origin TTL** và chính sách **Ignore Origin No-Cache Header** có thứ tự hiệu lực riêng. Không bật chức năng bỏ qua `no-store` hoặc ép cache cho API cá nhân hóa.

## 7. Cache key: đúng biến thể, tránh phân mảnh và rò rỉ

Cache key quyết định những request nào được phép dùng chung bản response. Phổ biến key dựa trên host, path và query string; một số sản phẩm cho cấu hình thêm query/header/cookie. Cache key thiếu biến thể quan trọng có thể làm **trả sai nội dung**, còn key quá chi tiết có thể làm cache hit rất thấp.

### 7.1. Những biến thể thường gặp

| URL/request | Cách xem xét key | Nguy cơ nếu cấu hình sai |
|---|---|---|
`/assets/app.a1b2c3.js` | Host + path, hash trong filename đủ phân biệt bản | Nếu cùng tên bị ghi đè mà TTL dài: stale asset |
`/product/42?ref=ad1` | Nếu `ref` chỉ để tracking, cân nhắc bỏ khỏi key | Giữ mọi `ref` tạo hàng nghìn bản giống nhau |
`/image/42?w=320&fmt=webp` | Phải giữ hoặc chuẩn hóa tham số ảnh ảnh hưởng bytes trả về | Bỏ `w`/`fmt` làm trả sai kích thước/định dạng |
`/catalog?lang=vi` | Giữ locale nếu response khác nhau | Người dùng nhận sai ngôn ngữ |
`/pricing?region=...` | Đảm bảo region là biến thể do server/edge xác định đáng tin cậy | Sai giá theo khu vực |
`/me` với `Authorization` hoặc cookie đăng nhập | Bypass shared cache | Rò dữ liệu người dùng nếu bỏ cookie/header khỏi key |

### 7.2. Quy trình thiết kế cache key

1. Liệt kê mọi yếu tố có thể thay đổi response: URL, query, header, cookie, quyền, locale, loại thiết bị, session.
2. Chỉ cache các nhóm request có thể chứng minh **mọi client cùng key đều được xem cùng nội dung**.
3. Chỉ bỏ qua tham số tracking khi chắc chắn không ảnh hưởng dữ liệu, redirect, auth hoặc ký URL.
4. Giảm độ đa dạng không cần thiết: canonicalize query theo rule hỗ trợ, dùng tên file có hash.
5. Với tài nguyên dùng chữ ký URL, phân biệt tham số auth với biến thể nội dung; **không bỏ chữ ký khỏi kiểm tra quyền** chỉ để tăng HIT.
6. Kiểm thử response giữa các user/role/locale trước khi bật rule production.

**Cảnh báo bảo mật:** `Vary: Cookie` không phải lá chắn tuyệt đối cho mọi cấu hình edge. Cần xem chính xác cách Alibaba Cloud CDN/ESA tạo cache key và có cho phép bypass theo `Cookie`, `Authorization` hay không; dữ liệu riêng nên mặc định đi origin.

## 8. Thiết kế TTL: độ tươi, mức chịu tải và chi phí

TTL là một đánh đổi. TTL quá ngắn làm nhiều MISS; TTL quá dài có thể phát nội dung cũ. Chọn TTL theo **tốc độ thay đổi** và **hậu quả nếu stale**, không chỉ theo loại file.

| Nhóm tài nguyên | TTL ví dụ để thảo luận | Điều kiện |
|---|---|---|
JS/CSS có content hash | 1 năm ở browser/POP nếu sản phẩm hỗ trợ | Tên mới khi deploy, không ghi đè nội dung cùng URL |
Ảnh sản phẩm URL có version | Vài tuần đến vài tháng | Quy tắc update URL khi ảnh đổi |
Logo/tệp cùng URL thay đổi | Vài giờ hoặc ngày | Quy trình purge/revalidate sau publish |
Danh mục công khai | 30–120 giây | Chấp nhận độ trễ cập nhật, có invalidation |
Tin tức/bài viết | Vài phút hoặc giờ | Tùy tần suất biên tập |
Giá tại bước checkout, tồn kho chốt đơn | 0 ở shared cache nếu tính đúng thời gian thực là bắt buộc | Origin/DB là nguồn sự thật |
`/me`, `/orders/{id}`, OTP/token | Không shared cache | Dữ liệu cá nhân và nhạy cảm |

Các giá trị trên là **ví dụ thiết kế**, không phải thời hạn mặc định của Alibaba Cloud. Khi đặt TTL phải xét riêng:

- **Browser TTL:** cache trong thiết bị; thay edge rule chưa chắc xóa được browser cache đang còn fresh.
- **Edge TTL:** bản tại POP của CDN/ESA; có thể khác origin `Cache-Control` do cấu hình.
- **Negative cache:** phản hồi 404/5xx có thể bị cache theo rule/status-code TTL; phải kiểm soát tránh lỗi lâu dài sau khôi phục.
- **Tiered cache:** L1/L2 có trạng thái và yêu cầu fetch khác nhau.

Với thông tin cập nhật gấp, version URL thường đáng tin cậy hơn cố gắng xóa hết mọi browser/edge cache. Với URL ổn định bắt buộc, cần quy trình purge sau thay đổi.

## 9. Version hóa, purge, prefetch và tránh cache stampede

### 9.1. Immutable assets và rolling deploy

Giả sử trang HTML `index.html` tham chiếu `/assets/app.9d37.js`. Lần release sau tạo `/assets/app.a8f0.js`. Tệp cũ được giữ trong OSS đủ lâu cho client đã tải HTML cũ; tệp mới có URL khác nên có thể cache TTL rất dài. Ngược lại, `index.html` có thể đặt TTL ngắn hoặc revalidate để trỏ tới asset mới.

```text
Build A: index.html -> app.9d37.js
Build B: index.html -> app.a8f0.js

Cache policy:
  /assets/*.<hash>.js     -> TTL dài + immutable
  /index.html             -> TTL ngắn / revalidation
```

Không xóa ngay toàn bộ asset của bản trước khi còn client, service worker hoặc rollback cần dùng.

### 9.2. Purge/invalidate và prefetch

- **Purge** làm bản cache hết hiệu lực hoặc bị loại bỏ để request mới lấy nội dung cập nhật từ origin theo semantics sản phẩm.
- **Prefetch** chủ động kéo nội dung tới cache để giảm origin load khi mở sự kiện/campaign.
- Với **Alibaba Cloud CDN**, tài liệu hiện hành cho biết prefetch thường chủ yếu điền dữ liệu vào tầng cache **L2**, không có nghĩa file chắc chắn đã có trên **mọi L1 POP** và mọi người dùng sẽ HIT ngay.
- Purge/prefetch có quota, tốc độ lan truyền và giới hạn URL/thư mục riêng. Prefetch một URL không tự được coi là quy trình phát hành toàn bộ website.

Quy trình release an toàn:

1. Upload tài nguyên mới vào OSS/origin, xác thực quyền đọc hợp lệ.
2. Xác minh URL mới, checksum, MIME type, CORS/TLS.
3. Prefetch những tệp quan trọng nếu cần chuẩn bị campaign; theo dõi trạng thái tác vụ.
4. Publish HTML/manifest trỏ tới URL có version mới.
5. Purge URL **cùng tên** nếu nội dung buộc phải thay đổi tại chỗ.
6. Theo dõi MISS tăng, origin traffic, lỗi 404/5xx và rollback link/manifest khi cần.

### 9.3. Chống stampede khi tài nguyên hết hạn đồng loạt

Nếu một video/ảnh cực phổ biến hết TTL đúng lúc nhiều người truy cập, origin có thể bị dồn nhiều MISS. Các biện pháp gồm **hợp nhất request trùng (request coalescing) khi tính năng hỗ trợ**, cache phân tầng, prefetch trước sự kiện, TTL dài cho asset bất biến và rải thời điểm invalidation. Không kích hoạt purge toàn bộ site tùy tiện trước giờ cao điểm.

## 10. Tăng tốc nội dung động khi không thể cache response

Một yêu cầu như `GET /api/me` phải tới origin để xác thực và lấy dữ liệu đúng người. Khi client cách xa trung tâm dữ liệu, độ trễ gồm các bước DNS, thiết lập TCP/TLS, đường mạng, thời gian xử lý backend và truyền response. **Dynamic acceleration** tập trung tối ưu đường truyền/connection từ edge tới origin, không nhất thiết lưu response tại POP.

### 10.1. Các nguồn độ trễ cần phân biệt

```text
Thời gian phản hồi client quan sát được
  ≈ DNS / thiết lập kết nối (tùy reuse)
    + thời gian đến edge
    + đường edge ↔ origin (nếu phải đi origin)
    + thời gian xử lý app / database
    + thời gian gửi response
```

Đây là mô hình để phân tích, không phải công thức cộng tuyệt đối cho mọi kết nối (các bước có thể overlap hoặc được reuse).

Dynamic acceleration của DCDN/ESA có thể tận dụng các tuyến mạng được lựa chọn thông minh, kết nối tái sử dụng, tối ưu truyền tải và các tính năng HTTP/HTTPS được hỗ trợ. Nhưng nếu truy vấn RDS mất 3 giây, việc tối ưu đường truyền thêm vài chục mili giây **không chữa được truy vấn kém**. Khi đo độ trễ, tách:

- `TTFB` tại client: thời điểm nhận byte phản hồi đầu tiên.
- `origin response time`: thời gian ứng dụng và upstream xử lý.
- `edge-to-origin connection/RTT`: chi phí truyền giữa POP và origin.
- `p95/p99` theo quốc gia, ISP, thiết bị và loại endpoint.

### 10.2. Cấu hình tĩnh/động theo rule

Theo tài liệu Alibaba Cloud DCDN, khi bật **Dynamic Acceleration**, request động được tối ưu đường về origin và tài nguyên tĩnh có thể cache ở POP theo quy tắc. ESA có bộ quy tắc cache eligibility, TTL, origin và network optimization; có thể dùng rule **Bypass Cache** cho API cần dữ liệu mới. Tính năng và thứ tự áp dụng rule phụ thuộc sản phẩm, plan và cấu hình.

Một chiến lược minh họa:

| Match request | Hành vi edge | Lý do |
|---|---|---|
`/assets/*` với URL có hash | Edge cache TTL dài | Bytes bất biến, HIT cao |
`/media/public/*` | Cache theo phiên bản / cache key | Ảnh công khai |
`/api/catalog/public` | Cache ngắn khi được nghiệp vụ chấp thuận | Phân phối nhanh cho nhiều user |
`/api/me`, `/api/orders/*` | Bypass shared cache, dynamic acceleration | Cá nhân hóa, riêng tư |
`/checkout/*`, `/payment/*` | Bypass cache; TLS, auth, integrity chặt | Trạng thái giao dịch quan trọng |
`/socket` hoặc streaming | Kiểm tra WebSocket/gRPC support, timeout riêng | Kết nối giữ lâu, không phải file tĩnh |

Không thiết lập rule `/api/* -> cache everything` để “tối ưu nhanh”. **GET cũng có thể chứa nội dung riêng**; method không đủ quyết định cache an toàn.

## 11. Tăng tốc động và thiết kế backend Spring Boot

Một mô hình cho API:

```mermaid
flowchart LR
    CLIENT["Mobile/Web"]
    ESA["DCDN/ESA edge: Dynamic Acceleration"]
    ALB["ALB HTTPS"]
    APP1["Spring Boot A"]
    APP2["Spring Boot B"]
    CACHE[("Redis / Tair app cache")]
    RDS[("RDS")]
    CLIENT --> ESA --> ALB
    ALB --> APP1
    ALB --> APP2
    APP1 --> CACHE
    APP2 --> CACHE
    APP1 --> RDS
    APP2 --> RDS
```

### 11.1. Cache policy theo endpoint trong Spring Boot

Ví dụ Java Spring Boot, dùng `ResponseEntity` để tránh browser/shared cache lưu thông tin người dùng. Đây là ví dụ cấu trúc code; cần xác thực và ủy quyền thực sự qua Spring Security hoặc cơ chế tương đương:

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {
    @GetMapping("/api/me")
    public ResponseEntity<Map<String, String>> currentUser() {
        // Ví dụ giả lập; trong ứng dụng thật, lấy user từ principal đã xác thực.
        Map<String, String> body = Map.of("status", "authenticated-demo");
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

Controller ví dụ **không tự chứng minh** an toàn cho production; endpoint thật phải có auth, kiểm soát dữ liệu trả về và error handling. Các header ứng dụng còn cần được thực thi **nhất quán với rule ở ESA/DCDN** để không bị một edge override làm cache response riêng.

Đối với catalog công khai, có thể trả `Cache-Control: public` cùng TTL có kiểm soát và ETag. Tuy nhiên, trước khi cache, phải loại mọi cookie/session/price theo user khỏi response và xác định cách invalidation khi giá hoặc tồn kho thay đổi.

### 11.2. Backend vẫn là nút quyết định độ trễ

Tối ưu query SQL và index, giới hạn connection pool, áp dụng caching ở Tair/Redis, tránh N+1 queries, dùng queue/event cho tác vụ không bắt buộc đồng bộ. Nếu p95 tăng theo số request và CPU/RDS đạt ngưỡng, thêm edge routing không giải quyết được năng lực origin. Nếu p95 chỉ kém tại địa lý xa và origin time thấp, dynamic acceleration đáng thử nghiệm.

## 12. OSS làm origin cho nội dung tĩnh

**Object Storage Service (OSS)** phù hợp chứa ảnh, file CSS/JS, tài liệu, ảnh được xử lý hoặc bản xuất dữ liệu. Khi kết hợp CDN/ESA, cần thiết kế riêng quyền đọc origin, cache TTL, MIME type, custom domain và quy trình cập nhật.

### 12.1. Một cấu trúc object key gợi ý

```text
oss://commerce-static/
  assets/releases/2026-11-29/app.a1b2c3.js
  assets/releases/2026-11-29/site.d4e5f6.css
  images/products/42/main.v3.webp
  images/products/42/thumb-320.v3.webp
  docs/public/guide.v2.pdf
```

Với URL chứa hash hoặc version, mỗi lần cập nhật tạo key mới; giữ bản cũ đủ lâu cho rollback. Tên object trong ví dụ mang tính minh họa, không phải đường dẫn OSS endpoint thực.

### 12.2. Origin access và bảo vệ bucket

Không mặc định phải bật bucket public-read chỉ vì dùng CDN. Hãy xem **cơ chế private origin access/ủy quyền truy cập OSS** được dịch vụ CDN/ESA và vùng triển khai hỗ trợ, đồng thời kiểm tra cách ký request đến origin, bucket policy và quyền RAM liên quan. Nếu dùng direct OSS origin công khai, chấp nhận rằng người dùng có thể bỏ qua CDN và truy cập object theo quyền bucket; cần đánh giá hotlinking và truy cập trực tiếp.

Những điểm cần kiểm tra:

- **Origin hostname và protocol:** xác định Host header, HTTPS back-to-origin, SNI và certificate; cấu hình sai thường gây 403/404/TLS mismatch.
- **MIME type và Cache-Control metadata:** `image/webp`, `application/javascript`, `text/css` đúng để browser xử lý.
- **CORS:** nếu frontend ở hostname khác, quy tắc origin/method/header phải cho phép use case; CORS không phải cơ chế xác thực.
- **Signed URL / token auth:** dùng cho file private; hạn chế TTL và scope, bảo đảm cache không phát tệp riêng cho người không có quyền.
- **Byte-range request:** tệp video/installer lớn có thể cần Range/206; kiểm tra edge và origin hỗ trợ cách cache segment theo sản phẩm.
- **Lifecycle/cost:** tệp cũ có thể giữ theo chính sách rồi dọn khi an toàn; object request và egress từ OSS cũng ảnh hưởng chi phí.

## 13. Ảnh, video và nội dung đa phương tiện

### 13.1. Ảnh là nguồn tối ưu hóa lớn

Đối với trang catalog, ảnh thường chiếm đa số dữ liệu download. Các kỹ thuật giảm latency và byte:

1. Tạo nhiều kích thước cần thiết (thumbnail, card, detail) thay vì gửi ảnh gốc lớn rồi thu nhỏ bằng CSS.
2. Dùng định dạng phù hợp như WebP/AVIF nếu pipeline, browser và dịch vụ xử lý ảnh hỗ trợ; có phương án fallback.
3. Tối ưu chất lượng nén theo trải nghiệm, tránh giảm nét quá mức đối với sản phẩm quan trọng.
4. Chọn cache key có kích thước/định dạng đúng; không để `?width=320` và `?width=1600` dùng cùng object.
5. Với ảnh public đã version, cache dài; thay URL khi thay nội dung.
6. Lazy-load ảnh ngoài viewport và chỉ preload tài nguyên quan trọng của trang đầu.

Tính năng xử lý ảnh trực tiếp ở OSS/edge phụ thuộc sản phẩm và cách tính phí; với lưu lượng lớn hãy so sánh xử lý on-demand và tạo trước biến thể ảnh. Nếu tạo không giới hạn kích cỡ từ query, attacker có thể ép sinh vô số biến thể gây tốn chi phí/cache fragmentation.

### 13.2. Video lớn và file tải về

Video/file lớn cần chú ý **Range requests**, `206 Partial Content`, kích thước segment, loại nội dung và byte hit ratio. Không prefetch hàng nghìn file lớn ngay trước sự kiện nếu origin/chi phí không chịu được. Với streaming HLS/DASH, manifest thường cập nhật nhanh hơn segment; đặt TTL khác nhau giữa playlist và chunk, tránh cache live playlist quá lâu.

## 14. TLS, DNS, protocol và đường về origin

Tăng tốc nội dung là **chuỗi kết nối**: client ↔ edge và edge ↔ origin. Nếu một đoạn bị sai TLS hoặc DNS, hệ thống sẽ lỗi dù cache rule đúng.

### 14.1. Cấu hình domain

Ví dụ:

```text
static.example.com
  -> CNAME của CDN/ESA theo cấu hình được cấp
  -> OSS origin (HTTPS hoặc cơ chế hợp lệ)

api.example.com
  -> CNAME của DCDN/ESA theo cấu hình được cấp
  -> ALB / Spring Boot origin (HTTPS)
```

Đây là tên miền ví dụ; đường triển khai thực tế cần có DNS được cấp quyền, xác minh domain ownership và certificate hợp lệ. Khi dùng CNAME do sản phẩm cấp, không hard-code POP IP hoặc coi origin IP là endpoint public lâu dài.

### 14.2. Những mục dễ sai

| Lớp | Câu hỏi | Dấu hiệu sai cấu hình |
|---|---|---|
DNS | Hostname đã trỏ vào đúng edge domain chưa? | Client vẫn tới origin, số edge request bằng 0 |
TLS client ↔ edge | Certificate khớp hostname và chain hợp lệ? | SSL handshake error, browser cảnh báo |
TLS edge ↔ origin | Origin có cert/Host/SNI đúng? | 502/525/526 hoặc mã lỗi SSL tương ứng từng sản phẩm |
HTTP version | Hỗ trợ HTTP/2, HTTP/3/QUIC ở client edge? | Một mạng/thiết bị bị lỗi, có thể fallback |
Connection reuse | Giữa edge và origin có keep-alive phù hợp? | Nhiều handshake, p95 cao |
Compression | Gzip/Brotli theo khả năng hỗ trợ? | JS/CSS/JSON gửi bytes lớn |
Redirect | HTTP→HTTPS, canonical host có loop không? | 301/302 vòng lặp |
Origin path rewrite | Rule có giữ path và query cần thiết? | 404 từ origin hoặc lệch signature |

Không mặc định bật HTTP/3 luôn tốt hơn mọi mạng. Cần đo lỗi và p95 theo ISP/browser; giữ cơ chế fallback phù hợp. Compression với dữ liệu nhạy cảm đi cùng secret trong cùng context cần đánh giá nguy cơ side-channel; không bật bừa trên mọi loại response.

## 15. Bảo mật cache và tăng tốc động

Một hệ thống tối ưu nhanh nhưng tiết lộ nội dung riêng cho sai người là thất bại nghiêm trọng. Bảo mật phải được thiết kế cùng cache key và origin authentication.

### 15.1. Những rủi ro chính

| Rủi ro | Ví dụ | Cách phòng ngừa |
|---|---|---|
**Shared-cache data leak** | `/api/me` của user A bị HIT với user B | Bypass shared cache, `private/no-store`, test giữa hai account |
**Cache poisoning** | Request header/query độc hại tạo bản chung sai | Chỉ đưa biến thể hợp lệ vào key; validate Host, header và query |
**Cache deception** | URL nhạy cảm bị diễn giải thành tài nguyên tĩnh | Rule dựa trên route và response semantics, không chỉ extension |
**Signed URL bypass** | Cache file private mà không kiểm quyền cho mỗi lượt | Token auth tại edge hoặc cấu hình private content phù hợp |
**Origin bypass** | Người dùng gọi trực tiếp ECS/OSS bỏ qua WAF/rate limit | Hạn chế truy cập origin từ edge theo tính năng hỗ trợ |
**Hotlink/scraping** | Website khác nhúng ảnh công khai gây nhiều egress | Referer policy/token auth/rate limit tùy use case |
**Purge sai phạm vi** | Purge toàn bộ tài nguyên trước sale | Phân quyền thao tác, approval, prefetch và giới hạn blast radius |
**Stale security response** | Cache trang quyền truy cập hoặc policy cũ | Không cache response nhạy cảm; invalidation phù hợp |

### 15.2. Checklist bảo mật

- API có `Authorization` hoặc session cookie được **bypass** theo chính sách mặc định, trừ trường hợp đã chứng minh cache an toàn.
- Origin chỉ chấp nhận các đường truy cập dự định, với TLS, RAM/bucket policy, secret hoặc cơ chế auth phù hợp.
- WAF/bot protection/rate limiting của ESA (nếu gói hỗ trợ) bổ sung bảo vệ, không thay thế xác thực ứng dụng.
- Chỉ tin IP nguồn/real client IP header do edge tin cậy tạo; cấu hình trusted proxies ở Spring Boot/ALB.
- Log đủ để truy vết request và rule, nhưng không log token URL, cookie, body nhạy cảm hoặc secret origin.
- Có quy trình thu hồi quyền/purge khi nội dung đã công bố sai. Xóa object origin không tự xóa mọi bản edge còn fresh.

## 16. Đo lường hiệu năng: xác định đúng nút thắt

### 16.1. Bộ chỉ số tối thiểu

| Chỉ số | Đo ở đâu? | Ý nghĩa |
|---|---|---|
Edge requests và bandwidth | CDN/ESA analytics | Tổng lưu lượng thực tới POP |
Request HIT ratio | Edge cache analytics | Tỷ lệ response eligible phục vụ từ cache |
Byte HIT ratio / origin egress | Edge + OSS/ALB | Có giảm byte từ origin hay không |
Origin fetch count/rate | Edge/OSS | Hiệu quả cache và chi phí upstream |
TTFB p50/p95/p99 | Browser/RUM, synthetic đa khu vực | Cảm nhận độ trễ từng loại request |
Origin time | ALB/APM/Spring Boot | Thời gian backend phục vụ request động |
4xx/5xx theo origin/cache status | Edge + backend | Phân biệt rule, client, application hoặc upstream |
Cache HIT/MISS/BYPASS by path | Analytics/log | Tìm URL có cache fragmentation hoặc rủi ro cache |
TLS/connection errors | Edge, ALB, synthetic | Vấn đề protocol/certificate |
Cost by service | Billing/tag/budget | CDN/DCDN/ESA, OSS, ALB, transfer, logging |

Một số metric sản phẩm không hiển thị đúng các nhãn tùy biến. Khi cần so sánh static/dynamic, bổ sung nhóm endpoint hoặc synthetic request với URL cố định, lấy metric tại nguồn tương ứng. Đừng mặc định mọi log CDN/ESA có đủ origin processing time hoặc user identity.

### 16.2. Kiểm thử thực nghiệm

Đo từ ít nhất hai vị trí mạng: gần origin và xa origin. So sánh trước/sau:

1. Download một object public lần đầu và lần thứ hai, kiểm tra HIT/MISS, response headers và thời gian.
2. Với mỗi yêu cầu, ghi kết quả khi browser cache bật/tắt. Browser HIT có thể làm số request tới CDN bằng 0.
3. Đo endpoint dynamic `/api/me` với người dùng khác nhau, chắc chắn không shared-cache.
4. Đo TTFB p50/p95/p99 và tỷ lệ lỗi theo quốc gia/ISP, giữ cùng tải và thời điểm so sánh tương đối.
5. Đọc metric origin CPU, RDS p95 và request count để phân biệt lợi ích của cache với tối ưu đường truyền.
6. Ghi khoản tăng/giảm chi phí egress, request, log và overhead origin.

Một phép thử `curl` đơn lẻ không chứng minh p95 production; cần mẫu đủ lớn và số liệu theo nhiều khoảng thời gian.

## 17. Lệnh chẩn đoán HTTP/DNS và cache

Các ví dụ minh họa; thay hostname bằng domain có quyền quản trị và đã được cấu hình.

```bash
# Kiểm tra hostname đã CNAME tới edge hay chưa
dig CNAME static.example.com +short
dig CNAME api.example.com +short

# Xem DNS, TLS, response headers, mã trạng thái
curl -I -v https://static.example.com/assets/app.a1b2c3.js

# Lặp lại để kiểm tra cache behavior (không bỏ qua browser vì curl không có browser cache)
curl -sS -D - -o /dev/null https://static.example.com/assets/app.a1b2c3.js
curl -sS -D - -o /dev/null https://static.example.com/assets/app.a1b2c3.js

# Kiểm tra API riêng có header chống shared caching
curl -sS -D - -o /dev/null https://api.example.com/api/me

# Đo các mốc tổng quát của một request
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://static.example.com/assets/app.a1b2c3.js
```

Tên header chỉ trạng thái cache khác theo CDN/ESA và cấu hình; tra tài liệu đúng sản phẩm trước khi diễn giải. Response `200` không nói lên HIT; origin cũng trả `200`. Muốn khẳng định có caching, xem metric/log của edge hoặc header được dịch vụ phát ra ở chế độ được hỗ trợ.

### 17.1. Bảng chẩn đoán

| Triệu chứng | Nguyên nhân hay gặp | Bước kiểm tra |
|---|---|---|
Không thấy edge traffic | CNAME chưa trỏ tới edge, DNS cache cũ, đi thẳng origin | `dig`, DNS ở client, hostname |
HIT thấp với JS/CSS | URL có query tracking, TTL ngắn, `no-store`, object ít người dùng | Cache key, origin header, edge rule, tần suất URL |
Người dùng thấy file cũ | Browser TTL/edge TTL chưa hết, purge chưa hoàn tất, asset bị ghi đè cùng URL | URL/version, `Cache-Control`, trạng thái purge |
API có phản hồi dữ liệu sai user | Response nhạy cảm bị shared-cache, key bỏ auth/cookie | Dừng cache rule, purge an toàn, kiểm tra truy cập/log |
Tăng đột biến origin traffic | Cache hết hạn đồng loạt, purge quá rộng, cấu hình bypass | MISS/EXPIRED, purge history, TTL, L1/L2 |
Origin trả 403 cho CDN | OSS policy/token/Host header/signature hoặc quyền truy cập | Origin auth, custom domain, request host |
502/504 ở edge | Origin không sẵn sàng, TLS/route/timeouts, lỗi mạng | Phân tách edge ↔ origin, ALB/health, SNI |
TTFB dynamic vẫn cao | Backend chậm hoặc route từ edge chưa tối ưu | Origin processing time, trace, network p95 |
Ảnh nhỏ nhưng transfer lớn | Chưa resize/không nén/định dạng sai | Content-Length, Content-Type, biến thể ảnh |
Chi phí tăng dù HIT tốt | Data egress tăng, log nhiều, prefetch quá mức, billed requests | Billing theo dimension và byte-hit |
CORS lỗi từ browser | Sai origin/method/header; edge giữ response variant không đúng | Preflight, `Access-Control-Allow-*`, cache key |

## 18. Chi phí: giảm origin load nhưng không tự động rẻ hơn

CDN/ESA tạo thêm một lớp tính phí theo loại gói, băng thông/truyền dữ liệu, requests, tính năng, rule, log hoặc bảo mật. OSS vẫn có chi phí lưu trữ, requests và origin egress theo biểu phí; ALB/ECS/RDS vẫn chạy. Tối ưu hiệu năng nên đo **tổng chi phí cho mỗi giao dịch hoặc mỗi GB phân phối thành công**, thay vì chỉ nhìn giá edge.

| Nhóm | Nguồn chi phí | Cách kiểm soát |
|---|---|---|
CDN/DCDN/ESA | Edge traffic, requests, plan/feature, route acceleration | Phân loại static/dynamic; bật đúng tính năng cần |
OSS | Object storage, GET, origin transfer, lifecycle | HIT cao, version, lifecycle policy |
Origin API | ALB, ECS/SAE/ACK, CPU, RDS/cache, outbound | Bypass có chọn lọc, tối ưu app và DB |
Prefetch/purge | API task, origin fetch, request xử lý | Chỉ warm tài nguyên cần, không purge toàn site vô cớ |
Media transform | Resize/encode ảnh, tạo nhiều biến thể | Giới hạn size/format; pre-generate nếu kinh tế |
Security/observability | WAF, log ingest/retention, metrics, alert | Chọn feature/retention theo rủi ro |
Network geography | Cross-region, Internet egress, origin ở xa | So sánh vị trí origin và đường truy cập |

Một phép tính minh họa đơn giản:

```text
1,000,000 yêu cầu static cùng mức độ lớn
80% HIT tại edge -> khoảng 800,000 request không cần quay lại tầng sau
20% còn lại -> 200,000 request MISS/EXPIRED/BYPASS ở phạm vi đo

Nhưng:
  - 80% request-hit KHÔNG có nghĩa giảm 80% byte từ origin;
  - origin requests thực có thể khác nhờ L2, revalidation, prefetch;
  - phí edge vẫn phát sinh cho nhiều request được phục vụ từ cache.
```

Không dùng mức giá hoặc hạn mức tại một thời điểm làm hằng số. Trước khi bật production, kiểm tra **region, gói, điều khoản tính phí, khả năng hỗ trợ và mức lưu lượng dự kiến** trong Alibaba Cloud Pricing/Billing.

## 19. Quy trình rollout có thể kiểm chứng và rollback

```mermaid
flowchart LR
    INV["Kiểm kê endpoint & dữ liệu"]
    TEST["Tạo hostname thử và rule"]
    SEC["Test privacy, TTL, auth, TLS"]
    PERF["Đo HIT/TTFB/origin"]
    PROMO{"Đạt mục tiêu?"}
    PROD["Cấu hình DNS / mở traffic production"]
    OBS["Theo dõi p95, errors, cost"]
    RB["Bypass/purge/rollback DNS có kiểm soát"]
    INV --> TEST --> SEC --> PERF --> PROMO
    PROMO -- "Có" --> PROD --> OBS
    PROMO -- "Chưa" --> RB
    OBS -- "Có sự cố" --> RB
```

### 19.1. Các pha triển khai

1. **Inventory:** liệt kê URL patterns, owner, MIME type, dữ liệu public/private, origin, mục tiêu freshness.
2. **Baseline:** lưu p95, hit ratio hiện có, origin load, lỗi và chi phí ở từng đường.
3. **Static first:** triển khai một hostname thử cho OSS public assets, TTL/hash và cache key; xem header và log.
4. **Dynamic rules:** chỉ bật route optimization cho API đã phân loại; mặc định bypass dữ liệu riêng. Test ít nhất hai tài khoản/role khác nhau.
5. **Traffic promotion:** thay CNAME/DNS theo change window; theo dõi client resolver TTL và khả năng truy cập origin.
6. **Observe:** chia nhỏ metric theo cache HIT/MISS, loại request, geography, IP version, lỗi, byte-hit và origin time.
7. **Rollback:** giảm/disable rule lỗi, bypass cache cho endpoint ảnh hưởng, purge đúng URL nếu đã lưu sai nội dung, đưa DNS về cấu hình cũ khi cần.

Với sự cố lộ dữ liệu qua shared cache, phải thực hiện **incident response**: vô hiệu hóa rule, hạn chế phát thêm nội dung, purge phù hợp, đánh giá log và quyền truy cập, thông báo theo quy trình tổ chức. Rollback DNS một mình không đủ để xử lý bản sao đã bị cache ở browser/edge hoặc hậu quả lộ dữ liệu.

## 20. Bài thực hành: tối ưu website bán hàng dùng OSS và Spring Boot

### 20.1. Đề bài

Ứng dụng có:

- `/assets/*`: JS/CSS build có hash, lưu trong OSS.
- `/images/products/*`: ảnh có version, tải nhiều.
- `/api/catalog/public`: danh mục chung cho mọi người, cập nhật vài phút một lần.
- `/api/me` và `/api/orders/*`: dữ liệu riêng, yêu cầu xác thực.
- `/api/checkout`: tạo đơn hàng theo POST, cần tính đúng giao dịch.
- Backend Spring Boot chạy sau ALB, lưu dữ liệu tại RDS.

**Mục tiêu giả định:** giảm ít nhất 50% lượt fetch static về origin trong thời gian đo; không phục vụ nội dung riêng từ shared cache; kiểm chứng p95 TTFB tốt hơn cho client ở xa origin mà không tăng tỷ lệ lỗi. Đây là mục tiêu bài tập, không phải cam kết sản phẩm Alibaba Cloud.

### 20.2. Thiết kế mục tiêu

| Nhóm URL | Origin | Policy dự kiến | Kiểm thử bắt buộc |
|---|---|---|---|
`/assets/*` | OSS | TTL dài, file có hash, `immutable` | Update asset tạo URL mới, client cũ vẫn lấy được bản cũ |
`/images/products/*` | OSS | TTL dài theo version, biến thể ảnh có key đúng | Không lẫn ảnh kích cỡ/format |
`/api/catalog/public` | ALB → Spring Boot | Shared cache TTL ngắn nếu nghiệp vụ cho phép | Cập nhật catalogue rồi đo thời gian nhìn thấy bản mới |
`/api/me` | ALB → Spring Boot | Bypass edge cache, `private/no-store` | Hai tài khoản không bao giờ nhìn thấy dữ liệu của nhau |
`/api/orders/*` | ALB → Spring Boot | Bypass edge cache | Auth/authorization từng đơn |
`/api/checkout` | ALB → Spring Boot | Bypass cache, xử lý POST theo nghiệp vụ | Idempotency, không nhân đôi đơn hàng |

### 20.3. Các bước thực hiện

1. Tạo môi trường dev/test với OSS bucket chứa asset giả lập và Spring Boot API có dữ liệu mẫu; không dùng dữ liệu khách hàng thật.
2. Cấu hình CDN hoặc ESA cho static domain; xác định origin OSS, DNS, HTTPS, rule TTL/cache key và quyền truy cập.
3. Gọi asset từ hai mạng/địa điểm; ghi `HIT/MISS`, TTFB, Content-Length, origin request count.
4. Upload JS có hash mới, cập nhật manifest và kiểm tra trang dùng file mới; thử purge đúng một URL cùng tên thay đổi.
5. Cấu hình DCDN/ESA dynamic acceleration cho API domain nếu gói/vùng hỗ trợ; thêm bypass rule cho `/api/me`, `/api/orders/*` và checkout.
6. Đăng nhập giả lập bằng hai tài khoản test; lặp request theo hai session, xác nhận không có shared-cache HIT và không lộ dữ liệu.
7. Đo p95 TTFB endpoint dynamic và thời gian xử lý backend bằng APM; phân biệt lợi ích đường truyền và lợi ích giảm tải.
8. Thử origin mất kết nối, 403 OSS do quyền và cache hết hạn; quan sát status/alert thay vì chỉ nhìn response HTTP.
9. Tính request hit ratio, byte hit ratio, origin fetch reduction và các nhóm chi phí có thay đổi.
10. Ghi cấu hình rule, kiểm tra rollback, dọn tài nguyên thử và bàn giao kết quả.

### 20.4. Rubric đánh giá

| Hạng mục | Đạt khi |
|---|---|
Phân loại | Static public, dynamic public và user-private tách rõ |
Cache key | URL/locale/biến thể ảnh phân biệt đúng, không bỏ qua yếu tố thay đổi response |
Freshness | Có TTL, version/purge đúng với mức chấp nhận stale |
Bảo mật | API riêng và giao dịch bypass shared cache, origin access kiểm soát |
Tăng tốc động | Có thử nghiệm p95 từ xa, không đánh đồng edge cache với dynamic routing |
Độ tin cậy | Có alert origin error/TTFB/HIT và phương án rollback |
Hiệu quả | Có số đo origin reduction, traffic bytes và chi phí |
Vận hành | Có owner, runbook purge/prefetch và bộ test hồi quy |

## 21. Những nhầm lẫn thường gặp

| Nhận định vội vàng | Cách hiểu đúng |
|---|---|
“Tất cả GET đều có thể cache.” | GET có thể trả dữ liệu cá nhân hoặc thay đổi nhanh, phải kiểm tra auth và tính chia sẻ. |
“Không cache dynamic nghĩa là không thể tăng tốc dynamic.” | Dynamic acceleration tối ưu tuyến/truyền về origin mà không cần shared caching. |
“CDN giúp truy vấn DB nhanh hơn.” | CDN cache giúp giảm request; phần DB/app chậm vẫn cần xử lý ở origin. |
“`no-cache` và `no-store` giống nhau.” | `no-cache` yêu cầu revalidate; `no-store` cấm lưu response ở cache tuân thủ. |
“TTL càng dài càng tốt.” | TTL dài với URL không version có thể phát bản cũ; phải xét freshness. |
“Prefetch đảm bảo mọi edge POP đều HIT ngay.” | CDN prefetch có thể chủ yếu điền cache tầng L2, tùy hành vi sản phẩm. |
“Purge xong thì browser không thể còn file cũ.” | Browser cache, service worker và DNS có vòng đời riêng. |
“Bỏ mọi query khỏi cache key giúp tăng HIT không có rủi ro.” | Query có thể quyết định locale, kích thước ảnh, giá hoặc token. |
“Header `Vary` tự bảo đảm edge key an toàn.” | Cần kiểm tra cache-key behavior của dịch vụ, không phụ thuộc suy đoán. |
“DCDN/ESA sẽ cache hoặc tăng tốc mọi protocol giống nhau.” | Khả năng HTTP/WebSocket/gRPC/TCP/UDP phụ thuộc gói/tính năng. |
“Origin OSS public-read là bắt buộc.” | Đánh giá cơ chế private origin access phù hợp để hạn chế bypass. |
“Edge HIT cao thì phí chắc chắn giảm.” | Phí edge, byte traffic, request, log và origin vẫn cần được tính đầy đủ. |
“HTTP 200 chứng minh response đến từ POP cache.” | Cần cache status hoặc analytics để phân biệt HIT/MISS. |
“Chỉ cần rollback DNS khi cache lộ dữ liệu.” | Còn phải vô hiệu hóa rule, purge, điều tra và xử lý sự cố bảo mật. |

## 22. Câu hỏi ôn tập

1. Phân biệt static, dynamic public và dynamic private bằng ví dụ từ một ứng dụng bán hàng.
2. Vì sao CDN thường có hiệu quả rõ với ảnh/CSS/JS, trong khi DCDN/ESA có thể cải thiện request động không cache được?
3. Cache HIT ratio và byte-hit ratio khác nhau như thế nào? Vì sao chúng có thể cho kết quả trái ngược?
4. `Cache-Control: no-cache`, `no-store`, `private` và `s-maxage` có ý nghĩa gì?
5. Một sản phẩm có ảnh `?width=320` và `?width=1280`. Cache key nào là an toàn?
6. Vì sao assets có hash cho phép TTL dài và làm giảm nhu cầu purge khi deploy?
7. Một endpoint `GET /api/me` có thể được shared-cache nếu chỉ thêm `Authorization` vào cache key không? Cần cân nhắc gì?
8. Những yếu tố nào khiến p95 TTFB API động tăng ngay cả khi bật dynamic acceleration?
9. Khi static HIT giảm đột ngột, bạn kiểm tra DNS, query, origin headers, TTL và purge theo thứ tự nào?
10. Để bảo vệ OSS origin phía sau CDN, cần kiểm tra quyền nào và nguy cơ origin bypass ra sao?
11. Nếu cache nhầm thông tin giỏ hàng của hai user, bạn cần xử lý kỹ thuật và ứng cứu như thế nào?
12. Hãy đề xuất bộ metric và nhóm chi phí để chứng minh việc tối ưu đang có lợi.

## 23. Tài liệu tham khảo và giới hạn áp dụng

Các nguồn Alibaba Cloud dưới đây được dùng để kiểm tra nguyên tắc và cơ chế đang được tài liệu hóa. Trước khi chạy production, đối chiếu lại **gói sản phẩm, region, domain, protocol, khả năng tính năng và biểu phí**:

- [CDN — Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching)
- [CDN — Configure cache expiration time](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-cdn-cache-expiration-time)
- [CDN — Purge and prefetch resources](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-prefetch-resources)
- [CDN — Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting)
- [DCDN — Configure acceleration rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/dcdn/getting-started/configure-acceleration-rules)
- [DCDN — Dynamic and static content acceleration rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/dcdn/user-guide/overview-9)
- [ESA — Acceleration services FAQ](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/support/acceleration-related-faq)
- [ESA — Cache overview](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-overview/)
- [ESA — Cache eligibility / bypass](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-bypass)
- [ESA — Cache rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/cache-rules/)
- [ESA — Configure rules](https://www.alibabacloud.com/help/en/edge-security-acceleration/esa/user-guide/use-rules/)

**Thời điểm đối chiếu:** tháng 11/2026. Các giá trị TTL trong ví dụ là quyết định thiết kế giả định, không phải mặc định hoặc SLA của Alibaba Cloud.

Một kiến trúc phân phối nội dung hiệu quả bắt đầu bằng việc hiểu **dữ liệu nào thực sự dùng chung được**. Từ đó, cache tĩnh tại POP với key/TTL và version phù hợp; tối ưu tuyến kết nối cho request động cần về origin; bảo vệ response cá nhân hóa; rồi đo liên tục độ trễ, HIT, tải origin, lỗi và chi phí. Cùng một website có thể dùng nhiều cơ chế tăng tốc, nhưng mỗi cơ chế phải phục vụ đúng đặc tính của nội dung và yêu cầu nghiệp vụ.
