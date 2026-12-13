# Tạo mock bằng Mockito.mock và đặt tên hỗ trợ chẩn đoán

Trong unit test Java, **`Mockito.mock(...)`** tạo một đối tượng thay thế (*test double*) cho cộng tác viên của lớp đang kiểm thử. Ta có thể cấu hình đối tượng đó trả kết quả mong muốn bằng `when(...).thenReturn(...)` và kiểm tra các tương tác quan trọng bằng `verify(...)`. Khi bài test có nhiều cộng tác viên cùng kiểu hoặc thông báo lỗi dài, **đặt tên mock có ý nghĩa** giúp nhận ra ngay lời gọi nào bị thiếu hoặc sai đối số.

Bài học thuộc chương **Khởi tạo mock** của module Mockito và test double: tập trung vào cách gọi `mock(Class)`, `mock(Class, String)`, `withSettings().name(...)`, so sánh với `@Mock(name = ...)`, và sử dụng tên để chẩn đoán lỗi mà không khiến test phụ thuộc quá nhiều vào chi tiết triển khai.

## 1. `Mockito.mock(...)` tạo ra đối tượng gì?

Giả sử một `ShipmentService` cần hỏi hệ thống tồn kho và lưu lệnh giao hàng. Trong production, cộng tác viên có thể gọi HTTP hoặc cơ sở dữ liệu; trong unit test, ta cấp các mock trực tiếp cho service qua constructor.

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["ShipmentService<br/>SUT thật"]
    S --> G["StockGateway<br/>Mockito mock"]
    S --> R["ShipmentStore<br/>Mockito mock"]
    G -. "triển khai production" .-> H["HTTP / inventory API"]
    R -. "triển khai production" .-> D["Database"]
~~~

Với câu lệnh:

~~~java
StockGateway stock = Mockito.mock(StockGateway.class);
~~~

Mockito tạo một đối tượng tương thích kiểu `StockGateway`, có khả năng ghi nhận lời gọi và nhận quy tắc *stubbing*. Đối tượng này **không tự trở thành** triển khai HTTP thật, không thực thi nghiệp vụ của interface và cũng không có dữ liệu tồn kho trừ khi test cấu hình hành vi phù hợp.

Những đặc điểm cần phân biệt:

- **Kiểu của mock:** đối tượng trả về được gán cho biến cùng kiểu interface hoặc class cần thay thế; compiler vẫn kiểm tra các method có thể gọi.
- **Phản hồi mặc định:** khi không stub, mock thông thường dùng câu trả lời mặc định của Mockito, chẳng hạn `false` cho `boolean`, `0` cho số nguyên hoặc `null` cho nhiều kiểu tham chiếu. Một số kiểu đặc biệt như collection/optional có câu trả lời mặc định riêng; không nên suy đoán tất cả kiểu đều trả `null`.
- **Lịch sử tương tác:** mock ghi nhận các lời gọi để `verify(...)` có thể xác minh sau đó.
- **Không chạy logic thật theo mặc định:** phương thức của cộng tác viên được mock thường không chạy implementation thật. Để giữ một phần hành vi thật cần cơ chế khác như spy, nhưng phải cân nhắc tác dụng ngoài.
- **Phạm vi sử dụng:** trong unit test, thường tạo mock cho những cổng truy cập mạng, database, thời gian hoặc tác động ngoài; các value object và phép tính thuần thường nên dùng đối tượng thật.

Mockito vừa hỗ trợ vai trò *stub* (chỉ cấu hình phản hồi), vừa hỗ trợ vai trò *mock* theo nghĩa kiểm thử tương tác. Cách dùng trong từng bài test quyết định mục đích, không phải tên biến.

## 2. Ba cú pháp tạo mock thường gặp

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

// 1. Tạo mock theo kiểu, không chỉ định tên
StockGateway stock = mock(StockGateway.class);

// 2. Tạo mock và đặt tên để hỗ trợ thông báo lỗi
StockGateway reservedStock = mock(
    StockGateway.class,
    "stockGatewayForReservation"
);

// 3. Đặt tên qua MockSettings; phù hợp khi cần kết hợp tùy chọn
StockGateway priorityStock = mock(
    StockGateway.class,
    withSettings().name("priorityStockGateway")
);
~~~

| Cú pháp | Khi nên dùng | Đặc điểm |
| --- | --- | --- |
| `mock(StockGateway.class)` | Chỉ có một cộng tác viên dễ phân biệt và không cần tùy chọn khác. | Gọn; Mockito tự đặt tên mô tả mặc định cho mock. |
| `mock(StockGateway.class, "stockGateway")` | Muốn nhãn dễ đọc trong thông báo xác minh thất bại. | Trực tiếp, không cần `MockSettings`. |
| `mock(StockGateway.class, withSettings().name("stockGateway"))` | Muốn đặt tên kết hợp các thiết lập mock khác. | Có thể mở rộng bằng API cấu hình `MockSettings` khi thật sự cần. |
| `@Mock(name = "stockGateway")` | Test dùng MockitoExtension và field được quản lý theo vòng đời JUnit Jupiter. | Mockito tạo mock từ annotation; không cần gọi `mock(...)` trong từng test. |

**Tên mock là nhãn chẩn đoán**, không phải tên bean Spring, mã định danh repository, tên method hay chuỗi so khớp đối số. Đặt tên không làm `reserve(...)` tự trả kết quả khác, không chuyển mock thành spy và không thay thế bước stub.

Với `mock(Class)`, Mockito có thể đưa một tên mặc định suy ra từ kiểu vào thông báo lỗi. Nếu tạo **hai mock cùng interface**, tên mặc định có thể giống hoặc không diễn đạt được vai trò cụ thể; khi đó tên tường minh có ích hơn nhiều.

## 3. Ví dụ hoàn chỉnh: service thật, hai mock có tên

Ví dụ dùng Java 17+ (để có `record`), JUnit Jupiter và Mockito. Có thể đặt các kiểu minh họa sau cùng package test; trong dự án thực, mỗi `public` top-level type cần file Java tương ứng.

~~~java
// Các kiểu minh họa thuộc cùng package
interface StockGateway {
    boolean reserve(String sku, int quantity);
}

interface ShipmentStore {
    void save(Shipment shipment);
}

record Shipment(String id, String sku, int quantity) {}

enum ShipmentResult {
    CREATED,
    OUT_OF_STOCK
}

final class ShipmentService {
    private final StockGateway stock;
    private final ShipmentStore store;

    ShipmentService(StockGateway stock, ShipmentStore store) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.store = java.util.Objects.requireNonNull(store);
    }

    ShipmentResult create(String id, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (!stock.reserve(sku, quantity)) {
            return ShipmentResult.OUT_OF_STOCK;
        }

        store.save(new Shipment(id, sku, quantity));
        return ShipmentResult.CREATED;
    }
}
~~~

Test tạo mock bằng `mock(Class, String)` ngay tại phương thức test; cách này **không cần `MockitoExtension`** vì mock được tạo trực tiếp.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShipmentServiceTest {
    @Test
    void conHangThiTaoLenhGiao() {
        StockGateway stock = mock(
            StockGateway.class, "stockGateway"
        );
        ShipmentStore store = mock(
            ShipmentStore.class, "shipmentStore"
        );
        ShipmentService service = new ShipmentService(stock, store);

        when(stock.reserve("SKU-17", 2)).thenReturn(true);

        ShipmentResult result = service.create(
            "SHIP-9", "SKU-17", 2
        );

        assertEquals(ShipmentResult.CREATED, result);
        verify(store).save(new Shipment("SHIP-9", "SKU-17", 2));
    }

    @Test
    void hetHangThiKhongLuuLenhGiao() {
        StockGateway stock = mock(
            StockGateway.class, "stockGateway"
        );
        ShipmentStore store = mock(
            ShipmentStore.class, "shipmentStore"
        );
        ShipmentService service = new ShipmentService(stock, store);

        when(stock.reserve("SKU-18", 3)).thenReturn(false);

        ShipmentResult result = service.create(
            "SHIP-10", "SKU-18", 3
        );

        assertEquals(ShipmentResult.OUT_OF_STOCK, result);
        verify(store, never()).save(any(Shipment.class));
    }
}
~~~

Ở test đầu:

1. `mock(StockGateway.class, "stockGateway")` và `mock(ShipmentStore.class, "shipmentStore")` tạo hai double, dùng tên thể hiện vai trò.
2. `when(stock.reserve("SKU-17", 2)).thenReturn(true)` cấp câu trả lời để đi vào nhánh tạo lệnh.
3. `assertEquals(...)` kiểm tra kết quả công khai.
4. `verify(store).save(...)` xác minh tác động quan trọng: khi đặt chỗ tồn kho thành công, service phải gửi đúng lệnh cho bộ lưu trữ. `record` có `equals` theo giá trị nên so sánh một `Shipment` mới là hợp lý.

Ở test thứ hai, `verify(store, never()).save(any(Shipment.class))` bảo vệ yêu cầu “hết hàng thì không lưu lệnh giao”. `never()` tương đương xác minh số lần bằng 0; test không bắt buộc kiểm tra mọi getter hoặc thứ tự tất cả lời gọi.

**Lưu ý về stubbing:** khi chưa stub, `boolean reserve(...)` thông thường trả `false`. Dù vậy, việc viết `thenReturn(false)` ở kịch bản hết hàng giúp người đọc hiểu điều kiện đầu vào mà test chủ động tạo ra.

## 4. Tên mock giúp chẩn đoán lỗi như thế nào?

Giả sử một service có hai kênh thông báo cùng implement interface `Notifier`: một kênh cho khách hàng và một kênh cho audit.

~~~java
interface Notifier {
    void send(String message);
}
~~~

Ta đặt tên theo **vai trò**, không chỉ theo kiểu Java:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

Notifier customerNotifier = mock(
    Notifier.class, "customerNotifier"
);
Notifier auditNotifier = mock(
    Notifier.class, "auditNotifier"
);

customerNotifier.send("Đơn hàng đã được tạo");

// Ví dụ CỐ Ý THẤT BẠI để minh họa chẩn đoán:
verify(auditNotifier).send("Đơn hàng đã được tạo");
~~~

Lời gọi thực tế nằm trên `customerNotifier`, trong khi test đòi hỏi lời gọi trên `auditNotifier`. Mockito sẽ báo thất bại xác minh vì `auditNotifier` chưa nhận lời gọi cần thiết. Tùy phiên bản và dạng lỗi, thông báo sẽ dùng tên mock hoặc hiển thị nó trong phần thông tin liên quan, giúp phân biệt rõ hai đối tượng cùng kiểu.

Ví dụ trên **không phải test cần giữ nguyên khi chạy suite**: dòng `verify(auditNotifier)...` được cố ý viết sai để minh họa thông báo lỗi. Một test đúng phải xác minh đúng kênh mà yêu cầu nghiệp vụ mong đợi.

So sánh cách đặt tên:

| Ít thông tin | Dễ chẩn đoán hơn | Vì sao? |
| --- | --- | --- |
| `mock(Notifier.class)` hai lần | `"customerNotifier"`, `"auditNotifier"` | Phân biệt hai vai trò cùng interface. |
| `"mock1"`, `"mock2"` | `"primaryInventoryGateway"`, `"backupInventoryGateway"` | Giúp lần ra nhánh primary/fallback khi xác minh sai. |
| `"x"` hoặc tên quá dài | `"shipmentStore"` | Ngắn, sát tên cổng và ý định test. |
| Tên chứa test data thay đổi liên tục | Tên vai trò ổn định | Tránh làm tên mock nhiễu theo từng bộ dữ liệu. |

Tên mock có thể hữu ích cả với log nội bộ, nhưng **không có hợp đồng rằng mọi loại exception của Mockito sẽ hiển thị tên theo cùng một khuôn dạng**. Không nên viết assertion kiểm tra toàn bộ chuỗi thông báo lỗi hoặc coi tên mock là đầu ra nghiệp vụ.

### Tên mock không phải matcher

~~~java
StockGateway stock = mock(
    StockGateway.class, "stockGateway"
);

when(stock.reserve("SKU-17", 2)).thenReturn(true);
~~~

Nhãn `"stockGateway"` chỉ mô tả mock. Lời gọi `reserve("SKU-17", 2)` vẫn được so khớp theo tham số của phương thức. Các matcher như `eq(...)`, `anyString()`, `anyInt()` chỉ tham gia việc stub hoặc verify **đối số phương thức**, không lựa chọn mock bằng tên.

## 5. Đặt tên qua `withSettings()`

Nếu một test cần xây dựng mock với các thiết lập nâng cao, dùng `MockSettings`:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

StockGateway stock = mock(
    StockGateway.class,
    withSettings().name("stockGateway")
);
~~~

Với việc chỉ đặt tên, overload `mock(Class, String)` đơn giản hơn. `withSettings()` phù hợp khi có thêm cấu hình có chủ đích; chẳng hạn `defaultAnswer(...)` điều chỉnh cách trả lời cho **những lời gọi chưa được stub**. Thay đổi default answer ảnh hưởng đến ngữ nghĩa của test nên cần cân nhắc riêng, không nên làm chỉ để đặt tên.

Có thể kiểm tra thông tin tạo mock khi chẩn đoán:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.mockingDetails;

StockGateway stock = mock(
    StockGateway.class, "stockGateway"
);

String mockName = mockingDetails(stock)
    .getMockCreationSettings()
    .getMockName()
    .toString();

// mockName chứa tên cấu hình: "stockGateway"
~~~

Đây là công cụ để hiểu cấu hình; **thông thường không cần assert tên mock trong unit test nghiệp vụ**. Điều cần kiểm tra vẫn là kết quả từ SUT và tác động của nó lên cộng tác viên.

## 6. So sánh `mock(...)` với `@Mock(name = ...)`

Mockito hỗ trợ đặt tên trực tiếp trên field test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShipmentServiceAnnotatedTest {
    @Mock(name = "stockGateway")
    StockGateway stock;

    @Mock(name = "shipmentStore")
    ShipmentStore store;

    @Test
    void taoLenhKhiConHang() {
        when(stock.reserve("SKU-17", 2)).thenReturn(true);

        ShipmentResult result = new ShipmentService(stock, store)
            .create("SHIP-9", "SKU-17", 2);

        assertEquals(ShipmentResult.CREATED, result);
        verify(store).save(new Shipment("SHIP-9", "SKU-17", 2));
    }
}
~~~

`MockitoExtension` (artifact `mockito-junit-jupiter`) khởi tạo field `@Mock` theo vòng đời JUnit Jupiter. Nếu dùng `@Mock` mà không bật extension hoặc cơ chế khởi tạo annotation tương ứng, field có thể vẫn là `null`.

Thông thường, nếu không đặt `name` trong `@Mock`, Mockito có thể dùng tên field làm tên mock. Vì thế:

~~~java
@Mock
StockGateway stockGateway;
~~~

thường đã cho thông báo dễ hiểu. Có thể đặt `@Mock(name = "primaryStockGateway")` khi tên field chưa thể hiện rõ vai trò hoặc cần nhãn cụ thể.

**Chú ý khi dùng `@InjectMocks`:** Mockito có thể dựa vào tên mock để phân giải việc inject theo field/property khi có nhiều ứng viên cùng kiểu; vì vậy tên đôi khi còn ảnh hưởng bước ghép phụ thuộc tự động của cơ chế annotation. Dù vậy, với test cần kiểm soát chính xác SUT nhận cộng tác viên nào, gọi constructor trực tiếp như ví dụ ở trên thường rõ ràng hơn. Không dùng tên mock thay cho việc thiết kế interface và constructor phù hợp.

## 7. Thiết lập dependencies tối thiểu

Với **JUnit Jupiter + Mockito**, ví dụ Gradle Kotlin DSL sau sử dụng phiên bản minh họa; hãy đồng bộ phiên bản với BOM hoặc version catalog của dự án:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter:5.18.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

- Nếu **chỉ** tạo mock bằng `Mockito.mock(...)` trong unit test, cần Mockito core; artifact `mockito-junit-jupiter` thêm tích hợp extension (và kéo theo core qua dependency).
- `@Mock` + `MockitoExtension` dùng `mockito-junit-jupiter`. `@Test` và assertions ở đây thuộc JUnit Jupiter.
- Chạy bằng `./gradlew test` trên Linux/macOS hoặc `gradlew.bat test` trên Windows. Đối với Maven, cần các test-scoped dependencies tương đương và runner hỗ trợ JUnit Platform.
- Phiên bản trên mang tính **ví dụ**, không khẳng định là phiên bản mới nhất. Tùy JDK, một số môi trường Mockito inline mock maker còn cần cấu hình Java agent khi chạy test; vấn đề đó tách biệt khỏi việc đặt tên mock.

Mockito xử lý nhiều trường hợp class và interface, nhưng mock class `final`, static method hoặc constructor còn phụ thuộc mock maker, phiên bản và giới hạn JVM. Trong bài học về **khởi tạo mock**, ưu tiên tạo mock cho interface để thấy rõ ranh giới phụ thuộc.

## 8. Những lỗi thường gặp khi tạo và đặt tên mock

| Triệu chứng | Nguyên nhân có thể gặp | Cách kiểm tra |
| --- | --- | --- |
| `verify(...)` báo không thấy lời gọi | SUT gọi cộng tác viên khác, nhánh chưa chạy, hoặc tham số không khớp | Đọc tên mock trong chẩn đoán, kiểm tra điều kiện test và đối số verify. |
| Mock `stock` luôn trả `false` | Không stub hoặc stubbing không khớp tham số | Kiểm tra `when(stock.reserve(...)).thenReturn(true)` và đầu vào thực tế. |
| `@Mock` là `null` | Chưa khởi tạo annotation | Bật `MockitoExtension` hoặc tạo trực tiếp qua `mock(...)`. |
| `NotAMockException` | Đưa đối tượng thật/không phải mock vào `verify` hay API cần mock | Xem biến đang trỏ tới đối tượng nào, có bị gán lại hay không. |
| `InvalidUseOfMatchersException` | Trộn literal và matcher trong cùng lời gọi | Sử dụng matcher cho tất cả đối số của lời gọi đó, ví dụ `eq("SKU-17"), anyInt()`. |
| `UnnecessaryStubbingException` | Cấu hình stub nhưng luồng test không gọi đến | Xóa stub thừa và cấu hình ở test thực sự sử dụng. |
| Hai mock cùng kiểu khó phân biệt | Tên tự động không phản ánh vai trò | Dùng tên `"primaryGateway"` và `"backupGateway"`. |
| Test dễ vỡ khi refactor | Verify quá nhiều số lần, thứ tự hay lời gọi nội bộ | Chỉ verify các tương tác cần thiết theo hợp đồng nghiệp vụ. |

### Ba ngộ nhận nên tránh

**1. “Có tên là mock sẽ hoạt động đúng như cổng thật.”** Tên là nhãn; mock không tự gọi HTTP, ghi database hoặc trả dữ liệu hợp lệ. Muốn thử adapter thật, hãy viết integration/contract test ở ranh giới tương ứng.

**2. “Càng nhiều `verify` càng đáng tin.”** Nếu hành vi công khai của service đúng nhưng refactor thay đổi lời gọi nội bộ vô hại, test có thể gãy vì xác minh quá mức. Hãy kiểm tra kết quả và những tương tác thật sự là yêu cầu.

**3. “Tên mock càng chi tiết càng tốt.”** Tên có quá nhiều dữ liệu đầu vào, tên method test hoặc trạng thái biến đổi thường khiến chẩn đoán khó đọc. Ưu tiên **vai trò của cộng tác viên trong kịch bản** và để dữ liệu đầu vào nằm trong `when`/`verify`.

## 9. Bài tập ứng dụng

Một `PaymentService` có hai phụ thuộc cùng kiểu `PaymentGateway`: cổng chính và cổng dự phòng. Yêu cầu nghiệp vụ: nếu cổng chính từ chối do không khả dụng, service thử cổng dự phòng, và khi cổng dự phòng thành công thì lưu giao dịch.

**Yêu cầu thực hành:**

1. Viết hai lời gọi `Mockito.mock(PaymentGateway.class, "...")` với tên thể hiện rõ **primary** và **fallback**.
2. Dùng `when(...).thenReturn(...)` để tạo kịch bản cổng chính không khả dụng, cổng dự phòng thành công.
3. Assert kết quả công khai của service; chỉ dùng `verify` cho việc chuyển sang fallback và ghi giao dịch nếu đó là điều cần chứng minh.
4. Thử cố tình verify sai cổng, quan sát thông báo rồi sửa lại cho đúng.
5. Viết lại cùng bài bằng `@Mock(name = ...)` và `MockitoExtension`; giải thích sự khác nhau trong cách khởi tạo.

**Gợi ý tạo mock:**

~~~java
PaymentGateway primary = Mockito.mock(
    PaymentGateway.class, "primaryPaymentGateway"
);
PaymentGateway fallback = Mockito.mock(
    PaymentGateway.class, "fallbackPaymentGateway"
);
~~~

Đáp án của từng tình huống cần dựa trên **API và chính sách chuyển đổi cổng của `PaymentService` thực tế**; không nên tự đưa ra matcher hoặc `verify` cho phương thức chưa có trong hợp đồng. Với hai mock cùng interface, tên theo vai trò giúp đối chiếu lỗi chính xác hơn; sự đúng đắn vẫn được quyết định bởi assertion và verify về hành vi nghiệp vụ.

## 10. Checklist chọn tên mock có ích

- **Ranh giới:** Đang tạo mock cho cộng tác viên trực tiếp nào của SUT?
- **Kiểu:** Interface/class có đúng hợp đồng mà service nhận qua constructor?
- **Tên:** Nếu có nhiều mock cùng kiểu, tên có phân biệt rõ vai trò (`primary`, `fallback`, `audit`) không?
- **Stubbing:** Có chỉ cấu hình những phản hồi cần cho nhánh test hiện tại?
- **Assertion:** Có kiểm tra kết quả trả về hoặc trạng thái công khai?
- **Verification:** Chỉ xác minh lời gọi/tác động mà yêu cầu nghiệp vụ thực sự cam kết?
- **Cách khởi tạo:** Nếu dùng `@Mock`, extension/runner có được bật đúng chưa?
- **Ổn định:** Test có thể tiếp tục pass sau khi thay đổi chi tiết nội bộ mà giữ nguyên hành vi?

**Ghi nhớ:** `Mockito.mock(Class)` tạo test double theo kiểu; `mock(Class, "name")` và `withSettings().name(...)` thêm nhãn hữu ích trong chẩn đoán; `@Mock(name = ...)` cho phép khai báo tương đương trên field test. **Tên tốt giúp tìm lỗi nhanh hơn, nhưng chất lượng unit test đến từ ranh giới cô lập hợp lý, stubbing rõ ràng và verification vừa đủ.**

