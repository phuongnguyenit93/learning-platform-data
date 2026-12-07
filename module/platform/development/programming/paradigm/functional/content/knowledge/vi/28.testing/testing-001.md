# Kiểm thử hàm thuần bằng đầu vào và đầu ra có ý nghĩa

## Mục tiêu học tập

Một lợi ích quan trọng của **Functional Programming** là các hàm thuần (*pure functions*) thường có thể kiểm thử bằng một mô hình rất gọn: **đưa vào những giá trị xác định, kiểm tra kết quả có đúng ý nghĩa nghiệp vụ hay không**. Khi hàm không đọc database, đồng hồ, cấu hình mutable hay không ghi vào state ngoài, phép kiểm thử không cần dàn dựng nhiều mock và không phải đoán lịch chạy.

Tuy vậy, **dễ viết test không có nghĩa test tự động tốt**. Một bài kiểm thử chỉ truyền giá trị `2`, thấy hàm trả `4` rồi kết luận “đã kiểm thử đầy đủ” có thể bỏ sót dữ liệu rỗng, mốc biên, overflow, lỗi đầu vào hoặc một quy tắc nghiệp vụ quan trọng. Giá trị của test nằm ở việc **chọn đầu vào có chủ đích, xác định đầu ra kỳ vọng độc lập với implementation và giải thích được ý nghĩa của mỗi trường hợp**.

Bài học tập trung vào kiểm thử các phép tính và biến đổi dữ liệu thuần trong Java, đồng thời liên hệ với các mô hình của module: **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, Optional/Result, Functor/Monad và quy luật đại số**.

Sau bài này, bạn có thể:

- Mô tả hàm thuần bằng hợp đồng `f : A → B` và xác định **đầu vào, đầu ra, tiền điều kiện, hậu điều kiện**.
- Phân chia không gian đầu vào thành **lớp tương đương** (*equivalence classes*), điểm biên và trường hợp đặc biệt.
- Viết kiểm thử ví dụ có expected result **được xác định từ quy tắc nghiệp vụ**, không phải sao chép phép tính đang được kiểm thử.
- Kiểm tra cả **giá trị trả về, cấu trúc kiểu dữ liệu, exception theo hợp đồng và việc không sửa đầu vào**.
- Dùng JUnit Jupiter 5 với `@Test`, `@ParameterizedTest` và `@CsvSource`/`@MethodSource`.
- Hiểu property-based testing, tính chất đại số, metamorphic testing và giới hạn của các vòng lặp sinh test ngẫu nhiên.
- Phân biệt kiểm thử **functional core** với integration test cho database, clock, transaction và I/O.
- Thiết kế bộ test ổn định, dễ đọc, nhạy với lỗi và không phụ thuộc thời điểm, thứ tự chạy hoặc state dùng chung.

> **Phiên bản:** Chương trình độc lập dùng **Java 17+**, chạy được bằng JDK mà không cần thư viện kiểm thử. Các ví dụ JUnit sử dụng **JUnit Jupiter 5**, cần thêm dependency `org.junit.jupiter` và `org.junit.jupiter.params` vào hệ thống build của dự án; đây là những ví dụ kiểm thử riêng, không phải nội dung ghép vào tệp Java độc lập. Nếu không dùng Java 17, có thể thay `record` bằng lớp dữ liệu bất biến và vẫn áp dụng mọi nguyên tắc kiểm thử.

## 1. Vì sao hàm thuần thường dễ kiểm thử?

Một hàm thuần có hai đặc điểm chính:

1. **Với cùng đầu vào xác định, cho cùng kết quả quan sát được** theo hợp đồng.
2. **Không gây tác dụng phụ có thể quan sát bên ngoài**, chẳng hạn sửa biến dùng chung, gửi HTTP, ghi database hoặc làm thay đổi đối tượng thuộc caller.

Ví dụ:

```java
static long totalCents(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

Khi cả hai tham số đã biết, kết quả không cần đồng hồ, network hay repository:

```java
totalCents(12_000L, 2); // 24_000
totalCents(12_000L, 0); // 0
```

Hàm này có thể ném `ArithmeticException` nếu nhân tràn. Việc exception xảy ra theo một điều kiện đầu vào xác định không giống một lỗi ngẫu nhiên vì service bên ngoài mất kết nối; khi kiểm thử, ta cần **ghi rõ miền hợp lệ hoặc chính sách lỗi**.

### 1.1. Mô hình kiểm thử

```text
Input có chủ đích
       ↓
   Pure function
       ↓
Output thực tế
       │
       ├── So sánh với kết quả kỳ vọng
       └── Kiểm tra hợp đồng khác nếu cần
             (không sửa input, loại lỗi, invariant)
```

Không có yêu cầu bắt buộc dựng một `Database`, `Clock` hay `MessageQueue` để kiểm tra phép nhân nói trên.

### 1.2. Khác với một phép tính có phụ thuộc ngầm

```java
static long subtotalWithLiveTax(long subtotal) {
    int rate = GlobalConfig.currentTaxPercent();
    return subtotal + subtotal * rate / 100;
}
```

Kết quả phụ thuộc vào cấu hình có thể thay đổi giữa các lần gọi. Test muốn ổn định phải kiểm soát `GlobalConfig` và tránh can thiệp từ test khác.

Một cách tách lõi:

```java
static long totalWithTax(long subtotal, int taxPercent) {
    if (subtotal < 0 || taxPercent < 0 || taxPercent > 100) {
        throw new IllegalArgumentException("Tham số không hợp lệ");
    }

    long tax = Math.multiplyExact(subtotal, taxPercent) / 100L;
    return Math.addExact(subtotal, tax);
}
```

Việc đọc `GlobalConfig.currentTaxPercent()` có thể được thực hiện ở tầng ngoài, rồi truyền `taxPercent` vào hàm. Khi đó test có quyền quyết định rõ **đầu vào nào tạo đầu ra nào**.

### 1.3. Ít mock hơn không có nghĩa bỏ mọi kiểm thử tích hợp

Nếu application service lấy thuế từ API ngoài rồi gọi `totalWithTax`, test của hàm thuần **không thể** chứng minh API được gọi đúng, lỗi mạng được xử lý hay các thay đổi cấu hình được phát hành an toàn. Cần kiểm thử riêng tại ranh giới hiệu ứng.

## 2. Thế nào là “đầu vào và đầu ra có ý nghĩa”?

Một trường hợp test có ý nghĩa trả lời được ba câu hỏi:

- **Vì sao chọn chính đầu vào này?** Nó đại diện cho một quy tắc, một ranh giới, một lớp dữ liệu hoặc một lỗi quan trọng.
- **Tại sao đầu ra phải như vậy?** Kỳ vọng được rút từ **hợp đồng nghiệp vụ**, không phải từ chính đoạn code đang cần kiểm chứng.
- **Nếu code sai thì test nào sẽ báo?** Test phải đủ nhạy để phát hiện một hoặc một nhóm lỗi cụ thể.

Ví dụ bài toán phí giao hàng:

> Đơn rỗng không thu phí. Đơn có giá trị sau giảm giá từ 1 đến 49.999 xu thu phí 4.000 xu. Đơn từ 50.000 xu trở lên được miễn phí. Giá trị âm không hợp lệ.

Một bảng ví dụ mang nghĩa rõ ràng:

| Đầu vào (xu) | Kết quả phí (xu) | Lý do chọn |
| ---: | ---: | --- |
| `0` | `0` | Đơn rỗng |
| `1` | `4_000` | Giá trị dương nhỏ nhất |
| `49_999` | `4_000` | Ngay dưới ngưỡng |
| `50_000` | `0` | Đúng bằng ngưỡng |
| `50_001` | `0` | Ngay trên ngưỡng |
| `-1` | `IllegalArgumentException` | Đầu vào ngoài miền |

Những ca này hiệu quả hơn việc chọn ngẫu nhiên năm số `10_000`, `20_000`, `30_000`, `35_000`, `40_000`: cả năm chỉ kiểm tra **cùng một vùng** tính phí 4.000, trong khi bỏ sót ngưỡng miễn phí.

### 2.1. Happy path cần thiết nhưng chưa đủ

```java
assertEquals(4_000L, shippingFee(12_000L));
```

Ca này cho biết một đơn nhỏ có phí đúng. Nó **chưa kiểm tra** việc không thu phí cho đơn rỗng, phép so sánh `>=` tại mốc 50.000 hoặc cách từ chối giá âm.

### 2.2. “Có ý nghĩa” không đồng nghĩa “dữ liệu càng lớn càng tốt”

Input `9_999_999_999L` không tự động tốt hơn `50_000L`. Nếu hợp đồng có **ngưỡng 50.000**, giá trị đúng ngưỡng là ca mạnh nhất để bắt lỗi đổi `>=` thành `>`.

Ngược lại, dữ liệu cực lớn có ý nghĩa khi kiểm tra **overflow, giới hạn miền, độ chính xác hoặc hiệu năng**.

### 2.3. Kiểm thử phải phân biệt sản phẩm đúng và sản phẩm sai

Nếu hai triển khai cùng trả kết quả cho toàn bộ bộ test, nhưng một triển khai dùng `subtotal > 50_000` và triển khai kia dùng `subtotal >= 50_000`, bộ test đang thiếu ca `50_000`. Test cần được thiết kế để phân biệt các giả thuyết hành vi như vậy.

## 3. Bắt đầu từ hợp đồng, không bắt đầu từ implementation

Trước khi viết phép tính, hãy ghi các quy tắc:

```text
shippingFee : long → long

Tiền điều kiện:
  subtotalCents >= 0

Hậu điều kiện:
  subtotal = 0            → phí = 0
  0 < subtotal < 50_000  → phí = 4_000
  subtotal >= 50_000      → phí = 0

Ngoại lệ:
  subtotal < 0            → IllegalArgumentException
```

Từ hợp đồng này, một implementation là:

```java
static long shippingFee(long subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Tổng tiền âm");
    }

    if (subtotalCents == 0 || subtotalCents >= 50_000L) {
        return 0L;
    }

    return 4_000L;
}
```

Cách nghĩ ngược — viết hàm trước, rồi cho test tính `expected = shippingFee(input)` — làm test trở thành **bản sao của implementation**, không còn độc lập.

### 3.1. Test oracle là gì?

*Test oracle* là nguồn để quyết định **kết quả đúng**. Trong unit test của pure function, oracle có thể là:

- Bảng quy tắc nghiệp vụ đã được thống nhất.
- Ví dụ số học tính tay độc lập.
- Tài liệu chuẩn hoặc đặc tả protocol.
- Một implementation tham chiếu đơn giản, **độc lập logic** với code tối ưu.
- Một tính chất toán học mà mọi kết quả phải thỏa.

Nếu expected được tính bằng chính hàm đang được kiểm tra, test có thể đúng với cả một implementation sai.

### 3.2. Chú ý đơn vị và từ ngữ miền

`shippingFee(50_000)` chỉ có nghĩa nếu mọi người biết đầu vào đang dùng **xu/đơn vị tiền nhỏ nhất**, không phải VND, USD hay phần trăm.

Tên `subtotalCents` và hậu điều kiện trả `long` giúp giảm nguy cơ nhầm đơn vị. Khi có nhiều loại tiền, cần value object `Money(amount, currency)` để tránh cộng nhầm hai đơn vị.

### 3.3. Yêu cầu mơ hồ phải được làm rõ trước khi chốt expected

“Giảm giá 10%” có thể để mở:

- Làm tròn gần nhất, lên hay xuống?
- Áp dụng trước hay sau phí giao hàng?
- Có áp dụng cho đơn rỗng?
- Có giới hạn tiền giảm tối đa?

Nếu đặc tả chưa nói, test không thể tự biến giả định của người lập trình thành chân lý. Trong ví dụ bài này, chúng ta chọn rõ **giảm giá bằng số nguyên xu và làm tròn xuống bằng phép chia nguyên**, phí giao hàng tính trên **giá trị sau giảm giá**.

## 4. Phân lớp tương đương: chọn ít input nhưng bao phủ nhiều hành vi

*Equivalence partitioning* chia không gian đầu vào thành các nhóm mà trong mỗi nhóm, hệ thống được kỳ vọng xử lý theo cùng một quy tắc.

Với `shippingFee`:

```text
Tập A: subtotal < 0        → không hợp lệ
Tập B: subtotal == 0       → miễn phí do rỗng
Tập C: 0 < subtotal < 50000 → phí 4000
Tập D: subtotal >= 50000   → miễn phí vì đạt ngưỡng
```

Nếu chỉ chọn input từ tập C, ta chưa chứng minh các nhánh A, B, D được xử lý đúng. Có thể bắt đầu bằng một ca đại diện mỗi lớp, rồi bổ sung **biên** và các trường hợp đặc biệt.

### 4.1. Ca đại diện cho lớp dữ liệu

```java
shippingFee(-10L);    // Ngoài miền.
shippingFee(0L);      // Đơn rỗng.
shippingFee(20_000L); // Trong vùng thu phí.
shippingFee(80_000L); // Trên ngưỡng miễn phí.
```

### 4.2. Kết hợp lớp tương đương với boundary value analysis

Nếu luật có ngưỡng `50_000`, chọn chính nó và hai giá trị kề bên:

```text
49_999   50_000   50_001
  ↑        ↑        ↑
 dưới     tại      trên
```

Nó giúp phát hiện lỗi **off-by-one** thường gặp.

### 4.3. Không gian nhiều chiều

Một hàm `quote(cart, discountPolicy)` có nhiều chiều đầu vào:

| Chiều | Các lớp đáng xem xét |
| --- | --- |
| Giỏ hàng | Rỗng / một dòng / nhiều dòng |
| Giá dòng | 0 / dương / rất lớn |
| Số lượng | 0 hoặc âm (sai) / 1 / nhiều / rất lớn |
| Giảm giá | 0% / 1–99% / 100% / ngoài miền |
| Tổng sau giảm | 0 / dưới ngưỡng / bằng ngưỡng / trên ngưỡng |
| Đối tượng tham chiếu | null / không null |
| Collection | Bất biến / mutable được truyền vào |

Không phải lúc nào cũng cần thử **tất cả tổ hợp Cartesian** của mọi chiều. Hãy ưu tiên những cặp điều kiện có khả năng tương tác — chẳng hạn **giảm giá làm giá trị sau giảm rơi xuống dưới ngưỡng miễn phí**.

## 5. Mô hình nghiệp vụ nhất quán cho toàn bài

Để tập trung vào **đầu vào và đầu ra có ý nghĩa**, ta dùng một quy tắc báo giá nhỏ:

1. Mỗi `LineItem` có mã SKU, đơn giá không âm và số lượng dương.
2. `Cart` chứa một danh sách dòng hàng; giỏ có thể rỗng.
3. `DiscountPolicy` có phần trăm nguyên trong khoảng 0–100.
4. `subtotal` là tổng `unitPriceCents * quantity` của các dòng.
5. `discount` là `floor(subtotal * percent / 100)` với số không âm.
6. `net = subtotal - discount`.
7. Phí giao hàng được tính **theo net**: `net=0 → 0`, `0<net<50_000 → 4_000`, `net>=50_000 → 0`.
8. `payable = net + shipping`.
9. Phép cộng/nhân phải được kiểm tra overflow ở những điểm có thể tràn.

Ví dụ cụ thể:

```text
Sách: 2 × 12.000 = 24.000 xu
Bút:  1 ×  6.000 =  6.000 xu

subtotal = 30.000
discount 10% = 3.000
net = 27.000
shipping = 4.000
payable = 31.000
```

Ta sẽ dùng **31.000 xu** làm expected của một ca tích hợp logic trong lõi. Kết quả được tính **từ quy tắc mô tả trước**, không từ việc chạy code rồi chép ra.

### 5.1. Vì sao cần ghi rõ “sau giảm giá”?

Nếu test phí theo `subtotal=50_000` trong khi policy giảm 10%, giá trị `net=45_000`. Theo hợp đồng đã chọn, **phí = 4.000**, dù subtotal ban đầu đúng ngưỡng miễn phí.

Ca này phát hiện bug phổ biến: tính shipping từ subtotal **trước giảm** dù đặc tả yêu cầu tính **sau giảm**.

### 5.2. Kiểu dữ liệu rõ nghĩa

```java
record LineItem(String sku, long unitPriceCents, int quantity) {}

record Cart(List<LineItem> items) {}

record DiscountPolicy(int percent) {}

record Quote(
    long subtotalCents,
    long discountCents,
    long shippingCents,
    long payableCents
) {}
```

Đây là sơ đồ kiểu tối giản; chương trình đầy đủ ở mục 19 có **compact constructor kiểm tra invariant** và phương thức tính toán. Vì các đầu vào được biểu diễn bằng record, test có thể so sánh `Quote` với expected bằng `equals` theo giá trị.

## 6. Arrange – Act – Assert và cách đặt tên test

Một bài kiểm thử dễ đọc nên có ba giai đoạn:

- **Arrange:** tạo đầu vào với ý nghĩa rõ ràng.
- **Act:** gọi đúng phép tính cần kiểm tra.
- **Assert:** so sánh kết quả với expected được xác định từ hợp đồng.

Ví dụ JUnit Jupiter 5 (giả sử sử dụng lớp `PureFunctionTestingDemo` ở mục 19):

```java
@Test
void shipping_is_free_exactly_at_threshold() {
    // Arrange
    long afterDiscount = 50_000L;

    // Act
    long fee = PureFunctionTestingDemo.shippingFee(afterDiscount);

    // Assert
    assertEquals(0L, fee);
}
```

Tên `shipping_is_free_exactly_at_threshold` nói rõ một **hành vi**. Nếu hàm đổi điều kiện `>=` thành `>`, test sẽ thất bại ngay tại mốc biên.

### 6.1. Tên test thể hiện luật, không chỉ tên phương thức

So sánh:

```text
Test mơ hồ:
  testShippingFee1
  works
  testCase42

Test có ý nghĩa:
  shipping_is_zero_for_empty_order
  shipping_is_charged_one_cent_below_threshold
  shipping_is_free_exactly_at_threshold
  shipping_rejects_negative_subtotal
```

Tên rõ giúp đọc báo cáo CI mà không cần mở implementation để đoán test đang bảo vệ gì.

### 6.2. Một test không nên khẳng định mọi thứ tùy tiện

Một test có thể có nhiều assert nếu chúng cùng kiểm tra **một tình huống nghiệp vụ**:

```java
@Test
void quote_uses_post_discount_amount_for_shipping() {
    // Cart 1 dòng giá 50.000; discount 10% → net 45.000.
    var cart = new PureFunctionTestingDemo.Cart(
        List.of(new PureFunctionTestingDemo.LineItem(
            "BOOK", 50_000L, 1
        ))
    );

    var result = PureFunctionTestingDemo.quote(
        cart,
        new PureFunctionTestingDemo.DiscountPolicy(10)
    );

    assertAll(
        () -> assertEquals(50_000L, result.subtotalCents()),
        () -> assertEquals(5_000L, result.discountCents()),
        () -> assertEquals(4_000L, result.shippingCents()),
        () -> assertEquals(49_000L, result.payableCents())
    );
}
```

Bốn assert cùng mô tả **một phép báo giá**: chúng không làm test trở nên mơ hồ nếu tên và dữ liệu giải thích rõ mục tiêu.

### 6.3. Test nên hỏi “điều gì đúng”, không hỏi “đã gọi nội bộ bao nhiêu lần”

Đối với pure function, ưu tiên **giá trị kết quả và bất biến** thay vì cấu trúc triển khai. Một test kiểm tra phương thức nội bộ được gọi đúng ba lần có thể gãy khi refactor thuật toán, dù kết quả nghiệp vụ vẫn đúng.

Mock/spy có ích ở **ranh giới tương tác** như gửi email đúng một lần, nhưng không nên thay thế việc kiểm tra đầu ra có ý nghĩa của hàm thuần.

## 7. JUnit 5: kiểm tra nhiều lớp dữ liệu bằng parameterized tests

Với một luật như phí giao hàng, nhiều ca có cùng cấu trúc. Thay vì sao chép năm phương thức test, dùng `@ParameterizedTest`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeTest {

    @ParameterizedTest(name = "net={0}, fee={1}")
    @CsvSource({
        "0, 0",
        "1, 4000",
        "49999, 4000",
        "50000, 0",
        "50001, 0"
    })
    void shipping_fee_follows_threshold(
        long netCents,
        long expectedFeeCents
    ) {
        assertEquals(
            expectedFeeCents,
            PureFunctionTestingDemo.shippingFee(netCents)
        );
    }
}
```

Các dòng của bảng tạo ra những lời gọi test độc lập. Một lần thất bại có thể chỉ ra ngay input nào làm sai quy tắc.

### 7.1. Khi nào không nên dùng CSV?

Nếu input gồm `Cart` nhiều dòng, policy và expected `Quote`, CSV chứa chuỗi mã hóa phức tạp sẽ khó hiểu. Khi đó `@MethodSource` hoặc các fixture builder rõ nghĩa phù hợp hơn:

```java
static Stream<Arguments> quoteCases() {
    return Stream.of(
        Arguments.of(
            new PureFunctionTestingDemo.Cart(List.of()),
            new PureFunctionTestingDemo.DiscountPolicy(10),
            new PureFunctionTestingDemo.Quote(0, 0, 0, 0)
        ),
        Arguments.of(
            new PureFunctionTestingDemo.Cart(
                List.of(new PureFunctionTestingDemo.LineItem(
                    "BOOK", 30_000L, 1
                ))
            ),
            new PureFunctionTestingDemo.DiscountPolicy(10),
            new PureFunctionTestingDemo.Quote(
                30_000L, 3_000L, 4_000L, 31_000L
            )
        )
    );
}
```

Đây là **phương thức cung cấp tham số** cho JUnit; cần import `org.junit.jupiter.params.provider.Arguments`, `java.util.stream.Stream` và `java.util.List`, rồi liên kết bằng `@MethodSource("quoteCases")`. Không chạy riêng snippet này như một chương trình main.

### 7.2. Data-driven test không được sao chép lỗi

Nếu một bảng expected được sinh từ `quote(cart, policy)` của chính hệ thống đang kiểm tra, toàn bộ ca có thể cùng “hợp thức hóa” một bug. **Nguồn expected phải độc lập và đáng tin cậy**.

## 8. Kiểm thử phương thức thuần trên value object

Trong OOP, một phương thức instance cũng có thể thuần nếu receiver là giá trị bất biến. Mô hình:

```text
line.totalCents()  ≈  totalCents(line)
```

Ví dụ `LineItem`:

```java
record LineItem(String sku, long unitPriceCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitPriceCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Dòng hàng sai");
        }
    }

    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

Các ca có ý nghĩa:

| Trường hợp | Input | Expected |
| --- | --- | --- |
| Một sản phẩm | `(price=12_000, qty=1)` | `12_000` |
| Nhiều sản phẩm | `(price=12_000, qty=3)` | `36_000` |
| Hàng miễn phí | `(price=0, qty=3)` | `0` |
| Số lượng sai | `qty=0` | `IllegalArgumentException` |
| Đơn giá âm | `price=-1` | `IllegalArgumentException` |
| SKU rỗng | `sku=""` | `IllegalArgumentException` |
| Phép nhân tràn | `price=Long.MAX_VALUE, qty=2` | `ArithmeticException` |

Phép tính của record không cần stub database. Nhưng vẫn phải kiểm tra **các bất biến trong constructor** để test không vô tình sử dụng input ngoài miền như thể đó là một `LineItem` hợp lệ.

### 8.1. Giá trị bằng nhau không nhất thiết cùng identity

```java
LineItem a = new LineItem("A", 5_000L, 2);
LineItem b = new LineItem("A", 5_000L, 2);

assertEquals(a, b);   // So sánh theo value equality của record.
// assertSame(a, b);   // Không đúng: hai instance khác nhau.
```

Khi kiểm thử kết quả của pure function trả value object, nên kiểm tra **`equals` và nội dung nghiệp vụ**, không đòi tham chiếu phải giống nhau bằng `==`.

### 8.2. Không thử bất biến sâu chỉ bằng một record rỗng

Một `record Cart(List<LineItem> items)` mặc định chỉ giữ tham chiếu đến list. Test cần có ca caller sửa list sau khi tạo Cart. Constructor của Cart phải **defensive copy** để chặn alias nếu hợp đồng yêu cầu snapshot bất biến.

## 9. Kiểm thử dữ liệu rỗng, null và tiền điều kiện

Pure function không mặc định là **hàm toàn phần** (*total function*) trên mọi giá trị kiểu Java. Một phương thức có thể yêu cầu đầu vào khác null hoặc giá trị trong miền hợp lệ; khi vi phạm nó có thể ném exception đã định nghĩa.

### 9.1. Trường hợp rỗng không phải null

Ví dụ:

```java
Cart empty = new Cart(List.of());
```

Nếu giỏ rỗng là trường hợp hợp lệ, expected là:

```text
subtotal = 0
discount = 0
shipping = 0
payable = 0
```

Khác với:

```java
// new Cart(null)
```

vốn không hợp lệ theo constructor dùng `List.copyOf`. Một test tốt **phân biệt dữ liệu hợp lệ nhưng rỗng** với **vi phạm điều kiện của API**.

### 9.2. Kiểm thử exception bằng loại lỗi chính xác

Trong JUnit Jupiter:

```java
@Test
void negative_shipping_base_is_rejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> PureFunctionTestingDemo.shippingFee(-1L)
    );
}
```

Không viết:

```java
// Dễ che lỗi:
// assertThrows(Exception.class, () -> shippingFee(-1L));
```

vì test quá rộng có thể chấp nhận một loại exception khác không đúng hợp đồng.

Nếu nội dung thông báo lỗi là một phần của API công khai, có thể kiểm tra thông điệp hoặc mã lỗi có kiểu. Nếu không, tránh assert vào chuỗi thông báo dễ thay đổi khi dịch ngôn ngữ hoặc refactor.

### 9.3. Kiểm thử overflow là kiểm thử hợp đồng số học

```java
@Test
void line_total_reports_overflow() {
    var item = new PureFunctionTestingDemo.LineItem(
        "MAX", Long.MAX_VALUE, 2
    );

    assertThrows(
        ArithmeticException.class,
        item::totalCents
    );
}
```

Điều này phát hiện việc vô tình thay `Math.multiplyExact` bằng phép `*` im lặng tràn số. Nếu sản phẩm muốn trả một `Result<Money, Overflow>` thay vì exception, expected phải đổi theo **hợp đồng thiết kế**, không theo tên hàm.

### 9.4. Giá trị đặc biệt khác vắng mặt

`Optional.of(0)` là một Optional **có giá trị**, không giống `Optional.empty()`. Tương tự, `""` là chuỗi khác null, `Double.NaN` là một giá trị `double` đặc biệt, không phải “không có số”.

Test cần phân biệt **giá trị hợp lệ ở biên** với **absence** và **invalid input**.

## 10. Kiểm thử Optional, Result và các biến thể dữ liệu

Một hàm trong FP thường trả kiểu mang **ngữ cảnh** thay vì giá trị nguyên thủy, ví dụ `Optional<T>` hay `Result<T,E>`.

### 10.1. Optional: có giá trị và không có giá trị

```java
static Optional<String> nickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
```

Bảng expected:

| Input | Kết quả |
| --- | --- |
| `null` | `Optional.empty()` |
| `""` | `Optional.empty()` |
| `"   "` | `Optional.empty()` |
| `" An "` | `Optional.of("An")` |
| `"Bình"` | `Optional.of("Bình")` |

Ví dụ JUnit:

```java
assertEquals(Optional.empty(), nickname(null));
assertEquals(Optional.empty(), nickname("  "));
assertEquals(Optional.of("An"), nickname(" An "));
```

Test bằng `equals` là đủ. Không nên dùng `Optional.get()` nếu chưa kiểm tra có giá trị; test không nên tự gây `NoSuchElementException` ở bước assert khi mục đích là kiểm tra nhánh empty.

### 10.2. Result: kiểm tra cả biến thể và payload

Giả sử dùng Java 17:

```java
sealed interface ParseResult
    permits Parsed, Invalid {}

record Parsed(int value) implements ParseResult {}

record Invalid(String reason) implements ParseResult {}
```

Một parser trả `Parsed(12)` cho `"12"` và `Invalid("NOT_NUMBER")` cho `"x"`. Test nên kiểm tra **cả loại biến thể lẫn dữ liệu**:

```java
assertEquals(new Parsed(12), parse("12"));
assertEquals(new Invalid("NOT_NUMBER"), parse("x"));
```

Nếu test chỉ gọi `assertTrue(parse("x") instanceof Invalid)`, nó không kiểm tra reason có đúng nghĩa hay không. Nếu hằng mã lỗi là phần của hợp đồng, kiểm tra nó.

### 10.3. Mỗi nhánh lỗi có ý nghĩa khác nhau

Một parser có thể phân biệt:

- Input thiếu: `MISSING`.
- Không phải số: `NOT_NUMBER`.
- Số ngoài miền: `OUT_OF_RANGE`.

Nếu nghiệp vụ cần thông báo ba nguyên nhân, test cả ba. Không đổi tất cả thành `Optional.empty()` chỉ vì một kiểu Optional đơn giản hơn: nó **làm mất chi tiết đầu ra quan trọng**.

### 10.4. Kiểm thử quy luật map/flatMap

Với Optional và hàm thuần có kiểu đúng, ta có thể kiểm tra những bất biến:

```java
Optional<Integer> source = Optional.of(5);
Function<Integer, Integer> f = n -> n + 2;
Function<Integer, Integer> g = n -> n * 3;

assertEquals(
    source.map(f).map(g),
    source.map(f.andThen(g))
);

assertEquals(
    source,
    source.map(Function.identity())
);
```

Đây là **kiểm thử vài mẫu** của luật Functor; không phải bằng chứng toán học cho mọi đối tượng/callback có side effect. Với `flatMap`, cần dùng các hàm trả `Optional` và tránh mapper trả null trái hợp đồng.

## 11. Property-based testing: từ ví dụ cụ thể đến tính chất tổng quát

Test dựa trên ví dụ:

```text
shippingFee(49_999) = 4_000
shippingFee(50_000) = 0
```

là quan trọng, đặc biệt ở điểm biên. **Property-based testing** bổ sung góc nhìn: thay vì chỉ kiểm tra vài expected cố định, ta xác định **mệnh đề phải đúng cho nhiều đầu vào hợp lệ**.

Với báo giá không tràn số:

```text
discount >= 0
discount <= subtotal

net = subtotal - discount
payable = net + shipping

shipping ∈ {0, 4_000}
```

Với `DiscountPolicy(0)`, discount luôn `0`; với `DiscountPolicy(100)`, discount bằng subtotal trong miền phép nhân không tràn.

### 11.1. Tính chất phải mạnh hơn “gọi hàm rồi thấy không lỗi”

```java
// Yếu:
// for (...) {
//     quote(cart, policy);
// }
```

Test chỉ biết hàm không ném exception trên một số input; nó không kiểm tra số tiền có đúng không. Tốt hơn:

```java
Quote q = quote(cart, policy);

assertTrue(q.discountCents() >= 0);
assertTrue(q.discountCents() <= q.subtotalCents());
assertEquals(
    q.subtotalCents() - q.discountCents() + q.shippingCents(),
    q.payableCents()
);
```

Đây là các invariant hỗ trợ kiểm tra. **Không thay thế hoàn toàn example tests**: nếu cả subtotal và discount cùng tính sai theo một bug, một số quan hệ vẫn có thể đúng. Vì vậy luôn kết hợp với ca có expected tính tay.

### 11.2. Sinh dữ liệu phải tuân theo miền hợp lệ

Một vòng sinh test đơn giản (không cần thư viện ngoài) có thể dùng seed cố định:

```java
Random random = new Random(2026L);

for (int i = 0; i < 1_000; i++) {
    long price = random.nextInt(1, 100_001);
    int quantity = random.nextInt(1, 101);
    int percent = random.nextInt(0, 101);

    Cart cart = new Cart(List.of(
        new LineItem("SKU-" + i, price, quantity)
    ));
    DiscountPolicy policy = new DiscountPolicy(percent);

    Quote q = quote(cart, policy);

    if (q.discountCents() > q.subtotalCents()) {
        throw new AssertionError("Giảm giá vượt subtotal");
    }
}
```

Các input được giới hạn để không tràn `long` trong phép nhân/giảm giá của ví dụ. Seed `2026L` giúp tái hiện bộ dữ liệu khi có lỗi. **Ngẫu nhiên nằm trong test generator**, không phải trong pure function đang kiểm thử.

### 11.3. Dùng framework property-based khi phù hợp

Các thư viện như **jqwik** hoặc **QuickTheories** có thể tạo dữ liệu, tái chạy case và hỗ trợ *shrinking* — tìm một input nhỏ hơn vẫn làm test thất bại. Chúng bổ sung tính năng cho JUnit chứ không phải một phần mặc định của Java.

Ví dụ ý tưởng:

```text
@Property
for all valid Cart, DiscountPolicy:
    discount <= subtotal
    payable = subtotal - discount + shipping
```

Đây là **đặc tả ý tưởng**, không phải một đoạn Java chạy được nếu chưa khai báo arbitraries, generators và dependency tương ứng. Khi dùng framework thật, đảm bảo generator chứa cả **mốc biên** và các dữ liệu có thể gây lỗi, không chỉ các số ở giữa miền.

### 11.4. Shrinking giúp chuyển lỗi khó hiểu thành ví dụ rõ nghĩa

Giả sử một ca ngẫu nhiên phát hiện bug với giỏ 120 dòng. Shrinking có thể tìm giỏ chỉ 1 dòng và một mức giảm cụ thể vẫn gây bug, giúp dễ điều tra.

Nhưng khả năng shrinking phụ thuộc framework, generator và điều kiện dữ liệu. Không mặc định mọi bộ random test tự thu gọn được.

## 12. Metamorphic testing: kiểm tra quan hệ giữa nhiều đầu vào

Đôi khi rất khó biết expected chính xác cho từng input lớn. **Metamorphic testing** kiểm tra quan hệ giữa các đầu vào có liên hệ mà đầu ra phải tuân theo.

### 12.1. Thay đổi thứ tự dòng hàng không đổi tổng

Với giỏ không tràn số và quy tắc tính tổng độc lập thứ tự:

```text
subtotal([A, B, C]) = subtotal([C, A, B])
```

Ví dụ:

```java
List<LineItem> items = List.of(
    new LineItem("A", 1_000L, 2),
    new LineItem("B", 3_000L, 1),
    new LineItem("C", 500L, 3)
);

List<LineItem> reversed = new ArrayList<>(items);
Collections.reverse(reversed);

assertEquals(
    new Cart(items).subtotalCents(),
    new Cart(reversed).subtotalCents()
);
```

Nếu thứ tự thực sự ảnh hưởng đến quy tắc nghiệp vụ (ví dụ áp dụng ưu đãi theo vị trí), không được tự tuyên bố tính chất hoán vị này.

### 12.2. Thêm một dòng hợp lệ làm tổng tăng tương ứng

```text
subtotal(cart.added(item))
    =
subtotal(cart) + item.totalCents()
```

Trong miền không tràn số, đó là một tính chất rất hữu ích để phát hiện bug trong `added` hoặc `subtotalCents`.

### 12.3. Giảm giá 0% là phép đồng nhất trên số tiền trước giảm

```text
discount(subtotal, 0%) = 0
net(subtotal, 0%) = subtotal
```

Tuy nhiên, **payable có thể lớn hơn subtotal** vì còn phí giao hàng. Một test viết `payable == subtotal` cho mọi giỏ 0% là sai theo hợp đồng ví dụ.

### 12.4. Metamorphic relation khác một oracle hoàn chỉnh

Một hàm sai có thể vẫn thỏa một số quan hệ. Ví dụ hàm luôn trả `0` sẽ thỏa “kết quả không thay đổi khi đảo thứ tự” nhưng không trả tổng thực. Vì vậy, dùng **ví dụ có expected cụ thể + tính chất + các ca lỗi** thay vì chỉ chọn một loại test.

## 13. Quy luật đại số giúp tạo test cho hàm hợp thành

Trong Functional Programming, nhiều phép biến đổi có **identity, associativity, composition** hoặc các quy luật của Functor/Monad.

### 13.1. Tính chất identity

Với `Function.identity()`:

```java
Function<String, String> id = Function.identity();

assertEquals("An", id.apply("An"));
```

Ca này đơn giản, chủ yếu minh họa khái niệm. Mạnh hơn là kiểm tra hàm tổng quát có bảo toàn identity:

```java
List<String> source = List.of("A", "B", "C");

assertEquals(
    source,
    source.stream().map(Function.identity()).toList()
);
```

### 13.2. Composition của map

```java
Function<Integer, Integer> addTwo = n -> n + 2;
Function<Integer, Integer> triple = n -> n * 3;

List<Integer> numbers = List.of(1, 2, 3);

List<Integer> separate = numbers.stream()
    .map(addTwo)
    .map(triple)
    .toList();

List<Integer> composed = numbers.stream()
    .map(addTwo.andThen(triple))
    .toList();

assertEquals(separate, composed);
```

Đầu vào được chọn không gây overflow và hai hàm thuần. Với callback có side effect, thời điểm hoặc số lần gọi có thể thay đổi theo pipeline và terminal operation; đừng tùy tiện áp dụng quy luật giá trị như quy luật bảo toàn mọi hành vi bên ngoài.

### 13.3. Associativity trong phép gộp

Phép gộp dùng trong parallel reduction thường cần kết hợp:

```text
combine(combine(a, b), c)
    =
combine(a, combine(b, c))
```

Ví dụ tổng trên miền không tràn:

```java
long a = 10L, b = 20L, c = 30L;

assertEquals(
    Math.addExact(Math.addExact(a, b), c),
    Math.addExact(a, Math.addExact(b, c))
);
```

Tuy nhiên, dấu phẩy động `double` có sai số làm tròn nên không luôn kết hợp bit-for-bit. Nếu tính tổng tiền, cần chọn đơn vị nguyên hoặc `BigDecimal` theo chính sách phù hợp.

### 13.4. Test quy luật không thay thế kiểm tra miền nghiệp vụ

Một parser có thể thỏa một số luật Optional nhưng **vẫn phân loại chuỗi sai**. Test luật của `map` không chứng minh `parse("12")` trả đúng 12 hoặc lỗi `"abc"` có mã chính xác. **Quy luật đại số và hợp đồng nghiệp vụ là hai lớp test bổ sung cho nhau**.

## 14. Kiểm tra không sửa đầu vào và trạng thái bên ngoài

Vì một tiêu chí quan trọng của pure function là không có hiệu ứng ra ngoài, test có thể bổ sung các assert về **non-interference**.

### 14.1. Đầu vào mutable được chụp snapshot trước khi gọi

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem("BOOK", 12_000L, 1));

Cart cart = new Cart(source);
Quote before = quote(cart, new DiscountPolicy(0));

source.add(new LineItem("PEN", 2_000L, 1));

Quote after = quote(cart, new DiscountPolicy(0));

assertEquals(before, after);
assertEquals(1, cart.items().size());
```

Ca này thực chất kiểm tra **defensive copy của Cart**. Một record chỉ có trường final nhưng giữ nguyên list mutable của caller sẽ làm kết quả đổi sau khi caller sửa list gốc.

### 14.2. Transformation thuần không sửa receiver

```java
Cart original = new Cart(List.of());
LineItem pen = new LineItem("PEN", 2_000L, 1);

Cart updated = original.added(pen);

assertEquals(List.of(), original.items());
assertEquals(List.of(pen), updated.items());
```

Nếu một implementation thay `added` bằng sửa list cũ, test sẽ phát hiện vi phạm hợp đồng.

### 14.3. Có thể kiểm tra “không gọi I/O” bằng thiết kế

Đối với một hàm thuần đúng nghĩa, dependency của nó **không có** repository, HTTP client hoặc logger nằm trong thân hàm. Điều mạnh nhất không phải mock một service rồi assert `verifyNoInteractions`, mà là **thiết kế chữ ký chỉ nhận giá trị**, khiến I/O khó lọt vào logic.

Một phép biến đổi dữ liệu có thể vẫn gọi static global hoặc singleton ẩn; trong review/test cần kiểm tra các nguồn phụ thuộc này. Không thể chứng minh tuyệt đối không có side effect bằng một vài test đơn vị.

### 14.4. Chạy test lặp lại không phải bằng chứng tính thuần

```java
assertEquals(quote(cart, policy), quote(cart, policy));
```

Ca này hữu ích để kiểm tra tính xác định trong một tình huống, nhưng một phương thức đọc `System.currentTimeMillis()` cũng có thể tình cờ trả cùng giá trị hai lần. Muốn đánh giá tính thuần, phải xét **hợp đồng và code**, không chỉ quan sát vài lần chạy.

## 15. Thời gian, random và cấu hình: đưa dữ liệu môi trường vào input

Một thiết kế khó kiểm thử:

```java
static boolean expired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

Kết quả phụ thuộc thời gian thực; test phải chờ, có thể flake ở mốc biên và khó chạy lại.

Tách thành hàm thuần:

```java
static boolean expiredAt(Instant deadline, Instant now) {
    Objects.requireNonNull(deadline, "deadline");
    Objects.requireNonNull(now, "now");

    return now.isAfter(deadline);
}
```

Các ca có ý nghĩa:

| Deadline | Now | Expected |
| --- | --- | --- |
| `12:00:00` | `11:59:59` | `false` |
| `12:00:00` | `12:00:00` | `false` |
| `12:00:00` | `12:00:01` | `true` |

Ở đây, quy tắc là **hết hạn sau deadline** (`isAfter`), không phải “tại hoặc sau”; do đó case bằng mốc rất quan trọng.

### 15.1. Lớp ngoài lấy giá trị thời gian

```java
Instant now = clock.instant(); // Hiệu ứng ở lớp ngoài.
boolean shouldExpire = expiredAt(deadline, now);
```

Inject `Clock` giúp kiểm thử application service, nhưng bản thân `clock.instant()` vẫn đọc nguồn trạng thái thời gian. Pure core nhận **`Instant now` đã biết**, không gọi clock trong hàm.

### 15.2. Random cần được kiểm soát bằng input hoặc seed

Một hàm gọi `new Random().nextInt()` bên trong không có kết quả cố định. Đối với test:

- Truyền giá trị ngẫu nhiên đã được sinh ở lớp ngoài vào pure function.
- Hoặc truyền một generator có seed khi **đang kiểm thử logic sử dụng generator** và công bố rõ trạng thái generator không phải phần thuần.
- Trong property-based tests, dùng seed tái tạo và ghi lại counterexample khi thất bại.

### 15.3. Locale, timezone, currency cũng là input quan trọng

`toLowerCase()` có thể phụ thuộc locale mặc định; số tiền có thể phụ thuộc currency và quy tắc rounding; thời gian hiển thị phụ thuộc zone. Một test có ý nghĩa cần **khóa những phụ thuộc này bằng giá trị cụ thể**, ví dụ `Locale.ROOT` hoặc `ZoneId.of("UTC")`, hoặc truyền chúng vào hàm.

## 16. Stream, parallelism và tính xác định trong test

Hàm thuần đặc biệt hữu ích khi từng phần tử của Stream có thể được xử lý độc lập:

```java
List<Quote> sequential = carts.stream()
    .map(cart -> quote(cart, policy))
    .toList();

List<Quote> parallel = carts.parallelStream()
    .map(cart -> quote(cart, policy))
    .toList();

assertEquals(sequential, parallel);
```

Nếu `carts` là List có encounter order, `policy` bất biến và `quote` thuần, kết quả `toList()` bảo toàn encounter order. Tuy nhiên:

- Các callback trong parallel pipeline có thể chạy theo thứ tự khác.
- Hàm thuần có thể ném exception cho input sai; cách xử lý lỗi cần thống nhất.
- Một operation `findAny` có thể chọn phần tử khác so với `findFirst`.
- Nếu reduction dùng combiner không kết hợp, kết quả vẫn có thể phụ thuộc cách chia nhóm.
- Với `double`, sai khác làm tròn có thể xuất hiện khi nhóm phép cộng khác nhau.

### 16.1. Test tránh shared mutable output

Không nên:

```java
List<Quote> shared = new ArrayList<>();

carts.parallelStream()
    .forEach(cart -> shared.add(quote(cart, policy)));
```

`ArrayList` không thread-safe và kết quả có thể thiếu/hỏng. Dùng `map(...).toList()` hoặc collector có hợp đồng đúng. Như vậy, test tập trung vào **đầu ra của phép tính**, không vô tình kiểm thử một race do chính test tạo.

### 16.2. Test song song không chứng minh thread-safety tuyệt đối

Một test `sequential.equals(parallel)` chạy thành công không có nghĩa không còn data race trong mọi lịch chạy. Cần **lý luận về ownership, bất biến, safe publication và API contract**, kết hợp công cụ/test concurrency khi có state chia sẻ.

### 16.3. Với parallel reduction, kiểm tra quy luật gộp

Một collector tùy biến cần supplier trung tính, accumulator/combiner nhất quán và đặc tính chính xác. Test chỉ gọi collector tuần tự có thể không hề chạy combiner. Khi cần, kiểm tra combiner trên các phần dữ liệu **độc lập** và so với expected cuối.

## 17. Chất lượng test: coverage, mutation testing và lỗi giả

### 17.1. Code coverage có ích nhưng chưa đủ

Coverage có thể đo bao nhiêu dòng/nhánh đã được thực thi. Nhưng test thực thi một nhánh mà **không assert đúng đầu ra** vẫn có thể cho coverage cao và bắt lỗi kém.

Ví dụ:

```java
@Test
void visits_all_shipping_branches_without_asserting() {
    shippingFee(0);
    shippingFee(20_000);
    shippingFee(50_000);
}
```

Đoạn này có thể chạy qua các nhánh nhưng **không bảo vệ quy tắc phí**. Một implementation luôn trả `999` vẫn có thể làm test pass.

### 17.2. Mutation testing đo độ nhạy của assertions

Mutation testing tạo những biến thể code sai nhỏ như:

- Đổi `>=` thành `>`.
- Đổi `== 0` thành `!= 0`.
- Đổi `+` thành `-`.
- Bỏ một nhánh validation.
- Trả hằng số thay kết quả tính.

Bộ test tốt nên làm **nhiều mutation sai bị phát hiện**. Ví dụ test `shippingFee(50_000) == 0` sẽ bắt mutation đổi `>= 50_000` thành `> 50_000`.

Công cụ như **PIT** có thể hỗ trợ mutation testing cho Java; cần cài đặt và cấu hình theo dự án. Tỷ lệ mutation bị bắt không chứng minh phần mềm tuyệt đối đúng, và có thể có **equivalent mutants** không thay đổi hành vi quan sát được.

### 17.3. Kỳ vọng không nên phản ánh nhầm bug hiện tại

Một anti-pattern:

```java
long expected = quote(cart, policy).payableCents();
long actual = quote(cart, policy).payableCents();

assertEquals(expected, actual);
```

Test này gần như chỉ so sánh hàm với chính nó; nó không chứng minh expected theo quy tắc. Thay bằng:

```java
Quote actual = quote(cart, policy);
assertEquals(31_000L, actual.payableCents());
```

Kỳ vọng `31_000L` xuất phát từ ví dụ số học đã được mô tả ở mục 5.

### 17.4. Đừng coi snapshot test văn bản là oracle duy nhất

Snapshot của JSON hoặc `toString` có thể hữu ích khi cấu trúc đầu ra lớn. Nhưng nếu chỉ cập nhật snapshot mỗi lần thay đổi implementation, test không còn bảo vệ ý nghĩa nghiệp vụ. Với kết quả quan trọng như tiền thanh toán, hãy assert **các trường và invariant cụ thể**.

## 18. Thiết kế bộ test dễ bảo trì và không flaky

### 18.1. Test độc lập và không phụ thuộc thứ tự chạy

Mỗi test nên tạo input riêng, không sửa dữ liệu test khác dùng chung. Nếu dùng một `static List` mutable để nhiều test thêm phần tử, kết quả có thể phụ thuộc test nào chạy trước, đặc biệt khi framework thực thi song song.

Tốt:

```java
@Test
void empty_cart_has_zero_subtotal() {
    Cart cart = new Cart(List.of());
    assertEquals(0L, cart.subtotalCents());
}
```

Không cần dọn một list toàn cục sau test.

### 18.2. Fixture phải cho thấy dữ liệu quan trọng

Một helper có thể tạo dữ liệu gọn:

```java
static Cart cartOf(LineItem... items) {
    return new Cart(List.of(items));
}
```

Nhưng nếu helper mặc định giảm giá, phí, tiền tệ và trạng thái người dùng mà không rõ, test có thể khó hiểu. Giữ dữ liệu **trực tiếp liên quan đến luật** nhìn thấy ở chỗ assert.

### 18.3. Không phụ thuộc thời gian thực

Tránh:

```java
Thread.sleep(1000);
assertTrue(expired(Instant.now().minusMillis(1)));
```

Test trên có thể chậm, flake và kiểm tra một hàm có phụ thuộc thời gian. Với pure function `expiredAt(deadline, now)`, kiểm tra mốc chính xác bằng hai giá trị `Instant` cố định.

### 18.4. Không lạm dụng tolerance

Với giá lưu bằng `long cents`, nên kiểm tra **bằng nhau chính xác**. Với kết quả tính toán dấu phẩy động, dùng tolerance được lựa chọn theo độ chính xác mong muốn:

```java
assertEquals(0.3, 0.1 + 0.2, 1e-12);
```

Đừng đặt tolerance quá lớn chỉ để test pass; và đừng áp dụng phép so sánh “xấp xỉ” cho tiền nguyên cent nếu hợp đồng yêu cầu khớp tuyệt đối.

### 18.5. Ưu tiên test ở ranh giới domain

Các test quan trọng thường gắn với **lời hứa công khai của phương thức**: tiền phải trả, điều kiện được miễn phí, kiểu lỗi, kết quả khi input rỗng, tính không sửa input. Không buộc test phụ thuộc vào cách code chia thành bao nhiêu helper private, trừ khi chúng biểu diễn một hợp đồng đáng kiểm tra riêng.

## 19. Chương trình Java 17+ hoàn chỉnh: pure pricing và test không dùng framework

Đặt toàn bộ mã sau vào tệp `PureFunctionTestingDemo.java`. Nó có thể được biên dịch/chạy bằng JDK 17+; các phép kiểm tra dùng `AssertionError` để minh họa rõ **input, expected và hành vi lỗi** mà không cần JUnit.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class PureFunctionTestingDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity <= 0) {
                throw new IllegalArgumentException(
                    "Dòng hàng không hợp lệ"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Cart(List<LineItem> items) {
        Cart {
            items = List.copyOf(items);
        }

        long subtotalCents() {
            long sum = 0L;

            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }

            return sum;
        }

        Cart added(LineItem item) {
            Objects.requireNonNull(item, "item");

            List<LineItem> updated = new ArrayList<>(items);
            updated.add(item);

            return new Cart(updated);
        }
    }

    record DiscountPolicy(int percent) {
        DiscountPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Phần trăm ngoài miền 0-100"
                );
            }
        }

        long discountCents(long subtotal) {
            if (subtotal < 0) {
                throw new IllegalArgumentException(
                    "Tổng tiền âm"
                );
            }

            // Quy tắc mẫu: làm tròn xuống theo chia nguyên.
            // Nhân có thể báo ArithmeticException khi tràn.
            return Math.multiplyExact(
                subtotal, percent
            ) / 100L;
        }
    }

    record Quote(
        long subtotalCents,
        long discountCents,
        long shippingCents,
        long payableCents
    ) {}

    static long shippingFee(long netCents) {
        if (netCents < 0) {
            throw new IllegalArgumentException(
                "Số tiền tính phí âm"
            );
        }

        if (netCents == 0 || netCents >= 50_000L) {
            return 0L;
        }

        return 4_000L;
    }

    static Quote quote(
        Cart cart,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(policy, "policy");

        long subtotal = cart.subtotalCents();
        long discount = policy.discountCents(subtotal);
        long net = Math.subtractExact(subtotal, discount);
        long shipping = shippingFee(net);
        long payable = Math.addExact(net, shipping);

        return new Quote(
            subtotal, discount, shipping, payable
        );
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void expectIllegalArgument(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }

        throw new AssertionError(
            "Mong đợi IllegalArgumentException"
        );
    }

    static void expectArithmetic(Runnable action) {
        try {
            action.run();
        } catch (ArithmeticException expected) {
            return;
        }

        throw new AssertionError(
            "Mong đợi ArithmeticException"
        );
    }

    public static void main(String[] args) {
        // 1) Bảng điểm biên của shipping.
        long[][] shippingCases = {
            {0L, 0L},
            {1L, 4_000L},
            {49_999L, 4_000L},
            {50_000L, 0L},
            {50_001L, 0L}
        };

        for (long[] sample : shippingCases) {
            long actual = shippingFee(sample[0]);

            check(actual == sample[1],
                "Sai phí giao hàng cho " + sample[0]);
        }

        expectIllegalArgument(() -> shippingFee(-1L));

        // 2) Ca nghiệp vụ có expected tính tay.
        Cart cart = new Cart(List.of(
            new LineItem("BOOK", 12_000L, 2),
            new LineItem("PEN", 6_000L, 1)
        ));

        DiscountPolicy tenPercent = new DiscountPolicy(10);

        Quote expected = new Quote(
            30_000L, 3_000L, 4_000L, 31_000L
        );

        Quote actual = quote(cart, tenPercent);

        check(actual.equals(expected),
            "Báo giá hai dòng không đúng");

        // 3) Giảm giá có thể làm net rơi xuống dưới ngưỡng.
        Cart threshold = new Cart(List.of(
            new LineItem("BOOK", 50_000L, 1)
        ));

        Quote afterDiscount = quote(threshold, tenPercent);

        check(afterDiscount.equals(new Quote(
            50_000L, 5_000L, 4_000L, 49_000L
        )), "Phí phải tính trên net");

        // 4) Ca rỗng: giỏ rỗng không có tiền hoặc phí.
        check(quote(
            new Cart(List.of()), tenPercent
        ).equals(new Quote(0, 0, 0, 0)),
            "Giỏ rỗng sai");

        // 5) Policy 100%: net=0 nên không thu shipping.
        check(quote(
            cart, new DiscountPolicy(100)
        ).equals(new Quote(
            30_000L, 30_000L, 0, 0
        )), "Policy 100% sai");

        // 6) Không thay đổi Cart cũ khi thêm dòng hàng.
        Cart original = new Cart(List.of());
        Cart updated = original.added(
            new LineItem("A", 1_000L, 1)
        );

        check(original.items().isEmpty(),
            "Cart cũ đã bị sửa");
        check(updated.items().size() == 1,
            "Cart mới thiếu dòng");

        // 7) Defensive copy trước mutation của caller.
        List<LineItem> draft = new ArrayList<>();
        draft.add(new LineItem("A", 1_000L, 1));

        Cart snapshot = new Cart(draft);
        draft.add(new LineItem("B", 2_000L, 1));

        check(snapshot.items().size() == 1,
            "Snapshot đã bị ảnh hưởng bởi alias");

        // 8) Tiền điều kiện và số học.
        expectIllegalArgument(
            () -> new DiscountPolicy(101)
        );
        expectIllegalArgument(
            () -> new LineItem("BAD", -1L, 1)
        );
        expectArithmetic(
            () -> new LineItem(
                "MAX", Long.MAX_VALUE, 2
            ).totalCents()
        );

        System.out.println("PASS: all meaningful cases");
        System.out.println(actual);
    }
}
```

Đầu ra mong đợi:

```text
PASS: all meaningful cases
Quote[subtotalCents=30000, discountCents=3000, shippingCents=4000, payableCents=31000]
```

### 19.1. Vì sao test ở chương trình này mạnh hơn chỉ chạy main?

Chương trình không chỉ in báo giá mà còn có **bộ oracle cụ thể**:

- 5 điểm quan trọng về phí, gồm đúng ngưỡng.
- Một ca hai dòng có expected độc lập.
- Một ca sau giảm giá làm thay đổi ngưỡng phí.
- Giỏ rỗng và giảm giá 100%.
- Kiểm tra giỏ cũ không bị sửa, bản sao không bị alias.
- Kiểm tra loại lỗi cho đầu vào sai và phép nhân tràn.

Mỗi kiểm tra bảo vệ một quyết định đã nêu trong hợp đồng, dù chúng chỉ là **một bộ ví dụ**, không chứng minh đúng với mọi input có thể có.

### 19.2. Vì sao không cần mock?

`shippingFee`, `DiscountPolicy.discountCents`, `Cart.subtotalCents` và `quote` không gọi cơ sở dữ liệu hoặc đọc đồng hồ. Chúng nhận/đọc các giá trị bất biến và trả giá trị mới. Do đó, test chỉ tạo dữ liệu trong bộ nhớ rồi so sánh expected.

### 19.3. Những giới hạn chủ đích của ví dụ

- Không có transaction thanh toán hay tồn kho.
- Không có tiền tệ hoặc quy tắc thuế của một quốc gia cụ thể.
- Chính sách phần trăm nguyên có thể làm tròn xuống, nhưng multiplication có thể overflow; ứng dụng thực cần chọn miền hoặc kiểu số thích hợp.
- Một số thông điệp lỗi sử dụng exception, không phải kiểu `Result` có mã lỗi.
- Chưa chạy performance benchmark hoặc property-based framework.
- Không được kết luận sản phẩm đã “QA xong” chỉ vì chương trình minh họa tự kiểm thử thành công.

## 20. Bộ kiểm thử JUnit 5 tham khảo cho chương trình trên

Các ví dụ ở phần này thuộc **tệp test riêng**. Chúng cần JUnit Jupiter trên classpath, và đặt cùng package với `PureFunctionTestingDemo` nếu muốn truy cập các thành phần không public của ví dụ.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.MethodSource;

class PureFunctionTestingDemoTest {

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "1, 4000",
        "49999, 4000",
        "50000, 0",
        "50001, 0"
    })
    void shipping_fee_matches_business_table(
        long netCents,
        long expected
    ) {
        assertEquals(
            expected,
            PureFunctionTestingDemo.shippingFee(netCents)
        );
    }

    @Test
    void shipping_rejects_negative_net() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PureFunctionTestingDemo.shippingFee(-1L)
        );
    }

    static Stream<Arguments> quoteExamples() {
        return Stream.of(
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of()),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(0, 0, 0, 0)
            ),
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of(
                    new PureFunctionTestingDemo.LineItem(
                        "BOOK", 12_000L, 2
                    ),
                    new PureFunctionTestingDemo.LineItem(
                        "PEN", 6_000L, 1
                    )
                )),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(
                    30_000L, 3_000L, 4_000L, 31_000L
                )
            ),
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of(
                    new PureFunctionTestingDemo.LineItem(
                        "BOOK", 50_000L, 1
                    )
                )),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(
                    50_000L, 5_000L, 4_000L, 49_000L
                )
            )
        );
    }

    @ParameterizedTest
    @MethodSource("quoteExamples")
    void quote_follows_contract(
        PureFunctionTestingDemo.Cart cart,
        PureFunctionTestingDemo.DiscountPolicy policy,
        PureFunctionTestingDemo.Quote expected
    ) {
        assertEquals(
            expected,
            PureFunctionTestingDemo.quote(cart, policy)
        );
    }

    @Test
    void cart_add_creates_a_new_value() {
        var original =
            new PureFunctionTestingDemo.Cart(List.of());

        var item = new PureFunctionTestingDemo.LineItem(
            "A", 1_000L, 1
        );

        var updated = original.added(item);

        assertAll(
            () -> assertEquals(List.of(), original.items()),
            () -> assertEquals(List.of(item), updated.items())
        );
    }

    @Test
    void large_quantity_reports_overflow() {
        var item = new PureFunctionTestingDemo.LineItem(
            "MAX", Long.MAX_VALUE, 2
        );

        assertThrows(ArithmeticException.class,
            item::totalCents);
    }
}
```

### 20.1. Cách đọc bộ test

- `@CsvSource` bảo vệ luật phí tại các lớp tương đương và mốc biên.
- `@MethodSource` đưa vào những cấu trúc dữ liệu nghiệp vụ nhiều trường có **expected Quote** dễ kiểm tra.
- `assertThrows` ghi rõ lỗi ngoài miền hoặc tràn số.
- `assertAll` kiểm tra trạng thái cũ và mới thuộc **cùng một tình huống bất biến**.
- Không có mock vì phép tính thuần không phụ thuộc hạ tầng.
- Các test chạy độc lập: mỗi test tự tạo input và không sửa `static` mutable state bên ngoài.

### 20.2. Vẫn nên bổ sung gì?

Một bộ test sản xuất có thể thêm:

- Test phần trăm 0 và 100 tại nhiều mức tổng.
- Test một dòng miễn phí và nhiều dòng có thứ tự khác nhau.
- Test `LineItem.quantity=0`, SKU null/rỗng và tham số Cart null.
- Test tổng nhiều dòng bị `Math.addExact` báo overflow.
- Test property-based trên miền hợp lệ.
- Test không làm đổi danh sách caller đưa vào Cart.
- Nếu business rules thay đổi, cập nhật **hợp đồng và oracle có lý do** trước khi sửa implementation.

## 21. Những nhầm lẫn phổ biến

1. **“Hàm thuần không cần test vì luôn cho cùng kết quả.”** Sai: nó vẫn có thể tính sai quy tắc, xử lý sai biên hoặc tràn số.
2. **“Có một happy path là đủ.”** Sai: phải xét lớp dữ liệu, biên, lỗi và các tương tác điều kiện.
3. **“Expected có thể tính bằng chính hàm đang test.”** Sai: đó thường là test tautology, không xác minh hợp đồng.
4. **“Input càng lớn càng tốt.”** Không: mốc biên có ý nghĩa thường mạnh hơn một số lớn tùy tiện.
5. **“Test chỉ cần biết không ném exception.”** Chưa đủ: phải assert đầu ra hoặc invariant thích hợp.
6. **“100% line coverage chứng minh đúng.”** Sai: code được chạy chưa chắc đã được kiểm tra bằng oracle mạnh.
7. **“Dữ liệu rỗng và null là cùng một trạng thái.”** Sai: API có thể chấp nhận giỏ rỗng nhưng từ chối Cart null.
8. **“Optional.empty và Optional.of(0) là như nhau.”** Sai: absence khác một giá trị hiện diện bằng 0.
9. **“Một record không thể bị ảnh hưởng bởi mutable list bên trong.”** Sai: record không bất biến sâu nếu thiếu defensive copy.
10. **“Kết quả là record thì dùng assertSame.”** Thường sai: dùng value equality, không yêu cầu cùng instance.
11. **“Pure function không bao giờ ném exception.”** Không: có thể có tiền điều kiện hoặc báo overflow; cần nêu chính sách lỗi.
12. **“Mọi exception đều có thể gộp vào assertThrows(Exception.class).”** Sai: loại lỗi là một phần ý nghĩa hợp đồng.
13. **“Chỉ cần property-based test, bỏ hết ví dụ cụ thể.”** Không: properties có thể yếu hoặc không phân biệt cùng một bug.
14. **“Random testing luôn tìm được mọi bug.”** Không: phụ thuộc generator, miền, seed và tính chất đã định nghĩa.
15. **“Kiểm tra một invariant tự động chứng minh mọi trường đúng.”** Sai: nhiều trường có thể cùng sai mà vẫn thỏa quan hệ.
16. **“Mutation testing pass hoàn toàn thì code đúng tuyệt đối.”** Không: chỉ đo một lớp thay đổi giả định, còn nhiều lỗi và equivalent mutants.
17. **“Hàm có `Clock` inject là thuần.”** Không nếu nó gọi `clock.instant()` bên trong; truyền `Instant` cụ thể vào lõi rõ hơn.
18. **“Test thuần nên đợi Thread.sleep để kiểm tra thời gian.”** Không cần; dùng thời điểm cố định và ca biên.
19. **“Stream.map luôn thuần.”** Sai: callback có thể ghi log hoặc sửa state ngoài.
20. **“Parallel test pass một lần chứng minh thread-safe.”** Không: cần phân tích concurrency contract và kiểm thử riêng trạng thái chia sẻ.
21. **“Để test nhanh nên chia sẻ một fixture mutable toàn cục.”** Dễ gây phụ thuộc thứ tự/chạy song song; tạo fixture độc lập.
22. **“Pure unit test thay thế hết integration test.”** Sai: I/O, giao dịch, retry và authorization cần các kiểm thử khác.
23. **“Tự thêm test cho helper private đủ chứng minh API public.”** Không: test quan trọng phải bám hợp đồng quan sát được.
24. **“Khi refactor, cứ sửa expected theo output mới.”** Sai: chỉ đổi expected khi yêu cầu nghiệp vụ đã đổi, không chạy theo bug implementation.

## 22. Bài tập thực hành

**Bài 1 — Test có ý nghĩa.** Với luật phí giao hàng ở mục 3, hãy viết năm ca có expected và nêu vì sao từng ca quan trọng hơn việc chọn năm số dương ngẫu nhiên.

**Bài 2 — Chọn biên.** Nếu ngưỡng miễn phí đổi từ 50.000 sang 75.000 xu, những case nào phải thay đổi? Viết ba input sát ngưỡng.

**Bài 3 — Oracle độc lập.** Một test viết `expected = quote(cart,policy)` rồi so `actual = quote(cart,policy)`. Hãy giải thích vấn đề và thay bằng một expected được tính tay.

**Bài 4 — Bảng phân lớp.** Với `DiscountPolicy(percent)` chấp nhận 0–100, chia các lớp input và chọn đại diện kiểm tra constructor.

**Bài 5 — Hàm toàn phần.** Cho `divide(a,b)` ném lỗi khi `b=0`. Viết test đúng loại exception; nếu muốn diễn đạt lỗi thành sealed result, expected sẽ đổi như thế nào?

**Bài 6 — Optional.** Hàm chuẩn hóa nickname nhận null, chuỗi rỗng, whitespace hoặc tên hợp lệ. Hãy viết bảng input → `Optional<String>` và ba assert quan trọng.

**Bài 7 — Giảm giá và phí.** Giỏ có subtotal 50.000 xu, giảm 10%. Phí tính trên net. Tính và assert toàn bộ `Quote`, giải thích bug nào bị bắt.

**Bài 8 — Quy luật tổng.** Viết test metamorphic rằng đảo thứ tự dòng hàng không thay đổi `subtotalCents` trong miền không tràn.

**Bài 9 — Bất biến đầu vào.** Viết test tạo `Cart` từ một `ArrayList`, sửa list nguồn sau đó và assert Cart không đổi.

**Bài 10 — Property.** Viết ba tính chất cần đúng cho mọi `Quote` hợp lệ trong miền không tràn, và giải thích vì sao vẫn cần ít nhất một ca với expected cụ thể.

**Bài 11 — Overflow.** Đặt `unitPriceCents=Long.MAX_VALUE` và `quantity=2`. Khi dùng `Math.multiplyExact`, expected là gì? Vì sao test chỉ cần xác nhận giá trị lớn bất kỳ là không đủ?

**Bài 12 — Time.** Tách hàm `expired(deadline)` dùng `Instant.now()` thành `expiredAt(deadline,now)`. Viết test trước, bằng và sau deadline.

**Bài 13 — JUnit.** Viết `@ParameterizedTest` với `@CsvSource` cho các ngưỡng phí. Khi nào nên chuyển sang `@MethodSource`?

**Bài 14 — Kết quả có kiểu.** Với `Parsed(int) | Invalid(reason)`, đề xuất hai ca mà test chỉ kiểm tra `instanceof Invalid` là quá yếu.

**Bài 15 — Mutation.** Dự đoán những test sẽ thất bại khi đổi điều kiện `net >= 50_000` thành `net > 50_000`. Nếu không test nào thất bại, bộ test thiếu gì?

**Bài 16 — Pure vs integration.** Một ứng dụng lấy `DiscountPolicy` từ database, gọi `quote` rồi lưu đơn. Việc nào thuộc pure unit test, việc nào cần integration test?

**Bài 17 — Parallel.** So sánh `carts.stream().map(quote).toList()` và `carts.parallelStream().map(quote).toList()` khi `quote` thuần và input ordered. Vì sao test kết quả giống nhau không chứng minh toàn bộ hệ thống concurrent an toàn?

**Bài 18 — Thiết kế bộ test.** Lập một kế hoạch test tối thiểu cho báo giá: bảng input–expected, ca exception, bất biến Cart, property-based và kiểm thử lỗi của lớp lưu DB. Phân loại unit test và integration test.

### Gợi ý đáp án

- **Bài 1:** `0→0`, `1→4000`, `49999→4000`, `50000→0`, `50001→0`; thêm `-1→IllegalArgumentException` nếu kiểm tra miền âm. Các ca bảo vệ rỗng, dương, trước/tại/sau ngưỡng.
- **Bài 2:** `74999`, `75000`, `75001`, và cập nhật các expected phụ thuộc ngưỡng; kiểm tra cả điều kiện rỗng.
- **Bài 3:** Expected phải lấy từ hợp đồng, ví dụ giỏ 30.000 giảm 10%, net 27.000, phí 4.000 → `Quote(30000,3000,4000,31000)`.
- **Bài 4:** Ngoài miền dưới 0, hợp lệ 0, hợp lệ 1–99, hợp lệ 100, ngoài miền trên 100. Kiểm tra `-1`/`101` ném `IllegalArgumentException`.
- **Bài 5:** `assertThrows(ArithmeticException.class, () -> divide(10,0))`; với sealed result, kiểm tra `DivideByZero` thay vì exception.
- **Bài 6:** `null`, `""` và `"   "` → empty; `" An "` → `Optional.of("An")`. Assert theo `equals`, không gọi `get()` trên empty.
- **Bài 7:** Subtotal 50.000, discount 5.000, net 45.000, shipping 4.000, payable 49.000; bắt lỗi tính shipping trước discount.
- **Bài 8:** Tạo hai Cart chứa cùng phần tử nhưng đảo thứ tự; `assertEquals(a.subtotalCents(), b.subtotalCents())` với dữ liệu không overflow.
- **Bài 9:** Dùng `List.copyOf` trong Cart; sau khi sửa list caller, `cart.items()` và `subtotalCents()` không đổi.
- **Bài 10:** `0<=discount<=subtotal`; `shipping∈{0,4000}`; `payable=subtotal-discount+shipping` trong miền không tràn. Test ví dụ tính tay bắt lỗi hai trường cùng sai.
- **Bài 11:** `ArithmeticException`; dùng input vừa vượt miền để đảm bảo overflow được phát hiện, không chỉ lấy một số lớn bất kỳ.
- **Bài 12:** `now<deadline → false`; `now=deadline → false`; `now>deadline → true` theo quy tắc `isAfter`.
- **Bài 13:** `@CsvSource` cho dữ liệu nguyên thủy; `@MethodSource` khi input gồm record/list hoặc expected phức tạp.
- **Bài 14:** Input rỗng cần mã `MISSING` và chuỗi `"abc"` cần `NOT_NUMBER`; kiểm tra payload reason, không chỉ type `Invalid`.
- **Bài 15:** Test `net=50000→shipping0` thất bại khi đổi `>=` thành `>`; nếu không có test đó, thiếu boundary test.
- **Bài 16:** Pure unit test cho tính giá dựa trên Cart/Policy; integration test cho đọc policy, quyền truy cập, lưu đơn, retry/transaction.
- **Bài 17:** Với `List` có order và mapper thuần, `toList` bảo toàn kết quả theo encounter order; shared state/DB/transaction ngoài core vẫn cần chứng minh và test riêng.
- **Bài 18:** Unit tests: ngưỡng/rỗng/lỗi số học, expected Quote, bất biến input, properties; integration tests: dữ liệu policy từ DB, xung đột khi lưu, rollback, retry và idempotency.

## Kết luận

**Kiểm thử hàm thuần bằng đầu vào và đầu ra có ý nghĩa** bắt đầu từ hợp đồng: hiểu giá trị nào hợp lệ, mốc biên nào quan trọng, đầu ra nào thực sự đúng theo quy tắc, và lỗi nào cần được diễn đạt. Khi đầu vào ổn định và không có tác dụng phụ ẩn, test thường trở thành phép so sánh rõ ràng giữa **một input được chọn có chủ đích** và **một expected output có thể giải thích độc lập với implementation**.

Để bộ test mạnh, hãy kết hợp **ví dụ tính tay, phân lớp tương đương, kiểm tra ranh giới, exception/invariant, tính không sửa dữ liệu, property-based testing và các quy luật đại số**. Dùng JUnit parameterized tests để giảm lặp nhưng không làm mất ý nghĩa từng ca. Đừng nhầm coverage cao, nhiều random case hay một lần chạy parallel thành bằng chứng đúng tuyệt đối.

Trong thiết kế Functional Programming thực dụng, **functional core** chứa những phép biến đổi có thể test bằng giá trị, còn **imperative shell** thực hiện I/O, đồng bộ và commit cần được kiểm thử tích hợp theo hợp đồng của nó. Sự phân chia đó giúp logic nghiệp vụ vừa **dễ suy luận**, vừa **dễ phát hiện sai lệch** khi yêu cầu hoặc implementation thay đổi.
