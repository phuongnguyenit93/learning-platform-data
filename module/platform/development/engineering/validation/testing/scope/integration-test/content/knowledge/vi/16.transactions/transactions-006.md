# Isolation level và hiện tượng đọc khi có giao dịch đồng thời

> **Chương:** Giao dịch  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Bối cảnh:** Thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích **transaction isolation** và phân biệt các hiện tượng **dirty read**, **non-repeatable read**, **phantom read** và **read skew** bằng lịch thực thi hai giao dịch.
2. Đọc bảng isolation levels của chuẩn SQL mà không nhầm nó với cam kết cụ thể của PostgreSQL; hiểu `READ UNCOMMITTED` và `REPEATABLE READ` trên PostgreSQL khác trực giác từ một số DBMS khác.
3. Lập kịch bản hai giao dịch **đang mở cùng lúc** trên các JDBC connections khác nhau để quan sát snapshot/commit một cách có kiểm soát.
4. Viết JUnit test dùng **PostgreSQL Testcontainers** để phân biệt hành vi `READ COMMITTED` và `REPEATABLE READ`.
5. Nhận diện `lost update`, `write skew`, khóa và `serialization failure`; chọn `SERIALIZABLE`, atomic update, optimistic locking hoặc constraint theo đúng bất biến nghiệp vụ.
6. Hiểu tác động của Spring `@Transactional`, propagation, proxy, persistence context và việc HTTP test chạy khác thread với test transaction.
7. Thiết kế fixture, đồng bộ, timeout, cleanup và oracle để kiểm thử đồng thời có khả năng tái lập trong CI.

## 1. Vì sao integration test phải kiểm tra isolation?

Một API đặt hàng có thể hoạt động đúng khi chỉ một người dùng gửi request. Nhưng khi hai request diễn ra gần như cùng lúc, mỗi transaction có thể đọc một trạng thái khác nhau, quyết định trên thông tin đã cũ hoặc chờ nhau khi cập nhật database. Lỗi không nhất thiết xuất hiện ở unit test vì mock repository thường trả ngay dữ liệu được lập trình trước, không có snapshot, row lock, commit và isolation semantics thật.

Giả sử dịch vụ bán hàng còn `stock = 1`. Hai request đều chạy:

```text
Đọc stock
Nếu stock >= 1 thì ghi nhận đặt hàng
Giảm stock
Commit
```

Nếu logic không bảo vệ giao dịch đồng thời, cả hai có thể suy ra “còn hàng” từ những lần đọc không được đồng bộ. Kết quả có thể là bán quá tồn kho hoặc tạo hai đơn khi chỉ được phép một. Tăng isolation có thể giúp trong một số lịch thực thi, nhưng **isolation level không thay thế thiết kế bất biến, khóa và atomic write**.

Isolation trả lời: **một giao dịch được phép quan sát thay đổi nào của các giao dịch khác, và database xử lý các lịch thực thi đồng thời ra sao?**

### Phân biệt ba thuộc tính thường bị nhầm

| Thuộc tính | Câu hỏi chính | Không thể suy ra từ nó |
|---|---|---|
| **Atomicity** | Các cập nhật trong cùng một transaction commit/rollback cùng nhau? | Hai transactions không quan sát dữ liệu thay đổi giữa các lần đọc |
| **Isolation** | Các transaction đồng thời có tương tác như một thứ tự được cho phép hay không? | Một request HTTP bất đồng bộ đã được consumer Kafka xử lý |
| **Durability** | Sau commit, dữ liệu có được giữ theo cơ chế bền vững đã cam kết? | Business invariant luôn đúng nếu code kiểm tra/sửa sai |

Trong module kiểm thử tích hợp, ta thường xác minh **giao dịch thực trên PostgreSQL**: chọn isolation, mở nhiều connections, tạo thứ tự đọc/ghi/commit và assert bằng chứng. Những bài này khác với test chỉ kiểm tra `@Transactional` tồn tại trên method.

## 2. Giao dịch đồng thời và lịch thực thi

Giả sử hai giao dịch `T1` và `T2` được database thực thi xen kẽ:

```text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 'A';   -- 100
T2: BEGIN
T2: UPDATE accounts SET balance = 150 WHERE id='A';
T2: COMMIT
T1: SELECT balance FROM accounts WHERE id = 'A';   -- ?
T1: COMMIT
```

Đáp án cho dấu hỏi phụ thuộc **isolation level**, database engine và một số điều kiện bổ sung:

- Ở PostgreSQL `READ COMMITTED`, lần `SELECT` thứ hai **có thể thấy 150** vì mỗi statement đọc một snapshot mới.
- Ở PostgreSQL `REPEATABLE READ`, hai lần `SELECT` thường **cùng thấy 100** khi giao dịch đầu đã xác lập snapshot.
- Ở PostgreSQL `SERIALIZABLE`, một số lịch thực thi với đọc/ghi phụ thuộc nhau có thể khiến **một transaction bị hủy bởi serialization failure**, cần retry **toàn bộ giao dịch**.

Không nên chỉ nhìn hai dòng `SELECT` để kết luận `SERIALIZABLE` luôn trả đúng một giá trị và không bao giờ thất bại. Nó bảo đảm kết quả các transaction **đã commit** tương đương với một lịch tuần tự phù hợp, và có thể từ chối một lịch không an toàn.

### Từ vựng cơ bản

- **Committed change:** thay đổi đã commit và có thể được công bố cho transaction khác theo isolation.
- **Uncommitted change:** thay đổi đang nằm trong transaction chưa commit, vẫn có thể rollback.
- **Snapshot:** ảnh trạng thái logic của các phiên bản row mà một statement/transaction được phép nhìn thấy.
- **MVCC:** *Multi-Version Concurrency Control*; PostgreSQL giữ các phiên bản row và dùng thông tin giao dịch/snapshot để quyết định visibility.
- **Row lock / predicate lock:** cơ chế giúp điều phối xung đột; không nên suy đoán một `SELECT` thường xuyên tự khóa row trên mọi isolation level.
- **Serialization failure:** database chủ động hủy transaction không thể hoàn tất an toàn ở lịch thực thi được chọn.

## 3. Dirty read: đọc dữ liệu chưa commit

**Dirty read** xảy ra khi `T1` đọc giá trị do `T2` vừa ghi nhưng `T2` **chưa commit**, và `T2` có thể rollback. `T1` đã dựa vào dữ liệu chưa từng tồn tại trong một trạng thái committed.

```text
T2: BEGIN
T2: UPDATE accounts SET balance = 999 WHERE id = 'A';
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 'A';  -- 999 (nếu dirty read được phép)
T2: ROLLBACK
T1: ... quyết định dựa trên số 999 không hề được commit
```

**Hậu quả nghiệp vụ:** một hệ thống có thể gửi thông báo hoặc duyệt giao dịch dựa trên số dư chưa thực sự được ghi nhận.

**Lưu ý PostgreSQL:** `READ UNCOMMITTED` được PostgreSQL xử lý với hành vi tương đương `READ COMMITTED`, vì vậy một `SELECT` thông thường **không đọc dirty row** chỉ do đặt isolation `READ UNCOMMITTED`. Đừng viết bài test PostgreSQL kỳ vọng dirty read xuất hiện ở mức này; nếu test phải kiểm chứng dirty read ở DBMS khác, hãy dựa trên tài liệu và semantics của chính engine đó.

## 4. Non-repeatable read: cùng row, hai lần đọc khác nhau

**Non-repeatable read** xảy ra khi `T1` đọc một row, `T2` sửa hoặc xóa row đó và commit, rồi `T1` đọc lại row trong **cùng transaction** nhưng thấy giá trị khác hoặc không còn row.

```text
T1: BEGIN
T1: SELECT balance ... WHERE id='A';   -- 100
T2: BEGIN
T2: UPDATE accounts SET balance=150 WHERE id='A';
T2: COMMIT
T1: SELECT balance ... WHERE id='A';   -- 150 (READ COMMITTED)
T1: COMMIT
```

Đây là hành vi có thể xảy ra ở PostgreSQL `READ COMMITTED`. Nó không đồng nghĩa database đọc dữ liệu bẩn: lần đọc thứ hai thấy **giá trị đã commit**. Ở `REPEATABLE READ` của PostgreSQL, snapshot giao dịch giữ lần đọc thứ hai nhìn vào phiên bản cũ (với những truy vấn thông thường).

### Tác động trong API/service

Một service đọc trạng thái đơn hàng hai lần trong cùng transaction: lần đầu thấy `PENDING` để quyết định, lần sau thấy `CANCELLED` sau khi request khác cập nhật. Nếu logic yêu cầu trạng thái ổn định suốt transaction, cần chọn chiến lược kiểm soát phù hợp (snapshot isolation/locking/atomic condition), chứ không chỉ dựa vào “đã bọc code trong một `@Transactional`”.

## 5. Phantom read: cùng điều kiện lọc, tập row thay đổi

**Phantom read** là khi một giao dịch lặp lại truy vấn theo **predicate** (ví dụ `WHERE status='PENDING'`) và thấy thêm/bớt những row thỏa điều kiện, do giao dịch khác đã insert/delete hoặc cập nhật row rồi commit.

```text
T1: BEGIN
T1: SELECT COUNT(*) FROM orders WHERE status='PENDING'; -- 3
T2: BEGIN
T2: INSERT INTO orders(id,status) VALUES ('N','PENDING');
T2: COMMIT
T1: SELECT COUNT(*) FROM orders WHERE status='PENDING'; -- 4 (READ COMMITTED)
T1: COMMIT
```

**Khác với non-repeatable read:** non-repeatable read thường mô tả **cùng row** đổi giá trị, trong khi phantom read mô tả **tập row thỏa predicate** thay đổi. Một cập nhật có thể vừa thay giá trị row vừa làm nó ra/vào tập kết quả; ranh giới thuật ngữ không biến chúng thành hai lỗi hoàn toàn tách biệt trong mọi truy vấn.

**PostgreSQL `REPEATABLE READ`** sử dụng snapshot ổn định xuyên transaction, do đó cũng **ngăn phantom read dạng truy vấn thông thường**: kết quả sau insert của T2 vẫn dựa trên snapshot của T1. Đây là điểm **khác với mức tối thiểu trong bảng hiện tượng của chuẩn SQL**, thường chỉ cam kết không non-repeatable read tại mức Repeatable Read, còn phantom *có thể* xảy ra trên một số hệ quản trị.

## 6. Read skew: nhìn dữ liệu từ hai thời điểm khác nhau

**Read skew** là tên thường dùng cho một giao dịch đọc **nhiều row/đối tượng có liên quan** tại các thời điểm khác nhau, dẫn tới một tổ hợp giá trị không tương ứng với một trạng thái nhất quán cần cho nghiệp vụ.

Giả sử tổng số dư ở hai tài khoản A và B luôn là 200. T2 chuyển 50 từ A sang B trong **một transaction**.

```text
Ban đầu: A = 100, B = 100

T1: BEGIN
T1: SELECT balance FROM accounts WHERE id='A'; -- 100

T2: BEGIN
T2: UPDATE accounts SET balance=50  WHERE id='A';
T2: UPDATE accounts SET balance=150 WHERE id='B';
T2: COMMIT

T1: SELECT balance FROM accounts WHERE id='B'; -- 150 (READ COMMITTED)
T1: tổng A+B = 250 (không phải snapshot nhất quán)
```

Ở PostgreSQL `READ COMMITTED`, hai `SELECT` là **hai statements** nên có thể thấy các snapshot khác nhau. Một **statement duy nhất** truy vấn cả hai số dư dùng snapshot tại thời điểm statement đó, tránh biến thể read skew này ở cấp một câu lệnh. Nếu nghiệp vụ cần nhiều câu lệnh cùng nhìn snapshot, `REPEATABLE READ` có thể phù hợp.

Read skew không phải lúc nào cũng được liệt kê như một trong **ba read phenomena cổ điển của SQL**; nó giúp mô tả vấn đề đọc phối hợp nhiều record trong hệ thống thực tế.

## 7. Bảng isolation levels: chuẩn SQL và PostgreSQL thực tế

### 7.1. Khả năng có hiện tượng theo bảng phân loại SQL truyền thống

Trong bảng dưới đây, **“Có thể”** nghĩa là mức cô lập đó **không bị chuẩn loại trừ** đối với hiện tượng tương ứng; không phải mọi DBMS đều thực sự biểu lộ nó.

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| `READ UNCOMMITTED` | Có thể | Có thể | Có thể |
| `READ COMMITTED` | Không | Có thể | Có thể |
| `REPEATABLE READ` | Không | Không | Có thể theo mức bảo đảm truyền thống |
| `SERIALIZABLE` | Không | Không | Không |

### 7.2. Cách PostgreSQL triển khai

| PostgreSQL level | Snapshot thông thường | Điểm đáng nhớ |
|---|---|---|
| `READ UNCOMMITTED` | Thực chất như `READ COMMITTED` | Không thực hiện dirty read dù câu lệnh yêu cầu mức này |
| `READ COMMITTED` (mặc định) | Snapshot mới cho mỗi statement | Có thể thấy non-repeatable/phantom/read skew giữa nhiều statements |
| `REPEATABLE READ` | Snapshot transaction (được xác lập ở lần statement thích hợp đầu) | Không thấy non-repeatable/phantom từ transaction khác; vẫn có thể có **write skew** |
| `SERIALIZABLE` | Snapshot + cơ chế phát hiện phụ thuộc serialization (SSI) | Các transaction commit phải tương đương một lịch tuần tự; có thể ném SQLSTATE `40001` |

**Không có một isolation level “tốt nhất” cho mọi use case.** Mức cao có thể tăng conflict, retry và chi phí tài nguyên; mức thấp yêu cầu application xử lý cẩn trọng invariants. Hãy chọn theo **lịch thực thi rủi ro và bất biến nghiệp vụ** thay vì mặc định “mức cao là luôn an toàn, không cần thử”.

### Ví dụ các câu lệnh SQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;

BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;
```

Đây là cú pháp PostgreSQL mẫu. Không đổi isolation *giữa chừng* sau khi transaction đã bắt đầu thực thi truy vấn và mặc nhiên kỳ vọng snapshot sẽ được thiết lập lại. Cần cấu hình isolation **trước khi bắt đầu các hoạt động SQL liên quan**.

## 8. JUnit + PostgreSQL Testcontainers: đọc hai lần dưới hai mức isolation

Ta cần một test **quan sát được sự khác biệt**, không chỉ gọi `getTransactionIsolation()` và so giá trị enum. Thiết kế:

1. Tạo account có balance = 100 và **commit dữ liệu fixture**.
2. Mở **hai JDBC connections độc lập**, đại diện cho hai backend transactions `T1` và `T2`.
3. `T1` ở isolation được chọn đọc balance lần đầu.
4. `T2` cập nhật balance = 150 rồi commit.
5. Khi `T1` vẫn chưa kết thúc, đọc balance lần hai.
6. Assert `READ COMMITTED` nhìn 150; `REPEATABLE READ` vẫn nhìn 100 trên PostgreSQL.

Để bảo đảm thứ tự, test **điều phối các thao tác tuần tự trên hai connections đang mở**. Đây vẫn là **hai giao dịch đồng thời theo nghĩa overlap về thời gian**, dù code test không tạo thêm Java threads. Cách này tốt hơn dùng `Thread.sleep` và hy vọng hai threads tự xen kẽ đúng thứ tự.

```java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class PostgreSqlIsolationReadIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("isolation_it")
            .withUsername("it")
            .withPassword("it");

    static Connection openConnection() throws SQLException {
        return DriverManager.getConnection(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
    }

    @BeforeAll
    static void prepareTable() throws SQLException {
        try (Connection c = openConnection();
             Statement ddl = c.createStatement()) {
            ddl.execute("""
                CREATE TABLE isolation_accounts (
                    id VARCHAR(80) PRIMARY KEY,
                    balance INTEGER NOT NULL
                )
                """);
        }
    }

    static int balance(Connection c, String id) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "SELECT balance FROM isolation_accounts WHERE id = ?")) {
            ps.setString(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("No account: " + id);
                }
                return rs.getInt(1);
            }
        }
    }

    static int[] readTwice(int isolation) throws SQLException {
        String id = "account-" + UUID.randomUUID();

        // Fixture được commit trước khi các transactions bắt đầu.
        try (Connection setup = openConnection();
             PreparedStatement ps = setup.prepareStatement(
                 "INSERT INTO isolation_accounts(id, balance) VALUES (?, ?)")) {
            ps.setString(1, id);
            ps.setInt(2, 100);
            ps.executeUpdate();
        }

        try (Connection reader = openConnection();
             Connection writer = openConnection()) {
            reader.setTransactionIsolation(isolation);
            reader.setAutoCommit(false);
            writer.setAutoCommit(false);

            try {
                int first = balance(reader, id);  // T1 bắt đầu đọc

                try (PreparedStatement ps = writer.prepareStatement(
                        "UPDATE isolation_accounts SET balance = ? WHERE id = ?")) {
                    ps.setInt(1, 150);
                    ps.setString(2, id);
                    assertThat(ps.executeUpdate()).isEqualTo(1);
                }
                writer.commit();                 // T2 đã commit

                int second = balance(reader, id); // T1 vẫn đang mở
                return new int[] { first, second };
            } finally {
                // Kết thúc T1 sau khi quan sát; rollback an toàn vì T1 chỉ đọc.
                reader.rollback();
                writer.rollback(); // No-op sau commit; an toàn nếu có lỗi trước đó.
            }
        }
    }

    @Test
    void readCommitted_canObserveUpdatedCommittedValue() throws SQLException {
        assertThat(readTwice(Connection.TRANSACTION_READ_COMMITTED))
            .containsExactly(100, 150);
    }

    @Test
    void repeatableRead_keepsTheOriginalSnapshot() throws SQLException {
        assertThat(readTwice(Connection.TRANSACTION_REPEATABLE_READ))
            .containsExactly(100, 100);
    }
}
```

### Vì sao bài test có giá trị?

- **PostgreSQL thật**, không phải mock repository hay H2; đây là nơi định nghĩa semantics đang được đánh giá.
- **Hai connections** có hai transactions thực. Một `SELECT` trong `T1` không buộc `T2` chờ commit đối với kiểu đọc MVCC thông thường.
- **Không dùng sleep/race**, vì `T2.commit()` xảy ra giữa hai lần đọc của `T1` theo đúng lệnh test.
- Dữ liệu fixture có ID riêng nên lần chạy khác không đụng key.
- Kết quả `[100, 150]` hoặc `[100, 100]` kiểm tra **visible state**, chứ không chỉ thông số isolation được cấu hình.

**Điều kiện chạy:** cần Java version hỗ trợ text blocks (Java 15+), JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter module và container runtime. Trong dự án dùng Java cũ hơn, thay text block bằng chuỗi SQL thường. Ví dụ là một class minh họa độc lập; không có lệnh build nào được chạy để kiểm chứng tại đây.

### Vì sao không dùng `@Transactional` trên chính test?

JUnit method ở ví dụ trực tiếp kiểm soát hai JDBC connections bằng `setAutoCommit(false)`. Nếu bọc toàn method bằng một test-managed transaction của Spring rồi chỉ dùng cùng một `JdbcTemplate` mà không kiểm soát session, rất khó chứng minh có hai giao dịch độc lập. Bài test đang **thử MVCC của PostgreSQL**, nên cách dùng JDBC trực tiếp giúp ranh giới rõ và kết quả dễ quan sát.

### Biến thể: kiểm tra phantom read

Tạo bảng `order_queue(id, status)`, ban đầu có một row `PENDING`. `T1` mở transaction, đếm `WHERE status='PENDING'`; `T2` insert một row `PENDING` rồi commit; `T1` đếm lại. Với PostgreSQL:

| Isolation của T1 | Lần đếm đầu | Lần đếm sau T2 commit |
|---|---:|---:|
| `READ COMMITTED` | 1 | 2 |
| `REPEATABLE READ` | 1 | 1 |

Đây là thiết kế test kiểm chứng **tập kết quả theo predicate**. Nếu chưa kiểm soát fixture và transaction T2 đã commit, assertion đếm toàn bảng có thể đọc cả row từ test khác, khiến kết luận sai. Hãy dùng cột `scenario_id` hoặc database riêng để lọc.

## 9. Lost update: nhìn dữ liệu đã commit vẫn có thể cập nhật sai

**Lost update** không chỉ là hiện tượng đọc: hai giao dịch đều dựa trên cùng giá trị cũ, rồi một kết quả ghi đè cập nhật của bên kia.

Giả sử `balance = 100` và logic:

```text
T1: READ balance = 100
T2: READ balance = 100
T1: tính balance + 10 = 110
T2: tính balance + 20 = 120
T1: UPDATE accounts SET balance=110; COMMIT
T2: UPDATE accounts SET balance=120; COMMIT
Kết quả: 120, trong khi nếu cộng cả hai thay đổi thì phải 130
```

Ở PostgreSQL `READ COMMITTED`, lối **đọc trong application rồi UPDATE bằng giá trị đã tính sẵn** có thể mất một cập nhật khi không có cơ chế bảo vệ. Row-level locking có thể khiến thao tác ghi chờ nhau, nhưng điều đó **không tự làm lại phép tính** đã được application thực hiện trước khi chờ.

### Giải pháp A: cập nhật nguyên tử

Khi phép tính có thể diễn đạt trong một SQL statement:

```sql
UPDATE accounts
SET balance = balance + 10
WHERE id = 'A'
RETURNING balance;
```

Với `balance = balance + ?`, PostgreSQL có thể áp dụng cập nhật trên row hiện hành sau khi xử lý xung đột khóa ở `READ COMMITTED`, thay vì client ghi đè bằng một giá trị đã tính từ bản đọc cũ. Với stock, dùng điều kiện kiểm tra và giảm trong cùng một statement:

```sql
UPDATE inventory
SET stock = stock - 1
WHERE sku = 'BOOK-001' AND stock >= 1
RETURNING stock;
```

**Oracle:** nếu chỉ còn một sản phẩm, hai requests cùng giảm kho sẽ có **tối đa một request nhận được row từ RETURNING**; request còn lại không thay đổi stock. Kiểm tra thêm kết quả đặt hàng/outbox theo hợp đồng để phát hiện “không giảm kho nhưng vẫn tạo hai đơn”.

### Giải pháp B: optimistic locking

Đọc row có `version = 7` rồi chỉ ghi khi version vẫn là 7:

```sql
UPDATE inventory
SET stock = ?, version = version + 1
WHERE sku = ? AND version = ?;
```

Nếu update count bằng 0, phiên bản đã thay đổi hoặc row không còn tồn tại: application phải xử lý conflict theo hợp đồng (trả lỗi hoặc **retry toàn bộ phép đọc–tính–ghi** với giới hạn). JPA `@Version` cũng là một cơ chế optimistic locking thường dùng khi entity được quản lý đúng.

### Giải pháp C: row locking

```sql
BEGIN;
SELECT stock FROM inventory WHERE sku = 'BOOK-001' FOR UPDATE;
-- Kiểm tra stock, ghi order và cập nhật inventory trong transaction.
COMMIT;
```

`SELECT ... FOR UPDATE` giúp khóa row đang đọc để giao dịch khác không cập nhật đồng thời theo cách xung đột trước khi transaction kết thúc. Nhưng chọn sai row hoặc bỏ sót predicate có thể vẫn để hở business invariant ở nhiều row. `SKIP LOCKED` phù hợp cho một số work queues, **không** là giải pháp tổng quát cho bảo toàn hàng tồn kho.

## 10. Write skew: đọc ổn định chưa đủ để bảo toàn bất biến

Một lỗi quan trọng dưới **snapshot isolation** là **write skew**. Hai transactions đọc cùng trạng thái tổng thể nhưng cập nhật **hai row khác nhau**, nên không va chạm trực tiếp tại cùng một row.

Ví dụ có hai bác sĩ A và B đều đang trực, quy tắc nghiệp vụ là **ít nhất một người phải trực**.

```text
Ban đầu: A.on_call=true; B.on_call=true

T1 (REPEATABLE READ): SELECT COUNT(*) WHERE on_call=true; -- 2
T2 (REPEATABLE READ): SELECT COUNT(*) WHERE on_call=true; -- 2

T1: UPDATE doctors SET on_call=false WHERE id='A';
T2: UPDATE doctors SET on_call=false WHERE id='B';

T1: COMMIT
T2: COMMIT
Cuối cùng: A=false; B=false -> vi phạm bất biến
```

Vì mỗi transaction sửa **row khác nhau**, PostgreSQL `REPEATABLE READ` có thể cho cả hai commit. Không có dirty read, non-repeatable read hay phantom read trong mỗi transaction; **vẫn sai nghiệp vụ**.

Ở PostgreSQL `SERIALIZABLE`, SSI (*Serializable Snapshot Isolation*) giám sát các phụ thuộc đọc–ghi nguy hiểm; với lịch tạo write skew tương ứng, **một transaction có thể bị hủy bằng SQLSTATE `40001`** để ngăn cả hai commit sai. Application phải retry đúng cách; không được coi `40001` là một “lỗi ngẫu nhiên của CI” rồi tắt test.

Các lựa chọn bảo vệ khác gồm khóa trên một row đại diện cho bất biến, explicit locking với cách lấy lock nhất quán, thiết kế constraint được database hỗ trợ, hoặc sắp xếp writes để thực sự xung đột. Cần chọn theo domain, không chỉ thêm `@Transactional` lên method.

### Serializable không có nghĩa không bao giờ gặp lỗi

`SERIALIZABLE` có thể làm **một transaction thất bại** để những transaction **đã commit** có thể được sắp theo một lịch tuần tự. Đây là một phần đúng của hợp đồng concurrency, không phải bằng chứng DB không ổn định. Khi xử lý `40001`, retry **toàn bộ transaction** (bao gồm đọc lại trạng thái và quyết định) thay vì chỉ lặp lại câu `UPDATE` cuối.

## 11. Spring `@Transactional`: chọn mức cô lập tại đúng điểm vào

Trong Spring, isolation thường được đặt ở **public application-service boundary** khi service chịu trách nhiệm mở giao dịch. Ví dụ:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockReservationService {

    private final InventoryRepository inventory;
    private final ReservationRepository reservations;

    public StockReservationService(
        InventoryRepository inventory,
        ReservationRepository reservations
    ) {
        this.inventory = inventory;
        this.reservations = reservations;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public ReservationResult reserve(ReserveCommand command) {
        // Mã minh họa: phần nghiệp vụ thật phải dùng conditional update,
        // khóa hoặc cơ chế tương đương để tránh overselling.
        int updated = inventory.decrementIfAvailable(
            command.sku(), command.quantity()
        );
        if (updated != 1) {
            return ReservationResult.outOfStock();
        }
        return reservations.create(command);
    }
}
```

Đây là **mẫu thiết kế**, không phải source code một dự án cụ thể. Nó minh họa service boundary chứa transaction; điều kiện an toàn nằm ở lệnh `decrementIfAvailable`, không phải ở riêng annotation.

### Bốn điểm cần kiểm chứng

1. **Proxy:** với Spring transaction management dựa trên proxy, lời gọi từ **bên ngoài** đến Spring bean đi qua proxy thì advice mới được áp dụng theo cấu hình. `new StockReservationService(...)` bỏ qua wiring/advice; self-invocation qua `this.otherTransactionalMethod()` thường bỏ qua proxy.
2. **Propagation:** `@Transactional(isolation = ...)` chỉ quyết định isolation khi Spring **bắt đầu một transaction mới**. Nếu method với propagation `REQUIRED` **tham gia transaction đang tồn tại**, nó thường dùng thuộc tính giao dịch hiện có; không mặc nhiên đổi isolation. Một số transaction manager có cơ chế kiểm tra mismatch khi bật validate-existing-transactions.
3. **Thread:** transaction do Spring quản lý thường ràng buộc với thread hiện tại. `@Async`, listener thread hoặc HTTP server thread khác có transaction context riêng, không tự “kế thừa” transaction của test caller.
4. **Persistence context:** trong JPA, một entity đã được quản lý có thể được trả lại từ **first-level cache** khi đọc lại. Nhìn thấy cùng giá trị qua `EntityManager.find(...)` **chưa đủ chứng minh** database ngăn non-repeatable read.

Để kiểm tra isolation thật, dùng **hai giao dịch độc lập** và oracle ở lớp DB (JDBC query trên connections khác nhau, hoặc làm mới/`clear` persistence context đúng cách). Đừng kết luận “PostgreSQL giữ snapshot” chỉ vì Hibernate trả về một object đã có trong cache.

### `readOnly` không phải isolation level

`@Transactional(readOnly = true)` thường là chỉ dẫn/hint tối ưu hoặc cách cấu hình cho tầng persistence; nó **không tự cam kết snapshot lặp lại** và không tương đương `Isolation.REPEATABLE_READ`. Tùy transaction manager, driver và DBMS, việc cấm ghi trong transaction read-only có mức thực thi khác nhau. Khi cần đảm bảo “đọc nhất quán nhiều statements”, phải chọn isolation và kịch bản đọc phù hợp.

### Test do Spring quản lý và test qua HTTP

```text
JUnit test thread
  |
  +-- @Transactional ở test method
      |
      +-- JDBC/repository cùng thread -> có thể ở test-managed transaction

TestRestTemplate -- HTTP --> server thread
                             |
                             +-- Controller/Service @Transactional
                                 -> transaction riêng
```

Với `@SpringBootTest(RANDOM_PORT)`, request đi qua server thực ở thread riêng, có thể **commit độc lập**. Rollback tự động của `@Transactional` trên **test method** không đảo ngược dữ liệu server đã commit. Dùng request ID/fixture riêng và cleanup rõ ràng; không cho rằng test method có annotation sẽ rollback mọi side effect qua HTTP.

## 12. Thiết kế test đồng thời thực sự: thứ tự sự kiện quan trọng hơn `sleep`

Với hai connections và hai lần đọc, có thể điều phối hoàn toàn bằng test thread như mục 8. Nhưng để thử hai request/service calls **đang chạy thực sự song song**, cần đưa hai workers vào lịch thực thi có thể kiểm soát.

Các primitive hữu ích của Java:

- `CountDownLatch`: một worker thông báo đã tới điểm đọc/ghi; worker khác có thể đợi đến điểm đó.
- `CyclicBarrier` hoặc `Phaser`: ép các workers tới điểm đồng bộ trước khi cùng tiếp tục.
- `ExecutorService` và `Future.get(timeout, unit)`: khởi chạy workers và **giới hạn thời gian chờ** để test không treo vô hạn.
- JDBC connection riêng hoặc service call HTTP riêng cho mỗi worker: không chia sẻ một `Connection` mutable qua threads.

### Lịch thử write skew được kiểm soát

Giả sử `withdrawOnCall(doctorId)` đọc `COUNT(*) WHERE on_call` rồi cập nhật row của bác sĩ được chỉ định. Để tạo lịch dễ quan sát, instrument test ở **điểm giữa bước đọc và bước ghi** hoặc viết hai JDBC transactions mà test tự điều phối:

```text
Given: A.on_call=true; B.on_call=true

Thread 1 / T1:
  BEGIN isolation REPEATABLE READ
  SELECT COUNT(*) on_call -> 2
  BARRIER: cả hai đã đọc
  UPDATE A.on_call=false
  COMMIT

Thread 2 / T2:
  BEGIN isolation REPEATABLE READ
  SELECT COUNT(*) on_call -> 2
  BARRIER: cả hai đã đọc
  UPDATE B.on_call=false
  COMMIT

Then: nếu cả hai commit, COUNT(*) on_call = 0 -> vi phạm bất biến
```

Khi chuyển thành `SERIALIZABLE`, lặp lại lịch và kỳ vọng **không có kết quả cả hai cùng commit dẫn đến 0 người trực**. Một transaction có thể bị rollback với SQLSTATE `40001`; test cần bắt và phân loại kết quả đó thay vì để exception gây hiểu nhầm “test concurrency bị lỗi”.

### Khung thực thi với giới hạn thời gian

```java
ExecutorService workers = Executors.newFixedThreadPool(2);
CyclicBarrier bothRead = new CyclicBarrier(2);

try {
    Future<AttemptResult> first = workers.submit(() ->
        attemptOffCall("A", bothRead));
    Future<AttemptResult> second = workers.submit(() ->
        attemptOffCall("B", bothRead));

    AttemptResult a = first.get(20, TimeUnit.SECONDS);
    AttemptResult b = second.get(20, TimeUnit.SECONDS);

    // Assert số transactions commit/serialization failure.
    // Query trạng thái cuối bằng một connection khác.
} finally {
    workers.shutdownNow();
}
```

**Đây là khung minh họa**, không phải đoạn code độc lập có thể chạy: `AttemptResult` và `attemptOffCall` cần được định nghĩa bằng đúng schema/JDBC/transaction của ứng dụng. Bên trong hai methods đó, `bothRead.await(timeout, unit)` phải được đặt **sau khi SELECT nhưng trước UPDATE**, có timeout hữu hạn; có cơ chế rollback trong `finally` khi lỗi. Đừng đặt barrier trong production service chỉ để test: có thể tạo một concurrency harness trên JDBC hoặc hook test-only có phạm vi, không ảnh hưởng code vận hành.

### Nguyên tắc chống flaky khi đồng bộ

| Nguy cơ | Thiết kế nên dùng |
|---|---|
| Dùng `Thread.sleep(100)` và mong T2 commit trước T1 | Signal/latch, barrier hoặc điều phối trực tiếp hai connections |
| Worker lỗi trước khi đạt barrier khiến worker khác treo | Barrier có timeout và hủy toàn bộ workers khi thất bại |
| Một JDBC connection bị hai threads cùng sử dụng | Cấp connection độc lập cho từng transaction |
| Pool Hikari chỉ có một connection | Cấu hình pool đủ connections cho lịch thử; nếu không, workers đợi nhau thay vì chạy đồng thời |
| Test khác cùng sửa bảng/row | Container/schema hoặc ID riêng; chỉ tạo giao thoa **có chủ đích trong cùng scenario** |
| Failure không được phân loại | Lưu SQLSTATE, câu lệnh và giai đoạn commit/rollback |
| Test thứ hai bị ảnh hưởng dữ liệu scenario trước | Fixture mới và cleanup chắc chắn, kể cả khi assertion thất bại |

**Điểm khác biệt giữa “test chạy song song” và “hai transaction đồng thời”:** một test method có thể tạo hai transactions song song ngay cả khi JUnit đang chạy tuần tự các methods. Ngược lại, bật JUnit parallelism không đảm bảo hai requests sẽ rơi đúng lịch xung đột mong muốn. Cần thiết kế lịch thử có **điểm giao tiếp được kiểm soát**.

## 13. Retry serialization failure và ranh giới tác dụng phụ

Khi PostgreSQL trả SQLSTATE `40001`, transaction hiện tại phải được hủy. Một strategy thông dụng là **retry toàn bộ công việc giao dịch** sau rollback với số lần hữu hạn và backoff nhỏ (thường có jitter), rồi báo lỗi rõ ràng nếu vẫn thất bại.

```text
for attempt in 1..MAX_ATTEMPTS:
    begin new transaction
    try:
        read current rows
        validate business invariant
        update rows + outbox
        commit
        return success
    catch SQLSTATE 40001:
        rollback
        if last attempt: fail
        else: wait bounded backoff, retry from first read
```

**Không chỉ retry câu lệnh cuối.** Giá trị lần đọc trước conflict có thể đã cũ; business decision phải được tính lại trong transaction mới.

### Tác dụng phụ ngoài database cần thiết kế riêng

Giả sử service gửi email hoặc publish Kafka **trước khi DB commit**, sau đó transaction nhận `40001`. Lần retry có thể gửi lại email/event một lần nữa dù lần DB đầu rollback. Do đó việc retry phải đi kèm:

- **Transactional outbox:** ghi trạng thái/order/outbox trong cùng DB transaction; publish độc lập sau commit.
- **Idempotency key/event ID:** consumer và adapter ngoài có khả năng xử lý redelivery theo hợp đồng.
- **Giới hạn retry và phân loại lỗi:** không coi mọi exception là serialization failure, không retry vô hạn.
- **Kết quả quan sát:** số order/outbox sau commit đúng; số tác dụng phụ logic không trùng ngay cả khi transport có at-least-once delivery.

Trên Spring, lỗi JDBC `40001` có thể được bọc bởi `DataAccessException`/exception của transaction manager. Khi test kiểm tra retry, cần xác định **SQLSTATE trong chuỗi nguyên nhân** hoặc loại exception tương ứng với stack ứng dụng, không phụ thuộc thông điệp lỗi chuỗi dễ thay đổi. Ngoài `40001`, PostgreSQL có SQLSTATE `40P01` cho deadlock; chính sách retry cần dựa trên loại lỗi và tính an toàn nghiệp vụ đã quyết định.

### `@Retryable` và `@Transactional` không thể phối ngẫu tùy tiện

Nếu dùng Spring Retry, vị trí advice và transaction boundary quan trọng: retry phải tạo được **transaction mới** cho mỗi attempt sau rollback. Một retry thực hiện **bên trong transaction đã hỏng** có thể chỉ lặp lại công việc trong trạng thái không còn hợp lệ. Hãy đặt ranh giới retry/transaction đúng theo kiến trúc ứng dụng và kiểm chứng bằng test ép conflict trên PostgreSQL thật.

## 14. Isolation và dữ liệu quan sát qua nhiều hệ thống

Một giao dịch PostgreSQL không cung cấp isolation tự động cho HTTP stub, Kafka broker hoặc một hệ thống ngoài. Ví dụ Orders API:

```mermaid
flowchart LR
    HTTP["POST /orders"] --> SERVICE["OrderService @Transactional"]
    SERVICE --> DB[("PostgreSQL orders")]
    SERVICE --> OUT[("PostgreSQL outbox")]
    OUT -.->|"sau commit"| PUB["Outbox publisher"]
    PUB --> K[("Kafka")]
    K --> CONSUMER["Consumer"]
```

Trong một test muốn chứng minh isolation và atomicity của **orders + outbox**, nên kiểm tra các row sau commit/rollback trên PostgreSQL Testcontainers. Trong một test khác muốn chứng minh event được publish và consumer đọc được, cần Kafka Testcontainers, schema/serializer và cơ chế chờ tác dụng phụ của consumer. Đọc order row ở `REPEATABLE READ` không làm Kafka message tự động tồn tại trong cùng snapshot đó.

### Read-after-write trên API có nhất thiết nhất quán?

Nếu ứng dụng dùng primary database cho writes nhưng đọc qua **read replica**, replica có thể trễ dù transaction trên primary đã commit. Đây là vấn đề **replication/consistency topology**, không chỉ là isolation level của một connection. Tương tự, một cache có thể trả kết quả cũ sau DB commit. Khi mục tiêu là kiểm thử API read-after-write end-to-end, cần xác định rõ đường đọc, cache invalidation và cam kết nhất quán của sản phẩm.

Không suy ra hệ thống phân tán “serializable” chỉ vì database chính dùng isolation `SERIALIZABLE`.

## 15. Thiết kế ma trận integration tests theo rủi ro isolation

Trước khi viết test, phát biểu **bất biến hoặc hành vi quan sát** mà doanh nghiệp thực sự cần. Không nhất thiết phải ép một DBMS biểu lộ mọi anomaly trong sách; với PostgreSQL, có những anomaly được ngăn bởi triển khai cụ thể ở isolation level đã chọn.

| Mục tiêu | Giao dịch và dữ liệu | Điều phối | Oracle |
|---|---|---|---|
| Dirty read bị ngăn | T2 update nhưng **chưa commit**; T1 đọc | Giữ T2 mở trong lúc T1 SELECT | T1 **không thấy** row bẩn ở PostgreSQL; kể cả yêu cầu `READ UNCOMMITTED` |
| Non-repeatable read ở RC | T1 đọc row, T2 sửa/commit, T1 đọc lại | Hai connections mở đồng thời | Giá trị có thể đổi từ 100 → 150 ở RC |
| Repeatable read giữ snapshot | Cùng lịch đọc/sửa/đọc | T1 đặt `REPEATABLE READ` trước query | Hai lần đọc bằng nhau, dù T2 đã commit |
| Phantom ở RC | T1 đếm theo predicate, T2 insert/commit | Lặp hai lần `COUNT(*) WHERE ...` | Tập row tăng theo snapshot mới |
| Không phantom trên PG RR | Cùng case phantom | T1 giữ snapshot `REPEATABLE READ` | Số lượng row không tăng trong T1 |
| Read skew | T1 đọc account A, T2 chuyển A→B/commit, T1 đọc B | Định thứ tự hai câu SELECT của T1 | RC có thể cho tổng không nhất quán; RR giữ snapshot |
| Lost update | Hai lần read–modify–write cùng row | Hai workers đọc trước khi ghi | Phát hiện/không mất update theo cơ chế atomic/locking |
| Write skew | Hai transactions đọc cùng predicate, sửa hai rows khác nhau | Barrier sau lần đọc | RR có thể vi phạm invariant; SERIALIZABLE phải ngăn trạng thái cuối sai |
| Retry serializable | Tạo conflict để một transaction nhận `40001` | Hai transactions đồng thời và retry một transaction mới | Bất biến giữ đúng, attempts có giới hạn |
| HTTP → DB isolation | Hai requests sử dụng service được quản lý bởi Spring | Hai clients/threads và fixture riêng | Response, DB commit và business invariant cùng đúng |

### Không biến một trường hợp “có thể xảy ra” thành assertion tuyệt đối

Ví dụ `READ COMMITTED` cho phép non-repeatable read, nhưng nếu `T2` chưa commit trước lần đọc thứ hai, `T1` vẫn có thể nhìn cùng giá trị. Không nên viết test có assertion “lần đọc thứ hai luôn khác” mà **không điều phối commit**.

Tương tự, nếu mục tiêu là kiểm chứng `SERIALIZABLE` ngăn write skew, điều kiện quan trọng không phải “transaction thứ nhất luôn fail”, mà là **không thể có cả hai transaction commit tạo ra trạng thái cuối vi phạm invariant**. PostgreSQL có thể chọn abort một trong hai; thứ tự và người thắng không nhất thiết cố định.

### Bài test âm cần kiểm tra không có side effect

Nếu reserve stock thất bại do conflict, ngoài HTTP status/exception hãy kiểm tra:

- Stock không âm và số lượng giảm đúng.
- Không có hai order thành công cho một đơn vị stock.
- Transaction thất bại không để lại row order/outbox commit dở.
- Nếu có retry, request ID/idempotency key không tạo đơn hoặc event lặp về mặt logic.

Một test chỉ assert “một request nhận exception” có thể bỏ sót DB cuối cùng đã bị sai.

## 16. Fixture, transaction và CI: giữ phép thử đồng thời đáng tin cậy

### Để fixture khởi tạo trước khi đo isolation

Fixture phải được commit trước khi transaction đọc đầu tiên bắt đầu, trừ khi **chính việc đọc dữ liệu chưa commit** là mục tiêu kịch bản. Với Testcontainers, dùng PostgreSQL image/version phù hợp hệ thống thực và migration/schema được kiểm soát. Một mock repository hay database in-memory khác engine sẽ không chứng minh MVCC/locking behavior của PostgreSQL.

Hãy dùng request ID hoặc account ID có hậu tố UUID cho **mỗi scenario**; nhưng trong cùng scenario, cả hai transactions phải cố ý truy cập **cùng row/predicate** khi kiểm tra conflict. Nếu mỗi worker dùng một account khác nhau trong test lost update, test sẽ không tạo ra conflict cần quan sát.

### Hạn chế false positive và false negative

| Rủi ro CI | Cách phòng tránh |
|---|---|
| Hai test isolation cùng dùng bảng/row chung | Mỗi scenario dùng ID riêng; destructive schema tests dùng container/schema riêng |
| Listener/publisher nền thay đổi dữ liệu đang đo | Giới hạn phụ thuộc theo mục tiêu; chỉ bật worker nền khi hành vi đó thuộc test |
| Fixture chưa commit | Tách setup khỏi transaction đang quan sát; xác nhận setup đã commit |
| Pool thiếu connection | Cấp đủ JDBC connections cho hai workers; kiểm tra pooling và timeout |
| Sleep timing phụ thuộc CPU CI | Dùng latch/barrier hoặc điều phối hai JDBC connections trực tiếp |
| Session Java/JPA cache che snapshot thật | Đọc bằng JDBC hoặc quản lý EntityManager để bảo đảm query tới DB |
| Test-managed transaction rollback nhầm phạm vi | Tránh `@Transactional` che toàn test concurrency; xác minh server transaction riêng |
| Transaction treo do lock/deadlock | Timeouts ở barrier, Future, DB statement/lock và cleanup trong `finally` |
| Retry loop làm xanh giả | Retry hữu hạn, ghi số attempts/SQLSTATE và assert trạng thái cuối |
| Test phụ thuộc isolation mặc định | Thiết lập isolation rõ và kiểm tra DB engine đang dùng |
| Container/context cache sai lifecycle | Giữ container và Spring context sống tương thích; không dùng endpoint DB đã stop |

**Đọc log khi thất bại:** ghi isolation level, transaction ID/correlation ID theo cơ chế thích hợp, thời điểm barrier, statement đang chờ, SQLSTATE và trạng thái cuối của row. Không log token/password. PostgreSQL error `40P01` có thể báo deadlock; `40001` báo serialization failure; chúng khác với lỗi assertion do application tự tính sai.

### Test parallelism và sở hữu tài nguyên

JUnit có thể chạy nhiều methods cùng lúc, nhưng điều đó không thay thế concurrency harness bên trong **một method**. Có thể cho toàn suite chạy song song nếu các scenarios dùng dữ liệu riêng. Nếu scenario cố ý thử contention trên cùng row, hãy tạo row riêng cho scenario đó và chỉ cho hai workers của scenario chia sẻ nó.

Không dùng `TRUNCATE` bảng đang được các tests khác sử dụng; với các case transaction/locking phức tạp, thường đơn giản hơn khi dùng database/container riêng theo class. Với test qua REST, rollback test thread không xóa dữ liệu do server thread commit.

## 17. Bài thực hành: phân tích lịch giao dịch và viết test

**Bối cảnh:** dịch vụ Inventory có PostgreSQL chứa `inventory(sku, stock, version)` và API `POST /reservations` nhận `requestId`, `sku`, `quantity`. Khi thành công, service giảm stock và tạo một row `reservations` cùng một row `outbox_events` trong transaction. Publisher sau đó gửi `ReservationCreated` lên Kafka.

### Bài 1 — Phân loại hiện tượng đọc

Cho lịch:

```text
Ban đầu: stock=5, committed.
T1: BEGIN; SELECT stock -> 5
T2: BEGIN; UPDATE inventory SET stock=4; COMMIT
T1: SELECT stock -> ?
T1: COMMIT
```

Hãy trả lời:

1. Giá trị ở dấu hỏi khi T1 ở `READ COMMITTED` và ở `REPEATABLE READ` của PostgreSQL là gì?
2. Lịch này là dirty read hay non-repeatable read? Vì sao?
3. Nếu T2 cập nhật nhưng **không commit** trước lần đọc thứ hai, PostgreSQL có cho T1 thấy 4 khi đặt `READ UNCOMMITTED` không?

**Đáp án định hướng:** với lịch có T2 commit, RC có thể thấy 4, RR thấy 5; đó là non-repeatable read ở RC chứ không phải dirty read. PostgreSQL không cho dirty read ngay cả khi yêu cầu `READ UNCOMMITTED`.

### Bài 2 — Predicate và phantom

Cho `orders(status='PENDING')` có 3 rows. T1 đếm, T2 insert row `PENDING` và commit, T1 đếm lại. Thiết kế test trên PostgreSQL thật sao cho:

- Hai `SELECT COUNT(*)` chạy trong **cùng transaction T1**.
- T2 dùng connection khác và **đã commit** trước lần đếm thứ hai.
- Mỗi scenario dùng `scenario_id` riêng để không đếm row của test khác.
- Assertion ở `READ COMMITTED` và `REPEATABLE READ` phản ánh đúng snapshot.

**Đáp án định hướng:** RC nhìn 3 rồi 4; PostgreSQL RR nhìn 3 rồi 3 nếu snapshot được xác lập trước T2 commit.

### Bài 3 — Đặt hàng đồng thời và bất biến stock

Ban đầu `stock = 1`. Hai request cùng muốn đặt một sản phẩm. Hãy so sánh:

1. Service đọc `stock`, tính `stock - 1` trong Java, ghi lại `UPDATE stock = ?` không kiểm soát version.
2. Service dùng SQL nguyên tử `UPDATE ... SET stock = stock - 1 WHERE stock >= 1 RETURNING stock`.
3. Service dùng optimistic locking `version` hoặc `SELECT ... FOR UPDATE` trong transaction.

Yêu cầu viết **hai requests song song** và assert **tối đa một reservation thành công**, stock cuối bằng 0, một order/outbox hợp lệ nếu chỉ có một sản phẩm. Thất bại phải không để side effect nửa chừng.

**Đáp án định hướng:** thiết kế 1 dễ có race/lost update nếu thiếu cơ chế khác; thiết kế 2 có điều kiện kiểm tra và giảm trong một thao tác atomic; thiết kế 3 yêu cầu xử lý conflict/locking đúng và có thể cần retry/response theo hợp đồng.

### Bài 4 — Write skew và `SERIALIZABLE`

Tạo bảng `doctors(id, on_call)` với hai bác sĩ cùng trực. Hai transactions đồng thời đọc “đang có 2 người trực” và tự gỡ mình khỏi lịch trực:

- Chạy theo `REPEATABLE READ`; thử tạo lịch cả hai đọc trước khi ghi. Hãy giải thích trạng thái 0 người trực có thể được commit như thế nào.
- Chạy lại theo `SERIALIZABLE`; chứng minh không tồn tại **hai commit cùng làm bất biến sai**. Bắt SQLSTATE `40001` khi PostgreSQL phát hiện conflict và đề xuất retry toàn transaction.
- Đánh giá vì sao chỉ đặt `@Transactional` với isolation mặc định không đủ.

**Đáp án định hướng:** snapshot ổn định không ngăn write skew trên hai rows; PostgreSQL SERIALIZABLE dùng SSI có thể abort một transaction để tránh kết quả không tương đương lịch tuần tự.

### Bài 5 — Phân tích ranh giới Spring và Kafka

Một integration test `@Transactional` gửi `POST /reservations` bằng `TestRestTemplate`, sau đó nhìn thấy reservation row vẫn tồn tại dù test kết thúc. Hãy giải thích vì sao rollback của test không dọn row; thiết kế lại cleanup và fixture. Trong test thứ hai, publisher gửi `ReservationCreated` lên Kafka; thiết kế assertion để chứng minh **consumer xử lý event** chứ không chỉ xác nhận outbox row tồn tại.

**Đáp án định hướng:** server HTTP chạy thread/transaction riêng; dùng request ID riêng hoặc DB riêng để cleanup. Kiểm thử consumer phải dùng broker, serialization và chờ side effect theo event ID.

## 18. Checklist review một integration test về isolation

- [ ] Đã phát biểu **business invariant** hoặc hiện tượng đọc cụ thể cần chứng minh.
- [ ] Đã phân biệt chuẩn SQL với semantics **PostgreSQL** đang chạy, đặc biệt `READ UNCOMMITTED` và `REPEATABLE READ`.
- [ ] Hai giao dịch dùng **hai connections/transaction contexts độc lập** thực sự.
- [ ] Isolation được thiết lập trước khi các hoạt động SQL tạo snapshot bắt đầu.
- [ ] Fixture đã được commit trước thử nghiệm, trừ scenario dirty read có chủ đích.
- [ ] Lịch đọc/ghi/commit được điều phối bằng thứ tự tường minh hoặc barrier có timeout.
- [ ] Không dựa vào `Thread.sleep` ngẫu nhiên để khẳng định đã tạo ra concurrency.
- [ ] Oracle quan sát **giá trị đọc và trạng thái cuối**; không chỉ kiểm tra annotation hoặc exception.
- [ ] Nếu dùng JPA, đã loại trừ ảnh hưởng của first-level cache khi cần quan sát DB snapshot.
- [ ] Có test business invariant cho `lost update`/`write skew` nếu các rủi ro đó thuộc phạm vi.
- [ ] Khi dùng `SERIALIZABLE`, xử lý `40001` bằng rollback và retry **toàn transaction**, có giới hạn.
- [ ] Không gửi tác dụng phụ ngoài DB nhiều lần trong các attempts mà thiếu outbox/idempotency.
- [ ] Spring proxy, propagation và thread boundary được tính đúng khi dùng `@Transactional`.
- [ ] Test qua HTTP không nhầm rollback của test thread với rollback server transaction.
- [ ] Testcontainers sử dụng DB đúng engine/schema, dữ liệu riêng và lifecycle phù hợp Spring context.
- [ ] Cleanup và timeout an toàn khi worker, SQL statement hoặc container thất bại.
- [ ] Kết quả PASS/FAIL không phụ thuộc thứ tự test khác và có đủ log SQLSTATE/correlation để chẩn đoán.

**Kết luận:** Isolation level quyết định cách các giao dịch đồng thời **quan sát và ảnh hưởng** tới trạng thái database, nhưng không có mức nào tự thay thế thiết kế bất biến nghiệp vụ. Với PostgreSQL, `READ COMMITTED` có thể nhìn snapshot khác nhau giữa hai statements, `REPEATABLE READ` giữ snapshot ổn định nhưng vẫn có write skew, còn `SERIALIZABLE` có thể từ chối transaction bằng serialization failure. Integration test tốt phải tạo ra **hai giao dịch thật, một lịch thực thi được kiểm soát và một oracle dựa trên dữ liệu đã commit**. Khi phối hợp đúng Spring transaction boundaries, Testcontainers, fixture và cleanup, những lỗi chỉ xuất hiện dưới concurrency có thể được phát hiện một cách đáng tin cậy trong CI.
