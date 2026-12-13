# Bổ sung trường hợp dữ liệu không hợp lệ và phụ thuộc không được gọi

## 1. Mục tiêu của bài thực hành tổng hợp

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor`, phân biệt mock, stub, fake và spy, đồng thời kiểm tra tương tác vừa đủ để test không dễ vỡ sau refactor.

Đến chương **Thực hành tổng hợp**, chỉ có một test “happy path” là chưa đủ. Nhiều lỗi nghiêm trọng xảy ra **trước khi** service có dữ liệu hợp lệ hoặc **sau khi** một dependency báo thất bại. Khi đó, việc quan sát **phụ thuộc nào hoàn toàn không được gọi** là một phần quan trọng của hợp đồng.

Ví dụ:

- Request số lượng `0` phải bị từ chối **trước khi** truy vấn catalog, giữ hàng, thu tiền hoặc phát thông báo.
- Catalog không tìm thấy hàng: có thể **đã gọi catalog**, nhưng tuyệt đối **không giữ hàng, thu tiền hoặc phát thông báo**.
- Hết tồn kho: **đã hỏi catalog và đã thử giữ hàng**, nhưng **không được thu tiền hoặc gửi thông báo thành công**.
- Thanh toán thất bại: **đã giữ hàng và đã gọi payment**, nên không thể nói “không tương tác với mọi dependency”; cần kiểm tra **giải phóng phần đã giữ** và **không phát thông báo thành công**.
- Tổng tiền bị tràn số: phép toán phải bị chặn **trước thao tác giữ hàng/thu tiền**.

Tư tưởng xuyên suốt là:

> **Không chỉ hỏi “exception có được ném hay không?”, mà phải hỏi thêm “khi exception xảy ra, hệ thống đã đi xa tới ranh giới có side effect nào?”.**

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân vùng dữ liệu hợp lệ, không hợp lệ và giá trị biên.
2. Viết `@ParameterizedTest` cho nhiều request sai mà không lặp fixture.
3. Dùng `verifyNoInteractions(...)` đúng lúc: **sau khi chạy SUT** và trên đúng nhóm dependency.
4. Phân biệt `never()`, `verifyNoInteractions(...)` và `verifyNoMoreInteractions(...)`.
5. Kiểm thử các lớp từ chối kế tiếp: validation → catalog → tính tổng → tồn kho → payment → notification.
6. Dùng Mockito stubbing và matcher chỉ cho collaborator thật sự được phép gọi ở từng nhánh.
7. Kiểm tra compensation sau lỗi mà không khẳng định nhầm một dependency đã được sử dụng là “chưa từng được gọi”.
8. Kết hợp `ArgumentCaptor` và `InOrder` khi payload hoặc thứ tự là hợp đồng.
9. Thiết kế negative test bắt được mutation sai nghiệp vụ, nhưng không khóa test vào getter hoặc helper nội bộ.
10. Đọc báo lỗi Mockito để sửa đúng vấn đề thay vì thêm `lenient()` hoặc xóa assertion.

> Các ví dụ giả định **Java 17+, JUnit Jupiter, Mockito 5.x**, không khởi động Spring context hoặc HTTP server. Production code dưới đây là một bài tập tự chứa, không tuyên bố bảo đảm giao dịch phân tán thật. Mã đơn, SKU và quy tắc giới hạn số lượng là **hợp đồng minh họa được định nghĩa trong chính bài**, không phải quy chuẩn chung cho mọi hệ thống.

## 2. Phân biệt “không gọi gì” và “không gọi bước tiếp theo”

Nhìn vào chuỗi xử lý:

~~~mermaid
flowchart TD
    R["Request"] --> V{"Input hợp lệ?"}
    V -- Không --> E1["IllegalArgumentException"]
    V -- Có --> C["CatalogPort.lookup"]
    C --> Q{"Quote hợp lệ?"}
    Q -- Không --> E2["Dừng: thiếu/sai quote"]
    Q -- Có --> M{"Tính total không overflow?"}
    M -- Không --> E3["ArithmeticException"]
    M -- Có --> I["InventoryPort.reserve"]
    I --> IS{"Reserve thành công?"}
    IS -- Không --> E4["OutOfStockException"]
    IS -- Có --> P["PaymentGateway.charge"]
    P --> PS{"Thanh toán thành công?"}
    PS -- Không --> X["InventoryPort.release"]
    X --> E5["Trả lỗi payment"]
    PS -- Có --> N["NotificationGateway.send"]
    N --> OK["Trả OrderConfirmation"]
~~~

Từ sơ đồ, ta có thể đặt các mốc quan sát:

| Nhánh kết thúc | Catalog | Inventory | Payment | Notification |
| --- | --- | --- | --- | --- |
| Request sai | **Chưa gọi** | **Chưa gọi** | **Chưa gọi** | **Chưa gọi** |
| Catalog không có sản phẩm | **Đã lookup** | Chưa gọi | Chưa gọi | Chưa gọi |
| Quote sai / total overflow | **Đã lookup** | Chưa gọi | Chưa gọi | Chưa gọi |
| Không giữ được hàng | Đã lookup | **Đã reserve** | Chưa gọi | Chưa gọi |
| Payment lỗi | Đã lookup | **Reserve, rồi release** | **Đã charge** | Chưa gọi |
| Thành công | Đã lookup | Đã reserve | Đã charge | **Đã send** |

**Chỉ hàng đầu tiên** cho phép `verifyNoInteractions(catalog, inventory, payments, notifications)` trên **cả bốn** mock. Ở các hàng sau, phải chọn đúng nhóm chưa sử dụng hoặc verify cụ thể những method chưa được gọi.

### Sai sót thường thấy

~~~java
// Sai về logic test khi catalog đã được gọi để biết sản phẩm thiếu.
assertThrows(ProductUnavailableException.class,
    () -> service.place(validRequest));

verifyNoInteractions(catalog, inventory, payments, notifications);
~~~

Test thất bại vì `catalog` **phải được gọi** để tìm ra không có sản phẩm. Viết đúng:

~~~java
verify(catalog).lookup("SKU-BOOK");
verifyNoInteractions(inventory, payments, notifications);
~~~

Điểm mấu chốt: verification phải phản ánh **hợp đồng của nhánh**, không phải một khẩu hiệu “không gọi dependency khi lỗi”.

## 3. Chốt hợp đồng đầu vào trước khi viết test

Để dữ liệu sai có kỳ vọng rõ, bài tập định nghĩa request:

- `orderId` phải khác null và theo mẫu `ORD-[A-Z0-9-]+`, ví dụ `ORD-101`.
- `sku` phải khác null và theo mẫu `SKU-[A-Z0-9-]+`, ví dụ `SKU-BOOK`.
- `quantity` phải trong khoảng **1 đến 20**, tính cả hai đầu.
- Các field của request không được tự ý `trim()` trong service: chuỗi có khoảng trắng đầu/cuối **không đúng định dạng** ở bài này.
- Service kiểm tra **toàn bộ đầu vào trước lời gọi tới port đầu tiên**.

Các quy tắc là hợp đồng cụ thể của bài. Nếu hệ thống thật cho phép chữ thường, SKU Unicode hoặc số lượng lớn hơn, hãy thay điều kiện production và test cùng yêu cầu thật, không giữ regex chỉ vì ví dụ này.

### Phân hoạch tương đương

| Trường | Hợp lệ điển hình | Không hợp lệ | Biên quan trọng |
| --- | --- | --- | --- |
| Request object | Record mới | `null` | Không gọi dependency |
| Order ID | `ORD-101` | `null`, rỗng, `ORD-1 ` | Regex phải match toàn bộ |
| SKU | `SKU-BOOK` | `null`, rỗng, `sku-book`, `SKU-?` | Format khác nhau |
| Quantity | 1, 3, 20 | 0, -1, 21 | 1/20 hợp lệ; 0/21 sai |
| Quote price | 1.250 xu | 0, số âm | Số rất lớn có thể overflow |
| Quote currency | `VND` | `null`, trắng | Không truyền currency sai |
| Payment reference | `PAY-101` | `null`, chuỗi trắng | Không gửi xác nhận thành công |

Lập bảng như trên giúp bạn không chỉ viết một test với quantity `0` rồi nghĩ validation đã đủ.

## 4. Record thật và dependency cần cô lập

Chúng ta dùng value object thật, **không mock record**:

~~~java
package example.integrated;

record PlaceOrderRequest(
    String orderId,
    String sku,
    int quantity
) {}

record CatalogQuote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record OrderConfirmation(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Record có equality theo giá trị, thích hợp cho expected value. Đặc biệt, `PlaceOrderRequest` **không tự validate trong constructor** để chúng ta kiểm tra validation của **service**. Nếu production record có invariant tại constructor, hãy tách test cho record và service theo ranh giới thật, không cố vô hiệu hóa constructor để ép service nhận dữ liệu sai.

Các port:

~~~java
package example.integrated;

interface CatalogPort {
    CatalogQuote lookup(String sku);
}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(
        String orderId,
        long totalCents,
        String currency
    );
}

interface NotificationGateway {
    void send(OrderConfirmation confirmation);
}
~~~

Phân vai trong unit test:

- `PlaceOrderService`: **SUT thật** phải chạy.
- `CatalogPort`: mock cấp dữ liệu tra giá.
- `InventoryPort`: mock quan sát reserve/release.
- `PaymentGateway`: mock cấp kết quả thanh toán hoặc ném lỗi.
- `NotificationGateway`: mock quan sát event/thông báo được gửi.
- `PlaceOrderRequest`, `CatalogQuote`, `OrderConfirmation`: **record thật**, dùng làm dữ liệu và oracle.

Không tạo mock của `PlaceOrderService` rồi stub `place(...)`: cách đó bỏ qua mọi logic validation và side effect mà ta cần kiểm tra.

## 5. Các exception thể hiện nguyên nhân dừng

Đặt trong package `example.integrated`:

~~~java
package example.integrated;

final class ProductUnavailableException
        extends RuntimeException {
    ProductUnavailableException(String sku) {
        super("Product unavailable: " + sku);
    }
}

final class InvalidCatalogDataException
        extends RuntimeException {
    InvalidCatalogDataException(String sku) {
        super("Invalid catalog quote: " + sku);
    }
}

final class OutOfStockException
        extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Ví dụ dùng `IllegalArgumentException` cho request sai, `ArithmeticException` khi tràn phép nhân và exception riêng cho những lý do nghiệp vụ khác. Thông điệp exception ở đây ổn định để minh họa; trong code thật, chỉ assert message khi message thuộc hợp đồng cần bảo vệ, tránh khóa test vào câu chữ nội bộ.

## 6. Service thật: validation phải chạy trước mọi side effect

~~~java
package example.integrated;

final class PlaceOrderService {
    private final CatalogPort catalog;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final NotificationGateway notifications;

    PlaceOrderService(
        CatalogPort catalog,
        InventoryPort inventory,
        PaymentGateway payments,
        NotificationGateway notifications
    ) {
        this.catalog = catalog;
        this.inventory = inventory;
        this.payments = payments;
        this.notifications = notifications;
    }

    OrderConfirmation place(PlaceOrderRequest request) {
        validate(request);

        CatalogQuote quote = catalog.lookup(request.sku());
        if (quote == null) {
            throw new ProductUnavailableException(
                request.sku()
            );
        }
        if (!request.sku().equals(quote.sku())
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new InvalidCatalogDataException(
                request.sku()
            );
        }

        // Tính trước khi reserve, tránh side effect nếu overflow.
        long total = Math.multiplyExact(
            quote.unitPriceCents(),
            request.quantity()
        );

        boolean reserved = inventory.reserve(
            request.sku(), request.quantity()
        );
        if (!reserved) {
            throw new OutOfStockException(request.sku());
        }

        String paymentReference;
        try {
            paymentReference = payments.charge(
                request.orderId(), total, quote.currency()
            );
            if (paymentReference == null
                    || paymentReference.isBlank()) {
                throw new PaymentDeclinedException(
                    request.orderId()
                );
            }
        } catch (RuntimeException paymentFailure) {
            // Compensation đơn giản cho bài tập.
            inventory.release(
                request.sku(), request.quantity()
            );
            throw paymentFailure;
        }

        OrderConfirmation confirmation =
            new OrderConfirmation(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                quote.currency(),
                paymentReference
            );
        notifications.send(confirmation);
        return confirmation;
    }

    private static void validate(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || !request.orderId().matches(
                    "ORD-[A-Z0-9-]+"
                )
                || request.sku() == null
                || !request.sku().matches(
                    "SKU-[A-Z0-9-]+"
                )
                || request.quantity() < 1
                || request.quantity() > 20) {
            throw new IllegalArgumentException(
                "Invalid order request"
            );
        }
    }
}
~~~

### Vì sao thứ tự các bước quan trọng?

**Validate** đứng đầu. Nếu ai đó di chuyển `catalog.lookup` lên trước `validate`, test dữ liệu không hợp lệ phải phát hiện một dependency bị gọi trái phép.

**Tính tiền** nằm trước `inventory.reserve`. Nếu chuyển reserve lên trước phép nhân, trường hợp overflow có thể tạo side effect giữ hàng dù không bao giờ thanh toán được.

**Reserve** đứng trước charge. Nếu hết hàng, service không thu tiền.

**Bù trừ sau payment error**: nếu thanh toán từ chối hoặc trả payment reference rỗng, service gọi `release` rồi truyền lỗi ra. Nó **không** gọi notification.

**Thông báo** chỉ xảy ra khi có payment reference hợp lệ.

> Giới hạn: đây là mô hình đồng bộ đơn giản. Trong hệ thống phân tán, timeout payment có thể nghĩa là yêu cầu đã được xử lý nhưng client chưa nhận response; bù trừ inventory ngay có thể gây sai lệch. Các quy tắc retry, idempotency, outbox, transaction và trạng thái chưa xác định cần được thiết kế và test riêng. Test mock không chứng minh commit trên database hay nhà cung cấp thanh toán thật.

## 7. Cấu hình môi trường test và fixture tối thiểu

Dự án thường cần các test dependency tương thích:

- JUnit Jupiter API/engine.
- Mockito Core.
- `mockito-junit-jupiter` cho `MockitoExtension`.
- Công cụ chạy test theo build (Maven Surefire hoặc Gradle test task có bật JUnit Platform).

Không cần Spring Boot để unit test service này. Một skeleton test rõ ràng:

~~~java
package example.integrated;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock CatalogPort catalog;
    @Mock InventoryPort inventory;
    @Mock PaymentGateway payments;
    @Mock NotificationGateway notifications;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
            catalog, inventory, payments, notifications
        );
    }

    private static PlaceOrderRequest validRequest() {
        return new PlaceOrderRequest(
            "ORD-101", "SKU-BOOK", 3
        );
    }

    private static CatalogQuote validQuote() {
        return new CatalogQuote(
            "SKU-BOOK", 1_250L, "VND"
        );
    }

    // Thêm các test ở các mục tiếp theo vào class này.
}
~~~

Các helper `validRequest()` và `validQuote()` **chỉ tạo record thật**, không stub mock. Mỗi test có mock riêng nhờ lifecycle JUnit mặc định `PER_METHOD` và `MockitoExtension`.

**Không stub trong `@BeforeEach`**: với request sai, không dependency nào được gọi; stub catalog/payment dùng chung vừa thừa vừa có thể bị Mockito strict stubbing cảnh báo.

Để các ví dụ dễ sao chép, những phương thức `@Test` và `@ParameterizedTest` bên dưới được hiểu là **đặt bên trong `PlaceOrderServiceTest`** ở mục này. Mỗi code block là một nhóm phương thức test, không phải một file Java độc lập.

## 8. Bài tập trung tâm: nhiều input sai, cùng một điều bất biến

Thay vì chép mười test như nhau, dùng JUnit Jupiter parameterized test:

~~~java
static Stream<Arguments> invalidRequests() {
    return Stream.of(
        Arguments.of(
            "request null",
            (PlaceOrderRequest) null
        ),
        Arguments.of(
            "orderId null",
            new PlaceOrderRequest(
                null, "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "orderId blank",
            new PlaceOrderRequest(
                " ", "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "orderId có space cuối",
            new PlaceOrderRequest(
                "ORD-101 ", "SKU-BOOK", 3
            )
        ),
        Arguments.of(
            "sku null",
            new PlaceOrderRequest(
                "ORD-101", null, 3
            )
        ),
        Arguments.of(
            "sku blank",
            new PlaceOrderRequest(
                "ORD-101", "  ", 3
            )
        ),
        Arguments.of(
            "sku không đúng format",
            new PlaceOrderRequest(
                "ORD-101", "sku-book", 3
            )
        ),
        Arguments.of(
            "sku chứa ký tự không hợp lệ",
            new PlaceOrderRequest(
                "ORD-101", "SKU-?", 3
            )
        ),
        Arguments.of(
            "quantity bằng 0",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", 0
            )
        ),
        Arguments.of(
            "quantity âm",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", -1
            )
        ),
        Arguments.of(
            "quantity vượt giới hạn",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK", 21
            )
        ),
        Arguments.of(
            "quantity quá lớn",
            new PlaceOrderRequest(
                "ORD-101", "SKU-BOOK",
                Integer.MAX_VALUE
            )
        )
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidRequests")
void rejectsBadInputBeforeContactingAnyPort(
    String description,
    PlaceOrderRequest request
) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(request)
    );

    verifyNoInteractions(
        catalog, inventory, payments, notifications
    );
}
~~~

Test này kiểm chứng một **hợp đồng kép**:

1. Service từ chối đầu vào không hợp lệ bằng exception.
2. **Bốn port đều chưa bị gọi**, bảo đảm không có lookup, reserve, charge hoặc send không mong muốn.

Không stub trong test này. Nếu thêm:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());
~~~

thì đó là stubbing không cần thiết cho nhánh đúng; với strict stubbing, test có thể báo `UnnecessaryStubbingException` sau khi chạy. Đừng “chữa” bằng `lenient()`: chỉ cần xóa dòng stub.

### Tại sao phải có tên case?

Tên case trong `Arguments.of` giúp log cho biết dữ liệu nào lỗi, thay vì nhận “parameterized test invocation #7” khó tra cứu. Khi test có nhiều loại input, tên case là một phần của khả năng bảo trì.

## 9. Đặt verifyNoInteractions đúng vị trí

Thứ tự tối thiểu cho negative test:

~~~java
// Arrange: tạo SUT thật, input sai.
// Không stub gì vì input sai phải dừng trước dependency.

assertThrows(
    IllegalArgumentException.class,
    () -> service.place(new PlaceOrderRequest(
        "ORD-101", "SKU-BOOK", 0
    ))
);

// Assert SAU Act:
verifyNoInteractions(
    catalog, inventory, payments, notifications
);
~~~

Phản ví dụ:

~~~java
verifyNoInteractions(catalog, inventory, payments, notifications);

// Chưa gọi SUT ở thời điểm verify, nên assertion dễ pass vô nghĩa.
service.place(invalidRequest);
~~~

Nếu verification diễn ra **trước** lời gọi SUT, nó không bảo vệ việc SUT sắp thực hiện tương tác sai. Hãy đặt nó sau Act, cùng với assertion trên exception.

Một phản ví dụ khác:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> validateRequestLocally(request)
);
verifyNoInteractions(catalog, inventory, payments, notifications);
~~~

Nếu test chỉ gọi một helper validation được viết ngay trong test thay vì `service.place(request)`, nó không chứng minh gì về SUT. Exception phải phát sinh từ **production method đang được kiểm thử**.

## 10. Test happy path để tạo đối chứng

Muốn chứng minh negative test có ý nghĩa, cần ít nhất một test đầu vào hợp lệ thực sự đi hết pipeline:

~~~java
@Test
void validOrderReservesChargesAndNotifies() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn("PAY-101");

    OrderConfirmation actual =
        service.place(validRequest());

    OrderConfirmation expected =
        new OrderConfirmation(
            "ORD-101", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

    assertEquals(expected, actual);
    verify(catalog).lookup("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 3);
    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    verify(notifications).send(expected);
    verify(inventory, never())
        .release(anyString(), anyInt());
}
~~~

Ba điều đáng chú ý:

- `thenReturn` chỉ thiết lập phản hồi của dependency, không phải expected cuối cùng.
- SUT thật tính `1_250 × 3 = 3_750` và tạo `OrderConfirmation`.
- `verify(inventory, never()).release(...)` **chỉ cấm thao tác release**; inventory vẫn được phép (và phải) gọi reserve.

Không dùng `verifyNoInteractions(inventory)` trong happy path, vì nó mâu thuẫn với `reserve` đã diễn ra.

## 11. Dữ liệu biên hợp lệ: đừng vô tình từ chối 1 và 20

Các case validation sai không đủ để chứng minh boundary đúng. Với quantity hợp lệ biên `1` và `20`, service vẫn phải chạy:

~~~java
@ParameterizedTest
@MethodSource("validBoundaries")
void acceptsQuantityAtValidBoundaries(
    int quantity,
    long expectedTotal
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", quantity))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", expectedTotal, "VND"
    )).thenReturn("PAY-BOUNDARY");

    OrderConfirmation confirmation = service.place(
        new PlaceOrderRequest(
            "ORD-101", "SKU-BOOK", quantity
        )
    );

    assertEquals(quantity, confirmation.quantity());
    assertEquals(expectedTotal, confirmation.totalCents());
    verify(inventory).reserve("SKU-BOOK", quantity);
    verify(payments).charge(
        "ORD-101", expectedTotal, "VND"
    );
    verify(notifications).send(confirmation);
}

static Stream<Arguments> validBoundaries() {
    return Stream.of(
        Arguments.of(1, 1_250L),
        Arguments.of(20, 25_000L)
    );
}
~~~

Một lỗi phổ biến là triển khai điều kiện `quantity >= 20` thay vì `> 20`: test quantity `20` sẽ phát hiện. Tương tự, `quantity <= 1` thay vì `< 1` sẽ bị test quantity `1` phát hiện.

**Bài học:** kiểm thử cả **ngay ngoài biên** và **ngay trên biên**, vì hai nhóm bắt hai loại lỗi khác nhau.

## 12. Catalog không tìm thấy: chỉ các bước phía sau bị cấm

Với request hợp lệ, service phải gọi catalog để biết rằng SKU không tồn tại. Mockito mặc định trả `null` cho method trả object chưa stub, nhưng ghi stub rõ `thenReturn(null)` có thể làm ý định dễ đọc hơn:

~~~java
@Test
void missingProductNeverReservesOrCharges() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(null);

    assertThrows(
        ProductUnavailableException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

Đây là khác biệt quan trọng với `invalidRequests`: catalog **được phép và phải** được gọi. Nếu áp `verifyNoInteractions(catalog, ...)` ở đây, test sẽ phủ nhận quy trình nghiệp vụ.

Tùy API, catalog có thể trả `Optional<CatalogQuote>`, HTTP 404 mapping hoặc exception riêng. Khi đổi hợp đồng, hãy điều chỉnh stub và assertion theo ranh giới thật thay vì buộc mọi provider dùng `null`.

## 13. Quote sai: không được dùng dữ liệu bên ngoài thiếu tin cậy

Ngay cả khi input request hợp lệ, dữ liệu mà dependency trả về vẫn có thể sai:

- Quote có SKU không trùng request.
- Đơn giá `0` hoặc âm.
- Currency `null` hoặc chỉ toàn khoảng trắng.

SUT phải chặn các trường hợp đó **trước khi giữ hàng/thu tiền**.

~~~java
static Stream<Arguments> invalidQuotes() {
    return Stream.of(
        Arguments.of(
            "SKU không khớp",
            new CatalogQuote(
                "SKU-OTHER", 1_250L, "VND"
            )
        ),
        Arguments.of(
            "đơn giá bằng 0",
            new CatalogQuote(
                "SKU-BOOK", 0L, "VND"
            )
        ),
        Arguments.of(
            "đơn giá âm",
            new CatalogQuote(
                "SKU-BOOK", -100L, "VND"
            )
        ),
        Arguments.of(
            "currency null",
            new CatalogQuote(
                "SKU-BOOK", 1_250L, null
            )
        ),
        Arguments.of(
            "currency rỗng",
            new CatalogQuote(
                "SKU-BOOK", 1_250L, " "
            )
        )
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidQuotes")
void rejectsInvalidCatalogQuoteBeforeSideEffects(
    String description,
    CatalogQuote badQuote
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(badQuote);

    assertThrows(
        InvalidCatalogDataException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

**Không** verifyNoInteractions trên catalog ở nhánh này: SUT vừa dùng catalog để lấy dữ liệu mà nó phát hiện là sai.

Sự khác biệt giữa *request validation* và *dependency response validation* rất quan trọng. Request sai phải dừng trước **mọi** dependency. Quote sai chỉ được phát hiện **sau** khi gọi catalog.

## 14. Tràn số: đã tra giá, nhưng chưa tạo side effect

Giả sử catalog báo đơn giá `Long.MAX_VALUE`. Với quantity `3` hợp lệ, phép nhân không biểu diễn được dưới dạng `long`. Vì service dùng `Math.multiplyExact` trước reserve, test có thể kiểm tra:

~~~java
@Test
void overflowingTotalDoesNotReserveOrCharge() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(new CatalogQuote(
            "SKU-BOOK", Long.MAX_VALUE, "VND"
        ));

    assertThrows(
        ArithmeticException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verifyNoInteractions(
        inventory, payments, notifications
    );
}
~~~

Tư duy mutation: nếu ai đó đổi thứ tự service thành `inventory.reserve(...)` **trước** phép nhân, exception có thể vẫn được ném đúng loại, nhưng inventory đã nhận lệnh giữ hàng. `verifyNoInteractions(inventory, ...)` sẽ phát hiện hậu quả phụ đó.

**Assert exception một mình chưa đủ** khi hợp đồng còn yêu cầu không gây side effect.

## 15. Hết tồn kho: reserve đã được gọi, charge phải bị cấm

~~~java
@Test
void insufficientStockDoesNotChargeOrNotify() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(false);

    assertThrows(
        OutOfStockException.class,
        () -> service.place(validRequest())
    );

    verify(catalog).lookup("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 3);
    verify(inventory, never())
        .release(anyString(), anyInt());
    verifyNoInteractions(payments, notifications);
}
~~~

Trong trường hợp này:

- `catalog` đã lookup.
- `inventory` đã được gọi để thử reserve.
- `payments` không được gọi: không thu tiền khi không có hàng.
- `notifications` không được gọi: không gửi thông báo hoàn tất.
- `release` không được gọi vì reserve không thành công trong hợp đồng ví dụ.

Dùng `verify(inventory, never()).release(...)` thay vì `verifyNoInteractions(inventory)` vì inventory đã được sử dụng hợp lệ.

Nếu API inventory là `reserve` trả trạng thái “partial reservation” thay vì boolean all-or-nothing, hợp đồng release có thể khác. Test phải theo đúng semantics của port.

## 16. Payment từ chối: kiểm tra compensation và không thông báo

Ở nhánh này, ba dependency đã được gọi hoặc sẽ được gọi có điều kiện. Không thể nói “mọi mock phải chưa được gọi”. Ta kiểm tra chính xác:

~~~java
@Test
void declinedPaymentReleasesReservationAndDoesNotNotify() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenThrow(
        new PaymentDeclinedException("ORD-101")
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(validRequest())
    );

    // Order chỉ quan trọng ở đây vì nó bảo vệ compensation.
    InOrder order = inOrder(inventory, payments);
    order.verify(inventory).reserve("SKU-BOOK", 3);
    order.verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    order.verify(inventory).release("SKU-BOOK", 3);

    verifyNoInteractions(notifications);
}
~~~

**Vì sao dùng `InOrder`?** Trong hợp đồng ví dụ, `release` phải diễn ra sau khi reserve thành công và payment thất bại. `InOrder` kiểm tra trình tự quan trọng; không cần verify thứ tự giữa các lời gọi nội bộ không có ý nghĩa.

**Vì sao không `verifyNoInteractions(inventory, payments)`?** Hai port này chính là những phụ thuộc cần được gọi để phát hiện và xử lý lỗi. Chỉ notification phải hoàn toàn “im lặng”.

### Giới hạn của compensation mô phỏng

Mock `inventory.release` là một cuộc gọi Java, không chứng minh lượng hàng trong database đã hoàn trả hoặc nhà cung cấp payment chưa thu tiền. Integration test với fake có state hoặc hệ thống thật phải bảo vệ phần đó ở mức phù hợp. Test ở đây chỉ chứng minh **service phát lệnh release** theo hợp đồng.

## 17. Payment trả reference rỗng: cũng phải rollback giữ hàng

Không chỉ exception: dữ liệu trả về của payment có thể không hợp lệ. Trong ví dụ, reference `null` hoặc trắng bị xem là thất bại.

~~~java
@ParameterizedTest
@MethodSource("invalidPaymentReferences")
void invalidPaymentReferenceReleasesInventory(
    String description,
    String badPaymentReference
) {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn(badPaymentReference);

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(validRequest())
    );

    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
    verify(inventory).release("SKU-BOOK", 3);
    verifyNoInteractions(notifications);
}

static Stream<Arguments> invalidPaymentReferences() {
    return Stream.of(
        Arguments.of(
            "reference null", (String) null
        ),
        Arguments.of(
            "reference blank", " "
        )
    );
}
~~~

Tại đây:

- `thenReturn(null)` dùng để dựng dữ liệu xấu **từ dependency**, không phải request xấu.
- Payment đã được gọi; không được assert `verifyNoInteractions(payments)`.
- Inventory đã reserve và release; không được assert `verifyNoInteractions(inventory)`.
- Notification chưa được gọi; `verifyNoInteractions(notifications)` đúng.

Tùy port payment thực tế, blank reference có thể là exception/response code khác; bài này định nghĩa rõ semantics để test có oracle cụ thể.

## 18. ArgumentCaptor: kiểm tra đúng payload ở nhánh thành công

Chỉ nói notification “có được gọi” là chưa đủ nếu payload có thể sai orderId, total hoặc currency. Captor quan sát dữ liệu **do SUT tạo và gửi**:

~~~java
@Test
void sendsExactConfirmationPayload() {
    when(catalog.lookup("SKU-BOOK"))
        .thenReturn(validQuote());
    when(inventory.reserve("SKU-BOOK", 3))
        .thenReturn(true);
    when(payments.charge(
        "ORD-101", 3_750L, "VND"
    )).thenReturn("PAY-101");

    OrderConfirmation result =
        service.place(validRequest());

    ArgumentCaptor<OrderConfirmation> captor =
        ArgumentCaptor.forClass(OrderConfirmation.class);

    verify(notifications).send(captor.capture());
    OrderConfirmation sent = captor.getValue();

    assertAll(
        () -> assertEquals("ORD-101", sent.orderId()),
        () -> assertEquals("SKU-BOOK", sent.sku()),
        () -> assertEquals(3, sent.quantity()),
        () -> assertEquals(3_750L, sent.totalCents()),
        () -> assertEquals("VND", sent.currency()),
        () -> assertEquals(
            "PAY-101", sent.paymentReference()
        )
    );
    assertEquals(result, sent);
    verify(payments).charge(
        "ORD-101", 3_750L, "VND"
    );
}
~~~

Test này **khác** ví dụ vô nghĩa “test tự gọi `notifications.send(expected)` rồi captor đọc lại expected”. Ở đây `service.place` là Act; chính SUT phát sinh cuộc gọi.

Vì `OrderConfirmation` là record, trong test đơn giản ta có thể dùng:

~~~java
verify(notifications).send(new OrderConfirmation(
    "ORD-101", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
));
~~~

Captor hữu ích khi muốn assert từng field, có thông báo lỗi rõ hoặc payload phức tạp. Không dùng captor chỉ vì Mockito có API này.

## 19. Ba loại negative verification: khác nhau ở phạm vi

### 19.1. verifyNoInteractions(mock)

~~~java
verifyNoInteractions(payments, notifications);
~~~

Ý nghĩa: **không có invocation nào** được ghi nhận trên những mock đó. Dùng khi một nhánh phải dừng trước khi chạm tới cả port.

### 19.2. verify(mock, never()).method(...)

~~~java
verify(inventory, never())
    .release(anyString(), anyInt());
~~~

Ý nghĩa: **method phù hợp matcher chưa được gọi**; các method khác trên cùng mock vẫn có thể được gọi. Dùng khi đã `reserve` nhưng tuyệt đối chưa được `release`.

Nếu muốn cấm một payment charge có **mọi tham số**, nên viết:

~~~java
verify(payments, never())
    .charge(anyString(), anyLong(), anyString());
~~~

Nhưng nếu yêu cầu cấm **mọi thao tác** trên payment mock, `verifyNoInteractions(payments)` rõ và mạnh hơn. Lưu ý `anyString()` trong Mockito hiện đại không match `null`; nếu mục tiêu thật sự là cấm mọi lời gọi kể cả null, `verifyNoInteractions(payments)` bao quát hơn một matcher có điều kiện.

### 19.3. verifyNoMoreInteractions(mock)

~~~java
verify(inventory).reserve("SKU-BOOK", 3);
verifyNoMoreInteractions(inventory);
~~~

Ý nghĩa: sau khi những invocation cần thiết đã được verify, **không còn invocation chưa được verify** trên mock. Nó **không đồng nghĩa** “mock chưa từng được gọi”. Sử dụng khi sự vắng mặt của tất cả tương tác khác là một phần hợp đồng chặt chẽ.

**Cảnh báo:** rải `verifyNoMoreInteractions(...)` ở mọi test làm tăng brittleness khi refactor thêm thao tác đọc hoặc logging hợp lệ. Ưu tiên xác minh những điều có ý nghĩa thay vì đóng băng toàn bộ implementation.

### Bảng quyết định

| Yêu cầu | Dùng |
| --- | --- |
| Request sai không được đụng tới bất kỳ port nào | `verifyNoInteractions(catalog, inventory, payments, notifications)` |
| Hết hàng: đã reserve nhưng không được release | `verify(inventory, never()).release(...)` |
| Catalog không có sản phẩm: không chạm các port sau | `verifyNoInteractions(inventory, payments, notifications)` |
| Payment lỗi: đã charge nhưng không gửi notification | `verifyNoInteractions(notifications)` |
| Sau các invocation đã verify, không được có interaction khác | `verifyNoMoreInteractions(mock)` khi thật sự cần |

## 20. Đừng nhầm stubbing với một invocation của SUT

Mockito cho phép viết:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());
~~~

Dòng trên **ghi stubbing** vào mock, không phải lệnh lookup do `PlaceOrderService` thực hiện. Vì vậy:

- Stubbing không chứng minh service đã gọi catalog.
- Nếu service dừng ở validation, stub có thể không được sử dụng.
- Trong strict stubbing, stub không được dùng có thể bị báo lỗi.
- `verify(catalog).lookup("SKU-BOOK")` chỉ có ý nghĩa sau khi **SUT thật** chạy và tạo lời gọi.

Phản ví dụ:

~~~java
when(catalog.lookup("SKU-BOOK"))
    .thenReturn(validQuote());

assertEquals(
    validQuote(),
    catalog.lookup("SKU-BOOK")
);
~~~

Test chỉ kiểm tra chính hành vi Mockito vừa khai báo. Nó có thể xanh dù `PlaceOrderService` không tồn tại hoặc bị lỗi. Tương tự, tự gọi `notifications.send(...)` rồi `verify` chỉ là verify hành động của test.

**SUT thật phải là nguồn các tương tác mà bạn kiểm tra.**

## 21. Tránh dùng setup chung để ép mọi negative test đi qua happy path

Một anti-pattern thường gặp:

~~~java
@BeforeEach
void setUp() {
    service = new PlaceOrderService(
        catalog, inventory, payments, notifications
    );

    // Phản ví dụ: stub mặc định cho mọi bài test.
    when(catalog.lookup(anyString()))
        .thenReturn(validQuote());
    when(inventory.reserve(anyString(), anyInt()))
        .thenReturn(true);
    when(payments.charge(
        anyString(), anyLong(), anyString()
    )).thenReturn("PAY-DEFAULT");
}
~~~

Với test invalid request, SUT phải dừng **trước tất cả port**; ba stub này vô ích. Với test thiếu catalog, stub “happy path” phải bị ghi đè. Việc sửa một default có thể khiến nhiều test bị ảnh hưởng không rõ lý do.

Cách tốt hơn:

~~~java
@BeforeEach
void setUp() {
    service = new PlaceOrderService(
        catalog, inventory, payments, notifications
    );
}

// Trong từng @Test: stub đúng các port được dùng ở nhánh đó.
~~~

Nếu test suite lớn cần builder hoặc fixture, hãy tách trách nhiệm: fixture **nối dependency**, builder **tạo dữ liệu**, stubbing **mô tả từng kịch bản**, assertion **kiểm tra hợp đồng**. Không gói cả bốn vào `setupEverything()`.

## 22. Negative test cần dữ liệu cụ thể và kỳ vọng độc lập

Không nên chọn chỉ một giá trị khiến code đúng và code sai cho kết quả giống nhau.

Ví dụ, nếu test happy path dùng quantity `1`, mutant quên nhân quantity có thể vẫn trả đúng unit price. Chọn quantity `3` giúp test phân biệt:

~~~text
Đơn giá: 1.250 xu
Số lượng: 3
Tổng cần thu: 3.750 xu
~~~

Một bộ input xấu cũng phải được chọn có chủ đích:

- `quantity = 0` bắt lỗi `< 0` thay vì `<= 0`.
- `quantity = 21` bắt lỗi bỏ giới hạn tối đa.
- `quantity = 20` khẳng định biên trên vẫn hợp lệ.
- `orderId = "ORD-101 "` bắt lỗi chấp nhận whitespace ngoài.
- `sku = "sku-book"` bắt lỗi chấp nhận sai format nếu regex là hợp đồng.
- Quote price `0` bắt lỗi điều kiện `< 0` thay vì `<= 0`.
- Quote currency `" "` bắt lỗi chỉ kiểm tra `isEmpty()` mà không kiểm tra `isBlank()`.

### Oracle phải độc lập với output của SUT

Phản ví dụ:

~~~java
long expectedTotal = actual.totalCents();
assertEquals(expectedTotal, actual.totalCents());
~~~

Dòng này luôn đúng. Test cần biết `3_750L` từ hợp đồng và fixture, không lấy expected từ chính actual.

Tương tự, nếu helper của test dùng chính thuật toán/hàm production đang kiểm tra để tính expected, cùng một lỗi có thể lặp ở cả expected và actual.

## 23. Suy nghĩ bằng mutation: lỗi giả định nào sẽ bị bắt?

| Mutation sai trong service | Test sẽ đỏ nhờ |
| --- | --- |
| Gọi catalog **trước validate** | `verifyNoInteractions(catalog, ...)` trên input sai |
| Cho phép quantity 0 | Parameterized invalid request |
| Từ chối nhầm quantity 20 | Test valid boundary 20 |
| Gọi inventory trước tính tiền | Test overflow cấm interaction inventory |
| Chấp nhận quote có price 0 | Test invalid quote |
| Bỏ kiểm tra SKU từ catalog khớp request | Test quote SKU mismatch |
| Charge dù inventory trả false | `verifyNoInteractions(payments)` ở nhánh hết hàng |
| Bỏ release sau payment exception | Test compensation `InOrder`/`verify(release)` |
| Gửi notification khi payment exception | `verifyNoInteractions(notifications)` |
| Gửi confirmation với currency sai | `ArgumentCaptor` hoặc record equality |
| Không gọi payment dù inventory thành công | Happy path `verify(payments).charge(...)` |
| Gọi reserve hai lần | Verification mặc định `times(1)` cho `reserve` |
| Bỏ `Math.multiplyExact`, dùng nhân tràn im lặng | Test overflow kỳ vọng `ArithmeticException` |

**Một test không thể bắt mọi lỗi.** Ma trận này giúp phân chia trách nhiệm theo từng nhánh và chỉ ra vì sao nhiều negative test cụ thể tốt hơn một assertion chung “đã có exception”.

## 24. Thứ tự chỉ kiểm tra khi là hợp đồng

Không phải mọi interaction đều cần `InOrder`. Ví dụ, service có thể đọc hai cấu hình độc lập theo thứ tự nào cũng được; ép thứ tự vào test làm nó dễ vỡ.

Nhưng trong bài này:

- `reserve` trước `charge` bảo đảm không thu tiền khi chưa giữ được hàng.
- `release` sau lỗi payment bảo vệ compensation.
- `send` chỉ được thực hiện sau payment thành công.

Trong nhánh payment lỗi, test `InOrder` đã thể hiện reserve → charge → release. Với happy path, có thể viết:

~~~java
InOrder order = inOrder(
    inventory, payments, notifications
);

order.verify(inventory)
    .reserve("SKU-BOOK", 3);
order.verify(payments)
    .charge("ORD-101", 3_750L, "VND");
order.verify(notifications)
    .send(new OrderConfirmation(
        "ORD-101", "SKU-BOOK", 3,
        3_750L, "VND", "PAY-101"
    ));
~~~

Đoạn này dùng sau khi gọi SUT trong test thành công đã stub như mục 10. Nếu không có yêu cầu thứ tự, có thể giữ những `verify` độc lập. **Không kiểm tra thứ tự chỉ vì code hiện tại tình cờ chạy như vậy.**

Trong xử lý bất đồng bộ, thứ tự lời gọi được mock ghi nhận không nhất thiết là thứ tự side effect thật sự hoàn thành. Cần chờ completion và có integration test khác cho database/broker nếu muốn chứng minh điều đó.

## 25. Khi nào dùng fake thay vì mock?

Các test trong bài tập trung vào **có gọi hay không** tại ranh giới, nên Mockito mock là lựa chọn hợp lý. Nhưng nếu muốn kiểm tra tồn kho còn bao nhiêu sau reserve/release, một fake in-memory có state thật có thể cho assertion rõ hơn:

~~~java
final class InMemoryInventory implements InventoryPort {
    private int available;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        available += quantity;
    }

    int available() {
        return available;
    }
}
~~~

Một test bổ sung:

~~~java
InMemoryInventory inventory =
    new InMemoryInventory(5);

// Gọi service thật với fake inventory, mock catalog/payment...
// Sau payment failure:
assertEquals(5, inventory.available());
~~~

Fake này không mô phỏng transaction/locking thật của database và chưa có đồng bộ hóa thread. Nó chỉ giúp kiểm tra semantics trạng thái trong phạm vi unit test. Nếu hợp đồng cần database constraint, transaction rollback hoặc chống oversell dưới concurrency, phải có integration test phù hợp.

**Chọn double theo mục tiêu:** mock cho interaction, fake cho state, stub để cấp data, spy chỉ khi thật sự cần một phần hành vi thật.

## 26. Các tình huống sai dễ khiến test xanh giả

| Phản ví dụ | Vấn đề | Cách sửa |
| --- | --- | --- |
| `assertThrows` gọi trực tiếp mock được `thenThrow` | Chỉ kiểm tra Mockito | `assertThrows` phải gọi SUT thật |
| `verifyNoInteractions` trước khi chạy SUT | Không bảo vệ side effect của Act | Đặt sau Act |
| Request sai nhưng `@BeforeEach` stub mọi port | Stub thừa, strictness lỗi | Stub riêng nhánh được dùng |
| Catalog null mà cấm tương tác catalog | Mâu thuẫn với nghiệp vụ lookup | Verify catalog đã gọi; cấm các port sau |
| Payment lỗi mà cấm tương tác payments | Payment đã được gọi hợp lệ | Verify charge và cấm notification |
| Hết hàng nhưng cấm tương tác inventory | Reserve là bước phát hiện hết hàng | Verify reserve, cấm charge |
| Chỉ assert exception, không kiểm tra side effect | Có thể đã charge/notified sai | Verify negative interaction |
| `verify(payments).charge(anyString(),anyLong(),anyString())` | Không phát hiện sai amount/currency | Verify exact arguments |
| Cấm mọi interaction bằng `verifyNoMoreInteractions` | Khóa test vào implementation | Chỉ dùng với hợp đồng chặt |
| Dùng `lenient()` để che setup thừa | Mất tín hiệu test fixture sai | Bỏ stubbing thừa |
| Mock request/DTO rồi stub getter | Fixture phức tạp, dễ vòng tròn | Dùng record thật |
| Dùng chung static mock giữa các test | Rò lịch sử interaction/stub | MockitoExtension per-test |
| Test quantity 1 để kiểm tra phép nhân | Quên nhân có thể vẫn xanh | Dùng quantity 3 |
| Verify identity object với `same` | Fail khi tạo record tương đương | Dùng equality/captor |
| `Thread.sleep` rồi verify async | Test flaky và không có đồng bộ hóa | Chờ completion signal có timeout |

### Phân biệt lỗi Mockito với bug của SUT

- **Wanted but not invoked:** có thể service không gọi dependency, hoặc test đang verify **mock khác instance** so với mock injected.
- **No interactions wanted:** mock được gọi dù test yêu cầu im lặng; xác định invocation có hợp đồng hay là side effect sai.
- **Too many actual invocations:** một method bị gọi nhiều hơn số lần verify yêu cầu; xem đó có phải lỗi nghiệp vụ hay test khóa chi tiết không cần thiết.
- **UnnecessaryStubbingException:** stub không dùng; thường sửa bằng cách chuyển stub vào test đúng nhánh, không vội bật lenient.
- **PotentialStubbingProblem:** stubbing argument không khớp invocation dưới strictness; kiểm tra input SUT chuyển vào, không sửa matcher rộng vô điều kiện.
- **NullPointerException ngoài mong đợi:** mock chưa stub trả null có thể khiến SUT đi sai nhánh; xem fixture thiếu stub cần thiết hay production thiếu xử lý null.

## 27. Chiến lược xây một bộ test hoàn chỉnh

Đừng khởi đầu bằng 20 dòng `verify`. Hãy đi theo các lớp rủi ro:

1. **Chốt business contract**: regex, quantity range, quote hợp lệ, quy tắc release.
2. **Tạo SUT thật và mock port riêng từng test**.
3. **Happy path** chứng minh pipeline có thể hoàn tất với dữ liệu hợp lệ.
4. **Invalid input** kiểm tra mọi port im lặng.
5. **Missing/bad quote**: catalog đã lookup; các port phía sau im lặng.
6. **Overflow**: đã lookup nhưng chưa reserve.
7. **Out of stock**: đã reserve; chưa charge/notified.
8. **Payment failure**: reserve + charge + release; chưa notified.
9. **Invalid payment reference**: same compensation policy.
10. **Payload verification** với record expected hoặc captor, không mock chính confirmation.
11. **Boundary 1/20** để tránh từ chối nhầm đầu vào hợp lệ.
12. **Mutation thinking** để xem test có bắt các thay đổi sai quan trọng không.

Nếu nhóm test thật có nhiều trường hợp hơn, có thể dùng nested class JUnit Jupiter hoặc test-data builder để chia theo ngữ cảnh. Nhưng đừng che stubbing nghiệp vụ trong constructor fixture hay dùng helper `setupEverything()`.

## 28. Ma trận thực hành tích hợp

Dùng bảng này để tự đánh giá sau khi bổ sung các test. “Cấm” nghĩa là **không được có interaction** tới port chỉ định, trừ khi yêu cầu diễn đạt theo method cụ thể.

| ID | Kịch bản | Kỳ vọng | Dependency đã được dùng | Dependency bị cấm |
| --- | --- | --- | --- | --- |
| T01 | Request null | IllegalArgumentException | Không có | Tất cả |
| T02 | orderId null/rỗng/sai format | IllegalArgumentException | Không có | Tất cả |
| T03 | SKU null/rỗng/sai format | IllegalArgumentException | Không có | Tất cả |
| T04 | Quantity 0/-1/21 | IllegalArgumentException | Không có | Tất cả |
| T05 | Quantity 1, 20 | Success | Catalog, inventory, payment, notification | Release |
| T06 | Catalog không có quote | ProductUnavailableException | Catalog | Inventory, payment, notification |
| T07 | Quote mismatch SKU/price/currency | InvalidCatalogDataException | Catalog | Inventory, payment, notification |
| T08 | Total overflow | ArithmeticException | Catalog | Inventory, payment, notification |
| T09 | Inventory reserve false | OutOfStockException | Catalog, inventory.reserve | Payment, notification, inventory.release |
| T10 | Payment throw | PaymentDeclinedException | Catalog, reserve, charge, release | Notification |
| T11 | Payment reference null/blank | PaymentDeclinedException | Catalog, reserve, charge, release | Notification |
| T12 | Happy path thông thường | OrderConfirmation đúng | Tất cả bước thành công | Release |
| T13 | Thay amount/currency sai | Test phải fail | Verify exact payment | — |
| T14 | Gửi notification dù payment lỗi | Test phải fail | Trái hợp đồng | Notification |
| T15 | Gọi catalog trước validation | Test phải fail | Trái hợp đồng | Catalog ở T01–T04 |

T01–T12 nên có trong bộ kiểm thử sau khi thực hành. T13–T15 là **đột biến giả định** để đánh giá độ mạnh của các assertion.

## 29. Bài tập tự thực hiện

**Bài A — tiền điều kiện.** Thêm trường `customerId` vào request và quy tắc “không được blank”. Bổ sung parameterized test và chứng minh bốn port không được gọi nếu customerId sai.

**Bài B — quantity boundary.** Sửa hợp đồng quantity tối đa thành 50. Cập nhật validation và bộ test cho 49, 50, 51; chỉ rõ test nào phát hiện toán tử `>=` thay vì `>`.

**Bài C — sai thứ tự.** Tạm thay đổi service để gọi `catalog.lookup` trước `validate`. Test nào phải fail, vì sao? Exception có thể vẫn là IllegalArgumentException nhưng side effect nào đã xảy ra?

**Bài D — quote sai.** Thêm case quote có `currency = ""` và `currency = " "`. `isBlank()` khác `isEmpty()` thế nào trong hợp đồng này?

**Bài E — không có sản phẩm.** Vì sao không được viết `verifyNoInteractions(catalog)`? Hãy nêu lệnh verify đúng và các port thực sự chưa được gọi.

**Bài F — overflow.** Di chuyển phép tính `Math.multiplyExact` xuống sau `inventory.reserve`. Test overflow phải bắt lỗi nào ngoài exception?

**Bài G — hết hàng.** Viết test reserve trả `false`. Tại sao `verifyNoInteractions(inventory)` là sai nhưng `verify(inventory, never()).release(...)` đúng?

**Bài H — thanh toán từ chối.** Khi gateway ném exception, kiểm tra `release` nhận đúng SKU và quantity; đồng thời không có notification.

**Bài I — reference blank.** Payment trả `" "` thay vì exception. Xác minh service giải phóng tồn kho và không publish. Vì sao test không được cấm mọi interaction với payment?

**Bài J — matcher.** Thay verification amount `3_750L` bằng `anyLong()`. Kể ba lỗi nghiệp vụ có thể lọt qua khi matcher quá rộng.

**Bài K — captor.** Chuyển happy path sang `ArgumentCaptor<OrderConfirmation>`. Assert từng field so với expected tự tính từ hợp đồng, không chỉ so sánh `actual` với `captured`.

**Bài L — negative verify.** Phân biệt bằng ví dụ trong service: `verifyNoInteractions`, `never()` và `verifyNoMoreInteractions`. Khi nào loại cuối dễ gây test brittle?

**Bài M — strictness.** Di chuyển cả ba stub happy path vào `@BeforeEach`; chạy test validation. Dự đoán nguyên nhân cảnh báo và cách sửa không dùng `lenient()`.

**Bài N — mock vs fake.** Thay inventory mock bằng `InMemoryInventory` trong test payment failure. Assert tồn kho trước/sau. Loại test này chứng minh điều gì, chưa chứng minh gì về database thật?

**Bài O — test có ý nghĩa.** Một test chỉ stub payment ném exception rồi gọi trực tiếp mock trong `assertThrows`. Viết lại để SUT thật chạy và notification bị kiểm tra không có tương tác.

**Bài P — concurrency.** Nếu `NotificationGateway.send` chuyển sang async, vì sao ngay sau `service.place` có thể chưa quan sát được lệnh gửi? Đề xuất cách chờ completion có timeout thay vì `Thread.sleep`.

### Gợi ý tự chấm

| Bài | Tiêu chí |
| --- | --- |
| A | Request sai được validate trước tất cả port; verifyNoInteractions bốn mock |
| B | 50 hợp lệ, 51 sai; kiểm tra hai phía của biên |
| C | Test invalid input phát hiện catalog bị chạm sớm |
| D | `isBlank` bắt chuỗi chỉ whitespace, `isEmpty` không bắt |
| E | Catalog đã lookup; cấm inventory/payment/notification |
| F | Overflow phải xảy ra trước reserve, không side effect |
| G | Inventory được reserve; chỉ release bị cấm |
| H | Reserve → charge → release đúng đối số, không send |
| I | Payment đã được gọi; compensation và no-notification đúng |
| J | Sai amount, currency/orderId (nếu matcher rộng các field tương ứng) |
| K | Captor bắt payload do SUT gửi; expected độc lập |
| L | NoInteractions cấm mọi call, never cấm method, NoMore cấm call chưa verify |
| M | Stub thừa/UnnecessaryStubbingException; dời stub vào từng test |
| N | Fake cho state thật trong bộ nhớ; chưa kiểm tra transaction/locking DB |
| O | `assertThrows` phải gọi `service.place(...)` |
| P | Chờ future/latch/condition và giới hạn timeout; không đoán scheduler |

## 30. Checklist trước khi coi bài thực hành hoàn tất

- [ ] Test đang chạy **SUT thật**, không phải mock của method cần kiểm tra.
- [ ] Fixture chỉ tạo mock/SUT; không stub happy path cho mọi nhánh.
- [ ] Các request không hợp lệ được phân vùng theo `null`, blank, format và số lượng biên.
- [ ] Có test cho `quantity = 1` và `quantity = 20` vẫn hợp lệ.
- [ ] Parameterized test có tên case mô tả dữ liệu.
- [ ] Input sai làm `assertThrows` trên `service.place(...)`, không gọi trực tiếp mock.
- [ ] Sau input sai, `verifyNoInteractions` bao phủ **tất cả** port.
- [ ] `verifyNoInteractions` xuất hiện **sau** Act, không phải trước.
- [ ] Catalog thiếu/sai quote được verify là **đã lookup**, chỉ cấm các bước phía sau.
- [ ] Overflow không giữ hàng, thu tiền hoặc thông báo.
- [ ] Hết hàng đã gọi reserve nhưng **chưa charge/notified**.
- [ ] Khi payment lỗi, service release đúng SKU/quantity.
- [ ] Khi payment lỗi hoặc trả blank reference, không gửi confirmation.
- [ ] Dùng `never()` cho method bị cấm trên mock đã có lời gọi hợp lệ khác.
- [ ] Không đánh đồng `verifyNoMoreInteractions` với `verifyNoInteractions`.
- [ ] Stubbing chỉ áp dụng cho dependency thật sự được dùng trong nhánh test.
- [ ] `lenient()` không được dùng để che fixture quá rộng.
- [ ] Happy path assert tổng tiền theo hợp đồng độc lập, không echo stubbing.
- [ ] Payment được verify bằng orderId, amount, currency đủ chặt.
- [ ] Confirmation là record thật; captor/matcher không khóa identity không cần thiết.
- [ ] `InOrder` chỉ áp dụng cho thứ tự có ý nghĩa nghiệp vụ.
- [ ] Không dùng shared static mutable mock hoặc fake giữa các test.
- [ ] Nếu dùng async, có cơ chế đợi completion xác định và timeout.
- [ ] Có thể giải thích mỗi negative verify dựa trên **điểm dừng** của pipeline.
- [ ] Mỗi test quan trọng sẽ đỏ với ít nhất một mutation sai nghiệp vụ cụ thể.
- [ ] Không suy kết luận về database/broker/payment thật chỉ từ mock interaction.

### Tài liệu tham khảo

- [Mockito — API stubbing, verification, never, verifyNoInteractions](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito — InOrder](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/InOrder.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter — Parameterized Tests / MethodSource](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — Math.multiplyExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html)

---

**Ghi nhớ:** **Dữ liệu đầu vào không hợp lệ phải bị chặn trước mọi dependency; lỗi phát sinh ở một dependency chỉ được phép kéo theo việc “không gọi” các bước chưa tới hoặc những thao tác bị hợp đồng cấm.** `verifyNoInteractions` có ý nghĩa khi đúng nhóm mock thật sự phải im lặng; `never()` phù hợp khi một method bị cấm trên mock vẫn có lời gọi hợp lệ khác. Hãy assert exception từ **SUT thật**, kiểm tra side effect âm tính ngay sau Act, giữ expected độc lập với stubbing và tránh khóa test vào chi tiết triển khai không thuộc hợp đồng.
