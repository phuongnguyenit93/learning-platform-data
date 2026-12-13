# Thu thập đối tượng được lưu và kiểm tra trường nghiệp vụ

Trong chương **Kiểm thử nghiệp vụ** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành sử dụng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher tới `verify` và `ArgumentCaptor`. Một tình huống rất thường gặp là **đối tượng đang kiểm thử (SUT) tự tính toán rồi tạo một entity/record để đưa cho repository lưu**. Test không giữ tham chiếu tới đối tượng vừa được tạo, nhưng vẫn cần biết **dữ liệu nào đã được yêu cầu lưu**: số tiền, chiết khấu, trạng thái, mã đơn, thời điểm và các trường nghiệp vụ khác.

`ArgumentCaptor<T>` giải quyết nhu cầu đó. Ta đặt `captor.capture()` trong `verify(repository).save(...)`, sau đó đọc đối số thực qua `captor.getValue()` và viết assertion theo **quy tắc nghiệp vụ**. Cách này mạnh hơn việc chỉ xác minh `save(any())` đã xảy ra, nhưng không buộc test phải kiểm tra từng bước triển khai bên trong SUT.

> **Giới hạn cần nhớ:** bắt được đối tượng được truyền vào `save(...)` chứng minh SUT đã **yêu cầu repository lưu dữ liệu đó**. Nó **không tự chứng minh** database đã commit, ID được DB cấp, trigger đã chạy hay transaction đã hoàn tất. Những điều đó cần integration test tại ranh giới lưu trữ thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định ranh giới giữa **logic nghiệp vụ thật**, **repository mock**, **test data** và **đối tượng được lưu**.
2. Dùng `@Captor ArgumentCaptor<StoredOrder>` hoặc `ArgumentCaptor.forClass(...)` để bắt đối số của `save(...)`.
3. Kiểm tra những trường nghiệp vụ có ý nghĩa: subtotal, discount, shipping fee, total, trạng thái, mã ID và thời điểm tạo.
4. Phân biệt `verify(repository).save(any(...))`, kiểm chứng bằng đối tượng kỳ vọng, `argThat(...)` và `ArgumentCaptor`.
5. Kiểm tra nhánh thất bại **không được gọi save**, cũng như thao tác tiếp theo không diễn ra nếu save báo lỗi.
6. Nhận biết giới hạn của captor với đối tượng mutable, nhiều lời gọi `save`, repository trả về entity và khả năng lưu trữ thực.
7. Viết test bền vững khi refactor bằng cách khẳng định **hợp đồng nghiệp vụ**, không kiểm tra mọi helper hoặc thuật toán trung gian.

## 2. Tại sao chỉ verify save được gọi là chưa đủ?

Giả sử người mua đặt 2 chiếc túi, đơn giá 150.000 VND, được chiết khấu 10% và phải trả phí giao hàng. Unit test chỉ viết:

```java
verify(orderStore).save(any(StoredOrder.class));
```

Phép kiểm tra này chứng minh `save` được gọi đúng một lần với một đối tượng `StoredOrder` không phải `null`, nhưng **không phát hiện** những lỗi như:

- SUT tính đúng tổng tiền trả về nhưng ghi vào entity **một giá trị khác**.
- Chiết khấu 30.000 VND bị ghi nhầm thành 3.000 VND.
- Phí giao hàng bị thiếu hoặc tính hai lần.
- Đơn mới được lưu với trạng thái `PAID` dù chưa có xác nhận thanh toán.
- Mã đơn lấy từ nguồn sinh ID không được gắn vào entity.
- Thời điểm lưu dùng `Instant.now()` không kiểm soát, gây sai lệch dữ liệu.

Khi **dữ liệu ghi ra repository** là kết quả nghiệp vụ cần bảo vệ, ta phải quan sát chính đối số SUT đã truyền cho repository.

| Câu hỏi kiểm thử | Cách quan sát phù hợp |
| --- | --- |
| Có yêu cầu lưu đơn hay không? | `verify(store).save(any(StoredOrder.class))` hoặc `verifyNoInteractions(store)`. |
| Mọi giá trị kỳ vọng đã biết chính xác? | `verify(store).save(new StoredOrder(...))` nếu class có `equals` theo giá trị. |
| Cần kiểm tra một số trường và quan hệ giữa các trường? | `ArgumentCaptor<StoredOrder>` + assertion trên `getValue()`. |
| Chỉ cần một điều kiện đơn giản? | `verify(store).save(argThat(o -> ...))`. |
| SUT lưu nhiều bản ghi trong một kịch bản? | `verify(store, times(n)).save(captor.capture())` và `getAllValues()`. |
| Cần chứng minh DB thật nhận/commit dữ liệu? | Repository/database integration test, không chỉ mock. |

**Captor không phải loại test double mới.** Repository là collaborator được thay bằng mock; captor là công cụ **đọc tương tác** với mock đó.

## 3. Xây dựng hợp đồng nghiệp vụ có thể kiểm thử

Ta xây dựng tình huống đặt hàng với các quy tắc **được định nghĩa rõ trước khi viết test**:

1. `sku` phải khác `null`/khác chuỗi trắng; `quantity` và `unitPriceVnd` phải dương; `tier` phải có giá trị.
2. Phải kiểm tra tồn kho **trước khi tạo và lưu đơn**. Hết hàng thì không lưu, không phát sự kiện.
3. `subtotalVnd = quantity × unitPriceVnd`; dùng kiểu `long` và `Math.multiplyExact` để phát hiện tràn số.
4. Khách `GOLD` có subtotal **từ 200.000 VND trở lên** được giảm **10% subtotal** (phép chia nguyên VND, làm tròn xuống theo quy tắc ví dụ). Khách `REGULAR` không được giảm.
5. Phí giao hàng là **15.000 VND** nếu số tiền **sau chiết khấu** nhỏ hơn 300.000 VND; ngược lại miễn phí vận chuyển.
6. `totalVnd = subtotalVnd - discountVnd + shippingFeeVnd`.
7. Đơn mới có `OrderStatus.PENDING_PAYMENT`, chưa phải `PAID`. SUT tạo ID từ `OrderIdSource` và thời điểm từ `Clock` đã tiêm.
8. Chỉ sau khi repository `save(...)` hoàn thành bình thường mới phát `OrderCreated` và trả kết quả cho bên gọi.

Bảng giá trị kỳ vọng:

| Trường hợp | Subtotal | Discount | Shipping | Total |
| --- | ---: | ---: | ---: | ---: |
| GOLD, 2 × 150.000 | 300.000 | 30.000 | 15.000 | **285.000** |
| REGULAR, 3 × 100.000 | 300.000 | 0 | 0 | **300.000** |
| GOLD, 1 × 199.999 | 199.999 | 0 | 15.000 | **214.999** |
| GOLD, 2 × 200.000 | 400.000 | 40.000 | 0 | **360.000** |

*Đơn vị: VND. Đây là quy tắc giả định cho bài học, không phải chính sách thanh toán/giao vận phổ quát.*

**Đặc biệt:** miễn phí giao hàng được xét theo **số tiền sau chiết khấu**, không theo subtotal. Test trường hợp GOLD 300.000 VND rất có ích: subtotal đạt 300.000 nhưng sau giảm chỉ còn 270.000, nên vẫn tính 15.000 phí giao hàng. Nếu SUT kiểm tra nhầm subtotal, test sẽ bắt được lỗi.

## 4. Tổ chức SUT và các collaborator

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["PlaceOrderService<br/>logic nghiệp vụ thật"]
    S --> I["InventoryPort mock<br/>trả tồn kho"]
    S --> ID["OrderIdSource mock<br/>trả ID cố định"]
    S --> C["Clock.fixed<br/>thời gian xác định"]
    S --> R["OrderStore mock<br/>save(StoredOrder)"]
    R -. "ArgumentCaptor trong verify" .-> A["Kiểm tra các trường<br/>trên StoredOrder đã gửi"]
    S --> E["OrderEventPublisher mock<br/>phát OrderCreated"]
```

Trong mô hình này:

- **SUT:** `PlaceOrderService` thật, bao gồm validation, tính chiết khấu, phí giao hàng, trạng thái và điều phối lưu/phát sự kiện.
- **Stub:** `InventoryPort` và `OrderIdSource` được mock rồi cấu hình phản hồi cụ thể bằng `when(...).thenReturn(...)`.
- **Mock dùng verify:** `OrderStore` và `OrderEventPublisher` ghi nhận tương tác; không lưu dữ liệu thật hoặc gửi message thật.
- **Đối tượng dữ liệu thật:** `PlaceOrderCommand`, `StoredOrder`, `OrderCreated` và `OrderReceipt` là record Java 17.
- **Nguồn thời gian thật nhưng xác định:** `Clock.fixed(...)`, không cần mock static `Instant.now()`.

Một mock Mockito có thể vừa giữ stub vừa ghi nhận lời gọi; **stub/mock/test spy** là các vai trò, không phải tên bắt buộc của một class thư viện. Ở đây ta dùng cùng thư viện Mockito cho các collaborator khác nhau nhưng kiểm tra đúng trách nhiệm của từng đối tượng.

## 5. Mã sản xuất Java 17

Để dễ trình bày, các định nghĩa dưới đây được đặt trong cùng code block; trong dự án thực tế có thể tách thành các file cùng package.

```java
import java.time.Clock;
import java.time.Instant;

enum CustomerTier {
    REGULAR, GOLD
}

enum OrderStatus {
    PENDING_PAYMENT
}

record PlaceOrderCommand(
        String sku,
        int quantity,
        long unitPriceVnd,
        CustomerTier tier) {}

record StoredOrder(
        String id,
        String sku,
        int quantity,
        long unitPriceVnd,
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd,
        CustomerTier tier,
        OrderStatus status,
        Instant createdAt) {}

record OrderCreated(String orderId, long totalVnd) {}

record OrderReceipt(String orderId, long totalVnd) {}

interface InventoryPort {
    boolean inStock(String sku, int quantity);
}

interface OrderIdSource {
    String nextId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderEventPublisher {
    void publish(OrderCreated event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PlaceOrderService {
    private static final long GOLD_MIN_SUBTOTAL_VND = 200_000L;
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;
    private static final long SHIPPING_FEE_VND = 15_000L;

    private final InventoryPort inventory;
    private final OrderIdSource ids;
    private final OrderStore store;
    private final OrderEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            InventoryPort inventory,
            OrderIdSource ids,
            OrderStore store,
            OrderEventPublisher events,
            Clock clock) {
        this.inventory = inventory;
        this.ids = ids;
        this.store = store;
        this.events = events;
        this.clock = clock;
    }

    OrderReceipt place(PlaceOrderCommand command) {
        if (command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0
                || command.tier() == null) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!inventory.inStock(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long subtotal = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        long discount =
                command.tier() == CustomerTier.GOLD
                && subtotal >= GOLD_MIN_SUBTOTAL_VND
                ? subtotal / 10L
                : 0L;

        long afterDiscount = Math.subtractExact(subtotal, discount);
        long shipping = afterDiscount >= FREE_SHIPPING_FROM_VND
                ? 0L
                : SHIPPING_FEE_VND;
        long total = Math.addExact(afterDiscount, shipping);

        StoredOrder order = new StoredOrder(
                ids.nextId(),
                command.sku(),
                command.quantity(),
                command.unitPriceVnd(),
                subtotal,
                discount,
                shipping,
                total,
                command.tier(),
                OrderStatus.PENDING_PAYMENT,
                Instant.now(clock));

        store.save(order);
        events.publish(new OrderCreated(order.id(), order.totalVnd()));

        return new OrderReceipt(order.id(), order.totalVnd());
    }
}
```

### Vì sao thiết kế này dễ test?

`PlaceOrderService` không tự `new JdbcTemplate(...)`, mở kết nối database hoặc gọi một repository static. Các phụ thuộc đều được **constructor injection**, nên mỗi test có thể tạo SUT thật với collaborator giả có kiểm soát. `StoredOrder` là record bất biến theo các thành phần trong ví dụ (chuỗi, số, enum và `Instant` đều bất biến), khiến giá trị được capture không bị thay đổi ngầm sau lời gọi.

`OrderStore.save(...)` ở đây **trả `void`**, là một port đơn giản của bài học. Nhiều repository thực tế (ví dụ Spring Data) dùng `save(entity)` **có giá trị trả về**; sự khác biệt đó được trình bày ở mục 10. Không sao chép chữ ký `void` này rồi giả định nó đúng với mọi repository.

**Lưu ý:** logic phát sự kiện sau `save` chỉ minh họa thứ tự lệnh trong một unit test. Trong hệ thống thật, `save` trả về bình thường chưa bảo đảm transaction đã commit; cần thiết kế transaction/outbox hoặc giải pháp đáng tin cậy phù hợp nếu yêu cầu không mất sự kiện.

## 6. Test JUnit 5 + Mockito: capture đối tượng đã đưa vào save

Giả sử dự án đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Đặt `PlaceOrderServiceTest.java` cùng package với mã ở trên:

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
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    private static final Instant FIXED_AT =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock InventoryPort inventory;
    @Mock OrderIdSource ids;
    @Mock OrderStore store;
    @Mock OrderEventPublisher events;
    @Captor ArgumentCaptor<StoredOrder> savedCaptor;

    private PlaceOrderService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_AT, ZoneOffset.UTC);
        sut = new PlaceOrderService(
                inventory, ids, store, events, clock);
    }

    @Test
    void capturesGoldOrderWithCorrectBusinessFields() {
        // Arrange: dữ liệu từ bên ngoài do test kiểm soát.
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-101");

        // Act: SUT thật thực hiện quy tắc chiết khấu/giao hàng.
        OrderReceipt result = sut.place(new PlaceOrderCommand(
                "SKU-BAG", 2, 150_000L, CustomerTier.GOLD));

        // Assert kết quả người gọi quan sát được.
        assertEquals(new OrderReceipt("ORD-101", 285_000L), result);

        // Verify đúng một lần save và bắt entity SUT tạo.
        verify(store).save(savedCaptor.capture());
        StoredOrder saved = savedCaptor.getValue();

        // Các trường nguồn và định danh.
        assertEquals("ORD-101", saved.id());
        assertEquals("SKU-BAG", saved.sku());
        assertEquals(2, saved.quantity());
        assertEquals(150_000L, saved.unitPriceVnd());
        assertEquals(CustomerTier.GOLD, saved.tier());

        // Các trường tính từ hợp đồng nghiệp vụ.
        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(30_000L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
        assertEquals(285_000L, saved.totalVnd());

        // Trạng thái/thời gian cần giữ đúng.
        assertEquals(OrderStatus.PENDING_PAYMENT, saved.status());
        assertEquals(FIXED_AT, saved.createdAt());

        // Tương tác sau lưu thuộc hợp đồng sự kiện.
        verify(events).publish(new OrderCreated("ORD-101", 285_000L));
    }

    @Test
    void storesRegularOrderWithoutDiscountOrShippingFee() {
        when(inventory.inStock("SKU-MUG", 3)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-102");

        OrderReceipt actual = sut.place(new PlaceOrderCommand(
                "SKU-MUG", 3, 100_000L, CustomerTier.REGULAR));

        assertEquals(new OrderReceipt("ORD-102", 300_000L), actual);

        // Record có equals theo giá trị: không bắt buộc dùng captor.
        verify(store).save(new StoredOrder(
                "ORD-102",
                "SKU-MUG",
                3,
                100_000L,
                300_000L,
                0L,
                0L,
                300_000L,
                CustomerTier.REGULAR,
                OrderStatus.PENDING_PAYMENT,
                FIXED_AT));
        verify(events).publish(new OrderCreated("ORD-102", 300_000L));
    }

    @Test
    void invalidRequestMustNotContactCollaborators() {
        PlaceOrderCommand invalid =
                new PlaceOrderCommand(" ", 0, -1L, null);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        // Validation phải dừng trước kiểm tra kho/tạo ID/lưu/phát.
        verifyNoInteractions(inventory, ids, store, events);
    }

    @Test
    void outOfStockOrderMustNotBeSaved() {
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

        verify(inventory).inStock("SKU-BAG", 2);
        verifyNoInteractions(ids, store, events);
    }

    @Test
    void failureDuringSaveMustBlockPublishing() {
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-103");

        doThrow(new IllegalStateException("Storage unavailable"))
                .when(store).save(any(StoredOrder.class));

        assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

        // Save đã được yêu cầu, nhưng chưa có sự kiện thành công.
        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(events);
    }

    @Test
    void getAllValuesObservesMultipleSavedOrders() {
        when(inventory.inStock("SKU-A", 1)).thenReturn(true);
        when(inventory.inStock("SKU-B", 1)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-A", "ORD-B");

        sut.place(new PlaceOrderCommand(
                "SKU-A", 1, 100_000L, CustomerTier.REGULAR));
        sut.place(new PlaceOrderCommand(
                "SKU-B", 1, 200_000L, CustomerTier.REGULAR));

        verify(store, times(2)).save(savedCaptor.capture());

        List<StoredOrder> saved = savedCaptor.getAllValues();
        assertEquals(2, saved.size());
        assertEquals("ORD-A", saved.get(0).id());
        assertEquals(115_000L, saved.get(0).totalVnd());
        assertEquals("ORD-B", saved.get(1).id());
        assertEquals(215_000L, saved.get(1).totalVnd());

        // getValue chỉ là giá trị capture gần nhất.
        assertEquals(saved.get(1), savedCaptor.getValue());
    }
}
```

### Cách đọc ca capture thành công

1. **Arrange:** cấu hình `inventory` trả còn hàng và `ids` trả mã xác định. `Clock.fixed` cố định thời gian; không cần gọi môi trường thật.
2. **Act:** `sut.place(...)` chạy quy tắc tính tổng, chiết khấu, phí giao hàng, tạo `StoredOrder` rồi gọi `store.save(order)`.
3. **Xác minh lời gọi:** `verify(store).save(savedCaptor.capture())` yêu cầu đúng một lời gọi `save` phù hợp và thu **đối số thực** mà SUT truyền.
4. **Đọc kết quả:** `StoredOrder saved = savedCaptor.getValue();` lấy đối tượng đã bắt.
5. **Assert trường nghiệp vụ:** kiểm tra **giá trị cụ thể** của subtotal, discount, shipping, total, tier, status, ID và timestamp.
6. **Assert tương tác tiếp theo:** publisher nhận đúng `OrderCreated`, chứ không chỉ “có một lần publish bất kỳ”.

Nếu `save` chưa xảy ra, phép `verify(...)` sẽ fail — **không nên gọi `getValue()` trước khi verification thành công**. Nếu `save` xảy ra hai lần trong ca được thiết kế cho một lần, `verify(store)` mặc định cũng fail. Khi hợp đồng cho phép hai lần lưu, hãy nói rõ bằng `times(2)` và đọc `getAllValues()`.

## 7. Viết assertion trường nghiệp vụ thế nào cho hữu ích?

Một đối tượng được lưu có thể có vài chục trường. Captor cho phép đọc tất cả, nhưng test nên bắt đầu từ **lý do tồn tại của đối tượng được lưu**:

| Nhóm trường | Ví dụ | Quy tắc nên bảo vệ |
| --- | --- | --- |
| Dữ liệu nguồn | `sku`, `quantity`, `unitPriceVnd`, `tier` | Không mất/sai dữ liệu input hoặc gắn nhầm người đặt. |
| Giá trị tính toán | `subtotalVnd`, `discountVnd`, `shippingFeeVnd`, `totalVnd` | Đúng chính sách tính giá; tổng khớp các thành phần. |
| Trạng thái | `PENDING_PAYMENT` | Không đánh dấu `PAID` trước khi có bằng chứng thanh toán. |
| Định danh | `id` | Dùng mã do nguồn ID cung cấp, không tự phát sinh mã khác. |
| Thời điểm | `createdAt` | Phản ánh nguồn thời gian được cấp, không phụ thuộc đồng hồ máy test. |
| Dữ liệu kỹ thuật | trace ID, version, internal audit flag | Chỉ assert nếu thuộc hợp đồng của ca test. |

**Đừng chỉ khẳng định công thức tự lặp lại.** Ví dụ:

```java
assertEquals(
        saved.subtotalVnd()
                - saved.discountVnd()
                + saved.shippingFeeVnd(),
        saved.totalVnd());
```

Đây là một bất biến có ích, nhưng **chưa đủ**. Nếu cả `discountVnd` và `totalVnd` đều được SUT tính sai theo cùng quy tắc, phép kiểm tra vẫn có thể pass. Hãy kết hợp **con số kỳ vọng độc lập**, như `assertEquals(30_000L, saved.discountVnd())` và `assertEquals(285_000L, saved.totalVnd())` cho trường hợp GOLD.

### Vì sao dùng kiểu long cho tiền?

Ví dụ lưu tiền bằng số nguyên VND, nên `long` thể hiện số tiền không có phần lẻ. Với hệ thống có nhiều đơn vị tiền, phần thập phân, quy tắc rounding hoặc thuế phức tạp, cần một mô hình `Money`/`BigDecimal` kèm currency và scale rõ ràng; tránh dùng `double` cho tiền.

`Math.multiplyExact` và `Math.addExact` giúp phát hiện tràn số thay vì âm thầm tạo giá trị sai. Nếu phép tính phát sinh `ArithmeticException` trước bước lưu, một test bổ sung có thể khẳng định `verifyNoInteractions(store, events)`; test đó cần chọn input không gây lỗi từ collaborator trước thời điểm phép tính.

## 8. Chọn captor, record equality hay argThat?

Không nên biến `ArgumentCaptor` thành nghi thức bắt buộc cho mọi lời gọi repository.

### Cách A — so sánh record trực tiếp

Nếu biết **toàn bộ** trường kỳ vọng, `StoredOrder` là record và so sánh theo giá trị:

```java
// Trích đoạn từ test thành công, FIXED_AT và các mock đã được thiết lập.
verify(store).save(new StoredOrder(
        "ORD-101", "SKU-BAG", 2, 150_000L,
        300_000L, 30_000L, 15_000L, 285_000L,
        CustomerTier.GOLD, OrderStatus.PENDING_PAYMENT, FIXED_AT));
```

Cách này gọn khi record ít trường và toàn bộ dữ liệu xác định. Với record nhiều trường, thông báo thất bại đôi khi khó xác định trường sai; các assertion từ captor giúp chỉ rõ lỗi ở `discountVnd` hay `status`.

### Cách B — argThat cho một điều kiện ngắn

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(store).save(argThat(order ->
        order != null
                && order.status() == OrderStatus.PENDING_PAYMENT
                && order.totalVnd() == 285_000L));
```

`argThat` phù hợp với một predicate nhỏ, đặc biệt khi chỉ cần khẳng định một thuộc tính thuộc hợp đồng. Nhưng predicate rộng có thể **bỏ lọt mã đơn hoặc chiết khấu sai**; khi có nhiều trường quan trọng, captor và assertion riêng thường dễ đọc hơn.

### Cách C — ArgumentCaptor để xem đối số thật

```java
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());
StoredOrder stored = captor.getValue();

assertEquals("ORD-101", stored.id());
assertEquals(30_000L, stored.discountVnd());
assertEquals(285_000L, stored.totalVnd());
```

Đây là trích đoạn **sau khi đã chạy SUT**. Trong test đầy đủ có thể dùng `@Captor` để extension tạo captor cho từng test:

```java
@Captor ArgumentCaptor<StoredOrder> savedCaptor;
```

**Kết luận chọn công cụ:** giá trị cụ thể nếu ngắn và biết hết; `argThat` nếu một điều kiện rõ; captor nếu cần đọc nhiều trường hoặc đối chiếu quan hệ. Việc chọn không dựa vào cú pháp nào “mạnh nhất”, mà dựa trên **thông tin nghiệp vụ test cần chứng minh**.

## 9. getValue và getAllValues khi repository được gọi nhiều lần

`getValue()` trả **đối số capture gần nhất**, nên không đủ để kết luận mọi lần lưu đều đúng. Khi SUT lưu nhiều đơn:

```java
// Sau khi SUT đã tạo hai đơn và gọi store.save(...) hai lần:
verify(store, times(2)).save(savedCaptor.capture());

List<StoredOrder> storedOrders = savedCaptor.getAllValues();
assertEquals(2, storedOrders.size());
assertEquals("ORD-A", storedOrders.get(0).id());
assertEquals("ORD-B", storedOrders.get(1).id());

// Chỉ lần capture cuối:
assertEquals(storedOrders.get(1), savedCaptor.getValue());
```

Những snippet này là **một phần của bài test có hai lời gọi SUT**, không phải một test độc lập. Nếu hợp đồng quy định các bản ghi được lưu **theo thứ tự**, việc so sánh danh sách có ý nghĩa. Nếu hai việc lưu có thể độc lập hoặc không yêu cầu thứ tự, hãy dùng assertion tập hợp hoặc tìm theo ID, không ràng buộc test vào thứ tự chỉ vì Mockito có ghi nhận.

Không dùng `times(2)` như một “thước đo độ chặt” nếu không có hợp đồng yêu cầu chính xác hai lần. Một refactor hợp lệ có thể thay số lần ghi khi tầng lưu trữ sử dụng batch hay outbox; test ở tầng này nên bảo vệ hành vi đúng với ranh giới mà nó chịu trách nhiệm.

### Lưu ý với cùng một đối tượng ở nhiều lần gọi

Nếu SUT gọi `save(entity)` hai lần với **cùng tham chiếu** rồi sửa entity giữa hai lần, cả hai giá trị trong `getAllValues()` có thể trỏ tới cùng đối tượng mutable với **trạng thái cuối**. Captor **không tạo snapshot** theo thời điểm gọi. Mục tiếp theo phân tích cụ thể.

## 10. Entity mutable, JPA và đối số được capture không phải snapshot

Record `StoredOrder` ở ví dụ chính có các component bất biến, nên dễ kiểm tra. Nhưng code JPA thường dùng entity mutable với setter, audit field, optimistic version và ID do database/provider tạo.

Giả sử có một DTO mutable:

```java
final class MutableOrder {
    String state;

    MutableOrder(String state) {
        this.state = state;
    }
}

interface MutableOrderStore {
    void save(MutableOrder order);
}
```

Một đoạn test độc lập minh họa bản chất capture:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

MutableOrderStore store = mock(MutableOrderStore.class);
MutableOrder order = new MutableOrder("CREATED");

store.save(order);
order.state = "CHANGED_AFTER_SAVE";

ArgumentCaptor<MutableOrder> captor =
        ArgumentCaptor.forClass(MutableOrder.class);
verify(store).save(captor.capture());

// Captor giữ tham chiếu đối tượng, không snapshot tại thời điểm save.
assertEquals("CHANGED_AFTER_SAVE", captor.getValue().state);
```

Vì vậy, nếu yêu cầu là kiểm tra **trạng thái chính xác tại khoảnh khắc gọi save**, và SUT vẫn tiếp tục sửa object sau lời gọi, có các lựa chọn:

- **Thiết kế bất biến:** truyền record/DTO immutable tới boundary lưu khi phù hợp; giúp test không mơ hồ.
- **Fake ghi snapshot:** dùng implementation test của `OrderStore` sao chép giá trị vào một bản ghi bất biến ngay lúc nhận `save(...)`.
- **Answer ghi snapshot:** dùng `doAnswer(invocation -> { ...; return null; })` trên mock và copy các trường cần thiết **ngay khi lời gọi xảy ra**, thay vì chỉ dựa vào captor đọc sau Act.
- **Integration test:** nếu mục tiêu là entity được JPA flush/commit như thế nào, kiểm tra với ORM/database thật.

Với hệ thống dùng Spring Data, thường có chữ ký `<S extends T> S save(S entity)`. Nếu SUT **dùng kết quả trả về** từ `save` (đặc biệt ID do hạ tầng cấp), mock phải được stub phù hợp; nếu không, lời gọi chưa stub có thể trả `null` hoặc giá trị mặc định khiến test thất bại ở chỗ khác.

Ví dụ **minh họa trên một interface trả về record**, không phải chữ ký đầy đủ của Spring Data:

```java
interface ReturningOrderStore {
    StoredOrder save(StoredOrder order);
}

// Trong test có ReturningOrderStore returningStore là mock:
when(returningStore.save(any(StoredOrder.class)))
        .thenAnswer(invocation -> invocation.getArgument(0));
```

Cách trên chỉ mô phỏng “repository trả lại đúng đối số đã nhận”. **Không nên dùng phản hồi tự trả lại input để mô phỏng ID/timestamp/field mà database thật sẽ tự cấp**; hãy viết stub theo hợp đồng cụ thể của repository hoặc kiểm tra bằng integration test. Nếu SUT chỉ quan tâm đối tượng **được truyền** vào save, `verify(...captor.capture())` là đủ, không cần `thenAnswer` để tự ghi nhận đối số.

### Capture không chứng minh persistence hay transaction

`verify(store).save(captor.capture())` nói rằng một lời gọi đã xảy ra với dữ liệu đã bắt. Nó **không bảo đảm**:

- SQL `INSERT`/`UPDATE` đã thực thi hay bao nhiêu dòng bị ảnh hưởng.
- Constraint/index của database được tôn trọng.
- Entity được ORM cascade, flush, refresh hoặc gán ID như dự kiến.
- Transaction đã commit và không rollback sau khi SUT trả kết quả.
- Sự kiện đã được gửi thành công qua broker hoặc consumer đã xử lý.

Khi mục tiêu chuyển từ **đối số SUT yêu cầu lưu** sang **trạng thái đã commit thực tế**, phải chuyển sang repository/integration test, test transaction hoặc contract test phù hợp.

## 11. Test nhánh lỗi: khi nào không được lưu?

Đôi khi **không lưu** là yêu cầu nghiệp vụ quan trọng hơn việc kiểm tra trường bên trong một lần lưu.

### Dữ liệu không hợp lệ

Nếu input sai, service dừng trước mọi collaborator:

```java
assertThrows(IllegalArgumentException.class,
        () -> sut.place(new PlaceOrderCommand(
                "", 0, 0L, null)));
verifyNoInteractions(inventory, ids, store, events);
```

Không nên stub inventory hoặc ID trong nhánh này: chúng **không được gọi**. Cấu hình stub dư với `MockitoExtension` ở chế độ strict stubbing có thể báo `UnnecessaryStubbingException`.

### Hết hàng

```java
when(inventory.inStock("SKU-BAG", 2)).thenReturn(false);

assertThrows(OutOfStockException.class,
        () -> sut.place(new PlaceOrderCommand(
                "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

verify(inventory).inStock("SKU-BAG", 2);
verifyNoInteractions(ids, store, events);
```

Test này xác nhận **không tạo ID, không lưu đơn, không phát sự kiện** sau khi biết đã hết hàng. Khi đó không có đối số `save` nào để capture; đừng cố gọi `captor.getValue()`.

### Save ném ngoại lệ

```java
doThrow(new IllegalStateException("Storage unavailable"))
        .when(store).save(any(StoredOrder.class));

// Sau khi đã stub inventory/ids và gọi SUT trong assertThrows:
verify(store).save(any(StoredOrder.class));
verifyNoInteractions(events);
```

Đây là trích đoạn của test `failureDuringSaveMustBlockPublishing` trong lớp đầy đủ. `OrderStore.save` là `void`, nên `doThrow(...).when(store).save(...)` là cú pháp phù hợp. Dữ liệu có thể đã **được yêu cầu lưu** nhưng publisher không được gọi nếu repository báo lỗi đồng bộ.

**Đừng kết luận quá mức:** trong một ứng dụng có transaction, lỗi có thể xảy ra lúc flush/commit sau khi `save` trả về. Test này không mô phỏng chính xác mọi rủi ro commit và phát sự kiện, nên chưa thay thế giải pháp transactional outbox hoặc integration test.

## 12. Verification vừa đủ để test không dễ vỡ

Một số phép kiểm tra **thực sự có ý nghĩa**:

- Đơn GOLD được lưu với **đúng** chiết khấu, phí giao và tổng tiền.
- Đơn mới có trạng thái **PENDING_PAYMENT**, không phải trạng thái đã thanh toán.
- Mã đơn, nguồn ID, thời điểm và dữ liệu đặt hàng được truyền tới repository chính xác.
- Hết hàng hoặc input sai thì **không được lưu**.
- Repository báo lỗi thì **không phát OrderCreated** trong luồng đồng bộ đang kiểm thử.

Nhưng các kiểm tra sau dễ trở thành gánh nặng:

- `verifyNoMoreInteractions(...)` trên mọi mock chỉ vì muốn kiểm tra “sạch”.
- Đếm số lần gọi từng helper tính phí, mapper, getter hoặc builder nội bộ.
- Kiểm tra implementation cụ thể của constructor entity nếu sản phẩm vẫn lưu đúng dữ liệu theo hợp đồng.
- Buộc thứ tự `inventory → ids → save` khi thứ tự ấy không mang ý nghĩa nghiệp vụ.
- Capture toàn bộ object rồi assert mọi trường audit kỹ thuật mà không cần thiết.

### Khi nào nên dùng InOrder?

Nếu nghiệp vụ yêu cầu **phải lưu thành công trước khi phát sự kiện**, có thể kiểm chứng thứ tự trên hai collaborator:

```java
import org.mockito.InOrder;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.inOrder;

// Sau khi một lượt đặt hàng thành công đã gọi save và publish:
InOrder order = inOrder(store, events);
order.verify(store).save(any(StoredOrder.class));
order.verify(events).publish(
        new OrderCreated("ORD-101", 285_000L));
```

`InOrder` chỉ có ý nghĩa khi thứ tự tương tác là yêu cầu. Nếu chỉ cần chứng minh “save thất bại thì không phát sự kiện”, test nhánh lỗi với `verifyNoInteractions(events)` thường biểu đạt mục đích trực tiếp hơn.

### Đừng verify kết quả nội bộ thay cho hậu quả quan sát được

Nếu test chỉ `verify(priceCalculator).compute(...)` mà không kiểm tra dữ liệu thực truyền vào `save`, SUT có thể gọi đúng calculator nhưng **ghi nhầm tổng tiền**. Mục tiêu của bài này là đưa phép kiểm thử trở về hậu quả quan sát được: **repository được yêu cầu lưu bản ghi nào**.

## 13. Khi nào dùng một fake thay cho mock + captor?

Với một số bài kiểm thử cần quan sát nhiều bản ghi hoặc hành vi stateful, một **fake in-memory** nhỏ có thể rõ hơn việc dùng nhiều captor và reset lịch sử mock.

Ví dụ:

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

Khi đó test có thể tiêm `InMemoryOrderStore` thật vào `PlaceOrderService`, chạy một số hành động, sau đó đọc `savedOrders()`. Với `StoredOrder` trong bài vốn là immutable value, cách này dễ dự đoán.

**Đổi lại:** fake không tái hiện tất cả hành vi DB thật: constraint, khóa, transaction, flush, generated ID hoặc isolation. Nó phù hợp khi cần quan sát logic nghiệp vụ qua boundary, không phải để chứng minh persistence engine.

Chọn theo mục tiêu:

| Mục tiêu | Phương án phù hợp |
| --- | --- |
| Một lời gọi `save` với nhiều trường cần kiểm tra | Mockito mock + `ArgumentCaptor`. |
| Một record kỳ vọng biết chính xác | Mockito mock + `verify(save(expected))`. |
| Một chuỗi lưu có trạng thái đơn giản | Fake in-memory minh bạch. |
| Cần chặn riêng một thao tác hoặc giả lập lỗi I/O | Mockito stubbing/`doThrow`. |
| Cần chứng minh dữ liệu thật sau commit | Database integration test. |

**Không nhầm mock, stub, fake, spy:** cùng một mock Mockito vừa có thể stub dữ liệu `inStock`, vừa ghi nhận `save`; fake là một implementation giản lược chạy thật; spy có thể gọi method thật của một object, nên **không nên spy repository thật có I/O** chỉ để bắt đối số lưu.

## 14. Các lỗi dễ gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Test chỉ `verify(store).save(any())` nhưng không thấy lỗi giá tiền | Chỉ xác nhận có gọi, không kiểm tra nội dung | Capture và assert subtotal, discount, shipping, total. |
| Gọi `getValue()` trước `verify(...capture())` | Captor chưa nhận dữ liệu | Chạy SUT, verify, rồi mới đọc. |
| `verify(store)` thất bại vì hai lần save | Mặc định verify yêu cầu một lời gọi khớp | Xác định số lần theo hợp đồng; dùng `times(n)`/`getAllValues()` khi phù hợp. |
| Test chỉ dùng `getValue()` sau nhiều save | Chỉ thấy đối số cuối | Dùng `getAllValues()` để kiểm tra tất cả. |
| Captor của entity mutable thấy dữ liệu khác lúc save | Captor giữ tham chiếu, không snapshot | Truyền immutable DTO hoặc copy tại thời điểm gọi. |
| Test kỳ vọng ID đã được DB gán nhưng mock chỉ trả `null` | Repository mock không chạy logic DB | Stub phản hồi có chủ đích hoặc integration test. |
| Test dùng `when(store.save(...))` với `save` kiểu `void` | Java `void` không phải biểu thức trả giá trị | Dùng `doThrow`/`doAnswer` nếu cần; chỉ verify thì không stub. |
| Test dùng timestamp hệ thống trực tiếp | Dữ liệu không xác định | Inject `Clock.fixed` trong test. |
| Test khẳng định mọi field audit không cần thiết | Quá ràng buộc implementation | Chỉ kiểm tra trường thuộc hợp đồng nghiệp vụ. |
| Test capture ở mức repository rồi kết luận DB đã commit | Nhầm interaction mock với persistence thật | Thêm integration/transaction test. |
| Test dùng `verifyNoInteractions(store)` sau `clearInvocations(store)` | Đã xóa lịch sử tương tác | Đừng clear trước assertion cấm save. |

### Một bẫy khác: test tự tính expected bằng công thức đang kiểm thử

```java
// Yếu nếu cả expected và SUT cùng sao chép một công thức sai:
long expectedDiscount = subtotal / 10;
assertEquals(expectedDiscount, saved.discountVnd());
```

Đừng suy ra expected từ cùng helper SUT rồi chỉ so hai kết quả. **Bảng dữ liệu nghiệp vụ độc lập** (ví dụ GOLD 300.000 → giảm 30.000 → phí giao 15.000 → tổng 285.000) giúp test phát hiện sai điều kiện biên hoặc thứ tự áp dụng quy tắc.

## 15. Checklist viết test cho đối tượng được lưu

Trước khi hoàn thành một unit test lưu dữ liệu, hãy hỏi:

1. **SUT là ai?** Có đang chạy `PlaceOrderService` thật hay vô tình mock chính service?
2. **Đối tượng lưu do ai tạo?** Test có quan sát được bản ghi thực SUT truyền tới repository không?
3. **Đã xác định kết quả nghiệp vụ độc lập chưa?** Có con số cụ thể cho subtotal, discount, shipping và total?
4. **Mock boundary đúng chỗ chưa?** Inventory/ID/repository/event là collaborator; `StoredOrder` nên là giá trị thật.
5. **Captor đặt trong verify chưa?** `verify(store).save(captor.capture())`, sau đó mới `getValue()`.
6. **Số lần lưu đúng hợp đồng chưa?** Một lần, nhiều lần hay không được lưu khi thất bại?
7. **Trường nào đáng assert?** Dữ liệu nguồn, tiền, trạng thái, ID, thời điểm; không cần mọi chi tiết audit.
8. **Có kiểm soát thời gian và ID không?** Dùng `Clock.fixed` và stub `OrderIdSource` để tránh flaky tests.
9. **Dữ liệu có mutable không?** Captor có đang vô tình nhìn trạng thái sau khi object được sửa?
10. **Test đã phân biệt lời gọi save và commit thật chưa?** Khi cần bảo đảm persistence, thêm integration test.
11. **Có quá nhiều verification nội bộ không?** Bỏ những assertion không bảo vệ hợp đồng.
12. **Có test nhánh thất bại không?** Input sai, hết hàng, lỗi lưu và việc không phát sự kiện khi chưa lưu thành công.

## 16. Bài tập tự kiểm tra

**Bài 1.** Sau khi SUT gọi `store.save(new StoredOrder(...))`, viết đoạn Mockito thu đối tượng đã truyền và kiểm tra trạng thái.

**Gợi ý:**

```java
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());
assertEquals(
        OrderStatus.PENDING_PAYMENT,
        captor.getValue().status());
```

**Bài 2.** Với khách GOLD mua 2 sản phẩm giá 150.000 VND/sản phẩm, phí giao hàng được quyết định **sau khi giảm giá**, các trường nào phải được lưu theo quy tắc bài học?

**Đáp án:** `subtotalVnd = 300_000L`, `discountVnd = 30_000L`, số tiền sau giảm `270_000L`, `shippingFeeVnd = 15_000L` và `totalVnd = 285_000L`. Trạng thái mới là `PENDING_PAYMENT`.

**Bài 3.** Vì sao `verify(store).save(any(StoredOrder.class))` chưa đủ để chứng minh phép tính chiết khấu đúng?

**Đáp án:** Nó chỉ xác nhận một đối tượng đúng kiểu đã được truyền. Dữ liệu bên trong có thể sai. Phải so sánh record kỳ vọng hoặc capture rồi assert trường cần thiết.

**Bài 4.** Một kịch bản gọi `save` ba lần. `captor.getValue()` và `captor.getAllValues()` khác nhau ra sao?

**Đáp án:** Sau khi verify/capture đúng ba lời gọi, `getValue()` lấy đối số cuối; `getAllValues()` cho danh sách cả ba đối số theo thứ tự được bắt.

**Bài 5.** SUT gọi `save(entity)` rồi sửa entity mutable. Captor đọc ở cuối test có bảo đảm trạng thái tại thời điểm save không?

**Đáp án:** Không. Captor giữ tham chiếu. Có thể dùng immutable DTO hoặc snapshot được tạo ngay khi repository/fake nhận lời gọi.

**Bài 6.** Input không hợp lệ bị SUT từ chối trước khi kiểm tra tồn kho. Nên assert gì ở mock?

**Đáp án:** `assertThrows(IllegalArgumentException.class, ...)` và `verifyNoInteractions(inventory, ids, store, events)`, không cần captor vì không được có đối số save.

**Bài 7.** Repository mock được verify đã gọi `save`. Có chứng minh bản ghi đã commit vào PostgreSQL không?

**Đáp án:** Không. Cần integration test kết nối DB phù hợp, kiểm tra trạng thái lưu thật và transaction/commit.

**Bài 8.** Nếu record đã có `equals` theo giá trị và tất cả các trường đều biết trước, dùng captor có bắt buộc không?

**Đáp án:** Không. `verify(store).save(new StoredOrder(...))` có thể gọn hơn. Dùng captor khi cần assert riêng từng trường/quan hệ.

**Bài 9.** Khi `save` ném exception, tại sao test nên kiểm tra `verifyNoInteractions(events)`?

**Đáp án:** Vì hợp đồng ví dụ yêu cầu chỉ phát sự kiện sau khi `save` hoàn thành bình thường. Đây là kiểm chứng tác dụng phụ bị chặn, không phải đếm helper không có ý nghĩa.

**Bài 10.** Test ghi đúng tổng tiền nhưng không kiểm tra `OrderStatus`. Lỗi gì có thể bị bỏ qua?

**Đáp án:** Đơn chưa thu tiền có thể được lưu nhầm ở trạng thái `PAID`. Giá trị tài chính đúng không bảo đảm trạng thái nghiệp vụ đúng.

## Ghi nhớ

**Để kiểm tra dữ liệu SUT yêu cầu lưu, đặt `ArgumentCaptor` ngay trên lời gọi repository:** `verify(store).save(captor.capture())`, sau đó dùng `getValue()` hoặc `getAllValues()` để assert **các trường nghiệp vụ quan trọng**. Kết hợp đối số đầu vào, con số kỳ vọng độc lập, trạng thái, ID và thời gian xác định; kiểm tra nhánh **không được lưu** khi lỗi. Captor quan sát **lời gọi mock**, không phải transaction/commit DB thật, và không tạo snapshot của object mutable. Hãy chọn record equality, `argThat`, captor, fake hoặc integration test theo đúng mục tiêu để có unit test Mockito rõ ràng, chính xác và ít dễ vỡ khi refactor.
