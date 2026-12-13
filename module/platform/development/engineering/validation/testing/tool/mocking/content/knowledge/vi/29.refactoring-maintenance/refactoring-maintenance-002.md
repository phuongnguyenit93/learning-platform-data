# Tách helper, fixture và builder theo trách nhiệm

## 1. Vì sao tái cấu trúc test cũng cần nguyên tắc thiết kế?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor` và lựa chọn mock, stub, fake hoặc spy. Khi số lượng bài test tăng, vấn đề mới xuất hiện: cùng một bộ dựng dữ liệu, cách tạo mock và các câu lệnh assertion được sao chép giữa nhiều test.

Người viết thường phản ứng bằng cách đưa mọi thứ vào một phương thức `setupEverything()` hoặc một class `TestHelper`. Test trở nên ngắn nhưng khó hiểu: người đọc không biết đầu vào nào được chọn, mock nào được stub, điều gì thực sự được assert và vì sao một chỉnh sửa ở helper làm hàng chục test thất bại.

Chủ đề của chương **Tái cấu trúc và bảo trì** là **tách helper, fixture và builder theo trách nhiệm**, thay vì gom tất cả thành một “hộp đen”.

- **Fixture** sở hữu việc tạo và nối các đối tượng tham gia một kịch bản kiểm thử: SUT thật, mock/fake dependency và resource theo vòng đời test.
- **Builder** tạo **dữ liệu đầu vào/expected object** rõ ràng, nhất quán và có thể tùy biến; không thực thi nghiệp vụ hoặc verify mock.
- **Helper** đóng gói thao tác hỗ trợ lặp lại, thường là một assertion hoặc bước điều khiển có tên mô tả mục đích; không bí mật quyết định toàn bộ kịch bản.

Mục tiêu không phải ít dòng code nhất. Mục tiêu là **test đọc được như một đặc tả hành vi, độc lập và dễ thay đổi khi implementation được refactor**.

### Sau bài học, bạn có thể

1. Nhận biết trùng lặp nào đáng trừu tượng hóa và trùng lặp nào giúp test rõ hơn.
2. Dùng một fixture nhỏ để nối SUT thật với Mockito mocks theo từng test.
3. Xây test-data builder với default hợp lệ nhưng cho phép tạo input không hợp lệ.
4. Viết assertion helper có tên và tham số thể hiện rõ hợp đồng.
5. Giữ stubbing và verification tại nơi người đọc có thể thấy nguyên nhân – kết quả.
6. Tránh mutable fixture dùng chung, hidden stubbing, reset mock và builder giữ state giữa các test.
7. Refactor test theo từng bước mà vẫn giữ oracle nghiệp vụ độc lập.
8. Kết hợp `MockitoExtension`, `@BeforeEach`, `ArgumentCaptor`, matcher và parameterized test có chủ đích.

> Ví dụ sử dụng **Java 17, JUnit Jupiter và Mockito 5.x**. Code domain trong `src/main/java` là object thật; fixture, builder và assertion helper thuộc `src/test/java`. Đặt các class minh họa trong cùng package `example.maintenance` hoặc bổ sung import phù hợp nếu tổ chức theo package khác.

## 2. Ba công cụ giải quyết ba loại lặp lại khác nhau

| Loại lặp lại | Trách nhiệm đúng | Ví dụ | Điều không nên làm |
| --- | --- | --- | --- |
| Dựng SUT và nối nhiều dependency | **Fixture** | `new CheckoutFixture(catalog, payments, publisher)` | Tự stub mọi nhánh hoặc assert thay test |
| Tạo nhiều request có cấu trúc giống nhau | **Builder** | `aValidRequest().withQuantity(3).build()` | Gọi repository, thanh toán hoặc mock |
| Lặp sáu assertion trên một payload | **Assertion helper** | `assertReceiptContent(expected, actual)` | Tự tạo expected từ actual |
| Đợi một job hoàn tất trong nhiều test | **Synchronization helper** nếu thực sự cần | `awaitCompleted(future)` | Dùng `Thread.sleep` hoặc bỏ qua lỗi |
| Chuẩn bị một response riêng cho một test | **Stubbing trong Arrange**, hoặc helper đặt tên rõ | `when(catalog.findQuote(...)).thenReturn(...)` | Stub ngầm trong constructor của fixture |
| Verify một interaction thuộc hợp đồng | **Trong test**, hoặc helper tên rõ khi lặp thực sự | `verify(payments).charge(...)` | Một helper `assertEverything()` che mọi verification |

Phân biệt bằng một câu hỏi thực dụng:

- “Ai tham gia test này?” → fixture.
- “Request/DTO này có những giá trị gì?” → builder.
- “Kết quả này có thỏa hợp đồng nào?” → assertion/helper.
- “Dependency phải trả gì để đưa SUT vào nhánh cần thử?” → stubbing, thường ngay tại test.

~~~mermaid
flowchart TD
    Test["JUnit test: mô tả kịch bản"] --> Fixture["Fixture: tạo SUT và nối dependency"]
    Test --> Builder["Builder: dựng input/expected data"]
    Test --> Given["Arrange: stubbing rõ ràng"]
    Fixture --> SUT["SUT thật"]
    Given --> Mocks["Mockito mocks"]
    SUT --> Mocks
    Test --> Act["Act: gọi hành vi SUT"]
    Act --> SUT
    Test --> Assert["Assert: output, state, interaction"]
    Assert --> Helper["Assertion helper: diễn đạt quy tắc lặp lại"]
~~~

Một class có thể nhỏ hơn nhiều so với tên gọi. Không nhất thiết dự án nào cũng cần cả ba loại; nếu chỉ có một test dùng một record, gọi constructor trực tiếp thường là lựa chọn tốt nhất.

## 3. Ví dụ xuyên suốt: checkout và ba collaborator

Ta dùng một service thật có ba ranh giới:

- `CatalogPort` cung cấp đơn giá.
- `PaymentPort` nhận lệnh thanh toán với số tiền/tệ đúng.
- `ReceiptPublisher` nhận biên nhận sau khi thanh toán thành công.

Yêu cầu nghiệp vụ:

1. Từ chối request thiếu mã khách, SKU hoặc số lượng dương.
2. Hỏi catalog và từ chối quote trống/không hợp lệ.
3. Tính tổng bằng phép nhân chính xác, có phát hiện overflow.
4. Chỉ gọi payment với **đúng customerId, tổng tiền và currency**.
5. Chỉ publish receipt sau khi payment thành công.
6. Nếu input/catalog/payment lỗi, không publish receipt.

Đó là **oracle độc lập** cho các test. Chúng ta sẽ dùng fixture, builder và helper để làm test ngắn hơn mà không che các điều cần bảo vệ.

### Các record dữ liệu thật

~~~java
package example.maintenance;

record CheckoutRequest(
    String customerId,
    String sku,
    int quantity
) {}

record PriceQuote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record CheckoutReceipt(
    String customerId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Record có equality theo giá trị; thường không cần mock các DTO này. Một record thật cũng thích hợp làm expected khi `verify(publisher).publish(expectedReceipt)` vì Mockito dùng `equals` để so sánh đối số, trừ khi chỉ định matcher khác.

### Ba port

~~~java
package example.maintenance;

interface CatalogPort {
    PriceQuote findQuote(String sku);
}

interface PaymentPort {
    String charge(
        String customerId,
        long totalCents,
        String currency
    );
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}
~~~

Trong bài unit test, port là mock; service và các record vẫn thật.

## 4. Production code không thay đổi theo test helper

Ta định nghĩa class domain đơn giản:

~~~java
package example.maintenance;

final class ProductUnavailableException
        extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Quote unavailable: " + sku);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String customerId) {
        super("Payment declined: " + customerId);
    }
}
~~~

SUT:

~~~java
package example.maintenance;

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
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        PriceQuote quote = catalog.findQuote(request.sku());
        if (quote == null
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new ProductUnavailableException(
                request.sku()
            );
        }

        long total = Math.multiplyExact(
            quote.unitPriceCents(),
            request.quantity()
        );

        String paymentReference = payments.charge(
            request.customerId(), total, quote.currency()
        );

        CheckoutReceipt receipt = new CheckoutReceipt(
            request.customerId(),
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

Service này không phụ thuộc vào fixture, builder hoặc assertion helper. Các công cụ hỗ trợ test **không phải một phần của API production**.

Giả định kịch bản: `PaymentPort.charge` trả payment reference khi thành công và ném `PaymentDeclinedException` khi từ chối. Với thanh toán thật, timeout có thể tạo trạng thái chưa chắc chắn; idempotency/compensation cần thiết kế riêng, không nên dùng test double để ngụy tạo bảo đảm giao dịch.

## 5. Test trực tiếp: chuẩn rõ ràng trước khi refactor

Đây là test đơn lẻ hoàn toàn có ý nghĩa dù hơi dài:

~~~java
package example.maintenance;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class CheckoutWithoutHelpersTest {
    @Test
    void chargesThreeBooksAndPublishesReceipt() {
        CatalogPort catalog = mock(CatalogPort.class);
        PaymentPort payments = mock(PaymentPort.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        CheckoutService service =
            new CheckoutService(catalog, payments, publisher);

        CheckoutRequest input =
            new CheckoutRequest("BUYER-7", "SKU-BOOK", 3);

        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge("BUYER-7", 3_750L, "VND"))
            .thenReturn("PAY-101");

        CheckoutReceipt actual = service.checkout(input);

        CheckoutReceipt expected = new CheckoutReceipt(
            "BUYER-7", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        assertEquals(expected, actual);
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "BUYER-7", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

**Đừng vội refactor một test dễ đọc chỉ vì có nhiều dòng.** Test trên rất rõ:

- Đâu là SUT thật.
- Mock nào trả dữ liệu gì.
- Đầu vào là gì.
- Số tiền mong đợi được tính theo yêu cầu nghiệp vụ, không lấy từ chính SUT.
- Interaction nào thuộc hợp đồng.

Khi có mười bài test cùng lặp lại ba lệnh tạo mock, constructor service và sáu dòng kiểm tra receipt, lúc đó mới có đủ tín hiệu để tách hỗ trợ.

## 6. Tách nhầm: một “god helper” làm hết mọi việc

Phản ví dụ:

~~~java
final class BadCheckoutHelper {
    static void happyPathAndAssertEverything() {
        CatalogPort catalog = mock(CatalogPort.class);
        PaymentPort payments = mock(PaymentPort.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        when(catalog.findQuote(anyString()))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge(
            anyString(), anyLong(), anyString()
        )).thenReturn("PAY-101");

        CheckoutService service =
            new CheckoutService(catalog, payments, publisher);

        CheckoutReceipt receipt = service.checkout(
            new CheckoutRequest("BUYER-7", "SKU-BOOK", 3)
        );

        assertEquals(3_750L, receipt.totalCents());
        verify(publisher).publish(any(CheckoutReceipt.class));
    }
}
~~~

Test gọi `BadCheckoutHelper.happyPathAndAssertEverything()` có thể ngắn chỉ một dòng, nhưng đó là một **hộp đen**:

- Đầu vào cố định bị giấu.
- Mock nào được stub và matcher mạnh/yếu thế nào bị giấu.
- Test không kiểm soát được nhánh lỗi hoặc đổi SKU/quantity.
- Assertion chưa kiểm tra amount/currency thực sự gửi tới payment.
- Không rõ khác biệt giữa fixture, data setup và oracle.

Helper chỉ “tái cấu trúc” bề mặt nhưng làm mất khả năng review. Không đưa code mẫu này vào suite; nó là anti-pattern.

## 7. Fixture: ai tạo mock và ai sở hữu SUT?

Một fixture tốt thường trả lời: **test này có những collaborator nào và SUT được nối vào chúng ra sao?**

Ví dụ helper class trong `src/test/java/example/maintenance/CheckoutFixture.java`:

~~~java
package example.maintenance;

final class CheckoutFixture {
    final CatalogPort catalog;
    final PaymentPort payments;
    final ReceiptPublisher publisher;
    final CheckoutService sut;

    CheckoutFixture(
        CatalogPort catalog,
        PaymentPort payments,
        ReceiptPublisher publisher
    ) {
        this.catalog = catalog;
        this.payments = payments;
        this.publisher = publisher;
        this.sut = new CheckoutService(
            catalog, payments, publisher
        );
    }
}
~~~

Fixture **không** tự động stub catalog giá 1.250, không tự làm payment thành công, không gọi `service.checkout`, và không verify gì cả. Nó chỉ nối dependency để người đọc thấy SUT thật đang được kiểm thử.

### Fixture đi cùng MockitoExtension

~~~java
package example.maintenance;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutWithFixtureTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = new CheckoutFixture(
            catalog, payments, publisher
        );
    }

    // Các @Test tiếp theo dùng fixture.sut
    // và tự khai báo stubbing/verification riêng.
}
~~~

`MockitoExtension` tạo mock cho mỗi test theo vòng đời mặc định `PER_METHOD` của JUnit Jupiter. Test truyền chúng vào fixture; fixture không tự tạo một bộ mock thứ hai gây nhầm instance.

**Điểm kiểm soát:** nếu `@Mock` do extension quản lý, tránh đồng thời gọi `mock(...)` trong fixture để tạo một mock khác với cùng vai trò. SUT có thể dùng mock A trong khi test stub mock B, dẫn tới “Wanted but not invoked” hoặc return mặc định.

### Khi fixture là một factory sẽ rõ hơn

Nếu cấu trúc chỉ có một dòng constructor service, dùng trực tiếp `new CheckoutService(...)` trong `@BeforeEach` có thể còn rõ hơn việc tạo class `CheckoutFixture`. Fixture là một lựa chọn có điều kiện, không phải quy tắc bắt buộc.

## 8. Builder: dữ liệu test có tên và default hợp lệ

Nhiều test cần `CheckoutRequest` với các giá trị mặc định giống nhau. Đặt constructor dài ở mọi test có thể gây lặp khi schema thêm field. Test-data builder giúp tập trung default và tùy chỉnh những field quan trọng.

~~~java
package example.maintenance;

final class CheckoutRequestBuilder {
    private String customerId = "BUYER-7";
    private String sku = "SKU-BOOK";
    private int quantity = 3;

    private CheckoutRequestBuilder() {}

    static CheckoutRequestBuilder aValidRequest() {
        return new CheckoutRequestBuilder();
    }

    CheckoutRequestBuilder withCustomerId(String value) {
        this.customerId = value;
        return this;
    }

    CheckoutRequestBuilder withSku(String value) {
        this.sku = value;
        return this;
    }

    CheckoutRequestBuilder withQuantity(int value) {
        this.quantity = value;
        return this;
    }

    CheckoutRequest build() {
        return new CheckoutRequest(
            customerId, sku, quantity
        );
    }
}
~~~

Cách dùng:

~~~java
import static example.maintenance.CheckoutRequestBuilder.aValidRequest;

CheckoutRequest valid = aValidRequest().build();

CheckoutRequest threeBooks = aValidRequest()
    .withSku("SKU-BOOK")
    .withQuantity(3)
    .build();

CheckoutRequest invalidQuantity = aValidRequest()
    .withQuantity(0)
    .build();
~~~

Các đặc điểm quan trọng:

1. `aValidRequest()` luôn tạo **builder mới**, không trả singleton dùng chung.
2. Default được ghi ở một nơi, phù hợp khi test không quan tâm field đó.
3. `withQuantity(0)` cố ý cho phép tạo input sai để test validation.
4. `build()` trả record thật và không gọi dependency.
5. Builder không chứa `when/thenReturn/verify/assertEquals`.

### Builder có nên tự validate dữ liệu?

Một test-data builder phải cho phép tạo case biên có chủ đích. Nếu `build()` tự ném lỗi với quantity 0, test sẽ không thể kiểm tra `CheckoutService.checkout` xử lý input không hợp lệ, vì test thất bại trước khi chạy SUT.

Nếu domain record tự validate ở constructor production, cần chọn đúng ranh giới đang test: kiểm tra validation của record ở test riêng; trong test service, dùng dữ liệu hợp lệ hoặc một đường tạo object testable đúng thiết kế. Không nên vô hiệu hóa invariant production chỉ để builder tiện hơn.

## 9. Phân biệt builder với Object Mother, factory và fixture

Một object mother/factory đơn giản cũng có thể đủ:

~~~java
final class Requests {
    private Requests() {}

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "BUYER-7", "SKU-BOOK", 3
        );
    }

    static CheckoutRequest withQuantity(int quantity) {
        return new CheckoutRequest(
            "BUYER-7", "SKU-BOOK", quantity
        );
    }
}
~~~

So sánh:

| Kỹ thuật | Điểm mạnh | Khi nào dùng |
| --- | --- | --- |
| Gọi constructor record | Rõ ràng nhất, ít abstraction | 2–4 field, không lặp quá nhiều |
| Factory/Object Mother | Tên dữ liệu giàu ý nghĩa | Vài mẫu lặp lại ổn định |
| Test-data builder | Dễ thay đổi nhiều field và case biên | DTO có nhiều field, nhiều test tùy biến |
| Fixture | Quản lý collaborator và SUT | Nhiều test cùng wiring/lifecycle |
| Assertion helper | Kiểm tra một quy tắc lặp lại | Assertion nhiều field hoặc resource protocol |

Một `OrderBuilder` tạo đơn hàng không nên tự cấp mock repository. Một fixture không nên có hai mươi phương thức `withSku`, `withQuantity` như data builder. Giữ ranh giới là chìa khóa giúp test support code dễ bảo trì.

## 10. Helper: diễn đạt assertion, không điều khiển toàn bộ test

Giả sử nhiều test cần kiểm tra sáu field receipt và muốn thông báo lỗi chi tiết. Ta có thể viết một assertion helper:

~~~java
package example.maintenance;

import static org.junit.jupiter.api.Assertions.*;

final class ReceiptAssertions {
    private ReceiptAssertions() {}

    static void assertReceiptContent(
        CheckoutReceipt expected,
        CheckoutReceipt actual
    ) {
        assertNotNull(actual, "receipt must exist");
        assertAll("receipt content",
            () -> assertEquals(
                expected.customerId(),
                actual.customerId(),
                "customerId"
            ),
            () -> assertEquals(
                expected.sku(),
                actual.sku(),
                "sku"
            ),
            () -> assertEquals(
                expected.quantity(),
                actual.quantity(),
                "quantity"
            ),
            () -> assertEquals(
                expected.totalCents(),
                actual.totalCents(),
                "totalCents"
            ),
            () -> assertEquals(
                expected.currency(),
                actual.currency(),
                "currency"
            ),
            () -> assertEquals(
                expected.paymentReference(),
                actual.paymentReference(),
                "paymentReference"
            )
        );
    }
}
~~~

Helper này **chỉ assert nội dung** của hai receipt. Nó:

- Không tạo mock.
- Không tự stub payment.
- Không gọi SUT.
- Không dựng expected từ actual.
- Không kiểm tra các helper method nội bộ của production.
- Được gọi khi test đã có `expected` độc lập từ yêu cầu nghiệp vụ.

Cách dùng:

~~~java
CheckoutReceipt expected = new CheckoutReceipt(
    "BUYER-7", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
);

ReceiptAssertions.assertReceiptContent(
    expected, actual
);
~~~

**Đừng tạo helper nếu `assertEquals(expected, actual)` đã đủ.** Record có `equals` theo giá trị; ở nhiều test, một assertion sẽ rõ hơn sáu assertion nằm trong class khác. Tách helper có ý nghĩa khi pattern thật sự được lặp lại và thông báo lỗi chuyên biệt giúp giảm thời gian chẩn đoán.

## 11. Test sau refactor: Arrange, Act, Assert vẫn nhìn thấy được

Ví dụ hoàn chỉnh dùng **fixture + builder + assertion helper** theo đúng trách nhiệm. Giữ các class `CheckoutFixture`, `CheckoutRequestBuilder` và `ReceiptAssertions` như trên trong test source.

~~~java
package example.maintenance;

import static example.maintenance.CheckoutRequestBuilder.aValidRequest;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutRefactoredTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutFixture fixture;

    @BeforeEach
    void setUp() {
        fixture = new CheckoutFixture(
            catalog, payments, publisher
        );
    }

    @Test
    void chargesComputedTotalAndPublishesReceipt() {
        CheckoutRequest request = aValidRequest()
            .withSku("SKU-BOOK")
            .withQuantity(3)
            .build();

        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new PriceQuote(
                "SKU-BOOK", 1_250L, "VND"
            ));
        when(payments.charge(
            "BUYER-7", 3_750L, "VND"
        )).thenReturn("PAY-101");

        CheckoutReceipt actual =
            fixture.sut.checkout(request);

        CheckoutReceipt expected = new CheckoutReceipt(
            "BUYER-7", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        ReceiptAssertions.assertReceiptContent(
            expected, actual
        );
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "BUYER-7", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

Ba bước vẫn hiện rõ:

- **Arrange:** builder cho request, stubbing hai port.
- **Act:** gọi `fixture.sut.checkout(request)` một lần.
- **Assert:** so sánh receipt và verify những side effect quan trọng.

Test không phụ thuộc identity của `CheckoutReceipt`; record có equality theo giá trị. Nếu service đổi từ constructor trực tiếp sang mapper mà payload không đổi, test vẫn nên xanh.

## 12. Fixture không được giấu stubbing quan trọng

Ví dụ dễ gây vấn đề:

~~~java
final class TooCleverFixture {
    // Phản ví dụ: constructor tự tạo mọi mock,
    // stub mọi thứ và âm thầm chọn nhánh thành công.
    TooCleverFixture() {
        // when(catalog.findQuote(anyString()))
        //     .thenReturn(...);
        // when(payments.charge(...))
        //     .thenReturn(...);
    }
}
~~~

Nếu fixture luôn stub payment thành công, một test muốn payment thất bại phải **override stub ngầm**. Với Mockito strict stubbing, stub cũ không dùng có thể tạo cảnh báo hoặc khiến việc đọc test khó hơn.

Quy tắc thực hành:

- **Wiring mặc định** có thể nằm trong fixture.
- **Stubbing gắn với điều kiện kịch bản** nên nằm trong chính test.
- Chỉ trừu tượng hóa stubbing khi một pattern đủ lặp lại và helper có tên tiết lộ hành vi, chẳng hạn `givenCatalogHasPrice(...)`.
- Không tạo `givenEverythingWorks()` khiến người đọc phải lần vào helper mới hiểu test.
- Không tự verify trong `@AfterEach` hoặc destructor fixture theo cách áp dụng cho mọi kịch bản, vì nhánh lỗi có thể cố ý không gọi dependency.

### Helper stubbing có thể chấp nhận được

Nếu nhiều test lặp lại cùng mẫu quote, một helper tên rõ có thể phù hợp:

~~~java
static void givenCatalogPrice(
    CatalogPort catalog,
    String sku,
    long cents,
    String currency
) {
    when(catalog.findQuote(sku))
        .thenReturn(new PriceQuote(
            sku, cents, currency
        ));
}
~~~

Lời gọi tại test:

~~~java
givenCatalogPrice(catalog, "SKU-BOOK", 1_250L, "VND");
~~~

Người đọc vẫn thấy SKU, giá và currency. Helper không chọn thêm payment outcome hoặc publish. Tuy nhiên, nếu chỉ một hoặc hai test dùng pattern, inline `when(...).thenReturn(...)` thường tốt hơn.

## 13. Test validation: builder cho input sai, fixture không stub

Một lợi ích rõ của việc tách trách nhiệm là test nhánh input invalid không bị fixture tự tạo stub vô ích.

~~~java
@Test
void zeroQuantityNeverCallsDependencies() {
    CheckoutRequest invalid = aValidRequest()
        .withQuantity(0)
        .build();

    assertThrows(
        IllegalArgumentException.class,
        () -> fixture.sut.checkout(invalid)
    );

    verifyNoInteractions(
        catalog, payments, publisher
    );
}
~~~

Đoạn này cần static import `org.junit.jupiter.api.Assertions.assertThrows` và `org.mockito.Mockito.verifyNoInteractions`, hoặc static imports đầy đủ trong class test.

Không stub catalog vì validation đúng phải dừng **trước** khi truy cập catalog. Nếu helper setup tự `when(catalog.findQuote(...))` cho mọi test, test này sẽ chứa một stub không dùng và làm mục tiêu khó hiểu.

Builder cho quantity 0 còn làm rõ khác biệt giữa **tạo dữ liệu sai có chủ đích** và **xác minh SUT phải từ chối**.

## 14. Test không có quote: không cần stub trả null

Theo mặc định, một Mockito mock chưa stub trả `null` cho method trả object thông thường. Nếu hợp đồng `CatalogPort.findQuote` dùng `null` biểu thị không có giá, test có thể dùng trực tiếp hành vi mặc định:

~~~java
@Test
void missingQuoteNeverChargesOrPublishes() {
    CheckoutRequest request = aValidRequest()
        .withSku("SKU-MISSING")
        .build();

    assertThrows(
        ProductUnavailableException.class,
        () -> fixture.sut.checkout(request)
    );

    verify(catalog).findQuote("SKU-MISSING");
    verifyNoInteractions(payments, publisher);
}
~~~

Khi đọc test, ý định “catalog không có quote” có thể chưa đủ nổi bật. Có thể viết một dòng comment hoặc stub rõ `when(catalog.findQuote("SKU-MISSING")).thenReturn(null)` để biểu đạt kịch bản. Tuy nhiên, đừng biến nó thành `givenCatalogMissingAnything()` với nhiều side effect ngầm.

**Ưu tiên sự rõ ràng hơn số dòng**, và nhất quán với quy tắc strict stubbing trong nhóm. Nếu port production dùng `Optional<PriceQuote>`, dùng `Optional.empty()` thật làm dữ liệu và test SUT xử lý nó.

## 15. Test payment thất bại: builder không mang trách nhiệm mock

~~~java
@Test
void declinedPaymentNeverPublishesReceipt() {
    CheckoutRequest request = aValidRequest()
        .withQuantity(2)
        .build();

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", 1_250L, "VND"
        ));
    when(payments.charge(
        "BUYER-7", 2_500L, "VND"
    )).thenThrow(
        new PaymentDeclinedException("BUYER-7")
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> fixture.sut.checkout(request)
    );

    verify(payments).charge(
        "BUYER-7", 2_500L, "VND"
    );
    verifyNoInteractions(publisher);
}
~~~

Test vừa kiểm tra phép tính và tham số payment ở nhánh lỗi, vừa bảo vệ quy tắc không phát biên nhận khi thanh toán thất bại.

Nếu builder âm thầm stub gateway hoặc fixture mặc định payment thành công, test này phải chống lại trạng thái ẩn. Builder chỉ tạo request `quantity = 2`; chính test quyết định gateway ném gì.

**Đừng test bằng cách chỉ gọi `payments.charge(...)` trong `assertThrows`**. Khi đó test chỉ xác nhận `thenThrow`, không chạy `CheckoutService` thật.

## 16. Case số học tràn: helper không được che oracle

SUT dùng `Math.multiplyExact` để nhận biết overflow. Ta nên kiểm tra hành vi này độc lập:

~~~java
@Test
void overflowingAmountDoesNotChargeCustomer() {
    CheckoutRequest request = aValidRequest()
        .withQuantity(3)
        .build();

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", Long.MAX_VALUE, "VND"
        ));

    assertThrows(
        ArithmeticException.class,
        () -> fixture.sut.checkout(request)
    );

    verifyNoInteractions(payments, publisher);
}
~~~

Nếu `PriceQuote` có unit price lớn nhất của `long`, nhân với 3 sẽ overflow. Test mong chờ exception và không có side effect. Không nên viết một helper `assertTotalIsCorrect()` mà tự tính expected bằng chính `Math.multiplyExact` hoặc helper production để rồi kiểm tra lại cùng thuật toán.

Với case số tiền thông thường, expected `3_750L` được chọn độc lập từ yêu cầu. Với case overflow, oracle là **không được charge/publish và báo lỗi số học**, không phải một giá trị total bất kỳ.

## 17. ArgumentCaptor: helper chỉ nên lộ hợp đồng quan sát

Đôi khi receipt là object phức tạp và muốn xem nhiều field bằng captor:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);

CheckoutReceipt returned = fixture.sut.checkout(
    aValidRequest().build()
);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
ReceiptAssertions.assertReceiptContent(
    returned, sent
);
~~~

Đoạn trên giả định test đã stub catalog/payment như mục 11; nó kiểm tra biên nhận publish khớp kết quả trả về, nhưng **chưa thay thế** assertion độc lập về số tiền. Để test mạnh, vẫn cần expected từ hợp đồng như `3_750L` và payment verification.

Một helper có thể gói việc capture khi nhiều test cần nó:

~~~java
final class ReceiptCapture {
    static CheckoutReceipt captureOnePublishedReceipt(
        ReceiptPublisher publisher
    ) {
        ArgumentCaptor<CheckoutReceipt> captor =
            ArgumentCaptor.forClass(CheckoutReceipt.class);
        verify(publisher).publish(captor.capture());
        return captor.getValue();
    }
}
~~~

Tên `captureOnePublishedReceipt` đã cho biết helper **verify một lần**. Nếu helper gọi `verifyNoMoreInteractions` hoặc tự kiểm tra số tiền nhưng tên không nói rõ, nó che hợp đồng và dễ khiến test thất bại khó hiểu.

Với record đơn giản, một dòng `verify(publisher).publish(expected)` thường tốt hơn helper/captor.

## 18. Fixture, @BeforeEach, @InjectMocks: chọn cách nối phụ thuộc

Có nhiều cách dựng SUT. Không cần áp dụng tất cả:

| Phương án | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| Constructor ngay trong test | Mọi dependency hiện rõ | Lặp khi nhiều test |
| `@BeforeEach` tạo SUT | Ít code lặp, dễ đọc | Tránh stub mặc định cho mọi case |
| Fixture class nhận mock từ test | Có tên cho nhóm wiring phức tạp | Chỉ nên dùng khi đáng công thêm abstraction |
| `@InjectMocks` | Mockito hỗ trợ thử inject mock vào SUT | Cách inject có thể ít tường minh; không tự chứng minh wiring nghiệp vụ |
| Fixture tự tạo `mock(...)` | Độc lập với extension, dễ dùng local | Phải dùng **đúng instance** để stub và verify |

Ví dụ tối giản không cần fixture class:

~~~java
@ExtendWith(MockitoExtension.class)
class SimpleCheckoutTest {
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
}
~~~

Nếu chỉ có ba dependency và constructor ổn định, cách này có thể là lựa chọn đơn giản nhất. Đừng cố tạo thêm `CheckoutFixture` chỉ vì bài học có tên fixture.

### Khi không dùng MockitoExtension

Có thể có fixture tự tạo mock:

~~~java
final class LocalCheckoutFixture {
    final CatalogPort catalog = mock(CatalogPort.class);
    final PaymentPort payments = mock(PaymentPort.class);
    final ReceiptPublisher publisher =
        mock(ReceiptPublisher.class);

    final CheckoutService sut = new CheckoutService(
        catalog, payments, publisher
    );
}
~~~

Mỗi test phải tạo `new LocalCheckoutFixture()` riêng. Không tạo `static final LocalCheckoutFixture SHARED`. Nếu muốn strict stubbing và quản lý phiên Mockito qua extension, dùng `@Mock` rồi truyền vào fixture như mục 7.

## 19. @BeforeEach chỉ tạo nền chung, không áp một câu chuyện lên mọi test

`@BeforeEach` rất phù hợp để cấp SUT và mock. Nhưng nếu viết:

~~~java
@BeforeEach
void setUp() {
    fixture = new CheckoutFixture(
        catalog, payments, publisher
    );

    when(catalog.findQuote(anyString()))
        .thenReturn(new PriceQuote(
            "SKU-BOOK", 1_250L, "VND"
        ));
    when(payments.charge(
        anyString(), anyLong(), anyString()
    )).thenReturn("PAY-101");
}
~~~

thì mọi test, kể cả validation, đều được stub hai collaborator dù nhánh của chúng không gọi các mock này. Với Mockito strict stubbing, điều đó có thể tạo `UnnecessaryStubbingException`. Quan trọng hơn, test khó thấy từng kịch bản đang được điều khiển bằng dữ liệu gì.

Lựa chọn tốt:

~~~java
@BeforeEach
void setUp() {
    fixture = new CheckoutFixture(
        catalog, payments, publisher
    );
}

// Mỗi @Test tự stub đúng nhánh của mình.
~~~

Nếu nhiều test thực sự có cùng phần Arrange, dùng helper `givenCatalogPrice(...)` có tên rõ hoặc một nested test class mô tả context; đừng mặc định một “happy path” cho cả test suite.

## 20. Builder và object mutable: lỗi rò rỉ giữa các test

Builder trong mục 8 có field mutable để hỗ trợ chaining, nhưng `build()` trả record bất biến và `aValidRequest()` tạo builder mới. Đây là hai quyết định quan trọng.

**Phản ví dụ:**

~~~java
static final CheckoutRequestBuilder SHARED =
    CheckoutRequestBuilder.aValidRequest();

@Test
void testA() {
    CheckoutRequest a = SHARED
        .withQuantity(0)
        .build();
}

@Test
void testB() {
    CheckoutRequest b = SHARED.build();
    // Có thể mang quantity = 0 từ testA.
}
~~~

Test B có thể phụ thuộc thứ tự chạy test A; khi bật parallel, vấn đề còn khó chẩn đoán hơn.

**Đúng:**

~~~java
@Test
void testA() {
    CheckoutRequest a = aValidRequest()
        .withQuantity(0)
        .build();
}

@Test
void testB() {
    CheckoutRequest b = aValidRequest().build();
}
~~~

Cả hai builder mới, không có state dùng chung. Cũng tránh một `List`/`Map` mutable được trả từ builder rồi chia sẻ qua các test. Nếu record có collection, nên tạo bản sao bất biến khi hợp đồng yêu cầu:

~~~java
List<String> tags = List.copyOf(inputTags);
~~~

Không ép mọi object phải immutable trong production; mục tiêu ở đây là fixture/test data có vòng đời rõ ràng và không rò rỉ state ngoài ý muốn.

## 21. Builder default: chọn giá trị giúp lộ bug chứ không che bug

Default hợp lệ là tiện lợi, nhưng có thể vô tình làm test yếu.

Ví dụ chọn `quantity = 1` làm default cho mọi kịch bản tính tiền. Nếu service bị lỗi quên nhân số lượng, test vẫn pass vì `unitPrice × 1 = unitPrice`.

Builder trong bài cố ý dùng `quantity = 3` để các bài test happy path có khả năng phát hiện lỗi này. Khi quantity quan trọng với tên test, gọi `withQuantity(3)` ở ngay test giúp reviewer nhìn thấy yêu cầu.

| Giá trị | Default nên làm gì? | Khi nào ghi tường minh trong test? |
| --- | --- | --- |
| Customer ID | Giá trị cố định, hợp lệ | Khi test identity hoặc authorization |
| SKU | Một SKU quen thuộc | Khi test lookup/routing |
| Quantity | Hợp lệ và có sức phân biệt | Khi test phép nhân, validation, limit |
| Currency | Nếu nằm trong quote builder, dùng mã hợp lệ | Khi test conversion/mapping |
| Timestamps | Cố định qua `Clock` | Khi test expiry/order |
| Random ID | Không tạo ngẫu nhiên ngầm | Khi test idempotency/correlation |

Không lấy expected bằng cách gọi lại builder của actual nếu cả hai đi qua cùng một helper có lỗi. Test vẫn cần oracle độc lập: ba món giá 1.250 phải charge 3.750 VND.

## 22. Trừu tượng hóa assertion không được biến expected thành bản sao actual

**Phản ví dụ nguy hiểm:**

~~~java
static void assertReceiptLooksValid(CheckoutReceipt actual) {
    CheckoutReceipt expected = new CheckoutReceipt(
        actual.customerId(),
        actual.sku(),
        actual.quantity(),
        actual.totalCents(),
        actual.currency(),
        actual.paymentReference()
    );
    assertEquals(expected, actual);
}
~~~

Helper này luôn so sánh object với bản sao chính nó. Nó không bảo vệ bất kỳ quy tắc tính tiền nào.

Một assertion helper đúng phải nhận **expected từ phía test**:

~~~java
ReceiptAssertions.assertReceiptContent(
    new CheckoutReceipt(
        "BUYER-7", "SKU-BOOK", 3,
        3_750L, "VND", "PAY-101"
    ),
    actual
);
~~~

Hoặc assert thẳng:

~~~java
assertEquals(3_750L, actual.totalCents());
verify(payments).charge(
    "BUYER-7", 3_750L, "VND"
);
~~~

Tiêu chuẩn chất lượng của helper: **một thay đổi sai của SUT có làm test đỏ không?** Nếu không, rất có thể helper chỉ đang làm một phép kiểm tra vòng tròn.

## 23. Parameterized test: builder giúp diễn đạt dữ liệu biên

Với nhiều đầu vào không hợp lệ, builder giúp tạo các case khác nhau mà không lặp cả constructor:

~~~java
package example.maintenance;

import static example.maintenance.CheckoutRequestBuilder.aValidRequest;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class CheckoutValidationData {
    static Stream<Arguments> invalidRequests() {
        return Stream.of(
            Arguments.of(
                aValidRequest().withQuantity(0).build()
            ),
            Arguments.of(
                aValidRequest().withSku(" ").build()
            ),
            Arguments.of(
                aValidRequest().withCustomerId(null).build()
            )
        );
    }
}
~~~

Một class test dùng `@MethodSource` cho các đối số này:

~~~java
@ParameterizedTest
@MethodSource("example.maintenance.CheckoutValidationData#invalidRequests")
void rejectsInvalidRequestsWithoutDependencies(
    CheckoutRequest request
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> fixture.sut.checkout(request)
    );
    verifyNoInteractions(catalog, payments, publisher);
}
~~~

Ví dụ giả định method kiểm thử thuộc class có fixture `@BeforeEach` và `@Mock` như mục 11. JUnit Jupiter hỗ trợ tham chiếu method source ở class khác khi source method đủ điều kiện truy cập; nếu dùng package khác, hãy điều chỉnh visibility/qualified name. Phần code ở mục này minh họa **data source** và **test method** tách riêng, không phải một file Java độc lập chứa cả hai.

Mỗi `Arguments.of` nhận `CheckoutRequest` record mới. Không truyền một builder mutable dùng chung. Parameterized test không cần stubbing vì mọi case phải dừng trước dependency.

## 24. Khi nào helper nên chứa verify và khi nào không?

Một helper kiểm tra protocol lặp lại có thể hợp lý, chẳng hạn “không có bất kỳ side effect nào khi validation thất bại”:

~~~java
static void assertNoExternalCalls(
    CatalogPort catalog,
    PaymentPort payments,
    ReceiptPublisher publisher
) {
    verifyNoInteractions(
        catalog, payments, publisher
    );
}
~~~

Nhưng test sẽ dễ review hơn khi thấy rõ:

~~~java
verifyNoInteractions(catalog, payments, publisher);
~~~

Vì vậy hãy cân nhắc theo **mức độ lặp và độ rõ của tên**. Cụm `assertNoExternalCalls` có thể là oracle hợp đồng của một nhóm test lớn, nhưng không nên ẩn các lời gọi mong đợi/không mong đợi dưới tên mơ hồ `verifyEverything()`.

Đặc biệt cẩn thận với:

- `verifyNoMoreInteractions(mock1, mock2, ...)` trong mọi test: khóa vào cả những tương tác nội bộ không thuộc hợp đồng.
- `times(1)` cho các helper gọi đọc nội bộ: dễ vỡ khi refactor.
- `InOrder` cho các lời gọi độc lập: kiểm tra thứ tự không cần thiết.
- `same(expectedDto)` với DTO có equality theo giá trị: yêu cầu identity không cần thiết.
- `reset(mock)` giữa các pha test: thường che việc fixture và lifecycle đang bị dùng sai.

Nếu hai test thật sự kiểm tra cùng một protocol, helper có tên mô tả protocol và assertion rõ ràng có thể giúp. Nếu không, giữ `verify` ngay trong test.

## 25. Refactor từng bước để không làm đổi ý nghĩa test

Đừng lấy một suite đang chạy ổn rồi cùng lúc tạo fixture, builder, helper, đổi matcher và đổi expected. Khi test thất bại, bạn sẽ không biết do refactor test hay do một thay đổi trong hợp đồng.

Một quy trình an toàn:

1. **Chọn một test hiện có** với oracle rõ ràng; giữ nguyên đầu vào, expected và interaction verification.
2. **Chỉ tách dữ liệu** bằng builder; đọc lại expected và kiểm tra builder tạo đúng input.
3. **Chạy cùng kịch bản** để xác minh hành vi không đổi (ở bài học này chỉ trình bày, không chạy build).
4. **Chỉ tách wiring** thành fixture nhỏ, bảo đảm mọi stub và verify vẫn dùng đúng mock instance.
5. **Tách assertion lặp lại** khi có ít nhất vài test có cùng quy tắc, không tạo helper cho một lệnh `assertEquals`.
6. **Giữ các giả định nghiệp vụ trước mắt**: giá, số lượng, currency, paymentReference nên nhìn thấy tại test.
7. **Loại bỏ thiết lập thừa** trong `@BeforeEach` hoặc fixture; không dùng `lenient()` để che.
8. **Thử một thay đổi sai giả định**: bỏ phép nhân hoặc bỏ publish; test phải có cơ hội phát hiện.
9. **Thử refactor hợp lệ giả định**: tách mapper, thay helper, đổi cách xây record; test không nên fail vì chi tiết không quan trọng.
10. **Review tên helper và vòng đời**: tên cho biết đúng một trách nhiệm; không có static mutable builder hoặc mock.
11. **Đọc lại kịch bản từ test method** mà không mở nhiều file hỗ trợ; phải nhận ra Arrange–Act–Assert.
12. **Chỉ sau đó áp dụng pattern** cho các test tương tự; không đại trà hóa abstraction chưa chứng minh hữu ích.

Một refactor test được xem là thành công khi **giảm cost sửa test trong tương lai mà không làm yếu oracle**.

## 26. Bảng lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng sửa |
| --- | --- | --- |
| `Wanted but not invoked` dù service đã gọi port | Test stub/verify mock A, fixture inject mock B | Constructor injection rõ ràng; một nguồn mock per-test |
| `UnnecessaryStubbingException` trong validation | `@BeforeEach` hoặc fixture stub mọi nhánh | Dời stub vào từng test |
| Test B phụ thuộc chạy sau test A | Static fixture/builder/fake mutable | Tạo instance mới per-test |
| Helper “verifyEverything” fail sau refactor hợp lệ | Khóa interaction detail | Chỉ verify side effect thuộc hợp đồng |
| Expected bằng actual | Assertion helper tự copy actual | Expected độc lập từ yêu cầu |
| Test quantity 1 không bắt lỗi quên nhân | Builder default làm mutant trùng đúng | Chọn quantity 2/3 và assert tổng |
| Mọi test đều cần ghi đè stub “success” | Fixture có default stubbing | Không stub trong constructor fixture |
| Class `TestUtils` phình lên hàng trăm phương thức | Trách nhiệm hỗn tạp | Chia theo data builder, fixture, assertion |
| Captor nhiều dòng chỉ để so sánh một record | Over-abstraction | `verify(publisher).publish(expected)` |
| Test fail khi DTO được tạo lại | Dùng `same` hoặc kiểm tra identity | Equality theo giá trị hoặc `eq` |
| Test trùng logic business với SUT | Helper tính expected cùng thuật toán | Literal/expected từ hợp đồng |
| Test flaky khi chạy parallel | Shared mutable fixtures/resources | PER_METHOD, builder mới, cleanup resource |
| Test ngắn một dòng nhưng khó đọc | Helper thực hiện Arrange+Act+Assert | Đưa kịch bản trở lại test method |

## 27. Lập chiến lược abstraction theo nhóm test

Không phải cứ có ba test là phải thêm builder/helper. Hãy nhìn xem các thay đổi tương lai có liên quan đến loại lặp lại nào.

**Trường hợp A — thêm field vào `CheckoutRequest`.** Nếu có hàng chục test chỉ quan tâm SKU và quantity, builder giúp cập nhật default một lần. Nhưng những test liên quan đến field mới cần ghi rõ `withNewField(...)` để bảo vệ logic.

**Trường hợp B — đổi constructor SUT, thêm `FraudPort`.** Fixture hoặc `@BeforeEach` giúp tập trung wiring. Không nên tự stub port mới “cho qua” nếu thay đổi hành vi cần test thêm.

**Trường hợp C — receipt có trường `taxCents`.** Nếu expected record ở nhiều test, có thể thêm một `CheckoutReceiptBuilder` hoặc expected factory. Nhưng không mặc định giá thuế bằng một giá trị khiến mọi test bỏ qua logic thuế.

**Trường hợp D — thay cách implement từ helper sang mapper.** Test chỉ assert output/side effect nên tiếp tục xanh. Test verify số lần gọi helper nội bộ có thể fail mà không có bug.

**Trường hợp E — thêm nhánh payment declined.** Test cần stub exception riêng. Không để “happy path” stubbing trong fixture chi phối mọi test.

Lặp lại **ý nghĩa** cần một tên chung; lặp lại **các giá trị đầu vào khác nhau** có thể cần giữ tại test để reviewer so sánh kịch bản.

## 28. Bài tập thực hành

**Bài A — phân loại trách nhiệm.** Với các bước “tạo CheckoutService từ ba mock”, “tạo request quantity 3”, “assert sáu field receipt”, “stub gateway ném exception”, hãy chọn fixture, builder, assertion helper hoặc Arrange tại test. Vì sao?

**Bài B — không tạo helper quá sớm.** Một test chỉ có một dòng `assertEquals(3_750L, actual.totalCents())`. Có nên tạo `TestAssertions.assertTotal(...)` không? Khi nào câu trả lời có thể đổi?

**Bài C — builder invalid.** Viết `aValidRequest().withQuantity(0).build()` và test `CheckoutService` từ chối. Vì sao builder không nên tự ném lỗi khi quantity 0 nếu mục tiêu là test validation của SUT?

**Bài D — fixture instance mismatch.** Test có `@Mock PaymentPort payments` nhưng fixture lại tự `mock(PaymentPort.class)`. Nêu tình huống khiến `verify(payments)` fail dù service đã charge và cách sửa.

**Bài E — hidden stubbing.** `@BeforeEach` stub catalog và payment cho happy path. Một test invalid request không gọi các port ấy. Vấn đề với strict stubbing là gì? Nên chuyển setup đi đâu?

**Bài F — expected độc lập.** Helper nhận actual, tạo expected bằng cách copy mọi field từ actual rồi `assertEquals`. Vì sao đây là test vòng tròn? Sửa signature thế nào?

**Bài G — chọn số lượng.** Builder mặc định quantity 1. Mutant của SUT dùng nguyên unit price thay vì nhân quantity. Vì sao happy path vẫn xanh? Đề xuất dữ liệu phân biệt.

**Bài H — payment declined.** Dùng fixture wiring, builder quantity 2 và stub gateway throw. Assert exception trên SUT và verify publisher không nhận gì.

**Bài I — captor.** Nếu receipt là record, khi nào một dòng `verify(publisher).publish(expected)` tốt hơn `ArgumentCaptor`? Khi nào nên dùng captor?

**Bài J — parallel.** Một nhóm test dùng chung static builder và fake repository. Phân tích nguồn rò rỉ trạng thái và thiết kế mới per-test.

**Bài K — refactor theo bước.** Chọn thứ tự biến đổi test dài: dữ liệu → wiring → assertion. Tại sao không đồng thời thay matcher rộng/chặt và business expectation?

**Bài L — builder vs fixture.** Một class vừa có `withSku`, `withQuantity`, `whenPaymentSucceeds` và `assertPublished`. Hãy chia thành các thành phần trách nhiệm đơn.

**Bài M — parameterized test.** Dùng builder tạo ba case invalid: null customerId, SKU blank và quantity 0. Viết assertion chung trên SUT và kiểm tra không có external interaction.

**Bài N — mutation thinking.** Liệt kê ba bug trong CheckoutService mà test sau refactor phải phát hiện. Chọn assertion/verify nào tương ứng.

**Bài O — code review.** Hai test có cùng ba dòng tạo mock. Có bắt buộc tạo fixture không? Cần nhìn thêm tín hiệu nào về thay đổi, đọc hiểu và vòng đời?

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | Fixture=wiring; builder=data; assertion helper=assert lặp; stub theo từng test |
| B | Không; khi pattern phức tạp lặp nhiều lần thì cân nhắc |
| C | Để exception xuất phát từ SUT chứ không bị builder chặn |
| D | Hai mock khác nhau; fixture phải dùng đúng mock test đang stub/verify |
| E | Stub thừa/UnnecessaryStubbingException; Arrange riêng từng test |
| F | Không có oracle độc lập; truyền expected từ hợp đồng |
| G | Nhân 1 không lộ bug; dùng quantity 2/3 và expected total rõ |
| H | `assertThrows` trên fixture.sut, `verifyNoInteractions(publisher)` |
| I | Record value equality đủ; captor khi cần phân tích payload nhiều field hoặc điều kiện |
| J | Mutable state rò giữa test; tạo builder/fake mới, PER_METHOD |
| K | Phân biệt ảnh hưởng của từng lần refactor, giữ hợp đồng nguyên vẹn |
| L | Builder tạo request; fixture nối mocks/SUT; Arrange stub; helper assert |
| M | Một builder mới mỗi case; `assertThrows` SUT, không gọi port |
| N | Sai total → assert amount; sai currency → verify payment; quên publish → verify publisher |
| O | Không bắt buộc; ưu tiên test dễ hiểu và abstraction có ROI rõ |

## 29. Checklist trước khi merge thay đổi test

- [ ] Tôi biết SUT thật của từng bài test là gì.
- [ ] Tôi không mock chính phương thức đang cần kiểm chứng.
- [ ] Fixture chỉ quản lý wiring và lifecycle thật sự cần dùng chung.
- [ ] Tôi không giấu stubbing quan trọng trong constructor fixture.
- [ ] Mỗi test có bộ mock/fake riêng; không chia sẻ state mutable không kiểm soát.
- [ ] Builder tạo **dữ liệu thật**, không gọi port hoặc thực thi nghiệp vụ.
- [ ] Mỗi `aValidRequest()` tạo builder mới.
- [ ] Builder có default hợp lệ và cho phép case invalid khi cần test validation.
- [ ] Default không vô tình che mutant nghiệp vụ quan trọng.
- [ ] Expected và assertion lấy từ hợp đồng độc lập, không copy actual.
- [ ] Assertion helper có tên đúng quy tắc đang bảo vệ và không ẩn nhiều side effect.
- [ ] Tôi không trừu tượng hóa một assertion đơn giản khi nó đã dễ đọc.
- [ ] Arrange, Act và Assert vẫn rõ ngay tại test method.
- [ ] `when/thenReturn/thenThrow` chỉ điều khiển nhánh thuộc bài test.
- [ ] `verify` kiểm tra tương tác do SUT phát sinh và thuộc hợp đồng.
- [ ] Tôi không dùng `reset` để khắc phục shared fixture.
- [ ] Tôi không dùng `lenient()` để che setup dư.
- [ ] Tôi không verify mọi getter/helper hoặc ép thứ tự không cần thiết.
- [ ] DTO/record được so sánh theo giá trị; không dùng `same` nếu identity không quan trọng.
- [ ] Test lỗi kiểm tra side effect không được xảy ra.
- [ ] Mỗi thay đổi refactor test được thực hiện theo bước để dễ xác minh.
- [ ] Test sau refactor vẫn có thể phát hiện những bug nghiệp vụ trước đó.
- [ ] Một thay đổi implementation hợp lệ không buộc test sửa hàng loạt nếu hợp đồng giữ nguyên.

### Tài liệu tham khảo

- [Mockito — API: stubbing và verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter — Test Instance Lifecycle, @BeforeEach, Parameterized Tests](https://docs.junit.org/current/user-guide/)
- [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html)
- [Martin Fowler — Object Mother](https://martinfowler.com/bliki/ObjectMother.html)

---

**Ghi nhớ:** **Fixture trả lời “ai tham gia và được nối với nhau thế nào”; builder trả lời “dữ liệu nào đi vào kịch bản”; helper trả lời “quy tắc lặp lại nào đang được xác minh”.** Đừng gom ba trách nhiệm vào một `setupEverything()`. Giữ stubbing gắn với từng nhánh, expected độc lập với SUT và verify đúng ranh giới nghiệp vụ. Một test tốt sau refactor **dễ đọc hơn, vẫn bắt được bug thật và không đổ vỡ chỉ vì đổi implementation hợp lệ**.
