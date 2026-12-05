# Vô hiệu hóa theo khóa và theo nhóm khóa

## 1. Vấn đề thực tế: dữ liệu thay đổi nhưng cache vẫn trả kết quả cũ

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và số lần truy vấn nguồn dữ liệu, nhưng hệ thống vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một cache key được thiết kế đúng và TTL được chọn hợp lý chưa đủ: khi dữ liệu nguồn thay đổi, những bản sao bị ảnh hưởng cần được **vô hiệu hóa (cache invalidation)** theo phạm vi thích hợp.

Giả sử dịch vụ bán hàng có ba API:

~~~http
GET /products/42
GET /categories/7/products?page=0&sort=popular
GET /search/products?q=keyboard&page=0
~~~

Dữ liệu có thể được lưu thành:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v2:tenant=t17:category=7:page=0:sort=popular
search-list:v2:tenant=t17:q=keyboard:page=0
~~~

Khi sản phẩm 42 đổi tên, cần làm mới **bản chi tiết** và có thể cả **các danh sách** có chứa tên đó. Khi sản phẩm đổi từ danh mục 7 sang 9, danh sách của **cả danh mục cũ lẫn danh mục mới** có thể bị ảnh hưởng. Nếu xóa quá ít, người dùng thấy dữ liệu cũ; nếu xóa tất cả mọi cache sau mỗi lần sửa, hit rate giảm và cơ sở dữ liệu phải nạp lại quá nhiều.

Bài học thuộc chương **Vô hiệu hóa** này tập trung vào hai mức điều khiển: **theo một khóa cụ thể** và **theo một nhóm khóa liên quan**. Sau bài học, bạn cần giải thích được phạm vi ảnh hưởng của một lần cập nhật, chọn cơ chế invalidation phù hợp với Caffeine/Redis/Spring Cache, hiểu các lỗi đồng thời và biết đo tác động thực tế.

## 2. Ba phạm vi vô hiệu hóa cần phân biệt

| Mức vô hiệu hóa | Ví dụ | Khi phù hợp | Chi phí/rủi ro |
| --- | --- | --- | --- |
| **Theo một key** | Xóa `product-summary:t17:42` | Một bản chi tiết phụ thuộc trực tiếp vào một thực thể | Chính xác, rẻ; dễ bỏ sót danh sách hoặc tổng hợp phụ thuộc |
| **Theo nhóm key** | Xóa mọi trang/sort của `category-list:t17:category=7:*` | Nhiều biến thể cùng phụ thuộc vào một danh mục, tenant, bộ lọc hoặc tập dữ liệu | Cần quản lý thành viên nhóm và xử lý race khi tạo key mới |
| **Toàn bộ một cache** | Xóa tất cả entry của cache `productList` | Thay đổi diện rộng, cache nhỏ hoặc nghiệp vụ ít cập nhật | Đơn giản về logic; gây cold cache, stampede và tăng tải nguồn nếu dùng thường xuyên |

**Một key** xác định một giá trị đã lưu. **Một nhóm** là tập key có chung phụ thuộc nghiệp vụ, chẳng hạn cùng danh mục hoặc cùng tenant; nhóm không nhất thiết trùng với tiền tố chuỗi key. **Toàn bộ cache** là phạm vi của một cache name/region hoặc một instance tùy API, không đồng nghĩa với toàn bộ Redis.

Ví dụ một sản phẩm có thể xuất hiện trong nhiều nhóm: danh mục 7, danh sách khuyến mại, kết quả tìm kiếm và trang “sản phẩm nổi bật”. Vì vậy, chỉ dựa vào tiền tố `product:42` không thể tìm ra mọi bản sao phụ thuộc.

### Invalidation khác expiration và eviction

- **Invalidation:** ứng dụng chủ động đánh dấu hoặc xóa bản sao khi biết nguồn dữ liệu đã thay đổi; có thể xảy ra dù TTL chưa hết.
- **Expiration (TTL):** bản sao hết hiệu lực khi vượt thời gian sống; là giới hạn thời gian giữ, không phải tín hiệu chính xác rằng nguồn vừa cập nhật.
- **Eviction:** cache loại entry theo giới hạn bộ nhớ/số phần tử và chính sách như LRU/LFU; không phản ánh dữ liệu nguồn đã đúng hay sai.

Một entry được truy cập rất thường xuyên vẫn có thể **stale** nếu tên sản phẩm vừa đổi. Eviction không giải quyết stale và TTL chỉ có thể giới hạn thời gian cũ theo một chính sách đã định.

## 3. Bắt đầu từ bản đồ phụ thuộc, không bắt đầu từ lệnh xóa

Trước khi viết code invalidation, xác định mỗi cache entry được tạo từ **nguồn dữ liệu nào**. Cần ghi cả những biến thể theo tenant, ngôn ngữ, trang, thứ tự sắp xếp hoặc quyền xem.

Ví dụ bảng phụ thuộc:

| Sự kiện dữ liệu nguồn | Key chi tiết | Nhóm danh sách cần xem xét | Chú ý |
| --- | --- | --- | --- |
| Đổi tên sản phẩm 42 trong tenant t17 | Chi tiết sản phẩm 42 | Danh mục hiện tại, tìm kiếm theo tên, gợi ý có hiển thị tên | Một danh sách có thể chứa bản sao tên |
| Đổi danh mục sản phẩm 42 từ 7 sang 9 | Chi tiết sản phẩm 42 | **Danh mục 7 và 9**, nhóm tìm kiếm/bộ lọc có liên quan | Cần cả ngữ cảnh **trước** và **sau** cập nhật |
| Xóa sản phẩm 42 | Chi tiết sản phẩm 42 và negative cache (nếu có) | Tất cả danh sách/tổng hợp có chứa 42 | Xóa các bản cache chứa thực thể đã bị xóa |
| Thêm sản phẩm mới vào danh mục 7 | Key chi tiết mới nếu có | Danh sách danh mục 7, phân trang/sắp xếp liên quan | Danh sách chưa từng có sản phẩm mới vẫn cần làm mới |
| Chỉnh bản dịch tiếng Việt | Biến thể chi tiết `lang=vi-VN` | Các danh sách đã render bản tiếng Việt | Locale fallback có thể phụ thuộc bản dịch đó |
| Thay giá khuyến mại | Các giá trị chứa giá đã quy đổi | Nhóm khuyến mại/sắp xếp theo giá | Có thể cần yêu cầu độ mới nghiêm ngặt hơn mô tả |
| Đổi quyền truy cập tài nguyên | Các entry cá nhân hóa nếu có | Các projection chia sẻ theo quyền | Phân quyền phải được kiểm tra ở nguồn tin cậy |

**Quy tắc:** nhóm cần vô hiệu hóa được suy ra từ **mối quan hệ phụ thuộc của kết quả**, chứ không chỉ từ đường dẫn API hoặc tên cache.

Có thể biểu diễn quan hệ bằng một sơ đồ:

~~~mermaid
flowchart TD
    P["Product 42 thay đổi"] --> D["Cache chi tiết 42"]
    P --> C7["Nhóm danh mục cũ 7"]
    P --> C9["Nhóm danh mục mới 9"]
    P --> S["Các tìm kiếm bị ảnh hưởng"]
    P --> A["Các tập hợp/tổng hợp liên quan"]
    D --> R["Lần đọc sau tải bản mới"]
    C7 --> R
    C9 --> R
    S --> R
    A --> R
~~~

Nếu không biết chính xác danh sách tìm kiếm nào bị ảnh hưởng, có thể chấp nhận invalidation theo vùng rộng hơn hoặc dùng **revision/namespace** cho cả tập kết quả, với chi phí hit rate và bộ nhớ cần được đo.

### Key phải nhất quán từ lúc ghi đến lúc xóa

Ví dụ key hợp lệ:

~~~text
product-summary:v2:tenant=t17:id=42
category-list:v3:tenant=t17:category=7:lang=vi-VN:page=0:sort=popular
~~~

Trong triển khai, tạo key bằng **một hàm chuẩn hóa duy nhất**, bao gồm tenant tin cậy, ID, locale hiệu lực và mọi yếu tố làm thay đổi value. Nếu lúc đọc cache dùng `t17:42` mà lúc xóa dùng `42`, lệnh invalidation sẽ không tìm thấy entry cần xóa.

Không lấy tenant hoặc vai trò phân quyền trực tiếp từ query parameter mà không xác thực. Key tách dữ liệu giữa tenant chỉ là lớp bảo vệ phụ; authorization vẫn phải chạy khi cần, kể cả nếu đã có cache hit.

## 4. Vô hiệu hóa chính xác theo một khóa

Đây thường là phương án đơn giản nhất khi một update chỉ ảnh hưởng đến một bản ghi đã cache. Một vòng đời cache-aside:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: Ghi bản mới
    DB-->>W: Commit thành công
    W->>C: Evict(key)
    R->>C: Get(key)
    C-->>R: Miss
    R->>DB: Đọc dữ liệu mới
    DB-->>R: Kết quả mới
    R->>C: Put(key, kết quả)
~~~

Sơ đồ mô tả **thứ tự mong muốn**. Trong thực tế, việc cập nhật DB và xóa cache **không nằm trong cùng một transaction nguyên tử**; cần xử lý thời gian giữa commit và evict, lỗi xóa và các request đang đọc đồng thời.

### 4.1. Spring Cache: `@CacheEvict(key = ...)`

Giả sử dịch vụ query cache một `ProductSummary` theo tenant và ID:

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

Có thể khai báo một phương thức xóa key:

~~~java
@Service
public class ProductCacheCommands {
    @CacheEvict(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1"
    )
    public void evictOne(String tenantId, long productId) {
        // Spring Cache thực hiện eviction thông qua proxy.
    }
}
~~~

Lời gọi `evictOne("t17", 42)` thông qua **Spring bean/proxy** sẽ yêu cầu cache loại key `t17:42`. Mặc định `@CacheEvict` chạy sau khi phương thức được gọi thành công, tùy thời điểm interceptor của Spring; đặt annotation trực tiếp lên một phương thức `@Transactional` **không tự đảm bảo eviction diễn ra sau DB commit** do thứ tự interceptor/proxy.

Với ứng dụng cần rõ thứ tự, nên tách cập nhật trong transaction và **invalidation sau commit**. Cũng cần lưu ý khi gọi phương thức có annotation từ **chính class của nó** (self-invocation), interceptor cache dạng proxy có thể bị bỏ qua.

### 4.2. Đảm bảo chỉ vô hiệu hóa sau commit

Dưới đây là **một phác thảo Java cho Spring Boot**; các import, lớp repository và kiểu dữ liệu miền nghiệp vụ được lược bỏ. Mỗi lớp/record thuộc file Java riêng:

~~~java
public record ProductChanged(String tenantId, long productId) {}
~~~

~~~java
@Service
public class ProductWriter {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductWriter(
            ProductRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        repository.rename(tenantId, productId, newName);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductInvalidationListener {
    private final CacheManager cacheManager;

    public ProductInvalidationListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productSummary");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
    }
}
~~~

Ý nghĩa: chỉ khi transaction tạo sự kiện commit thành công, listener mới evict entry tương ứng. Trường hợp transaction rollback, event không dẫn tới invalidation từ listener này. Ví dụ dùng `CacheManager` để làm rõ thao tác; việc có bean cache nào, chọn Redis hay Caffeine tùy cấu hình ứng dụng.

**Giới hạn rất quan trọng:** event nội bộ và listener `AFTER_COMMIT` **không bền vững qua crash**. Nếu ứng dụng chết ngay sau commit và trước khi xóa cache, dữ liệu cũ có thể vẫn còn. Exception tại listener cũng không thể “undo” DB commit đã hoàn tất. Với yêu cầu đáng tin cậy, cân nhắc **transactional outbox** (ghi sự kiện cùng transaction DB rồi có worker phát lại), xử lý sự kiện idempotent, retry và TTL làm hàng rào dự phòng.

## 5. Vô hiệu hóa theo nhóm: nhóm key là một khái niệm nghiệp vụ

Hãy xét endpoint danh sách `GET /categories/7/products` với nhiều bản phân trang, sort và locale:

~~~text
category-list:v3:tenant=t17:cat=7:page=0:sort=name:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=1:sort=name:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=0:sort=price:lang=vi-VN
category-list:v3:tenant=t17:cat=7:page=0:sort=name:lang=en-US
~~~

Sau khi thêm hoặc xóa một sản phẩm trong danh mục 7, **nhiều trang** có thể đổi vì việc phân trang và sắp xếp làm vị trí sản phẩm dịch chuyển. Chỉ xóa key trang đang chứa sản phẩm đó không nhất thiết đủ.

Đặt tên nhóm theo ngữ nghĩa, ví dụ:

~~~text
group = category-list | tenant=t17 | category=7
members = tất cả page/sort/locale chứa danh sách danh mục 7
~~~

Có bốn hướng phổ biến để xóa nhóm. Chọn theo số lượng key, tần suất update và yêu cầu độ mới, vì mỗi hướng có trade-off.

### 5.1. Hướng A — Xóa cả một cache region

Spring Cache hỗ trợ:

~~~java
@CacheEvict(cacheNames = "productList", allEntries = true)
public void evictEveryProductList() {
    // Lời gọi qua Spring proxy; xóa toàn bộ region productList.
}
~~~

`allEntries = true` nghĩa là xóa **mọi entry của cache `productList`**, không chỉ riêng danh mục 7 hay tenant t17. Đây là lựa chọn hợp lý khi cache nhỏ, số update ít, hoặc dữ liệu thay đổi khiến mọi danh sách đều lỗi thời.

Ưu điểm: không cần liệt kê thành viên nhóm. Nhược điểm: có thể gây miss diện rộng, đẩy tải về DB và tăng cache stampede. Với Redis, thao tác clear của Spring Data Redis còn phụ thuộc **batch strategy** của `RedisCacheWriter`; ở cấu hình mặc định có thể dùng lệnh `KEYS` để xác định key trong region, rất tốn kém trên không gian key lớn. Tránh coi `allEntries` là thao tác luôn rẻ; tìm hiểu và cấu hình cách xóa phù hợp trước khi dùng trong production.

### 5.2. Hướng B — Lập chỉ mục ngược từ nhóm tới các key

Thay vì quét Redis, ứng dụng có thể giữ tập thành viên cho mỗi nhóm:

~~~text
Cache entries:
  productList::v3:t17:cat7:page0:sortName:vi-VN
  productList::v3:t17:cat7:page1:sortName:vi-VN

Group index (Redis SET):
  group:index:category:t17:7
      -> [productList::v3:t17:cat7:page0:sortName:vi-VN,
          productList::v3:t17:cat7:page1:sortName:vi-VN]
~~~

Khi cache một danh sách, ứng dụng ghi entry và đăng ký key vào index (ví dụ `SADD groupKey cacheKey`). Khi danh mục đổi, đọc các key trong index rồi yêu cầu xóa chúng (ví dụ `UNLINK`/`DEL`), sau đó dọn index theo chính sách.

Điểm cần thiết kế cẩn thận:

- **Đăng ký và ghi entry phải phối hợp an toàn.** Nếu một writer ghi key sau khi nhóm đã bị xóa nhưng trước khi kịp đăng ký, một bản cũ có thể lọt lại. Chỉ dùng lệnh tuần tự tách rời không tạo được bảo đảm nguyên tử.
- **Index có thể lớn.** Redis SET cũng chiếm RAM; dùng phân đoạn, TTL/cleanup phù hợp và tránh `SMEMBERS` trả về số lượng quá lớn trong một request. Có thể duyệt tập theo batch khi chấp nhận xóa dần.
- **Một key thuộc nhiều nhóm.** Ví dụ kết quả tìm kiếm liên quan cả danh mục và nhãn hiệu; cần đăng ký mọi phụ thuộc có thể khiến value thay đổi.
- **Một cache entry có thể hết TTL nhưng còn trong index.** Cần cleanup hoặc TTL index, đồng thời lưu ý TTL của index không nên khiến key còn sống bị mất khỏi danh sách vô hiệu hóa.
- Các thao tác Redis có thể được phối hợp bằng Lua/transaction ở cùng Redis trong giới hạn phù hợp, nhưng **không tự trở thành transaction nguyên tử cùng DB**. Trên Redis Cluster, script đa key còn phải tuân thủ ràng buộc cùng hash slot.

Chỉ mục nhóm có ích khi cần xóa tập key đã biết và việc theo dõi thành viên tương đối ổn định. Với cập nhật nhiều, số biến thể vô hạn và yêu cầu consistency cao, chiến lược revision dưới đây thường dễ kiểm soát hơn.

### 5.3. Hướng C — Đổi generation/revision của nhóm

Thay vì xóa từng entry, dùng **generation** của nhóm như một thành phần cache key:

~~~text
Group: category-list:t17:cat7
Current generation: 18

category-list:v3:tenant=t17:cat=7:gen=18:page=0:sort=name
category-list:v3:tenant=t17:cat=7:gen=18:page=1:sort=name
~~~

Sau khi dữ liệu thuộc danh mục 7 đổi và commit thành công:

~~~text
generation(category-list:t17:cat7): 18 -> 19

Từ thời điểm reader thấy generation 19:
category-list:v3:tenant=t17:cat=7:gen=19:page=0:sort=name
~~~

Các key generation 18 còn tồn tại đến khi TTL/eviction loại bỏ nhưng **không được reader dùng nữa khi đã thấy generation 19**. Thao tác chuyển generation có thể thực hiện qua một bộ đếm ở nơi dùng chung, như `INCR` trong Redis, với chiến lược quản lý phiên bản đáng tin cậy. Đây là **logical invalidation**: thay đổi cách đặt key để bỏ qua nhóm cũ, không nhất thiết xóa vật lý ngay.

Ưu điểm: chi phí invalidation không tăng tuyến tính theo số trang, locale và sort của nhóm. Hạn chế:

1. Reader **phải lấy được generation mới** trước khi tạo key. Nếu cache generation ngay ở L1 quá lâu, reader vẫn tiếp tục dùng generation 18 và trả dữ liệu cũ.
2. Old entries vẫn chiếm dung lượng cho đến khi hết TTL hoặc được dọn. Một nhóm cập nhật nhiều có thể tạo nhiều generation và làm tăng memory.
3. Phải quản lý bộ đếm/revision qua restart, failover hoặc đồng bộ nguồn để tránh tái sử dụng generation cũ một cách vô ý; cách cấp số không đảm bảo sẽ khiến các reader dùng generation khác nhau.
4. Một reader có thể đọc dữ liệu nguồn cũ trong lúc transaction cập nhật. Việc tăng generation giúp cô lập giá trị được tạo dưới generation cũ, nhưng **không tự giải quyết mọi race/độ trễ truyền event** hoặc đọc sai snapshot nguồn.

Generation ở ví dụ là phiên bản **nội dung của nhóm**; nó khác với `v3`, phiên bản định dạng schema/key. Có thể kết hợp cả hai nhưng phải có chính sách rõ ràng.

### 5.4. Hướng D — Quét key theo tiền tố/pattern

Nếu mọi thành viên nhóm có tiền tố ổn định trong Redis, có thể duyệt bằng `SCAN MATCH` theo batch:

~~~text
SCAN 0 MATCH productList::v3:tenant=t17:cat=7:* COUNT 500
# Tiếp tục SCAN với cursor trả về cho đến khi cursor trở lại 0.
# Xóa các key tìm được theo batch bằng UNLINK/DEL phù hợp.
~~~

`SCAN` là cơ chế duyệt tăng dần: `COUNT` chỉ là gợi ý, mỗi lần có thể trả ít hoặc không có key; khi tập dữ liệu thay đổi trong lúc duyệt, cùng key có thể xuất hiện nhiều lần và không có bảo đảm snapshot nguyên tử. Phải xóa idempotent, không giả định một lượt SCAN đồng nghĩa đã chặn key mới phát sinh.

**Tránh `KEYS pattern` trên Redis lớn khi phục vụ traffic**, vì việc duyệt toàn bộ keyspace có thể gây block đáng kể. `SCAN` giúp chia nhỏ công việc nhưng vẫn tiêu tốn CPU/network và không đảm bảo instant invalidation. Redis Cluster cần xử lý các node/slot thích hợp. Với kho cache rất lớn và yêu cầu stale thấp, thường ưu tiên generation hoặc danh mục thành viên được thiết kế rõ ràng.

Tên thật của key trong Redis có thể có prefix từ `RedisCacheManager` (chẳng hạn `cacheName::`), serializer và cách escape; kiểm tra key thực tế trước khi dùng pattern. Phải ràng buộc tenant, category và các phần chuỗi đã encode để không xóa nhầm nhóm khác.

## 6. Chọn chiến lược theo đặc tính nhóm

| Tình huống | Hướng khởi đầu | Khi nào thay đổi |
| --- | --- | --- |
| Cập nhật một `ProductSummary` theo ID | Xóa chính xác key | Nếu còn các list/search/aggregate phụ thuộc, bổ sung group |
| Vài chục key danh sách, cập nhật rất ít | Xóa cache region hoặc index nhóm nhỏ | Khi xóa rộng làm tăng miss/DB QPS |
| Một danh mục có nhiều trang, locale và sort | Generation theo danh mục | Nếu cần giải phóng old entries ngay, bổ sung cleanup |
| Cần xóa đúng tập key thuộc nhiều nhóm | Index ngược group → key | Khi index quá tốn bộ nhớ hoặc race khó kiểm soát |
| Hệ thống cũ đã có prefix rõ nhưng không có index | `SCAN MATCH` theo batch, có theo dõi tiến độ | Khi số key lớn hoặc yêu cầu stale nghiêm ngặt |
| Dữ liệu rất nhạy với tính đúng đắn | Đọc từ nguồn tin cậy hoặc cơ chế version/consistency phù hợp | Không dựa riêng vào invalidation bất đồng bộ |

Đừng xem tên prefix là hợp đồng phụ thuộc duy nhất. Một entry tìm kiếm sản phẩm có thể không chứa ID sản phẩm trong key nhưng vẫn bị ảnh hưởng khi sản phẩm đổi tên; cần thiết kế mapping nhóm hoặc chọn chiến lược invalidation rộng có chủ đích.

## 7. Phân tán nhiều instance: xóa Redis chưa xóa Caffeine

Trong triển khai **L1 Caffeine mỗi JVM → L2 Redis dùng chung → database**, có thể xảy ra:

~~~mermaid
sequenceDiagram
    participant A as Instance A
    participant DB as Database
    participant R as Redis L2
    participant B as Instance B (Caffeine L1)
    A->>DB: Commit sửa Product 42
    A->>R: Evict Product 42
    Note over B: L1 vẫn giữ giá trị cũ
    B->>B: GET Product 42, L1 hit
    Note over B: Trả dữ liệu cũ nếu chưa có cơ chế đồng bộ
~~~

Vì thế phải xác định **phạm vi xóa ở từng tầng**:

- **L1 Caffeine:** entry thuộc **từng process JVM**. Event nội bộ nhận ở A không tự chạy trên B.
- **L2 Redis:** key dùng chung có thể bị xóa từ bất kỳ instance nào; sau đó các request miss ở L2 sẽ phải đọc nguồn.
- **Nguồn dữ liệu:** cần đọc đúng tenant và phiên bản sau commit; key của các tầng phải có ngữ nghĩa tương thích.

Các lựa chọn cho L1:

1. **TTL ngắn và chấp nhận stale có giới hạn.** Dễ vận hành; chỉ phù hợp khi hợp đồng nghiệp vụ cho phép.
2. **Broadcast sự kiện invalidation** theo key/nhóm đến tất cả instance. Redis Pub/Sub cho truyền nhanh nhưng subscriber offline **không nhận lại thông điệp bị bỏ lỡ**; kết hợp TTL/revision hoặc sử dụng hàng đợi/sự kiện bền vững nếu cần replay.
3. **Kiểm tra group generation/revision dùng chung.** L1 không được tiếp tục dùng giá trị theo revision cũ vượt giới hạn stale; việc đọc revision cũng có chi phí mạng.
4. **Bỏ qua L1 cho dữ liệu quan trọng** nếu chưa có cách bảo đảm độ mới.

Lưu ý: `CompositeCacheManager` của Spring chọn manager có thể cung cấp cache theo tên; **bản thân nó không triển khai luồng read-through L1 → L2 → DB và invalidation liên tầng**. Muốn hai tầng đúng nghĩa cần adapter/logic phối hợp hoặc thư viện đã xác minh rõ hành vi xóa, TTL và lỗi. Đừng mặc định rằng thêm hai `CacheManager` sẽ xử lý vấn đề nhất quán.

### Sự kiện nhóm phải đủ thông tin

Với sản phẩm chuyển từ danh mục 7 sang 9, event nên chứa **tenant ID, product ID, category cũ và category mới** (và revision nếu có). Nếu listener chỉ biết category mới, nó sẽ bỏ sót các cache danh sách của category cũ.

~~~java
public record ProductMoved(
    String tenantId,
    long productId,
    long oldCategoryId,
    long newCategoryId,
    long revision
) {}
~~~

Sau commit, consumer có thể vô hiệu hóa detail 42, group category 7 và group category 9. Truyền event **idempotent**: nhận trùng một event nên cho cùng kết quả. Với generation kiểu `INCR`, đừng tăng mù quáng mỗi lần nhận lại cùng event nếu hệ thống yêu cầu xử lý đúng một revision; dùng mã sự kiện/dedup hoặc cập nhật generation theo revision có điều kiện.

## 8. Những race condition cần hiểu trước khi tin vào invalidation

### 8.1. Miss đang nạp lại có thể ghi trả dữ liệu cũ

Xét một lần đọc `R` và một lần ghi `W`:

| Thứ tự | Hành động | Kết quả |
| --- | --- | --- |
| 1 | R cache miss, đọc bản cũ `name = A` từ DB | R giữ A trong bộ nhớ |
| 2 | W commit `name = B` | DB đã là B |
| 3 | W evict key chi tiết | Cache trống |
| 4 | R ghi bản A vào cache sau khi evict | Cache lại chứa **A** |
| 5 | Request tiếp theo hit | Có thể trả dữ liệu stale |

Đây là **stale-fill race**. “Evict sau commit” chỉ giải quyết thứ tự của **writer**, không khóa các reader đã đọc nguồn trước đó.

Tùy yêu cầu, cân nhắc:

- **Version/revision trên value:** so sánh revision khi ghi cache; không cho bản cũ ghi đè bản mới nếu có cơ chế kiểm tra nguyên tử và nguồn revision đáng tin cậy.
- **Generation của group/entry:** reader gắn với generation đang biết; một lần invalidation chuyển key sang generation mới, nên bản cũ ghi vào namespace cũ không còn được dùng bởi reader đã thấy revision mới.
- **Điều phối nạp theo key:** giảm số loader đồng thời, nhưng lock đơn thuần không thay thế kiểm tra version khi DB đang đổi.
- **Dữ liệu yêu cầu nhất quán mạnh:** bỏ cache hoặc thực hiện đường đọc/ghi có cơ chế nhất quán riêng, thay vì chỉ dùng cache-aside với evict bất đồng bộ.

### 8.2. Commit xong nhưng event bị mất

Nếu process chết sau DB commit mà trước khi evict Redis, bản cũ tồn tại đến TTL hoặc lâu hơn khi thiếu expiration. Để giảm rủi ro, có thể ghi event trong **transactional outbox** cùng DB transaction, rồi worker xử lý/retry với idempotency và theo dõi số sự kiện chưa phát. Một lần commit DB vẫn không thể cùng lúc atomically commit Redis và mọi JVM nếu không có giao thức phù hợp.

### 8.3. Hai sự kiện tới sai thứ tự

W1 sửa sản phẩm sang phiên bản 11 rồi W2 sửa sang 12. Nếu sự kiện 12 đến trước 11, thao tác chỉ `evict(key)` thường an toàn về mặt **xóa lặp**, nhưng cơ chế **refresh trước để ghi value** có thể bị sự kiện cũ ghi đè dữ liệu mới nếu không kiểm tra revision.

Nếu dùng event để **đặt giá trị vào cache**, yêu cầu version monotonically increasing hoặc compare-and-set theo revision; một consumer không được ghi phiên bản 11 lên phiên bản 12.

### 8.4. Invalidation thành công nhưng cache stampede

Sau một lần xóa nhóm 5.000 key phổ biến, nhiều request lập tức miss và cùng nạp từ DB. Có thể giảm tải bằng invalidation theo vùng nhỏ hơn, làm mới có kiểm soát, single-flight theo key, giới hạn số lần tải nguồn và stagger/jitter. **Không nên xóa toàn bộ cache theo lịch thường xuyên** nếu tạo các đợt tải dồn quá lớn.

Spring `@Cacheable(sync = true)` có thể hỗ trợ single-flight ở phạm vi cache provider, nhưng **không mặc nhiên là khóa phân tán toàn cụm**, và không kết hợp với `unless` trong cùng annotation. Đối với nhiều instance, cần điều tiết tải nguồn ở cấp thích hợp.

## 9. TTL là giới hạn dự phòng, không phải cam kết nhất quán

Giả sử TTL của `product-summary` là 120 giây và có một sự kiện invalidation bị mất. Trong mô hình đơn giản `expireAfterWrite`, một bản sao vừa được ghi có thể được trả cho đến khi hết TTL, dù DB đã đổi ngay sau đó.

Các yếu tố cần nêu rõ trong hợp đồng dữ liệu:

- **Độ stale chấp nhận được**: ví dụ mô tả công khai có thể cũ vài chục giây, còn quyền truy cập/giá/tồn kho đòi hỏi quy tắc khác.
- **Phạm vi áp dụng TTL**: Redis L2 và Caffeine L1 có thể có thời gian sống khác; đọc từ L2 rồi đặt TTL mới cho L1 có thể làm kéo dài tuổi bản sao nếu không xét TTL còn lại.
- **Hành vi khi mất event**: TTL giúp hạn chế độ cũ trong điều kiện cache còn hoạt động bình thường, nhưng không đảm bảo phát hiện hoặc xử lý chính xác mọi race.
- **Hành vi khi cache lỗi**: timeout, fallback có giới hạn và bảo vệ DB; nếu không thể xác minh revision cho dữ liệu quan trọng, hãy chọn phương án an toàn theo nghiệp vụ.

Không dùng TTL thay thế bước **xác thực/phân quyền cập nhật**. Khi quyền truy cập bị thu hồi, việc entry chưa hết TTL không được phép mở đường truy cập trái phép.

## 10. Quan sát vận hành và kiểm chứng phương án

Thiết kế invalidation đúng cần được chứng minh bằng cả **tính đúng đắn** và **chi phí hệ thống**. Không chỉ đo số lệnh `DEL` hoặc `UNLINK`.

| Nhóm chỉ số | Cần đo | Ý nghĩa |
| --- | --- | --- |
| Đúng đắn | Số stale read vượt giới hạn; request vẫn thấy giá trị cũ sau update | Đáp ứng freshness contract hay không |
| Lan truyền | Thời gian từ DB commit đến L1/L2 không còn phục vụ giá trị cũ | Độ trễ sự kiện nhiều instance |
| Độ tin cậy | Sự kiện invalidation thất bại, retry, độ trễ outbox, consumer lag | Lỗi xóa có được phát hiện và sửa? |
| Quy mô | Số key bị xóa cho mỗi update, số key/group, thời gian quét | Invalidation có phạm vi quá rộng? |
| Hiệu năng | API p50/p95/p99, hit/miss rate từng tầng, DB reads/s | Xóa cache có làm tăng độ trễ và tải nguồn? |
| Dung lượng | Memory Redis/Caffeine, old generation còn tồn tại, eviction | Versioning có để lại quá nhiều bản sao cũ? |
| Chống dồn tải | Concurrent DB loads trên một hot key, timeout, circuit breaker | Có stampede sau invalidation không? |

**Ví dụ định lượng:** một danh mục có 20 trang được cache, mỗi trang có 3 sort và 2 locale → tối đa khoảng **120 key biến thể** cho danh mục đó, chưa tính filter và tenant. Nếu mỗi lần đổi tên một sản phẩm lại clear toàn bộ cache `productList` gồm 100.000 key, phạm vi xóa có thể rộng hơn hàng trăm lần so với nhu cầu thực. Tuy nhiên, chọn chỉ xóa 120 key vẫn chưa đủ nếu sản phẩm xuất hiện trong search/aggregate ở nhóm khác. Phải đối chiếu bản đồ phụ thuộc.

Thiết lập dashboard thể hiện **tỉ lệ hit trước/sau cập nhật**, thời gian miss tăng đột biến và QPS DB. Với Redis, `keyspace_hits` và `keyspace_misses` là bộ đếm cấp instance, không mặc nhiên là hit rate riêng của một cache name. Cần instrument tại ứng dụng nếu nhiều workload dùng chung Redis.

## 11. Kịch bản kiểm thử bắt buộc

| Kiểm thử | Các bước | Kỳ vọng |
| --- | --- | --- |
| Xóa một key | Làm ấm summary 42 và 43; cập nhật 42 | Chỉ 42 phải nạp lại, 43 vẫn hit nếu không phụ thuộc |
| Transaction rollback | Cập nhật 42 nhưng gây rollback | Không phát sự kiện sau commit; cache không tự bị xóa bởi listener này |
| Đổi danh mục | Chuyển 42 từ 7 sang 9, đã làm ấm nhiều page/sort | Detail 42, nhóm 7 và 9 đều dùng bản phù hợp |
| Đa ngôn ngữ | Làm ấm `vi-VN` và `en-US`; sửa bản dịch tiếng Việt | Xóa các biến thể thực sự phụ thuộc bản dịch đó |
| Nhiều tenant | Cache tenant A và B cùng ID 42; sửa A | Dữ liệu của B không bị lẫn; group scope không xóa nhầm tenant |
| Nhiều instance | Làm ấm L1 ở A/B và L2 Redis; update ở A | B không giữ stale vượt giới hạn đã công bố |
| Event bị mất | Chặn consumer/event trong một lần commit | Có retry/replay hoặc TTL fallback được đo |
| Stale-fill race | Cho R đọc A rồi tạm dừng; W commit B và evict; R tiếp tục put A | Cơ chế revision hoặc test phát hiện stale |
| Invalidation nhiều key | Vừa thêm key mới vừa SCAN/xóa nhóm | Không tuyên bố quét là nguyên tử; xử lý race theo thiết kế |
| Stampede | Evict hot key khi có 200 request đồng thời | DB loads có giới hạn; lỗi cache không gây sập nguồn |
| Event trùng/đảo thứ tự | Phát lại event 11, 12, 11 | Không ghi phiên bản cũ đè lên mới; idempotency đúng |
| Sự cố Redis | Redis timeout hoặc không xóa được một nhóm | Có cảnh báo, retry và fallback có giới hạn |

Đối với nhóm dùng generation, cần thêm phép thử **reader giữ generation cũ trong L1**, **Redis restart** và **old generation cleanup**. Không chỉ test rằng chuỗi key chứa `gen=19`; phải kiểm tra response sau cập nhật và tình huống request xen kẽ giữa các instance.

## 12. Bài thực hành tổng hợp

Xây một dịch vụ sản phẩm tối thiểu với hai API đọc và hai thao tác ghi:

~~~http
GET   /products/{id}
GET   /categories/{id}/products?page=0&sort=name
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

Yêu cầu:

1. **Thiết kế cache key:** tenant + ID sản phẩm cho summary; tenant + danh mục + page + sort + locale cho list nếu response phụ thuộc những chiều đó. Xác định TTL theo độ mới cho phép.
2. **Vô hiệu hóa một key:** cập nhật tên sản phẩm, evict summary sau commit. Dùng Spring Cache hoặc `CacheManager` và xác minh key đọc/xóa khớp nhau.
3. **Vô hiệu hóa theo nhóm:** khi chuyển danh mục, vô hiệu hóa cả nhóm cũ và mới, không chỉ một trang. Thử một trong các cách: region, index nhóm hoặc generation; giải thích vì sao chọn.
4. **Triển khai hai instance:** thử Redis L2 và tùy chọn Caffeine L1; kiểm tra sự kiện invalidation đến mỗi instance, hoặc đo cửa sổ stale khi chọn TTL L1 ngắn.
5. **Thử race và lỗi:** rollback, event bị mất, reader miss ghi cache trễ, cập nhật lặp, Redis không sẵn sàng và hot key bị xóa hàng loạt.
6. **Lập báo cáo:** so sánh độ chính xác, p95/p99 API, hit rate, DB QPS, số key bị ảnh hưởng, bộ nhớ và độ trễ lan truyền invalidation trước/sau cải tiến.

### Câu hỏi tự kiểm tra

- Một sản phẩm đổi danh mục: tại sao phải xét **nhóm cũ và nhóm mới**?
- `@CacheEvict(allEntries = true)` xóa đúng **nhóm category=7** hay cả cache `productList`?
- Tại sao `@TransactionalEventListener(AFTER_COMMIT)` chưa đủ để đảm bảo event không bao giờ mất?
- Tại sao `SCAN MATCH` không cho bảo đảm xóa toàn bộ nhóm nguyên tử?
- Làm thế nào để một reader đã đọc giá trị cũ không ghi stale trở lại sau evict?
- Trong L1 Caffeine + L2 Redis, xóa key Redis đã làm dữ liệu trên mọi instance lập tức mới chưa?
- Khi đổi group generation, các key thuộc generation cũ đi đâu và chiếm bao nhiêu bộ nhớ?

Một chiến lược invalidation tốt có **phạm vi chính xác theo phụ thuộc dữ liệu**, **thứ tự phù hợp với DB commit**, **cách xử lý lỗi và concurrency**, và **số liệu chứng minh tác động**. Xóa quá hẹp làm mất tính đúng đắn; xóa quá rộng làm mất lợi ích của cache. Với DATA_CACHING, cần cân bằng hai phía dựa trên độ mới nghiệp vụ, khả năng chịu tải và ngân sách dung lượng.
