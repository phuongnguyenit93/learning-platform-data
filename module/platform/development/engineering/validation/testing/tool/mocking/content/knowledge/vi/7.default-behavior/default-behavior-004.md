# `RETURNS_DEFAULTS` và cách kiểm tra hành vi theo kiểu trả về

Khi tạo mock bằng Mockito mà chưa cấu hình `when(...).thenReturn(...)` hoặc các dạng stubbing khác, phương thức của mock **vẫn có thể được gọi**. Đối với một phương thức có kết quả trả về, Mockito cần đưa ra một giá trị nào đó. Giá trị này đến từ **default answer** của mock. Trong trường hợp thông thường, default answer là `RETURNS_DEFAULTS`.

Điều này ảnh hưởng trực tiếp đến cách viết unit test Java. Một phương thức trả về `boolean` có thể tự cho kết quả `false`; một phương thức trả về `List` có thể trả danh sách rỗng; phương thức trả `Optional` có thể trả `Optional.empty()`. Nếu test không chủ động stub phụ thuộc, các kết quả mặc định này đôi khi khiến test đi vào nhánh không mong muốn hoặc **vô tình vượt qua assertion**.

Bài học thuộc chương **Hành vi mặc định** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ xem giá trị mặc định theo kiểu trả về, cách kiểm chứng bằng JUnit 5, cách chuyển từ quan sát mặc định sang stubbing có chủ đích, rồi dùng `verify` hoặc `ArgumentCaptor` đúng lúc. Mục tiêu là cô lập phụ thuộc bằng test double mà không tạo những test dễ vỡ khi refactor.

## 1. `RETURNS_DEFAULTS` là gì?

`RETURNS_DEFAULTS` là câu trả lời mặc định thường được Mockito dùng cho **lời gọi chưa có stub phù hợp** trên một mock thông thường. Ví dụ:

```java
import static org.mockito.Mockito.mock;

PriceGateway gateway = mock(PriceGateway.class);
```

Lời gọi `mock(PriceGateway.class)` ở trên sử dụng default answer được Mockito cấu hình cho mock thông thường. Để ghi rõ ý định, có thể chỉ định tường minh:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

PriceGateway gateway = mock(PriceGateway.class, Answers.RETURNS_DEFAULTS);
```

Trong nhiều phiên bản Mockito hiện đại, `Answers.RETURNS_DEFAULTS` cung cấp các giá trị cơ bản như số 0, `false`, các collection phổ biến rỗng hoặc `Optional.empty()`. Với những kiểu tham chiếu không có giá trị rỗng được hỗ trợ, nó thường trả `null`. Đây là **quy tắc hoạt động của mock**, không phải lời cam kết rằng hành vi nghiệp vụ thật sẽ trả các giá trị đó.

Ba điểm cần phân biệt:

1. **Lời gọi có stub khớp:** Mockito dùng câu trả lời được cấu hình bằng `when(...).thenReturn(...)`, `thenThrow(...)` hoặc một `Answer` riêng.
2. **Lời gọi chưa có stub khớp:** Mockito dùng default answer, thường là `RETURNS_DEFAULTS`.
3. **Xác minh tương tác:** Mockito vẫn ghi nhận các lời gọi để có thể `verify(...)`, bất kể lời gọi nhận giá trị mặc định hay giá trị stub.

```mermaid
flowchart TD
    A["Gọi phương thức trên mock"] --> B{"Có stub phù hợp?"}
    B -- "Có" --> C["Trả kết quả do stub cung cấp"]
    B -- "Không" --> D["Dùng default Answer: RETURNS_DEFAULTS"]
    D --> E["0, false, empty hoặc null tùy kiểu"]
    A --> F["Ghi nhận lời gọi để verify nếu cần"]
```

Default answer áp dụng cho **mock** đang được tạo với cấu hình tương ứng. Đừng áp dụng máy móc bảng giá trị này cho `spy`: spy thường gọi phương thức thực nếu không bị stub; mock dùng `CALLS_REAL_METHODS` hay `RETURNS_DEEP_STUBS` cũng có cách xử lý khác.

## 2. Bảng giá trị mặc định theo kiểu trả về

Bảng sau mô tả hành vi thường gặp của `RETURNS_DEFAULTS` trên các phiên bản Mockito hiện đại. Một số kiểu và chi tiết triển khai có thể phụ thuộc phiên bản; khi quyết định thiết kế test, hãy dựa vào hợp đồng nghiệp vụ và cấu hình đang chạy.

| Kiểu trả về được khai báo | Giá trị khi chưa stub | Ví dụ |
| --- | --- | --- |
| `boolean`, `Boolean` | `false`, `Boolean.FALSE` | `isEnabled()` |
| `byte`, `short`, `int`, `long` và wrapper tương ứng | Số `0` đúng kiểu | `count()`, `getTotal()` |
| `float`, `double` và wrapper tương ứng | `0.0f`, `0.0d` | `ratio()` |
| `char`, `Character` | Ký tự NUL `'\0'` | `separator()` |
| `List`, `Set`, `Collection`, `Map` và các giao diện collection thông dụng được hỗ trợ | Collection/map rỗng | `findAll()` |
| `Optional<T>`, `OptionalInt`, `OptionalLong`, `OptionalDouble` | Optional rỗng | `findById(id)` |
| `Stream<T>` và một số primitive stream | Stream rỗng | `streamAll()` |
| `Duration`, `Period` | Giá trị zero tương ứng | `timeout()` |
| `String` | Thường là `null` | `findName()` |
| Lớp domain, DTO, `BigDecimal` hoặc kiểu tham chiếu khác chưa được hỗ trợ đặc biệt | Thường là `null` | `loadCustomer()` |
| Mảng, `CompletableFuture<T>` hoặc những kiểu không có quy tắc empty tương ứng | Không nên mặc định suy ra một mảng/future rỗng; thường `null` với `RETURNS_DEFAULTS` | `loadBatch()` |
| `void` | Không có giá trị trả về; lời gọi trên mock thường không làm gì | `send(message)` |

Không nhầm `RETURNS_DEFAULTS` với `RETURNS_MORE_EMPTY_VALUES` hay `RETURNS_SMART_NULLS`: các answer khác có thể bổ sung kết quả như chuỗi/mảng rỗng hoặc đối tượng thông báo lỗi dễ hiểu hơn trong một số trường hợp. Các phương thức đặc biệt kế thừa từ `Object` (như `toString`, `equals`, `hashCode`) cũng được Mockito xử lý riêng; không dùng bảng ở trên để suy ra hành vi của chúng.

**Phân biệt rõ:** kiểu `int` trả `0`, còn kiểu `Integer` cũng thường nhận đối tượng số `0` nhờ cơ chế mặc định của Mockito. Điều này khác với Java khởi tạo một biến tham chiếu `Integer` không gán giá trị, vốn có giá trị `null`.

## 3. Kiểm chứng trực tiếp bằng JUnit 5 và Mockito

Ví dụ dưới đây cho thấy các kiểu trả về tiêu biểu. Các interface và lớp được đặt trong cùng phạm vi package của test để dễ đọc; test sử dụng `Mockito.mock(...)` trực tiếp nên không cần `MockitoExtension` hay `MockitoAnnotations.openMocks(this)`.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.OptionalInt;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Stream;

interface ReturnTypesGateway {
    boolean enabled();
    Boolean enabledBoxed();
    int quantity();
    Long totalBoxed();
    double ratio();
    char marker();
    String title();
    List<String> names();
    Set<String> tags();
    Map<String, Integer> counts();
    Optional<String> note();
    OptionalInt attempt();
    Stream<String> lines();
    Duration timeout();
    BigDecimal amount();
    Customer customer();
    int[] samples();
    CompletableFuture<String> loadAsync();
    void publish(String event);
}

final class Customer {
    private final String id;

    Customer(String id) {
        this.id = id;
    }

    String id() {
        return id;
    }
}
```

Test quan sát kết quả trả về của một mock chưa stub:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class ReturnsDefaultsTest {
    @Test
    void observesReturnTypeDefaults() {
        ReturnTypesGateway gateway = mock(ReturnTypesGateway.class);

        assertFalse(gateway.enabled());
        assertEquals(Boolean.FALSE, gateway.enabledBoxed());
        assertEquals(0, gateway.quantity());
        assertEquals(Long.valueOf(0L), gateway.totalBoxed());
        assertEquals(0.0d, gateway.ratio());
        assertEquals('\0', gateway.marker());

        assertNull(gateway.title());
        assertTrue(gateway.names().isEmpty());
        assertTrue(gateway.tags().isEmpty());
        assertTrue(gateway.counts().isEmpty());
        assertTrue(gateway.note().isEmpty());
        assertFalse(gateway.attempt().isPresent());
        assertEquals(0L, gateway.lines().count());
        assertEquals(Duration.ZERO, gateway.timeout());

        assertNull(gateway.amount());
        assertNull(gateway.customer());
        assertNull(gateway.samples());
        assertNull(gateway.loadAsync());

        gateway.publish("CREATED");
        verify(gateway).publish("CREATED");
    }
}
```

Giải thích các assertion đáng chú ý:

- `names()` trả collection rỗng nên `isEmpty()` là `true`. Test không nên phụ thuộc collection ấy là `ArrayList`, `LinkedList` hay một lớp nội bộ cụ thể.
- `note()` trả `Optional.empty()` nên `isEmpty()` là `true` (có thể dùng `!isPresent()` trên Java 8).
- `title()` và `customer()` chưa được stub nên thường trả `null`. Nếu ngay sau đó gọi `gateway.customer().id()`, mã có thể gây `NullPointerException`.
- `samples()` và `loadAsync()` không tự biến thành mảng/future chứa kết quả hợp lệ. Nếu nghiệp vụ cần dùng các giá trị đó, hãy stub tường minh.
- `publish(...)` trả `void`: lời gọi được ghi nhận để `verify`, nhưng không gửi sự kiện thật.

Đây là **test quan sát cơ chế Mockito**, hữu ích khi học hoặc chẩn đoán môi trường. Trong unit test nghiệp vụ, không cần viết một test chỉ để chứng minh Mockito luôn trả `0` hay `false`. Hãy kiểm tra **hành vi của lớp được test**.

## 4. Vì sao giá trị mặc định có thể che lỗi test?

Xét một service hỏi repository về trạng thái tài khoản rồi quyết định một người có thể tham gia chương trình hay không:

```java
import java.util.Optional;

interface CustomerDirectory {
    Optional<CustomerAccount> findById(String customerId);
}

final class CustomerAccount {
    private final boolean active;

    CustomerAccount(boolean active) {
        this.active = active;
    }

    boolean isActive() {
        return active;
    }
}

final class EligibilityService {
    private final CustomerDirectory directory;

    EligibilityService(CustomerDirectory directory) {
        this.directory = directory;
    }

    boolean canJoin(String customerId) {
        return directory.findById(customerId)
            .map(CustomerAccount::isActive)
            .orElse(false);
    }
}
```

Test sau có thể **pass**, nhưng lý do chưa rõ ràng:

```java
@Test
void deniesUnknownCustomerButDoesNotDescribeRepositoryResponse() {
    CustomerDirectory directory = mock(CustomerDirectory.class);
    EligibilityService service = new EligibilityService(directory);

    assertFalse(service.canJoin("missing"));
}
```

Test không nói repository phản hồi thế nào. Khi `findById("missing")` chưa stub, `RETURNS_DEFAULTS` trả `Optional.empty()`, khiến service vào nhánh `orElse(false)`. Người đọc khó phân biệt test đang mô tả một khách hàng không tồn tại hay vô tình dựa vào giá trị mặc định của Mockito.

Nên chủ động stub điều kiện của mỗi kịch bản:

```java
import org.junit.jupiter.api.Test;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class EligibilityServiceTest {
    @Test
    void deniesCustomerThatDoesNotExist() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("missing"))
            .thenReturn(Optional.empty());
        EligibilityService service = new EligibilityService(directory);

        assertFalse(service.canJoin("missing"));
    }

    @Test
    void permitsActiveCustomer() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("C-1"))
            .thenReturn(Optional.of(new CustomerAccount(true)));
        EligibilityService service = new EligibilityService(directory);

        assertTrue(service.canJoin("C-1"));
    }

    @Test
    void deniesInactiveCustomer() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.findById("C-2"))
            .thenReturn(Optional.of(new CustomerAccount(false)));
        EligibilityService service = new EligibilityService(directory);

        assertFalse(service.canJoin("C-2"));
    }
}
```

Với mỗi test, stubbing mô tả **đầu vào từ phụ thuộc**, còn assertion xác nhận **quyết định của nghiệp vụ**. Đó là điểm khác nhau giữa việc kiểm tra một giá trị mặc định và việc kiểm thử hành vi có ý nghĩa.

## 5. Khi nào cần ghi đè `RETURNS_DEFAULTS` bằng stubbing?

Hãy stub nếu giá trị trả về từ dependency tham gia vào quyết định đang kiểm thử. Ví dụ:

| Phương thức dependency | Nếu không stub | Trong test nghiệp vụ nên làm gì? |
| --- | --- | --- |
| `boolean isAvailable(sku)` | `false` khiến nhánh từ chối hoạt động | Stub `true`/`false` theo tình huống đặt hàng |
| `int remainingSeats()` | `0` có thể khiến luôn báo hết chỗ | Stub số lượng còn chỗ muốn thử |
| `List<Order> findOrders()` | Danh sách rỗng có thể làm report trống | Stub danh sách có phần tử khi kiểm tra tổng hợp |
| `Optional<User> findById(id)` | `Optional.empty()` mô tả “không tìm thấy” | Stub `Optional.of(user)` hoặc `Optional.empty()` tường minh |
| `PaymentResult charge(...)` | `null` có thể gây `NullPointerException` | Stub `PaymentResult` phù hợp với nhánh thành công/lỗi |
| `void sendNotification(...)` | Không thực hiện hành vi | Chỉ `verify` nếu việc gửi là hợp đồng cần kiểm tra |

Ví dụ với collection:

```java
import java.util.List;

interface ProductCatalog {
    List<String> eligibleSkus(String market);
}

final class ListingService {
    private final ProductCatalog catalog;

    ListingService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    int countEligible(String market) {
        return catalog.eligibleSkus(market).size();
    }
}
```

```java
import org.junit.jupiter.api.Test;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ListingServiceTest {
    @Test
    void countsEligibleProducts() {
        ProductCatalog catalog = mock(ProductCatalog.class);
        when(catalog.eligibleSkus("VN"))
            .thenReturn(List.of("SKU-01", "SKU-02", "SKU-03"));

        ListingService service = new ListingService(catalog);

        assertEquals(3, service.countEligible("VN"));
    }
}
```

Nếu bỏ `when(...)` ở đây, `eligibleSkus("VN")` thường là danh sách rỗng và `countEligible` trả `0`. Assertion `assertEquals(3, ...)` làm lộ thiếu sót đó; một assertion quá yếu như `assertTrue(service.countEligible("VN") >= 0)` lại có thể pass mà không kiểm tra điều gì hữu ích.

## 6. Tương tác mặc định không đồng nghĩa với xác minh nghiệp vụ

Mockito ghi lại lời gọi trên mock ngay cả khi không có stub. Ví dụ:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

AuditSink audit = mock(AuditSink.class);
audit.record("ORDER_PAID");
verify(audit).record("ORDER_PAID");
```

Ở ví dụ này, `AuditSink` có dạng:

```java
interface AuditSink {
    void record(String event);
}
```

Không cần `doNothing().when(audit).record(...)`: lời gọi `void` trên mock thông thường vốn không thực thi hành vi thật. Nếu test cần mô phỏng lỗi khi gửi audit, ta có thể chủ động dùng:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Audit unavailable"))
    .when(audit).record("ORDER_PAID");
```

Lúc này câu trả lời của method đã được cấu hình thành ném exception. Nó không còn đơn thuần là hành vi mặc định.

Nên dùng `verify(...)` khi **tương tác là phần hợp đồng cần bảo đảm**: ví dụ service phải gửi thông báo sau khi thanh toán thành công. Với một phép tính có kết quả trả về, assertion trên kết quả thường có giá trị hơn việc verify toàn bộ lời gọi bên trong. Lạm dụng `verifyNoMoreInteractions(...)` hoặc kiểm tra thứ tự gọi cho những chi tiết không quan trọng khiến test dễ hỏng khi refactor.

### Matcher và `ArgumentCaptor` trong tình huống thực tế

Nếu thông điệp gửi ra là một đối tượng nhiều trường, có thể dùng `ArgumentCaptor` để kiểm tra những trường có ý nghĩa:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentEvent> eventCaptor =
    ArgumentCaptor.forClass(PaymentEvent.class);

verify(auditSink).record(eventCaptor.capture());

assertEquals("ORDER-42", eventCaptor.getValue().orderId());
```

Đoạn trên minh họa trong một test mà `auditSink` có phương thức `record(PaymentEvent)` và `PaymentEvent` có accessor `orderId()`; các kiểu này cần được khai báo trong mã nghiệp vụ của ví dụ tương ứng. Captor thu thập đối số đã truyền, **không điều khiển kết quả trả về mặc định**.

Khi dùng argument matcher trong lời gọi nhiều tham số, cần dùng matcher cho **mọi tham số** của cùng lời gọi. Ví dụ:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;

when(paymentGateway.charge(eq("ORDER-42"), anyString()))
    .thenReturn("RECEIPT-1");
```

Ở đây giả sử `paymentGateway.charge(String orderId, String paymentToken)` trả `String`. `eq` và `anyString` chỉ quyết định lời gọi nào được stub, không thay đổi cơ chế `RETURNS_DEFAULTS` của những lời gọi còn lại.

## 7. Các default answer khác: dùng khi thật sự cần

Mockito cho phép thay đổi câu trả lời mặc định khi tạo mock:

```java
import org.mockito.Answers;
import static org.mockito.Mockito.mock;

CustomerDirectory directory =
    mock(CustomerDirectory.class, Answers.RETURNS_SMART_NULLS);
```

So sánh ngắn:

| Answer | Ý nghĩa chính | Lưu ý |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Trả các giá trị mặc định theo kiểu | Thường đủ cho mock trong unit test |
| `RETURNS_SMART_NULLS` | Cố gắng cung cấp thông tin dễ chẩn đoán hơn cho một số kết quả null | Không thay thế việc stub dữ liệu đúng nghiệp vụ |
| `RETURNS_MOCKS` | Có thể trả tiếp mock cho một số kiểu tham chiếu | Dễ che thiếu stub; không nên mặc định chọn |
| `RETURNS_DEEP_STUBS` | Hỗ trợ stub các chuỗi gọi phương thức lồng nhau | Có thể khuyến khích thiết kế phụ thuộc sâu, khó bảo trì |
| `CALLS_REAL_METHODS` | Dùng triển khai thực cho một số lời gọi | Có thể gây tác dụng phụ, khác hoàn toàn `RETURNS_DEFAULTS` |

Ví dụ với deep stubs:

```java
// Minh họa cú pháp; không khuyến khích dùng mặc định.
ServiceClient client = mock(ServiceClient.class, Answers.RETURNS_DEEP_STUBS);
when(client.connection().session().token()).thenReturn("TEST-TOKEN");
```

Đoạn trên giả định `ServiceClient` và các kiểu phụ thuộc có các phương thức `connection()`, `session()`, `token()` tương ứng. Nếu phải dùng chuỗi phương thức sâu chỉ để test một service, hãy cân nhắc tách interface ở đúng ranh giới hoặc tiêm cộng tác viên cần thiết trực tiếp.

Với test dùng spy, lời gọi chưa stub thường chạy mã thực. Chẳng hạn, `when(spy.calculate()).thenReturn(...)` có thể gọi `calculate()` ngay khi cấu hình; khi phù hợp, dùng `doReturn(...).when(spy).calculate()` để tránh điều đó. Không xem spy như một mock sử dụng `RETURNS_DEFAULTS`.

## 8. Các lỗi thường gặp khi dựa vào giá trị mặc định

**1. Kết luận “mock trả null cho mọi kiểu”.** Sai vì primitive/wrapper thường về 0 hoặc `false`; collection/Optional/stream thông dụng thường rỗng. Cần nhìn kiểu trả về cụ thể.

**2. Kết luận “mọi reference type đều được trả đối tượng rỗng”.** Sai vì `String`, nhiều lớp domain, mảng và kiểu bất đồng bộ có thể là `null`. Không gọi tiếp method trên kết quả nếu chưa stub hoặc xử lý null phù hợp.

**3. Không stub nhánh thành công nên test chỉ chạy nhánh lỗi.** Giá trị mặc định `false`, `0` hoặc `Optional.empty()` có thể khiến service rẽ nhánh từ chối. Test cần mô tả đầu vào phụ thuộc bằng stubbing tường minh.

**4. Nhầm một lời gọi đã được verify với việc chạy hành vi thật.** `verify(audit).record(...)` chỉ khẳng định mock ghi nhận lời gọi; mock không tự gửi dữ liệu sang hệ thống audit.

**5. Dùng `lenient()` để che thiếu stub hoặc cấu hình sai.** `lenient()` thay đổi một số kiểm tra strict stubbing, không tạo dữ liệu nghiệp vụ và không xử lý lỗi classpath/plugin.

**6. Giả định giá trị mặc định là hợp đồng ổn định cho mọi phiên bản.** Mockito có những kiểu đặc biệt được hỗ trợ khác nhau theo phiên bản. Trong test nghiệp vụ, chủ động stub những kết quả quan trọng và không assert lớp triển khai collection nội bộ.

**7. Verify mọi lời gọi không có stub.** Một mock có thể ghi nhận rất nhiều thao tác, nhưng test chỉ nên verify tương tác thực sự có ý nghĩa; điều này giúp giảm test dễ vỡ khi refactor.

## 9. Quy trình chọn assertion và stubbing theo kiểu trả về

Khi viết unit test với Mockito, có thể đi theo trình tự:

1. **Xác định điều cần chứng minh:** kết quả trả về, exception, trạng thái hay một tương tác với hệ thống ngoài?
2. **Liệt kê lời gọi dependency trên nhánh đó:** mỗi lời gọi nhận kiểu dữ liệu gì và giá trị ấy có ảnh hưởng đến quyết định của mã đang test không?
3. **Stub dữ liệu cần cho kịch bản:** dùng `when(...).thenReturn(...)` hoặc `thenThrow(...)` để tạo input có ý nghĩa, nhất là với `boolean`, `Optional` và collection.
4. **Gọi phương thức thật của đối tượng được test:** Mockito chỉ thay thế phần dependency thích hợp.
5. **Assert hành vi quan sát được:** ví dụ tổng tiền, danh sách kết quả, exception hoặc trạng thái.
6. **Verify có chọn lọc:** dùng `verify`, matcher hoặc `ArgumentCaptor` khi tương tác hoặc nội dung lời gọi là yêu cầu của hợp đồng.
7. **Kiểm tra test có thể pass nhầm không:** thử nghĩ nếu bỏ stub quan trọng thì `RETURNS_DEFAULTS` có tạo ra kết quả khiến assertion vẫn pass hay không.

### Tự kiểm tra

**Câu 1.** `int remaining()` và `Integer remainingBoxed()` trên mock chưa stub thường trả gì?

**Trả lời:** cả hai thường trả số `0` đúng kiểu; wrapper `Integer` không mặc định `null` trong `RETURNS_DEFAULTS`.

**Câu 2.** `Optional<User> findById(id)` chưa stub làm test “không tìm thấy user” pass. Có nên coi đó là test đầy đủ không?

**Trả lời:** nên stub `Optional.empty()` tường minh để mô tả nhánh đang kiểm tra, và thêm kịch bản `Optional.of(user)` cho nhánh tìm thấy.

**Câu 3.** `void send(event)` chưa stub có cần `doNothing()` để không gửi event thật không?

**Trả lời:** không. Lời gọi `void` trên mock thông thường mặc định không chạy hành vi thật; chỉ dùng `verify` nếu việc gửi event là hợp đồng cần kiểm tra.

**Câu 4.** `customerService.load().getName()` gây `NullPointerException` trên mock chưa stub. Nguyên nhân gần nhất là gì?

**Trả lời:** `load()` trả một đối tượng domain chưa được stub, thường là `null`. Cần stub kết quả `load()` phù hợp hoặc thiết kế lại ranh giới dependency; không nên bật deep stubs chỉ để che thiếu cấu hình.

**Ghi nhớ:** `RETURNS_DEFAULTS` giúp mock có câu trả lời an toàn ở mức cơ bản khi chưa stub, nhưng **giá trị mặc định không thay thế dữ liệu nghiệp vụ**. Hãy đọc kiểu trả về để đoán đúng hành vi, stub những điều kiện thật sự quan trọng, assert kết quả quan sát được và chỉ verify các tương tác có ý nghĩa. Đó là cách dùng Mockito để cô lập phụ thuộc mà vẫn giữ unit test Java dễ hiểu và bền vững khi refactor.
