# isNull, notNull và nullable

> **Chương:** Đối sánh tham số. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này hướng dẫn chọn matcher Mockito khi tham số có thể là `null` hoặc bắt buộc khác `null`. Đây là một phần của việc dùng test double, stubbing, argument matcher, `verify` và `ArgumentCaptor` để cô lập phụ thuộc trong unit test Java. Mục tiêu là viết test có ý nghĩa nghiệp vụ và không phụ thuộc quá mức vào chi tiết triển khai.

## 1. Vì sao ba matcher này quan trọng?

Trong Java, một tham số kiểu tham chiếu có thể mang giá trị `null`. Trong khi đó, Mockito dùng **argument matcher** để quyết định một lời gọi trên mock có khớp với stub hoặc với kỳ vọng khi `verify` hay không.

Giả sử `DiscountPolicy` nhận mã sản phẩm và một mã khuyến mãi **tùy chọn**:

```java
interface DiscountPolicy {
    int discountCents(String sku, String promoCode);
}
```

Theo hợp đồng ví dụ:

- `promoCode == null`: khách hàng không cung cấp mã khuyến mãi; policy có thể vẫn áp dụng mức giảm giá cơ bản.
- `promoCode != null`: khách hàng cung cấp một chuỗi mã; policy quyết định mức giảm dựa trên chuỗi đó.
- Một số test cần kiểm tra **chính xác có `null`**; một số chỉ quan tâm **có giá trị**; một số cho phép **cả hai trạng thái**.

Ba matcher phục vụ ba ý định khác nhau:

| Matcher | Khớp với `null`? | Khớp với giá trị khác `null`? | Ý nghĩa trong test |
| --- | --- | --- | --- |
| `isNull()` | **Có** | **Không** | Đối số phải vắng mặt, được biểu diễn bằng `null`. |
| `notNull()` | **Không** | **Có** | Đối số phải có một giá trị tham chiếu khác `null`. |
| `nullable(String.class)` | **Có** | **Có, nếu thuộc kiểu `String`** | Chấp nhận `null` hoặc giá trị có kiểu được chỉ định. |

Đối với một phương thức có tham số `String`, `nullable(String.class)` chấp nhận cả `null` và một chuỗi. Điều đó **không xác nhận chuỗi có nội dung hợp lệ**: chuỗi rỗng `""` vẫn là một `String` khác `null`.

**Nguyên tắc đọc:** matcher thể hiện **điều kiện so khớp đối số**, không phải dữ liệu thật được Mockito tự tạo. Hãy chọn matcher theo yêu cầu nghiệp vụ cần bảo vệ.

## 2. Cú pháp và cách dùng tối thiểu

Các matcher nằm trong `org.mockito.ArgumentMatchers`:

```java
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.notNull;
import static org.mockito.ArgumentMatchers.nullable;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;
```

Giả sử `policy` là một Mockito mock của `DiscountPolicy`. Ba ví dụ độc lập:

```java
// Chỉ khớp khi mã khuyến mãi thật sự là null.
when(policy.discountCents(eq("BOOK"), isNull())).thenReturn(700);

// Chỉ khớp khi mã khuyến mãi khác null.
when(policy.discountCents(eq("BOOK"), notNull())).thenReturn(1_500);

// Khớp với null hoặc một String.
when(policy.discountCents(eq("BOOK"), nullable(String.class)))
        .thenReturn(300);
```

**Không đặt cả ba stub trên cùng một mock trong một test chỉ để thử cú pháp.** Chúng có miền khớp chồng lấn; stub khai báo sau có thể ảnh hưởng kết quả và khiến test khó hiểu. Mỗi đoạn trên nên được xem như một lựa chọn cho **kịch bản riêng**.

Ngoài stubbing, matcher hoạt động trong xác minh tương tác:

```java
verify(policy).discountCents(eq("BOOK"), isNull());
verify(policy).discountCents(eq("BOOK"), notNull());
verify(policy).discountCents(eq("BOOK"), nullable(String.class));
```

Ba lệnh `verify` này **không thể đồng thời đúng sau một lời gọi duy nhất** có cùng đối số thứ hai; chúng là ba kỳ vọng thay thế nhau. Chỉ giữ kiểm tra nào mà contract thật sự yêu cầu.

### Cách suy nghĩ theo ba trạng thái

```text
Đối số thực tế khi gọi mock
        |
        +-- null --------------------> isNull() ✓
        |                            notNull() ✗
        |                            nullable(String.class) ✓
        |
        +-- "SALE10" ---------------> isNull() ✗
        |                            notNull() ✓
        |                            nullable(String.class) ✓
        |
        +-- "" ---------------------> isNull() ✗
                                     notNull() ✓
                                     nullable(String.class) ✓
```

Ví dụ sử dụng `String` để làm rõ tính có/không có giá trị. `notNull()` không kiểm tra chuỗi rỗng, format mã, hoặc điều kiện “mã phải tồn tại trong cơ sở dữ liệu”.

## 3. Ví dụ Java hoàn chỉnh: SUT thật và collaborator giả

Ta kiểm thử `QuoteService`: service nhận số tiền tạm tính, hỏi `DiscountPolicy` để lấy mức giảm, sau đó tính số tiền phải trả. Mã khuyến mãi là đối số tùy chọn; `null` có nghĩa khách hàng không nhập mã.

Đặt mã sau vào `src/main/java/training/mockmatchers/QuoteService.java`. Ví dụ dùng Java 17+, không cần Spring hoặc kết nối database.

```java
package training.mockmatchers;

import java.util.Objects;

interface DiscountPolicy {
    int discountCents(String sku, String promoCode);
}

public final class QuoteService {
    private final DiscountPolicy discounts;

    public QuoteService(DiscountPolicy discounts) {
        this.discounts = Objects.requireNonNull(discounts, "discounts");
    }

    public int totalCents(String sku, int subtotalCents, String promoCode) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotal must be nonnegative");
        }

        // promoCode được phép null theo hợp đồng của ví dụ.
        int discount = discounts.discountCents(sku, promoCode);

        if (discount < 0 || discount > subtotalCents) {
            throw new IllegalStateException("invalid discount");
        }
        return subtotalCents - discount;
    }
}
```

**SUT là `QuoteService` thật**, nơi kiểm tra dữ liệu đầu vào và tính tổng. **Dependency là `DiscountPolicy`**, nơi có thể thay bằng mock hoặc stub. Test của `QuoteService` không cần kiểm thử lại thuật toán tính giảm giá bên trong một implementation thật của policy.

Constructor injection giúp test kiểm soát policy mà không cần mock static, constructor hoặc spy trên chính SUT. Đừng mock cả `QuoteService` rồi chỉ assert giá trị `thenReturn` đã định: cách đó không kiểm tra thuật toán.

## 4. Thực hành isNull(): chỉ chấp nhận đối số null

Dùng `isNull()` khi bài test cần một lời gọi với giá trị **không được cung cấp** và giá trị vắng mặt được biểu diễn bằng `null`.

Đoạn test dưới đây thuộc `src/test/java/training/mockmatchers/QuoteServiceTest.java`. Để minh họa, policy trả **700 xu giảm giá cơ bản** nếu người dùng không có mã khuyến mãi.

```java
package training.mockmatchers;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.notNull;
import static org.mockito.ArgumentMatchers.nullable;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock
    DiscountPolicy discounts;

    @Test
    void khongCoMaKhuyenMaiThiTruyenNullChoPolicy() {
        // Arrange
        when(discounts.discountCents(eq("BOOK"), isNull()))
                .thenReturn(700);
        QuoteService sut = new QuoteService(discounts);

        // Act
        int actual = sut.totalCents("BOOK", 10_000, null);

        // Assert: logic tính tổng chạy thật.
        assertEquals(9_300, actual);

        // Chỉ verify vì contract của ví dụ yêu cầu giữ nguyên null.
        verify(discounts).discountCents(eq("BOOK"), isNull());
    }

    @Test
    void coMaKhuyenMaiThiNhanMucGiamChoMaKhacNull() {
        when(discounts.discountCents(eq("BOOK"), notNull()))
                .thenReturn(1_500);
        QuoteService sut = new QuoteService(discounts);

        int actual = sut.totalCents("BOOK", 10_000, "SALE10");

        assertEquals(8_500, actual);
    }

    @Test
    void policyChapNhanCaNullLanString() {
        when(discounts.discountCents(eq("BOOK"), nullable(String.class)))
                .thenReturn(300);
        QuoteService sut = new QuoteService(discounts);

        assertEquals(9_700, sut.totalCents("BOOK", 10_000, null));
        assertEquals(9_700, sut.totalCents("BOOK", 10_000, "VIP"));
    }

    @Test
    void skuKhongHopLeThiKhongHoiDependency() {
        QuoteService sut = new QuoteService(discounts);

        assertThrows(IllegalArgumentException.class,
                () -> sut.totalCents(" ", 10_000, null));
        verifyNoInteractions(discounts);
    }
}
```

Các test này có thể chạy bằng JUnit Jupiter với dependency `mockito-junit-jupiter` và `MockitoExtension` đã cấu hình. Mỗi test được extension cung cấp mock riêng, nên stub từ kịch bản này không lẫn sang kịch bản khác.

**Ý nghĩa thực sự của từng test:**

1. `khongCoMaKhuyenMaiThiTruyenNullChoPolicy` xác nhận tổng tiền và việc chuyển tiếp đúng `null`, vốn là một phần contract của ví dụ.
2. `coMaKhuyenMaiThiNhanMucGiamChoMaKhacNull` chỉ cần kết quả; không thêm `verify` nếu không có yêu cầu cụ thể về lời gọi.
3. `policyChapNhanCaNullLanString` chứng minh cùng một stub `nullable(String.class)` đáp ứng cả đối số `null` và chuỗi `"VIP"`.
4. `skuKhongHopLeThiKhongHoiDependency` kiểm tra quy tắc **không gọi policy khi đầu vào sai**. Đó là một tương tác đáng kiểm chứng vì liên quan trình tự validation.

Trong `QuoteServiceTest`, `notNull()` không phân biệt `"SALE10"` với `"WRONG"`. Nếu việc chuyển **đúng mã** là yêu cầu, nên so khớp `eq("SALE10")` hoặc giá trị cụ thể thay vì mặc định rằng “khác null” là đủ.

## 5. notNull(): có giá trị không đồng nghĩa giá trị hợp lệ

`notNull()` chỉ loại trừ `null`. Nó không đảm bảo:

- Chuỗi có ký tự nội dung, không có khoảng trắng hoặc đúng định dạng.
- Mã khuyến mãi tồn tại, chưa hết hạn hoặc có quyền sử dụng.
- Đối tượng truyền vào có các field hợp lệ, đã được validate hoặc có ID thực.

Ví dụ `"   "`, `""` và `"SALE10"` đều khác `null`. Nếu mock method nhận `String`, cả ba khớp `notNull()`.

```java
// Chỉ xác nhận có một String khác null, không chứng minh mã đúng.
verify(discounts).discountCents(eq("BOOK"), notNull());

// Chặt hơn nếu hợp đồng quy định phải chuyển đúng mã:
verify(discounts).discountCents(eq("BOOK"), eq("SALE10"));
```

**Khi nào `notNull()` phù hợp?** Khi chính yêu cầu đang kiểm tra sự có mặt của tham số, ví dụ “nếu user cung cấp mã, service phải chuyển một mã khác null tới policy” và giá trị cụ thể được xác nhận ở test riêng.

**Khi nào không phù hợp?** Khi giá trị cụ thể là dữ liệu nghiệp vụ phải được bảo vệ. Matcher rộng có thể cho test xanh dù service chuyển sai ID, sai mã quốc gia hoặc sai loại yêu cầu.

### Trường hợp cần điều kiện nghiệp vụ riêng

Nếu mã chỉ được xem là hợp lệ khi không rỗng/không trắng, dùng assertion hoặc matcher có điều kiện rõ ràng:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(discounts).discountCents(
        eq("BOOK"),
        argThat(code -> code != null && !code.isBlank())
);
```

`argThat` ở ví dụ này kiểm tra một tính chất mà `notNull()` không đủ diễn đạt. Chú ý biểu thức phải xử lý `null` an toàn. Nhưng nếu contract yêu cầu đúng `"SALE10"`, `eq("SALE10")` vẫn dễ đọc và mạnh hơn.

## 6. nullable(Class<T>): chấp nhận null hoặc giá trị thuộc kiểu được chỉ định

`nullable(String.class)` hữu ích khi **cả vắng mặt và có mặt** đều hợp lệ đối với một tham số kiểu `String`. Nó kết hợp ý định “null được phép” và “nếu khác null thì phải phù hợp kiểu được chỉ định”.

```java
when(discounts.discountCents(eq("BOOK"), nullable(String.class)))
        .thenReturn(300);
```

Stub trên có thể khớp cả:

```java
sut.totalCents("BOOK", 10_000, null);
sut.totalCents("BOOK", 10_000, "VIP");
```

Nó **không** kiểm tra xem người dùng nhập mã nào, chuỗi có rỗng hay không, hoặc mã có mang lại mức giảm giá đúng trong hệ thống thật. Nếu cần phân biệt mức giảm theo từng mã, hãy tạo các test kịch bản riêng với giá trị cụ thể.

Có hai trường hợp đặc biệt nên nhớ:

- **Hợp đồng yêu cầu nhận đúng `null`:** dùng `isNull()`; `nullable(String.class)` quá rộng vì chuỗi cũng khớp.
- **Hợp đồng yêu cầu không nhận `null`:** dùng `notNull()` hoặc `anyString()` tùy kiểu tham số; `nullable(String.class)` sẽ chấp nhận một lỗi chuyển `null`.

### Bảng quyết định nhanh

| Yêu cầu đối với `promoCode` | Matcher phù hợp | Matcher quá rộng hoặc sai ý |
| --- | --- | --- |
| Phải chuyển đúng `null` | `isNull()` | `nullable(String.class)` hoặc `any()` |
| Có bất kỳ giá trị khác `null` | `notNull()` | `nullable(String.class)` |
| Có chuỗi khác `null` | `anyString()` | `any()` |
| Có thể `null` hoặc `String` | `nullable(String.class)` | `notNull()` hoặc `anyString()` nếu cần chấp nhận `null` |
| Phải chuyển đúng mã `"SALE10"` | `eq("SALE10")` hoặc literal tương ứng | `notNull()` hoặc `nullable(String.class)` |
| Chuỗi không được trống/trắng | `argThat(x -> x != null && !x.isBlank())` | `notNull()` |
| Cần kiểm tra nội dung object tạo bên trong SUT | `eq(expected)`, `argThat(...)`, đôi khi `ArgumentCaptor` | Bỏ qua bằng `any()` khi nội dung là yêu cầu |

Không chọn `nullable` chỉ vì tên nghe “an toàn” hơn. Matcher càng rộng thì càng có nhiều lời gọi khác nhau được xem là khớp.

## 7. Phân biệt với any(), anyString() và any(Class)

Ba matcher liên quan tới `null` dễ gây nhầm nhất là `any()`, `anyString()` và `any(Class<T>)`:

| Matcher | Có chấp nhận `null`? | Có kiểm tra kiểu tham chiếu? | Ghi chú |
| --- | --- | --- | --- |
| `any()` | **Có** | Không ràng buộc vào một `Class` do người viết truyền | Rộng nhất, có thể che lỗi truyền `null`. |
| `anyString()` | **Không** | Có, cho `String` khác `null` | Chuỗi rỗng vẫn phù hợp. |
| `any(String.class)` | **Không** | Có, cho instance của `String` | Không tương đương `any()` đối với `null`. |
| `isNull()` | **Chỉ `null`** | Không cần kiểm tra kiểu runtime của `null` | Dùng khi việc thiếu giá trị là contract. |
| `notNull()` | **Không** | Chỉ ràng buộc khác `null` | Không yêu cầu một `Class` cụ thể. |
| `nullable(String.class)` | **Có** | Có, với giá trị khác `null` thuộc `String` | Dùng khi cả hai trạng thái hợp lệ. |

**Quy tắc quan trọng của Mockito hiện đại:** `any()` khớp `null`, còn các matcher có kiểm tra kiểu như `anyString()` và `any(String.class)` **không** khớp `null`. Không được thay `nullable(String.class)` bằng `anyString()` trong kịch bản thật sự cần nhận `null`.

Các primitive như `int` hoặc `boolean` không có trạng thái `null` ở Java. Với phương thức nhận `int`, dùng `anyInt()` nếu phù hợp; không dùng `nullable(Integer.class)` để thay matcher primitive. Với tham số đóng hộp `Integer`, bạn có thể dùng `isNull()` hoặc `nullable(Integer.class)` khi nghiệp vụ cho phép `null`.

**Ghi chú về phiên bản:** Một số API và cách nhận diện kiểu được cập nhật qua các đời Mockito. Khi dự án dùng Mockito rất cũ, hãy kiểm tra tài liệu của phiên bản đang chạy. Nội dung ở đây hướng tới Mockito hiện đại dùng trong unit test JUnit Jupiter.

## 8. Quy tắc kết hợp matcher: hoặc tất cả là matcher, hoặc không cần matcher

Một lỗi phổ biến không liên quan đến `null` nhưng thường xuất hiện cùng `isNull()`:

```java
// Sai: đối số thứ nhất là literal, đối số thứ hai là matcher.
when(discounts.discountCents("BOOK", isNull()))
        .thenReturn(700);
```

Mockito lưu các matcher trong cơ chế riêng rồi kết hợp với lời gọi mock. Khi **một tham số** của lời gọi dùng matcher, **mọi tham số** trong cùng lời gọi cũng phải được mô tả bằng matcher:

```java
// Đúng: cả hai tham số dùng matcher.
when(discounts.discountCents(eq("BOOK"), isNull()))
        .thenReturn(700);
```

Hoặc không cần matcher khi muốn so khớp chính xác giá trị:

```java
// Đúng: hai giá trị cụ thể (Java literal null hợp lệ).
when(discounts.discountCents("BOOK", null))
        .thenReturn(700);
```

Hai cách trên đều hợp lệ về mặt kỹ thuật. `isNull()` thường giúp người đọc nhận biết rằng **giá trị null là chủ đích**, nhất là trong test mà nhánh xử lý null là trọng tâm.

### Matcher không phải dữ liệu để lưu vào biến

`isNull()`, `notNull()` và `nullable(...)` đăng ký điều kiện so khớp để Mockito xử lý khi stubbing hoặc verification. Chúng trả một giá trị giả phù hợp kiểu Java nhằm giúp biểu thức biên dịch. Không sử dụng chúng như cách sinh dữ liệu đầu vào thật:

```java
// Sai ý tưởng: không lấy matcher làm dữ liệu kinh doanh.
String promoCode = isNull();          // Không tạo giá trị test có ý nghĩa.
sut.totalCents("BOOK", 10_000, promoCode);
```

Nếu muốn thử đầu vào null, hãy truyền **`null` thật** khi gọi SUT. Chỉ đặt matcher ở chỗ Mockito đọc đối số của mock, chẳng hạn `when(...)`, `verify(...)`, `given(...)` hoặc `then(mock).should()`.

### Lưu ý về phương thức overload

Nếu một interface có nhiều overload cùng tên nhận các kiểu tham chiếu khác nhau, một biểu thức `isNull()` có thể gây **lỗi biên dịch do overload mơ hồ**. Có thể cung cấp kiểu generic tường minh khi thích hợp:

```java
interface OverloadedSender {
    void send(String address);
    void send(Integer id);
}

// Khi sender là mock, muốn verify overload send(String).
verify(sender).send(
        org.mockito.ArgumentMatchers.<String>isNull()
);

// Hoặc nếu contract cho phép null / String:
verify(sender).send(nullable(String.class));
```

Đây là ví dụ độc lập, giả định `sender` là Mockito mock. Kiểu trả về của matcher ở mức Java giúp compiler chọn đúng overload; điều kiện runtime vẫn là `isNull` hoặc `nullable`.

## 9. Khi nào matcher null giúp verify có ý nghĩa?

Stubbing trả lời câu hỏi **“dependency sẽ phản hồi thế nào?”**, còn `verify` trả lời **“SUT đã gọi collaborator thế nào?”**. Việc kiểm tra `null` có thể là một phần quan trọng của contract:

- Một cổng tìm kiếm cho phép `locale == null` để dùng ngôn ngữ mặc định; service phải chuyển nguyên `null`.
- Một request không có mã giới thiệu phải gửi tham số `referralCode == null`, không tự thay bằng chuỗi rỗng.
- Nếu tên người dùng bắt buộc, service cần từ chối `null` **trước khi** gọi repository.

Ví dụ contract thứ nhất:

```java
// Khi SUT đã chạy và cần bảo vệ việc chuyển tiếp đúng null:
verify(directory).search(eq("C-19"), isNull());
```

`directory` trong ví dụ độc lập là Mockito mock của collaborator có phương thức `search(String, String)`. Nếu yêu cầu cho phép null hoặc bất kỳ chuỗi vùng hợp lệ, `nullable(String.class)` có thể phù hợp; nếu vùng phải có mặt, dùng `notNull()` hoặc so khớp chuỗi cụ thể.

Với đầu vào không hợp lệ mà SUT phải từ chối, thay vì `verify(mock).call(isNull())`, thường cần:

```java
assertThrows(IllegalArgumentException.class,
        () -> sut.totalCents(null, 10_000, null));
verifyNoInteractions(discounts);
```

Cặp kiểm tra này khẳng định **không gọi collaborator** khi SKU sai, nên phản ánh yêu cầu validation tốt hơn so với kiểm tra từng getter hoặc lời gọi nội bộ.

## 10. Những lỗi và hiểu nhầm thường gặp

| Triệu chứng | Nguyên nhân có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| Stub với `anyString()` không khớp khi SUT truyền `null` | `anyString()` loại trừ `null` | Dùng `isNull()` hoặc `nullable(String.class)` theo contract. |
| Test dùng `notNull()` vẫn xanh với `""` | Chuỗi rỗng vẫn khác `null` | Dùng giá trị cụ thể hoặc `argThat` kiểm tra không trống. |
| `InvalidUseOfMatchersException` | Trộn literal và matcher trong cùng lời gọi, hoặc dùng matcher ngoài ngữ cảnh Mockito | Sử dụng `eq(...)` cho giá trị cụ thể và matcher cho các tham số còn lại; truyền dữ liệu thật vào SUT. |
| `PotentialStubbingProblem` ở Mockito strict stubbing | Lời gọi thực có đối số khác stub đã thiết lập; có thể do nhầm null/nonnull hoặc bug SUT | Xem đối số thực tế và hợp đồng; không đổi sang matcher quá rộng chỉ để dập lỗi. |
| `UnnecessaryStubbingException` | Có stub không được sử dụng trong kịch bản | Xóa stub thừa; đặt stubbing gần test cần nó. |
| `Wanted but not invoked` khi `verify(..., isNull())` | Có thể SUT đã gọi mock với chuỗi thay `null` hoặc không gọi | Kiểm tra contract, mock đúng instance và đối số thực tế. |
| Mockito báo nhiều lời gọi thực tế cùng tên | Verification quá rộng, hoặc đã gọi SUT nhiều lần | Tách kịch bản, dùng `times(...)` khi số lần là yêu cầu, so khớp giá trị cụ thể hơn. |
| Test pass do discount mặc định là `0` | Lời gọi mock không khớp stub, hoặc test không assert đúng nhánh | Chọn stub có giá trị phân biệt, assert kết quả và xem thông báo strictness. |
| `NullPointerException` khi dùng matcher cho primitive | Sử dụng matcher trả tham chiếu giả rồi Java phải unbox | Dùng matcher primitive phù hợp như `anyInt()`. |
| Lỗi overload mơ hồ với `isNull()` | Nhiều overload cùng tên nhận các kiểu tham chiếu khác nhau | Dùng generic type tường minh hoặc `nullable(Type.class)` để compiler chọn overload phù hợp. |

### Một bẫy quan trọng: stub không khớp không đồng nghĩa “Mockito sẽ tự trả null”

Nếu một method trả `int`, Mockito thường có default answer là `0` cho lời gọi chưa stub. Với MockitoExtension ở strict mode, một stubbing mismatch đôi khi có thể bị phát hiện sớm dưới dạng `PotentialStubbingProblem`, thay vì chạy tiếp với giá trị mặc định. Vì thế, **đừng viết test dựa trên việc stub sai rồi suy luận mặc định**. Hãy dùng stub khớp với đúng kịch bản và kiểm chứng kết quả nghiệp vụ.

### Một bẫy khác: spy gọi phương thức thật khi cấu hình stub

Nếu `policy` là **spy**, `when(policy.discountCents(eq("BOOK"), isNull()))` có thể khiến phương thức thật chạy ngay lúc khai báo stubbing, với các giá trị giả do matcher trả về. Nếu cần dùng spy có chủ đích, có thể sử dụng dạng `doReturn(700).when(policy).discountCents(eq("BOOK"), isNull())` để tránh chạy phương thức thật khi thiết lập. Với dependency bên ngoài, một mock hoặc stub đơn giản thường phù hợp hơn.

## 11. Bài thực hành tự luyện

### Bài A — Chọn matcher theo yêu cầu

Chọn `isNull()`, `notNull()`, `nullable(String.class)` hoặc `eq(...)` cho từng yêu cầu:

1. “Khi người dùng không cung cấp mã, policy **phải nhận null**.”
2. “Khi đã cung cấp mã, policy **phải nhận một giá trị khác null**; mã cụ thể không phải điều kiện của test này.”
3. “Policy chấp nhận mã tùy chọn, test này chỉ kiểm tra tổng tiền trong cả hai trường hợp có/không có mã.”
4. “Policy **phải nhận đúng mã `PROMO42`**.”
5. “Mã không được là chuỗi trắng hay null.”

**Gợi ý:** (1) `isNull()`; (2) `notNull()`; (3) `nullable(String.class)` khi cần cùng một stub; (4) `eq("PROMO42")`; (5) cần điều kiện như `argThat(...)` hoặc validation trong SUT, vì ba matcher đang học không kiểm tra nội dung chuỗi.

### Bài B — Sửa lỗi trộn matcher

Cho đoạn:

```java
when(discounts.discountCents("BOOK", nullable(String.class)))
        .thenReturn(200);
```

Hãy sửa thành một lời gọi hợp lệ với matcher cho cả hai tham số. Sau đó giải thích vì sao việc đổi `"BOOK"` thành `eq("BOOK")` không làm test “match nhiều SKU hơn”.

### Bài C — Tìm test quá rộng

Hai kiểm tra sau cùng được viết sau khi SUT xử lý `"SALE10"`:

```java
verify(discounts).discountCents(eq("BOOK"), notNull());
verify(discounts).discountCents(eq("BOOK"), eq("SALE10"));
```

Nếu yêu cầu là chuyển đúng mã `SALE10`, kiểm tra nào có giá trị hơn? Hãy chứng minh bằng cách đổi SUT tạm thời để truyền `"WRONG"` rồi quan sát điều gì có thể xảy ra. Khôi phục code sau thí nghiệm.

### Bài D — Thực hành với null trong ba chế độ

Với `QuoteServiceTest`, lần lượt thay `isNull()` bằng `notNull()` và `nullable(String.class)` trong test có đầu vào `null`. Dự đoán khả năng khớp stub và dấu hiệu thất bại. Nếu MockitoExtension báo strictness mismatch, giải thích vì sao đó là công cụ giúp tìm sai kịch bản. Không dùng `lenient()` chỉ để làm test xanh.

### Bài E — Viết một test không dùng matcher

Tạo một test kiểm tra `QuoteService` từ chối `sku == null` trước khi gọi `DiscountPolicy`; dùng `assertThrows` và `verifyNoInteractions`. Giải thích vì sao trường hợp này không cần `isNull()` trong stubbing: yêu cầu của test là **không có lời gọi nào** đến policy.

## 12. Checklist trước khi chọn matcher null

- [ ] Tôi biết rõ **tham số đang kiểm tra có cho phép null** theo contract hay không.
- [ ] Nếu yêu cầu là **phải null**, tôi dùng `isNull()`.
- [ ] Nếu yêu cầu là **phải khác null**, tôi dùng `notNull()` hoặc matcher theo kiểu phù hợp.
- [ ] Nếu cả `null` và giá trị thuộc một `Class` đều hợp lệ, tôi cân nhắc `nullable(Class)`.
- [ ] Nếu giá trị cụ thể quan trọng, tôi ưu tiên `eq(expected)` hoặc literal khi không cần matcher khác.
- [ ] Tôi không hiểu nhầm `anyString()` hoặc `any(String.class)` là matcher nhận `null`.
- [ ] Tôi không trộn raw literal với matcher trong cùng lời gọi Mockito.
- [ ] Tôi không sử dụng matcher như một giá trị đầu vào thật bên ngoài stubbing/verification.
- [ ] Tôi không dùng matcher rộng để che lỗi chuyển sai tham số, hoặc thêm `verify` chỉ để sao chép luồng nội bộ.
- [ ] Test của tôi khẳng định **hành vi SUT thật**, không chỉ xác nhận mock trả giá trị đã stub.

**Kết luận:** `isNull()` kiểm tra **chỉ null**, `notNull()` kiểm tra **khác null**, còn `nullable(Class)` kiểm tra **null hoặc một giá trị thuộc kiểu chỉ định**. Sự khác biệt nhỏ ở cú pháp có thể làm một stub khớp hoặc không khớp, thậm chí làm test bỏ sót lỗi nghiệp vụ. Hãy đặt matcher theo hợp đồng của collaborator, dùng assertion cho kết quả và chỉ `verify` tương tác có ý nghĩa, để unit test Mockito vẫn dễ đọc và bền sau refactor.

