# Bản đồ các loại cache trong ứng dụng và hạ tầng

## 1. Mục tiêu và cách đọc bản đồ

Khi một yêu cầu mất 500 ms để trả dữ liệu, không nhất thiết phải tối ưu ngay câu SQL hoặc tăng số lượng máy chủ. Có thể dữ liệu ấy đã được tính, tải hoặc truy vấn trước đó. **Cache** lưu một bản sao có thể tái sử dụng để giảm số lần đi tới nguồn dữ liệu hoặc thực hiện lại công việc đắt đỏ.

Tuy nhiên, nói “thêm Redis để tăng tốc” chưa đủ để thiết kế cache. Một hệ thống thực tế có nhiều lớp cache: trình duyệt, CDN, proxy, tiến trình ứng dụng, cụm Redis, ORM, database và hệ điều hành. Mỗi lớp phục vụ một đối tượng, giữ một dạng dữ liệu và có quy tắc hết hạn khác nhau.

Sau bài học này, bạn có thể:

- Xác định các lớp cache xuất hiện trên đường đi của một HTTP request và cả những cache nằm ngoài đường đi đó.
- Phân biệt cache ở client, edge, ứng dụng, tầng dữ liệu và hạ tầng theo **vị trí, phạm vi chia sẻ, nội dung và nguồn chân lý**.
- Lựa chọn cache key, TTL, chính sách loại bỏ và invalidation phù hợp với yêu cầu độ mới.
- Nhận diện trường hợp nên dùng **Caffeine**, **Redis** hoặc **Spring Cache** và giới hạn của từng công cụ.
- Phác thảo cách đo hiệu quả bằng latency, hit ratio, tải nguồn dữ liệu, bộ nhớ và số lần dữ liệu cũ được phục vụ.

Trong module **DATA_CACHING**, mục tiêu xuyên suốt là giảm độ trễ và tải nguồn dữ liệu **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Cache có ích khi chi phí duy trì bản sao nhỏ hơn lợi ích tái sử dụng; bản sao không tự trở thành nguồn chân lý.

### Bốn câu hỏi bắt buộc trước khi thêm một cache

1. **Cache cái gì?** HTTP response, đối tượng nghiệp vụ, kết quả tính toán, bản ghi, trang dữ liệu hay byte của file?
2. **Cache ở đâu và ai nhìn thấy?** Một tab, một thiết bị, một instance ứng dụng, mọi instance hay nhiều người dùng trên toàn cầu?
3. **Dữ liệu được phép cũ bao lâu?** Vài giây, vài phút, một ngày hay tuyệt đối phải đối chiếu nguồn chân lý?
4. **Điều gì xảy ra khi cache miss, lỗi hoặc bị xóa?** Hệ thống phải có đường lấy lại dữ liệu và chịu được tải tăng đột ngột.

## 2. Bản đồ tổng thể: một request có thể gặp những cache nào?

Giả sử người dùng truy cập trang chi tiết sản phẩm. Các điểm có khả năng trả dữ liệu từ cache được mô tả như sau:

~~~mermaid
flowchart LR
    U["Người dùng"] --> C["Client<br/>Browser / mobile cache"]
    C --> E["Edge<br/>CDN"]
    E --> G["Gateway / reverse proxy"]
    G --> A["Ứng dụng / API"]
    A --> L1["Cache cục bộ<br/>Caffeine"]
    L1 --> L2["Cache dùng chung<br/>Redis"]
    L2 --> D["Database<br/>Nguồn chân lý"]
    D --> S["Storage"]
~~~

**Cách đọc:** đây là đường tìm kiếm dữ liệu *khi cần đi sâu hơn*, không phải mỗi request luôn đi qua mọi cache. Nếu browser có bản sao còn dùng được, request có thể không rời thiết bị; CDN hit thì không cần gọi API; Caffeine hit thì ứng dụng không cần gọi Redis; Redis hit thì database không nhận truy vấn đó. Trong thực tế, ứng dụng có thể bỏ qua một tầng hoặc dùng cache song song cho nhiều nhóm dữ liệu.

Một số cache còn chạy ở các nhánh khác:

- **DNS cache** lưu kết quả phân giải tên miền trước khi client kết nối đến server; nó không lưu JSON hay HTML của ứng dụng.
- **ORM cache** giữ entity, query result hoặc dữ liệu trong một phiên làm việc; nó nằm giữa mã truy cập dữ liệu và database.
- **Database buffer pool**, **OS page cache** và **storage cache** giữ trang dữ liệu hoặc block I/O, giúp giảm đọc đĩa ngay cả khi ứng dụng thực sự gửi SQL.
- **CPU cache** (L1/L2/L3 của bộ xử lý) tăng tốc truy cập bộ nhớ ở mức phần cứng. Tên “L1/L2” này **không liên quan** đến cách gọi cache ứng dụng L1 (local) và L2 (distributed).

Để định vị nhanh, hãy hỏi: *Nếu cache này hit thì thành phần nào ở phía sau được tránh phải làm việc?* Câu trả lời quyết định lợi ích về mạng, CPU, truy vấn database hay disk I/O.

## 3. Nhóm cache theo vị trí triển khai

### 3.1. Cache ở phía người dùng và biên mạng

| Loại | Thường giữ gì? | Phạm vi | Tác dụng và lưu ý |
| --- | --- | --- | --- |
| **Browser HTTP cache** | HTML, CSS, JavaScript, ảnh, HTTP response được cho phép cache | Một trình duyệt / hồ sơ người dùng | Giảm request và lưu lượng; hành vi phụ thuộc các HTTP cache headers. |
| **Service worker / offline cache** | Tài nguyên, response hoặc dữ liệu do ứng dụng web quản lý | Một origin trên thiết bị | Cho phép chiến lược offline, stale-while-revalidate; ứng dụng phải quản lý vòng đời và phiên bản cache. |
| **Mobile app local cache** | JSON, ảnh, metadata, kết quả đồng bộ | Một ứng dụng / thiết bị | Giảm mạng và hỗ trợ offline; phải cân nhắc dữ liệu nhạy cảm và đồng bộ sau kết nối lại. |
| **CDN / edge cache** | Static assets, ảnh đã biến đổi, HTML hoặc API response công khai | Nhiều điểm biên gần người dùng | Giảm RTT về origin và tải server; phải thiết kế cache key, TTL, purge và phân biệt response công khai / cá nhân hóa. |
| **Reverse proxy / API gateway cache** | HTTP response, fragment hoặc microcache | Một gateway, cụm gateway | Chặn yêu cầu lặp trước application; cần xử lý header, query, authorization và cache poisoning. |
| **DNS resolver cache** | Bản ghi DNS và thời hạn của chúng | Thiết bị, resolver, mạng | Giảm tra cứu DNS; TTL DNS không quyết định độ mới của dữ liệu nghiệp vụ. |

**Ví dụ HTTP:** file tĩnh có tên chứa hash nội dung như `app.a82f1.js` có thể dùng thời gian cache dài vì bản build mới sẽ tạo URL mới. Ngược lại, API trả số dư, giá ưu đãi riêng hoặc thông tin tài khoản phải xem xét kỹ khả năng cache ở shared proxy/CDN; thông thường tránh lưu trên cache dùng chung.

Các header quan trọng:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v7"
Vary: Accept-Language
~~~

- `max-age` định nghĩa độ tươi tối đa (tính bằng giây) cho cache thông thường; `s-maxage` áp dụng cho shared cache nếu được hỗ trợ.
- `ETag` cho phép client kiểm tra lại bằng `If-None-Match` và nhận `304 Not Modified` khi nội dung không đổi. **Revalidation** vẫn có thể phát sinh request đến máy chủ.
- `Vary` báo rằng response thay đổi theo các request header được nêu; CDN còn có thể yêu cầu cấu hình cache key riêng.
- `private` chỉ cho phép cache riêng tư (nếu phù hợp), trong khi `no-store` yêu cầu không lưu response. `no-cache` **không** đồng nghĩa “không được lưu”; nó yêu cầu xác thực lại trước khi tái sử dụng.
- `stale-while-revalidate` có thể cho phép trả bản cũ trong một khoảng xác định khi tái xác thực, nếu cache hỗ trợ. Dùng nó khi nghiệp vụ chấp nhận sự cũ tạm thời.

**Phân biệt:** CDN cache HTML và CDN cache ảnh tuy cùng ở edge nhưng thường cần chính sách hoàn toàn khác. Tài nguyên có URL phiên bản có thể cache lâu; HTML trỏ tới tài nguyên mới thường cần TTL ngắn hoặc revalidation.

### 3.2. Cache trong ứng dụng và giữa các instance

| Loại | Dữ liệu thường gặp | Được chia sẻ bởi | Ưu điểm | Điểm yếu chính |
| --- | --- | --- | --- | --- |
| **Local in-process cache** (ví dụ Caffeine) | Danh mục, cấu hình, kết quả hàm, lookup nhỏ | Thread trong **cùng một instance** | Truy cập rất nhanh, không tốn một round trip mạng | Mỗi instance giữ bản sao riêng; bộ nhớ bị nhân lên và invalidation nhiều node khó hơn |
| **Distributed / shared cache** (ví dụ Redis, Memcached) | Session phù hợp, object đã serialize, query result, rate limit state | Nhiều instance cùng truy cập | Dùng chung dữ liệu, quy tắc hết hạn tập trung, mở rộng quy mô tốt | Có độ trễ mạng, chi phí serialize và vận hành; có thể thành điểm nghẽn/hỏng |
| **Application computation cache / memoization** | Kết quả tính toán từ cùng một bộ đầu vào | Theo đối tượng, process hoặc backing store | Tránh tính toán lặp, hữu ích với tác vụ CPU đắt đỏ | Hàm phải đủ ổn định theo input; dễ quên yếu tố quyền truy cập hoặc phiên bản thuật toán |
| **Framework abstraction** (Spring Cache) | Kết quả gọi method qua cache provider | Phụ thuộc provider được cấu hình | Tách logic nghiệp vụ khỏi thao tác get/put/evict | Abstraction **không phải** một nơi lưu trữ; không tự xử lý đồng bộ đa tầng hoặc giao dịch |

**Caffeine** là lựa chọn hợp lý khi cần độ trễ cực thấp, working set vừa bộ nhớ một instance và dữ liệu có thể được nạp lại. **Redis** hợp lý khi nhiều instance cần dùng chung bản sao hoặc cần truy cập cache từ nhiều dịch vụ. **Spring Cache** cung cấp các annotation như `@Cacheable`, `@CachePut`, `@CacheEvict` và chọn provider qua `CacheManager`; chọn Spring Cache không tự động tạo một kiến trúc local + Redis.

Một cache Redis có thể được triển khai theo cụm và sao chép, nhưng đó vẫn là dữ liệu cache. Nếu Redis tạm thời không truy cập được, ứng dụng phải có chiến lược fallback, giới hạn tải về database và timeout hợp lý.

### 3.3. Cache ở tầng truy cập dữ liệu, hệ điều hành và phần cứng

| Loại | Đơn vị được cache | Ai vận hành / kiểm soát | Điều cần nhớ |
| --- | --- | --- | --- |
| **ORM first-level cache** | Entity trong persistence context / session | ORM (ví dụ Hibernate) | Thường gắn với một session/transaction; không thay thế cache liên request. |
| **ORM second-level cache** | Entity / collection theo vùng cache | ORM + cache provider | Có thể chia sẻ giữa session; phải hiểu concurrency strategy và các đường ghi nằm ngoài ORM. |
| **ORM query cache** | Tham chiếu hoặc kết quả truy vấn theo điều kiện | ORM | Khó hiệu quả với bộ lọc biến thiên mạnh; phải đánh giá độ mới và invalidation. |
| **Database buffer pool** | Data page / index page | Database engine | Làm truy vấn ít phải đọc disk, nhưng SQL, locking và CPU vẫn có chi phí. |
| **Database result cache** (nếu engine hoặc dịch vụ cung cấp) | Kết quả câu truy vấn | Database engine hoặc dịch vụ DB | Không phải database nào cũng có; chính sách phụ thuộc engine và phiên bản. |
| **OS page cache / filesystem cache** | File page / block | Hệ điều hành | Giảm disk I/O; ứng dụng không tự điều khiển TTL như cache key-value. |
| **SSD / storage controller cache** | Block I/O | Phần cứng / storage stack | Cải thiện truy cập vật lý, không đảm bảo freshness nghiệp vụ. |
| **CPU L1/L2/L3 cache** | Cache line của bộ nhớ | CPU/hardware | Do phần cứng quản lý; không dùng TTL, key hay Redis để điều khiển. |

Ví dụ: Redis miss khiến database phải chạy SQL, nhưng SQL đó có thể đọc các index page đã nằm trong buffer pool. Vì thế **cache miss ở một tầng không đồng nghĩa miss ở mọi tầng**; cũng không thể tính lợi ích tiết kiệm database bằng cách chỉ đo tỉ lệ hit Redis mà bỏ qua chi phí SQL và I/O thực tế.

## 4. Những trục phân loại độc lập với vị trí

Hai cache cùng nằm ở ứng dụng vẫn có hành vi rất khác nhau. Khi thiết kế, cần phân loại thêm:

| Trục | Các lựa chọn thường gặp | Câu hỏi thiết kế |
| --- | --- | --- |
| **Phạm vi** | Private client, process-local, cluster-shared, public edge | Người dùng / instance nào có quyền dùng chung bản sao? |
| **Hình dạng** | Full HTTP response, object, query result, fragment, page/block, kết quả tính toán | Cache nguyên output hay một phần đủ tái sử dụng? |
| **Nguồn chân lý** | Database, dịch vụ khác, object storage, cấu hình, tính toán xác định | Khi khác nhau, giá trị nào là đúng? |
| **Khởi tạo** | Lazy/on demand, warmup/preload | Cache lạnh sẽ tạo tải thế nào? |
| **Cập nhật** | TTL, explicit invalidation, versioned key, event-driven, revalidation | Ai và khi nào làm cho bản sao không còn hợp lệ? |
| **Thay thế mục** | LRU, LFU, TinyLFU/ước lượng tần suất, size/weight, random | Khi hết bộ nhớ, mục nào bị loại? |
| **Chế độ nhất quán** | Chấp nhận eventual consistency; kiểm tra lại nguồn; cơ chế đồng bộ chặt hơn | Được phép trả dữ liệu cũ tới mức nào? |
| **Đường truy cập** | Cache-aside, read-through, write-through, write-behind | Ứng dụng hay tầng cache chịu trách nhiệm nạp/ghi? |

**TTL khác eviction.** TTL xác định đến khi nào một mục không còn đủ điều kiện được sử dụng theo chính sách hết hạn. Eviction là việc loại mục vì cần nhường chỗ hoặc theo chính sách quản lý dung lượng, ngay cả khi mục chưa hết hạn. Một hệ thống vừa cần TTL/điều kiện invalidation, vừa cần giới hạn bộ nhớ.

**Hit ratio khác tính đúng đắn.** Hit ratio 99% không có nghĩa 99% dữ liệu đúng. Cache phục vụ cùng một bản sao đã lỗi thời nhiều lần cũng có thể đạt hit ratio rất cao.

## 5. Ba tình huống giúp chọn đúng lớp

### Tình huống A: Tài nguyên tĩnh của website

Đầu vào: file `app.a82f1.js` của bản phát hành hiện tại, nhiều người dùng ở nhiều quốc gia.

- **Lớp phù hợp:** browser cache và CDN cache.
- **Khóa:** URL đã gắn phiên bản hoặc content hash; có thể thêm những chiều phân biến thể thật sự cần thiết.
- **Độ mới:** có thể TTL dài vì thay đổi nội dung tạo URL mới.
- **Invalidation:** phát hành URL mới; hạn chế phụ thuộc vào purge thủ công.
- **Lợi ích:** giảm băng thông origin, RTT và số request đi vào backend.

Nếu file cũ bị ghi đè trên cùng URL trong khi vẫn đặt TTL dài, người dùng có thể tiếp tục nhận mã cũ. Vấn đề nằm ở chiến lược versioning, không phải chỉ ở mức TTL.

### Tình huống B: API danh mục sản phẩm đọc nhiều, cập nhật ít

Một hệ thống có sáu instance ứng dụng phục vụ tra cứu chi tiết sản phẩm. Các request lặp lại trong vài phút.

- **L1 Caffeine (per instance):** giữ bản sao “nóng” trong khoảng ngắn, ví dụ 15 giây, để giảm độ trễ tới Redis.
- **L2 Redis (dùng chung):** giữ bản sao lâu hơn, ví dụ 120 giây, để giảm truy vấn database trên toàn cụm.
- **Database:** nguồn chân lý chứa danh mục đã được xác nhận.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API instance
    participant L as L1 Caffeine
    participant R as L2 Redis
    participant D as Database
    C->>A: GET /products/123
    A->>L: get(key)
    alt L1 hit
        L-->>A: Product
    else L1 miss
        A->>R: GET key
        alt L2 hit
            R-->>A: Product
        else L2 miss
            A->>D: SELECT product
            D-->>A: Product
            A->>R: SET key EX ttl
        end
        A->>L: put(key, Product)
    end
    A-->>C: Product response
~~~

Đây là mô hình **cache-aside nhiều tầng**. Cache chỉ xuất hiện khi cần; việc đọc Redis và database phải có timeout, xử lý lỗi và giới hạn số request đồng thời phù hợp. Cùng một sản phẩm có thể tồn tại ở L1 của nhiều instance. Vì vậy:

- Evict Redis **không tự xóa** mọi L1 Caffeine.
- Sau khi cập nhật database, cần chiến lược invalidation các bản sao liên quan: phát event, tăng version của key, hoặc chấp nhận TTL ngắn theo yêu cầu nghiệp vụ.
- TTL 15 giây ở L1 và 120 giây ở L2 **không có nghĩa** dữ liệu luôn cũ tối đa 15 giây. Nếu L1 nạp một bản cũ từ Redis ngay trước khi bản Redis hết hạn, thời gian dữ liệu cũ được phục vụ có thể kéo dài thêm.
- Nếu có nhiều vùng/tenant/ngôn ngữ, khóa cache phải phân biệt đúng các biến thể có ảnh hưởng đến kết quả.

Ví dụ một khóa có cấu trúc rõ ràng:

~~~text
catalog:v3:tenant:42:product:123:locale:vi-VN
~~~

`catalog` thể hiện miền dữ liệu; `v3` hỗ trợ đổi schema/logic; `tenant` và `locale` tránh dùng nhầm dữ liệu giữa các đối tượng. Không đưa token truy cập, dữ liệu bí mật hoặc PII không cần thiết vào key. Không nối trực tiếp các chuỗi nhập liệu không giới hạn mà không có quy tắc chuẩn hóa, giới hạn độ dài và phân cách rõ ràng.

### Tình huống C: Tồn kho và số dư thay đổi liên tục

Giả sử còn một đơn vị hàng, hai khách đặt mua đồng thời. Cả hai nhìn thấy cache “còn hàng” không có nghĩa cả hai đều được phép trừ tồn kho. Với dữ liệu có ràng buộc bất biến:

- Cache có thể phục vụ **hiển thị tham khảo**, nếu sản phẩm cho phép.
- **Quyết định đặt hàng, khấu trừ tồn hoặc chuyển tiền** phải dựa trên cơ chế đúng đắn ở nguồn chân lý: transaction, optimistic locking, ràng buộc database hoặc cơ chế điều phối tương đương.
- Cache TTL ngắn chỉ làm giảm xác suất nhìn thấy dữ liệu cũ; **không chứng minh** tính nhất quán.
- Các response cá nhân hóa cần chính sách cache riêng và kiểm soát quyền truy cập ở từng lớp.

Khi độ chính xác quan trọng hơn việc tiết kiệm vài mili-giây, có thể đọc trực tiếp nguồn chân lý ở điểm ra quyết định. Cache không phải câu trả lời mặc định cho mọi truy vấn.

## 6. Chiến lược đọc và ghi qua cache

| Mẫu | Đường đọc / ghi | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Cache-aside / lazy loading** | Ứng dụng đọc cache; miss thì đọc nguồn và điền cache. Ghi nguồn rồi evict/cập nhật bản sao. | Phổ biến với Caffeine, Redis và dữ liệu đọc nhiều | Race giữa đọc-điền cache và cập nhật; cold miss; stampede |
| **Read-through** | Thành phần cache tự gọi loader khi miss | Khi có thư viện/lớp wrapper hỗ trợ | Dễ che chi phí nạp nguồn; cần timeout và kiểm soát lỗi |
| **Write-through** | Ghi đi qua cache và cập nhật nguồn theo một hợp đồng xác định | Khi tầng cache hỗ trợ rõ ràng | Phải biết thứ tự commit và cách xử lý ghi thất bại một phần |
| **Write-behind / write-back** | Ghi cache trước, đẩy xuống nguồn bất đồng bộ | Khối lượng ghi lớn và chấp nhận trì hoãn | Có thể mất dữ liệu nếu chưa flush, cần durability/retry/order/idempotency |
| **Refresh-ahead** | Chủ động làm mới mục được dùng thường xuyên | Key nóng, loader tốn thời gian | Tăng tải nền; có thể trả bản cũ trong lúc refresh |
| **Versioned key** | Tạo key mới khi phiên bản dữ liệu hoặc thuật toán đổi | Static asset, snapshot, config, schema biến đổi | Key cũ cần TTL/cleanup để tránh rò rỉ dung lượng |

**Cẩn thận với thứ tự ghi và invalidation:** “cập nhật DB rồi xóa cache” có thể gặp race với một request đang đọc giá trị cũ và điền lại cache. Nếu cần bảo đảm mạnh hơn, cân nhắc revision/version, compare-and-set, event sau commit, outbox hoặc thiết kế transaction thích hợp. Xóa cache trong cùng một phương thức nghiệp vụ chưa chắc đồng bộ với thời điểm transaction thực sự commit.

### Cache stampede: một miss biến thành hàng nghìn truy vấn

Giả sử 4.000 request đồng thời truy cập một sản phẩm “hot”, đúng lúc mục Redis hết TTL. Nếu tất cả miss và cùng truy vấn database, cache đã giảm được tải bình thường nhưng lại tạo một đợt đột biến tại thời điểm hết hạn.

Những cách giảm rủi ro:

1. **Single-flight/request coalescing:** chỉ một loader thực hiện công việc cho cùng key trong một phạm vi điều phối; các request còn lại chờ kết quả. Phân biệt khóa cục bộ với khóa/phối hợp phân tán.
2. **TTL jitter:** thêm độ lệch ngẫu nhiên có giới hạn để các key không đồng loạt hết hạn.
3. **Stale-while-revalidate:** trả bản cũ tạm thời khi nghiệp vụ chấp nhận và có quá trình refresh kiểm soát.
4. **Prewarm:** nạp trước nhóm key dự kiến sẽ nóng, không preload toàn bộ vô điều kiện.
5. **Giới hạn tải xuống nguồn:** timeout, concurrency limit, backpressure, circuit breaker và fallback có chủ đích khi cache lỗi.

Cache penetration là hiện tượng các request liên tục hỏi key không tồn tại, khiến mọi lần đều miss và truy vấn nguồn. Có thể dùng **negative caching** cho “không tìm thấy” với TTL ngắn, nhưng phải tách rõ kết quả “không tồn tại” khỏi “không có quyền truy cập” và lỗi tạm thời. Bloom filter có thể hữu ích ở quy mô lớn, song vẫn có false positive và không thay thế kiểm tra nguồn chân lý.

## 7. Thực hành nhận diện Caffeine, Redis và Spring Cache

Các ví dụ dưới đây minh họa công cụ ở những **vai trò khác nhau**. Chúng không phải mã cấu hình sẵn một cụm cache hai tầng hoàn chỉnh.

### 7.1. Caffeine: cache trong một tiến trình Java

~~~java
Cache<String, ProductDto> localCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();

ProductDto product = localCache.get(
    "catalog:v3:tenant:42:product:123",
    key -> loadProductFromSource(key)
);
~~~

Đoạn mã tạo một cache có giới hạn khoảng 10.000 entry và hạn sử dụng 15 giây kể từ lần ghi. Hàm loader chỉ được gọi khi cần nạp giá trị chưa có hoặc không còn hợp lệ; Caffeine có cơ chế hợp nhất tính toán cho cùng key trong **một cache instance** khi dùng phương thức nạp phù hợp. `recordStats()` giúp quan sát hit/miss và eviction, nhưng cần đưa số liệu đến hệ thống metrics của ứng dụng.

Không nên suy ra `maximumSize(10_000)` tương ứng một lượng RAM cố định: object có kích thước khác nhau. Với dữ liệu lớn, cân nhắc `maximumWeight` và `weigher` phù hợp, sau đó theo dõi heap/GC. Caffeine không tự đồng bộ cache giữa các JVM.

### 7.2. Redis: cache dùng chung qua mạng

~~~redis
SET catalog:v3:tenant:42:product:123 "{\"id\":123,\"name\":\"Bàn phím\"}" EX 120
GET catalog:v3:tenant:42:product:123
TTL catalog:v3:tenant:42:product:123
DEL catalog:v3:tenant:42:product:123
~~~

`EX 120` đặt TTL 120 giây cùng thao tác ghi. `TTL` cho biết thời gian còn lại (hoặc mã đặc biệt nếu key không tồn tại/không có hạn); `DEL` xóa key. Mọi instance dùng cùng tên key trong cùng Redis deployment sẽ truy cập cùng bản sao. Thực tế phải thiết kế serializer, schema version, giới hạn kích thước value và chính sách lưu trữ phù hợp.

Redis sử dụng chính sách hết hạn key và **maxmemory eviction** là hai cơ chế riêng. Chính sách eviction chỉ có hiệu lực khi chạm giới hạn bộ nhớ đã cấu hình; chế độ như `allkeys-lru` và `volatile-ttl` có phạm vi lựa chọn key khác nhau. Đừng giả định “đã đặt TTL thì chắc chắn Redis không bao giờ đầy RAM”, hoặc bật eviction mà không hiểu ảnh hưởng đến key dùng cho mục đích khác cache.

### 7.3. Spring Cache: abstraction cho việc cache method

Ví dụ Spring Boot dùng Redis làm provider cho một cache tên `productDetails`:

~~~java
@Configuration
@EnableCaching
class CacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(90))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "'v1:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductDto findProduct(String tenantId, String productId) {
        return repository.findView(tenantId, productId);
    }
}
~~~

Hệ thống cần các dependency cache và Spring Data Redis, cấu hình kết nối, serializer và cách xử lý lỗi phù hợp môi trường triển khai. Ví dụ để mặc định serialization đơn giản cho mục đích minh họa; trong ứng dụng thật cần quy ước value format có khả năng nâng cấp, an toàn và quan sát được. TTL nên được cấu hình theo **từng cache** khi nhóm dữ liệu có độ mới khác nhau.

Khi gọi `findProduct` **qua Spring proxy**, Spring Cache sẽ lấy dữ liệu từ Redis nếu có và gọi repository khi miss. Những điểm dễ nhầm:

- **Self-invocation:** một method trong cùng object gọi trực tiếp method có `@Cacheable` thường bỏ qua cơ chế proxy.
- **Tên và tham số key:** `#p0`, `#p1` là tham số thứ nhất, thứ hai; bắt buộc bảo đảm chúng chứa mọi chiều ảnh hưởng kết quả, kể cả tenant, vai trò hay locale nếu có.
- **`@CacheEvict`:** dùng để xóa cache phù hợp khi dữ liệu đổi, nhưng phải kiểm tra thời điểm commit giao dịch và các instance local khác.
- **`@Cacheable(sync = true)`:** tùy provider và phạm vi triển khai; không được hiểu là một distributed lock thống nhất mọi JVM.
- **Hai cache managers:** thêm CaffeineCacheManager bên cạnh RedisCacheManager không tự tạo chuỗi L1 → L2. Muốn hai tầng cần tự xây/kiểm chứng composite logic, invalidation và failure behavior.

## 8. Thiết kế cache key, TTL, eviction và invalidation như một hợp đồng

### Cache key: đủ chiều để không chia sẻ sai

Một key hữu dụng thường chứa: **miền nghiệp vụ + phiên bản schema/logic + phạm vi tenant/quyền truy cập + định danh + biến thể ảnh hưởng kết quả**.

Ví dụ:

~~~text
pricing:v2:tenant:42:sku:SKU-123:currency:VND:segment:retail
~~~

Nếu giá phụ thuộc thời điểm hiệu lực, vùng bán hoặc phân hạng khách hàng, các yếu tố đó cũng phải được phản ánh trong key hoặc phải có cơ chế invalidation bảo đảm bản sao vẫn hợp lệ. Key quá rộng sẽ trả nhầm dữ liệu; key quá chi tiết gây cardinality lớn, giảm hit ratio và tăng dung lượng.

### TTL: quyết định từ độ mới nghiệp vụ

| Dữ liệu | Điểm xuất phát tham khảo | Điều kiện cần bổ sung |
| --- | --- | --- |
| JS/CSS có content hash | TTL dài ở browser/CDN | URL phải đổi khi nội dung đổi |
| Metadata danh mục ít thay đổi | Vài chục giây đến vài phút | Event/purge nếu cần phản ánh thay đổi sớm |
| Cấu hình feature flag | TTL ngắn hoặc push cập nhật | Xác định yêu cầu rollout, rollback và fail-safe |
| Tồn kho hiển thị | TTL ngắn nếu có thể chấp nhận trễ | Quyết định chốt đơn vẫn kiểm tra nguồn chân lý |
| Dữ liệu tiền, hạn mức, phân quyền | Cân nhắc không cache hoặc cache có cơ chế nhất quán mạnh | Không dùng TTL như bảo đảm giao dịch hoặc cấp quyền |
| Kết quả “không tồn tại” | TTL ngắn | Tránh giữ lỗi tạm thời thành “không có dữ liệu” |

Đây là **ví dụ để đặt giả thuyết kiểm thử**, không phải giá trị TTL chung cho mọi hệ thống. TTL thực tế phải dựa trên tốc độ thay đổi dữ liệu, mức stale cho phép, tải, hit rate và khả năng invalidation.

Trong hệ thống nhiều tầng, tổng thời gian phục vụ bản cũ có thể lớn hơn TTL của tầng gần người dùng vì một tầng có thể nạp lại từ tầng phía sau ngay trước khi dữ liệu phía sau hết hạn. Muốn kiểm soát chặt độ mới, có thể truyền metadata như `updatedAt`/revision, absolute expiration, hoặc kiểm tra phiên bản ở nguồn chân lý thay vì cứ nạp lại rồi cấp một TTL đầy đủ.

### Eviction và dung lượng

- **LRU** ưu tiên giữ mục mới truy cập; **LFU** ưu tiên mục thường được truy cập. Caffeine dùng các thuật toán lựa chọn mục dựa trên tần suất/độ gần đây, không nên coi nó là một LRU thuần túy.
- Cần giới hạn **entry count hoặc weight**, theo dõi kích thước value, heap, GC, số key, memory fragmentation và eviction rate.
- TTL quá dài với key có cardinality cao tạo bộ nhớ phình to; TTL quá ngắn có thể khiến hit ratio thấp và tăng tải nguồn.
- Cache không có giới hạn dung lượng có thể biến vấn đề hiệu năng thành sự cố bộ nhớ.

### Invalidation: biết ai kích hoạt, lúc nào và ở đâu

Ba cách thường phối hợp:

1. **Time-based:** đặt TTL để bản sao tự mất hiệu lực sau một khoảng.
2. **Event-based:** sau thay đổi ở nguồn chân lý, gửi event để các tầng/các instance evict hoặc cập nhật. Cần xử lý event trễ, lặp, mất và mất kết nối.
3. **Version-based:** thay đổi revision của key/dữ liệu, để request mới không dùng bản cũ; key cũ vẫn cần TTL hoặc cleanup.

Với cập nhật qua nhiều dịch vụ, “gửi sự kiện” không tự bảo đảm consistency. Nếu nghiệp vụ yêu cầu không bao giờ dùng dữ liệu cũ sau khi giao dịch hoàn tất, phải thiết kế hợp đồng nhất quán và điểm đọc phù hợp, có thể không được phép dùng cache trên đường quyết định.

## 9. Sự cố đặc trưng và cách nhận ra

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| Hit ratio cao nhưng người dùng thấy dữ liệu cũ | TTL quá dài, invalidation thiếu tầng, key sai biến thể | Kiểm tra age/revision và luồng cập nhật từ DB đến L1/CDN |
| Database đột ngột tăng QPS đúng một thời điểm | Nhiều key hết hạn đồng loạt, hot key stampede | Single-flight, TTL jitter, prewarm, giới hạn concurrency |
| Redis hit cao nhưng API vẫn chậm | Network RTT, value lớn, serialization, downstream khác | Đo latency từng hop, payload, p95/p99 và CPU |
| Mỗi lần deploy đều chậm | Cache local lạnh, key version đổi, warmup không kiểm soát | Đo cold-start, cân nhắc warmup từng phần |
| Tăng số instance làm tốn RAM mà DB không giảm tải đáng kể | Local cache bị nhân bản, working set lệch nhau | So sánh hit ratio per instance và khả năng dùng L2 |
| Dữ liệu người A xuất hiện ở người B | Thiếu tenant/user dimension, CDN cache response riêng | Ngừng shared caching với response liên quan, sửa key/policy và kiểm tra quyền |
| Cache outage làm database sập theo | Tất cả request fallback cùng lúc | Timeout, circuit breaker, rate limit, degradation có kiểm soát |
| Redis liên tục evict key nóng | Thiếu RAM, TTL/cardinality không hợp lý, eviction policy sai | Quan sát maxmemory, policy, keyspace, value size và hit ratio |

## 10. Đo hiệu quả: hit nhanh chưa đủ

Chọn một workload có thật và đo trước/sau khi bật cache trong những điều kiện so sánh được. Các chỉ số tối thiểu:

| Chỉ số | Ý nghĩa | Vì sao cần đo theo từng tầng? |
| --- | --- | --- |
| **Cache hit ratio** = hits / (hits + misses) | Tỷ lệ yêu cầu tìm thấy bản sao hợp lệ | L1 hit cao có thể che việc L2 rất ít hit; tổng hợp sai khiến tối ưu nhầm |
| **p50/p95/p99 latency** | Trải nghiệm thường gặp và tail latency | Cache giúp trung bình nhưng miss/stampede có thể làm p99 tệ hơn |
| **Origin/database QPS và CPU** | Mức giảm tải thật sự | Một miss có thể kéo theo nhiều SQL hoặc request phụ |
| **Cache lookup latency** | Chi phí lấy bản sao | Redis có network/serialization; local cache có GC và lock contention |
| **Memory, key count, eviction, expiration** | Dung lượng và sức khỏe cache | Hit ratio tốt nhưng cache vẫn có thể sắp cạn RAM |
| **Age/revision mismatch, stale serves** | Độ mới và tính đúng đắn | Ngăn tối ưu latency bằng cách trả kết quả không còn phù hợp |
| **Error/timeout/fallback rate** | Khả năng chịu lỗi | Một cache không ổn định có thể làm tăng tải toàn hệ thống |

Ví dụ, trong 10.000 request tra cứu cùng nhóm sản phẩm, có 8.000 cache hit và 2.000 miss:

~~~text
Hit ratio = 8.000 / (8.000 + 2.000) = 80%
~~~

Nếu mỗi miss kéo theo đúng một lần gọi database và không có refresh phụ, số request vào database giảm từ khoảng 10.000 xuống 2.000 trong phép so sánh lý tưởng. Ngoài đời còn có warmup, revalidation, cập nhật, thăm dò lỗi và miss đồng thời; cần đo QPS nguồn thực tế trước khi công bố mức tiết kiệm.

Một kế hoạch thử nghiệm đơn giản:

1. Ghi baseline với cache tắt: latency phân vị, QPS database, CPU, error và độ mới.
2. Bật một lớp cache cho **một nhóm endpoint** có dữ liệu phù hợp; xác định key và TTL.
3. Tách số liệu hit/miss và latency từng lớp, kiểm tra điều kiện cold/warm.
4. Thử tình huống update, quyền truy cập, key không tồn tại, hot-key đồng thời và Redis lỗi.
5. Chỉ mở rộng phạm vi khi đo được lợi ích và vẫn giữ đúng hợp đồng dữ liệu.

## 11. Bài tập áp dụng: vẽ bản đồ cache cho dịch vụ của bạn

Hệ thống giả định có các endpoint:

- `GET /assets/app.abc123.js` — file build tĩnh đã gắn hash.
- `GET /catalog/products/123` — thông tin sản phẩm thay đổi khoảng vài lần một giờ.
- `GET /accounts/me` — dữ liệu tài khoản của người đang đăng nhập.
- `POST /orders` — tạo đơn, cần kiểm tra và cập nhật tồn kho đúng đắn.

Hãy lập một bảng cho từng endpoint với các cột **nguồn chân lý, lớp cache đề xuất, cache key, TTL/độ mới cho phép, invalidation, hành vi khi miss/lỗi và metric thành công**. Có thể đối chiếu với hướng đi sau:

| Endpoint | Hướng thiết kế hợp lý | Lý do |
| --- | --- | --- |
| Asset đã hash | Browser + CDN với TTL dài | Nội dung bất biến theo URL |
| Catalog | Caffeine L1 ngắn + Redis L2 có TTL; event/version khi cập nhật | Đọc lặp nhiều, có thể chấp nhận một độ trễ cập nhật xác định |
| Account cá nhân | Tránh shared HTTP cache; cache riêng nếu có yêu cầu rõ và phân vùng quyền chặt | Không được dùng chung bản sao giữa người dùng |
| Tạo đơn | Xác nhận tồn kho và commit ở nguồn chân lý; chỉ cache dữ liệu phụ trợ an toàn | Đúng đắn giao dịch quan trọng hơn tỷ lệ hit |

Sau đó tự trả lời ba câu hỏi kiểm tra hiểu biết:

1. Nếu Redis vừa được `DEL` nhưng một instance Caffeine vẫn giữ bản sao, request tiếp theo ở instance ấy trả gì?
2. Nếu CDN có TTL 5 phút còn JSON được cập nhật mỗi phút, chỉ xóa Redis có đủ để người dùng thấy dữ liệu mới?
3. Nếu một endpoint có 95% hit nhưng thời gian p99 tăng gấp đôi vào giờ cao điểm, bạn sẽ kiểm tra lớp cache nào và metric nào đầu tiên?

**Tiêu chí hoàn thành:** bạn có thể chỉ đúng mỗi bản sao nằm ở đâu, tránh được thành phần nào khi hit, khi nào nó hết hợp lệ, ai xóa hoặc làm mới nó, và chứng minh lợi ích bằng số liệu. Đó là nền tảng để đi sâu vào cache key, TTL, eviction, invalidation, chống stampede, cache phân tán và vận hành Caffeine/Redis/Spring Cache ở các bài sau.
