# Phát hiện deadlock, timeout chờ tài nguyên và rò rỉ

## Mục tiêu học tập

Một API đặt hàng chạy tốt khi gọi từng request, nhưng khi hai khách hàng sửa cùng một đơn hàng, request A giữ lock của bản ghi `orders` rồi chờ `inventory`, còn request B giữ `inventory` rồi chờ `orders`. PostgreSQL phát hiện deadlock và hủy một transaction. Một lỗi khác trông tương tự: không có chu trình chờ nào, nhưng pool JDBC chỉ có bốn connection, trong khi mỗi request giữ một connection để chờ HTTP đối tác suốt 20 giây; request thứ năm timeout khi mượn connection. Ở tình huống thứ ba, mỗi lần parser ném exception, một response stream không được đóng; vài chục lần sau, HTTP client hết connection khả dụng.

Cả ba sự cố đều khiến ứng dụng “treo hoặc timeout”, nhưng **nguyên nhân, cách phát hiện và cách khắc phục khác nhau**. Nếu integration test chỉ assert HTTP `500`, `503` hoặc exception class, chúng ta chưa chứng minh khả năng phục hồi hay tính toàn vẹn tài nguyên.

Bài **Phát hiện deadlock, timeout chờ tài nguyên và rò rỉ** thuộc chương **Đồng thời và tài nguyên** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi của module: thiết kế kiểm thử tích hợp xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài, dùng JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

Sau bài này, bạn có thể:

1. Phân biệt **deadlock thật**, **lock contention**, **starvation**, **timeout**, **pool exhaustion**, **livelock** và **connection/resource leak**.
2. Vẽ wait-for graph và định vị vòng chờ ở Java locks, PostgreSQL row locks hoặc chuỗi phụ thuộc executor/future.
3. Tạo tái hiện đồng thời **có kiểm soát** bằng `CountDownLatch`, `CyclicBarrier`, `Future`, `Clock`, bounded waits thay vì hy vọng race xảy ra.
4. Chạy PostgreSQL Testcontainers để kiểm `40P01` deadlock, `55P03` lock timeout, `57014` statement timeout, đồng thời phân biệt lỗi mượn Hikari connection.
5. Đọc `ThreadMXBean`, thread dumps, HikariCP MXBean, `pg_stat_activity` và `pg_locks` như những nguồn chứng cứ bổ sung.
6. Kiểm nhánh lỗi có **rollback, connection release, stream close, executor drain** và không tạo double effect sau retry.
7. Thiết kế test chống deadlock, giới hạn thứ tự lock, timeouts ở nhiều tầng và cleanup tài nguyên đúng owner.
8. Cô lập test thread, database, broker, HTTP giả lập và background worker để test chạy lặp lại trong CI.

## 1. Từ triệu chứng đến cơ chế gây nghẽn

Đừng coi một thời gian chờ dài là bằng chứng deadlock. Đầu tiên phải hỏi: **thread/transaction nào đang sở hữu tài nguyên gì, và đang chờ ai?**

| Hiện tượng | Cơ chế | Có vòng chờ bắt buộc? | Dấu hiệu |
| --- | --- | --- | --- |
| **Deadlock** | Nhiều participants giữ tài nguyên và chờ vòng tròn nhau | Có | Java deadlock dump; PostgreSQL `40P01` |
| **Lock contention** | Một request chờ lock do request khác giữ | Không | Wait event = Lock; hoàn tất khi owner nhả |
| **Lock timeout** | Chờ lock quá thời hạn | Không | PostgreSQL `55P03` khi `lock_timeout` hết hạn |
| **Statement timeout** | Câu SQL chạy/chờ quá thời hạn | Không | PostgreSQL `57014` do `statement_timeout` |
| **Pool exhaustion** | Không có connection rảnh để cấp | Không | Hikari active/max cao, waiting tăng, borrow timeout |
| **Resource leak** | Tài nguyên mượn không được trả trong một nhánh | Không | Borrowed/leased tăng sau mỗi failure |
| **Starvation** | Work hợp lệ mãi không được cấp CPU/thread/lock | Không nhất thiết | Queue backlog, priority/scheduling bất công |
| **Thread-pool starvation deadlock** | Task A chờ Future B nhưng B nằm trong queue của chính pool đã hết worker | Chu trình phụ thuộc công việc, không nhất thiết ở monitor graph | Future không xong, thread dump kiểu WAITING |
| **Livelock** | Workers vẫn hoạt động nhưng thay nhau retry/rollback mà không tiến triển | Không nhất thiết | Retry count cao, throughput bằng 0 |
| **Network timeout** | Socket/remote không đáp ứng trong deadline | Không | Connect/read/request timeout, downstream faults |

Deadlock là một loại lỗi đồng thời cụ thể. Pool thiếu connection có thể làm **nhiều thread cùng WAITING** nhưng không tạo wait-for cycle. Ngược lại, deadlock database xảy ra giữa **database sessions/transactions**; Java `ThreadMXBean` không thể phát hiện trực tiếp vòng lock nội bộ PostgreSQL.

### Chia ba câu hỏi chẩn đoán

- **Ai đang chờ?** Java thread, JDBC transaction, HTTP caller, Kafka consumer hay scheduler?
- **Chờ cái gì?** Monitor/`ReentrantLock`, row lock, connection slot, socket response, Future, semaphore hay queue?
- **Thời hạn và chủ sở hữu?** Có deadline/timeout nào; khi failure xảy ra, tài nguyên được thả/rollback bởi thành phần nào?

Một integration test tốt trả lời cả ba bằng chứng: trạng thái, thời gian và hiệu ứng phụ.

## 2. Mô hình wait-for graph

Nếu transaction A đang giữ lock trên row X và chờ row Y, trong khi transaction B giữ Y và chờ X, đồ thị có chu trình:

~~~mermaid
flowchart LR
    A["Transaction A"] -->|"waits for lock Y"| B["Transaction B owns Y"]
    B -->|"waits for lock X"| A
~~~

Với wait-for graph, cạnh `A → B` nghĩa là A đang đợi một resource do B giữ. **Một chu trình là điều kiện trung tâm** để nhận diện deadlock trong mô hình tài nguyên lock độc quyền. Các mô hình phức tạp hơn có shared/exclusive lock, semaphore capacity, worker scheduling hoặc multi-instance resources; chỉ nhìn một log WAITING không đủ vẽ đủ đồ thị.

### Khác biệt với chờ tuyến tính

~~~mermaid
flowchart LR
    C["Transaction C đang chờ X"] --> D["Transaction D giữ X"]
    D --> E["Đang xử lý và sẽ commit"]
~~~

Không có vòng chờ. C có thể gặp lock timeout nếu D giữ quá lâu, nhưng tăng `deadlock_timeout` hay đổi thứ tự lock không chắc giải quyết tình trạng D chậm.

### Bốn điều kiện cổ điển thường dẫn đến deadlock

1. **Mutual exclusion:** tài nguyên không chia sẻ được.
2. **Hold and wait:** participant giữ một lock trong khi chờ lock khác.
3. **No preemption:** lock không thể tùy ý bị tước mà không có cơ chế hủy/rollback.
4. **Circular wait:** tồn tại chu trình chờ.

Trong ứng dụng thực, giải pháp có thể là thứ tự lock nhất quán, lock ngắn hơn, timeout + retry có giới hạn, transaction rollback, hoặc thiết kế không giữ nhiều locks cùng lúc. Chỉ “tăng timeout” không phá được một chu trình deadlock thật.

## 3. Case study: hai request cập nhật đơn và kho

Giả sử service có thao tác “giữ hàng và cập nhật trạng thái đơn” qua PostgreSQL:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    state VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE inventory (
    sku BIGINT PRIMARY KEY,
    available INTEGER NOT NULL,
    CHECK (available >= 0)
);

INSERT INTO orders(id, state) VALUES
    (101, 'PENDING'), (102, 'PENDING');

INSERT INTO inventory(sku, available) VALUES
    (501, 10), (502, 10);
~~~

Một implementation thiếu quy tắc lock:

~~~text
Request A:
  BEGIN
  UPDATE orders WHERE id=101         (giữ lock order-101)
  UPDATE inventory WHERE sku=501      (chờ inventory-501)

Request B:
  BEGIN
  UPDATE inventory WHERE sku=501      (giữ lock inventory-501)
  UPDATE orders WHERE id=101          (chờ order-101)
~~~

Nếu hai transactions thực sự đạt các điểm này đồng thời, có chu trình. Trong PostgreSQL, detector thường hủy **một** transaction với SQLSTATE `40P01`, nhờ đó transaction khác có thể tiến tiếp khi lock được nhả. Không được giả định “A luôn là nạn nhân”: lịch thread, session state và thời điểm detector chạy có thể khiến A hoặc B bị abort.

### Bất biến nghiệp vụ sau deadlock

- Không có trạng thái “đơn đã xác nhận nhưng tồn kho chưa trừ” do một transaction rollback nửa vời.
- Mỗi transaction fail rollback **toàn bộ** thao tác của nó.
- Retry (nếu có) chạy lại **toàn transaction logic**, không chỉ câu SQL cuối, và có idempotency key đối với side effects ngoài database.
- Connection của transaction nạn nhân được trả về pool sau rollback.
- Một request hợp lệ chạy sau đó vẫn hoàn tất.
- Không có worker background nào vẫn giữ/đọc fixture sau khi test cleanup.

## 4. Ma trận nguồn lực và phép đo

| Tầng | Resource | Telemetry trực tiếp | Telemetry bổ trợ |
| --- | --- | --- | --- |
| JVM | Monitor/ownable synchronizer | `ThreadMXBean.findDeadlockedThreads()`, thread dump | Stack traces, lock owner ID |
| Executor | Worker slots, task queue | Active count, queue size, submitted/completed | Future state, task age |
| PostgreSQL | Row/table/advisory locks | `pg_locks`, `pg_blocking_pids()` | `pg_stat_activity`, SQLSTATE |
| HikariCP | JDBC connection leases | Active, idle, total, threads awaiting | Acquisition timeouts, usage duration |
| HTTP client | HTTP socket/response stream | Leased/available per client pool | Retry count, request completion |
| R2DBC | Reactive connection leases | Provider pool acquired/pending | Subscription/disposal metrics |
| Kafka | Consumer thread, partition, offset | Consumer group assignments/lag | Retry/DLT/outbox state |
| File/object storage | Streams, upload sessions | Open handles, incomplete multipart uploads | Orphan objects, cleanup jobs |
| Distributed lock/lease | Ownership token, TTL | Lock/lease rows, heartbeat | Expired owner, fencing check |

Đừng kết luận “không leak” từ một metric duy nhất. Ví dụ Hikari active trở về zero nhưng HTTP response body vẫn đang leased; hoặc Java threads không còn WAITING nhưng PostgreSQL session `idle in transaction` vẫn giữ locks.

## 5. Mục tiêu test: phát hiện, khôi phục và không gây nhiễm

Hãy tách ba loại test:

1. **Reproduction test:** tạo một deadlock hoặc timeout xác định và xác minh classifier/error path phát hiện đúng loại.
2. **Recovery test:** sau khi một attempt lỗi, transaction rollback, resource release và request khác thành công.
3. **Prevention regression test:** với thứ tự lock/thiết kế đã sửa, chạy kịch bản contention giống nhau và chứng minh không còn vòng chờ, invariants vẫn đúng.

Một test cố tình tạo `40P01` không phải bằng chứng production đã hết deadlock. Ngược lại, test prevention chỉ chạy một lần và không thấy `40P01` không đủ để kết luận không thể có race. Cần **đồng bộ điểm tranh lock**, xác minh có concurrency thật và bao phủ những đường cập nhật liên quan.

### Bảng quyết định test

| Câu hỏi | Nếu “có” | Nếu “không” |
| --- | --- | --- |
| Test có tạo cạnh tranh lock thật? | Dùng latches/barriers, PostgreSQL thật | Unit test workflow trước |
| Có cần quan sát SQLSTATE? | Dùng JDBC/PG Testcontainers | Mock exception đủ cho mapping unit |
| Có dùng Spring transaction? | Test proxy + commit/rollback boundary | Test manual JDBC owner |
| Có external side effect? | Kiểm idempotency/reconciliation | DB invariant thường đủ |
| Có worker async? | Đợi future/job terminal và quiescence | Synchronous assertion đơn giản |
| Dùng connection pool thật? | Hikari telemetry và liveness | Không tuyên bố pool leak-free |
| Có thể hủy task khi timeout? | Cleanup interrupt/finally rõ | Tách process/test sandbox cho deadlock khó ngắt |

## 6. Định nghĩa timeout theo tầng, không đặt một con số duy nhất

| Timeout | Bảo vệ cái gì? | Ví dụ lỗi | Điều không tự bảo đảm |
| --- | --- | --- | --- |
| HTTP inbound/request deadline | Thời gian client chờ | Gateway 504/client disconnect | Transaction downstream đã dừng |
| HTTP connect timeout | Thiết lập TCP/TLS | ConnectionRefused/ConnectTimeout | Đọc response đúng hạn |
| HTTP response/read timeout | Chờ response/body | SocketTimeoutException | Retry budget tổng |
| Business overall deadline | Tổng các bước, retry/backoff | Business timeout | External operation đã rollback |
| Hikari connection timeout | Thời gian chờ mượn JDBC connection | SQLTransientConnectionException | DB query/lock timeout |
| JDBC/driver socket timeout | Network tới PostgreSQL | I/O error/connection lost | Lock wait chính xác |
| PostgreSQL `lock_timeout` | Chờ **mỗi lần lấy lock** | SQLSTATE `55P03` | Query CPU/IO nặng |
| PostgreSQL `statement_timeout` | Thời hạn statement | SQLSTATE `57014` | Thời hạn cả workflow multi-statement |
| PostgreSQL `deadlock_timeout` | Độ trễ trước khi kiểm tra deadlock | Sau đó có thể `40P01` | Không phải lock wait budget |
| Java `tryLock(timeout)` | Chờ lấy một lock | trả false/timeout | Mọi external side effect |
| `Future.get(timeout)` | Thời gian caller chờ kết quả | TimeoutException | Task đã bị cancel |
| Kafka consumer poll/processing deadline | Partition liveness và retry | Rebalance/lag | DB/network calls đã stop |
| Lease/TTL | Quyền sở hữu một job/lock | Stale owner | Side effect không xảy ra hai lần |

### SQLSTATE phải được phân biệt

- `40P01`: PostgreSQL `deadlock_detected`.
- `55P03`: `lock_not_available`, thường gặp khi `lock_timeout` hoặc `NOWAIT` không lấy được lock.
- `57014`: `query_canceled`, có thể do `statement_timeout` hoặc cancel statement; cần thêm context để biết nguyên nhân.
- `40001`: `serialization_failure` của transaction isolation `SERIALIZABLE` hoặc cạnh tranh serialization, **khác** deadlock `40P01`.
- Hikari acquisition timeout thường xuất hiện dưới dạng client-side exception; **không có PostgreSQL SQLSTATE “chờ Hikari pool”** tương đương.

Khi dùng Spring `DataAccessException`, vendor SQLSTATE có thể nằm trong cause chain, không nhất thiết là exception top-level; test helper cần đi qua các nested causes theo cách an toàn.

## 7. Thiết kế PostgreSQL fixture chuyên để tranh lock

Dùng một bảng độc lập với nghiệp vụ nếu mục tiêu trước hết là tái hiện DB lock behavior:

~~~sql
CREATE TABLE lock_probe (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);

INSERT INTO lock_probe(id, value)
VALUES (1, 0), (2, 0);
~~~

Hai transactions A/B sẽ:

~~~text
A: BEGIN, UPDATE lock_probe id=1, barrier, UPDATE id=2
B: BEGIN, UPDATE lock_probe id=2, barrier, UPDATE id=1
~~~

**Bằng chứng đủ mạnh cho deadlock test:**

- Mỗi transaction có connection/transaction riêng.
- Mỗi transaction đã lấy row lock thứ nhất **trước barrier**.
- Barriers chỉ thả sau khi cả hai đã sẵn sàng.
- Second UPDATE của mỗi transaction chờ row do transaction còn lại giữ.
- PostgreSQL trả **ít nhất một** exception `40P01`; transaction còn lại có thể chạy tiếp.
- Cả hai transaction kết thúc/rollback trong `finally`, không giữ test DB state.
- Hikari active trở về baseline, không có test-owned pending locks.
- Một query mới có thể chạy sau sự cố.

Không dùng `@Transactional` trên **test method** để tạo hai transactions: transaction của test thread không tự bao worker threads, còn rollback test có thể giữ lock lâu ngoài ý muốn. Chủ động tạo hai JDBC connections hoặc dùng hai Spring beans có `REQUIRES_NEW` chạy trên hai threads rõ ràng.

## 8. JUnit 5 + PostgreSQL Testcontainers + HikariCP

Ví dụ cấu hình cho nhóm test thuộc stack Spring Boot 3.1+, Java 17+, PostgreSQL driver, JUnit 5, Testcontainers:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=5",
    "spring.datasource.hikari.minimum-idle=1",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.jobs.scheduler.enabled=false"
})
class DatabaseContentionIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired HikariDataSource dataSource;
    @Autowired JdbcTemplate jdbc;

    // @BeforeEach: reset lock_probe(1,2) sau khi
    // không còn worker/transaction từ test trước.
    // @Test: các ví dụ tiếp theo.
}
~~~

Trong dự án thật, phải có Flyway/Liquibase migration tạo `lock_probe` hoặc migration test tương đương cho bài test này; không tạo bảng trong shared production schema. `@ServiceConnection` nối PostgreSQL khi Boot version hỗ trợ, không hardcode cổng. Bật scheduler false nếu có `@Scheduled` để một worker khác không chạm fixture. Khi chạy parallel, cần database/schema namespace riêng hoặc khóa việc chạy đồng thời những test sử dụng cùng row IDs.

### Vì sao max pool size 5?

Deadlock test mượn hai connections riêng. Test thread có thể mượn một connection thứ ba để kiểm state, Spring health check/observability có thể phát sinh mượn khác. Nếu pool chỉ có một connection, hai tasks sẽ không thể cùng giữ hai row locks; lỗi sẽ là **Hikari pool timeout**, không phải DB deadlock. Bài test pool exhaustion ở phần sau sử dụng **một pool khác có size nhỏ và owner riêng**.

### Không giữ observer connection khi assert “active = 0”

Nếu bạn gọi `jdbc.queryForObject(...)` bên trong Awaitility callback và ngay sau đó đo Hikari active, callback query có thể làm metric dao động. Tránh dùng active snapshot ở giữa JDBC call còn mở; đo sau method return, với deadline và environment cô lập.

## 9. Tái hiện PostgreSQL deadlock bằng barrier và transaction riêng

Mẫu test sau chạy hai công việc bằng **executor do test tạo**, không dùng Spring bean executor chia sẻ. Mỗi worker mượn một pooled connection rồi tự rollback trong `finally`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;

@Test
void detectsDeadlockAndBothConnectionsReturn()
        throws Exception {

    var pool = Executors.newFixedThreadPool(2);
    var firstLocks = new CountDownLatch(2);
    int baseline = dataSource.getHikariPoolMXBean()
        .getActiveConnections();

    Callable<String> a =
        () -> lockTwoRows(1, 2, firstLocks);

    Callable<String> b =
        () -> lockTwoRows(2, 1, firstLocks);

    try {
        Future<String> resultA = pool.submit(a);
        Future<String> resultB = pool.submit(b);

        String aState = resultA.get(15, TimeUnit.SECONDS);
        String bState = resultB.get(15, TimeUnit.SECONDS);

        assertThat(List.of(aState, bState))
            .contains("40P01");

        awaitPoolActiveBaseline(dataSource, baseline);
        assertThat(jdbc.queryForObject(
            "SELECT 1", Integer.class)).isEqualTo(1);

    } finally {
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS)).isTrue();
    }
}

private String lockTwoRows(
        int first, int second,
        CountDownLatch firstLocks) throws Exception {

    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try {
            // Nới budget hơn deadlock detection time.
            try (Statement setup = c.createStatement()) {
                setup.execute(
                    "SET LOCAL lock_timeout = '5s'");
                setup.execute(
                    "SET LOCAL statement_timeout = '8s'");
            }

            try (var stmt = c.prepareStatement(
                    "UPDATE lock_probe SET value = value + 1 "
                    + "WHERE id = ?")) {
                stmt.setInt(1, first);
                stmt.executeUpdate();
                firstLocks.countDown();

                if (!firstLocks.await(
                        5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                        "Both first row locks not acquired");
                }

                stmt.setInt(1, second);
                stmt.executeUpdate();
                return "NO_ERROR";
            } catch (SQLException sql) {
                return sql.getSQLState();
            }

        } finally {
            // Cả success và deadlock victim đều rollback:
            // fixture không bị cập nhật lẫn nhau.
            c.rollback();
        }
    }
}
~~~

`awaitPoolActiveBaseline` là helper được mô tả ở phần metric bên dưới, dùng Awaitility và pool cô lập. Hai futures trả `"40P01"` hoặc `"NO_ERROR"`, và tùy scheduling một transaction có thể được hủy, transaction kia chạy tiếp sau khi lock của nạn nhân được giải phóng. Nếu `"55P03"`/`"57014"` xuất hiện thay vì `"40P01"`, hãy kiểm `deadlock_timeout`/budgets và xác nhận **hai first locks thực sự được giữ đồng thời**.

### Vì sao cần `finally` dù `get(15s)` đã timeout?

Nếu caller `Future.get` timeout, **worker có thể vẫn chạy** và giữ lock/connection. `shutdownNow` gửi interrupt không bảo đảm JDBC driver tự ngắt query. Cần `statement_timeout`, connection close/rollback trong worker và bounded termination. Khi không kết thúc sau deadline, **fail với diagnostics**, không xóa fixture ngay hoặc dừng shared PostgreSQL container khiến các test khác đổ theo.

### Một lỗi thiết kế cần tránh

Đặt lệnh `UPDATE` đầu tiên **trước** khi transaction bắt đầu, hoặc dùng `autoCommit=true`: row lock được thả khi statement commit, nên hai workers không còn hold-and-wait; test sẽ không tạo deadlock. Đặt barrier sau khi đã update trong transaction chưa commit là điều kiện then chốt.

## 10. Lock timeout không phải deadlock: tái hiện riêng

Khi một transaction giữ lock lâu còn transaction khác chỉ chờ, **không có vòng chờ**. Chỉ cần một row:

1. A mở transaction, `UPDATE lock_probe id=1`, giữ connection và lock.
2. B dùng connection khác, `SET LOCAL lock_timeout='200ms'` rồi `UPDATE id=1`.
3. B nhận SQLSTATE `55P03`.
4. A rollback/commit ở `finally`.
5. Pool trở baseline; request/query tiếp theo thành công.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Tx A
    participant B as Tx B
    participant D as PostgreSQL
    T->>A: Acquire row lock id=1
    A->>D: UPDATE id=1 (uncommitted)
    D-->>A: Lock acquired
    T->>B: UPDATE id=1, lock_timeout=200ms
    B->>D: Wait for id=1
    D-->>B: 55P03 lock_not_available
    T->>A: Rollback + close
    T->>B: Rollback + close
    T->>D: SELECT id=1
    D-->>T: Success
~~~

Test này không được assert `40P01`. Nó chứng minh lỗi chờ lock quá thời hạn, không phải deadlock. Nếu A giữ lock bằng cùng pool nhưng test thread vẫn còn trong `@Transactional`, hãy giới hạn scope rõ và tránh mang lock sang teardown.

### Dùng SET LOCAL đúng transaction

~~~sql
BEGIN;
SET LOCAL lock_timeout = '200ms';
UPDATE lock_probe SET value = value + 1 WHERE id = 1;
ROLLBACK;
~~~

`SET LOCAL` có phạm vi transaction; khi PostgreSQL hủy statement do timeout, transaction ở trạng thái aborted cho tới rollback. Trong Java test, đảm bảo `c.setAutoCommit(false)` trước `SET LOCAL` và `c.rollback()` sau exception; nếu không, connection trả pool trong trạng thái sai sẽ tạo test nhiễm.

## 11. Statement timeout và serialization failure

Một statement nặng hoặc bị block có thể vượt `statement_timeout`:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '250ms';
SELECT pg_sleep(2);
ROLLBACK;
~~~

Kỳ vọng lỗi SQLSTATE `57014` (`query_canceled`). Đây có thể là timeout, hoặc client gọi cancel; nếu test cần phân loại chính xác, chứng minh đã cấu hình `statement_timeout` và quan sát elapsed time/context chứ không đọc riêng code.

### SERIALIZABLE khác deadlock

Hai transactions ở isolation `SERIALIZABLE` có thể gặp `40001` `serialization_failure` mà không có deadlock wait-for cycle. Một ứng dụng cần retry **toàn transaction**, dữ liệu đầu vào/idempotency và external effects phải được xử lý phù hợp. Không map mọi `DataAccessException` thành một retry vô hạn.

| SQLSTATE | Ý nghĩa | Retry thường áp dụng? |
| --- | --- | --- |
| `40P01` | Deadlock detected | Có thể retry **toàn transaction** có giới hạn |
| `40001` | Serialization conflict | Thường retry toàn transaction |
| `55P03` | Lock not available/lock timeout | Cân nhắc retry/backoff theo context |
| `57014` | Query canceled / statement timeout | Phải xem timeout/cancellation policy |
| `23505` | Unique violation | Không tự động retry như transient deadlock |
| `08006` | Connection failure | Connection invalid, outcome có thể unknown |

Một request bên ngoài đã gửi email/payment trước khi transaction rollback **không được replay mù** khi retry `40P01`/`40001`. Dùng outbox/idempotency key và kiểm side effects riêng.

## 12. Java monitor deadlock và executor starvation khác nhau

### Lock ở Java

~~~java
Object left = new Object();
Object right = new Object();

// Thread A:
synchronized (left) {
    synchronized (right) {
        // ...
    }
}

// Thread B:
synchronized (right) {
    synchronized (left) {
        // ...
    }
}
~~~

Nếu cả hai giữ khóa đầu trước khi xin khóa thứ hai, chúng có thể deadlock JVM. Nhưng cách tạo **hai threads dùng synchronized rồi cố tình deadlock** trong cùng JUnit JVM thường **không thể hủy bằng interrupt**, vì thread đang BLOCKED khi vào `synchronized` không nhận interrupt để thoát monitor wait. Test đó có thể giữ thread mãi và phá CI.

**Không tạo một intentional synchronized deadlock không thể thu hồi trong test JVM dùng chung.** Nếu bắt buộc nghiên cứu, chạy trong process riêng và terminate process có deadline. Trong đa số bài test, dùng `ReentrantLock.lockInterruptibly()` hoặc fake lock graph để có thể cleanup.

### Executor starvation không xuất hiện như monitor deadlock

~~~java
// Một pool chỉ có 1 worker.
ExecutorService one = Executors.newFixedThreadPool(1);
Future<?> parent = one.submit(() -> {
    Future<?> child = one.submit(() -> "done");
    child.get(); // Chờ child, nhưng worker duy nhất đang bận parent.
});
~~~

Đoạn trên minh họa lỗi ý tưởng; lambda cần xử lý `InterruptedException`/`ExecutionException` để biên dịch thực. Parent bị block đợi child trong queue của chính pool; `ThreadMXBean.findDeadlockedThreads()` có thể trả null vì không có monitor/ownable synchronizer wait-for cycle mà detector nhận ra. Kiểm **queue depth, active workers, Future state, task dependencies**, và tránh blocking await bên trong cùng bounded executor.

Giải pháp: không block chờ Future được submit về chính pool thiếu worker, dùng compositional async hoặc đủ worker/các executor tách vai trò theo thiết kế. Tăng pool size vô hạn không phải cách sửa bền vững.
## 13. Phát hiện Java deadlock bằng ThreadMXBean

`java.lang.management.ThreadMXBean` có thể tìm các deadlocked JVM threads đang chờ **object monitors** hoặc **ownable synchronizers** như `ReentrantLock`, tùy khả năng JVM. Nó **không** tự nhìn được PostgreSQL locks hay dependency logic của một Future còn nằm trong task queue.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
    ManagementFactory.getThreadMXBean();

long[] ids = threads.findDeadlockedThreads();

if (ids != null) {
    ThreadInfo[] details =
        threads.getThreadInfo(ids, true, true);

    for (ThreadInfo detail : details) {
        System.err.println(detail.getThreadName()
            + " waits for " + detail.getLockName()
            + " owned by " + detail.getLockOwnerName());
    }
}
~~~

**Giới hạn:** `findDeadlockedThreads()` có thể không được JVM hỗ trợ theo tất cả capability; kiểm `isSynchronizerUsageSupported()` cho ownable synchronizers, hoặc dùng `findMonitorDeadlockedThreads()` khi chỉ xét monitor. `getThreadInfo` có thể trả `null` cho thread đã kết thúc; code production diagnostics cần lọc null và không log payload/secret trong stack.

### Tái hiện bằng ReentrantLock có thể hủy được

Để kiểm đường quan sát deadlock mà **không để lại thread bị block vĩnh viễn**, dùng `lockInterruptibly()`, barrier, sau đó interrupt một worker để phá vòng chờ. Đoạn JUnit minh họa:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;

@Test
void findsAndRecoversFromInterruptibleLockDeadlock()
        throws Exception {

    ThreadMXBean mx =
        ManagementFactory.getThreadMXBean();

    org.junit.jupiter.api.Assumptions.assumeTrue(
        mx.isSynchronizerUsageSupported());

    ReentrantLock left = new ReentrantLock();
    ReentrantLock right = new ReentrantLock();
    CountDownLatch bothFirstLocks = new CountDownLatch(2);
    AtomicReference<Thread> threadA = new AtomicReference<>();
    AtomicReference<Thread> threadB = new AtomicReference<>();
    ExecutorService ownedPool = Executors.newFixedThreadPool(2);

    try {
        Future<?> a = ownedPool.submit(
            () -> waitForOtherLock(
                left, right, bothFirstLocks, threadA));
        Future<?> b = ownedPool.submit(
            () -> waitForOtherLock(
                right, left, bothFirstLocks, threadB));

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                long[] deadlocked =
                    mx.findDeadlockedThreads();

                assertThat(deadlocked).isNotNull();
                assertThat(deadlocked)
                    .contains(
                        threadA.get().getId(),
                        threadB.get().getId());
            });

        // Giải phóng một participant và cho participant
        // còn lại tiến tiếp.
        threadA.get().interrupt();

        org.assertj.core.api.Assertions
            .assertThatThrownBy(
                () -> a.get(5, TimeUnit.SECONDS))
            .isInstanceOf(ExecutionException.class)
            .hasCauseInstanceOf(RuntimeException.class)
            .hasRootCauseInstanceOf(InterruptedException.class);

        b.get(5, TimeUnit.SECONDS);

    } finally {
        if (threadA.get() != null) threadA.get().interrupt();
        if (threadB.get() != null) threadB.get().interrupt();
        ownedPool.shutdownNow();
        assertThat(ownedPool.awaitTermination(
            5, TimeUnit.SECONDS)).isTrue();
    }
}

private static void waitForOtherLock(
        ReentrantLock first,
        ReentrantLock second,
        CountDownLatch bothFirstLocks,
        AtomicReference<Thread> ownThread) {

    ownThread.set(Thread.currentThread());
    try {
        first.lockInterruptibly();
        try {
            bothFirstLocks.countDown();
            if (!bothFirstLocks.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Barrier did not release");
            }

            second.lockInterruptibly();
            try {
                // Test không tạo business side effect.
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(interrupted);
    }
}
~~~

Trong mẫu chính, helper bắt `InterruptedException` và bọc nó trong `RuntimeException`. Vì vậy assertion kiểm cause trực tiếp là `RuntimeException` và root cause là `InterruptedException`. Một lựa chọn rõ ràng hơn là để helper khai báo `throws InterruptedException` rồi submit bằng `Callable<Void>`; khi đó `ExecutionException.getCause()` trực tiếp là `InterruptedException`, không phải lớp bọc. Helper thay thế:

~~~java
private static Void lockTwoInterruptibly(
        ReentrantLock first,
        ReentrantLock second,
        CountDownLatch both,
        AtomicReference<Thread> ownThread)
        throws InterruptedException {

    ownThread.set(Thread.currentThread());
    first.lockInterruptibly();
    try {
        both.countDown();
        if (!both.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timed out");
        }

        second.lockInterruptibly();
        try {
            return null;
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

Nếu dùng helper thay thế, submit bằng:

~~~java
Future<Void> a = ownedPool.submit(
    () -> lockTwoInterruptibly(
        left, right, bothFirstLocks, threadA));
Future<Void> b = ownedPool.submit(
    () -> lockTwoInterruptibly(
        right, left, bothFirstLocks, threadB));
~~~

Khi đó assertion cause trực tiếp là `InterruptedException`. Lựa chọn helper này cho code test thực để tránh hierarchy exception gây nhầm. Cả hai mẫu nhằm minh họa **test phải có cách thu hồi locks**, không tạo monitor deadlock bất tử trong worker pool của Spring. Nếu JVM không hỗ trợ monitor/synchronizer inspection, đây là test capability-specific, không tự suy rộng “không có deadlock”.

### ThreadMXBean còn thiếu gì?

Một worker có thể chờ `CountDownLatch.await()` hoặc `CompletableFuture.join()` vô hạn do producer khác không bao giờ submit task. Detector chưa chắc coi đó là ownable-synchronizer deadlock. Khi xử lý hung requests, luôn đi kèm **thread dump + queue/future dependency + DB wait graph**.

## 14. Đo PostgreSQL locks và blocking sessions đúng phạm vi

Trong môi trường test cô lập, dùng một observer connection để xem **PID nào chặn PID nào**:

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    query_start,
    xact_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY pid;
~~~

Ý nghĩa:

- `pg_blocking_pids(pid)` cho biết các backend mà PostgreSQL xem là đang chặn process đó theo lock manager; có thể gồm trường hợp concurrency phức tạp, không chỉ row lock.
- `wait_event_type = 'Lock'` cho thấy đang chờ lock, **không tự chứng minh deadlock**.
- `xact_start` kéo dài với `state='idle in transaction'` đáng xem xét vì transaction giữ locks khi không làm việc.
- `query_start`/`wait_event` giúp phân biệt query nặng, lock wait và I/O wait.

Khi cần chi tiết lock mode:

~~~sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid
FROM pg_stat_activity AS a
JOIN pg_locks AS l ON l.pid = a.pid
WHERE a.datname = current_database()
ORDER BY a.pid, l.granted, l.locktype;
~~~

**Không suy diễn row ID trực tiếp từ `pg_locks` trong mọi trường hợp.** PostgreSQL có cơ chế row-level locking và transaction ID waits; nhiều lock contention xuất hiện qua `transactionid`, không đơn giản là tuple row trong `pg_locks`. `pg_blocking_pids` thường là đường quan sát chính xác hơn để tìm blockers.

### Đảm bảo truy vấn telemetry không làm nhiễm test

Observer tạo chính một PostgreSQL session; lọc bằng `application_name` test, server-side PID hoặc tagging phù hợp, không dùng query thống kê của observer để assert “không có sessions nào tồn tại”. Hikari duy trì idle sessions là bình thường. Nếu dùng PgBouncer, một logical JDBC connection và backend PostgreSQL session không luôn 1:1.

### Khi phát hiện blocking kéo dài

Đừng vội chạy `pg_terminate_backend(pid)` trên DB chia sẻ. Trong test cô lập, ưu tiên rollback/close connection **do test sở hữu**, để `lock_timeout`/`statement_timeout` hữu hạn xử lý. Nếu cần terminate session phục vụ fault injection, xác minh PID thuộc đúng dedicated test process/fixture và quyền cho phép; không đem logic kill session vào production CI.

## 15. HikariCP: chờ mượn connection không phải PostgreSQL deadlock

Hikari quản lý một số connection vật lý tối đa. Khi tất cả đang được application mượn, request khác có thể đợi đến `connectionTimeout`.

~~~mermaid
flowchart LR
    R1["Request 1"] --> C1["JDBC connection 1"]
    R2["Request 2"] --> C2["JDBC connection 2"]
    R3["Request 3"] --> W["Waiting for connection"]
    C1 --> D["PostgreSQL"]
    C2 --> D
    W --> X["Hikari acquisition timeout nếu quá deadline"]
~~~

Hãy phân biệt:

- **Deadlock DB:** A và B đã có PostgreSQL connections, mỗi bên đang chờ lock, có thể nhận `40P01`.
- **Pool exhaustion:** request mới **chưa lấy được** connection; không có statement nào từ request đó chạy trong PostgreSQL.
- **Connection leak:** sau khi request kết thúc, connection vẫn active/leased; sau nhiều lần thất bại pool bị cạn.
- **Long transaction:** connection được giữ vì network call hoặc task chậm; cuối cùng có thể được trả, vẫn gây starvation khi tải cao.

### Quan sát Hikari MXBean

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

int active = pool.getActiveConnections();
int idle = pool.getIdleConnections();
int total = pool.getTotalConnections();
int awaiting = pool.getThreadsAwaitingConnection();
~~~

| Metric | Điều nói được | Điều không chứng minh |
| --- | --- | --- |
| Active | Connection đang được mượn | Bản thân active cao là leak |
| Idle | Connection đang nằm trong pool | Idle là leak |
| Total | Số connection vật lý do pool quản lý | Tất cả cần về 0 sau request |
| Threads awaiting | Thread đợi lấy connection | Đang xảy ra PostgreSQL deadlock |
| Connection timeout | Không lấy được connection đúng hạn | Query SQL có lỗi `40P01` |
| Leak detection warning | Borrowed time quá ngưỡng | Connection vĩnh viễn không được trả |

### Bounded helper chờ pool ổn định

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

static void awaitPoolActiveBaseline(
        HikariDataSource dataSource,
        int expectedActive) {

    await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var bean = dataSource.getHikariPoolMXBean();
            assertThat(bean.getActiveConnections())
                .isEqualTo(expectedActive);
            assertThat(bean.getThreadsAwaitingConnection())
                .isZero();
        });
}
~~~

Helper giả định pool riêng hoặc không có các background borrowers tùy thời điểm. Khi chạy health checks, scheduled jobs hoặc suite song song, exact active baseline có thể thay đổi hợp lệ; hãy cô lập context/nguồn background hoặc dùng borrow-tracking theo request ID thay vì tùy tiện tăng tolerance để test luôn xanh.

## 16. Test Hikari pool exhaustion theo cách không làm hỏng shared pool

Một test chứng minh pool timeout **không đồng nghĩa deadlock DB** nên dùng `HikariDataSource` riêng, được **test sở hữu và đóng** sau test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.SQLTransientConnectionException;
import java.util.UUID;

@Test
void borrowerTimesOutWhenAllSlotsAreHeld()
        throws Exception {

    HikariConfig config = new HikariConfig();
    config.setPoolName("pool-exhaustion-" + UUID.randomUUID());
    config.setJdbcUrl(postgres.getJdbcUrl());
    config.setUsername(postgres.getUsername());
    config.setPassword(postgres.getPassword());
    config.setMaximumPoolSize(2);
    config.setMinimumIdle(0);
    config.setConnectionTimeout(750);

    try (HikariDataSource tiny = new HikariDataSource(config);
         var one = tiny.getConnection();
         var two = tiny.getConnection()) {

        assertThat(
            tiny.getHikariPoolMXBean().getActiveConnections())
            .isEqualTo(2);

        assertThatThrownBy(tiny::getConnection)
            .isInstanceOf(SQLTransientConnectionException.class);
    }
}
~~~

Sau `try`, cả hai borrowed connections và test-owned pool được đóng. Trong HikariCP, acquisition timeout thường là `SQLTransientConnectionException`; test theo client/version thực. Tài nguyên Hikari ở đây là **riêng** và không ảnh hưởng Spring DataSource bean. Hikari yêu cầu `connectionTimeout` đủ lớn theo ngưỡng tối thiểu của version; 750 ms hợp lệ với các phiên bản hiện đại, nhưng cần kiểm thực tế.

### Negative control để chắc chắn metric đang đo đúng pool

~~~java
int baseline =
    dataSource.getHikariPoolMXBean()
        .getActiveConnections();

try (var borrowed = dataSource.getConnection()) {
    assertThat(
        dataSource.getHikariPoolMXBean()
            .getActiveConnections())
        .isGreaterThan(baseline);
}

awaitPoolActiveBaseline(dataSource, baseline);
~~~

Nếu “active” không tăng dù đã mượn đúng connection từ pool dự kiến, test có thể đang quan sát sai DataSource bean hoặc baseline bị nhiễm. Không tạo leak cố tình trong shared pool để test detector; dùng test-owned connection với `try-with-resources`.

## 17. Kết hợp lock timeout, Hikari timeout và HTTP timeout trong một request

Ví dụ service đặt chỗ gọi database và nhà cung cấp ngoài:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Booking Service
    participant H as Hikari pool
    participant D as PostgreSQL
    participant P as Remote Payment
    U->>S: POST /bookings
    S->>H: Borrow JDBC connection
    H->>D: SELECT FOR UPDATE order row
    D-->>S: Lock acquired
    S->>P: HTTP authorize (chậm)
    Note over S,H: Nếu transaction còn mở, JDBC connection có thể đang bị giữ
    P-->>S: Timeout / unknown outcome
    S->>D: Rollback
    S->>H: Release JDBC connection
    S-->>U: 503 / accepted pending reconciliation
~~~

**Khuyến nghị kiến trúc để test:** Tránh giữ row lock/transaction qua network call dài khi không yêu cầu atomic transaction. Tách thành:

1. Transaction ngắn tạo intent/version và commit.
2. HTTP request ngoài DB transaction có overall deadline và idempotency key.
3. Transaction ngắn lưu outcome bằng CAS/optimistic version.
4. Reconciliation/outbox khi HTTP outcome không rõ.

Nếu đối tác đã xử lý request nhưng response bị mất, rollback SQL không đảo ngược thanh toán. Test resilience phải kiểm cả **pool release** và **business idempotency**, không chỉ latency.

### Lỗi Hikari có thể che lỗi DB thực

Nếu pool size 1, request B không thể vào PostgreSQL để tranh row lock với A, nên test nhận Hikari timeout; nó **không** tái hiện deadlock SQL. Để test concurrency DB, pool max phải ≥ số transactions tham gia cộng chỗ cho instrumentation/test observer, và không có transaction của test thread giữ connection ngầm.

## 18. Giảm deadlock bằng thứ tự lock nhất quán

Cách phòng tránh rõ nhất khi workflow cập nhật nhiều rows là xác định **thứ tự toàn cục** của keys/loại tài nguyên.

Ví dụ khi chuyển tồn kho giữa hai SKU, luôn lock SKU nhỏ trước:

~~~java
@Transactional
public void transferStock(
        long sourceSku, long targetSku, int quantity) {

    long first = Math.min(sourceSku, targetSku);
    long second = Math.max(sourceSku, targetSku);

    inventoryRepository.lockForUpdate(first);

    if (second != first) {
        inventoryRepository.lockForUpdate(second);
    }

    // Kiểm invariants rồi update đúng source/target.
    inventoryRepository.transfer(
        sourceSku, targetSku, quantity);
}
~~~

`lockForUpdate`/`transfer` là repository methods cần triển khai bằng PostgreSQL row locking; đây là code minh họa trong Spring service, không phải API JPA sẵn có. **Bảo đảm mọi code path có thể lấy cùng locks đều tuân cùng thứ tự**; chỉ sửa một method trong khi listener khác lock ngược thứ tự vẫn có thể deadlock.

### Test không chỉ dùng `assert no exception`

Để kiểm thứ tự lock:

- Hai transfers A→B và B→A bắt đầu đồng thời tại barrier.
- Test instrument trước mỗi lock để xác minh thứ tự thực theo key.
- Cả hai requests kết thúc trong deadline; không có `40P01` trong case test.
- Số lượng tổng inventory bảo toàn, không âm, không lost update.
- Metadata/foreign effects chỉ commit theo winner, retry nếu có là bounded.
- Sau test, connection pool không còn leases từ các workers.
- Chạy nhiều deterministic schedules nếu có thể; một schedule không chứng minh mọi interleavings an toàn.

### Tránh lỗi chuyển đổi lock order khi dùng JPA

JPA dirty checking có thể phát SQL UPDATE lúc flush/commit theo thứ tự khác thứ tự setter Java. Nếu thứ tự khóa là critical, thực hiện explicit lock/acquisition bằng truy vấn `SELECT ... FOR UPDATE` có thứ tự xác định hoặc kiểm SQL log thực. Không lấy việc sort IDs trong collection làm bằng chứng driver/Hibernate sẽ lock đúng trình tự nếu ORM tự flush khác đi.

## 19. Retry deadlock an toàn: toàn transaction, bounded, idempotent

PostgreSQL có thể chọn transaction nạn nhân; ứng dụng cần quyết định retry khi `40P01` hoặc `40001`. Retry một câu SQL riêng lẻ trong transaction đã bị abort **không hợp lệ**: PostgreSQL transaction cần rollback trước khi chạy lại.

~~~mermaid
flowchart TD
    A["Execute transactional operation"] --> B{"SQLSTATE?"}
    B -->|"No error"| C["Commit + return"]
    B -->|"40P01 / 40001"| D["Rollback current transaction"]
    D --> E{"Attempts < max và deadline còn?"}
    E -->|Yes| F["Backoff with jitter"]
    F --> A
    E -->|No| G["Return bounded failure / enqueue recovery"]
    B -->|"Other error"| H["Classify / fail without blind retry"]
~~~

Spring sample:

~~~java
@Service
class BookingRetryFacade {
    private final BookingTransactionService transactions;

    BookingRetryFacade(
            BookingTransactionService transactions) {
        this.transactions = transactions;
    }

    public BookingResult reserveWithRetry(
            BookingCommand command) {

        RuntimeException last = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                // Gọi bean KHÁC qua Spring proxy:
                // mỗi attempt có transaction mới.
                return transactions.reserveOnce(command);
            } catch (RuntimeException error) {
                if (!isDeadlockOrSerialization(error)) {
                    throw error;
                }
                last = error;
                if (attempt == 3) break;

                // Production dùng bounded backoff/jitter
                // và overall deadline, không sleep mù.
                backoffBeforeNextAttempt(attempt);
            }
        }

        throw new BookingTemporarilyUnavailable(last);
    }
}
~~~

`isDeadlockOrSerialization` phải duyệt `SQLException` cause chain/driver error code và phân loại `40P01`/`40001` theo contract; `backoffBeforeNextAttempt` phải có budget/cancellation semantics. Hai methods và các record/exception là ứng dụng cần implement. Không gọi `@Transactional` method bằng `this.reserveOnce(...)` trong cùng bean vì có thể bypass Spring proxy.

### Idempotency khi retry và cross-service effects

- Nếu transaction chứa **chỉ PostgreSQL writes** và rollback thành công, toàn transaction có thể retry theo policy.
- Nếu đã gửi Kafka event, email, payment hoặc object-storage upload trước rollback, phải có outbox/transactional messaging/idempotency key/reconciliation. Không gửi side effect lần thứ hai mù.
- Dùng stable `operationId` cho mọi attempt của cùng business request.
- Khi retry budget hết, lưu pending state hoặc trả lỗi rõ, không chiếm threads vô hạn.
- Số retries business có thể cộng dồn với retries SDK/HTTP; test overall deadline.

### Test retry sau deadlock

1. Tạo controlled DB deadlock ở một attempt.
2. Verify first transaction rollback.
3. Retry bằng transaction mới, không dùng connection/transaction đã abort.
4. Assert business state được commit đúng một lần.
5. Nếu có outbox, chỉ có một event logical effect dù attempts >1.
6. Metrics pool settled; request tiếp theo chạy bình thường.

## 20. Semaphore, ReentrantLock và nguyên tắc unlock trong finally

Java lock explicit yêu cầu có cơ chế release tương ứng:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

class KeyGuard {
    private final ReentrantLock lock = new ReentrantLock();

    void updateSafely(Runnable action)
            throws InterruptedException {

        boolean acquired =
            lock.tryLock(1, TimeUnit.SECONDS);

        if (!acquired) {
            throw new ResourceWaitTimeoutException();
        }

        try {
            action.run();
        } finally {
            lock.unlock();
        }
    }
}
~~~

`ResourceWaitTimeoutException` là exception ứng dụng. `tryLock(timeout)` giúp task không chờ vô hạn, nhưng trả timeout không tự rollback một external operation đã diễn ra trước đó; action phải tuân operation semantics.

### Semaphore release cần match acquire

~~~java
Semaphore slots = new Semaphore(3);

boolean acquired =
    slots.tryAcquire(1, TimeUnit.SECONDS);

if (!acquired) {
    throw new ResourceWaitTimeoutException();
}

try {
    doBoundedWork();
} finally {
    slots.release();
}
~~~

Không đặt `release()` ngoài nhánh `acquired == true`; release khi chưa acquire làm **tăng permits sai** và bỏ mất giới hạn concurrency. Nếu catch `InterruptedException`, phục hồi interrupt flag khi appropriate và dừng tác vụ theo cancellation policy; không tiếp tục side effect im lặng.

### Test riêng

- Force action throw sau khi lock/semaphore acquire, rồi verify permit/lock được giải phóng.
- Đảm bảo một task thứ hai có thể acquire thành công sau nhánh lỗi.
- Khi timeout, không gọi action, không over-release.
- Với nhiều locks, kiểm thứ tự acquisition nhất quán.
- Với keyed locks map, có chính sách dọn map entries để tránh **memory leak** ngay cả khi lock đã release.

## 21. Executor starvation: cần test cả queue và dependency

Giả sử một `ThreadPoolTaskExecutor` dùng cho HTTP request-handlers/background tasks chỉ có 2 worker. Task A chiếm một worker rồi submit B và `join()`. Task C chiếm worker thứ hai và submit D rồi `join()`. B, D nằm trong queue; không worker nào rảnh để thực thi.

~~~mermaid
flowchart TD
    A["Worker 1: Task A waiting B"] --> B["Queued Task B"]
    C["Worker 2: Task C waiting D"] --> D["Queued Task D"]
    B --> W["Needs available worker"]
    D --> W
    W --> A
    W --> C
~~~

Đây là **thread-pool starvation deadlock** về scheduling, không bắt buộc xuất hiện như monitor deadlock trong `ThreadMXBean`. Cách điều tra:

- `activeCount == poolSize`.
- Queue depth > 0.
- Các active worker stacks ở `Future.get`/`CompletableFuture.join`.
- Không có task completions trong một deadline hữu hạn.
- `getThreadsAwaitingConnection` Hikari có thể là 0; vấn đề ở executor, không phải DB.
- Đo dependencies của futures, không chỉ thread dump `WAITING`.

### Test tránh tạo hung threads vĩnh viễn

Thay vì tạo tasks gọi `join()` không deadline, dùng `future.get(500, MILLISECONDS)` hoặc test-owned executor có cooperative interruption và bounded cleanup; assert task timeout đúng policy, sau đó cancel tất cả submissions và shutdown test-owned pool trong `finally`. Đừng chạy intentional hung tasks trên Spring singleton executor được nhiều test classes dùng chung.

### Thiết kế tránh starvation

- Không đồng bộ chờ child Future được submit vào cùng bounded pool đã bão hòa.
- Dùng async composition và callback không block, hoặc tách CPU/IO pools đúng vai trò.
- Giới hạn queue và có rejection/backpressure policy.
- Tách request-handling threads khỏi background workers nếu cần.
- Test overload liveness, queue drain, fairness và cancellation, không chỉ throughput happy path.

## 22. Resource leak: phân biệt pool còn sống và connection bị mất

Một leak điển hình trong raw JDBC:

~~~java
// Sai: exception ở executeQuery() hoặc mapping sẽ
// bỏ qua close() và giữ borrowed connection.
Connection c = dataSource.getConnection();
PreparedStatement s = c.prepareStatement(
    "SELECT * FROM orders WHERE id = ?");
s.setLong(1, id);
ResultSet rs = s.executeQuery();
return map(rs); // Không close c/s/rs
~~~

Cách đúng cho method tự sở hữu connection ngoài Spring transaction:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement s = c.prepareStatement(
         "SELECT * FROM orders WHERE id = ?")) {

    s.setLong(1, id);

    try (ResultSet rs = s.executeQuery()) {
        return map(rs);
    }
}
~~~

Khi tham gia Spring transaction, ưu tiên `JdbcTemplate`/Spring Data repository hoặc `DataSourceUtils` theo contract framework, tránh mượn raw connection không thuộc transaction. Khi chạy JPA streaming, đóng `Stream<T>` đúng vùng transaction; HTTP `ResponseBody`/`InputStream` phải close dù parser throw; Kafka consumer/producer hoặc file stream có owner khác.

### Test repeated-failure leak bằng liveness

~~~java
@Test
void mapperFailuresDoNotConsumePoolForever() {
    int baseline =
        dataSource.getHikariPoolMXBean()
            .getActiveConnections();

    for (int attempt = 0; attempt < 20; attempt++) {
        org.assertj.core.api.Assertions
            .assertThatThrownBy(
                () -> jdbc.query(
                    "SELECT generate_series(1, 100) AS n",
                    (rs, index) -> {
                        int n = rs.getInt("n");
                        if (n == 37) {
                            throw new IllegalArgumentException(
                                "Injected mapper error");
                        }
                        return n;
                    }))
            .isInstanceOf(IllegalArgumentException.class);

        awaitPoolActiveBaseline(dataSource, baseline);
    }

    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class)).isEqualTo(42);
}
~~~

Đoạn test đi qua `JdbcTemplate`, Hikari và PostgreSQL thật; nó kiểm resource cleanup của đường mapper này, **không** tự chứng minh mọi raw JDBC method khác của ứng dụng không leak. Khi muốn test manual JDBC method, inject exception **sau khi connection đã được mượn** và quan sát chính pool của method đó.

### LeakDetectionThreshold chỉ là tín hiệu

Hikari `leakDetectionThreshold` phát cảnh báo khi borrowed connection sống quá ngưỡng. Một transaction hợp lệ chạy chậm vẫn có thể phát warning rồi trả connection; không có warning cũng không đủ chứng minh leak-free. Test phải dùng metrics/borrowing counts, xác định operation kết thúc và request tiếp theo thành công.

## 23. HTTP response stream leak và timeout khi phụ thuộc ngoài

Một ứng dụng có thể trả `503` khi HTTP đối tác không trả hợp lệ, nhưng lại giữ response stream của client. Hikari pool vẫn khỏe; **HTTP connection pool** bị cạn.

Ví dụ OkHttp:

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

String fetch(OkHttpClient client, String url)
        throws IOException {

    Request req = new Request.Builder().url(url).build();

    try (Response res = client.newCall(req).execute()) {
        if (!res.isSuccessful()) {
            throw new IOException(
                "Partner status " + res.code());
        }
        if (res.body() == null) {
            throw new IOException("Missing response body");
        }
        return res.body().string();
    }
}
~~~

Response có quyền sở hữu vòng đời rõ trong `try`; parser hoặc status check throw vẫn close. **Không** close cả shared `OkHttpClient` sau mỗi request; nó có pool/dispatcher do application context sở hữu.

### HTTP contract test có lỗi stream thật

Sử dụng WireMock/MockWebServer với:

- `503` có error body lớn và repeat attempts.
- `200` với JSON truncated làm parser throw.
- Connection reset hoặc read timeout trong body.
- Một slow request bị hủy/cancel rồi mới tới HTTP response.
- HTTP client max-connection pool nhỏ để leak nhanh lộ.
- Thực hiện 15–30 failures rồi một GET hợp lệ; kiểm leased HTTP connections về baseline và liveness.

Không dùng `HikariPoolMXBean` làm chứng cứ cho HTTP leased connections; chúng là **hai pools khác nhau**. Với Reactor Netty, dùng connection provider/channel/resource metrics và kiểm reactive cancellation/data buffer lifecycle; với Apache HttpClient, có `PoolingHttpClientConnectionManager` leased stats.

### Không giữ JDBC transaction qua HTTP chậm

Nếu Spring service có `@Transactional` quanh cả SELECT/UPDATE + HTTP, JDBC connection có thể bị giữ trong lúc socket chờ. Đây không nhất thiết là leak (sau timeout có thể trả), nhưng là **pool starvation** khi concurrency tăng. Integration test đối chiếu Hikari active trong lúc WireMock giữ response, rồi bảo đảm active về baseline sau timeout; dùng thiết kế transaction ngắn khi business contract cho phép.

## 24. Timeout, cancellation và side effects không kết thúc cùng lúc

`Future.get(timeout)` chỉ giới hạn thời gian **caller chờ**. Task bên dưới có thể vẫn chạy, vẫn giữ JDBC connection hoặc gửi HTTP request. `Future.cancel(true)` gửi yêu cầu interrupt với một số Future implementations, nhưng không chắc chắn JDBC/HTTP provider dừng ngay hoặc rollback.

~~~mermaid
sequenceDiagram
    participant T as Test/request caller
    participant F as Async Future
    participant W as Worker
    participant D as PostgreSQL
    participant X as External Service
    T->>F: get(1s)
    F-->>T: TimeoutException
    Note over W: Worker có thể vẫn chạy!
    W->>D: SELECT FOR UPDATE
    W->>X: POST idempotency-key
    T->>F: cancel(true)
    Note over X: Remote effect có thể đã commit
    W->>D: Rollback hoặc commit
    W-->>F: Terminal
    T->>T: Await quiescence + reconcile outcome
~~~

### Test cleanup đúng

1. Test kích hoạt timeout và xác nhận deadline có hiệu lực.
2. Chặn submission mới cho fixture.
3. Hủy hoặc cho task hoàn tất theo policy, **không** dừng một cách mù quáng.
4. Đợi bounded completion của tất cả worker futures/consumer attempts.
5. Kiểm PostgreSQL connections được release, không còn lock giữ bởi test-owned session.
6. Reconcile external operation bằng stable operation ID; nếu effect đã xảy ra, không retry duplicate.
7. Dọn rows/objects theo ID trong đúng transaction/owner.
8. Đóng test-owned executor/pool trong `finally`; Spring shared beans đóng theo context lifecycle.

### Interruption trong Java

~~~java
try {
    blockingWork();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Không tiếp tục side effect như chưa bị cancel.
    throw new JobInterruptedException(
        "Task interrupted", interrupted);
}
~~~

`JobInterruptedException` là exception ứng dụng. Khi code JDBC đang block ở native/socket call, interrupt không nhất thiết thoát tức thì; dùng driver/network/query timeout nữa. Một cancelled task không được tự báo “không có side effect” khi remote outcome vẫn UNKNOWN.
## 25. Kiểm thử end-to-end từ HTTP đến database và resource pools

Các ca kiểm thử JDBC ở phần trước xác minh deadlock và timeout ở PostgreSQL. Một bài kiểm thử tích hợp đúng phạm vi module còn phải chứng minh đường đi **API → service → database → messaging/HTTP dependency** bảo toàn nghiệp vụ dưới cạnh tranh.

~~~mermaid
flowchart LR
    C["HTTP client"] --> API["Spring MVC"]
    API --> S["OrderApplicationService"]
    S --> R["Transactional repository"]
    R --> DB["PostgreSQL Testcontainers"]
    S --> H["Partner HTTP client"]
    H --> W["WireMock / fault proxy"]
    S --> O["Outbox"]
    O --> K["Kafka Testcontainers nếu có"]
    T["JUnit latches + metrics"] --> S
    T --> DB
~~~

Các bằng chứng nên gắn vào **một operation ID duy nhất**:

| Layer | Điều cần quan sát |
| --- | --- |
| HTTP | 200/201/409/503 đúng contract, latency có hạn |
| Service | Retry count, operation ID/idempotency key |
| DB | Transaction thắng/thua, version, invariants, không partial commit |
| Hikari | Active/awaiting trở baseline khi tasks hoàn tất |
| HTTP client | Connection leased, body stream được đóng |
| Outbox/Kafka | Không duplicate logical event sau retry |
| Worker | Future/consumer attempt đã kết thúc |
| Cleanup | Fixture không còn lock/row/late write |

### Full-context test skeleton

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import com.zaxxer.hikari.HikariDataSource;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=6",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.jobs.scheduler.enabled=false"
})
class OrderConcurrencyHttpIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired HikariDataSource hikari;

    // Test harness includes per-operation barriers,
    // committed DB fixtures and worker completion probes.
}
~~~

Dùng `RANDOM_PORT` cho HTTP transport thật khi kiểm cross-thread transaction. Nếu dùng `MockMvc` synchronous bên trong test method có `@Transactional`, service có thể tham gia transaction test được rollback sau khi assertion, không phản ánh database commit/server worker như production. Trong test concurrency, seed dữ liệu bằng **transaction đã commit** và để từng request/worker có transaction riêng.

## 26. Đặt concurrency barrier ở điểm thực sự có tranh lock

Gửi hai requests cùng lúc không đủ chứng minh đã tạo race. Một request có thể xong trước khi request kia vào repository. Test cần **checkpoint sau first-lock acquisition**, và chỉ release khi cả hai đã tới điểm đó.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Request A
    participant B as Request B
    participant D as PostgreSQL
    T->>A: Send request A
    T->>B: Send request B
    A->>D: Acquire lock row 1
    B->>D: Acquire lock row 2
    A-->>T: Reached checkpoint
    B-->>T: Reached checkpoint
    T-->>A: Release
    T-->>B: Release
    A->>D: Request lock row 2
    B->>D: Request lock row 1
    D-->>A: Deadlock victim or success
    D-->>B: Deadlock victim or success
~~~

Test gate ví dụ:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class FirstLockGate {
    final CountDownLatch entered = new CountDownLatch(2);
    final CountDownLatch release = new CountDownLatch(1);

    void afterFirstLock() throws InterruptedException {
        entered.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test checkpoint timed out");
        }
    }

    void waitForBoth() throws InterruptedException {
        if (!entered.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError(
                "Two first locks not acquired");
        }
    }

    void releaseAll() {
        release.countDown();
    }
}
~~~

Gate phải được **scope theo operation/test ID**, không dùng một singleton latch cho mọi requests. Nếu cả hai transactions đều muốn **cùng first lock**, request B sẽ chờ trước checkpoint; đó là contention chứ chưa phải deadlock, và gate phải timeout có chẩn đoán.

Trong test:

~~~java
FirstLockGate gate = gates.installFor(operationId);

try {
    Future<?> a = submitHttpRequestA();
    Future<?> b = submitHttpRequestB();
    gate.waitForBoth();
    gate.releaseAll();

    // Chờ cả hai HTTP results với timeout hữu hạn.
    awaitBothWithDeadline(a, b);

} finally {
    gate.releaseAll(); // Kể cả khi assertion thất bại.
    gates.remove(operationId);
}
~~~

`gates` và các helper HTTP là test harness của ứng dụng, không phải JUnit API có sẵn. Không dùng `Thread.sleep` để mong requests đạt cùng điểm.

## 27. Cleanup sau deadlock phải đợi worker kết thúc

Một test cố tình gây deadlock mà xóa fixture trước rollback có thể khiến worker viết muộn, khóa row mới hoặc làm test kế tiếp fail. Đúng thứ tự:

1. Ngăn thêm task/HTTP retry/scheduled trigger mới thuộc fixture.
2. Release toàn bộ test-only latches trong `finally`.
3. Chờ các Future/worker/consumer attempts thực sự kết thúc với deadline.
4. Nếu cần, yêu cầu cancel và dựa vào database `statement_timeout`/`lock_timeout` để giải phóng những truy vấn không phản ứng với interrupt.
5. Kiểm test-owned transactions/locks đã được đóng, pool active và waiting settle.
6. Reconcile external side effects bằng stable operation ID.
7. Cleanup rows/outbox/objects theo **đúng IDs** sau khi không còn late writers.
8. Shutdown **test-owned executor**; Spring-managed executor/scheduler chỉ đóng theo ApplicationContext lifecycle.

~~~mermaid
flowchart TD
    A["Test assertion done/fails"] --> B["Prevent new work"]
    B --> C["Release checkpoints"]
    C --> D["Await futures and DB transactions"]
    D --> E{"Quiescent within deadline?"}
    E -->|No| F["Diagnostics + fail, no blind fixture delete"]
    E -->|Yes| G["Check pool, locks, external state"]
    G --> H["Cleanup exact fixture IDs"]
    H --> I["Close test-owned resources"]
~~~

### @AfterEach pseudocode

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;

@AfterEach
void cleanUp() {
    Set<UUID> ids = Set.copyOf(fixtureIds);

    try {
        testControl.preventNewWork(ids);
        for (UUID id : ids) {
            gates.releaseIfPresent(id);
        }

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                for (UUID id : ids) {
                    assertThat(workerProbe.hasInFlight(id))
                        .isFalse();
                    assertThat(dbProbe.hasOpenAttempt(id))
                        .isFalse();
                }
            });

        awaitPoolActiveBaseline(hikari, poolBaseline);

        for (UUID id : ids) {
            remoteFixtures.cleanup(id);
            databaseFixtures.deleteExactly(id);
        }
    } finally {
        for (UUID id : ids) {
            gates.releaseIfPresent(id);
            gates.remove(id);
        }
        fixtureIds.clear();
    }
}
~~~

Đây là **test harness minh họa**: `testControl`, `workerProbe`, `dbProbe`, `remoteFixtures`, `databaseFixtures` và baseline phải implement theo workflow. Không gọi `hikari.close()` trong `@AfterEach` trên Spring DataSource singleton; context cache có thể tái sử dụng nó ở class khác. Nếu quiescence timeout, test **fail** và giữ diagnostics, không delete rows trong lúc threads còn có thể chạy.

## 28. Repeated-failure leak test cần có negative control

Một bài test leak đáng tin cần chứng minh **connection đã từng được mượn**, nhánh lỗi thực sự chạy và sau đó resource được trả.

~~~java
@Test
void repeatedFailuresDoNotLeakConnections() {
    int baseline =
        hikari.getHikariPoolMXBean()
            .getActiveConnections();

    for (int n = 0; n < 25; n++) {
        assertThatThrownBy(() ->
            failingRepository.queryThenThrow())
            .isInstanceOf(ExpectedTransientError.class);

        awaitPoolActiveBaseline(hikari, baseline);
    }

    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class)).isEqualTo(42);
}
~~~

`failingRepository` và `ExpectedTransientError` là test fixture custom; phải tạo lỗi **sau khi** code borrow connection. Nếu helper throw trước khi chạy JDBC, test active không đổi nhưng không chứng minh cleanup.

### Negative control kiểm độ nhạy telemetry

~~~java
int baseline =
    hikari.getHikariPoolMXBean()
        .getActiveConnections();

try (var borrowed = hikari.getConnection()) {
    assertThat(
        hikari.getHikariPoolMXBean()
            .getActiveConnections())
        .isGreaterThan(baseline);
}

awaitPoolActiveBaseline(hikari, baseline);
~~~

Với Spring context/pool cô lập và không có background tasks, active tăng rồi về baseline là tín hiệu đúng. `Idle`/`Total` không nhất thiết về 0: Hikari giữ idle physical connections để reuse. Nếu đo HTTP connection leak, dùng **HTTP client pool leased** metrics, không dùng Hikari để suy ra socket đã close.

| Quan sát | Diễn giải |
| --- | --- |
| Active tăng mỗi lần error rồi không giảm | Nghi borrowed connection leak |
| Active cao trong một truy vấn chậm nhưng cuối cùng giảm | Long transaction/contended work |
| Waiting tăng, active=max | Pool exhaustion |
| JDBC active ổn, HTTP leased tăng | HTTP stream/response leak |
| Không còn active nhưng có `idle in transaction` | Cần kiểm các sessions/transaction lifecycle |
| Pool ổn nhưng Java worker count tăng | Executor/thread leak |
| Resource đã trả nhưng request khác thấy tenant cũ | ThreadLocal/session context contamination |

## 29. Distributed contention: HTTP callbacks, Kafka và leases

Không phải mọi deadlock xuất hiện trong một JVM hay một PostgreSQL instance.

~~~mermaid
flowchart LR
    A["Service A giữ DB transaction"] -->|"Synchronous HTTP"| B["Service B"]
    B -->|"Callback depends on A"| A
    A --> D["JDBC lock/connection"]
    B --> Q["Thread slot/connection"]
~~~

Đồ thị phụ thuộc giữa services có thể tạo **distributed wait cycle**. ThreadMXBean trong JVM A không thấy locks của B; PostgreSQL A có thể chỉ thấy một session chờ. Cần trace theo operation ID ở nhiều services, deadlines xuyên suốt, tách transactions ngắn khỏi remote calls.

### WireMock và HTTP timeout

- Giữ callback response tại một fault gate có deadline.
- Kiểm API có bounded timeout/fallback, không giữ Hikari lease vô hạn.
- Release fake endpoint, xác minh retry/reconciliation không duplicate.
- Kiểm cả HTTP leased metrics và JDBC active, request sau thành công.
- Không reset WireMock dùng chung trong lúc test khác sử dụng nó.

### Kafka consumers

Consumer A lấy DB lock rồi chờ event từ consumer B, trong khi B chờ commit của A: có thể tạo dependency cycle. Test:

- Consumer handlers có transaction và retry budget rõ.
- Outbox record chỉ publish khi DB commit đúng contract.
- Consumer failure rollback/release connection; redelivery idempotent.
- Topic/group namespace riêng, test observer không tranh assignment với application consumer.
- Đợi consumer attempts/offset settled trước khi cleanup fixtures.

### Distributed leases

Với Redis lock/DB lease, TTL hết không khiến owner cũ dừng ngay. Owner mới có thể thực hiện side effect song song nếu owner cũ không dùng **fencing token, optimistic version hoặc provider idempotency**. Test giữ A ở safe point, cho lease hết hạn theo Clock được tiêm, B tiếp quản, rồi thả A: A không được ghi đè outcome B. Không xóa lock của B bằng token cũ.

## 30. Chẩn đoán khi CI timeout

Khi test fail, thu bằng chứng đúng phạm vi:

| Nguồn | Nội dung |
| --- | --- |
| ThreadMXBean/thread dump | Thread ID, state, lock owner, stack |
| Executor | Active/max workers, queue size, Future dependency |
| Hikari | Pool name, active/idle/total/waiting, acquisition timeouts |
| PostgreSQL | SQLSTATE, `pg_blocking_pids`, wait event, xact_start |
| HTTP client | Leased/pending connections, retry count, timeout type |
| Kafka | Lag, consumer group, partition, attempt/ack state |
| Business | Operation ID, version, row/job state, outbox ID |
| Test synchronization | Gates arrived/released, outstanding attempts |
| Fault setup | Fault point hit count, timestamps |

Không log JWT, credentials, raw file/billing payload, full presigned URL hoặc SQL bind secrets. Phân loại nhanh:

- `40P01`: PostgreSQL deadlock → tìm lock order cycle.
- `55P03`: lock timeout → xem transaction owner giữ lock lâu.
- `57014`: statement canceled → kiểm statement_timeout/cancel cause.
- Hikari borrow timeout nhưng DB không có query mới → pool exhausted trước acquisition.
- Executor active=max, queue>0, workers chờ child Future → starvation deadlock.
- Hikari ổn, HTTP pool leased tăng → HTTP response/stream leak.
- Test kết thúc nhưng worker còn chạy → teardown thiếu quiescence.
- `40001` ở SERIALIZABLE → retry transaction phù hợp, không đánh đồng `40P01`.

Không tăng timeout trước khi tìm blocker. Một test có intentionally uninterruptible `synchronized` deadlock phải chạy **trong process riêng và terminate có deadline**, không để lại threads vĩnh viễn trong Spring/JUnit JVM dùng chung.

## 31. CI isolation và anti-flakiness

| Nguồn nhiễm | Sai lầm | Giải pháp |
| --- | --- | --- |
| Test-level `@Transactional` | Giữ connection/locks qua assertions | Commit fixture trước workers |
| Hikari max quá nhỏ | Pool timeout trước DB deadlock | 2+ worker connections và observer |
| Shared row IDs | Test khác tranh lock | Unique fixture IDs/schema |
| Mutable static gate | Một request khác mắc nhầm barrier | Per-operation checkpoint |
| Auto scheduler | Worker đụng rows đang test | Disable hoặc context riêng |
| Parallel tests cùng Hikari | Baseline active dao động | Separate pool hoặc serialize |
| `Thread.sleep` | Không tái hiện đúng interleaving | Latches/Awaitility |
| Test vô tình deadlock monitor | Không thể teardown | Interruptible lock/fork process |
| HTTP fault server shared | Stub/reset làm test khác fail | Dedicated server/namespace |
| Kafka shared group | Observer tranh partition | Group/topic namespace riêng |
| Không release latch khi fail | Cả executor giữ threads | `finally` luôn release |
| Stop Testcontainers sớm | Spring context cached còn JDBC clients | Đóng theo owner/lifecycle |
| `@DirtiesContext` mọi method | Chậm và che external leakage | Dùng class riêng khi cần |
| Cleanup trước worker settle | Late write tái tạo fixture | Await quiescence trước xóa |
| Không có overall timeout | CI treo vô hạn | Deadlines từng tầng |
| Retry không idempotent | Duplicate external effects | Stable operation ID/outbox |
| Chỉ assert exception | Bỏ sót leak và partial state | DB + pool + liveness |
| Test chỉ chạy 1 lần | Không thấy resource tích lũy | Repeated-failure/rerun CI |

Testcontainers cung cấp database/broker test được cô lập, nhưng không tự dừng những workers đang giữ connection hoặc xóa object remote. Với test cố ý stop/restart database, dùng container/context riêng để không làm các tests bình thường fail.

## 32. Ma trận kiểm thử khuyến nghị

| Ca | Fault/synchronization | Bằng chứng |
| --- | --- | --- |
| Two-row DB deadlock | Reverse lock order + barrier | Ít nhất một `40P01`, rollback |
| Lock contention timeout | A giữ row, B `lock_timeout` | `55P03`, không nhầm deadlock |
| Statement timeout | `pg_sleep`/long query | `57014`, rollback |
| Serializable conflict | Concurrent serializable tx | `40001`, retry toàn tx |
| Lock order phòng tránh | Transfers A→B và B→A | Invariants, bounded completion |
| JVM ReentrantLock deadlock | Interruptible locks + MXBean | Detected, teardown hoàn tất |
| Thread pool starvation | Parent waits queued child | Queue metrics, bounded failure |
| Hikari exhaustion | Test-owned max=2 pool | Acquisition timeout, release OK |
| JDBC mapper throws | Failure after borrow | Active về baseline |
| HTTP truncated response | WireMock/MockWebServer | HTTP body closed, pool restored |
| HTTP read timeout | Fault proxy/delay | Overall deadline, next GET OK |
| Retry deadlock 3 attempts | Inject transient DB conflict | No duplicate event/effect |
| @Async task timeout | Future/cancel gate | Worker terminal, no JDBC lease |
| Kafka listener error | Broker test | Rollback, redelivery idempotent |
| Stale distributed owner | Lease expiry + gate | Fencing prevents overwrite |
| Failing test teardown | Throw assertion while gate held | Finally releases all tasks |
| Repeated failure x25 | Stable pool + fault | No borrowed growth |
| CI rerun | Full suite repeated | No lingering locks/threads/rows |

Một số cases network/forked JVM tốn kém phù hợp nightly/reliability suite; các đường deadlock, lock timeout, pool release và retry thường nên có regression tests trong CI PR khi có thể.

## 33. Bài thực hành

**Bối cảnh:** Order & Inventory Service dùng Spring Boot, PostgreSQL, HikariCP, Kafka outbox và gọi đối tác HTTP. Dưới concurrent traffic, người dùng thấy timeout và đôi khi mất cập nhật.

Thực hiện:

1. Vẽ wait-for graph của các requests; phân biệt Java lock, row lock, Hikari slot, HTTP socket và executor queue.
2. Dựng PostgreSQL Testcontainers, tạo `lock_probe` cùng hai rows và migration thật.
3. Viết test hai JDBC transactions lock đảo thứ tự qua barrier, assert `40P01`, rollback rồi query mới thành công.
4. Viết lock timeout test `55P03` với một owner và một waiter, không có cycle.
5. Viết statement timeout `57014`, thêm SERIALIZABLE `40001` nếu workflow dùng isolation đó.
6. In `pg_stat_activity`/`pg_blocking_pids` có lọc test sessions khi failure.
7. Tái hiện ReentrantLock deadlock có thể interrupt và đo `ThreadMXBean`, không tạo uninterruptible JVM hang.
8. Tạo test-owned Hikari pool size 2, borrow đủ slots và assert acquisition timeout; close tất cả resources.
9. Inject JDBC mapper exception sau acquisition, so baseline và chạy lại query tốt.
10. Dùng WireMock tạo HTTP 503/timeout/truncated body, đo HTTP leased riêng và liveness.
11. Sửa transaction dài giữ row lock qua HTTP bằng short tx + CAS/outbox/idempotency.
12. Chuẩn hóa thứ tự lock của multi-row updates; kiểm two opposite transfers concurrently.
13. Viết Spring `RANDOM_PORT` test cùng committed fixture, test-only checkpoint và per-operation correlation.
14. Triển khai bounded retry toàn transaction cho `40P01`/`40001`, không duplicate side effects.
15. Nếu dùng Kafka/`@Async`, kiểm futures/consumer terminal trước cleanup; thử stale owner/lease expiry.
16. Viết `@AfterEach` release gates → await quiescence → pool/lock settled → cleanup exact fixture IDs.
17. Thêm negative control borrow/release và repeated-failure test 25 lần.
18. Chạy suite hai lần theo thứ tự khác, không sleep mù và không stop shared pools/containers.

**Tiêu chí đạt:** Có bằng chứng phân biệt **deadlock**, **lock timeout**, **statement timeout**, **pool exhaustion** và **resource leak** trên các ranh giới thực. Transaction không partial commit, retry không tạo duplicate, tasks/locks được thu hồi, và một request mới vẫn hoạt động sau lỗi.

## 34. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Phân biệt deadlock với contention, starvation, pool exhaustion? | Wait-for graph/metrics |
| Có kiểm `40P01`/`55P03`/`57014` đúng nghĩa? | SQLSTATE |
| Có phân biệt `40001` serialization? | Transaction retry case |
| Hai DB transactions thực sự giữ first locks? | Barrier after first update |
| Test không bọc workers trong test tx? | Separate committed fixtures |
| Có rollback/close trong finally? | No lingering row locks |
| Hikari max đủ tạo concurrency? | Pool config |
| Có pg_blocking_pids và wait_event? | Test-scoped observer |
| Không nhầm Hikari idle thành leak? | Active/idle baseline |
| JVM test deadlock có thể hủy? | ReentrantLock/fork isolation |
| ThreadMXBean không dùng để suy PostgreSQL deadlock? | Layer distinction |
| Executor futures/queue được quan sát? | Starvation diagnostic |
| Thứ tự lock có nhất quán qua code paths? | Concurrent transfers |
| ORM flush order được kiểm? | Actual SQL/lock instrumentation |
| Retry có rollback toàn tx và giới hạn? | 40P01/40001 tests |
| External side effects có idempotency? | Outbox/operation ID |
| JDBC, HTTP streams được close khi lỗi? | Resource probes |
| Hikari metric có negative control? | Borrow active rises then settles |
| HTTP pool được đo riêng? | Leased HTTP connections |
| Cancellation chỉ được coi là request, không phải outcome? | Worker terminal/reconcile |
| Gates luôn release trong finally? | Failure teardown test |
| Có chờ outstanding attempts trước delete? | Quiescence evidence |
| Có dùng Testcontainers đúng PostgreSQL? | Driver/locks/migrations |
| Có cô lập scheduler, Kafka, HTTP mocks? | Test namespaces |
| Có timeout hữu hạn ở từng tầng? | Query/network/future deadlines |
| Có test repeated failure không tích lũy leases? | Stable pool snapshots |
| Request tốt chạy sau fault? | Liveness assertion |
| Không shutdown Spring singleton pool mỗi test? | Context lifecycle |
| Không stop shared container giữa tests? | Test isolation |
| Có diagnostics chứa blockers nhưng không secrets? | Safe logs |
| CI rerun ổn định và không flaky? | Repeated-run evidence |

## 35. Tổng kết

**Deadlock** là vòng chờ tài nguyên; **lock timeout** là chờ lock quá giới hạn dù có thể không có vòng chờ; **pool timeout** là chưa mượn được connection; **resource leak** là tài nguyên đã mượn không được trả đúng vòng đời. Chúng có triệu chứng tương tự nhưng bằng chứng và phương án xử lý khác nhau.

Một integration test tốt phải tạo đúng cạnh tranh với barrier, quan sát `40P01`/`55P03`/`57014` trên PostgreSQL thật, đo Hikari/HTTP pools, chờ tasks thực sự dừng, kiểm transaction và side effects, rồi mới cleanup. **Không** biến một test cố tình gây deadlock thành chính nguyên nhân làm CI treo.

**Ghi nhớ:** Mục tiêu không chỉ là khiến test ném lỗi, mà là chứng minh **ứng dụng nhận diện đúng kiểu nghẽn, giữ dữ liệu nhất quán, phục hồi được, không rò rỉ tài nguyên và không ảnh hưởng các test tiếp theo**.




