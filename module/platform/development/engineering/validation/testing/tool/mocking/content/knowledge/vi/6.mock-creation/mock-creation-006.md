# Phân biệt đối tượng do @InjectMocks tạo với mock

> **Chương:** Khởi tạo mock. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Trong unit test Java, Mockito giúp cô lập phụ thuộc bằng test double, cấu hình phản hồi bằng stubbing, so khớp tham số và xác minh tương tác với `verify` hoặc `ArgumentCaptor`. Để sử dụng đúng công cụ, trước tiên phải phân biệt **đối tượng thật được Mockito hỗ trợ lắp ghép bằng `@InjectMocks`** với **đối tượng giả do `@Mock` tạo ra**.

## 1. Hiểu đúng chỉ trong một câu

**`@Mock` tạo một mock; `@InjectMocks` cố gắng tạo hoặc chuẩn bị một đối tượng thật rồi đưa các mock/spy đã khai báo trong test vào các phụ thuộc của đối tượng đó.**

Ví dụ:

```java
@Mock
PaymentGateway gateway;           // Mockito mock: hành vi mặc định là giả lập.

@Mock
ReceiptRepository repository;    // Mockito mock: hành vi mặc định là giả lập.

@InjectMocks
CheckoutService checkoutService; // SUT thật: phương thức nghiệp vụ chạy thật.
```

Trong đoạn trên, `checkoutService` **không trở thành mock** chỉ vì có chữ `Mocks` trong tên annotation. `@InjectMocks` được hiểu là *inject mocks into this object*: chỗ nhận dependency giả, chứ không phải chỗ tạo một mock khác.

Điều này liên quan trực tiếp đến cách viết kiểm thử:

- **Arrange:** stub một dependency, ví dụ `when(gateway.charge(...)).thenReturn(...)`.
- **Act:** gọi **phương thức thật** trên `checkoutService`.
- **Assert:** khẳng định kết quả thật của service.
- **Verify khi cần:** kiểm tra lệnh gửi tới dependency như `verify(repository).save(...)` nếu tương tác đó là yêu cầu nghiệp vụ.

Đừng cố stubbing `checkoutService` như thể nó là mock, hoặc `verify(checkoutService)` khi service chưa được biến thành spy/mock bằng cơ chế riêng.

## 2. Bảng so sánh @Mock, @InjectMocks và @Spy

| Tiêu chí | `@Mock` | `@InjectMocks` | `@Spy` |
| --- | --- | --- | --- |
| Đối tượng nhận annotation | Collaborator được thay thế bằng mock | **Đối tượng cần kiểm thử (SUT)**, thường là lớp thật | Đối tượng được theo dõi/chặn một phần hành vi |
| Kết quả thông thường | Mockito tạo đối tượng mock | Mockito cố khởi tạo SUT thật hoặc dùng instance sẵn có rồi cố tiêm các mock/spy tương ứng | Mockito tạo spy trên đối tượng/lớp được chỉ định |
| Khi gọi phương thức | Mặc định trả giá trị mặc định hoặc kết quả đã stub, không chạy logic thật của collaborator | **Chạy mã thực** của SUT | Mặc định có thể gọi phương thức thật |
| Có dùng `when(...).thenReturn(...)`? | Có, để stub lời gọi | Không dùng để stub chính SUT thông thường | Có thể, nhưng `when(spy.method())` có thể gọi phương thức thật khi thiết lập |
| Có dùng `verify(...)` trên đối tượng đó? | Có | Không, vì SUT thông thường không phải Mockito mock | Có |
| Có tự tạo toàn bộ đồ thị phụ thuộc? | Không | **Không**; chỉ cố tiêm các mock/spy hiện có theo quy tắc Mockito | Không |
| Vai trò trong test | Kiểm soát đầu ra/tương tác ở ranh giới | Thực thi hành vi cần bảo vệ | Khi cần hành vi thật của collaborator nhưng có kiểm soát một phần |

Chẳng hạn, khi muốn kiểm tra `CheckoutService.checkout` có lưu đúng biên nhận không, hãy gọi service thật rồi `verify(repository)`. Nếu thay cả `CheckoutService` bằng mock, một lời gọi `checkout` chưa stub sẽ không thực thi thuật toán cần kiểm thử; test dễ chỉ chứng minh rằng **mock trả lại chính dữ liệu test đã thiết lập**.

`@InjectMocks` cũng **không phải annotation của Spring** như `@Autowired` và không khởi tạo Spring application context. Mockito thực hiện một số chiến lược tiêm phụ thuộc phục vụ unit test; nó không thay thế dependency injection container đầy đủ.

## 3. Hình dung luồng khởi tạo trong JUnit Jupiter

```mermaid
flowchart TD
    A[JUnit Jupiter chạy test] --> B[MockitoExtension xử lý annotation]
    B --> C["@Mock PaymentGateway: mock"]
    B --> D["@Mock ReceiptRepository: mock"]
    C --> E["@InjectMocks CheckoutService: SUT thật"]
    D --> E
    E --> F["Gọi checkout(...): chạy logic thật"]
    F --> G["Gọi dependency: nhận phản hồi stub / ghi tương tác"]
    G --> H["assertEquals(...) và verify(repository) khi cần"]
```

Trong JUnit Jupiter, cách phổ biến là kích hoạt `MockitoExtension`:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    // Các trường @Mock, @InjectMocks...
}
```

Extension chuẩn bị các annotation Mockito theo vòng đời test. Nếu thiếu cơ chế khởi tạo, các field `@Mock` và `@InjectMocks` có thể vẫn là `null` khi truy cập, dù chúng có annotation. Một lựa chọn khác trong JUnit Jupiter là `MockitoAnnotations.openMocks(this)` ở giai đoạn setup và đóng `AutoCloseable` đúng lúc; **không cần dùng cả hai** khi extension đã đảm nhiệm việc khởi tạo.

Khi viết test mới, cũng có thể tránh annotation `@InjectMocks` hoàn toàn: khai báo `@Mock` cho dependency rồi tự tạo SUT bằng `new CheckoutService(gateway, repository)`. Cả hai cách đều kiểm tra mã thật.

## 4. Ví dụ Java hoàn chỉnh: đối tượng thật nhận hai mock

Giả sử dịch vụ checkout cần một cổng thanh toán và một kho biên nhận. Hãy đặt ví dụ sau trong `src/main/java/training/mockcreation/CheckoutService.java`; các kiểu package-private được khai báo cùng file để bài thực hành ngắn gọn. Ví dụ sử dụng Java 17 trở lên (vì có `record`).

```java
package training.mockcreation;

import java.util.Objects;

record Order(String id, long amountInCents) {
    Order {
        if (id == null || id.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

record Receipt(String orderId, String transactionId) {}

interface PaymentGateway {
    String charge(Order order);
}

interface ReceiptRepository {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptRepository repository;

    public CheckoutService(PaymentGateway gateway, ReceiptRepository repository) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        // Đây là logic thật, không bị @InjectMocks thay bằng lời gọi giả.
        String transactionId = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), transactionId);
        repository.save(receipt);
        return receipt;
    }
}
```

`CheckoutService` không tự tạo `HttpPaymentGateway` hay `JdbcReceiptRepository`. Hai interface là *seam* để test cung cấp mock; ở production, composition root hoặc DI container cung cấp implementation thật.

### 4.1. Test với @InjectMocks

Đặt test ở `src/test/java/training/mockcreation/CheckoutServiceTest.java`:

```java
package training.mockcreation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptRepository repository;

    @InjectMocks
    CheckoutService sut;

    @Test
    void checkoutThanhCongTraVaLuuBienNhan() {
        // Arrange: cấu hình dependency giả, KHÔNG stub SUT.
        Order order = new Order("O-1", 90_000);
        when(gateway.charge(order)).thenReturn("TX-101");

        // Act: chạy phương thức THẬT của CheckoutService.
        Receipt actual = sut.checkout(order);

        // Assert: kiểm tra kết quả nghiệp vụ.
        Receipt expected = new Receipt("O-1", "TX-101");
        assertEquals(expected, actual);

        // Verify: việc lưu biên nhận là yêu cầu nghiệp vụ.
        verify(repository).save(expected);
    }

    @Test
    void coThePhanBietSutThatVaMockTaiRuntime() {
        assertFalse(Mockito.mockingDetails(sut).isMock());
        assertTrue(Mockito.mockingDetails(gateway).isMock());
        assertTrue(Mockito.mockingDetails(repository).isMock());
    }

    @Test
    void donHangNullKhongDuocChamToiDependency() {
        assertThrows(NullPointerException.class, () -> sut.checkout(null));
        verifyNoInteractions(gateway, repository);
    }
}
```

Nhìn vào bằng chứng:

1. Lời gọi `sut.checkout(order)` đi vào thân phương thức `CheckoutService.checkout`, nên kết quả `Receipt` được tạo bởi code thật.
2. `when(gateway.charge(order)).thenReturn("TX-101")` chỉ thay kết quả nhận từ collaborator, không thay logic tính toán của SUT.
3. `verify(repository).save(expected)` là hợp lý vì yêu cầu “thanh toán thành công thì lưu đúng biên nhận”.
4. `Mockito.mockingDetails(sut).isMock()` trả `false` ở ví dụ này; ngược lại, các trường `@Mock` thực sự là Mockito mock.
5. Test `null` xác nhận SUT từ chối đầu vào trước khi tương tác với bất cứ collaborator nào. Nó không cần stubbing.

Không cần thêm `verify(gateway).charge(order)` chỉ vì có thể: nếu test đã xác nhận kết quả và việc lưu là contract, một lệnh verify dư có thể chỉ ràng buộc test vào cách cài đặt. Chỉ verify số lần/thứ tự gọi khi chúng thực sự thuộc quy tắc nghiệp vụ.

### 4.2. Cùng test đó khi tự khởi tạo SUT

`@InjectMocks` chủ yếu là tiện ích lắp ghép. Có thể bỏ annotation và viết tường minh như sau; các dependency vẫn là mock:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceExplicitTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptRepository repository;

    @Test
    void checkoutThanhCong() {
        CheckoutService sut = new CheckoutService(gateway, repository);
        Order order = new Order("O-2", 50_000);
        when(gateway.charge(order)).thenReturn("TX-202");

        Receipt receipt = sut.checkout(order);

        assertEquals(new Receipt("O-2", "TX-202"), receipt);
        verify(repository).save(receipt);
    }
}
```

Đoạn test này đặt trong cùng package và import JUnit/Mockito tương tự ví dụ `CheckoutServiceTest`. Ưu điểm của việc tự `new` là **mọi dependency bắt buộc hiển thị ngay tại chỗ tạo SUT**; thay đổi chữ ký constructor sẽ làm test không biên dịch, giúp phát hiện những thay đổi cần sửa fixture. `@InjectMocks` giúp test ngắn gọn khi việc lắp ghép đơn giản; không phải mặc định tốt hơn trong mọi dự án.

## 5. Mockito thực hiện @InjectMocks bằng cách nào?

`@InjectMocks` cố gắng khởi tạo hoặc lắp ghép đối tượng được gắn annotation bằng các mock/spy **đã có trong test**. Mockito có các chiến lược tiêm phụ thuộc theo thứ tự ưu tiên, không tự quét ứng dụng hoặc tạo tất cả dependency còn thiếu.

| Chiến lược | Ý tưởng | Điều cần lưu ý |
| --- | --- | --- |
| **Constructor injection** | Thử constructor phù hợp, ưu tiên constructor có nhiều tham số nhất; lấy các mock tương ứng để truyền vào | Nếu một tham số tham chiếu không tìm được mock phù hợp, có thể bị truyền `null`; nếu tạo object thành công, Mockito không tiếp tục thử các chiến lược khác chỉ để “lấp hết” trường. |
| **Setter/property injection** | Khi phù hợp, tìm setter cho các dependency và tiêm mock/spy theo kiểu dữ liệu, có thể phân biệt theo tên | Chỉ hữu ích với đối tượng có setter tương ứng; không đảm bảo tiêm hết mọi trường. |
| **Field injection** | Khi phù hợp, tiêm vào trường instance theo kiểu dữ liệu và tên | Không tiêm các trường `static` hoặc `final` như một DI container; trùng kiểu/nhầm tên có thể khiến kết quả không như mong đợi. |

Các chi tiết chọn constructor và khả năng inject phụ thuộc phiên bản Mockito và dạng class. Không dựa vào một thuật toán suy đoán để che thiết kế khó hiểu; dùng **constructor injection tường minh** cho dependency bắt buộc là cách chắc chắn nhất để giữ đối tượng ở trạng thái hợp lệ.

### 5.1. Cạm bẫy “không có mock thì Mockito sẽ tự tạo”

Ví dụ service cần thêm `AuditPublisher`:

```java
final class OrderWorkflow {
    private final PaymentGateway gateway;
    private final AuditPublisher auditPublisher;

    OrderWorkflow(PaymentGateway gateway, AuditPublisher auditPublisher) {
        this.gateway = gateway;
        this.auditPublisher = auditPublisher;
    }
}

interface AuditPublisher {
    void published(String eventId);
}
```

Nếu test chỉ khai báo `@Mock PaymentGateway gateway` và `@InjectMocks OrderWorkflow sut`, **không thể giả định `auditPublisher` được tạo và tiêm tự động**. Với constructor injection, tham số reference không được tìm thấy có thể nhận `null`. Nếu sau đó SUT gọi `auditPublisher.published(...)`, test có thể gặp `NullPointerException`.

Cách tốt hơn là khai báo rõ `@Mock AuditPublisher auditPublisher` khi test cần dependency đó, hoặc tự tạo SUT và đưa đủ collaborator vào constructor:

```java
OrderWorkflow sut = new OrderWorkflow(gateway, auditPublisher);
```

Thêm `Objects.requireNonNull(auditPublisher, "auditPublisher")` trong constructor sẽ giúp phát hiện lỗi wiring từ sớm, thay vì để nó xuất hiện ngẫu nhiên ở nhánh nghiệp vụ khác.

### 5.2. Có nhiều mock cùng một kiểu dữ liệu

Giả sử:

```java
interface MessageSender {
    void send(String message);
}

final class Notifications {
    MessageSender billingSender;
    MessageSender marketingSender;
}
```

Nếu test có hai `@Mock MessageSender`, việc tiêm qua field/setter có thể cần **tên trường** để phân biệt. Dùng tên khớp với vai trò (`billingSender` và `marketingSender`) và tránh mong chờ Mockito suy luận ý nghĩa nghiệp vụ từ kiểu giống nhau. Khi wiring không rõ hoặc có nhiều collaborator cùng type, **tự gọi constructor** (nếu thiết kế có constructor phù hợp) thường dễ đọc và đáng tin cậy hơn.

Ví dụ minh họa cách đặt tên:

```java
@Mock MessageSender billingSender;
@Mock MessageSender marketingSender;

@InjectMocks Notifications notifications;
```

Không dùng các giả định về tên để thay cho kiểm tra hành vi. Nếu mục tiêu là xác minh thông báo thanh toán dùng đúng sender, test nên kiểm tra tương tác với `billingSender` và không gửi qua `marketingSender` theo yêu cầu cụ thể.

## 6. Những phép dùng sai thường xuất hiện

### 6.1. Cố stub SUT đang gắn @InjectMocks

```java
// Sai ý tưởng: sut là object thật, không phải Mockito mock.
when(sut.checkout(order)).thenReturn(new Receipt("O-1", "FAKE"));
```

Ở đây Mockito **không biến** `sut.checkout(order)` thành lời gọi giả. Lời gọi đó được Java thực thi trước khi Mockito hoàn tất stubbing, nên nó có thể gọi các dependency, tạo side effect hoặc làm test ném ngoại lệ. Sau đó Mockito còn có thể báo `MissingMethodInvocationException` vì `when(...)` không nhận được lời gọi mock hợp lệ.

Thay bằng:

```java
when(gateway.charge(order)).thenReturn("TX-101");
Receipt actual = sut.checkout(order);
assertEquals(new Receipt(order.id(), "TX-101"), actual);
```

Bằng cách này, test kiểm tra thuật toán thật và chỉ kiểm soát cổng thanh toán.

### 6.2. Verify chính SUT như một mock

```java
// Sai: nếu sut chỉ có @InjectMocks thì không phải mock.
verify(sut).checkout(order);
```

Mockito có thể báo `NotAMockException`. Hãy xác minh kết quả qua `assertEquals(...)`; nếu cần kiểm tra rằng SUT yêu cầu lưu, dùng `verify(repository).save(...)`. Điều quan trọng không phải “số phương thức trên SUT đã được gọi” mà là hành vi SUT tạo ra.

Nếu **cố ý** tạo spy cho SUT bằng `@Spy` kết hợp setup phù hợp, khi đó nó có thể là đối tượng để `verify`. Nhưng spy SUT chỉ để đếm lời gọi nội bộ thường khiến test giòn, đặc biệt khi refactor.

### 6.3. Mong @InjectMocks sinh mock cho mọi field

```java
@InjectMocks CheckoutService sut;
// Thiếu @Mock PaymentGateway và @Mock ReceiptRepository.
```

Mockito không có nhiệm vụ tự khởi tạo một đồ thị mock đầy đủ. Tùy constructor và cấu trúc class, việc khởi tạo có thể thất bại, hoặc SUT thiếu dependency và lỗi khi dùng. Khai báo rõ các mock cần thiết và xem lỗi wiring là tín hiệu cần sửa fixture.

### 6.4. Nghĩ @InjectMocks là Spring @Autowired

`@InjectMocks` không tìm bean từ application context, không xử lý `@Qualifier` theo container Spring và không tự nạp file cấu hình môi trường. Trong unit test Mockito thuần, **bạn làm chủ việc tạo test double**.

Ngược lại, với test của Spring dùng `@Autowired`/test context, cơ chế inject có thể do Spring quyết định và annotation mock dành cho Spring tùy phiên bản/framework. Không trộn hai cách setup rồi nghĩ chúng luôn tương đương.

### 6.5. Nhầm giữa mock và spy khi cần chạy code thật

Nếu dùng:

```java
@Mock CheckoutService sut;
```

thì `sut` là **mock của CheckoutService**, thường **không chạy logic thật** của `checkout`. Đây hiếm khi là cách đúng để unit test chính `CheckoutService`.

Nếu dùng:

```java
@InjectMocks CheckoutService sut;
```

thì `sut` là object thật nhận dependency mock.

Nếu dùng spy lên một đối tượng thật, Mockito có thể gọi code thật khi chưa được stub; đặc biệt `when(spy.method())` có thể gọi phương thức thật **ngay lúc cấu hình**. Dùng `doReturn(value).when(spy).method()` trong những trường hợp cần tránh lời gọi thật, nhưng cân nhắc lại nếu spy chỉ nhằm che thiết kế thiếu ranh giới.

## 7. Khi nào nên chọn @InjectMocks và khi nào tự new?

| Tình huống | Lựa chọn thường rõ ràng hơn | Vì sao |
| --- | --- | --- |
| SUT nhỏ, constructor nhận 1–3 dependency, mọi mock được khai báo rõ | `@InjectMocks` hoặc tự `new` đều ổn | Annotation giảm chút boilerplate; constructor hiển thị wiring. |
| SUT có nhiều constructor, optional dependency hoặc overload dễ nhầm | Tự `new SUT(deps...)` | Đường khởi tạo minh bạch, phát hiện thay đổi constructor khi biên dịch. |
| Nhiều dependency cùng một interface | Tự lắp ghép bằng constructor | Tránh suy đoán cách chọn theo tên trong setter/field injection. |
| Một vài dependency là value object/cấu hình thật, một vài cái cần mock | Tự `new` với cả giá trị thật và mock | `@InjectMocks` không tự cung cấp mọi tham số cấu hình, đặc biệt kiểu không mockable. |
| SUT được dựng qua builder/factory có quy tắc nghiệp vụ | Dùng đúng factory hoặc constructor phục vụ production | Test phản ánh quá trình tạo đối tượng hợp lệ. |
| Muốn dùng Mockito annotations để khởi tạo các mock | `@Mock` với `MockitoExtension` | Không bắt buộc phải có `@InjectMocks`. |
| Muốn kiểm thử bản thân logic của collaborator | Dùng collaborator thật làm SUT của test riêng | Không dùng mock để “kiểm tra” thuật toán của đối tượng đang bị mock. |

Không có quy tắc “cứ dùng Mockito là phải dùng `@InjectMocks`”. Nhiều test tốt chỉ cần `mock(...)` hoặc `@Mock` rồi tự khởi tạo SUT. Việc cố ép Mockito tự chọn constructor không mang lại lợi ích nếu test trở nên khó hiểu.

## 8. @InjectMocks có kiểm tra tính đầy đủ của injection không?

**Không nên xem `@InjectMocks` là công cụ xác minh dependency graph.** Mockito có thể không báo lỗi chỉ vì một dependency không tiêm được. Trường hợp thất bại sẽ thể hiện khác nhau tùy việc tạo object, constructor và cách dùng nó về sau.

Vì vậy, nên kết hợp:

1. **Constructor injection cho dependency bắt buộc**, có thể kiểm tra `Objects.requireNonNull` để fail sớm khi wiring thiếu.
2. **Test chỉ mô tả hành vi quan sát được**, gồm kết quả và side effect thiết yếu.
3. **Lắp ghép SUT tường minh** khi có nhiều lựa chọn constructor, kiểu phụ thuộc trùng nhau hoặc dependency đặc biệt.
4. **Integration test** ở nơi kiểm tra wiring thật của ứng dụng nếu dùng DI container; unit test Mockito không thể chứng minh mọi bean và cấu hình production đều đúng.

Ví dụ một test chỉ dùng `assertNotNull(sut)` sau `@InjectMocks` **không đủ** để khẳng định mọi dependency đã được đưa vào. Một đối tượng có thể tồn tại dù collaborator thiết yếu vẫn là `null`.

## 9. Liên hệ với matcher, verify và ArgumentCaptor

Phân biệt SUT thật với mock ảnh hưởng tới ba nhóm kỹ thuật Mockito thường học tiếp:

### 9.1. Argument matcher áp dụng ở lời gọi mock

Giả sử cổng thanh toán nhận thêm currency:

```java
when(gateway.charge(eq(order), eq("VND"))).thenReturn("TX-101");
```

Đây là **ví dụ cú pháp** khi `PaymentGateway` có overload `charge(Order, String)`; nó không nằm trong phiên bản interface một tham số của ví dụ chính.

Nếu dùng `any()`, `eq(...)` cho một đối số thì các đối số khác trong cùng lời gọi Mockito cũng phải dùng matcher, chẳng hạn `eq(order)` thay vì trộn raw `order` với `anyString()`. Ưu tiên giá trị chính xác khi test cần bảo vệ currency đúng.

### 9.2. Verify phụ thuộc nếu tương tác là contract

Ví dụ khi thất bại không được lưu:

```java
when(gateway.charge(order)).thenThrow(new IllegalStateException());
assertThrows(IllegalStateException.class, () -> sut.checkout(order));
verifyNoInteractions(repository);
```

Đây là test của **hành vi thực** ở SUT. Nếu yêu cầu chỉ là trả tổng tiền đúng, ưu tiên `assertEquals` thay vì verify mọi lời gọi getter/utility nội bộ.

### 9.3. ArgumentCaptor dùng để xem object SUT gửi cho mock

Nếu `Receipt` được SUT tạo trong phương thức `checkout`, muốn kiểm tra riêng hai trường:

```java
ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
verify(repository).save(captor.capture());

Receipt saved = captor.getValue();
assertEquals("O-1", saved.orderId());
assertEquals("TX-101", saved.transactionId());
```

Dùng import `org.mockito.ArgumentCaptor`. Ví dụ này giả định mock repository đã được truyền vào SUT và phương thức `checkout` đã chạy thành công. Với `Receipt` là record có `equals` hữu ích, `verify(repository).save(expected)` thường ngắn và rõ hơn; không cần captor nếu nó không làm test diễn đạt yêu cầu tốt hơn.

**Mấu chốt:** `@InjectMocks` chỉ hỗ trợ **wiring**. Stubbing, matcher và verify vẫn được thực hiện trên **mock collaborator**; các assertion kiểm tra hành vi trên **SUT thật**.

## 10. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Field `@Mock`/`@InjectMocks` là `null` khi test chạy | Không kích hoạt `MockitoExtension` hoặc `openMocks` | Dùng đúng cơ chế khởi tạo annotation theo runner của JUnit. |
| `NotAMockException` khi `verify(sut)` | `sut` là object thật được đánh dấu `@InjectMocks` | Assert output hoặc verify dependency mock. |
| `MissingMethodInvocationException` từ `when(sut.realMethod())` | Đang stubbing phương thức thật của SUT | Stub lời gọi lên dependency mock, rồi gọi SUT thật. |
| `NullPointerException` bên trong SUT | Dependency không được tiêm hoặc chính logic xử lý null không đúng | Kiểm tra constructor, các `@Mock`, các tham số bắt buộc, dữ liệu test; đừng mặc định lỗi Mockito. |
| Mockito không chọn đúng collaborator cùng kiểu | Mock trùng kiểu/tên hoặc constructor injection mơ hồ | Đặt tên rõ ràng hoặc tự lắp ghép SUT theo constructor. |
| Test xanh nhưng chỉ assert giá trị đã cấu hình trong mock SUT | Đối tượng nghiệp vụ đã bị mock luôn | Dùng SUT thật và chỉ mock dependency ngoài. |
| `UnnecessaryStubbingException` với MockitoExtension | Có stub không được dùng | Bỏ stub thừa, chuyển setup gần test cần nó. |
| `Wanted but not invoked` với repository | SUT không gọi repo hoặc verify sai mock/tham số | Xem contract và hành vi SUT; sửa test hoặc logic thực theo yêu cầu. |
| Test fail sau refactor chỉ vì thứ tự gọi nội bộ đổi | Quá nhiều `verify`/`InOrder` không thuộc yêu cầu | Ưu tiên kết quả và side effect quan sát được; chỉ giữ tương tác quan trọng. |

Các lỗi về Java agent, Byte Buddy hay khả năng mock lớp `final` là **vấn đề môi trường/mock maker** riêng. Chúng không thay đổi ý nghĩa của `@InjectMocks`: annotation này vẫn chỉ chỉ định đối tượng nhận các dependency trong test, không tự động biến SUT thành Mockito mock.

## 11. Bài thực hành tự kiểm tra

### Bài A — Đoán hành vi trước khi chạy

Với các khai báo:

```java
@Mock PaymentGateway gateway;
@Mock ReceiptRepository repository;
@InjectMocks CheckoutService sut;
```

Hãy trả lời:

1. Phương thức `sut.checkout(order)` có chạy logic Java trong `CheckoutService` không?
2. Nếu gọi `verify(sut).checkout(order)` thì có thể gặp vấn đề gì?
3. Nếu không khai báo `@Mock ReceiptRepository repository`, có thể kết luận Mockito tự tạo repository cho SUT không?
4. Nếu test chỉ `when(gateway.charge(order)).thenReturn("TX-1")` rồi không gọi `sut.checkout(order)`, test đã kiểm tra hành vi SUT chưa?

**Đáp án định hướng:** (1) Có; (2) SUT thông thường không phải mock nên `verify` không hợp lệ; (3) Không; (4) Chưa — đó mới là thiết lập phản hồi của dependency.

### Bài B — Viết hai cách setup tương đương

Viết hai test JUnit cho kịch bản “checkout thành công tạo và lưu biên nhận”:

- Test thứ nhất sử dụng `@Mock`, `@InjectMocks` và `MockitoExtension`.
- Test thứ hai chỉ dùng `@Mock` với `MockitoExtension` rồi tự `new CheckoutService(gateway, repository)`.

Hai test phải khẳng định cùng kết quả và kiểm tra đúng side effect. Không cần verify cả số lần gọi của mọi collaborator.

### Bài C — Phát hiện dependency bị thiếu

Thêm `AuditPublisher` làm dependency bắt buộc cho `CheckoutService`, và thêm lời gọi audit sau khi lưu biên nhận. Viết một test có `@InjectMocks` nhưng quên khai báo audit mock; mô tả kết quả có thể xảy ra. Sau đó sửa bằng cách khai báo dependency đầy đủ hoặc tạo SUT tường minh và đưa giá trị vào constructor.

Đảm bảo thêm `Objects.requireNonNull(auditPublisher)` nếu service không thể hoạt động hợp lệ khi thiếu publisher.

### Bài D — Lựa chọn đúng công cụ

Với mỗi mục tiêu, chọn **mock, @InjectMocks, spy, fake** hoặc dùng đối tượng thật:

| Mục tiêu | Hướng giải quyết thường phù hợp |
| --- | --- |
| Kiểm tra thuật toán tính tổng tiền của `PriceCalculator` | Tạo `PriceCalculator` thật, assert kết quả; có thể không cần Mockito. |
| Giả lập cổng thanh toán trả mã `TX-101` | Dùng stub/mock cho `PaymentGateway`. |
| Kiểm tra service gọi `ReceiptRepository.save` với dữ liệu đúng | Service thật được tạo bằng constructor hoặc `@InjectMocks`; verify repository mock, dùng captor nếu cần. |
| Mô phỏng một kho dữ liệu hoạt động được mà không cần DB | Dùng fake repository trong bộ nhớ. |
| Cần giữ hành vi thật của collaborator, chỉ thay một phần | Cân nhắc spy với hiểu biết về lời gọi thật và side effect. |

### Checklist trước khi dùng @InjectMocks

- [ ] SUT là lớp thật có hành vi cần test, không phải collaborator cần stub.
- [ ] Mọi dependency quan trọng đã được khai báo `@Mock`/`@Spy` hoặc được cung cấp tường minh.
- [ ] JUnit Jupiter đã kích hoạt `MockitoExtension` hoặc cách mở mock tương đương.
- [ ] Có chủ đích chọn `@InjectMocks` thay vì `new` để giữ fixture dễ đọc.
- [ ] Không mặc định `@InjectMocks` chứng minh mọi dependency đã được tiêm.
- [ ] Chỉ stubbing các dependency giả và chỉ verify tương tác là một phần contract.
- [ ] Test đánh giá kết quả của **logic thật**, không chỉ lặp lại giá trị đã cấu hình trên mock.

**Kết luận:** `@Mock` tạo collaborator giả để điều khiển phản hồi và kiểm tra tương tác. `@InjectMocks` hỗ trợ đưa những collaborator đó vào **SUT thật**; nó không biến SUT thành mock, không thay thế DI container và không bảo đảm wiring đầy đủ. Khi còn nghi ngờ về cách tiêm dependency, tự tạo SUT qua constructor thường giúp test rõ ràng hơn. Unit test bền vững là test chạy logic thật ở nơi cần kiểm tra và chỉ giả lập ranh giới bên ngoài.

