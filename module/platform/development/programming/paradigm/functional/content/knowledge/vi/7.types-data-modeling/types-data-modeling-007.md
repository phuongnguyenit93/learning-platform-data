# Kiểu đệ quy để biểu diễn danh sách, cây và biểu thức

Một danh sách có thể được mô tả bằng **danh sách rỗng** hoặc **một phần tử đứng đầu ghép với phần danh sách còn lại**. Một cây có thể là **cây rỗng** hoặc **một nút chứa các cây con**. Một biểu thức số học có thể là **hằng số**, **biến**, hoặc **phép toán chứa các biểu thức nhỏ hơn**. Cả ba đều có cùng một ý tưởng nền tảng: **một kiểu dữ liệu có thể tham chiếu chính nó trong các thành phần cấu tạo**.

Đó là **kiểu đệ quy** (*recursive type*). Khi kết hợp với **kiểu tổng** (*sum type*), **kiểu tích** (*product type*) và dữ liệu bất biến, kiểu đệ quy trở thành phương tiện mô hình hóa cấu trúc theo đúng ngôn ngữ miền: những trạng thái hợp lệ được biểu diễn bằng các nhánh rõ ràng, phép duyệt được xác định theo từng nhánh, và thao tác cập nhật có thể tạo cấu trúc mới thay vì sửa cây cũ.

Bài thuộc chương **Kiểu và mô hình dữ liệu**, module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu cách lập trình hàm dùng **cấu trúc kiểu** để giải thích mô hình, rồi kiểm chứng bằng **Java 17+** với `sealed interface`, `record` và `instanceof` pattern matching. Các nguyên tắc cũng áp dụng cho các ngôn ngữ có đại số kiểu dữ liệu (ADT) và pattern matching phong phú hơn.

> **Ý chính:** đệ quy của **kiểu** không phải là đệ quy của **hàm**. Kiểu đệ quy mô tả hình dạng dữ liệu; hàm đệ quy là một cách xử lý dữ liệu ấy, không phải cách duy nhất.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Nhận diện **kiểu đệ quy trực tiếp** và **kiểu đệ quy gián tiếp**, phân biệt chúng với lời gọi hàm đệ quy.
2. Giải thích **trường hợp cơ sở** và **trường hợp đệ quy**, lý do cần cấu trúc hữu hạn trong mô hình quy nạp thông thường.
3. Mô tả `List<T>` theo hai nhánh **`Nil` hoặc `Cons(head,tail)`**.
4. Mô tả cây nhị phân theo hai nhánh **`Empty` hoặc `Node(value,left,right)`**.
5. Mô tả AST của biểu thức theo các nhánh **Literal, Variable, Add, Multiply, Negate**.
6. Đọc ý nghĩa của biểu thức kiểu \(List<T>\cong 1+T\times List<T>\), không nhầm kiểu tổng với phép cộng số học.
7. Dùng Java 17 `sealed interface` và `record` để biểu diễn các biến thể có kiểu rõ ràng.
8. Viết những thao tác **length, map, filter, fold, reverse** cho danh sách đệ quy.
9. Viết **size, height, traversal, map/mirror** cho cây bất biến.
10. Viết **evaluate, pretty print, collect variables** và một phép đơn giản hóa an toàn cho AST.
11. Giải thích quan hệ **Functor map**, **fold/catamorphism** và tư duy xử lý theo cấu trúc.
12. Phân biệt **duyệt theo giá trị**, **cập nhật cấu trúc** và **thực thi hiệu ứng**.
13. Nhận ra rủi ro **StackOverflowError**, chi phí \(O(n)\), \(O(h)\) và chi phí sao chép/structural sharing.
14. Phát hiện lỗ hổng về **null**, tham chiếu mutable, cây chia sẻ nút, đồ thị có chu kỳ, overflow và biến chưa được gán.
15. Kiểm thử quy luật dữ liệu và các bất biến của phép biến đổi bằng JUnit 5 và các ví dụ thực hành.

## 2. Kiểu đệ quy là gì?

Xét định nghĩa khái niệm:

```text
List<T> =
    Empty
  | Cons(head: T, tail: List<T>)
```

Vế phải của nhánh `Cons` lại chứa `List<T>`. Một giá trị danh sách có thể chứa **một giá trị khác của cùng kiểu**, cho tới khi gặp `Empty`.

Một ví dụ:

```text
Cons(10,
  Cons(20,
    Cons(30,
      Empty)))
```

Tương đương danh sách `[10, 20, 30]` theo thứ tự từ đầu tới cuối.

### Đệ quy của kiểu và đệ quy của hàm

- **Kiểu đệ quy:** định nghĩa **cấu trúc dữ liệu** theo chính nó, ví dụ `tail: List<T>`.
- **Hàm đệ quy:** trong quá trình thực thi, hàm **gọi lại chính nó** (hoặc gọi vòng qua những hàm khác), ví dụ `length(tail)`.
- **Hàm lặp:** có thể duyệt một kiểu đệ quy bằng `while` hoặc `Deque` mà **không cần lời gọi hàm đệ quy**.

Kiểu đệ quy là một cách **mô hình hóa**; không bắt buộc thuật toán xử lý nó cũng phải dùng recursion.

## 3. Sum type, product type và ký pháp đại số

Trong cách nhìn algebraic data types:

- **Sum type** (*kiểu tổng*): chọn **một trong nhiều biến thể**. Ví dụ `Nil | Cons`.
- **Product type** (*kiểu tích*): một biến thể chứa **đồng thời nhiều thành phần**. Ví dụ `Cons` chứa cả `head` và `tail`.
- **Recursive type**: một thành phần có kiểu chứa lại kiểu đang được định nghĩa.

Danh sách được diễn đạt:

\[
List(A)\;\cong\;1+A\times List(A).
\]

Trong đó:

- \(1\): một trường hợp đơn vị `Nil`, không mang dữ liệu bổ sung;
- \(+\): lựa chọn giữa hai biến thể, **không phải phép cộng số**;
- \(\times\): mang đồng thời một `A` và một `List(A)`;
- \(\cong\): tương đương về **cấu trúc** trong mô hình đang xét.

Cây nhị phân có dữ liệu tại mỗi nút:

\[
Tree(A)\;\cong\;1+A\times Tree(A)\times Tree(A).
\]

Biểu thức số học với hằng, biến, cộng, nhân, đổi dấu:

\[
Expr\;\cong\;Long+Name+(Expr\times Expr)
 +(Expr\times Expr)+Expr.
\]

Hai thành phần \(Expr\times Expr\) tương ứng **hai constructor khác nhau**: `Add` và `Multiply`. Dù payload cùng kiểu, ý nghĩa của chúng khác nhau.

### Tại sao biểu diễn như thế có ích?

Thay vì gói mọi trạng thái vào một object với các field nullable như `kind`, `left`, `right`, `value`, ta biểu diễn **mỗi biến thể** bằng một cấu trúc có các field phù hợp. Điều này giảm số tổ hợp trạng thái vô nghĩa như “Literal nhưng có left/right” hoặc “Add nhưng không có right”.

## 4. Trường hợp cơ sở làm cấu trúc có điểm dừng

Một kiểu đệ quy quy nạp hữu hạn cần cách tạo **giá trị không phải dựa vào một giá trị cùng kiểu đã có**.

Với danh sách:

```text
Nil                         // Base case
Cons(1, Nil)                // Một bước.
Cons(2, Cons(1, Nil))       // Hai bước.
```

Với cây:

```text
Empty                       // Base case
Node(5, Empty, Empty)       // Một nút.
Node(9, Node(5,...), Empty) // Nhiều nút.
```

Với biểu thức:

```text
Literal(5)                  // Base case
Add(Literal(2), Literal(3)) // Recursive case.
```

Nếu một kiểu chỉ có:

```text
Loop = Next(Loop)
```

thì không thể tạo **một giá trị hữu hạn đóng kín** theo cách dựng quy nạp đơn giản mà không dựa vào cơ chế tham chiếu vòng, lazy/coinductive value, hoặc một dạng biểu diễn khác. Đây là lý do ta phải xem **khả năng tạo giá trị cơ sở** khi thiết kế ADT.

## 5. Kiểu đệ quy trực tiếp và gián tiếp

Đệ quy trực tiếp:

```text
Node = Value + List<Node>
```

Ví dụ một nút có danh sách các nút con.

Đệ quy gián tiếp (mutually recursive types):

```text
Expression = Literal | Conditional(Condition, Expression, Expression)
Condition  = Equal(Expression, Expression) | Not(Condition)
```

`Expression` chứa `Condition` và `Condition` quay về `Expression`. Hai kiểu **đệ quy lẫn nhau**.

### Ứng dụng

- AST: `Expression`, `Statement`, `Pattern` tham chiếu lẫn nhau.
- Mô hình JSON: một `Value` có thể là array chứa `Value` hoặc object chứa Map sang `Value`.
- Kiểu dữ liệu UI: `ViewNode` có thể có danh sách `ViewNode` con.
- Quy trình nghiệp vụ: `Rule` chứa các `Rule` con qua `And`, `Or`, `Not`.

**Không bắt buộc mọi quan hệ tham chiếu là cấu trúc cây.** Khi một nút có thể được nhiều nơi dùng chung, đó có thể là DAG; nếu có đường quay lại nút cũ, là đồ thị có chu kỳ. Thuật toán đệ quy cây thông thường có thể không phù hợp.

## 6. Java 17: dùng sealed interface và record biểu diễn ADT

Java 17 cung cấp `sealed interface` để giới hạn tập biến thể trực tiếp được phép triển khai và `record` để lưu các thành phần giá trị.

```java
sealed interface MiniList<T> permits MiniNil, MiniCons {}

record MiniNil<T>() implements MiniList<T> {}

record MiniCons<T>(T head, MiniList<T> tail)
        implements MiniList<T> {
    MiniCons {
        java.util.Objects.requireNonNull(head, "head");
        java.util.Objects.requireNonNull(tail, "tail");
    }
}
```

Tạo danh sách:

```java
MiniList<Integer> values =
    new MiniCons<>(10,
        new MiniCons<>(20,
            new MiniNil<>()));
```

Ưu điểm:

- `MiniList<T>` là **kiểu tổng** ở cấp interface.
- `MiniNil` là biến thể **rỗng**.
- `MiniCons` chứa **một giá trị T** và **phần đuôi cùng kiểu List<T>**.
- `permits` giúp giới hạn tập biến thể trực tiếp trong hierarchy.
- Record cung cấp accessor, `equals`, `hashCode` và `toString` theo component.

### Giới hạn

- Record là **bất biến nông**: `head` có thể trỏ đến một bean mutable.
- `tail` được kiểm tra non-null để ngăn thiếu nhánh đệ quy.
- `MiniNil` là **một kiểu record có thể có nhiều instance**, không cần dựa vào singleton identity.
- `sealed` không tự chứng minh mọi phương thức xử lý đủ các biến thể nếu ta viết chuỗi `if/else` không có đường fallback hợp lý.
- Trong Java 17, **pattern matching cho switch là tính năng preview**, không nên dùng trong ví dụ Java 17 chạy mặc định. Ta sẽ dùng `instanceof` pattern matching (được hỗ trợ chuẩn).

## 7. Danh sách đệ quy: Nil và Cons

Một danh sách kiểu hàm có cấu trúc:

```mermaid
flowchart LR
  A["Cons(10, tail)"] --> B["Cons(20, tail)"]
  B --> C["Cons(30, tail)"]
  C --> D["Nil"]
```

Nhánh `Nil` cho biết danh sách rỗng. Nhánh `Cons` cho biết có ít nhất một phần tử và một tail khác kiểu danh sách.

### Vì sao không dùng null để biểu diễn Nil?

Một cách cài đặt linked list bằng `null` tail có thể hoạt động, nhưng nó dễ trộn lẫn:

- “đã kết thúc danh sách” với
- “thiếu dữ liệu do lỗi”.

Nếu domain muốn mọi danh sách đều có cấu trúc hợp lệ, `Nil` là một **biến thể được khai báo** giúp caller phải xử lý rõ ràng hơn. Điều này đặc biệt quan trọng với đệ quy và các luật biến đổi.

### Danh sách kiểu tự định nghĩa không phải `java.util.List`

`MiniList<T>` có cấu trúc **cons-list**; nó không có ngay các tối ưu/API giống `ArrayList`. Có thể chuyển đổi qua lại nhưng cần xét hiệu năng, giới hạn ngăn xếp và ownership của phần tử.

## 8. Truy cập head/tail: phải xử lý Nil

Một thao tác đọc phần tử đầu không có nghĩa trên danh sách rỗng:

Trong Java, kiểm tra kiểu generic khi chạy chịu ảnh hưởng của **type erasure**. Một cách minh họa việc phân nhánh runtime là dùng mẫu wildcard và cast có kiểm soát:

```java
static <T> java.util.Optional<T> headOption(MiniList<T> list) {
    if (list instanceof MiniCons<?> cons) {
        @SuppressWarnings("unchecked")
        T head = (T) cons.head();
        return java.util.Optional.of(head);
    }
    return java.util.Optional.empty();
}
```

Cast trên là **unchecked**; tính an toàn dựa vào việc mọi giá trị `MiniList<T>` được tạo qua API generic đúng kiểu, không qua raw type hoặc ép kiểu sai. Một cách tổ chức tốt hơn khi xây thư viện là đưa `headOption()` vào giao diện và triển khai ngay tại từng biến thể để tránh cast trong caller. **Trong bài lab cuối bài**, ta dùng một ADT chuyên biệt cho số nguyên nên có thể phân nhánh mà không cần unchecked cast.

### Không dùng `get` không điều kiện

`Optional.get()` có thể ném `NoSuchElementException` nếu Nil. Với dữ liệu rỗng có ý nghĩa nghiệp vụ, caller nên xử lý `ifPresent`, `orElse` hoặc result type phù hợp.

## 9. Độ dài danh sách bằng đệ quy cấu trúc

Định nghĩa khái niệm:

\[
length(Nil)=0
\]

\[
length(Cons(x,tail))=1+length(tail).
\]

Một code Java giản lược với kiểu chuyên biệt:

```java
sealed interface IntList permits EmptyInt, LinkInt {}

record EmptyInt() implements IntList {}

record LinkInt(int head, IntList tail) implements IntList {
    LinkInt {
        java.util.Objects.requireNonNull(tail, "tail");
    }
}

static int recursiveLength(IntList list) {
    if (list instanceof EmptyInt) {
        return 0;
    }

    LinkInt cons = (LinkInt) list;

    return Math.addExact(
        1,
        recursiveLength(cons.tail())
    );
}
```

### Tính đúng theo cấu trúc

- **Cơ sở:** Nil có độ dài 0.
- **Bước quy nạp:** nếu độ dài tail đúng, thêm một nút Cons làm kết quả tăng 1.
- **Kết thúc:** mỗi lời gọi đi vào `tail`, giảm số nút chưa xét cho đến Nil, giả sử danh sách hữu hạn không có chu kỳ.

### Rủi ro của Java

Độ sâu gọi `recursiveLength` là \(O(n)\). Với danh sách hàng trăm nghìn nút, Java có thể ném `StackOverflowError`. Java **không cam kết tối ưu tail call**, nên đừng suy rằng một đệ quy viết đuôi luôn stack-safe.

## 10. Độ dài bằng vòng lặp: dữ liệu vẫn đệ quy

Có thể duyệt cùng kiểu `IntList` mà không dùng hàm đệ quy:

```java
static int iterativeLength(IntList list) {
    int length = 0;
    IntList cursor = list;

    while (cursor instanceof LinkInt cons) {
        length = Math.addExact(length, 1);
        cursor = cons.tail();
    }

    if (!(cursor instanceof EmptyInt)) {
        throw new IllegalStateException("Unknown list branch");
    }

    return length;
}
```

`cursor` là tham chiếu local được gán lại nhưng **các node trong danh sách không bị sửa**. Điều này phù hợp với tư duy lập trình hàm ở cấp ngữ nghĩa giá trị: ta có thể sử dụng local mutation có ownership rõ để triển khai phép biến đổi không có side effect ngoài.

### So sánh

| Cách | Thời gian | Ngăn xếp JVM bổ sung | Đặc tính |
| --- | --- | --- | --- |
| Recursive length | \(O(n)\) | \(O(n)\) | Gần với định nghĩa quy nạp |
| Iterative length | \(O(n)\) | \(O(1)\) | Phù hợp danh sách dài |
| Cache length tại node | Có thể \(O(1)\) khi đọc | Tăng dữ liệu lưu và trách nhiệm invariant | Cần thiết kế lại |

**Định nghĩa dữ liệu bằng đệ quy không áp đặt phải sử dụng thuật toán đệ quy để duyệt.**

## 11. Map trên danh sách đệ quy

Phép `map` biến từng phần tử kiểu `A` thành `B` và giữ nguyên **hình dạng** của danh sách:

\[
map(f,Nil)=Nil
\]

\[
map(f,Cons(x,xs))=Cons(f(x),map(f,xs)).
\]

```text
Cons(1, Cons(2, Nil))
        | map(n -> n * 10)
        v
Cons(10, Cons(20, Nil))
```

Một cài đặt đặc tả với `IntList`:

```java
static IntList mapInts(
        IntList list,
        java.util.function.IntUnaryOperator f) {
    java.util.Objects.requireNonNull(f, "f");

    if (list instanceof EmptyInt) {
        return new EmptyInt();
    }

    LinkInt cons = (LinkInt) list;

    return new LinkInt(
        f.applyAsInt(cons.head()),
        mapInts(cons.tail(), f)
    );
}
```

### Điều kiện về hàm truyền vào

Một `IntUnaryOperator` có thể có logging, network hoặc counter. `mapInts` có thể nhận nó, nhưng **không bảo đảm phép biến đổi thuần** nếu callback có tác dụng phụ.

Để dùng các luật Functor:

- Hàm đầu vào cần là hàm thuần theo giá trị.
- Việc áp dụng cần nằm trong miền hợp lệ.
- So sánh kết quả theo cấu trúc/giá trị, không theo object identity.
- Callback phải không sửa input hoặc shared state.

### Luật Functor

\[
map(id,xs)=xs
\]

\[
map(g,map(f,xs))=map(g\circ f,xs).
\]

Trong Java, `mapInts` tạo node mới, nên luật nói về **`equals` của các node record**, không phải `==`.

## 12. Filter có thể thay đổi hình dạng

`map` giữ số phần tử. `filter` có thể loại một nút:

\[
filter(p,Nil)=Nil
\]

\[
filter(p,Cons(x,xs))=
\begin{cases}
Cons(x,filter(p,xs)), & p(x)\\
filter(p,xs), & \neg p(x).
\end{cases}
\]

Ví dụ:

```text
Cons(1, Cons(2, Cons(3, Cons(4, Nil))))
             |
        filter(even)
             v
Cons(2, Cons(4, Nil))
```

Cài đặt đặc tả:

```java
static IntList filterInts(
        IntList list,
        java.util.function.IntPredicate predicate) {
    java.util.Objects.requireNonNull(
        predicate, "predicate"
    );

    if (list instanceof EmptyInt) {
        return new EmptyInt();
    }

    LinkInt cons = (LinkInt) list;

    IntList filteredTail = filterInts(
        cons.tail(), predicate
    );

    return predicate.test(cons.head())
        ? new LinkInt(cons.head(), filteredTail)
        : filteredTail;
}
```

**Chú ý thứ tự:** code trên xử lý `tail` trước rồi mới gọi predicate ở `head`, vì vậy callback effectful chạy **từ cuối về đầu**. Có thể viết phiên bản gọi predicate trước rồi đệ quy tail, cho thứ tự callback khác. Với **predicate thuần**, hai cách cho cùng kết quả cấu trúc; với predicate có hiệu ứng, trace có thể khác.

Đây là minh chứng rằng **suy luận đại số cần xem giả định về tác dụng phụ**, không chỉ hình thức công thức.

## 13. Fold: gom hai constructor thành một kết quả

Một danh sách chỉ có hai trường hợp `Nil` và `Cons`. Vì vậy có thể định nghĩa phép `foldRight` bằng:

- Giá trị `zero` cho nhánh Nil.
- Hàm `combine` cho nhánh Cons.

\[
foldRight(z,f,Nil)=z
\]

\[
foldRight(z,f,Cons(x,xs))
=f(x,foldRight(z,f,xs)).
\]

Ví dụ:

```text
Cons(1, Cons(2, Cons(3, Nil)))

foldRight(0, add)

1 + (2 + (3 + 0)) = 6
```

Với Java generic, một hình thức dễ hiểu là biến thể chuyên biệt:

```java
static long sum(IntList list) {
    if (list instanceof EmptyInt) {
        return 0L;
    }

    LinkInt cons = (LinkInt) list;

    return Math.addExact(
        cons.head(),
        sum(cons.tail())
    );
}
```

`sum` chính là một fold cụ thể. Một `fold` tổng quát hóa phép ấy để đổi từ `sum` sang `length`, `product` hoặc dựng giá trị khác.

### Fold không đồng nghĩa chỉ có cộng số

Fold dùng **hàm kết hợp dữ liệu với kết quả của phần con**, nên có thể tạo String, Map, một kiểu kết quả có lỗi, hoặc một cây mới. Phần **đệ quy cấu trúc** giống nhau; thứ thay đổi là **đại số tại mỗi constructor**.

## 14. FoldLeft: accumulator và bảo toàn thứ tự

Với danh sách `[1,2,3]` và phép trừ:

- `foldLeft(0, subtract)` tính `((0-1)-2)-3 = -6`.
- `foldRight(0, subtract)` tính `1-(2-(3-0)) = 2`.

Vì phép trừ không kết hợp, hai kết quả khác nhau.

```java
static long foldLeftSum(IntList list) {
    long accumulator = 0L;
    IntList cursor = list;

    while (cursor instanceof LinkInt cons) {
        accumulator = Math.addExact(
            accumulator,
            cons.head()
        );
        cursor = cons.tail();
    }

    return accumulator;
}
```

Đây là cách thực thi `foldLeft` chuyên biệt mà không cần giữ chuỗi call stack dài.

### Ý nghĩa đối với parallel reduction

Nếu muốn chia dữ liệu thành nhiều phần rồi gộp theo nhóm khác nhau, phép gộp cần luật liên quan như **tính kết hợp** và phần tử đơn vị phù hợp. Trong Java, phép cộng số nguyên với `Math.addExact` có thể **ném exception khi phép cộng trung gian tràn**; cần xác định miền và chính sách lỗi, không mặc định mọi regrouping luôn có hành vi quan sát giống nhau. Với `double`, phép cộng không kết hợp bit-for-bit do làm tròn.

## 15. Reverse, append và tính bất biến của cons-list

Một cons-list bất biến thường có thể **prepend** trong \(O(1)\):

```java
IntList before = new LinkInt(
    2, new EmptyInt()
);

IntList after = new LinkInt(1, before);
```

`after` có thứ tự `[1,2]`, còn `before` vẫn là `[2]`. Hai danh sách chia sẻ tail `before`; điều này an toàn vì các node không bị sửa.

### Append không phải O(1) đối với singly cons-list thông thường

Muốn `append(xs,ys)` giữ nguyên thứ tự, cần tạo lại **đường đầu** của `xs` để nối sang `ys`:

```text
append(Cons(1, Cons(2, Nil)), Cons(3, Nil))
   = Cons(1, Cons(2, Cons(3, Nil)))
```

Các node của `ys` có thể được dùng chung, nhưng hai node đầu của `xs` phải được tạo lại nếu không cho mutate tail. Thời gian thường \(O(|xs|)\).

### Reverse

Với thuật toán dùng accumulator:

```text
reverse([1,2,3])
acc = []
read 1 → acc = [1]
read 2 → acc = [2,1]
read 3 → acc = [3,2,1]
```

Ta có thể duyệt bằng `while` rồi tạo các `LinkInt` mới, không cần mutation của danh sách cũ. Phương pháp này chạy \(O(n)\) thời gian và tạo \(O(n)\) node, dùng \(O(1)\) stack bổ sung.

## 16. Cây nhị phân là kiểu đệ quy phân nhánh

Khác danh sách chỉ có **một tail**, cây nhị phân có **hai nhánh con**:

```text
Tree<T> =
    Empty
  | Node(value: T, left: Tree<T>, right: Tree<T>)
```

Ví dụ cây:

```text
           10
          /  \
         5    20
             /  \
            15   30
```

Cây trên có **5 nút**, chiều cao bằng **3** nếu định nghĩa Empty có chiều cao 0 và Leaf có chiều cao 1.

```mermaid
flowchart TD
  A["Node 10"] --> B["Node 5"]
  A --> C["Node 20"]
  B --> E1["Empty"]
  B --> E2["Empty"]
  C --> D["Node 15"]
  C --> F["Node 30"]
  D --> E3["Empty"]
  D --> E4["Empty"]
  F --> E5["Empty"]
  F --> E6["Empty"]
```

### Không đồng nhất “cây” với “cây tìm kiếm nhị phân”

Định nghĩa kiểu nói rằng mỗi Node có left/right. Nó **không tự bảo đảm**:

- Mọi giá trị left nhỏ hơn value của node;
- Mọi giá trị right lớn hơn value;
- Cây cân bằng;
- Không có nút cùng value;
- Trật tự duyệt đã được sắp xếp.

Những điều đó là **invariant của một loại cây chuyên biệt**, không phải thuộc tính mặc định của recursive type.

## 17. Biểu diễn Tree<T> bằng Java 17

Một ADT nhị phân generic:

```java
sealed interface Tree<T> permits EmptyTree, TreeNode {}

record EmptyTree<T>() implements Tree<T> {}

record TreeNode<T>(
        T value,
        Tree<T> left,
        Tree<T> right) implements Tree<T> {

    TreeNode {
        java.util.Objects.requireNonNull(
            value, "value"
        );
        java.util.Objects.requireNonNull(
            left, "left"
        );
        java.util.Objects.requireNonNull(
            right, "right"
        );
    }
}
```

Tạo cây:

```java
Tree<Integer> tree =
    new TreeNode<>(10,
        new TreeNode<>(5,
            new EmptyTree<>(),
            new EmptyTree<>()),
        new TreeNode<>(20,
            new EmptyTree<>(),
            new EmptyTree<>()));
```

### Tính bất biến

`TreeNode` và `EmptyTree` là record, các component reference không bị gán lại. Nhưng:

- `T` có thể là mutable object; cần immutable value hoặc ownership rõ nếu muốn toàn cây bất biến sâu.
- `Tree<T>` có thể được dùng chung ở nhiều vị trí. Với các node bất biến, chia sẻ là an toàn theo giá trị.
- Nếu code làm việc với một graph có chu kỳ thông qua abstraction khác, phép đệ quy cây đơn giản có thể lặp vô hạn. Record recursive constructors thông thường mô tả cây hữu hạn, nhưng **hợp đồng về cấu trúc cần được giữ ở toàn bộ API**, không chỉ ở từng field.

## 18. Kích thước, chiều cao và duyệt cây

Định nghĩa số nút:

\[
size(Empty)=0
\]

\[
size(Node(x,l,r))=1+size(l)+size(r).
\]

Định nghĩa chiều cao:

\[
height(Empty)=0
\]

\[
height(Node(x,l,r))=1+\max(height(l),height(r)).
\]

Một thuật toán tổng quát cần xét **cả hai nhánh**. Nếu không dùng memoization và cấu trúc có \(n\) node riêng biệt:

- `size`: \(O(n)\) thời gian.
- `height`: \(O(n)\) thời gian để duyệt; call stack sâu \(O(h)\), với \(h\) là chiều cao.
- Cây cân bằng có thể có \(h=O(\log n)\).
- Cây lệch có thể có \(h=O(n)\), rủi ro stack overflow nếu đệ quy.

### Các thứ tự duyệt

Với cây ví dụ:

| Duyệt | Quy tắc | Kết quả |
| --- | --- | --- |
| **Preorder** | Node → Left → Right | `[10,5,20,15,30]` |
| **Inorder** | Left → Node → Right | `[5,10,15,20,30]` |
| **Postorder** | Left → Right → Node | `[5,15,30,20,10]` |

Inorder cho ra thứ tự tăng **trong cây ví dụ**. Nó chỉ cho danh sách được sắp xếp nếu cây thực sự thỏa invariant BST tương ứng.

## 19. Map trên cây và bảo toàn hình dạng

Với một hàm `f:A→B`, phép `mapTree(f,tree)`:

- Giữ nhánh Empty thành Empty.
- Biến value ở mỗi Node bằng `f`.
- Đệ quy map ở left và right.
- **Không thay đổi cấu trúc phân nhánh**.

\[
mapTree(f,Empty)=Empty
\]

\[
mapTree(f,Node(x,l,r))
=Node(f(x),mapTree(f,l),mapTree(f,r)).
\]

```text
       Node(3)                 Node(30)
       /     \       map(*10)  /       \
   Node(1) Node(5)  ------> Node(10)  Node(50)
```

### Luật kiểu Functor

\[
mapTree(id,t)=t
\]

\[
mapTree(g,mapTree(f,t))=mapTree(g\circ f,t).
\]

Chúng nói về equality theo **cấu trúc giá trị**, với `f,g` thuần và được xác định trên các giá trị hợp lệ. Nếu callback đọc biến global hoặc sửa cache/DB, không thể tự suy rằng hai chương trình có cùng effect trace.

### Cẩn trọng với BST

Nếu ban đầu là cây tìm kiếm nhị phân theo thứ tự số học, ánh xạ `x -> -x` vẫn giữ hình dạng nhưng có thể **phá invariant BST**. Tính đúng của `mapTree` như một phép biến đổi Tree chung **không bảo đảm** nó giữ được những ràng buộc bổ sung của kiểu BST.

## 20. Fold trên cây: gom cấu trúc từ dưới lên

Với một cây có hai constructor `Empty` và `Node`, ta có thể định nghĩa phép gộp theo cấu trúc:

\[
foldTree(z,f,Empty)=z
\]

\[
foldTree(z,f,Node(x,l,r))
=f(x,foldTree(z,f,l),foldTree(z,f,r)).
\]

Khác với fold trên danh sách, hàm tại `Node` nhận **giá trị nút** và **hai kết quả đã gộp của hai cây con**.

### Ví dụ size

Chọn:

- `z = 0`;
- `f(value,leftSize,rightSize) = 1 + leftSize + rightSize`.

Ta nhận kích thước cây.

### Ví dụ sum

Chọn:

- `z = 0`;
- `f(value,leftSum,rightSum) = value + leftSum + rightSum`.

Ta nhận tổng các giá trị nút, với quy tắc kiểm tra overflow phù hợp.

### Ví dụ height

Chọn:

- `z = 0`;
- `f(value,leftHeight,rightHeight) = 1 + max(leftHeight,rightHeight)`.

Cả ba thuật toán khác nhau ở **cách xử lý kết quả của constructor**, nhưng chia sẻ cùng mô hình recursion.

### Catamorphism là gì?

Trong lập trình hàm, `fold` tổng quát theo các constructor của một kiểu đệ quy quy nạp thường được gọi là **catamorphism**: phân rã cấu trúc theo hình dạng của nó, rồi tổng hợp kết quả nhờ một **algebra** tương ứng với từng constructor.

Đây là cách nhìn **mô hình**, không bắt buộc phải đặt tên hàm Java là `catamorphism` hoặc dùng một framework category theory. Mục đích thực dụng là **không phải viết lại toàn bộ quy tắc duyệt** mỗi khi thay cách tính toán tại nút.

## 21. Cây và structural sharing khi cập nhật

Cây bất biến hỗ trợ tạo phiên bản mới bằng cách **chỉ tạo lại các nút trên đường từ gốc đến vị trí cần đổi**.

Ví dụ muốn thay giá trị `15` thành `16`:

```text
Cây cũ                      Cây mới
       10                         10'
      /  \                       /   \
     5    20                    5    20'
         /  \                       /  \
        15   30                    16   30
```

Những nhánh ghi `5` và `30` không thay đổi có thể được **dùng chung**. Các nút `10` và `20` phải tạo lại nếu references của con là final.

```mermaid
flowchart TD
  O["Root cũ: 10"] --> L["Node 5 (chia sẻ)"]
  O --> R["Node cũ: 20"]
  R --> A["Node cũ: 15"]
  R --> S["Node 30 (chia sẻ)"]
  N["Root mới: 10"] --> L
  N --> R2["Node mới: 20"]
  R2 --> A2["Node mới: 16"]
  R2 --> S
```

### Độ phức tạp

Nếu biết đường đi và tạo lại mỗi node trên đường:

- Số node mới khoảng \(O(h)\), với \(h\) là chiều dài đường đi.
- Cây cân bằng có \(h=O(\log n)\).
- Cây lệch có \(h=O(n)\).
- Thao tác tìm **đường tới giá trị cần sửa** có thể tốn \(O(n)\) nếu không có invariant/index hỗ trợ.

Cách này khác với việc deep-copy toàn cây \(O(n)\). Nhưng nếu nhánh “chia sẻ” chứa object mutable, hai phiên bản vẫn có thể bị sửa qua alias. **Structural sharing chỉ an toàn cho trạng thái bất biến theo hợp đồng.**

## 22. DAG, cây có chu kỳ và chia sẻ cùng nút

Một biến thể dữ liệu có hai trường `left` và `right` không tự bảo đảm **hai nhánh là hai cây con độc lập không trùng reference**.

```java
Tree<Integer> child = new TreeNode<>(
    5, new EmptyTree<>(), new EmptyTree<>()
);

Tree<Integer> root =
    new TreeNode<>(10, child, child);
```

Ở đây `left` và `right` trỏ tới **cùng object child**. Đây là một **DAG có chia sẻ** khi nhìn theo identity, dù theo phép trải cây (unfolding), nó giống một cây có hai nhánh bằng nhau.

### Hệ quả với phép tính

- `size(root)` theo ngữ nghĩa **số lần xuất hiện trong cây** thường trả 3: gốc + child qua left + child qua right.
- Nếu muốn đếm **số object node riêng biệt theo identity**, kết quả là 2; cần cách đếm có tập `visited`.
- Với node immutable, việc dùng chung không gây race trên chính node ấy.
- Caching theo identity có thể biến độ phức tạp khác đi, nhưng chỉ đúng khi hàm và input đủ ổn định.

### Nếu có chu kỳ?

Một graph có vòng tham chiếu không có “lá” để kết thúc theo đường đi ấy. Thuật toán đệ quy ngây thơ có thể không kết thúc hoặc stack overflow. Hãy định nghĩa rõ **domain là cây hữu hạn, DAG hay graph tổng quát**. Nếu là graph, thuật toán thường cần `visited` và quy tắc xử lý chu kỳ, không dùng nguyên xi `foldTree` cho cây.

## 23. Biểu thức là một cây cú pháp trừu tượng (AST)

Một ngôn ngữ biểu thức số học nhỏ có thể gồm:

```text
Expr =
    Lit(long)
  | Var(name)
  | Add(Expr, Expr)
  | Mul(Expr, Expr)
  | Neg(Expr)
```

Những nhánh mang ý nghĩa khác nhau:

- `Lit` chứa **giá trị số có sẵn**.
- `Var` chứa **tên biến**, cần môi trường khi đánh giá.
- `Add` biểu diễn **phép cộng** hai biểu thức.
- `Mul` biểu diễn **phép nhân** hai biểu thức.
- `Neg` biểu diễn **đổi dấu** một biểu thức.

Ví dụ biểu thức:

\[
x + 2\times(-3)
\]

được mô hình hóa:

```text
           Add
          /   \
       Var(x)  Mul
              /   \
           Lit(2)  Neg
                     \
                    Lit(3)
```

```mermaid
flowchart TD
  A["Add"] --> V["Var: x"]
  A --> M["Mul"]
  M --> L2["Lit: 2"]
  M --> N["Neg"]
  N --> L3["Lit: 3"]
```

Một AST là **cấu trúc dữ liệu về cú pháp**, chưa phải kết quả tính. Giá trị của nó chỉ được xác định sau khi chọn **ngữ nghĩa đánh giá**.

## 24. Java 17: kiểu tổng cho AST

Ta có thể biểu diễn AST bằng `sealed interface` và các record biến thể:

```java
sealed interface Expr
        permits Lit, Var, Add, Mul, Neg {}

record Lit(long value) implements Expr {}

record Var(String name) implements Expr {
    Var {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Blank variable name"
            );
        }
    }
}

record Add(Expr left, Expr right) implements Expr {
    Add {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

record Mul(Expr left, Expr right) implements Expr {
    Mul {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

record Neg(Expr inner) implements Expr {
    Neg {
        java.util.Objects.requireNonNull(inner, "inner");
    }
}
```

Tạo một biểu thức:

```java
Expr expression = new Add(
    new Var("x"),
    new Mul(
        new Lit(2L),
        new Neg(new Lit(3L))
    )
);
```

### Lợi ích của kiểu tổng

Ta không cần:

```java
class ExprBean {
    String kind;
    Long value;
    String variable;
    ExprBean left;
    ExprBean right;
}
```

với nhiều tổ hợp field không nhất quán. Trong ADT, mỗi constructor **có payload đúng nghĩa của biến thể**. Ví dụ `Lit` không thể “vô tình” có cả biến và hai operand.

### Giới hạn của sealed trong Java 17

`sealed` quy định những biến thể trực tiếp có thể implement/extend, nhưng **không tự động thêm exhaustive pattern matching ở mọi dạng `if`**. Trong Java 17 không bật preview, dùng `instanceof` pattern và một nhánh fallback cho mã dễ kiểm chứng.

## 25. Đánh giá AST với môi trường biến tường minh

Một biểu thức chứa `Var("x")` chỉ tính được giá trị khi biết `x` ứng với số nào.

Ta định nghĩa:

\[
eval : Expr\times Env\rightarrow Long
\]

với `Env` là ánh xạ tên biến sang số nguyên.

```java
static long eval(
        Expr expression,
        java.util.Map<String, Long> environment) {

    if (expression instanceof Lit literal) {
        return literal.value();
    }

    if (expression instanceof Var variable) {
        Long value = environment.get(variable.name());

        if (value == null) {
            throw new IllegalArgumentException(
                "Unknown variable: " + variable.name()
            );
        }

        return value;
    }

    if (expression instanceof Add add) {
        return Math.addExact(
            eval(add.left(), environment),
            eval(add.right(), environment)
        );
    }

    if (expression instanceof Mul multiply) {
        return Math.multiplyExact(
            eval(multiply.left(), environment),
            eval(multiply.right(), environment)
        );
    }

    if (expression instanceof Neg negation) {
        return Math.negateExact(
            eval(negation.inner(), environment)
        );
    }

    throw new IllegalStateException(
        "Unrecognized expression branch"
    );
}
```

Dùng:

```java
long result = eval(
    expression,
    java.util.Map.of("x", 11L)
);

System.out.println(result); // 5
```

Vì:

\[
11+2\times(-3)=5.
\]

### Vì sao truyền Env thay vì đọc biến global?

Nếu `eval` đọc `static Map<String,Long> currentEnv` có thể thay đổi, kết quả phụ thuộc state ẩn. Truyền `Map` như đối số làm dependency **tường minh**. Nếu caller cấp một Map immutable như `Map.of`, hàm có thể thuần theo đầu vào có giá trị ổn định.

**Lưu ý:** chỉ có chữ ký `Map<String,Long>` không bảo đảm bất biến; nếu Map mutable và thread khác sửa trong lúc eval, kết quả có thể không nhất quán. Snapshot ở boundary cần hợp đồng đọc ổn định và ownership rõ.

## 26. Lỗi trong việc đánh giá không phải lỗi kiểu dữ liệu

Một AST có thể **hợp lệ về cấu trúc** nhưng **không thể đánh giá trong môi trường hiện tại**.

Ví dụ:

```java
Expr missing = new Add(
    new Var("y"),
    new Lit(1)
);
```

`missing` là một AST hoàn toàn hợp lệ. Nhưng:

```java
eval(missing, java.util.Map.of("x", 10L));
```

cần báo `Unknown variable: y`.

Các trường hợp lỗi có ý nghĩa khác nhau:

| Lỗi | Thuộc giai đoạn nào | Ví dụ |
| --- | --- | --- |
| Vi phạm constructor | Tạo model | `Add(null, right)` |
| Biến chưa được khai báo | Đánh giá | `Var("y")` nhưng Env thiếu y |
| Tràn số | Đánh giá | `Long.MAX_VALUE + 1` |
| Phép toán chưa hỗ trợ | Parser/type-check/evaluator | Thêm biến thể `Div` chưa xử lý |
| Cây quá sâu | Thực thi | Stack overflow của recursive eval |
| Lỗi đọc Env ngoài | Boundary | Query DB/SDK để tìm biến |

### Lỗi là giá trị

Một ứng dụng cần hiển thị nhiều lỗi cho người dùng có thể chọn kiểu kết quả:

```text
EvalResult =
    Success(long)
  | UnknownVariable(name)
  | ArithmeticOverflow(details)
```

Trong Java 17, có thể biểu diễn bằng `sealed interface` và records. Điều này cho phép hợp thành xử lý lỗi theo kiểu `Result/Either`; nhưng việc dùng container **không tự biến thao tác DB trong evaluator thành pure**.

### Thứ tự đánh giá và lỗi

Trong ví dụ `Add`, Java đánh giá đối số cho `Math.addExact` từ **trái sang phải**. Nếu biểu thức con trái ném lỗi, biểu thức con phải không được đánh giá. Nếu callback hoặc node evaluation có side effect, thứ tự này trở thành quan sát được.

## 27. Pretty-print AST: cấu trúc khác với cách hiển thị

Để in AST thành biểu thức, ta cần đi qua các nhánh:

```java
static String show(Expr expression) {
    if (expression instanceof Lit literal) {
        return Long.toString(literal.value());
    }

    if (expression instanceof Var variable) {
        return variable.name();
    }

    if (expression instanceof Add addition) {
        return "(" + show(addition.left())
            + " + " + show(addition.right()) + ")";
    }

    if (expression instanceof Mul multiply) {
        return "(" + show(multiply.left())
            + " * " + show(multiply.right()) + ")";
    }

    if (expression instanceof Neg negation) {
        return "(-" + show(negation.inner()) + ")";
    }

    throw new IllegalStateException("Unknown expression");
}
```

Với AST ở phần 23:

```text
(x + (2 * (-3)))
```

### Vì sao dùng dấu ngoặc đầy đủ?

Một pretty-printer tối ưu có thể bỏ dấu ngoặc theo độ ưu tiên toán tử và tính kết hợp. Nhưng khi dạy kiểu đệ quy, **đặt đầy đủ dấu ngoặc** giúp làm rõ cấu trúc AST và tránh đổi nghĩa.

Ví dụ:

```text
Add(1, Mul(2, 3))  → (1 + (2 * 3))
Mul(Add(1, 2), 3)  → ((1 + 2) * 3)
```

Đây là hai cây khác nhau, dù cùng chứa các literal 1, 2, 3.

## 28. Duyệt AST để lấy tập biến

Một phép biến đổi **không cần đánh giá biểu thức** là lấy tập tên biến được sử dụng:

\[
vars(Lit(n))=\varnothing
\]

\[
vars(Var(x))=\{x\}
\]

\[
vars(Add(a,b))=vars(a)\cup vars(b)
\]

và tương tự cho `Mul`; `Neg` dùng kết quả của biểu thức con.

```java
static java.util.Set<String> variables(Expr expr) {
    if (expr instanceof Lit) {
        return java.util.Set.of();
    }

    if (expr instanceof Var var) {
        return java.util.Set.of(var.name());
    }

    if (expr instanceof Neg neg) {
        return variables(neg.inner());
    }

    if (expr instanceof Add add) {
        return union(
            variables(add.left()),
            variables(add.right())
        );
    }

    if (expr instanceof Mul mul) {
        return union(
            variables(mul.left()),
            variables(mul.right())
        );
    }

    throw new IllegalStateException("Unknown expression");
}

static java.util.Set<String> union(
        java.util.Set<String> a,
        java.util.Set<String> b) {
    var set = new java.util.HashSet<>(a);
    set.addAll(b);
    return java.util.Set.copyOf(set);
}
```

`Set.copyOf` không cam kết thứ tự duyệt. Nó trả cấu trúc không sửa được qua Set API; với phần tử là `String` immutable, tập kết quả ổn định theo giá trị.

### Một lựa chọn khác để tránh cấp phát lặp lại

Có thể duyệt AST vào một `HashSet<String>` mutable **cục bộ** rồi đóng băng bằng `Set.copyOf` ở cuối. Đó là mutation bên trong, không làm thay đổi AST và không lộ state ra caller. Với AST lớn, phương pháp này thường giảm chi phí cấp phát các tập tạm; vẫn cần xét stack safety.

## 29. Đơn giản hóa AST: phép biến đổi trên cấu trúc

Bởi vì AST là **giá trị**, có thể xây AST mới từ AST cũ:

```text
Add(expr, Lit(0)) → expr
Add(Lit(0), expr) → expr

Mul(expr, Lit(1)) → expr
Mul(Lit(1), expr) → expr
```

Ví dụ:

```text
Add(Lit(0), Mul(Lit(1), Var("x")))
                |
                v
            Var("x")
```

Đó là một cách thực hiện **simplify** theo đệ quy: trước tiên đơn giản hóa các node con, sau đó áp quy tắc ở node hiện tại.

### Cảnh báo luật đại số không tự giữ mọi hành vi lỗi

Trong số học thuần theo \(\mathbb Z\), ta có:

\[
0\times e=0.
\]

Nhưng với evaluator strict:

```java
new Mul(new Lit(0), new Var("missing"))
```

sẽ **báo lỗi biến chưa khai báo**, vì evaluator tính cả hai toán hạng. Nếu rút gọn trực tiếp thành `Lit(0)`, lỗi biến bị **che mất**. Tương tự, khi `e` có tác dụng phụ, bỏ qua `e` thay đổi trace.

Vì vậy:

- Quy tắc `x + 0 → x` thường bảo toàn lỗi khi mọi nhánh cần đánh giá đều còn được đánh giá, với số học nguyên kiểm tra overflow như ví dụ.
- Quy tắc `0 * e → 0` **không** bảo toàn ngữ nghĩa lỗi/effect nếu `e` có thể thất bại.
- Việc rút gọn hằng số có thể **dịch thời điểm lỗi overflow** từ lúc evaluate sang lúc simplify nếu không thiết kế kết quả lỗi phù hợp.
- Một optimizer production cần chứng minh tương đương theo **ngữ nghĩa cụ thể của ngôn ngữ**, không chỉ theo các luật số học trừu tượng.

## 30. Fold của biểu thức: diễn giải và biến đổi cùng một cấu trúc

`Expr` có năm constructor, nên một fold tổng quát cần năm xử lý:

- `onLit : Long → R`;
- `onVar : Name → R`;
- `onAdd : (R,R) → R`;
- `onMul : (R,R) → R`;
- `onNeg : R → R`.

Sơ đồ:

```text
              Expr
               |
               v
         Nhìn constructor
           /    |    \
        Lit    Add    Neg    ...
         |      |      |
       onLit  onAdd   onNeg
              / \
        fold(left) fold(right)
               |
               v
               R
```

Nếu `R=Long` và `onVar` đọc Env, fold có thể **đánh giá biểu thức**.

Nếu `R=String`, fold có thể **định dạng biểu thức**.

Nếu `R=Set<String>`, fold có thể **thu thập tên biến**.

Nếu `R=Expr`, fold có thể **tạo một AST mới** (ví dụ đơn giản hóa hoặc đổi tên biến).

### Một điều kiện cần xem xét

Fold lấy kết quả các node con trước khi kết hợp ở node cha, còn một số ngữ nghĩa cần **short-circuit hoặc điều khiển thứ tự riêng**. Ví dụ khi bổ sung `And`/`Or` boolean, evaluator có thể không muốn đánh giá nhánh phải. Một fold eager thuần túy có thể không phù hợp với ngữ nghĩa lazy. Khi đó có thể dùng **thunks/lazy folds** hoặc evaluator chuyên biệt với điều khiển riêng.

## 31. Cây và AST không phải luôn tương đương

Cả hai là recursive types, nhưng có khác biệt quan trọng:

| Thuộc tính | Cây nhị phân generic | AST biểu thức |
| --- | --- | --- |
| Các constructor | Thường `Empty` và `Node` | `Lit`, `Var`, `Add`, `Mul`, `Neg`, ... |
| Payload | Giá trị cùng loại `T` tại node | Mỗi biến thể có payload và ý nghĩa riêng |
| Số nhánh con | Cố định 0 hoặc 2 theo Node | 0, 1, 2 tùy phép toán |
| Ngữ nghĩa | Cấu trúc dữ liệu, traversal | Cú pháp và cách diễn giải |
| Invariant bổ sung | Có thể là BST/balanced | Có thể yêu cầu type checking, phép toán hợp lệ |
| Kết quả fold | Sum, size, height, map | Eval, pretty, vars, simplify, compile |
| Lỗi điển hình | Hình dạng/cycle/stack | Biến thiếu, type error, overflow |
| Chia sẻ nút | Có thể | Có thể, đôi khi biểu diễn DAG |
| Parser | Không nhất thiết | Thường xây AST từ chuỗi/token |

Không nhất thiết **ép mọi AST** vào một `Tree<Object>` rồi suy constructor từ String `kind`. Mô hình ADT chuyên biệt có thể biểu diễn rõ hơn những trạng thái hợp lệ và giúp compiler bảo vệ nhiều lỗi về hình dạng.

## 32. Kiểu đệ quy và ranh giới tác dụng phụ

Một cây AST bất biến không tự làm mọi thao tác trên nó thuần. Tính thuần phụ thuộc **hành vi xử lý** và **dữ liệu được truyền**.

```java
// Hàm có thể thuần nếu expr là value bất biến,
// env là snapshot ổn định, không có effect ẩn.
long result = eval(expr, java.util.Map.of("x", 11L));
```

Ngược lại:

```java
// Ví dụ phác thảo: mỗi lần gặp Var thì truy vấn DB.
// Không phải evaluator thuần chỉ theo Expr.
long current = repository.lookupVariable(name);
```

Code thứ hai là ví dụ về một dependency I/O, không phải một phương thức Java SE có sẵn.

### Thiết kế hai tầng

```mermaid
flowchart TD
  A["[R] Load expression / bindings"] --> B["[B] Validate + immutable snapshot"]
  B --> C["[V] Expr + Env"]
  C --> D["[P] eval / simplify / variables"]
  D --> E["[V] Evaluation result"]
  E --> F["[W] Persist / publish"]
  F --> G{"[C] Success / Conflict / Error"}
```

Đưa dữ liệu có thể thay đổi ở database, config hay clock vào **value inputs ổn định** sẽ làm pure core dễ suy luận và test hơn. Tuy nhiên, snapshot có thể stale và conditional write vẫn cần transaction/version/idempotency theo yêu cầu.

### Khi môi trường phụ thuộc thời gian thực

Nếu biến `stock` thật sự phải đọc tại thời điểm commit, không thể chỉ dựa vào một `Map` đã chụp cách đây lâu. Hãy tách phần tính toán sơ bộ khỏi **kiểm tra điều kiện động ở ranh giới ghi**. Tính bất biến mô hình **không thay thế** consistency của nguồn ngoài.

## 33. Lab Java 17+: ba kiểu đệ quy trong cùng một chương trình

Trong phần lab, ta định nghĩa ba họ kiểu:

1. **`IntSeq`**: danh sách số nguyên, `Nil | Cons(head,tail)`.
2. **`IntTree`**: cây nhị phân số nguyên, `Empty | Branch(value,left,right)`.
3. **`Expr`**: biểu thức, `Literal | Variable | Plus | Times | Negative`.

Chúng ta dùng kiểu `int`/`long` cụ thể trong lab để người học tập trung vào **cấu trúc đệ quy**, không bị phân tán bởi những chi tiết type erasure và unchecked casts của Java generics. Các ví dụ `MiniList<T>`, `Tree<T>` ở phần trước thể hiện cách mở rộng sang kiểu tổng quát.

### Hợp đồng dữ liệu

- Tất cả nhánh đệ quy bắt buộc không null.
- `IntSeq` và `IntTree` không chứa object phần tử mutable vì payload là primitive `int`.
- `Expr` không giữ reference tới một biến global hay bảng ký hiệu mutable.
- Thao tác `map`/`filter`/`replaceAt` trả **giá trị mới**, không sửa bản cũ.
- Phép tính cộng/nhân/đổi dấu với `long` dùng `Math.*Exact` để phát hiện overflow.
- `eval` nhận `Map<String,Long>` tường minh; test sẽ cấp Map bất biến.
- `simplify` chỉ sử dụng các quy tắc giữ nghĩa lỗi trong mô hình evaluator strict đang dùng, không rút gọn `0 * e` tùy tiện.
- Các thao tác recursion trên cây/AST trong lab **chưa stack-safe cho độ sâu tùy ý**; đây là giới hạn có chủ ý để minh họa cấu trúc.

## 34. Chương trình `RecursiveTypesLab.java` hoàn chỉnh

Tạo file `RecursiveTypesLab.java`, dùng Java 17 trở lên:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;
import java.util.function.LongBinaryOperator;

public class RecursiveTypesLab {

    // ====== 1. Recursive List ======

    sealed interface IntSeq permits Nil, Cons {}

    record Nil() implements IntSeq {}

    record Cons(int head, IntSeq tail) implements IntSeq {
        Cons {
            Objects.requireNonNull(tail, "tail");
        }
    }

    static IntSeq of(int... source) {
        Objects.requireNonNull(source, "source");

        // Bản array đầu vào không được giữ làm state.
        IntSeq result = new Nil();

        for (int i = source.length - 1; i >= 0; i--) {
            result = new Cons(source[i], result);
        }

        return result;
    }

    static List<Integer> toJavaList(IntSeq source) {
        Objects.requireNonNull(source, "source");

        ArrayList<Integer> result = new ArrayList<>();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            result.add(c.head());
            cursor = c.tail();
        }

        if (!(cursor instanceof Nil)) {
            throw new IllegalStateException(
                "Unknown list branch"
            );
        }

        return List.copyOf(result);
    }

    static IntSeq reverse(IntSeq source) {
        Objects.requireNonNull(source, "source");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            reversed = new Cons(c.head(), reversed);
            cursor = c.tail();
        }

        if (!(cursor instanceof Nil)) {
            throw new IllegalStateException(
                "Unknown list branch"
            );
        }

        return reversed;
    }

    static IntSeq map(
            IntSeq source,
            IntUnaryOperator transform) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(transform, "transform");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            reversed = new Cons(
                transform.applyAsInt(c.head()),
                reversed
            );
            cursor = c.tail();
        }

        // Vì đã prepend lúc đi tới, cần reverse một lần.
        return reverse(reversed);
    }

    static IntSeq filter(
            IntSeq source,
            IntPredicate condition) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(condition, "condition");

        IntSeq reversed = new Nil();
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            if (condition.test(c.head())) {
                reversed = new Cons(c.head(), reversed);
            }
            cursor = c.tail();
        }

        return reverse(reversed);
    }

    static long foldLeft(
            IntSeq source,
            long initial,
            LongBinaryOperator combine) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(combine, "combine");

        long result = initial;
        IntSeq cursor = source;

        while (cursor instanceof Cons c) {
            result = combine.applyAsLong(
                result,
                c.head()
            );
            cursor = c.tail();
        }

        return result;
    }

    // ====== 2. Recursive Binary Tree ======

    sealed interface IntTree permits Empty, Branch {}

    record Empty() implements IntTree {}

    record Branch(
            int value,
            IntTree left,
            IntTree right) implements IntTree {

        Branch {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    static IntTree sampleTree() {
        return new Branch(
            10,
            new Branch(
                5, new Empty(), new Empty()
            ),
            new Branch(
                20,
                new Branch(
                    15, new Empty(), new Empty()
                ),
                new Branch(
                    30, new Empty(), new Empty()
                )
            )
        );
    }

    static int treeSize(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Empty) {
            return 0;
        }

        if (tree instanceof Branch b) {
            return Math.addExact(
                1,
                Math.addExact(
                    treeSize(b.left()),
                    treeSize(b.right())
                )
            );
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    static int treeHeight(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        if (tree instanceof Empty) {
            return 0;
        }

        if (tree instanceof Branch b) {
            return Math.addExact(
                1,
                Math.max(
                    treeHeight(b.left()),
                    treeHeight(b.right())
                )
            );
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    private static void appendInOrder(
            IntTree tree,
            List<Integer> output) {

        if (tree instanceof Empty) {
            return;
        }

        if (tree instanceof Branch b) {
            appendInOrder(b.left(), output);
            output.add(b.value());
            appendInOrder(b.right(), output);
            return;
        }

        throw new IllegalStateException(
            "Unknown tree branch"
        );
    }

    static List<Integer> inOrder(IntTree tree) {
        Objects.requireNonNull(tree, "tree");

        ArrayList<Integer> output = new ArrayList<>();
        appendInOrder(tree, output);

        return List.copyOf(output);
    }

    // Path: "" = gốc, "L" = con trái,
    // "RL" = trái của con phải, v.v.
    static IntTree replaceAt(
            IntTree tree,
            String path,
            int newValue) {

        Objects.requireNonNull(tree, "tree");
        Objects.requireNonNull(path, "path");

        return replaceAt(tree, path, 0, newValue);
    }

    private static IntTree replaceAt(
            IntTree tree,
            String path,
            int index,
            int newValue) {

        if (!(tree instanceof Branch b)) {
            throw new IllegalArgumentException(
                "Path does not name a node"
            );
        }

        if (index == path.length()) {
            return new Branch(
                newValue, b.left(), b.right()
            );
        }

        char direction = path.charAt(index);

        if (direction == 'L') {
            return new Branch(
                b.value(),
                replaceAt(
                    b.left(), path, index + 1, newValue
                ),
                b.right()
            );
        }

        if (direction == 'R') {
            return new Branch(
                b.value(),
                b.left(),
                replaceAt(
                    b.right(), path, index + 1, newValue
                )
            );
        }

        throw new IllegalArgumentException(
            "Only L and R are valid path characters"
        );
    }

    // ====== 3. Recursive Expression AST ======

    sealed interface Expr
            permits Literal, Variable, Plus, Times, Negative {}

    record Literal(long value) implements Expr {}

    record Variable(String name) implements Expr {
        Variable {
            name = Objects.requireNonNull(
                name, "name"
            ).strip();

            if (name.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank variable"
                );
            }
        }
    }

    record Plus(
            Expr left,
            Expr right) implements Expr {

        Plus {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Times(
            Expr left,
            Expr right) implements Expr {

        Times {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Negative(Expr inner) implements Expr {
        Negative {
            Objects.requireNonNull(inner, "inner");
        }
    }

    static long eval(
            Expr expression,
            Map<String, Long> environment) {

        Objects.requireNonNull(
            expression, "expression"
        );
        Objects.requireNonNull(
            environment, "environment"
        );

        if (expression instanceof Literal l) {
            return l.value();
        }

        if (expression instanceof Variable v) {
            Long value = environment.get(v.name());

            if (value == null) {
                throw new IllegalArgumentException(
                    "Unknown variable: " + v.name()
                );
            }

            return value;
        }

        if (expression instanceof Plus a) {
            return Math.addExact(
                eval(a.left(), environment),
                eval(a.right(), environment)
            );
        }

        if (expression instanceof Times m) {
            return Math.multiplyExact(
                eval(m.left(), environment),
                eval(m.right(), environment)
            );
        }

        if (expression instanceof Negative n) {
            return Math.negateExact(
                eval(n.inner(), environment)
            );
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static String show(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        if (expression instanceof Literal l) {
            return Long.toString(l.value());
        }

        if (expression instanceof Variable v) {
            return v.name();
        }

        if (expression instanceof Plus a) {
            return "(" + show(a.left())
                + " + " + show(a.right()) + ")";
        }

        if (expression instanceof Times m) {
            return "(" + show(m.left())
                + " * " + show(m.right()) + ")";
        }

        if (expression instanceof Negative n) {
            return "(-" + show(n.inner()) + ")";
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    private static void collectVariables(
            Expr expression,
            Set<String> result) {

        if (expression instanceof Literal) {
            return;
        }

        if (expression instanceof Variable v) {
            result.add(v.name());
            return;
        }

        if (expression instanceof Plus a) {
            collectVariables(a.left(), result);
            collectVariables(a.right(), result);
            return;
        }

        if (expression instanceof Times m) {
            collectVariables(m.left(), result);
            collectVariables(m.right(), result);
            return;
        }

        if (expression instanceof Negative n) {
            collectVariables(n.inner(), result);
            return;
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static Set<String> variables(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        HashSet<String> result = new HashSet<>();
        collectVariables(expression, result);

        return Set.copyOf(result);
    }

    // Chỉ những quy tắc không bỏ đánh giá
    // một biểu thức con có thể lỗi.
    static Expr simplify(Expr expression) {
        Objects.requireNonNull(
            expression, "expression"
        );

        if (expression instanceof Literal
                || expression instanceof Variable) {
            return expression;
        }

        if (expression instanceof Negative n) {
            return new Negative(simplify(n.inner()));
        }

        if (expression instanceof Plus a) {
            Expr left = simplify(a.left());
            Expr right = simplify(a.right());

            if (left instanceof Literal l
                    && l.value() == 0L) {
                return right;
            }

            if (right instanceof Literal r
                    && r.value() == 0L) {
                return left;
            }

            return new Plus(left, right);
        }

        if (expression instanceof Times m) {
            Expr left = simplify(m.left());
            Expr right = simplify(m.right());

            if (left instanceof Literal l
                    && l.value() == 1L) {
                return right;
            }

            if (right instanceof Literal r
                    && r.value() == 1L) {
                return left;
            }

            // Không rút gọn 0 * e thành 0 vì
            // e có thể ném lỗi khi được đánh giá.
            return new Times(left, right);
        }

        throw new IllegalStateException(
            "Unknown expression branch"
        );
    }

    static Expr sampleExpression() {
        // x + 2 * (-3)
        return new Plus(
            new Variable("x"),
            new Times(
                new Literal(2L),
                new Negative(new Literal(3L))
            )
        );
    }

    public static void main(String[] args) {
        // Recursive List: giữ bản cũ và tạo bản mới.
        IntSeq seq = of(1, 2, 3, 4);
        IntSeq doubled = map(
            seq, n -> Math.multiplyExact(n, 2)
        );
        IntSeq even = filter(
            seq, n -> n % 2 == 0
        );

        System.out.println(toJavaList(seq));
        // [1, 2, 3, 4]

        System.out.println(toJavaList(doubled));
        // [2, 4, 6, 8]

        System.out.println(toJavaList(even));
        // [2, 4]

        System.out.println(
            foldLeft(seq, 0L, Math::addExact)
        ); // 10

        // Recursive Tree: path copying.
        IntTree originalTree = sampleTree();
        IntTree changedTree = replaceAt(
            originalTree, "RL", 16
        );

        System.out.println(treeSize(originalTree));
        // 5

        System.out.println(treeHeight(originalTree));
        // 3

        System.out.println(inOrder(originalTree));
        // [5, 10, 15, 20, 30]

        System.out.println(inOrder(changedTree));
        // [5, 10, 16, 20, 30]

        // Recursive AST: evaluate, show, simplify.
        Expr expr = sampleExpression();
        Map<String, Long> env = Map.of("x", 11L);

        System.out.println(show(expr));
        // (x + (2 * (-3)))

        System.out.println(eval(expr, env));
        // 5

        System.out.println(
            variables(expr).equals(Set.of("x"))
        ); // true

        Expr redundant = new Plus(
            new Literal(0L),
            new Times(
                new Literal(1L),
                new Variable("x")
            )
        );

        Expr reduced = simplify(redundant);

        System.out.println(show(reduced));
        // x

        System.out.println(eval(reduced, env));
        // 11

        System.out.println(show(redundant));
        // (0 + (1 * x))
    }
}
```

### Các điểm đáng chú ý

- `IntSeq` dùng `Cons` và `Nil`, nhưng `map`/`filter` duyệt bằng vòng lặp để tránh giữ chuỗi call stack dài.
- `map` dùng local accumulator đảo rồi `reverse` một lần để bảo toàn thứ tự.
- `foldLeft` nhận hành vi gộp qua `LongBinaryOperator`, có thể dùng cùng dữ liệu để tính nhiều loại kết quả.
- `IntTree` minh họa **hai nhánh đệ quy**, không giả định toàn cây là BST.
- `replaceAt` tạo lại nút trên đường đi, chia sẻ các nhánh không đổi; nó từ chối đường dẫn sai.
- `Expr` có nhiều constructor với arity khác nhau, được phân loại bằng `instanceof` pattern của Java 17.
- `eval` đọc `environment` **được truyền vào**; với Map bất biến, không có truy cập cấu hình ẩn.
- `variables` dùng một `HashSet` local, cuối cùng trả `Set.copyOf` không thể sửa qua API Set.
- `simplify` chỉ bỏ các phần tử trung hòa 0 của cộng và 1 của nhân; tránh quy tắc có thể xóa đường báo lỗi của biểu thức con.
- `Math.addExact`, `multiplyExact` và `negateExact` làm overflow trở thành lỗi rõ ràng.

### Phạm vi của chương trình

Đây là **bài thực hành mô hình và xử lý kiểu đệ quy**, không phải parser hoàn chỉnh, trình thông dịch production hay thư viện persistent collection tối ưu. Các cây/AST rất sâu vẫn có thể gây stack overflow khi chạy `eval`, `show`, `simplify`, `treeSize` hoặc `replaceAt`. `Map` môi trường trong chương trình là immutable, nhưng method nhận interface `Map` không cưỡng chế điều đó ở cấp kiểu.

## 35. Kết quả mong đợi và cách kiểm tra tính bất biến

Từ `main`:

| Phần | Lời gọi | Kết quả |
| --- | --- | --- |
| List gốc | `toJavaList(seq)` | `[1, 2, 3, 4]` |
| Map nhân đôi | `toJavaList(doubled)` | `[2, 4, 6, 8]` |
| Lọc chẵn | `toJavaList(even)` | `[2, 4]` |
| Fold cộng | `foldLeft(seq,0,addExact)` | `10` |
| Size cây | `treeSize(originalTree)` | `5` |
| Height cây | `treeHeight(originalTree)` | `3` |
| Inorder cây cũ | `inOrder(originalTree)` | `[5, 10, 15, 20, 30]` |
| Inorder cây mới | `inOrder(changedTree)` | `[5, 10, 16, 20, 30]` |
| Hiển thị Expr | `show(expr)` | `(x + (2 * (-3)))` |
| Evaluate | `eval(expr, Map.of("x",11L))` | `5` |
| Tập biến | `variables(expr).equals(Set.of("x"))` | `true` |
| Hiển thị Expr rút gọn | `show(reduced)` | `x` |
| Evaluate rút gọn | `eval(reduced,env)` | `11` |

### Bản cũ và bản mới

`replaceAt(originalTree,"RL",16)` không gọi setter. Nó tạo:

- Gốc mới;
- Node bên phải mới;
- Leaf `16` mới.

Nó có thể chia sẻ:

- Node `5` và các nhánh Empty của nó;
- Node `30` và các nhánh Empty của nó.

Sự chia sẻ này an toàn trong lab vì các node chỉ chứa `int` và những `IntTree` bất biến.

### Bản Seq gốc

`map` và `filter` tạo IntSeq mới, không thay đổi `seq`. Đây là phép biến đổi theo giá trị, không phải mutation của collection caller.

### Bản Expr gốc

`simplify(redundant)` không sửa một operand trong `redundant`; nó trả một Expr khác. `show(redundant)` sau đó vẫn có các node cộng/nhân cũ.

## 36. JUnit 5: kiểm thử mô hình và các trường hợp cơ sở

JUnit 5 cần dependency ngoài Java SE. File `RecursiveTypesLabTest.java` sau giả định ở cùng package với `RecursiveTypesLab`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RecursiveTypesLabTest {

    @Test
    void emptyListIsTheBaseCase() {
        var empty = new RecursiveTypesLab.Nil();

        assertEquals(List.of(),
            RecursiveTypesLab.toJavaList(empty));
        assertEquals(0L,
            RecursiveTypesLab.foldLeft(
                empty, 0L, Math::addExact
            ));
    }

    @Test
    void mapAndFilterKeepTheOriginalList() {
        var input = RecursiveTypesLab.of(1, 2, 3, 4);

        var doubled = RecursiveTypesLab.map(
            input, n -> Math.multiplyExact(n, 2)
        );
        var even = RecursiveTypesLab.filter(
            input, n -> n % 2 == 0
        );

        assertEquals(
            List.of(1, 2, 3, 4),
            RecursiveTypesLab.toJavaList(input)
        );
        assertEquals(
            List.of(2, 4, 6, 8),
            RecursiveTypesLab.toJavaList(doubled)
        );
        assertEquals(
            List.of(2, 4),
            RecursiveTypesLab.toJavaList(even)
        );
    }

    @Test
    void reversingTwiceRestoresTheSameValues() {
        var input = RecursiveTypesLab.of(3, 1, 4);

        var twice = RecursiveTypesLab.reverse(
            RecursiveTypesLab.reverse(input)
        );

        assertEquals(
            RecursiveTypesLab.toJavaList(input),
            RecursiveTypesLab.toJavaList(twice)
        );
    }

    @Test
    void treeBaseCaseHasZeroSizeAndHeight() {
        var empty = new RecursiveTypesLab.Empty();

        assertEquals(
            0, RecursiveTypesLab.treeSize(empty)
        );
        assertEquals(
            0, RecursiveTypesLab.treeHeight(empty)
        );
        assertEquals(
            List.of(), RecursiveTypesLab.inOrder(empty)
        );
    }

    @Test
    void updatingTreePathKeepsOldTree() {
        var before = RecursiveTypesLab.sampleTree();
        var after = RecursiveTypesLab.replaceAt(
            before, "RL", 16
        );

        assertEquals(
            List.of(5, 10, 15, 20, 30),
            RecursiveTypesLab.inOrder(before)
        );
        assertEquals(
            List.of(5, 10, 16, 20, 30),
            RecursiveTypesLab.inOrder(after)
        );
        assertEquals(5, RecursiveTypesLab.treeSize(after));
    }

    @Test
    void invalidPathIsRejected() {
        var tree = RecursiveTypesLab.sampleTree();

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.replaceAt(
                tree, "LR", 99
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.replaceAt(
                tree, "LX", 99
            )
        );
    }

    @Test
    void expressionUsesExplicitEnvironment() {
        var expr =
            RecursiveTypesLab.sampleExpression();
        var env = Map.of("x", 11L);

        assertEquals(5L,
            RecursiveTypesLab.eval(expr, env));
        assertEquals(Set.of("x"),
            RecursiveTypesLab.variables(expr));
        assertEquals(
            "(x + (2 * (-3)))",
            RecursiveTypesLab.show(expr)
        );
    }

    @Test
    void missingVariableIsNotSilentlyTreatedAsZero() {
        var expr = new RecursiveTypesLab.Variable("y");

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of("x", 1L)
            )
        );
    }

    @Test
    void checkedArithmeticRejectsOverflow() {
        var expr = new RecursiveTypesLab.Plus(
            new RecursiveTypesLab.Literal(
                Long.MAX_VALUE
            ),
            new RecursiveTypesLab.Literal(1L)
        );

        assertThrows(
            ArithmeticException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of()
            )
        );
    }

    @Test
    void simplifyPreservesValueAndOldStructure() {
        var original = new RecursiveTypesLab.Plus(
            new RecursiveTypesLab.Literal(0L),
            new RecursiveTypesLab.Times(
                new RecursiveTypesLab.Literal(1L),
                new RecursiveTypesLab.Variable("x")
            )
        );

        var reduced =
            RecursiveTypesLab.simplify(original);

        assertEquals("x",
            RecursiveTypesLab.show(reduced));
        assertEquals(
            "(0 + (1 * x))",
            RecursiveTypesLab.show(original)
        );
        assertEquals(
            RecursiveTypesLab.eval(
                original, Map.of("x", 8L)
            ),
            RecursiveTypesLab.eval(
                reduced, Map.of("x", 8L)
            )
        );
    }

    @Test
    void multiplyZeroDoesNotHideMissingVariable() {
        var expr = new RecursiveTypesLab.Times(
            new RecursiveTypesLab.Literal(0L),
            new RecursiveTypesLab.Variable("missing")
        );

        var reduced = RecursiveTypesLab.simplify(expr);

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                expr, Map.of()
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> RecursiveTypesLab.eval(
                reduced, Map.of()
            )
        );
    }
}
```

### Các dạng lỗi cần tách biệt

- **Constructor error:** child null hoặc variable name trống.
- **Evaluation error:** biến không tồn tại trong Env.
- **Arithmetic error:** giá trị ngoài miền `long`.
- **Traversal error:** đường dẫn cây không tồn tại.
- **Resource limitation:** cấu trúc rất sâu có thể làm recursion tràn stack.

Các test trên minh họa hợp đồng của **những trường hợp phổ biến**, không chứng minh mọi AST hoặc graph đều an toàn. Đặc biệt, việc kiểm thử tính nhất quán với database/lazy source là nhiệm vụ của boundary tích hợp, không phải trách nhiệm của model in-memory.

## 37. Property-based testing và luật của cấu trúc đệ quy

Ngoài ví dụ cụ thể, có thể kiểm tra những luật tổng quát cho tất cả dữ liệu hợp lệ trong miền:

### List: map identity

\[
map(id,xs)=xs.
\]

### List: map composition

\[
map(g,map(f,xs))=map(g\circ f,xs).
\]

### List: reverse involution

\[
reverse(reverse(xs))=xs.
\]

### List: filter luôn không dài hơn nguồn

\[
length(filter(p,xs))\le length(xs).
\]

### Tree: size không đổi khi chỉ thay giá trị

\[
size(replaceAt(t,p,v))=size(t)
\]

với `p` là đường tới một Node hiện có.

### Tree: mirror twice

\[
mirror(mirror(t))=t.
\]

### Expr: hiển thị không đồng nghĩa eval

`show(expr)` tạo một String mô tả cú pháp. Không nên dùng `show` như một bằng chứng rằng `expr` đánh giá được trong mọi Env.

### Expr: simplify giữ giá trị trên miền xác định

\[
eval(simplify(e),env)=eval(e,env)
\]

với bộ quy tắc simplification được chứng minh phù hợp **ngữ nghĩa lỗi/overflow** và đầu vào hợp lệ. Khi biểu thức con có thể thất bại, property nên so **cùng thành công hoặc cùng loại lỗi**, không chỉ lấy những trường hợp tạo ra số.

### Dữ liệu ngẫu nhiên để kiểm thử

Dùng generator sinh một cấu trúc quy nạp có **giới hạn độ sâu**:

```text
genExpr(depth = 0):
    Lit(random)
    | Var(name)

genExpr(depth > 0):
    Lit
    | Var
    | Add(genExpr(depth-1), genExpr(depth-1))
    | Mul(genExpr(depth-1), genExpr(depth-1))
    | Neg(genExpr(depth-1))
```

Đây là **pseudocode** của generator, không phải mã Java SE hoàn chỉnh. Giới hạn độ sâu giúp test hữu hạn, tránh AST quá lớn và stack overflow không liên quan mục tiêu kiểm thử.

Để kiểm tra luật trên các giá trị `long` mà không có overflow, cần chọn miền số nhỏ đủ an toàn hoặc chuyển kết quả/lỗi thành một kiểu `Result` có thể so sánh. Một số thử nghiệm hữu hạn không phải chứng minh toán học cho mọi giá trị.

## 38. Độ sâu, stack safety và kỹ thuật xử lý dữ liệu lớn

Một định nghĩa đệ quy đẹp **không bảo đảm** một cài đặt Java dùng recursion sẽ chạy an toàn với cấu trúc có hàng triệu nút.

### Chi phí cơ bản

| Thao tác | Cấu trúc | Thời gian thường gặp | Call stack bổ sung |
| --- | --- | --- | --- |
| `length` bằng đệ quy | Cons-list \(n\) phần tử | \(O(n)\) | \(O(n)\) |
| `length` bằng `while` | Cons-list | \(O(n)\) | \(O(1)\) |
| `map` dùng reversed builder | Cons-list | \(O(n)\) | \(O(1)\), tạo \(O(n)\) node |
| `filter` dùng reversed builder | Cons-list | \(O(n)\) | \(O(1)\), tạo theo số phần tử giữ |
| `treeSize` | Cây \(n\) node | \(O(n)\) | \(O(h)\) |
| `treeHeight` | Cây \(n\) node | \(O(n)\) | \(O(h)\) |
| `inOrder` có builder | Cây \(n\) node | \(O(n)\) | \(O(h)\) và \(O(n)\) output |
| `replaceAt` có đường đi | Cây, path dài \(h_p\) | \(O(h_p)\) | \(O(h_p)\), tạo \(O(h_p)\) node |
| `eval` | AST \(n\) node | Thường \(O(n)\) | \(O(h)\) |
| `show` dùng ghép String ngây thơ | AST \(n\) node | Có thể tệ hơn \(O(n)\) | \(O(h)\) và dữ liệu kết quả |

Trong bảng, \(h\) là chiều cao cây và \(h_p\) là độ dài đường được cập nhật.

**Lưu ý:** `show` dùng phép nối String ở mỗi nút có thể copy lại nội dung của chuỗi con nhiều lần, khiến trường hợp cây lệch xấu có thể tiến tới thời gian \(O(n^2)\). Một `StringBuilder` local dùng trong traversal có thể giúp giảm công việc sao chép chuỗi.

### Cách xử lý độ sâu lớn

1. **Vòng lặp và con trỏ local** cho list một nhánh.
2. **Explicit stack bằng `Deque`** cho tree/AST thay vì dựa vào Java call stack.
3. **Giới hạn độ sâu từ parser/input**, nhất là khi nguồn không đáng tin cậy.
4. **Chia lô (chunking)** khi xử lý collection lớn.
5. **Trampoline/thunk** khi có nhu cầu kiểm soát việc thực thi recursion ở cấp framework, dù phải cân nhắc allocation và độ phức tạp.
6. **Persistent data structure** tối ưu để cập nhật/duyệt theo workload, không chỉ dùng liên kết Cons nếu cần random access.

### Java không cam kết tail-call optimization

Ngay cả khi recursive call là bước cuối cùng:

```java
static long sumTail(IntList list, long acc) {
    if (list instanceof EmptyInt) {
        return acc;
    }

    LinkInt node = (LinkInt) list;

    return sumTail(
        node.tail(),
        Math.addExact(acc, node.head())
    );
}
```

đoạn này **vẫn có thể StackOverflowError** khi list rất dài trên JVM. Biến thành `while` thường là giải pháp đơn giản hơn khi không cần logic phức tạp.

## 39. Thiết kế bất biến và quyền sở hữu giá trị đệ quy

Một `record` chứa child có `final` reference **không tự bảo đảm** toàn bộ graph bất biến sâu.

### Ví dụ nguy hiểm

```java
final class MutableToken {
    String text;
    MutableToken(String text) {
        this.text = text;
    }
}

record TokenTree(
    MutableToken value,
    java.util.List<TokenTree> children) {

    TokenTree {
        children = java.util.List.copyOf(children);
    }
}
```

Tuy `children` là List không sửa được qua API kết quả, `value` vẫn là `MutableToken` có thể thay đổi.

```java
MutableToken token = new MutableToken("original");
TokenTree tree = new TokenTree(
    token,
    java.util.List.of()
);

token.text = "changed";

System.out.println(tree.value().text); // changed
```

### Cách mô hình hóa theo giá trị

```java
record TokenValue(String text) {
    TokenValue {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Blank token");
        }
    }
}

record ValueTree(
    TokenValue value,
    java.util.List<ValueTree> children) {

    ValueTree {
        java.util.Objects.requireNonNull(value);
        children = java.util.List.copyOf(children);
    }
}
```

Vì các node con là `ValueTree` và payload là `TokenValue` bất biến theo hợp đồng, ta có thể chia sẻ những nhánh không đổi giữa các phiên bản mà không lo chúng bị sửa ngầm.

### Đọc snapshot nguồn mutable phải nhất quán

Nếu xây `ValueTree` từ DOM, ORM entity hay SDK bean đang được writer khác sửa, mapper có thể đọc các field ở **những thời điểm khác nhau**. Sau khi dựng xong, value tree có thể bất biến nhưng phản ánh một tổ hợp dữ liệu không từng tồn tại như một snapshot nguyên tử. Cần transaction, lock do các bên cùng tuân thủ hoặc một API snapshot phù hợp tại boundary.

### Caching và equality

Record `equals`/`hashCode` tính theo các component và thường đi sâu qua những node record con. Với cấu trúc rất sâu hoặc graph cyclic tùy thiết kế, việc so sánh/in có thể đắt hoặc lặp vô hạn. Không mặc định việc dùng record khiến mọi phép so sánh cây đều \(O(1)\).

## 40. Những ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận / lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| “Kiểu đệ quy bắt buộc viết hàm đệ quy” | Dễ tràn stack trên Java | Dùng vòng lặp/explicit stack |
| “Không có trường hợp cơ sở vẫn dựng được danh sách hữu hạn” | Không có điểm kết thúc trong mô hình quy nạp thường | Thiết kế Nil/Empty/Literal |
| “Nil nên biểu diễn bằng null ở mọi chỗ” | Nhầm kết thúc hợp lệ với dữ liệu thiếu | Biến thể Nil rõ nghĩa |
| “`sealed` đảm bảo mọi chuỗi `if` xử lý đủ nhánh” | Có thể quên biến thể khi thay schema | Fallback/test/exhaustiveness phù hợp |
| “`record` tức là deep immutable” | Payload có thể là bean mutable | Snapshot sâu theo domain |
| “`List.copyOf` copy mọi object con” | Alias của element vẫn tồn tại | Chuyển bean thành value |
| “Cons-list dùng như ArrayList và truy cập index O(1)” | Truy cập phần tử thứ k cần đi qua k nút | Chọn cấu trúc phù hợp |
| “Append vào cons-list bất biến luôn O(1)” | Phải tạo lại prefix | Prepend O(1), append thường O(n) |
| “Map giữ nguyên shape đồng nghĩa giữ BST invariant” | Giá trị mới có thể phá thứ tự tìm kiếm | Kiểm tra điều kiện về phép biến đổi |
| “Hai nhánh của Node luôn có identity khác nhau” | Có thể chia sẻ child trong DAG | Phân biệt occurrences và identity |
| “`size` luôn đếm object riêng biệt” | DAG có alias làm cách đếm khác | Định nghĩa ngữ nghĩa đếm |
| “Cây nhị phân nào inorder cũng tăng dần” | Chỉ đúng với BST hợp lệ | Tách ADT Tree và invariant BST |
| “AST là số đã tính sẵn” | AST chỉ mô tả cú pháp | Eval nhận Env và ngữ nghĩa |
| “Var thiếu trong Env là số 0” | Che lỗi biến chưa được định nghĩa | Trả lỗi rõ hoặc Result |
| “Rút gọn `0 * e` luôn an toàn” | Có thể bỏ lỗi/side effect của e | Theo ngữ nghĩa strict thực tế |
| “Map/Reduce bảo đảm callback thuần” | Lambda có thể có I/O/mutation | Kiểm tra callback |
| “Phép luật Functor đúng dù callback stateful” | Hai đường hợp thành có effect trace khác | Đặt giả định purity rõ |
| “Thêm node mới tự cập nhật DB” | Value model không có I/O | Shell lưu với version/transaction |
| “Tính bất biến làm mọi snapshot đều mới nhất” | Snapshot có thể stale | Kiểm tra version tại ghi |
| “Curry/fold luôn cần thư viện category theory” | Gia tăng abstraction không cần thiết | Bắt đầu từ constructor + base case |
| “`show` AST rất lớn luôn O(n)” | Nối String lặp có thể O(n²) | StringBuilder/explicit traversal |
| “Java 17 dùng switch pattern sealed mặc định” | Pattern switch còn preview ở Java 17 | Dùng `instanceof` pattern |
| “Đệ quy đuôi luôn an toàn stack trên JVM” | JVM không cam kết TCO | Dùng vòng lặp |
| “Hash/equality của cây record là O(1)” | Có thể duyệt toàn graph | Cân nhắc kích thước và cycle |

## 41. Bài tập tự luyện

### Bài 1 — Nhận diện đệ quy của kiểu

Trong `Cons<T>(head:T,tail:List<T>)`, thành phần nào khiến type đệ quy? Có cần gọi một hàm đệ quy để tạo `Cons` không?

### Bài 2 — Trường hợp cơ sở

Cho định nghĩa `OnlyNode = Node(OnlyNode)` không có constructor cơ sở. Vì sao khó xây một giá trị hữu hạn theo cách dựng quy nạp thông thường?

### Bài 3 — Sum và product

Giải thích trong công thức \(List(A)=1+A\times List(A)\) ký hiệu \(+\) và \(\times\) biểu thị điều gì.

### Bài 4 — Danh sách ba phần tử

Viết giá trị cons-list chứa 4, 5, 6 theo đúng thứ tự, kết thúc bằng Nil.

### Bài 5 — Độ dài

Tính tay `length(Cons(4,Cons(5,Nil)))`. Viết hai phương án: đệ quy và vòng lặp.

### Bài 6 — Map identity

Nếu `map(id,[1,2,3])` tạo một List mới, vì sao có thể nói kết quả bằng input theo luật Functor?

### Bài 7 — Filter và hiệu ứng

Nếu predicate in log, vì sao hai cài đặt `filter` với thứ tự đi qua tail khác nhau có thể in log khác nhau dù cùng giá trị kết quả?

### Bài 8 — FoldLeft so với FoldRight

Với List `[1,2,3]` và phép trừ, tính `foldLeft(0,subtract)` và `foldRight(0,subtract)`.

### Bài 9 — Reverse

Giải thích cách đảo danh sách theo accumulator mà không thay node cũ.

### Bài 10 — Append

Vì sao append vào cuối cons-list bất biến thông thường phải sao chép prefix, còn prepend có thể O(1)?

### Bài 11 — Size và height

Cho cây `Node(10,Node(5,Empty,Empty),Empty)`. Tính size và height khi `height(Empty)=0`.

### Bài 12 — Ba thứ tự duyệt

Với cây gốc 10, trái 5, phải 20, hãy liệt kê preorder, inorder và postorder.

### Bài 13 — BST

Nếu dùng `mapTree(x -> -x)` cho một BST số nguyên, cây kết quả có còn là BST theo cùng thứ tự số học không?

### Bài 14 — Path copying

Ở cây mẫu của lab, cập nhật đường `"RL"` từ 15 thành 16 cần tạo lại những node nào? Nhánh nào có thể chia sẻ?

### Bài 15 — DAG

`Node(10,child,child)` có hai reference tới cùng child. Nếu `size` định nghĩa là số lần xuất hiện khi trải cây, kết quả có giống số object riêng biệt không?

### Bài 16 — AST

Vẽ cấu trúc AST của biểu thức `x + 2 * (-3)` và xác định các node có 0/1/2 con.

### Bài 17 — Môi trường đánh giá

Với `x=11`, giá trị của `x + 2*(-3)` là bao nhiêu? Nếu Env thiếu x, kết quả nên là gì?

### Bài 18 — Overflow

Tại sao `eval(Plus(Literal(Long.MAX_VALUE),Literal(1)))` cần quy tắc lỗi số học?

### Bài 19 — Rút gọn

Tại sao `Add(0,e)→e` có thể hợp lý nhưng `Mul(0,e)→0` có thể làm sai ngữ nghĩa lỗi trong evaluator strict?

### Bài 20 — Variables

Viết hàm trả `Set<String>` chứa các tên biến xuất hiện trong Expr. Có cần sửa AST không?

### Bài 21 — Cycles

Nếu một model có node mutable được nối thành vòng, dùng `treeSize` đệ quy cây không có visited có thể xảy ra điều gì?

### Bài 22 — Java 17

Vì sao tài liệu dùng `instanceof` pattern thay vì `switch` pattern exhaustive trên sealed hierarchy khi yêu cầu chạy Java 17 mặc định?

### Bài 23 — Hiệu năng

Nếu phải duyệt cây sâu 100.000 node, phương pháp nào có thể thay thế recursion trực tiếp?

### Bài 24 — Equality

Hai cây record có các nút mang giá trị và cấu trúc bằng nhau nhưng được tạo bởi các object khác nhau. Nên dùng `==` hay `equals` để kiểm tra tương đương theo giá trị?

### Bài 25 — Purity

Một evaluator của AST gọi DB mỗi khi gặp `Var`. Kiểu Expr có immutable thì evaluator có thuần không? Thiết kế lại bằng cách nào?

### Bài 26 — ADT mở rộng

Nếu thêm constructor `Divide(left,right)`, cần xem lại những thao tác nào trong hệ thống, kể cả cách xử lý chia cho 0?

## 42. Hướng dẫn giải bài tập

**Bài 1.** Trường `tail:List<T>` khiến kiểu List được dùng trong chính cấu trúc của nó. Việc tạo `Cons` chỉ cần cung cấp một tail đã tồn tại như Nil; không cần **gọi hàm** đệ quy.

**Bài 2.** Không có constructor không cần một giá trị `OnlyNode` khác, nên không có điểm dừng cho cách dựng một giá trị hữu hạn theo các constructor quy nạp. Lazy/coinductive structures hoặc tham chiếu vòng là những mô hình khác, không phải lời giải tự động cho một inductive ADT hữu hạn.

**Bài 3.** \(+\) là **chọn nhánh** Nil hoặc Cons. \(\times\) nghĩa là Cons chứa đồng thời một `A` và một List(A). `1` biểu diễn một trường hợp đơn vị không có payload dữ liệu.

**Bài 4.** `Cons(4,Cons(5,Cons(6,Nil)))`. Với Java lab: `of(4,5,6)`.

**Bài 5.** Độ dài 2. Đệ quy `length(Nil)=0; length(Cons(_,tail))=1+length(tail)`. Vòng lặp duyệt `while(cursor instanceof Cons)`, tăng counter rồi chuyển sang tail.

**Bài 6.** Functor law dùng **equality theo cấu trúc giá trị**, không yêu cầu List có cùng identity. Mỗi phần tử giữ giá trị và thứ tự cũ; những node mới có thể bằng node cũ theo `equals`.

**Bài 7.** Predicate effectful có thể chạy theo thứ tự khác khi xử lý head trước hoặc tail trước. Vì luật về `filter` thường giả định predicate thuần, không suy rằng mọi trace log đều giống nhau chỉ từ giá trị đầu ra.

**Bài 8.** `foldLeft(0,subtract)` = \(((0-1)-2)-3=-6\). `foldRight(0,subtract)` = \(1-(2-(3-0))=2\).

**Bài 9.** Dùng accumulator là Nil; đọc từng head và tạo `Cons(head,acc)`, gán lại biến local `acc`. Node cũ không đổi, thứ tự bị đảo.

**Bài 10.** Prepend chỉ cần `Cons(newHead,oldList)`; append phải tạo lại các link của prefix để node cuối trỏ sang suffix mà không sửa link cũ.

**Bài 11.** Size 2 (node 10 và 5). Height 2 theo định nghĩa Empty=0, nút lá=1.

**Bài 12.** Preorder `[10,5,20]`; inorder `[5,10,20]`; postorder `[5,20,10]`.

**Bài 13.** Không nhất thiết. Đổi dấu có thể đảo thứ tự so sánh của các giá trị; phải xây lại BST hoặc dùng phép biến đổi bảo toàn thứ tự theo invariant cụ thể.

**Bài 14.** Tạo leaf 16, node 20 mới, root 10 mới. Có thể chia sẻ node 5 và node 30 cùng những Empty nhánh khác vì node immutable.

**Bài 15.** Khác. Theo ngữ nghĩa occurrences: root + child trái + child phải là 3. Theo identity của object: root và child là 2 object riêng biệt.

**Bài 16.** `Add(Var("x"),Mul(Lit(2),Neg(Lit(3))))`. `Var/Lit` không có con, `Neg` có một con, `Add/Mul` có hai con.

**Bài 17.** \(11 + 2\times(-3)=5\). Nếu Env thiếu x, báo `UnknownVariable` hoặc trả một nhánh lỗi có kiểu; không mặc định bằng 0.

**Bài 18.** Tổng vượt miền `long` nên số học Java thông thường có thể overflow im lặng. `Math.addExact` ném `ArithmeticException` để báo lỗi rõ.

**Bài 19.** `Add(0,e)` vẫn cần đánh giá `e`, và cộng 0 không tạo overflow mới nếu kết quả `e` là `long` hợp lệ. `Mul(0,e)` theo evaluator strict vẫn đánh giá `e`; bỏ `e` có thể bỏ lỗi biến thiếu hoặc overflow khi tính `e`.

**Bài 20.** Duyệt constructor: Lit trả rỗng, Var trả tên, Add/Mul hợp tập con, Neg dùng tập của con. Không sửa AST; có thể dùng Set builder local rồi đóng băng.

**Bài 21.** Có thể lặp mãi theo chu kỳ, dẫn tới stack overflow hoặc không kết thúc. Với graph, cần visited và quy tắc về identity/giải quyết cycle.

**Bài 22.** `instanceof` pattern matching đã là tính năng chuẩn ở Java 17; pattern matching cho `switch` vẫn là preview, đòi bật preview và chưa thích hợp cho ví dụ mặc định.

**Bài 23.** Dùng `Deque` làm explicit stack, iterative DFS/BFS, hoặc thuật toán giới hạn độ sâu/chia lô phù hợp. Với fold phức tạp, explicit stack có thể lưu cả trạng thái duyệt để xây kết quả sau khi xử lý con.

**Bài 24.** `equals` để so cấu trúc/giá trị của các record, không dùng `==` cho identity khi mục đích là tương đương giá trị.

**Bài 25.** Không. DB là dependency stateful/I/O. Shell tải giá trị của những biến cần thiết vào Env snapshot rồi core `eval(expr,env)`, kèm consistency policy phù hợp ở nơi đọc và nơi ghi.

**Bài 26.** Cập nhật AST sealed hierarchy, evaluation/pretty print/variables/simplify/type checker/parser, tests/generator và các luật về lỗi. Chia cho 0 cần một chính sách rõ (lỗi domain hoặc Result), và phải xem xét overflow với trường hợp như `Long.MIN_VALUE / -1` theo miền số học mong muốn.

## 43. Tổng kết

**Kiểu đệ quy** là cách diễn đạt dữ liệu tự chứa những cấu trúc cùng loại: danh sách là **Nil hoặc Cons(head,tail)**; cây nhị phân là **Empty hoặc Node(value,left,right)**; biểu thức là lựa chọn giữa **hằng, biến và những toán tử có biểu thức con**. **Trường hợp cơ sở** tạo điểm dừng, còn **trường hợp đệ quy** cho phép xây dựng các giá trị có cấu trúc lớn hơn theo quy nạp.

Trong Java 17, `sealed interface` kết hợp với `record` giúp diễn đạt các biến thể của ADT rõ ràng, dù cần quan tâm tới **type erasure**, bất biến nông, xử lý đủ nhánh và cách dùng `instanceof` pattern. Ta có thể dùng recursion để triển khai `length`, `size`, `height`, `eval` hoặc `show`; đồng thời có thể dùng **vòng lặp và explicit stack** khi cấu trúc quá sâu. **Kiểu đệ quy không buộc hàm xử lý phải đệ quy**, đặc biệt trên JVM không cam kết tail-call optimization.

Các phép `map` giữ hình dạng, `filter` có thể bỏ nút, còn `fold` tổng hợp theo từng constructor. Luật Functor và những quy tắc đại số giúp suy luận **khi callback thuần**; một lambda có I/O hoặc state mutable có thể làm khác trace và thứ tự đánh giá. Cây bất biến còn hỗ trợ **path copying** và **structural sharing**, miễn mọi nhánh được chia sẻ thực sự bất biến theo hợp đồng.

Với AST, điều quan trọng là tách **cú pháp** (Expr) khỏi **ngữ nghĩa** (eval nhận Env). Một AST hợp lệ có thể lỗi khi thiếu biến hoặc tràn số. Các phép tối ưu/đơn giản hóa phải bảo toàn cả **ngữ nghĩa lỗi và thời điểm đánh giá**; không áp dụng mù quáng quy tắc \(0\times e=0\) trong evaluator strict nếu `e` có thể thất bại.

**Nguyên tắc kết thúc:** khi mô hình một kiểu đệ quy, hãy hỏi **“Các constructor hợp lệ là gì? Trường hợp cơ sở ở đâu? Mỗi bước đệ quy giảm cấu trúc thế nào? Phép xử lý là thuần hay có hiệu ứng? Cấu trúc có đủ nhỏ để gọi đệ quy trên JVM không?”**. Trả lời được năm câu hỏi này sẽ giúp bạn biểu diễn danh sách, cây và biểu thức **rõ ràng, có thể kiểm chứng và dễ mở rộng** trong thiết kế lập trình hàm.






