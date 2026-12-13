# Phong cách BDD với `willThrow` và `willDoNothing`

Trong unit test Java, một cộng tác viên thường có phương thức `void` như `sendEmail(...)`, `publish(...)` hoặc `saveAudit(...)`. Phương thức đó không trả giá trị, nhưng vẫn có thể tạo tác động ngoài hoặc ném ngoại lệ. Khi cần kiểm tra cách một service phản ứng với những tình huống này, Mockito cung cấp các API theo phong cách **Behavior-Driven Development (BDD)**: `BDDMockito.willThrow(...)` để mô phỏng lỗi và `BDDMockito.willDoNothing()` để chỉ định lời gọi `void` không thực thi hành vi thật.

Cú pháp BDD giúp viết bài test theo trình tự **Given – When – Then**: *cho trước* một trạng thái của cộng tác viên, *khi* chạy hành vi thật của đơn vị được kiểm thử (SUT), *thì* khẳng định kết quả và tương tác cần thiết. Đây là cách diễn đạt ý định kiểm thử, không phải một kiểu mock hoàn toàn khác Mockito thông thường.

Bài thuộc chương **Ngoại lệ và phương thức void** của module mocking Java. Trọng tâm là dùng đúng `willThrow`, `willDoNothing`, phân biệt mock với spy, kiểm tra xử lý lỗi và tránh các xác minh tương tác không cần thiết khiến test dễ vỡ khi refactor.

## 1. Vì sao `void` cần cú pháp riêng?

Với method có giá trị trả về, Mockito thường dùng:

~~~java
import static org.mockito.BDDMockito.given;

given(priceGateway.priceOf("SKU-7")).willReturn(120_000L);
~~~

`given(mock.method()).willReturn(value)` là cách viết BDD tương ứng với `when(mock.method()).thenReturn(value)`. Nhưng nếu method trả `void`, Java không thể truyền lời gọi đó vào `given(...)` hoặc `when(...)` vì biểu thức `void` không có giá trị:

~~~java
interface ReceiptChannel {
    void send(String receiptId);
}

// KHÔNG biên dịch:
// given(channel.send("R-100")).willReturn(...);
// when(channel.send("R-100")).thenThrow(...);
~~~

Để mô phỏng hành vi cho `void`, ta đặt hành vi mong muốn **trước** và chỉ định đối tượng/phương thức sau:

~~~java
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.BDDMockito.willDoNothing;

// Lời gọi khớp sẽ ném ngoại lệ.
willThrow(new IllegalStateException("Không gửi được"))
    .given(channel)
    .send("R-100");

// Lời gọi khớp sẽ không chạy triển khai thật.
willDoNothing()
    .given(channel)
    .send("R-101");
~~~

Hai đoạn trên là **hai ví dụ cấu hình độc lập**; `channel` phải là Mockito mock hoặc spy thích hợp. `willThrow(...)` chỉ khiến exception xuất hiện **khi lời gọi khớp diễn ra**, không ném ngay tại thời điểm khai báo stub. Với spy, cách stubbing theo dạng này còn tránh gọi phương thức thật trong bước cấu hình.

### Cùng một ý nghĩa, hai phong cách Mockito

| Mục đích | API Mockito thường | API BDDMockito |
| --- | --- | --- |
| Trả kết quả từ method không `void` | `when(mock.find(id)).thenReturn(value)` | `given(mock.find(id)).willReturn(value)` |
| Ném exception từ method `void` | `doThrow(error).when(mock).send(id)` | `willThrow(error).given(mock).send(id)` |
| Không chạy method `void` | `doNothing().when(mock).send(id)` | `willDoNothing().given(mock).send(id)` |
| Kiểm tra đã gọi method | `verify(mock).send(id)` | `then(mock).should().send(id)` |
| Kiểm tra chưa gọi method | `verify(mock, never()).send(id)` | `then(mock).should(never()).send(id)` |

`BDDMockito` là một phần của Mockito. Nó sử dụng cùng cơ chế mock, stubbing và verification; lợi ích chính là diễn đạt câu chuyện test theo Given – When – Then.

## 2. Tình huống thực tế: gửi biên nhận và lên lịch gửi lại

Giả sử `ReceiptDispatchService` gửi biên nhận qua một cổng có thể gọi dịch vụ email. Nếu dịch vụ gửi gặp **lỗi tạm thời**, service ghi nhận biên nhận để thử lại và trả kết quả `RETRY_REQUIRED`. Nếu gửi thành công, service trả `SENT` và không cần lên lịch gửi lại.

~~~mermaid
flowchart TD
    T["JUnit 5 test"] --> S["ReceiptDispatchService<br/>SUT thật"]
    S --> C["ReceiptChannel<br/>mock / spy"]
    S --> Q["RetryQueue<br/>mock"]
    C -. "adapter production" .-> M["SMTP / API email"]
    Q -. "adapter production" .-> D["Queue / database"]
~~~

Hai cổng là phụ thuộc trực tiếp. Mock chúng cho phép test logic của `ReceiptDispatchService` mà không gửi email thật hoặc ghi queue thật.

~~~java
import java.util.Objects;

interface ReceiptChannel {
    void send(String receiptId);
}

interface RetryQueue {
    void schedule(String receiptId);
}

final class TemporaryDeliveryException extends RuntimeException {
    TemporaryDeliveryException(String message) {
        super(message);
    }
}

enum DispatchResult {
    SENT,
    RETRY_REQUIRED
}

final class ReceiptDispatchService {
    private final ReceiptChannel channel;
    private final RetryQueue retryQueue;

    ReceiptDispatchService(ReceiptChannel channel, RetryQueue retryQueue) {
        this.channel = Objects.requireNonNull(channel);
        this.retryQueue = Objects.requireNonNull(retryQueue);
    }

    DispatchResult dispatch(String receiptId) {
        if (receiptId == null || receiptId.isBlank()) {
            throw new IllegalArgumentException(
                "Mã biên nhận không hợp lệ"
            );
        }

        try {
            channel.send(receiptId);
            return DispatchResult.SENT;
        } catch (TemporaryDeliveryException error) {
            retryQueue.schedule(receiptId);
            return DispatchResult.RETRY_REQUIRED;
        }
    }
}
~~~

Ví dụ chủ động chỉ bắt `TemporaryDeliveryException`. Ngoại lệ khác sẽ tiếp tục lan ra ngoài; đây là chính sách nghiệp vụ được thiết kế cho ví dụ, không phải quy tắc rằng mọi service phải bắt toàn bộ `RuntimeException`.

## 3. `willThrow(...)`: Given cộng tác viên gặp lỗi

Bài test đặt câu chuyện theo ba phần:

- **Given:** khi gọi cổng gửi với mã `"R-101"`, cộng tác viên ném lỗi tạm thời.
- **When:** chạy `dispatch("R-101")` trên service thật.
- **Then:** kết quả là `RETRY_REQUIRED` và yêu cầu lên lịch gửi lại được gửi đi.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willThrow;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptDispatchServiceFailureTest {
    @Mock ReceiptChannel channel;
    @Mock RetryQueue retryQueue;

    @Test
    void loiTamThoiThiLenLichGuiLai() {
        // Given
        ReceiptDispatchService service =
            new ReceiptDispatchService(channel, retryQueue);

        willThrow(new TemporaryDeliveryException("SMTP unavailable"))
            .given(channel)
            .send("R-101");

        // When
        DispatchResult result = service.dispatch("R-101");

        // Then
        assertEquals(DispatchResult.RETRY_REQUIRED, result);
        then(channel).should().send("R-101");
        then(retryQueue).should().schedule("R-101");
    }
}
~~~

`willThrow(exception).given(channel).send("R-101")` là cú pháp **stub hành vi**, không phải một lời gọi gửi biên nhận thật. Lúc `dispatch(...)` chạy, Mockito chặn `channel.send("R-101")` và ném exception đã thiết lập. Service bắt đúng loại exception, gọi `retryQueue.schedule(...)` rồi trả kết quả.

Ở phần Then, `assertEquals(...)` xác nhận **đầu ra công khai**; `then(retryQueue).should().schedule(...)` xác minh **tác động nghiệp vụ**. `then(channel).should().send(...)` được thêm để minh họa BDD verification; trong một test thực tế, nếu chỉ cần bảo vệ chính sách lên lịch gửi lại và kết quả trả về, có thể bỏ verification dư thừa này.

### Tạo ngoại lệ bằng instance hay class?

Có thể sử dụng một instance để kiểm soát thông điệp:

~~~java
willThrow(new TemporaryDeliveryException("Mailbox unavailable"))
    .given(channel)
    .send("R-102");
~~~

Với các loại exception phù hợp và được Mockito hỗ trợ, cũng có overload nhận class:

~~~java
willThrow(IllegalStateException.class)
    .given(channel)
    .send("R-103");
~~~

Khi truyền `Class`, Mockito tạo exception thuộc loại được yêu cầu. Nếu cần kiểm tra thông điệp hay dữ liệu riêng của ngoại lệ, nên tự tạo **instance** thay vì phụ thuộc vào đặc điểm constructor hoặc message của exception do framework tạo.

Đừng sử dụng exception quá rộng chỉ vì thuận tiện. Test nên cấu hình đúng lỗi mà hợp đồng của service thực sự có thể gặp và xử lý.

## 4. `willDoNothing()`: Given lời gọi `void` không gây tác động

Một phương thức `void` trên **Mockito mock thông thường** vốn không chạy triển khai thật và mặc định không gây tác động. Vì vậy, trong nhiều unit test, **không cần viết `willDoNothing()`** cho nhánh thành công.

Tuy nhiên, ta có thể viết nó tường minh khi muốn giới thiệu/đọc rõ tình huống hoặc khi cần ghi đè hành vi của spy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptDispatchServiceSuccessTest {
    @Mock ReceiptChannel channel;
    @Mock RetryQueue retryQueue;

    @Test
    void guiThanhCongThiKhongLenLichGuiLai() {
        // Given
        ReceiptDispatchService service =
            new ReceiptDispatchService(channel, retryQueue);

        willDoNothing()
            .given(channel)
            .send("R-100");

        // When
        DispatchResult result = service.dispatch("R-100");

        // Then
        assertEquals(DispatchResult.SENT, result);
        then(channel).should().send("R-100");
        then(retryQueue).shouldHaveNoInteractions();
    }
}
~~~

`then(retryQueue).shouldHaveNoInteractions()` kiểm chứng rằng service không lên lịch gửi lại. Đó là yêu cầu nghiệp vụ có ý nghĩa trong ví dụ. Còn `willDoNothing()` trên một mock chưa có stub `void` khác là **thừa về tác dụng**; bỏ nó đi thì test vẫn chạy với phản hồi `void` mặc định của mock.

**Phân biệt hai ý:**

- `willDoNothing()` nói về **hành vi thực thi của cộng tác viên** khi được gọi: không làm gì.
- `then(mock).should(never()).method(...)` hoặc `shouldHaveNoInteractions()` nói về **việc có gọi cộng tác viên hay không**.

Một method có thể được gọi **một lần** nhưng stub để không thực hiện tác dụng. Vì thế `willDoNothing()` không đồng nghĩa `never()`.

## 5. Khi nào `willDoNothing()` thực sự hữu ích? Trường hợp spy

Spy có thể chạy phương thức thật. Nếu phương thức thật ghi file, thay đổi trạng thái hoặc gọi hệ thống bên ngoài, việc chạy nó trong test có thể không mong muốn. `willDoNothing()` cho phép chặn đúng lời gọi `void` đã chọn.

Ví dụ dùng một đối tượng thật đơn giản, **không có I/O** để chứng minh sự khác nhau:

~~~java
final class CountingReceiptChannel implements ReceiptChannel {
    private int sendCount;

    @Override
    public void send(String receiptId) {
        sendCount++;
    }

    int sendCount() {
        return sendCount;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class ReceiptChannelSpyTest {
    @Test
    void chanHanhViThatCuaMethodVoidTrenSpy() {
        // Given
        CountingReceiptChannel channel =
            spy(new CountingReceiptChannel());

        willDoNothing()
            .given(channel)
            .send("R-200");

        // When
        channel.send("R-200");

        // Then
        assertEquals(0, channel.sendCount());
        then(channel).should().send("R-200");
    }
}
~~~

Nếu bỏ stubbing `willDoNothing()`, lời gọi `channel.send("R-200")` trên spy sẽ chạy triển khai thật và tăng bộ đếm. Có stubbing, Mockito vẫn **ghi nhận tương tác** để `then(channel).should()` xác minh, nhưng không thực thi phần thân của method cho lời gọi khớp.

Với spy, các lời gọi **không khớp** stub vẫn có thể chạy phương thức thật. Vì thế không nên coi spy là biện pháp cách ly tuyệt đối khỏi HTTP, SMTP, database hay filesystem. Nếu chỉ cần kiểm thử service và không cần phần hành vi thật của cộng tác viên, một **mock interface** hoặc fake đơn giản thường dễ kiểm soát hơn.

## 6. So sánh `willThrow` với `given(...).willThrow(...)`

Với phương thức **có giá trị trả về**, BDDMockito có thể viết theo dạng `given(...).willThrow(...)`:

~~~java
interface BalanceReader {
    long available(String accountId);
}

BalanceReader balances =
    org.mockito.Mockito.mock(BalanceReader.class);

org.mockito.BDDMockito.given(
    balances.available("A-7")
).willThrow(new IllegalStateException("Database down"));
~~~

Nhưng với `void`, không thể đặt lời gọi vào `given(...)` như trên. Ta dùng:

~~~java
willThrow(new IllegalStateException("Database down"))
    .given(channel)
    .send("R-300");
~~~

Bảng lựa chọn nhanh:

| Nhu cầu | Cú pháp BDD nên dùng | Giải thích |
| --- | --- | --- |
| Method trả `T` cần kết quả | `given(mock.fetch(id)).willReturn(value)` | Stubbing kết quả cho method không `void`. |
| Method trả `T` cần ném lỗi | `given(mock.fetch(id)).willThrow(error)` | Mô phỏng lỗi khi lời gọi được thực hiện. |
| Method `void` cần ném lỗi | `willThrow(error).given(mock).send(id)` | Cú pháp `BDDStubber` cho `void`. |
| Method `void` cần chặn hành vi thật | `willDoNothing().given(spy).send(id)` | Đặc biệt có ích cho spy; với mock thường có thể bỏ. |
| Muốn chứng minh không hề gọi | `then(mock).should(never()).send(id)` | Verification, không phải stubbing. |

Dạng `willThrow(...).given(mock).method(...)` cũng có thể áp dụng cho một số lời gọi không `void`, nhất là khi cần tránh gọi code thật trong lúc cấu hình spy. Tuy nhiên, với mock và method trả giá trị thông thường, `given(...).willThrow(...)` thường diễn đạt BDD rõ hơn.

## 7. Ngoại lệ checked và unchecked: phải tôn trọng hợp đồng Java

Ví dụ `TemporaryDeliveryException` kế thừa `RuntimeException` nên là **unchecked exception**. Mockito cho phép stub loại exception này lên `ReceiptChannel.send(...)` mà không yêu cầu `throws` trong chữ ký.

Với **checked exception** như `IOException`, method được stub phải khai báo loại ngoại lệ tương thích (hoặc tương ứng với quy tắc Mockito cho method đó). Ví dụ:

~~~java
import java.io.IOException;

interface FileExporter {
    void export(String fileName) throws IOException;
}
~~~

Có thể cấu hình bên trong một phương thức khai báo `throws IOException` (đoạn này chỉ minh họa bước Given, chưa phải bài test SUT hoàn chỉnh):

~~~java
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.mock;

void configureExportFailure() throws IOException {
    FileExporter exporter = mock(FileExporter.class);

    willThrow(new IOException("Disk full"))
        .given(exporter)
        .export("report.csv");
}
~~~

Nếu đưa `new IOException(...)` vào `ReceiptChannel.send(...)` vốn **không khai báo** checked exception, Mockito có thể báo lỗi stubbing vì exception không hợp lệ cho method. Đừng “sửa” bằng cách nới hợp đồng `throws` của production chỉ để test chạy; thay vào đó hãy mô phỏng đúng loại lỗi mà adapter thực sự chuyển ra cho service.

Các lỗi ứng dụng như timeout, retry, lỗi nghiệp vụ có thể được gói trong exception riêng. Unit test nên kiểm tra **chính sách xử lý** tương ứng: lan truyền, chuyển đổi, lên lịch retry hoặc từ chối thao tác.

## 8. Stubbing lần lượt: thành công rồi lỗi

Đôi khi mục tiêu test chính là xác nhận hành vi qua nhiều lần gọi, chẳng hạn lần gửi đầu thành công nhưng lần sau thất bại. Mockito hỗ trợ chuỗi stubbing trên cùng một lời gọi `void`:

~~~java
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.Mockito.mock;

ReceiptChannel channel = mock(ReceiptChannel.class);

willDoNothing()
    .willThrow(new TemporaryDeliveryException("Retry later"))
    .given(channel)
    .send("R-400");

channel.send("R-400"); // Lần đầu: không có ngoại lệ.

// Lần thứ hai: ném TemporaryDeliveryException.
// assertThrows(TemporaryDeliveryException.class,
//     () -> channel.send("R-400"));
~~~

Đoạn mã minh họa **cú pháp và thứ tự phản hồi**; khi đưa vào test hoàn chỉnh, hãy dùng `assertThrows(...)` cho lần gọi thứ hai thay vì để lỗi lan ra ngoài. Những lần gọi khớp tiếp theo thường tiếp tục sử dụng hành vi cuối cùng trong chuỗi stubbing.

Cẩn thận: kiểm thử một chuỗi dài hành vi dựa trên **số lần gọi nội bộ** có thể làm test dễ vỡ khi refactor. Chỉ dùng khi nghiệp vụ thực sự quy định hành vi qua lần thử thứ nhất, thứ hai hoặc cơ chế retry tương đương. Nếu đối tượng giả cần trạng thái phức tạp, một fake trong bộ nhớ có thể rõ nghĩa hơn.

## 9. Cách đặt Given – When – Then để test dễ bảo trì

Đoạn test sau cho thấy trật tự BDD mà không buộc test phải kiểm tra mọi chi tiết thực thi:

~~~java
@Test
void givenDeliveryUnavailable_whenDispatch_thenScheduleRetry() {
    // Given: chỉ stub lỗi liên quan đến nhánh này.
    willThrow(new TemporaryDeliveryException("temporary"))
        .given(channel)
        .send("R-501");

    ReceiptDispatchService service =
        new ReceiptDispatchService(channel, retryQueue);

    // When: SUT thật xử lý yêu cầu.
    DispatchResult actual = service.dispatch("R-501");

    // Then: kết quả và tác động nghiệp vụ.
    assertEquals(DispatchResult.RETRY_REQUIRED, actual);
    then(retryQueue).should().schedule("R-501");
}
~~~

Đoạn trên là **một phương thức test minh họa đặt trong class có field `@Mock` và MockitoExtension như ở mục 3**. Với phong cách BDD, phần When chỉ nên thực thi hành vi của SUT; đừng đặt stubbing sau When hay gọi trực tiếp mock làm hành vi chính của test.

Các quy tắc giúp tránh test giòn:

1. **Chỉ stub những lời gọi test thật sự dùng.** Với MockitoExtension, stub dư có thể gây `UnnecessaryStubbingException`. Đừng cấu hình `willThrow` chung trong `@BeforeEach` nếu các test khác không đi qua nhánh đó.
2. **Chọn exception có ý nghĩa.** Không dùng `RuntimeException` chung chung nếu service chỉ xử lý `TemporaryDeliveryException`.
3. **Assert kết quả công khai trước.** `then(...).should()` bổ sung bằng chứng về tác động quan trọng, không thay thế hoàn toàn assert.
4. **Không verify thứ tự/số lần tùy tiện.** Nếu thêm logging hoặc thay cơ chế gọi lại mà hợp đồng vẫn đúng, bài test nên tiếp tục pass.
5. **Giữ value object và logic thuần chạy thật.** Mock các cổng I/O hoặc ranh giới có kiểm soát; BDDMockito không cần xuất hiện ở mọi lớp.
6. **Không dùng spy để test tích hợp trá hình.** Mock và spy không chứng minh SMTP hoặc queue thật hoạt động; cần test adapter/contract riêng.

## 10. Những nhầm lẫn thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Java báo không thể dùng `void` trong `given(...)` | Method không có giá trị trả về | Dùng `willThrow(...).given(mock).method(...)` hoặc `willDoNothing().given(mock).method(...)`. |
| Stub `willThrow` nhưng test không thấy lỗi | SUT không gọi method, truyền đối số khác hoặc stub nhầm mock instance | Kiểm tra đường gọi thực tế và đúng đối số, đúng mock được inject vào SUT. |
| `UnnecessaryStubbingException` | Test không sử dụng stub đã khai báo | Xóa stub dư và đặt cấu hình ngay trong test cần nó. |
| `willDoNothing` trên mock không tạo khác biệt | Method `void` của mock mặc định vốn không làm gì | Có thể bỏ stub; giữ lại chỉ khi giúp diễn đạt hoặc ghi đè hành vi trước đó. |
| Spy vẫn thực hiện I/O | Lời gọi không khớp stub hoặc method khác chạy thật | Hạn chế spy; dùng mock interface hoặc fake khi cần cách ly hoàn toàn. |
| Mockito báo exception không hợp lệ | Checked exception không tương thích với chữ ký method | Chọn loại lỗi hợp đồng cho phép, hoặc dùng adapter chuyển đổi exception đúng nghĩa. |
| Test xác minh “không gửi” bằng `willDoNothing` | Nhầm stubbing với verification | Dùng `then(channel).should(never()).send(...)` hoặc `shouldHaveNoInteractions()`. |
| Unit test pass nhưng adapter SMTP lỗi | Mock không chạy adapter thật | Viết integration/contract test cho adapter và hạ tầng liên quan. |

Lưu ý một điểm về lập luận: nếu `ReceiptDispatchService` bắt đúng `TemporaryDeliveryException` và trả `RETRY_REQUIRED`, lời gọi mock **đã thực sự ném lỗi** nhưng test **không cần** `assertThrows` tại mức service, vì SUT đã xử lý ngoại lệ. `assertThrows` phù hợp khi **hợp đồng SUT yêu cầu lỗi lan ra cho caller**.

## 11. Bài tập tự kiểm tra

Một `InventoryReservationService` có cổng:

~~~java
interface ReservationGateway {
    void reserve(String orderId, int quantity);
}
~~~

Dịch vụ dự kiến ghi yêu cầu thử lại khi `reserve(...)` ném `ReservationTemporarilyUnavailableException`, còn nếu không có lỗi thì xác nhận giữ chỗ.

**Câu hỏi:**

1. Viết cú pháp BDD để `reserve("O-7", 2)` ném một instance exception lỗi tạm thời.
2. Viết cú pháp BDD để `reserve("O-8", 1)` không chạy hành vi thật khi `ReservationGateway` là spy.
3. Sau khi SUT chạy thành công, câu nào xác minh `reserve("O-8", 1)` đã được gọi một lần?
4. Nếu cần chứng minh `reserve(...)` hoàn toàn không được gọi khi số lượng bằng 0, dùng stubbing hay verification?
5. Điều gì có thể xảy ra nếu service gọi `reserve("O-9", 2)` nhưng stub chỉ dành cho `"O-7"`?

**Gợi ý:**

~~~java
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.never;

// Giả định gateway là Mockito mock hoặc spy đã được tạo.
willThrow(new ReservationTemporarilyUnavailableException("down"))
    .given(gateway)
    .reserve("O-7", 2);

willDoNothing()
    .given(gateway)
    .reserve("O-8", 1);

// Kiểm tra một lời gọi đúng đối số:
then(gateway).should().reserve("O-8", 1);

// Kiểm tra cấm gọi trong kịch bản số lượng sai:
then(gateway).should(never()).reserve("O-8", 0);
~~~

`ReservationTemporarilyUnavailableException` là **loại ngoại lệ giả định** trong đề bài, chẳng hạn một lớp extends `RuntimeException` của ứng dụng. Để chứng minh *không có bất kỳ lời gọi nào* khi số lượng sai, có thể dùng `then(gateway).shouldHaveNoInteractions()` sau khi chạy SUT, nếu đó đúng là yêu cầu. Một lời gọi với `"O-9"` không khớp stub cho `"O-7"`; trên mock `void` thông thường nó sẽ không làm gì, còn trên spy có thể chạy method thật. Vì vậy, kiểm tra đối số và loại double là phần quan trọng của kịch bản.

## 12. Checklist trước khi dùng `willThrow` hoặc `willDoNothing`

- SUT thật đang được gọi, hay test chỉ gọi mock rồi kiểm tra chính mock?
- Đối tượng được truyền vào `given(mock)` có đúng mock/spy mà SUT dùng không?
- Phương thức cần cấu hình có trả `void`? Nếu không, có thể dùng `given(...).willReturn/willThrow` rõ hơn không?
- Exception được ném có đúng chính sách lỗi và hợp đồng method (đặc biệt checked exception) không?
- `willDoNothing` có thật sự cần để chặn hành vi của spy hoặc làm rõ tình huống không?
- Stubbing có khớp chính xác đối số trong đường gọi SUT không?
- Bước Then có khẳng định **kết quả nghiệp vụ** và chỉ các tương tác cần thiết?
- Nếu muốn cấm gọi method, đã dùng `never()`/`shouldHaveNoInteractions()` thay vì nhầm với `willDoNothing` chưa?
- Các stub chỉ dành cho test có dùng chúng và được quản lý trong vòng đời JUnit/Mockito phù hợp?
- Có test tích hợp riêng cho adapter email/queue thật nếu hợp đồng bên ngoài cần được xác nhận?

**Ghi nhớ:** Với Mockito theo phong cách BDD, `willThrow(...).given(mock).voidMethod(...)` diễn đạt tình huống cộng tác viên ném lỗi; `willDoNothing().given(mock).voidMethod(...)` diễn đạt lời gọi không chạy hành vi thật, đặc biệt hữu ích cho spy. Cả hai đều thuộc **Given**. Hãy chạy logic thật của SUT ở **When**, rồi dùng assertion và `then(...).should(...)` có chọn lọc ở **Then** để bảo vệ hành vi nghiệp vụ mà vẫn dễ refactor.

