# Lời gọi phương thức thật khi dùng when trên spy

Trong chương **Spy và mock một phần** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta học cách dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Một chi tiết dễ gây lỗi là: **`when(spy.method()).thenReturn(value)` có thể gọi phương thức thật ngay khi đang cấu hình stub**, trước cả bước Act của bài kiểm thử.

Hành vi đó khác với trực giác của người mới học Mockito. Nhiều người cho rằng mọi câu lệnh `when(...)` chỉ “đăng ký một phản hồi”, không thực thi logic. Trên **mock thông thường**, lời gọi phương thức trong `when(...)` không chạy triển khai thật. Nhưng **spy** mặc định gọi phương thức thật nếu phương thức đó chưa được stub; vì Java phải đánh giá biểu thức `spy.method()` trước khi truyền kết quả cho `when(...)`, logic thật có thể đã chạy ngay trong **Arrange**.

Bài này tập trung vào nguyên nhân, hậu quả và giải pháp: khi nào dùng `doReturn(...).when(spy)`, khi nào giữ đối tượng thật, khi nào chuyển sang mock, và làm sao kiểm thử tương tác mà không trói test vào chi tiết triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Mockito spy**, mock thông thường và **test spy** theo vai trò của test double.
2. Giải thích vì sao `when(spy.method()).thenReturn(...)` có thể chạy phương thức thật trong lúc stubbing.
3. Dùng `doReturn(...).when(spy)...`, `doThrow`, `doAnswer` hoặc `doNothing` để tránh gọi phương thức thật trong bước cấu hình khi cần.
4. Nhận biết các rủi ro như ngoại lệ, thao tác I/O, thay đổi trạng thái, argument matcher trả giá trị đại diện và việc spy không tự đồng bộ mọi thay đổi với đối tượng gốc.
5. Viết test JUnit 5/Mockito với SUT thật, chỉ dùng spy khi có mục đích rõ ràng và không `verify` mọi lời gọi nội bộ.

## 1. Spy khác mock ở hành vi mặc định

Trong unit test, **SUT (System Under Test)** là đối tượng hoặc hành vi thật chúng ta muốn kiểm tra. **Collaborator** là những đối tượng SUT gọi tới, chẳng hạn bộ tính phí, repository hoặc payment gateway. Mockito cung cấp nhiều cách thay thế hoặc quan sát collaborator.

| Đối tượng | Cách tạo ví dụ | Với phương thức chưa stub | Mục tiêu sử dụng |
| --- | --- | --- | --- |
| Đối tượng thật | `new SurchargePolicy()` | Chạy logic thật | Kiểm tra logic thuần, nhanh, xác định. |
| Mock thông thường | `mock(SurchargePolicy.class)` | Mặc định trả giá trị Mockito quy định, không chạy logic thật | Cô lập hoàn toàn collaborator; chủ động stubbing và `verify`. |
| Mockito spy | `spy(new SurchargePolicy())` | **Mặc định gọi phương thức thật** | Giữ phần lớn hành vi thật nhưng stub/quan sát có chọn lọc. |
| Test spy (vai trò) | Có thể là lớp tự viết hoặc mock được `verify` | Tùy cách triển khai | Ghi nhận tương tác để kiểm tra sau khi SUT chạy. |

**Phân biệt hai nghĩa của “spy”:**

- **`Mockito.spy(realObject)`** là API có ngữ nghĩa cụ thể: spy dựa trên một đối tượng thật, những phương thức chưa stub thường gọi triển khai thật.
- **Test spy** theo phân loại test double là **vai trò ghi nhận tương tác**. Một `@Mock` được kiểm tra bằng `verify` hoặc `ArgumentCaptor` cũng có thể làm vai trò này; không nhất thiết phải dùng `Mockito.spy`.

**Partial mocking** là chiến lược giữ một phần hành vi thật và thay một phần hành vi bằng stub. Spy là một cách thường gặp để làm điều đó. Tuy nhiên, việc “có thể spy” không có nghĩa “nên spy”: với logic thuần, hãy cân nhắc dùng đối tượng thật; với cổng I/O, mock interface thường dễ kiểm soát hơn.

## 2. Vì sao `when(spy.method())` có thể chạy logic thật?

Xét câu lệnh:

```java
when(policySpy.totalVnd(100_000L))
        .thenReturn(120_000L);
```

Theo cách Java đánh giá biểu thức, chuyện xảy ra theo thứ tự:

1. Java phải đánh giá đối số `policySpy.totalVnd(100_000L)` để truyền cho `Mockito.when(...)`.
2. Nếu đây là một **spy mới** và `totalVnd` chưa được stub, Mockito chuyển lời gọi tới **phương thức thật**.
3. Phương thức thật có thể tính toán, thay đổi trạng thái, gọi mạng, ghi file hoặc ném ngoại lệ.
4. **Chỉ khi bước trước hoàn thành bình thường**, Mockito mới đi tới `thenReturn(...)` để gắn phản hồi giả lập cho những lần gọi khớp sau này.

```mermaid
flowchart TD
    A["Arrange: when(spy.method()).thenReturn(x)"] --> B["Java đánh giá spy.method()"]
    B --> C{"Phương thức đã được stub?"}
    C -->|Chưa| D["Spy gọi phương thức THẬT"]
    C -->|Rồi| E["Áp dụng stubbing trước đó"]
    D --> F{"Phương thức có ném lỗi?"}
    F -->|Có| X["Arrange thất bại; thenReturn chưa hoàn tất"]
    F -->|Không| G["Mockito hoàn tất thenReturn(x)"]
    E --> G
    H["Arrange: doReturn(x).when(spy).method()"] --> I["Mockito đăng ký stub, không gọi method thật lúc cấu hình"]
```

Sơ đồ tập trung vào cơ chế thông thường của spy: khi phương thức chưa được stub, mặc định là thực thi thật. Khi đã có stub khác, lần gọi trong `when(...)` có thể kích hoạt **stub đã tồn tại** thay vì logic thật; đó vẫn là một lời gọi được đánh giá trong lúc Arrange.

### Ví dụ điển hình với danh sách rỗng

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

List<String> listSpy = spy(new ArrayList<>());

// SAI nếu bạn kỳ vọng chỉ đăng ký stub:
// get(0) thật chạy ngay; danh sách đang rỗng nên ném lỗi.
when(listSpy.get(0)).thenReturn("ready");
```

Ngoại lệ `IndexOutOfBoundsException` xuất hiện **khi cấu hình mock**, trước khi test gọi hành vi cần kiểm thử. Đây là dấu hiệu đặc trưng của việc dùng cú pháp `when(spy.method())` trên spy.

### Cách tránh gọi phương thức thật ngay trong Arrange

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

List<String> listSpy = spy(new ArrayList<>());

// Không thực thi get(0) thật khi thiết lập stub.
doReturn("ready").when(listSpy).get(0);

// Đây là phản hồi đã stub, dù danh sách thực vẫn rỗng.
String value = listSpy.get(0);
```

Lưu ý: kỹ thuật trên minh họa cơ chế Mockito, **không phải khuyến nghị dùng stub để phá vỡ bất biến của `List` trong test nghiệp vụ**. Danh sách thật rỗng nhưng `get(0)` đã bị thay thế bằng một câu trả lời giả. Hãy dùng kỹ thuật này khi thật sự cần mô phỏng một collaborator, không phải để “làm xanh” bài test bằng cách che logic sai.

## 3. Ví dụ Java 17: một policy có tác dụng phụ quan sát được

Ta tạo một bộ tính phí đơn giản. Hợp đồng của nó là cộng 5.000 VND phí xử lý vào số tiền dương. Để minh họa hiện tượng gọi thật, lớp có bộ đếm số lần **logic thật** chạy. Trong bài kiểm thử ứng dụng thực tế, bộ đếm kiểu này thường không phải API nghiệp vụ; ở đây nó chỉ là công cụ học cơ chế spy.

```java
class SurchargePolicy {
    private int actualCalculations;

    long totalVnd(long subtotalVnd) {
        actualCalculations++; // Tác dụng phụ để minh họa.
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be positive");
        }
        return Math.addExact(subtotalVnd, 5_000L);
    }

    int actualCalculations() {
        return actualCalculations;
    }
}
```

Một đối tượng `SurchargePolicy` **thật** trả `105_000L` cho `100_000L` và tăng `actualCalculations` thêm một. Spy dựa trên lớp này cho phép quan sát trực tiếp liệu logic thật có chạy khi thiết lập stub.

### Ca A — `when` thực thi logic thật trong Arrange

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

// Đây là bước Arrange, nhưng totalVnd thật đã chạy một lần.
when(policySpy.totalVnd(100_000L))
        .thenReturn(120_000L);

assertEquals(1, policySpy.actualCalculations());

// Lần gọi sau nhận phản hồi đã stub; không chạy logic thật.
assertEquals(120_000L, policySpy.totalVnd(100_000L));
assertEquals(1, policySpy.actualCalculations());
```

**Đọc kết quả:** `120_000L` là giá trị giả lập thay cho kết quả thật `105_000L`. Bộ đếm là `1` **ngay sau Arrange**, dù test chưa thực hiện Act của SUT. Điều đó có thể vô hại với bộ tính toán thuần, nhưng nguy hiểm nếu phương thức thật gửi email, ghi database hoặc trừ tiền.

### Ca B — `doReturn` không thực thi logic thật khi cấu hình

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

doReturn(120_000L).when(policySpy).totalVnd(100_000L);

// Chưa hề chạy totalVnd thật.
assertEquals(0, policySpy.actualCalculations());

// Đối số khớp stub: lấy 120.000 VND.
assertEquals(120_000L, policySpy.totalVnd(100_000L));
assertEquals(0, policySpy.actualCalculations());

// Đối số khác chưa được stub: spy gọi phương thức thật.
assertEquals(95_000L, policySpy.totalVnd(90_000L));
assertEquals(1, policySpy.actualCalculations());
```

Cả hai cách đều thiết lập phản hồi cho lời gọi `totalVnd(100_000L)`, nhưng chỉ cách `doReturn` tránh gọi phương thức thật **ngay tại thời điểm cấu hình**.

### Ca C — `when` có thể ném ngoại lệ trước khi stub được gắn

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

// totalVnd(-1L) thật chạy trong Arrange và ném lỗi.
assertThrows(IllegalArgumentException.class, () ->
        when(policySpy.totalVnd(-1L)).thenReturn(20_000L));

assertEquals(1, policySpy.actualCalculations());
```

Trong trường hợp này, `thenReturn(20_000L)` **không được hoàn tất** vì phương thức thật đã ném ngoại lệ. Nếu ý định test chỉ là thay phản hồi của collaborator, có thể dùng:

```java
doReturn(20_000L).when(policySpy).totalVnd(-1L);
```

Cú pháp này không gọi `totalVnd(-1L)` thật lúc cấu hình. Tuy nhiên, việc ép một input không hợp lệ nhận kết quả hợp lệ có thể che lỗi; chỉ nên làm khi kịch bản giả lập thật sự yêu cầu, không phải để bỏ qua validation của chính SUT.

## 4. Test JUnit 5 hoàn chỉnh: thấy rõ lúc nào phương thức thật chạy

Các ví dụ trước là trích đoạn. Lớp dưới đây gom chúng thành những ca test JUnit 5 độc lập. Giả sử dự án đã có **JUnit Jupiter**, `mockito-core` và `mockito-junit-jupiter`. Đặt `SurchargePolicy` ở cùng package với lớp test.

```java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class SurchargePolicySpyTest {
    @Test
    void whenCallsRealMethodDuringArrange() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        when(policy.totalVnd(100_000L)).thenReturn(120_000L);

        assertEquals(1, policy.actualCalculations());
        assertEquals(120_000L, policy.totalVnd(100_000L));
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void doReturnAvoidsRealMethodDuringArrange() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        doReturn(120_000L).when(policy).totalVnd(100_000L);

        assertEquals(0, policy.actualCalculations());
        assertEquals(120_000L, policy.totalVnd(100_000L));
        assertEquals(95_000L, policy.totalVnd(90_000L));
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void whenCannotStubRealMethodThatThrowsWhileArranging() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> when(policy.totalVnd(-1L))
                        .thenReturn(20_000L));

        assertEquals("Subtotal must be positive", error.getMessage());
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void doReturnCanStubGetOnAnEmptySpyList() {
        List<String> list = spy(new ArrayList<>());

        assertThrows(IndexOutOfBoundsException.class,
                () -> when(list.get(0)).thenReturn("ready"));

        doReturn("ready").when(list).get(0);
        assertEquals("ready", list.get(0));

        // Chỉ minh họa stub; cấu trúc thật của danh sách vẫn rỗng.
        assertTrue(list.isEmpty());
    }
}
```

Bốn test này được thiết kế để minh họa **cơ chế stubbing**, không dùng chúng làm chuẩn cho mọi test nghiệp vụ. `@ExtendWith(MockitoExtension.class)` được dùng để nhất quán với dự án học Mockito; ở các test chỉ dùng `spy(...)` cục bộ như trên, extension không phải lúc nào cũng bắt buộc.

## 5. Kết hợp spy với SUT thật: chỉ thay phần cần thay

Một trường hợp partial mocking có mục đích rõ là khi ta kiểm thử **`CheckoutService` thật**, nhưng tạm thay kết quả của một collaborator là `SurchargePolicy` để đi qua kịch bản khó tạo. Cổng thanh toán vẫn được mock để không tạo tác dụng phụ thật.

### Mã sản xuất bổ sung

```java
interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

record PaymentReceipt(
        String orderId, String transactionId, long totalVnd) {}

final class CheckoutService {
    private final SurchargePolicy policy;
    private final PaymentGateway payment;

    CheckoutService(SurchargePolicy policy, PaymentGateway payment) {
        this.policy = policy;
        this.payment = payment;
    }

    PaymentReceipt checkout(String orderId, long subtotalVnd) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        long totalVnd = policy.totalVnd(subtotalVnd);
        String txId = payment.charge(orderId, totalVnd);
        return new PaymentReceipt(orderId, txId, totalVnd);
    }
}
```

### Một test mô phỏng phí ngoại lệ, không gọi policy thật khi Arrange

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void chargesAmountProvidedByPolicyWithoutRealGatewayCalls() {
        // Arrange: policy spy chỉ bị override cho một đầu vào cụ thể.
        SurchargePolicy policy = spy(new SurchargePolicy());
        PaymentGateway payment = mock(PaymentGateway.class);

        doReturn(120_000L).when(policy).totalVnd(100_000L);
        when(payment.charge("ORD-1", 120_000L))
                .thenReturn("TX-101");

        CheckoutService sut = new CheckoutService(policy, payment);

        // Act: CheckoutService thật chạy.
        PaymentReceipt actual = sut.checkout("ORD-1", 100_000L);

        // Assert: đầu ra và tác dụng phụ có ý nghĩa.
        assertEquals(
                new PaymentReceipt("ORD-1", "TX-101", 120_000L),
                actual);
        verify(payment).charge("ORD-1", 120_000L);
        assertEquals(0, policy.actualCalculations());
    }
}
```

Ở đây, test bảo vệ quy tắc **`CheckoutService` chuyển đúng số tiền do policy cung cấp sang cổng thanh toán**. Nó **không kiểm tra thuật toán tính phí thật** của `SurchargePolicy` cho `100_000L` vì chính phương thức đó đã được stub. Cần có test riêng dùng `new SurchargePolicy()` thật để xác minh công thức `subtotal + 5_000L`.

Nếu SUT không cần partial mocking, lựa chọn đơn giản hơn là:

```java
SurchargePolicy realPolicy = new SurchargePolicy();
PaymentGateway payment = mock(PaymentGateway.class);
CheckoutService sut = new CheckoutService(realPolicy, payment);
```

Không nên dùng spy chỉ để “có thể verify phương thức được gọi”. Nếu giá trị trả về và khoản thu đã thể hiện hành vi, test với policy thật thường có ý nghĩa hơn và bền hơn khi refactor.

## 6. `doThrow`, `doAnswer`, `doNothing` với spy

Họ API `do...when(...)` hữu ích vì **không gọi phương thức thật ở thời điểm thiết lập stub**. Chúng có công dụng khác nhau:

| API | Mục đích | Khi gắn cho spy |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Trả giá trị giả lập. | Không chạy method thật khi cấu hình. |
| `doThrow(error).when(spy).method(args)` | Ném ngoại lệ giả lập khi được gọi sau này. | Không chạy method thật khi cấu hình. |
| `doAnswer(answer).when(spy).method(args)` | Chạy phản hồi động dựa trên `InvocationOnMock`. | Không chạy method thật lúc gắn Answer. |
| `doNothing().when(spy).voidMethod(args)` | Bỏ qua một phương thức `void`. | Hữu ích khi phương thức thật có tác dụng phụ không mong muốn. |
| `doCallRealMethod().when(mock).method(args)` | Gọi triển khai thật cho lời gọi được chọn. | Dùng thận trọng, nhất là với mock chưa được khởi tạo trạng thái. |

### Ví dụ: `doThrow` để chặn cổng thanh toán sau lỗi policy

Phần thân test sau sử dụng `SurchargePolicy`, `PaymentGateway` và `CheckoutService` ở mục 5:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verifyNoInteractions;

SurchargePolicy policy = spy(new SurchargePolicy());
PaymentGateway payment = mock(PaymentGateway.class);

doThrow(new IllegalStateException("Policy unavailable"))
        .when(policy).totalVnd(100_000L);

CheckoutService sut = new CheckoutService(policy, payment);

assertThrows(IllegalStateException.class,
        () -> sut.checkout("ORD-1", 100_000L));

// SUT không được thu tiền khi policy báo lỗi.
verifyNoInteractions(payment);
```

Đây là **trích đoạn** đặt trong một phương thức `@Test`. `doThrow` không chạy `totalVnd` thật lúc setup; khi SUT gọi `totalVnd(100_000L)`, Mockito ném lỗi đã stub. `verifyNoInteractions(payment)` là điều cần bảo vệ: không tạo yêu cầu thanh toán sau khi policy thất bại.

### Ví dụ: chặn một phương thức `void` thật

```java
class LocalAudit {
    private int writes;

    void record(String orderId) {
        writes++;
    }

    int writes() {
        return writes;
    }
}

// Trong một test:
LocalAudit auditSpy = spy(new LocalAudit());

// Vì record trả void, không thể dùng when(record(...)).
doNothing().when(auditSpy).record("ORD-1");
auditSpy.record("ORD-1");

assertEquals(0, auditSpy.writes());
```

Trong trường hợp chỉ muốn **cấm I/O của audit**, tốt hơn nên tiêm một interface `AuditGateway` rồi mock nó, thay vì spy một đối tượng audit thật có khả năng chạm database. `doNothing` ở đây được dùng để minh họa khả năng bỏ qua method thật trên spy.

## 7. Argument matcher có thể làm `when` trên spy nguy hiểm hơn

Mockito matcher như `anyLong()`, `anyString()`, `eq(...)` tạo ra **giá trị đại diện** cần cho cú pháp Java và đăng ký quy tắc so khớp trong Mockito. Chúng không cung cấp dữ liệu nghiệp vụ hợp lệ để phương thức thật xử lý ở bước Arrange.

Ví dụ:

```java
import static org.mockito.ArgumentMatchers.anyLong;

// Có rủi ro với spy:
// anyLong() tạo giá trị đại diện 0L khi biểu thức được đánh giá.
// SurchargePolicy.totalVnd(0L) thật ném IllegalArgumentException.
// when(policySpy.totalVnd(anyLong())).thenReturn(90_000L);
```

Cách không kích hoạt method thật khi cấu hình:

```java
doReturn(90_000L).when(policySpy).totalVnd(anyLong());
```

**Đây vẫn có thể là stub quá rộng**: mọi `long` đều nhận phí 90.000 VND, kể cả đầu vào cần bị từ chối. Khi chỉ muốn thay một trường hợp, nên dùng đối số cụ thể hoặc `eq(...)`:

```java
doReturn(120_000L).when(policySpy).totalVnd(100_000L);
```

Hãy nhớ quy tắc dùng matcher: nếu một invocation có nhiều đối số và bạn dùng matcher ở một vị trí, **các vị trí còn lại cũng phải dùng matcher** (ví dụ `eq("ORD-1")`). Không trộn literal với `anyLong()` trong cùng một lời gọi Mockito.

## 8. Spy và đối tượng gốc không nhất thiết chia sẻ mọi thay đổi

Mockito spy thông thường **không đơn giản là một proxy chuyển mọi lời gọi trở lại chính đối tượng đã truyền vào**; nó tạo một bản sao trạng thái của đối tượng tại thời điểm tạo spy. Vì vậy, thay đổi trên spy không nên được mặc định hiểu là đã cập nhật đối tượng gốc.

```java
SurchargePolicy original = new SurchargePolicy();
SurchargePolicy policySpy = spy(original);

policySpy.totalVnd(100_000L);

assertEquals(1, policySpy.actualCalculations());
assertEquals(0, original.actualCalculations());
```

Ví dụ này cho thấy trường đếm nằm trong spy và đối tượng gốc không đồng bộ tự động. Tuy nhiên, **không nên coi spy là một deep copy an toàn**: các trường tham chiếu tới đối tượng mutable hoặc tài nguyên bên ngoài có thể vẫn chia sẻ trạng thái/tác dụng phụ. Hãy khởi tạo spy trên một đối tượng mới, cô lập và không có kết nối ngoài khi cần sử dụng.

Bổ sung:

- `reset(spy)` xóa stubbing/tương tác mà Mockito quản lý, **không hoàn tác** những thay đổi của phương thức thật vào database, file hoặc dịch vụ ngoài.
- `clearInvocations(spy)` không khôi phục trạng thái nghiệp vụ đã thay đổi bởi lời gọi thật.
- Nếu một phương thức thật mở kết nối, gửi email hoặc ghi log, việc gọi nó trong Arrange vẫn có thể tạo tác dụng phụ dù test chưa vào Act.

## 9. Chọn mock, spy hay đối tượng thật theo mục tiêu

| Câu hỏi kiểm thử | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| Bộ tính phí thuần có cộng đúng 5.000 VND không? | `new SurchargePolicy()` thật | Kiểm tra chính thuật toán thật, không cần spy. |
| Checkout có gửi đúng tiền tới payment gateway không? | SUT thật + mock `PaymentGateway` + policy thật hoặc stub rõ ràng | Tránh I/O, bảo vệ số tiền và kết quả. |
| Cần mô phỏng một lỗi của policy trong nhánh khó tạo? | Mock policy interface hoặc spy có `doThrow` chọn lọc | Điều khiển nhánh lỗi mà không tạo tác dụng phụ trong Arrange. |
| Muốn quan sát một lời gọi `publish(event)`? | Mock publisher + `verify`/`ArgumentCaptor` | Không cần `Mockito.spy`. |
| Legacy class có logic thật cần giữ, nhưng một method khó cô lập? | Spy/partial mock tạm thời, kết hợp `doReturn` | Dùng có chủ đích; cân nhắc refactor thiết kế về lâu dài. |
| Cần lưu/đọc dữ liệu có trạng thái thực trong nhiều bước? | Fake in-memory | Hành vi đơn giản và rõ hơn các stub/spy phức tạp. |

Một spy không bảo đảm test “thực tế hơn” mock. Khi phương thức thật trong Arrange gây tác dụng phụ, spy thậm chí có thể **làm test kém cô lập hơn**. Một cấu trúc tốt thường là đưa phụ thuộc qua constructor, mock cổng bên ngoài và dùng logic thuần thật.

### Không mock hoặc spy chính SUT chỉ để vượt qua một nhánh

Nếu test muốn chứng minh `CheckoutService.checkout(...)` hoạt động, hãy để `checkout` chạy thật. Việc viết:

```java
// Phản ví dụ: không kiểm tra thuật toán checkout.
// doReturn(new PaymentReceipt(...))
//         .when(checkoutSpy).checkout("ORD-1", 100_000L);
```

chỉ thay thế hành vi cần kiểm chứng. Dùng partial mocking trên **chính SUT** thường là dấu hiệu code khó tách trách nhiệm; có thể cải thiện bằng cách tách một collaborator rõ ràng rồi tiêm phụ thuộc.

## 10. Không biến verify trên spy thành bản sao implementation

Spy vừa cho phép stub vừa ghi nhận lời gọi. Nhưng `verify(spy).internalStep(...)` không phải lúc nào cũng có ý nghĩa. Giả sử sau refactor, `SurchargePolicy` tính kết quả bằng một công thức khác, hoặc tách/chập helper nội bộ; tổng phí cuối vẫn đúng. Test không nên đỏ chỉ vì số lần gọi helper thay đổi.

**Nên kiểm tra:**

- `assertEquals(expectedTotal, actual.totalVnd())` nếu kết quả cuối là hợp đồng.
- `verify(payment).charge("ORD-1", expectedTotal)` nếu đó là tác dụng phụ quan trọng.
- `verifyNoInteractions(payment)` khi policy thất bại và không được phép thu tiền.
- `ArgumentCaptor` nếu sự kiện được SUT tạo mới có nhiều trường nghiệp vụ cần kiểm chứng.

**Tránh mặc định kiểm tra:**

- Mọi lời gọi nội bộ của spy, kể cả getter hoặc helper.
- `verifyNoMoreInteractions(spy)` trong mọi test mà không có hợp đồng cấm lời gọi bổ sung.
- `times(1)` cho một phép tính thuần chỉ vì code hiện tại gọi nó một lần.

`verify` là công cụ để kiểm tra **hợp đồng tương tác**, không phải để biến thứ tự từng câu lệnh của implementation thành yêu cầu bất biến. Khi số lần/thứ tự thực sự là nghiệp vụ (chẳng hạn cấm thu tiền hai lần), lúc đó `times(1)` hoặc `InOrder` mới có giá trị rõ ràng.

## 11. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `IndexOutOfBoundsException` ở dòng `when(listSpy.get(0))` | Method thật chạy khi Arrange; danh sách rỗng. | Dùng `doReturn(...).when(listSpy).get(0)` nếu thật sự cần stub; hoặc tạo dữ liệu thật hợp lệ. |
| `NullPointerException` khi `when(spy.method(any()))` | Matcher trả giá trị đại diện (có thể `null`) và method thật truy cập dữ liệu ngay. | `doReturn` hoặc `doAnswer`; thu hẹp matcher. |
| Test gửi email/thao tác I/O trước khi gọi SUT | `when` kích hoạt method thật của spy. | Chuyển sang mock interface hoặc `do...when(spy)`. |
| Bộ đếm/trạng thái thay đổi trước Act | Method spy đã thực thi trong stubbing. | Dùng `doReturn` nếu cần cô lập; không kiểm tra side effect ngoài hợp đồng. |
| Stub `doReturn` che lỗi tính toán | Đang thay chính phương thức cần kiểm thử. | Dùng đối tượng thật cho thuật toán đó, chỉ stub collaborator phù hợp. |
| `doReturn("text")` cho method trả `long` | `doReturn` ít kiểm tra kiểu tại thời điểm biên dịch hơn `thenReturn`. | Dùng đúng kiểu; ưu tiên `when(...).thenReturn(...)` trên mock thông thường khi an toàn. |
| Spy thay đổi nhưng original không đổi | Spy có trạng thái tách khỏi đối tượng gốc ở nhiều trường hợp. | Đọc/kiểm tra chính spy; đừng kỳ vọng delegation hoặc deep copy. |
| Test đỏ sau refactor helper | `verify` quá nhiều bước nội bộ. | Bảo vệ kết quả, ngoại lệ và tác dụng phụ nghiệp vụ. |

### `doReturn` không phải cú pháp nên dùng cho mọi mock

Trên **mock thông thường** không gọi triển khai thật, `when(mock.method()).thenReturn(...)` vừa rõ vừa có hỗ trợ kiểm tra kiểu mạnh hơn từ generic của Java. `doReturn(Object)` tiện cho spy nhưng dễ mắc sai kiểu trả về hơn; Mockito thường chỉ phát hiện tại runtime nếu giá trị không tương thích. Vì vậy:

- **Mock thông thường + phản hồi cố định:** thường dùng `when(...).thenReturn(...)`.
- **Spy + cần bỏ qua thực thi thật khi setup:** ưu tiên `doReturn(...).when(spy)...`.
- **Phương thức `void`:** dùng các API phù hợp như `doThrow`, `doAnswer`, `doNothing` khi cần; không thể đặt lời gọi `void` vào `when(...)` của Java.
- **Phụ thuộc I/O:** tốt nhất thay bằng mock/fake thích hợp, thay vì spy và hy vọng không có phương thức thật nào chạy.

## 12. Bài tập tự kiểm tra

**Bài 1.** Vì sao câu lệnh `when(spyList.get(0)).thenReturn("A")` có thể ném lỗi nếu spy dựa trên `ArrayList` rỗng?

**Đáp án:** Java đánh giá `spyList.get(0)` trước khi `thenReturn` hoàn tất. Với spy mới chưa stub `get(0)`, Mockito gọi `get(0)` thật, gây `IndexOutOfBoundsException`. `doReturn("A").when(spyList).get(0)` tránh gọi thật trong Arrange.

**Bài 2.** Với `SurchargePolicy.totalVnd(100_000L)`, điều gì xảy ra khi dùng `when(policySpy.totalVnd(100_000L)).thenReturn(120_000L)` trên spy mới?

**Đáp án:** `totalVnd` thật chạy một lần trong lúc setup, cộng bộ đếm, sau đó Mockito mới cài đặt stub trả `120_000L` cho lời gọi khớp về sau.

**Bài 3.** Viết một stub không thực thi `totalVnd(100_000L)` thật lúc cấu hình.

**Gợi ý:**

```java
doReturn(120_000L).when(policySpy).totalVnd(100_000L);
```

**Bài 4.** Có nên dùng `when(policySpy.totalVnd(anyLong())).thenReturn(90_000L)` nếu method thật từ chối số tiền `0`?

**Đáp án:** Không nên. `anyLong()` đưa giá trị đại diện `0L` vào biểu thức được đánh giá, khiến method thật ném ngoại lệ. Dùng `doReturn(...).when(policySpy).totalVnd(...)` nếu thực sự cần stub và chọn điều kiện đủ hẹp.

**Bài 5.** Một unit test cần xác minh `ReceiptPublisher.publish(...)` được gọi với đúng biên lai. Có nhất thiết phải dùng `Mockito.spy` không?

**Đáp án:** Không. Mock publisher bằng `@Mock` hoặc `mock(...)`; dùng `verify` và nếu cần `ArgumentCaptor` để kiểm tra dữ liệu. “Test spy” theo vai trò quan sát không đồng nghĩa bắt buộc dùng `Mockito.spy`.

**Bài 6.** Khi sử dụng `spy(original)`, có thể kết luận mọi thay đổi trạng thái của spy tự cập nhật `original` không?

**Đáp án:** Không. Spy thông thường có trạng thái được sao chép khi tạo, không tự ủy quyền toàn bộ sang original. Đồng thời, cũng không nên giả định mọi tài nguyên mutable lồng bên trong đã được deep copy.

**Bài 7.** Test kiểm tra tổng tiền checkout đúng, nhưng còn `verify(policySpy).helperMethod()` và `verifyNoMoreInteractions(policySpy)`. Sau refactor, helper không còn được gọi nhưng tổng tiền và khoản charge vẫn đúng. Nên làm gì?

**Đáp án:** Nếu lời gọi helper không thuộc hợp đồng, hãy bỏ verify đó và tránh `verifyNoMoreInteractions` quá rộng. Giữ assertion tổng tiền và việc thu đúng khoản tiền, cùng các tương tác thực sự quan trọng.

## Ghi nhớ

**`when(spy.method()).thenReturn(...)` có thể thực thi phương thức thật ngay trong Arrange**, vì Java phải đánh giá lời gọi trên spy trước khi Mockito hoàn tất stubbing. Nếu method có thể thay đổi trạng thái, ném ngoại lệ hoặc tạo I/O, dùng **`doReturn(...).when(spy).method(...)`** để tránh thực thi thật ở bước cấu hình. Nhưng giải pháp tốt nhất thường là **dùng đối tượng thật cho logic thuần và mock/fake cho ranh giới I/O**, chỉ partial mock khi có lý do cụ thể. Luôn kiểm tra kết quả và tương tác nghiệp vụ cần bảo vệ, không ràng buộc test vào mọi chi tiết cài đặt.
