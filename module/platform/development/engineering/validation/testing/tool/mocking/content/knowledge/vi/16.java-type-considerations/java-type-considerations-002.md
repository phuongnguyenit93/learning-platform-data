# Mock lớp cụ thể và lớp trừu tượng

Trong Java, một dependency không nhất thiết là `interface`. Nhiều dự án có các cộng tác viên là **lớp cụ thể** (`concrete class`), hoặc **lớp trừu tượng** (`abstract class`) có một phần phương thức đã được triển khai sẵn. Mockito có thể tạo mock cho những kiểu này để unit test không phải khởi tạo dịch vụ thật, truy cập cơ sở dữ liệu hoặc thực hiện các thao tác bên ngoài.

Điều dễ nhầm là: **mock một lớp có mã thực không đồng nghĩa gọi mã thực của lớp đó**. Với cấu hình mặc định của `Mockito.mock(...)`, cả phương thức đã có body trong lớp cụ thể lẫn phương thức concrete của lớp trừu tượng thường được Mockito thay bằng câu trả lời mặc định, trừ khi test stub hoặc yêu cầu gọi method thật. Khi chủ động dùng `CALLS_REAL_METHODS`, chúng ta phải xét đến constructor và trạng thái đối tượng — những phần **không tự động được khởi tạo** với mock thông thường.

Bài học thuộc chương **Đặc điểm kiểu Java** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Nội dung hướng đến thực hành test double và Mockito trong unit test Java: chọn mock, stub, fake hoặc spy cho đúng ranh giới; khai báo giá trị trả về; dùng argument matcher, `verify` và `ArgumentCaptor` khi thật sự cần; đồng thời tránh kiểm thử quá chặt vào chi tiết cài đặt khi refactor.

## 1. Lớp cụ thể, lớp trừu tượng và interface khác nhau thế nào?

### Lớp cụ thể

Lớp cụ thể có thể khởi tạo trực tiếp nếu có constructor dùng được. Nó có thể chứa logic thật và trạng thái mutable:

```java
class ShippingCalculator {
    int feeInCents(int weightKg) {
        return weightKg * 1_500;
    }

    String provider() {
        return "LOCAL";
    }
}
```

Code sản xuất có thể dùng `new ShippingCalculator()` và nhận kết quả thực. Nhưng một unit test có thể gọi `mock(ShippingCalculator.class)` để dùng như dependency giả.

### Lớp trừu tượng

Lớp trừu tượng không thể tạo trực tiếp bằng `new AbstractType()`. Nó có thể khai báo phương thức chưa có body và những phương thức có body:

```java
abstract class DiscountPolicy {
    abstract int discountInCents(int subtotal);

    int finalPrice(int subtotal) {
        return subtotal - discountInCents(subtotal);
    }

    String policyName() {
        return "DEFAULT";
    }
}
```

Ở đây `discountInCents` là phương thức trừu tượng; `finalPrice` và `policyName` có triển khai. Để dùng trong sản xuất, cần tạo một lớp con cụ thể thực hiện phần còn thiếu. Mockito có thể tạo mock của `DiscountPolicy.class` mà không cần ta tự tạo lớp con chỉ để test.

### Interface

`interface` mô tả hợp đồng; từ Java 8 có thể có `default method` có body. Mockito cũng mock được interface. Tuy nhiên, việc mock một interface có default method **không đồng nghĩa mọi default method tự chạy thật**. Các nguyên tắc chọn default answer, stub và gọi method thật vẫn quan trọng.

| Đặc điểm Java | Lớp cụ thể | Lớp trừu tượng | Interface |
| --- | --- | --- | --- |
| `new` trực tiếp khi kiểu được khai báo như vậy | Có, nếu constructor truy cập được | Không | Không |
| Có thể chứa method đã triển khai | Có | Có | Có, qua `default`/`static` và một số dạng khác |
| Có thể có instance field và constructor | Có | Có | Không có instance field/constructor |
| `mock(Type.class)` với Mockito | Thường có | Có | Có |
| `mock(...)` mặc định gọi logic thật? | Không | Không | Không |
| `CALLS_REAL_METHODS` có thể chạy method có body? | Có, khi được hỗ trợ | Có, khi được hỗ trợ | Có cho default method thích hợp |

## 2. Quy tắc nền: mock mặc định không chạy method thật

Hãy kiểm tra `ShippingCalculator`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ConcreteClassMockTest {
    @Test
    void unstubbedMethodsReturnMockitoDefaults() {
        ShippingCalculator shipping = mock(ShippingCalculator.class);

        // Phương thức có body thật vẫn không được gọi theo mặc định.
        assertEquals(0, shipping.feeInCents(3));
        assertNull(shipping.provider());

        verify(shipping).feeInCents(3);
        verify(shipping).provider();
    }

    @Test
    void stubsConcreteMethodWithoutCallingRealImplementation() {
        ShippingCalculator shipping = mock(ShippingCalculator.class);
        when(shipping.feeInCents(3)).thenReturn(7_000);

        assertEquals(7_000, shipping.feeInCents(3));
    }
}
```

Method thật `feeInCents(3)` sẽ trả `4_500`, nhưng mock chưa stub trả `0` cho `int`. Điều này chứng minh Mockito **không tự động chuyển tiếp** lời gọi đến triển khai thật chỉ vì kiểu được mock là lớp cụ thể.

`verify(...)` kiểm tra lời gọi đã được ghi nhận, không kiểm tra phương thức thật đã chạy. Trên mock, lời gọi và xử lý logic thật là **hai khái niệm khác nhau**.

Các giá trị mặc định còn phụ thuộc kiểu trả về và default answer đang dùng:

| Kiểu trả về (khi chưa stub, với default answer thông thường) | Kết quả thường gặp |
| --- | --- |
| `int`, `long`, `double` và các primitive số | `0` ở kiểu tương ứng |
| `boolean` | `false` |
| `String` hoặc nhiều kiểu domain object | `null` |
| `void` | Không thực hiện body |
| Một số collection hoặc kiểu chuẩn như `Optional` | Giá trị rỗng thích hợp, tùy loại và phiên bản Mockito |

Đừng để giá trị mặc định vô tình làm test **pass nhầm**. Nếu kịch bản cần một mức phí cụ thể, hãy stub rõ con số và assert kết quả của **đối tượng đang kiểm thử**, không dựa vào việc một method mock vô tình trả `0`.

## 3. Mock lớp trừu tượng: abstract và concrete method đều bị chặn

Với `DiscountPolicy` đã định nghĩa ở mục 1, có thể mock trực tiếp:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class AbstractClassMockTest {
    @Test
    void defaultMockDoesNotRunImplementedMethods() {
        DiscountPolicy policy = mock(DiscountPolicy.class);

        assertEquals(0, policy.discountInCents(1_000));
        assertEquals(0, policy.finalPrice(1_000));
        assertNull(policy.policyName());

        when(policy.finalPrice(1_000)).thenReturn(850);
        assertEquals(850, policy.finalPrice(1_000));
    }
}
```

Điểm rất dễ bị bỏ sót: mặc dù `finalPrice` có body tính toán `subtotal - discountInCents(subtotal)`, mock mặc định **không chạy công thức đó**. Nó trả `0` cho phương thức `int` nếu chưa có stub khớp.

Mockito có thể tạo một đối tượng có kiểu tương thích với `DiscountPolicy`, nhưng việc đó **không khiến lớp trừu tượng biến thành lớp cụ thể trong mã nguồn ứng dụng**. Trong sản xuất, bạn vẫn phải tuân thủ quy tắc Java và cung cấp lớp con cụ thể để khởi tạo bằng `new`.

### Hai hướng kiểm thử khác nhau

- **Chỉ muốn dependency trả một giá trị**: dùng mock trừu tượng bình thường và stub method cần thiết, ví dụ `when(policy.finalPrice(1_000)).thenReturn(850)`.
- **Muốn kiểm thử logic thực của method có body trong abstract class**: dùng subclass thật/fake phù hợp, hoặc cấu hình `CALLS_REAL_METHODS` một cách có chủ đích. Không mong `mock(DiscountPolicy.class)` mặc định tự chạy công thức.

Đây là điểm phân biệt **cô lập dependency** với **kiểm thử triển khai thật**. Trong một test service, `DiscountPolicy` thường chỉ là cộng tác viên; ta không cần đồng thời kiểm thử thuật toán của policy.

## 4. Dùng mock lớp trừu tượng làm dependency trong unit test

Ví dụ một service tính số tiền cuối cùng dựa trên `DiscountPolicy`:

```java
import java.util.Objects;

final class InvoiceService {
    private final DiscountPolicy discountPolicy;

    InvoiceService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    int amountDue(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be >= 0");
        }
        return discountPolicy.finalPrice(subtotal);
    }
}
```

Test service bằng mock lớp trừu tượng:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {
    @Test
    void returnsAmountProvidedByPolicy() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        when(policy.finalPrice(1_000)).thenReturn(850);

        InvoiceService service = new InvoiceService(policy);

        assertEquals(850, service.amountDue(1_000));
    }

    @Test
    void rejectsInvalidSubtotalWithoutConsultingPolicy() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        InvoiceService service = new InvoiceService(policy);

        assertThrows(IllegalArgumentException.class,
            () -> service.amountDue(-1));
        verifyNoInteractions(policy);
    }
}
```

Test đầu cô lập `InvoiceService` khỏi thuật toán chiết khấu thực và chỉ kiểm tra service **trả kết quả dependency cung cấp**. Test thứ hai kiểm tra yêu cầu “đầu vào âm thì không chạm tới dependency”. Nó dùng `verifyNoInteractions` vì hợp đồng ở nhánh này cấm mọi tương tác với `policy`.

**Lưu ý:** Không nên kiểm tra mọi lời gọi nội bộ chỉ vì có mock. Nếu assertion về `amountDue(...)` đã bảo vệ hành vi mong đợi, `verify(policy).finalPrice(...)` có thể không cần thiết; chỉ thêm nếu số lần/cách gọi thực sự thuộc hợp đồng.

## 5. `CALLS_REAL_METHODS`: gọi method có triển khai của abstract class

Nếu muốn chạy phần logic thật của `DiscountPolicy.finalPrice(...)` nhưng kiểm soát kết quả của method trừu tượng `discountInCents(...)`, có thể dùng câu trả lời mặc định `CALLS_REAL_METHODS`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class AbstractRealMethodTest {
    @Test
    void callsImplementedMethodAndStubsAbstractMethod() {
        DiscountPolicy policy = mock(
            DiscountPolicy.class,
            CALLS_REAL_METHODS
        );

        // discountInCents là abstract, phải quy định kết quả muốn test.
        doReturn(150).when(policy).discountInCents(1_000);

        // finalPrice có body thật và có thể gọi method trừu tượng đã stub.
        assertEquals(850, policy.finalPrice(1_000));
        assertEquals("DEFAULT", policy.policyName());
        verify(policy).discountInCents(1_000);
    }
}
```

Ở đây có hai cơ chế phối hợp:

1. `CALLS_REAL_METHODS` cho phép Mockito gọi logic thật của **phương thức có body** (trong những trường hợp method có thể gọi được).
2. `discountInCents(...)` là abstract nên **không có body thật để gọi**. Mockito dùng câu trả lời mặc định phù hợp cho method abstract chưa stub, hoặc stub do test quy định.
3. Khi method thật `finalPrice(...)` gọi `discountInCents(1_000)` trên mock, Mockito áp dụng stub trả 150.
4. `finalPrice(1_000)` tính 1.000 − 150 = 850.

Đây là **partial mocking**. Nó hữu ích để minh họa quan hệ giữa phương thức concrete và abstract, nhưng không phải lúc nào cũng là cách kiểm thử đáng ưu tiên: test có thể bị ràng buộc vào việc `finalPrice` gọi chính method `discountInCents`.

### `doCallRealMethod()` cho một phương thức thay vì mọi phương thức

Nếu chỉ muốn gọi method thật cụ thể trên một mock có default answer thông thường:

```java
import static org.mockito.Mockito.doCallRealMethod;

DiscountPolicy policy = mock(DiscountPolicy.class);
doReturn(150).when(policy).discountInCents(1_000);
doCallRealMethod().when(policy).finalPrice(1_000);

assertEquals(850, policy.finalPrice(1_000));
```

Đoạn này dùng trong một test đã import các API liên quan. `doCallRealMethod` chỉ thích hợp khi method có triển khai thật. **Không thể yêu cầu Mockito gọi body thật của một phương thức abstract không có body.**

## 6. Constructor và field: vấn đề dễ nguy hiểm nhất với `CALLS_REAL_METHODS`

Mockito tạo mock của một class mà **không mặc nhiên chạy constructor**. Vì thế khi một method thật truy cập các field cần được constructor khởi tạo, kết quả có thể sai hoặc ném `NullPointerException`.

Ví dụ lớp trừu tượng có phí xử lý bắt buộc:

```java
abstract class FeeRule {
    protected final int handlingFee;

    protected FeeRule(int handlingFee) {
        if (handlingFee < 0) {
            throw new IllegalArgumentException("handlingFee must be >= 0");
        }
        this.handlingFee = handlingFee;
    }

    protected abstract int discountInCents();

    int amountDue(int subtotal) {
        return subtotal + handlingFee - discountInCents();
    }
}
```

### 6.1. Mock gọi real method nhưng constructor chưa chạy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

FeeRule rule = mock(FeeRule.class, CALLS_REAL_METHODS);

// handlingFee mang giá trị mặc định của field int là 0 vì constructor không chạy.
// Method abstract chưa stub cũng cho kết quả mặc định 0.
assertEquals(100, rule.amountDue(100));
```

Nếu người viết test tưởng `handlingFee` đã được đặt thành giá trị nghiệp vụ (ví dụ 25), assertion có thể dẫn đến kết luận sai. Một class có state phụ thuộc constructor **không nên được partial mock một cách vô thức**.

### 6.2. Yêu cầu Mockito chạy constructor bằng `useConstructor(...)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

class FeeRuleConstructorTest {
    @Test
    void initializesStateBeforeCallingRealMethods() {
        FeeRule rule = mock(
            FeeRule.class,
            withSettings()
                .useConstructor(25)
                .defaultAnswer(CALLS_REAL_METHODS)
        );

        doReturn(5).when(rule).discountInCents();

        assertEquals(120, rule.amountDue(100));
    }
}
```

`useConstructor(25)` yêu cầu Mockito tạo instance qua constructor phù hợp, ngay cả khi kiểu đang mock là lớp trừu tượng được Mockito tạo subclass để mock. Sau khi khởi tạo, `handlingFee` bằng 25; stub của `discountInCents` trả 5; công thức thật cho ra `100 + 25 - 5 = 120`.

**Cảnh báo:** chạy constructor thật có thể mở tài nguyên, đọc môi trường, gọi dịch vụ hoặc gây tác dụng phụ. Chỉ dùng `useConstructor` khi an toàn và cần thiết. Nếu có thể, hãy tạo một **lớp con test đơn giản** hoặc tách dependency để tránh cần partial mock stateful.

### 6.3. Với lớp cụ thể, `spy(new Concrete(...))` thường rõ hơn

```java
class FlatFeeCalculator {
    private final int handlingFee;

    FlatFeeCalculator(int handlingFee) {
        this.handlingFee = handlingFee;
    }

    int total(int subtotal) {
        return subtotal + handlingFee;
    }
}
```

```java
FlatFeeCalculator calculator = spy(new FlatFeeCalculator(25));
assertEquals(125, calculator.total(100));
```

Ở đây constructor đã được Java gọi rõ ràng, sau đó Mockito tạo spy có trạng thái ban đầu tương ứng. Một spy **không nên được hiểu là tự chuyển tiếp mọi lời gọi đến original instance**; trạng thái của spy có thể khác sau khi hai object bị sửa độc lập.

Nếu chỉ muốn kiểm tra phép cộng thực, thậm chí không cần Mockito:

```java
FlatFeeCalculator calculator = new FlatFeeCalculator(25);
assertEquals(125, calculator.total(100));
```

Kiểm thử object thật thuần túy thường đơn giản hơn nhiều so với kiểm thử một mock gọi real method chỉ để chạy phép cộng.

## 7. Khi nào chọn `mock`, `spy`, lớp con thật hay fake?

| Mục tiêu | Cách nên ưu tiên | Ghi chú |
| --- | --- | --- |
| Cô lập một dependency dạng concrete class | `mock(Concrete.class)` | Không cần constructor thật nếu chỉ stub method |
| Cô lập một dependency dạng abstract class | `mock(Abstract.class)` | Không cần tạo subclass test |
| Kiểm tra thuật toán có sẵn của một lớp trừu tượng | Lớp con thật nhỏ hoặc `CALLS_REAL_METHODS` có kiểm soát | Cẩn thận state/constructor |
| Giữ logic thực trên một object đã được khởi tạo | `spy(realInstance)` | Method chưa stub chạy thật |
| Cần mô phỏng repository có trạng thái xuyên nhiều thao tác | Fake in-memory | Có thể rõ hơn hàng chục stub |
| Chỉ cần một đối tượng làm tham số mà không được dùng | Dummy | Không cần Mockito nếu không tạo giá trị |
| Một class thật rất phức tạp và phụ thuộc nhiều dịch vụ ngoài | Trích interface/port, dùng constructor injection và mock port | Giảm coupling, dễ refactor |

**Đừng tự động dùng `CALLS_REAL_METHODS` để “test được nhiều mã hơn”**. Trong unit test một service, dependency nên được kiểm soát: chạy nửa logic thật và nửa stub có thể tạo trạng thái bất ngờ và làm ranh giới kiểm thử mơ hồ.

### Phương án lớp con thật cho abstract class

Nếu cần kiểm tra `DiscountPolicy.finalPrice(...)` như một hành vi thật, có thể tạo một subclass ngắn trong test:

```java
class FixedDiscountPolicy extends DiscountPolicy {
    private final int fixedDiscount;

    FixedDiscountPolicy(int fixedDiscount) {
        this.fixedDiscount = fixedDiscount;
    }

    @Override
    int discountInCents(int subtotal) {
        return fixedDiscount;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

DiscountPolicy policy = new FixedDiscountPolicy(150);
assertEquals(850, policy.finalPrice(1_000));
```

Subclass này cung cấp một cách diễn đạt rõ ràng rằng phần trừu tượng trả 150, và method `finalPrice` chạy thật. Nó không phụ thuộc Mockito để can thiệp lời gọi nội bộ.

**Đánh đổi:** nếu việc tự viết subclass có điều kiện phức tạp khiến test trở thành bản triển khai nghiệp vụ thứ hai, nên xem lại cấu trúc thiết kế và bộ test mong muốn.

## 8. `@Mock`, `@Spy`, `@InjectMocks`: kiểu Java ảnh hưởng thế nào?

JUnit 5 có thể dùng `MockitoExtension` để khởi tạo field `@Mock`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AnnotatedTypeMockTest {
    @Mock
    DiscountPolicy discountPolicy; // Abstract class.

    @Mock
    ShippingCalculator shippingCalculator; // Concrete class.

    @Test
    void supportsBothKindsOfFields() {
        when(discountPolicy.finalPrice(1_000)).thenReturn(850);
        when(shippingCalculator.feeInCents(3)).thenReturn(4_500);

        assertEquals(850, discountPolicy.finalPrice(1_000));
        assertEquals(4_500, shippingCalculator.feeInCents(3));
    }
}
```

`@Mock` không yêu cầu kiểu phải là interface. Mockito có thể cung cấp mock của lớp cụ thể hoặc lớp trừu tượng phù hợp với runtime và mock maker.

Phân biệt:

- `@Mock`: khởi tạo một mock; method chưa stub thường nhận default answer.
- `@Spy`: tạo spy cho một instance hoặc class có thể khởi tạo phù hợp; method chưa stub có thể chạy thật.
- `@InjectMocks`: yêu cầu Mockito cố gắng đưa mock/spy vào **đối tượng đang được kiểm thử** qua constructor/setter/field phù hợp. Nó **không phải** một cơ chế DI hoàn chỉnh và không tự bảo đảm mọi dependency đều được tiêm đúng.

Nếu mục tiêu của `@InjectMocks` là một **lớp trừu tượng**, Mockito không thể tự suy ra lớp con nghiệp vụ thích hợp để tạo ra SUT trong mọi trường hợp. Thường nên tự khởi tạo **lớp con cụ thể** cần test và truyền dependency qua constructor, thay vì mong annotation biến một abstract class thành một service có thể dùng.

`@Spy` cũng cần chú ý constructor: field chưa được cấp instance có thể phải dùng constructor không tham số. Với lớp có constructor bắt buộc đối số, cách rõ ràng là khởi tạo instance trước hoặc tạo spy trực tiếp. Trong JUnit 5, **không đồng thời dùng `MockitoExtension` và `MockitoAnnotations.openMocks(this)`** để khởi tạo cùng một nhóm annotation.

## 9. Lựa chọn giữa `when/thenReturn` và `doReturn/when` khi mock có real methods

Với một **mock bình thường** của concrete hoặc abstract class, `when(mock.method()).thenReturn(value)` thường dễ đọc và an toàn kiểu ở compile time:

```java
ShippingCalculator shipping = mock(ShippingCalculator.class);
when(shipping.feeInCents(3)).thenReturn(4_500);
```

Nhưng với `spy` hoặc mock dùng `CALLS_REAL_METHODS`, lời gọi bên trong `when(...)` có thể thực thi method thật **ngay lúc khai báo stub**:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class PartialMockStubbingTest {
    @Test
    void avoidsRealMethodExecutionDuringSetup() {
        List<String> values = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class,
            () -> when(values.get(0)).thenReturn("READY"));

        doReturn("READY").when(values).get(0);
        assertEquals("READY", values.get(0));
    }
}
```

Trong test trên, danh sách thật rỗng nên `get(0)` ném exception nếu chạy thật. `doReturn` chặn lời gọi lúc khai báo stub và không yêu cầu method thật chạy.

### Với phương thức `void`

`when(mock.voidMethod())` không thể dùng như giá trị của `when(...)` vì biểu thức có kiểu `void`. Cần API phù hợp:

```java
interface AuditLog {
    void record(String message);
}

AuditLog audit = mock(AuditLog.class);
audit.record("PAYMENT_OK"); // Mock thông thường: void chưa stub không làm gì.
verify(audit).record("PAYMENT_OK");
```

Nếu cần mô phỏng lỗi:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Audit unavailable"))
    .when(audit).record("PAYMENT_OK");
```

Nếu dùng spy và muốn ngăn tác dụng phụ của method `void` thật, cân nhắc `doNothing()` hoặc `doAnswer(...)`. Hai API này **không yêu cầu method thật chạy trong lúc setup** theo cách `when(spy.method())` có thể gây ra.

## 10. Kiểu Java, khả năng intercept và giới hạn kỹ thuật

Mockito rất linh hoạt, nhưng không phải mọi kiểu và phương thức Java đều có cùng giới hạn.

### `final` class và `final` method

Các phiên bản Mockito hiện đại với mock maker hỗ trợ phù hợp có thể mock nhiều class và method `final`. Tuy nhiên, **khả năng thực tế phụ thuộc phiên bản Mockito, mock maker, bytecode instrumentation và môi trường Java**. Dự án cũ hoặc cấu hình khác có thể không hỗ trợ.

Nếu `mock(FinalClass.class)` thất bại, không nên thử chuyển ngẫu nhiên giữa `when` và `doReturn`: chúng là hai API *stubbing*, không sửa được lỗi *tạo mock*. Hãy kiểm tra cấu hình Mockito/Byte Buddy và cân nhắc cô lập dependency qua interface.

### `private`, `static` và constructor

- Method `private` không thể stub hoặc verify trực tiếp bằng cú pháp Mockito thông thường. Hãy kiểm thử hành vi **công khai/quan sát được** của lớp hoặc tách một dependency phù hợp.
- `mock(SomeClass.class)` là thao tác mock **instance**; nó không đồng nghĩa tất cả static method của class cũng được mock. Mockito có API mock static riêng với scope cần đóng đúng cách khi thật sự cần.
- Tạo mock class **không tự động chạy constructor**, trừ khi yêu cầu bằng settings thích hợp. Không được dùng kết quả method thật đụng state chưa khởi tạo như bằng chứng logic đúng.
- Với `sealed` hierarchy, class loader, Java module, native method hoặc framework proxy đặc biệt, khả năng mock phụ thuộc giới hạn kỹ thuật của runtime và mock maker; đừng giả định luôn hoạt động như class thông thường.

### Checked exception và contract kiểu

Khi stub phương thức khai báo checked exception:

```java
import java.io.IOException;

abstract class FileImporter {
    abstract String importFile(String path) throws IOException;
}
```

Mockito có thể cấu hình lỗi phù hợp hợp đồng:

```java
FileImporter importer = mock(FileImporter.class);
when(importer.importFile("missing.csv"))
    .thenThrow(new IOException("File not found"));
```

Snippet trên cần đặt trong test method có `throws IOException` hoặc bắt exception checked ở bước khai báo theo quy tắc Java. Đừng cấu hình một checked exception không tương thích với chữ ký method rồi mong Mockito chấp nhận.

**Nguyên tắc:** type checking của Java vẫn áp dụng cho mã test. Mockito không cho phép truyền giá trị trả về sai kiểu hoặc bỏ qua hợp đồng checked exception chỉ vì dependency là mock.

## 11. Những bẫy thiết kế test với class thay vì interface

| Lỗi thường gặp | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Tưởng `mock(Concrete.class)` chạy code thật | Method chưa stub trả giá trị mặc định | Dùng object thật nếu muốn test logic; hoặc stub rõ |
| Tưởng method concrete trong abstract mock chạy thật | `mock(Abstract.class)` mặc định vẫn chặn method có body | Dùng subclass thật hoặc `CALLS_REAL_METHODS` khi có lý do |
| Dùng `CALLS_REAL_METHODS` trên class nhiều field chưa khởi tạo | Có thể sai kết quả hoặc NPE | Dùng constructor phù hợp, spy từ instance hoặc thiết kế lại dependency |
| Giữ `@InjectMocks` trên một abstract SUT và mong tự tạo subclass | Không có thông tin về triển khai cụ thể | Khởi tạo lớp con thật và inject dependency rõ |
| Dùng `when(spy.method())` trên method có I/O | Method thật có thể chạy ngay lúc khai báo | Dùng `doReturn` hoặc mock dependency ở ranh giới |
| Mock một lớp chỉ vì viết test cho chính công thức của lớp | Test có thể chỉ xác minh stub tự tạo | Kiểm thử object thật, dùng input/output nghiệp vụ |
| Verify mọi method nội bộ của partial mock | Refactor làm test hỏng dù hành vi ngoài không đổi | Assert kết quả và verify tương tác thuộc hợp đồng |
| Thêm `verifyNoMoreInteractions` mặc định | Cấm cả lời gọi phụ hợp lệ | Chỉ dùng khi không còn tương tác nào khác là một ràng buộc |
| Dùng mock thay fake cho workflow nhiều trạng thái | Stubbing chồng chéo khó theo dõi | Fake in-memory đơn giản, nếu hợp đồng cho phép |
| Bỏ qua giới hạn runtime với final/sealed/inline | Tạo mock thất bại ở CI hoặc JDK khác | Kiểm tra dependency/mock maker và thiết kế port rõ ràng |

### Dấu hiệu test đang xác minh chính stub của mình

```java
ShippingCalculator shipping = mock(ShippingCalculator.class);
when(shipping.feeInCents(3)).thenReturn(4_500);
assertEquals(4_500, shipping.feeInCents(3));
```

Test trên cho biết **Mockito stub hoạt động**, nhưng **không kiểm tra công thức `weightKg * 1_500` của lớp thật**. Nếu đang cần test `ShippingCalculator`, hãy tạo `new ShippingCalculator()` rồi assert giá trị thực. Nếu đang cần test `OrderService` dùng `ShippingCalculator` như dependency, hãy stub và gọi **OrderService thật**; assert kết quả của service.

Lựa chọn đối tượng kiểm thử (SUT) và dependency cần cô lập phải rõ ràng trước khi tạo mock.

## 12. Mẫu quyết định khi gặp lớp cụ thể/trừu tượng

```mermaid
flowchart TD
    A["Gặp dependency có kiểu class hoặc abstract class"] --> B{"Muốn test chính logic của class này?"}
    B -- "Không: chỉ cô lập dependency" --> C["mock(Type.class) + stub tối thiểu"]
    B -- "Có" --> D{"Có thể chạy triển khai thật an toàn?"}
    D -- "Có" --> E["Tạo object thật hoặc subclass thật"]
    D -- "Không / phải giữ một phần" --> F["Xem xét spy hoặc CALLS_REAL_METHODS"]
    F --> G{"Method thật phụ thuộc field/constructor?"}
    G -- "Có" --> H["Chuẩn bị constructor/state bằng instance hoặc useConstructor"]
    G -- "Không" --> I["Stub phần trừu tượng cần thiết"]
    H --> I
    C --> J["Gọi SUT và assert hành vi quan sát được"]
    E --> J
    I --> J
```

Checklist:

1. **Kiểu Java là gì?** Interface, concrete class hay abstract class? Có method có body và method trừu tượng nào?
2. **Mục tiêu bài test là gì?** Kiểm tra SUT đang dùng dependency hay kiểm tra chính thuật toán của dependency?
3. **Có thực sự cần method thật?** Nếu không, `mock(Type.class)` và stub giá trị cụ thể là đủ.
4. **Method thật đọc trạng thái?** Đảm bảo constructor/field hợp lệ trước khi chọn `CALLS_REAL_METHODS` hoặc spy.
5. **Có phương thức có tác dụng phụ?** Không bật mặc định chạy real method cho HTTP, database, filesystem nếu không kiểm soát.
6. **Cần mock method abstract?** Stub kết quả cho lời gọi cần thiết; nếu muốn chạy method concrete bao quanh, cân nhắc subclass thật.
7. **Cần verify tương tác?** Chỉ verify những lời gọi thuộc hợp đồng; dùng matcher và `ArgumentCaptor` khi dữ liệu gửi ra ranh giới quan trọng.
8. **Test có bền khi refactor?** Tránh buộc method thật phải gọi chính xác các helper/internal method có thể thay đổi.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `mock(ShippingCalculator.class).feeInCents(3)` có thể trả `0` dù method thật tính `4_500`?

**Trả lời:** Vì mock mặc định không chạy body thật; `int` chưa được stub nhận giá trị mặc định.

**Câu 2.** Có thể tạo `DiscountPolicy policy = mock(DiscountPolicy.class)` dù đây là abstract class không?

**Trả lời:** Có. Mockito tạo mock tương thích với kiểu trừu tượng đó; không cần viết một subclass test chỉ để tạo mock. Nhưng các method có body vẫn không tự chạy thật theo default answer.

**Câu 3.** Với `mock(DiscountPolicy.class, CALLS_REAL_METHODS)`, method `finalPrice(...)` chạy thế nào?

**Trả lời:** Nếu method có triển khai thực, Mockito có thể gọi body thật; khi nó gọi method abstract đã stub, Mockito dùng stub. Không thể chạy “body thật” của method abstract vì method đó không có body.

**Câu 4.** Vì sao cần `useConstructor(25)` khi partial mock `FeeRule`?

**Trả lời:** Vì `CALLS_REAL_METHODS` một mình không đảm bảo constructor chạy. `handlingFee` có thể bằng 0 mặc định nếu constructor bị bỏ qua; `useConstructor(25)` khởi tạo state theo hợp đồng.

**Câu 5.** `mock(SomeClass.class, CALLS_REAL_METHODS)` và `spy(new SomeClass())` có luôn tương đương không?

**Trả lời:** Không. Spy từ instance dùng đối tượng đã được constructor khởi tạo; mock dùng `CALLS_REAL_METHODS` không mặc nhiên có state như vậy.

**Câu 6.** Muốn kiểm thử công thức thật của `ShippingCalculator`, nên mock lớp này rồi stub `feeInCents` không?

**Trả lời:** Không. Hãy tạo đối tượng thật và kiểm tra kết quả phép tính; mock chính method cần test chỉ chứng minh stub do test thiết lập.

**Câu 7.** Vì sao không nên dùng `@InjectMocks` với một SUT trừu tượng và mong Mockito tự chọn lớp con ứng dụng?

**Trả lời:** `@InjectMocks` không phải công cụ sinh triển khai nghiệp vụ cho một abstract class. Thông thường cần tự tạo lớp con cụ thể phù hợp và inject dependency rõ ràng.

**Ghi nhớ:** Mockito có thể mock **lớp cụ thể** và **lớp trừu tượng**, nhưng `mock(Type.class)` mặc định **không chạy phương thức thật**, kể cả method có body. Muốn chủ động gọi logic thật, hãy cân nhắc đối tượng/subclass thật, spy hoặc `CALLS_REAL_METHODS`; với partial mock phải kiểm soát constructor và trạng thái. Chỉ mock những dependency cần cô lập, kiểm tra hành vi nghiệp vụ quan sát được và verify tương tác vừa đủ để unit test Java rõ ràng, đáng tin cậy và ít vỡ khi refactor.
