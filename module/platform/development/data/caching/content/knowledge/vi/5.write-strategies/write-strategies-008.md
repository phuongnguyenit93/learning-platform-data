# Phân biệt xác nhận ghi cache với bảo đảm dữ liệu bền vững

> **Module:** DATA_CACHING · **Chương:** Chiến lược ghi
>
> Một lệnh ghi Caffeine hoặc Redis trả thành công chỉ chứng minh thao tác đã được cache xử lý theo hợp đồng tại thời điểm đó. Nó không chứng minh giao dịch nghiệp vụ đã commit vào nguồn có thẩm quyền, dữ liệu đã được ghi bền vững xuống đĩa hay sẽ còn tồn tại sau restart/failover. Bài học này giải thích ranh giới giữa **xác nhận ghi cache**, **bảo đảm dữ liệu bền vững**, **độ mới** và **thời điểm API được phép báo thành công**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt xác nhận từ cache, Redis primary, replica, persistence và DB commit.
2. Hiểu vì sao một bản sao có TTL/eviction hoặc ở RAM không mặc nhiên có độ bền như nguồn có thẩm quyền.
3. So sánh cache-aside, write-through, write-around, write-behind và các mốc ACK tương ứng.
4. Nhận diện các cửa sổ lỗi: cache ACK rồi DB rollback, DB commit rồi invalidation lỗi, ACK mất trên mạng, failover và race.
5. Thiết kế đường ghi Spring Cache, Caffeine, Redis cùng chính sách commit, outbox, idempotency, TTL và đo vận hành.

## 2. Một chữ thành công có thể có nhiều nghĩa

**ACK (acknowledgement)** là tín hiệu một thành phần đã xử lý hoặc chấp nhận yêu cầu đến mức quy định bởi chính thành phần đó. ACK của cache không tương đương ACK của DB. **Durability** là khả năng giữ thay đổi đã cam kết qua những loại sự cố đã định nghĩa. **Consistency** mô tả tính hợp lệ và nhất quán của dữ liệu quan sát được; **visibility** mô tả khi nào người đọc thấy bản mới.

| Mốc | Điều được biết khi thành công | Không tự suy ra |
| --- | --- | --- |
| Caffeine put hoàn tất | Value đã được đưa vào cache của tiến trình theo hợp đồng API | DB commit, lưu đĩa, đồng bộ JVM khác, sống qua restart hoặc eviction |
| Redis SET trả OK | Redis instance trả lời đã xử lý lệnh ghi vào dataset | Replica đã nhận, đã fsync, DB commit hoặc key luôn còn tồn tại |
| Redis có xác nhận từ replica | Một số replica đã bắt kịp mức replication được yêu cầu | Mọi replica đã bền vững trên đĩa hay failover không thể mất ghi |
| Redis persistence đã đồng bộ theo cấu hình | Tầng Redis có bảo đảm khôi phục tương ứng | Dữ liệu nghiệp vụ tại DB đã commit, giá trị cache đang mới hoặc đúng |
| DB transaction COMMIT thành công | Nguồn DB công nhận giao dịch theo chính sách lưu trữ của nó | Mọi cache đã invalidation, replica đọc đã bắt kịp |
| HTTP 200/201 đến client | Ứng dụng tuyên bố thành công theo hợp đồng API | Mã HTTP tự tạo ra durability dù code chỉ đợi cache ACK |

Một value cache có thể **mới nhưng không bền vững**, hoặc **được persist nhưng đã lỗi thời**. Bảo vệ nghiệp vụ phải xử lý cả hai trục này. Tên thành phần không thay thế hợp đồng: Redis có thể cấu hình không persistence hoặc có persistence, DB cũng có chính sách giao dịch và replication riêng.

## 3. Trình tự ghi khi DB là nguồn có thẩm quyền

Trường hợp phổ biến: dữ liệu giao dịch được ghi vào DB; cache chỉ giữ bản sao để giảm độ trễ và tải nguồn. Một thiết kế cache-aside điển hình ghi nguồn trước và vô hiệu hóa bản cũ sau khi commit.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as Database
    participant C as Cache
    U->>S: Yêu cầu cập nhật
    S->>D: BEGIN / UPDATE / COMMIT
    D-->>S: Commit thành công
    S->>C: Invalidate key sau commit
    alt Cache xử lý được
        C-->>S: ACK
    else Cache lỗi
        C-->>S: Timeout / error
        S->>S: Ghi nhận và lên lịch xử lý lại
    end
    S-->>U: Kết quả theo commit nguồn và hợp đồng API
~~~

Nếu DB đã commit nhưng Redis timeout khi xóa key, nghiệp vụ có thể vẫn đã được lưu thành công. Rủi ro lúc này là cache còn giá trị cũ; cần TTL giới hạn stale, giám sát, retry/outbox hoặc đường đọc nguồn trong các thao tác phải nhìn thấy commit ngay.

Ngược lại, ghi cache rồi báo thành công **trước khi DB commit** có thể tạo lời hứa sai:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant C as Cache
    participant D as Database
    U->>S: Tạo đơn hàng
    S->>C: SET order = confirmed
    C-->>S: ACK
    S-->>U: 200 OK "Đã lưu"
    S--xD: Crash trước khi DB COMMIT
    Note over U,D: Người dùng thấy thành công nhưng DB chưa có đơn
~~~

Với đơn hàng, số dư hoặc tồn kho dùng để xác nhận giao dịch, phản hồi hoàn tất phải dựa trên nguồn có thẩm quyền và điều kiện transaction phù hợp. Cache chỉ giúp đọc/hiển thị nhanh, không thay thế kiểm tra tại thời điểm quyết định.

## 4. Redis SET OK, persistence và replication

Lệnh Redis ví dụ:

~~~redis
SET catalog:product:982 "{\"title\":\"Sổ tay\",\"revision\":12}" EX 300
~~~

Khi Redis trả **OK**, instance xử lý lệnh đã lưu value vào dataset. **EX 300** đặt TTL 300 giây; đây là chính sách tuổi thọ của key, không phải bảo đảm lưu đĩa. Key vẫn có thể expire, bị eviction, xóa chủ động hoặc mất trong sự cố phù hợp cấu hình Redis.

### 4.1. Những cơ chế persistence khác nhau

| Cơ chế | Ý nghĩa | Rủi ro khi sự cố |
| --- | --- | --- |
| Không persistence | Chủ yếu duy trì dataset trong bộ nhớ | Restart có thể mất toàn bộ dữ liệu Redis |
| RDB snapshot | Lưu snapshot vào những thời điểm theo cấu hình | Những ghi sau snapshot gần nhất có thể mất |
| AOF | Nhật ký các thao tác thay đổi, cho phép phục hồi theo cấu hình | Mức độ bền phụ thuộc chính sách đồng bộ và đĩa |
| AOF appendfsync everysec | Thường fsync theo nhịp khoảng một giây | Crash có thể mất một số ghi gần đây; không có cam kết cứng đúng một giây |
| AOF appendfsync always | Cố gắng fsync theo mỗi lần ghi | Thường bền hơn nhưng tốn I/O và không tuyệt đối trước mọi lỗi phần cứng/topology |

Persistence giúp phục hồi **bytes**, không tự làm value đúng với DB. Nếu Redis persist revision 11 rất chắc chắn trong khi DB đã commit revision 12 thì kết quả vẫn stale. Việc bật AOF không thay thế TTL/invalidation, key đúng ngữ cảnh, transaction hay kiểm tra quyền.

### 4.2. Replication ACK không đồng nghĩa durability

Redis replication thường bất đồng bộ trong nhiều cấu hình. Primary có thể trả OK trước khi replica nhận lệnh. Nếu primary lỗi ngay sau đó, failover chọn replica chưa bắt kịp có thể khiến write đã ACK không còn.

Cơ chế đợi replica như **WAIT** có thể giảm rủi ro ở một số tình huống bằng cách chờ tiến độ replication. Tuy nhiên, ACK replication không tự bảo đảm mọi replica đã fsync hoặc hệ thống không thể mất ghi trong mọi failover. Cần xem phiên bản Redis, cấu hình persistence, timeout, số replica và chiến lược failover.

### 4.3. Timeout không có nghĩa lệnh chắc chắn thất bại

~~~mermaid
sequenceDiagram
    participant S as Service
    participant R as Redis
    S->>R: SET key = value
    R->>R: Đã áp dụng ghi
    R--xS: Phản hồi OK bị mất trên mạng
    Note over S,R: Caller không biết chắc trạng thái ghi
~~~

Nếu kết nối timeout, lệnh có thể chưa đến Redis **hoặc đã thực hiện nhưng ACK bị mất**. Retry thao tác có side effect như tăng counter, trừ số lượng hoặc cấp phát ID không được làm mù quáng; cần cơ chế idempotency, operation ID hay điều kiện revision phù hợp.

## 5. Caffeine put trong một JVM

Caffeine thường lưu object trực tiếp trong heap JVM. Việc hoàn tất put hoặc loader nạp một key có nghĩa trong phạm vi cache local, chứ không làm đối tượng trở thành dữ liệu nguồn bền vững.

~~~java
// ProductView là một DTO giả định của ứng dụng.
Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .build();

cache.put("tenant:42:product:982",
    new ProductView(982L, 12L, "Sổ tay"));
~~~

Ví dụ cần import Caffeine, Duration và kiểu DTO phù hợp. JVM restart làm mất cache local; instance khác có bản cache riêng; giới hạn kích thước, TTL và eviction có thể loại value bất cứ lúc nào theo chính sách. Với các đối tượng mutable, cần tránh để caller sửa trực tiếp reference trong cache. Một lời gọi local nhanh không chứng minh DB đã commit.

## 6. So sánh chiến lược ghi và thời điểm trả ACK

Những tên gọi phổ biến mô tả **đường đi của dữ liệu**, chưa đủ để suy ra độ bền. Khi xem một thiết kế, câu hỏi quan trọng là: **Ứng dụng báo thành công sau bước nào, và bước đó được hệ thống nào bảo đảm?**

| Chiến lược | Luồng ghi điển hình | Mốc có thể trả ACK hoàn tất nghiệp vụ | Rủi ro chính |
| --- | --- | --- | --- |
| **Cache-aside / write-invalidate** | Ghi DB → commit → invalidate cache | Sau DB commit nếu hợp đồng chỉ yêu cầu nguồn được lưu bền | Invalidation lỗi/trễ; cache còn bản cũ; race |
| **Write-around** | Ghi trực tiếp nguồn, không lưu value mới vào cache | Sau commit nguồn | Cần xử lý key cache cũ; lượt đọc sau có thể miss |
| **Write-through** | Một lớp ghi đồng bộ chuyển thay đổi tới cache và nguồn | Chỉ sau khi nguồn có thẩm quyền được xác nhận đủ bền theo hợp đồng | Hai hệ thống không tự có transaction ACID chung |
| **Write-behind / write-back** | Nhận ghi ở cache/queue → flush về nguồn sau | Trước source commit chỉ có thể là ACK **accepted**, với bảo đảm tiếp nhận đã định nghĩa | Crash trước flush, backlog, mất thứ tự, ghi trùng |
| **Dual-write thủ công** | Ghi DB và cache bằng hai lệnh độc lập | Tùy mốc được chờ; không có atomicity mặc định | Crash hoặc timeout sau khi một bên đã thành công |

**Write-through** không mặc nhiên đồng nghĩa distributed transaction. Nếu ứng dụng ghi Redis thành công rồi DB rollback, cache và nguồn vẫn lệch. Nếu hệ thống trả thành công chỉ sau Redis ACK thì tên write-through không cứu được lời hứa nghiệp vụ.

### 6.1. Rủi ro đặc biệt của write-behind

Write-behind giảm độ trễ đường ghi đồng bộ vì có thể gom/batch nhiều cập nhật. Nhưng nếu client nhận phản hồi “đã lưu vĩnh viễn” lúc dữ liệu mới chỉ nằm trong RAM, crash trước khi flush có thể làm mất cập nhật.

Ví dụ **giả định**: dịch vụ ghi 500 cập nhật/giây và flush mỗi 20 giây. Một khoảng chưa xả có thể chứa khoảng **10.000 cập nhật**. Số thực tế phụ thuộc lưu lượng, retry và lịch flush; điều quan trọng là các cập nhật này có thể chưa commit ở nguồn.

Để dùng write-behind có trách nhiệm, phải định nghĩa:

1. ACK là **accepted** hay **committed**? Nếu mới tiếp nhận bất đồng bộ, cân nhắc trả HTTP 202 cùng operation ID.
2. Queue/log có **bền vững** qua crash hay chỉ là buffer RAM?
3. Có idempotency key, thứ tự theo aggregate, version và retry giới hạn không?
4. Nếu worker nhận sự kiện revision 13 trước revision 12, có thể ghi ngược dữ liệu cũ không?
5. Có cơ chế phát hiện dead-letter, lỗi lặp, backlog, thời gian chờ và cách cho người dùng biết tác vụ cuối cùng có thành công không?

Queue bền vững có thể làm ACK accepted đáng tin hơn, nhưng **chưa đồng nghĩa consumer đã commit nghiệp vụ**. Đừng dùng write-behind để “xác nhận” ngay chuyển tiền hoặc giữ sản phẩm cuối cùng mà chưa có giao dịch tại nguồn phù hợp.

## 7. Những cửa sổ lỗi của ghi DB và cache

### 7.1. Cache ghi trước, DB ghi sau

~~~text
t0: Redis SET product:982 = revision 12  -> OK
t1: Service trả "Đã lưu"                 -> Client tin thành công
t2: DB UPDATE revision 12                -> Rollback/timeout
t3: DB vẫn revision 11; cache là revision 12
~~~

Cache hiển thị **dữ liệu chưa từng được commit**. TTL dù ngắn vẫn chỉ giới hạn thời gian sai lệch, không thay đổi thực tế API đã xác nhận sai.

### 7.2. DB commit trước, invalidation thất bại

~~~text
t0: DB COMMIT revision 12                -> OK
t1: Redis DEL product:982                -> Timeout
t2: API trả kết quả commit DB            -> Nguồn đã lưu
t3: Request GET Redis                     -> Có thể nhận revision 11
~~~

Trong trường hợp này, durability nguồn và độ mới cache là hai vấn đề riêng. Khi cache là tối ưu hóa, nên giữ kết quả commit đúng, đồng thời có cơ chế invalidate retry/outbox hoặc TTL theo mức stale cho phép. Không tự động rollback giao dịch đã commit chỉ vì Redis bị lỗi, trừ khi kiến trúc có cơ chế bù trừ nghiệp vụ được thiết kế rõ ràng.

### 7.3. Reader ghi ngược dữ liệu cũ sau khi writer đã invalidate

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>C: GET K
    C-->>R: miss
    R->>D: SELECT
    D-->>R: revision 11
    W->>D: COMMIT revision 12
    W->>C: DEL K
    C-->>W: ACK
    R->>C: SET K = revision 11
    C-->>R: ACK
    Note over C: Cache lại chứa bản cũ
~~~

Ngay cả lệnh DEL ACK sau commit cũng không loại trừ mọi **stale-write race**. Các chiến lược phụ thuộc mức độ mới yêu cầu:

- TTL hữu hạn và đo khoảng stale thực tế nếu nội dung hiển thị có thể cũ.
- Versioned key hoặc revision/epoch lấy từ nơi đáng tin, tránh dùng key của revision đã hết hiệu lực.
- Ghi cache có điều kiện theo revision và thao tác so sánh/ghi **nguyên tử**; nếu key bị xóa, so sánh với value hiện có là chưa đủ vì mốc revision có thể đã mất. Có thể cần revision fence/tombstone riêng.
- Đồng bộ luồng đọc/ghi ở mức cần thiết hoặc bỏ qua cache trong các quyết định giao dịch đòi hỏi trạng thái hiện hành.

Đây là vấn đề **thứ tự và nhất quán**, không phải vấn đề Redis có persist xuống đĩa hay không.

## 8. Spring Cache: annotation không tự tạo giao dịch chung với DB

Spring Cache cung cấp @Cacheable, @CachePut, @CacheEvict; chúng diễn đạt thao tác cache qua một CacheManager như Caffeine hoặc Redis. Chúng **không tự mở distributed transaction** giữa DB và cache. Nếu kết hợp @Transactional, thứ tự transaction advice/cache advice, proxy và thời điểm commit cần được kiểm tra; không nên giả định @CachePut trên một method @Transactional luôn chạy sau commit thành công.

### 8.1. Ví dụ invalidation theo sự kiện sau commit

~~~java
// ProductChanged.java
public record ProductChanged(long tenantId, long productId, long revision) {}
~~~

~~~java
// ProductWriteService.java: minh họa; repository và publisher do ứng dụng cung cấp.
@Service
public class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductWriteService(ProductRepository repository,
                               ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public long rename(long tenantId, long productId, String title) {
        // Kiểm tra quyền và các điều kiện nghiệp vụ tại ranh giới phù hợp.
        long revision = repository.renameAndIncrementRevision(
            tenantId, productId, title);
        publisher.publishEvent(new ProductChanged(tenantId, productId, revision));
        return revision;
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productViews");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
~~~

Đoạn ví dụ cần import Spring, bật transaction management/caching, cấu hình CacheManager và repository thực tế. Public record và public class nên đặt trong các file Java tương ứng. Key xóa phải trùng quy tắc key của đường @Cacheable, tốt nhất dùng chung một hàm tạo key. Với Caffeine trong nhiều instance, evict ở một instance không tự xóa bản tại những instance khác.

@TransactionalEventListener với pha **AFTER_COMMIT** tránh phát invalidation khi transaction bị rollback. Nhưng đây vẫn là **event trong process**: tiến trình có thể crash sau DB commit và trước khi listener thực thi xong. Lời gọi Redis evict cũng có thể timeout; listener này chưa bảo đảm event sẽ được nhận và xử lý cho đến cùng.

### 8.2. Transactional outbox khi cần khôi phục ý định đồng bộ

Một hướng phổ biến là ghi **outbox event trong cùng transaction với thay đổi nghiệp vụ**:

~~~mermaid
flowchart LR
    A["Transaction DB: UPDATE + INSERT outbox"] --> B["COMMIT"]
    B --> C["Worker đọc outbox đã commit"]
    C --> D["Gửi invalidation/refresh cache"]
    D --> E["Đánh dấu sự kiện hoàn tất"]
    D -. "Lỗi: retry" .-> C
~~~

~~~sql
BEGIN;
UPDATE product
SET title = :new_title,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id;

-- Chỉ tạo event nếu UPDATE nghiệp vụ thành công.
INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'ProductChanged', :product_id, :payload);
COMMIT;
~~~

SQL chỉ là pseudocode: triển khai thực tế cần kiểm tra số hàng update, tranh chấp revision, các điều kiện transaction và schema phù hợp. Điểm chính là **bản ghi nghiệp vụ và ý định xử lý invalidation commit cùng nhau**. Worker có thể tiếp tục sau crash vì sự kiện vẫn trong DB.

Outbox không tạo atomicity giữa DB và cache. Cần xử lý event lặp theo idempotency, event đến sai thứ tự bằng revision/sequence, retry có backoff, dead-letter, cảnh báo backlog và độ trễ invalidation. API có thể trả thành công sau DB commit **trước** khi cache đã hội tụ; thời gian stale cho phép vẫn phải được định nghĩa riêng.

## 9. Hợp đồng HTTP API: đã lưu, đã tiếp nhận hay chưa rõ kết quả?

Một mã HTTP không tự tạo bảo đảm nghiệp vụ. Phải thiết kế nghĩa của response theo **mốc đã thực sự hoàn tất**:

| Phản hồi | Hợp đồng phù hợp | Điều cần tránh |
| --- | --- | --- |
| **200 OK / 201 Created** cho thao tác ghi đã hoàn tất | Đã xác nhận commit ở nguồn có thẩm quyền; kiểm tra điều kiện nghiệp vụ và lỗi đồng thời đầy đủ | Trả thành công vì Redis hoặc Caffeine đã nhận write |
| **202 Accepted** cho tác vụ bất đồng bộ | Yêu cầu đã được tiếp nhận theo mức độ bền của queue/log được công bố; có operation ID và API tra trạng thái | Trả Accepted khi chỉ giữ request trong RAM dễ mất nhưng lại hứa chắc chắn sẽ xử lý |
| **409 Conflict** | Có xung đột version/điều kiện nghiệp vụ được phát hiện ở nguồn | Retry vô hạn để ghi đè thay đổi của người khác |
| **Timeout hoặc lỗi 5xx** | Caller có thể chưa biết thao tác thực sự đã commit hay chưa | Xem timeout là bằng chứng không commit và gửi lại thao tác không idempotent |

Ví dụ yêu cầu tạo đơn hàng: DB commit thành công nhưng response bị mất trên mạng. Nếu client gửi lại và server không có idempotency key/operation ID gắn với bản ghi bền vững, hệ thống có thể tạo đơn thứ hai. Một marker tạm thời trong Redis có TTL không phải cơ chế chống tạo đơn trùng duy nhất khi nguồn nghiệp vụ đòi hỏi cam kết mạnh.

Nếu hợp đồng là **đã tiếp nhận**, client cần phân biệt trạng thái pending, committed, failed và cancelled. Lưu việc accepted vào durable queue cũng chưa đồng nghĩa worker đã hoàn tất tác vụ; đây là một quá trình chuyển trạng thái cần truy vết.

### Một quy ước trạng thái minh họa

~~~text
POST /orders
Idempotency-Key: request-45

Phản hồi đồng bộ:
  201 Created       -> đơn đã commit ở DB

Hoặc phản hồi bất đồng bộ theo hợp đồng:
  202 Accepted      -> operation ID đã được lưu đủ bền
  GET /operations/{id}
      PENDING       -> còn đợi xử lý
      SUCCEEDED     -> nghiệp vụ đã commit
      FAILED        -> không hoàn tất và có nguyên nhân
~~~

Khi trả trạng thái SUCCEEDED phải dựa trên nguồn nghiệp vụ, không dựa trên sự tồn tại của một key cache. Mức bền vững của hàng đợi, hệ thống lưu trạng thái và khả năng khôi phục phải được đánh giá tương ứng.

## 10. Durable commit không tự bảo đảm đọc ngay bản mới

Xét trạng thái sau khi writer commit:

~~~text
Primary DB: revision 25  (đã commit)
Redis L2:   revision 24  (chưa invalidation)
Caffeine L1 revision 23  (ở instance A)
~~~

Người dùng vừa sửa tên sản phẩm nhưng một lượt đọc qua L1 vẫn có thể thấy revision 23. **Durability của DB và read-your-writes qua cache là hai hợp đồng khác nhau.** Có thể xử lý bằng:

1. **Trả dữ liệu mới ngay trong response ghi** khi phù hợp nghiệp vụ, thay vì đọc lại cache.
2. **Bypass L1/L2 và đọc đúng nguồn sau commit** cho các lượt cần read-your-writes.
3. **Invalidation đa tầng** sau commit; cần biết instance Caffeine khác, Redis và HTTP/CDN có giữ bản sao hay không.
4. **Key theo revision/epoch** đáng tin hoặc value chứa revision để tránh trả bản cũ vượt mức cho phép.
5. **Giám sát độ trễ đồng bộ** và thử nghiệm nhiều instance, không chỉ một JVM cục bộ.

Ngay cả khi đã bypass Redis/Caffeine, đọc từ **read replica** chưa bắt kịp primary, search index cập nhật bất đồng bộ hoặc API upstream có cache riêng vẫn có thể trả bản cũ. “Buộc đọc nguồn” phải chỉ rõ nguồn nào và mức nhất quán nào. Với thao tác có yêu cầu transaction mạnh, một lần đọc primary cũng chưa thay thế kiểm tra điều kiện trong giao dịch ghi nguyên tử.

### TTL, eviction và persistence phục vụ các mục tiêu khác nhau

- **TTL** giới hạn thời gian bản cache được phép tồn tại theo chính sách đã chọn; không bảo đảm vừa hết TTL thì mọi client có ngay dữ liệu mới nếu nguồn đọc vẫn trễ.
- **Eviction** có thể loại key trước TTL vì thiếu dung lượng; lần đọc sau thành miss.
- **Invalidation** chủ động bỏ bản được biết là cũ sau một cập nhật; phải xem xét race và đa tầng.
- **Persistence** giúp khôi phục dữ liệu Redis theo cấu hình; không sửa key thiếu tenant, serializer sai hay stale cache.
- **Replication** cung cấp thêm bản sao Redis; không mặc định có cùng mốc commit/durability như DB.

Với dữ liệu có tần suất cập nhật lớn, nên đo cả chi phí invalidate và số request bị miss sau cập nhật. Nếu tần suất ghi gần bằng tần suất đọc, cache có thể ít lợi ích vì liên tục bị xóa hoặc bị ghi đè.

## 11. RPO, RTO và phạm vi được phép mất

Để nói “bền vững” một cách đo được, hệ thống cần xác định phạm vi sự cố:

- **RPO (Recovery Point Objective):** mục tiêu lượng dữ liệu tối đa có thể mất, thường diễn tả bằng khoảng thời gian dữ liệu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục về mức hoạt động chấp nhận được.
- **Durable ACK boundary:** mốc API được phép xác nhận một thao tác nghiệp vụ đã hoàn tất.
- **Staleness budget:** độ trễ tối đa của dữ liệu đọc từ cache so với nguồn có thẩm quyền mà nghiệp vụ còn chấp nhận.

| Thành phần | Mất sau restart có chấp nhận được? | Hướng thiết kế |
| --- | --- | --- |
| Đơn hàng, thanh toán, số dư đã commit trong DB | Thường không, theo hợp đồng nghiệp vụ cốt lõi | Transaction, backup, durability/recovery phù hợp và kiểm thử |
| Redis lưu các projection có thể tái tạo | Thường có thể chấp nhận mất cache | Cold-start có kiểm soát, giới hạn DB QPS, chống stampede |
| Caffeine trong một JVM | Thường chấp nhận mất cache khi instance restart | Warmup chọn lọc, giới hạn heap, maximum size và TTL |
| Outbox event đã commit nhưng chưa phát | Có thể chậm nhưng không được âm thầm mất ý định xử lý | Retry, idempotency, giám sát tuổi backlog |
| Queue write-behind chờ DB commit | Phụ thuộc hợp đồng accepted/committed | Durable queue, log trạng thái và RPO phù hợp |

Một hệ thống có thể coi Redis là nguồn có thẩm quyền trong một thiết kế được đánh giá riêng, nhưng khi đó phải phân tích giao dịch, persistence, replication, backup, consistency và RPO/RTO của Redis như một hệ lưu trữ chính. Không thể chỉ bật AOF rồi tuyên bố đã đạt mọi bảo đảm của một DB giao dịch.

## 12. Kiểm thử lỗi tại các cửa sổ quan trọng

Happy path chỉ chứng minh thao tác hoạt động khi mọi thành phần đều khỏe. Bảo đảm durability phải được thử bằng lỗi tại từng mốc:

| Tình huống | Kết quả cần xác minh khi DB là nguồn |
| --- | --- |
| Cache SET thành công, DB rollback | Không ACK durable success; không trả dữ liệu chưa commit như đã thành công |
| DB commit thành công, Redis DEL timeout | DB vẫn là nguồn đúng; có cơ chế hạn chế và sửa stale cache |
| Crash sau commit trước Spring listener AFTER_COMMIT | Nếu không được mất invalidation, outbox/event durable giúp xử lý sau restart |
| Redis SET đã áp dụng, ACK mạng bị mất | Retry an toàn, không nhân đôi side effect |
| Redis primary lỗi trước replica bắt kịp | Phân tích write loss theo topology; dữ liệu nghiệp vụ không phụ thuộc cache copy |
| RDB/AOF chưa lưu, Redis restart | Có thể mất cache; hệ thống tái nạp theo giới hạn tải |
| Worker write-behind crash sau accepted nhưng trước DB commit | Khôi phục từ durable queue nếu đã hứa xử lý; không báo committed sai |
| Event revision 13 đến trước revision 12 | Không cho revision 12 ghi đè revision 13 nếu yêu cầu đơn điệu |
| Reader đọc revision cũ, writer commit + DEL, reader SET lại | TTL hoặc version/fencing bảo vệ đúng staleness budget |
| Instance Caffeine A đã evict, B chưa | B chỉ phục vụ bản cũ trong giới hạn hợp đồng hoặc có invalidation đa node |
| Client timeout sau DB commit và retry | Không thực hiện nghiệp vụ lần thứ hai nhờ idempotency tại nguồn |
| Đọc ngay sau commit từ replica đang lag | Hệ thống route đến nguồn bảo đảm read-your-writes khi yêu cầu |

Khi kiểm thử, thu thập dấu thời gian DB commit, cache ACK, outbox state, revision, response HTTP và điểm tiêm lỗi. Nếu chỉ nhìn mã 200/500 sẽ rất khó biết write đã được thực hiện đến đâu.

## 13. Đo hiệu quả và độ tin cậy của chiến lược ghi

| Nhóm | Chỉ số nên đo | Ý nghĩa |
| --- | --- | --- |
| Nguồn có thẩm quyền | DB commit success/failure, rollback, transaction latency, version conflict | Xác nhận nghiệp vụ thực sự được lưu |
| Cache write | SET/PUT/DEL success/error, timeout, p95/p99 write latency | Phân biệt cache ACK với DB commit |
| Đồng bộ sau commit | Outbox pending, tuổi event cũ nhất, retry, invalidation lag | Phát hiện sự kiện kẹt và độ trễ hội tụ |
| Độ mới | Revision gap, stale reads vượt ngưỡng, read-your-writes violations | Kiểm tra tính đúng đắn theo hợp đồng |
| Khôi phục | Redis failover outcome, cold-start miss burst, source QPS, thời gian phục hồi | Cache mất có gây sự cố dây chuyền không? |
| Hiệu quả | Hit rate, DB QPS, RAM, eviction, serialize/deserialize cost | Cache còn tiết kiệm chi phí không khi phải ghi/invalidate? |
| Write-behind | Queue lag, uncommitted writes, dead-letter, retry age | Không để ACK accepted che giấu thao tác chưa hoàn tất |

Tên metric phải thể hiện đúng tầng: chẳng hạn **source_commit_success**, **cache_write_success**, **invalidation_processed**, **outbox_pending**. Không dùng một metric chung “write_success” cho cả SET Redis và DB COMMIT. Tránh đưa toàn bộ cache key, token hoặc dữ liệu cá nhân vào nhãn metric vì dễ lộ dữ liệu và làm tăng cardinality.

### Ví dụ tính tải khi cache mất toàn bộ

Giả sử API xử lý 2.000 yêu cầu đọc/giây, hit rate 90% và mỗi cache miss gọi nguồn một lần. Bình thường đường này tạo khoảng **200 lần đọc nguồn/giây**. Nếu Redis restart làm mất mọi entry, nhiều lượt đọc có thể miss đồng thời và nguồn phải gánh gần **2.000 lần/giây** cho đến khi key được nạp lại.

Đây là **số minh họa**; tải thực tế còn phụ thuộc key nóng, coalescing, TTL và nguồn có cache riêng. Việc chấp nhận mất Redis cache vẫn đòi hỏi single-flight, warmup có chọn lọc, rate limit, timeout và giới hạn concurrency nhằm tránh cache stampede khi phục hồi.

## 14. Tình huống thực hành

### A. Redis trả OK nhưng đơn hàng biến mất

Ứng dụng ghi trạng thái đơn hàng vào Redis, trả HTTP 200, rồi worker dự kiến ghi DB. Worker crash trước commit và Redis cũng restart.

**Phân tích:** API đã dùng cache ACK thay cho durable business commit. Nếu hợp đồng yêu cầu đơn hàng tồn tại chắc chắn sau xác nhận, phải chỉ trả hoàn tất sau commit nguồn. Nếu cần ghi bất đồng bộ, dùng queue đủ bền, operation ID và phân biệt accepted/committed.

### B. DB commit nhưng màn hình vẫn hiện giá cũ

DB commit giá mới revision 8, Redis DEL lỗi và một instance Caffeine còn revision 7.

**Phân tích:** DB durability đạt nhưng cache freshness chưa đạt. Cần invalidation có retry/outbox, TTL, bảo vệ read-after-write và theo dõi revision. Không rollback DB chỉ vì cache lỗi nếu nghiệp vụ không quy định bù trừ.

### C. Bật AOF thì Redis đã là DB giao dịch?

Nhóm bật Redis AOF appendfsync always rồi tin rằng mọi SET OK có cùng bảo đảm với DB transaction, bỏ luôn kiểm soát ghi ở nguồn.

**Phân tích:** AOF thay đổi khả năng phục hồi bytes tại Redis, không tự bảo đảm consistency, transaction semantics, replication/failover, quyền, thứ tự concurrent writes hoặc backup. Chỉ sử dụng Redis như nguồn có thẩm quyền khi kiến trúc đã được đánh giá rõ và đáp ứng các mục tiêu đã định nghĩa.

### D. ACK bị mất nhưng dữ liệu đã commit

Client gửi lệnh tạo thanh toán. DB đã commit nhưng response bị mất; client tự động gửi lại.

**Phân tích:** Timeout tạo trạng thái không chắc chắn ở client. Cần idempotency key/operation ID được kiểm tra ở nguồn có độ bền tương ứng để truy xuất kết quả đã commit. Một cache marker ngắn hạn không đủ ngăn ghi trùng trong mọi trường hợp.

## 15. Checklist thiết kế đường ghi

- [ ] Đã xác định nguồn dữ liệu có thẩm quyền và dữ liệu nào được phép mất khi cache trống.
- [ ] Đã nói rõ API ACK nghĩa là **accepted**, **committed** hay chỉ **cache updated**.
- [ ] Không nhầm Caffeine put / Redis SET OK với DB commit hoặc persistence/replication.
- [ ] Đã chọn cache-aside, write-around, write-through hoặc write-behind theo yêu cầu độ bền.
- [ ] Đã xác định thứ tự thao tác, xử lý rollback, timeout, crash giữa hai bước và client retry.
- [ ] Có idempotency, revision/epoch và quy tắc chống ghi ngược khi sự kiện đến sai thứ tự.
- [ ] Có invalidation sau commit, TTL, eviction và xử lý cache nhiều tầng.
- [ ] Nếu dùng outbox/queue, đã định nghĩa durability, retry, backlog, dead-letter và trạng thái hoàn tất.
- [ ] Đã thử mất Redis, failover, cache cold start, read-after-write và stale-write race.
- [ ] Đã xác định RPO, RTO và giới hạn stale theo từng nghiệp vụ.
- [ ] Đã đo riêng DB commit, cache ACK, lỗi đồng bộ, độ mới, dung lượng và tải nguồn.

**Ghi nhớ:** **Cache ACK trả lời “cache đã xử lý yêu cầu ghi đến mức nào?”; durable commit trả lời “dữ liệu nghiệp vụ đã được lưu theo cam kết ra sao khi có sự cố?”**. Một giá trị ghi cache thành công vẫn có thể hết TTL, bị eviction, mất sau failover hoặc chưa hề commit tại DB. Hãy đặt mốc xác nhận nghiệp vụ tại đúng nguồn có thẩm quyền và xem đồng bộ cache là một luồng riêng phải quản lý, giám sát và khôi phục được.
