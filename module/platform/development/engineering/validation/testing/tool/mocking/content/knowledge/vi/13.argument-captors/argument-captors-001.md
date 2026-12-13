# ArgumentCaptor giải quyết vấn đề gì sau khi lời gọi đã xảy ra

## 1. Vấn đề: biết có lời gọi chưa đủ để biết dữ liệu gửi đi có đúng

Khi kiểm thử một lớp Java với Mockito, ta thường cô lập các phụ thuộc như repository, email gateway hay HTTP client. Sau khi thực thi đối tượng đang kiểm thử (*system under test* — **SUT**), Mockito có thể trả lời câu hỏi:

> “SUT đã gọi phương thức của collaborator hay chưa?”

Ví dụ:

```java
verify(emailGateway).send(any(EmailCommand.class));
```

Lệnh này xác minh `send(...)` được gọi **đúng một lần** với một đối số thuộc kiểu `EmailCommand` không-null. Nhưng nó **không khẳng định** địa chỉ email, mẫu thư hoặc thông tin cá nhân hóa bên trong đối tượng ấy đúng.

Giả sử yêu cầu nghiệp vụ là: “Khi đăng ký thành công, gửi thư chào mừng đến đúng người dùng với mã template `welcome-v1` và `userId` tương ứng”. Nếu SUT gửi thư nhầm địa chỉ nhưng vẫn gọi `send(...)`, verification ở trên vẫn có thể xanh.

**`ArgumentCaptor<T>` giải quyết khoảng trống này:** Sau khi một lời gọi **đã xảy ra**, ta dùng Mockito để **thu thập đối số thực tế** được truyền đến collaborator, rồi viết assertion trên nội dung đối số ấy.

Trong chương **Thu thập tham số**, đây là một kỹ thuật kiểm chứng tương tác có chọn lọc: dùng captor khi **payload truyền qua ranh giới** là đầu ra nghiệp vụ quan trọng, không phải để theo dõi mọi chi tiết cài đặt.

## 2. Mô hình tư duy: Arrange → Act → Verify & Capture → Assert

Một test dùng `ArgumentCaptor` thường theo bốn bước:

1. **Arrange:** Khởi tạo SUT bằng mock; stub dữ liệu gián tiếp nếu cần.
2. **Act:** Gọi phương thức nghiệp vụ trên **SUT thật**, để nó tạo đối tượng và gửi tới mock.
3. **Verify & Capture:** Xác minh mock nhận lời gọi, đồng thời bắt lấy đối số bằng `captor.capture()`.
4. **Assert:** Lấy đối số đã bắt bằng `getValue()`, rồi kiểm tra các trường có ý nghĩa với hợp đồng.

```mermaid
flowchart TD
    A["Arrange: chuẩn bị mock và dữ liệu đầu vào"] --> B["Act: gọi phương thức SUT thật"]
    B --> C["SUT tạo EmailCommand và gọi gateway.send(command)"]
    C --> D["Verify: xác minh lời gọi, capture đối số"]
    D --> E["Captor.getValue(): lấy command thực tế"]
    E --> F["Assert: to, templateCode, variables đúng yêu cầu"]
```

Hai điều quan trọng cần ghi nhớ:

- `capture()` **không ra lệnh** cho SUT gọi phương thức. Nếu SUT chưa hề gọi `send(...)`, `verify(...)` sẽ thất bại; không có một “đối số đã gửi” nào để kiểm tra.
- `ArgumentCaptor` **không làm thay đổi dữ liệu** đang được SUT gửi đi hoặc cấu hình phản hồi của mock. Nó chỉ giúp **quan sát đối số** của invocation trong lúc kiểm chứng.

So sánh nhanh:

| Kỹ thuật | Câu hỏi được trả lời | Hạn chế |
| --- | --- | --- |
| `when(directory.findEmail(id)).thenReturn(...)` | Khi SUT cần dữ liệu, dependency sẽ trả gì? | Chỉ **stub**, chưa chứng minh SUT chạy |
| `verify(gateway).send(any(EmailCommand.class))` | Có lời gửi một command không-null không? | Không kiểm tra nội dung command |
| `verify(gateway).send(eq(expectedCommand))` | Command có bằng một giá trị kỳ vọng không? | Phụ thuộc `equals(...)`; khó dùng nếu chỉ vài trường quan trọng |
| `verify(gateway).send(argThat(predicate))` | Command có thỏa điều kiện đã định không? | Predicate dài có thể khó đọc và khó chẩn đoán |
| `verify(gateway).send(captor.capture())` rồi assert | Command thực tế chứa dữ liệu gì? | Dài hơn; nên dùng khi cần nhiều assertion có ý nghĩa |

## 3. Ví dụ nghiệp vụ: gửi thư chào mừng

Xét dịch vụ `WelcomeEmailService` với yêu cầu giả định:

- Nhận một `userId` không rỗng.
- Tra địa chỉ email từ `UserDirectory`.
- Nếu không tìm thấy người dùng, trả `false` và **không gửi email**.
- Nếu tìm thấy, tạo `EmailCommand` và gọi `EmailGateway.send(...)` **một lần**.
- Command phải có đúng email người nhận, tiêu đề `Chào mừng bạn`, mã template `welcome-v1` và biến `userId` tương ứng; dịch vụ trả `true`.

Các yêu cầu trên là hợp đồng giả định cho bài học. Không dùng email thật hay truy cập cơ sở dữ liệu trong test.

### 3.1. Hợp đồng hai phụ thuộc

Mỗi khai báo `public` dưới đây thuộc một file Java cùng tên trong package `com.example.welcome` (Java 17).

```java
// UserDirectory.java
package com.example.welcome;

import java.util.Optional;

public interface UserDirectory {
    Optional<String> findEmail(String userId);
}
```

```java
// EmailGateway.java
package com.example.welcome;

public interface EmailGateway {
    void send(EmailCommand command);
}
```

`UserDirectory` là một nguồn **đầu vào gián tiếp**; ta có thể dùng `when(...).thenReturn(...)` để stub. `EmailGateway` là ranh giới thực hiện **side effect**; ta quan tâm đến command mà SUT đã gửi vào đó.

### 3.2. DTO do SUT tạo ra

Để minh họa lý do phải bắt đối số, `EmailCommand` được viết như một lớp bất biến đơn giản, **không tự định nghĩa `equals/hashCode`**:

```java
// EmailCommand.java
package com.example.welcome;

import java.util.Map;
import java.util.Objects;

public final class EmailCommand {
    private final String to;
    private final String subject;
    private final String templateCode;
    private final Map<String, String> variables;

    public EmailCommand(String to,
                        String subject,
                        String templateCode,
                        Map<String, String> variables) {
        this.to = Objects.requireNonNull(to, "to");
        this.subject = Objects.requireNonNull(subject, "subject");
        this.templateCode = Objects.requireNonNull(templateCode, "templateCode");
        this.variables = Map.copyOf(variables);
    }

    public String to() {
        return to;
    }

    public String subject() {
        return subject;
    }

    public String templateCode() {
        return templateCode;
    }

    public Map<String, String> variables() {
        return variables;
    }
}
```

Ở đây, hai đối tượng `new EmailCommand(...)` có trường giống hệt nhau vẫn **không bằng nhau theo `Object.equals`** nếu là hai instance khác nhau. Ta không nên cố so sánh bằng `eq(new EmailCommand(...))` khi lớp không cung cấp value equality. Dùng captor sẽ cho phép đọc trực tiếp nội dung command đã gửi.

### 3.3. Lớp nghiệp vụ đang được kiểm thử

```java
// WelcomeEmailService.java
package com.example.welcome;

import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class WelcomeEmailService {
    private final UserDirectory userDirectory;
    private final EmailGateway emailGateway;

    public WelcomeEmailService(UserDirectory userDirectory,
                               EmailGateway emailGateway) {
        this.userDirectory = Objects.requireNonNull(userDirectory);
        this.emailGateway = Objects.requireNonNull(emailGateway);
    }

    public boolean sendWelcome(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }

        Optional<String> email = userDirectory.findEmail(userId);
        if (email.isEmpty()) {
            return false;
        }

        EmailCommand command = new EmailCommand(
                email.get(),
                "Chào mừng bạn",
                "welcome-v1",
                Map.of("userId", userId));

        emailGateway.send(command);
        return true;
    }
}
```

SUT tạo `EmailCommand` **bên trong phương thức `sendWelcome`**. Caller và test không trực tiếp nắm object này trước khi gọi SUT. Chính trường hợp “SUT tự tạo payload và truyền tới collaborator” khiến `ArgumentCaptor` hữu ích.

## 4. Test hoàn chỉnh: bắt command sau khi SUT gửi

Đặt file sau tại `src/test/java/com/example/welcome/WelcomeEmailServiceTest.java`:

```java
package com.example.welcome;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {
    @Mock UserDirectory userDirectory;
    @Mock EmailGateway emailGateway;

    @Captor ArgumentCaptor<EmailCommand> commandCaptor;

    private WelcomeEmailService service;

    @BeforeEach
    void setUp() {
        service = new WelcomeEmailService(userDirectory, emailGateway);
    }

    @Test
    void sendsWelcomeEmailWithCorrectPayload() {
        // Arrange: cố định dữ liệu mà dịch vụ tra cứu nhận được.
        when(userDirectory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));

        // Act: chạy hành vi của SUT.
        assertTrue(service.sendWelcome("U-42"));

        // Verify & Capture: bắt đối số từ lời gọi gửi thực tế.
        verify(emailGateway).send(commandCaptor.capture());

        // Assert: kiểm tra nội dung theo hợp đồng nghiệp vụ.
        EmailCommand actual = commandCaptor.getValue();
        assertEquals("lan@example.test", actual.to());
        assertEquals("Chào mừng bạn", actual.subject());
        assertEquals("welcome-v1", actual.templateCode());
        assertEquals("U-42", actual.variables().get("userId"));
    }

    @Test
    void doesNotSendEmailForUnknownUser() {
        when(userDirectory.findEmail("U-99"))
                .thenReturn(Optional.empty());

        assertFalse(service.sendWelcome("U-99"));

        // Không có invocation để capture; việc không gửi mới là kết quả cần kiểm tra.
        verifyNoInteractions(emailGateway);
    }

    @Test
    void rejectsBlankUserIdBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.sendWelcome(" "));

        verifyNoInteractions(userDirectory, emailGateway);
    }

    @Test
    void capturesBothCommandsWhenTwoWelcomeEmailsAreSent() {
        when(userDirectory.findEmail("U-42"))
                .thenReturn(Optional.of("lan@example.test"));
        when(userDirectory.findEmail("U-43"))
                .thenReturn(Optional.of("minh@example.test"));

        assertTrue(service.sendWelcome("U-42"));
        assertTrue(service.sendWelcome("U-43"));

        verify(emailGateway, times(2)).send(commandCaptor.capture());

        List<EmailCommand> commands = commandCaptor.getAllValues();
        assertEquals(2, commands.size());
        assertEquals("lan@example.test", commands.get(0).to());
        assertEquals("U-42", commands.get(0).variables().get("userId"));
        assertEquals("minh@example.test", commands.get(1).to());
        assertEquals("U-43", commands.get(1).variables().get("userId"));
    }
}
```

Điều test đầu chứng minh:

1. `when(userDirectory.findEmail("U-42")).thenReturn(...)` **sắp đặt dữ liệu đầu vào** cho SUT, không gửi email.
2. `service.sendWelcome("U-42")` chạy **logic thật**; trong lúc này SUT tạo command và gọi `emailGateway.send(...)`.
3. `verify(emailGateway).send(commandCaptor.capture())` xác minh đã có **một lời gọi** `send(...)` và thu thập tham số của lời gọi đó.
4. `commandCaptor.getValue()` trả command đã bắt được. Các lệnh `assertEquals(...)` kiểm tra đúng người nhận và metadata.

Với `verify(mock).method(...)`, Mockito mặc định kiểm tra **đúng một lần**, tương đương `verify(mock, times(1))`. Test thứ tư có **hai lời gọi**, nên dùng `times(2)` kết hợp `getAllValues()` thay vì chỉ `getValue()`.

Quan trọng: test không có lời gửi vẫn phải dùng `verifyNoInteractions(emailGateway)` hoặc `verify(emailGateway, never()).send(...)` tùy hợp đồng. Không gọi `captor.getValue()` trong kịch bản không có dữ liệu được capture.

## 5. Hai cách tạo captor: `@Captor` và `forClass(...)`

### Cách 1 — Annotation

```java
@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {
    @Captor
    ArgumentCaptor<EmailCommand> commandCaptor;
}
```

`MockitoExtension` khởi tạo các trường `@Mock` và `@Captor` theo vòng đời test. Trường `commandCaptor` có sẵn khi phương thức test chạy. Nếu không dùng extension, phải khởi tạo annotations bằng cơ chế tương ứng như `MockitoAnnotations.openMocks(this)` và đóng resource đúng cách; không nên kết hợp hai cách khởi tạo trùng lặp.

`@Captor` đặc biệt tiện với kiểu generic như `ArgumentCaptor<List<String>>`, nơi thông tin generic khó biểu đạt gọn bằng `Class<List<String>>` ở runtime.

### Cách 2 — Tạo cục bộ bằng `forClass(...)`

Khi chỉ cần captor trong một test:

```java
ArgumentCaptor<EmailCommand> captor =
        ArgumentCaptor.forClass(EmailCommand.class);

verify(emailGateway).send(captor.capture());
EmailCommand actual = captor.getValue();
assertEquals("welcome-v1", actual.templateCode());
```

Đây là cách viết **thay thế** đoạn capture trong test đầu, không phải phần bổ sung chạy lại `verify(...)`. Lợi ích là phạm vi sử dụng nhỏ, dễ thấy test đang quan sát đối số nào. Cả hai cách đều sử dụng cùng cơ chế capture của Mockito.

## 6. `getValue()` khác `getAllValues()` như thế nào?

| Phương thức | Dữ liệu nhận được | Khi dùng |
| --- | --- | --- |
| `captor.getValue()` | Đối số được capture **sau cùng** | Khi chỉ có một invocation phù hợp, hoặc cố ý quan tâm lần cuối |
| `captor.getAllValues()` | Danh sách các đối số đã capture | Khi cần kiểm tra nhiều lần gọi hoặc thứ tự dữ liệu |

Ví dụ nếu gateway nhận hai command cho `U-42` và `U-43`:

```java
verify(emailGateway, times(2)).send(commandCaptor.capture());

List<EmailCommand> captured = commandCaptor.getAllValues();
assertEquals(2, captured.size());
assertEquals("U-42", captured.get(0).variables().get("userId"));
assertEquals("U-43", captured.get(1).variables().get("userId"));
```

Captor được dùng trong ***một*** verification có `times(2)` sau khi hai invocation đã xảy ra. Khi `getAllValues()` được kiểm tra theo thứ tự, thứ tự gửi phải thực sự thuộc hợp đồng; nếu hệ thống cho phép gửi bất kỳ thứ tự nào, nên kiểm tra tập giá trị thay vì khóa test vào `captured.get(0)`.

**Lưu ý varargs:** Với phương thức có tham số `String...`, cơ chế capture từng phần tử so với cả mảng có đặc điểm theo phiên bản Mockito, nhất là từ Mockito 5. Nếu điều cần kiểm tra là **cả mảng varargs**, hãy chủ động dùng `ArgumentCaptor<String[]>` và kiểm tra bằng `assertArrayEquals(...)` thay vì suy đoán kết quả captor của từng `String` sẽ tương đương. Bài hiện tại tập trung vào đối số object thông thường.

## 7. Khi nào captor tốt hơn `eq(...)` hoặc `argThat(...)`?

### 7.1. `eq(...)`: tốt khi object có value equality

Nếu payload là một Java `record`, hoặc class đã triển khai `equals/hashCode` theo giá trị, và yêu cầu là **toàn bộ object phải bằng kỳ vọng**, cách sau thường ngắn và rõ hơn captor:

```java
verify(auditGateway).record(
        new AuditEvent("U-42", "WELCOME_EMAIL_SENT"));
```

Đoạn này giả sử `AuditEvent` là một `record` và `auditGateway.record(AuditEvent)` nhận đúng loại đó. Khi ấy Mockito sử dụng `equals(...)` của đối số. **Không cần captor chỉ để đọc lại hai trường đã thể hiện ngay trong kỳ vọng.**

Với `EmailCommand` của bài, class không có value equality. Hai object mới tạo với trường giống nhau không bằng nhau theo mặc định, nên:

```java
// Không phù hợp với EmailCommand hiện tại: mỗi "new" tạo instance khác.
verify(emailGateway).send(new EmailCommand(
        "lan@example.test",
        "Chào mừng bạn",
        "welcome-v1",
        Map.of("userId", "U-42")));
```

sẽ không phải là một cách so sánh giá trị tin cậy nếu chưa định nghĩa `equals` cho class. Có thể chọn captor hoặc cân nhắc thiết kế DTO theo value semantics.

### 7.2. `argThat(...)`: tốt cho điều kiện ngắn

Nếu chỉ yêu cầu email đích và template phù hợp, có thể viết:

```java
verify(emailGateway).send(
        argThat((EmailCommand command) ->
                command != null
                        && "lan@example.test".equals(command.to())
                        && "welcome-v1".equals(command.templateCode())));
```

Ví dụ cần `import static org.mockito.ArgumentMatchers.argThat;`. Một matcher ngắn mô tả điều kiện đủ thì ổn; nhưng nếu kiểm tra sáu, bảy field, thông báo lỗi khi `argThat` không khớp thường kém trực quan hơn chuỗi `assertEquals` trên object thực tế.

Captor cũng có ích khi ta muốn kiểm tra **nhiều mặt độc lập** của một command: email, template, biến cá nhân hóa, số phần tử, thứ tự, thậm chí dữ liệu không được để lộ. Nó cho phép assertion có thông báo thất bại rõ và dễ bảo trì.

### 7.3. `any(...)`: đủ khi nội dung hoàn toàn không quan trọng

```java
verify(emailGateway).send(any(EmailCommand.class));
```

Lệnh này phù hợp nếu hợp đồng **chỉ đòi** phải gửi một command hợp lệ theo kiểu dữ liệu, còn nội dung được bảo đảm tại nơi khác. Tuy nhiên, trong kịch bản người dùng cần nhận **đúng email**, `any(...)` có thể bỏ lọt lỗi thật. Quy tắc lựa chọn:

**Kiểm tra đúng những trường mà nghiệp vụ quan tâm — không ít hơn, cũng không nhiều hơn.**

## 8. Captor hoạt động với `void`, nhưng không tạo side effect

`EmailGateway.send(...)` trả `void`. Ta **không cần stub** một mock `void` để nó chấp nhận lời gọi: mặc định Mockito không làm gì khi phương thức `void` được gọi.

Do đó, phần sau đủ để test dữ liệu gửi đi:

```java
service.sendWelcome("U-42");  // Act, sau khi đã stub UserDirectory.
verify(emailGateway).send(commandCaptor.capture());
```

Captor không có quan hệ bắt buộc với `when(...).thenReturn(...)`. Ta chỉ stub `UserDirectory` vì nó cung cấp đầu vào cho SUT. Nếu `send(...)` thật phải ném lỗi để kiểm tra nhánh thất bại, có thể dùng `doThrow(...).when(emailGateway).send(...)` trong một **test khác**; điều đó là cấu hình ngoại lệ, khác vai trò của captor.

Không nên dùng `captor.capture()` chủ yếu trong ***stubbing*** để lấy đối số:

```java
// Không nên dùng như cách chính để bắt payload của SUT.
when(dependency.someQuery(captor.capture())).thenReturn(result);
```

Việc bắt đối số trong verification sau Act giúp tách biệt **dữ liệu được chuẩn bị** với **điều thực sự đã xảy ra**. Nó cũng làm thông báo lỗi rõ ràng khi phương thức mong đợi không được gọi.

## 9. Những giới hạn quan trọng của ArgumentCaptor

### 9.1. Captor không chứng minh nội dung đúng nếu quên assert

```java
verify(emailGateway).send(commandCaptor.capture());
// Không có assert nào trên commandCaptor.getValue().
```

Test trên chỉ chứng minh đã gọi `send(...)`. Dù SUT tạo command sai người nhận, test vẫn có thể xanh. **Thu thập đối số là bước trung gian; assertion mới bảo đảm hợp đồng nội dung.**

### 9.2. Captor giữ tham chiếu, không tự snapshot object mutable

Mockito ghi nhận object được truyền khi invocation xảy ra; **captor không tự clone sâu** mọi object. Nếu SUT gửi một object có thể thay đổi, rồi sửa nó sau lời gọi, các assertion đọc lại cùng tham chiếu có thể quan sát **trạng thái mới**, không nhất thiết là trạng thái chính xác tại thời điểm gửi.

Ví dụ minh họa rủi ro:

```java
List<String> recipients = new ArrayList<>();
recipients.add("lan@example.test");
gateway.sendTo(recipients);  // Mock ghi nhận tham chiếu danh sách.
recipients.clear();          // SUT thay đổi cùng danh sách.
```

Đoạn code giả sử `gateway.sendTo(List<String>)` và có import `List`/`ArrayList`. Nếu captor đọc lại danh sách sau khi SUT trả về, nó có thể thấy danh sách rỗng. Khi cần bảo vệ dữ liệu gửi đi, ưu tiên **payload bất biến**, bản sao phòng vệ (như `List.copyOf(...)`) hoặc thiết kế test đánh giá tại thời điểm invocation phù hợp. Trong ví dụ chính, `EmailCommand` bất biến và chứa `Map.copyOf` nên tránh được loại lỗi này.

### 9.3. Không có lời gọi thì verification phải thất bại

Nếu SUT không gọi gateway:

```java
verify(emailGateway).send(commandCaptor.capture());
```

sẽ thất bại với lỗi Mockito mong đợi invocation. Đừng dùng `getValue()` trước khi verification bắt được một đối số; thông thường Mockito sẽ báo không có argument nào đã được capture. Nếu hợp đồng là **không gọi gateway**, hãy viết `verifyNoInteractions(emailGateway)` hoặc `verify(emailGateway, never()).send(...)` thay vì cố dùng captor.

### 9.4. Captor phải ở đúng ranh giới của SUT

Nếu SUT được tạo với một instance `EmailGateway` khác với mock dùng trong `verify(...)`, không có lời gọi nào để bắt. Hãy dùng **constructor injection**, giữ cùng instance mock trong SUT và trong verification. Tránh tạo collaborator thật bằng `new` bên trong phương thức cần kiểm thử nếu muốn cô lập và quan sát tương tác.

### 9.5. Test bất đồng bộ cần xác định thời điểm quan sát

Nếu SUT gửi email qua hàng đợi bất đồng bộ, `verify(...)` gọi ngay sau Act có thể chạy **trước khi** tác vụ gửi thực sự xảy ra. Cần một cách đồng bộ hóa phù hợp, ví dụ hoàn tất `CompletableFuture` hoặc chạy executor được kiểm soát trong test. Không nên vá test bằng `Thread.sleep(...)` cố định. Captor không thay thế cơ chế chờ kết quả trong bài toán bất đồng bộ.

## 10. Những sai lầm phổ biến và cách sửa

| Triệu chứng hoặc cách viết | Vì sao chưa đúng | Cách cải thiện |
| --- | --- | --- |
| Chỉ `verify(emailGateway).send(any())` | Có lời gọi, nhưng payload có thể sai | Capture và assert các trường quan trọng |
| Gọi `getValue()` trước khi SUT chạy | Chưa có lời gọi hoặc đối số nào được capture | Act → verify với `capture()` → `getValue()` |
| Dùng `eq(new EmailCommand(...))` dù DTO không có `equals` | So sánh danh tính object, không so sánh trường | Dùng captor, `argThat` hoặc value object đúng nghĩa |
| Chỉ capture mà không assert | Chỉ xác minh số lần gọi | Assert email, template và biến nghiệp vụ |
| Hai lần gửi nhưng `verify(gateway).send(captor.capture())` | `verify` mặc định đòi **một** lần nên thất bại | `times(2)`, `getAllValues()` |
| Dùng `getValue()` để kiểm tra tất cả các lần gửi | Chỉ trả đối số capture cuối cùng | Dùng `getAllValues()` và so sánh từng phần |
| Dùng captor trên dependency sai instance | Mock không nhận lời gọi của SUT | Truyền đúng mock qua constructor |
| DTO thay đổi sau khi gửi | Captor thấy object bị mutate vì cùng tham chiếu | Payload immutable hoặc defensive copy |
| Kiểm tra thêm mọi trường, thứ tự gọi nội bộ | Test quá gắn vào implementation | Chỉ assert hợp đồng người dùng có thể quan sát |
| Thêm stub thừa chỉ để capture một lệnh `void` | Captor hoạt động ở verification, không cần stub `void` | Dùng `verify(...).send(captor.capture())` sau Act |

## 11. Bài tập thực hành

1. **Bắt lỗi người nhận:** Trong `WelcomeEmailService`, cố tình sửa command để dùng `"wrong@example.test"`. Test chỉ dùng `any(EmailCommand.class)` có phát hiện không? Test dùng captor và `assertEquals` cho `to()` phải có kết quả gì?
2. **Kiểm tra template:** Tạo test mà dịch vụ dùng nhầm template `welcome-v2`. Sử dụng captor để kiểm tra `templateCode()` và giải thích vì sao không cần verify một lời gọi nội bộ nào khác.
3. **Nhiều lời gửi:** Gọi `sendWelcome("U-42")` và `sendWelcome("U-43")`, sau đó dùng `times(2)` và `getAllValues()`. Viết assertion cho đúng địa chỉ và `userId` của mỗi command.
4. **So sánh các kỹ thuật:** Viết lại một test bằng `argThat(...)` chỉ kiểm tra `to()` và `templateCode()`. So sánh mức rõ ràng của thông báo lỗi với captor và nhiều `assertEquals`.
5. **Không gửi:** Khi `UserDirectory` trả `Optional.empty()`, kiểm tra `false` và `verifyNoInteractions(emailGateway)`. Vì sao captor không cần xuất hiện?
6. **Đối tượng mutable:** Giả sử `EmailCommand` cho phép thay đổi `variables` sau khi gửi. Thảo luận cách dữ liệu capture có thể khác thời điểm gọi và chọn giải pháp bất biến/copy.

### Checklist tự đánh giá

- [ ] Tôi hiểu captor quan sát **đối số của invocation đã xảy ra**, không tạo invocation mới.
- [ ] Tôi gọi **SUT thật** trước khi dùng `verify(...).capture()`.
- [ ] Tôi hiểu khác nhau giữa `@Captor` và `ArgumentCaptor.forClass(...)`.
- [ ] Tôi biết `getValue()` là giá trị capture cuối cùng và `getAllValues()` dùng khi có nhiều lời gọi.
- [ ] Tôi thực hiện assertion trên dữ liệu đã capture, không dừng ở bước thu thập.
- [ ] Tôi chọn captor khi dữ liệu gửi đi thuộc hợp đồng, không khi `eq(...)` đơn giản đã đủ.
- [ ] Tôi không nhầm stubbing với verification và không thêm `verify(...)` không cần thiết.
- [ ] Tôi đã cân nhắc object mutable, null, số lần gọi và thời điểm kiểm tra bất đồng bộ.

**Ghi nhớ:** `ArgumentCaptor` có ích **sau khi SUT đã thực hiện lời gọi** đến mock: nó giúp lấy **đúng object mà SUT thực sự gửi**, để kiểm tra các trường quan trọng bằng assertion tường minh. Dùng captor cùng `verify(...)` khi payload ở ranh giới là một phần hợp đồng nghiệp vụ, tránh lạm dụng để soi mọi bước cài đặt nội bộ. Một test đáng tin cần vừa cô lập được phụ thuộc, vừa kiểm tra đầu ra hoặc tác động có ý nghĩa mà vẫn bền vững trước refactor.
