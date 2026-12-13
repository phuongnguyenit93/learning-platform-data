# Tiêm phụ thuộc qua constructor, setter và tham số phương thức

Một unit test tốt cần kiểm soát được những cộng tác viên mà đoạn mã đang kiểm thử sử dụng. Nếu một service tự tạo kết nối cơ sở dữ liệu, HTTP client hoặc bộ gửi thông báo ngay bên trong phương thức, test thường phải dựa vào hạ tầng thật hoặc tìm cách thay thế phụ thuộc bằng các thủ thuật khó bảo trì. **Tiêm phụ thuộc (dependency injection, DI)** giải quyết vấn đề này bằng cách để đối tượng nhận các cộng tác viên từ bên ngoài.

Trong Java, ba cách truyền phụ thuộc thường gặp là constructor injection, setter injection và method parameter injection. Chọn đúng cách giúp thể hiện rõ phụ thuộc bắt buộc, phụ thuộc tùy chọn và phụ thuộc chỉ cần cho một lần gọi. Khi viết unit test với Mockito, ta có thể truyền mock hoặc stub vào đúng vị trí, cấu hình hành vi bằng stubbing, rồi kiểm tra kết quả hay tương tác cần thiết bằng `verify`, argument matcher và `ArgumentCaptor`.

## 1. Vì sao tiêm phụ thuộc giúp mã dễ kiểm thử?

Xét một service cần chính sách giảm giá. Nếu service tự khởi tạo chính sách bên trong, test không thể thay chính sách đó một cách tự nhiên. Mã dưới đây rút gọn phần tính toán để làm rõ vị trí tạo dependency:

```java
final class CheckoutService {
    Receipt checkout(Order order) {
        DiscountPolicy policy = new DatabaseDiscountPolicy();
        // Tính toán dựa trên policy vừa được tạo.
        // ...
        return new Receipt(order.subtotal());
    }
}
```

`CheckoutService` đang tự quyết định cách tạo phụ thuộc. Muốn kiểm tra logic checkout độc lập, test phải đi qua triển khai cơ sở dữ liệu hoặc sửa cấu trúc mã. Khi nhận `DiscountPolicy` từ bên ngoài, service chỉ cần biết hợp đồng mà nó sử dụng:

```java
final class CheckoutService {
    private final DiscountPolicy discountPolicy;

    CheckoutService(DiscountPolicy discountPolicy) {
        this.discountPolicy = discountPolicy;
    }
}
```

Trong ứng dụng, nơi khởi tạo đối tượng (thường gọi là *composition root*) sẽ nối các triển khai thật với nhau. Trong unit test, test tự tạo service và truyền test double vào. Cùng một lớp nghiệp vụ có thể chạy với các cộng tác viên khác nhau mà không cần biết chúng được tạo ra như thế nào.

DI không đồng nghĩa với việc phải dùng Spring hay một DI container. Constructor, setter và tham số phương thức của Java đã đủ để truyền phụ thuộc một cách tường minh. Framework có thể tự động hóa việc lắp ráp đối tượng, nhưng không thay đổi nguyên tắc thiết kế này.

## 2. Constructor injection: phụ thuộc bắt buộc

Constructor injection truyền phụ thuộc khi tạo đối tượng. Đây thường là lựa chọn mặc định cho những cộng tác viên mà đối tượng **cần có để hoạt động hợp lệ**.

```java
import java.math.BigDecimal;
import java.util.Objects;

interface DiscountPolicy {
    BigDecimal apply(BigDecimal subtotal);
}

final class PriceService {
    private final DiscountPolicy discountPolicy;

    PriceService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    BigDecimal discountedPrice(BigDecimal subtotal) {
        return discountPolicy.apply(subtotal);
    }
}
```

`PriceService` không thể được tạo mà thiếu `DiscountPolicy`. Trường `final` thể hiện phụ thuộc ổn định trong suốt vòng đời của đối tượng. Kiểm tra `Objects.requireNonNull` giúp lỗi cấu hình xuất hiện ngay lúc khởi tạo thay vì phát sinh muộn trong một test hoặc yêu cầu thực tế.

### Kiểm thử constructor injection bằng Mockito

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PriceServiceTest {
    @Test
    void delegatesDiscountCalculation() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        when(policy.apply(new BigDecimal("100.00")))
            .thenReturn(new BigDecimal("90.00"));

        PriceService service = new PriceService(policy);

        BigDecimal result = service.discountedPrice(new BigDecimal("100.00"));

        assertEquals(new BigDecimal("90.00"), result);
        verify(policy).apply(new BigDecimal("100.00"));
    }
}
```

Test tạo mock, truyền mock vào constructor rồi cấu hình câu trả lời bằng `when(...).thenReturn(...)`. Assertion kiểm tra giá trị mà người gọi nhận được; `verify` kiểm tra service đã chuyển đúng dữ liệu cho chính sách. Vì phụ thuộc được truyền trực tiếp, test không cần container, database hay triển khai giảm giá thật.

Với constructor injection, nên ưu tiên tạo đối tượng tường minh trong test (`new PriceService(policy)`). Cách này cho thấy rõ test đang lắp ráp những phụ thuộc nào. `@InjectMocks` cũng có thể tự thử tiêm mock vào constructor, setter hoặc field, nhưng nếu việc tự động lắp ráp làm mờ cấu trúc cần kiểm tra thì khởi tạo tường minh sẽ dễ đọc và chẩn đoán hơn.

## 3. Setter injection: phụ thuộc tùy chọn hoặc có thể thay đổi

Setter injection cung cấp phụ thuộc sau khi đối tượng đã được tạo. Cách này phù hợp khi cộng tác viên là tùy chọn, có giá trị mặc định hợp lệ hoặc được phép thay đổi trong vòng đời đối tượng.

Ví dụ, việc ghi audit có thể là tùy chọn đối với một service tính giá. Nếu ứng dụng không cấu hình audit, service vẫn có thể hoạt động với một triển khai không làm gì:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface AuditSink {
    void record(String event, String orderId);
}

final class AuditedPriceService {
    private AuditSink auditSink = (event, orderId) -> {};

    void setAuditSink(AuditSink auditSink) {
        this.auditSink = Objects.requireNonNull(auditSink);
    }

    BigDecimal calculateTotal(BigDecimal amount, String orderId) {
        auditSink.record("PRICE_CALCULATED", orderId);
        return amount;
    }
}
```

Setter cho phép ứng dụng thay `AuditSink` mặc định bằng adapter ghi log thật. Trong test, ta có thể đặt một mock vào setter để quan sát sự kiện được gửi:

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class AuditedPriceServiceTest {
    @Test
    void recordsCalculationWhenAuditIsConfigured() {
        AuditSink audit = mock(AuditSink.class);
        AuditedPriceService service = new AuditedPriceService();
        service.setAuditSink(audit);

        BigDecimal result = service.calculateTotal(
            new BigDecimal("25.00"), "ORDER-42");

        assertEquals(new BigDecimal("25.00"), result);
        verify(audit).record("PRICE_CALCULATED", "ORDER-42");
    }
}
```

### Khi nào không nên dùng setter injection?

Nếu một phụ thuộc là bắt buộc, setter có thể tạo ra trạng thái đối tượng chưa hoàn chỉnh: constructor đã chạy nhưng phương thức nghiệp vụ chưa thể gọi an toàn cho tới khi setter được gọi. Mỗi nơi tạo đối tượng phải nhớ thứ tự cấu hình; quên một bước có thể gây lỗi ở thời điểm khó truy tìm.

Với phụ thuộc bắt buộc, hãy dùng constructor. Dành setter cho phụ thuộc thật sự tùy chọn hoặc có lý do rõ ràng để thay đổi. Nếu setter được gọi liên tục để thay thế cộng tác viên trong cùng một test, hãy kiểm tra xem đối tượng có đang giữ quá nhiều trạng thái cấu hình hay không.

## 4. Method parameter injection: phụ thuộc theo từng lần gọi

Method parameter injection truyền cộng tác viên trực tiếp vào phương thức cần nó. Cách này hữu ích khi phụ thuộc thay đổi theo từng thao tác, do ngữ cảnh của yêu cầu quyết định, hoặc chỉ được một phương thức sử dụng.

Ví dụ, chính sách thuế có thể khác nhau theo thị trường của từng đơn hàng. `CheckoutService` giữ chính sách giảm giá dùng xuyên suốt vòng đời, nhưng nhận `TaxPolicy` cho mỗi lần checkout. Ví dụ dùng `record` của Java 16 trở lên (chẳng hạn Java 17); dự án dùng phiên bản cũ hơn có thể thay bằng lớp dữ liệu thông thường:

```java
import java.math.BigDecimal;
import java.util.Objects;

interface TaxPolicy {
    BigDecimal taxFor(BigDecimal taxableAmount, String region);
}

record Order(String id, BigDecimal subtotal, String region) {}
record Receipt(BigDecimal total) {}

final class CheckoutService {
    private final DiscountPolicy discountPolicy;

    CheckoutService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    Receipt checkout(Order order, TaxPolicy taxPolicy) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(taxPolicy);

        BigDecimal discounted = discountPolicy.apply(order.subtotal());
        BigDecimal tax = taxPolicy.taxFor(discounted, order.region());
        return new Receipt(discounted.add(tax));
    }
}
```

Mỗi lần gọi `checkout` có thể nhận một `TaxPolicy` khác. Điều này hữu ích khi chính sách thuế là một phần ngữ cảnh của thao tác. Trong test, ta truyền mock trực tiếp như sau:

```java
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void appliesDiscountAndTaxForOrderRegion() {
        DiscountPolicy discount = mock(DiscountPolicy.class);
        TaxPolicy tax = mock(TaxPolicy.class);

        when(discount.apply(new BigDecimal("100.00")))
            .thenReturn(new BigDecimal("90.00"));
        when(tax.taxFor(new BigDecimal("90.00"), "VN"))
            .thenReturn(new BigDecimal("9.00"));

        CheckoutService service = new CheckoutService(discount);
        Order order = new Order("ORDER-42", new BigDecimal("100.00"), "VN");

        Receipt receipt = service.checkout(order, tax);

        assertEquals(new BigDecimal("99.00"), receipt.total());
        verify(discount).apply(eq(new BigDecimal("100.00")));
        verify(tax).taxFor(eq(new BigDecimal("90.00")), eq("VN"));
    }
}
```

Ở đây, `DiscountPolicy` được tiêm qua constructor vì là phụ thuộc ổn định của service. `TaxPolicy` được truyền theo tham số vì gắn với lần checkout cụ thể. Hai mock đều được cấu hình ở ranh giới test; mã nghiệp vụ không cần biết Mockito tồn tại.

Không nên biến mọi dependency thành tham số phương thức. Nếu nhiều phương thức của một đối tượng đều cần cùng một cộng tác viên ổn định, truyền nó vào constructor thường diễn đạt thiết kế rõ hơn. Ngược lại, nếu một dependency chỉ phục vụ một thao tác và có thể thay đổi theo từng lần gọi, method parameter injection giúp tránh giữ trạng thái không cần thiết trên đối tượng.

## 5. So sánh ba cách tiêm phụ thuộc

| Cách tiêm | Thời điểm nhận dependency | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Constructor** | Khi tạo đối tượng | Phụ thuộc bắt buộc, ổn định | Constructor dài bất thường có thể báo hiệu lớp đang gánh quá nhiều trách nhiệm |
| **Setter** | Sau khi tạo đối tượng | Phụ thuộc tùy chọn hoặc có thể thay thế | Có thể tạo trạng thái chưa cấu hình; phải có giá trị mặc định hoặc quy tắc rõ ràng |
| **Tham số phương thức** | Mỗi lần gọi phương thức | Phụ thuộc theo ngữ cảnh hoặc chỉ dùng trong một thao tác | Không nên làm chữ ký phương thức phình to với các dịch vụ luôn giống nhau |

Một quy tắc thực tế là: **constructor cho thứ bắt buộc, setter cho thứ tùy chọn, tham số phương thức cho thứ thuộc về một lần thực hiện**. Đây là hướng dẫn thiết kế, không phải luật cứng; hãy dựa vào vòng đời và ý nghĩa của dependency trong nghiệp vụ.

## 6. Kết hợp dependency injection với Mockito

DI quyết định test double đi vào đối tượng ở đâu. Mockito cung cấp công cụ điều khiển và quan sát test double sau khi được tiêm. Các thao tác thường gặp gồm:

### Stubbing: định nghĩa câu trả lời cần thiết

```java
when(discount.apply(new BigDecimal("100.00")))
    .thenReturn(new BigDecimal("90.00"));
```

Stubbing phù hợp khi đoạn mã cần một giá trị cụ thể từ dependency để tiếp tục. Chỉ cấu hình những lời gọi có ảnh hưởng đến kịch bản. Cấu hình quá nhiều hành vi không dùng đến khiến test khó đọc và có thể bị báo unnecessary stubbing khi bật strict stubbing.

### Argument matcher: mô tả đối số linh hoạt

Khi không cần so sánh một giá trị chính xác, có thể dùng matcher:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

when(tax.taxFor(any(BigDecimal.class), eq("VN")))
    .thenReturn(new BigDecimal("9.00"));

verify(tax).taxFor(any(BigDecimal.class), eq("VN"));
```

Trong một lời gọi đã dùng matcher, **mọi đối số đều phải dùng matcher**. Vì vậy, không viết `taxFor(any(BigDecimal.class), "VN")`; hãy dùng `eq("VN")`. `any(BigDecimal.class)` khớp với đối tượng khác `null` thuộc kiểu tương ứng. Nếu cần khớp `null`, dùng `isNull()`; với kiểu nguyên thủy, chọn matcher tương ứng như `anyInt()` để tránh lỗi unboxing.

Matcher nên diễn đạt điều kiện có ý nghĩa. Nếu test cần đúng một giá trị, `eq(...)` hoặc truyền giá trị trực tiếp trong stubbing thường dễ hiểu hơn `any()` quá rộng.

### Verify: kiểm tra tương tác có ý nghĩa

```java
verify(discount).apply(eq(new BigDecimal("100.00")));
```

`verify` mặc định kiểm tra lời gọi đúng một lần. Chỉ xác minh tương tác thuộc hợp đồng hoặc có ý nghĩa với hành vi cần kiểm thử. Nếu mục tiêu là kết quả trả về, assertion trên kết quả thường là trọng tâm; không cần verify từng lời gọi nội bộ chỉ để chứng minh test đã chạy qua các dòng code.

### ArgumentCaptor: xem giá trị thực tế được truyền đi

Khi cần kiểm tra nội dung đối số phức tạp, có thể dùng `ArgumentCaptor` trong bước verify:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

ArgumentCaptor<String> eventCaptor = ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> orderIdCaptor = ArgumentCaptor.forClass(String.class);

verify(audit).record(eventCaptor.capture(), orderIdCaptor.capture());

assertEquals("PRICE_CALCULATED", eventCaptor.getValue());
assertEquals("ORDER-42", orderIdCaptor.getValue());
```

Captor giúp kiểm tra dữ liệu mà service gửi cho dependency. Với đối số đơn giản, `verify(audit).record("PRICE_CALCULATED", "ORDER-42")` ngắn gọn hơn. Dùng captor khi cần nhiều assertion trên đối tượng được gửi, hoặc khi việc tách bước capture làm test dễ đọc hơn. Thông thường, captor phù hợp nhất trong verify; dùng matcher trong stubbing khi mục tiêu là xác định câu trả lời.

## 7. Lắp ráp dependency trong ứng dụng và trong test

Ứng dụng cần một nơi chịu trách nhiệm tạo các đối tượng và nối chúng lại. Ví dụ, lớp khởi động hoặc DI container có thể tạo `DatabaseDiscountPolicy`, `RegionalTaxPolicy` và `CheckoutService`, rồi cung cấp các adapter thật. Lớp nghiệp vụ chỉ phụ thuộc vào interface mà nó cần.

Trong unit test, test đóng vai trò composition root nhỏ:

```java
DiscountPolicy discount = mock(DiscountPolicy.class);
TaxPolicy tax = mock(TaxPolicy.class);
CheckoutService service = new CheckoutService(discount);

// Cấu hình hành vi mock, sau đó gọi service.checkout(order, tax).
```

Việc lắp ráp tường minh giúp test cho thấy dependency nào bắt buộc, dependency nào thuộc từng thao tác, và dependency nào được thay thế bằng test double. Nó cũng giúp phát hiện constructor hoặc phương thức đang nhận quá nhiều trách nhiệm.

## 8. Những thiết kế làm test khó khăn

**Tự tạo dependency bên trong phương thức.** Lệnh `new DatabaseDiscountPolicy()` hoặc `new HttpClient()` nằm trong logic nghiệp vụ gắn service với triển khai cụ thể. Hãy tạo đối tượng ở composition root rồi tiêm qua interface phù hợp.

**Dùng trạng thái static toàn cục hoặc service locator.** Dependency bị ẩn khỏi constructor và chữ ký phương thức. Test phải thay đổi trạng thái dùng chung, dễ ảnh hưởng lẫn nhau và khó chạy song song. Hãy truyền dependency tường minh.

**Dùng setter cho dependency bắt buộc.** Đối tượng có thể tồn tại trong trạng thái không hợp lệ. Chuyển dependency bắt buộc vào constructor và giữ trường `final` khi có thể.

**Truyền quá nhiều dependency qua từng phương thức.** Nếu nhiều thao tác cùng cần một service, cân nhắc đưa service đó thành dependency của đối tượng. Nếu constructor có quá nhiều tham số, kiểm tra xem lớp có đang đảm nhận nhiều trách nhiệm hoặc có thể nhóm một khái niệm nghiệp vụ thực sự liên quan hay không; đừng tạo một lớp gom tham số chỉ để che dấu vấn đề.

**Mock mọi thứ.** Giá trị đơn giản, đối tượng dữ liệu, collection hoặc phép tính thuần thường có thể dùng trực tiếp. Fake nhỏ có trạng thái rõ ràng đôi khi tự nhiên hơn mock với nhiều stub. Chọn test double theo vai trò: dummy chỉ lấp tham số, stub cung cấp câu trả lời, fake có triển khai đơn giản, mock phục vụ kiểm tra tương tác, spy bọc đối tượng thực khi cần theo dõi một phần hành vi.

**Verify chi tiết triển khai.** Kiểm tra mọi lời gọi, thứ tự gọi hoặc số lần gọi không thuộc hợp đồng làm test dễ hỏng khi refactor. Hãy ưu tiên kết quả quan sát được và chỉ kiểm tra tương tác quan trọng với ranh giới bên ngoài.

## 9. Checklist khi thiết kế dependency để dễ kiểm thử

Trước khi thêm một dependency, hãy tự hỏi:

1. Đối tượng có cần dependency này trong mọi trạng thái hợp lệ không? Nếu có, đưa vào constructor.
2. Dependency có thực sự tùy chọn và có hành vi mặc định an toàn không? Nếu có, setter có thể phù hợp.
3. Dependency có thay đổi theo từng yêu cầu hoặc chỉ được một thao tác sử dụng không? Nếu có, cân nhắc tham số phương thức.
4. Mã nghiệp vụ có tự tạo hạ tầng hoặc đọc trạng thái static để tìm dependency không? Nếu có, đưa việc tạo và lắp ráp ra composition root.
5. Test có thể tạo đối tượng bằng `new` và truyền mock/fake trực tiếp không? Nếu không, xem lại nơi dependency đang bị ẩn.
6. Test có đang stub và verify đúng phần hợp đồng cần thiết không? Loại bỏ cấu hình và tương tác thừa để test ổn định khi refactor.

Thiết kế dễ kiểm thử thường bắt đầu từ một ranh giới rõ ràng: đối tượng khai báo điều nó cần, nơi khởi tạo cung cấp triển khai, và unit test có thể thay thế cộng tác viên bằng test double. Constructor, setter và tham số phương thức là ba công cụ đơn giản để tạo ranh giới đó trong Java; Mockito giúp kiểm tra chúng mà không kéo hạ tầng thật vào unit test.
