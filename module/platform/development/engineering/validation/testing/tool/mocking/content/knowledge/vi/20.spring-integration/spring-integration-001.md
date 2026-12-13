# Unit test không khởi động Spring Context

## Mục tiêu học tập

Một lớp Java được đánh dấu `@Service` không nhất thiết cần khởi động toàn bộ Spring ApplicationContext để kiểm thử logic bên trong nó. Nếu lớp đó nhận các dependency qua constructor, ta có thể tạo **SUT thật** bằng `new`, thay những dependency bên ngoài bằng mock/fake và dùng JUnit 5 để kiểm tra kết quả. Đây là dạng **unit test thuần Java kết hợp Mockito**, khác với kiểm thử tích hợp Spring.

Trong chương **Kết hợp Spring** của module thực hành test double và Mockito, bài này giúp bạn:

- Phân biệt **unit test không khởi động Spring Context**, **Spring test theo lát cắt (slice)** và **integration test**.
- Dùng `@ExtendWith(MockitoExtension.class)`, `@Mock` và constructor injection để kiểm thử một `@Service` như đối tượng Java bình thường.
- Biết khi nào nên dùng `@InjectMocks`, khi nào khởi tạo SUT tường minh sẽ tốt hơn.
- Phân biệt `@Mock` của Mockito với các cơ chế thay bean trong **Spring Test Context** như `@MockitoBean` hoặc `@MockBean` ở dự án tương ứng.
- Viết stubbing, assertion, `verify` và `ArgumentCaptor` đủ chặt để phát hiện lỗi nghiệp vụ nhưng không phụ thuộc chi tiết triển khai.
- Hiểu rõ **giới hạn**: unit test thuần không kiểm tra dependency injection thực tế của Spring, transaction, proxy/AOP, bảo mật web hoặc mapping HTTP.
- Quyết định những hành vi nào cần kiểm thử riêng bằng Spring slice test hoặc integration test.

## 1. Vì sao không nên dùng `@SpringBootTest` cho mọi test?

`@SpringBootTest` yêu cầu Spring Boot dựng một ApplicationContext phục vụ kiểm thử. Đây là lựa chọn có giá trị khi cần xác minh **các bean được wiring với nhau**, cấu hình ứng dụng, proxy hoặc cơ sở hạ tầng. Nhưng nếu mục tiêu chỉ là kiểm tra một phương thức tính tiền, logic validation hoặc quyết định gọi một repository, việc dựng context có thể làm tăng thời gian khởi tạo, thêm phụ thuộc vào cấu hình ngoài và khiến lỗi khó khoanh vùng.

Hãy phân biệt ba cấp độ thường gặp:

| Cấp độ | Ví dụ cấu hình | Thành phần thật sự được kiểm thử | Có Spring ApplicationContext? |
|---|---|---|---|
| **Unit test thuần Java** | JUnit 5 + `MockitoExtension` | Một service thật, dependency là mock/fake | **Không** |
| **Spring slice test** | `@WebMvcTest`, `@DataJpaTest` theo mục tiêu | Một lát cắt framework như MVC hoặc JPA | **Có**, với cấu hình giới hạn |
| **Spring integration test** | `@SpringBootTest` | Wiring, config, proxy và các thành phần kết hợp | **Có** |

`@WebMvcTest` không phải “unit test không context”: nó vẫn dựng một phần Spring context. `MockMvc` có thể được dùng với cơ chế standalone không cần context trong một số trường hợp, nhưng đó là một chiến lược kiểm thử lớp HTTP khác với việc gọi trực tiếp phương thức service.

**Nguyên tắc chọn cấp độ:** hãy khởi động đúng lượng hạ tầng cần thiết để bảo vệ hành vi cần kiểm thử. Nếu cần kiểm chứng Spring annotation thực sự có hiệu lực, không nên dùng unit test thuần để kết luận.

## 2. `@Service` không làm một class mất khả năng được tạo bằng `new`

Spring stereotype annotation như `@Service` đánh dấu một class để framework có thể phát hiện và quản lý bean trong môi trường Spring. Nhưng bản thân class vẫn là Java:

```java
import org.springframework.stereotype.Service;

@Service
final class GreetingService {
    String greeting(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        return "Xin chào, " + name.trim();
    }
}
```

Test **không cần Spring**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    private final GreetingService service = new GreetingService();

    @Test
    void greetsWithTrimmedName() {
        assertEquals("Xin chào, An", service.greeting(" An "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.greeting(" ")
        );
    }
}
```

Không có `@SpringBootTest`, `@Autowired`, `@Mock` hay `MockitoExtension` vì lớp này chưa có dependency cần cô lập. Việc test không qua context là **đúng mục tiêu**: kiểm tra logic của `GreetingService`.

> `@Service` không tự động làm phương thức trở thành một “phương thức test của Spring”. Unit test gọi trực tiếp object thật và nhìn thấy hành vi Java của nó; những tính năng Spring hoạt động nhờ container/proxy không được kích hoạt chỉ nhờ annotation.

## 3. Constructor injection tạo điểm nối dễ kiểm thử

Khi service cần truy cập dữ liệu hoặc gửi thông báo, phụ thuộc nên được thể hiện rõ qua constructor:

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["CheckoutService (SUT thật)"]
    T --> P["PriceCatalog mock"]
    T --> R["OrderRepository mock"]
    T --> E["ReceiptSender mock"]
    S --> P
    S --> R
    S --> E
```

**Trong production:** Spring có thể truyền các bean thật qua constructor. **Trong unit test:** ta truyền những mock do Mockito tạo. Cùng một constructor phục vụ cả hai môi trường, không cần khai báo một `ApplicationContext` trong test.

Điều này cũng giải thích vì sao **field injection** khiến unit test khó hơn:

```java
// Cách viết làm dependency không hiện rõ trong constructor:
@Autowired
private PriceCatalog catalog;
```

Khi dùng `new CheckoutService()` mà không có Spring, field `@Autowired` **không tự được gán**. Test có thể gặp `NullPointerException`. Constructor injection giúp tránh việc phải dùng reflection, setter chỉ dành cho test hoặc vô tình tạo SUT với dependency `null`.

Với class có **một constructor** thích hợp, Spring hiện đại có thể tự dùng constructor đó để inject dependency mà không cần `@Autowired` trên constructor. Trong unit test, constructor vẫn được gọi trực tiếp như Java bình thường.

## 4. Ví dụ hoàn chỉnh: đặt hàng và gửi biên lai

Ta kiểm thử một `CheckoutService` nhận ba phụ thuộc:

- `PriceCatalog`: tra đơn giá của SKU.
- `OrderRepository`: lưu yêu cầu đặt hàng.
- `ReceiptSender`: gửi biên lai qua một hệ thống bên ngoài.

Yêu cầu nghiệp vụ:

1. Đầu vào phải có SKU/email không rỗng và số lượng dương.
2. Service phải chuẩn hóa khoảng trắng ở hai đầu SKU và email.
3. Service tra giá; giá không hợp lệ phải khiến thao tác dừng trước khi lưu/gửi.
4. Service tạo đúng `OrderToSave`, lưu bằng repository, gửi biên lai và trả `SavedOrder`.

### 4.1. Mã ứng dụng (Java 17+)

```java
import java.util.Objects;
import org.springframework.stereotype.Service;

record PurchaseRequest(String sku, int quantity, String email) {}
record OrderToSave(String sku, int quantity, long totalCents, String email) {}
record SavedOrder(String id, String sku, long totalCents) {}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface OrderRepository {
    SavedOrder save(OrderToSave order);
}

interface ReceiptSender {
    void send(String email, SavedOrder order);
}

@Service
final class CheckoutService {
    private final PriceCatalog catalog;
    private final OrderRepository orders;
    private final ReceiptSender receipts;

    CheckoutService(
            PriceCatalog catalog,
            OrderRepository orders,
            ReceiptSender receipts) {
        this.catalog = Objects.requireNonNull(catalog);
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    SavedOrder checkout(PurchaseRequest request) {
        if (request == null
                || request.sku() == null || request.sku().isBlank()
                || request.email() == null || request.email().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid purchase request");
        }

        String sku = request.sku().trim();
        String email = request.email().trim();
        long price = catalog.unitPriceCents(sku);

        if (price <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(price, request.quantity());
        OrderToSave draft = new OrderToSave(
            sku, request.quantity(), total, email
        );

        SavedOrder saved = orders.save(draft);
        receipts.send(email, saved);
        return saved;
    }
}
```

Spring có thể tạo bean của `CheckoutService` khi ứng dụng chạy. Nhưng trong unit test sau, không có dependency nào được lấy từ Spring container. Điều kiện duy nhất là **test có thể gọi constructor** và cung cấp các instance phù hợp.

### 4.2. Unit test dùng JUnit Jupiter và Mockito

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PriceCatalog catalog;
    @Mock OrderRepository orders;
    @Mock ReceiptSender receipts;
    @Captor ArgumentCaptor<OrderToSave> draftCaptor;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(catalog, orders, receipts);
    }

    @Test
    void savesNormalizedDraftAndSendsReceipt() {
        // Given
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        SavedOrder saved = new SavedOrder("ORD-101", "SKU-7", 5_000L);
        when(orders.save(any(OrderToSave.class))).thenReturn(saved);

        // When
        SavedOrder actual = service.checkout(
            new PurchaseRequest(" SKU-7 ", 2, " an@example.com ")
        );

        // Then: kết quả trả về từ service.
        assertSame(saved, actual);

        // Then: dữ liệu gửi tới repository phải được chuẩn hóa.
        verify(orders).save(draftCaptor.capture());
        assertEquals(
            new OrderToSave("SKU-7", 2, 5_000L, "an@example.com"),
            draftCaptor.getValue()
        );

        // Then: side effect gửi biên lai dùng đúng thông tin.
        verify(receipts).send("an@example.com", saved);
    }

    @Test
    void rejectsInvalidInputWithoutCallingDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(
                new PurchaseRequest(" ", 2, "an@example.com")
            )
        );
        verifyNoInteractions(catalog, orders, receipts);
    }

    @Test
    void doesNotSaveOrSendReceiptWhenPriceIsUnavailable() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(0L);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.checkout(
                new PurchaseRequest("SKU-7", 2, "an@example.com")
            )
        );

        assertEquals("Price unavailable", error.getMessage());
        verifyNoInteractions(orders, receipts);
    }
}
```

Ở đây:

- `MockitoExtension` khởi tạo `@Mock` và `@Captor`; nó **không khởi động Spring**.
- `@BeforeEach` chỉ tạo SUT, không stub các tình huống dùng chung. Mỗi test tự khai báo những kết quả giả mà mình cần.
- `CheckoutService` là object thật. Các câu lệnh `when(...)` chỉ kiểm soát phản hồi của dependency.
- `ArgumentCaptor` kiểm tra object do SUT tạo; `verify(receipts)` kiểm tra tác dụng phụ thuộc hợp đồng.
- Test validation và test giá không hợp lệ bảo vệ đường đi **không được lưu hay gửi biên lai**.

### 4.3. Vì sao không mock luôn `CheckoutService`?

Ví dụ phản tác dụng:

```java
CheckoutService service = org.mockito.Mockito.mock(CheckoutService.class);
when(service.checkout(any(PurchaseRequest.class))).thenReturn(saved);
```

Nếu `service` là mock, logic validation, `trim()`, tính tiền và quyết định gửi biên lai không chạy. Kiểm tra `assertEquals(saved, service.checkout(...))` chỉ xác nhận lời stub do chính test viết. Nó **không phải unit test cho logic của service**.

Muốn dùng test double, hãy thay phụ thuộc ở **ranh giới** như repository, HTTP client, message publisher; còn SUT cần kiểm thử phải chạy thật.

## 5. `@Mock` khác `@MockitoBean` / `@MockBean` thế nào?

Đây là nhầm lẫn phổ biến khi đem Mockito vào dự án Spring Boot:

| Annotation/cách tạo | Thuộc hệ sinh thái | Tạo hoặc thay cái gì? | Có yêu cầu Spring test context không? |
|---|---|---|---|
| `@Mock` | Mockito | Một trường/tham số được Mockito quản lý | **Không**, nếu dùng `MockitoExtension` hoặc khởi tạo thủ công |
| `Mockito.mock(Type.class)` | Mockito | Một instance mock thuần Java | **Không** |
| `@InjectMocks` | Mockito | Thử tạo SUT và inject các mock/spy | **Không**; không phải DI container |
| `@MockitoBean` | Spring Framework Test mới | Ghi đè/đăng ký mock bean trong **Spring Test ApplicationContext** | **Có** |
| `@MockBean` | Spring Boot Test cũ | Thay/đăng ký bean bằng Mockito mock trong Spring context | **Có** |

`@MockitoBean` được cung cấp từ **Spring Framework 6.2** (thường xuất hiện với Spring Boot 3.4 trở lên); `@MockBean` thuộc API Spring Boot Test được dùng rộng rãi ở các phiên bản trước và đã bị đánh dấu deprecated trong Spring Boot 3.4. Chọn annotation theo **phiên bản Spring thực tế của dự án**, không thay tên trong code một cách máy móc.

Hai điều phải nhớ:

1. Trong **test không có Spring Context**, `@Mock PriceCatalog catalog` hoạt động nhờ Mockito/JUnit; nó không tạo hoặc thay bean nào trong container.
2. Trong **test có Spring Context**, `@MockitoBean` hay `@MockBean` được dùng khi cần thay một bean mà các bean khác trong context đang inject. Một field `@Mock` đơn lẻ không tự thay bean `PriceCatalog` đang có trong ApplicationContext.

Đừng thêm `@SpringBootTest` chỉ để dùng `@MockitoBean` cho một service đơn giản có constructor injection. Điều đó chuyển một bài unit test thành bài test có context mà không mang lại bằng chứng cần thiết về logic của service.

## 6. `@InjectMocks`: tiện lợi nhưng không phải yêu cầu

Mockito cũng hỗ trợ:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceWithInjectMocksTest {
    @Mock PriceCatalog catalog;
    @Mock OrderRepository orders;
    @Mock ReceiptSender receipts;

    @InjectMocks CheckoutService service;

    // @Test: dùng service đã được Mockito cố gắng khởi tạo/inject.
}
```

`@InjectMocks` là chức năng **injection có giới hạn của Mockito**, thường thử constructor trước rồi đến những chiến lược phù hợp khác. Nó không khởi tạo một Spring ApplicationContext, không giải quyết bean qualifier, profile, property, lifecycle callback hoặc AOP như Spring. Tùy cấu trúc class, một số dependency có thể không được inject như người viết test mong muốn.

Với service chỉ có ba dependency, cách rõ ràng hơn thường là:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, orders, receipts);
}
```

Cách tạo tường minh giúp trình biên dịch bắt lỗi khi constructor thay đổi, cho phép người đọc thấy ngay object nào được truyền vào SUT, và giảm nguy cơ cấu hình nhầm. `@InjectMocks` vẫn có thể dùng trong dự án phù hợp, nhưng không phải dấu hiệu của một test “tích hợp Spring” hơn.

## 7. Điều gì **không** được kiểm chứng nếu bỏ Spring Context?

Một object Java được tạo bằng `new` không đi qua Spring bean factory, không được container áp dụng những cơ chế vốn phụ thuộc vào bean lifecycle hoặc proxy.

| Tính năng | Unit test gọi service trực tiếp có kiểm chứng hiệu lực Spring không? | Cần kiểm thử thế nào nếu thuộc hợp đồng? |
|---|---|---|
| Công thức, nhánh điều kiện, validation **tự viết trong method** | **Có** | Unit test thuần |
| Constructor nhận đúng loại dependency đã truyền | **Có**, ở mức Java | Unit test thuần |
| Bean scanning, `@Qualifier`, `@Primary`, cấu hình wiring | **Không** | Spring context/integration test |
| `@Value`, `@ConfigurationProperties`, profile | **Không tự được bind/inject** | Test cấu hình hoặc context test |
| Giao dịch qua `@Transactional` | **Không có transaction proxy chỉ vì annotation** | Test có Spring transaction infrastructure/DB phù hợp |
| Caching qua `@Cacheable` | **Không có caching interceptor chỉ vì annotation** | Spring test có cache proxy |
| `@Async`, `@Retryable` và các aspect | **Không có AOP proxy tương ứng** | Test framework wiring/proxy khi cần |
| Method security `@PreAuthorize`, `@PostAuthorize` | **Không được thực thi chỉ vì annotation** | Security-aware Spring test |
| MVC routing, request body binding, controller advice | **Không** | `@WebMvcTest` hoặc integration test |
| SQL mapping, transaction rollback, repository query | **Không** nếu repository là mock | `@DataJpaTest`, database integration test |

**Cảnh báo quan trọng về `@Transactional`:** nếu một method chỉ có `@Transactional` mà không được gọi qua Spring proxy, unit test thuần không có cơ sở để kết luận rollback đã được thực hiện. Tương tự, việc `@PreAuthorize` không ngăn lời gọi trực tiếp không chứng minh cơ chế bảo mật production bị lỗi. Hai hành vi này phải được đánh giá ở cấp test có Spring infrastructure phù hợp.

Nếu service dùng `@Value` field injection, gọi `new` sẽ không tự đặt giá trị thuộc tính. Nên cân nhắc chuyển các tham số cấu hình có nghĩa nghiệp vụ thành đối số constructor hoặc một object cấu hình bất biến rồi truyền giá trị tường minh trong unit test.

## 8. Khi nào cần bổ sung một Spring test?

Unit test thuần và Spring integration test **bổ sung** cho nhau, không loại trừ nhau. Sau khi bảo vệ logic service bằng unit test, bạn có thể viết một số test ở cấp framework cho những rủi ro còn lại.

Một kế hoạch hợp lý:

| Câu hỏi thực tế | Cấp test phù hợp |
|---|---|
| Service tính số tiền sau chuẩn hóa SKU/email đúng không? | Mockito + JUnit 5, không Spring Context |
| Nếu repository báo lỗi, service có ngừng gửi biên lai không? | Unit test mock repository + receipt port |
| Spring có inject đúng implementation `PriceCatalog` theo profile không? | Context/integration test |
| `@Transactional` có rollback khi repository thật ném lỗi không? | Spring integration test với transaction/DB |
| Endpoint HTTP có trả đúng status, JSON và lỗi validation không? | Spring MVC slice/integration test |
| Cấu hình security có chặn user chưa đăng nhập không? | Spring Security test có context/filter thích hợp |
| Truy vấn JPA thật có lưu và đọc lại dữ liệu chính xác không? | `@DataJpaTest` hoặc database integration test |

Đối với hệ thống nhiều lớp, đừng viết một `@SpringBootTest` duy nhất để thay toàn bộ unit test. Context test thường có nhiều nguồn lỗi (bean config, dữ liệu, DB, AOP, profile), làm khó xác định nguyên nhân nếu logic service sai. Ngược lại, chỉ có unit test mock repository cũng chưa chứng minh persistence thật hoạt động.

## 9. Strict stubbing và giới hạn của setup dùng chung

Khi chạy với `MockitoExtension` hiện đại, strict stubbing giúp chỉ ra một số cấu hình không được sử dụng. Nếu đặt quá nhiều stub vào `@BeforeEach`, test validation có thể bị lỗi `UnnecessaryStubbingException` sau khi assertion đã PASS:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(catalog, orders, receipts);

    // Sai về tổ chức fixture: test validation sẽ không dùng stub này.
    when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
}
```

Khi gọi `service.checkout(new PurchaseRequest(" ", 2, "a@b.com"))`, service ném `IllegalArgumentException` trước khi truy vấn giá. Stub ở `@BeforeEach` thừa.

**Sửa tốt nhất:** chỉ tạo SUT trong `@BeforeEach`; chuyển `when(...)` vào test thực sự cần giá. Đừng đặt `lenient()` cho cả lớp để che những cấu hình không dùng.

Ngoài ra, tránh stubbing quá rộng cho những đối số thuộc hợp đồng:

```java
// Có thể che lỗi nếu SUT gửi nhầm SKU.
when(catalog.unitPriceCents(anyString())).thenReturn(2_500L);

// Khi yêu cầu phải dùng SKU-7, stub chính xác dễ phát hiện lỗi hơn.
when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
```

Stubbing không phải bằng chứng test đúng. Test thành công cần **assert giá trị SUT trả về** và **verify dữ liệu ở ranh giới** khi dữ liệu đó là yêu cầu nghiệp vụ. Nếu kiểm tra mọi method nội bộ, test có thể dễ vỡ mỗi lần refactor.

## 10. Không cần mock/fake nếu phụ thuộc là hàm thuần

Hãy chọn test double theo tính chất của phụ thuộc:

- Một `Money` record, DTO, value object bất biến: thường dùng **đối tượng thật**.
- Một formatter hoặc calculator thuần: thường chạy **logic thật**, assert kết quả.
- Một HTTP client, repository DB, SMTP sender: thường dùng **mock** hoặc **fake** ở unit test service.
- Một clock, ID generator, random generator: inject `Clock`, `Supplier` hoặc interface phù hợp để test xác định, thay vì mock static system API.

Ví dụ test không cần `MockitoExtension` nếu ta dùng fake tự viết:

```java
final class FakePriceCatalog implements PriceCatalog {
    @Override
    public long unitPriceCents(String sku) {
        return "SKU-7".equals(sku) ? 2_500L : 0L;
    }
}
```

Fake có quy tắc thật nhưng đơn giản, phù hợp khi nhiều test cần hành vi xác định chung và việc dùng mock làm setup quá dài. Tuy nhiên, fake cũng có thể lệch hợp đồng thực tế của repository/client, nên không thay thế kiểm thử tích hợp.

**Spy** là lựa chọn khác: nó gọi phương thức thật theo mặc định. Không nên spy một Spring service chỉ để tránh việc xác định dependency. Nếu mã thật có I/O hoặc phụ thuộc proxy/AOP, spy có thể gây side effect không mong muốn ngay ở giai đoạn stubbing. Constructor injection và mock đúng ranh giới thường rõ hơn.

## 11. Test lỗi, xác minh phủ định và `ArgumentCaptor` vừa đủ

Những bài unit test hiệu quả không chỉ kiểm tra đường đi thành công. Với `CheckoutService`, ba loại quan sát quan trọng là:

1. **Kết quả:** `SavedOrder` trả về có đúng đối tượng/giá trị do repository cấp không?
2. **Tương tác có ý nghĩa:** `OrderToSave` có đúng SKU, số lượng, số tiền và email không?
3. **Không có side effect sai:** đầu vào không hợp lệ hoặc giá thiếu có làm service tránh lưu/gửi không?

`ArgumentCaptor<OrderToSave>` ở test thành công hỗ trợ mục (2) vì object được tạo bên trong SUT. Ngược lại, test validation không cần captor: không có lời gọi nào để capture; `verifyNoInteractions` nói đúng yêu cầu hơn.

Đừng sử dụng `verifyNoMoreInteractions(catalog, orders, receipts)` trong mọi test chỉ để “đảm bảo sạch”. Nếu một lần đọc thông tin không làm sai nghiệp vụ, việc cấm mọi tương tác mới có thể khiến test bị đỏ sau refactor hợp lệ. Chỉ kiểm tra **số lần** hoặc **thứ tự** khi chúng thuộc hợp đồng, chẳng hạn tuyệt đối không gửi hai biên lai hoặc không gửi trước khi lưu thành công.

### Thử một mutation thủ công

Trong `CheckoutService.checkout(...)`, đổi tạm thời:

```diff
- String sku = request.sku().trim();
+ String sku = request.sku();
```

Test `savesNormalizedDraftAndSendsReceipt` phải FAIL do stub giá của `"SKU-7"` không khớp với `" SKU-7 "`, hoặc do assertion trên `OrderToSave` không đạt. Đây là dấu hiệu test bảo vệ đúng yêu cầu chuẩn hóa, không chỉ đang nhận giá trị do mock trả mặc định. Sau đó **khôi phục mã đúng**.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `NullPointerException` ở dependency `@Autowired` | SUT được tạo bằng `new`, Spring không inject field | Dùng constructor injection rồi truyền mock tường minh |
| Field `@Mock` trong test vẫn `null` | Thiếu `MockitoExtension` hoặc cách khởi tạo Mockito tương đương | Thêm extension hoặc dùng `Mockito.mock` thủ công |
| Test chỉ có `@MockBean`/`@MockitoBean` nhưng không có Spring context | Đang dùng annotation dành cho Spring Test Context | Dùng `@Mock` và tạo SUT trực tiếp |
| Test thành công dù code `@Transactional` không rollback | Unit test không chạy transaction proxy | Bổ sung Spring integration test với DB phù hợp |
| `UnnecessaryStubbingException` | Stub trong `@BeforeEach` không được mọi test dùng | Đưa stub vào test cần nó |
| SUT trả `null`/`0` bất ngờ | Mock chưa stub đúng chữ ký/đối số | Kiểm tra stub và matcher đúng hợp đồng |
| `@InjectMocks` tạo service nhưng còn dependency `null` | Inference/injection không đủ hoặc constructor không như mong muốn | Khởi tạo SUT tường minh |
| Test fail vì thiếu bean Spring | Bạn vô tình chạy loại test có context hoặc dùng Spring test annotation | Quyết định đúng cấp test; test thuần chỉ dùng Mockito + `new` |
| Unit test PASS nhưng endpoint HTTP sai | Logic service được bảo vệ, HTTP mapping chưa được kiểm thử | Thêm MVC slice/integration test |
| Test phải stub cả chục helper nội bộ | Thiết kế phụ thuộc nhiều, verification quá chặt | Tách trách nhiệm, chọn ranh giới cần mock và assert kết quả |

## 13. Checklist triển khai unit test không Spring Context

1. Xác định **SUT và hành vi cụ thể** cần kiểm thử: đầu ra, ngoại lệ hoặc side effect có ý nghĩa.
2. Đưa dependency bên ngoài vào **constructor**; hạn chế `@Autowired` field injection nếu muốn test dễ cô lập.
3. Dùng `@ExtendWith(MockitoExtension.class)` với `@Mock`/`@Captor`, hoặc `Mockito.mock` thủ công nếu bài test rất nhỏ.
4. Tạo **SUT thật** bằng `new`; không thêm `@SpringBootTest` và không chờ Spring inject bean.
5. Stub chỉ những phản hồi mà kịch bản cần; tránh setup tràn lan ở `@BeforeEach`.
6. Gọi phương thức thật, assert kết quả và verify các tương tác nghiệp vụ vừa đủ.
7. Test cả trường hợp phủ định: đầu vào sai, lỗi dependency, không được phát side effect.
8. Không dùng kết quả unit test để khẳng định transaction, bảo mật, proxy, mapping HTTP và DB thật đã đúng.
9. Bổ sung **Spring test có context** tại các ranh giới framework cần bảo vệ, thay vì khởi động toàn ứng dụng cho mọi phép tính nhỏ.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Một class có `@Service` và constructor `CheckoutService(PriceCatalog, OrderRepository, ReceiptSender)`. Có cần `@SpringBootTest` để kiểm tra cách tính `total` không?

**Đáp án:** Không. Tạo mock cho ba phụ thuộc, `new CheckoutService(...)`, gọi phương thức thật rồi assert kết quả. `@Service` không bắt buộc unit test phải dùng Spring Context.

**Câu 2.** `@Mock` và `@MockitoBean` khác nhau thế nào?

**Đáp án:** `@Mock` là mock do Mockito quản lý, không yêu cầu Spring context. `@MockitoBean` là cơ chế Spring Test nhằm thay hoặc đăng ký mock bean trong một Spring Test ApplicationContext; nó không cần thiết cho unit test thuần.

**Câu 3.** Unit test tạo service bằng `new` có chứng minh `@Transactional` rollback đúng không?

**Đáp án:** Không. Transaction proxy/infrastructure của Spring không tự xuất hiện khi gọi một object được tạo bằng `new`. Cần Spring integration test phù hợp.

**Câu 4.** Vì sao nên dùng constructor injection thay vì `@Autowired` field injection ở service cần unit test?

**Đáp án:** Constructor thể hiện rõ dependency và cho phép truyền mock trực tiếp. Field `@Autowired` không được container xử lý khi tự tạo object bằng `new`.

**Câu 5.** `@InjectMocks` có khởi động Spring container không?

**Đáp án:** Không. Đây là chức năng của Mockito để thử tạo/inject các mock/spy vào SUT. Nó không thay thế quy tắc wiring hoặc proxy của Spring.

**Câu 6.** Một unit test kiểm tra rằng `orders.save(...)` được gọi đúng đối số có cần chạy database không?

**Đáp án:** Không. Dùng mock repository và `ArgumentCaptor`/verification để quan sát dữ liệu truyền vào. Tuy nhiên, phải kiểm thử persistence thật riêng nếu mapping, query hoặc transaction là yêu cầu.

**Câu 7.** Nếu một test kiểm tra Spring Security chặn request chưa đăng nhập, JUnit 5 + Mockito thuần có đủ không?

**Đáp án:** Không, nếu yêu cầu là xác minh security filter/proxy hoặc method security thực tế của Spring. Cần Spring Security test với cấu hình framework phù hợp.

### Ghi nhớ

- **Unit test một Spring `@Service` không nhất thiết khởi động Spring Context**: `@Service` vẫn là class Java, có thể được tạo bằng `new`.
- `MockitoExtension` khởi tạo `@Mock`/`@Captor`; **nó không tạo Spring bean**, không tự chạy AOP/transaction/security.
- Dùng **constructor injection** để tạo SUT thật, mock những phụ thuộc có side effect và kiểm tra kết quả/đối số ở ranh giới.
- `@Mock` phục vụ unit test thuần; `@MockitoBean`/`@MockBean` phục vụ việc thay bean trong **Spring Test Context** theo phiên bản tương ứng.
- Không dùng unit test thuần để kết luận wiring, `@Transactional`, `@Cacheable`, method security hoặc mapping HTTP đã hoạt động.
- Chọn **cấp test nhỏ nhất bảo vệ đúng yêu cầu**, kết hợp một số Spring slice/integration test tại những ranh giới framework thật sự cần kiểm tra.
