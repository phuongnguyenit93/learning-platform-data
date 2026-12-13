# Giá trị cụ thể, equals và cơ chế chọn khai báo phù hợp

## 1. Kiểm thử tương tác bắt đầu từ câu hỏi: tham số nào phải đúng?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta sử dụng test double và Mockito để cô lập phụ thuộc khi viết unit test Java: stub phản hồi, xác minh lời gọi bằng `verify`, dùng argument matcher và khi cần thì `ArgumentCaptor`. Ở chương **Đối sánh tham số**, vấn đề đầu tiên không phải là học thuộc mọi hàm `any...`, mà là quyết định **đối số nào bắt buộc phải khớp chính xác, đối số nào chỉ cần thỏa điều kiện**.

Giả sử dịch vụ thanh toán yêu cầu ngân hàng xử lý 10.000 cent cho đơn `ORD-1`. Nếu test chỉ viết:

~~~java
verify(paymentGateway).authorize(any());
~~~

thì lời gọi với **sai mã đơn hoặc sai số tiền** vẫn có thể được chấp nhận. Một test như vậy không thực sự bảo vệ hợp đồng thanh toán. Nhưng nếu test cố xác minh từng đối tượng nội bộ bằng **cùng địa chỉ tham chiếu**, nó có thể thất bại sau một refactor hợp lệ, dù dữ liệu gửi đi không đổi.

Bài này hướng dẫn lựa chọn giữa:

- **Giá trị cụ thể**: truyền trực tiếp literal hoặc đối tượng mong đợi vào `when(...)` / `verify(...)`.
- **So sánh theo `equals()`**: cách Mockito thường đối chiếu đối số khi ta không dùng matcher đặc biệt.
- **`eq(value)`**: matcher dựa trên giá trị, đặc biệt cần khi kết hợp với matcher cho tham số khác.
- **`same(value)`**: chỉ đúng khi hai biến trỏ tới **chính một đối tượng**.
- **`argThat(predicate)`**: đối chiếu một phần thuộc tính hoặc quy tắc được công bố.
- **`ArgumentCaptor`**: lấy đối số thực sự đã truyền tới mock rồi assert nhiều trường.
- Các matcher hỗ trợ như `anyString()`, `any(PaymentCommand.class)`, `isNull()` và `nullable(...)`.

Sau bài học, bạn sẽ có thể phân biệt đối chiếu theo **giá trị** và theo **định danh đối tượng**, biết khi nào nên dùng `record`/value object, tránh `InvalidUseOfMatchersException`, đồng thời giữ test vừa đủ chặt để bắt lỗi nghiệp vụ nhưng không dễ vỡ khi refactor.

> Ví dụ sử dụng **Java 17+**, **JUnit Jupiter** và **Mockito 5.x**. Nội dung là một bài tự chứa; không cần database hay `@SpringBootTest`. Khi dự án có Spring Boot, bạn vẫn có thể viết unit test kiểu này bằng constructor injection mà không khởi động Spring context.

## 2. Mockito đối chiếu tham số thế nào nếu không viết matcher?

Cú pháp tự nhiên nhất của Mockito là sử dụng **chính những giá trị mà dịch vụ cần truyền**:

~~~java
when(directory.lookup("C-1")).thenReturn(customer);
verify(notifier).send("lan@example.test", receipt);
~~~

Với các lời gọi như trên, Mockito sử dụng quy tắc so sánh giá trị kiểu Java, thông thường là **`equals()`**, để tìm lời gọi khớp. Đây cũng là lý do stubbing có thể khớp một đối tượng mới được dịch vụ tạo ra, miễn đối tượng đó có định nghĩa bằng nhau theo giá trị.

Ba yếu tố cần phân biệt:

1. **Tên và chữ ký phương thức:** `send(...)` không thể khớp với `cancel(...)`.
2. **Số lượng và thứ tự tham số:** `send(email, receipt)` khác `send(receipt, email)`; Java có thể không cho phép đảo thứ tự nếu kiểu không tương thích, nhưng lỗi gán giá trị sai cùng kiểu vẫn có thể xảy ra.
3. **Quy tắc đối chiếu từng tham số:** literal, `equals()`, matcher được cung cấp, hoặc kiểm tra định danh bằng `same(...)`.

Khi một lời gọi không khớp stubbing, một mock thông thường có thể dùng **default answer** thay vì giá trị đã stub. Khi dùng `MockitoExtension` với strict stubbing, Mockito cũng có thể phát hiện stubbing bị dùng sai đối số hoặc không được dùng, tùy ngữ cảnh.

### So sánh theo giá trị không đồng nghĩa cùng instance

Với Java `record`:

~~~java
record PaymentCommand(
    String orderId,
    String email,
    long amountCents
) {}

PaymentCommand first = new PaymentCommand(
    "ORD-1", "lan@example.test", 10_000L
);
PaymentCommand second = new PaymentCommand(
    "ORD-1", "lan@example.test", 10_000L
);

// first và second là hai instance khác nhau.
// Nhưng record tạo equals/hashCode theo các component.
assertEquals(first, second);
assertNotSame(first, second);
~~~

Đây là các assertion JUnit minh họa; khi đặt trong file test, import từ `org.junit.jupiter.api.Assertions`. `assertEquals` đi qua cơ chế bằng nhau theo giá trị của record, còn `assertNotSame` kiểm tra hai tham chiếu khác nhau.

**Ý nghĩa trong Mockito:** nếu code dưới test tạo `new PaymentCommand(...)` tương đương với đối tượng mong đợi, `verify(gateway).authorize(expected)` vẫn có thể pass. Một verify bằng `same(expected)` thì không, vì dịch vụ không truyền **chính instance expected**.

### equals phải phản ánh ý nghĩa của kiểu dữ liệu

Một kiểu đại diện cho giá trị như `PaymentCommand` hoặc `Money` nên định nghĩa quan hệ bằng nhau rõ ràng. Với `record`, Java tạo `equals` và `hashCode` từ các thành phần. Với class thông thường, nếu không override `equals` thì hành vi kế thừa từ `Object` về cơ bản là so sánh **định danh tham chiếu**.

Không nên thêm `equals` vào mọi entity chỉ để test Mockito qua. Entity có định danh vòng đời, proxy ORM hoặc trường mutable có thể có quy tắc bình đẳng khác. Hãy chọn cơ chế đối chiếu phù hợp với **hợp đồng dữ liệu**, không sửa domain model nhằm làm một verify tạm thời xanh.

## 3. Ví dụ xuyên suốt: thanh toán và gửi biên nhận

Ta có một dịch vụ xử lý thanh toán. Hợp đồng đơn giản:

1. Kiểm tra mã đơn, email và số tiền hợp lệ.
2. Tạo `PaymentCommand` rồi gọi `PaymentGateway.authorize(command)`.
3. Nếu giao dịch bị từ chối, ném `PaymentDeclinedException` và không yêu cầu gửi biên nhận.
4. Nếu được chấp nhận, tạo `PaymentReceipt`, gửi cho khách qua `ReceiptNotifier.send(email, receipt)` rồi trả biên nhận.
5. Mã đơn và **số tiền** trên `PaymentCommand` là những giá trị cần kiểm chứng chính xác, không chỉ kiểm tra rằng có "một lệnh bất kỳ".

Code dưới đây có thể đặt trong package `example.checkout`. Các kiểu package-private được gom vào cùng một đoạn để tiện đọc; trong dự án thật có thể tách file.

~~~java
package example.checkout;

record PaymentCommand(
    String orderId,
    String email,
    long amountCents
) {}

record Authorization(boolean approved, String reference) {}

record PaymentReceipt(String orderId, String authorizationRef) {}

interface PaymentGateway {
    Authorization authorize(PaymentCommand command);
}

interface ReceiptNotifier {
    void send(String email, PaymentReceipt receipt);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptNotifier notifier;

    CheckoutService(
        PaymentGateway gateway,
        ReceiptNotifier notifier
    ) {
        this.gateway = gateway;
        this.notifier = notifier;
    }

    PaymentReceipt pay(
        String orderId, String email, long amountCents
    ) {
        if (orderId == null || orderId.isBlank()
                || email == null || email.isBlank()
                || amountCents <= 0) {
            throw new IllegalArgumentException(
                "Invalid payment request"
            );
        }

        PaymentCommand command = new PaymentCommand(
            orderId, email, amountCents
        );
        Authorization authorization = gateway.authorize(command);

        if (!authorization.approved()) {
            throw new PaymentDeclinedException(orderId);
        }

        PaymentReceipt receipt = new PaymentReceipt(
            orderId, authorization.reference()
        );
        notifier.send(email, receipt);
        return receipt;
    }
}
~~~

**Giả định của ví dụ:** cổng thanh toán trả một `Authorization` không null; lỗi timeout hoặc thiếu phản hồi cần hợp đồng và test khác. Các phép toán dùng cent để tránh số thực cho tiền; ví dụ không mô hình hóa idempotency, đối soát giao dịch hay giao hàng thật.

Sơ đồ tương tác:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as CheckoutService thật
    participant G as PaymentGateway mock
    participant N as ReceiptNotifier mock
    T->>G: stub authorize(expectedCommand)
    T->>S: pay("ORD-1", email, 10000)
    S->>S: new PaymentCommand(...)
    S->>G: authorize(newCommand)
    Note over G: Mockito so sánh theo equals()
    G-->>S: Authorization(true, "AUTH-1")
    S->>N: send(email, receipt)
    S-->>T: PaymentReceipt
    T->>G: verify authorize(expectedCommand)
~~~

Test không kiểm tra thanh toán thật hay gửi email qua mạng. Nó kiểm tra rằng dịch vụ gọi đúng **cổng phụ thuộc đã được mock** với dữ liệu phù hợp.

## 4. Test đầu tiên: truyền đối tượng mong đợi trực tiếp

Đây là lớp test JUnit Jupiter dùng Mockito. `MockitoExtension` khởi tạo `@Mock` trước mỗi test; `CheckoutService` được tạo thật bằng constructor.

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptNotifier notifier;

    @Test
    void acceptsEqualPaymentCommandAndNotifies() {
        PaymentCommand expected = new PaymentCommand(
            "ORD-1", "lan@example.test", 10_000L
        );
        when(gateway.authorize(expected))
            .thenReturn(new Authorization(true, "AUTH-1"));

        CheckoutService service = new CheckoutService(
            gateway, notifier
        );

        PaymentReceipt actual = service.pay(
            "ORD-1", "lan@example.test", 10_000L
        );

        PaymentReceipt expectedReceipt =
            new PaymentReceipt("ORD-1", "AUTH-1");

        assertEquals(expectedReceipt, actual);
        verify(gateway).authorize(expected);
        verify(notifier).send(
            "lan@example.test", expectedReceipt
        );
    }
}
~~~

Điểm quan trọng nhất: `expected` trong test và `command` trong `CheckoutService` được tạo bởi **hai lệnh `new` khác nhau**. Stubbing và verification vẫn khớp vì **`PaymentCommand` là record có `equals` theo giá trị**.

Test chứng minh ba yêu cầu độc lập:

- `assertEquals(expectedReceipt, actual)`: kết quả công khai đúng.
- `verify(gateway).authorize(expected)`: gateway nhận chính xác mã đơn, email và số tiền về mặt giá trị.
- `verify(notifier).send("lan@example.test", expectedReceipt)`: yêu cầu gửi biên nhận được gọi đúng một lần với dữ liệu đúng.

Ở đây không cần `eq(expected)`: cả `authorize` lẫn `send` đều dùng đối số cụ thể, chưa kết hợp matcher nào. Chọn dạng đơn giản nhất sẽ giúp người đọc hiểu test nhanh hơn.

### Điều gì xảy ra nếu số tiền bị sai?

Giả sử dịch vụ vô tình dùng `amountCents - 1_000L` khi tạo `PaymentCommand`. Giá trị gửi tới gateway không còn bằng `expected`. Khi đó:

- Stubbing `authorize(expected)` có thể không khớp; trong mock thông thường, phương thức có thể trả `null`, dẫn tới lỗi khi dùng `authorization.approved()`.
- Với strict stubbing, Mockito có thể báo lỗi về đối số không khớp stubbing.
- Ngay cả khi test sử dụng stub rộng hơn để cho phép chạy tiếp, phép verify theo giá trị hoặc captor vẫn có thể phát hiện số tiền sai.

Không nên sửa sai lệch nghiệp vụ bằng cách thay tất cả matchers thành `any()`: điều đó làm test kém khả năng bắt lỗi thu sai số tiền.

## 5. eq() dùng khi nào, có khác equals() không?

`eq(expected)` là một **argument matcher dùng so sánh giá trị**, theo ngữ nghĩa bằng nhau phù hợp với đối số. Nó thường hữu ích khi **cùng một lời gọi có tham số khác dùng matcher**:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

Mockito yêu cầu: **nếu một đối số được viết bằng matcher, tất cả đối số còn lại trong cùng lời gọi đó cũng phải được mô tả bằng matcher**. Vì vậy, cú pháp sau sai:

~~~java
// Sai: trộn literal và matcher trong cùng send(...).
verify(notifier).send(
    "lan@example.test",
    any(PaymentReceipt.class)
);
~~~

Cú pháp đúng:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

Nếu mục tiêu là kiểm tra **đầy đủ nội dung biên nhận**, nên dùng literal/record cụ thể như mục 4; matcher `any(PaymentReceipt.class)` quá rộng nếu receipt có thể sai mã đơn hoặc tham chiếu thanh toán.

### eq và literal thường tương đương khi đều kiểm tra giá trị

~~~java
// Dạng tự nhiên, không sử dụng matcher.
verify(gateway).authorize(
    new PaymentCommand("ORD-1", "lan@example.test", 10_000L)
);

// Dạng dùng matcher so sánh giá trị, không cần thiết trong trường hợp này.
verify(gateway).authorize(
    eq(new PaymentCommand("ORD-1", "lan@example.test", 10_000L))
);
~~~

Hai cách trên thường hướng tới cùng tiêu chí về **bằng nhau theo giá trị**. Sự khác biệt chính là `eq` tham gia vào cơ chế argument matchers của Mockito; nó không biến so sánh `equals` thành kiểm tra cùng instance.

Lưu ý Mockito có các overload matcher cho kiểu nguyên thủy để giữ đúng kiểu trong lời gọi. Ví dụ, đối với `long`, viết `eq(10_000L)` thay vì một literal `int` nếu phương thức yêu cầu `long`.

## 6. equals() và same(): bằng nhau khác với cùng một đối tượng

Hãy so sánh:

| Cú pháp | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| `verify(mock).accept(expected)` | Đối số thực khớp giá trị được cung cấp, thường qua `equals` | DTO, record, chuỗi, value object |
| `verify(mock).accept(eq(expected))` | Matcher kiểm tra bằng nhau theo giá trị | Khi phải kết hợp với matcher khác |
| `verify(mock).accept(same(expected))` | Đối số thực là **chính instance expected** | Hợp đồng thực sự yêu cầu giữ một tham chiếu |
| `verify(mock).accept(argThat(rule))` | Đối số thực thỏa predicate | Chỉ một số trường là quan trọng |
| `verify(mock).accept(captor.capture())` | Ghi lại đối số để assertion sau | Cần kiểm tra nhiều thuộc tính hoặc biểu thức phức tạp |

Với `PaymentCommand`, service tạo mới đối tượng; do đó `same(expected)` **không phù hợp** dù record được điền toàn bộ trường đúng. Không nên đổi code dịch vụ chỉ để chuyển chính instance do test dựng vào gateway, vì service có quyền tạo một value object mới có cùng ý nghĩa.

### Khi class không override equals

Một class legacy:

~~~java
final class LegacyCommand {
    final String orderId;
    final long amountCents;

    LegacyCommand(String orderId, long amountCents) {
        this.orderId = orderId;
        this.amountCents = amountCents;
    }
}

LegacyCommand first = new LegacyCommand("ORD-1", 10_000L);
LegacyCommand second = new LegacyCommand("ORD-1", 10_000L);

// Vì class kế thừa Object.equals, điều sau đúng:
assertNotEquals(first, second);
~~~

Hai object có trường trông như nhau nhưng **không bằng nhau theo `equals`**, vì class chưa định nghĩa value equality. Nếu dùng `when(mock.call(first))` rồi code tạo `new LegacyCommand(...)` khác, stubbing có thể không khớp.

Các cách xử lý nên cân nhắc:

1. Nếu kiểu đó **thật sự là value object**, dùng record hoặc định nghĩa `equals/hashCode` đúng hợp đồng domain.
2. Nếu không thể sửa class legacy, dùng `argThat(...)` kiểm tra các trường có ý nghĩa.
3. Nếu cần đối chiếu sau khi lời gọi diễn ra, dùng `ArgumentCaptor` rồi assert trường.
4. `refEq(expected)` có thể so sánh phản chiếu các trường, nhưng cần hiểu giới hạn; thường không phải lựa chọn đầu tiên.

**Không nên** dùng `same` để chữa lỗi thiếu `equals` trừ khi identity là yêu cầu thật. `same` thường làm test chặt hơn theo hướng không mong muốn.

## 7. Chọn matcher theo độ chặt cần thiết

Không có matcher "mạnh nhất" cho mọi tình huống. Matcher phù hợp là matcher cho phép đúng những đầu vào hợp lệ theo hợp đồng và từ chối đầu vào làm sai nghiệp vụ.

| Matcher / cách viết | Phạm vi được chấp nhận | Cần cân nhắc |
| --- | --- | --- |
| Literal, record mong đợi | Giá trị cụ thể theo `equals` | Mặc định ưu tiên khi đầu vào phải chính xác |
| `eq(value)` | Giá trị bằng `value` | Dùng để kết hợp với matcher khác |
| `same(value)` | Chính instance `value` | Chỉ khi định danh tham chiếu quan trọng |
| `any()` | Bất kỳ đối tượng, **kể cả null** | Có thể che lỗi null và sai dữ liệu |
| `any(PaymentCommand.class)` | Đối tượng không null, thuộc kiểu phù hợp | Không so từng trường; thường quá rộng cho số tiền |
| `anyString()` | Chuỗi không null | Không khớp `null` |
| `anyInt()` / `anyLong()` | Giá trị số nguyên tương ứng; không khớp wrapper null | Không ràng buộc phạm vi dương hoặc đơn vị tiền |
| `isNull()` | Chính `null` | Dùng khi nhánh null thuộc hợp đồng |
| `notNull()` | Không null | Không kiểm tra nội dung |
| `nullable(String.class)` | `null` hoặc String hợp lệ | Khi API chấp nhận null theo hợp đồng |
| `argThat(predicate)` | Đối số thỏa điều kiện tự viết | Predicate nên ngắn, null-safe và có ý nghĩa |
| `refEq(expected, excludedFields...)` | Đối chiếu trường bằng reflection, có thể loại trừ trường được chỉ định | Hợp với legacy thiếu `equals`, nhưng dễ bám cấu trúc nội bộ |

Matcher nên **đủ chặt để phát hiện lỗi**. Với thanh toán, mã đơn và số tiền quan trọng: thường dùng record mong đợi hoặc matcher kiểm tra rõ hai trường. Với correlation ID do hệ thống tạo, có thể chỉ cần ID không null, đúng định dạng nếu hợp đồng không yêu cầu biết giá trị cụ thể.

### Một quy trình chọn đơn giản

~~~mermaid
flowchart TD
    A["Cần đối chiếu tham số"] --> B{"Toàn bộ giá trị phải đúng?"}
    B -->|Có| C["Literal / record / equals"]
    B -->|Không| D{"Chỉ cần không null/đúng kiểu?"}
    D -->|Có| E["any(Type.class) / notNull()"]
    D -->|Không| F{"Chỉ vài thuộc tính cần đúng?"}
    F -->|Có| G["argThat(predicate) ngắn"]
    F -->|Cần xem nhiều trường sau lời gọi| H["ArgumentCaptor + assertion"]
    C --> I{"Phải kết hợp matcher ở tham số khác?"}
    I -->|Có| J["eq(value) cho tham số cần chính xác"]
    I -->|Không| K["Giữ cú pháp literal"]
~~~

Nếu thuật toán kiểm tra thuộc tính bắt đầu dài và phức tạp, đừng cố viết một predicate lớn. Có thể dùng captor và assertion đặt tên rõ ràng, hoặc một helper assertion trong test.

## 8. argThat: khi chỉ một số thuộc tính quan trọng

`argThat` nhận một predicate. Ví dụ, giả sử reference do PaymentGateway tạo có tiền tố `AUTH-` và test chỉ muốn biết mã đơn trong biên nhận đúng, không phụ thuộc chuỗi reference cụ thể:

~~~java
@Test
void checksReceiptContractUsingPartialMatcher() {
    when(gateway.authorize(any(PaymentCommand.class)))
        .thenReturn(new Authorization(true, "AUTH-XYZ"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    PaymentReceipt actual =
        service.pay("ORD-2", "mai@example.test", 5_000L);

    assertEquals("ORD-2", actual.orderId());

    verify(notifier).send(
        eq("mai@example.test"),
        argThat(receipt ->
            receipt != null
                && "ORD-2".equals(receipt.orderId())
                && receipt.authorizationRef() != null
                && receipt.authorizationRef().startsWith("AUTH-")
        )
    );
}
~~~

Đoạn test này là một **phương thức bổ sung trong `CheckoutServiceTest` ở mục 4**, dùng các trường `@Mock` đã định nghĩa và static imports tương ứng.

Ở đây:

- `eq("mai@example.test")` kiểm tra email chính xác và tuân thủ quy tắc "mọi tham số đều là matcher" khi tham số thứ hai dùng `argThat`.
- Predicate kiểm tra những trường thực sự thuộc hợp đồng.
- Điều kiện `receipt != null` và `authorizationRef() != null` tránh `NullPointerException` do matcher tự viết.
- `any(PaymentCommand.class)` trong phần stubbing chỉ giúp cổng trả kết quả cho đầu vào không null; nếu mục tiêu test là số tiền gửi tới gateway, **cần verify hoặc capture thêm số tiền**, không để matcher rộng làm mất khả năng phát hiện lỗi.

Đừng chuyển mọi test sang `argThat`. Khi dữ liệu đầy đủ đã biết, `verify(notifier).send(email, new PaymentReceipt(...))` rõ và dễ bảo trì hơn.

## 9. ArgumentCaptor: khi cần đọc và kiểm tra đối số sau Act

`ArgumentCaptor` cũng liên quan đến cơ chế matcher, nhưng thường dùng cho một nhu cầu khác: thay vì mô tả tất cả điều kiện trong predicate, ta **bắt lại tham số đã được truyền** rồi kiểm tra chi tiết.

~~~java
@Test
void capturesPaymentCommandAndChecksItsFields() {
    when(gateway.authorize(any(PaymentCommand.class)))
        .thenReturn(new Authorization(true, "AUTH-3"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    service.pay("ORD-3", "minh@example.test", 7_000L);

    ArgumentCaptor<PaymentCommand> commandCaptor =
        ArgumentCaptor.forClass(PaymentCommand.class);

    verify(gateway).authorize(commandCaptor.capture());

    PaymentCommand sent = commandCaptor.getValue();
    assertEquals("ORD-3", sent.orderId());
    assertEquals("minh@example.test", sent.email());
    assertEquals(7_000L, sent.amountCents());
}
~~~

Trong ví dụ, captor lấy **đối tượng đã truyền qua lời gọi trên mock**; nó không chứng minh ngân hàng thật đã trừ tiền. Test vẫn dùng `CheckoutService` thật, nhưng `PaymentGateway` là test double.

**Chọn captor thay vì predicate khi**:

- Có nhiều thuộc tính cần assertion, ví dụ ID, email, số tiền và metadata.
- Cần thông báo lỗi JUnit chi tiết cho từng trường.
- Dữ liệu được xây dựng trong service, không tiện tạo nguyên object mong đợi.
- Có nhiều lời gọi cần đọc tất cả đối số với `getAllValues()`, nhưng phải cân nhắc số lần gọi có thuộc hợp đồng không.

**Không nên dùng captor trong `when(...)`** khi chỉ muốn chuẩn bị phản hồi. Matcher trong stubbing nên diễn đạt điều kiện tạo dữ liệu; captor hữu ích hơn trong `verify(...)` sau bước Act.

Đối với một record ba trường mà mọi trường đều đã biết, test dùng **giá trị cụ thể** ở mục 4 vẫn gọn hơn ví dụ captor này.

## 10. Null, kiểu dữ liệu và primitive: các trường hợp dễ nhầm

Mockito phân biệt các matcher này:

~~~java
any()                          // có thể khớp null
any(String.class)              // không khớp null
anyString()                    // không khớp null
isNull()                       // chỉ khớp null
notNull()                      // không khớp null
nullable(String.class)         // null hoặc String
eq("lan@example.test")         // đúng giá trị theo equality
~~~

Điều này quan trọng nếu một API cho phép truyền null. Ví dụ một interface độc lập:

~~~java
interface NullableSink {
    void accept(String value);
}

NullableSink sink = mock(NullableSink.class);
sink.accept(null);

verify(sink).accept(isNull()); // Khớp với null đã truyền.
~~~

Nếu dùng `verify(sink).accept(anyString())` cho lời gọi `null` trên, phép verify sẽ không khớp. Nhưng `any()` lại chấp nhận `null`, nên nó có thể vô tình che lỗi "tham số bắt buộc có giá trị".

**Kiểu primitive và wrapper:** `anyLong()` dành cho `long` hoặc `Long` không null, `anyInt()` dành cho `int` hoặc `Integer` không null. Khi chữ ký nhận wrapper nullable, hãy chọn `isNull` hoặc `nullable(Long.class)` nếu cần kiểm thử giá trị null, thay vì tin rằng `anyLong()` sẽ nhận cả null.

**Overload phương thức:** nếu một interface overload `send(String)` và `send(Object)`, matcher quá tổng quát như `any()` có thể làm code thiếu rõ ràng hoặc phát sinh vấn đề chọn overload khi biên dịch. Dùng matcher có kiểu cụ thể như `anyString()` hoặc `any(String.class)` để diễn đạt đúng chữ ký cần test.

**Đối số kiểu biến thiên (varargs):** cách đối sánh từng phần tử và toàn mảng có thay đổi giữa các dòng Mockito. Với Mockito 5, cần chỉ định kiểu mảng phù hợp, chẳng hạn `any(String[].class)`, nếu ý định là khớp một varargs array. Không suy diễn rằng một `any()` luôn có nghĩa "bất kỳ số phần tử nào" qua mọi phiên bản.

## 11. Vì sao không được dùng matcher bên ngoài when và verify?

Mockito không trả về một đối tượng matcher thực sự từ `eq(...)` hoặc `anyString()` để bạn lưu vào biến rồi truyền đi. Các hàm matcher **đăng ký matcher với Mockito và trả một giá trị giả phù hợp chữ ký** (thường là `null` hoặc giá trị primitive mặc định).

Ví dụ **không nên làm**:

~~~java
// Sai ý tưởng: không phải lấy một "giá trị email linh hoạt".
String emailMatcher = eq("lan@example.test");

// Sai: gọi matcher ở một nơi không phải invocation do Mockito quản lý.
service.pay("ORD-4", anyString(), 10_000L);
~~~

Cách đúng là đặt matcher **ngay trong lời gọi phương thức trên mock ở `when(...)` hoặc `verify(...)`**:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

Lý do là matcher được lưu trong ngữ cảnh nội bộ của Mockito cho lần stubbing hoặc verification tương ứng. Sử dụng không đúng vị trí có thể dẫn đến `InvalidUseOfMatchersException`, thậm chí tạo ra giá trị `null` vô tình lọt vào code ứng dụng.

### Quy tắc không trộn matcher với literal

Ví dụ sai và đúng khi gọi phương thức có hai tham số:

~~~java
// SAI:
verify(notifier).send(
    "lan@example.test",
    any(PaymentReceipt.class)
);

// ĐÚNG: cả hai đều là matcher:
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);

// ĐÚNG: cả hai đều là giá trị cụ thể, không cần matcher:
verify(notifier).send(
    "lan@example.test",
    new PaymentReceipt("ORD-1", "AUTH-1")
);
~~~

Quy tắc này áp dụng cho **cả stubbing lẫn verification**. Khi một tham số đã dùng `argThat`, `any...`, `isNull` hoặc `capture()`, các tham số còn lại của **cùng invocation** phải được mô tả bằng matcher phù hợp.

## 12. refEq: có nên dùng reflection để bỏ qua equals?

Đối với class legacy không override `equals()`, Mockito hỗ trợ `refEq(expected, String... excludedFields)`. Nó so sánh các trường bằng reflection và có thể bỏ qua tên trường được liệt kê.

Ví dụ minh họa với `LegacyCommand` ở mục 6:

~~~java
LegacyCommand expected =
    new LegacyCommand("ORD-1", 10_000L);

// Nếu gateway có phương thức nhận LegacyCommand,
// có thể kiểm tra trường của đối số bằng reflection:
verify(legacyGateway).authorize(refEq(expected));
~~~

Đoạn trên **giả định** có `LegacyPaymentGateway legacyGateway` với phương thức `authorize(LegacyCommand)` và đối tượng đã được code dưới test sử dụng; đây là minh họa cú pháp, không phải một phần của bộ test `CheckoutService` trước đó.

`refEq` có thể hữu ích khi kiểu không thể sửa và bạn muốn kiểm tra các trường dữ liệu. Tuy nhiên:

- So sánh reflection không phải hợp đồng `equals` của domain; nó phụ thuộc cấu trúc field.
- Có thể loại trừ trường không quan trọng, nhưng loại trừ quá nhiều sẽ làm test bỏ sót lỗi.
- Việc so sánh có giới hạn ở đối tượng lồng nhau; không nên mặc định nó thay thế một **deep equality** hoàn chỉnh.
- Refactor đổi field nội bộ có thể làm test hỏng dù contract ngoài không đổi.

**Ưu tiên** value object/record, `argThat` hoặc captor khi có thể diễn đạt hợp đồng rõ hơn. Không nên dùng reflection matcher chỉ để không phải suy nghĩ xem trường nào thực sự quan trọng.

## 13. Khi nào nên verify và khi nào chỉ assert kết quả?

Một matcher chính xác chỉ có ích khi **tương tác đó đáng kiểm tra**. Ví dụ với lệnh thanh toán, sai số tiền có tác động trực tiếp và cần được kiểm soát:

~~~java
verify(gateway).authorize(
    new PaymentCommand(
        "ORD-1", "lan@example.test", 10_000L
    )
);
~~~

Ngược lại, đừng verify mọi bước biến đổi dữ liệu bên trong `CheckoutService`: đọc getter, chuẩn hóa chuỗi, tạo DTO tạm hoặc gọi helper. Nếu hợp đồng chỉ yêu cầu trả đúng `PaymentReceipt`, một assertion trên kết quả có thể đủ.

Bảng lựa chọn:

| Điều muốn chứng minh | Cách kiểm tra thường phù hợp |
| --- | --- |
| Tổng tiền cuối cùng đúng | `assertEquals(expected, actual)` trên kết quả thật |
| Gateway nhận đúng mã đơn và tiền | `verify(gateway).authorize(expectedCommand)` |
| Chỉ một số trường của command cần đúng | `argThat(...)` hoặc `ArgumentCaptor` |
| Cổng không được gọi khi input sai | `verifyNoInteractions(gateway)` |
| Không gửi biên nhận khi thanh toán bị từ chối | `verifyNoInteractions(notifier)` |
| Dữ liệu đã được lưu thật | Fake có trạng thái cho unit test; integration test cho persistence thật |

### Ví dụ nhánh âm: tránh dùng matcher để che lỗi

Test từ chối:

~~~java
@Test
void declinedPaymentDoesNotSendReceipt() {
    PaymentCommand expected = new PaymentCommand(
        "ORD-5", "lan@example.test", 10_000L
    );
    when(gateway.authorize(expected))
        .thenReturn(new Authorization(false, "DECLINED"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.pay("ORD-5", "lan@example.test", 10_000L)
    );

    verify(gateway).authorize(expected);
    verifyNoInteractions(notifier);
}
~~~

Ở đây không cần `never()` với một email hoặc receipt cụ thể. Yêu cầu là **không gửi bất kỳ biên nhận nào** ở nhánh từ chối, nên `verifyNoInteractions(notifier)` diễn đạt đúng hơn.

Với đầu vào không hợp lệ:

~~~java
@Test
void invalidAmountDoesNotCallDependencies() {
    CheckoutService service =
        new CheckoutService(gateway, notifier);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.pay("ORD-6", "lan@example.test", 0L)
    );

    verifyNoInteractions(gateway, notifier);
}
~~~

Không cấu hình stubbing thừa ở nhánh này vì logic validation của service dừng trước khi gọi mock.

## 14. Các lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Trộn matcher và literal; hoặc gọi matcher ngoài context `when/verify` | Dùng `eq` cho các tham số literal trong invocation có matcher; đặt matcher trực tiếp |
| `Wanted but not invoked` khi object có trường giống nhau | Class không có `equals` theo giá trị, hoặc thực sự sai đối số | Đọc `equals` của type; dùng record, `argThat` hoặc captor |
| `verify(...same(expected))` thất bại sau refactor | Code tạo một instance mới có cùng dữ liệu | Dùng equality thay vì identity nếu hợp đồng không yêu cầu cùng instance |
| Stubbing không khớp khiến nhận `null` | Đối số thực khác giá trị đã stub | So sánh command thật; kiểm tra số tiền, ID, kiểu và strictness |
| `anyString()` không khớp `null` | Matcher chỉ nhận chuỗi không null | Dùng `isNull()` hoặc `nullable(String.class)` nếu null hợp lệ |
| Test vẫn xanh dù gateway nhận sai số tiền | Dùng `any()` quá rộng trong cả stub lẫn verify | Assert chính xác tiền qua record, `argThat` hoặc captor |
| Matcher `argThat` tự ném NPE | Predicate truy cập trường của null | Thêm điều kiện null-safe |
| Test fail vì DTO thay class nhưng dữ liệu giống nhau | Verify dựa vào identity/reflection/field nội bộ | Chuyển sang value equality hoặc kiểm tra trường thuộc contract |
| Đánh giá trạng thái thật chỉ bằng verify | Verify chỉ thấy lời gọi trên mock | Dùng fake có trạng thái hoặc integration test đúng ranh giới |
| Code test khó đọc do nhiều matcher lồng nhau | Tiêu chí đối chiếu không được diễn đạt rõ | Đơn giản hóa literal, tạo expected record, hoặc captor + assertion |

**Khi đọc lỗi Mockito**, xem phần "wanted" và "actual invocation": khác phương thức, khác instance mock, khác số tiền hay khác giá trị theo `equals`? Kiểm tra cả bước Act và đối tượng được inject vào service. Không sửa bằng matcher rộng hơn trước khi hiểu sai lệch đó là lỗi nghiệp vụ hay chỉ là ràng buộc thừa trong test.

## 15. Bài tập thực hành

**Bài tập A — equals và record:** Tạo hai `PaymentCommand` khác instance nhưng có cùng ba field. Viết `assertEquals` và `assertNotSame`. Giải thích vì sao `verify(gateway).authorize(expected)` có thể khớp đối tượng mới mà `CheckoutService` tạo.

**Bài tập B — phát hiện số tiền sai:** Đổi số tiền trong `PaymentCommand` mong đợi thành 9.000 cent trong khi code gửi 10.000 cent. Dự đoán kết quả khi dùng matcher giá trị cụ thể và khi thay bằng `any(PaymentCommand.class)`. Cách nào bảo vệ nghiệp vụ tốt hơn?

**Bài tập C — quy tắc matcher:** Một test viết `verify(notifier).send("lan@example.test", any(PaymentReceipt.class))`. Sửa thành cú pháp hợp lệ. Nếu muốn kiểm tra cả email và receipt chính xác, hãy viết một cách không cần matcher.

**Bài tập D — giá trị và identity:** Class `LegacyCommand` không override `equals`. Hai instance cùng giá trị có bằng nhau không? Bạn sẽ chọn `same`, `argThat`, `refEq` hay định nghĩa `equals` như thế nào nếu không thể sửa class production?

**Bài tập E — kiểm tra một phần:** Viết verify cho `notifier.send(...)` chỉ yêu cầu email `mai@example.test`, receipt có `orderId="ORD-8"` và `authorizationRef` có tiền tố `AUTH-`. Predicate cần xử lý null thế nào?

**Bài tập F — captor:** Stub gateway bằng `any(PaymentCommand.class)` để trả `Authorization` thành công; gọi `CheckoutService.pay("ORD-9", "minh@example.test", 25_000L)`. Dùng `ArgumentCaptor` để assert chính xác mã đơn, email và số tiền đã gửi tới gateway.

**Bài tập G — null:** `NullableSink.accept(null)` đã được gọi. Matcher nào khớp chắc chắn: `any()`, `anyString()` hay `isNull()`? Matcher nào thể hiện rõ nhất rằng hợp đồng **yêu cầu null**?

**Bài tập H — test bền vững:** Một nhóm muốn verify từng phương thức helper và luôn dùng `same` với mọi DTO. Hãy đề xuất cách viết test chỉ ràng buộc dữ liệu trên ranh giới thanh toán/biên nhận để các refactor hợp lệ không làm test hỏng.

### Gợi ý đáp án

| Bài | Điểm cần nhớ |
| --- | --- |
| A | Record tạo `equals` theo giá trị; hai `new` khác tham chiếu vẫn bằng nhau |
| B | Matcher quá rộng có thể không bắt được sai số tiền; equality hoặc captor giữ yêu cầu chính xác |
| C | Dùng `eq("lan@example.test")` cùng `any(...)`; hoặc hai literal/record không matcher |
| D | Class không override `equals` thường so sánh identity; ưu tiên domain value semantics hoặc kiểm tra thuộc tính quan trọng |
| E | `eq(email)` kết hợp `argThat(receipt -> receipt != null && ...)` |
| F | `captor.capture()` tại `verify(gateway).authorize(...)`, assert ba field trên `getValue()` |
| G | `any()` và `isNull()` đều khớp null, nhưng `isNull()` diễn đạt đúng ý định; `anyString()` không khớp |
| H | Verify các lời gọi thuộc hợp đồng bằng giá trị/thuộc tính, assert kết quả; không khóa identity và helper nội bộ |

## 16. Checklist trước khi chốt test

- [ ] Tôi đã xác định tham số nào cần **đúng chính xác** theo nghiệp vụ.
- [ ] Khi có value object/record, tôi ưu tiên giá trị cụ thể hoặc `equals`.
- [ ] Tôi biết `eq(value)` dựa trên equality, **không phải** kiểm tra cùng instance.
- [ ] Tôi chỉ dùng `same(value)` nếu identity thực sự thuộc hợp đồng.
- [ ] Không trộn matcher với literal trong cùng invocation.
- [ ] Không gọi `any/eq/argThat` bên ngoài context stubbing hoặc verification.
- [ ] Tôi phân biệt matcher cho giá trị null và không null.
- [ ] Matcher trong stubbing không rộng tới mức che sai mã đơn hoặc số tiền.
- [ ] Predicate `argThat` đủ ngắn, null-safe và kiểm tra đúng thuộc tính.
- [ ] Tôi sử dụng `ArgumentCaptor` ở phần verification khi cần kiểm tra nhiều trường.
- [ ] Tôi không xem `verify` là bằng chứng dữ liệu đã lưu hay thanh toán thật.
- [ ] Test vẫn hợp lệ khi code tạo DTO mới cùng giá trị hoặc đổi helper nội bộ.
- [ ] Các verification bổ sung phản ánh hành vi công khai, không phải mọi chi tiết triển khai.

### Tài liệu tham khảo chính thức

- [Mockito ArgumentMatchers — `eq`, `same`, `argThat`, `refEq`, null và quy tắc mọi tham số là matcher](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito API — argument matching, stubbing và verify](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentCaptor](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — assertions](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — record classes](https://docs.oracle.com/en/java/javase/17/language/records.html)

---

**Ghi nhớ:** Hãy bắt đầu bằng **giá trị cụ thể và `equals()`** khi hợp đồng cần đúng dữ liệu. Dùng `eq` để phối hợp với matcher khác, `argThat` khi chỉ một số trường quan trọng và `ArgumentCaptor` khi muốn kiểm tra nhiều thuộc tính sau lời gọi. `same` chỉ phù hợp khi **cùng instance** là yêu cầu thực sự. Matcher càng rộng không đồng nghĩa test càng tốt: hãy chọn mức đối sánh đủ chặt để bắt lỗi nghiệp vụ, nhưng không khóa test vào chi tiết triển khai có thể thay đổi khi refactor.
