# `doNothing` và tình huống cần khai báo tường minh

> **Ngoại lệ và phương thức void — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi viết unit test Java với Mockito, ta thường dùng `when(...).thenReturn(...)` để stub phương thức có giá trị trả về. Với phương thức `void`, cú pháp này không áp dụng. Mockito cung cấp họ API `doNothing`, `doThrow`, `doAnswer` để kiểm soát các lời gọi không trả dữ liệu. Bài này tập trung vào câu hỏi **khi nào `doNothing()` thật sự cần thiết**, cách tránh tác dụng phụ của spy và cách kết hợp assertion, argument matcher, `verify` và `ArgumentCaptor` mà không làm test phụ thuộc quá nhiều vào chi tiết triển khai.

## 1. Hiểu mặc định trước khi viết `doNothing`

Giả sử cổng thông báo của ứng dụng có hợp đồng:

```java
interface NotificationPort {
    void send(String recipient, String subject);
}
```

Khi ta tạo một **mock Mockito thông thường**:

```java
NotificationPort notifications = mock(NotificationPort.class);

notifications.send("lan@example.com", "Order confirmed");

verify(notifications).send("lan@example.com", "Order confirmed");
```

Lời gọi `send(...)` **không thực hiện gửi thông báo thật**, và test vẫn có thể `verify(...)` lời gọi. Lý do: đối với phương thức `void` chưa được stub trên một mock thông thường, câu trả lời mặc định của Mockito là **không làm gì và kết thúc bình thường**. Mockito vẫn ghi nhận tương tác để phục vụ verification.

Vì thế, ở tình huống này:

```java
doNothing().when(notifications)
        .send("lan@example.com", "Order confirmed");
```

là **khai báo tường minh hành vi vốn đã mặc định**. Nó hợp lệ, nhưng thường không cần và làm setup dài hơn. Người mới cần phân biệt ba việc:

| Việc | API | Bản chất |
| --- | --- | --- |
| Tạo đối tượng thay thế | `mock(NotificationPort.class)` | Cô lập phụ thuộc thật; mặc định `void` không có tác dụng phụ. |
| Sắp đặt hành vi | `doNothing().when(mock).send(...)` | Yêu cầu lời gọi `void` khớp kết thúc mà không thực thi hành vi. |
| Kiểm tra đã gọi | `verify(mock).send(...)` | Xác nhận tương tác có xảy ra; **không** phải là stubbing. |

**Điểm mấu chốt:** `doNothing()` không xác nhận SUT đã gọi phương thức. Nếu hợp đồng nghiệp vụ yêu cầu phải gửi một thông báo, test vẫn cần quan sát kết quả hoặc `verify` tương tác có ý nghĩa. Ngược lại, không phải mỗi lời gọi `void` đều đáng verify: ưu tiên hiệu ứng ngoài biên như gửi email, ghi sự kiện hoặc thu tiền.

## 2. Vì sao `when(...).thenReturn(...)` không dùng cho `void`?

Cú pháp sau **không biên dịch trong Java**:

```java
// SAI: không thể truyền một biểu thức void vào when(...).
// when(notifications.send("lan@example.com", "Hello"))
//         .thenReturn(...);
```

`send(...)` có kiểu trả về `void`: nó không tạo ra một giá trị để truyền vào `Mockito.when(T methodCall)`. Vì vậy, Mockito cung cấp họ cú pháp `doX(...).when(mock).voidMethod(...)`:

```java
doNothing().when(notifications).send("lan@example.com", "Hello");

doThrow(new IllegalStateException("mail service unavailable"))
        .when(notifications).send("lan@example.com", "Hello");

doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    // Xử lý phản hồi phục vụ test, rồi kết thúc như phương thức void.
    return null;
}).when(notifications).send(anyString(), anyString());
```

Trong đoạn minh họa, `doNothing`, `doThrow`, `doAnswer` thuộc `org.mockito.Mockito`, còn `anyString` thuộc `org.mockito.ArgumentMatchers`. Với `doAnswer`, lambda phải trả một giá trị cho kiểu `Answer<?>`; với phương thức `void`, thông thường trả `null`. Đừng nhầm `doReturn(value)` với giải pháp cho `void`: phương thức `void` không có giá trị trả về hợp lệ để stub bằng `doReturn`.

## 3. Khi nào `doNothing()` có giá trị thực tế?

| Tình huống | Có cần `doNothing`? | Lý do |
| --- | --- | --- |
| Mock interface `void` chưa có stub | **Không** | Hành vi mặc định đã không làm gì. |
| Muốn ghi rõ một lời gọi `void` không được thực hiện thật trên **spy** | **Có thể cần** | Spy mặc định gọi phương thức thật; `doNothing` ngăn tác dụng phụ của lời gọi khớp. |
| Muốn lần đầu không làm gì, lần thứ hai ném lỗi | **Có** trong chuỗi stub | `doNothing().doThrow(...).when(mock)...` mô tả các phản hồi liên tiếp. |
| Đang thử tái hiện một giao thức có các lần gọi `void` thay đổi hành vi | **Có thể** | Chuỗi `doNothing`/`doThrow`/`doAnswer` làm rõ kịch bản theo lần gọi. |
| Muốn chắc chắn có gọi `send(...)` | **Không thay thế `verify`** | `doNothing` chỉ thiết lập phản hồi; `verify` mới khẳng định tương tác. |
| Muốn đảm bảo không có lời gọi gửi khi đầu vào sai | **Không** | Dùng `verify(..., never())` hoặc `verifyNoInteractions(...)` sau khi gọi SUT. |

Viết `doNothing` tường minh trên mock có thể làm nổi bật một bước trong bài học hoặc một chuỗi phản hồi, nhưng trong code thực tế đừng rải nó lên mọi phương thức `void`. Với `MockitoExtension` và strict stubbing, một stub tường minh **không hề được sử dụng** còn có thể bị xem là setup thừa.

## 4. Ví dụ hoàn chỉnh JUnit 5 + Mockito: kết quả trước, tương tác sau

Ta kiểm thử `OrderDispatchService`: dịch vụ xác thực email nhận, yêu cầu cổng gửi thông báo, ghi sự kiện và trả biên nhận. Hai phụ thuộc đều có phương thức `void`, nhưng **SUT là đối tượng thật**.

```java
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
class OrderDispatchServiceTest {

    interface NotificationPort {
        void send(String recipient, String subject);
    }

    interface DispatchAudit {
        void record(String orderId);
    }

    static final class DispatchReceipt {
        private final String orderId;
        private final boolean sent;

        DispatchReceipt(String orderId, boolean sent) {
            this.orderId = orderId;
            this.sent = sent;
        }

        String orderId() { return orderId; }
        boolean sent() { return sent; }
    }

    static final class OrderDispatchService {
        private final NotificationPort notifications;
        private final DispatchAudit audit;

        OrderDispatchService(NotificationPort notifications,
                             DispatchAudit audit) {
            this.notifications = notifications;
            this.audit = audit;
        }

        DispatchReceipt dispatch(String orderId, String recipient) {
            if (recipient == null || recipient.isBlank()) {
                throw new IllegalArgumentException("recipient required");
            }

            notifications.send(recipient, "Order " + orderId);
            audit.record(orderId);
            return new DispatchReceipt(orderId, true);
        }
    }

    @Mock NotificationPort notifications;
    @Mock DispatchAudit audit;

    private OrderDispatchService sut;

    @BeforeEach
    void setUp() {
        sut = new OrderDispatchService(notifications, audit);
    }

    @Test
    void gui_thong_bao_va_ghi_nhan_su_kien() {
        // Arrange: KHÔNG cần doNothing cho hai phương thức void trên mock.

        // Act: chạy logic thật của SUT.
        DispatchReceipt receipt =
                sut.dispatch("ORD-42", "lan@example.com");

        // Assert: kiểm tra kết quả quan sát được trước.
        assertEquals("ORD-42", receipt.orderId());
        assertEquals(true, receipt.sent());

        // Verify: hai hiệu ứng qua ranh giới phụ thuộc là yêu cầu nghiệp vụ.
        verify(notifications).send("lan@example.com", "Order ORD-42");
        verify(audit).record("ORD-42");
    }

    @Test
    void tu_choi_email_rong_va_khong_gui_thong_bao() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.dispatch("ORD-43", " ")
        );

        assertEquals("recipient required", error.getMessage());
        verifyNoInteractions(notifications, audit);
    }

    @Test
    void loi_gui_thong_bao_thi_khong_ghi_nhan_da_gui() {
        // Một lời gọi void có thể được stub để ném ngoại lệ.
        doThrow(new IllegalStateException("mail service unavailable"))
                .when(notifications)
                .send("lan@example.com", "Order ORD-44");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.dispatch("ORD-44", "lan@example.com")
        );

        assertEquals("mail service unavailable", error.getMessage());
        verify(notifications).send("lan@example.com", "Order ORD-44");
        verifyNoInteractions(audit);
    }
}
```

Ví dụ sử dụng `String.isBlank()` nên cần **Java 11+**; dự án Java cũ có thể kiểm tra chuỗi trắng bằng cách khác. `@ExtendWith(MockitoExtension.class)` yêu cầu thư viện tích hợp `mockito-junit-jupiter` tương thích với Mockito và JUnit Jupiter; các mock được khởi tạo riêng cho từng lượt test.

Ba kịch bản cho thấy rõ:

1. **Thành công:** không khai báo `doNothing`, vì `void` trên mock vốn không chạy tác dụng phụ. Dịch vụ vẫn tạo biên nhận đúng và lời gọi được ghi nhận để verify.
2. **Đầu vào lỗi:** `assertThrows` kiểm tra kết quả lỗi trước; `verifyNoInteractions` bảo đảm không có hành vi gửi hoặc ghi nhận khi email trống.
3. **Phụ thuộc lỗi:** `doThrow` khiến mock ném exception khi gọi. Test kiểm tra ngoại lệ được truyền ra và audit **không** được ghi sau khi gửi thất bại.

Điều cần chứng minh là **kết quả và hiệu ứng nghiệp vụ**. Nếu sau này dịch vụ thay đổi cách tạo subject nhưng hợp đồng vẫn cho phép, cân nhắc chỉ kiểm tra nội dung subject mà nghiệp vụ cam kết; đừng verify mọi helper nội bộ.

## 5. Trường hợp quan trọng nhất: `doNothing` trên spy

**Spy khác mock thông thường:** với một phương thức chưa được stub, spy thường thực thi **phương thức thật**. Điều này có thể làm thay đổi trạng thái, gửi request, ghi file hoặc kích hoạt tác dụng phụ không mong muốn trong test.

Ví dụ một bộ lưu audit có trạng thái thật:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

class InMemoryAudit {
    private final List<String> ids = new ArrayList<>();

    void record(String id) {
        ids.add(id);
    }

    List<String> entries() {
        return List.copyOf(ids);
    }
}

InMemoryAudit auditSpy = spy(new InMemoryAudit());

doNothing().when(auditSpy).record("ORD-42");

auditSpy.record("ORD-42");

assertTrue(auditSpy.entries().isEmpty()); // record thật KHÔNG chạy.
verify(auditSpy).record("ORD-42");       // Mockito VẪN ghi nhận lời gọi.
```

Đây là một đoạn minh họa thao tác spy, đặt trong phương thức test hoặc một fixture thích hợp; import `org.mockito.Mockito` tương ứng nếu dùng gọi đủ tên. Nếu bỏ `doNothing()`, phương thức `record` thật sẽ thêm `"ORD-42"` vào danh sách. **Đối với spy, `doNothing` thực sự thay đổi hành vi**, còn trên mock thông thường nó thường chỉ ghi lại điều vốn đã mặc định.

Không nên dùng `spy` cho SUT chỉ để ngăn một phương thức nội bộ chạy. Nếu phương thức thật gây I/O hoặc thay đổi global state, hướng bền vững hơn là **đưa phụ thuộc đó qua interface**, rồi inject mock/fake vào SUT. Dùng `doNothing` trên spy khi thực sự cần kiểm soát một phần hành vi đối tượng legacy mà chưa thể tách phụ thuộc.

### Vì sao `doNothing().when(spy)` an toàn hơn `when(spy.voidMethod())`?

`when(spy.voidMethod())` **không hợp lệ về cú pháp Java** vì phương thức không trả giá trị. `doNothing().when(spy).voidMethod()` là dạng cần dùng để stub `void` và ngăn lời gọi thật. Với phương thức có giá trị trả về trên spy, khi muốn tránh gọi phương thức thật trong lúc stub, thường dùng `doReturn(value).when(spy).method()`.

## 6. Tường minh cho các lần gọi liên tiếp: `doNothing().doThrow(...)`

Giả sử một client `void` chấp nhận lần gửi thứ nhất, nhưng thất bại ở lần thứ hai. Việc `doNothing` ở đây mang ý nghĩa **phản hồi của lần gọi đầu trong một chuỗi**:

```java
NotificationPort notifications = mock(NotificationPort.class);

doNothing()
        .doThrow(new IllegalStateException("second send failed"))
        .when(notifications)
        .send("lan@example.com", "Reminder");

notifications.send("lan@example.com", "Reminder"); // Lần 1: bình thường.

IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> notifications.send("lan@example.com", "Reminder")
);

assertEquals("second send failed", error.getMessage());
verify(notifications, times(2)).send("lan@example.com", "Reminder");
```

Đoạn trên là minh họa **cơ chế stub liên tiếp**; cần import `Mockito.mock`, `Mockito.doNothing`, `Mockito.verify`, `Mockito.times`, `Assertions.assertThrows` và `Assertions.assertEquals`. `NotificationPort` là interface đã khai báo ở ví dụ trước. Với chuỗi phản hồi, Mockito dùng phản hồi theo từng lời gọi khớp; sau khi tiêu thụ hết chuỗi, **phản hồi cuối tiếp tục được dùng** (ở đây là ném ngoại lệ).

Trong unit test nghiệp vụ thật, hãy thực thi **SUT** đang gọi cổng nhiều lần rồi assert trạng thái hoặc exception của SUT. Đừng dừng ở việc gọi trực tiếp mock và chứng minh Mockito hoạt động. Một test retry đáng tin cậy cần có yêu cầu retry rõ ràng; không nên mô phỏng số lần gọi chỉ vì code hiện tại vô tình gọi hai lần.

Một chuỗi khác có thể cho phép lần đầu thất bại, lần sau thành công:

```java
doThrow(new IllegalStateException("temporary error"))
        .doNothing()
        .when(notifications)
        .send("lan@example.com", "Reminder");
```

Điều này phù hợp nếu SUT được thiết kế để bắt lỗi tạm thời và thử lại. Khi test, hãy kiểm tra kết quả của cơ chế retry và số lần liên hệ phụ thuộc **theo hợp đồng**, thay vì kiểm tra từng helper triển khai.

## 7. `doAnswer` so với `doNothing`: khi nào phải xử lý lời gọi?

`doNothing` không sinh dữ liệu hoặc tác dụng phụ. Khi cần tạo **phản hồi kiểm thử theo đối số**, Mockito có `doAnswer(...)`:

```java
List<String> recordedRecipients = new ArrayList<>();

doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    recordedRecipients.add(recipient);
    return null; // Phương thức được stub là void.
}).when(notifications).send(anyString(), anyString());
```

`recordedRecipients` là một cấu trúc test local; đoạn minh họa cần `java.util.List`, `java.util.ArrayList`, `Mockito.doAnswer`, `ArgumentMatchers.anyString`. Sau khi **SUT** được thực thi, test có thể assert các recipient đã ghi trong danh sách. Tuy vậy, nếu chỉ muốn kiểm tra **đối số mà SUT truyền vào**, `verify` cùng `ArgumentCaptor` thường ngắn gọn hơn:

```java
ArgumentCaptor<String> recipientCaptor =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> subjectCaptor =
        ArgumentCaptor.forClass(String.class);

verify(notifications).send(
        recipientCaptor.capture(),
        subjectCaptor.capture()
);

assertEquals("lan@example.com", recipientCaptor.getValue());
assertEquals("Order ORD-42", subjectCaptor.getValue());
```

Trong snippet cần import `org.mockito.ArgumentCaptor`. Khi verification có nhiều tham số và dùng matcher như `eq(...)`, `anyString()` hoặc `argThat(...)`, nhớ dùng matcher cho **tất cả tham số trong cùng lời gọi**. Captor hữu ích khi một DTO phức tạp được SUT tự tạo, còn hai tham số `String` đơn giản có thể chỉ cần `verify(notifications).send(expectedRecipient, expectedSubject)`.

Không dùng `doAnswer` để mô phỏng quá nhiều logic thật bên trong mock. Nếu fake trở nên phức tạp, xem lại ranh giới phụ thuộc và dùng một fake độc lập có dữ liệu rõ ràng; không nên sao chép thuật toán của SUT vào test double.

## 8. `doThrow` với `void`: checked và unchecked exception

Khi test một nhánh thất bại, `doThrow` thường phù hợp hơn `doNothing`:

```java
doThrow(new IllegalStateException("service unavailable"))
        .when(notifications)
        .send("lan@example.com", "Order ORD-44");
```

`IllegalStateException` là **unchecked exception**, nên phương thức không cần khai báo `throws`. Với **checked exception**, nguyên tắc Java và Mockito vẫn áp dụng: phương thức được stub phải khai báo loại checked exception tương ứng (hoặc một supertype hợp lệ). Ví dụ:

```java
interface FileSink {
    void write(String content) throws IOException;
}

@Test
void tu_choi_khi_ghi_file_that_bai() throws IOException {
    FileSink sink = mock(FileSink.class);

    doThrow(new IOException("disk unavailable"))
            .when(sink).write("payload");

    IOException error = assertThrows(IOException.class,
            () -> sink.write("payload"));

    assertEquals("disk unavailable", error.getMessage());
}
```

Ví dụ cần import `java.io.IOException`, `org.junit.jupiter.api.Test`, `Assertions.assertThrows`, `Assertions.assertEquals`, `Mockito.mock` và `Mockito.doThrow`. Chữ ký của phương thức test có `throws IOException` vì biểu thức `sink.write(...)` trong lúc thiết lập stub vẫn được Java kiểm tra checked exception ở **thời điểm biên dịch**, dù Mockito không gọi triển khai thật.

Không thể hợp lệ hóa việc ép một phương thức **không khai báo** checked exception ném lỗi checked tùy ý chỉ bằng Mockito. Nếu bài test bị chặn bởi giới hạn chữ ký, hãy chọn ngoại lệ phù hợp với hợp đồng hoặc kiểm thử qua một adapter có hợp đồng lỗi rõ ràng.

## 9. Những nhầm lẫn thường gây test sai hoặc dễ vỡ

| Nhầm lẫn | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| “Mọi `void` mock phải có `doNothing` mới không chạy thật.” | Mock thông thường đã mặc định bỏ qua `void` chưa stub. | Chỉ khai báo khi có mục đích, ví dụ trên spy hoặc trong chuỗi phản hồi. |
| “`doNothing` chứng minh hàm `send` đã được gọi.” | Stubbing không phải verification. | Gọi SUT, assert kết quả và verify hiệu ứng nếu nghiệp vụ yêu cầu. |
| “Dùng `when(voidMethod()).thenReturn(...)`.” | Java không có giá trị `void` truyền vào `when`. | Dùng `doNothing`, `doThrow`, `doAnswer` với `when(mock).voidMethod(...)`. |
| “Spy cũng tự bỏ qua lời gọi `void`.” | Spy thường gọi phương thức thật nếu chưa stub. | Stub có chủ đích hoặc inject mock qua ranh giới interface. |
| “`doNothing` trên mock cho phép bỏ kiểm thử nhánh lỗi.” | Một lời gọi có thể bị thiếu hoặc sai tham số mà stub vẫn tồn tại. | `assertThrows`/assert trạng thái và `verify` ranh giới khi cần. |
| “Có thể dùng `doNothing()` cho phương thức có trả giá trị.” | `doNothing()` chỉ áp dụng cho phương thức `void`; Mockito báo lỗi nếu dùng sai. | Với phương thức trả giá trị, dùng `when(...).thenReturn(...)` hoặc `doReturn(...)`. |
| “Cần `verifyNoMoreInteractions(...)` cho tất cả mock.” | Ràng buộc mọi lời gọi nội bộ khiến test gãy khi refactor hợp lệ. | Chỉ verify ranh giới/tương tác có ý nghĩa, số lần và thứ tự khi thật sự cần. |

### Chú ý về strict stubbing

Với `MockitoExtension`, strict stubbing có thể phát hiện `UnnecessaryStubbingException` nếu bạn khai báo `doNothing` nhưng test **không bao giờ gọi** phương thức khớp. Ví dụ, một test xác thực đầu vào từ chối email trống trước khi dùng `NotificationPort`: đặt `doNothing` trong `@BeforeEach` cho toàn bộ test sẽ tạo setup thừa. Hãy **để mỗi test tự khai báo stub mà nó cần**, và không dùng `lenient()` đại trà để che lỗi setup.

Các mock cũng nên được tạo mới theo từng test; tránh static mock dùng chung làm rò stubbing và lịch sử invocation. Với `MockedStatic` hoặc `MockedConstruction`, dùng `try-with-resources` để đóng phạm vi đúng cách. Những công cụ này giải quyết trường hợp code khó tách phụ thuộc, không thay cho thiết kế dependency injection.

## 10. Quy trình thực hành khi gặp phương thức `void`

1. **Xác định đối tượng là mock hay spy.** Mock thông thường đã không chạy `void` thật; spy có thể chạy.
2. **Xác định hợp đồng của SUT.** Cần trả dữ liệu, thay đổi trạng thái hay gọi một cổng hiệu ứng bên ngoài?
3. **Khởi tạo SUT thật và cô lập phụ thuộc.** Inject mock hoặc fake qua interface; không mock chính logic cần kiểm thử.
4. **Chỉ stub khi cần tạo tình huống.** Bình thường không cần `doNothing` cho mock `void`; dùng `doThrow` để mô phỏng lỗi và `doNothing` trên spy khi phải chặn tác dụng phụ.
5. **Act qua phương thức công khai của SUT.** Không tự gọi mock rồi coi đó là test nghiệp vụ.
6. **Assert kết quả, trạng thái hoặc ngoại lệ trước.** Dùng `assertEquals`, `assertThrows`, hoặc đọc trạng thái fake nếu phù hợp.
7. **Verify tương tác quan trọng sau.** Kiểm tra có/không gửi, số lần nếu cần và đối số nghiệp vụ; dùng `ArgumentCaptor` cho DTO phức tạp.
8. **Đọc lại qua góc nhìn refactor.** Nếu đổi cách triển khai nhưng giữ nguyên hợp đồng, test vẫn nên đúng.

## 11. Tự kiểm tra kiến thức

**1. Một `NotificationPort` được tạo bằng `mock(...)` có `void send(...)`. Không đặt stub nào, gọi `send(...)` sẽ làm gì?**  
Với mock thông thường, lời gọi kết thúc bình thường mà không gửi thật. Mockito vẫn ghi nhận invocation để `verify`.

**2. Tại sao `doNothing().when(mock).send(...)` thường thừa nhưng `doNothing().when(spy).send(...)` có thể cần?**  
Mock `void` chưa stub vốn đã không làm gì; spy mặc định có thể chạy phương thức thật, gây tác dụng phụ cần chặn.

**3. Dùng `doNothing()` rồi không gọi SUT, test có chứng minh đã gửi thông báo chưa?**  
Chưa. `doNothing` chỉ thiết lập phản hồi. Cần thực thi SUT và xác nhận kết quả hoặc lời gọi qua `verify`.

**4. Muốn lần gọi `void` thứ nhất thành công, lần thứ hai ném lỗi, dùng gì?**  
Dùng `doNothing().doThrow(exception).when(mock).voidMethod(...)` rồi test hành vi của SUT qua hai lần gọi.

**5. Một test truyền email sai cần khẳng định gì?**  
Assert lỗi xác thực hoặc kết quả từ chối; nếu hợp đồng yêu cầu không gửi, xác minh cổng gửi chưa được gọi, ví dụ `verifyNoInteractions(notifications)`.

**6. Có thể dùng `doThrow(new IOException(...))` với `void send(...)` không khai báo `throws IOException` không?**  
Không theo hợp đồng checked exception của phương thức; Mockito kiểm tra tính hợp lệ của exception. Dùng loại ngoại lệ phù hợp hoặc sửa abstraction nếu nghiệp vụ thật sự có lỗi checked.

**7. Nếu chỉ cần xem đối số `subject` của lời gọi `send`, nên dùng `doAnswer` hay `ArgumentCaptor`?**  
Thường dùng `verify` với `ArgumentCaptor` hoặc đối số kỳ vọng trực tiếp. `doAnswer` phù hợp khi cần tự thực hiện logic trả lời phức tạp trong lúc mock nhận lời gọi.

**Ghi nhớ:** Phương thức `void` trên **mock thông thường đã mặc định không làm gì**; `doNothing` hữu ích nhất để **chặn phương thức thật của spy** hoặc tạo **chuỗi phản hồi có chủ đích**. Dùng `doThrow` để mô phỏng lỗi, `doAnswer` khi cần xử lý lời gọi, và luôn phân biệt **stubbing** với **verification**. Một test tốt khẳng định kết quả nghiệp vụ trước, rồi kiểm tra những tương tác qua ranh giới thật sự quan trọng.
