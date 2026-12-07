# reduce và các yêu cầu đối với phép kết hợp, phần tử đơn vị

Trong **Stream API của Java**, `reduce` (*phép rút gọn*) biến một luồng nhiều phần tử thành một kết quả bằng cách **kết hợp các giá trị**. Tính tổng, tích, tìm giá trị lớn nhất, nối chuỗi hoặc xây một thống kê đều là những trường hợp quen thuộc. Nhưng một phép rút gọn viết đúng cú pháp chưa chắc **đúng về ngữ nghĩa**, nhất là khi đổi từ `stream()` sang `parallelStream()`.

Sự khác biệt nằm ở hai khái niệm đại số: **phép kết hợp phải có tính kết hợp** (*associativity*) và **giá trị ban đầu phải là phần tử đơn vị** (*identity*). Nếu bỏ qua, kết quả có thể thay đổi khi Stream API chia luồng thành nhiều phần, nhóm phép tính theo thứ tự khác hoặc gộp các kết quả trung gian. Ngược lại, hiểu đúng các luật này giúp ta viết phép tính dễ kiểm thử, có thể suy luận như hàm thuần khiết và an toàn trước nhiều hình thức tái cấu trúc.

Bài học thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ tiếp cận `reduce` từ mô hình `fold` trong lập trình hàm, làm rõ ba overload của Java, xây ví dụ xử lý số liệu và chỉ ra những bẫy về **phép trừ**, **số dấu phẩy động**, **mutable accumulator**, **combiner** và **thực thi song song**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách `reduce` gộp nhiều phần tử thành một giá trị, khác với `map` và `collect`.
2. Sử dụng đúng ba dạng `Stream.reduce`: không có identity, có identity, và có identity/accumulator/combiner.
3. Phát biểu và áp dụng các luật **tính kết hợp** và **phần tử đơn vị hai phía**.
4. Phân biệt tính kết hợp với tính giao hoán; hiểu vì sao phép nối chuỗi không giao hoán vẫn có thể dùng trong `reduce`.
5. Chứng minh bằng phản ví dụ vì sao phép trừ, identity sai hoặc accumulator mutable gây lỗi.
6. Thiết kế `accumulator` và `combiner` tương thích khi kiểu phần tử `T` khác kiểu kết quả `U`.
7. Quyết định khi nào nên dùng `reduce`, khi nào dùng `collect` hoặc các phép tổng hợp chuyên biệt.
8. Viết kiểm thử xác nhận luật, tính thuần khiết và kết quả giữa stream tuần tự/song song.

## 1. `reduce` là gì?

Giả sử ta có một dãy số:

```text
2, 3, 5, 7
```

Muốn tính tổng, ta khởi đầu từ `0` rồi áp dụng phép cộng lần lượt:

```text
0
  + 2 = 2
  + 3 = 5
  + 5 = 10
  + 7 = 17
```

Trong Java:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int total = numbers.stream()
        .reduce(0, (sum, number) -> sum + number);

System.out.println(total); // 17
```

Ý nghĩa của các thành phần:

- `numbers.stream()` tạo một Stream từ danh sách.
- `0` là **identity** hay giá trị ban đầu được dùng làm đơn vị.
- `(sum, number) -> sum + number` là **phép gộp hai giá trị**.
- `reduce` là **terminal operation**: tiêu thụ Stream để tạo một kết quả.

Trong ví dụ này, `sum` là kết quả tích lũy cho đến lúc đó và `number` là phần tử đang được xử lý. Tuy nhiên, không nên xem đây là cam kết rằng Stream **luôn chạy bằng một vòng lặp trái sang phải**. Khi chạy song song, phép rút gọn có thể được chia thành những nhóm khác nhau rồi ghép lại.

### 1.1. Liên hệ với `fold` trong lập trình hàm

Trong mô hình hàm, phép rút gọn thường được mô tả bằng `fold`:

\[
\operatorname{fold}(e,\oplus,[a_1,\ldots,a_n])
=e\oplus a_1\oplus \cdots\oplus a_n.
\]

Ở đây `e` là phần tử đơn vị và `⊕` là phép kết hợp. Công thức chưa ấn định cách đặt ngoặc. Để kết quả ổn định khi thay đổi cách nhóm, ta cần:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c).
\]

Đây là **luật kết hợp**, một điều kiện cốt lõi của `reduce`.

### 1.2. Phân biệt `map`, `filter` và `reduce`

| Thao tác | Mục đích | Hình dạng kết quả |
|---|---|---|
| `map` | Biến đổi từng phần tử | Stream mới |
| `filter` | Giữ phần tử thỏa điều kiện | Stream mới |
| `reduce` | Gộp nhiều phần tử bằng một quy tắc | Một giá trị hoặc `Optional` |
| `collect` | Tích lũy vào cấu trúc kết quả theo collector | Danh sách, tập hợp, bản đồ, thống kê… |

`map` và `filter` là thao tác trung gian (*intermediate operation*) và thường được đánh giá **lười**. `reduce` và `collect` là thao tác kết thúc (*terminal operation*). Một Stream đã được tiêu thụ không được tái sử dụng như một nguồn có thể chạy lại tùy ý; nếu cần thực thi lại pipeline, hãy tạo Stream mới từ nguồn thích hợp.

## 2. Ba dạng `Stream.reduce`

Giao diện `Stream<T>` có ba overload quan trọng. Chúng khác nhau về **khả năng xử lý nguồn rỗng**, **kiểu kết quả** và **cách gộp kết quả trung gian**.

### 2.1. Không truyền identity: trả `Optional<T>`

```java
Optional<T> reduce(BinaryOperator<T> accumulator)
```

Ví dụ tìm giá trị lớn nhất:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

List<Integer> scores = Arrays.asList(12, 7, 30);

Optional<Integer> maximum = scores.stream()
        .reduce(Integer::max);

System.out.println(maximum); // Optional[30]

Optional<Integer> none = java.util.stream.Stream
        .<Integer>empty()
        .reduce(Integer::max);

System.out.println(none.isPresent()); // false
```

Vì nguồn có thể rỗng và không có giá trị khởi tạo, không thể luôn trả một `T`. `Optional.empty()` diễn đạt **không có kết quả để gộp**, thay vì tự bịa một phần tử đơn vị.

Lưu ý: hàm gộp của dạng này vẫn phải phù hợp với tính kết hợp để có thể rút gọn song song. Không nên trả `null` từ accumulator; API `reduce(BinaryOperator)` dùng `Optional` và có thể ném `NullPointerException` nếu kết quả rút gọn là `null`.

### 2.2. Có identity và `BinaryOperator<T>`: luôn trả `T`

```java
T reduce(T identity, BinaryOperator<T> accumulator)
```

Ví dụ:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .reduce(0, Integer::sum);

int emptySum = java.util.stream.Stream.<Integer>empty()
        .reduce(0, Integer::sum);

System.out.println(sum);      // 10
System.out.println(emptySum); // 0
```

Ở đây kiểu của mỗi phần tử và kiểu kết quả **đều là `Integer`**. Nếu Stream rỗng, kết quả là identity `0`.

Identity phải là **phần tử đơn vị thật sự của phép gộp**, không chỉ là một “giá trị mặc định có vẻ hợp lý”.

### 2.3. Có identity, accumulator và combiner: `T` có thể khác `U`

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
```

Đây là dạng tổng quát hơn:

- `T`: kiểu phần tử Stream.
- `U`: kiểu kết quả tích lũy.
- `identity: U`: phần tử đơn vị của phép **combiner**.
- `accumulator: (U,T) → U`: thêm một phần tử `T` vào kết quả từng phần kiểu `U`.
- `combiner: (U,U) → U`: hợp nhất **hai kết quả từng phần `U`**.

Ví dụ danh sách chuỗi, kết quả là **tổng độ dài**:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("A", "BB", "CCC");

long totalLength = words.parallelStream()
        .reduce(
                0L,
                (length, word) -> length + word.length(),
                Long::sum
        );

System.out.println(totalLength); // 6
```

`accumulator` nhận `Long` rồi thêm độ dài của `String`. `combiner` cộng hai phần tổng `Long`. Nếu đổi `Long::sum` thành phép không tương thích, kết quả song song có thể sai dù chạy tuần tự vẫn có vẻ đúng.

## 3. Luật kết hợp (*associativity*)

Một phép toán nhị phân `⊕` **có tính kết hợp** khi:

\[
\forall a,b,c:\quad
(a\oplus b)\oplus c = a\oplus(b\oplus c).
\]

Điều này cho phép thay đổi **cách đặt ngoặc** mà không đổi kết quả:

```text
    (2 + 3) + (5 + 7) = 17
             |
             v
    2 + (3 + (5 + 7)) = 17
```

Nhờ tính kết hợp, việc chia dữ liệu thành nhiều phần rồi gộp các kết quả của từng phần có thể tương đương với chạy tuần tự.

### 3.1. Vì sao `parallelStream` cần luật kết hợp?

Một triển khai song song có thể xử lý:

```text
       [2, 3, 5, 7]
         /       \
     [2, 3]     [5, 7]
       |           |
       5          12
         \       /
           17
```

Ví dụ trên chỉ minh họa một **cách phân chia có thể xảy ra**, không phải lịch thực thi cố định của Java. Stream API có thể chọn cách phân chia, số nhóm và lịch chạy khác nhau.

Nếu phép gộp có tính kết hợp và identity đúng, các cách đặt ngoặc khác nhau cho kết quả tương đương theo mô hình toán học mong muốn.

### 3.2. Phép trừ không có tính kết hợp

```java
int left = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8
```

Do `left != right`, phép trừ không phù hợp để làm phép kết hợp của `reduce` với yêu cầu không phụ thuộc cách nhóm:

```java
int result = java.util.stream.Stream.of(1, 2, 3)
        .reduce(0, (a, b) -> a - b);
```

Trong một lần xử lý tuần tự như cách gộp thông thường, kết quả là `-6`; nếu chạy song song, việc dùng cùng phép trừ làm phép kết hợp các phần có thể cho kết quả khác. Đây là **một cách dùng sai hợp đồng của reduce**, không phải lỗi của bộ lập lịch.

Hơn nữa, `0` cũng **không phải phần tử đơn vị hai phía** của phép trừ:

\[
0-a=-a\ne a\quad\text{(nói chung)},\qquad a-0=a.
\]

**Nếu cần trừ lần lượt theo đúng thứ tự**, hãy viết một phép tính tuần tự có thứ tự rõ ràng hoặc thay đổi mô hình: chẳng hạn biến từng giá trị cần trừ thành **số đối** và dùng phép cộng khi điều đó đúng ý nghĩa nghiệp vụ.

### 3.3. Phép toán kết hợp không nhất thiết giao hoán

Hai khái niệm:

- **Kết hợp:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
- **Giao hoán:** `a ⊕ b = b ⊕ a`.

Ví dụ **nối chuỗi** có tính kết hợp:

```text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
```

nhưng **không giao hoán**:

```text
"A" + "B" = "AB"
"B" + "A" = "BA"
```

Vì vậy:

```java
String text = java.util.stream.Stream.of("A", "B", "C")
        .parallel()
        .reduce("", String::concat);

System.out.println(text); // ABC, với Stream có encounter order này.
```

Phép nối có thể dùng cho phép rút gọn theo **encounter order** của Stream có thứ tự, miễn phép toán tuân hợp đồng. **Tính giao hoán không phải yêu cầu tổng quát của reduce.** Nếu nguồn **không có thứ tự xác định** hoặc ứng dụng cho phép bỏ qua thứ tự, phép không giao hoán có thể không cho một chuỗi ký tự có thứ tự mà nghiệp vụ mong muốn.

Nối chuỗi lặp lại bằng `String::concat` còn tạo nhiều đối tượng trung gian; khi muốn nối nhiều chuỗi, `Collectors.joining()` thường diễn đạt ý định tốt hơn và có cách tích lũy phù hợp hơn về hiệu năng.

## 4. Phần tử đơn vị (*identity*)

Một giá trị `e` là **phần tử đơn vị** của phép `⊕` khi **cả hai phía** đều giữ nguyên giá trị:

\[
\forall a:\quad e\oplus a=a
\quad\text{và}\quad a\oplus e=a.
\]

Ví dụ:

| Phép gộp | Phần tử đơn vị | Kiểm tra |
|---|---|---|
| Cộng số nguyên | `0` | `0 + a = a + 0 = a` |
| Nhân số nguyên | `1` | `1 × a = a × 1 = a` |
| Nối chuỗi | `""` | `"" + s = s + "" = s` |
| Nối danh sách | Danh sách rỗng | `[] ++ xs = xs ++ [] = xs` |
| AND trên boolean | `true` | `true && a = a && true = a` |
| OR trên boolean | `false` | `false || a = a || false = a` |

Ở đây, phép nối danh sách được hiểu là **tạo danh sách kết quả mới**, không cập nhật cấu trúc đầu vào. Các ví dụ về số nguyên là luật giá trị theo miền số học tương ứng, còn overflow và loại số cụ thể sẽ được phân tích riêng.

### 4.1. Identity không phải “giá trị khởi tạo tiện tay”

```java
int wrong = java.util.stream.Stream.of(2, 3, 5)
        .reduce(10, Integer::sum);

System.out.println(wrong); // 20 trong xử lý tuần tự thông thường.
```

Nếu mục đích là **tổng của các phần tử**, dùng identity `10` là sai vì:

\[
10+a\ne a.
\]

Một lần thực thi tuần tự có thể nhìn như “tổng cộng thêm 10”. Nhưng trong rút gọn song song, identity có thể được dùng để bắt đầu **nhiều kết quả từng phần**, khiến giá trị cộng thêm xuất hiện nhiều lần.

Nếu yêu cầu thật sự là “tổng cộng thêm phí cơ bản 10”, hãy biểu diễn rõ:

```java
int baseFee = 10;
int amount = java.util.stream.Stream.of(2, 3, 5)
        .reduce(0, Integer::sum);

int totalWithBaseFee = baseFee + amount; // 20
```

Lúc này **phần tử đơn vị vẫn đúng**, còn phí cố định được thêm **một lần ngoài phép rút gọn**.

### 4.2. Identity bảo đảm kết quả khi Stream rỗng

```java
int emptySum = java.util.stream.Stream.<Integer>empty()
        .reduce(0, Integer::sum);

int emptyProduct = java.util.stream.Stream.<Integer>empty()
        .reduce(1, (a, b) -> a * b);

System.out.println(emptySum);     // 0
System.out.println(emptyProduct); // 1
```

Đây là lý do một identity đúng mang ý nghĩa nghiệp vụ rõ: **giá trị của phép gộp khi không có phần tử**. Nếu không có identity hợp lệ trong miền dữ liệu, hãy cân nhắc `reduce(BinaryOperator)` trả `Optional`.

### 4.3. Max/min và nguy cơ chọn sai identity

```java
int wrongMax = java.util.stream.Stream.of(-8, -3, -6)
        .reduce(0, Integer::max);

System.out.println(wrongMax); // 0: không phải phần tử lớn nhất trong dữ liệu.
```

Nếu biết chắc nguồn chỉ gồm số không âm, `0` có thể là một identity hợp lệ cho phép `max` **trên miền đó**. Nhưng với toàn bộ `int`, `0` không phải đơn vị của phép `max`.

Một cách không phải tự chọn identity:

```java
java.util.OptionalInt maximum =
        java.util.stream.IntStream.of(-8, -3, -6).max();

System.out.println(maximum.getAsInt()); // -3

java.util.OptionalInt none =
        java.util.stream.IntStream.empty().max();

System.out.println(none.isPresent()); // false
```

Có thể dùng `Integer.MIN_VALUE` làm identity cho `max` trong miền `int`, nhưng nó khiến trường hợp **nguồn rỗng** và trường hợp **mọi phần tử có giá trị nhỏ nhất** khó phân biệt. `OptionalInt` biểu đạt chính xác hơn khi nghiệp vụ cần phân biệt không có phần tử.

## 5. Monoid: mô hình đại số của phép rút gọn

Một tập giá trị `M` cùng phép toán `⊕ : M × M → M` và phần tử `e` tạo thành **monoid** khi:

1. **Đóng:** gộp hai phần tử của `M` luôn nhận phần tử trong `M`.
2. **Kết hợp:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
3. **Đơn vị:** `e ⊕ a = a = a ⊕ e`.

`reduce(identity, accumulator)` trong trường hợp `T = U` gần với cách **gấp một chuỗi bằng monoid**. Ví dụ, tập chuỗi với phép nối và chuỗi rỗng tạo thành monoid; phép cộng số nguyên với 0 là mô hình khác.

Mô hình này giúp trả lời một câu hỏi thiết kế:

> Nếu chia dữ liệu thành nhiều đoạn, tính trên từng đoạn rồi hợp nhất, kết quả có giữ được ý nghĩa của phép tính ban đầu không?

Nếu có phép gộp kết hợp, phần tử đơn vị hợp lệ và các hàm thuần khiết, ta có cơ sở mạnh để nói “có”, với các điều kiện về miền dữ liệu, kiểu số và thứ tự phù hợp.

### 5.1. Không phải phép rút gọn nào cũng có một identity tự nhiên

Ví dụ tìm **phần tử dài nhất** trong một danh sách có thể không có một chuỗi đặc biệt phù hợp làm “giá trị khởi tạo an toàn” cho mọi trường hợp nghiệp vụ. Ta có thể dùng `reduce` không identity:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.Optional;

Optional<String> longest = Arrays.asList("a", "abcd", "xy")
        .stream()
        .max(Comparator.comparingInt(String::length));

System.out.println(longest.get()); // abcd
```

`max` là terminal operation thích hợp hơn trong trường hợp này, và xử lý nguồn rỗng qua `Optional`. Khi nhiều phần tử cùng dài, comparator chỉ xác định chúng **bằng nhau về tiêu chí**; nếu cần chọn một phần tử xác định khi hòa, hãy bổ sung quy tắc so sánh phụ.

## 6. `reduce` ba tham số: luật tương thích của `accumulator` và `combiner`

Dạng:

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
```

cần nhiều điều kiện hơn việc “có ba tham số”. Java yêu cầu, về mặt ngữ nghĩa:

- `combiner` là phép **kết hợp có tính kết hợp** trên các giá trị `U`.
- `identity` là **phần tử đơn vị** của `combiner`.
- `accumulator` và `combiner` **tương thích** với nhau.
- Các hàm dùng trong reduction phải **không can thiệp vào nguồn** (*non-interfering*) và **không mang trạng thái có thể thay đổi phụ thuộc lịch chạy** (*stateless*) theo hợp đồng Stream.

### 6.1. Luật tương thích cần nhớ

Gọi `a(u, t)` là accumulator thêm phần tử `t : T` vào kết quả `u : U`, và `c(u1,u2)` là combiner. Điều kiện quan trọng là:

\[
\boxed{
c(u,\ a(e,t))=a(u,t)
}
\]

trong đó `e` là identity, với các `u` và `t` phù hợp với miền phép rút gọn.

Ý nghĩa: **tích lũy một phần tử vào kết quả hiện có** phải tương đương với **tích lũy phần tử ấy vào một kết quả rỗng rồi gộp hai kết quả**.

### 6.2. Chứng minh trên ví dụ tổng độ dài chuỗi

Đặt:

\[
\begin{aligned}
e &= 0,\\
a(u,t) &= u+\operatorname{length}(t),\\
c(u,v) &= u+v.
\end{aligned}
\]

Khi ấy:

\[
\begin{aligned}
c(u,a(0,t))
&=u+(0+\operatorname{length}(t))\\
&=u+\operatorname{length}(t)\\
&=a(u,t).
\end{aligned}
\]

Vậy accumulator và combiner tương thích, với giả định phép cộng nằm trong miền số học phù hợp. Java có thể tích lũy các chuỗi trong nhiều nhóm rồi cộng các tổng độ dài.

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("Lan", "An", "Binh");

long length = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                Long::sum
        );

System.out.println(length); // 9
```

**Lưu ý hiệu năng:** đây là ví dụ dạy luật ba tham số. Nếu chỉ cần tổng độ dài trong Java, có thể rõ hơn bằng `mapToInt(String::length).sum()` hoặc `mapToLong(...).sum()` tùy miền giá trị. Trong hệ thống thực, phải kiểm tra giới hạn số lớn nhất có thể cộng.

### 6.3. Phản ví dụ: combiner bỏ qua kết quả phía phải

```java
long wrong = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                (left, right) -> left // Sai: làm mất phần bên phải.
        );
```

Khi chạy tuần tự, combiner có thể **không được gọi** theo cách ta dễ nhìn thấy; chương trình vẫn có thể cho kết quả đúng một cách tình cờ. Nhưng khi song song chia nhóm, `(left,right) -> left` vứt bỏ toàn bộ phần được gộp ở bên phải.

Theo công thức:

\[
c(u,a(0,t))=u,
\]

trong khi:

\[
a(u,t)=u+\operatorname{length}(t).
\]

Hai vế khác nhau nếu `t` không rỗng. Vì vậy **luật tương thích bị vi phạm**.

### 6.4. Identity sai có thể gây sai theo số nhóm

```java
long notNeutral = names.parallelStream()
        .reduce(
                1L, // Sai nếu ý định là tổng độ dài.
                (sum, name) -> sum + name.length(),
                Long::sum
        );
```

`1` không phải phần tử đơn vị của `Long::sum`; nó có thể xuất hiện trong mỗi phần được xử lý. Không nên dựa vào số nhóm cố định hoặc cố kiểm soát worker để làm phép tính sai luật có vẻ đúng.

## 7. Thuần khiết và không can thiệp: yêu cầu bên cạnh luật đại số

Ngay cả khi phép toán có tính kết hợp và identity đúng, kết quả vẫn khó suy luận nếu callback:

- sửa collection nguồn trong lúc Stream duyệt;
- ghi vào biến hoặc danh sách dùng chung;
- đọc trạng thái ngoài thay đổi theo thời gian;
- phụ thuộc vào thứ tự gọi, số lần gọi hoặc thread thực thi;
- trả về/chỉnh sửa cùng một đối tượng accumulator dùng chung không có hợp đồng an toàn.

### 7.1. Phản ví dụ: dùng `reduce` để sửa danh sách

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> source = Arrays.asList("A", "B", "C");

List<String> bad = source.parallelStream()
        .reduce(
                new ArrayList<String>(),
                (list, item) -> {
                    list.add(item);  // Mutation trên accumulator.
                    return list;
                },
                (left, right) -> {
                    left.addAll(right); // Mutation trên kết quả trung gian.
                    return left;
                }
        );
```

Đây là **cách dùng sai `reduce`**. Identity là một đối tượng mutable, các nhóm có thể dùng chung đối tượng khởi tạo, và callback thay đổi nó. Mẫu này có thể sinh dữ liệu trùng, kết quả sai hoặc race condition khi xử lý song song; chạy tuần tự cho một kết quả mong muốn **không chứng minh** hợp đồng `reduce` đúng.

`reduce` được thiết kế cho **phép gộp giá trị**. Nếu mục tiêu là **tích lũy vào container mutable**, dùng `collect` hoặc collector có hợp đồng phù hợp:

```java
List<String> good = source.parallelStream()
        .collect(java.util.stream.Collectors.toList());

System.out.println(good); // [A, B, C] với nguồn có encounter order.
```

`Collectors.toList()` không cam kết kết quả luôn là một loại List cụ thể hoặc luôn mutable. Nếu muốn đúng `ArrayList` mutable:

```java
List<String> arrayList = source.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                ArrayList::new
        ));
```

Collector được thiết kế để tạo **container tích lũy phù hợp**, rồi gộp các container khi xử lý song song. Điều này không có nghĩa mọi collector hoặc thao tác mutating đều tự động an toàn; phải tôn trọng hợp đồng của collector và nguồn dữ liệu.

### 7.2. Vì sao “không sửa input” vẫn chưa đủ?

```java
java.util.concurrent.atomic.AtomicInteger callCount =
        new java.util.concurrent.atomic.AtomicInteger();

int total = source.stream()
        .map(s -> {
            callCount.incrementAndGet(); // Trạng thái ngoài.
            return s.length();
        })
        .reduce(0, Integer::sum);
```

Đoạn này có thể cho đúng tổng trong một lần chạy, nhưng `map` không còn là hàm thuần khiết. Việc đếm số lần callback được gọi có thể phụ thuộc cách pipeline thực thi hoặc tối ưu hóa; đặc biệt không nên xem số lần gọi trung gian là một **hợp đồng nghiệp vụ ổn định**. Với tính toán thuần, thay đổi cách nhóm hoặc sắp xếp pipeline hợp lệ sẽ ít gây bất ngờ hơn.

### 7.3. Java không cưỡng chế purity ở cấp kiểu

`BinaryOperator<T>` và `BiFunction<U,T,U>` chỉ mô tả **kiểu đầu vào/đầu ra**. Java không cấm callback gọi `System.currentTimeMillis()` hoặc sửa `static` field. Vì vậy các yêu cầu stateless, non-interfering và tính kết hợp **phải được bảo đảm qua thiết kế, code review và kiểm thử**, không phải chỉ bằng cú pháp lambda.

## 8. Phép cộng số dấu phẩy động không kết hợp chính xác

Trong toán học trên số thực, phép cộng có tính kết hợp. Trên máy tính, `double` dùng biểu diễn số dấu phẩy động với **làm tròn sau các phép toán**, nên:

\[
(a+b)+c \quad\text{có thể khác}\quad a+(b+c).
\]

Ví dụ:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0 trong số học double thông thường.

System.out.println(left == right); // false
```

Do đó:

```java
double sequential = java.util.stream.DoubleStream
        .of(1e16, -1e16, 1.0)
        .reduce(0.0, Double::sum);

double parallel = java.util.stream.DoubleStream
        .of(1e16, -1e16, 1.0)
        .parallel()
        .reduce(0.0, Double::sum);
```

**Không nên khẳng định hai kết quả luôn bằng nhau từng bit**. Phép tính với `double` có thể thay đổi sai số khi khác cách nhóm; không có lý do để dựa vào một kết quả cụ thể của parallel reduction trong mọi cấu hình.

### 8.1. Đánh đổi khi cần kết quả lặp lại được

Các hướng xử lý tùy bài toán:

- Nếu muốn **kết quả có thứ tự cộng cố định**, thực hiện phép tính tuần tự có quy tắc rõ; dù vậy vẫn có sai số dấu phẩy động.
- Nếu muốn **cải thiện độ chính xác**, xem xét thuật toán cộng có bù (*compensated summation*) hoặc thuật toán tổng hợp số học chuyên biệt; không tự giả định phép cộng bù đơn giản luôn kết hợp để dùng tùy ý trong parallel `reduce`.
- Nếu tính **tiền**, có thể dùng đơn vị tiền nhỏ nhất kiểu số nguyên có kiểm tra tràn, hoặc `BigDecimal` với chính sách scale/rounding rõ ràng.
- Nếu yêu cầu **tổng chính xác trên số nguyên lớn**, `BigInteger` là lựa chọn tránh tràn số.

`BigDecimal` cũng không tự giải quyết mọi vấn đề: khi dùng `MathContext` có làm tròn ở các bước trung gian, phép cộng có thể không còn kết hợp chính xác theo cách dùng ấy.

### 8.2. Tràn số nguyên cũng cần chính sách

Phép cộng `int` trong Java có thể tràn và quay vòng theo biểu diễn 32 bit. Điều đó **không làm phép cộng `int` Java trở thành không kết hợp trong ngữ nghĩa modulo 2³²**; nhưng kết quả có thể **không còn là tổng số học nghiệp vụ mong muốn**.

Ví dụ:

```java
int wrapped = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .sum();

System.out.println(wrapped); // -2147483648
```

Nếu tổng có thể vượt giới hạn, phải dùng miền số rộng hơn, kiểm tra tràn, hoặc biểu diễn số chính xác. **Đúng luật đại số theo kiểu máy không đồng nghĩa đúng yêu cầu nghiệp vụ.**

## 9. Ví dụ tính tổng chính xác với `BigInteger`

Ta muốn rút gọn các giá trị `long` mà không lo tràn khi tổng vượt `Long.MAX_VALUE`. Kiểu phần tử Stream là `Long`, còn kiểu kết quả là `BigInteger`.

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<Long> values = Arrays.asList(
        Long.MAX_VALUE,
        1L,
        2L
);

BigInteger exactTotal = values.parallelStream()
        .reduce(
                BigInteger.ZERO,
                (sum, value) -> sum.add(BigInteger.valueOf(value)),
                BigInteger::add
        );

System.out.println(exactTotal);
// 9223372036854775810
```

Phân tích hợp đồng:

| Thành phần | Kiểu | Giá trị/vai trò |
|---|---|---|
| Phần tử | `Long` | Số hạng đầu vào |
| Kết quả từng phần | `BigInteger` | Tổng lớn tùy ý |
| Identity | `BigInteger.ZERO` | `0 + x = x` |
| Accumulator | `(BigInteger,Long) → BigInteger` | Đổi phần tử sang `BigInteger` rồi cộng |
| Combiner | `(BigInteger,BigInteger) → BigInteger` | Cộng hai phần tổng |

`BigInteger` là kiểu **bất biến**. `sum.add(...)` trả một giá trị mới thay vì sửa đối tượng `sum`; nhờ đó accumulator phù hợp với mô hình phép gộp giá trị.

### 9.1. Luật tương thích trong ví dụ này

Với `u` là một `BigInteger` và `t` là một `Long`:

\[
\begin{aligned}
\operatorname{combine}(u,\operatorname{accumulate}(0,t))
&= u+(0+\operatorname{BigInteger}(t))\\
&=u+\operatorname{BigInteger}(t)\\
&=\operatorname{accumulate}(u,t).
\end{aligned}
\]

Đây là một thiết kế tốt khi kiểu kết quả cần mạnh hơn kiểu phần tử. Nó cho thấy **ba-argument reduce** không chỉ là “reduce có thêm một hàm”, mà là một hợp đồng cho phép **xây các kết quả từng phần độc lập rồi gộp**.

## 10. Những phép tổng hợp chuyên biệt thường dễ đọc hơn `reduce`

`reduce` là công cụ tổng quát, nhưng không phải lựa chọn tốt nhất cho mọi tác vụ. Java cung cấp các phép tổng hợp và collector có tên nói rõ hơn về ý định:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;

List<Integer> values = Arrays.asList(2, 3, 5, 7);

int sum = values.stream().mapToInt(Integer::intValue).sum();
long count = values.stream().count();
java.util.OptionalInt max =
        values.stream().mapToInt(Integer::intValue).max();

IntSummaryStatistics stats = values.stream()
        .mapToInt(Integer::intValue)
        .summaryStatistics();
```

`IntSummaryStatistics` có thể cho số phần tử, tổng, min, max và trung bình. Với nghiệp vụ chỉ cần những chỉ số ấy, nó thường dễ đọc và phù hợp hơn việc tự viết một lớp trạng thái rút gọn.

### 10.1. `reduce` và `collect` khác nhau ở cách tích lũy

| Tiêu chí | `reduce` | `collect` |
|---|---|---|
| Mục tiêu chính | Kết hợp các **giá trị** | Tích lũy vào **container/kết quả mutable** theo collector |
| Ví dụ phù hợp | Tổng, tích, max, nối kết quả bất biến | Danh sách, Map, nhóm, thống kê phức tạp |
| Cách kết hợp | Phép toán có identity/kết hợp đúng | Collector cung cấp supplier, accumulator, combiner và đặc tính |
| Cập nhật accumulator tại chỗ | Không phải mẫu dùng đúng cho `reduce` | Có thể phù hợp, dưới quyền sở hữu do collector quản lý |
| Xử lý song song | Phụ thuộc luật reduction | Phụ thuộc hợp đồng collector và nguồn |

Ví dụ muốn tạo danh sách bình phương:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> squares = values.parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toCollection(ArrayList::new));
```

Không nên tạo `new ArrayList<>()` rồi cố sửa nó bằng `reduce`. Trong trường hợp này, `collect` đúng nghĩa hơn và dễ duy trì hơn.

### 10.2. `Optional` cho thiếu dữ liệu, không tự chọn mặc định

Nếu Stream rỗng, `max` hoặc `reduce(BinaryOperator)` trả `Optional.empty()`. Ta nên phân biệt:

- **Không có điểm số nào:** một trạng thái thiếu dữ liệu thực sự.
- **Điểm cao nhất bằng 0:** có phần tử và giá trị bằng 0.

```java
java.util.OptionalInt maxScore =
        java.util.stream.IntStream.empty().max();

if (maxScore.isPresent()) {
    System.out.println("Max: " + maxScore.getAsInt());
} else {
    System.out.println("Không có dữ liệu");
}
```

Tự động dùng `orElse(0)` chỉ đúng nếu nghiệp vụ xác nhận “không có dữ liệu” **được phép** biểu diễn là 0.

## 11. Thứ tự phần tử và phép rút gọn không giao hoán

Với một **ordered stream** từ `List`, encounter order là thứ tự phần tử được nhìn thấy theo hợp đồng nguồn. Một phép toán có tính kết hợp nhưng không giao hoán — như nối chuỗi — vẫn có thể rút gọn đúng theo thứ tự đó.

```java
import java.util.Arrays;
import java.util.List;

List<String> parts = Arrays.asList("A", "B", "C");

String joined = parts.parallelStream()
        .reduce("", String::concat);

System.out.println(joined); // ABC
```

Hãy phân biệt ba khái niệm:

1. **Encounter order:** thứ tự logic do nguồn và pipeline quy định.
2. **Execution order:** thứ tự thực tế các task/lambda chạy; trong parallel stream có thể khác.
3. **Result order:** thứ tự dữ liệu cuối mà phép tính cam kết, nếu phép gộp đúng luật và nguồn giữ thứ tự.

Không được suy luận rằng các lambda chạy theo thứ tự A, B, C chỉ vì kết quả cuối là `ABC`. Một phép rút gọn song song có thể tính từng phần và gộp mà vẫn bảo toàn kết quả theo encounter order.

### 11.1. Nếu Stream không có encounter order rõ ràng?

Một nguồn như `HashSet` không hứa thứ tự duyệt ổn định theo nghĩa của `List`. Khi nối chuỗi từ nguồn đó, phép gộp vẫn có thể kết hợp, nhưng **thứ tự các phần tử của chuỗi kết quả** không nên bị coi là hợp đồng nghiệp vụ.

Nếu muốn kết quả bất kể cách sắp xếp phần tử, cần phép gộp không nhạy thứ tự, thường là **giao hoán**, hoặc phải **xác định thứ tự trước** (ví dụ sắp xếp theo comparator được định nghĩa).

## 12. Kiểm thử tính kết hợp, đơn vị và tương thích

Một callback phù hợp kiểu Java không chứng minh được nó thỏa các luật. Kiểm thử nên tập trung vào **giá trị đầu vào**, **miền dữ liệu** và **điều có thể quan sát**.

### 12.1. Kiểm tra hai phía của identity

```java
import java.util.function.BinaryOperator;

BinaryOperator<Integer> add = Integer::sum;
int identity = 0;

for (int value : new int[] { -3, 0, 2, 100 }) {
    if (add.apply(identity, value) != value) {
        throw new AssertionError("Sai left identity");
    }
    if (add.apply(value, identity) != value) {
        throw new AssertionError("Sai right identity");
    }
}
```

Các phép kiểm thử trên minh họa luật trên một tập giá trị. Chúng không thay thế **lập luận tổng quát** đối với mọi `int` hoặc đối với hàm được truyền từ bên ngoài.

### 12.2. Kiểm tra tính kết hợp

```java
for (int a : new int[] { -2, 0, 5 }) {
    for (int b : new int[] { -3, 1, 7 }) {
        for (int c : new int[] { -1, 4, 8 }) {
            int left = add.apply(add.apply(a, b), c);
            int right = add.apply(a, add.apply(b, c));

            if (left != right) {
                throw new AssertionError("Vi phạm associativity");
            }
        }
    }
}
```

Với phép trừ, bộ ba thích hợp sẽ cho phản ví dụ ngay:

```java
int subtractionLeft = (10 - 4) - 2; // 4
int subtractionRight = 10 - (4 - 2); // 8

if (subtractionLeft == subtractionRight) {
    throw new AssertionError("Ví dụ không cho phản chứng");
}
```

### 12.3. Kiểm tra luật tương thích của dạng ba tham số

```java
import java.util.function.BiFunction;
import java.util.function.BinaryOperator;

BiFunction<Long, String, Long> accumulator =
        (total, word) -> total + word.length();
BinaryOperator<Long> combiner = Long::sum;
long identityLength = 0L;

for (long u : new long[] { 0L, 2L, 10L }) {
    for (String word : new String[] { "", "A", "Hello" }) {
        long lhs = combiner.apply(
                u,
                accumulator.apply(identityLength, word)
        );
        long rhs = accumulator.apply(u, word);

        if (lhs != rhs) {
            throw new AssertionError("Accumulator/combiner không hợp");
        }
    }
}
```

Việc kiểm tra hai cách tính tương đương trực tiếp như vậy hữu ích hơn chỉ chạy `parallelStream()` một lần. Một cấu hình có thể vô tình chọn ít task và không bộc lộ sai luật.

### 12.4. Đối chiếu tuần tự và song song

```java
import java.util.Arrays;
import java.util.List;

List<Integer> sample = Arrays.asList(2, 3, 5, 7, 11);

int sequential = sample.stream().reduce(0, Integer::sum);
int parallel = sample.parallelStream().reduce(0, Integer::sum);

if (sequential != parallel) {
    throw new AssertionError("Kết quả giảm khác nhau");
}
```

Đây là một phép kiểm tra tốt cho ca mẫu, nhưng **không đủ chứng minh** rằng callback luôn đúng luật. Với số dấu phẩy động, phép so sánh bằng nhau từng bit cũng có thể quá chặt nếu mục tiêu là độ chính xác trong một sai số cho phép.

### 12.5. Property-based testing và luật nghiệp vụ

Nếu một phép gộp là thành phần quan trọng của thư viện, hãy sinh nhiều bộ `(a,b,c)` và kiểm tra:

- `combine(identity,a) == a`.
- `combine(a,identity) == a`.
- `combine(combine(a,b),c) == combine(a,combine(b,c))`.
- Với dạng ba tham số, `combine(u,accumulate(identity,t)) == accumulate(u,t)`.

Đối với các đối tượng, cần một khái niệm **bằng nhau theo giá trị** phù hợp, không chỉ so sánh `==` giữa tham chiếu. Việc test trên nhiều mẫu giúp phát hiện lỗi nhưng không tự chứng minh các luật cho toàn miền.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
|---|---|---|
| Dùng phép trừ hoặc chia làm reducer | Không kết hợp, kết quả đổi khi nhóm lại | Dùng mô hình khác hoặc xử lý tuần tự theo thứ tự |
| Dùng `1` làm identity của phép cộng | Sai phần tử đơn vị, đặc biệt khi chia nhóm | Dùng `0` rồi thêm phí cố định bên ngoài |
| Dùng `0` cho `max` trên số có thể âm | Kết quả không nằm trong dữ liệu | Dùng `max()`/`Optional` hoặc identity đúng miền |
| Combiner bỏ một vế | Mất kết quả từng phần trong parallel | Kiểm tra luật tương thích |
| Sửa `ArrayList` trong accumulator của `reduce` | Race, trùng/mất dữ liệu, sai hợp đồng | Dùng `collect` |
| Ghi log/đọc thời gian trong callback | Phụ thuộc số lần/thứ tự đánh giá | Cô lập tác dụng phụ |
| Coi `double` cộng chính xác có tính kết hợp | Kết quả có thể sai khác theo cách nhóm | Chọn chính sách độ chính xác |
| Coi `Collectors.toList()` luôn không cho sửa | Hợp đồng dữ liệu không rõ | Chọn collector/snapshot thích hợp |
| Coi `parallel()` luôn nhanh hơn | Tăng overhead, có thể chậm hơn | Benchmark theo dữ liệu và môi trường |
| Bỏ qua Stream rỗng | Mặc định sai hoặc `NoSuchElementException` khi gọi `get()` | Dùng identity hợp lệ hoặc xử lý `Optional` |

### 13.1. Đừng dùng `reduce` để mô phỏng một vòng lặp có trạng thái tùy ý

Nếu từng bước cần đọc/ghi một trạng thái có phụ thuộc thứ tự, không có phép gộp kết hợp hợp lệ, và mỗi tác vụ phải chạy tuần tự, việc ép thành `parallelStream().reduce(...)` có thể **làm phức tạp và sai ngữ nghĩa**.

Một vòng lặp thuần khiết có trạng thái được truyền tường minh, một hàm `fold` theo thứ tự hoặc một chương trình `State` có thể diễn đạt bài toán rõ hơn. Mục tiêu của lập trình hàm không phải thay mọi vòng lặp bằng `reduce`, mà là **làm cấu trúc dữ liệu và luật chuyển đổi có thể suy luận**.

## 14. Quy trình thiết kế một phép rút gọn

Trước khi viết `reduce`, thực hiện các bước:

1. **Xác định kết quả:** cần một số, một giá trị tùy chọn, một chuỗi hay một cấu trúc dữ liệu?
2. **Chọn miền kiểu:** `T` và `U` là gì? Có nguy cơ tràn số, mất chính xác, `null` hoặc giá trị không hợp lệ?
3. **Định nghĩa phép gộp:** có thể gộp hai kết quả từng phần mà không dựa vào lịch sử chạy không?
4. **Kiểm tra kết hợp:** đổi cách đặt ngoặc có giữ đúng kết quả theo ý nghĩa nghiệp vụ không?
5. **Tìm identity:** có giá trị trung hòa cho cả hai phía không? Khi nguồn rỗng nên trả gì?
6. **Nếu dùng overload ba tham số:** xác nhận `combiner` có identity/kết hợp và tương thích với `accumulator`.
7. **Kiểm soát tác dụng phụ:** callback không sửa nguồn, không dùng mutable accumulator chung, không phụ thuộc thứ tự chạy.
8. **Xác định thứ tự:** kết quả có cần encounter order hay phải độc lập với thứ tự?
9. **So sánh API khác:** `sum`, `max`, `count`, `summaryStatistics`, `Collectors.joining` hoặc `collect` có rõ hơn không?
10. **Kiểm thử:** nguồn rỗng, một phần tử, nhiều phần tử, các ca biên, đối chiếu tuần tự/song song và các luật đại số.

Hãy ưu tiên **một phép rút gọn đơn giản có luật rõ** hơn một lambda nhiều câu lệnh với trạng thái ẩn. Nếu không thể chứng minh luật, nên cân nhắc lại mô hình trước khi dùng song song.

## 15. Bài tập tự kiểm tra

**Câu 1.** Giải thích `reduce` biến một Stream thành gì và vì sao `reduce` là terminal operation.

**Câu 2.** Tính tổng các số `[2, 4, 6]` bằng `reduce(identity, accumulator)`. Identity và accumulator nên là gì? Vì sao?

**Câu 3.** Tại sao `reduce(0, (a,b) -> a-b)` không đáp ứng yêu cầu giảm độc lập với cách nhóm? Hãy viết một phản ví dụ bằng ba số.

**Câu 4.** Phân biệt **associativity** và **commutativity**. Vì sao `String::concat` có thể dùng trong rút gọn một ordered stream dù không giao hoán?

**Câu 5.** `stream.reduce(Integer::max)` trả kiểu nào? Vì sao nguồn rỗng phải được biểu diễn khác với giá trị `0`?

**Câu 6.** Giả sử cần tổng `long` của độ dài các từ. Hãy nêu identity, accumulator và combiner cho `Stream<String>.reduce` ba tham số.

**Câu 7.** Viết luật tương thích giữa accumulator và combiner theo các biến `u`, `e` và `t`. Diễn giải ý nghĩa luật đó.

**Câu 8.** Một combiner `(left,right) -> left` được dùng để tính tổng song song. Lỗi thiết kế ở đâu và vì sao phép tính tuần tự có thể chưa bộc lộ?

**Câu 9.** Dùng một `ArrayList` mutable làm identity và gọi `add` trong accumulator. Vì sao `reduce` là lựa chọn sai? Nên thay bằng API nào?

**Câu 10.** Có thể khẳng định `(a+b)+c == a+(b+c)` với mọi `double` Java không? Nêu một bộ giá trị phản ví dụ.

**Câu 11.** Vì sao phép cộng `int` có thể tuân luật kết hợp theo ngữ nghĩa máy nhưng vẫn cho kết quả tổng tiền sai khi vượt `Integer.MAX_VALUE`?

**Câu 12.** Nếu phải nối hàng nghìn chuỗi, vì sao `Collectors.joining()` thường thích hợp hơn `reduce("", String::concat)`?

**Câu 13.** Hai Stream cùng phần tử nhưng một nguồn không có encounter order. Khi dùng phép nối chuỗi, có thể cam kết cùng một chuỗi đầu ra không? Cần làm gì nếu thứ tự là một yêu cầu nghiệp vụ?

**Câu 14.** Có thể dùng `0` làm identity cho `Integer::max` trên mọi số nguyên có dấu không? Nếu không, đâu là cách diễn đạt tốt hơn khi nguồn có thể rỗng?

<details>
<summary>Đáp án gợi ý</summary>

1. `reduce` gộp các phần tử thành một kết quả đơn hoặc `Optional`, và tiêu thụ Stream nên là terminal operation.
2. `reduce(0, Integer::sum)`. Số 0 là phần tử đơn vị hai phía của phép cộng.
3. Phép trừ không kết hợp: `(10 - 4) - 2 = 4`, còn `10 - (4 - 2) = 8`; số 0 cũng không là identity trái.
4. Kết hợp là đổi cách nhóm không đổi kết quả, giao hoán là đổi chỗ hai toán hạng không đổi kết quả. Nối chuỗi có kết hợp, và ordered stream có encounter order để giữ thứ tự logic.
5. `Optional<Integer>`. Nguồn rỗng là “không có phần tử”, không nhất thiết đồng nghĩa giá trị lớn nhất bằng 0.
6. `identity=0L`; `accumulator=(sum,word)->sum+word.length()`; `combiner=Long::sum`, với miền độ dài không vượt giới hạn.
7. `combiner(u,accumulator(e,t)) == accumulator(u,t)`. Gộp kết quả một phần tử với tổng hiện tại phải tương đương tích lũy phần tử đó trực tiếp.
8. Combiner bỏ toàn bộ tổng phía phải, không tương thích accumulator; trong một lần thực thi tuần tự có thể không gọi combiner theo cách bộc lộ lỗi.
9. `reduce` yêu cầu kết hợp giá trị; accumulator mutable chung vi phạm hợp đồng, có nguy cơ race/trùng dữ liệu. Dùng `collect` với collector thích hợp.
10. Không. Với `a=1e16`, `b=-1e16`, `c=1`, hai cách nhóm có thể cho `1` và `0`.
11. `int` tràn số và quay vòng theo modulo; tổng toán học mong muốn có thể vượt miền biểu diễn. Chọn miền số an toàn hoặc kiểm tra tràn.
12. Vì nối nhiều `String` bất biến liên tiếp thường tạo nhiều chuỗi trung gian, làm tăng chi phí; collector nối chuỗi có cơ chế tích lũy phù hợp hơn.
13. Không thể dựa vào thứ tự chuỗi nếu nguồn không có encounter order rõ. Hãy thiết lập thứ tự bằng sắp xếp theo tiêu chí rõ trước khi nối.
14. Không; nếu các phần tử đều âm, kết quả với `0` bị sai. Dùng `max()`/`OptionalInt` hoặc identity đúng với miền số được quy định.

</details>

## Ghi nhớ

- `reduce` là phép **gộp giá trị**; ba overload khác nhau ở identity, `Optional` và combiner cho các kết quả từng phần.
- **Associativity** cho phép đổi cách nhóm mà không đổi ý nghĩa; **identity** phải trung hòa phép gộp ở cả hai phía.
- **Commutativity không phải luật bắt buộc**: nối chuỗi kết hợp được nhưng không giao hoán; thứ tự nguồn vẫn cần được xét.
- `reduce(identity,accumulator,combiner)` yêu cầu **combiner kết hợp**, **identity đúng** và **luật tương thích** với accumulator.
- Callback rút gọn nên **stateless, non-interfering**; không dùng `reduce` để sửa một danh sách mutable dùng chung — dùng `collect` khi cần tích lũy container.
- Phép cộng `double` có sai số do cách nhóm; tổng `int` có thể tràn, nên **đúng luật theo kiểu máy chưa chắc đúng miền nghiệp vụ**.
- Khi một API chuyên biệt như `sum`, `max`, `count` hay `Collectors.joining` diễn đạt đúng ý định, hãy ưu tiên nó trước `reduce` tổng quát.
