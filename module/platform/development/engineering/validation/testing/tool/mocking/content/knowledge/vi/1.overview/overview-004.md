# Kiểm tra kết quả, trạng thái và tương tác: ba góc nhìn khác nhau

## 1. Vì sao cần phân biệt ba góc nhìn?

Trong unit test Java, **hành vi đúng** của một đối tượng không phải lúc nào cũng thể hiện ở giá trị được trả về. Một thao tác có thể trả về kết quả cho người gọi, thay đổi dữ liệu có thể quan sát được, hoặc yêu cầu hệ thống bên ngoài thực hiện một hành động. Ba cách quan sát thường gặp là:

- **Kiểm tra kết quả (result/output verification):** hàm trả về giá trị nào, ném ngoại lệ gì?
- **Kiểm tra trạng thái (state verification):** dữ liệu hoặc trạng thái có thể quan sát sau thao tác có đúng không?
- **Kiểm tra tương tác (interaction/behavior verification):** đối tượng được kiểm thử đã gọi cộng tác viên nào, với tham số và số lần nào?

Đây là ba **góc nhìn vào hợp đồng hành vi**, không phải ba kiểu test bắt buộc phải xuất hiện cùng lúc. Mục đích là chọn phép kiểm tra diễn đạt chính xác yêu cầu nghiệp vụ, đồng thời hạn chế test phụ thuộc vào cách cài đặt bên trong.

Trong module thực hành về **test double và Mockito**, việc chọn đúng góc nhìn giúp quyết định khi nào chỉ cần assertion của JUnit, khi nào nên dùng fake lưu trạng thái, và khi nào cần `verify` hoặc `ArgumentCaptor` của Mockito.

| Góc nhìn | Câu hỏi trọng tâm | Quan sát điển hình | Công cụ hay dùng |
| --- | --- | --- | --- |
| Kết quả | Người gọi nhận được gì? | Giá trị trả về, ngoại lệ | `assertEquals`, `assertThrows` |
| Trạng thái | Điều gì đã thay đổi sau thao tác? | Trạng thái đối tượng, bản ghi trong kho in-memory | `assertEquals`, fake, truy vấn trạng thái |
| Tương tác | Lệnh nào đã được gửi qua ranh giới phụ thuộc? | Lần gọi, tham số, số lần gọi | `verify`, `never`, `ArgumentCaptor` |

**Ví dụ dễ phân biệt:** Khi thực hiện thanh toán, thông báo "đã thanh toán" trả về cho giao diện là *kết quả*; đơn hàng mang trạng thái `PAID` trong kho lưu trữ là *trạng thái*; yêu cầu thu tiền `charge(orderId, amount)` gửi đến cổng thanh toán là *tương tác*. Cả ba đều có thể quan trọng, nhưng mỗi phép kiểm tra chứng minh một điều khác nhau.

## 2. Tình huống xuyên suốt: CheckoutService

Giả sử ứng dụng Java có dịch vụ chốt đơn hàng. Quy tắc nghiệp vụ được đơn giản hóa như sau:

1. Chính sách giảm giá tính số tiền được giảm.
2. Nếu mức giảm âm hoặc lớn hơn tổng tiền giỏ hàng, dịch vụ phải từ chối trước khi thu tiền hoặc lưu đơn.
3. Nếu hợp lệ, dịch vụ yêu cầu cổng thanh toán thu đúng số tiền còn lại **một lần**.
4. Dịch vụ lưu đơn với trạng thái `PAID` khi thu tiền được chấp nhận, hoặc `DECLINED` khi bị từ chối; sau đó trả biên nhận tương ứng.

Ví dụ dùng **Java 17+** (`record`) và **JUnit Jupiter 5 + Mockito**. Các kiểu đặt cùng một đoạn cho dễ theo dõi; trong dự án thực tế có thể tách thành các file Java trong cùng package.

~~~java
enum PaymentStatus { PAID, DECLINED }

record Cart(String customerId, long subtotalCents) {}

record Order(
    String id, String customerId, long amountCents, PaymentStatus status
) {}

record CheckoutReceipt(
    String orderId, long amountCents, PaymentStatus status
) {}

interface DiscountPolicy {
    long discountCents(Cart cart);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}

final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway payments;
    private final OrderRepository orders;

    CheckoutService(
        DiscountPolicy discounts,
        PaymentGateway payments,
        OrderRepository orders
    ) {
        this.discounts = discounts;
        this.payments = payments;
        this.orders = orders;
    }

    CheckoutReceipt checkout(String orderId, Cart cart) {
        long discount = discounts.discountCents(cart);
        if (discount < 0 || discount > cart.subtotalCents()) {
            throw new IllegalArgumentException("Invalid discount");
        }

        long amount = cart.subtotalCents() - discount;
        boolean charged = payments.charge(orderId, amount);
        PaymentStatus status = charged
            ? PaymentStatus.PAID
            : PaymentStatus.DECLINED;

        orders.save(new Order(
            orderId, cart.customerId(), amount, status
        ));
        return new CheckoutReceipt(orderId, amount, status);
    }
}
~~~

Trong các ví dụ test bên dưới, có thể dùng các import sau:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
~~~

**Giả định của ví dụ:** `PaymentGateway.charge` trả `true` nếu được chấp nhận và `false` nếu bị từ chối. Một hệ thống thực tế còn phải xử lý timeout, lỗi mạng, idempotency và giao dịch; những trường hợp đó cần hợp đồng và test riêng. Không suy diễn rằng đoạn code mẫu đã giải quyết các vấn đề ấy.

## 3. Góc nhìn thứ nhất: kiểm tra kết quả

Kiểm tra kết quả phù hợp khi đầu ra đã thể hiện đầy đủ điều kiện thành công mà người gọi cần. Assertion nên hướng đến **giá trị hoặc ngoại lệ trong hợp đồng**, không cần chứng minh từng phép tính trung gian đã được gọi.

~~~java
class CheckoutResultTest {
    @Test
    void traVeBienNhanVoiSoTienSauGiamGia() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-1", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-1", 9_000L)).thenReturn(true);

        CheckoutService service =
            new CheckoutService(discounts, payments, orders);

        CheckoutReceipt receipt = service.checkout("O-1", cart);

        assertEquals(
            new CheckoutReceipt("O-1", 9_000L, PaymentStatus.PAID),
            receipt
        );
    }

    @Test
    void traVeDeclinedKhiCongThanhToanTuChoi() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-1", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-1", 9_000L)).thenReturn(false);

        CheckoutReceipt receipt =
            new CheckoutService(discounts, payments, orders)
                .checkout("O-1", cart);

        assertEquals(PaymentStatus.DECLINED, receipt.status());
        assertEquals(9_000L, receipt.amountCents());
    }
}
~~~

Ở đây, `when(...).thenReturn(...)` dùng mock làm **stub**: ta quy định phản hồi của phụ thuộc để cô lập thuật toán chốt đơn. `assertEquals` mới là điều kiện xác định test thành công hay thất bại.

Tại sao không thêm `verify(discounts).discountCents(cart)` vào test tính tiền? Vì hợp đồng cần kiểm tra là số tiền cuối cùng. Nếu sau này giảm giá được tính qua một đối tượng khác nhưng biên nhận vẫn đúng, test kết quả có thể tiếp tục hợp lệ. Xác nhận từng lời gọi nội bộ sẽ trói test vào cấu trúc hiện tại.

**Ngoại lệ cũng là một kết quả có thể quan sát.** Chẳng hạn, mức giảm không hợp lệ phải dẫn đến `IllegalArgumentException`:

~~~java
assertThrows(
    IllegalArgumentException.class,
    () -> service.checkout("O-1", cart)
);
~~~

Để đoạn này đúng với trường hợp thử, cần stub `discounts.discountCents(cart)` trả giá trị không hợp lệ như `11_000L` trên giỏ hàng `10_000L`. Khi nghiệp vụ yêu cầu **không được thu tiền** trước khi báo lỗi, ta cần thêm một phép kiểm tra tương tác (mục 5) vì riêng ngoại lệ chưa chứng minh được việc không gửi lệnh thu tiền.

## 4. Góc nhìn thứ hai: kiểm tra trạng thái

Kiểm tra trạng thái trả lời: **sau thao tác, dữ liệu có thể quan sát đang ở trạng thái nào?** Nó hữu ích khi ý nghĩa nghiệp vụ nằm ở thay đổi được lưu lại, ví dụ trạng thái đơn, số dư, số lượng hàng hoặc bản ghi vừa tạo.

Để kiểm tra trạng thái đơn mà không cần chạy cơ sở dữ liệu thật, ta dùng một **fake repository** lưu trong bộ nhớ:

~~~java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.id(), order);
    }

    Order findSaved(String orderId) {
        return saved.get(orderId);
    }
}
~~~

~~~java
class CheckoutStateTest {
    @Test
    void luuDonDaThanhToanVoiSoTienChinhXac() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        InMemoryOrderRepository orders = new InMemoryOrderRepository();
        Cart cart = new Cart("C-2", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-2", 9_000L)).thenReturn(true);

        new CheckoutService(discounts, payments, orders)
            .checkout("O-2", cart);

        assertEquals(
            new Order("O-2", "C-2", 9_000L, PaymentStatus.PAID),
            orders.findSaved("O-2")
        );
    }
}
~~~

Test đọc **trạng thái sau cùng** của fake repository. Nó không cần biết dịch vụ gọi `save` mấy lần hoặc dùng thứ tự câu lệnh nào, miễn trạng thái cuối đúng theo yêu cầu của phép thử.

Cần hiểu phạm vi chứng minh: fake cho thấy `CheckoutService` chuyển đúng dữ liệu tới một repository tuân thủ giao diện và tạo ra trạng thái mong muốn trong fake. Nó **không chứng minh** mapping JPA, SQL transaction hay cơ sở dữ liệu thật hoạt động chính xác. Các thuộc tính đó cần integration test với thành phần lưu trữ thực tế.

Một test trạng thái cũng có thể dùng đối tượng domain thật có phương thức đọc trạng thái, chẳng hạn kiểm tra `account.balance()` sau khi `account.withdraw(amount)`. Khi đối tượng kiểm thử có trạng thái quan sát được trực tiếp và không cần I/O, thường không cần Mockito.

## 5. Góc nhìn thứ ba: kiểm tra tương tác

Kiểm tra tương tác phù hợp khi **bản thân hành động gửi tới phụ thuộc là yêu cầu nghiệp vụ**. Ví dụ phải gọi cổng thanh toán đúng một lần với số tiền chính xác; phải không gửi email khi dữ liệu đầu vào sai; hoặc phải phát một sự kiện khi một giao dịch được xác nhận.

~~~java
class CheckoutInteractionTest {
    @Test
    void yeuCauThuDungSoTienMotLan() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-3", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(1_000L);
        when(payments.charge("O-3", 9_000L)).thenReturn(true);

        new CheckoutService(discounts, payments, orders)
            .checkout("O-3", cart);

        verify(payments, times(1)).charge("O-3", 9_000L);
    }

    @Test
    void khongThuTienHoacLuuDonKhiGiamGiaKhongHopLe() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);
        Cart cart = new Cart("C-4", 10_000L);

        when(discounts.discountCents(cart)).thenReturn(11_000L);
        CheckoutService service =
            new CheckoutService(discounts, payments, orders);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("O-4", cart)
        );
        verifyNoInteractions(payments, orders);
    }
}
~~~

Ở test đầu, `times(1)` nhấn mạnh quy tắc không gửi hai lệnh thu tiền cho cùng một lần checkout. `verify(payments).charge(...)` mặc định cũng kiểm tra đúng một lần, nên có thể dùng cách ngắn gọn đó nếu ý nghĩa về số lần đã rõ.

Ở test thứ hai, phép kiểm tra chính gồm **hai mệnh đề độc lập**: (1) dữ liệu sai phải bị từ chối bằng ngoại lệ; (2) các phụ thuộc gây tác dụng phụ không được gọi. Chỉ dùng `assertThrows` có thể bỏ sót lỗi "đã thu tiền rồi mới ném ngoại lệ".

Không nên dùng `verifyNoInteractions` trên tất cả mock trong mọi test. Ví dụ, `discounts` bắt buộc phải được gọi để phát hiện mức giảm sai. Kiểm tra "không có tương tác" chỉ có ý nghĩa với những phụ thuộc mà yêu cầu thực sự cấm gọi trong tình huống đó.

### Kiểm tra dữ liệu đi qua ranh giới với ArgumentCaptor

Khi phương thức gọi nhận một đối tượng chứa nhiều trường, `ArgumentCaptor` giúp quan sát **giá trị đã truyền qua lời gọi** mà không phải buộc `Order` trùng khớp với một cấu trúc matcher phức tạp.

~~~java
@Test
void truyenDonDungThongTinSangRepository() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    PaymentGateway payments = mock(PaymentGateway.class);
    OrderRepository orders = mock(OrderRepository.class);
    Cart cart = new Cart("C-5", 10_000L);

    when(discounts.discountCents(cart)).thenReturn(1_000L);
    when(payments.charge("O-5", 9_000L)).thenReturn(true);

    new CheckoutService(discounts, payments, orders)
        .checkout("O-5", cart);

    ArgumentCaptor<Order> orderCaptor =
        ArgumentCaptor.forClass(Order.class);
    verify(orders).save(orderCaptor.capture());

    Order sentToRepository = orderCaptor.getValue();
    assertEquals("O-5", sentToRepository.id());
    assertEquals(9_000L, sentToRepository.amountCents());
    assertEquals(PaymentStatus.PAID, sentToRepository.status());
}
~~~

**Phân biệt quan trọng:** `verify(orders).save(captor.capture())` vẫn là **kiểm tra tương tác kèm tham số**. Nó chứng minh lời gọi `save` nhận được một `Order` như mong đợi, **không chứng minh dữ liệu đã thực sự được lưu**. Muốn kiểm tra trạng thái sau lưu, hãy đọc từ một fake hoặc cơ chế lưu trữ có thể quan sát; muốn kiểm tra database thật, hãy bổ sung integration test.

### Argument matcher: linh hoạt có kiểm soát

Mockito cho phép match tham số bằng `eq`, `anyLong`, `argThat`, v.v. Ví dụ, trong phần **stubbing**, ta có thể không cần quan tâm trước đến số tiền:

~~~java
when(payments.charge(eq("O-6"), anyLong()))
    .thenReturn(true);
~~~

Sau thao tác, phần **verification** vẫn có thể bắt buộc số tiền đúng:

~~~java
verify(payments).charge(eq("O-6"), eq(9_000L));
~~~

Trong cùng một lời gọi được stub hoặc verify, **khi đã dùng matcher cho một đối số thì tất cả đối số phải được cung cấp bằng matcher**; không kết hợp `eq("O-6")` với `9_000L` dạng giá trị trực tiếp ở đối số còn lại. Với tham số đủ rõ, cách đơn giản nhất là `verify(payments).charge("O-6", 9_000L)`.

Không lạm dụng `any()`: nếu số tiền là phần cốt lõi của hợp đồng, `verify(payments).charge(anyString(), anyLong())` sẽ cho một test quá yếu, vì số tiền sai vẫn có thể làm test xanh.

## 6. Mock, stub, fake và spy đóng vai trò gì?

Các tên dưới đây mô tả **vai trò của test double**; chúng không phải ba góc nhìn assertion và không thay thế được quyết định về điều cần kiểm chứng.

| Test double | Cách hoạt động | Khi nào dùng |
| --- | --- | --- |
| **Stub** | Trả phản hồi đã định để điều khiển nhánh chạy | Cô lập chính sách giảm giá hoặc phản hồi thanh toán khi test đầu ra |
| **Mock** | Ghi nhận lời gọi để xác minh tương tác | Đảm bảo lệnh thu tiền, gửi thông báo hoặc publish event đúng hợp đồng |
| **Fake** | Có cài đặt đơn giản nhưng chạy được, thường lưu dữ liệu trong bộ nhớ | Quan sát trạng thái sau khi dùng repository hoặc kho lưu trữ thay thế |
| **Spy** | Bọc một đối tượng thật, có thể theo dõi hoặc thay thế một số lời gọi | Trường hợp đặc biệt cần kết hợp hành vi thật và sự quan sát lời gọi |

Trong Mockito, đối tượng được tạo bằng `mock(DiscountPolicy.class)` có thể đóng **vai trò stub** khi ta chỉ dùng `when(...).thenReturn(...)`. Nó đóng **vai trò mock dùng để xác minh tương tác** khi ta gọi `verify(...)`. Tên API `mock` không có nghĩa mọi test dùng đối tượng đó đều phải verify lời gọi.

`spy(realObject)` có thể chạy phương thức thật khi chưa bị stub. Đặc biệt, biểu thức `when(spy.method()).thenReturn(...)` có thể gọi phương thức thật ngay lúc thiết lập stubbing; `doReturn(...).when(spy).method()` tránh điều đó. Vì spy phụ thuộc vào hành vi và cấu trúc của đối tượng thật, hãy dùng có mục đích; đừng biến nó thành cách mặc định để kiểm thử từng phương thức nội bộ.

**Nguyên tắc chọn double:** cần phản hồi cố định thì stub; cần đọc trạng thái thì dùng đối tượng thật hoặc fake; cần chứng minh một lệnh được gửi qua ranh giới thì dùng mock và `verify`. Không cần dùng một loại double cho mọi phụ thuộc trong cùng test.

## 7. Đủ mạnh để bắt lỗi, đủ ít để chịu được refactor

Một test tương tác dễ vỡ thường cố chứng minh **toàn bộ cách triển khai**, thay vì một hành vi mà người dùng hoặc hệ thống tích hợp có thể trông đợi.

Ví dụ, giả sử một test chốt đơn vừa kiểm tra biên nhận, vừa `verify(discounts).discountCents(cart)`, `verify(orders).save(...)`, kiểm tra thứ tự tất cả lời gọi bằng `InOrder`, rồi gọi `verifyNoMoreInteractions`. Nếu sau này chuyển công thức giảm giá sang một object thuần túy hoặc bổ sung thao tác lưu hợp lệ, test có thể thất bại dù hợp đồng nghiệp vụ không đổi.

Hãy đối chiếu:

| Ràng buộc có giá trị | Ràng buộc thường làm test dễ vỡ |
| --- | --- |
| Tổng tiền biên nhận đúng | Bắt buộc gọi một helper tính tiền cụ thể |
| Đơn có trạng thái `PAID` sau thanh toán thành công | Bắt buộc gọi mọi setter theo thứ tự cố định |
| Cổng thanh toán được gọi **đúng một lần** với số tiền đúng | Kiểm tra cả lời gọi chỉ phục vụ tính toán bên trong |
| Đầu vào sai không gây thu tiền hoặc lưu đơn | Mặc định cấm mọi lời gọi bổ sung trên tất cả mock |
| Thứ tự được kiểm tra khi thật sự là hợp đồng (ví dụ phải xác thực trước khi thu tiền) | Dùng `InOrder` với mọi bước dù đổi thứ tự không gây hậu quả |

**Độ mạnh của phép kiểm tra là theo rủi ro:** với phép tính thuần túy, ưu tiên kết quả; với thay đổi dữ liệu, ưu tiên trạng thái quan sát được; với hành động không thể dễ dàng quan sát trực tiếp (như yêu cầu cổng thanh toán hoặc phát sự kiện), ưu tiên xác minh tương tác quan trọng. Khi hành vi có cả đầu ra và tác dụng phụ có rủi ro cao, có thể kết hợp nhiều góc nhìn trong cùng test hoặc tách thành các test có tên rõ ràng.

Không nên khẳng định rằng test trạng thái *luôn* tốt hơn test tương tác, hoặc Mockito *luôn* khiến test mong manh. Điều quyết định là **đang xác minh hợp đồng hay chi tiết cài đặt**.

## 8. Cách chọn góc nhìn trước khi viết test

Khi nhận một yêu cầu, hãy viết câu mô tả hành vi bằng ngôn ngữ nghiệp vụ, rồi đặt ba câu hỏi:

1. **Đầu ra có đủ chứng minh hành vi không?** Nếu có, bắt đầu bằng `assertEquals`, `assertTrue` hoặc `assertThrows`. Không thêm `verify` chỉ để tăng số assertion.
2. **Có trạng thái sau thao tác phải duy trì không?** Đọc trạng thái qua API công khai, đối tượng domain thật hoặc một fake phù hợp. Đừng nhầm dữ liệu đi vào mock với trạng thái đã được lưu thật.
3. **Có tác dụng phụ hoặc tương tác nào là một phần của hợp đồng không?** Xác minh lời gọi cần thiết, tham số và số lần quan trọng bằng Mockito. Kiểm tra thứ tự hoặc việc không gọi chỉ khi yêu cầu đòi hỏi.

Ví dụ áp dụng cho checkout:

| Yêu cầu | Góc nhìn nên ưu tiên | Phép kiểm tra tiêu biểu |
| --- | --- | --- |
| Giảm 1.000 từ 10.000 phải trả biên nhận 9.000 | Kết quả | `assertEquals(9_000L, receipt.amountCents())` |
| Thanh toán thành công phải ghi nhận đơn `PAID` | Trạng thái | Đọc `Order` từ fake và so sánh trạng thái |
| Một lần checkout chỉ gửi một yêu cầu thu tiền | Tương tác | `verify(payments, times(1)).charge(...)` |
| Giảm giá sai phải báo lỗi và không thu tiền | Kết quả + tương tác | `assertThrows(...)` và `verifyNoInteractions(payments)` |
| Tham số `save` phải mang đúng mã đơn và số tiền | Tương tác với dữ liệu | `ArgumentCaptor<Order>` và assertion trên giá trị đã capture |

## 9. Lỗi thường gặp và cách tự rà soát

- **Chỉ stub mà không assert hoặc verify:** Test chạy hết không có nghĩa nó đã chứng minh điều gì. `when(...)` là thiết lập bối cảnh, không phải assertion.
- **Verify mọi lời gọi "cho chắc":** Làm test thất bại khi refactor hợp lệ. Chỉ verify tương tác thuộc hợp đồng quan sát được.
- **Dùng `any()` cho dữ liệu nghiệp vụ quan trọng:** Một lệnh thu tiền với số tiền sai vẫn qua test. Hãy so sánh giá trị chính xác hoặc dùng captor.
- **Gọi capture là kiểm tra trạng thái đã lưu:** Captor quan sát tham số gửi vào `save`, không đọc bản ghi đã được lưu.
- **Dùng fake thay integration test của cơ sở dữ liệu:** Fake kiểm tra logic ghép nối tại unit level; nó không xác nhận cấu hình JPA hay transaction.
- **Dùng spy cho đối tượng đang kiểm thử:** Dễ khiến test bám vào phương thức nội bộ. Ưu tiên test object thật thông qua API công khai.
- **Phụ thuộc vào giá trị mặc định của Mockito:** Mock trả `false`, `0`, `null` hoặc giá trị mặc định khác tùy kiểu trả về; hãy stub rõ khi phản hồi đó ảnh hưởng đến ý nghĩa của test.

Một cách rà soát hữu ích là đặt câu hỏi: **Nếu đổi thuật toán hoặc tách lớp mà kết quả nghiệp vụ giữ nguyên, test này có còn đáng để pass không?** Nếu đáng nhưng hiện lại fail, kiểm tra xem có assertion nào đang ràng buộc chi tiết triển khai.

## 10. Tự luyện tập

**Bài tập A — đầu ra:** Với giỏ hàng 10.000 cent, giảm giá 2.500 cent và thanh toán bị từ chối, hãy viết test xác nhận biên nhận có `amountCents = 7_500` và `status = DECLINED`. Chỉ cần stub phản hồi và assertion trên biên nhận.

**Bài tập B — trạng thái:** Dùng `InMemoryOrderRepository` để xác nhận đơn đã lưu cùng mã khách hàng, số tiền và trạng thái phù hợp. Giải thích vì sao test này chưa xác nhận hệ thống database thật.

**Bài tập C — tương tác:** Với mức giảm vượt tổng tiền, viết test kết hợp `assertThrows` và `verifyNoInteractions(payments, orders)`. Sau đó sửa test khi hợp đồng thay đổi cho phép ghi log kiểm toán: phép verify nào cần được giữ lại?

**Bài tập D — ArgumentCaptor:** Thay `assertEquals` trên đơn trong fake bằng `ArgumentCaptor<Order>` tại `orders.save(...)`. Hãy chỉ ra câu khẳng định nào vẫn giữ nguyên và điều gì không còn được chứng minh.

**Gợi ý tự đánh giá:** A kiểm tra giá trị trả về; B kiểm tra trạng thái của fake sau thao tác; C kiểm tra ngoại lệ và sự vắng mặt của tác dụng phụ bị cấm; D chứng minh dữ liệu truyền vào lệnh lưu, nhưng không chứng minh trạng thái lưu trữ thực tế.

---

**Ghi nhớ:** Đừng bắt đầu test bằng câu hỏi "nên dùng Mockito matcher nào?". Hãy bắt đầu bằng "**hành vi đúng sẽ biểu hiện ra sao?**". Chọn quan sát kết quả, trạng thái hay tương tác tương ứng; sau đó mới chọn JUnit assertion, stub/fake, `verify` hoặc `ArgumentCaptor` làm công cụ để chứng minh hành vi ấy.
