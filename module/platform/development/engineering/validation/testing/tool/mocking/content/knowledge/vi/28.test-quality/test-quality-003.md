# Tránh mock chính đối tượng đang kiểm thử

Một unit test có thể sử dụng Mockito đúng cú pháp, chạy xanh rất nhanh nhưng **không kiểm tra được dòng logic nào của lớp mà ta định kiểm thử**. Sai lầm thường gặp là tạo mock cho chính service đang cần kiểm tra, dùng `when(service.method()).thenReturn(...)` rồi assert rằng `service.method()` trả đúng giá trị đã stub. Lúc này Mockito chỉ làm đúng điều ta yêu cầu; **implementation của service không hề chạy**.

Quy tắc nền tảng là: **giữ đối tượng đang kiểm thử (*system under test*, SUT) là implementation thật; tạo test double cho những phụ thuộc nằm ở ranh giới cần cô lập**. Mock có thể là lựa chọn đúng với HTTP client, repository, message publisher hoặc một service khác *nằm bên dưới* SUT. Không có quy tắc “mọi service đều cấm mock”: một service là **SUT trong bài test nghiệp vụ**, nhưng cũng có thể chỉ là **dependency được mock trong bài test controller**.

Bài thuộc chương **Chất lượng bài kiểm thử** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`: thực hành sử dụng test double và Mockito trong Java, từ stubbing và matcher đến verify và ArgumentCaptor; phân biệt mock, stub, fake, spy và viết test bảo vệ hợp đồng nhưng ít vỡ khi refactor. Các ví dụ dùng **Java 17, JUnit Jupiter (JUnit 5) và Mockito**.

## 1. Xác định SUT trước khi tạo bất kỳ mock nào

Trước khi viết `@Mock`, hãy trả lời:

1. **Hành vi nào cần chứng minh?** Ví dụ: “Không đủ hàng thì không thu tiền”, hay “HTTP controller ánh xạ trạng thái hết hàng thành mã 409”.
2. **Đoạn code production nào phải chạy thật để chứng minh điều đó?** Đó là SUT.
3. **Thành phần nào chỉ cung cấp dữ liệu hoặc gây I/O khó kiểm soát?** Chúng có thể là mock/stub/fake.
4. **Kết quả nào quan sát từ bên ngoài?** Return value, exception, dữ liệu ghi hoặc tương tác mang ý nghĩa nghiệp vụ.

~~~mermaid
flowchart TD
    Q["Câu hỏi kiểm thử"] --> S["Chọn đối tượng chứa logic<br/>cần kiểm chứng = SUT"]
    S --> R["Chạy implementation SUT thật"]
    R --> D["Cô lập các cổng phụ thuộc<br/>bằng mock/stub/fake"]
    D --> A["Gọi API public của SUT"]
    A --> V["Assert output / exception"]
    V --> I["Verify side effect cần thiết"]
~~~

Nếu test chỉ gọi một mock của chính SUT, sơ đồ bị bỏ qua bước quan trọng nhất: **chạy implementation thật**.

Ví dụ ứng dụng đặt hàng có các lớp:

~~~mermaid
flowchart LR
    H["HTTP Controller"] --> S["CheckoutService<br/>nghiệp vụ"]
    S --> I["StockGateway"]
    S --> P["PriceCatalog"]
    S --> C["PaymentGateway"]
    S --> O["OrderStore"]
    S --> N["NotificationPort"]
    I -.-> X["Inventory API"]
    P -.-> Y["Price API"]
    C -.-> Z["Payment provider"]
    O -.-> B["Database"]
    N -.-> M["Email / broker"]
~~~

Trong bài test **`CheckoutService`**, SUT là `CheckoutService`; năm cổng được mock. Trong bài test **HTTP controller**, SUT là controller; `CheckoutService` có thể được mock vì chỉ là cộng tác viên. Ranh giới được chọn theo **câu hỏi của test**, không theo tên class.

## 2. Anti-pattern: mock SUT rồi khẳng định nó trả đúng giá trị đã stub

Một ví dụ tưởng hợp lý nhưng thực chất không kiểm thử service:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class BadCheckoutTest {
    @Test
    void mockChinhServiceKhongKiemTraDuocLogic() {
        CheckoutService service = mock(CheckoutService.class);

        PlaceOrder command =
            new PlaceOrder("ORD-17", "C-5", "SKU-7", 2);

        PlacementResult expected = new PlacementResult(
            "ORD-17", PlacementStatus.CONFIRMED, 2_500L
        );

        when(service.place(command)).thenReturn(expected);

        PlacementResult actual = service.place(command);

        assertEquals(expected, actual);
        verify(service).place(command);
    }
}
~~~

Trong đoạn này, `CheckoutService` là lớp đang định kiểm thử, nhưng biến `service` lại được tạo bởi `Mockito.mock(...)`. `when(...).thenReturn(expected)` quy định câu trả lời của mock. `assertEquals(...)` xác nhận đúng câu trả lời vừa đặt. `verify(service).place(command)` xác nhận test đã gọi mock một lần.

**Không có bước nào gọi phần thân `CheckoutService.place(...)` thật.** Một lỗi nghiêm trọng trong implementation, thậm chí xóa hẳn lệnh lưu đơn trong method production, có thể không làm bài test này đỏ.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as CheckoutService mock
    participant R as CheckoutService production
    T->>M: when(place(command)).thenReturn(expected)
    T->>M: place(command)
    M-->>T: expected do test tự đặt
    T->>T: assertEquals(expected, actual)
    Note over R: Không được gọi
~~~

Đây là **tautological test**: kết quả phụ thuộc chủ yếu vào chính dàn dựng của test, không phụ thuộc hành vi cần bảo vệ.

**Dấu hiệu nhận biết:** tên bài test nói “service tính đúng/ra quyết định đúng” nhưng phần Arrange có `@Mock CheckoutService service` hoặc `mock(CheckoutService.class)`, còn phần Act gọi trực tiếp biến mock đó.

## 3. Phân biệt mock SUT với mock một dependency của SUT

Cùng một câu `when(...).thenReturn(...)` có thể **đúng hoặc sai** tùy đối tượng nhận nó:

| Đoạn code | Test đang kiểm tra điều gì? | Đánh giá |
| --- | --- | --- |
| `CheckoutService sut = mock(CheckoutService.class)` rồi `sut.place(...)` | Chỉ thử phản hồi đã khai báo của mock. | Sai nếu mục tiêu là logic `CheckoutService`. |
| `StockGateway stock = mock(StockGateway.class)`, rồi `new CheckoutService(stock, ...)` | Chạy logic thật với tồn kho giả. | Đúng cho unit test nghiệp vụ. |
| `PaymentGateway payment = mock(...)`, SUT thật xử lý `false` | Nhánh thanh toán bị từ chối. | Đúng. |
| `OrderStore store = mock(...)`, `verify(store).save(...)` sau khi SUT chạy | Tác động ghi đơn theo hợp đồng. | Đúng nếu ghi đơn là điều cần kiểm chứng. |
| `CheckoutService service = mock(...)`, controller thật gọi service | Mapping của **controller** trước một kết quả service. | Đúng nếu controller là SUT. |
| `HttpRateClient adapter = mock(...)` trong test định kiểm tra URI HTTP của adapter | Adapter thật không chạy; không gửi HTTP. | Sai cho mục tiêu HTTP integration. |

Một bài test tốt thường có **một chủ thể rõ** và những cộng tác viên có vai trò được chỉ ra. Không cần tất cả object đều là thật, cũng không cần tất cả dependency đều được mock. Ta chỉ cần thực thi **phần code liên quan đến câu hỏi**.

## 4. Chuẩn bị domain Java 17: một service đặt hàng thật

Ta định nghĩa model và các cổng ngoài. `record` giúp dữ liệu bất biến và hỗ trợ so sánh theo giá trị.

~~~java
record PlaceOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record SavedOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum PlacementStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlacementResult(
    String orderId,
    PlacementStatus status,
    long totalCents
) {}

interface StockGateway {
    boolean inStock(String sku, int quantity);
}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface PaymentGateway {
    boolean charge(String orderId, long totalCents);
}

interface OrderStore {
    void save(SavedOrder order);
}

interface NotificationPort {
    void sendConfirmation(String orderId, String customerId);
}
~~~

**Hợp đồng nghiệp vụ minh họa:**

- Input thiếu mã đơn, khách hàng, SKU hoặc `quantity <= 0`: từ chối trước khi gọi các cổng.
- SKU được trim và chuẩn hóa chữ hoa trước khi hỏi kho/giá.
- Hết hàng: trả `OUT_OF_STOCK`, không tra giá, thu tiền, lưu hoặc gửi thông báo.
- Còn hàng nhưng giá âm: ném exception, không thu tiền/lưu/gửi.
- Thanh toán bị từ chối: trả `PAYMENT_DECLINED`, không lưu/gửi.
- Thành công: tính `unitPrice * quantity`, thu tiền đúng số tiền, lưu đơn, gửi xác nhận rồi trả `CONFIRMED`.

Tác động thu tiền, lưu đơn và gửi thông báo là các **lời gọi tới cộng tác viên** trong ví dụ. Mock cho phép kiểm tra việc service yêu cầu tác động; nó không chứng minh provider thanh toán hoặc database thật đã commit.

## 5. Implementation SUT thật phải được chạy trong test

~~~java
import java.util.Locale;
import java.util.Objects;

class CheckoutService {
    private final StockGateway stock;
    private final PriceCatalog prices;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final NotificationPort notifications;

    CheckoutService(
            StockGateway stock,
            PriceCatalog prices,
            PaymentGateway payments,
            OrderStore orders,
            NotificationPort notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    PlacementResult place(PlaceOrder command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Yêu cầu đặt hàng không hợp lệ"
            );
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        if (!stock.inStock(sku, command.quantity())) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = prices.unitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Đơn giá không hợp lệ"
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

        orders.save(new SavedOrder(
            command.orderId(),
            command.customerId(),
            sku,
            command.quantity(),
            total
        ));

        notifications.sendConfirmation(
            command.orderId(),
            command.customerId()
        );

        return new PlacementResult(
            command.orderId(),
            PlacementStatus.CONFIRMED,
            total
        );
    }
}
~~~

Đây là **đoạn code production cần kiểm tra** trong những test về `CheckoutService`. Nếu test tạo `mock(CheckoutService.class)`, toàn bộ các nhánh trong method `place` — validation, tồn kho, tính giá, thanh toán, lưu và gửi — đều bị bỏ qua.

Tách năm phụ thuộc qua constructor không làm service yếu đi; nó khiến **logic nghiệp vụ và I/O có ranh giới rõ**. Test tự tạo SUT thật bằng đúng những mock được cấu hình, không cần HTTP server, database, Spring context hoặc Java agent đặc biệt chỉ để kiểm tra luồng quyết định.

## 6. Cách đúng: `@Mock` cho cổng, `new` cho SUT

JUnit Jupiter với `MockitoExtension` cung cấp mock cho các dependency. Trong `@BeforeEach` chỉ tạo SUT, không stub mọi nhánh dùng chung.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock NotificationPort notifications;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            stock, prices, payments, orders, notifications
        );
    }

    private PlaceOrder command() {
        return new PlaceOrder(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    // Các @Test tiếp theo thuộc cùng class.
}
~~~

**Điều quan trọng nhất:** biến `service` là instance do `new CheckoutService(...)` tạo, **không** có `@Mock`. Mockito chỉ sở hữu các cổng cộng tác viên. Khi gọi `service.place(...)`, logic ở mục 5 thực sự chạy.

Lợi ích khác: mỗi test có SUT mới; test không vô tình giữ mutable state từ test khác. Nếu trong service còn state, có thể xem lifecycle và cách reset fixture riêng, thay vì dùng `Mockito.reset(...)` trên mọi mock.

## 7. Test thành công: assert kết quả và verify tác động quan trọng

~~~java
@Test
void duHangThanhToanDuocThiLuuDonVaGuiXacNhan() {
    // Arrange: cung cấp dữ liệu từ các cổng ngoài.
    when(stock.inStock("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(true);

    // Act: gọi implementation thật của CheckoutService.
    PlacementResult actual = service.place(command());

    // Assert: kết quả nghiệp vụ thật.
    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.CONFIRMED, 2_500L
        ),
        actual
    );

    // Verify: hai tác động quan trọng, với payload đúng.
    verify(orders).save(new SavedOrder(
        "ORD-17", "C-5", "SKU-7", 2, 2_500L
    ));
    verify(notifications)
        .sendConfirmation("ORD-17", "C-5");
}
~~~

Bài test này có giá trị hơn kiểu mock SUT vì nó bắt được **nhiều loại lỗi production**:

- Nếu service tính `unitPrice + quantity` thay vì nhân, assertion về `2_500L` không còn đúng.
- Nếu service quên trim/chuẩn hóa SKU, stub cho `"SKU-7"` có thể không khớp và làm kịch bản thất bại.
- Nếu service quên `orders.save(...)`, verification ghi đơn thất bại.
- Nếu service gửi xác nhận sai orderId/customerId, verification thất bại.
- Nếu service trả `CONFIRMED` trước khi thanh toán được chấp nhận, test có thể lộ bug qua kết quả hoặc tác động.

**Không cần verify mọi lời gọi** chỉ vì Mockito ghi nhận được chúng. Test đã điều khiển kho, giá, thanh toán qua stub và assert kết quả cuối; chỉ verify những tác động có ý nghĩa nghiệp vụ là **lưu** và **gửi**. Nếu việc gọi đúng `charge(orderId, total)` là một hợp đồng riêng quan trọng, có thể bổ sung `verify(payments).charge("ORD-17", 2_500L)`, nhưng tránh biến test thành bản chép từng dòng implementation.

### Sự khác biệt so với anti-pattern

~~~mermaid
flowchart LR
    subgraph BAD["Test vô nghĩa với nghiệp vụ"]
        BT["Test"] --> BM["CheckoutService mock"]
        BM --> BR["Trả expected do test đặt"]
    end
    subgraph GOOD["Unit test có giá trị"]
        GT["Test"] --> GS["CheckoutService thật"]
        GS --> GP["Stock / Price / Payment mocks"]
        GS --> GW["OrderStore / Notification mocks"]
        GS --> GR["Kết quả từ logic thật"]
    end
~~~

Trong nhánh đúng, một phép sửa implementation có thể đổi kết quả và làm test đỏ. Trong nhánh sai, kết quả do mock quyết định nên logic thật bị bỏ qua.

## 8. Test thất bại: kiểm chứng điều **không được xảy ra**

Chất lượng test không chỉ nằm ở nhánh thành công. Các **nhánh dừng sớm** bảo vệ quy tắc không gây side effect khi điều kiện thất bại.

### Input không hợp lệ: không gọi bất kỳ cổng nào

~~~java
@Test
void soLuongKhongHopLeThiKhongChamCongNgoai() {
    PlaceOrder invalid = new PlaceOrder(
        "ORD-17", "C-5", "SKU-7", 0
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(
        stock, prices, payments, orders, notifications
    );
}
~~~

Bài test chạy logic validation thật, không cần một dòng stubbing nào. Nếu validation bị xóa và service cố gọi kho, verification phủ định bắt được một tương tác không được phép.

### Hết hàng: không tra giá, không thanh toán, không lưu/gửi

~~~java
@Test
void hetHangThiKhongTinhGiaKhongThanhToanKhongLuu() {
    when(stock.inStock("SKU-7", 2)).thenReturn(false);

    PlacementResult actual = service.place(command());

    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
        ),
        actual
    );

    verifyNoInteractions(
        prices, payments, orders, notifications
    );
}
~~~

Ở nhánh này **không** được viết `verifyNoInteractions(stock)` vì SUT phải hỏi tồn kho. Và **không** stub price/payment trong setup: service không được gọi đến chúng, nên stubbing ấy không có giá trị và có thể bị `UnnecessaryStubbingException` dưới strict stubbing.

### Thanh toán bị từ chối: không lưu hoặc gửi

~~~java
@Test
void thanhToanTuChoiThiKhongLuuKhongGuiXacNhan() {
    when(stock.inStock("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(false);

    PlacementResult actual = service.place(command());

    assertEquals(
        new PlacementResult(
            "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

Lưu ý `verifyNoInteractions(...)` ở đây kiểm tra **lời gọi trên mock**, không chứng minh transaction database thật đã rollback hay provider email thật không nhận request qua đường đi khác. Muốn biết trạng thái vật lý, cần integration/contract test thích hợp.

## 9. `@InjectMocks` không phải `@Mock` — nhưng cần hiểu cơ chế

Mockito cung cấp `@InjectMocks`, thường dùng để thử tạo hoặc inject các field `@Mock`/`@Spy` vào đối tượng đích.

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceInjectMocksTest {
    @Mock StockGateway stock;
    @Mock PriceCatalog prices;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock NotificationPort notifications;

    @InjectMocks CheckoutService service;

    // @Test: stub các dependency, gọi service.place(...),
    // assert output và verify các side effect nghiệp vụ.
}
~~~

Khi Mockito tạo `CheckoutService` với constructor phù hợp và inject được các dependency, `service` là **SUT thật**, không phải mock của `CheckoutService`. `@InjectMocks` vì vậy **không vi phạm quy tắc tránh mock SUT**.

Tuy vậy, có các giới hạn cần nhớ:

- `@InjectMocks` không phải dependency injection container đầy đủ như Spring. Nó sử dụng các chiến lược constructor/setter/field injection của Mockito theo phiên bản.
- Mockito không tự báo mọi cấu hình injection thiếu theo cách Spring container thường báo lỗi. Một dependency có thể bị thiếu hoặc SUT không được tạo như mong đợi.
- Khi có nhiều instance cùng kiểu hoặc constructor phức tạp, cách chọn dependency cần được kiểm tra rõ.
- Không đặt `@Mock` và `@InjectMocks` trên cùng field SUT chỉ vì muốn “chắc chắn mock được”.
- Với lớp nhỏ và constructor rõ ràng, `new CheckoutService(stock, ...)` thường **dễ đọc và dễ chẩn đoán** hơn.

**Mẹo phân biệt:** `@Mock CheckoutService service` nghĩa là đối tượng `service` bị thay bằng test double. `@InjectMocks CheckoutService service` nghĩa là Mockito **cố gắng khởi tạo/inject** một implementation thật; test vẫn phải gọi và kiểm tra logic thật.

## 10. Trường hợp service được phép là mock: test **controller**

Một quy tắc tuyệt đối như “không bao giờ mock service” là sai. Hãy đổi **chủ thể** của test: giờ ta chỉ muốn kiểm tra controller biến kết quả nghiệp vụ thành mã HTTP theo một chính sách cụ thể.

Ví dụ Java thuần mô phỏng phần mapping controller:

~~~java
record HttpResult(int statusCode, String orderId) {}

final class OrderController {
    private final CheckoutService checkout;

    OrderController(CheckoutService checkout) {
        this.checkout = java.util.Objects.requireNonNull(checkout);
    }

    HttpResult postOrder(PlaceOrder command) {
        PlacementResult result = checkout.place(command);

        int status = switch (result.status()) {
            case CONFIRMED -> 201;
            case OUT_OF_STOCK -> 409;
            case PAYMENT_DECLINED -> 422;
        };

        return new HttpResult(status, result.orderId());
    }
}
~~~

`OrderController` là SUT cho test tiếp theo, nên **chính controller phải là instance thật**. `CheckoutService` chỉ là cộng tác viên được phép mock.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class OrderControllerTest {
    @Test
    void hetHangDuocAnhXaThanhHttp409() {
        CheckoutService checkout = mock(CheckoutService.class);
        OrderController controller = new OrderController(checkout);

        PlaceOrder command = new PlaceOrder(
            "ORD-17", "C-5", "SKU-7", 2
        );
        when(checkout.place(command)).thenReturn(
            new PlacementResult(
                "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
            )
        );

        HttpResult response = controller.postOrder(command);

        assertEquals(new HttpResult(409, "ORD-17"), response);
        verify(checkout).place(command);
    }
}
~~~

Bài này **có giá trị** cho quy tắc mapping của `OrderController`. Nhưng nó **không** xác nhận `CheckoutService` thật trả `OUT_OF_STOCK` khi tồn kho thiếu: điều đó thuộc bộ test nghiệp vụ ở các mục 7–8.

~~~mermaid
flowchart LR
    subgraph CT["Controller unit test"]
        TC["JUnit"] --> C["OrderController thật"]
        C --> MS["CheckoutService mock"]
    end
    subgraph ST["Service unit test"]
        TS["JUnit"] --> S["CheckoutService thật"]
        S --> MP["Mock các cổng ngoài"]
    end
~~~

**Kết luận theo phạm vi:** Đối tượng nào có implementation đang cần chứng minh thì đối tượng ấy là SUT và nên chạy thật. Một lớp có thể **là SUT ở một test**, đồng thời **là dependency mock ở test khác**.

## 11. Chọn ranh giới đúng với Spring Test và test slice

Với Spring Boot/JUnit, lỗi “mock SUT” dễ xuất hiện khi thấy nhiều annotation và không xác định rõ bean nào đang được kiểm tra.

Ví dụ ý tưởng:

~~~java
// Nếu mục tiêu là kiểm thử BUSINESS LOGIC của CheckoutService:
// @SpringBootTest
// @Autowired CheckoutService service;       // Bean SUT thật
// @MockitoBean StockGateway stock;         // Bean phụ thuộc bị thay
// @MockitoBean PaymentGateway payments;    // Bean phụ thuộc bị thay

// Nếu mục tiêu là HTTP MVC MAPPING của controller:
// @WebMvcTest(OrderController.class)
// @MockitoBean CheckoutService checkout;  // Dependency của controller
// @Autowired MockMvc mvc;                  // Controller/MVC chạy thật
~~~

Đây là **khung định hướng**, không phải một test Spring có thể biên dịch độc lập: ứng dụng cần controller annotations, test configuration, request mapping, bảo mật và import đúng phiên bản. `@MockitoBean` là API Spring Test dành cho các phiên bản hỗ trợ bean override hiện đại (Spring Framework 6.2+); một số dự án Spring Boot cũ sử dụng `@MockBean`. Không copy annotation sang stack chưa hỗ trợ.

Ba lưu ý:

1. `@Mock` local trong test không tự thay bean đã được Spring quản lý. Với `@SpringBootTest`, phải cấu hình bean override phù hợp nếu SUT được lấy từ `ApplicationContext`.
2. Nếu bạn đánh dấu **chính `CheckoutService` là `@MockitoBean`** rồi test gọi bean ấy, logic thực của service sẽ không chạy. Test đó **không có giá trị cho business logic**.
3. Với `@WebMvcTest`, thay `CheckoutService` bằng bean mock là hợp lý khi SUT là controller và mục tiêu là route, validation, serialization hoặc mapping. Đừng dùng controller test để tuyên bố đã kiểm thử thuật toán service.

Nếu chỉ cần kiểm tra thuật toán thuần, một test JUnit + Mockito với constructor injection nhanh hơn, dễ hiểu hơn `@SpringBootTest` dựng toàn bộ context.

## 12. Vì sao spy hoặc `CALLS_REAL_METHODS` không phải lối sửa mặc định?

Khi phát hiện đã mock SUT, một phản ứng là đổi sang `spy(service)` để “cho chạy code thật khi cần”. Spy có thể hữu ích cho một số mã legacy nhưng thường **không phải lựa chọn tốt nhất** để kiểm thử nghiệp vụ.

### Spy chạy method thật khi không stub

~~~java
import static org.mockito.Mockito.spy;

// Giả định đã có 5 mock dependency như phần fixture.
CheckoutService real = new CheckoutService(
    stock, prices, payments, orders, notifications
);

CheckoutService spyService = spy(real);
~~~

Khi không stub `place(...)`, spy có thể chạy logic thật và ghi nhận interaction. Nhưng nếu làm:

~~~java
// Anti-pattern: đã thay method chính đang định kiểm thử.
doReturn(new PlacementResult(
    "ORD-17", PlacementStatus.CONFIRMED, 2_500L
)).when(spyService).place(command);
~~~

thì `place(...)` lại trả dữ liệu giả do test cung cấp và không thực hiện logic nghiệp vụ của method đó.

**Cẩn thận hơn:** `when(spyService.place(command)).thenReturn(...)` có thể **gọi method thật ngay trong pha stubbing**, khiến nó chạm dependency, ném exception hoặc gây side effect trước khi test bước vào Act. Dùng `doReturn(...)` tránh thực thi khi stub, nhưng **không sửa được lỗi ý tưởng** nếu bạn đang stub chính method cần chứng minh.

### `CALLS_REAL_METHODS` không tự tạo object production đầy đủ

~~~java
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

CheckoutService partial =
    mock(CheckoutService.class, CALLS_REAL_METHODS);
~~~

Ở kiểu partial mock này, các lời gọi không stub có thể chạy method thật, nhưng nó **không tương đương** với việc tạo SUT bình thường bằng constructor và inject đủ dependency. Các field nội bộ có thể không được khởi tạo theo đường production, đặc biệt với object cần dependency.

**Ưu tiên:** tạo SUT thật với các cổng mock/fake. Dùng spy/partial mock cho một ràng buộc legacy cụ thể khi đã hiểu điểm nào thật, điểm nào giả, và test **không stub chính hành vi đang cần chứng minh**.

## 13. Mock, stub, fake, spy: lựa chọn dựa trên vai trò

| Test double | Bản chất | Dùng với SUT như thế nào? | Cần tránh |
| --- | --- | --- | --- |
| **Stub** | Cấp phản hồi xác định cho lời gọi. | Cổng giá trả `1_250`, kho trả `false`. | Chỉ assert trực tiếp giá trị do stub tự trả. |
| **Mock** | Test double có thể được stub và ghi tương tác để verify. | Cổng lưu đơn, gửi email, thanh toán cần kiểm chứng lời gọi. | Mock **chính SUT** rồi gọi mock thay logic. |
| **Fake** | Implementation đơn giản nhưng có hành vi/trạng thái (ví dụ repository in-memory). | Cổng lưu đơn dùng `Map`/`List` để assert state. | Cho rằng fake bảo đảm SQL/transaction thật. |
| **Spy** | Bọc/copy đối tượng thật theo cơ chế thư viện; method chưa stub có thể chạy thật. | Đôi khi phục vụ một partial-mock legacy được kiểm soát. | Stub method của SUT đang muốn kiểm thử, tạo I/O khi stubbing. |

Một test không cần “dùng đủ cả bốn loại double”. Hãy chọn đơn giản nhất đáp ứng rủi ro.

Ví dụ fake có trạng thái:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<SavedOrder> saved = new ArrayList<>();

    @Override
    public void save(SavedOrder order) {
        saved.add(order);
    }

    List<SavedOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
~~~

Nếu SUT dùng fake store, test có thể assert `savedOrders()` chứa dữ liệu đúng. Đây là **kiểm tra trạng thái fake**, khác với Mockito `verify(orders).save(...)` kiểm tra **lời gọi**. Cả hai cách đều giữ SUT thật; lựa chọn theo điều mà hợp đồng yêu cầu.

Nếu fake được dùng trong nhiều test, tạo fake mới mỗi lượt hoặc dọn dữ liệu để tránh phụ thuộc thứ tự. Đừng mock `InMemoryOrderStore` nếu mục tiêu là kiểm tra logic trạng thái bên trong chính fake.

## 14. `ArgumentCaptor`: thu dữ liệu được SUT thật tạo, không tự tạo bằng stub

Captor có ích khi đối số mà SUT gửi tới cộng tác viên không có `equals` thuận tiện hoặc có nhiều trường tính toán.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi đã gọi CheckoutService thật trong nhánh thành công.
ArgumentCaptor<SavedOrder> captured =
    ArgumentCaptor.forClass(SavedOrder.class);

verify(orders).save(captured.capture());

SavedOrder saved = captured.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(2_500L, saved.totalCents());
~~~

Đoạn này là **phương án thay thế** cho `verify(orders).save(expectedSavedOrder)` trong mục 7, không nhất thiết cộng cả hai vào một test.

Điểm quan trọng:

- **Captor đọc đối số được SUT tạo và chuyển cho mock dependency.**
- Nếu mock **chính CheckoutService** rồi capture `PlaceOrder` mà test tự truyền vào, ta mới chỉ kiểm tra test đã gửi gì cho mock, không kiểm tra service tạo dữ liệu/side effect nào.
- Không capture trước khi lời gọi xảy ra hoặc trước khi workflow async hoàn tất.
- Khi giá trị `record` có `equals` rõ ràng, verify bằng object kỳ vọng thường ngắn và ổn định hơn.

## 15. Vì sao chỉ `verify(sut).method()` không chứng minh nghiệp vụ?

Một bài test có thể tưởng nhiều assertion vì dùng hàng loạt verification:

~~~java
CheckoutService sut = mock(CheckoutService.class);

// Không có implementation CheckoutService chạy:
sut.place(command);

verify(sut).place(command);
~~~

Verification trên đây chỉ cho biết **test đã gọi chính mock**. Điều đó hiếm khi là một hành vi production có giá trị.

Ngược lại, sau khi gọi SUT thật:

~~~java
PlacementResult result = service.place(command);

assertEquals(PlacementStatus.CONFIRMED, result.status());
verify(orders).save(expectedSavedOrder);
~~~

ta có hai bằng chứng khác nhau:

1. Caller quan sát được trạng thái nghiệp vụ `CONFIRMED`.
2. SUT yêu cầu lưu đúng đơn thông qua cổng ngoài.

Có những trường hợp chỉ cần assertion kết quả mà không cần verify dependency. Ví dụ một calculator thuần nên test **giá trị đầu ra** thay vì số lần gọi method helper. Có trường hợp cần verification phủ định, chẳng hạn khi input sai **không được gọi gateway thanh toán**. Hãy đặt verification ở nơi nó bảo vệ **hợp đồng**, không chỉ vì Mockito hỗ trợ API đó.

### Một phép kiểm thử logic “đúng” nhưng còn hẹp

Nếu test SUT thật mà chỉ assert `result.status() == CONFIRMED`, nó vẫn kiểm tra **một phần logic thật**. Nhưng nó có thể bỏ lọt việc service quên lưu, gửi sai payload hoặc tính sai tiền nếu output thiếu trường cần thiết. Chất lượng test còn phụ thuộc **độ mạnh của expected outcomes**, không chỉ việc SUT có thật hay không.

## 16. Dùng thay đổi có chủ đích để xem test có bắt được bug không

Một câu hỏi hữu ích khi review test:

> Nếu implementation SUT sai theo một cách người dùng thực sự quan tâm, bài test nào sẽ đỏ?

Ví dụ thay đổi giả định trong `CheckoutService.place(...)`:

| Thay đổi sai trong SUT | Bài test đúng nào phát hiện? | Bài “mock SUT” ở mục 2 có phát hiện? |
| --- | --- | --- |
| Bỏ `orders.save(...)` | Test thành công có `verify(orders).save(...)`. | Không. |
| Bỏ `notifications.sendConfirmation(...)` | Test thành công có `verify(notifications)...`. | Không. |
| Nhân sai thành cộng | Test assert `totalCents = 2_500L`. | Không. |
| Gọi thanh toán dù hết hàng | Test nhánh hết hàng có `verifyNoInteractions(payments)`. | Không. |
| Không từ chối quantity bằng `0` | Test input sai và negative verification. | Không. |
| Trả `CONFIRMED` dù thanh toán trả `false` | Test payment-declined. | Không. |
| Sai URI ở adapter HTTP thật | Adapter integration/contract test, **không chỉ service test**. | Không. |

Đây là tư duy gần với **mutation testing**: thực hiện một thay đổi sai có chủ đích để xem test có thất bại. Không cần đưa mã sai vào production; có thể dùng một lần review, một thử nghiệm local an toàn hoặc công cụ mutation testing phù hợp với quy trình của dự án.

Tuy nhiên, điểm “test đỏ sau một mutation” không tự chứng minh đủ mọi yêu cầu. Mục tiêu vẫn là bảo vệ **hành vi công khai và side effect quan trọng**, không khóa test vào từng câu lệnh implementation. Một mutation chỉ thay đổi logging hoặc thứ tự các phép tính tương đương không nhất thiết phải làm test đỏ.

## 17. Dấu hiệu nhận biết và quy trình sửa test đang mock SUT

Một số dấu hiệu đáng kiểm tra:

| Dấu hiệu trong test | Vì sao đáng nghi | Cách sửa |
| --- | --- | --- |
| `@Mock CheckoutService service` trong `CheckoutServiceTest` | Class trùng tên với SUT nhưng bị thay hoàn toàn. | Tạo `new CheckoutService(mockDependencies)`. |
| `when(service.place(...)).thenReturn(expected)` rồi chỉ assert expected | Test tự định nghĩa kết quả, không chạy logic. | Stub cổng đầu vào, gọi service thật, assert kết quả. |
| `verify(service).place(...)` là assertion duy nhất | Chỉ xác nhận test đã gọi mock. | Assert contract nghiệp vụ, verify side effect ở dependency. |
| `@Spy` rồi `doReturn(...).when(spy).place(...)` | Method chính bị bỏ qua bởi stubbing. | Bỏ spy hoặc chỉ stub collaborator. |
| `@InjectMocks` thất bại vì mock thiếu | SUT thật thiếu dependency hoặc được inject sai. | Dùng constructor injection rõ ràng và đủ mock. |
| `@SpringBootTest` + `@MockitoBean CheckoutService` trong test logic service | Spring bean SUT đã bị thay bằng mock. | Để SUT là bean thật; override những cổng bên ngoài. |
| Controller test mock `CheckoutService` | Có thể hoàn toàn đúng nếu controller là SUT. | Kiểm tra mục tiêu và assertions, **không xóa mock máy móc**. |
| Test pass khi cố tình xóa logic SUT | Test thiếu thực thi hoặc assertion quá yếu. | Đánh giá lại SUT, Arrange/Act và contract cần bảo vệ. |

Quy trình sửa:

1. **Nêu mục tiêu bằng một câu:** “Khi thanh toán từ chối, checkout không được lưu/gửi”.
2. **Chọn SUT:** `CheckoutService` thật.
3. **Liệt kê phụ thuộc:** stock, price, payment, store, notification.
4. **Tạo mock dependency**, truyền vào constructor của SUT thật.
5. **Stub đúng những lời gọi đầu vào** mà nhánh cần (stock/price/payment).
6. **Gọi một API public của SUT**, nhận kết quả/exception thật.
7. **Assert output** và verify side effect bị yêu cầu hoặc bị cấm.
8. **Thử một bug có chủ đích** để thấy test đúng sẽ thất bại.
9. **Giữ setup cục bộ**, không thêm verification thừa khi refactor không đổi hợp đồng.

Nếu một lớp khó tạo mà chỉ mock cả SUT mới có thể viết test, đó có thể là dấu hiệu cần thiết kế **constructor injection, interface port hoặc adapter**. Hãy sửa ranh giới thiết kế thay vì coi mock SUT là cách duy nhất.

## 18. Những ngoại lệ và giới hạn cần hiểu đúng

### Test cấu hình / wiring

Có test chỉ kiểm tra bean có được tạo và wiring đúng, ví dụ một `@SpringBootTest` inject service thật với mock phụ thuộc. Mục tiêu đó khác unit test thuật toán, nhưng vẫn không cần mock chính bean đang được xác minh. Nếu chỉ muốn test cấu hình controller, một dependency service mock có thể là hợp lệ.

### Legacy static hoặc constructor

Một codebase cũ có thể gọi static SDK ngay trong service, khiến tạo SUT với dependency giả rất khó. Có thể dùng scoped static mock như **biện pháp chuyển tiếp** nếu tool/JDK hỗ trợ. Dài hạn, thường rõ ràng hơn nếu bọc SDK trong interface/adapter được inject. Đừng dùng `CALLS_REAL_METHODS` trên cả service và hy vọng mọi field/callback tự sẵn sàng.

### Test tích hợp khác unit test

Muốn kiểm tra HTTP adapter dựng đúng request, phải **chạy adapter thật** với HTTP server giả hoặc test môi trường phù hợp. Muốn kiểm tra JPA mapping và transaction, phải có **repository/database thật hoặc môi trường thử nghiệm sát hợp đồng**. Mock adapter trong chính bài test adapter là cùng lỗi về logic, chỉ ở tầng khác.

### Bất đồng bộ

Nếu SUT phát event trong `CompletableFuture` hoặc worker, negative verification ngay sau `submit(...)` có thể **xanh giả** vì worker chưa chạy. Chờ future/completion signal đại diện cho **toàn bộ workflow liên quan**, hoặc dùng executor/scheduler kiểm soát được. `Thread.sleep(...)` tùy ý không chứng minh trạng thái hoàn tất.

### Mockito stub-only và strictness

`withSettings().stubOnly()` tạo mock chỉ cung cấp phản hồi mà không ghi invocation để verify; vì vậy nó phù hợp với dependency chỉ cần dữ liệu, không phù hợp với cổng cần kiểm chứng side effect. `UnnecessaryStubbingException` có thể báo khi setup chung khai báo stub mà SUT không dùng; thường nên **xóa hoặc di chuyển stub**, không bật `lenient()` trên mọi test. Hai vấn đề này không được giải quyết bằng cách mock chính SUT.

## 19. Bài tập thực hành: phát hiện một test xanh giả

### Bài tập A — đọc một test sai

Xét test:

~~~java
@Test
void tuChoiThanhToan() {
    CheckoutService service = mock(CheckoutService.class);
    PlaceOrder command =
        new PlaceOrder("ORD-17", "C-5", "SKU-7", 2);

    when(service.place(command)).thenReturn(
        new PlacementResult(
            "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
        )
    );

    assertEquals(
        PlacementStatus.PAYMENT_DECLINED,
        service.place(command).status()
    );
}
~~~

Hãy trả lời:

1. Có dòng code thật nào trong `CheckoutService.place(...)` được chạy không?
2. Nếu production bị sửa để **luôn** lưu đơn dù thanh toán từ chối, test này có bắt được không?
3. Những dependency nào nên mock để tạo ra tình huống “payment declined”?
4. Assertion nào cần có ngoài việc kiểm tra status để bảo vệ “không lưu/không gửi”?

**Gợi ý đáp án:** SUT bị mock nên implementation không chạy. Tạo `CheckoutService` thật với stock, prices, payments, orders, notifications là mock. Stub kho `true`, giá `1_250L` và thanh toán `false`; assert status `PAYMENT_DECLINED`, rồi `verifyNoInteractions(orders, notifications)`.

### Bài tập B — viết lại theo Arrange–Act–Assert

Dùng các model `PlaceOrder`, `PlacementResult` và `CheckoutService` trong bài:

- **Arrange:** tạo năm mock, dựng service thật. Stub kho/giá/payment để tạo nhánh thành công.
- **Act:** gọi `service.place(new PlaceOrder(...))`.
- **Assert:** kiểm tra status và tổng tiền.
- **Verify:** lưu đúng `SavedOrder` và gửi đúng mã đơn/khách hàng.
- **Negative branch:** khi quantity bằng `0`, không stub và dùng `verifyNoInteractions(...)`.

Thử bỏ lệnh `orders.save(...)` trong SUT **tại môi trường thực hành riêng**: bài test đúng phải phát hiện thiếu thao tác lưu. Khôi phục code sau thí nghiệm.

### Bài tập C — xác định SUT theo tầng

Với cùng ứng dụng:

| Câu hỏi | SUT cần chạy thật | Mock/fake được phép dùng |
| --- | --- | --- |
| Tính tổng giá khi có hàng | `CheckoutService` | Stock, Price, Payment, Store, Notification. |
| Mapping `OUT_OF_STOCK` sang HTTP 409 | Controller | `CheckoutService`. |
| Adapter thanh toán gửi đúng JSON | Payment HTTP adapter | Server giả / transport phía ngoài, **không mock adapter**. |
| Repository thực hiện đúng transaction | Repository, transaction manager và DB test phù hợp | API ngoài khác nếu cần cô lập; không mock repository cần kiểm tra. |
| Message payload gửi sang broker đúng schema | Publisher serializer/adapter | Broker test hoặc contract test ở ranh giới thích hợp. |

Giải thích vì sao cùng một class service được phép là mock ở dòng controller nhưng không được mock ở dòng tính giá.

### Bài tập D — phân tích spy

Một đồng nghiệp dùng:

~~~java
CheckoutService spyService = spy(realService);
doReturn(expected).when(spyService).place(command);

assertEquals(expected, spyService.place(command));
~~~

Hãy giải thích **vì sao bài test không chứng minh logic của `place`**, dù `realService` được tạo bằng constructor thật trước khi spy. Nêu tình huống giới hạn mà spy một cộng tác viên cụ thể có thể hữu ích, và vì sao nên ưu tiên inject mock interface.

### Bài tập E — review độ mạnh của assertion

Một test dùng service thật, stub kho `true`, giá `1_250`, payment `true`, nhưng chỉ assert `status == CONFIRMED`.

Hãy nêu ít nhất ba bug vẫn có thể lọt: tính sai tiền, lưu sai payload, quên gửi thông báo hoặc charge sai amount. Chọn assertion và verification **ít nhất nhưng đủ** để bảo vệ các bất biến quan trọng mà không đóng băng mọi lời gọi nội bộ.

## 20. Checklist chất lượng: SUT thật, mock đúng chỗ

- **Câu hỏi kiểm thử:** Có phát biểu được hành vi nghiệp vụ hoặc giao thức đang cần chứng minh?
- **Xác định SUT:** Class chứa hành vi đó có thực sự được tạo bằng implementation thật?
- **Không tự stub SUT:** Có tránh `@Mock SUT` và `when(sut.publicMethod()).thenReturn(...)` trong test thuật toán của chính nó?
- **Ranh giới mock:** Mock chỉ áp dụng cho I/O, trạng thái không kiểm soát hoặc collaborator ngoài phạm vi?
- **Constructor injection:** Test có dựng SUT bằng chính mock/fake đã chuẩn bị?
- **`@InjectMocks`:** Nếu dùng, có hiểu đây là nỗ lực tạo/inject SUT thật, không phải lệnh mock SUT?
- **Controller/service scope:** Có phân biệt một service là SUT trong test service nhưng là dependency trong test controller?
- **`@SpringBootTest`:** Bean SUT có còn thật, hay đã vô tình bị `@MockitoBean` thay?
- **Assertion:** Có kiểm tra output/exception mà caller thực sự quan sát được?
- **Side effect:** Có verify lưu/gửi/thu tiền khi điều đó là hợp đồng, và kiểm tra không tương tác ở nhánh thất bại?
- **Không oververify:** Có tránh verify mọi method nội bộ, logger, metrics hoặc thứ tự không thuộc hợp đồng?
- **Stub sát kịch bản:** Có tránh cấu hình quá rộng trong `@BeforeEach` và matcher che lỗi?
- **Captor:** Có capture dữ liệu **SUT thật tạo** và gửi tới collaborator, không chỉ bắt input test tự truyền?
- **Spy:** Có tránh stub chính method đang cần chứng minh; không chạy code thật ngoài ý muốn trong setup?
- **Test mutation:** Nếu một hành vi quan trọng bị sửa sai, có bài test nào sẽ đỏ?
- **Async:** Có đợi workflow hoàn tất trước khi verify kết quả và tương tác?
- **Integration/contract:** Các phần HTTP, database, broker thật có lớp test riêng khi cần?
- **Dễ bảo trì:** Test phản ánh hợp đồng công khai hơn là chi tiết triển khai tình cờ?

**Tài liệu tham khảo:** [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `@InjectMocks` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/InjectMocks.html), [Mockito `@Spy` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Spy.html), [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/) và [Spring TestContext Bean Override](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html). Đối chiếu API với phiên bản dependency thực tế khi dùng vào dự án.

**Ghi nhớ:** Mục tiêu của unit test là **chạy logic thật của đối tượng đang được kiểm thử** trong những tình huống do test kiểm soát. Mock **phụ thuộc** để điều khiển kết quả của I/O và quan sát tác động cần thiết; **đừng mock chính SUT** rồi assert giá trị do test đã stub. Một service được mock trong test controller có thể hoàn toàn đúng vì controller mới là SUT. Hãy xác định ranh giới trước, assert kết quả và verify side effect có ý nghĩa, thử xem test có bắt được một bug thật hay không; đó là nền tảng giúp bộ test Java đáng tin và ít vỡ khi refactor.

