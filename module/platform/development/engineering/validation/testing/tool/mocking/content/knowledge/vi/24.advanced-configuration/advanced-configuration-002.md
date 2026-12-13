# RETURNS_SELF cho API dạng builder

> **Chương:** Cấu hình nâng cao. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học hướng dẫn sử dụng `Answers.RETURNS_SELF` để tạo Mockito mock cho **API dạng fluent builder** trong unit test Java. Người học sẽ hiểu vì sao các lời gọi `builder.recipient(...).subject(...).body(...)` có thể nối chuỗi trên **cùng một mock**, cách stub phương thức kết thúc `build()`, cách kiểm chứng đối số bằng `verify`/`ArgumentCaptor` và khi nào nên dùng **builder thật** thay vì mock. Nội dung đặt trong bối cảnh cô lập dependency với mock, stub, fake và spy mà không khóa test vào chi tiết triển khai.

## 1. Vấn đề: mock thông thường làm đứt chuỗi builder

Một builder cho phép gọi liên tiếp những phương thức cấu hình mà mỗi phương thức trả về chính đối tượng builder:

```java
EmailRequest request = factory.newDraft()
        .recipient("alice@example.test")
        .subject("Chào mừng")
        .body("Xin chào Alice")
        .trackingId("REQ-1")
        .build();
```

Ở đây, `recipient(...)`, `subject(...)`, `body(...)` và `trackingId(...)` đều trả về kiểu `EmailDraft`. Chúng tạo ra API *fluent*: mỗi bước trả về đối tượng để tiếp tục gọi bước tiếp theo. Lời gọi cuối `build()` lại trả về **`EmailRequest`**, không phải builder.

Nếu ta tạo mock theo cách mặc định:

```java
EmailDraft draft = mock(EmailDraft.class);

EmailDraft next = draft.recipient("alice@example.test");
// Với mock thông thường, method trả reference chưa stub
// thường trả null. Chuỗi sẽ dừng ở bước kế tiếp.
```

Code production có thể nhận `NullPointerException` khi tiếp tục `.subject(...)`. Để chuỗi hoạt động, một cách thủ công là viết stubbing cho **từng setter**:

```java
when(draft.recipient("alice@example.test")).thenReturn(draft);
when(draft.subject("Chào mừng")).thenReturn(draft);
when(draft.body("Xin chào Alice")).thenReturn(draft);
when(draft.trackingId("REQ-1")).thenReturn(draft);
```

Cách đó dài, lặp lại, phụ thuộc nhiều literal và dễ bỏ sót. Mockito cung cấp `Answers.RETURNS_SELF` để giải quyết đúng kiểu API này.

**Mục tiêu của `RETURNS_SELF`:** với phương thức trả về kiểu tương thích với chính mock đang gọi, Mockito có thể trả về **chính mock đó theo mặc định**, không cần cấu hình từng fluent setter.

## 2. RETURNS_SELF là Answer, không phải một loại builder thật

Trong Mockito, một `Answer` xác định cách mock phản hồi với lời gọi **chưa được stub cụ thể**. Khi tạo mock với `RETURNS_SELF`:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);
```

các method fluent trả về builder có thể nối tiếp nhau:

```java
EmailDraft afterChain = draft
        .recipient("alice@example.test")
        .subject("Chào mừng")
        .body("Xin chào Alice")
        .trackingId("REQ-1");

assertSame(draft, afterChain);
```

`assertSame` là assertion của JUnit Jupiter; hai biến cùng tham chiếu **đúng một mock**. Đó là điểm khác với một API có nhiều builder stage hoặc đối tượng mới ở mỗi bước.

**Cơ chế cốt lõi:**

- Khi kiểu trả về của phương thức **tương thích với mock đang gọi** (điển hình là chính interface/class builder), mặc định Mockito trả về cùng mock.
- Khi phương thức trả về kiểu **không tương thích**, `RETURNS_SELF` không thể biến mock builder thành kiểu khác; kết quả đi theo default answer thích hợp của Mockito. Một method trả object như `EmailRequest build()` trong ví dụ sẽ trả `null` nếu không được stub.
- Không có phương thức thật nào của builder được chạy chỉ vì dùng `RETURNS_SELF`.
- Không có trạng thái recipient, subject, body hay tracking ID nào được tự động lưu lại bởi mock.

Nói cách khác: **RETURNS_SELF làm cho chuỗi gọi được, không làm cho builder tính toán đúng.**

### Bảng phản hồi mặc định dễ nhớ

Giả sử mock có các phương thức:

| Phương thức | Kiểu trả về | Khi dùng RETURNS_SELF và chưa stub |
| --- | --- | --- |
| `EmailDraft recipient(String value)` | `EmailDraft` | Trả cùng mock draft. |
| `EmailDraft subject(String value)` | `EmailDraft` | Trả cùng mock draft. |
| `EmailDraft body(String value)` | `EmailDraft` | Trả cùng mock draft. |
| `EmailDraft trackingId(String value)` | `EmailDraft` | Trả cùng mock draft. |
| `EmailRequest build()` | `EmailRequest` | Không tự tạo email request; trong ví dụ trả `null`. |
| `boolean isReady()` | `boolean` | Không chạy logic readiness; mặc định thường `false`. |
| `String preview()` | `String` | Không tạo preview từ state; mặc định thường `null`. |

Đừng hiểu tên `RETURNS_SELF` thành “mọi method đều trả `this`”. Một method không thể trả builder mock khi chữ ký Java yêu cầu một kiểu không tương thích như `EmailRequest` hoặc `boolean`.

## 3. Ba cú pháp tạo mock builder có RETURNS_SELF

Mockito hỗ trợ vài cách khai báo cùng ý tưởng.

### 3.1. Truyền default Answer khi gọi mock

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);
```

Đây thường là cú pháp ngắn nhất khi tạo mock ngay trong một test.

### 3.2. Cấu hình mock qua MockSettings

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

EmailDraft draft = mock(
        EmailDraft.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF)
);
```

`withSettings()` hữu ích khi test còn cần đặt tên mock hoặc các mock settings được hỗ trợ khác. Không nên dùng settings phức tạp nếu chỉ cần một default answer đơn giản.

### 3.3. Annotation @Mock với MockitoExtension

```java
import org.mockito.Answers;
import org.mockito.Mock;

@Mock(answer = Answers.RETURNS_SELF)
EmailDraft draft;
```

Đoạn trên là **field bên trong test class** có `@ExtendWith(MockitoExtension.class)` hoặc một cơ chế khởi tạo annotation Mockito tương ứng. `@Mock` là annotation của Mockito; JUnit Jupiter không tự khởi tạo field này nếu thiếu phần tích hợp.

| Cách khai báo | Ưu điểm | Phù hợp |
| --- | --- | --- |
| `mock(Type.class, Answers.RETURNS_SELF)` | Ngắn, thấy rõ trong test | Một mock builder cục bộ |
| `withSettings().defaultAnswer(...)` | Có thể kết hợp mock settings khác | Mock cần cấu hình nâng cao |
| `@Mock(answer = Answers.RETURNS_SELF)` | Hợp với vòng đời MockitoExtension | Nhiều test dùng builder mock và annotation |

**Không bật RETURNS_SELF trên mọi mock.** Một `PaymentGateway`, `EmailGateway` hoặc `Repository` bình thường thường cần default behavior tiêu chuẩn, không cần trả chính mock cho các API không mang ý nghĩa fluent.

## 4. Ví dụ production Java 17: service dùng builder của collaborator

Ta xây dựng `WelcomeEmailService` để gửi email chào mừng. Service thực hiện những việc có ý nghĩa nghiệp vụ:

1. Từ chối lệnh không hợp lệ trước khi gọi dependency.
2. Chuẩn hóa email và mã theo dõi.
3. Tạo draft từ factory.
4. Thiết lập recipient, subject, body và tracking ID qua fluent API.
5. Gọi `build()` để tạo request rồi gửi tới gateway.
6. Trả request để caller có thể kiểm tra kết quả.

Trong unit test, builder factory và gateway là ranh giới cần cô lập. **SUT là WelcomeEmailService thật**.

Đặt file `src/main/java/training/fluentself/WelcomeEmailService.java`:

```java
package training.fluentself;

import java.util.Objects;

record WelcomeCommand(String email, String displayName, String requestId) {}

record EmailRequest(
        String recipient,
        String subject,
        String body,
        String trackingId
) {}

interface EmailDraft {
    EmailDraft recipient(String value);
    EmailDraft subject(String value);
    EmailDraft body(String value);
    EmailDraft trackingId(String value);
    EmailRequest build();
}

@FunctionalInterface
interface EmailDraftFactory {
    EmailDraft newDraft();
}

interface EmailGateway {
    void send(EmailRequest request);
}

public final class WelcomeEmailService {
    private final EmailDraftFactory factory;
    private final EmailGateway gateway;

    public WelcomeEmailService(
            EmailDraftFactory factory,
            EmailGateway gateway
    ) {
        this.factory = Objects.requireNonNull(factory, "factory");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public EmailRequest sendWelcome(WelcomeCommand command) {
        validate(command);

        // Đây là code THẬT của SUT; draft và gateway sẽ được thay
        // bằng Mockito mock khi test service.
        EmailDraft draft = Objects.requireNonNull(
                factory.newDraft(), "Draft factory returned null"
        );

        EmailRequest request = draft
                .recipient(command.email().trim())
                .subject("Chào mừng")
                .body("Xin chào " + command.displayName().trim())
                .trackingId(command.requestId().trim())
                .build();

        if (request == null) {
            throw new IllegalStateException(
                    "Draft builder did not produce an EmailRequest"
            );
        }

        gateway.send(request);
        return request;
    }

    private void validate(WelcomeCommand command) {
        if (command == null
                || command.email() == null || command.email().isBlank()
                || command.displayName() == null
                || command.displayName().isBlank()
                || command.requestId() == null
                || command.requestId().isBlank()) {
            throw new IllegalArgumentException("Invalid welcome command");
        }
    }
}
```

Đây là ví dụ mã nguồn gộp một `public` class với các interface/record package-private trong cùng file, hợp lệ với Java 17. Trong ứng dụng thực, có thể tách chúng thành file riêng. `EmailDraft` là abstraction của **collaborator tạo request**, không phải lớp đang cần kiểm tra thuật toán của builder.

Không có HTTP thật trong `EmailGateway` ở ví dụ; test chỉ dùng mock để quan sát lệnh `send`. Khi kiểm tra adapter gửi email thật hoặc implementation của builder thật, cần test riêng ở đúng tầng.

## 5. Unit test đầy đủ: mock builder với RETURNS_SELF

Đặt file `src/test/java/training/fluentself/WelcomeEmailServiceTest.java`. Dùng JUnit Jupiter và `mockito-junit-jupiter`:

```java
package training.fluentself;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class WelcomeEmailServiceTest {

    @Mock
    EmailDraftFactory factory;

    @Mock
    EmailGateway gateway;

    // Annotation của Mockito, không phải JUnit:
    @Mock(answer = Answers.RETURNS_SELF)
    EmailDraft draft;

    private WelcomeEmailService sut;

    @BeforeEach
    void setUp() {
        // Chỉ dựng SUT thật; không đặt stubbing dùng chung
        // vì test validation không cần gọi collaborator.
        sut = new WelcomeEmailService(factory, gateway);
    }

    @Test
    void taoDraftFluentVaGuiEmailChaoMung() {
        WelcomeCommand command = new WelcomeCommand(
                " alice@example.test ", " Alice ", " REQ-1 "
        );
        EmailRequest expected = new EmailRequest(
                "alice@example.test",
                "Chào mừng",
                "Xin chào Alice",
                "REQ-1"
        );

        // Given: factory trả về mock builder; build là terminal method.
        when(factory.newDraft()).thenReturn(draft);
        when(draft.build()).thenReturn(expected);

        // When: code SUT thật thực hiện toàn bộ chuỗi.
        EmailRequest actual = sut.sendWelcome(command);

        // Then: assert kết quả và side effect có ý nghĩa.
        assertEquals(expected, actual);
        verify(gateway).send(expected);

        // Builder mock có nhận các trường SUT yêu cầu không?
        verify(draft).recipient("alice@example.test");
        verify(draft).subject("Chào mừng");
        verify(draft).body("Xin chào Alice");
        verify(draft).trackingId("REQ-1");
    }

    @Test
    void commandKhongHopLeKhongTaoDraftHayGuiEmail() {
        WelcomeCommand command =
                new WelcomeCommand(" ", "Alice", "REQ-2");

        assertThrows(IllegalArgumentException.class,
                () -> sut.sendWelcome(command));

        verifyNoInteractions(factory, draft, gateway);
    }

    @Test
    void buildChuaStubThiKhongGuiRequestNull() {
        WelcomeCommand command = new WelcomeCommand(
                "bob@example.test", "Bob", "REQ-3"
        );
        when(factory.newDraft()).thenReturn(draft);

        // Không stub draft.build(). RETURNS_SELF không tạo EmailRequest.
        assertThrows(IllegalStateException.class,
                () -> sut.sendWelcome(command));

        verifyNoInteractions(gateway);
    }
}
```

**Giải thích những bước quan trọng:**

- `@ExtendWith(MockitoExtension.class)` kết nối vòng đời annotation Mockito với test JUnit Jupiter.
- `@Mock EmailDraftFactory` và `@Mock EmailGateway` dùng default answer bình thường.
- **Chỉ `EmailDraft`** có `@Mock(answer = Answers.RETURNS_SELF)`.
- `when(factory.newDraft()).thenReturn(draft)` đưa đúng mock vào luồng SUT. Nếu thiếu, mock factory mặc định trả `null` và service dừng ngay ở `requireNonNull`.
- `when(draft.build()).thenReturn(expected)` rất quan trọng: `build()` trả `EmailRequest`, không phải `EmailDraft`. `RETURNS_SELF` không tự tạo request.
- Khi service chạy `draft.recipient(...).subject(...).body(...).trackingId(...)`, các bước chưa stub đều quay về **cùng draft mock**.
- `verify(draft)...` xác minh các giá trị cụ thể mà SUT đưa vào builder. `verify(gateway).send(expected)` xác minh lệnh gửi.
- Test đầu vào sai không cần stub gì, nên không tạo unused stubs trong `@BeforeEach`.

### Lưu ý: test mock builder chưa kiểm tra logic build thật

Ở test thành công, `expected` đến từ `thenReturn(expected)`. Vì vậy assertion `assertEquals(expected, actual)` **không chứng minh implementation thật của `EmailDraft.build()` đã ghép các field đúng**.

Giá trị của test này nằm ở chỗ **WelcomeEmailService gọi đúng fluent methods với đúng dữ liệu và gửi request nó nhận được**. Nó kiểm tra orchestration và ranh giới tương tác.

Để phát hiện bug trong **builder implementation**, phải cho builder thật chạy (mục 8) hoặc có unit test riêng cho implementation đó. Không được diễn giải “test xanh với RETURNS_SELF” là “email request thật đã được lắp ghép đúng”.

## 6. Minh họa trực tiếp identity: fluent methods trả cùng mock

Ví dụ ngắn không cần Spring, không cần `MockitoExtension`:

```java
package training.fluentself;

import org.junit.jupiter.api.Test;
import org.mockito.Answers;

import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.mock;

class ReturnsSelfMechanismTest {

    @Test
    void fluentSetterTroVeChinhMockBuilder() {
        EmailDraft draft = mock(
                EmailDraft.class, Answers.RETURNS_SELF
        );

        EmailDraft afterChain = draft
                .recipient("alice@example.test")
                .subject("Chào mừng")
                .body("Xin chào Alice")
                .trackingId("REQ-1");

        assertSame(draft, afterChain);

        // build trả EmailRequest, không tương thích với EmailDraft.
        // Vì chưa stub, default response trong ví dụ này là null.
        assertNull(draft.build());
    }
}
```

**Lưu ý:** `assertSame` so sánh identity, khác `assertEquals` so sánh bằng `equals`. Nếu một API fluent thực sự trả về bản builder mới bất biến sau mỗi bước, `RETURNS_SELF` không mô phỏng semantics đó; test mock có thể che bug liên quan tới immutable chain.

Không dùng `verifyNoMoreInteractions(draft)` chỉ để xác nhận ví dụ: mục tiêu bài này là hiểu cơ chế trả về chính mock, không đóng băng mọi invocation.

## 7. Các phương thức terminal cần stubbing riêng

Một chuỗi builder thường gồm hai loại phương thức:

- **Fluent configuration:** trả builder, ví dụ `recipient`, `subject`, `body`.
- **Terminal operation:** trả kết quả khác, ví dụ `EmailRequest build()`, `Response execute()`, `String render()` hoặc `void send()`.

`RETURNS_SELF` chủ yếu hỗ trợ nhóm thứ nhất. Nhóm thứ hai phải được xử lý theo contract của test.

### 7.1. Terminal build trả object

```java
EmailDraft draft = mock(EmailDraft.class, Answers.RETURNS_SELF);

EmailRequest expected = new EmailRequest(
        "alice@example.test", "Chào mừng", "Xin chào Alice", "REQ-1"
);
when(draft.build()).thenReturn(expected);
```

Khi SUT chạy chuỗi và tới `build()`, nó nhận `expected`. Trong test orchestration, đây là một stub hợp lý; trong test builder implementation, đây là một cách **bỏ qua chính thuật toán cần kiểm tra**.

### 7.2. Terminal ném ngoại lệ

Muốn kiểm tra service không gửi email nếu `build()` thất bại:

```java
@Test
void buildLoiThiGatewayKhongDuocGoi() {
    WelcomeCommand command = new WelcomeCommand(
            "alice@example.test", "Alice", "REQ-ERR"
    );
    when(factory.newDraft()).thenReturn(draft);
    when(draft.build()).thenThrow(
            new IllegalStateException("Invalid draft")
    );

    assertThrows(IllegalStateException.class,
            () -> sut.sendWelcome(command));

    verifyNoInteractions(gateway);
}
```

Đây là method bổ sung trong class `WelcomeEmailServiceTest` ở mục 5, dùng các import đã có. `thenThrow` thuộc Mockito, còn `assertThrows` thuộc JUnit Jupiter.

### 7.3. Terminal là void

Nếu builder có `void send()` làm thao tác cuối thay vì `build()`, không thể viết `when(builder.send()).thenReturn(...)` vì biểu thức `void` không trả giá trị. Mockito mặc định không làm gì với void method của mock; có thể dùng `doThrow(...).when(builder).send()` để mô phỏng lỗi hoặc `verify(builder).send()` để kiểm tra tác dụng phụ theo hợp đồng.

**Quan trọng:** `RETURNS_SELF` không làm method void trả lại builder. Chữ ký Java quyết định lời gọi nào có thể nối chuỗi.

## 8. Khi cần kiểm tra dữ liệu thật, dùng builder thật

`RETURNS_SELF` rất tiện cho test orchestration, nhưng nhiều builder là một lớp thuần, chạy nhanh và không có I/O. Trong trường hợp đó, **lớp triển khai thật** thường dễ kiểm thử hơn mock.

Ta tạo một implementation nhỏ của `EmailDraft`. Đặt `src/test/java/training/fluentself/InMemoryEmailDraft.java` cho ví dụ (đây là nguồn **minh họa trong bài học**, không yêu cầu worker tạo file này trong dự án):

```java
package training.fluentself;

final class InMemoryEmailDraft implements EmailDraft {
    private String recipient;
    private String subject;
    private String body;
    private String trackingId;

    @Override
    public EmailDraft recipient(String value) {
        recipient = value;
        return this;
    }

    @Override
    public EmailDraft subject(String value) {
        subject = value;
        return this;
    }

    @Override
    public EmailDraft body(String value) {
        body = value;
        return this;
    }

    @Override
    public EmailDraft trackingId(String value) {
        trackingId = value;
        return this;
    }

    @Override
    public EmailRequest build() {
        if (recipient == null || recipient.isBlank()
                || subject == null || subject.isBlank()
                || body == null || body.isBlank()
                || trackingId == null || trackingId.isBlank()) {
            throw new IllegalStateException("Incomplete email draft");
        }
        return new EmailRequest(
                recipient, subject, body, trackingId
        );
    }
}
```

Vì `EmailDraftFactory` là functional interface, một method reference có thể tạo builder mới thật cho mỗi lần gọi:

```java
package training.fluentself;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class WelcomeEmailWithRealDraftTest {

    @Test
    void serviceTaoRequestTuBuilderThat() {
        EmailDraftFactory factory = InMemoryEmailDraft::new;
        EmailGateway gateway = mock(EmailGateway.class);
        WelcomeEmailService sut =
                new WelcomeEmailService(factory, gateway);

        WelcomeCommand command = new WelcomeCommand(
                " alice@example.test ", " Alice ", " REQ-9 "
        );

        EmailRequest expected = new EmailRequest(
                "alice@example.test",
                "Chào mừng",
                "Xin chào Alice",
                "REQ-9"
        );

        EmailRequest actual = sut.sendWelcome(command);

        // Request thực sự được builder tạo từ các setter đã gọi.
        assertEquals(expected, actual);
        verify(gateway).send(expected);
    }
}
```

Ở đây không có mock builder; các setter và `build` chạy logic Java thật, nên test có khả năng phát hiện khi request bị lắp sai field. Chỉ `EmailGateway` là mock để ngăn gửi ra bên ngoài.

**Cách chọn hợp lý:**

- Builder thuần, đơn giản, không đụng I/O → **ưu tiên builder thật** khi test cần xác nhận request cuối.
- Builder thuộc SDK bên ngoài, tạo object khó hoặc có side effect → **mock builder với RETURNS_SELF** nếu test chỉ quan tâm orchestration.
- Có nhiều thao tác có trạng thái độc lập → cân nhắc **fake** dễ hiểu hơn một mock nhiều stub.
- Dùng `spy` builder thật chỉ khi có lý do cho partial mocking; spy có thể chạy phương thức thật và gây side effect, không phải lựa chọn mặc định.

## 9. Cấu hình RETURNS_SELF không biến mock thành spy hoặc fake

Các khái niệm rất dễ bị trộn lẫn:

| Cơ chế | Phương thức chưa stub | Có logic builder thật? | Có tự tích lũy state? |
| --- | --- | --- | --- |
| `mock(EmailDraft.class)` | Default answer của Mockito; fluent setter thường trả `null` | Không | Không |
| `mock(EmailDraft.class, RETURNS_SELF)` | Method trả về builder tương thích có thể trả **cùng mock** | Không | Không |
| `spy(new RealDraft())` | Thường gọi phương thức thật | Có | Có nếu builder thật có |
| `new InMemoryEmailDraft()` | Gọi implementation thật | Có | Có, theo code của implementation |
| Fake builder viết tay | Thực hiện logic giả lập được định nghĩa | Theo fake, có thể giản lược | Có thể có |

Cũng không nhầm `RETURNS_SELF` với `RETURNS_DEEP_STUBS`:

- `RETURNS_SELF` ưu tiên trả lại **cùng mock** cho những method có return type phù hợp với mock.
- `RETURNS_DEEP_STUBS` phục vụ chuỗi lời gọi qua **các object trả về ở nhiều tầng**; nó không diễn đạt rằng một builder bất biến hay fluent setter phải trả đúng một instance.

Ví dụ:

```java
EmailDraft fluent = mock(
        EmailDraft.class, Answers.RETURNS_SELF
);

// Mục tiêu của RETURNS_SELF là các bước sau vẫn gọi lên fluent:
EmailDraft next = fluent.recipient("a@example.test")
        .subject("Hello");

assertSame(fluent, next);
```

Không nên đổi sang `RETURNS_DEEP_STUBS` chỉ vì có dấu chấm nối tiếp. Trong builder thông thường, **điểm cần mô phỏng là cùng builder**, không phải một đồ thị mock lồng nhau.

## 10. Các giới hạn do chữ ký Java quyết định

`RETURNS_SELF` không phải phép màu cho mọi builder. Hãy đọc chữ ký API trước khi chọn default answer.

### 10.1. Fluent method phải trả kiểu tương thích

Nếu API là:

```java
interface EmailDraft {
    EmailDraft subject(String subject);
    EmailDraft body(String body);
    EmailRequest build();
}
```

thì setter trả `EmailDraft` có thể dùng `RETURNS_SELF`. Nhưng nếu setter trả một interface stage không được mock hiện tại triển khai, Mockito không thể trả mock đó dưới kiểu trả về yêu cầu.

### 10.2. Step builder có nhiều interface giai đoạn

Một builder có thể yêu cầu thứ tự:

```java
interface RecipientStage {
    SubjectStage recipient(String email);
}

interface SubjectStage {
    BuildStage subject(String value);
}

interface BuildStage {
    EmailRequest build();
}
```

Các phương thức chuyển **sang kiểu stage khác**, không nhất thiết tương thích với mock `RecipientStage`. `RETURNS_SELF` chỉ hữu ích nếu mock thực sự tương thích kiểu trả về. Với step builder như thế này:

- Dùng mock riêng cho từng stage và stub method trả về stage tiếp theo; hoặc
- Dùng implementation thật khi logic thuần, nếu mục tiêu cần kiểm tra chuỗi dựng object; hoặc
- Đưa một adapter/factory dễ inject vào SUT để test không phụ thuộc từng stage của SDK.

Đừng cố dùng `RETURNS_SELF` trên một mock `RecipientStage` rồi mặc định `recipient(...)` trả được `SubjectStage`; điều đó tùy thuộc quan hệ kiểu cụ thể.

### 10.3. Fluent API tạo object mới mỗi lần

Một số API “fluent” nhưng **immutable**: `withX(...)` trả về object mới, không phải `this`. Khi dùng `RETURNS_SELF`, test sẽ ép tất cả bước trả về cùng mock và có thể che lỗi liên quan việc truyền object mới.

Ví dụ conceptual:

```java
// Immutable builder thật có thể trả object mới:
EmailTemplate next = template.withSubject("Hello");

// Mock RETURNS_SELF không tự mô phỏng thay đổi state/identity.
```

Nếu contract quy định immutable behavior, hãy dùng object thật hoặc fake tương ứng. Chỉ dùng `RETURNS_SELF` khi việc trả về cùng builder là một mô hình giả lập phù hợp với kịch bản.

### 10.4. Generics và covariant return type

Những API `Builder<T extends Builder<T>>` hoặc các class con override setter bằng kiểu hẹp hơn có thể có chữ ký trả về ở bytecode khác với cảm nhận khi đọc generic Java. Mockito dựa trên kiểu trả về thực và khả năng tương thích với mock, không tự suy luận một mô hình fluent phức tạp cho mọi hierarchy.

Trước khi chuyển một API nhiều tầng/generic sang `RETURNS_SELF`, viết một kiểm tra nhỏ về identity và method terminal trên chính version Mockito/JDK của dự án. Nếu không tương thích, stub method chuyển bước một cách tường minh thay vì dùng matcher quá rộng hoặc tắt strictness.

## 11. Matcher, captor và verification trên builder mock

`RETURNS_SELF` chỉ thay default answer, **không thay quy tắc argument matcher hay verify**.

### 11.1. Verify đúng đối số có ý nghĩa

Với `WelcomeEmailService`, địa chỉ đã trim, tiêu đề, nội dung và tracking ID là những giá trị cần gửi. Có thể dùng:

```java
verify(draft).recipient("alice@example.test");
verify(draft).subject("Chào mừng");
verify(draft).body("Xin chào Alice");
verify(draft).trackingId("REQ-1");
```

Đây là verification trên mock builder, không phải assertion rằng `EmailRequest` thật đã chứa các giá trị đó. Nếu cần cả hai, sử dụng builder thật như mục 8.

### 11.2. Khi nào dùng anyString và eq?

Ví dụ một fluent method có hai tham số:

```java
interface MetadataDraft {
    MetadataDraft header(String name, String value);
}
```

Có thể stub một kết quả cho một method đặc biệt bằng matcher:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

MetadataDraft draft = mock(MetadataDraft.class, Answers.RETURNS_SELF);

when(draft.header(eq("X-Trace"), anyString()))
        .thenReturn(draft);
```

Tuy nhiên, **stubbing này không cần thiết nếu method header trả chính builder và không có hành vi khác**, bởi `RETURNS_SELF` đã làm điều đó mặc định. Đưa matcher vào chỉ để làm test dài hơn có thể tạo unused stubbing dưới strictness.

Nếu thật sự phải stub method có nhiều đối số, nhớ quy tắc: khi một đối số dùng matcher, các đối số còn lại của cùng lời gọi Mockito cũng phải dùng matcher (ví dụ `eq` cho literal). Không dùng `anyString()` để che lỗi giá trị mà contract cần kiểm tra.

### 11.3. ArgumentCaptor thu dữ liệu ở ranh giới

Nếu cần xem chính xác chuỗi mà SUT truyền cho `body(...)`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<String> bodyCaptor =
        ArgumentCaptor.forClass(String.class);

verify(draft).body(bodyCaptor.capture());
assertEquals("Xin chào Alice", bodyCaptor.getValue());
```

`ArgumentCaptor` chỉ thu **đối số của invocation thực tế**. Nó không lấy được trạng thái builder thật đã bị mock đi. Trong trường hợp một `String` kỳ vọng rõ ràng, `verify(draft).body("Xin chào Alice")` thường đơn giản hơn.

Nếu test dùng builder thật và chỉ mock `EmailGateway`, captor có thể kiểm tra `EmailRequest` đã hoàn thiện:

```java
ArgumentCaptor<EmailRequest> requestCaptor =
        ArgumentCaptor.forClass(EmailRequest.class);

verify(gateway).send(requestCaptor.capture());

EmailRequest request = requestCaptor.getValue();
assertEquals("alice@example.test", request.recipient());
assertEquals("REQ-9", request.trackingId());
```

Đoạn trên giả định đã chạy `WelcomeEmailService` với builder thật và gateway mock. Nếu `EmailRequest` là record có `equals` đầy đủ, `verify(gateway).send(expected)` cũng có thể đủ.

## 12. Kiểm thử tương tác vừa đủ, tránh làm test giòn

API builder thường có nhiều method cấu hình. Khi mock builder bằng `RETURNS_SELF`, ta dễ bị cuốn vào việc verify **mọi bước nội bộ**. Nhưng yêu cầu nghiệp vụ không nhất thiết quy định đúng thứ tự gọi getter, setter hay số lần gọi helper.

Ví dụ, SUT có thể refactor từ:

```java
draft.recipient(email)
        .subject(subject)
        .body(body)
        .trackingId(id);
```

sang:

```java
draft.trackingId(id)
        .recipient(email)
        .body(body)
        .subject(subject);
```

Nếu builder thật không có ràng buộc thứ tự, hai chuỗi có thể tạo cùng request. Một test dùng `InOrder` để khóa mọi setter sẽ fail dù hành vi công khai không đổi.

**Chỉ dùng `InOrder` khi thứ tự thật sự là contract**, chẳng hạn phương thức `sign()` chỉ được gọi sau khi tất cả field bắt buộc đã được gán, hoặc API SDK chính thức yêu cầu từng stage theo thứ tự.

Cân nhắc ba mức kiểm tra:

| Contract cần bảo vệ | Phương án thường rõ |
| --- | --- |
| SUT có gửi đúng request không? | Builder thật + `verify(gateway).send(expected)` |
| SUT có truyền đúng recipient vào API của SDK không? | Builder mock RETURNS_SELF + `verify(draft).recipient(expected)` |
| Một bước không được lặp lại vì tạo side effect? | `verify(draft, times(1)).specificCall(...)` nếu là yêu cầu thật |
| Một method tuyệt đối không được gọi ở nhánh lỗi? | `verify(draft, never()).method(...)` hoặc `verifyNoInteractions(...)` khi phù hợp |
| Tất cả interaction trên builder đều không được có thêm? | `verifyNoMoreInteractions(draft)` **chỉ** khi đây là hợp đồng, không phải mặc định |

**Đừng viết test chỉ để kiểm tra builder mock trả lại cùng mock** rồi kết luận email đã gửi đúng. `RETURNS_SELF` là cấu hình của test double, không phải bằng chứng của luồng nghiệp vụ.

## 13. Những lỗi phổ biến và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `NullPointerException` tại `.subject(...)` | Mock builder dùng default answer bình thường; `recipient(...)` trả `null` | Tạo builder mock với `RETURNS_SELF` hoặc stub fluent setter trả builder. |
| `draft.build()` trả `null` | Terminal return type không tương thích với mock; chưa stub | Stub `build()` hoặc dùng builder thật khi cần kiểm tra kết quả lắp ghép. |
| Test pass dù thiếu `body(...)` | `build()` được stub trả request cố định, không phụ thuộc setter | Verify dữ liệu đi vào builder hoặc dùng builder thật để kiểm tra request hoàn chỉnh. |
| `verify(draft).recipient(...)` báo không gọi | SUT dùng builder instance khác hoặc không đi tới nhánh đó | Kiểm tra `factory.newDraft()`, wiring và dữ liệu đầu vào. |
| `UnnecessaryStubbingException` | Stub từng setter thừa dù `RETURNS_SELF` đã trả cùng mock | Bỏ các stubbing không cần; chỉ stub factory và terminal response. |
| `PotentialStubbingProblem` | Lời gọi thực tế khác đối số đã stub trong strictness phù hợp | Xác minh contract và đối số thực tế; không mở rộng matcher vô cớ. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal trong cùng lời gọi Mockito | Dùng `eq(...)` cho literal còn lại hoặc dùng tất cả literal. |
| Mặc định `RETURNS_SELF` không đi qua stage khác | Kiểu trả về của method không tương thích với mock hiện tại | Stub từng stage riêng hoặc dùng API thật phù hợp. |
| Spy builder chạy I/O hoặc state khi Arrange | `spy` chạy method thật chưa stub; `RETURNS_SELF` không như spy | Dùng mock RETURNS_SELF hoặc tách collaborator để không gọi I/O. |
| Test fail khi đổi thứ tự setter | `InOrder` khóa chi tiết không thuộc contract | Giữ assertion request cuối hoặc verify field cần thiết, không verify thứ tự tùy tiện. |
| Test dựng builder thật nhưng không mock gateway | Gateway thực sự gửi request ra hệ thống bên ngoài | Mock gateway và inject vào SUT; dùng builder thật nếu builder không I/O. |
| `@Mock(answer = ...)` là `null` khi chạy test | Không có MockitoExtension hoặc khởi tạo annotation | Thêm `@ExtendWith(MockitoExtension.class)` hoặc tạo mock bằng `mock(...)` trực tiếp. |
| Test chỉ assert kết quả do `thenReturn` trả | Test kiểm tra stub hơn là logic SUT | Kiểm tra đối số, side effect của SUT và tạo thêm test builder thật. |

### Các câu hỏi để chẩn đoán nhanh

1. **Mock nào** thực sự được SUT sử dụng? Có phải mock builder đã cấu hình `RETURNS_SELF` không?
2. Method đang fail trả về **builder**, **stage khác**, **value** hay `void`?
3. Nếu là `build()`, test đã cung cấp response có chủ đích chưa?
4. Test muốn kiểm tra **orchestration** hay **logic thật của builder**?
5. Một verification thất bại vì contract sai, hay vì test đang chụp lại chi tiết gọi nội bộ?

Trả lời năm câu hỏi này thường giúp chọn cách sửa đúng mà không cần thêm nhiều stub hoặc tắt strictness.

## 14. Bài thực hành

### Bài A — Chuyển mock mặc định sang RETURNS_SELF

Một test tạo:

```java
EmailDraft draft = mock(EmailDraft.class);
draft.recipient("a@example.test")
     .subject("Thông báo")
     .body("Nội dung");
```

Hãy giải thích vì sao test có thể gặp `NullPointerException`, rồi sửa bằng `mock(EmailDraft.class, Answers.RETURNS_SELF)`. Assert `assertSame(draft, ...)` sau chuỗi.

### Bài B — Không quên terminal method

Dùng `EmailDraft` của mục 4. Sau khi bật `RETURNS_SELF`, gọi đầy đủ các setter và `build()`. Dự đoán kết quả khi chưa stub; sau đó dùng `when(draft.build()).thenReturn(expected)` và assert request trả về chính là `expected`.

Giải thích vì sao bước này **không kiểm tra implementation thật** của `build()`.

### Bài C — So sánh hai kiểu test

Viết hai test cho `WelcomeEmailService`:

1. **Mock builder RETURNS_SELF:** stub `factory.newDraft()` và `draft.build()`, verify các field truyền vào builder và lệnh `gateway.send(...)`.
2. **Builder thật:** dùng `InMemoryEmailDraft::new` cho factory, chỉ mock gateway, assert `EmailRequest` hoàn chỉnh.

Cho biết test nào sẽ phát hiện nếu implementation builder lắp nhầm trường recipient và subject, và test nào phù hợp hơn để cô lập logic của service khỏi SDK bên ngoài.

### Bài D — Xử lý lỗi từ build

Dùng Mockito stub `draft.build()` ném `IllegalStateException`. Gọi service và dùng JUnit `assertThrows`; xác minh gateway không nhận lệnh gửi nào. Không thêm stubbing cho các fluent setter vì `RETURNS_SELF` đã đủ.

### Bài E — Phân biệt stage builder

Xem `RecipientStage`, `SubjectStage` và `BuildStage` ở mục 10. Giải thích vì sao một mock chỉ triển khai `RecipientStage` không tự trở thành `SubjectStage`. Viết stubbing tường minh nối từng mock stage hoặc đề xuất dùng builder thật.

### Bài F — Tránh over-verification

Test cũ dùng `InOrder` kiểm tra recipient → subject → body → trackingId rồi `verifyNoMoreInteractions`. SUT refactor đổi thứ tự các setter nhưng vẫn tạo cùng `EmailRequest`. Hãy đề xuất test mới kiểm tra **hành vi quan sát được** bằng builder thật và gateway mock, hoặc chỉ verify các setter bắt buộc nếu builder thuộc SDK ngoài.

### Bài G — Mở rộng với ArgumentCaptor

Dùng `ArgumentCaptor<EmailRequest>` để lấy request gửi đến `EmailGateway`. Khi builder thật chạy, assert recipient, subject và tracking ID. Giải thích vì sao captor không thể tự tái tạo state của builder đã bị thay bằng mock RETURNS_SELF.

### Đáp án định hướng

- **A:** Mock thông thường thường trả `null` cho fluent method chưa stub; `RETURNS_SELF` trả lại mock khi return type tương thích.
- **B:** `build()` trả `EmailRequest` nên không tự trả builder hay tạo request; cần stub hoặc dùng implementation thật.
- **C:** Builder thật phát hiện lỗi lắp object; mock builder bảo vệ dữ liệu mà service truyền tới collaborator.
- **D:** `thenThrow` do Mockito cấu hình; `assertThrows` do JUnit xác nhận ngoại lệ; `verifyNoInteractions` bảo vệ việc không gửi request khi build fail.
- **E:** Kiểu stage khác nhau cần từng mock phù hợp hoặc implementation thật.
- **F:** Chỉ khóa thứ tự nếu có yêu cầu chính thức; không verify các bước chỉ là chi tiết viết builder.
- **G:** Captor quan sát đối số thật của invocation, không thay thế việc chạy implementation của builder.

## 15. Checklist trước khi dùng RETURNS_SELF

- [ ] Tôi xác định API có fluent methods **trả lại builder cùng kiểu/tương thích**.
- [ ] Tôi hiểu `RETURNS_SELF` là **default Answer của Mockito**, không chạy logic builder thật.
- [ ] Tôi biết fluent calls chưa stub sẽ trả cùng mock khi kiểu trả về phù hợp.
- [ ] Tôi không mong mọi method, đặc biệt `build()`, đều trả builder mock.
- [ ] Tôi stub rõ terminal method có kết quả mà SUT phụ thuộc.
- [ ] Tôi không giả định mock tự ghi nhớ recipient, subject, body hoặc tracking ID.
- [ ] Tôi dùng `@Mock(answer = Answers.RETURNS_SELF)` với MockitoExtension khi dùng annotation.
- [ ] Tôi tạo SUT thật và inject đúng builder factory/gateway mock.
- [ ] Tôi không thêm stubbing riêng cho mọi setter khi `RETURNS_SELF` đã đáp ứng.
- [ ] Tôi chỉ verify những field, lời gọi hoặc side effect thuộc contract.
- [ ] Tôi dùng builder thật khi muốn kiểm tra dữ liệu cuối do builder thực sự tạo.
- [ ] Tôi không nhầm `RETURNS_SELF` với `RETURNS_DEEP_STUBS`, `spy` hay fake có trạng thái.
- [ ] Tôi kiểm tra stage builder, generic return type hoặc immutable builder trước khi áp dụng.
- [ ] Tôi không dùng matcher rộng hay `verifyNoMoreInteractions` để che hoặc khóa sai hành vi.
- [ ] Tôi giữ test độc lập, tránh unused stubbing và tôn trọng strictness.

**Kết luận:** `Answers.RETURNS_SELF` giúp Mockito mock **API builder kiểu fluent** mà không cần stub từng setter trả `this`. Nó cho phép nhiều lời gọi nối chuỗi trên **cùng một mock**, nhưng **không tạo state, không chạy builder thật và không tự tạo kết quả terminal**. Trong unit test orchestration, hãy dùng `RETURNS_SELF` cho builder mock, stub `build()` khi cần, rồi kiểm tra đối số/tương tác thực sự quan trọng. Khi cần chứng minh request được lắp ghép đúng, dùng builder thật và mock ở ranh giới bên ngoài. Cách phân biệt rõ mục tiêu này giúp test ngắn gọn, đáng tin cậy và bền khi refactor.

