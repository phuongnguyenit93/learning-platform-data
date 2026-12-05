# Vì sao giao dịch ở nguồn không tự bao trùm cache ngoài

> **Module:** DATA_CACHING · **Chương:** Giao dịch
>
> Một lời gọi Java được đánh dấu `@Transactional` có thể cập nhật cơ sở dữ liệu và gọi Redis hoặc Caffeine trong cùng một method. Điều đó **không có nghĩa Redis/Caffeine tham gia cùng giao dịch DB**. Khi DB rollback, thao tác `SET`, `DEL` hoặc `cache.put(...)` đã hoàn tất ở một hệ thống khác thường không tự được hoàn tác. Khi DB commit, cache cũng không tự nhận thay đổi. Bài học giải thích ranh giới này để thiết kế cache giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới, TTL, eviction, invalidation và lỗi phân tán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt transaction ở **nguồn có thẩm quyền** với thao tác trên cache ngoài phạm vi transaction.
2. Nhận diện các khoảng lỗi khi ghi DB và Redis/Caffeine theo hai thứ tự khác nhau.
3. Giải thích vì sao `@Transactional`, `@CachePut`, `@CacheEvict`, Redis `MULTI/EXEC` và ACK từ Redis không tự tạo giao dịch nguyên tử xuyên hệ thống.
4. Thiết kế luồng cập nhật nguồn, invalidate cache **sau commit**, cũng như cơ chế khôi phục khi sự kiện không được gửi hoặc xử lý.
5. Phân tích race giữa reader nạp cache và writer commit, sự kiện đến sai thứ tự, nguồn đọc replica trễ và cache nhiều tầng.
6. Áp dụng Spring Cache, Redis và Caffeine, sau đó kiểm thử fault injection, đo staleness và tải nguồn.

## 2. Ranh giới transaction nằm ở đâu?

Một **transaction DB** là tập thao tác được hệ quản trị CSDL thực thi theo mô hình giao dịch, isolation và durability của nó. Ví dụ, một transaction PostgreSQL có thể cập nhật bảng `product` và chèn một hàng `audit_log`. Nếu cả hai thao tác cùng một transaction DB và DB rollback, cả hai đều bị hoàn tác theo hợp đồng giao dịch đó.

Trong khi ấy, Redis chạy qua kết nối mạng và có vòng đời riêng; Caffeine quản lý bộ nhớ trong JVM. Việc chúng được gọi **bên trong body của method @Transactional** chỉ nói về thứ tự lời gọi của ứng dụng, không đồng nghĩa có cùng transaction manager và cùng commit/rollback.

~~~mermaid
flowchart TB
    A["Spring service @Transactional"] --> B["Transaction manager của DB"]
    B --> C["DB: UPDATE product"]
    B --> D["DB: INSERT audit"]
    A --> E["Redis: SET / DEL"]
    A --> F["Caffeine: put / invalidate"]
    C <-->|"Cùng transaction DB"| D
    E -. "Không tự tham gia commit/rollback DB" .-> B
    F -. "Không tự tham gia commit/rollback DB" .-> B
~~~

| Thành phần | Quản lý trạng thái gì? | Điều một transaction DB **không tự thực hiện** |
| --- | --- | --- |
| DB primary | Bản ghi nguồn, ràng buộc, khóa, isolation, commit/rollback | Đồng bộ key Redis hoặc các cache JVM |
| Redis ngoài process | Key/value, TTL, eviction, lệnh Redis, replication/persistence theo cấu hình | Tham gia rollback transaction DB khi DB bị lỗi |
| Caffeine trong JVM | Object/entry, maximum size/weight, expiration, eviction | Hoàn tác `put` sau DB rollback hoặc cập nhật cache trên JVM khác |
| Spring Cache | Abstraction gọi `CacheManager`/provider | Biến hai hệ lưu trữ thành một transaction phân tán |
| HTTP/CDN cache | Bản sao theo hợp đồng HTTP | Tự hiểu DB commit hay sự kiện nội bộ của Spring |

**Điểm quan trọng:** “Tham gia cùng một method”, “cùng thread”, “cùng request”, “cùng JVM” hoặc “cùng tên transaction” **không phải** bằng chứng hai hệ thống có một commit nguyên tử.

### ACID không lan qua ranh giới mạng bằng một annotation

Một transaction DB thường có ý nghĩa atomicity đối với những thao tác mà DB transaction manager thật sự điều phối. Redis `MULTI/EXEC` có semantics riêng trong Redis; các lệnh bên trong có thể được thực thi liên tiếp không bị lệnh client khác chen vào, nhưng **không gắn với commit/rollback DB**. Redis Lua script cũng chỉ điều khiển tính nguyên tử của các thao tác trong phạm vi Redis phù hợp; không bao gồm Caffeine hoặc transaction SQL.

Một giải pháp *distributed transaction* thực sự đòi hỏi cơ chế điều phối và các thành phần tham gia hỗ trợ giao thức/khả năng cần thiết. **Không mặc định Redis CacheManager, Caffeine hay @Transactional của Spring tạo 2PC/XA**. Đối với cache là bản sao có thể tái tạo, sự phức tạp của giao dịch phân tán thường không đáng so với mô hình nguồn là chủ sở hữu dữ liệu và cache được sửa chữa bất đồng bộ.

## 3. Ba cam kết phải phân biệt

Có ba sự kiện khác nhau trong một thao tác “cập nhật sản phẩm”:

1. **Nguồn commit**: DB chấp nhận phiên bản mới của sản phẩm theo hợp đồng transaction.
2. **Cache được sửa**: Redis/Caffeine đã xóa hoặc nạp bản mới cho một số key.
3. **Mọi đường đọc hội tụ**: các API/instance trong phạm vi cam kết không còn trả bản cũ, kể cả L1, L2 và CDN nếu có.

Một hoạt động có thể hoàn tất bước 1 nhưng chưa đạt bước 2 hoặc 3. Ngược lại, bước 2 có thể xảy ra **trước khi bước 1 thành công**, khiến cache hiển thị dữ liệu chưa bao giờ commit.

| Mốc báo thành công | Được phép kết luận gì? | Điều còn phải xử lý |
| --- | --- | --- |
| Redis `SET` trả `OK` | Redis instance đã xử lý ghi theo hợp đồng lệnh | DB transaction có thể chưa commit; replica/persistence có chính sách riêng |
| Caffeine `put` hoàn tất | Cache local đã nhận entry | DB có thể rollback; instance khác không tự thay đổi |
| DB `COMMIT` thành công | Dữ liệu nguồn đã commit theo chính sách DB | Cần invalidation/refresh và xử lý những key cũ |
| Redis `DEL` trả ACK | Một key tại Redis được xóa theo lệnh | L1/CDN có thể còn bản cũ; reader khác có thể nạp lại snapshot cũ |
| Event invalidation đã được publish | Có lời gọi phát event thành công theo cơ chế đã dùng | Consumer có thể chưa xử lý; event trong RAM có thể mất khi crash |

### Ví dụ hai lời hứa của cùng một API

- `POST /products/982` trả “đã cập nhật thành công”: thông thường cần đợi DB commit hoặc nguồn có thẩm quyền đã xác nhận.
- `GET /products/982` ngay sau đó “phải thấy bản vừa cập nhật”: đây là **read-your-writes** và phải có cơ chế riêng (trả DTO vừa commit, đọc primary, version token hoặc phối hợp cache). Không được suy ra từ riêng việc commit DB.

## 4. Hai thứ tự dual-write và các khoảng lỗi

### 4.1. Ghi cache trước rồi ghi DB

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant C as Redis
    participant D as DB
    U->>S: Cập nhật giá
    S->>C: SET price = 120
    C-->>S: OK
    S->>D: UPDATE price=120; COMMIT
    D--xS: Rollback / transaction failed
    Note over C,D: Cache có giá 120, DB vẫn giá 100
~~~

Nếu một request khác đọc cache sau Redis `SET` nhưng trước commit, nó có thể nhìn thấy trạng thái **chưa được commit**. Nếu DB rollback, giá cache còn sai đến khi được xóa, hết TTL hoặc được cập nhật lại. Đây là lỗi cả về **độ mới lẫn tính đúng đắn**, không chỉ là hit rate.

Không sửa lỗi bằng cách cho TTL rất ngắn rồi chấp nhận khách hàng thấy trạng thái chưa từng tồn tại tại nguồn. Với những dữ liệu giao dịch quan trọng, **không công bố bản ghi chưa commit vào cache dùng chung**.

### 4.2. Ghi DB trước rồi ghi/xóa cache

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as DB
    participant C as Redis
    U->>S: Cập nhật giá
    S->>D: UPDATE; COMMIT
    D-->>S: Commit OK
    S->>C: DEL product:982
    C--xS: Timeout / process crash
    Note over D,C: DB đã có bản mới; cache có thể còn bản cũ
~~~

Thứ tự này tránh việc cố tình publish cache **trước** khi nguồn commit, nhưng tạo cửa sổ lỗi khác: DB commit rồi process crash trước invalidation, Redis timeout hoặc một instance Caffeine không nhận sự kiện. Người đọc qua cache có thể thấy revision cũ cho đến TTL hay cơ chế sửa chữa khác.

**Kết luận:** Hai lời gọi độc lập không trở thành atomic chỉ nhờ chọn thứ tự. Chọn **DB commit trước rồi invalidate/cache refresh** thường phù hợp khi DB là nguồn duy nhất và cache có thể tái tạo, nhưng vẫn phải quản lý lỗi sau commit.

### 4.3. Bảng failure window để rà thiết kế

| Thời điểm lỗi | DB | Cache | Kết quả có thể xảy ra |
| --- | --- | --- | --- |
| Trước mọi thao tác | Chưa thay đổi | Chưa thay đổi | Request thất bại sạch |
| Sau Redis SET nhưng trước DB commit | Chưa commit | Có value mới | Lộ trạng thái chưa commit; rollback không xóa tự động |
| Sau DB commit nhưng trước DEL | Có revision mới | Có thể còn revision cũ | Stale read cho request khác |
| Sau Redis DEL nhưng trước HTTP response | DB đã commit | Redis đã bị xóa | Client timeout không biết commit; retry có nguy cơ ghi trùng |
| Sau DEL nhưng reader cũ SET lại | DB có revision mới | Cache bị ghi lại revision cũ | Stale-write race, dù invalidation từng thành công |
| Sau invalidation Redis, L1 của node khác còn key | DB đúng | Redis mới/đã xóa; L1 cũ | Người dùng vẫn thấy bản cũ từ một số instance |

Các trường hợp này **cần kiểm thử có chủ đích**. Happy path “UPDATE thành công và DEL trả OK” chưa chứng minh kiến trúc an toàn trước crash/concurrency.

## 5. Transaction isolation không thể bảo vệ một cache ngoài

Giả sử DB dùng isolation `READ COMMITTED`. Trong transaction ghi:

~~~sql
BEGIN;
UPDATE product
SET price_minor = 12000, revision = revision + 1
WHERE tenant_id = 42 AND id = 982;
-- Thay đổi chưa COMMIT trong DB.
COMMIT;
~~~

DB có quy tắc cách các transaction khác nhìn thấy bản ghi chưa commit; trong khi đó, một `redis.opsForValue().set(...)` thực thi trước `COMMIT` có thể trả kết quả cho mọi reader Redis ngay lập tức. **Redis không áp dụng isolation level của DB này**.

Vấn đề vẫn tồn tại khi DB dùng isolation mạnh hơn. Isolation mạnh điều phối cạnh tranh **trong phạm vi transaction nguồn**, không làm một Redis GET phải chờ SQL commit.

Trường hợp ngược lại: read replica có thể chậm hơn primary ngay cả khi DB đã commit. Một loader đọc replica rồi ghi cache có thể đặt TTL mới cho snapshot đã cũ. Vì vậy không dùng thông điệp “cache đã đọc nguồn” để khẳng định dữ liệu vừa nạp nhất định là revision mới nhất.

### Không dùng cache để quyết định một thao tác giao dịch mạnh

Ví dụ checkout:

~~~text
GET stock từ Redis = 1
Khách A và khách B cùng thấy stock = 1
Cả hai quyết định mua
~~~

Điều kiện “chỉ còn một sản phẩm” phải được giải quyết **ở nguồn có thẩm quyền** bằng cập nhật nguyên tử/transaction/locking phù hợp. Nếu chỉ đọc `stock=1` từ Redis rồi dùng một lệnh DB ghi độc lập không kiểm tra điều kiện, có nguy cơ bán vượt tồn.

Một mẫu SQL khái niệm:

~~~sql
UPDATE stock
SET available = available - 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND available >= 1;
-- Chỉ tiếp tục ghi đơn nếu số hàng UPDATE và transaction hợp lệ.
~~~

Đây là pseudocode, cần áp dụng isolation, transaction, kiểm soát idempotency và điều kiện chi tiết theo DB/ứng dụng thực tế. Vai trò của cache là hỗ trợ giao diện hiển thị; **quyết định giữ hàng cuối cùng không được dựa trên bản cache**.

## 6. Redis MULTI, Lua và WAIT không mở rộng transaction SQL

Một số khả năng Redis rất hữu ích để thao tác cache an toàn, nhưng cần nắm rõ **phạm vi tính nguyên tử**:

| Cơ chế | Hữu ích cho | Không tạo ra |
| --- | --- | --- |
| Redis `MULTI/EXEC` | Gom chuỗi lệnh Redis được thực thi theo thứ tự và không bị client khác chen lệnh vào giữa trong phạm vi Redis | Transaction SQL + Redis; semantics rollback SQL; rollback toàn bộ khi một lệnh Redis lỗi |
| Redis Lua / Redis Functions | Kiểm tra điều kiện và sửa key trong thao tác nguyên tử phía Redis phù hợp với kiến trúc Redis | Điều phối commit với database hoặc Caffeine bên ngoài |
| Redis `SET ... NX` / `XX` | Ghi có điều kiện theo tồn tại key, có thể kèm TTL | Kiểm soát DB revision tự động hoặc transaction xuyên hệ thống |
| Redis `WAIT` | Đợi replica xác nhận tiến độ replication theo yêu cầu | Bảo đảm tuyệt đối không mất dữ liệu qua mọi sự cố hoặc DB đã commit |
| Redis `DEL` thành công | Key được xóa tại Redis instance đang xử lý | Chặn một reader chậm `SET` lại key sau đó; xóa L1 JVM khác |

**Lưu ý về `MULTI/EXEC`:** Tính nguyên tử theo nghĩa “không xen lệnh từ client khác” không đồng nghĩa hệ thống tự rollback tất cả ghi Redis nếu một lệnh thực thi báo lỗi; cần đọc semantics và thiết kế xử lý lỗi của Redis. Dù các lệnh Redis đều thành công, DB vẫn có thể rollback độc lập.

### Ví dụ về bản cập nhật có điều kiện trong Redis

Giả sử value cache chứa `revision` tăng đơn điệu. Một script Redis có thể chỉ chấp nhận ghi nếu revision mới không thấp hơn revision đang lưu. Tuy nhiên, nếu writer từng `DEL` key khi DB commit, cache **không còn revision mới để so sánh**. Do đó, so sánh với value hiện tại một cách đơn thuần **không chặn được** reader cũ nạp lại bản thấp hơn sau khi key đã bị xóa.

Trong những hệ thống có hợp đồng độ mới chặt, cần thêm cơ chế **revision fence hoặc epoch được lưu đáng tin và không mất khi xóa value**, hoặc truy vấn/current-version token tại nguồn. Đừng quảng bá một đoạn Lua CAS đơn giản như lời giải hoàn toàn cho mọi race DB–Redis.

## 7. Cạm bẫy khi đặt @Transactional cùng annotation cache

Trong Spring, các annotation dễ gây hiểu nhầm:

- `@Transactional` tạo/điều phối transaction theo `PlatformTransactionManager` được cấu hình (thường là DB transaction).
- `@Cacheable` truy vấn/ghi cache qua `CacheManager`.
- `@CachePut` khiến method được thực thi và kết quả được ghi vào cache theo cache advice.
- `@CacheEvict` xóa cache theo điều kiện advice; mặc định `beforeInvocation=false` có nghĩa thao tác xóa được dự kiến sau khi method hoàn tất thành công, **không có nghĩa chắc chắn sau DB commit**.

Ví dụ đáng nghi:

~~~java
@Transactional
@CachePut(cacheNames = "productCards", key = "#p0")
public ProductCard update(long productId, String title) {
    ProductCard result = repository.update(productId, title);
    // Method trả về; thứ tự cache advice / transaction advice
    // cần xem cấu hình, không tự suy ra đã COMMIT.
    return result;
}
~~~

Nếu cache advice ghi value trước khi transaction manager thực hiện commit và DB commit sau đó thất bại, cache đã có bản **chưa commit**. Cả khi cấu hình advice khác khiến cache được ghi sau commit, vẫn có rủi ro một bên thành công và bên kia lỗi. Thứ tự interceptor có thể khác theo cấu hình AOP/proxy và không cung cấp transaction phân tán.

Với `@CacheEvict(beforeInvocation=true)`, xóa cache trước khi method chạy làm tăng nguy cơ nạp lại bản cũ trong lúc transaction chưa commit. Với `beforeInvocation=false`, method thành công rồi advice thực thi cũng **không tự chứng minh** DB commit đã xảy ra trước eviction nếu đang có các interceptor bao quanh khác.

### Self-invocation là vấn đề khác của proxy

Khi dùng Spring proxy-based AOP, một method trong cùng bean gọi trực tiếp method khác của chính bean có annotation `@Transactional` hoặc `@Cacheable` thường **không đi qua proxy**, nên advice mong đợi có thể không chạy. Tách bean theo trách nhiệm hoặc thiết kế gọi qua proxy khi phù hợp; quan trọng là **kiểm thử transaction boundary thật**, không chỉ nhìn annotation trong mã.

**Không dựa trên “có annotation” để hứa độ mới.** Kiểm tra thời điểm DB commit, key invalidation, cơ chế retry, nguồn đọc và trạng thái của các instance cache.

## 8. Mẫu đơn giản: phát sự kiện sau khi nguồn commit

Với DB làm nguồn có thẩm quyền, một cách cải thiện so với đặt `@CacheEvict` ngay trên phương thức ghi là **chỉ yêu cầu invalidation sau commit**. Ví dụ Java/Spring (các kiểu repository và logic bảo mật là thành phần của ứng dụng):

~~~java
// ProductChanged.java
public record ProductChanged(
        long tenantId,
        long productId,
        long sourceRevision
) {}
~~~

~~~java
// ProductWriteService.java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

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
        // Ứng dụng kiểm tra quyền và tính hợp lệ trước khi cập nhật.
        long revision = repository.renameAndIncrementRevision(
                tenantId, productId, title);
        publisher.publishEvent(new ProductChanged(
                tenantId, productId, revision));
        return revision;
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productCards");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
~~~

Đây là **ví dụ minh họa**, không phải chương trình production đầy đủ. Để áp dụng:

1. Cấu hình transaction manager, `@EnableCaching`, `CacheManager`, repository và các import tương ứng; mỗi `public` type ở file Java thích hợp.
2. Đảm bảo event được phát khi **đang có transaction thật**. `@TransactionalEventListener` mặc định không xử lý như listener sau commit nếu không có transaction được quản lý phù hợp; không tự bật `fallbackExecution` nếu không hiểu ngữ nghĩa.
3. Dùng **cùng cache key builder** với code `@Cacheable`; ở đây giả định cả hai dùng `tenantId:productId` và các giá trị định dạng chặt. Nếu kết quả phân theo locale/quyền hoặc query, event cần biết tất cả biến thể liên quan.
4. Không cập nhật bản ghi nghiệp vụ quan trọng từ callback sau commit rồi giả định thao tác đó thuộc transaction vừa commit; transaction đã kết thúc.
5. Khi Caffeine chạy nhiều instance, `cache.evict` chỉ tác động cache được quản lý trong instance listener. Muốn đồng bộ toàn cụm phải có cơ chế sự kiện/invalidation riêng.

### AFTER_COMMIT giải quyết được gì và chưa giải quyết gì?

**Giải quyết:** tránh invalidation dựa trên một thay đổi sẽ rollback nếu event được gắn đúng transaction và listener chạy theo pha sau commit.

**Chưa giải quyết:** process crash **sau DB commit nhưng trước khi listener được gọi**, lỗi Redis khi `evict`, event không đến các JVM khác, cập nhật key nhiều biến thể, lỗi thứ tự event, hoặc reader chậm ghi lại bản cache cũ.

Application event trong process **không phải hàng đợi bền vững**. `AFTER_COMMIT` mô tả *thời điểm chạy*, không bảo đảm *đã được lưu và sẽ xử lý lại sau crash*. Với SLA độ mới nghiêm ngặt, cần cơ chế khôi phục phù hợp hơn.

## 9. Transactional outbox: lưu ý định invalidation cùng giao dịch nguồn

**Transactional outbox** ghi thay đổi nghiệp vụ và một bản ghi sự kiện vào **cùng transaction DB**, rồi có worker đọc các sự kiện đã commit để invalidate hoặc refresh cache.

~~~mermaid
flowchart LR
    A["BEGIN DB transaction"] --> B["UPDATE product"]
    B --> C["INSERT outbox event"]
    C --> D["COMMIT cả hai"]
    D --> E["Worker đọc outbox đã commit"]
    E --> F["Redis DEL / publish L1 invalidation"]
    F --> G["Đánh dấu event đã xử lý"]
    F -. "Lỗi: retry có kiểm soát" .-> E
~~~

Pseudocode SQL:

~~~sql
BEGIN;

UPDATE product
SET title = :title, revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id;

-- Chỉ INSERT outbox khi UPDATE thực sự thành công và hợp lệ.
INSERT INTO outbox_event (
    event_id, aggregate_type, aggregate_id, event_type, payload
) VALUES (
    :event_id, 'Product', :product_id, 'ProductChanged', :payload
);

COMMIT;
~~~

Ví dụ SQL giả định cột/bảng và cơ chế lấy revision, cần kiểm tra **số hàng UPDATE, optimistic lock, quyền, uniqueness, định dạng payload và transaction isolation**. Giá trị cốt lõi là **thay đổi nguồn và ý định đồng bộ cache cùng commit hoặc cùng rollback**.

### Tại sao outbox giải quyết khoảng crash?

Trong cách publish event trực tiếp:

~~~text
DB COMMIT ------ [process crash] ------ publish event
                   ↑
          Không còn bằng chứng để retry event
~~~

Với outbox:

~~~text
DB transaction: UPDATE + INSERT outbox → COMMIT
            [process crash]
worker khác/phiên sau tiếp tục đọc event chưa xử lý
~~~

Nếu worker chết sau khi đã `DEL` Redis nhưng trước khi đánh dấu event xong, sự kiện có thể được xử lý lại. **Invalidate cùng key là hành động thường có thể thiết kế idempotent**, nên retry có kiểm soát thường phù hợp. Tuy nhiên, nếu event làm **refresh** bằng snapshot cụ thể, event cũ đến muộn có thể ghi đè bản mới: phải kiểm soát `sourceRevision`/ordering.

### Những điều outbox cũng không tự bảo đảm

- Outbox **không tạo một commit nguyên tử giữa DB và Redis**; cache vẫn cập nhật trễ sau commit.
- Consumer phải xử lý event **at-least-once** hoặc delivery semantics thực tế: có thể lặp, có thể sai thứ tự và có thể bị kẹt.
- Cần unique event ID/idempotency, retry/backoff, dead-letter hoặc cơ chế xử lý sự kiện lỗi, cảnh báo `oldest_event_age`.
- Nếu thay đổi ảnh hưởng cả cache theo ID, locale, query và tenant, outbox event phải đủ thông tin để xác định phạm vi invalidation.
- Nếu yêu cầu **read-your-writes ngay sau commit**, DB commit + outbox chưa đủ. Phải trả DTO vừa commit, route read đúng nguồn, hoặc sử dụng cơ chế version/epoch có bảo đảm phù hợp.

Outbox làm **ý định cập nhật bản sao có thể khôi phục**, không làm bản sao luôn tức thời nhất quán.

## 10. Reader và writer đồng thời: DEL thành công vẫn có thể stale

Một lỗi quan trọng xảy ra ngay cả khi writer chỉ invalidation **sau commit**.

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis
    R->>C: GET key
    C-->>R: miss
    R->>D: SELECT product
    D-->>R: revision 7
    W->>D: UPDATE; COMMIT revision 8
    W->>C: DEL key
    C-->>W: OK
    R->>C: SET key = revision 7, TTL
    Note over C: Cache lại chứa bản cũ dù DEL đã ACK
~~~

Một lệnh DEL chỉ xóa trạng thái tại thời điểm nó chạy; nó không ngăn request khác SET sau đó. Đây là **stale-write race**. Transaction SQL của writer không bao trùm hành động load và SET của reader nên không sắp đặt thứ tự toàn bộ quá trình.

| Phương án | Cách làm | Giới hạn hoặc điều kiện |
| --- | --- | --- |
| **TTL ngắn và đo stale budget** | Chấp nhận bản cũ có thể quay lại nhưng chỉ dùng trong một khoảng đã cho phép | Phải kiểm tra nguồn nạp không liên tục trả bản cũ; không đủ cho quyền/checkout yêu cầu nhất quán chặt |
| **Revision trong key** | Khóa như `product:982:rev:8` tách value của revision mới | Reader cần biết *revision hiện hành* từ nguồn đáng tin; không được chỉ tiếp tục dùng rev 7 |
| **Revision fence/epoch** | Đánh dấu min revision được phép công bố, ngăn loader revision thấp ghi lại | Fencing phải được cập nhật và kiểm tra nguyên tử trong phạm vi cần thiết; không bị xóa cùng value |
| **Conditional cache write** | Chỉ cập nhật nếu revision ứng viên hợp lệ theo fence hoặc version mới nhất đã biết | So với value đang có **không đủ** nếu key vừa bị DEL và không còn revision để so |
| **Điều phối reader/writer** | Chọn lock/serialisation hoặc protocol phù hợp theo aggregate | Có deadlock, timeout, crash và chi phí phân tán; phải quy định xử lý failure |
| **Không dùng cache ở bước quyết định** | Đọc/ghi với giao dịch hoặc điều kiện nguyên tử tại nguồn | Tốn truy vấn hơn nhưng là cách đúng khi nghiệp vụ không cho dùng bản stale |

**Không hứa “sau commit không bao giờ đọc bản cũ” nếu chỉ có DB commit + Redis DEL.** Đó là một chính sách *best-effort invalidation* trừ khi có thêm cơ chế được chứng minh loại race, replication lag và các bản sao khác.

### Versioned key cần một mốc revision hiện hành

Ví dụ:

~~~text
product:tenant:42:id:982:rev:7   -> snapshot cũ
product:tenant:42:id:982:rev:8   -> snapshot mới
~~~

Việc tạo key chứa version tránh rev 7 ghi đè **cùng key** của rev 8. Tuy nhiên, một reader không biết có revision 8 vẫn có thể tiếp tục GET key rev 7 và trả dữ liệu cũ. Phải có metadata current revision đáng tin, chính sách giới hạn thời gian hoặc source read tương ứng với yêu cầu. Key theo version còn tạo thêm cardinality; cần TTL/cleanup để không tích lũy vô hạn.

## 11. Cache đa tầng khiến transaction boundary càng phân tán

Nhiều hệ thống có đường đọc:

~~~text
Client / CDN
     ↓
Service A: Caffeine L1
     ↓ khi L1 miss
Redis L2 (chia sẻ các instance)
     ↓ khi L2 miss
DB primary hoặc read replica
~~~

Ngay cả khi DB transaction và Redis invalidation đều thành công, **một instance Caffeine L1 có thể còn value cũ** và tiếp tục trả hit mà không hỏi Redis.

| Tầng | Cách giữ bản sao | Rủi ro sau DB commit |
| --- | --- | --- |
| Caffeine L1 | Object trong heap từng JVM | Evict/invalidate ở A không tự tác động B; hết TTL độc lập |
| Redis L2 | Key/value trên dịch vụ phân tán | DEL chỉ ảnh hưởng key liên quan tại Redis; replica đọc có thể lag theo cấu hình |
| DB read replica | Bản sao dữ liệu từ primary | Vừa nạp cache sau commit vẫn có thể lấy revision cũ |
| CDN/browser | Snapshot theo cơ chế HTTP cache | Purge ở ứng dụng không tự làm hết hạn bản lưu bên ngoài |

Nếu nghiệp vụ chấp nhận stale tối đa 60 giây, phải **định nghĩa phạm vi các đường đọc thuộc cam kết**, rồi thiết kế và đo độ trễ hội tụ toàn tuyến. Không thể suy “Redis DEL lúc t+2 giây” thành “mọi request mới kể từ t+2 giây”.

Đặc biệt, nếu L1 TTL 15 phút còn Redis TTL 1 phút, L1 vẫn có thể trả bản cũ trong khi L2 đã cập nhật. Chính sách TTL ở từng tầng phải có lý do, và nên ghi lại `sourceRevision`/mốc nạp trong DTO để điều tra.

### Invalidation theo phạm vi key

Một cập nhật giá sản phẩm có thể ảnh hưởng:

- Cache sản phẩm theo ID.
- Cache thẻ sản phẩm theo locale, tiền tệ, tenant.
- Cache kết quả tìm kiếm chứa sản phẩm đó.
- Cache kết quả tổng hợp/top-N hoặc các view liên quan.

Không đủ để xóa duy nhất `product:982` nếu các đường đọc còn có những bản sao dẫn xuất khác. Tuy nhiên quét/xóa hàng triệu key không kiểm soát có thể gây cache stampede. Cần cân nhắc key namespace/version, danh sách phụ thuộc, cache nhóm theo query và chính sách refresh, TTL để cân bằng độ mới với tải nguồn.

## 12. Lỗi sau commit, ACK không chắc chắn và idempotency

Một hoạt động DB đã commit vẫn có thể khiến client thấy lỗi:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as DB
    U->>S: POST /orders (idempotency key X)
    S->>D: Ghi đơn hàng
    D-->>S: COMMIT OK
    S--xU: Kết nối đứt trước HTTP response
    U->>S: Retry cùng key X
    S->>D: Tra kết quả đã commit theo key X
    D-->>S: Đơn hàng đã có
    S-->>U: Trả cùng kết quả, không tạo đơn thứ hai
~~~

**Timeout không đồng nghĩa transaction đã rollback.** Nếu retry không kiểm soát, client có thể tạo hai đơn, thu tiền hai lần hoặc ghi tăng counter hai lần. Idempotency nên được thực hiện ở **nguồn bền vững cùng thao tác nghiệp vụ**, ví dụ ràng buộc unique và lưu trạng thái operation, không chỉ dựa vào marker cache có TTL.

### Phân loại lỗi theo mốc

| Điều quan sát | Điều có thể khẳng định | Cách xử lý đề xuất |
| --- | --- | --- |
| DB trả rollback trước commit | Nguồn chưa chấp nhận thay đổi trong transaction đó | Trả lỗi phù hợp; tránh publish value chưa commit |
| DB commit ACK thành công | Nguồn có phiên bản mới | Tiếp tục hoặc phục hồi invalidation; trả kết quả theo hợp đồng |
| Kết nối tới DB mất lúc commit | Kết quả có thể **không chắc chắn** | Dùng operation ID/idempotency để tra cứu trước khi retry |
| Redis DEL timeout sau DB commit | Trạng thái cache chưa chắc chắn; DB vẫn đã commit | Đưa vào retry/outbox hoặc dựa TTL có giới hạn; không báo DB rollback |
| Redis SET timeout | Lệnh có thể đã thực thi nhưng ACK mất | Retry có điều kiện, revision/idempotency; không giả định lệnh chưa chạy |
| Consumer nhận cùng event nhiều lần | Delivery có thể lặp lại | Thiết kế handler idempotent; theo dõi trạng thái xử lý |

Không “giải quyết” mọi trường hợp bằng retry vô hạn. Retry làm tăng tải DB/Redis và có thể khiến chính hệ thống đang lỗi bị quá tải. Dùng timeout, exponential backoff, retry budget, DLQ/alert và kiểm soát concurrency theo chức năng.

### Transaction-aware cache wrapper có thay được outbox?

Một số integration/cache decorator có thể **hoãn một số thao tác cache đến sau successful commit** trong phạm vi transaction mà framework quản lý. Điều này hữu ích để giảm nguy cơ publish cache trước commit, nhưng không đồng nghĩa có cơ chế giao event bền vững. Nếu process chết sau commit nhưng trước khi thao tác cache được áp dụng, vẫn có khoảng lỗi. Chỉ dựa trên tên “transaction-aware” để cho rằng Redis tham gia transaction DB là sai.

Nếu độ mới là một cam kết nghiêm ngặt, cần đánh giá callback sau commit, transactional outbox và phương án đọc dựa revision theo các failure window thực tế; không có một wrapper nào tự chữa tất cả.

## 13. Chọn chiến lược ghi theo mô hình nguồn và ngân sách stale

| Mô hình | Luồng chính | Thích hợp khi | Cần xác minh |
| --- | --- | --- | --- |
| **Cache-aside + invalidate sau commit** | DB COMMIT → evict bản sao | DB là nguồn, cache có thể tái tạo, chấp nhận stale hữu hạn | Event lỗi, race, TTL, đa instance |
| **Cache-aside + outbox** | DB UPDATE + outbox cùng COMMIT → worker invalidate | Cần khôi phục ý định đồng bộ cache sau crash | Event trùng/sai thứ tự, lag, read-your-writes riêng |
| **Write-through** | Lớp ghi phối hợp cập nhật nguồn/cache theo thứ tự/hợp đồng | Muốn đồng bộ cả hai nơi trên đường ghi | Không nhầm đồng bộ lời gọi với atomic commit hai hệ thống |
| **Write-around** | Ghi nguồn, không nạp value mới ngay vào cache | Dữ liệu mới ghi ít được đọc lại | Xóa bản cũ; lần đọc sau có thể miss |
| **Write-behind/write-back** | Nhận ở cache/queue → cập nhật nguồn sau | Chấp nhận bất đồng bộ với queue bền vững và trạng thái rõ | ACK accepted khác committed; crash, idempotency, ordering |
| **Source-only ở điểm quyết định** | Transaction/conditional update tại nguồn | Quyền hoặc giao dịch cần trạng thái hiện hành | Bảo đảm concurrent writes, nguồn routing, isolation |

Không phải cứ tăng độ phức tạp là tăng chất lượng. Với cache nội dung công khai được phép cũ 2 phút, DB commit + invalidation best effort + TTL hữu hạn và giám sát có thể đủ. Với quyền truy cập bị thu hồi cần hiệu lực ngay hoặc quyết định thanh toán, **không dựa vào một bản cache chưa có bảo đảm phù hợp**.

### Các câu hỏi quyết định trước khi chọn

1. Nguồn dữ liệu có thẩm quyền là DB primary hay hệ thống khác?
2. Phản hồi “ghi thành công” có nghĩa là committed, accepted hay đã thấy trong cache?
3. Đường đọc nào phải read-your-writes, và mức stale tối đa sau commit là bao nhiêu?
4. Caffeine L1/Redis L2/CDN có bản sao ở đâu? Invalidation lan bằng cách nào?
5. Nếu process crash đúng sau DB commit, sự kiện cache có được khôi phục không?
6. Nếu reader đọc cũ trước commit rồi SET sau invalidation, có cơ chế ngăn stale write không?
7. Khi cache cold hoặc hàng loạt TTL expire, DB chịu được miss burst không?

## 14. Bộ kiểm thử giao dịch và cache nên có

Đối với lỗi phân tán, việc test lần lượt từng method thường bỏ sót lỗi xen kẽ. Hãy đặt barrier/latch để chủ động tạo thứ tự và mô phỏng các sự cố.

| Kịch bản | Bước chính | Điều cần chứng minh |
| --- | --- | --- |
| Rollback DB sau một lệnh SET | Thực thi cache SET rồi ép transaction rollback | Không bao giờ coi value chưa commit là dữ liệu nghiệp vụ thành công |
| DB commit, Redis không kết nối | Commit nguồn rồi tạo lỗi DEL | Dữ liệu nguồn đúng; có cơ chế hội tụ hoặc TTL trong ngân sách |
| Crash sau commit trước callback | Chấm dứt process giữa hai mốc | Nếu cần bảo đảm giao event, outbox được đọc lại sau restart |
| AFTER_COMMIT listener chạy nhưng Redis timeout | Tạo lỗi evict | Không nhầm commit DB thất bại; retry/alert phù hợp |
| Reader load bản 7, writer commit bản 8 rồi DEL, reader SET 7 | Dùng barrier ở SELECT/COMMIT/SET | Phát hiện và giới hạn stale-write race |
| Event revision 8 đến sau revision 9 | Đổi thứ tự tiêu thụ event | Handler refresh không ghi ngược revision |
| Event bị giao lại nhiều lần | Retry cùng event ID | Invalidation/idempotency đúng và không làm sai bản mới |
| L1 của một JVM không nhận event | Đọc xen kẽ nhiều instance | Cam kết độ mới bao trùm tất cả instance trong phạm vi |
| Read-after-write qua replica | Ghi primary rồi đọc replica trễ | Có route hoặc token đảm bảo người vừa ghi thấy bản hợp lệ |
| Client timeout sau DB commit | Retry cùng idempotency key | Không tạo đơn/giao dịch trùng |
| Cache mất toàn bộ và nguồn đang bận | Restart Redis/Caffeine trong môi trường kiểm soát | Giới hạn số loader, timeout, backoff và chống stampede |
| Cache key thiếu tenant | Truy cập hai tenant cùng ID | Không thể trả dữ liệu chéo scope |

Kiểm thử không nên gây sự cố chủ đích trên production hoặc dữ liệu khách hàng thật. Với yêu cầu nhất quán nghiêm ngặt, kết hợp **test xen kẽ có kiểm soát**, thử failure injection trên môi trường phù hợp và quan sát dài hạn.

## 15. Đo cả commit, đồng bộ cache và hậu quả của miss

Một dashboard chỉ hiển thị cache hit rate không thể chứng minh đường giao dịch có đúng hay không. Hệ thống cần theo dõi **mốc commit ở nguồn**, **trạng thái invalidation**, **bản cache đang được phục vụ** và **tải nguồn khi cache biến mất**.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| DB transaction | Commit success/failure, rollback, transaction p95/p99, version conflict | Phân biệt nguồn đã lưu hay chưa; không lấy Redis ACK thay thế |
| Cache write/invalidate | Redis SET/DEL errors, Caffeine removal cause, cache operation p95/p99 | Xác định lỗi ở bản sao, không đồng nhất với lỗi DB |
| Outbox/event | Pending count, oldest-event age, retry/dead-letter, processed count | Biết khi nào một commit chưa được lan truyền đến cache |
| Freshness | Commit-to-visible latency, revision gap, stale read vượt ngân sách | Chứng minh hợp đồng độ mới thực tế |
| Đọc sau ghi | Read-your-writes violation, request source-only và nguồn đọc | Phát hiện người vừa ghi vẫn thấy phiên bản cũ |
| Cấu trúc cache | Hit/miss, TTL expiry, capacity eviction, key cardinality, value size | Giải thích nguyên nhân cache miss và sức ép bộ nhớ |
| Bảo vệ nguồn | DB/API QPS, CPU, connection pool, timeout, concurrent loader/key | Phát hiện stampede sau invalidation, TTL hoặc cold start |
| Khả năng phục hồi | Outage cache, thời gian warmup, lỗi source khi failover | Đảm bảo cache mất không kéo theo sập nguồn |

### Đừng trộn các mốc trong một biểu đồ “write_success”

Ví dụ trong một phút:

~~~text
DB commits thành công:          10.000
Redis DEL thành công:            9.970
Redis DEL lỗi/không chắc chắn:      30
Outbox còn pending:                 20
Stale violations được quan sát:     4
~~~

Đây là số **minh họa**. Từ 30 lỗi Redis không được kết luận 30 giao dịch DB thất bại; từ 9.970 DEL ACK cũng không chứng minh tất cả reader đã thấy bản mới. Cần đo thời điểm commit, event xử lý, độ trễ hội tụ và revision quan sát để xác nhận cam kết nghiệp vụ.

**Không đưa toàn bộ cache key, tenant ID, số tài khoản, token hay dữ liệu cá nhân vào nhãn metric.** Điều đó vừa làm cardinality tăng không kiểm soát vừa có nguy cơ lộ dữ liệu. Phân nhóm theo cache name, nguyên nhân, endpoint, phiên bản ứng dụng và số lượng hữu hạn.

### Một ngân sách độ mới minh họa

Giả sử hợp đồng của API catalog cho phép trả bản cũ tối đa **60 giây sau DB commit**. Bạn có thể đặt:

- TTL/hard expiry nhằm giới hạn thời gian một value được dùng.
- Outbox backlog alarm khi event chưa xử lý vượt một ngưỡng nhỏ hơn ngân sách.
- Kiểm tra revision trên mẫu request/synthetic probe từ nhiều instance.
- Guardrail p95/p99 và DB QPS khi policy thay đổi làm tăng miss.

Một dashboard ghi “99% event được xử lý trong 5 giây” **không chứng minh hard bound 60 giây** nếu 1% event còn lại có thể mắc kẹt không giới hạn. Tùy yêu cầu, hợp đồng phải ghi rõ là mức tuyệt đối hay SLO theo tỷ lệ; cơ chế retry và TTL/fencing cần đáp ứng chính xác hợp đồng đã chọn.

## 16. Tình huống vận dụng

### Tình huống A — @Transactional và @CachePut cùng method

Nhóm viết method có `@Transactional` và `@CachePut`, tin rằng nếu DB rollback thì Redis tự rollback. Trong tải thử, một cache hit đôi lúc trả revision chưa có tại DB.

**Phân tích:** Cache advice và DB transaction manager có phạm vi khác nhau. Kiểm tra thứ tự interceptor thực tế, tránh publish giá trị trước commit, ưu tiên nguồn là chủ sở hữu dữ liệu và invalidation sau commit theo ràng buộc độ mới. Nếu cần khôi phục intent sau crash, dùng outbox thay vì tin rằng một callback trong process là bền vững.

### Tình huống B — DB commit nhưng Redis DEL timeout

Quản trị viên cập nhật tiêu đề sản phẩm, DB đã commit revision 23, nhưng Redis `DEL` trả timeout. Người dùng vẫn có thể nhận revision 22 trong vài chục giây.

**Phân tích:** Transaction nguồn đã commit; cache chưa hội tụ. Không gọi DB rollback chỉ vì DEL lỗi. Cần phân biệt client phản hồi theo hợp đồng nghiệp vụ, đo stale budget, retry invalidation/outbox và đường read-your-writes cho người vừa sửa. Kiểm tra cả cache Caffeine của các JVM khác.

### Tình huống C — Listener AFTER_COMMIT nhưng không có invalidation

Sau deploy, một số request cập nhật gọi method `@Transactional` qua self-invocation trong cùng bean. Event `ProductChanged` vẫn được publish nhưng listener `AFTER_COMMIT` không chạy như kỳ vọng vì không có transaction proxy phù hợp ở đường gọi đó.

**Phân tích:** Xem lại ranh giới proxy, transaction thật và cách listener được đăng ký. Không sửa bằng cách bật `fallbackExecution` mà chưa hiểu lỗi, vì listener chạy ngoài transaction không có cùng ngữ nghĩa sau commit. Thêm test xác minh rollback không phát invalidation và commit có đường đồng bộ phù hợp.

### Tình huống D — Outbox phát lại một event cũ

Worker xử lý `ProductChanged(rev=30)` rồi crash trước khi đánh dấu đã hoàn tất. Sau restart, nó phát lại event; đồng thời một event rev=31 đã được xử lý.

**Phân tích:** Nếu event chỉ yêu cầu invalidate key thì xử lý lặp có thể an toàn về dữ liệu nhưng gây miss thừa. Nếu event chứa snapshot và handler `SET` rev=30, nó có thể ghi đè rev=31. Cần idempotency, revision/ordering guard và source-of-truth policy; không suy “outbox durable” đồng nghĩa “consumer luôn đúng thứ tự”.

### Tình huống E — Redis MULTI/EXEC cho cập nhật đơn hàng

Một nhóm bọc các lệnh Redis `SET` trong `MULTI/EXEC` rồi gọi `UPDATE order` tại SQL trước đó. Họ mô tả toàn bộ hai nơi là “một giao dịch”.

**Phân tích:** Redis transaction chỉ điều phối các lệnh trong Redis; SQL có transaction manager riêng. Crash giữa SQL và Redis vẫn có thể khiến hai trạng thái lệch. Phải xác định nguồn có thẩm quyền, mốc ACK và cơ chế sửa cache thay vì dựa trên từ “transaction” được dùng ở hai hệ thống.

### Tình huống F — DB đã đúng nhưng checkout dùng stock cache

Hai khách hàng cùng đọc `available=1` từ Redis, sau đó mỗi request tạo một đơn hàng không kiểm tra cập nhật tồn kho nguyên tử.

**Phân tích:** Đây là lỗi kiểm soát điều kiện nghiệp vụ. Cache có thể phục vụ số lượng hiển thị, nhưng bước giữ hàng phải dùng thao tác có điều kiện và transaction tại nguồn. Giảm TTL từ 30 giây xuống 1 giây không loại trừ race giữa hai lượt mua.

## 17. Checklist trước khi ghép transaction nguồn với cache

- [ ] Đã chỉ rõ **nguồn dữ liệu có thẩm quyền**, transaction manager và mốc commit.
- [ ] Không coi cùng method, `@Transactional`, Spring Cache advice hoặc Redis `MULTI` là distributed transaction DB–cache.
- [ ] Không publish cache value chưa commit vào đường đọc dùng chung nếu nghiệp vụ không cho phép.
- [ ] Đã lựa chọn thứ tự DB commit/invalidate và xử lý trường hợp mỗi bên lỗi độc lập.
- [ ] Đã phân biệt ACK cache, DB commit, outbox accepted và HTTP response của client.
- [ ] Có cơ chế khôi phục ý định invalidation sau crash nếu freshness SLO yêu cầu; event trong RAM không được coi là durable.
- [ ] Đã kiểm tra proxy/self-invocation, `@TransactionalEventListener(AFTER_COMMIT)` và thứ tự advice nếu dùng Spring.
- [ ] Đã bảo vệ event trùng, event đảo thứ tự và reader ghi lại snapshot cũ sau DEL.
- [ ] Có key theo tenant/ngữ cảnh, cache value revision và phạm vi invalidation đủ các biến thể.
- [ ] Với Caffeine/Redis L1/L2/CDN, đã định nghĩa hội tụ tại từng tầng và nguồn đọc primary/replica.
- [ ] Checkout, số dư, giữ tồn kho và quyền truy cập quan trọng kiểm tra điều kiện tại nguồn phù hợp, không quyết định từ cache.
- [ ] Có idempotency khi DB commit nhưng client mất ACK hoặc retry.
- [ ] TTL/eviction được dùng để kiểm soát tuổi và dung lượng, không để che giấu lỗi nhất quán; có chống stampede khi nhiều key bị xóa.
- [ ] Đã đo DB commit, cache errors, outbox lag, stale reads, p95/p99 và tải nguồn khi cache mất.
- [ ] Đã thử rollback, crash đúng sau commit, mất event, redis timeout, stale-write race, multi-instance và cold start.

**Ghi nhớ:** **Transaction nguồn bảo vệ những thao tác nằm trong phạm vi transaction manager của nguồn; cache bên ngoài có trạng thái và vòng đời riêng.** DB commit không tự invalidation cache, cache ACK không chứng minh DB commit, và một callback sau commit không mặc nhiên có thể khôi phục sau crash. Thiết kế đúng bắt đầu từ nguồn có thẩm quyền, xác định hợp đồng độ mới và mốc ACK, rồi bổ sung invalidation/outbox, version/fencing, TTL và đo lường để các bản sao hội tụ an toàn.
