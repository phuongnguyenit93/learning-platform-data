# Giữ thông báo thất bại đủ rõ để xác định lỗi

Một bài unit test có thể bắt được regression nhưng vẫn khiến người sửa mất nhiều thời gian nếu thông báo đỏ chỉ ghi `expected: true, actual: false`, `Wanted but not invoked` hoặc một `NullPointerException` không rõ nguồn. Trong nhóm phát triển Java, **chất lượng chẩn đoán khi test thất bại** là một phần quan trọng của chất lượng bài kiểm thử: người đọc phải nhanh chóng biết **hợp đồng nào bị vi phạm, dữ liệu nào dẫn đến lỗi và bước nào trong test đã thất bại**.

Mockito giúp thay các dependency ngoài bằng mock/stub, nhưng không thể tự biết ý nghĩa nghiệp vụ của `"SKU-4"` hoặc vì sao phải gửi đúng số tiền. JUnit Jupiter cung cấp assertions, tên test, message và cách nhóm nhiều kiểm tra. Kết hợp đúng hai công cụ trên **service thật** giúp lỗi trở nên cụ thể mà không cần log tràn lan hay verify mọi chi tiết nội bộ.

> Nguyên tắc: **Mỗi failure cần dẫn người sửa đến quyết định nghiệp vụ sai, dữ liệu lệch hoặc tương tác không đúng — chứ không bắt người sửa đoán lại toàn bộ kịch bản.** Tuy nhiên, không biến thông báo lỗi thành bản sao của mọi object hoặc nơi tiết lộ secret/PII.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt test có **khả năng phát hiện lỗi** và test có **khả năng giải thích lỗi**.
2. Đặt tên test theo kịch bản và hành vi mong đợi để báo cáo CI có ngữ cảnh.
3. Dùng `assertEquals(expected, actual)` đúng thứ tự và assertions có thông điệp cụ thể.
4. Dùng `assertAll(...)` đúng chỗ để hiển thị nhiều sai lệch của một kết quả mà không làm test rối.
5. Biết khi nào nên so sánh toàn bộ record/value object và khi nào nên so sánh từng trường.
6. Phân biệt lỗi của production với lỗi setup do Mockito stubbing chưa khai báo hoặc không khớp.
7. Đọc thông báo `Wanted but not invoked`, `Arguments are different` và các lỗi strict stubbing.
8. Dùng `ArgumentCaptor`, matcher và `verify(...)` để nêu chính xác dữ liệu gửi tới dependency.
9. Kiểm tra exception đúng loại, mã lỗi và cause mà không phụ thuộc vào wording không thuộc hợp đồng.
10. Chẩn đoán lỗi bất đồng bộ, nhiều assertion, fixture lớn và thông báo che giấu root cause.
11. Không đưa token, dữ liệu thẻ, email nhạy cảm hay thông tin người dùng thật vào thông báo CI.
12. Rà soát test theo checklist về tính chính xác, tính ổn định và độ dễ chẩn đoán sau refactor.

## 2. Một failure tốt phải trả lời được những gì?

Một thông báo có ích thường giúp trả lời bốn câu hỏi:

| Câu hỏi | Thông tin nên có | Không nên có |
| --- | --- | --- |
| **Bối cảnh nào?** | Tên test, kịch bản, ID giả lập không nhạy cảm | Toàn bộ request chứa secret |
| **Hợp đồng gì?** | “Tổng tiền = đơn giá × số lượng + phí vận chuyển” | Chi tiết helper không thuộc hợp đồng |
| **Sai ở đâu?** | Trường `totalMinor` hoặc event `previewCreated` | Chỉ `assertTrue(false)` |
| **Mong đợi và thực tế?** | `expected 255_000, actual 250_000` | Chỉ “Invalid result!” |

Ví dụ một lỗi minh họa:

```text
CheckoutPreviewServiceTest
  preview_whenPriceAndShippingAreValid_returnsExactTotal

orderId=O-7, sku=SKU-4, quantity=2, field=totalMinor
expected: <255000>
 but was: <240000>
```

Người sửa lập tức biết phép tính có thể thiếu phí vận chuyển 15.000. Cần kiểm tra kết quả rồi xem luồng xử lý, thay vì bắt đầu bằng việc đặt breakpoint trong toàn bộ lớp test.

Không nhất thiết phải tạo chuỗi thông điệp dài. **Tên test tốt + assertion đúng trường + expected/actual** thường đã đủ rõ.

## 3. Thông báo mơ hồ có thể khiến bug tồn tại lâu hơn

So sánh:

```java
// Yếu: mất giá trị thực tế, không rõ trường sai.
assertTrue(result.totalMinor() > 0);
```

với:

```java
// Mạnh: mô tả công thức và giá trị tuyệt đối.
assertEquals(
        255_000L,
        result.totalMinor(),
        "totalMinor phải bao gồm cả shipping");
```

Test thứ nhất vẫn xanh nếu service bỏ mất phí vận chuyển nhưng tổng vẫn dương. Test thứ hai **bắt được bug** và chỉ tới đúng field.

Nhưng không phải mọi `assertTrue` đều xấu:

```java
assertTrue(actual.isEmpty(),
        "Không có báo giá thì không được trả preview");
```

Khi hợp đồng thật là một điều kiện boolean, `assertTrue` có ý nghĩa. Vấn đề là assertion **quá yếu so với kết quả nghiệp vụ mà test cần chứng minh**.

## 4. Ví dụ xuyên suốt: service lập preview đơn hàng

Ta dùng Java 17, JUnit Jupiter và Mockito. Service nhận ba port qua constructor:

- `CatalogPricing`: trả báo giá sản phẩm.
- `ShipmentPricing`: tính phí vận chuyển.
- `PreviewAudit`: ghi nhận một preview đã tính thành công.

Đây là ranh giới test double. **`CheckoutPreviewService` phải chạy thật**, không được mock chính service rồi assert giá trị đã stub.

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["CheckoutPreviewService THẬT"]
    S --> C["CatalogPricing"]
    S --> P["ShipmentPricing"]
    S --> A["PreviewAudit"]
    C -. "Mockito mock" .-> CM["Catalog response"]
    P -. "Mockito mock" .-> PM["Shipping amount"]
    A -. "Mockito mock" .-> AM["Verify event"]
```

Trong ví dụ, `VND` được tính bằng số nguyên `long` biểu diễn đơn vị đồng. Điều này tránh dùng `double` cho số tiền. Một ứng dụng nhiều currency phải xác định quy tắc đơn vị tiền riêng, không suy rằng đồng tiền nào cũng chia cho 100.

## 5. Model Java 17 và hợp đồng test

```java
import java.util.Optional;

record CheckoutRequest(
        String orderId,
        String sku,
        int quantity,
        String currency) {
}

record SupplierQuote(
        String sku,
        long unitPriceMinor,
        String currency) {
}

record CheckoutPreview(
        String orderId,
        String sku,
        int quantity,
        long subtotalMinor,
        long shippingMinor,
        long totalMinor) {
}

interface CatalogPricing {
    Optional<SupplierQuote> findPrice(String sku);
}

interface ShipmentPricing {
    long shippingMinor(String sku, int quantity);
}

interface PreviewAudit {
    void previewCreated(String orderId, long totalMinor);
}

final class ItemUnavailableException extends RuntimeException {
    ItemUnavailableException(String sku) {
        super("Không có báo giá cho SKU: " + sku);
    }
}

final class InvalidPriceDataException extends RuntimeException {
    InvalidPriceDataException(String reason) {
        super(reason);
    }
}
```

Các `record` có equality theo giá trị nên test có thể so sánh **nguyên đối tượng mong đợi** mà không tự viết `equals(...)`.

**Hợp đồng của ví dụ**:

1. ID đơn, SKU và currency phải hợp lệ; quantity phải dương.
2. Chỉ chấp nhận currency `"VND"` trong bài học.
3. `CatalogPricing.findPrice(sku)` trả `Optional.empty()` khi không có giá.
4. `Optional.of(SupplierQuote)` phải có SKU trùng, currency VND và giá không âm.
5. Phí vận chuyển không được âm.
6. `subtotalMinor = unitPriceMinor × quantity`; `totalMinor = subtotalMinor + shippingMinor`, dùng phép toán chống tràn.
7. Chỉ gọi `PreviewAudit.previewCreated(...)` **sau khi đã tạo kết quả hợp lệ**.

Khi test đỏ, người sửa nên nhận ra **quy tắc nào** trong bảy quy tắc này không còn đúng.

## 6. SUT thật: đủ nhánh để minh họa thông báo lỗi

```java
import java.util.Objects;
import java.util.Optional;

final class CheckoutPreviewService {
    private final CatalogPricing catalog;
    private final ShipmentPricing shipping;
    private final PreviewAudit audit;

    CheckoutPreviewService(
            CatalogPricing catalog,
            ShipmentPricing shipping,
            PreviewAudit audit) {
        this.catalog = Objects.requireNonNull(catalog);
        this.shipping = Objects.requireNonNull(shipping);
        this.audit = Objects.requireNonNull(audit);
    }

    CheckoutPreview preview(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || !"VND".equals(request.currency())) {
            throw new IllegalArgumentException(
                    "Checkout request không hợp lệ");
        }

        Optional<SupplierQuote> result =
                catalog.findPrice(request.sku());
        if (result == null) {
            throw new IllegalStateException(
                    "CatalogPricing vi phạm hợp đồng Optional");
        }

        SupplierQuote quote = result.orElseThrow(
                () -> new ItemUnavailableException(request.sku()));

        if (!request.sku().equals(quote.sku())
                || !"VND".equals(quote.currency())
                || quote.unitPriceMinor() < 0) {
            throw new InvalidPriceDataException(
                    "Báo giá sản phẩm không hợp lệ");
        }

        long subtotal = Math.multiplyExact(
                quote.unitPriceMinor(), request.quantity());

        long shippingAmount = shipping.shippingMinor(
                request.sku(), request.quantity());
        if (shippingAmount < 0) {
            throw new InvalidPriceDataException(
                    "Phí vận chuyển không hợp lệ");
        }

        long total = Math.addExact(subtotal, shippingAmount);
        CheckoutPreview preview = new CheckoutPreview(
                request.orderId(),
                request.sku(),
                request.quantity(),
                subtotal,
                shippingAmount,
                total);

        audit.previewCreated(request.orderId(), total);
        return preview;
    }
}
```

**Vì sao mã này phù hợp để học chẩn đoán test?**

- Có nhánh thành công và nhiều nhánh lỗi **có ý nghĩa nghiệp vụ khác nhau**.
- Có tác dụng phụ audit cần bị cấm khi không tạo được preview.
- Có một công thức tính tiền dễ tạo bug mutation để kiểm tra chất lượng assertion.
- Có dependency trả `Optional` nên phân biệt rõ “không có giá” với “mock trả `null` vì sai hợp đồng”.
- Constructor injection giúp mock được cài đúng và tránh rủi ro static/constructor mocking.

Đây là **mô hình minh họa**, không phải hệ thống bán hàng production: thuế, khuyến mãi, địa chỉ giao hàng, quyền truy cập và đồng thời dữ liệu được bỏ qua có chủ đích.

## 7. Thiết lập JUnit Jupiter với MockitoExtension

```java
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CheckoutPreviewServiceTest {
    @Mock CatalogPricing catalog;
    @Mock ShipmentPricing shipping;
    @Mock PreviewAudit audit;

    CheckoutPreviewService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutPreviewService(
                catalog, shipping, audit);
    }

    private CheckoutRequest request() {
        return new CheckoutRequest("O-7", "SKU-4", 2, "VND");
    }

    private SupplierQuote validQuote() {
        return new SupplierQuote("SKU-4", 120_000L, "VND");
    }

    // Ghép các method @Test ở những mục sau vào lớp này.
}
```

Mỗi test có mock/fixture mới theo lifecycle JUnit Jupiter và MockitoExtension. `@BeforeEach` **không stub sẵn** giá sản phẩm hoặc shipping; từng kịch bản tự khai báo dữ liệu cần thiết, tránh lỗi `UnnecessaryStubbingException` khi input bị chặn trước dependency.

Với dự án thật, nên import chính xác API mình dùng thay cho wildcard. Trong tài liệu này `import static ...*` chỉ giúp các ví dụ liên tiếp ngắn gọn.

## 8. Một test yếu có thể báo thiếu ngữ cảnh

Đoạn sau có hai vấn đề:

```java
@Test
void test1() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertTrue(actual.totalMinor() > 0);
    verify(audit).previewCreated(anyString(), anyLong());
}
```

**Tên `test1` không nói mục đích.** `totalMinor > 0` sẽ xanh ngay cả khi service quên cộng phí vận chuyển. `anyString()` và `anyLong()` sẽ xanh ngay cả khi event mang order ID hoặc tổng tiền sai.

Đây là trường hợp **chất lượng phát hiện lỗi thấp**, không chỉ là thông báo lỗi xấu. Để có failure rõ, trước hết phải **assert đúng hợp đồng**.

## 9. Cách viết tốt: tên có kịch bản, expected/actual cụ thể

```java
@Test
void preview_khiCoBaoGiaVaPhiVanChuyen_traDungTongTien() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertEquals(
            255_000L,
            actual.totalMinor(),
            "totalMinor phải bằng 2 × 120000 + 15000");

    verify(catalog).findPrice("SKU-4");
    verify(shipping).shippingMinor("SKU-4", 2);
    verify(audit).previewCreated("O-7", 255_000L);
}
```

Khi tính sai tổng, report có **tên test nói rõ nhánh**, **tên field được assert**, **expected/actual** và biểu thức nghiệp vụ.

Không phải phép thử nào cũng cần thêm thông điệp: nếu tên test rõ và giá trị đã cụ thể, `assertEquals(expected, actual)` có thể đủ. Thông điệp nên **thêm ý nghĩa**, không lặp lại “test failed”.

### Thứ tự của assertEquals rất quan trọng

JUnit Jupiter dùng:

```java
assertEquals(expected, actual);
assertEquals(expected, actual, "thông điệp bổ sung");
```

**Đừng đảo actual thành tham số đầu**. Nếu viết `assertEquals(actual, expected)`, báo cáo sẽ đảo “mong đợi” và “thực tế”, gây khó hiểu khi debug.

## 10. Tên test tốt chính là phần đầu của thông báo lỗi

Không cần một quy tắc đặt tên duy nhất, nhưng tên nên phản ánh:

```text
phươngThức_điềuKiện_kếtQuảMongĐợi
```

Ví dụ:

- `preview_khiCoBaoGia_traTongBaoGomShipping`
- `preview_khiKhongTimThayGia_nemItemUnavailable`
- `preview_khiQuantityBangKhong_khongGoiPort`
- `preview_khiShippingAm_khongGhiAudit`
- `preview_khiSubtotalTranSo_nemArithmeticException`

So với `testHappy` hay `testError`, tên này giúp người đọc báo cáo CI biết **input và nhánh nghiệp vụ** ngay cả khi chưa mở source.

Có thể dùng `@DisplayName("...")` của JUnit Jupiter để diễn đạt tự nhiên:

```java
@Test
@org.junit.jupiter.api.DisplayName(
        "Không có giá sản phẩm thì không tạo preview và không audit")
void preview_whenPriceMissing_failsWithoutAudit() {
    // Arrange / Act / Assert trong ví dụ mục 14.
}
```

Chỉ dùng `@DisplayName` khi nó thật sự giúp báo cáo dễ đọc hơn; không cần vừa tên phương thức dài vừa một mô tả trùng lặp không thêm thông tin.

## 11. So sánh cả record: thông báo có đầy đủ dữ liệu

Với `CheckoutPreview` là record, ta có thể assert toàn bộ kết quả:

```java
@Test
void preview_khiDuDieuKien_traDayDuTruong() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    CheckoutPreview expected = new CheckoutPreview(
            "O-7", "SKU-4", 2, 240_000L, 15_000L, 255_000L);

    assertEquals(expected, actual);
}
```

Với record, khi một component khác nhau, JUnit hiển thị `expected` và `actual` theo `toString()` của record, ví dụ:

```text
expected: <CheckoutPreview[orderId=O-7, sku=SKU-4,
quantity=2, subtotalMinor=240000, shippingMinor=15000,
totalMinor=255000]>
 but was: <CheckoutPreview[orderId=O-7, sku=SKU-4,
quantity=2, subtotalMinor=240000, shippingMinor=15000,
totalMinor=240000]>
```

Đây là **minh họa dạng thông báo**, không phải cam kết output byte-for-byte của mọi JUnit/IDE.

**Ưu điểm:** bảo vệ toàn bộ giá trị đầu ra, code rất ngắn.

**Nhược điểm:** với DTO lớn, người đọc phải tự tìm component nào khác. Nếu DTO có trường biến thiên như timestamp hoặc ID được sinh ngẫu nhiên, so sánh nguyên record có thể khóa test vào thông tin không thuộc hợp đồng.

Đối với dữ liệu cá nhân/bí mật, `toString()` của DTO còn có thể tiết lộ giá trị trong báo cáo; không nên assert toàn object nhạy cảm nếu report sẽ in ra dữ liệu cần bảo vệ.

## 12. Khi nào nên assert từng trường?

Nếu mục tiêu là kiểm tra **một công thức phức tạp** hoặc nhiều trường cần phân biệt, có thể dùng:

```java
CheckoutPreview actual = service.preview(request());

assertEquals(240_000L, actual.subtotalMinor(),
        "subtotalMinor = 120000 × 2");
assertEquals(15_000L, actual.shippingMinor(),
        "shippingMinor từ ShipmentPricing");
assertEquals(255_000L, actual.totalMinor(),
        "totalMinor = subtotalMinor + shippingMinor");
```

Vấn đề của ba assertion liên tiếp: **JUnit dừng tại assertion thất bại đầu tiên**, nên có thể không thấy các trường sai còn lại. Khi các kiểm tra độc lập trên cùng một kết quả, `assertAll` giúp thu thập nhiều failure.

Tuy nhiên, nếu một trường là tiền đề bắt buộc để kiểm tra trường sau, đừng cố ép tất cả chạy. Ví dụ `assertNotNull(actual)` trước khi gọi `actual.totalMinor()` có thể phù hợp hơn một nhóm assertion tiếp tục dereference `null`.

## 13. assertAll: thấy nhiều sai lệch trong cùng một lượt test

`assertAll(String heading, Executable...)` của JUnit Jupiter chạy các assertion trong nhóm và tổng hợp những failure có thể thu thập.

```java
@Test
void preview_hienThiSaiLechCuaTungTruong() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    assertAll("Checkout preview O-7 / SKU-4",
            () -> assertEquals(
                    240_000L, actual.subtotalMinor(), "subtotalMinor"),
            () -> assertEquals(
                    15_000L, actual.shippingMinor(), "shippingMinor"),
            () -> assertEquals(
                    255_000L, actual.totalMinor(), "totalMinor"),
            () -> assertEquals(
                    "O-7", actual.orderId(), "orderId"));

    verify(audit).previewCreated("O-7", 255_000L);
}
```

Nếu cả `subtotalMinor` và `totalMinor` sai, một report có thể hiển thị **nhiều lỗi** thay vì chỉ lỗi đầu. Heading `Checkout preview O-7 / SKU-4` cung cấp ngữ cảnh cho các sai lệch cùng một kết quả.

**Không lạm dụng assertAll**:

- Gọi **SUT đúng một lần** trước khi nhóm assertion, nếu một lần gọi đã đại diện cho kịch bản.
- Bên trong `assertAll` nên ưu tiên những **assertion không có tác dụng phụ**, không gọi lại service hoặc thanh toán chỉ để kiểm tra từng field.
- Các assertion trong nhóm không nên giả định assertion khác đã thành công rồi mới có thể dereference.
- Với một assertion duy nhất, `assertEquals(...)` trực tiếp thường rõ hơn.

Ví dụ không nên viết:

```java
// Không nên chạy lại SUT nhiều lần chỉ vì nhóm assert:
assertAll("preview",
        () -> assertEquals(240_000L,
                service.preview(request()).subtotalMinor()),
        () -> assertEquals(255_000L,
                service.preview(request()).totalMinor()));
```

Nếu SUT ghi audit hoặc trừ inventory, nhóm này có thể tạo **hai tác dụng phụ** không mong muốn và làm failure khó hiểu.

## 14. Phân biệt “không tìm thấy” với “test chưa stub”

Trong ví dụ, `CatalogPricing.findPrice(...)` trả `Optional`. Để mô phỏng không tìm thấy:

```java
@Test
void preview_khiKhongCoBaoGia_nemNotFoundVaKhongAudit() {
    when(catalog.findPrice("SKU-404"))
            .thenReturn(Optional.empty());

    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-404", 2, "VND");

    ItemUnavailableException error = assertThrows(
            ItemUnavailableException.class,
            () -> service.preview(input));

    assertTrue(error.getMessage().contains("SKU-404"));
    verify(catalog).findPrice("SKU-404");
    verifyNoInteractions(shipping, audit);
}
```

Việc stub `Optional.empty()` **tường minh** giúp báo rõ kịch bản. Trong một số phiên bản Mockito, method trả `Optional` có thể được mặc định trả `Optional.empty()` ngay cả khi chưa stub. Test không khai báo phản hồi có thể vô tình xanh nhờ default answer mà không phải do người viết cố ý mô phỏng not-found.

Không được dùng `thenReturn(null)` để biểu diễn `Optional.empty()`. Nếu port vi phạm hợp đồng trả `null` thay đối tượng `Optional`, service minh họa ném `IllegalStateException`, không phải `ItemUnavailableException`.

### Thông báo lỗi nghiệp vụ cần ổn định tới đâu?

Nếu contract của `ItemUnavailableException` bảo đảm **mã SKU nằm trong message**, assertion `contains("SKU-404")` có ý nghĩa. Nhưng nếu message chỉ dành cho log hoặc dịch, nên assert **loại exception, mã lỗi và field chuyên biệt** thay vì một chuỗi tiếng Việt cố định.

Đừng dùng `assertEquals("Không có báo giá cho SKU: SKU-404", error.getMessage())` nếu chỉ một thay đổi câu chữ không ảnh hưởng behavior mà lại làm test đỏ.

## 15. Exception: báo đúng loại, đúng hành vi, đúng nguyên nhân

Test chất lượng không chỉ ghi:

```java
assertThrows(Exception.class,
        () -> service.preview(input));
```

Kiểu quá rộng có thể chấp nhận cả NPE do fixture hỏng, làm test **xanh sai** trong khi ý định là kiểm tra thiếu dữ liệu.

Ưu tiên exception chuyên biệt:

```java
ItemUnavailableException error = assertThrows(
        ItemUnavailableException.class,
        () -> service.preview(input));
```

**Lưu ý:** `assertThrows(Expected.class, ...)` của JUnit Jupiter cũng chấp nhận subclass của `Expected`. Khi hợp đồng cần chính xác class, có thể dùng `assertThrowsExactly(...)` trên phiên bản Jupiter hỗ trợ:

```java
ItemUnavailableException exact = assertThrowsExactly(
        ItemUnavailableException.class,
        () -> service.preview(input));
```

Thông thường, bắt subclass có thể hoàn toàn hợp lý; hãy chọn dựa vào contract thay vì mặc định dùng `assertThrowsExactly`.

### Nếu SUT ánh xạ exception từ dependency

Một adapter có thể ném `CatalogUnavailableException` và SUT bọc nó thành `PreviewUnavailableException`. Khi đó test nên assert **outer exception thuộc domain**, đồng thời kiểm tra `getCause()` nếu giữ nguyên cause là hợp đồng:

```java
PreviewUnavailableException thrown = assertThrows(
        PreviewUnavailableException.class,
        () -> service.preview(input));

assertInstanceOf(
        CatalogUnavailableException.class,
        thrown.getCause());
```

`PreviewUnavailableException` và `CatalogUnavailableException` trong snippet là **kiểu giả định của một ứng dụng khác**, không thuộc `CheckoutPreviewService` demo. Đừng dán đoạn này vào bộ test ví dụ mà chưa định nghĩa hai exception và logic mapping tương ứng.

## 16. Khi dữ liệu từ dependency bị hỏng, cần thông báo phân loại rõ

Một case hợp lệ ở cấp mạng vẫn có thể chứa dữ liệu sai:

```java
@Test
void preview_khiPriceSaiCurrency_nemInvalidData() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(
                    new SupplierQuote("SKU-4", 120_000L, "USD")));

    assertThrows(
            InvalidPriceDataException.class,
            () -> service.preview(request()));

    verify(catalog).findPrice("SKU-4");
    verifyNoInteractions(shipping, audit);
}
```

Test này làm rõ rằng **USD không phải kết quả not-found**, cũng không nên tự động được coi như VND. Một exception chuyên biệt và sự vắng mặt của tác dụng phụ là hai tín hiệu chẩn đoán tốt hơn một NPE bất ngờ ở phần tính tổng.

Tương tự, một giá âm cần test riêng:

```java
@Test
void preview_khiGiaAm_khongTinhShippingHayAudit() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(
                    new SupplierQuote("SKU-4", -1L, "VND")));

    assertThrows(
            InvalidPriceDataException.class,
            () -> service.preview(request()));

    verifyNoInteractions(shipping, audit);
}
```

**Không nên** đưa một giá âm vào test mong đợi `ItemUnavailableException`. Tên test, dữ liệu Arrange và exception được assert phải kể **cùng một câu chuyện nghiệp vụ**.

## 17. Test invalid input: failure phải chỉ đúng tham số sai

`CheckoutPreviewService` từ chối input không hợp lệ trước khi gọi port:

```java
@Test
void preview_khiQuantityBangKhong_khongGoiDependency() {
    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-4", 0, "VND");

    assertThrows(
            IllegalArgumentException.class,
            () -> service.preview(input));

    verifyNoInteractions(catalog, shipping, audit);
}
```

Muốn kiểm tra nhiều biến thể của order ID, có thể dùng parameterized test:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest(name = "orderId không hợp lệ: [{index}]")
@NullAndEmptySource
@ValueSource(strings = {" ", "  ", "\t"})
void preview_khiOrderIdInvalid_dungTruocIO(String invalidId) {
    CheckoutRequest input =
            new CheckoutRequest(invalidId, "SKU-4", 2, "VND");

    assertThrows(IllegalArgumentException.class,
            () -> service.preview(input));
    verifyNoInteractions(catalog, shipping, audit);
}
```

Trong ví dụ này, mỗi input là một **lượt chạy riêng**. Tên hiển thị có index giúp phân biệt failure; nếu muốn biết chính xác giá trị hiển thị, có thể đặt `name = "orderId={0}"`, nhưng cần tránh đưa input có thể chứa dữ liệu nhạy cảm vào tên test/report.

Đừng đặt stubbing catalog vào `@BeforeEach` cho tất cả test invalid input: nó không được sử dụng vì service dừng trước I/O, có thể sinh `UnnecessaryStubbingException`.

## 18. Đọc failure của Mockito: wanted, actual và đối số

Một lỗi thường thấy ở bước Verify:

```text
Wanted but not invoked:
audit.previewCreated("O-7", 255000);

Actually, there were zero interactions with this mock.
```

Nếu output tính đúng nhưng audit không được gọi, đây là một **lỗi tác dụng phụ**, không phải lỗi công thức. Nếu test không assert output, người sửa có thể vội chỉnh audit mà bỏ qua tính tiền sai.

Một thông báo khác có thể chỉ ra **argument mismatch**:

```text
Argument(s) are different! Wanted:
audit.previewCreated("O-7", 255000);

Actual invocation has different arguments:
audit.previewCreated("O-7", 240000);
```

Hai đoạn là **minh họa**, wording chính xác thay đổi theo phiên bản Mockito và runner.

**Phân tích nhanh**:

1. Đối tượng mock nào đã được verify?
2. Method và tham số mong đợi là gì?
3. Mockito có ghi nhận một lời gọi thực tế không?
4. Nếu có, **tham số nào khác**?
5. Test đã đợi công việc async hoàn tất chưa?
6. Khác biệt đó là lỗi nghiệp vụ hay chỉ là chi tiết nội bộ?

Không nên giải quyết bằng cách đổi hết `verify(audit).previewCreated("O-7", 255_000L)` thành `verify(audit).previewCreated(anyString(), anyLong())`. Test sẽ bớt đỏ, nhưng cũng mất năng lực phát hiện event sai tổng tiền.

## 19. ArgumentCaptor giúp đặt tên rõ trường sai của interaction

Khi DTO hoặc event có nhiều field, kiểm tra đối số bằng một matcher quá phức tạp làm thông báo lỗi khó đọc. `ArgumentCaptor` lấy dữ liệu **sau khi SUT đã gọi mock**, rồi bạn assert từng thuộc tính.

Với `PreviewAudit.previewCreated(String, long)`:

```java
import org.mockito.ArgumentCaptor;

@Test
void preview_auditNhanDungTongTien() {
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor("SKU-4", 2))
            .thenReturn(15_000L);

    CheckoutPreview actual = service.preview(request());

    ArgumentCaptor<Long> totalCaptor =
            ArgumentCaptor.forClass(Long.class);

    verify(audit).previewCreated(
            eq("O-7"), totalCaptor.capture());

    assertAll("Audit của O-7",
            () -> assertEquals(
                    Long.valueOf(255_000L), totalCaptor.getValue(),
                    "event.totalMinor"),
            () -> assertEquals(
                    Long.valueOf(actual.totalMinor()), totalCaptor.getValue(),
                    "event.totalMinor phải bằng preview.totalMinor"));
}
```

**Vì sao có thể hữu ích?** Nếu sau này event là một record chứa `eventType`, `orderId`, `totalMinor` và `createdAt`, captor cho phép đặt tên từng field trong assertion. Khi method chỉ có hai tham số đơn giản, `verify(audit).previewCreated("O-7", 255_000L)` có thể **ngắn và rõ hơn**; không bắt buộc dùng captor để “làm test chuyên nghiệp”.

Đối với primitive `long`, Mockito `ArgumentCaptor<Long>` có thể được dùng khi Java boxing/unboxing theo chữ ký method. Lúc assert, so sánh cùng kiểu `Long` hoặc dùng `longValue()` nếu cần tránh nhầm overload.

## 20. Strict stubbing giúp phân biệt bug fixture và bug SUT

`MockitoExtension` thường kích hoạt strict stubbing để phát hiện các stubbing không dùng hoặc invocation sai đối số.

Ví dụ:

```java
when(catalog.findPrice("SKU-WRONG"))
        .thenReturn(Optional.of(validQuote()));

service.preview(request()); // SUT gọi SKU-4.
```

Stubbing dành cho `"SKU-WRONG"`, nhưng service gọi `"SKU-4"`. Nếu không có strictness, mock có thể trả phản hồi mặc định (như `Optional.empty()`), khiến test báo không tìm thấy dù nguyên nhân là **Arrange stub nhầm ID**. Strict stubbing có thể báo `PotentialStubbingProblem` hoặc một thông điệp mismatch khác tùy phiên bản/đường chạy.

### UnnecessaryStubbingException

Ví dụ một setup dùng cho mọi bài:

```java
@BeforeEach
void setUp() {
    service = new CheckoutPreviewService(catalog, shipping, audit);
    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(validQuote()));
}
```

Test input invalid không gọi catalog; stubbing bị bỏ phí. Mockito có thể báo `UnnecessaryStubbingException` khi kết thúc test, dù assertion `assertThrows` đã thành công.

**Cách sửa:** tạo SUT trong `@BeforeEach`, stub ngay trong test thực sự cần data đó.

**Không nên chọn `lenient()` toàn suite** chỉ để lỗi biến mất. Nó làm mất tín hiệu giúp phát hiện dữ liệu test sai và mock không được dùng.

## 21. Phân biệt NPE với một failure có thể chẩn đoán

Nếu mock trả `null` ngoài hợp đồng, một service không có guard có thể ném NPE sâu trong chuỗi:

```java
catalog.findPrice("SKU-4").orElseThrow();
```

Khi `findPrice(...)` trả chính `null` thay `Optional`, `.orElseThrow()` ném NPE, khó biết vì sao. Service minh họa có guard:

```java
if (result == null) {
    throw new IllegalStateException(
            "CatalogPricing vi phạm hợp đồng Optional");
}
```

Điều này giúp phân biệt **vi phạm contract dependency** và **not-found**.

Tuy nhiên, **đừng thêm guard chỉ để test khỏi NPE** nếu thực tế port không cho phép `null` và adapter đã bảo đảm điều đó. Nếu sản phẩm fail-fast là quan trọng, guard là một quyết định thiết kế. Nếu thiếu stubbing trong happy path, cách sửa là **stub đúng**, không phải thay code production để trả preview rỗng cho mọi lỗi fixture.

Một test chủ đích cho contract:

```java
@Test
void preview_khiCatalogTraNullOptional_baoLoiHopDong() {
    when(catalog.findPrice("SKU-4")).thenReturn(null);

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.preview(request()));

    assertTrue(error.getMessage().contains("Optional"));
    verifyNoInteractions(shipping, audit);
}
```

Điểm cần nhớ: `Optional.empty()` có nghĩa “không có giá”; **`null` thay `Optional`** là giá trị sai hợp đồng.

## 22. Không kiểm tra wording của exception ngoài hợp đồng

Đoạn test:

```java
assertEquals(
        "Cannot invoke ... because ... is null",
        exception.getMessage());
```

thường không ổn vì Helpful NPE của JVM, Spring, Mockito hoặc thư viện HTTP có thể thay đổi wording theo JDK và phiên bản. Nếu message không phải **giao diện ổn định của domain**, đừng khóa test vào đó.

Thay vào đó:

```java
assertThrows(
        InvalidPriceDataException.class,
        () -> service.preview(request()));
```

Nếu domain có mã lỗi, chẳng hạn `INVALID_CURRENCY`, thì **mã lỗi ổn định** là đối tượng cần assert:

```java
// Kiểu/domain API sau là ví dụ minh họa riêng.
DomainFailure error = assertThrows(
        DomainFailure.class,
        () -> anotherService.handle(input));

assertEquals("INVALID_CURRENCY", error.code());
```

`DomainFailure` và `anotherService` là API giả định; snippet không thuộc class service xuyên suốt. Mục đích là cho thấy **tách mã máy đọc được khỏi thông điệp phục vụ con người**, để bản dịch và copywriting không làm test đỏ.

## 23. Không ghi toàn bộ request vào failure message

Một kỹ thuật nguy hiểm:

```java
assertEquals(expected, actual,
        "request=" + request.toString());
```

Nếu request chứa email thật, địa chỉ, token, số thẻ hoặc secret, những thông tin đó có thể bị ghi vào báo cáo CI, artifact logs và hệ thống theo dõi lỗi. Mockito hoặc JUnit cũng có thể tự in `toString()` của đối số khi verification thất bại.

**Nguyên tắc chẩn đoán an toàn:**

1. Dùng **dữ liệu giả** (`"O-7"`, `"SKU-4"`, `"example.test"`) trong test.
2. Hiển thị **ID không nhạy cảm** của fixture và tên trường cần kiểm tra.
3. Không đưa access token, cookie, API key, số thẻ hoặc thông tin cá nhân thật vào exception message.
4. Với object có trường bí mật, cân nhắc chỉ assert các field an toàn thay vì so sánh nguyên DTO sẽ tự in tất cả component.
5. Nếu phải debug payload, redaction cần nằm ở tầng logging/test utility được kiểm soát, không dựa vào việc người xem tự bỏ qua secret.

Thông báo đủ rõ là thông báo **đúng lượng thông tin**, không phải thông báo dài nhất.

## 24. Assertion message Supplier: chỉ tạo khi thất bại

JUnit Jupiter hỗ trợ dạng nhận `Supplier<String>` cho nhiều assertions:

```java
assertEquals(
        255_000L,
        actual.totalMinor(),
        () -> "orderId=" + actual.orderId()
                + ", sku=" + actual.sku()
                + ", expected subtotal 240000 + shipping 15000");
```

Supplier được JUnit đánh giá khi cần thông điệp, giúp tránh dựng chuỗi dài không cần thiết ở happy path. Tuy vậy:

- Thông điệp **không được có side effect** hoặc gọi service lại.
- Không nên thực hiện truy vấn mạng/database để “làm đẹp failure”.
- Không đọc state mutable có thể bị thread khác thay đổi trước khi thông điệp được tạo.
- Không tạo một helper formatting quá lớn khiến message không còn gắn với assertion.

Nếu thông điệp ngắn và luôn rẻ, một `String` literal là đủ. Supplier là công cụ thuận tiện, không phải tiêu chí bắt buộc của test chất lượng.

## 25. Khi nhiều dữ liệu, parameterized test phải chỉ được case lỗi

Một vòng lặp tự viết:

```java
for (CheckoutRequest input : invalidRequests) {
    assertThrows(IllegalArgumentException.class,
            () -> service.preview(input));
}
```

có thể dừng ở case đầu tiên mà không hiển thị rõ từng input thuộc lượt nào.

Với `@ParameterizedTest`, mỗi case được report riêng:

```java
@ParameterizedTest(name = "quantity={0} phải bị từ chối")
@org.junit.jupiter.params.provider.ValueSource(ints = {-3, -1, 0})
void preview_quantityKhongDuong_biTuChoi(int quantity) {
    CheckoutRequest input =
            new CheckoutRequest("O-7", "SKU-4", quantity, "VND");

    assertThrows(
            IllegalArgumentException.class,
            () -> service.preview(input));
    verifyNoInteractions(catalog, shipping, audit);
}
```

Khi case `quantity=-1` fail, báo cáo cho biết chính xác input. MockitoExtension quản lý mock theo lượt test của JUnit Jupiter, giúp cô lập tương tác giữa các case.

Nếu case phức tạp, dùng `@MethodSource` hoặc provider cho nhiều tham số kèm tên mô tả; tránh truyền cả object chứa secret vào tên hiển thị. Ưu tiên tên dữ liệu **gắn với tính chất đang kiểm tra** như “shipping âm”, “currency sai”, “quantity bằng 0”.

## 26. Kiểm thử lỗi số học: đừng che ArithmeticException

`Math.multiplyExact(...)` và `Math.addExact(...)` ném `ArithmeticException` khi tràn. Ta nên test nhánh này nếu hợp đồng yêu cầu **không âm thầm overflow**, thay vì chấp nhận tổng bị âm:

```java
@Test
void preview_khiSubtotalTranLong_baoLoiVaKhongAudit() {
    CheckoutRequest input =
            new CheckoutRequest("O-OVERFLOW", "SKU-4", 2, "VND");

    when(catalog.findPrice("SKU-4"))
            .thenReturn(Optional.of(new SupplierQuote(
                    "SKU-4", Long.MAX_VALUE, "VND")));

    assertThrows(ArithmeticException.class,
            () -> service.preview(input));

    verifyNoInteractions(shipping, audit);
}
```

Ở nhánh này subtotal overflow **trước khi gọi shipping**, nên không được stub shipping chỉ để hoàn thiện fixture. Một stubbing không được dùng làm báo cáo thêm lỗi nghiêm ngặt ngoài lỗi đang kiểm tra.

Test không nên assert nguyên văn thông báo `"long overflow"` của JDK: loại exception và việc không phát event là bằng chứng ổn định hơn.

## 27. Negative verification cần chờ đúng điểm và đúng phạm vi

`verifyNoInteractions(audit)` nói rằng đến lúc verify, mock `audit` chưa ghi nhận tương tác nào. Trong **unit test đồng bộ** ví dụ này, khi `service.preview(...)` đã trả về hoặc ném lỗi và không còn task chạy nền, kiểm tra đó đủ để bảo vệ “không gửi audit”.

Nhưng nếu service chuyển việc phát event sang executor:

```java
executor.execute(() -> audit.previewCreated("O-7", 255_000L));
verifyNoInteractions(audit); // Có thể xanh vì worker chưa được chạy.
```

Đây là **lỗi thời điểm quan sát**. Không sửa bằng `Thread.sleep(200)` rồi đoán task đã hoàn tất. Hãy đợi future, latch hoặc completion signal **bao phủ đúng bước ghi audit** trước khi assert.

Tương tự, `verify(mock, timeout(...))` có thể hữu ích nếu chỉ muốn chờ một tương tác xuất hiện, nhưng nó **không tự chứng minh cả workflow đã hoàn tất** và không bảo đảm không có tương tác thứ hai về sau.

Thông báo lỗi rõ không thể cứu một assertion được đặt **sai thời điểm**.

## 28. InOrder và verifyNoMoreInteractions: khi nào làm báo cáo kém hữu ích?

Nếu audit/notification phải xảy ra sau khi lưu trạng thái đơn, thứ tự đó có thể là **hợp đồng thật**. Khi ấy `InOrder` giúp kiểm tra. Nhưng nếu hai metric độc lập không có thứ tự bắt buộc, việc ép một trình tự tạo failure không liên quan nghiệp vụ.

Tương tự:

```java
verifyNoMoreInteractions(catalog, shipping, audit);
```

trong mọi test có thể làm suite đỏ khi thêm một interaction hợp lệ như metric hoặc tra cache. Người sửa nhận thông báo “No interactions wanted here”, nhưng regression nghiệp vụ có thể hoàn toàn không tồn tại.

Thay vì khóa mọi lời gọi, hãy bảo vệ **điều bị cấm hoặc bắt buộc theo contract**:

```java
verify(catalog).findPrice("SKU-4");
verify(shipping).shippingMinor("SKU-4", 2);
verify(audit).previewCreated("O-7", 255_000L);
```

Nếu cần bảo đảm **không phát receipt khi dữ liệu lỗi**, verify cụ thể port đó. Nếu port còn chứa method được phép khác, dùng matcher/`never()` phù hợp thay cho `verifyNoInteractions(port)` quá rộng.

## 29. Fake có thể làm failure rõ hơn ở bài test nhiều bước

Một mock được stub `thenReturn(...)` nhiều lần đôi khi khiến test lỗi với thông báo thứ tự lời gọi khó hiểu. Nếu đang test luồng có state — ví dụ nhiều lần thêm sản phẩm rồi tổng hợp cart — một fake in-memory có thể cho phép đọc state rõ ràng hơn:

```java
final class InMemoryQuoteCatalog implements CatalogPricing {
    private final java.util.Map<String, SupplierQuote> quotes =
            new java.util.HashMap<>();

    void put(SupplierQuote quote) {
        quotes.put(quote.sku(), quote);
    }

    @Override
    public Optional<SupplierQuote> findPrice(String sku) {
        return Optional.ofNullable(quotes.get(sku));
    }
}
```

Test:

```java
InMemoryQuoteCatalog fake = new InMemoryQuoteCatalog();
fake.put(new SupplierQuote("SKU-4", 120_000L, "VND"));

ShipmentPricing shipping =
        (sku, quantity) -> 15_000L;
PreviewAudit audit = mock(PreviewAudit.class);

CheckoutPreviewService service =
        new CheckoutPreviewService(fake, shipping, audit);
CheckoutPreview actual = service.preview(
        new CheckoutRequest("O-7", "SKU-4", 2, "VND"));

assertEquals(255_000L, actual.totalMinor(), "totalMinor");
```

Trong ví dụ, cả `ShipmentPricing` và `PreviewAudit` là functional interface (một abstract method), nên port shipping có thể dùng lambda. Test không cần `when(...)` cho mọi bản ghi trong fake.

**Trade-off:** fake phải được bảo trì đúng semantics. Fake `Map` không kiểm tra SQL, transaction, query collation hoặc lỗi của API giá thật. Khi cần bằng chứng ở hạ tầng, thêm contract/integration test thay vì tuyên bố fake tương đương production.

## 30. Từ thông báo lỗi đến hành động sửa: bốn tình huống

| Report đỏ | Cần đọc gì trước? | Hướng điều tra đúng |
| --- | --- | --- |
| `expected totalMinor 255000, was 240000` | Công thức SUT và shipping response | Thiếu cộng shipping hoặc dùng sai biến |
| `Wanted audit.previewCreated("O-7",255000) but not invoked` | Nhánh được chạy, kết quả, dependency instance | Có bỏ audit hoặc service dừng sớm? |
| `PotentialStubbingProblem` với SKU khác | `when(catalog.findPrice(...))` và actual SKU | Stub sai fixture hay SUT truyền sai ID? |
| `ExecutionException` trong async test | `getCause()`, future, worker logs | Lỗi thật trong worker hoặc mock chưa stub |
| `NullPointerException` ở `result.orElseThrow()` | Contract trả `Optional` và setup | Port trả `null` hay stubbing không khớp? |
| `UnnecessaryStubbingException` | Stub nào chưa dùng, test thuộc nhánh nào | Di chuyển stub về đúng case; đừng bật lenient rộng |
| Báo dữ liệu nhiều field khác nhau | Assertion trên record hay `assertAll` | Chỉ rõ field nào và kỳ vọng là gì |

**Đọc report theo thứ tự:** tên test → assert/verify bị lỗi → expected/actual → stack trace đầu tiên thuộc code của bạn → setup/mock dữ liệu → logic SUT. Đừng bắt đầu bằng việc thêm logging hoặc sửa production theo suy đoán.

## 31. Những anti-pattern làm failure không còn hữu ích

| Anti-pattern | Vì sao có hại | Cách thay thế |
| --- | --- | --- |
| `assertTrue(result != null)` | Không kiểm tra kết quả nghiệp vụ | Assert trường/record cụ thể |
| `assertEquals(actual, expected)` | Đảo nhãn expected/actual | Luôn expected trước actual |
| `assertTrue(false)` | Không có thông tin nguyên nhân | Assert điều kiện thật hoặc `fail("...")` có ngữ cảnh |
| `catch (Exception ignored)` | Nuốt root cause | `assertThrows` đúng loại |
| `assertThrows(Exception.class, ...)` | Có thể nhận NPE do fixture thay vì lỗi nghiệp vụ | Exception cụ thể |
| `verify(mock).send(any())` khi ID quan trọng | Che lỗi truyền sai tham số | `eq(...)` hoặc captor |
| `verifyNoMoreInteractions` mọi test | Khóa chi tiết triển khai | Verify theo contract |
| Stubbing chung trong `@BeforeEach` | Strictness báo thừa ở test khác | Stub theo từng kịch bản |
| `lenient()` toàn bộ suite | Che sai lệch fixture | Giữ strictness, sửa nguồn mismatch |
| `Thread.sleep(500)` để chờ event | Flaky và chậm | Future/latch/condition |
| `assertAll` chứa nhiều lần gọi SUT | Sinh side effect thừa, report nhiễu | Gọi SUT một lần, assert kết quả |
| So sánh toàn bộ DTO chứa secret | Rò rỉ dữ liệu qua expected/actual | Assert field an toàn/redact |
| Assert wording NPE/Mockito | Phụ thuộc JDK/framework | Assert lỗi miền, code, cause |
| Gắn 10 dòng stack trace vào message | Lặp thông tin, che giá trị cần đọc | Bối cảnh ngắn + field |
| Test dùng ngẫu nhiên/thời gian thực không kiểm soát | Failure khó tái hiện | Fixture cố định, inject Clock |
| Test tự viết message `"failed!"` | Không thêm thông tin | Tên test + expected/actual cụ thể |

Không có một API duy nhất biến mọi test thành test chất lượng. **Sự chính xác của hợp đồng và tính quan sát được của failure** mới là cốt lõi.

## 32. Một quy trình review nhanh khi test mới được thêm

Đọc một test mới theo thứ tự:

1. **Tên test:** có thể biết nhánh và hành vi được bảo vệ không?
2. **Arrange:** input và phản hồi mock có cụ thể, tối thiểu và không mâu thuẫn không?
3. **Act:** chỉ gọi SUT thật với số lần cần thiết không?
4. **Assert:** nếu công thức hoặc mapping sai, assertion nào sẽ fail?
5. **Thông điệp:** failure có chỉ ra field, expected/actual và bối cảnh cần thiết không?
6. **Verify:** kiểm tra đúng tác dụng phụ, không khóa các tương tác vô hại?
7. **Lỗi:** test có phân biệt not-found, invalid data, dependency error và fixture sai không?
8. **Ổn định:** thời gian/async/locale/ngẫu nhiên/state có được kiểm soát không?
9. **Bảo mật:** expected/actual/message có chứa thông tin nhạy cảm không?
10. **Refactor:** đổi helper nội bộ nhưng giữ behavior có khiến test đỏ không?

Nếu người reviewer không thể trả lời nhanh “test này bắt bug gì?”, nên sửa assertion hoặc thiết kế kịch bản trước khi chỉ thêm một custom message dài.

## 33. Bài tập 1 — Chẩn đoán thông báo mơ hồ

Cho test:

```java
@Test
void test() {
    when(catalog.findPrice(anyString()))
            .thenReturn(Optional.of(validQuote()));
    when(shipping.shippingMinor(anyString(), anyInt()))
            .thenReturn(15_000L);

    CheckoutPreview result = service.preview(request());

    assertTrue(result.totalMinor() > 0);
    verify(audit).previewCreated(anyString(), anyLong());
}
```

Hãy thực hiện:

1. Đổi tên method để thể hiện **kịch bản tìm thấy giá và phí vận chuyển hợp lệ**.
2. Thay matcher rộng bằng SKU/quantity cụ thể nếu những giá trị đó thuộc contract.
3. Assert **subtotal = 240_000**, **shipping = 15_000**, **total = 255_000**.
4. Verify event `previewCreated("O-7", 255_000L)`.
5. Dùng `assertAll` khi muốn hiển thị nhiều field lệch cùng lúc.
6. Giải thích failure sẽ hữu ích thế nào nếu production chỉ trả total `240_000`.

### Tự kiểm tra

- Khi chỉ bỏ phí vận chuyển, assertion cũ có thất bại không?
- Sau sửa, test có biết field nào sai không?
- Có cần captor không, hay literal verify đã đủ rõ?
- Bài test còn phụ thuộc helper nội bộ nào của SUT không?

## 34. Bài tập 2 — Phân biệt lỗi data, lỗi fixture và lỗi phụ thuộc

Cho kịch bản `CheckoutPreviewService.preview(...)`:

1. **Không tìm thấy:** `Optional.empty()` → `ItemUnavailableException`, không shipping/audit.
2. **Đầu vào sai:** quantity `0` → `IllegalArgumentException`, không gọi port.
3. **Sai currency:** quote `USD` → `InvalidPriceDataException`, không shipping/audit.
4. **Repository trả null Optional:** `thenReturn(null)` → `IllegalStateException` vi phạm hợp đồng.
5. **Stubbing sai ID:** stub `SKU-OTHER` nhưng SUT gọi `SKU-4` → phân tích lỗi strict stubs và actual argument.
6. **Shipping âm:** stub shipping trả `-1L` → `InvalidPriceDataException`, không audit.
7. **Overflow:** unit price `Long.MAX_VALUE`, quantity `2` → `ArithmeticException`, không gọi shipping/audit.

Yêu cầu với mỗi case:

- Đặt tên test theo `điềuKiện_kếtQuả`.
- Chỉ stub những dependency thực sự được gọi.
- Assert exception **đúng loại**, không nhận `Exception.class` quá rộng.
- Verify tác dụng phụ bị cấm.
- Viết một failure message ngắn có thể giúp người sửa xác định trường hợp.
- Nêu đâu là bug test fixture, đâu là bug SUT và đâu là lỗi hợp đồng dependency.

Không cần chèn thông điệp tùy chỉnh nếu exception và tên test đã đủ rõ; **không thêm chữ chỉ để tăng độ dài report**.

## 35. Bài tập 3 — Mutation: test nào phát hiện lỗi thật?

Giả sử một người sửa production vô tình tạo các lỗi:

| Mutation | Test nên fail? | Cơ chế phát hiện |
| --- | --- | --- |
| Bỏ `+ shippingAmount` khỏi `total` | **Có** | Assert `totalMinor = 255_000` |
| Audit gửi `subtotal` thay vì `total` | **Có** | Verify/captor event amount |
| `catalog.findPrice("SKU-FIXED")` bất kể request | **Có** | Stub và verify SKU cụ thể |
| Không chặn quantity bằng 0 | **Có** | Test invalid input + no interaction |
| Xem `Optional.empty()` là dữ liệu hợp lệ | **Có** | Assert `ItemUnavailableException` |
| Đổi tên helper tính subtotal, kết quả giữ nguyên | **Không** | Không verify helper nội bộ |
| Chuyển mock catalog sang fake nhưng giữ phản hồi | **Không** | SUT vẫn nhận `CatalogPricing` |
| Thêm metric hợp lệ không thuộc contract cấm | **Không nhất thiết** | Không khóa `verifyNoMoreInteractions` |

Nêu một assertion hoặc verification cho từng mutation cần bắt. Nếu test hiện có vẫn xanh trước mutation nghiêm trọng, hãy **bổ sung phép kiểm tra có ý nghĩa**, không chỉ đổi tên hoặc thêm message.

## 36. Bài tập 4 — Nâng chất lượng thông báo mà không lộ dữ liệu

Một DTO chứa:

```java
record PaymentRequest(
        String orderId,
        String customerEmail,
        String accessToken,
        long amountMinor) {
}
```

Test hiện tại:

```java
assertEquals(expected, actual,
        "request=" + request);
```

Hãy viết lại theo các mục tiêu:

1. Chỉ assert **order ID test, amountMinor** và dữ liệu hợp đồng không nhạy cảm.
2. Không in `accessToken` hay email cá nhân thật vào message.
3. Dùng một ID giả an toàn, ví dụ `"O-7"`, để liên kết failure với fixture.
4. Giải thích vì sao `record.toString()` có thể làm lộ dữ liệu trong JUnit/Mockito reports.
5. Đề xuất một test utility để **redact** trường nhạy cảm nếu thật sự cần kiểm tra payload phức tạp.

**Gợi ý:** thông báo như `"orderId=O-7, field=amountMinor"` thường đủ giúp debug phép tính, không cần dump toàn bộ request.

## 37. Checklist cuối: một failure đáng tin và dễ sửa

Trước khi hoàn thành bài kiểm thử, kiểm tra:

1. **Test name** diễn đạt khi nào và phải xảy ra điều gì?
2. **SUT thật** đang chạy, chỉ dependency ngoài được mock/fake?
3. **Arrange** ngắn, nhất quán, không có stub không dùng?
4. **Đầu ra** được assert bằng giá trị cụ thể theo hợp đồng?
5. **expected/actual** có đúng thứ tự trong `assertEquals`?
6. **Thông báo** có thêm ngữ cảnh hữu ích thay vì chỉ ghi “failed”?
7. **assertAll** chỉ nhóm các assertion độc lập trên cùng kết quả, không chạy lại SUT?
8. **Exception** có được kiểm tra đúng loại/mã lỗi/cause cần thiết?
9. **Mockito mismatch** có được dùng để tìm actual args thay vì thay tất cả bằng `any()`?
10. **Strict stubbing** vẫn giúp phát hiện fixture sai?
11. **Verification** chỉ bảo vệ tương tác bắt buộc hoặc bị cấm theo hợp đồng?
12. **Captor** chỉ dùng khi cần đọc field thực tế của DTO/event?
13. **Async** đã hoàn tất hoặc có mốc đồng bộ trước khi verify?
14. **Time/random/shared state** được kiểm soát để test lặp lại được?
15. **Dữ liệu nhạy cảm** không xuất hiện trong tên test, assertion message, expected/actual hoặc `toString()`?
16. **Refactor nội bộ** không đổi behavior có làm test đỏ vô lý không?
17. Khi test thất bại, người không viết test có thể chỉ ra **vi phạm nghiệp vụ và dữ liệu lệch** mà không phải đoán?

Nếu câu trả lời cuối cùng là “không”, hãy xem lại **độ mạnh của assertion và sự rõ ràng của hợp đồng** trước khi thêm logging hoặc xây custom matcher phức tạp.

## 38. Tổng kết

**Thông báo thất bại đủ rõ không phải là thông báo dài, mà là thông báo có đúng tín hiệu.** Trong JUnit Jupiter, tên test tốt, `assertEquals(expected, actual)`, `assertAll` có chủ đích và exception assertion đúng loại giúp xác định dữ liệu hay nhánh sai. Trong Mockito, stubbing chính xác, strict stubs, `verify(...)` với đối số nghiệp vụ và `ArgumentCaptor` khi thật sự cần giúp phân biệt **bug SUT** với **lỗi fixture/matcher**.

Một test chất lượng phải cùng lúc **bắt được lỗi thật**, **giải thích được lỗi** và **không giòn khi refactor không đổi hành vi**. Đừng làm report “sạch” bằng cách nới matcher, bỏ assertion, thêm `Thread.sleep` hoặc nuốt exception; cũng đừng hiển thị dữ liệu bí mật để có thêm ngữ cảnh. Với một SUT thật và test double đặt đúng ranh giới, phần lớn sự rõ ràng đến từ **đặc tả nghiệp vụ chính xác và dữ liệu mong đợi cụ thể**.
