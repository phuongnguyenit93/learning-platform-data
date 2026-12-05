# Kiểm tra hành vi cache theo mức cô lập của nguồn dữ liệu

> **Học phần:** DATA_CACHING · **Chương:** Giao dịch

Khi xây dựng cache-aside, một request thường đi qua **cache trước** rồi mới đọc database. Trong khi đó, mức cô lập giao dịch (*transaction isolation level*) của database quyết định một transaction được nhìn thấy các thay đổi đồng thời như thế nào. Nếu đường đọc cache bỏ qua database, hoặc một transaction dài lấy snapshot cũ rồi đưa kết quả vào Redis, **mức cô lập của database không còn tự bảo vệ được những gì người dùng nhìn thấy từ cache**.

Ví dụ: PostgreSQL đang dùng `REPEATABLE READ`, một transaction đọc snapshot giá 1.200.000 VND; transaction khác đã commit giá 1.100.000 VND và evict cache. Transaction cũ hoàn tất chậm, nạp lại giá 1.200.000 vào Redis với TTL mới. Một request mới có thể hit giá cũ dù nó **không** nằm trong transaction snapshot cũ. Đây là một lỗi ở ranh giới **DB transaction ↔ shared cache**, không nhất thiết là lỗi của isolation level.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ/tải nguồn bằng cache key, TTL, eviction, invalidation và cache phân tán, đồng thời vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này hướng dẫn cách kiểm tra các ranh giới đó với Spring Cache, Caffeine, Redis và nguồn quan hệ như PostgreSQL, cùng một bộ thử nghiệm đồng thời có thể lặp lại.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **dirty read**, **non-repeatable read**, **phantom**, **lost update** và **write skew**; hiểu bảo đảm của isolation level theo sản phẩm DB.
2. Giải thích tại sao `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` không đồng nghĩa với “cache luôn mới”.
3. Xác định lúc nào cache hit, cache put, evict và refresh có thể xảy ra **trước, trong hoặc sau transaction**.
4. Thiết kế đường đọc/ghi không làm rò dữ liệu chưa commit, không nạp snapshot lỗi thời thành entry mới, và không làm mất invalidation.
5. Dùng version/generation, kiểm tra nguồn, outbox hoặc transaction-aware cache theo đúng phạm vi bảo đảm.
6. Viết phép thử hai transaction thật với barrier để quan sát hành vi DB và cache riêng biệt.
7. Đọc metric về stale, version lag, DB QPS và cache hit để đánh giá độ đúng cùng hiệu năng.

## 2. Hai ranh giới nhất quán cần tách riêng

**Ranh giới A — Trong database:** một transaction được nhìn thấy bản ghi nào, khóa hàng ra sao, có bị abort vì xung đột hay không.

**Ranh giới B — Giữa database và cache:** một lệnh `GET/SET/DEL` trên Redis hoặc Caffeine xảy ra lúc nào so với `BEGIN`, `COMMIT`, `ROLLBACK` và snapshot của DB.

~~~mermaid
flowchart LR
    A["Client / Request"] --> C["Caffeine L1 hoặc Redis L2"]
    C -->|"Hit"| R["Trả kết quả"]
    C -->|"Miss"| S["Spring service / transaction"]
    S --> D["PostgreSQL / nguồn chuẩn"]
    D --> S
    S -->|"Cache put"| C
    W["Writer transaction"] --> D
    W -->|"Commit rồi invalidate"| C
~~~

Transaction isolation **không kéo Redis vào cùng một DB transaction**. Redis `GET` có thể thấy value được ghi bởi một request khác ở thời điểm không tương ứng với snapshot của transaction đang gọi. Ngược lại, database có thể cho một transaction đọc snapshot cũ hợp lệ theo isolation level, nhưng lưu snapshot đó vào cache chia sẻ là một quyết định **bổ sung** cần kiểm soát.

### 2.1. Phân biệt tính nhất quán và tính mới

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Isolation** | Hai transaction đồng thời quan sát/ảnh hưởng nhau thế nào? | Trong RR, một transaction lặp lại query theo snapshot có thể thấy cùng dữ liệu |
| **Atomicity** | Nếu transaction rollback, mọi ghi DB của nó có bị hoàn tác không? | Cập nhật giá và tồn kho ở DB cùng rollback |
| **Cache visibility** | Khi nào một value ghi vào cache được request khác nhìn thấy? | Redis SET được đọc ngay dù DB transaction chưa commit |
| **Freshness** | Result còn phản ánh trạng thái đã commit mới nhất theo yêu cầu không? | Giá v41 trong cache khi nguồn đã commit v42 |
| **Durability** | Thao tác đã ACK có được giữ qua sự cố? | DB COMMIT hoặc log/outbox bền vững, không chỉ Caffeine put |
| **Authorization** | Người gọi hiện tại còn được xem value không? | Quyền vừa bị thu hồi dù cache còn TTL |

Một transaction có isolation mạnh vẫn có thể dùng value **stale** từ cache. Một cache mới nhất cũng chưa chắc phù hợp với snapshot mà transaction cần đọc nhiều lần một cách nhất quán.

## 3. Tóm tắt các hiện tượng đọc và ghi đồng thời

### 3.1. Dirty read

Transaction T1 sửa một hàng thành B nhưng chưa commit; T2 đọc được B. Nếu T1 rollback, T2 đã thấy giá trị chưa từng được commit. Nhiều DB production chặn dirty read ở `READ COMMITTED` trở lên; PostgreSQL còn xử lý mức `READ UNCOMMITTED` như `READ COMMITTED`. Không áp dụng kết luận của một DB cho mọi engine.

### 3.2. Non-repeatable read

T1 đọc giá A; T2 commit giá B; T1 đọc lại cùng hàng và thấy B. Đây có thể là hành vi hợp lệ trong `READ COMMITTED` nếu hai lần SELECT lấy snapshot theo từng statement.

### 3.3. Phantom read

T1 query `WHERE category_id=42` có 20 hàng; T2 thêm một hàng thỏa điều kiện rồi commit; T1 query lại và thấy 21 hàng. Đây là hiện tượng **tập hàng phù hợp thay đổi**. Mức `REPEATABLE READ` theo tiêu chuẩn SQL có thể có phantom, nhưng triển khai MVCC của PostgreSQL `REPEATABLE READ` dùng snapshot transaction và ngăn phantom theo định nghĩa quan sát thông thường. Với MySQL/InnoDB, consistent read và locking read có ngữ nghĩa khác nhau; phải kiểm chứng cấu hình thực tế.

### 3.4. Lost update và write skew

- **Lost update:** hai giao dịch dựa trên giá trị cũ rồi ghi đè nhau, một cập nhật bị mất. Tùy DB/isolation và câu SQL, giao dịch có thể block, fail hoặc ghi đè; không coi `READ COMMITTED` tự ngăn mọi pattern read-modify-write.
- **Write skew:** hai giao dịch đọc một tập điều kiện chung, rồi cập nhật **hai hàng khác nhau** theo kết quả đó, làm vi phạm một bất biến xuyên hàng. `REPEATABLE READ` kiểu snapshot isolation có thể cho phép tình huống này; `SERIALIZABLE` phù hợp của DB nhằm bảo vệ bằng ràng buộc tương đương một lịch tuần tự, có thể abort một giao dịch.

**Quan trọng cho cache:** cache hit trước khi kiểm tra bất biến hoặc version ở DB có thể làm quyết định nghiệp vụ dựa trên dữ liệu quá cũ, kể cả khi phần ghi sau đó chạy trong transaction `SERIALIZABLE`. Cần đặt kiểm tra quyết định tại nguồn/transaction phù hợp.

## 4. Các mức cô lập và những gì chúng không bảo đảm cho cache

| Mức cô lập | Hành vi DB tổng quát | Điểm cần quan sát với cache |
| --- | --- | --- |
| **READ UNCOMMITTED** | Có thể cho phép dirty read tùy DB; PostgreSQL thực thi như READ COMMITTED | Không đọc dữ liệu chưa commit để điền shared cache |
| **READ COMMITTED** | Mỗi statement thường đọc dữ liệu đã commit; query lặp có thể thấy commit mới | Hai lần load DB trong một transaction có thể khác nhau; cache hit còn có đường riêng |
| **REPEATABLE READ** | Đọc nhất quán theo snapshot trong nhiều hệ MVCC; chi tiết phantom/locking phụ thuộc DB | Snapshot cũ đúng với transaction nhưng không đương nhiên đúng cho shared cache sau commit khác |
| **SERIALIZABLE** | DB đảm bảo lịch giao dịch có kết quả tương đương một thứ tự tuần tự, có thể cần retry khi conflict | Redis/Caffeine không tự là thành viên của lịch serializable của DB; cache có thể phá giả định |

### 4.1. Ghi rõ database và phiên bản

Mỗi khi kiểm thử hãy ghi **DB engine, phiên bản, isolation thực thi, transaction begin/snapshot time và SQL dùng để đọc**. Bảng trên chỉ mô tả định hướng. PostgreSQL `REPEATABLE READ` khác một số cách diễn giải chuẩn SQL về phantom. MySQL/InnoDB có khác biệt giữa consistent/nonlocking reads và locking reads như `SELECT ... FOR UPDATE`. Không copy kỳ vọng test giữa engine khi chưa kiểm tra hành vi cụ thể.

### 4.2. Isolation không đồng nghĩa read-your-writes qua cache

Trong một DB transaction, đọc lại hàng mình vừa ghi thường thấy thay đổi của chính transaction. Nhưng code:

~~~text
BEGIN
  UPDATE product SET price = 1100000 WHERE id = 735;
  GET cache["product:735"] -> price = 1200000;
  ...
COMMIT
~~~

có thể vẫn đọc giá cũ từ Redis, vì cache không thấy uncommitted write của transaction. Nếu workflow cần **read-your-writes** bên trong transaction, phải bypass cache hoặc có cơ chế overlay transaction-local tương thích. Không mặc định `@Transactional` khiến `@Cacheable` lấy giá trị mới của cùng transaction.

## 5. Timeline kiểm thử READ COMMITTED

Giả sử PostgreSQL, sản phẩm 735 ban đầu có giá `1.200.000`; cả hai giao dịch dùng hai connection riêng.

~~~text
T1 (READ COMMITTED)                   T2 (READ COMMITTED)
----------------------------------     --------------------------------
BEGIN;
SELECT price WHERE id=735 -> 1200000
                                       BEGIN;
                                       UPDATE price=1100000 WHERE id=735;
                                       COMMIT;
SELECT price WHERE id=735 -> 1100000
COMMIT;
~~~

Trong PostgreSQL `READ COMMITTED`, mỗi statement SELECT dùng snapshot phù hợp thời điểm statement, nên T1 có thể thấy B ở lần query thứ hai. Nhưng nếu T1 dùng:

~~~text
SELECT through @Cacheable -> cache hit price=1200000
... T2 commit price=1100000 ...
SELECT through @Cacheable -> cache hit price=1200000
~~~

thì cả hai lần đọc có thể thấy A chỉ vì **cache giữ A**, không phải vì DB đang áp dụng `REPEATABLE READ`.

### 5.1. Điều cần xác nhận bằng test

1. Query trực tiếp DB qua hai connection để hiểu hành vi cô lập **khi không có cache**.
2. Query qua đường API/cache và đo source query count.
3. Sau khi T2 commit và invalidation hoàn tất, request mới phải hành xử theo hợp đồng freshness.
4. Nếu ứng dụng dùng datasource routing, xác minh SELECT chạy đúng primary/replica; tránh nhầm replica lag với isolation.
5. Không kết luận transaction isolation từ việc “hai lần GET API cùng giá trị”.

## 6. Timeline kiểm thử REPEATABLE READ

Với PostgreSQL, T1 tạo snapshot khi thực hiện query phù hợp (không đơn giản mặc định ngay lúc BEGIN); T2 commit sau đó:

~~~text
T1 (REPEATABLE READ)                   T2
-----------------------------------    -------------------------------
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT price WHERE id=735 -> A
                                       BEGIN;
                                       UPDATE product -> B;
                                       COMMIT;
SELECT price WHERE id=735 -> A
COMMIT;

Transaction mới sau đó đọc primary -> B
~~~

Đây là hành vi hợp lệ: T1 có snapshot nhất quán trước T2. Nhưng một cache loader nằm trong T1 **không nên vô điều kiện xuất bản snapshot A thành bản đại diện mới cho toàn hệ thống** sau khi T2 đã commit.

### 6.1. Race: snapshot cũ được ghi vào cache sau invalidation

~~~mermaid
sequenceDiagram
    participant R as Reader T1 (RR)
    participant DB as Primary DB
    participant W as Writer T2
    participant C as Redis cache
    R->>DB: SELECT A trong snapshot T1
    W->>DB: UPDATE A thành B, COMMIT
    W->>C: DEL product:735
    R->>C: SET product:735 = A, TTL 300s
    C-->>R: Ghi thành công
    Note over C: Request khác có thể hit A dù nguồn đã commit B
~~~

**Thứ tự commit/evict đúng không đủ** nếu loader không được kiểm tra. Chọn một hoặc kết hợp:

- Không publish kết quả đọc từ transaction snapshot cũ vào shared cache nếu freshness cần mạnh.
- Chỉ cho loader ghi vào key thuộc **generation** mà nó bắt đầu; reader mới lấy generation hiện hành.
- Đặt `sourceVersion` vào value, thực hiện conditional put/fencing nguyên tử và kiểm tra minVersion của nguồn khi cần.
- Đọc từ primary ở một transaction mới hoặc sau mốc commit cần thấy, rồi mới publish cache.
- Đối với workflow nhạy cảm, bypass shared cache và đọc nguồn có isolation/locking phù hợp.

**Giới hạn:** CAS so `sourceVersion` chỉ ngăn A ghi đè **B đang nằm trong cache**; nếu cache đang trống, A vẫn có thể được ghi nếu không có yêu cầu minVersion/generation. Một thiết kế chặt phải bảo vệ cả trường hợp **key trống sau evict**.

## 7. SERIALIZABLE không bao phủ thao tác cache ngoài DB

`SERIALIZABLE` là mức cô lập mạnh cho **các transaction database** theo bảo đảm của engine. Trong PostgreSQL, cơ chế Serializable Snapshot Isolation có thể phát hiện nguy cơ serialization anomaly và abort transaction; ứng dụng phải retry **toàn bộ transaction** khi nhận serialization failure phù hợp.

Nhưng nếu T1 lấy giá trị từ Redis, DB không thấy phép đọc Redis đó trong đồ thị phụ thuộc transaction. Ví dụ:

~~~text
Cache: availableSeats = 1 (cũ)
T1: đọc Redis thấy 1, quyết định bán vé
T2: đọc Redis thấy 1, quyết định bán vé
T1/T2: cùng vào các DB transaction SERIALIZABLE
~~~

Nếu DB chỉ ghi một kết quả mà **không kiểm tra tồn kho/bất biến ở nguồn**, isolation mạnh không tự sửa quyết định sai đã dựa trên cache. Đúng hơn là bảo vệ điều kiện tại DB:

~~~sql
UPDATE seat_inventory
SET available = available - 1
WHERE event_id = :eventId
  AND available >= 1;
~~~

Kiểm tra số hàng bị cập nhật trong transaction và đặt thêm ràng buộc phù hợp. Câu lệnh nguyên tử này là ví dụ cho bảo vệ tồn kho tại nguồn; khi cần nhiều hàng hoặc lịch đặt chỗ phức tạp, phải thiết kế transaction/bất biến tương ứng.

### 7.1. Có thể có serialization retry

Một transaction `SERIALIZABLE` bị abort không được khiến cache nhận value phản ánh thay đổi chưa commit. Mỗi lần retry phải dùng state/connection/transaction mới và không phát side effect bên ngoài DB trước khi commit mà không có cơ chế idempotency. Đặc biệt:

- Không ghi cache như thể đã thành công khi DB cuối cùng rollback.
- Không gửi thông báo/thu tiền hai lần qua các attempt retry.
- Nếu phát event, dùng transactional outbox hoặc ID thao tác cố định để tránh hiệu ứng trùng.
- Đo tần suất serialization failures và ảnh hưởng tới p95/p99.

Không mặc định transaction `SERIALIZABLE` **không thể abort**. Cơ chế phát hiện xung đột là một phần của bảo đảm, cần xử lý retry có giới hạn.

## 8. Cache hit có thể phá tính nhất quán của một snapshot nghiệp vụ

Giả sử T1 cần tính tổng số tiền giỏ hàng từ hai dòng A/B trong **cùng snapshot**. Nếu từng dòng được lấy từ cache entry nạp ở hai thời điểm khác nhau:

~~~text
Cached item A: version 10
Cached item B: version 12
Source snapshot mong muốn: tất cả dữ liệu tại commit position P12
~~~

Thay vì đọc từ DB snapshot tương ứng, T1 đang ghép nhiều giá trị không chắc cùng một điểm thời gian. Mặc dù **mỗi value riêng lẻ** từng đúng, tổng hợp có thể sai.

### 8.1. Không dùng nhiều object version rời rạc để chứng minh tính nhất quán tập hợp

| Đường đọc | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| Một object theo ID | Version riêng có thể đủ cho yêu cầu của object | Cache envelope `sourceVersion`, minVersion |
| Một query nhiều hàng | Membership/count có thể thuộc các snapshot khác nhau | Snapshot/generation của query, đọc lại nguồn nếu cần |
| Một giao dịch cần invariant xuyên hàng | Ghép cache entries khác thời điểm dễ sai | Đọc/kiểm tra trong transaction nguồn đủ cô lập |
| Cache kết quả tính toán nhiều bảng | Nguồn phụ thuộc có version riêng | Dependency watermark hoặc invalidation theo nhóm |
| Quyền truy cập + dữ liệu tài nguyên | Quyền có thể đổi độc lập với value | Authorization tại điểm đủ tin cậy, tránh cache quyết định nhạy cảm |

Nếu yêu cầu “một snapshot nhất quán” mang ý nghĩa nghiệp vụ mạnh, không có cấu hình TTL nào tự làm nhiều cache entry trở thành một DB snapshot.

## 9. Ghi cache bên trong transaction: rủi ro lộ dữ liệu chưa commit

Một anti-pattern điển hình:

~~~text
T1 BEGIN
T1 UPDATE product price=B
T1 cache.put("product:735", B)
T2 cache.get("product:735") -> B
T1 ROLLBACK
Primary DB vẫn là A, cache vẫn B
~~~

Đây là **rò rỉ trạng thái chưa commit qua cache**. Cho dù DB cấm dirty read ở `READ COMMITTED` trở lên, T2 đã đọc B từ Redis/Caffeine. Cache write không tự rollback cùng transaction nguồn.

### 9.1. Ghi nguồn trước, invalidation sau commit

Một mẫu thông dụng cho cache-aside:

~~~text
BEGIN DB transaction
  UPDATE product ...
  [ghi outbox event nếu cần phân phối tin cậy]
COMMIT
  -> invalidate key và các dependency
Request đọc tiếp -> cache miss -> nạp từ nguồn phù hợp
~~~

Nếu transaction rollback, không invalidate như một mutation đã commit. Cách này giảm nguy cơ publish trạng thái chưa commit, nhưng vẫn cần bảo vệ **stale fill after invalidation** và sự kiện bị mất.

### 9.2. Spring @Transactional và @CachePut không tự nguyên tử

Ví dụ sau **chỉ minh họa anti-pattern** nếu không có cơ chế phối hợp transaction/cache:

~~~java
@Transactional
@CachePut(cacheNames = "productPublicV3", key = "#id")
public ProductView changePrice(long id, long newPrice) {
    Product p = repository.findById(id).orElseThrow();
    p.setPriceMinor(newPrice);
    return ProductView.from(p);
}
~~~

Điểm khó: Spring sử dụng nhiều interceptor/proxy. Thời điểm `@CachePut` thực sự cập nhật provider so với commit/rollback **phụ thuộc cấu hình ordering, cache manager và cách gọi phương thức**. Không suy rằng hai annotation trên cùng phương thức tạo transaction phân tán giữa Redis và DB.

Nếu cache put xảy ra trước DB commit, có nguy cơ rò dữ liệu chưa commit; nếu chỉ sau commit nhưng put thất bại, cache và DB có thể lệch; nếu request khác refill giữa các bước, có thể xảy ra race. Đường tốt hơn thường là **DB commit → invalidate/refresh có kiểm soát**, kết hợp version/generation khi cần.

## 10. Spring Cache với transaction: kiểm tra điểm thực thi

### 10.1. @TransactionalEventListener(AFTER_COMMIT)

Một cách biểu đạt ý định invalidate sau commit:

~~~java
public record ProductChanged(long tenantId, long productId) {}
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
    public void updateName(long tenantId, long productId, String newName) {
        Product p = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        p.setName(newName);
        events.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductInvalidator {
    private final CacheManager manager;

    public ProductInvalidator(CacheManager manager) {
        this.manager = manager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommit(ProductChanged e) {
        Cache c = manager.getCache("productPublicV3");
        if (c != null) {
            c.evict(e.tenantId() + ":" + e.productId());
        }
    }
}
~~~

Ví dụ giả định JPA entity được quản lý trong transaction và key evict khớp đúng `@Cacheable`. Nó **không** tự xóa cache query/page/collection phụ thuộc. In-process event có thể bị mất khi process chết sau DB commit trước khi listener hoàn tất; evict Redis có thể timeout; Caffeine local chỉ bị xóa trên instance hiện tại. `AFTER_COMMIT` cũng không tự ngăn stale fill nếu reader đã giữ snapshot A trước commit.

### 10.2. Transaction-aware cache wrapper

Spring có thể cung cấp cơ chế cache manager/cache decorator có nhận biết transaction, như `TransactionAwareCacheManagerProxy` hoặc tính năng transaction-aware tùy provider/phiên bản. Với những thao tác được hỗ trợ, cache put/evict có thể được trì hoãn tới giai đoạn sau commit thay vì chạy ngay.

**Đừng diễn giải sai:** transaction-aware cache **không biến Redis/Caffeine thành thành viên atomic của DB transaction**. Lệnh cache sau commit vẫn có thể thất bại; một số thao tác như `putIfAbsent` có hành vi cần đọc đúng tài liệu phiên bản; lệnh invalidate vẫn có race với loader. Phải kiểm tra cache manager thật của ứng dụng, các thao tác được defer, và hành vi khi rollback.

### 10.3. Proxy, self-invocation và propagation

- `@Transactional` và `@Cacheable` thường được áp dụng qua Spring proxy. Gọi một phương thức annotation từ phương thức khác trên `this` có thể **không đi qua interceptor**.
- `@Transactional(isolation = Isolation.REPEATABLE_READ)` chỉ tạo yêu cầu mức cô lập khi một transaction **mới** được mở phù hợp; nếu method tham gia transaction đã tồn tại, đừng giả định annotation sẽ đổi isolation đang dùng.
- `@Transactional(readOnly = true)` không tự quyết định SQL chạy ở primary hay replica nếu không có routing.
- Test đặt `@Transactional` ở lớp test thường có rollback mặc định/tương tác transaction riêng, dễ che mất hiệu ứng của hai giao dịch song song; hãy mở **hai transaction thực sự độc lập** khi kiểm thử.
- Ghi DB bổ sung trong callback `AFTER_COMMIT` cần xem tài liệu về tài nguyên transaction còn ràng buộc và propagation; không dùng callback đó thay một transactional outbox nếu cần bền vững.

## 11. Transactional outbox khi cần phát invalidation đáng tin hơn

Nếu cập nhật nguồn và phát invalidation qua broker là hai thao tác riêng, có thể xảy ra:

~~~text
UPDATE product COMMIT -> process crash -> event chưa phát
~~~

Một phương án:

~~~text
BEGIN TRANSACTION
  UPDATE product SET ...;
  INSERT INTO outbox(eventId, productId, sourceVersion, affectedGroups);
COMMIT

Outbox publisher:
  lấy event đã commit -> publish broker -> retry khi lỗi

Cache invalidator:
  tiêu thụ event -> evict object / bump group generation
  xử lý event trùng an toàn -> ACK
~~~

Khi outbox và dữ liệu nguồn ở **cùng database transaction**, ghi nguồn và ý định phát event có thể commit/rollback cùng nhau. Tuy nhiên broker có thể giao lại, consumer có thể chậm, Redis có thể outage. Do đó cần idempotency, retry, DLQ hoặc phương án xử lý lỗi, metric lag và TTL dự phòng.

**Outbox không tạo strong consistency ngay ở mọi reader.** Khoảng DB commit → publish → consumer → cache invalidation vẫn tồn tại. Những request yêu cầu ngay lập tức thấy bản mới cần đường đọc có consistency check hoặc bỏ cache khi phù hợp.

## 12. Version/generation hỗ trợ isolation boundary

Một envelope có thể giữ:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "value": {
    "name": "Bàn phím cơ",
    "amountMinor": 1100000,
    "currency": "VND"
  }
}
~~~

`cacheContractVersion` dùng để phân biệt schema/serializer; `sourceVersion` cho biết trạng thái nguồn của một object; `loadedAt` hỗ trợ tính tuổi. Chúng có mục đích khác nhau.

### 12.1. Khi có yêu cầu minVersion

Nếu client vừa commit v42 và yêu cầu read-your-writes:

~~~text
cached = cache.get(key)
if cached.version >= requiredMinVersion AND validScope:
    return cached
else:
    read source guaranteed at least requiredMinVersion
~~~

Nếu nguồn đọc là replica bị lag, một query ngay sau commit có thể trả v41. Không được nạp v41 như entry hợp lệ cho yêu cầu v42. Cần route primary, chờ replica bắt kịp theo commit token có thẩm quyền, hoặc trả lỗi/đợi trong giới hạn hợp đồng. `sourceVersion` của một hàng cũng không chứng minh một query nhiều hàng được lấy cùng snapshot.

### 12.2. Generation theo nhóm

Với các trang danh mục:

~~~text
category-generation:tenant=17:id=42 -> 19
category-page:v4:t17:c42:g19:p0
~~~

Mutation commit làm membership thay đổi → bump generation lên 20; reader mới dùng `g20`. Loader trước mutation ghi page `g19` không ảnh hưởng người đọc g20 **nếu mọi reader luôn lấy generation hiện hành đúng cách**. Nhưng còn độ trễ từ commit tới bump và vấn đề replica chưa áp dụng mutation, làm page g20 được nạp từ snapshot cũ. Khi yêu cầu chặt, cần kiểm tra tiến độ nguồn, không chỉ đổi tên key.

### 12.3. Atomic compare-and-set

Nếu nhiều writer/loader ghi **cùng key**, phải so version/generation tại thao tác ghi nguyên tử (ví dụ Lua script phù hợp với Redis, CAS ở storage thích hợp). Quy trình `GET version` rồi `SET` không được bảo vệ có race:

~~~text
Loader A GET currentVersion=41
Loader B SET version=42
Loader A SET version=41   -> ghi lùi
~~~

**Giới hạn:** so version ở cache giúp ngăn ghi lùi khi bản mới tồn tại, nhưng để không nạp snapshot cũ vào **key trống**, loader vẫn cần xác minh mức mới tối thiểu của nguồn và generation đang có hiệu lực.

## 13. Đọc từ replica: isolation khác replication lag

Một read replica có thể chạy transaction `READ COMMITTED` nhưng chưa áp dụng commit mới của primary. Hai vấn đề này cần phân biệt:

1. **Transaction isolation trên replica:** quy định một transaction nhìn thấy snapshot nào trong dữ liệu replica đã replay.
2. **Replication progress:** replica đã tiếp nhận/applied tới commit position nào so với primary.

Nếu primary commit v42 nhưng replica mới ở v41, tăng isolation từ RC lên RR trên replica **không khiến v42 xuất hiện**. Thậm chí RR có thể giữ snapshot v41 lâu hơn trong cùng transaction. Muốn read-your-writes:

- Route đọc primary hoặc nơi có bảo đảm tương đương.
- Dùng minVersion/commit token và chỉ đọc replica đã replay tới mốc phù hợp.
- Chờ có giới hạn, fallback hoặc fail đúng hợp đồng khi replica chưa bắt kịp.
- Không negative-cache “0 dòng” từ replica cũ như bằng chứng đối tượng vừa tạo không tồn tại.

Với PostgreSQL, replay/LSN và transaction snapshot cần được xác minh theo **đúng replica xử lý lần đọc**; “lag 0 giây” từ một metric không tự chứng minh một write cụ thể đã hiện diện.

## 14. Negative caching và transaction isolation

Một transaction đọc thành công 0 dòng có thể cho biết “không tồn tại **trong snapshot của transaction đó**”, không chứng minh đối tượng không tồn tại ở trạng thái mới nhất của hệ thống.

~~~text
T1 (RR) BEGIN, snapshot chưa có course 9999
T2 tạo course 9999, COMMIT
T1 SELECT course 9999 -> 0 dòng theo snapshot cũ
T1 ghi NOT_FOUND sentinel TTL 60s vào Redis
Request mới -> 404 dù primary đã có course 9999
~~~

Tương tự, đọc từ replica chưa replay create có thể dẫn tới 404 giả. Một negative cache an toàn cần:

- Không tạo `NOT_FOUND` từ timeout hay lỗi source.
- Phân biệt “không tồn tại ở snapshot cũ” với “được nguồn đủ mới xác nhận không tồn tại”.
- Đặt TTL âm tính riêng, thường ngắn hơn positive TTL; invalidate khi create/restore.
- Khi yêu cầu read-your-writes, đọc primary hoặc nguồn đạt commit watermark trước khi tin kết quả thiếu.
- Không cache một `403` được ngụy trang thành `404` như sentinel dùng chung.
- Kiểm soát race giữa loader âm tính và transaction tạo đối tượng; evict sau commit chưa đủ nếu loader ghi sau evict.

## 15. Cache nhiều tầng và ranh giới transaction

~~~text
Client -> API instance -> Caffeine L1 -> Redis L2 -> PostgreSQL
~~~

Mỗi tầng có thể giữ một bản ở thời điểm khác nhau:

| Tầng | Có thể chứa gì? | Cần kiểm soát |
| --- | --- | --- |
| Caffeine L1, instance A | v41 từ một miss trước đó | TTL, invalidation fan-out, generation |
| Redis L2 | v42 đã được refresh sau commit | CAS, serializer, eviction/TTL |
| PostgreSQL primary | v42 đã commit | Isolation/snapshot và commit |
| PostgreSQL replica | v41 đang replay chậm | Progress/watermark, read routing |

Ngay cả khi Redis đã có v42, Caffeine L1 có thể vẫn trả v41; evict Redis không xóa Caffeine của instance khác. Nếu L1 lấy v41 từ Redis cũ và reset TTL khi `put`, tuổi dữ liệu tính từ nguồn có thể bị che khuất. Nên truyền `loadedAt`, `sourceVersion` hoặc deadline logic giữa các tầng khi freshness cần được giới hạn.

### 15.1. Eviction và TTL không sửa isolation mismatch

- TTL `expireAfterWrite` giới hạn tuổi entry tính từ **lần cache write**, không phải tuổi snapshot nguồn.
- Eviction vì RAM chỉ gây cache miss, không bảo đảm dữ liệu mới.
- Refresh chạy nền trong transaction RR cũ có thể liên tục nạp dữ liệu cũ.
- Stale-while-revalidate không thích hợp cho đường quyết định quyền hoặc tính tiền nếu dữ liệu cũ gây sai nghiệp vụ.

Nếu yêu cầu bảo mật đòi thu hồi quyền ngay, kiểm tra quyền phải dựa trên cơ chế đáng tin cậy hiện hành, không chỉ một cache hit có TTL ngắn.

## 16. Thiết kế bộ kiểm thử hai transaction

Để kiểm chứng, nên có **hai session/connection database độc lập** và một cache provider thật ở môi trường tích hợp. Đừng chỉ mock repository rồi tuyên bố DB tuân thủ isolation dự kiến.

### 16.1. Điều kiện chuẩn bị

1. Chạy DB engine/version thật hoặc container có cấu hình tương đương môi trường triển khai.
2. Tạo fixture `product(id=735, version=41, amount_minor=1200000)`.
3. Xóa key Redis/Caffeine liên quan, đảm bảo không còn entry từ test khác.
4. Mở riêng connection A (reader) và connection B (writer); thiết lập isolation **trước** statement cần kiểm tra.
5. Điều phối bằng barrier/latch thay vì chỉ `Thread.sleep`; ghi dấu các mốc `BEGIN/SELECT/UPDATE/COMMIT/SET/DEL`.
6. Bật metrics số lần DB query, cache hit/miss, version đã phục vụ và transaction abort.
7. Mỗi case phải có expected result **khi đọc trực tiếp DB** và expected result **khi đọc qua cache**.

### 16.2. PostgreSQL: xác minh mức cô lập

Ở mỗi connection:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SHOW transaction_isolation;
SELECT version, amount_minor
FROM product
WHERE id = 735;
-- Giữ transaction mở cho tới barrier tiếp theo.
~~~

Trong Java/JDBC, có thể dùng `Connection.setTransactionIsolation(...)` trước khi bắt đầu transaction; phải chú ý connection pool, Spring propagation và transaction đang tồn tại. Không đổi isolation tùy tiện giữa transaction. Khi dùng công cụ test tự động, tạo hai kết nối tách biệt để không vô tình chia sẻ cùng transaction.

### 16.3. Ma trận ca kiểm thử

| Ca | Isolation/đường đi | Thứ tự hành động | Kỳ vọng |
| --- | --- | --- | --- |
| RC direct read | T1 RC, T2 writer | T1 SELECT A; T2 commit B; T1 SELECT lại | PostgreSQL T1 có thể thấy B ở SELECT thứ hai |
| RR direct read | T1 RR, T2 writer | T1 snapshot đọc A; T2 commit B; T1 SELECT lại | T1 tiếp tục thấy A theo snapshot |
| Serializable conflict | Hai transaction ghi/đọc cùng bất biến | Chạy lịch xung đột có chủ đích | DB có thể abort một transaction; ứng dụng retry toàn transaction |
| RC với cache hit | Cache chứa A | T2 commit B nhưng evict chưa tới | GET có thể hit A; cache không tự bảo vệ freshness |
| RR stale fill | T1 đọc A, bị pause | T2 commit B + evict; T1 SET A | Phát hiện và ngăn A được phục vụ ngoài SLO |
| Rollback after cache put | T1 put B trước commit | T2 hit B; T1 rollback | Test phải phát hiện leak; thiết kế đúng không publish B |
| After-commit invalidation | Writer commit thành công | Listener evict đúng key | Lệnh evict xảy ra sau commit, rollback không coi là mutation thành công |
| Listener crash | DB commit rồi process chết | Event chưa xử lý | Outbox/retry hoặc TTL/validation ứng xử theo cam kết |
| Negative cache từ RR | T1 snapshot không có ID | T2 create commit; T1 ghi NOT_FOUND | Không gây 404 giả vượt SLO |
| Replica lag | Primary B, replica A | Cache miss load từ replica A | Không publish A khi request yêu cầu minVersion B |
| Two-level cache | Redis v42, Caffeine v41 | GET tại instance giữ L1 | Không vượt freshness SLO |
| Query phantom | RC/RR với `COUNT`/filter | Insert thành viên giữa hai query | So hành vi đúng theo DB; cache query có invalidation riêng |
| Transaction rollback sau retry | Serializable attempt fail | Retry có event/cache side effects | Không ghi đúp hoặc publish trạng thái rollback |
| Batch invalidation | Nhiều key cùng evict | Request đồng thời miss | Tránh stampede vượt tải nguồn |
| Failover | Replica/primary thay đổi | Transaction và routing bị đổi | Không suy version/LSN sai, fallback có kiểm soát |

### 16.4. Timeline quan trọng nhất: stale fill

~~~text
T0: DB primary=version 41, Redis MISS.
T1: Reader R bắt đầu RR transaction, SELECT v41.
T2: Tạm dừng R ngay trước cache.put.
T3: Writer W UPDATE v42 và COMMIT.
T4: Invalidation Redis product:735 hoàn tất.
T5: Thả R; R thử put v41 vào cache.
T6: GET từ request mới, yêu cầu version >= 42.

Assert: không trả v41 ở T6.
Nếu trả v41: xác định đó là lỗi của publish/freshness policy,
không đổ lỗi cho DB vì R đã đọc v41 đúng theo snapshot.
~~~

Lặp test với Caffeine L1, Redis L2 và phiên bản mới của key. Nếu dùng generation, kiểm tra R chỉ có thể ghi key `g19` khi reader mới dùng `g20`; nếu dùng CAS, kiểm tra cả trường hợp key **trống** sau evict.

## 17. Quan sát và cảnh báo

| Chỉ số | Đo gì | Câu hỏi |
| --- | --- | --- |
| `cache_hit_total` / `cache_miss_total` | Hit/miss theo cache name và tầng | Cache giảm DB load thật không? |
| `cache_served_source_version` (sampled) | Version entry trả cho request | Có trả version cũ hơn minVersion? |
| `stale_response_age_seconds` | Độ cũ quan sát so với nguồn/token | Có vượt freshness SLO? |
| `stale_fill_rejected_total` | Loader bị chặn vì version/generation cũ | Có nhiều race sau invalidation? |
| `invalidation_lag_seconds` | Commit → evict/generation hiện hành | Event có đến muộn? |
| `transaction_abort_total` | Serialization failure/deadlock | Retry có kiểm soát không? |
| `transaction_duration_seconds` | Thời gian transaction mở | RR snapshot có bị giữ quá lâu? |
| `negative_cache_false_hit_total` | NOT_FOUND bị chứng minh sai sau create | Có 404 giả kéo dài? |
| `replica_progress_lag` | Vị trí/time lag theo replica | Có nạp từ nguồn chưa đủ mới? |
| `source_reads_total` và DB QPS | Tải đọc nguồn, fallback primary | Cache miss có làm DB quá tải? |
| `cache_eviction_total` / RAM | Áp lực dung lượng | TTL/version/generation làm tăng working set? |
| API p95/p99 và error rate | Tác động tới người dùng | Nhất quán hơn có làm latency tăng quá SLO? |

Tên metric minh họa. Không dùng full cache key, user ID, token, event ID làm metric label cardinality cao; dùng trace/log có kiểm soát khi cần điều tra một request và phiên bản nguồn của nó.

### 17.1. SLO phải gắn với giao dịch thực tế

Ví dụ định nghĩa:

- Với metadata công khai: cho phép eventual consistency nhưng cảnh báo nếu stale vượt 30 giây, đo trên response **đã trả**.
- Với người vừa cập nhật: request có minVersion của write phải nhận version đó hoặc mới hơn, hoặc lỗi theo hợp đồng; **không trả phiên bản cũ**.
- Với quyền truy cập vừa bị thu hồi: quyết định phải dựa vào nguồn/kiểm tra đủ mới, không phục vụ positive authorization cache cũ.
- Với thao tác có thể retry do serialization failure: không phát side effect trùng từ một attempt bị rollback.

Các số liệu chỉ là ví dụ; ngân sách độ cũ thực phải được thống nhất với nghiệp vụ, sau đó đo qua DB + cache + network thay vì suy từ TTL.

## 18. Bài tập tình huống

Nền tảng học trực tuyến dùng PostgreSQL primary với `READ COMMITTED` mặc định, các báo cáo dài có `REPEATABLE READ`, Redis L2 và Caffeine L1 trên 8 instance Spring Boot.

- `GET /courses/{id}` dùng `@Cacheable` và cache metadata 5 phút.
- `GET /courses?category=42` cache một page với TTL 1 phút.
- `POST /courses/{id}/publish` đổi trạng thái `DRAFT → PUBLIC` trong DB transaction.
- Sau commit, service phát event để evict object và page cache.
- Người dùng vừa publish kỳ vọng thấy `PUBLIC` ngay ở GET tiếp theo.

Một báo cáo RR bắt đầu trước publish và đã đọc trạng thái `DRAFT`. Sau khi publish commit và Redis evict, báo cáo RR hoàn tất chậm rồi ghi `DRAFT` vào Redis như value mới. Đồng thời một instance Caffeine chưa nhận event, vẫn có `DRAFT`.

**Yêu cầu:**

1. Vì sao báo cáo RR vẫn có quyền nhìn thấy `DRAFT` sau khi primary đã commit `PUBLIC`?
2. Vì sao việc ghi `DRAFT` đó vào Redis làm sai trải nghiệm của những request mới?
3. Chỉ đặt `@Transactional(isolation=SERIALIZABLE)` cho method đọc có đủ xử lý không?
4. Thiết kế luồng publish và invalidation khi DB rollback hoặc process chết sau commit.
5. Bảo vệ sourceVersion/generation ở đâu để ngăn loader cũ SET lại value lỗi thời?
6. Cache page category 42 có thể sai thế nào khi một course mới bắt đầu PUBLIC?
7. L1 Caffeine bị bỏ lỡ invalidation phải tự sửa ra sao?
8. Đề xuất một test race có barrier và ít nhất năm metric để chứng minh read-your-writes.

### 18.1. Gợi ý lời giải

**1.** RR đọc theo snapshot đã tạo trước publish; đó là hành vi đúng của một transaction đọc snapshot cũ trong PostgreSQL.

**2.** Redis dùng chung không thuộc snapshot của báo cáo. Nó phục vụ cả request mới, nên `DRAFT` vừa SET sau commit có thể tạo ra stale hit kéo dài đến khi TTL hết.

**3.** Không. `SERIALIZABLE` của DB không tự điều phối thao tác Redis/cache, lại có thể phát sinh serialization failure cần retry. Phải thay đổi chính sách publish cache/fencing hoặc đường đọc đủ mới.

**4.** Commit nguồn trước khi invalidation; dùng `AFTER_COMMIT` khi chấp nhận giới hạn in-process, hoặc transactional outbox để có ý định phát event bền vững. Consumer idempotent, có retry, metric lag và TTL dự phòng.

**5.** Loader phải biết source version/minVersion hoặc generation tương ứng; nếu còn snapshot cũ thì không ghi vào namespace hiện hành. Dùng CAS/fencing nguyên tử cho key chung, và kiểm tra cả key trống sau evict.

**6.** Page có thể thiếu course vừa PUBLIC hoặc xếp sai thứ tự/total count, kể cả khi page trước đó chưa chứa course này. Phải invalidate/group generation cho query/page có dependency.

**7.** Fan-out event, resync generation khi reconnect và TTL L1 phù hợp; không coi evict Redis đã tự xóa dữ liệu local của các instance.

**8.** Pause reader RR sau khi lấy DRAFT, publish/commit và evict, cho reader SET, rồi GET yêu cầu minVersion PUBLIC. Đo stale-fill rejected, sourceVersion lag, commit-to-invalidation lag, RYW violations, cache hit/miss per-tier, DB QPS, L1 propagation và p95/p99.

## 19. Checklist review giao dịch và cache

~~~text
DB engine/version và isolation của transaction thật sự là gì?
Snapshot DB được tạo ở statement nào?
SQL đọc đang đi tới primary hay replica nào?
Endpoint yêu cầu eventual, read-your-writes hay strong consistency?
Cache hit có được dùng trong transaction đòi một snapshot thống nhất?
Cache key có đủ tenant, quyền, locale, filter, contract version?
Cache value có sourceVersion/generation/loadedAt nếu cần?
Ghi cache có thể xảy ra trước DB commit hay sau rollback không?
Spring proxy/order/propagation và cache manager đã được kiểm chứng?
Cache put/evict được defer sau commit bằng cơ chế nào, nếu có?
Sự kiện invalidation có thể mất sau commit không? Có outbox/retry?
Loader giữ snapshot cũ có thể SET sau evict không?
CAS/fencing có chặn ghi lùi kể cả khi cache key trống?
Reader có minVersion token có bypass cache cũ không?
Query/page có membership/count/sort invalidation phù hợp?
Negative cache có thể xuất bản 404 từ snapshot/replica cũ không?
L1 Caffeine/L2 Redis có propagation/resync và TTL đúng không?
Nếu SERIALIZABLE abort, toàn transaction có retry an toàn không?
Có side effect từ attempt rollback phải chống trùng không?
Đã kiểm thử hai DB connection, barriers, rollback, stale fill, replica lag?
Metrics đo transaction abort, version lag, stale, source QPS, p95/p99?
~~~

**Ghi nhớ:** Mức cô lập của database quy định **một transaction nhìn thấy gì trong database**, không tự điều phối trạng thái của Redis, Caffeine hoặc các request ngoài transaction. Đường cache có thể đưa dữ liệu chưa commit ra ngoài, giữ bản cũ sau commit, hoặc nạp snapshot cũ với TTL mới dù database hoạt động hoàn toàn đúng. Để kiểm tra và bảo đảm hành vi, hãy **tách thử nghiệm DB isolation khỏi thử nghiệm cache**, kiểm soát thời điểm put/evict, dùng version/generation khi cần, xử lý rollback/outbox và xác minh read-your-writes bằng những test đồng thời có chủ đích.
