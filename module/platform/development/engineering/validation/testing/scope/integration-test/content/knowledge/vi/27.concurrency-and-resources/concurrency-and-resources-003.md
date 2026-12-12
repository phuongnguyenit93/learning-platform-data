# Kiểm tra lost update, xung đột khóa và cập nhật nguyên tử

## 1. Bối cảnh: test tuần tự xanh nhưng dữ liệu vẫn sai khi chạy song song

Trong chương **Đồng thời và tài nguyên** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ test đáng tin cậy trong CI.

Giả sử service quản lý điểm thưởng. Ban đầu tài khoản Alice có 100 điểm. Hai request đồng thời đều cộng 10 điểm:

```text
Tài khoản Alice: 100
Request A: +10
Request B: +10
Kỳ vọng cuối: 120
```

Một implementation đọc giá trị rồi tự tính trong Java có thể dẫn đến:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as PostgreSQL
    A->>DB: SELECT balance -> 100
    B->>DB: SELECT balance -> 100
    A->>A: newBalance = 110
    B->>B: newBalance = 110
    A->>DB: UPDATE balance = 110; COMMIT
    B->>DB: UPDATE balance = 110; COMMIT
    Note over DB: Final = 110 thay vì 120
```

Đây là **lost update**: hai thay đổi nghiệp vụ hợp lệ nhưng một thay đổi bị ghi đè. Nếu test chỉ gọi `addPoints(10)` tuần tự hai lần, kết quả thường là 120 và bug bị bỏ sót.

Ngoài lost update, hệ thống có thể gặp:

- Hai giao dịch cùng mua đơn vị hàng tồn cuối, dẫn tới oversell.
- Một transaction giữ row lock quá lâu, transaction khác timeout.
- Hai giao dịch khóa các hàng theo thứ tự đối nghịch, tạo **deadlock**.
- Một transaction thất bại giữa các câu UPDATE nhưng dữ liệu trước đó vẫn bị commit vì transaction boundary sai.
- Optimistic locking phát hiện conflict, nhưng exception bị nuốt rồi báo HTTP 200.
- Retry toàn bộ thao tác sau `40001`/`40P01` làm gửi email/thanh toán hai lần nếu external side effect không idempotent.
- Test dùng chung transaction/connection hoặc không phối hợp thời điểm giao dịch, nên tưởng đang kiểm tra concurrency nhưng thực chất mọi thứ chạy tuần tự.

**Mục tiêu học tập:** tái hiện race một cách xác định, giải thích tác động của PostgreSQL MVCC/isolation, so sánh atomic SQL update, optimistic/pessimistic locking, kiểm tra lock wait/timeout/deadlock và rollback, thiết kế bộ JUnit + Spring TestContext + PostgreSQL Testcontainers ổn định.

> **Nguyên tắc:** kiểm thử concurrency phải làm cho **các thao tác thật cạnh tranh trên cùng tài nguyên**, quan sát trạng thái **đã commit**, và chứng minh bất biến nghiệp vụ. Không được suy từ hai threads được tạo ra rằng hai transaction đã thực sự chồng lấp.

## 2. Phân biệt các hiện tượng cạnh tranh

| Hiện tượng | Mô tả ngắn | Bất biến quan trọng |
| --- | --- | --- |
| **Lost update** | Hai transaction cùng đọc giá trị cũ và ghi kết quả tính toán, thay đổi sau ghi đè thay đổi trước | Không mất bất kỳ thay đổi đã được chấp nhận. |
| **Dirty read** | Đọc dữ liệu chưa commit của giao dịch khác | Không tin dữ liệu có thể rollback; PostgreSQL không cung cấp dirty read ngay cả khi khai báo READ UNCOMMITTED. |
| **Non-repeatable read** | Đọc cùng hàng hai lần trong một transaction, nhận giá trị khác sau commit của transaction khác | Snapshot/read semantics phải theo hợp đồng. |
| **Phantom/read anomaly** | Kết quả truy vấn theo predicate thay đổi do rows được thêm/sửa/xóa | Bảo vệ điều kiện tổng hợp khi cần, ví dụ quota hoặc seat count. |
| **Write skew** | Hai transaction đọc cùng quy tắc tổng hợp rồi cập nhật các hàng khác nhau, phá bất biến | Cần lock/check constraint/serialization phù hợp. |
| **Lock contention** | Hai transaction cạnh tranh cùng row/table lock, một phải chờ | Có timeout hữu hạn, không giữ lock quá lâu. |
| **Deadlock** | Các transaction chờ vòng tròn tài nguyên của nhau | Một transaction bị abort, retry an toàn/giới hạn. |
| **Atomicity violation** | Một nghiệp vụ gồm nhiều cập nhật nhưng chỉ một phần commit | Hoặc tất cả thay đổi DB cùng commit, hoặc rollback. |
| **Duplicate side effect** | Retry transaction gửi thông báo/thanh toán nhiều lần | Cần outbox/idempotency theo ranh giới ngoài DB. |

Các hiện tượng khác nhau cần **test oracle** khác nhau. Một test cuối cùng thấy balance đúng chưa chứng minh không có deadlock; một test nhận lock timeout chưa chứng minh không mất cập nhật khi cả hai request đều thành công.

### 2.1. Tách safety và liveness

**Safety** là điều không được xảy ra: tồn kho âm, số điểm mất, chuyển tiền chỉ debit không credit, hai người cùng đặt một ghế duy nhất.

**Liveness** là điều hệ thống cần tiến tới: request không kẹt vô hạn, transaction timeout có response hợp lý, retry sau deadlock cuối cùng hoàn thành hoặc trả lỗi xác định.

Để kiểm tra safety, assert **bất biến dữ liệu cuối** và kết quả của **từng operation**, không chỉ số lượng threads. Để kiểm tra liveness, đặt deadline hữu hạn cho futures, locks và test; một timeout test không tự chứng minh hệ thống deadlock vĩnh viễn.

## 3. PostgreSQL MVCC và mức cô lập ảnh hưởng kết quả thế nào?

PostgreSQL sử dụng **MVCC – Multi-Version Concurrency Control**. Một lần đọc thông thường và một lần ghi có quy tắc visibility/locking khác nhau; không thể chỉ nhìn `@Transactional` rồi kết luận đã chống lost update.

### 3.1. READ COMMITTED – mức mặc định thường gặp

Ở PostgreSQL `READ COMMITTED`:

- Mỗi statement thông thường đọc dữ liệu đã commit theo snapshot tại thời điểm bắt đầu statement.
- Hai transaction có thể cùng `SELECT balance` và thấy 100.
- Khi cả hai thực hiện `UPDATE account SET balance = 110`, transaction thứ hai có thể phải **chờ row lock** cho tới khi transaction đầu commit.
- Sau khi chờ xong, nếu câu UPDATE vẫn đặt một **giá trị đã tính trước** là 110, kết quả cuối có thể là **110**, tức lost update.
- Ngược lại, `UPDATE account SET balance = balance + 10` tự tính trên giá trị row sau khi khóa/đánh giá cập nhật, nên hai lần cộng có thể cho 120.

Đây là khác biệt quyết định: **PostgreSQL ngăn hai UPDATE sửa cùng row một cách hoàn toàn đồng thời, nhưng không tự sửa logic read–modify–write stale ở phía ứng dụng**.

### 3.2. REPEATABLE READ và SERIALIZABLE không phải “cứ retry là xong”

Trong PostgreSQL, `REPEATABLE READ` dùng snapshot ổn định trong transaction và có thể từ chối cập nhật row đã bị transaction khác sửa kể từ snapshot, trả lỗi serialization như `SQLSTATE 40001`. `SERIALIZABLE` phát hiện thêm những lịch tương tác không thể sắp thứ tự tuần tự hợp lệ, có thể abort một transaction với `40001`.

**Hệ quả:** test lost update được thiết kế để thấy **cả hai commit nhưng final sai** phải chủ động dùng `READ COMMITTED` nếu muốn tái hiện đúng bug đó trên PostgreSQL; khi đổi sang `REPEATABLE READ` hoặc `SERIALIZABLE`, một bên có thể thất bại thay vì ghi đè âm thầm. Điều đó không có nghĩa business flow đã xử lý đúng: ứng dụng còn phải quyết định retry hay trả conflict, và đảm bảo retry không làm side effect trùng.

### 3.3. Bảng so sánh theo mục tiêu kiểm thử

| Kiểu update | READ COMMITTED (PostgreSQL) | REPEATABLE READ/SERIALIZABLE (PostgreSQL) | Test nên assert |
| --- | --- | --- | --- |
| `SELECT` rồi `UPDATE balance = staleValue` | Có thể mất update nếu cả hai commit | Một transaction có thể bị abort do conflict | Final balance và số successful operations. |
| `UPDATE balance = balance + delta` | Hai updates cùng hàng được tuần tự hóa nhờ row lock | Có thể cần retry khi snapshot conflict | Tổng delta của các commits được giữ. |
| `UPDATE ... WHERE version = expected` | Một bên update 1 row, bên kia update 0 row | Có thể có serialization failure thay vì 0 row ở lịch phù hợp | Không ghi đè; conflict rõ. |
| `SELECT ... FOR UPDATE` rồi tính | Bên thứ hai chờ/timeout và đọc giá trị sau khóa | Tùy snapshot/isolation có thể phát sinh serialization error | Mutual exclusion và không giữ lock vô hạn. |
| Hai cập nhật trên hai row theo predicate chung | Có thể write skew | SERIALIZABLE có khả năng abort lịch không hợp lệ | Bất biến tổng hợp được bảo vệ. |

**Không đồng nhất tên mức isolation giữa các DBMS.** PostgreSQL và MySQL/InnoDB có chi tiết khác nhau; H2/in-memory DB không phải thay thế đáng tin cho PostgreSQL lock semantics. Nếu production dùng PostgreSQL, Testcontainers PostgreSQL có giá trị lớn.

## 4. Chọn đúng bằng chứng: statement, transaction hay kết quả API?

```mermaid
flowchart LR
    API["HTTP request / JUnit caller"] --> S["Spring service"]
    S --> TX["Transaction boundary"]
    TX --> JDBC["JPA / JDBC"]
    JDBC --> PG[("PostgreSQL Testcontainers")]
    PG --> OBS["Connection/transaction mới quan sát commit"]
    OBS --> ASSERT["Invariant + operation result + SQLState"]
```

| Đích quan sát | Chứng minh | Chưa chứng minh |
| --- | --- | --- |
| Row count của `UPDATE` | Một câu SQL có/không sửa row dự kiến | Toàn transaction đã commit, hoặc API phản hồi đúng. |
| Exception `OptimisticLockingFailureException` | Xung đột được framework nhận diện | Dữ liệu sau rollback đúng nếu chưa query ngoài transaction. |
| Query bằng connection mới sau hai futures hoàn tất | Trạng thái DB đã commit của các transactions | HTTP mapping, outbox/message đúng. |
| MockMvc/real HTTP 409 Conflict | API phát hiện và map conflict | SQL lock/constraint production hoạt động nếu repository bị mock. |
| Query outbox/event ledger | DB đã ghi ý định phát event trong transaction | Broker/external consumer đã xử lý. |
| Query resource pool metrics | Có/không leak connections/threads theo cửa sổ test | Không chứng minh mọi lịch chạy về sau đều an toàn. |

Nếu đề bài cần chứng minh lost update trong service và PostgreSQL, **không mock repository**. Nếu đề bài chỉ cần map `DataIntegrityViolationException` thành HTTP 409, một web-layer test có thể đủ; không cần container cho mọi testcase.

### 4.1. Điều kiện nền để test thật sự chạy song song

1. Có ít nhất hai **threads hoặc requests** độc lập cùng chạy.
2. Mỗi thread sử dụng **transaction/connection riêng**, không chia sẻ cùng một `EntityManager` hoặc `Connection`.
3. Dữ liệu fixture đã **commit trước khi hai workers bắt đầu**.
4. Dùng `CountDownLatch`/`CyclicBarrier` để định vị chính xác điểm read/lock/update.
5. Mỗi thao tác có deadline; `finally` giải phóng latch/worker pool.
6. Sau khi cả hai transaction đã hoàn tất, query lại từ transaction mới rồi kiểm tra final state.

Không tạo hai threads rồi gọi một helper bị `synchronized` trên cùng instance trước khi vào DB: test có thể vô tình tuần tự hóa chính điều cần kiểm tra.

## 5. Anti-pattern: test đặt `@Transactional` trên chính phương thức JUnit

Ví dụ dễ gây hiểu nhầm:

```java
@Transactional
@Test
void supposedlyConcurrentTest() {
    jdbc.update(
        "INSERT INTO wallets(id, balance, version) VALUES (?, 100, 0)",
        walletId);
    // Chạy hai threads để cập nhật walletId ...
}
```

Spring TestContext bắt đầu transaction gắn với thread chạy test. Dữ liệu chèn trong test transaction có thể **chưa commit**, nên threads khác dùng connections riêng **không nhìn thấy row**. Sau khi test kết thúc, rollback mặc định còn có thể che việc một worker đã commit thật.

**Đúng với test concurrency xuyên threads:** không đặt outer `@Transactional` trên test method; tạo fixture bằng JDBC auto-commit hoặc transaction ngắn đã commit; cho mỗi worker một transaction độc lập qua Spring bean/`TransactionTemplate`; kiểm tra trạng thái sau commit; cleanup theo ID riêng.

Nếu cần kiểm tra một chương trình tự quản lý transaction với `TestTransaction`, phải chủ động `flagForCommit`/`end` trước khi các threads bắt đầu, và hiểu dữ liệu đã commit sẽ **không** tự rollback lúc teardown.

## 6. Lược đồ thử nghiệm: wallet, stock và transfer

Ba tình huống nghiệp vụ:

- **Wallet:** hai cộng điểm 10 không được mất một lần cộng.
- **Stock:** hai người mua đơn vị tồn cuối không thể cùng thành công nếu tồn kho chỉ 1.
- **Transfer:** chuyển từ ví A sang B phải debit và credit trong **một transaction**; không commit một nửa.

Schema PostgreSQL dành riêng bài học:

```sql
CREATE TABLE wallets (
    id UUID PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE stock_items (
    sku VARCHAR(100) PRIMARY KEY,
    quantity BIGINT NOT NULL CHECK (quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE transfers (
    transfer_id UUID PRIMARY KEY,
    source_wallet UUID NOT NULL REFERENCES wallets(id),
    target_wallet UUID NOT NULL REFERENCES wallets(id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('COMPLETED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Các constraints là **lưới an toàn tại DB**, không thay thế thuật toán giao dịch. `CHECK(balance >= 0)` chặn giá trị âm đã được ghi, nhưng nó không ngăn lost update khiến balance = 110 thay vì 120; dữ liệu sai vẫn không âm. `UNIQUE transfer_id` có thể chống xử lý lại một transfer identity, nhưng nếu lần retry tạo transfer ID mới thì vẫn có thể debit hai lần.

### 6.1. Fixture phải khác nhau cho từng test

```text
Test 1: walletId = UUID.randomUUID()
Test 2: walletId = UUID.randomUUID()
Test 3: sku = "sku-" + UUID.randomUUID()
Test 4: transferId = UUID.randomUUID()
```

Không dùng ID cố định `wallet-1` khi các tests chạy song song trên shared container; một transaction của test trước có thể đang chờ lock hoặc để lại state. Mỗi test sở hữu đúng các IDs đã tạo và cleanup có kiểm soát sau khi tất cả worker futures hoàn tất.

### 6.2. Tại sao dùng `BIGINT` thay vì `double`?

Tiền/điểm có thể biểu diễn dưới đơn vị nhỏ nhất bằng số nguyên (`minor units`). `double` làm nảy sinh sai số floating-point không liên quan đến concurrency; testcase lost update phải có expected result xác định. Với nghiệp vụ số tiền thực, cân nhắc `NUMERIC/BigDecimal` và quy tắc rounding phù hợp. Không chọn kiểu dữ liệu làm mờ nguồn lỗi.

## 7. Test harness Spring Boot + PostgreSQL Testcontainers

Ví dụ code ở các mục 7–12 dùng JUnit Jupiter, Spring Boot Test, Spring JDBC, TransactionTemplate, AssertJ và PostgreSQL Testcontainers. Project phải có migration/schema ở mục 6 (Flyway/Liquibase hoặc test setup tương đương) và các dependencies tương thích. Các đoạn Java có thể tách thành nhiều class/file nguồn như quy tắc Java thông thường.

### 7.1. Container và DataSource thật

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest(properties =
        "spring.datasource.hikari.maximum-pool-size=6")
@Testcontainers
class WalletConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager txManager;

    TransactionTemplate readCommittedTransaction() {
        TransactionTemplate template =
                new TransactionTemplate(txManager);
        template.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        template.setIsolationLevel(
                TransactionDefinition.ISOLATION_READ_COMMITTED);
        return template;
    }

    UUID newWallet(long balance) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO wallets(id, balance, version)
                VALUES (?, ?, 0)
                """, id, balance);
        return id;
    }

    long balance(UUID id) {
        Long value = jdbc.queryForObject(
                "SELECT balance FROM wallets WHERE id = ?",
                Long.class, id);
        return java.util.Objects.requireNonNull(value);
    }

    long version(UUID id) {
        Long value = jdbc.queryForObject(
                "SELECT version FROM wallets WHERE id = ?",
                Long.class, id);
        return java.util.Objects.requireNonNull(value);
    }

    // Các @Test bên dưới có thể đặt vào class này.
}
```

**Giả định:** Spring Boot application đã nạp datasource/transaction manager và schema qua migration thực. Nếu project bật các background jobs khác ở startup, cấu hình test phải cô lập chúng thay vì cho scheduler/consumer cập nhật cùng bảng. Không bọc `WalletConcurrencyIT` bằng `@Transactional`.

### 7.2. Không đưa toàn bộ hệ Kafka/API vào một test wallet đơn giản

Đối với lost update, boundary quan trọng là **JDBC/transaction/PostgreSQL**; thêm Kafka, Redis, HTTP stub sẽ làm CI chậm nhưng không giúp chứng minh hai SQL updates cạnh tranh. Khi API cần map conflict thành HTTP 409 hoặc transfer cần outbox, hãy có test rộng hơn ở đúng ranh giới đó.

### 7.3. Dùng database clock và isolation đã định nghĩa

PostgreSQL `READ COMMITTED` thường mặc định, nhưng integration test nên chỉ rõ nếu kết quả phụ thuộc mức isolation. Trong `TransactionTemplate` ta đã set `ISOLATION_READ_COMMITTED`. Khi chạy cùng thread không có active outer transaction, mỗi `execute(...)` bắt đầu một transaction mới; khi chạy từ threads khác nhau, Spring transaction context được quản lý theo thread, không tự chia sẻ.

## 8. Tái hiện lost update một cách xác định

Đầu tiên, ta **chủ động kiểm chứng một implementation sai** để nhìn thấy race. Một bài thực hành phát hiện bug có thể assert final = 110 và ghi rõ đây là **demonstration của lỗi**, không phải kỳ vọng production. Khi sửa implementation, acceptance test phải đòi final = 120.

### 8.1. Helper chạy hai workers trong threads độc lập

Đặt helper sau trong `WalletConcurrencyIT`:

```java
import java.util.List;
import java.util.concurrent.*;

private <T> List<T> runTwo(
        Callable<T> first,
        Callable<T> second) throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<T> a = pool.submit(first);
        Future<T> b = pool.submit(second);

        T resultA = a.get(30, TimeUnit.SECONDS);
        T resultB = b.get(30, TimeUnit.SECONDS);
        return List.of(resultA, resultB);
    } finally {
        pool.shutdownNow();
        if (!pool.awaitTermination(
                10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Worker threads did not stop");
        }
    }
}
```

Hai `Callable` được submit trước khi thread test gọi `Future#get`, nên `get` tuần tự **không** làm cho công việc của hai threads chạy tuần tự. Mỗi future có timeout; `finally` dọn executor. Nếu worker bị kẹt trong JDBC driver không phản hồi interrupt, cần thêm **database statement/lock timeout** và test framework timeout thay vì trông chờ `shutdownNow` chắc chắn dừng được lệnh DB.

### 8.2. Hai transaction đọc cùng snapshot rồi ghi lại giá trị cũ

```java
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;

@Test
void demonstratesLostUpdateWhenWritingStaleValue()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier bothHaveRead = new CyclicBarrier(2);

    Callable<Long> unsafeAddTen = () ->
            readCommittedTransaction().execute(status -> {
                long oldBalance = balance(wallet);

                // Mỗi worker đã SELECT = 100 trước
                // khi bất kỳ worker nào được UPDATE.
                try {
                    bothHaveRead.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                long computed = oldBalance + 10L;
                jdbc.update("""
                        UPDATE wallets
                        SET balance = ?
                        WHERE id = ?
                        """, computed, wallet);
                return oldBalance;
            });

    var reads = runTwo(unsafeAddTen, unsafeAddTen);

    assertThat(reads)
            .containsExactlyInAnyOrder(100L, 100L);
    assertThat(balance(wallet))
            .isEqualTo(110L); // BUG DEMO: đáng lẽ 120!
}
```

**Vì sao test tái hiện được bug?**

1. Fixture balance = 100 đã commit.
2. Transaction A và B đều `SELECT` trước `bothHaveRead.await`.
3. Barrier yêu cầu cả hai đã đọc xong rồi mới cho UPDATE bắt đầu.
4. Mỗi transaction tính `oldBalance + 10` từ **cùng giá trị 100**.
5. Ở `READ COMMITTED`, hai `UPDATE` lên một row sẽ tranh lock; giao dịch thứ hai có thể chờ giao dịch đầu commit, nhưng nó vẫn truyền **literal 110**.
6. Cả hai commits thành công, final = 110: một lần cộng bị mất.

**Đây là regression demonstration cho code sai.** Không để một acceptance test production đòi “final 110” như dấu hiệu hệ thống đúng. Sau khi fix, thay oracle bằng 120 và chạy trên logic service thực.

### 8.3. Vì sao `Thread.sleep(100)` không phải cách tái hiện race?

Nếu chỉ:

```java
Thread a = new Thread(() -> unsafeAddTen(wallet));
Thread b = new Thread(() -> unsafeAddTen(wallet));
a.start();
Thread.sleep(100);
b.start();
```

thì scheduling có thể làm A đã commit trước khi B đọc, test final = 120 và bug bị che. `CyclicBarrier` xác định **đúng điểm cần chồng lấp**: cả hai đã lấy giá trị cũ trước khi update. Đây là **controlled interleaving**, không phải “cố tạo áp lực tải” bằng số threads lớn.

### 8.4. Hai commits thành công nhưng final sai là tín hiệu mạnh hơn một exception

Lost update dưới read–modify–write kiểu này không nhất thiết ném exception. Nếu test chỉ assert “cả hai futures không throw”, nó sẽ xanh dù final sai. Cần assert:

```text
Initial = 100
Accepted operations = [+10, +10]
Committed expected = 100 + 10 + 10 = 120
Actual = 110 -> lost update
```

Với nghiệp vụ có thao tác nạp/rút, còn phải kiểm tra tổng hợp ledger và từng operation ID để phân biệt một operation bị từ chối hợp lệ với một operation đã báo success nhưng bị ghi đè.

## 9. Cách sửa 1: SQL atomic update

Đối với phép cộng/trừ số lượng đơn giản, cách thường hiệu quả là **đưa phép tính vào một câu UPDATE trên chính database**:

```sql
UPDATE wallets
SET balance = balance + :delta,
    version = version + 1
WHERE id = :walletId;
```

Tại PostgreSQL `READ COMMITTED`, các updates cùng row được điều phối bằng row lock. Khi transaction thứ hai cập nhật, biểu thức `balance + delta` dùng giá trị cập nhật phù hợp của row được xử lý, thay vì một literal `oldBalance` đã bị stale trong Java.

### 9.1. Integration test: hai cộng điểm đều được giữ

```java
@Test
void atomicSqlIncrementPreservesBothUpdates()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier startUpdates = new CyclicBarrier(2);

    Callable<Integer> increment = () ->
            readCommittedTransaction().execute(status -> {
                try {
                    startUpdates.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE wallets
                        SET balance = balance + 10,
                            version = version + 1
                        WHERE id = ?
                        """, wallet);
            });

    assertThat(runTwo(increment, increment))
            .containsExactlyInAnyOrder(1, 1);

    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

**Oracle gồm ba phần:** mỗi operation có affected row count = 1, final balance = 120 và version = 2. Nếu chỉ kiểm tra balance, bạn có thể bỏ sót một failure được retry hoặc một version update không đồng bộ.

### 9.2. Với phép trừ, dùng conditional atomic update

Giả sử tồn kho là 1, hai request đều mua một đơn vị. Không nên đọc `quantity`, kiểm tra trong Java rồi ghi kết quả:

```java
if (readQuantity(sku) >= 1) {
    setQuantity(sku, readQuantity(sku) - 1);
}
```

Hai requests cùng đọc 1 sẽ đều tin rằng có hàng. Câu SQL an toàn hơn:

```sql
UPDATE stock_items
SET quantity = quantity - 1,
    version = version + 1
WHERE sku = :sku
  AND quantity >= 1;
```

**Đọc affected rows:**

- `1` nghĩa một giao dịch đã trừ tồn thành công.
- `0` nghĩa hàng không đủ hoặc SKU không tồn tại; service phải phân biệt theo contract nếu cần.
- Mọi response báo mua thành công phải tương ứng với **một cập nhật commit thành công**, không chỉ với việc check inventory trước đó.

### 9.3. Integration test: chỉ một người mua được đơn vị cuối

Trong `WalletConcurrencyIT` hoặc test class tương đương:

```java
@Test
void lastStockUnitCanBeBoughtOnlyOnce()
        throws Exception {

    String sku = "sku-" + UUID.randomUUID();
    jdbc.update("""
            INSERT INTO stock_items(sku, quantity, version)
            VALUES (?, 1, 0)
            """, sku);

    CyclicBarrier start = new CyclicBarrier(2);

    Callable<Integer> purchaseOne = () ->
            readCommittedTransaction().execute(status -> {
                try {
                    start.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE stock_items
                        SET quantity = quantity - 1,
                            version = version + 1
                        WHERE sku = ? AND quantity >= 1
                        """, sku);
            });

    assertThat(runTwo(purchaseOne, purchaseOne))
            .containsExactlyInAnyOrder(1, 0);

    Long finalStock = jdbc.queryForObject(
            "SELECT quantity FROM stock_items WHERE sku = ?",
            Long.class, sku);
    assertThat(finalStock).isZero();
}
```

Ở PostgreSQL `READ COMMITTED`, transaction thứ hai khi tiếp tục sau row lock sẽ đánh giá lại điều kiện phù hợp; `quantity >= 1` trở thành false khi quantity đã là 0, nên update 0 rows. Bất biến là **không oversell**, không nhất thiết là **cả hai requests phải thành công**.

### 9.4. Atomic SQL không phải magic cho mọi nghiệp vụ

`UPDATE balance = balance + delta` phù hợp với phép tăng độc lập. Với quyết định phức tạp dựa trên nhiều rows (ví dụ “chỉ cho rút tiền nếu tổng tài khoản cùng nhóm còn trên hạn mức”), một UPDATE trên một row có thể **không bảo vệ bất biến liên hàng**. Cần ràng buộc DB, lock/chốt thứ tự hoặc SERIALIZABLE/retry theo mô hình giao dịch thật.

**Kết luận:** atomic update giảm lost update trên row được sửa, nhưng không tự giải quyết write skew, idempotency request, multi-resource atomicity hay HTTP side effects.

## 10. Cách sửa 2: Compare-and-swap bằng version

Khi nghiệp vụ phải lấy một object, tính nhiều fields hoặc cập nhật theo phiên bản, dùng **optimistic concurrency control (OCC)** với `version`.

```text
Read: (balance=100, version=0)
Decide: new balance=110
Write:
    UPDATE ... SET balance=110, version=1
    WHERE id=? AND version=0
```

Nếu transaction khác đã tăng version từ 0 lên 1, câu UPDATE trả **0 affected rows**. Ứng dụng phải **phát hiện** và quyết định trả conflict hoặc retry **toàn bộ thao tác trên snapshot mới**.

### 10.1. SQL compare-and-swap

```sql
UPDATE wallets
SET balance = :newBalance,
    version = version + 1
WHERE id = :walletId
  AND version = :expectedVersion;
```

Ở `READ COMMITTED`, hai transaction cùng dùng expectedVersion = 0 sẽ cạnh tranh row lock. Một update thành công và tăng version; transaction kia khi tiếp tục sẽ thấy điều kiện version không còn thỏa và update 0 rows. Không có lost update âm thầm; **một request có thể bị báo conflict**.

### 10.2. Integration test: hai writers cùng version, một thắng

```java
record WalletSnapshot(long balance, long version) {}

WalletSnapshot snapshot(UUID wallet) {
    return jdbc.queryForObject("""
            SELECT balance, version
            FROM wallets
            WHERE id = ?
            """,
            (rs, rowNum) -> new WalletSnapshot(
                    rs.getLong("balance"),
                    rs.getLong("version")),
            wallet);
}

@Test
void compareAndSwapRejectsStaleWriter()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier bothRead = new CyclicBarrier(2);

    Callable<Integer> casAddTen = () ->
            readCommittedTransaction().execute(status -> {
                WalletSnapshot original = snapshot(wallet);

                try {
                    bothRead.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE wallets
                        SET balance = ?,
                            version = version + 1
                        WHERE id = ? AND version = ?
                        """,
                        original.balance() + 10,
                        wallet,
                        original.version());
            });

    assertThat(runTwo(casAddTen, casAddTen))
            .containsExactlyInAnyOrder(1, 0);

    assertThat(balance(wallet)).isEqualTo(110L);
    assertThat(version(wallet)).isEqualTo(1L);
}
```

**Tại sao final = 110 ở đây không phải lost update bug?** Vì chỉ **một** operation được chấp nhận, operation thứ hai **bị từ chối rõ ràng** bởi affected rows = 0. Nếu service báo cả hai requests thành công dù một CAS trả 0, đó **lại là bug**. Nếu business yêu cầu cả hai lần cộng đều thành công, service phải retry operation thua trên version mới hoặc dùng atomic increment.

### 10.3. Trả conflict hay retry?

| Loại thao tác | Chiến lược phù hợp | Điểm cần test |
| --- | --- | --- |
| Cập nhật form người dùng dựa trên snapshot | HTTP 409/412 + phiên bản hiện tại | Client biết thao tác chưa áp dụng, không báo 200 giả. |
| Cộng điểm độc lập | Atomic SQL hoặc retry CAS có giới hạn | Hai thao tác chấp nhận cuối cùng đều được áp dụng. |
| Sửa tài liệu nhiều field | OCC và báo conflict để người dùng merge | Không ghi đè chỉnh sửa của người khác. |
| Thanh toán/side effect ngoài DB | Retry có idempotency/outbox rõ | Không gửi payment request lần hai vì retry transaction. |

Không retry bằng cách giữ nguyên `newBalance=110` và `expectedVersion=0` nhiều lần; nó sẽ luôn thất bại sau khi version đổi. Retry đúng nghĩa cần **đọc lại snapshot, tính lại quyết định nghiệp vụ rồi thử CAS**, với giới hạn attempts và backoff hợp lý.

### 10.4. Không nuốt kết quả CAS 0 rows

```java
int updated = jdbc.update(casSql, ...);
if (updated != 1) {
    throw new OptimisticLockingFailureException(
            "Wallet was modified concurrently");
}
```

Tên exception từ Spring DAO có thể được ánh xạ thành HTTP 409 hoặc domain conflict theo hợp đồng. Trong một transaction JPA, optimistic conflict thường được ném tại `flush`/commit; service cần xử lý ngoài transaction bị đánh dấu rollback-only, không cố “sửa lại” trên cùng persistence context lỗi.

## 11. Optimistic locking trong Spring Data JPA với `@Version`

JPA có optimistic locking tích hợp khi entity khai báo `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "wallets")
public class WalletEntity {

    @Id
    private UUID id;

    private long balance;

    @Version
    private long version;

    protected WalletEntity() {
    }

    public long getBalance() {
        return balance;
    }

    public long getVersion() {
        return version;
    }

    public void addPoints(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }
        balance = Math.addExact(balance, amount);
    }
}
```

Trong ví dụ:

- Entity map vào bảng `wallets` đã có `id`, `balance`, `version`; nếu project dùng Spring Data JPA, khai báo repository tương ứng.
- Khi entity được update qua JPA flush, provider có thể phát câu SQL kiểm tra version hiện tại và tăng version; SQL cụ thể phụ thuộc provider/version.
- Khi version đã thay đổi bởi transaction khác, JPA/Hibernate phát hiện optimistic conflict và ném exception thích hợp, thường được Spring translate sang họ `OptimisticLockingFailureException` hoặc `ObjectOptimisticLockingFailureException`.
- **Không** dùng `@Version` rồi tự viết native bulk update bỏ qua version nếu vẫn muốn OCC. Bulk JPQL/SQL update có thể bypass JPA entity version checking nếu không tự xử lý.

Một repository:

```java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface WalletJpaRepository
        extends JpaRepository<WalletEntity, UUID> {
}
```

Service:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletJpaService {

    private final WalletJpaRepository wallets;

    public WalletJpaService(WalletJpaRepository wallets) {
        this.wallets = wallets;
    }

    @Transactional
    public void addPoints(UUID id, long amount) {
        WalletEntity wallet = wallets.findById(id)
                .orElseThrow();
        wallet.addPoints(amount);
        // Hibernate dirty checking + @Version khi flush/commit.
    }
}
```

### 11.1. Khi nào exception xuất hiện?

JPA thay đổi entity trong persistence context; SQL UPDATE có thể **chưa được gửi ngay** khi gọi setter. Optimistic conflict có thể xuất hiện khi:

- `EntityManager.flush()` hoặc `repository.flush()`;
- một câu query yêu cầu flush trước;
- transaction commit ở cuối method `@Transactional`.

Vì vậy:

```java
wallet.addPoints(10);
assertThat(wallet.getBalance()).isEqualTo(110);
```

chưa chứng minh UPDATE đã commit, cũng chưa chứng minh một writer khác không ghi đè. Test cần kết thúc transaction, bắt failure từ transaction boundary, rồi query lại bằng persistence context/connection mới để tránh cache cấp một trả state chưa commit.

### 11.2. Thiết kế integration test JPA @Version

Một bài test đúng phải ép hai transactions load entity ở version 0 **trước khi** một trong hai flush:

```text
Given: Wallet(id=X, balance=100, version=0)
T1:     JpaRepository.findById(X) -> entity(version=0)
T2:     JpaRepository.findById(X) -> entity(version=0)
Gate:   release both transactions after successful reads
T1/T2: entity.addPoints(10); EntityManager.flush(); commit
Then:  một transaction thành công;
       transaction còn lại báo optimistic conflict
       (hoặc serialization failure theo isolation);
       final balance=110, version=1
       nếu chỉ một operation được chấp nhận.
```

Để tái hiện có kiểm soát, có thể dùng **test-only hook sau `findById`** hoặc hai `TransactionTemplate`/`EntityManager` độc lập; tránh nhét `CountDownLatch` vào domain service production. **Không chia sẻ cùng `EntityManager` giữa hai threads**, vì JPA EntityManager không thread-safe.

Khi tích hợp JPA, nên kiểm tra:

1. Exception được translate thành response `409 Conflict` hoặc domain error phù hợp; không báo success.
2. Transaction thua đã rollback, không ghi một phần audit/outbox trong cùng DB transaction.
3. Nếu retry, lần sau **load entity mới** từ transaction/context mới, không tiếp tục dùng stale managed entity.
4. Nếu gọi external side effect, chỉ phát sau commit qua outbox hoặc bảo vệ idempotency; không gửi trước khi biết JPA flush/commit thành công.

### 11.3. Tại sao không dùng đơn thuần `saveAndFlush` để “sửa” lost update?

`saveAndFlush` ép flush sớm hơn, nhưng không tự tạo business-version policy. Nếu entity không có `@Version`, một stale entity có thể vẫn ghi đè fields đã đổi; nếu có `@Version`, flush có thể giúp xung đột hiện ra sớm nhưng **không tự retry đúng**. Đừng đổi thứ tự gọi `save`/`flush` rồi tuyên bố concurrency safe mà không có integration test song song.

## 12. Cách sửa 3: Pessimistic locking – `SELECT ... FOR UPDATE`

Với read–modify–write cần bảo vệ một row trước khi tính, có thể khóa nó:

```sql
BEGIN;

SELECT balance
FROM wallets
WHERE id = :walletId
FOR UPDATE;

-- Tính ở ứng dụng sau khi đã sở hữu row lock.
UPDATE wallets
SET balance = :newBalance,
    version = version + 1
WHERE id = :walletId;

COMMIT;
```

Ở `READ COMMITTED`, transaction B muốn `SELECT ... FOR UPDATE` cùng row đang bị A khóa sẽ **chờ A commit/rollback** (trừ NOWAIT/SKIP LOCKED/timeout policy). Sau khi có lock, B sẽ đọc lại trạng thái phù hợp và tính từ balance mới, vì vậy hai lần cộng có thể đạt 120.

**Điều kiện rất quan trọng:** `SELECT FOR UPDATE` và `UPDATE` phải trong **cùng transaction/connection**. Nếu `SELECT FOR UPDATE` được gọi trong transaction đã commit trước lúc Java tính xong, lock bị giải phóng và không còn bảo vệ update.

### 12.1. Service với `TransactionTemplate`

```java
long lockAndAdd(UUID walletId, long delta) {
    return readCommittedTransaction().execute(status -> {
        Long current = jdbc.queryForObject("""
                SELECT balance
                FROM wallets
                WHERE id = ?
                FOR UPDATE
                """, Long.class, walletId);
        if (current == null) {
            throw new IllegalArgumentException("Wallet missing");
        }

        long updated = Math.addExact(current, delta);
        jdbc.update("""
                UPDATE wallets
                SET balance = ?,
                    version = version + 1
                WHERE id = ?
                """, updated, walletId);
        return updated;
    });
}
```

Đây là method minh họa đặt trong `WalletConcurrencyIT`/test service đã có `jdbc` và `readCommittedTransaction`; **không nên** dùng cho mọi kiểu read, vì row lock làm giảm concurrency. Với nhiều rows, lock theo thứ tự ổn định để giảm deadlock.

### 12.2. JPA pessimistic lock

Nếu dùng Spring Data JPA:

```java
import java.util.Optional;
import java.util.UUID;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface WalletJpaRepository
        extends JpaRepository<WalletEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select w from WalletEntity w where w.id = :id")
    Optional<WalletEntity> findForUpdate(
            @Param("id") UUID id);
}
```

Đoạn trên **mở rộng** repository ở mục 11 (không tạo interface trùng lặp trong source). Trong một service `@Transactional`, gọi `findForUpdate` rồi tính và flush. SQL thực/lock hints do JPA provider quyết định; muốn khẳng định PostgreSQL thực dùng `FOR UPDATE` đúng nơi, hãy kiểm tra behavior bằng **hai transaction cạnh tranh**, không chỉ nhìn `@Lock` annotation.

### 12.3. Pessimistic locking: ưu và nhược

Ưu điểm:

- Giảm stale read–modify–write nếu row được khóa đúng từ trước khi tính.
- Dễ diễn đạt quy tắc cần độc quyền sửa một row trong transaction.
- Có thể tránh retry conflict thường xuyên ở hot row trong một số workload.

Nhược điểm:

- Transaction khác phải chờ, tăng latency và nguy cơ exhaustion connection pool.
- Nếu khóa nhiều rows theo thứ tự khác nhau, có deadlock.
- Lock dài ảnh hưởng throughput; không nên giữ lock qua HTTP/Kafka/network.
- Một `SELECT FOR UPDATE` trên row không tồn tại **không** tự khóa “khoảng trống” như một mutex cho việc insert ở PostgreSQL READ COMMITTED; cần unique constraint hoặc khóa phù hợp với predicate.

Với phép cộng đơn giản, `UPDATE balance=balance+10` thường ít code/lock-holding time hơn việc đọc rồi khóa, tính, update. **Chọn giải pháp theo bất biến** thay vì mặc định pessimistic luôn tốt hơn optimistic.

## 13. Kiểm tra xung đột row lock với `NOWAIT`

Giả sử transaction A giữ lock trên ví X. Transaction B yêu cầu `FOR UPDATE NOWAIT`: PostgreSQL sẽ **báo lỗi ngay** thay vì đợi lock được trả.

Lỗi thường có `SQLSTATE 55P03 (lock_not_available)`. Spring có thể dịch thành một subtype của `DataAccessException`; không nên viết assertion phụ thuộc một message tiếng Anh chính xác của driver.

### 13.1. Helper tìm SQLSTATE trong exception chain

```java
import java.sql.SQLException;

static boolean hasSqlState(
        Throwable failure, String expected) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (current instanceof SQLException sql
                && expected.equals(sql.getSQLState())) {
            return true;
        }
    }
    return false;
}
```

SQLSTATE có ích khi test PostgreSQL-specific behavior:

| SQLSTATE | Nhóm lỗi |
| --- | --- |
| `55P03` | Lock not available: NOWAIT/lock_timeout trên PostgreSQL. |
| `40P01` | Deadlock detected. |
| `40001` | Serialization failure, cần xem isolation/retry. |
| `23505` | Unique constraint violation (đụng key). |
| `23514` | Check constraint violation. |
| `57014` | Query canceled, ví dụ statement timeout. |

Khi map sang domain exception, không nên để SQLSTATE/SQL query/DB details lộ ra trong response công khai; vẫn giữ root cause và correlation ID ở logs nội bộ đã kiểm soát.

### 13.2. Test: một transaction giữ khóa, transaction khác bị NOWAIT từ chối

```java
import java.util.concurrent.CountDownLatch;
import org.springframework.dao.DataAccessException;

@Test
void nowaitReportsLockConflictInsteadOfHanging()
        throws Exception {

    UUID wallet = newWallet(100L);
    CountDownLatch lockHeld = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Future<Void> holder = pool.submit(() -> {
            readCommittedTransaction().execute(status -> {
                jdbc.queryForObject("""
                        SELECT balance FROM wallets
                        WHERE id = ? FOR UPDATE
                        """, Long.class, wallet);
                lockHeld.countDown();
                try {
                    if (!release.await(
                            20, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Test lock gate expired");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return null;
            });
            return null;
        });

        assertThat(lockHeld.await(10, TimeUnit.SECONDS))
                .isTrue();

        Future<String> contender = pool.submit(() -> {
            try {
                readCommittedTransaction().execute(status -> {
                    jdbc.queryForObject("""
                            SELECT balance FROM wallets
                            WHERE id = ? FOR UPDATE NOWAIT
                            """, Long.class, wallet);
                    return null;
                });
                return "LOCK_ACQUIRED";
            } catch (DataAccessException error) {
                if (!hasSqlState(error, "55P03")) {
                    throw error;
                }
                return "LOCK_CONFLICT";
            }
        });

        assertThat(contender.get(15, TimeUnit.SECONDS))
                .isEqualTo("LOCK_CONFLICT");
        release.countDown();
        holder.get(15, TimeUnit.SECONDS);

        assertThat(balance(wallet)).isEqualTo(100L);
    } finally {
        release.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Điều được chứng minh:** A đã lấy row lock thật ở transaction riêng, B dùng `FOR UPDATE NOWAIT` gặp lỗi PostgreSQL `55P03`, rồi A nhả lock khi transaction kết thúc. Cả hai futures có timeout; `finally` nhả latch khi assertion fail.

**Điều chưa chứng minh:** toàn bộ API chờ không quá một SLA xác định khi dùng `FOR UPDATE` bình thường; NOWAIT có hành vi **khác** với blocking wait. Các test khác cần kiểm tra lock timeout/HTTP mapping.

### 13.3. `SKIP LOCKED` không phải NOWAIT

`FOR UPDATE SKIP LOCKED` khi gặp row đang khóa thường **bỏ qua row** và có thể trả 0 rows, phù hợp với cơ chế job queue. `NOWAIT` thay vì bỏ qua sẽ **báo lỗi** khi không lấy được lock.

Ví dụ:

```sql
SELECT id FROM wallets
WHERE id = :id
FOR UPDATE SKIP LOCKED;
```

Khi A giữ khóa, B có thể nhận danh sách rỗng, **không có nghĩa row không tồn tại**. Không dùng `SKIP LOCKED` để đọc balance của người dùng và kết luận “wallet missing” nếu chỉ là lock contention. Nó phù hợp để workers claim công việc, không phù hợp cho mọi business read.

### 13.4. `lock_timeout`: chờ hữu hạn thay vì NOWAIT

Để giới hạn thời gian chờ lock trên PostgreSQL:

```sql
BEGIN;
SET LOCAL lock_timeout = '400ms';
SELECT balance FROM wallets
WHERE id = :id
FOR UPDATE;
COMMIT;
```

`SET LOCAL` gắn với **transaction hiện tại** và tự hết hiệu lực khi transaction kết thúc, giúp không rò setting sang test khác qua connection pool. Test có thể giữ lock bằng latch như mục 13.2, nhưng B chạy `SET LOCAL lock_timeout ...` rồi `FOR UPDATE`. Nếu timeout vì lock, PostgreSQL thường trả `55P03`; các errors khác như statement timeout có SQLSTATE khác, không được coi mọi exception là “đã kiểm tra lock timeout”.

Tránh thay `lock_timeout` bằng `Thread.sleep(400)`: sleep không khiến database tự hủy lệnh chờ lock, worker có thể vẫn kẹt sau khi test đã tiếp tục.

## 14. Deadlock: hai giao dịch khóa hai tài nguyên theo thứ tự đối nghịch

Một **deadlock** xảy ra khi:

```text
T1 giữ lock wallet A, chờ wallet B.
T2 giữ lock wallet B, chờ wallet A.
Không bên nào tự tiến lên nếu DB không phát hiện vòng chờ.
```

```mermaid
flowchart LR
    T1["Transaction T1"] -->|đang giữ| L1["Row lock A"]
    T1 -->|đang chờ| L2["Row lock B"]
    T2["Transaction T2"] -->|đang giữ| L2
    T2 -->|đang chờ| L1
```

PostgreSQL có deadlock detection. Khi phát hiện, DB sẽ abort một transaction (thường `SQLSTATE 40P01`) để transaction còn lại có thể tiếp tục. **Đó là cơ chế phục hồi của database**, không phải “mọi operation đều thành công”. Application phải kiểm soát retry và transaction rollback.

### 14.1. Tái hiện deadlock bằng hai rows và barrier

Trong `WalletConcurrencyIT`, thêm helper:

```java
private String lockInOrderAndTransfer(
        UUID first,
        UUID second,
        CyclicBarrier afterFirstLock) {

    try {
        return readCommittedTransaction().execute(status -> {
            // Fail hữu hạn nếu môi trường không phát hiện/giải
            // quyết lock như kỳ vọng; chỉ áp dụng transaction này.
            jdbc.execute(
                    "SET LOCAL statement_timeout = '12s'");

            jdbc.queryForObject("""
                    SELECT balance FROM wallets
                    WHERE id = ? FOR UPDATE
                    """, Long.class, first);

            try {
                afterFirstLock.await(
                        10, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            } catch (Exception e) {
                throw new IllegalStateException(e);
            }

            jdbc.queryForObject("""
                    SELECT balance FROM wallets
                    WHERE id = ? FOR UPDATE
                    """, Long.class, second);

            jdbc.update("""
                    UPDATE wallets
                    SET balance = balance - 10
                    WHERE id = ?
                    """, first);
            jdbc.update("""
                    UPDATE wallets
                    SET balance = balance + 10
                    WHERE id = ?
                    """, second);
            return "COMMITTED";
        });
    } catch (org.springframework.dao.DataAccessException error) {
        if (hasSqlState(error, "40P01")) {
            return "DEADLOCK_ABORTED";
        }
        throw error;
    }
}

@Test
void opposingLockOrderCausesOneDeadlockAbort()
        throws Exception {

    UUID a = newWallet(100);
    UUID b = newWallet(100);
    CyclicBarrier bothHoldFirstLock =
            new CyclicBarrier(2);

    var outcomes = runTwo(
            () -> lockInOrderAndTransfer(
                    a, b, bothHoldFirstLock),
            () -> lockInOrderAndTransfer(
                    b, a, bothHoldFirstLock));

    assertThat(outcomes)
            .containsExactlyInAnyOrder(
                    "COMMITTED",
                    "DEADLOCK_ABORTED");

    // Transaction bị abort không được để lại nửa chuyển khoản.
    assertThat(balance(a) + balance(b))
            .isEqualTo(200L);
}
```

**Vì sao barrier giúp tái hiện?**

1. T1 khóa row A; T2 khóa row B.
2. Cả hai báo đã giữ lock đầu tiên tại `bothHoldFirstLock`.
3. Sau barrier, T1 xin B còn T2 xin A.
4. PostgreSQL phát hiện vòng chờ và abort một transaction.
5. Transaction còn lại lấy lock thứ hai và commit; transaction bị abort rollback toàn bộ cập nhật của mình.

`statement_timeout` trong test là **mức bảo vệ hữu hạn**, không phải điều kiện kích hoạt deadlock. PostgreSQL thường phát hiện deadlock trước timeout theo cấu hình `deadlock_timeout`. Nếu test nhận `57014` do statement timeout thay vì `40P01`, cần xem cấu hình DB/scheduling và tính xác định của điểm barrier, **không** coi timeout nào cũng là deadlock đã được chứng minh.

### 14.2. Cách giảm deadlock: thứ tự khóa nhất quán

Với hai wallet IDs, ứng dụng có thể:

```java
UUID first = a.compareTo(b) <= 0 ? a : b;
UUID second = a.compareTo(b) <= 0 ? b : a;

// Trong cùng transaction:
// SELECT wallet first FOR UPDATE;
// SELECT wallet second FOR UPDATE;
// Sau đó mới debit/credit theo hướng chuyển tiền thực.
```

Nếu **mọi** transfers khóa wallet rows theo cùng thứ tự ổn định, vòng chờ A→B và B→A thường được ngăn trong mẫu hai rows này. Điều đó không loại bỏ mọi deadlock trên indexes, foreign keys, rows khác hoặc queries khác; vẫn cần retry policy có giới hạn.

**Thử nghiệm bổ sung:** dùng hai workers chuyển ngược chiều nhưng cùng canonical lock order; assert hai operations có thể commit tuần tự và tổng tiền được bảo toàn. Không chỉ sửa SQL lock order rồi bỏ test deadlock.

### 14.3. Lock wait khác deadlock

| Trạng thái | Hình thái chờ | Kết quả thường thấy |
| --- | --- | --- |
| Contention bình thường | B chờ A trên cùng row; A không chờ B | B tiếp tục sau A commit/rollback. |
| NOWAIT | B không muốn chờ row A đang giữ | `55P03` sớm. |
| Lock timeout | B chờ quá ngân sách | `55P03` trên PostgreSQL. |
| Deadlock | A chờ B và B chờ A | PostgreSQL abort một bên, `40P01`. |
| Statement timeout | SQL statement chạy/chờ quá thời hạn | `57014`; không tự đồng nghĩa deadlock. |

Trong test/monitoring, phân biệt các SQLSTATE giúp sửa đúng vấn đề: tăng lock timeout không sửa được thứ tự khóa ngược; đổi deadlock thành random sleep cũng không phải giải pháp.

## 15. Atomicity của chuyển tiền nhiều rows

Giả sử chuyển 30 điểm từ ví A sang ví B. **Bất biến:** tổng điểm A+B không đổi nếu giao dịch thành công; nếu thất bại, cả hai ví trở về trước giao dịch.

### 15.1. Service dùng một local transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletTransferService {

    private final JdbcTemplate jdbc;

    public WalletTransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(UUID transferId,
                         UUID source,
                         UUID target,
                         long amount) {
        if (source.equals(target) || amount <= 0) {
            throw new IllegalArgumentException(
                    "Invalid transfer");
        }

        int debited = jdbc.update("""
                UPDATE wallets
                SET balance = balance - ?,
                    version = version + 1
                WHERE id = ? AND balance >= ?
                """, amount, source, amount);
        if (debited != 1) {
            throw new IllegalStateException(
                    "Insufficient funds or missing source");
        }

        int credited = jdbc.update("""
                UPDATE wallets
                SET balance = balance + ?,
                    version = version + 1
                WHERE id = ?
                """, amount, target);
        if (credited != 1) {
            throw new IllegalStateException(
                    "Missing target");
        }

        jdbc.update("""
                INSERT INTO transfers(
                    transfer_id, source_wallet, target_wallet,
                    amount, status)
                VALUES (?, ?, ?, ?, 'COMPLETED')
                """, transferId, source, target, amount);
    }
}
```

Đây là ví dụ **atomicity trong một PostgreSQL database**. Các `RuntimeException` làm Spring rollback transaction theo mặc định. Tất cả ba writes phải dùng cùng datasource/transaction manager và service phải được gọi **qua Spring proxy** để `@Transactional` có hiệu lực.

**Giới hạn của code mẫu:** trùng `transferId` gây unique conflict tại bước INSERT cuối và rollback thay đổi ví của attempt thua, nhưng API vẫn cần map duplicate theo contract/idempotency: “trả kết quả cũ cho cùng command” không có sẵn. Đối với thanh toán có side effect ngoài DB, cần ledger/idempotency/outbox; local DB transaction không bảo vệ HTTP bank provider.

### 15.2. Test rollback sau khi debit

Tạo source hợp lệ và target chưa tồn tại:

```java
@Autowired WalletTransferService transfers;

@Test
void failedCreditRollsBackDebit()
        throws Exception {

    UUID source = newWallet(100L);
    UUID missingTarget = UUID.randomUUID();
    UUID operation = UUID.randomUUID();

    assertThatThrownBy(() ->
            transfers.transfer(
                    operation, source, missingTarget, 30L))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("Missing target");

    assertThat(balance(source)).isEqualTo(100L);

    Long transferRows = jdbc.queryForObject("""
            SELECT count(*) FROM transfers
            WHERE transfer_id = ?
            """, Long.class, operation);
    assertThat(transferRows).isZero();
}
```

Ở đây debit source đã được thực hiện trong transaction nhưng credit target update 0 rows và ném exception. Sau rollback, balance source trở lại 100. **Không** có outer `@Transactional` trên test: nếu có, test rollback cuối method có thể làm test xanh ngay cả khi `transfer` không có transaction riêng như production.

### 15.3. Test chuyển tiền thành công

```java
@Test
void successfulTransferCommitsBothWalletsAndLedger()
        throws Exception {

    UUID source = newWallet(100L);
    UUID target = newWallet(50L);
    UUID operation = UUID.randomUUID();

    transfers.transfer(operation, source, target, 30L);

    assertThat(balance(source)).isEqualTo(70L);
    assertThat(balance(target)).isEqualTo(80L);
    assertThat(balance(source) + balance(target))
            .isEqualTo(150L);

    Long ledgerRows = jdbc.queryForObject("""
            SELECT count(*) FROM transfers
            WHERE transfer_id = ?
              AND status = 'COMPLETED'
              AND amount = 30
            """, Long.class, operation);
    assertThat(ledgerRows).isEqualTo(1L);
}
```

Kết quả bao gồm **hai rows đã commit** và một ledger record. Việc transaction hoàn tất không bảo đảm Kafka consumer/email notification đã xử lý; nếu cần gửi event, bổ sung **transactional outbox** vào cùng DB transaction và test publish/retry riêng.

### 15.4. Tránh trùng operation ID khi retry

Nếu client timeout sau một transfer đã commit, retry có `transferId` **mới** sẽ debit lần nữa. Bất biến tổng A+B vẫn đúng nên test tổng tiền **không phát hiện duplicate transfer**.

Cần định nghĩa operation idempotency:

```text
business operation ID = transferId cố định do request được xác thực cấp
duplicate same ID + same payload -> trả kết quả cũ theo contract
duplicate same ID + different payload -> conflict/security signal
```

Một chiến lược là **reserve idempotency record bằng unique key trong cùng transaction**, trước khi debit; transaction thua trên key phải không debit. Nếu dùng `ON CONFLICT DO NOTHING`, cần kiểm tra payload conflict và đọc trạng thái đã commit của operation trước. Test concurrent duplicate requests phải kiểm tra chỉ một ledger row và chỉ một lần debit, không chỉ nhìn tổng điểm.

## 16. Write skew: hai transactions sửa hai rows khác nhau nhưng phá cùng quy tắc

Không phải mọi concurrency bug đều là hai writers cùng update **một row**. Ví dụ lịch trực bệnh viện: luôn phải có **ít nhất một bác sĩ trực**.

```sql
CREATE TABLE on_call_doctors (
    doctor_id UUID PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);
```

Ban đầu A và B cùng trực. Hai transaction:

```text
T1: SELECT count(*) WHERE on_call=true -> 2
T2: SELECT count(*) WHERE on_call=true -> 2
T1: UPDATE doctor A SET on_call=false
T2: UPDATE doctor B SET on_call=false
T1/T2 COMMIT
Final: count(on_call=true) = 0
```

Ở `READ COMMITTED`, hai UPDATE sửa **hai rows khác nhau**, nên không nhất thiết có row lock conflict. Một `@Version` trên mỗi doctor row cũng có thể không nhận ra xung đột trên **bất biến tổng hợp**.

### 16.1. Tái hiện bằng latch/barrier

Trong test class có `TransactionTemplate`:

```java
@Test
void demonstratesWriteSkewAcrossDifferentRows()
        throws Exception {

    UUID doctorA = UUID.randomUUID();
    UUID doctorB = UUID.randomUUID();
    jdbc.update("""
            INSERT INTO on_call_doctors(doctor_id, on_call)
            VALUES (?, true), (?, true)
            """, doctorA, doctorB);

    CyclicBarrier bothCheckedCoverage =
            new CyclicBarrier(2);

    java.util.function.Function<UUID, Callable<Integer>>
            goOffCall = doctorId -> () ->
                    readCommittedTransaction().execute(status -> {
                        Integer active = jdbc.queryForObject("""
                                SELECT count(*)
                                FROM on_call_doctors
                                WHERE doctor_id IN (?, ?)
                                  AND on_call = true
                                """, Integer.class,
                                doctorA, doctorB);

                        assertThat(active).isEqualTo(2);
                        try {
                            bothCheckedCoverage.await(
                                    10, TimeUnit.SECONDS);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(e);
                        } catch (Exception e) {
                            throw new IllegalStateException(e);
                        }

                        return jdbc.update("""
                                UPDATE on_call_doctors
                                SET on_call = false
                                WHERE doctor_id = ?
                                """, doctorId);
                    });

    assertThat(runTwo(
            goOffCall.apply(doctorA),
            goOffCall.apply(doctorB)))
            .containsExactlyInAnyOrder(1, 1);

    Integer stillOnCall = jdbc.queryForObject("""
            SELECT count(*) FROM on_call_doctors
            WHERE doctor_id IN (?, ?) AND on_call
            """, Integer.class, doctorA, doctorB);

    assertThat(stillOnCall).isZero(); // BUG DEMO!
}
```

Đây là **bài tái hiện bug**, không phải expected production invariant. Để khắc phục, có thể:

- Khóa một row đại diện cho lịch trực/đơn vị trước khi thay đổi, mọi transactions đều theo cùng protocol;
- Sử dụng `SERIALIZABLE` và retry transaction bị abort với `40001`, sau đó kiểm tra lại quy tắc từ snapshot mới;
- Thiết kế schema/constraint hoặc cập nhật tập trung giữ bất biến;
- Thay đổi business flow để serialized coordination diễn ra tại một aggregate resource.

Không cho rằng `UPDATE...WHERE version` trên từng doctor riêng lẻ luôn bảo vệ quy tắc “ít nhất một người trực”: invariant thuộc **tập nhiều rows**.

### 16.2. SERIALIZABLE cần xử lý abort đúng

Nếu chạy cùng lịch trên PostgreSQL `SERIALIZABLE`, một transaction có thể bị từ chối `40001` thay vì cả hai cùng commit và phá invariant. Tuy nhiên, nếu application **nuốt exception** rồi trả “đã hủy ca trực”, hệ thống vẫn sai theo hợp đồng. Test phải assert số successful business operations và retry/409 mapping, không chỉ số row cuối.

## 17. Retry sau `40001`/`40P01` phải khởi tạo một transaction mới

PostgreSQL có thể abort transaction vì:

- `40001`: serialization failure.
- `40P01`: deadlock detected.

Khi transaction đã bị abort, không thể tiếp tục query/update bình thường bên trong cùng transaction đó; Spring transaction manager phải rollback. Retry cần thực hiện **toàn bộ business unit of work trong transaction mới**, bao gồm đọc lại dữ liệu hiện tại, kiểm tra lại bất biến và ghi lại.

### 17.1. Retry ở ngoài `@Transactional` boundary

Hình dạng đúng:

```text
Retry coordinator
   ├── Attempt 1: begin TX -> read -> decide -> write -> COMMIT/ROLLBACK
   ├── (nếu 40001/40P01: backoff có giới hạn)
   ├── Attempt 2: NEW TX -> re-read -> re-decide -> write -> COMMIT
   └── Return success hoặc conflict có căn cứ
```

Hình dạng không đúng:

```text
@Transactional method
   try UPDATE -> DB báo 40001/40P01
   catch exception
   try UPDATE again in same aborted transaction
```

Retry ngay trong một transaction đã bị lỗi thường chỉ gây thêm lỗi “current transaction is aborted” trên PostgreSQL; còn việc nuốt exception có thể dẫn đến `UnexpectedRollbackException` khi Spring cố commit.

### 17.2. Mẫu coordinator với `TransactionTemplate`

Ví dụ logic retry có giới hạn:

```java
import java.sql.SQLException;
import java.util.function.Supplier;
import org.springframework.dao.OptimisticLockingFailureException;

public final class TransactionRetry {

    private final TransactionTemplate transaction;
    private final RetryBackoff backoff;

    public interface RetryBackoff {
        void beforeRetry(int failedAttempt);
    }

    public TransactionRetry(
            TransactionTemplate transaction,
            RetryBackoff backoff) {
        this.transaction = transaction;
        this.backoff = backoff;
    }

    public <T> T execute(Supplier<T> transactionalWork) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return transaction.execute(
                        status -> transactionalWork.get());
            } catch (RuntimeException failure) {
                boolean conflict =
                        hasSqlState(failure, "40001")
                        || hasSqlState(failure, "40P01")
                        || failure instanceof
                            OptimisticLockingFailureException;

                if (!conflict || attempt == 3) {
                    throw failure;
                }

                // Chạy SAU khi transaction đã rollback.
                backoff.beforeRetry(attempt);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean hasSqlState(
            Throwable failure, String expected) {
        for (Throwable cause = failure;
             cause != null;
             cause = cause.getCause()) {
            if (cause instanceof SQLException sql
                    && expected.equals(sql.getSQLState())) {
                return true;
            }
        }
        return false;
    }
}
```

Snippet tích hợp logic đọc `SQLSTATE` như helper ở mục 13.1, interface `RetryBackoff` cho phép production cài exponential backoff + jitter và test inject backoff không ngủ. `TransactionTemplate` cần được cấu hình isolation/propagation thực tế, transaction manager và datasource đúng. Đoạn code **chỉ retry `40001`, `40P01` và optimistic conflict được Spring translate** khi business policy cho phép, không retry mọi exception. Một số environments dịch exception khác/không giữ `SQLException` ngay trên cause chain; cần kiểm tra exception translation của stack thực tế.

**Không đặt HTTP POST, gửi tiền hoặc email trong `transactionalWork.get()`** nếu retry có thể gọi lại những effects ấy. Dùng outbox trong cùng local DB transaction, hoặc stable idempotency key tại external provider cùng reconciliation theo hợp đồng.

### 17.3. Backoff là chính sách điều tiết, không phải điều kiện race test

Trong production, retry nhiều clients ngay lập tức có thể gây contention và “thundering herd”. Có thể dùng backoff tăng dần, jitter và max attempts. Trong test xác nhận retry decisions, inject `RetryBackoff` fake để ghi nhận attempts mà không làm suite ngủ không cần thiết.

**Phân biệt:**

- Không dùng `Thread.sleep` để **ép race xảy ra** trong integration test.
- Có thể có delay/backoff thực trong production retry, nhưng phải cấu hình/kiểm thử có kiểm soát.
- Nếu cần đo latency/backoff thật, dùng một test chuyên biệt với clock/scheduler phù hợp, không áp các sleeps dài lên toàn bộ correctness suite.

### 17.4. Retry `55P03` có luôn đúng không?

`55P03` báo không lấy được lock theo NOWAIT/lock timeout. Việc retry có phù hợp không phụ thuộc contract:

- Tác vụ nền có thể retry sau backoff nếu resource bận.
- API chỉnh sửa tài liệu có thể trả `409 Conflict` hoặc `423 Locked` theo contract.
- Endpoint yêu cầu latency thấp có thể trả `503 Service Unavailable` với retry hints.

Đừng tự gộp `55P03`, `23505` và mọi `DataAccessException` vào một nhóm “transient retry”: unique violation có thể biểu thị duplicate business operation, retry mù dễ làm trùng side effect.

## 18. Spring `@Transactional`: proxy, propagation và isolation

### 18.1. Self-invocation có thể làm mất transaction boundary

```java
@Service
class WalletService {

    void handle() {
        updateInTransaction(); // Gọi nội bộ cùng instance.
    }

    @Transactional
    void updateInTransaction() {
        // JDBC writes
    }
}
```

Trong mô hình Spring proxy-based transactions, self-invocation không đi qua proxy nên annotation có thể **không được áp dụng như mong muốn**. Ngoài ra, visibility/proxy mode/class configuration có thể ảnh hưởng phương thức được intercept. Nếu test gọi một method trực tiếp trong cùng class rồi nghĩ `@Transactional` đã mở transaction, kết luận atomicity có thể sai.

**Cách đáng tin hơn:** service được inject như Spring bean và gọi từ bean khác/test qua proxy, hoặc dùng `TransactionTemplate` khi cần explicit boundary. Có thể kiểm tra DB rollback bằng fault injection như mục 15, không chỉ tin rằng có annotation.

### 18.2. Propagation `REQUIRES_NEW` có thể phá atomicity nếu dùng sai

Giả sử workflow cần debit và credit cùng một transaction nhưng debit được đưa vào method `@Transactional(propagation = REQUIRES_NEW)`, method ấy có thể commit riêng **trước** khi credit thất bại. Khi outer transaction rollback, debit transaction riêng vẫn đã commit.

```text
Outer TX BEGIN
  debit() REQUIRES_NEW -> TX riêng COMMIT
  credit() throws -> outer TX ROLLBACK
Final: source bị trừ, target chưa được cộng (BUG)
```

Test rollback ở mục 15 sẽ phát hiện nếu query DB sau lỗi thấy balance source giảm. Đừng dùng `REQUIRES_NEW` chỉ để “đảm bảo save ngay”, trừ khi độc lập commit chính là contract mong muốn (ví dụ audit thất bại nhưng nghiệp vụ rollback cần được ghi lại, với thiết kế riêng).

### 18.3. `readOnly=true` không thay thế lock hoặc constraint

`@Transactional(readOnly = true)` có thể cung cấp hint/optimization và ảnh hưởng flush behavior, nhưng không phải một cơ chế consistency giúp bảo vệ read–modify–write tự động. Để bảo vệ cập nhật, hãy dùng isolation, SQL atomic update, `@Version`, locks/constraints và transactions rõ ràng.

### 18.4. Multiple transaction managers/datasources

Nếu một service dùng hai `DataSource` nhưng `@Transactional` chỉ áp dụng một transaction manager, writes ở datasource còn lại có thể commit độc lập. Test “rollback cả hai” không thể pass đúng bằng cách chỉ kiểm tra một DB. Với PostgreSQL và Kafka/HTTP, local transaction không bao trùm Kafka/provider; dùng outbox/reconciliation theo mô hình phân tán.

### 18.5. JPA persistence context và stale reads

Sau transaction A commit, transaction B có thể còn entity được load/cached trong persistence context. Query `findById` có thể trả managed entity cũ dù database đã đổi. Test sau commit nên:

- Kết thúc transaction trước khi quan sát final state;
- Dùng JDBC query/transaction độc lập hoặc `EntityManager.clear()/refresh` đúng bối cảnh;
- Không đọc từ cùng first-level cache rồi kết luận DB chưa commit;
- Cân nhắc second-level cache/query cache nếu hệ thống bật.

Trong concurrency test, mỗi worker cần persistence context riêng. `EntityManager` instance không thread-safe; không chia sẻ managed entity qua threads rồi sửa cùng một object Java.

## 19. Concurrency test qua HTTP/API

Nếu hợp đồng API:

```http
PATCH /api/wallets/{id}
If-Match: "version-0"
Content-Type: application/json

{"newBalance":110}
```

và service sử dụng compare-and-swap, hai requests cùng version 0 có thể cho:

```text
Request A: HTTP 200/204, commit version 1.
Request B: HTTP 409 Conflict hoặc 412 Precondition Failed,
           KHÔNG ghi đè version 1.
```

`409` và `412` là lựa chọn **tùy contract**: `412` đặc biệt phù hợp khi điều kiện `If-Match` thất bại. Không assert một mã cố định cho mọi framework mà chưa định nghĩa API contract.

### 19.1. Map optimistic conflict tại API

Ví dụ Spring MVC:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.dao.OptimisticLockingFailureException;

@RestControllerAdvice
class ApiConflictAdvice {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    ProblemDetail concurrentModification(
            OptimisticLockingFailureException failure) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Resource was modified by another request");
    }
}
```

Handler trên không để lộ SQL query, stack trace hay nội dung row. Trong ứng dụng thực, nếu có conditional request `If-Match` thì có thể cần `412` thay vì 409. Một số conflict phát sinh từ `OptimisticLockException`/JPA provider, cần cấu hình exception translation đúng, không assume một exception type bao phủ mọi database operation.

### 19.2. Integration test HTTP vẫn phải chạy repository thật

Một web test dùng `@MockitoBean WalletJpaRepository` để ném conflict chỉ kiểm tra mapping. Muốn chứng minh **hai API requests đồng thời** thực sự tranh một version:

1. Chạy `@SpringBootTest` với PostgreSQL Testcontainers và security configuration phù hợp.
2. Tạo wallet fixture đã commit.
3. Gửi hai HTTP requests cùng `If-Match`/version, có latch/hook tại điểm service đã đọc entity.
4. Assert đúng một response success, một response conflict/precondition failure.
5. Query DB đã commit: balance/version tương ứng **một** successful update.
6. Nếu event/audit phải ghi cùng transaction, kiểm tra chỉ một event/audit row tồn tại.

`MockMvc` với Spring filter chain thật kiểm tra logic HTTP/Servlet trong cùng JVM; nó không mở socket HTTP thực. Khi cần kiểm chứng embedded server, connection handling hay proxy, chạy `RANDOM_PORT` và gọi bằng real HTTP client. Dù ở cấp nào, không cho hai requests dùng chung persistence context hoặc test-managed outer transaction.

### 19.3. Không để authorization failure che concurrency result

Khi một HTTP request trả `401`/`403` do thiếu token hoặc scope, đó **không** chứng minh version conflict. Test phải gửi identity/credentials hợp lệ cho cả hai, bảo đảm request thực sự đến tầng update. Nếu đang test security riêng, có thể giả lập principal; nếu muốn test JWT verification, gửi Bearer token đã ký qua real filter/decoder. Đặt mục tiêu đúng, tránh quy một lỗi security thành lock contention.

## 20. Connection pool và thread pool: tài nguyên quyết định test có thật sự cạnh tranh

### 20.1. Pool size bằng 1 có thể làm mọi tests concurrency chạy tuần tự

```text
Executor: 2 threads
HikariCP maximumPoolSize: 1

Thread A: mở TX, chiếm connection 1, chờ barrier.
Thread B: chờ lấy connection từ pool, chưa thể SELECT.
Thread A: chờ B tới barrier.
=> Test timeout vì chính harness thiếu connections.
```

Hoặc nếu không có barrier, một connection có thể khiến hai requests được tuần tự hóa và **che** lost update. Trong harness, `spring.datasource.hikari.maximum-pool-size=6` để hai worker transactions cùng có connection. Tùy môi trường, cần giới hạn tương ứng với số concurrent workers và overhead của Flyway/monitoring; không tăng connection pool vô hạn.

### 20.2. Chứng minh hai transactions dùng PostgreSQL sessions khác nhau

Một test sanity:

```java
@Test
void concurrentTransactionsUseDistinctPgSessions()
        throws Exception {

    CyclicBarrier bothInTransaction =
            new CyclicBarrier(2);

    Callable<Integer> sessionId = () ->
            readCommittedTransaction().execute(status -> {
                Integer backendPid = jdbc.queryForObject(
                        "SELECT pg_backend_pid()",
                        Integer.class);
                try {
                    bothInTransaction.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }
                return backendPid;
            });

    var sessions = runTwo(sessionId, sessionId);
    assertThat(sessions)
            .hasSize(2)
            .doesNotHaveDuplicates();
}
```

Hai sessions này được giữ đồng thời tới barrier, nên không thể cùng là một physical PostgreSQL connection. Test hữu ích khi cấu hình DataSource lạ làm các concurrency tests chờ mãi ở barrier.

### 20.3. Resource cleanup cần đi cùng test concurrency

- `ExecutorService` phải `shutdownNow`/`awaitTermination` trong `finally` hoặc dùng executor lifecycle có quản lý.
- `CountDownLatch` phải được release trong `finally` khi test fail.
- Transactions phải rollback khi exception, không để “idle in transaction” giữ row locks.
- JDBC `ResultSet`/`Connection` tự lấy thủ công phải đóng trong `try-with-resources`.
- Spring `JdbcTemplate`/`TransactionTemplate` giúp quản lý connection lifecycle, nhưng **không** sửa lỗi giữ network call trong transaction.
- Testcontainers lifecycle phải rõ; đừng dừng PostgreSQL container khi một test thread còn dùng nó.
- Cleanup fixture chỉ sau khi mọi worker hoàn tất; xóa rows khi transaction khác đang giữ lock có thể làm test sau flaky.

### 20.4. Connection starvation khác deadlock của database

Nếu thread B đang chờ một connection từ pool, nó chưa có DB session để tham gia PostgreSQL deadlock graph. Lúc này có thể nhận Hikari timeout nhưng không có `40P01`. Phân biệt:

```text
Hikari connection acquisition timeout != PostgreSQL deadlock
PostgreSQL lock_timeout 55P03 != connection pool exhausted
PostgreSQL statement_timeout 57014 != deadlock 40P01
```

Đừng đưa mọi timeout vào cùng nhóm để test pass; phải kiểm tra root cause/SQLSTATE và metric pool.

## 21. Nguyên tắc đo và quan sát lock contention

Trong local PostgreSQL test, có thể chẩn đoán bằng:

```sql
SELECT pid, state, wait_event_type, wait_event,
       xact_start, query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

Khi cần điều tra locks:

```sql
SELECT pid, locktype, mode, granted,
       relation::regclass AS relation
FROM pg_locks
WHERE pid IN (:pidA, :pidB);
```

Đây là **truy vấn chẩn đoán**, không phải một assertion ổn định nên copy vào tất cả CI tests: lock graph có thể thay đổi theo PostgreSQL version và thời điểm lấy snapshot. Với testcase deterministic NOWAIT/deadlock, **SQLSTATE + effect trên row** thường là oracle tốt hơn việc chờ thấy một `pg_locks` row cụ thể tại đúng millisecond.

### 21.1. Lock timeout nên ngắn hơn deadline tổng test

Một thiết kế timeout có tầng:

| Giới hạn | Ví dụ minh họa | Tác dụng |
| --- | --- | --- |
| `lock_timeout` per transaction | 400 ms | Chặn chờ row lock quá lâu. |
| `statement_timeout` per transaction | 5–12 s | Chặn statement SQL kẹt bất thường. |
| `Future#get` timeout | 15–30 s | Chặn JUnit chờ worker vô hạn. |
| JUnit `@Timeout`/CI task | Dài hơn ngân sách kết hợp hợp lý | Bảo vệ toàn test/task nếu code mắc kẹt. |

Các con số này mang tính **ví dụ**, không phải SLO production. Tránh đặt tầng `Future#get` nhỏ hơn mức thời gian PostgreSQL được phép dùng rồi kết luận database bị deadlock: khi đó chỉ có test thread timeout trước.

### 21.2. Không dùng global `SET lock_timeout` trên pooled connection

`SET lock_timeout` (không có LOCAL) có thể tồn tại theo session và “rò” qua connection pool nếu không reset đúng. Trong tests, dùng `SET LOCAL` bên trong transaction để chỉ tác động một case. Không chạy `ALTER SYSTEM` hoặc chỉnh DB global parameters chỉ để một integration test trở nên dễ tái hiện.

## 22. Test bổ sung: pessimistic lock và retry sau CAS conflict

### 22.1. Hai lần cập nhật dưới `FOR UPDATE` không mất dữ liệu

```java
@Test
void pessimisticLockSerializesReadModifyWrite()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier start = new CyclicBarrier(2);

    Callable<Long> add = () -> {
        try {
            start.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        // lockAndAdd mở transaction, SELECT FOR UPDATE,
        // tính số mới từ giá trị đã khóa, update + commit.
        return lockAndAdd(wallet, 10L);
    };

    runTwo(add, add);

    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

Barrier **ở trước** `SELECT FOR UPDATE` vì nếu đặt barrier **sau khi A đã khóa row**, B sẽ bị block ở SELECT và không bao giờ tới barrier, khiến test tự deadlock. Đây là một trong các lỗi thiết kế concurrency test phổ biến nhất.

### 22.2. Retry CAS conflict từ snapshot mới để cả hai phép cộng đều được nhận

Nếu business muốn mọi lần cộng 10 cuối cùng đều thành công, có thể dùng CAS với bounded retry. Test này dùng coordinator `TransactionRetry` mục 17, backoff fake không ngủ và barrier chỉ áp dụng ở **attempt đầu tiên** của mỗi worker:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.dao.OptimisticLockingFailureException;

@Test
void retryingCasWithFreshSnapshotPreservesBothAdds()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier firstReadDone = new CyclicBarrier(2);

    Callable<Boolean> add = () -> {
        AtomicBoolean firstAttempt = new AtomicBoolean(true);

        TransactionRetry retry = new TransactionRetry(
                readCommittedTransaction(),
                failedAttempt -> {
                    // Test fake backoff; không chờ wall-clock.
                });

        return retry.execute(() -> {
            WalletSnapshot current = snapshot(wallet);

            // Hai workers cùng đọc version 0 ở attempt 1.
            // Retry không chờ barrier lần nữa.
            if (firstAttempt.getAndSet(false)) {
                try {
                    firstReadDone.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }
            }

            int changed = jdbc.update("""
                    UPDATE wallets
                    SET balance = ?,
                        version = version + 1
                    WHERE id = ?
                      AND version = ?
                    """,
                    current.balance() + 10L,
                    wallet,
                    current.version());

            if (changed != 1) {
                throw new OptimisticLockingFailureException(
                        "stale version");
            }
            return true;
        });
    };

    assertThat(runTwo(add, add))
            .containsExactly(true, true);
    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

**Điểm cần chứng minh:** không phải “CAS luôn cho hai writes thành công ngay”, mà là:

- Ở attempt đầu, hai workers cùng đọc version 0.
- Một CAS được commit; CAS còn lại phát hiện version sai và rollback.
- Attempt thua **mở transaction mới**, đọc lại version 1, tính lại balance và commit version 2.
- Final state = 120 và cả hai logical add operations được chấp nhận.

**Không dùng retry nếu business không cho phép tự merge.** Với “người dùng sửa toàn bộ hồ sơ”, cập nhật tự động dựa trên dữ liệu mới có thể làm mất ý định người dùng. Trong trường hợp đó nên trả conflict để client quyết định.

### 22.3. Database constraint là một lớp bảo vệ cuối

```java
@Test
void databaseRejectsNegativeStockEvenFromRawSql() {
    String sku = "sku-" + UUID.randomUUID();
    jdbc.update("""
            INSERT INTO stock_items(sku, quantity, version)
            VALUES (?, 1, 0)
            """, sku);

    assertThatThrownBy(() ->
            jdbc.update("""
                    UPDATE stock_items
                    SET quantity = -1
                    WHERE sku = ?
                    """, sku))
            .satisfies(failure ->
                    assertThat(hasSqlState(
                            failure, "23514")).isTrue());
}
```

Test này chứng minh PostgreSQL `CHECK(quantity >= 0)` đang tồn tại và có hiệu lực. Nó **không thay thế** test `quantity >= 1` của conditional update: constraint chỉ ngăn commit số âm, còn việc trả “đã bán hàng” cho cả hai buyers vẫn có thể sai nếu application không kiểm tra row count và kết quả nghiệp vụ.

### 22.4. Kiểm tra retry limit thật, không vòng lặp vô hạn

Test có thể dùng một fake `transactionalWork` luôn ném `OptimisticLockingFailureException`, `RetryBackoff` đếm callback, assert tối đa ba attempts rồi exception được trả. Đó là **unit test cho retry coordinator**; không cần Docker. Riêng integration test `retryingCasWithFreshSnapshotPreservesBothAdds` ở trên kiểm chứng CAS conflict được tạo bởi PostgreSQL thật.

Không ép mọi test retry qua một kịch bản deadlock thật kéo dài một giây trở lên; tách test chiến lược retry (nhanh) khỏi test PostgreSQL error classification (thật).

## 23. Lỗi phổ biến khi dàn dựng interleaving

| Cách dàn dựng sai | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| `Thread.sleep(100)` để đợi A đọc trước | Scheduling không đảm bảo, test flaky | `CountDownLatch` báo A đã đọc hoặc `CyclicBarrier` sau cả hai reads. |
| Đặt barrier sau `SELECT FOR UPDATE` của cả hai worker trên **cùng row** | Worker B chờ lock, không tới barrier → test tự kẹt | Đặt barrier trước lock, hoặc mỗi worker khóa một row khác khi chủ đích test deadlock. |
| Test transaction giữ fixture chưa commit | Workers không thấy row | Commit fixture trước khi threads bắt đầu. |
| Pool size = 1 | Workers không thể có hai DB sessions đồng thời | Cấu hình pool đủ, sanity test `pg_backend_pid()`. |
| Dùng chung `EntityManager` giữa threads | Undefined/thread-unsafe behavior | Mỗi transaction/thread có context riêng. |
| Assert ngay khi thread A hoàn tất | Worker B còn có thể ghi sau đó | Await/get cả hai futures rồi query committed final state. |
| Bắt mọi exception rồi trả `false` | DB deadlock, SQL syntax, pool failure bị biến thành “expected conflict” | Xác nhận SQLSTATE/exception category chính xác. |
| Không release latch trong `finally` | Test fail để lại thread/lock kẹt | Deadline + `finally` release + executor shutdown. |
| Thực hiện network call trong transaction đang giữ lock | Lock kéo dài, dễ timeout/deadlock | Commit local DB state/outbox trước; xử lý external effect riêng. |
| Chạy 1000 threads để “test race” không có gate | Có thể stress pool hơn là test lost update | Dùng test controlled schedule cho correctness; load test riêng cho throughput. |

### 23.1. `Future#get` timeout không bảo đảm JDBC statement đã bị hủy

Một test có thể hết hạn khi chờ future, gọi `shutdownNow()` và kết thúc, nhưng JDBC driver/connection pool vẫn có lệnh đang chờ trong nền nếu thread interruption không được hỗ trợ ở vị trí đó. Vì vậy kết hợp:

- Transaction-local `SET LOCAL lock_timeout`/`statement_timeout`.
- `Future#get`/latch deadlines.
- Pool acquisition timeout hợp lý.
- Cleanup xác nhận worker threads đã chấm dứt.
- Testcontainers lifecycle không stop DB khi tasks còn đang chạy.

**Không tự đồng nhất** “JUnit đã timeout” với “transaction chắc chắn đã rollback và nhả lock”. Với test fail, giữ logs/traces phù hợp để điều tra connection đang kẹt.

### 23.2. Stress tests và deterministic tests bổ sung cho nhau

Controlled interleaving cho phép tái hiện một lịch thực thi bất lợi **một cách đáng tin**. Stress tests với nhiều threads/iterations có thể tìm thêm lịch hiếm mà người viết chưa nghĩ tới, nhưng:

- Chúng không thay thế những race tests có gate.
- Số lần lặp cao không chứng minh không có race.
- Nhiều threads có thể làm nghẽn pool và tạo lỗi “resource exhausted” thay vì lost update.
- Stress CI suite nên có budget/cadence riêng, seed/correlation IDs và artifact failure.

Một quality gate hợp lý gồm các deterministic regression tests bắt buộc mỗi PR và stress/fault-injection tests có kiểm soát trong pipeline sâu hơn.

## 24. Bảo vệ nguyên tử qua API, database và event

Giả sử một giao dịch chuyển điểm phải đồng thời:

1. Debit wallet A.
2. Credit wallet B.
3. Lưu `transfers` ledger.
4. Phát `PointsTransferred` event để dịch vụ khác xử lý.

PostgreSQL transaction có thể bao trùm **ba bước đầu** nếu cùng datasource. Kafka producer send ngoài transaction đó không tự atomic với PostgreSQL.

### 24.1. Transactional outbox

```mermaid
sequenceDiagram
    participant API as Transfer API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    API->>DB: BEGIN; debit + credit + ledger + outbox
    API->>DB: COMMIT
    DB-->>API: Transaction committed
    API-->>API: Return success
    PUB->>DB: Load committed outbox
    PUB->>K: Publish event (may retry)
    K-->>PUB: Ack
    PUB->>DB: Mark outbox published
```

Outbox bảo đảm **ý định phát event** được commit cùng thay đổi nghiệp vụ trong DB. Nếu DB rollback do `40001`/`40P01`/constraint, không có outbox event của giao dịch thất bại. Nếu publisher crash sau Kafka ACK nhưng trước marker, event có thể được phát **lặp**, nên consumer cần idempotency.

### 24.2. Bài kiểm thử bổ sung cho concurrency + outbox

```text
Given: source=100, target=50, transferId=K, eventId=E.
When: hai transfer requests trùng K cạnh tranh.
Then:
  - Một logical transfer được chấp nhận theo idempotency policy.
  - Source=70, target=80 (không debit hai lần).
  - Có đúng một ledger record cho transferId K.
  - Có một outbox business intent E theo hợp đồng.
  - Nếu publisher phát lặp, consumer áp effect idempotent theo E/K.
```

**Đừng assert Kafka message count = 1 trong mọi failure mode** nếu delivery at-least-once cho phép redelivery; hãy assert business consumer effect không nhân đôi và event identity ổn định.

### 24.3. Cảnh giác retry ở boundary có HTTP provider

Nếu transaction bị deadlock sau khi code đã gửi payment request, retry transaction sẽ gửi payment request lần nữa trừ khi provider có idempotency hoặc giao thức phù hợp. Để tránh, đặt external effect **sau commit** qua outbox hoặc giữ stable operation key và reconcile unknown outcome.

Không có `@Transactional` annotation nào tự làm cả PostgreSQL và remote HTTP provider commit/rollback nguyên tử. Bài concurrency test trên wallet DB không thể là bằng chứng hoàn chỉnh cho exactly-once payment.

## 25. Chẩn đoán khi integration test concurrency thất bại

### 25.1. Ma trận triệu chứng → nguyên nhân cần kiểm tra

| Hiện tượng quan sát | Khả năng lớn | Bằng chứng cần xem |
| --- | --- | --- |
| Hai add requests báo thành công, final = 110 thay vì 120 | Stale read–modify–write gây lost update | Hai snapshots ban đầu, SQL UPDATE literal, commit sequence. |
| Hai add requests: một success, một conflict, final = 110 | OCC/CAS hoạt động nếu contract cho phép conflict | Affected row counts, expected/current version, HTTP responses. |
| Hai add requests được retry hợp lệ, final = 120 | Atomic increment hoặc OCC retry đúng | Transaction attempts/versions, ledger IDs. |
| Hai buyers cùng mua món cuối và cả hai trả 200 | Không kiểm tra row count, check-then-update race | SQL conditional update, business response vs commits. |
| Tồn kho âm | Thiếu điều kiện `quantity>=amount` và/hoặc DB constraint | SQLState, schema CHECK, final quantity. |
| Transaction B treo ở `FOR UPDATE` | A đang giữ lock, thiếu timeout/commit | `pg_stat_activity`, row lock holder, transaction duration. |
| NOWAIT trả lỗi | Lock conflict theo thiết kế | Root SQLSTATE `55P03`; không map thành “row missing”. |
| Database báo deadlock | Locks lấy theo thứ tự ngược | SQLSTATE `40P01` và transaction/lock timeline. |
| Test nhận `57014` rồi gọi là deadlock | Statement timeout, chưa chắc deadlock | Root SQLSTATE và cấu hình `deadlock_timeout`/timeouts. |
| JUnit barrier timeout dù chỉ hai threads | Connection pool size 1 hoặc barrier đặt sau lock của cùng row | `pg_backend_pid()`, Hikari pool, vị trí barrier. |
| Worker không thấy fixture | Test `@Transactional` chưa commit | Transaction boundary, row visible từ connection khác. |
| DB đúng nhưng HTTP vẫn 200 cho CAS failure | Controller nuốt result/exception | HTTP mapping, exception handler, row count. |
| Sau transfer error source vẫn bị debit | Missing transaction, REQUIRES_NEW sai, exception bị nuốt | Transaction manager, rollback behavior, final balances. |
| Two-row invariant sai dù mỗi row có version | Write skew | Predicate read, row-level vs aggregate-level locking. |
| Sau commit query vẫn thấy state cũ | JPA persistence context/cache hoặc replica lag | Fresh JDBC connection, entity clear/refresh, read endpoint. |
| Chỉ CI fail khi chạy song song | Shared fixture IDs, test order, background scheduler, resource contention | IDs, connection pool, container lifecycle, scheduler logs. |
| Retry transaction tạo duplicate external effect | HTTP call trong transaction hoặc key thay đổi | Outbox records, provider request journal, idempotency key. |

### 25.2. Trình tự điều tra bảy bước

1. **Đối chiếu hợp đồng:** hai operations phải cùng thành công hay một bên được phép conflict? Kỳ vọng final state phụ thuộc điều đó.
2. **Kiểm tra fixture:** initial balances/versions/IDs đã commit, không bị test khác chỉnh trước khi chạy?
3. **Kiểm tra concurrency thực:** hai workers có sessions khác nhau, đúng barrier/latch, không bị Hikari pool tự tuần tự hóa?
4. **Kiểm tra transaction:** isolation level, propagation, proxy, điểm commit/rollback và thứ tự lock có đúng?
5. **Kiểm tra câu SQL:** update literal hay `col=col+delta`, có version predicate/quantity guard, có row counts?
6. **Kiểm tra lỗi:** root SQLSTATE `55P03`, `40P01`, `40001`, `23505`, `23514`, `57014` hay timeout lấy connection?
7. **Kiểm tra state đã commit:** dùng query độc lập, kiểm tra ledger/outbox và API response; không chỉ dựa vào entity cache hoặc thrown exception.

### 25.3. Báo cáo failure không cần lộ dữ liệu nhạy cảm

```text
Test:     WalletConcurrencyIT.atomicSqlIncrementPreservesBothUpdates
Resource: walletId=<test UUID>
Threads:  worker-1, worker-2
DB:      PostgreSQL Testcontainers (test-only instance)
Isolation: READ_COMMITTED
Expected: final balance=120, version=2
Actual:   final balance=<observed>, version=<observed>
T1:       SELECT=<value>, UPDATE affected rows=<n>, outcome=<commit/error>
T2:       SELECT=<value>, UPDATE affected rows=<n>, outcome=<commit/error>
SQLState: <state or absent>
Waits:    barrier reached=<n>; connection pool active=<n>
Elapsed:  <monotonic duration>
```

Đây là **mẫu báo cáo**, không phải kết quả chạy test trong bài. Với dữ liệu production, IDs/balances có thể nhạy cảm; chỉ log fixture giả hoặc mask/hash theo chính sách. Không xuất passwords, DB connection secrets, SQL parameters chứa PII hoặc JWT/bearer tokens vào CI artifacts.

## 26. Bài tập theo tình huống và định hướng lời giải

### Tình huống A — Hai lần cộng điểm, mất một lần cộng

Hai request đều đọc balance=100 rồi ghi 110. Test tuần tự xanh, load thật sai.

**Định hướng:** tạo hai transaction riêng, barrier sau SELECT trước UPDATE, tái hiện final 110 tại `READ COMMITTED`. Sửa thành `UPDATE balance=balance+10` hoặc CAS + retry, đổi acceptance oracle thành final 120 khi cả hai operations được chấp nhận.

### Tình huống B — `@Version` được thêm nhưng vẫn mất cập nhật

Developer gắn `@Version` lên entity rồi dùng native bulk SQL update `UPDATE wallets SET balance=? WHERE id=?` bỏ qua version.

**Định hướng:** bulk/native updates không tự áp dụng optimistic version predicate của entity JPA. Test JPA service và native repository path thật; dùng `WHERE version=?` và kiểm tra affected row count, hoặc chuyển sang managed entity update/flush đúng. Đừng suy annotation bảo vệ mọi đường ghi.

### Tình huống C — Cuối cùng chỉ còn một sản phẩm

Hai requests đều kiểm tra `SELECT quantity FROM stock_items` thấy 1, sau đó tạo hai đơn hàng, trừ tồn và báo 200.

**Định hướng:** conditional atomic decrement `WHERE quantity>=1` và chỉ tạo order/commit success khi affected rows=1 trong transaction phù hợp. Test hai concurrent requests: đúng một success, một out-of-stock, final quantity=0, chỉ một order commit.

### Tình huống D — Test optimistic locking trả exception nhưng HTTP báo 200

JPA đã ném optimistic conflict tại flush/commit; controller catch exception rồi trả success để frontend không hiện lỗi.

**Định hướng:** API nên map conflict thành 409/412 theo contract, và không ghi audit/outbox của transaction thất bại. Test qua MockMvc/real HTTP với repository thật, assert response từng request và DB state.

### Tình huống E — `SELECT FOR UPDATE` được gọi trước `@Transactional`

Service mở connection auto-commit, query `FOR UPDATE` rồi trả connection về pool, sau đó update ở transaction khác.

**Định hướng:** row lock thường được nhả cuối transaction của SELECT, nên không bảo vệ tính toán sau đó. Gộp SELECT + business decision + UPDATE trong cùng transaction, gọi qua Spring proxy/`TransactionTemplate`. Kiểm chứng bằng hai workers cạnh tranh.

### Tình huống F — Deadlock khi chuyển giữa hai ví

T1 khóa ví A rồi B; T2 khóa B rồi A; một bên nhận `40P01`.

**Định hướng:** tạo two-row lock contention với barrier sau lock thứ nhất; assert một transaction abort, transaction còn lại commit và tổng tiền bảo toàn. Sửa bằng thứ tự lock canonical và bounded retry sau rollback; giữ test deadlock regression.

### Tình huống G — Test ghi transaction lỗi nhưng balance vẫn sai

Chuyển tiền debit A trong `REQUIRES_NEW`, credit B ở outer transaction; credit ném lỗi, outer rollback.

**Định hướng:** debit transaction đã commit riêng. Thiết kế cả debit/credit trong một PostgreSQL transaction, test fault sau debit và query source/target đã commit, không để outer test transaction rollback che lỗi.

### Tình huống H — Hai người cùng hủy ca trực

Hai bác sĩ đều thấy còn hai người on-call, mỗi người sửa một row thành false; cuối cùng không còn người trực.

**Định hướng:** đây là write skew trên predicate chung, không phải lost update cùng row. `@Version` trên hai rows riêng có thể không phát hiện. Dùng SERIALIZABLE/retry hoặc lock aggregate/constraint phù hợp; test invariant số on-call >=1.

### Tình huống I — Test deadlock timeout nhưng root cause là pool size 1

Hai threads dùng `TransactionTemplate` và barrier, nhưng connection pool chỉ có một connection.

**Định hướng:** A giữ connection rồi chờ barrier; B chờ pool, không bao giờ tới barrier. Đặt pool đủ cho concurrent transactions, thêm test `pg_backend_pid` khác nhau, rồi mới diễn giải DB lock errors.

### Tình huống J — Dùng `Thread.sleep` để tạo tranh chấp khóa

Test tạo worker A, ngủ 100 ms rồi tạo B, đôi khi A đã commit, đôi khi chưa.

**Định hướng:** latch báo A đã thực sự giữ `SELECT FOR UPDATE` lock, sau đó B mới xin `NOWAIT`; dùng `55P03` làm oracle. Không dựa vào thời gian máy CI.

### Tình huống K — Retry trong transaction đã abort

Sau `40001`, service catch exception rồi chạy lại câu UPDATE trong cùng `@Transactional` method.

**Định hướng:** transaction đã bị PostgreSQL đánh dấu abort; phải rollback và mở transaction mới, đọc/kiểm tra/tính lại. Dùng outer retry coordinator và transaction per attempt, có max attempts/backoff, test đường retry.

### Tình huống L — Retry transfer hai lần khi HTTP timeout

Client gửi transfer thành công nhưng mất response, gửi lại command với transfer ID mới; tổng tiền trong hệ vẫn bảo toàn nhưng tiền bị chuyển hai lần.

**Định hướng:** cần stable operation ID/idempotency record và test duplicate requests. Tổng balance A+B không đủ; assert ledger row count, source/target balance và response conflict/duplicate semantics. Nếu có HTTP payment provider, cần idempotency ở provider.

### Tình huống M — `FOR UPDATE SKIP LOCKED` trả rỗng

Một API xem số dư gọi `SELECT ... FOR UPDATE SKIP LOCKED`; do row đang bị worker khác khóa, API trả 404 “không có tài khoản”.

**Định hướng:** SKIP LOCKED phù hợp queue claim, không phải phép xác định tồn tại của wallet. Dùng read semantics phù hợp hoặc chờ/timeout theo contract; test phải phân biệt row missing với locked row.

### Tình huống N — JPA test thấy balance cũ dù database đã commit

Test giữ cùng EntityManager và gọi `repository.findById` sau khi worker khác update; kết quả vẫn là managed entity cũ.

**Định hướng:** first-level cache không phải DB committed state; kết thúc/clear persistence context rồi query JDBC/transaction độc lập. Đừng đổi isolation hoặc thêm sleep trước khi xác định cache.

### Tình huống O — Một DB transaction thành công, Kafka event không đến

Transfer update DB đã commit, sau đó publisher gửi Kafka thất bại. UI thấy số dư đúng nhưng audit downstream không nhận event.

**Định hướng:** đây là distributed atomicity khác với lost update. Thêm transactional outbox cùng DB transaction; test failure sau commit và publisher retry, consumer idempotent. Không gọi một transaction annotation để bao trùm cả DB và Kafka.

### Bài thực hành tổng hợp: bộ kiểm thử concurrency đủ ranh giới

Xây suite cho một wallet API:

1. **Bug demonstration:** dùng barrier sau hai SELECT cùng row, chứng minh read–modify–write stale mất update ở `READ COMMITTED`.
2. **Atomic increment:** hai cập nhật `balance=balance+10`, final 120/version2 và cả hai rowcounts=1.
3. **CAS:** hai requests cùng version 0, một update=1, một update=0; không báo cả hai success.
4. **CAS retry:** retry với transaction mới/snapshot mới, cả hai +10 được chấp nhận, final 120.
5. **Stock:** hai buyers cùng mua món cuối, đúng một success và không âm tồn kho.
6. **Pessimistic:** `FOR UPDATE` bảo vệ read–modify–write, final balance đúng.
7. **Lock conflict:** A giữ lock, B `NOWAIT` nhận `55P03`; release và cleanup chắc chắn.
8. **Lock timeout:** `SET LOCAL lock_timeout`, kiểm tra đúng error category, không global state leak.
9. **Deadlock:** hai transactions khóa hai rows ngược thứ tự, một `40P01` rollback, tổng tiền không đổi.
10. **Transfer rollback:** credit thất bại sau debit, cả hai balances và ledger rollback.
11. **Write skew:** tái hiện hai doctors on-call trên hai rows; sửa invariant bằng isolation/coordination đúng.
12. **HTTP mapping:** conflict 409/412 theo contract, success rows tương ứng DB commits.
13. **Connection sessions:** pool có ít nhất hai connections, `pg_backend_pid` khác nhau trong hai transactions chồng lấp.
14. **Resource cleanup:** futures có deadlines, latches giải phóng, không còn leaked DB locks/sessions sau test.
15. **Outbox/idempotency:** khi transaction bị retry hoặc requests trùng, không nhân đôi transfer ledger hay external effect.
16. **CI:** fixture IDs riêng, Postgres schema/migration thật, số bài JUnit thực thi >0 và failure diagnostics có SQLSTATE.

Với mỗi case, ghi **Given – When – Then**, isolation/propagation, snapshot/lock point, expected operation outcomes, final committed state, deadline và **điều chưa được chứng minh**. Một test có hai threads nhưng không có overlaps/sessions thực không đủ để khẳng định an toàn concurrency.

## 27. Checklist trước khi đưa concurrency integration test vào CI

- [ ] Mỗi test xác định rõ loại bug: lost update, lock contention, deadlock, write skew hay partial commit.
- [ ] Có bất biến nghiệp vụ cụ thể, không chỉ assert “không ném exception”.
- [ ] Kỳ vọng kết quả phân biệt **hai operations success** với **một success/một conflict**.
- [ ] Fixture rows đã commit trước khi worker threads chạy; test không có outer transaction che visibility.
- [ ] PostgreSQL Testcontainers chạy schema/migration đúng; không dùng mock/H2 để tuyên bố đã kiểm tra PostgreSQL locks.
- [ ] Mỗi worker có transaction/connection riêng, pool size đủ và nếu cần có sanity test `pg_backend_pid`.
- [ ] Dùng `CyclicBarrier`/`CountDownLatch` điều khiển đúng điểm read/lock/update, không dùng `Thread.sleep` ép race.
- [ ] Barrier không đặt tại vị trí làm hai workers không thể cùng tới do row lock đang giữ.
- [ ] `Future#get`, latch, SQL lock/statement timeout đều hữu hạn và được cấu hình nhất quán.
- [ ] ExecutorService và JDBC resources được giải phóng trong `finally`, không để worker cũ can thiệp test sau.
- [ ] Đọc trạng thái cuối sau khi **tất cả futures** đã hoàn tất và transactions đã commit/rollback.
- [ ] Lost update regression tái hiện cùng stale snapshot; acceptance test đòi không mất các updates được chấp nhận.
- [ ] Với phép cộng/trừ đơn giản, kiểm tra atomic SQL `col = col + delta` và affected row counts.
- [ ] Với conditional stock decrement, kiểm tra `quantity>=amount`, chỉ một buyer được phép thành công khi hàng cuối.
- [ ] Với CAS/OCC, query có `version=?`, kiểm tra update=0 hoặc `@Version` exception, không báo success giả.
- [ ] JPA `@Version` không bị native bulk update bỏ qua; optimistic exceptions xuất hiện tại flush/commit được xử lý đúng.
- [ ] Retry conflict mở **transaction mới**, re-read state, có giới hạn attempts/backoff và không nhân đôi effects.
- [ ] Với `SELECT FOR UPDATE`, lock và update nằm **cùng transaction**, tránh giữ lock qua HTTP/network.
- [ ] NOWAIT và lock_timeout được phân biệt bằng SQLSTATE `55P03`; `SKIP LOCKED` không bị hiểu là row không tồn tại.
- [ ] Deadlock case chứng minh `40P01` và rollback một transaction, không đánh đồng với `57014` timeout.
- [ ] Multi-row transfer có debit + credit + ledger trong một DB transaction, lỗi giữa chừng rollback toàn bộ.
- [ ] Có test write skew khi bất biến dựa trên **tập nhiều rows**, không chỉ entity version của từng row.
- [ ] Service `@Transactional` thực sự được gọi qua Spring proxy/transaction manager đúng, tránh self-invocation và `REQUIRES_NEW` sai.
- [ ] HTTP API map optimistic conflict/lock error theo contract, không để SQL details rò rỉ.
- [ ] Database unique/check constraints được kiểm tra thật, nhưng không dùng constraint thay mọi business rules.
- [ ] Nếu có Kafka/HTTP side effects, dùng outbox/idempotency/reconcile; local DB commit không bị đồng nhất với external effect.
- [ ] Fixture IDs/schemas/resources có ownership rõ; cleanup chỉ chạy sau worker hoàn tất, không phụ thuộc thứ tự tests.
- [ ] Timeout được chẩn đoán theo SQLSTATE, pool metrics, transaction boundaries và last observed state.
- [ ] Stress/performance tests được phân biệt với deterministic concurrency correctness tests.
- [ ] CI xác nhận **JUnit thật sự chạy các `*IT`** theo task/build config; build xanh với 0 test không phải bằng chứng.
- [ ] Kết luận không khẳng định mọi lịch chạy đều an toàn chỉ từ vài scenarios; nêu rõ PostgreSQL/version/isolation và ranh giới được kiểm tra.

## Kết luận

Lost update, xung đột khóa, deadlock và cập nhật nguyên tử là **những vấn đề khác nhau** trong hệ thống đồng thời. Để kiểm thử đáng tin, cần tạo hai hoặc nhiều **transaction thật** cùng tranh chấp dữ liệu PostgreSQL, đồng bộ đúng điểm bằng latch/barrier và quan sát state đã commit. Một implementation đọc–tính–ghi stale có thể làm mất cập nhật ở `READ COMMITTED`; `UPDATE col = col + delta`, compare-and-swap với `version` và `SELECT FOR UPDATE` là những cách bảo vệ khác nhau, mỗi cách có chi phí, ưu/nhược điểm và kết quả expected riêng.

Với **JUnit 5 + Spring TestContext + PostgreSQL Testcontainers**, ta có thể chứng minh lost update, sửa bằng atomic SQL, kiểm tra optimistic/pessimistic locks, SQLSTATE `55P03`/`40P01`/`40001`, rollback khi multi-row transaction thất bại và xử lý write skew. Tuy nhiên, retry một transaction mới hoặc thêm `@Transactional` không tự bảo vệ side effects ngoài database; Kafka và HTTP provider vẫn cần outbox, idempotency và reconciliation khi phù hợp. Cuối cùng, chất lượng concurrency test không nằm ở số threads hoặc thời gian ngủ, mà ở **điều kiện cạnh tranh được kiểm soát, kết quả nghiệp vụ đo được, transaction boundaries thật, deadline hữu hạn và bằng chứng chẩn đoán đủ để tái hiện lỗi**.
