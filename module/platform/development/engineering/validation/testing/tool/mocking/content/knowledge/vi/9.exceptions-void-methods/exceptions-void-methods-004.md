# doThrow cho phương thức void

## 1. Khi một phương thức không trả giá trị nhưng vẫn có thể thất bại

Trong ứng dụng Java, nhiều hành động chỉ tạo **tác động bên ngoài** chứ không trả dữ liệu: gửi email, ghi log kiểm toán, đẩy thông điệp lên hàng đợi, xóa tệp hoặc cập nhật bản ghi. Chúng thường được khai báo với kiểu trả về `void`:

~~~java
interface MailSender {
    void send(String recipient, String body);
}
~~~

Với unit test của một dịch vụ phụ thuộc vào `MailSender`, chúng ta cần mô phỏng cả hai tình huống: gửi thành công và gửi thất bại. Một mock Mockito thông thường **không làm gì** khi gọi phương thức `void` chưa được stub. Để mô phỏng lỗi, dùng:

~~~java
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailSender)
        .send("user@example.com", "Order confirmed");
~~~

Như vậy, khi lớp đang kiểm thử gọi `mailSender.send(...)` với đúng đối số, mock sẽ **ném ngoại lệ** thay vì thực hiện hành động gửi email thật.

Bài thuộc chương **Ngoại lệ và phương thức void** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, tập trung dùng test double và Mockito trong unit test Java. Sau bài, bạn sẽ:

- Viết đúng cú pháp `doThrow(...).when(mock).voidMethod(...)`.
- Hiểu vì sao `when(...).thenThrow(...)` không dùng trực tiếp được cho phương thức `void`.
- Tạo tình huống lỗi để kiểm tra **cách lớp thật phản ứng**: bắt lỗi, dự phòng hoặc truyền ngoại lệ.
- Phân biệt `doThrow`, `doNothing`, `thenThrow`, `assertThrows` và `verify`.
- Xử lý checked/unchecked exception và matcher khi khai báo stubbing.
- Kiểm thử tương tác quan trọng, tránh kiểm tra quá nhiều chi tiết khiến test dễ vỡ khi refactor.

## 2. Cú pháp và ý nghĩa từng thành phần

Dạng thông dụng:

~~~java
doThrow(exception)
        .when(mock)
        .voidMethod(arguments);
~~~

Trong đó:

| Thành phần | Trách nhiệm |
| --- | --- |
| `doThrow(exception)` | Quy định hành vi ném ngoại lệ khi lời gọi phù hợp xảy ra |
| `.when(mock)` | Chọn mock hoặc spy do Mockito quản lý để cấu hình |
| `.voidMethod(arguments)` | Chỉ định phương thức và bộ đối số dùng để khớp stubbing |
| Ngoại lệ | Diễn tả lỗi phụ thuộc cần tạo ra để chạy một nhánh của SUT |

Ví dụ cụ thể:

~~~java
MailSender sender = mock(MailSender.class);

doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(sender)
        .send("buyer@example.com", "Your order is ready");
~~~

**Khai báo stubbing chưa phải thực thi hành vi nghiệp vụ.** Mockito ghi lại quy tắc trên mock; chỉ khi một lời gọi phù hợp tới `sender.send(...)` xảy ra sau đó, ngoại lệ mới được ném ra. Dịch vụ thật có trách nhiệm quyết định sẽ xử lý ngoại lệ đó như thế nào.

### 2.1. Vì sao không dùng when(...).thenThrow(...) cho void?

Cách sau không biên dịch:

~~~java
// SAI: send(...) trả void, nên không thể dùng như một biểu thức.
when(sender.send("buyer@example.com", "Hello"))
        .thenThrow(new IllegalStateException("Unavailable"));
~~~

`when(...)` cần một biểu thức phương thức có giá trị; lời gọi `void` không cung cấp giá trị để đưa vào `when`. Nhóm API **`doThrow(...).when(mock).method(...)`** giải quyết tình huống này.

Với phương thức **có giá trị trả về**, `thenThrow` vẫn thích hợp:

~~~java
interface PaymentGateway {
    String charge(String customerId);
}

// payments là mock của PaymentGateway.
when(payments.charge("CUS-01"))
        .thenThrow(new IllegalStateException("Payment unavailable"));
~~~

Mockito cũng có thể dùng `doThrow` với phương thức có giá trị trả về, nhất là khi cấu hình spy, nhưng với mock thường, `when(...).thenThrow(...)` diễn đạt rõ ý nghĩa hơn.

### 2.2. Hành vi mặc định của void trên mock

~~~java
MailSender sender = mock(MailSender.class);

sender.send("buyer@example.com", "Hello");
// Không thực hiện gửi thật, cũng không ném lỗi nếu chưa stub.
~~~

Đây là hành vi mặc định của **mock thuần**. Vì vậy không cần viết `doNothing()` để thể hiện một lần gọi thành công đơn giản. `doNothing()` hữu ích khi muốn mô tả một **chuỗi kết quả khác nhau qua các lần gọi** hoặc thay đổi hành vi trên **spy**.

Cần phân biệt mock với spy: phương thức chưa stub trên **spy** có thể chạy implementation thật và tạo tác dụng phụ.

## 3. Bối cảnh thực hành: gửi xác nhận và hàng đợi dự phòng

Giả sử một dịch vụ gửi xác nhận cho khách. Nếu SMTP tạm lỗi, hệ thống chuyển yêu cầu sang hàng đợi để xử lý sau. Nếu xảy ra lỗi khác, dịch vụ không tự coi đó là lỗi tạm thời.

Các quy tắc nghiệp vụ:

1. Người nhận và nội dung không được rỗng.
2. Gửi thành công thì trả trạng thái `SENT`; không đẩy vào hàng đợi.
3. Nếu `MailSender.send(...)` ném `MailTemporarilyUnavailableException`, dịch vụ yêu cầu `RetryQueue.enqueue(request)` và trả `QUEUED`.
4. Nếu `MailSender` ném ngoại lệ **không được phép retry**, dịch vụ truyền ngoại lệ ra, không xếp hàng.
5. Nếu thao tác xếp hàng cũng thất bại, lỗi đó phải được báo ra; dịch vụ không được báo thành công giả.

~~~mermaid
flowchart TD
    A["NotificationService.dispatch(request)"] --> B{"Request hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["MailSender.send(...) — void"]
    D --> E{"Kết quả gửi"}
    E -- "Thành công" --> F["Trả SENT"]
    E -- "Lỗi tạm thời" --> G["RetryQueue.enqueue(request) — void"]
    G --> H{"Đưa vào hàng đợi thành công?"}
    H -- "Có" --> I["Trả QUEUED"]
    H -- "Không" --> J["Truyền lỗi hàng đợi"]
    E -- "Lỗi khác" --> K["Truyền lỗi, không enqueue"]
~~~

Trong unit test, cả `MailSender` và `RetryQueue` đều được mock vì chúng đại diện cho tác động bên ngoài. Ta **không mock** `NotificationService`: đó là logic cần chạy thật.

### 3.1. Lớp Java cần kiểm thử

Lưu vào `src/main/java/com/example/notification/NotificationService.java`:

~~~java
package com.example.notification;

import java.util.Objects;

public final class NotificationService {
    private final MailSender mailSender;
    private final RetryQueue retryQueue;

    public NotificationService(
            MailSender mailSender,
            RetryQueue retryQueue) {
        this.mailSender = Objects.requireNonNull(mailSender);
        this.retryQueue = Objects.requireNonNull(retryQueue);
    }

    public DispatchResult dispatch(NotificationRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.recipient() == null
                || request.recipient().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException(
                    "Recipient and body are required");
        }

        try {
            mailSender.send(request.recipient(), request.body());
            return DispatchResult.SENT;
        } catch (MailTemporarilyUnavailableException ex) {
            retryQueue.enqueue(request);
            return DispatchResult.QUEUED;
        }
    }
}

record NotificationRequest(String recipient, String body) {}

enum DispatchResult {
    SENT, QUEUED
}

interface MailSender {
    void send(String recipient, String body);
}

interface RetryQueue {
    void enqueue(NotificationRequest request);
}

final class MailTemporarilyUnavailableException
        extends RuntimeException {

    MailTemporarilyUnavailableException(String message) {
        super(message);
    }
}
~~~

**Điểm quan trọng:** một phương thức `void` có thể biểu diễn thành công bằng cách **trả về bình thường** hoặc lỗi bằng cách **ném ngoại lệ**. Trong `NotificationService`, nhánh `catch` chỉ bắt đúng `MailTemporarilyUnavailableException`, nên các loại lỗi khác tự lan ra ngoài.

Đây là ví dụ minh họa ranh giới unit test. Hệ thống thật cần xử lý độ tin cậy của hàng đợi, idempotency, thông điệp trùng lặp và xác nhận giao nhận; một mock không chứng minh email thật hoặc hàng đợi thật hoạt động.

## 4. Cấu hình dự án JUnit Jupiter và Mockito

Ví dụ sử dụng Java 17 trở lên, JUnit Jupiter và module `mockito-junit-jupiter`. Với Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Các phiên bản là **ví dụ cấu hình cố định**, không phải thông tin về bản phát hành mới nhất. `MockitoExtension` tạo mock theo vòng đời JUnit và hỗ trợ kiểm soát stubbing; `useJUnitPlatform()` cho phép Gradle nhận diện JUnit Jupiter.

Vị trí file:

~~~text
src/
├── main/java/com/example/notification/
│   └── NotificationService.java
└── test/java/com/example/notification/
    └── NotificationServiceTest.java
~~~

Chạy lớp test bằng Gradle Wrapper:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.notification.NotificationServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.notification.NotificationServiceTest'
~~~

## 5. Bài kiểm thử đầy đủ với doThrow

Tạo `src/test/java/com/example/notification/NotificationServiceTest.java`:

~~~java
package com.example.notification;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationServiceTest {
    @Mock MailSender mailSender;
    @Mock RetryQueue retryQueue;

    private NotificationService service;

    @BeforeEach
    void setUp() {
        service = new NotificationService(mailSender, retryQueue);
    }

    @Test
    void sendsMessageWithoutQueueingWhenMailWorks() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        // Không cần stub: void trên mock mặc định không làm gì.
        DispatchResult result = service.dispatch(request);

        assertEquals(DispatchResult.SENT, result);
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verifyNoInteractions(retryQueue);
    }

    @Test
    void queuesMessageWhenMailFailsTemporarily() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        DispatchResult result = service.dispatch(request);

        assertEquals(DispatchResult.QUEUED, result);
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verify(retryQueue).enqueue(request);
    }

    @Test
    void propagatesUnexpectedMailFailureWithoutQueueing() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new IllegalStateException("Invalid SMTP configuration"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.dispatch(request));

        assertEquals("Invalid SMTP configuration", error.getMessage());
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verifyNoInteractions(retryQueue);
    }

    @Test
    void propagatesQueueFailureAfterTemporaryMailFailure() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        doThrow(new IllegalStateException("Retry queue unavailable"))
                .when(retryQueue)
                .enqueue(request);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.dispatch(request));

        assertEquals("Retry queue unavailable", error.getMessage());
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verify(retryQueue).enqueue(request);
    }

    @Test
    void rejectsInvalidInputBeforeCallingDependencies() {
        NotificationRequest request = new NotificationRequest(
                "  ", "Order confirmed");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.dispatch(request));

        verifyNoInteractions(mailSender, retryQueue);
    }
}
~~~

Các test trên không cần `when(...)` vì hai phụ thuộc đều có phương thức `void`. Phản hồi thành công của mock được dùng mặc định; chỉ các tình huống lỗi mới cần khai báo `doThrow`.

### 5.1. Đọc test thất bại tạm thời theo Arrange – Act – Assert

**Arrange:**

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Dòng này khai báo: “Nếu dịch vụ thật gọi đúng phương thức gửi email với hai đối số đã chỉ định, mock ném lỗi tạm thời.”

**Act:**

~~~java
DispatchResult result = service.dispatch(request);
~~~

Lúc này `NotificationService` thật thực thi: gọi mail sender, bắt lỗi tạm thời, gọi retry queue rồi trả `QUEUED`.

**Assert:**

~~~java
assertEquals(DispatchResult.QUEUED, result);
verify(retryQueue).enqueue(request);
~~~

Assertion kiểm tra **trạng thái nghiệp vụ**; `verify` kiểm tra **tác động ở ranh giới** mà dịch vụ có trách nhiệm yêu cầu. Nếu chỉ viết `doThrow(...)` mà không gọi SUT, không có hành vi nghiệp vụ nào được kiểm tra.

### 5.2. Vì sao lỗi không được xử lý cần assertThrows?

Khi `MailSender` ném `IllegalStateException` thay vì `MailTemporarilyUnavailableException`, SUT không bắt loại lỗi đó. `assertThrows` xác nhận đường truyền lỗi thật của SUT:

~~~java
IllegalStateException ex = assertThrows(
        IllegalStateException.class,
        () -> service.dispatch(request));
assertEquals("Invalid SMTP configuration", ex.getMessage());
~~~

`assertThrows` phải **bao lời gọi tới SUT**, không chỉ gọi mock trực tiếp. Gọi mock trực tiếp chỉ chứng minh stubbing đã ném lỗi; nó không kiểm tra cách dịch vụ xử lý.

### 5.3. Vì sao gửi thành công không cần doNothing?

Với mock `MailSender`, `send(...)` là `void` nên mặc định không có hành động. Test thành công chỉ cần gọi service, assert `SENT` và verify yêu cầu gửi. Viết `doNothing().when(mailSender).send(...)` trong trường hợp này thường không thêm giá trị.

## 6. Cú pháp doThrow với instance và với class ngoại lệ

Mockito có hai kiểu khai báo thường gặp:

~~~java
// Tạo một instance có message rõ ràng.
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

~~~java
// Mockito tạo ngoại lệ từ class được chỉ định.
doThrow(IllegalStateException.class)
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Khi test muốn kiểm tra thông điệp hoặc thuộc tính cụ thể của lỗi, truyền **instance** là lựa chọn rõ ràng hơn. Với dạng nhận **class**, không nên viết assertion phụ thuộc vào danh tính hay thông điệp của instance được Mockito tạo.

Không tự giả định rằng `doThrow` “chỉ ném một lần”. Nếu cùng một lời gọi phù hợp xảy ra nhiều lần, một stubbing chỉ gồm `doThrow(exception)` sẽ tiếp tục ném ngoại lệ đó ở những lần tiếp theo, trừ khi cấu hình khác thay thế.

## 7. Kết hợp doNothing và doThrow cho các lần gọi liên tiếp

Có trường hợp test muốn mô phỏng hệ thống gửi thành công lần đầu nhưng lỗi ở lần thứ hai. Với phương thức `void`, dùng:

~~~java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;

doNothing()
        .doThrow(new MailTemporarilyUnavailableException("Next send failed"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Khi cùng lời gọi khớp xuất hiện:

| Lượt gọi | Hành vi từ Mockito |
| --- | --- |
| 1 | `doNothing()`: trả về bình thường |
| 2 | `doThrow(...)`: ném `MailTemporarilyUnavailableException` |
| 3 và các lượt sau | Tiếp tục ném **ngoại lệ cuối cùng** |

Một test hoàn chỉnh bổ sung vào `NotificationServiceTest`:

~~~java
@Test
void queuesOnlyTheSecondDispatchWhenMailFailsOnSecondCall() {
    NotificationRequest request = new NotificationRequest(
            "buyer@example.com", "Order confirmed");

    doNothing()
            .doThrow(new MailTemporarilyUnavailableException(
                    "Second attempt failed"))
            .when(mailSender)
            .send(request.recipient(), request.body());

    assertEquals(DispatchResult.SENT, service.dispatch(request));
    assertEquals(DispatchResult.QUEUED, service.dispatch(request));

    verify(mailSender, org.mockito.Mockito.times(2))
            .send(request.recipient(), request.body());
    verify(retryQueue).enqueue(request);
}
~~~

**Lưu ý:** test này cố ý gọi `dispatch` hai lần để minh họa stubbing theo thứ tự. Trong nghiệp vụ thực, nếu “gửi lại” một thông điệp có nguy cơ gây gửi trùng, cần bổ sung quy tắc idempotency. Không dùng chuỗi `doNothing().doThrow(...)` chỉ để khớp với số lần gọi nội bộ hiện tại khi số lần đó không thuộc hợp đồng.

### 7.1. Đảo thứ tự: lỗi rồi phục hồi

~~~java
doThrow(new MailTemporarilyUnavailableException("First send failed"))
        .doNothing()
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Lần đầu ném lỗi, từ lần thứ hai trở đi trả về bình thường. Nếu service được gọi hai lần trong cùng test, kết quả có thể lần lượt là `QUEUED` rồi `SENT`; các phản hồi chỉ được tiêu thụ khi **chính bộ tham số đang được stub** khớp với lời gọi thật.

### 7.2. Nhiều lỗi liên tiếp

~~~java
doThrow(
        new MailTemporarilyUnavailableException("Timeout 1"),
        new MailTemporarilyUnavailableException("Timeout 2"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Lần đầu ném lỗi thứ nhất, lần hai ném lỗi thứ hai, từ lần ba trở đi vẫn ném lỗi thứ hai. Mockito **lặp lại hành vi cuối**, không tự quay lại đầu chuỗi và không tự trả về bình thường sau khi “dùng hết” ngoại lệ.

## 8. doThrow và checked exception trong Java

Java phân biệt **unchecked exception** (thường là `RuntimeException`) với **checked exception** (ví dụ `IOException`). Với `MailSender.send(...)` ở phần trên, interface không khai báo `throws IOException`. Do đó không được giả lập ngoại lệ checked tùy tiện:

~~~java
// MailSender.send(...) KHÔNG khai báo throws IOException.
// Stubbing checked exception này không hợp lệ theo hợp đồng Mockito.
doThrow(new java.io.IOException("Disk full"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Mockito sẽ kiểm tra tính hợp lệ của checked exception với chữ ký phương thức và có thể báo `MockitoException` khi cấu hình. Đừng hiểu rằng vì `doThrow` nhận exception thì Java/Mockito bỏ qua hợp đồng `throws`.

Khi interface thật **có** khai báo checked exception, có thể stub loại đó:

~~~java
interface FileAuditWriter {
    void append(String line) throws java.io.IOException;
}
~~~

Ví dụ test hợp lệ:

~~~java
@Test
void simulatesCheckedException(@Mock FileAuditWriter writer)
        throws java.io.IOException {

    doThrow(new java.io.IOException("Disk full"))
            .when(writer)
            .append("Order created");

    java.io.IOException error = assertThrows(
            java.io.IOException.class,
            () -> writer.append("Order created"));

    assertEquals("Disk full", error.getMessage());
}
~~~

Đây là **minh họa cú pháp**: nó xác minh mock được cấu hình đúng. Để viết unit test nghiệp vụ có giá trị, nên truyền `writer` vào một service thật, gọi service rồi assert cách service phản ứng với `IOException`. Test method khai báo `throws IOException` vì lời gọi tới `writer.append(...)` ở biểu thức cấu hình vẫn chịu quy tắc kiểm tra ngoại lệ của trình biên dịch Java.

## 9. Argument matcher với doThrow

Trong `doThrow(...).when(mock).method(args)`, Mockito cũng áp dụng quy tắc so khớp đối số giống `when(...).thenReturn(...)`.

**Đối số chính xác** phù hợp khi người nhận và nội dung gửi là phần hợp đồng muốn kiểm tra:

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Nếu việc kiểm tra tập trung vào lỗi khi gửi tới một người nhận, không quan tâm nội dung cụ thể, có thể dùng matcher:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send(eq("buyer@example.com"), anyString());
~~~

Một lời gọi `send` với địa chỉ người nhận đã chỉ định và nội dung là chuỗi không null sẽ khớp. **Khi đã sử dụng matcher cho một tham số của cùng lời gọi, các tham số còn lại cũng phải dùng matcher**, nên dùng `eq(...)` thay vì chuỗi thô cho địa chỉ.

Tránh cấu hình quá rộng như:

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send(anyString(), anyString());
~~~

nếu chính **địa chỉ và nội dung gửi** là điều test phải bảo vệ. Matcher rộng có thể che lỗi gửi nhầm người nhận, làm test xanh dù dữ liệu nghiệp vụ sai.

## 10. doThrow trên spy: cấu hình mà không gọi phương thức thật

**Spy** khác mock thuần ở chỗ phương thức chưa stub thường chạy implementation thật. Đây là điểm cần chú ý đặc biệt với phương thức `void` có tác dụng phụ.

Giả sử một fake mail sender chỉ ghi các thông điệp vào bộ nhớ:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryMailSender implements MailSender {
    final List<String> sent = new ArrayList<>();

    @Override
    public void send(String recipient, String body) {
        sent.add(recipient + ":" + body);
    }
}
~~~

Nếu thực sự cần quan sát một phần hành vi thật và mô phỏng lỗi trên spy:

~~~java
InMemoryMailSender senderSpy =
        org.mockito.Mockito.spy(new InMemoryMailSender());

doThrow(new MailTemporarilyUnavailableException("Simulated failure"))
        .when(senderSpy)
        .send("buyer@example.com", "Order confirmed");

// Cấu hình doThrow ở trên KHÔNG thêm phần tử vào senderSpy.sent.
assertEquals(0, senderSpy.sent.size());

assertThrows(
        MailTemporarilyUnavailableException.class,
        () -> senderSpy.send(
                "buyer@example.com", "Order confirmed"));

assertEquals(0, senderSpy.sent.size());
~~~

Cú pháp `doThrow(...).when(spy).voidMethod(...)` cấu hình phương thức mà không thực hiện lời gọi thật trong bước stubbing; khi lời gọi khớp xảy ra, nó ném ngoại lệ và cũng không chạy thân phương thức thật. Lời gọi **không khớp** trên spy vẫn có thể chạy phương thức thật.

Không nên spy một SMTP client thật chỉ để mô phỏng lỗi: điều đó mang rủi ro I/O ngoài ý muốn. Trong unit test của `NotificationService`, mock `MailSender` thường đơn giản hơn.

## 11. verify, assertThrows và ArgumentCaptor: kiểm tra vừa đủ

Stubbing chỉ **tạo điều kiện** cho SUT đi vào nhánh mong muốn. Test có ý nghĩa khi chạy SUT thật và kiểm tra kết quả.

| Câu hỏi cần kiểm tra | Cách làm | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| Dịch vụ đã chuyển thông điệp sang hàng đợi khi SMTP tạm lỗi chưa? | `verify(retryQueue).enqueue(request)` | Tác động dự phòng cần xảy ra |
| Dịch vụ trả trạng thái nào? | `assertEquals(QUEUED, result)` | Kết quả công khai của dịch vụ |
| Lỗi không thể retry có bị truyền ra không? | `assertThrows(..., () -> service.dispatch(request))` | Chính sách xử lý lỗi |
| Khi dữ liệu sai, có tránh gọi phụ thuộc không? | `verifyNoInteractions(...)` | Dừng sớm tránh tác dụng phụ |
| Dữ liệu thực tế gửi vào queue là gì? | `ArgumentCaptor<NotificationRequest>` | Kiểm tra payload được tạo bên trong SUT |

Nếu dịch vụ tự dựng request trước khi enqueue, captor hữu ích:

~~~java
org.mockito.ArgumentCaptor<NotificationRequest> requestCaptor =
        org.mockito.ArgumentCaptor.forClass(NotificationRequest.class);

verify(retryQueue).enqueue(requestCaptor.capture());

NotificationRequest enqueued = requestCaptor.getValue();
assertEquals("buyer@example.com", enqueued.recipient());
assertEquals("Order confirmed", enqueued.body());
~~~

Trong ví dụ `NotificationService`, SUT truyền chính `request` đầu vào vào queue, nên `verify(retryQueue).enqueue(request)` đã đủ; captor có thể khiến test dài hơn mà không tăng giá trị.

Chỉ kiểm tra **số lần gọi** khi số lần là một phần của hợp đồng. Ví dụ, nếu yêu cầu nghiệp vụ là “mỗi sự kiện thất bại phải enqueue đúng một lần”, `verify(retryQueue).enqueue(request)` mặc định xác minh một lần. Không cần thêm `verifyNoMoreInteractions(...)` trên mọi mock: điều đó dễ trói test vào các chi tiết triển khai không quan trọng.

Nếu cần đảm bảo thứ tự thật sự quan trọng, Mockito có `InOrder`, nhưng nhiều test nghiệp vụ chỉ cần kiểm tra kết quả và tác động, không cần tái dựng toàn bộ thứ tự lời gọi nội bộ.

## 12. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không biên dịch được `when(sender.send(...))` | `send` trả `void` | Dùng `doThrow(...).when(sender).send(...)` |
| Test pass dù chưa stub lỗi | Mock `void` mặc định không làm gì; test chỉ kiểm tra nhánh thành công | Thêm `doThrow` đúng đối số, chạy SUT và assert nhánh lỗi |
| `doThrow` không kích hoạt | Lời gọi thực tế khác tham số hoặc stub trên mock không được SUT dùng | So sánh đối số, instance và constructor injection |
| Test fail vì nhận trạng thái `SENT` thay vì `QUEUED` | Stub không khớp; mail sender mặc định thành công | Stub đúng recipient/body, không mở matcher quá rộng để che lỗi |
| `MockitoException` khi stub `IOException` | Phương thức không cho phép checked exception đó | Dùng loại ngoại lệ phù hợp hoặc sửa hợp đồng thật nếu cần |
| `UnnecessaryStubbingException` | Stub lỗi nhưng nhánh test không gọi mock | Chỉ stub hành vi test dùng, tránh dùng `lenient()` đại trà |
| `InvalidUseOfMatchersException` | Trộn matcher và đối số thô trong một lời gọi | Dùng `eq(...)` cho đối số cố định |
| Test chỉ assert lỗi từ mock trực tiếp | Chưa kiểm tra SUT xử lý ngoại lệ thế nào | Bọc lời gọi service bằng `assertThrows` |
| Spy gây tác dụng phụ ngoài ý muốn | Phương thức không được stub chạy code thật | Ưu tiên mock hoặc fake; dùng `doThrow`/ `doNothing` có chủ đích trên spy |
| `doNothing` xuất hiện trong mọi test | Lặp lại hành vi mặc định của mock `void` | Bỏ stubbing thừa, chỉ giữ khi cần chuỗi hoặc spy |
| Test vỡ khi refactor | Verify mọi lời gọi, thứ tự, số lần không thuộc hợp đồng | Assert trạng thái và một số tương tác thực sự quan trọng |

### 12.1. Tránh nhầm giữa “ngoại lệ của phụ thuộc” và “ngoại lệ của SUT”

Khi mock `MailSender` ném `MailTemporarilyUnavailableException`, SUT **có thể bắt lỗi** và trả `QUEUED`. Test nào kỳ vọng `assertThrows(MailTemporarilyUnavailableException.class, () -> service.dispatch(request))` trong tình huống đó sẽ **sai hợp đồng** vì lỗi đã được xử lý.

Ngược lại, khi mock ném `IllegalStateException`, SUT không bắt loại đó; `assertThrows` mới là kỳ vọng đúng.

Chính sách xử lý lỗi nằm trong **code thật của SUT**. `doThrow` chỉ tạo tình huống đầu vào cho chính sách đó.

### 12.2. Không dùng doThrow để “chứng minh” tích hợp hoạt động

Mock không mở kết nối SMTP hoặc message queue thật. Test với `doThrow` chứng minh dịch vụ đã xử lý tình huống được mô phỏng theo quy tắc đã viết. Cần integration test hoặc contract test riêng để xác minh client thực sự ném đúng loại ngoại lệ khi máy chủ lỗi, serializer hoạt động, queue nhận message và các tình huống mất kết nối.

## 13. Bài tập thực hành

### Bài 1 — Nhánh lỗi tạm thời

Trong `NotificationServiceTest`, đổi nội dung thông điệp thành `"Shipping confirmed"`. Khai báo `doThrow` đúng địa chỉ và nội dung đó, chạy SUT và assert `QUEUED`. Chứng minh `RetryQueue.enqueue` nhận đúng request.

### Bài 2 — Nhánh không thể retry

Cho `MailSender.send` ném `SecurityException("Blocked recipient")`. Viết `assertThrows` trên `service.dispatch(request)` và kiểm tra `RetryQueue` không được gọi. Giải thích vì sao dịch vụ không nên tự xử lý tất cả ngoại lệ như một lỗi mạng tạm thời.

### Bài 3 — Lỗi hàng đợi

Stub lỗi tạm thời ở mail sender và lỗi `IllegalStateException` ở `RetryQueue.enqueue`. Viết test xác nhận lỗi hàng đợi truyền ra ngoài; giải thích vì sao trả `QUEUED` khi enqueue thất bại sẽ sai.

### Bài 4 — Hai lần gọi liên tiếp

Sử dụng `doNothing().doThrow(...)` trên `MailSender.send`, sau đó gọi `dispatch` hai lần trong **cùng test**. Dự đoán `SENT` rồi `QUEUED`, verify số lần gửi và enqueue. Thử gọi lần ba để quan sát phản hồi cuối được lặp lại.

### Bài 5 — doThrow và matcher

Thay stubbing đối số chính xác bằng `send(eq("buyer@example.com"), anyString())`. Giải thích lợi ích và nguy cơ nếu SUT vô tình gửi nhầm nội dung. Sửa lại matcher hoặc dùng verify chính xác khi nội dung là phần hợp đồng.

### Bài 6 — checked exception

Thiết kế `AuditWriter.append(String) throws IOException` và một `AuditService` có trách nhiệm xử lý lỗi ghi file. Viết test mock writer bằng `doThrow(new IOException("Disk full"))`; xác minh SUT xử lý theo chính sách rõ ràng. Giải thích vì sao không thể tùy ý stub checked exception cho phương thức không khai báo `throws`.

### Bài 7 — Spy và tác dụng phụ

Tạo `InMemoryMailSender` giữ danh sách thông điệp đã gửi. Dùng spy và `doThrow` cho một lời gọi cụ thể; xác minh thao tác stubbing không ghi thông điệp vào danh sách. So sánh với hành vi khi gọi một bộ đối số **không khớp** stub.

## 14. Checklist kết thúc bài

- [ ] Dùng đúng cú pháp `doThrow(exception).when(mock).voidMethod(args)`.
- [ ] Giải thích được vì sao `when(voidCall()).thenThrow(...)` không biên dịch.
- [ ] Hiểu phương thức `void` trên mock mặc định không có tác dụng.
- [ ] Viết được test SUT bắt lỗi tạm thời và gọi hàng đợi dự phòng.
- [ ] Viết được test SUT truyền ngoại lệ khác ra ngoài bằng `assertThrows`.
- [ ] Hiểu `doNothing().doThrow(...)` và việc Mockito lặp lại phản hồi cuối.
- [ ] Phân biệt ngoại lệ checked/unchecked phù hợp chữ ký phương thức.
- [ ] Biết dùng `eq` và matcher nhất quán khi phương thức có nhiều tham số.
- [ ] Biết dùng `verify` cho tương tác có ý nghĩa, tránh ràng buộc chi tiết nội bộ.
- [ ] Không nhầm test với mock thành công với việc email/queue thật đã được tích hợp đúng.

**Điểm cần nhớ:** `doThrow` giúp bạn tạo một lỗi có kiểm soát tại **ranh giới phụ thuộc `void`**, để chạy và kiểm tra logic xử lý ngoại lệ thật của SUT. Chất lượng bài test nằm ở các assertion và tương tác nghiệp vụ được chọn có chủ đích, không nằm ở số lượng mock hoặc số lần `verify`.

