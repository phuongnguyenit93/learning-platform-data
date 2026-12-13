# `argThat` và matcher viết bằng lambda

Trong Mockito, một stub hoặc phép xác minh tương tác cần xác định **lời gọi nào được xem là khớp**. Khi đối số chỉ là chuỗi hoặc con số cố định, `eq(...)` thường đã đủ. Nhưng trong unit test Java, dependency có thể nhận một đối tượng phức tạp: lệnh thanh toán, yêu cầu gửi email, sự kiện nghiệp vụ hoặc một DTO chứa nhiều trường. Lúc đó, ta có thể muốn so khớp *một vài điều kiện có ý nghĩa*, thay vì yêu cầu toàn bộ đối tượng bằng đúng một instance cụ thể.

`argThat(...)` cho phép khai báo **`ArgumentMatcher<T>` tùy chỉnh**. Vì `ArgumentMatcher` là functional interface, ta có thể viết quy tắc so khớp ngay bằng **lambda**, chẳng hạn “đơn hàng có số tiền dương và loại tiền VND”. Cách dùng này phát huy tác dụng cả khi **stubbing** (`when(...).thenReturn(...)`) lẫn khi **verification** (`verify(...)`).

Bài học thuộc chương **Đối sánh tham số** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành cô lập phụ thuộc trong JUnit 5 bằng test double và Mockito, kết hợp matcher, stubbing, `verify` và `ArgumentCaptor`. Mục tiêu là mô tả đúng hợp đồng nghiệp vụ, đồng thời tránh ràng buộc test vào chi tiết triển khai dễ thay đổi khi refactor.

## 1. `argThat` so khớp điều gì?

Về ý tưởng, cú pháp của Mockito là:

```java
import static org.mockito.ArgumentMatchers.argThat;

argThat(argument -> /* biểu thức trả về boolean */);
```

Ví dụ, khi một phương thức nhận `PaymentCommand`:

```java
argThat((PaymentCommand command) ->
    command != null
        && "O-42".equals(command.orderId())
        && command.amountInCents() == 200_000L
)
```

Lambda đóng vai trò như một `ArgumentMatcher<PaymentCommand>`. Nó được Mockito sử dụng để hỏi một **đối số thực tế** có thỏa mãn điều kiện không:

- Trả `true`: lời gọi được xem là khớp **đối với vị trí đối số đó**.
- Trả `false`: lời gọi không khớp đối số đó.
- Nếu một lời gọi có nhiều đối số, **mọi điều kiện so khớp liên quan** đều phải khớp để stub hoặc phép `verify` thành công.

Với stubbing, điều kiện quyết định **câu trả lời nào được trả về** khi mock nhận lời gọi. Với verification, điều kiện quyết định **lời gọi đã ghi nhận nào được tính vào số lần tương tác mong đợi**. `argThat` tự nó không gọi service nghiệp vụ và không tạo dữ liệu trả về.

```mermaid
flowchart TD
    A["Mã đang test gọi dependency với một đối tượng"] --> B["Mockito xét matcher argThat"]
    B --> C{"matches(argument) là true?"}
    C -- "Có, ở mọi tham số" --> D["Stub khớp / verify tính lời gọi"]
    C -- "Không" --> E["Stub không khớp / verify không tính lời gọi"]
    D --> F["Test tiếp tục assert hành vi"]
    E --> F
```

### Không nhầm với Java `Predicate<T>`

Mockito dùng interface `org.mockito.ArgumentMatcher<T>`, có một phương thức `boolean matches(T argument)`. Lambda có cú pháp tương tự `Predicate<T>` của Java, nhưng `argThat` nhận `ArgumentMatcher<T>` chứ không trực tiếp nhận một đối tượng `Predicate<T>`:

```java
import org.mockito.ArgumentMatcher;

ArgumentMatcher<String> hasOrderPrefix =
    text -> text != null && text.startsWith("ORDER-");
```

Có thể truyền `hasOrderPrefix` vào `argThat(hasOrderPrefix)` bên trong `when` hoặc `verify`. Nếu đã có `Predicate<String>`, có thể dùng method reference hoặc lambda `value -> predicate.test(value)` để chuyển quy tắc, nhưng không cần tạo thêm lớp chỉ để dùng một điều kiện ngắn.

## 2. Ví dụ đầy đủ: stubbing theo thuộc tính của đối tượng

Giả sử ứng dụng dùng cổng thanh toán. `CheckoutService` tự xây `PaymentCommand` từ dữ liệu đầu vào, còn test cần cho cổng thanh toán trả mã xác nhận khi lệnh thỏa mãn các điều kiện nghiệp vụ.

Mã ứng dụng (sử dụng `record`, phù hợp Java 16+; trong thực hành có thể dùng Java 17):

```java
import java.util.Objects;

record PaymentCommand(String orderId, long amountInCents, String currency) {}

interface PaymentGateway {
    String authorize(PaymentCommand command);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    String checkout(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Thông tin thanh toán không hợp lệ");
        }

        PaymentCommand command =
            new PaymentCommand(orderId, amountInCents, "VND");
        return gateway.authorize(command);
    }
}
```

Test với JUnit Jupiter và Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void authorizesMatchingPaymentCommand() {
        PaymentGateway gateway = mock(PaymentGateway.class);

        when(gateway.authorize(argThat((PaymentCommand command) ->
            command != null
                && "O-42".equals(command.orderId())
                && command.amountInCents() == 200_000L
                && "VND".equals(command.currency())
        ))).thenReturn("AUTH-9");

        CheckoutService service = new CheckoutService(gateway);

        assertEquals("AUTH-9", service.checkout("O-42", 200_000L));
    }
}
```

**Giải thích:**

1. `gateway` là mock: test không cần gọi hệ thống thanh toán thật.
2. `argThat` mô tả đầu vào nào được giả lập trả `"AUTH-9"`. Điều kiện này được đánh giá khi mock nhận lời gọi phù hợp.
3. `CheckoutService` thật vẫn tạo lệnh thanh toán và gọi dependency đã được tiêm qua constructor.
4. Assertion kiểm tra **kết quả quan sát được từ service**, không buộc test phải `verify` thêm cùng một lời gọi.

Nếu `CheckoutService` vô tình đổi loại tiền từ `"VND"` sang `"USD"`, lệnh sẽ không khớp stub. Với cấu hình mặc định của một mock trả `String`, lời gọi không khớp thường nhận `null`; assertion `assertEquals("AUTH-9", ...)` sẽ phát hiện lỗi. Đây là một cách khiến test phản ánh đúng điều kiện đầu vào quan trọng.

Tuy nhiên, không nên lặp lại tất cả điều kiện khi chúng không liên quan đến kịch bản. Nếu mục tiêu chỉ là chứng minh service trả lại mã xác nhận từ gateway, một stub theo `any(PaymentCommand.class)` cùng một test riêng kiểm tra nội dung lệnh có thể dễ hiểu hơn.

## 3. Ví dụ: dùng lambda matcher trong `verify`

Giả sử ứng dụng gửi thông báo khi đơn hàng được thanh toán. Phương thức của cổng thông báo trả `void`, nên điều cần kiểm tra là **lời gọi gửi thông báo và dữ liệu được gửi**, không phải một giá trị trả về.

Mã ứng dụng:

```java
import java.util.Objects;

record Notification(String recipient, String template, String orderId) {}

interface NotificationPort {
    void dispatch(String channel, Notification notification);
}

final class OrderNotifier {
    private final NotificationPort port;

    OrderNotifier(NotificationPort port) {
        this.port = Objects.requireNonNull(port);
    }

    void notifyPaid(String orderId, String recipient) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu orderId");
        }
        port.dispatch(
            "email",
            new Notification(recipient, "ORDER_PAID", orderId)
        );
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderNotifierTest {
    @Test
    void sendsPaidNotificationWithExpectedBusinessFields() {
        NotificationPort port = mock(NotificationPort.class);
        OrderNotifier service = new OrderNotifier(port);

        service.notifyPaid("O-42", "alice@example.test");

        verify(port).dispatch(
            eq("email"),
            argThat((Notification notification) ->
                notification != null
                    && "alice@example.test".equals(notification.recipient())
                    && "ORDER_PAID".equals(notification.template())
                    && "O-42".equals(notification.orderId())
            )
        );
    }
}
```

`verify(port).dispatch(...)` xác nhận có đúng một lời gọi khớp hai điều kiện này (vì `verify` mặc định dùng `times(1)`). Không cần `doNothing().when(port).dispatch(...)`: với mock thông thường, phương thức `void` chưa stub đã không thực thi thao tác gửi thật.

Trong ví dụ trên, `eq("email")` kiểm tra tham số thứ nhất và `argThat(...)` kiểm tra tham số thứ hai. **Cả hai đều là matcher** — đây là quy tắc bắt buộc khi một lời gọi Mockito đã dùng matcher cho ít nhất một đối số.

## 4. Quy tắc quan trọng: dùng matcher cho **toàn bộ tham số**

Mockito không cho trộn tùy tiện matcher với giá trị trực tiếp trong cùng một lời gọi stubbing hoặc verification.

**Sai:**

```java
// Sai: tham số channel là literal, còn notification dùng matcher.
// verify(port).dispatch("email", argThat((Notification n) -> n != null));
```

Mockito có thể ném `InvalidUseOfMatchersException` vì số matcher đã đăng ký không tương ứng với các đối số của lời gọi.

**Đúng:**

```java
verify(port).dispatch(
    eq("email"),
    argThat((Notification n) ->
        n != null && "ORDER_PAID".equals(n.template()))
);
```

Quy tắc này áp dụng tương tự cho stubbing:

```java
interface PriceQuotePort {
    long quote(String market, PaymentCommand command);
}

PriceQuotePort port = mock(PriceQuotePort.class);

when(port.quote(
    eq("VN"),
    argThat((PaymentCommand c) ->
        c != null && c.amountInCents() > 0)
)).thenReturn(12_000L);
```

Chỉ riêng `argThat` chưa đủ để quyết định method được gọi: `eq("VN")` cũng phải khớp. Nếu quote bằng market `"US"`, lời gọi không khớp và `long` trả giá trị mặc định (thường là `0L`) trừ khi có stub khác.

Matcher phải được sử dụng **bên trong** lời gọi thuộc `when`/`doReturn(...).when`/`verify` hay API Mockito tương ứng. `argThat` không phải một hàm lọc dữ liệu trả về giá trị thật để dùng bên ngoài Mockito:

```java
// Không dùng matcher như một hàm tạo đối tượng hoặc hàm boolean thông thường:
// PaymentCommand command = argThat(c -> c.amountInCents() > 0);
// Nó không tạo ra PaymentCommand nào cả.
```

Các phương thức như `argThat` đăng ký matcher vào trạng thái nội bộ của Mockito và thường trả một **giá trị giữ chỗ** để điền vào biểu thức Java. Dùng nó ngoài ngữ cảnh mocking có thể dẫn đến `InvalidUseOfMatchersException` hoặc lỗi giá trị `null`.

## 5. Xử lý `null` và kiểu dữ liệu một cách an toàn

### 5.1. Lambda phải an toàn với `null`

Nếu một lời gọi thực tế có thể mang đối số `null`, matcher viết thế này dễ có vấn đề:

```java
// Không an toàn khi đối số là null:
// argThat((Notification n) -> n.recipient().endsWith("@example.test"))
```

Viết điều kiện có bảo vệ:

```java
argThat((Notification n) ->
    n != null
        && n.recipient() != null
        && n.recipient().endsWith("@example.test")
)
```

Ngay cả khi đối tượng không `null`, trường `recipient` vẫn có thể `null`. Điều kiện ở trên phân biệt hai trường hợp. Đừng dùng `getClass()`, `equals(...)` hay accessor trên một giá trị chưa kiểm tra.

Nếu mục tiêu chỉ là **so khớp `null`**, hãy dùng `isNull()`. Nếu chỉ cần một đối tượng thuộc kiểu cụ thể và khác `null`, `any(Notification.class)` rõ ràng hơn. Với Mockito hiện đại, `any(Notification.class)` không khớp `null`; `any()` rộng hơn và có thể bao gồm `null`. Khi kịch bản có ý nghĩa riêng cho null, nên chọn matcher phản ánh chính xác hợp đồng.

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;

verify(port).dispatch(eq("email"), isNull());

// Hoặc: nếu muốn chấp nhận bất kỳ Notification khác null:
verify(port).dispatch(eq("email"), any(Notification.class));
```

Hai lệnh `verify` trên **là các ví dụ độc lập** về cú pháp; đừng đặt cả hai vào cùng một test trừ khi nghiệp vụ thực sự tạo cả hai loại lời gọi.

### 5.2. Suy luận generic và lambda có kiểu tường minh

Nếu kiểu của lambda không được Java suy luận như mong muốn (ví dụ có overload phức tạp), có thể khai báo tham số rõ ràng:

```java
argThat((PaymentCommand command) ->
    command != null && command.amountInCents() >= 1_000L)
```

Hoặc tách matcher:

```java
import org.mockito.ArgumentMatcher;

ArgumentMatcher<PaymentCommand> eligiblePayment =
    command -> command != null && command.amountInCents() >= 1_000L;

when(gateway.authorize(argThat(eligiblePayment)))
    .thenReturn("AUTH-OK");
```

Tách matcher thành biến làm rõ kiểu và giúp tái sử dụng **quy tắc nghiệp vụ ổn định**. Tuy nhiên, một biến chỉ dùng duy nhất một lần cho predicate rất ngắn có thể làm test dài hơn không cần thiết.

### 5.3. Tham số nguyên thủy: dùng `intThat`, `longThat`...

`argThat` là API generic và trả về giá trị giữ chỗ; nếu truyền thẳng kết quả vào tham số primitive như `int`, Java có thể phải **unbox `null`**, dẫn tới `NullPointerException` **ngay khi khai báo stubbing hoặc verify**.

Ví dụ sai về mặt sử dụng:

```java
interface RetryPolicy {
    boolean permit(int attempts);
}

RetryPolicy policy = mock(RetryPolicy.class);

// Nguy cơ NullPointerException do unbox giá trị giữ chỗ:
// when(policy.permit(argThat((Integer n) -> n > 0))).thenReturn(true);
```

Hãy sử dụng matcher chuyên biệt cho primitive:

```java
import static org.mockito.ArgumentMatchers.intThat;

when(policy.permit(intThat(attempts -> attempts >= 1 && attempts <= 3)))
    .thenReturn(true);
```

Tương tự, Mockito có `longThat`, `doubleThat` và những matcher nguyên thủy liên quan. Với điều kiện đơn giản, `anyInt()`, `eq(2)` hoặc `intThat` nên được chọn theo yêu cầu cần biểu đạt. Đừng dùng generic `argThat` cho primitive chỉ vì cách viết trông giống ví dụ DTO.

## 6. Khi nào `argThat` tốt hơn `eq`, `any` hoặc `ArgumentCaptor`?

Không có matcher nào là “mạnh nhất” cho mọi trường hợp. Lựa chọn nên dựa vào **điều mà bài test cần chứng minh**:

| Nhu cầu | Cách dùng phù hợp | Lý do |
| --- | --- | --- |
| So sánh đầy đủ với một giá trị đã biết | `eq(expected)` hoặc truyền literal nếu không dùng matcher nào khác | Ngắn, dựa vào `equals` có ý nghĩa |
| Chấp nhận mọi đối tượng hợp lệ của một kiểu | `any(Type.class)` | Không kiểm tra các trường không liên quan |
| Kiểm tra vài điều kiện nghiệp vụ trên một DTO | `argThat(dto -> ...)` | Gói nhiều điều kiện thành một matcher |
| Kiểm tra `null` hoặc khác `null` | `isNull()`, `notNull()` hoặc matcher kiểu cụ thể | Mô tả đúng trường hợp biên |
| Muốn xem và assert nhiều trường sau khi gọi | `ArgumentCaptor<T>` | Assertion dễ đọc, có thông báo kỳ vọng/thực tế rõ |
| Đối sánh một chuỗi theo mẫu đơn giản | `startsWith(...)`, `contains(...)` hoặc `matches(...)` nếu phù hợp | Tránh viết lambda chỉ để kiểm tra chuỗi |

Giả sử `Notification` là một `record` như trong ví dụ, cú pháp dưới đây cũng đủ để kiểm tra chính xác cả đối tượng:

```java
verify(port).dispatch(
    eq("email"),
    eq(new Notification("alice@example.test", "ORDER_PAID", "O-42"))
);
```

Vì `record` có `equals` dựa trên thành phần, việc dùng `eq` rất rõ ràng. Nếu DTO có những trường biến thiên không thuộc hợp đồng kiểm tra như timestamp hay request ID ngẫu nhiên, `argThat` cho phép chỉ so khớp những trường cần thiết:

```java
verify(port).dispatch(
    eq("email"),
    argThat((Notification n) ->
        n != null && "ORDER_PAID".equals(n.template()))
);
```

Không nên bỏ kiểm tra `recipient` hoặc `orderId` nếu hai trường đó cũng là yêu cầu cần chứng minh. “Ít điều kiện” không đồng nghĩa “test tốt” — điều kiện phải **đủ để phát hiện sai lệch nghiệp vụ**.

### `ArgumentCaptor` là lựa chọn tốt khi cần thông báo lỗi rõ

Với một đối tượng có nhiều trường quan trọng, thay vì viết một lambda `&&` dài, thu đối số rồi dùng các assertion riêng:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderNotifierCaptorTest {
    @Test
    void sendsNotificationWithAllRequiredDetails() {
        NotificationPort port = mock(NotificationPort.class);
        new OrderNotifier(port).notifyPaid("O-42", "alice@example.test");

        ArgumentCaptor<Notification> captor =
            ArgumentCaptor.forClass(Notification.class);

        verify(port).dispatch(eq("email"), captor.capture());
        Notification sent = captor.getValue();

        assertEquals("alice@example.test", sent.recipient());
        assertEquals("ORDER_PAID", sent.template());
        assertEquals("O-42", sent.orderId());
    }
}
```

Captor thu đối số từ **lời gọi đã diễn ra**, còn `argThat` mô tả một điều kiện dùng **trực tiếp trong quá trình đối sánh**. Với stubbing, nên dùng `argThat` hoặc các matcher khác thay vì captor khi có thể; captor thích hợp nhất cho verification và xem dữ liệu sau khi hành vi xảy ra.

## 7. Tách matcher phức tạp thành phương thức hoặc lớp có tên

Một lambda ngắn thường dễ đọc:

```java
argThat((PaymentCommand c) ->
    c != null && "VND".equals(c.currency()))
```

Nhưng điều kiện dài nhiều dòng, chứa quy tắc tái sử dụng hoặc được áp dụng trong nhiều test sẽ khó theo dõi. Có thể tách thành phương thức có tên nghiệp vụ:

```java
private static boolean isValidVndPayment(PaymentCommand c) {
    return c != null
        && c.amountInCents() > 0
        && "VND".equals(c.currency())
        && c.orderId() != null
        && c.orderId().startsWith("O-");
}
```

Sau đó:

```java
verify(gateway).authorize(argThat(
    CheckoutServiceTest::isValidVndPayment
));
```

Hai đoạn trên minh họa cách đặt phương thức `isValidVndPayment` trong chính lớp test `CheckoutServiceTest` và truyền method reference cho `argThat`. Nếu không muốn xác minh lời gọi trong test đang kiểm tra kết quả từ gateway, có thể dùng cùng matcher ở bước stubbing. Tránh kiểm tra cả stub lẫn verify cùng một điều kiện nếu điều đó không thêm giá trị.

Khi cần một **thông báo lỗi giải thích điều kiện** thay vì chỉ thấy lambda không khớp, có thể tạo `ArgumentMatcher` có tên:

```java
import org.mockito.ArgumentMatcher;

final class ValidVndPayment implements ArgumentMatcher<PaymentCommand> {
    @Override
    public boolean matches(PaymentCommand command) {
        return command != null
            && command.amountInCents() > 0
            && "VND".equals(command.currency());
    }

    @Override
    public String toString() {
        return "PaymentCommand có số tiền dương và currency=VND";
    }
}
```

Sử dụng:

```java
verify(gateway).authorize(argThat(new ValidVndPayment()));
```

Với matcher có `toString()` mang ý nghĩa nghiệp vụ, thông báo chẩn đoán khi verification thất bại thường dễ hiểu hơn việc nhìn vào một lambda vô danh. Tuy nhiên, **đừng tạo lớp riêng chỉ vì một điều kiện đơn giản** có thể viết bằng `eq` hoặc lambda ngắn.

## 8. Matcher phải thuần túy và không gây tác dụng phụ

Một matcher nên là hàm kiểm tra điều kiện **không làm thay đổi trạng thái**:

```java
// Matcher tốt: chỉ đọc dữ liệu, trả boolean.
argThat((PaymentCommand c) ->
    c != null && c.amountInCents() > 0)
```

Không nên ghi dữ liệu hoặc gọi API ngoài trong lambda matcher:

```java
// Không nên:
// argThat((PaymentCommand c) -> {
//     observedPayments.add(c);
//     return true;
// })
```

Lý do:

1. Mockito có thể đánh giá matcher nhiều lần trong quá trình tìm stub, verification hoặc định dạng thông báo lỗi. **Không có hợp đồng “lambda matcher được gọi chính xác một lần”.**
2. Nếu matcher thêm đối tượng vào `List`, số phần tử phụ thuộc vào cách Mockito tìm và kiểm tra tương tác, không còn phản ánh số lời gọi nghiệp vụ.
3. Nếu matcher gọi mạng, ghi file hoặc thay đổi dữ liệu, test dễ chập chờn và khó xác định nguyên nhân.
4. Nếu matcher dùng `assertEquals(...)` bên trong thay vì trả `boolean`, một mismatch có thể ném `AssertionError` vào giữa thuật toán matching, làm thông báo lỗi khó hiểu.

Hãy dùng `ArgumentCaptor` nếu cần lấy đối số đã gửi, `doAnswer(...)` nếu cần mô phỏng tác dụng phụ của mock khi nhận lời gọi, còn `argThat` chỉ dùng để **phán định lời gọi có khớp quy tắc hay không**.

## 9. Những lỗi phổ biến và cách sửa

| Dấu hiệu | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Trộn literal với matcher hoặc dùng matcher ngoài `when`/`verify` | Dùng `eq` cho đối số còn lại, chỉ gọi matcher trong ngữ cảnh Mockito |
| `NullPointerException` khi kiểm tra đối số trong lambda | Thiếu kiểm tra `null` cho đối tượng/trường | Bổ sung điều kiện `arg != null` trước khi đọc thuộc tính |
| `NullPointerException` ngay lúc stub method nhận `int` | Dùng `argThat` generic bị unbox giá trị giữ chỗ `null` | Dùng `intThat`, `anyInt` hoặc `eq(intValue)` |
| Stub không khớp và mock trả `null`/`0` | Predicate hoặc đối số khác quá chặt / không đúng | Kiểm tra dữ liệu thực truyền vào, đối chiếu toàn bộ matcher |
| `verify` báo “Wanted but not invoked” / “Arguments are different” | Lời gọi chưa xảy ra hoặc predicate không khớp | Xem lịch sử lời gọi và dữ liệu thực; có thể dùng captor để chẩn đoán |
| Test pass dù dữ liệu sai | Predicate quá rộng, chẳng hạn chỉ `c != null` | Kiểm tra đủ điều kiện thuộc hợp đồng nghiệp vụ |
| Test dễ vỡ khi thêm trường mới vào DTO | Matcher kiểm tra trường không liên quan | Chỉ giữ các điều kiện có ý nghĩa đối với bài test |
| Test báo lỗi khó hiểu từ một lambda dài | Nhiều điều kiện kết hợp, không biết điều kiện nào sai | Tách thành assertion với captor hoặc matcher có tên |
| Hành vi thay đổi khi chạy nhiều test | Matcher thay đổi shared state / dùng trạng thái toàn cục | Dùng matcher thuần túy, fixture độc lập cho mỗi test |

### Không dùng `verify` chỉ để bù cho stub không khớp

Ví dụ, nếu đã có:

```java
when(gateway.authorize(argThat((PaymentCommand c) ->
    c != null && c.amountInCents() == 200_000L
))).thenReturn("AUTH-9");
```

thì sau khi gọi `CheckoutService.checkout(...)`, một assertion trên kết quả `"AUTH-9"` đã phần nào chứng minh một lời gọi phù hợp đã nhận stub. Thêm `verify(gateway).authorize(...)` với **chính predicate đó** thường không bổ sung nhiều thông tin. Hãy verify khi tương tác là yêu cầu độc lập, chẳng hạn “không được gọi cổng thanh toán nếu đầu vào không hợp lệ”:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

PaymentGateway gateway = mock(PaymentGateway.class);
CheckoutService service = new CheckoutService(gateway);

assertThrows(
    IllegalArgumentException.class,
    () -> service.checkout("", 200_000L)
);
verifyNoInteractions(gateway);
```

Đây là một ví dụ khác về **kiểm thử tương tác đủ mức**: không gửi yêu cầu ra ngoài khi dữ liệu chưa hợp lệ là ràng buộc nghiệp vụ có giá trị.

## 10. Checklist chọn matcher khi viết unit test

Trước khi đưa `argThat` vào test, tự hỏi:

1. **Đối số đã có `equals` đúng ý nghĩa chưa?** Nếu muốn khớp chính xác một giá trị, `eq(expected)` có thể rõ hơn.
2. **Điều kiện có thực sự thuộc hợp đồng nghiệp vụ không?** Chỉ kiểm tra những trường có ý nghĩa đối với kịch bản.
3. **Có dùng matcher ở đối số khác chưa?** Nếu có, dùng `eq` hoặc matcher phù hợp cho tất cả đối số cùng lời gọi.
4. **Có thể xuất hiện `null` không?** Viết lambda an toàn với đối tượng và trường có thể `null`; dùng `isNull` khi muốn so khớp `null`.
5. **Đối số là primitive?** Ưu tiên `intThat`/`longThat` hoặc matcher primitive tương ứng để tránh unboxing `null`.
6. **Lambda có gây tác dụng phụ không?** Matcher nên trả `boolean` và không cập nhật danh sách, gọi dịch vụ hoặc phụ thuộc thời gian.
7. **Nếu mismatch, lỗi có dễ hiểu không?** Với nhiều thuộc tính, cân nhắc `ArgumentCaptor` và các `assertEquals` độc lập.
8. **Có đang lạm dụng verify?** Tập trung kết quả quan sát được; chỉ verify tương tác quan trọng với hợp đồng hệ thống.

### Câu hỏi tự kiểm tra

**Câu 1.** Tại sao `verify(port).dispatch("email", argThat(...))` có thể báo `InvalidUseOfMatchersException`?

**Trả lời:** vì cùng một lời gọi có matcher ở tham số thứ hai nhưng dùng literal ở tham số thứ nhất. Cần viết `eq("email")` cho tham số đầu.

**Câu 2.** Vì sao `argThat((Notification n) -> n.template().equals("PAID"))` không an toàn với mọi đầu vào?

**Trả lời:** nếu `n` hoặc `n.template()` là `null`, matcher có thể ném `NullPointerException`. Cần kiểm tra null hoặc viết `"PAID".equals(n.template())` sau khi xác nhận `n != null`.

**Câu 3.** Khi method nhận `int`, vì sao không nên dùng `argThat((Integer n) -> n > 0)`?

**Trả lời:** `argThat` generic có thể trả giá trị giữ chỗ `null`, Java unbox `null` sang `int` ngay lúc setup và ném `NullPointerException`. Dùng `intThat(n -> n > 0)`.

**Câu 4.** Cần xem nội dung toàn bộ `Notification` sau khi service gửi, nên chọn `argThat` hay `ArgumentCaptor`?

**Trả lời:** `ArgumentCaptor` kết hợp `verify` thường thuận tiện hơn vì có thể assert từng trường và đọc thông báo lỗi rõ hơn. `argThat` phù hợp khi muốn quy tắc khớp gọn ngay trong lời gọi.

**Câu 5.** Có nên tăng biến đếm bên trong lambda `argThat` để biết dependency được gọi mấy lần?

**Trả lời:** không. Matcher có thể được đánh giá nhiều lần; dùng `verify(mock, times(n))` nếu số lần tương tác là yêu cầu cần kiểm tra.

**Ghi nhớ:** `argThat` cho phép viết một quy tắc đối sánh dựa trên **thuộc tính nghiệp vụ của đối số**, thường bằng lambda `ArgumentMatcher<T>`. Dùng nó trong stubbing và `verify` đúng ngữ cảnh, kết hợp `eq` cho các tham số còn lại, tránh unboxing nguyên thủy và kiểm tra null. Chỉ kiểm tra những điều kiện cần thiết; nếu muốn xem chi tiết đối số và assert từng trường, `ArgumentCaptor` có thể đơn giản hơn. Cách lựa chọn này giúp mock cô lập dependency nhưng vẫn giữ unit test Java dễ đọc, tin cậy và bền vững khi refactor.
