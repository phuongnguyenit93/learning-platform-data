# Chạy song song và cô lập mock theo từng test

## 1. Vì sao test xanh khi chạy riêng nhưng đỏ khi chạy cả suite?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta thực hành dùng test double, Mockito và JUnit Jupiter để cô lập phụ thuộc khi kiểm thử Java. Một lỗi đáng chú ý là test chạy riêng luôn xanh nhưng chạy trong cả suite hoặc bật thực thi song song thì thỉnh thoảng thất bại:

- Test A stub gateway trả kết quả cho đơn A nhưng lại nhìn thấy invocation từ đơn B.
- Test B báo `TooManyActualInvocations` hoặc `Wanted but not invoked` mà chạy lại thì xanh.
- Một danh sách được dùng làm fake repository còn dữ liệu từ test trước.
- Một task bất đồng bộ vẫn chạy khi test đã kết thúc, rồi ghi vào mock hoặc file mà test khác đang dùng.

Đây thường là **flaky test** do chia sẻ trạng thái hoặc thiếu đồng bộ hóa. Mockito không tự biến mọi biến `static`, singleton hay tài nguyên dùng chung thành an toàn khi chạy song song. JUnit cũng không tự chờ một công việc bất đồng bộ nếu code kiểm thử không cung cấp tín hiệu hoàn tất.

Bài học của chương **Kết hợp JUnit** tập trung vào ba nguyên tắc:

1. **Mỗi test sở hữu fixture và mock của nó.** Không cho hai test vô tình cùng stub, reset hoặc verify một mock.
2. **Song song được bật có chủ đích.** Hiểu `@TestInstance`, `@Execution`, cấu hình `junit-platform.properties` và cách điều phối tài nguyên chung.
3. **Async cần đồng bộ đúng mốc.** Chờ task hoàn tất trước khi assert/verify; không dựa vào `Thread.sleep` như một công cụ bảo đảm đúng đắn.

Sau bài này, bạn sẽ biết cách dùng `MockitoExtension`, tạo dữ liệu test độc lập, tránh shared state, phân biệt khả năng quan sát của `verify` với tác dụng phụ thật và thiết kế test bền vững khi refactor. Ví dụ dùng **Java 17, JUnit Jupiter và Mockito**; không cần database, Spring context hay broker thật.

## 2. Hai hiện tượng có tên giống nhau nhưng khác nguyên nhân

### Nhiều phương thức @Test chạy đồng thời

JUnit có thể phân công các phương thức kiểm thử cho nhiều worker thread. Nếu hai phương thức cùng truy cập `static PaymentGateway gateway` hoặc một `HashMap` chia sẻ, lịch thực thi có thể xen kẽ. Stub hoặc lịch sử invocation của test này ảnh hưởng test khác.

### Một test tự chạy code bất đồng bộ

Ngay cả khi JUnit chạy tuần tự, code dưới test có thể gọi `CompletableFuture.runAsync(...)` hoặc lên lịch task qua `Executor`. Phương thức service có thể trả về **trước khi** task gọi mock. Nếu test verify ngay, kết quả phụ thuộc tốc độ scheduler.

~~~java
service.sendAsync(email);

// Nguy cơ: task chưa gọi đến receipts.send(...).
verify(receipts).send(email);
~~~

Hai nhóm lỗi cần giải pháp khác nhau: **tách fixture cho các test song song** và **chờ completion của code async**.

~~~mermaid
flowchart TD
    A["Test chập chờn"] --> B{"Nguồn đồng thời?"}
    B -->|JUnit chạy nhiều test| C["Tách mocks, fakes, static/global state"]
    B -->|Một test có async| D["Await Future/CompletionStage hoặc tín hiệu hoàn tất"]
    C --> E["ResourceLock khi phải dùng tài nguyên chung"]
    D --> F["Verify sau khi task đã hoàn tất"]
    E --> G["Test độc lập và có assertion đúng hợp đồng"]
    F --> G
~~~

Một test có fixture riêng vẫn có thể verify async quá sớm. Một test chỉ chạy đồng bộ vẫn có thể bị ảnh hưởng bởi file, timezone hoặc cache toàn cục.

## 3. Mặc định JUnit Jupiter: một instance cho mỗi test

JUnit Jupiter dùng `TestInstance.Lifecycle.PER_METHOD` theo mặc định, trừ khi bị thay đổi bởi annotation hoặc cấu hình. Với vòng đời này, các phương thức `@Test` được chạy trên **những instance test class khác nhau**.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class CounterLifecycleTest {
    private int counter = 0;

    @Test
    void first() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void second() {
        counter++;
        assertEquals(1, counter);
    }
}
~~~

Annotation `@TestInstance(PER_METHOD)` được ghi rõ để dạy khái niệm, nhưng không bắt buộc nếu dự án vẫn dùng mặc định. Khi mỗi test bắt đầu, instance mới có `counter = 0`. Việc hai test chạy theo thứ tự nào không còn ảnh hưởng kết quả.

**Giới hạn:** PER_METHOD cô lập **instance field**, không làm mới `static` field, singleton, system property, file ở một đường dẫn cố định hoặc database dùng chung. Nếu một fake cache được tạo trong một singleton, tất cả test vẫn có thể nhìn thấy state của nó.

### @BeforeEach không tự biến tài nguyên static thành riêng biệt

`@BeforeEach` chạy trước từng test method, thích hợp để tạo service thật và fixture. Nhưng nếu `@BeforeEach` gán lại một mock static cho cả class, hai phương thức chạy song song vẫn có thể ghi đè nhau. Cấu trúc đối tượng là quan trọng hơn vị trí annotation.

## 4. MockitoExtension và @Mock theo vòng đời test

Với JUnit Jupiter, dùng `MockitoExtension` để tích hợp Mockito:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(gateway, receipts);
    }
}
~~~

Trong vòng đời `PER_METHOD`, mỗi test nhận test instance và các field mock riêng; extension khởi tạo mock trước khi code `@BeforeEach` cần dùng chúng. Vì vậy, test A có thể stub `gateway` trả thanh toán thành công, trong khi test B stub `gateway` trả thanh toán bị từ chối mà không dùng chung lịch sử lời gọi.

### Có cần reset trong @BeforeEach không?

**Không**, nếu test đã có mock mới đúng vòng đời:

~~~java
@BeforeEach
void setUp() {
    // Không cần reset(gateway, receipts).
    service = new CheckoutService(gateway, receipts);
}
~~~

`reset` xóa stubbing và lịch sử invocation. Nó thường che một thiết kế dùng chung mock thay vì sửa nguồn chia sẻ, và khi chạy song song reset có thể xảy ra ngay lúc test khác đang sử dụng mock.

### MockitoExtension còn giúp gì?

Extension quản lý phiên Mockito và hỗ trợ `@Mock`, `@Captor`, `@InjectMocks`, cùng cơ chế strict stubbing phù hợp. Nó có thể chỉ ra stub không được dùng hoặc lời gọi lệch đối số, nhưng **strictness không phải một bộ khóa concurrency**. Test có thể có các stub hợp lệ mà vẫn nhiễm state bên ngoài mock.

## 5. Ứng dụng ví dụ: thanh toán rồi gửi biên nhận

Xây dựng một service thật với hai collaborator được mock: `PaymentGateway` và `ReceiptSender`. Các kiểu đặt trong package `example.checkout`:

~~~java
package example.checkout;

record CheckoutRequest(
    String orderId,
    String email,
    long amountCents
) {}

record PaymentResult(
    boolean approved,
    String transactionId
) {}

record CheckoutReceipt(
    String orderId,
    long amountCents,
    String transactionId
) {}

record ReceiptEmail(
    String recipient,
    String orderId,
    long amountCents,
    String transactionId
) {}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void send(ReceiptEmail email);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Service production trong bài:

~~~java
package example.checkout;

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptSender receipts;

    CheckoutService(
        PaymentGateway gateway,
        ReceiptSender receipts
    ) {
        this.gateway = gateway;
        this.receipts = receipts;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.amountCents() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        PaymentResult payment = gateway.charge(
            request.orderId(), request.amountCents()
        );

        if (!payment.approved()) {
            throw new PaymentDeclinedException(
                request.orderId()
            );
        }

        CheckoutReceipt result = new CheckoutReceipt(
            request.orderId(),
            request.amountCents(),
            payment.transactionId()
        );
        receipts.send(new ReceiptEmail(
            request.email(),
            result.orderId(),
            result.amountCents(),
            result.transactionId()
        ));
        return result;
    }
}
~~~

Đây là logic **thật** được test. Hai interface chỉ là ranh giới mô phỏng; test không kết nối hệ thống thanh toán hay gửi email thật. Trong ví dụ, `gateway.charge` được giả định trả `PaymentResult` không null; lỗi kết nối và giao thức retry cần case riêng.

## 6. Bộ test JUnit + Mockito cô lập thành công

Một file test hoàn chỉnh:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(gateway, receipts);
    }

    @Test
    void approvedOrderSendsCorrectReceipt() {
        when(gateway.charge("ORD-101", 12_500L))
            .thenReturn(new PaymentResult(
                true, "TXN-101"
            ));

        CheckoutReceipt actual = service.checkout(
            new CheckoutRequest(
                "ORD-101", "a@example.test", 12_500L
            )
        );

        assertEquals(
            new CheckoutReceipt(
                "ORD-101", 12_500L, "TXN-101"
            ),
            actual
        );
        verify(gateway).charge("ORD-101", 12_500L);
        verify(receipts).send(new ReceiptEmail(
            "a@example.test",
            "ORD-101", 12_500L, "TXN-101"
        ));
    }

    @Test
    void declinedOrderDoesNotSendAnyReceipt() {
        when(gateway.charge("ORD-202", 3_000L))
            .thenReturn(new PaymentResult(
                false, "REJECTED"
            ));

        PaymentDeclinedException thrown = assertThrows(
            PaymentDeclinedException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-202", "b@example.test", 3_000L
            ))
        );

        assertEquals(
            "Payment declined: ORD-202",
            thrown.getMessage()
        );
        verify(gateway).charge("ORD-202", 3_000L);
        verifyNoInteractions(receipts);
    }

    @Test
    void invalidOrderSkipsDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-303", "c@example.test", 0L
            ))
        );

        verifyNoInteractions(gateway, receipts);
    }
}
~~~

Ba kịch bản không phụ thuộc nhau: mock, service, stub và lịch sử invocation là riêng theo test. Không cần bắt test thành công chạy trước test bị từ chối. Và vì nhánh validation không gọi gateway, test này **không stub gateway** để tránh thiết lập thừa.

Một test có thể dùng `ArgumentCaptor<ReceiptEmail>` thay vì expected record nếu cần kiểm tra nhiều thuộc tính. Khi đó tạo captor **trong test method** hoặc dùng `@Captor` per-test; không lưu captor static.

## 7. Bật song song bằng cấu hình JUnit Platform

JUnit Jupiter không tự động chạy mọi test method đồng thời chỉ vì máy có nhiều core. Bật parallel execution bằng file cấu hình JUnit Platform:

~~~properties
# src/test/resources/junit-platform.properties
junit.jupiter.execution.parallel.enabled = true

# Mặc định các method không có annotation riêng vẫn tuần tự.
junit.jupiter.execution.parallel.mode.default = same_thread

# Các test class phù hợp có thể chạy song song.
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Sau đó chọn một class đã cô lập fixture để cho phép các phương thức song song:

~~~java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    // Giữ các @Mock, @BeforeEach và @Test từ mục 6.
}
~~~

Trong thực hành, thêm `@Execution(ExecutionMode.CONCURRENT)` vào **class hoàn chỉnh của mục 6**, không tạo một class trống chỉ có annotation.

Các ý nghĩa:

- `parallel.enabled = true`: cho phép cơ chế song song.
- `mode.default = same_thread`: các method không có lựa chọn khác vẫn tuần tự theo mặc định.
- `mode.classes.default = concurrent`: các class đủ điều kiện có thể thực thi đồng thời.
- `@Execution(CONCURRENT)`: đánh dấu class/method cụ thể có thể chạy concurrent khi cơ chế parallel đã được bật.

Nếu muốn mở rộng sang các method đủ điều kiện của cả suite:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Đây là thay đổi về **phạm vi thực thi** của suite. Test có shared state có thể bắt đầu lộ lỗi; cần kiểm tra fixture và resource trước khi bật đại trà.

Thực tế còn phụ thuộc JUnit version, execution strategy, runner và cấu hình CI. Annotation không phải lời hứa rằng hai method nhất định luôn chạy đồng thời tại một thời điểm; nó cho phép JUnit lên lịch như vậy.

## 8. Tại sao static mock rất nguy hiểm khi chạy song song?

Thiết kế nên tránh:

~~~java
class UnsafeCheckoutTest {
    static final PaymentGateway GATEWAY =
        mock(PaymentGateway.class);

    static final ReceiptSender RECEIPTS =
        mock(ReceiptSender.class);

    // Tất cả test dùng chung hai instance này.
}
~~~

Test A stub:

~~~java
when(GATEWAY.charge("ORD-A", 1_000L))
    .thenReturn(new PaymentResult(true, "TXN-A"));
~~~

Trong khi đó test B có thể stub, verify hoặc reset chính mock đó. Nếu hai test interleave:

- Stub bị ghi đè hoặc xóa.
- Test B nhìn thấy invocation của test A.
- `verifyNoInteractions(RECEIPTS)` thất bại dù service test B không gửi email.
- `TooManyActualInvocations` hoặc mismatch xuất hiện không ổn định.

**Không dùng `reset(GATEWAY)` trong `@BeforeEach` để chữa lỗi.** Reset từ test B có thể xóa lời gọi ngay khi test A đang verify; đây là thêm một race. Hãy thay static mock bằng `@Mock` instance field và tạo service per-test.

### Static có luôn xấu không?

Không. Có thể chia sẻ **giá trị bất biến không chứa lịch sử tương tác**, ví dụ:

~~~java
private static final Currency USD =
    Currency.getInstance("USD");

private static final Instant FIXED_TIME =
    Instant.parse("2026-06-01T00:00:00Z");
~~~

Vấn đề chủ yếu là **mutable shared state**: mock, captor, list, map, fake repository, counter và singleton có thể thay đổi.

## 9. Rủi ro @TestInstance(PER_CLASS)

JUnit Jupiter có lựa chọn:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedInstanceTest {
    // Mọi phương thức dùng chung một test instance.
}
~~~

Đây có thể là thiết kế chủ đích khi cần lifecycle đặc biệt, nhưng mọi **instance field** giờ có thể trở thành shared state. Nếu class đồng thời có `@Execution(CONCURRENT)`, hai test cùng đọc/ghi field dễ gây race.

Ví dụ phản mẫu:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class UnsafePerClassTest {
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = buildServiceForCurrentTest();
    }
}
~~~

Hãy coi `buildServiceForCurrentTest()` là pseudocode về fixture; không phải method có sẵn. Một test A có thể gán `serviceA`, test B gán `serviceB` trước khi A gọi `service.checkout(...)`. Kết quả A có thể sử dụng đối tượng do B tạo.

Cách khắc phục:

1. Dùng mặc định `PER_METHOD`, vì mỗi test có instance riêng.
2. Nếu buộc dùng PER_CLASS, tránh mutable instance field trong các method concurrent: tạo service và mock bằng **biến local** trong mỗi test hoặc giữ method tuần tự.
3. Chỉ chia sẻ dữ liệu bất biến, và áp dụng khóa khi có resource thật sự dùng chung.

Không mặc định rằng `MockitoExtension` làm cho mọi cách kết hợp `PER_CLASS` với field shared và `CONCURRENT` đều an toàn. Test cần tự bảo vệ trạng thái của chính nó.

## 10. @Mock, @Captor, @InjectMocks và constructor injection

Mockito hỗ trợ nhiều kiểu fixture:

~~~java
@Mock PaymentGateway gateway;
@Mock ReceiptSender receipts;
@Captor ArgumentCaptor<ReceiptEmail> emailCaptor;
@InjectMocks CheckoutService service;
~~~

`@InjectMocks` nhờ Mockito thử tạo/inject đối tượng cần kiểm thử. Nó có thể tiện, nhưng không thay đổi nguyên tắc cô lập: vòng đời test và các dependency phải nhất quán.

Trong ví dụ học tập, constructor injection trực tiếp dễ hiểu hơn:

~~~java
@BeforeEach
void setUp() {
    service = new CheckoutService(gateway, receipts);
}
~~~

Với `PER_METHOD`, captor field được tạo cho instance test riêng. Nếu dùng `ArgumentCaptor.forClass(...)` trong test method thì càng rõ phạm vi.

**Không dùng captor hoặc danh sách invocation toàn cục.** Captor có trạng thái `capture/getAllValues`; nếu bị chia sẻ, test có thể đọc dữ liệu của invocation không thuộc nó.

## 11. Stateful fake và thenAnswer vẫn có nguy cơ rò rỉ

Mock không phải nguồn state duy nhất. Một fake repository trong memory hoặc `thenAnswer` cập nhật map cũng cần độc lập per-test.

~~~java
final class InMemoryOrders {
    private final Map<String, String> values =
        new HashMap<>();

    void save(String orderId, String status) {
        values.put(orderId, status);
    }

    String find(String orderId) {
        return values.get(orderId);
    }
}
~~~

Đúng:

~~~java
@Test
void keepsDataLocalToThisTest() {
    InMemoryOrders orders = new InMemoryOrders();
    orders.save("ORD-A", "PAID");

    assertEquals("PAID", orders.find("ORD-A"));
    assertNull(orders.find("ORD-B"));
}
~~~

Nguy hiểm:

~~~java
private static final InMemoryOrders ORDERS =
    new InMemoryOrders();
~~~

Nếu test A ghi ORD-A và test B cần kho rỗng, cả hai test đang sử dụng cùng trạng thái. Chạy song song khiến lỗi khó tái hiện; ngay cả chạy tuần tự, kết quả có thể phụ thuộc thứ tự test.

Với `thenAnswer`:

~~~java
Map<String, Integer> quantities =
    new HashMap<>(Map.of("SKU-BOOK", 5));

when(inventory.available(anyString()))
    .thenAnswer(inv -> {
        String sku = inv.getArgument(0, String.class);
        return quantities.getOrDefault(sku, 0);
    });
~~~

Tạo `quantities` và `inventory` cho **test đang chạy**, không đặt map static. Nếu implementation thật gửi nhiều request đồng thời vào fake, một `HashMap` thường không an toàn cho update cạnh tranh; test concurrency cần thiết kế trạng thái đồng bộ hóa riêng.

## 12. @ResourceLock khi buộc chia sẻ tài nguyên

Một số test cần truy cập tài nguyên toàn cục: cache singleton, global configuration, file cố định hoặc system property. JUnit Jupiter cung cấp `@ResourceLock` để điều phối các test dùng **cùng tên resource**.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SharedCacheTest {
    @Test
    @ResourceLock(
        value = "global-order-cache",
        mode = ResourceAccessMode.READ_WRITE
    )
    void updatesGlobalCache() {
        // Thao tác đọc/ghi cache chia sẻ trong phạm vi khóa.
        // Khi có state cần khôi phục, dùng try/finally.
    }
}
~~~

Nếu test khác cùng sửa cache, nó cũng cần khai báo **chính tên khóa này** với mode phù hợp. Các mode có ý nghĩa:

- `READ`: nhiều reader có thể được điều phối đồng thời.
- `READ_WRITE`: thao tác ghi/đọc-ghi cần quyền loại trừ theo cùng resource.

**ResourceLock không phải khóa vạn năng.**

- Một test bỏ qua annotation vẫn có thể sửa cache.
- Khóa không bao phủ process ngoài hoặc một JVM fork khác.
- Khóa không dọn dữ liệu; nếu A để lại trạng thái sai, B vẫn có thể fail dù chúng chạy tuần tự.
- Dùng khóa quá rộng làm suite chậm.

JUnit còn có `@Isolated` để yêu cầu cách ly thực thi của một class trong phạm vi cơ chế parallel của Jupiter. Đây là biện pháp mạnh, chỉ nên dùng khi thiết kế tốt hơn không khả thi.

**Lựa chọn ưu tiên:** mỗi test có repository/fake riêng, `@TempDir` riêng hoặc namespace dữ liệu riêng; chỉ khóa khi tài nguyên không thể tách.

## 13. Các nguồn flaky khác mock

| Tài nguyên | Triệu chứng | Cách cô lập |
| --- | --- | --- |
| `System.setProperty` | Test khác nhìn giá trị bị thay đổi | Inject config; nếu bắt buộc mutate thì lock + khôi phục |
| `TimeZone.setDefault` | Kết quả thời gian lệch theo test khác | Truyền `ZoneId` vào code |
| `Locale.setDefault` | Format chuỗi/số đổi bất thường | Dùng `Locale` cụ thể |
| `Instant.now()` | Test fail quanh ranh giới thời gian | Inject `Clock.fixed` |
| `UUID.randomUUID()` | Expected ID không khớp | Inject generator trả UUID thật cố định |
| File `report.csv` ở project root | Hai test ghi đè | `@TempDir` |
| Global singleton/cache | Dữ liệu từ kịch bản trước | Cache per-test, cleanup hoặc lock có chủ đích |
| Database/schema chia sẻ | Test đọc/ghi đan xen | Transaction rollback, schema/container riêng, cleanup |
| Static mutable counter | Kết quả phụ thuộc lượt thực thi | Counter tạo mới mỗi test |

Ví dụ filesystem riêng từng test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportFileTest {
    @TempDir
    Path directory;

    @Test
    void writesOnlyToItsOwnDirectory() throws Exception {
        Path report = directory.resolve("report.txt");

        Files.writeString(report, "ORD-101");

        assertEquals("ORD-101", Files.readString(report));
    }
}
~~~

Một `Path` thực ở thư mục tạm giúp test không chia sẻ file cố định. Đây là ví dụ test I/O cô lập, không phải Mockito mock của filesystem.

## 14. Mockito không khuyến khích stubbing hoặc verifying cùng mock từ nhiều thread

Phân biệt ba cách dùng:

1. **Hai test khác nhau, mỗi test có mock riêng**: mô hình khuyến khích.
2. **Nhiều thread của cùng một test gọi một mock**: có thể xảy ra khi code đang kiểm thử là async, nhưng cần chờ hoàn tất và quản lý dữ liệu dùng chung.
3. **Nhiều thread đồng thời stub, reset hoặc verify cùng mock**: không nên; có nguy cơ race và hành vi không ổn định.

Một trình tự an toàn cho test async:

~~~text
Arrange: đăng ký stubbing trước.
Act: khởi động task.
Await: chờ đúng completion signal.
Assert: kiểm tra output/state.
Verify: kiểm tra invocation sau khi công việc cần quan sát hoàn tất.
Cleanup: đóng executor/resource.
~~~

Đừng gọi `reset(mock)` lúc worker vẫn đang dùng mock. Đừng thay stubbing trong khi task khác đã bắt đầu gọi cùng mock. Nếu dùng fake stateful, bảo đảm chính fake được thiết kế an toàn đối với concurrency cần kiểm thử.

`ConcurrentHashMap` có thể giúp an toàn thao tác collection, nhưng một chuỗi `get -> tính toán -> put` vẫn có thể không nguyên tử. Lựa chọn collection thread-safe không thay thế thiết kế đồng bộ hóa toàn bộ nghiệp vụ.

## 15. Chờ CompletionStage thay vì đoán thời gian

Một service async minh họa:

~~~java
package example.checkout;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

final class AsyncReceiptService {
    private final ReceiptSender receipts;
    private final Executor executor;

    AsyncReceiptService(
        ReceiptSender receipts,
        Executor executor
    ) {
        this.receipts = receipts;
        this.executor = executor;
    }

    CompletionStage<Void> sendAsync(ReceiptEmail email) {
        return CompletableFuture.runAsync(
            () -> receipts.send(email),
            executor
        );
    }
}
~~~

Test chỉ muốn kiểm tra payload có thể inject **direct executor** để chạy công việc xác định trên thread hiện tại:

~~~java
@Test
void directExecutorKeepsTheTestDeterministic() {
    ReceiptSender receipts = mock(ReceiptSender.class);
    Executor direct = Runnable::run;

    AsyncReceiptService service =
        new AsyncReceiptService(receipts, direct);

    ReceiptEmail expected = new ReceiptEmail(
        "a@example.test", "ORD-101",
        12_500L, "TXN-101"
    );

    service.sendAsync(expected)
        .toCompletableFuture()
        .join();

    verify(receipts).send(expected);
}
~~~

Đoạn này cần import `java.util.concurrent.Executor` cùng Mockito/JUnit static imports. Nó kiểm tra **hành vi điều phối và dữ liệu**, không chứng minh service chạy đa luồng thực sự.

Khi cần dùng worker thread thật:

~~~java
@Test
void awaitsBackgroundCompletionBeforeVerify()
        throws Exception {
    ReceiptSender receipts = mock(ReceiptSender.class);
    ExecutorService workers =
        Executors.newSingleThreadExecutor();

    try {
        AsyncReceiptService service =
            new AsyncReceiptService(receipts, workers);

        ReceiptEmail expected = new ReceiptEmail(
            "b@example.test", "ORD-202",
            3_000L, "TXN-202"
        );

        CompletionStage<Void> completion =
            service.sendAsync(expected);

        completion.toCompletableFuture()
            .get(2, TimeUnit.SECONDS);

        verify(receipts).send(expected);
    } finally {
        workers.shutdownNow();
    }
}
~~~

Đoạn này cần import `ExecutorService`, `Executors`, `CompletionStage`, `TimeUnit` từ `java.util.concurrent`.

Phép `get(2, TimeUnit.SECONDS)` **chờ cho tới khi hoàn tất**, với giới hạn để không treo vô hạn. Nó không có nghĩa task phải mất hai giây. Khi future đã hoàn tất bình thường, phần code bên trong task đã được chạy xong nên phép verify phía sau có ý nghĩa hơn.

**Rất quan trọng:** nếu API chỉ hoàn thành future tại mốc *đã enqueue* chứ chưa thực sự gửi, test cần tín hiệu khác phản ánh đúng mốc cần kiểm chứng. Không gọi `join` một future không có cùng ý nghĩa với yêu cầu nghiệp vụ rồi tuyên bố mọi side effect đã hoàn tất.

## 16. Thread.sleep và verify(timeout) có giới hạn gì?

Anti-pattern:

~~~java
service.sendAsync(expected);

Thread.sleep(100); // Đoán rằng worker đã xong.
verify(receipts).send(expected);
~~~

Nếu CI bận, 100 ms không đủ; tăng lên 5.000 ms làm test chậm mà vẫn không chứng minh completion. Nên chờ `CompletionStage`, `Future` hoặc tín hiệu đã được thiết kế.

Mockito có mode:

~~~java
verify(receipts, timeout(1_000)).send(expected);
~~~

Nó có thể hữu ích khi cần chờ một invocation mà API không cung cấp completion signal, nhưng không phải cách sửa chung:

- Không bảo đảm những tác vụ khác trong pipeline đã hoàn tất.
- Không đóng executor hay tránh task rò rỉ.
- Không khắc phục shared mock hoặc static state.
- Không chứng minh message được broker bên ngoài nhận thành công.

Khi có completion signal đúng hợp đồng, ưu tiên chờ nó. Khi cần kiểm tra thứ tự tác vụ async, cần phân biệt thứ tự **lời gọi ghi nhận bởi mock** với thứ tự **hoàn tất/commit ngoài hệ thống**.

## 17. MockedStatic và mock constructor phải có scope

Mockito hiện đại hỗ trợ `MockedStatic` và `MockedConstruction` ở các môi trường/mock maker tương thích. Chúng khác `@Mock` instance field: mock static cần quản lý scope và đặc biệt cần chú ý thread.

Một class nguồn ID:

~~~java
final class IdUtil {
    static String nextId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class IdUtilTest {
    @Test
    void closesStaticMockBeforeTestEnds() {
        try (MockedStatic<IdUtil> mocked =
                mockStatic(IdUtil.class)) {

            mocked.when(IdUtil::nextId)
                .thenReturn("ID-TEST");

            assertEquals("ID-TEST", IdUtil.nextId());
            mocked.verify(IdUtil::nextId);
        }
    }
}
~~~

`try-with-resources` đóng mock static kể cả khi assertion ném lỗi. Với Mockito static mocking được quản lý theo scope/thread, **không mặc định áp dụng sang thread khác**. Tránh mở scope dài ở `@BeforeAll` rồi để nhiều test concurrent dùng chung.

Khi mục tiêu là test service, thiết kế thường rõ hơn là inject `IdGenerator` rồi mock interface đó theo test. Mock static/construction nên là giải pháp đặc biệt cho legacy hoặc API khó bọc, không phải mặc định.

## 18. Strict stubbing hữu ích nhưng không khóa state

Trong test validation:

~~~java
@Test
void invalidOrderNeedsNoGatewayStub() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-999", "test@example.test", -1L
        ))
    );

    verifyNoInteractions(gateway, receipts);
}
~~~

Không thêm `when(gateway.charge(...)).thenReturn(...)`: nhánh validation không hề dùng mock, nên MockitoExtension với strictness phù hợp có thể báo stubbing không cần thiết.

Nhưng strict stubbing không biết hai test có cùng sửa một cache không. Một mock có lịch sử đúng vẫn có thể nhận dữ liệu từ singleton hoặc file shared. Đó là lý do **fixture isolation** mới là biện pháp chính.

Không nên bật `lenient()` đại trà chỉ để ngăn báo lỗi khi song song. Khi có lỗi, kiểm tra stub thừa, nhánh sai, mock inject nhầm hoặc state dùng chung trước.

## 19. Verify đúng hợp đồng, không verify mọi chi tiết nội bộ

Với testcase thanh toán, những phép kiểm tra đáng làm là:

~~~java
assertEquals(expectedReceipt, actualReceipt);
verify(gateway).charge("ORD-101", 12_500L);
verify(receipts).send(expectedEmail);
~~~

Kết quả công khai và dữ liệu gửi qua ranh giới là những điều người dùng thực sự quan tâm. Không cần verify mọi getter, constructor, mapper hoặc thứ tự helper.

Đồng thời, matcher quá rộng như `anyLong()` có thể bỏ sót sai số tiền; matcher dựa trên `same(expectedDto)` có thể làm test fail khi service refactor tạo một DTO mới nhưng cùng nội dung. Nên dùng value object/record thật, `eq`/literal, `argThat` hay `ArgumentCaptor` theo mục tiêu.

Ở nhánh bị từ chối:

~~~java
verifyNoInteractions(receipts);
~~~

rõ hơn việc cấm gửi **chỉ một email cụ thể** khi yêu cầu thực sự là không gửi bất kỳ biên nhận nào.

Cô lập mock không có nghĩa test nên quan sát nhiều chi tiết hơn. Nó chỉ làm cho các phép quan sát thuộc đúng testcase.

## 20. Chẩn đoán test flaky có hệ thống

Khi một test chỉ fail ở chế độ chạy song song, hãy kiểm tra theo thứ tự:

1. **Tái hiện:** test riêng, class, suite; xác định chỉ fail khi parallel hay cả tuần tự.
2. **Lifecycle:** class đang `PER_METHOD` hay `PER_CLASS`, có `@Execution(CONCURRENT)` không?
3. **Mock ownership:** các test có chia sẻ static mock, static captor, fake hoặc map không?
4. **Injection:** service thật trong test đang dùng đúng instance mock của test ấy?
5. **Global resource:** system property, timezone, file, database/schema, cache singleton?
6. **Async:** task đã hoàn tất chưa? Có worker tồn tại sau khi test kết thúc không?
7. **Scope mock đặc biệt:** `MockedStatic`/`MockedConstruction` đã close đúng lúc chưa?
8. **Stubbing/verification:** có đồng thời reset, stub hoặc verify cùng mock không?
9. **Ràng buộc hợp đồng:** matcher đủ chặt để bắt lỗi nghiệp vụ nhưng không khóa ID/instance không cần thiết?
10. **Khắc phục đúng chỗ:** tách fixture, dùng clock/ID cố định, chờ future; chỉ khóa resource nếu bắt buộc.

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `TooManyActualInvocations` chỉ khi chạy suite | Chia sẻ mock/lịch sử invocation | Mock per-test |
| `Wanted but not invoked` lúc xanh lúc đỏ | Task chưa xong, reset shared mock, inject sai instance | Await completion, bỏ static, kiểm tra injection |
| Stub trả nhầm dữ liệu | Hai test stub cùng mock | MockitoExtension + PER_METHOD |
| `verifyNoInteractions` fail ngẫu nhiên | Test khác đã gọi mock hoặc task cũ còn chạy | Cô lập mock và đóng/chờ task |
| `UnnecessaryStubbingException` | Stub cho nhánh không dùng | Bỏ stub thừa |
| File ghi đè | Cùng path cố định | `@TempDir` |
| Kiểm tra ngày/giờ fail ở CI | Timezone/clock toàn cục | `Clock.fixed`, `ZoneId` cụ thể |
| Test treo | Future không hoàn tất hoặc worker rò rỉ | Timeout cho await và cleanup |
| Test chậm vì khóa rộng | Dùng `@Isolated` hoặc `@ResourceLock` quá mức | Tách resource, thu hẹp lock |

Tắt parallel có thể giúp tạm ổn định, nhưng không tự sửa lỗi shared state hoặc task async còn tồn tại.

## 21. Bài tập thực hành

**Bài A — PER_METHOD:** Tạo một test class có `counter` instance field và hai `@Test` cùng tăng nó. Vì sao mỗi test đều quan sát 1 khi dùng vòng đời mặc định?

**Bài B — MockitoExtension:** Dùng hai `@Mock` cho `PaymentGateway`, `ReceiptSender`, dựng service trong `@BeforeEach`. Viết test thành công và bị từ chối; giải thích vì sao không cần reset.

**Bài C — song song opt-in:** Viết `junit-platform.properties` bật parallel nhưng giữ `mode.default=same_thread`. Thêm `@Execution(CONCURRENT)` vào test class độc lập. Vì sao không chắc hai test luôn chạy đúng cùng một thời điểm?

**Bài D — static mock:** Một nhóm chia sẻ `static PaymentGateway` cho mười test. Chỉ ra ba lỗi có thể xảy ra khi stub và verify đồng thời. Đề xuất thay thế.

**Bài E — PER_CLASS:** Trong `@TestInstance(PER_CLASS)`, hai method concurrent cùng gán lại field `service` ở `@BeforeEach`. Phân tích một lịch thực thi gây dùng nhầm service và cách sửa.

**Bài F — @ResourceLock:** Hai test bắt buộc đọc/ghi cache chung. Dùng cùng tên `"global-order-cache"` và `ResourceAccessMode.READ_WRITE`. Tại sao vẫn cần cleanup?

**Bài G — async:** Service trả `CompletionStage<Void>`; viết test gọi `toCompletableFuture().get(2, TimeUnit.SECONDS)` trước verify. Tại sao `Thread.sleep(100)` không thay thế được?

**Bài H — @TempDir:** Hai test đều muốn tạo `report.txt`. Dùng `@TempDir` để file có cùng tên nhưng nằm trong hai thư mục khác nhau. Kiểu lỗi nào được ngăn?

**Bài I — stateful fake:** Dùng `InMemoryOrders` test riêng; khi đổi thành static fake, test khác gặp vấn đề gì, kể cả chạy tuần tự?

**Bài J — MockedStatic:** Dùng try-with-resources với `mockStatic(IdUtil.class)`. Tại sao mock tĩnh không nên mở scope lâu qua nhiều test song song?

**Bài K — verify và matcher:** Service gửi số tiền sai nhưng test dùng `anyLong()`. Nêu cách kiểm tra chính xác số tiền trong unit test vẫn chịu được refactor tạo DTO mới.

**Bài L — mức test:** Một test Mockito verify gateway được gọi và email sender nhận một DTO. Có thể kết luận ngân hàng đã thu tiền và email thật được nhận không? Cần bổ sung những test nào ở adapter/tích hợp?

### Gợi ý đáp án

| Bài | Điểm quan trọng |
| --- | --- |
| A | PER_METHOD tạo instance mới nên counter của mỗi test bắt đầu 0 |
| B | Mock và service per-test; không cần `reset` |
| C | Config cho phép scheduling, không bảo đảm overlap thực tế |
| D | Stub/history/reset đan xen; dùng `@Mock` instance field |
| E | Field được gán lại giữa Act của các test; PER_METHOD hoặc local fixture |
| F | Lock không reset/dọn dữ liệu; mọi test liên quan phải cùng resource key |
| G | Chờ completion rồi verify; sleep chỉ đoán thời điểm |
| H | Tránh ghi đè file dùng chung |
| I | Dữ liệu còn sót và race condition; tạo fake mới mỗi test |
| J | Scope/thread và teardown cần kiểm soát; DI tốt hơn cho source ID |
| K | Verify literal/`eq(expected)` hoặc captor/`argThat` trên số tiền |
| L | Mock chỉ ghi lời gọi; cần integration/contract test của port/adapter thật |

## 22. Checklist trước khi bật parallel

- [ ] Tôi hiểu sự khác nhau giữa **nhiều JUnit test concurrent** và **async trong một test**.
- [ ] Test class dùng `PER_METHOD` hoặc có lý do rõ ràng để dùng `PER_CLASS`.
- [ ] Các mock, captor, service và fake mutable đều được sở hữu theo từng test.
- [ ] Không đặt `static mock` rồi reset giữa các test.
- [ ] MockitoExtension tạo `@Mock`/`@Captor`; constructor injection dùng đúng instance.
- [ ] Các stub là riêng theo kịch bản và không phụ thuộc thứ tự test.
- [ ] Không có singleton/cache/map/counter mutable bị chia sẻ thiếu kiểm soát.
- [ ] File và tài nguyên test có namespace riêng hoặc dùng `@TempDir`.
- [ ] Global config chỉ được thay đổi khi có lock/cleanup phù hợp.
- [ ] Các test cùng dùng một resource lock đều khai báo cùng key.
- [ ] Scope `MockedStatic`/`MockedConstruction` được đóng đúng thời điểm.
- [ ] Tôi không reset/stub/verify cùng mock từ nhiều thread trong lúc nó còn đang được dùng.
- [ ] Code async có tín hiệu hoàn tất và test chờ đúng tín hiệu.
- [ ] Executor/task được đóng hoặc chờ kết thúc, không rò rỉ sang test khác.
- [ ] Tôi không phụ thuộc `Thread.sleep` để suy đoán side effect đã xảy ra.
- [ ] Assertion và verification bảo vệ dữ liệu nghiệp vụ, không khóa helper nội bộ vô ích.
- [ ] Test có thể chạy riêng, theo class và trong suite song song mà không can thiệp nhau.

### Tài liệu tham khảo

- [JUnit Jupiter User Guide — Test Instance Lifecycle, Parallel Execution](https://docs.junit.org/current/user-guide/)
- [JUnit Jupiter `@Execution`](https://javadoc.io/doc/org.junit.jupiter/junit-jupiter-api/latest/org.junit.jupiter.api/org/junit/jupiter/api/parallel/Execution.html)
- [JUnit Jupiter `@ResourceLock`](https://javadoc.io/doc/org.junit.jupiter/junit-jupiter-api/latest/org.junit.jupiter.api/org/junit/jupiter/api/parallel/ResourceLock.html)
- [Mockito JUnit Jupiter `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [Mockito API — verify, timeout, MockedStatic](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito FAQ — concurrency](https://github.com/mockito/mockito/wiki/FAQ)

---

**Ghi nhớ:** Test song song đáng tin cậy bắt đầu bằng **mock, fixture và service riêng cho mỗi test**, không phải bằng việc `reset` mock chung. Dùng JUnit `PER_METHOD`, `MockitoExtension` và bật `@Execution(CONCURRENT)` có chủ đích. Nếu buộc dùng tài nguyên toàn cục, áp dụng `@ResourceLock` đúng phạm vi và dọn state. Với code bất đồng bộ, chờ completion thực sự trước khi `verify`. Cô lập dữ liệu, đồng bộ hóa và kiểm tra đúng hợp đồng là ba trách nhiệm khác nhau nhưng phải đi cùng nhau.
