# Tránh kiểm thử lại phần khai báo hành vi của mock

## 1. Vấn đề: một test luôn xanh nhưng không bảo vệ nghiệp vụ

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta thực hành sử dụng **test double và Mockito để cô lập phụ thuộc trong unit test Java**, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`. Chúng ta cũng phân biệt mock, stub, fake, spy, kiểm thử tương tác vừa đủ và tránh tạo test dễ vỡ khi refactor.

Ở chương **Chất lượng bài kiểm thử**, một lỗi nguy hiểm là viết test trông đầy đủ Arrange–Act–Assert nhưng thực ra chỉ **kiểm tra lại chính câu lệnh khai báo hành vi của mock**.

Ví dụ:

~~~java
interface PriceCatalog {
    long unitPriceCents(String sku);
}

PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250L);

assertEquals(
    1_250L,
    catalog.unitPriceCents("SKU-BOOK")
);
~~~

Test xanh vì Mockito đã được yêu cầu trả về `1_250L` và sau đó làm đúng điều ấy. **Không có production logic nào được gọi.** Nếu ngày mai service tính sai số tiền, bỏ qua validation hoặc gọi nhầm dependency, test này vẫn xanh.

Một biến thể cũng yếu:

~~~java
PaymentPort payments = mock(PaymentPort.class);

payments.charge("ORD-1", 3_750L, "VND");

verify(payments).charge("ORD-1", 3_750L, "VND");
~~~

Ở đây test tự gọi mock, rồi xác minh lời gọi mà **chính test** tạo ra. `verify` thành công nhưng không có bằng chứng nào rằng service thật đã ra lệnh thu tiền.

**Thông điệp của bài:** test có giá trị khi nó kiểm tra **hành vi của đối tượng đang được kiểm thử (SUT)** so với một kỳ vọng độc lập lấy từ yêu cầu nghiệp vụ; nó không nên chỉ tự xác nhận những điều Arrange đã ra lệnh cho mock.

### Sau bài học, bạn có thể

- Nhận biết các test *tautological* (lập luận vòng tròn) từ stubbing, `verify` và assertion.
- Phân biệt **dữ liệu thiết lập điều kiện** với **bằng chứng hệ thống hoạt động đúng**.
- Tạo SUT thật, dùng mock chỉ ở ranh giới dependency.
- Thiết kế *oracle* (tiêu chuẩn đúng/sai) độc lập với stub và implementation.
- Chọn assertion trên kết quả, trạng thái và tương tác có tác dụng phụ.
- Sử dụng matcher, captor, strict stubbing vừa đủ chặt mà không làm test dễ vỡ.
- Kiểm tra nhánh lỗi, không tương tác và các thay đổi sai nghiệp vụ giả định.
- Đánh giá chất lượng test ngay cả khi coverage cao và test luôn xanh.

> Ví dụ dùng **Java 17+, JUnit Jupiter, Mockito 5.x** và constructor injection. Đây là ví dụ tự chứa; không dùng Spring context, network hay database. Các đoạn code đánh dấu là phản ví dụ chỉ để phân tích, không phải test nên giữ trong dự án.

## 2. SUT, test double, stub và oracle nằm ở đâu?

Gọi **SUT** (*system under test*) là class hoặc hành vi thật mà bài test có mục tiêu kiểm chứng. Khi test một `CheckoutService`, SUT phải là `new CheckoutService(...)`; các cổng bên ngoài như catalog hay payment gateway mới là đối tượng được mock.

| Thành phần | Vai trò trong test | Có phải bằng chứng nghiệp vụ? |
| --- | --- | --- |
| SUT thật | Chạy logic thật của trường hợp kiểm thử | Có, nếu được exercise và quan sát |
| Stub trên mock | Cấp dữ liệu/exception để SUT đi vào một nhánh | Không tự nó chứng minh nhánh đúng |
| Assertion trên output SUT | So sánh kết quả với hợp đồng | Có |
| Verification trên mock | Quan sát tương tác **do SUT thực hiện** | Có, khi tương tác là hợp đồng |
| Giá trị trả từ mock khi test gọi trực tiếp | Chỉ phản ánh cấu hình mock | Không |
| Captor sau lời gọi trực tiếp của test | Capture chính dữ liệu test vừa gửi | Không |
| Oracle | Expected value/rule xác định từ yêu cầu | Là tiêu chuẩn đánh giá |

### Sơ đồ đường đi có ý nghĩa

~~~mermaid
flowchart LR
    Input["Input nghiệp vụ"] --> SUT["SUT thật"]
    Stub["Stub ở dependency"] --> SUT
    SUT --> Output["Output / state"]
    SUT --> Effect["Lời gọi tới port"]
    Spec["Quy tắc nghiệp vụ"] --> Oracle["Expected / oracle độc lập"]
    Oracle --> Assert["Assert / verify"]
    Output --> Assert
    Effect --> Assert
~~~

Test sai thường bỏ qua SUT: `Stub → gọi lại mock → assert mock`. Test đúng đi qua SUT: `Input + Stub → SUT thật → Output/Interaction → assertion từ hợp đồng`.

**Lưu ý về thuật ngữ:** một đối tượng Mockito có thể vừa được *stub* để cấp phản hồi, vừa được *mock* theo nghĩa được verify tương tác. Vai trò trong một test quan trọng hơn cách đặt tên.

## 3. Nhận diện phép kiểm tra vòng tròn

Một phép kiểm tra vòng tròn có cấu trúc:

1. Test khai báo `when(mock.method(x)).thenReturn(y)`.
2. Test gọi trực tiếp `mock.method(x)`.
3. Test assert kết quả bằng `y`.

~~~java
@Test
void badTestOnlyChecksTheStub() {
    PriceCatalog catalog = mock(PriceCatalog.class);

    when(catalog.unitPriceCents("SKU-A")).thenReturn(99L);

    long actual = catalog.unitPriceCents("SKU-A");

    assertEquals(99L, actual);
}
~~~

Test này hữu ích nếu mục tiêu là nghiên cứu **cách dùng Mockito API**, nhưng không phải unit test chứng minh `OrderService` tính tổng tiền đúng. Đừng tính nó như bằng chứng về quality của production feature.

### Bốn biến thể cùng một vấn đề

**Biến thể A — assert stub trả đúng:**

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250L);
assertEquals(
    1_250L,
    catalog.unitPriceCents("SKU-BOOK")
);
~~~

**Biến thể B — verify lời gọi do test tự tạo:**

~~~java
ReceiptPublisher publisher = mock(ReceiptPublisher.class);
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1, 1_250L, "VND", "PAY-1"
);
publisher.publish(expected);
verify(publisher).publish(expected);
~~~

**Biến thể C — capture đối số do test vừa đưa vào:**

~~~java
ReceiptPublisher publisher = mock(ReceiptPublisher.class);
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1, 1_250L, "VND", "PAY-1"
);
publisher.publish(expected);
ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);
verify(publisher).publish(captor.capture());
assertEquals(expected, captor.getValue());
~~~

**Biến thể D — chỉ kiểm tra Mockito tạo được mock:**

~~~java
PaymentPort payments = mock(PaymentPort.class);
assertNotNull(payments);
~~~

Cả bốn đều không chạy SUT. Để sửa, hãy xác định **hành vi production cần kiểm tra**, tạo SUT thật và làm hành động xuất phát từ SUT.

## 4. Trước khi viết test: nêu hợp đồng có thể bị vi phạm

Giả sử ứng dụng checkout cần:

1. Từ chối request thiếu `orderId`, `sku` hoặc `quantity` không hợp lệ.
2. Hỏi catalog để lấy đơn giá và tiền tệ.
3. Tính `totalCents = unitPriceCents × quantity`, chống overflow.
4. Gọi payment gateway với **đúng orderId, tổng tiền và currency**.
5. Chỉ tạo và phát biên nhận sau khi payment thành công.
6. Nếu catalog không có sản phẩm hoặc payment lỗi, **không phát biên nhận**.

Những câu trên là *oracle* của test. Chúng độc lập với việc implementation có tạo helper, map DTO bằng constructor, chia method hoặc thay tên biến ra sao.

| Hợp đồng | Đầu vào/điều kiện | Quan sát đủ để phát hiện lỗi |
| --- | --- | --- |
| Tính đúng tổng | Đơn giá 1.250, số lượng 3 | Tổng tiền 3.750 |
| Không thu tiền khi đầu vào sai | Số lượng 0 | Không gọi catalog/payment/notifier |
| Thu đúng tiền tệ | Quote có currency VND | Payment nhận VND |
| Không gửi biên nhận khi payment lỗi | Gateway ném exception | Không gọi notifier |
| Một biên nhận hợp lệ khi thành công | Gateway trả reference | Receipt đúng order, total, currency, paymentRef |

Khi chưa định nghĩa hợp đồng, rất dễ chọn assertion tiện nhất là gọi lại mock. Khi hợp đồng rõ, ta biết chính xác cần quan sát điều gì.

## 5. Mô hình Java thật cho các ví dụ

Tạo các kiểu trong package `example.quality`. Các record là **value object thật**, không phải mock:

~~~java
package example.quality;

record CheckoutRequest(
    String orderId,
    String sku,
    int quantity
) {}

record Quote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record CheckoutReceipt(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Các dependency là interface:

~~~java
package example.quality;

interface CatalogPort {
    Quote findQuote(String sku);
}

interface PaymentPort {
    String charge(
        String orderId, long amountCents, String currency
    );
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}
~~~

Exception domain:

~~~java
package example.quality;

final class QuoteUnavailableException extends RuntimeException {
    QuoteUnavailableException(String sku) {
        super("Quote unavailable: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Tại sao dùng record thật? `Quote` và `CheckoutReceipt` là dữ liệu có equality theo giá trị; test có thể so sánh expected/actual rõ ràng. Mock một record rồi stub từng getter/`sku()`, `unitPriceCents()`, `currency()` chỉ làm fixture phức tạp, dễ lặp lại hành vi giả thay vì kiểm tra logic.

## 6. CheckoutService là đối tượng thật cần kiểm thử

Implementation tối giản:

~~~java
package example.quality;

final class CheckoutService {
    private final CatalogPort catalog;
    private final PaymentPort payments;
    private final ReceiptPublisher publisher;

    CheckoutService(
        CatalogPort catalog,
        PaymentPort payments,
        ReceiptPublisher publisher
    ) {
        this.catalog = catalog;
        this.payments = payments;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        Quote quote = catalog.findQuote(request.sku());
        if (quote == null
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new QuoteUnavailableException(request.sku());
        }

        long total = Math.multiplyExact(
            quote.unitPriceCents(), request.quantity()
        );

        String paymentReference = payments.charge(
            request.orderId(), total, quote.currency()
        );

        CheckoutReceipt receipt = new CheckoutReceipt(
            request.orderId(),
            request.sku(),
            request.quantity(),
            total,
            quote.currency(),
            paymentReference
        );

        publisher.publish(receipt);
        return receipt;
    }
}
~~~

Đây là service **thật** cần test: nó validate input, gọi catalog, tính toán, chuyển dữ liệu sang payment và publish kết quả. Trong một unit test, các port là mock nhưng phép nhân, điều kiện lỗi, tạo receipt và thứ tự tác dụng phụ đến từ `CheckoutService`.

Các ví dụ giả định `PaymentPort.charge` trả payment reference khi thành công và ném `PaymentDeclinedException` khi từ chối; không xử lý timeout với trạng thái thanh toán chưa rõ. Những tình huống thực tế đó cần hợp đồng và test riêng.

## 7. Viết test sai: chỉ tự xác nhận catalog stub

Test có hình thức hợp lệ nhưng không kiểm tra checkout:

~~~java
@Test
void badOnlyRepeatsConfiguredQuote() {
    CatalogPort catalog = mock(CatalogPort.class);

    when(catalog.findQuote("SKU-BOOK")).thenReturn(
        new Quote("SKU-BOOK", 1_250L, "VND")
    );

    assertEquals(
        new Quote("SKU-BOOK", 1_250L, "VND"),
        catalog.findQuote("SKU-BOOK")
    );
}
~~~

Không có `CheckoutService` trong test. Nếu service đổi từ phép nhân sang phép cộng, test vẫn không biết.

Một lỗi khác: có tạo SUT nhưng **không gọi nó**.

~~~java
@Test
void badCreatesSutButNeverUsesIt() {
    CatalogPort catalog = mock(CatalogPort.class);
    PaymentPort payments = mock(PaymentPort.class);
    ReceiptPublisher publisher = mock(ReceiptPublisher.class);

    CheckoutService service =
        new CheckoutService(catalog, payments, publisher);

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

    assertNotNull(service);
    assertEquals(
        1_250L,
        catalog.findQuote("SKU-BOOK").unitPriceCents()
    );
}
~~~

Dù có `service`, test không hề gọi `service.checkout(...)`. Việc constructor tạo được instance là một điều kiện khởi tạo, không thay thế được assertion nghiệp vụ.

## 8. Viết test đúng: dùng stub làm điều kiện, kiểm tra SUT

Dùng JUnit Jupiter và MockitoExtension:

~~~java
package example.quality;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            catalog, payments, publisher
        );
    }

    @Test
    void chargesCalculatedTotalAndPublishesReceipt() {
        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new Quote(
                "SKU-BOOK", 1_250L, "VND"
            ));

        // Broad enough stub to let the SUT run even if
        // the amount changes. Verification below catches
        // a business error.
        when(payments.charge(
            anyString(), anyLong(), anyString()
        )).thenReturn("PAY-101");

        CheckoutReceipt actual = service.checkout(
            new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
        );

        CheckoutReceipt expected = new CheckoutReceipt(
            "ORD-101", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        assertEquals(expected, actual);
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "ORD-101", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

Khác biệt quyết định so với test yếu:

- `CheckoutService` được tạo thật và **được gọi**.
- `CatalogPort` stub để cung cấp đơn giá, không được dùng làm output để tự assert.
- `PaymentPort` stub trả payment reference để SUT đi tiếp.
- `assertEquals(expected, actual)` kiểm tra receipt do SUT tạo.
- `verify(payments)` kiểm tra số tiền và currency **mà SUT thực sự gửi**.
- `verify(publisher)` kiểm tra một side effect quan trọng mà SUT chịu trách nhiệm kích hoạt.

Nếu SUT tính nhầm `1_250 × 3` thành `1_250` hoặc `3_751`, assertion/verification sẽ phát hiện. Nếu SUT không gọi publisher, test fail dù catalog và payment mock trả dữ liệu đúng như stub.

### Vì sao không đặt assertion trực tiếp lên mock?

Mock là nguồn **dữ liệu giả lập** đã được người viết test kiểm soát. Oracle phải đến từ yêu cầu: 3 cuốn sách, mỗi cuốn 1.250 xu → phải thu 3.750 xu. Expected không được chỉ là một bản sao của lệnh `thenReturn`.

## 9. Mutation thinking: test có bắt lỗi nghiệp vụ giả định không?

Một cách đánh giá test rất mạnh là tưởng tượng người khác cố ý thay production code thành sai rồi tự hỏi test có đỏ không. Đây là tư duy mutation testing, không nhất thiết phải chạy công cụ mutation.

| Thay đổi sai giả định trong CheckoutService | Test chỉ đọc lại catalog stub | Test đúng ở mục 8 |
| --- | --- | --- |
| Bỏ nhân với quantity, dùng nguyên unit price | Vẫn xanh | Fail vì total/charge sai |
| Cộng nhầm thêm 1 vào số tiền | Vẫn xanh | Fail vì amount không khớp |
| Gửi currency `USD` thay `VND` | Vẫn xanh | Fail khi verify payment/receipt |
| Dùng orderId cố định `ORD-X` | Vẫn xanh | Fail vì orderId sai |
| Không gọi payment gateway | Vẫn xanh | Fail vì verify thiếu |
| Không publish receipt | Vẫn xanh | Fail vì verify thiếu |
| Bỏ validation quantity | Vẫn xanh | Cần thêm test validation riêng |
| Publish dù payment đã ném lỗi | Vẫn xanh | Cần thêm test failure path riêng |

Bảng này cho thấy **một test có ý nghĩa không nhất thiết bắt mọi lỗi**. Test happy path bảo vệ những hợp đồng được assert; các nhánh lỗi cần bài test tương ứng.

### Chọn mutant có ý nghĩa

Các mutant tốt là thay đổi có thể gây hậu quả nghiệp vụ: sai tiền, sai mã đơn, bỏ notification, phát thông báo khi thanh toán lỗi. Không cần tạo test chỉ để phân biệt hai cách viết helper có cùng kết quả hợp lệ.

## 10. Stub rộng để đưa SUT đi tiếp, verify chặt ở ranh giới

Một test có thể thiết lập payment theo đúng mọi tham số:

~~~java
when(payments.charge("ORD-101", 3_750L, "VND"))
    .thenReturn("PAY-101");
~~~

Cách này **không sai**. Nếu code gọi với amount khác, stubbing có thể không match hoặc strict stubbing báo lệch. Tuy nhiên, khi test muốn tách rõ **kích hoạt nhánh** khỏi **xác minh hợp đồng**, có thể để stub rộng vừa đủ:

~~~java
when(payments.charge(
    anyString(), anyLong(), anyString()
)).thenReturn("PAY-101");
~~~

Sau khi gọi **service thật**:

~~~java
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

Kết quả: stub cho phép service chạy, verification bắt đúng ba tham số quan trọng. Điều này đặc biệt hữu ích khi sai amount không được phép vô tình dừng test ở một lỗi thứ cấp khó chẩn đoán.

**Không hiểu lầm:** stub rộng không thay thế verify chính xác. Nếu chỉ viết `when(payments.charge(anyString(), anyLong(), anyString())).thenReturn(...)` rồi assert receipt có paymentRef, sai total hoặc currency có thể lọt qua.

### Biên của argument matcher

`anyString()` không khớp `null` trong các phiên bản Mockito hiện đại; vì thế stub rộng vẫn có giới hạn. Khi business cho phép hoặc muốn mô phỏng `null`, chọn matcher phù hợp theo hợp đồng. Không dùng `any()` chỉ vì muốn test xanh.

## 11. Khi chỉ assert output là đủ, khi nào phải verify?

Không có quy tắc bắt mọi test phải vừa `assertEquals` vừa `verify`. Chọn theo thứ cần bảo vệ:

| Hành vi | Kiểm tra ưu tiên | Vì sao |
| --- | --- | --- |
| Hàm tính toán có kết quả trả về | Assert output | Là hợp đồng công khai |
| Service gửi payment request | Verify arguments tại payment port | Là side effect, không nhất thiết hiện đầy đủ trong output |
| Service lưu một transaction | Xem state của fake/repository hoặc verify save | Phụ thuộc cấp test |
| Không gửi email khi thanh toán lỗi | Verify không có tương tác với publisher | Sự **vắng mặt** của side effect là hợp đồng |
| Mapping DTO từ request sang event | Verify event/payload hoặc capture | Payload gửi ra là hợp đồng |
| Gọi internal helper | Thường không verify | Không phải ranh giới quan sát bên ngoài |
| Setter/getter trên mock data object | Thường không nên mock | Dùng value object thật |

**Đừng tuyệt đối hóa “verify là test implementation detail”.** Verify đúng một lệnh thu tiền ở port có tác dụng phụ là một kiểm tra rất có giá trị. Vấn đề là **verify thứ không thuộc hợp đồng** hoặc verify lời gọi do chính test tạo ra.

## 12. Test validation: không stub thứ sẽ không được gọi

Nhánh quantity = 0 phải dừng trước khi gọi bất kỳ dependency nào:

~~~java
@Test
void invalidQuantityDoesNotContactDependencies() {
    CheckoutRequest request =
        new CheckoutRequest("ORD-101", "SKU-BOOK", 0);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request)
    );

    verifyNoInteractions(catalog, payments, publisher);
}
~~~

Đây là test có ý nghĩa vì:

1. SUT thật được gọi với input sai.
2. Test kiểm tra exception thuộc hợp đồng validation.
3. Test bảo vệ rằng không có side effect ngoài ý muốn.

**Không cần** tạo stub `when(catalog.findQuote(...)).thenReturn(...)`: nếu validation làm đúng, catalog không được gọi. Stubbing thừa có thể làm strict stubbing cảnh báo và làm người đọc tưởng test cần catalog để chạy nhánh lỗi.

### Phản ví dụ

~~~java
@Test
void badValidationTestOnlyChecksMockDefault() {
    CatalogPort catalog = mock(CatalogPort.class);

    assertNull(catalog.findQuote("UNKNOWN"));
}
~~~

Kiểm tra giá trị `null` mặc định của một mock không liên quan tới validation của `CheckoutService`. Nó không bắt được việc service vô tình gọi payment với quantity = 0.

## 13. Test catalog không có giá: observe nhánh SUT

Catalog trả `null` là **điều kiện test**, không phải kết quả cần tự xác nhận.

~~~java
@Test
void missingQuoteStopsBeforeCharging() {
    when(catalog.findQuote("SKU-MISSING"))
        .thenReturn(null);

    QuoteUnavailableException exception = assertThrows(
        QuoteUnavailableException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-102", "SKU-MISSING", 1
        ))
    );

    assertEquals(
        "Quote unavailable: SKU-MISSING",
        exception.getMessage()
    );
    verify(catalog).findQuote("SKU-MISSING");
    verifyNoInteractions(payments, publisher);
}
~~~

Những assertion này sẽ fail nếu SUT tự ý gọi payment dù catalog không có sản phẩm. Trái lại, test chỉ viết:

~~~java
assertNull(catalog.findQuote("SKU-MISSING"));
~~~

chỉ lặp lại stub `thenReturn(null)`.

Nếu interface port được thiết kế trả `Optional<Quote>` thay vì `null`, hãy dùng `Optional.empty()`/`Optional.of(...)` **thật** làm dữ liệu fixture và giữ trọng tâm test ở cách SUT xử lý nó.

## 14. Test payment thất bại: kiểm tra side effect không xảy ra

Khi gateway ném `PaymentDeclinedException`, service hiện tại không được publish receipt:

~~~java
@Test
void declinedPaymentDoesNotPublishReceipt() {
    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new Quote(
            "SKU-BOOK", 1_250L, "VND"
        ));

    when(payments.charge(
        "ORD-103", 2_500L, "VND"
    )).thenThrow(new PaymentDeclinedException("ORD-103"));

    PaymentDeclinedException exception = assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-103", "SKU-BOOK", 2
        ))
    );

    assertEquals(
        "Payment declined: ORD-103",
        exception.getMessage()
    );
    verify(payments).charge("ORD-103", 2_500L, "VND");
    verifyNoInteractions(publisher);
}
~~~

Test bảo vệ cả ba điều: service tạo đúng amount, chuyển lỗi payment ra theo hợp đồng ví dụ, và không gửi thông báo thành công.

### Test sai thường gặp với thenThrow

~~~java
PaymentPort payments = mock(PaymentPort.class);
when(payments.charge("ORD-103", 2_500L, "VND"))
    .thenThrow(new PaymentDeclinedException("ORD-103"));

assertThrows(
    PaymentDeclinedException.class,
    () -> payments.charge("ORD-103", 2_500L, "VND")
);
~~~

Test này chỉ chứng minh **Mockito đã ném exception được stub**. Nó không chứng minh service dừng publish hay xử lý lỗi đúng. Để có giá trị, lời gọi trong `assertThrows` phải chạy **SUT thật**.

## 15. Matcher: quá rộng làm test xanh giả, quá chặt làm test vỡ

Matcher liên quan trực tiếp tới lỗi “kiểm thử lại mock”.

**Quá rộng:**

~~~java
verify(payments).charge(
    anyString(), anyLong(), anyString()
);
~~~

Kiểm tra này chứng minh có một lời gọi với ba tham số thuộc loại phù hợp, nhưng không phát hiện sai tiền hoặc sai currency.

**Chặt theo hợp đồng:**

~~~java
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

Hoặc dùng `eq(...)` khi muốn minh họa lựa chọn matcher:

~~~java
verify(payments).charge(
    eq("ORD-101"), eq(3_750L), eq("VND")
);
~~~

**Chặt quá mức:**

~~~java
verify(publisher).publish(same(expectedReceipt));
~~~

Nếu SUT tạo một record mới có cùng nội dung, `same` yêu cầu cùng *instance* và có thể fail dù hợp đồng nghiệp vụ vẫn đúng. Vì `CheckoutReceipt` là record có equality theo giá trị, nên dùng:

~~~java
verify(publisher).publish(expectedReceipt);
~~~

### Quy tắc chọn matcher

- Literal hoặc `eq` cho orderId, amount, currency khi đó là dữ liệu nghiệp vụ cần phát hiện sai lệch.
- `argThat` khi hợp đồng là điều kiện của object thay vì toàn bộ object.
- `ArgumentCaptor` khi muốn assert nhiều field có thông báo lỗi rõ.
- `any/anyString/anyLong` cho trường không thuộc mục tiêu **khi đã có oracle phù hợp ở nơi khác**.
- Tránh `same` trừ khi chính identity là hợp đồng.
- Khi dùng matcher cho một số tham số của cùng method, theo quy tắc Mockito, các tham số còn lại cũng cần matcher.

## 16. ArgumentCaptor: capture dữ liệu do SUT tạo, không capture fixture do test gửi

Captor có ý nghĩa khi quan sát một payload **SUT thực sự chuyển tới dependency**. Trong test thành công:

~~~java
ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);

CheckoutReceipt result = service.checkout(
    new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
assertNotNull(sent);

assertAll(
    () -> assertEquals("ORD-101", sent.orderId()),
    () -> assertEquals("SKU-BOOK", sent.sku()),
    () -> assertEquals(3, sent.quantity()),
    () -> assertEquals(3_750L, sent.totalCents()),
    () -> assertEquals("VND", sent.currency()),
    () -> assertEquals("PAY-101", sent.paymentReference())
);
assertEquals(result, sent);
~~~

Đoạn trên giả định phần Arrange của test đã stub catalog/payment như mục 8. Cần import `org.mockito.ArgumentCaptor` và static imports JUnit/Mockito. Captor thu được **receipt được service gửi**, khác với kiểu gọi `publisher.publish(expected)` ngay trong test để captor đọc lại.

### Không capture rồi chỉ assert một giá trị test đã tự truyền

Ví dụ vô nghĩa:

~~~java
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-101", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
);

publisher.publish(expected);
verify(publisher).publish(captor.capture());
assertEquals(expected, captor.getValue());
~~~

Không có SUT, không có biến đổi nghiệp vụ, không có oracle độc lập. Captor chỉ trở thành công cụ chất lượng khi lời gọi cần quan sát xuất phát từ **code thật**.

## 17. Test double không phải đối tượng đang được kiểm thử

Trong unit test checkout, vai trò thường là:

~~~text
Real CheckoutService
    |-- mock CatalogPort (stub quote)
    |-- mock PaymentPort (stub receipt/reference)
    |-- mock ReceiptPublisher (verify side effect)
~~~

Các lựa chọn thay thế cũng có thể phù hợp:

- **Stub viết tay:** một `CatalogPort` trả quote cố định mà không cần verify.
- **Fake:** một in-memory repository có state thật để assert dữ liệu đã được lưu.
- **Mock:** một payment gateway để verify không thu tiền sai.
- **Spy:** object phần lớn dùng hành vi thật, nhưng có chọn lọc quan sát hoặc override hành vi; cần thận trọng vì method thật có thể chạy lúc stubbing.

**Không có quy tắc “mock càng nhiều càng cô lập tốt”.** Mock ngay class đang được kiểm thử sẽ loại bỏ chính logic cần test.

### Phản ví dụ mock SUT

~~~java
CheckoutService service = mock(CheckoutService.class);

CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1,
    1_250L, "VND", "PAY-1"
);

when(service.checkout(any(CheckoutRequest.class)))
    .thenReturn(expected);

assertEquals(
    expected,
    service.checkout(new CheckoutRequest(
        "ORD-1", "SKU-BOOK", 1
    ))
);
~~~

Mặc dù tên method là `checkout`, **implementation của CheckoutService không chạy**. Test chỉ kiểm tra stub của chính SUT, nên không thể phát hiện bug trong `CheckoutService.checkout`.

## 18. Khi SUT chỉ là adapter/delegator thì verify có thể là oracle đúng

Đừng hiểu bài này thành “mọi test chỉ dùng verify đều vô nghĩa”. Một số class có trách nhiệm chính là **chuyển lệnh tới dependency**; khi đó lời gọi đúng là output quan sát được.

Ví dụ handler chỉ chuyển request đã chuẩn hóa:

~~~java
package example.quality;

interface AuditSink {
    void write(String eventType, String orderId);
}

final class AuditHandler {
    private final AuditSink sink;

    AuditHandler(AuditSink sink) {
        this.sink = sink;
    }

    void orderCreated(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing orderId"
            );
        }
        sink.write("ORDER_CREATED", orderId.trim());
    }
}
~~~

Test có ý nghĩa:

~~~java
@Test
void delegatesNormalizedAuditEvent() {
    AuditSink sink = mock(AuditSink.class);
    AuditHandler handler = new AuditHandler(sink);

    handler.orderCreated("  ORD-101  ");

    verify(sink).write("ORDER_CREATED", "ORD-101");
}
~~~

Test **không tự gọi `sink.write`**; handler thật làm việc đó. Lời gọi tới `AuditSink` là hợp đồng của handler, nên verification đủ mạnh.

Có thể bổ sung test input trống: `assertThrows(...)` trên `handler.orderCreated(" ")` và `verifyNoInteractions(sink)`.

### Nguyên tắc

Interaction-based testing có giá trị khi **interaction thuộc trách nhiệm của SUT**. Nó vô nghĩa khi tương tác do chính test tạo ra hoặc chỉ xác nhận mọi getter của mock trả đúng những giá trị đã stub.

## 19. Strict stubbing và coverage không tự tạo chất lượng

MockitoExtension thường cung cấp cơ chế strict stubbing để giúp phát hiện một số stub không dùng hoặc mismatch tham số.

Điều này hữu ích:

~~~java
// Nếu test validation không gọi catalog,
// stub sau đây là thừa và có thể bị cảnh báo.
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));
~~~

Nhưng strictness **không thay bạn viết oracle**. Một test chỉ gọi đúng mock đã stub có thể không có stubbing thừa mà vẫn hoàn toàn vô giá trị đối với production feature.

Tương tự:

- Line coverage cao chỉ chứng minh code đã được chạy, không chứng minh expected đúng.
- Branch coverage giúp thấy các nhánh đã được kích hoạt, không thay assertion.
- Số lượng lệnh `verify` không phải thước đo chất lượng.
- Test xanh một lần không chứng minh test không flaky hoặc chống chịu refactor.
- `lenient()` không nên được bật chỉ để che stubbing không cần thiết.
- `verifyNoMoreInteractions(...)` chỉ phù hợp khi **không có tương tác khác** thật sự là hợp đồng; dùng mọi nơi dễ khóa test vào implementation detail.

### Tự kiểm tra bằng ba câu hỏi

1. Nếu thay implementation bằng một bản sai mà mock vẫn stub y hệt, test có đỏ không?
2. Nếu bỏ toàn bộ phần Act gọi SUT, test có còn xanh không?
3. Expected này đến từ yêu cầu nghiệp vụ hay chỉ copy từ `thenReturn`?

Nếu câu 1 là “không”, câu 2 là “có”, hoặc câu 3 là “chỉ copy từ stub”, test có nguy cơ kiểm thử mock thay vì SUT.

## 20. Dữ liệu test và expected phải có nguồn gốc rõ ràng

Một test tốt có dữ liệu được chọn để lộ bug:

~~~text
SKU-BOOK
Unit price: 1.250 xu
Quantity:   3
Currency:   VND
Total:      3.750 xu
~~~

Không phải ngẫu nhiên chọn `quantity = 1`: nếu chọn 1, mutant quên nhân số lượng có thể vẫn trả đúng. Chọn `3` giúp phân biệt đúng/sai rõ hơn.

### Tránh expected được tính bằng cùng thuật toán với SUT

Nếu mục tiêu là phát hiện lỗi nhân tiền, đừng lấy expected từ chính `service` hoặc helper mà SUT sử dụng:

~~~java
long expected = pricingHelper.computeTotal(
    quote.unitPriceCents(), request.quantity()
);
~~~

Nếu SUT cũng dùng helper sai ấy, cả actual và expected có thể sai giống nhau mà test vẫn xanh.

Có thể dùng literal dễ kiểm tra hoặc phép tính độc lập theo hợp đồng:

~~~java
assertEquals(3_750L, actual.totalCents());
~~~

### Đừng chỉ assert dữ liệu copy trực tiếp từ mock

Một test chỉ assert `actual.paymentReference() == "PAY-101"` có thể đi qua stub thành công, nhưng bỏ lọt sai amount và currency. Hãy chọn oracle gắn với logic SUT:

~~~java
assertEquals(3_750L, actual.totalCents());
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

Với định dạng tiền, thời gian hoặc phần tử collection, hãy dùng các value object JDK thật và so sánh theo hợp đồng. Ví dụ `BigDecimal.equals` nhạy scale, còn `compareTo` so sánh giá trị số: chọn kiểu assertion phù hợp thay vì chỉ echo object đã stub.

## 21. Bảng anti-pattern và cách sửa

| Anti-pattern | Vì sao test yếu | Cách sửa |
| --- | --- | --- |
| Stub mock rồi assert mock trả đúng stub | Không chạy code production | Gọi SUT thật và assert output |
| Test tự gọi mock rồi `verify` | Chỉ verify hành động của test | Để SUT gọi mock qua dependency injection |
| Mock chính SUT rồi stub method cần test | Implementation bị thay thế | Chỉ mock dependency |
| Capture tham số do test tự gửi | Captor chỉ đọc fixture | Capture payload do SUT tạo |
| Chỉ assert paymentReference lấy từ stub | Có thể bỏ lọt sai amount/currency | Assert total, verify payment request |
| `verify(anyString(), anyLong())` cho trường nghiệp vụ | Bắt “có gọi” nhưng không bắt “đúng tiền” | Literal/`eq`/`argThat` theo hợp đồng |
| `same` cho DTO có value semantics | Fail khi refactor tạo instance mới tương đương | `equals`/`eq` |
| Stub mọi dependency cả nhánh validation | Stub thừa, test mơ hồ | Chỉ stub nhánh được exercise |
| Verify mọi helper hay số lần getter | Khóa implementation detail | Verify side effect/port quan trọng |
| Bật `lenient()` để che stub thừa | Mất tín hiệu cảnh báo | Xóa hoặc sửa setup |
| Test chỉ xanh với `quantity=1` | Không phân biệt phép nhân bị bỏ | Chọn dữ liệu tách đúng/sai |
| Expected gọi lại cùng helper sản xuất kết quả | Oracle không độc lập | Xác định expected từ yêu cầu |
| Chỉ kiểm tra exception khi gọi mock trực tiếp | Chỉ test `thenThrow` | `assertThrows` trên SUT |
| Chỉ nhìn line coverage | Không đánh giá assertion mạnh/yếu | Nghĩ mutant sai nghiệp vụ, bổ sung oracle |

## 22. Quy trình review và nâng cấp một test yếu

Khi gặp một test Mockito mà không chắc có giá trị, dùng quy trình ngắn:

1. **Đánh dấu SUT.** Tìm `new CheckoutService(...)` hoặc instance thật do framework inject. Nếu SUT là `mock(...)`, xem lại ngay.
2. **Khoanh Arrange.** Liệt kê `when(...).thenReturn`, `doThrow`, fake data. Đây là setup, chưa phải kết quả kiểm thử.
3. **Khoanh Act.** Tìm dòng gọi method production. Nếu Act chỉ gọi mock, test có khả năng vòng tròn.
4. **Khoanh Assert.** Phân loại từng assertion: output SUT, state được thay đổi, interaction do SUT tạo hay echo stub?
5. **Viết lại hợp đồng bằng một câu.** Ví dụ “ba món đơn giá 1.250 phải charge đúng 3.750 VND”.
6. **Chọn dữ liệu phân biệt.** Số lượng lớn hơn 1, SKU khác, currency khác; tránh dữ liệu làm mutant và code đúng giống nhau.
7. **Chọn điểm quan sát nhỏ nhất.** Assert receipt và verify lệnh thanh toán; không kiểm tra mọi helper.
8. **Thêm nhánh phủ rủi ro.** Invalid quantity, missing quote, declined payment, không publish.
9. **Thử mutant tưởng tượng.** Bỏ nhân, đổi currency, bỏ publish, publish trước payment.
10. **Kiểm tra khả năng refactor.** Đổi tên helper, gộp mapping, tạo DTO instance mới không nên làm test fail nếu hợp đồng giữ nguyên.
11. **Dọn stub thừa.** Strict stubbing là tín hiệu hỗ trợ; test chỉ cần fixture liên quan đến nhánh đã chọn.
12. **Đọc tên test như lời cam kết.** Tên `chargesCalculatedTotalAndPublishesReceipt` phải được chứng minh bằng assertion, không chỉ tên gọi.

### Ví dụ chuyển đổi

**Trước:**

~~~java
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

assertEquals(
    1_250L,
    catalog.findQuote("SKU-BOOK").unitPriceCents()
);
~~~

**Sau (trong fixture của mục 8):**

~~~java
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

when(payments.charge(
    anyString(), anyLong(), anyString()
)).thenReturn("PAY-101");

CheckoutReceipt actual = service.checkout(
    new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
);

assertEquals(3_750L, actual.totalCents());
verify(payments).charge("ORD-101", 3_750L, "VND");
~~~

Điểm cải thiện không phải số dòng code dài hơn; đó là **có execution của SUT và oracle có thể phát hiện lỗi sản xuất**.

## 23. Bài tập thực hành

**Bài A — tìm vòng tròn.** Với `when(catalog.findQuote("A")).thenReturn(quote)` rồi `assertEquals(quote, catalog.findQuote("A"))`, test đang chứng minh điều gì? Thiếu đối tượng nào?

**Bài B — SUT giả.** Một test dùng `CheckoutService service = mock(CheckoutService.class)`, stub `service.checkout(...)` trả receipt, sau đó assert receipt. Vì sao test không bảo vệ logic checkout?

**Bài C — dữ liệu phân biệt.** Chọn đơn giá 1.250, quantity 3. Viết assertion có thể phát hiện mutant `total = unitPriceCents`.

**Bài D — verify do ai tạo?** `publisher.publish(expected)` nằm ngay trong test trước `verify(publisher).publish(expected)`. Làm thế nào để kiểm tra production code thực sự publish?

**Bài E — stub và verify.** Stub payment rộng vừa đủ để trả `PAY-101`, sau Act verify amount/currency chính xác. Giải thích vì sao stub và oracle nên là hai khái niệm riêng.

**Bài F — nhánh validation.** Quantity 0 phải không gọi bất kỳ dependency nào. Viết `assertThrows` trên service và `verifyNoInteractions` cho ba mock; có cần stub catalog không?

**Bài G — nhánh catalog thiếu.** Stub `catalog.findQuote("MISSING")` trả `null`. Viết test kiểm tra service ném `QuoteUnavailableException` và không charge hoặc publish.

**Bài H — payment lỗi.** Stub payment ném exception. Viết test đảm bảo service không publish. Vì sao chỉ gọi trực tiếp mock payment trong `assertThrows` là vô nghĩa?

**Bài I — matcher.** Một test dùng `verify(payments).charge(anyString(), anyLong(), anyString())`. Sai lệch nghiệp vụ nào có thể lọt qua? Sửa matcher nào?

**Bài J — captor.** Capture `CheckoutReceipt` được gửi từ `ReceiptPublisher`. Cần gọi method nào trước `verify(publisher).publish(captor.capture())` để test có ý nghĩa?

**Bài K — delegator.** `AuditHandler.orderCreated(" ORD-1 ")` chuyển thành `sink.write("ORDER_CREATED", "ORD-1")`. Tại sao test chỉ có `verify(sink)` vẫn có thể tốt?

**Bài L — mutation matrix.** Với một test chỉ assert paymentReference, hãy liệt kê bốn thay đổi sai mà nó có thể bỏ sót. Bổ sung oracle cần thiết cho từng thay đổi.

**Bài M — strict stubbing.** Một test validation stub catalog và payment nhưng service dừng ngay tại input check. Vì sao bỏ stub thừa tốt hơn dùng `lenient()`?

**Bài N — refactor.** Một service được refactor từ việc tạo `CheckoutReceipt` trực tiếp sang gọi mapper nhưng dữ liệu đầu ra không đổi. Loại assertion nào nên tiếp tục xanh, và loại verify nào dễ vỡ?

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | Chỉ test hành vi do Mockito stub; thiếu SUT thật |
| B | Method checkout thật không được chạy |
| C | Assert `3_750L`; mutant quên nhân trả 1.250 |
| D | Gọi `service.checkout(...)` để SUT tạo invocation |
| E | Stub tạo điều kiện, verify kiểm tra hợp đồng amount/currency |
| F | `assertThrows` trên SUT và `verifyNoInteractions`; không cần stub |
| G | Assert exception và cấm tương tác với payment/publisher |
| H | `assertThrows` phải chạy SUT; verify publisher không bị gọi |
| I | Sai orderId, amount, currency; verify literal/`eq` theo hợp đồng |
| J | Cấu hình fixture rồi chạy SUT thật trước khi capture |
| K | Delegation là trách nhiệm quan sát được của handler |
| L | Sai tổng, sai currency, sai order, không publish; assert/verify phù hợp |
| M | Stub thừa che mục tiêu, lenient làm mất tín hiệu |
| N | Output equality vẫn xanh; verify helper/constructor không cần thiết dễ vỡ |

## 24. Checklist chất lượng trước khi merge

- [ ] SUT trong test là object thật, không phải mock của chính method đang kiểm thử.
- [ ] Test có bước **Act gọi SUT**; không chỉ gọi mock trong Assert.
- [ ] Các stub chỉ thiết lập điều kiện đầu vào của nhánh được kiểm thử.
- [ ] Expected được suy từ yêu cầu nghiệp vụ, không chỉ copy `thenReturn`.
- [ ] Có ít nhất một assertion có thể phát hiện sai lệch hành vi SUT.
- [ ] Dữ liệu test phân biệt code đúng với những mutant có khả năng xảy ra.
- [ ] Assertion chính quan sát output/state hoặc side effect thuộc hợp đồng.
- [ ] `verify` chỉ kiểm tra lời gọi **do SUT tạo ra**, không phải do test gọi trực tiếp.
- [ ] Không mock value object/record/collection JDK nếu dùng object thật đơn giản hơn.
- [ ] Matcher đủ chặt cho orderId, amount, currency hoặc field nghiệp vụ quan trọng.
- [ ] Không dùng `same` nếu chỉ cần equality theo giá trị.
- [ ] Captor chỉ được dùng sau khi SUT thực sự tạo invocation.
- [ ] Test nhánh lỗi kiểm tra side effect **không được xảy ra**.
- [ ] Không stub dependency mà nhánh validation không bao giờ gọi.
- [ ] Tôi hiểu strict stubbing và coverage không thay thế oracle.
- [ ] Tôi không verify các helper, getter hoặc số lần gọi không thuộc hợp đồng.
- [ ] Test vẫn xanh sau refactor hợp lệ về implementation.
- [ ] Một thay đổi sai rõ ràng trong business logic sẽ làm ít nhất một test đỏ.
- [ ] Nếu class chỉ delegating, interaction verification đã kiểm tra đúng delegation.
- [ ] Mỗi test có tên mô tả điều được assert, không chỉ mô tả stub đã chuẩn bị.

### Tài liệu tham khảo

- [Mockito — Official documentation và ví dụ](https://site.mockito.org/)
- [Mockito API — Stubbing, verification, argument matchers](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito API — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html)

---

**Ghi nhớ:** **Stub là cách dàn dựng điều kiện, không phải bằng chứng nghiệp vụ.** Một test chỉ xác nhận mock trả giá trị đã khai báo hoặc verify lời gọi do chính test tạo ra có thể xanh mãi mà không bảo vệ một dòng logic production nào. Hãy chạy **SUT thật**, chọn expected từ hợp đồng độc lập, assert kết quả/trạng thái và verify những tác dụng phụ quan trọng. Test có giá trị là test sẽ đỏ khi nghiệp vụ sai, nhưng vẫn xanh khi implementation được refactor hợp lệ.
