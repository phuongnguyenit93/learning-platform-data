# Chuỗi hành vi thành công, thất bại và phục hồi

## Mục tiêu học tập

Trong thực tế, một phụ thuộc không phải lúc nào cũng trả về cùng một kết quả: lần đầu gửi thông báo có thể thất bại vì mất kết nối, lần sau thành công; dịch vụ giám sát có thể đang hoạt động, tạm ngừng, rồi phục hồi. Khi kiểm thử unit Java, ta cần điều khiển **chuỗi kết quả theo từng lần gọi** mà không dựa vào mạng thật, thời gian chờ hay may rủi.

Trong chương **Ngoại lệ và phương thức void** của module thực hành test double và Mockito, bạn sẽ học cách:

- Stub **nhiều hành vi liên tiếp** của một mock bằng `thenReturn`, `thenThrow`, `doThrow` và `doNothing`.
- Mô phỏng thành công → thất bại → phục hồi và thất bại → thử lại → thành công.
- Viết test JUnit 5 kiểm tra số lần thử, kết quả thành công và ngoại lệ khi hết lượt thử.
- Phân biệt **lời gọi có giá trị trả về** với **lời gọi `void`**, đặc biệt khi ném checked exception.
- Dùng `verify(times(...))`, argument matcher và `ArgumentCaptor` đúng mức, tránh ràng buộc test vào chi tiết không thuộc hợp đồng.

## 1. “Chuỗi hành vi” trong Mockito nghĩa là gì?

Với **một lời gọi phương thức** của mock, Mockito có thể trả một giá trị hoặc ném ngoại lệ theo cấu hình. Với **nhiều lần gọi liên tiếp cùng phương thức và đối số khớp stubbing**, Mockito có thể cấp từng câu trả lời theo thứ tự:

```text
Lần gọi #1   → trả "UP"          (thành công)
Lần gọi #2   → ném IOException  (thất bại tạm thời)
Lần gọi #3   → trả "UP"          (phục hồi)
```

Kỹ thuật này gọi là **consecutive stubbing** (stubbing liên tiếp). Những câu trả lời được lấy theo **thứ tự lời gọi thực tế khớp với stub**, không dựa trên thời gian hay vòng đời riêng của SUT.

Một lưu ý quan trọng: **Mockito không tự triển khai retry hay phục hồi**. Nó chỉ làm phụ thuộc giả phản hồi theo kịch bản. Chính mã thật đang được kiểm thử (SUT) phải quyết định có thử lại, dừng, chuyển lỗi hay báo thành công.

| Nhu cầu | API thường dùng | Đối tượng phù hợp |
|---|---|---|
| Trả nhiều giá trị | `when(mock.read()).thenReturn(a, b, c)` | Phương thức có giá trị trả về |
| Giá trị rồi ngoại lệ rồi giá trị | `when(mock.read()).thenReturn(a).thenThrow(error).thenReturn(c)` | Phương thức có giá trị trả về |
| Lần đầu `void` ném lỗi, lần sau thành công | `doThrow(error).doNothing().when(mock).send(...)` | Phương thức `void` |
| Hai lỗi rồi một lần `void` thành công | `doThrow(e1).doThrow(e2).doNothing().when(mock).send(...)` | Phương thức `void` |
| Kiểm tra retry có giới hạn | `verify(mock, times(n)).send(...)` | Mock/spy, khi số lần thử là hợp đồng |

**Hành vi mặc định ở phần cuối chuỗi:** sau khi dùng hết các câu trả lời đã cấu hình, Mockito tiếp tục dùng **câu trả lời cuối** cho những lần gọi tiếp theo. Vì vậy, `thenReturn("A", "B")` không có nghĩa lần thứ ba tự động quay về "A"; nó tiếp tục trả "B". Tương tự, chuỗi kết thúc bằng `thenThrow(error)` sẽ tiếp tục ném lỗi đó với những lần gọi khớp về sau. Test nên kiểm tra giới hạn lượt thử để không vô tình phụ thuộc vào hành vi này.

## 2. Ví dụ giá trị trả về: đang tốt → lỗi → phục hồi

Giả sử `HealthProbe` đọc tình trạng của một hệ thống và có thể ném `IOException`. Lớp `HealthStatusService` trả về trạng thái “DEGRADED” nếu lần đọc hiện tại thất bại.

**Mã ứng dụng (Java 17+):**

```java
import java.io.IOException;
import java.util.Objects;

interface HealthProbe {
    String readStatus() throws IOException;
}

final class HealthStatusService {
    private final HealthProbe probe;

    HealthStatusService(HealthProbe probe) {
        this.probe = Objects.requireNonNull(probe);
    }

    String currentStatus() {
        try {
            return probe.readStatus();
        } catch (IOException error) {
            return "DEGRADED";
        }
    }
}
```

Ở đây, **phục hồi** chỉ có nghĩa là một lần đọc *sau* trả về trạng thái hoạt động bình thường. SUT không lưu trạng thái lỗi trước đó và không tự động thăm dò lại; test phải gọi `currentStatus()` thêm lần nữa.

**JUnit 5 + Mockito:** 

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class HealthStatusServiceTest {
    @Mock HealthProbe probe;

    @Test
    void reportsRecoveryAfterTemporaryFailure() throws IOException {
        when(probe.readStatus())
            .thenReturn("UP")
            .thenThrow(new IOException("temporary disconnect"))
            .thenReturn("UP");

        HealthStatusService service = new HealthStatusService(probe);

        assertEquals("UP", service.currentStatus());
        assertEquals("DEGRADED", service.currentStatus());
        assertEquals("UP", service.currentStatus());
        verify(probe, times(3)).readStatus();
    }
}
```

Mỗi assertion kiểm tra **đầu ra của SUT**, không chỉ xác nhận mock đã được gọi. `verify(..., times(3))` bổ sung bằng chứng rằng SUT đã thực sự gọi `probe` ba lần.

### Vì sao test khai báo `throws IOException`?

Trong dòng `when(probe.readStatus())`, Java vẫn nhìn thấy chữ ký `readStatus() throws IOException` và yêu cầu phương thức test bắt hoặc khai báo checked exception, dù `probe` chỉ là mock. Tương tự, `verify(probe, times(3)).readStatus()` cũng là một lời gọi theo chữ ký Java.

Mockito cho phép `thenThrow(new IOException(...))` ở đây vì `readStatus()` **khai báo `throws IOException`**. Nếu phương thức không khai báo checked exception phù hợp, Mockito sẽ từ chối stub kiểu ngoại lệ đó. Với unchecked exception như `IllegalStateException`, quy tắc checked exception không áp dụng; nhưng loại lỗi được chọn vẫn phải hợp lý với hợp đồng ứng dụng.

### Những lỗi dễ xảy ra

Đừng viết ba test riêng, mỗi test chỉ gọi `currentStatus()` một lần rồi kỳ vọng lần gọi ở test thứ hai “tiếp nối” chuỗi của test thứ nhất. Mỗi test nên có fixture và mock độc lập để thứ tự chạy test không ảnh hưởng kết quả. **Toàn bộ chuỗi trạng thái cần quan sát phải nằm trong cùng test**, hoặc phải được kiểm chứng bằng những test tách biệt có setup rõ ràng cho từng trạng thái.

## 3. Phương thức `void`: lỗi tạm thời rồi thành công

Với phương thức trả về `void`, Java không chấp nhận cách viết `when(mock.send(...)).thenThrow(...)` vì biểu thức `send(...)` không có giá trị trả về. Mockito cung cấp họ API `doThrow(...)`, `doNothing()` để mô phỏng chuỗi hành vi của `void`.

Ta dùng một cổng gửi thông báo:

```java
import java.io.IOException;

interface MessageSender {
    void send(String recipient, String body) throws IOException;
}
```

Hợp đồng `throws IOException` thể hiện rằng việc gửi có thể thất bại do I/O. Mock sẽ **không gửi tin thật**; test chỉ điều khiển lúc nào ném lỗi hoặc hoàn thành bình thường.

Ví dụ stubbing chuỗi hai lần gọi, chưa cần SUT:

```java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import java.io.IOException;

MessageSender sender = mock(MessageSender.class);
doThrow(new IOException("network offline"))
    .doNothing()
    .when(sender).send("an@example.com", "READY");
```

Lần gọi **đầu tiên** với đúng hai đối số sẽ ném `IOException`. Lần gọi **thứ hai** với cùng đối số sẽ hoàn thành bình thường. `doNothing()` là hành vi mặc định của một phương thức `void` trên **mock thuần**, nhưng việc ghi nó vào **chuỗi stubbing** là cần thiết để biểu thị rõ lần thứ hai phải chuyển từ lỗi sang thành công.

Không cần `Thread.sleep(...)`, chạy thử nhiều lần hoặc kết nối mạng để tạo một lỗi tạm thời có thể tái hiện.

## 4. SUT thật: thử gửi tối đa ba lần

Xây một `NotificationService` có hợp đồng đơn giản:

1. Email và nội dung không được rỗng.
2. Nếu gửi thành công, trả về **số lần đã thử**.
3. Nếu gửi ném `IOException`, thử lại tối đa `maxAttempts` lần.
4. Khi hết lượt, ném `DeliveryFailedException` và giữ ngoại lệ I/O cuối cùng làm `cause`.

**Mã ứng dụng:**

```java
import java.io.IOException;
import java.util.Objects;

final class DeliveryFailedException extends RuntimeException {
    DeliveryFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class NotificationService {
    private final MessageSender sender;
    private final int maxAttempts;

    NotificationService(MessageSender sender, int maxAttempts) {
        this.sender = Objects.requireNonNull(sender);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    int sendWithRetry(String recipient, String body) {
        if (recipient == null || recipient.isBlank()
                || body == null || body.isBlank()) {
            throw new IllegalArgumentException("recipient and body are required");
        }

        IOException lastFailure = null;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                sender.send(recipient, body);
                return attempt;
            } catch (IOException failure) {
                lastFailure = failure;
            }
        }
        throw new DeliveryFailedException(
            "Delivery failed after " + maxAttempts + " attempts",
            lastFailure
        );
    }
}
```

Ví dụ tập trung vào **số lần thử**, nên cố ý chưa thêm backoff, scheduler hay delay. Trong ứng dụng thật, retry còn cần xác định lỗi nào có thể thử lại, giới hạn thời gian, và liệu tác vụ có **idempotent** hay không: một yêu cầu đã đến nơi nhưng phản hồi bị mất có thể khiến lần thử lại tạo tác vụ trùng lặp. Điều đó cần được thiết kế ở tầng thích hợp; unit test ở đây chỉ chứng minh logic giới hạn lượt thử khi nhận `IOException`.

## 5. Kiểm thử đường đi thành công ngay lần đầu

Trên mock của `MessageSender`, phương thức `void` chưa stub **không làm gì**. Điều đó thuận tiện để mô phỏng một lần gửi thành công:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationSuccessTest {
    @Mock MessageSender sender;

    @Test
    void returnsOneWhenFirstAttemptSucceeds() throws IOException {
        NotificationService service = new NotificationService(sender, 3);

        int attempts = service.sendWithRetry("an@example.com", "READY");

        assertEquals(1, attempts);
        verify(sender).send("an@example.com", "READY");
    }
}
```

Không có `doNothing()` trong test này vì mock `void` vốn hoàn thành bình thường. `assertEquals(1, attempts)` xác nhận quyết định nghiệp vụ; `verify(sender).send(...)` cho biết đã có đúng một lời gọi khớp (mặc định `verify` kiểm tra `times(1)`).

Điểm cần tránh: test chỉ `verify(sender).send(...)` mà không kiểm tra số lần thử mà service trả về có thể bỏ sót lỗi ở logic tính/ghi nhận kết quả.

## 6. Kiểm thử lỗi lần đầu và phục hồi ở lần thứ hai

Đây là test quan trọng nhất cho retry: lần gửi đầu bị lỗi, lần gửi thứ hai thành công.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationRecoveryTest {
    @Mock MessageSender sender;

    @Test
    void retriesOnceAfterIoFailure() throws IOException {
        doThrow(new IOException("temporary network issue"))
            .doNothing()
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        int attempts = service.sendWithRetry("an@example.com", "READY");

        assertEquals(2, attempts);
        verify(sender, times(2)).send("an@example.com", "READY");
    }

    @Test
    void succeedsOnThirdAttempt() throws IOException {
        doThrow(new IOException("first failure"))
            .doThrow(new IOException("second failure"))
            .doNothing()
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        assertEquals(3, service.sendWithRetry("an@example.com", "READY"));
        verify(sender, times(3)).send("an@example.com", "READY");
    }
}
```

Các test dùng **đúng một instance mock** trong mỗi test và ba lần gọi phương thức theo kịch bản. Stubbing liên tiếp không khởi tạo ba mock khác nhau. `times(2)` và `times(3)` có ý nghĩa trong trường hợp này bởi **giới hạn số lần retry** là hợp đồng của `NotificationService`.

## 7. Kiểm thử thất bại cuối cùng: không retry vô hạn

Nếu cả ba lần gửi đều lỗi, service phải dừng ở lần thứ ba và bọc `IOException` cuối cùng:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationFailureTest {
    @Mock MessageSender sender;

    @Test
    void stopsAfterThreeFailuresAndKeepsLastCause() throws IOException {
        IOException first = new IOException("failure #1");
        IOException second = new IOException("failure #2");
        IOException last = new IOException("failure #3");
        doThrow(first)
            .doThrow(second)
            .doThrow(last)
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        DeliveryFailedException error = assertThrows(
            DeliveryFailedException.class,
            () -> service.sendWithRetry("an@example.com", "READY")
        );

        assertSame(last, error.getCause());
        verify(sender, times(3)).send("an@example.com", "READY");
    }
}
```

`assertThrows` cho biết SUT chọn đúng loại lỗi sau khi hết lượt. `assertSame(last, error.getCause())` xác nhận **giữ lại nguyên nhân cuối cùng**; `times(3)` bảo vệ giới hạn để tránh vô tình thêm vòng lặp retry vô hạn.

Nếu chỉ stub một lần `doThrow(new IOException(...)).when(sender).send(...)`, lỗi đó sẽ lặp lại ở những lượt tiếp theo: test vẫn có thể chứng minh giới hạn retry, nhưng sẽ **không thể** phân biệt nguyên nhân của từng lần thử. Dùng chuỗi ngoại lệ khác nhau khi muốn kiểm tra rõ nguyên nhân cuối.

## 8. Đường đi không retry: validate trước khi gọi phụ thuộc

Không phải mọi lỗi đều nên thử lại. Với dữ liệu đầu vào không hợp lệ, service phải từ chối ngay và **không gọi** sender:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class NotificationValidationTest {
    @Test
    void rejectsBlankRecipientWithoutCallingSender() {
        MessageSender sender = mock(MessageSender.class);
        NotificationService service = new NotificationService(sender, 3);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.sendWithRetry(" ", "READY")
        );
        verifyNoInteractions(sender);
    }
}
```

Ở đây `verifyNoInteractions(sender)` bảo vệ một **ranh giới nghiệp vụ**: không gửi thông báo với email không hợp lệ. Tránh stub lỗi I/O cho test validation vì SUT phải dừng trước khi gọi phụ thuộc; strict stubbing của Mockito có thể cảnh báo stub thừa không được dùng.

## 9. `doThrow` hay `thenThrow`: chọn theo chữ ký phương thức

| Tình huống | Cách viết | Điểm cần nhớ |
|---|---|---|
| Phương thức trả giá trị, trước thành công sau lỗi | `when(probe.readStatus()).thenReturn("UP").thenThrow(new IOException())` | Dùng cho phương thức không phải `void` |
| Phương thức `void`, trước lỗi sau thành công | `doThrow(new IOException()).doNothing().when(sender).send(...)` | Không thể đặt `void` vào `when(...)` |
| Phương thức `void`, luôn lỗi | `doThrow(new IOException()).when(sender).send(...)` | Sau câu trả lời cuối, lỗi tiếp tục được ném |
| Phương thức `void` trên mock, thành công ngay | Không stub | Mock `void` mặc định không thực thi tác vụ |
| Phương thức trên **spy** cần tránh gọi thật trong bước arrange | Họ `doReturn`, `doThrow`, `doNothing` khi phù hợp | `when(spy.method())` có thể chạy mã thật ngay lúc stubbing |

Nếu `MessageSender.send(...)` **không khai báo** `throws IOException`, cấu hình `doThrow(new IOException(...))` là **checked exception không hợp lệ** và Mockito sẽ từ chối, ngay cả khi cú pháp Java của `doThrow` trông đúng. Khi muốn kiểm tra lỗi theo hợp đồng không có checked exception, hãy chọn loại unchecked exception có ý nghĩa hoặc sửa thiết kế API nếu thật sự cần bộc lộ lỗi I/O.

Trong các ví dụ `verify(sender).send(...)`, test thường khai báo `throws IOException` vì **Java compiler vẫn áp dụng chữ ký `send`**, dù sender đang là mock. Khi gọi SUT bên trong `assertThrows(..., () -> ...)`, lambda JUnit có thể ném ngoại lệ mà không buộc test method thêm `throws` chỉ vì lời gọi bên trong lambda.

## 10. Một chuỗi dài có thể làm test khó đọc khi nào?

Consecutive stubbing phù hợp khi **thứ tự nhiều lần gọi thật sự ảnh hưởng hành vi nghiệp vụ**. Nhưng nếu test ghép mười hai lần đọc, ghi và retry chỉ để kiểm tra một điều nhỏ, nó sẽ khó hiểu và dễ vỡ khi refactor.

Những nguyên tắc giúp test ổn định:

1. **Mỗi test nêu một kịch bản rõ ràng:** thành công ngay, lỗi rồi phục hồi, hoặc lỗi hết lượt. Dùng tên test mô tả kết quả.
2. **Giữ số lượt thử nhỏ và tường minh:** ví dụ `maxAttempts = 3`; không dùng `Thread.sleep` để tạo lỗi hay điều phối kết quả.
3. **Chỉ kiểm tra thứ tự khi thứ tự là hợp đồng:** với cùng phương thức và cùng đối số, `times(n)` thường đủ. `InOrder` hữu ích khi bắt buộc gửi lệnh thanh toán trước thông báo, không cần cho mọi helper.
4. **Không dùng `reset(mock)` để giả lập phục hồi:** reset xóa cả stubbing và lịch sử tương tác, khác với việc phụ thuộc lỗi rồi hoạt động lại. Hãy dùng chuỗi câu trả lời hoặc tạo fixture mới trong test khác.
5. **Cẩn thận với argument matcher:** một stub cho `send("an@example.com", "READY")` không áp dụng khi SUT gọi đối số khác. Khi có ý nghĩa nghiệp vụ, dùng `eq(...)` để ràng buộc đúng ID/nội dung; đừng dùng `anyString()` rộng đến mức che lỗi truyền sai dữ liệu.
6. **Kiểm tra đầu ra/trạng thái trước:** `assertEquals(2, attempts)` bảo vệ hành vi retry; chỉ `verify` số lần và đối số cần thiết. Tránh `verifyNoMoreInteractions` ở mọi test nếu yêu cầu không cấm thêm tương tác khác.

Nếu SUT tạo đối số động và tất cả các lượt retry phải dùng cùng một nội dung, `ArgumentCaptor` có thể kiểm tra **tất cả** đối số từng lượt:

```java
// Đặt trong test đã thực hiện hai lần send(), có throws IOException.
ArgumentCaptor<String> bodies = ArgumentCaptor.forClass(String.class);
verify(sender, times(2))
    .send(eq("an@example.com"), bodies.capture());
assertEquals(List.of("READY", "READY"), bodies.getAllValues());
```

Với mảnh code trên, cần import `org.mockito.ArgumentCaptor`, `java.util.List`, `org.mockito.ArgumentMatchers.eq` và các phương thức assertion/verify tương ứng. Dùng `ArgumentCaptor` khi đối số phức tạp hoặc được tạo bên trong SUT; ở ví dụ đơn giản này, `verify(sender, times(2)).send("an@example.com", "READY")` đã diễn đạt yêu cầu với ít code hơn.

### Lưu ý về retry trong hệ thống thực

Không phải `IOException` nào cũng chắc chắn retry được. Các lỗi cố định như dữ liệu không hợp lệ hoặc vi phạm quyền truy cập cần được xử lý theo hợp đồng riêng. Với lệnh có side effect (gửi email, trừ tiền, tạo đơn), cần thiết kế **idempotency key** hoặc cơ chế chống thực hiện trùng vì một lần thử có thể thành công ở phía bên kia rồi phản hồi bị mất. Nếu có backoff/jitter, inject đồng hồ, scheduler hoặc chính sách delay để unit test điều khiển thời gian; đừng bắt test ngủ thật.

## 11. Tự kiểm tra kiến thức

**Tình huống A:** `when(probe.readStatus()).thenReturn("UP").thenThrow(new IOException()).thenReturn("UP")` được gọi bốn lần với cùng lời gọi khớp. Kết quả lần thứ tư là gì?

**Đáp án:** `"UP"`, bởi sau khi hết chuỗi, Mockito tiếp tục dùng câu trả lời cuối.

**Tình huống B:** Bạn muốn `void send(...)` thất bại một lần rồi thành công, nhưng viết `when(sender.send(...)).thenThrow(...)`. Vấn đề là gì?

**Đáp án:** Phương thức `void` không trả giá trị nên không dùng được làm đối số của `when`. Viết `doThrow(error).doNothing().when(sender).send(...)`.

**Tình huống C:** Test đã assert gửi thành công sau hai lần thử, nhưng không giới hạn số lần gọi. Một lỗi có thể lọt qua là gì?

**Đáp án:** SUT có thể gọi sender thêm các lần không cần thiết; nếu giới hạn retry thuộc hợp đồng, thêm `verify(sender, times(2)).send(...)`.

**Tình huống D:** Test mock ba lần lỗi I/O và thấy `DeliveryFailedException`. Làm sao chứng minh SUT giữ lại lỗi cuối?

**Đáp án:** Lưu tham chiếu ngoại lệ thứ ba rồi `assertSame(last, error.getCause())`; đồng thời kiểm tra `times(3)`.

**Tình huống E:** Có nên làm test retry chậm bằng `Thread.sleep` để tạo mất kết nối rồi hồi phục không?

**Đáp án:** Không. Cấu hình chuỗi câu trả lời trên mock để kiểm tra logic xác định. Nếu cần test backoff, đưa chính sách chờ hoặc scheduler ra thành dependency có thể điều khiển.

### Ghi nhớ

- **Consecutive stubbing** cho mock phản hồi khác nhau theo **thứ tự các lời gọi khớp**, nhưng **SUT thật** mới quyết định retry và phục hồi.
- Với phương thức trả giá trị, dùng chuỗi `thenReturn` / `thenThrow`; với phương thức `void`, dùng `doThrow` / `doNothing`.
- Checked exception khi stub phải **phù hợp hợp đồng `throws`** của phương thức.
- Test retry nên chứng minh **kết quả**, **số lần thử** và **nguyên nhân cuối cùng** khi hết lượt; đừng kiểm tra mọi bước nội bộ nếu không cần.
- Chỉ dùng `ArgumentCaptor`, `InOrder` hoặc matcher chặt khi chúng bảo vệ hợp đồng. Tránh `reset(mock)`, chờ thời gian thật và các test phụ thuộc thứ tự chạy.
- Trong production, cân nhắc idempotency, loại lỗi có thể retry và backoff; unit test có thể cô lập mọi yếu tố này bằng test double phù hợp.
