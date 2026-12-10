# Xác minh hiệu ứng phụ cần có và các thao tác không được xảy ra khi thất bại

Kiểm thử use case cần xác nhận cả kết quả trả về lẫn những thay đổi mà use case gây ra qua các output port. Một thao tác thành công có thể phải lưu dữ liệu và ghi nhận sự kiện; một thao tác thất bại do vi phạm chính sách phải dừng trước khi tạo ra các hiệu ứng đó. Trong Clean Architecture, các port giúp kiểm tra hành vi này mà không cần khởi động web server, database hoặc framework.

## 1. Lập hợp đồng hiệu ứng cho từng kết quả

Trước khi viết test, xác định rõ điều gì phải xảy ra và điều gì bị cấm ở mỗi nhánh:

| Tình huống | Hiệu ứng cần có | Hiệu ứng không được xảy ra |
| --- | --- | --- |
| Đăng ký hợp lệ | Lưu người dùng; ghi sự kiện `UserRegistered` vào outbox | Không tạo bản ghi hoặc sự kiện trùng |
| Email đã tồn tại | Trả lỗi nghiệp vụ | Không lưu người dùng; không ghi sự kiện |
| Lưu người dùng thất bại | Trả lỗi hạ tầng | Không ghi sự kiện đăng ký |
| Ghi outbox thất bại | Hủy toàn bộ giao dịch | Không để lại người dùng đã lưu mà thiếu sự kiện |

Phân biệt lỗi nghiệp vụ với lỗi hạ tầng. Khi email đã tồn tại, use case chủ động từ chối trước khi ghi dữ liệu. Khi database hoặc outbox gặp lỗi, adapter phải báo lỗi để giao dịch có thể rollback. Cả hai nhánh đều cần test, nhưng điều kiện và cách kiểm chứng khác nhau.

## 2. Đặt hiệu ứng sau bước kiểm tra và qua các port

Ví dụ use case đăng ký người dùng. `TransactionBoundary` là port để adapter chạy công việc trong một giao dịch; `EventOutbox` ghi sự kiện cùng giao dịch với dữ liệu người dùng. Một tiến trình riêng sẽ chuyển sự kiện từ outbox tới hệ thống bên ngoài.

```java
import java.util.function.Supplier;

interface TransactionBoundary {
    <T> T inTransaction(Supplier<T> work);
}

interface UserRepository {
    boolean existsByEmail(String email);
    void save(User user);
}

interface EventOutbox {
    void append(UserRegistered event);
}

record RegisterUserCommand(String email, String displayName) {}
record UserRegistered(String userId, String email) {}
record RegisterUserResult(String userId) {}

final class DuplicateEmail extends RuntimeException {}
final class User {
    final String id;
    final String email;
    final String displayName;

    User(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }
}

final class RegisterUser {
    private final TransactionBoundary tx;
    private final UserRepository users;
    private final EventOutbox outbox;

    RegisterUser(TransactionBoundary tx, UserRepository users, EventOutbox outbox) {
        this.tx = tx;
        this.users = users;
        this.outbox = outbox;
    }

    RegisterUserResult execute(RegisterUserCommand command) {
        return tx.inTransaction(() -> {
            if (users.existsByEmail(command.email())) {
                throw new DuplicateEmail();
            }

            User user = new User(
                java.util.UUID.randomUUID().toString(),
                command.email(),
                command.displayName()
            );
            users.save(user);
            outbox.append(new UserRegistered(user.id, user.email));
            return new RegisterUserResult(user.id);
        });
    }
}
```

Thứ tự có ý nghĩa: kiểm tra email trước, sau đó lưu người dùng và ghi sự kiện. Hai thao tác ghi phải nằm trong cùng giao dịch. Nếu outbox dùng cùng database, adapter của `TransactionBoundary` bảo đảm cả hai commit hoặc cùng rollback. Không gửi email trực tiếp trong giao dịch; relay đọc outbox sau commit và gửi theo cơ chế retry có định danh sự kiện để xử lý giao nhận lặp.

## 3. Kiểm tra hiệu ứng bắt buộc khi thành công

Dùng mock hoặc fake cho các port để xác nhận use case gọi đúng thao tác, đúng số lần và đúng dữ liệu. Ví dụ với JUnit 5 và Mockito:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class RegisterUserTest {
    @Test
    void saves_user_and_appends_registration_event() {
        var users = mock(UserRepository.class);
        var outbox = mock(EventOutbox.class);
        TransactionBoundary directTx = new TransactionBoundary() {
            public <T> T inTransaction(Supplier<T> work) { return work.get(); }
        };
        when(users.existsByEmail("a@example.com")).thenReturn(false);
        var useCase = new RegisterUser(directTx, users, outbox);

        var result = useCase.execute(
            new RegisterUserCommand("a@example.com", "An")
        );

        assertNotNull(result.userId());
        verify(users).existsByEmail("a@example.com");
        var saved = ArgumentCaptor.forClass(User.class);
        verify(users).save(saved.capture());
        assertEquals("a@example.com", saved.getValue().email);
        assertEquals("An", saved.getValue().displayName);

        var event = ArgumentCaptor.forClass(UserRegistered.class);
        verify(outbox).append(event.capture());
        assertEquals(result.userId(), event.getValue().userId());
        assertEquals("a@example.com", event.getValue().email());
        verifyNoMoreInteractions(users, outbox);
    }
}
```

Test xác nhận cả việc lưu và ghi sự kiện. Chỉ kiểm tra `result` là chưa đủ: use case có thể trả kết quả đúng nhưng quên ghi outbox. Ngược lại, chỉ kiểm tra có gọi `save` cũng chưa chứng minh dữ liệu được ánh xạ đúng; hãy kiểm tra các trường quan trọng của đối tượng được gửi qua port.

## 4. Xác nhận hiệu ứng không xảy ra khi thất bại

Khi email đã tồn tại, use case phải từ chối trước khi ghi. Khi thao tác lưu thất bại, không được tiếp tục ghi sự kiện:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;

class RegisterUserFailureTest {
@Test
void duplicate_email_does_not_save_or_append_event() {
    var users = mock(UserRepository.class);
    var outbox = mock(EventOutbox.class);
    TransactionBoundary directTx = new TransactionBoundary() {
        public <T> T inTransaction(Supplier<T> work) { return work.get(); }
    };
    when(users.existsByEmail("a@example.com")).thenReturn(true);
    var useCase = new RegisterUser(directTx, users, outbox);

    assertThrows(DuplicateEmail.class, () -> useCase.execute(
        new RegisterUserCommand("a@example.com", "An")
    ));

    verify(users).existsByEmail("a@example.com");
    verify(users, never()).save(any(User.class));
    verifyNoInteractions(outbox);
}

@Test
void persistence_failure_does_not_append_event() {
    var users = mock(UserRepository.class);
    var outbox = mock(EventOutbox.class);
    TransactionBoundary directTx = new TransactionBoundary() {
        public <T> T inTransaction(Supplier<T> work) { return work.get(); }
    };
    when(users.existsByEmail("a@example.com")).thenReturn(false);
    doThrow(new IllegalStateException("database unavailable"))
        .when(users).save(any(User.class));
    var useCase = new RegisterUser(directTx, users, outbox);

    assertThrows(IllegalStateException.class, () -> useCase.execute(
        new RegisterUserCommand("a@example.com", "An")
    ));

    verify(users).save(any(User.class));
    verifyNoInteractions(outbox);
}
}
```

`verifyNoInteractions` hoặc `never()` làm rõ các hiệu ứng bị cấm. Có thể dùng `InOrder` khi thứ tự là một phần của hợp đồng, chẳng hạn phải lưu người dùng trước khi thêm sự kiện. Tránh xác minh mọi lời gọi helper nội bộ; hãy tập trung vào các port biểu diễn hiệu ứng có ý nghĩa với nghiệp vụ.

## 5. Kiểm tra rollback và hiệu ứng ngoài tiến trình

Mock trong unit test chỉ xác minh lời gọi. Nó không chứng minh database thật rollback đúng hoặc outbox cùng commit với bản ghi nghiệp vụ. Cần thêm integration test dùng adapter giao dịch thực:

1. Tạo tình huống outbox từ chối ghi sau khi repository đã thực hiện lệnh lưu.
2. Gọi use case trong giao dịch thật và xác nhận lỗi được truyền ra.
3. Đọc lại database ở giao dịch mới, xác nhận người dùng không tồn tại và outbox không có sự kiện tương ứng.

Nếu sự kiện được gửi tới broker hoặc dịch vụ email, kiểm thử relay riêng: sự kiện đã commit được gửi, lỗi tạm thời được retry, và xử lý lặp không tạo hiệu ứng nghiệp vụ trùng. Không dùng unit test của use case để giả định rằng một lời gọi mạng đã được rollback; hiệu ứng ngoài hệ thống cần outbox, idempotency hoặc cơ chế bù trừ phù hợp.

## 6. Checklist cho mỗi use case

- Liệt kê hiệu ứng bắt buộc trên đường thành công và kiểm tra số lần cùng payload.
- Với từng lỗi nghiệp vụ, xác nhận các port ghi hoặc gửi thông báo không bị gọi.
- Mô phỏng lỗi ở mỗi điểm ghi để xác nhận không tiếp tục tạo hiệu ứng phía sau.
- Kiểm tra thứ tự khi thứ tự ảnh hưởng tính đúng đắn.
- Dùng integration test để xác minh transaction, rollback và outbox với adapter thật.
- Với hiệu ứng ngoài tiến trình, kiểm tra retry và idempotency ở thành phần thực hiện gửi.

Một use case được kiểm thử tốt phải thể hiện rõ cả những gì nó tạo ra và những gì nó tuyệt đối không tạo ra khi thất bại. Các port giúp những hợp đồng này kiểm thử được độc lập với framework, còn integration test xác nhận adapter thực thi đúng cam kết về giao dịch và lưu trữ.
