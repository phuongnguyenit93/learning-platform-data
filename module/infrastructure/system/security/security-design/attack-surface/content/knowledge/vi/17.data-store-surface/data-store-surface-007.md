# Cache

Cache lưu tạm dữ liệu hoặc kết quả tính toán để giảm độ trễ, giảm tải hệ thống gốc và cải thiện khả năng phục vụ. Cache có thể nằm trong trình duyệt, CDN, reverse proxy, ứng dụng, thư viện runtime, Redis, Memcached, database cache hoặc nền tảng phân tán. Vì cache thường được thêm vào để tăng hiệu năng, nhóm phát triển đôi khi xem nó như một bản sao có thể tái tạo và không áp dụng cùng mức kiểm soát như database chính. Cách nhìn này có thể dẫn tới rò rỉ dữ liệu giữa người dùng hoặc tenant, phục vụ nội dung cũ, cache poisoning, truy cập trái phép vào cache server và cạn tài nguyên.

**Cache** là lớp lưu trữ tạm thời giữ dữ liệu, response hoặc kết quả xử lý để có thể tái sử dụng trong một khoảng thời gian hoặc theo một chính sách nhất định. Bề mặt tấn công của cache gồm dữ liệu được lưu, cách tạo cache key, điều kiện cache hit/miss, TTL, invalidation, quyền đọc/ghi, serialization, kết nối mạng, replication, persistence, eviction và các lớp cache trung gian.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê cache giúp xác định dữ liệu nào được lưu ở đâu, ai có thể ghi hoặc đọc, cache key có phân tách đúng danh tính và tenant không, nội dung nhạy cảm được giữ bao lâu, khi nào cache bị xóa và request có thể nhận dữ liệu của người khác hay không. Mục tiêu là tận dụng cache mà vẫn giữ đúng ranh giới truy cập, tính toàn vẹn dữ liệu và khả năng kiểm soát vòng đời.

## 1. Cache nằm ở đâu trong kiến trúc?

Một request có thể đi qua nhiều lớp cache trước khi tới hệ thống gốc. Mỗi lớp có thể dùng key, TTL và policy khác nhau; do đó, xóa dữ liệu ở một lớp không bảo đảm dữ liệu đã biến mất ở các lớp còn lại.

Các loại cache thường gặp:

- **Browser cache:** lưu response, ảnh, script, stylesheet và dữ liệu web trên thiết bị người dùng.
- **CDN/edge cache:** lưu nội dung gần client để giảm độ trễ và tải origin.
- **Reverse proxy cache:** lưu response HTTP tại gateway hoặc proxy.
- **Application cache:** lưu kết quả truy vấn, object, session hoặc dữ liệu tính toán trong tiến trình ứng dụng.
- **Distributed cache:** chia sẻ dữ liệu giữa nhiều instance, thường dùng Redis, Memcached hoặc dịch vụ tương đương.
- **Database cache:** buffer pool, query cache hoặc lớp cache do database cung cấp.
- **Object cache:** lưu object theo key, metadata hoặc kết quả xử lý.
- **DNS cache:** lưu kết quả phân giải tên theo TTL.
- **Build/package cache:** lưu dependency, artifact hoặc layer image để tăng tốc pipeline.

### Ví dụ đường đi của request

~~~~mermaid
flowchart LR
    C["Browser / mobile client"] --> B["Browser cache"]
    B --> E["CDN / edge cache"]
    E --> P["Reverse proxy cache"]
    P --> A["Application"]
    A --> D["Distributed cache"]
    D --> DB["Database / origin"]
    E -. "miss / revalidate" .-> P
    P -. "miss" .-> A
    D -. "miss" .-> DB
    classDef client fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef cache fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef origin fill:#eaf7ef,stroke:#43845a,color:#17452a
    class C client
    class B,E,P,D cache
    class A,DB origin
~~~~

Sơ đồ là mô hình khái niệm. Hệ thống thực tế có thể bỏ qua một số lớp hoặc dùng cache theo chiều khác. Khi kiểm kê, cần xác định cache hit/miss, nơi tạo dữ liệu, nơi lưu và các thành phần có thể đọc hoặc sửa nội dung.

## 2. Cache hit, cache miss và ranh giới dữ liệu

Cache hit xảy ra khi request tìm thấy entry phù hợp với key và policy hiện tại. Cache miss xảy ra khi entry không tồn tại, hết hạn hoặc không đáp ứng điều kiện. Ứng dụng thường lấy dữ liệu từ origin, sau đó có thể ghi kết quả vào cache.

Luồng đơn giản:

1. Request đến với một tập thuộc tính như method, URL, user, tenant, locale và header.
2. Cache layer tạo key từ một số thuộc tính được chọn.
3. Nếu entry hợp lệ, cache trả dữ liệu đã lưu.
4. Nếu miss, request được chuyển tới application hoặc origin.
5. Kết quả được kiểm tra quyền, chuẩn hóa và có thể ghi vào cache.
6. Entry được giữ tới khi TTL hết hạn, bị invalidated hoặc bị eviction.

Điểm bảo mật quan trọng là cache key phải đại diện đầy đủ cho những thuộc tính làm thay đổi nội dung hoặc quyền truy cập. Nếu response phụ thuộc user hoặc tenant nhưng key chỉ dựa vào URL, một người có thể nhận response đã được tạo cho người khác.

### Cache không phải authorization layer

Cache có thể trả dữ liệu mà không gọi lại origin. Vì vậy, việc một request có thể đọc cache entry không đồng nghĩa nó đã được authorization. Quyền phải được xác minh trước khi trả dữ liệu nhạy cảm, và cache key/policy phải giữ nguyên ranh giới đó.

## 3. Cache key và phân tách người dùng/tenant

Cache key là định danh dùng để tìm entry. Key có thể được tạo từ URL, method, query, header, locale, tenant, user, resource version hoặc một tổ hợp các thuộc tính.

### Rủi ro cache key thiếu thuộc tính

Giả sử API trả thông tin hồ sơ theo user nhưng cache key chỉ dùng đường dẫn chung. Request của user A có thể tạo entry trước; request của user B sau đó nhận lại entry đó nếu cache không phân biệt identity. Tương tự, hai tenant dùng cùng endpoint có thể bị trộn dữ liệu nếu tenant context không nằm trong key hoặc cache scope.

Các câu hỏi cần kiểm tra:

- Response có thay đổi theo user, group, role hoặc tenant không?
- Có thuộc tính nào trong header hoặc cookie làm thay đổi nội dung không?
- Query parameter nào ảnh hưởng kết quả hoặc quyền truy cập?
- Locale, currency, feature flag hoặc API version có làm response khác nhau không?
- Có cache key normalization nhất quán giữa CDN, proxy và application không?
- Có thể có hai URL khác nhau nhưng cùng key sau normalization không?
- Có thể có một URL cùng key nhưng trả nội dung khác theo header/session không?

### Nguyên tắc thiết kế key

- Bao gồm mọi thuộc tính làm thay đổi nội dung và được phép cache.
- Dùng tenant/user scope khi response thực sự riêng theo tenant/user.
- Ưu tiên cache object theo ID nội bộ và version đã xác minh.
- Chuẩn hóa key một lần theo quy tắc rõ ràng.
- Không đưa token, cookie hoặc secret thô vào key.
- Nếu không thể chứng minh key tách đúng dữ liệu, không cache response nhạy cảm ở lớp dùng chung.
- Kiểm tra collision, độ dài và charset của key.
- Tránh key do client tùy ý điều khiển tạo ra namespace không giới hạn.

### Ví dụ key theo tenant

~~~~text
catalog:v3:tenant-42:product-815
~~~~

Ví dụ này minh họa tenant và phiên bản schema được đưa vào key. Tenant ID phải được xác định từ danh tính đã xác thực ở server, không lấy nguyên giá trị do client tự khai báo. Key có tenant ID cũng không thay thế authorization trên resource.

### Khi nào không nên đưa user vào key?

Không phải mọi cache đều cần key theo user. Dữ liệu công khai hoặc dữ liệu giống nhau cho mọi người có thể dùng key chung để tăng hiệu quả. Điều kiện là response thực sự không phụ thuộc quyền, session, tenant hoặc thuộc tính cá nhân. Hãy xác định rõ loại dữ liệu và chứng minh điều kiện cache trước khi chia sẻ entry.

## 4. Cache poisoning và response integrity

Cache poisoning xảy ra khi dữ liệu không đáng tin cậy làm thay đổi nội dung được cache, khiến request khác nhận response sai hoặc độc hại. Nguyên nhân có thể nằm ở cache key, header handling, host routing, query normalization, origin behavior hoặc quyền ghi cache.

Các tình huống:

- Cache key bỏ qua header ảnh hưởng nội dung.
- Origin tạo response theo Host hoặc forwarded header chưa được xác minh.
- CDN và origin chuẩn hóa URL khác nhau.
- Cache lưu response lỗi hoặc redirect có dữ liệu do client điều khiển.
- User có thể ghi object vào namespace cache mà ứng dụng khác đọc.
- Một worker ghi cache entry mà không xác minh nguồn dữ liệu.
- Cache key collision giữa loại object hoặc tenant.

### Biện pháp

- Xác định chính xác cache key và các header/query được đưa vào key.
- Loại bỏ hoặc ghi đè forwarded header không đáng tin tại edge.
- Chỉ cache response có semantics ổn định và đã xác định quyền.
- Không cache response lỗi, redirect hoặc response cá nhân nếu policy không cho phép.
- Xác minh nguồn dữ liệu trước khi ghi cache.
- Tách namespace/prefix theo ứng dụng, tenant và môi trường.
- Hạn chế quyền ghi cache cho producer cụ thể.
- Kiểm thử cache hit bằng request từ danh tính khác nhau.
- Theo dõi thay đổi bất thường của nội dung và tỷ lệ cache miss/hit.

Cache poisoning không nhất thiết yêu cầu attacker có quyền truy cập trực tiếp cache server. Một request được xử lý qua proxy hoặc application có thể tác động tới entry dùng chung nếu cache policy thiết kế sai.

## 5. Cache dữ liệu riêng tư và HTTP cache policy

HTTP cache policy ảnh hưởng cách browser, proxy và CDN lưu response. Các directive cần được chọn theo loại dữ liệu.

| Directive | Ý nghĩa tổng quát | Lưu ý |
|---|---|---|
| public | Response có thể được cache bởi shared cache | Chỉ dùng khi nội dung được phép chia sẻ |
| private | Chỉ private cache như browser được lưu | Không mặc nhiên bảo đảm mọi dữ liệu riêng tư đã được xử lý đúng |
| no-store | Cache không được lưu response theo semantics HTTP | Phù hợp với nội dung nhạy cảm cần tránh lưu cache |
| no-cache | Có thể lưu nhưng phải revalidate trước khi dùng lại | Không đồng nghĩa với không lưu |
| max-age | Thời gian response còn fresh | Cần cân nhắc mức thay đổi và độ nhạy cảm |
| s-maxage | TTL cho shared cache | Có thể khác max-age của browser |
| must-revalidate | Khi stale, phải xác minh trước khi dùng lại | Cần origin/revalidation hoạt động |
| stale-while-revalidate | Có thể phục vụ stale trong lúc revalidate | Chỉ dùng khi dữ liệu stale chấp nhận được |
| Vary | Chỉ rõ request header ảnh hưởng representation | Cache key phải xử lý Vary đúng |

Ví dụ response cho tài nguyên public có version:

~~~~http
Cache-Control: public, max-age=31536000, immutable
~~~~

Ví dụ response cho dữ liệu cá nhân cần tránh lưu:

~~~~http
Cache-Control: no-store
~~~~

Ví dụ response có thể lưu trong browser nhưng không dùng chung giữa shared cache:

~~~~http
Cache-Control: private, max-age=300
~~~~

Các ví dụ chỉ là mẫu. Chọn directive theo yêu cầu nghiệp vụ, chuẩn HTTP, browser/CDN behavior và chính sách dữ liệu. Không giả định private đồng nghĩa với mã hóa hoặc authorization; nó chỉ điều chỉnh hành vi cache theo semantics HTTP.

### Vary và nội dung theo header

Nếu response thay đổi theo Accept-Language, Accept-Encoding hoặc header khác, cache cần xử lý Vary tương ứng. Nếu response phụ thuộc cookie hoặc authorization, cần đánh giá riêng thay vì thêm mọi header vào key một cách máy móc. Cache shared có thể bỏ qua hoặc xử lý khác một số header theo cấu hình; phải kiểm thử hành vi thực tế của provider.

## 6. TTL, freshness và dữ liệu cũ

Time-to-live (TTL) xác định thời gian một entry được xem là hợp lệ theo policy của cache. TTL quá dài có thể khiến dữ liệu cũ hoặc quyền đã thay đổi vẫn được phục vụ. TTL quá ngắn làm tăng tải origin và có thể tạo điều kiện cho cache stampede.

### Chọn TTL theo loại dữ liệu

| Dữ liệu | TTL tham khảo theo tính chất | Điều cần cân nhắc |
|---|---|---|
| Asset public có content hash | Dài | URL thay đổi khi nội dung đổi |
| Danh mục sản phẩm công khai | Ngắn đến trung bình | Giá, tồn kho và campaign có thể đổi |
| Hồ sơ user | Ngắn hoặc không cache shared | Quyền và dữ liệu cá nhân |
| Permission/role | Rất ngắn hoặc invalidation rõ | Thu hồi quyền phải có hiệu lực kịp thời |
| Session | Theo session policy | Logout, revoke và idle timeout |
| Feature flag | Ngắn hoặc push invalidation | Thay đổi có thể ảnh hưởng hành vi bảo mật |
| DNS | Theo TTL record và resolver | Cache cũ có thể kéo dài thời gian chuyển đổi |
| Token/revocation state | Theo yêu cầu bảo mật | Tránh dùng trạng thái thu hồi cũ |

TTL phải được xem cùng cơ chế invalidation. Với quyền truy cập, logout hoặc account disable, chỉ chờ TTL có thể không đủ nếu thời gian thu hồi yêu cầu ngắn.

### Stale data

Một cache entry stale có thể vẫn được phục vụ theo stale-while-revalidate hoặc policy tương đương. Điều này hữu ích cho availability, nhưng cần phân loại dữ liệu nào chấp nhận stale. Dữ liệu hiển thị công khai có thể chịu được vài phút; trạng thái tài khoản bị khóa, quyền quản trị hoặc trạng thái thanh toán có thể cần kiểm tra gần thời gian thực.

## 7. Invalidation, purge và thu hồi quyền

Invalidation là quá trình đánh dấu entry không còn được sử dụng hoặc xóa entry khỏi cache. Có thể thực hiện theo key, tag, namespace, version, object hoặc toàn bộ cache.

Các rủi ro:

- Chỉ xóa ở application cache nhưng CDN/browser vẫn giữ bản cũ.
- Invalidation bị trễ hoặc message bị mất.
- Key mới không khớp key cũ nên entry nhạy cảm vẫn tồn tại.
- Một invalidation rộng xóa dữ liệu của tenant khác hoặc gây tải lớn.
- Permission cache không được xóa khi user bị thu hồi quyền.
- Một consumer đọc stale event hoặc xử lý sự kiện sai thứ tự.

### Thiết kế invalidation

- Xác định mọi lớp cache có thể chứa dữ liệu.
- Gắn version hoặc tag để invalidation có thể nhắm mục tiêu.
- Dùng event có retry, idempotency và dead-letter handling.
- Có cơ chế reconciliation khi event bị mất.
- Ưu tiên fail closed cho permission hoặc entitlement cache khi trạng thái không rõ.
- Xác minh invalidation đã hoàn tất ở edge, proxy, application và distributed cache.
- Ghi nhận người yêu cầu, lý do, key/tag và kết quả.
- Có quy trình emergency purge cho dữ liệu nhạy cảm bị lộ.

### Cache busting bằng version

Đối với asset public, đưa content hash hoặc version vào URL thường giúp phát hành an toàn: asset mới có URL mới, asset cũ có thể hết hạn theo lifecycle. Với dữ liệu riêng tư hoặc quyền, versioning không thay thế thu hồi access; cần bảo đảm URL/object cũ không còn được truy cập trái phép.

## 8. Cache stampede, thundering herd và resource exhaustion

Cache stampede xảy ra khi nhiều request cùng lúc gặp cache miss hoặc entry hết hạn, khiến tất cả gọi origin để tính lại cùng một dữ liệu. Thundering herd là hiện tượng nhiều request đồng thời dồn vào một tài nguyên sau một sự kiện như restart, invalidation hoặc hết hạn đồng loạt.

Tác động:

- Origin/database quá tải.
- CPU, memory, connection pool hoặc worker bị cạn.
- Request timeout và retry làm tải tăng thêm.
- Cache server bị áp lực do lượng ghi/đọc tăng đột biến.
- Một tenant hoặc key nóng ảnh hưởng tenant khác.

### Biện pháp

- Dùng request coalescing/single-flight để một request tính lại, các request khác chờ kết quả.
- Thêm TTL jitter để tránh nhiều key hết hạn cùng lúc.
- Dùng stale-while-revalidate khi dữ liệu cho phép.
- Giới hạn concurrency và timeout tới origin.
- Áp dụng circuit breaker và backpressure.
- Giới hạn kích thước object và số entry.
- Dùng quota hoặc rate limit theo tenant/user.
- Tạo pre-warm có kiểm soát cho key quan trọng.
- Không retry vô hạn khi cache/origin gặp lỗi.

### Cache key cardinality

Nếu client có thể tạo vô hạn biến thể key bằng query, header hoặc identifier, cache có thể bị lấp đầy bởi entry ít được dùng. Giới hạn tham số hợp lệ, chuẩn hóa key và đặt quota theo namespace giúp giảm nguy cơ cache pollution.

## 9. Cache server exposure và network security

Distributed cache thường được đặt trong mạng nội bộ để ứng dụng truy cập nhanh. Điều này không có nghĩa cache server có thể được mở cho mọi workload trong VPC/VNet hoặc cluster.

Kiểm tra:

- Redis/Memcached hoặc cache endpoint có public IP không?
- Port có được mở cho mọi IPv4/IPv6 hoặc subnet không cần thiết không?
- Có workload nào ngoài ứng dụng được phép kết nối không?
- Cache có nằm trong subnet hoặc network segment riêng không?
- Có TLS hoặc private connectivity khi dữ liệu đi qua mạng không tin cậy không?
- Có thể truy cập cache từ máy trạm, VPN hoặc môi trường dev không?
- Có security group, firewall hoặc NetworkPolicy giới hạn source không?
- Có endpoint quản trị, metrics hoặc replication port bị expose không?

### Nguyên tắc mạng

- Không expose distributed cache trực tiếp ra Internet.
- Chỉ cho phép application identity hoặc workload cụ thể kết nối.
- Tách cache production khỏi development/test.
- Dùng subnet/private endpoint và firewall policy phù hợp.
- Giới hạn egress để workload không cần thiết không thể truy cập cache.
- Kiểm soát cả client port, cluster bus, replication và management endpoint.
- Ghi flow log và phát hiện nguồn kết nối mới.

Một địa chỉ private IP không phải cơ chế authentication. Nếu nhiều workload dùng chung network, hãy kết hợp network segmentation với identity và credential riêng.

## 10. Authentication, authorization và phân tách namespace

Cache server cần xác thực client và giới hạn quyền thao tác. Nếu mọi ứng dụng dùng chung một password hoặc Redis ACL user toàn quyền, việc compromise một workload có thể ảnh hưởng dữ liệu của nhiều dịch vụ.

Biện pháp:

- Bật authentication theo cơ chế được nền tảng hỗ trợ.
- Dùng user/credential riêng cho ứng dụng hoặc workload.
- Áp dụng ACL theo command, key pattern và channel nếu có.
- Giới hạn quyền đọc, ghi, xóa, flush, cấu hình và replication.
- Tách namespace/prefix theo ứng dụng, tenant và môi trường.
- Không cho ứng dụng thông thường thực hiện lệnh quản trị hoặc flush toàn cache.
- Xoay vòng credential và thu hồi khi workload bị decommission.
- Lưu secret trong secret manager, không hardcode vào image hoặc repository.
- Dùng TLS/mTLS khi phù hợp và xác minh certificate.

### Namespace không tự tạo ranh giới bảo mật

Prefix như tenant-a: giúp tổ chức key nhưng không ngăn client có quyền rộng truy cập tenant-b:. Cần ACL hoặc proxy/policy enforce key scope. Nếu cache provider không hỗ trợ isolation đủ mạnh, cân nhắc instance riêng cho workload hoặc nhóm dữ liệu nhạy cảm.

## 11. Redis, Memcached và các cache store phổ biến

Mỗi cache engine có mô hình bảo mật khác nhau. Không nên áp dụng cùng một checklist cổng và lệnh cho mọi sản phẩm.

### Redis

Các điểm cần kiểm tra:

- Network bind và protected mode.
- Authentication và ACL user.
- TLS, certificate và client verification nếu cấu hình.
- Command category và key pattern được phép.
- Quyền quản trị như CONFIG, ACL, FLUSHDB/FLUSHALL, MODULE và replication.
- Persistence RDB/AOF và quyền đọc file.
- Replication, cluster bus và sentinel endpoint.
- Snapshot, backup và log chứa dữ liệu.
- Version, module và patch level.

Tránh dùng một user có quyền all-command/all-key cho toàn bộ ứng dụng nếu có thể tạo ACL user theo nhu cầu. Các lệnh quản trị và thao tác thay đổi cấu hình cần được giới hạn cho operator.

### Memcached

Các điểm cần kiểm tra:

- Listener chỉ bind vào interface cần thiết.
- Không expose UDP/TCP endpoint rộng hơn nhu cầu.
- Network policy giới hạn client.
- SASL/TLS nếu phiên bản và triển khai hỗ trợ.
- Không coi việc Memcached thường được dùng trong mạng tin cậy là lý do bỏ qua segmentation.
- Giới hạn item size, memory, connection và slab behavior theo workload.

Memcached deployment khác nhau đáng kể theo phiên bản và nền tảng; xác minh authentication và encryption thực tế thay vì giả định đã bật.

### Managed cache service

Với dịch vụ managed, nhà cung cấp quản lý một phần hạ tầng nhưng customer vẫn chịu trách nhiệm về network access, identity, ACL, encryption setting, data classification, backup/restore, logging và cấu hình client. Cần phân biệt control do provider vận hành và control do khách hàng cấu hình.

## 12. Serialization, deserialization và object integrity

Ứng dụng thường serialize object trước khi ghi cache và deserialize khi đọc lại. Nếu dữ liệu cache có thể bị sửa bởi client hoặc workload khác, quá trình deserialize có thể tạo lỗi logic hoặc rủi ro thực thi tùy định dạng và thư viện.

Rủi ro:

- Deserialize dữ liệu không tin cậy bằng format có khả năng khởi tạo object hoặc gọi code.
- Không kiểm tra schema/version khi đọc entry.
- Object cache chứa class/type cũ sau khi ứng dụng deploy phiên bản mới.
- Key collision khiến dữ liệu của loại object này được đọc như loại khác.
- Cache entry bị sửa nhưng không có integrity check.
- Compression hoặc parsing dữ liệu lớn tiêu thụ tài nguyên bất thường.

Biện pháp:

- Dùng format dữ liệu đơn giản, có schema rõ và parser an toàn.
- Tránh native object deserialization cho dữ liệu có thể bị ghi bởi nguồn không tin cậy.
- Xác minh type, schema version, length và field trước khi dùng.
- Có version trong key hoặc envelope để tránh đọc entry từ phiên bản không tương thích.
- Chỉ cho producer được phép ghi namespace tương ứng.
- Dùng MAC/signature khi cần xác minh integrity qua trust boundary; quản lý key riêng.
- Giới hạn kích thước, độ sâu và chi phí parse.
- Xóa hoặc migrate entry cũ khi schema thay đổi.

Mã hóa dữ liệu khi lưu không thay thế kiểm tra integrity hoặc authorization. Nếu mọi workload dùng chung key giải mã và có quyền ghi, kẻ tấn công có thể tạo dữ liệu hợp lệ về mặt mã hóa nhưng sai về ngữ nghĩa.

## 13. Cache session, token và permission

Session cache có thể giữ session ID, trạng thái đăng nhập hoặc dữ liệu phiên. Token cache có thể giữ token introspection result, revocation status hoặc credential metadata. Permission cache có thể lưu role, entitlement và kết quả authorization.

Các rủi ro:

- Session vẫn hợp lệ sau logout hoặc account disable.
- Permission cache giữ quyền cũ sau khi user bị hạ quyền.
- Revocation list hoặc token status bị cache quá lâu.
- Cache key không gắn với issuer, audience hoặc tenant.
- Session ID có thể đoán hoặc bị lộ trong log.
- Một entry session bị ghi đè hoặc chia sẻ giữa user.

Biện pháp:

- Dùng session ID ngẫu nhiên, không chứa thông tin cá nhân.
- Gắn session với identity và context cần thiết.
- Xác định TTL theo idle timeout và absolute lifetime.
- Invalidate khi logout, password reset, account disable hoặc privilege change.
- Với quyền nhạy cảm, dùng TTL ngắn hoặc kiểm tra trạng thái authoritative.
- Phân biệt token cache theo issuer, audience, subject và scope.
- Không lưu raw credential nếu chỉ cần kết quả xác minh tối thiểu.
- Ghi audit cho thay đổi session/permission cache có tác động cao.

Không dùng cache stale làm nguồn quyết định duy nhất cho quyền quản trị, chuyển tiền hoặc thao tác có tác động cao nếu policy yêu cầu trạng thái tức thời.

## 14. Cache dữ liệu nhạy cảm, mã hóa và data lifecycle

Cache có thể chứa bản sao của dữ liệu nhạy cảm dù database gốc được bảo vệ tốt. Dữ liệu có thể tồn tại trong memory, snapshot, swap, dump, backup, replica hoặc log.

Đánh giá:

- Dữ liệu nào được phép cache?
- Có cần cache toàn bộ record hay chỉ field tối thiểu?
- Dữ liệu có được phân loại theo mức nhạy cảm không?
- Cache memory có thể bị ghi ra swap hoặc dump không?
- Persistence có bật không và file nằm ở đâu?
- Backup có chứa cache entry hoặc session data không?
- Ai có thể truy cập host, console hoặc managed service snapshot?
- TTL và retention có phù hợp với mục đích không?

Biện pháp:

- Chỉ cache dữ liệu cần thiết.
- Giảm field và thời gian lưu đối với dữ liệu nhạy cảm.
- Mã hóa in transit và at rest theo threat model.
- Bảo vệ dump, snapshot, swap và backup.
- Hạn chế quyền đọc memory/diagnostic interface của host.
- Không ghi cache value vào application log.
- Xóa hoặc invalidate entry khi dữ liệu bị xóa hoặc classification thay đổi.
- Có quy trình purge và xác minh sau incident.

Encryption at rest của managed cache không bảo vệ dữ liệu khỏi principal đã được cấp quyền đọc cache. Authorization, network control và credential hygiene vẫn cần thiết.

## 15. Replication, clustering và consistency

Cache phân tán có thể dùng replication hoặc cluster để tăng availability và throughput. Cấu hình sai có thể làm mở rộng quyền truy cập, nhân bản dữ liệu nhạy cảm hoặc tạo trạng thái không nhất quán.

Các điểm cần kiểm tra:

- Replication link dùng authentication và encryption nào?
- Node/replica có cùng network boundary với client không?
- Cluster bus hoặc gossip port có bị expose không?
- Failover có thể đưa workload tới node không được bảo vệ tương đương không?
- ACL và config có đồng nhất giữa primary và replica không?
- Replication lag ảnh hưởng permission/session state ra sao?
- Key migration hoặc reshard có giữ đúng namespace không?
- Backup và snapshot có được bảo vệ như primary không?

### Consistency và quyền

Nếu permission cache hoặc revocation state được replicate bất đồng bộ, một node có thể tiếp tục trả trạng thái cũ sau khi node khác đã nhận invalidation. Xác định consistency requirement theo loại dữ liệu và chọn cơ chế phù hợp. Với trạng thái bảo mật quan trọng, cần fail closed hoặc xác minh lại nguồn authoritative khi không chắc chắn.

## 16. Eviction policy và hành vi khi cache đầy

Eviction là việc loại bỏ entry khi cache cần giải phóng bộ nhớ hoặc theo policy. Các thuật toán có thể dựa trên LRU, LFU, TTL hoặc policy riêng của engine.

Rủi ro:

- Entry permission/session quan trọng bị eviction sớm, làm tăng tải origin hoặc thay đổi behavior.
- Cache full khiến ghi thất bại và ứng dụng fallback không an toàn.
- Key cardinality cao làm đẩy entry nóng ra khỏi cache.
- Một tenant lấp đầy cache dùng chung.
- Memory limit không phù hợp gây restart hoặc failover.

Biện pháp:

- Xác định eviction policy và hành vi khi write fails.
- Tách cache theo workload hoặc data class nếu cần.
- Đặt quota và size limit theo tenant/namespace.
- Giám sát evicted keys, memory fragmentation và rejected writes.
- Không dùng cache làm nơi lưu duy nhất dữ liệu không thể tái tạo.
- Với session/permission, có fallback rõ và không mặc định cho phép khi cache miss/error.
- Kiểm tra capacity plan và load test có kiểm soát.

Cache miss không nên dẫn tới bypass authorization. Khi cache không khả dụng, ứng dụng phải truy vấn nguồn authoritative hoặc từ chối thao tác theo policy.

## 17. Cache key cardinality, cache pollution và multi-tenant fairness

Client có thể tạo nhiều biến thể request bằng query parameter, header hoặc resource ID. Nếu mỗi biến thể tạo một entry mới, cache có thể bị pollution và tiêu tốn memory.

Kiểm soát:

- Chỉ đưa query parameter có ý nghĩa vào key.
- Chuẩn hóa thứ tự query và encoding theo một quy tắc thống nhất.
- Bỏ qua tracking parameter không ảnh hưởng nội dung.
- Giới hạn độ dài key và số biến thể trên một identity.
- Áp dụng quota hoặc rate limit theo tenant.
- Theo dõi số key mới, hit ratio và eviction theo namespace.
- Tách workload có traffic hoặc độ nhạy cảm khác nhau.
- Không cho client tự chọn cache namespace tùy ý.

Fairness cần được xem xét trong cache dùng chung. Một tenant có thể tiêu thụ phần lớn memory hoặc connection pool khiến tenant khác bị ảnh hưởng dù không có truy cập dữ liệu chéo.

## 18. Cache poisoning qua HTTP header và URL normalization

Các lớp cache và origin có thể diễn giải request khác nhau. Sự khác biệt trong xử lý Host, path, query, percent-encoding, header trùng lặp hoặc content negotiation có thể tạo ra hai request được cache xem là giống nhau nhưng origin xử lý khác nhau.

Các điểm cần rà soát:

- Host và forwarded host có được chuẩn hóa và xác minh không?
- Path có xử lý encoded slash, dot segment, repeated slash và case giống origin không?
- Query parameter có được sắp xếp hoặc loại bỏ nhất quán không?
- Header nào được đưa vào cache key?
- Header nào bị strip, merge hoặc ghi đè ở proxy?
- Vary có được hỗ trợ đúng ở mọi lớp không?
- Response redirect có phụ thuộc request header không?
- Cache có lưu response 4xx/5xx hoặc response không mong muốn không?

Biện pháp là kiểm tra request normalization xuyên suốt CDN, proxy và origin; xác định canonical request representation; chỉ cache response đã được xác minh; và kiểm thử các biến thể request hợp lệ trong môi trường được phép.

## 19. Logging, monitoring và phát hiện bất thường

Cache cần telemetry đủ để xác định dữ liệu được phục vụ từ đâu, ai truy cập và thay đổi nào đã xảy ra. Không nên log toàn bộ value vì cache có thể chứa token, session hoặc dữ liệu cá nhân.

Các trường hữu ích:

- Cache instance/cluster và namespace.
- Key ID hoặc key hash đã được che, không nhất thiết log raw key.
- Operation: get, set, delete, expire, invalidate, flush hoặc admin.
- Hit/miss, TTL còn lại, size và eviction.
- Application/workload identity và tenant context.
- Source network, client version và environment.
- Latency, timeout, retry, connection count và memory use.
- ACL/auth failure và command bị từ chối.
- Invalidation event ID, producer và kết quả.
- Thay đổi config, persistence, replication và access policy.

### Cảnh báo

- Cache endpoint nhận kết nối từ workload hoặc subnet mới.
- Authentication failure hoặc ACL denial tăng đột biến.
- Command quản trị hoặc flush được gọi ngoài change window.
- Key cardinality, write rate hoặc memory tăng bất thường.
- Cache hit trả nội dung khác với origin hoặc sai tenant.
- Invalidation backlog, event failure hoặc replication lag tăng.
- Eviction/rejected write tăng nhanh.
- Cache miss đồng loạt gây tải origin.
- Entry session/permission tồn tại quá TTL hoặc sau revoke.
- Persistence/snapshot được bật hoặc tạo ngoài policy.

Không đưa token, cookie, session value hoặc dữ liệu nhạy cảm vào log. Dùng correlation ID và key hash để truy vết mà không phơi nội dung.

## 20. Inventory cho cache

Mỗi cache surface nên có bản ghi về dữ liệu, key policy, quyền và vòng đời.

| Trường | Nội dung cần ghi |
|---|---|
| Cache ID | Mã định danh |
| Type/engine | Browser, CDN, proxy, application, Redis, Memcached hoặc managed service |
| Environment | Development, staging, production |
| Network endpoint | Host, port, private/public, subnet và protocol |
| Owner | Nhóm ứng dụng và nhóm vận hành |
| Data class | Public, internal, confidential, personal hoặc credential-related |
| Producers | Workload có thể ghi entry |
| Consumers | Workload/user có thể đọc entry |
| Key schema | Namespace, tenant/user scope, version và normalization |
| TTL/freshness | TTL mặc định, max TTL và stale policy |
| Invalidation | Key/tag/version/event và purge workflow |
| Authentication | Client identity, credential và ACL |
| Authorization | Command/key pattern/tenant scope |
| Encryption | In transit, at rest và key management |
| Persistence | RDB/AOF/snapshot/backup và retention |
| Replication | Node, region, cluster bus và consistency |
| Capacity | Memory, object size, quota, eviction và rate limit |
| Monitoring | Hit/miss, latency, eviction, audit và alert |
| Evidence | Config, access policy, test result và review date |

### Nguồn khám phá

- Application config, source code và framework cache settings.
- CDN, reverse proxy và HTTP response header configuration.
- Browser/client cache behavior và service worker.
- Redis/Memcached config, ACL và network listener.
- Cloud managed cache inventory, subnet và endpoint.
- Kubernetes Secret/ConfigMap, workload env và Service.
- Firewall, security group, NetworkPolicy và flow log.
- Persistence, snapshot, backup và replication config.
- Application log, cache metrics và audit trail.
- Data catalog, service catalog và owner mapping.

Đối chiếu desired configuration, runtime behavior và access evidence. Một cache có thể không nằm trong CMDB nhưng vẫn được tạo bởi library hoặc sidecar; một endpoint private vẫn có thể truy cập từ workload không được phép.

## 21. Kiểm thử cache có kiểm soát

Kiểm thử chỉ thực hiện trên cache instance, tenant, account, hostname và môi trường đã được phê duyệt. Dùng dữ liệu giả lập, identity thử nghiệm và key namespace riêng. Không flush cache production hoặc tạo lượng key lớn để thử tải nếu chưa có phê duyệt cụ thể.

Các bước xác minh:

1. Đối chiếu cache engine, endpoint, owner và network scope với inventory.
2. Xác minh authentication và ACL theo từng workload.
3. Kiểm tra một workload không thể đọc/ghi namespace của ứng dụng khác.
4. Dùng hai user/tenant thử để xác minh cache key không trộn dữ liệu.
5. Kiểm tra cache hit, miss, TTL và stale behavior.
6. Xác minh permission/session revoke tạo invalidation trong thời gian yêu cầu.
7. Kiểm tra response public/private và Cache-Control ở browser, proxy và CDN.
8. Xác minh invalidation event có retry, idempotency và reconciliation.
9. Kiểm tra serialization schema và giới hạn kích thước/độ sâu.
10. Xác minh cache miss/error không bypass authorization.
11. Kiểm tra quota, eviction và behavior khi write fail bằng test load được giới hạn.
12. Đối chiếu audit, metrics và alert mà không log value nhạy cảm.

### Tiêu chí hoàn tất

- Mỗi cache có owner, data class và producer/consumer rõ ràng.
- Cache key phân tách đúng user/tenant và representation.
- Client chỉ truy cập đúng namespace và command được phép.
- TTL, stale policy và invalidation đáp ứng yêu cầu dữ liệu/quyền.
- Cache miss hoặc lỗi không làm rộng quyền.
- Network endpoint không public và chỉ nhận nguồn cần thiết.
- Dữ liệu nhạy cảm được bảo vệ trong memory, persistence, dump và backup.
- Có monitoring cho hit/miss, eviction, invalidation, ACL và config change.

## 22. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Cache key chỉ dựa trên URL trong response theo user | Rò rỉ dữ liệu giữa người dùng | Phân tách theo identity/tenant hoặc không cache shared |
| Shared cache lưu response cá nhân | Cache trả dữ liệu cho request khác | Dùng private/no-store hoặc cache scope đúng |
| Trust header do client gửi | Cache key hoặc origin response bị điều khiển sai | Strip/overwrite header ở edge |
| Cache server mở cho toàn VPC | Workload không liên quan có thể truy cập | Network segmentation và client identity |
| Một credential toàn quyền dùng chung | Compromise một app ảnh hưởng toàn cache | ACL/user riêng theo workload |
| Prefix tenant nhưng không có ACL | Client có thể đọc key tenant khác | Enforce key scope hoặc instance riêng |
| TTL permission quá dài | Quyền cũ còn hiệu lực sau revoke | TTL ngắn và invalidation fail-safe |
| Invalidation chỉ chạy ở một lớp | Nội dung cũ vẫn tồn tại ở lớp khác | Inventory mọi cache layer và purge có xác minh |
| Deserialize object không tin cậy | Parser/runtime risk hoặc dữ liệu sai schema | Format an toàn, schema validation và writer isolation |
| Không giới hạn key cardinality | Cache pollution và memory exhaustion | Normalize key, quota và rate limit |
| Cache miss fallback cho phép truy cập | Bypass authorization khi cache lỗi | Query authoritative hoặc fail closed |
| Dump/snapshot chứa dữ liệu nhạy cảm không bảo vệ | Rò rỉ qua backup/diagnostic path | Encryption, access control và retention |

## 23. Ưu tiên rủi ro

Đánh giá dựa trên loại dữ liệu, khả năng truy cập, mức phân tách key, quyền client và tác động khi cache bị lạm dụng.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Shared cache dùng URL key cho response theo user/tenant | Rò rỉ dữ liệu giữa người dùng hoặc tổ chức | Rất cao |
| Cache server public hoặc không authentication | Đọc/sửa/xóa dữ liệu và ảnh hưởng dịch vụ | Rất cao |
| Permission/session cache không invalidated khi revoke | Quyền đã thu hồi vẫn được chấp nhận | Cao |
| Cache chứa token/credential nhưng dump/backup truy cập rộng | Rò rỉ credential | Cao |
| Một workload có quyền flush hoặc quản trị toàn cache | Có thể gây gián đoạn nhiều ứng dụng | Cao |
| Cache key cardinality không giới hạn | Cạn memory và tăng tải origin | Trung bình đến cao |
| Asset public versioned với TTL dài | Có thể phù hợp nếu nội dung immutable | Theo dõi |
| Cache entry stale cho dữ liệu ít nhạy cảm | Nội dung cũ trong khoảng chấp nhận | Theo policy |

Không xếp hạng chỉ dựa trên công nghệ cache hoặc hit ratio. Cần biết dữ liệu nào được lưu, ai có thể truy cập, key được tạo ra sao và điều gì xảy ra khi entry stale, bị sửa hoặc biến mất.

## 24. Quản lý thay đổi và vòng đời cache

Cache surface thay đổi khi thêm endpoint, đổi key schema, tăng TTL, bật persistence, thêm replica, thay ACL hoặc chuyển sang CDN/provider mới.

| Giai đoạn | Việc cần làm |
|---|---|
| Thiết kế | Xác định data class, producer/consumer, key, TTL và invalidation |
| Review | Kiểm tra tenant isolation, ACL, network, serialization và failure mode |
| Triển khai | Cấu hình identity, TLS, private endpoint, quota và monitoring |
| Vận hành | Theo dõi hit/miss, eviction, latency, invalidation và access |
| Thay đổi | Version key/schema, đánh giá cache migration và stale data |
| Thu hồi | Purge entry, revoke credential, xóa snapshot và cập nhật inventory |

Mỗi ngoại lệ như cache dữ liệu nhạy cảm, tăng TTL hoặc mở command quản trị cần có owner, lý do, phạm vi và thời hạn. Khi đổi schema hoặc key, phải có kế hoạch xử lý entry cũ và tránh đọc dữ liệu không tương thích.

## 25. Ví dụ áp dụng: cache hồ sơ theo tenant

Một nền tảng SaaS có API trả thông tin hồ sơ khách hàng. Nhiều application instance dùng chung Redis để cache kết quả. Ban đầu, key chỉ gồm prefix profile và mã hồ sơ do client gửi. Nhóm phát hiện hai tenant có thể có mã hồ sơ trùng nhau; response còn chứa field chỉ dành cho role quản trị.

Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Tenant context | Xác định từ identity đã xác thực | Không tin tenant ID do client tự khai |
| Authorization | Kiểm tra quyền trên profile trước khi đọc | Object-level authorization |
| Cache key | Tenant, profile ID, representation version và access scope cần thiết | Canonical key schema |
| Redis ACL | User riêng cho profile service | Chỉ đọc/ghi prefix được cấp |
| TTL | Ngắn theo mức thay đổi dữ liệu | Invalidation khi profile hoặc quyền thay đổi |
| Network | Private subnet và source allowlist | Chỉ profile workload kết nối |
| Monitoring | Hit/miss, ACL denial và invalidation lag | Không log raw profile value |

Nhóm tách response public và response phụ thuộc quyền thành hai representation khác nhau. Dữ liệu quản trị không được cache trong key dùng chung cho user thông thường. Khi role của user thay đổi hoặc profile bị xóa, event invalidation được phát tới application cache và distributed cache; consumer có retry và reconciliation.

Kiểm thử staging dùng hai tenant có cùng profile ID giả lập. Nhóm xác minh tenant A không nhận entry của tenant B, user thường không nhận representation quản trị, Redis user của dịch vụ khác không đọc được prefix profile và cache miss vẫn gọi authorization trước khi trả dữ liệu. Họ cũng kiểm tra revoke quyền trong thời gian yêu cầu và xác minh snapshot/persistence có access policy phù hợp.

Ví dụ cho thấy cache key, authorization, ACL và invalidation phải cùng bảo vệ một ranh giới dữ liệu. Chỉ thêm tenant ID vào key không đủ nếu client có thể tự chọn tenant hoặc cache credential có quyền đọc mọi prefix.

## 26. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số cache instance/namespace theo môi trường và data class.
- Tỷ lệ cache có owner, producer và consumer được ghi nhận.
- Tỷ lệ key schema có tenant/user scope khi cần.
- Số workload có quyền all-key hoặc admin command.
- Số cache endpoint public hoặc nhận kết nối ngoài allowlist.
- Hit ratio, miss rate, latency và origin load.
- Eviction, rejected write, memory usage và key cardinality.
- Invalidation lag và số event retry/dead-letter.
- Số trường hợp permission/session cache quá hạn.
- Số ACL denial, authentication failure và command quản trị.
- Số snapshot/dump/backup có chứa dữ liệu nhạy cảm.
- Thời gian hoàn tất purge sau yêu cầu thu hồi.

Định nghĩa rõ mẫu số và nguồn telemetry. Hit ratio cao không chứng minh cache an toàn; cần theo dõi cả isolation, authorization, invalidation và data lifecycle.

## 27. Danh sách tự kiểm tra

Trước khi coi cache đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê browser, CDN, proxy, application, database và distributed cache chưa?
2. Mỗi cache có owner, data class, producer và consumer rõ ràng không?
3. Cache key có bao gồm mọi thuộc tính làm thay đổi nội dung/quyền không?
4. Tenant/user scope có được xác định từ identity đã xác thực không?
5. Response riêng tư có bị cache trong shared cache không?
6. Cache poisoning qua Host, forwarded header, path, query hoặc Vary đã được xem xét chưa?
7. TTL và stale policy có phù hợp với dữ liệu và quyền không?
8. Logout, revoke, account disable và data deletion có invalidation đầy đủ không?
9. Cache endpoint có private, segmentation và source restriction không?
10. Authentication, ACL, command permission và key namespace có scope tối thiểu không?
11. Serialization có schema validation, versioning và parser an toàn không?
12. Session/token/permission cache có failure behavior rõ và fail closed khi cần không?
13. Persistence, replica, dump, snapshot và backup có được bảo vệ không?
14. Quota, key cardinality, eviction và cache stampede có được kiểm soát không?
15. Log, audit, alert và quy trình purge có thể truy nguyên mà không lộ value nhạy cảm không?

Nếu chưa thể trả lời, hãy ghi rõ cache layer, key schema, dữ liệu, identity, TTL, invalidation path và người chịu trách nhiệm xác minh. Một cache inventory hữu ích phải cho biết dữ liệu nào được giữ ở đâu, ai có thể đọc/ghi, điều kiện nào làm các request dùng chung entry và cách hệ thống thu hồi dữ liệu hoặc quyền sau khi trạng thái nguồn thay đổi.
