# Spy: quan sát lời gọi và phân biệt hai cách dùng thuật ngữ spy

## Mục tiêu học tập

Trong unit test Java, ta thường thay phụ thuộc thật bằng **test double** để kiểm thử một đơn vị mà không gửi email, gọi API hay ghi dữ liệu bên ngoài. Trong nhóm *Các loại test double*, từ **spy** dễ gây nhầm lẫn vì nó được dùng theo **hai nghĩa khác nhau**:

1. **Test Spy (kiểu test double):** một đối tượng thay thế có nhiệm vụ **ghi lại cách hệ thống tương tác với nó**, để test kiểm tra sau khi hành động kết thúc.
2. **`Mockito.spy(...)` (API của Mockito):** một đối tượng được Mockito bao quanh để **gọi phương thức thật theo mặc định**, đồng thời có thể stub một số phương thức và dùng `verify(...)` để kiểm tra lời gọi. Đây thường được gọi là *partial mock*.

Sau bài này, bạn có thể chọn đúng loại spy, viết test quan sát tương tác, stub spy an toàn và tránh các assertion phụ thuộc quá chặt vào chi tiết triển khai.

## 1. Hai nghĩa của “spy” khác nhau ở đâu?

| Góc nhìn | Test Spy trong phân loại test double | `Mockito.spy(...)` trong thư viện Mockito |
|---|---|---|
| Ý nghĩa chính | Thay phụ thuộc và **ghi lại lời gọi/đối số** để kiểm tra sau | Giữ **hành vi thật theo mặc định**, nhưng cho phép stub và xác minh tương tác |
| Cách tạo | Tự viết class ghi nhận tương tác, hoặc dùng công cụ hỗ trợ | Gọi `spy(realObject)` hoặc khai báo `@Spy` |
| Hành vi khi được gọi | Do người viết fake/spy quyết định; thường chỉ ghi nhận, không thực hiện tác vụ bên ngoài | Chạy phương thức thật, trừ khi đã stub |
| Quan sát lời gọi | Đọc danh sách/số lần gọi do test spy ghi lại | Dùng `verify(spy)` và có thể dùng `ArgumentCaptor` |
| Rủi ro chính | Test kiểm tra quá nhiều chi tiết nội bộ | Phương thức thật gây tác dụng phụ hoặc bị gọi ngay trong lúc stubbing |

**Điểm phân biệt quan trọng:** `Mockito.verify(...)` cũng làm việc với **mock**, không chỉ với `Mockito.spy(...)`. Vì vậy, việc “có thể verify lời gọi” không đủ để kết luận một đối tượng là *partial mock*. Ngược lại, một *Test Spy* tự viết không bắt buộc phải thực thi logic thật của phụ thuộc.

Trong bài này, viết **Test Spy** (chữ hoa) khi nói về vai trò test double; viết **Mockito spy** khi nói về cách tạo đối tượng qua API Mockito.

## 2. Test Spy: ghi nhận tương tác ở ranh giới hệ thống

Giả sử `WelcomeService` cần nhờ một cổng gửi thông báo sau khi người dùng đăng ký. Unit test cần xác nhận **thông báo nào được yêu cầu gửi**, nhưng không nên gửi email thật.

**Code ứng dụng** (Java 17+):

```java
interface Mailer {
    void send(String recipient, String body);
}

final class WelcomeService {
    private final Mailer mailer;

    WelcomeService(Mailer mailer) {
        this.mailer = mailer;
    }

    void welcome(String recipient) {
        mailer.send(recipient, "Chào mừng bạn!");
    }
}
```

**Test Spy viết tay:**

```java
import java.util.ArrayList;
import java.util.List;

record SentMail(String recipient, String body) {}

final class RecordingMailer implements Mailer {
    private final List<SentMail> calls = new ArrayList<>();

    @Override
    public void send(String recipient, String body) {
        calls.add(new SentMail(recipient, body));
        // Không gửi email thật.
    }

    List<SentMail> recordedCalls() {
        return List.copyOf(calls);
    }
}
```

**Kiểm thử bằng JUnit 5:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class WelcomeServiceTest {
    @Test
    void sendsExactlyOneWelcomeMail() {
        RecordingMailer mailerSpy = new RecordingMailer();
        WelcomeService service = new WelcomeService(mailerSpy);

        service.welcome("an@example.com");

        assertEquals(
            List.of(new SentMail("an@example.com", "Chào mừng bạn!")),
            mailerSpy.recordedCalls()
        );
    }
}
```

Ở đây, spy là **đối tượng thay thế cho `Mailer`** và chỉ lưu dấu vết. `WelcomeService` không biết nó đang gọi spy. Assertion kiểm tra một hợp đồng có ý nghĩa với nghiệp vụ: hệ thống phải yêu cầu gửi đúng một thông báo đến đúng người nhận với đúng nội dung. Nếu test chỉ cần biết kết quả trả về của `WelcomeService`, không có hợp đồng tương tác cần quan sát, thì không cần spy.

> **Phân biệt với stub và fake:** *Stub* chủ yếu trả lời giá trị đã sắp xếp để điều khiển nhánh chạy; *fake* có cách triển khai dùng được (ví dụ repository trong bộ nhớ); *Test Spy* tập trung lưu lời gọi để kiểm tra tương tác. Một đối tượng có thể kiêm nhiều vai trò, nhưng hãy gọi tên theo mục đích test sử dụng nó.

## 3. Mockito spy: chạy code thật theo mặc định

Khi cần quan sát một đối tượng **đồng thời thực thi một phần logic của chính nó**, Mockito cung cấp `spy(...)`. Ví dụ nhỏ sau cho thấy phương thức thật vẫn cập nhật trạng thái:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import org.junit.jupiter.api.Test;

class Counter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}

class CounterTest {
    @Test
    void spyRunsRealMethodsAndCanVerifyCalls() {
        Counter counterSpy = spy(new Counter());

        counterSpy.increment();

        assertEquals(1, counterSpy.value()); // Logic thật đã chạy.
        verify(counterSpy).increment();       // Mockito đã ghi nhận lời gọi.
    }
}
```

Hai assertion trên minh họa **hai khả năng khác nhau** của Mockito spy: kiểm tra trạng thái và xác minh tương tác. Trong test thực tế, thường chỉ nên giữ assertion cần thiết để thể hiện hợp đồng của đơn vị đang kiểm thử; không buộc mọi test phải kiểm tra cả hai.

Lưu ý, `spy(realObject)` không được xem là một cơ chế đồng bộ hai chiều giữa `realObject` và spy. Mockito tạo một đối tượng spy từ trạng thái của đối tượng được truyền vào; thay đổi trên đối tượng gốc về sau không nhất thiết phản ánh lên spy và ngược lại. Hãy thực hiện hành động và assertion trên **chính đối tượng spy**.

### Stub một phần hành vi thật

Điểm có ích của partial mock là giữ logic cần kiểm tra nhưng thay một phương thức khó kiểm soát. Ví dụ với mã cũ sau:

```java
class PriceCalculator {
    int taxPercent() {
        return 10; // Giả sử cách lấy thuế thực tế phụ thuộc môi trường.
    }

    int totalWithTax(int subtotal) {
        return subtotal + subtotal * taxPercent() / 100;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void calculatesTotalUsingControlledTaxRate() {
        PriceCalculator calculatorSpy = spy(new PriceCalculator());
        doReturn(20).when(calculatorSpy).taxPercent();

        assertEquals(120, calculatorSpy.totalWithTax(100));
    }
}
```

`totalWithTax(...)` vẫn chạy mã thật, còn `taxPercent()` trả về giá trị được stub. Kỹ thuật này có thể hữu ích khi kiểm thử **legacy code** chưa dễ tách phụ thuộc. Tuy nhiên, nếu chủ động thiết kế mã mới, nên đưa việc tra cứu thuế ra một interface như `TaxPolicy` và inject một stub hoặc mock vào `PriceCalculator`; khi đó test không cần stub phương thức bên trong chính lớp đang kiểm thử.

## 4. Cạm bẫy khi stubbing spy: `when(...)` có thể gọi phương thức thật

Với một **mock** thuần, `when(mock.method()).thenReturn(...)` thường an toàn vì lời gọi trên mock không chạy logic nghiệp vụ. Với một **spy**, biểu thức bên trong `when(...)` được đánh giá ngay trong lúc thiết lập stub; do đó phương thức thật có thể chạy trước khi `thenReturn(...)` được áp dụng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import java.util.ArrayList;
import java.util.List;

List<String> namesSpy = spy(new ArrayList<>());

// Sai: List thật đang rỗng, nên lệnh dưới ném IndexOutOfBoundsException.
// when(namesSpy.get(0)).thenReturn("An");

// Đúng về mặt kỹ thuật: không gọi get(0) thật trong lúc thiết lập stub.
doReturn("An").when(namesSpy).get(0);
assertEquals("An", namesSpy.get(0));
```

**Quy tắc thực hành:** khi stub phương thức của spy có thể ném lỗi, truy cập I/O hoặc thay đổi trạng thái, ưu tiên họ API `doReturn(...).when(spy)...`, `doThrow(...).when(spy)...` hoặc `doNothing().when(spy)...` (đối với phương thức `void` phù hợp). Việc tránh gọi phương thức thật **lúc stubbing** không đồng nghĩa đã ngăn mọi tác dụng phụ: các phương thức *chưa stub* vẫn chạy thật khi test thực thi.

Ví dụ `get(0)` trả về `"An"` dù list rỗng là một trạng thái nhân tạo chỉ dùng để minh họa sự khác nhau của hai cú pháp. Không nên tạo stub làm sai các bất biến dữ liệu trong một test nghiệp vụ nếu không có lý do rõ ràng.

## 5. Khi chỉ cần `verify` và `ArgumentCaptor`, mock thường đã đủ

Bạn không cần `Mockito.spy(...)` chỉ để xác minh một phương thức của phụ thuộc đã được gọi. Với ví dụ `WelcomeService`, có thể dùng Mockito **mock** như sau:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class WelcomeServiceMockitoTest {
    @Test
    void capturesOutgoingMessage() {
        Mailer mailer = mock(Mailer.class);
        WelcomeService service = new WelcomeService(mailer);

        service.welcome("an@example.com");

        ArgumentCaptor<String> body = ArgumentCaptor.forClass(String.class);
        verify(mailer).send(eq("an@example.com"), body.capture());
        assertEquals("Chào mừng bạn!", body.getValue());
    }
}
```

Ở đây `verify(mailer)` mặc định yêu cầu đúng **một lời gọi khớp**; có thể dùng `times(n)`, `never()` hoặc `atLeastOnce()` nếu hợp đồng cần số lần cụ thể. `ArgumentCaptor` hữu ích khi đối số được tạo bên trong SUT và test cần xem các trường của một object phức tạp. Nếu chỉ so sánh hai giá trị đơn giản, `verify(mailer).send("an@example.com", "Chào mừng bạn!")` thường gọn và dễ hiểu hơn.

Mockito spy cũng hỗ trợ `verify` và `ArgumentCaptor`, nhưng dùng spy ở đây sẽ khiến phương thức thật của `Mailer` có nguy cơ được gọi. Vì mục tiêu chỉ là xác nhận yêu cầu gửi email, **mock hoặc Test Spy ghi nhận** là lựa chọn rõ ràng hơn.

## 6. Giữ test tương tác bền vững khi refactor

Spy giúp nhìn thấy **cách các đối tượng giao tiếp**, nhưng lạm dụng kiểm tra tương tác làm test dễ vỡ khi đổi cấu trúc mã mà hành vi bên ngoài vẫn đúng.

| Nên kiểm tra | Tránh ràng buộc không cần thiết |
|---|---|
| `Mailer.send(...)` được yêu cầu với người nhận và nội dung đúng | Mỗi hàm helper nội bộ đã chạy bao nhiêu lần |
| Không gọi cổng thanh toán khi đơn hàng không hợp lệ | Thứ tự gọi của các helper khi nghiệp vụ không yêu cầu thứ tự |
| Chỉ gửi một lệnh trừ tiền để không tính phí hai lần | `verifyNoMoreInteractions(...)` cho mọi mock trong mọi test |
| Trạng thái/kết quả nghiệp vụ sau khi hành động hoàn tất | Stub hàng loạt phương thức thật của SUT để làm test đi qua |

Một cách ra quyết định hữu ích:

1. **Hợp đồng cần kiểm tra là kết quả hoặc trạng thái?** Ưu tiên assertion trực tiếp lên kết quả/trạng thái.
2. **Hợp đồng chính là tương tác với ranh giới bên ngoài?** Dùng Test Spy ghi nhận hoặc Mockito mock + `verify`.
3. **Cần giữ logic thật của một đối tượng nhưng thay đúng một phần?** Cân nhắc Mockito spy trong trường hợp mã cũ khó thay đổi; ưu tiên tách phụ thuộc qua interface cho thiết kế dài hạn.

Khi dùng spy trên một đối tượng có khả năng ghi file, gửi HTTP, cập nhật database hoặc tạo side effect, nhớ rằng **phương thức thật vẫn chạy theo mặc định**. Hãy cô lập các ranh giới đó trước khi chạy unit test. Tránh chỉ test rằng một hàm nội bộ được gọi: một lần refactor hợp lệ có thể đổi đường đi của mã mà không làm sai hành vi người dùng.

## 7. Tự kiểm tra kiến thức

**Tình huống A:** Hệ thống phải gọi `PaymentGateway.charge(orderId, amount)` đúng một lần khi thanh toán thành công. Bạn không muốn trừ tiền thật. Lựa chọn phù hợp: **Mockito mock + `verify`**, hoặc **Test Spy** tự ghi nhận lời gọi; không cần Mockito spy lên gateway thật.

**Tình huống B:** Bạn đang sửa một class cũ có `calculate()` thuần logic nhưng `readRate()` phụ thuộc môi trường và chưa thể tách ra. Lựa chọn có thể chấp nhận tạm thời: **Mockito spy**, stub `readRate()` bằng `doReturn(...)`, rồi kiểm tra kết quả `calculate()` thật. Sau đó cân nhắc inject phụ thuộc.

**Tình huống C:** Một test xác minh 12 lần gọi helper private/package-private trong khi yêu cầu chỉ nói “tạo đúng hóa đơn”. Cách cải thiện: **assert hóa đơn được tạo ra**, chỉ verify tương tác nào thực sự là hợp đồng nghiệp vụ cần bảo vệ.

### Ghi nhớ

- **Test Spy** là một *vai trò* của test double: ghi lại lời gọi và đối số để quan sát tương tác.
- **`Mockito.spy(...)`** là một *công cụ tạo partial mock*: gọi logic thật theo mặc định, đồng thời có thể stub và verify.
- **`verify(...)` không yêu cầu spy**; thường dùng trực tiếp trên mock của phụ thuộc bên ngoài.
- Với **Mockito spy**, chú ý thực thi phương thức thật, tác dụng phụ và cú pháp `doReturn(...).when(...)` khi stubbing.
- Chỉ assert những tương tác thuộc **hợp đồng hành vi** để test vẫn hữu ích sau refactor.
