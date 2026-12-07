# Đệ quy là gì và mối liên hệ với định nghĩa dữ liệu

**Đệ quy** (*recursion*) là cách định nghĩa một đối tượng hoặc một phép tính bằng chính những đối tượng hoặc phép tính **cùng loại nhưng nhỏ hơn**. Trong chương trình, ta thường thấy một hàm gọi lại chính nó; nhưng ý tưởng sâu hơn nằm ở cách dữ liệu được định nghĩa: **một danh sách là rỗng, hoặc gồm phần tử đầu và một danh sách còn lại; một cây là rỗng, hoặc gồm một nút và các cây con**.

Ví dụ, muốn tính tổng của một dãy số, ta có thể nói:

> Tổng của dãy rỗng bằng 0; tổng của dãy không rỗng bằng phần tử đầu cộng với tổng của phần còn lại.

Đó đồng thời là một **định nghĩa cấu trúc dữ liệu**, một **đặc tả thuật toán** và một gợi ý rất tự nhiên cho hàm đệ quy.

~~~java
static long sumFrom(List<Integer> values, int index) {
    if (index == values.size()) {
        return 0L;
    }
    return Math.addExact(
        values.get(index).longValue(),
        sumFrom(values, index + 1)
    );
}
~~~

Chương trình chưa nên được gọi là tốt chỉ vì dùng đệ quy: cần xác định **điều kiện dừng**, chứng minh **đầu vào giảm dần theo một thước đo**, và đánh giá chi phí **call stack** trên JVM. Bài học này bắt đầu từ mô hình dữ liệu rồi mới đến cách viết hàm, để đệ quy không trở thành mẹo cú pháp.

Bài thuộc chương **Đệ quy** trong module **FUNCTIONAL_PROGRAMMING**: học cách suy luận về pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation, tác dụng phụ và các abstraction như Functor/Monad. Đệ quy là một công cụ nền tảng vì nó diễn đạt **cấu trúc quy nạp** mà không nhất thiết phải sửa một vùng trạng thái dùng chung. Tuy nhiên, lập trình hàm không yêu cầu mọi phép lặp thực tế đều phải dùng lời gọi đệ quy trực tiếp.

Các ví dụ sử dụng **Java 17** và các tính năng ổn định như `record`, `sealed interface`, `instanceof` pattern matching và `Math.*Exact`. Các đoạn nhỏ có thể cần đặt trong một class và thêm import; một ví dụ tự chứa có lệnh biên dịch được trình bày ở phần cuối.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích đệ quy bằng **định nghĩa cơ sở** (*base case*) và **bước quy nạp** (*recursive case*).
- Phân biệt **dữ liệu định nghĩa đệ quy** và **hàm chạy đệ quy**; hiểu vì sao hai khái niệm liên quan nhưng không đồng nhất.
- Nhận ra cấu trúc **rỗng/không rỗng** của danh sách và **rỗng/nút có cây con** của cây.
- Chuyển định nghĩa dữ liệu thành hàm xử lý bằng **phân tích từng constructor**.
- Dùng `record` và `sealed interface` trong Java 17 để mô hình hóa những kiểu dữ liệu quy nạp.
- Xác định đại lượng giảm dần để giải thích **vì sao lời gọi đệ quy dừng**.
- Viết các hàm `length`, `sum`, `map`, `contains` và `fold` trên danh sách/cây hữu hạn.
- Phân biệt **đệ quy cấu trúc**, **đệ quy theo số**, **đệ quy đuôi** và **đệ quy không đuôi**.
- Giải thích call stack, `StackOverflowError`, độ sâu đệ quy và chi phí tính toán.
- Biết khi nào nên dùng **vòng lặp hoặc ngăn xếp tường minh** thay cho đệ quy trên JVM.
- Phân biệt cấu trúc cây hữu hạn, đồ thị có chu trình và đồ thị chia sẻ nút (DAG).
- Viết test cho base case, recursive case, dữ liệu biên, overflow và tính bất biến.

**Kết quả cần đạt:** từ một kiểu `IntList = Empty | Cons(head,tail)` và một kiểu `IntTree = Empty | Node(value,left,right)`, viết được các hàm thuần cơ bản và mô tả bằng lời vì sao từng hàm cho kết quả đúng trên mọi cấu trúc hữu hạn thuộc miền đã chọn.

## 2. Một định nghĩa có thể nhắc đến chính nó mà không vòng vo

Định nghĩa:

> Một danh sách số nguyên là danh sách rỗng, hoặc là một số nguyên theo sau bởi một danh sách số nguyên.

Nghe có vẻ tự tham chiếu, nhưng nó không vòng vo vì có **điểm bắt đầu hữu hạn**:

~~~text
[]
[7]             = 7 : []
[4, 7]          = 4 : (7 : [])
[2, 4, 7]       = 2 : (4 : (7 : []))
~~~

Ký hiệu `x : xs` nghĩa là **một phần tử đầu `x` và một danh sách đuôi `xs`**; đây là ký hiệu khái niệm, không phải toán tử Java.

Ta có thể xây những danh sách hữu hạn từ:

1. **Constructor cơ sở**: `Empty`, không chứa danh sách con.
2. **Constructor đệ quy**: `Cons(head,tail)`, trong đó `tail` là một danh sách **nhỏ hơn về số phần tử** so với danh sách vừa dựng.

Một định nghĩa như vậy gọi là **quy nạp** (*inductive definition*). Mọi danh sách hữu hạn sinh ra theo cách này đều có thể được phân rã về `Empty` sau một số bước hữu hạn.

### Không có constructor cơ sở thì sao?

Giả sử mô tả “danh sách luôn có một head và một tail cùng kiểu”, không có `Empty`. Ta không thể dựng một **danh sách hữu hạn** chỉ từ quy tắc đó mà không cần một điểm dừng hoặc một cơ chế biểu diễn vô hạn đặc biệt. Vì thế base case không phải phụ kiện cho hàm; nó là một phần **định nghĩa của miền dữ liệu hữu hạn**.

## 3. Hai mặt của đệ quy: định nghĩa dữ liệu và định nghĩa hàm

Ta thường gặp hai cách dùng từ “đệ quy”:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kiểu dữ liệu đệ quy** | Một giá trị được tạo từ những trường hợp nào? | `List = Empty \| Cons(value,List)` |
| **Hàm đệ quy** | Xử lý một giá trị bằng lời gọi nào trên phần nhỏ hơn? | `sum(Cons(x,xs)) = x + sum(xs)` |

Một kiểu dữ liệu đệ quy **không buộc** mọi thuật toán trên nó phải dùng call stack đệ quy. Ta có thể duyệt linked list bằng vòng lặp. Và một hàm đệ quy như `factorial(n)` có thể vận hành trên `int`, vốn không phải một class Java tự tham chiếu.

Điểm liên hệ là **cấu trúc của dữ liệu thường gợi ý cấu trúc của thuật toán**:

~~~text
IntList                        sumList
  Empty                  ──►    0
  Cons(head, tail)       ──►    head + sumList(tail)
~~~

Đây gọi là **đệ quy cấu trúc** (*structural recursion*): hàm giải quyết một giá trị qua chính những cấu trúc con được chỉ ra trong định nghĩa dữ liệu.

## 4. Base case, recursive case và tiến triển

Một hàm đệ quy đúng thường cần ba phần:

1. **Base case:** biết cách trả kết quả mà không gọi lại chính nó.
2. **Recursive case:** biến vấn đề lớn thành một hay nhiều vấn đề nhỏ hơn.
3. **Tiến triển:** xác định đại lượng giảm dần để rốt cuộc gặp base case.

Ví dụ tính tổng từ 1 đến `n`:

~~~java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumTo(n - 1));
}
~~~

Kết quả:

~~~text
sumTo(3)
  = 3 + sumTo(2)
  = 3 + (2 + sumTo(1))
  = 3 + (2 + (1 + sumTo(0)))
  = 3 + (2 + (1 + 0))
  = 6
~~~

Ở mỗi bước `n` giảm một đơn vị; với `n≥0`, nó đạt `0` sau hữu hạn bước. Điều kiện `n<0` giúp ngăn nhập âm làm vi phạm lập luận kết thúc.

**Lưu ý:** `Math.addExact` chỉ bảo vệ tràn số theo kiểu `long`; nó không bảo vệ call stack trước độ sâu quá lớn. Với `sumTo`, công thức đóng `n(n+1)/2` hoặc vòng lặp có thể là lựa chọn thực dụng hơn.

## 5. Định nghĩa số tự nhiên theo cấu trúc quy nạp

Trong lý thuyết kiểu, số tự nhiên có thể được định nghĩa:

\[
Nat = Zero\;|\;Succ(Nat).
\]

Trong đó:

- `Zero` biểu diễn 0.
- `Succ(n)` là số kế tiếp của một số tự nhiên `n` đã được tạo.

~~~text
0 = Zero
1 = Succ(Zero)
2 = Succ(Succ(Zero))
3 = Succ(Succ(Succ(Zero)))
~~~

Đây là một ví dụ điển hình của **định nghĩa dữ liệu đệ quy**: mỗi giá trị khác 0 chứa một giá trị Nat nhỏ hơn bên trong.

Java 17 có thể biểu diễn ý tưởng:

~~~java
sealed interface Nat permits Nat.Zero, Nat.Succ {
    record Zero() implements Nat {}

    record Succ(Nat previous) implements Nat {
        public Succ {
            java.util.Objects.requireNonNull(
                previous, "previous"
            );
        }
    }
}
~~~

Hàm chuyển Nat sang số nguyên:

~~~java
static int toInt(Nat value) {
    if (value instanceof Nat.Zero) {
        return 0;
    }
    Nat.Succ successor = (Nat.Succ) value;
    return Math.addExact(1, toInt(successor.previous()));
}
~~~

Hàm này là **đệ quy cấu trúc trên Nat**. Nó xử lý đúng hai constructor. Với Nat hữu hạn được tạo qua các constructor hợp lệ, mỗi lần gọi tiếp theo nhận một `previous` nhỏ hơn.

### Đừng sử dụng mô hình này cho mọi số nguyên trong production

Để biểu diễn số 1.000.000 bằng `Succ` lồng nhau, cần rất nhiều object và bước duyệt. Cách biểu diễn này có giá trị **giảng giải cấu trúc quy nạp**, không phải cách hiệu quả để thay `int`/`long` trong mọi chương trình Java.

## 6. Định nghĩa danh sách bằng hai constructor

Một danh sách bất biến hữu hạn có thể được biểu diễn thành:

\[
List(A)=Empty\;|\;Cons(A,List(A)).
\]

Với danh sách số nguyên:

~~~java
import java.util.Objects;

sealed interface IntList
    permits IntList.Empty, IntList.Cons {

    record Empty() implements IntList {}

    record Cons(int head, IntList tail) implements IntList {
        public Cons {
            Objects.requireNonNull(tail, "tail");
        }
    }
}
~~~

Cách tạo:

~~~java
IntList numbers = new IntList.Cons(
    2,
    new IntList.Cons(
        4,
        new IntList.Cons(7, new IntList.Empty())
    )
);
~~~

Sơ đồ:

~~~text
Cons(2, *)
        │ tail
        ▼
     Cons(4, *)
             │ tail
             ▼
          Cons(7, *)
                  │ tail
                  ▼
                 Empty
~~~

### Tại sao `tail` phải là `IntList`?

Vì một danh sách lớn được cấu tạo từ **một phần tử và một danh sách nhỏ hơn**. Nếu `tail` chỉ là `int`, ta sẽ không thể biểu diễn danh sách có số phần tử bất kỳ bằng cùng quy tắc.

### Vì sao cấm `tail = null`?

Nếu null được dùng thay `Empty`, ta tạo thêm trạng thái không được ghi trong định nghĩa. Với constructor kiểm tra `tail`, mỗi giá trị `Cons` luôn có phần đuôi thuộc kiểu `IntList`. Java vẫn có thể truyền `null` vào một biến `IntList` nếu không kiểm ở boundary; hàm nên xác định chính sách null rõ, thay vì gọi đó là một constructor dữ liệu khác.

## 7. Viết hàm `length` theo đúng định nghĩa danh sách

Từ:

\[
List(A)=Empty\;|\;Cons(A,List(A))
\]

ta có:

\[
length(Empty)=0
\]

và:

\[
length(Cons(x,xs))=1+length(xs).
\]

Java 17:

~~~java
static int length(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    if (xs instanceof IntList.Empty) {
        return 0;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1, length(node.tail()));
}
~~~

Phân tích `length(Cons(2,Cons(4,Empty)))`:

~~~text
length(Cons(2, Cons(4, Empty)))
  = 1 + length(Cons(4, Empty))
  = 1 + (1 + length(Empty))
  = 1 + (1 + 0)
  = 2
~~~

**Hàm không cần biết tất cả phần tử trong danh sách cùng lúc**: nó chỉ xét constructor hiện tại, rồi chuyển phần đuôi cho lời gọi tiếp theo. Đây là dạng thiết kế rất phù hợp với dữ liệu đệ quy.

## 8. Viết hàm `sum` theo cách phân rã tương tự

Tổng của danh sách:

\[
sum(Empty)=0
\]

\[
sum(Cons(x,xs))=x+sum(xs).
\]

~~~java
static long sum(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(
        node.head(),
        sum(node.tail())
    );
}
~~~

Ví dụ:

~~~java
IntList xs = new IntList.Cons(
    2,
    new IntList.Cons(
        4,
        new IntList.Cons(7, new IntList.Empty())
    )
);

System.out.println(sum(xs)); // 13
~~~

### Lưu ý về tính thuần

`sum` chỉ đọc một cấu trúc gồm các record bất biến, không sửa `head` hay `tail`, không gọi I/O và không phụ thuộc global state. Với cùng `xs`, nó trả cùng kết quả hoặc cùng lỗi overflow. **Tính thuần nằm ở hợp đồng dữ liệu và hiệu ứng**, không chỉ vì có lời gọi đệ quy.

## 9. Chứng minh bằng quy nạp cấu trúc: tại sao định nghĩa là đủ?

Một lý do đệ quy gắn chặt với định nghĩa dữ liệu là ta có cách suy luận tương ứng: **quy nạp cấu trúc** (*structural induction*).

Giả sử cần chứng minh: với mọi danh sách số nguyên hữu hạn được dựng bằng `Empty` và `Cons`, hàm `length` trả đúng số nút `Cons`.

**Bước cơ sở:** với `Empty`, không có nút `Cons`. Hàm trả `0`, đúng.

**Giả thiết quy nạp:** giả sử `length(xs)` đúng với một danh sách nhỏ hơn `xs`.

**Bước quy nạp:** danh sách `Cons(x,xs)` có đúng một nút `Cons` nhiều hơn `xs`. Hàm tính `1 + length(xs)`, theo giả thiết là số nút đúng.

Vì mọi danh sách hữu hạn trong miền đều được dựng bằng một số lần hữu hạn áp dụng constructor, chứng minh bao phủ toàn bộ giá trị.

### Chứng minh kết thúc khác chứng minh giá trị

Cần hai lập luận:

- **Kết thúc:** mỗi lần `length` được gọi lại với `tail` có số nút giảm một; cuối cùng tới `Empty`.
- **Đúng kết quả:** công thức `0` và `1 + length(tail)` phản ánh số phần tử thực sự.

Một hàm có thể kết thúc mà tính sai; ví dụ nếu trả `2 + length(tail)`, nó vẫn dừng nhưng đếm sai. Ngược lại, một công thức mong muốn có thể đúng về toán học nhưng implementation không dừng do truyền lại **chính input cũ**.

### Vì sao cách chứng minh này hữu ích khi thiết kế?

Với một kiểu dữ liệu mới, hãy liệt kê **tất cả constructor**. Sau đó hỏi “kết quả của hàm trên mỗi constructor là gì?”. Cách làm này vừa dẫn tới code vừa cho một dàn ý kiểm thử.

## 10. Tái sử dụng phần đuôi: dựng danh sách mới bằng đệ quy

Không phải đệ quy chỉ tạo số; nó có thể **xây lại dữ liệu**:

\[
incrementAll(Empty)=Empty
\]

\[
incrementAll(Cons(x,xs))=
Cons(x+1,incrementAll(xs)).
\]

~~~java
static IntList incrementAll(IntList xs) {
    Objects.requireNonNull(xs, "xs");
    if (xs instanceof IntList.Empty) {
        return new IntList.Empty();
    }

    IntList.Cons node = (IntList.Cons) xs;
    return new IntList.Cons(
        Math.addExact(node.head(), 1),
        incrementAll(node.tail())
    );
}
~~~

Kết quả:

~~~text
Input:  Cons(2, Cons(4, Empty))
Output: Cons(3, Cons(5, Empty))
~~~

`incrementAll` không thay đổi danh sách cũ; nó tạo các nút `Cons` mới. Với representation này, `head` là `int` và `tail` là `IntList` bất biến theo các constructor hợp lệ.

### Chia sẻ cấu trúc khi không cần thay đổi

Một hàm cập nhật **một phần** có thể chia sẻ các nút bất biến không bị đổi. Chẳng hạn thay phần tử đầu:

~~~java
static IntList withFirst(IntList xs, int newHead) {
    if (xs instanceof IntList.Empty) {
        throw new IllegalArgumentException("empty list");
    }
    IntList.Cons node = (IntList.Cons) xs;
    return new IntList.Cons(newHead, node.tail());
}
~~~

Hai danh sách cũ/mới có thể cùng tham chiếu `tail`. Điều đó an toàn **chỉ khi phần được chia sẻ thật sự bất biến**. Đây là ý tưởng nền tảng của *persistent data structures*.

## 11. Định nghĩa cây nhị phân từ chính các cây nhỏ hơn

Một cây nhị phân hữu hạn có thể được định nghĩa:

\[
Tree(A)=Empty\;|\;Node(A,Tree(A),Tree(A)).
\]

Nghĩa là:

- `Empty` là cây rỗng.
- `Node(value,left,right)` chứa một giá trị và **hai cây con**.

Java 17:

~~~java
import java.util.Objects;

sealed interface IntTree
    permits IntTree.Empty, IntTree.Node {

    record Empty() implements IntTree {}

    record Node(
        int value,
        IntTree left,
        IntTree right
    ) implements IntTree {
        public Node {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }
}
~~~

Một cây:

~~~java
IntTree tree = new IntTree.Node(
    5,
    new IntTree.Node(
        2,
        new IntTree.Empty(),
        new IntTree.Empty()
    ),
    new IntTree.Node(
        8,
        new IntTree.Empty(),
        new IntTree.Empty()
    )
);
~~~

Sơ đồ:

~~~text
                 Node(5)
                /       \
           Node(2)      Node(8)
            /   \        /   \
           ∅     ∅      ∅     ∅
~~~

Mỗi `Node` có hai thành phần kiểu `IntTree`, nên một cây có thể sâu tùy ý trong giới hạn tài nguyên. **Định nghĩa không cố định số tầng**, nhưng các ví dụ được tạo bằng lời gọi constructor hữu hạn vẫn có số nút hữu hạn.

## 12. Viết `size` và `sum` trên cây

Một hàm phải xử lý cả hai constructor:

\[
size(Empty)=0
\]

\[
size(Node(x,l,r))=1+size(l)+size(r).
\]

~~~java
static long size(IntTree tree) {
    Objects.requireNonNull(tree, "tree");
    if (tree instanceof IntTree.Empty) {
        return 0L;
    }
    IntTree.Node node = (IntTree.Node) tree;
    return Math.addExact(
        1L,
        Math.addExact(
            size(node.left()),
            size(node.right())
        )
    );
}
~~~

Với ví dụ cây trên, `size(tree)` bằng `3` vì có ba nút `Node`.

Tổng giá trị:

\[
sum(Empty)=0,\qquad
sum(Node(x,l,r))=x+sum(l)+sum(r).
\]

~~~java
static long sumTree(IntTree tree) {
    Objects.requireNonNull(tree, "tree");
    if (tree instanceof IntTree.Empty) {
        return 0L;
    }
    IntTree.Node node = (IntTree.Node) tree;

    long withLeft = Math.addExact(
        node.value(), sumTree(node.left())
    );
    return Math.addExact(
        withLeft, sumTree(node.right())
    );
}
~~~

Kết quả của cây `5,2,8` là `15`. Trong mỗi nhánh, lời gọi đệ quy chỉ áp dụng lên **cây con**, rồi kết quả được gộp tại nút cha.

### Một danh sách có một đuôi; cây có nhiều nhánh

| Dữ liệu | Recursive case | Số lời gọi trực tiếp |
| --- | --- | --- |
| Danh sách liên kết | `Cons(x,tail)` | Một lời gọi cho `tail` |
| Cây nhị phân | `Node(x,left,right)` | Hai lời gọi cho `left`/`right` |
| Cây n-nhánh | `Node(x,children)` | Một lời gọi cho mỗi cây con |

Vì vậy số nhánh trong định nghĩa dữ liệu thường quyết định **hình dạng duyệt đệ quy**, không phải chỉ cách thụt dòng trong code.

## 13. Base case phải khớp đúng với constructor dữ liệu

Một lỗi quen thuộc là dùng:

~~~java
// Sai cho cây IntTree vì một nút lá vẫn là Node:
if (tree == null) {
    return 0L;
}
~~~

Trong kiểu `IntTree` vừa định nghĩa, cây rỗng được biểu diễn bằng **`IntTree.Empty`**, còn null không thuộc những giá trị constructor hợp lệ. Nếu chỉ kiểm null, hàm sẽ không xử lý `Empty` đúng cách.

Một nút lá:

~~~java
new IntTree.Node(
    10,
    new IntTree.Empty(),
    new IntTree.Empty()
)
~~~

**không phải cây rỗng**: nó có một nút, hai cây con rỗng. Vì thế:

~~~text
size(Empty) = 0
size(Node(10,Empty,Empty)) = 1
~~~

### Quy tắc cho mỗi kiểu dữ liệu

1. Xác định chính xác những constructor được phép.
2. Viết một nhánh xử lý cho **mỗi trường hợp**.
3. Không thêm trạng thái sentinel `null` tùy tiện.
4. Kiểm thử cả constructor cơ sở và constructor có **cây con cơ sở**.

Với `sealed interface`, các trường hợp được khai báo đóng, giúp lập trình viên nhận diện tập biến thể. Trong Java 17, có thể dùng `if/instanceof` ổn định; **pattern matching trong switch** là preview ở Java 17 nên không dùng trong ví dụ cần `--release 17`.

## 14. Đệ quy cấu trúc và đệ quy theo bài toán

**Đệ quy cấu trúc:** mỗi lời gọi xử lý một **thành phần trực tiếp** của cấu trúc hiện tại, ví dụ `tail`, `left` hoặc `right`.

**Đệ quy theo bài toán hoặc theo số:** lời gọi xử lý một bài toán nhỏ hơn được tính toán từ input, ví dụ `factorial(n-1)` hoặc bài toán chia đôi mảng.

Một hàm tính giai thừa:

\[
0!=1,\qquad n!=n\cdot(n-1)!\;(n>0).
\]

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException(
            "factorial requires n >= 0"
        );
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Ví dụ:

~~~text
factorial(4)
 = 4 × factorial(3)
 = 4 × 3 × factorial(2)
 = 4 × 3 × 2 × factorial(1)
 = 4 × 3 × 2 × 1 × factorial(0)
 = 24
~~~

Đây là đệ quy trên giá trị `int`: biến `n` giảm dần tới 0. Một mô hình `Nat = Zero | Succ(Nat)` có thể cho cách giải thích tương tự bằng **cấu trúc quy nạp**, nhưng không bắt buộc Java phải biểu diễn mọi số bằng `Succ`.

### Giới hạn số học

`20!` vừa trong phạm vi `long`, còn `21!` vượt `Long.MAX_VALUE`. Dùng `Math.multiplyExact` làm lỗi rõ hơn là trả giá trị wraparound. Với số lớn cần `BigInteger`, nhưng việc chuyển representation số **không giải quyết vấn đề call stack** nếu vẫn đệ quy rất sâu.

## 15. Thước đo giảm dần để chứng minh đệ quy kết thúc

Để chứng minh lời gọi đệ quy trên input hữu hạn kết thúc, hãy tìm một đại lượng:

\[
\mu(x)\in\mathbb{N}
\]

với hai tính chất:

1. `\mu(x)` không âm.
2. Mọi lời gọi đệ quy từ `x` tới `y` đều có `\mu(y)<\mu(x)`.

Ví dụ:

| Bài toán | Thước đo `\mu` | Cách giảm |
| --- | --- | --- |
| `factorial(n)`, n ≥ 0 | `n` | `n-1` |
| `length(xs)` | Số nút `Cons` | Chuyển sang `tail` |
| `sumTree(tree)` | Số nút trong cây | Chuyển sang cây con nhỏ hơn |
| Binary search | Độ dài khoảng đang xét | Chỉ giữ một nửa có thể chứa đáp án |
| Euclid trên số không âm | Số dư dương | `a % b < b` khi `b>0` |

Định nghĩa này chỉ áp dụng khi **bài toán thực sự nằm trong miền thỏa điều kiện**. Nếu truyền vào cấu trúc có chu trình, việc “đi sang tail” có thể không làm giảm số nút; khi đó lập luận trên không còn dùng được.

### Tính đúng của kết thúc không đồng nghĩa thực thi luôn thành công

Một đệ quy trên danh sách hữu hạn một triệu nút có **lập luận kết thúc** rõ, nhưng có thể gây `StackOverflowError` trước khi tới base case. Phải phân biệt:

- **Thuật toán kết thúc theo toán học** trên miền hợp lệ.
- **Implementation hoàn tất trong giới hạn tài nguyên JVM**.

Hai yêu cầu này liên quan nhưng không giống nhau.

## 16. Độ phức tạp: một lần gọi trên mỗi nút

Với danh sách dài `n`, `length` có công thức thời gian:

\[
T(n)=T(n-1)+O(1)\Rightarrow T(n)=O(n).
\]

Với cây nhị phân có `N` nút, `size` và `sumTree` thăm mỗi nút một lần:

\[
T(N)=O(N).
\]

### Tại sao hai nhánh không nhất thiết là `O(2^n)`?

Vì lời gọi `sumTree(left)` và `sumTree(right)` xử lý **hai cây con rời nhau** của cùng một cây thông thường; không phải giải lại hai lần một bài toán kích thước `N-1`. Tổng số nút được duyệt là `N`.

Ngược lại, Fibonacci ngây thơ:

~~~java
static long fibSlow(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibSlow(n - 1),
        fibSlow(n - 2)
    );
}
~~~

giải lặp lại cùng các giá trị như `fibSlow(n-2)` trong nhiều nhánh. Chi phí tăng theo hàm mũ gần `O(\varphi^n)` trước giới hạn overflow, dù bài toán chỉ nhận một số nguyên. **Số lời gọi trực tiếp bằng hai không tự quyết định độ phức tạp**; phải xét những bài toán con có bị tính lại hay không.

## 17. Call stack: lời gọi đệ quy chiếm những khung thực thi nào?

Mỗi lời gọi phương thức Java thông thường cần một **stack frame** chứa thông tin điều khiển và giá trị cục bộ tương ứng. Trong một hàm như:

~~~java
static long factorial(int n) {
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

lời gọi bên ngoài phải đợi kết quả của lời gọi bên trong để nhân:

~~~text
factorial(4) chờ (4 × ...)
  factorial(3) chờ (3 × ...)
    factorial(2) chờ (2 × ...)
      factorial(1) chờ (1 × ...)
        factorial(0) trả 1
      trả 1
    trả 2
  trả 6
trả 24
~~~

Trong thời gian đi xuống tới `factorial(0)`, stack còn giữ thông tin về những phép nhân chưa thực hiện. Khi gặp base case, những frame được hoàn tất theo thứ tự ngược lại.

### Vì sao stack có giới hạn?

Stack của mỗi Java thread có giới hạn bộ nhớ. Độ sâu quá lớn có thể gây `StackOverflowError`, là một `Error` biểu thị tài nguyên chạy bị vượt giới hạn. Không nên viết logic nghiệp vụ dựa vào việc bắt lỗi ấy để xem như base case.

**Giới hạn độ sâu cụ thể** phụ thuộc cấu hình JVM, kiến trúc, tối ưu của trình biên dịch JIT, kích thước frame và môi trường chạy. Vì thế không nên khẳng định “Java luôn chịu được đúng 10.000 mức đệ quy”.

## 18. Đệ quy đuôi và đệ quy không đuôi

Một lời gọi ở **vị trí đuôi** (*tail position*) là lời gọi mà kết quả được **trả trực tiếp**, không còn thao tác tính toán nào sau khi nó hoàn thành.

Không phải đệ quy đuôi:

~~~java
static long sumToNonTail(int n) {
    if (n == 0) {
        return 0L;
    }
    return Math.addExact(n, sumToNonTail(n - 1));
}
~~~

Sau khi `sumToNonTail(n - 1)` trả về, caller vẫn phải cộng `n`. Đây là **đệ quy không đuôi**.

Một cách đệ quy đuôi:

~~~java
static long sumToTail(int n, long accumulator) {
    if (n == 0) {
        return accumulator;
    }
    return sumToTail(
        n - 1,
        Math.addExact(accumulator, n)
    );
}
~~~

Để tránh gọi với `n` âm, cung cấp wrapper:

~~~java
static long sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    return sumToTail(n, 0L);
}
~~~

Khi gọi `sumTo(4)`, các accumulator lần lượt là `0 → 4 → 7 → 9 → 10`. Kết quả được chuyển trực tiếp từ lời gọi sâu nhất ra ngoài.

### Điều kiện cần lưu ý

Đệ quy đuôi **không tự cho phép số âm**: nếu gọi helper trực tiếp với `n=-1`, nó có thể tiếp tục giảm mãi. Phân biệt **helper nội bộ có tiền điều kiện** với public entry point bảo vệ input.

### Java 17 không bảo đảm tối ưu lời gọi đuôi

Một số ngôn ngữ/runtime có *tail-call optimization* (TCO) hoặc tối ưu đệ quy đuôi trong những điều kiện nhất định. **Java 17 không cung cấp bảo đảm tổng quát rằng lời gọi đệ quy đuôi được biến thành một vòng lặp với stack không tăng**.

Vì vậy, dù đã chuyển sang `sumToTail`, đầu vào đủ lớn vẫn có thể gây `StackOverflowError` trên JVM. Muốn chắc chắn chi phí call stack không tăng theo độ dài, dùng vòng lặp hoặc cấu trúc thực thi khác có hợp đồng rõ.

## 19. Vòng lặp với accumulator: cùng quy tắc, không sâu stack

Đối với phép tính tuần tự dài, một vòng lặp có thể biểu diễn cùng quan hệ quy nạp:

~~~java
static long sumToIterative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    long accumulator = 0L;
    for (int current = n; current > 0; current--) {
        accumulator = Math.addExact(
            accumulator, current
        );
    }
    return accumulator;
}
~~~

Với input hợp lệ, cả bản đệ quy và bản vòng lặp đều biểu diễn:

\[
S(0)=0,\quad S(n)=n+S(n-1).
\]

Điểm khác:

| Tiêu chí | Đệ quy trực tiếp | Vòng lặp |
| --- | --- | --- |
| Gắn với định nghĩa quy nạp | Rất trực tiếp | Vẫn có thể theo accumulator/invariant |
| Chi phí call stack theo `n` | Thường tăng theo độ sâu trên JVM | Không tăng theo số vòng lặp |
| Diễn đạt cây phân nhánh | Tự nhiên | Cần worklist/stack tường minh |
| Khả năng debug | Có call chain, nhưng stack có thể sâu | Dễ quan sát biến trạng thái |
| Tính thuần của hàm bao ngoài | Có thể thuần | Cũng có thể thuần nếu mutation cục bộ không thoát |

**Một hàm dùng biến mutable cục bộ không mặc nhiên có tác dụng phụ quan sát được.** Nếu input ổn định, không có I/O và không sửa state chia sẻ, `sumToIterative` vẫn có thể là hàm thuần theo hợp đồng của caller.

## 20. Danh sách liên kết: chuyển sang vòng lặp khi rất dài

Độ dài một danh sách được tính đệ quy:

~~~java
static long recursiveLength(IntList xs) {
    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1L, recursiveLength(node.tail()));
}
~~~

Phiên bản vòng lặp:

~~~java
static long iterativeLength(IntList xs) {
    Objects.requireNonNull(xs, "xs");

    long count = 0L;
    IntList current = xs;
    while (current instanceof IntList.Cons node) {
        count = Math.addExact(count, 1L);
        current = node.tail();
    }
    return count;
}
~~~

Hàm dùng `instanceof` pattern matching ổn định trong Java 17. Nó vẫn xử lý đúng **hai constructor**: mỗi vòng lấy phần đuôi của `Cons`, dừng khi gặp `Empty`.

### Lợi ích trong môi trường JVM

Một `IntList` rất dài có thể được duyệt với `O(1)` dung lượng stack gọi phương thức bổ sung trong bản vòng lặp. Thời gian vẫn là `O(n)` vì ta phải xem mỗi nút.

Sự lựa chọn implementation không làm thay đổi **định nghĩa dữ liệu quy nạp**. Ta có thể dùng tư duy cấu trúc để thiết kế rồi chọn thuật toán lặp an toàn hơn về tài nguyên.

## 21. Cây sâu: dùng ngăn xếp tường minh

Với cây, không thể chỉ lấy `tail` như danh sách vì mỗi nút có hai nhánh. Để tránh đệ quy sâu, một vòng lặp có thể giữ **worklist** là một stack tường minh:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

static long sizeIterative(IntTree root) {
    Objects.requireNonNull(root, "root");

    Deque<IntTree> pending = new ArrayDeque<>();
    pending.push(root);
    long count = 0L;

    while (!pending.isEmpty()) {
        IntTree current = pending.pop();
        if (current instanceof IntTree.Node node) {
            count = Math.addExact(count, 1L);
            pending.push(node.right());
            pending.push(node.left());
        }
    }
    return count;
}
~~~

`ArrayDeque` không nhận null, nhưng `IntTree.Node` đã kiểm tra `left` và `right` không null. Vì vậy stack chỉ chứa những đối tượng `IntTree` hợp lệ, kể cả `Empty`.

**Lưu ý về tài nguyên:** ngăn xếp tường minh không biến bộ nhớ thành miễn phí. Nó dùng heap để giữ các nút đang chờ; với cây rộng, lượng nút chờ có thể lớn. Nhưng nó tránh **độ sâu call stack tự động** tăng cùng độ sâu cây.

### Thứ tự duyệt

Đẩy `right` trước rồi `left` vào LIFO stack giúp **xử lý left trước right** khi duyệt tiền tự. Với `size`, thứ tự không đổi kết quả; với các phép sinh thứ tự phần tử, nó có thể thay đổi output và phải được xác định.

## 22. Fold: gói mô hình đệ quy thành một phép tổng hợp

Trong đệ quy cấu trúc, các hàm `length` và `sum` có cùng **hình dạng**:

~~~text
Empty           → kết quả cơ sở
Cons(head,tail) → kết hợp head với kết quả của tail
~~~

Khác nhau chỉ ở:

- Giá trị cơ sở: `0` cho length và sum.
- Hàm kết hợp: `1 + accumulated` hoặc `head + accumulated`.

Ta có thể trừu tượng hóa thành một **fold**:

~~~java
import java.util.function.BiFunction;

static <R> R foldRight(
    IntList xs,
    R onEmpty,
    BiFunction<Integer, R, R> onCons
) {
    Objects.requireNonNull(xs, "xs");
    Objects.requireNonNull(onCons, "onCons");

    if (xs instanceof IntList.Empty) {
        return onEmpty;
    }

    IntList.Cons node = (IntList.Cons) xs;
    R rest = foldRight(node.tail(), onEmpty, onCons);
    return onCons.apply(node.head(), rest);
}
~~~

Sử dụng:

~~~java
long sum = foldRight(
    numbers,
    0L,
    (value, rest) -> Math.addExact(value.longValue(), rest)
);

long length = foldRight(
    numbers,
    0L,
    (ignored, rest) -> Math.addExact(1L, rest)
);
~~~

`foldRight` thể hiện **một quy tắc xử lý cho mỗi constructor**, trong khi caller cung cấp cách biến constructor thành kết quả. Đây là một ví dụ hàm bậc cao gắn chặt với **hình dạng của dữ liệu quy nạp**.

### Fold đệ quy vẫn có giới hạn stack

`foldRight` ở đây **vẫn gọi đệ quy**; việc đưa lời gọi vào helper generic không tự bảo đảm an toàn cho danh sách cực dài. Có thể thiết kế `foldLeft` bằng vòng lặp cho danh sách một chiều và các phép tính thích hợp.

### Khi phép gộp có hiệu ứng

`onCons` là một callback Java thông thường, có thể thực hiện I/O hoặc sửa biến ngoài. Vì vậy `foldRight` **chỉ là phép tổng hợp thuần khi các callback và dữ liệu đầu vào đủ thuần**. Đừng suy luận từ tên `fold` rằng mọi tác dụng phụ đã được kiểm soát.

## 23. Đệ quy cấu trúc trên cây: tổng quát hóa bằng fold

Với cây:

\[
Tree(A)=Empty\;|\;Node(A,Tree(A),Tree(A)),
\]

phép fold phải nhận kết quả của **hai cây con**:

~~~java
@FunctionalInterface
interface TreeNodeAlgebra<R> {
    R apply(int value, R leftResult, R rightResult);
}

static <R> R foldTree(
    IntTree tree,
    R onEmpty,
    TreeNodeAlgebra<R> onNode
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(onNode, "onNode");

    if (tree instanceof IntTree.Empty) {
        return onEmpty;
    }

    IntTree.Node node = (IntTree.Node) tree;
    R left = foldTree(node.left(), onEmpty, onNode);
    R right = foldTree(node.right(), onEmpty, onNode);

    return onNode.apply(node.value(), left, right);
}
~~~

Ví dụ:

~~~java
long size = foldTree(
    tree,
    0L,
    (value, left, right) ->
        Math.addExact(1L, Math.addExact(left, right))
);

long sum = foldTree(
    tree,
    0L,
    (value, left, right) ->
        Math.addExact(value, Math.addExact(left, right))
);
~~~

**Ý nghĩa quan trọng:** kiểu dữ liệu có hai constructor, nên fold có **hai nhánh xử lý**. Kiểu `Node` có hai cây con, nên callback `onNode` nhận hai kết quả con. Các hàm xử lý cụ thể xuất hiện như những **đại số** gắn lên cùng một hình dạng dữ liệu.

### Liên hệ với các khái niệm FP khác

Về sau, khi học Functor, Applicative và Monad, việc nắm mô hình **biến đổi cấu trúc**, **gộp kết quả** và **đặt quy tắc trên constructor** sẽ giúp hiểu các phép trừu tượng phức tạp. Nhưng không phải mọi fold là một Monad, cũng không cần học category theory trước khi viết `size` đúng.

## 24. Hàm trả giá trị cấu trúc: `mapTree`

Không chỉ tổng hợp cây thành số; ta còn có thể **biến đổi giá trị ở mỗi nút và giữ cấu trúc**:

~~~java
import java.util.function.IntUnaryOperator;

static IntTree mapTree(
    IntTree tree,
    IntUnaryOperator mapper
) {
    Objects.requireNonNull(tree, "tree");
    Objects.requireNonNull(mapper, "mapper");

    if (tree instanceof IntTree.Empty) {
        return new IntTree.Empty();
    }
    IntTree.Node node = (IntTree.Node) tree;

    return new IntTree.Node(
        mapper.applyAsInt(node.value()),
        mapTree(node.left(), mapper),
        mapTree(node.right(), mapper)
    );
}
~~~

Ví dụ cây `5,2,8` khi gọi:

~~~java
IntTree plusOne = mapTree(
    tree,
    value -> Math.addExact(value, 1)
);

System.out.println(sumTree(plusOne)); // 18
System.out.println(sumTree(tree));    // 15
~~~

`mapTree` tạo một cấu trúc mới, không sửa nút cũ. Với mapper thuần và cây hữu hạn, phép biến đổi có thể được suy luận theo quy nạp. Nếu mapper ghi log hoặc sửa global state, kết quả vẫn có thể tính được nhưng **hành vi tổng thể không còn thuần**.

### Đừng mặc định map luôn giữ mọi thuộc tính

Nếu `IntTree` được dùng để biểu diễn **binary search tree** với invariant “mọi giá trị bên trái nhỏ hơn gốc, mọi giá trị bên phải lớn hơn”, một mapper tùy ý có thể phá invariant dù giữ nguyên hình dạng nút. Khi đó cần hạn chế mapper hoặc xây lại cấu trúc theo quy tắc BST, không chỉ gọi `mapTree`.

## 25. Chiều cao cây: lựa chọn quy ước base case

Một cây có thể được đo chiều cao theo **số cạnh** hoặc **số nút** trên đường dài nhất. Hai quy ước không giống nhau, nên khi viết hàm phải công bố rõ.

Trong bài, định nghĩa chiều cao là **số nút trên đường dài nhất từ gốc tới lá**:

\[
height(Empty)=0
\]

\[
height(Node(x,l,r))=1+\max(height(l),height(r)).
\]

~~~java
static long height(IntTree tree) {
    Objects.requireNonNull(tree, "tree");

    if (tree instanceof IntTree.Empty) {
        return 0L;
    }

    IntTree.Node node = (IntTree.Node) tree;
    return Math.addExact(
        1L,
        Math.max(
            height(node.left()),
            height(node.right())
        )
    );
}
~~~

Với cây trong mục 11:

~~~text
         5
        / \
       2   8
~~~

`height(tree)` bằng `2` vì đường dài nhất có hai nút. Một cây chỉ có một `Node` có chiều cao `1`, không phải `0` theo quy ước này.

### Định nghĩa dữ liệu giúp chọn đúng trường hợp dừng

Vì constructor cơ sở là `Empty`, công thức cơ sở cũng là `height(Empty)=0`. Nếu thay base case bằng “gặp node lá thì trả 0”, ta đã chuyển sang một quy ước khác và có thể tạo lỗi lệch một đơn vị.

## 26. Cây cú pháp trừu tượng: dữ liệu mô tả chính biểu thức

Ngôn ngữ lập trình cũng sử dụng cấu trúc đệ quy. Một biểu thức số học có thể là:

\[
Expr=Literal(value)\;|\;Add(Expr,Expr)\;|\;Mul(Expr,Expr).
\]

Java 17:

~~~java
sealed interface Expr
    permits Expr.Literal, Expr.Add, Expr.Mul {

    record Literal(long value) implements Expr {}

    record Add(Expr left, Expr right) implements Expr {
        public Add {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Mul(Expr left, Expr right) implements Expr {
        public Mul {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }
}
~~~

Một biểu thức:

~~~java
Expr expression = new Expr.Mul(
    new Expr.Add(
        new Expr.Literal(2),
        new Expr.Literal(3)
    ),
    new Expr.Literal(4)
);
~~~

biểu diễn:

\[
(2+3)\times4.
\]

### Bộ đánh giá đệ quy theo constructor

~~~java
static long evaluate(Expr expression) {
    Objects.requireNonNull(expression, "expression");

    if (expression instanceof Expr.Literal literal) {
        return literal.value();
    }
    if (expression instanceof Expr.Add add) {
        return Math.addExact(
            evaluate(add.left()),
            evaluate(add.right())
        );
    }
    Expr.Mul mul = (Expr.Mul) expression;
    return Math.multiplyExact(
        evaluate(mul.left()),
        evaluate(mul.right())
    );
}
~~~

`evaluate(expression)` trả `20`. Định nghĩa của `Expr` có ba constructor, vì vậy evaluator có **ba trường hợp xử lý**. Việc gọi lại evaluator trên `left/right` bám đúng cấu trúc dữ liệu.

### Hợp thành quy tắc mới

Nếu sau này thêm `Neg(Expr)`, ta phải:

1. Bổ sung constructor và dạng biểu thức hợp lệ.
2. Xác định ý nghĩa tính toán của Neg.
3. Cập nhật evaluator và những visitor/formatter khác.
4. Viết test base/recursive case mới.

Thay đổi **định nghĩa dữ liệu đệ quy** kéo theo thay đổi ở các phép xử lý đệ quy. Đây là một lợi ích của ADT có tập biến thể đóng: nó làm các trường hợp hiện có dễ nhận diện và kiểm kê.

## 27. Đệ quy tương hỗ: hai định nghĩa tham chiếu lẫn nhau

Không phải mọi đệ quy đều là một hàm gọi **chính nó**. Hai hàm có thể gọi qua lại:

~~~java
static boolean isEven(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return true;
    }
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return false;
    }
    return isEven(n - 1);
}
~~~

Đây là **đệ quy tương hỗ** (*mutual recursion*). Cả hai hàm đều giảm `n` nên kết thúc với input không âm, nhưng với số nguyên lớn, chúng vẫn có rủi ro stack như đệ quy trực tiếp.

Trong thực tế, kiểm tra chẵn/lẻ bằng `(n & 1) == 0` dễ hơn và không cần đệ quy. Ví dụ này nhằm làm rõ **cách các định nghĩa có thể phụ thuộc lẫn nhau**.

### Dữ liệu cũng có thể quy nạp tương hỗ

Một ngữ pháp có thể định nghĩa `Expression` có `Term`, còn `Term` có `Factor`, trong đó `Factor` lại có thể chứa `Expression` trong ngoặc. Định nghĩa parser sẽ phản ánh quan hệ này, nhưng vẫn cần xử lý:

- Chỗ nào dừng và tiêu thụ token.
- Chỗ nào làm giảm phần input chưa phân tích.
- Đầu vào sai ngữ pháp báo lỗi thế nào.
- Có bị **left recursion** làm parser recursive descent tự gọi ngay trên cùng input không.

Không nên cho hai parser gọi nhau trên cùng vị trí input mà không tiêu thụ token hoặc áp dụng kỹ thuật parser phù hợp; đệ quy kiểu đó có thể không tiến triển.

## 28. Cấu trúc có chu trình không còn là cây hữu hạn thông thường

Một **cây hữu hạn** có thể phân rã thành các cây con cho đến khi gặp base case. **Đồ thị** lại có thể có cạnh quay lại một nút đã thăm:

~~~text
     A → B → C
     ↑       │
     └───────┘
~~~

Nếu viết:

~~~java
void traverse(GraphNode node) {
    for (GraphNode neighbor : node.neighbors()) {
        traverse(neighbor);
    }
}
~~~

thì đệ quy sẽ quay vòng khi đi `A → B → C → A`. Không có thước đo “số nút còn lại” giảm qua mỗi lời gọi.

### Một cách duyệt đồ thị an toàn hơn

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.IdentityHashMap;
import java.util.Set;

static int countReachable(GraphNode start) {
    Objects.requireNonNull(start, "start");

    Set<GraphNode> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());
    Deque<GraphNode> pending = new ArrayDeque<>();
    pending.push(start);

    while (!pending.isEmpty()) {
        GraphNode current = pending.pop();
        if (!seen.add(current)) {
            continue;
        }
        for (GraphNode next : current.neighbors()) {
            pending.push(Objects.requireNonNull(next, "neighbor"));
        }
    }
    return seen.size();
}
~~~

`GraphNode` ở đây là interface/class minh họa với `neighbors()` trả danh sách các nút. Chúng ta dùng `IdentityHashMap` vì ví dụ này muốn đếm **object node riêng biệt theo identity**, không gộp hai node chỉ vì chúng có cùng label/value. Nếu bài toán có định danh graph node riêng, dùng khóa định danh theo hợp đồng đó có thể phù hợp hơn.

**Đồ thị có chu trình cần cơ chế visited, còn cây quy nạp hữu hạn không cần cơ chế đó khi được mô hình hóa đúng**. Việc thêm visited làm thay đổi ý nghĩa “đếm số vị trí xuất hiện” thành “đếm nút phân biệt đã tới”.

## 29. Cây chia sẻ nhánh và DAG: “đếm lần xuất hiện” khác “đếm object”

Ngay cả khi không có chu trình, hai nhánh của một cấu trúc có thể tham chiếu **cùng một cây con bất biến**:

~~~java
IntTree shared = new IntTree.Node(
    10,
    new IntTree.Empty(),
    new IntTree.Empty()
);

IntTree root = new IntTree.Node(
    1,
    shared,
    shared
);
~~~

Sơ đồ:

~~~text
        Node(1)
        /     \
       ↘       ↙
        Node(10)
         /   \
        ∅     ∅
~~~

`size(root)` theo **định nghĩa cây được triển khai** bằng `1+size(left)+size(right)` trả `3`: một node gốc và hai **vị trí xuất hiện** của cây con `shared`. Nhưng về **object identity**, chỉ có hai object `Node` phân biệt là gốc và `shared`.

### Ý nghĩa nào đúng?

Tùy bài toán:

- **Tree semantics:** cây con được dùng ở hai vị trí, mỗi lần đóng góp vào phép fold; `sum(root)` là `1+10+10=21`.
- **Graph identity semantics:** chỉ thăm mỗi node object một lần; kết quả đếm nút phân biệt có thể là `2`.

Một thuật toán memoization theo **identity của node** có thể tránh tính lại một cây con chia sẻ, nhưng không được mặc nhiên loại **đóng góp của lần xuất hiện thứ hai** nếu phép tính cần đếm theo cấu trúc triển khai.

Đây là giới hạn quan trọng khi chuyển tư duy từ **cây quy nạp** sang **đồ thị hoặc DAG**.

## 30. Memoization: tránh giải lại bài toán con

Fibonacci ngây thơ:

\[
fib(0)=0,\quad fib(1)=1,\quad
fib(n)=fib(n-1)+fib(n-2)
\]

tính đi tính lại nhiều giá trị. Ta có thể dùng **bộ nhớ đệm cục bộ**:

~~~java
import java.util.Arrays;

static long fibMemoized(int n) {
    // Fibonacci(92) còn vừa trong signed long;
    // Fibonacci(93) đã vượt phạm vi.
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "supported n: 0..92"
        );
    }

    long[] cache = new long[n + 1];
    Arrays.fill(cache, -1L);
    return fibRec(n, cache);
}

static long fibRec(int n, long[] cache) {
    if (n < 2) {
        return n;
    }
    if (cache[n] >= 0L) {
        return cache[n];
    }
    long result = Math.addExact(
        fibRec(n - 1, cache),
        fibRec(n - 2, cache)
    );
    cache[n] = result;
    return result;
}
~~~

Ở đây chỉ có các giá trị Fibonacci **không âm**, nên sentinel `-1L` không trùng với kết quả hợp lệ. Mảng cache được tạo mới cho mỗi lời gọi `fibMemoized` và không thoát ra ngoài. Nhờ đó, dù helper dùng mutation cục bộ, hàm bao ngoài vẫn có thể được suy luận là **một phép tính thuần trên `n`** trong miền đã định.

### Độ phức tạp

- Naive recursion: số lời gọi tăng theo hàm mũ.
- Memoization với mỗi `n` tính một lần: `O(n)` thời gian và `O(n)` bộ nhớ cache; ở đây còn có call stack đệ quy theo `n`.
- Một vòng lặp giữ hai số Fibonacci gần nhất: có thể dùng `O(1)` bộ nhớ bổ sung và tránh stack đệ quy.

**Memoization không tự sửa được một thuật toán không kết thúc do chu trình phụ thuộc**, và cache chung toàn hệ thống sẽ cần cân nhắc concurrency, eviction, bộ nhớ và chính sách lỗi.

## 31. Đệ quy và lazy evaluation: tránh dựng vô hạn ngay lập tức

Một cấu trúc có thể mô tả **dãy có khả năng dài vô hạn** bằng cách trì hoãn phần tiếp theo. Ý tưởng:

~~~text
LazySeq = Empty | Cons(head, thunkReturningTail)
~~~

`thunkReturningTail` là một hàm không tham số trả một cấu trúc tiếp theo, chỉ được gọi khi cần. Đó là khác biệt với:

~~~java
// Phản ví dụ: gọi ngay không có base case.
static IntList infiniteOnTheStack() {
    return new IntList.Cons(1, infiniteOnTheStack());
}
~~~

Trong Java, các đối số constructor được đánh giá trước khi constructor được gọi, nên đoạn phản ví dụ **không tạo xong nút đầu tiên**: nó tiếp tục gọi lại và cuối cùng có thể tràn stack.

### Dùng `Stream.iterate` khi chỉ cần prefix hữu hạn

~~~java
List<Integer> firstFive =
    java.util.stream.Stream
        .iterate(1, x -> Math.addExact(x, 1))
        .limit(5)
        .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
~~~

`Stream.iterate` tạo nguồn theo lối lazy; `limit(5)` và terminal `toList()` khiến ta chỉ cần một prefix hữu hạn. **Nguồn tiềm năng vô hạn không phải lý do bỏ qua termination**: không dùng terminal `count()` trên nguồn không giới hạn và không được cắt, vì có thể không hoàn tất.

### Thận trọng với `Supplier`

`Supplier<T>` có thể trì hoãn một phép tính, nhưng **không tự memoize**: gọi `get()` hai lần có thể chạy phép tính hai lần. Nếu thunk có side effect, việc đánh giá lại còn có thể thay đổi thế giới bên ngoài. Lazy evaluation, memoization và purity là ba thuộc tính **khác nhau**.

## 32. Đệ quy có lỗi: trả gì khi input không hợp lệ?

Một hàm đệ quy có thể không được định nghĩa trên mọi giá trị JVM. Ví dụ:

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

Ba loại tình huống khác nhau:

| Tình huống | Ý nghĩa | Cách xử lý minh họa |
| --- | --- | --- |
| `n<0` | Không thuộc miền của factorial | `IllegalArgumentException` |
| `n=0` | Base case hợp lệ | Trả `1` |
| `n=21` với `long` | Kết quả toán học tồn tại nhưng vượt representation | `ArithmeticException` |
| `n` rất lớn trên JVM | Tài nguyên call stack bị vượt | Tránh bằng vòng lặp/thuật toán khác |

### Sai lầm: biến mọi lỗi thành base case

~~~java
// Phản ví dụ:
if (n <= 0) {
    return 1L;
}
~~~

Với `n=-4`, hàm này trả kết quả như một input hợp lệ, che mất lỗi miền. Một thuật toán có base case đúng phải xác định **đầu vào nào hợp lệ** trước khi coi một trường hợp là điểm dừng.

### Kiểu kết quả có lỗi rõ

Nếu ứng dụng cần báo lỗi như dữ liệu, có thể dùng `Result<Long,MathError>` hoặc sealed sum type `Success(value) | Failure(error)`. Một kiểu như vậy giúp tách lỗi input, overflow và hạ tầng, nhưng không có nghĩa recursion phải luôn trả `Result`; chọn cách báo lỗi phù hợp với API.

### Exception và purity

Một hàm xác định có thể ném một exception xác định đối với một input không hợp lệ, nhưng cần **công bố hợp đồng** và không để lỗi tràn stack trở thành cơ chế điều khiển bình thường. Việc tách validation khỏi thuật toán đệ quy thường giúp các giả định tiến triển rõ ràng hơn.

## 33. Chương trình Java 17 tự chứa: dữ liệu và hàm đệ quy cùng nhau

Để thấy các ví dụ kết nối thành một chương trình, lưu đoạn sau thành `RecursionLab.java`. Nó chứa:

- Danh sách quy nạp `IntList = Empty | Cons(head,tail)`.
- Cây quy nạp `IntTree = Empty | Node(value,left,right)`.
- Biểu thức quy nạp `Expr = Literal | Add | Multiply`.
- Các hàm xử lý đệ quy cấu trúc, phép fold và một phiên bản lặp.
- Kiểm tra base cases, recursive cases và tính ổn định của giá trị cũ.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.IntUnaryOperator;

public final class RecursionLab {
    private RecursionLab() {}

    sealed interface IntList
        permits IntList.Empty, IntList.Cons {

        record Empty() implements IntList {}

        record Cons(int head, IntList tail)
            implements IntList {
            public Cons {
                Objects.requireNonNull(tail, "tail");
            }
        }
    }

    sealed interface IntTree
        permits IntTree.Empty, IntTree.Node {

        record Empty() implements IntTree {}

        record Node(int value, IntTree left, IntTree right)
            implements IntTree {
            public Node {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }
    }

    sealed interface Expr
        permits Expr.Literal, Expr.Add, Expr.Multiply {

        record Literal(long value) implements Expr {}

        record Add(Expr left, Expr right)
            implements Expr {
            public Add {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }

        record Multiply(Expr left, Expr right)
            implements Expr {
            public Multiply {
                Objects.requireNonNull(left, "left");
                Objects.requireNonNull(right, "right");
            }
        }
    }

    static long length(IntList list) {
        Objects.requireNonNull(list, "list");
        if (list instanceof IntList.Empty) {
            return 0L;
        }
        IntList.Cons cons = (IntList.Cons) list;
        return Math.addExact(1L, length(cons.tail()));
    }

    static long sum(IntList list) {
        Objects.requireNonNull(list, "list");
        if (list instanceof IntList.Empty) {
            return 0L;
        }
        IntList.Cons cons = (IntList.Cons) list;
        return Math.addExact(cons.head(), sum(cons.tail()));
    }

    static IntList mapList(
        IntList list,
        IntUnaryOperator mapper
    ) {
        Objects.requireNonNull(list, "list");
        Objects.requireNonNull(mapper, "mapper");
        if (list instanceof IntList.Empty) {
            return new IntList.Empty();
        }
        IntList.Cons cons = (IntList.Cons) list;
        return new IntList.Cons(
            mapper.applyAsInt(cons.head()),
            mapList(cons.tail(), mapper)
        );
    }

    static long iterativeLength(IntList list) {
        Objects.requireNonNull(list, "list");
        long count = 0L;
        IntList current = list;
        while (current instanceof IntList.Cons cons) {
            count = Math.addExact(count, 1L);
            current = cons.tail();
        }
        return count;
    }

    static <R> R foldRight(
        IntList list,
        R onEmpty,
        BiFunction<Integer, R, R> onCons
    ) {
        Objects.requireNonNull(list, "list");
        Objects.requireNonNull(onCons, "onCons");
        if (list instanceof IntList.Empty) {
            return onEmpty;
        }
        IntList.Cons cons = (IntList.Cons) list;
        R rest = foldRight(cons.tail(), onEmpty, onCons);
        return onCons.apply(cons.head(), rest);
    }

    static long size(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        long leftAndRight = Math.addExact(
            size(node.left()), size(node.right())
        );
        return Math.addExact(1L, leftAndRight);
    }

    static long sumTree(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        return Math.addExact(
            node.value(),
            Math.addExact(
                sumTree(node.left()),
                sumTree(node.right())
            )
        );
    }

    static long height(IntTree tree) {
        Objects.requireNonNull(tree, "tree");
        if (tree instanceof IntTree.Empty) {
            return 0L;
        }
        IntTree.Node node = (IntTree.Node) tree;
        return Math.addExact(
            1L,
            Math.max(height(node.left()), height(node.right()))
        );
    }

    static long iterativeSize(IntTree root) {
        Objects.requireNonNull(root, "root");
        Deque<IntTree> pending = new ArrayDeque<>();
        pending.push(root);
        long count = 0L;
        while (!pending.isEmpty()) {
            IntTree current = pending.pop();
            if (current instanceof IntTree.Node node) {
                count = Math.addExact(count, 1L);
                pending.push(node.right());
                pending.push(node.left());
            }
        }
        return count;
    }

    static long evaluate(Expr expression) {
        Objects.requireNonNull(expression, "expression");
        if (expression instanceof Expr.Literal literal) {
            return literal.value();
        }
        if (expression instanceof Expr.Add add) {
            return Math.addExact(
                evaluate(add.left()),
                evaluate(add.right())
            );
        }
        Expr.Multiply multiply = (Expr.Multiply) expression;
        return Math.multiplyExact(
            evaluate(multiply.left()),
            evaluate(multiply.right())
        );
    }

    static long factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n < 0");
        }
        if (n == 0) {
            return 1L;
        }
        return Math.multiplyExact(n, factorial(n - 1));
    }

    static void check(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        IntList xs = new IntList.Cons(
            2,
            new IntList.Cons(
                4,
                new IntList.Cons(7, new IntList.Empty())
            )
        );

        check(length(new IntList.Empty()) == 0L, "empty length");
        check(sum(new IntList.Empty()) == 0L, "empty sum");
        check(length(xs) == 3L, "list length");
        check(sum(xs) == 13L, "list sum");
        check(iterativeLength(xs) == length(xs), "loop length");

        long folded = foldRight(
            xs,
            0L,
            (value, rest) ->
                Math.addExact(value.longValue(), rest)
        );
        check(folded == 13L, "foldRight sum");

        IntList increased = mapList(
            xs, value -> Math.addExact(value, 1)
        );
        check(sum(increased) == 16L, "mapped sum");
        check(sum(xs) == 13L, "input unchanged");

        IntTree tree = new IntTree.Node(
            5,
            new IntTree.Node(
                2,
                new IntTree.Empty(),
                new IntTree.Empty()
            ),
            new IntTree.Node(
                8,
                new IntTree.Empty(),
                new IntTree.Empty()
            )
        );
        check(size(new IntTree.Empty()) == 0L, "empty tree");
        check(size(tree) == 3L, "tree size");
        check(sumTree(tree) == 15L, "tree sum");
        check(height(tree) == 2L, "tree height");
        check(iterativeSize(tree) == size(tree), "iterative tree");

        Expr expr = new Expr.Multiply(
            new Expr.Add(
                new Expr.Literal(2L),
                new Expr.Literal(3L)
            ),
            new Expr.Literal(4L)
        );
        check(evaluate(expr) == 20L, "expression");
        check(factorial(5) == 120L, "factorial");

        boolean invalidRejected = false;
        try {
            factorial(-1);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "negative factorial input");

        System.out.println("listLength = " + length(xs));
        System.out.println("listSum = " + sum(xs));
        System.out.println("treeSize = " + size(tree));
        System.out.println("treeHeight = " + height(tree));
        System.out.println("expressionValue = " + evaluate(expr));
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Biên dịch và chạy với JDK 17, không cần preview:

~~~bash
javac --release 17 RecursionLab.java
java RecursionLab
~~~

Kết quả mong đợi:

~~~text
listLength = 3
listSum = 13
treeSize = 3
treeHeight = 2
expressionValue = 20
ALL CHECKS PASSED
~~~

### Điều chương trình minh họa

`IntList` và `IntTree` được định nghĩa theo những constructor có base/recursive cases. Các hàm xử lý **phản ánh đúng các trường hợp cấu trúc**; `foldRight` trừu tượng hóa cách đi qua danh sách; các bản lặp cho thấy cùng kết quả mà không cần call stack đệ quy theo độ dài. `Expr` nhắc rằng đệ quy không chỉ dành cho các số hoặc collection mà còn là **ngôn ngữ dữ liệu có cú pháp tự lồng**.

Đây là một ví dụ có lệnh chạy, **không phải bằng chứng rằng mọi đầu vào cực lớn đều an toàn về call stack**. Các test nhỏ chủ yếu xác nhận công thức và invariant; khi workload có cấu trúc rất sâu, cần chọn implementation phù hợp.

## 34. Thiết kế một thao tác trên dữ liệu mới: phương pháp bốn bước

Giả sử có một cấu trúc cho các thư mục:

~~~text
FileSystemNode =
    File(name, sizeBytes)
  | Directory(name, List<FileSystemNode>)
~~~

Đây là **sum type** giữa hai dạng product. Một `Directory` có thể chứa danh sách các node con cùng kiểu `FileSystemNode`, nên định nghĩa là đệ quy.

Muốn tính tổng dung lượng, làm theo trình tự:

**Bước 1 — Liệt kê constructor.** `File` và `Directory`.

**Bước 2 — Định nghĩa kết quả từng constructor.**

\[
bytes(File(name,n))=n
\]

\[
bytes(Directory(name,children))
=\sum_{child\in children}bytes(child).
\]

**Bước 3 — Kiểm tra tiến triển.** Mỗi lời gọi xử lý một nút con thay vì toàn bộ node cha; với cây thư mục hữu hạn, không có liên kết chu trình, thuật toán có base case ở các file và thư mục rỗng.

**Bước 4 — Kiểm tra giới hạn và lỗi.** `sizeBytes` không âm; tổng dùng `Math.addExact`; nếu có symlink tạo chu trình, phải chọn chính sách có/không đi theo liên kết và visited set; cấu trúc cực sâu có thể đòi hỏi stack tường minh.

### Điều gì cần biết trước khi viết code?

Nếu một thư mục có thể chứa link tới chính nó, đây **không còn là cây hữu hạn thuần túy** khi duyệt theo link. Nếu dung lượng của cùng file được tham chiếu ở hai nơi, ta cần xác định **đếm mỗi lần tham chiếu** hay **đếm mỗi file vật lý một lần**. Những lựa chọn đó là **ngữ nghĩa dữ liệu**, không thể được trả lời bằng cách thêm `if` tùy tiện trong hàm đệ quy.

### Kết nối với functional core / imperative shell

Một scanner đọc filesystem thật là **I/O** với permissions, symlinks và thay đổi đồng thời. Ta có thể thiết kế:

~~~text
readFilesystemSnapshot (I/O)
          │
          ▼
   FileSystemNode tree
          │
          ▼
 calculateBytes (pure structural recursion)
          │
          ▼
      SizeReport
          │
          ▼
 writeReport / HTTP (I/O)
~~~

**Chỉ gọi phần giữa là thuần khi dữ liệu cây được chụp và giữ ổn định**. Một cây chứa mutable children hoặc callback đọc filesystem ngay trong fold có thể làm kết quả phụ thuộc ngoại cảnh.

## 35. Kiểm thử đệ quy: kiểm tra dữ liệu cơ sở rồi mới cấu trúc sâu

Một cách viết test hữu ích là **đi theo các constructor**:

| Loại test | Giá trị | Kỳ vọng |
| --- | --- | --- |
| Base list | `Empty` | `length=0`, `sum=0` |
| Một phần tử | `Cons(7,Empty)` | `length=1`, `sum=7` |
| Nhiều phần tử | `Cons(2,Cons(4,Cons(7,Empty)))` | `length=3`, `sum=13` |
| Base tree | `Empty` | `size=0`, `height=0` |
| Một nút lá | `Node(5,Empty,Empty)` | `size=1`, `height=1` |
| Cây ba nút | Gốc 5, trái 2, phải 8 | `size=3`, `sum=15`, `height=2` |
| AST literal | `Literal(4)` | `evaluate=4` |
| AST lồng nhau | `Mul(Add(2,3),4)` | `evaluate=20` |
| Giai thừa cơ sở | `factorial(0)` | `1` |
| Giai thừa hợp lệ | `factorial(5)` | `120` |
| Input sai | `factorial(-1)` | `IllegalArgumentException` |
| Overflow | `factorial(21)` | `ArithmeticException` |

### Thuộc tính 1 — chiều dài tăng đúng một khi thêm phần tử

\[
length(Cons(x,xs))=1+length(xs).
\]

Property-based tests có thể sinh `xs` hữu hạn, dài vừa phải để không tràn stack. `x` bất kỳ không ảnh hưởng length.

### Thuộc tính 2 — tổng sau map cộng một

Với một danh sách `xs` có `n` phần tử và không overflow:

\[
sum(incrementAll(xs))=sum(xs)+n.
\]

Ta phải định nghĩa rõ miền số nguyên và điều kiện không overflow ở cả bước tăng từng phần tử lẫn phép cộng tổng.

### Thuộc tính 3 — size và fold cho cùng kết quả

\[
size(tree)=foldTree(tree,0,node\mapsto1+left+right).
\]

Nếu chỉ so hai implementation mà không kiểm tra các expected độc lập, **hai hàm có thể cùng sai**. Hãy giữ một số cây nhỏ tính tay và test thêm property tổng quát.

### Thuộc tính 4 — đệ quy và vòng lặp đồng ý

Với danh sách/cây hữu hạn nằm trong giới hạn stack:

\[
recursiveLength(xs)=iterativeLength(xs)
\]

\[
size(tree)=iterativeSize(tree).
\]

Đây là phép đối chiếu tốt khi refactor từ đệ quy sang vòng lặp. Các ca cực sâu nên tập trung vào **implementation lặp** để xác minh không sử dụng call stack tăng theo chiều sâu.

### Thuộc tính 5 — input bất biến không thay đổi

Giữ `xs`, gọi `mapList(xs,f)` rồi kiểm tra danh sách cũ vẫn có giá trị ban đầu. Nếu cấu trúc có element mutable, test phải xét **deep immutability/ownership** thay vì chỉ so references.

### Không dùng test StackOverflowError làm API contract

Độ sâu gây tràn stack phụ thuộc JVM. Thay vì khẳng định một con số cứng, hãy giới hạn recursion depth ở boundary khi thích hợp hoặc chọn thuật toán lặp cho dữ liệu không giới hạn. Test tính đúng của phiên bản lặp và kiểm soát thời gian/bộ nhớ trên workload đại diện.

## 36. Bài tập thực hành

Các bài tập dùng **Java 17**, ưu tiên kiểu dữ liệu bất biến và phép tính có đầu vào/đầu ra rõ. Với mỗi bài, hãy nêu **constructor cơ sở, constructor đệ quy, thước đo tiến triển, chính sách lỗi và test** trước khi viết code. Nếu dữ liệu rất sâu, đừng mặc định dùng lời gọi đệ quy trực tiếp ở production.

### Bài 1 — Phát biểu lại ý nghĩa đệ quy

Giải thích bằng lời tại sao `List = Empty | Cons(head,List)` không phải một định nghĩa vòng vo. Vẽ cách dựng các danh sách `[]`, `[5]` và `[3,5]` bằng những constructor hữu hạn. Phân biệt kiểu đệ quy với hàm đệ quy.

### Bài 2 — Định nghĩa cơ sở và bước quy nạp

Viết hai công thức cho `sumTo(n)` với `n≥0`. Tính tay `sumTo(4)` bằng cách triển khai các lời gọi tới base case. Nếu xóa nhánh `n=0`, điều gì xảy ra? Nếu cho `n=-1`, lập luận kết thúc còn hợp lệ không?

### Bài 3 — Số tự nhiên kiểu `Zero | Succ`

Tạo `Nat.Zero` và `Nat.Succ(previous)` bằng `sealed interface`/`record`. Viết `toInt(Nat)`. Kiểm tra `Zero→0`, `Succ(Zero)→1`, `Succ(Succ(Zero))→2`. Nêu vì sao dạng này không hiệu quả để lưu số lớn so với `int`.

### Bài 4 — Danh sách bất biến

Thiết kế `IntList.Empty` và `IntList.Cons(int head,IntList tail)`; cấm `tail=null`. Dựng danh sách `[2,4,7]` và vẽ sơ đồ tail. Chỉ ra các giá trị con xuất hiện trong định nghĩa của danh sách lớn.

### Bài 5 — Viết `length` theo constructor

Viết `length(Empty)=0` và `length(Cons(x,xs))=1+length(xs)` bằng Java. Kiểm tra danh sách rỗng, một phần tử và ba phần tử. Nêu thước đo giảm dần. Có cần đọc `head` khi tính length không?

### Bài 6 — Tính tổng bằng đệ quy

Viết `sum(IntList)` dùng `Math.addExact`. Kết quả của `[2,4,7]` phải là `13`. Thử danh sách chứa số âm, số 0 và trường hợp tổng vượt `long`. Phân biệt lỗi tính toán với việc danh sách không hợp lệ.

### Bài 7 — Quy nạp cấu trúc

Chứng minh bằng quy nạp cấu trúc rằng `length(Cons(x,xs))=1+length(xs)` cho mọi `xs` hữu hạn. Trình bày base case, giả thiết và bước quy nạp. Vì sao chỉ thử ba ví dụ cụ thể không phải là một chứng minh tổng quát?

### Bài 8 — Tăng từng phần tử bằng bản mới

Viết `incrementAll(IntList)` không sửa danh sách cũ. Với `[2,4,7]`, nhận `[3,5,8]`; giữ lại input và xác nhận nó vẫn có giá trị ban đầu. Nếu một phần tử bằng `Integer.MAX_VALUE`, policy kiểm overflow phải như thế nào?

### Bài 9 — Structural sharing

Viết `withFirst(IntList,int)` chỉ thay phần tử đầu, chia sẻ `tail` bất biến. Vẽ hai danh sách old/new cùng trỏ tới một phần đuôi. Giải thích vì sao chia sẻ an toàn nếu các node bất biến nhưng không an toàn nếu tail có setter.

### Bài 10 — Cây nhị phân hữu hạn

Định nghĩa `IntTree = Empty | Node(value,left,right)`. Dựng cây gốc 5, trái 2, phải 8. Viết `size` và `sumTree`, expected `3` và `15`. Đâu là base case của một node lá?

### Bài 11 — Chiều cao theo hai quy ước

Viết `height` đo số nút trên đường dài nhất, với `height(Empty)=0`. Test một nút lá có chiều cao 1. Sau đó mô tả quy ước đếm số cạnh và chính sách cho cây rỗng: vì sao phải công bố quy ước thay vì chỉ đặt tên hàm `height`?

### Bài 12 — Giảm input để kết thúc

Cho `factorial(n)`, `length(xs)`, `size(tree)` và một hàm Euclid, tìm đại lượng `\mu` không âm giảm qua mỗi bước. Đưa một phản ví dụ truyền lại chính input làm đệ quy không kết thúc.

### Bài 13 — Giai thừa và overflow

Viết `factorial` với input `n≥0`, base case `0! = 1` và `Math.multiplyExact`. Test `factorial(5)=120`, `factorial(-1)` bị từ chối và `factorial(21)` gây overflow kiểu long. Tại sao dùng `BigInteger` chưa chắc giúp tránh StackOverflowError ở độ sâu rất lớn?

### Bài 14 — Call stack bằng sơ đồ

Vẽ stack frames khi gọi `factorial(4)` cho tới `factorial(0)` và quá trình kết quả trả ngược. So với `sumToTail(4,0)`: có phép tính nào còn chờ sau mỗi lời gọi tail không? Java 17 có bảo đảm TCO không?

### Bài 15 — Chuyển sang vòng lặp

Viết `iterativeLength(IntList)` không gọi đệ quy. So kết quả với `length` trên 10 danh sách nhỏ. Lập luận độ phức tạp thời gian và call stack. Với danh sách cực dài, vì sao vòng lặp có thể an toàn tài nguyên hơn?

### Bài 16 — Duyệt cây bằng stack tường minh

Viết `iterativeSize(IntTree)` với `ArrayDeque`. Đẩy nhánh phải rồi trái, tính số nút. So với `size` đệ quy. Khi thay `Deque` thành queue, thứ tự duyệt thay đổi thế nào và có ảnh hưởng kết quả count không?

### Bài 17 — Fold trên danh sách

Viết `foldRight(IntList,onEmpty,onCons)`, rồi dùng nó để tạo `length` và `sum`. Nêu quy tắc base/recursive nằm ở chỗ nào trong fold. Tại sao `foldRight` được viết bằng đệ quy vẫn có thể tràn stack?

### Bài 18 — Fold trên cây

Viết `foldTree` với callback nhận value, leftResult và rightResult. Dùng một lần để tính size, một lần để tính sum, một lần để tính height. Với height, công thức callback phải dùng `Math.max` thay vì phép cộng hai chiều cao.

### Bài 19 — AST và evaluator

Định nghĩa `Expr = Literal | Add(Expr,Expr) | Mul(Expr,Expr)`. Dựng `(2+3)*4`, viết evaluator với `instanceof` của Java 17 và kiểm tra kết quả `20`. Thử thêm `Neg(Expr)`, cập nhật evaluator và test cả constructor mới.

### Bài 20 — Đệ quy tương hỗ

Viết `isEven`/`isOdd` gọi qua lại với `n≥0`. Test n = 0, 1, 2, 7. Xác định thước đo giảm dần. Giải thích vì sao `n % 2` hoặc `(n & 1)` tốt hơn cho code production.

### Bài 21 — Đồ thị có chu trình

Xét ba node với cạnh `A→B→C→A`. Tại sao code duyệt cây đệ quy thông thường không dừng? Thiết kế visited set theo **identity hoặc ID** và nêu vì sao lựa chọn semantics của equality làm thay đổi số node phân biệt.

### Bài 22 — Hai lần tham chiếu cùng cây con

Đặt `root = Node(1,shared,shared)`, trong đó `shared = Node(10,Empty,Empty)`. Hỏi `size(root)`, `sumTree(root)`, và số object `Node` phân biệt. Đáp án theo cấu trúc lần lượt là `3`, `21` và `2`. Vì sao một visited set không phải cách thay thế tương đương cho mọi tree fold?

### Bài 23 — Fibonacci và memoization

Đo số lời gọi của `fibSlow(10)` bằng counter trong **một test minh họa**. Viết bản cache cục bộ có miền `0..92`, kiểm tra kết quả và so độ phức tạp. Cần nêu cách kiểm soát sentinel và vì sao mảng cache cục bộ không nhất thiết phá tính thuần của hàm bao ngoài.

### Bài 24 — Dữ liệu có khả năng vô hạn

So `infiniteOnTheStack()` với `Stream.iterate(1,x->x+1).limit(5).toList()`. Vì sao đoạn thứ nhất chưa kịp dựng giá trị đầu, còn đoạn thứ hai chỉ cần prefix? Dùng `Supplier` để mô tả thunk và giải thích vì sao supplier không tự cache.

### Bài 25 — Case study thư mục

Thiết kế `File(name,sizeBytes) | Directory(name,List<Node>)`, viết công thức tính tổng bytes. Liệt kê base/recursive cases và test thư mục rỗng, một file, lồng hai tầng. Sau đó bổ sung symlink: khi nào cần visited set và xử lý đếm lại cùng file theo policy nào?

### Bài 26 — Phân tích lỗi thiết kế

Một hàm `count(node)` bị lỗi trên dữ liệu sâu, đôi khi lặp vô hạn và đôi khi trả sai số. Lập bảng ít nhất ba nguyên nhân khác nhau: base case sai, không tiến triển do chu trình, tràn call stack, hoặc đếm DAG theo semantics không mong muốn. Với mỗi nguyên nhân, đề xuất test và sửa đúng tầng.

### Bài 27 — Tối ưu không làm mất tính đúng

Một hệ thống xử lý hàng triệu node AST. So ba hướng: đệ quy trực tiếp, vòng lặp có stack tường minh, và fold với callback. Xác định khi nào cần benchmark, giới hạn độ sâu nào cần kiểm, và vì sao số lời gọi hàm không phải thước đo hiệu năng duy nhất.

### Bài 28 — Viết quyết định thiết kế

Chọn một cấu trúc trong dự án: danh sách, cây menu, biểu thức, tổ chức phòng ban hoặc thư mục. Viết một bản thiết kế ngắn trả lời:

1. Dữ liệu được dựng từ các constructor nào?
2. Constructor nào là base case?
3. Những trường hợp nào chứa lại kiểu dữ liệu ấy?
4. Hàm cần tính gì cho từng constructor?
5. Thước đo nào chứng minh tiến triển và kết thúc?
6. Dữ liệu có thể chứa chu trình hoặc subtree sharing không?
7. Đầu vào lớn đến mức nào và có rủi ro call stack không?
8. Điều kiện nào phải báo lỗi hoặc xử lý overflow?
9. Có tác dụng phụ cần đưa ra boundary không?
10. Những test cơ sở, cấu trúc và invariant nào cần có?

**Một lời giải tốt không nhất thiết dài nhất hoặc dùng nhiều hàm đệ quy nhất.** Giá trị chính là làm rõ cấu trúc dữ liệu, hợp đồng và lựa chọn thuật toán đúng với môi trường chạy.

## 37. Những ngộ nhận thường gặp

| Nhận định hoặc lỗi | Vì sao không đúng | Cách suy luận tốt hơn |
| --- | --- | --- |
| “Đệ quy chỉ là hàm gọi chính nó.” | Có cả định nghĩa dữ liệu quy nạp | Bắt đầu từ các constructor của kiểu |
| “Mọi định nghĩa tự tham chiếu đều vô hạn.” | Base case cho phép dựng giá trị hữu hạn | Phân biệt Empty và recursive constructor |
| “Có base case là chắc chắn dừng.” | Lời gọi có thể không tiến triển tới base | Tìm thước đo giảm dần |
| “Hàm dừng thì chắc chắn trả đúng.” | Công thức có thể sai | Chứng minh cả kết thúc và kết quả |
| “Base case là `null`.” | Nhiều kiểu dùng constructor `Empty` | Theo đúng định nghĩa dữ liệu |
| “Node lá là Empty.” | Lá vẫn là `Node` có hai cây con rỗng | Kiểm thử riêng Empty và leaf |
| “Cây có hai lời gọi nên luôn O(2ⁿ).” | Cây con thường không tính lặp | Xét số nút và hình dạng bài toán con |
| “Fibonacci naive là O(n) vì n giảm.” | Bài toán con bị tính lặp | Xét recurrence và memoization |
| “Đệ quy đuôi luôn tiết kiệm stack.” | Java 17 không bảo đảm TCO | Vòng lặp nếu cần stack ổn định |
| “Nâng `-Xss` là giải pháp cho mọi cây sâu.” | Chỉ thay giới hạn tài nguyên, không sửa thuật toán | Cân nhắc stack tường minh |
| “Bắt StackOverflowError như một base case.” | Lỗi tài nguyên không biểu diễn quy tắc miền | Chặn độ sâu hoặc đổi cách duyệt |
| “BigInteger giúp hết stack overflow.” | Chỉ giải quyết miền biểu diễn số | Tách arithmetic với recursion depth |
| “Một cây và một đồ thị xử lý giống nhau.” | Graph có cycle và sharing | Xác định graph semantics/visited |
| “Có visited set thì mọi phép tree fold vẫn đúng.” | Có thể làm mất đóng góp của nhánh chia sẻ | Phân biệt occurrence và identity |
| “Record tự tạo bất biến sâu cho mọi child.” | Mutable element vẫn có thể bị sửa | Defensive copy và immutable children |
| “Dùng Fold thì tự động thuần.” | Callback có thể gây side effect | Kiểm soát mapper/algebra và input |
| “Fold generic chắc chắn tránh tràn stack.” | Nó vẫn có thể là recursion | Kiểm tra implementation của fold |
| “Mọi phép map giữ invariant của BST.” | Mapper tùy ý có thể phá thứ tự | Kiểm tra bất biến miền sau biến đổi |
| “Memoization tự giải được mọi vòng lặp.” | Cycle có thể không có kết quả ổn định | Cần chính sách chu trình/điểm cố định |
| “Supplier là memoized value.” | `get()` có thể chạy lại | Phân biệt thunk và cache |
| “Lazy Stream nghĩa là chạy không giới hạn cũng sẽ xong.” | Terminal có thể đòi duyệt vô hạn | Cắt prefix/giới hạn tiêu thụ |
| “Đệ quy thuần không thể ném exception.” | Có thể lỗi input/overflow xác định | Công bố miền và error contract |
| “Đệ quy là phong cách FP duy nhất.” | Pure function cũng có thể dùng vòng lặp | Chọn theo tính rõ và an toàn tài nguyên |
| “Tất cả việc duyệt là thuần vì dữ liệu là tree.” | Callback có thể gọi I/O | Tách functional core và shell |
| “Chỉ test một cây ba nút là đủ.” | Chưa phủ Empty, leaf, sâu và nhánh lệch | Test theo constructor, boundary, property |

Đệ quy tốt bắt đầu từ **cấu trúc và bất biến**. Nếu một đoạn code khó chứng minh dừng hoặc khó giải thích trường hợp cơ sở, việc viết nó ngắn hơn bằng lambda không làm thiết kế tốt hơn.

## 38. Ma trận lựa chọn: đệ quy hay vòng lặp?

| Bài toán | Đệ quy trực tiếp thích hợp khi | Nên cân nhắc vòng lặp/worklist khi |
| --- | --- | --- |
| Duyệt danh sách một chiều | Danh sách nhỏ, mục tiêu diễn đạt fold/định nghĩa | Độ dài không có giới hạn thấp và cần stack ổn định |
| Duyệt cây | Cây nông/cân bằng, code cấu trúc rõ | Cây có thể cực sâu hoặc có nguồn không tin cậy |
| Đánh giá AST | Biểu thức có giới hạn nesting phù hợp | Ngôn ngữ cho phép biểu thức rất sâu |
| Fibonacci | Minh họa recurrence, có memo hóa và giới hạn n | Tính sản xuất với n lớn/đầu vào dài, dùng vòng lặp/thuật toán khác |
| Giai thừa | Giảng giải định nghĩa quy nạp trên n nhỏ | Tính dài, muốn giới hạn call stack |
| Đồ thị | Cấu trúc nhỏ, đã có visited/cycle policy | Graph lớn, tránh recursive DFS quá sâu |
| Parser | Grammar tự lồng, có kiểm soát input và tiến triển | Left recursion, nesting không giới hạn, parser cần cơ chế riêng |
| Cấu trúc chia sẻ | Fold theo từng vị trí xuất hiện là đúng nghĩa | Cần unique node semantics và cache/visited |

### Một quyết định đúng phải xét ít nhất năm chiều

1. **Đúng ngữ nghĩa:** kiểu dữ liệu là tree, DAG hay graph? Đếm occurrences hay identities?
2. **Kết thúc:** recursive calls có giảm về base case không?
3. **Độ sâu:** cấu trúc lớn nhất có thể được chấp nhận là bao nhiêu?
4. **Chi phí:** thời gian, call stack, heap worklist, allocation và subproblems lặp lại.
5. **Khả năng hiểu và kiểm thử:** implementation nào dễ giải thích và bảo trì hơn cho nhóm?

Nếu phiên bản đệ quy rõ hơn nhưng không chịu được dữ liệu thực, **định nghĩa đệ quy vẫn hữu ích làm đặc tả** trong khi implementation dùng vòng lặp.

## 39. Checklist trước khi viết hàm đệ quy

1. **Miền dữ liệu được định nghĩa bằng những constructor nào?**
2. **Constructor nào là trường hợp cơ sở?**
3. **Một giá trị khác base case chứa những giá trị con cùng kiểu ở đâu?**
4. **Hàm có một nhánh xử lý cho mỗi constructor không?**
5. **Hàm trả gì ở base case và vì sao đó là giá trị đúng?**
6. **Với recursive case, kết quả con được kết hợp thế nào?**
7. **Thước đo `\mu` nào giảm theo mỗi lời gọi?**
8. **Có input nào không thuộc miền, ví dụ n âm hoặc reference null không?**
9. **Một lời gọi có thể nhận lại chính input cũ không?**
10. **Dữ liệu có thể chứa chu trình hay không?**
11. **Có chia sẻ node giữa nhiều nhánh không?**
12. **Đếm theo vị trí trong cây hay theo identity node?**
13. **Các phép toán có giới hạn overflow không?**
14. **Có cần `BigInteger`, giới hạn miền hoặc result type mang lỗi không?**
15. **Độ sâu thực tế có thể làm tràn call stack JVM không?**
16. **Có giả định Java 17 tự tối ưu tail recursion không?** Nếu có, cần bỏ giả định ấy.
17. **Vòng lặp hoặc stack tường minh có rõ và an toàn hơn không?**
18. **Có subproblem nào bị tính lại, cần memoization không?**
19. **Memo/cache có chính sách cho cycle và concurrency không?**
20. **Có callback gây I/O, logging hoặc mutation shared state không?**
21. **Input và output có thực sự bất biến theo đường truy cập của caller không?**
22. **Hàm map có giữ invariant của cấu trúc miền không?**
23. **Fold có đúng base value và callback cho từng constructor không?**
24. **Có test Empty, leaf, một node, nhiều tầng và cây lệch không?**
25. **Test overflow, lỗi miền và trường hợp số lớn có được thiết kế không?**
26. **Có expected độc lập thay vì chỉ so hai cách cài có thể cùng sai không?**
27. **Property tests có tiền đề và giới hạn độ sâu hợp lý không?**
28. **Nếu cần lazy data, có chặn lượng dữ liệu được tiêu thụ không?**
29. **Có nhầm supplier với một kết quả được memoize không?**
30. **Có tài liệu hóa rõ chiều cao/số lượng/đơn vị và thứ tự duyệt không?**
31. **Có tách việc đọc/ghi bên ngoài khỏi phép tính đệ quy thuần không?**
32. **Hàm có còn dễ giải thích bằng một câu cho mỗi constructor không?**

## 40. Ghi nhớ

**Đệ quy không chỉ là một hàm gọi lại chính nó.** Trong lập trình hàm, nó gắn với cách định nghĩa những dữ liệu có cấu trúc tự lồng: **`List = Empty | Cons(head,List)`**, **`Tree = Empty | Node(value,left,right)`** hoặc **`Expr = Literal | Add(Expr,Expr) | Mul(Expr,Expr)`**. Mỗi constructor cơ sở tạo điểm dừng; các constructor đệ quy tạo những cấu trúc lớn hơn từ các cấu trúc nhỏ hơn.

**Một hàm đệ quy cấu trúc đúng thường phản ánh từng constructor của dữ liệu.** Từ định nghĩa List/Tree có thể suy ra công thức `length`, `sum`, `height`, `map` và `fold`. Để giải thích tính đúng, cần cả **quy nạp cấu trúc** lẫn một lập luận về **tiến triển và kết thúc**, không chỉ nhìn thấy một lệnh `if` có vẻ là base case.

**Lý thuyết kết thúc và khả năng chạy an toàn trên JVM là hai việc khác nhau.** Java 17 không bảo đảm tối ưu đệ quy đuôi, cấu trúc sâu có thể tràn stack, và đồ thị có chu trình không thể được xử lý như một cây hữu hạn đơn giản. Vòng lặp, stack tường minh, memoization hoặc cấu trúc dữ liệu khác có thể phù hợp hơn tùy workload và semantics.

Trong **FUNCTIONAL_PROGRAMMING**, đệ quy giúp ta **nhìn dữ liệu như một định nghĩa có thể phân rã**, xây phép tính bằng những bước nhỏ có ý nghĩa, và kiểm thử theo đúng cấu trúc. Nó kết hợp tự nhiên với dữ liệu bất biến và hàm thuần, nhưng không tự biến I/O thành thuần, không bảo đảm tối ưu hiệu năng và không thay thế các quyết định về lỗi, concurrency hay ranh giới tài nguyên. **Hãy dùng đệ quy làm công cụ suy luận trước, rồi chọn cách cài đặt đúng và đủ an toàn cho dữ liệu thật.**
