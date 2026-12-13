# Varargs, mảng và kiểu nguyên thủy trong khai báo hành vi

> **Đặc điểm kiểu Java — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi viết unit test Java với Mockito, một lời khai báo như `when(mock.call(any())).thenReturn(...)` có thể trông rất đơn giản. Nhưng Java có **varargs** (`String...`, `int...`), **mảng** (`String[]`, `int[]`), **kiểu nguyên thủy** (`int`, `boolean`) và **wrapper** (`Integer`, `Boolean`). Chúng tác động trực tiếp đến việc Java chọn overload, Mockito ghi nhận đối số, matcher có khớp hay không, và cách stub trả giá trị. Bài này hướng dẫn lựa chọn matcher, `Answer` và `ArgumentCaptor` phù hợp; từ đó kiểm thử hành vi của SUT thật mà không phụ thuộc vào chi tiết biểu diễn tham số.

## 1. Mục tiêu và bản đồ vấn đề

Sau bài này, bạn cần phân biệt được:

1. `String...` và `String[]` là **cùng kiểu tham số ở mức chữ ký Java**, nhưng lời gọi `send("a", "b")` được trình biên dịch gom thành mảng.
2. Matcher cho **một phần tử varargs** khác matcher cho **toàn mảng varargs**; số lượng phần tử ảnh hưởng đến stubbing.
3. Mảng Java so sánh theo **tham chiếu** nếu gọi `equals` trực tiếp; khi kiểm tra nội dung nên dùng `Arrays.equals`, JUnit `assertArrayEquals` hoặc Mockito `aryEq`.
4. `anyInt()` và `intThat(...)` phù hợp với tham số `int`; `argThat(...)` dùng sai với primitive có thể gây lỗi *unboxing* trong lúc khai báo.
5. `int` không thể nhận `null`, còn `Integer`/`Integer[]` có thể; matcher phải phản ánh đúng hợp đồng.
6. Khi cần quan sát một mảng được SUT truyền tới phụ thuộc, `ArgumentCaptor<int[]>` hoặc `ArgumentCaptor<String[]>` có thể hữu ích.
7. `Answer` cho varargs cần hiểu sự khác nhau giữa **đối số raw** và **danh sách phần tử đã được Mockito mở rộng**.

Các ví dụ chính giả định **Mockito 5.x**, JUnit Jupiter và Java 17+. Nếu dự án sử dụng Mockito đời cũ, đặc biệt với matcher varargs, hãy xem lại hành vi ở phiên bản được pin trong dự án: cách Mockito đối sánh phần tử và toàn mảng varargs đã được cải thiện đáng kể ở Mockito 5.

## 2. Java nhìn varargs như thế nào?

Khai báo:

```java
interface NotificationPort {
    void send(String orderId, String... recipients);
}
```

cho phép hai kiểu gọi:

```java
notifications.send("ORD-17", "lan@example.com", "minh@example.com");

String[] recipients = {"lan@example.com", "minh@example.com"};
notifications.send("ORD-17", recipients);
```

Ở mức phương thức Java, tham số `recipients` có kiểu **`String[]`**. Trình biên dịch tạo một mảng cho các đối số được liệt kê, hoặc chuyển mảng có sẵn vào lời gọi. Vì vậy chữ ký:

```java
void send(String orderId, String... recipients);
```

tương ứng với kiểu tham số cuối là `String[]` ở bytecode. Java không cho phép khai báo thêm overload chỉ khác `...` và `[]`:

```java
// Không hợp lệ: hai chữ ký trùng nhau.
//
// void send(String orderId, String... recipients);
// void send(String orderId, String[] recipients);
```

### Ba dạng lời gọi có ý nghĩa khác nhau

```java
notifications.send("ORD-17");                      // Mảng rỗng.
notifications.send("ORD-17", "a@example.com");     // Mảng 1 phần tử.
notifications.send("ORD-17", "a@example.com", "b@example.com");
// Mảng 2 phần tử.
```

Nếu phương thức có `int...` thì bản chất tương tự, nhưng mảng nhận được là `int[]`, không phải `Integer[]`:

```java
interface QuantityCalculator {
    int totalUnits(int... quantities);
}

// Tương đương về dữ liệu được truyền:
calculator.totalUnits(2, 3);
calculator.totalUnits(new int[]{2, 3});
```

Từ góc độ Mockito, cần quyết định test đang yêu cầu **đúng hai phần tử** hay **bất kỳ số phần tử nào trong một mảng**. Không nên dùng matcher chung chung rồi giả định hai điều kiện này tương đương.

## 3. Mockito 5: matcher cho phần tử hay cho toàn mảng varargs?

Trong Mockito 5, có thể thể hiện rõ mục đích:

| Cú pháp (giả sử `join(String... parts)`) | Ý định trong Mockito 5 | Nhận xét |
| --- | --- | --- |
| `join()` | Lời gọi không có phần tử varargs. | Một mảng rỗng. |
| `join(anyString())` | Lời gọi có **một** phần tử `String` không `null`. | Không phải “bao nhiêu phần tử cũng được”. |
| `join(anyString(), anyString())` | Lời gọi có **hai** phần tử `String` không `null`. | Số matcher tương ứng số phần tử. |
| `join(any(String[].class))` | Đối sánh **toàn mảng `String[]`**. | Áp dụng cho các độ dài khác nhau, trừ mảng `null`. |
| `join(aryEq(new String[]{"A", "B"}))` | Nội dung mảng có đúng hai phần tử `A` và `B` theo thứ tự. | Diễn đạt equality theo nội dung mảng. |
| `join((String[]) isNull())` | Chính tham chiếu mảng varargs là `null`. | Khác một mảng chứa phần tử `null`. |

Với phương thức có một tham số trước varargs:

```java
interface MessageGateway {
    void publish(String topic, String... tags);
}
```

stubbing rõ ràng cho **hai tag**:

```java
doNothing().when(gateway)
        .publish(eq("orders"), anyString(), anyString());
```

Và stubbing theo **toàn mảng tag**:

```java
doNothing().when(gateway)
        .publish(eq("orders"), any(String[].class));
```

Ở đây `doNothing` chỉ minh họa vị trí matcher. Với một **mock thường** và phương thức `void` chưa stub, Mockito đã mặc định không thực hiện gì, nên **không cần khai báo `doNothing` chỉ để làm cho lời gọi an toàn**. Nếu muốn kiểm tra lời gọi từ SUT, dùng `verify`; nếu muốn mô phỏng exception, dùng `doThrow`.

**Quy tắc matcher:** trong cùng một invocation Mockito, nếu có dùng matcher cho một tham số, hãy dùng matcher cho các tham số còn lại. Do đó:

```java
// SAI: "orders" là literal nhưng tags dùng matcher.
// verify(gateway).publish("orders", any(String[].class));

// ĐÚNG:
verify(gateway).publish(eq("orders"), any(String[].class));
```

### Vì sao `any()` quá dễ gây hiểu nhầm?

`any()` là matcher generic và dễ tạo ra cách diễn giải không rõ ràng trong lời gọi varargs/overload. Với Mockito 5, nên ưu tiên **matcher có kiểu thể hiện rõ mong muốn**:

- `anyString()` nếu muốn khớp từng phần tử `String`.
- `anyInt()` nếu muốn khớp từng phần tử `int`.
- `any(String[].class)` hoặc `any(int[].class)` nếu muốn khớp **toàn mảng**.
- `aryEq(...)` nếu muốn **nội dung mảng cụ thể**.

Khi test có yêu cầu về độ dài, đừng dùng matcher quá rộng cho toàn mảng nếu như thế che mất lỗi về số lượng phần tử.

## 4. Mảng Java: bằng nội dung khác cùng object

Mảng là **object** trong Java, nhưng `equals` mặc định của mảng không so sánh các phần tử. Ví dụ:

```java
int[] expected = {2, 3};
int[] actual = {2, 3};

assertNotSame(expected, actual);
assertFalse(expected.equals(actual)); // Mảng dùng identity equality.
assertArrayEquals(expected, actual);  // JUnit: nội dung bằng nhau.
```

Trong production, code có thể tạo một mảng mới mà nội dung vẫn đúng. Nếu test chỉ quan tâm dữ liệu, đừng bắt buộc cùng instance.

### Mockito `aryEq(...)` và `same(...)`

`org.mockito.AdditionalMatchers.aryEq(...)` là matcher biểu diễn equality theo **nội dung mảng**:

```java
import static org.mockito.AdditionalMatchers.aryEq;

when(calculator.totalUnits(aryEq(new int[]{2, 3})))
        .thenReturn(5);
```

Điều này khác với:

```java
int[] original = {2, 3};

when(calculator.totalUnits(same(original)))
        .thenReturn(5);
```

Trong đoạn thứ hai, matcher `same(original)` chỉ khớp nếu đúng **cùng object `int[]`** được truyền đến mock. Một mảng mới `new int[]{2, 3}` có cùng nội dung sẽ không khớp `same`. Với tính toán số lượng, identity của mảng hiếm khi là yêu cầu nghiệp vụ; `aryEq` hoặc `ArgumentCaptor` thường phản ánh đúng ý định hơn.

Mockito cũng có cơ chế nhận biết mảng khi so sánh một số đối số với `eq(...)`, nhưng `aryEq(...)` diễn đạt rõ ràng và dễ đọc hơn khi chủ đích là **mảng có phần tử tương ứng bằng nhau**.

### Chọn đúng mức độ so sánh

| Loại giá trị | Java/JUnit | Mockito verification |
| --- | --- | --- |
| Hai `int[]` hoặc `String[]` có phần tử bằng nhau | `assertArrayEquals(a, b)` | `aryEq(expectedArray)` |
| Hai mảng là cùng reference | `assertSame(a, b)` | `same(originalArray)` |
| Hai số nguyên `int` bằng nhau | `assertEquals(3, n)` | `eq(3)` hoặc literal `3` |
| Hai `Integer` có giá trị bằng nhau | `assertEquals(a, b)` | `eq(expectedInteger)` |
| Một chuỗi varargs có số phần tử nhất định | `assertEquals(length, arr.length)` | Matcher theo từng phần tử hoặc captor rồi assert độ dài |

Với mảng nhiều chiều, lưu ý `Arrays.equals` là phép so sánh theo **phần tử ở một cấp**. Nếu phần tử của mảng cũng là mảng, `Arrays.deepEquals` / kiểm tra sâu của framework thích hợp có thể phù hợp hơn. Hãy chọn phép so sánh theo đúng hợp đồng thay vì đoán rằng tất cả mảng có chung một loại equality.

## 5. Kiểu nguyên thủy và wrapper tác động thế nào đến stubbing?

Trong Java:

- `int`, `long`, `boolean`, `double`... là **primitive**, không chứa `null`.
- `Integer`, `Long`, `Boolean`, `Double`... là **reference wrapper**, có thể chứa `null`.
- Java tự động *boxing* (`int` → `Integer`) và *unboxing* (`Integer` → `int`), nhưng unboxing một `null` ném `NullPointerException`.

Ví dụ interface:

```java
interface PriceCatalog {
    int unitPrice(int priority);
    Integer optionalPrice(Integer customerLevel);
}
```

Stubbing primitive an toàn:

```java
when(prices.unitPrice(anyInt())).thenReturn(125);
when(prices.unitPrice(eq(2))).thenReturn(200);
```

`anyInt()` dùng với tham số `int`; `eq(2)` đăng ký điều kiện bằng 2. Chúng trả về giá trị giả ở bước dựng biểu thức Mockito theo cách tương thích kiểu primitive, tránh phải unbox một giá trị `null` của matcher generic.

### Bẫy: `argThat` cho primitive `int`

Cách viết dễ nhầm:

```java
// RỦI RO: argThat(...) trả giá trị placeholder dạng reference;
// khi truyền vào unitPrice(int), Java phải unbox nó.
// Nếu placeholder là null, setup có thể ném NullPointerException.
//
// when(prices.unitPrice(argThat(n -> n > 0)))
//         .thenReturn(125);
```

Thay bằng matcher riêng cho primitive:

```java
import static org.mockito.ArgumentMatchers.intThat;

when(prices.unitPrice(intThat(priority -> priority > 0)))
        .thenReturn(125);
```

`intThat` cho phép matcher kiểm tra điều kiện `Integer` nội bộ mà vẫn **trả placeholder kiểu `int`** phù hợp với lời gọi của Java. Các kiểu primitive khác cũng có matcher chuyên biệt như `longThat`, `doubleThat`, `booleanThat` trong `ArgumentMatchers` nếu cần điều kiện tùy biến.

**Đừng sửa bằng cách ép `(int) argThat(...)`:** điều đó vẫn phải unbox reference và có thể ném lỗi lúc khai báo. Dùng matcher primitive phù hợp mới là ý định chính xác.

### Wrapper `Integer` và `null`

Với `optionalPrice(Integer customerLevel)`, `null` có thể là một giá trị có ý nghĩa:

```java
when(prices.optionalPrice(isNull()))
        .thenReturn(null);

when(prices.optionalPrice(eq(3)))
        .thenReturn(125);
```

Trong ví dụ, `optionalPrice` trả `Integer` nên có thể trả `null`. Nếu muốn match **mọi `Integer` không null**, có thể dùng `anyInt()` hoặc `any(Integer.class)` trong ngữ cảnh phù hợp; để match cả `null`, dùng `nullable(Integer.class)`, `isNull()` hoặc một matcher tùy chỉnh có quy tắc rõ ràng.

**Phân biệt:** nếu method trả `int` primitive, việc stub `thenReturn(null)` là không hợp lệ với hợp đồng trả về primitive. Mockito không thể biến `null` thành một kết quả `int` hợp lệ; đừng dựa vào việc autoboxing sẽ tự cứu tình huống này.

### Default values không thay thế assertion

Một mock chưa được stub cho phương thức `int total()` thường trả `0` theo câu trả lời mặc định; `boolean allowed()` thường trả `false`. Việc test nhận `0` **không chứng minh logic tính tổng đã chạy đúng**: có thể chỉ là SUT đã gọi mock mà chưa có stubbing khớp.

Ví dụ:

```java
int result = calculator.totalUnits(1, 2);

// Nếu chưa stub, result mặc định có thể là 0.
// Không suy ra rằng đã tính đúng từ 1 + 2.
```

Hãy stub một phản hồi mong đợi, gọi **SUT thật**, rồi assert kết quả của SUT để tránh test chỉ kiểm tra giá trị mặc định của Mockito.

## 6. Ví dụ hoàn chỉnh JUnit 5 + Mockito: varargs, mảng primitive và captor

Dưới đây là một file test tự chứa, sử dụng JUnit Jupiter, Mockito 5 và Java 17+. SUT `BatchService` thực hiện ba việc:

- Kiểm tra dữ liệu yêu cầu báo giá.
- Tính tiền qua một `PricingPort` và một `QuantityPort` dùng `int...`.
- Phát danh sách địa chỉ qua `NotificationPort` dùng `String...`.

Ta sẽ stub bằng `aryEq`, matcher primitive và `any(int[].class)`; dùng `ArgumentCaptor<String[]>` để kiểm tra toàn bộ danh sách địa chỉ.

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.AdditionalMatchers.aryEq;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.intThat;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Arrays;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BatchServiceTest {

    interface PricingPort {
        int unitPrice(int priority);
    }

    interface QuantityPort {
        int totalUnits(int... quantities);
    }

    interface NotificationPort {
        void send(String batchId, String... emails);
    }

    static final class BatchService {
        private final PricingPort pricing;
        private final QuantityPort quantities;
        private final NotificationPort notifications;

        BatchService(PricingPort pricing, QuantityPort quantities,
                     NotificationPort notifications) {
            this.pricing = pricing;
            this.quantities = quantities;
            this.notifications = notifications;
        }

        int quote(int priority, int... orderedUnits) {
            if (priority <= 0 || orderedUnits == null
                    || orderedUnits.length == 0) {
                throw new IllegalArgumentException("invalid batch");
            }
            for (int units : orderedUnits) {
                if (units <= 0) {
                    throw new IllegalArgumentException("invalid batch");
                }
            }

            int price = pricing.unitPrice(priority);
            int totalUnits = quantities.totalUnits(orderedUnits);
            return Math.multiplyExact(price, totalUnits);
        }

        void announce(String batchId, String... emails) {
            if (batchId == null || batchId.isBlank()
                    || emails == null) {
                throw new IllegalArgumentException("invalid recipients");
            }
            notifications.send(batchId, emails);
        }
    }

    @Mock PricingPort pricing;
    @Mock QuantityPort quantities;
    @Mock NotificationPort notifications;

    private BatchService sut;

    @BeforeEach
    void setUp() {
        sut = new BatchService(pricing, quantities, notifications);
    }

    @Test
    void aryEq_chon_dung_mang_int_trong_stubbing() {
        when(pricing.unitPrice(eq(2))).thenReturn(125);
        when(quantities.totalUnits(aryEq(new int[]{2, 3})))
                .thenReturn(5);

        int totalPrice = sut.quote(2, 2, 3);

        assertEquals(625, totalPrice);
        verify(quantities).totalUnits(aryEq(new int[]{2, 3}));
        verify(pricing).unitPrice(2);
    }

    @Test
    void anyInt_cho_hai_phan_tu_varargs() {
        when(pricing.unitPrice(1)).thenReturn(10);
        when(quantities.totalUnits(anyInt(), anyInt()))
                .thenReturn(7);

        int totalPrice = sut.quote(1, 3, 4);

        assertEquals(70, totalPrice);
        verify(quantities).totalUnits(anyInt(), anyInt());
    }

    @Test
    void intThat_va_Answer_xu_ly_mang_int_bat_ky_do_dai() {
        when(pricing.unitPrice(intThat(n -> n > 0)))
                .thenReturn(40);

        when(quantities.totalUnits(any(int[].class)))
                .thenAnswer(invocation -> {
                    // Raw argument của int... là một int[].
                    int[] values =
                            (int[]) invocation.getRawArguments()[0];
                    return Arrays.stream(values).sum();
                });

        int first = sut.quote(1, 1, 2);
        int second = sut.quote(3, 1, 2, 3);

        assertEquals(120, first);
        assertEquals(240, second);
        verify(quantities, times(2))
                .totalUnits(any(int[].class));
    }

    @Test
    void captor_thu_toan_bo_mang_email() {
        sut.announce("BATCH-17",
                "lan@example.com", "minh@example.com");

        ArgumentCaptor<String[]> emails =
                ArgumentCaptor.forClass(String[].class);

        verify(notifications).send(eq("BATCH-17"),
                emails.capture());

        assertArrayEquals(
                new String[]{"lan@example.com", "minh@example.com"},
                emails.getValue());
    }

    @Test
    void varargs_rong_la_mang_khong_co_phan_tu() {
        sut.announce("BATCH-18");

        verify(notifications)
                .send(eq("BATCH-18"), aryEq(new String[0]));
    }

    @Test
    void mang_null_bi_chan_truoc_khi_goi_phu_thuoc() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.quote(1, (int[]) null)
        );

        assertEquals("invalid batch", error.getMessage());
        verifyNoInteractions(pricing, quantities);
    }
}
```

### Những điều test đang chứng minh

| Test | Kỹ thuật | Hợp đồng được bảo vệ |
| --- | --- | --- |
| `aryEq_chon_dung_mang_int_trong_stubbing` | `aryEq(new int[]{2, 3})` | SUT truyền đúng số lượng; kết quả tính giá là `625`. |
| `anyInt_cho_hai_phan_tu_varargs` | `anyInt(), anyInt()` | Mock nhận lời gọi với đúng hai phần tử nguyên thủy. |
| `intThat_va_Answer_xu_ly_mang_int_bat_ky_do_dai` | `intThat`, `any(int[].class)`, `getRawArguments()` | SUT tính đúng khi số lượng phần tử thay đổi. |
| `captor_thu_toan_bo_mang_email` | `ArgumentCaptor<String[]>` | SUT gửi đúng cả hai địa chỉ theo thứ tự. |
| `varargs_rong_la_mang_khong_co_phan_tu` | `aryEq(new String[0])` | Lời gọi với varargs rỗng được chuyển tiếp. |
| `mang_null_bi_chan_truoc_khi_goi_phu_thuoc` | `assertThrows` + `verifyNoInteractions` | Không truy cập phụ thuộc khi mảng đầu vào không hợp lệ. |

Những test này sử dụng **mock cho ranh giới phụ thuộc**; `BatchService` là SUT thật. Mockito có thể ghi nhận lời gọi `void send(...)` dù không có `doNothing()`. Trước khi verify chi tiết mảng, test kiểm tra **kết quả nghiệp vụ** ở các trường hợp báo giá.

Ví dụ `Math.multiplyExact` sẽ ném `ArithmeticException` nếu phép nhân vượt phạm vi `int`; đây là lựa chọn có chủ đích cho code minh họa. Nếu miền nghiệp vụ cần số tiền lớn hoặc chính xác theo thập phân, sử dụng `long` hoặc `BigDecimal` theo hợp đồng thay vì ép mọi thứ thành primitive `int`.

## 7. `Answer` và `getRawArguments()`: vì sao phải cẩn thận với varargs?

Một lỗi dễ gặp khi đọc đối số của `InvocationOnMock` là nhầm **mảng varargs gốc** với **các phần tử đã được mở rộng**.

Với phương thức:

```java
int totalUnits(int... quantities);
```

Java truyền một đối số raw có kiểu `int[]`. Mockito cung cấp `invocation.getRawArguments()` để lấy danh sách đối số **theo dạng gốc**; đối với varargs, phần tử cuối là mảng.

```java
when(quantities.totalUnits(any(int[].class)))
        .thenAnswer(invocation -> {
            Object[] raw = invocation.getRawArguments();
            int[] values = (int[]) raw[0];
            return Arrays.stream(values).sum();
        });
```

Ngược lại, `invocation.getArguments()` biểu diễn các tham số theo dạng Mockito xử lý; với varargs, các phần tử có thể được **mở rộng** vào danh sách argument. Vì vậy, đừng mù quáng viết:

```java
// Không an toàn khi giả định getArgument(0) luôn là int[]:
//
// int[] values = invocation.getArgument(0, int[].class);
```

Đoạn trên có thể sai khi Mockito đã mở rộng các phần tử varargs và vị trí 0 là giá trị `Integer` đầu tiên, không phải mảng `int[]`. Khi logic thực sự cần thao tác trên **toàn mảng**, `getRawArguments()` là cách diễn đạt rõ ràng hơn.

### Nếu trước varargs còn một đối số thường

Với:

```java
interface AlertPort {
    String join(String topic, String... tags);
}
```

thứ tự raw argument là `String topic` ở chỉ số 0, `String[] tags` ở chỉ số 1:

```java
when(alertPort.join(eq("orders"), any(String[].class)))
        .thenAnswer(invocation -> {
            String topic =
                    (String) invocation.getRawArguments()[0];
            String[] tags =
                    (String[]) invocation.getRawArguments()[1];

            return topic + ":" + String.join(",", tags);
        });
```

Đây là minh họa stubbing động trên mock; trong test nghiệp vụ cần gọi SUT dùng `alertPort` rồi assert kết quả của SUT. Không cần `Answer` nếu chỉ muốn trả một chuỗi cố định. Với một thuật toán xử lý danh sách lớn, một fake nhỏ có dữ liệu rõ ràng có thể bảo trì tốt hơn một callback dài.

## 8. `null`: mảng `null` khác mảng chứa phần tử `null`

Java cho phép hai lời gọi khác nhau:

```java
// Tham chiếu mảng varargs là null.
notifications.send("BATCH-20", (String[]) null);

// Mảng có 1 phần tử và phần tử đó là null.
notifications.send("BATCH-20", (String) null);
```

Bên trong phương thức:

| Cách gọi | Giá trị `recipients` | `recipients.length` |
| --- | --- | --- |
| `send("BATCH-20")` | Mảng rỗng | `0` |
| `send("BATCH-20", (String[]) null)` | `null` | Không đọc được; sẽ NPE. |
| `send("BATCH-20", (String) null)` | Mảng một phần tử `{null}` | `1` |
| `send("BATCH-20", new String[]{null, "a"})` | Mảng hai phần tử | `2` |

Nếu viết `notifications.send("BATCH-20", null)` mà không cast, Java có thể hiểu theo dạng truyền trực tiếp mảng varargs `null` và phát cảnh báo về lời gọi varargs không chính xác. Sử dụng cast `(String[]) null` hoặc `(String) null` để **diễn đạt đúng kịch bản**.

### Matcher và null-array

Trong Mockito 5, `any(String[].class)` kiểm tra kiểu và **không khớp chính mảng `null`**. Nếu muốn mô phỏng hoặc verify một lời gọi có *mảng null*:

```java
verify(notifications).send(
        eq("BATCH-20"), (String[]) isNull());
```

Nếu muốn *một phần tử null*, có thể diễn đạt bằng matcher phần tử với kiểu rõ ràng, ví dụ `(String) isNull()`, hoặc dùng captor để phân biệt hai tình huống:

```java
ArgumentCaptor<String[]> captor =
        ArgumentCaptor.forClass(String[].class);

verify(notifications).send(eq("BATCH-20"), captor.capture());

String[] actual = captor.getValue();
assertEquals(1, actual.length);
assertEquals(null, actual[0]);
```

Đoạn này là minh họa riêng cho trường hợp SUT gửi đúng một phần tử `null`; không áp dụng cho test `BatchService.announce` trong ví dụ chính nếu SUT không tạo tình huống như vậy. Với hợp đồng cấm email `null`, test nên assert **validation từ chối đầu vào** và verify không phát thông báo, thay vì chứng minh Mockito nhận `null`.

### Mảng primitive không chứa phần tử null

`int[] quantities = new int[]{1, 2}` chỉ chứa số nguyên; `quantities[0] = null` không biên dịch. Ngược lại:

```java
Integer[] quantities = {1, null, 3};
```

là hợp lệ. Nếu hệ thống dùng `Integer...`, hãy kiểm tra cả **tham chiếu mảng** và **từng phần tử** khi nghiệp vụ không cho phép null. Matcher `anyInt()` áp dụng cho phần tử `int`/`Integer` không null, không có nghĩa là mảng wrapper có thể chứa `null` đều khớp.

## 9. Overload và boxing: Mockito không chọn method thay compiler

Khi một interface có overload:

```java
interface PriorityGateway {
    String describe(int code);
    String describe(Integer code);
}
```

Java chọn overload tại **thời điểm biên dịch**, trước khi Mockito thực hiện stubbing. Matcher cần có kiểu rõ ràng:

```java
PriorityGateway gateway = mock(PriorityGateway.class);

// Chọn overload describe(int):
when(gateway.describe(anyInt())).thenReturn("primitive");

// Chọn overload describe(Integer):
when(gateway.describe(any(Integer.class))).thenReturn("wrapper");
```

Dòng thứ nhất dùng matcher có kiểu `int`, dòng thứ hai có kiểu `Integer`. Nếu overload phức tạp, sử dụng `any()` hoặc literal `null` không có cast có thể làm Java chọn method khác dự kiến hoặc không thể giải quyết overload.

**Một matcher được khai báo trên overload này không tự áp dụng cho overload khác.** Đọc kỹ chữ ký method và kiểu đối số, không chỉ đọc tên method.

### Đối với tham số wrapper null

`describe(Integer)` có thể được gọi với `null`, còn `describe(int)` không thể. Để stubbing rõ ràng cho overload wrapper:

```java
when(gateway.describe((Integer) isNull()))
        .thenReturn("missing");
```

Cast giúp Java chọn đúng overload `Integer`. Ngược lại, nếu dùng `anyInt()` với tham số wrapper, matcher này không biểu diễn trường hợp `null`. Khi muốn chấp nhận cả null và giá trị `Integer` hợp lệ, dùng `nullable(Integer.class)` ở đúng overload.

### Overload varargs dễ gây mơ hồ

Nếu một API khai báo cả `send(String...)` và `send(int...)`, lời gọi `send()` không có phần tử có thể **mơ hồ** với compiler. Mockito không khắc phục lỗi biên dịch đó; cần gọi với mảng có kiểu cụ thể:

```java
// Phân biệt overload bằng tham số kiểu mảng:
gateway.send(new String[0]);
gateway.send(new int[0]);
```

Đây là minh họa cho một interface giả định có hai overload trên. Nếu có thể thiết kế lại API, dùng tên phương thức hoặc DTO riêng thường rõ ràng hơn việc tạo nhiều overload varargs khó đọc trong unit test.

## 10. Matcher `aryEq`, `eq`, `same` và `argThat` cho mảng

Bốn cách kiểm tra có độ chặt khác nhau:

```java
int[] expected = {2, 3};

// Nội dung mảng đúng, không buộc cùng instance:
verify(calculator).totalUnits(aryEq(expected));

// Buộc phải chính là object expected:
verify(calculator).totalUnits(same(expected));

// Điều kiện tùy chỉnh: tổng phần tử là 5:
verify(calculator).totalUnits(
        argThat((int[] a) ->
                a != null && Arrays.stream(a).sum() == 5)
);
```

Trong ví dụ này, `argThat` nhận **mảng `int[]` như một đối tượng**, không phải primitive `int` đơn lẻ; vì vậy không có vấn đề unboxing của `argThat` trên tham số `int`. Tuy nhiên, predicate tổng bằng 5 cũng chấp nhận `{5}` hoặc `{1,4}`; nó **không** bảo đảm mảng đúng hai phần tử. Khi hợp đồng quan tâm độ dài, thêm điều kiện `a.length == 2` hoặc dùng `aryEq`.

Cần đặt các ví dụ trong test có SUT thực sự đã gọi `calculator`. Không phải mọi matcher được liệt kê đều nên dùng cùng lúc cho một invocation; chúng là những **lựa chọn thay thế**, tùy hợp đồng.

### Trong stubbing varargs, độ dài có thể thay đổi cách khớp

Giả sử:

```java
when(calculator.totalUnits(anyInt(), anyInt()))
        .thenReturn(5);
```

Stub này được thiết kế cho **hai phần tử `int`** trong lời gọi varargs. Nếu SUT chuyển sang gửi ba phần tử, phản hồi đó sẽ không còn khớp. Nếu chỉ cần “một mảng bất kỳ được gửi” mà không giới hạn độ dài, dùng `any(int[].class)` với phản hồi thích hợp.

Ngược lại, `any(int[].class)` có thể quá rộng: test vẫn pass khi SUT vô tình bỏ một quantity. Tránh chọn matcher theo sự tiện lợi; chọn theo **điều kiện nghiệp vụ muốn kiểm tra**.

## 11. Captor cho mảng và chuyện tham chiếu mutable

Nếu muốn xem dữ liệu thực tế mà SUT gửi, dùng captor:

```java
ArgumentCaptor<int[]> quantities =
        ArgumentCaptor.forClass(int[].class);

verify(calculator).totalUnits(quantities.capture());

assertArrayEquals(new int[]{2, 3}, quantities.getValue());
```

Trong Mockito 5, captor có kiểu mảng giúp biểu diễn rõ việc capture **toàn mảng varargs**. Với nhiều lời gọi:

```java
verify(calculator, times(2)).totalUnits(quantities.capture());

List<int[]> calls = quantities.getAllValues();
assertArrayEquals(new int[]{2, 3}, calls.get(0));
assertArrayEquals(new int[]{1, 1, 1}, calls.get(1));
```

Ví dụ cần `java.util.List`; giả định SUT đã gọi hai lần đúng theo dữ liệu nêu ra. `getAllValues()` thu đối số của các lần invocation được verify; đừng nhầm nó với lịch sử tất cả lời gọi Java trong chương trình.

### Captor không tự sao chép mảng

Mảng Java là **mutable**. `ArgumentCaptor<int[]>` giữ tham chiếu mảng; nếu SUT sửa mảng đó **sau khi gọi mock**, `getValue()` có thể thấy dữ liệu sau khi sửa, không phải snapshot tại thời điểm gọi.

```java
int[] values = {2, 3};
calculator.totalUnits(values);
values[0] = 99;

// Captor thu reference values, không tự deep-copy.
// Khi assert sau đó có thể thấy {99, 3}.
```

Nếu cần snapshot lúc invocation, có thể dùng một fake đơn giản hoặc `Answer` sao chép mảng tại thời điểm mock nhận lời gọi:

```java
List<int[]> snapshots = new ArrayList<>();

when(calculator.totalUnits(any(int[].class)))
        .thenAnswer(invocation -> {
            int[] source =
                    (int[]) invocation.getRawArguments()[0];
            snapshots.add(source.clone());
            return Arrays.stream(source).sum();
        });
```

`source.clone()` tạo bản sao độc lập cho **mảng primitive một chiều**; với object array chứa các phần tử mutable, clone chỉ là bản sao **nông** của các tham chiếu. `Answer` phù hợp nếu chỉ cần snapshot nhỏ; khi phải duy trì nhiều state qua các method khác nhau, một fake tường minh dễ bảo trì hơn.

## 12. Một bẫy ít được để ý: record chứa mảng

Java `record` tự tạo `equals` dựa trên thành phần, nhưng nếu một thành phần là **mảng**, phép so sánh mặc định của mảng vẫn chủ yếu theo reference:

```java
record BatchRequest(String id, int[] quantities) { }

BatchRequest a =
        new BatchRequest("BATCH-1", new int[]{2, 3});
BatchRequest b =
        new BatchRequest("BATCH-1", new int[]{2, 3});

assertNotEquals(a, b); // Hai mảng khác tham chiếu.
assertArrayEquals(a.quantities(), b.quantities());
```

Đừng giả định hai record có các mảng chứa phần tử tương đương sẽ tự `equals` bằng nhau. Khi test nhận một record chứa mảng, hãy assert các trường tương ứng bằng `assertArrayEquals` hoặc xây value object có equality đúng hợp đồng.

Ngoài ra, record có field `int[]` **không tự làm mảng bất biến**. Getter `quantities()` trả tham chiếu mảng; caller vẫn có thể sửa phần tử. Nếu API cần bất biến thật, sử dụng defensive copy khi tạo/đọc hoặc cấu trúc dữ liệu bất biến phù hợp.

Trong Mockito, `eq(new BatchRequest(...))` với hai instance chứa mảng mới có thể không khớp chỉ vì field mảng khác reference, dù các giá trị trong mảng trùng nhau. `ArgumentCaptor<BatchRequest>` với `assertArrayEquals` trên component sẽ biểu diễn ý định rõ hơn.

## 13. Primitive arrays, generic types và `null`

### `int[]` và `Integer[]` không thay thế được nhau

```java
int[] primitives = {1, 2, 3};
Integer[] wrappers = {1, 2, 3};
```

Hai kiểu array này khác nhau. Java **không tự boxing cả mảng** từ `int[]` thành `Integer[]`. Vì vậy:

```java
// Nếu method khai báo int...:
// calculator.totalUnits(wrappers); // Không biên dịch.
calculator.totalUnits(primitives);   // Hợp lệ.
```

Nếu muốn chuyển, bạn cần xử lý từng phần tử, ví dụ dùng stream khi thích hợp. Tốt nhất là thống nhất kiểu dữ liệu trong cổng phụ thuộc theo yêu cầu nghiệp vụ.

### Matcher typed arrays

`any(int[].class)` tương ứng với toàn `int[]`; `any(Integer[].class)` tương ứng với `Integer[]`. Chúng không cùng matcher. Với mảng object `String[]`, `any(Object[].class)` có thể rộng hơn mục đích; ưu tiên kiểu cụ thể để test dễ hiểu và tránh che lỗi gọi sai kiểu.

### Generic collection khác array

Nếu phụ thuộc khai báo `List<Integer> quantities`, đừng dùng matcher `aryEq`: `List` không phải array. Có thể dùng `eq(expectedList)` hoặc `argThat(list -> ...)`; khi cần xem dữ liệu tạo ra bởi SUT, dùng captor cho danh sách và assert theo hợp đồng `List.equals`.

Chọn `int[]`, `Integer[]` hay `List<Integer>` là quyết định thiết kế API, không chỉ là một cách viết cú pháp Mockito. Mỗi lựa chọn ảnh hưởng khả năng chứa null, thay đổi độ dài và quy tắc equality.

## 14. Khi nào nên dùng fake thay vì nhiều stubbing cho mảng?

Nếu một mock xử lý hàng loạt phải nhớ nhiều lần thêm/xóa/cập nhật và phản hồi theo state, việc chồng nhiều `thenAnswer` có thể tạo test setup khó đọc. Một fake trong bộ nhớ sẽ phù hợp nếu trách nhiệm của dependency là **lưu dữ liệu đơn giản**.

Ví dụ:

```java
interface BatchStore {
    void save(String batchId, int[] quantities);
    int[] load(String batchId);
}

final class InMemoryBatchStore implements BatchStore {
    private final Map<String, int[]> batches = new HashMap<>();

    @Override
    public void save(String batchId, int[] quantities) {
        batches.put(batchId, quantities.clone());
    }

    @Override
    public int[] load(String batchId) {
        int[] saved = batches.get(batchId);
        return saved == null ? null : saved.clone();
    }
}
```

Trong snippet cần `java.util.Map` và `java.util.HashMap`. Fake chủ động tạo bản sao của mảng ở cả đường **ghi** và **đọc**, tránh test khác thay đổi dữ liệu qua reference. Mỗi test cần tạo fake mới để không rò state.

Fake không tự đảm bảo đồng bộ đa luồng hay transaction như database thật. Khi những đặc tính đó là hợp đồng quan trọng, cần integration/contract test phù hợp. Với phụ thuộc chỉ trả một giá cố định hoặc một lệnh `void` đơn giản, Mockito mock với `thenReturn`/`verify` vẫn ngắn hơn fake.

## 15. Những nhầm lẫn thường khiến test sai

| Nhầm lẫn | Vì sao sai | Cách làm |
| --- | --- | --- |
| “`anyString()` trong varargs khớp mọi số lượng string.” | Mockito 5 phân biệt matcher từng phần tử và toàn mảng. | `any(String[].class)` cho toàn mảng; `anyString()` cho phần tử. |
| “Mảng bằng nội dung nếu gọi `array.equals(other)`.” | Mảng Java kế thừa `Object.equals` theo reference. | `assertArrayEquals`, `Arrays.equals` hoặc `aryEq`. |
| “`same(new int[]{2,3})` tương đương `aryEq(...)`.” | `same` yêu cầu chính cùng array instance. | Dùng `aryEq` nếu hợp đồng là dữ liệu. |
| “`argThat(n -> n > 0)` luôn an toàn với method nhận `int`.” | Placeholder generic có thể bị unbox từ `null`. | Dùng `intThat(n -> n > 0)`. |
| “`anyInt()` khớp cả `null` của `Integer`.” | Primitive matcher không mô tả null. | `isNull`/`nullable(Integer.class)` nếu null được phép. |
| “Có thể dùng `Integer[]` cho method nhận `int...`.” | Không tự boxing toàn array. | Dùng `int[]` hoặc chuyển từng phần tử. |
| “Captor luôn lưu snapshot mảng tại thời điểm gọi.” | Captor giữ reference tới array mutable. | Clone có chủ đích trong fake/Answer hoặc thiết kế DTO bất biến. |
| “`getArgument(0)` luôn là `int[]` cho `int...`.” | Mockito có thể mở rộng varargs khi biểu diễn invocation. | Dùng `getRawArguments()` để truy cập array raw. |
| “`thenReturn(null)` hợp lệ cho method trả `int`.” | `int` không chứa null. | Trả giá trị primitive hợp lệ hoặc stub ném ngoại lệ theo hợp đồng. |
| “Mockito sẽ tự chọn overload theo matcher ở runtime.” | Java chọn overload tại compile time. | Sử dụng matcher có kiểu hoặc cast rõ ràng. |
| “Record có `int[]` tự bằng nhau theo nội dung.” | Array component dùng identity equality. | Assert mảng bằng `assertArrayEquals`. |
| “Cần verify mọi lần tạo array hoặc helper.” | Test bị gắn vào triển khai SUT. | Assert kết quả và verify ranh giới nghiệp vụ quan trọng. |

## 16. Quy trình lựa chọn matcher cho kiểu Java

```mermaid
flowchart TD
    A[Đọc chữ ký method của dependency] --> B{Kiểu đối số?}
    B -->|int, long, boolean...| C[Matcher primitive: anyInt, intThat, eq...]
    B -->|String, Integer...| D[Xem null, boxing, overload]
    B -->|int[], String[]| E{Là varargs?}
    E -->|Có, cần từng phần tử| F[Matcher cho từng phần tử]
    E -->|Có, cần toàn mảng| G[any kiểu mảng / aryEq / captor mảng]
    E -->|Không| G
    C --> H[Stub phụ thuộc, chạy SUT thật]
    D --> H
    F --> H
    G --> H
    H --> I[Assert kết quả và trạng thái]
    I --> J[Verify hiệu ứng theo hợp đồng, tránh tương tác thừa]
```

Checklist áp dụng trong unit test:

1. **Đọc đúng chữ ký** của method, đặc biệt vị trí `...` và các overload.
2. **Xác định hợp đồng về số lượng phần tử**: zero, một, đúng N hay bất kỳ độ dài.
3. **Đặt matcher có kiểu rõ ràng**: `anyInt`/`intThat` cho primitive, `any(int[].class)` cho toàn mảng, `aryEq` cho nội dung.
4. **Đặt quy tắc `null` rõ ràng**: mảng null, phần tử null và wrapper null là ba tình huống khác nhau.
5. **Không trộn literal với matcher** trong cùng một lời gọi Mockito.
6. **Giữ SUT thật** và cô lập phụ thuộc bằng mock/stub/fake theo trách nhiệm.
7. **Ưu tiên assertion trên hành vi nghiệp vụ**: tổng tiền, dữ liệu trả về, trạng thái.
8. **Verify ranh giới có ý nghĩa**: yêu cầu batch gửi đúng mảng, không gửi khi validation sai.
9. **Dùng captor khi cần xem mảng thực tế**, nhưng nhớ mutable reference không phải snapshot.
10. **Không lạm dụng stubbing quá rộng** hoặc `lenient()` để che mismatch giữa số phần tử mà SUT gửi và số phần tử test kỳ vọng.

### Strict stubbing và lỗi chỉ xuất hiện khi chạy

Với `MockitoExtension` trong chế độ strict stubbing, nếu một stub không được gọi do **matcher varargs sai độ dài**, bạn có thể gặp `UnnecessaryStubbingException` hoặc thông báo liên quan mismatch đối số, tùy kịch bản. Đừng tắt strictness để test “xanh”. Kiểm tra lại:

- SUT thực sự gọi đúng mock đã inject chưa?
- Stub có dùng matcher **phần tử** trong khi SUT gửi số lượng khác không?
- Có đang nhầm `int[]` với `Integer[]` hoặc mảng `null` không?
- Có overload nào được Java chọn khác dự kiến?
- Đối số mảng đã bị mutate sau khi gửi khiến verification sai không?

Sửa setup và matcher theo hợp đồng thường tốt hơn dùng `reset` hoặc `lenient()` hàng loạt.

## 17. Câu hỏi tự kiểm tra

**1. Với method `send(String... emails)`, hai lời gọi `send()` và `send("a@example.com")` giống nhau không?**  
Không. Lời gọi đầu truyền mảng rỗng; lời gọi sau truyền mảng có một phần tử. Trong Mockito 5, matcher cho từng phần tử cần phản ánh đúng số phần tử.

**2. Khi muốn stub một method `total(int... values)` cho mọi độ dài mảng, nên chọn `anyInt()` hay `any(int[].class)`?**  
`any(int[].class)` diễn đạt matcher cho **toàn mảng `int[]`**. `anyInt()` là matcher cho một phần tử kiểu `int`.

**3. Vì sao `verify(mock).save(same(new int[]{2,3}))` có thể thất bại dù SUT gửi `{2,3}`?**  
Vì `same` kiểm tra **cùng instance**, không kiểm tra nội dung. Dùng `aryEq(new int[]{2,3})` khi ý định là so sánh phần tử.

**4. Dùng `argThat(n -> n > 0)` cho tham số `int` có rủi ro gì?**  
Matcher generic trả placeholder reference có thể là `null` và bị Java unbox thành `int`, dẫn đến NPE trong lúc setup. Dùng `intThat(n -> n > 0)`.

**5. Nếu method trả `int`, có thể `thenReturn(null)` không?**  
Không theo hợp đồng kiểu trả về. Stub phải trả một giá trị `int` hợp lệ hoặc mô phỏng lỗi phù hợp.

**6. `send((String[]) null)` và `send((String) null)` khác nhau thế nào?**  
Trường hợp đầu truyền **mảng null**, trường hợp sau truyền **mảng một phần tử null**. Cần cast rõ để Java hiểu đúng ý định.

**7. Tại sao `Answer` đọc mảng varargs thường nên dùng `getRawArguments()`?**  
Vì `getArguments()` có thể trình bày varargs theo các phần tử đã được mở rộng; `getRawArguments()` giữ mảng ở vị trí tham số raw cuối.

**8. `ArgumentCaptor<int[]>` có bảo đảm mảng sau khi capture không bị thay đổi không?**  
Không. Nó lưu reference đến array, nên nếu cần snapshot tại thời điểm gọi phải sao chép có chủ đích.

**9. Có thể truyền `Integer[]` vào method `sum(int... xs)` không?**  
Không trực tiếp. Java không tự đổi toàn bộ mảng wrapper thành mảng primitive.

**10. Hai `record Batch(int[] quantities)` khác instance nhưng cùng nội dung mảng có tự `equals` bằng nhau không?**  
Không mặc định; mảng component so sánh theo tham chiếu. Khi cần đối chiếu nội dung, dùng `assertArrayEquals` với component tương ứng.

**11. Nếu test stub `total(anyInt(), anyInt())` nhưng SUT bỗng truyền ba quantity, nên sửa ra sao?**  
Trước hết xác định liệu ba quantity có được phép theo hợp đồng. Nếu cần đúng hai, giữ matcher và để test phát hiện lỗi; nếu hợp đồng cho phép số lượng linh hoạt, cân nhắc matcher toàn mảng hoặc một fake tính tổng đúng dữ liệu.

**12. Vì sao không nên chỉ assert số `0` do mock trả khi chưa stub primitive?**  
Vì đó có thể là giá trị mặc định của Mockito, không chứng minh phép tính thật của SUT đúng. Phải cấu hình phụ thuộc và assert kết quả của code nghiệp vụ được thực thi.

**Kết luận:** Với Mockito, **kiểu Java quyết định nhiều điều trước cả khi matcher chạy**. `String...` và `int...` là mảng ở mức chữ ký; matcher **phần tử** khác matcher **toàn mảng**; mảng Java cần so sánh nội dung đúng cách; primitive và wrapper khác nhau ở `null` và unboxing. Hãy dùng `aryEq`, `any(int[].class)`, `intThat` và captor/Answer với ý định rõ ràng, rồi kiểm tra kết quả của **SUT thật** và chỉ verify tương tác ngoài biên thật sự quan trọng.
