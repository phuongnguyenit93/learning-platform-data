# @InjectMocks và các cơ chế đưa phụ thuộc vào đối tượng đang kiểm thử

Trong unit test Java, khi một service phụ thuộc vào repository, HTTP client, event publisher hoặc cổng thanh toán, ta thường muốn **chạy service thật** và thay các cộng tác viên có tác dụng phụ bằng mock. Mockito cung cấp `@Mock` để tạo đối tượng thay thế và `@InjectMocks` để hỗ trợ lắp chúng vào **đối tượng đang kiểm thử** (*system under test*, SUT).

Điểm dễ nhầm là `@InjectMocks` **không biến service thành mock**, cũng **không phải dependency injection container** như Spring. Nó là tiện ích khởi tạo và thử tiêm những mock/spy đã khai báo trong test, theo một số chiến lược cụ thể. Nắm được các chiến lược và giới hạn giúp tránh test xanh “tình cờ”, lỗi `NullPointerException` khó hiểu và việc phụ thuộc quá nhiều vào cấu trúc field nội bộ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của `@Mock`, `@Spy` và `@InjectMocks`.
2. Mô tả ba chiến lược của Mockito: **constructor injection**, **setter/property injection** và **field injection**.
3. Sử dụng `@ExtendWith(MockitoExtension.class)` với JUnit 5 để khởi tạo và tiêm mock trong một unit test hoàn chỉnh.
4. Giải thích cách Mockito chọn dependency theo kiểu và, trong những trường hợp cần phân biệt, theo tên.
5. Phát hiện các tình huống thiếu dependency, nhiều constructor, field `final` hoặc nhiều mock cùng kiểu khiến việc inject không như mong đợi.
6. Quyết định khi nào dùng `@InjectMocks` và khi nào tự khởi tạo SUT bằng constructor để test dễ hiểu và ổn định khi refactor.

## 2. Ba annotation đảm nhiệm ba vai trò khác nhau

| Annotation | Đối tượng nhận được | Mục đích chính |
| --- | --- | --- |
| `@Mock` | Mock do Mockito tạo; hành vi có thể stub | Thay dependency để cô lập I/O, dữ liệu hoặc tác dụng phụ |
| `@Spy` | Spy dựa trên đối tượng thật, có thể stub một phần | Quan sát hoặc thay một phần hành vi khi thực sự cần |
| `@InjectMocks` | **Đối tượng thật** được Mockito khởi tạo (hoặc dùng instance đã có) và thử tiêm mock/spy | Giảm mã lắp dependency cho SUT |

Ví dụ khai báo:

```java
@Mock
PaymentGateway paymentGateway;

@Mock
OrderRepository orderRepository;

@InjectMocks
CheckoutService checkoutService;
```

Hai field đầu là test double. `checkoutService` phải chạy **logic thật** để bài kiểm thử có giá trị. Mockito sẽ tìm cách cung cấp hai mock cho service; nó không stub hoặc verify thay bạn.

```mermaid
flowchart LR
    T["JUnit 5 + MockitoExtension"] --> M1["@Mock PaymentGateway"]
    T --> M2["@Mock OrderRepository"]
    T --> S["@InjectMocks CheckoutService thật"]
    M1 --> S
    M2 --> S
    S --> B["Chạy logic nghiệp vụ, assert kết quả"]
    B --> V["verify tương tác quan trọng"]
```

Đừng hiểu tên `@InjectMocks` là “tạo một mock rồi inject vào nơi khác”. Tên đúng nghĩa trong ngữ cảnh này là: **inject các mock vào đối tượng được chú thích**.

## 3. Mockito thử tiêm dependency theo thứ tự nào?

Khi `@InjectMocks` được xử lý, Mockito lần lượt thử các chiến lược:

1. **Constructor injection:** ưu tiên constructor nhiều tham số nhất và cố gắng tìm các mock/spy phù hợp để truyền vào.
2. **Setter/property injection:** nếu không dùng được chiến lược constructor, thử gán qua các setter của SUT.
3. **Field injection:** nếu các chiến lược trước không tiêm thành công theo cách phù hợp, thử gán trực tiếp vào field của SUT.

Đây là **thứ tự ưu tiên**, không phải lời hứa rằng Mockito sẽ luôn chạy đủ cả ba bước. Nếu Mockito đã khởi tạo được đối tượng bằng constructor thành công, nó **không tiếp tục** tiêm thêm qua setter/field. Việc thử injection cũng không đảm bảo tất cả dependency đều được cung cấp.

```mermaid
flowchart TD
    A["@InjectMocks SUT"] --> C{"Khởi tạo bằng constructor phù hợp?"}
    C -- "Có" --> D["Dùng instance đã tạo; dừng chiến lược injection khác"]
    C -- "Không" --> E["Thử setter/property injection"]
    E --> F["Thử field injection khi thích hợp"]
    D --> R["Chạy test trên SUT"]
    F --> R
```

Trong nhiều trường hợp thiếu dependency, Mockito **không báo lỗi tiêm không đầy đủ**. Test có thể chỉ thất bại khi SUT sử dụng field `null`. Vì vậy, không nên coi việc JUnit khởi tạo test class thành công là bằng chứng mọi dependency đã được inject chính xác.

## 4. Ví dụ chuẩn: constructor injection với JUnit 5 và Mockito

### 4.1. Đối tượng đang kiểm thử

Service sau nhận hai dependency qua constructor. `DeliveryGateway` đại diện cho ranh giới với hệ thống vận chuyển; `OrderRepository` đại diện cho lưu trạng thái đơn. Hai dependency có thể được thay bằng mock trong unit test.

```java
record ShippingOrder(String id, String destination) {}

interface DeliveryGateway {
    String schedule(String orderId, String destination);
}

interface OrderRepository {
    void markScheduled(String orderId, String trackingCode);
}

final class ShippingService {
    private final DeliveryGateway delivery;
    private final OrderRepository orders;

    ShippingService(DeliveryGateway delivery, OrderRepository orders) {
        this.delivery = java.util.Objects.requireNonNull(delivery);
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    String schedule(ShippingOrder order) {
        if (order == null || order.id().isBlank()
                || order.destination().isBlank()) {
            throw new IllegalArgumentException("Dữ liệu đơn hàng không hợp lệ");
        }

        String trackingCode = delivery.schedule(order.id(), order.destination());
        orders.markScheduled(order.id(), trackingCode);
        return trackingCode;
    }
}
```

Constructor đòi đủ hai dependency và từ chối `null` ngay khi khởi tạo. Đây là lựa chọn thiết kế tốt để phát hiện thiếu cấu hình sớm.

### 4.2. Test dùng `@InjectMocks`

Giả sử test dependencies đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter` tương thích. `MockitoExtension` khởi tạo các field được chú thích cho từng lượt thực thi test và quản lý vòng đời Mockito.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingServiceTest {
    @Mock
    DeliveryGateway delivery;

    @Mock
    OrderRepository orders;

    @InjectMocks
    ShippingService service;

    @Test
    void lenLichVanChuyenVaCapNhatTrangThai() {
        when(delivery.schedule("O-42", "Ha Noi")).thenReturn("TRK-99");

        String actual = service.schedule(new ShippingOrder("O-42", "Ha Noi"));

        assertEquals("TRK-99", actual);
        verify(delivery).schedule("O-42", "Ha Noi");
        verify(orders).markScheduled("O-42", "TRK-99");
    }

    @Test
    void duLieuKhongHopLeKhongGoiPhuThuoc() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.schedule(new ShippingOrder("O-43", ""))
        );

        verifyNoInteractions(delivery, orders);
    }
}
```

Trong test đầu:

- `@Mock` tạo `delivery` và `orders`.
- `@InjectMocks` giúp khởi tạo `ShippingService` và truyền hai mock qua constructor.
- `when(...).thenReturn(...)` **stub** kết quả của gateway để kiểm soát nhánh nghiệp vụ.
- `assertEquals(...)` kiểm tra kết quả quan sát được; `verify(...)` xác minh yêu cầu vận chuyển và cập nhật trạng thái — hai tương tác có ý nghĩa.

Test thứ hai kiểm tra dữ liệu không hợp lệ bị chặn **trước khi** service gọi phụ thuộc. Không cần mock chính `ShippingService`; nếu làm thế, logic cần kiểm tra sẽ không chạy.

### 4.3. Cách tương đương: tự truyền mock qua constructor

`@InjectMocks` là tiện ích, không bắt buộc phải dùng. Ta có thể viết:

```java
@ExtendWith(MockitoExtension.class)
class ShippingServiceManualTest {
    @Mock DeliveryGateway delivery;
    @Mock OrderRepository orders;

    ShippingService service;

    @org.junit.jupiter.api.BeforeEach
    void setUp() {
        service = new ShippingService(delivery, orders);
    }

    // Các @Test dùng service thật và hai mock như ví dụ trên.
}
```

Tự gọi constructor làm dependency **hiện rõ ngay trong test**. Cách này thường phù hợp khi constructor phức tạp, có nhiều dependency cùng kiểu, cần giá trị cấu hình thật hoặc muốn bảo đảm test thất bại sớm nếu thiếu tham số khi refactor.

## 5. Cơ chế 1: constructor injection

Mockito ưu tiên constructor có **nhiều tham số nhất** mà nó có thể dùng. Các đối số được giải quyết từ mock/spy mà test đã khai báo. Nếu không tìm được một đối số thuộc kiểu có thể mock, Mockito có thể truyền `null`; với kiểu không thể mock hoặc constructor không thể sử dụng, chiến lược constructor có thể không áp dụng được.

Ví dụ:

```java
interface CustomerDirectory {
    String emailOf(String customerId);
}

interface EmailSender {
    void send(String email, String text);
}

final class WelcomeService {
    private final CustomerDirectory directory;
    private final EmailSender sender;

    WelcomeService(CustomerDirectory directory, EmailSender sender) {
        this.directory = java.util.Objects.requireNonNull(directory);
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void greet(String customerId) {
        sender.send(directory.emailOf(customerId), "Chao mung");
    }
}
```

Nếu test chỉ khai báo `@Mock CustomerDirectory directory` mà bỏ quên `EmailSender`, việc tạo SUT có thể thất bại ngay ở constructor vì kiểm tra `requireNonNull`. Nếu constructor cho phép `null`, test có thể khởi tạo được nhưng sẽ lỗi khi `greet(...)` dùng `sender`. Không nên trông đợi Mockito luôn chỉ ra chính xác “thiếu EmailSender”.

**Điểm quan trọng khi có nhiều constructor:** việc chọn constructor có nhiều tham số nhất có thể khiến Mockito chọn khác constructor mà người viết test tưởng tượng. Đừng thiết kế unit test phụ thuộc vào thuật toán lựa chọn constructor. Tạo SUT bằng `new` với tham số tường minh nếu cần kiểm soát.

| Tình huống | Điều cần lưu ý |
| --- | --- |
| SUT có constructor đủ dependency, tất cả mock có sẵn | Constructor injection ngắn gọn, thường phù hợp |
| Thiếu mock tương ứng với một tham số | Có nguy cơ `null` hoặc không khởi tạo được |
| Có nhiều constructor khác nhau | Mockito ưu tiên constructor lớn nhất có thể dùng, không nhất thiết constructor bạn muốn |
| Một tham số là số, chuỗi cấu hình hoặc value object thật | Cân nhắc gọi constructor bằng tay thay vì mong Mockito tự cung cấp giá trị |
| Constructor đã tạo đối tượng thành công | Mockito không tiếp tục tiêm setter/field cho các phụ thuộc khác |

## 6. Cơ chế 2: setter/property injection

Với các lớp có setter để nhận dependency, Mockito có thể thử tiêm qua các property nếu không khởi tạo thành công bằng constructor injection. Ví dụ:

```java
interface AuditSink {
    void record(String message);
}

final class AuditService {
    private AuditSink auditSink;

    AuditService() {}

    void setAuditSink(AuditSink auditSink) {
        this.auditSink = auditSink;
    }

    void acknowledge(String orderId) {
        auditSink.record("ACK:" + orderId);
    }
}
```

Test:

```java
@ExtendWith(MockitoExtension.class)
class AuditServiceTest {
    @Mock AuditSink auditSink;
    @InjectMocks AuditService service;

    @Test
    void ghiNhanDonHang() {
        service.acknowledge("O-1");

        verify(auditSink).record("ACK:O-1");
    }
}
```

Khi có **một** ứng viên cùng kiểu, Mockito có thể xác định setter cần tiêm theo **type**. Nếu nhiều mock cùng kiểu, **tên** property và tên mock có thể giúp phân biệt. Mockito không dùng ngữ nghĩa nghiệp vụ để đoán “đây là sender chính” hay “đây là sender dự phòng”.

Setter injection phù hợp với một số API legacy hoặc framework yêu cầu setter. Với service mới, **constructor injection thường rõ ràng hơn** vì thể hiện dependency bắt buộc và cho phép dùng field `final`.

## 7. Cơ chế 3: field injection

Mockito cũng có thể gán mock trực tiếp vào field của SUT, kể cả field `private`, nếu điều kiện injection phù hợp. Ví dụ này mô phỏng một lớp cũ không cung cấp constructor nhận dependency:

```java
interface ReportStore {
    void save(String reportId);
}

final class LegacyReportService {
    private ReportStore store;

    void generate(String reportId) {
        store.save(reportId);
    }
}
```

Test:

```java
@ExtendWith(MockitoExtension.class)
class LegacyReportServiceTest {
    @Mock ReportStore store;
    @InjectMocks LegacyReportService service;

    @Test
    void luuBaoCao() {
        service.generate("R-7");

        verify(store).save("R-7");
    }
}
```

Trong tình huống không có constructor tiêm dependency, Mockito có thể khởi tạo service bằng constructor không tham số rồi gán `store`. Field injection có thể giúp kiểm thử mã cũ, nhưng nó **che giấu dependency bắt buộc**: ở production, một đối tượng được tạo trực tiếp bằng `new LegacyReportService()` có thể chứa `store == null`.

Mockito **bỏ qua các field `static` và `final`** khi tiêm qua field. Với thiết kế mới, nên đặt dependency bắt buộc là `private final` và cung cấp qua constructor để bảo đảm tính hợp lệ của object ngay từ khi khởi tạo.

## 8. Nhiều mock cùng kiểu: cần phân biệt bằng tên

Giả sử một service có hai kênh gửi thông báo cùng interface:

```java
interface MessageSender {
    void send(String message);
}

final class NoticeService {
    private MessageSender primarySender;
    private MessageSender backupSender;

    void notifyPrimary(String text) {
        primarySender.send(text);
    }
}
```

Nếu test chỉ khai báo hai mock `MessageSender`, Mockito không thể suy ra ý nghĩa “primary” hay “backup” từ type. Với setter/field injection, Mockito thử khớp **type trước**, sau đó dùng **tên** khi có nhiều ứng viên cùng kiểu.

```java
@ExtendWith(MockitoExtension.class)
class NoticeServiceTest {
    @Mock(name = "primarySender")
    MessageSender primary;

    @Mock(name = "backupSender")
    MessageSender backup;

    @InjectMocks
    NoticeService service;

    @Test
    void guiQuaKenhChinh() {
        service.notifyPrimary("Da xac nhan");
        verify(primary).send("Da xac nhan");
        verifyNoInteractions(backup);
    }
}
```

Tên trong `@Mock(name = "...")` có thể giúp Mockito gắn đúng field hoặc property khi các kiểu trùng nhau. Tuy nhiên, **constructor injection được giải quyết chủ yếu theo kiểu** và không nên dựa vào tên để phân biệt tham số có cùng interface. Với tình huống nhiều dependency cùng kiểu và vai trò khác nhau, tạo SUT tường minh là lựa chọn rõ ràng:

```java
NoticeService service = new NoticeService(primary, backup);
```

Dòng trên minh họa **thiết kế nên có sau khi bổ sung constructor**; class `NoticeService` ở ví dụ legacy phía trên chưa định nghĩa constructor nhận hai tham số. Trong code thực tế, hãy thêm constructor thích hợp trước khi áp dụng cách này.

## 9. @InjectMocks không phải dependency injection framework

`@InjectMocks` được thiết kế để **giảm mã setup trong unit test**, không có nhiệm vụ xây một object graph hoàn chỉnh. So với Spring hoặc một DI framework đầy đủ, nó có những giới hạn quan trọng:

| Chủ đề | `@InjectMocks` | DI framework như Spring |
| --- | --- | --- |
| Mục tiêu | Lắp mock/spy đã khai báo vào một SUT trong test | Cấu hình và quản lý phụ thuộc ứng dụng |
| Tìm dependency | Dựa vào mock/spy trong phạm vi test | Theo bean definitions, component scanning, configuration... |
| Tự tạo đồ thị nhiều tầng | Không tự động dựng toàn bộ dependency graph | Có thể tạo và liên kết nhiều bean |
| Cấu hình qualifier, profile, scope | Không thay thế cơ chế này | Có hỗ trợ tùy framework |
| Báo lỗi thiếu dependency | Có thể không báo lỗi tiêm thiếu rõ ràng | Thường có kiểm tra cấu hình khi dựng context |
| Chi phí khởi động | Nhẹ, không cần application context | Có thể cần khởi tạo context |

Ví dụ, nếu `OrderService` cần `PaymentService`, còn `PaymentService` cần `BankClient`, việc khai báo:

```java
@Mock BankClient bankClient;
@InjectMocks OrderService orderService;
```

**không có nghĩa** Mockito sẽ tự tạo `PaymentService`, tiêm `BankClient` vào nó rồi đặt vào `OrderService`. Muốn kiểm tra riêng logic `OrderService`, ta thường mock chính `PaymentService` (hoặc interface của nó). Muốn chạy cả hai class thật, hãy tự lắp graph với những dependency cần thiết rồi kiểm tra ở tầng phù hợp.

Một số dự án dùng Spring Boot và `@MockBean` hoặc `@MockitoBean` (tùy phiên bản) để thay bean trong application context. Đó là **cơ chế tích hợp của framework**, không phải tác dụng của `@InjectMocks`. Nếu mục tiêu là unit test thuần, `MockitoExtension` và constructor injection thường nhanh, rõ hơn việc khởi động context.

## 10. @InjectMocks với @Spy: có thể dùng nhưng cần thận trọng

`@Spy` bọc đối tượng thật và theo mặc định gọi các method thật khi không stub. Mockito có thể cân nhắc spy là một đối tượng ứng viên cho injection; nó không chỉ xử lý các field `@Mock`.

Ví dụ:

```java
@Spy
PriceFormatter formatter = new PriceFormatter();

@Mock
InvoiceGateway gateway;

@InjectMocks
InvoiceService service;
```

Các tên class chỉ dùng để minh họa quan hệ. Với spy, cú pháp `when(spy.method()).thenReturn(...)` có thể gọi method thật **ngay lúc thiết lập stub**. Khi cần tránh tác dụng phụ, dùng dạng `doReturn(value).when(spy).method()`.

Thông thường, nếu `PriceFormatter` là class thuần, dễ tạo và có kết quả quyết định, bạn có thể truyền **instance thật** qua constructor mà không cần spy. Chỉ dùng spy khi thực sự cần quan sát hoặc thay một phần hành vi. Đừng spy SUT chỉ để verify phương thức nội bộ của chính nó; kiểu test đó thường dễ vỡ khi refactor.

## 11. Vòng đời annotation: MockitoExtension và openMocks

Với **JUnit 5**, cách phổ biến là:

```java
@ExtendWith(MockitoExtension.class)
class SomeServiceTest {
    @Mock SomeGateway gateway;
    @InjectMocks SomeService service;
}
```

Mockito Extension xử lý annotation cho mỗi test và hỗ trợ phát hiện những stub không được dùng theo cấu hình strictness thích hợp. Không cần gọi thêm `MockitoAnnotations.openMocks(this)` khi đã dùng extension trong cùng test, vì như vậy có thể làm setup trùng lặp.

Nếu không dùng extension, có thể tự khởi tạo annotation trong `@BeforeEach`:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class SomeServiceTest {
    @Mock SomeGateway gateway;
    @InjectMocks SomeService service;
    AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }
}
```

`AutoCloseable` được đóng sau test để hoàn tất vòng đời đúng cách. Ví dụ trên dành cho trường hợp tự quản lý Mockito; trong code dùng JUnit 5, **ưu tiên một cách khởi tạo nhất quán** thay vì kết hợp tùy tiện hai cơ chế.

## 12. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| `service` là `null` khi test bắt đầu | Chưa khởi tạo annotation/thiếu `MockitoExtension` hoặc `openMocks` | Bổ sung một cơ chế khởi tạo phù hợp |
| `NullPointerException` bên trong service | Thiếu dependency; Mockito không tiêm được hoặc đã dùng constructor nhưng một dependency bị `null` | Kiểm tra constructor, danh sách mock, khởi tạo SUT bằng tay nếu cần |
| Hai dependency cùng kiểu bị nhầm hoặc không tiêm | Khớp theo type bị mơ hồ, tên không khớp | Đặt tên mock theo field/property; tốt hơn là constructor tường minh |
| Field `final` không được gán | Field injection bỏ qua `final` | Constructor injection |
| Sau khi thêm constructor mới, test bắt đầu lỗi | Mockito chọn constructor lớn nhất hoặc bỏ qua setter/field sau khi tạo SUT | Kiểm tra đường khởi tạo; cân nhắc gọi `new` tường minh |
| Dùng `@InjectMocks` mà test vẫn gọi dịch vụ thật | Chưa thay đúng ranh giới I/O; SUT tự tạo dependency bên trong | Refactor thành constructor injection; mock port tương ứng |
| Test verify chi tiết mọi lời gọi | Test đang ràng buộc vào implementation | Chỉ verify hợp đồng có tác dụng phụ, kết hợp assert đầu ra |
| Test “xanh” nhưng service không thực sự chạy | Có thể đã mock chính SUT hoặc chỉ test các stub | Đảm bảo SUT là đối tượng thật, có assertion nghiệp vụ |

**Lưu ý về thứ tự setup:** nếu chọn `@InjectMocks`, hãy để Mockito Extension khởi tạo mock và SUT trước khi phương thức `@Test` chạy. Nếu bạn vừa dùng `@InjectMocks` vừa gán lại `service` trong `@BeforeEach`, đối tượng cuối cùng là đối tượng bạn tự gán; hãy dùng một kiểu nhất quán để người đọc không phải suy đoán.

## 13. Chọn cách tiêm phù hợp với bài test

Đây là những lựa chọn thường gặp:

| Trường hợp | Cách làm nên cân nhắc |
| --- | --- |
| Service nhỏ, constructor có các dependency mockable rõ ràng | `@InjectMocks` và `MockitoExtension` tiện, ít mã |
| Service có nhiều dependency cùng interface, có tham số cấu hình | Khởi tạo SUT bằng constructor tường minh |
| Legacy class chỉ có setter | `@InjectMocks` có thể tận dụng setter, đồng thời lên kế hoạch làm rõ dependency |
| Legacy class chỉ có field phụ thuộc | `@InjectMocks` có thể hỗ trợ field injection; refactor constructor khi có thể |
| Dependency có `final` field | Tiêm qua constructor |
| Cần khởi tạo nhiều tầng object thật | Tự tạo graph hoặc dùng đúng loại integration test |
| Cần kiểm tra HTTP/database thật hoạt động | Integration test/contract test, không trông đợi `@InjectMocks` chứng minh kết nối |

### Bài tập thực hành

Cho lớp `InvoiceService` phụ thuộc `InvoiceRepository` và hai `NotificationSender` (email chính và email dự phòng). Hãy thử:

1. Viết constructor nhận ba dependency và dùng `@Mock` cho từng dependency.
2. Khởi tạo `InvoiceService` một lần bằng `@InjectMocks`, một lần bằng `new InvoiceService(repository, primarySender, backupSender)`.
3. Thêm một constructor nhiều tham số hơn rồi quan sát sự rõ ràng của hai cách setup.
4. Kiểm tra yêu cầu: khi lưu hóa đơn thành công, gửi qua kênh chính; khi lưu lỗi, không gửi. Chỉ verify những tương tác này.
5. Thử đặt hai mock cùng kiểu và quan sát vì sao constructor tường minh tránh rủi ro phân giải nhầm vai trò.

Mục tiêu bài tập không phải tối đa hóa số annotation. Nó là **chứng minh logic hóa đơn được chạy thật, dependency được thay có chủ đích, và bài test vẫn dễ hiểu khi cấu trúc class thay đổi**.

## 14. Ghi nhớ

`@InjectMocks` là tiện ích hỗ trợ tiêm **mock/spy vào SUT thật**, theo thứ tự ưu tiên **constructor → setter → field**. Mockito không đảm bảo dựng toàn bộ graph hay phát hiện mọi dependency thiếu. Nếu constructor đã khởi tạo thành công, không nên mong Mockito tự tiếp tục tiêm bằng những cách còn lại. Field `static` và `final` không được xử lý bởi field injection, còn nhiều mock cùng kiểu cần đặc biệt cẩn thận.

Trong thiết kế Java dễ kiểm thử, **constructor injection tường minh** vẫn là điểm tựa vững nhất. Dùng `@InjectMocks` khi nó làm setup gọn hơn mà không che đi lựa chọn quan trọng. Dù dùng annotation hay tự gọi `new`, hãy stub tối thiểu và verify các tương tác có ý nghĩa nghiệp vụ để unit test cung cấp tín hiệu tốt và ít dễ vỡ khi refactor.
