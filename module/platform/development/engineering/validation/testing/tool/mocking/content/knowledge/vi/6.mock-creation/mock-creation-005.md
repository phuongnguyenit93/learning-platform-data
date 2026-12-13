# Giới hạn của `@InjectMocks` với đồ thị phụ thuộc phức tạp

## 1. Vì sao `@InjectMocks` có thể gây hiểu nhầm?

Trong unit test Java, Mockito giúp cô lập phụ thuộc bằng `@Mock`, `@Spy` và các API như `when(...)`, `verify(...)`, `ArgumentCaptor`. Annotation `@InjectMocks` làm ngắn phần thiết lập: Mockito cố gắng đưa những mock hoặc spy có sẵn trong test vào đối tượng đang được kiểm thử (SUT). Với một lớp có vài collaborator trực tiếp, cách này khá tiện.

Nhưng **`@InjectMocks` không phải dependency injection container**. Nó không tự xây dựng toàn bộ đồ thị đối tượng gồm service, repository, client, cấu hình và các phụ thuộc lồng nhau. Càng nhiều tầng hoặc nhiều kiểu phụ thuộc giống nhau, việc khởi tạo tự động càng dễ làm test có `null`, đi nhầm nhánh hoặc phụ thuộc ngầm vào cấu trúc constructor.

Ví dụ, `ReservationService` cần `StockCheck`, trong khi implementation thật `DefaultStockCheck` lại cần `StockGateway`:

```mermaid
flowchart TD
    S[ReservationService - SUT] --> C[StockCheck]
    S --> R[ReservationStore]
    C --> I[DefaultStockCheck]
    I --> G[StockGateway]
    T[JUnit test] -. "@Mock StockGateway" .-> G
    T -. "@Mock ReservationStore" .-> R
    T -. "@InjectMocks ReservationService" .-> S
```

Chỉ khai báo mock `StockGateway` và `ReservationStore` không tạo ra `DefaultStockCheck` để điền vào `ReservationService`. Đây là ranh giới chính của bài học: **tự chọn đối tượng nào dùng thật, đối tượng nào bị thay bằng test double, rồi nối các tầng một cách rõ ràng**.

## 2. `@InjectMocks` thực sự làm gì?

Khi Mockito xử lý một trường được đánh dấu `@InjectMocks`, nó thử các chiến lược chèn phụ thuộc theo thứ tự được mô tả trong Javadoc:

| Chiến lược | Cách hoạt động | Điểm cần chú ý |
| --- | --- | --- |
| **Constructor injection** | Ưu tiên constructor có nhiều tham số nhất, tìm đối tượng mock/spy phù hợp đã khai báo trong test để làm đối số | Đối số tham chiếu không tìm được có thể được truyền `null`; nếu khởi tạo thành công, Mockito không thử setter hoặc field injection nữa |
| **Setter/property injection** | Nếu phù hợp với chiến lược tiếp theo, tìm setter và đối chiếu mock theo kiểu; tên có thể được dùng khi có nhiều ứng viên cùng kiểu | Không thay thế được cấu hình runtime, lifecycle hoặc một container thực sự |
| **Field injection** | Thử gán mock vào field thông qua reflection, chủ yếu dựa vào kiểu và có thể dựa vào tên | Không gán các field `static` hoặc `final` theo chiến lược field injection |

Nếu thiếu một dependency, Mockito **không bảo đảm báo lỗi injection trực tiếp**. Test có thể chỉ thất bại khi SUT sử dụng một trường còn `null`. Những constructor chứa kiểu không mock được cũng có thể khiến chiến lược constructor injection không áp dụng; không nên thiết kế test dựa vào việc Mockito luôn chọn được một đường fallback nhất định.

Một số hệ quả quan trọng:

- `@InjectMocks` làm việc với mock/spy đã khai báo; nó **không tự tạo một object thật của dependency, rồi tiếp tục chèn mock vào dependency đó**.
- Nó không đọc `@Autowired`, `@Qualifier`, `@Value`, cấu hình Spring hoặc quy tắc chọn bean của framework để dựng một application context.
- Annotation không xác minh mọi dependency của SUT đã được điền đầy đủ và đúng vai trò.
- Nếu có nhiều mock cùng kiểu, đặc biệt trong constructor, không nên suy đoán rằng tên field sẽ luôn giải quyết được việc chọn đúng đối số. Logic khớp tên được tài liệu mô tả rõ hơn ở setter/field injection.

Trong JUnit Jupiter, dùng `@ExtendWith(MockitoExtension.class)` để khởi tạo các annotation Mockito cho từng test. Nếu không dùng extension, có thể chủ động gọi `MockitoAnnotations.openMocks(this)` và đóng `AutoCloseable` đúng vòng đời. Không nên dùng cả hai cơ chế khởi tạo cho cùng test class.

## 3. Ví dụ Java: đồ thị phụ thuộc hai tầng

Giả sử ứng dụng cần kiểm tra tồn kho trước khi lưu một lượt đặt trước. `ReservationService` chịu trách nhiệm điều phối; `DefaultStockCheck` dùng một cổng lấy số lượng tồn; `ReservationStore` chịu trách nhiệm lưu kết quả.

Đặt các lớp trong package `com.example.reservation`; ví dụ dùng Java 17, JUnit Jupiter và Mockito. Mỗi `public interface` hoặc `public class` bên dưới thuộc một file `.java` cùng tên.

### 3.1. Các hợp đồng hạ tầng

```java
// StockGateway.java
package com.example.reservation;

public interface StockGateway {
    int availableUnits(String sku);
}
```

```java
// ReservationStore.java
package com.example.reservation;

public interface ReservationStore {
    void save(String sku, int quantity);
}
```

`StockGateway` và `ReservationStore` là các ranh giới phù hợp để dùng mock trong unit test: một bên cung cấp đầu vào gián tiếp, bên kia đại diện cho side effect ghi dữ liệu.

### 3.2. Chính sách kiểm tra tồn kho

```java
// StockCheck.java
package com.example.reservation;

public interface StockCheck {
    boolean canReserve(String sku, int quantity);
}
```

```java
// DefaultStockCheck.java
package com.example.reservation;

public final class DefaultStockCheck implements StockCheck {
    private final StockGateway stockGateway;

    public DefaultStockCheck(StockGateway stockGateway) {
        this.stockGateway = stockGateway;
    }

    @Override
    public boolean canReserve(String sku, int quantity) {
        return stockGateway.availableUnits(sku) >= quantity;
    }
}
```

`DefaultStockCheck` có một phụ thuộc riêng là `StockGateway`. Hợp đồng `StockCheck` còn cho phép kiểm thử **chỉ riêng `ReservationService`** bằng cách mock trực tiếp chính sách này khi cần.

### 3.3. Đối tượng đang kiểm thử

```java
// ReservationService.java
package com.example.reservation;

public final class ReservationService {
    private final StockCheck stockCheck;
    private final ReservationStore store;

    public ReservationService(StockCheck stockCheck, ReservationStore store) {
        this.stockCheck = stockCheck;
        this.store = store;
    }

    public boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        if (!stockCheck.canReserve(sku, quantity)) {
            return false;
        }

        store.save(sku, quantity);
        return true;
    }
}
```

Ví dụ cố ý để constructor ngắn, chưa kiểm tra `null`, nhằm thấy hậu quả của một đồ thị khởi tạo thiếu dependency ở phần kế tiếp. Trong mã sản phẩm, có thể sử dụng `Objects.requireNonNull(...)` để phát hiện cấu hình thiếu ngay khi tạo service.

## 4. Sai lầm phổ biến: mong `@InjectMocks` tự tạo toàn bộ đồ thị

Đây là **test minh họa lỗi**, không nên giữ trong test suite:

```java
package com.example.reservation;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BrokenReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    @InjectMocks ReservationService service;

    @Test
    void reserveOrder() {
        service.reserve("SKU-7", 2); // Lỗi: stockCheck có thể vẫn là null.
    }
}
```

`@InjectMocks` nhìn thấy constructor `ReservationService(StockCheck, ReservationStore)`. Nó tìm được mock của `ReservationStore`, nhưng **không có mock/spy nào mang kiểu `StockCheck`**. Mockito không suy luận rằng cần tạo `new DefaultStockCheck(stockGateway)` để lấp chỗ trống. Với constructor này, dependency `StockCheck` chưa được đáp ứng có thể bị truyền `null`. Khi `reserve(...)` gọi `stockCheck.canReserve(...)`, test gặp `NullPointerException`.

Nếu thêm `Objects.requireNonNull(stockCheck, "stockCheck")` trong constructor, lỗi cấu hình sẽ xuất hiện sớm hơn, ngay lúc Mockito thử tạo `ReservationService`. Đó là fail-fast có lợi, nhưng vẫn **không giải quyết** việc thiếu một object ở giữa đồ thị.

Không nên chữa lỗi bằng cách thêm stubbing trên `stockGateway`: dù `when(stockGateway.availableUnits("SKU-7")).thenReturn(5)` được khai báo, chẳng có `DefaultStockCheck` nào gọi đến mock đó. Trong chế độ strict của `MockitoExtension`, stubbing thừa còn có thể khiến test báo `UnnecessaryStubbingException`.

## 5. Cách khắc phục: dựng đồ thị tường minh tại test setup

Khi mục tiêu là kiểm thử luồng `ReservationService` kết hợp cùng chính sách tồn kho thật, hãy tạo `DefaultStockCheck` bằng tay rồi truyền nó vào SUT. Mockito vẫn quản lý **hai mock ở ranh giới hạ tầng**.

```java
package com.example.reservation;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock StockGateway stockGateway;
    @Mock ReservationStore store;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        StockCheck stockCheck = new DefaultStockCheck(stockGateway);
        service = new ReservationService(stockCheck, store);
    }

    @Test
    void savesReservationWhenStockIsEnough() {
        when(stockGateway.availableUnits("SKU-7")).thenReturn(5);

        assertTrue(service.reserve("SKU-7", 2));

        verify(store).save("SKU-7", 2);
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        when(stockGateway.availableUnits("SKU-7")).thenReturn(1);

        assertFalse(service.reserve("SKU-7", 2));

        verifyNoInteractions(store);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("SKU-7", 0));

        verifyNoInteractions(stockGateway, store);
    }
}
```

`@BeforeEach` tạo lại các object cần thiết theo thứ tự dễ quan sát:

1. Mockito tạo mock `StockGateway` và `ReservationStore` nhờ extension.
2. Test tạo **implementation thật** `DefaultStockCheck`, truyền vào mock `StockGateway`.
3. Test tạo `ReservationService`, truyền `StockCheck` và mock `ReservationStore`.
4. Mỗi test đặt stub cho tình huống cụ thể, chạy SUT và assert kết quả hoặc tương tác có ý nghĩa.

Từ đây, người đọc biết chính xác logic nào đang chạy thật và phụ thuộc nào bị thay thế. Ví dụ này kiểm tra **sự phối hợp của hai lớp** `ReservationService` và `DefaultStockCheck` trong một test cô lập hạ tầng; không cần dựng Spring container hay database. Nếu mục tiêu chỉ kiểm thử riêng logic điều phối trong `ReservationService`, có một cách nhỏ hơn ở phần tiếp theo.

## 6. Chọn ranh giới unit test: mock trực tiếp phụ thuộc của SUT

Muốn kiểm thử **chỉ `ReservationService`**, ta có thể mock `StockCheck` trực tiếp, còn `DefaultStockCheck` được kiểm thử riêng. Khi đó không cần tạo hoặc mock `StockGateway` trong test của service:

```java
@ExtendWith(MockitoExtension.class)
class ReservationServiceIsolatedTest {
    @Mock StockCheck stockCheck;
    @Mock ReservationStore store;

    @Test
    void delegatesStockDecisionAndSavesReservation() {
        when(stockCheck.canReserve("SKU-7", 2)).thenReturn(true);
        ReservationService service = new ReservationService(stockCheck, store);

        assertTrue(service.reserve("SKU-7", 2));
        verify(store).save("SKU-7", 2);
    }
}
```

Đoạn ví dụ trên cần các import `@Test`, `@ExtendWith`, `@Mock`, `MockitoExtension`, `assertTrue`, `when`, `verify` tương ứng như ở test hoàn chỉnh phía trước. Trong trường hợp **cả hai phụ thuộc trực tiếp đều có mock**, dạng sau cũng có thể hoạt động và khá ngắn:

```java
@Mock StockCheck stockCheck;
@Mock ReservationStore store;
@InjectMocks ReservationService service;
```

Nhưng constructor tường minh `new ReservationService(stockCheck, store)` thường minh bạch hơn khi cần biết chính xác SUT được khởi tạo ra sao hoặc khi đồ thị có nhiều tầng. Không cần một annotation injection nếu một lệnh `new` đã diễn đạt đầy đủ ý định của test.

## 7. Các trường hợp phức tạp khác dễ gây lỗi

### 7.1. Nhiều dependency có cùng kiểu

Giả sử một dịch vụ phải gửi thông báo qua hai kênh, cả hai dùng chung interface:

```java
interface NotificationPort {
    void send(String message);
}

final class DualChannelNotifier {
    private final NotificationPort primary;
    private final NotificationPort backup;

    DualChannelNotifier(NotificationPort primary, NotificationPort backup) {
        this.primary = primary;
        this.backup = backup;
    }
}
```

Nếu test có hai `@Mock NotificationPort`, việc chèn qua constructor có thể **không phân biệt được ý nghĩa** `primary` và `backup` chỉ bằng kiểu. Tên mock có thể giúp Mockito khớp trường hợp setter hoặc field injection, nhưng đừng dựa vào cơ chế đó để suy luận chắc chắn về constructor injection. Hãy truyền rõ ràng:

```java
@Mock NotificationPort primary;
@Mock NotificationPort backup;

DualChannelNotifier notifier = new DualChannelNotifier(primary, backup);
```

Như vậy, việc đổi thứ tự hoặc mở rộng constructor sẽ được phản ánh trực tiếp tại nơi setup, tránh tình trạng test qua được do hai vai trò vô tình nhận cùng một mock.

### 7.2. Thiếu cấu hình, primitive hoặc giá trị do runtime cấp

Một class có constructor `Service(Gateway gateway, int timeoutMillis, String endpoint)` không thể trông chờ Mockito tự lấy `timeoutMillis` hay `endpoint` từ `application.yml`, biến môi trường hoặc `@Value`. Nếu các đối số không thể được cung cấp bằng mock, constructor injection có thể không áp dụng. Test nên tự cung cấp giá trị cấu hình hợp lệ qua constructor, factory hoặc cấu hình test rõ ràng.

Tương tự, `@InjectMocks` không gọi các callback lifecycle như `@PostConstruct`, không thiết lập transaction/proxy và không chọn bean theo `@Qualifier` như Spring. Muốn kiểm tra wiring thật của framework thì đó là bài toán **integration test**, không phải trách nhiệm của Mockito.

### 7.3. Field `final` hoặc trạng thái dùng chung

Mockito có thể truyền mock vào **constructor** để khởi tạo một field `final`, nhưng chiến lược *field injection* không tự gán lại field `final` hoặc `static`. Một dependency được cất trong singleton, registry tĩnh hoặc tạo bằng `new` bên trong phương thức cũng không tự nhiên trở thành đối tượng được `@InjectMocks` điều khiển. Khi các phụ thuộc đó cần thay thế, thiết kế nên bộc lộ chúng qua constructor hoặc ranh giới rõ ràng.

### 7.4. Phụ thuộc vòng và chuỗi khởi tạo nhiều lớp

Nếu `A` cần `B`, `B` lại cần `C`, rồi `C` cần `A`, `@InjectMocks` không có nhiệm vụ giải quyết vòng phụ thuộc. Thêm `@InjectMocks` vào cả ba field trong test cũng không biến Mockito thành một container đệ quy. Cần xem lại trách nhiệm thiết kế, cắt vòng hoặc cung cấp mock ngay tại ranh giới cần kiểm thử.

### 7.5. Lạm dụng `@Spy` để ghép đồ thị

`@Spy` có thể giữ hành vi của object thật và ghi nhận lời gọi, nhưng phương thức thật của spy vẫn có thể chạy. Việc dùng spy như biện pháp chữa tất cả dependency chưa được dựng thường khiến test khó đoán; khi stubbing, `when(spy.method())` còn có thể chạy phương thức thật lúc thiết lập. Nếu bắt buộc thay thế phản hồi, có thể dùng `doReturn(value).when(spy).method()` để tránh lời gọi thật ở thời điểm stubbing. Với một object đơn giản, tạo instance thật hoặc mock interface rõ ràng vẫn dễ hiểu hơn.

## 8. Hướng xử lý khi test dùng `@InjectMocks` thất bại

| Hiện tượng | Nguyên nhân có thể | Hành động phù hợp |
| --- | --- | --- |
| `NullPointerException` ở collaborator bên trong SUT | Mockito không tìm được dependency cho constructor hoặc field | Kiểm tra đồ thị và tự dựng constructor theo thứ tự đầy đủ |
| Có `@Mock Repository` nhưng một service trung gian vẫn `null` | Mockito không tạo object trung gian đệ quy | Tạo service trung gian thật hoặc mock trực tiếp phụ thuộc mà SUT nhận |
| Hai đối số cùng interface dùng nhầm mock | Khớp chỉ theo kiểu không phân biệt vai trò trong constructor | Gọi constructor tường minh với các mock đúng vị trí |
| `UnnecessaryStubbingException` | Stub cho tầng dưới không hề được gọi, hoặc kịch bản không đi qua nhánh đó | Bỏ stub thừa, kiểm tra tuyến gọi và thiết kế lại ranh giới test |
| `@Mock`/`@InjectMocks` không được khởi tạo | Thiếu `MockitoExtension` hoặc cách khởi tạo annotation tương đương | Dùng `@ExtendWith(MockitoExtension.class)` cho JUnit Jupiter |
| Test yêu cầu `@Autowired`, `@Value` hoặc proxy đang có trong ứng dụng thật | Đang nhầm Mockito với cơ chế khởi tạo framework | Cung cấp cấu hình tường minh trong unit test hoặc viết integration test phù hợp |

Một chiến lược giúp lỗi xuất hiện sớm là xác minh dependency quan trọng trong constructor:

```java
public ReservationService(StockCheck stockCheck, ReservationStore store) {
    this.stockCheck = java.util.Objects.requireNonNull(stockCheck, "stockCheck");
    this.store = java.util.Objects.requireNonNull(store, "store");
}
```

Thay constructor trong ví dụ bằng phiên bản này giúp phát hiện thiếu `StockCheck` lúc khởi tạo thay vì đợi tới khi `reserve(...)` được gọi. Đó là một cải thiện khả năng chẩn đoán, không thay thế việc chọn và nối đúng các dependency.

## 9. Quy tắc chọn `@InjectMocks` hoặc constructor tường minh

| Hoàn cảnh | Gợi ý |
| --- | --- |
| SUT nhỏ, chỉ có vài dependency trực tiếp và mỗi loại có một mock tương ứng | `@InjectMocks` là cách viết gọn có thể chấp nhận được |
| SUT có nhiều tầng service → policy → gateway | Dựng object trung gian tường minh hoặc mock ngay interface mà SUT cần |
| Có nhiều mock cùng interface, constructor dài hoặc cấu hình primitive/String | Ưu tiên tự gọi constructor với đối số rõ vị trí |
| Cần chạy logic thật của nhiều lớp nhưng cô lập database/API | Dùng object thật ở các tầng được lựa chọn và mock các cổng hạ tầng |
| Chỉ cần kiểm thử hành vi một lớp riêng lẻ | Mock trực tiếp collaborator của lớp đó; test collaborator riêng |
| Cần xác thực cấu hình, proxy, transaction hoặc mapping của framework | Viết integration test với môi trường phù hợp |

Nguyên tắc xuyên suốt: **test phải tự nói rõ phạm vi**. Tránh để một sự thay đổi constructor hoặc việc thêm dependency mới âm thầm biến unit test thành một test chạy trên đồ thị khác mong muốn. Cũng tránh `verify(...)` mọi lời gọi: chỉ xác minh số lần hoặc đối số khi đó là hợp đồng nghiệp vụ, như thao tác `store.save(...)` khi đặt trước thành công.

## 10. Bài tập thực hành

1. **Tái hiện thiếu dependency:** Dùng `BrokenReservationServiceTest` ở mục 4, quan sát lỗi. Sau đó thêm `@Mock StockCheck stockCheck` và xác định test thay đổi theo hướng nào. Nó còn chạy logic của `DefaultStockCheck` không?
2. **Cô lập ở tầng khác:** Viết test riêng cho `DefaultStockCheck` bằng mock `StockGateway`: stub trả `3`, kiểm tra `canReserve("SKU-7", 2)` là `true` và `canReserve("SKU-7", 4)` là `false`.
3. **Tìm stubbing thừa:** Trong test từ chối số lượng `0`, thêm một `when(stockGateway.availableUnits("SKU-7")).thenReturn(5)`. Với strict stubbing, tìm hiểu vì sao Mockito báo dùng thừa và sửa bằng cách loại bỏ stub không cần thiết.
4. **Phân biệt hai mock cùng kiểu:** Thêm một `NotificationPort` thứ hai vào constructor của một lớp dịch vụ. So sánh setup dùng `@InjectMocks` và `new Service(primary, backup)`; xác định phiên bản nào biểu đạt vai trò rõ ràng hơn.
5. **Phát hiện thiếu phụ thuộc sớm:** Thay constructor `ReservationService` bằng phiên bản có `Objects.requireNonNull`, chạy lại ví dụ lỗi và ghi nhận thời điểm ngoại lệ xuất hiện.

Checklist tự đánh giá: Test đang kiểm thử một class hay một nhóm class? Có dependency nào trong constructor chưa được đáp ứng không? Mock đã được đặt đúng ranh giới chưa? Các object trung gian cần chạy thật đã được dựng tường minh chưa? Có loại bỏ `when(...)` và xác minh tương tác không phục vụ yêu cầu nghiệp vụ chưa?

**Ghi nhớ:** `@InjectMocks` là tiện ích chèn mock/spy vào **một đối tượng mục tiêu**, không phải công cụ dựng đồ thị ứng dụng. Với dependency nhiều tầng, nhiều đối số cùng kiểu hoặc cấu hình runtime, constructor injection tường minh thường an toàn và dễ đọc hơn. Dùng Mockito để cô lập ranh giới đã chọn, rồi ưu tiên assertion về hành vi nghiệp vụ thay vì phụ thuộc vào cách bố trí nội bộ của các lớp.

*Tham khảo cơ chế injection: [Mockito 5 Javadoc – `@InjectMocks`](https://javadoc.io/static/org.mockito/mockito-core/5.5.0/org/mockito/InjectMocks.html).*
