# `NeverWantedButInvoked` và `NoInteractionsWanted`

> **Chẩn đoán lỗi — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito cho phép một unit test Java kiểm tra cả **điều phải xảy ra** lẫn **điều tuyệt đối không được xảy ra**. Khi các lời gọi bị cấm vẫn xuất hiện, Mockito có thể báo hai loại lỗi dễ nhầm: `NeverWantedButInvoked` và `NoInteractionsWanted`. Cả hai liên quan đến tương tác không mong đợi, nhưng **phạm vi kiểm tra khác nhau**. Bài học này hướng dẫn đọc đúng thông điệp, tìm invocation thật, phân biệt `verify(mock, never())` với `verifyNoInteractions(mock)` và `verifyNoMoreInteractions(mock)`, sau đó sửa nguyên nhân ở **SUT, test fixture, matcher hoặc thời điểm verification**. Mục tiêu cuối cùng là test có ý nghĩa nghiệp vụ, **không phải làm Mockito ngừng báo lỗi bằng cách nới kiểm tra bừa bãi**.

## 1. Mục tiêu sau bài học

Sau khi học, bạn có thể:

1. Giải thích tình huống thường gây `NeverWantedButInvoked`: một phương thức được kiểm tra bằng `never()` nhưng đã có invocation khớp.
2. Giải thích hai tình huống thường gây `NoInteractionsWanted`: `verifyNoInteractions(...)` gặp tương tác đã có, hoặc `verifyNoMoreInteractions(...)` gặp tương tác chưa được xác minh.
3. Chọn đúng API để nói “cấm method này”, “cấm mọi method trên mock này” hoặc “không còn lời gọi nào chưa được giải thích”.
4. Phân tích thông báo lỗi để xác định **mock, phương thức, đối số và vị trí thực sự được gọi**.
5. Tránh false positive khi matcher quá hẹp, đặc biệt với `any(Class)`, `null`, `eq(...)` và DTO có equality chưa phù hợp.
6. Không nhầm tương tác được stub với tương tác đã `verify` trong mọi cấu hình strictness.
7. Chẩn đoán các nguồn tương tác đến từ `@BeforeEach`, spy, setup fixture, tác vụ async hoặc mock khác với mock được inject.
8. Giữ assertion kết quả của **SUT thật** và chỉ đặt verification âm tính ở những ranh giới nghiệp vụ quan trọng.

Các đoạn code chính dùng **Java 17+, JUnit Jupiter 5 và Mockito với MockitoExtension**. Phần trình diễn hai exception sẽ **bắt chúng bằng `assertThrows`** để bài học có thể chạy xanh; trong test nghiệp vụ thông thường, bạn không cần cố ý tạo exception để chứng minh Mockito hoạt động.

## 2. Vì sao kiểm tra “không có tương tác” lại quan trọng?

Giả sử một đơn hàng có dữ liệu sai. Kỳ vọng nghiệp vụ là:

```text
Validate request
    |
    +-- Sai --> trả lỗi; KHÔNG giữ hàng,
    |           KHÔNG thu tiền, KHÔNG gửi email
    |
    +-- Hợp lệ --> tra giá --> thu tiền --> gửi sự kiện
```

Nếu test chỉ có:

```java
assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalidRequest));
```

thì nó biết SUT ném lỗi, nhưng **chưa chứng minh** rằng SUT không thu tiền trước khi ném lỗi.

Có thể bổ sung:

```java
verifyNoInteractions(catalog, payment, events);
```

với điều kiện các mock này được inject vào **chính SUT vừa chạy**. Một lời gọi qua các cổng có side effect sai nhánh có thể gây thiệt hại thật ở production dù kết quả HTTP cuối cùng vẫn là lỗi validation.

Tuy nhiên, nếu một test thành công đã chủ động gọi `payment.charge(...)` rồi lại viết `verifyNoInteractions(payment)`, đó là **mâu thuẫn trong test**. Trước khi sửa code, cần hiểu **mỗi assertion âm tính cấm điều gì**.

## 3. Bản đồ ba API và hai exception

| API Mockito | Phát biểu của test | Khi nào có thể báo lỗi |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | **Không được có invocation khớp method + matcher này.** | `NeverWantedButInvoked` nếu đã có invocation khớp. |
| `verifyNoInteractions(mock)` | **Từ đầu lịch sử theo dõi, mock không được nhận bất kỳ invocation nào.** | `NoInteractionsWanted` nếu có ít nhất một lời gọi được ghi nhận. |
| `verifyNoMoreInteractions(mock)` | **Sau những verification đã được ghi nhận, mock không còn invocation chưa được xác minh.** | `NoInteractionsWanted` nếu còn tương tác chưa được verify. |

Lưu ý:

- `never()` là một **`VerificationMode` của `verify(...)`**, không phải lời gọi trực tiếp tới method của mock.
- `verifyNoInteractions(...)` kiểm tra toàn bộ mock theo ý nghĩa **zero interaction**, không chỉ một method.
- `verifyNoMoreInteractions(...)` kiểm tra những invocation **chưa được xác minh**, nên khác với yêu cầu “mock chưa từng được gọi”.
- Nếu verification thất bại vì **đối số khác với kỳ vọng của một verification dương tính**, Mockito có thể báo loại lỗi khác như `ArgumentsAreDifferent` hoặc `WantedButNotInvoked`. Không nên chẩn đoán mọi lỗi verification là một trong hai lỗi của bài.

### Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A[Test muốn kiểm tra điều bị cấm] --> B{Cấm phạm vi nào?}
    B -->|Một method / một kiểu đối số| C[verify(mock, never).method(args)]
    B -->|Mọi method của mock| D[verifyNoInteractions(mock)]
    B -->|Mọi lời gọi chưa verify sau các verify hợp lệ| E[verifyNoMoreInteractions(mock)]
    C --> F{Có invocation khớp?}
    F -->|Có| G[NeverWantedButInvoked]
    F -->|Không| H[PASS]
    D --> I{Mock có invocation?}
    I -->|Có| J[NoInteractionsWanted]
    I -->|Không| H
    E --> K{Còn invocation chưa verify?}
    K -->|Có| J
    K -->|Không| H
```

Đây là mô hình khái niệm; chi tiết về những invocation stubbed được đánh dấu verified có thể phụ thuộc chính sách strict stubbing và cách khởi tạo Mockito. Không dùng sơ đồ thay cho việc đọc **stack trace thật**.

## 4. `NeverWantedButInvoked`: đã gọi một method bị cấm

Một tình huống đơn giản:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// Test sau đây THẤT BẠI có chủ đích:
verify(payment, never())
        .charge(any(ChargeRequest.class));
```

Mockito đã ghi nhận `charge(...)` trên `payment`. Verification nói rằng **không được có lời gọi charge**, nên nó thất bại với `NeverWantedButInvoked`.

Trong source code của Mockito, exception này thuộc nhóm **verification failures**, không phải dấu hiệu nhất thiết có lỗi production. Tình huống có thể đến từ:

1. **SUT sai**: dữ liệu không hợp lệ nhưng vẫn charge trước khi trả lỗi.
2. **Kỳ vọng test sai**: test thành công đã charge mà vẫn viết `never()`.
3. **Matcher quá rộng**: test định cấm một payment cụ thể nhưng viết `any()` cấm tất cả payment.
4. **Setup có side effect**: `@BeforeEach` hoặc fixture đã kích hoạt dependency trước Act.
5. **Tác vụ nền chạy ngoài dự kiến**: invocation xuất hiện sau khi test submit công việc.
6. **Spy thực thi method thật** ở giai đoạn setup và để lại invocation history.

### Đọc ý nghĩa của stack trace

Thông điệp cụ thể thay đổi theo phiên bản Mockito, nhưng thường có hai nhóm vị trí:

- **“Never wanted here”** hoặc vị trí trong test: dòng `verify(mock, never())...` thể hiện **kỳ vọng bị vi phạm**.
- **“But invoked here”** hoặc vị trí trong SUT: dòng code thực sự gọi phương thức bị cấm.

Điều cần điều tra thường nằm ở **vị trí invocation thực tế**: nó nằm trong `checkout(...)`, trong constructor, trong một callback, hay là code test tự gọi mock?

Đừng chỉ nhìn dòng `verify` rồi kết luận Mockito “lỗi”. Nó đang chỉ ra mâu thuẫn giữa **hành vi đã xảy ra** và **điều test tuyên bố không được xảy ra**.

## 5. `never()` chỉ kiểm tra invocation **khớp matcher**

Giả sử payment đã nhận một yêu cầu:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));
```

Verification sau **có thể PASS**:

```java
verify(payment, never()).charge(
        new ChargeRequest(
                "ORD-OTHER", new BigDecimal("250.00")));
```

Lý do: test chỉ cấm **ChargeRequest của `ORD-OTHER`**; invocation thực tế dành cho `ORD-31` **không khớp**.

**Vì thế `never()` không tự chứng minh mock chưa được gọi.**

Nếu yêu cầu là “không được gọi `charge` với bất kỳ request nào”:

```java
verify(payment, never()).charge(any());
```

Nếu yêu cầu mạnh hơn là “payment port không được có **bất kỳ tương tác nào**”:

```java
verifyNoInteractions(payment);
```

Chọn API dựa theo **ý nghĩa nghiệp vụ**, không phải vì API nào có tên nghe nghiêm khắc hơn.

### `any(Class)` và giá trị `null`

Một bẫy dễ bỏ lọt:

```java
verify(payment, never())
        .charge(any(ChargeRequest.class));
```

Trong Mockito hiện đại, `any(ChargeRequest.class)` khớp đối số **khác `null`** thuộc kiểu phù hợp. Nếu SUT vô tình gọi `payment.charge(null)`, verification này **không bắt được lời gọi đó**.

Nếu mục tiêu là cấm mọi invocation của `charge`, kể cả `null`:

```java
verify(payment, never()).charge(any());
```

hoặc dùng một matcher cho phép cả `null` khi muốn nói rõ kiểu:

```java
verify(payment, never())
        .charge(nullable(ChargeRequest.class));
```

`nullable(...)` và `any()` ở đây phục vụ minh họa cách mở rộng matcher. Nếu bạn muốn cấm **mọi method** trên payment mock, `verifyNoInteractions(payment)` là câu lệnh ít mơ hồ hơn.

## 6. `NoInteractionsWanted` khi dùng `verifyNoInteractions(...)`

Ví dụ:

```java
PaymentPort payment = mock(PaymentPort.class);

payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// THẤT BẠI: mock đã có ít nhất một invocation.
verifyNoInteractions(payment);
```

`verifyNoInteractions` phát biểu rằng từ khi mock được tạo/được reset history cho đến lúc kiểm tra, **không được có lời gọi nào được Mockito ghi nhận**.

Khác với `never()`, nó không hỏi method hay đối số cụ thể. Nó còn phát hiện các tương tác khác:

```java
payment.lookupStatus("PAY-31");

// Bị cấm vì lookupStatus cũng là interaction.
verifyNoInteractions(payment);
```

Ví dụ `lookupStatus(...)` là method giả định của một API payment giàu tính năng; trong ví dụ Java hoàn chỉnh ở mục 10, `PaymentPort` chỉ có method `charge(...)`.

### Verification trước đó có “xóa” interaction không?

Không. Một lần `verify(...)` **đánh dấu** invocation đã được xác minh, nhưng **không xóa** nó khỏi lịch sử tương tác của mock.

```java
PaymentPort payment = mock(PaymentPort.class);
ChargeRequest request = new ChargeRequest(
        "ORD-31", new BigDecimal("250.00"));

payment.charge(request);

verify(payment).charge(request);

// VẪN THẤT BẠI:
// đã verify không có nghĩa mock chưa từng nhận invocation.
verifyNoInteractions(payment);
```

Nếu muốn biết **còn lời gọi nào chưa được xác minh không**, đó là nhiệm vụ của `verifyNoMoreInteractions(payment)`, không phải `verifyNoInteractions(payment)`.

### Khi nào nên dùng `verifyNoInteractions`?

- Dữ liệu đầu vào bị từ chối **trước mọi I/O**.
- Một feature flag tắt và SUT **không được sử dụng gateway**.
- Cache hit phải tránh hoàn toàn một cổng mạng cụ thể, nếu đó là hợp đồng.
- Sau khi payment bị từ chối, **notification port** không được gọi.
- Một command không đủ quyền và **không được tạo hiệu ứng ngoài**.

Đừng dùng trên những mock đóng vai trò **đọc dữ liệu hợp lệ** nếu việc đọc đó vẫn cần xảy ra trước khi xử lý lỗi. Ví dụ, nhánh giá không hợp lệ có thể đã gọi `catalog.unitPrice(...)` nhưng không được gọi payment hoặc publisher; `verifyNoInteractions(catalog)` lúc đó là sai.

## 7. `NoInteractionsWanted` khi dùng `verifyNoMoreInteractions(...)`

Đây là trường hợp thứ hai của cùng exception.

```java
CatalogPort catalog = mock(CatalogPort.class);
PaymentPort payment = mock(PaymentPort.class);

catalog.unitPrice("BOOK");
payment.charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

// Đã giải thích invocation catalog:
verify(catalog).unitPrice("BOOK");

// VẪN còn invocation payment chưa được verify:
verifyNoMoreInteractions(catalog, payment);
```

`verifyNoMoreInteractions(...)` không có nghĩa “chưa có lời gọi nào xảy ra”; nó có nghĩa **không còn tương tác chưa được tính đến** sau các verification phù hợp.

Một mẫu **hợp lệ về mặt Mockito**:

```java
verify(catalog).unitPrice("BOOK");
verify(payment).charge(new ChargeRequest(
        "ORD-31", new BigDecimal("250.00")));

verifyNoMoreInteractions(catalog, payment);
```

Nhưng đây chỉ nên là **hợp đồng test** nếu mọi invocation khác thực sự bị cấm. Nếu SUT thêm một lời gọi audit hợp lệ vào cùng mock, `verifyNoMoreInteractions` có thể làm test hỏng dù hành vi nghiệp vụ vẫn đúng.

### Khi nào nó hữu ích?

Ví dụ một gateway thanh toán phải chỉ được gọi để **charge đúng một request**, không được gọi `cancel` hoặc `refund` ngoài ý muốn. Nếu API chứa nhiều method, `verifyNoMoreInteractions(payment)` sau `verify(payment).charge(...)` có thể là ràng buộc an toàn hợp lý.

Với catalog chỉ đọc hoặc logger có thể bổ sung telemetry, khóa toàn bộ interaction có thể làm test rất giòn. Thường nên **verify method có ý nghĩa** thay vì cấm mọi tương tác còn lại.

## 8. So sánh trực tiếp ba câu lệnh

Giả sử mock `gateway` đã nhận đúng một lời gọi `charge(orderA)` và chưa nhận method khác:

| Câu lệnh | Kết quả | Vì sao |
| --- | --- | --- |
| `verify(gateway, never()).charge(orderA)` | Thất bại → `NeverWantedButInvoked`. | Lời gọi bị cấm khớp đúng request đã xảy ra. |
| `verify(gateway, never()).charge(orderB)` | Thành công. | Không có invocation charge khớp `orderB`. |
| `verify(gateway, never()).refund(any())` | Thành công nếu có method refund và chưa gọi. | Chỉ cấm refund, không cấm charge. |
| `verifyNoInteractions(gateway)` | Thất bại → `NoInteractionsWanted`. | Gateway đã có interaction charge. |
| `verifyNoMoreInteractions(gateway)` | Thất bại → `NoInteractionsWanted` nếu charge chưa được verify. | Interaction charge vẫn chưa được xác minh. |
| `verify(gateway).charge(orderA); verifyNoMoreInteractions(gateway)` | Thành công nếu không còn invocation chưa verify. | Charge đã được giải thích và không có lời gọi thừa. |
| `verify(gateway).charge(orderA); verifyNoInteractions(gateway)` | Thất bại → `NoInteractionsWanted`. | Verification không xóa lịch sử. |

**Đây là ba hợp đồng khác nhau.** Lỗi không thể sửa đúng nếu chưa xác định hợp đồng test đang muốn bảo vệ.

## 9. Điều gì được tính là interaction trong Mockito?

Mockito theo dõi các lời gọi **trên mock/spy** mà framework quản lý. Trong một test, interaction có thể đến từ:

1. SUT gọi dependency sau khi được inject.
2. Một method khác của mock được gọi trong `@BeforeEach`.
3. Helper test gọi mock trong lúc chuẩn bị fixture.
4. Một event listener hoặc callback sử dụng mock.
5. Một spy gọi method thật hoặc một method được Mockito theo dõi.
6. Worker async gọi dependency muộn hơn thời điểm test nghĩ rằng công việc đã hoàn tất.

### Việc khai báo stubbing có tính là business interaction không?

Cần phân biệt:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

là **cú pháp stubbing của Mockito**. Nó chứa một lời gọi mock trong quá trình định nghĩa stub, nhưng Mockito xử lý invocation dùng để setup theo ngữ nghĩa stubbing; trong test mock thông thường, nó không được xem như business call phải `verify` một lần chỉ vì đã viết `when(...)`.

Ngược lại:

```java
catalog.unitPrice("BOOK");
```

sau khi setup, khi được SUT hoặc test gọi thực sự, là interaction được ghi nhận để verification.

Với **spy**, `when(spy.method())` có thể chạy **method thật** ngay trong Arrange và tạo side effect, thậm chí invocation trên collaborator khác. Dùng `doReturn(...).when(spy).method(...)` khi muốn tránh thực thi method thật trong lúc thiết lập stub.

### `verify(...)` có phải một interaction mới không?

Lệnh Mockito `verify(mock)...` là thao tác **kiểm tra lịch sử invocation**, không phải một business call tương đương SUT gọi dependency. Nó có thể đánh dấu invocation là verified phục vụ `verifyNoMoreInteractions`.

### `verifyNoInteractions(...)` và invocation trong `@BeforeEach`

Nếu setup tự gọi mock:

```java
@BeforeEach
void setup() {
    payment = mock(PaymentPort.class);

    // Đây là invocation, không phải chỉ là setup stub!
    payment.charge(new ChargeRequest(
            "ORD-SETUP", BigDecimal.ONE));
}
```

thì trong test:

```java
verifyNoInteractions(payment);
```

sẽ thất bại dù **phần Act của test chưa hề gọi payment**. Tình huống đó không nên được giải quyết bằng `clearInvocations(payment)` ngay lập tức. Trước hết, hãy sửa fixture để **không gọi dependency thật/mock như một hành động nghiệp vụ ngoài ý muốn**.

## 10. Ví dụ hoàn chỉnh: Java 17 + JUnit 5 + Mockito

Ví dụ dưới đây gồm **một lớp test tự chứa** với SUT `CheckoutService` thật. Nó minh họa cả test nghiệp vụ xanh lẫn những test **bắt exception chẩn đoán một cách có chủ đích** để người học so sánh chúng.

### Hợp đồng nghiệp vụ của `CheckoutService`

- Input thiếu order ID, SKU hoặc quantity hợp lệ phải bị từ chối **trước khi gọi catalog, payment và events**.
- Catalog trả giá hợp lệ; SUT nhân giá với quantity và làm tròn thành hai chữ số.
- Payment chỉ được gọi sau khi có tổng tiền hợp lệ.
- Payment từ chối chắc chắn → SUT truyền exception; **không phát sự kiện thành công**.
- Payment trả reference không hợp lệ → SUT ném lỗi; **không phát sự kiện thành công**.
- Payment thành công → publish đúng `OrderPaid` và trả receipt có cùng dữ liệu.
- Khi minh họa diagnostic failure, test **cố tình viết một verification trái với hành vi đã xảy ra**, rồi dùng `assertThrows` bắt chính exception của Mockito.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.mockito.exceptions.verification.NeverWantedButInvoked;
import org.mockito.exceptions.verification.NoInteractionsWanted;

@ExtendWith(MockitoExtension.class)
class CheckoutVerificationDiagnosticsTest {

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record OrderPaid(
            String orderId,
            String paymentId,
            BigDecimal amount) { }

    record CheckoutReceipt(
            String orderId,
            String paymentId,
            BigDecimal amount) { }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface EventPort {
        void publish(OrderPaid event);
    }

    static final class PaymentDeclinedException
            extends RuntimeException {

        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final PaymentPort payment;
        private final EventPort events;

        CheckoutService(
                CatalogPort catalog,
                PaymentPort payment,
                EventPort events) {
            this.catalog = catalog;
            this.payment = payment;
            this.events = events;
        }

        CheckoutReceipt checkout(CheckoutRequest request) {
            // Validate trước mọi tương tác với cổng ngoài.
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null
                    || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid price");
            }

            BigDecimal total = unitPrice
                    .multiply(
                            BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest command = new ChargeRequest(
                    request.orderId(), total);

            String paymentId = payment.charge(command);

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment id");
            }

            events.publish(new OrderPaid(
                    request.orderId(),
                    paymentId,
                    total));

            return new CheckoutReceipt(
                    request.orderId(),
                    paymentId,
                    total);
        }
    }

    @Mock CatalogPort catalog;
    @Mock PaymentPort payment;
    @Mock EventPort events;

    private CheckoutService sut;

    @BeforeEach
    void setup() {
        // SUT thật được inject đúng ba mock.
        sut = new CheckoutService(catalog, payment, events);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-31", "BOOK", 2);
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-31", new BigDecimal("250.00"));
    }

    private void stubSuccessfulCheckout() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenReturn("PAY-31");
    }

    @Test
    void input_sai_khong_co_bat_ky_tuong_tac_nao() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-31", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", failure.getMessage());

        // Không cổng nào được sử dụng ở nhánh validation.
        verifyNoInteractions(catalog, payment, events);
    }

    @Test
    void checkout_thanh_cong_khong_con_tuong_tac_thua() {
        stubSuccessfulCheckout();

        CheckoutReceipt receipt = sut.checkout(validRequest());

        // Assertion giá trị nghiệp vụ trước interaction verification.
        assertAll("checkout receipt",
                () -> assertEquals(
                        "ORD-31", receipt.orderId()),
                () -> assertEquals(
                        "PAY-31", receipt.paymentId()),
                () -> assertEquals(
                        new BigDecimal("250.00"),
                        receipt.amount())
        );

        verify(catalog).unitPrice("BOOK");
        verify(payment).charge(expectedCharge());
        verify(events).publish(
                new OrderPaid(
                        "ORD-31", "PAY-31",
                        new BigDecimal("250.00")));

        // Có thể PASS vì những invocation đã được verify.
        // Chỉ nên dùng khi cấm mọi tương tác khác là hợp đồng.
        verifyNoMoreInteractions(catalog, payment, events);
    }

    @Test
    void payment_bi_tu_choi_khong_publish_event() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("declined");

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenThrow(declined);

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);

        // Đã có charge attempt nên KHÔNG được viết:
        // verifyNoInteractions(payment).
        verify(payment).charge(expectedCharge());

        // Cấm publish event (method) ở nhánh lỗi.
        verify(events, never()).publish(any());

        // Trong ví dụ EventPort chỉ có publish, và không
        // có một event nào khác phải xuất hiện.
        verifyNoInteractions(events);
    }

    @Test
    void gia_khong_hop_le_khong_goi_payment_hoac_event() {
        when(catalog.unitPrice("BOOK")).thenReturn(null);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals("invalid price", failure.getMessage());

        // Catalog ĐÃ được gọi để lấy giá.
        verify(catalog).unitPrice("BOOK");

        // Payment và events mới phải hoàn toàn không được gọi.
        verifyNoInteractions(payment, events);
    }

    @Test
    void minh_hoa_NeverWantedButInvoked_co_chu_dich() {
        stubSuccessfulCheckout();

        CheckoutReceipt receipt = sut.checkout(validRequest());
        assertEquals("PAY-31", receipt.paymentId());

        // Chỉ nhằm HỌC loại lỗi: đây là kỳ vọng CỐ Ý SAI,
        // vì đường thành công thực sự đã charge.
        NeverWantedButInvoked diagnostic = assertThrows(
                NeverWantedButInvoked.class,
                () -> verify(payment, never()).charge(any()));

        assertNotNull(diagnostic.getMessage());

        // Trong test nghiệp vụ thật: KHÔNG bắt Mockito
        // exception chỉ để giữ một verification sai.
    }

    @Test
    void minh_hoa_NoInteractionsWanted_khi_yeu_cau_zero() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // Cố ý sai: payment rõ ràng đã nhận charge.
        NoInteractionsWanted diagnostic = assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoInteractions(payment));

        assertNotNull(diagnostic.getMessage());
    }

    @Test
    void minh_hoa_NoInteractionsWanted_khi_con_call_chua_verify() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // Mới verify catalog; payment và event còn.
        verify(catalog).unitPrice("BOOK");

        NoInteractionsWanted diagnostic = assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoMoreInteractions(
                        catalog, payment, events));

        assertNotNull(diagnostic.getMessage());

        // Test có chủ đích chưa verify event. Trong thực tế,
        // cần bổ sung verify có ý nghĩa hoặc bỏ ràng buộc
        // "không còn interaction" nếu không thuộc hợp đồng.
    }

    @Test
    void matcher_never_qua_hep_co_the_bo_sot_charge() {
        stubSuccessfulCheckout();
        sut.checkout(validRequest());

        // PASS vì chưa hề charge cho ORD-OTHER.
        verify(payment, never()).charge(
                new ChargeRequest(
                        "ORD-OTHER",
                        new BigDecimal("250.00")));

        // Nhưng payment đã được gọi! Chứng minh bằng cách
        // bắt đúng lỗi của kiểm tra zero-interactions.
        assertThrows(
                NoInteractionsWanted.class,
                () -> verifyNoInteractions(payment));
    }

    @Test
    void thieu_payment_id_khong_phat_event() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(expectedCharge()))
                .thenReturn("");

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "missing payment id", failure.getMessage());

        verify(payment).charge(expectedCharge());
        verifyNoInteractions(events);
    }
}
```

### Vì sao file test trên có thể chạy xanh?

- Các test nghiệp vụ thật kiểm tra **đầu ra của SUT** và những interaction phù hợp.
- Ba test minh họa diagnostic được đặt tên `minh_hoa_...` và **dùng `assertThrows(...)` để bắt có chủ đích exception của Mockito**. Chúng phục vụ học cơ chế, không phải mẫu kiểm thử production cần nhân rộng.
- Test `matcher_never_qua_hep_co_the_bo_sot_charge` chứng minh một verification `never` theo đối số **có thể pass dù mock có interaction khác**.
- `@BeforeEach` chỉ tạo SUT thật; không tự gọi method mock. Vì thế `verifyNoInteractions(...)` ở test validation có ý nghĩa sạch.
- Mỗi test chỉ stub những dữ liệu nó sử dụng, tránh lỗi strict stubbing không cần thiết.
- Các cổng khác nhau giúp thấy phạm vi âm tính: **catalog có thể đã được gọi**, nhưng **payment và events phải chưa được gọi** trong nhánh giá lỗi.

### Không đánh đồng các bài test diagnostic với test nghiệp vụ

Trong một test sản phẩm bình thường, nếu:

```java
verify(payment, never()).charge(any());
```

ném `NeverWantedButInvoked`, **hãy sửa expectation hoặc SUT**. Đừng thêm:

```java
assertThrows(
        NeverWantedButInvoked.class,
        () -> verify(payment, never()).charge(any()));
```

chỉ để biến một test đỏ thành xanh. `assertThrows` với exception của Mockito được dùng ở ví dụ trên **để minh họa thư viện**, không phải để xác nhận nghiệp vụ.

## 11. Đọc lỗi theo ba câu hỏi

Khi gặp `NeverWantedButInvoked` hoặc `NoInteractionsWanted`, hãy xác định:

**Câu hỏi A: Test cấm điều gì?**

- `never()`: một invocation có điều kiện method + đối số.
- `verifyNoInteractions`: mọi tương tác với mock.
- `verifyNoMoreInteractions`: mọi interaction còn chưa được xác minh.

**Câu hỏi B: Invocation đã xảy ra ở đâu?**

- Trong method nghiệp vụ thật?
- Trong `@BeforeEach`, factory hoặc callback khi dựng fixture?
- Trong một spy real method?
- Trong thread khác hoặc event listener?
- Trên một mock khác với mock bạn tưởng SUT đang dùng?

**Câu hỏi C: Invocation đó có hợp lệ theo hợp đồng không?**

- **Không hợp lệ**: sửa SUT, giữ verification âm tính.
- **Hợp lệ**: sửa test để không cấm điều đúng.
- **Không thuộc hợp đồng**: cân nhắc bỏ verification quá chặt.
- **Xuất hiện do fixture**: sửa fixture hoặc cách cô lập test.
- **Đến muộn do async**: đồng bộ thời điểm kiểm tra, không đoán bằng `sleep`.

### Ví dụ diễn giải hai dòng cùng tồn tại

```text
Wanted: payment.charge(...) should never have happened
Actual: CheckoutService.checkout(...) called payment.charge(...)
```

Nếu test đang kiểm tra validation sai, đây có thể là bug trong thứ tự validate/charge của SUT.

Nhưng nếu test đang kiểm tra checkout **thành công**, charge là hành vi bắt buộc, nên kỳ vọng `never()` mới là bug.

## 12. Kỹ thuật chẩn đoán với `mockingDetails(...)`

Mockito cung cấp API đọc thông tin mock:

```java
import static org.mockito.Mockito.mockingDetails;

String report = mockingDetails(payment).printInvocations();
System.out.println(report);
```

Báo cáo chẩn đoán có thể giúp bạn nhìn:

- Những method đã được gọi.
- Các đối số được truyền.
- Vị trí invocation trong mã test/SUT.
- Mối liên hệ giữa invocation và stubbing/verification trong những tình huống Mockito có thông tin.

Có thể đọc cấu trúc:

```java
var details = mockingDetails(payment);

boolean isMockitoMock = details.isMock();
boolean isSpy = details.isSpy();
int invocationCount = details.getInvocations().size();
int stubbingCount = details.getStubbings().size();
```

Đoạn này dùng `var` (Java 10+) và API Mockito thích hợp. **Không nên chuyển một bộ đếm invocation metadata thành assertion chính** nếu `verify(...)` diễn đạt hợp đồng rõ hơn.

Ví dụ:

```java
verify(payment, times(1))
        .charge(expectedCharge());
```

trực tiếp hơn việc assert số phần tử trong `getInvocations()`, bởi `getInvocations()` có thể gồm nhiều method khác và thông tin thấp hơn mức hợp đồng.

### Dùng report để phân biệt “lời gọi thừa” với “matcher sai”

Giả sử report cho thấy:

```text
payment.charge(ChargeRequest[orderId=ORD-31, amount=250.00])
```

nhưng test viết:

```java
verify(payment, never()).charge(
        new ChargeRequest(
                "ORD-OTHER", new BigDecimal("250.00")));
```

Verification không lỗi, nhưng yêu cầu “không charge bất kỳ đơn nào” vẫn bị vi phạm. Report giúp thấy **matcher test quá hẹp**, không phải Mockito mất invocation.

### Cẩn thận khi in invocation có dữ liệu nhạy cảm

Không dùng payment token, mật khẩu, thông tin khách hàng thật trong fixture. `printInvocations()` và thông điệp verification có thể ghi `toString()` của request, từ đó vô tình xuất dữ liệu nhạy cảm vào CI logs. Trong bài học, ID như `ORD-31` hay `PAY-31` chỉ là dữ liệu giả.

## 13. `WantedButNotInvoked` khác hai lỗi của bài

Đôi khi người học thấy một thông báo có chữ “wanted” rồi kết luận đây là `NeverWantedButInvoked`.

Ba kịch bản khác nhau:

```java
// Đòi có ít nhất một charge nhưng chưa có:
// thường thuộc nhóm WantedButNotInvoked.
verify(payment).charge(expectedCharge());
```

```java
// Cấm charge nhưng có:
// NeverWantedButInvoked.
verify(payment, never()).charge(any());
```

```java
// Cấm mọi interaction hoặc interaction chưa verify:
// NoInteractionsWanted.
verifyNoInteractions(payment);
verifyNoMoreInteractions(payment);
```

| Diagnostic | Ý nghĩa ngắn |
| --- | --- |
| `WantedButNotInvoked` | Một verification dương tính đòi invocation nhưng không tìm thấy invocation phù hợp. |
| `NeverWantedButInvoked` | Một verification `never()` cấm invocation nhưng đã tìm thấy invocation phù hợp. |
| `NoInteractionsWanted` | Một phép kiểm tra zero/no-more interactions phát hiện tương tác không được phép theo phạm vi của nó. |
| `TooManyActualInvocations` | Verification cardinality dương tính thấy số lời gọi vượt giới hạn. |
| `ArgumentsAreDifferent` | Có invocation liên quan, nhưng đối số không đúng kỳ vọng theo tình huống Mockito báo cáo. |
| `UnnecessaryStubbingException` | Có stubbing không được sử dụng trong phiên strict stubbing. |
| `PotentialStubbingProblem` | Mockito strict stubbing nhận diện khả năng mismatch tham số với stub. |

**Không sửa nhầm lỗi.** Nếu có `WantedButNotInvoked`, vấn đề có thể là lời gọi chưa xảy ra hoặc matcher sai; dùng `verifyNoInteractions` không phải phương án thay thế.

## 14. `verifyNoMoreInteractions` không đồng nghĩa “mọi interaction đều cần verify”

Một anti-pattern:

```java
CheckoutReceipt result = sut.checkout(validRequest());

assertEquals(
        new BigDecimal("250.00"), result.amount());

verify(catalog).unitPrice("BOOK");
verify(payment).charge(expectedCharge());
verify(events).publish(any(OrderPaid.class));

verifyNoMoreInteractions(catalog, payment, events);
```

Đoạn này có thể hợp lý nếu test đang bảo vệ **chính xác ba thao tác và tuyệt đối không thêm thao tác nào khác**. Nhưng cũng có thể làm test giòn nếu:

- Catalog sau này đọc một lần nữa để kiểm tra cache, mà tổng tiền không đổi.
- Event port bổ sung một event audit được sản phẩm cho phép.
- Cách triển khai dùng batch lookup thay vì một call.
- Các helper được refactor thành method phụ trên cùng cổng.

**Đặt câu hỏi trước khi thêm `verifyNoMoreInteractions`:** mọi invocation ngoài những dòng `verify` có thực sự là vi phạm nghiệp vụ hoặc an toàn?

Nếu câu trả lời là không, chỉ cần:

```java
verify(payment).charge(expectedCharge());

verify(events).publish(new OrderPaid(
        "ORD-31", "PAY-31",
        new BigDecimal("250.00")));
```

và assertion trên `CheckoutReceipt` có thể đủ. Không nhất thiết khóa toàn bộ lịch sử catalog.

### Ngoại lệ có lý do: cổng có hiệu ứng nhạy cảm

Với một interface điều khiển quyền truy cập hoặc chuyển tiền, hợp đồng có thể yêu cầu **chỉ đúng một command**. Khi đó `verifyNoMoreInteractions` trên **chính cổng nhạy cảm** giúp bảo vệ không có charge/refund/cancel thừa.

Ngược lại, `verifyNoMoreInteractions(logger)` thường không có giá trị vì đổi logging khi refactor không nhất thiết làm sai nghiệp vụ.

## 15. `Strictness.STRICT_STUBS` và tương tác đã được stub

MockitoExtension thường dùng chế độ kiểm soát strict stubbing. Ở các cấu hình `Strictness.STRICT_STUBS` tương thích, Mockito có thể **coi invocation khớp stubbing là đã được xác minh cho mục đích `verifyNoMoreInteractions(...)`**.

Ví dụ:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

sut.checkout(validRequest());

// Trong một phiên STRICT_STUBS, invocation stubbed
// có thể được đánh dấu verified tự động phục vụ
// verifyNoMoreInteractions(...).
```

Vì vậy, không thể suy đơn giản rằng “đã có một lời gọi catalog nhưng chưa viết `verify(catalog)...` thì **chắc chắn** sẽ gây `NoInteractionsWanted`” trong mọi phiên Mockito. Kết quả còn phụ thuộc **strictness và việc invocation đó có khớp stub hay không**.

Trong test ví dụ hoàn chỉnh, trường hợp `NoInteractionsWanted` từ `verifyNoMoreInteractions(...)` được minh họa qua **lời gọi `events.publish(...)` không được stub cũng chưa được verify**, nên không phụ thuộc vào việc một invocation trả giá có được auto-verified hay không.

### Cách tránh phụ thuộc chi tiết strictness

- Khi hợp đồng yêu cầu một lời gọi, viết `verify(...)` cụ thể.
- Khi muốn cấm mọi tương tác, viết `verifyNoInteractions(...)` trên mock phù hợp.
- Khi định dùng `verifyNoMoreInteractions(...)`, hiểu chính xác các interaction mà test muốn loại trừ.
- Không tắt strict stubbing hoặc bật `lenient()` diện rộng để chỉ thay đổi kiểu lỗi.
- Đừng dùng một lỗi `NoInteractionsWanted` làm “bằng chứng” rằng MockitoExtension quản lý mock sai; kiểm tra danh sách invocation trước.

## 16. `ignoreStubs(...)` và những cách che giấu interaction

Mockito có API:

```java
verifyNoMoreInteractions(
        ignoreStubs(catalog, payment));
```

`ignoreStubs(...)` có thể đánh dấu các invocation tương ứng với stubbing là đã được xác minh, để `verifyNoMoreInteractions` bỏ qua chúng. Tuy nhiên:

1. Nó **thay đổi trạng thái verification của mock**.
2. Nó không có nghĩa bỏ qua mọi invocation không mong đợi.
3. Nó không chứng minh các kết quả nghiệp vụ đúng.
4. Nó dễ bị lạm dụng để xử lý một test đang verify quá nhiều method đọc.
5. Với `STRICT_STUBS`, một số hành vi tự xác minh stubbed invocation đã có, nên nên hiểu chính sách thực tế trước khi dùng.

Nếu mục tiêu là “catalog muốn đọc bao nhiêu lần cũng được, miễn charge đúng”, hãy **bỏ `verifyNoMoreInteractions(catalog)`** thay vì cố dùng `ignoreStubs(catalog)` chỉ để test xanh.

### `clearInvocations(mock)` khác `reset(mock)`

Mockito cũng có:

```java
clearInvocations(payment);
reset(payment);
```

Chúng **không phải cách sửa mặc định** của `NoInteractionsWanted`.

- `clearInvocations(...)` xóa lịch sử invocation/verification đang được ghi nhận nhưng giữ stubbing.
- `reset(...)` xóa cả lịch sử và stubbing, đặt mock về trạng thái gần như mới.

Nếu dùng chúng trước `verifyNoInteractions(...)`, test có thể pass vì đã **xóa bằng chứng** của một side effect sai, không phải vì SUT đã được sửa.

Chỉ dùng khi test thật sự có **hai giai đoạn độc lập** và không thể tạo mock riêng hoặc thiết kế fixture phù hợp hơn. Trong đa số unit test, tạo mock mới mỗi test và không gọi dependency trong setup là rõ nhất.

## 17. `verify(mock, only())` và kiểm tra đúng một interaction

Mockito còn có verification mode:

```java
verify(payment, only()).charge(expectedCharge());
```

Nó diễn đạt rằng **invocation đang xác minh là interaction duy nhất trên mock** theo ngữ nghĩa `only()`. Đây là cách ngắn gọn cho trường hợp hợp đồng yêu cầu chỉ một lời gọi đúng method/đối số trên một mock.

Khác biệt:

- `verify(payment, never()).charge(...)`: cấm một invocation khớp.
- `verifyNoInteractions(payment)`: cấm mọi invocation.
- `verify(payment, only()).charge(...)`: đòi invocation đó và không muốn interaction khác trên mock.
- `verify(payment).charge(...); verifyNoMoreInteractions(payment)`: đòi invocation được verify và kiểm tra không còn interaction chưa được giải thích, đồng thời cho phép bạn verify thêm method khác nếu hợp đồng yêu cầu.

Đừng dùng `only()` nếu payment mock có những method đọc hoặc ghi khác được phép. Khi một mock có nhiều tương tác bắt buộc, `verify` cho từng effect rồi cân nhắc `verifyNoMoreInteractions` sẽ biểu đạt tốt hơn.

## 18. `verifyNoInteractions` trong test có nhiều mock

Giả sử SUT có:

```java
CheckoutService sut =
        new CheckoutService(catalog, payment, events);
```

Mỗi nhánh có một vùng được phép riêng:

| Nhánh nghiệp vụ | Catalog | Payment | Event |
| --- | --- | --- | --- |
| Input không hợp lệ | **Không được gọi** | **Không được gọi** | **Không được gọi** |
| Giá null/âm | Được gọi một lần theo thiết kế. | **Không được gọi** | **Không được gọi** |
| Payment từ chối | Catalog phải trả giá. | **Có charge attempt**. | **Không được publish** |
| Payment trả ID rỗng | Catalog trả giá. | Có charge attempt. | **Không được publish** |
| Thành công | Catalog trả giá. | Charge thành công. | Publish `OrderPaid`. |

Từ đó, test viết:

```java
// Invalid request:
verifyNoInteractions(catalog, payment, events);
```

```java
// Invalid catalog price:
verify(catalog).unitPrice("BOOK");
verifyNoInteractions(payment, events);
```

```java
// Payment declined:
verify(payment).charge(expectedCharge());
verifyNoInteractions(events);
```

Không có một câu lệnh `verifyNoInteractions(allMocks)` dùng đúng cho **mọi nhánh**. Sự khác biệt nằm ở **điểm thất bại**.

## 19. Biên giới Mockito: mock, spy, fake và Spring proxy

### Mock do Mockito tạo

`verifyNoInteractions(mock)` và `verify(mock, never())` cần một object do Mockito quản lý.

```java
PaymentPort payment = mock(PaymentPort.class);

assertTrue(mockingDetails(payment).isMock());
```

### Fake do test tự viết

Một fake là Java object thật:

```java
final class FakePaymentPort implements PaymentPort {
    private final List<ChargeRequest> charges =
            new ArrayList<>();

    @Override
    public String charge(ChargeRequest request) {
        charges.add(request);
        return "PAY-FAKE";
    }

    List<ChargeRequest> charges() {
        return List.copyOf(charges);
    }
}
```

Muốn biết fake có charge không, assert trực tiếp trạng thái:

```java
FakePaymentPort fake = new FakePaymentPort();
// SUT đã dùng fake trong test.
assertTrue(fake.charges().isEmpty());
```

**Không gọi `verifyNoInteractions(fake)`:** fake không phải Mockito mock; có thể gặp `NotAMockException`, không phải `NoInteractionsWanted`.

### Spy

`spy(realObject)` là một Mockito spy có thể chạy method thật. Khi code gọi spy, cả **interaction của Mockito** và **side effect của real method** đều có thể xảy ra. Một test `verifyNoInteractions(spy)` có thể fail vì setup đã gọi method của spy, dù business Act không chạm tới nó.

Nếu chỉ muốn SUT sử dụng một dịch vụ dữ liệu thật đơn giản, dùng **object thật hoặc fake**, không nhất thiết spy.

### Spring AOP proxy

Trong Spring, `@Autowired PaymentPort` có thể là Spring AOP proxy. Nó không tự động là Mockito mock. Cần xác định:

```java
boolean isMockitoMock =
        Mockito.mockingDetails(bean).isMock();
```

Nếu bean chỉ là Spring proxy bình thường, `verifyNoInteractions(bean)` có thể báo `NotAMockException`. Hãy verify mock dependency thật được inject đúng chỗ, hoặc kiểm tra hiệu ứng advice ở tầng Spring phù hợp.

**Phân biệt ba lỗi:** mock có interaction bị cấm → `NeverWantedButInvoked`/`NoInteractionsWanted`; object không phải Mockito mock → `NotAMockException`.

## 20. Async và các tương tác xuất hiện “quá sớm” hoặc “quá muộn”

Một test bất đồng bộ dễ mắc lỗi:

```java
CompletableFuture<Receipt> future =
        sut.checkoutAsync(request);

verifyNoInteractions(events);

Receipt result = future.join();
```

Lệnh `verifyNoInteractions(events)` có thể chạy **trước** hoặc **sau** khi callback publish event đã bắt đầu, tùy executor. Kết quả test có thể chập chờn, không nhất thiết chứng minh SUT sai.

### Mục tiêu “chưa publish trước khi task chạy”

Inject `Executor` và dùng fake có queue:

```java
final class ManualExecutor implements Executor {
    private final Deque<Runnable> tasks =
            new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.addLast(command);
    }

    void runNext() {
        tasks.removeFirst().run();
    }
}
```

Khi test chưa gọi `runNext()`:

```java
CompletableFuture<Receipt> pending =
        sut.checkoutAsync(request);

verifyNoInteractions(events);

executor.runNext();

assertTrue(pending.isDone());
verify(events).publish(expectedEvent);
```

Đây là **khung thiết kế với SUT async giả định**, không phải method `checkoutAsync` có trong ví dụ mục 10. Nó thể hiện cách điều khiển thời điểm thay vì dựa vào `Thread.sleep`.

### Mục tiêu “sau khi hoàn tất không publish thừa”

Với executor thật:

```java
Receipt receipt = future.get(2, TimeUnit.SECONDS);

verify(events).publish(expectedEvent);
```

Cần await đúng **điểm hoàn tất nghiệp vụ**. Không phải mọi sự kiện nền đều tự động hoàn tất khi một future ngoài đã completed nếu SUT còn fire-and-forget task khác; hợp đồng async phải định nghĩa đâu là completion boundary.

### Mockito `timeout(...)` có thay cho điều khiển executor không?

`verify(events, timeout(500)).publish(...)` có thể hữu ích trong một số test tương tác bất đồng bộ, nhưng nó **đợi thời gian thực** và có giới hạn. Nó không làm test deterministic như manual executor, không chứng minh không có interaction **sau** thời gian đó, và không thay cho cơ chế đợi/synchronization hợp lệ.

### Không reset mock khi worker còn chạy

Nếu test gọi `reset(events)` hoặc `clearInvocations(events)` trong khi worker vẫn dùng mock, lịch sử invocation có thể bị thay đổi ở thời điểm khó kiểm soát. Hãy dừng/đợi task xong hoặc thiết kế fixture để không có worker sống qua test.

## 21. Phân biệt lỗi từ stub và lỗi từ verification

Một lỗi setup thường gặp:

```java
when(catalog.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

CheckoutReceipt result =
        sut.checkout(validRequest());
```

Nếu SUT bất ngờ gọi `unitPrice("PEN")`, tùy strictness và bố cục test, Mockito có thể:

- nhận diện `PotentialStubbingProblem` do argument mismatch;
- trả giá trị mặc định rồi SUT ném lỗi;
- kết thúc test với `UnnecessaryStubbingException` nếu stub cho `BOOK` không dùng.

Đó **không nhất thiết** là `NeverWantedButInvoked` hay `NoInteractionsWanted`, dù cuối cùng bạn cũng có thể thấy lời gọi không mong muốn.

### Trình tự chẩn đoán đúng

1. Xem **exception class đầu tiên** báo lỗi.
2. Đọc assertion hoặc verification gây lỗi.
3. Đọc invocation thực tế và đối số.
4. Kiểm tra stubbing có khớp không.
5. Kiểm tra mock có đúng reference được SUT inject.
6. Kiểm tra expectation có mô tả **hợp đồng** hay chỉ mô tả implementation hiện tại.
7. Chỉ điều chỉnh Mockito strictness nếu nguyên nhân thực sự thuộc strict stubbing.

Đừng bật `lenient()` để chữa `NeverWantedButInvoked`: `lenient` phục vụ chính sách strict stubbing, **không biến một invocation thực tế thành “chưa từng xảy ra”**.

## 22. Anti-pattern khi xử lý hai exception

| Cách sửa hấp tấp | Vì sao nguy hiểm | Cách sửa hợp lý |
| --- | --- | --- |
| Xóa mọi `never()` sau khi bị `NeverWantedButInvoked`. | Có thể bỏ mất ràng buộc an toàn, như không được charge khi input sai. | Phân loại invocation là hợp lệ hay bug rồi sửa đúng nơi. |
| Thay `verifyNoInteractions(payment)` bằng `verify(payment, never()).charge(eq(someId))`. | Matcher hẹp có thể bỏ lọt charge ID khác. | Nếu cấm toàn bộ payment, giữ `verifyNoInteractions`. |
| Gọi `reset(payment)` ngay trước assertion. | Xóa bằng chứng có tương tác. | Sửa fixture/SUT hoặc tách các giai đoạn test. |
| Gọi `clearInvocations(...)` để tránh lỗi. | Che invocation cũ mà không bảo vệ hợp đồng. | Chỉ dùng trong test nhiều pha có lý do rõ. |
| Thêm `verifyNoMoreInteractions(...)` cho mọi mock. | Refactor hợp lệ dễ làm test thất bại. | Chỉ đặt trên cổng cần cấm interaction dư. |
| Bật `lenient()` sau lỗi verification âm tính. | Không sửa nguyên nhân, có thể che lỗi stub khác. | Phân biệt strictness với interaction verification. |
| Đổi `any()` thành `eq("OTHER")` để `never()` pass. | Thu hẹp điều cấm, bỏ lọt invocation thật. | Matcher phải phản ánh đúng phạm vi cấm. |
| Bỏ qua `null` trong matcher. | `any(Type.class)` không khớp null. | Dùng `any()`/`nullable(Type.class)` nếu cần cấm mọi đối số. |
| Thêm `Thread.sleep(...)` trước `verifyNoInteractions`. | Test vẫn phụ thuộc lịch thực thi; có thể càng dễ fail. | Inject executor hoặc chờ completion đúng mốc. |
| Verify trên spy hoặc fake mà không phân biệt. | Spy có history/side effect; fake không phải Mockito mock. | Dùng đúng đối tượng và kiểu assertion. |
| Catch Mockito exception trong test nghiệp vụ để nó xanh. | Hợp đồng bị vi phạm vẫn tồn tại. | Catch chỉ trong ví dụ học cách hoạt động của framework. |
| Chỉ xem message không xem stack trace invocation. | Có thể sửa sai vị trí. | Đi từ vị trí method thực được gọi tới điều kiện nhánh SUT. |

## 23. Quy trình điều tra có thể áp dụng ngay

Khi gặp một trong hai exception, hãy làm tuần tự:

### Bước 1 — Ghi lại đúng exception class

```text
NeverWantedButInvoked
NoInteractionsWanted
WantedButNotInvoked
PotentialStubbingProblem
UnnecessaryStubbingException
NotAMockException
```

Mỗi tên dẫn tới một hướng kiểm tra khác nhau. Đừng đọc nhầm thông báo “wanted” thành một loại duy nhất.

### Bước 2 — Đọc dòng verification đang bị lỗi

Ví dụ:

```java
verify(payment, never()).charge(any());
```

Từ đây suy ra test đang **cấm mọi charge**; không phải cấm mọi interaction trên payment.

### Bước 3 — Đối chiếu invocation thật

Xem stack trace hoặc:

```java
System.out.println(
        mockingDetails(payment).printInvocations());
```

Tìm đúng method, request, order ID và nơi gọi.

### Bước 4 — Xem hợp đồng của nhánh

Ví dụ test `invalid_checkout` cấm charge là hợp lý. Test `successful_checkout` cấm charge thì rất có thể test sai.

### Bước 5 — Xem setup, stubbing và vòng đời mock

Có mock nào được gọi trong `@BeforeEach`? Có spy gọi real method lúc `when(...)`? Có worker async chưa hoàn tất? Có một mock được tạo nhưng SUT nhận mock khác?

### Bước 6 — Chọn cách sửa có ý nghĩa

- Sửa thứ tự validation trong SUT nếu charge xảy ra quá sớm.
- Bỏ verification quá rộng nếu invocation là hành vi hợp lệ.
- Dùng `verifyNoInteractions(...)` nếu toàn bộ mock thực sự phải chưa được gọi.
- Dùng `never()` với matcher bao phủ đúng phạm vi cấm.
- Dùng `verifyNoMoreInteractions(...)` **có chọn lọc**, không đại trà.
- Giữ assertion trên kết quả của SUT.

### Bước 7 — Kiểm tra thêm một biến thể dữ liệu

Nếu vừa sửa bug “không charge khi input sai”, test thêm trường hợp:

- `quantity == 0`;
- `orderId` trống;
- giá null/âm;
- payment trả ID rỗng;
- một request hợp lệ vẫn charge đúng và publish event.

Mục tiêu là bảo vệ **ranh giới hành vi**, không chỉ chữa đúng một stack trace.

## 24. Bảng quyết định theo loại test

| Mục tiêu nghiệp vụ | Nên ưu tiên | Tránh |
| --- | --- | --- |
| Input invalid → không dùng bất kỳ dependency nào | `assertThrows(...)` + `verifyNoInteractions(allPorts)`. | Chỉ assert exception mà không xem side effect. |
| Catalog trả giá lỗi → không charge, không publish | `verify(catalog).unitPrice(...)` + `verifyNoInteractions(payment, events)`. | `verifyNoInteractions(catalog)` khi SUT đã tra giá hợp lệ. |
| Payment declined → không publish event | `assertSame(declined, cause)` + `verifyNoInteractions(events)`. | `verifyNoInteractions(payment)` vì charge attempt đã xảy ra. |
| Cấm một method nhạy cảm nhưng cho phép method khác cùng mock | `verify(mock, never()).method(matcher)`. | `verifyNoInteractions(mock)` nếu lookup hợp lệ vẫn xảy ra. |
| Cấm mọi charge bất kể ID | `verify(payment, never()).charge(any())`. | `never().charge(eq("OTHER"))` quá hẹp. |
| Cấm mọi tương tác trên payment | `verifyNoInteractions(payment)`. | `never()` trên chỉ một signature nếu mock còn method khác. |
| Không được có hiệu ứng phụ ngoài các lệnh đã verify | `verify(...)` quan trọng + `verifyNoMoreInteractions(sensitivePort)`. | Thêm `verifyNoMoreInteractions` lên logger/catalog không cần thiết. |
| Async chưa chạy, không được có event | Manual executor + assert trước `runNext`. | `Thread.sleep` hoặc kiểm tra tùy thời điểm worker. |
| Debug nguồn gọi bất ngờ | Stack trace + `mockingDetails(...).printInvocations()`. | Xóa invocation history để giấu lỗi. |

## 25. Checklist trước khi commit một test có verification âm tính

1. **SUT là object thật** và được inject đúng Mockito mock không?
2. **Test cấm một method hay toàn bộ mock?** Đã chọn `never`/`verifyNoInteractions` phù hợp?
3. **`never()` matcher có bao phủ tất cả request bị cấm không?**
4. **Nếu `null` có thể xuất hiện**, đã tránh bẫy `any(Class)` chưa?
5. **`verifyNoMoreInteractions` có thật sự là hợp đồng** hay đang khóa chi tiết nội bộ?
6. **Có cần verify một invocation hợp lệ trước khi gọi `verifyNoMoreInteractions` không?**
7. **Có phân biệt `verifyNoInteractions` với `verifyNoMoreInteractions` sau khi mock đã được gọi?**
8. **Test có kiểm tra kết quả/exception của SUT bằng JUnit không?**
9. **Nhánh validation có kiểm tra không tạo side effect không?**
10. **Nhánh lỗi sau catalog có cấm đúng payment/events nhưng không cấm nhầm catalog không?**
11. **Nhánh payment declined có chấp nhận charge attempt và cấm event thành công không?**
12. **Stubbing có nằm ở test sử dụng, tránh unused stub không?**
13. **Có mock bị gọi trong `@BeforeEach` hoặc helper fixture không?**
14. **Có spy chạy method thật khi thiết lập `when(...)` không?**
15. **Có worker async đang chạy khi verification bắt đầu không?**
16. **Mock và bean có đúng là Mockito mock, không phải fake hoặc Spring proxy thường không?**
17. **Đã đọc cả stack trace của invocation thật**, không chỉ dòng assertion chưa?
18. **Có bật `lenient` hoặc dùng `reset` để che lỗi không?** Nếu có, xem lại.
19. **Assertion âm tính có bảo vệ hợp đồng bền vững khi refactor không?**
20. **Những tương tác có hiệu ứng tài chính/không thể hoàn tác** có được bảo vệ chặt hơn các truy vấn helper không?

## 26. Bài tập thực hành

### Bài tập 1 — Sửa `NeverWantedButInvoked` trong validation

Giả sử SUT sai:

```java
CheckoutReceipt checkout(CheckoutRequest request) {
    payment.charge(new ChargeRequest(
            request.orderId(), BigDecimal.ZERO));

    if (request.quantity() <= 0) {
        throw new IllegalArgumentException("invalid checkout");
    }

    // ...
}
```

Test dùng `verify(payment, never()).charge(any())` và thất bại. Hãy sửa SUT để **validate đầy đủ trước khi gọi payment**, rồi giữ nguyên verification âm tính. Thử cả quantity 0 và orderId rỗng.

### Bài tập 2 — Hai cách dùng `NoInteractionsWanted`

Tạo mock `PaymentPort`, gọi `charge(...)` một lần và:

1. Kiểm tra `verifyNoInteractions(payment)` — vì sao fail?
2. Kiểm tra `verifyNoMoreInteractions(payment)` trước verify — vì sao có thể fail?
3. `verify(payment).charge(expected)` rồi `verifyNoMoreInteractions(payment)` — điều gì thay đổi?
4. `verifyNoInteractions(payment)` sau khi đã verify — tại sao vẫn fail?

### Bài tập 3 — Matcher sai làm verification âm tính pass

Sau khi đã gọi `charge(ORD-31)`, viết `verify(payment, never()).charge(ORD-OTHER)`. Test pass không đồng nghĩa không có charge. Hãy sửa thành:

```java
verify(payment, never()).charge(any());
```

nếu requirement là không được charge bất kỳ đơn nào, hoặc dùng `verifyNoInteractions(payment)` nếu cấm toàn bộ cổng.

### Bài tập 4 — Phân biệt nguyên nhân từ fixture

Trong `@BeforeEach`, cố tình gọi một method của mock. Sau đó đặt `verifyNoInteractions(mock)` trong test không có Act. Xem stack trace chỉ ra lời gọi ở đâu. Sửa bằng cách **loại bỏ invocation khỏi fixture**, không dùng `reset` để che.

### Bài tập 5 — Debug worker async

Dùng một `ManualExecutor` có queue. Trước `runNext`, assert `verifyNoInteractions(events)`. Sau `runNext`, verify event dự kiến. Giải thích vì sao test này xác định hơn việc chờ `Thread.sleep(100)`.

### Bài tập 6 — Không khóa catalog quá mức

Một service ban đầu đọc catalog một lần nhưng sau refactor đọc hai lần mà output vẫn đúng. Tìm verification:

```java
verifyNoMoreInteractions(catalog);
```

và xác định liệu nó thật sự thuộc hợp đồng hay không. Nếu không, bỏ nó và giữ assertion tổng tiền cùng verification của payment.

## 27. Câu hỏi tự kiểm tra

**1. `NeverWantedButInvoked` được ném khi nào?**  
Khi `verify(mock, never()).method(matcher)` phát hiện một invocation đã xảy ra khớp điều test cấm.

**2. `NoInteractionsWanted` có thể đến từ những API nào?**  
Thường từ `verifyNoInteractions(...)` nếu mock đã có interaction, hoặc `verifyNoMoreInteractions(...)` nếu còn invocation chưa được xác minh.

**3. `verify(mock, never()).charge(eq(requestA))` có chứng minh payment chưa từng charge không?**  
Không. Nó chỉ chứng minh không có charge **khớp requestA**. Một charge với request khác có thể đã xảy ra.

**4. Nếu cấm mọi method của một mock, dùng gì?**  
`verifyNoInteractions(mock)` khi mock thật sự phải chưa từng nhận invocation.

**5. `verifyNoMoreInteractions` khác `verifyNoInteractions` ở điểm nào?**  
Một cái kiểm tra **không còn invocation chưa verify**; cái kia kiểm tra **không có invocation nào**, kể cả đã verify.

**6. Một invocation đã `verify` rồi có biến mất khỏi history không?**  
Không. Vì vậy `verifyNoInteractions` vẫn phát hiện mock đã được gọi.

**7. Vì sao `any(ChargeRequest.class)` có thể bỏ lọt invocation `charge(null)`?**  
Matcher dạng `any(Class)` trong Mockito hiện đại không khớp `null`. Dùng `any()` hoặc `nullable(ChargeRequest.class)` khi muốn bao phủ cả null.

**8. Nhánh giá null có nên `verifyNoInteractions(catalog)` không?**  
Không nếu SUT đã tra giá qua catalog để biết nó null. Nên cấm payment/events, còn catalog đã được phép gọi.

**9. Nhánh thanh toán bị từ chối có nên cấm mọi interaction payment không?**  
Không, vì đã có charge attempt. Cần cấm event thành công và kiểm tra ngoại lệ từ gateway.

**10. `verifyNoMoreInteractions` có nên xuất hiện ở cuối mọi test Mockito không?**  
Không. Nó dễ khóa vào implementation và làm test giòn khi có tương tác hợp lệ mới.

**11. Khi nào nên dùng `verifyNoMoreInteractions` trên payment?**  
Khi hợp đồng thực sự cấm mọi lệnh payment khác ngoài những lệnh đã xác minh, như không được charge/refund thêm.

**12. MockitoExtension với strict stubbing ảnh hưởng gì tới `verifyNoMoreInteractions`?**  
Trong cấu hình `STRICT_STUBS`, một số invocation khớp stub có thể được auto-mark verified cho phép kiểm tra no-more-interactions. Không mặc định mọi invocation chưa viết `verify` sẽ gây lỗi.

**13. Có nên dùng `reset(mock)` ngay trước `verifyNoInteractions(mock)` để test pass không?**  
Không. Nó xóa bằng chứng invocation và cả stubbing, có thể che bug.

**14. `clearInvocations(mock)` giữ gì và xóa gì?**  
Nó xóa lịch sử invocation nhưng giữ stubbing; cũng không phải biện pháp sửa bug mặc định.

**15. Fake Java object có dùng `Mockito.verifyNoInteractions(fake)` được không?**  
Không theo cách thông thường. Fake không phải Mockito mock; hãy assert state hoặc hiệu ứng của fake.

**16. Vì sao một Spring AOP proxy có thể báo `NotAMockException`?**  
Vì Spring proxy thông thường không phải Mockito mock. Cần verify đúng mock/spy được Mockito quản lý.

**17. Có nên tin kết quả `verifyNoInteractions` khi task async chưa hoàn tất không?**  
Không đủ để kết luận toàn bộ workflow không có interaction. Cần xác định completion boundary hoặc điều khiển executor.

**18. `mockingDetails(mock).printInvocations()` giúp gì?**  
Giúp tìm method đã gọi, đối số và vị trí invocation để phân biệt bug SUT với matcher/fixture sai.

**19. Nếu test mong một lời gọi xảy ra nhưng không có lời gọi, lỗi thường khác gì?**  
Có thể là `WantedButNotInvoked`, không phải `NeverWantedButInvoked`.

**20. `lenient()` có biến một invocation bị cấm thành hợp lệ không?**  
Không. Nó liên quan đến chính sách strict stubbing, không xóa history hay thay đổi `never()`.

**21. Vì sao test có thể pass với `never()` nhưng vẫn có tương tác sai?**  
Vì matcher quá hẹp: test cấm một method/đối số cụ thể còn invocation thực tế không khớp phạm vi đó.

**22. Trong test nghiệp vụ có nên dùng `assertThrows(NeverWantedButInvoked.class, ...)` không?**  
Thông thường không. Nó chỉ phù hợp trong ví dụ học Mockito; test sản phẩm phải sửa SUT hoặc verification sai.

**23. Thông tin quan trọng nhất trong thông báo lỗi là gì?**  
Vị trí **invocation thực tế**, phương thức/đối số được gọi và verification bị vi phạm; từ đó đối chiếu với hợp đồng của nhánh.

**24. Quy tắc cốt lõi để dùng verification âm tính là gì?**  
**Cấm đúng hành vi thực sự bị cấm, trên đúng mock, ở đúng thời điểm.** Không làm test xanh bằng cách đổi matcher hẹp hơn, xóa history hoặc bỏ mọi assertion âm tính.

**Kết luận:** `NeverWantedButInvoked` và `NoInteractionsWanted` đều cảnh báo về **tương tác không phù hợp với kỳ vọng**, nhưng chúng trả lời hai câu hỏi khác nhau: **“Method/đối số này lẽ ra không được gọi?”** và **“Mock này lẽ ra không có interaction, hoặc không còn interaction chưa được verify?”**. Khi chẩn đoán, hãy xem cả stack trace, matcher, fixture, strictness và thời điểm async; giữ SUT thật cùng assertion JUnit để bảo vệ kết quả nghiệp vụ. Dùng `never()` cho một method/nhóm request bị cấm, `verifyNoInteractions` khi cả dependency phải bất động, và `verifyNoMoreInteractions` có chọn lọc khi cấm mọi lời gọi thừa. Đó là cách sử dụng Mockito vừa đủ và tránh các test dễ vỡ khi refactor.
