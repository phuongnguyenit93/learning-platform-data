# Cú pháp `when–thenReturn` và phạm vi áp dụng

Khi một unit test Java cần quyết định một cộng tác viên sẽ trả về gì, Mockito cung cấp cú pháp quen thuộc:

~~~java
when(mock.method(arguments)).thenReturn(value);
~~~

Dòng này **cấu hình hành vi trả về cho một lời gọi cụ thể trên mock**, để đơn vị đang được kiểm thử (*system under test* — SUT) chạy qua kịch bản mong muốn. Nó không tự thực thi logic nghiệp vụ của SUT, không xác nhận mock đã được gọi và không thay thế bài test dành cho adapter HTTP hay database thật.

Trong chương **Khai báo giá trị trả về**, ta sẽ hiểu cách `when(...).thenReturn(...)` hoạt động, kiểu dữ liệu và đối số được so khớp ra sao, khi nào nên stub và khi nào không, cũng như các trường hợp phải chọn API khác. Ví dụ dùng Java 17+, JUnit Jupiter và Mockito, tập trung vào unit test dễ đọc, ít vỡ khi refactor.

## 1. Stubbing trong cấu trúc Arrange – Act – Assert

Đặt `when(...).thenReturn(...)` ở phần **Arrange**: chuẩn bị điều kiện mà SUT sẽ gặp. Sau đó **Act** gọi phương thức thật của SUT; **Assert** kiểm tra kết quả hoặc tác động nghiệp vụ.

~~~mermaid
flowchart LR
    A["Arrange<br/>mock, when(...).thenReturn(...)"] --> B["Act<br/>gọi phương thức trên SUT thật"]
    B --> C["SUT gọi mock<br/>đúng phương thức + đối số"]
    C --> D["Mockito trả giá trị đã stub"]
    D --> E["Assert<br/>kết quả hoặc tương tác cần thiết"]
~~~

Ví dụ ngắn:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

StockGateway stock = mock(StockGateway.class);
when(stock.available("SKU-42")).thenReturn(8);

int quantity = stock.available("SKU-42"); // 8
~~~

Ở đây:

- `mock(StockGateway.class)` tạo test double cho cổng tồn kho.
- `when(stock.available("SKU-42"))` mô tả **lời gọi được chặn**. Trong một mock thông thường, nó không truy cập tồn kho thật.
- `thenReturn(8)` cho biết giá trị Mockito trả về khi lời gọi tương ứng xuất hiện.
- `quantity == 8` chỉ cho thấy mock đã được cấu hình; **bằng chứng nghiệp vụ** phải đến từ việc gọi service thật và kiểm tra kết quả của service.

Theo cách phân loại test double, khi chỉ dùng `thenReturn` để cung cấp câu trả lời định sẵn, một đối tượng Mockito `@Mock` đang đóng vai trò **stub**.

## 2. Ví dụ đầy đủ: stub hai phụ thuộc trực tiếp của service

Giả sử hệ thống tính báo giá bằng cách lấy số lượng còn trong kho và đơn giá. Ta muốn kiểm tra nhánh “đủ hàng” và “hết hàng” mà không gọi API tồn kho hoặc cơ sở dữ liệu giá.

~~~java
// Các kiểu minh họa ở cùng package; mỗi public top-level
// type trong dự án thật nên nằm trong file Java riêng.
import java.math.BigDecimal;
import java.util.Objects;

interface StockGateway {
    int available(String sku);
}

interface PriceGateway {
    BigDecimal unitPrice(String sku);
}

enum QuoteStatus {
    AVAILABLE,
    OUT_OF_STOCK
}

record Quote(QuoteStatus status, BigDecimal total) {}

final class QuoteService {
    private final StockGateway stock;
    private final PriceGateway prices;

    QuoteService(StockGateway stock, PriceGateway prices) {
        this.stock = Objects.requireNonNull(stock);
        this.prices = Objects.requireNonNull(prices);
    }

    Quote quote(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (stock.available(sku) < quantity) {
            return new Quote(QuoteStatus.OUT_OF_STOCK, BigDecimal.ZERO);
        }
        BigDecimal total = prices.unitPrice(sku)
            .multiply(BigDecimal.valueOf(quantity));
        return new Quote(QuoteStatus.AVAILABLE, total);
    }
}
~~~

Service thật chỉ dùng hai interface `StockGateway` và `PriceGateway`. Mock ở **ranh giới trực tiếp** này làm cho unit test không phải khởi tạo client HTTP hay repository thực tế.

### Unit test với JUnit Jupiter và MockitoExtension

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock StockGateway stock;
    @Mock PriceGateway prices;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(stock, prices);
    }

    @Test
    void duHangThiNhanDuocTongGia() {
        // Arrange: mock trả về giá trị đúng cho SKU được xét.
        when(stock.available("SKU-42")).thenReturn(8);
        when(prices.unitPrice("SKU-42"))
            .thenReturn(new BigDecimal("125000"));

        // Act: gọi logic thật của service.
        Quote actual = service.quote("SKU-42", 2);

        // Assert: so sánh kết quả công khai.
        assertEquals(
            new Quote(QuoteStatus.AVAILABLE, new BigDecimal("250000")),
            actual
        );
    }

    @Test
    void hetHangThiKhongCanLayDonGia() {
        when(stock.available("SKU-42")).thenReturn(1);

        Quote actual = service.quote("SKU-42", 2);

        assertEquals(
            new Quote(QuoteStatus.OUT_OF_STOCK, BigDecimal.ZERO),
            actual
        );
        verifyNoInteractions(prices);
    }

    @Test
    void soLuongKhongHopLeBiChanTruocKhiGoiCongTacVien() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("SKU-42", 0)
        );
        verifyNoInteractions(stock, prices);
    }
}
~~~

Ở bài test thứ nhất, hai lần stub mô tả một trạng thái hệ thống cụ thể: còn 8 sản phẩm, đơn giá 125.000; do đó báo giá 2 sản phẩm phải là 250.000. Phần kiểm thử chính là lời gọi `service.quote(...)` và `assertEquals(...)`.

Ở bài test thứ hai, không cấu hình `prices.unitPrice(...)` vì **nhánh hết hàng không được gọi cổng giá**; `verifyNoInteractions(prices)` giúp bảo vệ quy tắc đó. Ở bài test thứ ba, không stub gì cả vì số lượng không hợp lệ phải bị chặn trước mọi lời gọi ra ngoài. MockitoExtension thường kiểm tra stubbing không cần thiết; chỉ cấu hình các phản hồi mà kịch bản thật sự sử dụng giúp tránh `UnnecessaryStubbingException`.

## 3. Giải phẫu cú pháp `when(mock.method(args)).thenReturn(value)`

~~~java
when(stock.available("SKU-42")).thenReturn(8);
~~~

| Thành phần | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `stock` | Đối tượng Mockito mock được SUT sử dụng. | Stub thuộc đúng **instance mock này**, không áp dụng lên mock khác dù cùng kiểu. |
| `available(...)` | Method có giá trị trả về. | `thenReturn` chỉ phù hợp với phương thức **không trả `void`**. |
| `"SKU-42"` | Đối số xác định lời gọi cần khớp. | `available("SKU-99")` không tự nhận cùng giá trị stub. |
| `when(...)` | Đánh dấu lời gọi mock để cấu hình. | Không dùng để chứng minh SUT đã chạy. |
| `thenReturn(8)` | Giá trị trả về khi lời gọi khớp. | Kiểu giá trị phải tương thích với kiểu trả về, ở đây là `int`. |

Cú pháp chỉ có tác dụng khi lời gọi được cấu hình xuất hiện trên **đúng mock** và khớp **method + đối số**. Đặt tên biến khác hoặc tạo mock mới không tự sao chép stubbing.

### Kiểu trả về phải phù hợp

Với method trả kiểu nguyên thủy, truyền giá trị tương ứng:

~~~java
when(stock.available("SKU-42")).thenReturn(8); // int
~~~

Với kiểu tham chiếu, truyền đối tượng đúng kiểu:

~~~java
when(prices.unitPrice("SKU-42"))
    .thenReturn(new BigDecimal("125000")); // BigDecimal
~~~

Mockito sử dụng kiểu generic của `OngoingStubbing<T>` và một số kiểm tra khi chạy để bảo vệ tính tương thích. Ví dụ `thenReturn("eight")` không phù hợp với method trả `int` và thường bị compiler từ chối.

Với `BigDecimal`, nên dùng constructor chuỗi (ví dụ `new BigDecimal("0.10")`) để tránh sai số nhị phân của `double` khi tạo số thập phân.

### `thenReturn(null)` và kết quả không có dữ liệu

Với method trả kiểu tham chiếu có hợp đồng cho phép `null`, có thể stub `null`:

~~~java
interface CustomerLookup {
    Customer findById(String id);
}

record Customer(String id) {}

CustomerLookup customers = org.mockito.Mockito.mock(
    CustomerLookup.class
);
when(customers.findById("missing")).thenReturn(null);
~~~

Tuy nhiên, nếu API dùng `Optional<Customer>` thì hãy trả về `Optional.empty()`, không biến `Optional` thành `null`:

~~~java
interface OptionalCustomerLookup {
    java.util.Optional<Customer> findById(String id);
}

OptionalCustomerLookup customers = org.mockito.Mockito.mock(
    OptionalCustomerLookup.class
);
when(customers.findById("missing"))
    .thenReturn(java.util.Optional.empty());
~~~

Với method trả `int` hoặc `boolean`, `null` không phải giá trị hợp lệ của primitive. Đối với kết quả bất đồng bộ như `CompletableFuture<Quote>`, giá trị trả về của mock cần là **đối tượng future** phù hợp, chẳng hạn `CompletableFuture.completedFuture(quote)`, chứ không phải một `Quote` trần.

## 4. Phạm vi áp dụng của một stub: mock, method và đối số

Xem ba lời gọi sau:

~~~java
StockGateway stockA = org.mockito.Mockito.mock(StockGateway.class);
StockGateway stockB = org.mockito.Mockito.mock(StockGateway.class);

when(stockA.available("SKU-A")).thenReturn(5);

int first  = stockA.available("SKU-A"); // 5: khớp stub
int second = stockA.available("SKU-B"); // 0: giá trị mặc định cho int
int third  = stockB.available("SKU-A"); // 0: mock khác
~~~

Cả `second` và `third` trả `0` theo câu trả lời mặc định thường dùng của Mockito đối với `int` chưa stub. Kết quả đó không được coi là tồn kho thật và **không chứng minh** service đã đi đúng nhánh nghiệp vụ. Khi kết quả mặc định tình cờ trùng tình huống test, hãy cân nhắc stub tường minh để mục đích rõ ràng.

### Match đối số theo giá trị

Mockito thường dùng quy tắc so khớp tương đương `equals(...)` cho đối số truyền trực tiếp. Vì vậy:

~~~java
when(stockA.available("SKU-A")).thenReturn(5);
~~~

chỉ stub các lời gọi tương ứng với SKU có giá trị `"SKU-A"`.

Với một đối tượng domain, cách so khớp mặc định phụ thuộc vào `equals` của đối tượng đó; `record` thường hữu ích vì có `equals` theo các thành phần dữ liệu. Với kiểu không định nghĩa `equals` theo giá trị, đừng giả định hai instance khác nhau nhưng có dữ liệu giống nhau sẽ được coi là khớp.

### Mở rộng phạm vi bằng argument matcher

Nếu test cần một phản hồi cho tất cả SKU **không null**:

~~~java
import static org.mockito.ArgumentMatchers.anyString;

when(stockA.available(anyString())).thenReturn(5);
~~~

`anyString()` là matcher của Mockito cho tham số kiểu `String` không null. Nếu một kịch bản cần xử lý `null`, hãy thể hiện nó bằng matcher phù hợp như `isNull()` hoặc `nullable(String.class)`, đồng thời cân nhắc API có cho phép SKU null hay không.

Khi một method có nhiều tham số và **một tham số đã dùng matcher**, tất cả tham số của cùng lời gọi Mockito phải dùng matcher:

~~~java
interface ReservationPort {
    boolean reserve(String sku, int quantity);
}

ReservationPort reservation = org.mockito.Mockito.mock(
    ReservationPort.class
);

// ĐÚNG: cả hai tham số đều dùng matcher.
when(reservation.reserve(
    org.mockito.ArgumentMatchers.eq("SKU-A"),
    org.mockito.ArgumentMatchers.anyInt()
)).thenReturn(true);
~~~

Ví dụ sau **cố ý sai**:

~~~java
// Sai: trộn matcher với giá trị literal trong cùng lời gọi.
// when(reservation.reserve(anyString(), 2)).thenReturn(true);
~~~

Để diễn đạt chính xác một SKU và một số lượng, dùng `eq("SKU-A")` và `eq(2)`, hoặc chỉ dùng hai đối số literal nếu không cần matcher.

**Nguyên tắc:** matcher là công cụ xác định những lời gọi nào nhận giá trị stub, không tự động kiểm tra rằng SUT đã gọi cộng tác viên. Phần kiểm chứng là assertion hoặc `verify(...)` khi tương tác thuộc hợp đồng.

## 5. Một method có nhiều kết quả qua các lần gọi

Mockito cho phép trả về các giá trị theo thứ tự:

~~~java
interface JobGateway {
    String status(String jobId);
}

JobGateway jobs = org.mockito.Mockito.mock(JobGateway.class);

when(jobs.status("job-7"))
    .thenReturn("QUEUED", "RUNNING", "DONE");

System.out.println(jobs.status("job-7")); // QUEUED
System.out.println(jobs.status("job-7")); // RUNNING
System.out.println(jobs.status("job-7")); // DONE
System.out.println(jobs.status("job-7")); // DONE
~~~

Nếu cấu hình `thenReturn(v1, v2, v3)`, các lời gọi **khớp cùng stub** lần lượt nhận `v1`, `v2`, `v3`; khi các giá trị đã dùng hết, Mockito tiếp tục trả **giá trị cuối cùng**. Tính chất này hữu ích khi unit test thật sự kiểm tra cơ chế polling/retry có thứ tự.

Tuy nhiên, đừng dùng một chuỗi dài giá trị trả về chỉ để giả lập nhiều bước nội bộ không được yêu cầu. Nếu refactor làm thay đổi số lần gọi nhưng hành vi nghiệp vụ vẫn đúng, test phụ thuộc vào chuỗi stubbing có thể vỡ. Với kịch bản stateful phức tạp, một **fake** đơn giản hoặc `thenAnswer(...)` có thể diễn đạt quy tắc rõ hơn.

### Cấu hình chồng lấn

Nếu có hai stub cho cùng method mà vùng đối số khớp nhau, stub được khai báo sau thường có ưu tiên khi khớp. Ví dụ:

~~~java
when(stockA.available(anyString())).thenReturn(10);
when(stockA.available("SKU-A")).thenReturn(3);
~~~

Lời gọi `stockA.available("SKU-A")` sẽ nhận `3` trong thiết lập thông thường; `stockA.available("SKU-B")` nhận `10`. Những stub rộng rồi ghi đè cụ thể có thể gây khó đọc và tạo stubbing thừa trong chế độ strictness. Hãy ưu tiên kịch bản **ít stub, điều kiện rõ**, thay vì phụ thuộc nhiều tầng ưu tiên.

## 6. `when–thenReturn` có phạm vi đến đâu?

Cú pháp này phù hợp nhất cho **lời gọi phương thức có giá trị trả về trên mock hoặc spy Mockito** và test cần điều khiển đầu ra của cộng tác viên.

| Tình huống | Có dùng trực tiếp `when(...).thenReturn(...)`? | Cách làm phù hợp |
| --- | --- | --- |
| Method trả `boolean`, `int`, `String`, `BigDecimal` | **Có** | Trả đúng giá trị theo hợp đồng. |
| Method trả `Optional<T>` | **Có** | Trả `Optional.of(...)` hoặc `Optional.empty()`. |
| Method trả `CompletableFuture<T>` | **Có** | Trả một future phù hợp, không trả `T` trực tiếp. |
| Method trả `void` | **Không** | Dùng `doNothing()`, `doThrow(...)`, `doAnswer(...)` khi cần; `verify(...)` nếu muốn kiểm tra tương tác. |
| Muốn cộng tác viên ném exception | `thenReturn` không biểu diễn lỗi | Dùng `thenThrow(...)` hoặc các biến thể `doThrow(...)` thích hợp. |
| Spy cần stub method mà không chạy code thật lúc cấu hình | **Không nên dùng dạng này** | Ưu tiên `doReturn(value).when(spy).method(...)`. |
| Method static hoặc constructor | Không dùng cú pháp instance mock trực tiếp | Xem xét seam/injection; Mockito có API scoped cho mock static/construction khi thật sự cần. |
| Method trên đối tượng thật không phải Mockito mock | **Không** | Tạo test double ở ranh giới hoặc dùng đối tượng thật và kiểm tra hành vi. |

### Method `void` không có gì để `thenReturn`

~~~java
interface AuditSink {
    void record(String event);
}
~~~

Không thể viết `when(audit.record("created")).thenReturn(...)` vì biểu thức gọi method `void` không tạo ra giá trị để truyền cho `when`.

Để stub một method void trên mock thường, nhiều trường hợp **không cần cấu hình** vì mock mặc định không thực hiện tác động thật. Nếu muốn thể hiện ngoại lệ:

~~~java
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

AuditSink audit = mock(AuditSink.class);
doThrow(new IllegalStateException("Sink unavailable"))
    .when(audit).record("created");
~~~

Nếu muốn kiểm tra method đã được gọi, dùng `verify(audit).record("created")` sau khi chạy SUT thật. Đây là mục tiêu khác với cấu hình kết quả trả về.

### Cẩn thận với spy và phương thức thật

Spy giữ khả năng chạy phương thức thật. Khi dùng:

~~~java
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

java.util.List<String> listSpy =
    spy(new java.util.ArrayList<String>());

// Đừng chạy dòng này; get(0) sẽ được thực thi ngay lúc stubbing
// và có thể ném IndexOutOfBoundsException.
// when(listSpy.get(0)).thenReturn("A");
~~~

Vì `when(listSpy.get(0))` đánh giá lời gọi `get(0)` ngay trong quá trình thiết lập, nó có thể chạy code thật trước khi Mockito gắn câu trả lời. Dạng an toàn hơn trong trường hợp cần chặn hành vi thật lúc cấu hình:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn("A").when(listSpy).get(0);
System.out.println(listSpy.get(0)); // A
~~~

Không có nghĩa `doReturn` tốt hơn cho mọi mock. Với mock bình thường, `when(...).thenReturn(...)` thường dễ đọc và được compiler hỗ trợ kiểu tốt hơn. Với spy, việc giữ method thật có thể tạo tác dụng ngoài; ưu tiên truyền phụ thuộc qua constructor nếu có thể.

## 7. Thời điểm stub và vòng đời của mock

Với `MockitoExtension` và JUnit Jupiter, mock field `@Mock` được tạo cho test, nên đặt stubbing ở **bài test cụ thể** giúp tránh rò rỉ giả định từ test này sang test khác.

~~~java
@ExtendWith(MockitoExtension.class)
class MinimalTest {
    @Mock StockGateway stock;

    @Test
    void scenario() {
        when(stock.available("SKU-A")).thenReturn(2);
        // Gọi SUT ở đây rồi assert kết quả.
    }
}
~~~

Ví dụ trên chỉ minh họa **vị trí** đặt stubbing; nếu chạy như một bài test hoàn chỉnh với strict stubbing mà không gọi mock, stub sẽ bị coi là không sử dụng. Đối với bài test thực tế, phải có bước gọi SUT dùng stub hoặc xóa stub thừa.

- **Stub không áp dụng toàn hệ thống:** chỉ gắn với instance mock được cấu hình; một mock mới hoặc một test khác không tự kế thừa quy tắc cũ.
- **Mockito không biết mục tiêu test:** `when(...)` không phải assertion; test có thể xanh giả nếu chỉ gọi method mock rồi so sánh với giá trị đã tự cấu hình.
- **Không dùng setup chung quá nhiều:** stub trong `@BeforeEach` không liên quan đến mọi test có thể làm `MockitoExtension` phát hiện `UnnecessaryStubbingException`.
- **Không dùng `lenient()` theo thói quen:** chế độ lenient có thể che giấu cấu hình sai hoặc stub không được gọi. Ưu tiên dọn stub và phân chia test rõ trước.
- **Không reset mock liên tục:** tạo mới theo vòng đời test thường rõ ràng hơn `Mockito.reset(mock)` khi cần cô lập kịch bản.

### Kiểm tra SUT nhận đúng mock

Một lỗi khó thấy là tạo hai mock cùng interface, nhưng stub mock thứ nhất và truyền mock thứ hai vào service:

~~~java
StockGateway configured = org.mockito.Mockito.mock(StockGateway.class);
StockGateway injected = org.mockito.Mockito.mock(StockGateway.class);

when(configured.available("SKU-A")).thenReturn(10);

// SUT nhận "injected", nên không được hưởng stub của "configured".
QuoteService service = new QuoteService(
    injected,
    org.mockito.Mockito.mock(PriceGateway.class)
);
~~~

Nếu `service.quote("SKU-A", 1)` trả hết hàng, nguyên nhân không phải stubbing thất bại: **stub nằm trên đối tượng khác**. Dùng tên biến mô tả và constructor injection rõ ràng để tránh lỗi này.

## 8. Cách đọc lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể gặp | Hướng xử lý |
| --- | --- | --- |
| Kết quả mock trả `0`/`false`/`null` ngoài dự kiến | Chưa stub, sai đối số hoặc dùng sai mock instance | So lại method, matcher và mock được truyền vào SUT. |
| `WrongTypeOfReturnValue` | Giá trị trong `thenReturn(...)` không tương thích kiểu trả về | Kiểm tra chữ ký method và loại dữ liệu; tránh ép kiểu không an toàn. |
| `MissingMethodInvocationException` | `when(...)` không nhận lời gọi hợp lệ trên Mockito mock | Kiểm tra đối tượng có thật sự là mock/spy, method có thể mock được hay không. |
| `InvalidUseOfMatchersException` | Trộn giá trị literal với matcher trong cùng lời gọi | Dùng matcher cho toàn bộ đối số của lời gọi đó. |
| `UnnecessaryStubbingException` | Stub được cấu hình nhưng test không đi qua lời gọi đó | Xóa stub thừa hoặc đặt vào đúng test dùng nó. |
| `PotentialStubbingProblem` (strict stubbing) | Lời gọi thực tế có đối số khác với stub trong một tình huống nghi ngờ sai cấu hình | Kiểm tra đầu vào thực tế, giá trị matcher và liệu stub được dùng đúng kịch bản. |
| Spy ném lỗi ngay trong dòng `when(...)` | Lời gọi thật đã chạy khi cấu hình | Chọn `doReturn(...).when(spy)...` hoặc thay spy bằng mock/interface. |
| Test pass nhưng adapter HTTP/SQL sai | Mockito đã thay adapter, không có request hoặc query thật | Viết integration/contract test cho adapter bên ngoài ranh giới unit test. |

Không phải mọi thông báo “không khớp stub” đều là lỗi thư viện. Thường đó là bằng chứng rằng **SUT gọi đối số khác dự kiến** hoặc test đã cấu hình nhầm cộng tác viên; hãy kiểm tra kịch bản trước khi nới lỏng matcher.

## 9. Những thói quen giúp bài test ít vỡ khi refactor

**Stub đúng mức cần thiết.** Nếu test về số lượng không hợp lệ, không cần stub tồn kho hay đơn giá. Nếu test về tồn kho hết, không cần stub cổng lấy giá. Mỗi stub nên thể hiện một điều kiện có ý nghĩa trong kịch bản.

**Ưu tiên đầu ra công khai.** Sau khi gọi SUT thật, `assertEquals(...)` trên báo giá là bằng chứng trung tâm. Chỉ dùng `verify(...)` cho tương tác là hợp đồng (chẳng hạn “không gửi thông báo khi giao dịch thất bại”), tránh xác minh mọi lời gọi nội bộ.

**Tránh matcher quá rộng.** `anyString()` có thể khiến test bỏ sót lỗi truyền nhầm SKU. Dùng literal hoặc `eq("SKU-A")` khi SKU cụ thể quan trọng đối với yêu cầu.

**Không biến mock thành hệ thống giả lớn.** Nếu cần tồn kho tự thay đổi qua nhiều thao tác, một fake trong bộ nhớ có trạng thái có thể rõ hơn hàng loạt `thenReturn(...)` theo số lần gọi.

**Giữ logic thuần chạy thật.** Các class domain, record và phép tính tiền không gây I/O thường không cần mock. Mock tập trung ở cổng tác động ngoài giúp unit test phản ánh hành vi thay vì cấu trúc code.

## 10. Bài tập tự kiểm tra

Một `ReservationService` nhận `SeatGateway` có method:

~~~java
interface SeatGateway {
    int freeSeats(String eventId);
}
~~~

Service yêu cầu đặt **3 ghế**, kiểm tra đủ số ghế rồi mới tạo đặt chỗ.

1. Viết một câu `when–thenReturn` cho event `"EVT-9"` còn `5` ghế.
2. Viết một câu khác cho `"EVT-10"` không còn ghế. Dùng câu nào để test nhánh hết chỗ?
3. Nếu `SeatGateway` còn method `void reserve(String eventId, int seats)`, có thể dùng `thenReturn` cho method đó không?
4. Nếu test stub `freeSeats("EVT-9")` nhưng SUT gọi `freeSeats("EVT-8")`, chuyện gì xảy ra khi không có stub khác?
5. Khi một service chỉ cần kiểm tra kết quả trả về của `reserve(...)`, có nhất thiết `verify` mọi lần đọc tồn kho không?

**Gợi ý đáp án:**

~~~java
when(seats.freeSeats("EVT-9")).thenReturn(5);
when(seats.freeSeats("EVT-10")).thenReturn(0);
~~~

Câu thứ hai tạo trạng thái không còn chỗ cho event `"EVT-10"`. Method `void` không dùng `thenReturn`; nếu cần kiểm tra thao tác giữ chỗ, có thể `verify(...)` sau khi chạy SUT, hoặc dùng `doThrow/doAnswer` khi muốn điều khiển hành vi đặc biệt của method void. Lời gọi với `"EVT-8"` không khớp hai stub trên và với `int` thường nhận giá trị mặc định `0`; vì thế hãy xác nhận SUT được truyền đúng event ID. Không cần `verify` mọi lần đọc nếu đầu ra và tương tác nghiệp vụ quan trọng đã được kiểm tra đầy đủ.

## 11. Checklist trước khi thêm `when–thenReturn`

- Đối tượng bên trong `when(...)` có phải **Mockito mock** (hoặc spy được dùng có chủ đích) mà SUT nhận?
- Method được stub có **giá trị trả về**, và `thenReturn(...)` có đúng kiểu không?
- Đối số cụ thể hoặc matcher có khớp **điều kiện test** không?
- Nếu dùng nhiều matcher trong một lời gọi, đã tránh trộn matcher với literal chưa?
- Stub có thực sự được sử dụng trên nhánh test hiện tại không?
- Với spy hoặc method void, có cần chuyển sang API `doReturn/doThrow/doAnswer` không?
- Có bước **gọi SUT thật** và **assert** kết quả, thay vì chỉ kiểm tra mock tự trả giá trị mình đã cấp?
- Những tương tác được `verify` có phải hợp đồng nghiệp vụ đủ quan trọng để bảo vệ trước refactor?

**Ghi nhớ:** `when(mock.method(args)).thenReturn(value)` định nghĩa **lời gọi nào trên mock sẽ trả giá trị gì**. Phạm vi của nó gắn với mock instance, chữ ký method và đối số khớp; không biến mock thành triển khai thật, không áp dụng cho `void` và cần cẩn trọng với spy. Đặt stub rõ ràng trong Arrange, chạy SUT thật ở Act và kiểm tra kết quả ở Assert là nền tảng để Mockito phục vụ những unit test Java đáng tin cậy, dễ đọc và ít vỡ khi thay đổi thiết kế nội bộ.

