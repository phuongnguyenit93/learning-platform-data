# Tách logic nghiệp vụ thuần khỏi thao tác nhập xuất

Trong unit test Java, Mockito giúp ta thay repository, HTTP client, message publisher hoặc những cộng tác viên khác bằng test double. Tuy nhiên, nếu một method vừa truy vấn dữ liệu, vừa đọc đồng hồ, tính quy tắc giá và gửi thông báo, bài test dễ trở thành một chuỗi `when(...)`, `verify(...)` dài chỉ để kiểm tra một phép tính đơn giản.

Cách thiết kế dễ kiểm thử hơn là **tách logic nghiệp vụ thuần** (*pure business logic*) khỏi **thao tác nhập xuất** (*I/O*). Phần thuần nhận dữ liệu đầu vào và trả kết quả có thể dự đoán, không phụ thuộc database, mạng hoặc thời điểm chạy. Phần điều phối chịu trách nhiệm lấy dữ liệu, gọi logic thuần và thực hiện những tác dụng phụ cần thiết.

Tư duy này thường được gọi là **functional core, imperative shell**: *lõi chức năng thuần, lớp vỏ thực hiện lệnh*. Ta không cần chuyển toàn bộ ứng dụng sang lập trình hàm. Với Java và Mockito, đây là một cách thực dụng để **giảm số mock cần thiết**, tăng độ rõ ràng của unit test và tránh ràng buộc test vào chi tiết triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tính toán nghiệp vụ, quyết định nghiệp vụ và các tác vụ I/O có tác dụng phụ.
2. Nhận diện những phụ thuộc ẩn như `Instant.now()`, `System.getenv(...)`, HTTP client hoặc repository được gọi trong hàm tính toán.
3. Thiết kế một **hàm nghiệp vụ thuần** với đầu vào và đầu ra rõ ràng, có tính quyết định.
4. Tách **application service** điều phối đọc/ghi dữ liệu ra khỏi lớp áp dụng quy tắc.
5. Viết test JUnit 5 **không cần Mockito** cho lõi nghiệp vụ, và dùng Mockito **chỉ tại ranh giới I/O**.
6. Kiểm tra ngoại lệ, tác dụng phụ và sự khác biệt giữa unit test với integration test.
7. Refactor dần từ mã trộn nhiều trách nhiệm mà không làm thay đổi hợp đồng nghiệp vụ.

## 2. Hai loại công việc trong cùng một use case

Giả sử ứng dụng cần báo giá đơn hàng: đọc đơn từ kho dữ liệu, xác định có được giảm giá hay không, tính phí giao hàng rồi phát sự kiện báo giá. Hãy phân biệt:

| Công việc | Thuộc phần nào? | Vì sao? |
| --- | --- | --- |
| Đọc đơn hàng từ database/API | **I/O** | Kết quả phụ thuộc trạng thái ngoài process; có thể timeout hoặc lỗi kết nối |
| Lấy thời điểm hiện tại | **Nguồn dữ liệu bên ngoài** | Cùng một lệnh gọi tại hai thời điểm có thể cho kết quả khác |
| Kiểm tra khách hàng GOLD và chương trình còn hiệu lực | **Quy tắc nghiệp vụ thuần** nếu thời điểm được truyền vào | Cùng đầu vào luôn dẫn đến cùng kết luận |
| Tính phần trăm giảm giá, phí giao hàng, tổng thanh toán | **Tính toán thuần** | Chỉ cần các giá trị đầu vào |
| Gửi sự kiện báo giá tới message broker | **I/O có tác dụng phụ** | Tác động tới thành phần khác, có thể thất bại |
| Đọc cấu hình từ môi trường hoặc filesystem | **I/O/cấu hình** | Phụ thuộc môi trường chạy; giá trị cần được cung cấp cho logic |
| Ghi log, metric hoặc audit ra ngoài | **Tác dụng phụ** | Có thể gọi từ lớp vỏ thay vì cài trực tiếp vào phép tính |

**Không phải mọi lời gọi method đều là I/O.** Tạo `new PriceQuote(...)`, xử lý `List` bất biến, so sánh `Instant` đã cho hoặc gọi một hàm thuần khác vẫn là công việc của lõi thuần. Ngược lại, `Instant.now()` không phải thao tác mạng nhưng vẫn là nguồn dữ liệu thay đổi theo thời gian.

### “Thuần” có nghĩa gì?

Một hàm được xem là thuần theo nghĩa thực hành khi:

- **Tính quyết định:** với cùng giá trị đầu vào, nó trả cùng kết quả hoặc cùng lỗi có thể xác định.
- **Không có tác dụng phụ quan sát được:** không gọi mạng, ghi database, thay đổi biến toàn cục hoặc sửa đối tượng đầu vào.
- **Phụ thuộc được thể hiện qua tham số:** quy tắc không lén đọc đồng hồ, cấu hình môi trường hay trạng thái singleton.

Một hàm thuần **có thể trả một giá trị mô tả hành động cần thực hiện**; việc thực sự gửi email hoặc lưu dữ liệu nên đặt ở lớp vỏ. Hàm cũng có thể ném ngoại lệ có tính quyết định cho dữ liệu không hợp lệ; ngoại lệ ấy khác với lỗi mạng phụ thuộc môi trường.

## 3. Dấu hiệu thiết kế trộn logic và I/O

Ví dụ dưới đây dùng các API giả định để minh họa một service trước khi refactor:

```java
final class LegacyQuoteService {
    private final OrderRepository orders;
    private final EventClient events;

    LegacyQuoteService(OrderRepository orders, EventClient events) {
        this.orders = orders;
        this.events = events;
    }

    long quoteAndPublish(String orderId) {
        OrderEntity order = orders.load(orderId); // I/O
        java.time.Instant now = java.time.Instant.now(); // Thời gian ẩn

        long discount = 0;
        if (order.isGold()
                && order.isPromotionEnabled()
                && now.isBefore(order.getPromotionEndsAt())) {
            discount = order.getSubtotalVnd() / 10;
        }

        long afterDiscount = order.getSubtotalVnd() - discount;
        long shipping = afterDiscount >= 300_000L ? 0L : 25_000L;
        long total = afterDiscount + shipping;

        events.publish(orderId, total); // I/O
        return total;
    }
}
```

Các kiểu `OrderRepository`, `OrderEntity` và `EventClient` ở đoạn này là **API minh họa của hệ thống giả định**, không phải lớp có sẵn trong Mockito. Mục tiêu là chỉ ra bốn việc đang nằm chung trong một method:

1. Đọc dữ liệu từ nguồn ngoài.
2. Lấy thời gian hiện tại.
3. Ra quyết định và tính giá.
4. Phát sự kiện ra hệ thống khác.

Để kiểm thử nhánh “ưu đãi hết hạn”, người viết test có thể phải dựng entity, stub repository, điều khiển đồng hồ hệ thống và chặn event publisher. Nếu phép tính thay đổi nhưng I/O không thay đổi, các bước mô phỏng ấy vẫn xuất hiện. Điều này khiến **độ phức tạp của test lớn hơn độ phức tạp của quy tắc cần bảo vệ**.

Vấn đề không phải riêng câu lệnh `when(...)`. Gốc rễ là **logic tính giá không tồn tại độc lập với I/O**, nên test không thể gọi trực tiếp quy tắc và kiểm tra kết quả.

## 4. Hướng refactor: functional core và imperative shell

Tách theo hai phần:

**Functional core — lõi nghiệp vụ thuần**

- Nhận giá trị đầu vào như số tiền, hạng khách hàng, thời điểm và hạn chương trình.
- Thực hiện validation và tính toán.
- Trả về giá trị kết quả bất biến, ví dụ `PriceQuote`.
- Không biết database, message broker hay thời gian hệ thống được đọc bằng cách nào.

**Imperative shell — lớp vỏ điều phối**

- Nhận yêu cầu từ controller, job hoặc handler.
- Dùng repository/API để lấy dữ liệu cần thiết.
- Lấy thời gian từ `Clock` hoặc nguồn thời gian thích hợp.
- Gọi lõi thuần với dữ liệu đã chuẩn bị.
- Thực hiện xuất dữ liệu, lưu kết quả hoặc phát thông báo.
- Quyết định cách xử lý lỗi I/O, retry, transaction hoặc idempotency ở tầng thích hợp.

```mermaid
flowchart LR
    U["Controller / job"] --> S["QuoteService (imperative shell)"]
    S --> R["OrderReader (port I/O)"]
    S --> C["Clock: nguồn thời gian"]
    R -. "Production" .-> DB["Database / API"]
    S --> P["PricingPolicy.calculate (pure core)"]
    P --> Q["PriceQuote bất biến"]
    Q --> S
    S --> E["QuotePublisher (port I/O)"]
    E -. "Production" .-> MQ["Broker / notification"]
```

Khi kiểm thử:

- **Unit test lõi:** truyền `OrderFacts` và `Instant` thật, assert `PriceQuote`; **không cần mock**.
- **Unit test lớp vỏ:** dùng mock cho `OrderReader` và `QuotePublisher`, dùng `Clock.fixed(...)` để có thời gian cố định; chạy `PricingPolicy` thật.
- **Integration test:** kiểm tra adapter thật có đọc database, ghi broker hoặc xử lý mapping chính xác không.

Đây là phân chia theo **trách nhiệm**, không yêu cầu phải có đúng hai class trong mọi ứng dụng.

## 5. Thiết kế các giá trị đầu vào và đầu ra bất biến

Để tập trung vào nguyên tắc, ví dụ Java 17+ sử dụng `record`, `enum` và `Instant`. Bốn dữ kiện đầu vào sẽ được xem là đã lấy từ hệ thống khác:

```java
import java.time.Instant;

enum CustomerTier {
    STANDARD,
    GOLD
}

record OrderFacts(
        String orderId,
        long subtotalVnd,
        CustomerTier tier,
        boolean promotionEnabled,
        Instant promotionEndsAt) {
}

record PriceQuote(
        String orderId,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {
}
```

Các kiểu ở đây có trường là `String`, `long`, `enum`, `boolean` và `Instant` — những giá trị bất biến thích hợp cho đầu vào của hàm thuần. `record` chỉ bảo đảm **bất biến nông**: nếu trường là một `List` hoặc một đối tượng có thể sửa, cần chủ động sao chép/phòng vệ để tránh đầu vào bị thay đổi ngoài ý muốn.

Ví dụ định nghĩa rõ quy tắc:

- Chỉ khách hàng `GOLD`, chương trình đã bật và **thời điểm hiện tại trước hạn kết thúc** mới được giảm 10% tiền hàng.
- Giảm giá làm tròn xuống số đồng nguyên: `subtotalVnd / 10`.
- Phí giao hàng bằng **0 VND** nếu tiền hàng **sau giảm giá** từ 300.000 VND trở lên; nếu thấp hơn thì **25.000 VND**.
- Thời điểm **đúng bằng hạn kết thúc** được coi là hết hiệu lực.
- Đơn có tiền hàng không dương, thiếu mã đơn, hạng khách hoặc hạn chương trình sẽ bị từ chối.

Quy tắc về ranh giới thời gian, cách làm tròn và thứ tự áp dụng phí cần được thống nhất với nghiệp vụ. Chúng được đặt minh bạch trong ví dụ này để test có thể kiểm tra chính xác.

## 6. Viết lõi thuần không gọi I/O

```java
import java.time.Instant;
import java.util.Objects;

final class PricingPolicy {
    private PricingPolicy() {
        // Lớp chỉ chứa phép tính; không cần tạo instance.
    }

    static PriceQuote calculate(OrderFacts order, Instant now) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(now, "now");

        if (order.orderId() == null || order.orderId().isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        if (order.subtotalVnd() <= 0) {
            throw new IllegalArgumentException("Tiền hàng phải dương");
        }
        Objects.requireNonNull(order.tier(), "tier");
        Objects.requireNonNull(order.promotionEndsAt(), "promotionEndsAt");

        boolean eligible =
                order.tier() == CustomerTier.GOLD
                && order.promotionEnabled()
                && now.isBefore(order.promotionEndsAt());

        long discountVnd = eligible ? order.subtotalVnd() / 10 : 0L;
        long afterDiscount = order.subtotalVnd() - discountVnd;
        long shippingVnd = afterDiscount >= 300_000L ? 0L : 25_000L;
        long totalVnd = Math.addExact(afterDiscount, shippingVnd);

        return new PriceQuote(
                order.orderId(), discountVnd, shippingVnd, totalVnd);
    }
}
```

Lõi này **không có `@Mock`, `@InjectMocks`, `System.getenv`, `Instant.now`, repository, HTTP hay publisher**. Nó chỉ tính toán từ đầu vào và trả `PriceQuote`. Với cùng `OrderFacts` và `Instant`, kết quả sẽ giống nhau.

`Math.addExact(...)` khiến trường hợp tràn số học bị phát hiện bằng ngoại lệ thay vì âm thầm trả giá trị sai. Ở hệ thống tài chính thực tế, cần xem xét kiểu biểu diễn tiền, giới hạn dữ liệu, quy tắc làm tròn và chính sách lỗi theo domain; `long` đơn vị VND chỉ là lựa chọn minh họa.

## 7. Unit test lõi thuần: JUnit 5 không cần Mockito

Vì `PricingPolicy.calculate(...)` không có I/O, các bài test chỉ cần tạo dữ liệu và kiểm tra giá trị. Các test sau sử dụng JUnit Jupiter và chạy được độc lập với Mockito.

```java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PricingPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-08-01T10:00:00Z");
    private static final Instant ENDS_LATER =
            Instant.parse("2026-09-01T00:00:00Z");

    @Test
    void goldTrongHanDuocGiamGiaVaMienShip() {
        OrderFacts order = new OrderFacts(
                "O-101", 400_000L, CustomerTier.GOLD, true, ENDS_LATER);

        PriceQuote actual = PricingPolicy.calculate(order, NOW);

        assertEquals(
                new PriceQuote("O-101", 40_000L, 0L, 360_000L),
                actual);
    }

    @Test
    void tinhPhiShipTheoTienSauGiamGia() {
        OrderFacts order = new OrderFacts(
                "O-102", 300_000L, CustomerTier.GOLD, true, ENDS_LATER);

        PriceQuote actual = PricingPolicy.calculate(order, NOW);

        // Sau giảm chỉ còn 270.000 VND < 300.000 VND.
        assertEquals(
                new PriceQuote("O-102", 30_000L, 25_000L, 295_000L),
                actual);
    }

    @Test
    void dungNgayHanKetThucThiKhongDuocGiam() {
        OrderFacts order = new OrderFacts(
                "O-103", 400_000L, CustomerTier.GOLD, true, NOW);

        assertEquals(
                new PriceQuote("O-103", 0L, 0L, 400_000L),
                PricingPolicy.calculate(order, NOW));
    }

    @Test
    void standardKhongDuocGiamDuKhuyenMaiDangBat() {
        OrderFacts order = new OrderFacts(
                "O-104", 200_000L, CustomerTier.STANDARD,
                true, ENDS_LATER);

        assertEquals(
                new PriceQuote("O-104", 0L, 25_000L, 225_000L),
                PricingPolicy.calculate(order, NOW));
    }

    @Test
    void tienHangKhongHopLeBiTuChoi() {
        OrderFacts order = new OrderFacts(
                "O-105", 0L, CustomerTier.GOLD, true, ENDS_LATER);

        assertThrows(
                IllegalArgumentException.class,
                () -> PricingPolicy.calculate(order, NOW));
    }
}
```

Mỗi test chỉ quan tâm **một quy tắc hoặc ranh giới**. Không có stubbing dài, không verify getter, không khởi động server và không cần can thiệp đồng hồ hệ thống.

Đáng chú ý:

- Test 300.000 VND xác minh **ngưỡng miễn phí vận chuyển phải xét sau giảm giá**, tránh lỗi tính trên tiền hàng ban đầu.
- Test `now == promotionEndsAt` bảo vệ quy định hết hạn ở chính ranh giới, không phụ thuộc giờ chạy test.
- Test hạng `STANDARD` phân biệt điều kiện hạng khách với cờ bật khuyến mãi.
- Test dữ liệu sai kiểm tra một **bất biến nghiệp vụ** mà không lôi repository hay publisher vào.

Khi bổ sung quy tắc mới, ta có thể thêm các test lõi tương ứng mà không phải mở rộng đồ thị mock.

## 8. Đặt I/O vào application service

Bây giờ viết phần điều phối. Nó biết cách gọi các **cổng I/O** nhưng không chứa công thức tính giá.

```java
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

interface OrderReader {
    Optional<OrderFacts> findById(String orderId);
}

interface QuotePublisher {
    void publish(PriceQuote quote);
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String orderId) {
        super("Không tìm thấy đơn hàng: " + orderId);
    }
}

final class QuoteService {
    private final OrderReader orders;
    private final QuotePublisher publisher;
    private final Clock clock;

    QuoteService(OrderReader orders, QuotePublisher publisher, Clock clock) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    PriceQuote quoteAndPublish(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }

        OrderFacts facts = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        PriceQuote quote = PricingPolicy.calculate(facts, clock.instant());
        publisher.publish(quote);
        return quote;
    }
}
```

Phần này có **hai thao tác I/O thực**: đọc đơn và phát báo giá. `Clock` là nguồn dữ liệu thời gian, được truyền qua constructor để test điều khiển được. `PricingPolicy.calculate(...)` vẫn chạy thật trong service.

Một số lựa chọn thuộc hợp đồng của ứng dụng:

- Không tìm thấy đơn thì ném `OrderNotFoundException`; hệ thống khác có thể trả kết quả lỗi được mô hình hóa bằng value object.
- Chỉ phát báo giá **sau khi** dữ liệu được xác thực và phép tính thành công.
- Nếu `publisher.publish(...)` ném ngoại lệ, method này không trả kết quả thành công. **Chưa có cơ chế transaction, retry hoặc outbox** trong ví dụ; đó là trách nhiệm cần thiết kế riêng nếu độ tin cậy phát sự kiện là yêu cầu.

### Lắp dependency trong production

```java
// Tại composition root; các adapter dưới đây là API giả định.
OrderReader orders = new DatabaseOrderReader(dataSource);
QuotePublisher publisher = new BrokerQuotePublisher(messageClient);
Clock clock = Clock.systemUTC();
QuoteService service = new QuoteService(orders, publisher, clock);
```

Những lớp `DatabaseOrderReader`, `BrokerQuotePublisher`, biến `dataSource` và `messageClient` trong đoạn cấu hình chỉ minh họa điểm lắp ghép; không nằm trong các class tự chứa của ví dụ trên. Constructor injection cho phép unit test thay hai adapter I/O bằng mock và truyền đồng hồ cố định.

## 9. Unit test lớp vỏ: Mockito chỉ ở ranh giới I/O

Các test JUnit 5 tiếp theo dùng `@Mock` cho `OrderReader` và `QuotePublisher`. Đối với thời gian, `Clock.fixed(...)` là một **đối tượng thật có hành vi ổn định**, đơn giản hơn mock từng lời gọi của `Clock`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    private static final Instant NOW =
            Instant.parse("2026-08-01T10:00:00Z");
    private static final Instant ENDS_LATER =
            Instant.parse("2026-09-01T00:00:00Z");

    @Mock OrderReader orders;
    @Mock QuotePublisher publisher;

    QuoteService service;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        service = new QuoteService(orders, publisher, clock);
    }

    @Test
    void timDonTinhGiaVaPhatDungKetQua() {
        OrderFacts facts = new OrderFacts(
                "O-101", 400_000L, CustomerTier.GOLD, true, ENDS_LATER);
        when(orders.findById("O-101")).thenReturn(Optional.of(facts));

        PriceQuote actual = service.quoteAndPublish("O-101");

        PriceQuote expected =
                new PriceQuote("O-101", 40_000L, 0L, 360_000L);
        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void khongTimThayDonThiKhongPhatBaoGia() {
        when(orders.findById("O-404")).thenReturn(Optional.empty());

        assertThrows(
                OrderNotFoundException.class,
                () -> service.quoteAndPublish("O-404"));

        verifyNoInteractions(publisher);
    }

    @Test
    void maDonRongKhongGoiHeThongNgoai() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quoteAndPublish(" "));

        verifyNoInteractions(orders, publisher);
    }
}
```

Ở đây:

1. `QuoteService` và `PricingPolicy` đều **thật**; test có thể phát hiện sai phép tính trong đường đi thành công.
2. Repository là mock: chỉ stub `findById(...)` ở đúng test cần lấy dữ liệu.
3. Publisher là mock: do method `void` thành công không cần stub, chỉ `verify(publisher).publish(expected)` để bảo vệ tác dụng phụ quan trọng.
4. `Clock.fixed(...)` bảo đảm kết quả không đổi khi chạy ở thời điểm khác.
5. Các nhánh thất bại kiểm tra **không phát sự kiện**; chúng không stub những lời gọi sẽ không xảy ra.

Ví dụ test đầu kiểm tra phép tính lần nữa để xác minh cách lớp vỏ phối hợp các thành phần. Trong ứng dụng lớn, có thể giữ **nhiều test biên** ở `PricingPolicyTest` và chỉ một vài test orchestration ở `QuoteServiceTest`, tránh lặp lại ma trận nghiệp vụ đầy đủ tại hai tầng.

## 10. Nên dùng Mockito ở đâu, và không dùng ở đâu?

| Đối tượng cần kiểm tra | Dùng test double? | Cách kiểm tra thường phù hợp |
| --- | --- | --- |
| `PricingPolicy.calculate(...)` — quy tắc thuần | **Không** | Gọi trực tiếp, assert giá trị/ngoại lệ |
| `OrderFacts`, `PriceQuote` — value object | **Không** | Tạo `new record(...)` thật |
| `OrderReader` trong unit test `QuoteService` | **Có thể mock/fake** | Stub dữ liệu đầu vào đúng kịch bản |
| `QuotePublisher` trong unit test `QuoteService` | **Mock** | Verify phát đúng nội dung và không phát ở nhánh lỗi |
| `Clock` | Thường **không cần mock** | Dùng `Clock.fixed(...)` |
| `DatabaseOrderReader` thật | Không thay bằng mock khi kiểm tra adapter | Integration test với dữ liệu và hạ tầng kiểm soát được |
| `BrokerQuotePublisher` thật | Không thay bằng mock khi kiểm tra tích hợp | Integration/contract test theo yêu cầu |

Mockito là phương tiện cô lập dependency chứ không phải thước đo chất lượng test. Việc một test không dùng Mockito **có thể là lợi thế**: nếu đối tượng cần kiểm tra thuần và dễ tạo, dùng đối tượng thật sẽ cho tín hiệu mạnh hơn và ít thiết lập hơn.

## 11. Nguồn thời gian, ngẫu nhiên và cấu hình: biến chúng thành đầu vào

### 11.1. Thời gian

Không nên viết trực tiếp `Instant.now()` bên trong phép tính `PricingPolicy`. Khi logic phụ thuộc hạn chương trình, mỗi lần test chạy có thể cho kết quả khác.

Thay vì:

```java
boolean active = Instant.now().isBefore(promotionEndsAt);
```

Hãy tính từ tham số:

```java
boolean active = now.isBefore(promotionEndsAt);
```

Và để lớp vỏ cung cấp `clock.instant()`. Như vậy ranh giới đúng giờ hết hạn có thể được kiểm tra bằng `Instant` cố định.

### 11.2. Random và mã định danh

Nếu quy tắc nghiệp vụ phụ thuộc một mã được sinh ngẫu nhiên, hãy tách **nguồn sinh mã** khỏi **quy tắc quyết định với mã ấy**. Ví dụ lớp vỏ dùng `OrderIdGenerator` hoặc `Supplier<String>` rồi truyền mã đã tạo vào lõi. Không cần mock static `UUID.randomUUID()` để kiểm thử mọi quy tắc nghiệp vụ.

### 11.3. Cấu hình và feature flag

Lời gọi `System.getenv("PROMO_PERCENT")` trong hàm thuần sẽ đưa môi trường chạy vào kết quả. Có thể đọc và kiểm tra cấu hình một lần ở điểm khởi tạo, biểu diễn bằng một đối tượng bất biến như `PricingSettings` và truyền cấu hình vào `PricingPolicy.calculate(...)`. Nếu tỉ lệ giảm là dữ liệu nghiệp vụ thay đổi theo thời gian, adapter cung cấp cấu hình đúng thời điểm; lõi vẫn chỉ nhận **giá trị đã xác định**.

Đưa nguồn dữ liệu thành tham số giúp test không cần thay biến môi trường, đồng hồ toàn cục hoặc trạng thái tĩnh của JVM.

## 12. Những sai lầm thường gặp sau khi tách

| Sai lầm | Vì sao chưa đạt mục tiêu | Hướng xử lý |
| --- | --- | --- |
| Đưa phép tính sang class khác nhưng class mới vẫn gọi repository | Chỉ đổi vị trí I/O, chưa tạo lõi thuần | Truyền dữ liệu đã đọc vào hàm tính toán |
| Đưa `Instant.now()` vào một helper static gọi từ lõi | Phụ thuộc thời gian vẫn bị ẩn | Truyền `Instant now` hoặc lấy `Clock` ở lớp vỏ |
| Mock luôn `PricingPolicy` trong test `QuoteService` và không test lõi | Không kiểm tra quy tắc thật trên đường đi | Test lõi trực tiếp; chỉ mock ranh giới I/O |
| Mock cả `OrderFacts` và các getter | Test phụ thuộc vào cấu trúc thay vì giá trị | Dùng record/value object thật |
| Dùng `RETURNS_DEEP_STUBS` cho chuỗi repository nhiều tầng | Test phải biết chi tiết object graph | Dùng port cung cấp đúng dữ liệu cần thiết |
| Verify mọi lời gọi nội bộ | Test đỏ khi refactor dù kết quả không đổi | Assert kết quả và verify tác dụng phụ có nghĩa |
| Cho hàm thuần sửa đối tượng đầu vào | Kết quả có thể phụ thuộc thứ tự và trạng thái bên ngoài | Dùng input bất biến hoặc sao chép phòng vệ |
| Cho rằng mock publisher đảm bảo đã gửi sự kiện thật | Mock chỉ xác nhận lệnh gọi trong JVM test | Thêm integration test cho adapter |

Lưu ý về **transaction và độ tin cậy**: sau refactor, lớp vỏ có thể đọc database rồi phát sự kiện. Việc tính giá thuần không tự giải quyết thất bại giữa các bước I/O. Nếu bài toán cần nhất quán giữa ghi database và message broker, hãy xem xét transaction, outbox, retry/idempotency và thiết kế lỗi thích hợp. Đừng dùng `verify(publisher).publish(...)` làm bằng chứng cho tính nhất quán phân tán.

## 13. Refactor từng bước từ code đang trộn trách nhiệm

Với một service đang chạy production, có thể tách dần mà không viết lại toàn bộ:

1. **Chốt hành vi quan sát được.** Liệt kê vài kịch bản: được giảm giá, hết hạn, hạng STANDARD, đúng ngưỡng phí, dữ liệu không hợp lệ, không tìm thấy đơn.
2. **Vẽ ranh giới I/O.** Đánh dấu nơi đọc repository, gọi HTTP, truy cập đồng hồ, ghi dữ liệu và phát event. Ghi rõ dữ liệu logic thực sự cần.
3. **Tạo kiểu đầu vào và kết quả.** Dùng record hoặc immutable DTO, tránh truyền trực tiếp entity có trạng thái/lazy-loading vào lõi nếu nó có thể kích hoạt truy vấn.
4. **Trích xuất phép tính thuần.** Đưa điều kiện, công thức và kiểm tra bất biến vào `PricingPolicy.calculate(...)`, nhận thời gian từ tham số.
5. **Viết unit test lõi** với dữ liệu thật và các giá trị biên; không mock đối tượng đang tính toán.
6. **Rút lớp vỏ gọn lại** để chỉ đọc dữ liệu, gọi lõi rồi thực hiện I/O; đặt các port qua constructor injection.
7. **Viết unit test lớp vỏ** với mock chỉ cho adapter ngoài, kiểm tra trường hợp thành công và không có tác dụng phụ ở nhánh lỗi.
8. **Giữ các integration test cần thiết** cho mapping dữ liệu, truy vấn, broker và hành vi transaction/retry.
9. **Rà soát sau refactor:** khi đổi cách lưu database hoặc cấu trúc entity nhưng quy tắc giá không đổi, `PricingPolicyTest` có còn nguyên không?

Trong thực tế có những quy tắc phụ thuộc nhiều nguồn dữ liệu; việc gom dữ liệu trước có thể cần nhiều bước I/O. Đó vẫn là trách nhiệm hợp lý của lớp vỏ. Đừng ép toàn bộ workflow thành một hàm thuần khổng lồ nếu nó cần vòng lặp tương tác bên ngoài; thay vào đó, tách thành các **bước quyết định thuần** xen giữa các bước I/O có kiểm soát.

## 14. Bài tập tự thực hành

Giả sử `SubscriptionRenewalService` hiện:

- Gọi `subscriptionRepository.load(id)` để tìm gói thuê bao.
- Đọc `LocalDate.now()` để quyết định gói đã quá hạn hay chưa.
- Tính mức phí gia hạn theo loại gói và số ngày trễ.
- Gọi `paymentClient.charge(...)` rồi `notificationClient.send(...)`.

Hãy thiết kế lại thành:

- **`RenewalPolicy.calculate(SubscriptionFacts, LocalDate today)`** — hàm thuần trả `RenewalDecision` có trạng thái đủ điều kiện, phí gia hạn và lý do.
- **`RenewalService`** — lớp vỏ lấy dữ liệu, lấy ngày từ `Clock`, tính quyết định rồi gọi payment/notification khi đủ điều kiện.
- Các **port** cho repository, payment và notification, được inject qua constructor.

Viết ít nhất năm bài test:

| Kịch bản | Loại test nên dùng | Assertion chính |
| --- | --- | --- |
| Gói còn hạn | Unit test lõi, không Mockito | Quyết định không gia hạn hoặc phí theo hợp đồng |
| Gói quá hạn đúng ngày ranh giới | Unit test lõi, không Mockito | Kết quả đúng tại ranh giới |
| Loại gói cao cấp được ưu đãi | Unit test lõi, không Mockito | Mức phí tính chính xác |
| Thuê bao không tồn tại | Unit test lớp vỏ, mock repository | Không gọi payment/notification |
| Đủ điều kiện gia hạn | Unit test lớp vỏ, mock các port ngoài | Gọi thanh toán và thông báo đúng dữ liệu |

Sau đó tự kiểm tra: nếu đổi database từ SQL sang HTTP API, các test của `RenewalPolicy` có cần thay đổi không? Nếu câu trả lời là **có**, có thể lõi vẫn chứa hoặc phụ thuộc vào chi tiết I/O chưa được tách đúng.

## 15. Tổng kết

**Tách logic nghiệp vụ thuần khỏi I/O** giúp code có hai vùng trách nhiệm rõ ràng. Lõi thuần chỉ nhận dữ liệu và trả quyết định, vì vậy có thể kiểm thử nhanh, lặp lại được, bằng JUnit với những giá trị đầu vào và đầu ra cụ thể. Lớp vỏ điều phối kết nối với repository, đồng hồ và publisher; đây mới là nơi Mockito phát huy giá trị để cô lập phụ thuộc và kiểm tra tác dụng phụ.

Khi áp dụng đúng, ta không cần mock mọi thứ. Hãy **dùng object thật cho giá trị và phép tính thuần, mock các ranh giới I/O cần thiết, stub theo từng kịch bản và verify vừa đủ**. Những bài test như vậy bảo vệ quy tắc nghiệp vụ mà ít bị ảnh hưởng bởi thay đổi cấu trúc nội bộ hoặc công nghệ hạ tầng.
