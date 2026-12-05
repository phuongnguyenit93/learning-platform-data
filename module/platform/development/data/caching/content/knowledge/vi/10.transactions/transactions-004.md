# Vô hiệu hóa hoặc cập nhật cache sau commit thành công

## 1. Vì sao phải chờ database commit trước khi đụng vào cache?

Trong chương **Giao dịch** của module **DATA_CACHING**, vấn đề không chỉ là ghi dữ liệu đúng vào database. Hệ thống còn phải bảo đảm những bản sao lưu ở **Caffeine**, **Redis** hoặc tầng cache khác không trả dữ liệu từ một transaction đã rollback, đồng thời không giữ dữ liệu cũ quá giới hạn độ mới đã cam kết.

Giả sử API `GET /products/42` trả thông tin sản phẩm đã cache. API `PATCH /products/42/name` đổi tên từ **A** thành **B** trong database. Nếu cache bị xóa **trước khi transaction commit**, một request đọc có thể nạp lại A từ DB vì B chưa được commit, rồi giữ A trong cache ngay cả sau khi transaction ghi B thành công:

~~~text
T1  Writer: BEGIN; UPDATE name = B (chưa commit)
T2  Writer: EVICT cache key 42
T3  Reader: cache miss; DB vẫn cho thấy A
T4  Reader: cache.put(42, A)
T5  Writer: COMMIT B
T6  Reader: cache hit A (stale)
~~~

Nếu thay vì xóa, writer **put B trước commit**, transaction có thể rollback và cache vẫn trả B dù database chưa từng lưu B chính thức.

Bài này giải thích hai phương án **chỉ áp dụng sau commit thành công**:

1. **Evict/invalidate:** xóa key hoặc nhóm key, để request sau nạp lại dữ liệu đã commit.
2. **Update/refresh:** đưa một bản sao mới đã commit vào cache, có kiểm tra tính đúng và thứ tự phiên bản.

Mục tiêu của DATA_CACHING vẫn là **giảm độ trễ và tải nguồn dữ liệu**, đồng thời kiểm soát **cache key, TTL, eviction, invalidation, cache stampede, tính nhất quán của cache phân tán và dung lượng**. Sau bài học, bạn cần triển khai được đường ghi an toàn bằng Spring transaction, chọn chiến lược evict/update và xây bài kiểm thử cả commit, rollback lẫn lỗi mạng.

## 2. Ranh giới commit là gì, và nó không bảo đảm điều gì?

Database transaction có thể bao gồm nhiều cập nhật, kiểm tra và ghi audit. Tất cả các thay đổi cùng transaction sẽ commit hoặc rollback theo quy tắc của database. **Cache Redis hoặc Caffeine thông thường không phải một phần của cùng transaction ACID với database.**

~~~mermaid
flowchart TD
    A[Nhận lệnh cập nhật] --> B[BEGIN transaction]
    B --> C[Kiểm tra và ghi dữ liệu DB]
    C --> D{DB commit thành công?}
    D -- Không --> E[Rollback, không áp dụng giá trị mới vào cache]
    D -- Có --> F[After-commit action]
    F --> G[Evict key / nhóm]
    F --> H[Hoặc put giá trị mới có bảo vệ revision]
    G --> I[Reader miss sẽ nạp lại dữ liệu]
    H --> J[Reader có thể hit giá trị mới]
~~~

Điểm cần nhớ:

| Giai đoạn | Có thể làm gì? | Rủi ro |
| --- | --- | --- |
| Trước commit | Thu thập key và thông tin phụ thuộc, tạo event trong transaction, ghi outbox cùng DB | Không đưa dữ liệu chưa commit ra cache chia sẻ |
| Commit thất bại hoặc rollback | Bỏ invalidation/refresh gắn với thay đổi chưa commit | Nếu xóa trước đó, có thể nạp lại dữ liệu sai thời điểm |
| Sau commit | Evict hoặc put theo chính sách, phát/tiêu thụ sự kiện bền vững | Redis lỗi, event đến trễ, reader đang nạp bản cũ |
| Sau commit nhưng trước khi mọi cache được xử lý | Vẫn có thể có cache hit cũ | **After-commit không tương đương với read-after-write mạnh** |

Có một **khoảng hở** giữa thời điểm commit DB và lúc mọi bản sao cache không còn trả dữ liệu cũ. Nếu nghiệp vụ yêu cầu người dùng lập tức thấy bản mới, cần cơ chế nhất quán riêng: đọc nguồn tin cậy sau khi ghi, revision trong key, watermark phiên bản hoặc bypass cache trong luồng phù hợp.

TTL cũng không chứng minh rằng một bản cache luôn mới: TTL tính từ lúc ghi cache; một reader nạp chậm có thể ghi bản cũ **sau** lần evict và bắt đầu TTL mới. LRU/eviction chỉ kiểm soát dung lượng, không kiểm soát tính đúng của giá trị.

## 3. Đường đọc, đường ghi và phạm vi vô hiệu hóa

Với **cache-aside**, ứng dụng đọc cache trước. Khi miss, ứng dụng đọc nguồn và có thể ghi cache. Khi cập nhật, ứng dụng ghi DB trước rồi làm mất hiệu lực bản sao bị ảnh hưởng.

~~~text
READ:
  cache.get(key)
    -> hit: trả value được phép chia sẻ
    -> miss: DB.load(key) -> cache.put(key, value) -> trả value

WRITE:
  BEGIN
    validate + update DB
    xác định những key/nhóm phụ thuộc
    ghi outbox event nếu cần phát bền vững
  COMMIT
  AFTER COMMIT:
    evict hoặc refresh những bản sao bị ảnh hưởng
~~~

Ví dụ key chi tiết:

~~~text
product-summary:v2:tenant=t17:id=42
~~~

Nếu tên sản phẩm được đưa vào danh sách theo category, một lần đổi tên có thể ảnh hưởng **nhiều** key:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v3:tenant=t17:cat=7:page=0:sort=name
search-list:v3:tenant=t17:q=keyboard:page=0
~~~

Hệ thống cần bản đồ phụ thuộc, không chỉ xóa key chi tiết. Nếu chuyển sản phẩm từ category 7 sang 9, phải xét **cả nhóm cũ 7 và nhóm mới 9**, các biến thể page/sort/locale và những aggregate liên quan. Đọc và xóa key phải dùng cùng cách chuẩn hóa tenant, ID và các chiều làm thay đổi value.

**Không dùng key làm lớp phân quyền.** Xác thực và quyền truy cập cần được kiểm tra ở vị trí tin cậy; một cache hit không được phép trả dữ liệu của tenant hoặc người dùng khác.

## 4. Hai lựa chọn sau commit: evict và update

### 4.1. Evict: đơn giản và ít tạo bản sao không nhất quán

Sau khi DB lưu B, xóa key tương ứng:

~~~text
DB.commit(revision=12, name=B)
cache.evict(productKey)
next GET -> miss -> đọc B -> cache B
~~~

Ưu điểm:

- Đường **query** vẫn là nơi duy nhất tạo đầy đủ value/DTO, tránh writer tự tạo thiếu trường.
- Với key cụ thể, xóa lại cùng một key thường có tính **idempotent**.
- Phù hợp với DTO phức tạp hoặc phụ thuộc nhiều bảng, nhiều ngôn ngữ và quyền xem.

Giới hạn:

- Request đầu sau evict tốn chi phí nạp lại; nếu nhiều request đồng thời miss sẽ có nguy cơ **cache stampede**.
- Không tự giải quyết reader đã đọc phiên bản cũ trước commit rồi ghi lại sau evict.
- Chậm/mất sự kiện có thể khiến bản cũ tồn tại đến TTL hoặc lâu hơn nếu không có TTL.

### 4.2. Update/refresh: giảm miss nhưng phải có revision guard

Thay vì xóa, sau khi commit, ứng dụng có thể ghi `ProductSummary(name=B, revision=12)` vào cache để request sau hit ngay.

~~~text
DB.commit(revision=12, name=B)
afterCommit:
  cache.put(productKey, ProductSummary(B, revision=12))
~~~

Ưu điểm là giảm cache miss và tải nguồn sau một lệnh ghi, đặc biệt khi key rất hot hoặc query tải lại đắt. Đổi lại, writer phải tạo **đúng giá trị mà đường đọc sẽ tạo**. Một bản `ProductSummary` có thể chứa trường được dịch, giá quy đổi, projection theo quyền hoặc tổng hợp nhiều bảng; cập nhật thiếu một trường sẽ làm giá trị cache không nhất quán.

Đặc biệt, **put thông thường là ghi đè không điều kiện**. Hai callback đến sai thứ tự có thể làm cache mới bị đè bằng dữ liệu cũ. Muốn update an toàn khi cạnh tranh, value cần revision từ nguồn và thao tác ghi phải **so sánh revision nguyên tử**.

| Tiêu chí | Evict sau commit | Update sau commit |
| --- | --- | --- |
| Cần xây đầy đủ value trong writer | Không | Có, hoặc phải tải projection chuẩn sau commit |
| Chi phí lần đọc sau ghi | Có thể miss và đọc DB | Có thể hit ngay |
| Event cũ đến muộn | Xóa lặp thường chỉ thêm miss | Có thể ghi đè bản mới nếu thiếu revision guard |
| Danh sách có nhiều trang/sort/locale | Evict nhóm/generation phù hợp | Khó cập nhật chính xác mọi biến thể |
| Tính đơn giản ban đầu | Thường dễ kiểm chứng hơn | Phức tạp hơn |
| Yêu cầu đọc ngay sau ghi | Chưa bảo đảm tuyệt đối | Vẫn chưa bảo đảm giữa các instance nếu thiếu đồng bộ |

**Quyết định thực tế:** chọn evict làm điểm khởi đầu; chỉ chuyển sang update khi số liệu cho thấy lợi ích đáng kể và đã giải quyết projection, revision, lỗi cache và nhiều instance.

## 5. Spring Cache: ví dụ evict đúng sau commit

### 5.1. Khai báo cache và đường đọc

Gradle dependency dùng cho bản thực hành Spring Boot + Caffeine; thêm Redis starter khi chuyển sang Redis:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")
    // Chọn thêm khi triển khai Redis:
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
~~~

Cấu hình Caffeine cho một JVM:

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

Các import, entity và repository được lược bỏ để làm rõ ý tưởng. `maximumSize` giới hạn số entry (không phải byte RAM); TTL 2 phút chỉ là giá trị thí nghiệm, phải điều chỉnh theo độ mới cho phép.

Đường đọc:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Ở đây key của Spring Cache là `tenantId:productId`, chẳng hạn `t17:42`; cache name tạo namespace tương ứng theo provider. Trong hệ thống thật, tenant phải đến từ ngữ cảnh xác thực đáng tin cậy. `@Cacheable` áp dụng qua Spring proxy; gọi nội bộ cùng object có thể bỏ qua caching.

### 5.2. Writer chỉ cập nhật DB trong transaction và phát event

Ví dụ Java 17+ với `record`; khi triển khai, mỗi top-level class/record có file Java riêng:

~~~java
public record ProductChanged(
    String tenantId, long productId, long revision
) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        Product product = repository.loadForUpdate(tenantId, productId);
        product.rename(newName);
        product.incrementRevision();
        repository.save(product);

        events.publishEvent(new ProductChanged(
            tenantId, productId, product.getRevision()));
    }
}
~~~

Giả định `loadForUpdate` dùng locking hoặc optimistic concurrency phù hợp, `incrementRevision` tăng revision trong DB và mọi thao tác repository cùng transaction. Event được **publish trong transaction**, nhưng listener ở bước kế tiếp chỉ áp dụng khi commit thành công.

### 5.3. Listener `@TransactionalEventListener(AFTER_COMMIT)`

~~~java
@Component
public class ProductCacheInvalidation {
    private final CacheManager caches;

    public ProductCacheInvalidation(CacheManager caches) {
        this.caches = caches;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductCommitted(ProductChanged event) {
        Cache cache = caches.getCache("productSummary");
        if (cache == null) {
            throw new IllegalStateException("Missing productSummary cache");
        }

        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
~~~

Luồng kết quả:

- Transaction **commit thành công**: listener được kích hoạt sau commit và xóa `t17:42`.
- Transaction **rollback**: listener phase `AFTER_COMMIT` không áp dụng thay đổi cache.
- Gọi `events.publishEvent` **ngoài một transaction đang hoạt động**: mặc định listener `@TransactionalEventListener` không được kích hoạt; `fallbackExecution` mặc định là `false`.
- Một process **crash sau commit nhưng trước khi callback chạy**: event nội bộ không còn để phát lại, cần outbox nếu yêu cầu độ tin cậy cao.

Listener trên chỉ xóa cache chi tiết của **JVM hoặc Redis được cấu hình**. Nó không tự xác định các group list/search, không gửi sự kiện sang JVM khác và không biến DB + cache thành một transaction nguyên tử.

Một số lưu ý Spring:

1. `@TransactionalEventListener(AFTER_COMMIT)` theo mặc định không `@Async`, nhưng vẫn không phải đảm bảo bền vững. Nếu thêm `@Async`, tính hoàn tất sẽ trễ hơn và lỗi callback cần kênh giám sát riêng.
2. Khi chạy callback sau commit, một số tài nguyên giao dịch có thể còn gắn với thread. Nếu callback **ghi DB và cần commit** một thay đổi khác, dùng transaction mới (`REQUIRES_NEW`) đúng cách; đừng tin một thao tác ghi trong callback sẽ tự commit.
3. Lỗi khi xóa cache **không thể rollback** DB đã commit. Cần xác định cách báo lỗi, retry và tránh khiến client hiểu nhầm DB đã rollback.
4. Nếu dùng `CacheManager` có tính transaction-aware, hãy xem cách hoạt động của chính manager; đừng suy diễn rằng sau commit có thể xử lý mọi lỗi mà không cần theo dõi.

## 6. Vì sao gắn `@Transactional` và `@CacheEvict` cùng method chưa chắc đủ?

Ví dụ dễ viết nhưng cần kiểm chứng thứ tự interceptor:

~~~java
@Transactional
@CacheEvict(cacheNames = "productSummary", key = "#p0 + ':' + #p1")
public void rename(String tenantId, long productId, String name) {
    repository.rename(tenantId, productId, name);
}
~~~

`@CacheEvict(beforeInvocation = false)` mặc định chạy sau khi phương thức được advice cache bao bọc thực thi bình thường, nhưng **không tự bảo đảm xảy ra sau DB commit**. Thứ tự giữa interceptor transaction và interceptor cache phụ thuộc cấu hình, proxy và transaction boundary thực tế.

Có một số cách đặt rõ ranh giới:

| Cách | Phù hợp với | Giới hạn |
| --- | --- | --- |
| `@TransactionalEventListener(AFTER_COMMIT)` | Ứng dụng đơn hoặc mức tin cậy cho phép event nội bộ | Mất event khi crash, cần xử lý callback lỗi |
| `TransactionSynchronization.afterCommit()` | Muốn đăng ký tác vụ rõ theo transaction hiện hành | Vẫn chỉ là callback không bền vững |
| Transaction-aware cache decorator/manager | Hoãn một số thao tác `put/evict/clear` đến successful commit | Không phải transaction DB+Redis, phụ thuộc API và config |
| Transactional outbox + consumer | Cần phát lại và phối hợp nhiều instance | Có lag, duplicate, cần idempotency/revision |

Với `@CachePut`, còn phải xem method trả value **đã được chuẩn hóa** và có được ghi vào cache **sau commit** hay không. Không dùng `@Cacheable` để bao lệnh ghi, vì cache hit có thể khiến method ghi bị bỏ qua. Tách command/query thành các service riêng thường dễ kiểm soát hơn.

Đối với một transaction được gọi lồng nhau, method trong có `@Transactional(propagation = REQUIRED)` có thể **tham gia transaction bên ngoài**, và việc nó trả về không có nghĩa transaction ngoài đã commit. Khi sử dụng `REQUIRES_NEW`, commit của transaction con tách biệt và có thể thành công ngay cả khi transaction ngoài sau đó rollback; event cần gắn với đúng ranh giới nghiệp vụ.

## 7. Rollback và cập nhật nhiều bản ghi trong cùng transaction

### 7.1. Rollback phải không làm xuất hiện giá trị chưa commit

~~~text
BEGIN
UPDATE product SET name='B'
INSERT audit_log ...
Lỗi constraint -> ROLLBACK
Database vẫn lưu A
=> Không put B; không invalidate như thể B đã được commit
~~~

Nếu dùng listener đúng phase, event rollback không gọi after-commit handler. Invalidation vẫn có thể được thực hiện bởi hoạt động khác (TTL, eviction, cập nhật đồng thời), nên test chỉ cần chứng minh **rollback của command không tạo side effect do command đó**.

### 7.2. Nhiều key phụ thuộc một lần cập nhật

Một transaction chuyển product 42 từ category 7 sang category 9:

~~~text
product-summary:tenant=t17:id=42
category-list:tenant=t17:category=7:*   // group cũ
category-list:tenant=t17:category=9:*   // group mới
~~~

Sau commit, hai nhóm danh sách có thể đều đổi do phân trang, sort và filter. Để xóa nhóm an toàn, cân nhắc chỉ mục ngược group→key, generation của nhóm hoặc clear region có kiểm soát; Redis `SCAN` theo pattern là cách duyệt tăng dần, **không** tạo snapshot nguyên tử của nhóm.

Event nên có **oldCategoryId và newCategoryId**; chỉ gửi dữ liệu sau commit sẽ bỏ sót nhóm cũ. Nếu có hàng nghìn key liên quan, xóa ồ ạt có thể gây cache stampede; theo dõi số key bị vô hiệu hóa và giới hạn làm mới.

### 7.3. Ngoài cùng mới là nơi xác nhận commit

~~~text
outer @Transactional BEGIN
  inner REQUIRED: update product, publish ProductChanged
  inner return bình thường
  outer phát hiện lỗi -> ROLLBACK
=> after-commit của cùng transaction không thực thi.
~~~

Không xem “method writer chạy xong” là tương đương “DB đã commit”. Đây là lý do lựa chọn hook ở ranh giới transaction lại quan trọng.

## 8. Race condition: xóa đúng sau commit vẫn có thể tạo dữ liệu cũ

### 8.1. Stale-fill race (loader cũ ghi lại sau evict)

| Thời điểm | Reader R | Writer W | Cache |
| --- | --- | --- | --- |
| t1 | Cache miss; bắt đầu đọc version 10 (A) | | Trống |
| t2 | R đã có A nhưng chưa put | W commit version 11 (B) | Trống |
| t3 | R đang xử lý | After-commit evict key | Trống |
| t4 | R put A | | **Version 10 xuất hiện trở lại** |
| t5 | Request khác hit A | | Stale |

Evict sau commit loại rủi ro evict **trước** commit, nhưng không ngăn reader cũ đã tải dữ liệu trước đó.

Biện pháp tùy mức độ yêu cầu:

- **Versioned key:** đưa revision có nguồn đáng tin cậy vào key; reader biết revision 11 chỉ đọc namespace revision 11.
- **Compare-and-set revision:** cache value có version, chỉ put khi `loadedRevision >= requiredRevision`; kiểm tra và ghi phải nguyên tử trong phạm vi các writer cùng cạnh tranh.
- **Đọc nguồn đủ mới:** không nạp dữ liệu từ DB replica đang lag nếu hệ thống đã biết revision mới.
- **Bypass cache** cho đường đọc yêu cầu nhất quán mạnh nếu không thể chứng minh các điều kiện trên.

`@Cacheable(sync = true)` hoặc single-flight có thể giảm tải lúc nhiều request miss nhưng **không tự giải quyết stale-fill giữa DB update và loader**. Nó cũng không tự biến single-flight trong Caffeine thành khóa phân tán.

### 8.2. Callback update đến sai thứ tự

~~~text
W1: commit rev=11, name=B
W2: commit rev=12, name=C
Callback W2: cache.put(rev12=C)
Callback W1 (trễ): cache.put(rev11=B)
=> cache chứa B nếu put không kiểm tra version.
~~~

Nếu handler chỉ **evict**, callback W1 đến trễ có thể gây thêm miss nhưng thường không trực tiếp ghi B. Nếu handler **update**, cần revision guard nguyên tử. Đừng chỉ `GET` rồi `SET` tách rời trên Redis: hai consumer có thể cùng đọc version 10, sau đó version 12 put trước, version 11 put sau. Dùng thao tác atomically compare-and-set trong Redis hoặc một cơ chế nhất quán phù hợp.

Với **group invalidation**, không được bỏ toàn bộ sự kiện cũ chỉ vì version của sản phẩm thấp hơn version mới nhất. Một event category 7→9 cũ vẫn có thể cần xóa category 7, dù event 9→12 đã tới trước. Phải xét old/new dependencies hoặc revision riêng của từng group.

## 9. L1 Caffeine và L2 Redis: sau commit phải tới đúng tầng

Caffeine là cache cục bộ của mỗi JVM, Redis có thể là cache chia sẻ. Xóa Redis L2 **không tự xóa** L1 của một JVM khác.

~~~mermaid
sequenceDiagram
    participant A as Writer trên JVM A
    participant DB as Database
    participant R as Redis L2
    participant L as Caffeine L1 trên JVM B
    A->>DB: Commit revision=12
    DB-->>A: Commit thành công
    A->>R: Evict product 42
    Note over L: L1 JVM B vẫn có revision=11
    L->>L: L1 hit giá trị cũ
~~~

Cần chọn cách đảm bảo độ mới theo hệ thống:

- **Event đa instance:** phát thông báo để mỗi JVM xóa L1. Redis Pub/Sub nhanh nhưng subscriber offline không nhận lại thông báo; cần TTL, revision check hoặc kênh bền vững.
- **L1 TTL ngắn:** giới hạn thời gian giữ mỗi entry, nhưng chỉ hữu ích khi L1 không liên tục nạp lại bản cũ từ L2 và khi giới hạn stale của nghiệp vụ chấp nhận được.
- **Version watermark/generation:** nếu reader biết version mới, không được lấy giá trị version cũ ở bất cứ tầng nào.
- **Bỏ L1 với dữ liệu cần tính mới chặt:** chọn đơn giản hơn nếu chi phí nhất quán vượt lợi ích latency.

Khi L1 lấy một value từ L2, tránh cấp cho nó tuổi mới lớn hơn **TTL còn lại** của giá trị từ L2 nếu yêu cầu độ mới phụ thuộc thời gian sống đó. Chính sách TTL/eviction và key ở hai tầng phải thống nhất. Một `CompositeCacheManager` trong Spring không tự điều phối read-through L1→L2→DB; cần adapter/service hoặc thư viện đã kiểm chứng hành vi.

## 10. Khắc phục crash giữa commit và invalidation: transactional outbox

`@TransactionalEventListener(AFTER_COMMIT)` chỉ là callback trong quá trình sống của JVM. Nếu ứng dụng crash sau DB commit nhưng trước evict Redis, một event thuần bộ nhớ có thể bị mất.

### 10.1. Ghi outbox cùng transaction ghi dữ liệu

**Transactional outbox** lưu bản ghi nghiệp vụ và sự kiện vào cùng transaction DB:

~~~text
BEGIN
UPDATE products
  SET name='B', revision=12
  WHERE tenant_id='t17' AND id=42;

INSERT INTO outbox(event_id, event_type, product_id, revision, payload)
  VALUES ('stable-id', 'ProductChanged', 42, 12, '{...}');

COMMIT
~~~

Sau commit, relay/CDC đọc outbox và publish sự kiện tới kênh bền vững, consumer áp dụng invalidate/refresh và ACK khi những side effect bắt buộc hoàn tất.

~~~mermaid
flowchart LR
    W[Writer] --> DB[DB transaction]
    DB --> P[Update product]
    DB --> E[Insert outbox]
    P --> C[Commit]
    E --> C
    C --> RELAY[Outbox relay hoặc CDC]
    RELAY --> BROKER[Durable broker]
    BROKER --> CONS[Consumer]
    CONS --> REDIS[Redis]
    CONS --> LOCAL[Caffeine tại các instance]
~~~

Outbox loại bỏ khoảng hở “DB đã commit nhưng event chưa từng được lưu”. Tuy nhiên, relay có thể publish thành công rồi crash trước checkpoint, khiến event được publish lại. Consumer cần **idempotent**, biết xử lý duplicate và sai thứ tự. Redis/Broker cũng có thể lỗi; outbox không làm DB+Redis thành một transaction nguyên tử.

Ví dụ event cần ít nhất:

~~~json
{
  "eventId": "9c45a3ac-e118-4802-b5a2-f8a2943c02c4",
  "tenantId": "t17",
  "productId": 42,
  "revision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

`eventId` cố định khi replay, `revision` tăng đơn điệu theo sản phẩm trong DB, `oldCategoryId` và `newCategoryId` giúp invalidate đúng cả nhóm cũ/mới. Timestamp hỗ trợ đo lag, **không** thay revision để xử lý xung đột vì đồng hồ có thể lệch.

### 10.2. Chính sách xử lý lỗi và retry

| Lỗi | Cách xử lý | Cần giám sát |
| --- | --- | --- |
| Commit DB thất bại | Transaction rollback cả dữ liệu và outbox | Tỉ lệ lỗi giao dịch |
| Crash sau DB commit | Outbox event còn để relay publish lại | Tuổi event chưa phát |
| Relay publish xong nhưng chưa checkpoint | Có thể publish lặp, deduplicate/idempotent | Duplicate count |
| Redis evict thất bại | Không ACK như thành công; retry/backoff | Error, retry, lag |
| L1 subscriber offline | Replay bằng kênh bền vững hoặc TTL/revision dự phòng | Stale L1, trạng thái consumer |
| Event vào DLQ | Tìm nguyên nhân, replay/đối soát | DLQ age, số event chưa xử lý |

Đừng đánh dấu một event “đã xử lý” **trước khi** side effect cần thiết hoàn tất: crash ở giữa sẽ khiến retry bỏ qua event còn dang dở. Nếu dùng dedup store, cần phối hợp dấu xử lý với side effect hoặc xây các bước idempotent có thể phát lại.

## 11. Kiểm thử commit và rollback thực bằng Spring

Unit test chỉ gọi trực tiếp listener không chứng minh Spring kích hoạt listener **sau commit**. Cần integration test qua transaction manager, cache manager và DB tương thích môi trường chạy.

Một cạm bẫy: `@Transactional` trên method test thường khiến Spring Test **rollback sau khi test kết thúc**. Vì không có commit, listener `AFTER_COMMIT` sẽ không chạy. Dùng `TransactionTemplate` để chủ động commit/rollback, hoặc cấu hình test lifecycle rõ ràng.

Khung test:

~~~java
@Test
void evictsOnlyAfterCommit() {
    ProductSummary initial = queries.getSummary("t17", 42L);

    txTemplate.executeWithoutResult(status -> {
        commands.rename("t17", 42L, "B");
        // TransactionTemplate chưa commit ở bên trong callback.
        // Listener AFTER_COMMIT chưa phải chạy tại đây.
    });

    ProductSummary after = queries.getSummary("t17", 42L);
    assertThat(after.name()).isEqualTo("B");
}
~~~

Đây là **khung minh họa**, không phải test có thể chạy độc lập: cần fixture DB, import, các bean Spring và quan sát query count hoặc cache miss. Nếu listener `@Async`, cần cơ chế đợi theo điều kiện với thời hạn thay vì giả định callback hoàn tất trước khi transaction template trả về.

| Kịch bản | Cách thử | Điều cần xác minh |
| --- | --- | --- |
| Commit thành công | Warm cache A, command đổi DB sang B rồi commit | Cache bị evict/put và API thấy B |
| Rollback | Command ném lỗi trước commit | Không cache B, không side effect do thay đổi rollback |
| Nested `REQUIRED` | Inner return, outer rollback | Listener không chạy như thể transaction đã commit |
| `REQUIRES_NEW` | Inner commit riêng, outer rollback | Side effect gắn đúng ranh giới inner |
| Redis timeout sau commit | Gây lỗi evict/put | DB đã commit, có retry và metric |
| Process chết ngay sau commit | Crash trước callback nội bộ | Outbox có thể replay |
| Hai update đảo thứ tự | W2 rev12 callback trước W1 rev11 | Update không ghi đè bản mới |
| Loader chậm | Reader load A, writer commit B+evict, reader put A | Phát hiện/chặn stale-fill |
| Nhiều instance | L1 A/B warm và Redis L2; writer ở A | L1 B không stale vượt hợp đồng |
| Đổi danh mục | Chuyển category 7→9 | Detail, group 7 và 9 được làm mới |
| Evict hàng loạt | Xóa nhóm key hot, gửi request đồng thời | Không gây stampede quá tải DB |

Ngoài `assert value`, đo **số lần đọc DB**, tỉ lệ hit/miss và thời gian từ commit đến khi API hết trả bản cũ. Một lời gọi `evict` thành công chưa đủ chứng minh cache nhiều tầng đã đồng bộ.

## 12. Theo dõi hiệu quả vận hành và quyết định kiến trúc

Một chiến lược sau commit được đánh giá bằng **tính đúng đắn lẫn chi phí**:

| Chỉ số | Giá trị cần biết |
| --- | --- |
| `commit_to_invalidation_ms` theo p50/p95/p99 | Bao lâu sau commit cache thực sự ngừng trả bản cũ? |
| `stale_read_over_slo_total` | Có response nào vượt độ mới cam kết? |
| `cache_invalidation_failed_total`, retry/consumer lag | Side effect sau commit có thất bại/trễ? |
| Hit rate L1/L2 và miss sau update | Evict có làm cache lạnh quá mức? |
| DB read QPS, pool saturation, API p95/p99 | Tải nguồn và độ trễ thực tế thay đổi ra sao? |
| Redis memory, JVM heap/GC, eviction | Cấu hình có vượt ngân sách dung lượng không? |
| Số key/group bị xóa trên mỗi transaction | Invalidation có quá rộng hay bỏ sót phụ thuộc? |
| Sự kiện duplicate/out-of-order | Idempotency và revision guard có đang hoạt động? |

Khi dùng group generation, cần phân biệt **mất hiệu lực logic** (reader chuyển sang revision mới) với **xóa vật lý** (entry cũ có thể còn trong Redis đến TTL/eviction). Nhiều generation cũ có thể làm tăng RAM dù không còn được reader truy cập.

Để chọn evict hay update, so sánh trên **cùng workload**: không cache, cache-aside + evict sau commit, cache-aside + put có revision guard. Giữ tần suất update, số instance và phân bố key tương tự, thử cả warm cache, lỗi Redis và burst miss. Một phương án có hit rate cao nhưng stale vượt giới hạn không đạt mục tiêu DATA_CACHING.

## 13. Bài thực hành tổng hợp và tự đánh giá

Xây ứng dụng có `Product(id, tenantId, name, categoryId, revision)`, `GET /products/{id}` và `PATCH /products/{id}/name`. Chạy một instance với Caffeine; sau đó thử hai instance dùng Redis để thấy sự khác biệt giữa local và shared cache.

**Yêu cầu bàn giao:**

1. Viết **hợp đồng dữ liệu**: key, TTL, freshness SLO, trường nào có thể cache và quyền truy cập.
2. Implement **transaction DB + publish event + AFTER_COMMIT listener** để evict đúng key; thử commit và rollback thật.
3. Thử **update after commit** bằng DTO có revision; mô phỏng callback đến sai thứ tự và chặn put version cũ.
4. Thực hiện thay đổi category cũ→mới, invalidation các nhóm list liên quan; tránh xóa toàn bộ Redis không có kế hoạch.
5. Xử lý **stale-fill race** và mô phỏng Redis lỗi, một JVM offline, event bị mất; bổ sung outbox/retry/đối soát khi cần.
6. Viết **báo cáo đo lường**: hit/miss, DB QPS, API p95/p99, thời gian invalidation và memory, kèm quyết định nên evict hay update.

**Câu hỏi tự kiểm tra:**

- Vì sao evict **trước** DB commit có thể làm cache chứa lại dữ liệu cũ?
- `@CacheEvict(beforeInvocation = false)` có tự bảo đảm xóa **sau commit** không?
- `@TransactionalEventListener(AFTER_COMMIT)` có chạy nếu event được publish ngoài transaction?
- Nếu listener after-commit lỗi, database có rollback được không?
- Khi W2 rev12 callback trước W1 rev11, put và evict khác nhau thế nào?
- Tại sao xóa Redis L2 không đủ khi có Caffeine L1 trên JVM khác?
- TTL, eviction hoặc `@Cacheable(sync = true)` có tự ngăn reader put bản cũ sau evict không?
- Làm sao phát lại invalidation sau khi writer crash ngay sau DB commit?
- Vì sao integration test `@Transactional` mặc định rollback có thể không kiểm tra được listener after-commit?

**Kết luận:** Evict hoặc update **sau commit thành công** giúp cache tôn trọng kết quả transaction, nhưng chưa tự đảm bảo nhất quán khi event trễ, instance mất kết nối hoặc reader nạp chậm. Thiết kế hoàn chỉnh cần ranh giới commit rõ ràng, key/phụ thuộc chính xác, revision guard khi update, outbox hoặc retry khi cần bền vững, và số liệu xác nhận lợi ích về latency, tải DB, độ mới và dung lượng.
