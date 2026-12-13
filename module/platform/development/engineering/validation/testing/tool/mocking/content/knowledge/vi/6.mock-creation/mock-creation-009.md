# Tổ chức mock theo từng test và tránh trạng thái dùng chung

> **Khởi tạo mock — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, Mockito giúp thay các phụ thuộc của đối tượng cần kiểm thử (*SUT*) bằng test double để điều khiển stubbing, dùng argument matcher, `verify` và `ArgumentCaptor`. Tuy nhiên, nếu một mock được dùng chung giữa nhiều test, những lời gọi, stub hoặc thay đổi trạng thái của test trước có thể ảnh hưởng đến test sau. Bài này hướng dẫn tạo **mock và SUT độc lập cho từng test**, hiểu vòng đời của JUnit 5/Mockito, và thiết kế fixture đủ gọn để kiểm thử kết quả lẫn tương tác có ý nghĩa mà không phụ thuộc thứ tự chạy.

## 1. Vì sao mỗi test cần một điểm xuất phát riêng?

Giả sử `CheckoutService` phụ thuộc vào `PriceCatalog` và `PaymentGateway`. Một kịch bản muốn catalog trả `100.00`, kịch bản khác muốn `200.00`; một kịch bản cần xác nhận đã thanh toán, kịch bản lỗi lại cần xác nhận không thanh toán. Nếu cả hai dùng chung một mock, chúng có nguy cơ chia sẻ **stubbing** và lịch sử **invocation**.

```mermaid
flowchart TD
    A[JUnit chạy test] --> B[Test A]
    A --> C[Test B]
    B --> D[Mock riêng A]
    B --> E[SUT riêng A]
    C --> F[Mock riêng B]
    C --> G[SUT riêng B]
    D --> E
    F --> G
```

Một bài test đáng tin cậy nên có thể chạy **một mình, cùng cả suite hoặc với thứ tự khác** mà vẫn cho cùng kết quả khi mã sản phẩm không thay đổi. Để đạt được điều đó, mỗi test cần sở hữu dữ liệu thiết lập của nó, hoặc chỉ đọc dữ liệu bất biến dùng chung.

| Đối tượng | Có thể dùng chung không? | Lý do |
| --- | --- | --- |
| Mock Mockito có thể được stub/verify | **Nên tạo mới cho mỗi test** | Giữ riêng stubbing và lịch sử invocation. |
| SUT có trạng thái thay đổi | **Nên tạo mới cho mỗi test** | Tránh một test để lại trạng thái cho test khác. |
| Fake repository dùng `Map` có thể ghi | **Nên tạo mới cho mỗi test** | Dữ liệu lưu trong fake thuộc từng kịch bản. |
| Spy trên đối tượng mutable | **Nên tạo mới cho mỗi test** | Spy có thể chạy phương thức thật và thay đổi dữ liệu. |
| Hằng số bất biến | **Có thể dùng chung** | Không chứa trạng thái thay đổi của test. |
| Cấu hình hoặc test fixture bất biến | **Có thể dùng chung nếu thật sự bất biến** | Các test không sửa được dữ liệu của nhau. |

**Lưu ý về từ ngữ:** đối tượng được tạo bằng `Mockito.mock(...)` có thể đóng vai trò *stub* khi chỉ trả dữ liệu, hoặc *mock* dùng để xác minh tương tác. Dù dùng theo vai trò nào, mỗi test vẫn cần kiểm soát độc lập trạng thái của đối tượng thay thế.

## 2. Vòng đời mặc định của JUnit 5 và Mockito

JUnit Jupiter mặc định dùng **`@TestInstance(Lifecycle.PER_METHOD)`**: tạo **một instance lớp test mới cho mỗi phương thức test**. Các instance field bình thường vì thế không phải trạng thái dùng chung giữa các test. `@BeforeEach` chạy trước mỗi lần thực thi test; `@AfterEach` chạy sau test, kể cả khi nó thất bại theo luồng thực thi thông thường.

Khi tích hợp Mockito bằng `@ExtendWith(MockitoExtension.class)`, extension xử lý các field `@Mock` cho từng lượt chạy test và hỗ trợ vòng đời/strict stubbing của Mockito. Bạn không cần gọi thủ công `MockitoAnnotations.openMocks(this)` nếu đã dùng extension này.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;

    // Với lifecycle mặc định, mỗi test có instance lớp test riêng;
    // MockitoExtension khởi tạo các mock cho mỗi lượt chạy.
}
```

`@Mock` chỉ tạo cộng tác viên giả; nó **không tự tạo SUT** nếu bạn không có `@InjectMocks` hoặc không khởi tạo SUT. Một cách rõ ràng là dùng constructor injection trong mã sản phẩm và `new` SUT tại `@BeforeEach`.

| Mốc | Điều diễn ra |
| --- | --- |
| Chuẩn bị test | JUnit tạo instance test theo lifecycle; MockitoExtension khởi tạo mock ở lượt chạy tương ứng. |
| `@BeforeEach` | Tạo SUT bằng những mock đã được cung cấp; thiết lập dữ liệu nền nếu mọi test thực sự dùng. |
| Thân `@Test` | Stub dữ liệu *của kịch bản*, gọi SUT thật, assert kết quả rồi verify tương tác cần thiết. |
| Kết thúc test | Extension hoàn tất lifecycle/validation của Mockito; lần chạy test khác có mock và SUT độc lập. |

Nếu chuyển sang `@TestInstance(PER_CLASS)`, cùng một instance lớp test được giữ qua các phương thức, vì vậy **các field thường của lớp test có thể tồn tại giữa những test**. `@BeforeEach` vẫn chạy trước từng test; cần khởi tạo lại SUT và mọi trạng thái mutable. Cách ít bất ngờ nhất cho người mới là giữ lifecycle mặc định `PER_METHOD`.

## 3. Ví dụ hoàn chỉnh: `@Mock`, `@BeforeEach` và SUT thật

Ví dụ sau dùng **JUnit 5 + `mockito-junit-jupiter`**. Trong mã ứng dụng, `PriceCatalog` là nguồn dữ liệu giá và `PaymentGateway` là ranh giới có hiệu ứng thanh toán. Chúng được inject vào `CheckoutService` thật.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface PaymentGateway {
        void charge(String orderId, BigDecimal total);
    }

    record Receipt(String orderId, BigDecimal total) { }

    static final class CheckoutService {
        private final PriceCatalog catalog;
        private final PaymentGateway gateway;

        CheckoutService(PriceCatalog catalog, PaymentGateway gateway) {
            this.catalog = catalog;
            this.gateway = gateway;
        }

        Receipt checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }

            BigDecimal total = catalog.priceOf(sku)
                    .multiply(BigDecimal.valueOf(quantity));
            gateway.charge(orderId, total);
            return new Receipt(orderId, total);
        }
    }

    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Mỗi test có SUT dùng các mock của đúng lượt test này.
        sut = new CheckoutService(catalog, gateway);
    }

    @Test
    void tinh_tong_tien_va_yeu_cau_thanh_toan() {
        // Arrange: chỉ stub dữ liệu mà test này sử dụng.
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        // Act.
        Receipt receipt = sut.checkout("ORD-17", "BOOK", 2);

        // Assert kết quả trước, sau đó verify hiệu ứng quan trọng.
        assertEquals("ORD-17", receipt.orderId());
        assertEquals(new BigDecimal("250.00"), receipt.total());
        verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
    }

    @Test
    void tu_choi_so_luong_khong_hop_le() {
        // Test này không stub priceOf vì nhánh validation không đọc giá.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout("ORD-18", "BOOK", 0)
        );

        assertEquals("quantity must be positive", error.getMessage());
        verifyNoInteractions(gateway);
    }

    @Test
    void su_dung_gia_cua_chinh_kich_ban_nay() {
        when(catalog.priceOf("PEN"))
                .thenReturn(new BigDecimal("20.00"));

        Receipt receipt = sut.checkout("ORD-19", "PEN", 3);

        assertEquals(new BigDecimal("60.00"), receipt.total());
        verify(gateway).charge("ORD-19", new BigDecimal("60.00"));
    }
}
```

Đây là ví dụ Java **17+** vì dùng `record`; nếu đang dùng Java cũ hơn, thay `Receipt` bằng lớp bất biến có constructor và getter. Khi cấu hình môi trường, cần có JUnit Jupiter, Mockito core và phần tích hợp `mockito-junit-jupiter` phiên bản tương thích. Tùy hệ thống build, test chạy qua Maven Surefire hoặc Gradle test.

Các ý cần rút ra từ ví dụ:

1. `catalog` và `gateway` là **field instance có `@Mock`**, không phải `static`.
2. `sut` được dựng trong `@BeforeEach`, nên mỗi test có đối tượng nghiệp vụ thật kết nối với các mock của riêng mình.
3. Stubbing nằm trong **đúng test cần dữ liệu đó**. Test validation không đặt stub mà nó không sử dụng.
4. Assertion chứng minh biên nhận đúng; verification chỉ kiểm tra hiệu ứng thanh toán qua ranh giới bên ngoài.
5. Thứ tự chạy ba test không quyết định giá hay lịch sử lời gọi của test khác.

Test thứ hai dùng `verifyNoInteractions(gateway)` vì nghiệp vụ yêu cầu **không được thu tiền khi số lượng không hợp lệ**. Trong nhiều trường hợp, chỉ cần `verify(gateway, never()).charge(...)` với matcher phù hợp. Không cần xác minh tất cả lời gọi của `PriceCatalog` nếu chỉ quan tâm kết quả cuối cùng.

## 4. Cách làm dễ lỗi: mock và stub dùng chung

Một số người đặt mock vào `static` để “tiết kiệm” khởi tạo:

```java
// Ví dụ phản diện: KHÔNG nên áp dụng cho unit test độc lập.
class FragileCheckoutTest {
    static final PriceCatalog CATALOG = mock(PriceCatalog.class);
    static final PaymentGateway GATEWAY = mock(PaymentGateway.class);

    @Test
    void scenarioA() {
        when(CATALOG.priceOf("BOOK"))
                .thenReturn(new BigDecimal("100.00"));
        // Chạy SUT; mock có thể tích lũy invocation.
    }

    @Test
    void scenarioB() {
        // Có thể nhìn thấy stub hoặc invocation do scenarioA để lại.
        // verify(GATEWAY) có thể bị ảnh hưởng bởi lời gọi từ test khác.
    }
}
```

`static final` chỉ ngăn **gán lại tham chiếu**, không làm nội dung mock trở thành bất biến. Cả cấu hình `when(...).thenReturn(...)` lẫn lịch sử lời gọi của mock đều là trạng thái có thể thay đổi. Lỗi khó chẩn đoán hơn nếu test chạy song song hoặc test bị chạy lại nhiều lần trong cùng JVM.

Ngay cả khi không dùng `static`, đặt một mock trong một *shared test fixture* có vòng đời dài hơn một test, hoặc giữ nó trong singleton của test, cũng gây cùng loại rủi ro.

**Thay thế đơn giản:** dùng instance field với `@Mock` trong lớp test JUnit 5 lifecycle mặc định, hoặc khai báo mock local trong mỗi `@Test`:

```java
@Test
void independentExample() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    CheckoutService sut = new CheckoutService(catalog, gateway);

    when(catalog.priceOf("BOOK"))
            .thenReturn(new BigDecimal("125.00"));

    assertEquals(new BigDecimal("125.00"),
            sut.checkout("ORD-1", "BOOK", 1).total());
}
```

Đoạn code rút gọn này sử dụng các kiểu `PriceCatalog`, `PaymentGateway` và `CheckoutService` đã giới thiệu ở ví dụ trước; cần import `Mockito.mock`. Dạng biến local dễ đọc khi chỉ có một hoặc hai test đơn giản. Khi nhiều test cùng phụ thuộc SUT, `@BeforeEach` giúp giảm lặp mà vẫn bảo đảm cô lập.

## 5. Chia sẻ **cách tạo** fixture, không chia sẻ **trạng thái** fixture

Để tránh lặp code, có thể dùng một helper tạo object mới cho mỗi lời gọi:

```java
private CheckoutService newService(PriceCatalog catalog,
                                   PaymentGateway gateway) {
    return new CheckoutService(catalog, gateway);
}

@Test
void exampleWithFactoryMethod() {
    PriceCatalog catalog = mock(PriceCatalog.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    CheckoutService sut = newService(catalog, gateway);
    // Stub, act, assert của riêng kịch bản.
}
```

Helper chỉ **tạo object** hoặc trả dữ liệu bất biến; nó không lưu mock vào static field. Các kiểu đã định nghĩa trong ví dụ chính có thể dùng lại khi triển khai helper này. Có thể dùng object mother, builder hoặc phương thức tạo dữ liệu test nếu giúp mô tả bối cảnh rõ ràng.

Nếu dùng một fake repository để kiểm tra trạng thái, cũng nên tạo fake mới cho từng test:

```java
final class InMemoryOrderRepository {
    private final Map<String, String> orders = new HashMap<>();

    void save(String id, String status) {
        orders.put(id, status);
    }

    String statusOf(String id) {
        return orders.get(id);
    }
}

@Test
void storeOrderInFake() {
    InMemoryOrderRepository repository = new InMemoryOrderRepository();
    repository.save("ORD-1", "PAID");

    assertEquals("PAID", repository.statusOf("ORD-1"));
}
```

`Map`/`HashMap` trong snippet yêu cầu import `java.util.Map` và `java.util.HashMap`. Ví dụ minh họa quyền sở hữu dữ liệu của test: fake có trạng thái trong bộ nhớ nhưng trạng thái chỉ tồn tại trong test tạo ra nó. Trong unit test nghiệp vụ thực, test nên gọi SUT để thay đổi fake rồi assert trạng thái fake, thay vì chỉ test trực tiếp phương thức `save` của fake như minh họa cơ chế ở trên.

## 6. `@BeforeEach` nên làm gì và không nên làm gì?

`@BeforeEach` thích hợp để khởi tạo SUT và các fixture **dùng trong mọi test**. Tuy nhiên, đưa toàn bộ stubbing vào `@BeforeEach` có thể tạo các stub không cần thiết:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(catalog, gateway);

    // Không nên đưa vào đây nếu một số test không tra giá:
    // when(catalog.priceOf("BOOK"))
    //         .thenReturn(new BigDecimal("125.00"));
}
```

Trong cấu hình strict stubbing của Mockito (thường gặp khi dùng `MockitoExtension`), stub không được dùng có thể bị báo `UnnecessaryStubbingException`. Với test validation, yêu cầu “không đụng catalog” chính là lý do không nên stub trước. Giải pháp tốt nhất là **đặt `when(...).thenReturn(...)` trong từng test cần nó**.

Chỉ đưa stub vào setup chung khi tất cả kịch bản đều dựa vào hành vi ấy; cân nhắc tách lớp test theo hành vi nếu setup ngày càng dài. Tránh dùng `lenient()` đại trà để tắt cảnh báo; nó có thể che việc test bố trí sai dữ liệu.

## 7. `@InjectMocks` có thể giúp gì?

Mockito hỗ trợ `@InjectMocks` để thử dựng và inject những `@Mock`/`@Spy` đã khai báo vào đối tượng được đánh dấu:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutWithInjectionTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentGateway gateway;
    @InjectMocks CheckoutService sut;

    @Test
    void example() {
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("10.00"));

        assertEquals(new BigDecimal("20.00"),
                sut.checkout("ORD-2", "BOOK", 2).total());
    }
}
```

Ví dụ này giả định các kiểu được khai báo ở mục 3 và cần import `org.mockito.InjectMocks`. `@InjectMocks` thử constructor injection trước, rồi các cách inject khác theo khả năng của kiểu đích. Nó **không phải DI container hoàn chỉnh**, cũng không bảo đảm mọi phụ thuộc đều được inject; khi không thể inject có trường hợp Mockito không báo lỗi rõ ràng và field có thể vẫn `null`.

Với unit test đầu tiên, **constructor injection tường minh** như `new CheckoutService(catalog, gateway)` thường dễ theo dõi nhất. Nếu SUT có nhiều phụ thuộc và cấu hình phù hợp, `@InjectMocks` có thể giảm lặp. Dù cách nào, mục tiêu vẫn là để **SUT thật** nhận mock độc lập trong mỗi test.

## 8. `reset`, `clearInvocations` và vì sao ít khi cần chúng

Mockito có API để xóa trạng thái mock:

| API | Điều bị xóa | Điều được giữ | Khi nào cân nhắc |
| --- | --- | --- | --- |
| `reset(mock)` | Stubbing **và** lịch sử tương tác | Bản thân tham chiếu mock còn tồn tại | Hiếm, khi buộc phải tái sử dụng một mock trong trường hợp đặc biệt. |
| `clearInvocations(mock)` | Lịch sử tương tác đã ghi nhận | Stubbing hiện có | Hiếm, khi cần tách một giai đoạn chuẩn bị khỏi giai đoạn xác minh trong cùng test. |
| Tạo `mock(...)` mới | Không kế thừa stubbing hay invocation cũ | Không có trạng thái từ test trước | **Lựa chọn mặc định** cho test độc lập. |

Ví dụ vì sao `clearInvocations` không giải quyết vấn đề stub rò rỉ:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

catalog.priceOf("BOOK");
clearInvocations(catalog); // Chỉ xóa lịch sử gọi.

// Stub trả 125.00 vẫn còn hiệu lực.
assertEquals(new BigDecimal("125.00"), catalog.priceOf("BOOK"));
```

Đoạn ví dụ cần import `Mockito.clearInvocations`. `reset(mock)` xóa cả stub và invocation, nhưng việc gọi `reset` trong `@AfterEach` chỉ làm test phức tạp hơn và dễ che tình trạng dùng chung mock. Nếu đang nghĩ tới `reset` để làm các test độc lập, hãy **tạo mock mới cho từng test** trước.

Test có nhiều pha bên trong cùng một phương thức có thể chủ động xóa history để kiểm tra pha kế tiếp, nhưng nên cân nhắc tách thành các test riêng hoặc verify theo tình huống. Đừng dùng việc xóa history để khiến một test khó hiểu “đột nhiên” pass.

## 9. Static mock, spy và trạng thái bên ngoài

Không chỉ `@Mock` mới có vòng đời. Hai cơ chế khác cũng dễ làm test ảnh hưởng lẫn nhau.

### Static mock phải có phạm vi đóng rõ ràng

Mockito có `MockedStatic<T>` cho những tình huống code legacy phải gọi static method. Dùng `try-with-resources` để giới hạn thời gian hiệu lực:

```java
try (MockedStatic<LegacyIds> ids = mockStatic(LegacyIds.class)) {
    ids.when(LegacyIds::nextId).thenReturn("id-for-test");

    // Gọi SUT và assert hành vi ở đây.
}
```

Snippet giả định `LegacyIds` là lớp của ứng dụng, cần import `org.mockito.MockedStatic` và `Mockito.mockStatic`, đồng thời cần MockMaker/runtime có hỗ trợ. Static mocking của Mockito áp dụng theo phạm vi thread đã đăng ký; nếu quên đóng, các lời gọi kế tiếp trên thread ấy có thể bị ảnh hưởng. Không nên chia sẻ `MockedStatic` giữa test hoặc để nó mở trong `@BeforeAll`.

Khi có quyền sửa code, inject `IdGenerator` hoặc `Clock` thường giúp test ít phụ thuộc vào static API hơn.

### Spy có thể giữ và thay đổi trạng thái thật

```java
List<String> listSpy = spy(new ArrayList<String>());
listSpy.add("first");

assertEquals(1, listSpy.size());
verify(listSpy).add("first");
```

Ví dụ cần import `java.util.List`, `java.util.ArrayList`, `Mockito.spy` và `Mockito.verify`. Vì spy mặc định chạy phương thức thật, các thao tác như `add` có thể đổi trạng thái. Tạo spy mới cho test mới; không chia sẻ cùng spy hoặc đối tượng mutable nguồn giữa các test. Nếu phải stub phương thức thật có tác dụng phụ, cân nhắc dạng `doReturn(...).when(spy)...` để tránh chạy lời gọi thật trong lúc setup.

### Những trạng thái ngoài Mockito cũng phải được cô lập

- Không sửa `System.setProperty(...)`, default timezone hoặc locale trong test rồi quên khôi phục; các giá trị này thuộc tiến trình JVM.
- Không tái sử dụng thư mục file tạm có nội dung test trước để lại; JUnit 5 có `@TempDir` cho dữ liệu file mỗi test.
- Không chia sẻ static `Map`, cache mutable hoặc fake database giữa test nếu dữ liệu có thể thay đổi.
- Với thời gian, dùng `Clock.fixed(...)` được inject thay cho `Instant.now()` phụ thuộc đồng hồ hệ thống.

Việc khôi phục trong `finally` có ích khi bắt buộc kiểm thử code legacy đọc trạng thái global, nhưng **chạy song song vẫn có thể xảy ra tranh chấp**. Giải pháp lâu dài là chuyển phụ thuộc môi trường thành đối tượng cấu hình hoặc adapter được inject.

## 10. Test chạy song song và trường hợp `PER_CLASS`

JUnit 5 hỗ trợ test chạy song song tùy cấu hình. Khi bật parallel execution, trạng thái dùng chung dễ gây lỗi không ổn định hơn: test A có thể thay stub đúng lúc test B đang verify, hoặc cả hai cùng ghi vào một fake.

Ví dụ phản diện khác:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class MutableFixtureTest {
    private final List<String> events = new ArrayList<>();

    @Test
    void first() {
        events.add("A");
    }

    @Test
    void second() {
        // events có thể chứa "A" tùy thứ tự chạy.
        assertTrue(events.isEmpty());
    }
}
```

Ở đây `events` là instance field nhưng do dùng `PER_CLASS` nên cùng một danh sách được chia sẻ giữa các test. Nếu giữ `PER_CLASS` vì lý do khác, tạo danh sách mới trong `@BeforeEach` (field phải cho phép gán lại), hoặc dùng biến local trong từng test. `@TestInstance(PER_CLASS)` không bắt buộc và thường không cần cho unit test Mockito cơ bản.

Một số lớp test cần test fixture rất tốn kém (container, dịch vụ thật) có thể dùng vòng đời dài hoặc fixture dùng chung trong **integration test**. Khi đó cần phân biệt tài nguyên có thể dùng chung với dữ liệu/transaction phải reset hoặc cô lập cho từng test. Đừng suy luận rằng vì container khởi động một lần nên mock và mutable data cũng phải chia sẻ.

## 11. Không dùng JUnit extension thì khởi tạo mock thế nào?

Với một test đơn giản, bạn có thể tạo mock local bằng `Mockito.mock(...)`. Nếu dự án dùng annotation `@Mock` nhưng không dùng MockitoExtension, cần khởi tạo annotation theo vòng đời test:

```java
class ManualMockitoLifecycleTest {
    @Mock PriceCatalog catalog;

    private AutoCloseable mocks;

    @BeforeEach
    void openMocks() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void closeMocks() throws Exception {
        mocks.close();
    }
}
```

Ví dụ chỉ minh họa lifecycle; cần import `org.mockito.Mock`, `org.mockito.MockitoAnnotations`, `org.junit.jupiter.api.BeforeEach`, `org.junit.jupiter.api.AfterEach` và kiểu `PriceCatalog` của ứng dụng. `openMocks` trả `AutoCloseable`; đóng tài nguyên này sau mỗi test theo hướng dẫn Mockito, đặc biệt khi có maker/annotation cần giải phóng tài nguyên.

**Chọn một cơ chế quản lý annotation** cho lớp test. Nếu đã dùng `@ExtendWith(MockitoExtension.class)`, không cần gọi `openMocks` thêm lần nữa: khởi tạo trùng có thể thay mock và khiến SUT giữ tham chiếu tới một mock khác với mock đang được verify.

## 12. Khi nào nên verify, dùng matcher và captor?

Tách trạng thái mock giữa các test là điều kiện kỹ thuật; chất lượng assertion vẫn quyết định giá trị của test:

```java
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

Receipt receipt = sut.checkout("ORD-17", "BOOK", 2);

assertEquals(new BigDecimal("250.00"), receipt.total());
verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
```

`when(...)` chuẩn bị giá, `assertEquals(...)` chứng minh kết quả tính tiền và `verify(...)` chứng minh hiệu ứng ở cổng thanh toán. Với `verify(gateway).charge(...)`, Mockito mặc định yêu cầu lời gọi khớp **đúng một lần**. Không cần verify các helper nội bộ nếu thay đổi cách tính nhưng kết quả và hiệu ứng vẫn đúng.

Khi nhiều tham số hoặc tham số là DTO, có thể dùng matcher và captor:

```java
// Ví dụ phương thức của gateway có chữ ký charge(PaymentRequest request).
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-17", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

Đây là **biến thể API nhận DTO**, khác chữ ký `charge(String, BigDecimal)` trong ví dụ mục 3. Cần import `org.mockito.ArgumentCaptor`; `PaymentRequest` là kiểu miền nghiệp vụ do ứng dụng định nghĩa. Nếu chỉ cần so sánh hai giá trị đơn giản, dùng đối số cụ thể như ví dụ trước thường gọn hơn. Khi cần matcher trong một lời gọi nhiều tham số, nhớ rằng **đã dùng matcher cho một tham số thì phải dùng matcher cho mọi tham số trong cùng lời gọi** (`eq("ORD-17"), any(BigDecimal.class)`).

Mỗi test mới nên tạo captor mới ở test đó. `ArgumentCaptor` chứa những đối số đã capture, do đó không nên để captor mutable trong static field rồi sử dụng chung cho cả lớp test.

## 13. Checklist khi mở một test Mockito mới

1. **Giữ SUT thật:** khởi tạo bằng constructor nhận những phụ thuộc cần cô lập.
2. **Tạo mock mới theo mỗi test:** dùng `@Mock` + `MockitoExtension` với lifecycle mặc định hoặc `mock(...)` local.
3. **Tạo lại stateful fixture:** fake repository, spy, danh sách và builder mutable phải thuộc test.
4. **Stub trong kịch bản:** đừng buộc mọi test kế thừa những stub không được sử dụng.
5. **Gọi một hành vi công khai của SUT:** Act rõ ràng, tránh chỉ test mock tự trả kết quả đã định.
6. **Assert kết quả và trạng thái trước:** giá trị trả về, dữ liệu lưu, lỗi hoặc invariant nghiệp vụ.
7. **Verify hiệu ứng quan trọng sau:** tránh kiểm tra từng lời gọi nội bộ hoặc `verifyNoMoreInteractions(...)` đại trà.
8. **Đóng tài nguyên có phạm vi:** static/construction mock trong `try-with-resources`, annotation lifecycle thủ công trong `@AfterEach`.
9. **Chạy độc lập về mặt thiết kế:** test không cần biết kịch bản nào chạy trước, không chia sẻ stub/history/DTO mutable.

### Câu hỏi tự kiểm tra

**1. Vì sao `static final PaymentGateway gateway = mock(...)` vẫn có thể làm test rò trạng thái?**  
`final` cố định tham chiếu, nhưng mock vẫn giữ lịch sử invocation và stubbing có thể thay đổi qua các test.

**2. Tại sao test validation không nên stub `catalog.priceOf(...)` trong `@BeforeEach`?**  
Vì nhánh validation không gọi catalog. Stub không dùng làm setup phức tạp, và strict stubbing có thể báo lỗi.

**3. Nếu test A và B cùng dùng `@Mock` trong lớp JUnit 5 lifecycle mặc định, chúng có phải tự `reset` mock sau mỗi test không?**  
Không. Với MockitoExtension và `PER_METHOD`, mock được quản lý theo lượt test. Tạo mới/cô lập là lựa chọn tốt hơn `reset`.

**4. `clearInvocations(mock)` có xóa `when(...).thenReturn(...)` đã đặt không?**  
Không. Nó xóa lịch sử lời gọi, giữ stubbing; `reset(mock)` xóa cả hai.

**5. Tại sao `MockedStatic` cần `try-with-resources`?**  
Để đóng static mock đúng phạm vi, tránh làm các lời gọi sau trên cùng thread bị ảnh hưởng.

**6. Khi đổi từ tính giá trực tiếp sang dùng cache nhưng biên nhận và lệnh thanh toán vẫn đúng, test nên phản ứng thế nào?**  
Test dựa vào hợp đồng kết quả và hiệu ứng nên vẫn pass. Tránh verify một lời gọi tra giá nội bộ nếu nó không phải yêu cầu nghiệp vụ.

**Ghi nhớ:** **từng test sở hữu mock, SUT và dữ liệu mutable của riêng nó**. Chia sẻ helper tạo fixture hoặc hằng số bất biến là hợp lý; chia sẻ stubbing và lịch sử lời gọi thì không. `@Mock` kết hợp `MockitoExtension`, `@BeforeEach` và constructor injection tạo nền tảng rõ ràng để stubbing đầu vào, assert kết quả và verify đúng những tương tác có ý nghĩa, giúp test giữ ổn định khi chạy độc lập, theo suite hoặc khi refactor.
