# `PotentialStubbingProblem` và tham số không khớp kỳ vọng

> **Vòng đời và độ nghiêm ngặt — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, Mockito không chỉ tạo mock và cung cấp phản hồi bằng `when(...).thenReturn(...)`. Khi bật **strict stubbing**, Mockito còn giúp phát hiện những tình huống test đã khai báo một hành vi, nhưng code cần kiểm thử lại gọi **cùng một phương thức với đối số khác**. Một lỗi tiêu biểu là `org.mockito.exceptions.misusing.PotentialStubbingProblem`. Bài này hướng dẫn hiểu lỗi, xác định nguyên nhân từ dữ liệu thật của SUT, phân biệt với stub không được sử dụng, điều chỉnh matcher hoặc cách stubbing đúng ý định, và biết khi nào có thể nới strictness một cách có kiểm soát. Mục tiêu là test diễn đạt đúng hợp đồng nghiệp vụ, không chỉ tìm cách làm lỗi biến mất.

## 1. Bài toán thực tế: stub một giá trị, SUT gọi giá trị khác

Giả sử `CheckoutQuoteService` phải chuẩn hóa hạng khách hàng trước khi tra tỷ lệ giảm giá:

```java
String normalizedTier =
        tier.strip().toUpperCase(Locale.ROOT);

BigDecimal rate = discountRules.rateFor(normalizedTier, sku);
```

Trong unit test, ta stub:

```java
when(discountRules.rateFor("vip", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

Nhưng khi SUT thực thi, nó gọi:

```java
discountRules.rateFor("VIP", "BOOK");
```

**`"vip"` khác `"VIP"`.** Stub không khớp lời gọi thật. Ở cấu hình strict stubbing và trong tình huống Mockito nhận diện được đây là lời gọi của mã đang kiểm thử, Mockito có thể báo `PotentialStubbingProblem` **ngay khi xảy ra lời gọi sai khác**, thay vì lặng lẽ trả giá trị mặc định.

Thông điệp quan trọng không phải là “hãy dùng `anyString()` để test qua”, mà là:

> **Test kỳ vọng gọi `"vip"` hay SUT phải gọi `"VIP"`? Đâu mới là hợp đồng đúng?**

Nếu việc chuẩn hóa uppercase là yêu cầu, phải sửa **stub** thành `"VIP"`. Nếu SUT không được phép chuẩn hóa, cần sửa **logic SUT**. Nếu cả hai dạng đều hợp lệ theo thiết kế, test phải mô tả điều kiện phù hợp mà không che mất những trường hợp sai.

## 2. Strict stubbing nằm ở đâu trong vòng đời một test Mockito?

Một test điển hình có bốn giai đoạn:

```mermaid
flowchart TD
    A[JUnit tạo test instance và mock] --> B[Arrange: khai báo stubbing]
    B --> C[Act: SUT gọi mock]
    C --> D{Có stub của cùng method nhưng đối số lệch?}
    D -->|Có, được nhận diện| E[PotentialStubbingProblem sớm]
    D -->|Không| F[Assert kết quả và Verify]
    F --> G[Kết thúc test / Mockito kiểm tra stub thừa]
    G --> H{Stub không được dùng?}
    H -->|Có, thuộc strict validation| I[UnnecessaryStubbingException]
    H -->|Không| J[Test hoàn tất]
```

**Ở thời điểm khai báo stub**, Mockito ghi lại các điều kiện khớp và câu trả lời dự kiến. **Ở thời điểm SUT gọi mock**, Mockito tìm một stubbing khớp. Với strictness nghiêm ngặt, nếu gặp một lời gọi cùng phương thức nhưng khác đối số so với stub đã có, nó có thể coi đó là dấu hiệu test hoặc code sai. **Ở cuối vòng đời test**, Mockito cũng có thể kiểm tra liệu có stubbing không được dùng.

Khi dùng JUnit 5:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {
    @Mock DiscountRules rules;
}
```

`MockitoExtension` quản lý mock và phiên kiểm tra strictness cho từng test. Ở các phiên bản Mockito hiện đại, extension mặc định sử dụng `Strictness.STRICT_STUBS`. Test không cần gọi `Mockito.validateMockitoUsage()` hoặc `Mockito.reset(...)` sau mỗi ca để kích hoạt các kiểm tra này.

Có thể ghi rõ chính sách khi cần:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutQuoteServiceTest {
    @Mock DiscountRules rules;
}
```

Các import tương ứng: `org.mockito.junit.jupiter.MockitoExtension`, `org.mockito.junit.jupiter.MockitoSettings`, `org.mockito.quality.Strictness`, `org.mockito.Mock` và `org.junit.jupiter.api.extension.ExtendWith`.

### Ba trạng thái cần tách bạch

| Tình huống | Điều đã xảy ra | Dấu hiệu thường gặp |
| --- | --- | --- |
| Stub đúng và được dùng | Invocation của SUT khớp method + đối số được stub. | Test nhận phản hồi dự kiến, không có vấn đề strictness liên quan stub đó. |
| Stub cho cùng method nhưng đối số không khớp | SUT gọi một biến thể khác với điều test đã khai báo. | Có thể nhận `PotentialStubbingProblem` sớm. |
| Stub không được dùng | Test tạo stub mà SUT không gọi khớp. | Có thể nhận `UnnecessaryStubbingException` khi phiên kiểm tra kết thúc. |

Hai loại lỗi có thể cùng xuất phát từ một stub lệch đối số, nhưng **xuất hiện ở những giai đoạn và theo những quy tắc phát hiện khác nhau**. Không nên coi chúng là hai tên gọi cho cùng một ngoại lệ.

## 3. `PotentialStubbingProblem` thực sự nói gì?

`PotentialStubbingProblem` được Mockito dùng để cảnh báo **strict stubbing argument mismatch**: một invocation được thực hiện với đối số khác so với những stubbing Mockito thấy trên cùng phương thức.

Mẫu thông báo lỗi thường có ý tương tự:

```text
org.mockito.exceptions.misusing.PotentialStubbingProblem:
Strict stubbing argument mismatch. Please check:
 - this invocation of 'rateFor' method:
     discountRules.rateFor("VIP", "BOOK");
 - has following stubbing(s) with different arguments:
     discountRules.rateFor("vip", "BOOK");
```

Đây là **trích mẫu minh họa**, không phải thông điệp cam kết giống từng ký tự ở mọi phiên bản Mockito. Tùy phiên bản và lời gọi, Mockito có thể gợi ý xử lý bằng `doReturn`/`willReturn` hoặc dùng lenient cho các trường hợp có chủ đích.

### Quy trình đọc stack trace

1. **Xem invocation thực tế**: method nào SUT vừa gọi, đối số cụ thể nào đã được truyền?
2. **Xem vị trí khai báo stubbing**: test đang stub cùng method với những đối số gì?
3. **So sánh giá trị, kiểu, `null` và equality**: khác chữ hoa/thường, mã, scale `BigDecimal`, DTO hoặc matcher?
4. **Kiểm tra SUT có đi đúng nhánh không**: nhánh validation, fallback hoặc retry có thể làm dữ liệu khác kỳ vọng.
5. **Kiểm tra nhiều stub cho cùng method**: lần khai báo stub thứ hai có vô tình bị hiểu như invocation không?
6. **Chọn hướng sửa phù hợp với hợp đồng**, thay vì vô hiệu hóa strictness ngay.

Một điểm kỹ thuật quan trọng: phát hiện mismatch dựa trên **heuristic và ngữ cảnh** của Mockito, không phải một bộ chứng minh hình thức cho mọi invocation. Ví dụ Mockito phân biệt lời gọi dùng để khai báo stub trong test với lời gọi chạy trong code đang kiểm thử. Không nên viết unit test chỉ để bắt đúng `PotentialStubbingProblem` trong mọi bố cục lớp hoặc mọi phiên bản; hãy giữ test chính kiểm tra **hành vi nghiệp vụ đúng**.

## 4. Ba nhóm nguyên nhân phổ biến

### 4.1. Test khai báo sai dữ liệu mà SUT được phép dùng

Ví dụ đúng theo hợp đồng:

```java
// SUT chuẩn hóa hạng VIP trước khi gọi dependency.
when(discountRules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

Quote quote = sut.quote(
        "ORD-41", " vip ", "BOOK", new BigDecimal("200.00"));

assertEquals(new BigDecimal("180.00"), quote.total());
verify(discountRules).rateFor("VIP", "BOOK");
```

Ở đây test cố tình truyền `" vip "` để xác nhận **SUT chuẩn hóa về `"VIP"`**. Stub đặt ở ranh giới sau chuẩn hóa nên phải dùng `"VIP"`, không dùng nguyên văn dữ liệu đầu vào.

### 4.2. SUT thực sự gửi tham số sai

Giả sử quy tắc là: loại hàng `BOOK` phải tra đúng `BOOK`. Nếu SUT vô tình gọi:

```java
discountRules.rateFor("VIP", "PEN");
```

trong khi test stub `rateFor("VIP", "BOOK")`, đây có thể là lỗi của **SUT**, không phải lỗi setup. Nếu sửa stub thành `anyString()` chỉ để tránh báo lỗi, test có thể bỏ lọt việc tra giá sai SKU.

**Nguyên tắc:** khi tham số quyết định dữ liệu, quyền truy cập hoặc tác dụng phụ, nên giữ stubbing/verification đủ cụ thể để bảo vệ hợp đồng.

### 4.3. Kỹ thuật khai báo nhiều stub cho cùng phương thức gây nhầm lẫn

Với cú pháp:

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

when(rules.rateFor("REGULAR", "BOOK"))
        .thenReturn(BigDecimal.ZERO);
```

Java phải **gọi `rules.rateFor(...)` để tạo đối số cho `when(...)`**. Khi đã tồn tại một stub cho cùng method, lời gọi dùng để khai báo stub tiếp theo với đối số khác có thể bị Mockito trong một số ngữ cảnh strict stubbing coi là invocation không khớp.

Đây là trường hợp **test chủ ý cần hai stubbing**, không nhất thiết có lỗi nghiệp vụ. Mockito khuyến nghị dùng các cú pháp tránh gọi mock theo cách đó trong bước định nghĩa stub, ví dụ:

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");

doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");
```

Hoặc theo BDDMockito:

```java
willReturn(new BigDecimal("0.10"))
        .given(rules).rateFor("VIP", "BOOK");

willReturn(BigDecimal.ZERO)
        .given(rules).rateFor("REGULAR", "BOOK");
```

Cú pháp `willReturn(...).given(...)` thuộc `org.mockito.BDDMockito` và cũng tránh đánh giá lời gọi mock bên trong `when(...)` khi khai báo. **Không phải mọi lần gọi `when` thứ hai đều chắc chắn phát sinh exception**: behavior phụ thuộc tình huống và cơ chế phân biệt stubbing của Mockito. Tuy nhiên, `doReturn`/`willReturn` là lựa chọn rõ ràng, hữu ích cho tình huống cần khai báo nhiều nhánh khác đối số trên một method.

## 5. Ví dụ hoàn chỉnh: JUnit 5 + Mockito strict stubs

Ví dụ Java 17+ sau tạo **SUT thật** và cô lập đúng một cổng `DiscountRules` bằng Mockito mock. `CheckoutQuoteService` chịu trách nhiệm validation, chuẩn hóa tier và tính tiền. Mockito chỉ điều khiển tỷ lệ được cổng trả về; test không mock phần tính toán đang cần chứng minh.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {

    interface DiscountRules {
        BigDecimal rateFor(String tier, String sku);
    }

    record Quote(String orderId, BigDecimal total) { }

    static final class CheckoutQuoteService {
        private final DiscountRules rules;

        CheckoutQuoteService(DiscountRules rules) {
            this.rules = rules;
        }

        Quote quote(String orderId, String tier,
                    String sku, BigDecimal subtotal) {
            if (orderId == null || orderId.isBlank()
                    || tier == null || tier.isBlank()
                    || sku == null || sku.isBlank()
                    || subtotal == null || subtotal.signum() < 0) {
                throw new IllegalArgumentException("invalid quote");
            }

            String normalizedTier =
                    tier.strip().toUpperCase(Locale.ROOT);

            BigDecimal rate = rules.rateFor(normalizedTier, sku);
            if (rate == null
                    || rate.compareTo(BigDecimal.ZERO) < 0
                    || rate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalStateException("invalid discount");
            }

            BigDecimal total = subtotal
                    .multiply(BigDecimal.ONE.subtract(rate))
                    .setScale(2, RoundingMode.HALF_UP);

            return new Quote(orderId, total);
        }
    }

    @Mock DiscountRules rules;

    private CheckoutQuoteService sut;

    @BeforeEach
    void setUp() {
        // Không stub mặc định ở đây: mỗi test tự thiết lập
        // đúng những phản hồi mà kịch bản của nó sử dụng.
        sut = new CheckoutQuoteService(rules);
    }

    @Test
    void stub_khop_tier_da_chuan_hoa() {
        when(rules.rateFor("VIP", "BOOK"))
                .thenReturn(new BigDecimal("0.10"));

        Quote quote = sut.quote(
                "ORD-41", " vip ", "BOOK",
                new BigDecimal("200.00"));

        assertEquals("ORD-41", quote.orderId());
        assertEquals(new BigDecimal("180.00"), quote.total());
        verify(rules).rateFor("VIP", "BOOK");
    }

    @Test
    void hai_nhanh_stubbing_cung_method_dung_doReturn() {
        doReturn(new BigDecimal("0.10"))
                .when(rules).rateFor("VIP", "BOOK");

        doReturn(BigDecimal.ZERO)
                .when(rules).rateFor("REGULAR", "BOOK");

        Quote vip = sut.quote(
                "ORD-42", "VIP", "BOOK",
                new BigDecimal("100.00"));
        Quote normal = sut.quote(
                "ORD-43", "regular", "BOOK",
                new BigDecimal("100.00"));

        assertEquals(new BigDecimal("90.00"), vip.total());
        assertEquals(new BigDecimal("100.00"), normal.total());

        verify(rules).rateFor("VIP", "BOOK");
        verify(rules).rateFor("REGULAR", "BOOK");
    }

    @Test
    void loi_dau_vao_khong_dung_den_dependency() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote("ORD-44", "VIP", "BOOK",
                        new BigDecimal("-1.00")));

        assertEquals("invalid quote", error.getMessage());
        verifyNoInteractions(rules);
    }

    @Test
    void ti_le_giam_gia_khong_hop_le_duoc_phat_hien() {
        when(rules.rateFor("VIP", "BOOK"))
                .thenReturn(new BigDecimal("1.50"));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("ORD-45", "VIP", "BOOK",
                        new BigDecimal("100.00")));

        assertEquals("invalid discount", error.getMessage());
        verify(rules).rateFor("VIP", "BOOK");
    }
}
```

### Vì sao ví dụ này phù hợp với strict stubbing?

- **Test chuẩn hóa:** stub đúng cặp `("VIP", "BOOK")` mà SUT sẽ gửi, thay vì ép SUT sử dụng nguyên văn `" vip "`.
- **Test hai nhánh:** cả hai stub đều được sử dụng trong cùng test; `doReturn` loại bỏ vấn đề đánh giá lời gọi mock bên trong `when(...)` khi định nghĩa stub thứ hai.
- **Test validation:** không khai báo stub vì SUT phải dừng **trước khi** tra tỷ lệ. Nếu đặt stub chung ở `@BeforeEach`, test này có thể sinh cảnh báo stub thừa.
- **Test tỷ lệ lỗi:** stub được sử dụng để khiến SUT chạy nhánh kiểm tra giá trị bất hợp lệ. Assertion xác nhận chính code SUT ném lỗi phù hợp.

Mỗi test có fixture riêng nhờ `MockitoExtension` với vòng đời JUnit 5 mặc định, không cần `reset(rules)` hoặc `clearInvocations(rules)` trước mỗi ca.

**Lưu ý về kiểm tra mismatch:** vì `CheckoutQuoteService` trong ví dụ được đặt lồng bên trong file test cho dễ đọc, cấu trúc source file khác với dự án thực tế (thường SUT nằm ở `src/main/java`, test ở `src/test/java`). Heuristic của Mockito có xét nguồn/địa điểm invocation khi phân biệt lời gọi test và lời gọi sản phẩm. Vì vậy không nên dùng ví dụ tự chứa này để khẳng định một mismatch cố ý sẽ luôn ném đúng `PotentialStubbingProblem` ở mọi môi trường. Các test **thành công** trên vẫn minh họa cách khai báo đúng.

## 6. Khác nhau giữa tham số “không bằng nhau” và “không khớp matcher”

Mockito có thể xác định stub dựa trên giá trị cụ thể hoặc argument matcher. Những lỗi sau rất dễ bị chẩn đoán nhầm là hỏng strictness.

### 6.1. `eq(...)` dùng equality, không tự so sánh mọi thuộc tính

```java
when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

`eq("VIP")` so sánh giá trị `String`. `"vip"` vẫn khác `"VIP"` vì `String.equals` phân biệt chữ hoa/thường. `eq` không tự chuẩn hóa chữ, bỏ khoảng trắng hoặc đổi locale.

Một DTO tự định nghĩa có thể không override `equals` theo các trường nghiệp vụ; khi đó `eq(new Request(...))` có thể không khớp object khác dù field giống nhau. Nếu equality của DTO không phù hợp, dùng `argThat(...)` với điều kiện rõ, hoặc `ArgumentCaptor` để đọc đối số thực tế trong verification.

### 6.2. `BigDecimal.equals` phân biệt scale

Nếu cổng có method nhận `BigDecimal`:

```java
interface FeeRules {
    BigDecimal feeFor(BigDecimal amount);
}
```

thì:

```java
new BigDecimal("10.0").equals(new BigDecimal("10.00"))
// false: scale khác.
```

Stub:

```java
when(feeRules.feeFor(eq(new BigDecimal("10.0"))))
        .thenReturn(new BigDecimal("1.00"));
```

có thể không khớp nếu SUT gọi `feeFor(new BigDecimal("10.00"))`. Cần xác định hợp đồng:

- Nếu **scale là một phần dữ liệu cần bảo vệ**, giữ matcher chặt và sửa SUT hoặc test cho đúng.
- Nếu chỉ cần **giá trị số học tương đương**, dùng matcher:

```java
when(feeRules.feeFor(argThat(amount ->
        amount != null
        && amount.compareTo(new BigDecimal("10.00")) == 0)))
    .thenReturn(new BigDecimal("1.00"));
```

Không nên đổi mọi matcher thành `any(BigDecimal.class)` nếu test cần phát hiện số tiền sai.

### 6.3. `null` và matcher có kiểu

Các matcher như `anyString()` và `any(SomeType.class)` trong Mockito hiện đại thường **không khớp `null`**. Nếu SUT gọi:

```java
rules.rateFor(null, "BOOK");
```

thì stub dùng `anyString()` cho tier không phải là lời khai báo “chấp nhận cả null”.

Chọn đúng yêu cầu:

```java
// Chỉ cho giá trị String không null:
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));

// Nếu null là kịch bản cần kiểm thử:
when(rules.rateFor(isNull(), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);

// Nếu hợp đồng cho phép cả null hoặc String:
when(rules.rateFor(nullable(String.class), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);
```

Các dòng trên là **những lựa chọn stubbing thay thế**, không phải khuyến nghị đặt cả ba vào cùng một test. Dùng static import `ArgumentMatchers.anyString`, `eq`, `isNull`, `nullable`.

Với SUT ở ví dụ chính, `tier == null` đã bị validation chặn. Do đó test nên xác nhận **không gọi dependency** khi tier null, thay vì stub dependency để chấp nhận đầu vào sai.

### 6.4. Mảng, varargs và kiểu nguyên thủy

Một số nguyên nhân matcher không khớp đến từ chữ ký Java:

- `int` và `Integer` không giống nhau ở khả năng chứa `null` và unboxing.
- `argThat(...)` generic không nên dùng bừa với primitive `int` nếu dẫn tới unbox placeholder `null`; dùng `intThat(...)`.
- `String...` thực chất là `String[]`; matcher từng phần tử khác matcher cho toàn mảng trong Mockito 5.
- Khi muốn so sánh nội dung mảng, `aryEq(expectedArray)` thường diễn đạt rõ hơn kiểm tra cùng reference bằng `same(...)`.
- Nếu SUT gọi một **overload khác**, stub đặt cho overload còn lại không hề áp dụng; Java chọn overload ở compile time.

Những tình huống này có thể hiện ra dưới dạng mismatch, stub không dùng hoặc kết quả mock mặc định, tùy cách gọi thực tế. **Đọc chữ ký method và đối số thực tế trước khi đổi strictness.**

## 7. Đừng giải quyết mismatch bằng matcher quá rộng

Một cách “làm test xanh” thường gặp là đổi:

```java
when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

thành:

```java
when(rules.rateFor(anyString(), anyString()))
        .thenReturn(new BigDecimal("0.10"));
```

Dạng thứ hai có thể hợp lệ nếu **mọi** cặp chuỗi không null thực sự phải nhận cùng một tỷ lệ trong kịch bản. Nhưng nếu hợp đồng là chỉ tier `VIP` và SKU `BOOK` được giảm 10%, matcher quá rộng có thể che lỗi SUT tra nhầm SKU hoặc tier.

### Quy tắc lựa chọn matcher theo ý nghĩa

| Điều test muốn chứng minh | Cách stub phù hợp |
| --- | --- |
| SUT gửi đúng `"VIP"` và `"BOOK"`. | `rateFor("VIP", "BOOK")` hoặc `eq("VIP"), eq("BOOK")`. |
| Chỉ SKU phải chính xác, tier nào cũng nhận một tỷ lệ trong kịch bản. | `rateFor(anyString(), eq("BOOK"))`. |
| Tier thuộc một nhóm hợp lệ. | `rateFor(argThat(t -> t != null && t.startsWith("VIP-")), eq("BOOK"))`. |
| Tỷ lệ khác nhau theo từng tier. | Nhiều stub cụ thể bằng `doReturn`, hoặc `Answer` ngắn có điều kiện rõ. |
| SUT không được gọi dependency khi đầu vào sai. | Không stub; `verifyNoInteractions(rules)` sau khi gọi SUT. |

**Không có một matcher “đúng cho mọi test”.** Hãy để điều kiện stubbing phản ánh mức tự do mà hợp đồng nghiệp vụ cho phép.

## 8. Khi có nhiều nhánh hợp lệ: `doReturn`, `willReturn` hay `Answer`?

Không phải cứ có nhiều giá trị đầu vào là nên chọn `lenient()`. Các cách dưới đây vẫn cho phép giữ strict stubbing.

### 8.1. Hai hoặc vài input cụ thể: `doReturn`

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");
doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");
```

Mỗi stub nói rõ **input và output**, dễ đọc nếu chỉ có vài trường hợp. Trong chế độ strict, mỗi stub phải được sử dụng trong kịch bản thích hợp; nếu một stub bị bỏ qua, strictness có thể báo thừa lúc kết thúc test.

### 8.2. Tổ chức theo BDD: `willReturn`

```java
import static org.mockito.BDDMockito.willReturn;

willReturn(new BigDecimal("0.10"))
        .given(rules).rateFor("VIP", "BOOK");

willReturn(BigDecimal.ZERO)
        .given(rules).rateFor("REGULAR", "BOOK");
```

Lựa chọn này có ý nghĩa tương tự `doReturn`, nhưng dùng ngôn ngữ `given`/`willReturn` quen thuộc với BDD. Không cần trộn nhiều style trong cùng test nếu đội ngũ đã có convention rõ.

### 8.3. Phản hồi là một hàm ngắn của tham số: `thenAnswer`

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenAnswer(invocation -> {
            String tier = invocation.getArgument(0, String.class);
            return "VIP".equals(tier)
                    ? new BigDecimal("0.10")
                    : BigDecimal.ZERO;
        });
```

Dạng này không cần khai báo hai stub riêng. Nó phù hợp khi việc mô phỏng phản hồi theo tier là **trách nhiệm đơn giản của dependency**, không phải thuật toán nghiệp vụ của SUT đang được kiểm tra.

Nếu callback phải duy trì nhiều `Map`, state machine hoặc giải quyết cả logic tính tiền của SUT, cân nhắc **fake** riêng với vai trò rõ ràng. Đừng làm test copy thuật toán cần kiểm thử.

### 8.4. Các lần gọi lặp cùng điều kiện: consecutive stubbing

```java
when(statusClient.poll("job-1"))
        .thenReturn("PENDING", "DONE");
```

Đây là một stub áp dụng cùng điều kiện đối số nhưng trả các giá trị nối tiếp. Nó **khác** hai stub cho cùng method với **hai tập đối số khác nhau**. Đừng sử dụng `thenReturn(a, b)` để thay cho việc phân biệt `VIP` và `REGULAR`: kết quả sẽ phụ thuộc thứ tự lời gọi, không phụ thuộc tier.

## 9. `PotentialStubbingProblem` khác `UnnecessaryStubbingException` như thế nào?

Hai exception là dấu hiệu quan trọng của strictness nhưng không đồng nghĩa.

| Tiêu chí | `PotentialStubbingProblem` | `UnnecessaryStubbingException` |
| --- | --- | --- |
| Tình huống | Có invocation được nhận diện là **khác đối số** so với stubbing cùng method. | Có một hoặc nhiều stubbing **không được sử dụng**. |
| Thời điểm | Thường sớm, tại invocation gây mismatch. | Thường khi Mockito kết thúc phiên kiểm tra test. |
| Câu hỏi chẩn đoán | “SUT đã gọi **đúng giá trị/đúng overload** chưa?” | “Tại sao test tạo stub mà **không có nhánh nào dùng**?” |
| Hướng sửa thường gặp | Sửa đối số, matcher, SUT hoặc cú pháp stubbing nhiều nhánh. | Bỏ stub không cần, chuyển vào đúng test, điều chỉnh dữ liệu nhánh. |
| Có nên mặc định dùng `lenient`? | Không. | Không. |

Ví dụ stub thừa:

```java
@BeforeEach
void setUp() {
    when(rules.rateFor("VIP", "BOOK"))
            .thenReturn(new BigDecimal("0.10"));
}

@Test
void invalidInput() {
    // SUT dừng trước khi gọi rules.
    assertThrows(IllegalArgumentException.class,
            () -> sut.quote("ORD-99", "VIP", "BOOK",
                    new BigDecimal("-1.00")));
}
```

Stub trong `@BeforeEach` **không được dùng** ở kịch bản validation này. Với strict stubbing, test có thể bị đánh dấu có stubbing thừa. Lựa chọn ưu tiên: **không stub trong setup nếu không phải test nào cũng cần**, và chỉ stub trong những test cần phản hồi.

Ngoài ra, nếu một test chỉ dùng `Mockito.mock(...)` thủ công mà không có Mockito session/extension quản lý strictness, những kiểm tra này có thể không hoạt động như khi dùng `MockitoExtension`. Khi chẩn đoán test “sao không báo lỗi?”, hãy xem **cách mock được khởi tạo và strictness của phiên kiểm tra**, không chỉ nhìn một dòng stubbing.

## 10. `STRICT_STUBS`, `WARN` và `LENIENT`

Mockito cung cấp các mức strictness khác nhau; hiệu lực cụ thể phụ thuộc cách thiết lập phiên kiểm tra và phiên bản Mockito:

| `Strictness` | Ý nghĩa thực tiễn | Khi nào cân nhắc |
| --- | --- | --- |
| `STRICT_STUBS` | Phát hiện sớm khả năng mismatch và stub không dùng; ưu tiên test sạch, ít cấu hình thừa. | **Mặc định khuyến nghị** với MockitoExtension/JUnit 5 hiện đại. |
| `WARN` | Hướng đến cảnh báo, thường qua console/hint thay vì làm test fail cho một số vấn đề stubbing. | Giai đoạn chuyển tiếp suite cũ cần rà soát dần. |
| `LENIENT` | Nới hoặc bỏ các kiểm tra strict stubbing liên quan. | Trường hợp đặc biệt có chủ đích, nên giới hạn phạm vi. |

Có thể cấu hình ở cấp lớp test:

```java
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class PricingTest {
    @Mock DiscountRules rules;
}
```

Không nên sửa toàn bộ test suite sang `LENIENT` chỉ vì một ca khó viết. Lợi ích của strictness là **bắt lỗi stubbing sai hoặc code gửi nhầm tham số**; vô hiệu hóa diện rộng sẽ loại bỏ một tín hiệu hữu ích.

### Một điều có thể gây hiểu nhầm: stub đã được dùng và `verifyNoMoreInteractions`

Trong chế độ `STRICT_STUBS`, những invocation khớp stubbing có thể được Mockito xem là đã được verify cho mục đích kiểm tra `verifyNoMoreInteractions`. Điều này giảm yêu cầu phải viết `verify` lặp lại cho từng lời gọi dùng để lấy dữ liệu.

Tuy nhiên, **đừng lạm dụng `verifyNoMoreInteractions`** để khóa chặt toàn bộ lời gọi nội bộ. Một thay đổi hợp lệ thêm cache, log hoặc truy vấn có thể làm test giòn. Chỉ verify tương tác khi nó thuộc hợp đồng nghiệp vụ; strict stubbing tự giúp phát hiện nhiều cấu hình test thiếu chính xác.

## 11. Khi nào có thể dùng `lenient()`?

Có những trường hợp stubbing được chuẩn bị có chủ đích nhưng không phải kịch bản nào cũng dùng nó, hoặc một tập test legacy chưa thể tách setup ngay. Mockito hỗ trợ nới kiểm tra **trên từng stub**:

```java
lenient().when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

Ở đây `lenient()` là `Mockito.lenient()`. Stub này được đánh dấu lenient, nên không bị áp dụng một số kiểm tra nghiêm ngặt như **unused stubbing** và **stubbing argument mismatch**. Điều đó có thể hữu ích trong fixture legacy dùng chung, nhưng cũng có thể **che một lỗi thật**.

### Thứ tự ưu tiên trước khi dùng lenient

1. **Xóa stub thừa** nếu test không cần.
2. **Chuyển stub vào chính test cần dùng** thay vì `@BeforeEach` chung.
3. **Sửa tham số** đúng với giá trị mà SUT theo hợp đồng phải gửi.
4. **Sửa matcher** nếu hợp đồng cho phép nhiều giá trị.
5. **Dùng `doReturn` hoặc `willReturn`** khi cần khai báo nhiều stub cùng method.
6. **Chỉ khi vẫn có lý do có thể giải thích**, đánh dấu một stub là `lenient()`.

Có thể có các cơ chế nới rộng hơn, như `@Mock(lenient = true)` hoặc `@MockitoSettings(strictness = Strictness.LENIENT)`, nhưng chúng ảnh hưởng tới **nhiều stubbing hơn** và dễ che sai sót không liên quan. Nếu buộc dùng, nên nêu lý do ngay gần cấu hình và có hướng loại bỏ sau khi sửa fixture.

**Không dùng `lenient()` như lệnh “bỏ qua mọi lỗi Mockito”.** Nó không sửa lỗi biên dịch Java, không làm một matcher khớp đúng hợp đồng, không sửa SUT dùng sai mock, và không biến kết quả trả về mặc định thành dữ liệu hợp lệ.

## 12. Một ca đặc biệt: stub theo nhánh nhưng chỉ chạy một nhánh

Giả sử test tạo cả hai stub:

```java
doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor("VIP", "BOOK");

doReturn(BigDecimal.ZERO)
        .when(rules).rateFor("REGULAR", "BOOK");

Quote actual = sut.quote(
        "ORD-61", "VIP", "BOOK", new BigDecimal("100.00"));
```

SUT chỉ gọi nhánh `VIP`. Stub `REGULAR` không được dùng, nên test có thể thất bại bởi strict validation ở cuối test — **dù không có lời gọi mismatch**.

Cách sửa tốt hơn:

- Nếu test **chỉ kiểm tra VIP**, chỉ khai báo stub VIP.
- Nếu test **muốn kiểm tra cả hai nhánh**, thực thi cả hai và assert độc lập như ví dụ ở mục 5.
- Nếu suite muốn chia thành hai test riêng, mỗi test tự có stubbing phù hợp.

Không đánh dấu cả hai stub là lenient chỉ để giữ một Arrange quá rộng. Càng ít stubbing không liên quan, chẩn đoán test càng dễ.

## 13. Một ca đặc biệt khác: stub bị ghi đè hoặc vùng matcher chồng lấn

Ví dụ:

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenReturn(BigDecimal.ZERO);

when(rules.rateFor(eq("VIP"), eq("BOOK")))
        .thenReturn(new BigDecimal("0.10"));
```

Đây là hai stub cho cùng method với **vùng tham số chồng lấn**. Trong Mockito, nếu có nhiều stubbing khớp, stubbing áp dụng sau có thể che stubbing trước. Khi viết dòng `when(...)` thứ hai, việc gọi mock trong lúc định nghĩa stub cũng có thể gây ra những hành vi ngoài ý muốn ở cấu hình strict.

Nếu cố tình cần fallback tổng quát và một trường hợp đặc biệt, dùng dạng tránh gọi method thật trong lúc setup:

```java
doReturn(BigDecimal.ZERO)
        .when(rules).rateFor(anyString(), eq("BOOK"));

doReturn(new BigDecimal("0.10"))
        .when(rules).rateFor(eq("VIP"), eq("BOOK"));
```

Nhưng vẫn cần hỏi: **có thực sự cần hai stub?** Với kịch bản nhỏ, một `Answer` ngắn có thể biểu đạt quy tắc rõ ràng hơn:

```java
when(rules.rateFor(anyString(), eq("BOOK")))
        .thenAnswer(invocation -> {
            String tier = invocation.getArgument(0, String.class);
            return "VIP".equals(tier)
                    ? new BigDecimal("0.10")
                    : BigDecimal.ZERO;
        });
```

Đừng thiết kế mọi test quanh thứ tự stubbing nếu quy tắc có thể thể hiện bằng dữ liệu test đơn giản hoặc một fake có trách nhiệm rõ. Với strictness, các stub chồng lấn còn làm việc phân biệt **stub nào được dùng**, **stub nào bị che** phức tạp hơn.

## 14. Phân biệt mismatch với các lỗi Mockito khác

Khi test thất bại, hãy đọc **loại exception và thời điểm xảy ra**, không suy ra mọi lỗi đều do `PotentialStubbingProblem`.

| Dấu hiệu | Nguyên nhân cần xét | Hướng khắc phục |
| --- | --- | --- |
| `PotentialStubbingProblem` | Invocation có khả năng dùng đối số khác các stub cùng method. | So sánh đối số thật và stub; xem matcher/overload hoặc cách khai báo nhiều stub. |
| `UnnecessaryStubbingException` | Stub không dùng, thường phát hiện khi kết thúc test. | Xóa/move stub, sửa nhánh Act hoặc fixture. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal hoặc gọi matcher sai ngữ cảnh. | Trong một invocation, tất cả tham số phải dùng matcher nếu đã có một matcher. |
| `Wanted but not invoked` | `verify` yêu cầu một lời gọi không được ghi nhận trên mock ấy. | Kiểm tra SUT có gọi đúng mock, đúng method/nhánh không. |
| `TooManyActualInvocations` | Số lần gọi khớp nhiều hơn số lần verification mong đợi. | Kiểm tra retry, callback, loop hoặc kỳ vọng số lần. |
| `NullPointerException` trong SUT sau lời gọi mock | Mock không có stub khớp, trả `null` mặc định cho reference. | Xem strictness, chữ ký/đối số và stub trước; đừng vội sửa bằng `lenient`. |
| Assertion JUnit thất bại | Kết quả/giá trị nghiệp vụ khác expected. | Kiểm tra code SUT, setup và hợp đồng, không chỉ Mockito. |

`PotentialStubbingProblem` là một **tín hiệu định hướng điều tra**, không phải bằng chứng tuyệt đối rằng SUT sai. Có thể test thiết lập sai, có thể mock bị dùng không đúng, hoặc có dụng ý stubbing hợp lệ cần diễn đạt lại.

## 15. Những bẫy về vòng đời khiến lỗi khó tái hiện

### 15.1. Stub trong `@BeforeEach` cho mọi kịch bản

Một setup “tiện lợi”:

```java
@BeforeEach
void setup() {
    sut = new CheckoutQuoteService(rules);
    when(rules.rateFor("VIP", "BOOK"))
            .thenReturn(new BigDecimal("0.10"));
}
```

có thể gây stub không dùng trong test validation hoặc nhánh `REGULAR`. Khi dùng strict stubbing, hãy để `@BeforeEach` chủ yếu tạo **fixture**, còn dữ liệu và stubbing cho một kịch bản nằm trong chính `@Test`.

### 15.2. Mock dùng chung qua `static` hoặc `@TestInstance(PER_CLASS)` không kiểm soát

Mockito mock có trạng thái: stubbing, invocation history và verification metadata. Dùng `static` mock hoặc chia sẻ test fixture mutable giữa test có thể khiến lần chạy phụ thuộc thứ tự. Với `MockitoExtension` và JUnit 5 mặc định, test thường có instance riêng theo từng method; nên giữ mô hình độc lập đó.

Đừng dùng `reset(mock)` để “làm sạch” lịch sử vì nó có thể xóa luôn bằng chứng của lỗi hoặc cấu hình cần thiết. Nếu thật sự cần nhiều pha trong một test, hãy thiết kế trạng thái và kỳ vọng của từng pha rõ, thay vì reset tùy tiện.

### 15.3. Tương tác xảy ra trước khi test nghĩ mình bắt đầu

Constructor của SUT hoặc một `@BeforeEach` phức tạp có thể gọi mock trước bước Act. Tùy setup, lời gọi đó có thể sử dụng hoặc làm lệch stubbing. Hãy giữ constructor của SUT đơn giản khi có thể và biết **chính xác giai đoạn nào đang gọi dependency**.

### 15.4. Test bất đồng bộ chưa hoàn thành

Nếu SUT gọi mock từ worker thread sau khi JUnit test đã kết thúc, các kiểm tra strictness/verification có thể diễn ra không đúng thời điểm hoặc tạo lỗi chập chờn. Hãy chờ completion bằng `CompletableFuture.join()` hoặc cơ chế đồng bộ có căn cứ, không dùng `Thread.sleep(...)` để đoán. Mockito không tự bảo đảm thread-safety khi nhiều luồng đồng thời sửa cùng mock.

### 15.5. Stub chồng lấn và overwrite

Nếu nhiều helper trong test đều cấu hình cùng method và cùng vùng matcher, stub được dùng có thể không như bạn tưởng. Giữ stubbing gần test, tránh helper chung “cấu hình mọi trường hợp”. Càng ít stub và matcher rộng, càng dễ chẩn đoán chỗ mismatch.

## 16. Một quy trình debug thực tế, không tắt strictness

Giả sử bạn gặp lỗi khi test báo giá.

**Bước 1 — Chép lại invocation thực tế và stubbing.**

```text
SUT gọi:  rateFor("VIP", "BOOK")
Test stub: rateFor("vip", "BOOK")
```

**Bước 2 — Xem code chuẩn hóa.** Nếu `tier.strip().toUpperCase(Locale.ROOT)` là hợp đồng, giá trị đúng của stub là `"VIP"`. Nếu không, cần sửa SUT.

**Bước 3 — Sửa đúng ranh giới.**

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));
```

**Bước 4 — Assert đầu ra nghiệp vụ**, không chỉ xem exception biến mất.

```java
Quote result = sut.quote("ORD-71", " vip ", "BOOK",
        new BigDecimal("200.00"));

assertEquals(new BigDecimal("180.00"), result.total());
```

**Bước 5 — Verify tương tác đúng mức cần thiết**, nếu việc truyền tier đã chuẩn hóa là yêu cầu quan trọng.

```java
verify(rules).rateFor("VIP", "BOOK");
```

**Bước 6 — Kiểm tra stubbing còn thừa hoặc chồng lấn.** Nếu còn stub cho `REGULAR` nhưng test không chạy nhánh đó, hãy xóa hoặc chuyển sang test riêng.

**Bước 7 — Chỉ khi đây là một intentional mismatch có lý do**, cân nhắc `doReturn`/`willReturn`, matcher đúng hợp đồng hoặc lenient hẹp. Ghi rõ lý do thay vì tắt strictness trên cả class.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[PotentialStubbingProblem xuất hiện] --> B[Đọc invocation thật + stub]
    B --> C{SUT truyền đúng theo hợp đồng?}
    C -->|Không| D[Sửa SUT / validation / mapping]
    C -->|Có| E{Stub đã mô tả đúng input?}
    E -->|Không| F[Sửa dữ liệu hoặc matcher của stub]
    E -->|Có| G{Có nhiều khi cùng method?}
    G -->|Có| H[Dùng doReturn / willReturn, xem stub chồng lấn]
    G -->|Không| I{Mismatch cố ý và có giải thích?}
    I -->|Có| J[Cân nhắc lenient trên một stub]
    I -->|Không| K[Kiểm tra overload, null, equality, lifecycle]
    D --> L[Chạy lại hành vi SUT và assert kết quả]
    F --> L
    H --> L
    J --> L
    K --> L
```

## 17. Không dùng strictness để thay thế kiểm thử nghiệp vụ

Strict stubbing có thể phát hiện **test setup bất nhất**, nhưng không tự biết đúng sai nghiệp vụ.

Ví dụ, nếu test vô tình stub tỷ lệ 50% cho `VIP` và SUT gọi chính xác stub đó, strictness có thể hoàn toàn hài lòng. Chỉ có **assertion trên tổng tiền theo yêu cầu** mới biết mức giảm 50% là sai.

Ngược lại, nếu test stub `rateFor("VIP", "BOOK")` nhưng SUT gọi `rateFor("VIP", "PEN")`, strictness có thể phát hiện mismatch trước. Nhưng test vẫn cần xác minh rằng tổng tiền, lỗi hoặc lệnh thanh toán có đúng hay không sau khi sửa code.

### Quan hệ với các test double khác

- **Mock/stub:** phù hợp khi muốn kiểm soát phản hồi theo input và cần phát hiện dùng sai đối số.
- **Fake:** phù hợp khi dependency có trạng thái đọc/ghi đơn giản; assert state thường dễ hiểu hơn tạo nhiều stub chồng lấn.
- **Spy:** có thể gọi method thật trong lúc stubbing bằng `when(spy.method())`; với spy nên cân nhắc `doReturn`/`doThrow` để tránh chạy thật khi Arrange.
- **ArgumentMatcher:** giúp định nghĩa tập input hợp lệ của một stub, nhưng matcher quá rộng có thể che mismatch.
- **ArgumentCaptor:** dùng khi cần đọc request SUT thực sự gửi sau `verify`, không phải công cụ để bỏ qua strictness.
- **`verifyNoInteractions`/`never()`:** kiểm tra hiệu ứng bị cấm. Chúng bổ trợ strict stubbing nhưng đặt câu hỏi khác: *đã gọi hay chưa*, không phải *stub có khớp hay không*.

Với hệ thống có khả năng refactor, hãy ưu tiên **assert kết quả**, verify các tương tác **ở ranh giới nghiệp vụ** và giữ stubbing cụ thể vừa đủ. Không biến test thành danh sách kiểm tra mọi helper hoặc thứ tự lời gọi nội bộ.

## 18. Anti-pattern cần tránh

**Anti-pattern 1: Đổi mọi matcher thành `any()` để không còn mismatch.**

Test có thể pass dù SUT gửi tier hoặc SKU sai. Chỉ nới matcher khi **hợp đồng cho phép**.

**Anti-pattern 2: Đặt `@MockitoSettings(strictness = Strictness.LENIENT)` cho cả lớp để xử lý một test.**

Nó làm giảm khả năng phát hiện lỗi stubbing của các test khác. Ưu tiên sửa setup hoặc dùng lenient cục bộ, có giải thích.

**Anti-pattern 3: Tạo một bộ stub lớn trong `@BeforeEach`.**

Những test nhánh lỗi hoặc nhánh thay thế thường không dùng hết; strictness sẽ báo thừa. Hãy stub đúng từng kịch bản.

**Anti-pattern 4: Sửa SUT để gọi đúng mock theo test mà không xem yêu cầu.**

Test cũng có thể sai. Hãy dùng nguồn sự thật là hợp đồng nghiệp vụ và hành vi đã thống nhất.

**Anti-pattern 5: Dùng `reset` để xóa dấu vết của invocation không mong muốn.**

Reset làm mất stubbing và lịch sử mock; nó không chứng minh SUT đã hành xử đúng. Tạo mock độc lập theo test và sửa nguyên nhân.

**Anti-pattern 6: Coi `PotentialStubbingProblem` và `UnnecessaryStubbingException` là cùng một việc.**

Một lỗi liên quan invocation lệch tham số, một lỗi liên quan stub không được dùng. Chúng có thể xuất phát từ cùng test sai nhưng hướng điều tra không giống nhau.

**Anti-pattern 7: Dùng `when(...)` nhiều lần cho cùng method mà không nhận ra việc Java đánh giá lời gọi.**

Khi khai báo nhiều nhánh, cân nhắc `doReturn`/`willReturn` để tách stubbing khỏi invocation thông thường.

**Anti-pattern 8: Test chỉ kiểm tra Mockito mà không gọi SUT.**

```java
when(rules.rateFor("VIP", "BOOK"))
        .thenReturn(new BigDecimal("0.10"));

// Chưa có SUT Act: không có bằng chứng nghiệp vụ nào.
```

Chạy SUT thật, assert đầu ra, rồi kiểm tra tương tác có ý nghĩa. Trong strict mode, stub không được dùng cũng có thể bị phát hiện.

## 19. Checklist trước khi đánh dấu test đã sửa

1. **Đọc đúng exception và thời điểm ném.** Đừng nhầm mismatch với stub thừa.
2. **Đối chiếu invocation thực tế với stub**: method, từng đối số, kiểu, `null`, overload.
3. **Xác định hợp đồng nghiệp vụ** cho dữ liệu đi qua dependency.
4. **Kiểm tra chuẩn hóa**: `trim`/`strip`, uppercase/lowercase, locale, định dạng ID.
5. **Kiểm tra equality**: `String`, `BigDecimal` scale, DTO `equals`, mảng/varargs.
6. **Kiểm tra matcher**: `eq`/`anyString`/`nullable`/`argThat` có đúng mức cho phép không?
7. **Xác nhận SUT dùng đúng mock được inject**, không tự tạo dependency thật ngoài kiểm soát.
8. **Không stub thừa ở `@BeforeEach`**, đặc biệt cho nhánh validation hoặc lỗi.
9. **Nếu cần nhiều stub cùng method**, cân nhắc `doReturn` hoặc `BDDMockito.willReturn`.
10. **Nếu dữ liệu trả về thay đổi đơn giản theo input**, cân nhắc `Answer` ngắn hoặc fake phù hợp.
11. **Không dùng lenient để che lỗi thật**; nếu cần, chọn mức hẹp nhất và mô tả lý do.
12. **Gọi SUT và assert kết quả/exception**, không chỉ kiểm tra lỗi Mockito đã hết.
13. **Verify những hiệu ứng cần thiết**, tránh khóa mọi chi tiết triển khai.
14. **Giữ mock riêng từng test** và đợi tác vụ async hoàn tất trước khi kết luận.
15. **Giữ strictness như công cụ hỗ trợ chất lượng**, không biến nó thành mục tiêu cao hơn hợp đồng nghiệp vụ.

## 20. Câu hỏi tự kiểm tra

**1. Test stub `rateFor("vip", "BOOK")` nhưng SUT gọi `rateFor("VIP", "BOOK")`. Vì sao có thể xuất hiện `PotentialStubbingProblem`?**  
Vì Mockito thấy một invocation cùng method nhưng khác đối số với stubbing. Trong strict stubs, đó là dấu hiệu có thể là lỗi setup hoặc lỗi SUT. Cần xem uppercase có thuộc hợp đồng hay không.

**2. Vì sao không nên sửa ngay thành `rateFor(anyString(), anyString())`?**  
Vì matcher quá rộng có thể che việc SUT gửi nhầm tier hoặc SKU. Chỉ nới điều kiện khi yêu cầu nghiệp vụ thật sự cho phép nhiều giá trị.

**3. `UnnecessaryStubbingException` khác `PotentialStubbingProblem` thế nào?**  
`UnnecessaryStubbingException` thường báo stub không được dùng ở cuối test; `PotentialStubbingProblem` thường cảnh báo sớm lời gọi có tham số lệch so với stub.

**4. Một test có hai nhánh `VIP` và `REGULAR` cho cùng method, nên cân nhắc cú pháp nào nếu `when(...)` thứ hai gây vấn đề?**  
Dùng `doReturn(...).when(mock).method(...)` hoặc `BDDMockito.willReturn(...).given(mock).method(...)` để không đánh giá lời gọi mock trong đối số của `when(...)`.

**5. Stub đặt chung ở `@BeforeEach` không được dùng ở test kiểm tra đầu vào sai. Nên làm gì?**  
Chuyển stubbing vào test cần nó hoặc bỏ nếu thừa. Không nên tắt strictness toàn lớp chỉ vì fixture quá rộng.

**6. `lenient().when(...)` giúp gì và đánh đổi điều gì?**  
Nó nới kiểm tra strict stubbing cho stub cụ thể, có thể phù hợp với một trường hợp có chủ đích. Nhưng nó cũng có thể che mismatch và unused stubbing; hãy ưu tiên sửa setup đúng hợp đồng.

**7. Vì sao `new BigDecimal("10.0")` và `new BigDecimal("10.00")` có thể không khớp `eq(...)`?**  
Vì `BigDecimal.equals` xét cả scale. Nếu chỉ cần bằng về giá trị số học, dùng `compareTo` trong matcher có kiểm tra null.

**8. Nếu SUT gọi overload `find(Integer)` nhưng test stub `find(int)`, strictness có tự sửa được không?**  
Không. Java chọn overload ở compile time. Hãy xem lại kiểu đối số và stub đúng method; có thể gặp unused stub hoặc hành vi mặc định chứ không nhất thiết có `PotentialStubbingProblem`.

**9. Một stub được sử dụng và không có mismatch có đủ chứng minh tính tiền đúng không?**  
Không. Nó chỉ cho thấy phụ thuộc trả dữ liệu theo cấu hình. Cần assertion độc lập trên tổng tiền, exception hoặc trạng thái do SUT thật tạo.

**10. Khi nào nên giữ `STRICT_STUBS`?**  
Mặc định nên giữ trong phần lớn test JUnit 5 + Mockito hiện đại. Nó giúp phát hiện sớm setup không nhất quán và stubbing thừa.

**11. Test tạo hai stub, chỉ gọi nhánh `VIP`. Lỗi nào có thể xuất hiện?**  
Stub `REGULAR` có thể bị xem là không được sử dụng và gây `UnnecessaryStubbingException` khi phiên strict kết thúc. Chỉ tạo stub cho nhánh được test, hoặc thực sự gọi và assert cả hai nhánh.

**12. Mockito có bảo đảm mọi mismatch sẽ ném `PotentialStubbingProblem` trong mọi hoàn cảnh không?**  
Không. Việc phát hiện dựa trên ngữ cảnh, heuristic, cách tạo mock và cấu hình strictness. Vì thế cần kiểm tra kết quả nghiệp vụ và đúng instance mock, không dựa vào một loại exception như cơ chế phát hiện toàn bộ lỗi.

**Kết luận:** `PotentialStubbingProblem` là lời cảnh báo rằng **Mockito đã thấy một lời gọi có thể không khớp những tham số bạn dùng khi stubbing**. Hãy xem invocation thực tế, kiểm tra hợp đồng dữ liệu, sửa SUT hoặc stub/matcher tương ứng; dùng `doReturn` hay `willReturn` khi khai báo nhiều hành vi cho cùng method, và chỉ dùng `lenient()` cục bộ nếu thực sự cần. Kết hợp strict stubbing với assertion trên **SUT thật**, mock/fake đúng ranh giới và verification vừa đủ sẽ tạo unit test Java chính xác, dễ hiểu và ít dễ vỡ khi refactor.
