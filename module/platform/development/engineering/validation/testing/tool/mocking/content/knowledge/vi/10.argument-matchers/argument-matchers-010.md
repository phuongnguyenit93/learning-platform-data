# Đối sánh generic, tham số nạp chồng và ép kiểu khi cần

## Mục tiêu học tập

Trong Mockito, **argument matcher** cho phép viết stub và kiểm tra tương tác theo tính chất của đối số thay vì buộc mọi lời gọi khớp một giá trị cố định. Những matcher như `any()`, `eq(...)` và `argThat(...)` có vẻ đơn giản, nhưng khi API Java có **generic**, **phương thức nạp chồng (overload)** hoặc tham số kiểu nguyên thủy, test có thể không biên dịch, khớp nhầm overload hay bỏ sót lỗi nghiệp vụ.

Trong chương **Đối sánh tham số** của module thực hành test double và Mockito, bài này giúp bạn:

- Hiểu Java chọn overload **lúc biên dịch**, trong khi Mockito so khớp giá trị đối số **khi test chạy**.
- Chọn `anyString()`, `anyList()`, `any(Class)`, `eq(...)` và `argThat(...)` theo ý nghĩa của hợp đồng.
- Dùng **generic type witness** hoặc **ép kiểu tường minh** khi `any()` làm lời gọi bị mơ hồ.
- Nhận biết **type erasure**, giới hạn của matcher generic và sự khác nhau giữa `null` với đối tượng không null.
- Tránh lỗi kết hợp matcher với đối số thường, và tránh `NullPointerException` do unboxing.
- Dùng `verify` và `ArgumentCaptor` vừa đủ để test vẫn bền vững khi refactor.

## 1. Vì sao `any()` có thể gây lỗi biên dịch?

Giả sử phụ thuộc của service có hai phương thức cùng tên nhưng nhận kiểu khác nhau:

```java
interface LabelGateway {
    String normalize(String text);
    String normalize(Long numericId);
    void store(String label);
    void store(java.util.List<String> labels);
}
```

Trong Java, trình biên dịch quyết định lời gọi đang hướng tới overload nào dựa vào **kiểu tĩnh của biểu thức đối số**. Mockito chưa có cơ hội can thiệp vào việc chọn phương thức ấy.

```java
LabelGateway gateway = org.mockito.Mockito.mock(LabelGateway.class);

// Sai: String và Long đều phù hợp với biểu thức generic any();
// Java không có căn cứ chọn một overload.
// when(gateway.normalize(any())).thenReturn("OK");
```

`ArgumentMatchers.any()` có chữ ký kiểu generic gần như `<T> T any()`. Trong biểu thức trên, Java có thể suy ra `T` là `String` **hoặc** `Long`. Vì hai overload không có quan hệ ưu tiên rõ ràng nên compiler báo lỗi dạng **“reference to normalize is ambiguous”**.

Đây là **lỗi chọn phương thức của Java lúc biên dịch**, không phải lỗi Mockito matcher không hoạt động ở runtime. Hãy làm rõ kiểu cần gọi:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

when(gateway.normalize(anyString())).thenReturn("TEXT");
```

Lúc này `anyString()` có kiểu trả về `String`, nên Java chọn `normalize(String)`. Nếu cần overload `Long`, có thể dùng `any(Long.class)`:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

when(gateway.normalize(any(Long.class))).thenReturn("ID");
```

**Chọn matcher theo hợp đồng trước:** nếu test chỉ cần đúng ID `42L`, `eq(42L)` rõ hơn `any(Long.class)`. Matcher rộng chỉ phù hợp khi mọi ID hợp lệ đều dẫn đến cùng hành vi đang kiểm thử.

## 2. Hai tầng cần phân biệt: kiểu Java và điều kiện Mockito

Một lời gọi dùng matcher đi qua hai giai đoạn:

```mermaid
flowchart LR
    A["Mã test: gateway.normalize(anyString())"] --> B["Java compiler: chọn normalize(String)"]
    B --> C["Mockito: đăng ký matcher cho đối số"]
    C --> D["SUT chạy và gọi gateway.normalize(value)"]
    D --> E["Mockito: value có khớp matcher không?"]
    E --> F["Trả stub / ghi nhận lời gọi"]
```

`anyString()` vừa giúp compiler **chọn chữ ký `String`**, vừa yêu cầu Mockito ở runtime chỉ khớp **chuỗi không null**. Ngược lại, một **ép kiểu** chủ yếu giải quyết lựa chọn overload của Java; nó không tự tạo thêm điều kiện kiểm tra dữ liệu.

Ví dụ:

```java
when(gateway.normalize((String) any())).thenReturn("TEXT");
```

Cú pháp này chọn `normalize(String)` lúc biên dịch. Nhưng `any()` là matcher rất rộng, **có thể khớp cả `null`**; cast sang `String` không làm thay đổi hành vi đó. Bởi vậy, với `String` được yêu cầu không null, `anyString()` thường diễn đạt ý định tốt hơn.

Mockito ghi nhận các matcher thông qua lời gọi API của nó. Giá trị giả mà matcher trả ra để Java hoàn tất biểu thức **không phải dữ liệu đầu vào thật của test**. Chỉ sử dụng matcher bên trong `when(...)`, `doReturn(...).when(...)`, `verify(...)` và những điểm Mockito cho phép; không dùng `anyString()` để xây dữ liệu nghiệp vụ rồi truyền tới một đối tượng thật.

## 3. Generic type witness: làm rõ kiểu khi có overload

Java cho phép chỉ rõ tham số kiểu generic ngay tại lời gọi phương thức, gọi là **type witness**:

```java
// Chọn overload nhận String, dù matcher cơ bản là any().
when(gateway.normalize(
    org.mockito.ArgumentMatchers.<String>any()
)).thenReturn("TEXT");

// Chọn overload nhận Long.
when(gateway.normalize(
    org.mockito.ArgumentMatchers.<Long>any()
)).thenReturn("ID");
```

Ký hiệu `<String>` hoặc `<Long>` hướng dẫn **compiler** suy luận kiểu trả về của `any()`; nó **không khiến Mockito kiểm tra chặt kiểu generic ở runtime**. Với những trường hợp đơn giản, `anyString()` và `any(Long.class)` dễ đọc hơn. Type witness đặc biệt hữu ích khi đối số là một kiểu generic phức tạp không có matcher chuyên biệt phù hợp.

Ví dụ overload nhận một `String` hoặc một danh sách:

```java
interface BatchGateway {
    String accept(String label);
    String accept(java.util.List<String> labels);
}

BatchGateway batch = org.mockito.Mockito.mock(BatchGateway.class);

// Java chọn overload accept(List<String>).
when(batch.accept(
    org.mockito.ArgumentMatchers.<java.util.List<String>>any()
)).thenReturn("BATCH-OK");
```

Khi muốn đối số nhất định là một danh sách không null, cách đơn giản hơn là:

```java
import static org.mockito.ArgumentMatchers.anyList;

when(batch.accept(anyList())).thenReturn("BATCH-OK");
```

`anyList()` trả kiểu `List<T>` ở compile time và kiểm tra đối số là `List` **không null** ở runtime. Trong khi đó, `ArgumentMatchers.<List<String>>any()` có thể khớp `null`. Hãy chọn dựa vào chính sách null của API, không chỉ dựa vào chuyện dòng code có biên dịch được hay không.

### Type erasure: matcher `List<String>` không xác minh từng phần tử

Generic trong Java phần lớn chịu **type erasure** ở runtime. Matcher `anyList()` kiểm tra đối tượng là một `List`, chứ không kiểm tra mỗi phần tử có phải `String` hay không. Type witness `<List<String>>any()` cũng không bổ sung kiểm tra phần tử.

Khi nội dung danh sách là một phần hợp đồng, dùng `eq(List.of(...))`, `argThat(...)` hoặc `ArgumentCaptor`:

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;
import java.util.List;

batch.accept(List.of("A", "B")); // Ghi nhận một lời gọi trên mock.
verify(batch).accept(
    argThat((List<String> labels) ->
        labels != null && labels.equals(List.of("A", "B")))
);
```

Ở đây, biểu thức lambda có kiểu tham số `List<String>`, nên Java chọn `accept(List<String>)`. Mockito dùng **nội dung danh sách** để quyết định khớp, thay vì chỉ kiểm tra một `List` bất kỳ.

Java cũng **không cho phép** một class overload `save(List<String>)` và `save(List<Integer>)` nếu các tham số còn lại giống nhau: sau erasure cả hai đều thành `save(List)`, gây lỗi *name clash*. Matcher không thể sửa một cặp chữ ký vốn không hợp lệ ở Java; hãy dùng tên khác hoặc kiểu bao có ý nghĩa nghiệp vụ.

## 4. Khi nào cần ép kiểu tường minh?

Nếu không có matcher phù hợp, ép kiểu là công cụ để chỉ rõ overload mà compiler phải gọi:

```java
// Chọn normalize(String).
when(gateway.normalize((String) any())).thenReturn("TEXT");

// Chọn normalize(Long).
when(gateway.normalize((Long) any())).thenReturn("ID");
```

Các cast này hợp lệ vì `any()` chỉ trả một giá trị placeholder trong quá trình thiết lập matcher. Tuy nhiên, nó có hai nhược điểm: người đọc phải hiểu kiểu được ép chỉ phục vụ **overload resolution**, và `any()` có thể chấp nhận cả `null`. Do đó, thứ tự lựa chọn thường hợp lý là:

1. **Giá trị cụ thể:** `eq("SKU-7")` nếu đúng đối số ấy là yêu cầu.
2. **Matcher có kiểu rõ:** `anyString()`, `anyLong()`, `anyList()`, `any(MyType.class)`.
3. **Predicate có kiểu:** `argThat((List<String> values) -> ...)` khi cần kiểm tra thuộc tính.
4. **Type witness hoặc cast:** `ArgumentMatchers.<List<String>>any()` hay `(List<String>) any()` khi các cách trên không đủ để chọn overload.

Đừng thêm cast bừa bãi chỉ để compiler im lặng. Cast phải trỏ đến **đúng overload mà mã production dự định gọi**. Nếu stub nhầm overload, lời gọi thật có thể nhận giá trị mặc định của mock khiến test PASS sai mục tiêu hoặc thất bại khó hiểu.

## 5. `null` ảnh hưởng đến overload và matcher thế nào?

Với một API overload `normalize(String)` và `normalize(Long)`, ngay cả literal `null` cũng **mơ hồ**:

```java
// Không biên dịch: Java không biết chọn String hay Long.
// gateway.normalize(null);

// Chọn normalize(String) rõ ràng.
gateway.normalize((String) null);
```

Trong stubbing/verification, cần phân biệt các matcher sau:

| Matcher | Khớp `null`? | Ý nghĩa điển hình |
|---|---|---|
| `any()` | **Có** | Khớp bất kỳ đối số nào, kể cả `null` |
| `anyString()` | **Không** | Bất kỳ `String` không null |
| `any(Long.class)` | **Không** | Bất kỳ `Long` không null |
| `anyList()` | **Không** | Bất kỳ `List` không null |
| `nullable(String.class)` | **Có** | `String` hoặc `null` |
| `isNull()` | **Chỉ `null`** | Tình huống đối số không có giá trị |
| `eq("SKU-7")` | **Không** | Đúng chuỗi `SKU-7` |

Ví dụ muốn stub riêng tình huống truyền `null` vào overload `String`:

```java
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.when;

when(gateway.normalize((String) isNull())).thenReturn("MISSING");
```

Cast `(String)` chỉ để Java chọn đúng overload; `isNull()` mới là matcher yêu cầu `null`. Nếu API cần chấp nhận cả chuỗi và `null`, có thể dùng `nullable(String.class)` thay cho `anyString()`. Trong hệ thống thực, thường tốt hơn nếu service **kiểm tra input null ở ranh giới** và test xác nhận lỗi nghiệp vụ tại đó.

## 6. Tham số nguyên thủy, kiểu bao và lỗi unboxing

Matcher generic `any()` là một phương thức trả về kiểu tham chiếu generic; khi Java cần `int`, giá trị placeholder `null` có thể bị **unbox** và gây `NullPointerException` ngay trong lúc sắp đặt test.

```java
interface RatingGateway {
    String describe(int rating);
    String describe(Integer rating);
}

RatingGateway ratings = org.mockito.Mockito.mock(RatingGateway.class);

// Không nên dùng: any() có thể tạo null rồi bị unbox sang int.
// when(ratings.describe((int) any())).thenReturn("OK");

// Đúng: anyInt() trả placeholder int và chọn overload primitive int.
when(ratings.describe(org.mockito.ArgumentMatchers.anyInt()))
    .thenReturn("NUMBER");
```

Để chọn overload kiểu bao `Integer`, có thể dùng matcher mang kiểu tham chiếu:

```java
when(ratings.describe(
    org.mockito.ArgumentMatchers.any(Integer.class)
)).thenReturn("BOXED");
```

`anyInt()` không phải matcher cho `null`. Muốn kiểm tra overload `Integer` nhận null:

```java
when(ratings.describe(
    (Integer) org.mockito.ArgumentMatchers.isNull()
)).thenReturn("NO-RATING");
```

**Điểm tinh tế:** `int` và `Integer` có thể là hai overload khác nhau. `anyInt()` chọn phương thức nhận `int` trong ví dụ này; `any(Integer.class)` chọn phương thức nhận `Integer`. Mockito không “tự chuyển” một stub từ overload này sang overload kia. Nếu mã production gọi overload khác với stub, kết quả có thể vẫn là giá trị mặc định.

## 7. Nguyên tắc “đã dùng matcher thì mọi đối số cũng phải là matcher”

Mockito không cho kết hợp matcher với đối số thường **trong cùng một lời gọi stubbing/verification**, trừ khi các giá trị thường được bọc bằng `eq(...)` hoặc matcher thích hợp.

```java
interface DispatchClient {
    void dispatch(String topic, java.util.List<String> labels);
}

DispatchClient dispatcher = org.mockito.Mockito.mock(DispatchClient.class);
dispatcher.dispatch("labels", java.util.List.of("A", "B"));

// Sai: kết hợp literal "labels" với matcher anyList().
// verify(dispatcher).dispatch("labels", anyList());

// Đúng: cả hai đối số đều được biểu diễn bằng matcher.
verify(dispatcher).dispatch(
    org.mockito.ArgumentMatchers.eq("labels"),
    org.mockito.ArgumentMatchers.anyList()
);
```

Lỗi thường có tên `InvalidUseOfMatchersException` hoặc thông báo “n matchers expected, m recorded”. `eq("labels")` vẫn so sánh **bằng giá trị**; việc bọc nó chỉ giúp Mockito ghi nhận matcher thống nhất cho lời gọi. Không cần matcher nếu tất cả đối số đều là giá trị xác định:

```java
verify(dispatcher).dispatch("labels", java.util.List.of("A", "B"));
```

Một lỗi khác là gọi `anyString()` bên ngoài `when` hoặc `verify`, gán giá trị nó trả về rồi đưa vào hàm thật. Mockito matcher là **cấu hình đối sánh**, không phải hàm sinh dữ liệu; cách dùng sai có thể làm rò matcher đang đăng ký và gây lỗi ở stubbing tiếp theo.

## 8. Ví dụ đầy đủ: SUT thật, mock gateway overload

Ta có một service chuẩn hóa tên và lưu nhiều nhãn. SUT dùng logic thật; gateway là mock để cô lập tác dụng phụ:

```java
import java.util.List;

final class LabelService {
    private final LabelGateway gateway;

    LabelService(LabelGateway gateway) {
        this.gateway = gateway;
    }

    String normalizeSingle(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }
        return gateway.normalize(raw.trim());
    }

    void publishAll(List<String> rawLabels) {
        if (rawLabels == null || rawLabels.isEmpty()) {
            throw new IllegalArgumentException("labels required");
        }
        List<String> cleaned = rawLabels.stream()
            .map(String::trim)
            .toList();
        gateway.store(cleaned);
    }
}
```

**JUnit 5 + Mockito** (Java 17+):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LabelServiceTest {
    @Mock LabelGateway gateway;
    @Captor ArgumentCaptor<List<String>> labelsCaptor;

    @Test
    void normalizesTextUsingStringOverload() {
        when(gateway.normalize(eq("coffee"))).thenReturn("COFFEE");
        LabelService service = new LabelService(gateway);

        assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
        verify(gateway).normalize("coffee");
    }

    @Test
    void storesExactlyTheCleanedLabels() {
        LabelService service = new LabelService(gateway);

        service.publishAll(List.of(" A ", " B "));

        verify(gateway).store(labelsCaptor.capture());
        assertEquals(List.of("A", "B"), labelsCaptor.getValue());
    }

    @Test
    void rejectsBlankInputBeforeCallingGateway() {
        LabelService service = new LabelService(gateway);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.normalizeSingle("   ")
        );
        verifyNoInteractions(gateway);
    }
}
```

Trong test `storesExactlyTheCleanedLabels`, `@Captor ArgumentCaptor<List<String>>` được Mockito khởi tạo qua `MockitoExtension`. Phương thức `capture()` trả về kiểu `List<String>` theo **khai báo của captor**, vì thế Java chọn `store(List<String>)` thay vì `store(String)`. Giá trị thu được kiểm tra rằng service đã trim và giữ đúng thứ tự danh sách. Ta không cần `verifyNoMoreInteractions(gateway)` nếu hợp đồng không cấm các tương tác bổ sung.

**Khi nào dùng `argThat` thay vì `ArgumentCaptor`?** `argThat` phù hợp để diễn đạt một điều kiện ngắn ngay tại `verify`; captor tốt hơn khi phải kiểm tra nhiều thuộc tính hoặc nhiều lần gọi. Nếu chỉ cần so sánh một danh sách bất biến, `verify(gateway).store(List.of("A", "B"))` còn ngắn hơn. Lựa chọn tùy mức độ phức tạp của hợp đồng.

## 9. Matcher quá rộng có thể làm test xanh sai mục tiêu

Giả sử hợp đồng yêu cầu gọi `normalize(String)` với chuỗi đã trim. Test sau không đủ chặt:

```java
when(gateway.normalize(
    org.mockito.ArgumentMatchers.anyString()
)).thenReturn("COFFEE");

assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
```

Nếu implementation bị sửa thành `gateway.normalize(raw)` mà **không trim**, matcher `anyString()` vẫn khớp và trả `COFFEE`; assertion vẫn PASS. Test bỏ sót lỗi truyền sai đối số. Một stub chính xác cộng với `verify` hoặc `ArgumentCaptor` sẽ làm rõ hợp đồng:

```java
when(gateway.normalize(eq("coffee"))).thenReturn("COFFEE");
assertEquals("COFFEE", service.normalizeSingle("  coffee  "));
verify(gateway).normalize("coffee");
```

Đừng mặc định matcher càng rộng thì test càng linh hoạt và tốt hơn. **Khả năng refactor** đến từ việc test chỉ kiểm tra yêu cầu có thể quan sát; **khả năng phát hiện lỗi** đến từ việc những yêu cầu đó được kiểm tra đủ chặt. Chọn `any...` cho dữ liệu không quan trọng, `eq(...)` hoặc `argThat(...)` khi giá trị là một phần hợp đồng.

### Một thử nghiệm mutation thủ công

Trong `LabelService.normalizeSingle`, tạm đổi:

```diff
- return gateway.normalize(raw.trim());
+ return gateway.normalize(raw);
```

Test có `verify(gateway).normalize("coffee")` phải **FAIL** vì lời gọi thật nhận `"  coffee  "`. Nếu test dùng `anyString()` ở cả stubbing lẫn verification, mutant đó có thể không bị phát hiện. Sau khi quan sát, **khôi phục mã đúng** rồi chạy lại test PASS.

## 10. Bảng tra lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `reference to method is ambiguous` | `any()` không xác định overload cần gọi | Dùng matcher có kiểu, type witness hoặc cast |
| Stub không khớp mặc dù “giống tên phương thức” | Java đã chọn overload khác khi stub hoặc khi SUT gọi | Kiểm tra chữ ký thực tế và kiểu tĩnh của đối số |
| `NullPointerException` ngay khi stubbing phương thức nhận `int` | Matcher `any()` trả placeholder `null` bị unbox | Dùng `anyInt()` hoặc `eq(giá_trị_int)` |
| `anyString()` không khớp lời gọi với `null` | Typed matcher loại trừ `null` | Dùng `isNull()` hoặc `nullable(String.class)` nếu hợp đồng cho phép |
| `InvalidUseOfMatchersException` | Dùng matcher trộn literal trong cùng lời gọi hoặc dùng matcher sai ngữ cảnh | Bọc giá trị còn lại bằng `eq(...)`; dùng matcher chỉ trong Mockito API |
| `anyList()` cho qua danh sách sai nội dung | Matcher chỉ kiểm tra có `List` không null | Dùng `eq(List.of(...))`, `argThat` hoặc captor |
| Test FAIL khi refactor helper, dù kết quả không đổi | `verify` quá nhiều chi tiết nội bộ | Giữ assertion về kết quả, verify ranh giới nghiệp vụ |

Với **varargs** và mảng, việc Mockito đối sánh toàn bộ mảng hay từng phần tử có khác biệt theo dạng matcher và phiên bản Mockito. Nếu API overload có varargs, hãy làm rõ chữ ký qua mảng cụ thể (ví dụ `any(String[].class)`) và thử đúng trường hợp không/ít/nhiều đối số; tránh giả định `any()` luôn mang cùng ý nghĩa cho mọi chữ ký.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Với `normalize(String)` và `normalize(Long)`, tại sao `normalize(any())` có thể không biên dịch?

**Trả lời:** Vì `any()` có kiểu generic và Java không xác định được overload nào cần gọi. Dùng `anyString()`, `any(Long.class)` hoặc type witness/cast phù hợp.

**Câu 2.** `ArgumentMatchers.<List<String>>any()` có kiểm tra các phần tử thật của danh sách là `String` không?

**Trả lời:** Không. Type witness phục vụ suy luận kiểu ở compile time; runtime generic chịu type erasure. Dùng `argThat`, `eq` hoặc captor nếu cần kiểm tra nội dung.

**Câu 3.** Có thể dùng `verify(client).dispatch("labels", anyList())` không?

**Trả lời:** Không. Một lời gọi đã dùng matcher thì các đối số còn lại cũng phải là matcher; dùng `eq("labels")` với `anyList()`.

**Câu 4.** `anyString()` có khớp `null` không? Nếu cần riêng `null`, phải làm gì?

**Trả lời:** Không. Dùng `isNull()`; nếu overload mơ hồ, thêm cast như `(String) isNull()`.

**Câu 5.** Trong một test, việc ép `(String) any()` có làm matcher trở thành “chỉ chuỗi không null” không?

**Trả lời:** Không. Cast chỉ giúp compiler chọn overload; `any()` vẫn rộng, có thể khớp `null`. Hãy chọn matcher có ngữ nghĩa rõ ràng.

**Câu 6.** Khi nào nên dùng `ArgumentCaptor<List<String>>` thay cho `anyList()`?

**Trả lời:** Khi cần kiểm tra **danh sách cụ thể mà SUT tạo ra**, ví dụ từng nhãn đã được trim và thứ tự không thay đổi, chứ không chỉ kiểm tra rằng một `List` đã được truyền vào.

### Ghi nhớ

- **Java chọn overload trước khi Mockito đối sánh giá trị**. Matcher cần có kiểu tĩnh phù hợp để test biên dịch đúng chữ ký.
- `anyString()`, `anyList()`, `any(Class)` giúp làm rõ kiểu và thường **không khớp null**; `any()` có thể khớp null.
- **Generic type witness** và **cast** giúp chọn overload; chúng không tự xác minh phần tử generic khi chạy.
- Với tham số nguyên thủy, dùng `anyInt()`, `anyLong()`… để tránh null-unboxing và chọn đúng overload.
- Không trộn matcher với literal trong cùng lời gọi; dùng `eq(...)` nếu cần đối sánh giá trị cụ thể.
- Stub và verify đúng những đối số là **hợp đồng nghiệp vụ**; dùng `ArgumentCaptor` hoặc `argThat` khi cần xem nội dung sâu, và tránh kiểm tra quá nhiều chi tiết triển khai.
