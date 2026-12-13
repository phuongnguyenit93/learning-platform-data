# Dùng dữ liệu kiểm thử và builder thay cho đồ thị mock phức tạp

Trong chương **Chất lượng bài kiểm thử** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tiếp tục thực hành dùng **test double và Mockito** để cô lập phụ thuộc trong unit test Java. Từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`, mọi kỹ thuật chỉ có giá trị khi test **diễn đạt đúng hợp đồng nghiệp vụ** và đủ bền vững trước một refactor không làm đổi hành vi.

Một mùi thiết kế dễ gặp là **đồ thị mock phức tạp** (*complex mock graph*): test mock cả đơn hàng, khách hàng, địa chỉ, dòng sản phẩm, danh sách, chính sách giá; rồi tạo hàng chục `when(a.getB().getC())` để SUT đi qua một nhánh. Khi cấu trúc object đổi từ `customer.address().region()` sang `shippingDestination().region()`, test vỡ dù nghiệp vụ tính phí giao hàng vẫn đúng.

Cách thay thế thường đơn giản hơn: **dùng đối tượng dữ liệu thật** (`record`, value object, collection thật), tạo chúng bằng **test-data builder** với một bộ mặc định hợp lệ, và **chỉ mock các collaborator có hành vi cần cô lập** như repository, HTTP client, stock gateway, publisher hay nguồn ID. Khi đó test nói lên điều đáng quan tâm: *khách GOLD, đơn 300.000 VND, giao HCM → giảm 30.000, phí giao 15.000, tổng 285.000*.

> **Nguyên tắc:** mock **hành vi ở ranh giới**; dùng **giá trị thật cho dữ liệu**. Builder làm test rõ *đầu vào thay đổi điều gì*, không phải tạo một hệ thống object giả phức tạp khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra các mùi `RETURNS_DEEP_STUBS`, mock DTO/record/collection, stubbing chuỗi getter và verification chi tiết triển khai.
2. Phân loại **mock, stub, fake, spy** theo vai trò và chọn đúng công cụ cho từng dependency của SUT.
3. Tạo một **test-data builder** có mặc định hợp lệ, phương thức `with...`/`gold()`/`outsideCity()` và `build()` trả về dữ liệu thật.
4. Viết unit test Java 17, JUnit 5 và Mockito trong đó SUT chạy thật, chỉ các port bên ngoài được mock.
5. Dùng `ArgumentCaptor` để kiểm tra một số trường nghiệp vụ của đối tượng được yêu cầu lưu, không mock chính đối tượng ấy.
6. Tránh dùng chung state mutable giữa các test, tránh builder che input quan trọng và tránh lặp công thức SUT trong kỳ vọng.
7. Biết lúc nào test-data builder, Object Mother, factory fixture, fake in-memory hoặc parameterized test phù hợp hơn.
8. Diễn giải giới hạn của mock repository/publisher: verification không đồng nghĩa dữ liệu đã commit hoặc message được consumer nhận.
9. Chuyển một test dựa trên deep stubs sang test dựa trên dữ liệu thật mà không đánh mất kiểm chứng nghiệp vụ.

## 2. Mùi thiết kế: test mock cả một đồ thị dữ liệu

Giả sử một service cần biết hạng khách và vùng giao hàng. Có code legacy truy cập các getter theo nhiều tầng:

```java
// Chỉ minh họa giao diện của một hệ thống legacy.
interface LegacyOrderView {
    LegacyCustomerView customer();
}
interface LegacyCustomerView {
    CustomerTier tier();
    LegacyShippingView shipping();
}
interface LegacyShippingView {
    ShippingAddressView address();
}
interface ShippingAddressView {
    Region region();
}
```

Test có thể viết:

```java
import org.mockito.Answers;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

LegacyOrderView order =
        mock(LegacyOrderView.class, Answers.RETURNS_DEEP_STUBS);

when(order.customer().tier())
        .thenReturn(CustomerTier.GOLD);

when(order.customer().shipping().address().region())
        .thenReturn(Region.HCM);
```

`RETURNS_DEEP_STUBS` có thể tự tạo những mock trung gian để chuỗi lời gọi tiếp tục hoạt động. Nó thuận tiện khi thử nghiệm nhanh một API legacy khó kiểm soát, nhưng cũng tạo ra vấn đề:

- **Test biết đường đi của từng getter** thay vì diễn đạt dữ liệu khách hàng cần có.
- Một refactor thay cấu trúc object có thể phá test dù **kết quả nghiệp vụ không đổi**.
- Các phương thức chưa stub trả default answer; bug có thể bị che hoặc tạo `null`/giá trị sai khó truy vết.
- Phân biệt object thật, mock trung gian và phản hồi stub trở nên khó khăn.
- Verification các getter như `verify(order.customer().shipping()).address()` thường bảo vệ **cách lấy dữ liệu**, không bảo vệ **giá tiền được tính**.
- Nếu code gọi khác nhánh, bạn có thể phải thêm nhiều stub chỉ để đưa SUT đi qua một điều kiện.

Mockito có tình huống phù hợp để dùng deep stubs, nhưng đây **không nên là mặc định** khi các tầng trong chuỗi là dữ liệu do chính ứng dụng kiểm soát.

### Đồ thị mock trước và sau

```mermaid
flowchart TB
    T["Unit test"] --> O["Mock Order"]
    O --> C["Mock Customer"]
    C --> S["Mock Shipping"]
    S --> A["Mock Address"]
    T --> R["Stubbing chuỗi getter"]
    R -. "Ràng buộc cấu trúc object" .-> A
```

Thay bằng dữ liệu thật:

```mermaid
flowchart TB
    B["CheckoutRequestBuilder trong test"] --> V["CheckoutRequest thật"]
    V --> C["CustomerProfile thật"]
    C --> A["ShippingAddress thật"]
    V --> L["List<OrderLine> thật"]
    V --> SUT["OrderCheckoutService thật"]
    SUT --> M1["StockPort mock"]
    SUT --> M2["OrderStore mock"]
    SUT --> M3["ReceiptPublisher mock"]
```

Ở sơ đồ sau, **test chỉ mock những ranh giới có hành vi**, không mock mỗi node dữ liệu. Bài test có thể đọc như một ví dụ nghiệp vụ thay vì một danh sách getter.

## 3. Khi nào nên mock, khi nào dùng dữ liệu thật?

| Thành phần | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| `CheckoutRequest`, `CustomerProfile`, `ShippingAddress` | **Record/value object thật** | Là dữ liệu, có thể tạo xác định và assert theo giá trị. |
| `OrderLine`, `List<OrderLine>` | **Object và collection thật** | Không cần stub `size()`, `get()` hoặc getter. |
| `OrderCheckoutService` | **SUT thật** | Chứa quy tắc cần kiểm tra, không mock chính logic này. |
| `StockPort` gọi mạng/tồn kho ngoài | **Mock/stub** | Kiểm soát còn hàng/hết hàng hoặc ngoại lệ. |
| `OrderIds` sinh ID không xác định | **Stub/mock** hoặc fake | Trả ID cố định, tránh ID ngẫu nhiên. |
| `OrderStore` lưu dữ liệu | **Mock** hoặc fake in-memory | Xác minh yêu cầu lưu đúng đối tượng, không đụng DB. |
| `ReceiptPublisher` phát thông báo | **Mock** hoặc recording fake | Kiểm tra sự kiện/biên lai được yêu cầu phát. |
| `Clock` | **`Clock.fixed(...)` thật** | Kiểm soát thời gian mà không mock static. |
| Một collaborator stateful đơn giản | **Fake** | Có thể dễ đọc hơn nhiều stub khi cần theo dõi trạng thái. |
| Client HTTP/JPA/broker thật | **Không spy mặc định** | Spy có thể chạy I/O thật và gây tác dụng phụ. |

**Mock/stub/fake/spy là vai trò**, không bắt buộc mỗi vai trò gắn với một thư viện:

- **Stub:** cung cấp phản hồi được định trước, ví dụ `when(stock.hasStock(...)).thenReturn(true)`.
- **Mock:** ghi nhận tương tác cần kiểm chứng, ví dụ `verify(store).save(...)`.
- **Fake:** implementation đơn giản có hành vi thật, ví dụ kho lưu order vào `List` trong RAM.
- **Spy:** bọc một object thật và có thể gọi method thật; chỉ dùng khi cần partial mocking có chủ đích, không phải để tránh viết dữ liệu test.

Test-data builder **không phải test double**. Nó là công cụ tạo **dữ liệu thật** để SUT sử dụng.

## 4. Đặt hợp đồng nghiệp vụ cho ví dụ checkout

Ta xây dựng một dịch vụ checkout có cấu trúc dữ liệu đủ sâu để thấy lợi ích của builder, nhưng chỉ có bốn collaborator tại ranh giới.

**Quy tắc của bài:**

1. Khách hàng có `customerId`, hạng `STANDARD` hoặc `GOLD` và địa chỉ giao hàng thuộc `HCM` hoặc `OTHER`.
2. Checkout phải có ít nhất một `OrderLine`. Mỗi dòng có `sku` không trắng, `quantity > 0`, `unitPriceVnd > 0`.
3. Tất cả dữ liệu phải hợp lệ **trước khi gọi collaborator**.
4. SUT tính `subtotalVnd = Σ(quantity × unitPriceVnd)` bằng `Math.multiplyExact`/`Math.addExact` để phát hiện tràn số.
5. Khách `GOLD` được giảm **10% subtotal** khi subtotal **từ 200.000 VND**; khách `STANDARD` không được giảm. Trong ví dụ dùng số nguyên VND, phép chia 10 làm tròn xuống phần lẻ theo quy tắc giả định.
6. Nếu số tiền **sau chiết khấu** từ **300.000 VND** trở lên, phí giao hàng là **0**. Nếu thấp hơn, phí `HCM = 15.000 VND`, `OTHER = 30.000 VND`.
7. Hệ thống kiểm tra tồn kho cho mỗi dòng. Nếu một dòng hết hàng, **không sinh ID, không lưu và không phát biên lai**.
8. Đơn mới được yêu cầu lưu với trạng thái `PENDING_PAYMENT`, ID từ `OrderIds` và thời điểm từ `Clock` được tiêm.
9. Sau `store.save(order)` hoàn thành bình thường, SUT yêu cầu publisher phát `CheckoutReceipt` rồi trả cùng giá trị.
10. Nếu `save` ném ngoại lệ đồng bộ, không gọi publisher.

Bảng dữ liệu kỳ vọng độc lập:

| Kịch bản | Subtotal | Giảm giá | Giao hàng | Tổng thanh toán |
| --- | ---: | ---: | ---: | ---: |
| GOLD, HCM, 2 × 150.000 | 300.000 | 30.000 | 15.000 | **285.000** |
| STANDARD, HCM, 3 × 100.000 | 300.000 | 0 | 0 | **300.000** |
| STANDARD, OTHER, 1 × 100.000 | 100.000 | 0 | 30.000 | **130.000** |
| GOLD, HCM, 1 × 199.999 | 199.999 | 0 | 15.000 | **214.999** |
| STANDARD, HCM, 2 × 100.000 + 1 × 50.000 | 250.000 | 0 | 15.000 | **265.000** |

*Đơn vị: VND. Đây là chính sách giả định dành cho bài học, không phải quy định thực tế của một hệ thống bán hàng.*

**Điểm cần bảo vệ:** trường hợp GOLD có subtotal 300.000 nhưng sau giảm còn 270.000 nên **vẫn** trả 15.000 phí giao hàng. Một SUT tính ngưỡng miễn phí theo subtotal sẽ sai; builder giúp tạo case này bằng một thay đổi nhỏ `.gold()`.

## 5. Model Java 17 dùng dữ liệu thật

Dùng Java `record` để thể hiện dữ liệu bất biến và `equals` theo giá trị. Các định nghĩa bên dưới có thể đặt vào những file cùng package khi sử dụng trong dự án.

```java
import java.time.Instant;
import java.util.List;

enum CustomerTier {
    STANDARD, GOLD
}

enum Region {
    HCM, OTHER
}

enum OrderState {
    PENDING_PAYMENT
}

record ShippingAddress(String street, Region region) {}

record CustomerProfile(
        String customerId,
        CustomerTier tier,
        ShippingAddress address) {}

record OrderLine(
        String sku,
        int quantity,
        long unitPriceVnd) {}

record CheckoutRequest(
        CustomerProfile customer,
        List<OrderLine> lines) {

    CheckoutRequest {
        // Sao chép cấu trúc collection; OrderLine là record bất biến.
        lines = List.copyOf(lines);
    }
}

record StoredOrder(
        String orderId,
        String customerId,
        List<OrderLine> lines,
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd,
        OrderState state,
        Instant createdAt) {

    StoredOrder {
        lines = List.copyOf(lines);
    }
}

record CheckoutReceipt(String orderId, long totalVnd) {}
```

Vì `CheckoutRequest` và `StoredOrder` tạo bản sao `List` trong compact constructor, một `ArrayList` được sửa ở phía ngoài sau khi tạo record không làm số dòng đơn tự thay đổi. Đây là **sao chép cấu trúc danh sách**; nó an toàn cho ví dụ bởi `OrderLine` và các component của nó đều bất biến. Nếu danh sách chứa object mutable, `List.copyOf` **không sao chép sâu từng phần tử**.

Dùng record giúp giảm nhu cầu mock getter chỉ để nhận một giá trị:

```java
CheckoutRequest request = new CheckoutRequest(
        new CustomerProfile(
                "C-101",
                CustomerTier.GOLD,
                new ShippingAddress("12 Le Loi", Region.HCM)),
        List.of(new OrderLine("SKU-BAG", 2, 150_000L)));

// Giá trị thực, không có mocking/stubbing nào:
assertEquals(CustomerTier.GOLD, request.customer().tier());
assertEquals(Region.HCM, request.customer().address().region());
assertEquals(2, request.lines().get(0).quantity());
```

Snippet này minh họa việc dựng object bằng constructor. Nó đã rõ hơn deep stubs, nhưng nếu hàng chục test đều lặp bộ data dài thì **builder** giúp chỉ ra khác biệt giữa các kịch bản.

## 6. SUT thật và các boundary cần mock

```java
import java.time.Clock;
import java.time.Instant;

interface StockPort {
    boolean hasStock(String sku, int quantity);
}

interface OrderIds {
    String nextOrderId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class OrderCheckoutService {
    private static final long GOLD_MIN_VND = 200_000L;
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;
    private static final long HCM_SHIPPING_VND = 15_000L;
    private static final long OTHER_SHIPPING_VND = 30_000L;

    private final StockPort stock;
    private final OrderIds ids;
    private final OrderStore store;
    private final ReceiptPublisher publisher;
    private final Clock clock;

    OrderCheckoutService(
            StockPort stock,
            OrderIds ids,
            OrderStore store,
            ReceiptPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.ids = ids;
        this.store = store;
        this.publisher = publisher;
        this.clock = clock;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        validate(request);

        long subtotal = 0L;
        for (OrderLine line : request.lines()) {
            subtotal = Math.addExact(
                    subtotal,
                    Math.multiplyExact(
                            line.unitPriceVnd(), (long) line.quantity()));
        }

        // Dữ liệu đã được kiểm tra hợp lệ ở validate().
        for (OrderLine line : request.lines()) {
            if (!stock.hasStock(line.sku(), line.quantity())) {
                throw new OutOfStockException(line.sku());
            }
        }

        long discount =
                request.customer().tier() == CustomerTier.GOLD
                        && subtotal >= GOLD_MIN_VND
                ? subtotal / 10L
                : 0L;
        long afterDiscount = Math.subtractExact(subtotal, discount);

        long shipping = afterDiscount >= FREE_SHIPPING_FROM_VND
                ? 0L
                : request.customer().address().region() == Region.HCM
                        ? HCM_SHIPPING_VND
                        : OTHER_SHIPPING_VND;

        long total = Math.addExact(afterDiscount, shipping);
        String orderId = ids.nextOrderId();
        Instant now = Instant.now(clock);

        StoredOrder stored = new StoredOrder(
                orderId,
                request.customer().customerId(),
                request.lines(),
                subtotal,
                discount,
                shipping,
                total,
                OrderState.PENDING_PAYMENT,
                now);

        store.save(stored);

        CheckoutReceipt receipt =
                new CheckoutReceipt(orderId, total);
        publisher.publish(receipt);
        return receipt;
    }

    private static void validate(CheckoutRequest request) {
        if (request == null
                || request.customer() == null
                || request.customer().customerId() == null
                || request.customer().customerId().isBlank()
                || request.customer().tier() == null
                || request.customer().address() == null
                || request.customer().address().street() == null
                || request.customer().address().street().isBlank()
                || request.customer().address().region() == null
                || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        for (OrderLine line : request.lines()) {
            if (line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceVnd() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }
}
```

### Vì sao thiết kế này hợp với builder?

- **Các record là dữ liệu**: test tạo chúng thật, SUT đọc được đúng field/collection mà không cần stub getter.
- **StockPort và OrderIds là những nguồn bên ngoài/không xác định**: test có thể stub phản hồi cần thiết.
- **OrderStore và ReceiptPublisher là boundary có tác dụng phụ**: test kiểm tra SUT đã yêu cầu lưu/phát gì.
- **Clock.fixed** cho thời gian xác định, không cần mock static `Instant.now()`.
- **Logic nghiệp vụ ở trong SUT thật**: builder không tự tính chiết khấu/phí giao; nó chỉ tạo input.

`OrderStore.save(...)` của ví dụ là port `void`. Repository như Spring Data thường có hợp đồng `save` trả entity; mock/stub phải theo chữ ký và hành vi của adapter thật khi đưa mô hình này vào dự án.

`publisher.publish(...)` sau `save(...)` chỉ mô tả thứ tự lời gọi **đồng bộ**. Unit test mock không chứng minh commit database hay broker đã nhận biên lai; với giao dịch ngoài và yêu cầu delivery đáng tin, cần transaction/integration test hoặc thiết kế như outbox.

## 7. Test-data builder: một input hợp lệ mặc định

Builder dưới đây thuộc **test source set**, không nhất thiết đưa vào production. Nó tạo ra đối tượng `CheckoutRequest` thật với các mặc định hợp lệ:

```java
import java.util.ArrayList;
import java.util.List;

final class CheckoutRequestBuilder {
    private String customerId = "C-101";
    private CustomerTier tier = CustomerTier.STANDARD;
    private String street = "12 Le Loi";
    private Region region = Region.HCM;
    private List<OrderLine> lines = new ArrayList<>(
            List.of(new OrderLine("SKU-BAG", 2, 150_000L)));

    private CheckoutRequestBuilder() {}

    static CheckoutRequestBuilder aCheckout() {
        // Tạo builder MỚI ở mỗi lần gọi.
        return new CheckoutRequestBuilder();
    }

    CheckoutRequestBuilder customerId(String customerId) {
        this.customerId = customerId;
        return this;
    }

    CheckoutRequestBuilder gold() {
        this.tier = CustomerTier.GOLD;
        return this;
    }

    CheckoutRequestBuilder tier(CustomerTier tier) {
        this.tier = tier;
        return this;
    }

    CheckoutRequestBuilder outsideCity() {
        this.region = Region.OTHER;
        return this;
    }

    CheckoutRequestBuilder region(Region region) {
        this.region = region;
        return this;
    }

    CheckoutRequestBuilder street(String street) {
        this.street = street;
        return this;
    }

    CheckoutRequestBuilder lines(OrderLine... requestedLines) {
        this.lines = new ArrayList<>(List.of(requestedLines));
        return this;
    }

    CheckoutRequest build() {
        CustomerProfile customer = new CustomerProfile(
                customerId,
                tier,
                new ShippingAddress(street, region));

        // Constructor CheckoutRequest bảo vệ bằng List.copyOf().
        return new CheckoutRequest(customer, lines);
    }
}
```

Cách sử dụng:

```java
// Case chuẩn: STANDARD, HCM, 2 × 150.000.
CheckoutRequest baseline =
        CheckoutRequestBuilder.aCheckout().build();

// Chỉ khác đúng điều kiện đang kiểm thử: khách GOLD.
CheckoutRequest gold =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .build();

// Chỉ khác vùng giao hàng và một dòng sản phẩm.
CheckoutRequest outside =
        CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
```

**Đọc test từ trái sang phải:** `aCheckout().gold().build()` nêu rõ *tình huống khách GOLD*. Không còn cần nhiều dòng stub `customer.getMembership().getLevel()` hay `customer.getAddress().getRegion()`.

### Bốn thuộc tính của builder tốt

1. **Mặc định hợp lệ:** `aCheckout().build()` tạo input hợp lệ để test tập trung vào đúng khác biệt cần kiểm tra.
2. **Thay đổi có tên:** `gold()`, `outsideCity()` hoặc `lines(...)` nói rõ field/tình huống đang sửa.
3. **Mỗi lượt dựng độc lập:** `aCheckout()` luôn trả builder mới; `build()` tạo record mới với danh sách được sao chép.
4. **Không chứa logic nghiệp vụ cần kiểm thử:** builder chỉ điền field, không dùng lại hàm tính discount/shipping của SUT để dựng expected value.

Không mặc định mọi builder đều tốt. Nếu builder cần cấu hình 40 method trước khi tạo một input hợp lệ, có thể **model production quá phức tạp**, hoặc builder đang mô phỏng nhiều trách nhiệm khác nhau.

## 8. JUnit 5 và Mockito: lớp test hoàn chỉnh

Đặt `CheckoutRequestBuilder` trong test sources cùng package với SUT và tạo `OrderCheckoutServiceTest.java`. Ví dụ dùng Java 17, JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderCheckoutServiceTest {
    private static final Instant FIXED_AT =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock StockPort stock;
    @Mock OrderIds ids;
    @Mock OrderStore store;
    @Mock ReceiptPublisher publisher;

    @Captor ArgumentCaptor<StoredOrder> savedOrderCaptor;

    private OrderCheckoutService sut;

    @BeforeEach
    void setUp() {
        Clock fixedClock = Clock.fixed(
                FIXED_AT, ZoneOffset.UTC);

        sut = new OrderCheckoutService(
                stock, ids, store, publisher, fixedClock);
    }

    @Test
    void goldCustomerPersistsExpectedBusinessAmounts() {
        // Arrange: dữ liệu thật; builder chỉ thay hạng khách.
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .gold()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-GOLD");

        // Act: tính toán từ SUT thật.
        CheckoutReceipt receipt = sut.checkout(request);

        // Assert: kết quả độc lập với chi tiết tính toán.
        assertEquals(
                new CheckoutReceipt("ORD-GOLD", 285_000L),
                receipt);

        // Boundary: đọc chính entity SUT yêu cầu lưu.
        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals("ORD-GOLD", saved.orderId());
        assertEquals("C-101", saved.customerId());
        assertEquals(request.lines(), saved.lines());
        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(30_000L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
        assertEquals(285_000L, saved.totalVnd());
        assertEquals(OrderState.PENDING_PAYMENT, saved.state());
        assertEquals(FIXED_AT, saved.createdAt());

        verify(publisher).publish(
                new CheckoutReceipt("ORD-GOLD", 285_000L));
    }

    @Test
    void standardCustomerAtFreeShippingThreshold() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(new OrderLine(
                                "SKU-MUG", 3, 100_000L))
                        .build();

        when(stock.hasStock("SKU-MUG", 3)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-FREE");

        CheckoutReceipt receipt = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-FREE", 300_000L),
                receipt);

        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(0L, saved.discountVnd());
        assertEquals(0L, saved.shippingFeeVnd());
        assertEquals(300_000L, saved.totalVnd());
    }

    @Test
    void outsideCityHasDifferentDeliveryFee() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .outsideCity()
                        .lines(new OrderLine(
                                "SKU-MUG", 1, 100_000L))
                        .build();

        when(stock.hasStock("SKU-MUG", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-OUT");

        CheckoutReceipt receipt = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-OUT", 130_000L),
                receipt);

        verify(store).save(savedOrderCaptor.capture());
        assertEquals(
                30_000L,
                savedOrderCaptor.getValue().shippingFeeVnd());
    }

    @Test
    void multipleRealLinesAreAggregatedCorrectly() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(
                                new OrderLine(
                                        "SKU-BAG", 2, 100_000L),
                                new OrderLine(
                                        "SKU-MUG", 1, 50_000L))
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(stock.hasStock("SKU-MUG", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-MULTI");

        CheckoutReceipt result = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-MULTI", 265_000L),
                result);

        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals(2, saved.lines().size());
        assertEquals(250_000L, saved.subtotalVnd());
        assertEquals(0L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
    }

    @Test
    void invalidLinePreventsCallsToAllCollaborators() {
        // Builder cố ý tạo một input sai: quantity = 0.
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(new OrderLine(
                                "SKU-BAG", 0, 150_000L))
                        .build();

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(request));

        verifyNoInteractions(stock, ids, store, publisher);
    }

    @Test
    void outOfStockDoesNotSaveOrPublish() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(request));

        verify(stock).hasStock("SKU-BAG", 2);
        verifyNoInteractions(ids, store, publisher);
    }

    @Test
    void storeFailureStopsPublishing() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-FAIL");
        doThrow(new IllegalStateException("Store unavailable"))
                .when(store).save(any(StoredOrder.class));

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(request));

        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void emptyOrderLinesAreRejectedBeforeIO() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines()
                        .build();

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(request));

        verifyNoInteractions(stock, ids, store, publisher);
    }
}
```

### Tám test nhưng không có mock CustomerProfile/OrderLine

| Test | Dữ liệu đầu vào khác biệt | Điều đang bảo vệ |
| --- | --- | --- |
| `goldCustomerPersistsExpectedBusinessAmounts` | `.gold()` | Chiết khấu, phí, tổng, trạng thái và dữ liệu lưu. |
| `standardCustomerAtFreeShippingThreshold` | Một dòng 3 × 100.000 | Ngưỡng miễn phí và không giảm giá STANDARD. |
| `outsideCityHasDifferentDeliveryFee` | `.outsideCity()` | Phí giao hàng khác vùng. |
| `multipleRealLinesAreAggregatedCorrectly` | Hai dòng `OrderLine` | Tổng hợp subtotal của danh sách thật. |
| `invalidLinePreventsCallsToAllCollaborators` | Quantity 0 | Validation trước mọi I/O. |
| `outOfStockDoesNotSaveOrPublish` | Stock stub trả false | Không lưu/phát khi hết hàng. |
| `storeFailureStopsPublishing` | Store mock ném lỗi | Không phát biên lai thành công sau lỗi lưu đồng bộ. |
| `emptyOrderLinesAreRejectedBeforeIO` | `.lines()` | Không cho phép đơn rỗng. |

Điểm quan trọng: builder **điều khiển dữ liệu**, không điều khiển SUT. Mockito chỉ stub những port cần cho kịch bản. Không có `when(customer.tier())`, `when(lines.get(0))` hay `RETURNS_DEEP_STUBS`.

**Không cần verify mọi getter** trong `CustomerProfile`: dữ liệu thật đã được đưa vào SUT; test xác minh **kết quả và đối tượng được lưu**. Khi refactor từ `customer.address().region()` sang một value object khác nhưng giữ chính sách giao hàng, phần lớn các kiểm chứng nghiệp vụ vẫn giữ được mục đích.

## 9. Vì sao captor phù hợp hơn mock entity được lưu?

Một lỗi thiết kế có thể xuất hiện sau khi đã làm tốt builder đầu vào: test lại mock `StoredOrder` hoặc tạo sẵn một `StoredOrder` giả rồi ép SUT dùng object ấy. Nhưng SUT **tự tính tiền và tự tạo entity**, nên điều cần kiểm tra chính là **đối tượng thực được truyền vào `save`**.

```java
// Sau khi SUT đã checkout thành công:
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());
StoredOrder saved = captor.getValue();

assertEquals(30_000L, saved.discountVnd());
assertEquals(15_000L, saved.shippingFeeVnd());
assertEquals(285_000L, saved.totalVnd());
```

Đây là trích đoạn từ một test đã có `store` là mock và đã chạy `sut.checkout(...)`. Không thể gọi `captor.getValue()` trước khi có `verify(...capture())` thành công.

Captor có hai công dụng lớn:

1. Đọc nhiều field với **thông báo assertion rõ** khi một field sai.
2. So sánh entity thực được lưu với dữ liệu đầu vào hoặc kết quả nghiệp vụ đã biết.

Nếu `StoredOrder` là record và mọi trường đều xác định, `verify(store).save(new StoredOrder(...))` cũng hợp lệ. Nếu chỉ một điều kiện nhỏ cần kiểm tra, `argThat(...)` có thể gọn hơn. Chọn theo **độ rõ của test**, không theo số lượng API Mockito được dùng.

### Không nhầm captor với persistence thật

`verify(store).save(...)` chỉ chứng minh SUT **gọi mock store** với đối số ấy. Nó không chứng minh database đã commit, ID do DB sinh hay transaction đã hoàn tất. Đối với Spring Data/JPA và database, cần integration test ở đúng ranh giới.

Với entity mutable, captor giữ **tham chiếu**, không tự tạo snapshot ở thời điểm gọi. Ở ví dụ, `StoredOrder` và `OrderLine` là record bất biến, còn `List` đã được sao chép, nên việc kiểm tra sau Act không có vấn đề mutation thường gặp của một JPA entity có setter.

## 10. Vì sao không dùng chính builder để tính expected?

Một test-data builder tốt **chỉ dựng dữ liệu**, không lập lại logic SUT. Xét phản ví dụ:

```java
// PHẢN VÍ DỤ: không nên dùng helper của SUT để tự suy expected.
long expectedTotal =
        OrderPricing.calculateTotal(request);

assertEquals(expectedTotal, sut.checkout(request).totalVnd());
```

Đây là snippet ý tưởng; `OrderPricing` không nằm trong mã hoàn chỉnh của bài. Nếu cả helper tính expected và SUT dùng **cùng một công thức sai**, test có thể pass vì so sai với sai.

Tốt hơn:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout().gold().build();

// Kỳ vọng đến từ ví dụ nghiệp vụ độc lập:
// subtotal 300.000 - discount 30.000 + shipping 15.000.
assertEquals(
        new CheckoutReceipt("ORD-GOLD", 285_000L),
        sut.checkout(request));
```

Snippet này cần stubbing `stock`/`ids` như ở test đầy đủ. **Expected value cố định và có nguồn gốc từ hợp đồng**, không phải kết quả của một helper tính giá mà ta cũng đang kiểm tra.

### Phân biệt test-data builder và expected-object builder

Một `CheckoutRequestBuilder` giúp tạo **input**. Nếu sản phẩm lưu một entity có rất nhiều trường, một builder cho **expected entity** đôi khi giúp so sánh, nhưng có hai rủi ro:

- Mặc định của expected builder vô tình **bỏ qua field** mà test thực sự cần kiểm tra.
- Cả input và expected đều được dựng qua cùng một helper có bug, tạo false positive.

Với những trường nghiệp vụ chính, assertion trực tiếp `assertEquals(30_000L, saved.discountVnd())` thường rõ hơn một expected builder tạo đủ 30 field nhưng khó thấy test đang kiểm tra gì.

## 11. Mặc định hợp lệ và override có ý nghĩa

Một builder hiệu quả nên có **một “happy path” hợp lệ**:

```java
CheckoutRequest baseline =
        CheckoutRequestBuilder.aCheckout().build();
```

Khi test về vùng giao hàng:

```java
CheckoutRequest outside =
        CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
```

Khi test validation về quantity:

```java
CheckoutRequest invalid =
        CheckoutRequestBuilder.aCheckout()
                .lines(new OrderLine("SKU-BAG", 0, 150_000L))
                .build();
```

**Builder vẫn được phép tạo dữ liệu không hợp lệ** cho negative test. Mặc định hợp lệ không có nghĩa builder phải cấm mọi input sai ngay trong `build()`. Nếu builder tự reject `quantity = 0` trước SUT, test sẽ kiểm tra builder chứ không kiểm tra validation của `OrderCheckoutService`.

Để dữ liệu xấu **đúng nơi**:

- `lines()` cho danh sách rỗng, giúp test validation SUT.
- `lines(new OrderLine(..., 0, ...))` cho quantity 0.
- `street("")` cho địa chỉ không hợp lệ nếu luật SUT kiểm tra.
- Không dùng `lines(null)` khi record `List.copyOf` đã cấm null từ lúc dựng; nếu bài cần kiểm tra `null` collection ở SUT, phải thiết kế model/validation theo hợp đồng tương ứng.

### Tên builder phải nói lên khác biệt, không che business case

So sánh:

```java
// Khó hiểu: không biết "scenario 7" là gì.
CheckoutRequest request = Fixtures.scenario7();

// Diễn đạt mục đích:
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .outsideCity()
                .build();
```

Nếu hai thay đổi cùng lúc ảnh hưởng nhiều nhánh, cân nhắc tạo test riêng để lỗi có ý nghĩa. Builder làm việc đó **dễ dàng**, nhưng không bắt test lúc nào cũng override mọi field.

## 12. Tính độc lập: builder mới, object mới, collection mới

Một trong những lỗi phổ biến khi chia sẻ dữ liệu test là **shared mutable state**.

Phản ví dụ:

```java
// PHẢN VÍ DỤ: cùng một builder mutable dùng chung nhiều test.
static final CheckoutRequestBuilder SHARED =
        CheckoutRequestBuilder.aCheckout();

// Test A có thể gọi SHARED.gold().
// Test B lại dùng SHARED.build() và vô tình nhận GOLD.
```

Với JUnit chạy song song, sai khác càng khó dự đoán. Trong bài, `aCheckout()` tạo một builder mới:

```java
CheckoutRequest a =
        CheckoutRequestBuilder.aCheckout().gold().build();

CheckoutRequest b =
        CheckoutRequestBuilder.aCheckout().build();

assertEquals(CustomerTier.GOLD, a.customer().tier());
assertEquals(CustomerTier.STANDARD, b.customer().tier());
```

Không dùng `static` builder mutable, `ArrayList` dùng chung hoặc một singleton fixture có setter. Nếu cần chia sẻ cấu hình chung, hãy chia sẻ **factory tạo mới**, không chia sẻ object đang được sửa.

### Build nhiều lần từ cùng builder có an toàn không?

Trong implementation minh họa, mỗi `build()` tạo `CustomerProfile`/`ShippingAddress` mới và `CheckoutRequest` sao chép danh sách, nên những request đã build không bị thay đổi khi builder sửa `lines`/`tier` về sau. Tuy nhiên, **bản thân builder vẫn mutable, không thread-safe**. Không gọi cùng một builder từ nhiều thread hoặc giữ nó qua nhiều test.

Một lựa chọn cao hơn là immutable builder: mỗi `with...` trả **builder mới** và giữ cấu trúc data bất biến. Nhưng thêm lớp phức tạp ấy chỉ đáng làm nếu việc tái sử dụng builder giữa các workflow thực sự mang lại lợi ích. Với đa số unit test, **builder mutable cục bộ, tạo mới mỗi lần** là đủ.

## 13. Test-data builder và production builder khác nhau

Một câu hỏi thường gặp là “đã có Lombok `@Builder` hoặc builder trong code production thì có cần test-data builder nữa không?”

Hai thứ có mục tiêu khác nhau:

| Production builder | Test-data builder |
| --- | --- |
| Giúp mã production tạo object theo API đã thiết kế. | Giúp **test** tạo dữ liệu đại diện một kịch bản với mặc định hợp lệ. |
| Có thể yêu cầu nhiều trường bắt buộc. | Thường tự điền trường không liên quan để test bớt nhiễu. |
| Phải tuân thủ invariant của domain model. | Có thể cần cố ý dựng edge case/invalid case theo ranh giới validation. |
| Là một phần API production. | Có thể nằm hoàn toàn trong `src/test/java`. |
| Không nên bị sửa chỉ vì một test viết dài. | Có thể tối ưu tên method theo ngôn ngữ test. |

Ví dụ nếu production có:

```java
CustomerProfile.builder()
        .customerId("C-101")
        .tier(CustomerTier.GOLD)
        .address(new ShippingAddress("12 Le Loi", Region.HCM))
        .build();
```

đó là **cú pháp minh họa** cho một production builder có thể tồn tại; record `CustomerProfile` của bài **không tự có method `builder()`**. Nếu dùng Lombok hoặc thư viện khác, cần dependency/annotation tương ứng.

Test-data builder vẫn hữu ích khi nhiều test chỉ cần thay một field nhưng production builder đòi nhập lại tất cả field. Tuy nhiên, nếu object chỉ có hai tham số dễ hiểu, gọi constructor/record trực tiếp có thể **rõ hơn** tạo thêm builder.

## 14. Object Mother, factory fixture và builder: chọn theo độ đa dạng

Có nhiều cách tạo dữ liệu test, không có một đáp án đúng cho mọi dự án.

### Factory function đơn giản

```java
static OrderLine aBagLine() {
    return new OrderLine("SKU-BAG", 2, 150_000L);
}
```

Khi chỉ có một hoặc hai object lặp, factory nhỏ thường đã đủ. Không cần tạo một DSL builder dài.

### Object Mother

Object Mother đặt tên **kịch bản hoàn chỉnh**:

```java
final class CheckoutSamples {
    static CheckoutRequest goldCustomerInHcm() {
        return CheckoutRequestBuilder.aCheckout()
                .gold()
                .build();
    }

    static CheckoutRequest outsideCitySingleMug() {
        return CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
    }
}
```

Tên thể hiện ngữ nghĩa nhưng nếu số tổ hợp lớn, class dễ nở thành `goldWithTwoLinesOutsideCityAnd...`. Khi cần biến đổi nhiều thuộc tính độc lập, builder linh hoạt hơn.

### Builder có mặc định

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .lines(new OrderLine("SKU-BAG", 2, 150_000L))
                .build();
```

Builder giúp đặt tên **phần khác biệt** mà không cần một factory mới cho mọi tổ hợp. Có thể kết hợp Object Mother với builder như trên.

### Parameterized tests

Khi nhiều input chỉ khác `tier`, `region` hoặc tổng tiền, `@ParameterizedTest` giảm lặp phần kiểm tra. Nhưng không nên làm các test chuyên biệt quá tổng quát đến mức khó biết kịch bản nào đã fail.

## 15. Parameterized test cho ngưỡng và biến thể

Dưới đây là một test JUnit Jupiter độc lập dùng `@CsvSource`. Nó tạo mock mới cho mỗi invocation và sử dụng builder dữ liệu thật.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutPricingExamplesTest {
    @ParameterizedTest(name = "{0}, {1}: total={3}")
    @CsvSource({
            "STANDARD, HCM, 100000, 115000",
            "STANDARD, OTHER, 100000, 130000",
            "GOLD, HCM, 300000, 285000",
            "GOLD, OTHER, 300000, 300000",
            "GOLD, HCM, 199999, 214999"
    })
    void usesBusinessPolicyForRealInput(
            CustomerTier tier,
            Region region,
            long singleLineSubtotalVnd,
            long expectedTotalVnd) {

        StockPort stock = mock(StockPort.class);
        OrderIds ids = mock(OrderIds.class);
        OrderStore store = mock(OrderStore.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .tier(tier)
                        .region(region)
                        .lines(new OrderLine(
                                "SKU-ONE", 1, singleLineSubtotalVnd))
                        .build();

        when(stock.hasStock("SKU-ONE", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-CASE");

        Clock clock = Clock.fixed(
                Instant.parse("2026-10-15T09:30:00Z"),
                ZoneOffset.UTC);

        OrderCheckoutService sut = new OrderCheckoutService(
                stock, ids, store, publisher, clock);

        CheckoutReceipt result = sut.checkout(request);

        assertEquals(expectedTotalVnd, result.totalVnd());

        ArgumentCaptor<StoredOrder> saved =
                ArgumentCaptor.forClass(StoredOrder.class);
        verify(store).save(saved.capture());
        assertEquals(
                expectedTotalVnd, saved.getValue().totalVnd());

        verify(publisher).publish(
                new CheckoutReceipt("ORD-CASE", expectedTotalVnd));
    }
}
```

Bảng `@CsvSource` **ghi expected amount cụ thể**, không tự gọi helper SUT. Ví dụ GOLD, OTHER, 300.000: discount 30.000, afterDiscount 270.000, shipping 30.000 nên total 300.000. Đây là một test có thể bắt lỗi khác giữa HCM và OTHER ngay cả khi hai input có cùng subtotal.

**Lưu ý phụ thuộc:** `@ParameterizedTest` thuộc `junit-jupiter-params`; project cần có module thích hợp. Đoạn này không cần Spring context hay DB.

### Khi nào không nên parameterize?

Không gộp vào một bảng những ca có hợp đồng **khác loại**, ví dụ “input sai không gọi dependency”, “stock hết hàng” và “save ném ngoại lệ”. Những ca đó có assertion/interaction riêng; một `@Test` có tên rõ ràng giúp chẩn đoán tốt hơn.

## 16. Tránh builder che dữ liệu quyết định

Mặc định tốt có thể trở thành **nguy hiểm** nếu một test phụ thuộc vào field nhưng không ai nhìn thấy field đó trong tên hoặc setup.

Ví dụ:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout().build();

// Test kiểm tra ngưỡng miễn phí giao hàng,
// nhưng mặc định ngầm là 2 × 150.000 = 300.000.
```

Nếu maintainer thay mặc định builder thành 2 × 100.000 để phục vụ nhiều test khác, ca ngưỡng sẽ đổi ý nghĩa. Nên thể hiện rõ dữ liệu **quyết định outcome**:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .lines(new OrderLine("SKU-BAG", 3, 100_000L))
                .build();
```

Một quy tắc dễ nhớ:

- **Ẩn những dữ liệu không liên quan** trong default builder.
- **Hiện rõ dữ liệu quyết định hành vi** trong mỗi ca test.
- Nếu dùng factory có tên ngữ nghĩa như `goldCustomerInHcm()`, tên phải đủ để người đọc hiểu lý do chọn case.
- Ghi expected value độc lập, không lấy từ builder/SUT rồi vô tình tính lại cùng công thức.

Điều này giúp test thực sự là **tài liệu sống của nghiệp vụ**, không phải chỉ là một cách rút ngắn code.

## 17. Kiểm thử tương tác vừa đủ, không kiểm tra mọi chi tiết

Với SUT dùng dữ liệu thật và port mock, rất dễ bị cám dỗ viết:

```java
// Không cần nếu không thuộc hợp đồng:
verify(stock).hasStock("SKU-BAG", 2);
verify(ids).nextOrderId();
verify(store).save(any(StoredOrder.class));
verify(publisher).publish(any(CheckoutReceipt.class));
verifyNoMoreInteractions(stock, ids, store, publisher);
```

Một số câu có ích trong tình huống cụ thể, nhưng cả chuỗi verification chưa bảo đảm **số tiền đúng** hoặc **trạng thái đúng**. `verifyNoMoreInteractions` trên mọi collaborator có thể làm test đỏ khi SUT bổ sung một phép đọc không ảnh hưởng hành vi.

Thay vào đó, thường ưu tiên:

1. **Assert kết quả nghiệp vụ**: tổng tiền chính xác, lỗi chính xác.
2. **Inspect đối tượng được lưu** khi dữ liệu lưu là phần hợp đồng.
3. **Verify tác dụng phụ quan trọng**: phát đúng receipt, không lưu/phát khi input sai/hết hàng.
4. **Chỉ đếm thứ tự/số lần** khi trùng tác dụng phụ thực sự gây hại hoặc yêu cầu quy định.

Với `StockPort.hasStock(...)`, khi SUT chỉ có một dòng và test cần đảm bảo có kiểm tra tồn kho, `verify(stock).hasStock(...)` có ý nghĩa. Nhưng test không nên mặc định verify từng getter của `OrderLine` hay số lần SUT đọc field, vì đó là chi tiết triển khai.

### Hạn chế thử mọi tương tác chỉ vì Mockito cho phép

Mockito rất tốt để quan sát interaction; sử dụng khả năng ấy thiếu chọn lọc biến unit test thành “ảnh chụp” thuật toán. Khi production đổi từ vòng lặp sang stream mà đầu ra/hậu quả không đổi, test nên giữ giá trị. Một test đỏ chỉ vì SUT đọc profile hai lần thay vì một lần là tín hiệu **oververification**.

## 18. Fake in-memory khi cần dữ liệu lưu qua nhiều hành động

Mock + captor hợp với một lời gọi `save` có vài field cần inspect. Khi test có một chuỗi checkout và muốn quan sát **nhiều đơn đã lưu**, recording fake có thể đơn giản hơn `times(n)`/`getAllValues()`.

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved = new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
```

Trong unit test đồng bộ, tiêm fake này cùng một `CheckoutRequestBuilder` tạo request mới cho mỗi action. Sau đó assert `savedOrders()` chứa các bản ghi đúng.

**Giới hạn:** fake dùng `ArrayList` không thread-safe, không mô phỏng transaction, unique constraint, ORM flush hay ID do DB cấp. Nếu chạy callback từ nhiều thread, cần fake an toàn luồng và đồng bộ completion; nếu muốn chứng minh database thật commit, phải dùng integration test với DB thích hợp.

Có thể kết hợp:

- Builder cho **dữ liệu đầu vào**.
- Fake cho **kho có trạng thái đơn giản**.
- Mockito mock cho **publisher** để phát hiện sự kiện không mong muốn.
- `Clock.fixed` và stub ID cho **tính xác định**.

Không có lý do phải mock **mọi** collaborator chỉ vì một test đang dùng Mockito.

## 19. Khi nào đồ thị mock thực sự có lý do tồn tại?

Không nên thay mọi mock bằng một builder theo kiểu máy móc. Một số API legacy chỉ cung cấp interface read-only nhiều tầng từ thư viện ngoài, không có constructor công khai hoặc dễ tạo implementation thật. Deep stubs có thể là **giải pháp tạm thời** để cô lập ranh giới đó.

Trước khi quyết định, hãy hỏi:

- Dữ liệu tầng sâu có phải **giá trị của domain** do ứng dụng sở hữu không? Nếu có, tạo object thật.
- API có chỉ là **view của thư viện ngoài** hoặc object khó tạo? Có thể dùng adapter/interface mỏng để đơn giản hóa.
- Có cần mô phỏng **hành vi động** tại từng node, hay chỉ đọc vài field bất biến? Với chỉ đọc dữ liệu, builder/factory dễ hiểu hơn.
- Deep stub có đang làm test **phụ thuộc vào chuỗi method** dễ thay đổi? Đó là tín hiệu nên refactor boundary.
- Có thể tạo **fake nhỏ** thay vì hàng chục `when` với default answer không?
- Refactor sản phẩm để “dễ test” có làm API production phức tạp hơn không? Đừng đổi thiết kế chỉ để thỏa sở thích cú pháp test.

Nếu bắt buộc dùng `RETURNS_DEEP_STUBS`, khoanh phạm vi tại một collaborator legacy, hạn chế `verify` getter, và đặt tên test theo **hành vi nghiệp vụ**. Sau này có thể chuyển logic tới một adapter/port có dữ liệu đơn giản để bớt phụ thuộc cấu trúc.

## 20. Các lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Test có 20 `when(...get...get...)` | Mock cả đồ thị DTO/domain object. | Dựng value objects/record thật bằng builder. |
| `RETURNS_DEEP_STUBS` làm test khó sửa | Test biết quá nhiều đường dẫn getter. | Chuyển sang request thật hoặc adapter mỏng. |
| Test mock `List<OrderLine>` và stub `size/get` | Collection bị biến thành collaborator. | Dùng `List.of(...)` thật. |
| Test sửa builder `static` từ nhiều ca | State rò giữa các test hoặc chạy song song. | Factory `aCheckout()` tạo builder mới mỗi lần. |
| Test bất ngờ chuyển sang GOLD | Builder mutable bị tái sử dụng. | Không chia sẻ builder; giữ default rõ ràng. |
| Negative test quantity 0 fail ngay trong builder | Builder tự validation thay SUT. | Cho phép cố ý dựng dữ liệu sai tại test seam thích hợp. |
| `List.copyOf` nhưng field của element vẫn đổi | Copy danh sách không copy sâu object mutable. | Dùng immutable element hoặc snapshot sâu khi cần. |
| Test free shipping vỡ khi default fixture thay đổi | Field quyết định đang bị ẩn trong default. | Override rõ line amount/region/tier liên quan. |
| Test expected dùng chính helper tính giá SUT | Cùng công thức sai khiến test pass. | Viết expected amount từ business table độc lập. |
| Test chỉ `verify(save(any()))` | Không kiểm tra nội dung cần lưu. | Captor/record equality assert field quan trọng. |
| Test `verifyNoMoreInteractions` mọi mock | Quá ràng buộc số lần/helper. | Chỉ verify side effect theo hợp đồng. |
| Fake in-memory thay database integration test | Fake không có transaction/constraint. | Dùng integration test cho persistence thật. |
| Spy repository thật để lấy history | Có thể chạy I/O thật. | Mock interface hoặc dùng fake; test adapter riêng. |
| Một builder dùng cho mọi loại aggregate | DSL quá lớn, nhiều mặc định khó hiểu. | Tách builder theo đối tượng/kịch bản, giữ lớp nhỏ. |
| Test mock cả SUT rồi kiểm tra stubbing | Không chạy logic cần kiểm tra. | Tạo SUT thật với collaborator giả. |

## 21. Checklist review chất lượng bài test

Trước khi chấp nhận một unit test cho workflow có dữ liệu phức tạp, hãy kiểm tra:

1. **SUT thật có chạy không?** Test không nên stub chính method đang được kiểm thử.
2. **Đâu là data, đâu là collaborator?** Record/DTO/collection nên dùng giá trị thật khi có thể.
3. **Có đang mock một cây getter không?** Nếu có, xem liệu builder hoặc adapter có làm rõ hơn.
4. **Builder có mặc định hợp lệ không?** `aCheckout().build()` cần tạo case chuẩn.
5. **Mỗi test có builder mới không?** Tránh static mutable fixture.
6. **Những field quyết định hành vi có hiện rõ không?** Tier, region, ngưỡng tiền, quantity.
7. **Builder có tránh tính hộ expected không?** Kỳ vọng phải độc lập với logic SUT.
8. **Dữ liệu đã bất biến đủ chưa?** Chú ý collection copy là shallow copy.
9. **Có kiểm tra cả nhánh thất bại không?** Invalid input, hết hàng, lỗi lưu.
10. **Có dùng captor đúng chỗ không?** Capture `save(...)` sau khi SUT chạy, assert business fields.
11. **Verification có vừa đủ không?** Đừng đếm getter/helper không thuộc contract.
12. **Mockito stubbing có dư không?** Với `MockitoExtension`, stub không dùng có thể gây `UnnecessaryStubbingException`.
13. **Có đang dùng matcher quá rộng không?** `any()` giúp test pass nhưng có thể bỏ lọt dữ liệu sai.
14. **Có phụ thuộc đồng hồ/ID ngẫu nhiên không?** Dùng `Clock.fixed` và stub nguồn ID.
15. **Đã phân biệt mock với hạ tầng thật chưa?** `save` và `publish` mock không chứng minh commit/delivery.
16. **Có test nào quá dài vì fixture không?** Factory/builder nên giảm nhiễu, không che ngữ cảnh.
17. **Thay đổi implementation không đổi nghiệp vụ có làm test đỏ không?** Nếu có, xem oververification.
18. **Có loại test khác phù hợp hơn không?** Fake, parameterized, repository integration hoặc contract test.

## 22. Bài tập tự kiểm tra

**Bài 1.** Một test viết `when(order.customer().address().region()).thenReturn(Region.HCM)` với deep stubs. Vì sao builder thường tốt hơn nếu `order/customer/address` là dữ liệu do ứng dụng sở hữu?

**Đáp án:** Builder tạo object thật và test mô tả input nghiệp vụ; giảm phụ thuộc vào chuỗi getter và default answer của mock. Refactor cấu trúc object ít buộc thay đổi test chỉ vì cách đọc field.

**Bài 2.** `CheckoutRequestBuilder.aCheckout().gold().build()` có subtotal 300.000 VND tại HCM. Tổng theo quy tắc bài là bao nhiêu?

**Đáp án:** Giảm 10% là 30.000, còn 270.000, phí giao HCM 15.000, tổng **285.000 VND**.

**Bài 3.** Một builder có `static final CheckoutRequestBuilder SHARED` rồi test A gọi `SHARED.gold()`. Test B có thể gặp vấn đề gì?

**Đáp án:** Test B vô tình nhận trạng thái GOLD do builder mutable được chia sẻ, làm test phụ thuộc thứ tự và có thể race khi chạy song song. Tạo builder mới mỗi lượt.

**Bài 4.** Vì sao mặc định hợp lệ không đồng nghĩa builder phải cấm input quantity 0?

**Đáp án:** Test validation cần chủ động tạo input không hợp lệ để chạy và kiểm tra SUT. Builder không nên lấy mất trách nhiệm validation đang được kiểm thử nếu model cho phép dựng input như vậy.

**Bài 5.** Nếu `CheckoutRequest` dùng `List.copyOf(lines)` nhưng `OrderLine` là class có setter, danh sách đã hoàn toàn bất biến chưa?

**Đáp án:** Chưa. `List.copyOf` chỉ sao chép cấu trúc/giữ tham chiếu phần tử; các object mutable bên trong vẫn có thể bị sửa. Dùng phần tử immutable hoặc deep snapshot khi cần.

**Bài 6.** Với một DTO nhiều field do SUT tự tạo rồi gọi `store.save(dto)`, nên mock DTO ấy hay capture đối số thật?

**Đáp án:** Thường capture đối số trên `verify(store).save(captor.capture())`, rồi assert những trường nghiệp vụ quan trọng. Không cần mock entity/record SUT đã tạo.

**Bài 7.** Test muốn chứng minh dữ liệu được **commit** vào PostgreSQL. Mockito `verify(store).save(...)` có đủ không?

**Đáp án:** Không. Đây chỉ là tương tác với mock. Cần repository/database integration test có transaction và assertion dữ liệu thật.

**Bài 8.** Mỗi ca test checkout chỉ cần khác một `Region`. Cần tạo ba mock customer/receiver/shipping hay làm gì?

**Đáp án:** Tạo request thật qua builder và dùng `.region(Region.OTHER)` hoặc `.outsideCity()`. Chỉ stub các port I/O cần thiết.

**Bài 9.** Vì sao không nên dùng `OrderPricing.calculateTotal(request)` để tính expected total trong unit test của chính OrderPricing hoặc SUT dùng chung helper ấy?

**Đáp án:** Expected và actual có thể lặp lại cùng công thức sai, tạo false positive. Dùng ví dụ số cụ thể độc lập từ chính sách nghiệp vụ.

**Bài 10.** Một test chỉ cần khẳng định đơn GOLD được giảm đúng 30.000. Có nên luôn dùng `verifyNoMoreInteractions` cho toàn bộ stock, store, IDs và publisher không?

**Đáp án:** Không. Kiểm tra số tiền và tác dụng phụ quan trọng trước; thêm verification âm tính rộng chỉ khi không có interaction bổ sung thực sự là hợp đồng.

**Bài 11.** Khi nào Object Mother tốt hơn builder, và khi nào ngược lại?

**Đáp án:** Object Mother/factory có tên hợp với một số kịch bản cố định, ví dụ `goldCustomerInHcm()`. Builder phù hợp khi cần biến đổi nhiều thuộc tính độc lập theo các tổ hợp khác nhau.

**Bài 12.** Một test có hai chục `when(...)` để trả getter của các class dữ liệu, nhưng chỉ một stub gọi HTTP là thật sự cần cô lập. Nên refactor theo hướng nào?

**Đáp án:** Tạo object dữ liệu thật bằng constructor/builder; giữ mock HTTP collaborator. SUT thật chạy, assert kết quả và interaction tại boundary.

**Bài 13.** Nếu một fake `InMemoryOrderStore` lưu vào `ArrayList`, có dùng nguyên fake đó để kiểm thử ghi đồng thời từ nhiều worker không?

**Đáp án:** Không mặc định. `ArrayList` không thread-safe; cần fake được đồng bộ thích hợp và test completion, hoặc kiểm thử tầng lưu trữ thật khi mục tiêu là concurrency.

**Bài 14.** Khi nào một test-data builder có thể làm test khó hiểu hơn?

**Đáp án:** Khi nó che field quyết định outcome, chứa logic tính expected, có quá nhiều method/mặc định bí ẩn hoặc được chia sẻ mutable. Nên giữ builder nhỏ và hiển thị các khác biệt nghiệp vụ.

**Bài 15.** Một dự án đã có production Lombok builder. Có bắt buộc tạo thêm test-data builder không?

**Đáp án:** Không. Nếu production builder đã rõ và đủ gọn thì dùng trực tiếp. Test-data builder chỉ đáng thêm khi cần defaults/kịch bản test mà không làm thay đổi API production.

**Bài 16.** Nếu `stock.hasStock(...)` bị stub nhưng test invalid request không đi tới stock, `MockitoExtension` có thể cảnh báo gì?

**Đáp án:** `UnnecessaryStubbingException` trong chế độ strict stubbing khi stub không dùng. Chỉ stub collaborator thực sự được gọi trong kịch bản đó.

**Bài 17.** Một test khẳng định `verify(store).save(any(StoredOrder.class))`. Nó có bắt được lỗi tổng 285.000 bị ghi thành 258.000 không?

**Đáp án:** Không. Matcher `any(StoredOrder.class)` không kiểm tra field; cần captor, record equality hoặc `argThat` với điều kiện đúng hợp đồng.

**Bài 18.** Sau khi thay đổi cấu trúc `ShippingAddress` nhưng chính sách phí giao hàng không đổi, test nào nên còn giá trị hơn: verify chuỗi getter hay assert shipping fee của đơn đã lưu?

**Đáp án:** Assertion về `shippingFeeVnd`/`totalVnd` bảo vệ chính sách nghiệp vụ; verify getter gắn với cấu trúc triển khai và dễ vỡ khi refactor.

## Ghi nhớ

**Test-data builder giúp biến một test Mockito từ “đồ thị object giả” thành “kịch bản nghiệp vụ với dữ liệu thật”.** Dùng record/value object và collection thật cho input; dùng builder có **mặc định hợp lệ, override rõ và không chia sẻ mutable state**; chỉ mock các collaborator có hành vi cần cô lập. Chạy SUT thật, assert số liệu kỳ vọng độc lập, dùng `ArgumentCaptor` hoặc value equality để kiểm tra dữ liệu được yêu cầu lưu, và `verify` những tác dụng phụ thực sự quan trọng. Tránh `RETURNS_DEEP_STUBS`, mock DTO, matcher quá rộng và đếm getter/helper chỉ vì Mockito cho phép. Khi workflow cần trạng thái dài hoặc I/O thật, chọn fake/integration test phù hợp. Mục tiêu cuối cùng là **bài test đọc được như mô tả hành vi và vẫn đáng tin khi implementation được refactor**.
