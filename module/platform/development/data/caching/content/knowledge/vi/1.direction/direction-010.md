# Lộ trình học từ cache đơn giản đến hệ thống nhiều tầng

## 1. Vì sao cần học cache theo từng tầng?

Cache giữ lại kết quả đã tính hoặc đã đọc để lần truy cập sau nhanh hơn và giảm số lần gọi nguồn dữ liệu. Trong một hệ thống backend, cache có thể nằm ngay trong tiến trình ứng dụng (Caffeine), ở một dịch vụ dùng chung giữa các instance (Redis), hoặc kết hợp thành nhiều tầng. Mỗi tầng bổ sung tốc độ, nhưng cũng tạo thêm câu hỏi: dữ liệu có còn đúng không, được phép cũ trong bao lâu, khi nào phải xóa và điều gì xảy ra nếu cache mất kết nối?

Lộ trình của module **DATA_CACHING** đi từ một truy vấn chưa có cache đến **L1 Caffeine → L2 Redis → nguồn dữ liệu**. Trọng tâm xuyên suốt là **giảm độ trễ và tải nguồn dữ liệu trong giới hạn chấp nhận được về tính đúng đắn, độ mới và dung lượng**. Người học sẽ thực hành thiết kế cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, tích hợp Spring Cache và đo hiệu quả vận hành.

Ta dùng một tình huống xuyên suốt: API `GET /api/products/{id}/summary` trả về `ProductSummary(id, name, category)` từ cơ sở dữ liệu. Tên và danh mục sản phẩm có thể chấp nhận trễ cập nhật trong một khoảng ngắn; **giá, tồn kho, quyền truy cập hoặc các dữ liệu có yêu cầu nhất quán chặt** phải được đánh giá theo chính sách riêng, không tự động áp dụng TTL của ví dụ này.

Sau bài học, bạn cần biết khi nào dùng từng tầng cache, chọn cách đặt key và TTL, mô tả luồng đọc/ghi an toàn, xử lý tải đồng thời và biết kiểm chứng một cấu hình cache bằng số liệu thực tế.

## 2. Bản đồ khái niệm trước khi bắt đầu

| Khái niệm | Ý nghĩa trong vận hành | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Hit / miss** | Truy vấn tìm thấy / không tìm thấy giá trị trong cache | Hit có thực sự giúp giảm thời gian phản hồi và tải DB không? |
| **Cache key** | Định danh chính xác một biến thể của dữ liệu được lưu | Có đủ tenant, ID, ngôn ngữ, loại dữ liệu hoặc phiên bản không? |
| **TTL / expiration** | Thời gian hoặc điều kiện một bản ghi hết hiệu lực | Sau bao lâu có thể coi dữ liệu cũ là không chấp nhận được? |
| **Eviction** | Cache loại bản ghi để giải phóng tài nguyên, thường do giới hạn dung lượng | Khi đầy bộ nhớ, bản ghi nào bị đẩy ra? |
| **Invalidation** | Chủ động làm mất hiệu lực bản ghi khi dữ liệu nguồn đổi | Ai phát tín hiệu, phát lúc nào và tới những instance nào? |
| **Stampede** | Nhiều request đồng thời cùng tải lại một key vừa miss hoặc hết hạn | Một hot key có thể khiến DB bị dồn tải không? |
| **L1 / L2** | Cache gần ứng dụng / cache chia sẻ giữa các instance | Đổi lấy tốc độ của L1 có làm tăng rủi ro dữ liệu cũ không? |

Phân biệt rõ ba thao tác dễ bị nhầm:

- **Expiration**: mục tự hết hạn theo TTL hoặc chính sách thời gian; chưa chắc bộ nhớ được giải phóng ngay tại thời điểm hết hạn.
- **Eviction**: mục bị loại vì chính sách tài nguyên, chẳng hạn cache đã chạm giới hạn số phần tử hoặc bộ nhớ.
- **Invalidation**: ứng dụng chủ động xóa hoặc đánh dấu key không còn hợp lệ do thay đổi nghiệp vụ, kể cả khi TTL chưa hết.

**Cache-aside** là mô hình học chính: ứng dụng đọc cache; nếu miss thì truy vấn nguồn và ghi kết quả về cache. Khi cập nhật, ứng dụng ghi nguồn dữ liệu trước, rồi làm mất hiệu lực cache theo một chính sách rõ ràng. Sau này có thể so sánh với read-through, write-through và write-behind; các mô hình này khác nhau ở bên nào chịu trách nhiệm tải hoặc ghi dữ liệu. Write-behind ghi nguồn bất đồng bộ, nên không nên dùng tùy tiện với dữ liệu cần xác nhận đã lưu bền vững.

## 3. Lộ trình thực hành tổng thể

| Chặng | Môi trường, kỹ thuật | Sản phẩm thực hành | Điều kiện chuyển chặng |
| --- | --- | --- | --- |
| **0. Baseline** | API đọc trực tiếp DB | Bộ số liệu latency, DB QPS, tỉ lệ lỗi | Biết hệ thống đang chậm ở đâu |
| **1. Cache cục bộ** | Spring Cache + Caffeine | Cache-aside cho `ProductSummary` | Hit/miss đúng, giới hạn bộ nhớ |
| **2. Độ mới và key** | Key theo ngữ cảnh, TTL, invalidation | Tình huống cập nhật không trả dữ liệu sai quá giới hạn | Có hợp đồng dữ liệu và bài test cập nhật |
| **3. Cache phân tán** | Redis + Spring Cache | Nhiều instance chia sẻ cache | Request qua hai instance cùng dùng được L2 |
| **4. Chịu tải đồng thời** | Single-flight, TTL jitter, khóa khi cần | Bảo vệ nguồn dữ liệu trước hot key | Burst miss không gây truy vấn trùng không kiểm soát |
| **5. Nhiều tầng** | L1 Caffeine + L2 Redis + DB | Luồng đọc/ghi, đồng bộ invalidation | Hiểu rủi ro nhất quán xuyên instance |
| **6. Vận hành** | Metrics, thử lỗi, load test | Báo cáo trước/sau và runbook | Chứng minh lợi ích, biết khi nào rollback |

Không cần thêm tầng chỉ vì Redis hoặc Caffeine có sẵn. Chỉ chuyển chặng khi chi phí và hạn chế của chặng trước đã được đo hoặc quan sát được.

## 4. Chặng 0 — Đo hệ thống khi chưa có cache

Giữ đường đọc ban đầu: **request → ứng dụng → DB → ứng dụng → response**. Tạo tập dữ liệu thử có cả sản phẩm được truy cập thường xuyên và ít được truy cập. Phát cùng một kịch bản tải trong các lần đo sau, ví dụ 1.000 ID với phân bố truy cập lệch về 20% ID phổ biến.

Thu thập tối thiểu:

1. **Latency end-to-end**: p50, p95, p99 và throughput của API; không chỉ đo thời gian truy vấn DB.
2. **Tải nguồn**: số lần đọc DB/giây, độ trễ truy vấn, CPU và pool kết nối.
3. **Đúng đắn**: kết quả sau khi sửa dữ liệu nguồn, giới hạn stale được phép theo loại dữ liệu.
4. **Tài nguyên**: RAM của từng instance, tỉ lệ lỗi và thời gian timeout.

Ví dụ giả định: API chạy 1.000 request/giây và mỗi request đều gọi DB thì nguồn nhận xấp xỉ 1.000 lần đọc/giây. Nếu về sau các tầng cache có tỉ lệ hit tổng là 90%, số lần đọc do cache miss còn khoảng 100/giây **trong điều kiện không có tải làm mới nền và không có hiệu ứng stampede**. Đây là phép ước lượng để lập giả thuyết, không thay thế số đo.

**Bài thực hành:** lưu bộ số liệu baseline, biểu đồ latency theo thời gian và cấu hình tải. Nếu p95 chủ yếu đến từ một dịch vụ mạng khác hoặc CPU xử lý dữ liệu, cache kết quả DB có thể không cải thiện p95 như mong đợi.

## 5. Chặng 1 — Làm chủ cache cục bộ với Caffeine

Caffeine là cache trong bộ nhớ của **mỗi** tiến trình JVM. Nó thường có độ trễ đọc rất thấp, không cần thêm round trip mạng và phù hợp với dữ liệu đọc nhiều, thay đổi tương đối ít. Đổi lại, sau khi triển khai nhiều instance, mỗi instance có bản sao riêng; restart cũng làm mất dữ liệu đã cache.

Để chạy ví dụ trên Spring Boot, khai báo hai dependency trong Gradle:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-cache")
implementation("com.github.ben-manes.caffeine:caffeine")
~~~

Tạo một `CacheManager` cho một tên cache cụ thể:

~~~java
@Configuration
@EnableCaching
public class LocalCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());
        return manager;
    }
}
~~~

Ứng dụng truy vấn DB khi không tìm thấy kết quả trong cache:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0",
        unless = "#result == null"
    )
    public ProductSummary findSummary(Long id) {
        return repository.findById(id)
            .map(p -> new ProductSummary(
                p.getId(), p.getName(), p.getCategory()))
            .orElse(null);
    }
}
~~~

Các import, entity/repository và định nghĩa `ProductSummary` được lược đi để tập trung vào cache. `#p0` là tham số thứ nhất; `unless` tránh lưu `null` cho ví dụ này. Spring Cache hoạt động qua proxy: nếu gọi `findSummary()` từ một phương thức khác **trong cùng object** thì có thể bỏ qua interceptor của `@Cacheable`. Hãy gọi qua bean được Spring quản lý khi kiểm thử hành vi cache.

Điểm cần thực nghiệm:

- Lần gọi đầu với ID chưa cache là **miss**, DB được đọc; lần tiếp theo với cùng key là **hit**.
- Sau `expireAfterWrite(Duration.ofMinutes(2))`, mục đó không còn hợp lệ; lần đọc tiếp theo phải tải lại. `expireAfterAccess` là chính sách khác: mục được gia hạn theo hoạt động truy cập và có thể tồn tại lâu khi key luôn hot.
- `maximumSize(10_000)` giới hạn số mục theo chính sách ước lượng dung lượng của Caffeine; số phần tử thực tế và dung lượng byte không nhất thiết tương đương. Kiểm tra heap, kích thước object và thống kê eviction.
- Nếu có ba instance, hit trên instance A không có nghĩa instance B cũng hit.

**Tiêu chí hoàn thành:** chứng minh bằng bộ đếm truy vấn repository rằng hai lần đọc cùng key chỉ cần một lần đọc DB khi cache còn hiệu lực; kiểm tra expiry, eviction và hành vi restart.

## 6. Chặng 2 — Thiết kế key, TTL và invalidation

### 6.1. Xác định một key đại diện cho điều gì

Với API đa tenant và đa ngôn ngữ, chỉ dùng `productId` làm key có thể trả dữ liệu của tenant hoặc ngôn ngữ khác. Ví dụ key logic:

~~~text
product-summary:v1:tenant:acme:locale:vi-VN:id:42
~~~

Quy tắc: **hai request được phép chia sẻ key chỉ khi có thể chia sẻ chính xác cùng một kết quả**. Vì thế cần xét tenant, ID, locale, currency, quyền truy cập và tham số lọc khi chúng làm thay đổi response. Không đưa token truy cập, mật khẩu hay thông tin cá nhân thô vào key. Tiền tố `v1` cho phép thay đổi schema/serialization có kiểm soát. Trong Spring Cache, key Redis mặc định thường có dạng `cacheName::key`; muốn dùng quy ước riêng cần cấu hình key generator hoặc prefix tương ứng.

Nếu key phụ thuộc cả tenant và ID, ví dụ có thể chuyển annotation thành `key = "#p0 + ':' + #p1"` với chữ ký phương thức `findSummary(String tenantId, Long id)`. Cần thống nhất định dạng ở cả đường đọc và đường invalidation.

### 6.2. Quy định độ mới bằng hợp đồng nghiệp vụ

| Dữ liệu | Quyết định minh họa | Lý do |
| --- | --- | --- |
| Tên/danh mục sản phẩm công khai | TTL 2 phút, evict khi chỉnh sửa | Chấp nhận stale ngắn nếu cache miss/không nhận được sự kiện |
| Danh sách gợi ý ít thay đổi | TTL 10 phút, giới hạn dung lượng | Tối ưu tải đọc nhiều, chịu được làm mới chậm |
| Giá khuyến mại, tồn kho | TTL rất ngắn hoặc bỏ cache, có cơ chế cập nhật riêng | Sai dữ liệu dễ gây quyết định kinh doanh không đúng |
| Quyền xem tài nguyên | Kiểm tra ở nguồn tin cậy theo yêu cầu bảo mật | Chậm thu hồi quyền có thể làm lộ dữ liệu |

Các TTL chỉ là **đầu vào để thí nghiệm**, không phải chuẩn áp dụng cho mọi sản phẩm. TTL dài giúp tăng hit rate nhưng có thể kéo dài thời gian trả giá trị cũ; TTL ngắn giảm cửa sổ stale nhưng tăng số lần miss.

### 6.3. Khi dữ liệu nguồn thay đổi

Với cache-aside, quy trình mong muốn là:

1. Ghi dữ liệu nguồn trong transaction.
2. Sau khi transaction **commit thành công**, phát sự kiện `ProductChanged(id)`.
3. Listener làm mất hiệu lực key tương ứng; request kế tiếp sẽ nạp dữ liệu mới.

Trong một JVM, có thể dùng `@TransactionalEventListener(phase = AFTER_COMMIT)` và `Cache.evict(id)`. Cách này mới chỉ xử lý cache của chính instance nhận sự kiện. Chú ý race: request R đọc phiên bản cũ từ DB, transaction U cập nhật và evict, rồi R mới ghi giá trị cũ vào cache. **Evict sau commit không tự loại bỏ được race này**; khi yêu cầu độ đúng cao cần kết hợp phiên bản dữ liệu, so sánh phiên bản khi ghi cache, hoặc chọn không cache trường dữ liệu đó.

**Tiêu chí hoàn thành:** viết test cho tạo mới, cập nhật, xóa, key có tenant, hết TTL và hai request ghi/đọc đồng thời; biết nêu rõ mức stale tối đa được chấp nhận trong thiết kế.

## 7. Chặng 3 — Đưa cache ra Redis khi có nhiều instance

Khi chạy nhiều bản sao ứng dụng, Redis cung cấp một cache **dùng chung** để instance A làm ấm và instance B có thể tái sử dụng. Đổi lại, mỗi hit Redis phải chịu network round trip, serialization, timeout và giới hạn tài nguyên của Redis.

Đổi sang Spring Cache với Redis bằng dependency:

~~~kotlin
implementation("org.springframework.boot:spring-boot-starter-data-redis")
~~~

Ví dụ cấu hình Spring Boot (áp dụng khi không còn bean `CacheManager` Caffeine tự khai báo ở chặng 1, hoặc đã tách bean đó theo profile):

~~~yaml
spring:
  cache:
    type: redis
    redis:
      time-to-live: 120s
      cache-null-values: false
  data:
    redis:
      host: localhost
      port: 6379
~~~

Giữ `@EnableCaching` và `@Cacheable` ở service. Với cấu hình trên, Spring Boot có thể tự cấu hình `RedisCacheManager` để các instance dùng chung Redis. Ở hệ thống thật, cần cấu hình **serializer** phù hợp thay vì mặc nhiên dựa vào serialization mặc định, prefix theo môi trường/ứng dụng, bảo vệ kết nối và kế hoạch nâng cấp định dạng value.

Các thí nghiệm bắt buộc:

- Chạy hai instance với cùng Redis. Đọc key ở A, sau đó ở B; quan sát có tránh được truy vấn DB ở B không.
- Đo p50/p95 của hit Redis và so với hit Caffeine. Redis là một hop mạng; không nên giả định nhanh bằng RAM cục bộ.
- Tắt Redis có kiểm soát để kiểm tra timeout, circuit breaker và chính sách **fallback về DB có giới hạn**. Nếu mọi request đồng thời dồn về DB khi Redis lỗi, cache đã trở thành một điểm gây khuếch đại sự cố.
- Đặt giới hạn RAM và chính sách `maxmemory-policy` của Redis theo mục đích sử dụng. Với cache thuần, eviction có thể phù hợp; với Redis dùng cho các dữ liệu không được phép mất, không chọn eviction tùy tiện.

Redis chia sẻ dữ liệu tốt hơn cache cục bộ, nhưng **TTL không đảm bảo dữ liệu luôn đúng giữa hai lần cập nhật**. Vẫn phải thiết kế invalidation/phiên bản dữ liệu và kiểm soát dữ liệu mà các instance được quyền dùng chung.

## 8. Chặng 4 — Chống cache stampede

Giả sử một sản phẩm rất hot vừa hết TTL. 500 request cùng lúc đều miss; nếu cả 500 đều gọi DB rồi ghi lại cùng key, tải nguồn tăng vọt. Trong cache phân tán, tình huống này có thể xảy ra xuyên nhiều instance.

Áp dụng các biện pháp theo thứ tự từ đơn giản đến phức tạp:

1. **Single-flight theo key trong một instance**: chỉ một luồng tải giá trị; các luồng khác đợi kết quả. `@Cacheable(sync = true)` có thể hỗ trợ tùy triển khai `Cache`, nhưng **không được mặc định xem đó là khóa toàn cụm**. Tùy chọn `sync = true` của Spring Cache cũng không kết hợp với `unless` trong cùng annotation; cần điều chỉnh ví dụ chặng 1 khi thử.
2. **TTL jitter**: thêm độ lệch ngẫu nhiên nhỏ cho TTL của từng key để tránh hàng loạt key hết hạn đồng thời. Ví dụ TTL mục tiêu 120 giây, dao động quanh mức đó theo chính sách; cấu hình TTL cố định trên toàn cache ở chặng 3 chưa tự làm được việc này.
3. **Giới hạn tải xuống nguồn**: timeout, bulkhead, rate limit và fallback phù hợp. Nếu lượng stale cho phép, cân nhắc trả giá trị cũ trong lúc một worker làm mới (stale-while-revalidate), nhưng phải chặn dùng stale quá giới hạn nghiệp vụ.
4. **Điều phối phân tán khi thật cần**: chọn một instance tải dữ liệu bằng cơ chế lock/lease theo key, chẳng hạn lệnh Redis `SET key token NX PX ttl`. Lock phải có TTL, token chủ sở hữu và thao tác giải phóng kiểm tra token nguyên tử; không đơn giản `DEL` lock mà không xác minh chủ sở hữu. Lock hết hạn khi tác vụ còn chạy có thể khiến hai luồng nạp đồng thời; nếu tính đúng đắn phụ thuộc vào lock, cần thêm version/fencing.

**Bài thử:** xóa một hot key, đồng thời gửi 200 request đến ba instance và đo số lần thực sự gọi DB. So sánh trước/sau single-flight, rồi thử Redis chậm và một worker làm mới bị lỗi. Thành công nghĩa là số truy vấn DB cho một đợt miss giảm rõ rệt và hệ thống vẫn có giới hạn tải khi các cơ chế điều phối thất bại.

## 9. Chặng 5 — Ghép L1 Caffeine và L2 Redis

Khi đã đo được rằng một phần lớn request lặp lại trên cùng instance, có thể dùng L1 để giảm cả độ trễ lẫn số request tới Redis. Luồng đọc:

~~~mermaid
flowchart LR
    Client[Client] --> API[Ứng dụng]
    API --> L1[L1: Caffeine mỗi instance]
    L1 -- "miss" --> L2[L2: Redis dùng chung]
    L2 -- "miss" --> DB[(DB: nguồn dữ liệu)]
    DB -- "nạp kết quả" --> L2
    L2 -- "nạp kết quả" --> L1
~~~

Mã giả của cache-aside nhiều tầng:

~~~text
getProduct(key):
    value = L1.getIfPresent(key)
    if value exists: return value

    value = L2.get(key)
    if value exists:
        L1.put(key, value, ttl <= L2.remainingTtl(key))
        return value

    value = DB.load(key)
    if value exists:
        L2.put(key, value, ttl = 120s)
        L1.put(key, value, ttl = 15s)
    return value
~~~

Đoạn trên là **mã giả**, lược bỏ thao tác atomic và xử lý lỗi để làm rõ thứ tự đọc. Nếu L1 nhận giá trị từ L2, không nên cấp cho L1 thời gian sống mới dài hơn **TTL còn lại** ở L2 khi điều kiện độ mới yêu cầu như vậy. Khi L2 hết hạn mà L1 vẫn còn giá trị, ứng dụng có thể kéo dài thời gian dùng một bản sao cũ ngoài dự kiến. Trong bản triển khai thực, cần xử lý riêng dữ liệu `null`, serialization, lỗi từng tầng và việc tải đồng thời.

Đề xuất cấu hình khởi đầu **để thí nghiệm**: L1 tối đa 10.000 mục, TTL 15 giây; L2 TTL 120 giây, có giới hạn RAM/eviction được đo. Chọn TTL theo mức stale của từng loại dữ liệu, không suy ra rằng 15/120 giây phù hợp với mọi môi trường.

### Thách thức nhất quán ở nhiều tầng

Giả sử A và B đều có `product:42` trong L1. Sau khi A cập nhật DB và xóa key Redis, **L1 của B vẫn chứa giá trị cũ**. Xóa L2 không tự xóa mọi L1.

Các hướng xử lý, từ ít đến nhiều yêu cầu:

- **L1 TTL rất ngắn và chấp nhận stale có giới hạn**: đơn giản, phù hợp dữ liệu cho phép cũ vài giây.
- **Phát sự kiện invalidation tới mọi instance** sau commit: mỗi instance xóa key L1; L2 cũng được evict. Redis Pub/Sub giúp truyền nhanh nhưng có thể mất thông báo khi subscriber offline, nên cần TTL dự phòng. Với nhu cầu phát lại hoặc đảm bảo xử lý, dùng cơ chế sự kiện bền vững và thiết kế idempotent.
- **Dùng version/revision của dữ liệu** trong key hoặc giá trị cache, kiểm tra phiên bản trước khi sử dụng hoặc ghi lại; giải quyết tình huống đọc cũ hoàn tất sau một lần invalidation. Phải xác định nguồn cung cấp phiên bản và cách lấy/kiểm tra phiên bản mà không làm mất lợi ích cache.
- **Bỏ qua L1 với dữ liệu quan trọng** nếu không chứng minh được mức độ mới và quy trình invalidation.

`CompositeCacheManager` của Spring chọn cache manager có thể cung cấp tên cache; **bản thân nó không tạo cơ chế read-through L1 → L2 → DB**. Muốn có cache nhiều tầng đúng nghĩa, hãy xây một adapter/service cache phối hợp hai tầng, hoặc dùng một thư viện có hỗ trợ và kiểm tra rõ hành vi invalidation, TTL và lỗi. Không tự giả định rằng chỉ thêm hai `CacheManager` sẽ có kiến trúc hai tầng.

### Phác thảo đường ghi

~~~text
updateProduct(id, newValue):
    DB.commit(newValue)
    publish ProductChanged(id, revision)
    L2.invalidate(key)
    each L1.invalidate(key) on event
~~~

Thứ tự trên diễn tả mục tiêu nghiệp vụ, **không phải một transaction nguyên tử giữa DB, Redis và tất cả JVM**. Phải xét: sự kiện bị mất, L2 xóa thất bại, listener tới chậm, request đọc cũ đang chạy và giá trị cũ được ghi lại sau sự kiện. Một giải pháp có thể là outbox/event bền vững kết hợp key có revision và giới hạn TTL; nếu yêu cầu read-after-write nghiêm ngặt, cần thiết kế cơ chế đọc từ nguồn tin cậy thay vì dựa vào cache-aside thuần túy.

## 10. Chặng 6 — Đo đạc, thử lỗi và quyết định có giữ nhiều tầng không

Một cấu hình cache tốt được đánh giá bằng **kết quả của toàn hệ thống**, không chỉ hit rate. Dùng cùng phân bố key, độ đồng thời, quy mô dữ liệu và thời gian chạy đủ dài (cả lúc cache lạnh và lúc đã warm) cho bốn kịch bản: **không cache**, **chỉ Caffeine**, **chỉ Redis** và **L1 + L2**.

| Nhóm đo | Metric cần xem | Diễn giải |
| --- | --- | --- |
| Hiệu năng người dùng | API p50/p95/p99, throughput | Cache có giúp yêu cầu thực tế nhanh hơn không? |
| Hiệu quả cache | Hit/miss của L1, hit/miss của L2 **trên số request tới L2**, load time | Phân biệt tỉ lệ hit giữa các tầng và chi phí miss |
| Tải nguồn | DB read QPS, query latency, connection pool | Số truy vấn nguồn có giảm hay chỉ dồn thành từng đợt? |
| Tài nguyên | JVM heap/GC, Redis memory, eviction, network | Chi phí duy trì cache có chấp nhận được không? |
| Độ mới và đúng đắn | Tuổi giá trị trả về, stale read sau update, lỗi phân quyền | TTL và invalidation có đáp ứng hợp đồng dữ liệu không? |
| Khả năng chịu lỗi | Redis timeout, fallback QPS, lỗi khi cache cold/restart | Lỗi cache có làm sập nguồn dữ liệu không? |

Tỉ lệ hit của một tầng:

~~~text
hit_rate = hits / (hits + misses)
~~~

Trong hệ hai tầng, nếu API nhận 1.000 request/giây, **L1 hit 60%** và **L2 hit 75% trong 400 request còn lại**, DB nhận khoảng `1.000 × (1 − 0,60) × (1 − 0,75) = 100` lần đọc/giây, chưa tính đồng thời, làm mới nền và các lần thử lại. Không được cộng thẳng 60% với 75% để báo tỉ lệ hit tổng; trong ví dụ, tỉ lệ tránh DB là 90%.

**Bài thực hành cuối lộ trình:** chạy load test từ 1 đến 3 instance; tăng tập key và tần suất cập nhật; theo dõi p95/p99, DB QPS, heap, Redis memory, stale reads và số truy vấn trùng khi hot key hết hạn. Tạo một lỗi Redis và một trường hợp listener invalidation bị mất. Viết báo cáo nêu cấu hình, kết quả, ngưỡng chấp nhận và quyết định giữ hoặc bỏ L1.

## 11. Các lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách tiến hành |
| --- | --- | --- |
| Có cache nhưng dữ liệu người dùng khác bị lẫn | Key thiếu tenant/quyền/ngữ cảnh | Xác định lại ranh giới được phép chia sẻ dữ liệu; test cách ly |
| Tỉ lệ hit cao nhưng p95 vẫn chậm | Một phần request vẫn miss hoặc chi phí đường xử lý khác lớn | Phân tách latency hit/miss và xem trace end-to-end |
| DB quá tải mỗi khi TTL hết | Hot key stampede, TTL đồng loạt | Single-flight, jitter, điều tiết truy vấn nguồn |
| Đổi dữ liệu mà instance khác vẫn thấy cũ | Invalidation chỉ ở L1 cục bộ | Thiết kế sự kiện đa instance/TTL dự phòng và kiểm thử cập nhật |
| Redis chiếm RAM tăng liên tục | Không đặt TTL/budget hoặc key có cardinality cao | Giới hạn key, TTL, dung lượng, eviction và theo dõi memory |
| Sau Redis outage, DB cũng lỗi | Mọi request fallback không giới hạn | Timeout ngắn, bulkhead, circuit breaker, giảm tải có kiểm soát |
| Cache ghi đè dữ liệu mới bằng dữ liệu cũ | Race giữa miss đang nạp và cập nhật | Version/fencing hoặc bỏ cache với dữ liệu cần nhất quán cao |
| Hit cache cục bộ không xuất hiện | Gọi phương thức tự thân, bean/proxy không áp dụng | Kiểm tra điểm gọi `@Cacheable` qua Spring proxy |

## 12. Bài tốt nghiệp nhỏ và tiêu chí tự đánh giá

Xây một dịch vụ sản phẩm có **hai API**: `GET /products/{id}/summary` và `PATCH /products/{id}/name`; chạy tối thiểu hai instance. Tài liệu bàn giao nên có:

1. **Hợp đồng dữ liệu**: trường nào cache được, key bao gồm những gì, mức stale tối đa, TTL và quy tắc invalidation.
2. **Ba cấu hình có thể bật/tắt**: Caffeine, Redis, hai tầng; cùng một tập test hit/miss, cập nhật và xóa.
3. **Kịch bản đồng thời**: hot key hết hạn, cập nhật trong khi đang miss, nhiều instance, Redis mất kết nối và cache cold sau restart.
4. **Báo cáo đo lường**: baseline so với từng phương án; p50/p95/p99, DB QPS, memory, tỉ lệ stale và số lần tải lại cùng key.
5. **Quyết định kiến trúc**: giải thích vì sao số tầng đang dùng là cần thiết, chi phí tăng thêm là gì và điều kiện phải tắt cache khi dữ liệu không còn đảm bảo đúng.

Tự kiểm tra bằng bốn câu hỏi: **Cache key đã đầy đủ ngữ cảnh chưa? Dữ liệu cũ tối đa bao lâu là chấp nhận được? Ai xóa giá trị cũ sau cập nhật? Nếu 100 request cùng miss hoặc Redis hỏng, DB chịu tải ra sao?** Nếu chưa trả lời được bằng thiết kế và thử nghiệm, chưa nên coi hệ thống cache là hoàn chỉnh.

**Lộ trình tiếp theo:** bắt đầu từ chặng 0 và 1 để nắm bản chất hit/miss; chỉ thêm TTL/invalidation rồi Redis khi kịch bản nghiệp vụ và số liệu yêu cầu. Sau cùng mới ghép nhiều tầng, kiểm chứng tính nhất quán và dùng metrics để quyết định phương án vận hành.
