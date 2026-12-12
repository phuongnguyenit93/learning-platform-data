# Tái hiện xung đột cập nhật bằng hai giao dịch đồng thời

> **Chương:** Thực hành tổng hợp  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài thực hành sử dụng JUnit, Spring TestContext, PostgreSQL Testcontainers, fixture, transaction và cô lập dữ liệu để tạo các test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **bất biến nghiệp vụ** khi hai giao dịch cùng cập nhật một bản ghi: không lost update, không bán hàng vượt tồn kho, không tạo hiệu ứng phụ trùng và không xác nhận thành công khi transaction đã rollback.
2. Dựng hai transaction độc lập với hai JDBC connections/threads khác nhau, có barrier để **cả hai đọc phiên bản ban đầu trước khi ghi**; phân biệt điều khiển interleaving với dùng `Thread.sleep`.
3. Dùng PostgreSQL Testcontainers và JUnit Jupiter để tái hiện lost update của thao tác read–modify–write thiếu bảo vệ.
4. Kiểm thử **optimistic locking** bằng cột `version` và `UPDATE ... WHERE version = ?`, xác minh đúng một transaction commit, transaction còn lại nhận conflict và dữ liệu cuối vẫn đúng.
5. So sánh optimistic locking với **atomic conditional UPDATE** và **pessimistic row locking** (`SELECT ... FOR UPDATE`/`NOWAIT`), biết các kết quả hợp lệ khác nhau tùy contract.
6. Hiểu vai trò isolation level (`READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`), SQLSTATE (`40001`, `40P01`, `55P03`) và quy tắc retry có idempotency.
7. Đưa bài test qua Spring TestContext/transaction boundary/API và, khi phù hợp, xác minh outbox/event không bị sinh trùng.
8. Xây fixture, timeout, cleanup, logs và CI diagnostics để kiểm tra concurrency mà không phụ thuộc may rủi scheduler.

**Phạm vi:** tập trung vào một tình huống có hai transaction đồng thời và cách **chứng minh xung đột đã xảy ra** trên PostgreSQL thật. Các code snippets dành cho Java 17+ và JUnit Jupiter; phần JDBC harness có thể dùng độc lập với Spring, trong khi các ví dụ Spring mô tả cách đưa cùng phép thử vào service/application có sẵn.

## 2. Bối cảnh thực hành: hai yêu cầu cùng trừ tồn kho

Giả sử kho có `100` đơn vị SKU `BOOK-73`. Hai yêu cầu đặt hàng A và B cùng muốn mua `10` đơn vị.

~~~text
Ban đầu: available = 100, version = 0
A đọc:   available = 100, version = 0
B đọc:   available = 100, version = 0
A ghi:   available = 90
B ghi:   available = 90
Kết quả: available = 90, dù đã công nhận cả A và B thành công
~~~

Nếu hệ thống cam kết cả hai giao dịch thành công, kết quả hợp lệ phải là `80`. Nếu hệ thống thiết kế optimistic locking và **không retry**, kết quả hợp lệ khác là `90`, **một** giao dịch thành công và **một** giao dịch bị từ chối xung đột. Điểm chính không phải một con số cố định mà là **sự nhất quán giữa kết quả transaction, business response và state đã commit**.

### 2.1. Các bất biến cần viết trước khi tạo test

| Bất biến | Ý nghĩa | Oracle |
|---|---|---|
| Không bán vượt tồn | `available >= 0` | Database `CHECK` và query sau commit |
| Không lost update | Tổng trừ kho bằng tổng quantity của các giao dịch **đã commit** | Query row cuối và transaction outcomes |
| Conflict được công bố đúng | Optimistic contender thua không được trả SUCCESS | Update row count/version hoặc domain error |
| Version nhất quán | Mỗi lần ghi thành công làm `version` tăng theo contract | Query version sau commit |
| Không partial side effect | Order/outbox của transaction rollback không tồn tại | Query committed rows theo request ID |
| Idempotency khi retry | Lặp request cùng key không trừ tồn hai lần | Dedup marker/ledger theo request key |

Với bài test optimistic chính trong chương này: đầu vào hai attempt cạnh tranh, mỗi attempt trừ 10, **không retry**. Kỳ vọng đúng là `1 COMMITTED + 1 VERSION_CONFLICT`, `available=90` và `version=1`.

### 2.2. Phân biệt “giao dịch bị xung đột” với “test timeout”

Một transaction có thể:

- Trả `UPDATE 0 rows` vì version đã đổi → xung đột optimistic, một **kết quả nghiệp vụ có kiểm soát**.
- Trả SQLSTATE `40001` do serialization failure → phải rollback và có thể retry có giới hạn nếu operation idempotent.
- Trả SQLSTATE `40P01` do deadlock → một transaction bị chọn rollback; điều tra lock order.
- Trả SQLSTATE `55P03` với `FOR UPDATE NOWAIT` → row đang bị transaction khác khóa.
- Timeout barrier/JUnit future/Awaitility → **harness/test infrastructure issue** hoặc công việc không đạt trạng thái terminal, không tự coi là conflict nghiệp vụ.

Các loại failure trên không tương đương; test phải assert loại phù hợp với **chiến lược concurrency đã chọn**.

## 3. Vì sao test tuần tự không tìm được lỗi lost update?

Một test tuần tự:

~~~java
service.reserve("BOOK-73", 10);
service.reserve("BOOK-73", 10);
assertThat(stock()).isEqualTo(80);
~~~

có thể PASS dù implementation đọc quantity rồi ghi giá trị tuyệt đối mà không khóa/version. Vì operation B chỉ bắt đầu sau operation A đã commit, B luôn đọc `90`.

Lỗi cần kiểm thử nằm ở **interleaving**:

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: BEGIN; SELECT available=100, version=0
    B->>DB: BEGIN; SELECT available=100, version=0
    Note over A,B: Barrier: cả hai đã đọc trước khi ghi
    A->>DB: UPDATE available=90
    A->>DB: COMMIT
    B->>DB: UPDATE available=90 (giá trị đã tính từ snapshot cũ)
    B->>DB: COMMIT
    Note over DB: Lost update: hai commit, kho chỉ giảm 10
~~~

Đây là interleaving **mang tính minh họa** dưới `READ COMMITTED` cho thao tác read–modify–write lưu giá trị cũ trở lại. Thứ tự A/B có thể đảo nhưng hậu quả giống nhau. Ở isolation level khác, database có thể abort transaction thay vì để cả hai commit; không suy hành vi từ sơ đồ mà không kiểm bằng engine/isolation thật.

### 3.1. Lost update không phải mọi hiện tượng ghi đồng thời

- **Lost update:** hai transaction dùng state đọc cũ để ghi đè thay đổi của nhau.
- **Write skew:** hai transaction ghi các rows khác nhau dựa trên invariant toàn cục đọc trước đó; thường cần chiến lược bảo vệ khác.
- **Dirty read:** đọc dữ liệu chưa commit; PostgreSQL không cung cấp dirty read kể cả khi yêu cầu `READ UNCOMMITTED` (mức đó được xử lý gần `READ COMMITTED`).
- **Non-repeatable read:** đọc cùng row hai lần trong một transaction cho kết quả khác dưới `READ COMMITTED`.
- **Phantom:** tập rows thỏa predicate thay đổi qua hai lần đọc, tùy isolation.
- **Deadlock:** các transaction giữ locks và chờ lẫn nhau theo chu kỳ.
- **Optimistic conflict:** cập nhật phiên bản cũ có row count 0 hoặc ORM ném optimistic locking exception; không phải dữ liệu bị mất.

Một bài test có chất lượng phải nêu rõ anomaly/contract cần phát hiện.

## 4. Chọn boundary và điều kiện quan sát

Phần thực hành cốt lõi dùng **hai JDBC connections thật tới một PostgreSQL Testcontainer**. Đây là integration test DB/transaction chính xác, vì nó đi qua driver, engine, row locks và commit thật.

| Tầng test | Cái gì thật? | Có thể chứng minh | Không tự chứng minh |
|---|---|---|---|
| Unit với fake repository | Chỉ domain/service logic | Quyết định nghiệp vụ trên dữ liệu giả | PostgreSQL locks/transaction |
| JDBC + PostgreSQL Testcontainer | JDBC driver, database, SQL, transactions | Lock, version check, committed DB state | Controller/JSON/HTTP mappings |
| Spring service + Testcontainer | Bean/proxy, TransactionManager, repository, DB | `@Transactional`, optimistic conflict mapping | HTTP contract nếu không đi qua API |
| API integration qua random port | HTTP/server, service, DB | Response + committed DB state | Kafka consumer effect nếu không chờ |
| Outbox/Kafka + DB | Producer, broker, listener, DB projection | Eventual side effect/idempotency | External payment provider nếu chỉ mock |

**Không nên** khẳng định “end-to-end đã đúng” khi chỉ thử JDBC. Nhưng trước khi thử cả API+broker, test JDBC có barrier là cách cô lập và tái hiện lỗi cập nhật đáng tin, giúp xác định engine behavior.

### 4.1. Vì sao cần database thật?

Mock repository không có row locks, MVCC snapshots, constraint enforcement, SQLSTATE hay commit. H2 cũng có khác biệt so với PostgreSQL ở isolation, lock behavior, transaction error states và concurrency scheduling. Nếu production dùng PostgreSQL, dùng cùng engine/major version gần production khi kiểm bug này.

### 4.2. Oracle phải đọc committed state bằng connection độc lập

Không chỉ assert `updateCount == 1`. Sau khi cả futures hoàn tất, mở **connection mới**, query `available` và `version` theo key fixture. Với Spring/JPA, tránh dùng first-level persistence cache chưa clear và không đặt test trong transaction đang giữ state snapshot cũ.

## 5. Chuẩn bị môi trường: JUnit, JDBC và Testcontainers

Bộ ví dụ JDBC không cần Spring Boot để chạy; dùng JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL và Testcontainers JUnit Jupiter integration.

Một cấu hình Gradle Groovy DSL **minh họa** khi project đã có BOM/version management phù hợp:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.assertj:assertj-core'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

Nếu không dùng BOM, khai báo version tương thích có chủ đích thay vì bỏ version ở project không có dependency management. Một số Testcontainers release lines có module/artifact names khác; xác nhận dependency graph của project thực trước khi chạy.

**Điều kiện CI:**

- Docker runtime khả dụng và có quyền kéo/chạy PostgreSQL image đã chọn.
- Test worker đủ CPU/RAM cho PostgreSQL và hai connection thực.
- Image/version, PostgreSQL server version, test task và JDK được ghi khi fail.
- Không hard-code `localhost:5432`; lấy JDBC URL/username/password qua Testcontainers API.
- Timeouts cho futures, barrier, DB statement và test runner đều hữu hạn.
- Không dùng reusable container/state từ lần chạy trước làm nguồn dữ liệu cho correctness test này.

### 5.1. Vì sao chọn JDBC cho bước tái hiện đầu?

JDBC cho phép điều khiển rõ:

~~~text
Connection A: setAutoCommit(false) → SELECT → barrier → UPDATE → COMMIT
Connection B: setAutoCommit(false) → SELECT → barrier → UPDATE → COMMIT/ROLLBACK
Observer C: connection mới → SELECT committed result
~~~

Không bị nhầm ORM persistence context, `@Transactional` test-managed rollback hay proxy self-invocation. Khi DB behavior đã được chứng minh, mới đưa cùng bất biến vào Spring service/API layer.

## 6. Schema và fixture: một SKU riêng cho từng test

Schema PostgreSQL tối thiểu:

~~~sql
create table if not exists stock_items (
    sku text primary key,
    available integer not null,
    version bigint not null default 0,
    constraint ck_stock_available_nonnegative
        check (available >= 0),
    constraint ck_stock_version_nonnegative
        check (version >= 0)
);
~~~

Fixture riêng:

~~~sql
insert into stock_items(sku, available, version)
values (:unique_sku, 100, 0);
~~~

Các điểm có ý nghĩa:

- `sku` là primary key nên UPDATE không thể vô tình tác động nhiều inventory rows.
- `available >= 0` là lớp bảo vệ cuối cùng; nhưng constraint **không tự ngăn lost update** (90 vẫn là số không âm).
- `version` cho phép compare-and-swap (optimistic concurrency control).
- Mỗi test tạo `sku = "it-stock-" + UUID.randomUUID()`, không chia sẻ SKU cố định giữa các test chạy song song.
- Fixture được insert bằng autocommit/transaction đã commit **trước** khi hai worker bắt đầu.
- Cleanup `DELETE ... WHERE sku = ?` đúng owner, **chỉ sau khi cả worker threads dừng**.
- Không `TRUNCATE stock_items` hoặc xóa cả bảng nếu Testcontainers/DB có thể được chia sẻ.

**Lưu ý:** DDL `create table if not exists` chỉ nhằm đưa ví dụ JDBC vào trạng thái tối thiểu. Trong Spring Boot service có migrations Flyway/Liquibase, test phải chạy **migration production** và kiểm schema thật, không dùng DDL ad hoc để che drift.

## 7. Điều khiển interleaving bằng CountDownLatch

Muốn tái hiện lỗi, yêu cầu tối thiểu: cả hai giao dịch phải **đọc cùng snapshot version trước khi giao dịch nào được phép ghi**.

~~~mermaid
flowchart TD
    A[Main test: tạo fixture và 2 futures] --> B[Transaction A: BEGIN + SELECT]
    A --> C[Transaction B: BEGIN + SELECT]
    B --> D[A signals bothRead; awaits releaseWrites]
    C --> E[B signals bothRead; awaits releaseWrites]
    D --> F{Main thấy bothRead = 0?}
    E --> F
    F -->|Có| G[releaseWrites.countDown]
    F -->|Timeout| H[Fail có diagnostics + release workers]
    G --> I[A và B đua UPDATE cùng version]
    I --> J[Đọc committed state qua connection mới]
    J --> K[Assert one commit + one conflict]
~~~

Hai latch có vai trò riêng:

- `bothRead = new CountDownLatch(2)`: mỗi transaction báo đã đọc snapshot.
- `releaseWrites = new CountDownLatch(1)`: test thread chỉ mở cổng khi **cả hai** đã đọc xong.

**Tại sao không dùng `Thread.sleep(100)`?** Sleep không đảm bảo hai connections thực sự đã SELECT. Trên CI quá tải, B có thể chưa chạy; trên máy nhanh, A có thể update trước. Barrier biến điều kiện tiền đề của bài test thành thứ có thể assert.

### 7.1. Đặt barrier bên trong đúng transaction

Sai: cả hai worker cùng đọc bằng JDBC autocommit, **đóng connection**, đợi barrier rồi mở transaction khác để update — điều đó không giữ read và write trong cùng transaction.

Đúng: mở connection riêng, `setAutoCommit(false)`, `SELECT`, báo latch, chờ release, `UPDATE`, rồi `COMMIT/ROLLBACK` trên **chính connection ấy**.

### 7.2. Đặt barrier sau SELECT FOR UPDATE có thể gây deadlock do test

Nếu cả hai worker phải acquire `SELECT ... FOR UPDATE` trên **cùng row** trước khi báo `bothRead`, worker A giữ lock và báo latch; worker B **bị chặn ngay tại SELECT**, không bao giờ báo latch. Main chờ mãi → timeout do harness, không phải business race. Với pessimistic locking, dùng cơ chế coordination khác (mục 12).

### 7.3. Kết thúc worker trước teardown

Nếu một future fail trước khi báo latch, main cần:

1. Timeout hữu hạn ở `bothRead.await`.
2. Mở `releaseWrites` trong `finally` để không giữ các worker khác mãi.
3. Cancel/interrupt khi cần và **chờ worker terminate** trước khi cleanup fixture.
4. Giữ exception gốc và SQLSTATE khi fail.

Không cleanup row khi worker vẫn giữ transaction/lock trên row đó.

## 8. Bài thực hành chính: hai JDBC transactions với optimistic locking

Ví dụ sau là một **JUnit Jupiter integration test tương đối độc lập**, dùng PostgreSQL Testcontainers, AssertJ và JDBC. Nó không giả lập race bằng fake repository; mỗi worker mở **một connection và một transaction riêng**. Dữ liệu fixture có SKU duy nhất; có timeout hữu hạn và query kiểm tra committed state.

### 8.1. Một file Java kiểm chứng được luồng đầy đủ

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OptimisticStockRaceIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private String sku;
    private boolean safeToCleanup = true;

    enum Outcome {
        COMMITTED,
        VERSION_CONFLICT
    }

    record Stock(int available, long version) {}

    static Connection connect() throws SQLException {
        return DriverManager.getConnection(
            DB.getJdbcUrl(),
            DB.getUsername(),
            DB.getPassword());
    }

    @BeforeAll
    static void createSchema() throws Exception {
        try (Connection connection = connect();
             Statement statement = connection.createStatement()) {
            statement.execute("""
                create table if not exists stock_items (
                    sku text primary key,
                    available integer not null,
                    version bigint not null default 0,
                    constraint ck_stock_available_nonnegative
                        check (available >= 0),
                    constraint ck_stock_version_nonnegative
                        check (version >= 0)
                )
                """);
        }
    }

    @BeforeEach
    void insertOwnedFixture() throws Exception {
        sku = "it-stock-" + UUID.randomUUID();
        try (Connection connection = connect();
             PreparedStatement statement =
                 connection.prepareStatement("""
                     insert into stock_items
                         (sku, available, version)
                     values (?, 100, 0)
                     """)) {
            statement.setString(1, sku);
            assertThat(statement.executeUpdate()).isEqualTo(1);
        } // autocommit=true; fixture đã commit.
    }

    @AfterEach
    void removeOwnedFixtureWhenSafe() throws Exception {
        if (!safeToCleanup || sku == null) {
            // Không xóa dữ liệu khi một worker có thể vẫn chạy.
            // Container per-class sẽ được dừng theo JUnit lifecycle.
            return;
        }
        try (Connection connection = connect();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "delete from stock_items where sku = ?")) {
            statement.setString(1, sku);
            statement.executeUpdate();
        }
    }

    @Test
    void twoConcurrentWritersYieldOneCommitAndOneConflict()
            throws Exception {

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        safeToCleanup = false;

        try {
            Callable<Outcome> attempt = () ->
                reserveTenOptimistically(
                    bothRead, releaseWrites);

            Future<Outcome> first = pool.submit(attempt);
            Future<Outcome> second = pool.submit(attempt);

            // Phải có cả hai transactions đọc version=0.
            assertThat(bothRead.await(5, TimeUnit.SECONDS))
                .as("both transactions must read before writes")
                .isTrue();

            // Không quyết định thread A hay B thắng.
            releaseWrites.countDown();

            Outcome a = first.get(15, TimeUnit.SECONDS);
            Outcome b = second.get(15, TimeUnit.SECONDS);

            assertThat(List.of(a, b))
                .containsExactlyInAnyOrder(
                    Outcome.COMMITTED,
                    Outcome.VERSION_CONFLICT);

            // Query từ connection MỚI, sau hai futures hoàn tất.
            try (Connection observer = connect()) {
                Stock committed = readStock(observer, sku);
                assertThat(committed.available()).isEqualTo(90);
                assertThat(committed.version()).isEqualTo(1);
            }
        } finally {
            // Mở cổng kể cả nếu một worker fail/timeout sớm.
            releaseWrites.countDown();
            pool.shutdownNow();
            boolean stopped = pool.awaitTermination(
                10, TimeUnit.SECONDS);
            safeToCleanup = stopped;
            assertThat(stopped)
                .as("worker threads stopped before fixture cleanup")
                .isTrue();
        }
    }

    private Outcome reserveTenOptimistically(
            CountDownLatch bothRead,
            CountDownLatch releaseWrites)
            throws Exception {

        try (Connection connection = connect()) {
            connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                // Chặn DB statement/row wait vô hạn trong CI.
                try (Statement control =
                         connection.createStatement()) {
                    control.execute(
                        "set local statement_timeout = '10s'");
                }

                Stock read = readStock(connection, sku);
                bothRead.countDown();

                if (!releaseWrites.await(
                        5, TimeUnit.SECONDS)) {
                    throw new TimeoutException(
                        "write barrier not released");
                }

                int affected;
                try (PreparedStatement update =
                         connection.prepareStatement("""
                             update stock_items
                             set available = ?,
                                 version = version + 1
                             where sku = ?
                               and version = ?
                             """)) {
                    update.setInt(1, read.available() - 10);
                    update.setString(2, sku);
                    update.setLong(3, read.version());
                    affected = update.executeUpdate();
                }

                if (affected == 1) {
                    connection.commit();
                    return Outcome.COMMITTED;
                }
                if (affected == 0) {
                    connection.rollback();
                    return Outcome.VERSION_CONFLICT;
                }

                throw new IllegalStateException(
                    "Expected a unique SKU, affected=" + affected);
            } catch (Exception failure) {
                connection.rollback();
                throw failure;
            }
        }
    }

    private static Stock readStock(
            Connection connection, String sku)
            throws SQLException {
        try (PreparedStatement query =
                 connection.prepareStatement("""
                     select available, version
                     from stock_items
                     where sku = ?
                     """)) {
            query.setString(1, sku);
            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalStateException(
                        "Missing fixture sku=" + sku);
                }
                Stock stock = new Stock(
                    rows.getInt("available"),
                    rows.getLong("version"));
                if (rows.next()) {
                    throw new IllegalStateException(
                        "Duplicate primary key for sku=" + sku);
                }
                return stock;
            }
        }
    }
}
~~~

### 8.2. Kết quả PASS được phép kết luận

Khi test PASS, có thể nói:

- Hai transaction dùng hai connections thực trên PostgreSQL.
- Cả hai đọc trước khi một bên được phép UPDATE.
- Mỗi transaction dùng `WHERE version = versionĐãĐọc`.
- Chỉ một UPDATE thành công và commit; bên còn lại được phát hiện là stale.
- State đã commit có quantity `90` và version `1`, không mất dữ liệu của writer thắng.

Không được kết luận một thread cụ thể luôn thắng. Test cũng **chưa** chứng minh HTTP response mapping hoặc Kafka side effect vì chưa chạy các boundary đó.

### 8.3. Các giới hạn và điều kiện để chạy mẫu

- Cần JDK 17+ vì dùng Java records và text blocks; JUnit Jupiter, AssertJ, Testcontainers modules, PostgreSQL JDBC và Docker đã được cấu hình.
- `@Container static` ở đây thuộc đúng một class **không cache Spring ApplicationContext**. Khi đưa vào Spring context cache nhiều class, phải xem lại container ownership để không dừng container quá sớm.
- Test tạo bảng trực tiếp chỉ để tự chứa; test production schema phải dùng Flyway/Liquibase migration.
- `statement_timeout` và futures timeouts là **giới hạn kiểm thử**, không cam kết runtime sản phẩm phải hoàn tất trong đúng những con số này.
- `safeToCleanup=false` giữ fixture nếu worker không dừng trước teardown, tránh xóa khi transaction còn hoạt động; container sẽ dừng sau class. Đây là cách bảo vệ correctness khi failure, không thay thế CI diagnostics.
- Nếu một worker ném exception trước khi báo `bothRead`, main sẽ fail vì barrier timeout và `finally` mở cổng; cần xem **future exception/root SQLSTATE/logs** để chẩn đoán vì sao worker chưa tới mốc. Một harness hoàn thiện có thể thu failure của mỗi worker bằng completion future/exception collector để không chỉ thấy timeout.

## 9. Đọc diễn biến bên trong optimistic test

### 9.1. Timeline kỳ vọng

~~~text
T0:  INSERT sku=it-..., available=100, version=0 COMMIT
T1:  Tx A BEGIN READ COMMITTED
T2:  Tx B BEGIN READ COMMITTED
T3:  A SELECT -> available=100, version=0
T4:  B SELECT -> available=100, version=0
T5:  bothRead = 0; main mở releaseWrites
T6:  A UPDATE ... WHERE version=0 -> affected=1
T7:  B UPDATE ... WHERE version=0 -> đợi row-lock hoặc recheck
T8:  A COMMIT -> available=90, version=1
T9:  B recheck WHERE version=0 -> affected=0; ROLLBACK
T10: Observer connection SELECT -> available=90, version=1
~~~

Thứ tự A/B có thể đổi. PostgreSQL `READ COMMITTED` đối với UPDATE khi gặp row vừa được transaction khác thay đổi sẽ đợi transaction kia kết thúc rồi đánh giá lại điều kiện trên version mới; do đó writer thua không cập nhật row. Bất biến phụ thuộc vào `WHERE version = ?`, không phải may mắn lock scheduler.

### 9.2. Vì sao kết quả không phải 80?

Mỗi attempt đọc `100, version=0` và tính `newAvailable=90`. Trong test này, **không retry** sau conflict. Chỉ một attempt commit, nên cuối cùng `90` là đúng. Nếu domain muốn **hai reservations đều thành công**, cần retry attempt thua trên version mới hoặc dùng atomic decrement; test/contract khi đó phải kỳ vọng `80` sau cả hai successful outcomes.

### 9.3. Vì sao không chỉ assert no exception?

Một implementation tệ có thể cho cả hai transactions commit cùng giá trị 90 mà không ném exception nào. “Không có exception” là oracle quá yếu. Cần đếm **COMMITTED vs CONFLICT** và đọc **quantity + version** đã commit.

### 9.4. Version phải tăng cùng transaction với update

Nếu application tăng `version` ở transaction khác hoặc dùng cache ngoài DB, compare-and-swap không còn bảo vệ atomic state như mong muốn. Version và business fields phải được ghi trong cùng database UPDATE/transaction. Khi có outbox, marker/event cũng nên cùng transaction nếu contract yêu cầu atomicity.

### 9.5. Assertion trước hay sau commit?

`executeUpdate() == 1` chỉ chứng minh statement matched tại thời điểm đó. Nếu `commit()` sau đó thất bại, business operation **chưa** thành công. Trong test, Outcome.COMMITTED chỉ được trả **sau khi `connection.commit()` thành công**, và query observer thực hiện sau cả hai futures kết thúc.

## 10. Biến thể A: cố ý tái hiện lost update trên mã sai

Thay SQL `WHERE version = ?` bằng thao tác **cố ý không bảo vệ stale read**:

~~~sql
update stock_items
set available = :valueCalculatedFromOldRead
where sku = :sku;
~~~

Hai transaction cùng đọc `100`, rồi cùng tính `90` và ghi giá trị tuyệt đối:

~~~text
A: SELECT -> 100 ; B: SELECT -> 100
A: UPDATE SET available=90 -> COMMIT
B: UPDATE SET available=90 -> COMMIT
Final: available=90, trong khi cả hai đều báo thành công.
~~~

Đây là **lost update** dưới PostgreSQL `READ COMMITTED` cho pattern read–modify–write thiếu bảo vệ. Cả hai writes có thể thành công và database `CHECK (available >= 0)` vẫn không thấy dữ liệu vô hiệu; kết quả sai nghiệp vụ vì hệ thống đã nhận hai reservations nhưng chỉ trừ một lần.

### 10.1. Đoạn mã sai để học phát hiện

Tái sử dụng harness hai connections và barrier từ mục 8, nhưng thay phần UPDATE:

~~~java
try (PreparedStatement update =
         connection.prepareStatement("""
             update stock_items
             set available = ?
             where sku = ?
             """)) {
    update.setInt(1, snapshot.available() - 10);
    update.setString(2, sku);
    assertThat(update.executeUpdate()).isEqualTo(1);
}
connection.commit();
~~~

Khi cả hai đã SELECT `100` trước khi barrier được mở, cả hai cố ghi `90`. Vì câu SQL không dùng/tăng version, final thường là `available=90, version=0`. Không dựa vào thread nào thắng.

**Bài học vs regression gate:**

- Demo “minh họa bug” có thể assert kết quả sai `90` để cho thấy anomaly được tái hiện.
- Regression test production phải assert invariant: **nếu cả hai attempts COMMITTED, final available phải là 80**; code sai cần FAIL.
- Không giữ một test “PASS khi bị lost update” trong correctness suite rồi kết luận đã sửa race.

### 10.2. Vì sao SQL arithmetic có thể khác?

~~~sql
-- Giá trị ứng dụng tính từ bản đọc cũ: dễ lost update
update stock_items set available = 90 where sku = :sku;

-- Phép trừ được tính ngay tại DB trên row hiện tại
update stock_items
set available = available - 10
where sku = :sku;
~~~

Với `READ COMMITTED`, row-level locking có thể khiến hai phép `available = available - 10` được thực hiện tuần tự cho final `80`. Nhưng câu thứ hai **chưa chặn over-selling** nếu kho ban đầu 10 mà hai transactions đều trừ 10. Cần một predicate kiểm `available >= quantity` và/hoặc database CHECK.

## 11. Biến thể B: atomic conditional UPDATE

Nếu business contract mong hai reservations 10 đơn vị đều thành công khi kho còn 100, dùng một statement:

~~~sql
update stock_items
set available = available - :quantity,
    version = version + 1
where sku = :sku
  and available >= :quantity
returning available, version;
~~~

Dưới PostgreSQL `READ COMMITTED`, writer thứ hai đợi row lock và kiểm lại predicate trên row đã được transaction trước cập nhật. Nó không ghi đè giá trị tính từ stale snapshot phía Java.

### 11.1. JDBC helper

~~~java
record ReservationResult(
    boolean accepted, Integer remaining, Long version) {}

static ReservationResult reserveAtomically(
        Connection connection, String sku, int quantity)
        throws SQLException {
    try (PreparedStatement statement =
             connection.prepareStatement("""
                 update stock_items
                 set available = available - ?,
                     version = version + 1
                 where sku = ? and available >= ?
                 returning available, version
                 """)) {
        statement.setInt(1, quantity);
        statement.setString(2, sku);
        statement.setInt(3, quantity);

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                return new ReservationResult(
                    false, null, null);
            }
            ReservationResult result =
                new ReservationResult(
                    true, rows.getInt("available"),
                    rows.getLong("version"));
            if (rows.next()) {
                throw new IllegalStateException(
                    "Expected unique SKU row");
            }
            return result;
        }
    }
}
~~~

Helper này chạy trong transaction do caller quản lý. Đừng trả `accepted=true` cho client trước khi `commit()` hoàn tất, vì statement thành công vẫn có thể bị rollback.

### 11.2. Các kết quả khác nhau theo đầu vào

| Kho ban đầu | Hai concurrent requests | Oracle sau khi cả hai hoàn tất |
|---|---|---|
| 100 | A=10, B=10 | Cả hai accepted, final `80`, version `2` |
| 10 | A=10, B=10 | Một accepted, một insufficient stock, final `0`, version `1` |
| 0 | A=1, B=1 | Cả hai rejected, final `0` |
| 100 | A=100, B=1 | **Chỉ một accepted**, final `0` nếu A thắng hoặc `99` nếu B thắng |

Atomic UPDATE giải quyết tốt invariant tồn kho trên **một row**. Với invariant trải trên nhiều rows hoặc nhiều services, cần thiết kế transaction/lock/unique constraint hoặc isolation phù hợp; không mặc định một UPDATE giải quyết mọi write skew.

### 11.3. So sánh ba chiến lược

| Chiến lược | Khi hai threads cùng trừ 10 từ 100 | Có tự phát hiện stale read? |
|---|---|---|
| Ghi tuyệt đối từ snapshot cũ, không version | Cả hai success, final 90 (**sai**) | Không |
| Optimistic compare-and-swap, không retry | Một success, một conflict, final 90 | Có |
| Atomic decrement có điều kiện | Hai success, final 80 | Không cần stale read ở client |

Kết quả nào “đúng” phụ thuộc contract. Test phải nêu rõ server **từ chối một request** hay **serialize cả hai requests**.

## 12. Biến thể C: pessimistic locking, NOWAIT và lock conflict

Với pessimistic strategy:

~~~sql
select available, version
from stock_items
where sku = :sku
for update;
~~~

Transaction A giữ row lock cho tới commit/rollback; transaction B cần cùng lock sẽ đợi. Nếu muốn fail fast:

~~~sql
select available, version
from stock_items
where sku = :sku
for update nowait;
~~~

Khi lock đã bị giữ, PostgreSQL báo SQLSTATE `55P03` (`lock_not_available`).

### 12.1. Barrier khác với optimistic test

Không để cả A và B phải `SELECT ... FOR UPDATE` xong mới countDown — B sẽ kẹt ngay tại SELECT. Sử dụng hai mốc:

~~~mermaid
sequenceDiagram
    participant T as JUnit main
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    T->>A: start
    A->>DB: BEGIN; SELECT ... FOR UPDATE
    DB-->>A: row locked
    A-->>T: lockAcquired.countDown
    T->>B: run NOWAIT
    B->>DB: BEGIN; SELECT ... FOR UPDATE NOWAIT
    DB-->>B: SQLSTATE 55P03
    B-->>T: expected lock conflict
    T->>A: releaseHolder.countDown
    A->>DB: ROLLBACK / COMMIT
~~~

Đoạn lõi của contender B, khi holder A đã thực sự acquire lock:

~~~java
try (Connection contender = connect()) {
    contender.setAutoCommit(false);
    try (PreparedStatement query =
             contender.prepareStatement("""
                 select available
                 from stock_items
                 where sku = ?
                 for update nowait
                 """)) {
        query.setString(1, sku);
        assertThatThrownBy(query::executeQuery)
            .isInstanceOf(SQLException.class)
            .satisfies(error ->
                assertThat(((SQLException) error).getSQLState())
                    .isEqualTo("55P03"));
    } finally {
        contender.rollback(); // Transaction đã bị abort.
    }
}
~~~

Snippet giả định sử dụng AssertJ và test đã giữ transaction A mở. Holder phải có timeout hữu hạn và được release trong `finally`. Nếu B chạy trước A acquire lock, NOWAIT có thể thành công — đó là lỗi setup của test, không phải bug PostgreSQL.

### 12.2. Đọc đúng semantics

- `FOR UPDATE`: B đợi, sau khi A commit thì B đọc trạng thái mới.
- `FOR UPDATE NOWAIT`: B không đợi và báo lock unavailable; application có thể map sang business conflict hoặc retry policy theo contract.
- `FOR UPDATE SKIP LOCKED`: B bỏ qua rows đang khóa; thích hợp queue workers, **không** nên coi “không thấy row” là hết tồn kho cho một SKU cụ thể.
- `lock_timeout`: chờ hữu hạn rồi báo lỗi, khác fail fast NOWAIT.

Row lock không tự bảo vệ một invariant xuyên nhiều rows hay bản ghi chưa tồn tại. Nếu hai transactions khóa nhiều SKUs theo thứ tự ngược nhau, vẫn có thể deadlock; thống nhất global lock ordering khi phù hợp.

## 13. Tích hợp Spring Data JPA và @Version

Nếu service dùng Hibernate/JPA, optimistic locking thường bắt đầu từ `@Version`:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "stock_items")
class StockEntity {

    @Id
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    @Column(nullable = false)
    private long version;

    protected StockEntity() {}

    void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalArgumentException(
                "quantity invalid or insufficient stock");
        }
        available -= quantity;
    }
}
~~~

Entity là **minh họa** cần constructor/repository thực và alignment với migration schema. Khi update một entity đã đọc bằng version cũ, Hibernate có thể phát `UPDATE ... WHERE id=? AND version=?`; row count 0 dẫn đến optimistic conflict như `OptimisticLockException`/Spring `ObjectOptimisticLockingFailureException`, tùy provider và exception translation.

### 13.1. Hai persistence contexts độc lập

Không dùng một `EntityManager` chung cho hai threads (JPA EntityManager không phải thread-safe). Mỗi worker nên gọi Spring bean qua transaction proxy/`TransactionTemplate`; khi đó mỗi transaction có persistence context riêng. `@Transactional` trên method test không được tự truyền sang child executor threads; Spring transaction context thường được gắn với thread.

### 13.2. Khi nào exception xảy ra?

~~~java
@Service
class StockService {

    private final StockRepository repository;

    StockService(StockRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(String sku, int quantity) {
        StockEntity stock = repository.findById(sku)
            .orElseThrow();
        stock.reserve(quantity);
        // Dirty-check UPDATE có thể chờ flush/commit.
    }
}
~~~

Đoạn trên chỉ minh họa transaction boundary: nếu gọi `service.reserve()` qua Spring proxy, flush có thể diễn ra khi transaction interceptor commit, **sau thân method**. Test phải chờ method invocation thực sự kết thúc để biết outcome đã commit. Nếu gọi `this.reserve()` nội bộ cùng bean, proxy-based `@Transactional` có thể bị bypass; cần gọi qua injected bean/proxy hoặc dùng TransactionTemplate.

### 13.3. @Version không tự bảo vệ JPQL bulk update

Một bulk query có thể bypass entity optimistic locking:

~~~java
@Modifying
@Query("""
    update StockEntity s
    set s.available = :newValue
    where s.sku = :sku
    """)
int unsafeOverwrite(String sku, int newValue);
~~~

`@Version` trên entity **không tự thêm** `AND version = :expected` hay tăng version vào bulk JPQL/native SQL này. Muốn an toàn, dùng entity lifecycle hoặc viết query atomic/CAS có chủ đích, cập nhật version/row count và kiểm transaction outcome.

### 13.4. Khi lỗi xuất hiện không nhất thiết là SQLSTATE

Lỗi JPA optimistic locking có thể chỉ xuất hiện dưới dạng optimistic exception do ORM dịch row count 0, **không phải** PostgreSQL SQLSTATE `40001`. Ngược lại, SERIALIZABLE conflict hoặc deadlock có thể được database báo `40001`/`40P01`. Test nên phân loại theo nơi phát hiện và business error contract, không coi mọi conflict đồng nhất.

## 14. Spring TransactionTemplate: tái hiện qua transaction manager thật

Sau khi JDBC harness đã chứng minh engine behavior, muốn kiểm Spring transaction proxy, connection routing và DataSource pool, viết mỗi worker như sau:

~~~java
private Outcome reserveViaSpring(
        String sku,
        CountDownLatch bothRead,
        CountDownLatch releaseWrites) {

    return transactionTemplate.execute(status -> {
        Stock read = jdbc.queryForObject("""
            select available, version
            from stock_items
            where sku = ?
            """, (rs, row) -> new Stock(
                rs.getInt("available"),
                rs.getLong("version")),
            sku);

        bothRead.countDown();
        try {
            if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("barrier timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }

        int count = jdbc.update("""
            update stock_items
            set available = ?, version = version + 1
            where sku = ? and version = ?
            """, read.available() - 10, sku, read.version());

        if (count == 0) {
            status.setRollbackOnly();
            return Outcome.VERSION_CONFLICT;
        }
        if (count != 1) {
            throw new IllegalStateException(
                "unexpected update count: " + count);
        }
        return Outcome.COMMITTED;
    });
}
~~~

`Stock` và `Outcome` ở đây là record/enum đã định nghĩa trong bài. `TransactionTemplate` và `JdbcTemplate` là beans được inject bởi Spring. Với manager đúng, `TransactionTemplate.execute` hoàn tất commit/rollback trước khi trả return value cho caller. Callback chạy trong từng executor thread, vì vậy JDBC connections/transactions độc lập, không chia sẻ test-managed transaction của main thread.

### 14.1. Cấu hình ranh giới đúng trong Spring TestContext

~~~java
@SpringBootTest
@Import(PostgresITConfig.class)
class SpringStockConcurrencyIT {

    @Autowired TransactionTemplate transactionTemplate;
    @Autowired JdbcTemplate jdbc;

    // @Test method KHÔNG @Transactional.
    // Fixture seed/commit bằng transaction riêng;
    // gọi hai worker qua ExecutorService;
    // sau khi cả hai kết thúc, query committed DB state.
}
~~~

`PostgresITConfig` là test configuration context-managed Testcontainer hoặc `@DynamicPropertySource` variant phù hợp Spring Boot version; không có sẵn trong Java example mục 8. Đừng copy class skeleton rồi tuyên bố runnable nếu chưa có app datasource, migrations, bean graph.

### 14.2. Pool starvation gây timeout giả

Với `Hikari maximumPoolSize=1`, worker A mở transaction rồi đợi B tại barrier; B không lấy được connection để SELECT và báo latch. Main timeout — đây là **deadlock do test orchestration + pool sizing**, không phải kết quả business. Ít nhất hai connections cần có sẵn cho hai transaction; còn observer chạy sau khi cả hai đã kết thúc. Ghi active/pending pool metrics khi CI fail.

### 14.3. Spring context cache và quyền sở hữu container

Hai test classes có cùng effective Spring context có thể dùng chung pool/listeners và container; nhưng data fixture SKU phải riêng theo method. Nếu dùng `static @Container` do JUnit extension dừng sau class trong khi cached Spring context vẫn giữ datasource trỏ container đó, class sau có thể fail. Dùng lifecycle container phù hợp với cached context hoặc tách context ownership rõ.

## 15. Mở rộng lên API: hai HTTP requests cạnh tranh

Ở tầng API, cần test kết quả nghiệp vụ:

- Nếu dùng optimistic lock **không retry**, một request có thể trả `201/200`, request còn lại `409 CONCURRENT_MODIFICATION` (hoặc status/domain code theo contract); state cuối phải giảm đúng một lần.
- Nếu service retry an toàn khi đủ stock, cả hai requests có thể trả success; state cuối phải giảm đúng hai lần.
- Nếu kho không đủ, các responses phải phản ánh số operation đã commit, không có over-selling.

### 15.1. Vì sao hai requests chạy cùng lúc chưa đủ?

~~~java
CompletableFuture<HttpResponse<String>> first =
    CompletableFuture.supplyAsync(
        () -> callReserveApi(sku, 10));
CompletableFuture<HttpResponse<String>> second =
    CompletableFuture.supplyAsync(
        () -> callReserveApi(sku, 10));
~~~

Chỉ gọi hai futures đồng thời **không chứng minh cả hai service transactions đã đọc version cũ**. Một request có thể commit trước khi request kia bắt đầu, khiến cả hai success theo tuần tự. Muốn **tái hiện chắc chắn optimistic conflict**, cần kiểm soát barrier **ở đúng điểm sau repository read/trước update** của service trong test harness, hoặc dùng test ở transaction/JDBC boundary như mục 8.

Không chèn `Thread.sleep` trong production service làm “test hook”. Nếu có hook, đặt nó sau một interface/test-specific bean/profile/instrumentation chỉ bật trong integration tests, không ảnh hưởng production startup. Test HTTP nên verify observable outcomes và committed DB state; test transaction-level có barrier bảo vệ chính anomaly.

### 15.2. Service có thể trả error sau DB rollback

Một API trả `409` là cần thiết nhưng chưa đủ: phải query DB theo `requestKey`/SKU và xác minh losing request **không** tạo order/outbox hoặc stock deduction. Nếu handler bắt exception rồi commit một phần side effect, response đúng nhưng dữ liệu sai.

**Ví dụ assertion ý nghĩa:**

~~~text
Given: sku=X available=100 version=0
And: request A/B có requestKey khác nhau
When: A/B cùng đọc version=0 và đua reserve 10
Then: one API outcome SUCCESS
And: one API outcome CONCURRENT_MODIFICATION
And: stock(X).available=90, version=1
And: chỉ một order/outbox dành cho một request thành công
And: request conflict không có committed order/outbox
~~~

Nếu endpoint đổi policy sang auto-retry, cập nhật **contract và test** đồng bộ; không chỉ làm assertion yếu đi để lấy màu xanh.

## 16. Isolation levels, deadlock và database SQLSTATE

Hai connections và barrier không đủ nếu ta bỏ qua isolation level. PostgreSQL có MVCC và semantics khác nhau giữa các mức isolation.

| Isolation | Hành vi cần biết | Hàm ý test |
|---|---|---|
| `READ UNCOMMITTED` | PostgreSQL xử lý gần `READ COMMITTED` | Không kỳ vọng dirty read |
| `READ COMMITTED` | Mỗi statement có snapshot mới; UPDATE có thể re-evaluate row sau khi đợi | Read–modify–write stale value dễ lost update nếu thiếu guard |
| `REPEATABLE READ` | Transaction snapshot ổn định; concurrent update một row đã đổi có thể báo serialization failure | Không mặc định hai UPDATE đều commit |
| `SERIALIZABLE` | PostgreSQL phát hiện một số anomaly không thể sắp xếp tuần tự; có thể abort transaction `40001` | App cần bounded transaction retry khi phù hợp |

Đừng nói “READ COMMITTED đảm bảo không mất cập nhật” chỉ vì UPDATE là atomic: một application có thể gửi giá trị đã tính từ SELECT trước, làm overwritten state. Ngược lại, không gán cùng một expected SQLSTATE cho mọi isolation.

### 16.1. Các mã lỗi liên quan

| SQLSTATE | Tên PostgreSQL | Thường phản ánh |
|---|---|---|
| `40001` | `serialization_failure` | Transaction cần retry từ đầu, nếu safe |
| `40P01` | `deadlock_detected` | Hai hoặc nhiều transaction khóa tài nguyên theo vòng |
| `55P03` | `lock_not_available` | NOWAIT/lock timeout không lấy được lock |
| `23505` | `unique_violation` | Hai operations tạo cùng unique key |
| `23514` | `check_violation` | Invariant CHECK bị từ chối |
| `57014` | `query_canceled` | Câu SQL bị hủy do statement timeout hoặc cancel |

Một test có thể nhận `57014` do `statement_timeout` trong harness thay vì conflict nghiệp vụ. Không map nó thành VERSION_CONFLICT rồi PASS. Sau một SQL error trong PostgreSQL, transaction thường ở trạng thái aborted cho đến rollback; query status bằng connection **mới** sau khi rollback.

### 16.2. Deadlock do thứ tự khóa

~~~text
Tx A: lock SKU-X → muốn lock SKU-Y
Tx B: lock SKU-Y → muốn lock SKU-X
=> vòng chờ; PostgreSQL phát hiện deadlock, abort một transaction.
~~~

Giảm nguy cơ bằng cách khóa resources theo **thứ tự nhất quán** (ví dụ SKU tăng dần) ở mọi code path. Integration test có thể dùng barrier để dựng vòng chờ, nhưng phải có `lock_timeout`/`statement_timeout` và futures deadline, cleanup an toàn. Đừng đưa deadlock stress test phá shared PostgreSQL vào correctness suite đang chạy song song nếu nó có thể tác động tests khác.

### 16.3. Serialization retry phải chạy lại toàn transaction

Với `40001`, dữ liệu đã đọc trong transaction cũ không còn hợp lệ. Retry cần transaction **mới**, đọc lại state và kiểm invariant. Không giữ JPA managed entity/old version rồi chỉ gọi lại UPDATE; không retry vô hạn. Mỗi retry cần bounded budget, logs và nguyên tắc idempotency cho operations bên ngoài database.

## 17. Retry an toàn, idempotency và kết quả “unknown”

Một optimistic conflict có thể là business outcome (trả 409) hoặc là điều kiện để retry và hoàn tất operation. Nhưng retry cũng tạo rủi ro duplicate khi gọi API/consumer:

- Nếu lần đầu đã commit DB nhưng client timeout trước khi nhận response, client gửi lại request có thể trừ kho lần nữa.
- Nếu DB transaction rollback do `40001`, có thể retry nguyên transaction trên state mới.
- Nếu đã publish Kafka event hoặc gọi payment provider **ngoài transaction**, retry transaction có thể phát sự kiện/charge trùng.

### 17.1. Dùng requestKey làm identity cho operation logic

~~~sql
create table reservations (
    id uuid primary key,
    request_key text not null unique,
    sku text not null references stock_items(sku),
    quantity integer not null check (quantity > 0),
    outcome text not null
);
~~~

Trong một **cùng transaction**: kiểm/claim requestKey theo chiến lược idempotency, cập nhật stock có guard, ghi reservation và outbox event nếu thành công; commit atomic. Khi client retry cùng key, trả outcome cũ hoặc kết quả conflict có ý nghĩa theo contract, **không** trừ stock lần nữa.

Một unique constraint trên request key bảo vệ trước hai duplicate requests concurrent; pre-check “key chưa tồn tại” trước insert **không** đủ vì hai transactions có thể cùng thấy absent.

### 17.2. Không retry operation side effect bên ngoài DB một cách mù quáng

Một transaction chứa HTTP payment call là khó rollback: DB rollback không đảo ngược tiền đã charge. Thiết kế outbox/idempotency với provider và explicit status transitions; test cần kiểm không tạo duplicate effect khi transaction retry, redelivery hoặc unknown response.

### 17.3. Phân biệt conflict và unknown commit outcome

Nếu network drop trong lúc `COMMIT`, caller có thể không chắc database đã commit hay chưa. Không tự gửi lại thao tác với requestKey mới. Query bằng idempotency key/reconciliation hoặc retry an toàn theo contract. Integration test resilience có thể inject failure tại boundary này, nhưng phải cấp DB/container riêng và diagnostics rõ.

## 18. Mở rộng sang outbox, Kafka và consumer side effect

Hai transactions cạnh tranh cập nhật tồn kho có thể đồng thời tạo reservation và event. Khi một transaction thua optimistic conflict, **không** được tồn tại order/outbox event đã commit cho operation bị rollback.

### 18.1. Transactional outbox bảo vệ atomicity

Một business operation thành công thực hiện các bước trong **một transaction**:

~~~sql
begin;

update stock_items
set available = available - :quantity,
    version = version + 1
where sku = :sku and available >= :quantity;

-- Chỉ khi UPDATE có affected row và business rule cho phép:
insert into reservations(
    id, request_key, sku, quantity, outcome
) values (:reservation_id, :request_key, :sku,
          :quantity, 'ACCEPTED');

insert into event_outbox(
    event_id, request_key, aggregate_id,
    event_type, payload
) values (:event_id, :request_key, :reservation_id,
          'StockReservedV1', :payload);

commit;
~~~

Đoạn SQL là **luồng minh họa**; application thực phải kiểm affected rows/optimistic version trước khi insert reservation/outbox. Nếu UPDATE 0 rows hoặc exception, rollback toàn transaction, không có outbox. Với một SKU/requestKey có owner rõ:

| Kết quả business | Stock | Reservation | Outbox |
|---|---|---|---|
| Winner COMMITTED | Giảm đúng quantity | Một row accepted | Một event logic |
| Loser CONFLICT, không retry | Không trừ thêm | Không có accepted row | Không có committed event |
| Loser retry thành công | Giảm thêm từ version mới | Một accepted row | Một event logic |
| Retry cùng requestKey đã commit | Không trừ thêm | Trả outcome đã lưu | Không phát thêm event logic |

### 18.2. Producer acknowledgement khác consumer completion

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer
    T->>DB: Run two stock transactions
    DB-->>T: One COMMIT and one CONFLICT
    T->>DB: Query committed reservation and outbox
    P->>DB: Read committed outbox
    P->>K: Send StockReservedV1
    K-->>P: Broker ack
    K->>C: Deliver event
    C->>DB: Commit idempotent projection
    Note over T,DB: Await projection by eventId
~~~

Khi mở rộng bài test với Kafka thật, dùng broker Testcontainer, listener/serializer thật, topic/group/fixture riêng và `Awaitility` chờ terminal effect:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row =
            projectionProbe.findByEventId(winnerEventId)
                .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
        assertThat(row.requestKey())
            .isEqualTo(winnerRequestKey);
        assertThat(projectionProbe.countByEventId(
            winnerEventId)).isEqualTo(1);
    });
~~~

`projectionProbe`, `winnerEventId`, `winnerRequestKey` là domain helpers minh họa, cần wiring theo ứng dụng. Đừng suy producer ack là consumer DB commit. Với loser, chỉ sau khi conflict/rollback đã terminal mới assert không có committed outbox/projection theo loser requestKey.

### 18.3. Duplicate delivery là một bài concurrency khác

Kafka có thể redeliver nếu DB commit xong nhưng consumer chưa commit offset. Consumer cần dedup marker và projection effect atomic trong một DB transaction theo `eventId`; bài test gửi cùng eventId hai lần và chờ outcome terminal phải assert **một** effect. Xác minh này bổ sung, không thay thế bài hai transactions cập nhật một stock row.

## 19. Fixture, cleanup và cô lập khi test chạy song song

Concurrency scenario **cố ý** cho hai worker tranh một SKU; các **test methods khác** không được tranh SKU vô tình.

- Trong cùng scenario: hai tasks cùng dùng `sku=X` là **intentional contention**.
- Giữa các scenarios: SKU theo `it-stock-<UUID>` riêng, eventId/requestKey riêng.
- Setup: insert fixture và **COMMIT trước** khi executor tasks bắt đầu.
- Observe: chờ hai futures kết thúc, query stock bằng connection mới.
- Cleanup: chỉ `delete from stock_items where sku=?` sau khi workers dừng.
- Không `TRUNCATE` shared table hoặc `DROP` schema khi class khác còn cần.

### 19.1. Test-managed @Transactional làm fixture “vô hình”

Fixture được seed trong test method `@Transactional` nhưng chưa commit sẽ không nhất thiết được worker thread/HTTP server thread khác nhìn thấy. Spring transaction context thường là thread-bound; không tự lan sang executor tasks.

Với Spring/API integration: seed trong transaction đã commit, sau đó chạy hai service transactions độc lập, chờ kết quả và kiểm committed state. Đừng coi `@Rollback` của test thread là cách rollback Kafka messages, API calls hoặc async consumer transactions.

### 19.2. Container lifecycle và context cache

JDBC harness mục 8 dùng `@Container static` với một class riêng. Nếu Spring TestContext cache giữ DataSource bean sau khi JUnit extension dừng một container class-scoped, class tiếp theo có thể kết nối tới server đã dừng. Khi dùng `@SpringBootTest` nên chọn lifecycle Testcontainer phù hợp context cache, hoặc tách context/container ownership đúng scope.

Với tests kill/restart database hoặc thay global config, dùng container riêng; không làm hỏng correctness suite chia sẻ PostgreSQL.

### 19.3. Nếu worker chưa dừng, chưa cleanup

Một `Future.get()` timeout không có nghĩa JDBC statement đã chấm dứt. Mở barrier trong `finally`, gọi cancel/shutdown, chờ termination hữu hạn, lưu SQLSTATE/last state. Nếu không xác nhận worker dừng, không xóa fixture có thể vẫn đang được cập nhật; để container-isolated teardown xử lý và đánh dấu failure diagnostics.

## 20. Tính xác định: buộc đọc cùng version, không ép ai thắng

Test cần:

1. **Precondition có thể kiểm:** cả A và B đọc `available=100, version=0` trước khi UPDATE.
2. **Oracle không phụ thuộc winner:** `[COMMITTED, VERSION_CONFLICT]` theo bất kỳ thứ tự nào, final stock=90/version1.
3. **Bounded termination:** mọi barrier, SQL statement và future có timeout hữu hạn.
4. **Owned cleanup:** scenario cô lập bằng SKU riêng.

Barrier kiểm soát một **mốc logic**, không điều khiển thứ tự scheduler, PostgreSQL row lock acquisition, CPU/GC/network hay Docker. Không assert “A phải thắng”, “B đợi đúng 150ms” hoặc “thread name quyết định commit”.

### 20.1. Những test traps thường gặp

- Cả hai tasks cùng một JDBC Connection/EntityManager → không có hai transactions độc lập.
- Đặt barrier **sau SELECT FOR UPDATE** trên cùng row → transaction B không thể qua SELECT để countDown.
- Connection pool chỉ một connection → worker thứ hai không vào được transaction.
- Seed fixture chưa commit → worker không thấy row.
- Main sleep một khoảng rồi release → chưa chắc cả hai đọc trước khi ghi.
- Catch SQL error rồi query trên cùng PostgreSQL transaction aborted → lỗi phụ che nguyên nhân.
- Cả hai futures hoàn tất nhưng observer đọc stale JPA first-level cache → assertion sai.
- Cleanup sớm khi worker vẫn giữ lock → nondeterministic side effect.
- Dựa vào `Clock.fixed` hoặc Reactor virtual time để kiểm PostgreSQL scheduler → không có tác dụng lên DB locking.

### 20.2. Rerun không có cùng winner vẫn có thể PASS

Một run có A thắng, B conflict; run khác B thắng, A conflict: cả hai PASS nếu invariant/contract giống nhau. Cùng seed không điều khiển transaction interleaving. Khi bug chỉ xảy ra trên CI, giữ initial fixture, isolation level, connection pool, JUnit forks, barrier timestamps và transaction outcomes để tìm first divergence.

## 21. Chẩn đoán và giữ bằng chứng khi hai transaction cho kết quả lạ

Một log chỉ ghi `Expected 90, actual 80` không cho biết nguyên nhân. Để phân biệt optimistic lock implementation sai, race setup sai và DB isolation khác, nên ghi:

- `runId`, `testId`, `attempt/shard` và thời điểm UTC.
- Unique `sku`/`requestKey`, initial `available/version`.
- Connection/transaction IDs hoặc logical actor A/B (không cần log credentials).
- Mỗi actor đọc version/available nào, thời điểm signal barrier.
- Mỗi UPDATE dùng predicate gì, affected rows bao nhiêu.
- Commit/rollback status **sau khi transaction kết thúc**.
- SQLSTATE/exception family khi có DB error.
- Final state từ observer connection mới.
- PostgreSQL server version, image/digest khi cần, `READ COMMITTED` hay mức khác.
- JUnit parallelism, Gradle forks, connection pool size và lock waits nếu CI-only failure.

### 21.1. Timeline minh họa (không phải dữ liệu chạy thật)

~~~text
runId=ci-4812 test=OptimisticStockRaceIT
sku=it-stock-34fd... initialAvailable=100 initialVersion=0
isolation=READ_COMMITTED pgImage=postgres:16-alpine
t0 A BEGIN connection=A
t1 B BEGIN connection=B
t2 A SELECT available=100 version=0
t3 B SELECT available=100 version=0
t4 bothRead=0; releaseWrites=OPEN
t5 B UPDATE WHERE version=0 affected=1
t6 B COMMIT success
t7 A UPDATE WHERE version=0 affected=0
t8 A ROLLBACK VERSION_CONFLICT
t9 observer SELECT available=90 version=1
~~~

Đây là minh họa cho một interleaving hợp lệ. Thực tế có thể đảo A/B. Chỉ ghi `COMMIT success` khi JDBC commit/TransactionTemplate đã trả về thành công; đừng tự thêm mốc chưa được quan sát.

### 21.2. Manifest có cấu trúc

~~~json
{
  "schemaVersion": "stock-concurrency-it/v1",
  "runId": "illustrative-run",
  "testCase": "optimistic-two-writers",
  "attempt": 1,
  "sku": "it-stock-example",
  "database": {
    "engine": "PostgreSQL",
    "isolation": "READ_COMMITTED",
    "imageRef": "postgres:16-alpine"
  },
  "initial": {"available": 100, "version": 0},
  "actorA": {
    "readAvailable": 100,
    "readVersion": 0,
    "affectedRows": 0,
    "outcome": "VERSION_CONFLICT"
  },
  "actorB": {
    "readAvailable": 100,
    "readVersion": 0,
    "affectedRows": 1,
    "outcome": "COMMITTED"
  },
  "observedAfter": {"available": 90, "version": 1}
}
~~~

Giá trị mẫu không chứng minh một run thực. Harness chạy thật phải điền dữ liệu quan sát được, hoặc `unknown/unavailable` khi không có. Thông tin nhạy cảm như JDBC password, connection strings chứa secrets, PII hoặc token **không** được đưa vào CI artifact.

### 21.3. Phân loại lỗi theo mốc đầu tiên khác kỳ vọng

| Triệu chứng | Kiểm tra trước | Không vội kết luận |
|---|---|---|
| `bothRead.await` timeout | Worker exception, connection pool, container readiness | “Có lost update” |
| `Future.get` timeout | Lock wait, statement timeout, executor state | “Hai bên deadlock” |
| Cả hai COMMITTED với CAS | Predicate version có thật không? hai actors cùng đọc không? | “PostgreSQL hỏng” |
| Cả hai VERSION_CONFLICT | Fixture version, actor thứ ba, WHERE predicate | “Optimistic lock không hoạt động” |
| Final=80 nhưng chỉ một COMMITTED | Trigger/actor thứ ba, transaction state | “Test pass vì final giảm đúng” |
| Final=90/version0 | UPDATE có tăng version không? | “@Version tự giải quyết bulk update” |
| SQLSTATE `40001` | Isolation/snapshot conflict, retry policy | VERSION_CONFLICT bình thường |
| SQLSTATE `40P01` | Thứ tự khóa, transaction lengths | UNIQUE conflict |
| SQLSTATE `55P03` | NOWAIT holder, lock state | Insufficient stock |
| SQLSTATE `57014` | Statement timeout/cancel | Business conflict |
| API 409 nhưng loser outbox vẫn còn | Transaction scope, exception swallowed | “HTTP mapping đủ” |
| PASS riêng, FAIL khi chạy suite | Shared SKU, test context/container lifecycle | “Chỉ là flaky ngẫu nhiên” |

### 21.4. Quan sát PostgreSQL locks đúng cách

Trong test database cô lập, có thể dùng `pg_stat_activity` và `pg_locks` để xem session/wait events khi nghi ngờ blocked query, kèm `application_name`/logical actor để correlate. Chỉ thu metadata cần thiết, không log raw SQL binds có PII hoặc dùng lock-wait timing làm correctness oracle tuyệt đối. Diagnostics hỗ trợ hiểu failure; **oracle vẫn là transaction outcomes và committed business state**.

## 22. Ma trận tình huống kiểm thử tổng hợp

| ID | Scenario | Kết quả cần chứng minh |
|---|---|---|
| CC-01 | Hai reservations tuần tự từ stock=100 | Hai success, final 80 |
| CC-02 | Cùng snapshot, ghi stale value, không guard | **Bug demo:** hai success, final 90 |
| CC-03 | Optimistic CAS cùng snapshot, không retry | Một commit, một conflict, final 90/version1 |
| CC-04 | Thread A/B đổi người thắng | Oracle không lệ thuộc winner |
| CC-05 | Atomic decrement, stock=100 | Hai success, final 80/version2 |
| CC-06 | Atomic decrement, stock=10 | Một success, một rejected, final 0 |
| CC-07 | Atomic decrement, stock=0 | Không success, không âm |
| CC-08 | Holder FOR UPDATE, contender NOWAIT | SQLSTATE 55P03 |
| CC-09 | Holder normal FOR UPDATE | Contender đợi, sau đó đọc state mới |
| CC-10 | JPA @Version, persistence contexts riêng | Stale entity không overwrite |
| CC-11 | JPQL/native bulk update bypass @Version | Test phát hiện thiếu guard |
| CC-12 | TransactionTemplate qua hai Spring worker threads | Hai transaction độc lập |
| CC-13 | API optimistic conflict | Một success, một error code theo contract |
| CC-14 | API retry success khi đủ stock | Hai success, final 80, không trừ thừa |
| CC-15 | Duplicate requestKey | Chỉ một reservation/effect |
| CC-16 | Transactional outbox khi optimistic conflict | Loser không phát committed event |
| CC-17 | Kafka duplicate eventId | Consumer chỉ một projection effect |
| CC-18 | SERIALIZABLE scenario có serialization failure | Rollback/`40001` khi đó là outcome thực |
| CC-19 | Two-row lock order gây deadlock | `40P01` và không partial business state |
| CC-20 | Pool chỉ một connection cho barrier hai tasks | Harness timeout được phân loại chính xác |
| CC-21 | Một worker lỗi trước barrier | Main mở latch, không treo CI vô hạn |
| CC-22 | Hai test methods song song nhưng SKU riêng | Không cross-test state leak |
| CC-23 | Observer query sau rollback/commit | Không thấy uncommitted/partial data |
| CC-24 | CI rerun winner đảo | Vẫn PASS nếu invariants giữ nguyên |
| CC-25 | Worker chưa dừng khi cleanup | Không xóa live fixture, lưu diagnostics |

Không nhất thiết đưa cả 25 ca vào mọi repository. **Minimal critical set** cho mục tiêu bài học: CC-02 (bug demo), CC-03 (optimistic), CC-05/06 (atomic), CC-08 (lock), CC-12 (Spring transaction), và CC-13/16 nếu ứng dụng có API/outbox. Đánh giá bằng đúng behavior contract, không chạy một suite rất lớn với assertions yếu.

## 23. Bài tập thực hành và hướng giải

### Bài tập A — Dựng race bằng hai JDBC transactions

**Đề:** từ schema `stock_items`, tạo hai worker, mỗi worker đọc `available=100, version=0` trong transaction riêng, chờ chung barrier rồi UPDATE với version guard.

**Kỳ vọng:** một `COMMITTED`, một `VERSION_CONFLICT`, final `90/version1`. Không quy định A hay B thắng.

**Gợi ý:** dùng `CountDownLatch(2)` cho bothRead và `CountDownLatch(1)` cho releaseWrites; mỗi worker có một `Connection`/`setAutoCommit(false)` và timeout; observer connection mới.

### Bài tập B — Chứng minh lost update

**Đề:** thay query optimistic bằng `UPDATE stock_items SET available = ? WHERE sku = ?` với value từ stale read.

**Kỳ vọng minh họa:** cả hai commit và final 90 thay vì 80. Viết regression assertion diễn đạt rõ “hai success thì phải trừ 20” để code sai FAIL.

**Hỏi thêm:** vì sao `CHECK (available >= 0)` không bắt lỗi này? Vì 90 là giá trị hợp lệ về mặt cục bộ nhưng sai toàn bộ workflow.

### Bài tập C — Chuyển sang atomic conditional update

**Đề:** dùng `available = available - :quantity` và `available >= :quantity` trong một UPDATE, không SELECT trước để tính giá trị tuyệt đối.

**Case 1:** 100, hai requests 10 → final 80, hai accepted.

**Case 2:** 10, hai requests 10 → final 0, một accepted.

**Case 3:** 0, hai requests 1 → final 0, không accepted.

**Gợi ý:** kiểm affected rows/`RETURNING` và transaction commit; đừng coi accepted khi statement success nhưng commit đã rollback.

### Bài tập D — Test pessimistic NOWAIT

**Đề:** transaction A giữ `SELECT ... FOR UPDATE` trên row; transaction B thực hiện `SELECT ... FOR UPDATE NOWAIT` khi A vẫn mở.

**Kỳ vọng:** B nhận `55P03` và rollback; A được release qua latch trong finally.

**Bẫy:** đừng yêu cầu cả A và B đều acquire lock trước một barrier chung. B không thể báo latch khi nó còn đang bị chặn bởi lock của A.

### Bài tập E — Tích hợp JPA @Version

**Đề:** định nghĩa entity có `@Version` và viết hai service calls độc lập đọc cùng entity version. Quan sát optimistic locking exception tại flush/commit.

**Hướng giải:** mỗi thread có transaction/persistence context riêng qua Spring proxy; không share EntityManager và không gắn `@Transactional` test method để mong child workers cùng transaction. Sau failure, observer query từ transaction mới.

### Bài tập F — API 409 nhưng DB side effect còn tồn tại

**Đề:** hai request A/B cạnh tranh; API trả một 201, một 409, nhưng query cho thấy loser vẫn có outbox row.

**Hỏi:** có thể PASS không?

**Đáp án:** không. Error mapping đúng HTTP chưa đủ; cần đồng transaction/rollback giữa stock, reservation và outbox. Assert no loser side effects đã commit. Nếu Kafka đã publish trước commit, phải sửa thiết kế theo transactional outbox.

### Bài tập G — Retry và unknown outcome

**Đề:** client bị timeout khi server có thể đã commit reservation. Client retry cùng request key nhưng application trừ stock lần nữa.

**Hướng giải:** unique request key/idempotency record, trả outcome cũ hoặc reconcile; không dùng request key mới. Test query committed stock/reservation/outbox sau hai attempts và assert chỉ một business effect.

### Bài tập H — CI timeout chỉ khi bật parallel

**Đề:** chạy một mình PASS, bật parallel timeout ở `bothRead.await`.

**Checklist điều tra:** pool max size có ít nhất hai connections? Fixture đã commit? Worker B có ném exception trước countDown? Một test khác có xóa cùng row không? Spring context/container có bị stop sớm không? `statement_timeout` và CPU Docker có đủ không?

**Kết luận:** timeout là **không đạt precondition** cho test, không phải optimistic conflict.

### Bài tập I — Deadlock hai SKUs

**Đề:** A khóa SKU-X rồi muốn Y; B khóa Y rồi muốn X. Dùng barrier tạo interleaving này trong PostgreSQL test container riêng.

**Kỳ vọng:** PostgreSQL có thể trả `40P01` và rollback một transaction; sau khi xử lý, không có partial business effect. Đề xuất fix: lock SKU theo thứ tự toàn cục nhất quán, retry transaction từ đầu khi safe.

### Bài tập J — Đánh giá ba chiến lược

Với stock=100 và hai requests trừ 10, trình bày outcomes cho: stale overwrite, optimistic CAS không retry, atomic conditional decrement. Chỉ ra chiến lược nào dùng một UPDATE, chiến lược nào tạo business conflict và cách test không phụ thuộc người thắng.

**Hướng giải:** tương ứng (2 success nhưng final90 sai), (1 success + 1 conflict, final90 đúng contract không retry), (2 success, final80). Không được so outcome chỉ bằng stock final nếu API trả số success sai.

### Bài tập K — Bonus: multi-row transfer

**Đề:** chuyển 5 units từ SKU-X sang SKU-Y trong một transaction. Hai workers thực hiện X→Y và Y→X đồng thời.

**Yêu cầu:** lock rows theo thứ tự khóa thống nhất, không có stock âm, tổng inventory không đổi, timeout hữu hạn. Nếu database phát deadlock, rollback/retry theo policy và không có partial updates.

## 24. Checklist nộp bài và đưa vào CI

### 24.1. Tiền đề transaction và fixture

- [ ] Bài test ghi rõ business contract và final invariants.
- [ ] Hai worker dùng **hai JDBC Connections** hoặc hai Spring-managed transactions/persistence contexts độc lập.
- [ ] Fixture `sku` được tạo duy nhất theo test và commit trước khi workers bắt đầu.
- [ ] Database thực chạy bằng PostgreSQL Testcontainers phiên bản phù hợp.
- [ ] Isolation level của test được đặt/ghi và đúng mục tiêu.
- [ ] Connection pool hỗ trợ đồng thời ít nhất hai transactions.
- [ ] Không dùng mocked repository hoặc H2 để kết luận lock semantics của PostgreSQL.

### 24.2. Kích hoạt xung đột

- [ ] Barrier buộc **cả hai đọc version cũ trước khi UPDATE**.
- [ ] `bothRead` và `releaseWrites` có timeout/release trong finally.
- [ ] Không dùng `Thread.sleep` như điều kiện chứng minh race.
- [ ] Không đặt barrier sau khi cả hai phải acquire cùng exclusive row lock.
- [ ] Test không giả định thread A/B nào thắng.
- [ ] Nếu dùng `@Version`, không có JPQL/native bulk update bypass guard ngoài ý muốn.

### 24.3. Oracle và commit

- [ ] Test phân biệt COMMITTED, VERSION_CONFLICT, SQLSTATE errors và TIMEOUT.
- [ ] Với optimistic no-retry: một success, một conflict, final90/version1.
- [ ] Với atomic decrement từ100: hai success, final80/version2.
- [ ] Với stock không đủ: không có over-selling/negative quantity.
- [ ] Observer query **sau khi** both futures hoàn tất trên connection/transaction mới.
- [ ] Statement updateCount không được coi là commit trước `commit()`.
- [ ] PostgreSQL failed transaction được rollback trước khi query lại.
- [ ] API status/error code phù hợp với outcome thực và không che partial side effects.

### 24.4. Messaging, cleanup và CI

- [ ] Nếu có outbox, winner event commit cùng stock/reservation; loser không có committed event.
- [ ] Kafka consumer completion được chờ theo eventId, không suy từ producer ack.
- [ ] Duplicate/retry có requestKey/eventId idempotent và không trừ stock trùng.
- [ ] Cleanup chỉ xóa owner SKU/rows sau khi workers/listeners liên quan đã terminal.
- [ ] Không reset/kill shared container, truncate global table hoặc xóa topic chung.
- [ ] Timeouts, SQLSTATE, initial snapshot, update counts, commit/rollback và final state được log đã redacted.
- [ ] CI giữ first failure artifacts nếu rerun PASS.
- [ ] Không tuyên bố full determinism; barrier chỉ điều khiển một mốc interleaving.
- [ ] Code minh họa được điều chỉnh theo version, schema, migration và transaction policy của ứng dụng trước khi chạy thực.

### 24.5. Tiêu chí đánh giá bài thực hành

| Mức | Người học chứng minh được |
|---|---|
| Đạt cơ bản | Hai transaction thật, barrier đúng, lost update demo |
| Đạt tốt | Optimistic CAS: 1 commit/1 conflict, final state đã commit chính xác |
| Đạt sâu | So sánh atomic decrement và NOWAIT, xử lý SQLSTATE/rollback |
| Đạt ứng dụng | Spring service/API contract, outbox/idempotency và CI isolation |
| Chưa đạt | Chỉ sleep rồi chạy hai threads, assert no exception hoặc query state chưa commit |

## 25. Tổng kết

**Tái hiện xung đột cập nhật bằng hai giao dịch đồng thời là bài học về ranh giới transaction và chất lượng oracle**, không chỉ là “chạy hai luồng cùng lúc”. Một integration test đúng phải tạo hai connections/transactions thật, buộc cả hai đọc cùng version trước khi ghi, để PostgreSQL tự quyết định lock scheduling, sau đó quan sát **ai commit, ai conflict và database cuối cùng ở trạng thái nào**.

Ba kết quả cần nhớ:

- **Stale overwrite thiếu guard:** hai giao dịch có thể cùng commit, final stock sai (lost update).
- **Optimistic CAS không retry:** một commit, một conflict, final stock đúng với **một operation thành công**.
- **Atomic conditional UPDATE:** cả hai có thể thành công nếu stock đủ, hoặc một bị từ chối khi stock cạn; invariant không bán vượt tồn phải giữ.

Khi đưa phép thử vào Spring Boot, JUnit, Testcontainers và CI, cần chú ý transaction proxy, connection pool, fixture đã commit, async side effects/outbox và cleanup đúng owner. Barrier tạo **điều kiện tranh chấp có thể tái lập**, còn assertions dựa trên outcomes và committed state giúp test ổn định dù người thắng thay đổi. Đây là cách xây một regression test thực sự bảo vệ dữ liệu trước concurrency race thay vì chỉ tăng sleep hoặc thời gian timeout.
