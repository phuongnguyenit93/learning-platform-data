# Trạng thái đối tượng và điều kiện cần để gọi phương thức thật an toàn

## 1. Spy có gọi code thật, vì vậy trạng thái của object rất quan trọng

Trong unit test Java, Mockito có thể tạo **spy** từ một đối tượng thật. Khác với mock thông thường có hành vi giả lập là chính, spy cho phép một số phương thức chạy **implementation thật**, trong khi những lời gọi được stubbing có thể trả dữ liệu do test chỉ định.

Điều đó hữu ích khi ta cần giữ lại một phần hành vi có sẵn, nhưng cũng tạo ra một yêu cầu quan trọng: **phương thức thật chỉ an toàn khi object đang ở trạng thái hợp lệ và các điều kiện tiên quyết của phương thức đã được đáp ứng**.

Ví dụ, một bộ tính hóa đơn có thể giữ danh sách dòng hàng trong bộ nhớ. Phương thức `totalWithTax(...)` cần ít nhất một dòng hàng và cần một mức thuế hợp lệ. Nếu gọi nó khi danh sách còn rỗng, cấu hình thuế chưa sẵn sàng hoặc collaborator thật đang trỏ tới dịch vụ ngoài, spy vẫn chạy code đó và có thể ném exception, sửa trạng thái hoặc tạo side effect.

Nội dung bài này tập trung vào:

- Trạng thái mà spy thực sự sử dụng và khác biệt giữa spy với mock.
- Điều kiện để một phương thức thật có thể được gọi an toàn trong test.
- Khác biệt giữa `when(spy.method()).thenReturn(...)` và `doReturn(...).when(spy).method(...)`.
- Cách dựng trạng thái trước khi gọi phương thức thật, cô lập phần không muốn chạy và nhận diện partial mock đang che giấu vấn đề thiết kế.

## 2. Mock, spy và partial mock khác nhau thế nào?

| Cách tạo | Hành vi mặc định | Khi phù hợp |
| --- | --- | --- |
| `mock(MyClass.class)` | Phần lớn lời gọi không chạy logic nghiệp vụ thật; trả default answer hoặc stub đã khai báo | Cô lập collaborator và kiểm soát phản hồi |
| `spy(realObject)` | Giữ hành vi thật của object được spy, trừ phương thức đã stub | Cần giữ một phần implementation thật trong một test có phạm vi rõ |
| `@Spy` | Mockito khởi tạo spy theo annotation/extension; object thật được dùng làm nền cho các lời gọi chưa stub | Test muốn khai báo spy theo vòng đời JUnit |
| Partial mock | Một số phương thức chạy thật, một số phương thức bị thay thế bằng stub | Tình huống chuyển tiếp/legacy có lý do cụ thể; cần xem lại thiết kế nếu dùng thường xuyên |

Một spy không phải “mock có dữ liệu sẵn” theo nghĩa nó tự kiểm soát mọi phụ thuộc. **Phương thức chưa stub có thể thực thi đầy đủ code thật**, kể cả đọc file, truy cập database, gọi HTTP, thay đổi collection hoặc cập nhật trạng thái nội bộ.

### 2.1. Mockito spy không đơn giản là proxy gọi về object gốc

Theo tài liệu Mockito, khi tạo spy từ một instance, Mockito tạo spy với **trạng thái được sao chép từ instance ban đầu** thay vì chỉ ủy quyền mọi lời gọi về object gốc. Vì vậy, nếu giữ cả hai tham chiếu và thay đổi object ban đầu sau khi tạo spy, không nên kỳ vọng spy luôn nhìn thấy các thay đổi đó; ngược lại, tương tác với spy cũng không nhất thiết cập nhật object gốc.

```java
InvoiceCalculator original = new InvoiceCalculator(Map.of());
InvoiceCalculator calculatorSpy = spy(original);

// Từ đây, thao tác trên calculatorSpy là thao tác trên spy.
// Không dùng original để suy luận trạng thái hiện tại của calculatorSpy.
```

Hãy tạo object thật trong trạng thái mong muốn, tạo spy từ nó, rồi chỉ thao tác qua **một tham chiếu spy** trong test. Trong ví dụ chính, ta tạo spy trực tiếp và thêm dòng hóa đơn vào spy.

## 3. Điều kiện để gọi phương thức thật an toàn

Trước khi gọi một phương thức chưa stub trên spy, hãy xem xét các điều kiện sau:

| Điều kiện | Câu hỏi cần trả lời | Rủi ro nếu chưa đáp ứng |
| --- | --- | --- |
| **Khởi tạo object hoàn chỉnh** | Constructor đã thiết lập field bắt buộc chưa? Có field nào còn `null`? | `NullPointerException`, hành vi không xác định |
| **Invariant hợp lệ** | Danh sách, trạng thái, cấu hình và quan hệ giữa các field có nhất quán không? | Exception hoặc kết quả sai |
| **Tiền điều kiện của phương thức** | Đã có dữ liệu, quyền hoặc trạng thái mà method yêu cầu chưa? | Phương thức bị gọi trong tình huống không hợp lệ |
| **Collaborator an toàn** | Phụ thuộc bên trong là mock/fake hay kết nối thật tới hệ thống ngoài? | Gọi mạng, ghi database, gửi email ngoài ý muốn |
| **Side effect được kiểm soát** | Method có ghi file, gửi message, cập nhật singleton hoặc thay đổi dữ liệu dùng chung không? | Test làm bẩn môi trường hoặc ảnh hưởng test khác |
| **Tính xác định** | Kết quả có phụ thuộc đồng hồ, random, biến môi trường hoặc thứ tự chạy không? | Test flaky |
| **Cô lập trạng thái** | Object có được tạo mới cho mỗi test, tránh chia sẻ mutable state không? | Test phụ thuộc lẫn nhau, lỗi khi chạy song song |

Một phương thức thường an toàn hơn khi nó thực hiện phép tính thuần trên dữ liệu đã chuẩn bị, không gọi ra ngoài và không thay đổi trạng thái dùng chung. Tuy nhiên, **“không có side effect” chưa đủ**: object vẫn phải ở trạng thái hợp lệ và đáp ứng tiền điều kiện của phương thức.

### 3.1. Phân biệt ba trạng thái

- **Trạng thái hợp lệ:** Object được khởi tạo đúng, dữ liệu thỏa invariant, dependency cần thiết đã được cấu hình.
- **Trạng thái chưa sẵn sàng:** Object còn thiếu dữ liệu hoặc đang ở giai đoạn khởi tạo; phương thức chưa được phép chạy.
- **Trạng thái đã kết thúc:** Object đã đóng, đã submit hoặc đã dispose; chỉ một số phương thức nhất định còn được phép gọi.

Spy không tự đưa object từ trạng thái chưa sẵn sàng sang trạng thái hợp lệ. Test phải thực hiện đúng các bước chuẩn bị hoặc chọn một test double khác.

## 4. Ví dụ Java: bộ tính hóa đơn có trạng thái nội bộ

Ta dùng một ví dụ nhỏ để thấy phương thức thật phụ thuộc vào trạng thái của object. Quy tắc giả định:

- Một hóa đơn có các dòng hàng; mỗi dòng gồm mã sản phẩm, đơn giá VND và số lượng.
- Không được tính tổng khi hóa đơn chưa có dòng hàng.
- Thuế được tra theo vùng; mức thuế phải nằm trong khoảng từ 0 đến 1.
- Tổng sau thuế được làm tròn tới đơn vị VND gần nhất bằng `HALF_UP`.

Đây là quy tắc phục vụ bài học, không phải chính sách thuế thực tế.

### 4.1. Dữ liệu dòng hóa đơn

Đặt `InvoiceLine.java` trong package `com.example.invoice`:

```java
package com.example.invoice;

import java.math.BigDecimal;
import java.util.Objects;

public record InvoiceLine(
        String sku,
        BigDecimal unitPriceVnd,
        int quantity) {

    public InvoiceLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");
        if (unitPriceVnd.signum() < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid invoice line");
        }
    }

    public BigDecimal lineTotal() {
        return unitPriceVnd.multiply(BigDecimal.valueOf(quantity));
    }
}
```

### 4.2. Bộ tính hóa đơn

Đặt `InvoiceCalculator.java` trong cùng package:

```java
package com.example.invoice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class InvoiceCalculator {
    private final List<InvoiceLine> lines = new ArrayList<>();
    private final Map<String, BigDecimal> taxRates;

    public InvoiceCalculator(Map<String, BigDecimal> taxRates) {
        this.taxRates = Map.copyOf(taxRates);
    }

    public void addLine(InvoiceLine line) {
        lines.add(java.util.Objects.requireNonNull(line, "line"));
    }

    public BigDecimal subtotal() {
        return lines.stream()
                .map(InvoiceLine::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public BigDecimal totalWithTax(String region) {
        if (lines.isEmpty()) {
            throw new IllegalStateException("Invoice has no lines");
        }

        BigDecimal rate = taxRateFor(region);
        if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalStateException("Tax rate is outside [0, 1]");
        }

        return subtotal()
                .multiply(BigDecimal.ONE.add(rate))
                .setScale(0, RoundingMode.HALF_UP);
    }

    protected BigDecimal taxRateFor(String region) {
        BigDecimal rate = taxRates.get(region);
        if (rate == null) {
            throw new IllegalArgumentException(
                    "No tax rate configured for region: " + region);
        }
        return rate;
    }
}
```

`totalWithTax(...)` là phương thức thật cần điều kiện:

1. `lines` phải có ít nhất một dòng.
2. `region` phải có mức thuế trong `taxRates`.
3. Mức thuế phải nằm trong phạm vi hợp lệ.

Nếu gọi method khi hóa đơn rỗng, nó ném `IllegalStateException`. Nếu vùng không có trong cấu hình, `taxRateFor(...)` ném `IllegalArgumentException`. Spy không tự sửa những điều kiện này.

## 5. Chuẩn bị trạng thái trước khi gọi phương thức thật trên spy

Trong test, ta muốn giữ logic thật của `totalWithTax(...)` và `subtotal()`, nhưng cô lập riêng thao tác tra thuế. Để minh họa `doReturn(...)`, tạo calculator với danh sách thuế rỗng rồi stub `taxRateFor("HCM")`.

Đặt test trong `InvoiceCalculatorSpyTest.java`:

```java
package com.example.invoice;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

class InvoiceCalculatorSpyTest {
    @Test
    void callsRealTotalMethodWithInitializedInvoiceState() {
        // Arrange: tạo spy, sau đó chuẩn bị trạng thái trên chính spy.
        InvoiceCalculator calculator =
                spy(new InvoiceCalculator(Map.of()));
        calculator.addLine(new InvoiceLine(
                "BOOK-1", new BigDecimal("10000"), 1));

        // Thay riêng phương thức tra thuế.
        doReturn(new BigDecimal("0.10"))
                .when(calculator).taxRateFor("HCM");

        // Act & Assert: totalWithTax vẫn chạy implementation thật.
        assertEquals(new BigDecimal("11000"),
                calculator.totalWithTax("HCM"));
    }

    @Test
    void realTotalMethodRejectsAnEmptyInvoice() {
        InvoiceCalculator calculator =
                spy(new InvoiceCalculator(Map.of("HCM", new BigDecimal("0.10"))));

        assertThrows(IllegalStateException.class,
                () -> calculator.totalWithTax("HCM"));
    }
}
```

Trong test đầu:

- Constructor tạo `lines` rỗng nhưng hợp lệ và `taxRates` là map rỗng.
- `addLine(...)` được gọi trên **spy**, vì vậy trạng thái cần thiết được chuẩn bị trên chính object sẽ chạy phương thức thật.
- `doReturn(...).when(calculator).taxRateFor("HCM")` cấu hình phản hồi cho phương thức tra thuế mà không gọi implementation thật trong lúc stubbing.
- `calculator.totalWithTax("HCM")` không bị stub, nên chạy logic thật: kiểm tra hóa đơn, lấy mức thuế đã stub, tính subtotal và tổng.

Test thứ hai cho thấy dù dùng spy, gọi phương thức thật khi thiếu điều kiện vẫn thất bại như bình thường. Đây là hành vi cần giữ: **spy không phải cách bỏ qua invariant của object**.

## 6. Vì sao `when(spy.method())` có thể nguy hiểm?

Với mock thông thường, biểu thức `when(mock.method())` thường chỉ ghi nhận lời gọi dùng để khai báo stub. Nhưng với spy, phương thức thật có thể chạy ngay trong quá trình cấu hình.

Trong ví dụ trên, nếu viết:

```java
when(calculator.taxRateFor("HCM"))
        .thenReturn(new BigDecimal("0.10"));
```

Mockito phải gọi `taxRateFor("HCM")` để tạo stubbing. Vì `taxRates` của calculator đang rỗng, implementation thật ném `IllegalArgumentException` **trước khi `thenReturn(...)` được thực thi**. Ta không thể hoàn tất setup theo cách đó.

Thay bằng:

```java
doReturn(new BigDecimal("0.10"))
        .when(calculator).taxRateFor("HCM");
```

Mockito cấu hình phương thức mà không gọi implementation thật tại thời điểm stubbing. Các dạng API cùng nhóm:

| Mục tiêu trên spy | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| Trả một giá trị thay cho method | `doReturn(value).when(spy).method(...)` | Không chạy method thật khi setup |
| Ném lỗi thay cho method | `doThrow(exception).when(spy).method(...)` | Cấu hình lỗi mà không gọi method thật khi setup |
| Chạy Answer tùy biến | `doAnswer(answer).when(spy).method(...)` | Tùy biến phản hồi/thực thi |
| Để method `void` không làm gì | `doNothing().when(spy).method(...)` | Thay hành vi thật của `void` |

`doReturn(...)` cũng có thể dùng trên mock, nhưng với mock thông thường `when(...).thenReturn(...)` thường dễ đọc hơn. Hãy dành nhóm `do...` cho các trường hợp mà việc gọi method lúc setup có thể gây tác dụng không mong muốn, đặc biệt với spy và phương thức `void`.

## 7. Khi nào gọi phương thức thật trên spy là an toàn?

Hãy đánh giá phương thức **cụ thể** thay vì kết luận cả class “an toàn để spy”.

### 7.1. Có thể gọi khi

- Object đã được khởi tạo bằng constructor/factory hợp lệ.
- Trạng thái nội bộ đáp ứng tiền điều kiện: có dữ liệu, đúng trạng thái lifecycle, các cấu hình cần thiết đã tồn tại.
- Phương thức chỉ tính toán hoặc đọc dữ liệu đã chuẩn bị, không thực hiện side effect không mong muốn.
- Những collaborator mà phương thức gọi tới đã được cấu hình để không truy cập hệ thống thật ngoài phạm vi test.
- Test sở hữu instance riêng, không dùng mutable state chung với test khác.
- Kết quả không phụ thuộc đồng hồ thực, random, mạng hoặc môi trường không được kiểm soát.

### 7.2. Không nên gọi khi

- Object mới được tạo nhưng còn thiếu field bắt buộc hoặc chưa qua bước khởi tạo nghiệp vụ.
- Method có thể gửi email, thanh toán, ghi database, xóa file hoặc publish message thật.
- Method đọc trạng thái toàn cục, biến môi trường hoặc singleton đang thay đổi.
- Phương thức có thể đóng tài nguyên, submit hóa đơn, thay đổi trạng thái không thể hoàn tác.
- Test chưa biết method gọi tiếp những collaborator nào.
- Phương thức đang được gọi không phải phần logic muốn kiểm thử, và một mock/fake ở ranh giới sẽ làm test rõ hơn.

Một phương thức chỉ đọc field không có nghĩa là an toàn nếu field trỏ đến repository thật. Ngược lại, một phương thức thay đổi collection nội bộ có thể an toàn nếu collection thuộc riêng test, object đã ở trạng thái hợp lệ và thay đổi đó chính là hành vi cần kiểm thử.

## 8. Partial mock là giải pháp có chủ đích, không phải mặc định

Trong ví dụ, ta giữ `totalWithTax(...)` chạy thật và stub `taxRateFor(...)`. Điều đó minh họa partial mock, nhưng cũng gợi ý một câu hỏi thiết kế: **tại sao `taxRateFor` lại là method có thể bị override trong test?**

Nếu tra thuế là một phụ thuộc độc lập, thiết kế thường rõ hơn khi tách thành interface:

```java
public interface TaxRateProvider {
    BigDecimal rateFor(String region);
}
```

`InvoiceCalculator` nhận `TaxRateProvider` qua constructor. Test có thể tạo calculator thật với mock provider:

```java
TaxRateProvider taxRateProvider = mock(TaxRateProvider.class);
when(taxRateProvider.rateFor("HCM"))
        .thenReturn(new BigDecimal("0.10"));

InvoiceCalculator calculator = new InvoiceCalculator(taxRateProvider);
```

Đây là phác thảo hướng thiết kế; nếu áp dụng, constructor và implementation `InvoiceCalculator` cần được điều chỉnh tương ứng. Điểm quan trọng là **dependency injection tách rõ phần cần thay thế** mà không phải spy chính lớp nghiệp vụ.

Ưu tiên tách collaborator khi:

- Phương thức bị stub đại diện cho một dịch vụ hoặc nguồn dữ liệu bên ngoài.
- Nhiều test phải stub cùng một method nội bộ để kiểm soát kết quả.
- Spy cần gọi nhiều method thật có trạng thái phức tạp.
- Thay đổi một helper nội bộ làm nhiều test thất bại dù hành vi công khai không đổi.

Giữ partial mock khi có lý do cụ thể, ví dụ kiểm thử một class legacy chưa thể refactor ngay hoặc cần giữ lại phần logic ổn định trong một test chuyển tiếp. Ghi rõ vì sao method được stub và vì sao các method còn lại an toàn để chạy thật.

## 9. Tránh nhầm trạng thái spy với trạng thái mock

| Câu hỏi | Mock | Spy |
| --- | --- | --- |
| Phương thức chưa stub trả gì? | Default answer của Mockito | Chạy implementation thật |
| Có thể thay phản hồi một method không? | Có, bằng stubbing | Có, nhưng method khác vẫn có thể chạy thật |
| Có thể quan sát invocation không? | Có, bằng `verify` | Có, bằng `verify` |
| Có cần chuẩn bị trạng thái object không? | Chỉ cần chuẩn bị dữ liệu cho SUT/collaborator theo test | **Có**, nếu method thật đọc hoặc thay đổi trạng thái |
| Có nguy cơ side effect từ method chưa stub không? | Thấp hơn vì mock không chạy logic thật theo mặc định | **Có**, vì implementation thật có thể được gọi |

Ví dụ:

```java
InvoiceCalculator mockCalculator = mock(InvoiceCalculator.class);
InvoiceCalculator spyCalculator =
        spy(new InvoiceCalculator(Map.of("HCM", new BigDecimal("0.10"))));
```

Nếu gọi `subtotal()` trên mock chưa stub, Mockito trả default answer cho `BigDecimal` (thường là `null`). Gọi `subtotal()` trên spy sẽ chạy logic thật và trả kết quả tính từ danh sách `lines` hiện tại. Nếu danh sách rỗng, `subtotal()` trong implementation này trả `BigDecimal.ZERO`; còn `totalWithTax(...)` lại ném lỗi vì nó có điều kiện không cho phép hóa đơn rỗng. **Cùng một object, mỗi method có tiền điều kiện riêng.**

## 10. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Test ném exception ngay tại `when(spy.method())` | Method thật chạy lúc setup | Dùng `doReturn`, `doThrow` hoặc `doAnswer` phù hợp |
| `NullPointerException` trong method thật | Object hoặc collaborator chưa được khởi tạo | Tạo trạng thái hợp lệ, kiểm tra constructor và invariant |
| Test vô tình gọi database/API thật | Method chưa stub trên spy tiếp tục chạy implementation thật | Stub đúng ranh giới hoặc dùng mock/fake thay spy |
| Thay đổi object gốc nhưng spy không thấy | Spy có trạng thái được sao chép, không phải delegate luôn về original | Chỉ thao tác qua tham chiếu spy sau khi tạo |
| Test thất bại khi chạy song song | Spy dùng mutable state chung | Tạo instance riêng cho mỗi test, không chia sẻ state |
| Spy có nhiều method bị stub | Lớp đang gánh quá nhiều trách nhiệm hoặc test phụ thuộc implementation | Tách collaborator hoặc chia unit test theo ranh giới |
| Stub helper nội bộ làm test khó refactor | Test đang khóa vào chi tiết private/protected | Kiểm tra qua API công khai và dependency có ý nghĩa |

## 11. Quy trình kiểm tra an toàn trước khi dùng spy

1. **Xác định mục tiêu:** Phần logic thật nào cần giữ lại? Vì sao mock/fake thông thường không đủ?
2. **Đọc tiền điều kiện:** Phương thức có yêu cầu object đã có dòng dữ liệu, trạng thái mở hoặc cấu hình hợp lệ không?
3. **Dựng object hợp lệ:** Dùng constructor/factory thật; thêm dữ liệu hoặc chuyển trạng thái qua API công khai nếu có thể.
4. **Kiểm tra side effect:** Liệt kê các collaborator mà method thật có thể gọi; cô lập hoặc thay chúng trước khi Act.
5. **Chọn cú pháp stubbing:** Nếu `when(spy.method())` sẽ chạy method thật và gây tác dụng phụ/exception, dùng `doReturn`/`doThrow`/`doAnswer`.
6. **Gọi method thật có chủ đích:** Chỉ gọi method đã xác nhận an toàn và đáp ứng tiền điều kiện.
7. **Assert hành vi quan sát được:** Kiểm tra kết quả hoặc side effect theo hợp đồng, không xác minh mọi helper nội bộ.
8. **Đánh giá lại thiết kế:** Nếu phải stub nhiều method nội bộ, cân nhắc tách dependency thay vì tiếp tục mở rộng partial mock.

## 12. Bài tập thực hành

1. **Thiếu trạng thái:** Tạo spy từ `new InvoiceCalculator(Map.of())` rồi gọi `totalWithTax("HCM")` trước khi thêm dòng hàng. Xác định tiền điều kiện bị vi phạm và exception dự kiến.
2. **Chuẩn bị đúng trạng thái:** Thêm một dòng hàng 10.000 VND, stub `taxRateFor("HCM")` bằng `doReturn(0.10)`, rồi kiểm tra tổng là 11.000 VND.
3. **Quan sát khác biệt stubbing:** Thử dùng `when(spy.taxRateFor("HCM")).thenReturn(...)` với map rỗng. Vì sao implementation thật được gọi và ném exception trước `thenReturn`?
4. **Tìm side effect:** Giả sử `InvoiceCalculator.submit()` gửi hóa đơn tới hệ thống kế toán. Có nên gọi method thật trên spy trong unit test không? Hãy nêu cách thay collaborator gửi dữ liệu bằng interface và mock.
5. **Nhận diện partial mock quá mức:** Nếu test phải stub `taxRateFor`, `roundingMode`, `loadExchangeRate` và `writeAuditLog` trên cùng spy, hãy đề xuất các ranh giới cần tách.

### Checklist tự đánh giá

- [ ] Tôi biết spy có thể chạy implementation thật cho mọi method chưa stub.
- [ ] Tôi hiểu trạng thái spy có thể tách khỏi instance gốc được truyền vào.
- [ ] Tôi đã chuẩn bị invariant và tiền điều kiện trước khi gọi method thật.
- [ ] Tôi đã xem method có side effect, dependency thật, trạng thái dùng chung hay không.
- [ ] Tôi dùng `doReturn`/`doThrow` khi không muốn method thật chạy trong lúc stubbing.
- [ ] Tôi chỉ giữ partial mock khi có lý do cụ thể và phạm vi rõ.
- [ ] Tôi ưu tiên tách collaborator nếu thường xuyên phải stub method nội bộ.

**Ghi nhớ:** Spy cho phép giữ một phần code thật, vì vậy trạng thái object và tiền điều kiện của từng method quyết định test có an toàn hay không. Hãy khởi tạo và chuẩn bị state trên chính spy, cô lập các side effect, dùng `doReturn` khi cần tránh gọi method thật lúc stubbing và chỉ giữ partial mock khi có lý do rõ ràng. Nếu phải thay quá nhiều method nội bộ, hãy tách dependency để test kiểm tra hợp đồng qua ranh giới ổn định hơn.
