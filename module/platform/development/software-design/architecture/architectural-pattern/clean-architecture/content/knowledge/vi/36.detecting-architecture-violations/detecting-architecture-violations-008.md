# Kiểm thử phụ thuộc framework nặng dù chỉ cần xác minh một quy tắc nghiệp vụ

## 1. Chọn đúng phạm vi kiểm thử

Một quy tắc nghiệp vụ như “không cho phép rút nhiều tiền hơn số dư” có thể được xác minh bằng cách tạo entity, gọi hành vi và kiểm tra kết quả. Nếu test chỉ cần quy tắc đó nhưng lại khởi động toàn bộ Spring Boot context, kết nối database, nạp cấu hình bảo mật và tạo hàng chục bean, chi phí kiểm thử lớn hơn điều cần xác minh.

Đây là dấu hiệu test phụ thuộc framework quá nặng so với mục tiêu. Test có thể chậm, dễ lỗi vì cấu hình môi trường, khó xác định nguyên nhân thất bại và buộc người viết phải hiểu hạ tầng không liên quan đến quy tắc.

Trong Clean Architecture, domain và application policy nên có thể kiểm thử độc lập với web framework, ORM, database và dependency injection container. Framework vẫn cần được kiểm thử ở những boundary mà nó thực sự tham gia; hãy chọn đúng loại test cho câu hỏi cần trả lời.

```mermaid
flowchart TB
    RULE["Business rule: withdrawal <= balance"]
    UNIT["Pure domain unit test"]
    APP["Application use case"]
    ADAPTER["Framework / database adapter"]
    IT["Integration test when needed"]
    RULE --> UNIT
    APP --> RULE
    ADAPTER --> IT
```

Bài thuộc chương **Nhận diện vi phạm** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể nhận diện test khởi động framework không cần thiết, chuyển quy tắc về domain/application, viết unit test độc lập và xác định khi nào integration test mới cần thiết.

## 2. Dấu hiệu test đang kéo framework vào quá sâu

Giả sử cần kiểm tra một quy tắc rút tiền. Test dưới đây dùng Spring Boot context dù không gọi bean, repository, transaction hay HTTP endpoint:

```java
// Anti-pattern: BankAccountSpringTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class BankAccountSpringTest {
    @Test
    void rejectsWithdrawalAboveBalance() {
        var account = new BankAccount("A-1", 10_000);

        assertThrows(
                InsufficientFunds.class,
                () -> account.withdraw(12_000));
    }
}
```

Test này kiểm tra một phép so sánh và một điều kiện domain. Spring context không tham gia vào quyết định cho phép rút tiền. Nếu application context thiếu datasource, cần secret hoặc có bean khởi tạo thất bại, test có thể đỏ dù quy tắc domain vẫn đúng.

Các dấu hiệu thường gặp:

- Test chỉ tạo object thuần nhưng dùng SpringBootTest hoặc khởi động web server.
- Test phải cấu hình datasource, broker, credentials hoặc profile dù không gọi các dependency đó.
- Một thay đổi không liên quan trong bean configuration làm test domain thất bại.
- Test chậm vì khởi động container, nhưng assertion chỉ kiểm tra một giá trị hoặc exception.
- Test cần mock nhiều framework service chỉ để gọi một method nghiệp vụ.

Không phải mọi test có annotation Spring đều sai. Vấn đề là phạm vi khởi tạo không tương xứng với hành vi cần xác minh.

## 3. Đưa quy tắc vào domain để kiểm thử độc lập

Ví dụ dùng Java 17. Số tiền được biểu diễn bằng đơn vị nhỏ nhất của đồng tiền (minor unit), tránh dùng số thực dấu phẩy động cho phép tính tiền.

### 3.1. Domain entity và lỗi nghiệp vụ

```java
// src/main/java/example/domain/InsufficientFunds.java
package example.domain;

public final class InsufficientFunds extends RuntimeException {
    public InsufficientFunds() {
        super("Số dư không đủ để thực hiện giao dịch");
    }
}
```

```java
// src/main/java/example/domain/BankAccount.java
package example.domain;

public record BankAccount(String id, long balanceMinor) {
    public BankAccount {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Account ID không hợp lệ");
        }
        if (balanceMinor < 0) {
            throw new IllegalArgumentException("Số dư không thể âm");
        }
    }

    public BankAccount withdraw(long amountMinor) {
        if (amountMinor <= 0) {
            throw new IllegalArgumentException(
                    "Số tiền rút phải lớn hơn 0");
        }
        if (amountMinor > balanceMinor) {
            throw new InsufficientFunds();
        }
        return new BankAccount(id, balanceMinor - amountMinor);
    }
}
```

Quy tắc được đặt trong entity vì nó bảo vệ invariant của tài khoản: số dư không âm và chỉ được rút số tiền dương không vượt quá số dư. Entity bất biến trả về một BankAccount mới; nếu thao tác bị từ chối, object ban đầu không đổi.

Domain không import Spring, JPA, JDBC hay framework nào. Nó nhận dữ liệu, thực thi quy tắc và trả kết quả hoặc lỗi domain. Vì vậy, test có thể chạy trực tiếp bằng JVM và JUnit.

### 3.2. Unit test chỉ cần JUnit

```java
// src/test/java/example/domain/BankAccountTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BankAccountTest {
    @Test
    void withdrawsAmountWithinBalance() {
        var account = new BankAccount("A-1", 10_000);

        var updated = account.withdraw(3_500);

        assertEquals(6_500, updated.balanceMinor());
        assertEquals(10_000, account.balanceMinor());
    }

    @Test
    void allowsWithdrawalOfExactBalance() {
        var account = new BankAccount("A-2", 10_000);

        var updated = account.withdraw(10_000);

        assertEquals(0, updated.balanceMinor());
    }

    @Test
    void rejectsWithdrawalAboveBalanceAndKeepsOriginalState() {
        var account = new BankAccount("A-3", 10_000);

        assertThrows(
                InsufficientFunds.class,
                () -> account.withdraw(10_001));

        assertEquals(10_000, account.balanceMinor());
    }

    @Test
    void rejectsZeroOrNegativeWithdrawal() {
        var account = new BankAccount("A-4", 10_000);

        assertAll(
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> account.withdraw(0)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> account.withdraw(-1)));
    }

    @Test
    void rejectsNegativeOpeningBalance() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new BankAccount("A-5", -1));
    }
}
```

Bộ test xác minh các ranh giới quan trọng: rút ít hơn số dư, rút đúng số dư, rút vượt số dư, số tiền không hợp lệ và invariant khi khởi tạo. Không cần Spring context, database hoặc mock vì không có dependency ngoài nào tham gia quy tắc này.

## 4. Nếu quy tắc nằm trong use case thì kiểm thử qua port

Không phải mọi quy tắc đều nằm trong entity. Use case có thể điều phối nhiều entity hoặc kiểm tra một policy. Khi đó, gọi input port và thay output port bằng fake nhỏ thay vì khởi động framework.

Ví dụ use case đọc tài khoản, áp dụng quy tắc rút tiền và lưu trạng thái mới:

```java
// src/main/java/example/application/AccountRepository.java
package example.application;

import example.domain.BankAccount;
import java.util.Optional;

public interface AccountRepository {
    Optional<BankAccount> findById(String accountId);
    void save(BankAccount account);
}
```

```java
// src/main/java/example/application/WithdrawFundsInputPort.java
package example.application;

public interface WithdrawFundsInputPort {
    long withdraw(String accountId, long amountMinor);
}
```

```java
// src/main/java/example/application/AccountNotFound.java
package example.application;

public final class AccountNotFound extends RuntimeException {
    public AccountNotFound(String accountId) {
        super("Không tìm thấy tài khoản");
    }
}
```

```java
// src/main/java/example/application/WithdrawFundsInteractor.java
package example.application;

import example.domain.BankAccount;
import java.util.Objects;

public final class WithdrawFundsInteractor
        implements WithdrawFundsInputPort {
    private final AccountRepository accounts;

    public WithdrawFundsInteractor(AccountRepository accounts) {
        this.accounts = Objects.requireNonNull(accounts);
    }

    @Override
    public long withdraw(String accountId, long amountMinor) {
        BankAccount account = accounts.findById(accountId)
                .orElseThrow(() -> new AccountNotFound(accountId));
        BankAccount updated = account.withdraw(amountMinor);
        accounts.save(updated);
        return updated.balanceMinor();
    }
}
```

Fake repository cho test use case:

```java
// src/test/java/example/application/FakeAccountRepository.java
package example.application;

import example.domain.BankAccount;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeAccountRepository implements AccountRepository {
    private final Map<String, BankAccount> data = new HashMap<>();
    private int saveCalls;

    void add(BankAccount account) {
        data.put(account.id(), account);
    }

    @Override
    public Optional<BankAccount> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(BankAccount account) {
        saveCalls++;
        data.put(account.id(), account);
    }

    BankAccount stored(String id) {
        return data.get(id);
    }

    int saveCalls() {
        return saveCalls;
    }
}
```

```java
// src/test/java/example/application/WithdrawFundsInteractorTest.java
package example.application;

import example.domain.BankAccount;
import example.domain.InsufficientFunds;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WithdrawFundsInteractorTest {
    @Test
    void savesUpdatedAccountWhenWithdrawalIsAllowed() {
        var repository = new FakeAccountRepository();
        repository.add(new BankAccount("A-10", 20_000));
        var useCase = new WithdrawFundsInteractor(repository);

        long remaining = useCase.withdraw("A-10", 5_000);

        assertEquals(15_000, remaining);
        assertEquals(15_000, repository.stored("A-10").balanceMinor());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void doesNotSaveWhenDomainRejectsWithdrawal() {
        var repository = new FakeAccountRepository();
        repository.add(new BankAccount("A-11", 2_000));
        var useCase = new WithdrawFundsInteractor(repository);

        assertThrows(
                InsufficientFunds.class,
                () -> useCase.withdraw("A-11", 3_000));

        assertEquals(2_000, repository.stored("A-11").balanceMinor());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsMissingAccountWithoutSaving() {
        var repository = new FakeAccountRepository();
        var useCase = new WithdrawFundsInteractor(repository);

        assertThrows(
                AccountNotFound.class,
                () -> useCase.withdraw("missing", 1_000));

        assertNull(repository.stored("missing"));
        assertEquals(0, repository.saveCalls());
    }
}
```

Fake giữ dữ liệu trong memory và triển khai đúng output port mà use case cần. Test có thể kiểm tra cả kết quả lẫn side effect mà không cần Mockito, Spring Data hoặc database. Khi cần xác minh một tương tác cụ thể, mock cũng dùng được; không nên mock mọi object theo thói quen.

## 5. Chạy unit test mà không khởi động Spring

Nếu dự án dùng Gradle và JUnit 5, phần test thuần có thể chạy bằng task test thông thường. Ví dụ cấu hình tối thiểu:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

Nếu dự án đã có spring-boot-starter-test, không cần xóa dependency đó chỉ vì một test domain không dùng Spring. Điều cần tránh là gắn SpringBootTest vào test không cần container. Cùng một project có thể có unit test thuần, adapter integration test và application context test ở các tầng phù hợp.

## 6. Khi nào framework test thực sự cần thiết?

Chỉ khởi động framework khi hành vi cần kiểm chứng phụ thuộc vào framework hoặc tích hợp bên ngoài.

| Câu hỏi cần trả lời | Loại test phù hợp | Vì sao |
| --- | --- | --- |
| Entity có từ chối rút vượt số dư? | Unit test domain | Quy tắc thuần, không cần hạ tầng |
| Use case có lưu tài khoản sau khi rút hợp lệ? | Unit test application với fake | Cần xác minh orchestration qua port |
| JPA adapter có ánh xạ đúng cột và truy vấn? | Persistence integration test | Cần ORM/database thật hoặc test database |
| Transaction có rollback khi ghi thất bại? | Transaction integration test | Cần transaction manager và database |
| Spring có inject đúng implementation cho port? | Context/bootstrap test | Cần kiểm tra DI graph |
| Security filter có chặn request chưa xác thực? | Web/security slice test | Cần pipeline security của framework |
| Controller có map request/response đúng? | Web MVC slice hoặc HTTP integration test | Cần serialization, routing và binding |

Một test SpringBootTest vẫn hợp lý khi mục tiêu là xác minh ứng dụng được lắp ráp và chạy cùng nhau. Nhưng dùng nó để kiểm tra một phép so sánh số dư chỉ làm test phụ thuộc thêm vào môi trường mà không tăng độ tin cậy của assertion.

## 7. Nếu quy tắc đang bị mắc kẹt trong framework service

Một service có annotation Service không nhất thiết là nơi phù hợp cho mọi quy tắc. Nếu method chỉ tính điều kiện nghiệp vụ, cân nhắc chuyển quy tắc vào entity hoặc domain policy thuần:

```java
// Trước: business rule nằm trong Spring-managed service
@Service
public class WithdrawalService {
    public boolean canWithdraw(long balance, long amount) {
        return amount > 0 && amount <= balance;
    }
}
```

```java
// Sau: domain policy không phụ thuộc Spring
package example.domain;

public final class WithdrawalPolicy {
    private WithdrawalPolicy() {}

    public static boolean canWithdraw(long balance, long amount) {
        return amount > 0 && amount <= balance;
    }
}
```

Sau đó có thể kiểm thử WithdrawalPolicy bằng JUnit thuần. Nếu policy thực sự cần dependency (ví dụ thời gian, tỷ giá hoặc giới hạn theo cấu hình), khai báo abstraction hẹp cho dữ liệu đó; không truyền toàn bộ application context vào domain.

Không phải cứ thấy annotation là phải refactor. Một Spring service có thể điều phối transaction, gọi repository và nhiều port; integration test của service đó có thể cần Spring. Hãy tách phần quyết định nghiệp vụ thuần khỏi phần framework điều phối, rồi test mỗi phần ở đúng boundary.

## 8. Lỗi thường gặp và cách sửa

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng SpringBootTest cho entity thuần | Test chậm và phụ thuộc cấu hình không liên quan | Gọi entity trực tiếp bằng JUnit |
| Dùng database thật để kiểm tra phép tính | Test khó chạy và khó cô lập lỗi | Kiểm tra quy tắc trong domain unit test |
| Mock framework service để gọi một method thuần | Test gắn chặt với implementation | Chuyển quy tắc vào domain/policy |
| Chỉ test qua controller | Không phân biệt lỗi mapping với lỗi nghiệp vụ | Test domain/use case trực tiếp và test controller riêng |
| Dùng fake rồi kết luận SQL đúng | Bỏ sót mapping, query và transaction bug | Thêm integration test adapter |
| Refactor tất cả service khỏi Spring chỉ vì test | Tạo thay đổi không cần thiết | Chỉ tách phần policy có thể đứng độc lập |

## 9. Checklist chọn test nhẹ hay nặng

1. Assertion đang bảo vệ một invariant thuần hay hành vi tích hợp?
2. Quy tắc có thể chạy bằng cách tạo entity/value object và gọi method?
3. Test có thực sự cần Spring container, database, HTTP server hoặc broker?
4. Nếu bỏ framework khỏi test, điều gì không thể xác minh?
5. Dependency ngoài có thể thay bằng fake qua output port không?
6. Test thất bại có chỉ ra lỗi nghiệp vụ hay lỗi cấu hình không liên quan?
7. Có test integration riêng cho transaction, ORM, security và wiring thực sự cần framework?
8. Có giữ domain/application không phụ thuộc framework theo Dependency Rule?

## 10. Bài tập tự đánh giá

**Bài tập A — Chọn phạm vi.** Bạn cần xác minh tài khoản không thể rút quá số dư. Có cần SpringBootTest không?

*Gợi ý:* Không. Đây là invariant domain; tạo entity và gọi withdraw trực tiếp.

**Bài tập B — Chọn test double.** Use case cần đọc tài khoản và lưu số dư mới. Có thể thay repository bằng gì?

*Gợi ý:* Fake repository trong memory triển khai output port; không cần database nếu chỉ kiểm tra orchestration.

**Bài tập C — Khi cần Spring?** Bạn muốn xác minh transaction rollback khi lệnh update database thất bại. Unit test domain có đủ không?

*Gợi ý:* Không. Cần integration test với transaction manager và database phù hợp.

**Bài tập D — Tìm vi phạm.** Một test kiểm tra phép tính thuần nhưng thất bại vì thiếu biến môi trường cấu hình datasource. Vấn đề nằm ở đâu?

*Gợi ý:* Test đang khởi tạo phạm vi framework lớn hơn mục tiêu; bỏ context khỏi domain test hoặc tách test wiring riêng.

## 11. Ghi nhớ

**Dùng test nhẹ nhất có thể để kiểm tra đúng hành vi cần bảo vệ.** Quy tắc domain nên được kiểm tra bằng unit test thuần; use case có thể dùng fake/mock tại output port; framework integration test dành cho wiring, transaction, ORM, security và giao tiếp thật.

Không đo chất lượng test bằng số lượng annotation hoặc mức độ giống production của mọi test. Một unit test nhỏ, nhanh và tập trung có thể bảo vệ invariant chính xác hơn một context test nặng. Giữ domain/application độc lập với framework theo Dependency Rule, đồng thời vẫn kiểm thử tích hợp ở những nơi framework thực sự tạo ra hành vi.
