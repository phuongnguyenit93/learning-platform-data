# Phát hiện test vẫn thành công khi bỏ mất xử lý nghiệp vụ

## 1. Một test xanh có thể không kiểm tra điều quan trọng nhất

Giả sử dịch vụ thanh toán phải giảm 10% cho khách hàng VIP và gửi yêu cầu thu đúng số tiền tới cổng thanh toán. Một unit test Mockito chỉ viết:

```java
when(customerTierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);

CheckoutResult result = service.checkout(vipCart);

assertNotNull(result);
verify(customerTierPort).tierOf("C-VIP");
```

Test này có vẻ tốt: có Arrange, Act, Assert và `verify(...)`. Nhưng nếu lập trình viên **bỏ hẳn bước áp dụng giảm giá**, hoặc **xóa lệnh gọi cổng thanh toán**, test vẫn có thể xanh. Nó chỉ đòi một kết quả khác `null` và một lời gọi tra cứu hạng khách hàng; nó **không đòi số tiền đúng hay việc thu tiền đã xảy ra**.

Đó là một dạng *false confidence*: test chạy thành công nhưng không đủ nhạy để phát hiện lỗi nghiệp vụ mà ta tin nó đang bảo vệ.

**Mục tiêu bài học:** chủ động đặt câu hỏi:

> Nếu loại bỏ một xử lý nghiệp vụ quan trọng khỏi SUT, test nào phải chuyển từ xanh sang đỏ, và vì sao?

Bài thuộc chương **Chất lượng bài kiểm thử** của module thực hành test double và Mockito trong Java. Ta sẽ dùng phép thử **bỏ xử lý có chủ đích** (*negative control*, một hình thức thử đột biến mã nguồn) để xác định assertion nào thiếu, đồng thời phân biệt kiểm tra kết quả với kiểm chứng tương tác tại ranh giới.

Sau bài này, bạn có thể:

1. Phát hiện test có nhiều mock/stub nhưng không kiểm tra quy tắc nghiệp vụ.
2. Tạo một phép thay đổi có chủ đích khiến kết quả đáng lẽ khác đi.
3. Giải thích vì sao code coverage cao chưa đủ chứng minh test có giá trị.
4. Cải thiện test bằng expected độc lập, dữ liệu phân biệt nhánh, assertion về kết quả **và** side effect.
5. Sử dụng Mockito, `ArgumentCaptor` và công cụ mutation testing khi phù hợp mà không oververify.

## 2. Phân biệt code chạy qua với lỗi được phát hiện

**Code coverage** trả lời “dòng/nhánh nào được thực thi khi chạy test?”. Nó không tự trả lời “test có thất bại nếu hành vi tại dòng/nhánh đó sai không?”.

Ví dụ:

```java
long discount = pricingPolicy.discountVnd(subtotal, tier);
paymentGateway.charge(customerId, subtotal - discount);
return new CheckoutResult(subtotal, discount, subtotal - discount);
```

Một test gọi `checkout(...)` sẽ chạy qua những dòng này; nhưng nếu nó chỉ assert `result != null`, việc thay `discount` bằng `0` hoặc xóa `paymentGateway.charge(...)` có thể không khiến test thất bại.

| Khái niệm | Câu hỏi trả lời | Điều **không** được suy ra |
| --- | --- | --- |
| Line coverage | Dòng code có được chạy qua? | Assertion có nhạy với bug tại dòng đó? |
| Branch coverage | Các nhánh điều kiện có được đi qua? | Giá trị hoặc effect của mỗi nhánh đã đúng? |
| Assertion | Kết quả quan sát có khớp kỳ vọng? | Có bao phủ mọi điều kiện biên hay side effect? |
| Interaction verification | Mock có nhận lời gọi theo hợp đồng? | Nội dung tính toán trước lời gọi chắc chắn đúng, nếu matcher quá rộng? |
| Mutation testing | Test có phát hiện một thay đổi hành vi được chủ động đưa vào code? | Mọi bug ngoài đời đều sẽ được phát hiện? |

**Mutation testing** tạo các phiên bản mã bị thay đổi nhỏ, gọi là *mutant*: đổi điều kiện, thay giá trị, xóa lời gọi, thay phép toán... Sau đó chạy test để xem có test nào thất bại.

- **Killed mutant:** Một test phát hiện thay đổi (thất bại theo cách được hệ thống mutation testing xác nhận).
- **Survived mutant:** Các test chạy với mutant nhưng vẫn pass; có thể vì assertion chưa nhạy hoặc trường hợp đó không được kích hoạt.
- **No coverage / not exercised:** Test không đi tới đoạn mutant; cần dữ liệu hoặc test thích hợp.
- **Equivalent mutant:** Mã đã đổi nhưng hành vi quan sát được không thay đổi đối với mọi input hợp lệ; test không thể phân biệt.
- **Timeout/error:** Kết quả cần xem xét riêng; không phải mọi timeout đều là bằng chứng assertion chất lượng.

Một mutant sống sót là **tín hiệu cần điều tra**, không phải kết luận tự động rằng test chắc chắn sai. Ta phải kiểm tra thay đổi có thực sự đại diện cho hành vi cần bảo vệ, có thể quan sát được hay không.

## 3. Quy trình kiểm tra “bỏ xử lý mà test vẫn xanh”

```mermaid
flowchart TD
    A["Chọn một quy tắc nghiệp vụ quan trọng"] --> B["Xác định kết quả/side effect có thể quan sát"]
    B --> C["Chạy bộ test trên mã nguyên bản: phải xanh"]
    C --> D["Tạm bỏ hoặc làm sai đúng một xử lý"]
    D --> E["Chạy lại đúng các test liên quan"]
    E --> F{"Có test chuyển sang đỏ?"}
    F -->|Có| G["Đọc lý do đỏ: assertion hợp đồng hay lỗi phụ?"]
    F -->|Không| H["Thiếu coverage, dữ liệu phân biệt hoặc assertion?"]
    H --> I["Bổ sung test quan sát kết quả/effect"]
    G --> J["Khôi phục mã nguyên bản"]
    I --> J
    J --> K["Chạy test gốc; xác nhận lại xanh"]
```

**Không để mutant trong production.** Đây là phép thử tạm thời tại môi trường kiểm thử được kiểm soát; cần khôi phục code nguyên bản sau mỗi thay đổi. Thử **một lỗi tại một thời điểm** để biết chính xác assertion nào đang bảo vệ hành vi nào.

### 3.1. Chọn dữ liệu có khả năng “giết” mutant

Nếu muốn kiểm tra “VIP giảm 10%”, đừng dùng subtotal `0` hoặc chỉ test khách `REGULAR`. Dữ liệu phải tạo ra **sự khác biệt quan sát được** giữa code đúng và code đã bỏ giảm giá.

Ví dụ:

| Kịch bản | Tính đúng | Nếu bỏ giảm giá | Có khả năng phân biệt? |
| --- | ---: | ---: | --- |
| REGULAR, subtotal 200.000 | Giảm 0 | Giảm 0 | **Không** |
| VIP, subtotal 200.000 | Giảm 20.000 | Giảm 0 | **Có** |
| VIP, subtotal 9 | Giảm 0 do làm tròn xuống | Giảm 0 | **Không** |
| VIP, subtotal 999 | Giảm 99 | Giảm 0 | **Có**, còn kiểm tra làm tròn |

Một test có thể chạy qua đúng nhánh VIP nhưng vẫn không bắt được mutant “bỏ giảm giá” nếu input khiến mức giảm hợp lệ bằng 0. Đây là lý do **test data quan trọng như assertion**.

## 4. Ví dụ nghiệp vụ Java 17: giỏ hàng, giảm giá và thanh toán

Ta xây dựng một ví dụ tự chứa để đánh giá chất lượng unit test.

Quy tắc **giả định**:

- Giỏ hàng có ít nhất một dòng; mã khách hàng, SKU phải có nội dung.
- Đơn giá và số lượng mỗi dòng phải dương.
- Tổng tiền hàng bằng tổng đơn giá nhân số lượng.
- Khách hàng `REGULAR` không giảm giá; `VIP` giảm 10%, bỏ phần lẻ VND.
- Dịch vụ yêu cầu cổng thanh toán thu **đúng số tiền sau giảm giá**.
- Chỉ trả `CheckoutResult` thành công nếu lời gọi thu tiền không ném lỗi.

Những con số này dùng cho việc học Mockito, không đại diện một chính sách bán hàng thực tế.

### 4.1. Value object thật: `CartLine`

File `src/main/java/com/example/checkout/CartLine.java`:

```java
package com.example.checkout;

public record CartLine(String sku, long unitPriceVnd, int quantity) {
    public CartLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (unitPriceVnd <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Price and quantity must be positive");
        }
    }

    public long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
```

Không mock `CartLine.lineTotalVnd()`; nếu làm vậy ta không phát hiện được bug “bỏ phép nhân với số lượng”.

### 4.2. Aggregate thật: `Cart`

File `src/main/java/com/example/checkout/Cart.java`:

```java
package com.example.checkout;

import java.util.List;
import java.util.Objects;

public record Cart(String customerId, List<CartLine> lines) {
    public Cart {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart must not be empty");
        }
        lines = List.copyOf(lines);
    }

    public long subtotalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }
}
```

`Cart` chạy code thật: kiểm tra đầu vào, chụp bản sao bất biến của danh sách và cộng dòng hàng. `List.copyOf` cũng từ chối phần tử `null`. Trong test có thể dựng object ngắn gọn bằng factory, nhưng factory phải tạo **object thật**.

### 4.3. Policy miền thật

File `src/main/java/com/example/checkout/CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

File `src/main/java/com/example/checkout/DiscountPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class DiscountPolicy {
    public long discountVnd(long subtotalVnd, CustomerTier tier) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }
        Objects.requireNonNull(tier, "tier");
        return switch (tier) {
            case REGULAR -> 0L;
            case VIP -> Math.multiplyExact(subtotalVnd, 10L) / 100L;
        };
    }
}
```

`DiscountPolicy` không có I/O hoặc phụ thuộc môi trường. Vì vậy trong unit test service, hãy dùng `new DiscountPolicy()`, không dùng `@Mock DiscountPolicy`. Các bài kiểm tra độc lập về invariant và tỷ lệ giảm cũng nên chạy thật policy.

### 4.4. Hai port có trách nhiệm riêng

File `src/main/java/com/example/checkout/CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

File `src/main/java/com/example/checkout/PaymentGateway.java`:

```java
package com.example.checkout;

public interface PaymentGateway {
    void charge(String customerId, long amountVnd);
}
```

Trong production, `CustomerTierPort` có thể truy vấn repository; `PaymentGateway` có thể gọi HTTP. Trong unit test service, Mockito thay hai **ranh giới I/O** này để cung cấp tier giả và quan sát yêu cầu thu tiền. Interface gateway dùng method `void` cho mục đích bài học; lỗi thanh toán được mô phỏng bằng exception.

### 4.5. Kết quả và SUT

File `src/main/java/com/example/checkout/CheckoutResult.java`:

```java
package com.example.checkout;

public record CheckoutResult(
        long subtotalVnd,
        long discountVnd,
        long chargedVnd) {}
```

File `src/main/java/com/example/checkout/CheckoutService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutService {
    private final CustomerTierPort customerTierPort;
    private final PaymentGateway paymentGateway;
    private final DiscountPolicy discountPolicy;

    public CheckoutService(
            CustomerTierPort customerTierPort,
            PaymentGateway paymentGateway,
            DiscountPolicy discountPolicy) {
        this.customerTierPort =
                Objects.requireNonNull(customerTierPort, "customerTierPort");
        this.paymentGateway =
                Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.discountPolicy =
                Objects.requireNonNull(discountPolicy, "discountPolicy");
    }

    public CheckoutResult checkout(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long subtotalVnd = cart.subtotalVnd();
        CustomerTier tier = Objects.requireNonNull(
                customerTierPort.tierOf(cart.customerId()),
                "Customer tier is missing");

        long discountVnd =
                discountPolicy.discountVnd(subtotalVnd, tier);
        long chargedVnd =
                Math.subtractExact(subtotalVnd, discountVnd);

        // Đây là side effect bắt buộc của nghiệp vụ checkout.
        paymentGateway.charge(cart.customerId(), chargedVnd);

        return new CheckoutResult(
                subtotalVnd, discountVnd, chargedVnd);
    }
}
```

**Hai kết quả khác nhau phải được bảo vệ:**

1. **Kết quả tính toán:** `CheckoutResult` phản ánh đúng subtotal, discount và charged amount.
2. **Tương tác nghiệp vụ:** Cổng thanh toán thật sự được yêu cầu thu đúng số tiền của đúng khách hàng.

Chỉ assert kết quả có thể bỏ sót lỗi “xóa lệnh gọi thanh toán”. Chỉ verify gateway với matcher rộng có thể bỏ sót lỗi “tính sai số tiền”. Kết hợp hai assertion ở nơi hợp đồng yêu cầu sẽ mạnh hơn.

## 5. Test yếu: nhìn đúng cấu trúc nhưng không giết được mutant

Đây là **một test cố ý kém chất lượng** để phân tích; nó có thể chạy nhưng **không phải ví dụ nên giữ nguyên trong test suite**:

```java
@Test
void weakTestDoesNotProtectDiscountOrCharge() {
    Cart cart = new Cart("C-VIP", List.of(
            new CartLine("BOOK", 80_000L, 2),
            new CartLine("PEN", 20_000L, 2)));

    when(customerTierPort.tierOf("C-VIP"))
            .thenReturn(CustomerTier.VIP);

    CheckoutResult result = service.checkout(cart);

    assertNotNull(result);
    verify(customerTierPort).tierOf("C-VIP");
}
```

Giả định test nằm trong một class đã có `service` và mock port, với các import JUnit/Mockito thích hợp. Test sẽ tiếp tục pass nếu:

- SUT thay `discountVnd` bằng `0L` nhưng vẫn hỏi tier.
- SUT bỏ `paymentGateway.charge(...)` nhưng vẫn tạo result.
- SUT truyền `subtotalVnd` thay vì `chargedVnd` vào gateway.

Vì sao? `assertNotNull(result)` không so sánh bất kỳ con số nào; `verify(customerTierPort)` chỉ nói **cổng tra tier được gọi**, không nói **quyết định VIP được áp dụng** hoặc **đã thu tiền đúng**.

### 5.1. Một test còn yếu hơn: mock chính SUT

```java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(any(Cart.class)))
        .thenReturn(new CheckoutResult(200_000L, 20_000L, 180_000L));

assertEquals(
        new CheckoutResult(200_000L, 20_000L, 180_000L),
        service.checkout(cart));
```

Đây cũng là ví dụ **không được khuyến nghị**: test chỉ xác nhận Mockito trả giá trị đã được test khai báo. Không một dòng nghiệp vụ nào của `CheckoutService` được chạy. Test có thể xanh ngay cả khi implementation thật bị xóa hoàn toàn.

Đừng mock **đơn vị đang kiểm thử** chỉ để viết assertion lên phương thức đã stub của chính nó.

## 6. Test mạnh: expected độc lập và verify side effect cần thiết

Đặt file `src/test/java/com/example/checkout/CheckoutServiceTest.java`. Ví dụ dùng **Java 17, JUnit Jupiter và Mockito**:

```java
package com.example.checkout;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock CustomerTierPort customerTierPort;
    @Mock PaymentGateway paymentGateway;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
                customerTierPort,
                paymentGateway,
                new DiscountPolicy()); // Dùng policy thật.
    }

    private static Cart vipCart() {
        return new Cart("C-VIP", List.of(
                new CartLine("BOOK", 80_000L, 2),
                new CartLine("PEN", 20_000L, 2)));
    }

    @Test
    void chargesVipDiscountedTotalAndReturnsCorrectBreakdown() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);

        CheckoutResult actual = service.checkout(vipCart());

        // 80.000*2 + 20.000*2 = 200.000;
        // VIP giảm 20.000, số tiền phải thu 180.000.
        assertEquals(
                new CheckoutResult(200_000L, 20_000L, 180_000L),
                actual);
        verify(paymentGateway).charge("C-VIP", 180_000L);
    }

    @Test
    void doesNotDiscountRegularCustomer() {
        Cart cart = new Cart("C-REG", List.of(
                new CartLine("BOOK", 75_000L, 2)));
        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutResult actual = service.checkout(cart);

        assertEquals(
                new CheckoutResult(150_000L, 0L, 150_000L),
                actual);
        verify(paymentGateway).charge("C-REG", 150_000L);
    }

    @Test
    void calculatesVipDiscountWithTruncatedFraction() {
        Cart cart = new Cart("C-EDGE", List.of(
                new CartLine("PEN", 999L, 1)));
        when(customerTierPort.tierOf("C-EDGE"))
                .thenReturn(CustomerTier.VIP);

        CheckoutResult actual = service.checkout(cart);

        // 10% * 999 = 99,9 VND -> bỏ phần lẻ thành 99 VND.
        assertEquals(
                new CheckoutResult(999L, 99L, 900L),
                actual);
        verify(paymentGateway).charge("C-EDGE", 900L);
    }

    @Test
    void propagatesChargeFailureInsteadOfReturningSuccess() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);
        doThrow(new IllegalStateException("Payment unavailable"))
                .when(paymentGateway)
                .charge("C-VIP", 180_000L);

        IllegalStateException error =
                assertThrows(IllegalStateException.class,
                        () -> service.checkout(vipCart()));

        assertEquals("Payment unavailable", error.getMessage());
        verify(paymentGateway).charge("C-VIP", 180_000L);
    }

    @Test
    void doesNotChargeWhenTierLookupFails() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenThrow(new IllegalStateException("Tier service down"));

        assertThrows(IllegalStateException.class,
                () -> service.checkout(vipCart()));

        verifyNoInteractions(paymentGateway);
    }
}
```

### 6.1. Test nào bắt được lỗi nào?

| Sự cố được tạo có chủ đích | Test sẽ bị ảnh hưởng | Assertion phát hiện |
| --- | --- | --- |
| Bỏ toàn bộ giảm giá VIP | `chargesVipDiscountedTotal...` | `CheckoutResult` mong giảm 20.000 |
| Lấy subtotal thay vì số sau giảm để thu tiền | `chargesVipDiscountedTotal...` | `verify(...).charge("C-VIP", 180_000L)` |
| Xóa lời gọi `paymentGateway.charge(...)` | Các test thành công và test lỗi gateway | `verify(...)` thất bại; `assertThrows(...)` không bắt được lỗi |
| Nhầm REGULAR thành VIP | `doesNotDiscountRegularCustomer` | Mong discount 0 và thu 150.000 |
| Dùng làm tròn lên thay vì bỏ phần lẻ | `calculatesVipDiscountWithTruncatedFraction` | Mong discount 99 và thu 900 |
| Bỏ lan truyền lỗi gateway | `propagatesChargeFailure...` | `assertThrows(...)` thất bại nếu SUT nuốt lỗi |
| Vẫn charge khi tier lookup thất bại | `doesNotChargeWhenTierLookupFails` | `verifyNoInteractions(paymentGateway)` |

Đây là **bảng kỳ vọng về khả năng phát hiện**, không phải báo cáo đã chạy mutation testing. Các kết luận cần được kiểm chứng bằng chạy test thực tế trong dự án khi sang bước QA/build.

### 6.2. Vì sao cần cả output lẫn interaction?

`CheckoutResult` là dữ liệu trả về; lời gọi `PaymentGateway.charge(...)` là side effect. SUT có thể tính đúng kết quả nhưng bỏ side effect, hoặc gọi gateway đúng một lần với **sai số tiền**. Hai dạng assertion bảo vệ hai phần khác nhau của hợp đồng.

Tuy nhiên, không cần xác minh mọi helper như `cart.subtotalVnd()` hoặc `discountPolicy.discountVnd(...)` đã được gọi mấy lần. Chỉ cần code thật được thực thi và kết quả đúng. Việc verify pure helper theo từng bước chỉ làm test gắn chặt vào cách cài đặt.

## 7. Giữ logic miền thật: test bảo vệ cả invariant và phép tính

Nếu chỉ dựa vào test service, một số lỗi constructor hoặc phép tính biên có thể chưa có dữ liệu để phát hiện. Ta có thể viết các test miền **không sử dụng Mockito**.

File `src/test/java/com/example/checkout/CartAndDiscountPolicyTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CartAndDiscountPolicyTest {
    @Test
    void lineTotalMultipliesUnitPriceByQuantity() {
        assertEquals(30_000L,
                new CartLine("PEN", 10_000L, 3).lineTotalVnd());
    }

    @Test
    void subtotalAddsEveryLine() {
        Cart cart = new Cart("C-1", List.of(
                new CartLine("A", 25_000L, 3),
                new CartLine("B", 10_000L, 2)));

        assertEquals(95_000L, cart.subtotalVnd());
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new CartLine("PEN", 10_000L, 0));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> new Cart("C-1", List.of()));
    }

    @Test
    void doesNotExposeMutableInputList() {
        List<CartLine> source = new ArrayList<>();
        source.add(new CartLine("A", 10_000L, 1));
        Cart cart = new Cart("C-1", source);

        source.add(new CartLine("B", 20_000L, 1));

        assertEquals(10_000L, cart.subtotalVnd());
        assertEquals(1, cart.lines().size());
    }

    @Test
    void discountPolicyKeepsRegularAndDiscountsVip() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(0L,
                policy.discountVnd(200_000L, CustomerTier.REGULAR));
        assertEquals(20_000L,
                policy.discountVnd(200_000L, CustomerTier.VIP));
        assertEquals(99L,
                policy.discountVnd(999L, CustomerTier.VIP));
    }
}
```

Nếu ai đó xóa kiểm tra `quantity <= 0` trong `CartLine`, test `rejectsNonPositiveQuantity` sẽ chuyển đỏ. Nếu bỏ phép nhân số lượng hoặc phép cộng dòng hàng, những expected cụ thể sẽ khác.

**Không dùng Mockito để giả lập chính kết quả miền cần kiểm tra.** Mock `CartLine` và stub `lineTotalVnd()` có thể khiến một bug trong phép nhân tồn tại mà test vẫn xanh.

## 8. Thí nghiệm bỏ xử lý từng bước (negative control)

Sau khi các test gốc xanh, có thể chủ động tạo một lỗi **tạm thời, độc lập** để kiểm tra chất lượng.

### Thí nghiệm A — Bỏ bước giảm giá

Trong `CheckoutService.checkout(...)`, tạm thay:

```java
long discountVnd =
        discountPolicy.discountVnd(subtotalVnd, tier);
```

bằng:

```java
// MUTANT CỐ Ý, chỉ để kiểm tra độ nhạy của test:
long discountVnd = 0L;
```

Dự đoán:

- Test yếu `assertNotNull(result)` và `verify(tierPort)` có thể vẫn xanh.
- Test VIP có expected `discountVnd = 20_000L` phải đỏ.
- Test REGULAR với expected `discountVnd = 0L` không phân biệt được mutant này; điều đó bình thường.

Không biến một mutant thành quy tắc chung: mục tiêu là xác nhận **test bảo vệ đúng hành vi VIP**.

### Thí nghiệm B — Xóa tương tác thanh toán

Trong SUT, tạm bỏ:

```java
paymentGateway.charge(cart.customerId(), chargedVnd);
```

Nếu test chỉ kiểm tra `CheckoutResult`, SUT vẫn có thể trả object đúng và test vẫn pass. Nhưng test có:

```java
verify(paymentGateway).charge("C-VIP", 180_000L);
```

phải fail vì lời gọi chưa xảy ra. Với test mô phỏng `doThrow(...)`, `assertThrows(...)` cũng fail nếu gateway không còn được gọi.

**Lưu ý:** Khi dùng strict stubbing, việc xóa lời gọi có thể khiến Mockito còn báo `UnnecessaryStubbingException` cho stub lỗi gateway. Đây là tín hiệu phụ. Một bộ test tốt vẫn nên có assertion về **side effect bắt buộc**, không chỉ dựa vào lỗi stub không được sử dụng.

### Thí nghiệm C — Đổi số tiền gửi sang gateway

Thay tạm:

```java
paymentGateway.charge(cart.customerId(), chargedVnd);
```

thành:

```java
paymentGateway.charge(cart.customerId(), subtotalVnd);
```

Test chỉ `verify(paymentGateway).charge(anyString(), anyLong())` sẽ khó phân biệt. Test verify chính xác `180_000L` ở kịch bản VIP phải fail. Đây là lý do argument matcher rộng không phải mặc định tốt nhất cho mọi ranh giới.

### Thí nghiệm D — Bỏ kiểm tra số lượng

Trong `CartLine`, bỏ nhánh validation `quantity <= 0`. Test `rejectsNonPositiveQuantity` phải fail. Test chỉ tạo giỏ hàng hợp lệ có thể không nhận ra thay đổi.

### Thí nghiệm E — Bỏ phép nhân số lượng

Thay:

```java
return Math.multiplyExact(unitPriceVnd, quantity);
```

bằng:

```java
return unitPriceVnd;
```

Test với `quantity = 1` sẽ không phân biệt hai implementation; test với `quantity = 3` phải fail. Đây là ví dụ điển hình về **dữ liệu test không phân biệt mutant**, dù đã đi qua dòng code đó.

### Thí nghiệm F — Đảo điều kiện VIP/REGULAR

Trong `DiscountPolicy`, đổi kết quả của hai nhánh `switch`. Với dữ liệu VIP và REGULAR đều có test, sự thay đổi phải bị phát hiện.

**Chỉ thực hiện một thí nghiệm tại một thời điểm**; sau đó khôi phục mã chuẩn và xác nhận các test đều xanh trước khi thử thí nghiệm tiếp theo.

## 9. Bảng mutant và lỗ hổng assertion

| Mutant giả định | Test yếu nào có thể vẫn xanh? | Test/đầu vào cần thêm |
| --- | --- | --- |
| `discountVnd = 0` | Chỉ assert non-null; chỉ test REGULAR | VIP subtotal đủ lớn, expected discount/total |
| Xóa `paymentGateway.charge(...)` | Chỉ assert giá trị trả về | Verify yêu cầu thu tiền tại gateway |
| Charge bằng subtotal thay vì số sau giảm | `verify(...anyLong())` | Verify chính xác số tiền VIP |
| Không cộng dòng hàng thứ hai | Giỏ chỉ có một dòng | Giỏ hai dòng, expected subtotal độc lập |
| Không nhân với quantity | Chỉ dùng quantity = 1 | Quantity lớn hơn 1 |
| Bỏ validate quantity | Chỉ có dữ liệu hợp lệ | `assertThrows` cho 0 và số âm |
| Làm tròn giảm giá lên | Chỉ subtotal chia hết cho 10 | VIP subtotal 999, expected 99 |
| Không truyền lỗi gateway | Test chỉ kiểm tra nhánh thành công | `doThrow(...)` và `assertThrows` |
| Tra hạng khách của ID cố định | Dùng `anyString()` và một ID | Nhiều ID, stub/verify đối số cụ thể |
| Gửi thanh toán hai lần | Chỉ `verify(atLeastOnce())` | `verify(gateway).charge(...)` khi hợp đồng đúng một lần |

Bảng giúp phân biệt **lỗ hổng về dữ liệu** với **lỗ hổng về oracle** (cách test quyết định đúng/sai). Một assertion mạnh nhưng dữ liệu không kích hoạt khác biệt cũng không giết được mutant; ngược lại, dữ liệu tốt mà assertion quá yếu vẫn thất bại trong việc phát hiện lỗi.

## 10. “Mutation score” nói gì — và không nói gì?

Một cách tóm tắt kết quả mutation testing là **mutation score**: tỷ lệ mutant có ý nghĩa bị test phát hiện trong tập mutant được tính điểm. Cách loại trừ mutant tương đương, không được bao phủ, lỗi biên dịch và timeout khác nhau tùy công cụ và cấu hình; vì thế **luôn đọc định nghĩa của báo cáo cụ thể** trước khi so sánh tỷ lệ.

Ví dụ giả định: trong một bộ báo cáo có 20 mutant được tính, 15 mutant bị phát hiện, 5 mutant còn sống, thì:

\[
\text{Mutation score} = \frac{15}{20}\times 100\% = 75\%.
\]

Con số 75% **không phải tiêu chuẩn phổ quát** và không chứng minh test bắt được 75% lỗi thực tế. Nó gợi ý còn 5 chỗ nên điều tra, ưu tiên các mutant nằm trên hành vi nghiệp vụ quan trọng như tính giá, xác nhận thanh toán hoặc quyền truy cập.

Khi đọc một mutant sống sót, hãy hỏi:

1. Code đã thay đổi có **làm đổi hành vi quan sát được** ở input hợp lệ không?
2. Có test nào thực sự đi qua nhánh/method đó?
3. Dữ liệu hiện tại có làm kết quả khác nhau giữa bản gốc và mutant không?
4. Test có assertion đúng outcome hoặc interaction thuộc hợp đồng không?
5. Đây là mutant **tương đương** hay code không còn cần thiết?
6. Nếu cần test mới, đặt test ở **tầng nào** để kiểm tra đúng trách nhiệm?

Đừng chạy theo score bằng cách thêm test kiểm tra từng implementation detail. Một số mutant có thể không mang ý nghĩa nghiệp vụ hoặc yêu cầu test quá giòn. Trọng tâm là **rủi ro và khả năng phát hiện regression thực tế**.

## 11. Kết hợp mutation testing với Mockito

Trong dự án Java có công cụ như PIT, quá trình thường là:

1. Chạy bộ unit test gốc và bảo đảm tất cả xanh.
2. Chọn phạm vi lớp nghiệp vụ quan trọng (ví dụ `DiscountPolicy` và `CheckoutService`).
3. Dùng công cụ tạo các mutant theo operator được hỗ trợ.
4. Chạy test chọn lọc trên các mutant; xem kết quả killed/survived/no coverage.
5. Đọc từng mutant sống sót; viết thêm assertion hoặc kịch bản dữ liệu khi thực sự cần.
6. Chạy lại test nguyên bản và mutation test để xác nhận cải thiện.

Tên task, cấu hình plugin, bộ mutator và tương thích JUnit/Mockito có thể thay đổi theo phiên bản; hãy dựa vào tài liệu công cụ và dependency management của dự án. Bài này trình bày **nguyên lý và quy trình**, không giả định đã chạy PIT hay xác nhận mutation score thực tế.

### 11.1. Đừng để “mutant bị giết” che việc test sai lý do

Ví dụ một test thất bại vì `NullPointerException` ở setup khi mutant bỏ trả object, trong khi yêu cầu muốn bảo vệ “đã thu đúng số tiền”. Điều đó có thể khiến báo cáo mutation hiển thị mutant bị phát hiện, nhưng **chất lượng oracle vẫn cần xem lại**.

Hãy ưu tiên assertion trực tiếp:

```java
assertEquals(
        new CheckoutResult(200_000L, 20_000L, 180_000L),
        result);
verify(paymentGateway).charge("C-VIP", 180_000L);
```

thay vì kỳ vọng một lỗi setup gián tiếp. Một test đủ tốt phải nói rõ **hợp đồng nào bị vi phạm**, không chỉ khiến execution đỏ bằng mọi giá.

### 11.2. Strict stubbing bổ trợ nhưng không thay assertion

Chế độ `STRICT_STUBS` của Mockito giúp phát hiện stub không được dùng, mismatch đối số trong các tình huống phù hợp. Nếu ta xóa dòng code gọi port, strict stubbing có thể báo stub thừa. Nhưng nó không thay thế câu hỏi:

> Nếu SUT vẫn gọi port, nhưng dùng sai kết quả trả về hoặc tính sai số tiền, test sẽ fail ở assertion nào?

Với ví dụ VIP, chỉ có assertion số tiền và interaction gateway chính xác mới bảo vệ hợp đồng đầy đủ.

## 12. Những kiểu test thường để mutant sống sót

| Anti-pattern | Vì sao không phát hiện được xử lý bị bỏ? | Cách cải thiện |
| --- | --- | --- |
| Chỉ `assertNotNull(...)` | Object tồn tại nhưng dữ liệu bên trong sai | Assert giá trị cụ thể |
| Chỉ `assertDoesNotThrow(...)` | Nghiệp vụ có thể bị bỏ mà không ném lỗi | Assert kết quả/side effect |
| Test không có assertion | Chỉ chứng minh code chưa crash | Viết oracle theo hợp đồng |
| Mock chính SUT | Code nghiệp vụ thật không chạy | Tạo SUT thật, mock collaborator |
| Mock `DiscountPolicy` | Coi số giảm là điều test tự khai báo | Dùng policy thật và data miền thật |
| `verify(port)` nhưng không assert output | Port được gọi nhưng kết quả không dùng đúng | Assert số tiền/dữ liệu trả về |
| `verify(gateway).charge(anyString(), anyLong())` | Không phân biệt charge sai ID/số tiền | Verify đối số cụ thể khi thuộc hợp đồng |
| Expected tính lại bằng cùng thuật toán | Test và SUT có thể cùng chia sẻ bug | Ghi số expected độc lập từ yêu cầu |
| Chỉ test một loại khách | Không bảo vệ nhánh còn lại | Kịch bản REGULAR và VIP |
| Chỉ test quantity = 1 | Bỏ nhân số lượng không ảnh hưởng | Thêm quantity 2/3 và hai dòng |
| Không test đường lỗi | Bỏ exception handling vẫn xanh | Mô phỏng lỗi và assert contract |
| Mọi stub đều `lenient()` | Bỏ qua tín hiệu stubbing dư | Stub theo từng test, giữ strictness |
| Dùng `verifyNoMoreInteractions(...)` khắp nơi | Test giòn khi thay implementation | Chỉ verify những effect thuộc hợp đồng |

### 12.1. “Assert đúng số” không đồng nghĩa copy thuật toán

Không nên viết:

```java
long expectedDiscount =
        new DiscountPolicy().discountVnd(cart.subtotalVnd(), CustomerTier.VIP);
assertEquals(expectedDiscount, actual.discountVnd());
```

vì test tạo expected bằng **cùng code** đang được kiểm tra. Nếu policy bị sửa sai, cả expected và actual có thể đổi giống nhau.

Hãy dùng giá trị đã tính độc lập từ đặc tả:

```java
assertEquals(20_000L, actual.discountVnd());
assertEquals(180_000L, actual.chargedVnd());
```

Với quy tắc phức tạp, expected có thể lấy từ bảng ví dụ đã được domain expert xác nhận hoặc một reference model độc lập — không copy/paste chính implementation.

### 12.2. `ArgumentCaptor` chỉ giúp nếu test thật sự kiểm tra payload

Thay vì `verify(paymentGateway).charge("C-VIP", 180_000L)`, ta có thể bắt argument:

```java
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(paymentGateway).charge(eq("C-VIP"), amountCaptor.capture());

assertEquals(180_000L, amountCaptor.getValue());
```

Đoạn này minh họa API và cần import `org.mockito.ArgumentCaptor`, static import `org.mockito.ArgumentMatchers.eq` cùng `assertEquals`. Với một primitive `long` đơn giản, verification trực tiếp ngắn hơn; captor hữu ích hơn khi payload chứa nhiều field.

Đừng dùng captor rồi chỉ `assertNotNull(captor.getValue())` — đó là cùng kiểu assertion yếu dưới hình thức khác.

## 13. Kiểm tra test có bị khóa vào implementation không?

Một thử nghiệm đối xứng với việc bỏ xử lý:

- **Thay đổi hành vi sai:** Test **nên đỏ**.
- **Refactor giữ nguyên hành vi:** Test **nên vẫn xanh**.

Ví dụ, thay vòng lặp trong `Cart.subtotalVnd()` bằng một thuật toán cộng tương đương **vẫn bảo vệ overflow**, hoặc tách phép tính phí thành method private, không nên buộc thay assertion kết quả hay verify gateway. Ngược lại, nếu đổi thuật toán làm mất việc nhân số lượng, test cần đỏ.

Một test quá chặt vào lời gọi nội bộ có thể đỏ khi refactor hợp lệ; một test quá lỏng có thể vẫn xanh khi mất nghiệp vụ. Chất lượng tốt nằm ở giữa: **nhạy với bug, ổn định trước thay đổi implementation không ảnh hưởng hợp đồng**.

| Thay đổi | Test mong muốn |
| --- | --- |
| Thay `for` bằng một cách cộng tương đương | **Xanh** |
| Đổi tên một private helper | **Xanh** |
| Tách `DiscountPolicy` thành hàm thuần tương đương | **Xanh**, nếu output không đổi |
| Bỏ giảm giá VIP | **Đỏ** |
| Bỏ charge gateway | **Đỏ** |
| Charge đúng số tiền nhưng sai customer ID | **Đỏ** |
| Bỏ validate quantity | **Đỏ** trong domain test |
| Thêm log nội bộ | **Xanh**, nếu không đổi hành vi |

## 14. Không dùng unit test Mockito để tuyên bố đã kiểm tra adapter

Các test trên mock `CustomerTierPort` và `PaymentGateway`, vì mục tiêu là hành vi `CheckoutService`. Chúng **không chứng minh**:

- Repository thật truy vấn đúng khách hàng, mapping JPA chính xác hoặc schema phù hợp.
- HTTP adapter dựng đúng URL, header, JSON và diễn giải mã lỗi provider.
- Provider thực nhận và hoàn tất thanh toán hoặc transaction commit.

Muốn bảo vệ các trách nhiệm đó, cần test đúng tầng:

- **Domain unit test:** đối tượng miền, invariant, policy và phép tính thật.
- **Service unit test:** service thật, mock port ngoài, assert output/effect theo hợp đồng.
- **Adapter test:** adapter thật với DB hoặc HTTP server test có kiểm soát.
- **Integration/contract test:** xác minh phối hợp với database/schema/provider tương ứng khi cần.

Không nên cố ép một mock `PaymentGateway` chứng minh đã gửi HTTP request thật; nó chỉ ghi nhận invocation trên mock. Nhưng xóa hẳn verification về payment side effect khỏi service test cũng làm mất khả năng phát hiện lỗi “bỏ thanh toán”. Mỗi tầng bảo vệ một hợp đồng khác nhau.

## 15. Bài tập thực hành

1. **Test xanh giả.** Viết test chỉ dùng `assertNotNull(service.checkout(cart))`. Bỏ dòng `paymentGateway.charge(...)` trong SUT và giải thích vì sao test vẫn có thể xanh.
2. **Giết mutant giảm giá.** Thay tạm `discountVnd = 0L`. Bổ sung expected VIP cụ thể `CheckoutResult(200_000, 20_000, 180_000)` để test phát hiện thay đổi.
3. **Kiểm tra số tiền charge.** Thay `chargedVnd` thành `subtotalVnd` khi gọi gateway. So sánh `verify(...anyLong())` với `verify(...180_000L)`.
4. **Quantity khác 1.** Đổi `lineTotalVnd()` thành trả đơn giá không nhân số lượng. Tạo dữ liệu lượng 3 và expected 30.000 để test đỏ.
5. **Validation bị xóa.** Bỏ `quantity <= 0` khỏi constructor `CartLine`. Viết `assertThrows` cho quantity 0 và âm, không cần Mockito.
6. **Điều kiện biên.** Với VIP subtotal 999, xác minh discount 99. Thử mutant làm tròn lên và giải thích vì sao subtotal chia hết cho 10 sẽ không giúp phân biệt.
7. **Đường lỗi.** Mock gateway ném `IllegalStateException("Payment unavailable")`. Bỏ dòng gọi gateway hoặc nuốt exception; xác định assertion nào phải fail.
8. **Tự tạo ma trận mutant.** Chọn một service có ít nhất hai nhánh và một side effect. Liệt kê năm thay đổi có chủ đích, dữ liệu phân biệt và assertion cần thiết.
9. **Đánh giá mutant sống sót.** Một mutant thay đổi code nhưng mọi test xanh. Phân biệt thiếu coverage, expected yếu, input không phân biệt và equivalent mutant.
10. **Refactor an toàn.** Thay implementation cộng subtotal nhưng giữ kết quả, invariant và semantics overflow. Kiểm tra test tiếp tục xanh; loại bỏ verification về private/helper không thuộc hợp đồng.

### Checklist chất lượng trước khi hoàn thành

- [ ] Tôi biết một test xanh chưa chứng minh được toàn bộ nghiệp vụ.
- [ ] Tôi có thể nêu một thay đổi sai cụ thể khiến test **phải đỏ**.
- [ ] Test chạy SUT và domain policy thật; chỉ mock collaborator ở ranh giới cần kiểm soát.
- [ ] Tôi dùng dữ liệu phân biệt được code đúng và code đã bỏ xử lý.
- [ ] Tôi assert số expected cụ thể, độc lập với implementation.
- [ ] Tôi kiểm tra side effect bắt buộc bằng verify đối số chính xác khi cần.
- [ ] Tôi có test cho nhánh đối lập, lỗi và giá trị biên quan trọng.
- [ ] Tôi biết line/branch coverage không thay mutation testing.
- [ ] Tôi điều tra surviving mutant thay vì chạy theo một score không có ngữ cảnh.
- [ ] Tôi không để mutant tạm thời tồn tại trong mã nguồn sau thí nghiệm.
- [ ] Tôi tránh `verifyNoMoreInteractions` và các matcher quá rộng gây false confidence.
- [ ] Test vẫn xanh trước refactor hợp lệ và đỏ trước lỗi làm thay đổi hợp đồng.

**Ghi nhớ:** Một test chất lượng phải có khả năng **phát hiện việc xử lý nghiệp vụ quan trọng bị xóa hoặc bị làm sai**, chứ không chỉ đạt coverage hay chạy qua method. Dùng Mockito để kiểm soát phụ thuộc ngoài, giữ logic miền chạy thật, xác định expected từ yêu cầu và verify side effect ở ranh giới khi cần. Thử bỏ xử lý có chủ đích, quan sát test nào đỏ và test nào vẫn xanh, rồi bổ sung đúng assertion hoặc dữ liệu còn thiếu. Đồng thời bảo đảm refactor giữ nguyên hợp đồng không làm test vỡ: đó là cách nâng chất lượng kiểm thử lâu dài.
