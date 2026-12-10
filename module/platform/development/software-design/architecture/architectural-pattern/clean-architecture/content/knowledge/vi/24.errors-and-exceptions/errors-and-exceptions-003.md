# Dịch lỗi hạ tầng thành ý nghĩa mà hợp đồng port đã cam kết

## 1. Vì sao adapter phải dịch lỗi?

Một use case cần đọc tài khoản theo mã. Application định nghĩa port `AccountReader`; adapter JDBC hiện thực port bằng SQL. Khi database mất kết nối, JDBC ném `SQLTransientConnectionException`. Nếu ngoại lệ này đi xuyên qua use case tới REST controller, application và giao diện đã vô tình phụ thuộc vào chi tiết của driver/database.

Vấn đề không chỉ là tên class. Một `SQLException` có thể biểu thị nhiều tình huống khác nhau:

- Không có bản ghi phù hợp.
- Không thể kết nối hoặc dịch vụ lưu trữ tạm thời không khả dụng.
- Câu lệnh SQL sai hoặc schema không tương thích.
- Dữ liệu lưu trữ không thể chuyển thành domain model hợp lệ.
- Transaction thất bại hoặc kết quả ghi chưa xác định.

Port cần cam kết **ý nghĩa mà caller có thể xử lý**, không phải loại exception mà một thư viện tình cờ ném ra. Adapter dịch lỗi hạ tầng sang những kết quả/lỗi thuộc hợp đồng của port; application quyết định ý nghĩa đối với use case; inbound adapter chuyển kết quả đó thành HTTP, GraphQL, CLI hoặc giao diện tương ứng.

Bài thuộc chương **Lỗi và ngoại lệ** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule, thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể xác định lỗi nào thuộc domain/application/hạ tầng, viết hợp đồng lỗi cho output port, dịch `SQLException` mà không rò rỉ vendor type, giữ nguyên nguyên nhân gốc, ánh xạ lỗi ra giao thức và kiểm thử từng ranh giới.

## 2. Phân biệt kết quả nghiệp vụ với lỗi kỹ thuật

Một hợp đồng tốt phân biệt rõ các tình huống mà caller cần xử lý khác nhau.

| Tình huống | Ý nghĩa trong hợp đồng | Ví dụ biểu diễn |
| --- | --- | --- |
| Đọc thành công | Có dữ liệu | `Optional.of(account)` |
| Không có bản ghi | Truy vấn hoàn tất, bản ghi không tồn tại | `Optional.empty()` |
| Hạ tầng tạm thời không sẵn sàng | Không thể hoàn thành thao tác lúc này | `AccountStoreUnavailable` |
| Lỗi lưu trữ khác | Thao tác thất bại, cần xử lý như lỗi hệ thống | `AccountReadFailure` |
| Dữ liệu lưu trữ không hợp lệ | Row không thể ánh xạ thành domain model | `AccountDataIntegrityFailure` |
| Vi phạm quy tắc nghiệp vụ | Dữ liệu có thật nhưng hành động không được phép | Lỗi domain/application riêng |

**Không biến lỗi database thành `Optional.empty()`.** Nếu kết nối hỏng, nói “không tìm thấy tài khoản” là sai sự thật và có thể khiến caller bỏ qua lỗi hoặc trả 404 không chính xác.

### 2.1. Lỗi thuộc tầng nào?

| Tầng | Chịu trách nhiệm | Ví dụ |
| --- | --- | --- |
| Domain | Bất biến và quy tắc nghiệp vụ | Số dư không được âm; trạng thái không cho phép chuyển |
| Application | Điều phối use case và định nghĩa port contract | Tài khoản không tồn tại; thao tác đọc không khả dụng theo hợp đồng |
| Outbound adapter | Dịch chi tiết driver/storage thành contract | `SQLException` → `AccountStoreUnavailable` |
| Inbound adapter | Dịch lỗi application sang giao thức | `AccountNotFound` → HTTP 404 |

Một lỗi có thể được chuyển đổi ở nhiều ranh giới, nhưng **mỗi lần chuyển phải thay đổi mức ý nghĩa**, không chỉ đổi tên class. Domain không nên biết SQLState; application không nên biết HTTP status; REST controller không nên phân tích mã lỗi của JDBC.

## 3. Định nghĩa hợp đồng lỗi tại output port

Ví dụ dùng Java 17, với domain model nhỏ:

```java
// example/domain/Account.java
package example.domain;

public record Account(String id, String ownerName) {
    public Account {
        if (id == null || id.isBlank()
                || ownerName == null || ownerName.isBlank()) {
            throw new IllegalArgumentException("Tài khoản không hợp lệ");
        }
    }
}
```

Application sở hữu port và các loại lỗi mà caller cần hiểu:

```java
// example/application/AccountReader.java
package example.application;

import example.domain.Account;
import java.util.Optional;

/**
 * Hợp đồng:
 * - Optional.empty(): truy vấn thành công nhưng không có tài khoản.
 * - AccountStoreUnavailable: storage tạm thời không thể phục vụ.
 * - AccountReadFailure: thao tác đọc thất bại vì lỗi kỹ thuật khác.
 * - AccountDataIntegrityFailure: dữ liệu đọc được không hợp lệ với domain.
 */
public interface AccountReader {
    Optional<Account> findById(String accountId);
}
```

```java
// example/application/AccountReadFailure.java
package example.application;

public class AccountReadFailure extends RuntimeException {
    public AccountReadFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/AccountStoreUnavailable.java
package example.application;

public final class AccountStoreUnavailable extends AccountReadFailure {
    public AccountStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/application/AccountDataIntegrityFailure.java
package example.application;

public final class AccountDataIntegrityFailure extends AccountReadFailure {
    public AccountDataIntegrityFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Các exception này nằm trong application vì chúng diễn đạt **hợp đồng mà use case cần từ storage**. Chúng không chứa `SQLException`, SQLState, tên driver hoặc class của ORM. `AccountReadFailure` là lỗi tổng quát; các subtype cho phép caller phân biệt trường hợp cần hành vi khác.

Nếu lỗi là một kết quả dự kiến và caller thường xuyên phải rẽ nhánh, có thể dùng kiểu kết quả tường minh như `sealed interface ReadResult` thay cho exception. Không cần tạo cả `Result` lẫn exception cho cùng một trường hợp nếu điều đó không làm hợp đồng rõ hơn. Trong ví dụ, `Optional` biểu diễn không tìm thấy, còn exception biểu diễn thao tác không thể hoàn tất.

## 4. JDBC adapter dịch lỗi theo hợp đồng

### 4.1. Bộ dịch lỗi SQL

Không nên để mỗi repository tự phân tích SQLState theo cách riêng. Đặt việc phân loại ở một thành phần thuộc adapter:

```java
// example/adapter/jdbc/SqlFailureTranslator.java
package example.adapter.jdbc;

import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import java.sql.SQLException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTransientException;

public final class SqlFailureTranslator {

    public AccountReadFailure translate(SQLException failure) {
        if (isTemporarilyUnavailable(failure)) {
            return new AccountStoreUnavailable(
                    "Kho tài khoản tạm thời không khả dụng", failure);
        }
        return new AccountReadFailure(
                "Không thể đọc dữ liệu tài khoản", failure);
    }

    private boolean isTemporarilyUnavailable(SQLException failure) {
        for (SQLException current = failure;
             current != null;
             current = current.getNextException()) {

            if (current instanceof SQLTransientException
                    || current instanceof SQLRecoverableException) {
                return true;
            }

            String state = current.getSQLState();
            if (state != null && state.startsWith("08")) {
                // SQLState class 08: connection exception.
                return true;
            }
        }
        return false;
    }
}
```

Đây là **quy tắc minh họa**, không phải bộ phân loại đúng cho mọi driver. `SQLTransientException` và `SQLRecoverableException` mang gợi ý từ JDBC; SQLState class `08` thường chỉ lỗi kết nối. Driver có thể cung cấp SQLState/vendor code khác nhau, và một lỗi kết nối không tự chứng minh request ghi trước đó chưa thành công. Với hệ thống cụ thể, hãy kiểm tra tài liệu driver và bổ sung classifier/test cho các mã thực tế.

Bộ dịch giữ nguyên `failure` làm cause. Nhờ đó, log/telemetry nội bộ vẫn có thể điều tra nguyên nhân gốc, trong khi caller chỉ phụ thuộc exception application.

### 4.2. Repository không để `SQLException` thoát khỏi adapter

```java
// example/adapter/jdbc/JdbcAccountReader.java
package example.adapter.jdbc;

import example.application.AccountDataIntegrityFailure;
import example.application.AccountReader;
import example.domain.Account;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;
import java.util.Objects;

public final class JdbcAccountReader implements AccountReader {
    private final DataSource dataSource;
    private final SqlFailureTranslator failures;

    public JdbcAccountReader(
            DataSource dataSource, SqlFailureTranslator failures) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
        this.failures = Objects.requireNonNull(failures, "failures");
    }

    @Override
    public Optional<Account> findById(String accountId) {
        String sql = """
                SELECT id, owner_name
                FROM accounts
                WHERE id = ?
                """;

        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, accountId);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(toDomain(rows));
            }
        } catch (SQLException ex) {
            throw failures.translate(ex);
        }
    }

    private Account toDomain(ResultSet row) throws SQLException {
        String id = row.getString("id");
        String ownerName = row.getString("owner_name");
        try {
            return new Account(id, ownerName);
        } catch (IllegalArgumentException ex) {
            throw new AccountDataIntegrityFailure(
                    "Dữ liệu tài khoản không phù hợp với domain", ex);
        }
    }
}
```

Adapter thực hiện ba việc rõ ràng:

1. `Optional.empty()` chỉ được trả khi câu truy vấn chạy thành công và không có row.
2. `SQLException` được chuyển qua `SqlFailureTranslator`; caller không thấy kiểu JDBC.
3. Row không thỏa bất biến domain được chuyển thành `AccountDataIntegrityFailure`, giữ nguyên cause.

`AccountDataIntegrityFailure` là runtime exception nên không bị khối `catch (SQLException)` chuyển nhầm thành lỗi kết nối. Câu SQL liệt kê cột tường minh; adapter không trả `ResultSet`, entity JPA hay kiểu driver qua port.

Trong ứng dụng thật, constructor nên kiểm tra dependency bằng `Objects.requireNonNull`; transaction, timeout, connection pool và logging được cấu hình ở adapter/composition root. Ví dụ lược bỏ phần cấu hình đó để tập trung vào error boundary.

## 5. Use case chuyển kết quả port thành ý nghĩa của hành động

Port báo “không có bản ghi” bằng `Optional.empty()`. Use case quyết định trong ngữ cảnh nghiệp vụ, điều đó có nghĩa gì:

```java
// example/application/AccountNotFound.java
package example.application;

public final class AccountNotFound extends RuntimeException {
    public AccountNotFound(String id) {
        super("Không tìm thấy tài khoản: " + id);
    }
}
```

```java
// example/application/GetAccountInputPort.java
package example.application;

public interface GetAccountInputPort {
    AccountDetails execute(String accountId);
}
```

```java
// example/application/AccountDetails.java
package example.application;

public record AccountDetails(String id, String ownerName) {}
```

```java
// example/application/GetAccountInteractor.java
package example.application;

import java.util.Objects;

public final class GetAccountInteractor implements GetAccountInputPort {
    private final AccountReader accounts;

    public GetAccountInteractor(AccountReader accounts) {
        this.accounts = Objects.requireNonNull(accounts);
    }

    @Override
    public AccountDetails execute(String accountId) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã tài khoản");
        }
        var account = accounts.findById(accountId)
                .orElseThrow(() -> new AccountNotFound(accountId));
        return new AccountDetails(account.id(), account.ownerName());
    }
}
```

Interactor không bắt `AccountStoreUnavailable` để giả vờ như tài khoản không tồn tại. Lỗi theo hợp đồng port được truyền lên tầng gọi; inbound adapter sẽ quyết định cách biểu diễn. Nếu một use case có thể khôi phục hoặc bổ sung ngữ cảnh, nó có thể bắt lỗi port cụ thể và chuyển thành lỗi use case riêng, nhưng chỉ khi ý nghĩa thực sự thay đổi.

## 6. Inbound adapter dịch lỗi application thành HTTP

REST controller không nên biết SQLState hoặc `SQLTransientConnectionException`. Nó xử lý lỗi mà application cam kết:

```java
// example/adapter/rest/AccountErrors.java
package example.adapter.rest;

import example.application.AccountNotFound;
import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class AccountErrors {

    @ExceptionHandler(AccountNotFound.class)
    public ResponseEntity<ProblemDetail> notFound() {
        return response(HttpStatus.NOT_FOUND,
                "Không tìm thấy tài khoản");
    }

    @ExceptionHandler(AccountStoreUnavailable.class)
    public ResponseEntity<ProblemDetail> unavailable() {
        return response(HttpStatus.SERVICE_UNAVAILABLE,
                "Dịch vụ tạm thời không khả dụng");
    }

    @ExceptionHandler(AccountReadFailure.class)
    public ResponseEntity<ProblemDetail> readFailure() {
        return response(HttpStatus.INTERNAL_SERVER_ERROR,
                "Không thể xử lý yêu cầu");
    }

    private ResponseEntity<ProblemDetail> response(
            HttpStatus status, String detail) {
        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        return ResponseEntity.status(status).body(body);
    }
}
```

Các handler cụ thể hơn được khai báo riêng vì `AccountStoreUnavailable` kế thừa `AccountReadFailure`. Spring chọn handler phù hợp nhất theo loại exception; không cần dựa vào thứ tự khai báo để phân biệt hai loại.

Mapping trên là lựa chọn của REST contract:

| Application error | HTTP trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| `AccountNotFound` | 404 | Tài nguyên không tồn tại |
| `AccountStoreUnavailable` | 503 | Hạ tầng tạm thời không thể phục vụ |
| `AccountReadFailure` khác | 500 | Lỗi hệ thống không dự kiến |

Không trả message/cause của `SQLException`, SQL statement, hostname, credentials hoặc stack trace cho client. Có thể log exception gốc ở server cùng correlation ID và metadata an toàn; tránh log trùng ở mọi tầng hoặc ghi dữ liệu nhạy cảm.

CLI có thể ánh xạ cùng `AccountNotFound` thành exit code 4 và `AccountStoreUnavailable` thành exit code temporary failure; GraphQL có thể dùng error extension như `ACCOUNT_STORE_UNAVAILABLE`. **Application không cần import `HttpStatus`, GraphQL error type hoặc `System.exit`.**

## 7. Kiểm thử: xác nhận cả ý nghĩa lẫn nguyên nhân

### 7.1. Test bộ dịch SQL

```java
// example/adapter/jdbc/SqlFailureTranslatorTest.java — JUnit 5
package example.adapter.jdbc;

import example.application.AccountReadFailure;
import example.application.AccountStoreUnavailable;
import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SqlFailureTranslatorTest {
    private final SqlFailureTranslator translator =
            new SqlFailureTranslator();

    @Test
    void mapsConnectionFailureToUnavailableAndPreservesCause() {
        var sql = new SQLTransientConnectionException(
                "connection pool exhausted", "08001");

        AccountReadFailure result = translator.translate(sql);

        assertInstanceOf(AccountStoreUnavailable.class, result);
        assertSame(sql, result.getCause());
    }

    @Test
    void mapsUnknownSqlFailureToGenericReadFailure() {
        var sql = new SQLException("driver error", "HY000");

        AccountReadFailure result = translator.translate(sql);

        assertEquals(AccountReadFailure.class, result.getClass());
        assertSame(sql, result.getCause());
    }

    @Test
    void inspectsChainedSqlExceptions() {
        var root = new SQLException("wrapper", "HY000");
        root.setNextException(
                new SQLException("connection lost", "08006"));

        AccountReadFailure result = translator.translate(root);

        assertInstanceOf(AccountStoreUnavailable.class, result);
        assertSame(root, result.getCause());
    }
}
```

Test chứng minh mapping theo quy tắc classifier và việc giữ cause. Nó không chứng minh SQLState của mọi driver production đã được phân loại đúng; cần bổ sung test theo driver thực tế.

### 7.2. Test JDBC adapter phân biệt “không có row” với “database lỗi”

```java
// example/adapter/jdbc/JdbcAccountReaderTest.java — JUnit 5 + Mockito
package example.adapter.jdbc;

import example.application.AccountDataIntegrityFailure;
import example.application.AccountStoreUnavailable;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLTransientConnectionException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class JdbcAccountReaderTest {
    @Test
    void returnsEmptyOnlyWhenQuerySucceedsWithoutRows() throws Exception {
        DataSource source = mock(DataSource.class);
        Connection connection = mock(Connection.class);
        PreparedStatement statement = mock(PreparedStatement.class);
        ResultSet rows = mock(ResultSet.class);
        when(source.getConnection()).thenReturn(connection);
        when(connection.prepareStatement(anyString())).thenReturn(statement);
        when(statement.executeQuery()).thenReturn(rows);
        when(rows.next()).thenReturn(false);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        assertTrue(reader.findById("A-1").isEmpty());
        verify(statement).setString(1, "A-1");
    }

    @Test
    void translatesConnectionFailureInsteadOfReturningEmpty()
            throws Exception {
        DataSource source = mock(DataSource.class);
        var sql = new SQLTransientConnectionException(
                "database unavailable", "08001");
        when(source.getConnection()).thenThrow(sql);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        var failure = assertThrows(
                AccountStoreUnavailable.class,
                () -> reader.findById("A-1"));
        assertSame(sql, failure.getCause());
    }

    @Test
    void rejectsInvalidStoredRowAsIntegrityFailure() throws Exception {
        DataSource source = mock(DataSource.class);
        Connection connection = mock(Connection.class);
        PreparedStatement statement = mock(PreparedStatement.class);
        ResultSet rows = mock(ResultSet.class);
        when(source.getConnection()).thenReturn(connection);
        when(connection.prepareStatement(anyString())).thenReturn(statement);
        when(statement.executeQuery()).thenReturn(rows);
        when(rows.next()).thenReturn(true);
        when(rows.getString("id")).thenReturn("A-1");
        when(rows.getString("owner_name")).thenReturn(null);

        var reader = new JdbcAccountReader(
                source, new SqlFailureTranslator());

        var failure = assertThrows(AccountDataIntegrityFailure.class,
                () -> reader.findById("A-1"));
        assertInstanceOf(IllegalArgumentException.class, failure.getCause());
    }
}
```

Mockito mock mặc định không làm gì khi `close()` được gọi, nên tương thích với try-with-resources trong test này. Ba test lần lượt xác nhận: truy vấn thành công không có row; lỗi lấy connection thành exception theo port contract; row không thể tạo domain object trở thành lỗi integrity. Cần JUnit 5 và Mockito trong test classpath.

### 7.3. Test use case không nuốt lỗi từ port

```java
// example/application/GetAccountInteractorTest.java — JUnit 5
package example.application;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetAccountInteractorTest {
    @Test
    void translatesSuccessfulAbsenceIntoUseCaseNotFound() {
        AccountReader reader = id -> Optional.empty();
        var useCase = new GetAccountInteractor(reader);

        assertThrows(AccountNotFound.class,
                () -> useCase.execute("A-404"));
    }

    @Test
    void preservesPortUnavailableMeaning() {
        var unavailable = new AccountStoreUnavailable(
                "temporarily unavailable",
                new RuntimeException("test cause"));
        AccountReader reader = id -> {
            throw unavailable;
        };
        var useCase = new GetAccountInteractor(reader);

        assertSame(unavailable,
                assertThrows(AccountStoreUnavailable.class,
                        () -> useCase.execute("A-1")));
    }
}
```

Test quan trọng ở đây là use case không biến lỗi hạ tầng thành “không tìm thấy”. Unit test không cần khởi động JDBC, Spring hay database.

## 8. Retry, transaction và lỗi có kết quả chưa xác định

Phân loại “tạm thời” không đồng nghĩa mọi thao tác đều được tự động retry.

- **Query đọc:** thường có thể retry có giới hạn khi classifier xác định lỗi tạm thời và timeout phù hợp.
- **Command ghi:** nếu client mất kết nối sau khi gửi lệnh, database có thể đã commit dù caller chưa nhận được phản hồi. Retry mù có thể tạo giao dịch trùng.
- **Transaction:** lỗi có thể xuất hiện lúc commit/rollback, ngoài thân method repository. Nếu transaction do framework proxy quản lý, catch bên trong method chưa chắc thấy lỗi commit.
- **Optimistic locking/conflict:** không nên map thành “storage unavailable”; đây có thể là kết quả cạnh tranh cần use case yêu cầu người dùng tải lại hoặc thử lại theo chính sách.

Nếu cần retry, đặt chính sách tại nơi biết **operation có an toàn khi lặp lại hay không**: adapter/client policy có thể retry một query idempotent; application command có thể yêu cầu idempotency key; transaction boundary có thể retry toàn bộ transaction khi bảo đảm không phát sinh side effect ngoài transaction. Không retry mọi `RuntimeException`.

### 8.1. Giữ nguyên nguyên nhân và tránh rò rỉ thông tin

Khi dịch lỗi:

- Giữ exception gốc làm `cause`.
- Dùng message nội bộ ngắn, có ý nghĩa; không nối trực tiếp SQL/credentials vào message trả client.
- Log ở một boundary có correlation ID và context an toàn.
- Không log cùng một lỗi ở adapter, use case và controller nếu chỉ tạo ba bản ghi giống nhau.
- Không bắt `Throwable`, không nuốt lỗi rồi trả kết quả mặc định.

Lỗi domain có thể được trình bày cho người dùng nếu đó là thông điệp nghiệp vụ đã được thiết kế; lỗi kỹ thuật nên được ẩn sau error code/thông báo an toàn.

### 8.2. Khi dùng Spring exception translation

Spring có cơ chế dịch một số exception persistence sang hệ exception của Spring, ví dụ `DataAccessException`. Có thể dùng nó **bên trong adapter**. Nếu application port không cam kết Spring types, adapter vẫn cần chuyển `DataAccessException` thành lỗi application-owned trước khi vượt qua boundary. Không dịch hai lần hoặc làm mất cause.

## 9. Những lỗi thiết kế thường gặp

| Cách làm sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Trả `Optional.empty()` khi bắt mọi `SQLException` | Database hỏng bị hiểu thành không tìm thấy | Chỉ trả empty sau truy vấn thành công không có row |
| Ném thẳng `SQLException` qua port | Application phụ thuộc JDBC | Dùng lỗi thuộc application contract |
| Map mọi lỗi thành `AccountStoreUnavailable` | Che lỗi SQL/schema/data thành lỗi tạm thời | Phân loại theo ý nghĩa, loại không rõ thành lỗi đọc tổng quát |
| Bỏ cause khi wrap | Mất thông tin điều tra | Truyền exception gốc vào constructor |
| Trả `ex.getMessage()` ra HTTP | Có thể lộ SQL, hostname hoặc dữ liệu nhạy cảm | Trả thông điệp/code công khai đã kiểm soát |
| Retry mọi exception | Ghi trùng hoặc làm tải hệ thống tăng | Chỉ retry lỗi phù hợp, có giới hạn và semantics idempotent |
| Application phân tích SQLState | Hạ tầng rò rỉ vào lõi | Phân loại ở adapter |
| Controller biết exception của JDBC | Inbound adapter phụ thuộc outbound adapter | Controller chỉ map lỗi application |

## 10. Checklist thiết kế port error contract

Trước khi hoàn tất adapter, hãy kiểm tra:

1. Port có mô tả rõ “không tìm thấy” khác “không thể truy cập” không?
2. Kiểu trả về và exception có diễn đạt đúng các kết quả caller cần phân biệt không?
3. Exception thuộc application contract hay là type của driver/framework?
4. Adapter có dịch lỗi kỹ thuật tại đúng boundary và giữ cause không?
5. Dữ liệu lưu trữ không hợp lệ có được phân biệt với lỗi kết nối không?
6. Use case có giữ ý nghĩa lỗi port hay chuyển nó thành lỗi use case khi cần?
7. Inbound adapter có map lỗi sang HTTP/GraphQL/CLI mà không lộ chi tiết nội bộ không?
8. Retry có an toàn cho thao tác, transaction và side effect không?
9. Test có chứng minh truy vấn không có row khác lỗi kết nối, và cause được giữ lại không?
10. SQLState/vendor code có được xác minh trên driver thực tế không?

## 11. Bài tập tự đánh giá

**Bài tập A — Phân biệt không tìm thấy và mất kết nối.** `AccountReader.findById()` trả `Optional<Account>`. Hãy viết hợp đồng cho `Optional.empty()` và lỗi storage unavailable. Vì sao không thể dùng empty cho cả hai?

*Gợi ý:* Empty chỉ khi query hoàn tất và không có row; mất kết nối là thao tác chưa thể xác định kết quả.

**Bài tập B — Dịch exception.** JDBC driver ném `SQLTransientConnectionException` với SQLState `08001`; hãy xác định adapter nên ném lỗi nào, cause là gì và REST nên phản hồi thế nào.

*Gợi ý:* Adapter ném `AccountStoreUnavailable` giữ cause; REST có thể trả 503 với message công khai an toàn.

**Bài tập C — Lỗi dữ liệu lưu trữ.** Một row có `owner_name = NULL`, nhưng domain yêu cầu tên hợp lệ. Đây có phải lỗi “không tìm thấy” không?

*Gợi ý:* Không. Đây là dữ liệu không thể ánh xạ thành domain hợp lệ; adapter có thể ném `AccountDataIntegrityFailure` và giữ cause validation.

**Bài tập D — Retry sau timeout ghi.** Client không nhận phản hồi sau lệnh tạo thanh toán. Hãy giải thích vì sao retry có thể tạo thanh toán trùng và nêu điều kiện để retry an toàn.

*Gợi ý:* Kết quả commit có thể chưa biết; cần idempotency key, unique constraint hoặc cơ chế xác nhận trạng thái trước khi thử lại.

## 12. Ghi nhớ

**Port cam kết ý nghĩa; adapter dịch chi tiết hạ tầng sang ý nghĩa đó.** `Optional.empty()` chỉ nên biểu thị truy vấn thành công nhưng không có dữ liệu. Lỗi kết nối, lỗi đọc và dữ liệu lưu trữ không hợp lệ cần được biểu diễn riêng theo điều caller phải làm.

Đặt exception contract ở application, dịch `SQLException` trong persistence adapter, giữ cause để điều tra và để inbound adapter quyết định cách trả lỗi theo giao thức. Không để SQLState, ORM exception hoặc HTTP status xuyên qua các tầng. Retry chỉ được áp dụng khi biết lỗi có thể phục hồi và thao tác an toàn khi lặp lại.
