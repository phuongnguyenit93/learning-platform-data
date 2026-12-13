# Tránh ràng buộc thứ tự cho các thao tác độc lập

Trong unit test Java với Mockito, `InOrder` cho phép xác minh những lời gọi xảy ra theo một thứ tự nhất định. Công cụ này rất hữu ích khi **thứ tự là một phần của hợp đồng nghiệp vụ**: phải giữ hàng trước khi thu tiền, phải ghi trạng thái giao dịch thành công trước khi công bố một sự kiện xác nhận, hoặc phải mở tài nguyên trước khi đóng tài nguyên.

Nhưng không phải hai lời gọi xuất hiện trước–sau trong source code đều **cần** giữ nguyên thứ tự ấy. Nếu sau khi thanh toán thành công, service vừa ghi audit, vừa gửi biên nhận, vừa tăng metric, thứ tự tương đối giữa các hoạt động đó có thể không quan trọng đối với yêu cầu đang kiểm thử. Viết `InOrder` bao trùm cả ba sẽ khiến test thất bại khi developer chỉ sắp xếp lại mã, dù các tương tác và kết quả nghiệp vụ vẫn đúng.

Bài này thuộc chương **Thứ tự lời gọi** trong module Mockito. Mục tiêu là phân biệt **thứ tự bắt buộc** với **các thao tác độc lập**, sử dụng `verify(...)` riêng lẻ khi thích hợp, và chỉ dùng `InOrder` cho những quan hệ trước–sau có lý do rõ ràng.

> Quy tắc thực hành: **Không kiểm tra thứ tự chỉ vì code hiện chạy theo thứ tự đó. Hãy kiểm tra thứ tự nếu đảo nó sẽ vi phạm hợp đồng mà test cần bảo vệ.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt *thứ tự thực thi quan sát được* với *thứ tự bắt buộc theo nghiệp vụ*.
2. Nhận diện các lời gọi **độc lập** không nên buộc vào cùng một chuỗi `InOrder`.
3. Viết `verify(mock).method(...)` cho nhiều cộng tác viên mà không mặc định ràng buộc thứ tự.
4. Sử dụng `InOrder` cho **một phần thứ tự** (*partial order*) thật sự quan trọng.
5. Hiểu `verifyNoInteractions`, `never` và `verifyNoMoreInteractions` khác gì kiểm tra thứ tự.
6. Thiết kế test thành công/thất bại bằng JUnit 5 và Mockito, không stub những thao tác không đi tới.
7. Nhận ra test dễ vỡ khi đổi thứ tự ghi log, audit, notification hoặc metric.
8. Đánh giá rủi ro liên quan đến lỗi I/O, transaction và xử lý bất đồng bộ trước khi kết luận hai thao tác độc lập.

## 2. Thứ tự quan sát được không tự động trở thành hợp đồng

Giả sử một method có ba dòng:

```java
audit.record("ORDER-7", "PAID");
notifications.sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
metrics.increment("checkout.paid");
```

JVM thực thi các lệnh này theo thứ tự được viết trong một luồng. Nhưng một bài unit test không nhất thiết cần khẳng định:

1. Audit luôn chạy trước notification.
2. Notification luôn chạy trước metric.
3. Không được thay đổi trình tự ba hoạt động ấy.

Nếu yêu cầu chỉ là “sau checkout thành công, cả ba tác dụng phụ đều được yêu cầu”, mỗi tương tác có thể kiểm chứng **riêng**, không cần kiểm chứng quan hệ trước–sau.

Đổi code thành:

```java
metrics.increment("checkout.paid");
notifications.sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
audit.record("ORDER-7", "PAID");
```

có thể là một refactor **không thay đổi hợp đồng** trong kịch bản thành công nếu ứng dụng xác định ba thao tác là độc lập, không có sự phụ thuộc dữ liệu và có chính sách xử lý lỗi phù hợp. Một test bắt buộc thứ tự cũ sẽ đỏ mà không phát hiện được sai lệch nghiệp vụ.

**Điều kiện quan trọng:** Không nên tuyên bố hai thao tác độc lập nếu thứ tự giữa chúng ảnh hưởng đến transaction, xử lý lỗi, kết quả quan sát từ bên ngoài, idempotency hoặc thời điểm phát sự kiện. Sự độc lập phải xuất phát từ **hợp đồng được xác định**, không chỉ từ việc hai method mang tên khác nhau.

## 3. Cách nhận diện quan hệ trước–sau thực sự cần thiết

Đặt câu hỏi: **Nếu đảo thứ tự hai hành động, hệ thống có vi phạm điều gì quan trọng không?**

| Hai hành động | Thông thường có cần thứ tự? | Lý do |
| --- | --- | --- |
| Giữ hàng → thu tiền | **Có** trong quy trình yêu cầu giữ được hàng trước khi thu tiền | Tránh thu tiền khi không thể đáp ứng đơn |
| Thu tiền thành công → gửi biên nhận thành công | **Có** | Không thông báo đã thu tiền trước khi biết kết quả |
| Bắt đầu transaction → commit | **Có** | Quy tắc tài nguyên/transaction |
| Gửi thông báo A → ghi metric B | **Không nhất thiết** | Nếu cả hai chỉ ghi nhận cùng sự kiện thành công và thứ tự không được quy định |
| Ghi audit → tăng counter theo dõi | **Không nhất thiết** | Nếu counter không đọc dữ liệu audit và không có ràng buộc lỗi |
| Hai lời gọi đọc độc lập từ hai repository | **Không nhất thiết** | Miễn kết quả không phụ thuộc thứ tự và không có tác dụng phụ |
| Ghi dữ liệu → phát sự kiện “đã ghi thành công” | **Thường có** | Tùy chiến lược transaction/outbox và hợp đồng quan sát |
| Gửi hai lệnh có thứ tự trong một giao thức stateful | **Có thể có** | Cần giữ trình tự nếu bên nhận yêu cầu |

Một cách hình dung là **đồ thị phụ thuộc**, thay vì một danh sách thao tác tuyến tính cố định:

```mermaid
flowchart TD
    A["Giữ hàng thành công"] --> B["Thu tiền thành công"]
    B --> C["Gửi biên nhận"]
    B --> D["Ghi audit"]
    B --> E["Tăng metric"]
```

Sơ đồ nói rằng C, D và E chỉ được thực hiện **sau B**, nhưng **không đặt thứ tự tương đối** giữa C, D và E. Chúng vẫn có thể chạy tuần tự trong code; test không cần buộc thứ tự tuần tự cụ thể nếu nó không phải hợp đồng.

## 4. Nhắc lại cú pháp Mockito: verify và InOrder

### 4.1. Kiểm chứng độc lập

```java
verify(notifications).sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
verify(audit).record("ORDER-7", "PAID");
verify(metrics).increment("checkout.paid");
```

Mỗi dòng kiểm tra một lời gọi có đối số phù hợp đã xảy ra **đúng một lần** theo mặc định. Chúng **không yêu cầu thứ tự** giữa các lời gọi trên ba mock.

### 4.2. Kiểm chứng có thứ tự

```java
InOrder flow = inOrder(stock, payments);
flow.verify(stock).reserve("ORDER-7", "BOOK-1", 2);
flow.verify(payments).charge("ORDER-7", 250_000L);
```

Ở đây test yêu cầu lời gọi `reserve(...)` xảy ra **trước** `charge(...)`. `InOrder` nhận các mock có liên quan rồi kiểm chứng theo thứ tự tương tác đã ghi, **không dựa vào thứ tự tên mock trong danh sách tham số**.

Mockito không yêu cầu hai lời gọi được kiểm chứng phải **liền kề** nhau. Các tương tác khác có thể xen giữa; `InOrder` mặc định chỉ bảo vệ thứ tự của các lời gọi được chỉ ra.

### 4.3. Phân biệt các công cụ

| Công cụ | Kiểm tra |
| --- | --- |
| `verify(mock).call(args)` | Có đúng một lời gọi khớp, **không xét vị trí tương đối** |
| `verify(mock, times(2)).call(args)` | Có đúng hai lời gọi khớp |
| `verify(mock, never()).call(args)` | Không có lời gọi **khớp điều kiện đó** |
| `verifyNoInteractions(mock)` | Mock không có bất kỳ tương tác nào |
| `InOrder.verify(mock).call(args)` | Lời gọi khớp có vị trí đúng so với các bước đã verify trong `InOrder` |
| `verifyNoMoreInteractions(mock)` | Không còn tương tác chưa được verify trên mock |
| `InOrder.verifyNoMoreInteractions()` | Không còn tương tác chưa verify **sau vị trí kiểm chứng cuối** trong phạm vi theo dõi của `InOrder`; không phải cách thay thế mọi assertion nghiệp vụ |

Các lệnh “không còn tương tác” làm test chặt hơn; đừng thêm chúng tự động chỉ để cảm giác đã kiểm tra đầy đủ.

## 5. Ví dụ xuyên suốt: checkout với ba hoạt động hậu thanh toán

### 5.1. Các port và kiểu dữ liệu Java 17

Ta có service nhận yêu cầu checkout, giữ hàng, thu tiền, rồi yêu cầu gửi biên nhận, ghi audit và tăng metric. Các dependency ngoài được tách bằng interface để unit test dùng Mockito.

```java
record CheckoutRequest(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String email) {}

record PaymentReceipt(String transactionId) {}

enum CheckoutStatus {
    PAID,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, String transactionId) {}

interface StockPort {
    boolean reserve(String orderId, String sku, int quantity);
}

interface PaymentPort {
    PaymentReceipt charge(String orderId, long amountVnd);
}

interface ReceiptPort {
    void sendReceipt(String email, String orderId, String transactionId);
}

interface AuditPort {
    void record(String orderId, String action);
}

interface MetricsPort {
    void increment(String metricName);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
```

### 5.2. Service thật

```java
final class CheckoutCoordinator {
    private final StockPort stock;
    private final PaymentPort payments;
    private final ReceiptPort receipts;
    private final AuditPort audit;
    private final MetricsPort metrics;

    CheckoutCoordinator(
            StockPort stock,
            PaymentPort payments,
            ReceiptPort receipts,
            AuditPort audit,
            MetricsPort metrics) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.receipts = java.util.Objects.requireNonNull(receipts);
        this.audit = java.util.Objects.requireNonNull(audit);
        this.metrics = java.util.Objects.requireNonNull(metrics);
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null || request.orderId().isBlank()
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0
                || request.totalVnd() <= 0
                || request.email() == null || request.email().isBlank()) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        if (!stock.reserve(
                request.orderId(), request.sku(), request.quantity())) {
            return new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null);
        }

        PaymentReceipt payment =
                payments.charge(request.orderId(), request.totalVnd());

        // Ba thao tác chỉ được yêu cầu sau thanh toán thành công.
        // Trong bài toán ví dụ, không quy định thứ tự tương đối của chúng.
        audit.record(request.orderId(), "PAID");
        receipts.sendReceipt(
                request.email(), request.orderId(), payment.transactionId());
        metrics.increment("checkout.paid");

        return new CheckoutResult(
                CheckoutStatus.PAID, payment.transactionId());
    }
}
```

**Hợp đồng được giả định trong bài:** `reserve` thành công mới được gọi `charge`; chỉ khi `charge` trả biên nhận hợp lệ mới yêu cầu ba tác dụng phụ thành công. Riêng **audit, receipt và metric không có ràng buộc thứ tự tương đối** trong kịch bản thành công. Bài ví dụ giả định các port quan sát này có chính sách không làm gián đoạn luồng thành công hoặc lỗi của chúng được giải quyết ở adapter. Nếu production thật cần một chính sách khác về lỗi từng port, phải thiết kế và kiểm thử riêng; xem mục 11.

Đáng chú ý: Java vẫn thực thi ba dòng hậu thanh toán **theo thứ tự code**. Ý của chúng ta không phải “code chạy đồng thời”, mà là **test không đóng băng một thứ tự không được yêu cầu**.

## 6. Viết test thành công: verify từng tương tác độc lập

Sử dụng JUnit Jupiter và `MockitoExtension`. Trong `@BeforeEach` chỉ tạo `CheckoutCoordinator` thật; mỗi test tự stub nhánh cần thiết.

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
class CheckoutCoordinatorTest {
    @Mock StockPort stock;
    @Mock PaymentPort payments;
    @Mock ReceiptPort receipts;
    @Mock AuditPort audit;
    @Mock MetricsPort metrics;

    CheckoutCoordinator service;

    @BeforeEach
    void setUp() {
        service = new CheckoutCoordinator(
                stock, payments, receipts, audit, metrics);
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORDER-7", "BOOK-1", 2, 250_000L, "buyer@example.test");
    }

    @Test
    void thanhCongThiPhatDuBaTacDungPhuKhongCanThuTu() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenReturn(new PaymentReceipt("TX-99"));

        CheckoutResult actual = service.checkout(validRequest());

        assertEquals(
                new CheckoutResult(CheckoutStatus.PAID, "TX-99"),
                actual);
        verify(receipts).sendReceipt(
                "buyer@example.test", "ORDER-7", "TX-99");
        verify(audit).record("ORDER-7", "PAID");
        verify(metrics).increment("checkout.paid");
    }

    @Test
    void hetHangThiKhongThuTienVaKhongPhatSuKienThanhCong() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(false);

        CheckoutResult actual = service.checkout(validRequest());

        assertEquals(
                new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null),
                actual);
        verifyNoInteractions(payments, receipts, audit, metrics);
    }

    @Test
    void donKhongHopLeThiDungTruocTatCaPort() {
        CheckoutRequest invalid = new CheckoutRequest(
                "ORDER-7", "BOOK-1", 0, 250_000L, "buyer@example.test");

        assertThrows(IllegalArgumentException.class,
                () -> service.checkout(invalid));

        verifyNoInteractions(stock, payments, receipts, audit, metrics);
    }

    @Test
    void thuTienLoiThiKhongPhatBienNhanHayMetricThanhCong() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenThrow(new PaymentDeclinedException("Bị từ chối"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.checkout(validRequest()));

        verifyNoInteractions(receipts, audit, metrics);
    }
}
```

Tất cả bốn test **chạy service thật**. `StockPort` và `PaymentPort` được stub để đưa service vào nhánh cần kiểm tra. Các method `void` `record`, `sendReceipt` và `increment` trên mock không cần `doNothing()`; việc verify là đủ để xác nhận service **đã yêu cầu** các thao tác ấy.

Test đầu bảo vệ cả ba tác dụng phụ, nhưng **không đòi audit phải trước receipt**, hoặc metric phải là bước cuối. Bởi vậy, test không cần sửa khi developer đổi thứ tự ba dòng hậu thanh toán theo đúng hợp đồng đã nêu.

## 7. Phản ví dụ: InOrder làm test hỏng dù hành vi không đổi

Xét cách viết sau **sau khi chạy kịch bản checkout thành công**:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder fragile = inOrder(audit, receipts, metrics);
fragile.verify(audit).record("ORDER-7", "PAID");
fragile.verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
fragile.verify(metrics).increment("checkout.paid");
```

Chuỗi này khớp với **thứ tự mã hiện tại**. Nhưng giả sử developer đổi service thành:

```java
metrics.increment("checkout.paid");
receipts.sendReceipt(
        request.email(), request.orderId(), payment.transactionId());
audit.record(request.orderId(), "PAID");
```

Với giả định ba tác dụng phụ độc lập và chính sách lỗi không đổi, `CheckoutResult` vẫn là `PAID`, các tham số gửi đến từng port vẫn giống hệt và cả ba hành động vẫn được yêu cầu. Tuy nhiên test `InOrder` ở trên sẽ **thất bại** vì thứ tự không còn như cũ.

Đây là dạng **test dễ vỡ do ràng buộc chi tiết triển khai**. Hãy thay bằng:

```java
verify(audit).record("ORDER-7", "PAID");
verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
verify(metrics).increment("checkout.paid");
```

Không cần bỏ các assertion quan trọng. Chỉ cần **bỏ quan hệ trước–sau không thuộc hợp đồng**, đồng thời tiếp tục kiểm tra đúng method, đối số và số lần.

## 8. Khi nào InOrder thực sự mang lại giá trị?

Không phải loại bỏ `InOrder` hoàn toàn. Với một quy trình như:

1. **Giữ hàng thành công**.
2. **Thu tiền**.
3. **Chỉ sau thu tiền thành công** mới gửi biên nhận.

đảo bước 1 và 2 có thể khiến khách bị thu tiền khi không có hàng. Gửi biên nhận trước bước 2 có thể báo sai trạng thái.

Ta có thể viết một test **chỉ kiểm tra thứ tự của ba bước thật sự quan trọng**, không lôi audit và metric vào chuỗi:

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

@Test
void giuHangTruocThuTienVaChiGuiBienNhanSauThanhCong() {
    when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
    when(payments.charge("ORDER-7", 250_000L))
            .thenReturn(new PaymentReceipt("TX-99"));

    service.checkout(validRequest());

    InOrder critical = inOrder(stock, payments, receipts);
    critical.verify(stock).reserve("ORDER-7", "BOOK-1", 2);
    critical.verify(payments).charge("ORDER-7", 250_000L);
    critical.verify(receipts).sendReceipt(
            "buyer@example.test", "ORDER-7", "TX-99");
}
```

Phương thức test được đặt **bên trong `CheckoutCoordinatorTest`** đã định nghĩa ở mục 6, nên có sẵn các trường `@Mock`, `service`, `setUp()` và `validRequest()`. Các import đầu đoạn chỉ liệt kê những API trọng tâm của ví dụ; không cần lặp lại trong file thực nếu đã import.

`InOrder(stock, payments, receipts)` giới hạn quan hệ thứ tự cần kiểm tra vào **ba mock đó**. Việc `audit.record(...)` hay `metrics.increment(...)` xảy ra trước hoặc sau `receipts.sendReceipt(...)` không làm test này thất bại nếu thứ tự giữa ba bước trọng yếu vẫn đúng.

Lưu ý: trong implementation này, các giá trị trả về từ `reserve` và `charge` đã khiến thứ tự hợp lệ trở nên tự nhiên. Một test riêng về `InOrder` nên được giữ nếu thứ tự là một yêu cầu quan trọng cần biểu đạt rõ; không nhất thiết lặp lại nó trong **mọi** test checkout.

## 9. Tư duy partial order thay vì total order

**Total order** là yêu cầu tất cả thao tác phải đi theo một chuỗi duy nhất, ví dụ:

```text
reserve -> charge -> audit -> receipt -> metric
```

**Partial order** chỉ yêu cầu một số quan hệ phụ thuộc:

```text
reserve -> charge -> receipt
                  -> audit
                  -> metric
```

Trong partial order, sau bước `charge`, ba thao tác có thể diễn ra theo các trình tự tương đối khác nhau mà không vi phạm ràng buộc đã mô tả.

| Loại kiểm chứng | Mục tiêu | Thực hiện |
| --- | --- | --- |
| Sự tồn tại của từng tác dụng phụ | Mỗi thao tác đúng phải được gọi | `verify(...)` độc lập |
| Quan hệ phải-trước giữa một vài bước | Bảo vệ thứ tự nghiệp vụ quan trọng | `InOrder` chỉ trên các mock liên quan |
| Cấm một thao tác ở nhánh lỗi | Không gửi thông báo/thanh toán khi chưa đủ điều kiện | `verifyNoInteractions` hoặc `never` |
| Đúng số lần để tránh tác dụng phụ trùng | Không thu tiền hoặc gửi SMS hai lần | `times(1)` hoặc `verify(...)` mặc định |
| Không còn tương tác ngoài một tập được cho phép | Bảo vệ giao thức chặt khi thật sự cần | `verifyNoMoreInteractions` có chủ đích |

Đừng nhầm **đúng tập thao tác** với **đúng thứ tự thao tác**. Hai thuộc tính này độc lập về mặt kiểm thử: có đủ lời gọi không chứng minh thứ tự cần thiết, còn đúng thứ tự một vài lời gọi cũng không chứng minh các kết quả nghiệp vụ đã đúng.

## 10. Không dùng verifyNoMoreInteractions như một “dấu chấm hết” mặc định

Một bài test có thể viết:

```java
verify(audit).record("ORDER-7", "PAID");
verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(audit, receipts, metrics);
```

`verifyNoMoreInteractions(...)` **không ràng buộc thứ tự**, nhưng ràng buộc rằng **không có tương tác nào khác chưa được verify** trên các mock được chỉ ra. Điều này có thể hợp lý nếu một thao tác audit phụ, một notification ngoài danh sách hoặc một lần tăng metric thứ hai đều là lỗi cần chặn.

Ngược lại, nếu yêu cầu không cấm thêm một metric phụ vô hại, `verifyNoMoreInteractions(metrics)` sẽ làm test đỏ khi code bổ sung phép đo mới. Đây là **một dạng giòn khác**, dù không liên quan trực tiếp đến thứ tự.

**Phân biệt với `verifyNoInteractions(...)`:**

```java
// Nhánh hết hàng: không được thu tiền hoặc phát thông báo nào.
verifyNoInteractions(payments, receipts, audit, metrics);
```

`verifyNoInteractions` cấm **mọi tương tác** trên các mock liệt kê. Ở nhánh lỗi, đây thường là yêu cầu có ý nghĩa. Trong nhánh thành công, không nên dùng nó cho mock mà ta vừa kỳ vọng có lời gọi.

## 11. Khi nào hai tác dụng phụ thực ra KHÔNG độc lập?

Đây là giới hạn thiết kế cần cân nhắc trước khi bỏ thứ tự khỏi test. Trong code production thực, audit, metric và email không phải lúc nào cũng hoán đổi được.

### 11.1. Lỗi một tác vụ làm dừng các tác vụ sau

Giả sử `audit.record(...)` ném `RuntimeException`. Với code:

```java
audit.record(orderId, "PAID");
receipts.sendReceipt(email, orderId, transactionId);
```

email sẽ không được gửi. Nếu đảo hai dòng, email có thể đã được gửi rồi mới gặp lỗi audit. Đây **là khác biệt quan sát được**; lúc ấy không thể coi hai thao tác độc lập trong mọi trường hợp.

Ứng dụng cần quyết định rõ: audit là bắt buộc hay *best effort*? Lỗi audit có được phép chặn email không? Có retry, hàng đợi hoặc bộ xử lý thất bại riêng không? Chỉ sau khi xác định chính sách lỗi mới có thể kết luận việc hoán đổi thứ tự là không làm đổi hợp đồng.

### 11.2. Commit dữ liệu và phát sự kiện

Nếu sự kiện báo “đã ghi thành công” được phát trước khi dữ liệu commit, consumer có thể nhận sự kiện nhưng chưa đọc được dữ liệu tương ứng. Với hệ thống có transaction, outbox hoặc message broker, **thứ tự và tính nguyên tử** cần được thiết kế ở mức lớn hơn một unit test Mockito.

`InOrder.verify(...)` chỉ chứng minh service **đã gọi các port theo thứ tự trong lần chạy test**. Nó không chứng minh database đã commit hay broker đã giao sự kiện đúng lúc. Cần thêm integration/contract test theo yêu cầu.

### 11.3. Hai lời gọi dùng chung trạng thái

Nếu bước B đọc hoặc sửa trạng thái do A tạo ra, việc đảo có thể đổi kết quả. Ví dụ `cache.invalidate(id)` trước hay sau `repository.update(id)` có thể ảnh hưởng quan sát từ thread khác. Không nên loại bỏ thứ tự dựa trên tên method.

### 11.4. Chạy bất đồng bộ

Với `CompletableFuture`, executor hay event handler, thứ tự hoàn thành tác vụ có thể khác thứ tự bắt đầu. `InOrder` trên các mock chỉ quan sát **thứ tự lời gọi được ghi lại**, không chứng minh các công việc bất đồng bộ đã **hoàn tất** theo đúng thứ tự hay kết quả ngoài process.

Không dùng `Thread.sleep(...)` và kỳ vọng scheduler sẽ thực thi một trình tự cố định. Khi cần kiểm tra bất đồng bộ, chờ bằng cơ chế đồng bộ hóa/điểm hoàn tất có giới hạn thời gian, assert kết quả quan sát được, và chỉ verify quan hệ thứ tự mà giao thức thực sự quy định.

## 12. Test ổn định khi refactor và các thay đổi vô hại

Hãy phân tích vài thay đổi:

| Thay đổi trong service | Test nên thất bại? | Lý do |
| --- | --- | --- |
| Đổi chỗ `audit.record` và `metrics.increment` khi hợp đồng không quy định thứ tự, xử lý lỗi tương đương | **Không** | Các nghĩa vụ quan sát được vẫn giữ |
| Đổi từ `reserve -> charge` sang `charge -> reserve` | **Có** | Vi phạm thứ tự nghiệp vụ |
| Gửi biên nhận trước khi xác định thanh toán thành công | **Có** | Có thể gửi xác nhận sai |
| Bỏ hẳn `audit.record(...)` khi audit là bắt buộc | **Có** | Thiếu một tác dụng phụ trong hợp đồng |
| Gửi biên nhận hai lần | **Có** nếu chỉ cho phép một lần | Gây duplicate notification |
| Thêm metric debug không thuộc hợp đồng nghiêm ngặt | **Không nhất thiết** | Đừng khóa số thao tác nội bộ nếu không cần |
| Đổi phương thức tính số tiền nhưng vẫn trả đúng kết quả | **Không** | Test nên bảo vệ kết quả, không bảo vệ chi tiết tính |

Thói quen tốt là viết tên test theo **hành vi**:

- `thanhCongThiYeuCauGuiBienNhanVaGhiAudit`
- `hetHangThiKhongThuTien`
- `giuHangTruocKhiThuTien`

Tránh tên như `phaiGoiAuditTruocMetricsSauDoGuiEmail` trừ khi thứ tự ấy thực sự được đặc tả. Tên test có thể phơi bày việc ta đang kiểm tra hợp đồng hay chỉ đang sao chép trật tự dòng code.

## 13. Lựa chọn matcher, times và ArgumentCaptor mà không buộc thứ tự

Không dùng `InOrder` **không có nghĩa** matcher hay số lần gọi trở nên lỏng lẻo. Ta vẫn có thể kiểm tra chính xác nội dung:

```java
verify(receipts).sendReceipt(
        eq("buyer@example.test"),
        eq("ORDER-7"),
        startsWith("TX-")
);
verify(audit).record("ORDER-7", "PAID");
verify(metrics, times(1)).increment("checkout.paid");
```

Cần static import:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.startsWith;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
```

Vì lời gọi `sendReceipt(...)` có matcher `startsWith(...)` ở tham số thứ ba, hai tham số đầu phải dùng `eq(...)`. Nếu mã giao dịch phải chính xác `TX-99`, nên ưu tiên literal `"TX-99"` cho cả ba tham số hoặc `eq("TX-99")` khi phối hợp matcher.

Khi cần xem nhiều thuộc tính của một DTO được gửi ra, `ArgumentCaptor` cho phép lấy lại object rồi assert các field:

```java
// Minh họa trên một port khác nhận DTO.
ArgumentCaptor<AuditEvent> captor =
        ArgumentCaptor.forClass(AuditEvent.class);
verify(auditEvents).append(captor.capture());
assertEquals("ORDER-7", captor.getValue().orderId());
assertEquals("PAID", captor.getValue().action());
```

`AuditEvent` và `auditEvents` là API giả định ở đoạn minh họa độc lập; ví dụ này không thay cho `AuditPort` của `CheckoutCoordinator`. Nếu kiểm tra một giá trị đơn giản, `verify(audit).record("ORDER-7", "PAID")` rõ hơn. Captor giúp quan sát **dữ liệu**, không tự đặt ràng buộc thứ tự giữa các port.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Test đỏ sau khi hoán đổi audit và metric | `InOrder` ràng buộc hai thao tác vốn độc lập | Bỏ thứ tự không thuộc hợp đồng; giữ `verify` từng tác dụng phụ |
| Test xanh dù thu tiền trước khi giữ hàng | Chỉ verify từng lời gọi riêng, không kiểm tra quan hệ bắt buộc | Dùng `InOrder` cho `reserve -> charge` nếu đây là cam kết nghiệp vụ |
| Test thất bại khi thêm một metric mới | `verifyNoMoreInteractions(metrics)` ràng buộc quá rộng | Chỉ cấm các tương tác bị hợp đồng cấm |
| Test nhánh lỗi vẫn gửi biên nhận nhưng không bị phát hiện | Chỉ assert exception; thiếu điều kiện cấm tác dụng phụ | Thêm `verifyNoInteractions(receipts)` hoặc `never()` thích hợp |
| `InOrder` thất bại dù các lời gọi đều tồn tại | Thứ tự thực tế khác kỳ vọng | Xác định thứ tự sai có gây lỗi nghiệp vụ không trước khi sửa |
| Test phụ thuộc vào thứ tự duyệt `HashMap` | Dữ liệu duyệt không được đảm bảo theo thứ tự mong đợi | Kiểm tra nội dung không thứ tự, hoặc chọn cấu trúc/sắp xếp có hợp đồng rõ |
| Test bất đồng bộ đỏ thất thường | Dựa vào scheduler hoặc `Thread.sleep` | Đồng bộ theo điểm hoàn tất, không áp đặt thứ tự ngoài hợp đồng |
| Tất cả tương tác đều dùng `any()` | Test quá lỏng, có thể không phát hiện sai đối số | Chọn literal/`eq` hoặc matcher phù hợp |
| Sau refactor phải sửa hàng loạt verification | Test đang mô tả chi tiết nội bộ | Thu hẹp verify về kết quả và tác dụng phụ bắt buộc |

**Bẫy quan trọng:** `InOrder` không phải giải pháp cho mọi test có nhiều mock. Câu hỏi đầu tiên phải là *“Có yêu cầu bắt buộc trước–sau không?”*, không phải *“Tôi có thể kiểm chứng thứ tự bằng Mockito không?”*.

## 15. Quy trình chọn có dùng InOrder hay không

Trước khi viết `InOrder`, áp dụng bảy bước:

1. **Liệt kê tác dụng phụ** mà service phải thực hiện trong kịch bản.
2. **Phân loại phụ thuộc dữ liệu:** B có cần kết quả từ A để hoạt động đúng không?
3. **Phân loại phụ thuộc nghiệp vụ:** đảo A và B có thể thu tiền sai, gửi trạng thái sai hoặc vi phạm giao thức không?
4. **Xét lỗi và transaction:** A lỗi thì B có được thực hiện không, và việc hoán đổi có đổi hành vi không?
5. **Chọn kiểm chứng tối thiểu:** dùng `verify` riêng lẻ nếu chỉ yêu cầu từng tương tác tồn tại.
6. **Chỉ thêm `InOrder` cho các cạnh bắt buộc:** ví dụ giữ hàng trước thu tiền; không kéo toàn bộ logger/metric vào cùng chuỗi.
7. **Thử tưởng tượng refactor:** nếu đảo hai dòng mà hợp đồng vẫn đúng, test có cần giữ nguyên màu xanh không?

Một test tốt làm người đọc hiểu **điều gì không thể đảo** và **điều gì có thể thay đổi tự do**. Đó là lợi ích của việc kiểm chứng thứ tự có chọn lọc.

## 16. Bài tập thực hành

Cho một workflow đăng ký người dùng với các interface:

```java
interface AccountRepository {
    String save(String email); // Trả accountId mới.
}

interface WelcomeEmailPort {
    void send(String email, String accountId);
}

interface RegistrationAuditPort {
    void record(String accountId, String event);
}

interface RegistrationMetricsPort {
    void increment(String metricName);
}
```

Yêu cầu của `RegistrationService.register(email)`:

- Email phải hợp lệ trước khi truy cập các port.
- `AccountRepository.save(...)` phải hoàn thành thành công trước khi có thể gửi email chào mừng chứa `accountId` vừa tạo.
- Sau khi lưu thành công, hệ thống phải gửi email, ghi audit `REGISTERED` và tăng metric `registration.success`.
- Trong bài tập, **không có yêu cầu thứ tự tương đối** giữa gửi email, ghi audit và tăng metric; giả định việc xử lý lỗi của chúng được xác định sao cho thay đổi trình tự không ảnh hưởng hợp đồng đang kiểm tra.

Viết bốn test:

1. **Đăng ký thành công:** stub `save("a@example.test")` trả `"U-8"`, assert kết quả đăng ký; verify email, audit, metrics **riêng lẻ**.
2. **Email không hợp lệ:** không stub, assert ngoại lệ và `verifyNoInteractions(...)` với cả bốn port.
3. **Lỗi lưu account:** stub `save(...)` ném ngoại lệ; verify không gửi email, không ghi audit, không tăng metric.
4. **Thứ tự bắt buộc:** dùng `InOrder` chỉ cho `AccountRepository` và `WelcomeEmailPort`, kiểm tra `save(...)` trước `send(...)`.

Sau đó đổi thứ tự ba dòng email/audit/metric trong production code. Bốn test **nên tiếp tục xanh** nếu hợp đồng giữ nguyên. Cuối cùng, thử đảo thao tác lưu account và gửi email hoặc gửi email trước khi có accountId hợp lệ; bài test về thứ tự hoặc kết quả phải phát hiện vấn đề.

### Câu hỏi tự kiểm tra

1. Vì sao `verify(audit)...` và `verify(metrics)...` đủ để xác nhận hai tác dụng phụ mà không cần `InOrder`?
2. `verifyNoInteractions(audit)` và `verify(audit, never()).record("U-8", "REGISTERED")` khác nhau ở đâu?
3. Vì sao `verifyNoMoreInteractions` có thể làm test đỏ khi bổ sung logging/metric không quan trọng?
4. Nếu email gửi thất bại khiến audit không chạy, hai thao tác còn thật sự độc lập không? Cần làm rõ chính sách lỗi nào?
5. Nếu hai sự kiện phải được consumer xử lý theo thứ tự, `InOrder` trên producer mock có đủ chứng minh điều đó không?

## 17. Tổng kết

**`InOrder` là công cụ kiểm chứng thứ tự của những lời gọi được ghi nhận trên mock, không phải mặc định bắt buộc của mọi unit test có nhiều cộng tác viên.** Đối với những thao tác độc lập, dùng `verify(...)` riêng lẻ để xác nhận đúng method, đối số và số lần mà không khóa thứ tự tương đối. Đối với những bước có quan hệ nhân quả hoặc hợp đồng trước–sau quan trọng, dùng `InOrder` có chọn lọc để bảo vệ đúng quan hệ đó.

Trước khi xem hai thao tác là độc lập, hãy xét **dữ liệu phụ thuộc, tác dụng phụ, chính sách lỗi, transaction và bất đồng bộ**. Cuối cùng, kết hợp verification với assertion kết quả nghiệp vụ và các nhánh phủ định có ý nghĩa. Mục tiêu là phát hiện lỗi thật — như thu tiền sai trình tự, phát biên nhận sai điều kiện hoặc bỏ sót audit — mà vẫn giữ test bền vững khi refactor những thứ tự không thuộc hợp đồng.
