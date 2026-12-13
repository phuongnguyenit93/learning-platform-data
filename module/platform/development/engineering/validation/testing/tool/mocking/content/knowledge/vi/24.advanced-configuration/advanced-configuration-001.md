# `MockSettings` và tùy chỉnh cấu hình theo mục tiêu kiểm thử

> **Cấu hình nâng cao — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito giúp unit test Java cô lập các phụ thuộc bằng mock, stub, fake và spy. Ở mức thông thường, `mock(PricingPort.class)` hoặc `@Mock PricingPort pricing` đã đủ. Tuy nhiên, những tình huống đặc biệt có thể cần **đặt tên mock để chẩn đoán, thay đổi phản hồi mặc định, chỉ cho phép stubbing, kiểm soát strictness, thêm interface, tạo mock từ constructor hoặc thu thông tin invocation**. Mockito tập hợp nhiều lựa chọn đó trong `MockSettings`, thường được cấu hình bằng `Mockito.withSettings()`. Bài này hướng dẫn chọn cấu hình **theo mục tiêu kiểm thử**, không phải bật mọi tùy chọn nâng cao; SUT vẫn phải chạy thật, còn verification phải tập trung vào hợp đồng nghiệp vụ để tránh test dễ vỡ khi refactor.

## 1. `MockSettings` giải quyết vấn đề gì?

Một Mockito mock thông thường đã có những hành vi được định nghĩa:

```java
PricingPort pricing = mock(PricingPort.class);
```

Nếu không stub một method trả kiểu tham chiếu, mock thường trả `null` hoặc một giá trị mặc định phù hợp theo chính sách Mockito; một method trả `int` có thể trả `0`; method `void` không gây side effect thật. Những invocation thường được ghi lại để `verify(...)` và `ArgumentCaptor` sử dụng.

Đôi khi test cần hành vi khác:

- Nhóm có nhiều mock cùng kiểu và thông báo lỗi khó biết mock nào được gọi → **đặt tên**.
- Một mock chỉ đóng vai trò **stub để cung cấp dữ liệu**, không cần ghi invocation → cân nhắc `stubOnly()`.
- Muốn nhận tín hiệu dễ chẩn đoán hơn khi gọi method trả object chưa được stub → xem `RETURNS_SMART_NULLS`.
- Test một builder có API dạng `builder.recipient(...).subject(...).build()` → cân nhắc `RETURNS_SELF`.
- Một test legacy có cấu hình stubbing dùng chung nhưng một số nhánh không tiêu thụ → điều chỉnh **strictness ở phạm vi nhỏ nhất**, nếu không thể sửa fixture.
- Mã cũ có constructor hoặc method thật cần chạy một phần → xem `useConstructor(...)` hoặc spy, kèm cảnh báo về side effect.

**Điều không thay đổi:** `MockSettings` chỉ cấu hình **Mockito test double**. Nó không tự tạo Spring bean, không inject mock vào SUT nếu SUT tự gọi `new`, không biến mock thành fake có trạng thái nghiệp vụ, cũng không thay thế assertion JUnit về kết quả.

## 2. Cú pháp nền tảng: `mock(Class, withSettings())`

`Mockito.withSettings()` trả về một đối tượng cấu hình theo kiểu fluent builder:

```java
import org.mockito.Answers;
import org.mockito.MockSettings;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

MockSettings settings = withSettings()
        .name("catalog-pricing-port")
        .defaultAnswer(Answers.RETURNS_DEFAULTS);

PricingPort pricing = mock(PricingPort.class, settings);
```

Có thể viết gọn:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("catalog-pricing-port")
                .defaultAnswer(Answers.RETURNS_DEFAULTS));
```

Ở đây:

- `PricingPort.class` xác định kiểu của test double.
- `withSettings()` bắt đầu cấu hình nâng cao cho **mock cụ thể**.
- `name(...)` dùng nhãn để hiển thị trong một số thông điệp debug/verification.
- `defaultAnswer(...)` đặt chính sách phản hồi cho invocation chưa có stubbing khớp.
- `mock(...)` tạo Mockito mock theo các setting vừa cấu hình.

### `withSettings()` khác `MockitoSettings`

Đừng nhầm hai tên gần giống:

| Thành phần | Phạm vi | Công dụng |
| --- | --- | --- |
| `org.mockito.MockSettings` | **Một mock** được tạo bằng `mock(Type.class, settings)`. | Tên, default answer, stub-only, mock maker, constructor, listener... |
| `Mockito.withSettings()` | Factory/builder để tạo `MockSettings`. | Cấu hình fluent cho một mock. |
| `org.mockito.junit.jupiter.MockitoSettings` | **Lớp test hoặc phương thức test** dùng JUnit 5 extension. | Ví dụ `@MockitoSettings(strictness = Strictness.STRICT_STUBS)`. |
| `@Mock(...)` | Mock khai báo bằng annotation và được khởi tạo bởi MockitoExtension/session. | Một số lựa chọn quen thuộc như tên, answer, stub-only. |
| Spring Test `@MockitoBean` | Bean override trong **ApplicationContext** Spring khi phiên bản hỗ trợ. | Thay bean dependency trong Spring test, không chỉ tạo mock local. |

**Nhớ quy tắc:** `MockSettings` không đồng nghĩa `MockitoSettings`. Một cái mô tả **cách tạo mock**, cái kia mô tả **chính sách phiên kiểm tra** cho JUnit + Mockito.

## 3. Chọn cấu hình từ nhu cầu chứ không từ danh sách tính năng

| Câu hỏi kiểm thử | Cấu hình có thể phù hợp | Khi nào không nên |
| --- | --- | --- |
| “Trong log có ba mock cùng interface, cái nào fail?” | `name("payment-gateway")`. | Khi chỉ có một mock và tên trường đã rõ. |
| “Phản hồi mặc định cho method chưa stub có làm test khó hiểu?” | `defaultAnswer(...)` với chính sách chọn lọc. | Không dùng fallback phức tạp để che việc test chưa stub đúng. |
| “Mock này chỉ cung cấp dữ liệu, không cần verify?” | `stubOnly()`. | Nếu test sẽ dùng `verify`, captor hoặc phân tích invocation history trên mock đó. |
| “Fixture chung gây unused stubs?” | Trước tiên xóa/move stub; cuối cùng mới cân nhắc lenient hẹp. | Không tắt strictness toàn suite để test xanh. |
| “Cần trả builder tự nó từ method fluent?” | `RETURNS_SELF`. | Không dùng nếu method phải trả một kiểu dữ liệu thật/giá trị kết quả khác. |
| “Cần tự động tạo mock ở các tầng nested?” | `RETURNS_DEEP_STUBS` ở trường hợp đặc biệt. | Không dùng mặc định; test dễ phụ thuộc chuỗi gọi implementation. |
| “Cần chạy method thật với object mock?” | Spy, `CALLS_REAL_METHODS` hoặc `useConstructor(...)` tùy tình huống. | Không dùng để thay thế thiết kế DI và test SUT thật. |
| “Muốn test Java serialization của một mock?” | `serializable()` nếu thực sự cần. | Không dùng để chứng minh persistence/serialization của object sản phẩm. |
| “Cần theo dõi invocation cho mục đích chẩn đoán?” | Invocation listener hoặc verbose logging. | Không dùng như cơ chế assertion thay `verify`. |

Thường sẽ chỉ cần **một hoặc hai cài đặt có lý do cụ thể**. Độ phức tạp tăng khi mock thay thế quá nhiều hành vi thay vì tập trung vào biên phụ thuộc.

## 4. `name(...)`: đặt tên để đọc lỗi dễ hơn

Khi test có hai cổng cùng kiểu:

```java
Gateway primary = mock(
        Gateway.class,
        withSettings().name("primary-gateway"));

Gateway fallback = mock(
        Gateway.class,
        withSettings().name("fallback-gateway"));
```

Một verification thất bại có thể chứa tên mock, giúp xác định instance nào liên quan. Trong môi trường nhiều mock, việc đặt tên mang ý nghĩa nghiệp vụ hữu ích hơn đặt `mock1`, `mock2`.

Lấy metadata về mock:

```java
String name = mockingDetails(primary)
        .getMockCreationSettings()
        .getMockName()
        .toString();

assertEquals("primary-gateway", name);
```

Cần static import `Mockito.mockingDetails` và `Assertions.assertEquals`. Đây là **cách xem cấu hình**, không nhất thiết phải đưa vào mọi unit test nghiệp vụ.

### Tên mock không ảnh hưởng hành vi

`name("primary-gateway")` không:

- làm dependency injection tự chọn bean có qualifier tương tự;
- thay đổi cách matcher hoạt động;
- làm cho `verify(primary)` kiểm tra invocation trên `fallback`;
- cấp một định danh nghiệp vụ thật cho request.

Nó chỉ giúp **chẩn đoán đối tượng test**. Nếu SUT nhận mock sai instance, cần sửa wiring của test; đổi tên không sửa được vấn đề đó.

## 5. `defaultAnswer(...)`: quyết định hành vi khi chưa stub

Đây là một trong những thiết lập dễ bị hiểu nhầm nhất.

```java
PricingPort prices = mock(
        PricingPort.class,
        withSettings().defaultAnswer(Answers.RETURNS_DEFAULTS));
```

**Default answer không phải một stubbing cho mọi trường hợp.** Nó được dùng khi Mockito không tìm thấy một stubbing phù hợp với invocation. Một stub cụ thể được khai báo đúng cách vẫn có thể trả giá trị riêng:

```java
when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

### Các answer có sẵn thường gặp

| `Answers` | Ý nghĩa thực tiễn | Điểm cần tránh |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Chính sách mặc định: zero/false/null và một số giá trị rỗng tùy kiểu. | Test có thể pass nhầm nếu `0` là giá trị nghiệp vụ hợp lệ. |
| `RETURNS_SMART_NULLS` | Cố cung cấp thông tin chẩn đoán khi dùng một object chưa stub. | Không thay được assertion; không bảo đảm mọi kiểu trả về được smart-null. |
| `RETURNS_MOCKS` | Có thể tạo mock cho một số giá trị tham chiếu chưa stub, theo khả năng mockable. | Dễ che việc quên stub dependency; không phải fake có dữ liệu thật. |
| `RETURNS_DEEP_STUBS` | Cho phép stubbing sâu theo chuỗi lời gọi như `api.user().profile().name()`. | Rất dễ gắn test vào topology implementation. |
| `RETURNS_SELF` | Với method trả kiểu phù hợp, cố trả chính mock để hỗ trợ fluent API. | Không áp dụng bừa cho method phải tạo object nghiệp vụ mới. |
| `CALLS_REAL_METHODS` | Dùng real method khi có thể thay vì trả default của mock. | Logic thật có thể đụng I/O hoặc state chưa khởi tạo. |

**Không có answer “tốt nhất” cho mọi mock.** Cổng đơn giản nên dùng `RETURNS_DEFAULTS` cùng stubbing tường minh; builder có thể cần `RETURNS_SELF`; legacy partial mock là trường hợp đặc biệt.

### Phản hồi mặc định có thể làm sai kết luận kiểm thử

Giả sử service tính phí theo `int discountPercent`:

```java
interface DiscountPort {
    int percentFor(String tier);
}
```

Nếu quên stub:

```java
DiscountPort discounts = mock(DiscountPort.class);

int percent = discounts.percentFor("VIP"); // Có thể là 0.
assertTrue(percent >= 0);
```

Test kiểm tra điều kiện `percent >= 0` vẫn qua dù không có setup nào chứng minh hạng VIP đúng tỷ lệ. Hướng tốt hơn:

```java
when(discounts.percentFor("VIP")).thenReturn(15);

Receipt receipt = sut.checkout(vipRequest);

assertEquals(new BigDecimal("170.00"), receipt.total());
```

Trong ví dụ thứ hai, `Receipt` và SUT là các kiểu ứng dụng giả định; điều quan trọng là **kết quả do SUT tính thật** phải phụ thuộc phản hồi đã được stub. Đừng sử dụng default answer để tránh phải định nghĩa dữ liệu test cần thiết.

## 6. `RETURNS_SMART_NULLS`: phát hiện lỗ hổng stubbing dễ hơn

`Answers.RETURNS_SMART_NULLS` cố gắng cung cấp một số giá trị mặc định giúp giải thích lời gọi thiếu stubbing. Khi một method trả về kiểu tham chiếu có thể mock được, một smart null có thể đưa đến thông báo lỗi gắn với invocation gốc thay vì `NullPointerException` không rõ nguồn.

```java
CustomerDirectory directory = mock(
        CustomerDirectory.class,
        withSettings()
                .name("customer-directory")
                .defaultAnswer(Answers.RETURNS_SMART_NULLS));
```

Ví dụ interface:

```java
interface CustomerDirectory {
    Customer findById(String customerId);
}

interface Customer {
    String displayName();
}
```

Nếu SUT gọi `directory.findById("C-10")` mà test không stub, rồi dereference `customer.displayName()`, smart null **có thể** giúp báo invocation nào thiếu cấu hình. Tuy nhiên:

- Với kiểu không mock được hoặc trường hợp Mockito chọn phản hồi khác, nó vẫn có thể trả `null`.
- Smart null không biến một khách hàng không tồn tại thành dữ liệu hợp lệ.
- SUT vẫn cần chính sách xử lý `not found` theo hợp đồng.
- Không nên assert **đúng wording** của thông báo SmartNull vì thông báo chẩn đoán có thể thay đổi theo phiên bản.

Cần phân biệt **sử dụng smart-null để tìm lỗi setup** với **test nhánh không tìm thấy khách hàng**. Với nhánh không tìm thấy, stub `findById("C-10")` trả `null` hoặc `Optional.empty()` theo API thực tế, rồi assert SUT xử lý đúng.

## 7. `RETURNS_DEEP_STUBS`: tiện nhưng dễ khóa chi tiết

Một ví dụ khai báo nhiều tầng:

```java
interface AccountApi {
    CurrentAccount current();
}

interface CurrentAccount {
    Preferences preferences();
}

interface Preferences {
    String currency();
}
```

Cấu hình deep stubs:

```java
AccountApi api = mock(
        AccountApi.class,
        withSettings().defaultAnswer(Answers.RETURNS_DEEP_STUBS));

when(api.current().preferences().currency())
        .thenReturn("VND");

assertEquals("VND", api.current().preferences().currency());
```

Cú pháp ngắn nhưng có hai rủi ro lớn:

1. Test bị buộc vào chuỗi `current().preferences().currency()`. Nếu SUT chuyển sang nhận trực tiếp `CurrencyPolicy` được inject hoặc thay đổi cách tra profile, test có thể hỏng dù nghiệp vụ vẫn đúng.
2. Những mock lồng nhau do Mockito tạo không phải mô hình state có ý nghĩa. Một chain pass không chứng minh dữ liệu đã được lưu hoặc xử lý đúng qua một fake repository.

### Lựa chọn rõ hơn

```java
Preferences preferences = mock(Preferences.class);
CurrentAccount current = mock(CurrentAccount.class);
AccountApi api = mock(AccountApi.class);

when(api.current()).thenReturn(current);
when(current.preferences()).thenReturn(preferences);
when(preferences.currency()).thenReturn("VND");
```

Dài hơn, nhưng test thấy rõ từng phụ thuộc và có thể thay một tầng bằng dữ liệu thật bất biến khi cần.

**Khuyến nghị:** chỉ cân nhắc deep stubs cho API có chain khó tách ngay, và giữ verification ở “lá” quan trọng nếu bắt buộc. Nếu code sản phẩm có quyền sửa, ưu tiên thiết kế DI hoặc adapter phẳng phù hợp hơn.

## 8. `RETURNS_SELF` cho builder fluent

Giả sử một builder có phương thức trả về cùng interface:

```java
interface EmailBuilder {
    EmailBuilder recipient(String address);
    EmailBuilder subject(String value);
    EmailMessage build();
}

record EmailMessage(String address, String subject) { }
```

Test cần dùng builder qua một collaborator và muốn các bước fluent tiếp tục trả đúng object:

```java
EmailBuilder builder = mock(
        EmailBuilder.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF));

EmailMessage message = new EmailMessage(
        "buyer@example.test", "Order ready");

when(builder.build()).thenReturn(message);

EmailMessage result = builder
        .recipient("buyer@example.test")
        .subject("Order ready")
        .build();

assertEquals(message, result);
```

`RETURNS_SELF` giúp các method trả kiểu phù hợp tiếp tục chain trên **cùng mock**. Nó **không tự lắp ghép giá trị recipient/subject vào message**; `build()` vẫn phải được stub hoặc có behavior thật theo thiết kế.

Nếu cần chứng minh builder tạo dữ liệu đúng, cách tốt hơn thường là **dùng builder thật** và assert `EmailMessage`. `RETURNS_SELF` phù hợp khi builder là một cổng tương tác phụ thuộc và test chỉ cần nó không dừng giữa chain.

## 9. `stubOnly()`: chỉ cần cung cấp phản hồi, không cần verify

Khi một mock chỉ có vai trò trả dữ liệu cho SUT, Mockito hỗ trợ tạo **stub-only mock**:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("price-stub")
                .stubOnly());

when(pricing.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

Với `stubOnly()`:

- Mock vẫn có thể được cấu hình để trả dữ liệu/exception.
- Invocation history không được giữ để phục vụ verification như mock thông thường.
- **Không thể sử dụng `verify(pricing)` theo cách bình thường** trên stub-only mock; Mockito sẽ báo việc verify không được hỗ trợ.
- Không nên dùng `ArgumentCaptor` để mong capture trên stub-only mock, vì captor kết hợp `verify` cần thông tin invocation.
- Chỉ dùng khi mục tiêu là **assert kết quả SUT** và không cần kiểm chứng tương tác với collaborator đó.

Điều này làm rõ ý nghĩa test double: **stub** phục vụ chuẩn bị dữ liệu, **mock** phục vụ kiểm tra tương tác. Chúng có thể dùng cùng API Mockito, nhưng một cấu hình stub-only chủ động giới hạn khả năng verification.

### Khi không nên bật `stubOnly()`

Nếu requirement nói “phải tra giá đúng SKU” và bạn muốn:

```java
verify(pricing).unitPrice("BOOK");
```

thì **đừng chọn stub-only** cho `pricing`. Dùng mock thông thường và verify điều quan trọng. Thêm `stubOnly()` không phải cách tăng chất lượng test một cách tự động; nó chỉ hợp lý khi không cần lịch sử tương tác.

## 10. Ví dụ hoàn chỉnh: `MockSettings` trong unit test checkout

Ví dụ Java 17+ sau kiểm tra một **SUT thật** xử lý checkout. `PricingPort` cung cấp đơn giá; `PaymentPort` nhận yêu cầu thu tiền; `EventPort` nhận sự kiện thành công. Test sử dụng settings **theo từng mục đích**:

- `name(...)` để đặt tên cổng.
- `defaultAnswer(Answers.RETURNS_DEFAULTS)` để nói rõ chính sách mock thông thường.
- `stubOnly()` cho một kịch bản chỉ cần phản hồi từ pricing.
- `mockingDetails(...)` để kiểm tra tên cấu hình khi minh họa metadata.
- `verify(...)`, `ArgumentCaptor` và `verifyNoInteractions(...)` ở các cổng quan trọng.

Mã là **một file test độc lập**, dùng JUnit Jupiter, Mockito 5 và Java 17:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Answers;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutMockSettingsTest {

    interface PricingPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface EventPort {
        void publish(PaymentCaptured event);
    }

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record PaymentCaptured(
            String orderId,
            String paymentId,
            BigDecimal total) { }

    record CheckoutReceipt(
            String orderId,
            String paymentId,
            BigDecimal total) { }

    static final class PaymentRejectedException
            extends RuntimeException {
        PaymentRejectedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final PricingPort pricing;
        private final PaymentPort payment;
        private final EventPort events;

        CheckoutService(
                PricingPort pricing,
                PaymentPort payment,
                EventPort events) {
            this.pricing = Objects.requireNonNull(pricing);
            this.payment = Objects.requireNonNull(payment);
            this.events = Objects.requireNonNull(events);
        }

        CheckoutReceipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout request");
            }

            BigDecimal unit = pricing.unitPrice(request.sku());

            if (unit == null || unit.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unit
                    .multiply(BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total);

            String paymentId = payment.charge(charge);

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            events.publish(new PaymentCaptured(
                    request.orderId(), paymentId, total));

            return new CheckoutReceipt(
                    request.orderId(), paymentId, total);
        }
    }

    // Factory fixture: tách mock theo từng test để không dùng
    // chung stubbing/invocation mutable giữa test cases.
    record Fixture(
            PricingPort pricing,
            PaymentPort payment,
            EventPort events,
            CheckoutService sut) { }

    static Fixture fixture() {
        PricingPort pricing = mock(
                PricingPort.class,
                withSettings()
                        .name("catalog-pricing-port")
                        .defaultAnswer(Answers.RETURNS_DEFAULTS));

        PaymentPort payment = mock(
                PaymentPort.class,
                withSettings().name("payment-gateway"));

        EventPort events = mock(
                EventPort.class,
                withSettings().name("event-publisher"));

        CheckoutService sut = new CheckoutService(
                pricing, payment, events);

        return new Fixture(pricing, payment, events, sut);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-81", "BOOK", 2);
    }

    @Test
    void mock_co_ten_va_assert_ket_qua_checkout_that() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(f.payment().charge(any(ChargeRequest.class)))
                .thenReturn("PAY-81");

        // Act: chạy thật validation, phép nhân và điều phối.
        CheckoutReceipt actual =
                f.sut().checkout(validRequest());

        assertAll("checkout result",
                () -> assertEquals("ORD-81", actual.orderId()),
                () -> assertEquals("PAY-81", actual.paymentId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total())
        );

        // Captor chỉ trên mock có lưu invocation thông thường.
        ArgumentCaptor<ChargeRequest> chargeCaptor =
                ArgumentCaptor.forClass(ChargeRequest.class);

        verify(f.payment()).charge(chargeCaptor.capture());

        assertEquals(
                new ChargeRequest(
                        "ORD-81", new BigDecimal("250.00")),
                chargeCaptor.getValue());

        verify(f.events()).publish(new PaymentCaptured(
                "ORD-81", "PAY-81",
                new BigDecimal("250.00")));

        // Minh họa metadata; không cần assert trong mọi test.
        assertEquals(
                "catalog-pricing-port",
                mockingDetails(f.pricing())
                        .getMockCreationSettings()
                        .getMockName().toString());
    }

    @Test
    void stub_only_cho_pricing_nhung_verify_cong_payment() {
        PricingPort pricing = mock(
                PricingPort.class,
                withSettings()
                        .name("pricing-stub-only")
                        .stubOnly());

        PaymentPort payment = mock(PaymentPort.class);
        EventPort events = mock(EventPort.class);

        CheckoutService sut =
                new CheckoutService(pricing, payment, events);

        when(pricing.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        when(payment.charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00"))))
                .thenReturn("PAY-81");

        CheckoutReceipt actual = sut.checkout(validRequest());

        assertAll("stub-only data used by SUT",
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals("PAY-81", actual.paymentId())
        );

        // Không gọi verify(pricing) hoặc captor(pricing):
        // stubOnly không lưu invocation cho verification.
        verify(payment).charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00")));

        verify(events).publish(new PaymentCaptured(
                "ORD-81", "PAY-81",
                new BigDecimal("250.00")));
    }

    @Test
    void thieu_stub_gia_khong_duoc_thanh_toan() {
        Fixture f = fixture();

        // Không stub pricing: default answer trả null cho BigDecimal.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> f.sut().checkout(validRequest()));

        assertEquals(
                "invalid catalog price", error.getMessage());

        verify(f.pricing()).unitPrice("BOOK");
        verifyNoInteractions(f.payment(), f.events());
    }

    @Test
    void du_lieu_sai_dung_truoc_tat_ca_mock() {
        Fixture f = fixture();

        CheckoutRequest invalid =
                new CheckoutRequest("ORD-81", "BOOK", 0);

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> f.sut().checkout(invalid));

        assertEquals(
                "invalid checkout request", error.getMessage());

        verifyNoInteractions(
                f.pricing(), f.payment(), f.events());
    }

    @Test
    void gateway_tu_choi_khong_phat_event_thanh_cong() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        PaymentRejectedException rejected =
                new PaymentRejectedException("declined");

        when(f.payment().charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00"))))
                .thenThrow(rejected);

        PaymentRejectedException actual = assertThrows(
                PaymentRejectedException.class,
                () -> f.sut().checkout(validRequest()));

        assertSame(rejected, actual);

        verify(f.payment()).charge(new ChargeRequest(
                "ORD-81", new BigDecimal("250.00")));

        verifyNoInteractions(f.events());
    }

    @Test
    void gateway_tra_payment_id_rong_khong_phat_event() {
        Fixture f = fixture();

        when(f.pricing().unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // PaymentPort là mock, thiếu stub cũng có thể trả null;
        // ở đây khai báo null tường minh để nói rõ kịch bản.
        when(f.payment().charge(any(ChargeRequest.class)))
                .thenReturn(null);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> f.sut().checkout(validRequest()));

        assertEquals(
                "missing payment reference", failure.getMessage());

        verifyNoInteractions(f.events());
    }
}
```

### Mỗi kịch bản kiểm tra điều gì?

| Kịch bản | Settings có ý nghĩa | Assertion/verification |
| --- | --- | --- |
| Checkout thành công | Mock được đặt tên; default answer tiêu chuẩn. | Tổng tiền thực `250.00`, đúng request charge và event. |
| Pricing là stub-only | `stubOnly()` trên `PricingPort`. | Assert tổng tiền; verify payment/event, **không verify pricing**. |
| Quên stub giá | `RETURNS_DEFAULTS` cung cấp `null` cho `BigDecimal`. | SUT từ chối giá không hợp lệ, không charge/event. |
| Input sai | Không có stubbing. | Validation xảy ra trước mọi phụ thuộc. |
| Payment bị từ chối | Mock gateway ném exception có chủ đích. | SUT truyền lỗi, không phát event thành công. |
| Payment trả reference rỗng | Stub giá trị `null` để mô phỏng phản hồi lỗi. | SUT không phát event khi thiếu mã giao dịch. |

**Đặc biệt:** ví dụ trên không cố kiểm thử “Mockito có đặt tên đúng không” thay cho nghiệp vụ; metadata chỉ được xem ở một assertion nhỏ để minh họa. Phần cốt lõi vẫn là **SUT thật trả kết quả và phát hiệu ứng đúng**.

### Tại sao không dùng spy cho `CheckoutService`?

Vì chính `CheckoutService.checkout(...)` chứa logic cần kiểm thử. Spy có thể làm test quá quan tâm tới method nội bộ hoặc tạo hành vi một phần. Ở đây, tạo SUT thật với các cổng inject sẽ rõ nghĩa hơn. Nếu cần cô lập phụ thuộc khác, mock đúng cổng đó, không stub method đang kiểm thử.

## 11. Custom `Answer` làm phản hồi mặc định: hữu ích nhưng phải có kỷ luật

Mockito cho phép truyền `Answer<?>` tùy chỉnh vào `defaultAnswer(...)`. Điều này hữu ích nếu một interface test chỉ có một method mà **mọi lời gọi không được khai báo phải thất bại ngay**, thay vì lặng lẽ trả `null`.

Ví dụ một `PricingPort` có một method:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("fail-fast-pricing")
                .defaultAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);

                    throw new AssertionError(
                            "Missing price setup for SKU: " + sku);
                }));
```

Nếu SUT gọi `unitPrice("UNKNOWN")`, thông báo sẽ cho biết thiếu setup cho SKU nào. Đây là **chính sách của fixture test**, không phải yêu cầu mọi ứng dụng phải ném `AssertionError` khi giá không tồn tại.

### Một bẫy rất quan trọng: `when(...)` có thể kích hoạt default answer

Không nên định nghĩa stub trên mock fail-fast bằng:

```java
// Có thể lỗi ngay khi ARRANGE:
// when(pricing.unitPrice("BOOK"))
//         .thenReturn(new BigDecimal("125.00"));
```

Lý do: Java đánh giá `pricing.unitPrice("BOOK")` **trước khi gọi `when(...)`**. Nếu default answer ném exception thì quá trình stubbing không tới được `thenReturn(...)`.

Dùng dạng `doReturn`:

```java
doReturn(new BigDecimal("125.00"))
        .when(pricing).unitPrice("BOOK");
```

Dạng này khai báo phản hồi **không phải gọi method của mock như đối số cho `when(...)`**. Đây là một trong các trường hợp cấu hình advanced có tác động trực tiếp đến **cách viết stubbing**.

### Khi nào custom default answer là ý tưởng xấu?

- Nó chứa cả thuật toán tính tiền/thuế mà test đang cần kiểm tra trên SUT.
- Nó giữ map lớn và state machine phức tạp tương đương một service sản phẩm.
- Nó tự tương tác network hoặc database.
- Nó ném exception cho cả những method tiện ích của mock mà code test/framework gọi (ví dụ khi thiết kế answer tổng quát thiếu phân biệt method).
- Nó bị dùng để che thiết kế thiếu dependency injection.

Nếu yêu cầu test cần nhiều trạng thái nhất quán, cân nhắc một **fake triển khai interface**. Nếu chỉ cần một vài cặp input-output, stubbing thông thường `when(...).thenReturn(...)` thường sáng sủa nhất.

## 12. `lenient()` và `strictness(...)`: điều chỉnh ở phạm vi nhỏ nhất

Mockito strict stubbing giúp phát hiện:

1. **Unused stubbing:** test khai báo stub nhưng đường chạy không dùng.
2. **Potential argument mismatch:** SUT gọi cùng method với đối số có vẻ khác kỳ vọng stub, khi Mockito nhận diện được tình huống phù hợp.

Với JUnit 5:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutTest {
    @Mock PricingPort pricing;
}
```

Đây là chính sách của **phiên kiểm tra**. Cần import `org.mockito.junit.jupiter.MockitoSettings` và `org.mockito.quality.Strictness`.

Ở mức một stubbing cụ thể:

```java
lenient().when(pricing.unitPrice("LEGACY"))
        .thenReturn(new BigDecimal("10.00"));
```

Ở mức mock, tùy phiên bản Mockito:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings()
                .name("legacy-fixture")
                .strictness(Strictness.LENIENT));
```

Một số codebase cũ có thể gặp:

```java
PricingPort pricing = mock(
        PricingPort.class,
        withSettings().lenient());
```

`MockSettings.lenient()` là API có lịch sử và có thể được đánh dấu không khuyến nghị ở các phiên bản Mockito mới; khi dùng Mockito hiện đại, ưu tiên `strictness(Strictness.LENIENT)` cho mock nếu thực sự phải nới cả mock, hoặc tốt hơn nữa là **`lenient()` cho đúng một stub**.

### Thứ tự ưu tiên để giải quyết strictness

1. **Bỏ stub không dùng** khỏi test.
2. **Chuyển stub từ `@BeforeEach` vào test thực sự cần**.
3. **Sửa dữ liệu/matcher** cho đúng tham số SUT phải gửi.
4. **Dùng `doReturn`/`willReturn`** nếu khai báo nhiều phản hồi cho cùng method khiến `when` lần sau bị nhầm với invocation.
5. **Chỉ sau đó cân nhắc lenient**, và ghi rõ tại sao fixture legacy có một stub không sử dụng ở vài kịch bản.

Không dùng:

```java
@MockitoSettings(strictness = Strictness.LENIENT)
```

cho toàn bộ lớp chỉ vì một stub chung gây cảnh báo. Điều này làm giảm giá trị của strict stubbing với những test khác, có thể che lỗi sử dụng sai đối số hoặc bỏ sót hành vi thực.

### `LENIENT` không chữa mọi lỗi Mockito

Nó không:

- biến mock thường thành Mockito spy;
- làm một Mockito mock tự inject vào Spring context;
- sửa `NotAMockException` khi bạn `verify` trên Spring AOP proxy;
- làm `verify(stubOnlyMock)` được hỗ trợ;
- sửa lỗi tạo mock cho final class khi mock maker không hỗ trợ;
- biến dữ liệu trả về mặc định thành đúng hợp đồng nghiệp vụ.

Khi thấy lỗi, phải xác định đó là **lỗi stubbing strictness**, **lỗi tạo mock**, **lỗi wiring** hay **lỗi assertion nghiệp vụ** trước khi điều chỉnh settings.

## 13. `extraInterfaces(...)`: dùng một object dưới nhiều interface

Một số API legacy yêu cầu cùng một instance vừa làm dịch vụ chính vừa cung cấp interface phụ:

```java
interface Gateway {
    String send(String payload);
}

interface DiagnosticView {
    String diagnosticId();
}
```

Mockito có thể tạo mock implementing thêm một interface:

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().extraInterfaces(DiagnosticView.class));

assertTrue(gateway instanceof DiagnosticView);

DiagnosticView diagnostics =
        (DiagnosticView) gateway;

when(diagnostics.diagnosticId()).thenReturn("DIAG-1");
```

Điểm cần chú ý:

- Object được tạo vẫn là **một mock**, nhưng có thể được nhìn qua nhiều interface.
- Không cần tạo hai mock rồi giả định chúng có cùng state.
- Cần cast về interface bổ sung khi sử dụng ngoài kiểu khai báo chính.
- `extraInterfaces` **không tự thay đổi implementation sản phẩm**; chỉ định hình test double.

### Khi nào không nên dùng?

Nếu việc một object phải implement hai interface xuất phát từ thiết kế API khó hiểu, có thể cần tách interface hoặc tạo adapter rõ ràng hơn. Đừng thêm nhiều interface vào mock chỉ để làm qua một test về kiểu runtime trong khi SUT thực sự nên nhận dependency có hợp đồng nhỏ hơn.

## 14. `serializable()`: mock có thể serialize, không phải test persistence sản phẩm

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().serializable());
```

Tùy kiểu mock, mock maker, các field và stubbing liên quan, Mockito có thể cung cấp mock hỗ trợ Java serialization. Tuy nhiên:

- `serializable()` không có nghĩa mọi đối tượng được mock/giá trị stub đều serialize thành công.
- Không chứng minh DTO sản phẩm có schema ổn định.
- Không chứng minh dữ liệu còn sau restart hoặc được database lưu đúng.
- Việc serialization xuyên classloader, phiên bản JVM hoặc phiên bản thư viện có ràng buộc riêng.

Nếu mục tiêu là kiểm tra JSON API, hãy dùng DTO thật và JSON serializer thật trong test thích hợp. Nếu mục tiêu là persistence, dùng repository/DB integration test. `serializable()` chỉ hợp lý khi **đúng infrastructure test** cần mock tương thích với Java serialization.

## 15. `useConstructor(...)`: mock cần chạy constructor thật

Trong một số trường hợp legacy, class có state phải được thiết lập qua constructor trước khi một method thật có thể chạy. Mockito hỗ trợ lựa chọn constructor trong `MockSettings`:

```java
static class LegacyCounter {
    private final int start;

    LegacyCounter(int start) {
        this.start = start;
    }

    int initialValue() {
        return start;
    }
}

LegacyCounter counter = mock(
        LegacyCounter.class,
        withSettings()
                .useConstructor(7)
                .defaultAnswer(Answers.CALLS_REAL_METHODS));

assertEquals(7, counter.initialValue());
```

Ví dụ minh họa **constructor thật được yêu cầu thực hiện** và method `initialValue()` có thể chạy logic thật trên instance mock, thay vì chỉ trả default.

### Tại sao phải thận trọng?

Một constructor production có thể:

- mở socket hoặc kết nối database;
- đọc file hoặc biến môi trường;
- đăng ký static/global state;
- tạo thread;
- phát event;
- gọi method có khả năng bị override trong quá trình khởi tạo.

Khi dùng `useConstructor(...)`, test có thể kích hoạt **side effect thật** ngay trong setup. Nếu mục tiêu chỉ là kiểm thử `CheckoutService` dùng một client, giải pháp rõ ràng hơn là **inject interface của client** và tạo mock interface thông thường.

### `useConstructor` khác spy như thế nào?

- `useConstructor(...)` kiểm soát cách tạo mock và constructor nào được gọi; có thể kết hợp `CALLS_REAL_METHODS`.
- `spy(realObject)` làm việc từ một object đã được tạo. Mockito spy thường dựa trên trạng thái được sao chép từ object ban đầu, không phải luôn ủy quyền sống tới cùng object gốc.
- Cả hai đều có thể chạy code thật và vì vậy cần cân nhắc side effect.

Nếu đang kiểm thử logic nghiệp vụ của class, thường tốt nhất là **dùng object thật** với dependency mock/fake thay vì mock chính class đó rồi bật `CALLS_REAL_METHODS`.

## 16. `spiedInstance(...)` và partial mock

Mockito có thể tạo spy theo cú pháp quen thuộc:

```java
LegacyCounter real = new LegacyCounter(7);
LegacyCounter partial = spy(real);
```

Cơ chế `MockSettings.spiedInstance(...)` dành cho các trường hợp cấu hình spy nâng cao, nhưng việc đọc code thường dễ hơn với `spy(real)` khi không cần lựa chọn đặc biệt khác.

### Bẫy của `when(spy.method())`

Với spy hoặc mock gọi real methods, cú pháp:

```java
// Có thể thực thi method thật TRONG lúc thiết lập stubbing:
// when(partial.initialValue()).thenReturn(10);
```

có thể chạy method thật trước khi Mockito hoàn thành stubbing. Nếu method truy cập network, database hoặc state chưa hợp lệ, setup test thất bại.

Dùng:

```java
doReturn(10).when(partial).initialValue();
```

khi muốn stub mà không gọi method thật lúc Arrange.

**Nguyên tắc:** partial mocking là công cụ cho mã legacy hoặc characterization test có lý do rõ. Nó không nên là phương án đầu tiên thay cho dependency injection.

## 17. Mock maker và cấu hình theo khả năng của JVM

Mockito có nhiều cơ chế sinh mock (*mock maker*). Trên những môi trường hỗ trợ Mockito 5, inline mock maker thường là lựa chọn mặc định, nhưng một dự án có thể chọn cấu hình khác hoặc chạy trên JVM hạn chế instrumentation.

`MockSettings` ở những phiên bản Mockito hỗ trợ còn có khả năng chọn mock maker **cho một mock cụ thể**, chẳng hạn qua `mockMaker(...)`. Những lựa chọn như inline, subclass hoặc proxy mock maker có giới hạn khác nhau:

| Hướng mock maker | Thường phù hợp | Giới hạn quan trọng |
| --- | --- | --- |
| Inline | Cần mock final class/final method hoặc khả năng nâng cao trong JVM được hỗ trợ. | Phụ thuộc instrumentation/agent và môi trường chạy. |
| Subclass | Mock bằng subclass, thường dễ hiểu với class/interface không final. | Không mock được final class hoặc final method theo cùng cách. |
| Proxy | Mock interface dựa trên JDK proxy trong môi trường hỗ trợ. | Không phải công cụ để mock mọi concrete class. |

Đây là **lựa chọn kỹ thuật nền tảng**, không phải nút chỉnh để giải quyết test không đúng kết quả. Nếu môi trường báo lỗi mock maker:

1. Kiểm tra **phiên bản Mockito** và các dependency tương ứng.
2. Kiểm tra phiên bản JDK, môi trường agent/instrumentation.
3. Xem class đích có final/sealed/native hoặc đặc tính không hỗ trợ không.
4. Cân nhắc mock **interface** thay vì concrete class có hạ tầng phức tạp.
5. Không chuyển toàn bộ suite sang một mock maker khác chỉ để chữa một test khi chưa hiểu tác động.

Không nhầm cấu hình `MockSettings.mockMaker(...)` với **MockedStatic** hoặc **MockedConstruction**: hai công cụ sau là phạm vi chặn lời gọi static/constructor có lifecycle riêng và không tự được bật khi đổi mock maker của một object.

## 18. Invocation listener, logging và các setting chẩn đoán

Mockito có những hook nâng cao để quan sát invocation, chẳng hạn:

- `invocationListeners(...)`: nhận thông tin khi có invocation phù hợp với cơ chế listener.
- `stubbingLookupListeners(...)`: phục vụ chẩn đoán quá trình tìm stubbing.
- `verificationStartedListeners(...)`: hook cho các công cụ quan sát verification.
- `verboseLogging()`: tăng thông tin log khi mock được gọi, trong những phiên bản hỗ trợ.

Những API này thường dành cho **công cụ kiểm thử, framework hoặc quá trình điều tra khó**, không phải cấu hình mặc định của mọi unit test.

### Listener không phải assertion nghiệp vụ

Giả sử requirement là “khi charge thành công phải phát event”:

```java
verify(events).publish(new PaymentCaptured(
        "ORD-81", "PAY-81",
        new BigDecimal("250.00")));
```

đã diễn đạt trực tiếp hợp đồng. Thêm một listener ghi lại mọi invocation của `events` rồi tự đếm số lần bằng list thứ cấp thường tạo sự phức tạp không cần thiết.

Nếu có nhu cầu **instrumentation của bộ test**, listener có thể hữu ích để báo thông tin sâu hơn. Tuy nhiên, phải xử lý:

- phạm vi đăng ký listener;
- dữ liệu nhạy cảm có thể nằm trong arguments;
- các invocation xảy ra lúc setup/stubbing;
- chi phí và khả năng thread-safety;
- lifecycle khi test chạy song song.

### Log quá nhiều có thể làm lộ dữ liệu fixture

Với `verboseLogging()`, những đối số method như email, token, thông tin thanh toán có thể đi vào log. Trong test nên dùng fixture giả, kiểm soát mức log và không ghi bí mật thật. Tăng log là kỹ thuật chẩn đoán, **không làm mock hành xử đúng hơn**.

## 19. Có thể khai báo gì bằng `@Mock` thay vì `withSettings()`?

Khi dùng `MockitoExtension`, một số cài đặt quen thuộc có thể ghi trực tiếp ở annotation:

```java
@ExtendWith(MockitoExtension.class)
class SampleTest {

    @Mock(name = "catalog")
    PricingPort pricing;

    @Mock(answer = Answers.RETURNS_SMART_NULLS)
    CustomerDirectory customers;

    @Mock(stubOnly = true)
    FeatureFlags flags;
}
```

`FeatureFlags` là interface giả định, chẳng hạn `boolean enabled(String key)`. Phần này minh họa **cách khai báo**, không phải SUT hoàn chỉnh.

Dùng `@Mock` khi:

- Mock là field cố định của test.
- Thiết lập annotation đủ diễn đạt.
- `MockitoExtension` đã quản lý lifecycle.

Dùng `mock(Type.class, withSettings()...)` khi:

- Mỗi test cần tạo **cấu hình khác nhau**.
- Cần tạo mock động theo fixture hoặc factory test.
- Cần kết hợp nhiều setting mà annotation không phơi bày hoặc không tiện dùng.
- Muốn ghi rõ tên/answer/stub-only ngay tại điểm tạo object.

Không dùng đồng thời `@Mock PricingPort pricing` và một mock `pricing` khác tạo bằng `withSettings()` rồi quên mock nào đã inject vào SUT. **Một dependency cần có đúng reference được SUT sử dụng**; verification trên mock không được inject sẽ không nói gì về SUT.

## 20. Phân biệt per-mock setting với per-test strictness

Có thể vẽ phạm vi như sau:

```mermaid
flowchart TD
    A[JUnit Jupiter test] --> B[MockitoExtension / MockitoSession]
    B --> C[Strictness của phiên test]
    C --> D[Mock A: PricingPort]
    C --> E[Mock B: PaymentPort]
    C --> F[Mock C: EventPort]
    D --> G[MockSettings: name / defaultAnswer / stubOnly]
    E --> H[MockSettings: name / defaultAnswer]
    F --> I[MockSettings: name / defaultAnswer]
    C --> J[Quy tắc kiểm tra stubbing ở cuối test]
    J --> K[Unused stub / potential mismatch khi được nhận diện]
```

Khi bạn thấy `PotentialStubbingProblem` hoặc `UnnecessaryStubbingException`, hỏi:

1. **Có đúng mock được SUT sử dụng không?** Có thể test tạo mock A nhưng SUT được inject B.
2. **Có stub đặt nhầm đối số không?** Ví dụ `"vip"` khác `"VIP"`.
3. **Có stub thừa trong `@BeforeEach` không?**
4. **Có nhiều `when(...)` cùng method khác đối số không?** Cân nhắc `doReturn`.
5. **Mock có `stubOnly()` không?** Verification sau đó có thể không được hỗ trợ.
6. **Có custom default answer không?** `when(mock.method())` trong Arrange có thể gọi nó.
7. **Có test đang nới strictness toàn lớp để che một lỗi cụ thể không?**

Chỉ sửa đúng setting khi nguyên nhân thực sự là **cấu hình mock**. Nếu SUT gửi sai request hoặc bỏ qua nghiệp vụ, sửa SUT và assertion; settings không phải câu trả lời.

## 21. Từ mục tiêu đến cấu hình: các kịch bản chọn lựa

### Kịch bản A — Kiểm tra phép tính nhưng không quan tâm số lần tra dữ liệu

**Mục tiêu:** price từ dependency phải là `125.00`; SUT tính hai sản phẩm thành `250.00`.

```java
PricingPort prices = mock(
        PricingPort.class,
        withSettings().stubOnly());

when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

// Assert kết quả SUT; KHÔNG verify trên prices.
```

Tốt khi đơn giá là **input đã được giả lập**, còn tương tác đọc giá không phải hợp đồng quan trọng.

### Kịch bản B — Phải gửi đúng yêu cầu thanh toán

**Mục tiêu:** không thể charge sai amount hoặc order ID.

```java
PaymentPort payment = mock(
        PaymentPort.class,
        withSettings().name("payment-gateway"));

// Sau khi SUT chạy:
verify(payment).charge(new ChargeRequest(
        "ORD-81", new BigDecimal("250.00")));
```

Không dùng `stubOnly()` trên payment vì cần lịch sử invocation để verify.

### Kịch bản C — Debug một dependency có API phức tạp

**Mục tiêu:** biết invocation nào chưa được stub.

```java
CustomerDirectory directory = mock(
        CustomerDirectory.class,
        withSettings()
                .name("customer-directory")
                .defaultAnswer(Answers.RETURNS_SMART_NULLS));
```

Đây là công cụ **chẩn đoán**, không có nghĩa mọi nhánh business nên dựa vào smart-null.

### Kịch bản D — Builder có chain dài

**Mục tiêu:** mock builder không dừng sớm khi method trả chính builder.

```java
EmailBuilder builder = mock(
        EmailBuilder.class,
        withSettings().defaultAnswer(Answers.RETURNS_SELF));
```

Nếu logic tạo message là phần cần kiểm thử, **builder thật** thường tốt hơn.

### Kịch bản E — Legacy test có stub dùng chung

**Mục tiêu:** một fixture legacy chưa thể tách ngay.

```java
lenient().when(pricing.unitPrice("LEGACY"))
        .thenReturn(new BigDecimal("10.00"));
```

Chỉ chọn khi có lý do rõ, và ưu tiên xử lý fixture để bỏ lenient về sau.

### Kịch bản F — Chạy một phần method thật

**Mục tiêu:** test characterization cho class cũ khó refactor.

```java
LegacyCounter counter = mock(
        LegacyCounter.class,
        withSettings()
                .useConstructor(7)
                .defaultAnswer(Answers.CALLS_REAL_METHODS));
```

Dùng cẩn trọng; method/constructor thật có thể tạo side effect ngoài test.

## 22. Bẫy khi trộn spy, deep stub và strict stubbing

Một số vấn đề nảy sinh không phải vì một setting sai, mà vì **tổ hợp quá nhiều setting**:

- Spy/`CALLS_REAL_METHODS` có thể chạy method thật trong lúc `when(...)` stubbing.
- Deep stubs tạo nhiều mock lồng nhau; test khó biết **instance nào** đã được verify.
- Lenient mock có thể che một số dấu hiệu unused/mismatch.
- `stubOnly()` chủ ý không giữ invocation history; không thể ghép thêm verification trên chính mock rồi mong nó hoạt động.
- Custom default answer có thể trả mock mới cho các lời gọi chưa stub, vô tình làm test **không nhận ra một dependency còn thiếu dữ liệu**.
- `extraInterfaces` và mock maker đặc biệt có thể phụ thuộc khả năng runtime.
- Verbose logging/listeners có thể tạo nhiều output hoặc sự kiện ngoài điều test cần khẳng định.

**Khuyến nghị thiết kế:** mock chỉ nên cung cấp dữ liệu hoặc quan sát ranh giới. Nếu một test cần kết hợp `RETURNS_DEEP_STUBS`, `CALLS_REAL_METHODS`, nhiều `Answer`, `lenient` và listeners để chạy qua một phương thức nghiệp vụ, đó thường là tín hiệu **phụ thuộc đang quá chặt**. Cân nhắc interface nhỏ, factory, adapter hoặc fake có trạng thái minh bạch hơn.

## 23. Khi nào settings không đủ và phải đổi kiến trúc?

### SUT tự tạo phụ thuộc bằng `new`

```java
class CheckoutService {
    Receipt checkout() {
        Gateway gateway = new HttpGateway();
        // ...
        return null;
    }
}
```

Test có tạo:

```java
Gateway gateway = mock(
        Gateway.class,
        withSettings().name("fake-gateway"));
```

thì SUT **không tự sử dụng** mock đó, vì nó đã tự tạo `HttpGateway`. Không có setting nào trên mock local làm Java `new` trong SUT tự đổi reference.

Cách tốt hơn:

```java
class CheckoutService {
    private final Gateway gateway;

    CheckoutService(Gateway gateway) {
        this.gateway = gateway;
    }
}
```

Sau đó tạo **SUT thật** với mock gateway được inject. Construction mocking có thể là phương án tạm thời cho legacy khó sửa, nhưng không nên thay thế DI khi có thể refactor.

### SUT gọi static helper toàn cục

`MockSettings` cho một object không tự chặn `LegacyUtils.calculate(...)`. Nếu test cần điều khiển static call, hãy cân nhắc adapter/factory; `MockedStatic` là công cụ khác, có phạm vi và lifecycle riêng.

### SUT chạy trên thread khác

Mock settings không tự đồng bộ `CompletableFuture` hoặc executor. Nếu `verify` chạy trước khi worker hoàn thành, test vẫn có thể flaky. Hãy inject `Executor`/scheduler hoặc chờ future completion có giới hạn; không dùng `lenient` hay `verboseLogging` để chữa race.

### Spring AOP proxy

Một Spring proxy thông thường không tự là Mockito mock chỉ vì `@Autowired`. `verify(proxy)` có thể ném `NotAMockException`. Cần verify **đúng mock dependency** hoặc xác định spy target phù hợp, không dùng `withSettings()` như cách thay thế Spring bean setup.

## 24. Chẩn đoán lỗi bằng triệu chứng

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng sửa |
| --- | --- | --- |
| `NotAMockException` khi `verify(bean)` | Bean là object thật hoặc Spring AOP proxy, không phải Mockito mock. | Verify mock đúng; dùng test đúng tầng. |
| `CannotVerifyStubOnlyMock` hoặc thông báo tương tự | Mock được tạo `stubOnly()`. | Bỏ stub-only nếu thật sự cần verify; nếu không, assert kết quả SUT. |
| `UnnecessaryStubbingException` | Test có stub không dùng, thường do setup quá rộng. | Bỏ/chuyển stub, không bật lenient diện rộng. |
| `PotentialStubbingProblem` | Invocation lệch đối số so với stub cùng method trong strictness phù hợp. | So sánh input, matcher, overload, `doReturn` nhiều nhánh. |
| `NullPointerException` từ SUT sau lời gọi mock | Method chưa stub hoặc trả `null` theo default answer. | Stub dữ liệu đúng hoặc bảo vệ SUT theo hợp đồng. |
| `AssertionError` ngay trong Arrange | Custom default answer ném lỗi khi `when(mock.method())` được đánh giá. | Dùng `doReturn` hoặc thay cách thiết lập. |
| Mock class final không tạo được | Mock maker/JVM không hỗ trợ trường hợp. | Kiểm tra runtime, mock maker hoặc tách interface. |
| Mất invocation khi test verify | Verify trên mock khác, hoặc dùng `stubOnly()`, hoặc task chưa chạy. | Kiểm tra reference, lifecycle và thời điểm. |
| Stubbing deep chain quá dài | Mock lồng nhau và coupling với call chain. | Tách seam/dependency hoặc dùng fake. |
| Spy gọi network trong Arrange | `when(spy.method())` chạy method thật. | `doReturn/doThrow` và tránh spy hạ tầng nếu có thể. |

Đừng sửa tất cả lỗi bằng `defaultAnswer(RETURNS_MOCKS)`, `lenient()` hoặc `verboseLogging()`. Những settings này có thể làm test đổi triệu chứng mà không sửa nguyên nhân.

## 25. Một quy trình chọn `MockSettings` an toàn

```mermaid
flowchart TD
    A[Test cần mock dependency] --> B{Chỉ cần stub dữ liệu?}
    B -->|Có| C{Có cần verify invocation trên mock đó?}
    C -->|Không| D[Cân nhắc stubOnly]
    C -->|Có| E[Mock thông thường]
    B -->|Không| E
    D --> F{Có vấn đề khi chưa stub?}
    E --> F
    F -->|Có| G[Ưu tiên stub đúng dữ liệu, sau đó xem defaultAnswer]
    F -->|Không| H{Cần tùy chọn đặc biệt?}
    G --> H
    H -->|Tên để debug| I[name]
    H -->|Builder fluent| J[RETURNS_SELF]
    H -->|Legacy real methods| K[Spy/useConstructor, xem side effect]
    H -->|Không| L[Giữ cấu hình tối giản]
    I --> M[Gọi SUT thật, assert kết quả]
    J --> M
    K --> M
    L --> M
    M --> N[Verify các tương tác thuộc hợp đồng]
    N --> O[Chẩn đoán strictness mà không nới rộng vô cớ]
```

### Mục tiêu của sơ đồ

- Không bắt đầu từ `withSettings().lenient()`.
- Không chọn deep stubs chỉ vì chain dài.
- Không dùng stub-only nếu sẽ verify.
- Không chọn partial mock nếu thực ra có thể tạo SUT thật với dependency giả.
- Không quên test **kết quả nghiệp vụ** sau khi cấu hình mock.

## 26. Checklist dùng trong code review

1. **Cấu hình có lý do nghiệp vụ hoặc lý do chẩn đoán rõ không?**
2. **Có đang mock dependency thay vì mock chính SUT không?**
3. **Nếu chỉ cần dữ liệu**, `mock()` thông thường có đủ không, hay `stubOnly()` thực sự có lợi?
4. **Nếu cần verify**, mock có lưu invocation và chính reference đó được inject vào SUT không?
5. **`name(...)` có phản ánh vai trò** thay vì tên chung chung?
6. **`defaultAnswer(...)` có che thiếu stub hoặc trả dữ liệu giả không hợp lệ không?**
7. **Nếu dùng smart-null**, có hiểu nó không bảo đảm mọi kiểu tham chiếu đều được mock không?
8. **Nếu dùng deep stubs**, có thể thay bằng interface nhỏ hoặc mock tường minh không?
9. **Nếu dùng `RETURNS_SELF`**, builder có đúng kiểu trả về cho chaining không?
10. **Nếu dùng custom `Answer`**, có side effect hoặc thuật toán nghiệp vụ bị copy vào test không?
11. **Nếu default answer có thể ném lỗi**, có dùng `doReturn` khi khai báo stub không?
12. **Nếu dùng `stubOnly()`**, có vô tình gọi `verify`/captor trên mock đó không?
13. **Nếu có lenient**, có thể bỏ stub thừa hoặc chuyển stubbing vào test riêng không?
14. **Phân biệt per-mock `MockSettings` với `@MockitoSettings` của JUnit 5** chưa?
15. **Nếu dùng spy/constructor thật**, có side effect khó kiểm soát không?
16. **Nếu dùng mock maker đặc biệt**, dependency và JVM có hỗ trợ không?
17. **Nếu bật verbose logging/listeners**, có dữ liệu nhạy cảm bị ghi ra không?
18. **Nếu test cần Spring AOP/static/async**, có dùng đúng công cụ thay vì thay đổi mock settings vô ích không?
19. **Assertion kết quả của SUT thật có mặt không**, hay test chỉ chứng minh Mockito trả giá trị đã stub?
20. **Verification có tối thiểu và thuộc hợp đồng không**, tránh khóa helper hoặc thứ tự không cần thiết?

## 27. Câu hỏi tự kiểm tra

**1. `MockSettings` và `@MockitoSettings` khác nhau như thế nào?**  
`MockSettings` mô tả cách tạo **một Mockito mock**, chẳng hạn tên/default answer/stub-only. `@MockitoSettings` cấu hình một số chính sách của MockitoExtension ở **cấp test/class**, điển hình là strictness.

**2. Khi nào `name("payment-gateway")` có ích?**  
Khi có nhiều mock hoặc thông báo lỗi khó xác định object nào liên quan. Nó chỉ cải thiện chẩn đoán, không thay reference hay cách DI hoạt động.

**3. `RETURNS_DEFAULTS` có thể làm test pass sai trong trường hợp nào?**  
Khi method trả primitive như `int` mặc định thành `0` và `0` vẫn là giá trị hợp lệ để assertion quá rộng đi qua. Cần stub dữ liệu có chủ đích và assert kết quả SUT.

**4. `RETURNS_SMART_NULLS` có tự tạo mọi object trả về thật không?**  
Không. Nó là chiến lược chẩn đoán cho một số giá trị không stub, tùy kiểu mockable; không phải factory dữ liệu nghiệp vụ hay bảo đảm mọi return type đều non-null.

**5. Vì sao `RETURNS_DEEP_STUBS` có thể khiến test giòn?**  
Vì test biết chi tiết chain nội bộ `api.a().b().c()`. Refactor thành một cổng đơn giản khác có thể làm test hỏng dù hành vi bên ngoài không đổi.

**6. `RETURNS_SELF` có làm `builder.build()` tự sinh object đúng không?**  
Không. Nó giúp một số method fluent trả về chính mock, còn `build()` cần behavior thật hoặc stub riêng theo hợp đồng.

**7. `stubOnly()` khác mock thông thường thế nào?**  
Nó cho phép stubbing nhưng không giữ invocation history cho verification; không dùng `verify` hoặc captor trên mock stub-only.

**8. Nếu test phải verify `pricing.unitPrice("BOOK")`, có nên bật `stubOnly()`?**  
Không. Dùng mock thông thường. Chỉ chọn stub-only nếu tương tác trên dependency đó không cần được kiểm tra.

**9. Vì sao custom default answer ném lỗi có thể khiến `when(mock.method())` thất bại ngay?**  
Java đánh giá lời gọi mock trước khi `when(...)` được thực thi. Dùng `doReturn(...).when(mock).method(...)` để tránh gọi default answer trong Arrange.

**10. Có nên bật `Strictness.LENIENT` trên mọi mock để tránh `UnnecessaryStubbingException` không?**  
Không. Nên xóa hoặc chuyển stub thừa sang test cần dùng; lenient chỉ là ngoại lệ có lý do rõ và giới hạn phạm vi.

**11. `serializable()` có chứng minh dữ liệu sản phẩm đã được lưu bền vững không?**  
Không. Nó cấu hình khả năng serialization của test double theo điều kiện hỗ trợ, không thay integration test với storage hoặc DTO thật.

**12. `extraInterfaces(...)` thay đổi gì?**  
Nó tạo một mock có thể implement thêm interface được chỉ định. Không tạo hai mock độc lập và không sửa class sản phẩm.

**13. `useConstructor(...)` có nguy cơ gì?**  
Nó có thể chạy constructor thật, tạo I/O, đọc môi trường hoặc đổi global state. Chỉ dùng khi cần và kiểm soát được side effect.

**14. Vì sao `when(spy.method())` đôi khi nguy hiểm?**  
Nó có thể gọi method thật ngay khi stubbing. `doReturn`/`doThrow` thường thích hợp hơn cho spy khi không muốn side effect lúc Arrange.

**15. Mock maker có phải cùng cơ chế với `MockedStatic` và `MockedConstruction` không?**  
Không. Mock maker là cơ chế sinh mock; static/construction mocking là các API phạm vi riêng để chặn lời gọi. Khả năng của chúng còn phụ thuộc mock maker/JVM.

**16. Listener có thể thay `verify(payment).charge(...)` không?**  
Không nên. Listener là công cụ instrument/debug; `verify` diễn đạt trực tiếp hợp đồng tương tác.

**17. Nếu SUT tự `new Gateway()`, việc tạo `mock(Gateway.class, withSettings()...)` có tự thay nó không?**  
Không. SUT phải nhận đúng mock bằng DI/factory hoặc có giải pháp chặn constructor đặc biệt cho legacy.

**18. Nếu `verify(bean)` ném `NotAMockException` trong Spring test, nên tăng strictness không?**  
Không. Kiểm tra bean có phải Mockito mock hay là Spring AOP proxy thường; verify mock đúng ở ranh giới phụ thuộc.

**19. Khi một test chỉ assert mock trả dữ liệu đã stub mà không gọi SUT, vấn đề gì?**  
Nó kiểm tra cơ chế Mockito thay vì logic nghiệp vụ. Test cần gọi SUT thật, assert kết quả và verify hiệu ứng cần thiết.

**20. Nguyên tắc chọn `MockSettings` quan trọng nhất là gì?**  
**Cấu hình ít nhất nhưng đúng mục tiêu**: đặt tên khi cần debug, đổi default answer khi có lý do, chỉ chọn stub-only khi không verify, giữ strictness để tìm setup sai và tránh partial/deep mocks nếu có thể inject dependency rõ ràng.

**Kết luận:** `MockSettings` mở rộng khả năng tạo test double của Mockito, nhưng **không làm một test tốt lên chỉ vì có nhiều settings**. Với phần lớn unit test Java, một SUT thật được inject mock/stub/fake đơn giản, assertions về kết quả và verification vừa đủ là lựa chọn bền vững. Khi thực sự cần nâng cao, dùng `withSettings().name(...)` cho chẩn đoán, `defaultAnswer(...)` cho fallback được hiểu rõ, `stubOnly()` cho dependency chỉ đọc, hoặc các lựa chọn legacy/strictness có phạm vi hẹp. Hãy kiểm tra **mock nào SUT thật sự dùng**, hiểu lifecycle JUnit và tránh để cấu hình nâng cao che lỗi nghiệp vụ hay tạo test dễ vỡ khi refactor.
