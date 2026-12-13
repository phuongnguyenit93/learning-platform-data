# Xây dựng bộ unit test cho dịch vụ đặt hàng từ trường hợp thành công

Một bài thực hành tổng hợp Mockito không nên bắt đầu bằng việc gọi `mock(...)` cho mọi thứ rồi viết hàng chục `verify(...)`. Ta cần chọn một **hành vi nghiệp vụ có thể quan sát**, xây dựng một test **thành công** đủ mạnh để bảo vệ hành vi đó, sau đó lần lượt bổ sung những nhánh thất bại mà người dùng và hệ thống thực sự quan tâm.

Trong bài này, chúng ta xây dựng bộ unit test cho **`OrderService` — dịch vụ đặt hàng Java**. Service kiểm tra đầu vào, tra sản phẩm, hỏi tồn kho, tính thành tiền, yêu cầu thanh toán, ghi đơn và phát xác nhận. Những cổng ra ngoài được cô lập bằng Mockito; **service là đối tượng thật** được JUnit gọi. Bắt đầu từ `CONFIRMED`, bộ test sẽ mở rộng sang sản phẩm không có, hết hàng, thanh toán từ chối, giá sai, tràn số, lỗi thanh toán, lỗi lưu và lỗi thông báo.

Đây là bài thuộc chương **Thực hành tổng hợp** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`: thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, gồm stubbing, argument matcher, `verify`, `ArgumentCaptor` và lựa chọn mock, stub, fake, spy cho đúng mục tiêu; quan trọng là **kiểm thử tương tác vừa đủ, không khóa vào chi tiết triển khai dễ thay đổi khi refactor**.

**Môi trường minh họa:** Java 17, JUnit Jupiter (JUnit 5), Mockito Core và `mockito-junit-jupiter`. Không cần khởi động Spring, database, HTTP server hoặc dịch vụ thanh toán thật cho bộ *unit test* của `OrderService`.

## 1. Mục tiêu đầu ra và cách thực hành theo từng bước

Sau bài học, bạn cần làm được:

1. Vẽ ranh giới SUT–dependency để **không mock chính service** đang kiểm thử.
2. Xác định tình huống **đặt hàng thành công** gồm cả **kết quả** lẫn **tác động quan trọng**.
3. Dựng SUT thật bằng constructor injection và cấu hình mock theo từng kịch bản.
4. Dùng `when(...).thenReturn(...)` cho phương thức trả dữ liệu, `thenThrow(...)`/`doThrow(...)` để mô phỏng lỗi, và `verify(...)`/`verifyNoInteractions(...)` cho tương tác có ý nghĩa.
5. Dùng `ArgumentCaptor` khi cần phân tích đối số được service tạo; biết khi nào `record.equals` là đủ.
6. Bổ sung nhánh thất bại mà **không sao chép fixture khổng lồ hoặc lạm dụng `lenient()`**.
7. Đọc thất bại của Mockito và sửa nguyên nhân gốc.
8. Phân biệt điều được bộ unit test chứng minh và phần cần integration/contract test riêng.

Lộ trình của bài:

~~~mermaid
flowchart TD
    A["Chọn hợp đồng thành công"] --> B["Thiết kế OrderService + ports"]
    B --> C["Test đầu tiên: CONFIRMED"]
    C --> D["Assert result + verify save/event"]
    D --> E["Tách fixture chung tối thiểu"]
    E --> F["Thêm validation / not found / out of stock"]
    F --> G["Thêm declined / exception / overflow"]
    G --> H["Captor, matcher, interaction order<br/>chỉ khi hợp đồng yêu cầu"]
    H --> I["Review coverage, mutation, CI<br/>và ranh giới integration"]
~~~

**Kết quả mong đợi** không phải “mọi mock đều được gọi một lần”. Nó là: mỗi yêu cầu hợp lệ đi tới đúng trạng thái, tổng tiền đúng, các hành động bị cấm không xảy ra, và khi thành công các tác động quan trọng được yêu cầu với **dữ liệu đúng**.

## 2. Phân tích yêu cầu đặt hàng trước khi viết test

Một yêu cầu đặt hàng chứa:

| Trường | Ví dụ | Quy tắc trong bài |
| --- | --- | --- |
| `orderId` | `ORD-17` | Không `null`, không rỗng/trắng. |
| `customerId` | `CUS-5` | Không `null`, không rỗng/trắng. |
| `sku` | `" sku-7 "` | Trim, chuyển thành chữ hoa bằng `Locale.ROOT`; SKU chuẩn hợp lệ. |
| `quantity` | `2` | Phải lớn hơn 0. |

Quy trình nghiệp vụ:

1. Validate request **trước khi gọi bất cứ cổng ngoài nào**.
2. Chuẩn hóa SKU và tìm thông tin sản phẩm trong `ProductCatalog`.
3. Không tìm thấy sản phẩm → `PRODUCT_NOT_FOUND`, không hỏi kho, không thu tiền, không lưu/gửi.
4. Tồn kho không đủ → `OUT_OF_STOCK`, không thu tiền, không lưu/gửi.
5. Giá sản phẩm không hợp lệ → báo lỗi trước thanh toán.
6. Tính tổng bằng `Math.multiplyExact` để không âm thầm tràn số `long`.
7. Thanh toán bị từ chối → `PAYMENT_DECLINED`, không lưu/gửi.
8. Thanh toán được chấp nhận → lưu đơn với tổng tiền đúng, phát sự kiện xác nhận rồi trả `CONFIRMED`.
9. Lỗi hạ tầng (thanh toán, lưu đơn hoặc phát sự kiện) **không được âm thầm biến thành thành công**.

### Ví dụ thành công được dùng xuyên suốt

Đầu vào:

~~~text
orderId     = ORD-17
customerId  = CUS-5
sku         = " sku-7 "
quantity    = 2
catalog     = Product("SKU-7", 1_250 minor units)
inventory   = true
payment     = approved
~~~

Kỳ vọng:

~~~text
SKU chuẩn hóa          = SKU-7
Tổng tiền               = 1_250 × 2 = 2_500 minor units
Kết quả                 = PlacementStatus.CONFIRMED
OrderStore.save(...)    = 1 yêu cầu lưu với dữ liệu chuẩn
OrderEvents.confirmed   = 1 sự kiện cho ORD-17 / CUS-5
~~~

`minor units` là đơn vị tiền nhỏ nhất do hệ thống quy ước. Dùng `long` để bài tập tập trung vào mocking và phép nhân chính xác; bài không giả định một đơn vị tiền cụ thể và không sử dụng `double` cho số tiền.

## 3. Chọn SUT thật và xác định test double ở từng ranh giới

Sơ đồ kiến trúc:

~~~mermaid
flowchart LR
    T["OrderServiceTest<br/>JUnit Jupiter"] --> S["OrderService<br/>SUT thật"]
    S --> C["ProductCatalog<br/>mock"]
    S --> I["InventoryGateway<br/>mock"]
    S --> P["PaymentGateway<br/>mock"]
    S --> O["OrderStore<br/>mock"]
    S --> E["OrderEvents<br/>mock"]
    C -.-> R1["Catalog DB / API"]
    I -.-> R2["Inventory API"]
    P -.-> R3["Payment provider"]
    O -.-> R4["Database"]
    E -.-> R5["Broker / email"]
~~~

Trách nhiệm của test double:

| Dependency | Vai trò trong unit test | Công cụ |
| --- | --- | --- |
| `ProductCatalog` | Cấp sản phẩm/giá hoặc `Optional.empty()`. | Mock được stub (vai trò **stub**). |
| `InventoryGateway` | Cấp kết quả có/không đủ hàng. | Mock được stub. |
| `PaymentGateway` | Cấp kết quả chấp nhận/từ chối, hoặc exception. | Mock được stub; `verify` khi amount/idempotency có ý nghĩa. |
| `OrderStore` | Nhận yêu cầu lưu đơn. | Mock để `verify` hoặc `ArgumentCaptor`. |
| `OrderEvents` | Nhận lệnh phát xác nhận. | Mock để verify lời gọi hoặc xác minh không có tương tác. |
| `OrderService` | Thực hiện validation, điều hướng nhánh, tính tổng, điều phối. | **Instance thật**, không `@Mock`. |

Mockito có thể tạo object mock cho một interface và cho phép ta cấu hình phản hồi. Theo thuật ngữ test double, **stub** là vai trò trả dữ liệu, còn **mock** thường nhấn mạnh khả năng kiểm tra interaction. Ta không cần dùng hai framework khác nhau cho hai vai trò ấy.

**Đừng nhầm:** `verify(events).confirmed(...)` chứng minh service **yêu cầu** phát sự kiện qua Java interface. Nó không chứng minh broker production đã nhận, lưu, commit hoặc giao sự kiện đến consumer. Phần đó thuộc test tích hợp hoặc hợp đồng khác.

## 4. Domain Java 17 — model dữ liệu và cổng phụ thuộc

Để thực hành tự chứa, có thể đặt các kiểu package-private dưới đây cùng file `OrderService.java` (cùng package với test), hoặc tách thành từng file theo cấu trúc dự án. `record` giúp so sánh dữ liệu theo giá trị mà không phải tự viết `equals/hashCode`.

~~~java
package example.orders;

import java.util.Optional;

record PlaceOrderCommand(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record Product(
    String sku,
    long unitPriceMinorUnits
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

enum PlacementStatus {
    CONFIRMED,
    PRODUCT_NOT_FOUND,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlacementResult(
    String orderId,
    PlacementStatus status,
    long totalMinorUnits
) {}

interface ProductCatalog {
    Optional<Product> find(String normalizedSku);
}

interface InventoryGateway {
    boolean hasAvailable(String sku, int quantity);
}

interface PaymentGateway {
    boolean charge(String orderId, long totalMinorUnits);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderEvents {
    void confirmed(String orderId, String customerId);
}

final class PaymentUnavailableException extends RuntimeException {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class EventDeliveryException extends RuntimeException {
    EventDeliveryException(String message) {
        super(message);
    }
}
~~~

**Quan sát:** `OrderStore.save(...)` và `OrderEvents.confirmed(...)` trả `void`, còn `PaymentGateway.charge(...)` trả `boolean`. Chúng cần cú pháp stubbing **khác nhau khi mô phỏng lỗi**: `when(...).thenThrow(...)` cho method có return value; `doThrow(...).when(mock).voidMethod(...)` cho method `void`.

Với Java 17, nhiều record hoặc interface package-private có thể cùng tồn tại trong một file source. Trong ứng dụng thật, nên tổ chức package và public API theo yêu cầu module; đây chỉ là tổ chức tối giản cho bài tập.

## 5. SUT production: `OrderService` có các nhánh rõ ràng

Implementation minh họa dùng constructor injection để tách I/O. Đặt cùng package `example.orders`. Nếu **ghép các khối mã ở mục 4 và 5 vào một file `OrderService.java`**, chỉ viết `package example.orders;` một lần và **gom các `import java.util.Locale;`, `import java.util.Objects;`, `import java.util.Optional;` lên trước mọi khai báo `record`/`interface`/`class`**. Nếu đặt `OrderService` trong file riêng, thêm khai báo `package example.orders;` ở đầu file ấy rồi đến các `import` như ví dụ. Không đặt `import` giữa những khai báo type Java.

~~~java
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;

public final class OrderService {
    private final ProductCatalog catalog;
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final OrderEvents events;

    public OrderService(
            ProductCatalog catalog,
            InventoryGateway inventory,
            PaymentGateway payments,
            OrderStore orders,
            OrderEvents events) {
        this.catalog = Objects.requireNonNull(catalog);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.events = Objects.requireNonNull(events);
    }

    public PlacementResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Dữ liệu đơn hàng không hợp lệ"
            );
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);
        if (!sku.matches("[A-Z0-9-]{2,24}")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }

        Optional<Product> found = catalog.find(sku);

        if (found.isEmpty()) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.PRODUCT_NOT_FOUND,
                0L
            );
        }

        if (!inventory.hasAvailable(sku, command.quantity())) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = found.get().unitPriceMinorUnits();
        if (unitPrice <= 0) {
            throw new IllegalStateException(
                "Đơn giá phải lớn hơn 0"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, command.quantity()
        );

        if (!payments.charge(command.orderId(), total)) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.PAYMENT_DECLINED,
                0L
            );
        }

        orders.save(new StoredOrder(
            command.orderId(),
            command.customerId(),
            sku,
            command.quantity(),
            total
        ));

        events.confirmed(
            command.orderId(), command.customerId()
        );

        return new PlacementResult(
            command.orderId(),
            PlacementStatus.CONFIRMED,
            total
        );
    }
}
~~~

`OrderService` giữ quy tắc nghiệp vụ, không biết URL, SQL, DTO HTTP, transaction manager hay định dạng message. Các phụ thuộc có thể được kiểm thử riêng bằng integration/contract test.

**Giới hạn có chủ ý của mẫu:** đây là luồng đồng bộ để thực hành Mockito, không có cơ chế reserve inventory, idempotency key, outbox hoặc transaction phối hợp payment–database–broker. Trong production, các vấn đề đó quan trọng; unit test của service mẫu **không giải quyết** và không nên hứa bảo đảm “exactly once” cho thanh toán. Mục 18 phân tích cách mở rộng sau khi bộ test nền tảng đã ổn định.

## 6. Bắt đầu đúng từ một kịch bản thành công

Ta viết test thành công **trước khi mở rộng sang lỗi**. Một test tốt nêu đủ ba thành phần:

- **Given:** sản phẩm tồn tại, kho đủ, thanh toán được chấp nhận.
- **When:** gọi `service.place(...)` trên **OrderService thật**.
- **Then:** nhận `CONFIRMED` và tổng tiền đúng; yêu cầu lưu đơn và phát xác nhận đúng dữ liệu.

Một lớp JUnit Jupiter hoàn chỉnh cho test đầu tiên:

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceHappyPathTest {
    @Mock ProductCatalog catalog;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void duHangThanhToanThanhCongThiLuuVaPhatXacNhan() {
        // GIVEN: mỗi stub phục vụ đúng nhánh thành công.
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.of(
                new Product("SKU-7", 1_250L)
            ));
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(true);
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        PlaceOrderCommand request = new PlaceOrderCommand(
            "ORD-17", "CUS-5", " sku-7 ", 2
        );

        // WHEN: chạy code production của OrderService.
        PlacementResult result = service.place(request);

        // THEN: kiểm tra trạng thái + phép tính nghiệp vụ.
        assertEquals(
            new PlacementResult(
                "ORD-17",
                PlacementStatus.CONFIRMED,
                2_500L
            ),
            result
        );

        // THEN: tác động cần xảy ra với dữ liệu đúng.
        verify(orders).save(new StoredOrder(
            "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
        ));
        verify(events).confirmed("ORD-17", "CUS-5");
    }
}
~~~

Test này không cần Spring context, HTTP client, database hay broker. `@Mock` tạo những cộng tác viên giả; `new OrderService(...)` tạo **SUT thật**. Khi `service.place(...)` chạy, mọi nhánh code trong mục 5 có thể được thực thi theo kết quả mock.

### Vì sao test này có khả năng phát hiện lỗi?

| Nếu SUT bị sửa sai | Bằng chứng có thể làm test đỏ |
| --- | --- |
| Không trim/uppercase SKU | Stub `find("SKU-7")` không khớp và nhánh thành công không được đáp ứng. |
| Dùng giá `1_250` thay vì nhân với quantity | Kết quả `2_500` hoặc dữ liệu lưu sai. |
| Thu tiền với tổng khác `2_500` | Stubbing cụ thể của `charge("ORD-17", 2_500L)` không khớp; kết quả khác hoặc strict stubbing phát hiện. |
| Quên gọi `orders.save(...)` | `verify(orders).save(...)` thất bại. |
| Gửi xác nhận sai khách hàng | `verify(events).confirmed("ORD-17", "CUS-5")` thất bại. |
| Bỏ gửi sự kiện | `verify(events)...` thất bại. |

Lưu ý: test chỉ chứng minh **lời gọi Java đến cổng**. Nó chưa chứng minh payment provider trả kết quả thật, DB commit hoặc broker nhận message. Một test tốt cũng biết **phạm vi mà nó không chứng minh**.

## 7. Đọc bài test thành công theo Arrange–Act–Assert

Một lỗi đọc test thường gặp là thấy nhiều lệnh Mockito rồi nghĩ rằng tất cả đều là kiểm chứng. Thực ra:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as OrderService thật
    participant C as ProductCatalog mock
    participant I as Inventory mock
    participant P as Payment mock
    participant O as OrderStore mock
    participant E as OrderEvents mock
    T->>T: Arrange: stub catalog/inventory/payment
    T->>S: place(request)
    S->>C: find(SKU-7)
    C-->>S: Product(1250)
    S->>I: hasAvailable(SKU-7, 2)
    I-->>S: true
    S->>P: charge(ORD-17, 2500)
    P-->>S: true
    S->>O: save(StoredOrder)
    S->>E: confirmed(ORD-17, CUS-5)
    S-->>T: PlacementResult(CONFIRMED, 2500)
    T->>T: Assert kết quả
    T->>O: verify(save(expected))
    T->>E: verify(confirmed(expected))
~~~

- **Arrange:** `when(...).thenReturn(...)` chỉ định phản hồi của các cổng.
- **Act:** `service.place(request)` là lời gọi cần chạy logic thật.
- **Assert:** `assertEquals(...)` kiểm tra output mà caller quan sát được.
- **Verify:** `verify(...)` kiểm tra tác động quan trọng mà service yêu cầu qua dependency.

Mockito `when(...)` **không có nghĩa SUT đã gọi method đó**. Đừng viết một test chỉ gọi `catalog.find("SKU-7")` rồi assert sản phẩm do chính test stub: cách ấy chỉ xác nhận mock đang làm đúng việc đã khai báo.

### Có nên verify cả catalog, inventory và payment?

Không nhất thiết. SUT phải tương tác với cổng để thu thập dữ liệu; nhưng nếu đã dùng stubbing cụ thể, assert output và verify tác động cuối, một test có thể đủ mạnh mà **không khóa mọi bước nội bộ**.

Với thanh toán, `charge` là tác động có chi phí và rủi ro. Nếu hợp đồng yêu cầu **đúng một lần** charge cho một request trong phạm vi thực thi đồng bộ, có thể thêm:

~~~java
// Thêm vào cuối test thành công nếu đây là bất biến cần bảo vệ:
verify(payments).charge("ORD-17", 2_500L);
~~~

`verify(...)` mặc định kỳ vọng một lời gọi khớp. Tuy nhiên, việc này vẫn chỉ quan sát **mock invocation**, chưa chứng minh idempotency khi request bị retry từ hệ thống ngoài.

## 8. Từ một test sang bộ test: lập ma trận trước khi viết thêm

Sau happy path, hãy liệt kê các nhánh theo **thứ tự xử lý**. Mỗi nhánh xác định stubbing cần có và tác động nào tuyệt đối không được xảy ra:

| Kịch bản | Stub cần thiết | Kết quả/exception | Không được làm |
| --- | --- | --- | --- |
| Quantity `0` | **Không stub** | `IllegalArgumentException` | Không gọi bất kỳ cổng nào. |
| SKU chỉ có khoảng trắng | **Không stub** | `IllegalArgumentException` | Không gọi bất kỳ cổng nào. |
| Catalog không tìm thấy SKU | Catalog trả `Optional.empty()` | `PRODUCT_NOT_FOUND` | Không hỏi kho, charge, save, event. |
| Kho thiếu | Catalog có sản phẩm; inventory `false` | `OUT_OF_STOCK` | Không charge, save, event. |
| Giá `0` hoặc âm | Catalog có giá sai; inventory `true` | `IllegalStateException` | Không charge, save, event. |
| Tổng tiền tràn số | Catalog có giá `Long.MAX_VALUE`; inventory `true` | `ArithmeticException` | Không charge, save, event. |
| Thanh toán từ chối | Catalog có giá; inventory `true`; payment `false` | `PAYMENT_DECLINED` | Không save, event. |
| Payment exception | Catalog, inventory hợp lệ; payment ném lỗi | Lỗi được lan ra | Không save, event. |
| Save exception | Các cổng trước thành công; save ném lỗi | Lỗi được lan ra | Không phát event. |
| Event exception | Các cổng trước thành công; event ném lỗi | Lỗi được lan ra | **Không được kết luận save chưa xảy ra.** |
| Thành công | Catalog, inventory, payment đều hợp lệ | `CONFIRMED`, tổng đúng | Save và event đúng dữ liệu. |

Bảng giúp ta tránh hai vấn đề: **thiếu nhánh có ý nghĩa** và **dàn trải stubbing không liên quan**. Không phải mọi test đều cần chuẩn bị sản phẩm, tồn kho và thanh toán.

### Ưu tiên theo rủi ro

Bắt đầu với thành công để thiết lập hợp đồng và SUT wiring. Tiếp theo thường nên viết validation, hết hàng, từ chối thanh toán vì chúng bảo vệ nguyên tắc **không tạo tác động ngoài khi chưa được phép**. Lỗi hạ tầng, tràn số và kiểm tra payload sâu hơn được bổ sung khi đã có nền tảng.

Nếu bài toán yêu cầu hoàn tiền, giữ hàng hay retry sau timeout, hãy bổ sung **đúng hợp đồng đó** ở giai đoạn tiếp theo, thay vì tự suy ra từ ví dụ đồng bộ đơn giản.

## 9. Thiết kế fixture: chia sẻ wiring, không chia sẻ mọi stubbing

Một anti-pattern dễ xuất hiện sau test thành công:

~~~java
@BeforeEach
void setUp() {
    service = new OrderService(
        catalog, inventory, payments, orders, events
    );

    // ANTI-PATTERN nếu đặt cho tất cả test:
    when(catalog.find("SKU-7"))
        .thenReturn(Optional.of(new Product("SKU-7", 1_250L)));
    when(inventory.hasAvailable("SKU-7", 2))
        .thenReturn(true);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(true);
}
~~~

Test input sai không gọi một dependency nào. Test không tìm thấy sản phẩm không dùng inventory/payment. Nếu setup luôn stub mọi thứ, Mockito `STRICT_STUBS` có thể báo `UnnecessaryStubbingException`.

Giải pháp:

- `@BeforeEach` chỉ tạo **SUT thật** từ các mock của lượt test.
- Factory `validOrder()` trả một request hợp lệ, **không tự gọi SUT**.
- Helper `givenProduct(price)` và `givenStockAvailable()` chỉ cấu hình đúng một điều kiện.
- Stubbing `payments.charge(...)` và kết quả từ chối có thể viết trực tiếp trong test vì đó là **dữ kiện quyết định**.

Helper nhỏ, có tên theo nghiệp vụ:

~~~java
private PlaceOrderCommand validOrder() {
    return new PlaceOrderCommand(
        "ORD-17", "CUS-5", " sku-7 ", 2
    );
}

private void givenProduct(long unitPrice) {
    when(catalog.find("SKU-7")).thenReturn(
        Optional.of(new Product("SKU-7", unitPrice))
    );
}

private void givenStockAvailable() {
    when(inventory.hasAvailable("SKU-7", 2))
        .thenReturn(true);
}
~~~

Các helper trên **không** stub payment, không gọi `service.place(...)` và không assert. Vì vậy test vẫn có thể tự mô tả các tình huống khác nhau.

## 10. Bộ test hoàn chỉnh — JUnit Jupiter và Mockito

Đây là lớp test mở rộng từ happy path. Bạn có thể giữ `OrderServiceHappyPathTest` làm bước đầu học tập, nhưng trong một dự án thực tế nên **gộp hoặc thay bằng bộ test đầy đủ dưới đây** để tránh trùng lặp test thành công không cần thiết.

Đặt tại `src/test/java/example/orders/OrderServiceTest.java`, cùng package với production:

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock ProductCatalog catalog;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
            catalog, inventory, payments, orders, events
        );
    }

    private PlaceOrderCommand validOrder() {
        return new PlaceOrderCommand(
            "ORD-17", "CUS-5", " sku-7 ", 2
        );
    }

    private StoredOrder expectedSavedOrder() {
        return new StoredOrder(
            "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
        );
    }

    private void givenProduct(long unitPrice) {
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.of(
                new Product("SKU-7", unitPrice)
            ));
    }

    private void givenStockAvailable() {
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(true);
    }

    @Test
    void thanhCongThiTraConfirmedVaGhiNhanTacDong() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.CONFIRMED, 2_500L
            ),
            actual
        );
        verify(orders).save(expectedSavedOrder());
        verify(events).confirmed("ORD-17", "CUS-5");
    }

    @Test
    void soLuongKhongHopLeThiDungTruocMoiCong() {
        PlaceOrderCommand invalid = new PlaceOrderCommand(
            "ORD-17", "CUS-5", "SKU-7", 0
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(invalid)
        );

        verifyNoInteractions(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void skuKhongHopLeThiDungTruocMoiCong() {
        PlaceOrderCommand invalid = new PlaceOrderCommand(
            "ORD-17", "CUS-5", "  ", 2
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(invalid)
        );

        verifyNoInteractions(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void khongCoSanPhamThiKhongHoiTonKhoHayThanhToan() {
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.empty());

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.PRODUCT_NOT_FOUND, 0L
            ),
            actual
        );
        verifyNoInteractions(inventory, payments, orders, events);
    }

    @Test
    void hetHangThiKhongThanhToanLuuHayPhatEvent() {
        givenProduct(1_250L);
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(false);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
            ),
            actual
        );
        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void giaKhongHopLeThiDungTruocThanhToan() {
        givenProduct(-1L);
        givenStockAvailable();

        assertThrows(
            IllegalStateException.class,
            () -> service.place(validOrder())
        );

        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void tranSoTienThiKhongThanhToan() {
        givenProduct(Long.MAX_VALUE);
        givenStockAvailable();

        assertThrows(
            ArithmeticException.class,
            () -> service.place(validOrder())
        );

        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void thanhToanTuChoiThiKhongLuuHayPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(false);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
            ),
            actual
        );
        verifyNoInteractions(orders, events);
    }

    @Test
    void congThanhToanNemLoiThiKhongLuuHayPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();

        when(payments.charge("ORD-17", 2_500L))
            .thenThrow(
                new PaymentUnavailableException("Gateway down")
            );

        PaymentUnavailableException thrown = assertThrows(
            PaymentUnavailableException.class,
            () -> service.place(validOrder())
        );

        assertEquals("Gateway down", thrown.getMessage());
        verifyNoInteractions(orders, events);
    }

    @Test
    void luuDonNemLoiThiKhongPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        doThrow(new StorageUnavailableException("DB down"))
            .when(orders)
            .save(expectedSavedOrder());

        StorageUnavailableException thrown = assertThrows(
            StorageUnavailableException.class,
            () -> service.place(validOrder())
        );

        assertEquals("DB down", thrown.getMessage());
        verifyNoInteractions(events);
    }

    @Test
    void phatEventNemLoiThiKhongTraThanhCong() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        doThrow(
            new EventDeliveryException("Broker down")
        ).when(events).confirmed("ORD-17", "CUS-5");

        EventDeliveryException thrown = assertThrows(
            EventDeliveryException.class,
            () -> service.place(validOrder())
        );

        assertEquals("Broker down", thrown.getMessage());

        // Save đã được gọi trước khi phát event thất bại.
        verify(orders).save(expectedSavedOrder());
    }
}
~~~

### Những điểm quan trọng trong bộ test

- Không có `@Mock OrderService`; mọi test chạy `service.place(...)` **thật**.
- Các method `given...` chỉ được gọi khi nhánh cần tới dependency đó.
- Test lỗi validation **không stub** gì, nhưng vẫn kiểm chứng các cổng không bị gọi.
- `verifyNoInteractions(...)` trên một tập dependency không đồng nghĩa SUT không chạy; nó chứng minh **các cổng ấy không bị chạm** trong kịch bản đang xét.
- `doThrow(...)` được dùng cho `OrderStore.save(...)` và `OrderEvents.confirmed(...)` vì cả hai là method `void`.
- Với `StoredOrder` là record, `verify(orders).save(expectedSavedOrder())` dùng so sánh theo giá trị. Không cần dùng `ArgumentCaptor` ở tất cả test.
- `Math.multiplyExact(Long.MAX_VALUE, 2)` ném `ArithmeticException`, giúp kiểm tra service không gửi tiền sai do tràn số.

**Giới hạn quan trọng:** Mockito chỉ xác nhận service **đã yêu cầu** lưu đơn/đã yêu cầu phát sự kiện. Trong test `phatEventNemLoiThiKhongTraThanhCong`, repository mock đã nhận lời gọi `save(...)`. Không thể suy ra database thật đã commit, đã rollback hay chưa có đơn. Không giả định có transaction xuyên qua payment–database–broker.

## 11. Vì sao `verifyNoInteractions` phải đặt đúng cổng và đúng thời điểm?

Giả sử test hết hàng:

~~~java
givenProduct(1_250L);
when(inventory.hasAvailable("SKU-7", 2))
    .thenReturn(false);

PlacementResult result = service.place(validOrder());

assertEquals(PlacementStatus.OUT_OF_STOCK, result.status());
verifyNoInteractions(payments, orders, events);
~~~

Ở đây **catalog và inventory được phép gọi**. Nếu viết:

~~~java
// Sai về hợp đồng nhánh hết hàng:
verifyNoInteractions(catalog, inventory);
~~~

thì test sẽ fail ngay cả khi SUT làm đúng, vì service phải tìm sản phẩm và kiểm tra tồn kho để biết đã hết hàng.

Bảng chọn phủ định:

| Nhánh | Những cổng **được phép** gọi | Cổng **bị cấm** gọi |
| --- | --- | --- |
| Input sai | Không cổng nào | Tất cả. |
| Product not found | Catalog | Inventory, payment, store, events. |
| Hết hàng | Catalog, inventory | Payment, store, events. |
| Giá sai/tràn số | Catalog, inventory | Payment, store, events. |
| Payment declined | Catalog, inventory, payment | Store, events. |
| Save failure | Catalog, inventory, payment, store | Events. |
| Event failure | Catalog, inventory, payment, store, events | Không thể nói “chưa save”. |

`verifyNoInteractions(mock)` kiểm tra **không có invocation nào** trên mock đó. Nếu dependency có method khác được phép chạy, hãy dùng verification phủ định **cho đúng method**:

~~~java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Chỉ phù hợp khi phương thức sendConfirmation không được phép,
// còn các method khác của cùng mock có thể hợp lệ:
verify(events, never()).confirmed("ORD-17", "CUS-5");
~~~

Trường hợp cần bảo đảm “không xác nhận **bất cứ** đơn nào”, `verifyNoInteractions(events)` thường mạnh hơn `never()` với duy nhất ID `ORD-17`. Không được phép gửi một ID sai vẫn là lỗi.

**Thời điểm:** mẫu trong bài là đồng bộ, nên kiểm tra sau khi `place(...)` kết thúc là hợp lý. Với worker async, negative verification ngay sau `submit(...)` chỉ chứng minh “chưa gọi *tại thời điểm ấy*”, không chứng minh tương tác bị cấm sẽ không xảy ra khi worker hoàn tất.

## 12. `ArgumentCaptor`: khi muốn xem dữ liệu mà SUT đã tạo

Trong bộ test ở mục 10, `StoredOrder` là record, vì vậy:

~~~java
verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
~~~

đã kiểm tra đủ payload bằng `equals`. Khi object không có `equals` phù hợp hoặc muốn kiểm tra một phần dữ liệu động, dùng `ArgumentCaptor` trên **mock của dependency**, sau khi SUT chạy.

Ví dụ phương án thay thế cho assertion lưu đơn ở test thành công:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau Arrange + Act ở test thành công:
ArgumentCaptor<StoredOrder> savedCaptor =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(orders).save(savedCaptor.capture());

StoredOrder saved = savedCaptor.getValue();

assertAll(
    () -> assertEquals("ORD-17", saved.orderId()),
    () -> assertEquals("CUS-5", saved.customerId()),
    () -> assertEquals("SKU-7", saved.sku()),
    () -> assertEquals(2, saved.quantity()),
    () -> assertEquals(2_500L, saved.totalMinorUnits())
);
~~~

Không dùng captor để **stub** kết quả trả về của catalog; đó là vai trò của `when(...).thenReturn(...)` hoặc `thenAnswer(...)`. Captor hợp lý ở bước **verification**, nơi SUT đã tự tạo đối số cần kiểm tra.

### Những trường hợp dễ làm captor mất giá trị

- Capture một request **do chính test truyền thẳng vào mock SUT**: test mới chỉ quan sát input của chính nó.
- Capture cùng payload nhiều lần chỉ để tăng số assertion khi `record.equals` đã đủ.
- Capture trước khi callback bất đồng bộ chạy.
- So sánh `getAllValues()` theo thứ tự cố định khi hai worker có thể phát event theo lịch chạy khác nhau và nghiệp vụ không yêu cầu ordering.

Test tốt ưu tiên **kết quả nghiệp vụ và payload quan trọng**, không dùng mọi công cụ Mockito chỉ vì module có giới thiệu chúng.

## 13. Argument matcher: giúp test linh hoạt nhưng đừng che lỗi

Với giá được biết rõ và thanh toán đúng amount là hợp đồng, stubbing cụ thể thường tốt nhất:

~~~java
when(payments.charge("ORD-17", 2_500L))
    .thenReturn(true);
~~~

Nếu một kịch bản không quan tâm chính xác mã order nhưng vẫn yêu cầu amount `2_500L`, có thể dùng Mockito matcher:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

when(payments.charge(anyString(), eq(2_500L)))
    .thenReturn(true);
~~~

Khi đã dùng matcher cho một tham số, phải dùng matcher tương thích cho **tất cả** tham số của cùng lời gọi. Đoạn sai:

~~~java
// KHÔNG NÊN: trộn matcher và literal trong cùng invocation:
// when(payments.charge(anyString(), 2_500L)).thenReturn(true);
~~~

Một cách viết đúng nếu cần matcher có kiểu:

~~~java
when(payments.charge(eq("ORD-17"), eq(2_500L)))
    .thenReturn(true);
~~~

Tuy nhiên, không có lý do dùng hai `eq(...)` thay hai literal ở một lời gọi đơn giản. Mỗi matcher phải thể hiện sự linh hoạt **được hợp đồng cho phép**.

### Matcher quá rộng có thể làm test xanh giả

~~~java
import static org.mockito.ArgumentMatchers.anyLong;

// Rủi ro nếu amount đúng là yêu cầu quan trọng:
when(payments.charge(anyString(), anyLong()))
    .thenReturn(true);
~~~

Khi `OrderService` vô tình tính sai tổng, payment stub vẫn trả `true`. Nếu test chỉ assert status `CONFIRMED` mà không assert số tiền hoặc verify payload, bug có thể bị bỏ lọt. Trong happy path, giữ đối số `2_500L` cụ thể thường làm test mạnh và dễ đọc hơn.

`anyString()`, `eq(...)`, `anyLong()` là API Mockito dùng trong **stubbing/verification**, không phải giá trị đầu vào thực để tạo `PlaceOrderCommand`.

## 14. Exception và method `void`: tạo đúng tình huống hỏng

Bộ test ở mục 10 minh họa hai nhóm exception:

### Phương thức có giá trị trả về: `thenThrow`

`PaymentGateway.charge(...)` trả `boolean`. Khi remote lỗi, mock có thể ném:

~~~java
when(payments.charge("ORD-17", 2_500L))
    .thenThrow(new PaymentUnavailableException("Gateway down"));
~~~

Khi SUT gọi `charge(...)` trong lúc thực thi, exception được ném. Trong service mẫu, không có `catch`, nên bài test phải `assertThrows(PaymentUnavailableException.class, ...)` và xác minh không lưu/gửi.

Nếu production contract yêu cầu **trả `RETRY_REQUIRED` thay vì lan exception**, phải thay code service và expected result tương ứng. Test không nên tự bịa một policy trái implementation đã định nghĩa.

### Phương thức `void`: `doThrow`

`OrderStore.save(...)` không trả giá trị. Không thể viết:

~~~java
// KHÔNG BIÊN DỊCH: method void không tạo biểu thức return value.
// when(orders.save(order)).thenThrow(error);
~~~

Thay bằng:

~~~java
doThrow(new StorageUnavailableException("DB down"))
    .when(orders)
    .save(expectedSavedOrder());
~~~

Cú pháp tương tự cho `events.confirmed(...)`. Khi method void của mock không cần làm gì, **không nhất thiết phải viết `doNothing()`**; default void behavior của mock thường đã không tạo side effect thật.

### Lỗi lưu và lỗi gửi không đồng nghĩa nhau

Nếu `orders.save(...)` ném exception, dòng `events.confirmed(...)` nằm sau đó không được chạy. Nhưng nếu `events.confirmed(...)` ném exception, lệnh `orders.save(...)` đã được gọi.

Một sơ đồ tình huống:

~~~mermaid
flowchart TD
    A["Payment approved"] --> B["OrderStore.save"]
    B -->|Exception| X["Fail: chưa gọi events"]
    B -->|Thành công ở mức lời gọi mock| C["OrderEvents.confirmed"]
    C -->|Exception| Y["Fail: save đã được gọi"]
    C -->|Hoàn tất| Z["CONFIRMED"]
~~~

**Đừng kết luận** “event failure nên transaction đã rollback” từ Mockito test. Transaction/outbox là một tính năng kiến trúc khác phải được triển khai và kiểm chứng riêng.

## 15. Khi nào cần `InOrder` và kiểm chứng số lần gọi?

`verify(orders).save(expected)` và `verify(events).confirmed(...)` chứng minh hai lời gọi đã xảy ra, nhưng không tự kiểm tra thứ tự. Nếu hợp đồng thật sự yêu cầu **phải yêu cầu lưu đơn trước khi phát sự kiện**, có thể thêm một test chuyên kiểm tra ordering:

~~~java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.mockito.InOrder;

// Sau Arrange + Act ở happy path:
InOrder sequence = inOrder(orders, events);

sequence.verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
sequence.verify(events).confirmed("ORD-17", "CUS-5");
~~~

Đây là **đoạn thêm vào test đã có stubbing và đã gọi SUT**, không phải method độc lập. Chỉ dùng `InOrder` khi thứ tự là một **cam kết có ý nghĩa**, ví dụ tránh phát xác nhận trước khi yêu cầu lưu. Không khóa thứ tự catalog–inventory–payment–logging nếu thay đổi thứ tự đó vẫn tuân thủ nghiệp vụ.

### Số lần gọi và idempotency

Mockito `verify(mock).method(args)` mặc định kiểm tra đúng **một invocation khớp**. Với mục tiêu cụ thể:

~~~java
import static org.mockito.Mockito.times;

verify(payments, times(1))
    .charge("ORD-17", 2_500L);
~~~

là cách viết tường minh hơn cho cùng kỳ vọng một lần. Nhưng nó chỉ chứng minh **trong một lần thực thi test SUT đã gọi mock một lần**. Nó không chứng minh payment provider xử lý đúng một lần khi client retry, mất kết nối hoặc job chạy lại. Để bảo vệ các trường hợp đó cần policy idempotency, khóa request, lưu trạng thái và test ở đúng ranh giới.

Không nên `verifyNoMoreInteractions(...)` trên mọi mock như một quy tắc mặc định. Khi refactor thêm một lời gọi đọc dữ liệu vô hại, test có thể đỏ dù kết quả và tác động nghiệp vụ không đổi.

## 16. Fake thay cho mock khi muốn assert trạng thái

Mockito rất tiện để verify lời gọi `save(...)`. Nhưng nếu nhiều kịch bản quan tâm đến **danh sách đơn đã lưu**, một fake in-memory có thể dễ đọc hơn.

~~~java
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
~~~

Dùng fake **mới cho từng bài test**:

~~~java
InMemoryOrderStore fakeOrders = new InMemoryOrderStore();
OrderService service = new OrderService(
    catalog, inventory, payments, fakeOrders, events
);

// Sau khi stub ba cổng còn lại và gọi service.place(validOrder()):
assertEquals(
    List.of(new StoredOrder(
        "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
    )),
    fakeOrders.savedOrders()
);
~~~

Ưu điểm: so sánh **trạng thái cuối của fake**, ít gắn với chi tiết từng invocation. Giới hạn: fake không thực hiện SQL, transaction, lock hoặc constraint database thật.

Một **spy** trên repository thật để tránh dựng mock thường không phải lựa chọn mặc định: spy có thể chạy I/O thật, và `when(spy.method())` có thể gọi implementation thật ngay khi stubbing. Nên dùng interface mock/fake cho unit test; dành adapter/database thật cho integration test.

## 17. Test input không hợp lệ bằng `@ParameterizedTest`

Khi chỉ khác **dữ liệu đầu vào** nhưng cùng một bất biến “input sai → exception và không gọi cổng”, ta có thể giảm lặp bằng JUnit parameterized test.

Ví dụ đặt thêm vào `OrderServiceTest` với `MockitoExtension`:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest(name = "quantity={0} phải bị từ chối")
@ValueSource(ints = {0, -1, -5})
void soLuongKhongHopLeKhongGoiCongNgoai(int quantity) {
    PlaceOrderCommand invalid = new PlaceOrderCommand(
        "ORD-17", "CUS-5", "SKU-7", quantity
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(
        catalog, inventory, payments, orders, events
    );
}
~~~

Đây là một test **có thể thay** bài test quantity `0` riêng ở bộ test đầy đủ, thay vì giữ cả hai chỉ để tăng số lượng test. Mỗi lượt parameterized test được JUnit chạy theo lifecycle phù hợp, và MockitoExtension tạo mock tương ứng.

Tuy nhiên, không nên gộp “hết hàng”, “giá âm”, “thanh toán từ chối” và “lưu lỗi” vào một parameterized test có bốn boolean rồi dùng `if/else` để quyết định stubbing/expectation. Đó là **bốn hợp đồng khác nhau** nên các test có tên riêng thường dễ hiểu và dễ chẩn đoán hơn.

### Dùng `@MethodSource` khi nhiều trường invalid

Ví dụ `orderId` rỗng, `customerId` rỗng và SKU trắng có thể có cùng kỳ vọng. `@MethodSource` cho phép đặt tên từng case:

~~~java
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

// Đặt các method sau trong OrderServiceTest:
static Stream<Arguments> invalidCommands() {
    return Stream.of(
        arguments(
            "orderId rỗng",
            new PlaceOrderCommand(" ", "CUS-5", "SKU-7", 2)
        ),
        arguments(
            "customerId rỗng",
            new PlaceOrderCommand("ORD-17", " ", "SKU-7", 2)
        ),
        arguments(
            "SKU trắng",
            new PlaceOrderCommand("ORD-17", "CUS-5", " ", 2)
        )
    );
}

@ParameterizedTest(name = "{index}: {0}")
@MethodSource("invalidCommands")
void inputSaiKhongDungDependency(
        String scenario, PlaceOrderCommand command) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(command),
        scenario
    );
    verifyNoInteractions(
        catalog, inventory, payments, orders, events
    );
}
~~~

Test chỉ nên được trích xuất như trên khi các case có cùng hành vi mong đợi. Mỗi case vẫn có tên dễ đọc trong report.

## 18. Chất lượng bộ test: đủ mạnh nhưng không giòn khi refactor

Sau khi có các test xanh, hãy xem chúng có bắt được những thay đổi sai **có ý nghĩa nghiệp vụ** không.

| Mutation giả định trong SUT | Bài test sẽ phát hiện |
| --- | --- |
| Bỏ validation quantity | Test quantity không hợp lệ / không gọi cổng. |
| Không chuẩn hóa SKU | Happy path stub `"SKU-7"` và assertion kết quả. |
| Khi sản phẩm không có vẫn hỏi kho | Test `PRODUCT_NOT_FOUND` + negative verification. |
| Hết hàng vẫn charge | Test `OUT_OF_STOCK` + `verifyNoInteractions(payments)`. |
| Nhân tiền thành cộng | Happy path assert tổng `2_500`. |
| Dùng phép nhân `long` thường gây overflow | Test `Long.MAX_VALUE` + `Math.multiplyExact` exception. |
| Thanh toán bị từ chối vẫn save | Test `PAYMENT_DECLINED` + negative verification. |
| Quên save | Happy path `verify(orders).save(...)`. |
| Gửi xác nhận sai customerId | Happy path `verify(events).confirmed(...)`. |
| Save lỗi nhưng vẫn phát event | Test save failure + `verifyNoInteractions(events)`. |
| Nuốt exception broker rồi trả `CONFIRMED` | Test event failure + `assertThrows`. |

Đây là cách suy nghĩ của **mutation testing**, không phải yêu cầu sửa code production trong bài này. Nếu áp dụng công cụ mutation thật, hãy chạy trong workflow chuyên môn riêng và xem **kết quả kỳ vọng** có phản ánh contract hay không.

### Ba dấu hiệu oververification

1. Test khăng khăng rằng catalog phải được gọi **trước** inventory trong mọi trường hợp dù nghiệp vụ chỉ yêu cầu không thanh toán khi thiếu hàng.
2. Test verify từng method private/helper, logger, metrics hoặc số lần query đọc dữ liệu không ảnh hưởng kết quả.
3. Test dùng `verifyNoMoreInteractions(...)` trên mọi dependency rồi đỏ khi thêm một lời gọi hợp lệ không làm đổi trạng thái nghiệp vụ.

Mục tiêu là **phát hiện bug thật mà không chặn refactor hợp lệ**. Cho nên hãy cân bằng assertion kết quả với verification tác động quan trọng; không chụp ảnh từng bước implementation để so khớp.

### Strict stubbing là công cụ hữu ích

Với `MockitoExtension`, strict stubbing thường giúp phát hiện stub thừa hoặc mismatch argument. Khi test “không tìm thấy sản phẩm”, chỉ stub catalog; khi input sai, không stub gì. Một fixture `@BeforeEach` chứa toàn bộ happy-path stubbing sẽ làm các nhánh lỗi phát sinh `UnnecessaryStubbingException`.

Đừng bật `lenient()` trên mọi stub để che lỗi. Di chuyển stubbing về đúng test hoặc helper cụ thể; chỉ dùng leniency có phạm vi khi thật sự có lý do đã hiểu rõ.

## 19. Đặt bộ test trong dự án và chạy đúng engine

Một cấu trúc tối thiểu có thể là:

~~~text
src/
  main/
    java/
      example/
        orders/
          OrderService.java
  test/
    java/
      example/
        orders/
          OrderServiceTest.java
~~~

`OrderService.java` có thể chứa các model, interface package-private và `public final class OrderService` trong ví dụ, hoặc tách file theo chuẩn dự án.

Các dependency thường cần:

| Mục đích | Thư viện |
| --- | --- |
| API `@Test`, `@BeforeEach`, `assertEquals`, `assertThrows` | JUnit Jupiter API. |
| Engine chạy test trên JUnit Platform | JUnit Jupiter Engine. |
| `mock(...)`, `when(...)`, `verify(...)`, `ArgumentCaptor` | Mockito Core. |
| `@ExtendWith(MockitoExtension.class)` và `@Mock` theo lifecycle Jupiter | Mockito JUnit Jupiter. |
| `@ParameterizedTest`, `@ValueSource`, `@MethodSource` | JUnit Jupiter Params. |

Ví dụ cấu hình Gradle dạng **minh họa**, dùng version catalog/BOM/versions tương thích mà dự án đang quản lý; không copy số phiên bản tùy ý:

~~~groovy
dependencies {
    testImplementation(platform("org.junit:junit-bom:<version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-core:<version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<version>")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Chuỗi `<version>` là **placeholder** cần thay bằng phiên bản phù hợp, không phải build script sẵn chạy. Với môi trường Maven, cần tương đương trong dependency test scope và cấu hình Surefire/JUnit Platform phù hợp.

**Cần kiểm tra test discovery:** một kết quả `BUILD SUCCESSFUL` không có nghĩa mọi test đã chạy nếu runner không discover đúng annotation hoặc test filter loại hết test. Xem test report về số test đã chạy, failed, skipped.

Đối với Mockito mock maker hiện đại, phiên bản Java/Byte Buddy/agent cần phù hợp với JDK của dự án. Nếu gặp lỗi instrumentation, hãy chẩn đoán cấu hình test runtime riêng; **không** thay toàn bộ thiết kế test thành PowerMock hay thêm `--add-opens` không rõ lý do chỉ để tạo mock interface.

## 20. Chẩn đoán lỗi thường gặp khi xây bộ test từ happy path

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `Wanted but not invoked` với `orders.save(...)` | SUT dừng sớm, payment chưa approved, hoặc dùng mock khác. | Kiểm tra Arrange, kết quả thực, constructor injection. |
| `UnnecessaryStubbingException` | Stub trong setup dùng chung không được nhánh hiện tại sử dụng. | Xóa/chuyển stub vào đúng test. |
| `PotentialStubbingProblem` | Method được gọi với argument khác stub. | Kiểm tra SKU normalization, amount, quantity; tránh matcher quá rộng. |
| Kết quả là `OUT_OF_STOCK` dù test muốn thành công | `inventory.hasAvailable(...)` chưa stub/không khớp nên mock trả `false` mặc định. | Stub đúng SKU và quantity; assert kết quả. |
| `NullPointerException` ở `catalog.find(...).isEmpty()` | Stub/fake/adapter bị cấu hình trả `null`, vi phạm hợp đồng trả `Optional`; với default answer thông thường, Mockito có thể trả `Optional.empty()` cho một lời gọi không stub. | Kiểm tra mock, argument và hợp đồng không trả null; đừng mặc định mismatch luôn gây NPE. |
| `NullPointerException` vì field `@Mock` null | Quên `MockitoExtension` hoặc tạo SUT trước khi mock được khởi tạo. | Bổ sung `@ExtendWith(...)` và dựng SUT trong `@BeforeEach`. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal hoặc dùng matcher ngoài stubbing/verification. | Dùng `eq(...)` cho đối số còn lại. |
| `WrongTypeOfReturnValue` | Stubbing sai return type, overload hoặc spy gọi method khác. | Kiểm tra chữ ký method và mock đang stub. |
| `verifyNoInteractions` fail ở catalog/inventory test hết hàng | Test cấm chính các lời gọi cần thiết để biết hết hàng. | Chỉ cấm payment/store/events. |
| Unit test save failure pass nhưng production DB vẫn commit | Mock chỉ mô phỏng exception, không kiểm thử transaction thật. | Bổ sung integration test database. |
| Test xanh nhưng sự kiện không đến broker thật | Mock events không gửi message. | Test publisher adapter, serializer, contract và broker. |
| Test fail khi chạy song song | Shared mutable fake/fixture, static state hoặc worker chưa dừng. | Tạo fixture mỗi test và đồng bộ/cleanup thích hợp. |
| Test xanh nếu mock `OrderService` | Test không chạy logic SUT, tự kiểm tra stub. | Tạo service thật và chỉ mock dependency. |
| Tất cả test bị skipped/no tests found | Thiếu Jupiter engine hoặc sai test runner/filter. | Kiểm tra cấu hình JUnit Platform, reports. |

**Quy trình chẩn đoán nhanh:** tìm *điều kiện Given* thực tế, kiểm tra **mock instance được inject**, xác định nhánh SUT đã đi vào, rồi mới xem xét matcher, strictness hoặc extension lifecycle. Không chữa mọi lỗi bằng `lenient()`, `reset(...)` hoặc tăng `timeout`.

## 21. Bài tập mở rộng có gợi ý đáp án

### Bài tập A — tự viết happy path trước khi nhìn mẫu

Từ `OrderService` trong bài, hãy viết **một test duy nhất** với `@Mock` cho năm cổng và SUT thật.

- Catalog trả `Product("SKU-9", 2_000L)`.
- Số lượng `3`; inventory báo đủ.
- Payment chấp nhận tổng `6_000L`.
- Kết quả `CONFIRMED` với tổng `6_000L`.
- `OrderStore.save(...)` nhận SKU chuẩn `SKU-9`, số lượng `3`, tổng `6_000L`.
- `OrderEvents.confirmed(...)` nhận đúng orderId/customerId.

**Gợi ý:** thay đổi dữ liệu trong test, không copy bừa helper cố định `"SKU-7"` nếu nó làm test SKU-9 không khớp. Một helper nhận `sku` và `quantity` có thể cần thiết, hoặc giữ stubbing tường minh trong test này.

### Bài tập B — viết test thất bại dựa trên ma trận

Viết các test sau mà **không đặt happy-path stubs trong `@BeforeEach`**:

1. Sản phẩm không tồn tại → `PRODUCT_NOT_FOUND`; inventory, payment, store và event không được gọi.
2. Kho thiếu → `OUT_OF_STOCK`; payment, store và event không được gọi.
3. Giá bằng `0` → `IllegalStateException`; payment, store và event không được gọi.
4. Thanh toán từ chối → `PAYMENT_DECLINED`; không lưu/gửi.
5. `OrderStore.save(...)` ném `StorageUnavailableException` → exception lan ra, không phát event.

**Gợi ý:** test 5 dùng `doThrow(...).when(orders).save(...)` vì method lưu trả `void`. Test 1 dùng `Optional.empty()` cho catalog và **không cần** stub inventory/payment.

### Bài tập C — bắt một bug thật với test thành công

Giả sử một đồng nghiệp sửa:

~~~java
long total = unitPrice + command.quantity();
~~~

thay vì:

~~~java
long total = Math.multiplyExact(
    unitPrice, command.quantity()
);
~~~

Test nào phải fail và vì sao? Hãy chỉ ra ít nhất hai đường phát hiện: output tổng tiền và lời gọi payment/save với amount không khớp. Giải thích vì sao một stub `charge(anyString(), anyLong())` + chỉ assert status có thể làm test yếu hơn.

### Bài tập D — kiểm tra không có tương tác đúng phạm vi

Với nhánh product not found, một bạn viết:

~~~java
verifyNoInteractions(
    catalog, inventory, payments, orders, events
);
~~~

Hãy tìm lỗi trong verification. **Đáp án:** catalog phải được gọi để service biết sản phẩm không tồn tại. Verification đúng là chỉ cấm các cổng **sau** catalog, hoặc kiểm tra riêng catalog với expected SKU khi đó là hợp đồng.

### Bài tập E — nên dùng captor hay record equals?

Trong test thành công, một bạn dùng `ArgumentCaptor<StoredOrder>` rồi assert từng field. Bạn khác dùng:

~~~java
verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
~~~

Cách nào dễ đọc hơn khi `StoredOrder` là record bất biến? Khi nào captor trở nên cần thiết — ví dụ payload có timestamp do hệ thống tạo, không có `equals` phù hợp hoặc chỉ vài trường là hợp đồng?

**Gợi ý:** đừng coi captor là bắt buộc; chọn công cụ có assertion vừa đủ.

### Bài tập F — đặt giới hạn cho unit test

Khi payment provider trả `true`, database save thành công, nhưng broker mất kết nối, service hiện tại ném `EventDeliveryException`. Bộ unit test có thể kiểm tra gì? Nó **không** thể chứng minh điều gì về transaction, khả năng phát event lại, hoặc việc charge tiền đã được hoàn tác?

**Gợi ý:** xem xét transactional outbox, saga/compensation và idempotency như **yêu cầu kiến trúc mới**. Cần có test bổ sung ở tầng transaction và message delivery, không chỉ tăng `verify(times(...))`.

## 22. Nâng cấp thực tế: từ unit test sang integration/contract test ở đúng nơi

Khi bộ test service đã bảo vệ các nhánh nghiệp vụ, hãy bổ sung đúng ranh giới còn thiếu bằng chứng:

| Rủi ro | Test cần thêm | Vì sao Mockito unit test chưa đủ |
| --- | --- | --- |
| HTTP catalog endpoint thay URI hoặc JSON | Integration test của catalog HTTP adapter với test server. | `ProductCatalog` trong service test chỉ là mock. |
| Inventory API trả trạng thái/đơn vị khác | Adapter integration hoặc consumer/provider contract verification. | Stub chỉ mô phỏng giả định của consumer. |
| Payment API đổi amount field hoặc lỗi 409/429 | Contract test có provider verification và adapter test. | `when(payment.charge(...))` không gửi HTTP thật. |
| `OrderStore` thực thi transaction sai | Integration test với database thử nghiệm phù hợp. | `verify(orders).save(...)` chỉ ghi nhận invocation. |
| Publish event JSON sai schema | Serializer/broker integration và message contract test. | `verify(events).confirmed(...)` không serialize message. |
| Event fail sau khi DB đã ghi | Outbox/transaction integration test nếu hệ thống thiết kế outbox. | Unit test không tự đảm bảo atomicity. |
| Retry payment gây charge trùng | Policy unit test + provider/integration test idempotency. | Một lần chạy đơn lẻ không chứng minh retry semantics. |

Một điểm thiết kế đáng cân nhắc khi phát triển tiếp ứng dụng: thay việc **thu tiền → lưu đơn → phát event** đồng bộ bằng một quy trình có trạng thái idempotency và outbox, hoặc thiết kế bù trừ nếu thanh toán/DB là các hệ thống độc lập. Nhưng đó là **bước mở rộng có hợp đồng riêng**, không nên lồng một hệ thống phân tán hoàn chỉnh vào bài học đầu tiên về Mockito.

## 23. Checklist nghiệm thu bộ unit test đặt hàng

- **Đúng SUT:** `OrderService` có chạy implementation thật, không `@Mock` chính nó?
- **Ranh giới rõ:** Catalog, inventory, payment, store và events có được cô lập qua interface?
- **Happy path:** Có một test thành công dễ đọc với Given–When–Then?
- **Output:** Có assert `CONFIRMED`, orderId và tổng tiền chính xác?
- **Chuẩn hóa:** SKU có được trim/uppercase đúng, và test có khả năng bắt lỗi?
- **Thanh toán:** Amount được cung cấp/kiểm chứng có đúng quy tắc, tránh matcher quá rộng?
- **Lưu đơn:** Có kiểm tra `StoredOrder` đúng thông tin?
- **Sự kiện:** Có xác nhận service yêu cầu phát đúng orderId/customerId?
- **Validation:** Input sai được kiểm tra trước mọi cổng ngoài?
- **Early exit:** Product not found, out of stock và declined có cấm đúng các tác động sau đó?
- **Exception:** Phương thức có return dùng `thenThrow`; phương thức `void` dùng `doThrow`?
- **Lỗi hạ tầng:** Test không tuyên bố rollback/atomicity chỉ từ Mockito?
- **Tràn số:** Tổng tiền không bị overflow âm thầm?
- **Fixture:** `@BeforeEach` chỉ tạo SUT, stubbing cục bộ theo test?
- **Strictness:** Stub thừa/mismatch được xử lý nguyên nhân thay vì bật lenient toàn cục?
- **Captor:** Chỉ dùng khi cần inspect đối số khó so sánh?
- **Verification:** Chỉ bảo vệ hành vi thuộc hợp đồng, không verify mọi lời gọi nội bộ?
- **Dữ liệu:** Dùng giá trị phân biệt để sai phép tính làm test đỏ?
- **Độc lập:** Mock/fake/SUT không chia sẻ state giữa các test?
- **Không phụ thuộc giờ chạy:** Nếu chuyển sang async, đợi completion signal thay vì `Thread.sleep`?
- **Test engine:** Các bài test được JUnit Platform discover và thực thi, không chỉ build xanh?
- **Bảo trì:** Refactor nội bộ không đổi hành vi không làm suite đỏ vô cớ?
- **Phạm vi:** Có kế hoạch integration/contract test cho giao thức HTTP, transaction và broker thật?

**Tài liệu tham khảo:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/ArgumentCaptor.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html) và [Java 17 `Math.multiplyExact`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html#multiplyExact(long,int)). Khi áp dụng vào dự án, kiểm tra API và phiên bản dependency thực tế; ví dụ trong bài chỉ minh họa thiết kế và cú pháp.

**Ghi nhớ:** Xây dựng bộ unit test đặt hàng từ **một kịch bản thành công có ý nghĩa**: tạo `OrderService` thật, stub đúng các cổng đầu vào, assert kết quả `CONFIRMED` và tổng tiền, verify yêu cầu lưu đơn/phát xác nhận. Sau đó thêm từng nhánh thất bại với **đúng số stub cần thiết**, kiểm tra những tương tác phải xảy ra hoặc bị cấm. Mockito giúp cô lập dependency và quan sát hành vi ở ranh giới Java; nó không thay thế kiểm thử HTTP, transaction, idempotency hay message delivery thật. Một bộ test tốt vừa **bắt được lỗi nghiệp vụ**, vừa **rõ ràng và ít vỡ khi refactor**.

