# Kiểm tra quy luật đồng nhất, hợp thành và tính kết hợp

Một hàm có thể **vượt qua tất cả ví dụ thử thủ công** mà vẫn không đáp ứng hợp đồng đại số. Chẳng hạn, một phép gộp ba giá trị có thể cho kết quả đúng khi tính từ trái sang phải nhưng sai khi hệ thống chia dữ liệu để chạy song song. Hoặc một phương thức `map` trông hoạt động ổn với một số callback đơn giản nhưng lại thay đổi thứ tự phần tử hoặc bỏ dữ liệu khi áp dụng hai callback liên tiếp.

Vì vậy, khi lập trình theo phong cách hàm, ta không chỉ thử “đầu vào A phải cho đầu ra B”; ta còn thử **các quan hệ đúng cho một lớp lớn đầu vào**. Những quan hệ như **đồng nhất** (*identity*), **hợp thành** (*composition*) và **kết hợp** (*associativity*) giúp kiểm chứng hợp đồng của một phép biến đổi hoặc phép tổng hợp.

Bài này thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**. Nội dung gắn với mục tiêu hiểu hàm thuần, bất biến, hàm bậc cao, hợp thành, đệ quy/lazy evaluation, suy luận về side effect và các khái niệm Functor/Monad. Ta sẽ triển khai kiểm thử luật bằng Java và JUnit 5, giới thiệu **property-based testing**, phân biệt những luật trùng tên nhưng khác nghĩa và phân tích các trường hợp mà luật **không được phép áp dụng vô điều kiện**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu luật **đồng nhất** và **hợp thành** của một phép `map` được thiết kế theo Functor.
2. Phát biểu tính **kết hợp** của một phép gộp nhị phân và phân biệt nó với tính **giao hoán**.
3. Giải thích phần tử đơn vị trái/phải của một **Monoid**, khác với hàm đồng nhất trong luật Functor.
4. Phát biểu và thử ba luật Monad: **đơn vị trái, đơn vị phải và kết hợp** của `flatMap`.
5. Viết unit test và property-based test kiểm tra **quan hệ giữa các phép tính**, không chỉ một ví dụ cụ thể.
6. Chọn miền sinh dữ liệu, generator, trường hợp biên và cơ chế thu nhỏ phản ví dụ (*shrinking*).
7. Chọn cách đánh giá tương đương bằng `equals` hoặc một quan hệ ngữ nghĩa phù hợp.
8. Tìm phản ví dụ cho toán tử không kết hợp, mapper có tác dụng phụ và callback xử lý `null` sai hợp đồng.
9. Áp dụng các luật vào `List`, `Optional`, `Function`, `Stream`, `reduce` và các collector.
10. Hiểu ranh giới: luật đại số không tự chứng minh tính đúng nghiệp vụ, hiệu năng hay tính an toàn của I/O.

## 2. Từ kiểm thử ví dụ sang kiểm thử quy luật

Một ví dụ thường kiểm tra một cặp đầu vào/đầu ra:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ExampleTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(7, 3 + 4);
    }
}
```

Kiểm thử này hữu ích, nhưng không nói điều gì về **những đầu vào khác** và đặc biệt không kiểm tra phép cộng có tính chất nào.

Thay vào đó, một **thuộc tính** có thể nói:

\[
\forall a,b,c \in D:\ (a \oplus b)\oplus c = a\oplus(b\oplus c)
\]

nếu toán tử \(\oplus\) có tính kết hợp trên miền \(D\).

Ta có thể thử nhiều bộ `a, b, c` được tạo có kiểm soát và yêu cầu hai cách nhóm cho ra kết quả **tương đương**.

Điều này không phải bằng chứng toán học đầy đủ: chương trình chỉ kiểm tra số trường hợp hữu hạn. Nhưng nó có thể phát hiện những phản ví dụ mà người viết test bình thường không nghĩ tới.

### Hai kiểu kiểm thử bổ sung nhau

| Phương pháp | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| Ví dụ cụ thể (*example-based test*) | Dễ hiểu, gắn yêu cầu nghiệp vụ | Dễ bỏ sót miền đầu vào |
| Kiểm thử luật (*law-based test*) | Kiểm tra hợp đồng tổng quát | Phải phát biểu luật đúng và chọn quan hệ tương đương |
| Kiểm thử sinh dữ liệu (*property-based*) | Thử nhiều dữ liệu và tìm phản ví dụ | Phụ thuộc chất lượng generator, oracle và shrink |
| Kiểm thử tích hợp | Thử tác dụng phụ, DB, SDK, concurrency | Khó thay thế bằng luật thuần |
| Chứng minh hình thức | Có thể chứng minh trên mô hình đã định nghĩa | Tốn công và cần mô hình khớp triển khai |

Một dự án tốt thường phối hợp các phương pháp này thay vì coi một phương pháp thay được toàn bộ.

## 3. Bản đồ các luật cần phân biệt

Các tên “đồng nhất”, “hợp thành” và “kết hợp” xuất hiện ở **nhiều cấu trúc khác nhau**.

| Đối tượng đang kiểm tra | Quy luật | Dạng phát biểu |
| --- | --- | --- |
| Phép `map` của Functor | Đồng nhất | `map(id, fa) ≡ fa` |
| Phép `map` của Functor | Hợp thành | `map(g, map(f, fa)) ≡ map(g ∘ f, fa)` |
| Hợp thành hàm | Đồng nhất | `id ∘ f ≡ f ≡ f ∘ id` |
| Hợp thành hàm | Kết hợp | `(h ∘ g) ∘ f ≡ h ∘ (g ∘ f)` |
| Phép toán nhị phân của Semigroup | Kết hợp | `(a ⊕ b) ⊕ c ≡ a ⊕ (b ⊕ c)` |
| Monoid | Đơn vị | `e ⊕ a ≡ a ≡ a ⊕ e` |
| Monad `flatMap` | Đơn vị trái | `pure(a).flatMap(f) ≡ f(a)` |
| Monad `flatMap` | Đơn vị phải | `ma.flatMap(pure) ≡ ma` |
| Monad `flatMap` | Kết hợp | `ma.flatMap(f).flatMap(g) ≡ ma.flatMap(x -> f(x).flatMap(g))` |

Dấu \(\equiv\) nghĩa là **tương đương theo hợp đồng được kiểm tra**. Đôi khi có thể dùng `equals`; đôi khi chỉ được so sánh kết quả quan sát được trong một môi trường được kiểm soát.

**Không trộn lẫn:** “Luật đồng nhất của Functor” không phải “phần tử đơn vị của phép cộng”, dù cả hai đều dùng từ identity. “Luật hợp thành của Functor” không giống “tính kết hợp của phép cộng”, dù đều liên quan đến tổ hợp.

## 4. Quy luật đồng nhất của Functor

Một kiểu dữ liệu có thao tác `map` phù hợp luật Functor phải giữ nguyên cấu trúc/ý nghĩa khi ánh xạ **hàm đồng nhất**:

\[
map(id, F(a)) \equiv F(a)
\]

Hàm đồng nhất:

\[
id(x)=x.
\]

Trong Java:

```java
import java.util.function.Function;

Function<String, String> identity = Function.identity();
System.out.println(identity.apply("FP")); // FP
```

### Ví dụ với List

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

List<Integer> mapped = source.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

System.out.println(mapped.equals(source)); // true
```

Phép `map` ở đây giữ đủ giá trị và thứ tự theo nguồn `List` có encounter order.

**Điều cần kiểm tra** thường là *bằng nhau về giá trị*, không phải *cùng một tham chiếu*:

```java
// Không phải điều kiện của luật Functor:
// assertSame(source, mapped);
```

Một triển khai có thể tạo collection mới nhưng vẫn giữ đúng luật. Ngược lại, trả đúng tham chiếu không đủ nếu object mutable và bị chỉnh sửa ngoài ý muốn.

### Ví dụ với Optional

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();

System.out.println(
    present.map(Function.identity()).equals(present)
); // true

System.out.println(
    absent.map(Function.identity()).equals(absent)
); // true
```

Cần thử **cả nhánh có giá trị và nhánh rỗng**. Chỉ thử Optional có giá trị có thể bỏ sót một implementation lỗi ở nhánh rỗng.

## 5. Kiểm thử luật đồng nhất bằng JUnit 5

Một bài test có thể duyệt tập dữ liệu bao gồm rỗng, một phần tử, nhiều phần tử và số âm:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class FunctorIdentityTest {
    @Test
    void listMappingIdentityKeepsValuesAndOrder() {
        List<List<Integer>> cases = List.of(
            List.of(),
            List.of(0),
            List.of(-1, 1, 2),
            List.of(3, 3, 3)
        );

        for (List<Integer> values : cases) {
            List<Integer> result = values.stream()
                .map(Function.identity())
                .collect(Collectors.toList());

            assertEquals(values, result);
        }
    }
}
```

Với Optional:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class OptionalIdentityTest {
    @Test
    void identityHoldsForEmptyAndPresent() {
        List<Optional<Integer>> cases = List.of(
            Optional.empty(),
            Optional.of(0),
            Optional.of(-10),
            Optional.of(99)
        );

        for (Optional<Integer> value : cases) {
            assertEquals(
                value,
                value.map(Function.identity())
            );
        }
    }
}
```

Đây là **kiểm thử các ví dụ đại diện cho một luật**, chưa phải property-based testing có sinh đầu vào tự động. Tuy vậy, việc phát biểu **quan hệ** khiến test dễ mở rộng hơn.

## 6. Quy luật hợp thành của Functor

Cho hai hàm thuần, đúng kiểu:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

Luật hợp thành nói rằng:

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

Nghĩa là ánh xạ tuần tự hai hàm phải tương đương với ánh xạ **một hàm hợp thành**.

Trong Java, `f.andThen(g)` có nghĩa **chạy f rồi g**:

```java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n * 2;
Function<Integer, String> g = n -> "Mã-" + n;

Function<Integer, String> combined = f.andThen(g);

System.out.println(combined.apply(3)); // Mã-6
```

### Ví dụ List

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

Function<Integer, Integer> f = n -> n * 2;
Function<Integer, String> g = n -> "n=" + n;

List<String> left = source.stream()
    .map(f)
    .map(g)
    .collect(Collectors.toList());

List<String> right = source.stream()
    .map(f.andThen(g))
    .collect(Collectors.toList());

System.out.println(left.equals(right)); // true
```

Tập `source` là một collection có thể tạo **hai Stream độc lập**. Không được chạy hai terminal operations trên **cùng một đối tượng Stream** đã bị tiêu thụ.

### Ví dụ Optional

```java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> source = Optional.of(5);

Function<Integer, Integer> plusOne = n -> n + 1;
Function<Integer, String> label = n -> "value=" + n;

Optional<String> left = source.map(plusOne).map(label);
Optional<String> right = source.map(plusOne.andThen(label));

System.out.println(left.equals(right)); // true
```

Với Optional rỗng, cả hai đường đều trả empty nếu các hàm map được định nghĩa phù hợp.

## 7. Điều kiện để thử luật hợp thành đúng

Luật Functor được phát biểu cho **các hàm hợp lệ trong cấu trúc đang xét**. Trong Java, không phải mọi callback nhận `T` và trả `U` đều thỏa các giả định mong muốn.

Các tình huống cần xác định:

- Hàm có **side effect** hay không?
- Hàm có trả `null` không?
- Hàm có ném exception ở một số đầu vào không?
- Có đọc đồng hồ, ngẫu nhiên, cache mutable hoặc biến toàn cục không?
- Có phụ thuộc thứ tự gọi không?
- Tương đương là so sánh **giá trị cuối**, **thứ tự**, hay cả dấu vết hiệu ứng?

### Phản ví dụ rất quan trọng: `Optional.map` với kết quả null

Java `Optional.map` biến kết quả mapper bằng `null` thành `Optional.empty()`. Vì vậy, nếu cho phép hàm trung gian trả null nhưng hàm sau **có thể xử lý null thành giá trị**, hai cách hợp thành không nhất thiết bằng nhau.

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, String> f = text -> null;
Function<String, String> g = text ->
    text == null ? "fallback" : text.toUpperCase();

Optional<String> source = Optional.of("A");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[fallback]
```

Điều này không có nghĩa nên “bỏ qua luật” tùy tiện; nó chứng minh **phải nêu rõ miền các hàm được phép**. Khi kiểm thử API `Optional` theo cách dùng functional thông thường, các callback biến đổi **không nên trả null**; thiếu dữ liệu nên được biểu diễn qua Optional theo hợp đồng.

Nếu ứng dụng cần xử lý null như một giá trị có nghĩa, `Optional` không phải container chứa null và cần mô hình khác.

### Tác dụng phụ cũng làm khó quan hệ tương đương

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = n -> {
    calls.incrementAndGet();
    return n + 1;
};
```

Nếu chỉ so sánh `List` đầu ra, một callback có hiệu ứng có thể khiến test **bỏ sót sự khác biệt hành vi quan sát được**. Luật đại số cho hàm thuần không tự bảo đảm những trace I/O, thời gian hoặc tương tác đa luồng tương đương.

## 8. Kiểm thử luật hợp thành theo các nhóm hàm

Chỉ thử `n -> n+1` và `n -> n*2` có thể chưa đủ. Hãy chọn các dạng có kiểu khác nhau:

| Dạng | Ví dụ | Điều cần chú ý |
| --- | --- | --- |
| `int → int` | `n -> n + 1` | Tràn số nếu miền không giới hạn |
| `int → boolean` | `n -> n % 2 == 0` | Không bỏ dữ liệu ngoài ý muốn |
| `int → String` | `n -> "x=" + n` | Kiểu kết quả thay đổi |
| `String → String` | `String::trim` | Khoảng trắng và chuỗi rỗng |
| `String → int` | `String::length` | Unicode/code unit vs ký tự hiển thị |
| `T → Record` | Constructor value | Kiểm tra bất biến của record |
| `T → Optional<U>` | Tra cứu có thể thiếu | Với `map` tạo nested; có thể cần `flatMap` |

Ví dụ JUnit kiểm tra nhiều danh sách và hai hàm có kiểu kết quả khác:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class FunctorCompositionTest {
    @Test
    void mappingInTwoStepsEqualsComposedMapping() {
        Function<Integer, Integer> f = n -> n * 2;
        Function<Integer, String> g = n -> "v=" + n;

        List<List<Integer>> cases = List.of(
            List.of(),
            List.of(-3),
            List.of(0, 1, 2),
            List.of(5, 5, 6)
        );

        for (List<Integer> values : cases) {
            List<String> sequential = values.stream()
                .map(f)
                .map(g)
                .collect(Collectors.toList());

            List<String> composed = values.stream()
                .map(f.andThen(g))
                .collect(Collectors.toList());

            assertEquals(sequential, composed);
        }
    }
}
```

Trong ví dụ này, số nhỏ nên phép nhân không tràn. Nếu generator sinh toàn bộ miền `int`, phép toán Java vẫn định nghĩa kết quả tràn theo modulo, nhưng **phép tính toán học của nghiệp vụ** có thể không cho phép tràn; phải tách hai hợp đồng ấy.

## 9. Hàm đồng nhất và tính kết hợp của hợp thành hàm

Một hàm `f:A→B` với các hàm đồng nhất tương ứng thỏa:

\[
id_B\circ f=f=f\circ id_A.
\]

Với ba hàm thích hợp:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

Đây là **tính kết hợp của phép hợp thành hàm**, không phải tính kết hợp của phép cộng hay của `flatMap`.

```java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 1;
Function<Integer, String> g = n -> "n=" + n;
Function<String, Integer> h = String::length;

Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));

for (int x : new int[]{-10, 0, 1, 100}) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("Composition differs");
    }
}
```

Về kiểu, `f.andThen(g).andThen(h)` thực hiện `f`, rồi `g`, rồi `h`. Cách nhóm lời gọi có thể khác nhưng **thứ tự thực hiện giữ nguyên**.

Nếu các hàm có hiệu ứng, dấu vết thực thi cũng thường có cùng thứ tự trong cách nhóm này, nhưng quy tắc thuần vẫn nên được thử trên hàm không có side effect để tránh phụ thuộc vào môi trường, trạng thái và exception ngoài.

## 10. Tính kết hợp của toán tử gộp nhị phân

Một phép toán nhị phân `combine` trên tập \(S\) có tính kết hợp nếu:

\[
combine(combine(a,b),c)=combine(a,combine(b,c))
\]

với mọi \(a,b,c\) trong \(S\).

Quan trọng: **tính kết hợp không yêu cầu tính giao hoán**.

- **Kết hợp:** có thể thay dấu ngoặc nhưng không đổi thứ tự `a,b,c`.
- **Giao hoán:** có thể đổi thứ tự hai toán hạng `a,b`.

Ví dụ nối chuỗi:

```java
String a = "A";
String b = "B";
String c = "C";

String left = (a + b) + c;
String right = a + (b + c);

System.out.println(left.equals(right)); // true

System.out.println(a + b); // AB
System.out.println(b + a); // BA
```

Nối chuỗi có **tính kết hợp** nhưng nói chung **không giao hoán**.

### Phản ví dụ: phép trừ không kết hợp

```java
int a = 10;
int b = 5;
int c = 2;

int left = (a - b) - c; // 3
int right = a - (b - c); // 7

System.out.println(left == right); // false
```

Không dùng phép trừ làm combiner của parallel reduce nếu hợp đồng cần kết quả giống cách xử lý tuần tự và không có mô hình tổ hợp khác bảo đảm tương đương.

## 11. Semigroup và Monoid: kết hợp cộng với phần tử đơn vị

Một **Semigroup** gồm một tập và phép gộp khép kín, có tính kết hợp.

Một **Monoid** là Semigroup có thêm phần tử **đơn vị** \(e\):

\[
combine(e,a)=a=combine(a,e).
\]

Ví dụ:

| Giá trị | Phép gộp | Phần tử đơn vị |
| --- | --- | --- |
| Số nguyên theo phép cộng (miền phù hợp) | `a+b` | `0` |
| Số nguyên theo phép nhân (miền phù hợp) | `a*b` | `1` |
| Chuỗi | `a+b` | `""` |
| Danh sách | Nối danh sách theo thứ tự | Danh sách rỗng |
| Tập hợp | Hợp tập hợp | Tập rỗng |
| Boolean | `a && b` | `true` |
| Boolean | `a &#124;&#124; b` | `false` |

Lưu ý: bảng nói về **đại số theo miền đã chọn**. Toán học số nguyên vô hạn khác `int`/`long` hữu hạn; tuy phép cộng tràn của Java có tính kết hợp theo số học modulo, kết quả có thể **sai yêu cầu tổng chính xác**.

### Tính đơn vị trái và phải đều quan trọng

```java
int identity = 0;
int a = 42;

System.out.println(identity + a == a); // true
System.out.println(a + identity == a); // true
```

Không chỉ thử `combine(e,a)`. Một triển khai gộp có thể bất đối xứng nên đúng phía trái nhưng sai phía phải.

## 12. Luật của phép gộp danh sách

Giả sử cần gộp hai danh sách theo thứ tự và tạo kết quả không sửa được:

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> concat(List<T> a, List<T> b) {
    ArrayList<T> result =
        new ArrayList<>(a.size() + b.size());
    result.addAll(a);
    result.addAll(b);
    return List.copyOf(result);
}
```

Hàm `concat` là hàm thuần theo phạm vi **các List và phần tử bất biến đã xác định**, không sửa `a` hay `b`. Nó tạo list mới.

Test ba luật:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ListMonoidTest {
    @Test
    void listConcatenationHasAssociativityAndIdentity() {
        List<Integer> a = List.of(1, 2);
        List<Integer> b = List.of(3);
        List<Integer> c = List.of(4, 5);
        List<Integer> empty = List.of();

        assertEquals(
            concat(concat(a, b), c),
            concat(a, concat(b, c))
        );

        assertEquals(a, concat(empty, a));
        assertEquals(a, concat(a, empty));
    }
}
```

Lưu ý `List.copyOf` không chấp nhận phần tử null, nên miền `concat` ví dụ này **loại trừ danh sách chứa null**. Nếu muốn một Monoid trên mọi `List<T>` cho phép null, cần một cách triển khai khác và xác định hợp đồng bất biến hợp lý.

### Kiểm thử thứ tự chứ không chỉ kích thước

Một implementation sai có thể tạo `[3,1,2]` từ `[1,2]` và `[3]`. Nó vẫn có đúng số phần tử nhưng **phá ngữ nghĩa nối theo thứ tự**. Dùng `List.equals` (có xét thứ tự) thay vì chỉ kiểm tra count.

## 13. Trùng tên “identity” không đồng nghĩa chung một luật

Xét ba câu:

1. **Functor identity:** `map(Function.identity(), fa) ≡ fa`.
2. **Monoid identity:** `combine(e,a) ≡ a ≡ combine(a,e)`.
3. **Monad right identity:** `ma.flatMap(x -> Optional.of(x)) ≡ ma`.

Chúng đều nói về “không thay đổi ý nghĩa”, nhưng làm việc trên **ba phép toán khác nhau**.

Không được dùng kết quả `List.stream().map(Function.identity())` để kết luận bộ gộp `reduce` có identity đúng. Ngược lại, kiểm tra `reduce(0,Integer::sum)` không chứng minh `map` của container giữ luật Functor.

### Luật nên được kiểm thử ở tầng abstraction tương ứng

- Container có `map` → kiểm tra identity và composition.
- Kiểu có `combine` → kiểm tra associativity.
- Kiểu có `combine` và `empty` → kiểm tra thêm left/right identity.
- Kiểu có `pure`/`flatMap` → kiểm tra left/right identity và associativity của bind.
- Hàm có `andThen`/`compose` → kiểm tra các luật của function composition.

Đặt tên test rõ cấu trúc giúp không bỏ sót hoặc nhầm oracle.

## 14. Ba luật Monad với Optional

`Optional<T>` có `map` và `flatMap`. Trong một miền **không có null và với các hàm thuần trả Optional hợp lệ**, có thể kiểm tra ba luật Monad theo ý nghĩa giá trị.

Gọi `pure(x)=Optional.of(x)` với `x != null`.

### Luật đơn vị trái

\[
pure(a).flatMap(f)\equiv f(a).
\]

```java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> f = n ->
    n >= 0 ? Optional.of(n * 2) : Optional.empty();

int a = 5;

Optional<Integer> left =
    Optional.of(a).flatMap(f);

Optional<Integer> right = f.apply(a);

System.out.println(left.equals(right)); // true
```

Phải thử cả trường hợp `f(a)` có giá trị lẫn `f(a)` rỗng.

### Luật đơn vị phải

\[
ma.flatMap(pure)\equiv ma.
\]

```java
Optional<Integer> present = Optional.of(10);
Optional<Integer> empty = Optional.empty();

System.out.println(
    present.flatMap(Optional::of).equals(present)
); // true

System.out.println(
    empty.flatMap(Optional::of).equals(empty)
); // true
```

### Luật kết hợp của Monad

\[
ma.flatMap(f).flatMap(g)
\equiv
ma.flatMap(x\rightarrow f(x).flatMap(g)).
\]

```java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> f = n ->
    n >= 0 ? Optional.of(n * 2) : Optional.empty();

Function<Integer, Optional<String>> g = n ->
    n % 3 == 0
        ? Optional.of("m=" + n)
        : Optional.empty();

Optional<Integer> ma = Optional.of(6);

Optional<String> left = ma.flatMap(f).flatMap(g);

Optional<String> right = ma.flatMap(
    x -> f.apply(x).flatMap(g)
);

System.out.println(left.equals(right)); // true
```

Tính kết hợp **không** nói `f` và `g` có thể đổi thứ tự. `f` chạy trước `g` ở cả hai phía; ta chỉ đổi **cách nhóm các phép bind**.

## 15. Test Monad phải bao phủ cả nhánh rỗng

Một test chỉ có `Optional.of(6)` chưa đủ. Hãy dùng:

- `Optional.empty()`.
- Giá trị `a` mà `f(a)` trả empty.
- Giá trị `a` mà `f(a)` có mặt nhưng `g` trả empty.
- Giá trị `a` mà cả `f`, `g` đều có mặt.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class OptionalMonadLawsTest {
    private static final Function<Integer, Optional<Integer>> F =
        n -> n >= 0 ? Optional.of(n * 2) : Optional.empty();

    private static final Function<Integer, Optional<String>> G =
        n -> n % 3 == 0
            ? Optional.of("v=" + n)
            : Optional.empty();

    @Test
    void leftAndRightIdentity() {
        for (int n : new int[]{-2, 0, 1, 3, 6}) {
            assertEquals(
                F.apply(n),
                Optional.of(n).flatMap(F)
            );
        }

        for (Optional<Integer> ma : List.of(
                Optional.<Integer>empty(),
                Optional.of(-2),
                Optional.of(0),
                Optional.of(6))) {
            assertEquals(ma, ma.flatMap(Optional::of));
        }
    }

    @Test
    void bindAssociativity() {
        for (Optional<Integer> ma : List.of(
                Optional.<Integer>empty(),
                Optional.of(-2),
                Optional.of(1),
                Optional.of(3),
                Optional.of(6))) {
            Optional<String> left = ma.flatMap(F).flatMap(G);
            Optional<String> right = ma.flatMap(
                n -> F.apply(n).flatMap(G)
            );
            assertEquals(left, right);
        }
    }
}
```

Các `Function` ở ví dụ không trả `null`, không dùng state bên ngoài; `Optional.of` chỉ được gọi với số `int` đã boxing thành `Integer` khác null. Đây là miền hợp đồng phù hợp để kiểm tra các luật.

## 16. Vì sao Monad laws không tự chứng minh toàn bộ correctness?

Một kiểu có thể **đúng ba luật Monad** nhưng các hàm nghiệp vụ bên trong vẫn sai. Ví dụ `parseAge` có thể trả tuổi `-100` khi đầu vào không hợp lệ; nếu nó luôn trả `Optional.of(-100)` một cách ổn định, pipeline `flatMap` có thể vẫn thỏa luật Monad.

Điều cần kiểm thử bổ sung:

- Bất biến miền (tuổi không âm, giá không âm, ID hợp lệ).
- Ý nghĩa trường hợp `Optional.empty()`.
- Thứ tự các phép biến đổi phụ thuộc dữ liệu.
- Lỗi hạ tầng khác absence.
- Hiệu ứng khi thực thi, retry hoặc cancellation.
- Round-trip nếu có serialize/deserialize.
- Hiệu năng và giới hạn tài nguyên.

Các luật đại số kiểm tra **tính nhất quán của giao diện phép hợp thành**, không tự thay thế các điều kiện riêng của ứng dụng.

## 17. Chọn quan hệ tương đương: `equals` chưa luôn đủ

Trong các test trên, `List.equals` và `Optional.equals` phù hợp vì chúng so sánh **giá trị và cấu trúc cần thiết**. Nhưng với các kiểu khác, phải xác định rõ thứ gì được xem là giống nhau.

| Kiểu dữ liệu | Quan hệ thường phù hợp | Điều cần chú ý |
| --- | --- | --- |
| `List<String>` | `List.equals` | Có xét thứ tự |
| `Optional<T>` | `Optional.equals` | Tùy `T.equals` |
| `Set<T>` | `Set.equals` | Không xét thứ tự lặp |
| `Map<K,V>` | `Map.equals` | Không xét thứ tự entry |
| Record với component bất biến | `equals` được sinh | Component mutable có thể phá tính ổn định |
| `BigDecimal` | `equals` hoặc `compareTo==0` | `1.0` và `1.00` khác scale |
| `double` | Phân tích sai số theo miền | Không dễ có equality phù hợp cho mọi phép biến đổi |
| Hàm `Function<A,B>` | So sánh đầu ra trên tập test | Không có `equals` ngữ nghĩa cho mọi hàm |
| `Stream<T>` | Thu thập/duyệt thành giá trị | Stream chỉ dùng một lượt, có thể có nguồn hiệu ứng |

### `BigDecimal.equals` và `compareTo`

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));        // false
System.out.println(a.compareTo(b) == 0); // true
```

Nếu luật của bạn nói về **giá trị số**, `compareTo==0` có thể là quan hệ phù hợp. Nếu scale cũng là một phần hợp đồng của miền, `equals` mới phản ánh đầy đủ.

Đừng dùng `compareTo` để **che một lỗi chuẩn hóa scale** nếu ứng dụng yêu cầu giữ chính xác scale.

### So sánh hàm theo hành vi

`Function.identity()` có thể trả cùng tham chiếu hoặc một đối tượng hàm khác. Không kiểm tra:

```java
// Không phải kiểm thử hợp thành đúng:
// assertSame(Function.identity(), Function.identity());
```

Thay vào đó, áp dụng các hàm lên nhiều input hợp lệ và so sánh **kết quả**. Đây là kiểm tra bằng mẫu hữu hạn, không phải chứng minh hai hàm bằng nhau với mọi đầu vào.

## 18. Property-based testing: sinh dữ liệu để thử luật

**Property-based testing** diễn đạt một thuộc tính cần đúng cho **nhiều input**, rồi sử dụng generator tạo các trường hợp. Khi phát hiện lỗi, framework có thể thử **thu nhỏ phản ví dụ** (*shrinking*) để tìm một trường hợp đơn giản hơn.

Chẳng hạn, thay vì viết từng test cho `[1,2]`, `[]`, `[-3,0,5]`, ta có thể kiểm tra:

\[
\forall xs \in List<Integer>:
map(id,xs)=xs.
\]

Và với hai hàm thuần `f`, `g`:

\[
\forall xs:
map(g,map(f,xs))=map(g\circ f,xs).
\]

### Ví dụ dùng jqwik

`jqwik` là thư viện **bên ngoài Java SE**, tích hợp với JUnit Platform. Để chạy được, dự án cần cấu hình dependency/test engine tương thích với môi trường build đang dùng. Mẫu sau dùng API jqwik phổ biến:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class FunctorLawProperties {
    @Provide
    Arbitrary<List<Integer>> numberLists() {
        return Arbitraries.integers()
            .between(-1000, 1000)
            .list()
            .ofMaxSize(50);
    }

    @Property(tries = 200)
    void listIdentity(
            @ForAll("numberLists") List<Integer> xs) {
        List<Integer> result = xs.stream()
            .map(Function.identity())
            .collect(Collectors.toList());

        assertEquals(xs, result);
    }

    @Property(tries = 200)
    void listComposition(
            @ForAll("numberLists") List<Integer> xs) {
        Function<Integer, Integer> f = n -> n * 2;
        Function<Integer, String> g = n -> "x=" + n;

        List<String> left = xs.stream()
            .map(f)
            .map(g)
            .collect(Collectors.toList());

        List<String> right = xs.stream()
            .map(f.andThen(g))
            .collect(Collectors.toList());

        assertEquals(left, right);
    }
}
```

Generator ở đây sinh danh sách tối đa 50 phần tử, các số nằm trong khoảng [-1000,1000] để giới hạn miền và giúp đọc phản ví dụ. Các callback không trả null hoặc phụ thuộc state bên ngoài.

### Property-based test không thay oracle

Framework có thể sinh nhiều dữ liệu, nhưng **bản thân nó không biết quy luật nào là đúng**. Người viết phải phát biểu luật hợp lệ, chọn miền đầu vào và cách so sánh phù hợp. Một property sai có thể thất bại đối với implementation đúng; một property quá yếu có thể “đỗ” với implementation lỗi.

## 19. Sinh dữ liệu hợp lệ quan trọng hơn sinh thật nhiều

Một generator chất lượng nên phản ánh **hợp đồng của kiểu dữ liệu**, không chỉ ném các byte ngẫu nhiên vào hàm.

Với `ProductSnapshot`, constructor có thể yêu cầu:

- ID không rỗng.
- Giá tiền không âm.
- Danh sách phần tử không null.
- Thời điểm không null.
- Một số giới hạn đặc thù về đơn vị/độ chính xác.

Nếu property sinh ngẫu nhiên cả object vi phạm bất biến, test có thể chỉ kiểm tra rằng constructor ném exception, chứ **không bao giờ chạm được phép toán đang cần thử**.

### Một số cách xây generator

1. **Sinh cấu trúc hợp lệ trực tiếp** từ constructor/factory.
2. Chọn giá trị từ miền được công bố.
3. Sinh các trường hợp biên: rỗng, một phần tử, phần tử lặp, âm/dương, giá trị min/max được phép.
4. Sinh những tổ hợp hiếm: danh sách nhiều phần tử giống nhau hoặc nhiều phần tử bị lọc hết.
5. Kiểm soát kích thước để test nhanh, không hết bộ nhớ.
6. Thêm property riêng cho input không hợp lệ, nếu API phải từ chối chúng.

### Không chỉ sinh input “đẹp”

Nếu chỉ sinh các số dương nhỏ, phép trừ không kết hợp có thể chưa lộ ra ở những bộ số ngẫu nhiên đặc biệt. Với chuỗi, nếu chỉ sinh các chuỗi rỗng, một hàm gộp sai thứ tự có thể vẫn qua test.

Cần **đa dạng dữ liệu** lẫn **chủ động đưa phản ví dụ biên**. Sinh ngẫu nhiên không thay được việc hiểu đại số đang kiểm tra.

## 20. Shrinking: từ lỗi khó đọc đến phản ví dụ nhỏ

Giả sử một property về tính kết hợp của phép trừ thất bại với ba số lớn:

```text
a = -737182
b = 497131
c = 830992
```

Nếu framework hỗ trợ shrinking phù hợp, nó có thể thử các bộ đơn giản hơn cho tới khi tìm được phản ví dụ ngắn và dễ hiểu:

```text
a = 0
b = 0
c = 1

(0 - 0) - 1 = -1
0 - (0 - 1) = 1
```

Phản ví dụ nhỏ giúp thấy lỗi **không nằm ở giới hạn số học**, mà ở chính việc phép trừ không kết hợp.

### Shrinking không phải phép màu

- Mỗi thư viện/generator có chiến lược shrink khác nhau.
- Với object domain, cần giữ **bất biến đầu vào** khi thu nhỏ.
- Thu nhỏ một lịch tương tranh hoặc một trace I/O cần mô hình phức tạp hơn danh sách số.
- Nếu property không ổn định do đồng hồ, ngẫu nhiên hoặc race, framework có thể không tái hiện được lỗi.

Một báo cáo lỗi tốt nên giữ **seed**, input đã thu nhỏ, phiên bản môi trường và cách chạy lại. Với các framework property testing, cách cấu hình seed và replay phụ thuộc API và phiên bản; đừng đoán cú pháp khi chưa kiểm tra tài liệu của công cụ.

## 21. Dùng JUnit 5 để mô phỏng property khi không có thư viện ngoài

Nếu dự án chưa dùng jqwik, có thể viết test lặp **có seed xác định** bằng JUnit 5. Nó không có bộ máy shrinking tự động, nhưng vẫn hữu ích.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class AssociativityRandomizedTest {
    @Test
    void integerAdditionIsAssociativeInJavaIntArithmetic() {
        Random random = new Random(20261207L);

        for (int trial = 0; trial < 10_000; trial++) {
            int a = random.nextInt();
            int b = random.nextInt();
            int c = random.nextInt();

            int left = (a + b) + c;
            int right = a + (b + c);

            assertEquals(
                left, right,
                "Trial " + trial + ": " + a + "," + b + "," + c
            );
        }
    }
}
```

### Vì sao phép cộng `int` vẫn có tính kết hợp?

Trong Java, phép cộng `int` tràn số theo kết quả 32-bit có dấu, tương ứng với phép cộng modulo \(2^{32}\). Phép cộng modulo có tính kết hợp nên hai cách nhóm cho **cùng bit kết quả**, kể cả khi vượt miền số nguyên có dấu.

Nhưng điều đó **không đồng nghĩa tổng chính xác theo nghiệp vụ**. Ví dụ doanh thu vượt `Integer.MAX_VALUE` sẽ sai dù phép cộng thỏa luật kết hợp modulo.

### Phải báo đủ thông tin khi property thất bại

Test ở trên đưa các input vào message. Một cách tốt hơn với bài toán thực tế là ghi lại seed, version Java, dữ liệu đã dùng và phép toán vi phạm; sau đó thêm **một regression test nhỏ** cho phản ví dụ cụ thể.

Không lạm dụng randomized test không seed trong CI: nó có thể thất bại khó tái hiện và khiến người viết mất niềm tin vào test.

## 22. Kiểm tra tính kết hợp của phép tổng hợp

Định nghĩa một kiểu phép gộp:

```java
import java.util.function.BinaryOperator;

BinaryOperator<String> join = String::concat;
```

Test tính kết hợp với nhiều input:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.function.BinaryOperator;
import org.junit.jupiter.api.Test;

class StringAssociativityTest {
    @Test
    void concatenationIsAssociative() {
        BinaryOperator<String> op = String::concat;
        List<String> cases = List.of(
            "", "A", "BB", " ", "A B", "🙂"
        );

        for (String a : cases) {
            for (String b : cases) {
                for (String c : cases) {
                    assertEquals(
                        op.apply(op.apply(a, b), c),
                        op.apply(a, op.apply(b, c))
                    );
                }
            }
        }
    }
}
```

Ví dụ này duyệt **toàn bộ tích Descartes hữu hạn** của tập `cases`. Nó có thể đặc biệt hữu ích nếu tập đầu vào nhỏ nhưng được chọn cẩn thận để đại diện các lớp dữ liệu.

### Nối chuỗi có kết hợp nhưng không giao hoán

Đừng thêm property sai:

```java
// Không phải luật của String.concat:
// assertEquals(a.concat(b), b.concat(a));
```

Nếu test bắt buộc phép nối chuỗi giao hoán, nó sẽ thất bại với `"A"` và `"B"` dù implementation đúng.

## 23. Số dấu phẩy động: phản ví dụ cho phép cộng kết hợp

Số `double` dùng IEEE 754, trong đó nhiều phép cộng bị làm tròn ở từng bước. Vì vậy, tính kết hợp **không đúng tuyệt đối**.

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Hai biểu thức nhóm các phép cộng khác nhau và cho kết quả khác nhau. Đây là **phản ví dụ thật**, không phải lỗi của phép kiểm thử.

### Không dùng `epsilon` một cách tùy tiện để che lỗi

`assertEquals(expected, actual, delta)` có thể phù hợp cho **kiểm thử sai số số học** khi có miền đầu vào và độ sai lệch cho phép. Nhưng một quan hệ “gần bằng” với dung sai cố định:

- Có thể không bắc cầu, vì `a` gần `b` và `b` gần `c` không đồng nghĩa `a` gần `c`.
- Có thể sai với giá trị rất lớn hoặc rất nhỏ.
- Không tự xử lý `NaN`, vô cực hoặc sự mất chính xác nghiêm trọng.
- Không biến phép cộng dấu phẩy động thành một Monoid chính xác theo luật toán học.

Nếu một framework hay API đòi phép gộp kết hợp chính xác, **đừng giả định cộng double thỏa điều kiện đó**. Khi yêu cầu số thập phân chính xác, xem xét `BigDecimal`/`BigInteger` hoặc mô hình đơn vị nguyên theo miền.

### Thứ tự của tổng song song

Parallel Stream có thể nhóm các phép cộng theo cây giảm khác nhau. Với `double`, kết quả có thể thay đổi ở những bit cuối khi lịch gom phần tử khác nhau. Cần thiết kế độ chính xác và tính tái lập theo yêu cầu ứng dụng.

## 24. Phép nhân, overflow và miền hợp lệ

Với số học nguyên trong Java:

- `int` và `long` phép cộng/nhân tràn theo bit-width tương ứng.
- Các phép toán modulo có tính kết hợp trên miền bit pattern.
- Nhưng giá trị tính toán có thể không còn đúng ý nghĩa “số tiền”, “số lượng” hay “tích chính xác”.

Ví dụ:

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;

System.out.println(wrapped); // -2147483648
```

Nếu API cần **không được tràn**, kiểm thử property “luật kết hợp” vẫn chưa đủ. Hãy thêm điều kiện:

```java
long exact = Math.addExact(1_500_000_000L, 1_500_000_000L);
System.out.println(exact); // 3000000000
```

`Math.addExact` chỉ ném khi kết quả **tràn kiểu được sử dụng**; kiểu `long` có phạm vi rộng hơn nhưng vẫn hữu hạn. Với số lớn hơn nữa, có thể dùng `BigInteger`.

### Tính kết hợp của phép gộp không cho phép thay đổi ngữ nghĩa sai phạm vi

Nếu `combine` cộng giá trị tiền nhưng đầu vào dùng **hai loại tiền tệ khác nhau**, phép cộng có thể không hợp lệ dù kiểu `long` vẫn cho kết quả. Kiểm thử toán học nên đi cùng kiểm thử **bất biến miền** về đơn vị tiền, precision và thời điểm quy đổi.

## 25. `reduce`: vì sao identity và associativity quan trọng?

`Stream.reduce` tổng hợp nhiều phần tử bằng một phép toán. Dạng:

```java
T result = stream.reduce(identity, accumulator);
```

dùng `identity` làm giá trị ban đầu, đồng thời dựa vào tính chất của phép gộp để triển khai hiệu quả, đặc biệt trong pipeline song song.

Theo hợp đồng, identity phải là **phần tử đơn vị** của accumulator:

\[
accumulator(identity, x)=x.
\]

Accumulator cần có tính kết hợp để có thể nhóm các phần tử khác nhau mà không đổi ý nghĩa kết quả.

Ví dụ đúng:

```java
import java.util.List;

int total = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

### Identity sai tạo kết quả khác khi chia nhóm

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4)
    .stream()
    .reduce(10, Integer::sum);

int parallel = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(10, Integer::sum);
```

`10` **không phải đơn vị của phép cộng**. Với pipeline song song, identity có thể được dùng ở nhiều phân vùng, khiến `parallel` cho kết quả khác `sequential`. Không nên kiểm thử dựa vào một giá trị cụ thể của `parallel` vì cách phân chia có thể thay đổi; hãy kiểm tra `identity=0` theo luật trước.

### Accumulator không kết hợp

```java
// Sai về luật kết hợp cho reduce song song:
int result = List.of(10, 5, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Phép trừ không kết hợp. Cả `0` cũng không phải **đơn vị hai phía** của phép trừ. Vì vậy, không có hợp đồng tổng hợp song song ổn định theo ý nghĩa phép trừ tuần tự.

## 26. Kiểm thử `reduce` bằng phép chia nhóm

Một kỹ thuật là kiểm tra quan hệ **chia dữ liệu thành hai đoạn rồi gộp kết quả**, khi `combine` là Monoid phù hợp:

\[
fold(xs ++ ys)=combine(fold(xs),fold(ys)).
\]

Với tổng `long` trong miền không tràn:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.LongStream;
import org.junit.jupiter.api.Test;

class FoldPartitionTest {
    @Test
    void sumOfPartsMatchesSumOfWhole() {
        long[] values = {2L, 4L, 6L, 8L, 10L};

        for (int cut = 0; cut <= values.length; cut++) {
            long whole = LongStream.of(values).sum();
            long left = LongStream
                .range(0, cut)
                .map(i -> values[(int) i])
                .sum();
            long right = LongStream
                .range(cut, values.length)
                .map(i -> values[(int) i])
                .sum();

            assertEquals(whole, left + right);
        }
    }
}
```

Ví dụ cố ý dùng dữ liệu nhỏ. Nếu dữ liệu lớn và độ chính xác quan trọng, cần thêm kiểm tra overflow hoặc dùng kiểu số chính xác.

### Thứ tự vẫn quan trọng

Với nối chuỗi, có thể chia dãy thành **hai đoạn liên tiếp** rồi ghép `fold(left) + fold(right)`. Nhưng không được đổi chỗ hai đoạn trừ khi phép toán **giao hoán**.

Kiểm tra một thuật toán song song cần phân biệt khả năng **chia nhóm** và khả năng **đổi thứ tự**.

## 27. `Collector`: kiểm tra luật supplier, accumulator, combiner

Một `Collector<T,A,R>` thường có:

- `supplier`: tạo một trạng thái tích lũy `A`.
- `accumulator`: đưa phần tử `T` vào trạng thái.
- `combiner`: gộp hai trạng thái tích lũy.
- `finisher`: chuyển trạng thái thành `R`.

Khi Stream chia dữ liệu để chạy song song, `combiner` phải gộp các trạng thái sao cho kết quả tương đương với việc tích lũy tuần tự, theo hợp đồng về thứ tự và characteristics.

### Ví dụ accumulator đếm và cộng

```java
final class Totals {
    long count;
    long sum;

    void accept(int value) {
        count++;
        sum += value;
    }

    Totals combine(Totals other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}
```

`Totals.combine` là **mutation có chủ đích** trên accumulator, được phép trong Collector nếu tuân các quy tắc sở hữu/trạng thái. Điều này **khác với** hàm nhị phân thuần `combine(a,b)` trên các giá trị bất biến.

### Test giá trị trước, sau và chia nhóm

Một chiến lược kiểm thử collector:

1. Tính kết quả trên toàn bộ nguồn bằng Stream tuần tự.
2. Chia nguồn thành nhiều phân vùng.
3. Tích lũy từng phân vùng trong **accumulator độc lập**.
4. Ghép chúng bằng combiner của collector.
5. So sánh giá trị **sau finisher** với kết quả tuần tự.
6. Đổi cách nhóm phân vùng và thử cả phân vùng rỗng.
7. Nếu collector là `UNORDERED`, chỉ so sánh theo ngữ nghĩa không phụ thuộc thứ tự khi hợp đồng cho phép.

Không thể coi `A` của một collector luôn có `equals` ngữ nghĩa. Nếu accumulator là `StringBuilder` hoặc một mutable holder, hãy so sánh **kết quả hoàn tất** thay vì tham chiếu bộ tích lũy.

### Sai lầm phổ biến với reduce mutable

```java
// Không nên dùng một StringBuilder mutable làm identity dùng chung
// trong Stream.reduce rồi vừa append vừa trả chính nó:
//
// .reduce(new StringBuilder(),
//         (sb, s) -> sb.append(s),
//         (left, right) -> left.append(right))
```

Cách này có nguy cơ vi phạm yêu cầu về identity và associativity trong mô hình reduce, đặc biệt khi song song. Dùng `collect(StringBuilder::new, StringBuilder::append, StringBuilder::append)` hoặc collector được thiết kế đúng sẽ phù hợp hơn, vì tạo **trạng thái cục bộ cho từng quá trình tích lũy**.

## 28. Hàm thuần, side effect và tính ổn định của property

Property-based testing phù hợp nhất với **hàm xác định theo input**.

Một callback:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger(0);

java.util.function.Function<Integer, Integer> f =
    n -> n + counter.incrementAndGet();
```

không phải hàm thuần: cùng `n` nhưng kết quả thay đổi theo số lần gọi. Nếu dùng `f` để thử luật hợp thành, hai phía có thể **can thiệp vào state của nhau trong lúc test**, gây khác biệt không liên quan đến cấu trúc Functor.

### Kiểm soát phụ thuộc môi trường

- **Clock:** truyền `Instant` hoặc `Clock` được cấu hình cố định.
- **Random:** dùng seed xác định, hoặc đưa giá trị ngẫu nhiên vào input.
- **I/O:** mock/fake ở port; thử logic thuần riêng.
- **Database:** thử tính đúng giao dịch bằng integration test.
- **Thread:** dùng điều phối và đồng bộ được kiểm soát; không trông chờ lịch chạy cố định.
- **Locale/Time zone:** truyền `Locale`/`ZoneId` hoặc đặt trước cho test.
- **Cache/state:** khởi tạo mới trước mỗi test, không chia sẻ ngoài ý muốn.

Phải phân biệt **luật đúng với giá trị thuần** và **hành vi hiệu ứng khi hệ thống thực thi**. Một thư viện có thể làm `map` đúng về giá trị nhưng một callback network có thể fail khác nhau giữa hai lượt; đó là dấu hiệu cần cô lập effect.

## 29. Dữ liệu bất biến và aliasing trong test

Bất biến giúp test không bị thay đổi ngầm sau khi khởi tạo:

```java
import java.util.List;

List<String> values = List.of("A", "B");
```

Nhưng `List.copyOf` **không sao chép sâu các phần tử**. Nếu property so sánh hai danh sách chứa bean mutable và một phép biến đổi sửa bean, hai phía có thể cùng tham chiếu đến bean đã bị sửa — khiến `assertEquals` qua được một cách đáng ngờ.

### Nguy cơ “cùng sai” do alias

```java
// Pseudocode có chủ ý:
//
// List<MutableBean> source = ...
// List<MutableBean> expected = source;   // Chỉ gán alias.
// mutate(source);
// assertEquals(expected, source);        // Có thể qua dù source đã đổi.
```

Một oracle tốt không được **chia sẻ trạng thái mutable mà implementation có thể sửa**. Hãy xây expected từ giá trị độc lập, snapshot đủ sâu hoặc tính theo một hàm tham chiếu thuần.

### Không lấy collection trả về làm oracle tuyệt đối

Một `HashMap` có thể được duyệt theo thứ tự khác sau khi thay đổi cấu trúc; luật về map value nên thử theo `Map.equals` khi thứ tự không thuộc hợp đồng. Nếu thứ tự là yêu cầu, dùng kiểu collection/chiến lược duyệt phù hợp và test riêng.

## 30. Kiểm thử luật trên `Stream`: khác container lưu sẵn

`Stream` trong Java là một pipeline **lười** và **chỉ dùng một lần**. Để so sánh hai biểu thức:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

List<Integer> left = source.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

List<Integer> right = source;

System.out.println(left.equals(right)); // true
```

Nếu lưu một `Stream` vào biến rồi gọi `collect` ở phía trái, không được dùng lại **cùng Stream** cho phía phải:

```java
// Sai:
// Stream<Integer> once = source.stream();
// List<Integer> left = once.map(...).collect(...);
// List<Integer> right = once.collect(...); // Đã tiêu thụ.
```

Tạo **hai Stream độc lập từ cùng một nguồn có thể tái duyệt** hoặc dùng một supplier tạo nguồn test mới.

### Stream từ tệp hoặc nguồn một lần

`Files.lines` giữ tài nguyên và dữ liệu ngoài có thể thay đổi giữa các lần đọc. Khi kiểm thử luật thuần, ưu tiên `List`/mảng đầu vào ổn định; với nguồn thực, cần kiểm thử tích hợp riêng về I/O, đóng resource và lỗi đọc.

### Tối ưu có thể thay đổi dấu vết callback

Một số terminal operation có thể tránh duyệt không cần thiết. Không lấy số lần `peek` in log làm luật algebraic của Stream, và không đặt tác dụng phụ bắt buộc trong callback `map` rồi cho rằng nó chắc chắn chạy với mọi phần tử.

## 31. Property testing cho hiệu ứng cần quan hệ quan sát được

Không phải hệ thống có hiệu ứng là **không thể kiểm thử tính chất**. Nhưng ta cần định nghĩa **quan sát**:

- Với API đọc: giá trị cuối và loại lỗi có thể là quan sát.
- Với API ghi: trạng thái DB, số sự kiện hoặc message là quan sát.
- Với async: completion, cancellation, exception chain và thứ tự được yêu cầu là quan sát.
- Với retry: idempotency key và số lần tác động thực tế là quan sát.
- Với cache: dữ liệu trả, version và thời điểm invalidate là quan sát.

Ví dụ, một hàm nghiệp vụ thuần tạo `UpdateCommand` có thể thỏa các luật về hợp thành, nhưng adapter thực thi command cần integration test để chứng minh **không gửi lệnh hai lần** trong một số trạng thái timeout.

Đừng thay kiểm thử transaction bằng một property về `List.map`. Các cấp hợp đồng khác nhau đòi **oracle khác nhau**.

## 32. Mutation testing và khả năng phát hiện lỗi của luật

Một property tưởng tốt có thể quá yếu. Ví dụ chỉ thử:

```java
assertEquals(1 + 2, 3);
```

không phát hiện được nhiều lỗi trong một implementation tổng quát.

**Mutation testing** chủ động sửa một toán tử trong mã (chẳng hạn đổi `+` thành `-` hoặc đổi thứ tự hai tham số) để xem test có bắt được lỗi không. Đây là một kỹ thuật **bổ sung**, không đồng nghĩa với property-based testing.

Một bộ luật tốt có khả năng bắt các mutation như:

- `map` bỏ phần tử cuối.
- `map` đảo thứ tự đầu ra.
- `map` áp callback hai lần.
- `combine` đảo thứ tự tham số.
- `reduce` dùng identity sai.
- `flatMap` bỏ nhánh rỗng không đúng hợp đồng.
- `Collector.combiner` chỉ giữ accumulator trái.

Nhưng nếu mutant vẫn thỏa luật đại số mà sai nghiệp vụ, cần test nghiệp vụ riêng. Chẳng hạn, một phép cộng sai “luôn trả 0” có thể thỏa **tính kết hợp** trên một số miền, vì vậy phải kiểm tra identity và ví dụ cụ thể để tránh tính chất quá yếu.

## 33. Những lỗi phổ biến khi viết property

| Lỗi kiểm thử | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Chỉ sinh một giá trị hoặc danh sách rỗng | Property có thể đúng một cách tầm thường | Đa dạng độ dài và miền dữ liệu |
| Kiểm tra identity nhưng bỏ composition | Có thể bỏ sót phép map sai khi ghép hàm | Thử cả hai luật Functor |
| Kiểm tra kết hợp nhưng không kiểm tra đơn vị | `reduce` vẫn có thể sai identity | Test hai phía đơn vị |
| Giả định phép trừ kết hợp | Test báo lỗi với implementation đúng | Phát biểu lại đại số hợp lệ |
| Dùng so sánh `==` cho object mới | Nhầm identity tham chiếu với giá trị | `equals` hoặc ngữ nghĩa quan sát được |
| Dùng `equals` cho hai hàm | Không so sánh hành vi | Áp dụng vào nhiều đầu vào hợp lệ |
| Dùng `Optional.map` với callback có thể null | Vi phạm giả định composition thông thường | Ràng buộc mapper hoặc xử lý null rõ |
| Bỏ qua `Optional.empty()` | Không kiểm tra nhánh quan trọng | Sinh present và empty |
| Không ghi seed của randomized test | Khó tái hiện lỗi | Seed xác định, lưu phản ví dụ |
| Sinh object không hợp lệ | Test chỉ ném ở constructor | Generator theo bất biến miền |
| Dùng cùng object mutable làm expected | Cả hai phía có thể cùng bị sửa | Snapshot/oracle độc lập |
| Chỉ thử `int` nhỏ rồi khẳng định không tràn | Sai dữ liệu lớn ngoài miền | Test thêm overflow/kiểu số |
| Coi cộng `double` kết hợp chính xác | Lỗi làm tròn bị xem là bug tùy ý | Đổi phép toán/độ chính xác/hợp đồng |
| So sánh List bằng Set | Làm mất thông tin thứ tự và bản sao | Dùng quan hệ đúng với kiểu |
| Dùng lại một đối tượng Stream | Stream đã bị tiêu thụ | Tạo nguồn Stream mới |
| Chạy property với clock/race không kiểm soát | Flaky, khó shrink | Cô lập phụ thuộc môi trường |
| Test `parallel` và mong một thứ tự bất kỳ | Không đúng hợp đồng `UNORDERED` | Kiểm tra theo ngữ nghĩa cần thiết |
| Coi luật là đầy đủ các yêu cầu nghiệp vụ | Code vẫn có thể sai domain | Test miền, validation và hiệu ứng riêng |
| Sinh quá nhiều dữ liệu không giới hạn | Chậm, timeout, hết bộ nhớ | Giới hạn kích thước và phân loại test |
| Đọc lỗi shrink rồi chỉ sửa input để test xanh | Mất cơ hội sửa gốc | Phân tích phản ví dụ và thêm regression |

## 34. Quy trình thực hành kiểm tra luật

Một quy trình gọn nhưng nghiêm ngặt:

1. **Xác định cấu trúc:** Functor, Semigroup, Monoid, Monad, function composition hay collector.
2. **Viết luật bằng toán học/cú pháp trung lập:** tránh phụ thuộc ngay vào code.
3. **Xác định miền đầu vào hợp lệ:** null, overflow, danh sách rỗng, callback có side effect, dữ liệu đa đơn vị.
4. **Chọn quan hệ tương đương:** `equals`, so sánh phần tử theo thứ tự, BigDecimal theo giá trị, hay observation của effect.
5. **Viết test ví dụ biên:** rỗng, một phần tử, giá trị âm/dương, thứ tự đảo, trường hợp mapper trả empty.
6. **Viết generator:** sinh nhiều bộ đầu vào hợp lệ, có giới hạn kích thước.
7. **Chạy property-based test:** đặt số lần thử phù hợp, lưu seed hoặc dữ liệu tái hiện.
8. **Phân tích phản ví dụ:** shrink và phân biệt property sai với implementation sai.
9. **Sửa nguyên nhân:** operator không kết hợp, identity sai, alias, null, callback hiệu ứng.
10. **Thêm regression:** cố định phản ví dụ nhỏ trong unit test.
11. **Kiểm tra độc lập tính đúng nghiệp vụ:** validation, version, transaction, độ chính xác số, I/O.
12. **Đo chi phí kiểm thử:** không để property lớn gây timeout mọi lần CI; có thể chạy quick suite và suite sâu hơn.

## 35. Bài tập thực hành

### Bài 1 — Luật đồng nhất của List

Cho:

```java
List<Integer> xs = List.of(1, 2, 3);
List<Integer> result = xs.stream()
    .map(java.util.function.Function.identity())
    .collect(java.util.stream.Collectors.toList());
```

Có cần `result == xs` để kết luận map thỏa identity không?

**Đáp án:** Không. Luật yêu cầu tương đương theo giá trị, cấu trúc và thứ tự của List. `result.equals(xs)` thích hợp; hai list có thể là hai đối tượng khác nhau.

### Bài 2 — Hai đường hợp thành

Cho `f(n)=n+2` và `g(n)="v="+n`. Viết hai cách dùng `Stream.map` tương ứng luật composition.

**Đáp án:** `xs.stream().map(f).map(g)` và `xs.stream().map(f.andThen(g))`, rồi thu thập thành List để so sánh kết quả từ **hai Stream mới**.

### Bài 3 — Tính kết hợp của phép trừ

Với `a=10`, `b=5`, `c=2`, hãy tính hai cách nhóm phép trừ và kết luận.

**Đáp án:** `(10-5)-2=3`, còn `10-(5-2)=7`. Phép trừ không kết hợp nên không thích hợp làm combiner của reduce yêu cầu kết hợp.

### Bài 4 — Nối chuỗi có giao hoán không?

Có phải từ `(a+b)+c=a+(b+c)` suy ra `a+b=b+a` cho chuỗi?

**Đáp án:** Không. Tính kết hợp không suy ra giao hoán. `"A"+"B"` khác `"B"+"A"`.

### Bài 5 — Monoid của List

Phép nối hai danh sách theo thứ tự có identity là gì? Cần kiểm tra mấy phía?

**Đáp án:** Danh sách rỗng. Cần thử `concat(empty,xs)==xs` và `concat(xs,empty)==xs` theo equality của List.

### Bài 6 — Monad left identity

Với `f(x)` trả `Optional.empty()` nếu `x<0`, còn số không âm trả `Optional.of(x*2)`. Phát biểu luật đơn vị trái.

**Đáp án:** `Optional.of(x).flatMap(f)` tương đương `f(x)` với mọi `x` hợp lệ. Phải thử cả âm và không âm.

### Bài 7 — Monad associativity

Có `Optional<Integer> ma` và hai hàm `f: Integer→Optional<Integer>`, `g: Integer→Optional<String>`. Hai biểu thức nào cần so sánh?

**Đáp án:** `ma.flatMap(f).flatMap(g)` và `ma.flatMap(x -> f.apply(x).flatMap(g))`. Hai cách nhóm giữ thứ tự f rồi g.

### Bài 8 — Optional có kết quả null

Vì sao `source.map(f).map(g)` và `source.map(f.andThen(g))` có thể khác khi `f` trả null và `g` xử lý null?

**Đáp án:** `Optional.map(f)` chuyển null thành empty, nên g không chạy ở phía tách. Phía hợp thành gọi `g(f(x))` trước khi Optional.map chụp kết quả, nên g có thể tạo giá trị. Phải ràng buộc miền callback hoặc dùng mô hình null khác.

### Bài 9 — Identity sai trong parallel reduce

Vì sao `reduce(10, Integer::sum)` không có bảo đảm đúng tổng trong parallel stream?

**Đáp án:** `10` không phải đơn vị của phép cộng; identity có thể xuất hiện nhiều lần theo từng phân vùng. Dùng `0` và phép gộp kết hợp.

### Bài 10 — Overflow của `int`

Phép cộng Java `int` bị overflow có còn kết hợp theo bit không? Có đủ để tính tiền đúng không?

**Đáp án:** Vẫn kết hợp theo số học modulo 32-bit, nhưng có thể cho tổng âm hoặc sai số tiền thật. Cần kiểm tra miền số và dùng kiểu/thuật toán không tràn theo hợp đồng.

### Bài 11 — `double` có kết hợp không?

Cho `a=1e16`, `b=-1e16`, `c=1.0`. Hai cách nhóm cho kết quả gì?

**Đáp án:** `(a+b)+c` thường là `1.0`, còn `a+(b+c)` là `0.0` dưới số học double Java. Không khẳng định phép cộng double kết hợp bit-for-bit.

### Bài 12 — Generator sinh dữ liệu không hợp lệ

Property thử tính kết hợp của phép gộp `Price`, nhưng generator thường sinh price âm và constructor ném exception. Vấn đề nằm ở đâu?

**Đáp án:** Generator không tuân miền dữ liệu hợp lệ, nên property chưa kiểm tra phép gộp. Cần sinh Price hợp lệ, và viết test riêng cho validation input sai.

### Bài 13 — Shrink một phản ví dụ

Property kiểm tra phép trừ kết hợp thất bại với ba số lớn. Vì sao nên thu nhỏ về bộ như `(0,0,1)`?

**Đáp án:** Phản ví dụ nhỏ làm rõ vấn đề là quy luật sai với phép trừ, không phải tràn số hoặc tương tác ngẫu nhiên. Nó dễ dùng làm regression test.

### Bài 14 — Stream chỉ dùng một lượt

Vì sao không được dùng cùng biến `Stream` để kiểm tra hai phía của luật composition sau khi đã `collect` phía đầu?

**Đáp án:** Stream đã tiêu thụ; phải tạo hai Stream độc lập từ một nguồn tái duyệt được, hoặc dùng supplier sinh nguồn mới.

### Bài 15 — Mutable oracle

Vì sao `expected = actual` rồi mới chạy một phép biến đổi có mutation có thể làm test xanh sai?

**Đáp án:** `expected` chỉ là alias tới object `actual`; cả hai có thể bị sửa như nhau. Cần expected độc lập hoặc snapshot bất biến.

### Bài 16 — Luật với `Collector`

Một custom collector có combiner chỉ trả accumulator trái mà bỏ accumulator phải. Test tuần tự vẫn có thể qua. Kiểm thử nào dễ tìm lỗi hơn?

**Đáp án:** Thu thập trên dữ liệu được chia thành nhiều phân vùng, ghép bằng combiner rồi so với kết quả tuần tự; thử nhiều cách phân nhóm, phân vùng rỗng và parallel khi phù hợp.

### Bài 17 — Thuần hay hiệu ứng?

Một mapper `f(x)` gọi API để tra số tiền hiện tại. Có nên dùng nó để test luật Functor như một hàm thuần ổn định không?

**Đáp án:** Không nếu API thay đổi hoặc có lỗi I/O ngoài input. Tách bước lấy dữ liệu ở biên và kiểm thử các hàm thuần trên snapshot; kiểm thử API bằng hợp đồng tích hợp riêng.

## 36. Tổng kết

**Kiểm tra quy luật đồng nhất, hợp thành và tính kết hợp** giúp chuyển trọng tâm từ vài ví dụ thành **hợp đồng hành vi tổng quát**:

- Với **Functor**, `map(id, fa)≡fa` và `map(g,map(f,fa))≡map(g∘f,fa)`.
- Với **hợp thành hàm**, identity và cách nhóm các hàm không được làm thay đổi kết quả cho hàm hợp lệ.
- Với **Semigroup/Monoid**, phép gộp phải **kết hợp**, và Monoid còn cần một **đơn vị trái/phải**.
- Với **Monad**, `flatMap` cần thỏa đơn vị trái, đơn vị phải và kết hợp.
- Với **`Stream.reduce`** và **`Collector`**, các luật ấy giải thích vì sao có thể chia/ghép dữ liệu, đặc biệt trong parallel execution.

Trong Java, phải xác định **miền** và **tương đương** cẩn thận: `Optional.map` có xử lý null đặc biệt, `Stream` dùng một lần và có lazy evaluation, `int` có tràn modulo, `double` không kết hợp chính xác, các callback có thể có side effect và đối tượng mutable có thể phá oracle.

Unit test với JUnit 5 kiểm tra các ví dụ quan trọng; property-based testing mở rộng qua generator và shrinking để tìm phản ví dụ nhỏ. Nhưng **luật đại số không thay thế kiểm thử nghiệp vụ, transaction, concurrency hay lỗi hạ tầng**. Khi kết hợp đúng, những phép thử này tạo một nền tảng mạnh để xây phần mềm theo phong cách hàm: dễ suy luận, dễ hợp thành, ít phụ thuộc trạng thái ẩn và có khả năng phát hiện lỗi cấu trúc trước khi chúng lan ra hệ thống.


