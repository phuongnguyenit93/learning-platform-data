# Checked exception và hợp đồng `throws` của phương thức

## Mục tiêu học tập

Trong unit test Java với Mockito, đôi khi ta cần mô phỏng một phụ thuộc bị lỗi: đọc tài liệu thất bại, kết nối bị ngắt hoặc ghi dữ liệu không thành công. Một câu lệnh `thenThrow(...)` hay `doThrow(...)` có thể trông hợp lý nhưng Mockito lại từ chối với thông báo **“Checked exception is invalid for this method!”**. Nguyên nhân thường nằm ở **hợp đồng `throws` của phương thức đang được mock**.

Trong chương **Ngoại lệ và phương thức void** của module thực hành test double/Mockito, bài này giúp bạn:

- Phân biệt **checked exception** và **unchecked exception** trong Java.
- Đọc chữ ký `throws`, xác định ngoại lệ nào được phép khai báo và mô phỏng.
- Dùng `when(...).thenThrow(...)` cho phương thức có giá trị trả về và `doThrow(...).when(...)` cho phương thức `void`.
- Giải thích vì sao Java compiler và Mockito kiểm tra ngoại lệ ở **hai thời điểm khác nhau**.
- Kiểm thử cách SUT truyền tiếp hoặc chuyển đổi ngoại lệ mà không gọi I/O thật.
- Chỉ xác minh tương tác có ý nghĩa, tránh gắn test với quá nhiều chi tiết triển khai.

## 1. Checked exception là gì?

Trong Java, các lớp kế thừa `Throwable` được chia theo cách xử lý của trình biên dịch:

| Loại | Ví dụ | Quy tắc đối với mã gọi |
|---|---|---|
| **Checked exception** | `IOException`, `SQLException`, `ParseException` | Phải **bắt** bằng `try/catch` hoặc **khai báo** bằng `throws` (khi lời gọi có thể ném ngoại lệ đó). |
| **Unchecked exception** | `IllegalArgumentException`, `IllegalStateException`, `NullPointerException` | Không bắt buộc khai báo/bắt; tất cả đều kế thừa `RuntimeException`. |
| **Error** | `OutOfMemoryError`, `StackOverflowError` | Không bắt buộc khai báo/bắt; không nên dùng để mô phỏng lỗi nghiệp vụ thông thường. |

Ví dụ, `IOException` là checked exception:

```java
import java.io.IOException;

interface DocumentPort {
    String fetch(String id) throws IOException;
    void save(String id, String contents) throws IOException;
}
```

Chữ ký `throws IOException` là một phần của **hợp đồng Java**: bất kỳ mã gọi `fetch(...)` hay `save(...)` thông qua kiểu `DocumentPort` đều phải tính đến khả năng phát sinh `IOException`.

```java
void printDocument(DocumentPort port) throws IOException {
    System.out.println(port.fetch("doc-9"));
}
```

Nếu bỏ `throws IOException` ở `printDocument(...)` mà cũng không thêm `try/catch`, Java sẽ báo lỗi biên dịch. Chữ ký `throws` không bảo đảm rằng mọi lời gọi thực tế đều ném lỗi; nó xác định **ngoại lệ checked có thể được truyền ra theo hợp đồng**.

### Kiểu ngoại lệ được phép phải tương thích

Nếu phương thức khai báo `throws IOException`, nó có thể ném `IOException` hoặc **lớp con** như `FileNotFoundException`; không thể tùy tiện thay bằng `SQLException` vì hai lớp không nằm trong quan hệ kế thừa đó. Khai báo `throws Exception` rộng hơn có thể bao phủ cả hai, nhưng API thường nên nêu ngoại lệ cụ thể để người gọi hiểu đúng nguyên nhân lỗi.

Một phương thức override không được **mở rộng** tập checked exception so với phương thức cha/interface. Ví dụ `fetch(...)` của một implementation được phép chỉ khai báo `FileNotFoundException`, hoặc không khai báo checked exception nào; nó không được tự thêm `throws SQLException` nếu interface chỉ cho `IOException`.

## 2. Hai tầng quy tắc khi stubbing với Mockito

Mockito nhận yêu cầu cấu hình stubbing trong code Java, nhưng điều đó không xóa các quy tắc ngôn ngữ Java:

1. **Java compiler** kiểm tra lời gọi tới phương thức: nếu chữ ký có `throws IOException`, test phải xử lý hoặc khai báo checked exception đó. Quy tắc này áp dụng ngay cả khi đối tượng được gọi là mock và chưa có I/O thật.
2. **Mockito** kiểm tra ngoại lệ bạn yêu cầu mock ném: checked exception phải **phù hợp với hợp đồng `throws`** của phương thức đang được stub. Nếu không, Mockito có thể ném `MockitoException` ngay lúc thiết lập stub.

Hãy phân biệt rõ:

```java
// Java thấy fetch(...) khai báo throws IOException.
// Vì thế phương thức chứa dòng này cần catch/throws IOException.
when(port.fetch("doc-9")).thenThrow(new IOException("timeout"));
```

Với một phương thức **không** khai báo `throws IOException`, câu lệnh `thenThrow(new IOException(...))` vẫn có thể **biên dịch được**, bởi chữ ký API `thenThrow` nhận `Throwable`. Nhưng Mockito sẽ **từ chối checked exception không hợp lệ khi cấu hình stub**. Hai cơ chế có thời điểm và nhiệm vụ khác nhau.

## 3. Chuẩn bị SUT: logic thật và phụ thuộc giả

Ta dùng một ví dụ xuyên suốt. `DocumentService` có nhiệm vụ lấy tài liệu, chuẩn hóa nội dung và gửi nội dung cần lưu. Thao tác đọc/ghi do `DocumentPort` thực hiện:

```java
import java.io.IOException;
import java.util.Objects;

final class DocumentService {
    private final DocumentPort port;

    DocumentService(DocumentPort port) {
        this.port = Objects.requireNonNull(port);
    }

    String loadTitle(String id) throws IOException {
        return port.fetch(id).trim();
    }

    void publish(String id, String contents) throws IOException {
        if (contents == null || contents.isBlank()) {
            throw new IllegalArgumentException("contents must not be blank");
        }
        port.save(id, contents);
    }
}
```

**Ý nghĩa thiết kế:** `DocumentService` là **SUT thật** cần kiểm thử, còn `DocumentPort` là phụ thuộc được thay bằng Mockito mock. Ta không cần đọc file hoặc gửi HTTP thật để kiểm tra service có phản ứng đúng với lỗi I/O hay không.

Để chạy các ví dụ test bên dưới, dự án dùng **Java 17+**, **JUnit Jupiter (JUnit 5)**, **Mockito Core** và **`mockito-junit-jupiter`**. `@ExtendWith(MockitoExtension.class)` khởi tạo các field `@Mock` trước mỗi lượt test.

## 4. `thenThrow(...)` với phương thức có giá trị trả về

Vì `DocumentPort.fetch(String)` trả `String` và khai báo `throws IOException`, ta có thể stub một `IOException` hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DocumentLoadTest {
    @Mock DocumentPort port;

    @Test
    void propagatesCheckedExceptionFromFetch() throws IOException {
        when(port.fetch("doc-9"))
            .thenThrow(new IOException("storage unavailable"));

        DocumentService service = new DocumentService(port);

        IOException actual = assertThrows(
            IOException.class,
            () -> service.loadTitle("doc-9")
        );
        assertEquals("storage unavailable", actual.getMessage());
    }

    @Test
    void returnsTrimmedDocumentWhenFetchSucceeds() throws IOException {
        when(port.fetch("doc-9")).thenReturn("  Hello  ");
        DocumentService service = new DocumentService(port);

        assertEquals("Hello", service.loadTitle("doc-9"));
    }
}
```

Test đầu tiên sắp xếp `port.fetch(...)` ném checked exception, gọi **logic thật** của `DocumentService`, rồi kiểm tra ngoại lệ được truyền ra. Test thứ hai bảo vệ hành vi thành công: service phải gọi `trim()` trên nội dung được fetch.

**Vì sao hai phương thức test khai báo `throws IOException`?** Trong dòng `when(port.fetch("doc-9"))`, lời gọi `fetch(...)` vẫn xuất hiện trong mã Java với chữ ký có `throws IOException`. Compiler bắt buộc phần setup xử lý checked exception, dù khi chạy mock sẽ không truy cập storage thật.

Với một test JUnit, `@Test void testName() throws IOException` là cách viết hợp lệ để xử lý ngoại lệ từ phần arrange. Nhưng khi gọi SUT **bên trong** `assertThrows(..., () -> ...)`, lambda được JUnit chấp nhận ném `Throwable`; riêng lời gọi nằm trong lambda đó không buộc phương thức test khai báo `throws`.

### Lớp con của checked exception

Vì `FileNotFoundException` kế thừa `IOException`, cấu hình sau cũng hợp lệ:

```java
when(port.fetch("missing"))
    .thenThrow(new java.io.FileNotFoundException("not found"));
```

Mockito cũng hỗ trợ nhiều biến thể, ví dụ `thenThrow(IOException.class)`. Khi cần kiểm tra message hoặc cause cụ thể, tạo **instance** ngoại lệ rõ ràng sẽ dễ đọc hơn.

## 5. Phương thức `void`: dùng `doThrow(...).when(...)`

`DocumentPort.save(...)` trả `void`, vì vậy cú pháp sau **không hợp lệ về mặt Java**:

```java
// Sai: when(...) cần biểu thức có giá trị, trong khi save(...) trả void.
// when(port.save("doc-9", "Hello")).thenThrow(new IOException("disk full"));
```

Để mô phỏng lỗi của phương thức `void`, dùng họ `doThrow(...).when(mock)...`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DocumentPublishTest {
    @Mock DocumentPort port;

    @Test
    void propagatesCheckedExceptionFromVoidSave() throws IOException {
        doThrow(new IOException("disk full"))
            .when(port).save("doc-9", "Hello");
        DocumentService service = new DocumentService(port);

        IOException actual = assertThrows(
            IOException.class,
            () -> service.publish("doc-9", "Hello")
        );

        assertEquals("disk full", actual.getMessage());
        verify(port).save("doc-9", "Hello");
    }
}
```

Việc mock ghi nhận lời gọi ngay cả khi lời gọi đó ném ngoại lệ; do đó `verify(port).save(...)` có thể thành công sau `assertThrows`. Tuy nhiên, nếu mục tiêu chỉ là **lỗi I/O được truyền ra**, assertion trên ngoại lệ đã là trọng tâm; chỉ thêm `verify` khi việc gọi đúng `save` là phần hợp đồng mà test cần bảo vệ.

Đối với mock bình thường, phương thức `void` **mặc định không làm gì**. Không cần `doNothing()` chỉ để cấu hình lại hành vi này:

```java
// Mock void không có stubbing: mặc định không làm gì.
DocumentPort port = org.mockito.Mockito.mock(DocumentPort.class);
port.save("doc-9", "Hello"); // Chỉ là lời gọi tới mock.
```

Trong ví dụ trên, nếu đặt lệnh trực tiếp vào một phương thức, compiler vẫn yêu cầu **`throws IOException` hoặc `try/catch`**, vì `save` khai báo checked exception. Với **spy**, `doNothing().when(spy).save(...)` có thể hữu ích để ngăn phương thức `void` thật gây side effect, nhưng cần cô lập kỹ vì các phương thức chưa stub của spy vẫn chạy thật.

## 6. Mockito từ chối checked exception không có trong hợp đồng

Xét một interface không khai báo `throws`:

```java
interface AuditSink {
    void record(String event);
    String lastEvent();
}
```

Các cấu hình dưới đây **sai** nếu cố buộc `AuditSink` ném `IOException` (một checked exception):

```java
AuditSink audit = org.mockito.Mockito.mock(AuditSink.class);

// Có thể biên dịch, nhưng Mockito từ chối khi thiết lập stub:
// doThrow(new IOException("disk full")).when(audit).record("CREATED");
// when(audit.lastEvent()).thenThrow(new IOException("disk full"));
```

Không phải vì Mockito “không hỗ trợ checked exception”, mà vì **`record` và `lastEvent` không công bố `throws IOException`**. Mockito không cho mock tạo ra một checked exception mà phương thức không được phép ném theo hợp đồng.

| Chữ ký phương thức | Ngoại lệ cấu hình | Kết quả |
|---|---|---|
| `String fetch(String id) throws IOException` | `new IOException(...)` | Hợp lệ |
| `String fetch(String id) throws IOException` | `new FileNotFoundException(...)` | Hợp lệ, là lớp con của `IOException` |
| `String fetch(String id) throws IOException` | `new SQLException(...)` | Không hợp lệ, Mockito từ chối |
| `String lastEvent()` | `new IOException(...)` | Không hợp lệ, Mockito từ chối |
| `String lastEvent()` | `new IllegalStateException(...)` | Hợp lệ về mặt loại ngoại lệ, vì unchecked |
| `void record(String event)` | `new IllegalStateException(...)` dùng với `doThrow` | Hợp lệ về mặt loại ngoại lệ |

**Cách sửa đúng** phụ thuộc vào hợp đồng thực tế:

- Nếu thao tác theo thiết kế **có thể báo lỗi I/O checked**, khai báo `throws IOException` trên interface/API thích hợp và để người gọi xử lý.
- Nếu API cố ý **không để lộ checked exception**, adapter phải chuyển lỗi I/O thành một **unchecked exception có ý nghĩa**, hoặc trả kết quả lỗi theo thiết kế; test mô phỏng loại lỗi đó.
- Nếu chỉ muốn test tình huống “không tìm thấy” hoặc “dữ liệu không hợp lệ”, hãy dùng ngoại lệ phù hợp với **ngữ nghĩa** của API, không tự ý chọn `IOException`.

Chẳng hạn, `UncheckedIOException` là một wrapper unchecked cho `IOException`, nhưng chỉ dùng khi lựa chọn chuyển đổi lỗi I/O phù hợp với hợp đồng ứng dụng.

### Hợp đồng của interface và class triển khai

Một chi tiết dễ bỏ sót: lớp triển khai có thể **thu hẹp** `throws` so với interface:

```java
import java.io.IOException;

interface Reader {
    String read() throws IOException;
}

class CachedReader implements Reader {
    @Override
    public String read() {
        return "cached";
    }
}
```

Nếu biến có kiểu `Reader`, Java yêu cầu xử lý `IOException` khi gọi `read()`. Nếu biến có kiểu `CachedReader`, lời gọi `read()` không cần xử lý checked exception đó. Khi tạo mock, **chữ ký phương thức thực tế trên kiểu được mock** cũng quyết định những checked exception mà Mockito cho phép cấu hình; vì thế nên mock đúng abstraction mà SUT sử dụng.

## 7. Thiết kế SUT: truyền tiếp hay bọc ngoại lệ?

Trong ví dụ trước, `DocumentService` chọn cách **truyền tiếp** `IOException`:

```java
String loadTitle(String id) throws IOException {
    return port.fetch(id).trim();
}
```

Cách này phù hợp nếu caller cần biết lỗi I/O để retry, fallback hoặc hiển thị lỗi. Một API nghiệp vụ khác có thể muốn **giấu chi tiết I/O** và cung cấp một unchecked exception của miền ứng dụng:

```java
final class DocumentUnavailableException extends RuntimeException {
    DocumentUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class SafeDocumentService {
    private final DocumentPort port;

    SafeDocumentService(DocumentPort port) {
        this.port = port;
    }

    String loadTitle(String id) {
        try {
            return port.fetch(id).trim();
        } catch (java.io.IOException cause) {
            throw new DocumentUnavailableException(
                "Cannot load document " + id, cause
            );
        }
    }
}
```

Test trường hợp chuyển đổi lỗi:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class SafeDocumentServiceTest {
    @Test
    void wrapsIoFailureButPreservesOriginalCause() throws IOException {
        DocumentPort port = mock(DocumentPort.class);
        IOException cause = new IOException("connection reset");
        when(port.fetch("doc-9")).thenThrow(cause);

        SafeDocumentService service = new SafeDocumentService(port);

        DocumentUnavailableException error = assertThrows(
            DocumentUnavailableException.class,
            () -> service.loadTitle("doc-9")
        );
        assertSame(cause, error.getCause());
    }
}
```

**Điều test cần bảo vệ** là chính sách xử lý lỗi: truyền tiếp `IOException` hay chuyển thành `DocumentUnavailableException` và giữ `cause`. Không nên thay đổi chính sách ấy chỉ để làm stubbing dễ hơn.

## 8. Không để lỗi từ bước setup bị nhầm với lỗi của SUT

Với Mockito **spy**, phương thức thật được gọi theo mặc định. Cú pháp `when(spy.fetch("doc-9")).thenThrow(...)` có thể **thực thi `fetch` thật ngay ở bước arrange**, trước khi test gọi SUT. Nếu `fetch` thật truy cập file, nó có thể ném `IOException` quá sớm hoặc gây side effect.

```java
import java.io.IOException;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.spy;

DocumentPort spyPort = spy(new DocumentPort() {
    @Override
    public String fetch(String id) throws IOException {
        throw new IOException("real fetch was invoked");
    }

    @Override
    public void save(String id, String contents) throws IOException {
        throw new IOException("real save was invoked");
    }
});

// Tránh khi muốn cô lập lời gọi thật trong bước stubbing:
// when(spyPort.fetch("doc-9")).thenThrow(new IOException("failure"));

// Không chạy fetch thật trong lúc cấu hình:
doThrow(new IOException("failure"))
    .when(spyPort).fetch("doc-9");
```

Đối tượng triển khai `DocumentPort` ở đây mô phỏng phương thức thật có thể ném lỗi. Đoạn mã minh họa sự khác nhau về **thời điểm thực thi**: `doThrow(...)` không gọi `fetch` thật khi thiết lập stub. Nó cũng dùng được cho phương thức có giá trị trả về khi cần tránh gọi phương thức thật của spy trong bước stubbing.

Nếu mục tiêu chỉ là mô phỏng lỗi của adapter bên ngoài, **`mock(DocumentPort.class)` thường phù hợp hơn spy**. Chỉ dùng partial mocking khi có lý do cụ thể, như làm việc với mã cũ chưa tách phụ thuộc.

## 9. Kiểm tra tương tác vừa đủ, kể cả khi có ngoại lệ

Một phương thức ném lỗi có thể đã gọi phụ thuộc, hoặc có thể dừng lại **trước** khi gọi. Test nên xác minh tương tác nếu đây là phần quan trọng của hợp đồng.

Ví dụ, nội dung rỗng phải bị từ chối **trước khi ghi**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class DocumentValidationTest {
    @Test
    void rejectsBlankContentWithoutSaving() {
        DocumentPort port = mock(DocumentPort.class);
        DocumentService service = new DocumentService(port);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.publish("doc-9", "  ")
        );
        verifyNoInteractions(port);
    }
}
```

Ở đây, `verifyNoInteractions(port)` diễn đạt yêu cầu thực tế: **không đụng đến hệ thống lưu trữ nếu dữ liệu chưa hợp lệ**. Còn trong test truyền tiếp `IOException`, không nhất thiết kiểm tra mọi helper nội bộ; có thể chỉ kiểm tra loại ngoại lệ và cause/message theo hợp đồng.

Khi cần kiểm tra đối số được tạo trong SUT, Mockito có `ArgumentCaptor`; khi chỉ cần so sánh chuỗi/ID cụ thể, `verify(port).save("doc-9", "Hello")` đã đủ. Nếu trộn argument matcher trong cùng một lời gọi, dùng matcher cho tất cả đối số tương ứng, chẳng hạn `eq("doc-9")` kết hợp `captor.capture()`. Dù lựa chọn nào, hãy bảo vệ **điều có thể quan sát từ bên ngoài** thay vì gắn chặt test vào thứ tự gọi helper không thuộc yêu cầu.

## 10. Những lỗi thường gặp và cách nhận diện

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Java báo `unreported exception IOException` trong test | Gọi `when(port.fetch(...))` hoặc `verify(port).save(...)` khi phương thức khai báo checked exception | Thêm `throws IOException` cho test hoặc `try/catch` ở vị trí phù hợp |
| Java không biên dịch `when(mock.save(...))` | `save` trả `void` | Dùng `doThrow(...).when(mock).save(...)` |
| Mockito báo checked exception không hợp lệ | Stub `IOException` cho phương thức không cho phép ngoại lệ đó | Đối chiếu chữ ký `throws`, chọn ngoại lệ hợp đồng cho phép |
| Test kỳ vọng lỗi I/O nhưng mock trả mặc định và không ném gì | Chưa thiết lập stub cho tình huống lỗi | Dùng `thenThrow` hoặc `doThrow` chính xác |
| Stub trên spy làm test lỗi ngay ở phần arrange | `when(spy.method())` chạy phương thức thật | Ưu tiên `doReturn` / `doThrow` khi stub spy |
| Test `assertThrows(Exception.class, ...)` vẫn PASS dù ném sai loại lỗi | Assertion quá rộng, có thể bắt cả `NullPointerException` | Kiểm tra loại ngoại lệ sát hợp đồng, message/cause khi cần |
| Test `verify` quá nhiều lời gọi nội bộ | Ràng buộc với implementation | Chỉ verify ranh giới có ý nghĩa nghiệp vụ |

**Đừng nhầm màu đỏ của test với một lỗi nghiệp vụ đã được phát hiện.** Nếu Mockito từ chối stubbing do hợp đồng `throws` không hợp lệ, lỗi nằm ở **setup test**. Để chứng minh SUT xử lý ngoại lệ đúng, hãy cấu hình stub hợp lệ, chạy test và kiểm tra assertion trên kết quả/lỗi của SUT.

## 11. Bài thực hành tự kiểm tra

Giả sử có phương thức sau:

```java
interface NotificationSender {
    void send(String recipient) throws java.io.IOException;
    String currentStatus();
}
```

**Câu 1.** Muốn `send("an@example.com")` ném `IOException`, nên viết `when(sender.send(...)).thenThrow(...)` hay `doThrow(...).when(sender).send(...)`?

**Đáp án:** Dùng `doThrow(new IOException("timeout")).when(sender).send("an@example.com")` vì `send` trả `void` và khai báo `throws IOException`.

**Câu 2.** Có thể viết `when(sender.currentStatus()).thenThrow(new IOException("timeout"))` không?

**Đáp án:** Cú pháp có thể biên dịch, nhưng Mockito từ chối checked `IOException` vì `currentStatus()` không khai báo loại lỗi này.

**Câu 3.** Có thể dùng `doThrow(new IllegalStateException("offline")).when(sender).send("an@example.com")` không?

**Đáp án:** Có, vì `IllegalStateException` là unchecked exception. Tuy nhiên, test chỉ nên dùng nó nếu đúng chính sách lỗi của phương thức đang xét.

**Câu 4.** Test `void verifiesCall() { verify(sender).send("an@example.com"); }` báo lỗi biên dịch liên quan `IOException`. Vì sao?

**Đáp án:** Java nhìn vào chữ ký `send(...)` có `throws IOException`, kể cả khi lời gọi xuất hiện sau `verify(sender)`. Phương thức test cần khai báo `throws IOException` hoặc bắt ngoại lệ.

**Câu 5.** Đã stub `IOException` thành công, nhưng test chỉ xác nhận `verify(sender).send(...)` và không gọi SUT. Có chứng minh SUT xử lý lỗi đúng chưa?

**Đáp án:** Chưa. Test phải gọi SUT thật và dùng `assertThrows(...)`, hoặc kiểm tra kết quả/fallback khi SUT xử lý lỗi, tùy hợp đồng.

### Ghi nhớ

- **Checked exception là một phần của hợp đồng `throws`**; Java buộc caller xử lý, còn Mockito không chấp nhận stub checked exception nằm ngoài hợp đồng.
- **`thenThrow`** dùng thuận tiện với phương thức có giá trị trả về; **`doThrow`** là lựa chọn cần thiết cho phương thức `void`.
- Ngay cả với mock, **compiler vẫn thấy `throws`** trên lời gọi trong `when` hoặc `verify`.
- Với spy, tránh vô tình chạy code thật ở bước stubbing; cân nhắc `doThrow(...).when(spy)...` hoặc mock phụ thuộc.
- Kiểm thử đúng **chính sách xử lý lỗi của SUT**: truyền tiếp, bọc cause hay chặn tác vụ không hợp lệ.
- Chỉ thêm `verify` và `ArgumentCaptor` khi các tương tác/đối số được kiểm tra thuộc hợp đồng cần bảo vệ.
