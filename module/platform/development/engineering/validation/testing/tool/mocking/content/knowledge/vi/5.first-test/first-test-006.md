# Kiểm chứng một lời gọi bằng verify

## 1. Bài kiểm thử đầu tiên: từ kết quả trả về đến lời gọi có ý nghĩa

Trong chương **Bài kiểm thử đầu tiên** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng Mockito để cô lập một phụ thuộc của đối tượng đang kiểm thử. Sau khi biết tạo mock và stub phản hồi, câu hỏi tiếp theo là: **làm sao chứng minh dịch vụ đã gửi đúng một lệnh tới phụ thuộc?**

Ví dụ, sau khi thanh toán thành công, dịch vụ phải yêu cầu gửi biên nhận cho khách hàng. Việc trả về `true` cho người gọi chưa chứng minh yêu cầu gửi biên nhận đã được thực hiện. Đó là lúc dùng `verify` của Mockito:

~~~java
verify(receiptSender).sendReceipt("buyer@example.test", "ORD-001");
~~~

Dòng này kiểm tra rằng phương thức `sendReceipt` đã được gọi **đúng một lần** với hai đối số tương ứng. Nếu không có lời gọi, có nhiều hơn một lời gọi cùng bộ đối số, hoặc chỉ có lời gọi với tham số khác, phép kiểm tra sẽ thất bại.

Chủ đề này nối liền các kỹ năng của module: phân biệt mock, stub, fake, spy; dùng `when(...).thenReturn(...)` để tạo điều kiện chạy; dùng argument matcher, `verify` và sau này là `ArgumentCaptor` để quan sát tương tác; quan trọng hơn cả là chọn tương tác **thực sự thuộc hợp đồng** để test không dễ vỡ khi refactor.

Sau bài học, bạn sẽ có thể:

- Viết một test JUnit Jupiter dùng Mockito với mô hình **Arrange – Act – Assert/Verify**.
- Hiểu chính xác `verify(mock).method(arguments)` kiểm tra điều gì và **không** kiểm tra điều gì.
- Phân biệt hành vi mặc định **một lần** với `times(1)`, `times(2)`, `never()` và `verifyNoInteractions(...)`.
- Kiểm chứng đúng đối số, sử dụng `eq` hoặc `anyString` khi có lý do và tránh matcher quá rộng.
- Nhận diện test tương tác quá chặt, thông báo verify thất bại và một số trường hợp cần dùng assertion trạng thái hoặc integration test.

## 2. Khi nào lời gọi là một phần của hợp đồng?

Hãy xem ba yêu cầu khi người dùng thanh toán:

| Yêu cầu | Điều có thể quan sát | Công cụ kiểm tra phù hợp |
| --- | --- | --- |
| Dịch vụ trả `true` khi thanh toán được chấp nhận | Giá trị trả về | `assertTrue(...)` |
| Đơn hàng lưu trạng thái `PAID` | Trạng thái sau thao tác | Assertion với đối tượng thật, fake repository hoặc integration test |
| Dịch vụ yêu cầu gửi biên nhận **một lần** | Lời gọi đi qua ranh giới gửi thông báo | Mockito `verify(...)` |

Test tương tác là hợp lý khi **chính lệnh gửi đến cộng tác viên** là hành vi cần cam kết. Một số ví dụ khác:

- Khi đơn hàng được xác nhận, publish đúng một sự kiện `OrderConfirmed`.
- Khi thanh toán bị từ chối, **không** yêu cầu gửi biên nhận thành công.
- Khi người dùng yêu cầu xóa tài khoản, gọi cổng xóa dữ liệu với đúng mã người dùng.
- Khi đặt hàng, chỉ gửi một yêu cầu thu tiền cho một lần xử lý để tránh thu lặp.

Ngược lại, nếu chỉ cần biết tổng tiền cuối cùng, `assertEquals(expectedTotal, actualTotal)` thường rõ ràng hơn việc verify một helper nội bộ như `calculateSubtotal()`. Đừng dùng `verify` chỉ vì một đối tượng đã được tạo bằng Mockito.

### Mock, stub và đối tượng thật trong ví dụ này

Trong bài, đối tượng đang kiểm thử là **CheckoutService thật**. Chúng ta thay thế hai phụ thuộc:

- **PaymentGateway:** một Mockito mock được dùng **như stub**, vì test thiết lập phản hồi `true` hoặc `false` bằng `when(...).thenReturn(...)`.
- **ReceiptSender:** một Mockito mock được dùng để **kiểm tra tương tác**, vì test muốn biết dịch vụ có gửi yêu cầu biên nhận với đúng tham số và số lần không.

Một đối tượng tạo bằng `mock(...)` có thể được dùng để stub hoặc verify; thuật ngữ mô tả **vai trò trong test**, không chỉ cách gọi API. Không cần spy, database hay Spring context để làm bài này.

## 3. Mã ứng dụng nhỏ để thực hành

Giả sử hợp đồng nghiệp vụ đơn giản là:

1. Mỗi đơn hàng có mã đơn, email người mua và tổng tiền tính bằng cent để tránh làm tròn số thực.
2. `CheckoutService` gửi yêu cầu thanh toán tới `PaymentGateway`.
3. Nếu thanh toán được chấp nhận, dịch vụ gọi `ReceiptSender.sendReceipt(email, orderId)` đúng một lần và trả về `true`.
4. Nếu thanh toán bị từ chối, dịch vụ không gửi biên nhận và trả về `false`.

Ta dùng Java 17+ (vì ví dụ sử dụng `record`), JUnit Jupiter và Mockito. Trong dự án thực tế, đặt các lớp dưới `src/main/java` và lớp test dưới `src/test/java`, cùng package `example.checkout`.

**Mã ứng dụng — `CheckoutService.java` và các kiểu phụ thuộc:**

~~~java
package example.checkout;

record Order(String id, String email, long totalCents) {}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void sendReceipt(String email, String orderId);
}

final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptSender receiptSender;

    CheckoutService(
        PaymentGateway payments,
        ReceiptSender receiptSender
    ) {
        this.payments = payments;
        this.receiptSender = receiptSender;
    }

    boolean checkout(Order order) {
        boolean accepted = payments.charge(
            order.id(), order.totalCents()
        );

        if (accepted) {
            receiptSender.sendReceipt(order.email(), order.id());
        }

        return accepted;
    }
}
~~~

Để chạy test với `@ExtendWith(MockitoExtension.class)`, dự án cần JUnit Jupiter và artifact `mockito-junit-jupiter` trong test dependencies, cùng Mockito core tương thích. Nếu dùng Spring Boot, `spring-boot-starter-test` thường quản lý bộ test dependency này; nếu dùng Java thuần, hãy cấu hình JUnit Platform và phiên bản phù hợp trong Maven/Gradle. **Test ở đây không cần `@SpringBootTest`** vì đối tượng dịch vụ được tạo trực tiếp.

### Hình dung luồng tương tác

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as CheckoutService thật
    participant P as PaymentGateway mock
    participant R as ReceiptSender mock
    T->>P: stub charge(...) trả true
    T->>S: checkout(order)
    S->>P: charge(orderId, total)
    P-->>S: true
    S->>R: sendReceipt(email, orderId)
    S-->>T: true
    T->>R: verify sendReceipt(email, orderId)
~~~

**Điểm mấu chốt:** lời gọi `sendReceipt(...)` thực sự được thực hiện trong `checkout(...)` ở bước **Act**. `verify(...)` ở cuối test chỉ **kiểm tra lại lịch sử tương tác mà Mockito ghi nhận**; nó không gửi một biên nhận mới.

## 4. Viết test đầu tiên: Arrange – Act – Assert – Verify

Đây là một test có thể đặt trong `src/test/java/example/checkout/CheckoutServiceTest.java`:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway payments;

    @Mock
    ReceiptSender receiptSender;

    @Test
    void guiBienNhanMotLanKhiThanhToanThanhCong() {
        // Arrange: tạo đối tượng thật và quy định phản hồi của gateway.
        Order order = new Order(
            "ORD-001", "buyer@example.test", 125_000L
        );
        when(payments.charge("ORD-001", 125_000L))
            .thenReturn(true);

        CheckoutService service =
            new CheckoutService(payments, receiptSender);

        // Act: gọi hành vi đang kiểm thử.
        boolean accepted = service.checkout(order);

        // Assert: kiểm tra kết quả trả về.
        assertTrue(accepted);

        // Verify: kiểm tra lệnh gửi biên nhận đã xảy ra đúng một lần.
        verify(receiptSender).sendReceipt(
            "buyer@example.test", "ORD-001"
        );
    }
}
~~~

Hãy đọc test theo từng bước:

| Bước | Câu lệnh | Ý nghĩa |
| --- | --- | --- |
| **Arrange** | `@Mock`, `when(payments.charge(...)).thenReturn(true)` | Tạo môi trường cô lập và ép gateway chấp nhận thanh toán |
| **Act** | `service.checkout(order)` | Kích hoạt code thật cần kiểm thử |
| **Assert** | `assertTrue(accepted)` | Chứng minh kết quả công khai của dịch vụ |
| **Verify** | `verify(receiptSender).sendReceipt(...)` | Chứng minh một yêu cầu gửi biên nhận có tham số đúng đã được đưa qua ranh giới |

**Vì sao hai phép kiểm tra cùng có ích?** Dịch vụ có thể trả `true` nhưng quên gửi biên nhận: `assertTrue` vẫn qua, còn `verify` bắt lỗi. Ngược lại, dịch vụ có thể gửi biên nhận nhưng trả `false`: `verify` qua, còn `assertTrue` bắt lỗi. Hai phép kiểm tra hướng tới hai điều khác nhau trong hợp đồng.

`MockitoExtension` khởi tạo các trường `@Mock` trước mỗi test và hỗ trợ quản lý cách sử dụng stubbing. Ở test này, chúng ta truyền mock vào constructor, nên không cần `@InjectMocks`. Việc tạo trực tiếp đối tượng thật giúp thấy rõ phụ thuộc nào đang được thay thế.

## 5. Hiểu đúng cú pháp verify

Cú pháp thường dùng:

~~~java
verify(mock).method(expectedArgument1, expectedArgument2);
~~~

Thực chất nó tương đương với:

~~~java
verify(mock, times(1))
    .method(expectedArgument1, expectedArgument2);
~~~

`times(1)` là mặc định khi không chỉ rõ VerificationMode. Trong ví dụ:

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

Mockito tìm các lời gọi `sendReceipt` trên **đúng mock `receiptSender`**, đối chiếu đối số với các giá trị mong đợi, rồi yêu cầu có **đúng một lời gọi khớp**. Theo cách dùng thông thường, Mockito so sánh đối số qua `equals` nếu không có argument matcher đặc biệt. Với kiểu value object, `record` hoặc một đối tượng có `equals` phù hợp, việc so sánh thường dễ dự đoán.

**Ba thành phần có vai trò khác nhau:**

- `verify(receiptSender)`: chọn mock và quy tắc xác minh mặc định.
- `.sendReceipt(...)`: chọn phương thức cần kiểm tra; đây là cú pháp mô tả lời gọi kỳ vọng.
- `"buyer@example.test", "ORD-001"`: mô tả các đối số cần khớp.

Mockito có thể trả về lỗi như `Wanted but not invoked` khi không có lời gọi phù hợp, `Argument(s) are different` khi đối số lệch, hoặc thông báo về số lần khi gọi quá nhiều. Nội dung thông báo chính xác phụ thuộc phiên bản Mockito.

### Cái gì được chứng minh, cái gì chưa?

Phép kiểm tra trên chứng minh `CheckoutService` đã **gửi yêu cầu gọi** tới `ReceiptSender` đúng một lần với hai chuỗi đã chỉ định. Nó **không chứng minh email thực sự được gửi đến hộp thư**, không chứng minh adapter SMTP hoạt động, không chứng minh khách nhận được thư. Để kiểm tra hệ thống gửi thư thật, cần integration/end-to-end test ở ranh giới phù hợp.

Cũng không nên nhầm `verify` với `when`:

~~~java
when(payments.charge("ORD-001", 125_000L))
    .thenReturn(true);              // Cấu hình câu trả lời (stub).

verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);                                // Kiểm chứng một lời gọi đã xảy ra.
~~~

Chỉ cấu hình `when(...)` không phải là assertion. Một test không có assertion hoặc verify có ý nghĩa có thể chạy xanh dù hành vi nghiệp vụ sai.

## 6. Kiểm chứng số lần gọi: mặc định, times và never

Một cách đọc rõ các VerificationMode thường gặp:

| Cú pháp | Điều được kiểm tra | Khi nên dùng |
| --- | --- | --- |
| `verify(sender).sendReceipt(email, id)` | Có đúng **1 lần** với bộ đối số này | Khi hợp đồng yêu cầu một lời gọi |
| `verify(sender, times(1)).sendReceipt(email, id)` | Tương đương hàng trên | Khi muốn nhấn mạnh số lần để người đọc thấy ngay |
| `verify(sender, times(2)).sendReceipt(email, id)` | Có đúng **2 lần** khớp | Chỉ khi gửi hai lần thực sự là yêu cầu |
| `verify(sender, never()).sendReceipt(email, id)` | Không có lời gọi **khớp bộ đối số này** | Khi cấm đúng loại tương tác đó |
| `verifyNoInteractions(sender)` | Mock hoàn toàn không nhận bất kỳ lời gọi nào | Khi mọi tương tác với sender đều bị cấm |
| `verify(sender, atLeastOnce()).sendReceipt(email, id)` | Ít nhất một lần khớp | Khi số lần tối đa không phải một ràng buộc |

Với biên nhận giao dịch, mặc định **một lần** thường có ý nghĩa: gửi hai lần có thể làm khách hàng nhận thông báo trùng. Đừng nới từ `times(1)` sang `atLeastOnce()` chỉ để sửa một test đang thất bại; trước hết phải xác định số lần hợp lệ theo hợp đồng.

Ví dụ, giả sử một lập trình viên vô tình gọi:

~~~java
if (accepted) {
    receiptSender.sendReceipt(order.email(), order.id());
    receiptSender.sendReceipt(order.email(), order.id()); // Lỗi gửi hai lần
}
~~~

Test dùng `verify(receiptSender).sendReceipt(...)` sẽ thất bại vì có hai lời gọi khớp, từ đó phát hiện lỗi nhân đôi tác dụng phụ.

**Lưu ý về phạm vi:** `verify(sender).method(args)` chỉ kiểm tra một loại lời gọi cụ thể. Nếu bên cạnh lời gọi khớp còn có một lời gọi tới phương thức khác hoặc tới cùng phương thức với đối số khác, verify hiện tại **không tự động cấm** mọi tương tác bổ sung. Muốn cấm một hành động khác, hãy diễn đạt yêu cầu đó bằng kiểm tra riêng phù hợp.

## 7. Kiểm tra nhánh không được gọi

Một test tốt không chỉ xem điều gì phải xảy ra khi thành công mà còn kiểm tra **tác dụng phụ không được phép xảy ra khi thất bại**.

Nếu gateway từ chối thu tiền, dịch vụ phải trả về `false` và không gửi biên nhận:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Đặt trong CheckoutServiceTest, nơi payments và receiptSender đã có @Mock.
@Test
void khongGuiBienNhanKhiThanhToanBiTuChoi() {
    Order order = new Order(
        "ORD-002", "buyer@example.test", 125_000L
    );
    when(payments.charge("ORD-002", 125_000L))
        .thenReturn(false);

    CheckoutService service =
        new CheckoutService(payments, receiptSender);

    boolean accepted = service.checkout(order);

    assertFalse(accepted);
    verifyNoInteractions(receiptSender);
}
~~~

Dùng `verifyNoInteractions(receiptSender)` là lựa chọn rõ nhất ở đây vì yêu cầu nói **không được tương tác với bộ gửi biên nhận**.

So sánh với:

~~~java
verify(receiptSender, never())
    .sendReceipt("buyer@example.test", "ORD-002");
~~~

Dòng trên chỉ cấm **lời gọi có đúng hai đối số này**. Nếu dịch vụ gửi biên nhận với mã đơn khác hoặc email khác, verify `never()` theo bộ đối số cụ thể vẫn có thể qua. Nếu yêu cầu là "hoàn toàn không gửi biên nhận", `verifyNoInteractions(receiptSender)` chặt hơn và diễn đạt đúng hơn khi đây là mock chỉ phục vụ việc gửi biên nhận.

Nếu đối tượng mock có các phương thức được phép dùng nhưng chỉ **một phương thức cụ thể bị cấm**, ta có thể sử dụng `never()` với matcher phù hợp, ví dụ:

~~~java
verify(receiptSender, never())
    .sendReceipt(anyString(), anyString());
~~~

Nhưng cần hiểu `anyString()` **không khớp `null`**; nếu muốn cấm cả lời gọi truyền `null`, hãy cân nhắc matcher tổng quát như `any()` (có kiểu phù hợp) hoặc một kiểm tra không tương tác rộng hơn. Chọn chế độ verify theo hợp đồng, đừng mặc định tất cả test đều dùng `never()`.

## 8. Kiểm tra đúng tham số: literal, matcher và captor

### Bắt đầu bằng giá trị cụ thể

Nếu email và mã đơn đã biết, đây là cách ngắn và rõ nhất:

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

Với ví dụ này, test có thể bắt lỗi gửi đúng email nhưng nhầm mã đơn, hoặc ngược lại.

### Chỉ dùng argument matcher khi test cần linh hoạt

Mockito hỗ trợ `eq(...)`, `anyString()`, `argThat(...)` và nhiều matcher khác.

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), anyString()
);
~~~

Cách trên kiểm tra email cụ thể, nhưng chấp nhận **bất kỳ chuỗi không null nào** làm mã đơn. Nó phù hợp nếu mã đơn được hệ thống tạo tự động và bài test hiện tại **không** nhằm kiểm tra giá trị mã đơn. Nếu mã đơn chính xác là điều quan trọng, matcher này quá rộng và có thể che lỗi.

Một quy tắc cú pháp của Mockito: khi một tham số dùng matcher trong cùng lời gọi, **mọi tham số còn lại cũng phải được cung cấp bằng matcher**.

~~~java
// Đúng: cả hai đối số đều được mô tả bằng matcher.
verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), eq("ORD-001")
);

// Sai: trộn matcher với giá trị trực tiếp.
verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), "ORD-001"
);
~~~

Dạng sai có thể gây `InvalidUseOfMatchersException`. Ngược lại, khi không cần matcher, bạn có thể dùng **cả hai literal** như test đầu tiên.

### Khi nào nên dùng ArgumentCaptor?

`verify` với literal lý tưởng cho các tham số nhỏ, rõ. Khi lời gọi nhận một DTO phức tạp hoặc giá trị được xây dựng bên trong dịch vụ, `ArgumentCaptor` cho phép giữ lại đối số thực tế và assert các trường cần thiết.

Ví dụ nhỏ dựa trên lời gọi biên nhận đã có:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;

import org.mockito.ArgumentCaptor;

// Sau khi gọi service.checkout(order) trong test thành công:
ArgumentCaptor<String> emailCaptor =
    ArgumentCaptor.forClass(String.class);

verify(receiptSender).sendReceipt(
    emailCaptor.capture(), eq("ORD-001")
);

assertEquals("buyer@example.test", emailCaptor.getValue());
~~~

Đây vẫn là **kiểm tra tương tác**, vì captor chỉ lấy **đối số đã được truyền vào lời gọi trên mock**. Nó không xác nhận email thực sự được gửi và không tạo ra trạng thái lưu trữ. Ở ví dụ đơn giản, `verify(...).sendReceipt("buyer@example.test", "ORD-001")` gọn hơn; captor có giá trị hơn khi đối số là object chứa nhiều trường cần kiểm tra.

Không đặt captor trong phần `when(...)` để đoán dữ liệu sẽ truyền tới. Thường hãy stub đủ để chạy nhánh, rồi capture trong `verify(...)` sau hành động.

## 9. Test thất bại ra sao và nên đọc thông báo thế nào?

Thử thay đổi có chủ đích một dòng để hiểu ý nghĩa verify:

| Thay đổi trong `CheckoutService` | Test thành công ban đầu sẽ ra sao? | Điều được phát hiện |
| --- | --- | --- |
| Bỏ hẳn `receiptSender.sendReceipt(...)` | `verify` thất bại vì không có lời gọi | Thiếu hành động gửi biên nhận |
| Gọi `sendReceipt(...)` hai lần | `verify` thất bại do quá số lần | Gửi biên nhận trùng |
| Đảo thứ tự `email` và `orderId` khi truyền | `verify` thất bại do sai đối số | Dữ liệu gửi ra ngoài không đúng |
| Trả `false` dù gateway chấp nhận, nhưng vẫn gửi biên nhận | `assertTrue` thất bại | Sai kết quả công khai |
| Gửi biên nhận ngay cả khi gateway từ chối | Test nhánh từ chối thất bại ở `verifyNoInteractions` | Tác dụng phụ ở nhánh sai |

Khi thấy thông báo Mockito như "Wanted but not invoked", hãy kiểm tra theo thứ tự:

1. **Act đã thực sự chạy chưa?** Test có gọi `service.checkout(order)` trước `verify` không?
2. **Đúng mock chưa?** Đối tượng `receiptSender` truyền vào constructor có phải đúng mock đang được verify không?
3. **Đúng nhánh chưa?** Nếu `payments.charge(...)` trả `false`, nhánh gửi biên nhận không chạy.
4. **Đúng tham số chưa?** Chú ý thứ tự email/mã đơn, ký tự trống, kiểu và `equals`.
5. **Đúng số lần chưa?** Một số lần gọi khác có thể khiến `times(1)` thất bại.
6. **Có gọi bất đồng bộ không?** Nếu hành động chạy trên thread khác sau khi `checkout` trả về, verify ngay lập tức có thể xảy ra quá sớm.

**Với bất đồng bộ:** hãy đợi tín hiệu hoàn tất có kiểm soát, ví dụ `CompletableFuture` trả về từ API hoặc một synchronization primitive phù hợp, **rồi mới verify**. Mockito có cơ chế `timeout(...)` nhưng không nên dùng nó để che một thiết kế test phụ thuộc may rủi vào thời điểm thread chạy.

## 10. Những lỗi người mới hay mắc

### Lỗi 1: verify trước khi gọi code cần kiểm thử

~~~java
// Sai thứ tự:
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);

service.checkout(order);
~~~

Tại thời điểm verify, lời gọi chưa xảy ra, nên test thất bại. Chuyển `verify` xuống sau bước Act.

### Lỗi 2: gọi verify trên đối tượng thật

~~~java
ReceiptSender realSender = new SmtpReceiptSender(/* cấu hình thật */);

// Không phù hợp nếu realSender không phải mock/spy của Mockito.
verify(realSender).sendReceipt("buyer@example.test", "ORD-001");
~~~

Mockito `verify` hoạt động với mock/spy do Mockito tạo ra. Với implementation thật, hãy kiểm tra kết quả/trạng thái qua API phù hợp hoặc dùng integration test. Không thêm mock vào chính object đang kiểm thử chỉ để có thể verify từng phương thức của nó.

### Lỗi 3: không dùng mock đã chuẩn bị

~~~java
ReceiptSender senderInTest = mock(ReceiptSender.class);

// Lỗi thiết lập: service được tạo với sender khác.
CheckoutService service =
    new CheckoutService(payments, anotherSender);

service.checkout(order);

// Verify senderInTest không có lời gọi sẽ thất bại.
verify(senderInTest).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

Luôn kiểm tra **danh tính object** được inject vào service. Lỗi này thường gặp khi dùng hai cách dựng mock, hoặc khi Spring context inject một bean khác với trường `@Mock` trong test.

### Lỗi 4: chỉ stub rồi tưởng đã kiểm tra tương tác

~~~java
when(payments.charge("ORD-001", 125_000L))
    .thenReturn(true);

// Chưa có lời gọi Act và cũng chưa có assertion/verification.
~~~

Stubbing chỉ tạo phản hồi giả để chuẩn bị điều kiện chạy. Nó không kiểm tra `sendReceipt` có xảy ra.

### Lỗi 5: verify mọi thứ vì sợ bỏ sót

~~~java
verify(payments).charge("ORD-001", 125_000L);
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
// Sau đó còn verify mọi getter/helper nội bộ...
~~~

Đây không phải lúc nào cũng sai, nhưng các verify chỉ nên phản ánh **hợp đồng**. Nếu yêu cầu quan trọng nhất là gửi biên nhận sau thanh toán thành công, hãy tập trung vào biên nhận và kết quả trả về. Nếu mỗi lần checkout còn bắt buộc chỉ gửi đúng một lệnh thu tiền, kiểm tra `payments.charge(...)` một lần cũng có giá trị.

### Lỗi 6: lạm dụng verifyNoMoreInteractions

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
verifyNoMoreInteractions(receiptSender);
~~~

`verifyNoMoreInteractions` cấm mọi lời gọi **chưa được verify** trên mock này. Nó có ích nếu hợp đồng thực sự cấm bất kỳ tương tác bổ sung nào; nhưng dùng trong mọi test sẽ khiến test thất bại khi bổ sung một hành động hợp lệ mà không thay đổi yêu cầu nghiệp vụ. **Đừng thêm chỉ để "cho chắc".**

### Lỗi 7: nhầm số lần gọi khớp với tổng số lời gọi

`verify(receiptSender).sendReceipt("buyer@example.test", "ORD-001")` xác nhận một lời gọi khớp bộ đối số này; nó không khẳng định cả mock chỉ có một lời gọi duy nhất trong mọi tình huống. Nếu giao diện có nhiều chức năng, hãy quyết định rõ tương tác nào bị cấm, tương tác nào được phép.

## 11. Verify vừa đủ để test không dễ vỡ khi refactor

Mockito đặc biệt hữu ích khi phụ thuộc là **ranh giới có ý nghĩa nghiệp vụ**: gửi email, phát event, yêu cầu thu tiền, gọi HTTP client hoặc tương tác với bộ lưu trữ. Những ranh giới này có thể khó quan sát chỉ bằng giá trị trả về.

Tuy vậy, test gắn chặt vào mọi lời gọi nội bộ sẽ trở nên mong manh. Hãy đối chiếu:

| Test phản ánh hợp đồng | Test dễ gắn vào chi tiết triển khai |
| --- | --- |
| `verify(sender).sendReceipt(expectedEmail, expectedId)` khi yêu cầu gửi biên nhận đúng một lần | Verify số lần gọi mọi helper xử lý chuỗi trước khi tạo email |
| `verify(paymentGateway).charge(expectedId, expectedAmount)` khi số lần thu tiền là rủi ro | Verify thứ tự gọi mọi phép tính trung gian |
| `verifyNoInteractions(sender)` khi bị từ chối thanh toán | `verifyNoMoreInteractions` với mọi phụ thuộc trong mọi test |
| `assertEquals(expectedTotal, actualTotal)` với tính toán thuần túy | Mock bộ cộng tiền rồi verify nó được gọi dù giá trị trả về không được assert |

Câu hỏi tự kiểm tra trước khi thêm verify:

> Nếu đổi thuật toán hoặc cách chia class nhưng vẫn thực hiện đúng hành vi mà người dùng quan tâm, phép verify này có còn nên pass không?

Nếu câu trả lời là **có**, nhưng test sẽ fail do thay đổi lời gọi helper, hãy cân nhắc thay verify đó bằng assertion đầu ra/trạng thái. Ngược lại, nếu thay đổi làm cổng thanh toán nhận sai số tiền hoặc biên nhận bị gửi hai lần, verify cần bắt lỗi đó.

**Đặt test tại ranh giới ổn định:** trong bài này, `ReceiptSender` là cổng giao tiếp do ứng dụng định nghĩa. Việc verify ở cổng này giúp phát hiện dịch vụ có yêu cầu gửi biên nhận hay không mà không phụ thuộc công cụ gửi email cụ thể bên trong adapter. Một integration test riêng sẽ chịu trách nhiệm kiểm tra adapter thật.

## 12. Không cần Spring context để kiểm chứng một lời gọi

Test đầu tiên tạo `CheckoutService` thật bằng constructor và dùng `@Mock` của Mockito; nó chạy như một unit test Java thuần. Nếu dự án có Spring Boot, cùng phương pháp vẫn áp dụng khi chỉ cần test logic của service.

Chỉ dùng test với `@SpringBootTest` khi thực sự cần kiểm chứng Spring wiring, configuration hoặc hành vi tích hợp trong `ApplicationContext`. Trong test Spring context, `@Mock` đơn thuần **không tự thay** bean đã được Spring inject vào service. Với Spring Framework 6.2+ và Spring Boot mới, có thể dùng `@MockitoBean` của Spring Test để thay bean trong context, nhưng đó là một bài toán khác với verify một lời gọi trong unit test cô lập.

Cách giữ test đầu tiên đơn giản:

1. Không dựng server hoặc database.
2. Không khởi động Spring container.
3. Tạo một service thật và hai Mockito mock.
4. Stub đúng phản hồi cần thiết cho nhánh kiểm thử.
5. Act một lần; assert kết quả và verify một tương tác quan trọng.

## 13. Bài tập tự luyện

**Bài tập A — lời gọi bị thiếu.** Xóa dòng `receiptSender.sendReceipt(...)` trong `CheckoutService` rồi chạy test `guiBienNhanMotLanKhiThanhToanThanhCong`. Test thất bại ở đâu? Vì sao `assertTrue(accepted)` một mình không phát hiện được lỗi?

**Bài tập B — lời gọi lặp.** Gọi `sendReceipt(...)` hai lần trong nhánh thành công. Dự đoán kết quả của `verify(receiptSender).sendReceipt(...)`. Thử viết lại thành `verify(receiptSender, times(1)).sendReceipt(...)` và so sánh: kết quả có thay đổi không?

**Bài tập C — sai tham số.** Hoán đổi `order.email()` và `order.id()` trong lời gọi gửi biên nhận. Giải thích vì sao Mockito cho test fail. Hãy thử viết verification dùng `eq(...)` với cả hai tham số.

**Bài tập D — nhánh từ chối.** Viết test với gateway trả `false`. Kiểm tra kết quả bằng `assertFalse` và cấm mọi lời gọi tới `ReceiptSender`. Giải thích tại sao `verifyNoInteractions` thường phù hợp hơn `never()` với một bộ tham số cụ thể trong tình huống này.

**Bài tập E — tránh test dễ vỡ.** Một người đề xuất thêm verify rằng service gọi một helper `normalizeEmail()` đúng một lần. Nếu yêu cầu nghiệp vụ chỉ là gửi biên nhận tới đúng email, bạn sẽ kiểm tra điều gì? Vì sao?

**Bài tập F — ArgumentCaptor.** Giữ nguyên test thành công nhưng thay phần verify literal bằng captor cho email, kết hợp `eq("ORD-001")` cho mã đơn. Assertion nào giúp chứng minh email được truyền đi đúng? Điều gì vẫn chưa thể kết luận về việc email đã gửi thành công qua mạng?

### Đáp án định hướng

| Bài | Kết quả hoặc điểm cần nắm |
| --- | --- |
| A | `verify` báo không có lời gọi; giá trị trả về có thể vẫn là `true` |
| B | Cả `verify(mock).method(...)` và `verify(mock, times(1)).method(...)` đều fail vì có hai lời gọi khớp |
| C | Đối số sai làm verify fail; khi dùng matcher phải dùng matcher cho tất cả tham số của lời gọi |
| D | `assertFalse` + `verifyNoInteractions(receiptSender)` phản ánh đúng yêu cầu không gửi biên nhận |
| E | Assert hành vi công khai hoặc verify dữ liệu tới `ReceiptSender`, không ràng buộc helper nội bộ |
| F | `emailCaptor.getValue()` phản ánh đối số đã chuyển qua mock; không chứng minh adapter gửi thư thật thành công |

## 14. Checklist cho một test verify có giá trị

- [ ] Tôi đã xác định được lời gọi nào là một phần của hợp đồng nghiệp vụ.
- [ ] Đối tượng đang kiểm thử là implementation thật; chỉ phụ thuộc cần cô lập mới dùng test double.
- [ ] Phản hồi của phụ thuộc được stub rõ nếu ảnh hưởng đến nhánh cần kiểm thử.
- [ ] Bước **Act** đã chạy trước khi gọi `verify`.
- [ ] Tôi đang verify đúng instance mock đã được truyền vào dịch vụ.
- [ ] Tên phương thức, thứ tự tham số và giá trị mong đợi là chính xác.
- [ ] Số lần mặc định một lần là điều tôi thực sự muốn kiểm chứng.
- [ ] Với nhánh bị cấm, tôi đã chọn đúng giữa `never()` và `verifyNoInteractions(...)`.
- [ ] Nếu dùng matcher, tất cả tham số trong lời gọi đều được mô tả hợp lệ bằng matcher.
- [ ] Test có assertion kết quả/trạng thái khi chúng là phần cần chứng minh.
- [ ] Test sẽ không fail chỉ vì một helper nội bộ được refactor hợp lệ.
- [ ] Tôi hiểu verify chứng minh **lệnh gửi qua mock**, không chứng minh tác dụng ngoài hệ thống đã hoàn tất.

### Tài liệu tham khảo

- [Mockito documentation — verification, stubbing và argument matcher](https://site.mockito.org/)
- [Mockito API — `verify`, `times`, `never` và `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit User Guide — viết và chạy Jupiter tests](https://docs.junit.org/current/user-guide/)
- [Mockito JUnit Jupiter — `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)

---

**Ghi nhớ:** `verify(mock).method(expectedArguments)` là cách diễn đạt ngắn gọn rằng **một lời gọi quan trọng phải xảy ra đúng một lần với đúng đối số**. Hãy sử dụng nó sau bước Act, phối hợp với assertion khi cần và chỉ xác minh các tương tác thuộc hợp đồng. Khi test tập trung vào hành vi quan sát được thay vì chi tiết triển khai, Mockito giúp bắt lỗi thực tế mà vẫn giữ test bền vững qua refactor.
