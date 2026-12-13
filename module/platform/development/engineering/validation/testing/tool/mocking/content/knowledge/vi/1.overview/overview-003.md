# Phụ thuộc trực tiếp, phụ thuộc gián tiếp và ranh giới cô lập

Khi viết unit test Java với Mockito, câu hỏi quan trọng không phải là “mock được bao nhiêu đối tượng?”, mà là **đang kiểm thử hành vi của đơn vị nào và cần cô lập đơn vị đó khỏi những tác động nào?** Muốn trả lời chính xác, cần nhận diện phụ thuộc trực tiếp, phụ thuộc gián tiếp và chọn ranh giới cô lập (*isolation boundary*) cho từng loại kiểm thử.

## 1. Phân biệt hai loại phụ thuộc từ góc nhìn đơn vị được kiểm thử

Giả sử `CheckoutService` xử lý thanh toán và lưu đơn hàng:

```mermaid
flowchart LR
    S["CheckoutService<br/>(SUT)"] --> P["PaymentGateway<br/>(phụ thuộc trực tiếp)"]
    S --> R["OrderRepository<br/>(phụ thuộc trực tiếp)"]
    P -. triển khai thật .-> A["StripePaymentGateway"]
    A --> H["HTTP client / API bên ngoài<br/>(phụ thuộc gián tiếp)"]
    R -. triển khai thật .-> J["JdbcOrderRepository"]
    J --> D["DataSource / cơ sở dữ liệu<br/>(phụ thuộc gián tiếp)"]
```

**SUT** (*system under test*) là đơn vị mà bài test muốn xác nhận hành vi, ở đây là `CheckoutService`.

- **Phụ thuộc trực tiếp (direct dependency):** `CheckoutService` làm việc trực tiếp với `PaymentGateway` và `OrderRepository` qua constructor hoặc method. Trong ví dụ, đó là hai interface do service sử dụng.
- **Phụ thuộc gián tiếp (indirect/transitive dependency):** HTTP client, API thanh toán, `DataSource` và cơ sở dữ liệu nằm sau các triển khai thật của hai interface. `CheckoutService` không gọi trực tiếp các đối tượng đó nhưng vẫn có thể bị ảnh hưởng nếu chạy với các triển khai thật.
- **Phụ thuộc ẩn:** Lệnh gọi tĩnh, `new` đối tượng phụ thuộc ngay trong phương thức, đọc đồng hồ hệ thống, biến môi trường hay singleton toàn cục có thể che khuất cả phụ thuộc trực tiếp lẫn chuỗi phụ thuộc phía sau. Chúng khiến việc thay thế tại ranh giới kiểm thử khó hơn.

“Trực tiếp” hay “gián tiếp” luôn **tương đối với SUT**. Nếu chuyển sang test `JdbcOrderRepository`, `DataSource` trở thành phụ thuộc trực tiếp của SUT mới. Một đối tượng cũng có thể là phụ thuộc trực tiếp dù được tạo bằng `new` bên trong SUT; cách khởi tạo không làm thay đổi quan hệ phụ thuộc.

## 2. Ranh giới cô lập là quyết định của từng bài test

Một unit test của `CheckoutService` cần quan sát quyết định nghiệp vụ: giỏ hàng không hợp lệ bị từ chối, thanh toán thành công thì lưu đơn, thanh toán thất bại thì không lưu. Nếu dùng adapter thật, bài test có thể gọi API ngoài hoặc chạm database. Khi đó kết quả bị chi phối bởi mạng, dữ liệu, cấu hình và quyền truy cập thay vì chỉ bởi logic của `CheckoutService`.

Với mục tiêu này, ranh giới hợp lý là:

```text
                  BÊN TRONG BÀI UNIT TEST
  Cart (dữ liệu thật) → CheckoutService (SUT) → Receipt (kết quả thật)
                            │
                 ┌──────────┴─────────┐
                 ▼                    ▼
       PaymentGateway (double)  OrderRepository (double)
  ───────────────── RANH GIỚI CÔ LẬP ─────────────────
       HTTP client / API ngoài       JDBC / database
               (không chạy trong bài unit test này)
```

Thay các cộng tác viên **tại điểm nối trực tiếp** bằng *test double* giúp ngăn cả chuỗi tác động gián tiếp phía sau chúng. Không cần tạo mock riêng cho HTTP client và `DataSource` khi chính adapter thật không được khởi tạo trong bài test này.

Điều đó không có nghĩa mọi phụ thuộc trực tiếp đều phải mock:

| Phụ thuộc | Cách dùng thường hợp lý | Lý do |
| --- | --- | --- |
| Bộ tính toán thuần (`TaxCalculator`, không I/O) | Dùng đối tượng thật | Nhanh, xác định; kiểm thử hành vi qua luồng thực. |
| Cổng gọi API thanh toán | Stub/mock interface | Điều khiển phản hồi và tránh mạng ngoài. |
| Repository trong unit test của service | Mock hoặc fake trong bộ nhớ | Tránh database; quan sát lệnh lưu hoặc trạng thái đã lưu. |
| Đồng hồ thời gian | `Clock.fixed(...)` | Dùng đối tượng thật nhưng thời gian cố định, không cần mock. |
| `DataSource` trong unit test của chính `JdbcOrderRepository` | Test database hoặc cấu hình kiểm thử thích hợp | Đang kiểm thử tích hợp với persistence, cần quan sát SQL và ánh xạ dữ liệu thực. |

Đơn vị “unit” không nhất thiết chỉ gồm một class: có thể giữ lại nhiều lớp domain thuần bên trong ranh giới nếu chúng phối hợp thành hành vi cần kiểm thử. Ranh giới được chọn theo **mục tiêu, độ ổn định và điều cần chứng minh** của bài test.

## 3. Ví dụ Java: tạo đường nối rõ ràng để cô lập

Ví dụ dưới sử dụng Java 17+ (`record`), JUnit 5 và Mockito. `CheckoutService` nhận hai phụ thuộc qua constructor, nên test có thể cấp bản thay thế mà không khởi chạy HTTP hay JDBC.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    public CheckoutService(PaymentGateway paymentGateway,
                           OrderRepository orderRepository) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
        this.orderRepository = Objects.requireNonNull(orderRepository);
    }

    public Receipt checkout(Cart cart) {
        Objects.requireNonNull(cart);
        if (cart.items().isEmpty()) {
            throw new IllegalArgumentException("Giỏ hàng rỗng");
        }

        PaymentResult payment = paymentGateway.charge(cart.id(), cart.total());
        if (!payment.success()) {
            return new Receipt(cart.id(), ReceiptStatus.DECLINED);
        }

        orderRepository.save(
            new Order(cart.id(), cart.total(), payment.transactionId())
        );
        return new Receipt(cart.id(), ReceiptStatus.APPROVED);
    }
}

interface PaymentGateway {
    PaymentResult charge(String cartId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

record Cart(String id, BigDecimal total, List<String> items) {}
record PaymentResult(boolean success, String transactionId) {}
record Order(String cartId, BigDecimal total, String transactionId) {}
enum ReceiptStatus { APPROVED, DECLINED }
record Receipt(String cartId, ReceiptStatus status) {}
```

Đây là ví dụ tối giản để minh họa ranh giới; ứng dụng thực tế còn cần kiểm tra số tiền, giao dịch lặp, lỗi mạng và chính sách nhất quán dữ liệu.

### Unit test bằng Mockito: stub đầu vào, kiểm tra kết quả và tương tác cần thiết

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway paymentGateway;
    @Mock OrderRepository orderRepository;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(paymentGateway, orderRepository);
    }

    @Test
    void thanhToanThanhCongThiLuuDonHang() {
        Cart cart = new Cart("cart-17", new BigDecimal("125000"), List.of("sach"));
        when(paymentGateway.charge(eq("cart-17"), eq(cart.total())))
            .thenReturn(new PaymentResult(true, "tx-9"));

        Receipt receipt = service.checkout(cart);

        assertEquals(ReceiptStatus.APPROVED, receipt.status());
        ArgumentCaptor<Order> savedOrder = ArgumentCaptor.forClass(Order.class);
        verify(orderRepository).save(savedOrder.capture());
        assertEquals(new Order("cart-17", cart.total(), "tx-9"),
                     savedOrder.getValue());
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuDon() {
        Cart cart = new Cart("cart-18", new BigDecimal("25000"), List.of("but"));
        when(paymentGateway.charge(anyString(), any(BigDecimal.class)))
            .thenReturn(new PaymentResult(false, null));

        Receipt receipt = service.checkout(cart);

        assertEquals(ReceiptStatus.DECLINED, receipt.status());
        verify(orderRepository, never()).save(any(Order.class));
    }

    @Test
    void gioHangRongBiChanTruocMoiTacDongNgoai() {
        Cart cart = new Cart("cart-empty", BigDecimal.ZERO, List.of());

        assertThrows(IllegalArgumentException.class, () -> service.checkout(cart));
        verifyNoInteractions(paymentGateway, orderRepository);
    }
}
```

Trong bài test này:

1. `@Mock` tạo các test double cho **hai phụ thuộc trực tiếp**. Vì `CheckoutService` nhận chúng qua constructor, không có adapter HTTP/JDBC thật nào tham gia.
2. `when(...).thenReturn(...)` cấu hình **stubbing** cho kết quả cổng thanh toán. `eq(...)` so khớp giá trị cụ thể; `anyString()` và `any(BigDecimal.class)` cho phép dữ liệu phù hợp với kiểu. Khi trộn matcher với đối số trong cùng lời gọi Mockito, hãy dùng matcher cho tất cả các đối số của lời gọi đó.
3. `assertEquals(...)` kiểm tra **đầu ra công khai**. `verify(orderRepository).save(...)` kiểm tra tương tác có ý nghĩa nghiệp vụ: thanh toán thành công phải tạo một lệnh lưu. Theo mặc định, `verify(mock).method(...)` mong đợi đúng một lần gọi khớp.
4. `ArgumentCaptor<Order>` kiểm tra **dữ liệu được chuyển qua ranh giới** mà repository nhận, thay vì bắt test phụ thuộc vào cách `CheckoutService` tạo các biến trung gian.
5. `never()` bảo vệ quy tắc “từ chối thanh toán thì không lưu đơn”; `verifyNoInteractions(...)` bảo vệ quy tắc “giỏ hàng rỗng phải được chặn trước mọi tác động ngoài”. Chỉ kiểm tra sự vắng mặt của lời gọi khi đó là một phần của yêu cầu nghiệp vụ.

Lưu ý: bản thân Mockito `@Mock` có thể dùng để *stub* phản hồi (`when`) và/hoặc làm *mock* theo nghĩa xác minh tương tác (`verify`). Tên annotation không tự quyết định vai trò kiểm thử của double.

## 4. Khi nào thay mock bằng fake, stub hoặc spy?

*Test double* là tên chung cho đối tượng thay thế trong test. Việc chọn loại double tác động trực tiếp đến độ bền của bài test.

| Loại | Vai trò chính | Ví dụ trong ranh giới của `CheckoutService` |
| --- | --- | --- |
| **Stub** | Cung cấp câu trả lời đã định sẵn, không cần kiểm tra cách được gọi. | `PaymentGateway` trả về `PaymentResult(true, "tx-9")`. |
| **Mock** | Ghi nhận và xác minh tương tác có ý nghĩa. | Xác minh `OrderRepository.save(...)` nhận đúng đơn cần lưu. |
| **Fake** | Thực thi bản đơn giản nhưng có hành vi/trạng thái hữu ích. | Repository trong bộ nhớ lưu các `Order` vào `List`. |
| **Spy** | Bọc đối tượng thật để quan sát hoặc thay thế một phần hành vi. | Theo dõi phương thức của adapter thật trong trường hợp đặc biệt; thận trọng với I/O và trạng thái thật. |

Ví dụ chọn **fake** để xác minh trạng thái đã lưu, không buộc bài test phải gọi `verify`:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderRepository implements OrderRepository {
    final List<Order> savedOrders = new ArrayList<>();

    @Override
    public void save(Order order) {
        savedOrders.add(order);
    }
}
```

Có thể truyền `new InMemoryOrderRepository()` vào service, rồi kiểm tra `savedOrders` sau khi `checkout`. Fake phù hợp nếu nhiều test cần trạng thái nhất quán qua nhiều lời gọi; đổi lại, fake phải được bảo trì để giữ đúng phần hợp đồng mà test dựa vào. Với spy của Mockito, `when(spy.method())` có thể thực thi phương thức thật ngay lúc cấu hình; nếu cần stub spy thì thường ưu tiên `doReturn(...).when(spy).method()`, đồng thời tránh spy lên adapter có tác dụng ngoài không mong muốn.

## 5. Cùng một hệ thống, các bài test đặt ranh giới khác nhau

| Bài test cần chứng minh điều gì? | SUT và ranh giới phù hợp | Cần kiểm chứng thêm ở đâu? |
| --- | --- | --- |
| Thanh toán bị từ chối thì `CheckoutService` không lưu đơn. | `CheckoutService` thật; thay `PaymentGateway`, `OrderRepository` bằng double. | Không cần gọi HTTP hay SQL trong test này. |
| `StripePaymentGateway` chuyển đúng request, xử lý mã HTTP và lỗi mạng. | Adapter thật; dùng HTTP test server hoặc stub ở ranh giới HTTP. | Contract/integration test với API provider khi cần. |
| `JdbcOrderRepository` ánh xạ đúng `Order` và thực thi SQL. | Repository thật; dùng database kiểm thử. | Integration test với engine/schema phù hợp. |
| Quy trình checkout hoạt động khi nối tất cả thành phần. | Nhiều thành phần thật trong test tích hợp hoặc end-to-end. | Môi trường dịch vụ và dữ liệu kiểm thử có kiểm soát. |

Một unit test xanh không chứng minh hệ thống tích hợp đúng với database hoặc dịch vụ ngoài. Ngược lại, chỉ có integration test cũng có thể khiến lỗi logic nghiệp vụ khó xác định vì quá nhiều thành phần cùng tham gia. Các mức kiểm thử bổ sung bằng chứng cho nhau.

## 6. Những lỗi thường gặp khi vạch ranh giới

**Mock sâu theo chuỗi gọi.** Ví dụ `when(order.getCustomer().getProfile().getTier())...` buộc test biết cấu trúc sâu của cộng tác viên. Nếu chỉ cần một dữ liệu để tính giảm giá, hãy cấp một đối tượng giá trị thật hoặc tạo một cổng trực tiếp trả về thông tin cần thiết. Mockito hỗ trợ *deep stubs*, nhưng lạm dụng làm test gắn chặt với cấu trúc lời gọi.

**Mock lớp thuần và xác minh mọi getter.** Các phép tính có đầu vào xác định, không gây tác dụng ngoài thường nên chạy thật. Việc `verify` từng getter/setter chỉ kiểm tra cơ chế nội bộ và dễ vỡ khi refactor dù hành vi công khai vẫn đúng.

**Khởi tạo adapter thật bên trong SUT.** Nếu `CheckoutService` tự `new StripePaymentGateway(...)` hoặc tự mở kết nối database, test khó thay thế phụ thuộc tại chỗ nối. Ưu tiên constructor injection hoặc một điểm cung cấp phụ thuộc rõ ràng; từ đó test có thể giữ nguyên SUT và thay adapter ở mép ngoài.

**Chặn thiếu tác động gián tiếp.** Mock repository nhưng dùng payment gateway thật vẫn có thể gọi API. Hãy duyệt đường đi từ SUT đến các tác động ngoài (mạng, database, filesystem, đồng hồ, hàng đợi, luồng chạy) và chủ động quyết định đường nào được phép hoạt động trong bài test.

**Xác minh quá mức.** `verifyNoMoreInteractions(...)`, số lần gọi hàm nội bộ và thứ tự mọi lời gọi chỉ thích hợp khi chính những chi tiết đó là hợp đồng cần bảo đảm. Nếu thay implementation mà cùng đầu ra và cùng tác động nghiệp vụ, test nên tiếp tục đúng.

**Dùng mock làm bằng chứng cho SQL/HTTP thật.** Một mock trả dữ liệu được cấu hình chứng minh cách service *phản ứng với dữ liệu*, không chứng minh adapter có thể lấy dữ liệu ấy từ bên ngoài. Cần kiểm tra adapter ở ranh giới riêng.

## 7. Tự áp dụng khi thiết kế test

Trước khi thêm `@Mock`, hãy trả lời theo thứ tự:

1. **SUT là gì?** Nêu hành vi cụ thể cần kiểm tra bằng một câu, ví dụ “Thanh toán bị từ chối thì không lưu đơn”.
2. **Đường gọi đi đâu?** Vẽ phụ thuộc trực tiếp và các đường gián tiếp dẫn đến I/O, thời gian, cấu hình hoặc trạng thái dùng chung.
3. **Giữ thành phần nào chạy thật?** Ưu tiên dữ liệu, quy tắc domain và phép tính thuần khi chúng giúp kiểm chứng hành vi cần thấy.
4. **Đặt double ở đâu?** Thường tại cổng trực tiếp bao bọc tác động ngoài; dùng stub cho phản hồi, mock/captor cho tương tác hợp đồng, fake khi muốn quan sát trạng thái.
5. **Khẳng định điều gì?** Ưu tiên kết quả công khai và tác động quan trọng. Chỉ verify lời gọi, số lần hoặc thứ tự khi yêu cầu thực sự phụ thuộc vào chúng.
6. **Lỗ hổng bằng chứng còn ở đâu?** Dành integration/contract test cho adapter, database hoặc API mà unit test đã cô lập.

**Bài tập ngắn:** `ReportService` gọi trực tiếp `ReportRepository`; triển khai `JdbcReportRepository` dùng `DataSource`, còn `ReportService` dùng `Clock` để ghi thời điểm xuất báo cáo. Trong unit test về quy tắc “không xuất báo cáo khi danh sách trống”, đâu là phụ thuộc trực tiếp, đâu là gián tiếp và cần mock gì? **Gợi ý đáp án:** `ReportRepository` và `Clock` là trực tiếp; `DataSource`/database là gián tiếp. Có thể thay repository bằng mock (để xác nhận không lưu khi đầu vào rỗng) và dùng `Clock.fixed(...)` cho thời gian; không cần mock `DataSource` vì adapter JDBC không tham gia bài unit test đó.

Khi xác định được ranh giới phù hợp, Mockito trở thành công cụ có chủ đích: **stub để kiểm soát tình huống, verify hoặc `ArgumentCaptor` để chứng minh tác động nghiệp vụ**, và giữ các chi tiết triển khai tự do thay đổi trong những lần refactor sau.
