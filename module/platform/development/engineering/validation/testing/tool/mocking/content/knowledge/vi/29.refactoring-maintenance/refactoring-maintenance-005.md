# Giảm phụ thuộc vào thứ tự gọi không thuộc hợp đồng

> **Tái cấu trúc và bảo trì — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Một unit test có thể kiểm tra đúng kết quả nhưng vẫn thất bại sau một refactor hợp lệ chỉ vì hai dependency độc lập được gọi theo thứ tự khác nhau. Ví dụ, một service ghi audit rồi cập nhật metric; nếu hai thao tác không phụ thuộc nhau, đổi thứ tự của chúng không làm thay đổi nghiệp vụ. Test khóa thứ tự này đang kiểm tra **chi tiết triển khai** thay vì hợp đồng. Bài học hướng dẫn phân biệt **thứ tự thực sự có ý nghĩa** với thứ tự tình cờ, sử dụng Mockito verification không phụ thuộc thứ tự, áp dụng `InOrder` có chọn lọc, và thiết kế test bền vững qua refactor mà vẫn bảo vệ các ràng buộc quan trọng như reserve trước charge hoặc commit trước publish.

## 1. Vấn đề: test ghi lại thứ tự hiện tại thay vì yêu cầu nghiệp vụ

Giả sử một `CheckoutService` xử lý đơn hàng bằng cách:

1. Giữ hàng trong kho.
2. Thu tiền qua payment gateway.
3. Gửi biên nhận.
4. Ghi audit.
5. Cập nhật metric.

Một test có thể yêu cầu cả năm lời gọi xuất hiện theo đúng thứ tự trên. Nhưng không phải mọi thứ tự đều là hợp đồng.

- **Giữ hàng trước thu tiền** có thể là quy tắc nghiệp vụ: không thu tiền nếu không giữ được hàng.
- **Thu tiền trước gửi biên nhận** có thể là quy tắc nghiệp vụ: không thông báo đã thanh toán trước khi gateway chấp nhận.
- **Ghi audit trước hay cập nhật metric trước** có thể không ảnh hưởng kết quả, nếu hai cổng độc lập và không có yêu cầu thứ tự.

Nếu test khóa cả năm bước, việc đổi vị trí audit và metric có thể làm test đỏ dù hành vi quan sát được vẫn đúng.

### Hai loại thứ tự cần phân biệt

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Thứ tự thuộc hợp đồng** | Đảo thứ tự có thể làm thay đổi tính đúng, an toàn hoặc kết quả nghiệp vụ. | Reserve phải thành công trước charge; persist trước khi phát event. |
| **Thứ tự triển khai tình cờ** | Đảo thứ tự không làm thay đổi hợp đồng hoặc kết quả mà test cần bảo vệ. | Ghi metric và audit độc lập; đọc hai cấu hình không phụ thuộc nhau. |

Mục tiêu không phải xóa mọi kiểm tra thứ tự. Mục tiêu là **chỉ kiểm tra những quan hệ thứ tự mà hệ thống cam kết**.

## 2. Test nên bảo vệ điều gì?

Một unit test có thể kiểm tra nhiều khía cạnh, nhưng cần biết đâu là điều quan trọng:

- **Outcome:** giá trị trả về hoặc exception.
- **State:** trạng thái domain sau khi thao tác.
- **Side effect:** command gửi qua cổng bên ngoài, như charge, persist hoặc publish.
- **Cardinality:** hiệu ứng xảy ra bao nhiêu lần.
- **Ordering:** hiệu ứng nào phải xảy ra trước hiệu ứng nào.

Thứ tự là một chiều của hợp đồng; không phải mọi test đều cần kiểm tra đủ cả năm chiều.

Ví dụ: nếu hai thao tác `audit.record(...)` và `metrics.increment(...)` độc lập, test có thể xác nhận mỗi thao tác được gọi đúng một lần mà không yêu cầu thao tác nào xảy ra trước.

```java
verify(audit).record("ORDER_PAID", "ORD-51");
verify(metrics).increment("checkout.success");
```

Hai verification này không quy định thứ tự giữa hai mock. Test vẫn bảo vệ việc audit và metric đều được ghi nhận.

Ngược lại, nếu phải bảo vệ thứ tự reserve trước charge:

```java
InOrder flow = inOrder(inventory, payment);

flow.verify(inventory).reserve("ORD-51", "BOOK", 2);
flow.verify(payment).charge("ORD-51", new BigDecimal("250.00"));
```

Đây là một ràng buộc có ý nghĩa vì charge trước khi giữ hàng có thể thu tiền cho một đơn không thể đáp ứng.

## 3. Mockito verification mặc định không yêu cầu thứ tự toàn cục

Khi viết:

```java
verify(repository).save(expectedOrder);
verify(events).publish(expectedEvent);
verify(metrics).increment("order.created");
```

Mockito tìm các invocation phù hợp với từng verification trên mock tương ứng. Những dòng verification không có nghĩa là test bắt buộc SUT phải gọi repository trước events rồi mới tới metrics.

Bạn có thể đổi thứ tự các dòng verification:

```java
verify(metrics).increment("order.created");
verify(events).publish(expectedEvent);
verify(repository).save(expectedOrder);
```

và test vẫn kiểm tra cùng các điều kiện. Đây là cách viết phù hợp khi các side effect **độc lập về mặt hợp đồng**.

### Một số verification không phụ thuộc thứ tự

```java
verify(mock).read("A");
verify(mock).read("B");

verify(mock, times(2)).read(anyString());
```

Các kiểm tra trên xác nhận những invocation phù hợp và tổng số lần, không khẳng định thứ tự A rồi B. Nếu test cần kiểm tra thứ tự A rồi B, hãy dùng `InOrder` rõ ràng.

**Lưu ý:** `verify(mock).method(...)` mặc định kiểm tra một lần cho invocation khớp. Nếu cần nhiều lần, dùng `times(n)`, `atLeast(n)` hoặc `atMost(n)` theo hợp đồng. Cardinality và ordering là hai vấn đề riêng.

## 4. `InOrder`: chỉ dùng khi thứ tự là yêu cầu

Mockito cung cấp `InOrder` để xác minh một chuỗi invocation:

```java
InOrder order = inOrder(inventory, payment);

order.verify(inventory).reserve(
        "ORD-51", "BOOK", 2);

order.verify(payment).charge(
        "ORD-51", new BigDecimal("250.00"));
```

`InOrder` có thể bao gồm nhiều mock. Nó kiểm tra **thứ tự tương đối của các invocation được verify**, không tự biến tất cả lời gọi trong hệ thống thành một chuỗi liền kề bắt buộc.

Ví dụ, nếu giữa reserve và charge có một lời gọi audit không thuộc sequence, test có thể vẫn kiểm tra reserve trước charge mà không cần đưa audit vào `InOrder`.

### Verify có chọn lọc

Một cách dùng dễ bảo trì:

```java
InOrder criticalFlow = inOrder(inventory, payment, receiptSender);

criticalFlow.verify(inventory).reserve(orderId, sku, quantity);
criticalFlow.verify(payment).charge(orderId, amount);
criticalFlow.verify(receiptSender).send(orderId, paymentId);

// Các tương tác độc lập được kiểm tra riêng:
verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");
```

Đoạn này diễn đạt đúng ba mốc thứ tự quan trọng, còn audit/metric được kiểm tra theo sự tồn tại và đối số. Không cần đưa chúng vào sequence nếu nghiệp vụ không yêu cầu.

### `InOrder` không đồng nghĩa “không có lời gọi thừa”

Một chuỗi `InOrder` xác minh thứ tự những invocation được yêu cầu. Nếu cần cấm interaction dư, Mockito có `verifyNoMoreInteractions` hoặc `InOrder.verifyNoMoreInteractions`, nhưng đây là **một ràng buộc riêng**. Không thêm chỉ để test có vẻ chặt chẽ hơn.

## 5. Ví dụ phản refactor: test quá chặt

Một test viết theo implementation:

```java
InOrder order = inOrder(inventory, payment, receiptSender, audit, metrics);

order.verify(inventory).reserve(orderId, sku, quantity);
order.verify(payment).charge(orderId, amount);
order.verify(receiptSender).send(orderId, paymentId);
order.verify(audit).record("ORDER_PAID", orderId);
order.verify(metrics).increment("checkout.success");
```

Giả sử team chuyển metric trước audit để đo thời điểm xử lý:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", orderId);
```

Nếu hai cổng độc lập, test trước đó thất bại vì **chi tiết thứ tự**. Nó không chứng minh service đã trả sai receipt, thu tiền sai hoặc gửi thông báo sai.

### Sửa test theo hợp đồng

```java
InOrder criticalFlow = inOrder(inventory, payment, receiptSender);

criticalFlow.verify(inventory).reserve(orderId, sku, quantity);
criticalFlow.verify(payment).charge(orderId, amount);
criticalFlow.verify(receiptSender).send(orderId, paymentId);

verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");
```

Giờ đây, refactor đổi vị trí audit và metric không ảnh hưởng test, trong khi thứ tự giữ hàng → thu tiền → gửi biên nhận vẫn được bảo vệ.

**Điểm cốt lõi:** một test bền không phải test có ít assertion; đó là test có assertion đúng mức hợp đồng.

## 6. Khi nào thứ tự thật sự quan trọng?

Giữ `InOrder` hoặc kiểm tra protocol khi việc đảo thứ tự có thể gây lỗi hoặc side effect không thể hoàn tác:

| Quy trình | Quan hệ thứ tự cần bảo vệ | Rủi ro nếu đảo |
| --- | --- | --- |
| Reserve inventory → charge payment | Giữ hàng trước khi thu tiền. | Thu tiền cho hàng không còn. |
| Authorize → capture | Authorize trước capture theo giao thức gateway. | Thao tác tài chính không hợp lệ. |
| Persist state → publish event | Lưu trạng thái trước khi phát thông báo, nếu kiến trúc yêu cầu. | Consumer thấy event nhưng chưa thấy dữ liệu. |
| Authenticate → authorize → execute | Xác thực và kiểm tra quyền trước thao tác. | Thực thi khi chưa được phép. |
| Acquire lock → update → release lock | Giữ lock trong vùng critical section. | Race/corrupt state. |
| Validate → mutate | Kiểm tra đầu vào trước side effect. | Dữ liệu không hợp lệ gây thay đổi hệ thống. |

Nhưng phải hiểu **protocol thật**. Với transactional outbox, thứ tự “ghi DB rồi publish trực tiếp” có thể không phải thiết kế đúng; hợp đồng có thể là persist business row và outbox record trong cùng transaction, rồi publisher độc lập phát event sau đó. Test cần phản ánh kiến trúc thực, không áp đặt một chuỗi đơn giản hóa.

### Không biến implementation detail thành protocol

Ví dụ, `formatCurrency` và `buildLogMessage` có thể chạy theo thứ tự khác mà không ảnh hưởng giao dịch. Nếu không có side effect hoặc dependency dataflow, đừng đưa các helper này vào `InOrder`.

## 7. Cardinality, ordering và argument matching là ba trục độc lập

Một test có thể cần xác nhận:

- Đúng request.
- Đúng số lần.
- Đúng quan hệ thứ tự.

Không nên nhầm chúng thành một kiểm tra.

```java
verify(payment, times(1)).charge(expectedRequest);
```

đòi một lần charge khớp request, nhưng **không yêu cầu** một lời gọi khác trên mock phải xảy ra trước/sau.

```java
InOrder order = inOrder(inventory, payment);
order.verify(inventory).reserve(expectedReservation);
order.verify(payment).charge(expectedRequest);
```

kiểm tra quan hệ thứ tự của hai invocation, nhưng không tự khẳng định mọi invocation khác trên mọi mock đều bị cấm.

```java
verify(payment, never()).refund(any());
```

cấm invocation refund khớp matcher, không liên quan đến thứ tự reserve/charge.

### Bảng chọn API

| Ý định | API Mockito | Có ràng buộc thứ tự? |
| --- | --- | --- |
| Một method phải được gọi | `verify(mock).method(...)` | Không. |
| Một method đúng N lần | `verify(mock, times(N)).method(...)` | Không. |
| Một method không được gọi | `verify(mock, never()).method(...)` | Không. |
| Các lời gọi độc lập đều phải xảy ra | Nhiều `verify(...)` thông thường | Không. |
| A phải trước B | `InOrder` | Có, theo các invocation được verify. |
| Không còn interaction chưa verify | `verifyNoMoreInteractions(...)` | Không phải công cụ mô tả protocol; nó cấm interaction dư. |
| Không có interaction nào | `verifyNoInteractions(...)` | Không; nó kiểm tra zero interaction. |

## 8. Không dùng `verifyNoMoreInteractions` để ép toàn bộ thứ tự

Một anti-pattern:

```java
verify(inventory).reserve(orderId, sku, quantity);
verify(payment).charge(orderId, amount);
verify(receiptSender).send(orderId, paymentId);
verify(audit).record("ORDER_PAID", orderId);
verify(metrics).increment("checkout.success");

verifyNoMoreInteractions(
        inventory, payment, receiptSender, audit, metrics);
```

Các verification riêng không áp đặt thứ tự, nhưng `verifyNoMoreInteractions` bổ sung yêu cầu không còn invocation chưa verify. Nếu sau này SUT thêm một lời gọi telemetry hợp lệ, test có thể fail.

Dùng `verifyNoMoreInteractions` khi **không có interaction nào khác trên mock đó thuộc hợp đồng**, chẳng hạn một cổng payment phải chỉ nhận đúng một command charge trong test.

Không cần gọi nó ở cuối mọi test. Mockito cũng khuyến cáo tránh lạm dụng vì có thể làm test over-specified.

### Phân biệt với `verifyNoInteractions`

`verifyNoInteractions(mock)` nói mock chưa từng nhận invocation; `verifyNoMoreInteractions(mock)` nói không còn invocation chưa được xác minh. Cả hai không thay thế `InOrder`.

## 9. Nhiều mock: thứ tự giữa dependency và thứ tự trong từng dependency

Giả sử SUT gọi:

```text
inventory.reserve(...)
payment.charge(...)
audit.record(...)
metrics.increment(...)
receiptSender.send(...)
```

Có thể có hợp đồng chỉ yêu cầu:

- Inventory phải trước payment.
- Payment phải trước receipt sender.
- Audit và metrics phải xảy ra trong một lượt thành công.
- Audit/metrics không có thứ tự quy định so với nhau.

Khi đó:

```java
InOrder flow = inOrder(inventory, payment, receiptSender);
flow.verify(inventory).reserve(...);
flow.verify(payment).charge(...);
flow.verify(receiptSender).send(...);

verify(audit).record(...);
verify(metrics).increment(...);
```

Đây là **partial order** (một phần thứ tự): chỉ khóa quan hệ được yêu cầu. Không cần biến toàn bộ hành vi thành một total order.

### Partial order và total order

```mermaid
flowchart TD
    R[Reserve] --> P[Charge]
    P --> S[Send receipt]
    A[Audit] ---|independent of| M[Metric]
```

Sơ đồ biểu diễn các quan hệ bắt buộc và hai thao tác độc lập. Audit có thể chạy trước metric hoặc metric trước audit nếu hợp đồng không quy định thứ tự.

Dùng nhiều `verify(...)` cho các node độc lập; dùng `InOrder` chỉ cho đường reserve → charge → receipt.

## 10. Thứ tự gọi method và thứ tự hoàn tất tác vụ async không giống nhau

Trong code bất đồng bộ, một method có thể **submit** task trước, nhưng task hoàn tất sau. Một test cần phân biệt:

- Thứ tự gọi `executor.execute(...)`.
- Thứ tự task bắt đầu.
- Thứ tự side effect bên trong task.
- Thứ tự các future hoàn tất.

Nếu hợp đồng chỉ yêu cầu submit hai tác vụ, không nên dùng `InOrder` để áp đặt thứ tự hoàn tất của chúng khi executor có quyền chạy song song.

Nếu hợp đồng yêu cầu **một side effect xảy ra sau khi future A hoàn thành**, cần test đúng completion boundary, có synchronization/controlled executor. Không thể suy ra điều đó chỉ từ thứ tự dòng code submit.

### Tránh test race

```java
// Không ổn: verification có thể chạy trước worker.
sut.processAsync(request);
verify(events).publish(expectedEvent);
```

```java
// Tốt hơn nếu future hoàn tất sau publish:
sut.processAsync(request).join();
verify(events).publish(expectedEvent);
```

Nếu future không đại diện toàn bộ workflow, inject executor/scheduler hoặc một completion signal phù hợp. Không dùng `Thread.sleep` để làm cho thứ tự “có vẻ ổn”.

## 11. ArgumentCaptor và thứ tự phần tử được capture

`ArgumentCaptor.getAllValues()` trả danh sách theo thứ tự invocation được capture. Vì vậy nếu test làm:

```java
ArgumentCaptor<Event> captor =
        ArgumentCaptor.forClass(Event.class);

verify(publisher, times(2)).publish(captor.capture());

List<Event> events = captor.getAllValues();
```

rồi assert `events.get(0)` là A và `events.get(1)` là B, test đã tạo **một ràng buộc thứ tự**.

Nếu thứ tự không thuộc hợp đồng, hãy kiểm tra nội dung theo cách không phụ thuộc thứ tự. Với các giá trị không trùng:

```java
Set<Event> actual = new HashSet<>(captor.getAllValues());

assertEquals(Set.of(expectedA, expectedB), actual);
```

Nếu có phần tử trùng và số lần xuất hiện là quan trọng, đừng dùng Set vì nó loại duplicates. Có thể so sánh danh sách đã sort theo khóa ổn định hoặc đếm tần suất bằng Map.

**Đừng vô tình biến capture order thành hợp đồng.** Captor hữu ích để kiểm tra payload, không tự có nghĩa thứ tự phát event là điều cần bảo vệ.

## 12. Những lý do chính đáng để dùng `InOrder`

Dùng `InOrder` khi bạn có thể viết câu yêu cầu bằng ngôn ngữ nghiệp vụ:

- “Chỉ capture sau khi authorize thành công.”
- “Không publish event trước khi lưu outbox record.”
- “Không gửi receipt trước khi payment trả reference.”
- “Không giải phóng lock trước khi cập nhật xong.”
- “Không thực hiện command trước khi xác thực quyền.”
- “Retry phải xảy ra sau lần thất bại trước, không đồng thời hoặc đảo kết quả.”

Nếu không thể giải thích **vì sao thứ tự quan trọng**, hãy cân nhắc chỉ verify sự tồn tại, đối số và số lần.

### Đừng dùng thứ tự để test implementation của thuật toán

Ví dụ một thuật toán có thể duyệt collection theo thứ tự khác nhưng vẫn trả cùng tập kết quả. Nếu thứ tự đầu ra không thuộc API, test không nên assert list theo thứ tự ngẫu nhiên. Nếu thứ tự đầu ra là contract, assert thứ tự output là đúng; đó là **behavior công khai**, không phải interaction ordering nội bộ.

## 13. Một checklist ngắn trước khi thêm `InOrder`

1. Đảo thứ tự hai invocation có làm thay đổi kết quả hoặc vi phạm protocol không?
2. Có side effect không thể hoàn tác nào cần xảy ra sau một điều kiện trước đó không?
3. Có thể mô tả thứ tự bằng một câu nghiệp vụ ngắn không?
4. Có đang đưa helper, logger, metric hoặc truy vấn độc lập vào sequence không?
5. Có thể chỉ verify một vài mốc quan trọng thay vì tất cả lời gọi không?
6. Cardinality đã được kiểm tra riêng nếu cần chưa?
7. Có đang dùng `verifyNoMoreInteractions` để khóa mọi thứ một cách không cần thiết không?
8. Với async, test đang kiểm tra invocation order, execution order hay completion order?
9. Với ArgumentCaptor, có đang vô tình assert thứ tự capture không?
10. Sau khi refactor đổi thứ tự không thuộc hợp đồng, test vẫn có thể pass chứ?

Nếu câu trả lời cho câu 1–3 là “không”, thông thường không cần `InOrder`.


## 14. Ví dụ hoàn chỉnh: Java 17 + JUnit 5 + Mockito

Ví dụ sau có một `CheckoutService` thật và năm dependency mock. Hợp đồng được định nghĩa:

- Catalog trả đơn giá hợp lệ trước khi tiếp tục.
- Inventory phải reserve thành công **trước khi payment charge**.
- Chỉ sau charge thành công mới gửi receipt.
- Audit và metric đều phải được ghi nhận, nhưng **không có thứ tự bắt buộc giữa hai thao tác**.
- Nếu hết hàng hoặc payment bị từ chối, không gửi receipt, không ghi audit thành công và không tăng metric thành công.

### Mã nguồn test tự chứa

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceOrderingTest {

    record CheckoutRequest(
            String orderId, String sku, int quantity) { }

    record ChargeRequest(
            String orderId, BigDecimal amount) { }

    record Receipt(
            String orderId,
            BigDecimal total,
            String paymentId) { }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface InventoryPort {
        boolean reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface ReceiptSender {
        void send(String orderId, String paymentId);
    }

    interface AuditPort {
        void record(String event, String orderId);
    }

    interface MetricsPort {
        void increment(String metricName);
    }

    static final class OutOfStockException
            extends RuntimeException {
        OutOfStockException(String sku) {
            super("out of stock: " + sku);
        }
    }

    static final class PaymentDeclinedException
            extends RuntimeException {
        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final ReceiptSender receiptSender;
        private final AuditPort audit;
        private final MetricsPort metrics;

        CheckoutService(
                CatalogPort catalog,
                InventoryPort inventory,
                PaymentPort payment,
                ReceiptSender receiptSender,
                AuditPort audit,
                MetricsPort metrics) {
            this.catalog = catalog;
            this.inventory = inventory;
            this.payment = payment;
            this.receiptSender = receiptSender;
            this.audit = audit;
            this.metrics = metrics;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(request.quantity()));

            if (!inventory.reserve(
                    request.orderId(),
                    request.sku(),
                    request.quantity())) {
                throw new OutOfStockException(request.sku());
            }

            String paymentId = payment.charge(
                    new ChargeRequest(request.orderId(), total));

            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            receiptSender.send(request.orderId(), paymentId);

            // Hai side effect độc lập về mặt hợp đồng.
            // Có thể đổi thứ tự hai dòng này khi refactor.
            audit.record("ORDER_PAID", request.orderId());
            metrics.increment("checkout.success");

            return new Receipt(
                    request.orderId(), total, paymentId);
        }
    }

    @Mock CatalogPort catalog;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock ReceiptSender receiptSender;
    @Mock AuditPort audit;
    @Mock MetricsPort metrics;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                catalog, inventory, payment,
                receiptSender, audit, metrics);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest("ORD-51", "BOOK", 2);
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-51", new BigDecimal("250.00"));
    }

    @Test
    void success_only_critical_order_is_verified() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(expectedCharge()))
                .thenReturn("PAY-51");

        Receipt result = sut.checkout(validRequest());

        assertAll("receipt",
                () -> assertEquals("ORD-51", result.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), result.total()),
                () -> assertEquals("PAY-51", result.paymentId())
        );

        // Chỉ ba quan hệ thứ tự thuộc hợp đồng:
        // reserve -> charge -> send receipt.
        InOrder criticalFlow =
                inOrder(inventory, payment, receiptSender);

        criticalFlow.verify(inventory)
                .reserve("ORD-51", "BOOK", 2);

        criticalFlow.verify(payment)
                .charge(expectedCharge());

        criticalFlow.verify(receiptSender)
                .send("ORD-51", "PAY-51");

        // Audit và metric phải xảy ra, nhưng không khóa
        // thứ tự tương đối giữa hai dependency này.
        verify(audit).record("ORDER_PAID", "ORD-51");
        verify(metrics).increment("checkout.success");
    }

    @Test
    void out_of_stock_does_not_charge_or_send_receipt() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(false);

        OutOfStockException failure = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validRequest()));

        assertEquals("out of stock: BOOK", failure.getMessage());

        verify(inventory).reserve("ORD-51", "BOOK", 2);

        // Catalog đã được đọc và inventory đã được gọi.
        // Những side effect sau reserve không được xảy ra.
        verifyNoInteractions(payment, receiptSender, audit, metrics);
    }

    @Test
    void declined_payment_does_not_send_success_effects() {
        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        when(inventory.reserve("ORD-51", "BOOK", 2))
                .thenReturn(true);

        PaymentDeclinedException declined =
                new PaymentDeclinedException("declined");

        when(payment.charge(expectedCharge()))
                .thenThrow(declined);

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);

        // Charge attempt đã xảy ra; chỉ các effect sau đó bị cấm.
        verify(payment).charge(expectedCharge());
        verifyNoInteractions(receiptSender, audit, metrics);
    }

    @Test
    void invalid_input_stops_before_any_dependency() {
        CheckoutRequest invalid =
                new CheckoutRequest("ORD-51", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", failure.getMessage());
        verifyNoInteractions(
                catalog, inventory, payment,
                receiptSender, audit, metrics);
    }
}
```

### Tại sao test thành công không đưa audit và metric vào `InOrder`?

Test chỉ yêu cầu:

- Inventory reserve trước payment charge.
- Payment charge trước khi gửi receipt.
- Audit được ghi.
- Metric được tăng.

Nó **không yêu cầu** audit trước metric. Nếu một refactor hợp lệ đổi:

```java
audit.record("ORDER_PAID", request.orderId());
metrics.increment("checkout.success");
```

thành:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", request.orderId());
```

thì test thành công vẫn bảo vệ cùng một hợp đồng. Hai lời gọi độc lập vẫn được verify riêng.

### Một chi tiết quan trọng về ví dụ

`verifyNoInteractions(payment, receiptSender, audit, metrics)` trong test hết hàng có nghĩa các mock này **không được nhận bất kỳ lời gọi nào**. Catalog và inventory đã có invocation nên không nằm trong nhóm đó. Ở nhánh payment decline, payment đã nhận charge nên chỉ receipt/audit/metrics được yêu cầu zero interaction.

Test không dùng `verifyNoMoreInteractions` toàn cục. Nếu thêm một metric hợp lệ khác sau này, ta muốn đánh giá nó theo yêu cầu sản phẩm, không tự động làm hỏng test chỉ vì history có thêm invocation.

## 15. Refactor thử nghiệm: đổi thứ tự hai dependency độc lập

Giả sử implementation hiện tại:

```java
audit.record("ORDER_PAID", orderId);
metrics.increment("checkout.success");
```

Sau refactor:

```java
metrics.increment("checkout.success");
audit.record("ORDER_PAID", orderId);
```

Với test mục 14:

- `verify(audit).record(...)` vẫn tìm invocation audit.
- `verify(metrics).increment(...)` vẫn tìm invocation metric.
- `InOrder` chỉ chứa inventory, payment, receipt sender nên không quan tâm vị trí tương đối của audit/metric.
- Assertion receipt không thay đổi.

Test vẫn xanh nếu dữ liệu/side effect giữ đúng hợp đồng.

### Nếu test khóa toàn bộ thứ tự

```java
InOrder everything = inOrder(
        inventory, payment, receiptSender, audit, metrics);

everything.verify(inventory).reserve(...);
everything.verify(payment).charge(...);
everything.verify(receiptSender).send(...);
everything.verify(audit).record(...);
everything.verify(metrics).increment(...);
```

Sau khi đổi hai dòng audit/metric, test sẽ fail. Failure đó chỉ có ý nghĩa nếu **thứ tự audit trước metric đã được yêu cầu rõ ràng**. Nếu không, test đang bắt implementation phải giữ nguyên cách viết cũ.

### Quy trình review khi test đỏ sau refactor

1. Đọc verification thất bại và invocation thực tế.
2. Xác định test đang bảo vệ một protocol hay chỉ thứ tự code trước đây.
3. Đối chiếu yêu cầu nghiệp vụ/adapter contract.
4. Nếu thứ tự không thuộc hợp đồng, bỏ ràng buộc ordering không cần thiết, giữ verify method/argument/cardinality.
5. Nếu thứ tự thuộc hợp đồng, giữ `InOrder` và sửa SUT để bảo đảm quan hệ đó.
6. Chạy lại test liên quan và suite để phát hiện shared state.

Không sửa test đỏ theo phản xạ. **Một test fail sau refactor có thể đang chỉ ra regression thật hoặc một test over-specified.** Cần phân biệt bằng hợp đồng.

## 16. Kiểm tra thứ tự của cùng một mock và nhiều invocation

`InOrder` không chỉ dành cho các interface khác nhau. Nếu một mock nhận nhiều lời gọi:

```java
verify(queue).publish("A");
verify(queue).publish("B");
```

cách trên không bắt buộc A trước B. Nếu thứ tự là contract:

```java
InOrder order = inOrder(queue);
order.verify(queue).publish("A");
order.verify(queue).publish("B");
```

Nếu chỉ cần cả A và B được publish nhưng thứ tự không quan trọng, dùng các verification riêng hoặc capture danh sách rồi so sánh theo nội dung không phụ thuộc thứ tự.

### Cardinality độc lập với ordering

```java
verify(queue, times(2)).publish(any(Event.class));
```

chỉ xác nhận hai invocation khớp, không khẳng định event nào trước. Nếu cần “A rồi B đúng một lần”, `InOrder` với từng invocation sẽ biểu đạt thứ tự; cardinality cụ thể có thể được bổ sung khi hợp đồng đòi số lần chính xác.

### ArgumentCaptor có thể vô tình khóa order

```java
ArgumentCaptor<Event> captor =
        ArgumentCaptor.forClass(Event.class);

verify(queue, times(2)).publish(captor.capture());

List<Event> all = captor.getAllValues();
assertEquals("A", all.get(0).type());
assertEquals("B", all.get(1).type());
```

Đoạn cuối đã đặt ra hợp đồng A trước B. Nếu thứ tự không quan trọng, so sánh theo tập hoặc danh sách đã sort bằng khóa ổn định. Nếu event trùng nhau, dùng multiset/frequency map để vẫn kiểm tra đúng số lượng.

## 17. Các anti-pattern khiến test giòn

| Anti-pattern | Vấn đề | Cách viết bền hơn |
| --- | --- | --- |
| Một `InOrder` bao trùm mọi mock và mọi method. | Khóa implementation chi tiết, khó refactor. | Verify thứ tự các mốc quan trọng. |
| Dùng `verifyNoMoreInteractions` cuối mọi test. | Một interaction phụ hợp lệ có thể làm test đỏ. | Chỉ dùng ở cổng có hợp đồng cấm interaction dư. |
| Đặt audit/logger/metric vào sequence thanh toán. | Chi tiết phụ trợ bị coi như protocol. | Verify chúng riêng, không thứ tự. |
| Assert thứ tự `ArgumentCaptor.getAllValues()` dù API không quy định. | Vô tình tạo contract mới. | So sánh nội dung không phụ thuộc thứ tự. |
| Dùng `times(1)` cho mọi query vì implementation hiện tại gọi một lần. | Refactor caching/batching làm test đỏ. | Chỉ kiểm cardinality có ý nghĩa. |
| Dùng `any()` thay expected request để giảm lỗi. | Có thể bỏ lọt sai order ID/amount. | Matcher chính xác cho dữ liệu quan trọng. |
| Verify method nội bộ của collaborator không phải boundary. | Test phụ thuộc cấu trúc class. | Assert output và side effect công khai. |
| Dùng `Thread.sleep` để ép thứ tự async. | Timing phụ thuộc máy và load. | Await completion hoặc manual executor. |
| Dùng `InOrder` để khẳng định transaction đã commit. | Invocation order không chứng minh durability. | Integration test cho transaction/DB. |

### `Strictness.STRICT_STUBS` không phải ordering policy

Strict stubbing giúp phát hiện stub không dùng hoặc mismatch theo chính sách Mockito. Nó không có nghĩa tất cả interaction phải được verify theo thứ tự record. Đừng nhầm strict stubbing với `InOrder` hoặc `verifyNoMoreInteractions`.

## 18. Diễn giải các lỗi khi test thứ tự

| Triệu chứng | Câu hỏi chẩn đoán |
| --- | --- |
| `VerificationInOrderFailure` | Invocation được verify có xảy ra sau mốc trước đó trong sequence không? |
| `WantedButNotInvoked` | SUT có gọi đúng method/argument không, hay nhánh không chạy? |
| `TooManyActualInvocations` | Có side effect lặp vượt cardinality không? |
| `NeverWantedButInvoked` | Một invocation bị cấm có thực sự xảy ra không? |
| `NoInteractionsWanted` | Có invocation chưa verify hoặc mock lẽ ra phải không được gọi? |
| `PotentialStubbingProblem` | Stub có khớp tham số của invocation thực tế không? |

Khi `InOrder` thất bại, xem invocation thực tế trên **các mock tham gia sequence**. Cần phân biệt:
- SUT thực sự gọi sai thứ tự thuộc hợp đồng.
- Test đặt một dependency độc lập vào sequence.
- Một invocation trước đó đã tiêu thụ verification/cardinality theo cách test không dự kiến.
- Một task async làm thứ tự invocation không xác định.

Nếu hai operation độc lập, giải pháp đúng có thể là **bỏ khỏi sequence**, không phải thêm một sequence khác để ép thứ tự cũ.

## 19. Checklist review test trước khi merge

1. SUT là object thật và dependency được inject ở boundary rõ ràng?
2. Assertion kết quả/exception phản ánh outcome nghiệp vụ?
3. Các side effect quan trọng được verify đúng argument?
4. Cardinality có ý nghĩa nghiệp vụ hay chỉ phản ánh cách code hiện tại gọi?
5. Quan hệ thứ tự có thể diễn đạt bằng một yêu cầu cụ thể?
6. `InOrder` chỉ bao gồm các invocation cần có thứ tự?
7. Các dependency độc lập được verify riêng?
8. `verifyNoMoreInteractions` có thực sự cần thiết trên mock đó?
9. `verifyNoInteractions` có chỉ áp dụng cho những dependency thực sự không được gọi?
10. ArgumentCaptor có vô tình biến invocation order thành contract?
11. Async test có chờ đúng completion boundary?
12. Test không dùng sleep để đoán scheduler?
13. Matcher có kiểm tra đủ order ID, amount và payload?
14. Test có thể pass khi refactor đổi thứ tự không thuộc hợp đồng?
15. Test vẫn fail khi đảo thứ tự một protocol thực sự quan trọng?
16. Có thể giải thích mỗi verification bằng ngôn ngữ nghiệp vụ?
17. Có đang verify logger/helper/metric quá mức?
18. Có nhầm invocation order với transaction commit hoặc event delivery guarantee?
19. Test chạy độc lập và cùng suite có kết quả ổn định?
20. Sau refactor, test bảo vệ cùng hợp đồng chứ không bắt buộc giữ nguyên code shape?

## 20. Bài tập thực hành

### Bài tập A — Bỏ ordering không cần thiết

Một test dùng `InOrder` cho `repository.save`, `audit.record` và `metrics.increment`. Yêu cầu nghiệp vụ chỉ nói phải lưu order, ghi audit và cập nhật metric. Hãy bỏ `InOrder`, dùng ba `verify` riêng. Xác định test vẫn bắt được trường hợp thiếu một side effect nào.

### Bài tập B — Giữ ordering cần thiết

Một workflow yêu cầu reserve inventory trước charge. Dùng `InOrder` trên hai mock. Đảo thứ tự lời gọi trong SUT rồi quan sát test fail. Giải thích failure này khác với test khóa audit trước metric.

### Bài tập C — `verifyNoMoreInteractions` có thật sự cần?

Một `CatalogPort` có thể được đọc nhiều lần nhưng kết quả không thay đổi. Test đang gọi `verifyNoMoreInteractions(catalog)`. Hãy bỏ kiểm tra dư nếu số lần query không thuộc hợp đồng, giữ assertion tổng tiền và verification của payment.

### Bài tập D — Capture không phụ thuộc thứ tự

Publisher gửi hai event A và B nhưng API không quy định order. Dùng `ArgumentCaptor` rồi kiểm tra cả hai event theo tập hoặc frequency map. Viết thêm biến thể API quy định A trước B và chỉ khi đó mới assert thứ tự.

### Bài tập E — Async ordering

Một service submit hai task độc lập. Xác định test đang kiểm tra thứ tự submit, bắt đầu hay hoàn tất. Nếu không có hợp đồng order, không dùng `InOrder` để khóa thứ tự hoàn tất; dùng executor có kiểm soát để kiểm tra từng kết quả.

### Bài tập F — Review một test over-specified

Viết lại test sau:

```java
InOrder order = inOrder(
        catalog, inventory, payment, audit, metrics);

order.verify(catalog).unitPrice("BOOK");
order.verify(inventory).reserve("ORD-51", "BOOK", 2);
order.verify(payment).charge(expectedCharge());
order.verify(audit).record("ORDER_PAID", "ORD-51");
order.verify(metrics).increment("checkout.success");

verifyNoMoreInteractions(
        catalog, inventory, payment, audit, metrics);
```

Yêu cầu: chỉ giữ các quan hệ thứ tự có lý do; vẫn verify payload, số lần và side effect cần thiết.

## 21. Câu hỏi tự kiểm tra

**1. Vì sao một test có thể fail sau refactor dù output không đổi?**  
Vì test có thể khóa thứ tự invocation hoặc chi tiết implementation không thuộc hợp đồng.

**2. Các lệnh `verify(mock).method(...)` riêng lẻ có bắt buộc thứ tự không?**  
Không. Chúng xác minh invocation phù hợp mà không áp đặt thứ tự giữa các verification.

**3. Khi nào dùng `InOrder`?**  
Khi thứ tự tương đối giữa các invocation là một phần của giao thức/nghiệp vụ, ví dụ reserve trước charge.

**4. `InOrder` có bắt buộc đưa mọi interaction vào sequence không?**  
Không. Có thể verify có chọn lọc các invocation quan trọng, bỏ các tương tác độc lập.

**5. `verifyNoMoreInteractions` có thay thế `InOrder` không?**  
Không. Nó kiểm tra invocation còn chưa được verify, không mô tả thứ tự giao thức.

**6. Vì sao không nên gọi `verifyNoMoreInteractions` ở cuối mọi test?**  
Nó có thể làm test gãy khi thêm interaction hợp lệ không thuộc hợp đồng đang kiểm tra.

**7. Audit và metric độc lập nên kiểm tra thế nào?**  
Dùng các `verify` riêng cho method, argument và cardinality cần thiết; không đặt chúng vào cùng `InOrder` nếu thứ tự không quan trọng.

**8. Reserve phải trước charge là loại thứ tự nào?**  
Thứ tự thuộc hợp đồng nếu charge trước reserve có thể gây giao dịch sai hoặc thu tiền cho hàng không thể đáp ứng.

**9. `verify(mock, times(2))` có kiểm tra thứ tự hai invocation không?**  
Không. Nó kiểm tra cardinality của invocation khớp.

**10. `ArgumentCaptor.getAllValues()` có giữ thứ tự capture không?**  
Có. Assert theo index sẽ tạo ràng buộc thứ tự; chỉ làm vậy nếu thứ tự là contract.

**11. Nếu thứ tự event không quan trọng, so sánh captor thế nào?**  
So sánh theo tập/danh sách đã sort hoặc frequency map, giữ cả số lượng khi có duplicates.

**12. Có nên dùng `InOrder` để chứng minh DB transaction đã commit?**  
Không. Nó chứng minh thứ tự lời gọi mock, không chứng minh transaction durability. Cần integration test.

**13. Async submit order có đồng nghĩa completion order không?**  
Không. Executor có thể chạy task song song và hoàn tất theo thứ tự khác.

**14. Vì sao `Thread.sleep` không phải cách kiểm tra ordering ổn định?**  
Vì nó không tạo synchronization guarantee và phụ thuộc CPU/load.

**15. Mockito strict stubbing có phải chế độ kiểm tra thứ tự không?**  
Không. Nó tập trung vào stub không dùng/mismatch, khác với `InOrder`.

**16. Nếu một test đỏ vì audit và metric đổi vị trí, cần làm gì?**  
Kiểm tra hợp đồng. Nếu độc lập, verify riêng và bỏ ordering không cần thiết; nếu thứ tự có ý nghĩa, giữ constraint và sửa SUT.

**17. Có thể dùng `InOrder` trên nhiều mock không?**  
Có. Truyền các mock cần kiểm tra vào `inOrder(mock1, mock2, ...)`.

**18. `verifyNoInteractions` khác `verifyNoMoreInteractions` thế nào?**  
Một cái đòi không có invocation nào; cái kia đòi không còn invocation chưa được xác minh.

**19. Làm thế nào biết thứ tự là contract?**  
Có thể nêu hậu quả nghiệp vụ/an toàn khi đảo thứ tự, và yêu cầu đó được mô tả trong protocol hoặc behavior công khai.

**20. Nguyên tắc quan trọng nhất khi bảo trì test tương tác là gì?**  
**Kiểm tra kết quả và side effect cần thiết; chỉ khóa thứ tự khi quan hệ trước/sau thực sự thuộc hợp đồng.** Nhờ vậy test vẫn phát hiện regression nhưng cho phép refactor hợp lệ.

**Kết luận:** Mockito verification mặc định đủ để kiểm tra các tương tác độc lập mà không áp đặt thứ tự. `InOrder` là công cụ hữu ích khi có protocol thật như reserve trước charge hoặc persist trước publish, nhưng nên áp dụng **có chọn lọc** cho những mốc quan trọng. Đừng khóa audit, metric, logging hoặc truy vấn độc lập chỉ vì implementation hiện tại gọi theo một trình tự. Kết hợp assertion outcome, kiểm tra argument/cardinality và ordering vừa đủ giúp test **bảo vệ hợp đồng, giảm false failure và cho phép refactor an toàn**.
