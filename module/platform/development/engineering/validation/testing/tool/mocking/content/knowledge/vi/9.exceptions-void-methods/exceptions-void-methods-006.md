# `doAnswer` để mô phỏng tác dụng phụ của phương thức `void`

Một phương thức Java trả về `void` không trả kết quả trực tiếp cho người gọi, nhưng vẫn có thể tạo ra **tác dụng phụ**: gửi sự kiện, ghi dữ liệu vào một đối tượng được truyền vào, cập nhật trạng thái hoặc gọi callback. Khi viết unit test với Mockito, ta cần phân biệt hai nhu cầu: **xác minh một lời gọi đã diễn ra** và **mô phỏng tác dụng phụ của dependency để mã đang kiểm thử tiếp tục chạy theo kịch bản**.

Với mock thông thường, phương thức `void` chưa được stub mặc định không thực thi hành vi thật. Khi chỉ cần kiểm tra service đã gửi một thông báo, `verify` và đôi khi `ArgumentCaptor` có thể là đủ. Nhưng nếu service phải nhận một callback, đọc nội dung do dependency ghi vào `Writer` hoặc phản ứng với trạng thái do dependency làm thay đổi, ta có thể dùng **`doAnswer`** để cung cấp hành vi có chủ đích.

Bài học thuộc chương **Ngoại lệ và phương thức void** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành với Java, JUnit 5 và Mockito; lựa chọn đúng giữa `doAnswer`, `doNothing`, `doThrow` và `verify`; hiểu cách dùng argument matcher; và tránh tạo test gắn chặt với cách cài đặt nội bộ khi refactor.

## 1. `void` trên mock mặc định làm gì?

Giả sử hệ thống có cổng phát sự kiện:

```java
interface EventPublisher {
    void publish(DomainEvent event);
}

record DomainEvent(String orderId, String type) {}
```

Với Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

EventPublisher publisher = mock(EventPublisher.class);

publisher.publish(new DomainEvent("O-42", "ORDER_PAID"));
verify(publisher).publish(new DomainEvent("O-42", "ORDER_PAID"));
```

Mock **ghi nhận** lời gọi để `verify(...)` kiểm tra, nhưng nó không gửi sự kiện thật ra message broker. Không cần khai báo `doNothing()` chỉ để vô hiệu hóa một phương thức `void` trên mock thông thường.

Hơn nữa, không thể dùng cách stubbing giá trị trả về cho phương thức `void`:

```java
// Sai: publish(...) có kiểu void nên không thể dùng làm biểu thức cho when(...).
// when(publisher.publish(event)).thenReturn(...);
```

Mockito cung cấp nhóm API dạng `do...().when(mock).voidMethod(...)`, gồm `doNothing`, `doThrow`, `doAnswer`. Trong đó, `doAnswer` cho phép định nghĩa **hành vi tùy chỉnh khi phương thức được gọi**.

## 2. Cơ chế `doAnswer`: hành vi chạy khi dependency được gọi

Cú pháp:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;

doAnswer(invocation -> {
    DomainEvent event = invocation.getArgument(0, DomainEvent.class);
    System.out.println("Test publisher nhận: " + event);
    return null;
}).when(publisher).publish(any(DomainEvent.class));
```

Đọc từ trái sang phải:

1. `doAnswer(...)` đăng ký một `Answer`, tức khối xử lý lời gọi giả lập.
2. `when(publisher).publish(...)` chỉ định mock và phương thức cần áp dụng.
3. `any(DomainEvent.class)` cho phép lời gọi `publish` với đối tượng `DomainEvent` khác `null` khớp stub.
4. Khi **mã đang được kiểm thử gọi** `publisher.publish(event)`, Mockito chạy lambda trong `doAnswer`.
5. `invocation.getArgument(0, DomainEvent.class)` lấy đối số thứ nhất (chỉ số bắt đầu từ 0) theo kiểu mong đợi.
6. Vì `publish` trả về `void`, lambda kết thúc bằng **`return null;`**.

Lưu ý: `doAnswer` **không thực thi lambda ngay tại bước khai báo stub**. Hành vi bên trong chỉ xảy ra khi có một lời gọi khớp sau đó. Nếu không có lời gọi nào, danh sách ghi nhận, callback hay thay đổi trạng thái trong lambda đều không diễn ra.

```mermaid
flowchart TD
    A["Khai báo doAnswer(...).when(mock).voidMethod(matcher)"] --> B["Gọi phương thức của service đang test"]
    B --> C{"Service có gọi voidMethod với đối số khớp?"}
    C -- "Không" --> D["Không chạy Answer"]
    C -- "Có" --> E["Mockito tạo InvocationOnMock"]
    E --> F["Answer đọc đối số, mô phỏng tác dụng phụ"]
    F --> G["return null cho void"]
    G --> H["Service tiếp tục thực thi"]
```

### Đọc thông tin từ `InvocationOnMock`

Đối tượng `invocation` trong lambda thường có các khả năng sau:

| API | Ý nghĩa |
| --- | --- |
| `getArgument(0)` | Trả đối số đầu tiên; Java có thể suy luận kiểu qua biến nhận |
| `getArgument(0, DomainEvent.class)` | Trả đối số đầu tiên theo kiểu `DomainEvent` |
| `getArguments()` | Lấy mảng các đối số của lời gọi |
| `getMock()` | Xem đối tượng mock nhận lời gọi |
| `getMethod()` | Xem thông tin phản chiếu của phương thức đã được gọi |
| `callRealMethod()` | Gọi phương thức thực nếu mock/spy và cấu hình cho phép; cần rất thận trọng với tác dụng phụ |

Phần lớn unit test chỉ cần `getArgument(...)`. Không nên dựa vào tên phương thức, tên lớp hay chi tiết reflection trong `Answer` nếu một matcher và vài đối số đã đủ mô tả kịch bản.

## 3. Ví dụ 1: mô phỏng việc ghi sự kiện vào bộ nhớ

Giả sử service phát sự kiện sau khi xử lý đơn hàng. Ta muốn kiểm tra sự kiện đã được “gửi” tới một publisher giả, **không cần message broker thật**.

Mã nghiệp vụ (dùng `record`, phù hợp Java 16 trở lên; ví dụ dùng Java 17):

```java
import java.util.Objects;

interface EventPublisher {
    void publish(DomainEvent event);
}

record DomainEvent(String orderId, String type) {}

final class OrderService {
    private final EventPublisher publisher;

    OrderService(EventPublisher publisher) {
        this.publisher = Objects.requireNonNull(publisher);
    }

    void markPaid(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId phải có giá trị");
        }
        publisher.publish(new DomainEvent(orderId, "ORDER_PAID"));
    }
}
```

Test dùng `doAnswer` để ghi lại sự kiện vào một danh sách do test sở hữu:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class OrderServiceTest {
    @Test
    void publishesPaidEventIntoFakeCollector() {
        EventPublisher publisher = mock(EventPublisher.class);
        List<DomainEvent> published = new ArrayList<>();

        doAnswer(invocation -> {
            DomainEvent event =
                invocation.getArgument(0, DomainEvent.class);
            published.add(event);
            return null;
        }).when(publisher).publish(any(DomainEvent.class));

        OrderService service = new OrderService(publisher);
        service.markPaid("O-42");

        assertEquals(
            List.of(new DomainEvent("O-42", "ORDER_PAID")),
            published
        );
    }
}
```

Điều được kiểm tra ở đây là **tác dụng phụ do mock mô phỏng**: khi service gọi publisher, một đối tượng `DomainEvent` được thêm vào danh sách. Test không dùng mạng, database hay hệ thống hàng đợi. Collection được tạo mới bên trong test, tránh dùng trạng thái `static` gây rò rỉ giữa các test.

Đoạn `doAnswer` chỉ cần hành vi tối thiểu: đưa đối số nhận được vào danh sách. Không nên sao chép toàn bộ logic phát sự kiện thực, tính retry hoặc serialization của message broker vào lambda, vì khi đó test có thể chỉ đang kiểm thử bản mô phỏng do chính mình viết.

**Tại sao không thêm `verify(publisher).publish(...)` vào test này?** Assertion trên `published` đã chứng minh lời gọi tương ứng tạo ra tác dụng phụ mong đợi. Verify bổ sung cùng một chi tiết thường dư thừa. Chỉ thêm nếu số lần gọi hoặc cách gửi là một yêu cầu độc lập.

## 4. Khi chỉ cần kiểm tra lời gọi: `verify` và `ArgumentCaptor` đơn giản hơn

Với cùng `OrderService`, nếu không cần thay đổi trạng thái nào để mã đang test tiếp tục chạy, chỉ muốn kiểm tra sự kiện được truyền sang publisher, ta thường **không cần `doAnswer`**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderServiceCaptorTest {
    @Test
    void sendsDomainEventWithExpectedFields() {
        EventPublisher publisher = mock(EventPublisher.class);
        OrderService service = new OrderService(publisher);

        service.markPaid("O-42");

        ArgumentCaptor<DomainEvent> captor =
            ArgumentCaptor.forClass(DomainEvent.class);
        verify(publisher).publish(captor.capture());

        assertEquals("O-42", captor.getValue().orderId());
        assertEquals("ORDER_PAID", captor.getValue().type());
    }
}
```

`ArgumentCaptor` thu thập đối số từ lịch sử tương tác đã ghi nhận, còn `doAnswer` thực thi một hành vi tùy chỉnh **ngay khi lời gọi xảy ra**. Khi chỉ muốn kiểm tra đối số, `verify(publisher).publish(new DomainEvent(...))` còn ngắn hơn nếu kiểu dữ liệu hỗ trợ so sánh giá trị hợp lệ, ví dụ `record`.

| Cần kiểm thử gì? | Công cụ thích hợp |
| --- | --- |
| Chỉ cần xác minh một method `void` đã được gọi với dữ liệu đúng | `verify(...)`; thêm `ArgumentCaptor` nếu đối số phức tạp |
| Cần giả lập một method `void` không làm gì | Mock thông thường đã làm như vậy; `doNothing()` chủ yếu hữu ích trong hoàn cảnh đặc biệt |
| Cần mô phỏng một method `void` luôn ném lỗi | `doThrow(...)` |
| Cần cập nhật trạng thái hoặc gọi callback khi method `void` được gọi | `doAnswer(...)` |
| Cần một cộng tác viên có trạng thái và quy tắc phức tạp | Cân nhắc một **fake** nhỏ, dễ hiểu hơn lambda dài |

## 5. Ví dụ 2: mô phỏng callback từ API trả về `void`

Một số API gửi yêu cầu rồi thông báo kết quả bằng callback thay vì trả trực tiếp. Để unit test lớp điều phối, ta có thể dùng `doAnswer` để gọi callback như thể dependency đã báo thành công hoặc thất bại.

Mã nghiệp vụ:

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;

interface MailTransport {
    void send(String recipient, String subject, Consumer<Boolean> onComplete);
}

final class WelcomeService {
    private final MailTransport transport;

    WelcomeService(MailTransport transport) {
        this.transport = transport;
    }

    CompletableFuture<Boolean> sendWelcome(String email) {
        CompletableFuture<Boolean> result = new CompletableFuture<>();
        transport.send(email, "Welcome", result::complete);
        return result;
    }
}
```

### 5.1. Gọi callback ngay lập tức

```java
import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class WelcomeServiceTest {
    @Test
    void completesResultWhenTransportReportsSuccess() {
        MailTransport transport = mock(MailTransport.class);

        doAnswer(invocation -> {
            Consumer<Boolean> onComplete = invocation.getArgument(2);
            onComplete.accept(true);
            return null;
        }).when(transport).send(
            eq("dev@example.test"),
            eq("Welcome"),
            any()
        );

        WelcomeService service = new WelcomeService(transport);
        CompletableFuture<Boolean> result =
            service.sendWelcome("dev@example.test");

        assertTrue(result.isDone());
        assertTrue(result.join());
    }
}
```

`invocation.getArgument(2)` lấy callback ở vị trí thứ ba. `onComplete.accept(true)` mô phỏng kết quả thành công; khi đó `CompletableFuture` của service hoàn tất. Đây là tác dụng phụ thực sự cần cho **luồng xử lý của lớp đang test**. Một mock `void` mặc định không làm gì sẽ không kích hoạt callback, dẫn đến future chưa hoàn tất.

Ví dụ trên mô phỏng callback **đồng bộ** ngay trong lời gọi `send(...)`. Nó kiểm tra cách service chuyển kết quả callback thành future, **không chứng minh tính đúng đắn của xử lý đa luồng thực**.

### 5.2. Chủ động điều khiển thời điểm callback

Nếu muốn chứng minh service chưa hoàn tất trước khi nhận callback, ta có thể **giữ callback rồi gọi nó từ chính test**, không cần `Thread.sleep` hay tạo thread nền:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class WelcomeServiceDeferredTest {
    @Test
    void waitsForCallbackAndThenExposesFailure() {
        MailTransport transport = mock(MailTransport.class);
        AtomicReference<Consumer<Boolean>> callbackRef =
            new AtomicReference<>();

        doAnswer(invocation -> {
            callbackRef.set(invocation.getArgument(2));
            return null;
        }).when(transport).send(anyString(), anyString(), any());

        CompletableFuture<Boolean> result =
            new WelcomeService(transport).sendWelcome("dev@example.test");

        assertFalse(result.isDone());
        assertNotNull(callbackRef.get());

        callbackRef.get().accept(false);

        assertTrue(result.isDone());
        assertFalse(result.join());
    }
}
```

Đây là kiểm thử xác định (*deterministic*): test tự kiểm soát thời điểm kích hoạt callback. Nó không thay thế test tích hợp kiểm tra network, thread-safety hoặc race condition của transport thật. Khi code nghiệp vụ dùng timeout, cancellation hay executor, cần những kịch bản riêng thay vì mặc định mọi callback xảy ra tức thì.

## 6. Ví dụ 3: mô phỏng việc ghi vào một `Writer` do caller cung cấp

Một dependency có thể có kiểu trả về `void` nhưng tạo dữ liệu qua một đối số có thể thay đổi. Ví dụ, bộ định dạng báo cáo ghi nội dung vào `Writer`; service muốn lấy văn bản sau khi dependency hoàn tất.

```java
import java.io.IOException;
import java.io.StringWriter;
import java.io.Writer;

interface ReportFormatter {
    void write(String orderId, Writer target) throws IOException;
}

final class GenerateReportService {
    private final ReportFormatter formatter;

    GenerateReportService(ReportFormatter formatter) {
        this.formatter = formatter;
    }

    String generate(String orderId) throws IOException {
        StringWriter output = new StringWriter();
        formatter.write(orderId, output);
        return output.toString();
    }
}
```

Test mô phỏng thao tác ghi vào đối số `Writer`:

```java
import java.io.IOException;
import java.io.Writer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class GenerateReportServiceTest {
    @Test
    void returnsContentWrittenByFormatter() throws IOException {
        ReportFormatter formatter = mock(ReportFormatter.class);

        doAnswer(invocation -> {
            String orderId = invocation.getArgument(0);
            Writer target = invocation.getArgument(1);
            target.write("ORDER:" + orderId);
            return null;
        }).when(formatter).write(eq("O-42"), any(Writer.class));

        GenerateReportService service = new GenerateReportService(formatter);

        assertEquals("ORDER:O-42", service.generate("O-42"));
    }
}
```

Mock mô phỏng một phần hợp đồng tối thiểu của formatter: nhận mã đơn hàng và ghi dữ liệu vào đối tượng do caller cung cấp. Test kiểm tra `GenerateReportService` trả đúng nội dung mà formatter cung cấp, không cần ghi file thật.

**Giới hạn:** nếu mục tiêu là kiểm tra *định dạng báo cáo thực tế*, hãy kiểm thử triển khai `ReportFormatter` thật bằng `StringWriter`, không tự viết lại thuật toán định dạng trong `doAnswer` rồi khẳng định định dạng thật đúng. Một stub chỉ nên đại diện cho dữ liệu/tác dụng phụ mà bài test cần.

Phương thức `ReportFormatter.write(...)` khai báo `throws IOException`, vì vậy test cũng khai báo `throws IOException`. Trong lambda của Mockito, `Answer` cho phép ném ngoại lệ; với checked exception, hãy bảo đảm loại ngoại lệ phù hợp hợp đồng method đang stub. Đừng tùy tiện ném checked exception không được method khai báo.

## 7. Mô phỏng ngoại lệ với `doAnswer` và khi nào dùng `doThrow`

`doAnswer` có thể ném exception để mô phỏng lỗi có điều kiện theo đối số:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

EventPublisher publisher = mock(EventPublisher.class);

doAnswer(invocation -> {
    DomainEvent event = invocation.getArgument(0);
    if ("BLOCKED".equals(event.orderId())) {
        throw new IllegalStateException("Không thể phát sự kiện");
    }
    return null;
}).when(publisher).publish(any(DomainEvent.class));
```

Nếu gọi `publisher.publish(new DomainEvent("BLOCKED", "ORDER_PAID"))`, mock ném `IllegalStateException`. Đối với mã đang test, lỗi này sẽ lan truyền nếu mã nghiệp vụ không bắt hoặc xử lý nó. Trong test, dùng `assertThrows(...)` để kiểm tra khi lỗi là hành vi mong đợi.

Tuy nhiên, nếu **mọi lời gọi đều phải ném cùng một lỗi**, `doThrow` ngắn gọn hơn:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Không thể phát sự kiện"))
    .when(publisher).publish(any(DomainEvent.class));
```

Đừng dùng `doAnswer` chỉ để thay `doThrow` bằng một lambda dài không có điều kiện. Ngược lại, khi một phương thức `void` vừa cập nhật đối tượng đầu ra vừa báo lỗi trong những tình huống riêng, `doAnswer` có thể giúp mô tả kịch bản một cách tập trung.

## 8. `doAnswer` với spy: tránh gọi hành vi thực không mong muốn

Với `spy`, phương thức chưa được stub thường chạy triển khai thật. Điều này khác với mock thông thường: một `spy.send(...)` có thể thật sự ghi file hoặc gọi dịch vụ nếu đối tượng được theo dõi làm như vậy.

Trong giai đoạn khai báo stub, dùng dạng `doAnswer(...).when(spy).send(...)` để chặn lời gọi dùng cho việc chỉ định method, không chạy phương thức thực **ngay trong lúc setup**:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.spy;

class InMemoryNotifier {
    private final List<String> sent = new ArrayList<>();

    void send(String message) {
        sent.add(message);
    }

    List<String> sentMessages() {
        return List.copyOf(sent);
    }
}

class InMemoryNotifierTest {
    @Test
    void interceptsSelectedCallsButKeepsOtherRealBehavior() {
        InMemoryNotifier notifier = spy(new InMemoryNotifier());

        doAnswer(invocation -> {
            String message = invocation.getArgument(0);
            if (message.startsWith("DRY-RUN:")) {
                return null; // Chặn gửi với tiền tố này.
            }
            return invocation.callRealMethod(); // Có chủ đích gọi hành vi thật.
        }).when(notifier).send(anyString());

        notifier.send("DRY-RUN:test");
        notifier.send("SENT:hello");

        assertEquals(List.of("SENT:hello"), notifier.sentMessages());
    }
}
```

Đoạn trên minh họa cú pháp trong phạm vi test với các static import cần thiết. `invocation.callRealMethod()` được gọi **có chủ đích** cho nhánh được cho phép; nó có thể gây tác dụng phụ thực nên không nên lạm dụng. Với I/O hay API bên ngoài, ưu tiên mock ở ranh giới dependency thay vì spy rồi gọi method thật một cách khó kiểm soát.

`doAnswer` chỉ chặn những lời gọi **khớp stubbing đã khai báo**. Một lời gọi khác trên spy không khớp matcher vẫn có thể chạy triển khai thật.

## 9. Các lỗi dễ gặp khi mô phỏng tác dụng phụ

| Sai lầm | Hệ quả | Cách làm tốt hơn |
| --- | --- | --- |
| Quên `return null;` trong lambda cho method `void` | Lambda không đáp ứng hợp đồng `Answer` hoặc cấu hình không phù hợp | Luôn trả `null` sau khi hoàn tất thao tác tùy chỉnh |
| Nghĩ `doAnswer` chạy ngay khi cấu hình | Kỳ vọng danh sách/callback thay đổi trước lúc service gọi mock | Chỉ kiểm tra tác dụng phụ sau lời gọi phương thức đang test |
| Không kiểm tra điều kiện matcher | Lời gọi thực tế không khớp stub, callback không chạy | Soát `eq`, `any` và kiểu tham số; dùng matcher cho mọi đối số khi đã dùng một matcher |
| Dùng `doAnswer` chỉ để đếm lời gọi | Test dài và khó đọc | Dùng `verify(mock, times(n))` khi số lần gọi là yêu cầu thực sự |
| Dùng `doAnswer` chỉ để xem nội dung đối số | Dư thêm mutable state ở test | Dùng `ArgumentCaptor` trong `verify` |
| Dựng cả triển khai dịch vụ ngoài trong `Answer` | Test phụ thuộc vào bản mô phỏng phức tạp, khó duy trì | Chỉ mô phỏng tác dụng phụ tối thiểu hoặc xây fake có hợp đồng rõ |
| Dùng trạng thái `static` giữa các test | Test ảnh hưởng lẫn nhau, nhất là khi chạy song song | Mỗi test tạo collection hoặc callback holder mới |
| Kích hoạt callback rồi `Thread.sleep(...)` chờ một khoảng cố định | Test dễ chập chờn do môi trường | Dùng `CompletableFuture`, latch hoặc gọi callback trực tiếp từ test theo kịch bản |
| Dùng `doAnswer` để che lỗi Byte Buddy/mock maker | Lỗi tạo mock vẫn không được xử lý | Chẩn đoán dependency và cấu hình Mockito trước |
| Xác minh mọi lời gọi nội bộ sau khi dùng `doAnswer` | Test dễ hỏng khi refactor không thay đổi hành vi | Chỉ assert kết quả và verify tương tác thuộc hợp đồng |

### Lưu ý về matcher và `null`

`any(DomainEvent.class)` trong Mockito hiện đại khớp với đối số `DomainEvent` không phải `null`. Nếu cần mô phỏng trường hợp `null`, dùng matcher phù hợp như `isNull()`. Khi một lời gọi có nhiều tham số và dùng matcher cho ít nhất một tham số, hãy dùng matcher cho **tất cả** tham số cùng lời gọi, ví dụ `send(eq("dev@example.test"), eq("Welcome"), any())`.

### Lưu ý về tính đồng bộ và luồng

Mặc định, nội dung `Answer` chạy trong ngữ cảnh lời gọi vào mock. Nếu mã đang kiểm thử gọi mock từ thread khác, lambda cũng có thể chạy trên thread đó; đừng mặc định collection thông thường trong test sẽ an toàn khi nhiều thread cùng sửa. Trong bài test đơn luồng ở trên, `ArrayList` và `AtomicReference` được dùng theo phạm vi minh họa cụ thể. Khi kiểm thử xử lý đồng thời thật sự, phải thiết kế cơ chế đồng bộ, chờ và xác minh riêng, không dùng `Thread.sleep` như phương pháp chính.

## 10. Quy trình chọn công cụ cho phương thức `void`

Khi một dependency có phương thức `void`, có thể ra quyết định theo thứ tự:

1. **Tác dụng phụ thực có cần được mô phỏng để service tiếp tục chạy không?** Nếu không, mock mặc định đã đủ để cô lập dependency.
2. **Chỉ cần xác minh method đã nhận dữ liệu đúng?** Dùng `verify`; nếu đối số là object phức tạp, cân nhắc `ArgumentCaptor`.
3. **Cần làm thay đổi một đối tượng được truyền vào hoặc kích hoạt callback?** Dùng `doAnswer`, với lambda ngắn và `return null;`.
4. **Cần mô phỏng lỗi?** Nếu lỗi cố định, dùng `doThrow`; nếu phụ thuộc đối số hoặc trạng thái, có thể dùng `doAnswer`.
5. **Đang dùng spy?** Đảm bảo những lời gọi không khớp stub không vô tình chạy I/O thật; cân nhắc thay spy bằng mock ở ranh giới phù hợp.
6. **Có nhiều pha, retry hoặc trạng thái phức tạp?** Một fake đơn giản và kiểm thử ở mức hợp đồng có thể rõ ràng hơn các lambda có điều kiện lồng nhau.
7. **Assertion có chịu được refactor không?** Ưu tiên hành vi quan sát được và dữ liệu ở ranh giới; không buộc test vào thứ tự gọi hay số bước nội bộ không thuộc yêu cầu.

### Tự kiểm tra

**Câu 1.** Với `@Mock EventPublisher publisher`, cần `doNothing` trước khi gọi `publisher.publish(event)` để ngăn gửi lên broker thật không?

**Trả lời:** Không. Phương thức `void` chưa stub trên mock thông thường mặc định không chạy triển khai thật. `verify` có thể kiểm tra đã có lời gọi.

**Câu 2.** Vì sao một lambda trong `doAnswer` chưa thêm phần tử vào `List` ngay khi test vừa chạy xong đoạn stubbing?

**Trả lời:** `doAnswer` chỉ đăng ký hành vi; lambda thực thi sau đó khi có lời gọi vào mock khớp với stubbing.

**Câu 3.** Với `void send(String, Consumer<Boolean>)`, làm sao mô phỏng việc callback báo thành công?

**Trả lời:** Dùng `doAnswer`, lấy đối số callback bằng `invocation.getArgument(1)`, gọi `accept(true)` rồi `return null;`.

**Câu 4.** Nếu chỉ cần biết service đã truyền một `DomainEvent` có `orderId` chính xác, bắt buộc dùng `doAnswer` không?

**Trả lời:** Không. `verify` kết hợp `ArgumentCaptor<DomainEvent>` hoặc so sánh trực tiếp với đối tượng có `equals` thích hợp thường đơn giản hơn.

**Câu 5.** Tại sao một Answer viết lại thuật toán tính phí hoặc retry của service ngoài có thể là ý tưởng không tốt?

**Trả lời:** Test sẽ phụ thuộc vào một bản triển khai mô phỏng phức tạp do chính test tạo ra, không bảo đảm triển khai thực hoạt động tương tự và dễ vỡ khi mã đổi. Chỉ mô phỏng tác dụng phụ tối thiểu mà kịch bản cần.

**Ghi nhớ:** `doAnswer(...).when(mock).voidMethod(...)` dùng để **mô phỏng tác dụng phụ khi lời gọi `void` thực sự xảy ra**: ghi vào bộ nhớ, thay đổi đối số, kích hoạt callback hoặc ném lỗi có điều kiện. Nếu chỉ cần xác minh một lời gọi, dùng `verify`/`ArgumentCaptor`; nếu chỉ muốn ném lỗi cố định, dùng `doThrow`. Chọn công cụ nhỏ nhất đủ chứng minh yêu cầu sẽ giúp unit test Mockito rõ ràng, cô lập và bền vững khi refactor.
