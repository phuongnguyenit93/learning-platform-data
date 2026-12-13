# Phân biệt spy với mô hình ủy quyền bằng `delegatesTo`

Trong Mockito, **spy** và **mock có default answer `delegatesTo(...)`** đều có thể cho phép một số lời gọi thực thi logic của đối tượng thật, trong khi những lời gọi khác được stub. Vì vậy, nhìn từ bên ngoài, hai cách đôi khi có vẻ giống nhau: khi chưa stub, ta thấy kết quả của phương thức thật; khi stub, Mockito trả giá trị do test định nghĩa.

Nhưng cơ chế bên trong **khác biệt đáng kể**:

- Với `Mockito.spy(realObject)`, Mockito tạo một **spy là đối tượng riêng**, sao chép trạng thái ban đầu từ đối tượng cung cấp (không phải phép sao chép sâu toàn bộ đồ thị đối tượng). Các phương thức không bị stub chạy trên **spy**; những lời gọi `this.otherMethod(...)` có thể tiếp tục đi qua spy, nên có thể được stub và ghi nhận để `verify(...)`.
- Với `Mockito.mock(Type.class, AdditionalAnswers.delegatesTo(delegate))`, Mockito tạo một **mock**, mặc định chuyển các lời gọi không được stub sang **đối tượng delegate**. Logic chạy trên delegate, với trạng thái của delegate; lời gọi nội bộ `this.otherMethod(...)` diễn ra trên delegate, **không đi qua mock**, nên không bị stub/verify trên mock như lời gọi bên ngoài.

Bài thuộc chương **Spy và mock một phần** trong module thực hành test double và Mockito trên Java. Ta sẽ kiểm chứng khác biệt về **trạng thái, self-invocation, stubbing, verification và tác dụng ngoài**, rồi xác định khi nào nên sử dụng mỗi cơ chế mà vẫn tránh tạo bài test dễ vỡ khi refactor.

## 1. Hai đường đi khác nhau của cùng một lời gọi

### Spy: method thật chạy trên spy

~~~mermaid
flowchart TD
    T["Unit test / SUT thật"] --> S["Mockito spy<br/>instance riêng"]
    S --> M{"Method được stub?"}
    M -->|Có| V["Giá trị / lỗi do stub"]
    M -->|Không| R["Chạy method thật trên spy"]
    R --> I["this.otherMethod(...)<br/>có thể đi qua spy"]
    I --> L["Mockito có thể ghi nhận / stub"]
~~~

Nếu `calculate()` thật gọi `normalize()` trên `this`, call đó thường được Mockito spy quan sát (giả sử các method là những method có thể bị Mockito chặn, không gặp giới hạn mock maker/JVM).

### Delegation: method thật chạy trên delegate

~~~mermaid
flowchart TD
    T["Unit test / SUT thật"] --> M["Mockito mock<br/>defaultAnswer=delegatesTo(real)"]
    M --> Q{"Method được stub?"}
    Q -->|Có| V["Giá trị / lỗi do stub"]
    Q -->|Không| D["Chuyển lời gọi sang real delegate"]
    D --> R["Method thật chạy trên delegate"]
    R --> I["this.otherMethod(...)<br/>gọi trực tiếp trên delegate"]
    I --> X["Không được ghi nhận như<br/>lời gọi trên Mockito mock"]
~~~

Lời gọi **đi từ SUT vào mock** vẫn có thể được `verify(mock)`. Chỉ các lời gọi *bên trong delegate* không tự động bị coi là lời gọi khác trên mock.

Hai sơ đồ mô tả hoạt động thông thường đối với các phương thức instance có thể mock được. Các giới hạn riêng cho phương thức `static`, `private`, `final`, native hoặc cấu hình mock maker cần được xét theo phiên bản Mockito/JDK đang dùng; không suy luận một trường hợp đặc biệt chỉ từ sơ đồ.

## 2. Cú pháp tạo spy và mock ủy quyền

Giả sử ta có interface và implementation thật:

~~~java
interface FeePolicy {
    int surcharge(String plan);
}

final class LegacyFeePolicy implements FeePolicy {
    private int calls;

    @Override
    public int surcharge(String plan) {
        calls++;
        return "VIP".equals(plan) ? 10 : 20;
    }

    int calls() {
        return calls;
    }
}
~~~

Ba cách tạo test double:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.withSettings;

LegacyFeePolicy real = new LegacyFeePolicy();

// 1. Spy trên đối tượng thật; Mockito tạo instance spy riêng.
LegacyFeePolicy spyPolicy = spy(real);

// 2. Mock interface, chuyển lời gọi không stub cho real.
FeePolicy delegatingPolicy = mock(
    FeePolicy.class,
    delegatesTo(real)
);

// 3. Cùng mô hình ủy quyền qua MockSettings.
FeePolicy anotherDelegatingMock = mock(
    FeePolicy.class,
    withSettings().defaultAnswer(delegatesTo(real))
);
~~~

`delegatesTo` thuộc `org.mockito.AdditionalAnswers`. Dạng `mock(Type.class, delegatesTo(real))` dùng overload của `mock` nhận `Answer` làm default answer; dạng `withSettings().defaultAnswer(...)` hữu ích khi phải phối hợp cấu hình mock khác.

**Lưu ý:** Dòng `spy(real)` không trả về chính biến `real`. Trong Mockito, spy tạo đối tượng giả có trạng thái ban đầu được sao chép. Trong khi đó, `delegatingPolicy` là mock riêng, nhưng các lời gọi chưa stub được thực hiện trên chính `real` đã cung cấp. Nếu gọi trực tiếp `real.surcharge(...)`, Mockito **không** ghi nhận đó là lời gọi vào `delegatingPolicy`.

## 3. Thí nghiệm A: spy có trạng thái riêng, delegate dùng trạng thái thật

Dùng một class nhỏ để quan sát trực tiếp thay vì suy đoán:

~~~java
final class MutableCounter {
    private int count;

    MutableCounter(int initial) {
        this.count = initial;
    }

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
~~~

Bài test sau minh họa từng bước:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class SpyVersusDelegateStateTest {
    @Test
    void spySaoChepTrangThaiConDelegateDungDoiTuongGoc() {
        MutableCounter real = new MutableCounter(10);
        MutableCounter copySpy = spy(real);
        MutableCounter delegating = mock(
            MutableCounter.class,
            delegatesTo(real)
        );

        assertNotSame(real, copySpy);

        // Tăng trạng thái trực tiếp trên real.
        real.increment();
        assertEquals(11, real.value());
        assertEquals(10, copySpy.value());
        assertEquals(11, delegating.value());

        // Method thật của spy thay đổi trạng thái spy.
        copySpy.increment();
        assertEquals(11, copySpy.value());
        assertEquals(11, real.value());

        // Lời gọi trên mock ủy quyền làm thay đổi real.
        delegating.increment();
        assertEquals(12, real.value());
        assertEquals(12, delegating.value());
        assertEquals(11, copySpy.value());
    }
}
~~~

**Giải thích kết quả:**

- Khi tạo `copySpy`, trường `count` có giá trị ban đầu `10`. Sau đó `real.increment()` không tăng `copySpy.count`.
- Khi gọi `copySpy.increment()` mà chưa stub, method thật chạy trên spy và tăng trạng thái **của spy**.
- Khi gọi `delegating.increment()`, Mockito chuyển sang `real.increment()`; vì thế giá trị trên `real` thay đổi.
- `delegating.value()` chuyển tiếp đến `real.value()`, nên quan sát được giá trị mới nhất từ real.

Không nên diễn giải spy là một **deep copy**. Nếu đối tượng có trường tham chiếu tới một `List` mutable hoặc một service khác, các tham chiếu bên trong có thể vẫn trỏ tới cùng đối tượng. Vì vậy, **trạng thái đơn giản được sao chép** không đồng nghĩa cô lập an toàn mọi tài nguyên được tham chiếu.

## 4. Thí nghiệm B: self-invocation đi qua spy nhưng không đi qua delegating mock

Đây là khác biệt thường gây test thất bại khi chuyển từ `spy(...)` sang `delegatesTo(...)`.

Ta có một component với method `render(...)` gọi `normalize(...)` nội bộ:

~~~java
import java.util.Locale;

class TextFormatter {
    String normalize(String raw) {
        return raw.trim().toUpperCase(Locale.ROOT);
    }

    String render(String raw) {
        return "[" + normalize(raw) + "]";
    }
}
~~~

Với spy, ta có thể stub `normalize(...)` rồi gọi `render(...)`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class SpySelfInvocationTest {
    @Test
    void spyCoTheStubPhuongThucDuocGoiNoiBo() {
        TextFormatter formatter = spy(new TextFormatter());

        doReturn("OVERRIDE").when(formatter).normalize(" hi ");

        assertEquals("[OVERRIDE]", formatter.render(" hi "));
        verify(formatter).render(" hi ");
        verify(formatter).normalize(" hi ");
    }
}
~~~

Vì code thật của `render` chạy trên **spy**, lời gọi `this.normalize(" hi ")` được Mockito chặn theo stub và trả `"OVERRIDE"`. `verify(formatter).normalize(" hi ")` cũng quan sát được lời gọi đó.

Bây giờ thay spy bằng một mock ủy quyền:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class DelegateSelfInvocationTest {
    @Test
    void noiBoChayTrenDelegateVaBoQuaStubCuaMock() {
        TextFormatter real = new TextFormatter();
        TextFormatter forwarding = mock(
            TextFormatter.class,
            delegatesTo(real)
        );

        doReturn("OVERRIDE").when(forwarding).normalize(" hi ");

        assertEquals("[HI]", forwarding.render(" hi "));

        verify(forwarding).render(" hi ");
        verify(forwarding, never()).normalize(" hi ");
    }
}
~~~

Đường gọi là `forwarding.render(" hi ")` → `real.render(" hi ")` → `real.normalize(" hi ")`. Stub của `forwarding.normalize(" hi ")` **không có hiệu lực** với lời gọi `normalize` nội bộ xảy ra trên `real`. Mockito chỉ ghi nhận lời gọi bên ngoài `render` đi vào `forwarding`, không ghi nhận lời gọi trực tiếp trong `real` như tương tác trên mock.

Tuy nhiên, nếu test gọi **trực tiếp**:

~~~java
assertEquals("OVERRIDE", forwarding.normalize(" hi "));
~~~

thì stub trên mock có hiệu lực. Vì vậy không thể kết luận `delegatesTo` “không hỗ trợ stubbing”: nó hỗ trợ stubbing **lời gọi vào mock**, nhưng không “can thiệp xuyên vào” những lời gọi tự thân bên trong delegate.

### So sánh trên một dòng

| Hành vi | `spy(real)` | `mock(Type.class, delegatesTo(real))` |
| --- | --- | --- |
| `wrapper.render(" hi ")` chưa stub | Chạy `render` thật trên spy. | Chạy `render` thật trên delegate. |
| Trong `render` gọi `this.normalize(...)` | Có thể đi qua Mockito spy. | Chạy trực tiếp trên delegate. |
| Stub `normalize(...)` tác động self-call | Có thể tác động, nếu method chặn được. | **Không** tác động đến self-call của delegate. |
| `verify(wrapper).normalize(...)` sau chỉ một `render(...)` | Có thể thành công. | Không thấy self-call; sẽ thất bại nếu kỳ vọng đã gọi. |
| `verify(wrapper).render(...)` | Ghi nhận lời gọi bên ngoài. | Ghi nhận lời gọi bên ngoài. |

**Đây là khác biệt về kiến trúc quan sát**, không phải lỗi của Mockito. Nếu cần stub một lời gọi nội bộ, cân nhắc tách nó thành **phụ thuộc được inject** thay vì dùng partial mock; cách đó thường rõ ràng và ổn định hơn khi refactor.

## 5. Vì sao nên dùng `doReturn` thay `when(...).thenReturn(...)`?

Với mock thông thường, `when(mock.method()).thenReturn(value)` thường đơn giản. Nhưng với spy hoặc mock đang ủy quyền, biểu thức `mock.method()` **được Java đánh giá tại lúc khai báo stubbing** và có thể chạy implementation thật.

Ví dụ với class có method gây thay đổi trạng thái:

~~~java
class SequenceCounter {
    private int next = 1;

    int takeNext() {
        return next++;
    }

    int peek() {
        return next;
    }
}
~~~

**Không nên** viết:

~~~java
// Ví dụ cố ý nguy hiểm; trên spy hoặc delegating mock,
// takeNext() có thể chạy trong chính bước stubbing.
// when(wrapper.takeNext()).thenReturn(99);
~~~

Trong trường hợp này, `takeNext()` có thể tăng counter **trước cả bước Act**. Nếu method thật gọi database, HTTP hoặc ném lỗi, cấu hình test có thể gây tác dụng ngoài hoặc fail ngay.

Cách an toàn hơn:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn(99).when(wrapper).takeNext();
~~~

Ở đây `wrapper` được hiểu là spy hoặc delegating mock đã tạo từ `SequenceCounter`. `doReturn(...)` thiết lập phản hồi mà **không chạy thân method thật trong quá trình stubbing**.

Bài test độc lập:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class SafeStubbingTest {
    @Test
    void doReturnKhongKichHoatMethodThatKhiCauHinh() {
        SequenceCounter original = new SequenceCounter();
        SequenceCounter spyCounter = spy(original);
        SequenceCounter delegatedCounter = mock(
            SequenceCounter.class,
            delegatesTo(original)
        );

        doReturn(99).when(spyCounter).takeNext();
        doReturn(77).when(delegatedCounter).takeNext();

        assertEquals(1, original.peek());
        assertEquals(1, spyCounter.peek());

        assertEquals(99, spyCounter.takeNext());
        assertEquals(77, delegatedCounter.takeNext());

        assertEquals(1, original.peek());
        assertEquals(1, spyCounter.peek());
    }
}
~~~

Đừng suy rộng rằng `doReturn(...)` luôn tốt hơn cho mọi test. Nó ít được kiểm tra kiểu ở compile time hơn `when(...).thenReturn(...)`; trên **mock thuần**, cú pháp `when–thenReturn` thường dễ đọc hơn. Với spy/delegating mock, `doReturn` hữu ích khi muốn tránh method thật trong bước cấu hình.

Tương tự, dùng `doThrow(...).when(wrapper).method(...)` khi cần mô phỏng ngoại lệ mà không gọi thật lúc setup. Với method `void`, dùng `doNothing()`, `doThrow(...)` hoặc `doAnswer(...)` theo mục tiêu; không dùng `when(wrapper.voidMethod())`.

## 6. Ví dụ service thật với một cộng tác viên legacy

Để thấy `delegatesTo` có vai trò như **test double cho một phụ thuộc**, giả sử một service tính tổng phí, trong đó `FeePolicy` chứa logic cũ có trạng thái. Ta muốn giữ hành vi thật cho các gói bình thường nhưng stub riêng gói miễn phí phục vụ test.

~~~java
interface FeePolicy {
    int surcharge(String plan);
}

final class LegacyFeePolicy implements FeePolicy {
    private int calls;

    @Override
    public int surcharge(String plan) {
        calls++;
        return "VIP".equals(plan) ? 10 : 20;
    }

    int calls() {
        return calls;
    }
}

final class CheckoutService {
    private final FeePolicy feePolicy;

    CheckoutService(FeePolicy feePolicy) {
        this.feePolicy =
            java.util.Objects.requireNonNull(feePolicy);
    }

    int totalFor(String plan, int baseAmount) {
        if (baseAmount < 0) {
            throw new IllegalArgumentException("Số tiền âm");
        }
        return baseAmount + feePolicy.surcharge(plan);
    }
}
~~~

Unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class CheckoutDelegatingMockTest {
    @Test
    void chiStubNhanhDacBietConLaiUyQuyenChoLegacy() {
        LegacyFeePolicy realLegacy = new LegacyFeePolicy();
        FeePolicy partial = mock(
            FeePolicy.class,
            delegatesTo(realLegacy)
        );

        // Không gọi realLegacy.surcharge("FREE") trong Arrange.
        doReturn(0).when(partial).surcharge("FREE");

        CheckoutService service = new CheckoutService(partial);

        assertEquals(120, service.totalFor("STANDARD", 100));
        assertEquals(100, service.totalFor("FREE", 100));

        // STANDARD đi qua delegate; FREE chỉ dùng stub.
        assertEquals(1, realLegacy.calls());

        // Verification quan sát các lời gọi bên ngoài trên mock.
        verify(partial).surcharge("STANDARD");
        verify(partial).surcharge("FREE");
    }
}
~~~

Điểm chính:

1. `CheckoutService` là SUT thật, không bị mock.
2. `partial` là một **Mockito mock** được truyền vào constructor; các lời gọi chưa stub đi tới `realLegacy`.
3. `surcharge("STANDARD")` chạy code thật trên `realLegacy` nên tăng `calls`.
4. `surcharge("FREE")` khớp stub `doReturn(0)` nên không gọi code thật và không tăng `calls`.
5. `verify(partial)` xác minh **lời gọi từ SUT sang mock**, không phải các lời gọi nội bộ bên trong legacy implementation.

Đây là ví dụ cho tình huống cần một phần hành vi thật. Nó **không** có nghĩa partial mock là lựa chọn mặc định. Nếu chỉ cần kiểm tra quy tắc `baseAmount + fee` của `CheckoutService`, một mock `FeePolicy` bình thường với `when(...).thenReturn(...)` thường đơn giản và ổn định hơn. Không nên thêm logic legacy thật vào unit test nếu điều đó làm mục tiêu kiểm thử trở nên mơ hồ.

## 7. Verification: quan sát ranh giới, không giả định quan sát mọi lời gọi

### Những gì `verify(mock)` nhìn thấy

Với delegating mock, Mockito vẫn ghi nhận các lời gọi đi vào mock từ SUT hoặc test:

~~~java
FeePolicy partial = mock(
    FeePolicy.class,
    delegatesTo(new LegacyFeePolicy())
);

new CheckoutService(partial).totalFor("VIP", 100);

verify(partial).surcharge("VIP"); // Lời gọi qua mock.
~~~

Nếu test gọi trực tiếp `realLegacy.surcharge("VIP")` thay vì qua `partial`, Mockito **không** ghi nhận lời gọi đó trên `partial`.

### Những gì `verify(mock)` không nhìn thấy

Giả sử delegate có:

~~~java
class ReportingCalculator {
    int parse(String text) {
        return Integer.parseInt(text.trim());
    }

    int doubleValue(String text) {
        return parse(text) * 2;
    }
}
~~~

Sau `delegating.doubleValue(" 8 ")`, Mockito ghi nhận `doubleValue(...)` trên mock; lời gọi `parse(...)` chạy trên delegate. Đoạn này sẽ **không** xác minh được self-call của delegate:

~~~java
// Đoạn sai về kỳ vọng, chỉ minh họa:
// verify(delegating).parse(" 8 ");
~~~

Nếu `doubleValue(" 8 ")` trả đúng `16`, assertion kết quả thường đã đủ; không nên verify `parse(...)` chỉ vì muốn đo độ bao phủ. Các lời gọi nội bộ là **chi tiết triển khai** và việc chốt chúng vào test có thể làm test vỡ khi refactor.

### Có cần dùng ArgumentCaptor không?

Nếu một SUT tự tạo object gửi tới cộng tác viên, vẫn có thể dùng captor trên lời gọi đi qua mock:

~~~java
ArgumentCaptor<FeeRequest> captor =
    ArgumentCaptor.forClass(FeeRequest.class);

verify(mockPort).calculate(captor.capture());
FeeRequest actual = captor.getValue();
~~~

`FeeRequest` và `mockPort` là kiểu/biến minh họa của một API có method `calculate(FeeRequest)`; đây không phải một bài test tự chạy. Captor chỉ ghi nhận **đối số trên lời gọi mock đã được verify**; nó không thu lời gọi ẩn bên trong delegate. Khi cần kiểm tra một giá trị cụ thể đã biết, `verify(partial).surcharge("VIP")` ngắn và rõ hơn.

## 8. Lựa chọn giữa spy, `delegatesTo`, mock thường và fake

| Lựa chọn | Hành vi mặc định | Trạng thái | Có thể stub/verify self-call? | Khi cân nhắc |
| --- | --- | --- | --- | --- |
| `mock(FeePolicy.class)` | Không chạy logic thật; dùng câu trả lời mặc định. | Trạng thái do test quy định qua stubbing. | Không có self-call thật nếu không gọi code thật. | **Ưu tiên** cô lập phụ thuộc đơn giản. |
| `spy(real)` | Chạy method thật trên spy khi chưa stub. | Sao chép trạng thái ban đầu từ real; có thể chia sẻ tham chiếu nested. | **Thường có**, nếu method có thể bị Mockito chặn. | Cần thử một phần hành vi của đối tượng thật và quan sát self-call. |
| `mock(Type.class, delegatesTo(real))` | Chuyển lời gọi chưa stub sang real. | Delegate thật sở hữu và thay đổi trạng thái. | **Không**, với self-call chạy trong delegate. | Tình huống legacy đặc thù cần ủy quyền một phần nhưng vẫn có mock ở ranh giới. |
| Fake trong bộ nhớ | Chạy một triển khai đơn giản do test tự viết. | Có trạng thái theo thiết kế fake. | Không dùng `verify` Mockito nếu không bọc bằng mock; assert trạng thái fake. | Luồng nhiều thao tác hoặc trạng thái phức tạp cần mô hình ổn định. |
| Đối tượng thật + integration test | Chạy production implementation với hạ tầng phù hợp. | Trạng thái/tác dụng ngoài thực. | Kiểm tra kết quả hoặc quan sát hệ thống ngoài. | Cần chứng minh adapter HTTP/SQL/file thật hoạt động. |

Một câu hỏi định hướng tốt là: **Test đang kiểm tra quy tắc nào của SUT?** Nếu việc gọi method thật của cộng tác viên không cần thiết để chứng minh quy tắc đó, đừng dùng partial mock chỉ vì API cho phép.

### `delegatesTo` không tự động là mẫu thiết kế Delegation trong production

`AdditionalAnswers.delegatesTo(real)` là **chiến lược default answer của Mockito**, không thay thế việc thiết kế một decorator/wrapper rõ ràng trong code thật. Nếu nhu cầu chuyển tiếp, thêm caching hoặc giám sát lời gọi là tính năng production, hãy viết lớp triển khai interface và ủy quyền có chủ đích; sau đó kiểm thử lớp wrapper bằng unit test bình thường.

## 9. Các bẫy về trạng thái, tham chiếu và tài nguyên

### (1) “Spy luôn độc lập tuyệt đối với real”

Sai. Spy không phải deep copy. Trường primitive hoặc giá trị bất biến được sao chép tại thời điểm tạo, nhưng nếu có trường tham chiếu trỏ đến một `List` mutable, object con, connection hoặc singleton, spy có thể **chia sẻ tham chiếu đó** với real. Khi method thật sửa object được tham chiếu, hai bên vẫn có thể quan sát cùng thay đổi.

Đừng coi spy là môi trường cách ly an toàn cho filesystem, network, transaction hoặc state global.

### (2) “`delegatesTo` chỉ copy dữ liệu lúc tạo”

Sai. Chính delegate thật sẽ thực thi method khi chưa stub. Nếu một lời gọi thay đổi trạng thái delegate, những lời gọi sau có thể thấy thay đổi đó. Lưu ý: mock có thể áp stubbing lên một số method và **không** gọi delegate cho những lần khớp stub; vì vậy trạng thái delegate không nhất thiết thay đổi giống như khi gọi implementation liên tục.

### (3) “Mọi method của delegate đều có thể được verify”

Sai. `verify(delegatingMock)` không nhìn thấy lời gọi trực tiếp lên delegate hoặc self-call bên trong delegate. Nó quan sát các lời gọi đi qua mock. Nếu yêu cầu cần chứng minh outcome nội bộ, ưu tiên assertion trên kết quả hoặc trạng thái có ý nghĩa thay vì cố verify những method không đi qua mock.

### (4) “Stubbing partial mock không có tác dụng ngoài”

Sai khi dùng `when(wrapper.method())`: Java thực thi biểu thức method để Mockito ghi stubbing. Với spy hoặc delegated default answer, method thật có thể chạy ngay tại thời điểm setup. Ưu tiên `doReturn`/`doThrow`/`doAnswer` khi cần tránh điều đó.

### (5) “Có thể dùng mock ủy quyền để kiểm thử hạ tầng thật mà không tốn chi phí”

Sai. Delegate thật vẫn có thể mở socket, truy cập cơ sở dữ liệu hoặc làm tác dụng ngoài. Một mock forwarding **không cách ly** các thao tác đi qua delegate; nó chỉ điều khiển các method mà bạn stub và ghi nhận những tương tác đi vào mock.

### (6) “Partial mock giúp test bền hơn”

Không nhất thiết. Nếu test stub method nội bộ để ép SUT vào một nhánh, nó có thể gãy khi code được refactor nhưng nghiệp vụ không thay đổi. Hãy tách phụ thuộc qua constructor, dùng interface rõ nghĩa, assert kết quả công khai và verify những tác động cần thiết.

## 10. Cú pháp annotation và những API dễ nhầm

Mockito hỗ trợ `@Spy` khi kết hợp với cơ chế khởi tạo annotation thích hợp, ví dụ `MockitoExtension` cho JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AnnotatedSpyTest {
    @Spy
    TextFormatter formatter = new TextFormatter();

    @Test
    void methodThatCoTheChayTrenSpy() {
        assertEquals("[HI]", formatter.render(" hi "));
    }
}
~~~

`@Spy` **không đồng nghĩa** với `delegatesTo`. Nó tạo spy của object, và MockitoExtension chịu trách nhiệm khởi tạo annotation. Ngược lại, cách thường thấy để tạo delegating mock là gọi tường minh `mock(Type.class, delegatesTo(real))`.

Một số API dễ bị đánh đồng:

- `Mockito.spy(real)`: tạo spy từ instance, sao chép trạng thái ban đầu.
- `Mockito.mock(Type.class, AdditionalAnswers.delegatesTo(real))`: tạo mock có default answer chuyển tiếp sang delegate.
- `Mockito.CALLS_REAL_METHODS` (hay `Answers.CALLS_REAL_METHODS`): default answer cố chạy method thật **trên mock**. Nó không tự mang trạng thái khởi tạo từ một real object giống `spy(real)` và không phải forwarding sang object ngoài như `delegatesTo(real)`.
- `thenCallRealMethod()`: chỉ định một lời gọi cụ thể chạy implementation thật nếu có thể; không tương đương với truyền toàn bộ instance delegate vào Mockito.
- `@InjectMocks`: cố gắng gắn mock/spy vào SUT theo cơ chế injection; không biến SUT thành spy hoặc tạo mô hình ủy quyền mặc định.

Nếu SUT có constructor rõ ràng, hãy gọi constructor tường minh khi test cần biết chính xác cộng tác viên nào được cấp. Không thêm `@InjectMocks` chỉ để giảm vài dòng mà làm luồng phụ thuộc trở nên khó đọc.

## 11. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể gặp | Cách kiểm tra / sửa |
| --- | --- | --- |
| Spy không thấy thay đổi vừa thực hiện trên real | Spy chứa trạng thái ban đầu được sao chép; real không phải chính instance spy. | Thay đổi trên spy nếu muốn test hành vi spy; đừng dựa vào đồng bộ trạng thái giữa hai object. |
| Delegating mock thay đổi real ngoài dự kiến | Method chưa stub chạy trực tiếp trên delegate. | Kiểm tra những method được forward và tác dụng ngoài của chúng. |
| `verify(delegating).inner(...)` không thấy self-call | Inner call chạy trên delegate thay vì qua mock. | Assert kết quả hoặc chuyển logic cần kiểm soát sang dependency được inject. |
| Stub method nội bộ chỉ có hiệu lực ở spy, không có ở delegate | Self-invocation trên delegate bỏ qua stubbing của mock. | Test đúng đường gọi hoặc thiết kế lại ranh giới cô lập. |
| Trạng thái tăng ngay trong Arrange | `when(partial.method())` thực thi method thật lúc thiết lập. | Dùng `doReturn(...).when(partial).method(...)`. |
| `WrongTypeOfReturnValue` | `doReturn(...)` trả giá trị không tương thích kiểu trả về. | Kiểm tra chữ ký method và kiểu dữ liệu. |
| `UnnecessaryStubbingException` | Stub không được nhánh test sử dụng. | Xóa stub thừa, đặt sát test cần nó; không dùng `lenient()` theo thói quen. |
| Verify nhận sai số lần gọi | Ngoài lời gọi SUT, test/setup có gọi mock, hoặc đang verify chi tiết nội bộ. | Đọc các lời gọi đi qua mock; tránh gọi mock trực tiếp không cần thiết trong test. |
| Test gọi HTTP/database thật | Partial mock/spy vẫn chạy implementation chưa stub. | Mock cổng I/O hoặc dùng fake; kiểm thử adapter thật bằng integration test riêng. |
| Test fail sau refactor không đổi hành vi | Verify self-call, thứ tự hoặc method nội bộ. | Ưu tiên assertion kết quả và verify tác động hợp đồng, không khóa cấu trúc method. |

Một nguyên tắc chẩn đoán hiệu quả là hỏi: **Lời gọi mà test muốn kiểm tra diễn ra trên instance nào?** Nếu nó chạy trên `real`, một `verify(mock)` không thể tự “nhìn xuyên” vào real. Nếu nó chạy trên spy, hãy kiểm tra method có thể bị Mockito intercept và liệu stub có tác động đến đúng instance.

## 12. Bài tập: dự đoán hành vi của spy và delegating mock

Cho class sau:

~~~java
class DiscountEngine {
    private int checks;

    int baseDiscount(String tier) {
        checks++;
        return "VIP".equals(tier) ? 20 : 5;
    }

    int finalDiscount(String tier) {
        return baseDiscount(tier) + 2;
    }

    int checks() {
        return checks;
    }
}
~~~

Trong bài test:

~~~java
import static org.mockito.AdditionalAnswers.delegatesTo;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;

DiscountEngine real = new DiscountEngine();
DiscountEngine copySpy = spy(real);
DiscountEngine forwarded = mock(
    DiscountEngine.class,
    delegatesTo(real)
);

doReturn(50).when(copySpy).baseDiscount("VIP");
doReturn(50).when(forwarded).baseDiscount("VIP");
~~~

Hãy trả lời **trước khi chạy test**:

1. `copySpy.finalDiscount("VIP")` trả bao nhiêu? `copySpy.checks()` có tăng không?
2. `forwarded.finalDiscount("VIP")` trả bao nhiêu? `real.checks()` có tăng không?
3. `forwarded.baseDiscount("VIP")` khi gọi trực tiếp sẽ trả gì? Có tăng `real.checks()` không?
4. `verify(forwarded).baseDiscount("VIP")` có thành công nếu mới chỉ gọi `forwarded.finalDiscount("VIP")`?
5. Nếu dùng `when(forwarded.baseDiscount("VIP")).thenReturn(50)` thay `doReturn`, có thể phát sinh tác dụng gì ngay trong Arrange?
6. Khi cần kiểm thử output cuối cùng của một service sử dụng engine, có nhất thiết verify từng lời gọi nội bộ `baseDiscount(...)` không?

**Gợi ý đáp án:**

- `copySpy.finalDiscount("VIP")` trả `52`: method thật gọi `baseDiscount` trên spy, bị stub thành `50`, cộng thêm `2`. Do method thật `baseDiscount` không chạy ở nhánh đã stub nên `copySpy.checks()` vẫn là `0`.
- `forwarded.finalDiscount("VIP")` trả `22`: mock ủy quyền chạy `real.finalDiscount("VIP")`, bên trong `real.baseDiscount("VIP")` trả `20`, sau đó cộng `2`. `real.checks()` tăng `1`.
- Gọi trực tiếp `forwarded.baseDiscount("VIP")` trả `50` theo stub và không tăng thêm `real.checks()`.
- `verify(forwarded).baseDiscount("VIP")` **không** thấy self-call trên `real`. Nhưng nếu đã gọi trực tiếp `forwarded.baseDiscount("VIP")` như câu 3 thì verification có thể thành công vì chính lời gọi trực tiếp đó đã đi qua mock. Hãy tách các kịch bản khi thực hành để tránh lẫn lịch sử tương tác.
- Dạng `when(...).thenReturn(...)` trên delegating mock có thể **gọi method thật trên real ngay trong lúc cấu hình**, tăng bộ đếm. `doReturn` tránh chạy thật ở thời điểm setup.
- Nếu yêu cầu nghiệp vụ chỉ cam kết kết quả của service, assert kết quả đó thường đã đủ; verification self-call không cần thiết và có thể khiến test giòn.

## 13. Checklist trước khi chọn partial mock

1. **Mục tiêu:** Test đang bảo vệ kết quả nghiệp vụ hay cố chốt thuật toán nội bộ?
2. **Ranh giới:** Có thể mock interface của cộng tác viên trực tiếp và giữ SUT thật thay vì partial mock?
3. **Trạng thái:** Có hiểu spy sao chép state ban đầu, còn delegating mock sử dụng state của delegate?
4. **Tham chiếu:** Đối tượng có nested mutable state hoặc tài nguyên ngoài khiến spy/delegate gây tác dụng ngoài không?
5. **Self-call:** Có cần stub/verify phương thức được gọi qua `this`? Nếu có, `delegatesTo` không phù hợp cho mục tiêu đó.
6. **Stubbing an toàn:** Có cần `doReturn/doThrow/doAnswer` để tránh chạy method thật trong Arrange?
7. **Verification đúng chỗ:** Lời gọi cần quan sát đi **qua mock/spy** hay chạy trực tiếp trên delegate?
8. **Không verify quá mức:** Test có tránh `verifyNoMoreInteractions`, `InOrder`, số lần và self-call không thuộc hợp đồng?
9. **Tính ổn định:** Có phụ thuộc I/O, thời gian, global state hoặc thứ tự thread khó kiểm soát không?
10. **Kiến trúc:** Nếu phải partial mock nhiều method nội bộ, có nên tách một dependency qua constructor hoặc dùng fake có trạng thái rõ hơn?

**Tài liệu tra cứu:** Mockito Javadoc về [`AdditionalAnswers.delegatesTo(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/AdditionalAnswers.html), [`Mockito.spy(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html), và [`Mockito.doReturn(...)`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html). Hãy đối chiếu Javadoc với phiên bản Mockito/JDK của dự án, nhất là khi có phương thức `final` hoặc giới hạn mock maker.

**Ghi nhớ:** `spy(real)` dùng một **spy instance riêng với trạng thái ban đầu được sao chép**, còn `mock(Type.class, delegatesTo(real))` dùng **Mockito mock chuyển tiếp lời gọi chưa stub sang real delegate**. Sự khác nhau lộ rõ nhất ở **trạng thái và self-invocation**: spy có thể chặn và ghi nhận internal call trên spy, còn delegate chạy internal call trên chính nó, bỏ qua stubbing/verification của mock. Hãy chọn công cụ dựa trên ranh giới cần kiểm thử, ưu tiên kết quả và tương tác nghiệp vụ vừa đủ để unit test Java dễ đọc và ít vỡ khi refactor.

