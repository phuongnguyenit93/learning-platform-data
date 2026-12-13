# Ví dụ xuyên suốt: kiểm thử dịch vụ đặt hàng có nhiều phụ thuộc

## 1. Bài toán và mục tiêu

Giả sử một ứng dụng Java có chức năng **đặt hàng**. Phương thức đặt hàng trông đơn giản ở phía người dùng, nhưng bên trong phải phối hợp nhiều hệ thống: tra giá, giữ tồn kho, thu tiền, lưu đơn và gửi xác nhận. Nếu unit test gọi trực tiếp cơ sở dữ liệu, cổng thanh toán và dịch vụ gửi thông báo, một lỗi mạng hoặc dữ liệu môi trường có thể làm bài test thất bại dù logic đặt hàng vẫn đúng.

Bài này sử dụng một ví dụ duy nhất để thực hành **test double** và **Mockito**. Sau khi học, bạn có thể:

- Xác định ranh giới của một unit test đối với dịch vụ điều phối nhiều phụ thuộc.
- Chọn mock, stub, fake hoặc spy theo mục đích kiểm thử.
- Dùng Mockito để **stub** đầu ra, **verify** tương tác, viết **argument matcher** và bắt đối số bằng **ArgumentCaptor**.
- Kiểm tra cả kết quả trả về lẫn các tác động quan trọng: đã lưu đơn, đã gửi xác nhận, hoặc đã trả lại tồn kho khi thanh toán bị từ chối.
- Nhận diện kiểu kiểm thử phụ thuộc quá mức vào chi tiết triển khai và dễ hỏng khi refactor.

Phạm vi kỹ thuật: **Java 17 trở lên** (sử dụng record), **JUnit Jupiter (JUnit 5)** và **Mockito** với phần tích hợp **mockito-junit-jupiter**. Những đoạn mã Java dưới đây dùng cùng một package; để dễ đọc, ví dụ không khai báo package.

## 2. Xác định ranh giới của bài kiểm thử

Đối tượng cần kiểm thử (system under test, **SUT**) là **OrderService**. Những thành phần được gọi từ dịch vụ là các *port* hoặc interface:

| Phụ thuộc | Trách nhiệm | Cách cô lập trong unit test |
| --- | --- | --- |
| PriceCatalog | Trả giá một đơn vị sản phẩm | Stub giá để phép tính xác định |
| InventoryGateway | Giữ và trả lại số lượng tồn kho | Stub kết quả giữ hàng; verify lệnh trả hàng khi cần |
| PaymentGateway | Thu tiền khách hàng, trả mã giao dịch | Stub thanh toán thành công hoặc ném ngoại lệ |
| OrderRepository | Lưu đơn hàng | Verify dữ liệu đã truyền vào, hoặc dùng fake in-memory |
| ConfirmationSender | Gửi xác nhận đặt hàng | Verify một thông báo có ý nghĩa nghiệp vụ đã được yêu cầu |
| OrderIdGenerator | Tạo mã đơn | Stub mã cố định để assertion ổn định |

Quy tắc nghiệp vụ của ví dụ:

1. Mã khách, mã sản phẩm phải có nội dung và số lượng phải lớn hơn 0. Yêu cầu sai bị từ chối trước khi gọi phụ thuộc.
2. Dịch vụ tra đơn giá, tính **thành tiền = đơn giá × số lượng**, rồi yêu cầu giữ kho.
3. Nếu không giữ được kho, phát sinh **OutOfStockException**, không thu tiền, không lưu đơn và không gửi thông báo.
4. Nếu giữ kho thành công, dịch vụ thu tiền. Nếu cổng thanh toán báo **PaymentDeclinedException**, dịch vụ trả lại đúng số lượng đã giữ và dừng.
5. Nếu thanh toán thành công, dịch vụ tạo mã đơn, lưu thông tin thanh toán và yêu cầu gửi xác nhận; sau đó trả lại **OrderReceipt**.

~~~mermaid
flowchart TD
    A["Nhận OrderRequest"] --> B{"Dữ liệu hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["Tra giá, tính tổng tiền"]
    D --> E{"Giữ kho thành công?"}
    E -- "Không" --> F["OutOfStockException"]
    E -- "Có" --> G["Thu tiền"]
    G --> H{"Thanh toán bị từ chối?"}
    H -- "Có" --> I["Trả tồn kho đã giữ"]
    I --> J["Ném lại PaymentDeclinedException"]
    H -- "Không" --> K["Tạo mã và lưu đơn"]
    K --> L["Yêu cầu gửi xác nhận"]
    L --> M["Trả OrderReceipt"]
~~~

**Ranh giới quan trọng:** đây là unit test cho logic điều phối của OrderService, không phải bài kiểm thử tích hợp hệ thống kho, thanh toán hoặc email. Những hợp đồng thật với HTTP, DB và hệ thống message cần được xác minh riêng bằng integration/contract test.

## 3. Mã dịch vụ làm đối tượng kiểm thử

Trong file **OrderService.java**, các interface mô tả các hành vi dịch vụ cần dùng. Constructor injection giúp test truyền vào các double một cách tường minh, không phải dựng máy chủ hay cơ sở dữ liệu.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final PriceCatalog prices;
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final ConfirmationSender confirmations;
    private final OrderIdGenerator ids;

    public OrderService(
            PriceCatalog prices,
            InventoryGateway inventory,
            PaymentGateway payments,
            OrderRepository orders,
            ConfirmationSender confirmations,
            OrderIdGenerator ids) {
        this.prices = Objects.requireNonNull(prices);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.confirmations = Objects.requireNonNull(confirmations);
        this.ids = Objects.requireNonNull(ids);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");
        if (request.customerId() == null || request.customerId().isBlank()
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()), "Unit price is required");
        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        if (!inventory.reserve(request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        final String paymentId;
        try {
            paymentId = payments.charge(request.customerId(), total);
        } catch (PaymentDeclinedException ex) {
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        String orderId = ids.nextId();
        Order order = new Order(
                orderId, request.customerId(), request.sku(),
                request.quantity(), total, paymentId);
        orders.save(order);
        confirmations.send(request.customerId(), orderId, total);

        return new OrderReceipt(orderId, total);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(String orderId, BigDecimal total) {}

record Order(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

interface ConfirmationSender {
    void send(String customerId, String orderId, BigDecimal total);
}

interface OrderIdGenerator {
    String nextId();
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

**Giới hạn có chủ đích của mô hình:** ví dụ chỉ xử lý bù trừ cho trường hợp thanh toán *bị từ chối* như yêu cầu nghiệp vụ đã đặt ra. Trong hệ thống thực, lỗi mạng không rõ thanh toán đã thu tiền hay chưa, lỗi lưu DB sau khi thu tiền và lỗi gửi xác nhận cần thiết kế trạng thái, idempotency, cơ chế hoàn tiền/đối soát hoặc transactional outbox. Không dùng đoạn mã đơn giản này làm quy trình thanh toán production nếu chưa xử lý các tình huống đó.

## 4. Kiểm thử toàn bộ các nhánh quan trọng bằng JUnit 5 và Mockito

Tạo file **OrderServiceTest.java** trong cùng package. Với **@ExtendWith(MockitoExtension.class)**, Mockito quản lý các mock theo từng test, đồng thời phát hiện nhiều stub không được sử dụng. Hàm **@BeforeEach** chỉ tạo SUT; mỗi test tự khai báo dữ liệu cần cho nhánh của mình.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock PriceCatalog prices;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderRepository orders;
    @Mock ConfirmationSender confirmations;
    @Mock OrderIdGenerator ids;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
                prices, inventory, payments, orders, confirmations, ids);
    }

    @Test
    void savesAndConfirmsOrderWhenPaymentSucceeds() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
        when(payments.charge("cust-01", money("240.00")))
                .thenReturn("pay-001");
        when(ids.nextId()).thenReturn("ord-001");

        OrderReceipt receipt = service.place(request);

        assertEquals(
                new OrderReceipt("ord-001", money("240.00")),
                receipt);

        ArgumentCaptor<Order> saved = ArgumentCaptor.forClass(Order.class);
        verify(orders).save(saved.capture());

        assertAll(
                () -> assertEquals("ord-001", saved.getValue().orderId()),
                () -> assertEquals("cust-01", saved.getValue().customerId()),
                () -> assertEquals("SKU-BOOK", saved.getValue().sku()),
                () -> assertEquals(2, saved.getValue().quantity()),
                () -> assertEquals(money("240.00"), saved.getValue().total()),
                () -> assertEquals("pay-001", saved.getValue().paymentId()));

        verify(confirmations).send(
                "cust-01", "ord-001", money("240.00"));
    }

    @Test
    void doesNotChargeOrPersistWhenStockIsUnavailable() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(false);

        assertThrows(OutOfStockException.class,
                () -> service.place(request));

        verify(inventory).reserve("SKU-BOOK", 2);
        verifyNoInteractions(payments, orders, confirmations, ids);
    }

    @Test
    void releasesReservedStockWhenPaymentIsDeclined() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
        when(payments.charge("cust-01", money("240.00")))
                .thenThrow(new PaymentDeclinedException("Declined"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.place(request));

        verify(inventory).release("SKU-BOOK", 2);
        verifyNoInteractions(orders, confirmations, ids);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingDependencies() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 0);

        assertThrows(IllegalArgumentException.class,
                () -> service.place(request));

        verifyNoInteractions(
                prices, inventory, payments, orders, confirmations, ids);
    }

    private static BigDecimal money(String value) {
        return new BigDecimal(value);
    }
}
~~~

Đọc kết quả kiểm thử theo ba câu hỏi:

- **Kết quả nghiệp vụ đúng chưa?** Khi đặt thành công, receipt chứa mã đơn và tổng tiền đã tính; khi lỗi, loại ngoại lệ đúng.
- **Trạng thái/tác động quan trọng đúng chưa?** Đơn được lưu với SKU, số lượng, mã thanh toán; xác nhận dùng đúng mã đơn.
- **Trong nhánh lỗi, có thực hiện điều bị cấm không?** Hết hàng thì không thu tiền; bị từ chối thanh toán thì trả kho và không lưu đơn.

Các assertion này phản ánh *hợp đồng nghiệp vụ*. Test không cố kiểm tra từng dòng lệnh, mọi phương thức getter hay thứ tự tất cả tương tác.

## 5. Phân biệt mock, stub, fake và spy ngay trên ví dụ

**Test double** là tên chung cho đối tượng thay thế một cộng tác viên thật trong test. Các thuật ngữ mô tả *vai trò* kiểm thử, không nhất thiết là bốn API tách biệt:

| Loại | Trong ví dụ đặt hàng | Dùng khi nào |
| --- | --- | --- |
| **Stub** | PriceCatalog trả giá 120.00; InventoryGateway trả true | Chỉ cần dữ liệu/phản hồi được kiểm soát để chạy một nhánh |
| **Mock** | OrderRepository được verify đã nhận lệnh save; ConfirmationSender được verify đã nhận yêu cầu gửi | Tương tác với cộng tác viên là phần quan trọng của hợp đồng |
| **Fake** | Repository lưu đơn trong một Map ở bộ nhớ | Muốn dùng triển khai đơn giản nhưng có trạng thái thật, đọc lại được |
| **Spy** | Bọc fake repository và vừa chạy hành vi thật vừa theo dõi lời gọi | Có lý do cụ thể để giữ hành vi thật và quan sát tương tác |

Trong Mockito, **mock(PriceCatalog.class)** có thể được dùng như *stub* thông qua **when(...).thenReturn(...)**. Ngược lại, một mock của OrderRepository trở thành công cụ kiểm tra tương tác khi dùng **verify(...)**. Không nên hiểu tên hàm **mock()** như lời khẳng định mọi bài test đều bắt buộc verify.

Một fake lưu đơn hoàn toàn trong RAM có thể được viết như sau:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.orderId(), order);
    }

    Order findById(String orderId) {
        return saved.get(orderId);
    }
}
~~~

Khi thay **orders** bằng **new InMemoryOrderRepository()** lúc dựng OrderService, test có thể đọc lại bản ghi bằng **findById(...)** thay cho **verify(save(...))**. Fake thường hữu ích nếu muốn kiểm tra trạng thái mà không gắn test với từng lời gọi. Tuy nhiên fake phải duy trì hành vi phù hợp với hợp đồng thực tế; Map đơn giản ở trên không tự mô phỏng transaction, khóa đồng thời hay ràng buộc dữ liệu DB.

Ví dụ ngắn về spy (dùng class fake vừa định nghĩa):

~~~java
InMemoryOrderRepository repositorySpy =
        spy(new InMemoryOrderRepository());

Order order = new Order(
        "ord-001", "cust-01", "SKU-BOOK", 2,
        new BigDecimal("240.00"), "pay-001");

repositorySpy.save(order);  // Vẫn chạy triển khai thật.
assertEquals(order, repositorySpy.findById("ord-001"));
verify(repositorySpy).save(order);
~~~

**Lưu ý với spy:** biểu thức **when(spy.someMethod()).thenReturn(...)** có thể gọi phương thức thật ngay lúc thiết lập stub. Nếu việc đó có tác dụng phụ hoặc gây lỗi, dùng mẫu **doReturn(value).when(spy).someMethod()**. Không chọn spy theo thói quen; mock hoặc fake thuần thường dễ hiểu hơn.

## 6. Stubbing và argument matcher: vừa đủ cụ thể

Stubbing định nghĩa phản hồi của phụ thuộc trong một kịch bản:

~~~java
when(prices.unitPrice("SKU-BOOK")).thenReturn(
        new BigDecimal("120.00"));
when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
when(payments.charge("cust-01", new BigDecimal("240.00")))
        .thenThrow(new PaymentDeclinedException("Declined"));
~~~

Ở ví dụ trên, **when(...).thenThrow(...)** mô phỏng lỗi thanh toán mà không cần tài khoản ngân hàng thử nghiệm. Chỉ stub những lời gọi nhánh đang chạy cần đến; nếu chuẩn bị sẵn mọi stub cho mọi test, Mockito strict stubbing có thể báo stub không được dùng, và test cũng trở nên khó đọc.

Khi đầu vào có phần cần kiểm tra theo điều kiện, dùng **argument matcher**:

~~~java
when(payments.charge(
        eq("cust-01"),
        argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("240.00")) == 0)))
        .thenReturn("pay-001");
~~~

Đoạn này chấp nhận tổng tiền có giá trị số là 240 dù BigDecimal khác scale (ví dụ 240.0 và 240.00). Cần phân biệt: **BigDecimal.equals** so cả giá trị và scale; **BigDecimal.compareTo** so giá trị số. Chọn cách so phù hợp yêu cầu nghiệp vụ về tiền tệ và làm tròn.

Nguyên tắc quan trọng:

- Khi đã dùng matcher cho một tham số của cùng lời gọi, các tham số còn lại cũng cần matcher: **eq("cust-01")** đi cùng **argThat(...)**. Trộn matcher với giá trị thô trong cùng lời gọi thường gây **InvalidUseOfMatchersException**.
- **any()**, **anyInt()**, **anyString()** không cùng ý nghĩa; matcher dạng typed có quy tắc với null. Dùng **isNull()** hoặc **nullable(...)** khi null là trường hợp cần cho phép.
- Tránh matcher rộng như **any()** nếu chính giá trị SKU, số lượng hoặc tổng tiền là điều test cần phát hiện sai. Matcher rộng quá có thể che lỗi truyền nhầm đối số.
- Với phương thức **void**, có thể dùng **doThrow(exception).when(gateway).method(...)** để giả lập lỗi; không viết **when(voidCall)**.

## 7. Verify và ArgumentCaptor: kiểm tra hợp đồng, tránh kiểm tra cách cài đặt

**verify(...)** trả lời câu hỏi: cộng tác viên có được yêu cầu thực hiện tác động quan trọng không? Trong nhánh từ chối thanh toán, điều cần bảo đảm là dịch vụ gửi yêu cầu trả kho:

~~~java
verify(inventory).release("SKU-BOOK", 2);
verifyNoInteractions(orders, confirmations, ids);
~~~

Trong nhánh thành công, **ArgumentCaptor<Order>** thu thập **đối tượng thực tế** đã truyền vào repository để test kiểm tra các trường quan trọng. Điều này đặc biệt có ích khi SUT tự dựng một đối tượng **Order**, nên test không giữ sẵn tham chiếu để so sánh.

~~~java
ArgumentCaptor<Order> orderCaptor = ArgumentCaptor.forClass(Order.class);
verify(orders).save(orderCaptor.capture());

Order persisted = orderCaptor.getValue();
assertEquals("SKU-BOOK", persisted.sku());
assertEquals(2, persisted.quantity());
assertEquals("pay-001", persisted.paymentId());
~~~

Nên dùng captor ở bước **verify** sau khi chạy SUT. Đừng lạm dụng captor để định nghĩa stubbing nếu điều đó làm test khó đọc. Với điều kiện nhỏ, **eq(...)** hoặc **argThat(...)** thường đủ; khi cần kiểm tra nhiều trường của một bản ghi được tạo bên trong dịch vụ, captor giúp assertion rõ ràng hơn.

Phân biệt ba cấp kiểm tra tương tác:

| Phát biểu | Ví dụ | Đánh giá |
| --- | --- | --- |
| Hợp đồng nghiệp vụ | Khi thanh toán bị từ chối phải **release** đúng SKU và số lượng | Nên verify |
| Dữ liệu chuyển qua ranh giới | Repository nhận đúng **Order** với paymentId và total | Captor rất phù hợp |
| Chi tiết triển khai | PriceCatalog phải được gọi chính xác một lần và phải xảy ra trước mọi lời gọi khác | Chỉ kiểm tra nếu thứ tự/số lần là yêu cầu thật |

Mặc định **verify(mock).method(...)** đã kiểm tra số lần gọi là một. **verify(mock, never())** và **verifyNoInteractions(...)** có giá trị khi thể hiện hành động *không được phép*; không nên rải **verifyNoMoreInteractions(...)** vào mọi test, vì một lần bổ sung log, metric hoặc một bước nội bộ hợp lệ có thể làm test vỡ không cần thiết.

Nếu thứ tự là hợp đồng thật (chẳng hạn hệ thống **phải** giữ hàng trước khi thu tiền), Mockito hỗ trợ **InOrder**. Chỉ thêm assertion về thứ tự khi thay đổi thứ tự sẽ tạo lỗi nghiệp vụ:

~~~java
org.mockito.InOrder order = inOrder(inventory, payments);
order.verify(inventory).reserve("SKU-BOOK", 2);
order.verify(payments).charge(
        "cust-01", new BigDecimal("240.00"));
~~~

## 8. Những lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Receipt trả về null hoặc phát sinh NPE | Mock trả giá trị mặc định khi không có stub phù hợp | Stub đúng đối số cho nhánh đang chạy; kiểm tra matcher/scale |
| Test báo UnnecessaryStubbingException | Stub đặt trong setup chung nhưng vài test không dùng | Đưa stubbing vào từng test; tránh dùng lenient để che thiết kế thiếu rõ ràng |
| InvalidUseOfMatchersException | Trộn matcher với đối số thô trong một lời gọi | Bọc đối số cố định bằng eq(...) |
| Test thành công dù truyền sai SKU hoặc số lượng | Dùng anyString()/anyInt() quá rộng | Dùng đối số chính xác hoặc captor/assertion nghiệp vụ |
| Verify thất bại khi refactor dù chức năng đúng | Kiểm tra thứ tự, số lần hoặc lời gọi nội bộ không thuộc hợp đồng | Ưu tiên kết quả và tác động quan trọng; bỏ assertion thừa |
| Spy thực thi ngoài ý muốn khi stub | when(spy.method()) gọi code thật | Dùng doReturn/doThrow cho spy khi cần |
| Test không ổn định theo dữ liệu/mạng/thời gian | Unit test gọi DB, HTTP, hệ thống gửi thông báo hay mã ngẫu nhiên thật | Đưa phụ thuộc qua interface và dùng double có dữ liệu xác định |

Một tín hiệu thiết kế cần chú ý: nếu test phải stub hàng chục lời gọi liên tiếp để đặt được một đơn, dịch vụ có thể đang gánh quá nhiều trách nhiệm. Khi đó cân nhắc tách logic tính tiền thành đối tượng thuần, giảm số phụ thuộc, và kiểm tra tương tác chỉ tại các ranh giới có tác động bên ngoài. Mục tiêu là test phản ánh hành vi người dùng và quy tắc nghiệp vụ, không trói chặt vào cấu trúc hiện tại của từng hàm.

## 9. Bài tập củng cố trên cùng kịch bản

1. Viết thêm test **rejectsBlankSku** và kiểm tra không có phụ thuộc nào được gọi.
2. Viết một test cho đơn có số lượng 3, đơn giá 19.90; kiểm tra tổng là **59.70** và OrderRepository nhận số lượng 3.
3. Chỉnh code thử bỏ lệnh **inventory.release(...)** trong nhánh thanh toán bị từ chối. Xác định assertion nào thất bại và vì sao đó là lỗi nghiệp vụ.
4. Thử thay OrderRepository mock bằng **InMemoryOrderRepository**. So sánh test đọc trạng thái lưu trữ với test dùng **ArgumentCaptor**.
5. Thử thêm một lần gọi kiểm tra nội bộ không làm đổi hành vi. Xác định assertion nào vẫn nên đúng và assertion nào về số lần/thứ tự có thể quá chặt.
6. Thảo luận thiết kế xử lý khi thanh toán đã thành công nhưng **orders.save(...)** thất bại: cần trạng thái, bù trừ và kiểm thử cấp nào để tránh thất lạc tiền hoặc đơn?

**Tự kiểm tra kiến thức:** bạn có thể giải thích tại sao PriceCatalog được **stub**, OrderRepository được **verify** hoặc thay bằng **fake**, tại sao PaymentGateway có thể **thenThrow**, và tại sao ArgumentCaptor kiểm tra được dữ liệu Order được dựng bên trong SUT. Nếu câu trả lời luôn gắn với một quy tắc nghiệp vụ cụ thể, test sẽ có ích và ít dễ vỡ hơn khi refactor.
