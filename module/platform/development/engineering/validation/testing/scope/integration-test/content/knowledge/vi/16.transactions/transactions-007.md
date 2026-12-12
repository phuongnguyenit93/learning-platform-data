# Optimistic locking, pessimistic locking và xung đột cập nhật

> **Chương:** Giao dịch  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học kết hợp JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả hiện tượng **lost update**, xung đột khi hai transaction cùng sửa một tài nguyên và sự khác nhau giữa tính đúng của dữ liệu với việc một request trả HTTP thành công.
2. Giải thích **optimistic locking** bằng `@Version` hoặc điều kiện compare-and-set; biết thời điểm phát hiện xung đột ở `flush`/`commit`, cách rollback và chuyển lỗi thành kết quả nghiệp vụ.
3. Giải thích **pessimistic locking** bằng `PESSIMISTIC_WRITE`/`SELECT ... FOR UPDATE`, nhận diện thời gian chờ khóa, deadlock và lock timeout.
4. Lựa chọn giữa version check, row lock, câu lệnh SQL cập nhật có điều kiện và isolation level dựa trên bất biến cần bảo vệ.
5. Thiết kế integration test **có hai transaction thật chạy đồng thời** trên PostgreSQL qua Testcontainers, có barrier và assertion sau commit, thay vì dùng mock hoặc `Thread.sleep` để đoán race condition.
6. Kết hợp transaction, fixture, idempotency, outbox và retry để giữ dữ liệu ổn định khi chạy song song trong CI.

## 2. Bài toán: hai yêu cầu cùng giành sản phẩm cuối cùng

Giả sử bảng `inventory` có hàng của SKU `BOOK-123` với `available = 1`. Hai khách hàng A và B cùng gửi yêu cầu đặt một cuốn sách. Logic ban đầu:

~~~text
1. Đọc inventory.available.
2. Nếu available >= 1, tính available - 1.
3. Ghi inventory.available mới.
4. Tạo order và ghi OrderCreated vào outbox.
5. Commit transaction.
~~~

Nếu cả hai transaction cùng đọc giá trị `1`, chúng đều có thể tin rằng mình đủ hàng. Với cách đọc–sửa–ghi không có điều kiện chống xung đột, cả hai ghi `available = 0` và cả hai tạo đơn. Database có thể vẫn chứa `available = 0`, nhưng **hai đơn đã bán tổng cộng hai sản phẩm trong khi chỉ có một**.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Inventory DB
    participant B as Transaction B
    A->>DB: SELECT available = 1
    B->>DB: SELECT available = 1
    A->>DB: UPDATE available = 0
    A->>DB: INSERT order A
    B->>DB: UPDATE available = 0
    B->>DB: INSERT order B
    Note over DB: 2 đơn thành công, tồn kho = 0: bất biến bị vi phạm
~~~

Lỗi này là một dạng **lost update**: một phép ghi dựa trên trạng thái cũ làm mất ý nghĩa của phép thay đổi cạnh tranh. PostgreSQL vẫn khóa row trong lúc thực hiện từng `UPDATE`, nhưng nếu câu lệnh ghi một giá trị được tính từ bản đọc cũ, việc chờ khóa tại thời điểm ghi **không tự bảo vệ logic đọc–tính–ghi ở phía ứng dụng**.

### 2.1. Bất biến quan trọng hơn mã HTTP

Với `initialStock = 1` và hai request khác nhau, bài kiểm thử cần xác minh:

- Số lượng sản phẩm đã được giữ cho những đơn **commit thành công** không vượt quá `1`.
- Tồn kho cuối cùng không âm.
- Tổng quantity của đơn thành công và tồn kho cuối cùng bằng tồn kho ban đầu, nếu hệ thống không có thao tác nhập/xuất kho khác trong tình huống.
- Request thất bại không để lại order hoặc outbox event sai.
- Nếu service dùng idempotency key, retry cùng thao tác không được tạo thêm đơn hoặc giảm tồn kho lần thứ hai.

Chỉ assert hai request trả `200`/`201` hay chỉ assert `available == 0` **không đủ** để chứng minh tính đúng.

## 3. Thuật ngữ và ranh giới transaction

| Thuật ngữ | Ý nghĩa thực tế | Điều cần kiểm tra |
|---|---|---|
| Transaction | Nhóm thao tác có commit/rollback theo database | Những row nào commit cùng nhau |
| Lost update | Một thao tác ghi dựa trên dữ liệu cũ làm mất cập nhật cạnh tranh | Kết quả và bất biến cuối của cả hai transaction |
| Optimistic locking | Cho phép đọc/xử lý đồng thời rồi **phát hiện** version đã đổi lúc ghi | Một transaction thất bại/được retry đúng chính sách |
| Pessimistic locking | Giữ khóa ở database để transaction khác phải chờ hoặc thất bại khi tranh chấp | Không có hai transaction cùng qua vùng bảo vệ trái phép |
| Isolation level | Quy tắc nhìn thấy thay đổi giữa transaction | Snapshot, row lock và khả năng serialization failure |
| Lock timeout | Giới hạn thời gian chờ khóa | Lỗi được báo/chuyển đổi, không treo vô hạn |
| Deadlock | Các transaction chờ khóa của nhau theo chu trình | Database hủy một transaction; app xử lý lỗi |
| Commit conflict | Lỗi có thể chỉ xuất hiện ở flush/commit dù nghiệp vụ trước đó đã chạy | Cần bắt lỗi **ngoài** transaction boundary khi thích hợp |

**Giới hạn của transaction:** `@Transactional` với PostgreSQL không làm một HTTP call, một Kafka message hay transaction ở Payment Service khác tự động rollback. Bài này tập trung vào xung đột dữ liệu database; khi có outbox hoặc messaging, test cần định nghĩa mốc quan sát riêng.

## 4. Ba cách bảo vệ cập nhật cạnh tranh

| Kỹ thuật | Ý tưởng | Phù hợp khi | Đánh đổi chính |
|---|---|---|---|
| **Optimistic locking** | Đọc cùng lúc; lúc ghi yêu cầu version chưa đổi | Xung đột hiếm, đọc nhiều, transaction ngắn | Khi tranh chấp sẽ có transaction phải retry/thất bại |
| **Pessimistic locking** | Khóa row trước khi kiểm tra và sửa | Tranh chấp thường xuyên hoặc thao tác cần bảo vệ vùng dữ liệu cụ thể | Chờ khóa, deadlock, giảm concurrency khi giữ khóa lâu |
| **Atomic conditional UPDATE** | Gộp kiểm tra và thay đổi vào một lệnh SQL có `WHERE` | Bất biến đơn giản trên một row, ví dụ trừ tồn kho | Cần thiết kế SQL/row count; khó biểu diễn điều kiện qua nhiều aggregate |

Không có một kỹ thuật luôn tốt nhất. Trong hệ thống thật có thể kết hợp **unique constraint** cho idempotency, **row locking** cho nguồn tồn kho và **versioning** cho các aggregate khác. Kiểm thử tích hợp cần xác minh **hành vi xảy ra ở database thật**, không chỉ kiểm tra service có gọi một method tên `lock`.

## 5. Optimistic locking với `@Version` của JPA

### 5.1. Cơ chế

Giả sử entity `Inventory` có `available` và `version`. Lần đọc ban đầu:

~~~text
sku = BOOK-123
available = 1
version = 7
~~~

Hai transaction A/B cùng nhận version `7`. Khi flush một thay đổi có versioning, provider có thể sinh SQL theo ý tưởng:

~~~sql
update inventory
set available = 0, version = 8
where sku = 'BOOK-123' and version = 7;
~~~

Transaction ghi trước cập nhật được row có version `7` lên `8`. Transaction còn lại cố ghi dựa trên `version = 7` thì affected rows bằng `0`; ORM phát hiện **optimistic lock conflict** thay vì âm thầm ghi đè. Đây là **SQL mô phỏng nguyên lý**, không phải lời hứa về câu SQL byte-for-byte của mọi phiên bản Hibernate/JPA.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: Read (available=1, version=7)
    B->>DB: Read (available=1, version=7)
    A->>DB: UPDATE ... WHERE version=7
    DB-->>A: 1 row updated; version=8
    A->>DB: COMMIT
    B->>DB: UPDATE ... WHERE version=7
    DB-->>B: 0 rows updated
    Note over B: Optimistic locking failure, rollback
~~~

### 5.2. Entity và repository minh họa

Giả định migration tạo bảng:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0),
    version bigint not null default 0
);
~~~

Entity Java với Spring Boot 3.x và Jakarta Persistence:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory")
public class Inventory {
    @Id
    private String sku;

    private int available;

    @Version
    private Long version;

    protected Inventory() {} // Cho JPA

    public String getSku() { return sku; }
    public int getAvailable() { return available; }
    public Long getVersion() { return version; }

    public void reserveOne() {
        if (available < 1) {
            throw new IllegalStateException("INSUFFICIENT_STOCK");
        }
        available--;
    }
}
~~~

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository
        extends JpaRepository<Inventory, String> {}
~~~

Version thuộc quyền quản lý của JPA provider khi entity được update theo cơ chế version-aware. Không tự tăng `version` thủ công trong entity, không cho client gửi version tùy tiện để thay dữ liệu đã lưu. Bulk JPQL/SQL update hoặc raw JDBC **có thể bỏ qua** cơ chế `@Version` nếu không đưa điều kiện version vào câu lệnh và tăng version phù hợp.

### 5.3. Transaction cần xử lý xung đột như thế nào?

Một service có thể đọc inventory, reserve, tạo order và outbox trong **cùng transaction**:

~~~java
@Service
public class ReservationWorker {
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public ReservationWorker(
            InventoryRepository inventory,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void reserveOnce(String sku, String requestKey) {
        Inventory stock = inventory.findById(sku).orElseThrow();
        stock.reserveOne();

        // Các repository ở đây là API giả định của ứng dụng.
        var order = orders.insertPending(requestKey, sku, 1);
        outbox.insertOrderCreated(order.id(), requestKey);
        // Hibernate sẽ flush; optimistic conflict có thể xuất hiện
        // ở flush hoặc khi transaction commit.
    }
}
~~~

Đây là **phác thảo logic**: `OrderRepository`/`OutboxRepository` và các method `insertPending`, `insertOrderCreated` không phải API mặc định của Spring Data. Khi ứng dụng dùng entity/repository cụ thể, thay bằng lệnh tương ứng. Điều quan trọng là **stock, order và outbox phải cùng transaction**; nếu version conflict xảy ra, transaction thua phải rollback cả order và outbox của nó.

Với exception do Hibernate/JPA hoặc Spring chuyển đổi, có thể gặp `OptimisticLockException`, `OptimisticLockingFailureException` hoặc lớp con như `ObjectOptimisticLockingFailureException`. Lỗi có thể xuất hiện khi `flush` hoặc **khi proxy hoàn tất transaction/commit**, không nhất thiết tại dòng `stock.reserveOne()`.

**Không nên** catch optimistic conflict trong chính method `@Transactional` rồi trả “thành công” mà không rollback: transaction có thể đã ở trạng thái rollback-only hoặc exception lại xảy ra tại commit ngoài thân method. Nếu cần retry hoặc ánh xạ HTTP `409`, hãy đặt xử lý ở **boundary bên ngoài transaction**, bảo đảm mỗi lần retry có **transaction mới** và đọc lại dữ liệu/version.

### 5.4. Optimistic locking không thay thế mọi ràng buộc

`@Version` bảo vệ các update thực sự tác động đến **row có version**. Nó không mặc định:

- Ngăn hai request cùng insert row nghiệp vụ trùng key nếu chưa có unique constraint.
- Bảo vệ một bất biến trải trên nhiều row mà không transaction nào update chung một row versioned.
- Tự giải quyết **write skew** khi hai transaction cập nhật hai row khác nhau dựa trên cùng quy tắc tổng thể.
- Chống gửi trùng Kafka event nếu transaction retry không đi kèm outbox/idempotency.

Ví dụ “mỗi ca trực phải có ít nhất một bác sĩ” có thể bị write skew nếu hai transaction cùng đọc tổng và sửa hai row khác nhau. Cần lựa chọn khóa trên tài nguyên chung, constraint thích hợp, hoặc isolation như `SERIALIZABLE` cùng chính sách retry. Một version trên từng row **không đủ** để bảo vệ mọi bất biến liên row.

## 6. Pessimistic locking: giữ khóa trước khi quyết định

### 6.1. `SELECT ... FOR UPDATE`

Trong PostgreSQL, transaction có thể khóa row:

~~~sql
begin;
select available
from inventory
where sku = 'BOOK-123'
for update;

-- Sau khi giữ được row lock, kiểm tra và cập nhật.
update inventory
set available = available - 1
where sku = 'BOOK-123';
commit;
~~~

Trong **transaction khác**, một lệnh `SELECT ... FOR UPDATE` tới cùng row thường phải **đợi** transaction đầu tiên release lock (commit/rollback), trừ khi dùng chế độ không đợi/timeout. Sau đó transaction thứ hai đọc/đánh giá lại giá trị theo hành vi isolation của PostgreSQL; ví dụ ở `READ COMMITTED`, nó không được giả định rằng tồn kho vẫn là `1`.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: BEGIN; SELECT ... FOR UPDATE
    DB-->>A: Khóa row, available=1
    B->>DB: BEGIN; SELECT ... FOR UPDATE
    Note over B: Chờ A giải phóng lock
    A->>DB: UPDATE available=0; COMMIT
    DB-->>B: Lock được giải phóng
    DB-->>B: Đọc trạng thái mới available=0
    Note over B: Từ chối đặt hàng, không trừ thêm
~~~

**Bất biến quan trọng:** việc đọc, kiểm tra và sửa phải nằm **trong cùng transaction giữ khóa**. Nếu method khóa row kết thúc rồi caller mới kiểm tra và cập nhật ở transaction khác, lock đã được release và không còn bảo vệ đoạn quyết định nghiệp vụ.

### 6.2. JPA repository với `PESSIMISTIC_WRITE`

~~~java
import jakarta.persistence.LockModeType;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface InventoryRepository
        extends JpaRepository<Inventory, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.sku = :sku")
    Optional<Inventory> findBySkuForUpdate(@Param("sku") String sku);
}
~~~

~~~java
@Service
public class PessimisticReservationService {
    private final InventoryRepository inventory;

    public PessimisticReservationService(InventoryRepository inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void reserveOne(String sku) {
        Inventory stock = inventory.findBySkuForUpdate(sku)
                .orElseThrow();
        stock.reserveOne();
        // JPA dirty checking sẽ cập nhật khi flush/commit.
        // Trong ứng dụng thực, order/outbox phải được ghi cùng transaction.
    }
}
~~~

`@Lock` cần provider và database thực sự thực thi row-locking; SQL được phát ra phụ thuộc dialect. Query với pessimistic lock phải được gọi trong transaction phù hợp. Spring-managed bean phải được gọi qua proxy nếu `@Transactional` do Spring AOP cung cấp; gọi bằng `new` hoặc self-invocation có thể bỏ qua advice.

### 6.3. Nhược điểm và các cách giới hạn chờ khóa

- **Giữ lock lâu:** Nếu giữ row lock trong lúc chờ HTTP payment gateway, transaction khác bị chặn; làm tăng latency và dễ hết connection pool.
- **Deadlock:** A giữ row X rồi cần Y, B giữ Y rồi cần X; PostgreSQL có thể phát hiện deadlock và abort một transaction.
- **Lock timeout:** Một request không nên chờ vô hạn khi SLA không cho phép.
- **Khóa quá rộng:** Query/transaction đụng nhiều row, thiếu index hoặc giữ transaction mở lâu có thể ảnh hưởng throughput.

PostgreSQL hỗ trợ các biến thể:

~~~sql
-- Trả lỗi nếu không lấy được row lock ngay.
select * from inventory where sku = :sku for update nowait;

-- Bỏ qua những row đang bị khóa: phù hợp một số work queue,
-- KHÔNG phải thay thế trực tiếp quy tắc tranh SKU cuối cùng.
select * from jobs where status = 'READY'
order by id for update skip locked;

-- Ví dụ giới hạn thời gian chờ lock trong transaction hiện tại.
begin;
set local lock_timeout = '2s';
select * from inventory where sku = :sku for update;
commit;
~~~

`NOWAIT`/`SKIP LOCKED` không phải là “giải pháp chống overselling” chung. `SKIP LOCKED` có thể khiến một row bị bỏ qua tạm thời; nó hữu ích cho một số hàng đợi worker, nhưng nếu đang đặt đúng một SKU, bỏ qua row bị khóa không đồng nghĩa sản phẩm đã hết. Giá trị timeout ở đây chỉ để minh họa, không phải SLA khuyến nghị cho mọi hệ thống.

### 6.4. Thứ tự lấy khóa để giảm deadlock

Khi một order đặt nhiều SKU, hai transaction có thể khóa theo thứ tự ngược:

~~~text
A: lock SKU-1 → đợi SKU-2
B: lock SKU-2 → đợi SKU-1
~~~

Giảm rủi ro bằng cách sắp xếp khóa theo **thứ tự chuẩn**, ví dụ tăng dần SKU/ID, và đảm bảo mọi code path liên quan dùng chung thứ tự. Chiến lược này giảm khả năng deadlock nhưng không chứng minh deadlock sẽ không bao giờ xảy ra; ứng dụng vẫn cần xử lý lỗi và có thể retry toàn bộ transaction theo chính sách.

## 7. Một lựa chọn khác: cập nhật SQL nguyên tử theo điều kiện

Với bất biến đơn giản “trừ `qty` chỉ khi đủ hàng”, một lệnh SQL có thể gộp đọc điều kiện và ghi:

~~~sql
update inventory
set available = available - :qty
where sku = :sku
  and available >= :qty;
~~~

Trong PostgreSQL `READ COMMITTED`, các update cạnh tranh trên cùng row được phối hợp bằng row lock; câu lệnh chờ cần thiết và đánh giá lại điều kiện `WHERE` với phiên bản row phù hợp trước khi quyết định cập nhật. Nếu hai request cùng tranh một sản phẩm còn lại, **chỉ một update có thể thành công với affected rows = 1**; lệnh còn lại trả `0` row bị ảnh hưởng sau khi trạng thái đã thay đổi.

~~~java
int changed = jdbc.update(
    "update inventory set available = available - ? " +
    "where sku = ? and available >= ?",
    quantity, sku, quantity);

if (changed != 1) {
    throw new InsufficientStockException(sku);
}
// Phần tạo order/outbox phải thuộc cùng transaction.
~~~

Phương án này tránh vòng đọc–tính–ghi ở phía ứng dụng khi bất biến chỉ trên một row. Nhưng cần hiểu:

1. **Row count = 0** có thể là SKU không tồn tại hoặc không đủ tồn kho; nếu API cần phân biệt `404` với `409`, phải có logic truy vấn/thiết kế hợp đồng phù hợp.
2. Nếu ứng dụng đồng thời dùng entity JPA `@Version`, raw SQL update có thể **bỏ qua version**. Cần thiết kế nhất quán, ví dụ tăng version trong SQL hoặc không trộn hai đường ghi mà không kiểm soát.
3. Update thành công nhưng tạo order thất bại phải rollback cùng transaction; không thể tách thành hai autocommit statement rồi kết luận nguyên tử.
4. Với điều kiện trải trên nhiều row, một update đơn có thể không đủ; cần constraint, lock phạm vi lớn hơn hoặc isolation thích hợp.

### Bảng so sánh với yêu cầu cụ thể

| Tiêu chí | `@Version` | `PESSIMISTIC_WRITE` | Conditional `UPDATE` |
|---|---|---|---|
| Khi kiểm tra xung đột | Flush/commit khi version stale | Khi lấy/giữ lock và đọc trạng thái | Ngay ở update theo affected rows |
| Có thể đọc song song? | Có | Gọi khóa cùng row sẽ chờ/không đợi theo policy | Không cần đọc trước cho bất biến đơn giản |
| Retry | Có thể phải đọc lại version và chạy transaction mới | Có thể retry sau deadlock/timeout | Có thể retry có kiểm soát nếu lỗi transient |
| Thích hợp | Aggregate versioned, xung đột không thường xuyên | Vùng dữ liệu nóng, quy trình đọc–quyết định–ghi | Trừ tồn kho/đếm giới hạn trên một row |
| Rủi ro | Nhiều conflict khi contention cao | Chờ, deadlock, lock timeout | Bỏ qua logic ORM/version; điều kiện liên row khó |

## 8. Isolation level không thay thế bài toán bất biến

PostgreSQL thường dùng isolation mặc định `READ COMMITTED`. Isolation không đồng nghĩa cơ chế optimistic/pessimistic locking tự động cho mọi logic của ứng dụng.

| Isolation (PostgreSQL) | Hành vi đáng chú ý | Điều test phải cảnh giác |
|---|---|---|
| `READ COMMITTED` | Mỗi statement có snapshot thích hợp; update/row lock xử lý các row cạnh tranh | Đọc–tính–ghi bằng giá trị cũ có thể làm sai nghiệp vụ nếu không guard |
| `REPEATABLE READ` | Snapshot ổn định hơn trong transaction; xung đột cập nhật concurrent có thể dẫn đến serialization failure | Transaction có thể abort, không được coi lỗi DB là kết quả HTTP bất kỳ |
| `SERIALIZABLE` | Database cố bảo đảm kết quả tương đương một lịch tuần tự, có thể abort một transaction | Phải thiết kế retry toàn bộ transaction khi gặp `40001` |

Trong PostgreSQL, `READ UNCOMMITTED` được xử lý tương đương `READ COMMITTED`. Không thể suy luận mọi RDBMS có semantics giống PostgreSQL; đó là lý do integration test cần dùng engine gần production khi concurrency/locking là mục tiêu.

**Versioning không bảo đảm chống write skew liên row.** Nếu bất biến cần kiểm tra tổng số row hoặc sự phụ thuộc giữa nhiều aggregate, đừng dừng ở `@Version` trên một entity rồi cho rằng toàn hệ thống đã an toàn.

## 9. Thiết kế phép thử đồng thời có thể tái lập

Một phép thử đáng tin cần ít nhất **hai transaction thật** truy cập cùng row. Nếu chỉ gọi service hai lần tuần tự, request sau đã đọc dữ liệu mới và không tạo race.

### 9.1. Những điều kiện bắt buộc

- Dùng PostgreSQL Testcontainers và migration thật; H2 có thể khác về isolation, lock và SQLSTATE.
- Mỗi test sở hữu SKU, request key và dữ liệu fixture riêng; nhưng **hai nhánh trong một tình huống** cố tình tranh **cùng một SKU**.
- Không gắn `@Transactional` lên toàn test method khi muốn hai thread tạo transaction riêng và kiểm tra commit.
- Dùng `CountDownLatch`/`CyclicBarrier` để tạo mốc cạnh tranh có kiểm soát; **không** coi `Thread.sleep` là bằng chứng hai transaction đã đọc cùng version.
- Mỗi nhánh dùng lời gọi qua Spring-managed bean/`TransactionTemplate` trong thread của chính nhánh đó.
- Kiểm tra trạng thái sau khi cả hai transaction đã kết thúc, không đọc dữ liệu đang uncommitted.

### 9.2. Phân biệt các mức đồng bộ

~~~text
Barrier đặt TRƯỚC khi đọc DB:
    Tăng xác suất chạy cùng lúc, nhưng chưa chắc cả hai đọc cùng version.

Barrier đặt SAU khi cả hai đã đọc cùng row:
    Đảm bảo cả hai đang nắm cùng giá trị ban đầu (khi chưa ai update),
    phù hợp test định hướng phát hiện optimistic conflict.

Barrier đặt SAU khi nhánh A lấy PESSIMISTIC_WRITE lock:
    Nhánh B có thể đang chờ lock; không được đợi B "đọc xong"
    trước khi cho A commit vì sẽ tạo deadlock ngay trong test.
~~~

Lựa chọn vị trí barrier là một phần thiết kế phép thử, không phải chi tiết kỹ thuật vô hại.

## 10. Integration test: ép hai transaction đọc cùng version

Ví dụ sau kiểm chứng **optimistic locking của JPA với PostgreSQL thật**, độc lập với HTTP controller. Giả định bảng `inventory` và entity/repository ở phần 5 đã tồn tại trong application Spring Boot. Các class minh họa cần đặt trong package được Spring scan và import đúng theo cấu trúc ứng dụng; chúng không tạo thành một dự án chạy độc lập khi thiếu migration/configuration.

### 10.1. Cấu hình container

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PgIntegrationConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot 3.1+ hỗ trợ `@ServiceConnection` khi đã khai báo dependency tương ứng. Điều này cung cấp connection details cho datasource; không hard-code host port `5432`. Spring TestContext có thể cache context, nhưng fixture vẫn phải cô lập.

### 10.2. Test với `ExecutorService` và `CountDownLatch`

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import jakarta.persistence.OptimisticLockException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class OptimisticInventoryConflictIT {

    @Autowired InventoryRepository inventory;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    private enum Outcome { COMMITTED, CONFLICT }

    @Test
    void oneOfTwoConcurrentReservationsMustLose() throws Exception {
        String sku = "it-" + UUID.randomUUID();

        // Given: dữ liệu do test sở hữu, đã commit trước hai transaction.
        jdbc.update(
            "insert into inventory(sku, available, version) " +
            "values (?, 1, 0)", sku);

        CountDownLatch bothHaveRead = new CountDownLatch(2);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Outcome> a = workers.submit(
                () -> reserveAfterBothRead(sku, bothHaveRead));
            Future<Outcome> b = workers.submit(
                () -> reserveAfterBothRead(sku, bothHaveRead));

            // When: hai transaction đọc cùng version trước khi update.
            List<Outcome> outcomes = List.of(
                a.get(15, TimeUnit.SECONDS),
                b.get(15, TimeUnit.SECONDS));

            // Then: có đúng một commit và một optimistic conflict.
            assertThat(outcomes).containsExactlyInAnyOrder(
                Outcome.COMMITTED, Outcome.CONFLICT);

            Integer stock = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
            Long version = jdbc.queryForObject(
                "select version from inventory where sku = ?",
                Long.class, sku);

            assertThat(stock).isZero();
            assertThat(version).isEqualTo(1L);
        } finally {
            workers.shutdownNow();
            // Không xóa row khi transaction khác còn đang xử lý nó.
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker threads did not terminate");
            }
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }

    private Outcome reserveAfterBothRead(
            String sku, CountDownLatch bothHaveRead) {
        try {
            // Mỗi thread tự bắt đầu và kết thúc transaction riêng.
            new TransactionTemplate(transactionManager)
                .executeWithoutResult(status -> {
                    Inventory row = inventory.findById(sku).orElseThrow();

                    // Đồng bộ SAU khi đọc, TRƯỚC khi cập nhật.
                    bothHaveRead.countDown();
                    try {
                        if (!bothHaveRead.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Concurrency barrier timed out");
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                            "Interrupted during barrier", ex);
                    }

                    row.reserveOne();
                    inventory.flush(); // ép kiểm tra version khi ghi
                });

            return Outcome.COMMITTED;
        } catch (RuntimeException ex) {
            if (causedByOptimisticConflict(ex)) {
                return Outcome.CONFLICT;
            }
            throw ex; // lỗi hạ tầng/lỗi khác phải làm test FAIL
        }
    }

    private static boolean causedByOptimisticConflict(Throwable error) {
        for (Throwable x = error; x != null; x = x.getCause()) {
            if (x instanceof OptimisticLockingFailureException ||
                x instanceof OptimisticLockException) {
                return true;
            }
        }
        return false;
    }
}
~~~

**Ý nghĩa của phép thử:** cả hai nhánh lấy entity có cùng `version = 0` trước khi ghi; chúng cùng muốn trừ `1`. Dưới cấu hình/versioning JPA dự kiến, chỉ một nhánh có thể cập nhật version thành `1` rồi commit; nhánh còn lại gặp optimistic conflict và rollback. Sau khi cả hai kết thúc, tồn kho cuối cùng là `0` và version đã tăng đúng một lần.

Nếu thư viện chuyển exception thành kiểu khác, **không bắt mọi `RuntimeException` rồi gọi là conflict**; hãy xác định cause/SQLSTATE theo provider và báo FAIL khi không đúng loại. Đoạn test cũng không xác minh order/outbox hoặc HTTP status vì chúng không nằm trong ranh giới ví dụ; một test API–service–DB khác phải kiểm tra các hiệu ứng đó.

**Về tính xác định:** Barrier sau bước đọc loại bỏ nhiều nguồn không ổn định của test race. Tuy nhiên môi trường CI có thể tải rất cao; timeout `5`/`15` giây là giá trị minh họa cần điều chỉnh theo tài nguyên và SLA test. Test luôn cần timeout hữu hạn và log dữ liệu giúp chẩn đoán, không lặp vô hạn cho đến khi PASS.

## 11. Kiểm thử pessimistic locking không tự tạo deadlock trong test

Muốn chứng minh transaction B **chờ** transaction A đang giữ row lock, cần quản lý **mốc sau khi A đã lấy lock**:

1. A bắt đầu transaction, gọi repository `findBySkuForUpdate` và báo hiệu `lockAcquired`.
2. A chờ tín hiệu `releaseA` (có timeout hữu hạn), giữ transaction mở.
3. Sau `lockAcquired`, B bắt đầu transaction và cố lấy `PESSIMISTIC_WRITE` trên cùng SKU.
4. Dùng một dấu hiệu có thể quan sát để chứng minh B **chưa đi qua điểm lấy lock** trước khi A release; không lấy việc B đang chạy thread làm bằng chứng đã có lock.
5. Cho A commit, B tiếp tục đọc stock mới và từ chối nếu không đủ; kiểm tra cuối cùng chỉ một đơn hợp lệ.

~~~text
Thread A: BEGIN → SELECT FOR UPDATE → lockAcquired → [đợi] → COMMIT
Thread B:                           BEGIN → SELECT FOR UPDATE [chờ]
                                    chỉ sau A COMMIT mới vào vùng cập nhật
~~~

**Không** cho A đợi tín hiệu “B đã lấy được lock” mới commit, vì B không thể lấy lock trước khi A giải phóng nó — test sẽ tự tạo bế tắc. Có thể thiết kế một hook/barrier test-only ở phía sau repository call hoặc dùng synchronization rõ ràng quanh API; tránh mở rộng logic thử nghiệm này vào production nếu không cần.

Khi cần thử timeout, cấu hình lock timeout ngắn **cho transaction test đó** và assert loại lỗi tương ứng. Đừng dùng sleep vài trăm mili-giây rồi kết luận engine chắc chắn đang block: scheduler và tải CI không cho cam kết như vậy.

## 12. Retry, idempotency và báo lỗi ra API

### 12.1. Xung đột không nhất thiết là lỗi hệ thống `500`

Hai loại xung đột cần phân biệt:

- **Business conflict:** Khi đã có người đặt sản phẩm cuối, request sau không còn đủ hàng; theo hợp đồng có thể trả HTTP `409` hoặc mã lỗi chuyên biệt.
- **Transient concurrency conflict:** Transaction bị abort do version stale, deadlock hoặc serialization failure; ứng dụng có thể retry một số lần, **đọc lại dữ liệu** rồi quyết định thành công hay hết hàng.

Đừng trả `409` cho mọi exception database mà không phân loại. Lỗi kết nối, mất schema hoặc constraint khác cần điều tra; retry mù quáng có thể tăng tải và gây side effect trùng.

### 12.2. Retry phải bao quanh transaction trọn vẹn

Một mẫu triển khai hợp lý là tách service transactional khỏi lớp điều phối retry:

~~~java
@Service
public class ReservationFacade {
    private final ReservationWorker worker;

    public ReservationFacade(ReservationWorker worker) {
        this.worker = worker;
    }

    public ReserveResult reserve(String sku, String requestKey) {
        // Đây là skeleton minh họa; retry policy là của ứng dụng.
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                worker.reserveOnce(sku, requestKey);
                return ReserveResult.success();
            } catch (OptimisticLockingFailureException ex) {
                if (attempt == 3) {
                    return ReserveResult.conflict("CONCURRENT_UPDATE");
                }
                // Lần lặp tiếp gọi bean @Transactional, transaction MỚI.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

`ReserveResult` là kiểu kết quả **giả định** do ứng dụng định nghĩa. Skeleton chưa bao gồm policy backoff, retry budget và trường hợp optimistic exception không được Spring dịch sang kiểu đã bắt; cần bổ sung tại dự án thật. Đặc biệt, **không đặt vòng retry vào trong một transaction đã bị đánh dấu rollback-only**.

Nếu optimistic exception xuất hiện ở commit, lời gọi `worker.reserveOnce(...)` thông qua **Spring proxy** cho phép façade nhận lỗi ở ranh giới transaction. Nếu façade tự gọi method transactional cùng class qua `this`, advice có thể bị bỏ qua do self-invocation.

### 12.3. Idempotency là bắt buộc khi retry có side effect

Khi client không nhận được response, không thể suy từ timeout rằng transaction đã rollback. Client có thể retry sau khi server đã commit. Nếu hai request cùng `requestKey`, database cần unique constraint và code cần trả lại cùng kết quả hoặc áp dụng chính sách conflict đã công bố.

Trong ví dụ tạo đơn:

- `orders.request_key` duy nhất trong database.
- Inventory, order và outbox được ghi trong một transaction.
- Event có `eventId` và/hoặc correlation ID để consumer xử lý trùng an toàn.
- Retry sau optimistic conflict phải tạo **transaction mới**; retry sau timeout phải kiểm tra **thao tác có được commit trước đó chưa**.

Một lỗi khó phát hiện là “retry đặt hàng ba lần” trong khi mỗi lần gửi event ra Kafka **trước commit**. Cơ chế rollback database không thu hồi message đó; cần transactional outbox hoặc kiến trúc tương đương phù hợp.

## 13. Lỗi database, timeout và deadlock: phân loại để kiểm chứng

| Tín hiệu PostgreSQL | Ý nghĩa thường gặp | Điều nên kiểm chứng |
|---|---|---|
| `40001` | Serialization failure | Rollback, retry transaction có giới hạn và dữ liệu cuối nhất quán |
| `40P01` | Deadlock detected | Transaction bị abort, không còn dữ liệu commit dở; lock order/retry phù hợp |
| `55P03` | Lock not available (ví dụ `NOWAIT`/`lock_timeout`) | Client nhận outcome đúng policy; không treo vô hạn |
| `23505` | Unique violation | Idempotency/request key trùng được xử lý đúng hợp đồng |
| Optimistic lock exception của JPA/Spring | Update theo version stale, thường row count bằng 0 | Không commit hiệu ứng order/outbox của transaction thua |

SQLSTATE `57014` (query canceled) cũng có thể xuất hiện khi statement timeout; nên đọc nguyên nhân và SQLSTATE thật trước khi phân loại. Một số lỗi được bọc trong exception Spring/Hibernate khác nhau tùy driver/provider, vì vậy test nên tìm cause có căn cứ, không chỉ so sánh chuỗi thông báo.

### 13.1. Chẩn đoán deadlock

Nếu suite thường xuyên gặp deadlock:

1. Xác định các transaction cùng khóa những row nào và **thứ tự** khóa.
2. Quan sát query plan/index: tránh quét phạm vi row không cần thiết.
3. Giữ transaction ngắn; không chờ HTTP gateway/Kafka network trong vùng giữ lock khi có thể thiết kế khác.
4. Cân nhắc lock timeout/statement timeout theo ngân sách latency thực.
5. Với deadlock được phân loại retryable, retry **toàn bộ transaction**, bảo vệ bằng idempotency và giới hạn số lần.

Tăng timeout không sửa được deadlock do thiết kế thứ tự khóa xấu; nó chỉ có thể làm request chờ lâu hơn.

## 14. Từ test database đến test API, outbox và Kafka

Một test ở phần 10 chỉ chứng minh cơ chế `@Version` của database/JPA. Để hoàn tất yêu cầu nghiệp vụ “không bán quá tồn”, cần test ở ranh giới rộng hơn:

~~~gherkin
Scenario: Hai khách hàng tranh sản phẩm cuối cùng
  Given một SKU có available = 1
    And hai request key A, B chưa có đơn
  When hai client cùng POST /orders, mỗi client đặt quantity = 1
  Then tổng số đơn đã commit thành công có quantity = 1
    And tồn kho còn 0 và không âm
    And chỉ có outbox event thuộc đơn đã commit
    And request thua nhận phản hồi theo hợp đồng conflict/retry
    And retry cùng request key không tạo hiệu ứng nghiệp vụ thứ hai
~~~

Nếu dùng `MockMvc` trong hai thread, cần hiểu transaction của mỗi request có nằm trên thread nào và các fixture đã **commit trước** hai lời gọi. Với `@SpringBootTest(RANDOM_PORT)`, request chạy trên server thread; test-managed transaction của client thread không tự rollback request. Không nên đánh dấu test này `@Transactional` với kỳ vọng nó sẽ cleanup mọi side effect.

### Ma trận phép thử tối thiểu

| ID | Kỹ thuật / đầu vào | Oracle đáng tin | Boundary |
|---|---|---|---|
| TX-01 | Hai transaction cùng đọc version cũ | Một commit, một optimistic conflict, version tăng một lần | JPA + PostgreSQL |
| TX-02 | Hai transaction cùng cố giữ row lock | B chờ/timeout đúng policy; không bán quá tồn | JPA pessimistic lock + DB |
| TX-03 | Hai update có điều kiện tranh stock=1 | Một affected row=1, lần còn lại=0 | JDBC + PostgreSQL |
| TX-04 | Lỗi sau khi giảm tồn nhưng trước khi ghi outbox | Không commit thay đổi inventory/order một phần | Service transaction + PostgreSQL |
| TX-05 | Hai request cùng idempotency key | Một đơn logic; không trừ stock hoặc phát event thêm | API + service + DB |
| TX-06 | Publisher retry sau commit | Outbox/event bền vững và delivery đúng theo policy | Publisher + Kafka Testcontainers |
| TX-07 | Consumer nhận cùng `eventId` hai lần | Chỉ một side effect nghiệp vụ | Kafka consumer + downstream DB |

**Đừng gom mọi hàng vào một E2E test khổng lồ.** Từng bài có mục tiêu quan sát riêng. Mất event ở broker không chứng minh row locking sai, cũng như row locking đúng không chứng minh consumer idempotent.

## 15. Dữ liệu và CI: tránh false positive, flaky test

### 15.1. Fixture và môi trường

- Tạo SKU/request key riêng cho **mỗi kịch bản**, nhưng hai nhánh cạnh tranh trong cùng kịch bản phải dùng **chung một row SKU**.
- Seed fixture trong transaction đã commit trước khi khởi chạy thread/request.
- Query trạng thái sau khi các transaction đã hoàn tất bằng kết nối/transaction độc lập.
- Cleanup theo owner và đúng thứ tự FK; tránh `TRUNCATE` bảng dùng chung trong suite chạy song song.
- Dùng PostgreSQL Testcontainers cùng dialect và constraint với production; pin image version theo chính sách, chạy migration thật.
- Không đặt kỳ vọng `@Transactional` trên test sẽ rollback request ở HTTP thread khác hoặc side effect Kafka.

### 15.2. Đồng bộ và tài nguyên

- Barrier có ý nghĩa: đọc cùng version trước khi update cho optimistic; A lấy lock trước rồi mới cho B cạnh tranh đối với pessimistic.
- Timeout hữu hạn cho latch, `Future.get`, lock wait và các probe bất đồng bộ; khi timeout, log mốc và key đang chờ.
- Dọn `ExecutorService` trong `finally`, không để thread treo làm chậm những test tiếp theo.
- Tránh chạy quá nhiều test Kafka/PostgreSQL đồng thời trên runner thiếu RAM/connection pool.
- Không “chữa flaky” bằng việc retry lại test cho đến khi xanh, vì có thể che lỗi race thật.

### 15.3. Những assertion dễ sai

| Assertion tưởng đúng | Vì sao chưa đủ | Assertion nên bổ sung |
|---|---|---|
| `available == 0` | Hai order có thể cùng được tạo từ một stock=1 | Tổng order đã commit và tổng quantity hợp lệ |
| `verify(repo).save(...)` | Chỉ chứng minh lời gọi mock | Query DB sau commit và version/row count |
| `Thread.sleep(100)` | Không chứng minh transaction đã overlap | Barrier hoặc hook đúng mốc cạnh tranh |
| `AopUtils.isAopProxy(service)` | Có proxy không đồng nghĩa rollback xảy ra | Test lỗi có chủ đích và query DB thật |
| `count(orders) == 1` trên toàn DB | Dữ liệu từ test khác có thể tác động | Query theo SKU và key của test |
| `producer.send() returned` | Chưa chứng minh consumer đã xử lý | Consumer/probe và side effect theo event ID |
| “Không có payment ngay sau lỗi” | Consumer có thể ghi muộn | Đợi mốc xử lý hoàn tất rồi kiểm tra theo hợp đồng |

## 16. Bài tập thực hành

### Bài tập A — Chọn kỹ thuật khóa

Hãy chọn hướng xử lý và giải thích lý do:

1. **Sản phẩm rất ít người mua:** inventory update không thường xuyên, yêu cầu tránh lost update.
2. **Vé sự kiện khan hiếm:** nhiều request tranh cùng row, transaction đọc–quyết định–ghi ngắn.
3. **Số dư ví điện tử trên một row:** cần trừ tiền nếu đủ số dư; muốn cập nhật nguyên tử.
4. **Nhiều dòng đặt chỗ tạo thành một bất biến tổng:** mỗi transaction sửa các dòng khác nhau.
5. **Worker rút job từ hàng đợi:** worker nên bỏ qua job đang được worker khác giữ lock.

**Gợi ý:**

- (1) `@Version` thường là lựa chọn thuận tiện; test conflict và retry policy.
- (2) `PESSIMISTIC_WRITE` hoặc conditional `UPDATE` có thể phù hợp; cân nhắc lock wait/throughput.
- (3) Conditional `UPDATE ... WHERE balance >= amount`, kiểm tra affected rows và transaction ghi ledger cùng lúc.
- (4) Một `@Version` riêng từng row có thể không đủ; xem xét constraint, khóa tài nguyên chung hoặc `SERIALIZABLE` cùng retry.
- (5) `FOR UPDATE SKIP LOCKED` có thể phù hợp queue workers, nhưng cần test fairness, starvation và retry job; không dùng nó như một lời giải chung cho inventory.

### Bài tập B — Sửa một concurrency test sai

Cho test:

~~~java
service.reserveOne("BOOK-123");
service.reserveOne("BOOK-123");
assertThat(inventory.available("BOOK-123")).isEqualTo(0);
~~~

Hãy chỉ ra ít nhất ba vấn đề nếu mục tiêu là kiểm tra overselling: hai lời gọi **tuần tự**, không có fixture stock/owner rõ, không xác minh order/outbox hoặc số request thành công, không kiểm chứng cơ chế conflict/rollback và có thể đọc trạng thái chưa commit.

Viết lại Given stock=1, tạo hai transaction thật, dùng barrier hợp lý rồi assert bất biến tổng. Nếu test optimistic conflict của repository, đặt barrier **sau khi cả hai đọc**. Nếu test pessimistic lock, đặt mốc **sau khi A lấy lock**, không chờ B lấy được lock trước khi release A.

### Bài tập C — Xác định ranh giới retry

Một client nhận timeout sau `POST /orders`, gửi lại cùng `requestKey`. Ở server, transaction đầu có thể đã commit order/outbox. Hãy thiết kế:

1. Unique constraint của `requestKey`.
2. Chính sách server trả kết quả khi request key đã tồn tại với cùng payload so với payload khác.
3. Điều kiện không trừ inventory lần thứ hai.
4. Event/correlation ID cho consumer idempotent.
5. Test chờ đủ mốc commit và xác minh **một hiệu ứng nghiệp vụ**, không chỉ một số lần HTTP call.

### Checklist tự đánh giá

- [ ] Tôi nêu được bất biến cần bảo vệ, không chỉ trạng thái một row.
- [ ] Tôi phân biệt `@Version` với `FOR UPDATE` và conditional `UPDATE`.
- [ ] Tôi biết optimistic conflict có thể xuất hiện ở flush/commit.
- [ ] Tôi không retry trong transaction đã rollback-only.
- [ ] Tôi xử lý deadlock/lock timeout bằng retry budget và kết quả lỗi phù hợp.
- [ ] Tôi dùng PostgreSQL thật và hai transaction độc lập cho concurrency test.
- [ ] Tôi đặt barrier tại mốc có ý nghĩa, không phụ thuộc `Thread.sleep`.
- [ ] Tôi assert trạng thái **sau commit**, kiểm tra cả order, inventory và outbox theo phạm vi.
- [ ] Fixture có key riêng, cleanup theo owner, không làm nhiễm CI.
- [ ] Tôi không đánh đồng commit của DB với publish hoặc process Kafka.

## 17. Tổng kết

**Optimistic locking** phát hiện cập nhật dựa trên version cũ và buộc transaction thua phải rollback hoặc retry có kiểm soát. **Pessimistic locking** giữ row lock trước khi đọc–quyết định–ghi, đổi xung đột thành thời gian chờ, timeout hoặc deadlock có thể cần xử lý. Với bất biến đơn giản trên một row, **SQL cập nhật có điều kiện** là phương án mạnh và gọn; với bất biến liên row, còn phải xét constraint và isolation level. Trong integration test, điều quyết định không phải gọi method tên “lock”, mà là **chứng minh bằng hai transaction thật và trạng thái đã commit** rằng không có lost update, không bán quá tồn, order/outbox được rollback nguyên tử và retry không nhân đôi hiệu ứng. Kết hợp Spring TestContext, JUnit, PostgreSQL Testcontainers và fixture cô lập giúp các bằng chứng đó tái lập được trong CI.
