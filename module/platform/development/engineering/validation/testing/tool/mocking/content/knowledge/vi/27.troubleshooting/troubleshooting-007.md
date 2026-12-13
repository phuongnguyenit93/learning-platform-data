# `UnnecessaryStubbingException` và cấu hình dùng chung không cần thiết

Khi viết unit test Java với **Mockito**, chúng ta thường chuẩn bị phản hồi của mock bằng `when(...).thenReturn(...)` trước khi chạy logic thật của service. Trong một test, nếu SUT không bao giờ sử dụng phản hồi đó, Mockito có thể ném `UnnecessaryStubbingException`. Lỗi đặc biệt hay gặp khi nhóm phát triển đặt **mọi stubbing vào `@BeforeEach` hoặc helper dùng chung**, dù mỗi test chỉ chạy một nhánh nghiệp vụ.

Đây là một tín hiệu về **chất lượng và độ rõ ràng của test**, không nhất thiết là lỗi trong production. Nó có thể chỉ ra cấu hình thừa, nhầm mock được inject, sai đối số hoặc một nhánh xử lý không còn được chạy. Cách sửa tốt thường là **đặt stub sát bài test thật sự cần**, thay vì vô hiệu hóa toàn bộ chế độ kiểm tra nghiêm ngặt.

Bài thuộc chương **Chẩn đoán lỗi** trong module thực hành test double và Mockito để cô lập phụ thuộc Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`. Ta sẽ phân biệt unused stubbing với lỗi sai đối số, hiểu vòng đời `MockitoExtension` của JUnit Jupiter, sửa fixture dùng chung và chỉ sử dụng `lenient` khi có lý do cụ thể. Ví dụ dùng **Java 17, JUnit 5 và Mockito**, giữ SUT thật, xác minh tương tác nghiệp vụ vừa đủ để test không dễ vỡ khi refactor.

## 1. Thế nào là một stubbing “không được sử dụng”?

Một *stubbing* là cấu hình hành vi trước khi SUT gọi mock:

~~~java
import static org.mockito.Mockito.when;

// Chỉ khai báo hành vi, chưa phải một lần gọi nghiệp vụ của SUT.
when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
~~~

Nó có ý nghĩa khi code thực tế chạy qua mock với lời gọi **khớp**:

~~~java
long price = prices.unitPriceCents("SKU-7"); // 1_250L
~~~

Nếu SUT dừng sớm, gọi một mock khác, hoặc gọi `unitPriceCents("SKU-8")` thay vì `"SKU-7"`, stub trên không phục vụ lời gọi cần thiết.

Một thông báo điển hình ở cuối bài test:

~~~text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
...
Following stubbings are unnecessary:
  1. -> at ...CheckoutServiceTest.setUp(...:line)
Please remove unnecessary stubbings or use 'lenient' strictness.
~~~

Thông báo trên là **mẫu diễn giải**, không cam kết chính xác từng dòng hoặc vị trí stack trace ở mọi phiên bản Mockito. Điểm đáng đọc nhất là vị trí **khai báo stub bị nghi thừa**, thường nằm trong `setUp()` hoặc helper tạo fixture.

**Không nhầm:** Lời gọi `when(mock.method())` trong pha stubbing không được tính như SUT đã **sử dụng** stub ấy. Và việc viết thêm `verify(mock).method(...)` không tạo ra lời gọi còn thiếu cho code nghiệp vụ.

## 2. Vì sao Mockito muốn phát hiện stub thừa?

Có ba lý do thực tiễn:

1. **Giảm nhiễu:** Một test về input sai không cần biết giá của SKU, trạng thái thanh toán hay phản hồi database. Stub các thông tin ấy khiến người đọc tưởng chúng liên quan đến kết quả.
2. **Bắt lỗi lắp ghép:** Nếu test stub `PricePort` A nhưng SUT lại dùng một `PricePort` B, test có thể trả giá mặc định, pass sai hoặc lỗi khó hiểu. Stub bị bỏ qua là một dấu hiệu để điều tra.
3. **Giữ test dễ refactor:** Khi một service bỏ bước tra cứu cũ, cấu hình stub sót lại có thể cho thấy test đang phụ thuộc vào hành vi không còn dùng.

Nhưng **không phải mọi stub chưa được dùng đều là bug production**. Một bài test cố ý kiểm tra validation trước khi gọi dependency hoàn toàn có thể làm đúng, trong khi fixture chung lại cung cấp một stub không liên quan. Trong trường hợp đó **test setup sai phạm vi**, không phải `validate()` bị lỗi.

### Đừng chỉ xử lý cho test “xanh”

Một phản ứng thường gặp:

~~~java
lenient().when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);
~~~

Câu lệnh này có thể ngăn kiểm tra strict-stubbing đối với stub được đánh dấu lenient. Tuy nhiên, nếu stub thực sự thừa vì test không cần giá, **xóa stub** là câu trả lời tốt hơn. Nếu stub không được dùng vì SUT gọi nhầm dependency, leniency có thể **che mất dấu hiệu lỗi**.

## 3. Strict stubbing khác với verification

Mockito có khái niệm **strictness** để báo các vấn đề trong cách lập trình mock. Khi dùng `MockitoExtension` cùng thiết lập `Strictness.STRICT_STUBS`, Mockito có thể phát hiện stub thừa hoặc trường hợp lời gọi không phù hợp với stubbing đã khai báo.

| Cơ chế | Kiểm tra điều gì? | Xảy ra khi nào? |
| --- | --- | --- |
| `when(...).thenReturn(...)` | Khai báo phản hồi mock. | Arrange / trước khi gọi SUT. |
| `UnnecessaryStubbingException` | Một hoặc nhiều stub không được sử dụng theo chính sách strictness. | Thường ở bước kết thúc test/session Mockito. |
| `PotentialStubbingProblem` | Lời gọi đến method mock có đối số khác với stubbing trong trường hợp Mockito nhận diện được sự không nhất quán. | Có thể tại thời điểm SUT gọi mock. |
| `verify(mock).method(...)` | Một invocation thực tế khớp có xảy ra không? | Sau Act / sau khi workflow hoàn tất. |
| `verifyNoInteractions(mock)` | Có tương tác thực tế nào được ghi nhận trên mock không? | Sau Act; phù hợp để bảo vệ nhánh không được gọi. |
| `lenient()` trên một stub | Bỏ qua một số kiểm tra strict stubbing cho stub ấy. | Khi khai báo stub. |

Chế độ strict stubbing **không đồng nghĩa** “mọi method phải được verify”. Và `UnnecessaryStubbingException` **không tương đương** `Wanted but not invoked`: một lỗi nói về **stub được chuẩn bị mà không được dùng**, lỗi kia nói về **verification kỳ vọng invocation nhưng chưa quan sát thấy**.

Với JUnit Jupiter, `MockitoExtension` quản lý phiên Mockito cho từng lượt test theo cách tích hợp của nó và mặc định hướng đến strict stubbing. Hành vi chi tiết phụ thuộc phiên bản/config; để chủ động kiểm chứng, có thể khai báo tường minh:

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class ExplicitStrictnessTest {
    // Các @Test sẽ được kiểm tra theo strictness đã chọn.
}
~~~

Không cần thêm `@MockitoSettings` vào mọi lớp nếu default của stack đã đáp ứng; ví dụ chỉ để thấy strictness là **cấu hình có thể xác định**, không phải một lỗi ngẫu nhiên của IDE.

## 4. Quy trình phát sinh lỗi trong JUnit Jupiter

~~~mermaid
flowchart TD
    J["JUnit Jupiter chạy một test"] --> B["@BeforeEach tạo fixture"]
    B --> S["Khai báo stubbing"]
    S --> A["SUT xử lý tình huống"]
    A --> C{"Có lời gọi khớp stub?"}
    C -->|Có| U["Stub được sử dụng"]
    C -->|Không| N["Stub vẫn chưa được sử dụng"]
    U --> E["Kết thúc lượt test<br/>MockitoExtension kiểm tra"]
    N --> E
    E --> F{"Strictness yêu cầu<br/>không có stub thừa?"}
    F -->|Có stub thừa| X["UnnecessaryStubbingException"]
    F -->|Không| P["Test hoàn tất"]
~~~

Điều gây bất ngờ là các assertion trong thân test có thể **đều pass**, nhưng kết quả cuối vẫn fail vì extension thực hiện kiểm tra ở bước kết thúc test. Đây là lý do lỗi xuất hiện **sau dòng assert**, và stack trace trỏ tới `@BeforeEach` chứ không phải nơi SUT tính sai.

**Cách đọc đúng:** tìm stub cụ thể được liệt kê trong thông báo, rồi đối chiếu với **đường xử lý của test vừa chạy**. Đừng xóa toàn bộ setup hoặc chuyển cả class sang `LENIENT` trước khi xác định lý do.

## 5. Domain Java 17: checkout với nhánh dừng sớm

Ta dùng một service thật có hai cổng đọc dữ liệu và một cổng lưu đơn:

~~~java
import java.util.Objects;

record CheckoutCommand(String orderId, String sku, int quantity) {}

record StoredOrder(
    String orderId, String sku, int quantity, long totalCents
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, long totalCents) {}

interface InventoryPort {
    boolean available(String sku, int quantity);
}

interface PricePort {
    long unitPriceCents(String sku);
}

interface OrderStore {
    void save(StoredOrder order);
}

final class CheckoutService {
    private final InventoryPort inventory;
    private final PricePort prices;
    private final OrderStore orders;

    CheckoutService(
            InventoryPort inventory,
            PricePort prices,
            OrderStore orders) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.orders = Objects.requireNonNull(orders);
    }

    CheckoutResult checkout(CheckoutCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Đơn hàng không hợp lệ"
            );
        }

        if (!inventory.available(
                command.sku(), command.quantity())) {
            return new CheckoutResult(
                CheckoutStatus.OUT_OF_STOCK, 0L
            );
        }

        long unitPrice =
            prices.unitPriceCents(command.sku());
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Đơn giá không hợp lệ"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, command.quantity()
        );

        orders.save(new StoredOrder(
            command.orderId(),
            command.sku(),
            command.quantity(),
            total
        ));

        return new CheckoutResult(
            CheckoutStatus.CONFIRMED, total
        );
    }
}
~~~

Đây là code SUT thật trong bài. `InventoryPort` và `PricePort` có thể được stub để mô phỏng kết quả từ hệ thống ngoài; `OrderStore` là cổng tạo tác động nghiệp vụ cần xác minh.

Những nhánh quan trọng:

| Nhánh | Inventory | Price | Save | Kết quả |
| --- | --- | --- | --- | --- |
| Input không hợp lệ | Không được gọi | Không được gọi | Không được gọi | Ném `IllegalArgumentException`. |
| Không đủ hàng | Có gọi và trả `false` | Không được gọi | Không được gọi | `OUT_OF_STOCK`. |
| Hàng đủ, giá âm | Có gọi và trả `true` | Có gọi, trả số âm | Không được gọi | Ném `IllegalStateException`. |
| Thành công | Có gọi và trả `true` | Có gọi, trả giá hợp lệ | Có gọi đúng dữ liệu | `CONFIRMED` và tổng tiền. |

Một fixture **khai báo cả hai stub cho mọi test** sẽ tạo stub thừa ở các nhánh không đi hết quy trình. Đó chính là vấn đề của bài học.

## 6. Anti-pattern: stub tất cả mọi thứ trong `@BeforeEach`

Ví dụ cố ý có cấu hình thừa:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BadSharedStubbingTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock OrderStore orders;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, orders
        );

        // SAI PHẠM VI: không phải test nào cũng cần 2 stub này.
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);

        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_250L);
    }

    @Test
    void inputSaiThiDungTruocMoiPhuThuoc() {
        CheckoutCommand invalid =
            new CheckoutCommand("ORD-7", "SKU-7", 0);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(inventory, prices, orders);
    }
}
~~~

Giải thích đường chạy:

1. JUnit và MockitoExtension chuẩn bị các field `@Mock`.
2. `setUp()` tạo SUT, rồi khai báo hai stub.
3. `service.checkout(invalid)` phát hiện `quantity == 0` và ném `IllegalArgumentException`.
4. Không lời gọi nào đến `inventory` hoặc `prices` thực sự xảy ra.
5. `assertThrows` và `verifyNoInteractions` trong thân test đều đúng **về nghiệp vụ**.
6. Khi MockitoExtension kết thúc test với strict stubbing, hai stub từ `setUp()` có thể bị đánh dấu **không sử dụng** và báo `UnnecessaryStubbingException`.

**Không sửa bằng cách cho SUT gọi inventory/price trước validation.** Điều đó làm hỏng ranh giới nghiệp vụ chỉ để tiêu thụ stub. Cần sửa **test fixture**, không sửa quy tắc validation của SUT.

### Vì sao setup chung dễ mắc lỗi này?

Bất kỳ nhánh *early return*, exception, validation hoặc feature flag nào cũng có thể khiến một số dependency không được gọi. Tất cả test dùng cùng `@BeforeEach` không có nghĩa tất cả test đều đi qua cùng đường xử lý.

Đặt càng nhiều `when(...)` trong setup, người đọc càng khó biết dữ liệu nào **thật sự ảnh hưởng** tới assertion của từng test.

## 7. Cách sửa ưu tiên: `@BeforeEach` dựng SUT, từng test tự stub

Giữ **phần cấu trúc chung** (tạo service, gắn mock) trong `@BeforeEach`, chuyển **dữ liệu tình huống** vào đúng bài test cần nó.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock OrderStore orders;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Chỉ dựng SUT. Không khai báo stub chung.
        service = new CheckoutService(
            inventory, prices, orders
        );
    }

    @Test
    void inputSaiThiKhongGoiPhuThuoc() {
        CheckoutCommand invalid =
            new CheckoutCommand("ORD-7", "SKU-7", 0);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(inventory, prices, orders);
    }

    @Test
    void hetHangThiKhongHoiGiaVaKhongLuu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(false);

        CheckoutResult actual = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            new CheckoutResult(
                CheckoutStatus.OUT_OF_STOCK, 0L
            ),
            actual
        );

        verifyNoInteractions(prices, orders);
    }

    @Test
    void giaAmThiKhongLuu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(
                new CheckoutCommand("ORD-7", "SKU-7", 2)
            )
        );

        verifyNoInteractions(orders);
    }

    @Test
    void thanhCongThiLuuDonDungDuLieu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_250L);

        CheckoutResult actual = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            new CheckoutResult(
                CheckoutStatus.CONFIRMED, 2_500L
            ),
            actual
        );

        verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-7", 2, 2_500L
        ));
    }
}
~~~

Tất cả phương thức ở trên chạy cùng **SUT thật** và phụ thuộc mock do `MockitoExtension` tạo. Stubbing thể hiện đúng nhu cầu từng nhánh:

- Input sai: **không stub gì**.
- Hết hàng: **chỉ stub inventory**.
- Giá âm: **stub inventory và prices**.
- Thành công: **stub inventory và prices**, kiểm chứng dữ liệu được lưu.

Vì `StoredOrder` là Java `record`, `equals` so sánh theo giá trị; `verify(orders).save(expected)` đủ rõ, không cần `ArgumentCaptor` trừ khi test thực sự phải kiểm tra một payload khó so sánh.

**Nguyên tắc:** Thiết lập chung nên tạo **đối tượng test và wiring**; thiết lập đặc thù của từng nhánh nên ở **Arrange của chính test đó**.

## 8. Helper tái sử dụng vẫn được, nhưng gọi từ test cần dùng

Không cần lặp mã stubbing dài trong mọi test nếu nhiều kịch bản dùng đúng cùng một điều kiện. Có thể tạo helper **không tự chạy trong `@BeforeEach`**:

~~~java
private void givenAvailableWithUnitPrice(
        String sku, int quantity, long price) {
    when(inventory.available(sku, quantity))
        .thenReturn(true);
    when(prices.unitPriceCents(sku))
        .thenReturn(price);
}
~~~

Chỉ gọi helper ở bài test mà chắc chắn SUT dùng **cả hai stub**:

~~~java
@Test
void thanhCongVoiHelperChung() {
    givenAvailableWithUnitPrice("SKU-7", 2, 1_250L);

    CheckoutResult actual = service.checkout(
        new CheckoutCommand("ORD-7", "SKU-7", 2)
    );

    assertEquals(
        new CheckoutResult(
            CheckoutStatus.CONFIRMED, 2_500L
        ),
        actual
    );
}
~~~

Ngược lại, **không gọi helper trên trong test hết hàng**: test đó phải stub `inventory.available(...)` trả `false` và không cần giá. Một helper như `givenReadyForEverything()` trả mọi loại dữ liệu thường quá rộng, khiến các stubbing ẩn khó lần theo.

Khi helper ngày càng dài, cân nhắc chia:

~~~java
private void givenStockAvailable(String sku, int qty) {
    when(inventory.available(sku, qty)).thenReturn(true);
}

private void givenUnitPrice(String sku, long price) {
    when(prices.unitPriceCents(sku)).thenReturn(price);
}
~~~

Tên helper mô tả **điều kiện đầu vào** thay vì bộc lộ chi tiết “Mockito stubbing”; nhưng quan trọng hơn là test phải **gọi chính xác helper nó cần**.

## 9. Cẩn thận với `@Nested`, `@ParameterizedTest` và lifecycle

JUnit Jupiter có nhiều cấu trúc tái sử dụng setup. Chúng không tự làm mọi stub trở nên cần thiết.

### `@Nested`

Nếu một `@BeforeEach` ở lớp cha thiết lập cả inventory và price, các test nested kiểm tra input sai hoặc hết hàng vẫn có thể nhận **stub thừa từ lớp cha**.

Một cách tổ chức dễ đọc:

~~~java
@Nested
class KhiTonKhoKhongDu {
    @Test
    void khongTraGia() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(false);

        CheckoutResult result = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            CheckoutStatus.OUT_OF_STOCK,
            result.status()
        );
    }
}
~~~

Đoạn này được đặt bên trong `CheckoutServiceTest`; cần import `org.junit.jupiter.api.Nested`. Lớp ngoài vẫn tạo SUT trong `@BeforeEach` **không stub gì**.

### `@ParameterizedTest`

Một parameterized test có nhiều **lượt gọi độc lập**. Nếu đưa hai stub vào setup nhưng một số case có input sai, các lượt invalid sẽ không dùng chúng.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

// Đặt trong CheckoutServiceTest, dùng field service/inventory/prices/orders.
@ParameterizedTest
@ValueSource(ints = {0, -1, -50})
void soLuongKhongHopLeThiKhongHoiCongNgoai(int quantity) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", quantity)
        )
    );

    verifyNoInteractions(inventory, prices, orders);
}
~~~

Không stub để phục vụ **những lời gọi bị cấm**. Với nhiều kịch bản có điều kiện khác nhau trong cùng test template, hãy tách case hoặc cấu hình Arrange dựa vào **contract rõ ràng** cho từng case thay vì một fixture toàn năng.

### `@TestInstance(PER_CLASS)`

`PER_CLASS` dùng lại instance test class, **không phải một lệnh yêu cầu Mockito tự xóa mọi field tùy ý**. Nếu test giữ một fake có `Map`, SUT có counter hay một mock được tạo thủ công ngoài lifecycle extension, state có thể rò giữa các bài test. Cách đơn giản nhất cho unit test là **`PER_METHOD` mặc định** và dựng SUT mới trong `@BeforeEach`.

Cách báo `UnnecessaryStubbingException` của **JUnit 4 runner/rule** và **JUnit Jupiter MockitoExtension** có thể khác do phạm vi session và phiên bản. Không kết luận một setup chung là an toàn chỉ vì nó từng chạy được dưới runner khác.

## 10. Lỗi sai đối số: không phải lúc nào cũng chỉ là stub thừa

Một stub có thể không được dùng vì SUT gọi **cùng method nhưng đối số khác**:

~~~java
// Arrange:
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

// Act (giả sử code thực gọi):
// prices.unitPriceCents("sku-7")
~~~

Nếu test đang dùng `Strictness.STRICT_STUBS`, Mockito có thể báo `PotentialStubbingProblem` do nhận diện **stubbing argument mismatch**, thường ngay lúc SUT gọi mock. Trong tình huống khác, nó có thể trả default answer cho lời gọi không khớp, sau đó báo unused stub khi kết thúc.

Đừng xử lý bằng `lenient()` ngay. Trước tiên hỏi:

1. **Business contract:** SKU có bắt buộc được chuẩn hóa về chữ hoa không?
2. **Test data:** Stub đang dùng đúng SKU mà SUT được phép gửi chưa?
3. **Mockito matcher:** Dùng `eq("SKU-7")` hay matcher quá rộng có che lỗi?
4. **Overload:** Java có đang chọn đúng method, đúng kiểu tham số không?
5. **Mock instance:** Stub đặt trên đúng object đã inject vào SUT chưa?

Ví dụ khi cần matcher có kiểu:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyInt;

when(inventory.available(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Khi trong cùng một lời gọi Mockito đã dùng matcher, bọc literal còn lại bằng `eq(...)`. Nhưng nếu quantity `2` là hợp đồng quan trọng, dùng stub chính xác `available("SKU-7", 2)` giúp test bắt bug hơn `anyInt()`.

**Không sửa lỗi stubbing mismatch bằng matcher `any()` trên mọi đối số**. Việc đó có thể làm test xanh bằng cách chấp nhận cả dữ liệu sai cần được phát hiện.

## 11. Nhầm mock được inject: dấu hiệu mạnh hơn lỗi setup đơn thuần

Một anti-pattern khác là stub một mock nhưng cho service sử dụng mock thứ hai:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PricePort prepared = mock(PricePort.class);
PricePort actuallyUsed = mock(PricePort.class);

when(prepared.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

// SUT lại nhận actuallyUsed; prepared không được gọi.
CheckoutService service = new CheckoutService(
    inventory, actuallyUsed, orders
);
~~~

Trong ví dụ khái niệm này, `inventory` và `orders` được tạo từ test fixture. Test có thể nhận giá mặc định `0L` từ `actuallyUsed`, trong khi stub trên `prepared` không phục vụ gì. Nếu `prepared` được quản lý trong một session strict stubbing, lỗi unused stubbing có thể giúp lộ vấn đề.

**Cách sửa:** truyền **chính mock đã stub** vào constructor:

~~~java
CheckoutService service = new CheckoutService(
    inventory, prepared, orders
);
~~~

Không thêm `lenient()` để giấu việc SUT đang dùng dependency sai. Với Spring `@SpringBootTest`, một field `@Mock` local không tự thay thế bean trong `ApplicationContext`; nếu muốn kiểm tra wiring Spring, dùng bean-override mechanism phù hợp phiên bản Spring, không suy từ tên field giống nhau.

Ngoài ra, một test gọi mock trực tiếp rồi assert giá trị do `when(...)` trả chỉ đang kiểm tra **test double**, không kiểm tra code SUT thật.

## 12. Khi nào `lenient()` có thể chấp nhận?

Có những fixture đặc biệt có lý do để **cho phép** một stub không được dùng trong tất cả test:

- Một test harness tái sử dụng bởi nhiều kịch bản bên thứ ba mà việc tách setup quá tốn chi phí trong giai đoạn migration.
- Một số callback tùy chọn của một framework hoạt động khác nhau giữa các môi trường, nhưng test vẫn có **assertion độc lập** bảo vệ contract.
- Một phần cấu hình giả lập ít rủi ro có thể được gọi hoặc không, còn các tương tác nghiệp vụ quan trọng được kiểm tra riêng bằng mock thường.

Khi thật sự cần ngoại lệ, **giới hạn leniency vào chính stubbing ấy**:

~~~java
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.when;

@BeforeEach
void setUp() {
    service = new CheckoutService(
        inventory, prices, orders
    );

    // Chỉ nên dùng khi một common stub là chủ đích
    // và có lý do không thể tách gọn cho từng test.
    lenient().when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
}
~~~

Đây là ví dụ **ngoại lệ**, không phải thiết kế khuyến nghị. Nếu test chỉ dùng `prices` trong một hoặc hai scenario, hãy **di chuyển stub vào đúng test ấy** và bỏ `lenient()`.

### Ba mức lựa chọn và hệ quả

| Cấu hình | Phạm vi | Đánh đổi |
| --- | --- | --- |
| Stub cục bộ, giữ strict default | Một scenario | **Ưu tiên:** rõ ràng, phát hiện stub thừa. |
| `lenient().when(...)` | Một stubbing cụ thể | Cho phép stub không dùng; giảm kiểm tra strictness cho stub đó. |
| `@MockitoSettings(strictness = Strictness.LENIENT)` | Toàn bộ test class được extension quản lý | Rộng hơn nhiều; có thể che các stubbing sai/thừa khác. |

Cấu hình rộng nhất:

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyCompatibilityTest {
    // Biện pháp migration có chủ đích nếu được nhóm chấp nhận.
}
~~~

**Không biến `LENIENT` toàn cục thành template mặc định** cho dự án. Việc tắt kiểm tra có thể làm mất tín hiệu phát hiện dependency bị dùng sai, matcher sai hoặc setup thừa. Nếu phải áp dụng tạm thời, ghi rõ phạm vi, lý do, người sở hữu và kế hoạch thu hẹp.

## 13. Đừng nhầm `lenient` với `stubOnly` hoặc `reset`

Các khái niệm đều tác động tới test double nhưng giải quyết **vấn đề khác nhau**:

| API / cơ chế | Ý nghĩa | Có giải quyết root cause stub thừa? |
| --- | --- | --- |
| `lenient().when(...)` | Nới kiểm tra strict stubbing cho stub được chọn. | **Không**, chỉ thay cách xử lý cảnh báo. |
| `@MockitoSettings(strictness = LENIENT)` | Nới strictness ở cấp class. | **Không**, phạm vi còn rộng hơn. |
| `withSettings().stubOnly()` | Mock chỉ cấp hành vi, không giữ history phục vụ verification. | **Không nên coi là cách tắt strict-stubbing**; hai khái niệm khác nhau. |
| `Mockito.reset(mock)` | Xóa stubbing và lịch sử tương tác trên mock. | Có thể xóa dấu vết, nhưng thường che thiết kế fixture sai. |
| `clearInvocations(mock)` | Xóa lịch sử invocation, giữ stubbing. | Không làm stub thừa trở nên được dùng. |
| `verify(mock).method(...)` | Đòi invocation thật có xảy ra. | Không khiến stub chưa dùng được tiêu thụ. |
| `verifyNoMoreInteractions(...)` | Kiểm tra tương tác còn chưa verify. | Không thay cho kiểm tra stubbing thừa. |

Ví dụ anti-pattern:

~~~java
// Đừng "sửa" strictness bằng cách reset ngay trước teardown.
// Nếu mock bị reset, test cũng mất thông tin để chẩn đoán.
// Mockito.reset(prices);
~~~

Một `stubOnly` mock không ghi invocation cho verification, nhưng không nên được lựa chọn chỉ để “chữa” `UnnecessaryStubbingException`. Nếu test thực sự cần chứng minh một method **không bị gọi**, vẫn phải dùng mock **có khả năng verify**; dùng stub-only sẽ mất đúng bằng chứng cần kiểm tra.

## 14. Lưu ý khi dùng spy và method `void`

Đôi khi lỗi setup được nhầm với một vấn đề khác: stubbing trên **spy** có thể **gọi code thật ngay trong lúc chuẩn bị**.

~~~java
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;
import java.util.List;

List<String> real = new java.util.ArrayList<>();
List<String> spyList = spy(real);

// KHÔNG nên làm nếu lời gọi thật có side effect,
// cần dữ liệu chưa có hoặc ném exception:
// when(spyList.get(0)).thenReturn("first");
~~~

Với spy, `when(spy.method())` có thể chạy method thật trong khi khai báo. Ví dụ `get(0)` trên list rỗng ném `IndexOutOfBoundsException` **trước khi SUT chạy**, hoàn toàn không phải `UnnecessaryStubbingException`.

Nếu cần partial mock có chủ đích, dùng do-style:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn("first").when(spyList).get(0);
~~~

Nhưng mặc định nên mock **cổng I/O** của SUT thay vì spy service có state. Nếu một test phải gọi code thật trong `@BeforeEach` chỉ để stub, fixture sẽ khó hiểu và có thể có side effect ẩn.

Với method `void`, Mockito mock thường mặc định không làm gì; việc viết `doNothing().when(writer).save(...)` cho mọi test nhiều khi là **stubbing thừa**. Nếu mục tiêu là kiểm tra “khi thất bại thì không lưu”, chỉ cần chạy SUT và:

~~~java
verifyNoInteractions(orders);
// Hoặc verify(orders, never()).save(any()) khi cổng còn được phép đọc.
~~~

Không stub phương thức bị cấm gọi chỉ để rồi khẳng định nó không được gọi.

## 15. Bất đồng bộ: test kết thúc trước khi mock được gọi

Với một SUT chạy `CompletableFuture` hoặc worker background, một stub có thể bị Mockito xem là **không sử dụng** tại thời điểm test/session kết thúc, dù worker dự định gọi nó **sau đó**.

~~~java
// Mẫu CỐ Ý KHÔNG ĐỦ:
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

service.startAsync(); // API fire-and-forget, trả về ngay.

// Test kết thúc mà không có tín hiệu workflow hoàn tất.
~~~

Lúc extension kiểm tra strict stubbing, callback chưa chạy có thể khiến stub còn chưa được dùng. Nếu worker chạy muộn, còn rủi ro gọi mock **sau khi test đã teardown**, làm các bài test khác bị nhiễu.

**Giải pháp không phải thêm `Thread.sleep(200)`.** Hãy thiết kế SUT trả `CompletionStage`/`Future` hoặc cung cấp tín hiệu hoàn tất, rồi test chờ một cách có giới hạn:

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

// Khung minh họa cho service có API async thích hợp.
CompletionStage<CheckoutResult> completion =
    asyncService.checkoutAsync(command);

CheckoutResult result = completion
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

// Sau completion mới assert + verify / kết thúc test.
assertEquals(CheckoutStatus.CONFIRMED, result.status());
~~~

Đoạn trên là **khung thiết kế**, không phải method có thể chạy độc lập với `CheckoutService` đồng bộ ở mục 5; `asyncService` giả định là một SUT khác có API completion đúng hợp đồng.

**Quan trọng:** completion future chỉ đủ nếu future ấy đại diện cho **toàn bộ công việc được kiểm thử**, bao gồm việc gọi dependency liên quan. Nếu implementation tách một tác vụ “fire-and-forget” không gắn vào future, test vẫn có thể kết thúc quá sớm.

## 16. Quy trình chẩn đoán `UnnecessaryStubbingException` từng bước

Khi CI báo lỗi, không bắt đầu bằng `lenient()`. Hãy theo sơ đồ:

~~~mermaid
flowchart TD
    A["UnnecessaryStubbingException"] --> B["1. Xem dòng khai báo stub được liệt kê"]
    B --> C{"Stub nằm trong setup/helper chung?"}
    C -->|Có| D["Chuyển stub vào test thật sự cần"]
    C -->|Không| E{"SUT có đi qua nhánh cần stub?"}
    E -->|Không| F["Xóa stub nếu không thuộc scenario"]
    E -->|Có| G{"Đúng mock instance, method và argument?"}
    G -->|Không| H["Sửa wiring / overload / matcher / dữ liệu"]
    G -->|Có| I{"Workflow async đã hoàn tất?"}
    I -->|Không| J["Chờ completion signal; cleanup worker"]
    I -->|Có| K["Xem phiên bản, mock session và strictness"]
    D --> L["Chạy lại test riêng và suite"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

### Bước 1 — đọc dòng stubbing bị chỉ ra

Nếu stack trace trỏ tới `CheckoutServiceTest.setUp()`, bắt đầu bằng stub trong `@BeforeEach`. Đừng kết luận “thư viện Mockito lỗi” khi chưa nhìn thấy nội dung stubbing.

### Bước 2 — xác nhận nhánh chạy thật

Dùng assertion kết quả hoặc breakpoint để biết SUT dừng ở validation, inventory, giá hay save. Stub cho một nhánh không đi tới là ứng viên cần **xóa hoặc chuyển đi**.

### Bước 3 — xác nhận đúng mock instance

Nếu test dùng `@Mock PricePort prices` nhưng SUT được tạo bằng một fake/real `PricePort` khác, stubbing trên `prices` không liên quan. Kiểm tra constructor wiring trước khi thay matcher.

### Bước 4 — kiểm tra argument và overload

Stub `price("SKU-7")` không phục vụ `price("sku-7")`. Cùng tên method nhưng overload khác cũng không dùng chung stub. Nếu lỗi thật là sai đối số, sửa dữ liệu/SUT theo contract.

### Bước 5 — xác nhận không có công việc đang chạy nền

Nếu test async, chờ trạng thái hoàn tất có giới hạn và cleanup. Đừng tăng thời gian chờ tùy ý hoặc thêm `verify(timeout(...))` thay thế việc biết workflow thực sự xong.

### Bước 6 — chỉ cân nhắc leniency khi chủ đích

Nếu fixture có lý do được tài liệu hóa để có stub tùy chọn, dùng `lenient()` ở **stub cụ thể**, không hạ strictness toàn bộ test suite theo phản xạ.

### Bước 7 — chạy lại test độc lập và trong suite

Một lỗi chỉ xuất hiện trong suite có thể liên quan state dùng chung, lifecycle, test order hoặc mock tạo thủ công không được reset. Kiểm tra cả các test có `@Nested`/`@ParameterizedTest` và context caching nếu có framework ngoài.

## 17. Bảng lỗi liên quan nhưng không đồng nhất

| Triệu chứng | Gợi ý nguyên nhân | Xử lý phù hợp |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Stub chưa dùng, hay nằm ở setup chung. | Xóa hoặc chuyển stub vào test sử dụng; kiểm tra wiring. |
| `PotentialStubbingProblem` | Invocation không phù hợp argument của stub dưới strict stubbing. | Kiểm tra method/argument/overload và chính sách stub. |
| `Wanted but not invoked` | `verify(...)` đòi lời gọi chưa quan sát thấy. | Kiểm tra branch, đúng mock, async completion. |
| `NoInteractionsWanted` | `verifyNoInteractions(...)` gặp lời gọi thực. | Xác định bug nghiệp vụ hay verification quá rộng. |
| `InvalidUseOfMatchersException` | Dùng matcher sai ngữ cảnh hoặc trộn matcher/literal. | Dùng matcher của Mockito đúng kiểu và `eq(...)` khi cần. |
| `WrongTypeOfReturnValue` | Stub trả kiểu không tương thích với method đã chọn. | Kiểm tra overload/generic, spy stubbing và return type. |
| `NullPointerException` trên `@Mock` field | Chưa có MockitoExtension/khởi tạo mock, hoặc field bị che. | Sửa lifecycle annotation và wiring. |
| `NotAMockException` | Truyền object thật vào API Mockito dành cho mock. | Xác định đúng test double; không gọi `verify` trên object thật. |
| `UnfinishedStubbingException` | Chuỗi `when(...).thenReturn(...)` chưa hoàn tất. | Hoàn thiện stubbing và tránh lồng stubbing không an toàn. |
| `MockitoException` khi mock final/static | Mock maker, agent, JDK hoặc loại class không hỗ trợ. | Chẩn đoán engine/instrumentation; không liên quan trực tiếp stub thừa. |
| Test chỉ fail khi CI chạy song song | Shared mutable fixture, background task hoặc mock session trùng nhau. | Cô lập per-test, chờ completion, quản lý lifecycle. |

**Mỗi exception gắn với một cơ chế khác nhau.** Một thay đổi như bật `lenient` có thể che UnnecessaryStubbingException nhưng **không sửa** một `NullPointerException` do quên khởi tạo mock hay một `ClassCastException` do dữ liệu sai.

## 18. Anti-patterns làm test dễ vỡ sau refactor

### “Base test class chuẩn bị tất cả stubs”

Một base class chứa 15 `when(...)` để phục vụ 30 test là mùi thiết kế: thay đổi một nhánh có thể làm test không liên quan fail vì stub không dùng, và một người đọc phải kéo lên nhiều lớp để hiểu Arrange.

Ưu tiên builder/fixture cho **dữ liệu đầu vào thực** và helper nhỏ cho **stubs bắt buộc của kịch bản**, không tạo một global stubbing script khó kiểm soát.

### “Giữ stub bằng một lời gọi giả trong test”

~~~java
// Phản ví dụ: không nên gọi mock để "tiêu thụ" stub.
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

prices.unitPriceCents("SKU-7"); // Không phải lời gọi của SUT.

service.checkout(invalid);
~~~

Lời gọi thủ công trên mock có thể khiến kiểm tra stubbing bớt phàn nàn, nhưng bài test đã **đánh lừa cơ chế phát hiện stub thừa** mà không tăng bằng chứng nghiệp vụ.

### “Stub mọi thứ rồi dùng verifyNoMoreInteractions”

`verifyNoMoreInteractions(...)` kiểm tra các tương tác chưa được verify, không phải phép dọn stub thừa. Việc verify mọi lần gọi nội bộ để “sạch” có thể làm test giòn khi refactor, dù output không đổi.

### “Bật LENIENT cho cả repository”

Cách này khiến lỗi ít xuất hiện nhưng che nhiều tín hiệu hữu ích. Giữ strict stubbing làm mặc định, sửa cấu trúc test, và dùng ngoại lệ có phạm vi rõ.

### “Test chủ yếu kiểm tra framework”

Nếu một test chỉ viết `when(mock.foo()).thenReturn(x)` rồi `assertEquals(x, mock.foo())`, nó không chạy SUT. Khi gặp cảnh báo, đừng cố thêm verification; hãy viết lại test gọi code thật mà người học muốn bảo vệ.

## 19. Bài tập thực hành và gợi ý đáp án

### Bài tập A — phát hiện stub thừa theo nhánh

Cho fixture:

~~~java
@BeforeEach
void init() {
    service = new CheckoutService(inventory, prices, orders);
    when(inventory.available("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
}
~~~

Viết ba test: (1) quantity `0`; (2) hàng thiếu; (3) thành công. Hãy giải thích **stub nào thừa** ở mỗi test và chuyển các stub sang đúng scope.

**Gợi ý đáp án:**

- Quantity `0`: **cả hai** stub thừa; test không cần stubbing nào.
- Hàng thiếu: chỉ cần `inventory.available("SKU-7", 2)` trả `false`; **không cần stub giá**.
- Thành công: cả inventory `true` và giá `1_250L` đều được SUT dùng; verify `orders.save(...)` và assert tổng `2_500L`.

Không sửa service để gọi giá khi input sai.

### Bài tập B — lỗi do sai đối số

Test khai báo:

~~~java
when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
~~~

nhưng SUT gọi `unitPriceCents("sku-7")`. Hãy xác định:

1. Khi nào thấy `PotentialStubbingProblem`, khi nào có thể thấy stub thừa?
2. Nếu contract yêu cầu SKU chuẩn hóa chữ hoa, sửa ở SUT hay đổi matcher thành `anyString()`?
3. Nếu contract cho phép giữ nguyên chữ thường, test data có đang đặt kỳ vọng sai không?

**Gợi ý:** đọc contract trước, xem mock invocation và dùng dữ liệu/argument đủ cụ thể. Đừng mặc định matcher rộng hơn là giải pháp.

### Bài tập C — khi nào một stub lenient hợp lý?

Một test harness cũ có một default response cho callback tùy chọn do framework gọi trong một số cấu hình.

Hãy viết hai phương án: (1) tách stubbing vào các test sử dụng callback; (2) dùng `lenient().when(...)` cho **một stub** nếu không thể tách trong giai đoạn migration. Giải thích **vì sao không nên** đặt `@MockitoSettings(strictness = LENIENT)` cho mọi test mới.

**Gợi ý:** ghi rõ lý do leniency, scope ảnh hưởng, assertion nghiệp vụ vẫn cần thiết và kế hoạch bỏ cấu hình tạm.

### Bài tập D — kiểm thử âm tính đúng cách

Yêu cầu: khi input sai, SUT phải trả lỗi và **không gọi bất cứ phụ thuộc ngoài nào**.

~~~java
@Test
void validationFail() {
    CheckoutCommand invalid =
        new CheckoutCommand("ORD-7", "SKU-7", 0);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    verifyNoInteractions(inventory, prices, orders);
}
~~~

Hãy giải thích vì sao không có `when(...)` trong test này, và vì sao `verifyNoInteractions(...)` có thể có giá trị nghiệp vụ **mà không phải là cách chữa một stub thừa**.

### Bài tập E — bất đồng bộ và thời điểm teardown

Một service trả về `CompletableFuture<CheckoutResult>`; test stub giá rồi gọi service nhưng không chờ future. Sau khi test kết thúc, worker mới gọi `prices.unitPriceCents(...)`.

Hãy đề xuất cách test dùng `get(timeout, unit)` hoặc executor điều khiển được để bảo đảm mọi lời gọi SUT cần được quan sát trước khi Mockito kiểm tra stubbing. Nếu future chỉ biểu thị “đã tiếp nhận yêu cầu” chứ không biểu thị “đã xử lý xong”, cần thêm tín hiệu hoàn tất nào?

**Gợi ý:** `Thread.sleep` không thay thế completion signal; worker còn chạy sau test có thể gây flakiness hoặc tương tác với mock đã teardown.

## 20. Checklist chẩn đoán trước khi dùng `lenient`

- **Đúng thông báo:** Có thật là `UnnecessaryStubbingException`, không phải argument mismatch hoặc verification failure?
- **Đúng dòng:** Đã đọc vị trí stubbing bị Mockito liệt kê?
- **Scope:** Stub đang ở `@BeforeEach`/base class/helper chung và chỉ một vài test dùng?
- **Nhánh:** SUT có early return, validation, exception hoặc feature flag khiến stub không được gọi?
- **Mock instance:** SUT có dùng đúng mock đã stub, thay vì mock khác/bean khác?
- **Argument:** Method, overload, dữ liệu và matcher có khớp lời gọi thực không?
- **Thời điểm:** Nếu bất đồng bộ, test có chờ workflow hoàn tất trước teardown?
- **Test isolation:** Không có mock/stub/fake dùng chung không kiểm soát giữa các test?
- **Xóa được không:** Stub chỉ thuộc nhánh không chạy thì có thể **xóa** hoàn toàn?
- **Di chuyển được không:** Có thể đặt `when(...)` trong test sử dụng, thay vì mọi test?
- **Helper:** Nếu trùng lặp nhiều, helper có chỉ tạo **đúng stubs cần thiết**?
- **Strictness:** Có đang giữ `STRICT_STUBS` như một công cụ chẩn đoán hữu ích?
- **Ngoại lệ:** Nếu `lenient()` thật sự cần, có giới hạn ở **một stub**, ghi lý do?
- **Không reset:** Có tránh `reset(...)`/lời gọi giả chỉ để xóa dấu vết?
- **Verification:** Assertion kiểm tra kết quả thật; verify chỉ bảo vệ tương tác có nghĩa vụ nghiệp vụ?
- **Hồi quy:** Đã chạy test riêng và cả suite để phát hiện phụ thuộc thứ tự/trạng thái?
- **Ranh giới:** Có phân biệt unit test mocking với integration test HTTP, database, Spring wiring khi cần xác nhận phần thật?

**Tài liệu tham khảo:** [Mockito `UnnecessaryStubbingException` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/exceptions/misusing/UnnecessaryStubbingException.html), [Mockito `Strictness`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html), [Mockito `PotentialStubbingProblem`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/exceptions/misusing/PotentialStubbingProblem.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html) và [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/). Hãy đối chiếu chi tiết strictness và lifecycle với đúng phiên bản Mockito/JUnit đang dùng.

**Ghi nhớ:** `UnnecessaryStubbingException` thường không yêu cầu thêm một dòng `lenient()`; nó yêu cầu bạn **hỏi vì sao đã khai báo phản hồi mà SUT không dùng**. Trong phần lớn trường hợp, nguyên nhân là stubbing đặt quá rộng ở `@BeforeEach`, test đi nhánh dừng sớm, sai đối số hoặc mock bị inject nhầm. Ưu tiên **dựng SUT trong setup và stub ngay trong kịch bản cần dữ liệu**, giữ strict stubbing để phát hiện lỗi thực, và chỉ nới lỏng một stub khi có lý do được hiểu rõ. Đó là cách test Mockito rõ mục đích, ít nhiễu và bền vững trước refactor.

