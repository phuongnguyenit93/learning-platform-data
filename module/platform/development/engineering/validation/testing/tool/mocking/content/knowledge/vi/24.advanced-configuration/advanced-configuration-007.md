# InvocationListener và thông tin chẩn đoán có chọn lọc

## 1. Khi nào cần quan sát lời gọi mock thay vì chỉ verify?

Một unit test Java của dịch vụ tạo báo giá có thể thất bại với thông báo:

~~~text
Wanted but not invoked:
priceGateway.priceFor("BOOK-1");
~~~

Hoặc dữ liệu trả về từ mock khác dự kiến, khiến service dừng trước khi ghi nhật ký. Với một test nhỏ, xem `when`, `verify` và stack trace thường đủ tìm ra lỗi. Nhưng khi một mock có nhiều đường gọi, nhiều stub liên tiếp hoặc một thư viện test nội bộ muốn **ghi nhận những dấu hiệu có chọn lọc trong lúc lời gọi diễn ra**, Mockito cung cấp `org.mockito.listeners.InvocationListener`.

Một `InvocationListener` được gắn vào **mock cụ thể**, nhận báo cáo khi phương thức trên mock đó được gọi. Báo cáo cung cấp mô tả invocation, thông tin về giá trị trả về, ngoại lệ và vị trí stub nếu có. Nhờ vậy, ta có thể làm một bộ ghi chẩn đoán **chỉ quan sát tên phương thức quan trọng, trạng thái trả về hoặc loại lỗi**, thay vì in toàn bộ payload.

Ví dụ ý tưởng:

~~~java
PriceGateway gateway = mock(
        PriceGateway.class,
        withSettings().invocationListeners(myListener));
~~~

Khi SUT thật gọi `gateway.priceFor("BOOK-1")`, listener được Mockito thông báo và có thể ghi một event an toàn như:

~~~text
method=priceFor outcome=RETURNED
~~~

Nếu stub ném ngoại lệ:

~~~text
method=priceFor outcome=THREW errorType=PriceLookupException
~~~

**Không nên coi listener là assertion nghiệp vụ.** Nó là kênh quan sát bổ sung: test vẫn phải assert kết quả/ngoại lệ và chỉ `verify` những tương tác thuộc hợp đồng.

Bài thuộc chương **Cấu hình nâng cao** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Module thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến verify và ArgumentCaptor; phân biệt mock, stub, fake, spy; biết kiểm thử tương tác vừa đủ, tránh test dễ vỡ khi refactor. Trọng tâm bài này là **InvocationListener và thông tin chẩn đoán có chọn lọc**.

Sau bài, bạn có thể:

1. Đăng ký listener qua `Mockito.withSettings().invocationListeners(...)`.
2. Đọc đúng `MethodInvocationReport` và `DescribedInvocation`.
3. Chỉ ghi metadata cho phép, không tự động xuất arguments, tokens hay dữ liệu cá nhân.
4. Phân biệt listener với `verify`, `ArgumentCaptor`, `Answer` và `MockingDetails`.
5. Tổ chức snapshot **sau stubbing, trước Act và trước verification** để tránh phụ thuộc quá nhiều vào cách Mockito phát sự kiện.
6. Dùng listener để hỗ trợ chẩn đoán nhánh thành công, lỗi từ stub và trường hợp SUT tự ném lỗi **sau khi mock trả về**.
7. Quản lý thread safety, độ nặng xử lý và vòng đời listener trong test chạy song song.
8. Chọn công cụ đơn giản hơn nếu chỉ cần biết lời gọi có xảy ra hay không.

## 2. Những API chính liên quan InvocationListener

Mockito cung cấp những thành phần sau:

| Thành phần | Package / API | Trách nhiệm |
| --- | --- | --- |
| `InvocationListener` | `org.mockito.listeners.InvocationListener` | Nhận notification về invocation trên mock được gắn listener |
| `MethodInvocationReport` | `org.mockito.listeners.MethodInvocationReport` | Báo cáo mô tả lời gọi, kết quả hoặc exception |
| `DescribedInvocation` | `org.mockito.invocation.DescribedInvocation` | Mô tả lời gọi dạng dễ đọc và vị trí source code |
| `Invocation` | `org.mockito.invocation.Invocation` | Giao diện giàu thông tin hơn, có `getMethod()`, arguments, sequence |
| `MockSettings` | `org.mockito.MockSettings` | Đăng ký listener cho mock lúc tạo |
| `Mockito.withSettings()` | `org.mockito.Mockito.withSettings()` | Tạo cấu hình mock |
| `Mockito.mock(...)` | `org.mockito.Mockito.mock(Class, MockSettings)` | Tạo mock với listener tương ứng |

Chữ ký trung tâm:

~~~java
public interface InvocationListener {
    void reportInvocation(MethodInvocationReport report);
}
~~~

Đăng ký:

~~~java
PriceGateway gateway = Mockito.mock(
        PriceGateway.class,
        Mockito.withSettings()
                .name("price-gateway")
                .invocationListeners(listener));
~~~

`name("price-gateway")` giúp nhận diện mock trong chẩn đoán của Mockito. Nó không bắt buộc, không phải bean name của Spring, cũng không làm listener toàn cục.

Nguồn API chính thức:

- [Mockito 5 — InvocationListener Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.listeners.InvocationListener.html).
- [Mockito 5 — MethodInvocationReport Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.listeners.MethodInvocationReport.html).
- [Mockito 5 — MockSettings Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.MockSettings.html).
- [Mockito 5 — DescribedInvocation Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/5.15.2/org.mockito.invocation.DescribedInvocation.html).

Các ví dụ dùng dòng Mockito 5 với Java 17. Tên method và ý nghĩa API được đối chiếu từ Javadoc; nếu dự án dùng một phiên bản khác, hãy đọc Javadoc đúng dependency đã khóa thay vì đoán dựa vào ảnh chụp code.

### 2.1. Phạm vi của listener

Listener được đăng ký trong `MockSettings` **của một mock**:

~~~java
PriceGateway withTrace = mock(
        PriceGateway.class,
        withSettings().invocationListeners(listener));

AuditPort withoutTrace = mock(AuditPort.class);
~~~

Listener này không tự quan sát `AuditPort`, không thấy mọi method trong SUT và không thay cho một hệ thống tracing production.

Một listener có thể được truyền cho nhiều mock nếu đó là yêu cầu chủ đích, nhưng khi đó bạn phải quản lý nguồn event và concurrency rõ ràng. Trong một unit test, thường chỉ cần **listener local trên mock đang khó chẩn đoán**.

### 2.2. Thời điểm gọi listener

Mockito chạy logic mock/stub để tạo response và có thể báo kết quả qua listener. Listener không phải “before hook” để thay đổi input ngay trước lúc SUT gọi phương thức.

Sự kiện ghi lại **lời gọi lên mock**, không ghi:

- Method private của SUT.
- HTTP request thực hoặc database commit.
- Bất kỳ lời gọi nào trên một object không được tạo bằng Mockito và không gắn listener.
- Tất cả thao tác framework trong ứng dụng.

Cần nhớ listener nhận **notification về invocation**, không phải một transaction log đầy đủ của hệ thống.

## 3. MethodInvocationReport có những thông tin gì?

API `MethodInvocationReport` cung cấp:

~~~java
DescribedInvocation invocation = report.getInvocation();

Object value = report.getReturnedValue();

Throwable error = report.getThrowable();

boolean failed = report.threwException();

String stubLocation = report.getLocationOfStubbing();
~~~

Ý nghĩa:

| Method | Nội dung | Cạm bẫy |
| --- | --- | --- |
| `getInvocation()` | Thông tin mô tả một invocation | Declared type là `DescribedInvocation`, không mặc định có `getMethod()` |
| `getReturnedValue()` | Giá trị mock đã trả về, có thể `null` | `null` có thể là return hợp lệ hoặc default answer |
| `getThrowable()` | Throwable liên quan lời gọi, có thể `null` | Không ghi cả message/stack trace khi chứa dữ liệu nhạy cảm |
| `threwException()` | Có throwable phát sinh từ invocation được báo hay không | Không tự cho biết lỗi có đến từ SUT sau đó |
| `getLocationOfStubbing()` | Thông tin nơi khai báo stub | Không coi format/giá trị sentinel là hợp đồng assertion ổn định |

### 3.1. Không nhầm DescribedInvocation với Invocation

`report.getInvocation()` có **kiểu khai báo** `DescribedInvocation`. Giao diện đó cung cấp `toString()` và `getLocation()`, **không** khai báo trực tiếp `getMethod()`.

Vì vậy đoạn sau không biên dịch:

~~~java
// SAI: getInvocation() khai báo trả DescribedInvocation.
String name = report.getInvocation().getMethod().getName();
~~~

Muốn truy cập phương thức theo kiểu có hỗ trợ `getMethod()`, kiểm tra subtype:

~~~java
if (report.getInvocation() instanceof Invocation call) {
    String name = call.getMethod().getName();
}
~~~

`Invocation` ở đây là `org.mockito.invocation.Invocation`, không phải `InvocationOnMock` dùng trong `doAnswer`. Hai giao diện phục vụ những mục đích khác nhau và không nên thay thế theo cảm tính.

Với listener chỉ muốn hiển thị mô tả, `report.getInvocation().toString()` cũng khả dụng, **nhưng có thể chứa giá trị arguments**. Không tự động đưa chuỗi đó vào log tập trung.

### 3.2. Returned null không luôn là lỗi

Giả sử dependency có:

~~~java
String lookup(String code);
~~~

Khi Mockito trả `null`, đó có thể là:

- Stub chủ đích `thenReturn(null)`.
- Default answer của mock vì method chưa được stub.
- Giá trị hợp lệ theo hợp đồng của phụ thuộc.

`getReturnedValue() == null` **không phân biệt được ba lý do ấy**. Nếu SUT sau đó ném `IllegalStateException` vì kết quả thiếu, listener vẫn có thể ghi nhận lời gọi mock là **RETURNED**, không phải **THREW**.

**Thành công của lời gọi mock không đồng nghĩa thành công của nghiệp vụ.**

### 3.3. Vị trí khai báo stub không phải API kiểm tra nghiệp vụ

`getLocationOfStubbing()` hữu ích khi người đọc debug muốn biết phản hồi được cấu hình ở đâu. Nhưng không nên viết:

~~~java
assertEquals("QuoteServiceTest.java:42",
        report.getLocationOfStubbing());
~~~

Đổi dòng code, IDE hoặc phiên bản Mockito sẽ làm test fail dù logic không đổi. Dùng thông tin này cho **diagnostic có chọn lọc**, không làm dữ kiện cứng trong assertion.

## 4. Thiết kế dữ liệu chẩn đoán tối thiểu

Một listener có thể in toàn bộ invocation:

~~~java
System.out.println(report.getInvocation());
~~~

Nhưng tên method, chuỗi `toString()`, argument và return value có thể chứa:

- Email, số điện thoại, mã khách hàng.
- Access token, cookie, API key.
- Payload đơn hàng, thông tin thanh toán.
- Đường dẫn file cá nhân hoặc cấu trúc nội bộ.
- Giá trị thật được dùng bởi test từ dữ liệu production đã ẩn danh chưa tốt.

Do vậy, **thu thập ít nhất có thể**. Với mục tiêu của bài, chỉ cần:

- Tên method nằm trong **allowlist**.
- Kết quả mock trả bình thường hay ném throwable.
- Tên **loại** throwable, không lấy `getMessage()`.
- Không chứa arguments, return value, stack trace, object reference hoặc thông tin cá nhân.

Một record bất biến:

~~~java
record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

enum Outcome {
    RETURNED,
    THREW
}
~~~

Ví dụ các event hợp lệ:

~~~text
TraceEvent("priceFor", RETURNED, "")
TraceEvent("priceFor", THREW, "PriceLookupException")
~~~

Dữ liệu ghi log cần tối giản theo nhu cầu chẩn đoán. **Đừng dùng `toString()` của bất kỳ object đầu vào nào nếu chưa biết chắc nó đã được xử lý PII và secret.**

### 4.1. Tại sao lọc theo allowlist?

Nếu có nhiều method:

~~~java
interface ProviderGateway {
    PriceResponse priceFor(String sku);
    AuthToken refreshToken(String secret);
    CustomerProfile customerProfile(String customerId);
}
~~~

listener có thể chỉ quan tâm `priceFor`. Không cho toàn bộ invocation đi qua bộ lọc rồi mới xóa secrets: tốt hơn là **chọn method trước**, và với method được chọn vẫn chỉ ghi metadata an toàn.

### 4.2. Không giữ Throwable gốc trong event dài hạn

`Throwable` mang message, stack trace, nested cause và đôi khi chứa dữ liệu nhạy cảm. Nếu chẩn đoán chỉ cần biết loại lỗi, lưu `getClass().getSimpleName()` rồi bỏ tham chiếu tới Throwable. Không giữ các đối tượng lỗi cùng stack trace trong một `static List` qua nhiều test.

## 5. Viết SelectiveInvocationRecorder cho Java 17

Tạo một lớp test helper thực hiện `InvocationListener`. Ví dụ này cố tình **không ghi tham số**, không in console và không đưa exception message vào event:

~~~java
package com.example.quotes;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.mockito.invocation.Invocation;
import org.mockito.listeners.InvocationListener;
import org.mockito.listeners.MethodInvocationReport;

enum Outcome {
    RETURNED,
    THREW
}

record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

final class SelectiveInvocationRecorder
        implements InvocationListener {

    private final CopyOnWriteArrayList<TraceEvent> events =
            new CopyOnWriteArrayList<>();

    @Override
    public void reportInvocation(
            MethodInvocationReport report) {

        if (!(report.getInvocation() instanceof Invocation call)) {
            return;
        }

        // Allowlist: chỉ quan sát method priceFor.
        String method = call.getMethod().getName();
        if (!"priceFor".equals(method)) {
            return;
        }

        if (report.threwException()) {
            Throwable error = report.getThrowable();

            String type = error == null
                    ? "UnknownThrowable"
                    : error.getClass().getSimpleName();

            events.add(new TraceEvent(
                    method, Outcome.THREW, type));
        } else {
            events.add(new TraceEvent(
                    method, Outcome.RETURNED, ""));
        }
    }

    List<TraceEvent> snapshot() {
        return List.copyOf(events);
    }
}
~~~

Chú ý:

- `reportInvocation(...)` được gọi bởi cơ chế Mockito khi mock phát notification.
- Listener **không gọi ngược mock**, không stub thêm và không verify trong callback.
- `report.getInvocation() instanceof Invocation` cho phép lấy `getMethod()` khi runtime object có subtype phù hợp.
- Không có phép đọc dữ liệu argument hoặc return object.
- `CopyOnWriteArrayList` hỗ trợ thêm event từ các thread mà không cần `ArrayList` dùng chung không được bảo vệ.
- `snapshot()` trả bản sao danh sách hiện có, không cho test sửa state của recorder trực tiếp.

`CopyOnWriteArrayList` hợp lý cho **ít event**, ví dụ một vài lời gọi giá trong mỗi test. Nó tốn chi phí copy khi thêm phần tử; nếu có hàng trăm nghìn invocation, nên chọn giới hạn số event hoặc cấu trúc queue phù hợp hơn.

### 5.1. Tại sao recorder không ném exception?

Javadoc `InvocationListener` cảnh báo exception do listener gây ra có thể được bọc thành `MockitoException`. Listener được thiết kế để **quan sát**, không để phá đường thực thi của SUT.

Tránh:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    throw new IllegalStateException("debug failed");
}
~~~

Nếu muốn test thất bại khi một tương tác sai, dùng **assertion/verification bình thường** ở vị trí phù hợp. Listener không phải công cụ thay thế để “can thiệp” vào hành vi mock.

### 5.2. Đừng thực hiện I/O hoặc tác vụ nặng trong listener

Không nên:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    httpClient.sendDiagnostic(...);  // Không nên.
    database.insertTrace(...);       // Không nên.
}
~~~

Listener chạy như một phần việc xử lý invocation trên mock. I/O có thể làm test chậm, thay thứ tự side effect, gây reentrant call, exception hoặc deadlock. Một recorder nhỏ, nhanh, được giới hạn scope sẽ dễ dùng hơn.

## 6. Cấu hình mock với withSettings().invocationListeners(...)

Khi cần gắn listener, cách rõ ràng là tạo mock với `MockSettings`:

~~~java
SelectiveInvocationRecorder recorder =
        new SelectiveInvocationRecorder();

PriceGateway prices = mock(
        PriceGateway.class,
        withSettings()
                .name("pricing-port")
                .invocationListeners(recorder));
~~~

Cần static import:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;
~~~

Bạn vẫn stub/verify bình thường:

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));
~~~

`invocationListeners` nhận **một hoặc nhiều listener**:

~~~java
PriceGateway prices = mock(
        PriceGateway.class,
        withSettings().invocationListeners(
                recorderA, recorderB));
~~~

Với nhiều listener, mọi listener đã đăng ký đều có thể được thông báo. Đừng phụ thuộc vào thứ tự callback giữa listeners để biểu diễn logic nghiệp vụ; chúng chỉ nên quan sát.

### 6.1. Không nhầm với Mockito.framework().addListener(...)

Một số listener thuộc hệ thống listener cấp framework, ví dụ các hook tạo mock hoặc kiểm tra stubbing. Nhưng để quan sát invocation trên **một mock cụ thể** như bài này, API trực tiếp, đúng mục đích là:

~~~java
withSettings().invocationListeners(recorder)
~~~

Không thay bằng một `Mockito.framework().addListener(...)` tưởng tượng rằng sẽ tự động đính `InvocationListener` vào mọi mock. Các cơ chế listener có phạm vi và type hỗ trợ khác nhau; hãy đọc Javadoc đúng giao diện.

### 6.2. Tạo mock bằng @Mock hay mock(..., settings)?

`@ExtendWith(MockitoExtension.class)` và `@Mock` rất tiện cho mock thông thường. Tuy nhiên, khi muốn truyền một recorder **instance được tạo mới trong từng test**, cách tường minh là:

~~~java
@BeforeEach
void setUp() {
    recorder = new SelectiveInvocationRecorder();

    prices = mock(
            PriceGateway.class,
            withSettings()
                    .name("pricing-port")
                    .invocationListeners(recorder));
}
~~~

Bạn vẫn có thể để những collaborator **không cần listener** là field `@Mock`. Không phải mọi dependency trong test đều cần instrumentation.

## 7. Phân biệt InvocationListener với các công cụ khác

| Công cụ | Trả lời câu hỏi | Khi nên chọn |
| --- | --- | --- |
| `verify(prices).priceFor("BOOK-1")` | Lời gọi khớp đã xảy ra đúng số lần? | Kiểm tra hợp đồng tương tác |
| `ArgumentCaptor<T>` | SUT đã truyền đối số nào vào mock? | Kiểm tra payload nghiệp vụ do SUT dựng |
| `doAnswer` / `thenAnswer` | Mock cần phản hồi động hoặc gây callback? | Điều khiển hành vi stub |
| `InvocationListener` | Có metadata nào khi invocation được xử lý? | Quan sát/chẩn đoán chọn lọc tại thời điểm gọi |
| `mockingDetails(mock).getInvocations()` | Lịch sử invocation trên mock này hiện có gì? | Điều tra **sau** khi chạy |
| `mockingDetails(mock).printInvocations()` | Muốn xem báo cáo dễ đọc để debug? | Điều tra tạm thời, không assert chuỗi output |
| `withSettings().verboseLogging()` | Muốn xem console log mọi invocation? | Debug ngắn hạn, không nên bật mặc định |
| `STRICT_STUBS` | Stubbing có thừa hoặc lệch kịch bản? | Chính sách test suite mặc định đáng ưu tiên |

**Đừng thêm listener chỉ để đếm một lời gọi.** `verify(mock, times(1)).method(...)` ngắn gọn và ít cấu hình hơn.

### 7.1. Listener không thay thế verify

Một event ghi:

~~~text
TraceEvent("priceFor", RETURNED, "")
~~~

chưa chứng minh:

- SKU nào đã được sử dụng.
- Đơn giá có chính xác không.
- Quote được tính đúng không.
- Audit đã được yêu cầu ghi đúng dữ liệu chưa.
- Cổng ngoài production có thực sự đáp ứng không.

Test vẫn nên có:

~~~java
assertEquals(expected, actual);
verify(audit).record(expected);
~~~

và chỉ `verify(prices).priceFor("BOOK-1")` khi chính xác SKU gửi tới gateway là một phần hợp đồng cần bảo vệ.

### 7.2. Captor không phải listener

`ArgumentCaptor` lấy đối số trong bước verify:

~~~java
ArgumentCaptor<Quote> captor =
        ArgumentCaptor.forClass(Quote.class);

verify(audit).record(captor.capture());
Quote recorded = captor.getValue();
~~~

Captor rất phù hợp để assert dữ liệu. Listener không nên tự giữ đối số nhạy cảm thay cho captor. Ngoài ra captor giữ **tham chiếu**, không tự tạo snapshot lịch sử trạng thái của object mutable.

### 7.3. Answer điều khiển hành vi, listener chỉ quan sát

~~~java
when(prices.priceFor("BOOK-1"))
        .thenAnswer(invocation -> {
            return new BigDecimal("50.00");
        });
~~~

`Answer` có thể tính kết quả hoặc ném lỗi. `InvocationListener` đọc **báo cáo kết quả** của invocation; nó không dùng `return` để thay `BigDecimal` mà gateway trả về.

## 8. Bài toán xuyên suốt: QuoteService và cổng giá

Ta xây một dịch vụ tính báo giá cho một SKU:

1. Input hợp lệ khi `sku` khác null/rỗng và `quantity > 0`.
2. Gọi `PriceGateway.priceFor(sku)` để nhận giá đơn vị.
3. Nếu gateway ném `PriceLookupException`, truyền exception ra, không ghi audit.
4. Nếu gateway trả `null` hoặc giá không dương, ném `IllegalStateException`, không ghi audit.
5. Nếu hợp lệ, tạo `Quote` bất biến với tổng tiền.
6. Gọi `QuoteAudit.record(quote)` một lần, rồi trả `Quote`.

Đây là các quy tắc của **SUT thật**. Trong test, `PriceGateway` và `QuoteAudit` là Mockito mock; listener chỉ gắn vào `PriceGateway` để quan sát **đường lấy giá**.

~~~mermaid
flowchart TD
    A["QuoteService.quote(sku, quantity)"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["PriceGateway.priceFor"]
    D --> E{"Mock ném exception?"}
    E -- "Có" --> F["Truyền PriceLookupException"]
    E -- "Không" --> G{"Giá null / không dương?"}
    G -- "Có" --> H["IllegalStateException"]
    G -- "Không" --> I["Tính Quote"]
    I --> J["QuoteAudit.record"]
    J --> K["Trả Quote"]
    D -. "listener notification" .-> L["SelectiveInvocationRecorder"]
    L --> M["Chỉ metadata: method, outcome, error type"]
~~~

Điểm cần phân biệt: nhánh `G → H` là **exception do SUT ném sau khi mock đã trả về bình thường**. Vì vậy listener có thể ghi `Outcome.RETURNED` trong khi `service.quote(...)` cuối cùng ném `IllegalStateException`. Đây là một bài học chẩn đoán quan trọng.

## 9. Mã production Java 17

Tạo `src/main/java/com/example/quotes/QuoteService.java`:

~~~java
package com.example.quotes;

import java.math.BigDecimal;
import java.util.Objects;

public final class QuoteService {
    private final PriceGateway prices;
    private final QuoteAudit audit;

    public QuoteService(
            PriceGateway prices,
            QuoteAudit audit) {
        this.prices = Objects.requireNonNull(prices);
        this.audit = Objects.requireNonNull(audit);
    }

    public Quote quote(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid quote request");
        }

        BigDecimal unitPrice = prices.priceFor(sku);

        if (unitPrice == null || unitPrice.signum() <= 0) {
            throw new IllegalStateException(
                    "Price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(quantity));

        Quote quote = new Quote(
                sku, quantity, unitPrice, total);

        audit.record(quote);
        return quote;
    }
}

record Quote(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) {}

interface PriceGateway {
    BigDecimal priceFor(String sku);
}

interface QuoteAudit {
    void record(Quote quote);
}

final class PriceLookupException extends RuntimeException {
    PriceLookupException(String message) {
        super(message);
    }
}
~~~

Một public class và các kiểu top-level package-private cùng ở một file giúp ví dụ tự chứa trong Java 17. Với dự án lớn, có thể tách chúng thành các file riêng trong cùng package.

`QuoteService` không biết listener có tồn tại hay không. Đó là thiết kế tốt: SUT chỉ phụ thuộc **hợp đồng của collaborator**, còn instrumentation thuộc **test setup**.

## 10. Gradle và JUnit 5

Ví dụ `build.gradle` theo Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Phiên bản là cấu hình **được khóa để minh họa**, không phải tuyên bố phiên bản mới nhất. Nếu dự án đang dùng Spring Boot BOM hoặc cấu hình quản lý dependency khác, nên tuân theo bộ phiên bản tương thích được quản lý chung.

Cấu trúc ví dụ:

~~~text
src/
├── main/java/com/example/quotes/
│   └── QuoteService.java
└── test/java/com/example/quotes/
    └── QuoteServiceTest.java
~~~

Chạy:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.quotes.QuoteServiceTest"
~~~

~~~bash
# Linux / macOS
./gradlew test --tests 'com.example.quotes.QuoteServiceTest'
~~~

Phần `SelectiveInvocationRecorder` ở mục 5 được đặt trong **cùng file test** ở mục 11, nên không cần thêm file helper thứ ba. Không cần HTTP, database hoặc dịch vụ giá bên ngoài.

## 11. Bộ test JUnit Jupiter và Mockito đầy đủ

Tạo `src/test/java/com/example/quotes/QuoteServiceTest.java`. Đoạn sau chứa cả lớp test lẫn các kiểu `Outcome`, `TraceEvent`, `SelectiveInvocationRecorder` để người học chỉ cần hai file Java trong project.

~~~java
package com.example.quotes;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.invocation.Invocation;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.listeners.InvocationListener;
import org.mockito.listeners.MethodInvocationReport;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock
    QuoteAudit audit;

    private PriceGateway prices;
    private SelectiveInvocationRecorder recorder;
    private QuoteService service;

    @BeforeEach
    void setUp() {
        recorder = new SelectiveInvocationRecorder();

        prices = mock(
                PriceGateway.class,
                withSettings()
                        .name("pricing-port")
                        .invocationListeners(recorder));

        service = new QuoteService(prices, audit);
    }

    private List<TraceEvent> eventsSince(int baseline) {
        List<TraceEvent> snapshot = recorder.snapshot();
        return snapshot.subList(baseline, snapshot.size());
    }

    @Test
    void normalPriceCallProducesReturnedEvent() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        // Lấy mốc sau Arrange, trước Act.
        int baseline = recorder.snapshot().size();

        Quote actual = service.quote("BOOK-1", 2);

        Quote expected = new Quote(
                "BOOK-1", 2,
                new BigDecimal("50.00"),
                new BigDecimal("100.00"));

        assertEquals(expected, actual);

        // Đọc event trước khi gọi Mockito.verify.
        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verify(prices).priceFor("BOOK-1");
        verify(audit).record(expected);
    }

    @Test
    void stubExceptionAppearsAsThrewEvent() {
        PriceLookupException failure =
                new PriceLookupException("Provider unavailable");

        when(prices.priceFor("BOOK-1"))
                .thenThrow(failure);

        int baseline = recorder.snapshot().size();

        PriceLookupException actual = assertThrows(
                PriceLookupException.class,
                () -> service.quote("BOOK-1", 2));

        assertSame(failure, actual);

        assertEquals(
                List.of(new TraceEvent(
                        "priceFor",
                        Outcome.THREW,
                        "PriceLookupException")),
                eventsSince(baseline));

        verifyNoInteractions(audit);
    }

    @Test
    void validationStopsBeforeMockInvocation() {
        int baseline = recorder.snapshot().size();

        assertThrows(
                IllegalArgumentException.class,
                () -> service.quote(" ", 2));

        assertEquals(List.of(), eventsSince(baseline));
        verifyNoInteractions(prices, audit);
    }

    @Test
    void mockCanReturnNullBeforeSutThrows() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(null);

        int baseline = recorder.snapshot().size();

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.quote("BOOK-1", 2));

        assertEquals("Price must be positive",
                error.getMessage());

        // Mock trả null bình thường; SUT mới ném lỗi.
        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verifyNoInteractions(audit);
    }

    @Test
    void twoBusinessCallsProduceTwoActEvents() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("10.00"));

        int baseline = recorder.snapshot().size();

        Quote first = service.quote("BOOK-1", 2);
        Quote second = service.quote("BOOK-1", 3);

        assertEquals(
                new BigDecimal("20.00"),
                first.total());
        assertEquals(
                new BigDecimal("30.00"),
                second.total());

        TraceEvent returned = new TraceEvent(
                "priceFor", Outcome.RETURNED, "");

        assertEquals(
                List.of(returned, returned),
                eventsSince(baseline));

        verify(prices, times(2)).priceFor("BOOK-1");
        verify(audit, times(2)).record(any(Quote.class));
    }

    @Test
    void auditFailureDoesNotAlterPriceListenerOutcome() {
        when(prices.priceFor("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));

        doThrow(new IllegalStateException("Audit unavailable"))
                .when(audit)
                .record(any(Quote.class));

        int baseline = recorder.snapshot().size();

        assertThrows(
                IllegalStateException.class,
                () -> service.quote("BOOK-1", 2));

        assertEquals(
                List.of(new TraceEvent(
                        "priceFor", Outcome.RETURNED, "")),
                eventsSince(baseline));

        verify(audit).record(any(Quote.class));
    }
}

enum Outcome {
    RETURNED,
    THREW
}

record TraceEvent(
        String method,
        Outcome outcome,
        String errorType) {}

final class SelectiveInvocationRecorder
        implements InvocationListener {

    private final CopyOnWriteArrayList<TraceEvent> events =
            new CopyOnWriteArrayList<>();

    @Override
    public void reportInvocation(
            MethodInvocationReport report) {

        if (!(report.getInvocation() instanceof Invocation call)) {
            return;
        }

        String method = call.getMethod().getName();

        if (!"priceFor".equals(method)) {
            return;
        }

        if (report.threwException()) {
            Throwable error = report.getThrowable();

            String type = error == null
                    ? "UnknownThrowable"
                    : error.getClass().getSimpleName();

            events.add(new TraceEvent(
                    method, Outcome.THREW, type));
        } else {
            events.add(new TraceEvent(
                    method, Outcome.RETURNED, ""));
        }
    }

    List<TraceEvent> snapshot() {
        return List.copyOf(events);
    }
}
~~~

### 11.1. Tại sao không dùng static recorder?

`SelectiveInvocationRecorder` giữ danh sách mutable. Nếu dùng một instance static cho cả lớp, hai test có thể mang event của nhau hoặc ghi chồng lên nhau khi chạy song song. `@BeforeEach` trong bộ test cấp recorder mới, mock mới và SUT mới theo từng test.

### 11.2. Vì sao vừa có @Mock vừa có mock(...settings)?

`MockitoExtension` quản lý field `@Mock QuoteAudit`. `PriceGateway` phải được tạo với `MockSettings` vì ta muốn gắn **recorder instance tạo ở thời điểm setup**. Hai cách dùng trong một lớp là hợp lệ; chỉ mock nào cần cấu hình nâng cao mới phải tạo tường minh.

Quan trọng hơn, `QuoteService` vẫn là **lớp thật**, không phải `mock(QuoteService.class)`. Vì vậy validation, phép nhân, lựa chọn exception và gọi audit đều thực sự chạy.

### 11.3. Lấy mốc sự kiện sau stubbing

~~~java
when(prices.priceFor("BOOK-1"))
        .thenReturn(new BigDecimal("50.00"));

// Mọi hoạt động ghi nhận trong Arrange đều nằm trước mốc.
int baseline = recorder.snapshot().size();

Quote actual = service.quote("BOOK-1", 2);

// Kiểm tra event của Act trước các lệnh verify.
List<TraceEvent> actEvents = eventsSince(baseline);
~~~

`when(mock.method(...))` có đánh giá một lời gọi lên mock trong khi thiết lập stubbing. Listener cũng có thể nhận notification từ những hoạt động liên quan setup hoặc verification, tùy cơ chế và phiên bản Mockito.

**Không assert tổng số event trong toàn bộ vòng đời test** như thể chúng chỉ chứa lời gọi nghiệp vụ. Chụp mốc sau Arrange và đọc trước Verify giúp tách riêng đúng pha cần quan sát.

### 11.4. Không dùng reset để chia pha

`Mockito.reset(prices)` xóa stubbing và invocation history của mock, có thể làm mất bằng chứng và khiến test khó hiểu. Listener có danh sách event riêng; reset mock không phải cách đáng tin để reset state đó. Dùng baseline, hoặc tạo fixture mới theo test.

## 12. Diễn giải sáu kịch bản chẩn đoán

### 12.1. Giá trả bình thường

Mock trả giá `50.00`, SUT tạo `Quote` với tổng `100.00`. Recorder ghi `priceFor / RETURNED`. Test vẫn phải assert `Quote` và verify audit; event chỉ cho biết **lời gọi mock** đã trả về.

### 12.2. Lỗi do chính stub ném

Stub `priceFor` ném `PriceLookupException`, vì vậy report có thể có `threwException() == true`. SUT truyền exception ra và không ghi audit.

Đừng đọc `Throwable.getMessage()` rồi lưu vào trace, vì message từ adapter thật hoặc dữ liệu fixture có thể chứa secrets. Loại exception đủ để phân loại đường đi trong bài.

### 12.3. Validation chặn trước khi gọi dependency

Khi SKU rỗng, SUT ném `IllegalArgumentException` trước mọi lời gọi cổng. Không có event nghiệp vụ trong cửa sổ Act, và `verifyNoInteractions` đối với hai mock phải pass.

Đây là test không cần stubbing. Đưa stub giá vào setup chung rồi dùng `lenient()` để chữa unused stub làm fixture nặng hơn không cần thiết.

### 12.4. Mock trả null, SUT ném lỗi

`priceFor` trả `null` một cách bình thường theo Mockito, nên listener ghi **RETURNED**. Sau đó `QuoteService.quote` kiểm tra giá và ném `IllegalStateException`.

| Nơi quan sát | Điều xảy ra | Công cụ phù hợp |
| --- | --- | --- |
| PriceGateway mock | Return bình thường, giá null | `InvocationListener` |
| QuoteService thật | Từ chối giá và ném lỗi | `assertThrows` |
| QuoteAudit mock | Không được gọi | `verifyNoInteractions` |

Đây là lý do không thể suy ra **nghiệp vụ thành công** chỉ từ việc listener thấy `Outcome.RETURNED`.

### 12.5. Hai lần gọi service trong một kịch bản

`twoBusinessCallsProduceTwoActEvents` assert hai tổng tiền và hai event trong cửa sổ Act. Test dùng `times(2)` vì số lượt **là mục tiêu của kịch bản này**; không nên kiểm tra `times(n)` mọi helper chỉ để mô tả code.

### 12.6. Audit ném lỗi sau khi giá thành công

Listener gắn **chỉ với PriceGateway**, nên khi `QuoteAudit.record` ném `IllegalStateException`, trace vẫn ghi lần gọi giá là **RETURNED**. Test cần `assertThrows` để quan sát lỗi của service và `verify(audit)` để xác nhận đường gọi.

Đừng bật listener trên toàn bộ dependency chỉ vì một nhánh có lỗi: có thể kiểm tra chính xác hơn bằng assertion và mock verification hiện có.

## 13. Không biến listener thành một assertion ẩn

Phản ví dụ:

~~~java
@Override
public void reportInvocation(
        MethodInvocationReport report) {
    if (report.threwException()) {
        throw new AssertionError("Unexpected mock exception");
    }
}
~~~

Nó làm test fail ngay cả khi SUT **cố ý** nhận một exception tạm thời để retry hoặc fallback. Ngoài ra, exception từ listener có thể bị Mockito báo như `MockitoException`, làm stack trace xa rời hợp đồng nghiệp vụ thực sự.

Cách đúng là cho listener chỉ **quan sát** và viết assertion tại test:

~~~java
PriceLookupException actual = assertThrows(
        PriceLookupException.class,
        () -> service.quote("BOOK-1", 2));

assertSame(expectedFailure, actual);
verifyNoInteractions(audit);
~~~

Nếu muốn **điều khiển** mock trả giá hoặc ném lỗi, dùng `thenReturn`, `thenThrow` hoặc `thenAnswer`; `InvocationListener` không cung cấp `setReturnedValue` để sửa kết quả.

## 14. Khi nào cần listener, khi nào không?

| Vấn đề cần giải quyết | Công cụ ưu tiên |
| --- | --- |
| Một method đã được gọi đúng số lần? | `verify`, `times`, `never` |
| Payload gửi ra ngoài gồm những trường gì? | `ArgumentCaptor`, assert dữ liệu |
| Phải giữ thứ tự reserve rồi charge? | `InOrder` |
| Mock cần gọi callback hoặc phản hồi động? | `doAnswer` / `thenAnswer` |
| Một mock có trả hay ném gì trong pha Act? | `InvocationListener` |
| Sau Act, muốn xem danh sách invocation? | `Mockito.mockingDetails(mock).getInvocations()` |
| Muốn xem báo cáo debug con người đọc được? | `printInvocations()` |
| Muốn log toàn bộ mock tạm thời trong IDE? | `withSettings().verboseLogging()` |
| Stub thừa hoặc lệch argument? | `STRICT_STUBS` và thông báo Mockito |
| HTTP thật, DB commit hay broker delivery? | Integration/contract test |

Một test chỉ cần biết `verify(prices).priceFor("BOOK-1")` thì **không cần InvocationListener**. Nó là công cụ cho tình huống chẩn đoán phức tạp, không phải nghi thức bắt buộc của mọi unit test.

## 15. MockingDetails: điều tra sau khi chạy

Khi không cần notification tại thời điểm invocation, có thể dùng:

~~~java
Collection<Invocation> invocations =
        Mockito.mockingDetails(prices).getInvocations();
~~~

Hoặc tạm in báo cáo:

~~~java
String diagnostic =
        Mockito.mockingDetails(prices).printInvocations();

System.out.println(diagnostic);
~~~

`MockingDetails` còn cung cấp `getStubbings()`, `isMock()`, `isSpy()` và `getMockCreationSettings()`. Các method này phù hợp cho framework integrator hoặc điều tra nâng cao, nhưng test thường chỉ cần `verify`.

### 15.1. Không assert chuỗi printInvocations

Format của `printInvocations()` có thể thay đổi giữa các phiên bản Mockito. Không dùng:

~~~java
assertTrue(diagnostic.contains("QuoteServiceTest.java:42"));
~~~

làm tiêu chí nghiệp vụ. Tên file và số dòng có thể thay đổi khi refactor mà không ảnh hưởng kết quả thật.

### 15.2. Cẩn thận với dữ liệu nhạy cảm

`printInvocations()` và `DescribedInvocation.toString()` có thể mô tả arguments; chúng có thể vô tình chứa token, email, số điện thoại hoặc payload từ hệ thống. Với CI, ưu tiên metadata allowlist của listener trong bài thay vì phát tán toàn bộ chuỗi invocation.

## 16. verboseLogging: thuận tiện nhưng có giới hạn

Mockito hỗ trợ:

~~~java
PriceGateway prices = mock(
        PriceGateway.class,
        withSettings().verboseLogging());
~~~

Đây là cấu hình ghi log lời gọi mock phục vụ debug, thường xuất ra console.

- Thích hợp cho một lần điều tra tương tác khó hiểu.
- Có thể nhiều output và tiết lộ dữ liệu argument/return object.
- Không thay thế assertion, verify hoặc strict stubbing.
- Không nên bật đại trà trên toàn bộ suite chỉ để tăng “độ quan sát”.

So với verbose logging, một recorder **chỉ lọc một method và chỉ ghi loại kết quả** phù hợp hơn nếu cần giữ chẩn đoán gọn lâu dài.

## 17. Giữ STRICT_STUBS và vòng đời mock tách biệt

Listener chỉ thêm **thông tin quan sát**. Nó không thay `MockitoExtension`, `@Mock` hoặc cơ chế strict stubbing.

Khi dùng `@ExtendWith(MockitoExtension.class)`, chế độ strict stubbing thông dụng giúp phát hiện:

- `UnnecessaryStubbingException` — có stub được khai báo nhưng test không dùng.
- `PotentialStubbingProblem` — một số tình huống lời gọi thực tế khác đối số đã stub.
- Fixture chứa những phản hồi không phù hợp với nhánh đang kiểm thử.

Ví dụ một cách làm không tốt:

~~~java
@BeforeEach
void setUp() {
    when(prices.priceFor("BOOK-1"))
            .thenReturn(new BigDecimal("50.00"));
}
~~~

Test validation với SKU rỗng không gọi gateway, nên stub trên có thể bị báo thừa. **Không dùng listener để chữa unused stubbing**, cũng không bật `lenient()` toàn cục để test xanh. Đặt stub trong đúng test cần nó.

### 17.1. Không gọi openMocks thêm nếu đã có extension

`MockitoExtension` quản lý field `@Mock QuoteAudit audit`. Trong `@BeforeEach`, ta chủ động tạo `PriceGateway` với `withSettings` để gắn recorder. Không cần gọi `MockitoAnnotations.openMocks(this)` lần nữa chỉ để “chắc ăn”; làm thế có thể thay instance và gây sai lệch dependency SUT đang giữ.

### 17.2. Tránh reset để dọn event

`Mockito.reset(mock)` xóa stub và invocation history của mock, **không phải** phương pháp đặt lại state trong mọi recorder Java do bạn tạo.

Nếu cùng một test gồm hai giai đoạn cần so sánh, ghi mốc:

~~~java
int firstMark = recorder.snapshot().size();
service.quote("BOOK-1", 2);
List<TraceEvent> firstPhase =
        eventsSince(firstMark);
~~~

Đối với test độc lập, tạo recorder mới. Không giữ một `static List` rồi gọi `clear()` giữa các test có thể chạy song song.

### 17.3. Listener không tự xác nhận default answer hay matcher đúng

Nếu mock không có stub phù hợp, Mockito có thể trả default answer như `null`. Listener thấy `RETURNED` không đủ để kết luận stub đúng đã được tìm thấy.

Nếu bạn nghi ngờ sai argument, kiểm tra:

~~~java
verify(prices).priceFor("BOOK-1");
~~~

hoặc sử dụng `ArgumentCaptor` khi dữ liệu do SUT dựng phức tạp. Không mở rộng listener để in mọi argument ngay khi thấy kết quả lạ.

## 18. Chẩn đoán có chọn lọc là một yêu cầu an toàn dữ liệu

Một recorder chạy trong test cũng có thể lưu thông tin nhạy cảm vào:

- CI log tồn tại lâu hơn vòng đời test.
- Artifact build được chia sẻ giữa các nhóm.
- Hệ thống log tập trung ngoài vùng kiểm soát dữ liệu.
- Ảnh chụp màn hình lỗi hoặc báo cáo bug.
- Trí nhớ của một listener static tồn tại suốt JVM test.

**Danh sách hạn chế nên áp dụng:**

1. Chỉ cho phép những method đã được lựa chọn theo mục tiêu debug.
2. Lưu **tên method**, enum outcome và tên loại exception.
3. Không lưu argument, mã xác thực, chuỗi trả về, object mutable.
4. Không dùng `Throwable.getMessage()` nếu message có thể chứa secret/PII.
5. Không giữ tham chiếu tới `Invocation` hoặc `MethodInvocationReport` lâu dài nếu chỉ cần vài trường tổng hợp.
6. Không đưa mọi event vào console nếu test đã pass.
7. Giới hạn kích thước tập event trong bài test có lượng lời gọi lớn.
8. Xóa hoặc thu hồi instrumentation khi không còn cần.

### 18.1. Một recorder có giới hạn sự kiện

Nếu cần lưu tối đa 100 sự kiện trong một test, phải quyết định:

- Giữ 100 sự kiện **đầu tiên** để hiểu lúc bắt đầu.
- Giữ 100 sự kiện **cuối cùng** bằng ring buffer để nhìn phần gần lỗi.
- Tăng bộ đếm `droppedEvents` thay vì lưu vô hạn.
- Chỉ thu event khi một chế độ debug được bật.

Đây là thiết kế instrumentation, không phải bài toán assertion nghiệp vụ. Việc giới hạn số event giúp tránh recorder tự làm test chậm hoặc thiếu bộ nhớ khi dependency bị loop không mong muốn.

### 18.2. Không dùng một listener cho mọi mock như global tracing

Một listener trên mọi mock có thể biến suite thành hệ thống thu thập dữ liệu quá mức. Nếu cần distributed tracing production, dùng instrumentation trên HTTP client, database, message broker hoặc OpenTelemetry phù hợp; `InvocationListener` chỉ thấy **Mockito mock trong test**.

## 19. Đa luồng, callback và sự kiện đến đảo thứ tự

Nếu SUT chạy trên executor:

~~~java
CompletableFuture<Quote> result =
        service.quoteAsync("BOOK-1", 2);
~~~

listener có thể được gọi từ worker thread. Trong tình huống này, `CopyOnWriteArrayList` thích hợp hơn `ArrayList` dùng chung không đồng bộ **khi số sự kiện ít**, nhưng chỉ riêng việc list thread-safe **không chứng minh thao tác nghiệp vụ đã hoàn tất**.

Một test phải có completion signal:

~~~java
Quote actual = result.get(1, TimeUnit.SECONDS);

List<TraceEvent> observed =
        recorder.snapshot();

assertEquals(expected, actual);
~~~

`quoteAsync` chỉ là một **ví dụ giả định cho một SUT hỗ trợ async**; `QuoteService` ở mục 9 là lớp đồng bộ. Nếu không có future, cân nhắc latch, task handle hoặc executor có thể điều khiển. Không thêm `Thread.sleep` tùy ý rồi giả định event chắc chắn đã được ghi.

### 19.1. Snapshot list không tạo happens-before với mọi worker

Khi nhiều thread đồng thời gọi cùng mock, vị trí của hai event trong list phản ánh thứ tự **ghi vào list**, không nhất thiết là hợp đồng thứ tự nghiệp vụ. Một `CopyOnWriteArrayList` không tự điều khiển scheduler.

Nếu nhiệm vụ test là bảo vệ trình tự nghiệp vụ như “lưu đơn trước khi publish”, dùng cơ chế thiết kế phù hợp, `InOrder` khi các lời gọi thực sự tuần tự và thuộc hợp đồng, hoặc kiểm tra trạng thái/future. Đừng ép kết quả dựa vào timestamp và order của callback listener nếu không có synchronization rõ ràng.

### 19.2. Không thay stubbing khi mock vẫn đang được worker sử dụng

Cách đáng tin:

1. Tạo mock/recorder mới cho mỗi test.
2. Hoàn tất stubbing trước khi bắt đầu công việc.
3. Cho SUT chạy.
4. Đợi `Future`/`CompletionStage` hoặc latch đến điểm hoàn tất.
5. Sau đó snapshot event và verify.
6. Shutdown executor trong `finally`.

Tránh `reset(mock)`, re-stub, `clearInvocations` ngay khi các thread khác còn dùng mock. Những thao tác đó có thể làm test bị race dù listener đã dùng một collection thread-safe.

### 19.3. Callback listener không được tự gọi lại chính mock

Phản ví dụ:

~~~java
@Override
public void reportInvocation(MethodInvocationReport report) {
    // Sai ý tưởng: hỏi lại chính mock tại mỗi invocation.
    prices.priceFor("BOOK-1");
}
~~~

Nó có thể gây recursion không giới hạn và tăng số event ngoài dự kiến. Listener nên thu thập dữ liệu đơn giản rồi return ngay.

### 19.4. Không ném lỗi từ listener

Javadoc của `InvocationListener` lưu ý lỗi phát sinh trong callback listener có thể trở thành `MockitoException`. Nếu code chẩn đoán tự ném exception, test không còn kiểm tra SUT thuần túy.

Với một recorder phức tạp, xử lý lỗi nội bộ theo chính sách instrumentation, nhưng tránh nuốt lỗi cấu hình quan trọng một cách vô điều kiện. Ưu tiên thiết kế **đủ đơn giản để listener không cần I/O hoặc thao tác dễ lỗi**.

## 20. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Listener không thấy event | Mock SUT dùng không phải mock gắn listener | Kiểm tra constructor injection |
| Listener chỉ thấy event của setup | SUT không đi vào nhánh gọi mock | Assert input và logic, kiểm tra Act |
| `getMethod()` không biên dịch trên `getInvocation()` | Declared type là `DescribedInvocation` | Dùng `instanceof Invocation` |
| Số event nhiều hơn lời gọi nghiệp vụ | Cả Arrange/Verify có thể phát notification | Lấy baseline sau stub, snapshot trước verify |
| Listener ghi RETURNED, test vẫn ném lỗi | Exception phát sinh trong SUT hoặc mock khác | Assert throwable ở ranh giới tương ứng |
| Mock trả `null` nhưng listener không báo THREW | Return null không phải exception | Dùng `threwException()`, không suy đoán từ null |
| Source line trong log đổi khiến test fail | Assertion dựa format chẩn đoán | Không assert vị trí stub như business data |
| Listener làm test ném MockitoException | Listener tự ném lỗi | Bỏ I/O/logic nặng; không assert từ listener |
| Test chậm sau khi bật listener | Serialize toàn bộ DTO hoặc viết file/network | Ghi vài metadata đơn giản, giới hạn số event |
| CI log lộ dữ liệu nhạy cảm | In nguyên `Invocation.toString()` hoặc throwable message | Allowlist method, redaction hoặc bỏ payload |
| Một test nhận event của test khác | Dùng recorder static hoặc singleton | Recorder và mock mới mỗi test |
| Event bị thiếu/đảo thứ tự khi chạy song song | Không đồng bộ hoàn tất, shared state | Dùng future/latch và isolation |
| Mockito strict mode báo unused stubbing | Stub đặt ở nhánh không được gọi | Di chuyển stub vào test cần nó |
| Chẩn đoán nói mock thành công nhưng hệ thống thật lỗi | Listener chỉ quan sát mock | Thêm integration/contract test |
| Test over-verification sau khi thêm recorder | Dùng số event làm proxy cho mọi helper call | Chỉ giữ assertion có ý nghĩa nghiệp vụ |

### 20.1. Quy trình debug năm bước

**Bước 1 — Xác nhận mock ownership.** SUT có thực sự nhận instance được tạo bằng `withSettings().invocationListeners(...)` không?

**Bước 2 — Phân biệt Arrange và Act.** Stub có đúng kịch bản? Baseline đã được lấy sau stubbing chưa?

**Bước 3 — Kiểm tra bộ lọc.** Tên method có nằm trong allowlist? Có đang ghi đúng `Outcome` và `errorType` không?

**Bước 4 — Kiểm tra nghiệp vụ.** `Quote`, exception và audit có đúng không? Không coi event listener là bằng chứng duy nhất.

**Bước 5 — Kiểm tra concurrency.** Nếu async, đã đợi công việc hoàn tất? Có recorder hoặc mock nào được chia sẻ giữa test không?

Sau đó mới quyết định cần thêm instrumentation hay không; không bắt đầu bằng việc in mọi argument của mọi mock.

## 21. Bài tập thực hành

### Bài 1 — Tạo listener tối thiểu

Viết `SelectiveInvocationRecorder` thực hiện `InvocationListener`. Đăng ký bằng `withSettings().invocationListeners(recorder)` và ghi nhận một event từ `priceFor`.

### Bài 2 — Đọc đúng interface

Vì sao `report.getInvocation().getMethod()` không biên dịch? Dùng `instanceof Invocation call` để lấy `call.getMethod().getName()` một cách có kiểm tra type.

### Bài 3 — Giữ dữ liệu an toàn

Thiết kế record chỉ có `method`, `outcome` và `errorType`. Chỉ ra các thông tin như email, token, giá trị return, exception message và stack trace không nên lưu mặc định.

### Bài 4 — Stub thành công

Stub `priceFor("BOOK-1")` trả 50.00. Assert `Quote.total` bằng 100.00, verify audit, kiểm tra recorder nhận `RETURNED` cho pha Act.

### Bài 5 — Stub ném ngoại lệ

Stub `priceFor` ném `PriceLookupException`. Assert lỗi được truyền ra và audit không bị gọi; recorder ghi `THREW` với đúng loại lỗi.

### Bài 6 — Mock trả null, SUT ném lỗi

Stub trả `null`. Giải thích vì sao report vẫn có `RETURNED` nhưng `service.quote(...)` ném `IllegalStateException`. Viết test kiểm tra cả hai lớp.

### Bài 7 — Baseline đúng vị trí

Thử đếm toàn bộ event khi setup dùng `when(mock.method()).thenReturn(...)`. Sau đó sửa bằng baseline sau Arrange và snapshot trước Verify. Giải thích sự khác nhau.

### Bài 8 — ArgumentCaptor thay vì listener

Dùng `ArgumentCaptor<Quote>` để kiểm tra dữ liệu đã gửi tới audit. Vì sao captor phù hợp hơn listener để assert số tiền, SKU và quantity?

### Bài 9 — Chọn MockingDetails

Sau Act, gọi `Mockito.mockingDetails(prices).getInvocations()`. So sánh mục đích với `InvocationListener` và `verify`.

### Bài 10 — Cảnh báo printInvocations

Xem output `printInvocations()` ở một test local. Giải thích vì sao không được assert một đoạn text cố định chứa tên file hoặc số dòng trong source.

### Bài 11 — Mock chỉ quan sát một method

Giả sử `PriceGateway` còn có `refreshToken`. Giữ allowlist chỉ chứa `priceFor`. Viết test rằng callback listener không thu thập secrets từ `refreshToken`.

### Bài 12 — Listener gây lỗi

Trong một test khám phá riêng, tạo listener ném exception khi được gọi. Quan sát cách Mockito báo lỗi và giải thích vì sao nên chuyển điều kiện thất bại thành assertion trong test.

### Bài 13 — Giới hạn bộ nhớ

Mô tả recorder tối đa 100 event và một `droppedEvents` counter. Chọn giữ 100 event đầu, 100 event cuối hay sampling, theo mục tiêu debug.

### Bài 14 — Không chia sẻ recorder

Dùng một recorder static cho hai test và giải thích nguy cơ contamination. Sửa bằng fixture mới trong `@BeforeEach`, không dùng `reset(mock)` như giải pháp lâu dài.

### Bài 15 — Async với completion signal

Giả định SUT trả `CompletableFuture<Quote>` và gọi gateway trên executor. Đợi `future.get(timeout)` trước khi snapshot và verify; không dùng `Thread.sleep`. Giải thích vì sao thứ tự add event giữa các thread không phải thứ tự nghiệp vụ.

### Bài 16 — Khi nào nên xóa listener

Một test chỉ kiểm tra `verify(prices).priceFor("BOOK-1")`. Bỏ recorder và chỉ giữ assertion kết quả. Trình bày vì sao đây là cách giảm độ phức tạp mà không giảm phạm vi bảo vệ hợp đồng.

## 22. Checklist kết thúc bài

- [ ] Hiểu `InvocationListener` là hook quan sát invocation trên **mock được gắn listener**.
- [ ] Tạo mock bằng `mock(Type.class, withSettings().invocationListeners(listener))`.
- [ ] Không nhầm listener per-mock với global logger của mọi object.
- [ ] Biết `reportInvocation(MethodInvocationReport)` là điểm nhận notification.
- [ ] Hiểu `MethodInvocationReport.getInvocation()` trả `DescribedInvocation`.
- [ ] Dùng `Invocation` để đọc method metadata khi subtype phù hợp.
- [ ] Biết `getReturnedValue()` có thể null mà không phải exception.
- [ ] Phân biệt `threwException()` và exception do SUT ném **sau** lời gọi mock.
- [ ] Không assert format hoặc source line của `getLocationOfStubbing()`.
- [ ] Chọn allowlist method có ý nghĩa trước khi ghi event.
- [ ] Không ghi arguments, token, PII, returned object hoặc throwable message mặc định.
- [ ] Giữ listener nhẹ, không gọi I/O hoặc gọi ngược chính mock.
- [ ] Biết exception từ listener có thể khiến Mockito báo lỗi.
- [ ] Tạo recorder và mock mới cho từng test.
- [ ] Tách event của Arrange và Act bằng baseline.
- [ ] Snapshot trước verification khi test cần đếm event của pha Act.
- [ ] Không dùng listener thay `assertEquals`, `assertThrows` hoặc `verify`.
- [ ] Dùng `ArgumentCaptor` khi cần assert payload.
- [ ] Biết lúc nào `MockingDetails` hoặc `verboseLogging` đủ cho debug.
- [ ] Giữ `STRICT_STUBS` để phát hiện unused hoặc mismatch stub.
- [ ] Không dùng `reset` để che shared state trong test.
- [ ] Với async, đợi completion signal rồi mới snapshot và verify.
- [ ] Hiểu listener không chứng minh HTTP thật, DB commit hay broker delivery.
- [ ] Có thể quyết định **không dùng listener** khi test đơn giản.

## 23. Tóm tắt ứng dụng

`InvocationListener` là một cơ chế **chẩn đoán nâng cao** của Mockito. Nó có ích khi bạn cần quan sát có chọn lọc điều gì xảy ra trong một lời gọi mock, ví dụ phân biệt **mock đã trả về** hay **mock đã ném lỗi**, mà không ghi lại toàn bộ payload.

Quy trình thực hành:

1. Đặt câu hỏi chẩn đoán cụ thể.
2. Chọn một mock và allowlist method cần quan sát.
3. Tạo listener local mới theo vòng đời test.
4. Ghi metadata nhỏ, bất biến và không nhạy cảm.
5. Gắn listener qua `withSettings().invocationListeners(...)`.
6. Stub đúng kịch bản; lấy baseline sau Arrange.
7. Gọi **SUT thật**, assert kết quả/exception.
8. Snapshot event trong pha Act, rồi verify các tác động nghiệp vụ.
9. Khi lỗi đã hiểu rõ, cân nhắc gỡ instrumentation.

**Ghi nhớ:** `InvocationListener` **quan sát**, không phải công cụ quyết định test pass/fail. Chẩn đoán có chọn lọc nghĩa là thu đúng ít thông tin cần thiết, đúng mock, đúng pha, không biến bộ test thành hệ thống logging ồn ào. Giá trị của unit test vẫn đến từ việc **stub vừa đủ, chạy SUT thật, assert hành vi công khai và verify tương tác có ý nghĩa**.





