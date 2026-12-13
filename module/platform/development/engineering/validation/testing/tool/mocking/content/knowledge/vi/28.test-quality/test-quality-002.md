# Dùng assertion để xác nhận hành vi nghiệp vụ trước khi đếm lời gọi

> **Chương:** Chất lượng bài kiểm thử. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học hướng dẫn viết unit test Java theo hướng **xác nhận kết quả và hành vi nghiệp vụ trước**, sau đó mới kiểm tra những tương tác bên ngoài thật sự thuộc contract. Người học sẽ phân biệt assertion về output/state/exception với Mockito verification, biết khi nào số lần gọi là điều kiện quan trọng (ví dụ không được thu tiền hai lần), khi nào chỉ là chi tiết triển khai dễ đổi, và tránh biến test thành bản ghi từng dòng code của SUT.

## 1. Vì sao nên bắt đầu bằng hành vi nghiệp vụ?

Một unit test tốt trả lời câu hỏi: **khi nhận đầu vào này, hệ thống phải tạo ra kết quả hoặc thay đổi có ý nghĩa gì?**

Ví dụ, khi khách hàng thanh toán một đơn hàng, điều người dùng và hệ thống quan tâm là:

- Tổng tiền bị tính đúng.
- Giao dịch thành công tạo đúng đơn hàng.
- Đơn hàng được lưu với mã giao dịch tương ứng.
- Khi thanh toán bị từ chối, không có đơn hàng được ghi nhận như đã thanh toán.
- Một yêu cầu không hợp lệ không tạo ra side effect.

Các câu hỏi này mô tả **hành vi quan sát được**. Chúng không phụ thuộc service gọi bao nhiêu helper, đọc cấu hình trước hay sau, hay dùng cache nội bộ.

Ngược lại, một test chỉ đếm mọi lời gọi có thể khóa chặt cấu trúc hiện tại:

```java
verify(repository, times(1)).findById("ORD-1");
verify(repository, times(1)).existsById("ORD-1");
verify(repository, times(1)).save(order);
verifyNoMoreInteractions(repository);
```

Nếu code được refactor để dùng một truy vấn khác, cache hoặc một phương thức repository gộp, test có thể fail dù kết quả nghiệp vụ không thay đổi. Test khi ấy đang bảo vệ **cách viết code** thay vì bảo vệ contract.

Một thứ tự tư duy hữu ích:

1. Xác định kết quả, trạng thái hoặc ngoại lệ mà người dùng/hệ thống quan sát được.
2. Gọi SUT thật với dữ liệu đại diện.
3. Dùng JUnit assertion để xác nhận kết quả nghiệp vụ.
4. Chỉ sau đó xác minh các side effect hoặc interaction có ý nghĩa ở ranh giới collaborator.
5. Chỉ đếm số lần khi **số lần tự nó là một phần của contract**.

Không có nghĩa mọi test phải có cả assertion và verify. Nếu kết quả trả về đã đủ chứng minh hành vi, assertion có thể là tất cả những gì cần. Nếu hành vi là gửi email, thu tiền hoặc phát sự kiện, cần kiểm tra side effect ở boundary tương ứng.

## 2. Assertion và verification bảo vệ hai điều khác nhau

JUnit assertion và Mockito verification có thể xuất hiện trong cùng một test, nhưng chúng không thay thế nhau.

| Cơ chế | Câu hỏi | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| **Assertion trên output** | SUT trả về kết quả gì? | `assertEquals(expected, actual)` | Một side effect bên ngoài đã thực sự được yêu cầu. |
| **Assertion trên state** | Trạng thái quan sát được sau hành động là gì? | `assertEquals(2, cart.items().size())` | Mọi interaction nội bộ đã xảy ra bao nhiêu lần. |
| **Assertion trên exception** | Đầu vào/lỗi này phải tạo ngoại lệ nào? | `assertThrows(PaymentDeclinedException.class, ...)` | Một collaborator cụ thể đã nhận lời gọi nào, trừ khi có kiểm tra riêng. |
| **Mockito verification** | SUT đã gửi interaction nào đến mock? | `verify(gateway).charge(customer, amount)` | Database thật đã commit hoặc hệ thống ngoài đã xử lý thành công. |
| **Verification số lần** | Interaction quan trọng xảy ra đúng bao nhiêu lần? | `verify(gateway, times(1)).charge(...)` | Toàn bộ kết quả nghiệp vụ đúng nếu không có assertion. |
| **ArgumentCaptor** | Đối số thực tế gửi cho collaborator chứa dữ liệu gì? | `captor.capture()` rồi assert field | Logic bên trong collaborator đã thực thi thành công. |

Ví dụ:

```java
when(gateway.charge("C-1", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));

CheckoutResult actual = sut.checkout(command);

assertEquals(expected, actual);
verify(gateway).charge("C-1", 12_500L);
```

- `when(...).thenReturn(...)` cấu hình phản hồi của mock.
- `assertEquals` kiểm tra kết quả mà SUT thật tạo.
- `verify` xác nhận SUT đã yêu cầu collaborator thực hiện side effect.

Chỉ riêng việc stub một mock không kiểm tra logic SUT. Chỉ riêng verify cũng không chứng minh output nghiệp vụ đúng.

## 3. Khi nào số lần gọi thật sự là contract?

Số lần gọi đáng kiểm tra khi **mỗi invocation có ý nghĩa quan sát được hoặc chi phí/rủi ro riêng**.

| Tương tác | Vì sao số lần có thể quan trọng? | Kiểm tra thường phù hợp |
| --- | --- | --- |
| Thu tiền qua payment gateway | Gọi hai lần có thể tạo hai khoản thu | Xác minh một lần cho một yêu cầu thanh toán |
| Gửi email xác nhận | Gửi lặp có thể làm người nhận nhận nhiều email | Xác minh một lần nếu contract yêu cầu một email |
| Phát sự kiện nghiệp vụ | Event trùng có thể kích hoạt xử lý trùng ở consumer | Xác minh số sự kiện theo contract |
| Ghi đơn hàng | Ghi trùng có thể tạo dữ liệu trùng nếu hệ thống không idempotent | Xác minh một lần hoặc kiểm tra trạng thái cuối |
| Đọc getter/helper thuần | Thường không có side effect | Không cần đếm |
| Đọc cache hoặc cấu hình | Có thể đổi chiến lược, batching hoặc caching mà không đổi kết quả | Chỉ đếm nếu hiệu năng/chi phí truy cập là yêu cầu cụ thể |
| Gọi logger/metric | Thường là chi tiết quan sát hệ thống | Chỉ verify khi metric/audit là contract cần bảo vệ |
| Retry request | Số lần thử có thể là policy vận hành | Verify số lần nếu retry policy là hành vi cần test |

Một câu hỏi hữu ích: **nếu số lần gọi thay đổi nhưng kết quả và mọi side effect nghiệp vụ vẫn đúng, người dùng hoặc hệ thống tích hợp có nhận thấy vi phạm không?**

- Nếu **có**, số lần có thể thuộc contract.
- Nếu **không**, có thể đó chỉ là chi tiết triển khai và không cần khóa trong unit test.

Ví dụ, gọi gateway thanh toán hai lần không tương đương gọi một helper tính tổng tiền hai lần. Một bên có thể thu tiền hai lần; bên kia có thể chỉ lặp một phép tính thuần.

## 4. Ví dụ production: CheckoutService

Ta xây dựng một service thanh toán đơn giản. Quy tắc nghiệp vụ:

1. Mã khách hàng phải có nội dung và số tiền phải lớn hơn 0.
2. Service gửi yêu cầu thu tiền đến payment gateway.
3. Nếu giao dịch thành công, service tạo mã đơn, lưu đơn với mã giao dịch và trả kết quả.
4. Nếu payment gateway từ chối, service ném `PaymentDeclinedException` và không lưu đơn hàng.
5. Với một lần gọi `checkout` thành công, **chỉ được thu tiền một lần**.

Dùng Java 17. Đặt các kiểu trong package `training.testquality`:

```java
package training.testquality;

import java.util.Objects;

record CheckoutCommand(String customerId, long amountCents) {}

record PaymentReceipt(String transactionId) {}

record Order(
        String orderId,
        String customerId,
        long amountCents,
        String transactionId
) {}

record CheckoutResult(
        String orderId,
        String transactionId,
        long chargedCents
) {}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}

interface OrderIdGenerator {
    String nextId();
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

public final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;
    private final OrderIdGenerator idGenerator;

    public CheckoutService(
            PaymentGateway paymentGateway,
            OrderRepository orderRepository,
            OrderIdGenerator idGenerator
    ) {
        this.paymentGateway =
                Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.orderRepository =
                Objects.requireNonNull(orderRepository, "orderRepository");
        this.idGenerator =
                Objects.requireNonNull(idGenerator, "idGenerator");
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        if (command == null
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid checkout command");
        }

        PaymentReceipt receipt = paymentGateway.charge(
                command.customerId().trim(),
                command.amountCents()
        );

        if (receipt == null
                || receipt.transactionId() == null
                || receipt.transactionId().isBlank()) {
            throw new IllegalStateException("Invalid payment receipt");
        }

        String orderId = idGenerator.nextId();
        Order order = new Order(
                orderId,
                command.customerId().trim(),
                command.amountCents(),
                receipt.transactionId()
        );

        orderRepository.save(order);

        return new CheckoutResult(
                order.orderId(),
                receipt.transactionId(),
                command.amountCents()
        );
    }
}
```

Trong dự án thực, có thể tách mỗi `public` type thành file riêng; các kiểu còn lại trong ví dụ có thể để package-private. `CheckoutService` là **SUT thật**. Ba interface là dependency có thể thay bằng Mockito mock để test không gọi payment provider hoặc database thật.

Lưu ý về contract: ví dụ này giả định một lần gọi service là một yêu cầu thu tiền duy nhất, không có retry nội bộ. Nếu sản phẩm có retry/idempotency policy, cần định nghĩa riêng cách retry và bảo đảm gateway xử lý idempotency key phù hợp.

## 5. Test thành công: assertion trước, verification sau

Đặt `src/test/java/training/testquality/CheckoutServiceTest.java`:

```java
package training.testquality;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    @Mock
    PaymentGateway paymentGateway;

    @Mock
    OrderRepository orderRepository;

    @Mock
    OrderIdGenerator idGenerator;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                paymentGateway,
                orderRepository,
                idGenerator
        );
    }

    @Test
    void thanhToanThanhCongTraKetQuaVaLuuDon() {
        CheckoutCommand command =
                new CheckoutCommand(" C-17 ", 12_500L);
        PaymentReceipt receipt = new PaymentReceipt("TX-9");

        when(paymentGateway.charge("C-17", 12_500L))
                .thenReturn(receipt);
        when(idGenerator.nextId()).thenReturn("ORD-42");

        CheckoutResult actual = sut.checkout(command);

        CheckoutResult expected =
                new CheckoutResult("ORD-42", "TX-9", 12_500L);

        // 1. Xác nhận hành vi nghiệp vụ trước.
        assertEquals(expected, actual);

        // 2. Xác nhận các side effect thuộc contract.
        // Một lần charge là quan trọng vì charge lặp có thể thu tiền hai lần.
        verify(paymentGateway, times(1)).charge("C-17", 12_500L);
        verify(orderRepository).save(
                new Order("ORD-42", "C-17", 12_500L, "TX-9")
        );
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuDon() {
        CheckoutCommand command =
                new CheckoutCommand("C-18", 8_000L);

        when(paymentGateway.charge("C-18", 8_000L))
                .thenThrow(new PaymentDeclinedException("Card declined"));

        assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(command)
        );

        // Không được tạo đơn đã thanh toán khi gateway từ chối.
        verify(orderRepository, never()).save(any(Order.class));
    }

    @Test
    void commandKhongHopLeThiKhongGoiDependency() {
        CheckoutCommand command = new CheckoutCommand(" ", 8_000L);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(command)
        );

        verifyNoInteractions(
                paymentGateway,
                orderRepository,
                idGenerator
        );
    }
}
```

### Đọc test theo thứ tự hành vi

Test thành công có ba phần:

- **Arrange:** tạo command, stub payment receipt và order ID.
- **Act:** gọi `sut.checkout(command)` đúng một lần.
- **Assert:** so sánh `CheckoutResult` mong đợi với kết quả thực.
- **Verify:** sau khi kết quả đúng, xác minh gateway charge đúng khách hàng/số tiền và repository nhận đúng đơn.

`verify(paymentGateway, times(1))` có ý nghĩa vì một lần thanh toán không được vô tình phát sinh hai lần. `verify(orderRepository).save(...)` mặc định cũng yêu cầu một lời gọi; viết `times(1)` tường minh ở đây không sai, nhưng thường không cần lặp lại nếu không có lý do nhấn mạnh cardinality.

Nếu service được refactor để thêm metric hoặc dùng một helper mới, test không cần thay đổi miễn là kết quả và side effect contract vẫn đúng.

## 6. Vì sao không nên đếm mọi lời gọi?

Giả sử service được cải tiến để cache cấu hình khách hàng hoặc gộp một truy vấn repository. Test cũ có thể chứa:

```java
verify(configRepository, times(1)).findCustomer("C-17");
verify(featureRepository, times(1)).findFlag("NEW_CHECKOUT");
verify(orderRepository, times(1)).save(expectedOrder);
verifyNoMoreInteractions(
        configRepository,
        featureRepository,
        orderRepository
);
```

Nhưng nếu hai truy vấn cấu hình được thay bằng một object snapshot đã cache, hoặc thứ tự đọc đổi đi, test có thể fail dù:

- Khách hàng vẫn bị thu đúng số tiền.
- Đơn hàng vẫn có đúng trạng thái.
- Không có side effect sai.
- Contract công khai không thay đổi.

Đây là **over-verification**: test ghi lại quá nhiều interaction, khiến implementation khó được refactor.

### Những thứ thường không cần đếm

- Getter trên object dữ liệu.
- Helper thuần nội bộ của SUT.
- Số lần đọc một field cấu hình khi hiệu năng không thuộc phạm vi test.
- Lời gọi logger hoặc metric không phải contract.
- Thứ tự hai truy vấn độc lập.
- Số lần gọi một phương thức chỉ để chứng minh SUT “đã đi qua dòng code”.

### Những thứ có thể cần đếm

- Một khoản charge cho một yêu cầu.
- Một event bắt buộc cho mỗi chuyển trạng thái.
- Một email xác nhận theo contract.
- Không gửi command khi validation thất bại.
- Số lần retry nếu retry policy là yêu cầu được công bố.
- Không commit hoặc publish khi giao dịch bị từ chối.

**Đừng biến “verify ít” thành luật cứng.** Mục tiêu là verify đúng phần có ý nghĩa với hệ thống tích hợp, không phải đạt số lượng verify thấp nhất.

## 7. Phân biệt “kết quả đúng” với “đã gọi đúng collaborator”

Một test có thể cần cả hai loại bằng chứng.

### 7.1. Chỉ assertion là đủ khi output bao hàm hành vi

Ví dụ một calculator thuần:

```java
@Test
void tinhTongTienSauGiamGia() {
    DiscountCalculator sut = new DiscountCalculator();

    long actual = sut.totalAfterDiscount(20_000L, 10);

    assertEquals(18_000L, actual);
}
```

Không cần mock hoặc verify một helper nội bộ. Assertion trực tiếp kiểm tra contract.

### 7.2. Assertion cần kết hợp verification khi có side effect

Trong `CheckoutService`, kết quả trả về đúng chưa chắc chứng minh gateway đã nhận đúng yêu cầu nếu SUT có thể tạo kết quả mà không gọi gateway. Test thành công vì vậy vừa assert `CheckoutResult`, vừa verify payment request.

### 7.3. Verification không thay assertion

Test sau yếu:

```java
when(paymentGateway.charge("C-17", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));

sut.checkout(new CheckoutCommand("C-17", 12_500L));

verify(paymentGateway).charge("C-17", 12_500L);
```

Nó chỉ xác nhận mock nhận lời gọi. Nếu service tạo order sai ID, tính tổng sai hoặc trả nhầm transaction ID, test không phát hiện.

### 7.4. Assertion trên state có thể tốt hơn đếm lời gọi

Nếu dùng fake repository hoặc object thật, có thể xác nhận state sau hành động:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.orderId(), order);
    }

    Optional<Order> findById(String orderId) {
        return Optional.ofNullable(orders.get(orderId));
    }
}

PaymentGateway paymentGateway = mock(PaymentGateway.class);
OrderIdGenerator idGenerator = mock(OrderIdGenerator.class);
when(paymentGateway.charge("C-17", 12_500L))
        .thenReturn(new PaymentReceipt("TX-9"));
when(idGenerator.nextId()).thenReturn("ORD-42");

InMemoryOrderRepository repository = new InMemoryOrderRepository();
CheckoutService sut = new CheckoutService(
        paymentGateway,
        repository,
        idGenerator
);

CheckoutCommand command = new CheckoutCommand("C-17", 12_500L);
CheckoutResult result = sut.checkout(command);

assertEquals(
        new Order("ORD-42", "C-17", 12_500L, "TX-9"),
        repository.findById("ORD-42").orElseThrow()
);
```

Đây là ví dụ ghép hoàn chỉnh: payment gateway và ID generator là mock có stub, còn repository là fake có trạng thái. State đã lưu là bằng chứng trực tiếp hơn việc đếm một method `save` trên mock. Tuy nhiên, fake chỉ xác nhận logic phối hợp với fake; nó không chứng minh SQL hay transaction production đúng.

## 8. Khi nào dùng never(), times(), atLeast() và atMost()?

Mockito cung cấp các chế độ đếm:

| API | Ý nghĩa | Ví dụ sử dụng hợp lý |
| --- | --- | --- |
| `verify(mock).call(...)` | Mặc định đúng **một lần** | Một side effect bắt buộc xảy ra một lần. |
| `times(n)` | Đúng `n` lần | Một charge hoặc publish đúng cardinality được công bố. |
| `never()` | Không lần nào | Không lưu đơn khi payment bị từ chối. |
| `atLeast(n)` | Ít nhất `n` lần | Chỉ khi contract thực sự cho phép nhiều invocation. |
| `atMost(n)` | Không quá `n` lần | Giới hạn request/side effect theo policy. |
| `only()` | Chỉ có đúng interaction được verify trên mock | Dùng thận trọng khi không có interaction khác được phép. |

Ví dụ:

```java
verify(paymentGateway, times(1)).charge("C-17", 12_500L);
verify(orderRepository, never()).save(any(Order.class));
```

Không dùng `atLeastOnce()` thay cho `times(1)` nếu gọi lặp có thể gây thu tiền nhiều lần. Ngược lại, không dùng `times(1)` để khóa một interaction mà contract chỉ yêu cầu “có ít nhất một lần”.

**Số lần phải đến từ yêu cầu nghiệp vụ hoặc giao thức**, không phải từ việc nhìn code hiện tại có bao nhiêu dòng gọi.

## 9. Đếm lời gọi không đồng nghĩa kiểm tra thứ tự

Một test có thể verify hai interaction đều đã xảy ra, nhưng điều đó không chứng minh thứ tự. Mockito `verify` độc lập không kiểm tra trình tự tổng thể.

Nếu protocol yêu cầu thứ tự, dùng `InOrder` có chọn lọc:

```java
InOrder order = inOrder(paymentGateway, orderRepository);

order.verify(paymentGateway).charge("C-17", 12_500L);
order.verify(orderRepository).save(expectedOrder);
```

Ví dụ trên phù hợp nếu contract quy định chỉ lưu đơn sau khi payment gateway xác nhận thành công. Nhưng nếu hai lời gọi không có ràng buộc thứ tự theo contract, đừng thêm `InOrder` chỉ để test “chặt hơn”.

Một test nên kiểm tra **điều kiện nhân quả** thật sự: không lưu đơn trước khi thanh toán được xác nhận. Với nhiều hệ thống, assertion kết quả và kiểm tra side effect bị cấm ở nhánh thất bại đã đủ; không cần ghi lại mọi interaction theo thứ tự.

## 10. ArgumentCaptor: kiểm tra nội dung thay vì chỉ đếm

Khi đối số là object được SUT tạo động, `ArgumentCaptor` giúp đọc dữ liệu đã truyền cho collaborator.

Ví dụ thay verification lưu đơn trong test thành công:

```java
ArgumentCaptor<Order> orderCaptor =
        ArgumentCaptor.forClass(Order.class);

verify(orderRepository, times(1)).save(orderCaptor.capture());

Order saved = orderCaptor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals("C-17", saved.customerId());
assertEquals(12_500L, saved.amountCents());
assertEquals("TX-9", saved.transactionId());
```

Cách này kiểm tra cả cardinality (một lần capture) và nội dung. Tuy nhiên, nếu `Order` là record có `equals` theo giá trị, cách ngắn:

```java
verify(orderRepository).save(expectedOrder);
```

thường dễ đọc hơn. Dùng captor khi:

- Object có nhiều field nhưng chỉ một vài field thuộc contract.
- Có giá trị do SUT sinh ra mà test không biết trước.
- Cần kiểm tra payload/event/request sau khi invocation xảy ra.
- So sánh toàn object không phù hợp vì có metadata hoặc timestamp không ổn định.

Không dùng captor chỉ để thay thế mọi `verify(mock).method(expected)`. Captor là công cụ quan sát đối số, không phải mục tiêu tự thân.

## 11. Tránh verifyNoMoreInteractions như mặc định

`verifyNoMoreInteractions(mock)` yêu cầu không còn invocation nào chưa được verify trên mock đó. Điều này có thể hữu ích khi **không có bất kỳ interaction bổ sung nào được phép** theo contract, nhưng nếu đặt ở cuối mọi test, nó thường khóa implementation quá chặt.

Ví dụ:

```java
verify(paymentGateway).charge("C-17", 12_500L);
verifyNoMoreInteractions(paymentGateway);
```

Nếu sau này payment gateway được gọi thêm `healthCheck()` hoặc một method tracing hợp lệ, test sẽ fail. Hãy tự hỏi liệu interaction bổ sung có phải vi phạm nghiệp vụ hay chỉ là thay đổi triển khai.

Các lựa chọn mềm hơn:

- Verify đúng side effect quan trọng bằng `verify(...)`.
- Verify một interaction **không được phép** bằng `never()`.
- Assert output/state để bảo vệ kết quả.
- Dùng `verifyNoInteractions` ở nhánh mà contract yêu cầu collaborator hoàn toàn không được chạm tới, ví dụ validation fail trước mọi I/O.

### verifyNoInteractions và never khác nhau

```java
// Không được gọi bất kỳ method nào trên gateway:
verifyNoInteractions(paymentGateway);

// Hoặc chỉ cấm một side effect cụ thể:
verify(paymentGateway, never()).charge(anyString(), anyLong());
```

Câu đầu mạnh hơn: cấm mọi interaction trên mock. Câu sau chỉ cấm method `charge` với điều kiện match tương ứng; các method khác vẫn có thể được gọi. Chọn theo contract.

## 12. Test lỗi: assert exception trước khi xác minh side effect bị cấm

Một test từ chối thanh toán nên mô tả điều người gọi quan sát được trước:

```java
when(paymentGateway.charge("C-18", 8_000L))
        .thenThrow(new PaymentDeclinedException("Card declined"));

assertThrows(
        PaymentDeclinedException.class,
        () -> sut.checkout(new CheckoutCommand("C-18", 8_000L))
);

verify(orderRepository, never()).save(any(Order.class));
```

Assertion chứng minh service truyền lỗi từ gateway ra theo contract. Verification chứng minh side effect lưu đơn không xảy ra.

Không cần verify mọi getter hoặc helper đã chạy trước exception. Nếu validation phải dừng trước mọi dependency, test riêng dùng `verifyNoInteractions` như mục 5.

**Thứ tự viết assertion trước verification cũng giúp người đọc thấy mục đích chính của test:** trước tiên là kết quả/ngoại lệ, tiếp theo là side effect cần bảo vệ.

## 13. Những dấu hiệu test đang khóa implementation

Hãy xem lại test nếu có một hoặc nhiều dấu hiệu:

- Có nhiều dòng `verify` cho getter, helper hoặc truy vấn không có side effect.
- Mọi mock đều kết thúc bằng `verifyNoMoreInteractions`.
- Test dùng `InOrder` dù các thao tác độc lập.
- Test fail khi đổi cách tính nội bộ nhưng output vẫn đúng.
- Test phải cập nhật chỉ vì đổi từ hai truy vấn sang một truy vấn.
- Test xác minh từng bước tạo object thay vì kiểm tra object cuối cùng.
- Test dùng `times(1)` cho mọi lời gọi chỉ vì code hiện tại gọi một lần.
- Test không có assertion về kết quả nhưng có nhiều verification.
- Test stub quá nhiều dữ liệu và chỉ kiểm tra các stub đã được gọi.

### Ví dụ trước và sau

**Trước — kiểm tra cách triển khai:**

```java
sut.checkout(command);

InOrder order = inOrder(
        configRepository,
        paymentGateway,
        orderRepository
);

order.verify(configRepository).findCustomer("C-17");
order.verify(configRepository).findCurrency("C-17");
order.verify(paymentGateway).charge("C-17", 12_500L);
order.verify(orderRepository).save(expectedOrder);
verifyNoMoreInteractions(
        configRepository,
        paymentGateway,
        orderRepository
);
```

**Sau — kiểm tra contract:**

```java
CheckoutResult actual = sut.checkout(command);

assertEquals(expectedResult, actual);
verify(paymentGateway, times(1)).charge("C-17", 12_500L);
verify(orderRepository).save(expectedOrder);
```

Phiên bản sau vẫn bảo vệ điều quan trọng: khách hàng bị thu đúng số tiền một lần, kết quả đúng và đơn đúng được lưu. Nó cho phép code được refactor để đọc cấu hình theo cách khác mà không làm test gãy vô ích.

Không phải mọi test đều phải có dạng “sau”. Nếu thứ tự truy vấn là giao thức bắt buộc hoặc không được phát sinh bất kỳ truy cập nào trong nhánh cụ thể, verification tương ứng là hợp lý. Hãy yêu cầu bằng chứng từ contract.

## 14. Một số hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế | Cách điều chỉnh |
| --- | --- | --- |
| Nhiều verify hơn thì test tốt hơn | Verify thừa có thể khóa chi tiết triển khai | Chỉ verify boundary và side effect có ý nghĩa. |
| `verify(mock)` chứng minh nghiệp vụ đúng | Nó chỉ chứng minh invocation khớp đã xảy ra | Assert output/state/exception của SUT. |
| Assertion đúng nghĩa là side effect đã xảy ra | Output có thể đúng dù SUT bỏ qua collaborator | Verify side effect quan trọng hoặc kiểm tra state thật/fake. |
| `times(1)` luôn tốt hơn verify mặc định | `verify(mock).method()` đã mặc định một lần | Chỉ ghi `times(1)` khi muốn nhấn mạnh cardinality. |
| `verifyNoMoreInteractions` nên có ở mọi test | Nó có thể làm test gãy khi thêm interaction hợp lệ | Dùng khi không có interaction bổ sung là contract. |
| Nice/default answer của mock chứng minh collaborator chạy đúng | Mock trả phản hồi do test định nghĩa | Test adapter/collaborator riêng nếu cần. |
| Test phải kiểm tra thứ tự mọi lời gọi | Thứ tự chỉ quan trọng nếu thuộc protocol | Dùng `InOrder` cho các ràng buộc trình tự thật. |
| Dùng captor luôn rõ hơn equals | Captor thêm boilerplate nếu object có equals ổn định | Ưu tiên so sánh expected trực tiếp khi đủ rõ. |
| Test thành công một lần là chứng minh idempotency | Nó không kiểm tra nhiều request lặp hoặc key idempotency | Viết test riêng cho contract idempotency/retry. |
| Đếm số lần gọi helper chứng minh hiệu năng | Một invocation không phản ánh latency/throughput | Dùng benchmark/metric phù hợp nếu hiệu năng là mục tiêu. |

## 15. Quy trình viết test behavior-first

Với mỗi test có Mockito, hãy đi qua các bước:

1. **Đặt tên theo hành vi:** ví dụ `thanhToanThanhCongTraKetQuaVaLuuDon`, không đặt `testVerifyTimesOne`.
2. **Chuẩn bị dữ liệu có ý nghĩa:** input, giá trị collaborator trả về và expected output.
3. **Stub vừa đủ:** chỉ cấu hình dependency mà SUT cần trong nhánh này.
4. **Chạy SUT thật một lần:** tránh gọi lại phương thức có side effect chỉ để tạo expected.
5. **Assert hành vi chính:** output, state hoặc exception.
6. **Verify boundary quan trọng:** charge, persist, publish, send hoặc interaction bị cấm.
7. **Chỉ đếm khi cardinality là contract:** ví dụ một yêu cầu không được charge hai lần.
8. **Xóa verification thừa:** getter, helper, truy vấn nội bộ hoặc interaction không có ý nghĩa với contract.
9. **Đánh giá độ bền:** nếu refactor nội bộ hợp lệ mà test fail, xem lại test đang bảo vệ điều gì.

### Mẫu cấu trúc ngắn

```java
@Test
void hanhViNghiepVuDuocMoTaTrongTenTest() {
    // Arrange: dữ liệu và stub cần thiết.

    // Act: gọi SUT thật một lần.
    var actual = sut.perform(command);

    // Assert: kiểm tra kết quả nghiệp vụ trước.
    assertEquals(expected, actual);

    // Verify: chỉ kiểm tra side effect thuộc contract.
    verify(externalPort).send(expectedMessage);
}
```

Không phải mọi test cần `var` hay cùng một cấu trúc cứng; đây là khung để phân biệt vai trò của Arrange, Act, Assert và Verify.

## 16. Bài thực hành tự kiểm tra

### Bài A — Phân loại assertion và verification

Cho test có `assertEquals(expected, actual)`, `verify(paymentGateway).charge(...)` và `verifyNoMoreInteractions(paymentGateway)`. Nêu từng dòng đang bảo vệ điều gì và dòng nào có thể làm test gãy khi gateway được bổ sung một interaction không ảnh hưởng contract.

### Bài B — Phát hiện duplicate charge

Sửa `CheckoutService` để lỗi refactor khiến gateway bị gọi hai lần. Viết test chứng minh một lần checkout thành công chỉ charge một lần. Giải thích vì sao đây là cardinality thuộc contract, khác với số lần gọi getter.

### Bài C — Bỏ over-verification

Một test verify đúng thứ tự ba truy vấn cấu hình, rồi verify save và `verifyNoMoreInteractions`. Sau refactor, truy vấn cấu hình được cache. Viết lại test để assert kết quả checkout và verify payment/save cần thiết, giữ nguyên bảo vệ nghiệp vụ.

### Bài D — Từ chối payment

Stub gateway ném `PaymentDeclinedException`. Viết `assertThrows` trước, sau đó dùng `never()` để xác minh repository không lưu đơn. Giải thích vì sao không cần verify mọi method trên gateway.

### Bài E — State assertion với fake

Thay mock repository bằng một fake in-memory. Sau checkout thành công, đọc đơn từ fake và assert transaction ID, customer ID, amount. So sánh bằng chứng state này với `verify(repository).save(...)` và nêu giới hạn của fake đối với database thật.

### Bài F — Captor hay equals?

Một record `Order` có `equals` theo tất cả field. So sánh `verify(repository).save(expectedOrder)` với `ArgumentCaptor<Order>`. Chọn cách ngắn hơn khi expected đầy đủ; dùng captor khi chỉ một số field được tạo động hoặc cần inspect payload.

### Bài G — Thứ tự có thuộc contract không?

Một service phải charge trước khi save đơn. Một service khác đọc hai nguồn cấu hình độc lập. Chọn nơi dùng `InOrder` và nơi không cần. Giải thích ràng buộc nhân quả ở trường hợp thứ nhất.

### Bài H — Review một test quá nhiều verify

Một test có 12 verification cho getter, mapper, repository, logger và helper. Chọn ra interaction nào là side effect hoặc protocol có ý nghĩa; thay phần còn lại bằng assertion trên kết quả/state. Giải thích test sẽ bền hơn thế nào sau refactor.

### Đáp án định hướng

- **A:** Assertion kiểm tra output; verify charge kiểm tra side effect; verifyNoMoreInteractions chỉ phù hợp nếu mọi interaction khác đều bị cấm.
- **B:** Charge hai lần có thể thu tiền hai lần nên số lần là contract.
- **C:** Giữ assertion kết quả, verify charge một lần và save đơn đúng; bỏ truy vấn cache nội bộ nếu không phải contract.
- **D:** Exception là kết quả quan sát được; never save bảo vệ side effect bị cấm.
- **E:** Fake cho phép kiểm tra stateful flow nhưng không xác minh SQL/transaction production.
- **F:** Dùng equals trực tiếp nếu expected object rõ; captor khi cần kiểm tra field/dữ liệu động.
- **G:** Charge trước save có thể là protocol; thứ tự hai truy vấn độc lập không cần khóa.
- **H:** Chỉ giữ verify các side effect và tương tác boundary thật sự có ý nghĩa; assert output/state để kiểm tra hành vi.

## 17. Checklist đánh giá chất lượng test

- [ ] Tên test mô tả hành vi nghiệp vụ hoặc kết quả quan sát được.
- [ ] SUT là đối tượng thật; mock chỉ thay dependency cần cô lập.
- [ ] Test có dữ liệu đầu vào và expected output rõ ràng.
- [ ] Tôi gọi SUT trong bước Act và không gọi lặp chỉ để tạo expected.
- [ ] Assertion về output/state/exception đứng trước phần kiểm tra tương tác phụ.
- [ ] Tôi verify side effect quan trọng như charge, persist, publish hoặc send.
- [ ] Tôi chỉ đếm số lần khi cardinality là contract.
- [ ] Tôi biết `verify(mock).method()` mặc định kiểm tra đúng một lần.
- [ ] Tôi không verify getter/helper hoặc truy vấn nội bộ không có ý nghĩa.
- [ ] Tôi không thêm `verifyNoMoreInteractions` theo thói quen.
- [ ] Tôi dùng `never()` cho side effect cụ thể bị cấm; `verifyNoInteractions` chỉ khi cấm mọi tương tác là contract.
- [ ] Tôi chỉ dùng `InOrder` khi thứ tự là protocol/nghiệp vụ cần bảo vệ.
- [ ] Tôi dùng `ArgumentCaptor` khi cần inspect dữ liệu động, không dùng chỉ để tăng số dòng.
- [ ] Tôi không nhầm stub phản hồi với bằng chứng collaborator thật đã chạy.
- [ ] Test có thể chịu refactor nội bộ hợp lệ mà vẫn phát hiện vi phạm contract.
- [ ] Những hành vi chỉ database/adapter thật mới chứng minh được có integration test tương ứng.

**Kết luận:** Hãy bắt đầu từ câu hỏi **“hành vi nghiệp vụ nào phải đúng?”** rồi dùng assertion để trả lời. Sau đó mới xác minh interaction ở ranh giới bên ngoài, và chỉ đếm số lần khi một lần hay nhiều lần tạo ra khác biệt có ý nghĩa — như nguy cơ thu tiền hoặc phát sự kiện trùng. Giữ test tập trung vào kết quả, side effect và protocol thật sự giúp phát hiện lỗi quan trọng mà không khóa code vào từng chi tiết triển khai. Nhờ vậy, unit test Mockito vừa có giá trị bảo vệ nghiệp vụ vừa bền khi refactor.

