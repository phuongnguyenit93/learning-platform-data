# Giữ phần khai báo hành vi tối thiểu và gắn với từng kịch bản

Trong unit test Java với Mockito, `stubbing` là thao tác quy định một dependency giả sẽ trả về giá trị nào hoặc ném ngoại lệ gì khi được gọi. Cú pháp như `when(gateway.find(id)).thenReturn(value)` giúp service thật đi qua nhánh nghiệp vụ cần kiểm tra mà không phải kết nối database, HTTP hay hệ thống bên ngoài.

Nhưng **stub càng nhiều không có nghĩa test càng tốt**. Nếu mọi test cùng chuẩn bị hàng loạt phản hồi, người đọc khó biết dữ liệu nào quyết định kết quả. Những stub thừa có thể che lỗi, tạo ràng buộc không cần thiết và khiến test hỏng khi refactor.

Nguyên tắc của bài này là: **mỗi bài test chỉ khai báo những hành vi của dependency mà kịch bản đó thực sự cần**. Không stub chỉ để “cho chắc”; không tạo default response chung cho tất cả nhánh nếu chỉ một số nhánh sử dụng; chỉ verify tương tác có ý nghĩa đối với hợp đồng nghiệp vụ.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **stubbing** (cấu hình phản hồi) với **assertion/verification** (kiểm tra kết quả, tương tác).
2. Xác định dependency nào thực sự được gọi và phản hồi nào quyết định nhánh nghiệp vụ trong một kịch bản.
3. Viết stubbing riêng cho từng test bằng `when(...).thenReturn(...)`, `thenThrow(...)` mà không chuẩn bị phản hồi dư.
4. Tránh gom stubbing dùng chung vào `@BeforeEach` khiến test khó đọc hoặc sinh lỗi strict stubbing.
5. Hiểu vì sao giá trị mặc định của mock có thể làm test **xanh tình cờ**, đặc biệt với `false`, `0`, `Optional.empty()` và collection rỗng.
6. Sử dụng strict stubbing để phát hiện stub không dùng đến và sửa nguyên nhân thay vì áp dụng `lenient()` hàng loạt.
7. Giữ unit test ổn định khi thay đổi chi tiết triển khai mà vẫn bảo vệ hành vi nghiệp vụ.

## 2. “Tối thiểu” là tối thiểu theo hành vi, không phải ít dòng nhất

Một unit test tốt cần thiết lập **đúng điều kiện đầu vào** để thực thi nhánh đang kiểm tra. Chẳng hạn service thanh toán có luồng:

```mermaid
flowchart TD
    A["Nhận yêu cầu checkout"] --> B{"Dữ liệu hợp lệ?"}
    B -- "Không" --> C["Ném lỗi; chưa gọi dependency"]
    B -- "Có" --> D["Hỏi StockGateway"]
    D --> E{"Còn hàng?"}
    E -- "Không" --> F["Trả OUT_OF_STOCK"]
    E -- "Có" --> G["Gọi PaymentGateway.charge"]
    G --> H{"Thanh toán thành công?"}
    H -- "Không" --> I["Ném ngoại lệ; không lưu biên nhận"]
    H -- "Có" --> J["Lưu biên nhận, trả PAID"]
```

Ở mỗi nhánh, phản hồi phải cấu hình là khác nhau:

| Kịch bản | Stubbing tối thiểu | Không cần stub |
| --- | --- | --- |
| Đơn không hợp lệ | Không có | Stock, payment, receipt repository |
| Đơn hợp lệ nhưng hết hàng | `stock.hasStock(...) → false` (tường minh ý định) | Payment, receipt repository |
| Còn hàng, thanh toán thành công | `stock.hasStock(...) → true`; `payment.charge(...) → receipt` | `receipts.save(...)` vì là method `void` |
| Còn hàng, thanh toán bị từ chối | `stock.hasStock(...) → true`; `payment.charge(...)` ném lỗi | Receipt repository |

“Tối thiểu” **không có nghĩa bỏ đi một stub vì Mockito tình cờ trả đúng giá trị mặc định**. Ví dụ, boolean chưa stub thường trả `false`, nhưng vẫn nên viết `thenReturn(false)` nếu “hết hàng” là điều kiện chủ đích của test. Ngược lại, nếu service kiểm tra dữ liệu trước khi gọi kho hàng, không có lý do nào để stub kho trong test dữ liệu sai.

## 3. Ví dụ xuyên suốt: service checkout thật và ba dependency

### 3.1. Mã Java 17

Ví dụ dùng các interface làm ranh giới với hạ tầng. Trong unit test, chỉ dependency bị thay bằng mock; `CheckoutService` là đối tượng thật.

```java
record CheckoutOrder(
        String id, String sku, int quantity, long totalVnd) {}

record PaymentReceipt(String reference) {}
record SavedReceipt(String orderId, String paymentReference) {}

enum CheckoutStatus {
    PAID,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, String paymentReference) {}

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentReceipt charge(String orderId, long amountVnd);
}

interface ReceiptRepository {
    void save(SavedReceipt receipt);
}

final class PaymentRejectedException extends RuntimeException {
    PaymentRejectedException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payments;
    private final ReceiptRepository receipts;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payments,
            ReceiptRepository receipts) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    CheckoutResult checkout(CheckoutOrder order) {
        if (order == null
                || order.id() == null || order.id().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0 || order.totalVnd() <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        if (!stock.hasStock(order.sku(), order.quantity())) {
            return new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null);
        }

        PaymentReceipt payment =
                payments.charge(order.id(), order.totalVnd());
        receipts.save(new SavedReceipt(order.id(), payment.reference()));

        return new CheckoutResult(
                CheckoutStatus.PAID, payment.reference());
    }
}
```

Mục tiêu của service này là quyết định nhánh checkout và gửi các yêu cầu cộng tác phù hợp. Test **không cần** dựng database, kết nối HTTP hoặc kiểm tra thuật toán thực thi của `StockGateway` và `PaymentGateway`; các phần đó cần unit test hoặc integration test riêng ở đúng tầng.

### 3.2. Lớp test JUnit 5 và Mockito hoàn chỉnh

Giả sử dự án đã cài JUnit Jupiter cùng `mockito-core` và `mockito-junit-jupiter` phiên bản tương thích. `MockitoExtension` tự khởi tạo các trường `@Mock`. Trong `@BeforeEach`, ta **chỉ lắp service thật**, chưa stub bất kỳ phản hồi nào.

```java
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
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock ReceiptRepository receipts;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, payments, receipts);
    }

    @Test
    void duLieuSaiDuocTuChoiTruocKhiGoiPhuThuoc() {
        CheckoutOrder order = new CheckoutOrder("O-1", "BOOK-1", 0, 250_000L);

        assertThrows(IllegalArgumentException.class,
                () -> service.checkout(order));

        verifyNoInteractions(stock, payments, receipts);
    }

    @Test
    void hetHangThiKhongThuTien() {
        CheckoutOrder order = new CheckoutOrder("O-2", "BOOK-1", 2, 250_000L);
        when(stock.hasStock("BOOK-1", 2)).thenReturn(false);

        CheckoutResult actual = service.checkout(order);

        assertEquals(
                new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null), actual);
        verifyNoInteractions(payments, receipts);
    }

    @Test
    void thanhToanThanhCongThiLuuBienNhan() {
        CheckoutOrder order = new CheckoutOrder("O-3", "BOOK-1", 2, 250_000L);
        when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
        when(payments.charge("O-3", 250_000L))
                .thenReturn(new PaymentReceipt("PAY-99"));

        CheckoutResult actual = service.checkout(order);

        assertEquals(
                new CheckoutResult(CheckoutStatus.PAID, "PAY-99"), actual);
        verify(receipts).save(new SavedReceipt("O-3", "PAY-99"));
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuBienNhan() {
        CheckoutOrder order = new CheckoutOrder("O-4", "BOOK-1", 1, 250_000L);
        when(stock.hasStock("BOOK-1", 1)).thenReturn(true);
        when(payments.charge("O-4", 250_000L))
                .thenThrow(new PaymentRejectedException("Bị từ chối"));

        assertThrows(PaymentRejectedException.class,
                () -> service.checkout(order));

        verifyNoInteractions(receipts);
    }
}
```

Mỗi test thể hiện đủ bốn phần **Arrange – Act – Assert – Verify** khi cần; không nhất thiết phải tách thành bốn khối code có chú thích.

Điểm đáng chú ý:

- Test **dữ liệu sai** không stub gì: service phải dừng trước khi sử dụng phụ thuộc.
- Test **hết hàng** chỉ stub `hasStock(false)`; không tạo “payment thành công giả” vì service không được phép gọi payment.
- Test **thành công** cần hai kết quả từ dependency để đi đến bước lưu biên nhận; `save(...)` là method `void` nên Mockito mặc định không làm gì, không cần `doNothing()`.
- Test **thanh toán lỗi** mô phỏng đúng thời điểm ngoại lệ; không stub lưu biên nhận vì nó không được gọi.
- `verifyNoInteractions(...)` chỉ xuất hiện ở các nhánh mà **không thực hiện tác dụng phụ** là một cam kết quan trọng.

Các `record` được Java so sánh theo giá trị, nên `assertEquals(new CheckoutResult(...), actual)` và `verify(receipts).save(new SavedReceipt(...))` kiểm tra được nội dung mà không phải tạo `ArgumentCaptor` nếu chưa cần.

## 4. Vì sao không nên stub tất cả trong @BeforeEach?

Một cách tổ chức dễ gặp là chuẩn bị phản hồi “mặc định đẹp” trong setup của **mọi** test:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, payments, receipts);

    // Không nên đặt mặc định trong setup nếu không phải test nào cũng dùng.
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
    when(payments.charge("O-3", 250_000L))
            .thenReturn(new PaymentReceipt("PAY-99"));
}
```

Cách này có hai vấn đề:

1. Trong test **dữ liệu không hợp lệ**, service không gọi kho hay cổng thanh toán, nên cả hai stub đều thừa.
2. Trong test **hết hàng**, cần trả `false` cho `hasStock(...)`; phản hồi `true` dùng chung vừa sai với kịch bản vừa có thể khiến test đi nhầm nhánh.

Với MockitoExtension và **strict stubbing** mặc định, những stub không dùng đến có thể làm test thất bại bằng `UnnecessaryStubbingException`. Đây thường là tín hiệu setup không gắn với kịch bản, **không phải** lý do để tắt kiểm tra strictness trên toàn bộ test suite.

### Nên đặt gì trong setup chung?

Đặt những phần **cấu trúc**, không phải giả định nghiệp vụ:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, payments, receipts);
}
```

Nếu test có dữ liệu đầu vào lặp, tạo factory nhỏ:

```java
private CheckoutOrder validOrder(String id) {
    return new CheckoutOrder(id, "BOOK-1", 2, 250_000L);
}
```

Hàm này chỉ **xây dữ liệu thật**, không stub và không âm thầm quyết định nhánh. Nhờ vậy người đọc có thể thấy rõ ngay trong mỗi `@Test` những phản hồi nào đã được định nghĩa.

Chỉ cân nhắc dùng stubbing chung nếu tất cả các test thuộc một nhóm thực sự cần **cùng phản hồi, cùng nghĩa** và việc chia thành một lớp test riêng khiến thiết lập ấy rõ hơn. Đừng tối ưu số dòng bằng cách chuyển toàn bộ `when(...)` vào một helper làm phát sinh hành vi ẩn.

## 5. Giá trị mặc định có thể làm test xanh ngoài ý muốn

Mockito có default answer cho các lời gọi chưa stub: `boolean` thường là `false`, kiểu số là 0, `Optional` rỗng, nhiều `Collection` rỗng, object thường có thể là `null`.

Xét bài test:

```java
@Test
void hetHangNhungKhongKhaiBaoDuLieu() {
    CheckoutOrder order = new CheckoutOrder("O-2", "BOOK-1", 2, 250_000L);

    CheckoutResult actual = service.checkout(order);

    assertEquals(CheckoutStatus.OUT_OF_STOCK, actual.status());
}
```

Nếu `stock` là mock mặc định, `stock.hasStock(...)` trả `false` dù test không hề mô tả trạng thái kho. Test vẫn có thể xanh. Điều đó không chứng minh service sử dụng đúng dữ liệu kho hoặc xử lý chính xác trường hợp còn hàng.

Test nhánh hết hàng nên dùng:

```java
when(stock.hasStock("BOOK-1", 2)).thenReturn(false);
```

và phải có test nhánh **còn hàng** với `thenReturn(true)` cùng assertion về kết quả thanh toán. Khi các kịch bản có cả giá trị đối lập, lỗi như đổi nhầm điều kiện `if (!stock.hasStock(...))` thành `if (stock.hasStock(...))` sẽ dễ bị phát hiện hơn.

Một ví dụ khác là repository trả `Optional.empty()` khi chưa stub:

```java
interface CustomerRepository {
    java.util.Optional<String> findEmail(String customerId);
}

CustomerRepository customers = org.mockito.Mockito.mock(CustomerRepository.class);
// Mặc định thường là Optional.empty():
boolean absent = customers.findEmail("C-1").isEmpty();
```

Hãy stub `Optional.empty()` trong test “không tìm thấy” và `Optional.of("...")` trong test “tìm thấy”. Tối thiểu không đồng nghĩa **phó mặc dữ liệu quan trọng cho default answer**.

## 6. Tối thiểu với thenReturn, thenThrow và method void

Mỗi loại phản hồi nên dùng API thích hợp:

| Nhu cầu của test | Stubbing phù hợp | Lưu ý |
| --- | --- | --- |
| Dependency trả kết quả cố định | `when(mock.call(args)).thenReturn(value)` | Giữ đối số phù hợp kịch bản |
| Dependency báo lỗi bằng runtime exception | `when(mock.call(args)).thenThrow(exception)` | Kiểm tra cả kết quả lỗi và việc không tạo tác dụng phụ |
| Method `void` chạy thành công, không cần tác dụng phụ giả | **Không stub** | Mockito mặc định không chạy logic thật của method void trên mock |
| Method `void` phải ném lỗi | `doThrow(exception).when(mock).call(args)` | Cần để mô phỏng lỗi của collaborator trả `void` |
| Kết quả thay đổi theo đối số và là một phần fixture | `thenAnswer(invocation -> ...)` | Chỉ khi `thenReturn` không đủ rõ |
| Phản hồi biến đổi theo nhiều lần gọi | `thenReturn(first, second)` | Chỉ khi retry/trình tự phản hồi là hợp đồng kịch bản |

Ví dụ với `void`:

```java
interface NotificationGateway {
    void send(String address, String text);
}

NotificationGateway notifications =
        org.mockito.Mockito.mock(NotificationGateway.class);

// Thành công: không cần doNothing().
notifications.send("buyer@example.test", "Đã thanh toán");
org.mockito.Mockito.verify(notifications)
        .send("buyer@example.test", "Đã thanh toán");
```

Khi cần kiểm tra lỗi gửi:

```java
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(notifications)
        .send("buyer@example.test", "Đã thanh toán");
```

Đây là minh họa cú pháp dành cho một test khác; `doThrow` cần static import `org.mockito.Mockito.doThrow`. Không thêm stub cho lỗi SMTP vào các test không thực hiện thao tác gửi.

## 7. Match chính xác những gì quan trọng với nghiệp vụ

Tối thiểu không đồng nghĩa dùng matcher rộng `any()` để giảm công viết. Nếu mục tiêu là tính tiền cho đúng đơn, các đối số gửi tới `PaymentGateway` thuộc hợp đồng cần bảo vệ.

Ví dụ quá rộng:

```java
when(payments.charge(anyString(), anyLong()))
        .thenReturn(new PaymentReceipt("PAY-99"));
```

Nếu service nhầm mã đơn hoặc tổng tiền, stubbing vẫn khớp; test có thể bỏ sót bug. Trong ví dụ checkout, nên viết:

```java
when(payments.charge("O-3", 250_000L))
        .thenReturn(new PaymentReceipt("PAY-99"));
```

Khi một phần đối số thực sự không quan trọng, matcher là lựa chọn phù hợp. Ví dụ với gateway có chữ ký `find(String region, String sku)` và test chỉ tập trung vào SKU:

```java
when(catalog.find(anyString(), eq("BOOK-1")))
        .thenReturn(java.util.Optional.of(book));
```

Các tên `catalog` và `book` ở đây là fixture giả định của ví dụ độc lập. Nếu trộn matcher với đối số khác trong cùng một lời gọi, **tất cả** đối số phải dùng matcher (chẳng hạn `anyString()` và `eq("BOOK-1")`). Hãy ghi nhớ quy tắc này để tránh `InvalidUseOfMatchersException`.

Đừng thêm `verify(...)` cho mọi lời gọi mà stub đã mô tả. Stubbing đã thiết lập **phản hồi**; verify thêm chỉ khi cần bảo vệ một **tương tác hoặc tác dụng phụ**. Đối với một method có giá trị trả về, assertion trên đầu ra của service nhiều khi đã đủ.

## 8. Strict stubbing: tín hiệu giúp làm sạch fixture

Trong JUnit 5, `@ExtendWith(MockitoExtension.class)` thường dùng strictness `STRICT_STUBS` theo cấu hình mặc định. Hai tín hiệu quan trọng:

- **Unused stubbing:** khai báo `when(...)` nhưng trong test không thực sự sử dụng. Mockito có thể báo `UnnecessaryStubbingException`.
- **Stubbing argument mismatch:** code gọi một method với đối số khác với trường hợp đã stub. Trong những tình huống tương ứng, Mockito có thể báo `PotentialStubbingProblem`.

Ví dụ:

```java
@Test
void testDungDuLieuKhongHopLe() {
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true); // Stub thừa.

    assertThrows(IllegalArgumentException.class,
            () -> service.checkout(
                    new CheckoutOrder("O-9", "BOOK-1", 0, 250_000L)));
}
```

**Sửa tốt nhất:** xóa dòng `when(...)`. Không cần đổi logic service, thêm giả lập hoặc dùng `lenient()` để che stub này, vì nhánh dữ liệu sai không được phép truy cập kho.

Trường hợp mismatch:

```java
when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
// Nhưng order của test chứa quantity = 3.
```

Trước khi nới matcher, hãy kiểm tra xem số lượng đúng phải là 2 hay 3. Có thể fixture sai, hoặc service tính sai số lượng. Nếu dùng `anyInt()` chỉ để hết cảnh báo, test có thể che lỗi chính nó phải phát hiện.

**Strict stubbing không phải chế độ “cấm tất cả lời gọi chưa stub”.** Một lời gọi chưa stub vẫn có thể nhận giá trị mặc định, tùy tình huống. Để test tin cậy, vẫn cần thiết kế các kịch bản và assertion đúng.

### Khi nào cân nhắc lenient()?

`lenient()` có thể hữu ích với một fixture dùng chung thực sự khó tách, hoặc các bài test có cấu trúc đặc biệt và chấp nhận stub không dùng đến. Tuy nhiên:

```java
lenient().when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
```

không phải lời giải mặc định cho `UnnecessaryStubbingException`. Nó làm Mockito bỏ qua một số kiểm tra strictness cho stubbing ấy, nên test có ít tín hiệu hơn khi setup sai. Nếu có thể, **chuyển stub xuống đúng test**, chia lớp theo ngữ cảnh hoặc bỏ stub dư.

## 9. Dấu hiệu một test đang khai báo hành vi quá mức

| Dấu hiệu | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Mỗi test có 10–15 dòng `when(...)` dù chỉ kiểm tra một nhánh | Khó xác định điều kiện quyết định kết quả | Chỉ giữ những lời gọi thực sự được sử dụng |
| Setup chung stub cả payment khi test dữ liệu sai | Thừa, có thể bị strict stubbing báo lỗi | Setup chung chỉ dựng đối tượng |
| Mỗi test đều `doNothing()` với mọi void method | Mã thừa không tăng độ tin cậy | Bỏ stubbing void thành công nếu không có lý do |
| Stub giá trị mặc định nhưng không kiểm tra nhánh đối lập | Test xanh do default mock | Giữ stub tường minh và thêm test có dữ liệu/nhánh khác |
| Dùng `any()` cho đối số nghiệp vụ quan trọng | Che dữ liệu sai | Dùng giá trị cụ thể hoặc `eq(...)` |
| Mô phỏng trạng thái phức tạp bằng rất nhiều `thenAnswer` | Fixture tự trở thành logic khó kiểm tra | Cân nhắc fake/in-memory implementation |
| `verifyNoMoreInteractions(...)` ở mọi test | Dễ vỡ khi thêm tương tác vô hại | Verify tác dụng phụ có ý nghĩa |

Nếu việc thêm một trường phụ vào service làm hàng chục test phải sửa setup dù hành vi nghiệp vụ không đổi, đó có thể là tín hiệu mock đang mô tả quá nhiều chi tiết triển khai.

## 10. Dùng helper đúng cách mà không giấu kịch bản

Các helper nên giảm nhiễu kỹ thuật nhưng vẫn để **điều kiện quyết định nhánh** lộ ra.

Một helper ít rủi ro là dữ liệu đầu vào:

```java
private CheckoutOrder order(String id, int quantity) {
    return new CheckoutOrder(id, "BOOK-1", quantity, 250_000L);
}
```

Trái lại, helper:

```java
private void stubEverythingForSuccessfulCheckout() {
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
    when(payments.charge("O-3", 250_000L))
            .thenReturn(new PaymentReceipt("PAY-99"));
    // Có thể nhiều stub khác dần được thêm vào.
}
```

chỉ nên dùng khi tên helper và ngữ cảnh test thể hiện chính xác việc **cả hai phản hồi đều cần**. Không gọi helper này từ test hết hàng, dữ liệu sai hoặc thất bại trước thanh toán.

Trong nhiều trường hợp, hai dòng `when(...)` ngay trong `@Test` rõ ràng hơn một helper ẩn. Mục tiêu là khả năng hiểu được test, **không phải giảm số dòng bằng mọi giá**.

## 11. Thiết kế test không dễ vỡ khi refactor

Stubbing tối thiểu bảo vệ test trước các thay đổi nội bộ:

- **Không stub getter trung gian** nếu có thể truyền value object thật hoặc thiết kế API trả đúng thông tin service cần.
- **Không mock chính đối tượng đang kiểm thử**: logic cần kiểm tra phải chạy thật.
- **Không verify số lần gọi tới getter** nếu số lần đó không phải hợp đồng.
- **Không mock static/constructor chỉ để né dependency được tạo bên trong** khi có thể cải thiện bằng constructor injection.
- **Không giả lập kết quả nội bộ của chính thuật toán**; stub chỉ những phản hồi từ dependency nằm ngoài phạm vi unit.

Giả sử hôm nay `CheckoutService` chuyển từ lưu biên nhận trực tiếp sang một adapter ghi sự kiện. Những test nào chỉ kiểm tra “người dùng nhận trạng thái PAID” có thể tiếp tục giữ assertion đầu ra; test nào có hợp đồng thực sự yêu cầu lưu biên nhận sẽ thay đổi cùng hợp đồng. Một test không nên đỏ chỉ vì service đọc stock hai lần thay vì một lần, trừ khi **không được đọc stock lặp** là yêu cầu nghiệp vụ hoặc hiệu năng đã được xác định.

Nếu service phụ thuộc một API mà phải viết stubbing dài qua chuỗi `getClient().getRepository().find(...)`, đừng vội dùng `RETURNS_DEEP_STUBS` làm giải pháp lâu dài. Cân nhắc một port có mục đích rõ ràng như `StockGateway.hasStock(...)`. Điều đó giúp cả thiết kế và test ngắn hơn một cách có ý nghĩa.

## 12. Một quy trình thực hành trước khi viết when(...)

Khi bắt đầu một test, hãy tự trả lời tuần tự:

1. **Kịch bản này bảo vệ quy tắc nào?** Ví dụ, “không thu tiền nếu hết hàng”.
2. **Đầu vào gì kích hoạt nhánh?** Đơn hợp lệ, quantity = 2.
3. **Dependency nào sẽ được gọi trước khi có thể quan sát kết quả?** `StockGateway`.
4. **Phản hồi nào cần thiết để đi vào nhánh?** `hasStock(...) == false`.
5. **Có cần giả lập dependency ở nhánh không đi tới không?** Không; không stub payment và receipt repository.
6. **Assertion quan trọng là gì?** Trạng thái OUT_OF_STOCK và không có thao tác thu tiền/lưu biên nhận.
7. **Các stubbing có được sử dụng không?** Nếu không, xóa hoặc kiểm tra fixture.

Sau khi test xanh, đọc lại nó mà không xem code service. Nếu người đọc hiểu được điều kiện, hành động và kết quả chỉ từ test, setup đã đủ rõ. Nếu phải lần ngược nhiều helper để biết vì sao payment trả thành công, nên đưa stub về gần kịch bản hơn.

## 13. Bài tập thực hành

Cho hệ thống gửi mã xác nhận với ba port:

```java
interface UserDirectory {
    java.util.Optional<String> phoneOf(String userId);
}

interface SmsGateway {
    void send(String phone, String code);
}

interface CodeGenerator {
    String nextCode();
}
```

`VerificationService.sendCode(userId)` phải:

1. Từ chối `userId` rỗng trước khi gọi dependency.
2. Không gửi SMS nếu `phoneOf(userId)` trả `Optional.empty()`.
3. Nếu có số điện thoại, lấy mã từ `CodeGenerator` rồi gửi qua `SmsGateway` đúng số và mã.
4. Nếu sinh mã thất bại, không gửi SMS.

Hãy viết **bốn test riêng biệt**, dùng `MockitoExtension` và service thật. Chỉ stub `phoneOf(...)` trong những test cần tìm số, chỉ stub `nextCode()` trong kịch bản đi tới bước tạo mã và chỉ dùng `doThrow(...)` nếu một phương thức `void` cần mô phỏng lỗi.

Đối chiếu kết quả:

| Test | Stub bắt buộc theo kịch bản | Assert/verify cốt lõi |
| --- | --- | --- |
| User ID rỗng | Không có | Có ngoại lệ, các port không tương tác |
| Không có số điện thoại | `phoneOf(id) → Optional.empty()` | Không gọi generator và SMS |
| Gửi thành công | `phoneOf(id) → Optional.of(phone)`; `nextCode() → code` | `verify(sms).send(phone, code)` |
| Sinh mã lỗi | `phoneOf(id) → Optional.of(phone)`; `nextCode()` ném lỗi | Có ngoại lệ và không gửi SMS |

Thử chuyển cả ba stub vào `@BeforeEach`. Nếu strict stubbing báo lỗi hoặc test trở nên khó hiểu, hãy đưa chúng trở lại đúng từng `@Test`. Sau đó thay implementation của `VerificationService` mà không thay hợp đồng để tự đánh giá mức độ bền vững của test.

## 14. Tổng kết

**Stubbing là phần dữ liệu đầu vào của một kịch bản, không phải danh sách tất cả những gì mock có thể làm.** Trong test Mockito:

- Dựng SUT và các mock ở setup chung, nhưng **khai báo phản hồi gắn với test cụ thể**.
- Chỉ stub những lời gọi cần thiết để nhánh kiểm thử diễn ra; bỏ stub dư và tránh cấu hình `void` thành công không cần thiết.
- Cố ý stub cả giá trị trùng với mặc định của Mockito nếu nó là một điều kiện quan trọng, đồng thời kiểm tra nhánh đối lập.
- Dùng strict stubbing như tín hiệu cải thiện fixture; không tắt nó hàng loạt chỉ để test xanh.
- Assert kết quả quan sát được và verify những tương tác có ý nghĩa nghiệp vụ, tránh mô tả chi tiết nội bộ.

Khi **Arrange ngắn, đúng và nằm gần Act/Assert**, test trở thành một mô tả rõ ràng về nghiệp vụ. Đó là giá trị thực sự của việc giữ phần khai báo hành vi tối thiểu: dễ đọc, dễ gỡ lỗi và ít bị ảnh hưởng bởi những refactor không làm thay đổi hợp đồng.
