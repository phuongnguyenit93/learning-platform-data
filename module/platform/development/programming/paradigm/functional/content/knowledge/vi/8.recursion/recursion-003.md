# Đệ quy trên số, danh sách, cây và kiểu tổng

Đệ quy (*recursion*) là kỹ thuật định nghĩa một phép tính thông qua những phép tính **cùng bản chất trên dữ liệu nhỏ hơn**. Trong lập trình hàm (*functional programming*), nó không chỉ là cách thay vòng `for`; quan trọng hơn, **hình dạng của hàm thường đi theo hình dạng của kiểu dữ liệu**. Số tự nhiên có trường hợp không và bước kế tiếp; danh sách có rỗng hoặc phần tử đầu và phần còn lại; cây có cây rỗng hoặc nút và các cây con; kiểu tổng có các nhánh mang dữ liệu khác nhau.

Nhìn bốn công việc:

```text
sumTo(4)       = 4 + sumTo(3)
length(A :: B) = 1 + length(B)
size(Node)     = 1 + size(left) + size(right)
eval(Add(a,b)) = eval(a) + eval(b)
```

Chúng cùng có một khuôn mẫu:

1. **Phân loại cấu trúc** đầu vào.
2. Xử lý một hoặc nhiều **trường hợp cơ sở** (*base cases*).
3. Với trường hợp có cấu trúc, gọi lại hàm trên **phần nhỏ hơn có bằng chứng sẽ tiến tới cơ sở**.
4. **Kết hợp** kết quả của các lời gọi đó để tạo đáp án.

Một định nghĩa đầy đủ còn phải trả lời **vì sao nó kết thúc**, **kết quả có đúng không**, **dùng bao nhiêu bộ nhớ stack**, và **khi nào một vòng lặp/thuật toán khác phù hợp hơn**.

Bài này thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là nắm tư duy FP ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, xử lý side effect và đánh đổi khi áp dụng vào Java. Đệ quy trên cấu trúc dữ liệu bất biến liên kết tự nhiên với **kiểu tổng** (*sum type*), **kiểu tích** (*product type*), **fold**, các nguyên tắc kiểm thử dựa tính chất và cách suy luận bằng quy nạp.

**Ngôn ngữ:** các chương trình chính dùng **Java 8+** và không cần thư viện bên ngoài. Java không bảo đảm tối ưu đệ quy đuôi (*tail-call optimization*), nên ngay cả một phép tính đúng về mặt toán học cũng có thể ném `StackOverflowError` trên đầu vào sâu. Bài có một chương trình Java 8 hoàn chỉnh minh họa đệ quy, đồng thời đưa ra lựa chọn lặp và đánh giá hiệu năng cho hệ thống thực.

## Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Xác định trường hợp cơ sở và trường hợp đệ quy trong một hàm.
2. Phân biệt **đệ quy trên giá trị số** và **đệ quy cấu trúc** trên list/tree/ADT.
3. Giải thích vì sao lời gọi đệ quy phải đi đến **đối tượng nhỏ hơn theo một thước đo rõ**.
4. Viết hàm tính tổng, giai thừa và ước chung lớn nhất trên miền số hợp lệ.
5. Đọc/viết danh sách quy nạp `Nil | Cons(head, tail)` và các phép `length`, `sum`, `map`, `filter`.
6. Xác định sự khác nhau giữa đệ quy trên **một nhánh** danh sách và **nhiều nhánh** cây.
7. Viết các hàm `size`, `height`, `map`, `contains` và thứ tự duyệt trên cây.
8. Nhận ra biểu thức cú pháp `Lit | Add | Mul | Neg` là **kiểu tổng đệ quy**.
9. Cài `evaluate`/`render` xử lý **từng biến thể** của biểu thức.
10. Suy ra ý tưởng `foldRight`, `foldTree` và *catamorphism* từ quy luật phân rã dữ liệu.
11. Dùng quy nạp để giải thích tính đúng của hàm đệ quy.
12. Phân biệt thời gian chạy, bộ nhớ stack và bộ nhớ kết quả.
13. Nhận diện lỗi do thiếu cơ sở, đệ quy không giảm, stack overflow, Fibonacci lặp lại và dữ liệu có chu trình.
14. Chọn vòng lặp, stack tường minh, memoization hoặc trampoline khi an toàn vận hành yêu cầu.
15. Kiểm thử các ca rỗng, một phần tử, cây lệch, giá trị biên và lỗi số học.
16. Kết hợp hàm thuần với một shell chịu trách nhiệm I/O, retry và quản lý tài nguyên.

## 1. “Tự gọi mình” chưa phải định nghĩa đệ quy tốt

Một hàm vô ích:

```java
static int broken(int n) {
    return broken(n);
}
```

Nó có lời gọi đệ quy nhưng không có **điều kiện dừng** và không làm dữ liệu nhỏ đi. Với Java, kết quả thường là cạn call stack thay vì thu được giá trị.

Một hàm đúng trên miền số nguyên không âm:

```java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumTo(n - 1));
}
```

Bước tính:

```text
sumTo(3)
= 3 + sumTo(2)
= 3 + (2 + sumTo(1))
= 3 + (2 + (1 + sumTo(0)))
= 3 + (2 + (1 + 0))
= 6
```

**Ba điều kiện cần xem riêng:**

- **Miền hợp lệ:** `n >= 0`.
- **Cơ sở:** `n == 0`.
- **Tiến triển:** mỗi lời gọi có `n - 1`, nhỏ hơn `n` và không xuống dưới `0` trước khi dừng.

`Math.addExact` chuyển overflow thành exception thay vì để `long` âm thầm tràn; đó là **chính sách số học cụ thể của ví dụ**, không phải đặc tính mặc định của mọi hàm đệ quy.

## 2. Hình dạng dữ liệu gợi ý cách viết hàm

Một bảng quy nạp rất hữu ích:

| Dữ liệu | Kiểu mang trường hợp cơ sở | Trường hợp có cấu trúc | Lời gọi tiếp |
| --- | --- | --- | --- |
| Số tự nhiên | `Zero` / `0` | `Successor(n)` / `n > 0` | `n - 1` |
| Danh sách liên kết | `Nil` | `Cons(head, tail)` | `tail` |
| Cây nhị phân | `Empty` | `Node(value, left, right)` | `left`, `right` |
| Biểu thức số học | `Lit(value)` | `Add(a,b)`, `Mul(a,b)`, `Neg(x)` | Các biểu thức con |
| Danh mục lồng nhau | Không có con | `Group(children)` | Mỗi phần tử của `children` |

**Điểm chung:** các constructor của dữ liệu đưa ra **mọi hình dạng có thể có**. Một hàm tổng quát phải biết cách xử lý từng hình dạng hoặc có một chủ đích rõ khi từ chối một trường hợp.

Ví dụ, `Expr` có bốn biến thể thì `evaluate` cần bốn nhánh, nhưng trong nhánh `Lit` **không gọi đệ quy**; trong `Add` và `Mul` gọi trên **hai** biểu thức con; trong `Neg` gọi **một** lần.

## 3. Đệ quy trên số tự nhiên và thước đo giảm

Hình dung số tự nhiên ở dạng quy nạp:

```text
Nat = Zero | Succ(Nat)
```

Số ba:

```text
Succ(Succ(Succ(Zero)))
```

Một phép tính ví dụ:

```text
sumNat(Zero)    = 0
sumNat(Succ(n)) = value(Succ(n)) + sumNat(n)
```

Trong Java thường dùng `int` không âm và biểu diễn bước `Succ(n)` bằng việc tăng hoặc giảm `1`, thay vì tạo một object cho mỗi số.

**Thước đo kết thúc** (*termination measure*) có thể là số tự nhiên \(n\). Khi mỗi lời gọi đi tới \(n-1\), thước đo luôn giảm và có cận dưới `0`.

Biểu diễn:

\[
m(n)=n,\qquad m(n-1)<m(n)\quad \text{với }n>0
\]

Khi đầu vào là số nguyên âm, `n-1` đi càng xa cơ sở `0`, vì vậy **phải giới hạn miền** hoặc thiết kế nhánh phù hợp với số âm. Không được mặc định mọi số `int` đều có chuỗi giảm đến `0` chỉ vì có phép `n-1`.

### Một ví dụ sai tinh vi

```java
static int badCountdown(int n) {
    if (n == 0) return 0;
    return badCountdown(n + 1); // Với n dương: đi xa cơ sở.
}
```

Nếu `n` tăng tới overflow, hành vi số nguyên có thể thay đổi, nhưng đó không phải bằng chứng kết thúc đúng. Một chứng minh dừng hợp lệ không được dựa vào overflow để “cứu” thuật toán.

## 4. Giai thừa: cơ sở, nhánh đệ quy và overflow

Định nghĩa toán học với \(n \ge 0\):

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0)
\]

Java:

```java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(
        (long) n,
        factorial(n - 1)
    );
}
```

Với `factorial(4)`:

```text
4 * factorial(3)
4 * (3 * factorial(2))
4 * (3 * (2 * factorial(1)))
4 * (3 * (2 * 1))
= 24
```

**Giới hạn số học:** `20!` còn nằm trong `long`, `21!` vượt `Long.MAX_VALUE`. Với implementation trên, `factorial(21)` ném `ArithmeticException`; không phải vì “đệ quy sai”, mà vì kiểu kết quả không đủ miền số.

Nếu cần số lớn, có thể dùng `BigInteger` với giới hạn tài nguyên và một thuật toán thích hợp. `BigInteger` giải quyết **overflow của số cố định**, không tự loại bỏ stack overflow khi độ sâu đệ quy lớn.

## 5. Ước chung lớn nhất: giảm theo dữ liệu, không nhất thiết giảm một

Thuật toán Euclid:

\[
gcd(a,b)=
\begin{cases}
a & \text{khi } b=0\\
gcd(b,a\bmod b) & \text{khi } b>0
\end{cases}
\]

Với \(a\ge0\), \(b\ge0\), không đồng thời bằng `0`:

```java
static int gcd(int a, int b) {
    if (a < 0 || b < 0 || (a == 0 && b == 0)) {
        throw new IllegalArgumentException(
            "Expected nonnegative pair, not both zero"
        );
    }
    return b == 0 ? a : gcd(b, a % b);
}
```

Chạy:

```text
gcd(48,18)
= gcd(18,12)
= gcd(12,6)
= gcd(6,0)
= 6
```

Đây cũng là đệ quy trên số, nhưng thước đo giảm là **đối số thứ hai** `b`, bởi với \(b>0\):

\[
0\le a\bmod b < b
\]

Không cần `b` giảm đúng `1` mỗi lần. Một **biến thể nguyên không âm giảm nghiêm ngặt** là đủ cho chứng minh dừng.

### Vì sao dùng `int` không âm trong ví dụ?

`Math.abs(Integer.MIN_VALUE)` vẫn âm do overflow. Giới hạn miền vào cặp không âm giúp tránh tranh cãi về cách lấy trị tuyệt đối ở trường hợp biên. Nếu API công khai muốn nhận số âm, phải **định nghĩa chính sách** và xử lý biên `MIN_VALUE` cẩn thận.

## 6. Quy nạp chứng minh kết thúc khác quy nạp chứng minh đúng

Hai câu hỏi khác nhau:

- **Termination:** thuật toán có tới cơ sở trong hữu hạn bước không?
- **Correctness:** kết quả trả về có thỏa định nghĩa toán học/nghiệp vụ không?

Ví dụ với `sumTo`:

**Kết thúc:** `n` không âm, mỗi lời gọi `n-1`, và cơ sở `n=0`.

**Đúng:** chứng minh bằng quy nạp:

- Với \(n=0\), `sumTo(0)=0`, đúng tổng của dãy rỗng.
- Giả sử `sumTo(n-1)=1+...+(n-1)`.
- Khi đó `sumTo(n)=n+sumTo(n-1)=1+...+n`, với giả định phép cộng biểu diễn được.

Một hàm có thể **kết thúc nhưng sai**:

```java
static int wrongSum(int n) {
    if (n == 0) return 0;
    return wrongSum(n - 1); // Dừng nhưng luôn trả 0.
}
```

Và một hàm có thể có **công thức kết quả hợp lý** nhưng không chạy được với input quá sâu do stack overflow. Cần tách logic toán học khỏi giới hạn môi trường thực thi.

## 7. Danh sách là kiểu tổng đệ quy

Một danh sách liên kết bất biến có cấu trúc:

```text
List<A> = Nil | Cons(A, List<A>)
```

Hai nhánh:

- `Nil`: danh sách rỗng.
- `Cons(head,tail)`: một phần tử đầu và một danh sách đuôi **nhỏ hơn**.

Ví dụ:

```text
[2, 4, 6]
= Cons(2, Cons(4, Cons(6, Nil)))
```

Đây là **kiểu tổng của một nhánh không payload và một nhánh là kiểu tích**:

\[
List(A)=1 + A\times List(A)
\]

Số `1` tượng trưng cho một giá trị `Nil`, còn `A × List(A)` là cặp `head` và `tail`.

**Thước đo:** độ dài danh sách. Với `Cons(x,xs)`, `length(xs) < length(Cons(x,xs))`, nếu dữ liệu được xây hữu hạn, không có chu trình.

### Lưu ý về Java `List`

`java.util.List` không trực tiếp là một ADT `Nil | Cons` theo API; `get(0)` và `subList` là thao tác trên một interface với nhiều implementation. Chương trình chạy độc lập bên dưới tự xây `Seq<A>` bất biến kiểu `Nil | Cons` để minh họa cấu trúc và các phép quy nạp một cách minh bạch.

## 8. Đếm phần tử: nhánh rỗng và nhánh `Cons`

Định nghĩa:

\[
length(Nil)=0
\]

\[
length(Cons(x,xs))=1+length(xs)
\]

Pseudocode:

```text
length(list):
  case Nil:
    return 0
  case Cons(head, tail):
    return 1 + length(tail)
```

`head` không cần dùng để đếm. Điều này cho thấy **đệ quy theo cấu trúc**: gọi hàm chính nó trên `tail`, không phụ thuộc giá trị đầu có lớn hay nhỏ.

Với danh sách 3 phần tử, có ba lời gọi từ `Cons` rồi một lời gọi cơ sở tại `Nil`. Số lượng bước tỉ lệ với số node, dùng **ngăn xếp lời gọi** tỉ lệ với độ dài trong Java.

### “Đệ quy đuôi” có hay không?

```text
return 1 + length(tail)
```

**không phải tail recursion**: sau khi `length(tail)` trả về còn phải cộng `1`.

Dạng accumulator:

```text
lengthAcc(list, count):
  case Nil:
    return count
  case Cons(_,tail):
    return lengthAcc(tail, count + 1)
```

là tail-recursive ở mức cú pháp, nhưng **Java không cam kết biến lời gọi đuôi thành vòng lặp**; với list sâu vẫn có thể tràn stack.

## 9. Tính tổng và phép kết hợp

Với danh sách số:

```text
sum(Nil)           = 0
sum(Cons(x, rest)) = x + sum(rest)
```

Nếu giá trị `int` và kết quả `long`, cần quyết định overflow:

```text
sum = Math.addExact((long)x, sum(rest))
```

Tổng một danh sách hữu hạn qua kiểu `long` có thể overflow nếu rất nhiều số lớn. Ví dụ đầy đủ dùng `Math.addExact` để **nêu rõ lỗi số học**.

Thay phép cộng bằng phép nhân cho tích:

```text
product(Nil) = 1
product(Cons(x,rest)) = x * product(rest)
```

Ta thấy **hình dạng đệ quy giống nhau**; chỉ đổi:

- Giá trị cơ sở (`0` hay `1`).
- Phép kết hợp (`+` hay `×`).

Đó là tiền đề của **`foldRight`**: trừu tượng hóa “giải cấu trúc list và gộp kết quả”.

## 10. `map`: thay phần tử nhưng giữ cấu trúc

Trên danh sách:

```text
map(f, Nil)            = Nil
map(f, Cons(x, rest))  = Cons(f(x), map(f, rest))
```

Ví dụ:

```text
map(x -> x * 2, [1, 2, 3])
= [2, 4, 6]
```

**Điểm quan trọng:** `map` không làm thay đổi số phần tử hoặc thứ tự list trong mô hình này; nó dựng **list mới** có phần tử được biến đổi.

Suy luận functor với các hàm **thuần và total trên miền hợp lệ**:

\[
map(id,xs)\simeq xs
\]

\[
map(g,map(f,xs))\simeq map(g\circ f,xs)
\]

Với Java thực tế, callback có thể trả `null`, mutate state, ném exception hoặc làm I/O. Khi callback có hiệu ứng, việc gộp hai vòng duyệt thành một vòng có thể đổi **thứ tự thời điểm hiệu ứng**. Các luật trên là quy tắc **mô hình giá trị**, không phải giấy phép refactor bất kỳ lambda có side effect.

## 11. `filter`: danh sách kết quả có thể ngắn hơn

Định nghĩa:

```text
filter(p, Nil) = Nil

filter(p, Cons(x,rest)):
  rest' = filter(p, rest)
  if p(x):
    Cons(x, rest')
  else:
    rest'
```

Nó giữ thứ tự tương đối của các phần tử được chọn, nhưng **không giữ độ dài**.

Trong Java, nếu predicate `p` có side effect, cách viết trên chạy `filter(rest)` **trước** `p(x)`, tức là kiểm tra predicate từ cuối lên đầu. Một vòng lặp từ trái sang phải lại có thứ tự hiệu ứng khác.

Có hai cách xử lý:

1. Giữ giả định **predicate thuần** (đúng với bối cảnh FP cơ bản); khi đó thứ tự gọi không làm thay đổi kết quả giá trị.
2. Nếu thứ tự callback quan trọng, thiết kế implementation **thực hiện `p(x)` trước khi đệ quy trên `rest`** và test behavior đầy đủ, không chỉ test danh sách trả về.

Ví dụ thực hành bên dưới chọn **thực hiện `p(x)` trước**, vừa dễ đọc, vừa hợp với thứ tự duyệt trái–phải khi callback chỉ thuần.

## 12. Từ đệ quy list tới `foldRight`

Các phép `length`, `sum`, `product`, `map` đều có dạng:

```text
f(Nil)         = z
f(Cons(x,xs))  = combine(x, f(xs))
```

Khái quát:

\[
foldRight(z,combine,Nil)=z
\]

\[
foldRight(z,combine,Cons(x,xs))
=combine(x,foldRight(z,combine,xs))
\]

Khi có `foldRight`, các phép tính được diễn đạt bằng cách **chọn `z` và `combine`**:

| Phép tính | `z` | `combine(head, foldedTail)` |
| --- | --- | --- |
| `length` | `0` | `1 + foldedTail` |
| `sum` | `0` | `head + foldedTail` |
| `product` | `1` | `head * foldedTail` |
| `copy` | `Nil` | `Cons(head, foldedTail)` |
| `map(f)` | `Nil` | `Cons(f(head), foldedTail)` |

`foldRight` đệ quy thông thường trong Java **không tự lười**: đối số `foldRight(tail)` được tính trước khi gọi `combine`. Nếu muốn dừng sớm theo short-circuit, có thể cần một hàm chuyên dụng, một dạng `Supplier` lười, hoặc chiến lược lặp; đừng mặc định `foldRight` ngừng duyệt chỉ vì phép combine bỏ qua kết quả đuôi.

## 13. Cây nhị phân là kiểu dữ liệu đệ quy nhiều nhánh

Một cây nhị phân hữu hạn:

```text
Tree<A> =
    Empty
  | Node(value: A, left: Tree<A>, right: Tree<A>)
```

Đây là **sum type** của `Empty` và `Node`, trong đó `Node` là **product** gồm giá trị và hai cây con.

Ví dụ:

```text
        8
       / \
      3  10
     / \   \
    1   6   14
```

Trong bài, để vẽ đơn giản, các nhánh con trống được **ngầm hiểu là `Empty`**. Dữ liệu thực tế tương đương:

```text
Node(
  8,
  Node(3, Node(1,Empty,Empty), Node(6,Empty,Empty)),
  Node(10, Empty, Node(14,Empty,Empty))
)
```

### Kích thước cây

```text
size(Empty)                 = 0
size(Node(value,left,right)) = 1 + size(left) + size(right)
```

So với danh sách, một `Node` chứa **hai chỗ đệ quy** thay vì một `tail`.

### Thước đo kết thúc

Dùng số node của cây `m(tree)`. Với cây hữu hạn không chu trình, mọi cây con thực sự có ít node hơn cây cha (trong một cây theo nghĩa thông thường), nên các lời gọi trên `left` và `right` tiến tới `Empty`.

**Không thể suy từ chữ ký `Node(value,left,right)` rằng heap graph không có chu trình** nếu cho phép mutable pointers hoặc reflection xây vòng. Phải giữ invariant dữ liệu **cây hữu hạn, không cycle**.

## 14. Đếm node, đếm lá và chiều cao: cùng phân rã, khác algebra

Một cây có ba phép tính cơ bản:

```text
size(Empty) = 0
size(Node(_,l,r)) = 1 + size(l) + size(r)
```

```text
height(Empty) = 0
height(Node(_,l,r)) = 1 + max(height(l), height(r))
```

```text
leafCount(Empty) = 0
leafCount(Node(_,Empty,Empty)) = 1
leafCount(Node(_,l,r)) = leafCount(l) + leafCount(r)
```

Trong bài, **chiều cao được tính theo số node trên đường dài nhất**, nên cây rỗng có chiều cao `0`, một nút đơn có chiều cao `1`.

Đối với cây ví dụ:

```text
size      = 6
height    = 3
leafCount = 3   (1, 6, 14)
```

`size` và `height` đều gọi trên hai cây con, nhưng kết hợp khác nhau: **cộng** cho kích thước, **max** cho độ cao.

### Không nhầm độ cao và số cấp/độ sâu

Một số tài liệu định nghĩa chiều cao theo số **cạnh** thay vì số node; theo cách đó cây một nút có chiều cao `0`, còn cây rỗng có thể được gán `-1`. Cả hai chính sách có thể dùng, nhưng phải **ghi rõ quy ước** trước khi đối chiếu test.

## 15. Duyệt cây: thứ tự các lời gọi ảnh hưởng kết quả

Với cây:

```text
     2
    / \
   1   3
```

Ba thứ tự DFS thường gặp:

| Kiểu duyệt | Cách xử lý | Kết quả |
| --- | --- | --- |
| Preorder | Root → Left → Right | `[2,1,3]` |
| Inorder | Left → Root → Right | `[1,2,3]` |
| Postorder | Left → Right → Root | `[1,3,2]` |

Đoạn pseudocode inorder:

```text
inorder(Empty) = []

inorder(Node(v,l,r)):
  return inorder(l) ++ [v] ++ inorder(r)
```

Nếu dùng `List` bất biến mà nối `++` bằng copy danh sách nhiều lần, chi phí có thể tăng cao. Một implementation Java thường dùng **accumulator cục bộ**:

```text
visit(left, output)
output.add(value)
visit(right, output)
```

Điều này có mutation **nằm trong phạm vi riêng**, không bị lộ ra ngoài trước khi trả snapshot; với input bất biến và không I/O, toàn bộ thao tác vẫn có thể được xem là tính toán thuần về mặt quan sát ở API.

### Khi thứ tự quan trọng

Trong FP, có thể thiết kế `mapTree` với callback thuần nên thứ tự gọi callback không ảnh hưởng kết quả. Nhưng nếu callback log hoặc ghi DB, pre/in/post order là **hành vi quan sát khác nhau**. Đừng đổi thứ tự duyệt chỉ vì công thức trông tương đương.

## 16. `contains`: đệ quy có thể ngắn mạch

Tìm một giá trị trên cây:

```text
contains(Empty,target) = false

contains(Node(value,left,right),target) =
   value == target
   OR contains(left,target)
   OR contains(right,target)
```

Nếu dùng toán tử `||` của Java, phép đánh giá **ngắn mạch**: tìm thấy ở root thì không gọi cây con; tìm thấy ở left thì không cần right.

Độ phức tạp:

- Trường hợp tốt nhất: \(O(1)\) khi thấy ngay root.
- Trường hợp xấu nhất: \(O(n)\) khi phải duyệt tất cả node.
- Bộ nhớ stack: \(O(h)\) theo chiều cao `h`.

Ở đây `contains` là **tìm kiếm cây tổng quát**, không giả định thứ tự nhị phân tìm kiếm. Nếu `Tree` là binary search tree có invariant thứ tự rõ, có thể chọn một nhánh để giảm số node phải duyệt; nhưng đó là **thuật toán khác, cần giữ invariant riêng**.

## 17. `mapTree`: thay mọi giá trị nhưng giữ hình dạng

Định nghĩa:

```text
mapTree(f, Empty) = Empty

mapTree(f, Node(v,l,r)) =
  Node(f(v), mapTree(f,l), mapTree(f,r))
```

Với cây số:

```text
       2                 20
      / \      ×10      /  \
     1   3    ---->   10  30
```

Kết quả có **cùng hình dạng** và số node; chỉ thay giá trị node.

Với các hàm thuần `f`, `g` trên miền hợp lệ, có hai tính chất mô hình:

\[
mapTree(id,t) \simeq t
\]

\[
mapTree(g,mapTree(f,t))
\simeq mapTree(g\circ f,t)
\]

Đây là ý tưởng Functor của kiểu dữ liệu dạng cây. Nhưng **một tree có nhiều cấu trúc khác nhau trong ngôn ngữ thực**, không phải API nào tên `map` cũng áp dụng cùng chiến lược traversal. Luật xét **hình dạng và giá trị**, không hứa identity của các node object giữ nguyên.

## 18. `foldTree`: tổng quát hóa đệ quy cây

Tương tự `foldRight` cho danh sách:

```text
foldTree(z, combine, Empty) = z

foldTree(z, combine, Node(v,l,r)) =
    combine(v,
            foldTree(z, combine, l),
            foldTree(z, combine, r))
```

Với `combine : (A,B,B) -> B` và `z : B`:

```text
size:
  z = 0
  combine = (value, leftSize, rightSize) ->
      1 + leftSize + rightSize

height:
  z = 0
  combine = (value, leftHeight, rightHeight) ->
      1 + max(leftHeight, rightHeight)

sumTree:
  z = 0
  combine = (value, leftSum, rightSum) ->
      value + leftSum + rightSum
```

**Không phải mọi phép tính trên cây đều dùng fold eager thuận tiện.** Một phép `contains` muốn dừng ở root hoặc left có thể phải xử lý lazy để không duyệt phần còn lại. `foldTree` với các kết quả đệ quy được tính trước `combine` sẽ **duyệt toàn bộ cây**, ngay cả khi `combine` có thể trả `true` sớm.

### `foldTree` không tự giải quyết cây khổng lồ

Độ sâu lời gọi phụ thuộc chiều cao cây. Cây cân bằng có \(h=O(\log n)\) khi cân bằng theo kích thước phù hợp; cây lệch thành chuỗi có \(h=O(n)\). Trong Java, stack overflow phụ thuộc độ sâu, không chỉ tổng số node.

## 19. Từ danh sách/cây đến kiểu tổng đệ quy

Một biểu thức số học đơn giản:

```text
Expr =
    Lit(value: Long)
  | Add(left: Expr, right: Expr)
  | Mul(left: Expr, right: Expr)
  | Neg(child: Expr)
```

Đây là **kiểu tổng đệ quy**. `Lit` không chứa con; `Add` và `Mul` có hai con; `Neg` có một con.

Ví dụ biểu thức:

\[
(2+3)\times(-4)
\]

Dạng cây cú pháp trừu tượng (*abstract syntax tree*, AST):

```text
             Mul
            /   \
          Add    Neg
         /  \      \
       Lit2 Lit3    Lit4
```

Đánh giá:

```text
eval(Lit(2)) = 2
eval(Add(a,b)) = eval(a) + eval(b)
eval(Mul(a,b)) = eval(a) * eval(b)
eval(Neg(x)) = -eval(x)
```

Ở đây mọi phép đều có thể được thực hiện bằng `Math.addExact`, `Math.multiplyExact`, `Math.negateExact` để **báo overflow thay vì âm thầm tràn `long`**.

### Kiểu tổng định hướng hàm xử lý

Vì `Expr` có bốn constructor, `eval` phải có một nhánh cho từng constructor. Bổ sung `Div(left,right)` không chỉ là thêm một class: cần quyết định chia cho `0`, làm tròn và cập nhật mọi nơi xử lý AST, bao gồm `eval`, `render`, formatter và tests.

Trong Java 8, **Visitor** hoặc một method `match` cho từng nhánh giúp lộ các trường hợp rõ hơn so với một chuỗi `if (obj instanceof ...)` rải rác.

## 20. Cấu trúc đệ quy nằm ở biến thể, không nằm ở tên kiểu

Một `Result<T,E>` đơn giản:

```text
Result<T,E> = Ok(T) | Err(E)
```

là một **sum type** nhưng chưa nhất thiết đệ quy. Một kiểu tổng chỉ trở thành **đệ quy** khi một hoặc nhiều variant chứa chính kiểu ấy (trực tiếp hoặc gián tiếp).

Ví dụ:

```text
FileNode =
    File(name, size)
  | Directory(name, List<FileNode>)
```

`Directory` chứa danh sách `FileNode`, nên đây là cấu trúc đệ quy.

Một cấu trúc **có nhánh nhưng không tự chứa kiểu** như:

```text
Contact = Email(address) | Phone(number)
```

không đòi đệ quy để xử lý một giá trị duy nhất; chỉ cần match từng nhánh.

### Khi gặp kiểu tổng có nhiều tầng

Ví dụ tổ chức:

```text
Widget =
   Text(text)
 | Container(List<Widget>)
 | Link(url, Widget)
```

Tư duy:

```text
render(Text)      -> xử lý payload text
render(Container) -> render từng Widget trong list
render(Link)      -> render Widget con cùng URL
```

**Tập biến thể cho biết có thể gặp những trường hợp gì; vị trí `Widget` xuất hiện bên trong mỗi biến thể cho biết nên đệ quy ở đâu.**

## 21. Đệ quy trên ADT: dùng `match` như một phép phân tích cấu trúc

Trong Java 8 có thể xây:

```java
abstract static class Expr {
    interface Cases<R> {
        R lit(long value);
        R add(Expr left, Expr right);
        R mul(Expr left, Expr right);
        R neg(Expr child);
    }

    abstract <R> R match(Cases<R> handlers);
}
```

Đây là đoạn kiểu minh họa nằm trong một lớp chứa; chưa có các biến thể và factory. Chương trình đầy đủ sẽ tạo các nhánh private và `match` thực thi cụ thể.

Một visitor đánh giá biểu thức:

```java
static long evaluate(Expr expr) {
    return expr.match(new Expr.Cases<Long>() {
        public Long lit(long v) {
            return v;
        }

        public Long add(Expr l, Expr r) {
            return Math.addExact(evaluate(l), evaluate(r));
        }

        public Long mul(Expr l, Expr r) {
            return Math.multiplyExact(evaluate(l), evaluate(r));
        }

        public Long neg(Expr child) {
            return Math.negateExact(evaluate(child));
        }
    });
}
```

Mỗi callback xử lý **một constructor**, và chỉ gọi đệ quy trên **những thành phần có kiểu `Expr`**. Đây là kỹ thuật *structural recursion*.

### Visitor và tính đầy đủ nhánh

Nếu interface `Cases<R>` có thêm nhánh `div`, các anonymous visitor cũ sẽ không cài đủ method và biên dịch có thể báo lỗi. Nhờ vậy việc mở rộng cú pháp làm lộ những hàm cần cập nhật.

Không nhầm **exhaustive handling** với **chứng minh correctness**: đủ bốn handler không bảo đảm phép nhân/cộng đúng hoặc đã xử lý overflow.

## 22. Đệ quy qua kiểu tích và kiểu tổng: một khuôn mẫu chung

Phần nhánh `Node` của cây là một product:

```text
Node(value, left, right)
```

nhưng toàn bộ `Tree` là tổng:

```text
Tree = Empty | Node(...)
```

Tương tự với AST:

```text
Expr =
    Lit(Long)
  | Add(Expr,Expr)
  | Mul(Expr,Expr)
  | Neg(Expr)
```

Một cách phân tích:

1. **Sum:** chọn một nhánh `case`.
2. **Product:** xem các field của nhánh đó.
3. **Recursive positions:** gọi lại hàm trên field cùng kiểu dữ liệu (hoặc cấu trúc chứa nó).
4. **Algebra:** kết hợp kết quả con với dữ liệu local.

```mermaid
flowchart TD
  A["Giá trị thuộc kiểu tổng đệ quy"] --> B{"Constructor nào?"}
  B -->|Không có con| C["Trả base result"]
  B -->|Có một con| D["Đệ quy trên một subvalue"]
  B -->|Có nhiều con| E["Đệ quy trên các subvalue"]
  D --> F["Gộp kết quả theo constructor"]
  E --> F
  C --> G["Kết quả"]
  F --> G
```

Đây là cách chuyển từ viết một hàm “tự gọi” tùy tiện sang **viết hàm bám theo cấu trúc kiểu**.

## 23. Một hàm đệ quy đúng kiểu vẫn có thể thiếu điều kiện dừng

Xét một cấu trúc mutable:

```java
final class MutableNode {
    MutableNode next;
}
```

Có thể tạo:

```java
MutableNode a = new MutableNode();
a.next = a;
```

Lúc đó `count(a)` gọi `count(a.next)` không bao giờ tới null dù code có nhánh cơ sở. Dữ liệu thực tế là **đồ thị có chu trình**, không phải linked list hữu hạn.

### Thước đo hợp lệ cho dữ liệu đệ quy

| Dữ liệu | Thước đo ứng viên | Điều kiện |
| --- | --- | --- |
| Số | `n` | Không âm và giảm |
| List | Số node còn lại | Hữu hạn, không cycle |
| Tree | Số node hoặc chiều cao | Hữu hạn, không cycle |
| AST | Số constructor/node | Mọi child là subexpression thực sự |
| Directory filesystem | Số mục chưa thăm | Có thể gặp symlink/cycle; cần visited set |
| Đồ thị | Số đỉnh chưa xử lý | Phải quản lý visited/cycle |

Nếu dữ liệu không còn thuộc **cấu trúc quy nạp hữu hạn**, không thể lấy công thức của list/tree để chứng minh dừng. Cần thuật toán duyệt đồ thị với **visited identity/key**, giới hạn độ sâu hoặc cơ chế phát hiện chu trình.

## 24. Quy nạp cấu trúc: chứng minh hàm trên list/cây

Với `length`:

**Cơ sở:** `Nil` có độ dài `0`, implementation trả `0`.

**Bước quy nạp:** giả sử `length(xs)` đúng. Với `Cons(head,xs)`, định nghĩa độ dài là `1+length(xs)`, code trả đúng công thức đó. Vì mọi list hữu hạn được xây từ `Nil` và `Cons`, suy ra `length` đúng với mọi list hợp lệ, trong giới hạn số học đã chọn.

Với `size(tree)`:

- `Empty` có 0 node.
- Giả sử `size(left)` và `size(right)` đúng với hai cây con.
- `Node(value,left,right)` có 1 node gốc và toàn bộ node của hai cây con, nên `1 + size(left) + size(right)` là đúng.

Đây là **quy nạp cấu trúc**: giả thiết quy nạp áp dụng cho từng **thành phần đệ quy nhỏ hơn**, không chỉ cho `n-1`.

### Chứng minh tương thích với luật dữ liệu

Một thuộc tính có thể cần chứng minh:

\[
size(mapTree(f,t))=size(t)
\]

- Với `Empty`, `mapTree` vẫn `Empty`.
- Với `Node`, `mapTree` dựng một node và hai cây con đã map; theo giả thiết size của hai cây con không đổi, size toàn cây không đổi.

Đây là một ví dụ cách kiểm chứng luật của phép `map` mà không cần chạy mọi giá trị có thể có.

## 25. Chương trình Java 8 hoàn chỉnh: `RecursionDataDemo.java`

Chương trình sau tập hợp **bốn bài toán đệ quy** trong một file:

- **Số:** `sumTo`, `factorial`, `gcd`.
- **Danh sách quy nạp:** `Seq<T> = Nil | Cons(head,tail)`, `length`, `sum`, `map`, `filter`, `foldRight`, `foldLeftIter`.
- **Cây:** `Tree<T> = Empty | Node(value,left,right)`, `size`, `height`, `sum`, `contains`, `mapTree`, `inorder`, `foldTree`.
- **Kiểu tổng đệ quy:** `Expr = Lit | Add | Mul | Neg`, Visitor để tính giá trị và diễn giải cấu trúc.

Chương trình dùng những value object chỉ có field `final` và không cho phép `null` ở vị trí cần thiết. Hàm `toList`/`inorder` sử dụng bộ tích lũy **cục bộ** và trả list không sửa được: caller không nhìn thấy một trạng thái trung gian bị mutate.

Lưu nguyên thành `RecursionDataDemo.java`, biên dịch và chạy trên **JDK 8+**:

```text
javac RecursionDataDemo.java
java RecursionDataDemo
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class RecursionDataDemo {

    private RecursionDataDemo() { }

    // -------------------------------------------------
    // 1. Number recursion
    // -------------------------------------------------

    static long sumTo(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }
        if (n == 0) {
            return 0L;
        }
        return Math.addExact((long) n, sumTo(n - 1));
    }

    static long factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("negative n");
        }
        if (n <= 1) {
            return 1L;
        }
        return Math.multiplyExact(
            (long) n,
            factorial(n - 1)
        );
    }

    static int gcd(int a, int b) {
        if (a < 0 || b < 0 || (a == 0 && b == 0)) {
            throw new IllegalArgumentException(
                "Nonnegative arguments, not both zero"
            );
        }
        return b == 0 ? a : gcd(b, a % b);
    }

    // -------------------------------------------------
    // 2. Immutable recursive list: Nil | Cons
    // -------------------------------------------------

    static abstract class Seq<A> {
        private Seq() { }

        abstract <R> R match(
            Supplier<R> onNil,
            BiFunction<A, Seq<A>, R> onCons
        );

        static <A> Seq<A> nil() {
            return new Nil<>();
        }

        static <A> Seq<A> cons(
            A head,
            Seq<A> tail
        ) {
            return new Cons<>(
                Objects.requireNonNull(head, "head"),
                Objects.requireNonNull(tail, "tail")
            );
        }

        private static final class Nil<A> extends Seq<A> {
            @Override
            <R> R match(
                Supplier<R> onNil,
                BiFunction<A, Seq<A>, R> onCons
            ) {
                return onNil.get();
            }
        }

        private static final class Cons<A> extends Seq<A> {
            final A head;
            final Seq<A> tail;

            private Cons(A head, Seq<A> tail) {
                this.head = head;
                this.tail = tail;
            }

            @Override
            <R> R match(
                Supplier<R> onNil,
                BiFunction<A, Seq<A>, R> onCons
            ) {
                return onCons.apply(head, tail);
            }
        }
    }

    static <A, R> R foldRight(
        Seq<A> source,
        R zero,
        BiFunction<A, R, R> combine
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(combine);

        return source.match(
            () -> zero,
            (head, tail) -> combine.apply(
                head,
                foldRight(tail, zero, combine)
            )
        );
    }

    static int length(Seq<?> source) {
        return source.match(
            () -> 0,
            (head, tail) ->
                Math.addExact(1, length(tail))
        );
    }

    static long sum(Seq<Integer> source) {
        return foldRight(
            source,
            0L,
            (head, tailSum) ->
                Math.addExact((long) head, tailSum)
        );
    }

    static <A, B> Seq<B> mapSeq(
        Seq<A> source,
        Function<A, B> mapper
    ) {
        Objects.requireNonNull(mapper);

        return source.match(
            () -> Seq.<B>nil(),
            (head, tail) -> Seq.cons(
                mapper.apply(head),
                mapSeq(tail, mapper)
            )
        );
    }

    static <A> Seq<A> filterSeq(
        Seq<A> source,
        Predicate<A> predicate
    ) {
        Objects.requireNonNull(predicate);

        return source.match(
            () -> Seq.<A>nil(),
            (head, tail) -> {
                // Predicate ở đầu chạy trước lời gọi đệ quy.
                boolean keep = predicate.test(head);
                Seq<A> filteredTail =
                    filterSeq(tail, predicate);
                return keep
                    ? Seq.cons(head, filteredTail)
                    : filteredTail;
            }
        );
    }

    // Một fold lặp: không tăng độ sâu Java call stack.
    static <A, R> R foldLeftIter(
        Seq<A> source,
        R zero,
        BiFunction<R, A, R> combine
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(combine);

        R accumulator = zero;
        Seq<A> cursor = source;

        while (cursor instanceof Seq.Cons<?>) {
            Seq.Cons<A> current = (Seq.Cons<A>) cursor;
            accumulator = combine.apply(
                accumulator,
                current.head
            );
            cursor = current.tail;
        }

        return accumulator;
    }

    // Dùng vòng lặp chỉ để dựng và trình bày kết quả.
    static <A> List<A> toList(Seq<A> source) {
        List<A> result = new ArrayList<>();
        Seq<A> cursor = source;

        while (cursor instanceof Seq.Cons<?>) {
            Seq.Cons<A> current = (Seq.Cons<A>) cursor;
            result.add(current.head);
            cursor = current.tail;
        }

        return Collections.unmodifiableList(result);
    }

    static Seq<Integer> seqOf(int... values) {
        Seq<Integer> result = Seq.nil();

        for (int i = values.length - 1; i >= 0; i--) {
            result = Seq.cons(values[i], result);
        }

        return result;
    }

    // -------------------------------------------------
    // 3. Immutable binary tree
    // -------------------------------------------------

    @FunctionalInterface
    interface TriFunction<A, B, C, R> {
        R apply(A first, B second, C third);
    }

    static abstract class Tree<A> {
        private Tree() { }

        abstract <R> R match(
            Supplier<R> onEmpty,
            TriFunction<A, Tree<A>, Tree<A>, R> onNode
        );

        static <A> Tree<A> empty() {
            return new Empty<>();
        }

        static <A> Tree<A> node(
            A value,
            Tree<A> left,
            Tree<A> right
        ) {
            return new Node<>(
                Objects.requireNonNull(value, "value"),
                Objects.requireNonNull(left, "left"),
                Objects.requireNonNull(right, "right")
            );
        }

        private static final class Empty<A> extends Tree<A> {
            @Override
            <R> R match(
                Supplier<R> onEmpty,
                TriFunction<A, Tree<A>, Tree<A>, R> onNode
            ) {
                return onEmpty.get();
            }
        }

        private static final class Node<A> extends Tree<A> {
            final A value;
            final Tree<A> left;
            final Tree<A> right;

            private Node(
                A value,
                Tree<A> left,
                Tree<A> right
            ) {
                this.value = value;
                this.left = left;
                this.right = right;
            }

            @Override
            <R> R match(
                Supplier<R> onEmpty,
                TriFunction<A, Tree<A>, Tree<A>, R> onNode
            ) {
                return onNode.apply(value, left, right);
            }
        }
    }

    static <A, R> R foldTree(
        Tree<A> tree,
        R emptyResult,
        TriFunction<A, R, R, R> combine
    ) {
        Objects.requireNonNull(tree);
        Objects.requireNonNull(combine);

        return tree.match(
            () -> emptyResult,
            (value, left, right) -> combine.apply(
                value,
                foldTree(left, emptyResult, combine),
                foldTree(right, emptyResult, combine)
            )
        );
    }

    static int size(Tree<?> tree) {
        return foldTree(
            tree,
            0,
            (value, leftSize, rightSize) ->
                Math.addExact(
                    1,
                    Math.addExact(leftSize, rightSize)
                )
        );
    }

    static int height(Tree<?> tree) {
        return foldTree(
            tree,
            0,
            (value, leftHeight, rightHeight) ->
                Math.addExact(
                    1,
                    Math.max(leftHeight, rightHeight)
                )
        );
    }

    static long sumTree(Tree<Integer> tree) {
        return foldTree(
            tree,
            0L,
            (value, leftSum, rightSum) ->
                Math.addExact(
                    (long) value,
                    Math.addExact(leftSum, rightSum)
                )
        );
    }

    static boolean contains(
        Tree<Integer> tree,
        int sought
    ) {
        return tree.match(
            () -> false,
            (value, left, right) ->
                value == sought
                    || contains(left, sought)
                    || contains(right, sought)
        );
    }

    static <A, B> Tree<B> mapTree(
        Tree<A> source,
        Function<A, B> mapper
    ) {
        Objects.requireNonNull(mapper);

        return source.match(
            () -> Tree.<B>empty(),
            (value, left, right) ->
                Tree.node(
                    mapper.apply(value),
                    mapTree(left, mapper),
                    mapTree(right, mapper)
                )
        );
    }

    static <A> void appendInorder(
        Tree<A> tree,
        List<A> output
    ) {
        tree.<Void>match(
            () -> null,
            (value, left, right) -> {
                appendInorder(left, output);
                output.add(value);
                appendInorder(right, output);
                return null;
            }
        );
    }

    static <A> List<A> inorder(Tree<A> tree) {
        List<A> output = new ArrayList<>();
        appendInorder(tree, output);
        return Collections.unmodifiableList(output);
    }

    // -------------------------------------------------
    // 4. Recursive sum type: expression AST
    // -------------------------------------------------

    static abstract class Expr {
        private Expr() { }

        interface Cases<R> {
            R lit(long value);
            R add(Expr left, Expr right);
            R mul(Expr left, Expr right);
            R neg(Expr child);
        }

        abstract <R> R match(Cases<R> cases);

        static Expr lit(long value) {
            return new Lit(value);
        }

        static Expr add(Expr left, Expr right) {
            return new Add(left, right);
        }

        static Expr mul(Expr left, Expr right) {
            return new Mul(left, right);
        }

        static Expr neg(Expr child) {
            return new Neg(child);
        }

        private static final class Lit extends Expr {
            final long value;

            private Lit(long value) {
                this.value = value;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.lit(value);
            }
        }

        private static final class Add extends Expr {
            final Expr left;
            final Expr right;

            private Add(Expr left, Expr right) {
                this.left = Objects.requireNonNull(left);
                this.right = Objects.requireNonNull(right);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.add(left, right);
            }
        }

        private static final class Mul extends Expr {
            final Expr left;
            final Expr right;

            private Mul(Expr left, Expr right) {
                this.left = Objects.requireNonNull(left);
                this.right = Objects.requireNonNull(right);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.mul(left, right);
            }
        }

        private static final class Neg extends Expr {
            final Expr child;

            private Neg(Expr child) {
                this.child = Objects.requireNonNull(child);
            }

            @Override
            <R> R match(Cases<R> cases) {
                return cases.neg(child);
            }
        }
    }

    static long evaluate(Expr expr) {
        Objects.requireNonNull(expr);

        return expr.match(new Expr.Cases<Long>() {
            @Override
            public Long lit(long value) {
                return value;
            }

            @Override
            public Long add(Expr left, Expr right) {
                return Math.addExact(
                    evaluate(left),
                    evaluate(right)
                );
            }

            @Override
            public Long mul(Expr left, Expr right) {
                return Math.multiplyExact(
                    evaluate(left),
                    evaluate(right)
                );
            }

            @Override
            public Long neg(Expr child) {
                return Math.negateExact(
                    evaluate(child)
                );
            }
        });
    }

    static String render(Expr expr) {
        Objects.requireNonNull(expr);

        return expr.match(new Expr.Cases<String>() {
            @Override
            public String lit(long value) {
                return Long.toString(value);
            }

            @Override
            public String add(Expr left, Expr right) {
                return "(" + render(left)
                    + " + " + render(right) + ")";
            }

            @Override
            public String mul(Expr left, Expr right) {
                return "(" + render(left)
                    + " * " + render(right) + ")";
            }

            @Override
            public String neg(Expr child) {
                return "(-" + render(child) + ")";
            }
        });
    }

    // -------------------------------------------------
    // 5. Runnable checks
    // -------------------------------------------------

    static int checks = 0;

    static void require(
        boolean condition,
        String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
        checks++;
    }

    static void requireLong(
        long expected,
        long actual,
        String label
    ) {
        require(expected == actual,
            label + ": expected=" + expected
                + ", actual=" + actual);
    }

    public static void main(String[] args) {
        requireLong(0L, sumTo(0), "sumTo zero");
        requireLong(10L, sumTo(4), "sumTo four");
        requireLong(1L, factorial(0), "factorial zero");
        requireLong(120L, factorial(5), "factorial five");
        requireLong(6L, gcd(48, 18), "gcd");
        requireLong(5L, gcd(0, 5), "gcd zero");

        Seq<Integer> list = seqOf(2, 4, 6);
        require(length(list) == 3, "list length");
        requireLong(12L, sum(list), "list sum");

        require(
            toList(mapSeq(list, n -> n * 3))
                .equals(Arrays.asList(6, 12, 18)),
            "mapSeq"
        );

        require(
            toList(filterSeq(list, n -> n >= 4))
                .equals(Arrays.asList(4, 6)),
            "filterSeq"
        );

        require(
            toList(list).equals(Arrays.asList(2, 4, 6)),
            "original list unchanged"
        );

        requireLong(
            12L,
            foldLeftIter(list, 0L,
                (acc, n) -> Math.addExact(acc, (long) n)),
            "iterative foldLeft"
        );

        require(length(Seq.<Integer>nil()) == 0,
            "empty list length");

        Tree<Integer> empty = Tree.empty();
        Tree<Integer> tree = Tree.node(
            8,
            Tree.node(
                3,
                Tree.node(
                    1,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                ),
                Tree.node(
                    6,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                )
            ),
            Tree.node(
                10,
                Tree.<Integer>empty(),
                Tree.node(
                    14,
                    Tree.<Integer>empty(),
                    Tree.<Integer>empty()
                )
            )
        );

        require(size(empty) == 0, "empty tree size");
        require(height(empty) == 0, "empty tree height");
        require(size(tree) == 6, "tree size");
        require(height(tree) == 3, "tree height");
        requireLong(42L, sumTree(tree), "tree sum");
        require(contains(tree, 14), "contains 14");
        require(!contains(tree, 99), "does not contain 99");

        require(
            inorder(tree).equals(
                Arrays.asList(1, 3, 6, 8, 10, 14)
            ),
            "inorder"
        );

        require(
            inorder(mapTree(tree, n -> n * 2)).equals(
                Arrays.asList(2, 6, 12, 16, 20, 28)
            ),
            "mapTree"
        );

        require(size(tree) == 6, "original tree unchanged");

        Expr expression = Expr.mul(
            Expr.add(Expr.lit(2), Expr.lit(3)),
            Expr.neg(Expr.lit(4))
        );

        requireLong(
            -20L,
            evaluate(expression),
            "recursive AST evaluation"
        );

        require(
            render(expression).equals(
                "((2 + 3) * (-4))"
            ),
            "AST rendering"
        );

        boolean factorialOverflow = false;
        try {
            factorial(21);
        } catch (ArithmeticException expected) {
            factorialOverflow = true;
        }
        require(factorialOverflow, "factorial overflow");

        boolean expressionOverflow = false;
        try {
            evaluate(Expr.add(
                Expr.lit(Long.MAX_VALUE),
                Expr.lit(1)
            ));
        } catch (ArithmeticException expected) {
            expressionOverflow = true;
        }
        require(expressionOverflow, "AST overflow");

        System.out.println(
            "Numbers: sumTo(4)=" + sumTo(4)
                + ", factorial(5)=" + factorial(5)
                + ", gcd(48,18)=" + gcd(48, 18)
        );
        System.out.println("List: " + toList(list));
        System.out.println(
            "Tree inorder: " + inorder(tree)
        );
        System.out.println(
            "Expression: " + render(expression)
                + " = " + evaluate(expression)
        );
        System.out.println(
            "All recursion checks passed: " + checks
        );
    }
}
```

### Kết quả dự kiến

```text
Numbers: sumTo(4)=10, factorial(5)=120, gcd(48,18)=6
List: [2, 4, 6]
Tree inorder: [1, 3, 6, 8, 10, 14]
Expression: ((2 + 3) * (-4)) = -20
All recursion checks passed: 27
```

Tổng số kiểm tra trong chương trình là **27**, gồm các phép tính bình thường, cấu trúc rỗng, cây nhiều tầng, giữ nguyên dữ liệu nguồn và lỗi overflow.

**Giới hạn của demo:** dữ liệu dựng trong `main` nhỏ và hữu hạn, nên độ sâu stack thấp. Điều này **không** có nghĩa các hàm `length`, `foldRight`, `foldTree`, `mapTree` hoặc `evaluate` đã an toàn cho input hàng triệu node. Các hàm dùng call stack Java theo độ sâu cấu trúc. Chúng cũng chưa nhận input JSON hoặc tự xử lý graph có chu trình.

## 26. Đọc một call stack trên danh sách

Với:

```text
length(Cons(2, Cons(4, Cons(6, Nil))))
```

sơ đồ:

```mermaid
flowchart TD
    A["length([2,4,6])"] --> B["1 + length([4,6])"]
    B --> C["1 + length([6])"]
    C --> D["1 + length([])"]
    D --> E["0: base case"]
    E --> F["1 cho [6]"]
    F --> G["2 cho [4,6]"]
    G --> H["3 cho [2,4,6]"]
```

Các lời gọi phải **đợi kết quả của phần đuôi** trước khi cộng `1`. Trong Java, mỗi frame chưa trả về chiếm tài nguyên stack cho tới khi lời gọi con hoàn tất.

### Đệ quy và phép tính ngăn xếp không phải cùng một thứ

Ở góc nhìn *denotational semantics*, ta có thể định nghĩa `length` bằng phương trình quy nạp. Nhưng ở góc nhìn runtime Java, việc thực hiện công thức ấy bằng method calls đệ quy mang giới hạn bộ nhớ stack.

Có thể giữ **mô hình đệ quy** để chứng minh và chọn **vòng lặp** để thực thi một danh sách dài. Đây không phải từ bỏ FP; một hàm lặp trên dữ liệu bất biến, dùng accumulator cục bộ và trả giá trị có thể vẫn không có side effect quan sát từ bên ngoài.

## 27. Các thuật toán này có giá bao nhiêu?

Giả sử `n` là số phần tử/node, `h` là chiều cao cây, và `m` là số node của AST:

| Thuật toán | Thời gian | Stack | Bộ nhớ kết quả phụ |
| --- | --- | --- | --- |
| `sumTo(n)` | \(O(n)\) | \(O(n)\) | \(O(1)\) ngoài stack |
| `factorial(n)` | \(O(n)\) | \(O(n)\) | \(O(1)\) ngoài stack |
| `gcd(a,b)` | \(O(\log \max(a,b))\) trong giới hạn chuẩn | \(O(\log \max(a,b))\) | \(O(1)\) ngoài stack |
| `length(list)` | \(O(n)\) | \(O(n)\) | \(O(1)\) ngoài stack |
| `sum(list)` qua foldRight | \(O(n)\) | \(O(n)\) | \(O(1)\) ngoài stack |
| `mapSeq` | \(O(n)\) | \(O(n)\) | \(O(n)\) cho list mới |
| `filterSeq` | \(O(n)\) | \(O(n)\) | \(O(k)\) cho \(k\) phần tử giữ |
| `foldLeftIter` | \(O(n)\) | \(O(1)\) | Tùy accumulator |
| `size(tree)` | \(O(n)\) | \(O(h)\) | \(O(1)\) ngoài stack |
| `height(tree)` | \(O(n)\) | \(O(h)\) | \(O(1)\) ngoài stack |
| `mapTree` | \(O(n)\) | \(O(h)\) | \(O(n)\) cho cây mới |
| `contains(tree)` | \(O(n)\) trường hợp xấu nhất | \(O(h)\) | \(O(1)\) ngoài stack |
| `inorder` | \(O(n)\) | \(O(h)\) | \(O(n)\) cho list kết quả |
| `evaluate(AST)` | \(O(m)\) | \(O(h)\) | \(O(1)\) ngoài stack |

Các ước lượng trên giả định **mỗi node được duyệt một lần**, thao tác trên giá trị đơn giản có chi phí hằng số, đồ thị không có chu trình và không có hiện tượng chép cây/danh sách lớn trong mỗi bước.

**Lưu ý về `gcd`:** số bước Euclid có giới hạn logarit theo giá trị đầu vào, không tỉ lệ với chính giá trị `a`; bảng giả định số nguyên không âm và `%` có chi phí hằng số ở cấp `int`.

**Chi phí ẩn:** implementation dùng Visitor trong Java có thể tạo anonymous-class object mỗi lần đệ quy, và `Long` generic có thể boxing. Đây là chi tiết performance cần **benchmark/profiler** với JVM thực, không suy ra từ độ phức tạp Big-O đơn thuần.

## 28. Đệ quy đuôi và giới hạn của Java

Một hàm là **tail-recursive** nếu lời gọi đệ quy là **việc cuối cùng phải làm** trên đường tính tương ứng.

Không phải đệ quy đuôi:

```java
static long sumTo(int n) {
    if (n == 0) return 0L;
    return n + sumTo(n - 1); // Sau lời gọi còn cộng n.
}
```

Có dạng đệ quy đuôi:

```java
static long sumToTail(int n, long acc) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n == 0) {
        return acc;
    }
    return sumToTail(
        n - 1,
        Math.addExact(acc, (long) n)
    );
}
```

Ở lời gọi cuối, tất cả phép cộng đã được thực hiện trước khi hàm con được gọi; không còn phép tính nào cần chờ sau khi hàm con trả giá trị.

**Nhưng Java 8–21 không bảo đảm tối ưu tail calls** thành nhảy/vòng lặp. Trình biên dịch/JVM có thể tối ưu một số trường hợp theo chi tiết implementation, song chương trình **không được dựa vào điều đó như contract**. Với `n` đủ lớn, `sumToTail` vẫn có nguy cơ `StackOverflowError`.

### Vòng lặp tương đương về giá trị với input phù hợp

```java
static long sumToLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    long acc = 0L;
    for (int value = n; value > 0; value--) {
        acc = Math.addExact(acc, (long) value);
    }
    return acc;
}
```

Bản lặp dùng bộ nhớ call stack \(O(1)\). Đây là ví dụ **mutation cục bộ, không nhìn thấy từ bên ngoài**. Dưới góc độ API, nếu không có hiệu ứng ngoài và không overflow, cùng `n` cho cùng kết quả.

**Không chỉ thay mọi phép đệ quy bằng vòng lặp mà không so điều kiện lỗi:** một phiên bản dùng `+` mặc định (tràn im lặng) không tương đương một phiên bản dùng `Math.addExact` trên các input quá miền.

## 29. Danh sách dài: foldRight đệ quy và foldLeft lặp

Cùng tính tổng:

```java
long totalRight = foldRight(
    values,
    0L,
    (head, tailSum) ->
        Math.addExact((long) head, tailSum)
);
```

hoặc:

```java
long totalLeft = foldLeftIter(
    values,
    0L,
    (acc, value) ->
        Math.addExact(acc, (long) value)
);
```

Với danh sách nhỏ có tổng biểu diễn được, hai cách cho cùng giá trị. Nhưng:

- `foldRight` với `Seq` trong bài gọi đệ quy qua **mọi phần tử**, sâu \(O(n)\).
- `foldLeftIter` xử lý theo vòng `while`, stack \(O(1)\).
- Thứ tự gộp là khác: `foldRight` kết hợp theo phải, `foldLeft` kết hợp theo trái.

Với phép cộng số nguyên không overflow, khác biệt cách nhóm không đổi kết quả. Với **phép trừ**, nối chuỗi, floating-point, callback có side effect hoặc phép tính ném exception khi overflow, thứ tự/kết quả có thể khác.

Ví dụ về phép trừ:

```text
foldRight(0, subtract, [1,2,3])
    = 1 - (2 - (3 - 0)) = 2

foldLeft(0, subtract, [1,2,3])
    = ((0 - 1) - 2) - 3 = -6
```

**Không được đổi foldRight thành foldLeft chỉ vì muốn an toàn stack** trừ khi đã chứng minh phép gộp cùng semantics trên miền input được chấp nhận.

## 30. Tree sâu: stack tường minh thay cho call stack

Cây cân bằng có chiều cao thấp hơn cây dạng chuỗi rất nhiều. Một cây **lệch hoàn toàn** có thể chứa hàng trăm nghìn node nhưng chiều cao cũng hàng trăm nghìn:

```text
Node(1)
  -> left Node(2)
      -> left Node(3)
          -> ...
```

`size(tree)` đệ quy cần một call frame cho mỗi mức trước khi tới `Empty`. Có thể dùng **stack tự quản lý** bằng `Deque`:

```java
static int sizeIter(Tree<?> root) {
    Deque<Tree<?>> pending = new ArrayDeque<>();
    pending.push(root);

    int count = 0;

    while (!pending.isEmpty()) {
        Tree<?> current = pending.pop();

        if (current instanceof Tree.Node<?>) {
            Tree.Node<?> node =
                (Tree.Node<?>) current;

            count = Math.addExact(count, 1);

            // Đẩy right trước left để xử lý left trước.
            pending.push(node.right);
            pending.push(node.left);
        }
    }

    return count;
}
```

Đoạn code này có thể thêm vào **class `RecursionDataDemo`** cùng import `java.util.Deque` và `java.util.ArrayDeque`; `Tree.Node` là lớp nested private nên code đặt ngoài class ấy **không truy cập trực tiếp được**.

Thay vì lưu các call frame của JVM, ta lưu các nút chờ trong một `Deque` do ứng dụng quản lý. Thuật toán vẫn cần bộ nhớ theo **bề rộng của vùng chờ** trong DFS: trong cây nhị phân hữu hạn, stack DFS điển hình \(O(h)\); nó tránh giới hạn call stack nhưng không đồng nghĩa bộ nhớ luôn \(O(1)\).

### Tại sao không đưa mọi dữ liệu vào `parallelStream`?

Song song hóa không giải quyết bản chất của một cây có chu trình, hay phép tính không có base case. Nó còn có thể tăng chi phí task, contention và làm thay đổi thứ tự side effect. **Trước tiên phải có thuật toán đúng, miền dữ liệu hợp lệ và phép đo chi phí.**

## 31. Trampoline: biểu diễn lời gọi kế tiếp thành dữ liệu

Một kỹ thuật thường được nhắc trong FP là **trampoline**:

```text
Step<T> =
    Done(T)
  | More(() -> Step<T>)
```

Đệ quy không gọi sâu ngay lập tức; thay vào đó trả một đối tượng `More` mô tả bước tiếp theo. Một vòng lặp gọi các bước cho tới khi gặp `Done`.

Pseudocode:

```text
run(step):
    current = step
    while current is More:
        current = current.next()
    return current.value
```

Ví dụ chuyển một phép đếm:

```text
countDown(n,acc):
    if n == 0:
        return Done(acc)
    return More(() -> countDown(n-1,acc+1))
```

Trampoline có thể giữ **call stack của JVM ở mức nhỏ**, bởi từng bước quay lại vòng lặp trước khi tạo lời gọi tiếp. Tuy nhiên:

- Cấp phát thunk/closure, dispatch và vòng lặp có chi phí.
- Nếu **tính đệ quy ngay trước khi tạo `More`**, stack vẫn tăng; cần thực sự trì hoãn bước kế tiếp.
- Một thuật toán có **nhiều nhánh** cần biểu diễn việc kết hợp kết quả/công việc chờ, không chỉ một `More`.
- Nó không tự tránh overflow hoặc tăng tốc thuật toán.

Trong Java, với tác vụ đơn giản, **vòng lặp rõ ràng** thường dễ bảo trì hơn một framework trampoline tự xây. Dùng trampoline khi có một abstraction hợp lý và benchmark chứng minh lợi ích so với giải pháp khác.

## 32. Fibonacci: đúng công thức chưa đủ về độ phức tạp

Định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)\ (n\ge2)
\]

Một implementation trực tiếp:

```java
static long fibNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) {
        return n;
    }
    return Math.addExact(
        fibNaive(n - 1),
        fibNaive(n - 2)
    );
}
```

Mặc dù ngắn và đúng cho miền nhỏ, nó **tính đi tính lại nhiều bài toán con**:

```text
fib(5)
  fib(4)
    fib(3)
      fib(2) ...
    fib(2)
  fib(3)
    fib(2) ...
```

Số lời gọi tăng **theo hàm mũ**; thường phân tích \(O(\varphi^n)\) với \(\varphi\approx1.618\), còn stack sâu \(O(n)\).

### Memoization

Lưu kết quả của một cặp `(n -> F(n))` để không tính lại bài toán con:

```java
static long fibMemo(
    int n,
    Map<Integer, Long> cache
) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n <= 1) return n;

    Long cached = cache.get(n);
    if (cached != null) return cached;

    long answer = Math.addExact(
        fibMemo(n - 1, cache),
        fibMemo(n - 2, cache)
    );
    cache.put(n, answer);

    return answer;
}
```

Đoạn này giả định `Map` đã được tạo và được sở hữu riêng bởi lời gọi/bộ xử lý; không dùng cache global không giới hạn. Với các giá trị biểu diễn được trong `long`, thời gian xấp xỉ \(O(n)\), bộ nhớ cache \(O(n)\) và stack \(O(n)\).

**Memoization không giải quyết stack overflow của nhánh đệ quy sâu**, và không được áp máy móc với một hàm phụ thuộc clock/DB/mutable state mà thiếu chính sách cache.

### Vòng lặp hai accumulator

```java
static long fibIter(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    long previous = 0L;
    long current = 1L;

    for (int i = 0; i < n; i++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }

    return previous;
}
```

Với `n<=92`, kết quả `F(n)` biểu diễn được trong `long`; tuy nhiên implementation trên tính thêm **`F(n+1)` ở cuối vòng**. Vì vậy **n=92 sẽ cố tính `F(93)` và ném overflow dù `F(92)` còn hợp lệ**. Đây là một bug tinh vi của việc sắp xếp bước tính.

Một bản tránh phép cộng thừa:

```java
static long fibIterExact(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("negative n");
    }
    if (n == 0) return 0L;
    if (n == 1) return 1L;

    long prev = 0L;
    long curr = 1L;

    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(prev, curr);
        prev = curr;
        curr = next;
    }
    return curr;
}
```

`fibIterExact(92)` trả được `F(92)`; `fibIterExact(93)` ném `ArithmeticException`. Ta cố ý chỉ dùng **bản sửa** trong thực tế, còn bản đầu là **phản ví dụ** về ranh giới overflow.

**Bài học rộng hơn:** “chuyển từ đệ quy sang lặp” không tự bảo toàn ranh giới lỗi; hãy kiểm tra cả các giá trị sát giới hạn kiểu số.

## 33. DAG, chu trình và memoization trên cấu trúc chia sẻ

Một cây bất biến có thể **chia sẻ cùng một cây con**:

```text
Tree.left  -> shared
Tree.right -> shared
```

Về mặt object graph, đó là **DAG** (*directed acyclic graph*) nếu không có đường quay lại chính node.

Nếu `size` hiểu cấu trúc như một **biểu thức cây được mở ra theo từng vị trí**, nó đếm `shared` hai lần (mỗi đường con là một lần xuất hiện). Nếu ý nghĩa nghiệp vụ là “đếm **object node duy nhất**”, kết quả trên sẽ sai định nghĩa cần thiết.

Phải phân biệt:

| Mục tiêu | Cách tính |
| --- | --- |
| Số lần xuất hiện trong cấu trúc mở rộng | Đệ quy theo mỗi đường con |
| Số object node duy nhất trong DAG | Duyệt với `visited` theo identity/key |
| Giá trị một subtree thuần cần dùng lại | Memoization theo subtree nếu hợp đồng cho phép |
| Đồ thị có thể có cycle | Visited / phát hiện cycle / thuật toán đồ thị |

### Vì sao memoization theo identity có thể đổi nghĩa?

Nếu `mapTree` nhận callback **thuần**, chia sẻ kết quả map của cùng một node có thể phù hợp với value semantics; nhưng việc trả về một DAG mới **giữ aliasing** khác với tạo hai nhánh object khác nhau. Nếu caller quan sát `==` hoặc callback có side effect, đó là hành vi khác.

Nếu dữ liệu có cycle, một cache thông thường chỉ gán kết quả **sau khi tính xong** có thể vẫn vô hạn trong lúc tính. Muốn xử lý graph tổng quát phải có **trạng thái đang thăm/đã thăm**, chính sách xử lý chu trình và đôi khi thuật toán điểm bất động; không thể chỉ đổi tên `tree` thành `graph`.

## 34. Bài tập thực hành theo bốn loại dữ liệu, có lời giải

Các bài sau dùng ký hiệu và chương trình `RecursionDataDemo` trong bài. Những đoạn pseudocode **không phải Java chạy độc lập** sẽ được ghi rõ.

### Bài 1. Xác định cơ sở của giai thừa

Với \(n!\), trường hợp cơ sở nào là phù hợp?

**Lời giải:** `n==0` trả `1`; có thể gộp `n<=1` trả `1` khi `n` đã được kiểm tra không âm. Đó là giá trị đơn vị của phép nhân.

### Bài 2. Tính `factorial(4)` theo từng lời gọi

**Lời giải:** `4 * factorial(3) = 4 * 3 * 2 * 1 = 24`. Có bốn frame chính qua `4,3,2,1` (tùy base case cụ thể).

### Bài 3. Vì sao `factorial(-1)` phải có chính sách rõ?

**Lời giải:** Giai thừa ở bài định nghĩa trên số tự nhiên. Đệ quy `n-1` với `-1` không tiến tới `0`; nên từ chối giá trị âm ở boundary thay vì đợi stack overflow.

### Bài 4. Vì sao `factorial(21)` thất bại trong demo?

**Lời giải:** `21!` vượt miền của `long`; `Math.multiplyExact` ném `ArithmeticException`. Đây là vấn đề **miền số học**, không chứng minh định nghĩa đệ quy sai.

### Bài 5. Kết quả của `sumTo(4)`?

**Lời giải:** `4+3+2+1+0 = 10`.

### Bài 6. Thước đo dừng cho `gcd(48,18)`?

**Lời giải:** Dùng đối số thứ hai `b`: `18 → 12 → 6 → 0`. Với `b>0`, phần dư `a%b` nằm trong `[0,b)`, nên giảm.

### Bài 7. Chính sách của `gcd(0,0)` trong demo?

**Lời giải:** Ném `IllegalArgumentException`; thuật toán của bài không định nghĩa GCD cho cặp đồng thời bằng `0`. Một thư viện khác có thể có quy ước khác nhưng phải nói rõ.

### Bài 8. Đọc `Nil | Cons`

Danh sách `[5,7]` có dạng gì?

**Lời giải:**

```text
Cons(5, Cons(7, Nil))
```

Nhánh cơ sở là `Nil`, phần đệ quy của mỗi `Cons` là `tail`.

### Bài 9. Độ dài của danh sách rỗng?

**Lời giải:** `length(Nil)=0`. Không cần gọi đệ quy.

### Bài 10. Viết công thức `length` khi gặp `Cons`

**Lời giải:** `length(Cons(x,xs)) = 1 + length(xs)`, bất kể giá trị `x`.

### Bài 11. `mapSeq` trên `[2,4,6]` với `x -> x*3`?

**Lời giải:** `[6,12,18]`. List gốc vẫn `[2,4,6]` vì `Seq` bất biến.

### Bài 12. `filterSeq` giữ phần tử lớn hơn hoặc bằng 4?

**Lời giải:** `[4,6]`, theo thứ tự tương đối trong input.

### Bài 13. `mapSeq` giữ tính chất nào?

**Lời giải:** Giữ số phần tử và thứ tự vị trí, nhưng có thể đổi kiểu/value của phần tử nếu callback hợp lệ. Đối với callback thuần, `map(id,xs)` tương đương `xs` theo giá trị.

### Bài 14. `filter` có tự xử lý lỗi nghiệp vụ không?

**Lời giải:** Không. Predicate chỉ quyết định giữ/bỏ theo một hợp đồng boolean. Nếu cần giữ lý do lỗi, dùng kết quả có kiểu như `Result` hoặc một cấu trúc báo cáo riêng.

### Bài 15. `foldRight` đếm độ dài như thế nào?

**Lời giải:**

```java
int count = foldRight(
    list,
    0,
    (head, foldedTail) -> 1 + foldedTail
);
```

Nên dùng `Math.addExact` nếu có chủ đích báo lỗi overflow của kiểu số.

### Bài 16. `foldRight` cộng danh sách?

**Lời giải:**

```java
long sum = foldRight(
    list,
    0L,
    (head, foldedTail) ->
        Math.addExact((long) head, foldedTail)
);
```

Đây cũng là cách `sum(list)` trong chương trình hoạt động.

### Bài 17. Khi nào `foldLeft` và `foldRight` khác kết quả?

Với `[1,2,3]`, phép trừ và zero bằng 0.

**Lời giải:** `foldRight` cho `1-(2-(3-0))=2`; `foldLeft` cho `((0-1)-2)-3=-6`. Không đổi một fold sang fold kia nếu phép gộp không thỏa điều kiện để bảo toàn kết quả.

### Bài 18. `foldRight` có luôn dừng sớm khi combine trả `true`?

**Lời giải:** Không. Với implementation eager, `foldRight(tail,...)` được tính trước khi gọi combine; muốn dừng sớm cần một chiến lược `any` chuyên dụng hoặc fold lười.

### Bài 19. Cấu trúc cây nào là cơ sở?

**Lời giải:** `Empty`. Với `Tree<T> = Empty | Node(value,left,right)`, `size(Empty)=0`, `height(Empty)=0` theo quy ước của bài.

### Bài 20. Đếm node cây ba phần tử

```text
   2
  / \
 1   3
```

**Lời giải:** `size=1+1+1=3`.

### Bài 21. Chiều cao cây ba phần tử?

**Lời giải:** `height=2` theo số node trên đường dài nhất; không phải `1` theo số cạnh.

### Bài 22. Cây lệch có `n` node sâu bao nhiêu?

**Lời giải:** `h=n` nếu chỉ có một nhánh liên tiếp. Đệ quy trên cây ấy có thể dùng stack \(O(n)\), dù thao tác tại từng node rất đơn giản.

### Bài 23. Vì sao `contains` có thể dừng ở root?

**Lời giải:** Biểu thức `value == sought || contains(left,...) || contains(right,...)` dùng short-circuit; nếu điều kiện đầu là true, hai cây con không được kiểm tra.

### Bài 24. `foldTree` có dùng short-circuit như `contains` không?

**Lời giải:** Không trong implementation bài. `foldTree` tính kết quả cả hai cây con trước khi gọi `combine`, nên có thể duyệt hết các node dù logic combine muốn trả sớm.

### Bài 25. Thứ tự inorder của cây ví dụ?

```text
       8
      / \
     3  10
    / \   \
   1   6   14
```

**Lời giải:** `[1,3,6,8,10,14]`.

### Bài 26. Phân biệt preorder và postorder

Với cây:

```text
   2
  / \
 1   3
```

**Lời giải:** Preorder `[2,1,3]`; postorder `[1,3,2]`. Thứ tự callback quan trọng nếu nó có side effect.

### Bài 27. `mapTree` có đổi số node không?

**Lời giải:** Không theo định nghĩa `mapTree` trong bài; mỗi `Empty` giữ nguyên và mỗi `Node` sinh đúng một `Node` mới. Do đó `size(mapTree(f,t))=size(t)` với callback hợp lệ.

### Bài 28. AST là kiểu tổng đệ quy vì sao?

**Lời giải:** `Expr = Lit | Add | Mul | Neg` là tổng bốn constructor, trong đó `Add/Mul/Neg` mang một hoặc nhiều field có kiểu `Expr` nên định nghĩa chứa chính nó.

### Bài 29. Evaluate biểu thức

```text
Mul(
    Add(Lit(2), Lit(3)),
    Neg(Lit(4))
)
```

**Lời giải:** `(2+3) * (-4) = -20`.

### Bài 30. Vì sao `Lit` không gọi `evaluate` thêm?

**Lời giải:** Đây là constructor **không có thành phần đệ quy**; payload `long` đã là kết quả cơ sở.

### Bài 31. Nếu thêm `Div` vào Expr thì cần làm gì?

**Lời giải:** Thêm variant và handler `div`, cập nhật evaluator/renderer/tests, định nghĩa chia cho `0`, làm tròn/tràn và thứ tự đánh giá. Với Visitor interface đóng, những nơi chưa cài handler mới có thể bị compiler nhắc.

### Bài 32. Có phải mọi sum type đều đệ quy?

**Lời giải:** Không. `Either<L,R> = Left(L) | Right(R)` không chứa chính `Either` trong payload mặc định; chỉ cần match, không bắt buộc tự gọi lại.

### Bài 33. Đề xuất quy nạp cho `size(tree)`

**Lời giải:** Cơ sở `size(Empty)=0`. Giả sử đúng trên `left` và `right`. Thêm node gốc cho kết quả `1+size(left)+size(right)`, đúng với node tổng.

### Bài 34. Số frame của `sumToTail` trên Java?

**Lời giải:** Tail-recursive về cú pháp nhưng **không có bảo đảm TCO**, nên độ sâu call stack có thể vẫn \(O(n)\). Dùng vòng lặp cho input lớn khi yêu cầu an toàn stack.

### Bài 35. `fibNaive` bị lặp điều gì?

**Lời giải:** Cùng `fib(k)` xuất hiện ở nhiều nhánh, nên số lời gọi tăng theo hàm mũ. Memoization/iteration có thể giảm chi phí với điều kiện kết quả thuần và miền được quản lý.

### Bài 36. Vì sao `fibIter` bản đầu lỗi tại n=92?

**Lời giải:** Nó vẫn tính `F(93)` ở vòng cuối dù chỉ cần trả `F(92)`. Cần dừng trước phép cộng thừa như `fibIterExact`; test biên giúp phát hiện sai lệch.

### Bài 37. Cây chia sẻ subtree có tính là graph không?

**Lời giải:** Một object graph có thể là DAG nếu hai nhánh cùng trỏ tới subtree. `size` theo diễn giải cây mở rộng đếm vị trí hai lần, trong khi đếm identity duy nhất cần visited set.

### Bài 38. Dữ liệu có chu trình thì sao?

**Lời giải:** Không thể suy luận termination từ giả định cây/list hữu hạn. Cần visited set, cycle detection hoặc chính sách giới hạn/truy vấn đồ thị, thay vì đệ quy đến khi stack overflow.

### Bài 39. Cần xử lý một chuỗi rất dài

Nên chọn `length` recursive hay vòng lặp?

**Lời giải:** Chọn vòng lặp hoặc foldLeft lặp nếu yêu cầu tránh giới hạn call stack của Java. Vẫn có thể giữ định nghĩa quy nạp làm **đặc tả toán học**.

### Bài 40. Hàm `map` với callback có I/O

Có thể đổi thứ tự thực hiện callback để tối ưu không?

**Lời giải:** Không nếu thứ tự/số lần I/O thuộc contract. Luật Functor trên callback thuần không cho phép tùy tiện đổi hành vi của callback có side effect.

## 35. Ma trận kiểm thử chấp nhận

Các ca ở đây xét từng loại dữ liệu và các lỗi thường gặp. Những test có thể dùng trực tiếp với class `RecursionDataDemo` được gắn **“demo”**; các test stress cần chương trình kiểm thử riêng và chính sách tài nguyên.

| ID | Phạm vi | Input | Kết quả/kỳ vọng |
| --- | --- | --- | --- |
| T01 | Số (demo) | `sumTo(0)` | `0` |
| T02 | Số (demo) | `sumTo(4)` | `10` |
| T03 | Số (demo) | `factorial(0)` | `1` |
| T04 | Số (demo) | `factorial(5)` | `120` |
| T05 | Số (demo) | `gcd(48,18)` | `6` |
| T06 | Số (demo) | `gcd(0,5)` | `5` |
| T07 | Số | `gcd(0,0)` | `IllegalArgumentException` theo policy |
| T08 | Số | `sumTo(-1)` | `IllegalArgumentException` |
| T09 | Số (demo) | `factorial(21)` | `ArithmeticException` |
| T10 | List (demo) | `Seq.nil()` | `length=0` |
| T11 | List (demo) | `[2,4,6]` | `length=3`, `sum=12` |
| T12 | List (demo) | `mapSeq(x*3)` | `[6,12,18]` |
| T13 | List (demo) | `filterSeq(x>=4)` | `[4,6]` |
| T14 | List (demo) | `foldLeftIter` cộng | `12` |
| T15 | List | Rất nhiều node | So stack safety recursion/iteration |
| T16 | Tree (demo) | `Empty` | `size=0`, `height=0` |
| T17 | Tree (demo) | Cây sáu node | `size=6`, `height=3`, `sum=42` |
| T18 | Tree (demo) | `contains(14)` | `true` |
| T19 | Tree (demo) | `contains(99)` | `false` |
| T20 | Tree (demo) | `inorder(tree)` | `[1,3,6,8,10,14]` |
| T21 | Tree (demo) | `mapTree(x*2)` | Same shape, values ×2 |
| T22 | Tree | Cây lệch sâu | Không dựa recursive method cho input không giới hạn |
| T23 | AST (demo) | `(2+3)*(-4)` | `-20` |
| T24 | AST (demo) | `render` biểu thức | `"((2 + 3) * (-4))"` |
| T25 | AST (demo) | `Long.MAX_VALUE + 1` | `ArithmeticException` |
| T26 | AST | `Expr.neg(Long.MIN_VALUE)` | `ArithmeticException` |
| T27 | AST | Biến thể `Div` mới | Compiler/test buộc xử lý chính sách chia |
| T28 | Thuộc tính | `mapSeq(id,xs)` | Bằng `xs` theo giá trị |
| T29 | Thuộc tính | `size(mapTree(f,t))` | Bằng `size(t)` |
| T30 | Thuộc tính | `length(filterSeq(p,xs))` | Không lớn hơn `length(xs)` |
| T31 | Thuộc tính | `inorder(mapTree(f,t))` | Bằng `map(f,inorder(t))` theo giá trị |
| T32 | Graph | Node chia sẻ/cycle | Phân biệt cấu trúc cây với visited semantics |
| T33 | Hiệu năng | Fibonacci n tăng | Naive vs memo vs iterative |
| T34 | Concurrency | Đọc cây bất biến từ nhiều thread | An toàn nếu xuất bản đúng, callback thuần |

T28–T31 là những **property tests** hữu ích. Với generator, phải tạo list/cây hữu hạn hợp lệ và callback thuần. Không tuyên bố demo đã kiểm tra mọi giá trị có thể có; các ca stress, graph, concurrency cần được triển khai riêng theo môi trường.

### Quy nạp đưa ra nguồn test chứ không thay thế test

Với mỗi constructor của ADT, nên có ít nhất một ca:

```text
Seq:
  Nil
  Cons(x,Nil)
  Cons(x,Cons(y,Nil))

Tree:
  Empty
  Node(x,Empty,Empty)
  Node(x,left,Empty)
  Node(x,left,right)

Expr:
  Lit
  Add
  Mul
  Neg
  lồng nhiều cấp và ca overflow
```

Vì đây là các nhánh **cấu trúc**, test dựa trên chúng giúp phát hiện thiếu base case hoặc dùng sai child. Bổ sung các trường hợp **độ sâu lớn**, **giới hạn số học**, **dữ liệu chia sẻ** và **cycle** theo hợp đồng hệ thống.

## 36. Anti-pattern và checklist an toàn

### Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Có self-call nhưng không có base case | Đệ quy vô hạn/stack overflow | Chứng minh cơ sở và thước đo giảm |
| Gọi trên `n+1` khi muốn tới `0` | Đi xa cơ sở | Dùng biến thể giảm đúng miền |
| Không validate số âm | Đệ quy sai miền | `IllegalArgumentException` hoặc `Result` |
| Coi tail recursion luôn stack-safe trong Java | Tràn stack với input sâu | Vòng lặp, stack riêng, trampoline nếu hợp lý |
| Dùng `int/long` không xét overflow | Giá trị sai hoặc exception không mong muốn | Arithmetic policy rõ |
| `fib(n-1)+fib(n-2)` cho n lớn | Bùng nổ số lời gọi | Memo/iteration hoặc công thức phù hợp |
| `subList` liên tục trên danh sách không rõ implementation | Cost/retention khó đoán | Dùng iterator hoặc `Nil/Cons` đúng cấu trúc |
| `filter` callback có side effect rồi đổi thứ tự | Trace khác | Predicate thuần hoặc giữ thứ tự theo contract |
| FoldRight eager để kiểm tra “any” | Duyệt quá nhiều | Hàm short-circuit chuyên dụng |
| Gộp phép trừ/floating-point khác thứ tự | Kết quả đổi | Chứng minh luật/so precision |
| Duyệt cây lệch rất sâu bằng method call | `StackOverflowError` | `Deque`/iteration/giới hạn độ sâu |
| Nhầm inorder với preorder | Output khác thứ tự | Nêu rõ traversal contract |
| Dùng cây bị cycle như một cây hữu hạn | Vô hạn/stack overflow | Cycle detection, graph algorithm |
| Memoization theo identity tùy tiện | Thay aliasing/số lần gọi | Xác định value semantics và purity |
| Một nhánh AST mới không được xử lý | Lỗi khi đánh giá/render | Visitor/exhaustive matching |
| Callback giữ mutable global state | Kết quả phụ thuộc hidden effect | Dependency input/snapshot/ownership |
| Test chỉ có trường hợp không rỗng | Bỏ sót base | Ca Empty/Nil/Lit bắt buộc |
| Dùng recursion để thay mọi loop | Code khó đọc/stack risk | Chọn implementation thực dụng |

### Checklist trước khi chấp nhận một hàm đệ quy

1. **Kiểu đầu vào có những constructor/trường hợp nào?**
2. **Mọi trường hợp cơ sở được xử lý chưa?**
3. **Mỗi nhánh đệ quy đi qua cấu trúc con nhỏ hơn chưa?**
4. **Có thước đo nguyên không âm giảm nghiêm ngặt không?**
5. **Miền hợp lệ có chứa số âm, `null` hoặc cycle không?**
6. **Có biết hàm sẽ kết thúc trên mọi input hợp lệ không?**
7. **Có phân biệt chứng minh dừng với chứng minh đúng không?**
8. **Có test `0`, `Nil`, `Empty`, `Lit` chưa?**
9. **Có test một bước đệ quy `n=1`, `Cons(x,Nil)`, node đơn chưa?**
10. **Có test dữ liệu nhiều nhánh/lồng sâu chưa?**
11. **Kết quả có phụ thuộc thứ tự đánh giá không?**
12. **Nếu có side effect, thứ tự gọi callback đã được giữ đúng không?**
13. **Các phép số học có overflow policy rõ chưa?**
14. **Hàm có tính toán lặp lại bài toán con không?**
15. **Có cần memoization/DP hoặc thuật toán khác không?**
16. **Độ sâu tối đa của input có giới hạn đáng tin không?**
17. **Có dựa vào TCO mà Java không cam kết không?**
18. **Có nên đổi sang vòng lặp hoặc explicit stack không?**
19. **Với cây, có phân biệt `n` node và `h` chiều cao không?**
20. **Với list, có tránh tạo nhiều bản sao đuôi gây chi phí ẩn không?**
21. **Với sum type, mọi variant có handler phù hợp không?**
22. **Với branch có hai subvalue, cả hai được xử lý đúng thứ tự chưa?**
23. **Với `contains`/`any`, có short-circuit khi cần không?**
24. **Với fold eager, có hiểu rằng combine không ngăn recursion trước đó không?**
25. **Với DAG, có biết đang đếm lần xuất hiện hay node duy nhất không?**
26. **Với graph, có visited/cycle policy chưa?**
27. **Với dữ liệu bất biến, các constructor có ngăn mutable alias không?**
28. **Có property tests theo quy nạp và thử callback thuần không?**
29. **Có đo performance và stack ở tải đại diện không?**
30. **Có tránh lẫn I/O/database trong hàm đệ quy nếu không cần không?**
31. **Có biết nơi sở hữu resource, transaction và cancellation không?**
32. **Một vòng lặp có đơn giản hơn mà giữ cùng contract không?**
33. **Nếu refactor, đã đối chiếu output, lỗi và tác dụng phụ chưa?**
34. **Mỗi helper có tên/kiểu phản ánh cấu trúc hoặc luật nghiệp vụ không?**
35. **Giới hạn runtime Java đã được nêu rõ cho người dùng API chưa?**

## 37. Tổng kết: để cấu trúc dữ liệu dẫn đường cho đệ quy

Bốn kiểu dữ liệu trong bài dẫn tới bốn mẫu:

```text
Số tự nhiên:
  f(0)   = base
  f(n)   = combine(n, f(n-1))

Danh sách:
  f(Nil) = base
  f(Cons(x,xs)) = combine(x, f(xs))

Cây:
  f(Empty) = base
  f(Node(x,l,r)) = combine(x, f(l), f(r))

Kiểu tổng đệ quy:
  f(Variant1(payload nonrecursive)) = base(payload)
  f(Variant2(children...)) =
      combine(payload, f(child1), f(child2), ...)
```

**Đệ quy đúng không bắt đầu từ câu `return f(...)`**, mà bắt đầu từ **kiểu đầu vào, các trường hợp cơ sở và một thước đo giảm**. Với dữ liệu quy nạp hữu hạn, cách phân rã này cho phép viết những hàm thuần ngắn, rồi dùng **quy nạp cấu trúc** để giải thích tính đúng. `foldRight` và `foldTree` khái quát các pattern thường gặp; `map` giữ hình dạng dữ liệu, còn `filter` có thể thay số phần tử.

**Trong Java, tính đẹp về mô hình không xóa giới hạn vận hành.** Không có bảo đảm tail-call optimization; cây lệch, danh sách dài và AST sâu vẫn có nguy cơ `StackOverflowError`. Fibonacci naive có số lời gọi tăng rất nhanh. Một cấu trúc có cycle cần thuật toán đồ thị, không chỉ case `Empty`. Overflow và thứ tự callback cũng là một phần hợp đồng cần kiểm tra.

**Kết luận:** học đệ quy trên số, danh sách, cây và kiểu tổng giúp nhìn ra cấu trúc chung của những thuật toán FP. Ta có thể **suy luận bằng quy nạp**, **hợp thành qua fold/map**, và **thiết kế kiểu dữ liệu để nói rõ các trường hợp có thể xảy ra**. Khi triển khai phần mềm, hãy giữ nguyên những lợi thế đó nhưng chọn **vòng lặp, explicit stack, memoization hoặc cấu trúc persistent** lúc giới hạn stack, thời gian hay bộ nhớ đòi hỏi. Mục tiêu là **hàm đúng, dễ kiểm chứng và an toàn trên miền dữ liệu thực**, không phải dùng lời gọi đệ quy bằng mọi giá.
