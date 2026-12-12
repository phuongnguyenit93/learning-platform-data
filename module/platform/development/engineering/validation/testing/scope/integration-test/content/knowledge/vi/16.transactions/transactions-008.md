# Rollback khi lỗi xảy ra sau khi đã thay đổi một phần dữ liệu

## 1. Bài toán: thao tác đầu thành công, thao tác sau thất bại

Một giao dịch nghiệp vụ thường gồm nhiều thao tác ghi. Ví dụ, khi chuyển 100 đơn vị số dư từ tài khoản A sang tài khoản B, hệ thống có thể:

1. Trừ 100 khỏi tài khoản A.
2. Cộng 100 vào tài khoản B.
3. Ghi bản ghi sổ cái với `requestId` để truy vết và chống xử lý lặp.
4. Hoàn tất transaction và trả kết quả.

Nếu bước 3 gặp lỗi ràng buộc `UNIQUE`, **hai thay đổi số dư đã được thực thi trước đó có bị hoàn tác không?** Một HTTP response lỗi hoặc exception trong JUnit chưa tự trả lời được câu hỏi này. Muốn kiểm chứng rollback, phải đọc trạng thái persistence **sau khi transaction đã kết thúc**, đối chiếu với snapshot ban đầu và khẳng định không có dữ liệu mới bị lưu một phần.

Trong chương **Giao dịch** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta dùng kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và các dependency bên ngoài**. Công cụ thực hành gồm **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**, hướng tới bộ test đủ ổn định và có thể chạy lặp trên CI.

Đây là một loại test quan trọng vì nhiều bài test chỉ kiểm tra luồng thành công: “đã ghi bản ghi”. Kiểm thử rollback đi xa hơn: **khi một lỗi xuất hiện sau một phần thao tác, những thay đổi thuộc cùng transaction phải không còn nhìn thấy ở trạng thái đã commit**.

### Sau bài này, người học có thể

- Nêu rõ *atomicity* và giới hạn của rollback trong một resource/transaction.
- Xác định **điểm tiêm lỗi** sau ít nhất một thao tác ghi đã thực thi.
- Thiết kế Given–When–Then với snapshot trước giao dịch và assertion sau rollback.
- Dùng Spring `@Transactional`, JDBC/PostgreSQL thật và Testcontainers để kiểm chứng rollback.
- Phân biệt rollback trên exception runtime, checked exception, exception bị bắt và trạng thái `rollback-only`.
- Phân tích tác động của `REQUIRES_NEW`, `NESTED`, JPA `flush`, self-invocation và nhiều transaction khác nhau.
- Biết vì sao database rollback không tự hoàn tác một HTTP call hoặc message Kafka đã gửi.
- Tổ chức fixture, cleanup và log để test hồi quy không phụ thuộc thứ tự thực thi trên CI.

## 2. Tính nguyên tử và “đã UPDATE” khác “đã COMMIT”

Tính **atomicity (nguyên tử)** trong ACID yêu cầu các thay đổi thuộc một transaction hoặc được commit như một đơn vị, hoặc không được commit. Câu lệnh `UPDATE` chạy thành công bên trong transaction chưa đồng nghĩa dữ liệu đã được commit.

Giả sử A bắt đầu với 1.000 và B bắt đầu với 200:

| Thời điểm | A trong transaction | B trong transaction | Trạng thái bên ngoài sau khi kết thúc |
|---|---:|---:|---|
| Trước giao dịch | 1.000 | 200 | A=1.000, B=200 |
| Sau `UPDATE A -100` | 900 | 200 | Chưa thể kết luận vì transaction chưa hoàn tất |
| Sau `UPDATE B +100` | 900 | 300 | Vẫn chưa commit |
| `INSERT ledger` lỗi `UNIQUE` | Transaction phải xử lý lỗi | Transaction phải xử lý lỗi | Chưa kết luận cho đến khi rollback/commit hoàn tất |
| Sau rollback thành công | — | — | **A=1.000, B=200** |

Ở mức PostgreSQL, khi một câu SQL trong transaction thất bại, transaction thường chuyển sang trạng thái lỗi; tiếp tục query trong cùng transaction khi chưa rollback có thể nhận lỗi “current transaction is aborted”. Trong bài test, hãy **đợi lời gọi transactional service trả về bằng exception**, để transaction interceptor hoàn tất rollback, rồi query database lại trong một ngữ cảnh đọc sạch.

Một test chỉ kiểm tra `assertThrows(...)` có thể pass dù logic làm rò một thay đổi vào transaction khác. Một test chỉ kiểm tra số dư A sau giao dịch cũng chưa đủ nếu B hoặc sổ cái bị ghi sai. Chúng ta cần kiểm tra **tập bất biến nghiệp vụ**.

### Không đồng nhất ba khái niệm

- **SQL đã gửi:** câu lệnh cập nhật đã được thực thi, row có thể bị khóa và thay đổi tạm thời bên trong transaction.
- **Flush:** JPA/Hibernate đồng bộ câu SQL đang chờ xuống database; **không đồng nghĩa commit**.
- **Commit:** transaction hoàn tất thành công, dữ liệu trở thành trạng thái bền vững theo cơ chế database.

Rollback hoàn tác những thay đổi **chưa commit và thực sự thuộc transaction đó**. Nó không quay ngược thời gian hay tự động đảo các thao tác đã commit ở một transaction độc lập.

## 3. Xác định ranh giới giao dịch trước khi thiết kế test

Một sơ đồ transaction hữu ích:

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant P as Spring Transaction Proxy
    participant S as TransferService
    participant D as PostgreSQL
    T->>P: transfer(A, B, 100, requestId)
    P->>D: BEGIN transaction
    P->>S: Execute business method
    S->>D: UPDATE A: balance -= 100
    D-->>S: affected rows = 1
    S->>D: UPDATE B: balance += 100
    D-->>S: affected rows = 1
    S->>D: INSERT ledger(requestId)
    D--xS: Duplicate key / UNIQUE violation
    S--xP: Unchecked DataIntegrityViolationException
    P->>D: ROLLBACK transaction
    P--xT: Propagate exception
    T->>D: SELECT balances + ledger after rollback
    D-->>T: Original committed state
    T->>T: Assert all invariants
```

Điều kiện then chốt ở đây:

1. `TransferService.transfer(...)` được gọi **qua Spring transactional proxy**, không phải tự gọi qua `this` trong cùng bean.
2. Cả hai `UPDATE` và `INSERT` tham gia **cùng một transaction manager và datasource**.
3. Lỗi cuối cùng khiến Spring đánh dấu rollback theo quy tắc phù hợp.
4. Chưa có transaction khác đã commit một phần thay đổi và chưa có side effect ngoại vi cần hoàn tác riêng.
5. Test không tự bọc service call trong một transaction JUnit còn mở và dùng rollback của test để tạo ra bằng chứng giả.

**Mục tiêu của bài test không phải thấy lệnh ROLLBACK trong log là đủ**, mà là quan sát rằng trạng thái sau lỗi bằng trạng thái trước Act theo các bất biến đã định.

## 4. Thiết kế một tình huống Given–When–Then chặt chẽ

### Given — tạo tiền điều kiện và một lỗi xảy ra *muộn*

- Tạo tài khoản A và B với ID duy nhất, số dư A=1.000, B=200.
- Tạo sẵn một bản ghi `transfer_ledger` với `requestId` xác định để cố ý gây trùng khóa khi service INSERT.
- Đảm bảo bản ghi đó đúng schema, đã commit và không thuộc dữ liệu của test khác.
- Đọc snapshot trước Act: hai số dư, số lượng và dữ liệu của sổ cái ứng với `requestId`.
- Đảm bảo PostgreSQL Testcontainers và migration/schema đã sẵn sàng.

### When — buộc lỗi sau hai thay đổi thật

- Gọi `TransferService.transfer(A, B, 100, requestId)`.
- Service thực hiện cả hai câu `UPDATE` qua JDBC trên PostgreSQL.
- Bước `INSERT transfer_ledger` vi phạm khóa chính/unique constraint và ném `DataIntegrityViolationException`, một unchecked exception.
- Spring transaction interceptor rollback transaction.

### Then — kiểm chứng hậu quả nghiệp vụ

- Xác nhận service call **ném đúng loại exception** (không chỉ “có bất kỳ lỗi”).
- Đọc lại A và B qua JDBC sau khi transaction kết thúc.
- Assert A=1.000 và B=200, tức không còn dấu vết của hai `UPDATE`.
- Assert chỉ có bản ghi ledger tồn tại từ trước với `requestId` đó, không có hàng mới.
- Assert fixture và các bản ghi khác không bị ảnh hưởng ngoài dự kiến.
- Dọn fixture đúng thứ tự quan hệ sau test.

Một kịch bản Gherkin cô đọng:

```gherkin
Feature: Tính nguyên tử của chuyển số dư

  Scenario: Lỗi ghi sổ cuối cùng rollback cả hai cập nhật
    Given tài khoản A có số dư 1000
    And tài khoản B có số dư 200
    And transfer_ledger đã có một bản ghi với requestId R
    When gọi chuyển 100 từ A sang B với requestId R
    Then thao tác thất bại do requestId trùng khóa
    And tài khoản A vẫn có số dư 1000
    And tài khoản B vẫn có số dư 200
    And không có bản ghi ledger mới nào được commit
```

Lưu ý: ở một sản phẩm hoàn chỉnh, service có thể kiểm tra idempotency **trước khi** thay đổi tiền. Test ở đây cố ý đặt lỗi ràng buộc ở thao tác cuối để kiểm tra bảo đảm của **transaction boundary**, không đề xuất đưa logic “ghi sổ trễ sau khi chuyển số dư” vào thiết kế nghiệp vụ nếu hợp đồng yêu cầu kiểm tra trùng trước đó.

## 5. Schema PostgreSQL làm rõ tính chất được kiểm tra

Một schema tối giản, do migration của ứng dụng tạo trong môi trường test:

```sql
CREATE TABLE account (
    id UUID PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_ledger (
    request_id UUID PRIMARY KEY,
    from_account UUID NOT NULL REFERENCES account(id),
    to_account UUID NOT NULL REFERENCES account(id),
    amount BIGINT NOT NULL CHECK (amount > 0)
);
```

Các đặc điểm đáng chú ý:

- `account.id` và `transfer_ledger.request_id` là các khóa duy nhất.
- `CHECK (balance >= 0)` giới hạn số dư hợp lệ ở mức DB.
- `FOREIGN KEY` yêu cầu bản ghi sổ cái tham chiếu tài khoản thật.
- Khi test cố INSERT `request_id` đã tồn tại, PostgreSQL phát lỗi unique constraint; Spring JDBC chuyển lỗi thành `DataIntegrityViolationException` trong điều kiện cấu hình exception translation thông thường.

**Tại sao dùng PostgreSQL thật?** Một database in-memory khác engine có thể xử lý transaction, lock, constraint, SQL dialect và exception mapping khác. Nếu mục tiêu là xác minh PostgreSQL production-compatible, Testcontainers là cách thu hẹp khoảng cách giữa dev và CI.

Không cần test tự sửa migration hoặc tạo schema ngoài vòng đời sản phẩm; ví dụ giả định bảng được tạo bằng migration đã có trong ứng dụng. Bài thực hành có thể bổ sung migration tương ứng vào dự án thật.

## 6. Mã sản phẩm minh họa: service có một transaction chung

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(
            UUID fromId, UUID toId, long amount, UUID requestId) {

        if (amount <= 0 || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        int debited = jdbc.update(
            """
            UPDATE account
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """,
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException(
                "Source account absent or insufficient balance"
            );
        }

        int credited = jdbc.update(
            """
            UPDATE account
            SET balance = balance + ?
            WHERE id = ?
            """,
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException(
                "Destination account not found"
            );
        }

        // Cố ý nằm SAU hai UPDATE để kiểm chứng rollback muộn.
        jdbc.update(
            """
            INSERT INTO transfer_ledger
                (request_id, from_account, to_account, amount)
            VALUES (?, ?, ?, ?)
            """,
            requestId, fromId, toId, amount
        );
    }
}
```

Trong phạm vi ví dụ:

- `JdbcTemplate` dùng DataSource của ứng dụng.
- Transaction manager Spring quản lý JDBC transaction trên DataSource đó.
- Các lệnh `UPDATE` và `INSERT` chạy trong cùng transaction được mở bởi `@Transactional`.
- Constraint `UNIQUE` là nguyên nhân gây lỗi, không cần thêm một `if (testMode) throw ...` vào production code.
- `DataIntegrityViolationException` là unchecked; quy tắc mặc định của Spring làm rollback khi exception này đi ra khỏi transactional method.

**Giới hạn thiết kế:** ví dụ tập trung vào tính nguyên tử khi fail. Một hệ thống chuyển tiền thật còn cần kiểm soát idempotency, concurrency, lock/isolation, audit, security và đối soát. Transaction test này không chứng minh tất cả tính chất ấy.

## 7. Test tích hợp hoàn chỉnh với JUnit 5 và Testcontainers

Ví dụ sau kiểm tra một service bean thực thay vì mock repository. Giả định ứng dụng Spring Boot đã có `TransferService`, schema migration như mục 5, dependency Spring JDBC, JUnit Jupiter, AssertJ, Testcontainers PostgreSQL và Docker. Cách chọn `webEnvironment = NONE` là có chủ đích: mục tiêu trực tiếp là **transaction service → PostgreSQL**, chưa cần kiểm tra đường HTTP.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class TransferRollbackIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("transfer_it");

    @DynamicPropertySource
    static void postgresConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TransferService transfers;

    private UUID sourceId;
    private UUID targetId;
    private UUID duplicateRequestId;

    @BeforeEach
    void seedCommittedFixture() {
        sourceId = UUID.randomUUID();
        targetId = UUID.randomUUID();
        duplicateRequestId = UUID.randomUUID();

        // Test method không có @Transactional:
        // mỗi lệnh JDBC seed hoàn tất trước khi service được gọi.
        jdbc.update(
            "INSERT INTO account(id, balance) VALUES (?, ?)",
            sourceId, 1000L
        );
        jdbc.update(
            "INSERT INTO account(id, balance) VALUES (?, ?)",
            targetId, 200L
        );

        // Bản ghi hợp lệ đã tồn tại: INSERT cuối trong service
        // sẽ vi phạm PRIMARY KEY của request_id.
        jdbc.update(
            """
            INSERT INTO transfer_ledger
                (request_id, from_account, to_account, amount)
            VALUES (?, ?, ?, ?)
            """,
            duplicateRequestId, sourceId, targetId, 25L
        );
    }

    @Test
    void duplicateLedgerInsert_rollsBackBothBalanceChanges() {
        // GIVEN: snapshot trước Act.
        assertThat(balance(sourceId)).isEqualTo(1000L);
        assertThat(balance(targetId)).isEqualTo(200L);
        assertThat(ledgerCount(duplicateRequestId)).isEqualTo(1L);

        // WHEN: hai UPDATE được thực thi trước INSERT thất bại.
        assertThatThrownBy(() ->
            transfers.transfer(
                sourceId, targetId, 100L, duplicateRequestId
            )
        ).isInstanceOf(DataIntegrityViolationException.class);

        // THEN: quan sát SAU khi transactional proxy đã rollback.
        assertThat(balance(sourceId)).isEqualTo(1000L);
        assertThat(balance(targetId)).isEqualTo(200L);

        // Ledger cũ vẫn còn, không có insert mới được commit.
        assertThat(ledgerCount(duplicateRequestId)).isEqualTo(1L);
        Long originalAmount = jdbc.queryForObject(
            "SELECT amount FROM transfer_ledger WHERE request_id = ?",
            Long.class, duplicateRequestId
        );
        assertThat(originalAmount).isEqualTo(25L);
    }

    private Long balance(UUID accountId) {
        return jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ?",
            Long.class, accountId
        );
    }

    private Long ledgerCount(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM transfer_ledger WHERE request_id = ?",
            Long.class, requestId
        );
    }

    @AfterEach
    void cleanup() {
        // Dọn bản ghi con (FK) trước khi dọn account.
        if (duplicateRequestId != null) {
            jdbc.update(
                "DELETE FROM transfer_ledger WHERE request_id = ?",
                duplicateRequestId
            );
        }
        if (sourceId != null) {
            jdbc.update(
                "DELETE FROM account WHERE id = ?", sourceId
            );
        }
        if (targetId != null) {
            jdbc.update(
                "DELETE FROM account WHERE id = ?", targetId
            );
        }
    }
}
```

### 7.1. Test vừa kiểm chứng lỗi, vừa kiểm chứng không có partial commit

Có bốn nhóm bằng chứng:

| Bằng chứng | Cách thu | Ý nghĩa |
|---|---|---|
| Lỗi xảy ra ở đường mong đợi | `assertThatThrownBy(...).isInstanceOf(DataIntegrityViolationException.class)` | Một constraint failure đã được chuyển thành unchecked exception. |
| Tài khoản A không bị trừ dở | Query `balance(sourceId)` sau khi service throw | Câu debit trước lỗi đã không commit. |
| Tài khoản B không bị cộng dở | Query `balance(targetId)` sau lỗi | Câu credit trước lỗi đã không commit. |
| Sổ cái không tăng/thay | Count theo `requestId` và đối chiếu `amount` seed | Không có ledger mới bị ghi dở; row cũ không bị mất. |

Fixture có ID ngẫu nhiên riêng từng test; các query lọc theo chính ID đó, không dựa vào tổng row count của bảng toàn hệ thống. `@AfterEach` dọn row theo ID sau khi assertion hoàn tất, giúp chạy riêng hoặc nhiều lần.

### 7.2. Tại sao không dùng `@Transactional` cho test method?

Spring TestContext có thể mở **test-managed transaction** cho phương thức test gắn `@Transactional` và mặc định rollback khi test kết thúc. Nếu gọi service trong cùng luồng, nó có thể **tham gia transaction do test mở**. Khi đó:

- Sau khi service lỗi, transaction vẫn có thể chưa được hoàn tất tại thời điểm assertion.
- Dữ liệu được rollback lúc test teardown, tạo cảm giác sản phẩm đã rollback đúng dù transaction của use case có boundary sai.
- Một số lỗi constraint khiến transaction JDBC/PostgreSQL đã ở trạng thái aborted, không thể query tiếp trong cùng transaction trước rollback.

Ở test này, **không đặt `@Transactional` trên class/method test**. Gọi service qua proxy để nó tự quản lý transaction, để exception đi ra và transaction kết thúc, sau đó dùng JDBC query quan sát trạng thái đã commit.

### 7.3. Vì sao chọn lỗi từ database thật?

Một `throw new RuntimeException(...)` được tiêm vào method cũng có thể kiểm tra rollback, nhưng nếu ném **trước khi write xảy ra**, test không chứng minh được hoàn tác dữ liệu đã thay đổi. Lỗi `UNIQUE` ở câu INSERT cuối có lợi thế:

- Hai `UPDATE` đã chạy trước đó trong method minh họa.
- Lỗi được PostgreSQL thật phát hiện.
- Có thể bắt loại exception từ Spring JDBC và quan sát toàn bộ state sau rollback.

Tuy nhiên, test phụ thuộc thứ tự SQL của service mẫu. Nếu refactor thành kiểm tra trùng `requestId` ngay từ đầu, kịch bản không còn đạt mục tiêu “lỗi sau hai UPDATE”. Khi đó phải thiết kế **fault injection seam khác** để test transaction rollback ở đúng thời điểm, thay vì ép production code làm điều không phù hợp nghiệp vụ.

## 8. Lỗi sau *một* UPDATE: kiểm tra nhánh target không tồn tại

Ngoài lỗi ràng buộc ở cuối, có thể kiểm tra trường hợp tài khoản nguồn đã bị trừ nhưng tài khoản đích không tồn tại:

```java
@Test
void missingDestination_rollsBackDebit() {
    UUID absentTarget = UUID.randomUUID();
    UUID newRequest = UUID.randomUUID();

    assertThatThrownBy(() ->
        transfers.transfer(sourceId, absentTarget, 100L, newRequest)
    ).isInstanceOf(IllegalStateException.class)
     .hasMessageContaining("Destination account not found");

    assertThat(balance(sourceId)).isEqualTo(1000L);
    assertThat(balance(targetId)).isEqualTo(200L);
    assertThat(ledgerCount(newRequest)).isZero();
}
```

Đoạn này giả định được đặt trong class `TransferRollbackIT` ở mục 7, sử dụng cùng fixture của `@BeforeEach`. Trong service mẫu, câu `UPDATE account SET balance... WHERE id=?` dành cho target ảnh hưởng 0 row, sau đó ném exception. Nếu transaction bị bỏ hoặc chuyển thành nhiều transaction nhỏ, câu debit đầu có thể commit dở và assertion số dư nguồn sẽ fail.

**Điểm cần review:** assertion không chỉ kiểm tra exception type; nó xác minh số dư, ledger và tính toàn vẹn dữ liệu.

## 9. Spring `@Transactional`: khi nào rollback được kích hoạt?

### 9.1. Quy tắc rollback mặc định

Với declarative transaction thông thường của Spring, mặc định:

- `RuntimeException` và `Error` gây rollback.
- Checked exception (như `IOException`) **không mặc định** gây rollback nếu không có quy tắc bổ sung.
- `rollbackFor`, `noRollbackFor` và cấu hình transaction policy của ứng dụng có thể thay đổi hành vi.

Ví dụ khai báo rollback trên một checked exception:

```java
@Transactional(rollbackFor = IOException.class)
public void importOrder() throws IOException {
    repository.save(order);
    externalImporter.readAndValidate(); // có thể ném IOException
}
```

Nếu `IOException` thoát ra ngoài method và Spring transaction interceptor nhận được nó, annotation ở trên yêu cầu rollback. Không dùng `rollbackFor = Exception.class` một cách máy móc trong mọi chỗ: cần hiểu hợp đồng lỗi nào phải làm hủy transaction và lỗi nào có thể trả về kết quả nghiệp vụ sau khi dữ liệu được commit đúng.

Các dự án có chính sách rollback mặc định đã thay đổi ở cấu hình framework có thể không giống quy tắc mặc định trên. Đọc cấu hình transaction manager/annotations hiện dùng trước khi viết assertion dựa trên checked exception.

### 9.2. Bắt exception rồi trả về thành công có thể khiến commit

Phản ví dụ:

```java
@Transactional
public TransferResult transferAndIgnoreFailure(...) {
    debitSource();
    creditTarget();
    try {
        notificationClient.notifyTransfer();
    } catch (IOException ex) {
        log.warn("notification failed", ex);
    }
    return TransferResult.SUCCESS;
}
```

Nếu exception bị bắt và method trả về bình thường, Spring transaction interceptor **không nhìn thấy exception ấy** để áp dụng rollback rule. Transaction có thể commit; việc này có thể hoàn toàn đúng nếu notification là tác vụ không thiết yếu, nhưng **sai** nếu hợp đồng đòi hủy cả transfer khi notification lỗi.

Để có rollback có chủ đích, có thể ném tiếp exception phù hợp, cấu hình `rollbackFor` hoặc đánh dấu rollback-only trong transaction đang được quản lý. **Không xem mọi lỗi logging/notification là lý do phải rollback nghiệp vụ**: quyết định phụ thuộc domain.

### 9.3. `rollback-only` và `UnexpectedRollbackException`

Một method trong transaction chung có thể đánh dấu transaction rollback-only, nhưng outer method bắt exception và cố trả về bình thường. Đến commit, transaction manager phát hiện rollback-only và có thể ném `UnexpectedRollbackException`. Điều đó cho biết outer caller đã kỳ vọng commit trong khi transaction nội bộ đã bị đánh dấu không thể commit.

Trong test, đừng sửa bằng cách bắt rồi bỏ `UnexpectedRollbackException`; hãy xác định component nào đánh dấu rollback-only, ranh giới nào dự định commit và hợp đồng cần trả lỗi gì cho client.

## 10. Propagation: transaction con có thể phá giả định “tất cả rollback”

Đây là điểm rất dễ bị hiểu sai khi test có nhiều repository/service.

| Propagation | Ý nghĩa thường gặp | Tác động đến kiểm thử rollback |
|---|---|---|
| `REQUIRED` (mặc định) | Tham gia transaction hiện có, hoặc tạo một transaction mới nếu chưa có. | Các thao tác cùng transaction có thể rollback chung. |
| `REQUIRES_NEW` | Tạm dừng transaction hiện có và tạo transaction độc lập. | Transaction mới **có thể commit riêng**; outer rollback không tự undo commit đó. |
| `NESTED` | Tạo savepoint trong một physical transaction nếu manager/resource hỗ trợ. | Rollback tới savepoint có thể giữ phần trước; không đồng nghĩa một commit DB độc lập. |
| `NOT_SUPPORTED` | Thực thi không nằm trong transaction hiện có (tạm dừng nó). | Ghi dữ liệu có thể autocommit tùy API/connection; không được đảm bảo rollback cùng outer. |
| `SUPPORTS` | Tham gia transaction nếu có; nếu không thì có thể không có transaction. | Hành vi phụ thuộc caller và cấu hình thực tế. |

### 10.1. `REQUIRES_NEW` làm partial commit “hợp lệ” ở cấp kỹ thuật

Ví dụ:

```java
@Service
class TransferService {
    private final AuditService audit;

    @Transactional
    public void transfer() {
        updateBalances();
        audit.writeAuditInNewTransaction();
        throw new IllegalStateException("Late failure");
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAuditInNewTransaction() {
        // INSERT audit, commit transaction riêng.
    }
}
```

Đây là minh họa khi lời gọi đi **qua proxy của bean AuditService**. Nếu audit đã commit trong `REQUIRES_NEW`, outer transaction rollback số dư **không xóa audit row**. Điều đó có thể là thiết kế chủ đích (ví dụ audit ghi nhận cả lần xử lý lỗi), hoặc là lỗi nếu hệ thống yêu cầu không để lại dấu vết. Test phải phát biểu hợp đồng rõ:

- Nếu mọi row đều phải nguyên tử: không được đưa thao tác đó vào transaction riêng đã commit.
- Nếu audit lỗi phải còn: assert audit row **vẫn tồn tại** và số dư đã rollback.
- Nếu audit độc lập chỉ ghi “đã thử” thay vì “đã thành công”, phải kiểm tra status của audit để tránh phát tín hiệu sai.

### 10.2. `NESTED` không phải luôn có sẵn

`NESTED` phụ thuộc khả năng savepoint của transaction manager và driver/resource. Với JDBC và manager phù hợp, có thể rollback phần sau về savepoint; với JPA hoặc configuration khác, nested semantics có thể không được hỗ trợ như mong muốn. Không suy diễn rằng `@Transactional(propagation=NESTED)` hoạt động đồng nhất ở mọi stack hoặc có thể dùng để kiểm tra giao dịch phân tán.

### 10.3. Self-invocation bỏ qua proxy

`@Transactional` mặc định trong chế độ Spring proxy không tự áp dụng cho lời gọi nội bộ kiểu `this.innerMethod()`. Nếu outer method không có transaction mà nó gọi method nội bộ có annotation, transaction có thể **không được mở** như kỳ vọng.

Hãy test qua **Spring-managed bean/proxy**, và khi cần ranh giới độc lập hãy tách method được gọi ra bean riêng hoặc dùng transaction management có chủ đích. Không tạo object `new TransferService(...)` rồi mong annotation tự hoạt động.

## 11. JPA `flush`, persistence context và kiểm tra trạng thái thực

Với Spring Data JPA/Hibernate, code như:

```java
@Transactional
public void createOrderAndFail() {
    Order order = repository.save(new Order(...));
    entityManager.flush();
    throw new IllegalStateException("late failure");
}
```

có thể gửi `INSERT` thực xuống database ở `flush()`, nhưng transaction **chưa commit**. Khi unchecked exception thoát khỏi transaction proxy, toàn bộ thay đổi trong transaction bị rollback.

Cần phân biệt:

- `repository.save()` có thể chỉ quản lý entity trong persistence context, tùy ID strategy và flush.
- `entityManager.flush()` ép đồng bộ SQL đang chờ, hữu ích để bảo đảm lỗi constraint phát sinh **trước khi method kết thúc**, nhưng **không commit**.
- `entityManager.clear()` hoặc đọc qua JDBC/transaction mới giúp tránh kết luận dựa trên entity còn cache.
- Transaction có thể ném lỗi ở bước commit nếu flush chưa diễn ra trước đó; `assertThrows` bao quanh lời gọi **qua proxy** vẫn có thể thấy lỗi commit.
- Khi transaction PostgreSQL đã lỗi vì SQL, truy vấn bổ sung trong cùng transaction trước rollback có thể bị từ chối.

**Cách quan sát:** đợi method transactional hoàn tất/thrown, thực hiện query bằng reader không tham gia transaction đang lỗi, và assert dữ liệu thực sự đã commit. Với JPA, tránh chỉ đọc object vừa `save()` rồi tuyên bố DB rollback đúng.

## 12. Qua HTTP: lỗi trả về chưa chứng minh DB đã rollback

Nếu muốn kiểm tra cả web layer, nâng cấp test thành:

```text
JUnit TestRestTemplate
   POST /api/transfers
        |
        v
Spring Controller
        |
        v
TransferService @Transactional
        |
        v
PostgreSQL Testcontainers
        |
        v
ControllerAdvice chuyển exception thành HTTP response
```

Test gọi HTTP thật với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, sau đó:

1. Assert response status theo **hợp đồng API đã định nghĩa** (ví dụ HTTP `409 Conflict` cho `requestId` trùng).
2. Query account và ledger qua JDBC sau khi HTTP request kết thúc.
3. Assert A, B giữ nguyên và ledger không có row mới.
4. Nếu có idempotency, kiểm tra response/error code tương ứng chứ không chỉ 4xx/5xx chung chung.

Ví dụ pseudocode dành cho phần Then:

```java
ResponseEntity<ApiError> response = http.postForEntity(
    "/api/transfers", request, ApiError.class
);
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);

assertThat(jdbc.queryForObject(
    "SELECT balance FROM account WHERE id = ?",
    Long.class, sourceId
)).isEqualTo(1000L);
assertThat(jdbc.queryForObject(
    "SELECT balance FROM account WHERE id = ?",
    Long.class, targetId
)).isEqualTo(200L);
```

Test ở đây giả định controller đã map `DataIntegrityViolationException` hoặc exception nghiệp vụ thích hợp ra `409`; Spring Boot **không tự cam kết** mọi lỗi duplicate key đều được map thành 409. Hãy viết assertion theo contract thật của ứng dụng.

### Bẫy transaction của HTTP test

`@Transactional` trên phương thức JUnit với `RANDOM_PORT` thường chỉ quản lý transaction của **luồng test**. HTTP server xử lý request ở **luồng khác** và tự commit/rollback theo transaction của nó. Test-managed rollback ở cuối method **không xóa** dữ liệu server đã commit. Vì vậy:

- Seed fixture đã commit trước HTTP request.
- Không dùng rollback của JUnit như bằng chứng rollback service.
- Cleanup các row đã tạo/seed qua requestId hoặc dùng database/schema cô lập.
- Với async consumer, đợi completion cần thiết trước cleanup hoặc hủy môi trường cô lập sau suite.

## 13. DB rollback không tự hoàn tác Kafka, HTTP và hệ thống ngoài

Một Spring local transaction trên PostgreSQL **không bao trùm** mọi giao tiếp network của ứng dụng.

```mermaid
flowchart TD
    R["HTTP request"] --> S["OrderService @Transactional"]
    S -->|"INSERT orders"| DB[("PostgreSQL transaction")]
    S -->|"Send event"| K[("Kafka broker")]
    S -->|"Call provider"| E["External HTTP API"]
    S --> F{"Lỗi phát sinh sau đó?"}
    F -->|"Yes"| RB["DB transaction ROLLBACK"]
    RB -.->|"Không tự xóa event"| K
    RB -.->|"Không đảo side effect"| E
```

Giả sử service:

1. Ghi order trong PostgreSQL (chưa commit).
2. Gửi email hoặc yêu cầu thanh toán tới external API.
3. Gặp lỗi và rollback database.

DB rollback **không hủy email đã gửi hoặc thanh toán mà bên ngoài đã ghi nhận**. Nếu Kafka event được publish và broker chấp nhận trước rollback, message cũng không tự biến mất chỉ vì DB rollback. Transaction của producer/broker là một cơ chế riêng, không nên mặc định được đồng bộ nguyên tử với DB.

### 13.1. Transactional outbox giảm rủi ro mất sự kiện

Một giải pháp cho nghiệp vụ cần event sau commit:

- Trong **một DB transaction**, ghi row nghiệp vụ và row `outbox`.
- Nếu lỗi trong transaction: **cả hai row rollback**.
- Sau commit, relay độc lập đọc outbox và publish Kafka.
- Relay có thể retry và phát trùng; consumer cần idempotency theo hợp đồng.

Test rollback phù hợp với outbox phải assert **cả row nghiệp vụ và row outbox không xuất hiện mới** khi giao dịch lỗi. Test thành công phải kiểm tra relay/consumer bằng test riêng; một rollback test chưa chứng minh cơ chế at-least-once, retry hoặc duplicate handling.

### 13.2. Saga và hành động bù trừ

Nếu luồng trải qua nhiều service/database độc lập, có thể cần *saga/compensation* thay vì hy vọng có một local rollback bao trùm tất cả. Ví dụ payment đã thành công nhưng việc tạo shipping thất bại: workflow có thể phát lệnh hoàn tiền và cập nhật trạng thái theo tiến trình bù trừ.

**Compensation không phải rollback ACID**: nó là một hành động nghiệp vụ mới, cũng có thể thất bại, retry hoặc bị lặp. Kiểm thử phải quan sát trạng thái cuối, idempotency và thời điểm eventual consistency; không chỉ assert transaction manager phát lệnh ROLLBACK.

## 14. Các tình huống sai làm rollback test xanh giả

### 14.1. Lỗi xảy ra trước thao tác ghi đầu tiên

Nếu service validate input trước rồi ném `IllegalArgumentException`, số dư vẫn nguyên. Một test tên “rollback sau cập nhật” có thể pass, dù không có SQL write nào đã chạy.

**Khắc phục:** chọn điểm lỗi biết chắc xảy ra **sau** bước ghi cần kiểm tra; ví dụ duplicate key ở INSERT cuối của service mẫu, hoặc một fault-injection seam có kiểm soát sau khi repository/DB được gọi.

### 14.2. Chỉ assert exception

`assertThrows(Exception.class, ...)` mà không đọc DB chỉ chứng minh có lỗi. Thay bằng exception đúng loại + snapshot trước/sau của tất cả row liên quan.

### 14.3. Mock repository chứa rủi ro chính

Nếu mục tiêu là atomicity PostgreSQL, mock `JdbcTemplate` hoặc `OrderRepository` không kiểm tra transaction thật. Hãy giữ DataSource và DB engine thật; chỉ mock các dependency **ngoài phạm vi** và công khai giới hạn bằng chứng.

### 14.4. Gắn `@Transactional` lên test rồi dựa vào teardown rollback

Một bài test có thể xanh vì chính JUnit rollback toàn bộ fixture và dữ liệu service cùng transaction, không phải vì service quản lý transaction đúng. Tránh test-managed transaction khi muốn xác minh service tự rollback sau exception.

### 14.5. Catch exception trong service rồi trả bình thường

Nếu service nuốt unchecked exception trước khi transaction interceptor thấy nó, transaction có thể commit phần đã thay đổi. Xác định rõ chính sách lỗi và rollback; đừng sửa test bằng cách bỏ assertion số dư.

### 14.6. `REQUIRES_NEW` commit một phần

Một helper/audit method chạy transaction riêng có thể commit trước khi outer fail. Nếu bất biến đòi tất cả rollback, đây là lỗi thiết kế. Nếu audit phải tồn tại, test cần assert trạng thái đúng chủ đích.

### 14.7. Nhầm flush với commit hoặc đọc từ cache

`saveAndFlush()` không đồng nghĩa commit. Query bằng entity cache có thể cho dữ liệu không phản ánh trạng thái sau rollback. Dùng JDBC hoặc persistence context mới sau transaction kết thúc.

### 14.8. Đọc sai database/schema

App có thể kết nối PostgreSQL container A trong khi test probe đọc database B hoặc schema khác. Cả hai số dư “không đổi” không chứng minh rollback. Dùng chung endpoint đã cấu hình bởi Testcontainers và xác nhận fixture được ghi và đọc từ đúng datasource.

### 14.9. Fixture không cô lập hoặc cleanup làm sai kết quả

Nếu test trước để lại `requestId`, constraint có thể fail ở bước sớm hơn hoặc transaction chưa đi qua nhánh mong đợi. Dùng UUID riêng, seed có chủ đích và cleanup theo ID. Không assert “không có row ở mọi account” khi database dùng chung test khác.

### 14.10. Lỗi ngoài transaction bị nhầm thành rollback thành công

Một event Kafka hoặc HTTP call có thể đã có side effect dù row DB hoàn tác. Không tuyên bố “toàn hệ thống đã rollback” khi chỉ quan sát PostgreSQL. Ghi rõ ranh giới được test.

## 15. Thiết kế fixture, timeout và logs để chạy ổn định trên CI

| Yếu tố | Thực hành đề xuất | Rủi ro tránh được |
|---|---|---|
| Engine database | PostgreSQL Testcontainers với image/tag có chủ đích | Khác biệt SQL/constraint giữa H2 và PostgreSQL. |
| Schema | Migration thật của ứng dụng trên DB test | Test giả định sai cấu trúc bảng. |
| Fixture | ID tài khoản và requestId riêng; snapshot số dư cố định | Dữ liệu test khác làm pass/fail ngẫu nhiên. |
| Transaction boundary | Gọi service bean qua proxy, test method không tự `@Transactional` | False green do test rollback thay cho product. |
| Failure point | Lỗi DB constraint sau các write đã định | Test pass nhưng chưa thực sự có partial write. |
| Observation | Query JDBC sau khi service proxy xử lý exception | Đọc transaction chưa kết thúc hoặc JPA cache. |
| Cleanup | Xóa ledger trước account, theo đúng test IDs | Vi phạm FK hoặc rò dữ liệu giữa các lần chạy. |
| Diagnostic | Log requestId, SQLState, số dư trước/sau, phase lỗi | Phân loại lỗi rollback và fixture. |
| Parallelism | Database/schema riêng hoặc ID/cleanup không xung đột | Khóa trùng, lock race, test phụ thuộc thứ tự. |
| Scope | Phân biệt DB tx và Kafka/HTTP side effects | Kết luận quá rộng so với bằng chứng. |

### Đừng đổi assertion để chữa lỗi CI

Nếu test flake trên CI, trước hết xem:

- Container PostgreSQL có ready và schema đã migrate chưa?
- Spring TestContext có tạo đúng transaction manager, datasource và proxy không?
- Fixture đã commit trước Act hay vẫn nằm trong transaction test?
- Có test chạy song song dùng cùng row/khóa không?
- Có background consumer/scheduler khác thay đổi số dư sau rollback không?
- Exception phát sinh ở đúng câu lệnh INSERT cuối hay sớm hơn?
- Assertion đọc từ connection/schema nào và sau transaction hoàn tất chưa?

Chỉ tăng timeout khi đã có bằng chứng đây là một điều kiện thời gian cần chờ. Với rollback service đồng bộ, trạng thái DB thường có thể đọc ngay **sau khi lời gọi transactional proxy ném exception**; không cần `Thread.sleep` cố định.

### Giữ dấu vết cho trường hợp thất bại

```text
TEST: TransferRollbackIT.duplicateLedgerInsert_rollsBackBothBalanceChanges
RUN_ID: it-<uuid>
DATABASE: PostgreSQL Testcontainers, schema version <migration-id>
BEFORE: source=1000, target=200, ledgerCount(requestId)=1
ACT: transfer(sourceId, targetId, amount=100, requestId=existing)
ERROR: DataIntegrityViolationException / PostgreSQL unique constraint
AFTER: source=?, target=?, ledgerCount(requestId)=?
EXPECTED: source=1000, target=200, ledgerCount=1
TRANSACTION: service @Transactional, no test-managed transaction
```

Thay placeholder bằng giá trị **thực** từ lần fail nếu tạo reproduction bundle; không tự bịa log hoặc trạng thái. Không lưu password, token hay dữ liệu nhạy cảm. Nếu query AFTER không thực thi được vì mất kết nối, báo lỗi quan sát thay vì kết luận rollback đúng.

## 16. Bài thực hành: mở rộng kiểm thử rollback

Giả sử ứng dụng đặt hàng có bảng `orders`, `order_items` và `outbox`. Use case tạo đơn thực hiện:

1. INSERT `orders` trạng thái `NEW`.
2. INSERT hai `order_items`.
3. INSERT `outbox` với event `OrderCreated`.
4. Commit transaction.

### Yêu cầu A — lỗi sau khi đã ghi item đầu tiên

Tiêm lỗi constraint có chủ đích ở item thứ hai **sau khi** item đầu tiên được insert. Dùng PostgreSQL thật, gọi service qua transactional proxy, assert không còn `orders`, `order_items` hoặc `outbox` nào của requestId.

**Lưu ý:** nếu JPA trì hoãn SQL, hãy sử dụng `flush` tại điểm thích hợp để lỗi rơi đúng vị trí mong đợi; flush không phải commit.

### Yêu cầu B — phân biệt lỗi runtime và checked exception

Đề xuất hai test:

- Khi `IllegalStateException` thoát ra khỏi transactional method: toàn bộ write rollback.
- Khi một checked exception thoát ra: so sánh hành vi với `rollbackFor` đang cấu hình. Không giả định mọi dự án có chính sách giống nhau; ghi rõ rule dùng trong test.

### Yêu cầu C — transaction riêng được commit

Cho `AuditService.writeAttempt()` chạy `REQUIRES_NEW` để ghi “attempted” trước khi use case fail. Hãy xác định:

- `orders`/`order_items` cần rollback.
- `audit_attempt` có được phép tồn tại theo nghiệp vụ không?
- Assertion phải thay đổi thế nào khi audit được thiết kế commit độc lập?

Không nhất thiết “mọi bảng đều phải trống”; **bất biến của từng transaction** mới là nguồn xác định expected.

### Yêu cầu D — sự kiện đã ra broker

Thay vì gửi Kafka trực tiếp trước commit, dùng outbox. Thiết kế một test rollback kiểm tra `orders` và `outbox` cùng không có row mới. Thiết kế thêm một test thành công để xác minh relay và consumer thật hoạt động sau commit. Giải thích tại sao chỉ kiểm tra PostgreSQL rollback không đủ để kết luận event ngoài broker đã bị thu hồi.

### Mẫu bảng assertion

| Thành phần | Trước Act | Sau lỗi mong đợi | Cách quan sát |
|---|---|---|---|
| `orders` theo requestId | 0 | 0 | JDBC query với đúng requestId. |
| `order_items` theo orderId/requestId | 0 | 0 | Join/query phù hợp schema. |
| `outbox` theo eventId/requestId | 0 | 0 | Query DB sau transaction rollback. |
| `audit_attempt` chạy `REQUIRES_NEW` | 0 | Theo hợp đồng: 0 hoặc 1 | Query độc lập, giải thích vì sao. |
| Kafka topic | Không có record của requestId | Không nên có event cho giao dịch fail theo outbox contract | Probe Kafka riêng nếu cần kiểm chứng producer path. |
| HTTP response | — | 4xx/5xx theo API contract | TestRestTemplate và controller mapping phù hợp. |

**Tiêu chí đạt:** lỗi xảy ra sau ít nhất một write có thật; transaction scope được nêu rõ; mọi assertion so sánh trạng thái database từ đúng datasource sau khi transaction hoàn tất; kết quả không phụ thuộc test trước và không ngụ ý side effect bên ngoài được DB rollback.

## 17. Checklist review trước khi merge

- [ ] Có xác định rõ toàn bộ thao tác nào thuộc cùng transaction?
- [ ] Đã tạo fixture có dữ liệu hợp lệ, duy nhất và commit trước Act?
- [ ] Điểm lỗi nằm **sau ít nhất một write đã thực thi**, không phải trước mọi thao tác?
- [ ] Test gọi Spring bean qua transactional proxy, không self-invocation bypass?
- [ ] DataSource và transaction manager bao phủ các repository/JDBC operation cần rollback?
- [ ] Có assert exception phù hợp và đối chiếu **snapshot trước/sau** của toàn bộ dữ liệu quan trọng?
- [ ] Test không tự dùng rollback teardown để làm kết quả xanh giả?
- [ ] Query sau exception diễn ra ngoài transaction đã lỗi và tránh JPA first-level cache?
- [ ] Quy tắc unchecked/checked, `rollbackFor` và exception bị catch được kiểm tra?
- [ ] `REQUIRES_NEW`/`NESTED` và savepoint được xem xét nếu có?
- [ ] DB constraint, isolation, migration được kiểm tra trên engine thật bằng Testcontainers?
- [ ] Không khẳng định DB rollback tự thu hồi event Kafka hoặc HTTP call?
- [ ] Nếu dùng outbox, có assert rollback cả business row lẫn outbox row?
- [ ] Cleanup không che lỗi gốc và không ảnh hưởng test chạy song song?
- [ ] Mục tiêu test, giới hạn bằng chứng và log cần tái hiện được ghi rõ?
- [ ] Build/CI thực sự discovery và chạy bài integration test này, không skip?

## 18. Câu hỏi tự kiểm tra

**1. Hai câu `UPDATE` đã thành công trước khi câu `INSERT` lỗi có nghĩa hai câu UPDATE đã commit chưa?** Chưa. Trong một transaction, chúng có thể đã thực thi nhưng rollback khi lỗi cuối làm hủy toàn bộ thay đổi chưa commit.

**2. Vì sao phải kiểm tra số dư A và B sau exception?** Vì chỉ thấy exception không chứng minh không có partial commit. Cần quan sát trạng thái đã commit qua DB thật, đối chiếu dữ liệu ban đầu.

**3. `saveAndFlush()` của JPA có ngăn rollback không?** Không. Flush gửi SQL xuống DB nhưng không tự commit; nếu transaction rollback, các thay đổi thuộc transaction vẫn bị hoàn tác.

**4. Vì sao đặt `@Transactional` lên chính phương thức JUnit có thể khiến test rollback xanh giả?** Vì test-managed transaction có thể bao trùm cả service call và rollback lúc teardown, che việc service không sở hữu transaction đúng như use case thực tế.

**5. Checked exception có mặc định rollback trong Spring không?** Theo quy tắc mặc định thường không; cần `rollbackFor` hoặc chính sách giao dịch phù hợp. RuntimeException/Error mặc định gây rollback.

**6. Nếu service catch exception rồi trả về bình thường, transaction có tự rollback không?** Không thể giả định. Nếu không có rollback-only hoặc exception được interceptor quan sát, transaction có thể commit; cần xem chính sách lỗi và expected.

**7. Outer transaction rollback có xóa row đã commit bởi `REQUIRES_NEW` không?** Không. `REQUIRES_NEW` dùng transaction độc lập và có thể commit riêng.

**8. Một HTTP call đã trừ tiền ở provider bên ngoài có được PostgreSQL rollback hoàn tác không?** Không. Cần nghiệp vụ bù trừ/điều phối thích hợp; local DB transaction không bao phủ side effect đã được provider commit.

**9. Nếu test dùng Mockito mock repository mà rollback test pass, có chứng minh PostgreSQL atomicity không?** Không. Nó chỉ kiểm tra hành vi mock; cần engine DB và transaction manager thật để bảo vệ ranh giới persistence.

**10. Tại sao outbox hữu ích cho kiểm thử rollback khi có Kafka?** Vì business row và outbox row được ghi trong cùng DB transaction, nên lỗi trước commit có thể rollback cả hai; relay chỉ publish sau commit theo thiết kế.

**Kết luận:** Kiểm tra rollback khi lỗi xảy ra sau khi đã thay đổi một phần dữ liệu phải chứng minh **tính nguyên tử qua trạng thái đã commit**, chứ không dừng ở exception hoặc HTTP status. Hãy gây lỗi tại một điểm muộn có kiểm soát, chạy repository và transaction manager thật trên PostgreSQL Testcontainers, đọc lại đầy đủ các row sau khi transaction đã rollback, đồng thời phân biệt các transaction độc lập và side effect ngoài database. Đó là cách biến rollback từ một giả định về annotation `@Transactional` thành bằng chứng tích hợp có thể lặp lại trên CI.
