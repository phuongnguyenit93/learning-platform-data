# Chỉ mock ranh giới cần kiểm soát và giữ logic miền dùng đối tượng thật

## 1. Mock ít hơn để kiểm thử đúng thứ quan trọng

Mockito giúp unit test Java cô lập những phụ thuộc khó điều khiển: repository, HTTP gateway, hệ thống gửi thông báo hoặc dịch vụ trả dữ liệu biến đổi theo môi trường. Tuy nhiên, nếu **mock luôn cả đối tượng miền và chính sách tính toán**, bài test có thể chỉ kiểm tra những giá trị mà test đã tự khai báo, thay vì kiểm tra nghiệp vụ thật.

Xét một ví dụ rút gọn:

```java
Cart cart = mock(Cart.class);
PricingPolicy policy = mock(PricingPolicy.class);

when(cart.subtotalVnd()).thenReturn(200_000L);
when(policy.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);
```

Nếu test chỉ kết luận tổng tiền bằng 180.000 VND, nó chưa chứng minh được:

- `Cart` cộng tiền từng dòng hàng đúng hay không.
- `CartLine` từ chối số lượng hoặc đơn giá không hợp lệ hay không.
- `PricingPolicy` thực sự áp dụng tỷ lệ giảm giá 10% hay không.
- Danh sách dòng hàng có bị thay đổi bất ngờ sau khi tạo giỏ hàng hay không.

Những hành vi ấy đã bị thay bằng các giá trị từ stubbing. Test có thể xanh ngay cả khi code miền bị sửa sai.

**Nguyên tắc của bài:** Chỉ mock **ranh giới cần kiểm soát**; cho logic miền thuần và đối tượng dữ liệu miền chạy thật. Test cần cô lập *phụ thuộc không ổn định*, không cô lập *chính hành vi đang muốn kiểm tra*.

Bài thuộc chương **Chất lượng bài kiểm thử** của module thực hành test double và Mockito: từ `stubbing`, argument matcher, `verify` và `ArgumentCaptor` đến việc chọn đúng mock, stub, fake hay spy để test dễ đọc và bền khi refactor.

Sau bài này, bạn sẽ biết cách:

1. Phân biệt **ranh giới phụ thuộc** với **logic miền**.
2. Chọn object thật, mock, stub hoặc fake cho từng collaborator.
3. Kiểm thử một service bằng mock port nhưng vẫn chạy thật entity, value object và domain policy.
4. Tránh mock sâu, stub mặc định, oververification và test lặp lại implementation.
5. Đánh giá khi nào một unit test đã đủ và khi nào cần integration test ở ranh giới.

## 2. Thế nào là ranh giới cần kiểm soát?

Một ranh giới đáng thay bằng test double thường có ít nhất một trong các đặc điểm:

- **I/O bên ngoài:** truy cập database, HTTP, filesystem, SMTP hoặc message broker.
- **Không xác định:** phụ thuộc trạng thái môi trường, dữ liệu người dùng khác, network hoặc hệ thống thứ ba.
- **Tốn thời gian / dễ lỗi:** retry, timeout, rate limit, tài nguyên đặc biệt.
- **Cần mô phỏng tình huống khó tạo:** trả lỗi 503, không tìm thấy bản ghi, dữ liệu bị thiếu hoặc ngoại lệ hạ tầng.
- **Là một hợp đồng độc lập:** một port/interface mà đơn vị được kiểm thử chỉ cần quan tâm tới dữ liệu trả về hoặc side effect được yêu cầu.

Ngược lại, đối tượng miền và phép tính có đầu vào xác định thường nên dùng thật:

- Record/value object như `CartLine`, `Money`, `Address`.
- Entity hoặc aggregate có invariant cần được bảo đảm.
- Domain policy thuần như tính thuế, áp dụng giảm giá, phân loại trạng thái.
- Các phép biến đổi dữ liệu và validate đầu vào có chi phí thấp.

Không phải **mọi interface** đều cần mock. Nếu implementation của một interface là phép tính thuần nhỏ, có thể dùng implementation thật trong test service. Tương tự, không phải **mọi class cụ thể** đều phải chạy thật: một adapter HTTP được viết thành class vẫn là ranh giới I/O cần cô lập khi test service.

### 2.1. Sơ đồ ranh giới

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutQuoteService thật"]
    S --> C["Cart/CartLine thật"]
    S --> P["PricingPolicy thật"]
    S --> U["CustomerTierPort"]
    S --> F["ShippingFeePort"]
    U -.->|unit test| M1["Mockito mock"]
    F -.->|unit test| M2["Mockito mock"]
    U -.->|production| A1["DB/API adapter"]
    F -.->|production| A2["HTTP carrier adapter"]
```

Trong unit test, test cung cấp **dữ liệu từ bên ngoài** thông qua hai mock port, nhưng toàn bộ phép cộng tiền, chiết khấu và điều kiện miễn phí vận chuyển vẫn chạy bằng code thật.

## 3. Chọn công cụ theo trách nhiệm, không theo thói quen

| Loại đối tượng | Ví dụ | Cách ưu tiên trong unit test service | Vì sao? |
| --- | --- | --- | --- |
| Value object | `CartLine`, `Money` | **Object thật** | Giữ validation, equality và phép tính thật |
| Aggregate/entity miền | `Cart` | **Object thật**, fixture tạo dữ liệu hợp lệ | Giữ invariant và trạng thái nhất quán |
| Domain policy thuần | `PricingPolicy` | **Implementation thật** | Nếu mock, không kiểm tra quy tắc tính toán |
| Repository port | `CustomerTierPort` | Mock/stub hoặc fake nhỏ | Dữ liệu lưu trữ nằm ngoài đơn vị test |
| HTTP port | `ShippingFeePort` | Mock/stub | Không cần gọi network và có thể tạo lỗi theo kịch bản |
| Đồng hồ | `Clock` | `Clock.fixed(...)` khi có thể | Kiểm soát thời gian mà không phải verify `instant()` |
| Sinh mã ngẫu nhiên | `IdGenerator` | Fake xác định hoặc stub | Chủ động đầu ra và test tình huống trùng/lỗi |
| Event/email gateway | `NotificationPort` | Mock và verify side effect quan trọng | Hợp đồng quy định có/không gửi |
| Dịch vụ tính toán thuần | `TaxCalculator` không I/O | Thường dùng thật | Mock chỉ che thuật toán cần bảo vệ |
| Spring/JPA/HTTP adapter thật | `JpaRepository`, `RestClient` | Unit test service dùng port mock; adapter test riêng | Mock không chứng minh mapping/query/HTTP contract |

Một **mock** (đối tượng Mockito) có thể làm nhiệm vụ **stub** khi chỉ cấp phản hồi; chỉ cần `verify(...)` khi tương tác đó có ý nghĩa trong hợp đồng. Một **fake** là implementation đơn giản có trạng thái, ví dụ repository lưu dữ liệu trong map; phù hợp khi nhiều thao tác đọc/ghi cần nhất quán hơn một chuỗi stubbing riêng lẻ.

### 3.1. Quyết định trong 30 giây

Với mỗi collaborator, hãy hỏi:

1. Nó có phải **hành vi đang muốn kiểm thử** không? Nếu có, ưu tiên code thật.
2. Nó có truy cập tài nguyên ngoài, phụ thuộc thời gian/mạng hay dữ liệu khó điều khiển không? Nếu có, cân nhắc test double ở port.
3. Có thể tạo dữ liệu thật hợp lệ bằng constructor/factory đơn giản không? Nếu có, đừng mock dữ liệu.
4. Bài test cần kiểm tra **kết quả** hay **tương tác ở ranh giới**? Assert kết quả trước; verify tương tác khi đó là yêu cầu nghiệp vụ.
5. Nếu đổi implementation bên trong mà kết quả đúng không đổi, test có nên vẫn xanh không? Nếu có, tránh verify helper và chi tiết nội bộ.

## 4. Ví dụ: tính tổng thanh toán với object miền thật

Giả sử hệ thống báo giá đơn hàng có các quy tắc **minh họa**:

- Giỏ hàng gồm mã khách hàng, vùng giao hàng và ít nhất một dòng hàng.
- Mỗi dòng hàng có mã SKU, đơn giá VND dương và số lượng dương.
- Tổng hàng bằng tổng `unitPriceVnd × quantity`.
- Khách hàng `REGULAR` không giảm giá; `VIP` giảm **10% tiền hàng**, bỏ phần lẻ VND.
- Miễn phí vận chuyển khi **tiền hàng sau giảm giá** từ 300.000 VND trở lên.
- Nếu chưa đạt ngưỡng, lấy phí giao hàng từ `ShippingFeePort`.
- Phí giao hàng không được âm; phản hồi bất hợp lệ phải bị từ chối.

Các mốc tiền chỉ để học kỹ thuật kiểm thử, không phải bảng giá thương mại.

### 4.1. Domain record `CartLine`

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

`CartLine` là value object đơn giản. Dùng thật trong test để constructor vẫn kiểm tra invariant và `lineTotalVnd()` vẫn tính toán. **Không mock `CartLine.lineTotalVnd()`**, vì đây chính là một phần logic miền mà bài test cần bảo vệ.

### 4.2. Aggregate `Cart`

File `src/main/java/com/example/checkout/Cart.java`:

```java
package com.example.checkout;

import java.util.List;
import java.util.Objects;

public record Cart(
        String customerId,
        String zone,
        List<CartLine> lines) {

    public Cart {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("zone is required");
        }
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart must not be empty");
        }

        // Tạo snapshot bất biến, không giữ tham chiếu list mutable từ caller.
        lines = List.copyOf(lines);
    }

    public long subtotalVnd() {
        long subtotal = 0L;
        for (CartLine line : lines) {
            subtotal = Math.addExact(subtotal, line.lineTotalVnd());
        }
        return subtotal;
    }
}
```

Nhờ dùng `List.copyOf(...)`, giỏ hàng không bị biến đổi chỉ vì test sửa danh sách dùng để tạo nó. Đưa object này thành mock có thể khiến test bỏ qua lỗi chia sẻ mutable state và phép cộng tiền trong domain.

### 4.3. Domain policy `PricingPolicy`

File `src/main/java/com/example/checkout/CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

File `src/main/java/com/example/checkout/PricingPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class PricingPolicy {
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

`PricingPolicy` không gọi database, HTTP, đồng hồ hay random. Nó là phép tính thuần từ đầu vào. Nếu mock phương thức `discountVnd(...)` và tự trả 10%, test service sẽ không còn phát hiện được việc implementation thật tính sai giảm giá.

Lưu ý kỹ thuật: vì dùng `long` và `Math.multiplyExact(...)`, ví dụ báo lỗi khi phép nhân trung gian overflow; hệ thống tiền tệ production có thể ưu tiên `BigDecimal`, kiểu `Money` hoặc một chiến lược làm tròn được đặc tả rõ. Không suy ra rằng phép tính đơn giản này bao quát mọi yêu cầu tài chính thực tế.

### 4.4. Hai port ở ranh giới bên ngoài

File `src/main/java/com/example/checkout/CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

File `src/main/java/com/example/checkout/ShippingFeePort.java`:

```java
package com.example.checkout;

public interface ShippingFeePort {
    long feeFor(String zone);
}
```

Trong production, các interface này có thể được triển khai bằng repository và HTTP adapter. Trong unit test service, **chỉ hai port này cần điều khiển** bằng Mockito vì dữ liệu khách hàng và giá vận chuyển có thể đến từ hệ thống bên ngoài.

### 4.5. Output miền `CheckoutQuote`

File `src/main/java/com/example/checkout/CheckoutQuote.java`:

```java
package com.example.checkout;

public record CheckoutQuote(
        long subtotalVnd,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {}
```

Record output thật giúp test so sánh theo giá trị. Không cần mock DTO kết quả chỉ để kiểm tra getter trả giá trị đã tự khai báo.

### 4.6. SUT chỉ điều phối cổng và chính sách miền

File `src/main/java/com/example/checkout/CheckoutQuoteService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutQuoteService {
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;

    private final CustomerTierPort customerTierPort;
    private final ShippingFeePort shippingFeePort;
    private final PricingPolicy pricingPolicy;

    public CheckoutQuoteService(
            CustomerTierPort customerTierPort,
            ShippingFeePort shippingFeePort,
            PricingPolicy pricingPolicy) {
        this.customerTierPort =
                Objects.requireNonNull(customerTierPort, "customerTierPort");
        this.shippingFeePort =
                Objects.requireNonNull(shippingFeePort, "shippingFeePort");
        this.pricingPolicy =
                Objects.requireNonNull(pricingPolicy, "pricingPolicy");
    }

    public CheckoutQuote quote(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        // Các phép tính domain thật vẫn được thực thi.
        long subtotal = cart.subtotalVnd();
        CustomerTier tier = Objects.requireNonNull(
                customerTierPort.tierOf(cart.customerId()),
                "Customer tier is missing");
        long discount = pricingPolicy.discountVnd(subtotal, tier);
        long afterDiscount = Math.subtractExact(subtotal, discount);

        long shipping = 0L;
        if (afterDiscount < FREE_SHIPPING_FROM_VND) {
            shipping = shippingFeePort.feeFor(cart.zone());
            if (shipping < 0) {
                throw new IllegalStateException("Invalid shipping fee");
            }
        }

        return new CheckoutQuote(
                subtotal,
                discount,
                shipping,
                Math.addExact(afterDiscount, shipping));
    }
}
```

Đây là ví dụ về **cô lập I/O nhưng không cô lập nghiệp vụ**. Nếu mock `Cart` hoặc `PricingPolicy`, test sẽ bỏ qua phần đáng tin cậy nhất mà nó có thể kiểm tra nhanh ngay trong bộ nhớ.

## 5. Test Java 17 + JUnit Jupiter + Mockito: chỉ mock hai port

Đặt file `src/test/java/com/example/checkout/CheckoutQuoteServiceTest.java`:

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
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {
    @Mock CustomerTierPort customerTierPort;
    @Mock ShippingFeePort shippingFeePort;

    private CheckoutQuoteService service;

    @BeforeEach
    void setUp() {
        // Chính sách miền chạy THẬT, không dùng @Mock PricingPolicy.
        service = new CheckoutQuoteService(
                customerTierPort, shippingFeePort, new PricingPolicy());
    }

    @Test
    void combinesRealSubtotalAndDiscountWithStubbedShippingFee() {
        Cart cart = new Cart(
                "C-VIP",
                "HCM",
                List.of(
                        new CartLine("BOOK", 80_000L, 2),
                        new CartLine("PEN", 20_000L, 2)));

        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);
        when(shippingFeePort.feeFor("HCM"))
                .thenReturn(15_000L);

        CheckoutQuote actual = service.quote(cart);

        // 160.000 + 40.000 = 200.000;
        // VIP giảm 20.000; cộng phí 15.000 => 195.000.
        assertEquals(
                new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
                actual);
        verify(shippingFeePort).feeFor("HCM");
    }

    @Test
    void skipsExternalShippingLookupAtFreeShippingThreshold() {
        Cart cart = new Cart(
                "C-REG",
                "HN",
                List.of(new CartLine("TABLE", 150_000L, 2)));

        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutQuote actual = service.quote(cart);

        assertEquals(
                new CheckoutQuote(300_000L, 0L, 0L, 300_000L),
                actual);
        verifyNoInteractions(shippingFeePort);
    }

    @Test
    void appliesFreeShippingThresholdAfterDiscountNotBefore() {
        Cart cart = new Cart(
                "C-VIP-2",
                "DN",
                List.of(new CartLine("CHAIR", 160_000L, 2)));

        when(customerTierPort.tierOf("C-VIP-2"))
                .thenReturn(CustomerTier.VIP);
        when(shippingFeePort.feeFor("DN"))
                .thenReturn(12_000L);

        CheckoutQuote actual = service.quote(cart);

        // Trước giảm: 320.000; VIP giảm 32.000 còn 288.000.
        // Dưới ngưỡng 300.000 nên vẫn phải tính 12.000 phí giao.
        assertEquals(
                new CheckoutQuote(320_000L, 32_000L, 12_000L, 300_000L),
                actual);
    }

    @Test
    void rejectsNegativeFeeFromExternalPort() {
        Cart cart = new Cart(
                "C-REG",
                "HCM",
                List.of(new CartLine("BOOK", 100_000L, 1)));

        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);
        when(shippingFeePort.feeFor("HCM"))
                .thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.quote(cart));
    }

    @Test
    void doesNotAskForShippingWhenTierLookupFails() {
        Cart cart = new Cart(
                "C-OFFLINE",
                "HCM",
                List.of(new CartLine("BOOK", 100_000L, 1)));

        when(customerTierPort.tierOf("C-OFFLINE"))
                .thenThrow(new IllegalStateException(
                        "Customer directory unavailable"));

        assertThrows(IllegalStateException.class,
                () -> service.quote(cart));
        verifyNoInteractions(shippingFeePort);
    }
}
```

### 5.1. Vì sao test này kiểm tra được nhiều logic thật?

Ở test đầu tiên:

1. `CartLine` thật tính `80.000 × 2` và `20.000 × 2`.
2. `Cart` thật cộng thành subtotal `200.000`.
3. Mock `CustomerTierPort` chỉ cung cấp thông tin `VIP` từ bên ngoài.
4. `PricingPolicy` thật áp dụng chiết khấu `10%` thành `20.000`.
5. Mock `ShippingFeePort` chỉ cấp phí vận chuyển `15.000`.
6. `CheckoutQuoteService` thật tính tổng `195.000`.

Expected value được ghi thành **các con số đã xác định trước**. Không gọi `cart.subtotalVnd()` hoặc `policy.discountVnd(...)` để **tính expected trong test**, vì làm như vậy có thể lặp lại bug giữa SUT và assertion.

### 5.2. Vì sao không cần verify mọi port ở mọi test?

Test báo giá thành công đã assert output và verify phí vận chuyển đúng vùng khi đó là tương tác quan trọng. Không cần mặc định thêm:

```java
verify(customerTierPort).tierOf("C-VIP");
verifyNoMoreInteractions(customerTierPort, shippingFeePort);
```

nếu số lượt tra tier và việc không có lời gọi phụ không thuộc hợp đồng. Stub chính xác của `tierOf("C-VIP")` cùng assertion đã chứng minh dữ liệu gián tiếp có tác dụng; không phải mọi stub được sử dụng đều cần một `verify` lặp lại.

Ngược lại, `verifyNoInteractions(shippingFeePort)` ở trường hợp miễn phí vận chuyển **có ý nghĩa** vì yêu cầu nói rõ không hỏi giá dịch vụ ngoài khi đã đạt ngưỡng. Đây là một tương tác thuộc hợp đồng, không phải chi tiết tình cờ.

## 6. Test object miền bằng object thật, thậm chí không cần Mockito

Vì `Cart` và `PricingPolicy` là logic thuần, chúng có thể được kiểm tra riêng bằng JUnit không dùng mock:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DomainPricingTest {
    @Test
    void sumsActualCartLines() {
        Cart cart = new Cart(
                "C-1", "HCM",
                List.of(
                        new CartLine("A", 25_000L, 3),
                        new CartLine("B", 10_000L, 2)));

        assertEquals(95_000L, cart.subtotalVnd());
    }

    @Test
    void rejectsInvalidQuantityBeforeAnyGatewayIsInvolved() {
        assertThrows(IllegalArgumentException.class,
                () -> new CartLine("A", 10_000L, 0));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> new Cart("C-1", "HCM", List.of()));
    }

    @Test
    void copiesMutableInputList() {
        List<CartLine> input = new ArrayList<>();
        input.add(new CartLine("A", 10_000L, 1));
        Cart cart = new Cart("C-1", "HCM", input);

        input.add(new CartLine("B", 20_000L, 1));

        assertEquals(10_000L, cart.subtotalVnd());
        assertEquals(1, cart.lines().size());
    }

    @Test
    void calculatesVipDiscountUsingRealPolicy() {
        PricingPolicy policy = new PricingPolicy();

        assertEquals(10L, policy.discountVnd(100L, CustomerTier.VIP));
        assertEquals(9L, policy.discountVnd(99L, CustomerTier.VIP));
        assertEquals(0L, policy.discountVnd(99L, CustomerTier.REGULAR));
    }
}
```

Những test này phát hiện bug ở constructor, phép tính hoặc tính bất biến mà mock object miền sẽ bỏ qua. Không có repository, HTTP hay SMTP cần kiểm soát, nên **không có lý do thêm Mockito**.

### 6.1. Test miền riêng có làm service test dư thừa không?

Không nhất thiết. Domain test xác nhận quy tắc nhỏ tại nơi nó được định nghĩa; service test xác nhận **cách kết hợp** policy, ngưỡng miễn phí và dữ liệu do port trả. Điều cần tránh là lặp mọi tổ hợp giá/số lượng tại cả hai tầng nếu không tạo thêm giá trị kiểm thử.

Một chiến lược tiết kiệm:

- Domain test kiểm tra invariant, phép tính, giá trị biên và làm tròn của `PricingPolicy`.
- Service test kiểm tra những quyết định kết hợp có ý nghĩa: VIP được áp dụng, ngưỡng sau giảm giá, khi nào hỏi port, xử lý lỗi bên ngoài.
- Adapter/integration test kiểm tra repository/HTTP thật theo hợp đồng, thay vì trông đợi mock port xác nhận được SQL hay request JSON.

## 7. Anti-pattern: mock đối tượng miền rồi kiểm tra chính stub của mình

Giả sử viết:

```java
Cart cart = mock(Cart.class);
PricingPolicy policy = mock(PricingPolicy.class);

when(cart.customerId()).thenReturn("C-1");
when(cart.zone()).thenReturn("HCM");
when(cart.subtotalVnd()).thenReturn(200_000L);
when(policy.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);
```

Đây là cách setup **không được khuyến nghị** cho ví dụ trên. Test trở nên lệ thuộc vào các lời gọi implementation:

- Thay `Cart.subtotalVnd()` bằng một cách tính tương đương khác có thể làm test vỡ.
- Constructor/invariant của `Cart` không được thực thi.
- Logic `PricingPolicy` không được thực thi.
- Một mock thiếu stubbing có thể trả `null`, `0` hoặc default answer khác, dẫn tới kết quả khó hiểu.
- Test dài dòng hơn việc tạo object thật bằng `new Cart(..., List.of(...))`.

**Không phải mock domain luôn sai trong mọi hoàn cảnh.** Một domain dependency có thể cực kỳ tốn kém hoặc có nguồn nondeterministic, và đôi khi test ở ranh giới khác cần test double. Nhưng hãy xem đó là dấu hiệu cần đánh giá **thiết kế, trách nhiệm và khả năng tách hàm thuần**, không phải mặc định cho mọi entity hoặc value object.

### 7.1. Đừng dùng spy để mock một nửa thuật toán miền

Ví dụ:

```java
PricingPolicy policy = spy(new PricingPolicy());
doReturn(20_000L)
        .when(policy).discountVnd(200_000L, CustomerTier.VIP);
```

Cách này cũng bỏ qua phần tính chiết khấu thật đúng chỗ cần kiểm thử, đồng thời thêm complexity của partial mock. Nếu muốn kiểm tra phép tính, hãy dùng `new PricingPolicy()`. Nếu policy đang đồng thời tải dữ liệu từ database, tách phụ thuộc tải dữ liệu thành port và giữ phép tính thuần làm code thật.

## 8. Mức độ cô lập phù hợp phụ thuộc **đơn vị đang kiểm thử**

Câu hỏi “mock hay real?” không thể trả lời chỉ dựa trên tên lớp.

| Đơn vị đang kiểm thử | Nên chạy thật | Nên thay bằng test double | Test chứng minh gì? |
| --- | --- | --- | --- |
| `PricingPolicy` | Policy và input miền | Thường không cần mock | Thuật toán giảm giá đúng |
| `CheckoutQuoteService` | Service, Cart, CartLine, PricingPolicy | CustomerTierPort, ShippingFeePort | Quy tắc báo giá và điều phối |
| HTTP shipping adapter | Adapter, HTTP client/mapping | Server HTTP giả lập | URL, status, JSON và lỗi |
| JPA tier repository | Repository JPA, mapping, query | Database thử nghiệm có kiểm soát | Lưu/đọc dữ liệu, truy vấn đúng |
| API controller | Controller/request mapping; tùy mục tiêu | Service mock hoặc thật | HTTP contract, validation, response |
| End-to-end | Nhiều tầng sản phẩm | Các hệ ngoài không thể dùng thật trong test | Luồng tích hợp theo phạm vi |

Việc Mockito trả đúng `CustomerTier.VIP` **không chứng minh** repository thật truy vấn đúng tier. Tương tự, mock `ShippingFeePort` trả 15.000 VND **không chứng minh** HTTP adapter gửi đúng URL. Hãy thêm integration/adapter test đúng tầng khi trách nhiệm đó cần được bảo đảm.

### 8.1. Fake khi tương tác có trạng thái

Nếu service cần liên tiếp tạo, đọc và cập nhật cùng một bản ghi, một fake repository đơn giản lưu dữ liệu trong `Map` có thể rõ hơn hàng loạt:

```java
when(repository.save(any())).thenAnswer(...);
when(repository.findById(any())).thenAnswer(...);
```

Fake vẫn là **test double tại ranh giới lưu trữ**, không phải mock entity. Dữ liệu miền đưa vào fake vẫn nên là object thật. Lưu ý fake trong bộ nhớ không tự kiểm tra transaction, constraint, JPA mapping hoặc query của database thật.

## 9. Dùng fixture factory để giữ object thật dễ tạo

Một nguyên nhân khiến người viết test mock entity là constructor có quá nhiều trường bắt buộc. Giải pháp tốt hơn thường là **fixture factory** hoặc **Test Data Builder**, không phải mock mọi getter.

Ví dụ helper trong test source:

```java
final class CartFixtures {
    private CartFixtures() {}

    static Cart aVipCartBelowThreshold() {
        return new Cart(
                "C-VIP", "HCM",
                List.of(
                        new CartLine("BOOK", 80_000L, 2),
                        new CartLine("PEN", 20_000L, 2)));
    }

    static Cart aCart(
            String customerId, String zone, CartLine... lines) {
        return new Cart(customerId, zone, List.of(lines));
    }
}
```

Đoạn helper này nằm trong package test `com.example.checkout`, cần `import java.util.List;`. Nó tạo object miền thật trong trạng thái hợp lệ; có thể tái sử dụng giữa các test mà không đụng Mockito.

### 9.1. Đừng giấu dữ liệu quyết định expected

Việc thay:

```java
Cart cart = CartFixtures.aVipCartBelowThreshold();
```

cho toàn bộ Arrange có thể tiện, nhưng tên factory phải giúp hiểu điều kiện kịch bản. Nếu test kiểm tra trường hợp **đúng ngưỡng**, hãy để số `300_000L` hoặc một tên `aCartExactlyAtFreeShippingThreshold()` rõ ràng; đừng giấu giá trị biên trong helper mơ hồ `defaultCart()`.

Expected value cũng nên được viết độc lập:

```java
assertEquals(195_000L, actual.totalVnd());
```

Tránh:

```java
long expected = cart.subtotalVnd()
        - new PricingPolicy().discountVnd(
                cart.subtotalVnd(), CustomerTier.VIP)
        + 15_000L;
assertEquals(expected, actual.totalVnd());
```

Cách sau tự chạy lại phần thuật toán miền trong expected; nếu cùng một bug tồn tại trong policy được test và phép tính expected, assertion có thể xanh sai.

## 10. Stubbing ít và chính xác để tăng chất lượng test

### 10.1. Chỉ stub đường đi của kịch bản hiện tại

Với test miễn phí vận chuyển:

```java
when(customerTierPort.tierOf("C-REG"))
        .thenReturn(CustomerTier.REGULAR);

CheckoutQuote quote = service.quote(cartAtThreshold);
verifyNoInteractions(shippingFeePort);
```

**Không stub `shippingFeePort.feeFor(...)`**, vì nếu service đúng thì cổng này không được gọi. Stub thừa chỉ khiến Arrange dài hơn và có thể gây `UnnecessaryStubbingException` với `STRICT_STUBS`.

### 10.2. Matcher phải phản ánh contract

Ví dụ:

```java
when(customerTierPort.tierOf("C-VIP"))
        .thenReturn(CustomerTier.VIP);
```

Nếu test muốn bảo đảm báo giá dùng tier **đúng khách hàng**, stubbing theo ID thực của kịch bản là có ý nghĩa. Thay thành:

```java
when(customerTierPort.tierOf(anyString()))
        .thenReturn(CustomerTier.VIP);
```

có thể che bug SUT truyền sai customerId. Chỉ dùng matcher rộng khi đối số thực sự không quan trọng và việc nới lỏng có chủ đích; đừng dùng `anyString()` để làm test đang mismatch trở nên xanh.

### 10.3. Bật strict stubs, tránh `lenient()` lan rộng

Khi sử dụng `@ExtendWith(MockitoExtension.class)`, Mockito có thể phát hiện stub không dùng và một số mismatch trong quá trình kiểm thử. Thực hành tốt là giữ stubbing theo từng kịch bản để những cảnh báo này giúp phát hiện test setup sai.

Không nên:

```java
@BeforeEach
void setUp() {
    when(customerTierPort.tierOf(anyString()))
            .thenReturn(CustomerTier.VIP);
    when(shippingFeePort.feeFor(anyString()))
            .thenReturn(15_000L);
    service = new CheckoutQuoteService(
            customerTierPort, shippingFeePort, new PricingPolicy());
}
```

vì một test chỉ kiểm tra nhánh miễn phí vận chuyển có thể không sử dụng stub phí giao hàng. Việc đổi sang `lenient()` toàn bộ chỉ để tránh lỗi là dấu hiệu setup chung đang giấu điều kiện kịch bản.

## 11. `verify(...)` vừa đủ và tránh test khóa vào implementation

Một bài test tốt không cần xác minh mọi call graph. Xét hai kiểu assertion:

```java
// Hành vi quan sát được:
assertEquals(
        new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
        actual);

// Tương tác ở ranh giới khi có ý nghĩa:
verify(shippingFeePort).feeFor("HCM");
```

So với:

```java
verify(customerTierPort, times(1)).tierOf("C-VIP");
verify(shippingFeePort, times(1)).feeFor("HCM");
verifyNoMoreInteractions(customerTierPort, shippingFeePort);
```

Cấu trúc thứ hai không nhất thiết sai, nhưng chỉ nên giữ từng verification nếu hợp đồng quy định số lần truy vấn và không có tương tác phụ. Nếu một lần refactor hợp lệ chuyển cách đọc tier từ cache sang phương thức khác, test có thể thất bại chỉ vì phụ thuộc vào chi tiết triển khai.

Hãy kiểm tra:

- **Outcome:** kết quả cuối cùng, exception hoặc trạng thái miền đúng không?
- **Boundary effect:** đã gửi mail, thanh toán, ghi audit hoặc gọi carrier khi yêu cầu chưa?
- **Forbidden effect:** có bảo đảm không truy cập dịch vụ phí ship khi đủ điều kiện miễn phí không?
- **Không kiểm tra:** số lần gọi một pure helper, thứ tự gọi hàm nội bộ hoặc các phép biến đổi không thuộc hợp đồng.

`ArgumentCaptor` cũng nên dùng ở ranh giới có payload đáng kiểm tra, ví dụ event `OrderPlaced` hoặc request gửi email. Đừng dùng captor chỉ để lấy lại object rồi tự chạy lại thuật toán miền nếu có thể assert output trực tiếp.

## 12. Những trường hợp ngoại lệ: khi logic miền phức tạp hoặc có trạng thái

### 12.1. Aggregate có invariant phức tạp

Nếu aggregate có nhiều trạng thái (`DRAFT → CONFIRMED → PAID`), việc dùng object thật có thể yêu cầu tạo dữ liệu qua factory hoặc API miền hợp lệ. Đó là ưu điểm: test không thể vô tình tạo một entity “đã thanh toán nhưng chưa xác nhận” nếu constructor/invariant cấm.

Khi fixture quá khó dựng, hãy xem lại:

- Test đang kiểm tra đơn vị quá rộng không?
- Aggregate có public factory/builder hợp lý không?
- Có thể tách policy thuần khỏi adapter và trạng thái hạ tầng không?
- Test cần một trạng thái bất hợp lệ thực sự hay chỉ cần một response giả từ port?

Giải pháp không phải mặc định `mock(Aggregate.class)` và stub hàng chục getter.

### 12.2. Time, UUID và random có thể kiểm soát mà không cần Mockito

Nếu logic miền phụ thuộc thời gian, dùng một nguồn thời gian tiêm được:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);
```

Đây là object thật, bất biến và xác định. Nó cho phép test thời hạn nghiệp vụ mà không cần mock `Clock.instant()` hoặc thời gian hệ thống. Tương tự, có thể dùng một `IdGenerator` fake trả chuỗi biết trước khi ID là đầu vào không xác định.

### 12.3. Khi một collaborator miền có I/O bị trộn vào phép tính

Ví dụ `PricingPolicy` tự truy vấn DB để lấy tỷ lệ giảm giá là dấu hiệu có thể tách:

```java
interface DiscountRulesPort {
    DiscountRule loadRuleFor(String customerId);
}
```

Hãy cho adapter cung cấp `DiscountRule` như một **value object thật**; policy nhận rule rồi tính giảm giá thật. Mock port tải rule trong unit test, thay vì mock luôn policy. Kỹ thuật này vừa giữ logic miền được kiểm tra, vừa cô lập hệ thống ngoài.

### 12.4. Spy có phải giải pháp thay cho thiết kế này không?

Spy chạy method thật trừ các phần đã được stub; với object miền mutable hoặc có side effect, nó khiến test phải biết nhiều chi tiết trạng thái và thứ tự gọi method. Nếu test liên tục dùng `doReturn(...)` để chặn helper của policy, nên xem lại điểm đặt ranh giới hoặc tách collaborator.

Một số code legacy cần partial mock như biện pháp chuyển tiếp; hãy ghi rõ lý do, không xem đó là lựa chọn tối ưu lâu dài.

## 13. Anti-pattern và cách sửa

| Dấu hiệu | Hậu quả | Hướng cải thiện |
| --- | --- | --- |
| Mock entity/record chỉ để stub getter | Bỏ qua constructor, invariant, equality | Tạo object thật bằng fixture |
| Mock policy tính toán | Test không chạy quy tắc cần kiểm tra | Dùng policy thật, test policy riêng |
| Mock HTTP client fluent chain ngay trong service test | Test phụ thuộc API hạ tầng | Tiêm HTTP port, test adapter riêng |
| Mock repository rồi tuyên bố mapping JPA đúng | Không có SQL/JPA chạy | Thêm `@DataJpaTest` với repository thật |
| Stub nhiều nhánh trong `@BeforeEach` | Stub thừa, che điều kiện | Stub tại từng test |
| `verifyNoMoreInteractions(...)` khắp nơi | Test nhạy với refactor | Chỉ verify effect quan trọng |
| `any()`/`anyString()` cho mọi argument | Có thể che việc truyền sai ID | Dùng đối số cụ thể khi thuộc contract |
| Dùng `reset(mock)` giữa các test | Xóa history, che setup sai | Tạo mock mới theo lifecycle |
| Dùng `lenient()` để bỏ qua stub không dùng | Mất tín hiệu strict stubbing | Xóa stub thừa và sửa matcher |
| Expected được tính lại bằng method SUT | Lặp bug giữa expected và actual | Đặt expected độc lập từ yêu cầu |
| Static shared mock hoặc mutable fixture | Test phụ thuộc thứ tự/parallel execution | Mỗi test có instance riêng |
| Dùng `spy()` để thay một nửa thuật toán miền | Che logic cần kiểm tra | Tách I/O ra port, giữ policy thật |

## 14. Bài tập thực hành

1. **Chọn đối tượng cần mock.** Từ `Cart`, `CartLine`, `PricingPolicy`, `CustomerTierPort` và `ShippingFeePort`, xác định object nào nên chạy thật và object nào nên dùng test double khi test `CheckoutQuoteService`. Nêu trách nhiệm cụ thể.
2. **Phát hiện false positive.** Mock `PricingPolicy.discountVnd(...)` trả `20_000L` rồi cố tình sửa implementation thật thành luôn trả 0. Vì sao test dùng mock policy có thể vẫn xanh?
3. **Điều kiện biên.** Viết test cho subtotal đúng `300_000L` với tier `REGULAR`, không stub shipping và kiểm tra `verifyNoInteractions(shippingFeePort)`. Giải thích vì sao việc không gọi port là một yêu cầu có ý nghĩa.
4. **Ngưỡng sau giảm giá.** Cho subtotal `320_000L`, tier `VIP` và phí `12_000L`. Xác định expected total và dùng object miền thật để phát hiện bug khi service áp ngưỡng trước giảm giá.
5. **Invariant.** Tạo `CartLine` có số lượng 0 hoặc `Cart` rỗng. Dùng JUnit thuần xác minh exception; vì sao `mock(CartLine.class)` không kiểm tra được điều đó?
6. **Tính bất biến.** Tạo `Cart` từ `ArrayList<CartLine>`, sửa list sau đó. Assert subtotal giỏ hàng không thay đổi. Đây là logic gì mà mock entity có thể che khuất?
7. **Mock sai đối số.** Stub tier cho `C-VIP` nhưng cố tình truyền `C-REG` vào port trong SUT. So sánh test stub theo ID cụ thể với test dùng `anyString()`.
8. **Refactor giữ contract.** Thay vòng `for` trong `Cart.subtotalVnd()` bằng `stream().mapToLong(...).sum()` (và xem xét overflow semantics). Test nào nên tiếp tục pass, test nào không nên phụ thuộc thứ tự lời gọi helper?
9. **Adapter boundary.** Dùng mock `ShippingFeePort` cho service test; đề xuất một adapter test với HTTP server giả lập để kiểm tra URI/status/JSON mà unit test port không bao phủ.
10. **Tự đánh giá verification.** Từ một test có 7 câu `verify(...)`, xác định những lời gọi nào là business contract và những lời gọi nào chỉ phản ánh cách viết implementation hiện tại.

### Checklist trước khi kết thúc

- [ ] Tôi xác định đơn vị đang kiểm thử trước khi chọn test double.
- [ ] Tôi chỉ mock boundary cần kiểm soát, không mock một value object chỉ vì dễ.
- [ ] Tôi dùng Cart, CartLine và PricingPolicy thật trong test service.
- [ ] Tôi có domain test JUnit thuần cho invariant và phép tính.
- [ ] Tôi stub port theo từng kịch bản, không dùng matcher rộng vô cớ.
- [ ] Tôi viết expected từ yêu cầu, không chạy lại chính thuật toán SUT để tạo expected.
- [ ] Tôi chỉ verify tương tác quan trọng; không oververify.
- [ ] Tôi không dựa vào mock repository/HTTP port để kết luận adapter thật hoạt động.
- [ ] Tôi dùng fixture factory để dựng object thật và giữ test dễ đọc.
- [ ] Tôi phân biệt mock, stub, fake, spy và chọn theo trách nhiệm.

**Ghi nhớ:** Unit test chất lượng cao không phải test có nhiều mock nhất. Nó **chạy thật phần nghiệp vụ cần bảo vệ** và chỉ thay thế những ranh giới làm test khó kiểm soát. Trong Java/Mockito, hãy tạo entity, record, value object và domain policy thật; mock repository/HTTP/email port khi cần điều khiển dữ liệu hoặc quan sát effect. Assert kết quả độc lập, verify vừa đủ và kiểm thử adapter ở tầng riêng để test vẫn đáng tin khi code được refactor.
