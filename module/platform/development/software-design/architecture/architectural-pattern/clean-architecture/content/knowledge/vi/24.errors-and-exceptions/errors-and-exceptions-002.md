# Thiết kế kết quả có kiểu, mã lỗi ổn định hoặc exception theo từng nhu cầu

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt kết quả nghiệp vụ dự kiến với lỗi kỹ thuật hoặc lỗi lập trình.
- Chọn Result/sealed type hoặc exception dựa trên ý nghĩa và luồng điều khiển.
- Thiết kế mã lỗi ổn định, độc lập HTTP, database và framework.
- Chuyển lỗi ở adapter thành hợp đồng application mà không làm lộ chi tiết hạ tầng.
- Kiểm tra hành vi lỗi, transaction rollback và thông tin lỗi an toàn.

## 1. Phân loại trước khi chọn cách biểu diễn

Không nên dùng một kiểu xử lý cho mọi tình huống. Hãy phân loại theo **ý nghĩa đối với use case**:

| Loại | Ví dụ | Cách biểu diễn thường phù hợp |
| --- | --- | --- |
| Input không hợp lệ | Số tiền âm, ID rỗng | Validation result hoặc lỗi input có cấu trúc |
| Từ chối nghiệp vụ dự kiến | Không đủ số dư, tài khoản bị khóa | Kiểu kết quả có nhánh rõ ràng |
| Không tìm thấy tài nguyên | Không có tài khoản tương ứng | Kết quả NotFound nếu đây là outcome của use case |
| Xung đột trạng thái | Version đã đổi, lệnh không còn hợp lệ | Kết quả conflict hoặc lỗi application được phân loại |
| Sự cố hạ tầng | Database timeout, object storage unavailable | Exception kỹ thuật đã được adapter chuẩn hóa |
| Lỗi lập trình | Null ngoài dự kiến, vi phạm assumption nội bộ | Exception để phát hiện và xử lý ở biên hệ thống |

**Quy tắc thực dụng:** nếu caller cần rẽ nhánh bình thường theo outcome, hãy biểu diễn outcome đó bằng kiểu dữ liệu. Nếu thao tác không thể hoàn tất vì sự cố ngoài hợp đồng bình thường, exception thường phù hợp hơn. Không biến timeout thành INSUFFICIENT_FUNDS, và cũng không ném exception chỉ để biểu diễn một quyết định nghiệp vụ mà caller cần xử lý thường xuyên.

## 2. Kết quả có kiểu cho outcome nghiệp vụ

Ví dụ use case chuyển tiền. Giả định chính sách: hai tài khoản dùng cùng một currency; số tiền phải dương; cả hai tài khoản phải tồn tại và hoạt động; số dư đủ; cập nhật phải dùng version để ngăn ghi đè đồng thời.

Với Java 17, sealed interface làm rõ tập outcome hợp lệ:

~~~java
// application/TransferResult.java
package example.application;

public sealed interface TransferResult
    permits TransferResult.Completed,
            TransferResult.AccountNotFound,
            TransferResult.AccountBlocked,
            TransferResult.InsufficientFunds,
            TransferResult.Conflict,
            TransferResult.InvalidAmount {

    record Completed() implements TransferResult {}
    record AccountNotFound() implements TransferResult {}
    record AccountBlocked() implements TransferResult {}
    record InsufficientFunds(long available, long requested)
        implements TransferResult {}
    record Conflict() implements TransferResult {}
    record InvalidAmount() implements TransferResult {}
}
~~~

Caller xử lý các nhánh được khai báo; compiler có thể hỗ trợ kiểm tra switch exhaustiveness. Các kiểu kết quả thuộc application, không chứa ResponseEntity, HttpStatus, SQLException hay exception của ORM.

### Domain bảo vệ invariant

~~~java
// domain/Account.java
package example.domain;

public final class Account {
    private final String id;
    private long balance;
    private final boolean blocked;

    public Account(String id, long balance, boolean blocked) {
        if (id == null || id.isBlank() || balance < 0) {
            throw new IllegalArgumentException("INVALID_ACCOUNT");
        }
        this.id = id;
        this.balance = balance;
        this.blocked = blocked;
    }

    public boolean blocked() { return blocked; }
    public long balance() { return balance; }
    public String id() { return id; }

    public void debit(long amount) {
        if (amount <= 0) throw new IllegalArgumentException("INVALID_AMOUNT");
        if (blocked) throw new IllegalStateException("ACCOUNT_BLOCKED");
        if (balance < amount) throw new InsufficientBalance();
        balance = Math.subtractExact(balance, amount);
    }

    public void credit(long amount) {
        if (amount <= 0) throw new IllegalArgumentException("INVALID_AMOUNT");
        if (blocked) throw new IllegalStateException("ACCOUNT_BLOCKED");
        balance = Math.addExact(balance, amount);
    }
}
~~~

~~~java
// domain/InsufficientBalance.java
package example.domain;

public final class InsufficientBalance extends RuntimeException {
    public InsufficientBalance() {
        super("INSUFFICIENT_BALANCE");
    }
}
~~~

Hành vi debit ném InsufficientBalance vì đây là cách bảo vệ invariant khi một caller yêu cầu trừ quá số dư. Nếu use case xem thiếu số dư là outcome dự kiến, nó có thể kiểm tra trước và trả TransferResult.InsufficientFunds. Một lựa chọn khác là để debit trả DomainResult<Debited, InsufficientFunds>. Cả hai cách đều hợp lệ nếu semantics nhất quán.

Không nên vừa trả Result vừa ném cùng một loại lỗi cho cùng một điều kiện mà không có lý do. Điều đó làm hợp đồng khó đoán.

## 3. Use case trả kết quả có nghĩa

~~~java
// application/AccountRepository.java
package example.application;

import example.domain.Account;
import java.util.Optional;

public interface AccountRepository {
    Optional<LoadedAccount> findById(String id);
    // Phải cập nhật cả hai số dư nguyên tử; nếu một version không khớp,
    // adapter rollback mọi cập nhật trong thao tác và trả false.
    boolean saveBalances(
        Account source, Account destination,
        long sourceVersion, long destinationVersion
    );
}
~~~

~~~java
// application/LoadedAccount.java
package example.application;

import example.domain.Account;

public record LoadedAccount(Account account, long version) {}
~~~

~~~java
// application/TransferMoney.java
package example.application;

import example.domain.Account;

public final class TransferMoney {
    private final AccountRepository accounts;

    public TransferMoney(AccountRepository accounts) {
        this.accounts = java.util.Objects.requireNonNull(accounts);
    }

    public TransferResult execute(
        String sourceId, String destinationId, long amount
    ) {
        if (amount <= 0 || sourceId == null || destinationId == null
            || sourceId.isBlank() || destinationId.isBlank()
            || sourceId.equals(destinationId)) {
            return new TransferResult.InvalidAmount();
        }
        var source = accounts.findById(sourceId);
        var destination = accounts.findById(destinationId);
        if (source.isEmpty() || destination.isEmpty()) {
            return new TransferResult.AccountNotFound();
        }

        var from = source.orElseThrow();
        var to = destination.orElseThrow();
        Account debitAccount = from.account();
        Account creditAccount = to.account();
        if (debitAccount.blocked() || creditAccount.blocked()) {
            return new TransferResult.AccountBlocked();
        }
        if (debitAccount.balance() < amount) {
            return new TransferResult.InsufficientFunds(
                debitAccount.balance(), amount
            );
        }
        if (creditAccount.balance() > Long.MAX_VALUE - amount) {
            return new TransferResult.InvalidAmount();
        }

        // Domain method vẫn bảo vệ invariant nếu được gọi từ nơi khác.
        debitAccount.debit(amount);
        creditAccount.credit(amount);
        boolean saved = accounts.saveBalances(
            debitAccount, creditAccount,
            from.version(), to.version()
        );
        return saved
            ? new TransferResult.Completed()
            : new TransferResult.Conflict();
    }
}
~~~

Ví dụ tập trung vào cách biểu diễn outcome, chưa phải mô hình chuyển tiền sản xuất: cần bổ sung currency, hành vi credit, overflow, ID giao dịch thực và idempotency. Port phải lưu hai số dư cùng transaction và kiểm soát version; kiểm tra snapshot trong use case **không loại bỏ race condition**.

Điểm chính: NotFound, Blocked, InsufficientFunds và Conflict là các nhánh caller có thể xử lý có chủ đích. Database timeout hoặc lỗi kết nối **không** nên bị chuyển thành Conflict hay NotFound.

## 4. Mã lỗi ổn định, độc lập HTTP

Mã lỗi là một phần hợp đồng giữa các thành phần. Nên chọn tên có nghĩa nghiệp vụ và giữ ổn định qua thay đổi giao diện:

| Mã application | Ý nghĩa | HTTP minh họa |
| --- | --- | --- |
| ACCOUNT_NOT_FOUND | Không tìm thấy tài khoản trong phạm vi use case | 404 |
| ACCOUNT_BLOCKED | Tài khoản không được phép chuyển tiền | 409 hoặc 422 theo API policy |
| INSUFFICIENT_FUNDS | Số dư không đủ | 409 hoặc 422 theo API policy |
| TRANSFER_CONFLICT | Version/trạng thái thay đổi đồng thời | 409 |
| INVALID_AMOUNT | Amount không hợp lệ | 400 hoặc 422 |
| DEPENDENCY_UNAVAILABLE | Hạ tầng phụ thuộc tạm thời không sẵn sàng | 503 |
| INTERNAL_ERROR | Lỗi không dự kiến | 500 |

HTTP status là **quyết định của presenter/HTTP adapter**. Một CLI có thể hiển thị thông báo; một message consumer có thể retry theo loại lỗi; cùng một outcome application không cần đổi mã chỉ vì kênh giao tiếp khác.

Tránh mã quá chung như ERROR_1 hoặc mã gắn với chi tiết triển khai như HIBERNATE_STALE_OBJECT. Nếu một mã public đã được client tích hợp, đổi tên hoặc tái sử dụng nó cho nghĩa khác có thể phá tương thích.

Presenter ánh xạ outcome sang mã công khai, không yêu cầu use case biết HTTP:

~~~java
// adapter/http/TransferErrorPresenter.java
package example.adapter.http;

import example.application.TransferResult;

public final class TransferErrorPresenter {
    public ApiError toError(TransferResult result) {
        if (result instanceof TransferResult.AccountNotFound) {
            return new ApiError("ACCOUNT_NOT_FOUND", "Không tìm thấy tài khoản");
        }
        if (result instanceof TransferResult.AccountBlocked) {
            return new ApiError("ACCOUNT_BLOCKED", "Tài khoản đang bị khóa");
        }
        if (result instanceof TransferResult.InsufficientFunds) {
            return new ApiError("INSUFFICIENT_FUNDS", "Số dư không đủ");
        }
        if (result instanceof TransferResult.Conflict) {
            return new ApiError("TRANSFER_CONFLICT", "Dữ liệu đã thay đổi");
        }
        if (result instanceof TransferResult.InvalidAmount) {
            return new ApiError("INVALID_AMOUNT", "Số tiền không hợp lệ");
        }
        throw new IllegalArgumentException("RESULT_IS_NOT_AN_ERROR");
    }

    public record ApiError(String code, String message) {}
}
~~~

Các mã trong presenter là ví dụ về hợp đồng API; khi công bố cho client, cần versioning và quy trình deprecation. Không trả exception class name, SQL message hoặc stack trace làm error code.

## 5. Exception kỹ thuật và chuyển đổi tại adapter

Port có thể phát sinh lỗi hạ tầng. Adapter nên chuẩn hóa exception thư viện thành một tập lỗi kỹ thuật mà application boundary có thể nhận diện, nhưng **không che mất nguyên nhân gốc trong log nội bộ**.

~~~java
// application/DependencyUnavailable.java
package example.application;

public final class DependencyUnavailable extends RuntimeException {
    public DependencyUnavailable(String dependency, Throwable cause) {
        super("DEPENDENCY_UNAVAILABLE: " + dependency, cause);
    }
}
~~~

~~~java
// adapter/persistence/JdbcAccountRepository.java
package example.adapter.persistence;

import example.application.DependencyUnavailable;
import org.springframework.dao.TransientDataAccessException;

public final class JdbcAccountRepository {
    public void updateBalances(/* values */) {
        try {
            // JDBC update...
        } catch (TransientDataAccessException ex) {
            throw new DependencyUnavailable("account-store", ex);
        }
    }
}
~~~

Adapter chỉ nên phân loại exception theo **ngữ nghĩa đã xác minh**. Không bắt mọi RuntimeException rồi gắn DEPENDENCY_UNAVAILABLE: lỗi lập trình, dữ liệu sai hoặc constraint violation có thể cần xử lý khác. Lỗi unique constraint có thể là conflict nếu nó tương ứng một invariant/điều kiện cạnh tranh đã định nghĩa; không phải mọi lỗi SQL đều là business rejection.

### Exception mapping ở HTTP adapter

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(DependencyUnavailable.class)
    ResponseEntity<ApiError> dependencyUnavailable(
            DependencyUnavailable ex
    ) {
        return ResponseEntity.status(503).body(
            new ApiError("DEPENDENCY_UNAVAILABLE",
                         "Dịch vụ tạm thời không sẵn sàng")
        );
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(Exception ex) {
        // Log ex với correlation ID ở server; không trả message/stack.
        return ResponseEntity.status(500).body(
            new ApiError("INTERNAL_ERROR",
                         "Đã xảy ra lỗi không mong đợi")
        );
    }
}

public record ApiError(String code, String message) {}
~~~

Đây là adapter code: RestControllerAdvice, ResponseEntity và HTTP 503 không được import vào use case. Trong hệ thống thật, log exception đầy đủ ở server với correlation/trace ID, lọc secret và dữ liệu cá nhân; response chỉ trả mã/thông điệp công khai đã kiểm soát.

## 6. Transaction: Result bình thường có thể khiến transaction commit

Đây là khác biệt quan trọng khi chọn Result hoặc exception:

- Framework transaction thường **commit khi method kết thúc bình thường**.
- Exception có thể kích hoạt rollback theo cấu hình transaction manager. Chẳng hạn Spring mặc định rollback với unchecked exception và Error; checked exception thường cần rollback rule rõ ràng.
- Nếu use case ghi một phần dữ liệu rồi trả Result.Failed như một giá trị bình thường, transaction có thể commit phần đã ghi.

Vì vậy:

1. Kiểm tra điều kiện nghiệp vụ trước khi ghi khi có thể.
2. Với nhiều ghi cần nguyên tử, đặt transaction boundary bao quanh toàn bộ use case ở adapter/decorator.
3. Nếu kết quả thất bại xuất hiện sau một ghi và phải rollback, thiết kế transaction policy rõ ràng: ném exception phù hợp, đánh dấu rollback-only ở boundary hoặc dùng transaction API tại adapter.
4. Không bắt exception rồi tiếp tục trả Success; không coi flush là commit.
5. Khi gọi dịch vụ ngoài database, dùng outbox/saga/idempotency phù hợp; transaction DB không rollback được email hoặc thanh toán đã hoàn tất ở hệ thống khác.

Không nên đổi mọi lỗi nghiệp vụ thành exception chỉ để Spring rollback. Hãy chọn kiểu kết quả theo semantics; sau đó bảo đảm transaction thực hiện đúng hậu điều kiện.

## 7. Kiểm thử đúng hợp đồng lỗi

### Unit test outcome use case

~~~java
// Test fixture: fake thực thi contract của application port.
class TransferMoneyTest {
static final class FakeAccountRepository implements AccountRepository {
    private final java.util.Map<String, LoadedAccount> data =
        new java.util.HashMap<>();
    private int saves;

    FakeAccountRepository(Account... accounts) {
        for (Account account : accounts) {
            data.put(account.id(), new LoadedAccount(
                new Account(account.id(), account.balance(), account.blocked()),
                1L));
        }
    }

    @Override
    public java.util.Optional<LoadedAccount> findById(String id) {
        LoadedAccount stored = data.get(id);
        if (stored == null) return java.util.Optional.empty();
        Account snapshot = stored.account();
        return java.util.Optional.of(new LoadedAccount(
            new Account(snapshot.id(), snapshot.balance(), snapshot.blocked()),
            stored.version()));
    }

    @Override
    public boolean saveBalances(
            Account source, Account destination,
            long sourceVersion, long destinationVersion
    ) {
        saves++;
        LoadedAccount oldSource = data.get(source.id());
        LoadedAccount oldDestination = data.get(destination.id());
        if (oldSource.version() != sourceVersion
            || oldDestination.version() != destinationVersion) {
            return false;
        }
        data.put(source.id(), new LoadedAccount(
            new Account(source.id(), source.balance(), source.blocked()),
            sourceVersion + 1));
        data.put(destination.id(),
            new LoadedAccount(
                new Account(destination.id(), destination.balance(),
                            destination.blocked()),
                destinationVersion + 1));
        return true;
    }

    int saveCount() { return saves; }
}

private static Account account(String id, long balance, boolean blocked) {
    return new Account(id, balance, blocked);
}

@Test
void insufficientFundsReturnsTypedOutcomeWithoutSaving() {
    var repository = new FakeAccountRepository(
        account("a-1", 500, false),
        account("a-2", 100, false)
    );
    var result = new TransferMoney(repository)
        .execute("a-1", "a-2", 800);

    assertInstanceOf(TransferResult.InsufficientFunds.class, result);
    assertEquals(0, repository.saveCount());
}

@Test
void successfulTransferUpdatesBothSnapshots() {
    var repository = new FakeAccountRepository(
        account("a-1", 500, false),
        account("a-2", 100, false)
    );
    var result = new TransferMoney(repository)
        .execute("a-1", "a-2", 200);

    assertInstanceOf(TransferResult.Completed.class, result);
    assertEquals(300,
        repository.findById("a-1").orElseThrow().account().balance());
    assertEquals(300,
        repository.findById("a-2").orElseThrow().account().balance());
}
}
~~~

Test chứng minh outcome và không ghi dữ liệu khi số dư không đủ. FakeAccountRepository là test double của port; không cần Spring hoặc database. Fake phải đếm số lần ghi và giữ snapshot tài khoản, không cần mô phỏng SQL.

### Kiểm thử exception kỹ thuật

~~~java
// Method trong một lớp test riêng.
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TransferMoneyFailureTest {
@Test
void storageFailureIsNotReportedAsBusinessRejection() {
    AccountRepository failing = new AccountRepository() {
        public Optional<LoadedAccount> findById(String id) {
            throw new DependencyUnavailable(
                "account-store", new RuntimeException("connection reset")
            );
        }
        public boolean saveBalances(
            Account a, Account b, long av, long bv
        ) {
            throw new AssertionError("must not save");
        }
    };

    assertThrows(
        DependencyUnavailable.class,
        () -> new TransferMoney(failing).execute("a-1", "a-2", 100)
    );
}
}
~~~

### Ma trận test tối thiểu

| Tầng | Kiểm tra |
| --- | --- |
| Domain | Amount âm; số dư không đủ; tài khoản blocked; invariant không bị phá |
| Application | Mỗi typed outcome; port không bị gọi khi từ chối; conflict không báo success |
| Persistence adapter | Duplicate/constraint; timeout được phân loại; optimistic lock; transaction rollback |
| HTTP adapter | Outcome → status/code; exception kỹ thuật → 503; lỗi bất ngờ → 500 không lộ stack |
| Integration | Ghi nhiều bảng cùng transaction; lỗi commit; retry/idempotency |

Test adapter phải dùng database hoặc môi trường test có semantics gần production để kiểm chứng lock/constraint. Mock repository không chứng minh rollback hoặc concurrency thực tế.

## 8. Lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Sửa theo hướng |
| --- | --- | --- |
| Trả ResponseEntity từ use case | Core phụ thuộc HTTP | Application result + presenter |
| Trả SQLException qua port | Core biết database | Adapter chuyển thành lỗi technical/application phù hợp |
| Dùng exception cho mọi nhánh dự kiến | Luồng bình thường khó đọc, dễ lạm dụng catch | Typed Result cho outcome caller cần xử lý |
| Bắt Exception rồi trả NOT_FOUND | Che lỗi hệ thống và sai nghĩa | Phân loại lỗi ở đúng boundary |
| Mã lỗi lấy từ tên class Hibernate | Mã public phụ thuộc ORM | Mã ổn định theo ngữ nghĩa |
| Trả Result.Failed sau ghi một phần mà không rollback | Dữ liệu dở dang có thể commit | Transaction policy rõ ràng |
| Trả stack trace/SQL cho client | Rò thông tin nội bộ | Public message an toàn, log nội bộ có kiểm soát |

## Ghi nhớ

**Chọn Result cho các outcome nghiệp vụ mà caller cần xử lý; chọn exception cho lỗi bất thường hoặc sự cố không thể tiếp tục theo hợp đồng.** Mã lỗi nên ổn định và diễn đạt ý nghĩa application, còn HTTP status, SQL exception và thông điệp hiển thị được ánh xạ ở adapter.

Kiểu lỗi tốt giúp use case rõ ràng, test chính xác và giữ Dependency Rule. Nhưng biểu diễn lỗi đúng vẫn phải đi cùng transaction/rollback đúng, phân loại exception có căn cứ và không làm lộ chi tiết nội bộ.
