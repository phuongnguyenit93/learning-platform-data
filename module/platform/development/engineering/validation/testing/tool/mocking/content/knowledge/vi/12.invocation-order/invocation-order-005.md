# Kiểm tra không còn tương tác tiếp theo trong phạm vi thứ tự

> **Chương:** Thứ tự lời gọi. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này hướng dẫn dùng `InOrder.verifyNoMoreInteractions()` của Mockito để xác nhận rằng **sau chuỗi tương tác đã kiểm chứng theo thứ tự, không còn lời gọi nào tiếp theo** trên các mock thuộc phạm vi `InOrder`. Nội dung làm rõ khác biệt với `Mockito.verifyNoMoreInteractions(...)` toàn cục, cách chọn mock cần theo dõi và cách tránh khóa test vào chi tiết triển khai không thuộc contract.

## 1. Vì sao cần kiểm tra phần tiếp theo của một chuỗi tương tác?

Một số nghiệp vụ có thứ tự thực thi mang ý nghĩa rõ ràng. Ví dụ, khi xử lý thanh toán:

1. Kiểm tra giao dịch có được chấp thuận không.
2. Gọi cổng thanh toán để thu tiền.
3. Phát biên nhận cho hệ thống thông báo.

Nếu phát biên nhận **trước khi** cổng thanh toán thành công, hệ thống có thể thông báo sai. Nếu sau khi đã phát biên nhận mà service tiếp tục gọi lại cổng thanh toán hoặc phát thêm một biên nhận khác, downstream có thể xử lý trùng.

Trong unit test, `InOrder` cho phép xác minh một chuỗi lời gọi theo thứ tự. Phương thức `inOrder.verifyNoMoreInteractions()` bổ sung một điều kiện ở cuối chuỗi: **không có tương tác nào tiếp theo trong phạm vi thứ tự đang theo dõi**.

Hãy phân biệt hai câu hỏi:

- **Thứ tự đã đúng chưa?** Dùng `inOrder.verify(mock).method(...)` cho các bước có thứ tự bắt buộc.
- **Sau bước cuối cùng đã xác minh có còn tương tác nào nữa không?** Dùng `inOrder.verifyNoMoreInteractions()` nếu contract cấm tương tác tiếp theo.

Phương thức này không thay thế các lệnh `inOrder.verify(...)`. Nếu chỉ gọi `inOrder.verifyNoMoreInteractions()` mà chưa kiểm tra các bước bắt buộc, test chưa chứng minh được chuỗi nghiệp vụ mong muốn.

## 2. Cú pháp cơ bản

Tạo một đối tượng `InOrder` từ những mock cần theo dõi:

```java
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(firstMock, secondMock);

order.verify(firstMock).start();
order.verify(secondMock).continueWork();

// Không còn tương tác tiếp theo sau lời gọi cuối cùng đã xác minh.
order.verifyNoMoreInteractions();
```

Cách đọc:

- `inOrder(firstMock, secondMock)` tạo bộ xác minh thứ tự cho đúng hai mock này.
- `order.verify(firstMock).start()` yêu cầu lời gọi `start()` xuất hiện ở vị trí phù hợp trong lịch sử tương tác.
- `order.verify(secondMock).continueWork()` yêu cầu lời gọi tiếp theo cần xác minh xảy ra sau `start()`.
- `order.verifyNoMoreInteractions()` xác nhận không có lời gọi tiếp theo chưa được chấp nhận sau điểm cuối của chuỗi đã xác minh trong phạm vi `InOrder`.

**Phạm vi rất quan trọng:** `InOrder` chỉ theo dõi các mock được truyền vào `inOrder(...)`. Nếu có mock khác không nằm trong danh sách, lời gọi tới mock đó không thuộc kiểm tra này.

## 3. Khác biệt quan trọng với Mockito.verifyNoMoreInteractions(...)

Hai API có tên gần giống nhau nhưng **phạm vi kiểm tra khác nhau**.

| API | Cách kiểm tra | Phù hợp khi |
| --- | --- | --- |
| `order.verifyNoMoreInteractions()` | Kiểm tra không còn tương tác tiếp theo trong ngữ cảnh thứ tự sau lời gọi cuối cùng đã xác minh | Cần xác nhận một chuỗi có thứ tự đã kết thúc và không phát sinh thêm tương tác phía sau. |
| `Mockito.verifyNoMoreInteractions(mock...)` | Kiểm tra không còn invocation chưa được xác minh trên toàn bộ lịch sử của các mock được truyền vào | Cần kiểm tra tất cả tương tác trên các mock đã được xác minh, kể cả lời gọi xuất hiện trước chuỗi đang quan tâm. |
| `Mockito.verifyNoInteractions(mock...)` | Kiểm tra mock chưa từng nhận bất kỳ tương tác nào | Contract yêu cầu tuyệt đối không gọi collaborator. |
| `verify(mock, never()).method(...)` | Kiểm tra một phương thức cụ thể không được gọi | Chỉ một lời gọi cụ thể bị cấm; các phương thức khác vẫn có thể hợp lệ. |

Ví dụ sau minh họa đúng điểm khác biệt được thiết kế cho `InOrder.verifyNoMoreInteractions()`:

```java
interface Trace {
    void foo();
    void bar();
    void baz();
}

Trace trace = mock(Trace.class);

// Lịch sử thực tế:
trace.foo(); // Lần thứ nhất
trace.bar(); // Lần thứ hai
trace.baz(); // Lần thứ ba

InOrder order = inOrder(trace);
order.verify(trace).bar();
order.verify(trace).baz();

// PASS: không có tương tác nào sau baz().
order.verifyNoMoreInteractions();
```

Ở ví dụ này, `foo()` xảy ra **trước** chuỗi bắt đầu xác minh. `InOrder` cho phép bỏ qua tương tác không nằm trong chuỗi cần bảo vệ; sau khi đã xác minh `bar()` rồi `baz()`, không có lời gọi tiếp theo nên `order.verifyNoMoreInteractions()` pass.

Nếu thay bằng kiểm tra toàn cục:

```java
// FAIL trong lịch sử trên: foo() vẫn là tương tác chưa verify.
org.mockito.Mockito.verifyNoMoreInteractions(trace);
```

Kiểm tra toàn cục phát hiện `foo()` chưa được xác minh, dù nó xảy ra trước `bar()` và `baz()`. Đây là khác biệt cốt lõi: **InOrder kiểm tra phần tiếp theo theo thứ tự; API toàn cục kiểm tra toàn bộ lịch sử chưa được xác minh.**

### Timeline minh họa

```text
Lịch sử lời gọi thực tế:
foo() --------> bar() --------> baz()
  |               |               |
  |               +-- verify -----+
  |                               |
  +-- có thể bỏ qua               +-- điểm cuối đã xác minh

order.verifyNoMoreInteractions()
  -> PASS nếu không có lời gọi tiếp theo sau baz()

Mockito.verifyNoMoreInteractions(trace)
  -> FAIL nếu foo() chưa được verify
```

Không nên hiểu `order.verifyNoMoreInteractions()` là “mọi lời gọi từ đầu lịch sử đều đã được xác minh”. Nó chỉ khép lại phần tiếp theo của chuỗi theo ngữ cảnh `InOrder`.

## 4. Ví dụ nghiệp vụ: kiểm tra trình tự xử lý thanh toán

Ta xây dựng `PaymentService` có ba collaborator:

- `RiskPolicy` quyết định giao dịch có được chấp thuận.
- `PaymentGateway` thực hiện thu tiền.
- `ReceiptPublisher` phát biên nhận sau khi thu tiền thành công.

Đặt mã Java 17 trong `src/main/java/training/invocationorder/PaymentService.java`. Các record và interface package-private được đặt cùng file để ví dụ ngắn gọn; trong dự án thực tế có thể tách chúng thành file riêng.

```java
package training.invocationorder;

import java.util.Objects;

record PaymentRequest(String paymentId, long amountInCents) {
    PaymentRequest {
        if (paymentId == null || paymentId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid payment request");
        }
    }
}

record PaymentReceipt(String paymentId, String transactionId) {}

interface RiskPolicy {
    boolean approve(PaymentRequest request);
}

interface PaymentGateway {
    String charge(PaymentRequest request);
}

interface ReceiptPublisher {
    void publish(PaymentReceipt receipt);
}

public final class PaymentService {
    private final RiskPolicy riskPolicy;
    private final PaymentGateway gateway;
    private final ReceiptPublisher publisher;

    public PaymentService(
            RiskPolicy riskPolicy,
            PaymentGateway gateway,
            ReceiptPublisher publisher
    ) {
        this.riskPolicy = Objects.requireNonNull(riskPolicy);
        this.gateway = Objects.requireNonNull(gateway);
        this.publisher = Objects.requireNonNull(publisher);
    }

    public PaymentReceipt pay(PaymentRequest request) {
        Objects.requireNonNull(request, "request");

        if (!riskPolicy.approve(request)) {
            throw new IllegalStateException("Payment was rejected");
        }

        String transactionId = gateway.charge(request);
        PaymentReceipt receipt =
                new PaymentReceipt(request.paymentId(), transactionId);
        publisher.publish(receipt);
        return receipt;
    }
}
```

Contract của service trong ví dụ:

- Phải kiểm tra rủi ro trước khi gọi gateway.
- Chỉ phát biên nhận sau khi gateway trả về mã giao dịch.
- Khi thành công, phát đúng biên nhận được tạo từ request và mã giao dịch.
- Không có lời gọi tiếp theo tới các collaborator đã theo dõi sau khi phát biên nhận.

**SUT** là `PaymentService` thật. Ba interface là dependency được mock trong unit test. Test không gọi HTTP, không thực hiện thanh toán thật và không phát sự kiện ra hệ thống bên ngoài.

## 5. Unit test JUnit Jupiter với InOrder.verifyNoMoreInteractions()

Đặt file `src/test/java/training/invocationorder/PaymentServiceTest.java`:

```java
package training.invocationorder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class PaymentServiceTest {

    @Test
    void thanhToanThanhCongTheoDungThuTuVaKetThucSauKhiPhatBienNhan() {
        // Given
        RiskPolicy riskPolicy = mock(RiskPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        PaymentRequest request = new PaymentRequest("PAY-7", 250_000);
        when(riskPolicy.approve(request)).thenReturn(true);
        when(gateway.charge(request)).thenReturn("TX-700");

        PaymentService sut =
                new PaymentService(riskPolicy, gateway, publisher);

        // When
        PaymentReceipt actual = sut.pay(request);

        // Then: kết quả nghiệp vụ phải đúng.
        PaymentReceipt expected = new PaymentReceipt("PAY-7", "TX-700");
        assertEquals(expected, actual);

        // Kiểm tra thứ tự giữa các collaborator.
        InOrder order = inOrder(riskPolicy, gateway, publisher);
        order.verify(riskPolicy).approve(request);
        order.verify(gateway).charge(request);
        order.verify(publisher).publish(expected);

        // Không còn tương tác tiếp theo trong phạm vi thứ tự.
        order.verifyNoMoreInteractions();
    }

    @Test
    void riskTuChoiThiKhongGoiGatewayHoacPublisher() {
        RiskPolicy riskPolicy = mock(RiskPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        PaymentRequest request = new PaymentRequest("PAY-8", 100_000);
        when(riskPolicy.approve(request)).thenReturn(false);
        PaymentService sut =
                new PaymentService(riskPolicy, gateway, publisher);

        assertThrows(IllegalStateException.class, () -> sut.pay(request));

        InOrder order = inOrder(riskPolicy, gateway, publisher);
        order.verify(riskPolicy).approve(request);

        // Hai dependency này không được gọi trong nhánh bị từ chối.
        verifyNoInteractions(gateway, publisher);

        // Không có lời gọi nào sau bước kiểm tra rủi ro trong chuỗi này.
        order.verifyNoMoreInteractions();
    }
}
```

Test thành công kiểm tra hai loại hành vi:

1. `assertEquals(expected, actual)` xác nhận kết quả trả về của service thật.
2. `order.verify(...)` xác nhận thứ tự risk check → charge → publish. Sau đó `order.verifyNoMoreInteractions()` xác nhận không còn lời gọi tiếp theo trong phạm vi ba mock.

Test bị từ chối dùng `verifyNoInteractions(gateway, publisher)` vì yêu cầu là **hai collaborator chưa được gọi lần nào**. `order.verifyNoMoreInteractions()` khép lại chuỗi đã xác minh của `riskPolicy` và phạm vi `InOrder`. Đây là hai khẳng định khác nhau.

### Vì sao test không dùng global verifyNoMoreInteractions?

Trong test thành công, nếu mục tiêu chỉ là bảo vệ chuỗi xử lý bắt buộc và không có tương tác sau `publish`, kiểm tra theo thứ tự đã diễn đạt chính xác yêu cầu. Global `Mockito.verifyNoMoreInteractions(riskPolicy, gateway, publisher)` còn yêu cầu mọi tương tác trước đó trên cả ba mock phải được đánh dấu verified; điều này mạnh hơn phạm vi “không còn tương tác tiếp theo”.

Chọn API theo contract sẽ giúp test nói đúng điều cần bảo vệ.

## 6. Điều gì xảy ra nếu có lời gọi sau bước cuối cùng?

Giả sử sau khi phát biên nhận, service còn gọi một phương thức khác trên một mock nằm trong `InOrder`. Khi đó `order.verifyNoMoreInteractions()` phải fail.

Ví dụ độc lập với interface:

```java
interface WorkflowTrace {
    void validate();
    void commit();
    void publish();
    void cleanup();
}

WorkflowTrace trace = mock(WorkflowTrace.class);

// Lịch sử thực tế:
trace.validate();
trace.commit();
trace.publish();
trace.cleanup();

InOrder order = inOrder(trace);
order.verify(trace).validate();
order.verify(trace).commit();
order.verify(trace).publish();

// FAIL: cleanup() xảy ra sau lời gọi cuối cùng đã xác minh.
order.verifyNoMoreInteractions();
```

Mockito sẽ báo lỗi verification và chỉ ra invocation không mong muốn theo ngữ cảnh thực tế. Đọc thông tin invocation để biết phương thức nào đã xuất hiện sau điểm cuối.

Nếu `cleanup()` là bước hợp lệ và thuộc contract, hãy xác minh nó trước khi đóng chuỗi:

```java
order.verify(trace).validate();
order.verify(trace).commit();
order.verify(trace).publish();
order.verify(trace).cleanup();
order.verifyNoMoreInteractions();
```

Nếu `cleanup()` không thuộc yêu cầu đang kiểm thử và mock đó không cần nằm trong phạm vi thứ tự, có thể loại mock khỏi `inOrder(...)`. Tuy nhiên, chỉ thu hẹp phạm vi khi phù hợp contract; đừng bỏ mock ra khỏi danh sách chỉ để làm test xanh trước một tương tác sai.

## 7. Các lời gọi có thể được bỏ qua trước hoặc giữa chuỗi

Một điểm hữu ích của `InOrder` là **không bắt buộc phải xác minh từng invocation theo đúng thứ tự từ đầu lịch sử**. Bạn có thể chỉ xác minh các tương tác quan trọng và giữ thứ tự tương đối giữa chúng.

Ví dụ, lịch sử:

```text
A: prepare()
B: readMetrics()
C: charge()
D: publish()
```

Nếu yêu cầu chỉ bảo vệ “charge xảy ra trước publish và sau publish không còn tương tác”, test có thể bỏ qua `prepare()` và `readMetrics()` khi chúng không phải contract cần kiểm tra:

```java
InOrder order = inOrder(gateway, publisher);
order.verify(gateway).charge(request);
order.verify(publisher).publish(expected);
order.verifyNoMoreInteractions();
```

Ở đây chỉ `gateway` và `publisher` thuộc phạm vi `InOrder`. Lời gọi `prepare()` hoặc `readMetrics()` trên mock khác không bị kiểm tra bởi đối tượng `order` này.

Có thể bỏ qua những invocation không liên quan trước hoặc giữa các lần verify theo cơ chế xác minh thứ tự linh hoạt. Nhưng **sau lời gọi cuối cùng đã xác minh**, một invocation tiếp theo trên các mock thuộc phạm vi sẽ khiến `verifyNoMoreInteractions()` thất bại.

Không diễn giải sự linh hoạt này thành “có thể bỏ qua mọi lời gọi”. Nếu một lời gọi bị bỏ qua thực chất vi phạm nghiệp vụ, hãy đưa nó vào contract và kiểm tra bằng `verify` phù hợp.

## 8. Chọn đúng mock trong inOrder(...)

`InOrder` chỉ có thể kiểm tra các mock đã truyền khi khởi tạo. Ví dụ:

```java
InOrder order = inOrder(riskPolicy, gateway, publisher);
```

Trong phạm vi này:

- Lời gọi tới `riskPolicy`, `gateway` và `publisher` có thể được xác minh theo thứ tự.
- Lời gọi tới `metrics` hoặc `logger` không thuộc danh sách sẽ không được `order.verifyNoMoreInteractions()` kiểm tra.
- Nếu `metrics` cũng có contract thứ tự quan trọng, thêm nó vào danh sách và xác minh tương tác tương ứng.
- Nếu chỉ muốn kiểm tra một chuỗi nhỏ, không đưa mọi mock trong test vào `inOrder` theo thói quen.

Ví dụ với hai nhóm độc lập:

```java
InOrder paymentOrder = inOrder(riskPolicy, gateway, publisher);
paymentOrder.verify(riskPolicy).approve(request);
paymentOrder.verify(gateway).charge(request);
paymentOrder.verify(publisher).publish(expected);
paymentOrder.verifyNoMoreInteractions();

// metrics không nằm trong paymentOrder nên không bị kiểm tra ở đây.
```

Nếu muốn xác minh `metrics` riêng, hãy viết kỳ vọng riêng theo contract của nó. Đừng cho rằng `InOrder` là một bộ theo dõi toàn bộ ứng dụng.

## 9. So sánh với never(), times(), only() và verifyNoInteractions()

| API | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| `inOrder.verifyNoMoreInteractions()` | Sau chuỗi đã xác minh có còn tương tác tiếp theo không? | `order.verifyNoMoreInteractions()` |
| `verifyNoMoreInteractions(mock)` | Trên toàn bộ lịch sử, còn invocation chưa verify nào không? | `verifyNoMoreInteractions(gateway)` |
| `verifyNoInteractions(mock)` | Mock có nhận bất kỳ lời gọi nào chưa? | `verifyNoInteractions(publisher)` |
| `verify(mock, never()).method(...)` | Một phương thức cụ thể có bị gọi không? | `verify(publisher, never()).publish(any())` |
| `verify(mock, times(n)).method(...)` | Phương thức được gọi chính xác bao nhiêu lần? | `verify(gateway, times(1)).charge(request)` |
| `verify(mock, only()).method(...)` | Phương thức này có phải tương tác duy nhất trên mock không? | `verify(publisher, only()).publish(expected)` |

Nếu contract chỉ cấm gọi một phương thức cụ thể, `never()` thường rõ hơn việc kiểm tra toàn bộ phần tương tác còn lại. Nếu yêu cầu là không gọi collaborator từ đầu đến cuối, `verifyNoInteractions` trực tiếp hơn. Nếu yêu cầu là kết thúc chuỗi tuần tự mà không có bước tiếp theo, `InOrder.verifyNoMoreInteractions()` phù hợp.

**Không dùng các API này thay thế lẫn nhau chỉ vì chúng đều có chữ “no more” hoặc “never”.** Mỗi API trả lời một câu hỏi khác nhau.

## 10. Strict stubbing, stubbed invocation và ignoreStubs

Một lời gọi mock đã được stub mà thực sự xảy ra vẫn được xem là interaction trong các chế độ verification thông thường. Ví dụ:

```java
when(gateway.charge(request)).thenReturn("TX-700");
PaymentReceipt receipt = sut.pay(request);
```

Lời gọi `gateway.charge(request)` vừa dùng stub để nhận kết quả, vừa tạo invocation trong lịch sử mock. Nếu test cần xác minh nó trong chuỗi, hãy dùng `order.verify(gateway).charge(request)` như ví dụ mục 5.

Với `Strictness.STRICT_STUBS`, các invocation khớp stubbing được tự động đánh dấu verified cho mục đích verification, nên chúng thường không làm `verifyNoMoreInteractions` thất bại. Nếu dùng strict stubs, cần hiểu hành vi này khi đọc kết quả; không kết luận rằng mock không được gọi chỉ vì bước “no more” pass.

Mockito còn có `ignoreStubs(mock...)` để đánh dấu những lời gọi khớp stub là đã được xác minh/loại khỏi phần kiểm tra tương tác còn lại. Nó cũng có thể dùng với `InOrder`:

```java
import static org.mockito.Mockito.ignoreStubs;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

interface GatewayTrace {
    String region();
    void charge();
}

interface PublisherTrace {
    void publish();
}

GatewayTrace gateway = mock(GatewayTrace.class);
PublisherTrace publisher = mock(PublisherTrace.class);
when(gateway.region()).thenReturn("VN");

gateway.region(); // Lời gọi đã stub, chủ đích không verify riêng.
gateway.charge();
publisher.publish();

InOrder order = inOrder(ignoreStubs(gateway, publisher));
order.verify(gateway).charge();
order.verify(publisher).publish();
order.verifyNoMoreInteractions();
```

Trong ví dụ này, `region()` đã được stub và được `ignoreStubs` đánh dấu là không cần xác minh riêng. Vì vậy chuỗi chỉ xác minh `charge()` rồi `publish()`. Nếu chính lời gọi `region()` là một hành vi cần bảo vệ, không đưa mock đó qua `ignoreStubs`; hãy xác minh lời gọi theo đúng thứ tự.

**Thận trọng:** `ignoreStubs` thay đổi trạng thái verification của các mock được truyền vào. Nó có thể khiến test bỏ qua một invocation mà bạn thực sự muốn bảo vệ. Trong các test mới, thường rõ ràng hơn khi xác minh trực tiếp những lời gọi nghiệp vụ cần thiết và dùng strict stubbing phù hợp, thay vì thêm `ignoreStubs` để làm mất lỗi.

Nếu đang sử dụng `MockitoExtension`, strictness có thể được thiết lập bởi extension hoặc annotation `@MockitoSettings`. Khi kết quả verification khác dự đoán, kiểm tra cấu hình strictness của phiên bản Mockito dự án đang dùng.

## 11. Không biến thứ tự thành chi tiết implementation

Kiểm tra thứ tự chỉ có giá trị khi **thứ tự là một phần của yêu cầu**.

Ví dụ thứ tự có ý nghĩa:

- Kiểm tra quyền trước khi ghi dữ liệu.
- Thu tiền thành công trước khi phát biên nhận.
- Commit giao dịch trước khi gửi thông báo “đã hoàn tất”.
- Xác thực chữ ký trước khi xử lý payload không đáng tin cậy.

Ví dụ thứ tự thường không cần khóa:

- Ghi log và tăng metric, khi hai thao tác độc lập và không ảnh hưởng kết quả.
- Đọc hai cấu hình không có quan hệ phụ thuộc.
- Gọi getter hoặc hàm chuyển đổi thuần trước/sau một phép tính, khi output không thay đổi.
- Các lời gọi nội bộ được sắp xếp lại trong một lần tối ưu mà contract vẫn giữ nguyên.

Nếu test xác minh mọi invocation theo một chuỗi cứng, một refactor hợp lệ có thể làm test fail dù kết quả và tác dụng phụ quan trọng không đổi. Chỉ đưa những bước có ý nghĩa vào `InOrder`. `verifyNoMoreInteractions()` ở cuối chuỗi nên phản ánh một ràng buộc thật, chẳng hạn không được gọi thêm cổng thanh toán hoặc phát thêm thông báo sau khi hoàn tất.

### Cẩn trọng với xử lý bất đồng bộ

Nếu SUT khởi chạy tác vụ ở thread khác, gửi message vào queue hoặc dùng callback bất đồng bộ, thứ tự ghi nhận invocation có thể phụ thuộc vào thời điểm các tác vụ thực sự chạy. Không nên dùng `InOrder` để khẳng định một thứ tự vốn không được contract đảm bảo.

Trong trường hợp thứ tự bất đồng bộ có ý nghĩa, hãy đồng bộ test bằng cơ chế phù hợp (ví dụ future, latch hoặc công cụ chờ điều kiện), rồi mới xác minh thứ tự quan sát được. Không dùng `Thread.sleep(...)` tùy tiện để làm test “đủ chậm”; cách đó thường gây test chập chờn.

## 12. Đọc lỗi khi verifyNoMoreInteractions trong InOrder thất bại

Khi `order.verifyNoMoreInteractions()` fail, hãy xử lý theo thứ tự:

1. **Đọc invocation được Mockito chỉ ra:** phương thức nào, mock nào và vị trí gọi nào xuất hiện sau điểm cuối đã xác minh?
2. **Đối chiếu contract:** tương tác đó có bị cấm, hay chỉ là một bước nội bộ hợp lệ chưa cần đưa vào chuỗi?
3. **Kiểm tra phạm vi `inOrder(...)`:** mock đó có thực sự thuộc danh sách đang được theo dõi không?
4. **Kiểm tra chuỗi verify:** các bước bắt buộc đã được xác minh đúng thứ tự chưa? Có vô tình bỏ qua một bước cuối cùng quan trọng không?
5. **Chọn cách sửa đúng:** sửa production nếu có lời gọi sai; thêm verify nếu bước đó thuộc contract; hoặc thu hẹp chuỗi nếu test đang khóa một chi tiết không quan trọng.

Một số dấu hiệu:

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `VerificationInOrderFailure` tại `order.verifyNoMoreInteractions()` | Có lời gọi tiếp theo trên mock trong phạm vi sau invocation cuối cùng đã verify | Kiểm tra lời gọi đó có vi phạm contract hay cần thêm bước xác minh. |
| Global `verifyNoMoreInteractions(mock)` fail nhưng InOrder variant pass | Có tương tác chưa verify trước điểm cuối của chuỗi đã xác minh | Đây có thể là khác biệt đúng về phạm vi; xác định có cần kiểm tra toàn bộ lịch sử hay không. |
| `order.verify(mock).method()` không tìm thấy invocation | Mock không được gọi, đối số sai hoặc lời gọi xuất hiện không đúng thứ tự | Xem lại dữ liệu stub, đối số và luồng thực thi của SUT. |
| Test fail ngẫu nhiên trong luồng async | Lịch sử invocation thay đổi theo lịch chạy thread | Đồng bộ điểm hoàn tất và chỉ kiểm tra thứ tự được đảm bảo. |
| Test fail sau refactor dù output đúng | Chuỗi xác minh chứa các bước không phải contract | Loại bỏ kiểm tra thứ tự thừa, giữ các mốc nghiệp vụ cần thiết. |
| Bước stub làm kết quả “no more” khác dự đoán | Strict stubbing hoặc `ignoreStubs` đánh dấu invocation đã verified | Kiểm tra strictness và trạng thái stubbing; xác minh tường minh khi tương tác là yêu cầu. |

Đừng sửa lỗi bằng cách thêm tất cả lời gọi nội bộ vào chuỗi chỉ để test xanh. Điều đó có thể biến test thành bản sao của thuật toán thay vì kiểm tra contract.

## 13. Bài thực hành tự kiểm tra

### Bài A — Dự đoán sự khác biệt giữa hai API

Một mock nhận ba lời gọi theo thứ tự:

```java
trace.foo();
trace.bar();
trace.baz();
```

Sau đó test thực hiện:

```java
InOrder order = inOrder(trace);
order.verify(trace).bar();
order.verify(trace).baz();
order.verifyNoMoreInteractions();
```

Hãy giải thích vì sao kiểm tra theo thứ tự pass dù `foo()` chưa được verify. Sau đó thay bằng `Mockito.verifyNoMoreInteractions(trace)` và giải thích vì sao kiểm tra toàn cục fail.

### Bài B — Phát hiện tương tác sau điểm cuối

Thêm `trace.cleanup()` sau `trace.baz()`. Giữ nguyên chuỗi verify và dự đoán kết quả của `order.verifyNoMoreInteractions()`. Viết một phiên bản khác xác minh `cleanup()` trước khi kết thúc chuỗi.

### Bài C — Kiểm tra quy trình thanh toán

Dùng `PaymentService` ở mục 4. Viết test xác minh:

1. `RiskPolicy.approve` xảy ra trước `PaymentGateway.charge`.
2. `PaymentGateway.charge` xảy ra trước `ReceiptPublisher.publish`.
3. Sau `publish` không có tương tác tiếp theo trong phạm vi ba mock.

Giữ assertion về `PaymentReceipt` để test xác minh cả kết quả lẫn thứ tự.

### Bài D — Chọn đúng phạm vi mock

Có bốn mock `riskPolicy`, `gateway`, `publisher` và `metrics`. Contract chỉ yêu cầu kiểm tra risk → charge → publish; metric không có thứ tự bắt buộc. Hãy tạo `InOrder` với đúng ba mock nghiệp vụ và giải thích vì sao việc thêm `metrics` vào danh sách có thể làm test quá chặt.

### Bài E — Phân biệt ba yêu cầu “không có lời gọi”

Với cùng một mock `publisher`, viết test phù hợp cho từng yêu cầu:

- “Không được gọi publisher trong bất kỳ trường hợp nào của nhánh bị từ chối” → `verifyNoInteractions(publisher)`.
- “Không được gọi phương thức publishSuccess” → `verify(publisher, never()).publishSuccess(...)`.
- “Sau khi phát sự kiện hoàn tất, không được có tương tác tiếp theo trong chuỗi” → `InOrder.verifyNoMoreInteractions()` sau khi xác minh sự kiện.

Giải thích vì sao ba câu không thể dùng chung một API.

### Checklist trước khi dùng InOrder.verifyNoMoreInteractions

- [ ] Tôi đã xác định những tương tác nào có thứ tự bắt buộc theo contract.
- [ ] Đối tượng `InOrder` chỉ nhận các mock thực sự thuộc phạm vi cần theo dõi.
- [ ] Tôi đã gọi `inOrder.verify(...)` cho các bước bắt buộc trước khi kiểm tra phần tiếp theo.
- [ ] Tôi hiểu lời gọi trước hoặc giữa chuỗi có thể được bỏ qua nếu không thuộc yêu cầu.
- [ ] Tôi hiểu lời gọi sau invocation cuối cùng đã xác minh sẽ khiến kiểm tra phần tiếp theo thất bại.
- [ ] Tôi phân biệt được `inOrder.verifyNoMoreInteractions()` với global `Mockito.verifyNoMoreInteractions(...)`.
- [ ] Tôi dùng `verifyNoInteractions` khi yêu cầu là mock chưa từng được gọi.
- [ ] Tôi hiểu ảnh hưởng của `STRICT_STUBS` và `ignoreStubs` đến invocation được xem là verified.
- [ ] Tôi không khóa thứ tự của metric, log hoặc lời gọi nội bộ không có ý nghĩa nghiệp vụ.
- [ ] Với luồng bất đồng bộ, tôi chỉ xác minh thứ tự đã được đồng bộ và contract đảm bảo.

**Ghi nhớ:** `InOrder.verifyNoMoreInteractions()` xác nhận **không còn tương tác tiếp theo sau chuỗi đã xác minh theo thứ tự** trong phạm vi các mock đã chọn. Nó cho phép bỏ qua những tương tác trước đó không thuộc chuỗi, trong khi `Mockito.verifyNoMoreInteractions(...)` kiểm tra các invocation chưa xác minh trên toàn bộ lịch sử của mock. Hãy xác minh những mốc nghiệp vụ thật sự quan trọng rồi mới đóng chuỗi; như vậy test vừa bảo vệ được thứ tự cần thiết, vừa không gãy vì refactor hợp lệ.

**Tài liệu tham khảo:** [Mockito 5.24.0 – InOrder Javadoc](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html).

