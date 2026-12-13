# capture và getValue trong kiểm chứng tương tác

Trong chương **Thu thập tham số** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Khi đối tượng đang kiểm thử (SUT) **tự tạo một đối tượng rồi truyền cho collaborator**, test thường không giữ sẵn tham chiếu đến đối tượng đó. `ArgumentCaptor` giúp ghi nhận **tham số thực sự được truyền** khi kiểm chứng lời gọi; `capture()` đánh dấu vị trí cần thu thập, còn `getValue()` lấy đối tượng đã thu thập để viết assertion.

Ví dụ: `CheckoutService` tạo sự kiện `OrderConfirmed` sau khi cổng thanh toán báo thành công. Test cần biết sự kiện được gửi đi có đúng mã đơn hàng, mã giao dịch, số tiền và thời điểm hay không. Một giá trị trả về đúng chưa đủ chứng minh nội dung sự kiện gửi cho hệ thống khác là đúng. Đây là lúc `ArgumentCaptor` có ích.

Sau bài này, bạn sẽ có thể:

1. Đặt `captor.capture()` đúng trong lời gọi `verify(...)` và dùng `captor.getValue()` để kiểm tra nội dung tham số.
2. Hiểu quan hệ giữa `capture()`, số lần gọi được xác minh, `getValue()` và `getAllValues()`.
3. Tạo captor bằng `ArgumentCaptor.forClass(...)` hoặc `@Captor` với `MockitoExtension`.
4. Chọn giữa giá trị cụ thể, `argThat` và `ArgumentCaptor` dựa trên hợp đồng nghiệp vụ.
5. Tránh các lỗi thường gặp: đọc `getValue()` quá sớm, dùng captor trong stubbing khi không cần, kiểm tra quá nhiều chi tiết và hiểu nhầm tham chiếu mutable.

## 1. Khi nào cần thu thập đối số?

**SUT** là phần logic thật được kiểm thử. **Collaborator** là đối tượng SUT gọi đến, chẳng hạn repository, gateway hay event publisher. Trong unit test, collaborator có thể là mock, stub hoặc fake. Khi dùng Mockito, mock ghi nhận những lời gọi để `verify(...)` có thể xác nhận tương tác.

| Hành vi cần kiểm tra | Cách viết thường phù hợp | Lý do |
| --- | --- | --- |
| SUT gửi một chuỗi đã biết | `verify(mailer).sendWelcome("a@example.test")` | So sánh trực tiếp, đơn giản. |
| SUT gửi một `record` với mọi trường đều đã biết | `verify(publisher).publish(new Event(...))` | `record` có `equals` theo giá trị; không cần captor. |
| SUT tạo một sự kiện mới, test muốn xem riêng vài trường | `ArgumentCaptor<Event>` + `getValue()` | Dễ kiểm tra dữ liệu quan sát được. |
| Một điều kiện ngắn trên một đối số | `verify(publisher).publish(argThat(e -> ...))` | Predicate ngắn, gọn khi không cần đọc lại đối số. |
| SUT gửi nhiều sự kiện | `verify(..., times(n))` + `getAllValues()` | Kiểm tra đầy đủ chuỗi đối số. |

Captor **không phải một loại test double mới**. Nó là công cụ quan sát tương tác do mock ghi nhận, tương tự vai trò *test spy*. Mock vẫn được dùng để cô lập publisher; captor chỉ giúp test đọc giá trị thực được truyền tới publisher.

### Luồng cơ bản

```mermaid
flowchart LR
    A["Arrange<br/>Tạo SUT thật và mock"] --> B["Act<br/>SUT tạo sự kiện"]
    B --> C["Mock publisher<br/>Ghi nhận lời gọi"]
    C --> D["verify(...capture())<br/>Khớp lời gọi và bắt đối số"]
    D --> E["getValue()<br/>Lấy đối số đã bắt"]
    E --> F["assertEquals(...)<br/>Kiểm tra nội dung"]
```

**Điểm dễ nhầm:** `capture()` nằm trong **giai đoạn Assert**, khi test xác minh một tương tác đã xảy ra. Nó không tự chạy hành vi của SUT. Còn `getValue()` đọc kết quả **sau khi** lời gọi `verify(...capture())` thành công.

## 2. Ví dụ xuyên suốt: bắt sự kiện thanh toán thành công

Giả sử checkout phải kiểm tra tồn kho, thu tiền và xuất bản sự kiện xác nhận. Chúng ta muốn kiểm tra rằng **sự kiện được tạo từ dữ liệu giao dịch thật**, không chỉ kiểm tra rằng `publish` đã được gọi.

Mã sản xuất dùng Java 17. Để dễ đọc, các interface và record được trình bày cùng nhau; trong dự án thật có thể đặt vào các file riêng cùng package:

```java
import java.time.Clock;
import java.time.Instant;

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long totalVnd);
}

interface OrderEventPublisher {
    void publish(OrderConfirmed event);
}

record OrderConfirmed(
        String orderId,
        String transactionId,
        long totalVnd,
        Instant occurredAt) {}

record CheckoutResult(String transactionId, long totalVnd) {}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final OrderEventPublisher publisher;
    private final Clock clock;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            OrderEventPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.payment = payment;
        this.publisher = publisher;
        this.clock = clock;
    }

    CheckoutResult checkout(
            String orderId,
            String sku,
            int quantity,
            long unitPriceVnd) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        if (!stock.hasStock(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        long total = Math.multiplyExact((long) quantity, unitPriceVnd);
        String transactionId = payment.charge(orderId, total);
        publisher.publish(new OrderConfirmed(
                orderId, transactionId, total, Instant.now(clock)));
        return new CheckoutResult(transactionId, total);
    }
}
```

Trong ví dụ này:

- **SUT:** `CheckoutService` thật, gồm kiểm tra đầu vào và điều phối thanh toán.
- **Collaborator được thay bằng test double:** `StockGateway`, `PaymentGateway`, `OrderEventPublisher`.
- **Phụ thuộc dùng thật có thể kiểm soát:** `Clock.fixed(...)` giúp thời gian xác định. Không cần mock đồng hồ.
- **Giá trị cần capture:** `OrderConfirmed` do SUT **tạo mới**, bao gồm thông tin giao dịch và thời điểm.

Trong thực tế, phí thanh toán, tính nhất quán giao dịch và phát sự kiện đáng tin cậy có thể đòi hỏi transaction, outbox và cơ chế chống trùng; ví dụ chỉ tập trung vào việc thu thập và kiểm tra đối số tại ranh giới publisher.

## 3. `capture()` và `getValue()` qua một test hoàn chỉnh

Giả sử dự án có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Tạo `CheckoutServiceTest.java` cùng package với các kiểu trên:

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
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    private static final Instant FIXED_TIME =
            Instant.parse("2026-08-01T12:00:00Z");

    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock OrderEventPublisher publisher;

    // MockitoExtension khởi tạo captor cho từng test.
    @Captor ArgumentCaptor<OrderConfirmed> eventCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_TIME, ZoneOffset.UTC);
        sut = new CheckoutService(stock, payment, publisher, clock);
    }

    @Test
    void capturesPublishedEventAfterSuccessfulPayment() {
        // Arrange: stub các cổng I/O.
        when(stock.hasStock("SKU-1", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 140_000L)).thenReturn("TX-101");

        // Act: gọi SUT thật.
        CheckoutResult result =
                sut.checkout("ORD-1", "SKU-1", 2, 70_000L);

        // Assert: kết quả trả về và yêu cầu thu tiền.
        assertEquals(new CheckoutResult("TX-101", 140_000L), result);
        verify(payment).charge("ORD-1", 140_000L);

        // Verify xác nhận publish được gọi và capture bắt đối số thực.
        verify(publisher).publish(eventCaptor.capture());

        // Chỉ đọc sau khi verify/capture thành công.
        OrderConfirmed published = eventCaptor.getValue();
        assertEquals("ORD-1", published.orderId());
        assertEquals("TX-101", published.transactionId());
        assertEquals(140_000L, published.totalVnd());
        assertEquals(FIXED_TIME, published.occurredAt());
    }

    @Test
    void doesNotPublishEventWhenPaymentFails() {
        when(stock.hasStock("SKU-1", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 140_000L))
                .thenThrow(new IllegalStateException("Payment unavailable"));

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("ORD-1", "SKU-1", 2, 70_000L));

        // Không có sự kiện thành công để capture.
        verifyNoInteractions(publisher);
    }

    @Test
    void capturesEventsFromTwoCheckouts() {
        // Arrange
        when(stock.hasStock("SKU-1", 1)).thenReturn(true);
        when(stock.hasStock("SKU-2", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 70_000L)).thenReturn("TX-101");
        when(payment.charge("ORD-2", 140_000L)).thenReturn("TX-102");

        // Act
        sut.checkout("ORD-1", "SKU-1", 1, 70_000L);
        sut.checkout("ORD-2", "SKU-2", 2, 70_000L);

        // Assert: publisher nhận đúng hai lời gọi khớp.
        verify(publisher, times(2)).publish(eventCaptor.capture());

        // getAllValues trả danh sách đối số đã bắt theo thứ tự lời gọi.
        List<OrderConfirmed> events = eventCaptor.getAllValues();
        assertEquals(List.of(
                new OrderConfirmed("ORD-1", "TX-101", 70_000L, FIXED_TIME),
                new OrderConfirmed("ORD-2", "TX-102", 140_000L, FIXED_TIME)
        ), events);

        // getValue trả về đối số được capture gần nhất.
        assertEquals(events.get(1), eventCaptor.getValue());
    }
}
```

### Đọc tuần tự ca thành công

1. **`@Mock`:** tạo các collaborator thay thế; chúng ghi nhận lời gọi và không gọi cổng mạng thật.
2. **`@Captor`:** tạo `ArgumentCaptor<OrderConfirmed>` đúng kiểu cần quan sát. `MockitoExtension` đảm nhận khởi tạo annotation.
3. **`when(...).thenReturn(...)`:** cấu hình phản hồi để SUT đi đến nhánh thanh toán thành công.
4. **`sut.checkout(...)`:** chạy logic thật, bao gồm tạo `new OrderConfirmed(...)` và gọi `publisher.publish(...)`.
5. **`verify(publisher).publish(eventCaptor.capture())`:** yêu cầu Mockito tìm **đúng một** lời gọi `publish` khớp, đồng thời lưu đối số của lời gọi đó.
6. **`eventCaptor.getValue()`:** lấy đối tượng `OrderConfirmed` đã được truyền; các assertion kiểm tra thông tin nghiệp vụ bên trong.

Nếu publisher **không được gọi**, bước `verify` sẽ thất bại; test không nên cố gọi `getValue()` để thay thế việc xác minh tương tác. Nếu publisher bị gọi hai lần trong test chỉ dùng `verify(publisher)`, phép verify mặc định yêu cầu một lần và sẽ thất bại; khi hai lời gọi là hợp đồng, dùng `times(2)` như test thứ ba.

## 4. Cơ chế của `capture()` và `getValue()`

Điểm cốt lõi của hai phương thức:

| Phương thức | Dùng ở đâu? | Kết quả/ý nghĩa |
| --- | --- | --- |
| `captor.capture()` | Đối số trong `verify(mock).method(captor.capture())`. | Đăng ký một argument matcher để Mockito thu giá trị được truyền đến vị trí đó khi xác minh. |
| `captor.getValue()` | Sau khi `verify(...capture())` thành công. | Lấy **giá trị được bắt gần nhất** (trong nhiều lần bắt, là giá trị cuối). |
| `captor.getAllValues()` | Sau khi đã bắt một hoặc nhiều lời gọi. | Lấy danh sách các giá trị đã bắt, hữu ích khi method được gọi nhiều lần. |

Với một đối số kiểu tham chiếu như `OrderConfirmed`, `capture()` trả một giá trị đại diện phục vụ cú pháp Java; nó **không trả luôn sự kiện để test sử dụng**. Dữ liệu thật chỉ được đọc qua captor sau khi Mockito xử lý lời gọi verify.

### Nhiều lần gọi và `getAllValues()`

Vì `getValue()` chỉ lấy **đối số cuối cùng**, không nên dùng nó để kết luận rằng **tất cả** sự kiện đều đúng khi SUT có thể gọi nhiều lần:

```java
// Sau khi SUT đã gọi publisher.publish(...) hai lần:
verify(publisher, times(2)).publish(eventCaptor.capture());

List<OrderConfirmed> all = eventCaptor.getAllValues();
assertEquals(2, all.size());
assertEquals("ORD-1", all.get(0).orderId());
assertEquals("ORD-2", all.get(1).orderId());

// Chỉ sự kiện cuối, không đại diện cho tất cả:
assertEquals(all.get(1), eventCaptor.getValue());
```

Đây là **trích đoạn từ một test có hai lượt checkout**, không phải một test độc lập. Nếu mục tiêu là xác minh hai sự kiện khác nhau đã được phát mà không yêu cầu thứ tự, bạn có thể so sánh một tập giá trị (khi dữ liệu không trùng) hoặc lựa chọn assertion không phụ thuộc thứ tự. Với quy trình cần thứ tự, so sánh danh sách theo thứ tự như ví dụ hoàn chỉnh là phù hợp.

### Captor không phải một phép khẳng định nội dung

Chỉ có dòng:

```java
verify(publisher).publish(eventCaptor.capture());
```

thì ta mới biết `publish` được gọi đúng một lần với một đối số phù hợp về kiểu. Nó **chưa chứng minh** `orderId`, `transactionId` hay `totalVnd` đúng. Phải thêm `assertEquals`, `assertTrue` hoặc phép kiểm tra khác trên `getValue()`.

## 5. Hai cách tạo ArgumentCaptor

### Cách 1 — Tạo trực tiếp với `forClass`

Trong test không dùng annotation, ta có thể tạo captor ngay trước khi xác minh:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);
verify(publisher).publish(captor.capture());
OrderConfirmed event = captor.getValue();
assertEquals("ORD-1", event.orderId());
```

Đoạn mã đặt **trong phương thức test**, sau khi SUT đã chạy và publisher đã nhận một sự kiện. Cách này ít cấu hình, dễ theo dõi khi chỉ cần một captor trong một ca test.

### Cách 2 — Khai báo `@Captor`

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock OrderEventPublisher publisher;
    @Captor ArgumentCaptor<OrderConfirmed> eventCaptor;
    // ...
}
```

`@Captor` tiện nếu nhiều test của cùng một lớp sử dụng captor, hoặc kiểu generic dài. Annotation cần được khởi tạo, ví dụ bởi `MockitoExtension`. Nếu không dùng extension hoặc cơ chế khởi tạo Mockito tương đương, trường captor có thể vẫn là `null`. Đừng kết hợp `@Captor` và tạo lại thủ công một cách không cần thiết.

**Với generic:** `ArgumentCaptor<List<String>>` có thể được khai báo qua `@Captor` để tránh thao tác ép kiểu bất tiện khi dùng `forClass(List.class)`. Tuy nhiên, ở runtime Java có type erasure: captor không tự chứng minh rằng mọi phần tử của danh sách đều đúng kiểu hoặc đúng nội dung; test vẫn cần assert dữ liệu cụ thể.

## 6. Dùng captor khi nào, dùng `eq` hoặc `argThat` khi nào?

Một test tốt xác minh **hợp đồng có ý nghĩa**. Không phải mọi lời gọi đều cần ArgumentCaptor.

| Tình huống | Cách viết khuyến nghị | Vì sao |
| --- | --- | --- |
| Gửi đúng email đã biết | `verify(mailer).send("a@example.test")` | Giá trị đơn giản; captor dài dòng. |
| Gửi một `OrderConfirmed` có toàn bộ trường biết trước | `verify(publisher).publish(new OrderConfirmed(...))` | `record` so sánh theo giá trị. |
| SUT tạo sự kiện với nhiều trường cần kiểm tra riêng | `capture()` + `getValue()` | Assertion chi tiết, dễ đọc và dễ báo lỗi cụ thể. |
| Chỉ cần một predicate ngắn | `argThat(e -> e != null && e.totalVnd() > 0)` | Không cần tạo biến captor. |
| Nhiều sự kiện hoặc nhiều tham số có quan hệ | `capture()` + `getAllValues()` / nhiều captor | Quan sát đủ dữ liệu để kiểm tra thứ tự và quan hệ. |

Nếu mọi trường đều xác định như trong bài này, có thể viết:

```java
verify(publisher).publish(new OrderConfirmed(
        "ORD-1", "TX-101", 140_000L, FIXED_TIME));
```

Cú pháp gọn và bảo vệ đúng nội dung. Dùng captor có ý nghĩa hơn khi test cần diễn đạt chi tiết “mã giao dịch đến từ phản hồi cổng thanh toán” hoặc “thời điểm được lấy từ đồng hồ đã tiêm” với assertion riêng.

**Matcher quá rộng làm yếu test:** `verify(publisher).publish(any(OrderConfirmed.class))` chỉ xác nhận có một sự kiện kiểu thích hợp; nó không phát hiện gửi sai đơn, sai số tiền hoặc sai mã giao dịch. Nếu các trường đó thuộc hợp đồng, phải so sánh cụ thể bằng giá trị, `argThat` hoặc captor.

## 7. Captor với nhiều đối số và quy tắc matcher

Giả sử một giao diện có phương thức `audit.record(String orderId, OrderConfirmed event)`. Nếu capture đối số thứ hai, vì đã dùng matcher trong một lời gọi Mockito, **đối số thứ nhất cũng phải dùng matcher**:

```java
import static org.mockito.ArgumentMatchers.eq;

ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);

// ĐÚNG: cả hai tham số dùng matcher.
verify(audit).record(eq("ORD-1"), captor.capture());
assertEquals("TX-101", captor.getValue().transactionId());

// SAI: trộn literal với matcher trong cùng lời gọi.
// verify(audit).record("ORD-1", captor.capture());
```

Ví dụ giả định `audit` là mock được SUT gọi trước đó và có chữ ký `record(String, OrderConfirmed)`; nó minh họa quy tắc Mockito, không phải phần tiếp nối của `CheckoutService` đã định nghĩa.

Khi cần kiểm tra **quan hệ giữa hai tham số**, tạo hai captor cùng kiểu tham số tương ứng:

```java
// Giả định gateway.report(int quantity, long amountVnd)
// đã được SUT gọi một lần.
ArgumentCaptor<Integer> countCaptor =
        ArgumentCaptor.forClass(Integer.class);
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(gateway).report(countCaptor.capture(), amountCaptor.capture());
int quantity = countCaptor.getValue();
long amountVnd = amountCaptor.getValue();
assertEquals(quantity * 70_000L, amountVnd);
```

Đoạn này minh họa cách so sánh dữ liệu thực **giữa hai vị trí tham số**. Khi giá trị đã biết chính xác, một lời gọi `verify(gateway).report(2, 140_000L)` rõ và ngắn hơn.

## 8. Lỗi thường gặp khi dùng `capture` và `getValue`

### 8.1. Gọi `getValue()` trước khi capture

```java
ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);

// SAI: chưa có lời gọi verify(... captor.capture()) thành công.
// OrderConfirmed event = captor.getValue();

verify(publisher).publish(captor.capture());
OrderConfirmed event = captor.getValue(); // ĐÚNG
```

Khi chưa có giá trị được bắt, `getValue()` không có dữ liệu hợp lệ để trả và có thể ném exception do Mockito cung cấp. Luôn xác minh lời gọi trước rồi mới đọc dữ liệu.

### 8.2. Capture trong stubbing khi mục tiêu là kiểm tra dữ liệu đầu ra

Mockito có thể cho phép dùng captor trong một số tình huống stubbing, nhưng cách dùng được khuyến nghị là **capture trong verification**:

```java
// Phần Arrange: stub phản hồi cần thiết.
when(payment.charge("ORD-1", 140_000L)).thenReturn("TX-101");

// Phần Act:
sut.checkout("ORD-1", "SKU-1", 2, 70_000L);

// Phần Assert: capture trong verify, rồi kiểm tra nội dung.
verify(publisher).publish(eventCaptor.capture());
assertEquals("TX-101", eventCaptor.getValue().transactionId());
```

Đoạn này giả định `stock.hasStock("SKU-1", 2)` đã được stub trả `true` để SUT chạy tới thanh toán. Đặt captor tại Assert giúp lỗi được phát hiện đúng chỗ: nếu publisher không được gọi, `verify` fail rõ ràng thay vì làm test thiếu dữ liệu khó hiểu.

### 8.3. Không phân biệt một lời gọi với nhiều lời gọi

`verify(publisher).publish(captor.capture())` mặc định yêu cầu một lời gọi khớp. Khi hai sự kiện là hành vi hợp lệ, dùng `times(2)` và `getAllValues()`. `getValue()` chỉ trả giá trị cuối, nên có thể bỏ lọt lỗi ở các sự kiện trước đó nếu test chỉ kiểm tra nó.

Ngược lại, đừng dùng `times(2)` chỉ vì hiện tại implementation chia hai bước. Số lượng sự kiện phải được xác định bởi hợp đồng nghiệp vụ.

### 8.4. Hiểu nhầm mutable object được capture là ảnh chụp tại thời điểm gọi

Captor lưu **tham chiếu tới đối số** được truyền, không tự tạo bản sao bất biến (*snapshot*) tại thời điểm lời gọi. Nếu SUT truyền một `ArrayList` rồi sửa nó sau lời gọi, giá trị quan sát qua captor có thể phản ánh **trạng thái sau khi sửa**, không phải trạng thái ban đầu lúc gọi.

Vì vậy, ưu tiên các kiểu dữ liệu bất biến (`record` với thành phần bất biến, immutable DTO) tại ranh giới sự kiện. Nếu hợp đồng cần chứng minh chính xác snapshot tại thời điểm phát, hãy thiết kế publisher/fake ghi lại bản sao dữ liệu ngay khi nhận lời gọi, hoặc dùng đối tượng sự kiện bất biến.

### 8.5. Capture quá nhiều chi tiết không thuộc hợp đồng

Một sự kiện có thể chứa trace ID, timestamp kỹ thuật, metadata hoặc thứ tự trường nội bộ. Test không nên assert mọi trường chỉ vì captor cho phép đọc chúng. Hãy kiểm tra các thuộc tính có ý nghĩa: đúng đơn, đúng giao dịch, đúng số tiền; chỉ kiểm tra timestamp khi quy tắc nghiệp vụ yêu cầu.

### 8.6. Dùng captor để chứng minh tác dụng phụ bên ngoài đã hoàn tất

`verify(publisher).publish(captor.capture())` chứng minh SUT **đã yêu cầu** publisher xử lý đối số phù hợp. Nó không chứng minh broker đã giao sự kiện, consumer đã xử lý hay database đã commit. Những cam kết đó cần integration test hoặc contract test ở ranh giới hệ thống thật.

## 9. Thực hành: mở rộng assertion mà không làm test dễ vỡ

Khi viết một bài test cho tương tác, hãy hỏi tuần tự:

1. **Hợp đồng là gì?** Ví dụ: “Sau thanh toán thành công phải phát một sự kiện với đúng mã giao dịch và số tiền”.
2. **SUT thật là ai, collaborator nào cần mock?** `CheckoutService` là SUT; `OrderEventPublisher` là mock.
3. **Giá trị có sẵn và so sánh trực tiếp được không?** Nếu có, `verify` với đối tượng cụ thể có thể đủ.
4. **Cần xem nội dung do SUT tự tạo không?** Dùng `ArgumentCaptor` và `capture` trong `verify`.
5. **Đã có đúng số lời gọi chưa?** Số lần verify phải dựa trên hợp đồng, không đếm từng bước nội bộ một cách máy móc.
6. **Đã assert dữ liệu quan trọng chưa?** Gọi `getValue` hoặc `getAllValues` và kiểm tra những trường liên quan.
7. **Nếu refactor cách tạo sự kiện mà kết quả vẫn đúng, test có còn pass không?** Tránh ràng buộc vào helper, constructor cụ thể hay metadata không quan trọng.

## 10. Bài tập tự kiểm tra

**Bài 1.** SUT gọi `publisher.publish(new OrderConfirmed(...))` một lần. Viết đoạn verify để lấy sự kiện thực và kiểm tra `orderId()`.

**Gợi ý:**

```java
ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);
verify(publisher).publish(captor.capture());
assertEquals("ORD-1", captor.getValue().orderId());
```

**Bài 2.** Test gọi `captor.getValue()` ngay sau khi tạo captor, trước khi chạy SUT. Vấn đề ở đâu?

**Đáp án:** Chưa có đối số nào được capture. Phải chạy SUT, xác minh lời gọi bằng `verify(... captor.capture())`, rồi mới `getValue()`.

**Bài 3.** Publisher được gọi ba lần. `getValue()` trả lại gì và làm sao kiểm tra cả ba giá trị?

**Đáp án:** Khi đã verify và capture đúng ba lời gọi (ví dụ `verify(publisher, times(3)).publish(captor.capture())`), `getValue()` lấy đối số cuối cùng. Dùng `getAllValues()` để kiểm tra danh sách cả ba.

**Bài 4.** Một `record OrderConfirmed` có tất cả trường xác định trước và `equals` theo giá trị. Có bắt buộc dùng captor không?

**Đáp án:** Không. `verify(publisher).publish(new OrderConfirmed(...))` có thể rõ hơn. Captor hữu ích khi cần xem trường riêng hoặc so sánh quan hệ dữ liệu do SUT tạo.

**Bài 5.** Vì sao `verify(audit).record("ORD-1", captor.capture())` không đúng theo quy tắc matcher của Mockito?

**Đáp án:** Lời gọi trộn literal với matcher. Dùng `verify(audit).record(eq("ORD-1"), captor.capture())`.

**Bài 6.** SUT gửi một `List` mutable cho publisher rồi thêm phần tử sau khi gửi. Captor có bảo đảm thấy danh sách đúng tại thời điểm gọi không?

**Đáp án:** Không. Captor giữ tham chiếu tới cùng đối tượng; nếu nó bị sửa, dữ liệu quan sát sau có thể thay đổi. Dùng dữ liệu bất biến hoặc fake lưu bản sao khi được gọi nếu cần chứng minh snapshot.

## Ghi nhớ

**`capture()` dùng để thu đối số thực của lời gọi đã được `verify`; `getValue()` đọc đối số đã bắt gần nhất; `getAllValues()` giúp xem nhiều đối số.** Hãy đặt captor trong giai đoạn Assert, xác minh đúng số tương tác và kiểm tra những trường thuộc hợp đồng nghiệp vụ. Khi giá trị đơn giản hoặc có thể so sánh trực tiếp, không cần captor. Sử dụng `ArgumentCaptor` có chủ đích sẽ giúp unit test Mockito phát hiện dữ liệu gửi sai mà vẫn bền khi refactor.
