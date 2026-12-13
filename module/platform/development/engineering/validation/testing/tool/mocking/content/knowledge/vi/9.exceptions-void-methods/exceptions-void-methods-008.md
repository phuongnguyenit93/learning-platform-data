# Kết hợp assertion ngoại lệ với kiểm chứng tương tác bị chặn

Trong chương **Ngoại lệ và phương thức void** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java. Một nhánh lỗi thường cần chứng minh **hai điều độc lập**:

1. SUT (đối tượng đang kiểm thử) **báo lỗi đúng cách**: ném ngoại lệ đúng loại, giữ nguyên lỗi gốc hoặc chuyển đổi ngoại lệ theo hợp đồng.
2. Các cộng tác viên (collaborator) **không thực hiện tác dụng phụ bị cấm** sau khi lỗi xuất hiện: không thu tiền, gửi email thành công, xuất sự kiện hoặc ghi nhận giao dịch hoàn tất.

JUnit 5 `assertThrows(...)` kiểm tra tín hiệu thất bại. Mockito `verify(..., never())` và `verifyNoInteractions(...)` kiểm tra giới hạn tương tác. **Chỉ kiểm tra exception có thể bỏ lọt lỗi gửi thông báo sai; chỉ kiểm tra tương tác có thể bỏ lọt việc SUT nuốt ngoại lệ.**

## 1. Xác định điểm lỗi và các bước phải dừng

Giả sử chức năng đăng ký tài khoản thực hiện lần lượt: xác thực đầu vào, kiểm tra trùng email, lưu tài khoản, gửi thư chào mừng rồi ghi audit thành công.

| Tình huống | Ngoại lệ kỳ vọng | Tương tác được phép | Tương tác phải bị chặn |
| --- | --- | --- | --- |
| Email trắng | `IllegalArgumentException` | Không cần gọi đối tượng bên ngoài | Không truy vấn, lưu, gửi email hoặc ghi audit |
| Email đã tồn tại | `DuplicateEmailException` | Kiểm tra email trong kho dữ liệu | Không lưu, gửi email hoặc ghi audit |
| Lưu dữ liệu thất bại | Lỗi lưu trữ được truyền ra | Đã kiểm tra email và thử lưu | Không gửi email hoặc ghi audit thành công |
| Gửi email thất bại | Lỗi gửi được truyền ra | Tài khoản đã được lưu và lời gọi gửi đã xảy ra | Không ghi audit thành công |
| Thành công | Không có ngoại lệ | Lưu, gửi và ghi audit | Không có thao tác bị cấm trong ví dụ |

Điểm quan trọng: **ngoại lệ không hoàn tác những tương tác đã diễn ra**. Nếu repository đã được gọi và ném lỗi, `verifyNoInteractions(repository)` sẽ sai; thay vào đó cần kiểm tra những collaborator ở *phía sau* điểm lỗi.

```mermaid
flowchart TD
    A["register(email)"] --> B{"Email hợp lệ?"}
    B -->|Không| X["Ném IllegalArgumentException<br/>Không gọi collaborator"]
    B -->|Có| C{"Email đã tồn tại?"}
    C -->|Có| Y["Ném DuplicateEmailException<br/>Chặn lưu, gửi và audit"]
    C -->|Không| D["save(email)"]
    D -->|Lỗi| Z["Truyền lỗi lưu trữ<br/>Chặn gửi và audit"]
    D -->|Thành công| E["sendWelcome(email)"]
    E -->|Lỗi| W["Truyền lỗi gửi thư<br/>Chặn audit"]
    E -->|Thành công| F["recordSuccess(email)"]
```

Sơ đồ mô tả **hợp đồng của bài học**, không mặc định phù hợp với mọi hệ thống: sản phẩm thật có thể yêu cầu retry, outbox, transaction hoặc lưu audit thất bại.

## 2. Ví dụ Java: SUT thật, phụ thuộc được cô lập

Mã dưới đây dùng Java 17. Các interface và lớp có thể đặt trong các file riêng cùng package. Ba collaborator là ranh giới I/O nên có thể thay bằng Mockito; `RegistrationService` là **SUT thật** cần chạy logic.

```java
interface UserDirectory {
    boolean existsByEmail(String email);
    void save(String email);
}

interface WelcomeMailer {
    void sendWelcome(String email);
}

interface RegistrationAudit {
    void recordSuccess(String email);
}

final class DuplicateEmailException extends RuntimeException {
    DuplicateEmailException(String message) {
        super(message);
    }
}

final class RegistrationService {
    private final UserDirectory directory;
    private final WelcomeMailer mailer;
    private final RegistrationAudit audit;

    RegistrationService(
            UserDirectory directory,
            WelcomeMailer mailer,
            RegistrationAudit audit) {
        this.directory = directory;
        this.mailer = mailer;
        this.audit = audit;
    }

    void register(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        if (directory.existsByEmail(email)) {
            throw new DuplicateEmailException("Email already registered");
        }

        directory.save(email);         // void; có thể ném ngoại lệ
        mailer.sendWelcome(email);     // void; có thể ném ngoại lệ
        audit.recordSuccess(email);    // chỉ chạy khi bước trước thành công
    }
}
```

`void` chỉ có nghĩa phương thức **không trả một giá trị**; nó vẫn có thể ném ngoại lệ. Trong ví dụ này, lỗi từ `save` hoặc `sendWelcome` được truyền thẳng ra bên gọi. Hệ thống sản xuất còn cần xử lý tính duy nhất của email tại cơ sở dữ liệu, đồng thời hóa và giao dịch; những phần đó nằm ngoài phạm vi tổ chức unit test ở đây.

## 3. Một lớp JUnit 5 kiểm tra cả exception lẫn tương tác

Giả sử dự án đã có phụ thuộc JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Tạo `RegistrationServiceTest.java` trong cùng package:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserDirectory directory;
    @Mock WelcomeMailer mailer;
    @Mock RegistrationAudit audit;

    private RegistrationService sut;

    @BeforeEach
    void setUp() {
        sut = new RegistrationService(directory, mailer, audit);
    }

    @Test
    void rejectsBlankEmailWithoutAnySideEffect() {
        // Arrange: dữ liệu không hợp lệ; không cần stub.
        String invalidEmail = "   ";

        // Act + Assert: đúng ngoại lệ.
        IllegalArgumentException caught = assertThrows(
                IllegalArgumentException.class,
                () -> sut.register(invalidEmail));
        assertEquals("Email is required", caught.getMessage());

        // Assert: validation phải dừng trước I/O.
        verifyNoInteractions(directory, mailer, audit);
    }

    @Test
    void duplicateEmailDoesNotSaveOrSendWelcome() {
        // Arrange: chỉ kiểm soát nhánh trùng email.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(true);

        // Act + Assert: lỗi nghiệp vụ.
        DuplicateEmailException caught = assertThrows(
                DuplicateEmailException.class,
                () -> sut.register(email));
        assertEquals("Email already registered", caught.getMessage());

        // Directory đã được hỏi; chỉ save mới phải bị chặn.
        verify(directory, never()).save(anyString());
        verifyNoInteractions(mailer, audit);
    }

    @Test
    void saveFailurePropagatesAndBlocksMailerAndAudit() {
        // Arrange: mô phỏng ngoại lệ trên phương thức void.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);
        IllegalStateException storageError =
                new IllegalStateException("Storage unavailable");
        doThrow(storageError).when(directory).save(email);

        // Act + Assert: SUT truyền nguyên lỗi gốc ra ngoài.
        IllegalStateException caught = assertThrows(
                IllegalStateException.class,
                () -> sut.register(email));
        assertSame(storageError, caught);

        // Save đã được thử, nhưng các bước tiếp theo phải bị chặn.
        verify(directory).save(email);
        verifyNoInteractions(mailer, audit);
    }

    @Test
    void mailFailureBlocksAuditButDoesNotUndoSave() {
        // Arrange: sendWelcome là void và sẽ ném ngoại lệ.
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);
        doThrow(new IllegalStateException("SMTP unavailable"))
                .when(mailer).sendWelcome(email);

        // Act + Assert
        IllegalStateException caught = assertThrows(
                IllegalStateException.class,
                () -> sut.register(email));
        assertEquals("SMTP unavailable", caught.getMessage());

        // Save và lời gọi gửi đều đã xảy ra; audit bị chặn.
        verify(directory).save(email);
        verify(mailer).sendWelcome(email);
        verifyNoInteractions(audit);
    }

    @Test
    void successfulRegistrationPerformsRequiredActions() {
        // Arrange
        String email = "an@example.test";
        when(directory.existsByEmail(email)).thenReturn(false);

        // Act + Assert
        assertDoesNotThrow(() -> sut.register(email));
        verify(directory).save(email);
        verify(mailer).sendWelcome(email);
        verify(audit).recordSuccess(email);
    }
}
```

Các test dùng cấu trúc **Arrange–Act–Assert**, tương đương **Given–When–Then**. `@Mock` chuẩn bị collaborator, còn `sut` là đối tượng thật. Vì `register` trả `void`, thành công được quan sát bằng tương tác thuộc hợp đồng; thất bại được quan sát bằng ngoại lệ **và** các tương tác không được phép tiếp diễn.

`assertThrows(ExpectedType.class, executable)` thực thi lambda, pass nếu ném ngoại lệ kiểu mong đợi hoặc subtype và trả về đối tượng ngoại lệ để kiểm tra thêm. Nó fail nếu không có ngoại lệ hoặc nhận ngoại lệ không phù hợp. Nếu hợp đồng yêu cầu chính xác lớp lỗi, `assertThrowsExactly` có thể phù hợp khi phiên bản JUnit Jupiter của dự án hỗ trợ.

## 4. Ba cách kiểm chứng một tương tác bị chặn

Mockito cung cấp nhiều phép xác minh âm tính. Chúng khác nhau về **phạm vi**:

| Mockito API | Khẳng định điều gì? | Trường hợp nên dùng |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | Phương thức với đối số được chỉ định **không được gọi**. | `directory` đã được truy vấn, nhưng `save` không được gọi nếu email trùng. |
| `verifyNoInteractions(mock1, mock2)` | Không có lời gọi đến **bất kỳ phương thức nào** trên các mock được chỉ định. | Với email trắng, chưa collaborator nào được gọi; khi lưu thất bại, `mailer` và `audit` chưa được gọi. |
| `verifyNoMoreInteractions(mock)` | Không còn **lời gọi chưa được verify** trên mock, sau các xác minh đã thực hiện. | Chỉ dùng nếu cấm các lời gọi bổ sung thật sự là hợp đồng nghiệp vụ. |

Trong trường hợp email trùng, cách viết đúng là:

```java
verify(directory, never()).save(anyString());
verifyNoInteractions(mailer, audit);
```

Không được thay bằng `verifyNoInteractions(directory, mailer, audit)` vì `directory.existsByEmail(email)` đã được gọi. Ngoài ra, `verifyNoMoreInteractions` **không phải** công cụ đo thời điểm "sau ngoại lệ"; nó xem những tương tác chưa xác minh trong cả test. Lạm dụng lệnh này dễ khiến test đỏ khi chỉ thay đổi cách cài đặt nội bộ.

### Phương thức ném ngoại lệ vẫn được tính là đã gọi

Giả sử `doThrow(...).when(mailer).sendWelcome(email)`. Khi SUT thực hiện `sendWelcome(email)`, lời gọi được Mockito ghi nhận **dù nó ném ngoại lệ**. Do đó:

- `verify(mailer).sendWelcome(email)` có thể pass.
- `verifyNoInteractions(mailer)` phải fail.
- `verifyNoInteractions(audit)` có thể pass nếu code dừng trước `recordSuccess`.

Chỉ dùng `verifyNoInteractions` trên **đúng các collaborator phải đứng ngoài nhánh lỗi**. Nếu một collaborator đã được phép gọi để kiểm tra đầu vào, đọc dữ liệu hoặc thử một thao tác, hãy cấm *phương thức cụ thể* không được xảy ra bằng `never()`.

## 5. Mô phỏng ngoại lệ ở phương thức void: `doThrow`

Không thể viết `when(mailer.sendWelcome(email)).thenThrow(...)` vì `sendWelcome` trả về `void`, không phải biểu thức có giá trị. Mockito dùng cú pháp:

```java
// Arrange: cấu hình lỗi để SUT gặp khi gọi sendWelcome.
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailer).sendWelcome("an@example.test");

// Act + Assert: SUT phải phát lỗi ra bên gọi.
IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> sut.register("an@example.test"));

verify(mailer).sendWelcome("an@example.test");
verifyNoInteractions(audit);
```

Đoạn này chỉ là **trích đoạn** đặt trong test có `sut` và các mock đã khởi tạo; `directory.existsByEmail` cần cho phép đi tới nhánh gửi email. Lớp `RegistrationServiceTest` phía trên là ví dụ hoàn chỉnh với thiết lập đầy đủ.

| Tình huống | API Mockito | Lưu ý |
| --- | --- | --- |
| Method trả về giá trị cần ném lỗi | `when(mock.fetch(key)).thenThrow(error)` | Áp dụng cho phương thức không phải `void`. |
| Method `void` cần ném lỗi | `doThrow(error).when(mock).send(key)` | Lỗi xuất hiện khi method được gọi trong Act. |
| Method `void` không cần làm gì | Mock mới mặc định không làm gì; `doNothing()` có thể dùng khi cần | Thường không cần cấu hình thêm. |
| Cần phản hồi động phức tạp | `doAnswer(invocation -> { ...; return null; })` | Chỉ dùng khi `doThrow` hay câu trả lời cố định không đủ. |

**Checked exception:** nếu muốn dùng `doThrow(new IOException(...))`, phương thức trong interface phải cho phép loại checked exception đó trong khai báo `throws` (hoặc kiểu cha thích hợp). Mockito có thể từ chối stub một checked exception không hợp lệ cho chữ ký method. Các ví dụ dùng `IllegalStateException`, là unchecked exception, nên hợp lệ với các phương thức `void` không khai báo `throws`.

Mockito mock là **test double**, không mô phỏng toàn bộ tính chất của dịch vụ thật. `doThrow` chứng minh service phản ứng thế nào khi collaborator báo lỗi; nó không chứng minh database đã rollback, email đã bị thu hồi hay giao dịch thanh toán được đảo ngược.

## 6. Assertion ngoại lệ phải kiểm tra đúng hợp đồng

### Kiểu, thông điệp, danh tính ngoại lệ và nguyên nhân

`assertThrows` là cơ sở. Sau đó chỉ kiểm tra thông tin mà contract thực sự bảo đảm:

- **Loại lỗi:** dùng `assertThrows(DuplicateEmailException.class, ...)` thay vì `assertThrows(Exception.class, ...)` để phát hiện lỗi không liên quan.
- **Message:** kiểm tra `caught.getMessage()` nếu thông điệp là dữ liệu ổn định do SUT định nghĩa; tránh phụ thuộc nguyên văn message từ driver hay thư viện thứ ba.
- **Ngoại lệ được truyền nguyên:** `assertSame(original, caught)` có nghĩa SUT trả ra **đúng đối tượng ngoại lệ gốc**. Test `saveFailurePropagatesAndBlocksMailerAndAudit` ở trên thể hiện yêu cầu này.
- **Ngoại lệ được chuyển đổi:** nếu SUT cố ý bọc lỗi bằng một ngoại lệ nghiệp vụ khác, hãy assert loại bên ngoài và kiểm tra `getCause()`. Trong trường hợp ấy, không nên ép `assertSame(original, caught)`.

Để test lỗi đáng tin, hành động trong `assertThrows` nên **chỉ gồm lời gọi SUT**. Ví dụ này dễ gây hiểu lầm:

```java
// Không nên đưa cả bước stubbing vào lambda của assertThrows:
// assertThrows(IllegalStateException.class, () -> {
//     doThrow(new IllegalStateException("Storage unavailable"))
//             .when(directory).save(email);
//     sut.register(email);
// });
```

Khi test như vậy fail/pass, người đọc khó biết ngoại lệ xuất hiện từ **Arrange** hay **Act**. Cấu hình mock trước, rồi để `assertThrows` thực thi đúng một hành vi của SUT.

### Đừng nuốt ngoại lệ rồi chỉ verify

Đoạn mã sau **không phải** phép kiểm thử ngoại lệ đầy đủ:

```java
// Ví dụ KHÔNG NÊN áp dụng:
// try {
//     sut.register(email);
// } catch (IllegalStateException ignored) {
//     // Bỏ qua lỗi.
// }
// verifyNoInteractions(audit);
```

Nếu SUT vô tình không ném lỗi, test vẫn có thể pass khi `audit` không được gọi. `assertThrows` bảo đảm nhánh thử **phải ném đúng ngoại lệ**; verify riêng bảo đảm tác dụng phụ được chặn.

## 7. Khi một tác dụng phụ đã xảy ra trước ngoại lệ

Ở test `mailFailureBlocksAuditButDoesNotUndoSave`, thứ tự thực tế là:

```text
directory.existsByEmail(email) -> false
directory.save(email)          -> hoàn tất
mailer.sendWelcome(email)     -> ném IllegalStateException
audit.recordSuccess(email)    -> không được gọi
```

Test có thể xác minh `recordSuccess` không được gọi. Nó **không thể suy ra** bản ghi đã lưu được rollback. Một hệ thống khác có thể dùng transaction, cơ chế bù trừ, outbox hoặc retry để bảo đảm tính nhất quán; khi đó cần có hợp đồng và bài test riêng.

Ví dụ với quy trình thanh toán: giả sử đã giữ chỗ trong kho trước khi `payment.charge(...)` ném lỗi. Nếu nghiệp vụ yêu cầu hủy giữ chỗ, test cần xác minh `inventory.release(...)` **đã được gọi**, thay vì dùng `verifyNoInteractions(inventory)`. Ngược lại, nếu lỗi xảy ra **trước bước giữ chỗ**, việc cấm tương tác với `inventory` có thể phù hợp.

Điều này dẫn đến một nguyên tắc quan trọng: **kiểm chứng tương tác bị chặn không có nghĩa cấm mọi tương tác**. Cần cho phép các bước đã thực hiện hợp lệ và, khi cần, kiểm tra các hành động phục hồi.

## 8. Tương tác vừa đủ để test không dễ vỡ khi refactor

Một test có thể rất chặt về kỹ thuật nhưng vẫn kém hữu ích nếu nó chỉ chép lại thứ tự gọi nội bộ. Hãy chọn phép assert theo **hợp đồng nghiệp vụ**:

| Dễ sai hoặc kém bền | Cách diễn đạt có ý nghĩa hơn |
| --- | --- |
| Chỉ `assertThrows(...)` dù yêu cầu còn cấm gửi email sau lỗi | Thêm `verifyNoInteractions(mailer)` hoặc `verify(mailer, never()).sendWelcome(...)` tùy bối cảnh. |
| Dùng `verifyNoInteractions(directory)` sau khi directory được gọi và ném lỗi | Kiểm tra ngoại lệ, xác nhận lời gọi đã xảy ra nếu có giá trị và cấm các collaborator phía sau. |
| `verifyNoMoreInteractions(...)` trên mọi mock cuối test | Chỉ verify tác dụng phụ quan trọng hoặc tương tác bị cấm rõ ràng. |
| Verify mọi lần gọi formatter, logger, mapper | Kiểm tra đầu ra, ngoại lệ và tác dụng phụ thuộc hợp đồng. |
| `verify(payment).charge(anyString(), anyLong())` khi cần bảo vệ đúng số tiền | Dùng đối số cụ thể, `eq(...)` hoặc `ArgumentCaptor` để xác nhận dữ liệu quan trọng. |
| Stub nhiều method dù SUT dừng ở validate | Chỉ tạo stub phục vụ nhánh cần kiểm thử. |

Khi **số lần** hoặc **thứ tự gọi** chính là yêu cầu (ví dụ không thu tiền hai lần, không gửi biên lai trước khi thu tiền), `times(1)` hoặc `InOrder` là công cụ hợp lý. Khi chúng chỉ biểu diễn chi tiết nội bộ thì nên tránh.

### Argument matcher và ArgumentCaptor trong test ngoại lệ

`anyString()` giúp cấm mọi lời gọi `save` với một chuỗi không null:

```java
verify(directory, never()).save(anyString());
```

Nếu hợp đồng cần cấm **mọi đối số**, kể cả null, có thể dùng matcher tổng quát hơn như `any()` theo chữ ký phương thức. Ngược lại, muốn chứng minh không gửi thư cho **đúng một địa chỉ**, dùng `verify(mailer, never()).sendWelcome("an@example.test")`. Chọn độ rộng của matcher theo hậu quả cần ngăn.

`ArgumentCaptor` có ích khi cần kiểm tra **đối tượng sự kiện được SUT tạo** rồi truyền cho collaborator trước khi thất bại hoặc trong nhánh bù trừ. Với tham số đơn giản là email, `verify(mailer).sendWelcome(email)` đã rõ nghĩa hơn. Dùng captor không phải để thay thế mặc định cho mọi `verify`.

### Phân biệt vai trò test double

Trong ca email trùng, `directory` **đóng vai stub** khi `existsByEmail` trả `true`; cùng đối tượng Mockito đó **đóng vai mock/test spy** khi ta kiểm tra `save` không được gọi. `mailer` và `audit` được dùng để quan sát tương tác bị chặn. Đừng suy ra mục đích của một test double chỉ từ tên `Mockito.mock(...)`. Một fake repository trong bộ nhớ có thể hữu ích cho kiểm thử trạng thái, nhưng không thay thế được kiểm tra transaction của database thật.

## 9. Công thức viết một bài test cho nhánh ngoại lệ

Trước khi viết `when(...)`, `doThrow(...)` hay `verify(...)`, hãy làm lần lượt:

1. **Nêu hợp đồng:** “Nếu lưu thất bại thì báo lỗi lưu trữ và không gửi thư thành công”.
2. **Xác định điểm thất bại:** lỗi xuất hiện trước khi gọi collaborator nào và sau khi collaborator nào đã được gọi?
3. **Arrange / Given:** tạo SUT thật, stub các phản hồi cần thiết; với method `void` dùng `doThrow` để mô phỏng lỗi.
4. **Act + Assert / When + Then:** dùng `assertThrows` bao đúng một hành động của SUT; kiểm tra thông tin ngoại lệ quan trọng.
5. **Assert / Then tiếp:** verify các tương tác được phép và những thao tác bắt buộc phải bị chặn.
6. **Rà soát:** test có fail khi nghiệp vụ sai nhưng vẫn pass sau khi refactor nội bộ hợp lệ không?

## 10. Câu hỏi tự kiểm tra

**Câu 1.** `UserDirectory.existsByEmail(...)` đã được gọi và trả `true`. Kiểm tra `verifyNoInteractions(directory)` có đúng không?

**Gợi ý:** Không. Chỉ cần cấm `save` trên `directory`, đồng thời kiểm tra `mailer` và `audit` không có tương tác.

**Câu 2.** `WelcomeMailer.sendWelcome(...)` trả về `void`. Muốn SUT nhận một `IllegalStateException` khi gọi nó, dùng API nào?

**Gợi ý:** `doThrow(new IllegalStateException("SMTP unavailable")).when(mailer).sendWelcome(email)`.

**Câu 3.** Khi `sendWelcome` ném ngoại lệ, có thể dùng `verifyNoInteractions(mailer)` để khẳng định không gửi thư thành công không?

**Gợi ý:** Không. Mockito vẫn ghi nhận lời gọi `sendWelcome` dù nó ném lỗi. Cần phân biệt “đã gọi method” với “dịch vụ bên ngoài đã xử lý thành công”; mock không chứng minh việc giao thư thật.

**Câu 4.** Test kiểm tra `assertThrows(IllegalStateException.class, ...)` rồi kết thúc. Khi nào nó chưa đủ?

**Gợi ý:** Khi hợp đồng còn yêu cầu không được thực hiện bước tiếp theo như gửi thư, ghi audit thành công hoặc thu tiền. Bổ sung xác minh tương tác bị chặn.

**Câu 5.** Sau khi gọi `save` thành công, `sendWelcome` ném lỗi. Test có thể mặc định assert `save` chưa từng được gọi không?

**Gợi ý:** Không. `save` đã xảy ra trước điểm lỗi. Nếu nghiệp vụ cần rollback, phải kiểm thử cơ chế rollback/bù trừ ở phạm vi thích hợp.

**Câu 6.** Sau refactor, SUT gọi logger thêm một lần; test sử dụng `verifyNoMoreInteractions` bắt đầu fail dù loại lỗi và việc chặn gửi email vẫn đúng. Điều gì cần xem xét?

**Gợi ý:** Nếu số lần gọi logger không thuộc hợp đồng, bỏ ràng buộc đó. Giữ các assert bảo vệ ngoại lệ và tác dụng phụ nghiệp vụ.

## Ghi nhớ

**Một bài test cho nhánh lỗi cần bảo vệ cả cách SUT báo lỗi và giới hạn của tác dụng phụ.** JUnit 5 `assertThrows` kiểm tra tín hiệu thất bại; Mockito `doThrow` mô phỏng ngoại lệ ở method `void`; `never()` và `verifyNoInteractions(...)` kiểm tra những tương tác bị chặn. Luôn xác định **điểm lỗi, các thao tác đã diễn ra và các thao tác phải dừng**, tránh xác minh thừa khiến test dễ vỡ khi refactor.

