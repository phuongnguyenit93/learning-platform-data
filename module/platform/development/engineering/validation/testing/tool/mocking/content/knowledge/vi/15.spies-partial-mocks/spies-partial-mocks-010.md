# Giới hạn mock một phần trong kiểm thử mã nguồn cũ

> **Spy và mock một phần — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong một hệ thống Java đã vận hành lâu năm, lớp nghiệp vụ đôi khi vừa tính toán, vừa đọc cơ sở dữ liệu, gọi dịch vụ ngoài, ghi log hoặc truy cập singleton. Khi chưa thể tách phụ thuộc ngay, Mockito cho phép dùng **spy** và **partial mock** để chạy phần logic thật nhưng thay một số lời gọi nguy hiểm bằng phản hồi do test kiểm soát. Đây là kỹ thuật chuyển tiếp hữu ích, không phải kiến trúc kiểm thử nên áp dụng mặc định. Bài này chỉ ra **giới hạn của mock một phần trong mã nguồn cũ**, tình huống sử dụng hợp lý, những tác dụng phụ dễ bị bỏ sót và hướng từng bước thay thế bằng dependency injection, stub/fake hoặc mock ở ranh giới phụ thuộc.

## 1. Vấn đề điển hình của mã nguồn cũ

Xét một lớp xử lý thanh toán có hai trách nhiệm trộn lẫn:

1. **Logic cần kiểm thử:** kiểm tra số lượng hợp lệ, lấy đơn giá, nhân thành tổng tiền và tạo lệnh thanh toán.
2. **Truy cập tài nguyên ngoài:** tự tạo kết nối để lấy đơn giá từ danh mục sản phẩm cũ.

Một thiết kế khó kiểm thử có thể trông như sau:

```java
class LegacyBillingService {
    BillReceipt bill(String orderId, String sku, int quantity) {
        // Kiểm tra đầu vào, tính tổng và xử lý nghiệp vụ.
        BigDecimal price = queryLegacyPrice(sku);
        // Tạo lệnh thanh toán...
        return null; // Rút gọn để minh họa cấu trúc.
    }

    BigDecimal queryLegacyPrice(String sku) {
        // Trong sản phẩm thật: tự mở kết nối đến hệ thống giá cũ.
        throw new UnsupportedOperationException(
                "Legacy database dependency");
    }
}
```

Nếu gọi `bill(...)` trực tiếp trong unit test, phương thức `queryLegacyPrice(...)` có thể cần DB, cấu hình môi trường hoặc tài khoản truy cập. Một cách giải quyết tạm thời là tạo **spy** của `LegacyBillingService` rồi stub **riêng hàm truy cập hạ tầng**. Khi đó `bill(...)` vẫn chạy code thật, còn `queryLegacyPrice(...)` nhận dữ liệu giả.

Ý tưởng nghe tiện, nhưng rủi ro là test phải biết **một phương thức nội bộ nào của SUT cần bị thay**. Khi refactor logic thành một phương thức khác, đổi tên helper hoặc thay cách lấy giá, test có thể hỏng dù hành vi nghiệp vụ không đổi. Vì vậy câu hỏi cần trả lời trước tiên không phải “spy như thế nào?” mà là:

> **Có thể tạo seam (điểm thay thế phụ thuộc) rõ ràng mà không cần spy chính SUT không?**

Nếu có thể inject một `PriceCatalog` hoặc adapter vào constructor, đó thường là lựa chọn tốt hơn. Spy chỉ nên được xem như **cầu nối có phạm vi hẹp** trong quá trình cải tạo mã nguồn cũ.

## 2. Spy, mock và partial mock không phải cùng một khái niệm

| Cách tạo | Hành vi mặc định | Dùng khi nào? | Rủi ro chính |
| --- | --- | --- | --- |
| `mock(PriceCatalog.class)` | Không thực hiện logic thật nếu chưa stub; trả câu trả lời mặc định. | Cô lập cổng phụ thuộc. | Nếu mock chính SUT, test không kiểm tra logic thật. |
| `spy(new LegacyBillingService(...))` | Các phương thức chưa stub thường **thực thi code thật**. | Cần chạy phần lớn logic cũ nhưng chặn một lời gọi khó tách. | I/O hoặc mutation vẫn có thể xảy ra ngoài ý muốn. |
| `mock(LegacyBillingService.class, CALLS_REAL_METHODS)` | Cố gắng gọi phương thức thật nếu không được stub. | Trường hợp partial mock đặc biệt, có chủ đích. | Constructor/field của mock có thể không được khởi tạo như object thật. |
| Một **fake** triển khai `PriceCatalog` | Chạy logic giản lược do test định nghĩa, ví dụ đọc `Map`. | Phụ thuộc có state đơn giản hoặc nhiều hoạt động đọc/ghi. | Có thể khác ngữ nghĩa hệ thống thật. |
| Một **stub** dùng `thenReturn(...)` | Trả giá trị cố định cho lời gọi khớp. | Chỉ cần dữ liệu kiểm thử. | Nếu stub quá rộng, che mất điều kiện đầu vào. |

**Partial mock** chỉ cách dùng một test double mà **một phần phương thức thực thi thật, phần còn lại được stub**. Spy là một cơ chế phổ biến để tạo partial mock, nhưng partial mock không nhất thiết chỉ có thể được tạo bằng `spy(...)`.

Khi dùng spy:

- Phương thức chưa stub có thể chạy thật, bao gồm đọc/ghi file, kết nối mạng, cập nhật state hoặc gọi singleton.
- Phương thức đã stub chỉ được thay nếu Mockito thực sự **chặn được lời gọi** đó.
- Lời gọi thật vẫn có thể được Mockito ghi nhận để verify.
- Việc spy một đối tượng thật **không tự biến toàn bộ phụ thuộc bên trong thành mock**.

Với partial mock, test cần kiểm soát **ranh giới nào chạy thật, ranh giới nào được thay**, thay vì tin rằng “mock một phần” là một môi trường an toàn mặc định.

## 3. Sơ đồ ranh giới cần cô lập

```mermaid
flowchart TD
    T[Test JUnit] --> S[Spy LegacyBillingService]
    S -->|Chạy thật| B[bill: validate, tính tiền, tạo receipt]
    B -->|Gọi helper| H[queryLegacyPrice]
    H -->|Bị stub riêng| V[Giá cố định từ doReturn]
    B -->|Gọi cổng hiệu ứng| P[PaymentPort mock]
    T -->|Assert receipt| B
    T -->|Verify thanh toán đúng| P
```

Trong cấu hình tạm thời này, test **không** thay `bill(...)`, vì đó chính là hành vi cần kiểm thử. Test chỉ thay `queryLegacyPrice(...)`, là phụ thuộc hạ tầng không thể chạy độc lập.

Nếu sau này có thể chuyển `queryLegacyPrice` sang một interface riêng, sơ đồ sẽ trở thành:

```text
JUnit Test → LegacyBillingService thật
                  ├── PriceCatalog mock/fake
                  └── PaymentPort mock
```

Đây là đích đến ưu tiên: không phải spy SUT, mà **thay phụ thuộc của SUT qua một cổng rõ ràng**.

## 4. Ví dụ JUnit 5 + Mockito đầy đủ: partial mock có giới hạn

Ví dụ sử dụng Java 17+ (vì `record`), JUnit Jupiter và `mockito-junit-jupiter`. Giả định một API danh mục giá cũ chưa được chuyển sang dependency injection. Để ví dụ tự chứa, `queryLegacyPrice(...)` ném `UnsupportedOperationException` thay cho lời gọi DB thật; trong code sản phẩm cũ, thân method này sẽ là phần truy cập hệ thống ngoài.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyBillingServiceTest {

    record PaymentCommand(
            String orderId, String sku, BigDecimal amount) { }

    record BillReceipt(String orderId, BigDecimal amount) { }

    interface PaymentPort {
        void charge(PaymentCommand command);
    }

    static class LegacyBillingService {
        private final PaymentPort payment;

        LegacyBillingService(PaymentPort payment) {
            this.payment = payment;
        }

        BillReceipt bill(String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || sku == null || sku.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            // Trong hệ thống cũ: method này có thể truy cập DB.
            BigDecimal unitPrice = queryLegacyPrice(sku);
            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException("invalid catalog price");
            }

            BigDecimal total =
                    unitPrice.multiply(BigDecimal.valueOf(quantity));

            // Phụ thuộc hiệu ứng đã có cổng nên dùng mock thông thường.
            payment.charge(new PaymentCommand(orderId, sku, total));

            return new BillReceipt(orderId, total);
        }

        // Điểm legacy tạm thời cần stub.
        // Không phải private, static hoặc final.
        BigDecimal queryLegacyPrice(String sku) {
            throw new UnsupportedOperationException(
                    "legacy DB access is unavailable in unit tests");
        }
    }

    @Mock PaymentPort payment;
    private LegacyBillingService sut;

    @BeforeEach
    void setUp() {
        // Tạo object thực với constructor an toàn, sau đó spy.
        sut = spy(new LegacyBillingService(payment));
    }

    @Test
    void chi_thay_truy_cap_gia_va_kiem_thu_phep_tinh_that() {
        // Arrange: không gọi queryLegacyPrice thật trong lúc setup.
        doReturn(new BigDecimal("125.00"))
                .when(sut).queryLegacyPrice("BOOK");

        // Act: bill(...) của SUT vẫn thực thi code thật.
        BillReceipt receipt = sut.bill("ORD-41", "BOOK", 2);

        // Assert hành vi nghiệp vụ.
        assertEquals("ORD-41", receipt.orderId());
        assertEquals(new BigDecimal("250.00"), receipt.amount());

        // Verify hiệu ứng thực sự có ý nghĩa qua cổng thanh toán.
        ArgumentCaptor<PaymentCommand> captor =
                ArgumentCaptor.forClass(PaymentCommand.class);
        verify(payment).charge(captor.capture());

        PaymentCommand sent = captor.getValue();
        assertEquals("ORD-41", sent.orderId());
        assertEquals("BOOK", sent.sku());
        assertEquals(new BigDecimal("250.00"), sent.amount());
    }

    @Test
    void dau_vao_sai_khong_duoc_truy_cap_he_thong_ngoai() {
        // Không stub queryLegacyPrice:
        // validation phải ngăn tới method legacy đó.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.bill("ORD-42", "BOOK", 0)
        );

        assertEquals("invalid order", error.getMessage());
        verifyNoInteractions(payment);

        // Đây là kiểm chứng giới hạn của ví dụ legacy:
        // không gọi helper truy cập hạ tầng khi validation thất bại.
        verify(sut, org.mockito.Mockito.never())
                .queryLegacyPrice("BOOK");
    }

    @Test
    void loi_danh_muc_gia_khong_duoc_thanh_toan() {
        doThrow(new IllegalStateException("catalog unavailable"))
                .when(sut).queryLegacyPrice("BOOK");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.bill("ORD-43", "BOOK", 1)
        );

        assertEquals("catalog unavailable", error.getMessage());
        verifyNoInteractions(payment);
    }
}
```

### Những điểm có chủ đích trong ví dụ

1. **SUT vẫn chạy thật.** Test không stub `bill(...)`; nếu phép nhân số lượng sai, assertion số tiền sẽ phát hiện lỗi.
2. **Chỉ chặn một helper có tác dụng ngoài.** `queryLegacyPrice(...)` được stub bằng `doReturn` hoặc `doThrow`, không cần cấu hình thêm hàng loạt method nội bộ.
3. **Tách cổng thanh toán đã có seam.** `PaymentPort` được mock thông thường, không cần spy và không có giao dịch thật.
4. **Ưu tiên assertion.** Biên nhận và số tiền phải đúng; sau đó dùng `ArgumentCaptor` để kiểm tra lệnh thanh toán ra ngoài.
5. **Không verify mọi helper.** Lời gọi `queryLegacyPrice` trong test chính chỉ là chi tiết triển khai, nên test chính không khóa số lần hoặc thứ tự gọi. Test validation có một verification helper riêng, vì mục tiêu của nó là ngăn truy cập hệ thống ngoài trong một giai đoạn chuyển tiếp.

Trong thực tế, khi helper truy cập hạ tầng đã được tách thành một `PriceCatalog`, nên chuyển việc xác nhận **không truy cập** thành `verifyNoInteractions(priceCatalog)`. Khi ấy test không cần biết tên method nội bộ của SUT.

### Lưu ý về khả năng chạy

Đây là ví dụ minh họa có thể biên dịch khi có JUnit Jupiter và Mockito tương thích với Java 17. `LegacyBillingService` và `queryLegacyPrice(...)` không khai báo `final`, method không phải `private`, và object được tạo với constructor đơn giản **không làm I/O**. Những điều kiện này rất quan trọng: chỉ cần constructor trong code legacy tự mở socket, việc tạo spy đã có thể kích hoạt socket **trước khi** test stub method.

## 5. Bẫy lớn nhất: `when(spy.method()).thenReturn(...)` có thể gọi method thật

Với mock thông thường:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

mẫu `when(...).thenReturn(...)` rất tự nhiên. Nhưng với **spy**, biểu thức `spy.method()` trong `when(...)` được Java đánh giá khi thiết lập stub. Nếu method chưa được stub thì spy thường **thực thi phương thức thật**.

Trong ví dụ legacy ở trên, cách này có thể ném lỗi ngay tại Arrange:

```java
// NGUY HIỂM với spy: gọi queryLegacyPrice thật khi setup.
// when(sut.queryLegacyPrice("BOOK"))
//         .thenReturn(new BigDecimal("125.00"));
```

Dùng:

```java
// Phù hợp khi cần tránh gọi method thật lúc stub.
doReturn(new BigDecimal("125.00"))
        .when(sut).queryLegacyPrice("BOOK");
```

Tương tự, nếu muốn mô phỏng lỗi:

```java
doThrow(new IllegalStateException("catalog unavailable"))
        .when(sut).queryLegacyPrice("BOOK");
```

Và với method `void` của spy:

```java
doNothing().when(spyNotifier).send(anyString());
```

Trong snippet này, `spyNotifier` giả định một spy có phương thức `void send(String)`; cần static import `Mockito.doNothing` và `ArgumentMatchers.anyString`. Khác với mock thông thường, một method `void` trên spy có thể **chạy thật** nếu chưa stub. `doNothing` hữu ích để chặn tác dụng phụ đó, nhưng không thay thế `verify` nếu test cần chứng minh lời gọi gửi đã xảy ra.

### Ví dụ với `ArrayList`

```java
List<String> listSpy = spy(new ArrayList<>());

// SAI nếu muốn tránh phương thức thật:
// when(listSpy.get(0)).thenReturn("fake");
// ArrayList.get(0) bị gọi lúc setup và ném IndexOutOfBoundsException.

// Dạng không gọi get(0) thật ở thời điểm thiết lập:
doReturn("fake").when(listSpy).get(0);

assertEquals("fake", listSpy.get(0));
```

Đoạn trên cần `java.util.List`, `java.util.ArrayList` và các import Mockito/JUnit tương ứng. Nó cho thấy **vì sao `doReturn` được ưu tiên khi stub spy**, nhưng cũng là ví dụ cảnh báo: trả `"fake"` ở vị trí 0 dù danh sách vẫn rỗng đã làm hành vi spy **không nhất quán với invariant của `ArrayList`**. Kỹ thuật đúng về mặt Mockito không đồng nghĩa đây là một test double thiết kế tốt.

### `doReturn` có giới hạn của nó

`doReturn` có thể trì hoãn một số lỗi kiểu dữ liệu tới runtime so với `when(...).thenReturn(...)` vì giá trị truyền vào là kiểu `Object`. Do đó, hãy dùng `when(...)` cho mock đơn giản khi an toàn, dùng `doReturn(...)` cho spy hoặc restubbing cần tránh đánh giá method thật, và giữ giá trị stub đúng kiểu trả về.

## 6. Spy không đồng nghĩa với “gọi ủy quyền trên object gốc”

Một điều dễ nhầm: `spy(existingObject)` không phải lời hứa rằng mọi method sẽ **delegate trực tiếp tới chính instance `existingObject`**. Với cách tạo spy thông thường, Mockito tạo một đối tượng spy với **trạng thái được sao chép** từ object được truyền vào, chứ không chỉ giữ một wrapper gọi ủy quyền sang object gốc.

Ví dụ minh họa:

```java
List<String> original = new ArrayList<>();
original.add("old");

List<String> spyList = spy(original);
spyList.add("new");

assertEquals(List.of("old"), original);
assertEquals(List.of("old", "new"), spyList);

verify(spyList).add("new");
```

Tương tác được ghi nhận trên **`spyList`**, không phải `original`. Nếu code sản phẩm vẫn giữ tham chiếu tới `original` trong khi test verify `spyList`, test có thể quan sát nhầm object.

**Đừng hiểu “copy” là deep copy.** Những field chứa tham chiếu tới object mutable khác có thể vẫn trỏ tới các object cùng chia sẻ state. Khi lớp legacy có cache, socket, file handle hoặc collection lồng nhau, việc sao chép trạng thái không làm tài nguyên đó trở nên an toàn hoặc độc lập.

Giải pháp ưu tiên là **chỉ truyền spy cho SUT/caller đang thực sự dùng nó**, và tránh tiếp tục tác động lên object gốc theo giả định rằng cả hai đồng bộ trạng thái. Với tài nguyên ngoài hoặc đồ thị đối tượng phức tạp, thiết kế cổng phụ thuộc rõ ràng sẽ đáng tin hơn.

## 7. Giới hạn kỹ thuật: constructor, private, static, final và self-call

Spy có thể dùng được trong nhiều tình huống, nhưng không phải công cụ “thay mọi lời gọi Java”.

| Đặc điểm code legacy | Điều cần hiểu | Hướng xử lý ưu tiên |
| --- | --- | --- |
| **Constructor tự kết nối DB hoặc ghi file** | `new LegacyClass(...)` chạy constructor trước khi `spy(...)` tồn tại. | Tách khởi tạo tài nguyên hoặc inject adapter; đừng trông chờ stub đến sau sẽ ngăn constructor. |
| **Method `private`** | Mockito không cho stub/verify trực tiếp private method theo API thông thường. | Tách logic hoặc phụ thuộc ra một collaborator có thể inject. |
| **Method `static` / singleton toàn cục** | Instance spy không tự chặn static call hoặc thay global singleton. | Bọc qua adapter; static mocking có phạm vi chỉ nên là phương án legacy hẹp. |
| **Method `final` hoặc class `final`** | Khả năng mock/spy tùy mock maker và cấu hình Mockito; không giả định mọi môi trường giống nhau. | Đổi ranh giới thiết kế trước; chỉ dùng tính năng chuyên biệt khi có lý do rõ. |
| **Object đã bị dùng từ tham chiếu khác** | Spy không tự thay mọi tham chiếu đang trỏ tới object gốc. | Inject đúng instance hoặc thay dependency tại điểm tạo. |
| **Method thật tự gọi method khác trên cùng `this`** | Có thể được Mockito chặn nếu là lời gọi ảo tới method có thể mock; các trường hợp private/static/final và implementation phức tạp có giới hạn. | Đừng phụ thuộc quá sâu vào interception nội bộ; trích xuất collaborator. |
| **Hệ thống dùng thread khác** | Spy không đồng bộ hóa state, không tạo `happens-before`. | Chờ completion có xác định và cô lập state/thread. |
| **Code dùng native I/O, framework proxy hoặc reflective access** | Các lớp chồng proxy và tài nguyên thật có thể làm spy hành xử khó dự đoán. | Test ở tầng phù hợp hoặc tạo seam chuyên dụng. |

### Cân nhắc nếu dùng `CALLS_REAL_METHODS`

Một partial mock khác có thể được tạo bằng:

```java
LegacyBillingService partial =
        mock(LegacyBillingService.class, CALLS_REAL_METHODS);
```

Cách này không tương đương với việc gọi `new LegacyBillingService(payment)` rồi `spy(...)`. Đối tượng mock có thể không được khởi tạo bằng constructor nghiệp vụ thông thường; những method thật trông chờ field đã được gán có thể gặp `null` hoặc state không hợp lệ.

Trong `LegacyBillingService` của ví dụ, `bill(...)` dùng field `payment`. Nếu field đó chưa được khởi tạo, gọi method thật trên mock dạng `CALLS_REAL_METHODS` có thể gây `NullPointerException`. Đừng dùng API này như cách né constructor có trách nhiệm khởi tạo object. Cách an toàn hơn thường là **khởi tạo thật với phụ thuộc giả có kiểm soát**, hoặc tốt hơn, **thiết kế lại điểm inject phụ thuộc**.

### Về static/constructor mocking

Mockito có những công cụ như `MockedStatic` và `MockedConstruction` trong các cấu hình hỗ trợ; chúng **khác** với spy instance và có phạm vi đặc biệt. Nếu buộc dùng trong test legacy, nên đóng đúng phạm vi bằng `try-with-resources`, không để mock tĩnh lan sang test khác, và không coi đó là giải pháp kiến trúc lâu dài. Bài này không yêu cầu mở rộng sang mock mọi lời gọi static/constructor; mục tiêu chính vẫn là **giới hạn partial mock và tiến tới DI**.

## 8. Khi nào partial mock thật sự có thể chấp nhận?

Không phải lúc nào đội ngũ cũng có quyền sửa code sản phẩm trước khi thêm test. Partial mock là **một thỏa hiệp có kiểm soát** khi hội đủ phần lớn các điều kiện:

1. **Có hành vi nghiệp vụ thật cần khóa lại bằng characterization test** trước khi refactor.
2. **Một phụ thuộc khó tách** nằm sau method có thể thay thế an toàn, còn phần logic quan trọng vẫn thực thi thật.
3. **Constructor của đối tượng an toàn** trong môi trường test; không tạo side effect trước khi spy.
4. **Số điểm bị stub rất ít và có trách nhiệm rõ ràng**, ví dụ một method “đọc giá từ hệ thống legacy”.
5. **Không có cơ chế DI khả thi ngay** mà không phải sửa diện rộng hoặc phá tương thích.
6. **Có kế hoạch giảm dần việc spy SUT**, thay bằng một interface/adapter tại đúng ranh giới.

Nếu một test phải stub năm helper liên quan nội bộ rồi `verify` toàn bộ trình tự gọi, nó không còn đang kiểm thử hành vi độc lập. Test có thể chỉ đang **mô phỏng thuật toán của SUT bằng Mockito**, khiến refactor vô hại cũng gây thất bại.

### Mẫu nhận biết nhanh

| Tình huống | Ưu tiên |
| --- | --- |
| Một method legacy đọc DB, phần tính toán còn lại độc lập và constructor an toàn. | Spy với `doReturn` là giải pháp tạm thời có thể chấp nhận. |
| Cổng ngoài đã là interface truyền qua constructor. | Dùng mock/stub cho interface; không spy SUT. |
| Dữ liệu phụ thuộc gồm nhiều lần đọc/ghi và cần quan sát state. | Dùng fake trong bộ nhớ cho interface thích hợp. |
| Muốn kiểm tra `private calculateTotal` chạy bao nhiêu lần. | Tránh spy để verify helper; assert tổng tiền của method công khai. |
| Constructor mở network ngay khi tạo object. | Không thể ngăn bằng `doReturn` sau `spy(new ...)`; cần seam hoặc tầng test khác. |
| Muốn giả lập một lỗi từ cổng thanh toán. | Mock cổng + `doThrow` hoặc `thenThrow` phù hợp. |
| Cần xác minh tính chính xác của JDBC transaction. | Integration test với hệ thống phù hợp, không dựa vào spy. |

## 9. Hướng refactor: đưa phụ thuộc legacy ra ngoài SUT

Giả sử ta có quyền thay đổi một phần code. Thay vì để `LegacyBillingService` tự lấy giá qua method nội bộ, tạo một cổng:

```java
interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}
```

Đưa cách truy cập hệ thống cũ vào adapter thực:

```java
final class LegacyPriceCatalogAdapter implements PriceCatalog {
    private final LegacyPriceClient client;

    LegacyPriceCatalogAdapter(LegacyPriceClient client) {
        this.client = client;
    }

    @Override
    public BigDecimal unitPrice(String sku) {
        return client.lookupPrice(sku);
    }
}
```

Ở đây `LegacyPriceClient` là kiểu bên hạ tầng minh họa, có phương thức `BigDecimal lookupPrice(String)`; phần khởi tạo kết nối, transaction và xử lý ngoại lệ cụ thể phụ thuộc ứng dụng thật. Ý tưởng quan trọng là **đưa logic truy cập hạ tầng vào adapter**, không nhân bản nó trong fake.

SUT sau refactor chỉ dùng các cổng inject:

```java
final class BillingService {
    private final PriceCatalog catalog;
    private final PaymentPort payment;

    BillingService(PriceCatalog catalog, PaymentPort payment) {
        this.catalog = catalog;
        this.payment = payment;
    }

    BillReceipt bill(String orderId, String sku, int quantity) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("invalid order");
        }

        BigDecimal unitPrice = catalog.unitPrice(sku);
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalStateException("invalid catalog price");
        }

        BigDecimal total =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
        payment.charge(new PaymentCommand(orderId, sku, total));
        return new BillReceipt(orderId, total);
    }
}
```

`PaymentPort`, `PaymentCommand` và `BillReceipt` mang cùng ý nghĩa và chữ ký như ví dụ hoàn chỉnh ở mục 4. Khi chuyển vào code sản phẩm thực, chúng cần được khai báo trong package thích hợp. `BillingService` không chứa method truy cập DB để test phải thay riêng; constructor xác định rõ phụ thuộc.

Test trở nên ngắn hơn:

```java
@ExtendWith(MockitoExtension.class)
class BillingServiceTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentPort payment;

    @Test
    void tinh_tien_dung_va_gui_lenh_thanh_toan() {
        BillingService sut = new BillingService(catalog, payment);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        BillReceipt receipt = sut.bill("ORD-51", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), receipt.amount());
        verify(payment).charge(
                new PaymentCommand(
                        "ORD-51", "BOOK", new BigDecimal("250.00")));
    }
}
```

Nhờ `PaymentCommand` là `record`, verification cuối có thể so sánh theo equality của các trường. Không cần `ArgumentCaptor` nếu một expected object đã biểu diễn đủ hợp đồng. Với DTO có nhiều thuộc tính hoặc `equals` không phù hợp, có thể dùng captor thay thế.

**Lợi ích lớn nhất:** giờ test phụ thuộc vào **hợp đồng `PriceCatalog`**, không phụ thuộc tên method nội bộ `queryLegacyPrice`. Khi refactor cách đọc giá, test hành vi của `BillingService` vẫn hợp lệ.

### Các bước chuyển tiếp thực tế

1. **Ghi nhận hành vi hiện tại** bằng một số characterization test chọn lọc, có thể cần spy tạm thời.
2. **Xác định ranh giới tài nguyên ngoài**: DB, HTTP, đồng hồ, filesystem, singleton.
3. **Trích xuất một interface nhỏ** mô tả chính nhu cầu của SUT, không đưa toàn bộ API hạ tầng vào interface.
4. **Bọc triển khai legacy bằng adapter**; giữ chính sách retry/exception và I/O phù hợp trong adapter.
5. **Chuyển SUT sang constructor injection** cho adapter hoặc interface.
6. **Thay spy SUT bằng object thật với mock/fake của interface** trong unit test.
7. **Kiểm tra adapter riêng** ở integration/contract test khi cần, thay vì bắt unit test mô phỏng DB thật.
8. **Xóa stubbing vào method nội bộ** sau khi seam đã ổn định, giảm coupling với implementation.

Đừng vừa refactor kiến trúc diện rộng vừa đồng thời thay đổi mọi quy tắc nghiệp vụ mà không có test bảo vệ: làm từng bước nhỏ sẽ giúp xác định lỗi dễ hơn.

## 10. Đừng mock đúng phần hành vi đang muốn kiểm thử

Đây là lỗi logic thường gặp nhất của partial mock:

```java
LegacyBillingService sut = spy(new LegacyBillingService(payment));

// SAI về mục tiêu test nếu muốn kiểm tra phép tính:
// doReturn(new BillReceipt("ORD-41", new BigDecimal("250.00")))
//         .when(sut).bill("ORD-41", "BOOK", 2);

// Assert trên kết quả này chỉ xác nhận giá trị DO TEST đặt ra.
```

Nếu `bill` bị stub, phép tính thật không chạy. Dòng `assertEquals(250.00, sut.bill(...).amount())` có thể pass ngay cả khi code tính tiền thật bị sửa thành sai.

**Chỉ stub việc không thể đưa vào test một cách an toàn**, chẳng hạn một nguồn dữ liệu hoặc cổng hiệu ứng; đừng stub chức năng cần chứng minh.

Một biểu hiện tinh vi hơn:

```java
// Nếu test muốn kiểm tra thuật toán calculateTotal(...)
// thì không nên stub chính calculateTotal(...) rồi chỉ verify bill(...).
```

Phân biệt giữa **logic nghiệp vụ** và **phụ thuộc hạ tầng** dựa trên trách nhiệm, không dựa vào việc method nằm trong cùng class hay không. Khi method nằm chung class vì thiết kế cũ, đó là lý do cần tách seam, không phải lý do để mọi method đều có thể bị mock.

## 11. `verify` trên spy và nguy cơ test giòn

Spy hỗ trợ ghi nhận invocation, ví dụ:

```java
verify(sut).queryLegacyPrice("BOOK");
```

Dòng này có thể hợp lệ, nhưng đặt câu hỏi:

- Yêu cầu nghiệp vụ có đòi phải gọi **đúng method tên `queryLegacyPrice`** hay chỉ cần tổng tiền đúng?
- Nếu chuyển phần tra giá qua cache hoặc adapter mà tổng tiền không đổi, test có nên thất bại không?
- Nếu method được gọi hai lần thay vì một lần nhưng không có hiệu ứng ngoài đáng kể, số lần gọi có phải hợp đồng không?

Trong phần lớn unit test tính tiền, **assert tổng tiền** và **verify lệnh charge** có ý nghĩa hơn việc verify helper nội bộ. Chỉ dùng `verify(sut)` cho một helper nếu đó là **characterization test có chủ đích** về hành vi legacy cần khóa tạm thời, và ghi rõ vì sao.

Với nhánh lỗi, việc chứng minh **không đụng đến DB** vẫn quan trọng. Nhưng cách tốt hơn sau khi tách adapter là:

```java
verifyNoInteractions(catalog);
verifyNoInteractions(payment);
```

Trong đó `catalog` là mock `PriceCatalog` đã inject. Test không cần biết cổng được gọi từ helper hay bằng cấu trúc code nào.

### Đừng lạm dụng `verifyNoMoreInteractions`

`verifyNoMoreInteractions(spy)` yêu cầu mọi interaction còn lại trên spy đã được verify và có thể khóa chặt nhiều lời gọi nội bộ hợp lệ. Thêm API này sau mọi test để “kiểm tra kỹ” thường phản tác dụng. Tương tự, `InOrder` chỉ nên dùng khi **thứ tự một số hiệu ứng** là hợp đồng, không phải để ghi lại từng dòng thuật toán legacy.

## 12. Test double nào phù hợp cho từng phụ thuộc?

Giả sử `LegacyBillingService` cần đọc giá, cập nhật đơn và phát sự kiện. Có thể kết hợp:

| Phụ thuộc | Test double phù hợp | Điều test nên kiểm tra |
| --- | --- | --- |
| Danh mục giá theo SKU | Stub/mock trả giá; fake dạng `Map` nếu có state đơn giản. | Tổng tiền do SUT tính đúng. |
| Repository đọc/ghi đơn | Fake trong bộ nhớ nếu cần quan sát trạng thái. | Trạng thái cuối sau thao tác. |
| Cổng thanh toán | Mockito mock. | Lệnh thu tiền đúng amount, không bị gọi trong nhánh lỗi. |
| Cổng thông báo | Mockito mock. | Chỉ gửi ở nhánh yêu cầu, nội dung chính xác. |
| Đồng hồ hệ thống | `Clock` cố định inject vào SUT. | Kết quả không phụ thuộc thời gian thực. |
| Helper I/O legacy chưa tách | Spy SUT với **một stub thật sự cần thiết**, tạm thời. | Phần logic thật vẫn chạy; ghi rõ hướng thay thế. |

Khi cần kiểm tra request tạo ra từ SUT, dùng `ArgumentCaptor` hoặc `argThat(...)`. Khi cần phản hồi phụ thuộc tính động theo đối số, một `Answer` ngắn có thể hợp lý. Khi `Answer` bắt đầu chứa `Map`, bộ đếm và logic nhiều phương thức, hãy cân nhắc fake tường minh thay vì mở rộng bộ stubbing.

**Spy không thay thế tất cả công cụ trên.** Nó là cơ chế pha trộn real/mock cho một object cụ thể, với mức độ rủi ro cao hơn khi object đó vốn có tác dụng phụ ngoài.

## 13. Các loại rủi ro thường bị che bởi partial mock

### 13.1. Hành vi khởi tạo đã xảy ra trước khi stub

```java
// Constructor đã chạy trước spy:
LegacyBillingService real = new LegacyBillingService(payment);
LegacyBillingService wrapped = spy(real);
```

Nếu constructor gọi mạng, việc tạo `wrapped` không thể đảo ngược tác dụng phụ. Hãy thay constructor hoặc điểm khởi tạo, thay vì cố stub sau đó.

### 13.2. Tài nguyên thật vẫn được giữ trong field

`spy(real)` có thể chứa field tham chiếu tới `DataSource`, `Socket`, `Path` hoặc singleton thật. Dù đã stub một method, method khác chưa stub vẫn có thể dùng các field đó. Không coi spy là sandbox bảo mật hay sandbox I/O.

### 13.3. Gọi sai tham chiếu object

Nếu SUT hoặc caller vẫn dùng `real` trong khi test theo dõi `wrapped`, `verify(wrapped)` có thể không nhìn thấy lời gọi. Kiểm tra đúng đối tượng mà code thực sự sử dụng; constructor injection giúp điều này dễ hơn.

### 13.4. Có state global hoặc test chạy song song

Một static cache, timezone mặc định, system property hoặc singleton có thể làm test không độc lập. Spy không xóa state global. Dùng fixture riêng, clock inject, phạm vi mock đóng đúng cách; những thay đổi process-wide cần quản lý riêng và không chạy song song vô tội vạ.

### 13.5. Bỏ qua lỗi của hạ tầng thật

Một stub `doReturn(125.00)` không chứng minh DB thật có trả `BigDecimal` hợp lệ, xử lý timeout đúng hoặc transaction không bị lặp. Unit test trên spy chỉ kiểm thử phần logic đã chạy thật. Adapter và hạ tầng cần test riêng ở tầng phù hợp.

### 13.6. Đánh đồng spy với tích hợp thành công

Nếu một test dùng `spy` nhưng mọi lời gọi tới network đều bị stub, test đó **không phải integration test**. Không nên dùng số lượng class thật trong test để xác định độ phủ tích hợp. Ranh giới thật sự được thực thi mới là điều quan trọng.

## 14. Khi nào nên bỏ spy ngay thay vì dùng tạm?

Hãy ưu tiên sửa thiết kế trước nếu gặp một trong các tín hiệu:

- Constructor hoặc static initializer **luôn tạo tác dụng phụ** và không có cách khởi tạo an toàn.
- Phải stub phần lớn phương thức của SUT để test chạy được.
- Test cần truy cập `private` internals hoặc reflection để đổi state.
- Test liên tục thất bại khi thay helper nhưng đầu ra nghiệp vụ không đổi.
- Nhiều test dùng chung một spy mutable hoặc phải `reset(...)` để qua test tiếp theo.
- Không thể mô tả chính xác những lời gọi nào vẫn chạy thật.
- Cần bảo đảm concurrency, transaction hoặc network behavior mà spy không thể thay thế.

Trong các trường hợp ấy, đầu tư tạo seam hoặc test ở tầng cao hơn thường có giá trị hơn việc mở rộng partial mock.

## 15. Checklist khi buộc phải viết test legacy bằng spy

1. **Xác định SUT và hành vi công khai** cần kiểm thử, ví dụ `bill(...)` tính tổng tiền và yêu cầu charge đúng.
2. **Liệt kê tác dụng phụ tiềm ẩn** từ constructor, field initializer, method thật, static call và singleton.
3. **Đảm bảo khởi tạo an toàn:** không gọi network hoặc ghi file chỉ để tạo spy.
4. **Chỉ stub một số method hạ tầng thực sự không thể tách**; không stub logic nghiệp vụ đang cần kiểm tra.
5. **Dùng `doReturn`, `doThrow`, `doNothing` hoặc `doAnswer` phù hợp** khi muốn tránh gọi method thật trong lúc setup.
6. **Không giả định mọi method đều intercept được**, đặc biệt là private/static/final hoặc code dùng proxy đặc biệt.
7. **Thực thi SUT qua API công khai**, không chỉ gọi mock rồi chứng minh Mockito trả giá trị đã setup.
8. **Assert kết quả, trạng thái hoặc ngoại lệ trước**, sau đó verify tác dụng phụ quan trọng ở ranh giới.
9. **Tránh verify helper nội bộ và toàn bộ trình tự thực thi**, trừ khi có yêu cầu rõ hoặc characterization test tạm thời.
10. **Tạo spy/mock mới cho từng test**, không chia sẻ state, không dùng `reset` để giấu lỗi.
11. **Ghi nhận giới hạn kiểm thử:** những gì đã được stub không được kiểm chứng bằng code thật.
12. **Đề xuất đường rút:** trích xuất interface và adapter, chuyển sang constructor injection rồi bỏ spy của SUT.

## 16. Câu hỏi tự kiểm tra

**1. Vì sao `when(spy.queryLegacyPrice("BOOK")).thenReturn(...)` có thể thất bại ngay ở phần Arrange?**  
Vì `spy.queryLegacyPrice(...)` được đánh giá trong lúc dựng biểu thức `when`; method thật có thể chạy và ném lỗi hoặc I/O. Dùng `doReturn(value).when(spy).queryLegacyPrice("BOOK")` khi cần tránh thực thi lúc stub.

**2. Một spy của SUT đã stub `bill(...)`, rồi test assert giá trị do chính stub trả. Test đó có chứng minh logic tính tiền không?**  
Không. SUT không chạy phần nghiệp vụ cần kiểm tra, nên assertion chỉ xác nhận phản hồi do test tự đặt.

**3. Tạo spy sau khi constructor đã mở kết nối mạng có ngăn được kết nối đó không?**  
Không. Constructor đã chạy trước `spy(...)`. Cần refactor điểm khởi tạo hoặc test ở tầng thích hợp.

**4. Gọi `spy(original)` rồi sửa spy, có thể mặc định coi `original` nhận mọi thay đổi không?**  
Không. Spy thông thường không bảo đảm delegate trực tiếp lên object gốc; trạng thái spy có thể được sao chép, các reference lồng nhau có thể chia sẻ. Phải dùng đúng instance.

**5. Nếu mục tiêu là kiểm tra tổng tiền, nên verify `queryLegacyPrice` được gọi đúng một lần hay assert tổng tiền từ `bill(...)`?**  
Ưu tiên assert tổng tiền và hiệu ứng nghiệp vụ. Số lần gọi helper nội bộ chỉ nên kiểm tra khi nó là yêu cầu rõ ràng hoặc characterization test có giới hạn.

**6. `mock(LegacyBillingService.class, CALLS_REAL_METHODS)` có tương đương `spy(new LegacyBillingService(payment))` không?**  
Không. Một partial mock dùng `CALLS_REAL_METHODS` có thể chưa được khởi tạo field bằng constructor nghiệp vụ như object thật, khiến method thật chạy với state không hợp lệ.

**7. Nếu method helper là `private` hoặc static, spy instance có thay nó trực tiếp bằng `doReturn` thông thường được không?**  
Không theo cơ chế stubbing instance thông thường cho private/static. Cần tạo seam thích hợp; các kỹ thuật chuyên biệt khác có giới hạn và không thay thế refactor.

**8. Khi nào spy legacy có thể chấp nhận tạm thời?**  
Khi constructor an toàn, phần logic quan trọng chạy thật, chỉ một hoặc rất ít lời gọi hạ tầng cần chặn và có kế hoạch chuyển sang DI/adapter.

**9. Sau khi tách `PriceCatalog` ra khỏi `LegacyBillingService`, test nên thay đổi ra sao?**  
Tạo `BillingService` thật bằng constructor injection với `PriceCatalog` mock/fake và `PaymentPort` mock. Stub catalog, gọi SUT và assert kết quả; không cần spy SUT.

**10. Dùng spy và stub toàn bộ truy cập DB có chứng minh transaction thật đúng không?**  
Không. Test chỉ chứng minh phần code thật đã thực thi trong môi trường giả lập. Transaction, SQL và lỗi kết nối cần integration/contract test phù hợp.

**Kết luận:** Spy và partial mock có thể giúp **kiểm thử và cải tạo mã nguồn Java cũ từng bước**, nhưng chỉ an toàn khi giới hạn rõ phương thức bị thay, hiểu tác dụng phụ của method thật và giữ SUT chạy logic cần kiểm chứng. Ưu tiên `doReturn`/`doThrow` để không gọi helper thật trong lúc setup, không khóa test vào mọi tương tác nội bộ, và coi mỗi partial mock legacy là một **món nợ kỹ thuật có lộ trình chuyển sang dependency injection, adapter, stub/fake và mock ở đúng ranh giới**.
