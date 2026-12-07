# Tính kết hợp và vai trò của hàm đồng nhất

## 1. Một pipeline ba bước có thể nhóm lại được không?

Giả sử một chuỗi xử lý mã sản phẩm gồm ba thao tác:

1. Bỏ khoảng trắng thừa ở hai đầu.
2. Chuyển mã thành chữ hoa theo quy tắc không phụ thuộc ngôn ngữ.
3. Thêm tiền tố để hiển thị.

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, String> upper =
    value -> value.toUpperCase(Locale.ROOT);
Function<String, String> prefix =
    value -> "SKU:" + value;

String result = strip
    .andThen(upper)
    .andThen(prefix)
    .apply("  ab-12  ");

// "SKU:AB-12"
```

Ta có hai cách đặt dấu ngoặc:

```java
Function<String, String> leftGrouped =
    strip.andThen(upper).andThen(prefix);

Function<String, String> rightGrouped =
    strip.andThen(upper.andThen(prefix));
```

Hai cách trả cùng kết quả trên các đầu vào hợp lệ nếu ba hàm được xem như những phép biến đổi thuần, không ném lỗi ngoài miền đã xác định. **Đây là luật tính kết hợp của phép hợp thành hàm** (*associativity of function composition*).

Thêm một phép biến đổi không làm gì:

```java
Function<String, String> id = Function.identity();

Function<String, String> withIdentity =
    id.andThen(leftGrouped).andThen(id);
```

Khi áp dụng, `withIdentity` vẫn cho đúng giá trị như `leftGrouped`. Đó là **vai trò của hàm đồng nhất** (*identity function*): một phép biến đổi trung tính khi hợp thành.

Hai quy luật có vẻ cơ bản, nhưng chúng là nền tảng để:

- Gom các bước thành module hoặc nhóm pipeline mà không đổi ý nghĩa dữ liệu.
- Cấu hình pipeline động từ một danh sách phép biến đổi.
- Xử lý trường hợp không có bước biến đổi nào.
- Dùng `reduce` hoặc `fold` để xây một hàm tổng hợp.
- Viết test theo luật thay vì chỉ kiểm tra một ví dụ.
- Suy luận về việc tái cấu trúc và chạy song song ở mức **kết hợp các hàm**, khi các tiền điều kiện được bảo đảm.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**, có mục tiêu học tư duy lập trình hàm qua pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và những đánh đổi trong thiết kế phần mềm.

Ví dụ sử dụng **Java 17**; code chạy độc lập ở phần sau cùng với bài kiểm thử **JUnit 5**. Các quy luật được phát biểu ở mức mô hình và đối chiếu với giới hạn của Java, không giả định mọi lambda đều là hàm thuần.

### Kết quả mong đợi

Sau bài, người học có thể:

1. Viết đúng kiểu của một chuỗi `A → B → C → D`.
2. Chứng minh kết hợp bằng cách thay biểu thức ở cùng một đầu vào.
3. Giải thích chính xác `compose` và `andThen` chạy hàm nào trước.
4. Nhận biết **thay đổi dấu ngoặc** khác **đảo thứ tự thực thi**.
5. Sử dụng `Function.identity()` ở cả hai phía của phép hợp thành.
6. Hiểu tại sao một chuỗi rỗng cần identity.
7. Nhận ra cấu trúc **Monoid** của các endomorphism `T → T`.
8. Thiết kế một builder nhận các bước biến đổi, không cần special-case rỗng.
9. Viết JUnit kiểm tra luật cho nhiều đầu vào, kể cả đầu vào biên.
10. Giữ ngữ nghĩa dữ liệu, lỗi và tác dụng phụ khi refactor.
11. Phân biệt các luật hợp thành với luật của Functor, Monad và phép gấp.
12. Chọn cách diễn đạt rõ ràng trong Java/OOP thay vì tạo abstraction không cần thiết.

## 2. Ký hiệu toán học: kiểu dữ liệu quyết định cách hợp thành

Cho ba hàm:

```text
f : A → B
g : B → C
h : C → D
```

Ta định nghĩa phép hợp thành:

```text
(g ∘ f)(a) = g(f(a))
```

Đọc `g ∘ f` là **làm f trước, rồi làm g**. Dấu `∘` không phải phép nhân và không có nghĩa “chạy g trước” chỉ vì ký hiệu `g` nằm bên trái.

Với ba hàm:

```text
h ∘ g ∘ f : A → D
```

```text
A ──f──► B ──g──► C ──h──► D
```

### 2.1. Điều kiện khớp kiểu

Để `g ∘ f` hợp lệ, **đầu ra của f phải thích hợp làm đầu vào của g**.

Ví dụ:

```text
f : String → Integer
g : Integer → Boolean
```

thì `g ∘ f : String → Boolean` là hợp lệ. Nhưng nếu `g : Product → Boolean`, Java không thể hợp thành với `f` trả Integer khi không có phép chuyển đổi kiểu thích hợp.

### 2.2. Hai cách nhìn

**Hàm như ánh xạ:** một giá trị thuộc A được đưa sang B, C, D theo thứ tự.

**Hàm như thành phần thiết kế:** từng bước có thể được viết, kiểm thử và tái sử dụng độc lập, sau đó ghép bằng một phép toán có luật rõ.

Điểm quan trọng của bài nằm ở cách nhìn thứ hai: nhờ các quy luật, ta có thể **thay cách nhóm những thành phần** mà không cần thay thuật toán của từng thành phần.

## 3. Chứng minh tính kết hợp bằng một đầu vào bất kỳ

Tính kết hợp nói rằng:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

Ở hai phía, ta đều nhận một hàm `A → D`. Để chứng minh hai hàm cho cùng giá trị, chọn một `a ∈ A` bất kỳ.

Vế trái:

```text
((h ∘ g) ∘ f)(a)
    = (h ∘ g)(f(a))
    = h(g(f(a)))
```

Vế phải:

```text
(h ∘ (g ∘ f))(a)
    = h((g ∘ f)(a))
    = h(g(f(a)))
```

Cả hai bằng cùng biểu thức:

```text
h(g(f(a)))
```

Vì `a` được chọn tùy ý, hai hàm bằng nhau theo **nghĩa ngoại diên** (*extensional equality*): chúng cho cùng kết quả đối với mọi đầu vào thuộc miền đã nêu.

### 3.1. Điều chứng minh KHÔNG nói

Nó không nói:

```text
h(g(f(a))) = f(g(h(a)))
```

Việc hoán đổi vị trí `f`, `g`, `h` nói chung còn **không hợp lệ về kiểu**. Ngay cả khi cả ba cùng có kiểu `T → T`, kết quả vẫn có thể khác.

Tính kết hợp chỉ cho phép **đổi dấu ngoặc**, không cho phép **đổi thứ tự hàm**.

### 3.2. Các tiền điều kiện khi chuyển sang chương trình thực

Đối với các hàm toán học toàn phần, chứng minh trên là hiển nhiên theo định nghĩa phép hợp thành. Trong một chương trình Java, cần xét thêm:

- Có đầu vào `null` hoặc giá trị nằm ngoài miền của hàm không?
- Callback có thể ném exception, dừng chương trình hay không hoàn tất không?
- Hàm có đọc clock, random hoặc trạng thái mutable không?
- Có tác dụng phụ mà hợp đồng công khai yêu cầu số lần/thứ tự cụ thể không?
- Việc **tạo** các wrapper có được quan sát qua identity/stack trace/instrumentation không?

Khi muốn suy luận như các hàm toán học, hãy bắt đầu từ **hàm thuần, xác định và tổng trên miền đã công bố**. Những trường hợp khác cần mô tả mức tương đương muốn giữ.

## 4. Phân biệt kết hợp với giao hoán bằng phản ví dụ đơn giản

Hai phép biến đổi số nguyên:

```java
Function<Integer, Integer> addThree =
    n -> n + 3;

Function<Integer, Integer> doubleIt =
    n -> n * 2;
```

Chạy cộng trước rồi nhân:

```java
int a = addThree
    .andThen(doubleIt)
    .apply(5);

// (5 + 3) * 2 = 16
```

Chạy nhân trước rồi cộng:

```java
int b = doubleIt
    .andThen(addThree)
    .apply(5);

// (5 * 2) + 3 = 13
```

`16 != 13`. Vì vậy, **composition không giao hoán nói chung**.

Nhưng khi thêm một phép thứ ba, các cách **nhóm** vẫn cho cùng giá trị:

```java
Function<Integer, Integer> subtractOne =
    n -> n - 1;

var first =
    addThree.andThen(doubleIt)
        .andThen(subtractOne);

var second =
    addThree.andThen(
        doubleIt.andThen(subtractOne)
    );

first.apply(5);  // 15
second.apply(5); // 15
```

### 4.1. Bảng phân biệt

| Luật | Phát biểu | Có đúng cho function composition? |
| --- | --- | --- |
| Kết hợp | `(f ∘ g) ∘ h = f ∘ (g ∘ h)` | Có, ở mô hình hàm thích hợp |
| Giao hoán | `f ∘ g = g ∘ f` | Không nói chung |
| Có đơn vị | `id ∘ f = f = f ∘ id` | Có |
| Idempotent | `f ∘ f = f` | Chỉ một số hàm đặc biệt |
| Có nghịch đảo | `f⁻¹ ∘ f = id` | Chỉ khi có hàm nghịch đảo thích hợp |

Không suy ra tính idempotent hoặc khả nghịch chỉ từ tính kết hợp.

## 5. Java 17 biểu diễn phép hợp thành như thế nào?

Java không dùng ký hiệu `∘` trong cú pháp, nhưng interface `Function<T,R>` có hai default method:

```java
Function<V, R> compose(
    Function<? super V, ? extends T> before
)

Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
```

Ý nghĩa:

```text
f.compose(g) : gọi g trước rồi gọi f
f.andThen(g): gọi f trước rồi gọi g
```

Lưu ý: `compose` và `andThen` được khai báo trên **đối tượng Function**. Chúng tạo một **function mới** chứ không áp dụng ngay lên dữ liệu.

### 5.1. Đọc chữ ký với ví dụ

Giả sử:

```java
Function<String, Integer> f =
    String::length;

Function<Integer, Boolean> g =
    n -> n >= 5;
```

Ta hợp thành:

```java
Function<String, Boolean> result =
    f.andThen(g);
```

Kiểu của `f` là String → Integer. Kiểu của `g` là Integer → Boolean. Vì Integer khớp đầu vào của g, kết quả có kiểu String → Boolean.

Nếu thử `g.andThen(f)`, Java sẽ báo lỗi kiểu vì đầu ra Boolean của g không phải đầu vào String của f.

## 6. `andThen`: đọc pipeline theo chiều trái sang phải

Trong xử lý dữ liệu, `andThen` thường dễ đọc:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> measure =
    String::length;

Function<Integer, String> describe =
    length -> "length=" + length;

Function<String, String> pipeline =
    normalize
        .andThen(measure)
        .andThen(describe);
```

Với đầu vào `"  Java  "`:

```text
"  Java  "
    │ normalize
    ▼
"Java"
    │ measure
    ▼
4
    │ describe
    ▼
"length=4"
```

```java
pipeline.apply("  Java  ");
// "length=4"
```

### 6.1. Không nhầm thời điểm tạo pipeline

```java
Function<String, String> pipeline =
    normalize.andThen(measure).andThen(describe);
```

Dòng này **tạo hàm tổng hợp**, chưa gọi `normalize`/`measure`/`describe` trên một input cụ thể. Khi gọi `pipeline.apply(text)`, các callback được thực thi theo chuỗi.

Đừng nhầm việc **hợp thành hàm** với việc **đã tính sẵn kết quả** hoặc memoization.

## 7. `compose`: đọc theo cách “chạy before trước”

Cùng chuỗi xử lý:

```java
Function<String, String> pipeline =
    describe.compose(measure).compose(normalize);
```

Khi áp dụng:

```text
describe ∘ measure ∘ normalize

áp dụng lên x:
describe(measure(normalize(x)))
```

Nhìn thứ tự trong Java:

```java
describe.compose(measure)
```

nghĩa là một Function được tạo để **gọi measure trước**, rồi gọi describe.

Tiếp:

```java
describe.compose(measure).compose(normalize)
```

nghĩa là normalize trước, measure sau, describe cuối.

### 7.1. Nên chọn cách nào?

- `andThen`: dễ đọc khi biểu diễn pipeline chuyển đổi **từ input sang output**.
- `compose`: thuận tiện khi diễn đạt toán học `f ∘ g` hoặc bọc một phép tiền xử lý trước hàm đã có.
- Trộn cả hai: hợp lệ về API nhưng có thể làm người đọc phải dừng để truy vết thứ tự.

Ưu tiên **nhất quán** trong một pipeline và đặt tên cho các bước có ý nghĩa miền.

## 8. Hai hình thức viết tính kết hợp trong Java

Cho:

```java
Function<Integer, Integer> f =
    n -> n + 2;

Function<Integer, Integer> g =
    n -> n * 3;

Function<Integer, Integer> h =
    n -> n - 4;
```

Với `andThen`:

```java
Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));
```

Với `compose`, cùng thứ tự thực thi f → g → h:

```java
Function<Integer, Integer> leftCompose =
    h.compose(g).compose(f);

Function<Integer, Integer> rightCompose =
    h.compose(g.compose(f));
```

Tất cả áp dụng lên 5 cho:

```text
5 + 2 = 7
7 × 3 = 21
21 - 4 = 17
```

**Cẩn thận:** thứ tự xuất hiện của tên hàm trong `compose` là ngược với thứ tự chạy. Đừng nhìn chuỗi dấu chấm mà tự suy ra h chạy trước.

### 8.1. Bảng viết tương ứng

| Toán học | Java |
| --- | --- |
| `g ∘ f` | `f.andThen(g)` |
| `g ∘ f` | `g.compose(f)` |
| `h ∘ g ∘ f` | `f.andThen(g).andThen(h)` |
| `h ∘ g ∘ f` | `h.compose(g).compose(f)` |
| `id ∘ f` | `f.andThen(id)` |
| `f ∘ id` | `id.andThen(f)` |

Ở hai dòng cuối, cả hai bằng f về **kết quả áp dụng** theo luật identity.

## 9. Hàm đồng nhất là gì?

Với một tập giá trị/kiểu `A`, hàm đồng nhất:

```text
id_A : A → A

id_A(a) = a
```

Nó không chuẩn hóa, không đổi kiểu và không tạo giá trị miền mới. Nó trả **chính giá trị đầu vào**.

Ví dụ:

```java
Function<String, String> identity =
    Function.identity();

String input = "Java";

String output = identity.apply(input);

// output.equals(input) == true
```

Trong trường hợp đầu vào là object, `Function.identity()` trả lại **cùng tham chiếu** đó, không sao chép:

```java
Object item = new Object();

Function<Object, Object> id =
    Function.identity();

assert item == id.apply(item);
```

### 9.1. Không nhầm hàm đồng nhất với giá trị đơn vị của phép cộng

`0` là identity của phép cộng:

```text
0 + x = x = x + 0
```

`id` là identity của **phép hợp thành hàm**:

```text
id ∘ f = f = f ∘ id
```

Chúng cùng đóng vai trò **phần tử trung tính** trong hai phép toán khác nhau, nhưng không phải cùng một giá trị.

## 10. Luật đồng nhất phía trái

Cho `f : A → B`. Hàm đồng nhất trên B có kiểu `id_B : B → B`.

Luật:

```text
id_B ∘ f = f
```

Chứng minh với `a ∈ A`:

```text
(id_B ∘ f)(a)
    = id_B(f(a))
    = f(a)
```

Trong Java:

```java
Function<String, Integer> length =
    String::length;

Function<Integer, Integer> idInt =
    Function.identity();

Function<String, Integer> result =
    length.andThen(idInt);
```

`result.apply("Java")` bằng `length.apply("Java")`: cả hai cho 4.

### 10.1. Vì sao identity phải khớp kiểu B?

Nếu `f : String → Integer`, hàm dùng sau f phải nhận Integer. Vì vậy `id_B` phải là `Function<Integer,Integer>`, không thể tùy tiện dùng `Function<String,String>` ở phía output.

## 11. Luật đồng nhất phía phải

Cho `f : A → B`. Hàm đồng nhất trên A có kiểu `id_A : A → A`.

Luật:

```text
f ∘ id_A = f
```

Chứng minh:

```text
(f ∘ id_A)(a)
    = f(id_A(a))
    = f(a)
```

Trong Java:

```java
Function<String, String> idString =
    Function.identity();

Function<String, Integer> length =
    String::length;

Function<String, Integer> result =
    idString.andThen(length);
```

`result.apply("Java")` bằng 4.

### 11.1. Identity là một họ hàm theo từng kiểu

Không có một đối tượng Java duy nhất phải vừa mang mọi kiểu `A → A` trong toàn hệ thống. Ở mức mô hình, mỗi kiểu A có `id_A`. Ở Java, `Function.identity()` là một **generic static method** để tạo/nhận function có kiểu thích hợp theo ngữ cảnh.

Có thể chỉ rõ kiểu:

```java
Function<String, String> stringId =
    Function.<String>identity();

Function<Integer, Integer> integerId =
    Function.<Integer>identity();
```

Không suy rằng `stringId == integerId` hoặc các lời gọi `Function.identity()` luôn trả cùng instance. **Hợp đồng là hành vi trả nguyên đầu vào**, không phải identity của object lambda.

## 12. Chứng minh luật đồng nhất bằng ví dụ có kiểu khác nhau

Cho:

```java
Function<String, Integer> countCharacters =
    String::length;
```

Ta muốn so ba hàm `String → Integer`:

```java
Function<String, Integer> direct =
    countCharacters;

Function<String, Integer> idBefore =
    Function.<String>identity()
        .andThen(countCharacters);

Function<String, Integer> idAfter =
    countCharacters
        .andThen(Function.<Integer>identity());
```

Test trên `"  hi  "`:

```text
direct    = 6
idBefore  = 6
idAfter   = 6
```

Hãy chú ý identity **không strip** chuỗi: nếu muốn độ dài sau strip là 2, phải thêm một hàm strip thật. Hàm đồng nhất không làm phép biến đổi “mặc định hợp lý” nào cả.

### 12.1. Vì sao không dùng `Function<Object,Object>` làm identity cho tất cả?

Java có generic invariance và giới hạn kiểu. Một `Function<Object,Object>` có thể được dùng trong một số vị trí nhận `? super`/`? extends`, nhưng không phải lúc nào cũng khớp một tham chiếu `Function<String,String>` theo gán trực tiếp.

`Function.identity()` được tham số hóa theo kiểu ở **mỗi vị trí sử dụng**, giúp tránh ép kiểu và giữ an toàn kiểu.

## 13. Tính kết hợp + identity tạo cấu trúc nào?

Với một kiểu `T` cố định, xét tất cả các hàm:

```text
T → T
```

Các hàm này gọi là **endomorphism** trên T. Khi hai hàm có cùng dạng `T → T`, ta có thể hợp thành chúng và vẫn nhận `T → T`.

```text
f : T → T
g : T → T

g ∘ f : T → T
```

Có ba tính chất:

1. **Đóng** (*closure*): hợp thành hai hàm `T → T` vẫn là `T → T`.
2. **Kết hợp**: `(h ∘ g) ∘ f = h ∘ (g ∘ f)`.
3. **Đồng nhất**: có `id_T` sao cho `id_T ∘ f = f = f ∘ id_T`.

Một tập cùng phép toán thỏa tính kết hợp và có identity là **Monoid**. Do đó, *endomorphism monoid* là một ví dụ nền tảng của Monoid trong lập trình hàm.

### 13.1. Cẩn thận với chữ “closure”

Có hai thuật ngữ dễ nhầm:

- **Closure (tính đóng)** của phép toán: hợp thành hai endomorphism vẫn nằm trong cùng tập hàm.
- **Closure (hàm đóng môi trường)** trong Java: lambda lưu các biến/tham chiếu được capture từ scope ngoài.

Chúng có tên tiếng Anh giống nhau nhưng **khái niệm khác**.

### 13.2. Vì sao chỉ nói Monoid cho `T → T`?

Với các hàm khác kiểu:

```text
A → B → C
```

ta vẫn hợp thành và có identity riêng tại mỗi kiểu. Nhưng chúng **không cùng nằm trong một tập duy nhất đóng dưới mọi tổ hợp**, nên không thể gọi toàn bộ hệ hàm khác kiểu là một monoid theo nghĩa sơ đẳng. Cấu trúc tổng quát hơn được mô tả bằng **category**: các object là kiểu, morphism là hàm, có identity và luật kết hợp.

Bài học dùng hình thức monoid của các hàm `T → T` để minh họa việc gấp một danh sách bước biến đổi trong Java.

## 14. Tại sao monoid có ích cho pipeline động?

Giả sử người dùng có thể bật/tắt các bước xử lý chuỗi:

```text
strip
uppercase
replace spaces
add prefix
```

Số bước có thể là 0, 1 hoặc nhiều. Muốn ghép một danh sách phép biến đổi thành **một Function duy nhất**, ta cần:

- Một cách ghép hai hàm: `andThen`.
- Một điểm khởi đầu không thay đổi dữ liệu: `Function.identity()`.
- Sự độc lập với cách nhóm: luật kết hợp.

Đó chính là công việc của một **monoid fold**.

### 14.1. Luồng tư duy

```text
List<Function<T,T>>
        │
        ▼
  reduce(
      identity,
      andThen
  )
        │
        ▼
    Function<T,T>
        │
        ▼
     apply(value)
```

Một pipeline rỗng trả về identity. Không cần đặt `null` hoặc throw cho trường hợp “không có phép xử lý”.

## 15. Tạo pipeline bằng `reduce` trên một danh sách hàm

Ví dụ với danh sách có thứ tự:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.Function;

List<Function<String, String>> stages = List.of(
    String::strip,
    text -> text.toUpperCase(Locale.ROOT),
    text -> text.replace(" ", "_")
);

Function<String, String> pipeline =
    stages.stream().reduce(
        Function.identity(),
        (first, second) -> first.andThen(second)
    );

String output = pipeline.apply("  hello world  ");

// "HELLO_WORLD"
```

Vòng `reduce` không áp dụng ngay các stage lên chuỗi: nó **tạo một Function tổng hợp**. Sau đó `pipeline.apply(...)` mới chạy từng stage với dữ liệu thật.

### 15.1. Kiểu và thứ tự

Mỗi phần tử của `stages` có kiểu `Function<String,String>`. Phép ghép:

```text
combine(first, second) =
    first.andThen(second)
```

giữ thứ tự first → second. Đây là phép toán **kết hợp nhưng không giao hoán**. Nếu source là List có encounter order, việc giảm theo ordered reduction bảo toàn ý nghĩa thứ tự hàm trong pipeline.

### 15.2. Vì sao kết quả kiểu String → String?

Mỗi stage nhận String và trả String, nên hợp thành chúng vẫn có kiểu đó. Nếu một stage trả Integer, không thể cất nó vào `List<Function<String,String>>`; cần một chuỗi kiểu hóa từng bước hoặc một abstraction tổng quát hơn.

## 16. Pipeline rỗng là bài kiểm tra quan trọng nhất cho identity

```java
List<Function<String, String>> stages =
    List.of();

Function<String, String> pipeline =
    stages.stream().reduce(
        Function.identity(),
        Function::andThen
    );

String value = pipeline.apply("abc");

// "abc"
```

Vì danh sách rỗng, không có bước nào để nối. Kết quả đúng theo ý nghĩa “không áp dụng biến đổi nào” là:

```text
pipeline = identity
```

### 16.1. Các giải pháp thay thế kém rõ hơn

**Trả null:**

```java
return stages.isEmpty()
    ? null
    : compose(stages);
```

Caller phải kiểm tra null và có thể quên.

**Trả function ném lỗi:**

```java
return value -> {
    throw new IllegalStateException(
        "no stages"
    );
};
```

Điều đó chỉ đúng nếu nghiệp vụ thật sự cấm pipeline rỗng.

**Đặc biệt hóa bằng nhiều nhánh:**

```java
if (stages.size() == 0) ...
if (stages.size() == 1) ...
```

Không cần thiết nếu hợp đồng cho phép 0 bước. Identity giúp gộp các trường hợp thành một luật đơn giản.

### 16.2. “Không làm gì” là một hành vi có ích

Trong cấu hình ứng dụng:

- Chưa bật bộ chuẩn hóa nào.
- Không có plugin xử lý bổ sung.
- Không có bước chuyển đổi tương thích cần chạy.
- Một pipeline lọc bỏ mọi bước theo feature flag.

Identity cho phép mọi nhánh trả **cùng một kiểu Function**, giúp caller không phải biết pipeline có bao nhiêu bước.

## 17. Identity khác với một bước “đổi về giá trị mặc định”

```java
Function<String, String> id =
    Function.identity();

Function<String, String> emptyString =
    text -> "";
```

Đối với input `"abc"`:

```text
id("abc")          = "abc"
emptyString("abc") = ""
```

`emptyString` có thể là hàm hữu ích, nhưng **không phải identity** đối với phép hợp thành trên String.

Tương tự:

```java
Function<List<Integer>, List<Integer>> idList =
    Function.identity();

Function<List<Integer>, List<Integer>> emptyList =
    input -> List.of();
```

Một hàm trả List rỗng không phải identity nếu đầu vào có phần tử.

### 17.1. Identity không nhất thiết tạo bản sao

`Function.identity()` trả lại cùng object reference. Nếu đầu vào là mutable List, identity **không đóng băng** hay copy danh sách.

```java
List<String> source =
    new ArrayList<>(List.of("A"));

Function<List<String>, List<String>> id =
    Function.identity();

List<String> result = id.apply(source);

result == source; // true
```

Nếu nghiệp vụ cần snapshot, dùng `List.copyOf` như một **phép biến đổi có nghĩa riêng** — không gọi nó là identity về tham chiếu.

## 18. Kiểm thử tính kết hợp: so đầu ra, không so object Function

Hai lời gọi:

```java
Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));
```

có thể tạo hai instance function **khác nhau**. Java không yêu cầu:

```java
left.equals(right)
```

trả true. Mặc định lambda thường có equality dựa vào identity object chứ không dựa vào mọi output.

### 18.1. Kiểm thử ngoại diên trên một tập dữ liệu

```java
List<Integer> samples =
    List.of(-10, -1, 0, 1, 5, 20);

for (int value : samples) {
    assertEquals(
        left.apply(value),
        right.apply(value)
    );
}
```

Tập mẫu **không chứng minh** luật cho mọi input; nó kiểm tra implementation trên miền thử. Chứng minh toán học giải thích vì sao luật đúng cho các hàm thích hợp; test giúp phát hiện sai lầm khi chuyển sang API cụ thể.

### 18.2. Test bằng typed output

Nếu `f`, `g`, `h` có các kiểu khác nhau, cả hai phía phải có **cùng kiểu Function<A,D>`. So output tương ứng, không ép về raw `Function` rồi cast tùy tiện.

## 19. Kiểm thử identity ở cả hai phía

Cho một hàm `f : A → B`, cần hai test:

```text
id_B ∘ f ≡ f
f ∘ id_A ≡ f
```

Đây là ví dụ với `f : String → Integer`:

```java
Function<String, Integer> length =
    String::length;

Function<String, Integer> leftIdentity =
    length.andThen(Function.identity());

Function<String, Integer> rightIdentity =
    Function.<String>identity()
        .andThen(length);

List<String> samples =
    List.of("", "a", "Java");

for (String text : samples) {
    assertEquals(
        length.apply(text),
        leftIdentity.apply(text)
    );

    assertEquals(
        length.apply(text),
        rightIdentity.apply(text)
    );
}
```

### 19.1. Vì sao phải kiểm tra cả hai phía?

Với những phép toán tổng quát khác (ví dụ custom combiner), một giá trị có thể là **identity một phía** nhưng không phải identity phía kia. Thói quen kiểm tra cả hai phía giúp phát hiện lỗi khi tự xây abstraction.

### 19.2. Khi hàm có tác dụng phụ

Nếu `length` được thay bằng một function ghi log hoặc tăng counter, việc so **giá trị** có thể vẫn pass, nhưng chưa nói rõ **trace hiệu ứng**. Nếu hợp đồng yêu cầu log đúng một lần mỗi `apply`, cần test riêng. Đừng suy rằng chỉ kiểm tra `equals` của output là đủ cho mọi loại behavior.

## 20. Đọc hai cách nhóm dưới dạng cây

Cho:

```text
f : A → B
g : B → C
h : C → D
```

Cây nhóm trái:

```text
         andThen
         /     \
     andThen    h
      /   \
     f     g
```

Cây nhóm phải:

```text
         andThen
         /     \
        f      andThen
                /   \
               g     h
```

Cấu trúc **Function wrapper** khác, nhưng thứ tự gọi callback khi áp dụng vẫn là:

```text
input → f → g → h → output
```

### 20.1. Vì sao đổi cây có thể quan trọng ở runtime?

Mặc dù giá trị output giống nhau dưới các điều kiện luật, việc tạo cây wrapper khác có thể ảnh hưởng:

- Độ sâu call stack khi hợp thành rất nhiều bước.
- Thứ tự tạo và kiểm tra argument null của wrapper.
- Profiling, instrumentation hoặc stack trace khi có exception.
- Khả năng JIT inline và tối ưu cấp phát.
- Thời điểm tạo Function nếu dùng factory có tác dụng phụ.

Luật ngoại diên giúp **suy luận giá trị**. Nó không hứa hai object Function có cùng representation hoặc hiệu năng.

## 21. Luật kết hợp vẫn cần định nghĩa quan hệ tương đương

Có ít nhất bốn mức tương đương cần phân biệt:

| Mức | Ví dụ điều kiện | Khi nào cần |
| --- | --- | --- |
| Cùng giá trị | `left.apply(x).equals(right.apply(x))` | Pure transformations |
| Cùng lỗi | Cùng kiểu/mã lỗi với input sai | API validation |
| Cùng hiệu ứng | Cùng số lần ghi DB, thứ tự event | Workflow hiệu ứng |
| Cùng thời gian/tài nguyên | Cùng latency, allocation, close | Performance/SLA |

Khi nói **hai pipeline tương đương về nghĩa**, phải nêu đang bảo vệ những mức nào.

### 21.1. Khi có hàm thuần và toàn phần

Nếu `f`, `g`, `h` đều là những phép biến đổi thuần, xác định, tổng trên miền hợp lệ, **cùng kết quả** là tiêu chí trung tâm. Việc thay đổi dấu ngoặc composition không cần thay thứ tự callback để đạt kết quả đó.

### 21.2. Khi có exception

Nếu f ném exception, cả hai cách nhóm `andThen` (với cùng các Function hợp lệ) đều gọi f đầu tiên và không cần gọi g/h sau khi lỗi xảy ra. Nhưng **stack trace** hoặc wrapper bổ sung có thể khác. Nếu code quan sát exception message/identity hoặc thời điểm, phải kiểm tra contract cụ thể; không tự mở rộng định lý giá trị thành định lý về mọi chi tiết VM.

### 21.3. Khi có side effect

Nếu callback chỉ ghi một trace xác định và được thực thi theo cùng thứ tự f→g→h, hai cách nhóm có thể vẫn cho trace như nhau. Vì thế phát biểu “cứ có tác dụng phụ là associativity sai” là **quá đơn giản**.

Điều cần nói chính xác: **hiệu ứng không được bao hàm tự động bởi chứng minh ngoại diên**. Phải xem việc tạo wrapper, luồng điều khiển, retry, thread và tác dụng phụ thực tế trước khi tuyên bố một refactor tương đương ở mọi kênh quan sát.

## 22. Khi nào có thể thay đổi thứ tự hai hàm?

Mặc dù composition **không giao hoán nói chung**, có một số cặp hàm đặc biệt giao hoán trên miền đã định:

```java
Function<Integer, Integer> addTwo =
    n -> n + 2;

Function<Integer, Integer> addThree =
    n -> n + 3;
```

Nếu cộng không overflow, cả hai thứ tự đều trả `n + 5`.

Nhưng:

```java
Function<Integer, Integer> doubleIt =
    n -> n * 2;
```

`addTwo.andThen(doubleIt)` không tương đương `doubleIt.andThen(addTwo)` nói chung.

### 22.1. Giao hoán trên miền hẹp

Một cặp phép có thể trùng output **chỉ trên một tập input**. Ví dụ `removeSpaces` và `toUpperCase` có thể cùng kết quả với một tập chuỗi ASCII cụ thể nhưng không đủ để suy ra chúng giao hoán trên mọi Unicode/Locale/normalization policy.

### 22.2. Không đảo bước validation và parsing bừa bãi

```java
Function<String, Integer> parse =
    Integer::parseInt;
```

Nếu bước `strip` loại khoảng trắng trước `parse`:

```java
String::strip → Integer::parseInt
```

thì việc đưa parse lên trước không hợp lệ về kiểu nếu vẫn muốn strip String, và có thể đổi trường hợp input `" 12 "` từ thành công sang lỗi. **Kiểu dữ liệu và tiền điều kiện của hàm** giúp ngăn nhiều phép đổi thứ tự sai từ trước khi chạy test.

## 23. Các hàm từng phần: sự khác nhau giữa mô hình toán và Java

`String::length` ném `NullPointerException` khi nhận null. `Integer.parseInt` ném `NumberFormatException` với chuỗi sai. Vì vậy, chúng không phải **hàm toàn phần** trên mọi giá trị mà Java có thể truyền vào cùng kiểu reference.

```java
Function<String, Integer> parse =
    Integer::parseInt;
```

Ta có thể phát biểu miền:

```text
D = tập các chuỗi biểu diễn số nguyên int hợp lệ.
parse : D → int
```

Ở miền D, phép parse có thể được xem như phép biến đổi xác định.

### 23.1. Chuyên biệt hóa domain cho suy luận dễ hơn

Thay vì cho mọi String đi vào mọi bước, dùng một kiểu dữ liệu đã validate:

```java
record ValidIntText(String text) {
    ValidIntText {
        Objects.requireNonNull(text);

        if (!text.matches("[+-]?[0-9]+")) {
            throw new IllegalArgumentException(
                "invalid integer text"
            );
        }

        Integer.parseInt(text); // Bắt cả overflow.
    }
}
```

Sau khi xây `ValidIntText` thành công, phép `Integer.parseInt(value.text())` có miền hợp lệ theo invariant record. Đây là một ví dụ dùng **data modeling** để hỗ trợ luật hợp thành.

### 23.2. Không ép mọi lỗi thành giá trị mặc định

```java
Function<String, Integer> unsafe =
    text -> {
        try {
            return Integer.parseInt(text);
        } catch (Exception ignored) {
            return 0;
        }
    };
```

Đoạn này không chỉ “giúp hàm thành toàn phần”; nó thay **error semantics** thành `0`, mà `0` vốn có thể là dữ liệu hợp lệ. Khi muốn lỗi là dữ liệu, dùng `Result`/`Validation` có kiểu rõ hoặc công bố chính sách mặc định hợp lệ.

## 24. Tính đồng nhất có cứu một hàm không hợp lệ không?

Giả sử:

```java
Function<String, Integer> parse =
    Integer::parseInt;

Function<String, Integer> withId =
    Function.<String>identity()
        .andThen(parse);
```

Với `"abc"`, cả `parse.apply("abc")` và `withId.apply("abc")` đều thất bại do parse. Identity **không xác thực input** hoặc phục hồi lỗi. Nó đơn giản trả lại giá trị để bước sau xử lý theo logic của bước đó.

### 24.1. Identity trong `Optional` khác fallback

```java
Optional<String> maybe =
    Optional.empty();

Optional<String> unchanged =
    maybe.map(Function.identity());
```

`unchanged` vẫn empty. Không được hiểu identity là `orElse("default")`. Phép fallback là một **hành vi nghiệp vụ bổ sung**, không phải phần tử trung tính của composition.

## 25. Mẫu chống lỗi thứ tự: gắn tên cho các bước

Một pipeline nhiều bước dễ bị viết sai khi tất cả chỉ là các lambda vô danh:

```java
Function<String, String> pipeline =
    text -> ...
```

Nên trích những bước có tên:

```java
Function<String, String> stripOuterWhitespace =
    String::strip;

Function<String, String> uppercaseCode =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, String> addSkuPrefix =
    text -> "SKU:" + text;
```

Sau đó:

```java
Function<String, String> skuPipeline =
    stripOuterWhitespace
        .andThen(uppercaseCode)
        .andThen(addSkuPrefix);
```

Mỗi bước nên có mô tả **tiền điều kiện và hậu điều kiện**, ví dụ:

| Bước | Input | Output | Chính sách |
| --- | --- | --- | --- |
| Strip | String không null | String | Bỏ whitespace ở hai đầu |
| Uppercase | String không null | String | `Locale.ROOT` |
| Prefix | String không null | String | Thêm `SKU:` |
| Identity | String | Chính String đầu vào | Không làm gì |

Thay đổi grouping có thể làm code dễ đọc hơn mà vẫn giữ thứ tự. Đổi thứ tự các bước là một quyết định khác, cần kiểm tra miền và kết quả.

## 26. Function composition giúp tái sử dụng một chuỗi chuẩn

Giả sử một module dùng cùng ba bước chuẩn hóa:

```java
static Function<String, String> skuNormalizer() {
    Function<String, String> strip =
        String::strip;

    Function<String, String> upper =
        s -> s.toUpperCase(Locale.ROOT);

    Function<String, String> removeHyphens =
        s -> s.replace("-", "");

    return strip
        .andThen(upper)
        .andThen(removeHyphens);
}
```

Áp dụng:

```java
Function<String, String> normalize =
    skuNormalizer();

normalize.apply("  ab-12  "); // "AB12"
```

### 26.1. Hàm trả về hàm và luật hợp thành

`skuNormalizer` là một **function factory** không nhận tham số và trả một Function tổng hợp. Nếu muốn chuyên biệt hóa theo chính sách:

```java
static Function<String, String> skuNormalizer(
    boolean removeHyphens
) {
    Function<String, String> base =
        ((Function<String, String>) String::strip)
            .andThen(s ->
                s.toUpperCase(Locale.ROOT)
            );

    Function<String, String> optionalStep =
        removeHyphens
            ? s -> s.replace("-", "")
            : Function.identity();

    return base.andThen(optionalStep);
}
```

Hàm identity giúp giữ **cùng một cấu trúc hợp thành** ở cả hai nhánh:

```text
removeHyphens = true  → base → removeHyphens
removeHyphens = false → base → identity
```

Không cần trả null hoặc tạo một pipeline có kiểu khác.

### 26.2. Giới hạn của code mẫu

Các bước `strip`/`toUpperCase`/`replace` chấp nhận String không null. Nếu đầu vào có null hoặc dữ liệu Unicode đặc biệt, cần đặc tả và test phù hợp. Ví dụ này dành cho một kiểu mã nội bộ minh họa, không khẳng định mọi SKU thực tế có thể bỏ hyphen hoặc uppercase mà không mất ý nghĩa.

**Tiếp theo: áp dụng luật vào xây pipeline có cấu hình, xử lý lỗi có kiểu, kiểm thử luật và đánh giá tác dụng phụ.**

## 27. Xây dựng một pipeline có thể cấu hình từ danh sách bước

Một công cụ nội bộ cho phép chọn tùy ý các thao tác với mã sản phẩm:

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

static <T> Function<T, T> chain(
    List<Function<T, T>> stages
) {
    Objects.requireNonNull(stages, "stages");

    // Snapshot cấu trúc + từ chối bước null.
    List<Function<T, T>> snapshot =
        List.copyOf(stages);

    return snapshot.stream().reduce(
        Function.identity(),
        Function::andThen
    );
}
```

Dùng:

```java
List<Function<String, String>> steps = List.of(
    String::strip,
    s -> s.toUpperCase(Locale.ROOT),
    s -> s.replace("-", "")
);

Function<String, String> normalize = chain(steps);

normalize.apply("  ab-12  "); // "AB12"
```

### 27.1. Vì sao cần đồng thời hai luật?

- `Function.identity()` xử lý trường hợp không có bước, đóng vai trò **identity**.
- `Function::andThen` ghép các bước, dựa trên **associativity** để thay cách nhóm mà không đổi kết quả dữ liệu.
- `List` giữ **encounter order**: các bước chạy từ trái sang phải.
- `List.copyOf` tách cấu trúc chuỗi bước khỏi việc thêm/xóa/sắp lại List nguồn sau khi xây.

### 27.2. Snapshot List không tự làm mỗi bước thuần

Một `Function<T,T>` có thể capture object mutable hoặc làm I/O. `List.copyOf` chỉ giữ **các reference tới Function**, không đóng băng môi trường mà lambda capture. Muốn pipeline thuần, từng bước và dữ liệu đầu vào phải đáp ứng điều kiện đó.

### 27.3. Java generic invariance

`List<UnaryOperator<String>>` không gán trực tiếp vào `List<Function<String,String>>` vì generic List trong Java không covariant. Nếu dùng nhiều UnaryOperator, có thể thiết kế overload nhận wildcard phù hợp hoặc chuyển từng phần tử sang `Function<String,String>` với kiểu chính xác. Đừng bỏ generic bằng raw `List` để “cho biên dịch qua”.

## 28. Viết cùng phép gấp bằng vòng lặp để hiểu bản chất

Không cần dùng Stream để biểu diễn một fold:

```java
static <T> Function<T, T> chainLoop(
    List<Function<T, T>> stages
) {
    Objects.requireNonNull(stages, "stages");

    Function<T, T> result =
        Function.identity();

    for (Function<T, T> step : stages) {
        result = result.andThen(
            Objects.requireNonNull(step, "step")
        );
    }

    return result;
}
```

Vòng lặp bắt đầu từ identity:

```text
result0 = id

result1 = id ∘? step1
        = id.andThen(step1)

result2 = result1.andThen(step2)

result3 = result2.andThen(step3)

...
```

Đây là một **left fold**, gộp lần lượt từ trái. Biến `result` được gán lại **cục bộ trong builder** nhưng không làm thay giá trị caller: phương thức trả một Function mới. Mutability cục bộ được đóng gói phù hợp với tư duy functional core.

### 28.1. Hai cách làm không bắt buộc có cùng chi phí

`reduce` tạo Function tổng hợp bằng các wrapper. `chainLoop` cũng vậy. Với chuỗi vài bước thì đơn giản; với hàng chục nghìn bước, độ sâu wrapper có thể gây chi phí stack khi gọi. Cần xem mô hình tải thực tế thay vì giả định luật đại số bảo đảm hiệu năng.

### 28.2. Một biến thể thực thi bằng vòng lặp

```java
static <T> Function<T, T> chainIterative(
    List<Function<T, T>> stages
) {
    List<Function<T, T>> stable =
        List.copyOf(stages);

    return input -> {
        T value = input;

        for (Function<T, T> step : stable) {
            value = step.apply(value);
        }

        return value;
    };
}
```

Kết quả **giá trị** giống dạng fold composition nếu mọi bước thuần và tổng trên miền; ở runtime, biến thể này áp dụng các bước bằng vòng lặp thay vì gọi một cây wrapper lồng sâu. Nó giữ danh sách Function trong closure, thay đổi kiểu allocation/retention và đường stack.

## 29. Luật phân hoạch: chia danh sách bước rồi ghép lại

Cho danh sách bước theo thứ tự:

```text
steps = [f1, f2, f3, f4]
```

Cắt tại vị trí bất kỳ:

```text
left  = [f1, f2]
right = [f3, f4]
```

Với `chain` đã định nghĩa:

```text
chain(steps)
    ≡
chain(left).andThen(chain(right))
```

Đây là **luật phân hoạch** (*partition law*) của phép gấp trên monoid. Nếu left hoặc right rỗng, identity bảo đảm luật vẫn đúng.

### 29.1. Chứng minh bằng associativity

```text
chain([f1, f2, f3])
    = id ⋄ f1 ⋄ f2 ⋄ f3

chain([f1]).andThen(chain([f2,f3]))
    = (id ⋄ f1) ⋄ (id ⋄ f2 ⋄ f3)

    ≡ id ⋄ f1 ⋄ f2 ⋄ f3
```

Ký hiệu `⋄` ở đây là `andThen`, với các bước được áp dụng theo thứ tự. Dấu `≡` chỉ **tương đương kết quả khi áp dụng** dưới điều kiện luật, không yêu cầu cùng object Function.

### 29.2. Khi hữu ích?

- Chia cấu hình xử lý thành nhiều nhóm có tên.
- Gộp phần “normalize”, “classify”, “display” theo thứ tự.
- Viết property test cho pipeline builder.
- Chứng minh việc refactor nhóm module không đổi giá trị.
- Thêm một nhóm bước rỗng mà không tạo special-case.

## 30. Có thể dùng parallel reduction để ghép hàm không?

Về mặt kiểu và luật:

```java
Function<String, String> pipeline =
    stages.parallelStream().reduce(
        Function.identity(),
        Function::andThen
    );
```

Khi source có encounter order, phép gộp `andThen` kết hợp về kết quả với các hàm phù hợp, và Stream thực hiện ordered reduction đúng hợp đồng, việc **tạo Function tổng hợp** có thể bảo toàn thứ tự các bước trong chuỗi.

Nhưng có ba giới hạn quan trọng:

1. **Parallel ở đây xây chuỗi**, không có nghĩa một input được đưa qua các stage đồng thời. Một đầu ra của stage trước vẫn là đầu vào của stage sau.
2. `andThen` tạo wrapper có chi phí; song song hóa khâu xây pipeline ít bước thường **không có lợi**.
3. Nếu dùng `unordered()` hoặc tự gộp dựa vào thứ tự task hoàn thành, thứ tự bước có thể đổi. Composition không giao hoán; đổi thứ tự có thể đổi kết quả.

### 30.1. Đừng lấy tính kết hợp làm lý do bỏ thứ tự

Ghép chuỗi ký tự `"A" + "B"` là phép toán kết hợp nhưng không giao hoán; ghép hàm cũng vậy. Muốn bỏ encounter order an toàn, phải có luật mạnh hơn: **thứ tự các phép biến đổi không ảnh hưởng kết quả** trên miền đã công bố. Điều này hiếm khi đúng cho một pipeline chuẩn hóa nhiều giai đoạn.

## 31. Function composition khác với composition của các thao tác có ngữ cảnh

Một hàm thuần:

```text
parse : String → Integer
```

có thể dùng `Function.andThen` với:

```text
double : Integer → Integer
```

Nhưng một parser trả Optional:

```text
parseMaybe : String → Optional<Integer>
```

không thể được ghép trực tiếp với:

```text
halfIfEven : Integer → Optional<Integer>
```

bằng `parseMaybe.andThen(halfIfEven)`, vì đầu ra của parseMaybe là `Optional<Integer>`, trong khi halfIfEven cần **Integer**, không phải Optional<Integer>.

### 31.1. Hợp thành bằng `flatMap`

```java
Function<String, Optional<Integer>> parseMaybe =
    text -> {
        try {
            return Optional.of(
                Integer.parseInt(text)
            );
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    };

Function<Integer, Optional<Integer>> halfIfEven =
    n -> n % 2 == 0
        ? Optional.of(n / 2)
        : Optional.empty();

Function<String, Optional<Integer>> pipeline =
    text -> parseMaybe.apply(text)
        .flatMap(halfIfEven);
```

Nếu parse thất bại, Optional empty đi tiếp mà không gọi halfIfEven. Nếu parse thành công, bước sau dùng giá trị đã parse.

Đây là cách hợp thành hàm có dạng `A → F<B>` trong một ngữ cảnh có `flatMap`, đôi khi gọi là **Kleisli composition**. Nó liên hệ tới Monad, nhưng **không phải cùng phép toán** với `Function.andThen` thông thường.

## 32. Một helper cho Optional Kleisli composition

Có thể đóng gói cách nối:

```java
static <A, B, C> Function<A, Optional<C>>
andThenOptional(
    Function<A, Optional<B>> first,
    Function<B, Optional<C>> second
) {
    Objects.requireNonNull(first, "first");
    Objects.requireNonNull(second, "second");

    return input -> first.apply(input)
        .flatMap(second);
}
```

Dùng:

```java
Function<String, Optional<Integer>> composed =
    andThenOptional(
        parseMaybe,
        halfIfEven
    );
```

Ở đây:

```text
first : A → Optional<B>
second: B → Optional<C>
result: A → Optional<C>
```

### 32.1. Identity cho cách hợp thành mới là gì?

```text
pure : A → Optional<A>
pure(a) = Optional.of(a)
```

với A không null. Đây là **Kleisli identity** theo ngữ cảnh Optional, khác kiểu trực tiếp `id_A : A → A`.

### 32.2. Associativity vẫn có, nhưng là luật khác

Ba hàm có ngữ cảnh được nối thông qua `flatMap` theo luật Monad:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Những luật này dựa vào semantics của Optional/Monad và tiền điều kiện callback thích hợp. **Không dùng `Function.identity()` làm identity có kiểu A → Optional<A>**, vì nó trả A chứ không trả Optional<A>.

## 33. Luật Functor: `map(identity)` cũng có vai trò đồng nhất

Với `Optional<A>`:

```java
Optional<String> maybe =
    Optional.of("Java");

Optional<String> unchanged =
    maybe.map(Function.identity());

assert unchanged.equals(maybe);
```

Đây là luật Functor identity:

```text
fa.map(id) = fa
```

Luật Functor composition:

```text
fa.map(f).map(g)
    =
fa.map(f.andThen(g))
```

với những hàm thuần, thích hợp về kiểu và non-null theo hợp đồng muốn so sánh.

### 33.1. Hai cấp identity

- `id_A` là identity của **phép hợp thành hàm**.
- `map(id_A)` là phép biến đổi identity được **nâng lên ngữ cảnh Optional**.

Ví dụ `Optional.empty()` cũng phải giữ nguyên theo luật:

```java
Optional<String> none = Optional.empty();

assert none.map(Function.identity())
    .equals(Optional.empty());
```

Không suy rằng Optional map với một function identity sẽ tự tạo giá trị trong Optional rỗng.

## 34. Composition với Result: lỗi phải giữ thông tin

Một kiểu Result có thể mô hình hóa:

```text
Result<SuccessValue, Error>
    = Ok(SuccessValue) | Err(Error)
```

Một phép biến đổi an toàn:

```text
parse : String → Result<Int, ParseError>
check : Int → Result<ValidInt, ValidationError>
```

Để nối hai bước, cần thống nhất kiểu lỗi hoặc dùng một sum type bao gồm nhiều loại lỗi. Sau đó, phép `flatMap/andThen` trên Result quyết định:

- Nhánh Ok → gọi bước sau với giá trị.
- Nhánh Err → giữ lỗi; không giả tạo giá trị mặc định.
- Nếu bước sau trả Err → trả lỗi đó theo kiểu đã định.

### 34.1. Vì sao điều này liên quan tới bài?

Mục tiêu không phải chứng minh lại toàn bộ Monad, mà là **không dùng sai identity**. `Function.identity()` chỉ trung tính với phép hợp thành các hàm thuần thông thường. Khi đầu ra là ngữ cảnh lỗi, phần tử trung tính của phép hợp thành có ngữ cảnh phải **đóng giá trị thành một kết quả thành công**.

### 34.2. Không xóa lỗi để ghép cho tiện

```java
// Không nên mặc định:
int parsed = parseMaybe.apply(text).orElse(0);
```

Nếu 0 là giá trị hợp lệ, parser thất bại sẽ bị coi như thành công. Đây là **thay đổi hợp đồng lỗi**, không phải áp dụng luật đồng nhất.

## 35. Hàm identity trong một pipeline xử lý trạng thái

Một mô hình FP thường mô tả cập nhật state bất biến bằng:

```text
update : State → State
```

Giả sử:

```java
record Counter(int value) {}

Function<Counter, Counter> increment =
    state -> new Counter(
        Math.addExact(state.value(), 1)
    );

Function<Counter, Counter> doubleIt =
    state -> new Counter(
        Math.multiplyExact(state.value(), 2)
    );
```

Tạo pipeline:

```java
Function<Counter, Counter> update =
    increment.andThen(doubleIt);

Counter result = update.apply(new Counter(3));

// Counter(8)
```

Chỉ đổi dấu ngoặc của ba cập nhật, không đổi thứ tự, sẽ giữ kết quả với các tiền điều kiện thích hợp.

### 35.1. Pipeline không có bước cập nhật

```java
Function<Counter, Counter> noChange =
    Function.identity();
```

`noChange.apply(state)` trả chính `state`. Vì `Counter` là record chỉ chứa primitive, không có mutable data được lộ, dùng lại object này an toàn theo phạm vi bài.

### 35.2. Identity không tự cung cấp undo

Muốn đảo ngược một chuỗi cập nhật cần hàm nghịch đảo thích hợp; không phải mọi hàm State → State có nghịch đảo. Ví dụ `state -> new Counter(0)` làm mất thông tin trạng thái ban đầu, không thể phục hồi chỉ nhờ identity.

## 36. Idempotency và invertibility khác identity

Một hàm `f` có tính **idempotent** nếu:

```text
f ∘ f = f
```

Ví dụ:

```java
Function<String, String> strip =
    String::strip;

strip.andThen(strip).apply("  A  ");
// "A", giống strip một lần.
```

`strip` là idempotent theo ngữ nghĩa cụ thể của nó, nhưng **không phải identity** vì nó có thể thay input.

Một hàm `f` khả nghịch trên miền thích hợp nếu có `g`:

```text
g ∘ f = id
f ∘ g = id
```

Ví dụ phép dịch cộng 3 và trừ 3 trên **số nguyên toán học** là nghịch đảo. Với Java `Math.addExact`, cần quan tâm miền overflow và exception; không tuyên bố nghịch đảo toàn phần trên mọi int.

### 36.1. Vì sao cần phân biệt?

Tính kết hợp **không kéo theo** idempotency hay invertibility. Một phép pipeline có thể hợp thành an toàn, nhưng chạy lặp lại cùng bước sẽ làm thay đổi dữ liệu. Đừng suy rằng “hàm thuần” đồng nghĩa “chạy hai lần như một lần”.

## 37. Hiệu ứng phụ: identity không được đánh tráo thành thao tác quan sát

Một hàm diagnostic:

```java
Function<String, String> traced = value -> {
    System.out.println("seen: " + value);
    return value;
};
```

Theo **giá trị đầu ra**, `traced.apply(x) = x`. Nhưng theo **side effect**, nó không phải identity thuần: nó in một dòng. Khi đưa vào pipeline, ta đã thay trace và chi phí.

### 37.1. Hai quan hệ khác nhau

```text
value-equivalent:
    traced(x) == x (theo giá trị)

effect-equivalent:
    traced không tương đương id
    vì tạo sự kiện ghi ra console
```

Do đó, nếu thiết kế của hệ thống xem log, audit, file write hoặc metrics là hành vi quan sát cần bảo toàn, `traced` **không phải phần tử trung tính thực sự** trong phép hợp thành những chương trình effectful.

### 37.2. `peek` không phải hàm đồng nhất đáng tin để audit

```java
stream.peek(value -> audit(value)).count();
```

Stream có thể tối ưu `count` mà không duyệt từng phần tử khi biết kích thước, khiến `peek` không chạy. Việc trả cùng giá trị phần tử của `peek` không biến callback audit thành một hiệu ứng bắt buộc. Hãy ghi audit tại boundary nghiệp vụ có contract rõ.

## 38. Tính kết hợp không cho phép chạy các stage độc lập trên cùng input

Xét:

```text
f : A → B
g : B → C
h : C → D
```

Pipeline cần **g(f(input))**, nên g phụ thuộc vào đầu ra của f; h phụ thuộc đầu ra g.

Ngay cả khi composition có tính kết hợp, không thể nói:

```text
run f(input), g(input), h(input) in parallel
```

vì kiểu đầu vào của g/h khác và quan hệ phụ thuộc không cho phép.

### 38.1. Parallelize theo nhiều input có thể hợp lý

Với một hàm thuần `pipeline : A → D`:

```java
List<D> outputs = inputs.parallelStream()
    .map(pipeline)
    .toList();
```

đây là **song song hóa giữa các input độc lập**, không phải chạy các stage trong một input đồng thời.

Cần thêm điều kiện: input/closure ổn định, callback stateless/non-interfering, nguồn có order nếu kết quả cần order, workload đủ lớn, và lỗi theo chính sách.

## 39. Chương trình Java 17 hoàn chỉnh: hai cách nhóm, một kết quả

Đây là một ví dụ có **kiểu đầu vào/đầu ra khác nhau ở mỗi bước**, làm rõ tính kết hợp không chỉ dành cho `String → String`.

Đặt toàn bộ mã sau vào `CompositionLawDemo.java` trong dự án Java 17 riêng:

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class CompositionLawDemo {
    private CompositionLawDemo() {}

    public record RawProduct(
        String rawSku,
        long priceCents
    ) {
        public RawProduct {
            Objects.requireNonNull(rawSku, "rawSku");

            if (priceCents < 0) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Product(
        String sku,
        long priceCents
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "empty normalized SKU"
                );
            }
        }
    }

    public record Card(
        String sku,
        int length,
        long priceCents
    ) {}

    public static Product normalize(
        RawProduct input
    ) {
        Objects.requireNonNull(input, "input");

        String sku = input.rawSku()
            .strip()
            .toUpperCase(Locale.ROOT)
            .replace("-", "");

        return new Product(
            sku,
            input.priceCents()
        );
    }

    public static Card measure(Product product) {
        Objects.requireNonNull(product, "product");

        return new Card(
            product.sku(),
            product.sku().length(),
            product.priceCents()
        );
    }

    public static String render(Card card) {
        Objects.requireNonNull(card, "card");

        return "SKU=" + card.sku()
            + ";LENGTH=" + card.length()
            + ";CENTS=" + card.priceCents();
    }

    public static Function<RawProduct, String>
    groupedLeft() {
        Function<RawProduct, Product> f =
            CompositionLawDemo::normalize;

        Function<Product, Card> g =
            CompositionLawDemo::measure;

        Function<Card, String> h =
            CompositionLawDemo::render;

        return f.andThen(g).andThen(h);
    }

    public static Function<RawProduct, String>
    groupedRight() {
        Function<RawProduct, Product> f =
            CompositionLawDemo::normalize;

        Function<Product, Card> g =
            CompositionLawDemo::measure;

        Function<Card, String> h =
            CompositionLawDemo::render;

        return f.andThen(g.andThen(h));
    }

    public static Function<RawProduct, String>
    withIdentity() {
        Function<RawProduct, RawProduct> before =
            Function.identity();

        Function<String, String> after =
            Function.identity();

        return before
            .andThen(groupedLeft())
            .andThen(after);
    }

    public static Function<String, String> chain(
        List<Function<String, String>> stages
    ) {
        List<Function<String, String>> stable =
            List.copyOf(stages);

        return stable.stream().reduce(
            Function.identity(),
            Function::andThen
        );
    }

    public static void main(String[] args) {
        RawProduct input =
            new RawProduct("  ab-12  ", 1_500L);

        String expected =
            "SKU=AB12;LENGTH=4;CENTS=1500";

        String left = groupedLeft().apply(input);
        String right = groupedRight().apply(input);
        String withId = withIdentity().apply(input);

        if (!expected.equals(left)
            || !expected.equals(right)
            || !expected.equals(withId)) {
            throw new AssertionError(
                "composition law failed"
            );
        }

        if (!chain(List.of())
            .apply("unchanged")
            .equals("unchanged")) {
            throw new AssertionError(
                "identity for empty pipeline failed"
            );
        }

        System.out.println(left);
    }
}
```

Output:

```text
SKU=AB12;LENGTH=4;CENTS=1500
```

### 39.1. Những kiểu qua từng chặng

```text
RawProduct
    │ normalize
    ▼
Product
    │ measure
    ▼
Card
    │ render
    ▼
String
```

`groupedLeft` và `groupedRight` có **cùng kiểu Function<RawProduct,String>` và cho cùng giá trị khi gọi trên dữ liệu hợp lệ. Chúng chỉ khác cây wrapper.

### 39.2. Trường hợp lỗi có kiểm soát

`new RawProduct(null,1500)` ném lỗi ở constructor. `new RawProduct("  ",1500)` vượt qua constructor nhưng bị từ chối ở `normalize` vì SKU đã chuẩn hóa thành rỗng. Cả hai cách nhóm đều đi qua cùng chuỗi kiểm tra khi được áp dụng trong điều kiện thông thường.

### 39.3. Vai trò của `Card`

`Card` là một record giá trị trung gian để chứng minh rằng composition giữ kiểu đi từ A sang D, không đòi mọi stage là `T → T`. Chỉ builder `chain` trong bài sử dụng tập các bước **cùng kiểu** để có monoid fold.

## 40. JUnit 5: kiểm tra associativity trên nhiều input

Giả định `CompositionLawDemo` nằm trong source tree của một dự án có JUnit Jupiter 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class CompositionLawDemoTest {

    @Test
    void groupingDoesNotChangeProductOutput() {
        var samples = List.of(
            new CompositionLawDemo.RawProduct(
                "ab-12", 1_500L
            ),
            new CompositionLawDemo.RawProduct(
                "  xy-9  ", 0L
            ),
            new CompositionLawDemo.RawProduct(
                "LongSku", 999L
            )
        );

        var left = CompositionLawDemo.groupedLeft();
        var right = CompositionLawDemo.groupedRight();

        for (var input : samples) {
            assertEquals(
                left.apply(input),
                right.apply(input)
            );
        }
    }

    @Test
    void bothIdentitySidesPreserveBehavior() {
        var input = new CompositionLawDemo.RawProduct(
            "  ab-12  ", 1_500L
        );

        assertEquals(
            CompositionLawDemo.groupedLeft()
                .apply(input),
            CompositionLawDemo.withIdentity()
                .apply(input)
        );
    }

    @Test
    void handCheckedOracleMatchesImplementation() {
        var input = new CompositionLawDemo.RawProduct(
            "  ab-12  ", 1_500L
        );

        assertEquals(
            "SKU=AB12;LENGTH=4;CENTS=1500",
            CompositionLawDemo.groupedLeft()
                .apply(input)
        );
    }
}
```

### 40.1. Vì sao test còn cần expected tính tay?

Nếu `groupedLeft` và `groupedRight` cùng mắc một lỗi trong `normalize`, test so hai phiên bản vẫn có thể pass. Test expected độc lập giúp bắt lỗi chung đó.

### 40.2. Tránh test identity của Function instance

Không assert `assertSame(groupedLeft(), groupedRight())`. Hai lời gọi có thể tạo những object lambda khác nhau dù hành vi giống nhau. **Luật nói về kết quả thực thi, không phải equality của instance callback.**

## 41. JUnit 5: thử pipeline rỗng và luật phân hoạch

Thêm các test:

```java
@Test
void emptyPipelineIsIdentity() {
    var empty = CompositionLawDemo.chain(
        List.of()
    );

    assertEquals("A", empty.apply("A"));
    assertEquals("", empty.apply(""));
}

@Test
void splittingStagesDoesNotChangeResult() {
    List<Function<String, String>> stages = List.of(
        String::strip,
        s -> s.toUpperCase(Locale.ROOT),
        s -> s.replace("-", ""),
        s -> "SKU:" + s
    );

    var full = CompositionLawDemo.chain(stages);

    for (int split = 0; split <= stages.size();
         split++) {

        var left = CompositionLawDemo.chain(
            stages.subList(0, split)
        );

        var right = CompositionLawDemo.chain(
            stages.subList(split, stages.size())
        );

        var combined = left.andThen(right);

        assertEquals(
            full.apply("  ab-12  "),
            combined.apply("  ab-12  ")
        );
    }
}
```

Các import cần có cho snippet này nếu dùng class test riêng:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
```

### 41.1. Kiểm tra vị trí cắt 0 và n

- `split = 0`: left rỗng → identity, right là toàn pipeline.
- `split = n`: left là toàn pipeline, right rỗng → identity.

Hai trường hợp này **đặc biệt quan trọng** để test identity hai phía.

### 41.2. Kiểm tra vị trí cắt giữa

Với `split = 1,2,3`, test kiểm tra luật kết hợp khi một pipeline được chia thành nhóm con, rồi ghép lại. Đó là một **metamorphic test** cho builder.

## 42. Property-based testing: thử luật với nhiều đầu vào

Những ví dụ cố định là bước đầu. Một test theo thuộc tính có thể sinh:

- Chuỗi rỗng.
- Chuỗi có leading/trailing whitespace.
- Chuỗi Unicode và nhiều loại khoảng trắng.
- Chuỗi có/không có ký tự `-`.
- Chuỗi đã chuẩn hóa sẵn.
- Chuỗi rất dài.
- Danh sách stage rỗng, một, nhiều.
- Nhiều vị trí cắt pipeline.

Các thuộc tính:

```text
identityBefore(x) = f(x)

identityAfter(x) = f(x)

groupLeft(x) = groupRight(x)

chain(steps).apply(x)
    =
chain(prefix).andThen(chain(suffix)).apply(x)
```

### 42.1. Chọn generator không phá miền một cách mơ hồ

Nếu một step chỉ chấp nhận mã sản phẩm không rỗng, generator có thể:

- Sinh **input hợp lệ** để kiểm luật về output.
- Sinh **input không hợp lệ** để kiểm luật về exception/error contract.
- Phân biệt hai loại kết quả trong oracle.

Không nuốt exception của mọi input rồi cho rằng luật pass; nó có thể che một đường lỗi mà nhóm khác đánh giá khác nhau.

### 42.2. Shrinking

Khi tìm thấy một phản ví dụ dài 200 ký tự, property-based framework có thể giảm về chuỗi nhỏ nhất vẫn lỗi, chẳng hạn `" - "`. Một phản ví dụ nhỏ giúp tìm chỗ luật bị phá do mã hóa, chính sách trống hoặc thứ tự biến đổi.

### 42.3. Test nhiều lần không phải chứng minh toán học

Một bộ random 10.000 trường hợp pass là bằng chứng thực nghiệm tốt cho implementation, nhưng **không thay thế** chứng minh tính kết hợp từ định nghĩa function composition.

## 43. Một bảng luật cần nhớ trước khi refactor

| Biến đổi dự định | Luật/hợp đồng cần |
| --- | --- |
| Đổi nhóm `(f→g)→h` thành `f→(g→h)` | Associativity |
| Thêm một bước không đổi input | Identity hai phía |
| Xóa một bước thực sự identity | Identity theo giá trị và effect contract |
| Ghép danh sách stage bằng `reduce` | Identity + associativity + order |
| Chia pipeline thành hai nhóm | Partition law |
| Đảo `f` và `g` | Commutativity riêng của cặp trên miền xác định |
| Chạy cùng pipeline trên nhiều input song song | Callback stateless, nguồn ổn định, effect/order contract |
| Thay `map(f).map(g)` bằng `map(f.andThen(g))` | Functor composition + tiền điều kiện |
| Nối `A → Optional<B>` và `B → Optional<C>` | Kleisli/Monad laws, không phải plain `andThen` |
| Đổi `String::strip` sang identity | Chỉ đúng nếu mọi input đã strip theo hợp đồng |
| Đổi cách materialize intermediate results | Kiểm tra laziness, exceptions, memory và resource |

### 43.1. Một lưu ý về “xóa bước identity”

Một step như `x -> x` trả nguyên input nhưng vẫn có thể gây hiệu ứng quan sát phụ:

```java
x -> {
    metrics.increment();
    return x;
}
```

Không thể xóa bước này nếu metrics là hành vi bắt buộc. **Identity theo dữ liệu** không đồng nghĩa **identity của mọi effect**.

## 44. Sai lầm thường gặp khi học tính kết hợp và identity

### 44.1. Nhầm `compose` với `andThen`

`f.compose(g)` chạy g trước; `f.andThen(g)` chạy f trước. Đọc thứ tự bằng cách thay một input cụ thể vào biểu thức.

### 44.2. Xem associativity là commutativity

Đổi dấu ngoặc không phải đảo hàm. Phép nhân đôi và cộng 3 cho phản ví dụ đơn giản.

### 44.3. So hai lambda bằng `equals`

Java không có luật so equality mọi function instance theo tất cả đầu vào. Test output theo miền.

### 44.4. Cho rằng identity phải tạo copy

`Function.identity()` trả cùng đối tượng đầu vào. Copy/snapshot là phép biến đổi riêng.

### 44.5. Dùng constant function làm identity

`x -> ""` không phải identity của String → String. Nó xóa thông tin.

### 44.6. Dùng `null` cho pipeline rỗng

Nếu 0 bước có nghĩa “giữ nguyên”, dùng identity, không đẩy trách nhiệm null check cho caller.

### 44.7. Dùng `Function.identity()` cho Kleisli composition

Sai kiểu: identity của `A → Optional<A>` là `Optional::of` (trên miền non-null), không phải `A → A`.

### 44.8. Nhầm cú pháp fold với bảo đảm song song

Phép `andThen` có luật kết hợp về giá trị nhưng **không giao hoán**. Không được bỏ thứ tự stage khi xây parallel pipeline.

### 44.9. Dùng hàm mutable và mong luật toán học bảo đảm kết quả ổn định

Closure giữ List/AtomicInteger hay đọc clock có thể phụ thuộc trạng thái ngoài. Phải mô tả effect/timing.

### 44.10. Xem phép compose là eager calculation

Tạo `f.andThen(g)` chưa gọi f/g trên một input. Chỉ khi `apply` mới đánh giá chuỗi callback.

### 44.11. Thay `map(f).map(g)` bằng một collector bất kỳ

Functor composition nói về phép `map` và luật của context, không tự hợp thức hóa mọi phép thu thập, sắp xếp hoặc dừng sớm.

### 44.12. Ép các kiểu khác nhau thành `Function<Object,Object>`

Raw cast dễ che lỗi thứ tự kiểu, tạo `ClassCastException` ở runtime. Giữ generic typed pipeline khi có thể.

### 44.13. Quên exception policy

Một hàm parse có thể ném. Thay thành default `0` để pipeline “chạy hết” là thay error semantics, không phải áp dụng identity.

### 44.14. Xem identity như “không tốn CPU”

Ngay cả hàm identity trong một cây wrapper cũng có overhead lời gọi tùy JVM/JIT. Identity là **phép trung tính về nghĩa**, không phải bảo đảm miễn phí về hiệu năng.

### 44.15. Tạo chuỗi nested functions quá dài

Hàng nghìn wrapper có thể tốn stack khi áp dụng. Dạng iterative có thể dễ quản lý hơn khi stage count lớn, nhưng cần kiểm thử mức tương đương.

### 44.16. Đổi thứ tự chỉ vì cùng kiểu `T → T`

Cùng kiểu không có nghĩa hai hàm giao hoán. `toUpperCase` và `replace`, `discount` và `tax` có thể khác kết quả theo thứ tự.

## 45. Khi nào dùng `Function.identity()` trong ứng dụng thật?

Những trường hợp hợp lý:

- **Default mapper:** nếu không có quy tắc biến đổi, giữ nguyên giá trị.
- **Optional preprocessing stage:** feature flag tắt → identity.
- **Dynamic pipeline:** 0 bước → identity.
- **API composition:** cần trả cùng kiểu `Function<T,T>` ở mọi nhánh.
- **Luật kiểm thử:** identity hai phía cho builder/hàm tổng hợp.
- **Bản ghi trạng thái bất biến:** không có thay đổi → giữ nguyên object.
- **Chọn handler mặc định:** khi handler thực sự không làm gì và không có effect bắt buộc.

### 45.1. Khi không nên dùng

- Đầu vào cần validate bắt buộc, không được tự bỏ qua bằng identity.
- Phép biến đổi có tác dụng phụ nghiệp vụ mà bỏ qua sẽ vi phạm contract.
- Cần copy dữ liệu để tránh aliasing.
- Đầu vào thiếu giá trị cần fallback có chính sách.
- Một bước có thể phát sinh lỗi mà caller phải biết.

Identity là một **công cụ diễn đạt no-op hợp lệ**, không phải cách né mọi logic chưa được viết.

## 46. Quy trình chứng minh một refactor theo luật

Một quy trình ngắn:

1. **Viết kiểu** của từng bước, ví dụ `A→B`, `B→C`, `C→D`.
2. **Viết thứ tự thực thi** trên một đầu vào giả định.
3. **Chỉ rõ thay đổi:** nhóm lại, chèn identity, đổi thứ tự hay đổi thời điểm đánh giá?
4. **Chọn luật phù hợp:** associativity, identity, commutativity riêng hoặc law của Functor/Monad.
5. **Xác định miền:** null, overflow, exception, dữ liệu mutable, resource.
6. **Xác định mức tương đương:** chỉ output hay cả error/effect/order?
7. **Tính expected độc lập** cho ít nhất một input.
8. **Viết test luật** cho nhiều đầu vào và các vị trí cắt.
9. **Kiểm tra ranh giới hiệu ứng** nếu pipeline chạm DB/log/network.
10. **Đo hiệu năng nếu cần**, không biến luật giá trị thành kết luận performance.

```text
Typed stages
     │
     ▼
State intended change
     │
     ▼
Identify applicable law
     │
     ▼
Check preconditions & observations
     │
     ▼
Proof sketch + concrete counterexamples
     │
     ▼
JUnit / property tests
     │
     ▼
Refactor with evidence
```

### 46.1. Tại sao phản ví dụ quan trọng?

Một phép đổi thật ra **đảo thứ tự** có thể pass với một input đặc biệt. Dùng ví dụ cộng 3 và nhân đôi trên 5 sẽ bắt sai ngay. Một phép đổi “thay default” có thể pass với chuỗi rỗng nhưng sai với chuỗi có dữ liệu. Test nên chọn input phân biệt được những giả thuyết cạnh tranh.

## 47. Bài tập thực hành: tính kết hợp và identity

### Bài 1 — Chứng minh bằng biểu thức

Cho `f : A→B`, `g : B→C`, `h : C→D`. Viết đầy đủ hai vế `((h∘g)∘f)(a)` và `(h∘(g∘f))(a)`. Kết luận.

### Bài 2 — Dịch sang Java

Viết lại `h∘g∘f` bằng `andThen` và `compose`. Không đảo thứ tự.

### Bài 3 — Bắt lỗi đọc thứ tự

Cho `f(x)=x+3`, `g(x)=2x`. Tính `f.andThen(g)` và `g.andThen(f)` trên 5. Vì sao hai giá trị khác?

### Bài 4 — Identity phía trái

Với `Function<String,Integer> length`, viết `length.andThen(Function.identity())` và kiểm tra output.

### Bài 5 — Identity phía phải

Với cùng `length`, viết `Function.<String>identity().andThen(length)`. So kết quả trên chuỗi rỗng và chuỗi có ký tự.

### Bài 6 — Generic identity

Giải thích vì sao `Function.<String>identity()` và `Function.<Integer>identity()` là hai phép identity có kiểu khác. Không dùng raw type.

### Bài 7 — Pipeline rỗng

Viết `chain` nhận `List<Function<String,String>>`. Test `chain(List.of()).apply("A")` bằng `"A"`.

### Bài 8 — Pipeline một bước

Cho `steps=[String::strip]`, kiểm tra `chain(steps).apply(" A ")`. Giải thích vai trò của identity khi chỉ có một bước.

### Bài 9 — Pipeline bốn bước

Ghép `strip`, `uppercase`, `removeHyphen` và `prefix`. Tính output bằng tay trước khi chạy code.

### Bài 10 — Luật phân hoạch

Cắt một danh sách 4 bước tại mọi vị trí 0..4. Kiểm tra `chain(all)` bằng `chain(left).andThen(chain(right))` trên nhiều chuỗi.

### Bài 11 — Monoid Endo

Chứng minh closure, associativity và identity cho các hàm `String→String`. Giải thích vì sao có thể fold một List cùng kiểu.

### Bài 12 — Heterogeneous functions

Cho `String→Integer→Boolean→String`. Viết pipeline hợp lệ mà không dùng raw Function.

### Bài 13 — Optional

Viết `parseMaybe : String→Optional<Integer>` và `halfIfEven : Integer→Optional<Integer>`. Kết hợp bằng `flatMap`, giải thích vì sao plain `andThen` không khớp kiểu.

### Bài 14 — Kleisli identity

Viết `x -> Optional.of(x)` cho kiểu String không null và giải thích sự khác biệt với `Function.identity()`.

### Bài 15 — Functor identity

Dùng `Optional.of("Java")` và `Optional.empty()` để kiểm tra `map(identity)` không thay cấu trúc kết quả.

### Bài 16 — Functional update

Tạo `Function<Counter,Counter>` tăng 1, nhân đôi. Test hai cách nhóm ba bước và trường hợp không có bước với identity.

### Bài 17 — Luật với exception

Dùng `Integer.parseInt` và `Function.identity` trên input `"abc"`. Ghi lại exception theo hợp đồng và giải thích vì sao identity không cứu lỗi parse.

### Bài 18 — Hiệu ứng quan sát

Tạo `x -> { counter.incrementAndGet(); return x; }`. Chứng minh nó identity về giá trị nhưng không identity về trace; không đặt vào phần lõi được giả định thuần.

### Bài 19 — Performance

Xây một pipeline gồm 10.000 bước nhỏ. So việc áp dụng cây Function lồng nhau với một Function duyệt danh sách stage bằng vòng lặp. Nêu rủi ro stack/allocation; không kết luận trước khi đo.

### Bài 20 — Viết báo cáo refactor

Lấy một pipeline thực tế, ghi các kiểu, thứ tự thực thi, phép đổi dự định, luật dùng, tiền điều kiện, input phản ví dụ, test và kết quả. Phân biệt refactor bảo toàn output với thay đổi hành vi có chủ đích.

## 48. Câu hỏi tự đánh giá

1. Function composition là gì?
2. `(g∘f)(x)` được đánh giá theo thứ tự nào?
3. Khi nào `g∘f` có kiểu hợp lệ?
4. Luật kết hợp của composition phát biểu chính xác ra sao?
5. Vì sao hai phía của luật kết hợp cùng trả `h(g(f(x)))`?
6. Tính kết hợp khác tính giao hoán thế nào?
7. Có phải composition giao hoán không? Cho phản ví dụ.
8. `f.andThen(g)` thực hiện hàm nào trước?
9. `f.compose(g)` thực hiện hàm nào trước?
10. Biểu thức nào của `compose` tương đương `f.andThen(g).andThen(h)`?
11. Hàm đồng nhất `id_A` có kiểu và giá trị trả ra như thế nào?
12. Luật identity phía trái của `f : A→B` cần identity trên kiểu nào?
13. Luật identity phía phải cần identity trên kiểu nào?
14. Vì sao identity trả cùng object reference chứ không deep-copy?
15. `Function.identity()` có cần bảo đảm trả cùng function instance mỗi lần không?
16. Vì sao không thể so hai function bằng `equals` để chứng minh luật?
17. Extensional equality là gì?
18. Tại sao kiểm thử trên 10 input không phải chứng minh cho mọi input?
19. Ba tính chất của monoid là gì?
20. Endomorphism trên T nghĩa là gì?
21. Vì sao các hàm `T→T` đóng dưới phép hợp thành?
22. Vì sao List các hàm khác kiểu không thể reduce bằng một phép `andThen` đồng nhất đơn giản?
23. Identity giúp trường hợp List stage rỗng như thế nào?
24. Tại sao một function trả hằng `""` không phải identity trên String?
25. Có thể dùng `List.copyOf` để đóng băng closure chứa mutable object không?
26. `List.copyOf` bảo vệ những gì và không bảo vệ những gì?
27. Luật phân hoạch của pipeline có dạng nào?
28. Vì sao phép cắt tại 0 và n kiểm tra identity hai phía?
29. Vì sao `andThen` kết hợp nhưng không giao hoán?
30. Có thể dùng parallel reduction để xây pipeline mà bỏ encounter order không?
31. Parallelize xây hàm có tự làm mỗi stage chạy đồng thời trên cùng input không?
32. `Optional.map(identity)` thể hiện luật gì?
33. Tại sao `Function.identity()` không phải Kleisli identity?
34. Kleisli composition của Optional sử dụng phương thức nào?
35. Hàm Result khi gặp Err thường xử lý continuation thế nào?
36. Tại sao fallback `0` có thể làm mất thông tin parse lỗi?
37. Khi hàm ném exception, cần xét những mức tương đương nào?
38. Khi có side effect, chứng minh bằng output đã đủ chưa?
39. “Một hàm trả nguyên x nhưng có ghi log” có phải identity hoàn toàn không?
40. Tại sao Function.identity không bảo đảm chi phí runtime bằng 0?
41. Vì sao cách nhóm có thể ảnh hưởng stack trace hoặc wrapper allocation?
42. Mối quan hệ giữa function composition và lazy evaluation là gì?
43. Một pipeline gồm 10.000 wrapper có thể gặp rủi ro gì?
44. Tại sao không đổi `filter` và `map` tùy tiện khi có parse?
45. Tính idempotent khác identity thế nào?
46. Một hàm không khả nghịch có thể vẫn hợp thành được không?
47. Cần những điều kiện gì trước khi chia sẻ Function qua nhiều thread?
48. Vì sao identity không nên dùng để bỏ qua validation bắt buộc?
49. Tại sao expected độc lập cần có bên cạnh test so hai cách nhóm?
50. Khi refactor, câu hỏi cuối cùng để giữ đúng nghĩa pipeline là gì?

## 49. Checklist dùng tính kết hợp và identity trong thiết kế

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Các bước đã khớp kiểu? | Đầu ra bước trước phù hợp đầu vào bước sau |
| Thứ tự thực thi đã rõ? | `andThen`: trái→phải; `compose`: before→after |
| Chỉ đổi nhóm hay còn đổi thứ tự? | Associativity không cho phép permutation |
| Hàm có thuần và tổng trên miền không? | Null, overflow, trạng thái mutable |
| Có effect nào phải giữ? | Log/audit/DB, số lần và thứ tự |
| Có điều kiện cần snapshot không? | Closure capture và lifetime |
| Có identity đúng? | `id_T(x)=x`, không phải default |
| Pipeline rỗng hợp lệ không? | Nếu có, trả identity |
| Danh sách stage có encounter order? | Không để unordered làm đảo thứ tự |
| Builder có thể nhận heterogeneous stages? | Giữ kiểu ở từng chặng |
| Có test law hai phía? | Identity trái/phải, associativity |
| Có test partition? | Cắt mọi vị trí gồm 0/n |
| Có expected độc lập? | Không chỉ so hai version cùng sai |
| Có nguy cơ stack/memory? | Wrapper depth, closure retention |
| Có cần xử lý lỗi có kiểu? | Optional/Result/Kleisli |
| Có cần song song hóa? | Phân biệt giữa-input và trong-pipeline |

## 50. Tổng kết: hai quy luật nhỏ, khả năng hợp thành lớn

**Tính kết hợp** nói rằng:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

Ta được phép **đổi cách nhóm** một chuỗi hàm mà vẫn giữ thứ tự thực thi f → g → h. Luật không nói có thể đổi vị trí g và f, không hứa hai wrapper có cùng identity object, cũng không thay thế việc xem xét hiệu ứng và ngoại lệ của chương trình thực.

**Hàm đồng nhất** trên một kiểu A:

```text
id_A(a) = a

id_B ∘ f = f = f ∘ id_A
```

là một phép biến đổi trung tính. Nó đặc biệt hữu ích khi ghép một danh sách bước biến đổi có thể rỗng: **không có bước nào nghĩa là giữ nguyên giá trị**, không phải trả null hoặc thất bại.

```text
List of stages
      │
      ▼
fold/reduce with identity + composition
      │
      ▼
One reusable Function
      │
      ▼
Apply to inputs, test results
```

Với Java 17:

- `f.andThen(g)` thực hiện f rồi g.
- `f.compose(g)` thực hiện g rồi f.
- `Function.identity()` giữ nguyên giá trị qua phép hợp thành.
- `List<Function<T,T>>` cùng `reduce(Function.identity(), Function::andThen)` xây pipeline nhiều bước theo thứ tự.
- `Optional.map` và `flatMap` có những luật liên quan, nhưng **identity trong ngữ cảnh** không luôn là plain `Function.identity()`.
- Khi thêm I/O, mutable state, exceptions hoặc concurrency, cần nêu rõ **mức tương đương** đang bảo vệ.

**Kết luận thiết kế:** Hãy dùng luật kết hợp để tái nhóm mà không đảo thứ tự; dùng identity để biểu diễn trường hợp không có biến đổi; và dùng những luật đó như một công cụ suy luận đi kèm test, thay vì một giấy phép thay đổi mọi chi tiết của pipeline.
