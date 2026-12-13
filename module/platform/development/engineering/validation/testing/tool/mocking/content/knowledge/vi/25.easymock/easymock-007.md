# Kiểm chứng thứ tự tương tác khi cần

## 1. Khi nào thứ tự lời gọi là một phần của hợp đồng?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập dependency trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor` và lựa chọn mock, stub, fake hay spy. Một câu hỏi nâng cao là: **khi nào test cần xác minh thứ tự gọi các collaborator?**

Không phải mọi thứ tự thực thi trong code đều là hợp đồng. Nhưng có những trình tự mang ý nghĩa nghiệp vụ hoặc bảo vệ side effect:

- Giữ chỗ tồn kho **trước khi** thu tiền.
- Xác nhận thanh toán **trước khi** lưu đơn đã thanh toán.
- Ghi dữ liệu **trước khi** phát sự kiện thông báo hoàn tất.
- Mở tài nguyên **trước khi** sử dụng và đóng sau khi dùng.
- Xác thực quyền **trước khi** thực hiện thao tác có tác dụng phụ.

Trong các trường hợp ấy, chỉ kiểm tra rằng từng phương thức đã được gọi có thể chưa đủ. Test còn cần kiểm tra **thứ tự tương đối** giữa các lời gọi quan trọng.

Ngược lại, nếu hai phép đọc độc lập hoặc hai helper nội bộ có thể đổi chỗ mà không ảnh hưởng kết quả, khóa test vào thứ tự của chúng sẽ làm test dễ vỡ khi refactor.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa kiểm tra **có gọi** và kiểm tra **gọi theo thứ tự**.
- Hiểu chu trình record → replay → verify của EasyMock.
- Phân biệt mock mặc định, strict mock và nice mock.
- Dùng `createStrictControl()` để kiểm tra thứ tự xuyên nhiều collaborator thuộc cùng control.
- Viết expectation cho phương thức trả về giá trị và phương thức `void`.
- Kiểm tra thứ tự ở nhánh thành công, từ chối và bù trừ khi lỗi.
- So sánh strict ordering của EasyMock với `InOrder` của Mockito.
- Nhận diện khi thứ tự là hợp đồng công khai, khi nó chỉ là chi tiết triển khai và khi concurrency không có một total order cố định.
- Giữ test rõ ràng, có ý nghĩa và bền vững khi refactor.

> Ví dụ dùng **Java 17+, JUnit Jupiter và EasyMock 5.x**. EasyMock là framework mocking riêng; các ví dụ của bài này dùng API EasyMock trực tiếp. Mockito vẫn là công cụ chính trong module, vì vậy phần cuối sẽ so sánh cách kiểm tra thứ tự bằng Mockito `InOrder`. Dùng phiên bản thư viện phù hợp với dependency management của dự án.

## 2. Có gọi đúng chưa và gọi đúng thứ tự là hai assertion khác nhau

Giả sử service đặt đơn gọi ba collaborator:

~~~text
InventoryPort.reserve(...)
PaymentGateway.charge(...)
OrderRepository.save(...)
~~~

Một test chỉ xác minh ba lời gọi đã xảy ra có thể bỏ sót lỗi nếu implementation gọi thu tiền trước khi giữ hàng. Nếu yêu cầu nghiệp vụ là **không thu tiền cho sản phẩm không còn tồn kho**, thứ tự phải được bảo vệ.

~~~mermaid
sequenceDiagram
    participant S as PlaceOrderService
    participant I as InventoryPort
    participant P as PaymentGateway
    participant R as OrderRepository
    S->>I: reserve(sku, quantity)
    I-->>S: reserved
    S->>P: charge(orderId, total)
    P-->>S: paymentRef
    S->>R: save(order)
    R-->>S: saved
    S-->>S: return Order
~~~

Có hai kiểu kiểm tra:

| Kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Invocation | Phương thức có được gọi với đối số đúng không? | `verify(gateway).charge("ORD-1", 2500)` |
| Invocation order | Những lời gọi quan trọng có theo đúng trình tự không? | Reserve phải xảy ra trước charge |

**Thứ tự chỉ nên được kiểm tra khi nó ảnh hưởng hợp đồng.** Nếu code đổi thứ tự hai thao tác độc lập mà hành vi bên ngoài không đổi, test không nên thất bại chỉ vì refactor.

## 3. Record–replay–verify của EasyMock

EasyMock dùng chu trình khác cách Arrange–Act–Assert thường thấy trong Mockito:

1. **Record:** khai báo lời gọi kỳ vọng và phản hồi mong đợi.
2. **Replay:** chuyển mock sang chế độ nhận lời gọi từ code đang kiểm thử.
3. **Exercise:** chạy service thật.
4. **Verify:** xác nhận các expectation bắt buộc đã được thực hiện.

Giả sử collaborator là một interface nhỏ:

~~~java
interface PriceCatalog {
    int unitPriceCents(String sku);
}
~~~

~~~java
import static org.easymock.EasyMock.*;

PriceCatalog catalog = mock(PriceCatalog.class);

// Record
expect(catalog.unitPriceCents("SKU-BOOK"))
    .andReturn(1_250);

// Replay
replay(catalog);

// Exercise
int actual = catalog.unitPriceCents("SKU-BOOK");

// Verify
verify(catalog);
~~~

Trong EasyMock, lời gọi khi record được dùng để khai báo expectation. Sau `replay(...)`, mock chuyển sang kiểm tra các lời gọi thực tế. Cuối cùng `verify(...)` kiểm tra các expectation đã ghi có được thực hiện đúng số lần hay chưa.

### So sánh nhanh với Mockito

| EasyMock | Mockito |
| --- | --- |
| Ghi expectation bằng lời gọi mock và `expect(...)` | Stub bằng `when(...).thenReturn(...)` |
| `replay(mock)` | Không có bước replay |
| Chạy code thật | Chạy code thật |
| `verify(mock)` | `verify(mock)` |
| Strict mock/control ghi nhận thứ tự khi replay | `InOrder` xác minh thứ tự sau khi exercise |

Không trộn hai lifecycle trong một mock. Nếu dùng EasyMock, tuân theo record/replay/verify; nếu dùng Mockito, dùng arrange/act/assert và `verify`.

## 4. Mock mặc định, strict mock và nice mock

EasyMock cung cấp ba kiểu hành vi phổ biến:

| Kiểu | Expectation đã khai báo | Lời gọi không khai báo | Kiểm tra thứ tự |
| --- | --- | --- | --- |
| Default mock (`createMock`) | Phải được thực hiện theo số lần kỳ vọng | Thường báo lỗi | Không bắt buộc theo thứ tự |
| Strict mock (`createStrictMock`) | Phải được thực hiện theo thứ tự đã record | Báo lỗi | Có |
| Nice mock (`createNiceMock`) | Vẫn có thể khai báo expectation | Được chấp nhận và trả default value | Không phải lựa chọn để ép thứ tự |

Với nice mock, một lời gọi không được ghi expectation có thể trả về giá trị mặc định như `null`, `0` hoặc `false`. Điều này tiện trong một số kịch bản nhưng có thể che tương tác ngoài dự kiến.

**Không chọn strict chỉ vì muốn test “nghiêm túc”.** Hãy chọn nó khi trình tự là một phần của hành vi cần bảo vệ. Nếu không có yêu cầu thứ tự, default mock thường phù hợp hơn; nice mock chỉ nên dùng khi chấp nhận rõ các lời gọi không được ghi.

Các factory thường gặp:

~~~java
PriceCatalog ordinary = createMock(PriceCatalog.class);
PriceCatalog strict = createStrictMock(PriceCatalog.class);
PriceCatalog nice = createNiceMock(PriceCatalog.class);
~~~

EasyMock cũng có các control tương ứng. Khi cần kiểm tra thứ tự **xuyên nhiều collaborator**, dùng một strict control chung, như mục tiếp theo.

## 5. Dùng một strict control cho nhiều collaborator

Đây là phần quan trọng nhất của bài. Nếu tạo từng strict mock độc lập, mỗi mock kiểm tra thứ tự lời gọi của chính nó. Muốn kiểm tra thứ tự giữa các mock khác nhau, hãy tạo chúng từ **cùng một `IMocksControl`**.

~~~java
import org.easymock.IMocksControl;

IMocksControl control = createStrictControl();

InventoryPort inventory =
    control.createMock(InventoryPort.class);
PaymentGateway payments =
    control.createMock(PaymentGateway.class);
OrderRepository orders =
    control.createMock(OrderRepository.class);
~~~

Control giữ thứ tự các expectation được record trên các mock thuộc control đó. Khi gọi `control.replay()`, thứ tự ấy trở thành trình tự cần tuân thủ khi code chạy. `control.verify()` xác nhận toàn bộ expectation đã được thực hiện.

~~~java
expect(inventory.reserve("SKU-BOOK", 2))
    .andReturn(true);
expect(payments.charge("ORD-101", 2_500L))
    .andReturn("PAY-101");
orders.save(new Order(
    "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
));
expectLastCall().once();

control.replay();

// Gọi service thật ở đây.

control.verify();
~~~

Trong ví dụ này, các expectation được record theo trình tự:

1. `inventory.reserve(...)`
2. `payments.charge(...)`
3. `orders.save(...)`

Strict control kiểm tra các lời gọi khi replay tuân thủ trình tự đó. Nếu code gọi `payments.charge(...)` trước `inventory.reserve(...)`, test sẽ thất bại ngay tại tương tác sai thứ tự.

**Điều kiện quan trọng:** các mock phải thuộc cùng control. Nếu mỗi collaborator được tạo từ một control riêng, test không thể dùng một thứ tự chung để ràng buộc tương tác giữa chúng.

## 6. Ví dụ xuyên suốt: đặt hàng, giữ tồn kho, thu tiền và lưu đơn

Ta xây dựng một service có trình tự mang ý nghĩa nghiệp vụ. Các kiểu dữ liệu là record thật:

~~~java
package example.easymock;

record Order(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String paymentReference
) {}

record PlaceOrderCommand(
    String orderId,
    String sku,
    int quantity,
    long unitPriceCents
) {}
~~~

Ba collaborator:

~~~java
package example.easymock;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}
~~~

Exception:

~~~java
package example.easymock;

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentFailedException extends RuntimeException {
    PaymentFailedException(String orderId) {
        super("Payment failed: " + orderId);
    }
}
~~~

Implementation service:

~~~java
package example.easymock;

final class PlaceOrderService {
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderRepository orders;

    PlaceOrderService(
        InventoryPort inventory,
        PaymentGateway payments,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.payments = payments;
        this.orders = orders;
    }

    Order place(PlaceOrderCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceCents() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!inventory.reserve(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long total = Math.multiplyExact(
            command.unitPriceCents(), command.quantity()
        );

        final String paymentReference;
        try {
            paymentReference = payments.charge(
                command.orderId(), total
            );
        } catch (RuntimeException failure) {
            inventory.release(command.sku(), command.quantity());
            throw failure;
        }

        Order order = new Order(
            command.orderId(),
            command.sku(),
            command.quantity(),
            total,
            paymentReference
        );

        orders.save(order);
        return order;
    }
}
~~~

Hợp đồng được minh họa:

- Không có tồn kho thì dừng trước khi thu tiền.
- Giữ hàng thành công rồi mới thu tiền.
- Nếu thu tiền ném lỗi, giải phóng phần tồn kho đã giữ.
- Chỉ lưu đơn sau khi thu tiền thành công.

Ví dụ đơn giản giả định `charge` ném exception đồng nghĩa thanh toán chưa hoàn tất. Trong hệ thống thực, timeout có thể tạo trạng thái không xác định; xử lý idempotency, tra soát hoặc compensation cần được thiết kế theo hợp đồng thanh toán riêng.

## 7. Test happy path với createStrictControl

Test hoàn chỉnh dùng JUnit Jupiter và EasyMock:

~~~java
package example.easymock;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

import org.easymock.IMocksControl;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceEasyMockTest {
    @Test
    void reservesThenChargesThenSavesOrder() {
        IMocksControl control = createStrictControl();

        InventoryPort inventory =
            control.createMock(InventoryPort.class);
        PaymentGateway payments =
            control.createMock(PaymentGateway.class);
        OrderRepository orders =
            control.createMock(OrderRepository.class);

        PlaceOrderService service =
            new PlaceOrderService(inventory, payments, orders);

        PlaceOrderCommand command = new PlaceOrderCommand(
            "ORD-101", "SKU-BOOK", 2, 1_250L
        );

        Order expected = new Order(
            "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
        );

        // Record: thứ tự các expectation là hợp đồng.
        expect(inventory.reserve("SKU-BOOK", 2))
            .andReturn(true);
        expect(payments.charge("ORD-101", 2_500L))
            .andReturn("PAY-101");
        orders.save(expected);
        expectLastCall().once();

        // Replay -> exercise -> verify.
        control.replay();

        Order actual = service.place(command);

        assertEquals(expected, actual);
        control.verify();
    }
}
~~~

Test này kiểm tra cả hai khía cạnh:

- **Kết quả:** `Order` được trả về có tổng tiền và payment reference đúng.
- **Trình tự tương tác:** reserve → charge → save, vì ba mock thuộc cùng strict control.

Nếu service đổi thành charge trước reserve, strict control sẽ phát hiện. Nếu service bỏ qua `orders.save`, `control.verify()` sẽ báo expectation chưa được đáp ứng.

Không cần thêm `verifyNoMoreInteractions` kiểu Mockito: trong EasyMock strict control, lời gọi không được expectation có thể gây lỗi trong replay. Hãy ghi đúng các lời gọi thuộc hợp đồng và tránh ghi mọi getter/helper không có ý nghĩa.

## 8. Test nhánh hết hàng: không được gọi thanh toán

Thứ tự cũng giúp kiểm tra rằng một thao tác không được phép xảy ra trước điều kiện tiên quyết.

~~~java
@Test
void outOfStockStopsBeforeChargingOrSaving() {
    IMocksControl control = createStrictControl();

    InventoryPort inventory =
        control.createMock(InventoryPort.class);
    PaymentGateway payments =
        control.createMock(PaymentGateway.class);
    OrderRepository orders =
        control.createMock(OrderRepository.class);

    PlaceOrderService service =
        new PlaceOrderService(inventory, payments, orders);

    expect(inventory.reserve("SKU-OUT", 1))
        .andReturn(false);

    control.replay();

    assertThrows(
        OutOfStockException.class,
        () -> service.place(new PlaceOrderCommand(
            "ORD-OUT", "SKU-OUT", 1, 900L
        ))
    );

    control.verify();
}
~~~

Trong test này, chỉ có expectation reserve. Nếu service vẫn gọi gateway hoặc repository sau khi reserve trả `false`, đó là invocation ngoài dự kiến và strict mock báo lỗi. `control.verify()` còn xác nhận lời gọi reserve đã thật sự xảy ra.

Đây là trường hợp mà thứ tự và **không có tương tác** liên quan chặt chẽ: không thu tiền là một phần của hợp đồng khi không có hàng.

## 9. Test compensation: thu tiền thất bại thì giải phóng hàng

Một trình tự quan trọng khác xảy ra khi collaborator ném lỗi. Service đã giữ hàng nên phải giải phóng trước khi truyền lỗi ra ngoài.

~~~java
@Test
void releasesInventoryAfterPaymentFailure() {
    IMocksControl control = createStrictControl();

    InventoryPort inventory =
        control.createMock(InventoryPort.class);
    PaymentGateway payments =
        control.createMock(PaymentGateway.class);
    OrderRepository orders =
        control.createMock(OrderRepository.class);

    PlaceOrderService service =
        new PlaceOrderService(inventory, payments, orders);

    expect(inventory.reserve("SKU-BOOK", 2))
        .andReturn(true);
    expect(payments.charge("ORD-102", 2_500L))
        .andThrow(new PaymentFailedException("ORD-102"));
    inventory.release("SKU-BOOK", 2);
    expectLastCall().once();

    control.replay();

    assertThrows(
        PaymentFailedException.class,
        () -> service.place(new PlaceOrderCommand(
            "ORD-102", "SKU-BOOK", 2, 1_250L
        ))
    );

    control.verify();
}
~~~

Các expectation theo thứ tự:

1. `reserve` trả true.
2. `charge` ném `PaymentFailedException`.
3. `release` được gọi một lần.
4. Không có `orders.save`, vì chưa thanh toán thành công.

EasyMock strict control vừa kiểm tra trình tự vừa làm rõ compensation là một phần của hành vi cần bảo vệ.

Nếu trong code thật việc release cũng có thể thất bại, cần xác định exception nào được giữ lại, exception nào được suppressed, retry ra sao. Test ví dụ không thay thế việc thiết kế failure semantics.

## 10. Expectation cho phương thức void

Với phương thức trả về giá trị, EasyMock ghi expectation qua `expect(...).andReturn(...)` hoặc `andThrow(...)`.

Với phương thức `void`, gọi mock trong record phase rồi khai báo kỳ vọng bằng `expectLastCall()`:

~~~java
orders.save(expectedOrder);
expectLastCall().once();
~~~

Một số modifier thường dùng:

~~~java
orders.save(expectedOrder);
expectLastCall().times(2);
~~~

hoặc:

~~~java
orders.save(expectedOrder);
expectLastCall().andThrow(
    new IllegalStateException("storage unavailable")
);
~~~

Các modifier về số lần như `once()`, `times(n)`, `atLeastOnce()` hoặc `anyTimes()` giúp mô tả số lượng lời gọi. Chọn ràng buộc theo hợp đồng; không dùng `anyTimes()` để làm test xanh khi chưa hiểu vì sao service gọi nhiều lần.

### Lỗi thường gặp với expectLastCall

`expectLastCall()` áp dụng cho **lời gọi mock void vừa được record gần nhất**. Nếu gọi nó sau một invocation khác hoặc đặt sai vị trí, expectation có thể gắn không như ý. Hãy đặt ngay sau lời gọi void tương ứng.

## 11. Một strict mock hay một strict control?

Có thể tạo một strict mock đơn:

~~~java
InventoryPort inventory =
    createStrictMock(InventoryPort.class);
~~~

Cách này kiểm tra thứ tự các lời gọi trên `inventory`. Nhưng nếu cần kiểm tra thứ tự **giữa inventory, payment và repository**, hãy dùng chung một control:

~~~java
IMocksControl control = createStrictControl();

InventoryPort inventory = control.createMock(InventoryPort.class);
PaymentGateway payments = control.createMock(PaymentGateway.class);
OrderRepository orders = control.createMock(OrderRepository.class);
~~~

| Cách tạo | Phạm vi order |
| --- | --- |
| `createStrictMock(Type.class)` | Thứ tự lời gọi trên mock đó |
| Nhiều `createStrictMock` độc lập | Mỗi mock có thứ tự riêng; không có một chuỗi chung xuyên mock |
| Nhiều mock từ `createStrictControl()` | Thứ tự expectation chung trong control |
| `createMock` thông thường | Expectations không bị buộc theo thứ tự |
| `createNiceMock` | Chấp nhận lời gọi không expectation; không thích hợp để ép thứ tự |

Đây là lựa chọn thiết kế quan trọng. Một test có ba collaborator không có nghĩa tự động cần strict control; chỉ dùng khi **quan hệ thứ tự giữa chúng thực sự cần kiểm chứng**.

## 12. EasyMock default mock và thứ tự không quan trọng

Nếu yêu cầu chỉ là service gọi đúng các collaborator, nhưng không có quy tắc về thứ tự, dùng default mock:

~~~java
@Test
void verifiesCollaboratorsWithoutOrderingContract() {
    InventoryPort inventory = createMock(InventoryPort.class);
    PaymentGateway payments = createMock(PaymentGateway.class);

    expect(inventory.reserve("SKU-BOOK", 1))
        .andReturn(true);
    expect(payments.charge("ORD-1", 1_250L))
        .andReturn("PAY-1");

    replay(inventory, payments);

    // Gọi service thật ở đây.
    // Thứ tự giữa hai lời gọi không bị expectation ép buộc.

    verify(inventory, payments);
}
~~~

Đoạn trên minh họa cách dùng mock mặc định. Trong test thật, cần dựng service và chạy command phù hợp trước khi verify. `replay(inventory, payments)` chuyển cả hai mock sang replay; `verify(inventory, payments)` kiểm tra expectation của cả hai.

Nếu đổi thứ tự hai expectation trong record phase, default mock không biến thứ tự đó thành hợp đồng. Strict mock/control thì có.

## 13. Nice mock không phải cách bỏ qua thứ tự một cách an toàn

Nice mock chấp nhận lời gọi không được khai báo và trả default value. Ví dụ:

~~~java
PriceCatalog catalog = createNiceMock(PriceCatalog.class);
replay(catalog);

int price = catalog.unitPriceCents("SKU-UNKNOWN");

verify(catalog);
~~~

Nếu method trả `int`, lời gọi ngoài expectation có thể nhận `0`. Điều này hữu ích cho một số fixture nhưng có rủi ro: code gọi nhầm method có thể không làm test fail ngay, rồi kết quả default vô tình được chấp nhận.

**Không dùng nice mock để tránh khai báo các tương tác cần thiết.** Khi hành vi dependency ảnh hưởng kết quả nghiệp vụ, hãy ghi expectation cụ thể để test có ý nghĩa.

Nice mock cũng không phải công cụ để xác minh thứ tự. Nếu cần thứ tự, dùng strict mock/control.

## 14. Ghi thứ tự với exception và nhánh lỗi

EasyMock hỗ trợ khai báo exception cho expectation:

~~~java
expect(payments.charge("ORD-102", 2_500L))
    .andThrow(new PaymentFailedException("ORD-102"));
~~~

Khi service gọi đúng method với đúng tham số trong replay, exception được ném ra. Strict control tiếp tục kiểm tra các tương tác sau đó theo expectation đã record.

Ví dụ compensation ở mục 9 chứng minh:

- Inventory đã reserve trước khi charge.
- Charge phát sinh lỗi.
- Inventory được release sau lỗi.
- Repository không được gọi.

Đừng ghi expectation cho `orders.save` trong test này nếu hợp đồng yêu cầu không lưu khi payment fail. Khi code vô tình gọi save, strict mock sẽ phát hiện invocation không được mong đợi.

Nếu exception được ném từ collaborator bất đồng bộ hoặc callback trên thread khác, không mặc định strict control cung cấp đồng bộ hóa. Cần chờ completion signal và thiết kế concurrency riêng.

## 15. Mockito InOrder: lựa chọn tương ứng trong module

Vì module học chính về Mockito, cần biết cách làm tương đương bằng `InOrder`. Mockito không có record/replay. Ta stub bình thường, chạy service, rồi xác minh các lời gọi theo trình tự.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.mockito.InOrder;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceMockitoOrderTest {
    @Test
    void verifiesReservationBeforeChargeAndSave() {
        InventoryPort inventory = mock(InventoryPort.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);

        when(inventory.reserve("SKU-BOOK", 2))
            .thenReturn(true);
        when(payments.charge("ORD-101", 2_500L))
            .thenReturn("PAY-101");

        PlaceOrderService service =
            new PlaceOrderService(inventory, payments, orders);

        Order expected = new Order(
            "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
        );

        Order actual = service.place(new PlaceOrderCommand(
            "ORD-101", "SKU-BOOK", 2, 1_250L
        ));

        assertEquals(expected, actual);

        InOrder inOrder = inOrder(inventory, payments, orders);
        inOrder.verify(inventory).reserve("SKU-BOOK", 2);
        inOrder.verify(payments).charge("ORD-101", 2_500L);
        inOrder.verify(orders).save(expected);
    }
}
~~~

`InOrder` nhận các mock cần quan sát; các lệnh `inOrder.verify(...)` kiểm tra thứ tự tương đối của những invocation đã chọn.

Khác biệt quan trọng:

- EasyMock strict control ràng buộc expectation trong replay theo trình tự record.
- Mockito `InOrder` xác minh sau khi exercise rằng các invocation được verify xuất hiện theo thứ tự.
- Mockito `InOrder` có thể xác minh một tập con lời gọi theo thứ tự; không tự động có nghĩa mọi invocation khác đều bị cấm.
- Nếu muốn cấm tương tác thừa, cân nhắc `verifyNoMoreInteractions` hoặc assertion phù hợp, nhưng chỉ dùng khi đó là hợp đồng cần bảo vệ.

Không cần đổi toàn bộ suite Mockito sang EasyMock chỉ để kiểm tra một thứ tự. Trong module này, Mockito `InOrder` thường là cách nhất quán hơn khi test hiện tại đã dùng Mockito.

## 16. EasyMock và Mockito: chọn theo test đang có

| Khía cạnh | EasyMock strict control | Mockito InOrder |
| --- | --- | --- |
| Khai báo hành vi | Record expectation trực tiếp trên mock | Stub bằng `when/thenReturn` |
| Chuyển chế độ | `replay()` | Không có |
| Kiểm tra thứ tự | Khi mock chạy trong replay | Khi gọi `inOrder.verify(...)` |
| Nhiều collaborator | Dùng chung `createStrictControl()` | Truyền nhiều mock vào `inOrder(...)` |
| Lời gọi ngoài dự kiến | Strict mock báo lỗi | Thường cần verify/kiểm tra bổ sung nếu muốn cấm |
| Tích hợp với test Mockito hiện có | Phải quản lý EasyMock lifecycle riêng | Tự nhiên hơn |
| Phong cách | Expectation-first | Arrange–Act–Assert, verify sau |

EasyMock và Mockito là hai thư viện khác nhau; không truyền mock do thư viện này tạo cho API verify của thư viện kia. Chọn một framework cho một nhóm test để lifecycle dễ đọc.

## 17. Khi nào không nên kiểm tra thứ tự?

Không kiểm tra thứ tự chỉ vì code hiện tại tình cờ gọi theo một trình tự. Những ví dụ thường không cần strict ordering:

- Đọc hai cấu hình độc lập rồi kết hợp.
- Gọi hai phép tính thuần, không side effect.
- Lấy hai field từ cùng một object.
- Gọi hai collaborator mà thứ tự không ảnh hưởng output hay trạng thái.
- Các thao tác được thiết kế chạy song song.
- Helper nội bộ được tách/gộp trong refactor nhưng không đổi hành vi bên ngoài.

Một test nghiêm ngặt quá mức sẽ thất bại khi implementation đổi thứ tự hợp lệ. Điều đó khiến nhóm ngại refactor và làm giảm giá trị của test suite.

### Câu hỏi quyết định

Trước khi thêm strict order, hãy tự hỏi:

1. Nếu đổi thứ tự hai lời gọi, có vi phạm quy tắc nghiệp vụ hoặc gây side effect sai không?
2. Người gọi bên ngoài có quan sát được khác biệt không?
3. Có cách assert kết quả/trạng thái cuối cùng mà không khóa trình tự nội bộ không?
4. Thứ tự có được tài liệu API/domain/transaction quy định không?
5. Nếu hệ thống concurrent, có thực sự tồn tại một thứ tự toàn phần hay chỉ có quan hệ happens-before?

Chỉ khi có lý do rõ ràng mới thêm order assertion.

## 18. Thứ tự trong hệ thống bất đồng bộ và concurrent

Strict control phù hợp khi test có một chuỗi lời gọi đồng bộ, xác định. Với nhiều thread hoặc callback bất đồng bộ, các invocation có thể interleave khác nhau giữa các lần chạy.

Ví dụ hai thao tác độc lập được gửi tới executor:

~~~java
executor.submit(() -> inventory.refresh("SKU-A"));
executor.submit(() -> inventory.refresh("SKU-B"));
~~~

Nếu hợp đồng không quy định SKU-A phải chạy trước SKU-B, một strict ordering giữa hai lời gọi sẽ tạo test flaky. Thay vào đó:

- Chờ cả hai task hoàn tất bằng `Future`/`CompletionStage`/latch.
- Assert trạng thái cuối cùng hoặc từng kết quả.
- Chỉ kiểm tra quan hệ happens-before nếu nghiệp vụ yêu cầu.
- Dùng fake hoặc executor xác định khi cần kiểm soát concurrency.
- Không verify trên cùng mock đồng thời từ nhiều thread một cách tùy tiện.

Thứ tự **lời gọi bắt đầu**, thứ tự **lời gọi được ghi nhận** và thứ tự **side effect hoàn tất** có thể khác nhau. Một `InOrder` hoặc strict mock không thay thế cơ chế đồng bộ hóa và không chứng minh transaction commit hoặc message đã được broker nhận.

## 19. Lỗi thường gặp khi viết strict expectation

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Unexpected method call | Code gọi method chưa được record | Kiểm tra hợp đồng và ghi expectation nếu lời gọi cần thiết |
| Expectation not met | Code không gọi đủ method hoặc nhánh dừng sớm | Kiểm tra input, điều kiện và số lần gọi |
| Invocation ở sai vị trí | Thứ tự code khác thứ tự record | Xác định thứ tự có thật sự là hợp đồng hay không |
| Test strict fail sau refactor | Test khóa chi tiết implementation | Chuyển sang default mock hoặc chỉ verify thứ tự quan trọng |
| `expectLastCall()` áp dụng sai | Đặt không ngay sau lời gọi void cần khai báo | Di chuyển ngay sau invocation void |
| Nhiều mock không ràng buộc chung | Mỗi mock được tạo từ control độc lập | Tạo các mock từ cùng `createStrictControl()` |
| Test flaky với async | Scheduler không bảo đảm total order | Await completion và assert quan hệ cần thiết |
| Nice mock làm lỗi bị che | Lời gọi ngoài expectation trả default value | Dùng default/strict mock và expectation cụ thể |

### Một lỗi thiết kế thường gặp

Không nên ghi thứ tự của mọi lời gọi chỉ để tái tạo y hệt source code. Hãy xác định những điểm chuyển trạng thái quan trọng như **reserve trước charge** hoặc **charge thành công trước save**. Nếu test chỉ quan tâm order được tạo đúng, assertion trên record có thể đủ mà không cần kiểm tra tất cả getter và helper.

## 20. Bài tập thực hành

**Bài A — record/replay/verify:** Viết một EasyMock test cho `PriceCatalog.unitPriceCents("SKU-1")` trả về 500. Nêu vai trò của ba giai đoạn.

**Bài B — default hay strict:** Một service gọi hai read-only collaborator độc lập. Vì sao default mock phù hợp hơn strict mock nếu thứ tự không phải hợp đồng?

**Bài C — strict control:** Tạo `InventoryPort`, `PaymentGateway`, `OrderRepository` từ cùng `createStrictControl()`. Ghi expectation reserve → charge → save. Điều gì xảy ra nếu service charge trước reserve?

**Bài D — void method:** Ghi expectation cho `orders.save(order)` bằng `expectLastCall().once()`. `expectLastCall()` phải nằm ở đâu?

**Bài E — hết hàng:** Viết test chỉ record `inventory.reserve(...)` trả false. Vì sao một lời gọi `payments.charge(...)` ngoài dự kiến khiến test fail?

**Bài F — compensation:** Payment ném exception sau khi reserve. Ghi thứ tự `reserve → charge → release`. Tại sao không có expectation `orders.save(...)`?

**Bài G — nhiều control:** Ba strict mock được tạo độc lập có thể kiểm tra một chuỗi thứ tự xuyên cả ba không? Cách tạo đúng là gì?

**Bài H — Mockito:** Viết test tương đương dùng `InOrder` với ba mock. Khác biệt về thời điểm xác minh so với EasyMock strict control?

**Bài I — refactor:** Implementation đổi thứ tự hai lời gọi đọc cấu hình độc lập. Test strict fail. Bạn nên sửa implementation hay test? Giải thích theo hợp đồng.

**Bài J — concurrent:** Hai task chạy độc lập và gọi cùng collaborator. Vì sao không nên áp đặt thứ tự A trước B nếu hệ thống không cam kết?

**Bài K — nice mock:** Một method không có expectation trả `0`. Vì sao test business logic có thể vô tình pass sai nếu dùng nice mock?

**Bài L — lựa chọn framework:** Một test suite hiện tại dùng Mockito. Một test cần xác minh reserve trước charge. Vì sao `InOrder` có thể phù hợp hơn việc thêm EasyMock chỉ cho test đó?

### Gợi ý đáp án

| Bài | Điểm chính |
| --- | --- |
| A | Record expectation, replay, gọi code, verify |
| B | Không khóa thứ tự không có ý nghĩa, giảm brittleness |
| C | Strict control dùng chung phát hiện invocation lệch thứ tự |
| D | Ngay sau invocation void cần ghi expectation |
| E | Strict mock/control từ chối invocation ngoài expectation |
| F | Release là compensation; chưa thanh toán thì không lưu đơn |
| G | Không; tạo cả ba mock từ cùng `createStrictControl()` |
| H | Mockito verify theo thứ tự sau Act; EasyMock ràng buộc lúc replay |
| I | Giữ test linh hoạt nếu thứ tự không thuộc hợp đồng |
| J | Scheduler không bảo đảm total order; chờ completion và assert kết quả |
| K | Default value có thể che lời gọi ngoài dự kiến hoặc stub thiếu |
| L | Giữ một framework/lifecycle thống nhất, dùng `InOrder` trên mock Mockito |

## 21. Checklist trước khi kiểm chứng thứ tự

- [ ] Tôi đã xác định thứ tự lời gọi là **một phần của hợp đồng nghiệp vụ**.
- [ ] Nếu đổi thứ tự, có hậu quả quan sát được hoặc side effect sai.
- [ ] Tôi chỉ kiểm tra các tương tác quan trọng, không ghi mọi helper nội bộ.
- [ ] Tôi hiểu EasyMock record → replay → verify.
- [ ] Tôi chọn default, strict hoặc nice mock theo hành vi mong muốn.
- [ ] Nếu cần thứ tự xuyên nhiều collaborator, chúng được tạo từ cùng `createStrictControl()`.
- [ ] Tôi ghi expectation cho phương thức void ngay bằng `expectLastCall()`.
- [ ] Test kiểm tra cả kết quả hoặc trạng thái cần thiết, không chỉ thứ tự.
- [ ] Tôi không dùng nice mock để che lời gọi ngoài dự kiến.
- [ ] Nhánh lỗi/compensation có expectation theo trình tự có ý nghĩa.
- [ ] Tôi không áp đặt total order cho thao tác concurrent vốn không có cam kết.
- [ ] Với async, tôi chờ completion trước khi verify.
- [ ] Nếu suite đang dùng Mockito, tôi cân nhắc `InOrder` trước khi thêm EasyMock.
- [ ] Tôi không trộn mock EasyMock và Mockito trong cùng lifecycle.
- [ ] Test vẫn cho phép refactor các bước nội bộ không ảnh hưởng hợp đồng.

### Tài liệu tham khảo

- [EasyMock — User Guide](https://easymock.org/user-guide.html)
- [EasyMock — API IMocksControl](https://easymock.org/api/org.easymock/org/easymock/IMocksControl.html)
- [EasyMock — API EasyMock](https://easymock.org/api/org.easymock/org/easymock/EasyMock.html)
- [Mockito — InOrder verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/InOrder.html)
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** Hãy kiểm tra thứ tự khi nó bảo vệ một quy tắc có ý nghĩa, ví dụ **giữ hàng trước khi thu tiền**. EasyMock strict control ghi nhận expectation theo trình tự và kiểm tra trong replay; Mockito `InOrder` xác minh các invocation đã chọn sau khi chạy code. Nếu thứ tự không thuộc hợp đồng hoặc các thao tác được chạy đồng thời, hãy kiểm tra kết quả và quan hệ cần thiết thay vì khóa test vào một lịch thực thi tình cờ.
