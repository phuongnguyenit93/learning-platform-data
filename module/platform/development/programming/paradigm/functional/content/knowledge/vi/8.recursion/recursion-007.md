# Chuyển đệ quy thành vòng lặp với trạng thái tường minh

Đệ quy diễn đạt bài toán qua chính cấu trúc của nó: giải một trường hợp nhỏ hơn rồi ghép các kết quả. Mã nguồn thường ngắn và gần với định nghĩa toán học, nhưng các lời gọi lồng nhau cần **call stack** để ghi nhớ tham số, vị trí tiếp tục, biến cục bộ và kết quả chưa hoàn thành. Khi độ sâu đầu vào tăng, chi phí stack và nguy cơ `StackOverflowError` trở thành một ràng buộc thực tế, đặc biệt trong Java vì **không có bảo đảm tối ưu hóa lời gọi đuôi** (*tail-call optimization*).

Một cách xử lý là đổi chương trình đệ quy thành **vòng lặp có trạng thái tường minh** (*explicit state*). Việc này không phải thay mọi chữ `return` bằng `while`: ta cần xác định **trạng thái nào được JVM giữ ngầm trong lời gọi đệ quy** và biểu diễn chúng bằng biến, accumulator, stack frame, hàng đợi hoặc một máy trạng thái do ta kiểm soát.

Bài thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là hiểu tư duy hàm ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation; đồng thời suy luận đúng về tác dụng phụ, tính tương đương và các đánh đổi khi chuyển cách biểu diễn thuật toán. Chúng ta sẽ dùng **Java 17**, minh họa cả đệ quy đuôi và đệ quy không đuôi, duyệt cây/đồ thị, backtracking, đánh giá biểu thức, kiểm thử và hiệu năng.

> **Phạm vi:** Các ví dụ đơn lẻ giả định được đặt trong lớp/method phù hợp; một chương trình Java 17 độc lập có `main` được cung cấp ở phần thực hành. Các kiểu cấu trúc cây trong ví dụ có hợp đồng **hữu hạn và không có chu trình tham chiếu**, trừ phần bàn riêng về đồ thị. Ta không chạy compiler/Gradle tại bước biên soạn bài học; kết quả và tính chất được trình bày để người học thực hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích call stack đang tự động giữ những gì khi một hàm tự gọi chính nó.
2. Phân biệt **đệ quy đuôi** với **đệ quy không đuôi**, kể cả trường hợp có hai lời gọi con.
3. Chuyển đệ quy đuôi thành vòng lặp dùng biến trạng thái/accumulator mà không làm thay đổi kết quả.
4. Mô hình **loop invariant** và điều kiện kết thúc để lý giải tính đúng.
5. Chuyển đệ quy cây sang duyệt bằng `Deque` và frame **chưa xử lý/đã xử lý con**.
6. Giữ đúng thứ tự **preorder, inorder, postorder** và thứ tự tính toán toán tử không giao hoán.
7. Thiết kế một **explicit continuation** khi sau lời gọi con vẫn còn công việc phải làm.
8. Phân biệt **stack LIFO** với **queue FIFO** trong DFS/BFS.
9. Tránh vòng lặp vô hạn khi đổi thuật toán trên **đồ thị có chu trình**, không nhầm cây với DAG/graph.
10. Biểu diễn **backtracking** với trạng thái lựa chọn, bước quay lui và rollback cục bộ.
11. Đánh giá đúng chi phí: call stack so với stack/heap tường minh, độ sâu, bộ nhớ và allocation.
12. Giữ nguyên semantics của lỗi, thứ tự hiệu ứng và việc giải phóng tài nguyên.
13. Biết khi nào vòng lặp đơn giản là đủ và khi nào giữ đệ quy sẽ dễ đọc hơn.
14. Kiểm thử các phép biến đổi bằng reference model, invariants và dữ liệu biên.

## 2. Đệ quy đang làm gì bên dưới?

Xét phép tính tổng `1 + 2 + ... + n`:

~~~java
static long sumTo(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
~~~

Nếu `n=3`:

~~~text
sumTo(3)
  -> 3 + sumTo(2)
      -> 2 + sumTo(1)
          -> 1 + sumTo(0)
              -> 0
          <- 1
      <- 3
  <- 6
~~~

Mỗi lời gọi chưa hoàn tất cần nhớ:

- Giá trị `n` của lần gọi ấy.
- Cần **cộng `n` vào kết quả con** sau khi con trả về.
- Điểm chương trình sẽ tiếp tục thực thi sau lời gọi con.

Trong ví dụ này, chính JVM lưu những thông tin đó trong **call stack frames**. Khi chuyển thành vòng lặp, chúng ta phải tìm cách giữ ý nghĩa của phần công việc còn lại.

## 3. Căn cứ để nói hai chương trình tương đương

Đệ quy và vòng lặp có thể được coi là tương đương nếu, trên cùng **miền đầu vào và điều kiện tiền đề**:

1. Trả **cùng kết quả giá trị**.
2. Xử lý lỗi/bất thường theo hợp đồng được nêu.
3. Giữ các side effect có ý nghĩa theo **đúng thứ tự**, nếu API có side effect.
4. Có cùng điều kiện dừng hoặc chính sách báo lỗi khi không thể kết thúc.
5. Bảo toàn các invariant nghiệp vụ, không biến input thành mutable alias ngoài ý muốn.

Không nhất thiết **tương đương tuyệt đối ở mọi hiệu ứng tài nguyên**: chương trình đệ quy sâu có thể `StackOverflowError`, trong khi vòng lặp với heap đủ lớn vẫn trả kết quả. Đó có thể chính là lý do chuyển thuật toán; nhưng phải **nói rõ giới hạn hành vi được so sánh**.

### Một định nghĩa hữu ích

Gọi `R(x)` là hàm đệ quy, `I(x)` là hàm lặp. Trên miền \(D\) mà cả hai kết thúc bình thường:

\[
\forall x\in D,\quad R(x)=I(x).
\]

Với hàm có I/O, phép so chỉ đầu ra chưa đủ; cần xét cả **chuỗi hành động quan sát được** nếu chúng là một phần hợp đồng.

## 4. Đệ quy đuôi và đệ quy không đuôi

**Tail-recursive** nghĩa là lời gọi đệ quy là **hành động cuối cùng** trên nhánh đó; không còn phép tính sau khi hàm con trả về.

~~~java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(n - 1, acc + n);
}
~~~

`sumTail` là đệ quy đuôi vì kết quả của `sumTail(n-1,...)` được trả ngay, không cộng gì **sau** lời gọi.

Ngược lại:

~~~java
static long sumNonTail(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumNonTail(n - 1);
}
~~~

Phép cộng `n + (...)` còn chờ sau khi lời gọi con hoàn thành, nên đây **không phải đệ quy đuôi**.

### Hai lời gọi con

~~~java
static long fibonacciNaive(int n) {
    if (n < 2) {
        return n;
    }
    return fibonacciNaive(n - 1) + fibonacciNaive(n - 2);
}
~~~

Đây không phải tail recursion: có hai lời gọi con và bước cộng kết quả. Nếu chỉ thay `return` bằng `while` mà không suy luận cấu trúc phụ thuộc, ta rất dễ thay đổi semantics.

## 5. Java không bảo đảm tail-call elimination

Một số ngôn ngữ hoặc runtime có thể biến lời gọi đệ quy ở vị trí đuôi thành bước lặp không tăng call stack. **Java/JVM không cung cấp bảo đảm tổng quát như vậy**.

~~~java
static long sumTail(long n, long acc) {
    return n == 0
        ? acc
        : sumTail(n - 1, acc + n);
}
~~~

Dù code là tail-recursive, nếu độ sâu quá lớn, vẫn có nguy cơ `StackOverflowError`. **Không có một con số độ sâu cố định an toàn** cho mọi máy: phụ thuộc JVM, giới hạn stack mỗi thread, JIT, kích thước frame và môi trường chạy.

Chuyển sang vòng lặp giúp tránh việc **mỗi bước n thêm một Java method frame**, nhưng không loại bỏ mọi giới hạn: accumulator có thể overflow, vòng lặp có thể chạy vô hạn với input sai và một explicit stack lớn có thể làm hết heap.

## 6. Chuyển đệ quy đuôi thành vòng lặp

Phiên bản đệ quy:

~~~java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(n - 1, acc + n);
}
~~~

Thay bằng:

~~~java
static long sumIterative(long n, long initial) {
    long current = n;
    long acc = initial;

    while (current != 0) {
        acc += current;
        current -= 1;
    }

    return acc;
}
~~~

Ánh xạ trạng thái:

~~~text
Đệ quy: sumTail(n, acc) -> sumTail(n-1, acc+n)

Vòng lặp:
  state = (current=n, acc)
  step  = (current-1, acc+current)
  stop  = current==0
~~~

**Điều kiện tiền đề bắt buộc:** `n >= 0`. Với `n < 0`, cả hai ví dụ đều không có đường đạt 0 theo bước trừ 1 trong miền toán học; trên kiểu `long` có thể còn gặp overflow của biến đếm. Hãy **validate** `n` thay vì suy từ ví dụ rằng mọi đầu vào đều an toàn.

## 7. Phiên bản tổng có kiểm tràn rõ ràng

~~~java
static long sumToChecked(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    long acc = 0;
    long current = n;

    while (current > 0) {
        acc = Math.addExact(acc, current);
        current--;
    }
    return acc;
}
~~~

`Math.addExact` ném `ArithmeticException` nếu tổng vượt `long`. Điều này rõ ràng hơn phép `acc += current`, vốn có thể overflow kiểu `long` mà không báo.

**Đánh đổi:** chương trình trên có thời gian \(O(n)\) và bộ nhớ phụ \(O(1)\) với số biến cố định. Nếu chỉ cần tổng `1..n`, một công thức số học có kiểm tràn cũng có thể nhanh hơn; bài này dùng vòng lặp để luyện tư duy **chuyển trạng thái**, không tuyên bố đó là thuật toán tính tổng tối ưu nhất.

## 8. Loop invariant: công cụ chứng minh phép chuyển đổi

Đặt \(N\) là đầu vào ban đầu. Với thuật toán `sumToChecked`, ở đầu mỗi vòng lặp ta muốn:

\[
\mathrm{acc}+\sum_{k=1}^{\mathrm{current}}k
=\sum_{k=1}^{N}k.
\]

### Khởi tạo

Khi `acc=0` và `current=N`:

\[
0+\sum_{k=1}^{N}k=\sum_{k=1}^{N}k.
\]

### Bảo toàn

Nếu `current>0`, vòng lặp thực hiện:

\[
\mathrm{acc}'=\mathrm{acc}+\mathrm{current},
\quad
\mathrm{current}'=\mathrm{current}-1.
\]

Do đó:

\[
\mathrm{acc}'+\sum_{k=1}^{\mathrm{current}'}k
=\mathrm{acc}+\mathrm{current}
+\sum_{k=1}^{\mathrm{current}-1}k
=\sum_{k=1}^{N}k.
\]

### Kết thúc

`current` giảm 1 từ \(N\ge0\) và không nhỏ hơn 0 trước khi dừng. Khi `current=0`, tổng còn lại bằng 0, nên `acc` chính là kết quả.

Đây là ba bước **khởi tạo – bảo toàn – kết thúc**. Với số nguyên có giới hạn, chứng minh đúng nếu không tràn; `Math.addExact` làm đường lỗi overflow tường minh thay vì im lặng thay đổi giá trị.

## 9. Accumulator thể hiện «phần đã tính»

Đệ quy không đuôi:

~~~java
static int lengthOf(List<?> list, int index) {
    if (index == list.size()) {
        return 0;
    }
    return 1 + lengthOf(list, index + 1);
}
~~~

Ta có thể dùng một biến `count`:

~~~java
static int countIteratively(List<?> list) {
    int count = 0;
    for (Object ignored : list) {
        count++;
    }
    return count;
}
~~~

Trong trường hợp danh sách Java có API `size()`, `list.size()` là cách đơn giản hơn. Ví dụ chỉ minh họa mẫu tư duy: **thông tin đang chờ cộng sau khi con trả về** có thể được chuyển thành **giá trị đã tích lũy theo từng bước**.

**Không phải mọi công việc sau đệ quy đều có thể chuyển thành một accumulator scalar**; khi cần nhớ nhiều nhánh hoặc bước tiếp diễn khác nhau, ta cần explicit stack hoặc một trạng thái phức tạp hơn.

## 10. Factorial với BigInteger và vòng lặp

Đệ quy:

~~~java
static java.math.BigInteger factorialRecursive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return java.math.BigInteger.ONE;
    }
    return java.math.BigInteger.valueOf(n)
        .multiply(factorialRecursive(n - 1));
}
~~~

Vòng lặp:

~~~java
static java.math.BigInteger factorialLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    java.math.BigInteger acc =
        java.math.BigInteger.ONE;

    for (int current = 2; current <= n; current++) {
        acc = acc.multiply(
            java.math.BigInteger.valueOf(current)
        );
    }
    return acc;
}
~~~

`BigInteger` là **giá trị bất biến**: phép `multiply` trả object giá trị mới, không sửa `acc` cũ. Biến cục bộ `acc` được **gán lại**, nhưng phép tính không mutate input hay shared state, phù hợp cách tổ chức **functional core với mutation cục bộ không quan sát được**.

### Biên của int

Với vòng `for (int current = 2; current <= n; current++)`, nếu `n == Integer.MAX_VALUE`, increment của `current` sau bước cuối sẽ overflow và điều kiện `current <= n` lại đúng, gây vòng lặp sai. Để tổng quát tuyệt đối cho toàn miền `int`, phải tránh tăng sau phần tử cuối:

~~~java
static java.math.BigInteger factorialLoopSafe(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    java.math.BigInteger acc = java.math.BigInteger.ONE;
    for (int i = 2; i <= n; ) {
        acc = acc.multiply(java.math.BigInteger.valueOf(i));
        if (i == n) {
            break;
        }
        i++;
    }
    return acc;
}
~~~

Tuy tránh vòng lặp overflow, \(n!\) với `Integer.MAX_VALUE` là phép tính **không thực tế về thời gian và bộ nhớ**. Trong production, nên đặt giới hạn đầu vào hợp lý theo tài nguyên và yêu cầu ứng dụng.

## 11. Euclid GCD: chuyển đổi trạng thái rõ ràng

Đệ quy:

~~~java
static long gcdRecursive(long a, long b) {
    if (b == 0) {
        return a;
    }
    return gcdRecursive(b, a % b);
}
~~~

Vòng lặp:

~~~java
static long gcdIterative(long a, long b) {
    if (a < 0 || b < 0) {
        throw new IllegalArgumentException(
            "This example expects nonnegative values"
        );
    }

    long x = a;
    long y = b;
    while (y != 0) {
        long remainder = x % y;
        x = y;
        y = remainder;
    }
    return x;
}
~~~

Với `a>=0,b>=0`, thuật toán dừng khi số dư là 0. `gcd(0,0)` trong ví dụ trả 0 theo **quy ước chương trình**, dù trong toán học có cách xử lý riêng tùy ngữ cảnh.

Invariant:

\[
\gcd(x,y)=\gcd(a,b).
\]

Mỗi bước dùng tính chất:

\[
\gcd(x,y)=\gcd(y,x\bmod y).
\]

Không cần stack tường minh vì đây là một đệ quy đuôi với **hai biến trạng thái**.

## 12. Stack ngầm và trạng thái tường minh khác nhau ra sao?

Call stack của Java:

~~~text
Method A
  Method B
    Method C
      return result
    resume Method B
  resume Method A
~~~

Mô phỏng bằng stack tường minh:

~~~text
Deque<Frame> work

push A
while (!work.isEmpty()):
    pop frame
    nếu chưa xong -> push frame tiếp diễn
    push công việc con
~~~

Phần sâu quan trọng:

- **Call stack** có giới hạn theo thread, được runtime quản lý.
- **Explicit stack** là các object/giá trị ta cấp phát trên heap qua `Deque` (hoặc primitive arrays tự quản lý).
- Cả hai đều có thể cần \(O(h)\) bộ nhớ với độ sâu \(h\).
- Chuyển sang explicit stack **không tự giảm độ phức tạp bộ nhớ từ \(O(h)\) thành \(O(1)\)**, trừ khi bài toán cho phép nén các trạng thái đang chờ bằng accumulator hay quy tắc khác.

## 13. Trước khi chuyển đệ quy: phân tích khung lời gọi

Hãy lấy một hàm đệ quy và ghi lại:

| Thành phần | Cần tìm | Ví dụ |
|---|---|---|
| **Tham số** | Input mỗi lần gọi | `node`, `index`, `remaining` |
| **Base case** | Khi nào không gọi tiếp? | `node == null` |
| **Bước tiến** | Kích thước nào giảm? | `index+1`, node con |
| **Biến cục bộ** | Dữ liệu phải sống tới lúc con trả về | Tổng tạm, iterator |
| **Continuation** | Phải làm gì **sau** con? | Cộng kết quả, thử nhánh thứ hai |
| **Kết quả** | Giá trị được trả cho caller | Số, danh sách, trạng thái |
| **Hiệu ứng** | Ghi log/file/mutate có thứ tự nào? | pre/post traversal |
| **Lỗi** | Exception làm gián đoạn các bước thế nào? | Dừng và unwind |

Nếu hàm có **một** lời gọi ở vị trí đuôi, các biến trạng thái thường đủ. Nếu hàm có **công việc còn chờ** sau lời gọi hoặc nhiều nhánh, ta thường cần **frame**.

## 14. Quy trình chuyển đổi có hệ thống

Một quy trình thực hành:

1. Viết rõ định nghĩa đệ quy, tiền điều kiện và base cases.
2. Vẽ **call tree** cho input nhỏ; ghi thứ tự gọi/return.
3. Liệt kê dữ liệu mỗi frame đang giữ.
4. Phân loại **tail recursion** hoặc non-tail recursion.
5. Nếu tail: đưa tham số vào biến trạng thái, cập nhật trong vòng `while`.
6. Nếu non-tail: định nghĩa `Frame` chứa dữ liệu và **giai đoạn tiếp diễn**.
7. Chọn `Deque` (LIFO) nếu cần mô phỏng DFS/call stack.
8. Chọn chỗ lưu giá trị trả về: accumulator, value stack, frame parent hoặc bảng memo.
9. Kiểm đúng **thứ tự push ngược** do stack LIFO.
10. Chứng minh invariant và một thước đo tiến triển/điều kiện dừng.
11. Kiểm test nhỏ trước, rồi dữ liệu sâu, rỗng, cực trị, lỗi và chu trình.
12. Đo bộ nhớ/CPU và tính dễ hiểu; không bắt buộc thay mọi lời gọi đệ quy.

Các bước này sẽ được áp dụng lần lượt lên **cây**, **đồ thị**, **backtracking** và **AST**.

## 15. Đệ quy cây: nhiều nhánh và công việc sau con

Một cây nhị phân có dạng:

~~~text
        5
       / \
      2   9
         / \
        1   4
~~~

Ta có thể viết:

~~~java
sealed interface Tree permits Empty, Branch {}

record Empty() implements Tree {}

record Branch(long value, Tree left, Tree right)
    implements Tree {
    Branch {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

static java.math.BigInteger sumRecursive(Tree tree) {
    if (tree instanceof Empty) {
        return java.math.BigInteger.ZERO;
    }
    Branch node = (Branch) tree;
    return java.math.BigInteger.valueOf(node.value())
        .add(sumRecursive(node.left()))
        .add(sumRecursive(node.right()));
}
~~~

Đối với `Branch(5, Branch(2,...), Branch(9,...))`, kết quả là 21. Nhưng hàm phải:

1. Nhớ `node` hiện tại.
2. Tính đệ quy nhánh **trái**.
3. Nhớ kết quả trái.
4. Tính đệ quy nhánh **phải**.
5. Cộng giá trị node + trái + phải.

Đó là một **continuation nhiều giai đoạn**. Không thể chỉ thay bằng:

~~~java
// Sai ý tưởng:
// while (node != null) node = node.left;
~~~

vì như vậy **bỏ qua toàn bộ nhánh phải** và không mô phỏng bước quay lui.

## 16. Mô phỏng traversal bằng stack tường minh

Với `Deque` LIFO:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<Tree> pending = new ArrayDeque<>();
pending.push(root);

while (!pending.isEmpty()) {
    Tree node = pending.pop();
    // Xử lý node và đưa con chưa thăm vào pending.
}
~~~

Ở đây `root` là cây đầu vào; đoạn này là **khung thuật toán**, chưa đưa con vào stack. Điểm quan trọng: **vị trí LIFO quyết định thứ tự duyệt**.

Nếu muốn xử lý **node, trái, phải** (*preorder*) thì khi dùng stack:

1. `pop` node và xử lý nó.
2. `push` con **phải**.
3. `push` con **trái**.

Vì stack lấy phần tử vừa push gần nhất, nhánh trái sẽ được xử lý trước.

## 17. Preorder: đệ quy và vòng lặp có cùng thứ tự

Đệ quy:

~~~java
static void preorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    out.add(node.value());
    preorderRecursive(node.left(), out);
    preorderRecursive(node.right(), out);
}
~~~

Vòng lặp:

~~~java
static List<Long> preorderIterative(Tree root) {
    java.util.Objects.requireNonNull(root, "root");
    Deque<Tree> stack = new ArrayDeque<>();
    List<Long> out = new java.util.ArrayList<>();
    stack.push(root);

    while (!stack.isEmpty()) {
        Tree current = stack.pop();
        if (current instanceof Empty) {
            continue;
        }
        Branch node = (Branch) current;
        out.add(node.value());
        stack.push(node.right()); // Push phải trước.
        stack.push(node.left());  // Pop trái trước.
    }
    return List.copyOf(out);
}
~~~

Với cây ví dụ, output preorder là `[5, 2, 9, 1, 4]`. Bất biến đơn giản: tại mỗi bước, `stack` chứa những phần việc chưa thăm theo đúng **thứ tự ưu tiên LIFO**, còn `out` chứa prefix đã duyệt.

**Tính thuần quan sát được:** `out` và `stack` là state mutable **cục bộ**, không chia sẻ ra ngoài. Hàm trả `List.copyOf(out)`, nên caller không mutate được cấu trúc list kết quả. `Long` là value bất biến.

## 18. Inorder: cần nhớ quay lại node cha

Inorder có thứ tự **trái, node, phải**.

~~~java
static void inorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    inorderRecursive(node.left(), out);
    out.add(node.value());
    inorderRecursive(node.right(), out);
}
~~~

Vòng lặp có thể nhớ đường đi xuống nhánh trái:

~~~java
static List<Long> inorderIterative(Tree root) {
    Deque<Branch> ancestors = new ArrayDeque<>();
    List<Long> result = new java.util.ArrayList<>();
    Tree current = root;

    while (!(current instanceof Empty)
            || !ancestors.isEmpty()) {

        while (current instanceof Branch node) {
            ancestors.push(node);
            current = node.left();
        }

        Branch parent = ancestors.pop();
        result.add(parent.value());
        current = parent.right();
    }
    return List.copyOf(result);
}
~~~

Với cây ở trên, output là `[2, 5, 1, 9, 4]`.

`ancestors` giữ **những parent đang chờ xử lý sau nhánh trái**. Đây là mô phỏng phần việc mà Java call stack từng giữ.

**Tiền điều kiện:** `root` không null và mọi child là một `Tree` hợp lệ (`Empty` thay cho null). Nếu cho phép null, phải sửa base case và điều kiện vòng lặp tương ứng.

## 19. Postorder: tại sao cần frame «đã xử lý con»?

Postorder có thứ tự **trái, phải, node**. Đệ quy:

~~~java
static void postorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    postorderRecursive(node.left(), out);
    postorderRecursive(node.right(), out);
    out.add(node.value());
}
~~~

Nếu chỉ `pop` node rồi đưa con vào stack, ta thường **xử lý node quá sớm**. Một cách là đưa node lên stack **hai lần** với cờ giai đoạn:

~~~java
record VisitFrame(Tree tree, boolean afterChildren) {}

static List<Long> postorderIterative(Tree root) {
    Deque<VisitFrame> frames = new ArrayDeque<>();
    List<Long> result = new java.util.ArrayList<>();
    frames.push(new VisitFrame(root, false));

    while (!frames.isEmpty()) {
        VisitFrame frame = frames.pop();
        if (frame.tree() instanceof Empty) {
            continue;
        }
        Branch node = (Branch) frame.tree();

        if (frame.afterChildren()) {
            result.add(node.value());
        } else {
            // Thứ tự pop: trái, phải, rồi mới marker cha.
            frames.push(new VisitFrame(node, true));
            frames.push(new VisitFrame(node.right(), false));
            frames.push(new VisitFrame(node.left(), false));
        }
    }
    return List.copyOf(result);
}
~~~

Với cây ví dụ, output là `[2, 1, 4, 9, 5]`.

**Cờ `afterChildren` chính là continuation:** «khi hai con đã xong, hãy xử lý node này». Nó thay thế điểm trở lại của lời gọi đệ quy.

## 20. Tính toán có kết quả từ hai con: cần value stack

Postorder chỉ thu thập node có thể dùng một stack frame. Nhưng nếu mỗi hàm con **trả một giá trị** để cha tính toán, ta cần lưu các kết quả trung gian.

~~~java
record SumFrame(Tree tree, boolean combine) {}

static java.math.BigInteger sumWithFrames(Tree root) {
    Deque<SumFrame> work = new ArrayDeque<>();
    Deque<java.math.BigInteger> results = new ArrayDeque<>();
    work.push(new SumFrame(root, false));

    while (!work.isEmpty()) {
        SumFrame frame = work.pop();
        Tree tree = frame.tree();

        if (tree instanceof Empty) {
            results.push(java.math.BigInteger.ZERO);
            continue;
        }

        Branch node = (Branch) tree;
        if (frame.combine()) {
            java.math.BigInteger right = results.pop();
            java.math.BigInteger left = results.pop();

            results.push(
                left.add(java.math.BigInteger.valueOf(node.value()))
                    .add(right)
            );
        } else {
            work.push(new SumFrame(node, true));
            work.push(new SumFrame(node.right(), false));
            work.push(new SumFrame(node.left(), false));
        }
    }

    if (results.size() != 1) {
        throw new IllegalStateException(
            "Incorrect frame/result balance"
        );
    }
    return results.pop();
}
~~~

### Vì sao pop «phải» trước?

Sau khi duyệt con **trái** và con **phải**, value stack nhận:

~~~text
top -> result(right)
       result(left)
       ... previous pending values
~~~

Nên `pop()` thứ nhất trả giá trị **phải**, `pop()` thứ hai trả **trái**.

Với phép cộng, đảo hai giá trị thường không làm đổi kết quả. Nhưng nếu phép tính là phép **trừ, chia, nối chuỗi hoặc xây AST có thứ tự**, đảo trái/phải là lỗi nghiêm trọng. **Test bằng toán tử không giao hoán** giúp phát hiện.

## 21. Không cần value stack cho mọi phép duyệt

Trong `preorderIterative`, mục tiêu là **phát ra từng node**, không phải đợi giá trị hai con. Một `Deque<Tree>` là đủ.

Trong `sumWithFrames`, mỗi node **trả giá trị** cho parent; ta dùng:

- `work`: stack mô tả **công việc/continuation**.
- `results`: stack mô tả **giá trị hàm con đã trả**.

Đôi khi hai stack có thể gộp thành một frame mutable có trường `leftResult`, `rightResult`, `stage`; cách này gần với Java call frame hơn. Chọn dựa trên độ rõ của trạng thái và chi phí.

**Không máy móc sao chép cùng một template cho mọi bài toán.** Preorder, inorder, postorder và evaluation có các kiểu continuation khác nhau.

## 22. Một cách khác: frame có giai đoạn 0, 1, 2

Ta có thể mô phỏng đúng lifecycle của lời gọi nhị phân:

~~~text
Stage 0: vừa vào node, chưa tính nhánh trái.
Stage 1: đã có kết quả trái, chuẩn bị tính nhánh phải.
Stage 2: đã có kết quả phải, tính kết quả node và trả về.
~~~

Một frame mutable minh họa:

~~~java
final class TreeCallFrame {
    final Branch node;
    int stage;
    java.math.BigInteger leftResult;
    java.math.BigInteger rightResult;

    TreeCallFrame(Branch node) {
        this.node = node;
        this.stage = 0;
    }
}
~~~

Với thiết kế này, vòng lặp cần quy tắc:

1. Nếu stage 0: đổi thành stage 1 rồi đẩy con trái.
2. Khi con trái trả kết quả, gán `leftResult` cho parent.
3. Nếu stage 1: đổi thành stage 2 rồi đẩy con phải.
4. Khi con phải trả kết quả, gán `rightResult`.
5. Nếu stage 2: kết hợp giá trị và pop frame.

Đây là một **máy trạng thái nhỏ**. Cách dùng marker hai trạng thái + value stack ở mục trước thường ít code hơn; cách stage đầy đủ lại hữu ích nếu mỗi nhánh có logic đặc biệt.

## 23. Cây, DAG và graph không phải một

Một cây đúng nghĩa có mỗi node (trừ root) một parent trong cấu trúc; không có chu trình. Một **DAG** (*directed acyclic graph*) có thể cho **nhiều parent chia sẻ một node con** nhưng vẫn không có chu trình. Một graph tổng quát có thể chứa chu trình.

~~~text
Tree:
  A -> B
  A -> C

DAG:
  A -> B -> D
  A -> C -> D    (D được chia sẻ)

Cycle:
  A -> B -> C -> A
~~~

Những biểu diễn này dẫn tới câu hỏi:

- Ta đang tính **theo mỗi đường đi/cạnh** hay **theo mỗi node duy nhất**?
- Có cần lưu kết quả của node chia sẻ (**memoization**) không?
- Nếu chu trình xuất hiện, có cần dừng, báo lỗi hay xử lý fixpoint?

Không thể đổi đệ quy cây sang một DFS «có `visited`» rồi mặc định vẫn đúng. Với DAG, `visited` làm node chia sẻ chỉ được tính một lần, có thể thay đổi tổng theo **số lần tham chiếu**.

## 24. Đồ thị có chu trình: đánh dấu visited

Với graph:

~~~text
A -> B -> C
^         |
|_________|
~~~

Một phép duyệt đệ quy không đánh dấu visited có thể lặp mãi:

~~~java
// Phản mẫu:
// void walk(String node) {
//     for (String neighbor : graph.get(node)) {
//         walk(neighbor);
//     }
// }
~~~

Vòng lặp dùng `Set`:

~~~java
static List<String> dfsReachable(
    java.util.Map<String, List<String>> graph,
    String start
) {
    Deque<String> pending = new ArrayDeque<>();
    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> order = new java.util.ArrayList<>();
    pending.push(start);

    while (!pending.isEmpty()) {
        String node = pending.pop();
        if (!visited.add(node)) {
            continue;
        }

        order.add(node);
        List<String> neighbors =
            graph.getOrDefault(node, List.of());

        // Push ngược để ưu tiên thứ tự danh sách ban đầu.
        for (int i = neighbors.size() - 1; i >= 0; i--) {
            pending.push(neighbors.get(i));
        }
    }
    return List.copyOf(order);
}
~~~

**Lưu ý về thứ tự:** cách đánh dấu **khi pop** tránh lặp vô hạn, nhưng có thể cho thứ tự khác một recursive DFS đánh dấu **ngay khi vào node** trong graph có cạnh chéo hoặc nhiều đường tới cùng node. Nếu cần **đúng thứ tự recursive DFS**, phải mô phỏng cả iterator/điểm tiếp tục của mỗi frame.

## 25. Giữ chính xác thứ tự DFS đệ quy với iterator frame

Đệ quy DFS chuẩn:

~~~java
static void dfsRecursive(
    String node,
    java.util.Map<String, List<String>> graph,
    java.util.Set<String> visited,
    List<String> preorder,
    List<String> postorder
) {
    if (!visited.add(node)) {
        return;
    }
    preorder.add(node);
    for (String neighbor : graph.getOrDefault(node, List.of())) {
        dfsRecursive(neighbor, graph, visited,
                     preorder, postorder);
    }
    postorder.add(node);
}
~~~

Một frame **giữ chỉ số neighbor tiếp theo**:

~~~java
final class DfsFrame {
    final String node;
    int nextNeighborIndex;

    DfsFrame(String node) {
        this.node = node;
        this.nextNeighborIndex = 0;
    }
}

record Traversal(List<String> pre, List<String> post) {}

static Traversal dfsWithFrames(
    java.util.Map<String, List<String>> graph,
    String start
) {
    java.util.Objects.requireNonNull(graph, "graph");
    java.util.Objects.requireNonNull(start, "start");

    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> pre = new java.util.ArrayList<>();
    List<String> post = new java.util.ArrayList<>();
    Deque<DfsFrame> frames = new ArrayDeque<>();

    visited.add(start);
    pre.add(start);
    frames.push(new DfsFrame(start));

    while (!frames.isEmpty()) {
        DfsFrame frame = frames.peek();
        List<String> neighbors =
            graph.getOrDefault(frame.node, List.of());

        if (frame.nextNeighborIndex == neighbors.size()) {
            post.add(frame.node);
            frames.pop();
            continue;
        }

        String next =
            neighbors.get(frame.nextNeighborIndex++);
        if (visited.add(next)) {
            pre.add(next);
            frames.push(new DfsFrame(next));
        }
    }

    return new Traversal(
        List.copyOf(pre), List.copyOf(post)
    );
}
~~~

Khi chạy trên graph hữu hạn với danh sách láng giềng có thứ tự ổn định, kết quả `pre`/`post` khớp cách recursive DFS ở trên. **Đây là một trường hợp điển hình của continuation tường minh**: frame nhớ sẽ xử lý **neighbor nào tiếp theo** sau khi nhánh con kết thúc.

## 26. DFS và BFS: thay stack bằng queue không giữ nguyên semantics

DFS (*depth-first search*) ưu tiên đi sâu theo một nhánh; BFS (*breadth-first search*) ưu tiên các node theo lớp.

~~~text
       A
      / \
     B   C
    / \
   D   E

DFS preorder: A, B, D, E, C
BFS order:    A, B, C, D, E
~~~

Một BFS cơ bản:

~~~java
static List<String> bfs(
    java.util.Map<String, List<String>> graph,
    String start
) {
    Deque<String> queue = new ArrayDeque<>();
    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> order = new java.util.ArrayList<>();

    queue.addLast(start);
    visited.add(start);
    while (!queue.isEmpty()) {
        String node = queue.removeFirst();
        order.add(node);
        for (String next : graph.getOrDefault(node, List.of())) {
            if (visited.add(next)) {
                queue.addLast(next);
            }
        }
    }
    return List.copyOf(order);
}
~~~

`ArrayDeque` hỗ trợ cả stack và queue:

- `push`/`pop`: LIFO.
- `addLast`/`removeFirst`: FIFO.

**Đổi cấu trúc dữ liệu thay đổi thuật toán.** BFS hữu ích khi cần khoảng cách số cạnh nhỏ nhất trong graph không trọng số; đó là mục tiêu khác với mô phỏng đúng recursive DFS.

## 27. Complexity của DFS có visited

Với graph gồm \(V\) đỉnh và \(E\) cạnh, triển khai adjacency-list:

- **Thời gian:** thường \(O(V+E)\) khi thăm mỗi đỉnh một lần và duyệt mỗi cạnh một lần.
- **Bộ nhớ:** `visited` cần \(O(V)\); stack DFS tùy độ sâu, tối đa \(O(V)\) frame.
- **Vòng lặp dùng stack** không làm việc tìm visited tự biến mất.
- **Dữ liệu đồ thị lớn:** cần ngân sách heap, giới hạn đầu vào hoặc phương án duyệt theo từng phần nếu graph vượt bộ nhớ.

Nếu bỏ visited trên graph có chu trình, chương trình có thể không kết thúc. Nếu thêm visited cho **thuật toán đếm số đường đi** hay **traversal theo mỗi occurrence**, có thể làm thay đổi giá trị kết quả. **Luôn làm rõ ý nghĩa cần tính trước khi thêm visited**.

## 28. DAG: memoization và phép đếm theo occurrence

Giả sử:

~~~text
       Root
      /    \
     A      B
      \    /
       Shared
~~~

Một hàm đệ quy theo định nghĩa cây như:

~~~java
static long countOccurrences(Tree tree) {
    if (tree instanceof Empty) {
        return 0;
    }
    Branch branch = (Branch) tree;
    return 1L
        + countOccurrences(branch.left())
        + countOccurrences(branch.right());
}
~~~

nếu hai nhánh cùng trỏ tới một `Branch` shared, sẽ **đếm shared node hai lần** theo đường đi. Nếu mục tiêu là đếm **đỉnh object duy nhất**, cần chính sách khác.

Với phép tính động có giá trị phụ thuộc con, **memoization** giúp không tính lại một node DAG nhiều lần:

~~~java
java.util.Map<Tree, java.math.BigInteger> memo =
    new java.util.IdentityHashMap<>();
~~~

`IdentityHashMap` có ý nghĩa khi muốn memo theo **chính object node** chứ không theo `equals` cấu trúc. Tuy nhiên, **không đủ chỉ tạo map**:

1. Cần phân biệt node đang được tính và node đã tính xong.
2. Node hoàn thành mới có kết quả đưa vào memo.
3. Nếu thấy một node **đang trên nhánh hiện hành**, có thể đã gặp chu trình.
4. Nếu dùng cache một node con, phải cộng/ghép giá trị vào **mỗi parent đúng công thức**.

Ví dụ **sum giá trị mỗi occurrence** trên DAG có thể dùng memo kết quả của shared subtree rồi **cộng lại** ở mỗi đường parent; khác với **sum mỗi node duy nhất**, vốn chỉ tính node shared một lần. Không nên chọn visited hoặc memo chỉ vì muốn chạy nhanh nếu chưa chọn nghĩa cần tính.

## 29. Ba trạng thái khi duyệt DFS đồ thị

Trong các thuật toán có kiểm chu trình hướng, mỗi đỉnh có thể thuộc:

- **WHITE / UNVISITED**: chưa vào.
- **GRAY / ACTIVE**: đang nằm trên đường DFS hiện hành.
- **BLACK / FINISHED**: mọi cạnh từ đỉnh đó đã được xử lý.

~~~text
entry node:
  WHITE -> GRAY

finish node:
  GRAY -> BLACK

edge u -> v:
  v WHITE: duyệt sâu
  v GRAY : phát hiện cạnh quay về active path
  v BLACK: đã hoàn thành, có thể dùng kết quả memo
~~~

Đối với thuật toán DFS topo sort trên graph có hướng, gặp một cạnh tới **GRAY** là dấu hiệu chu trình hướng. Gặp cạnh tới **BLACK** không phải chu trình mới.

Một `Set visited` đơn giản chỉ biết «đã gặp»; nó **không đủ để phân biệt một node đang xử lý với node đã tính xong**, nên không đủ cho mọi thuật toán dynamic programming trên DAG.

### Điều cần chú ý khi dùng frame

Khi chuyển recursion sang loop, cờ `afterChildren` và stack các frame gần tương ứng với trạng thái **GRAY/BLACK**:

- Đẩy frame lần đầu → entry, node active.
- Đẩy/giữ continuation → còn chờ con.
- Xử lý frame cuối → node finished, lưu result.

Làm lộ **giai đoạn** của từng call giúp xử lý memoization và phát hiện cycle minh bạch hơn.

## 30. Tối ưu Fibonacci bằng đổi thuật toán, không chỉ đổi cú pháp

Đệ quy ngây thơ:

~~~java
static long fibNaive(int n) {
    if (n <= 1) {
        return n;
    }
    return fibNaive(n - 1) + fibNaive(n - 2);
}
~~~

Có cả vấn đề **số lời gọi tăng rất nhanh** (thời gian theo cấp số mũ) và **độ sâu stack** \(O(n)\).

Nếu chỉ mô phỏng toàn bộ call tree bằng stack tường minh, ta tránh call stack overflow nhưng **vẫn tính lặp lại các bài toán con**, nên chưa cải thiện độ phức tạp thời gian.

Một cách khác là dynamic programming với hai trạng thái:

~~~java
static java.math.BigInteger fibonacciLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    java.math.BigInteger previous =
        java.math.BigInteger.ZERO;
    java.math.BigInteger current =
        java.math.BigInteger.ONE;

    for (int i = 0; i < n; i++) {
        java.math.BigInteger next = previous.add(current);
        previous = current;
        current = next;
    }
    return previous;
}
~~~

Kết quả: `fib(0)=0`, `fib(1)=1`, `fib(2)=1`, `fib(10)=55`. Số bước cộng BigInteger là \(O(n)\); số biến tham chiếu phụ cố định, nhưng kích thước các số BigInteger tăng theo \(n\), nên chi phí bit và bộ nhớ lưu giá trị **không phải \(O(1)\) byte**.

**Hai thay đổi tách biệt:** *chuyển recursion sang loop* và *đổi từ recursion ngây thơ sang DP*. Đừng gộp chúng thành một tuyên bố mơ hồ rằng «mọi phép chuyển sang loop đều giảm độ phức tạp».

## 31. Backtracking: «thử – đi sâu – quay lui» phải có trạng thái

Một thuật toán sinh mọi tập con của danh sách:

~~~java
static void subsetsRecursive(
    List<String> items,
    int index,
    List<String> path,
    List<List<String>> output
) {
    if (index == items.size()) {
        output.add(List.copyOf(path));
        return;
    }

    // Không chọn phần tử này.
    subsetsRecursive(items, index + 1, path, output);

    // Chọn phần tử này.
    path.add(items.get(index));
    subsetsRecursive(items, index + 1, path, output);
    path.remove(path.size() - 1);
}
~~~

Mẫu **mutation cục bộ có rollback** xuất hiện rõ:

1. Thử nhánh **không chọn**.
2. Thêm phần tử vào `path`.
3. Thử nhánh **có chọn**.
4. **Xóa phần tử vừa thêm**, trả `path` về trạng thái ban đầu trước khi quay lên.

Nếu chuyển sang vòng lặp nhưng quên bước 4, những nhánh độc lập có thể làm nhiễm dữ liệu lẫn nhau.

## 32. Backtracking không đệ quy với frame ba giai đoạn

Đặt:

~~~java
record ChoiceFrame(int index, int stage) {}
~~~

Với `stage`:

~~~text
0 = chưa thử nhánh bỏ qua
1 = chuẩn bị thử nhánh chọn
2 = nhánh chọn xong; rollback path
~~~

Vòng lặp:

~~~java
static List<List<String>> subsetsIterative(
    List<String> items
) {
    java.util.Objects.requireNonNull(items, "items");
    Deque<ChoiceFrame> frames = new ArrayDeque<>();
    List<String> path = new java.util.ArrayList<>();
    List<List<String>> output = new java.util.ArrayList<>();

    frames.push(new ChoiceFrame(0, 0));

    while (!frames.isEmpty()) {
        ChoiceFrame frame = frames.pop();
        int index = frame.index();

        if (index == items.size()) {
            output.add(List.copyOf(path));
            continue;
        }

        if (frame.stage() == 0) {
            // Quay lại stage 1 sau khi xong nhánh bỏ qua.
            frames.push(new ChoiceFrame(index, 1));
            frames.push(new ChoiceFrame(index + 1, 0));
        } else if (frame.stage() == 1) {
            path.add(items.get(index));
            // Quay lại stage 2 sau nhánh chọn.
            frames.push(new ChoiceFrame(index, 2));
            frames.push(new ChoiceFrame(index + 1, 0));
        } else {
            // Stage 2: hoàn trả trạng thái path.
            path.remove(path.size() - 1);
        }
    }

    return List.copyOf(output);
}
~~~

Với `["A","B"]`, thứ tự theo recursive reference:

~~~text
[]
[B]
[A]
[A, B]
~~~

**Bất biến quan trọng:** trước khi một frame của một nhánh bắt đầu, `path` chứa **đúng các lựa chọn của ancestor đang active**. Stage 2 bảo đảm một lựa chọn được rollback sau khi nhánh tương ứng hoàn tất.

### Giới hạn nguồn lực

Với \(n\) phần tử, số tập con là \(2^n\). Dù không dùng Java call stack, **lưu toàn bộ output** vẫn tốn \(O(n2^n)\) phần tử trong trường hợp điển hình. Với \(n\) lớn, cần phương án stream/generator hoặc callback tiêu thụ từng kết quả và cơ chế dừng, chứ không chỉ đổi recursion sang loop.

## 33. Snapshot đường đi: vì sao không lưu trực tiếp path?

Phản mẫu:

~~~java
// SAI:
// output.add(path);
~~~

`path` là một `ArrayList` mutable được thêm/xóa liên tục. Nếu giữ cùng reference:

~~~text
output[0] ----+
output[1] ----+---> SAME mutable path
output[2] ----+
~~~

Khi backtracking kết thúc, các entry có thể cùng nhìn thấy `path` ở trạng thái cuối, thay vì trạng thái tại lúc sinh từng tập con.

Đúng:

~~~java
output.add(List.copyOf(path));
~~~

`List.copyOf` tạo snapshot cấu trúc. Với phần tử `String` bất biến, mỗi tập con có giá trị ổn định. Nếu path chứa các DTO mutable, cần chụp sâu theo hợp đồng.

Đây là một ví dụ **liên hệ giữa đệ quy, mutation cục bộ và dữ liệu bất biến**: mutation trong thuật toán có thể bao kín, còn giá trị trả ra phải không phụ thuộc các bước rollback về sau.

## 34. Cần frame gì trong search có cắt tỉa?

Một search phức tạp có thể cần:

~~~java
record SearchFrame(
    int depth,
    int nextChoiceIndex,
    long currentCost,
    boolean afterChild
) {}
~~~

Nhưng không nhất thiết mọi thông tin đều nằm trong record:

- **State theo nhánh**: path, choices, cost, visited candidates.
- **State toàn thuật toán**: best solution, số node đã duyệt, deadline.
- **Continuation**: nhánh tiếp theo, điểm cần rollback, trạng thái đã thử.

Nếu thuật toán có nhiều nhánh và pruning, hãy đặt tên giai đoạn **ENTER / EXPLORE_NEXT / BACKTRACK** thay vì magic numbers `0/1/2` khi việc đọc code bắt đầu khó.

~~~java
enum SearchStage {
    ENTER,
    EXPLORE_NEXT,
    BACKTRACK
}
~~~

**Đừng buộc bản dịch vòng lặp phải giống từng dòng của recursion**: mục tiêu là giữ cùng tập nghiệm, điều kiện cắt tỉa và thứ tự nếu đó là hợp đồng. Đôi khi một state machine đặt tên rõ ràng dễ hiểu hơn cặp stack khó giải thích.

## 35. Trampoline: một cách không dùng call stack sâu

*Trampoline* chuyển mỗi bước đệ quy thành một đối tượng mô tả **bước tiếp theo cần chạy**, rồi dùng một vòng lặp điều khiển:

~~~java
import java.util.function.Supplier;

sealed interface Bounce<T> permits Finished, More {
    Bounce<T> next();
    T answer();
}

record Finished<T>(T value) implements Bounce<T> {
    @Override
    public Bounce<T> next() { return this; }

    @Override
    public T answer() { return value; }
}

record More<T>(Supplier<Bounce<T>> continuation)
    implements Bounce<T> {
    @Override
    public Bounce<T> next() {
        return continuation.get();
    }

    @Override
    public T answer() {
        throw new IllegalStateException("Not finished");
    }
}
~~~

Bộ chạy:

~~~java
static <T> T trampoline(Bounce<T> first) {
    Bounce<T> state = first;
    while (state instanceof More<?>) {
        state = state.next();
    }
    return state.answer();
}
~~~

Một lời gọi «đệ quy» nhưng **không gọi sâu ngay**:

~~~java
static Bounce<java.math.BigInteger> sumBounce(
    long n,
    java.math.BigInteger acc
) {
    if (n == 0) {
        return new Finished<>(acc);
    }
    return new More<>(() ->
        sumBounce(
            n - 1,
            acc.add(java.math.BigInteger.valueOf(n))
        )
    );
}
~~~

Sử dụng:

~~~java
java.math.BigInteger result = trampoline(
    sumBounce(100_000L, java.math.BigInteger.ZERO)
);
~~~

**Điều kiện:** `n>=0`. `More` chỉ giữ một `Supplier`, không gọi `sumBounce` cho bước tiếp theo cho tới khi `trampoline` gọi `next()`. Vì mỗi bước hoàn tất rồi vòng lặp tiếp tục, không tích lũy 100.000 Java call frames.

### Đánh đổi của trampoline

- Cho phép giữ phong cách «mô tả bước kế tiếp bằng hàm».
- Có thể phát sinh rất nhiều object `More` và closure, làm tăng allocation/GC.
- Khó theo dõi hơn một `while` trực tiếp nếu thuật toán thực ra chỉ có vài biến trạng thái.
- Đối với recursion nhiều nhánh, trampoline có thể cần continuation hoặc stack phức tạp; nó **không tự tối ưu mọi cây recursion**.

**Khuyến nghị:** ưu tiên vòng lặp trực tiếp cho tail recursion đơn giản; cân nhắc trampoline khi muốn một abstraction chung cho các bước tính lười/continuations và chi phí được chấp nhận.

## 36. Explicit stack so với trampoline

| Tiêu chí | Vòng lặp + biến | Explicit stack | Trampoline |
|---|---|---|---|
| Thích hợp nhất | Tail recursion/state tuyến tính | Non-tail/nhánh/cây/DFS | Bước tiếp diễn dưới dạng hàm |
| Trạng thái | `current`, `acc` | Frame + value stack | `Done`/`More` và supplier |
| Call stack Java | Không tăng theo bước | Không tăng theo depth | Không tăng theo bước khi driver lặp |
| Heap | Thường ít | Theo số frame đang chờ | Có object callback/step |
| Dễ debug | Rất rõ với thuật toán đơn giản | Cần hiểu stage/stack | Cần hiểu trampoline protocol |
| Giữ thứ tự nhánh | Bằng cập nhật state | Bằng thứ tự push/continuation | Bằng chuỗi bước định nghĩa |
| Bẫy chính | Quên invariant/termination | Sai thứ tự pop và return | Tạo quá nhiều closure, gọi sớm |

**Chọn mô hình nào cũng phải giữ semantics**. Không có bảo đảm rằng một biến thể «functional hơn» sẽ nhanh hơn hoặc an toàn hơn trong mọi hệ thống.

## 37. Recursion và mô phỏng continuation

Một hàm đệ quy không đuôi:

~~~java
static String surround(int n) {
    if (n == 0) {
        return "X";
    }
    return "(" + surround(n - 1) + ")";
}
~~~

Lời gọi `surround(2)` cần **thực hiện một việc sau khi hàm con trả về**: thêm dấu `)`.

Ta có thể chuyển bằng biến trạng thái hai pha:

~~~java
static String surroundLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    StringBuilder builder = new StringBuilder();

    // Pha "đi xuống": in dấu mở.
    for (int i = 0; i < n; i++) {
        builder.append('(');
    }
    builder.append('X');

    // Pha "quay lên": in dấu đóng.
    for (int i = 0; i < n; i++) {
        builder.append(')');
    }
    return builder.toString();
}
~~~

Với một cấu trúc tuyến tính đều đặn, ta **không nhất thiết cần stack chứa từng dấu đóng**: số lượng continuation có thể nén thành `n`. Nhưng với cây không đều và lựa chọn khác nhau ở mỗi node, continuation phải lưu đủ thông tin để quay lại đúng nhánh.

**Đây là tư duy defunctionalization ở mức trực giác:** thay các «công việc còn chờ» vô hình bằng **dữ liệu giai đoạn** có thể kiểm soát.

## 38. Defunctionalization: biến continuation thành dữ liệu

Một continuation về mặt khái niệm là:

\[
k:R\rightarrow R'
\]

biểu diễn việc cần làm **sau khi một phép tính con trả kết quả \(R\)**. Trong recursion, JVM đang giữ vị trí gọi và biến cục bộ tương ứng.

Thay vì giữ continuation dưới dạng closure:

~~~java
// Ý tưởng:
// continuation = value -> value + currentNode
~~~

ta có thể dùng một kiểu dữ liệu:

~~~java
sealed interface PendingOp permits AddValue, MultiplyValue {}
record AddValue(long value) implements PendingOp {}
record MultiplyValue(long factor) implements PendingOp {}
~~~

Rồi một vòng lặp diễn giải:

~~~java
static long executePending(
    long initial,
    Deque<PendingOp> operations
) {
    long result = initial;
    while (!operations.isEmpty()) {
        PendingOp op = operations.pop();
        if (op instanceof AddValue plus) {
            result = Math.addExact(result, plus.value());
        } else if (op instanceof MultiplyValue times) {
            result = Math.multiplyExact(
                result, times.factor()
            );
        } else {
            throw new IllegalStateException("Unknown operation");
        }
    }
    return result;
}
~~~

**Điểm mạnh:** continuation giờ là **một giá trị dữ liệu có dạng rõ**, dễ inspect/log/test và có thể đưa qua một state machine. Nhưng phải lưu **thứ tự operations tương đương thứ tự unwind**; với cộng/nhân hỗn hợp, đảo thứ tự sẽ đổi kết quả.

## 39. Bảo toàn exception semantics

Đệ quy có thể ném exception từ một nhánh:

~~~java
static int recursiveDivide(int n) {
    if (n == 0) {
        throw new ArithmeticException("zero");
    }
    return 100 / n + recursiveDivide(n - 1);
}
~~~

Khi `n>=1`, lời gọi cuối sẽ ném ở `n==0`. Một bản lặp cố tình «bỏ qua n==0» rồi trả tổng không tương đương về **hợp đồng lỗi**, dù có vẻ trả một giá trị hữu ích.

Khi refactor, hãy kiểm:

- Base case **trả giá trị** hay **ném lỗi**?
- Lỗi từ nhánh trái có ngăn việc chạy nhánh phải không?
- Có bắt và chuyển exception thành một kiểu `Result` có chủ đích không?
- Có cleanup trong `finally` hay `try-with-resources` không?
- Lỗi số học như overflow có bị thay bằng wrap-around do đổi API không?

**Không bắt mọi `Exception` rồi trả 0** để vòng lặp «chạy tiếp» nếu đó không phải hợp đồng nghiệp vụ.

## 40. Tác dụng phụ làm thứ tự traversal trở thành một phần kết quả

Đệ quy:

~~~java
static void visit(Tree tree) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    System.out.println("enter " + node.value());
    visit(node.left());
    System.out.println("between " + node.value());
    visit(node.right());
    System.out.println("leave " + node.value());
}
~~~

Ba dấu mốc:

~~~text
ENTER   (preorder)
BETWEEN (inorder)
LEAVE   (postorder)
~~~

Một vòng lặp chỉ dùng `preorderIterative` không đủ mô phỏng **cả ba** lần log. Cần frame stage:

~~~text
Frame(node, ENTER)
Frame(node, BETWEEN)
Frame(node, LEAVE)
~~~

và đẩy các continuation theo thứ tự LIFO để thứ tự log đúng. Nếu những log/side effects thuộc hợp đồng, đổi thứ tự push là **thay đổi hành vi**, không chỉ thay đổi cách viết.

Trong thiết kế hàm, nên tách **traversal thuần** tạo ra chuỗi sự kiện có cấu trúc khỏi **imperative shell** thực hiện I/O khi khả thi.

## 41. Tài nguyên: stack tường minh không tự đóng file/socket

Một thuật toán đệ quy duyệt file có thể mở nhiều stream ở các mức khác nhau. Nếu chuyển sang vòng lặp với explicit stack, mọi tài nguyên còn mở vẫn phải được **đóng đúng lúc**.

~~~java
// Phác thảo phản mẫu:
// Deque<DirectoryStream<Path>> streams = new ArrayDeque<>();
// while (...) {
//     // Nếu chỉ pop stream nhưng không close, sẽ rò handle.
// }
~~~

Một quy tắc thực hành:

- Nếu có thể mở–đọc–đóng từng nguồn **trọn vẹn trong một lượt**, dùng `try-with-resources` ngay tại bước đó.
- Nếu frame giữ tài nguyên đang mở qua nhiều lượt, frame cần gắn **cleanup action** khi hoàn thành hoặc bị lỗi/hủy.
- Khi exception cắt ngang vòng lặp, phải cleanup **tất cả frame còn giữ tài nguyên**, không chỉ frame đang chạy.
- Đừng giả định dùng `Deque` hoặc `List.copyOf` làm tài nguyên tự được đóng.

Với `Files.walk`/`Files.list` trong Java, một `Stream` dựa trên I/O có thể cần đóng bằng `try-with-resources`. Quy tắc xử lý symlink, quyền truy cập và chu trình thư mục cần đặc tả; không «duyệt vô hạn» theo các đường liên kết.

**Ranh giới:** thuật toán traversal thuần trên **snapshot cây/graph bất biến** không cần xử lý tài nguyên I/O trong từng node. Việc đọc filesystem/database nên ở shell, nơi exception và cleanup có hợp đồng tường minh.

## 42. Cancellation, deadline và ngân sách bước

Với recursion sâu, người gọi khó chèn một điểm kiểm hủy ở giữa nhiều cấp nếu thiết kế ban đầu không có. Vòng lặp tường minh cho phép thêm cơ chế kiểm theo mỗi lượt:

~~~java
static long boundedLoop(long n, long maxSteps) {
    if (n < 0 || maxSteps < 0) {
        throw new IllegalArgumentException();
    }
    long acc = 0;
    long steps = 0;

    while (n > 0) {
        if (steps >= maxSteps) {
            throw new IllegalStateException(
                "Step budget exceeded"
            );
        }
        acc = Math.addExact(acc, n);
        n--;
        steps++;
    }
    return acc;
}
~~~

Ở đây `maxSteps` là **ngân sách thuật toán**, không phải timeout thực. Nếu cần deadline/cancel:

- Đọc thời gian hoặc cancellation token ở **imperative shell/driver**.
- Kiểm đủ thường xuyên để phản hồi phù hợp.
- Quyết định có trả **partial result** hay ném lỗi rõ ràng.
- Cleanup các tài nguyên đang mở và không công bố output chưa hoàn tất như kết quả thành công.

Một phép tính thuần về dữ liệu có thể giữ ở core; logic deadline/cancel là dependency có yếu tố thời gian hoặc state phải được làm rõ.

## 43. Bài toán đánh giá biểu thức: một ví dụ non-tail điển hình

Xét biểu thức:

\[
(5+2)\times(-3)=-21.
\]

Ta mô hình một **AST** (*abstract syntax tree*):

~~~text
         Times
        /     \
      Plus    Negate
     /   \       \
    5     2       3
~~~

Những node:

- `Num(value)` là số.
- `Plus(left,right)` tính cộng.
- `Times(left,right)` tính nhân.
- `Negate(child)` đổi dấu.

Hàm đệ quy:

~~~java
static BigInteger evalRecursive(Expr expr) {
    if (expr instanceof Num num) {
        return num.value();
    }
    if (expr instanceof Plus plus) {
        return evalRecursive(plus.left())
            .add(evalRecursive(plus.right()));
    }
    if (expr instanceof Times times) {
        return evalRecursive(times.left())
            .multiply(evalRecursive(times.right()));
    }
    if (expr instanceof Negate neg) {
        return evalRecursive(neg.child()).negate();
    }
    throw new IllegalStateException("Unknown expression");
}
~~~

Đây là **đệ quy không đuôi**: sau khi tính con, hàm cần `add`, `multiply` hoặc `negate`. Muốn đổi sang vòng lặp, ta phải bảo toàn **toán tử đang chờ**, **thứ tự con** và **các kết quả con đã tính**.

## 44. Thiết kế AST bất biến để dễ suy luận

Java 17 có `sealed interface` và `record`:

~~~java
sealed interface Expr permits Num, Plus, Times, Negate {}

record Num(BigInteger value) implements Expr {}
record Plus(Expr left, Expr right) implements Expr {}
record Times(Expr left, Expr right) implements Expr {}
record Negate(Expr child) implements Expr {}
~~~

Trong chương trình hoàn chỉnh, mỗi constructor sẽ validate không null. Các record này giữ **value objects bất biến**. Nếu tạo AST từ parser ngoài, **parser** chịu trách nhiệm bảo vệ cấu trúc hữu hạn/không chu trình hoặc trả lỗi phù hợp.

Thay vì:

~~~java
// Sau khi parse:
// expr.left = anotherExpression; // Mutation bị cấm.
~~~

ta dựng một root AST mới khi muốn sửa biểu thức. Điều này cho phép cả evaluator đệ quy và lặp cùng đọc **một AST ổn định** mà không phụ thuộc trạng thái bên ngoài.

### Cạm bẫy với equals trên AST rất sâu

`record.equals` của một cấu trúc lồng nhau có thể đi đệ quy qua các component. **Đổi evaluator sang vòng lặp không tự làm `equals`/`toString` của AST sâu trở nên stack-safe**. Trong kiểm thử dữ liệu sâu, so kết quả `BigInteger` thay vì in hoặc so cấu trúc AST cực sâu bằng phương thức đệ quy.

## 45. Frame cho AST: entry và combine

Một frame có dạng:

~~~java
record EvalFrame(Expr expression, boolean combine) {}
~~~

Ý nghĩa:

~~~text
EvalFrame(node, false)
   -> chưa đánh giá con
   -> đẩy continuation EvalFrame(node, true)
   -> đẩy các con theo thứ tự ngược trên work stack

EvalFrame(node, true)
   -> mọi con đã xong
   -> pop giá trị con từ value stack
   -> thực thi toán tử
   -> push kết quả node
~~~

Với node hai con, thứ tự push:

~~~text
push combine(parent)
push enter(right)
push enter(left)

pop enter(left)
... tính trái ...
pop enter(right)
... tính phải ...
pop combine(parent)
~~~

Với node một con như `Negate`, chỉ có một phép gọi con. Với `Num`, base case đẩy giá trị trực tiếp. Đây là phép **chuyển call stack ngầm sang hai cấu trúc dữ liệu tường minh**:

- `work` nhớ các lệnh chưa thực hiện.
- `values` nhớ các kết quả đã trả về.

## 46. Mã Java 17 độc lập: RecursionToIterationLab

Đặt code dưới vào `RecursionToIterationLab.java` khi tự thực hành. Nó có:

- AST bất biến bằng `sealed interface`/`record`.
- Evaluator **đệ quy** làm reference cho các input nông.
- Evaluator **vòng lặp** dùng frame và value stack.
- Test giá trị và trường hợp nhánh con không giao hoán về cấu trúc.
- Một cây `Negate` rất sâu để minh họa vòng lặp không cần call stack sâu.

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

public final class RecursionToIterationLab {
    private RecursionToIterationLab() {}

    sealed interface Expr
        permits Num, Plus, Times, Negate {}

    record Num(BigInteger value) implements Expr {
        Num {
            Objects.requireNonNull(value, "value");
        }
    }

    record Plus(Expr left, Expr right) implements Expr {
        Plus {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Times(Expr left, Expr right) implements Expr {
        Times {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Negate(Expr child) implements Expr {
        Negate {
            Objects.requireNonNull(child, "child");
        }
    }

    // Reference model: chỉ dùng cho cây không quá sâu.
    static BigInteger recursive(Expr expr) {
        Objects.requireNonNull(expr, "expr");
        if (expr instanceof Num num) {
            return num.value();
        }
        if (expr instanceof Plus plus) {
            return recursive(plus.left())
                .add(recursive(plus.right()));
        }
        if (expr instanceof Times times) {
            return recursive(times.left())
                .multiply(recursive(times.right()));
        }
        if (expr instanceof Negate negative) {
            return recursive(negative.child()).negate();
        }
        throw new IllegalStateException("Unknown AST node");
    }

    // false = enter node; true = combine child results.
    record Frame(Expr expr, boolean combine) {}

    static BigInteger iterative(Expr root) {
        Objects.requireNonNull(root, "root");

        Deque<Frame> work = new ArrayDeque<>();
        Deque<BigInteger> values = new ArrayDeque<>();

        work.push(new Frame(root, false));

        while (!work.isEmpty()) {
            Frame frame = work.pop();
            Expr expr = frame.expr();

            if (expr instanceof Num number) {
                values.push(number.value());
                continue;
            }

            if (!frame.combine()) {
                // Giữ việc còn chờ sau khi các con trả kết quả.
                work.push(new Frame(expr, true));

                if (expr instanceof Negate negative) {
                    work.push(new Frame(
                        negative.child(), false
                    ));
                } else if (expr instanceof Plus plus) {
                    work.push(new Frame(
                        plus.right(), false
                    ));
                    work.push(new Frame(
                        plus.left(), false
                    ));
                } else if (expr instanceof Times times) {
                    work.push(new Frame(
                        times.right(), false
                    ));
                    work.push(new Frame(
                        times.left(), false
                    ));
                } else {
                    throw new IllegalStateException(
                        "Unknown AST node"
                    );
                }
                continue;
            }

            // Children have been evaluated; combine on return.
            if (expr instanceof Negate) {
                BigInteger childValue = values.pop();
                values.push(childValue.negate());
            } else if (expr instanceof Plus) {
                BigInteger rightValue = values.pop();
                BigInteger leftValue = values.pop();
                values.push(leftValue.add(rightValue));
            } else if (expr instanceof Times) {
                BigInteger rightValue = values.pop();
                BigInteger leftValue = values.pop();
                values.push(leftValue.multiply(rightValue));
            } else {
                throw new IllegalStateException(
                    "Unknown AST operator"
                );
            }
        }

        if (values.size() != 1) {
            throw new IllegalStateException(
                "Unbalanced evaluation frames"
            );
        }
        return values.pop();
    }

    static Expr num(long value) {
        return new Num(BigInteger.valueOf(value));
    }

    static Expr deepNegations(Expr initial, int depth) {
        Objects.requireNonNull(initial, "initial");
        if (depth < 0) {
            throw new IllegalArgumentException("depth < 0");
        }
        Expr current = initial;
        for (int i = 0; i < depth; i++) {
            current = new Negate(current);
        }
        return current;
    }

    static void check(
        String label,
        BigInteger expected,
        BigInteger actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        // (5 + 2) * (-3) = -21
        Expr small = new Times(
            new Plus(num(5), num(2)),
            new Negate(num(3))
        );

        check("recursive small", BigInteger.valueOf(-21),
            recursive(small));
        check("iterative small", recursive(small),
            iterative(small));

        // 10 * 3 + (-(7 + 2)) = 21
        Expr mixed = new Plus(
            new Times(num(10), num(3)),
            new Negate(new Plus(num(7), num(2)))
        );
        check("mixed", BigInteger.valueOf(21),
            iterative(mixed));
        check("reference mixed", recursive(mixed),
            iterative(mixed));

        // Xây chuỗi rất sâu bằng vòng lặp.
        Expr deep = deepNegations(num(7), 50_000);
        check("even-depth negations", BigInteger.valueOf(7),
            iterative(deep));

        // KHÔNG gọi recursive(deep):
        // Java không bảo đảm TCO, có thể StackOverflowError.

        System.out.println("All AST checks passed");
    }
}
~~~

### Vì sao chương trình này không cần Java call stack sâu?

`iterative` không gọi lại chính nó. Nó dùng:

~~~text
while (!work.isEmpty()) {
    pop một frame;
    đẩy các việc con/continuation hoặc ghép kết quả;
}
~~~

Với chuỗi `Negate` sâu:

- `work` chứa các marker `Negate` đang chờ kết quả con.
- `values` nhận một `Num(7)` rồi lần lượt áp dụng `negate()` khi unwind.
- Không phải gọi 50.000 method `recursive` lồng nhau.

**Quan trọng:** stack **tường minh trên heap** vẫn cần \(O(h)\) frame cho độ sâu \(h\); đó là cách đổi **nơi quản lý state**, không phải xóa hoàn toàn chi phí lưu continuation.

## 47. Độ phức tạp của evaluator AST

Với AST cây có \(n\) node và chiều cao \(h\):

| Phiên bản | Thời gian traversal | Bộ nhớ bổ sung do traversal |
|---|---|---|
| Đệ quy | \(O(n)\) lần thăm node | \(O(h)\) Java call frames |
| Iterative frame + values | \(O(n)\) lần thăm node/frame | \(O(h)\) frame/value stack trên heap |

**Chi phí số học** tách riêng: `BigInteger.add` và `multiply` phụ thuộc độ dài bit của toán hạng, vì thế thời gian thực tế không chỉ là \(O(n)\) đối với biểu thức sinh các số rất lớn.

Đối với một **DAG** dùng chung AST nodes, cả hai phiên bản trên có thể duyệt **cùng node nhiều lần** theo số lần tham chiếu. Nếu cần hiệu năng trên DAG, cần memoization rõ nghĩa, xử lý node đang active và phân biệt với bài toán cây.

### Bộ nhớ trả về

Một evaluator chỉ trả một `BigInteger` cuối cùng có thể bỏ các giá trị con sau khi combine. Nếu thay bằng thuật toán xây **bản sao AST** hoặc danh sách mọi node, bộ nhớ output có thể là \(O(n)\), độc lập với stack traversal.

## 48. Kiểm invariant của hai stack trong evaluator

Một invariant thực hành:

1. Mỗi `Frame(expr,false)` mô tả **một node chưa bắt đầu xử lý**.
2. Mỗi `Frame(expr,true)` mô tả **một phép toán đang chờ kết quả con**.
3. `values` giữ kết quả của những subtree đã hoàn thành nhưng chưa được parent tiêu thụ.
4. Với một root AST hợp lệ, khi hết `work` phải còn **chính xác một giá trị** trên `values`.

Trong mỗi bước:

- `Num` hoàn thành và push một value.
- `Negate` push một node con trước, combine sau.
- `Plus`/`Times` push hai con theo thứ tự **phải trước, trái sau**, rồi combine khi cả hai xong.
- Một combine lấy số kết quả con cần thiết và trả **một** giá trị thay thế.

Kiểm `values.size() == 1` ở cuối **không thay thế** kiểm tính đúng mọi phép toán, nhưng giúp phát hiện lỗi cân bằng frame/result.

### Một thay đổi có thể phá correctness

~~~java
// Sai nếu toán tử quan tâm thứ tự:
// BigInteger leftValue = values.pop();  // Thực ra là right.
// BigInteger rightValue = values.pop(); // Thực ra là left.
~~~

Ví dụ hiện chỉ có cộng/nhân nên lỗi đảo trái/phải **có thể bị che** bởi tính giao hoán. Nếu thêm `Minus` hoặc `Divide`, test biểu thức `10 - 3` sẽ giúp phát hiện ngay. Đây là một lý do dùng **bài kiểm không giao hoán** khi xác minh một engine có frame/value stack.

## 49. Mở rộng AST bằng phép trừ: không đảo kết quả con

Nếu thêm:

~~~java
// Trong sealed interface Expr, bổ sung Minus vào permits.
record Minus(Expr left, Expr right) implements Expr {
    Minus {
        java.util.Objects.requireNonNull(left);
        java.util.Objects.requireNonNull(right);
    }
}
~~~

Thì ở **entry** của `Minus` push:

~~~java
// work.push(new Frame(expr, true));
// work.push(new Frame(minus.right(), false));
// work.push(new Frame(minus.left(), false));
~~~

Ở **combine**:

~~~java
// BigInteger right = values.pop();
// BigInteger left = values.pop();
// values.push(left.subtract(right));
~~~

Kết quả:

\[
10-3=7,\qquad 3-10=-7.
\]

**Đây là hướng dẫn mở rộng, không phải đoạn mã hoàn chỉnh của `RecursionToIterationLab`** vì cần cập nhật cả `permits`, recursive reference, nhánh entry và nhánh combine. Không nên chèn riêng một `record Minus` ngoài `permits` rồi cho rằng sealed hierarchy đã đầy đủ.

## 50. Không chuyển thành vòng lặp một cách máy móc

Một đệ quy trên cây nhỏ:

~~~java
static int depth(Tree tree) {
    if (tree instanceof Empty) {
        return 0;
    }
    Branch b = (Branch) tree;
    return 1 + Math.max(depth(b.left()), depth(b.right()));
}
~~~

rất gần định nghĩa toán học và dễ đọc. Chỉ nên đổi sang explicit stack nếu:

- Độ sâu không được kiểm soát, có nguy cơ stack overflow.
- Cần hỗ trợ cancellation, bước dừng hay tracing frame rõ.
- Cần duyệt nhiều node với state phức tạp theo policy.
- Muốn kiểm soát allocation/stack và profiling ủng hộ.
- Thuật toán vốn có thể tối ưu bằng DP/accumulator mà đệ quy đang che mất.

Với cây nhỏ, độ sâu đã giới hạn và thuật toán đệ quy dễ chứng minh, giữ đệ quy có thể là lựa chọn **đúng và dễ bảo trì**.

## 51. Thiết kế test oracle: kiểm trên đầu vào nhỏ trước

Một chiến lược kiểm chứng:

~~~text
Đầu vào nhỏ, có thể suy tay
       |
       +-> Reference recursive result
       |
       +-> Iterative result
       |
       v
So equality và invariant

Đầu vào rất sâu
       |
       +-> Chỉ gọi iterative
       +-> So với oracle đóng/công thức, không gọi recursive
~~~

Vì thuật toán đệ quy có thể tràn stack ở độ sâu lớn, **không** dùng recursion sâu làm oracle cho test depth cực hạn. Hãy đối chiếu bằng kết quả tính tay/công thức phù hợp hoặc một thuật toán độc lập.

Đối với `RecursionToIterationLab`, test nhỏ:

~~~java
static void testShallowAST() {
    Expr expression = new Times(
        new Plus(num(5), num(2)),
        new Negate(num(3))
    );

    check("expected", BigInteger.valueOf(-21),
        iterative(expression));
    check("reference", recursive(expression),
        iterative(expression));
}
~~~

Đặt đoạn test trong lớp `RecursionToIterationLab`, dùng các nested types và methods đã định nghĩa ở mục 46.

## 52. Test cây rỗng, một node, lệch trái, cân bằng

Với kiểu `Tree` và các phép duyệt:

~~~java
Tree empty = new Empty();

Tree singleton = new Branch(
    7L, new Empty(), new Empty()
);

Tree skewed = new Branch(
    1L,
    new Branch(
        2L,
        new Branch(3L, new Empty(), new Empty()),
        new Empty()
    ),
    new Empty()
);
~~~

Kết quả:

| Cây | Preorder | Inorder | Postorder |
|---|---|---|---|
| Empty | `[]` | `[]` | `[]` |
| Một node 7 | `[7]` | `[7]` | `[7]` |
| Lệch trái 1→2→3 | `[1,2,3]` | `[3,2,1]` | `[3,2,1]` |

Với cây cân bằng ở phần 15:

~~~text
Preorder : [5,2,9,1,4]
Inorder  : [2,5,1,9,4]
Postorder: [2,1,4,9,5]
Sum      : 21
~~~

**Điểm kiểm quan trọng:** mỗi phép duyệt giữ **đúng thứ tự riêng**; một thuật toán lặp có thể chứa đủ node nhưng vẫn sai do push con trái/phải ở vị trí ngược.

## 53. Test graph có chu trình và cạnh chéo

Ví dụ:

~~~java
Map<String, List<String>> graph = Map.of(
    "A", List.of("B", "C"),
    "B", List.of("D", "C"),
    "C", List.of("A"),
    "D", List.of()
);
~~~

Graph có chu trình `A -> C -> A` và cạnh chéo `B -> C`.

Với `dfsWithFrames(graph,"A")`:

~~~text
preorder : [A, B, D, C]
postorder: [D, C, B, A]
~~~

Giải thích:

1. Vào A, chọn B (neighbor đầu).
2. Vào B, chọn D, D không có con và kết thúc.
3. Quay B, vào C; C thấy A đã visited nên kết thúc.
4. Kết thúc B, quay A; C đã visited nên không vào lại.
5. Kết thúc A.

**Test riêng** `dfsReachable` với visited-on-pop không cần cho **cùng thứ tự** trên mọi graph; chỉ yêu cầu **cùng tập node reachable** nếu API đó không hứa thứ tự recursive DFS chính xác.

## 54. Test bất biến về tập kết quả khi chuyển backtracking

Với input:

~~~java
List<String> input = List.of("A", "B");
~~~

Recursive và iterative phải cho:

~~~text
[]
[B]
[A]
[A, B]
~~~

Lưu ý: `List.of()` mô tả tập con rỗng, còn `List.copyOf(path)` tạo snapshot tại thời điểm lá được thăm.

Một test:

~~~java
static void verifySubsets() {
    List<String> input = List.of("A", "B");
    List<List<String>> expected = List.of(
        List.of(),
        List.of("B"),
        List.of("A"),
        List.of("A", "B")
    );

    if (!expected.equals(subsetsIterative(input))) {
        throw new AssertionError(
            "Wrong output order or backtracking"
        );
    }
}
~~~

**Nếu mục tiêu chỉ là tập các tập con**, thứ tự xuất ra có thể không quan trọng; nhưng nếu đang **mô phỏng chính xác recursive reference**, test thứ tự giúp bắt lỗi stage/continuation.

### Input trùng lặp

Với `["A","A"]`, thuật toán đang sinh **tập con theo vị trí**, nên có thể có các output trùng nhau theo `List.equals`. Nếu bài toán yêu cầu **tập con duy nhất theo giá trị**, phải thêm chính sách deduplication, không coi đó là lỗi chuyển sang vòng lặp.

## 55. Randomized/property-based testing

Với một generator sinh AST nhỏ có giới hạn độ sâu:

~~~text
generate(depth):
  if depth==0: Num(số nhỏ)
  else:
    chọn ngẫu nhiên một trong:
      Num
      Negate(generate(depth-1))
      Plus(generate(depth-1),generate(depth-1))
      Times(generate(depth-1),generate(depth-1))
~~~

Với mỗi AST hữu hạn:

\[
recursive(expr)=iterative(expr).
\]

Những property khác:

- Cây có \(n\) Branch → preorder/inorder/postorder đều có đúng \(n\) phần tử.
- Cây có mọi value không âm → sum kết quả không âm.
- Với cây rỗng → sum bằng 0.
- Với graph hữu hạn → DFS với visited trả không quá \(V\) đỉnh duy nhất.
- Với backtracking \(n\) mục → tạo \(2^n\) tập con **theo index**, nếu \(n\) đủ nhỏ để test.
- Với `sumToChecked` trên input không tràn → bằng reference số học.

**Không tự suy property sai**: sum trên DAG có shared node có thể đếm một subtree nhiều lần nếu semantics là occurrence. Và property của toán tử cần xét overflow/precision của kiểu số.

## 56. Test giới hạn độ sâu và ngân sách tài nguyên

Lần lượt thử:

1. Độ sâu 0, 1, 2.
2. Độ sâu vài trăm.
3. Độ sâu 10.000.
4. Độ sâu 50.000 hoặc hơn nếu môi trường cho phép.

**Không suy rằng mọi VM đều xử lý cùng một depth với cùng chi phí**. Một AST gồm 50.000 node có thể vừa với heap này nhưng không vừa với heap khác. Và phép toán sinh số BigInteger khổng lồ có thể khiến chi phí arithmetic áp đảo chi phí traversal.

Test sâu nên có:

- Giới hạn heap/deadline hợp lý trong môi trường test.
- Không in `toString()` của toàn bộ AST sâu.
- Không gọi `record.equals` đệ quy qua toàn cấu trúc sâu.
- Không cố catch `StackOverflowError` như một phương pháp kiểm chứng chính của phiên bản recursive.
- Oracle độc lập như tính chẵn/lẻ số lớp `Negate`.

## 57. Kiểm thứ tự khi toán tử không giao hoán

Thêm một phép `Minus(left,right)` theo hướng dẫn mục 49 và test:

~~~text
10 - 3 = 7
3 - 10 = -7
10 - (3 - 2) = 9
(10 - 3) - 2 = 5
~~~

Đây là cách kiểm chính xác:

- Frame con **trái** phải chạy trước theo reference.
- Khi unwind, giá trị **phải** phải pop trước từ value stack.
- Kết quả `left.subtract(right)` không thể bị đảo.

**Bẫy:** nếu chỉ test `Plus`/`Times`, bug đảo hai kết quả con có thể qua test vì hai toán tử này giao hoán trên các số nguyên, che lấp lỗi thứ tự.

## 58. Khi cần so hiệu ứng, dùng trace thay vì console trực tiếp

Để xác minh traversal có entry/exit đúng thứ tự, ta có thể thu các sự kiện **cục bộ**:

~~~java
record Event(String phase, long nodeValue) {}

List<Event> trace = new java.util.ArrayList<>();

// Khi vào node:
// trace.add(new Event("ENTER", node.value()));

// Sau nhánh trái:
// trace.add(new Event("BETWEEN", node.value()));

// Sau nhánh phải:
// trace.add(new Event("LEAVE", node.value()));
~~~

Sau khi thuật toán hoàn thành, trả `List.copyOf(trace)` và so với reference recursive. Cách này kiểm được **thứ tự quan sát** mà không buộc test phụ thuộc stdout hoặc gọi I/O trên mỗi node.

Trong ứng dụng thật, nếu traversal thực hiện I/O/sửa database thì còn cần test **lỗi giữa chừng và rollback/cleanup**. Thu event trong một local list không chứng minh các hiệu ứng ngoài được tự động transaction hóa.

## 59. Hiệu năng thực tế: call stack, heap và locality

Thứ tự lớn thường giúp dự đoán xu hướng nhưng không đủ để chọn implementation:

| Kỹ thuật | Chi phí thường gặp | Điều cần đo |
|---|---|---|
| Recursion | Call frame, method calls, độ sâu | Stack depth, latency, stack overflow risk |
| While + scalar state | Ít allocation mới | CPU, loop invariant, overflow |
| `ArrayDeque<Frame>` | Object frame, bộ nhớ heap, indirection | Allocation rate, GC, peak heap |
| Manual primitive arrays | Ít object, quản lý chỉ số thủ công | Readability, bounds, correctness |
| Trampoline | Supplier/step objects | Allocation, GC, JIT inline |
| Memoized DAG | Cache kết quả/node | Key semantics, memory retention |
| Dynamic programming | Lưu trạng thái theo recurrence | Tính đúng miền, bit complexity |

Nếu dữ liệu luôn nông, recursion có thể rõ hơn và đủ nhanh. Nếu độ sâu không giới hạn theo đầu vào ngoài, explicit stack hoặc DP có thể là giải pháp ổn định hơn.

**Không khẳng định** «vòng lặp luôn nhanh hơn»: JIT, escape analysis, branch prediction, cấu trúc dữ liệu, số phép cấp phát và kích thước payload đều ảnh hưởng.

## 60. Bảng quyết định khi chuyển đệ quy

| Dạng bài toán | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tail recursion một nhánh, vài biến | `while` + accumulator | Giữ state đơn giản, không cần frame |
| Recursion tổng hợp cây nhỏ, depth giới hạn | Có thể giữ recursion | Gần định nghĩa, dễ chứng minh |
| Cây sâu, preorder | `Deque<Tree>` | Không cần giữ giá trị trả về |
| Cây sâu, inorder | `Deque<Ancestor>` + con trỏ current | Nhớ điểm quay lại parent |
| Cây sâu, postorder | Marker/frame `afterChildren` | Xử lý parent sau các con |
| AST tính giá trị hai con | Work frames + value stack | Mô phỏng return values |
| Graph có chu trình | DFS frames + visited / active set | Đảm bảo kết thúc, kiểm cycle |
| DAG shared nodes | Memo + state active/finished | Không tính lại nếu semantics cho phép |
| Backtracking có rollback | Frame stage + mutable path cục bộ | Ghi nhớ nhánh và cleanup |
| Fibonacci ngây thơ | DP/iterative recurrence | Giảm cả số phép tính lặp |
| API muốn continuation như giá trị | Trampoline | Tách bước tính khỏi driver |
| Filesystem/resource graph | Driver lặp + cleanup rõ | Giới hạn stack và quản lý tài nguyên |

## 61. Những ngộ nhận thường gặp

| Ngộ nhận | Điều đúng |
|---|---|
| «Cứ có recursion là sai» | Recursion phù hợp cấu trúc nhỏ, depth giới hạn |
| «Java tự tối ưu mọi tail call» | Không có bảo đảm tail-call elimination |
| «Đổi return thành while là xong» | Cần giữ continuation và kết quả con |
| «Explicit stack làm bộ nhớ \(O(1)\)» | Với recursion nhiều nhánh có thể vẫn \(O(h)\) |
| «LIFO/FIFO chỉ là cú pháp» | Đổi DFS thành BFS sẽ đổi thứ tự/mục tiêu |
| «Postorder giống preorder» | Postorder phải xử lý parent sau con |
| «Push trái trước sẽ pop trái trước» | Stack LIFO: push phải trước để pop trái trước |
| «Hai kết quả con pop theo thứ tự trái, phải» | Nếu duyệt trái rồi phải, top là phải |
| «Cộng đúng là chứng minh thứ tự đúng» | Cộng giao hoán có thể che lỗi đảo con |
| «visited luôn làm đệ quy đúng hơn» | Có thể đổi semantics đếm occurrence của DAG |
| «Đã visited đồng nghĩa đã tính xong» | Cần phân biệt GRAY và BLACK cho một số thuật toán |
| «Tự đổi sang stack là không cần kiểm cycle» | Graph có chu trình vẫn có thể lặp vô hạn |
| «Không đệ quy thì Fibonacci chắc chắn \(O(n)\)» | Mô phỏng call tree vẫn có thể exponential |
| «Backtracking có thể bỏ rollback» | Path sẽ chứa dữ liệu từ nhánh khác |
| «Lưu path trực tiếp là snapshot» | Mutable alias làm output bị thay đổi |
| «Trampoline miễn phí cấp phát» | Có thể tạo nhiều step/supplier objects |
| «Lặp bỏ qua exception là tương đương» | Thay đổi error semantics |
| «Frame marker không cần xét I/O» | Thứ tự và cleanup là một phần hợp đồng |
| «Có while là đủ an toàn cho input ngoài» | Cần kiểm budget, depth, overflow, memory |
| «Vòng lặp lúc nào cũng nhanh hơn» | Cần profiling và benchmark phù hợp |

## 62. Bài tập vận dụng

**Bài 1 — Phân loại đệ quy.** Hàm `return n + sum(n - 1)` và hàm `return sum(n - 1, acc + n)` khác nhau ở vị trí đuôi thế nào?

**Bài 2 — Call frame.** Với `sumTo(3)`, mỗi frame đang giữ những thông tin gì cần dùng sau khi hàm con trả về?

**Bài 3 — Chuyển tail recursion.** Chuyển `sumTail(n,acc)` thành `while`, xác định biến trạng thái, tiền điều kiện và kết quả khi `n=5`, `acc=0`.

**Bài 4 — Chứng minh invariant.** Đối với vòng lặp tính tổng `1..N`, viết invariant liên hệ `acc` và `current`. Chứng minh sơ bộ khởi tạo/bảo toàn/kết thúc.

**Bài 5 — Overflow.** Tại sao `acc += current` có thể âm thầm sai khi tổng vượt `long`? Nêu phương án báo lỗi và giới hạn tài nguyên.

**Bài 6 — Factorial.** Viết giai thừa bằng `BigInteger` và một vòng lặp. Kiểm `0!`, `1!` và `5!`.

**Bài 7 — Điều kiện biên for loop.** Vì sao `for(int i=2;i<=n;i++)` có rủi ro khi `n==Integer.MAX_VALUE`? Đề xuất cách tránh overflow của biến đếm.

**Bài 8 — Euclid.** Chuyển `gcd(a,b)=gcd(b,a%b)` thành `while`. Xác định invariant và kết quả `gcd(54,24)`.

**Bài 9 — Phân biệt tài nguyên.** Đổi recursion thành `Deque<Frame>` có chắc làm bộ nhớ phụ từ \(O(h)\) thành \(O(1)\) không? Giải thích.

**Bài 10 — Điều kiện kết thúc.** Một hàm đệ quy cứ gọi lại chính nó với cùng tham số, không có base case đạt được. Đổi thành `while` có tự làm nó kết thúc không?

**Bài 11 — Preorder.** Với cây gốc 5, con trái 2, con phải 9 có con 1 và 4, cho thứ tự preorder. Vì sao phải push con phải trước?

**Bài 12 — Inorder.** Chuyển thứ tự **trái–node–phải** thành vòng lặp. Stack `ancestors` cần nhớ dữ liệu gì?

**Bài 13 — Postorder.** Tại sao chỉ pop node rồi `out.add(node)` không thể là postorder? Nêu cách thêm frame `afterChildren`.

**Bài 14 — Hai kết quả con.** Khi duyệt trái rồi phải bằng stack LIFO, kết quả nào nằm trên đỉnh `values`? Trong node phép trừ cần pop như thế nào?

**Bài 15 — Marker.** Với `Frame(node,false)` và `Frame(node,true)`, cờ `true` tượng trưng cho điều gì trong mô phỏng call stack?

**Bài 16 — State machine.** Một frame chứa `stage=0/1/2` cho node có hai con. Mỗi stage cần làm công việc gì?

**Bài 17 — DAG.** Một node con được hai parent cùng tham chiếu. Nếu sum theo **mỗi occurrence** và nếu sum theo **mỗi node duy nhất**, kết quả xử lý node shared khác nhau thế nào?

**Bài 18 — Chu trình.** Graph `A->B->C->A` làm một DFS không visited ra sao? Vòng lặp phải thêm cấu trúc gì?

**Bài 19 — Gray và black.** Khi phát hiện cycle trên directed graph, vì sao phân biệt node **ACTIVE** với node đã **FINISHED**?

**Bài 20 — DFS order.** Tại sao DFS đánh dấu visited lúc pop có thể khác recursive DFS đánh dấu lúc vào node khi graph có cạnh chéo?

**Bài 21 — Frame láng giềng.** Định nghĩa một `DfsFrame(node,nextNeighborIndex)` để mô phỏng recursive DFS. Khi nào frame được pop?

**Bài 22 — BFS.** Đổi từ `push/pop` thành `addLast/removeFirst` làm traversal đổi theo cách nào? BFS ưu tiên mục tiêu nào trong graph không trọng số?

**Bài 23 — Fibonacci.** Mô phỏng toàn bộ recursive call tree bằng explicit stack có tự giảm thời gian từ exponential xuống \(O(n)\) không? Làm cách nào thật sự giảm phép tính lặp?

**Bài 24 — Backtracking.** Với `["A","B"]`, liệt kê mọi tập con **theo chỉ số** theo thứ tự skip-first. Giải thích stage nào rollback `path`.

**Bài 25 — Mutable alias.** Vì sao `output.add(path)` sai nếu `path` là một list mutable tiếp tục được backtrack? Viết cách chụp output đúng.

**Bài 26 — Ngân sách nghiệm.** Sinh tất cả tập con của 40 phần tử bằng vòng lặp và lưu toàn bộ output có còn vấn đề gì, dù không có stack overflow?

**Bài 27 — Trampoline.** Phân biệt tạo `new More<>(() -> nextStep())` với gọi `nextStep()` trực tiếp trong recursion.

**Bài 28 — Continuation dữ liệu.** Viết một kiểu `PendingOp` biểu diễn «cộng một số sau khi con trả về» và giải thích cách vòng lặp sử dụng.

**Bài 29 — Exception.** Một hàm recursive ném exception khi gặp node không hợp lệ. Một bản loop chỉ bỏ qua node đó có còn tương đương không?

**Bài 30 — Tác dụng phụ.** Nếu recursive DFS log ở ENTER, BETWEEN, LEAVE, một vòng lặp chỉ log mỗi node một lần có giữ nguyên hành vi không? Cần trạng thái nào?

**Bài 31 — Tài nguyên.** Một DFS qua filesystem giữ `DirectoryStream` đang mở ở nhiều frame. Khi exception xảy ra, cần xử lý gì với các stream còn lại?

**Bài 32 — AST.** Với biểu thức `(5+2)*(-3)`, cho kết quả, vẽ/diễn giải thứ tự tính con và continuation cần giữ.

**Bài 33 — Deep AST.** Tạo chuỗi 50.000 `Negate` quanh `Num(7)`. Vì sao nên chỉ gọi evaluator lặp ở test sâu và so với oracle đơn giản?

**Bài 34 — Minus.** Mở rộng AST bằng `Minus(left,right)`. Vì sao test `10-3` và `3-10` bắt được lỗi pop nhầm hơn test chỉ dùng `Plus`?

**Bài 35 — Complexity.** Với cây \(n\) node, chiều cao \(h\), nêu chi phí traversal của recursive evaluator và iterative evaluator. Có nên tính chi phí `BigInteger.multiply` luôn bằng \(O(1)\) không?

**Bài 36 — Tính thuần.** Một vòng lặp có `ArrayList`/`Deque` mutable cục bộ và trả list snapshot bất biến có nhất thiết sinh side effect quan sát được không?

**Bài 37 — Test oracle.** Nêu ba loại input dùng đối chiếu recursion/lặp, và vì sao không gọi bản recursion sâu làm oracle ở depth 100.000.

**Bài 38 — Chọn giải pháp.** Một parser nhận input ngoài có thể tạo AST sâu hàng trăm nghìn node, mỗi bước chỉ cần fold kết quả con. Bạn chọn recursion, explicit frames, DP, trampoline hay một thuật toán khác? Đề xuất điều kiện an toàn và test.

### Gợi ý đáp án

1. `n + sum(n-1)` còn phép cộng **sau** lời gọi, nên non-tail. `sum(n-1,acc+n)` trả ngay kết quả lời gọi cuối, nên tail-recursive.
2. Mỗi frame nhớ `n`, điểm cần quay lại và công việc «cộng `n` vào kết quả con». Đây chính là continuation được call stack lưu ngầm.
3. Dùng `current=n` và `acc=initial`; khi `current>0`, cập nhật `acc+=current` rồi `current--`. Với `5` cho `15`; kiểm `n>=0` và overflow khi cần.
4. Invariant: \(acc+\sum_{k=1}^{current}k=\sum_{k=1}^{N}k\). Khởi tạo với acc=0; mỗi bước đưa current vào acc; kết thúc current=0 thì acc là tổng.
5. `long` overflow mà không ném lỗi với `+=`. Dùng `Math.addExact` hoặc `BigInteger`; thêm input budget nếu n quá lớn để chạy thực tế.
6. `acc=BigInteger.ONE`, lặp `i=2..n` và `acc=acc.multiply(valueOf(i))`. Kết quả `0!=1`, `1!=1`, `5!=120`.
7. Increment sau `Integer.MAX_VALUE` gây wrap-around của `int`. Dùng break ngay khi `i==n` trước increment, hoặc cách lặp khác có kiểm giới hạn tài nguyên.
8. `while (b!=0) { r=a%b; a=b; b=r; }`, với số không âm. Invariant \(\gcd(a,b)\) không đổi; `gcd(54,24)=6`.
9. Không. Explicit stack có thể vẫn chứa \(O(h)\) frame, chỉ chuyển chỗ lưu state từ Java call stack sang heap. Chỉ một số tail recursion mới nén được thành các biến \(O(1)\).
10. Không. Vòng lặp với state không tiến triển vẫn có thể vô hạn; cần base case đạt được và thước đo tiến triển.
11. Preorder `[5,2,9,1,4]`. Stack LIFO nên push **phải trước** để **trái được pop trước**.
12. `ancestors` nhớ các parent chưa được xử lý sau khi thăm trái; sau đó pop parent, xử lý node và đi sang con phải.
13. Node phải chạy **sau** cả hai con; dùng marker `afterChildren` và push marker trước các child frames.
14. Đỉnh `values` là **right result**. Pop `right` trước, `left` sau, rồi tính `left.subtract(right)`.
15. Đây là **continuation**: «sau khi mọi con đã xong, hãy kết hợp/xử lý node cha».
16. Stage 0 vào node và đi trái; stage 1 nhận kết quả trái rồi đi phải; stage 2 nhận kết quả phải, kết hợp, trả cho parent.
17. Nếu theo occurrence, node shared đóng góp mỗi lần nằm trên một đường. Nếu theo unique node, chỉ tính một lần; cần phân biệt identity và định nghĩa bài toán.
18. Có thể duyệt mãi `A→B→C→A`. Cần `visited` và, nếu phát hiện chu trình đang active, thêm tập màu **GRAY/BLACK** hoặc trạng thái active.
19. Cạnh tới GRAY là trở lại đường DFS hiện hành, báo chu trình hướng; cạnh tới BLACK là node đã xong, không có nghĩa tạo chu trình mới.
20. Node có thể được push từ hai đường khác nhau trước khi pop. Recursive DFS đánh dấu khi vào sâu và hoàn tất một nhánh trước khi tiếp tục iterator của parent; frame neighbor index mô phỏng chính xác hơn.
21. Frame giữ node và vị trí neighbor cần thử tiếp; khi không còn neighbor, ghi postorder rồi pop frame.
22. LIFO thành FIFO khiến duyệt từ sâu trước thành duyệt theo lớp. BFS có thể tìm khoảng cách **số cạnh** ngắn nhất từ start trong graph không trọng số.
23. Không. Mô phỏng call tree vẫn thực hiện lại nhiều bài toán con. Dùng memoization hoặc dynamic programming với hai trạng thái `previous/current`.
24. `[]`, `[B]`, `[A]`, `[A,B]`. Stage 2 xóa phần tử vừa thêm sau khi nhánh chọn kết thúc.
25. Mọi output cùng trỏ tới một mutable path, sẽ bị rollback thay đổi. Dùng `output.add(List.copyOf(path))` cho snapshot ở mỗi lá.
26. Số output \(2^{40}\) cực lớn và lưu kết quả rất tốn bộ nhớ/thời gian; cần giới hạn, lazy generator, paging hoặc callback tiêu thụ từng nghiệm.
27. `More` chỉ chứa một supplier cho bước kế tiếp; driver vòng lặp gọi nó sau. Gọi trực tiếp sẽ lại tạo call stack lồng nhau, bỏ mục đích trampoline.
28. Ví dụ `record AddValue(long value) implements PendingOp {}`. Push pending operation; khi con đã tính xong, pop operation và `Math.addExact(result,value)` theo đúng thứ tự.
29. Không. Bản loop đã đổi error semantics; muốn tương đương phải ném/chuyển cùng lỗi theo contract, trừ khi yêu cầu mới chủ ý đổi cách phục hồi.
30. Không. Cần stage/mốc ENTER, BETWEEN, LEAVE và push continuation đúng thứ tự. Có thể test chuỗi sự kiện thay vì ghi stdout.
31. Dọn mọi `DirectoryStream` còn mở bằng `close` trong cleanup bảo đảm chạy ở cả nhánh lỗi/hủy, thường kết hợp `try/finally` hoặc quản lý tài nguyên thích hợp.
32. `5+2=7`, `negate(3)=-3`, `7×(-3)=-21`. Frame `Times` chờ hai kết quả con, `Plus` chờ hai con, `Negate` chờ một con.
33. Java không có bảo đảm tail-call elimination, evaluator recursive có thể stack overflow; test sâu dùng vòng lặp và oracle «negate chẵn lần trả 7».
34. Vì phép trừ không giao hoán, đảo pop sinh `3-10=-7` thay vì `10-3=7`; phép cộng có thể che lỗi.
35. Traversal AST cây là \(O(n)\) lần thăm, recursive dùng \(O(h)\) call frames, iterative dùng \(O(h)\) frames/values trên heap. BigInteger arithmetic phụ thuộc độ dài bit, không mặc định \(O(1)\).
36. Không nhất thiết. Mutation bị bao kín, output ổn định và không có I/O/shared mutation có thể giữ ngữ nghĩa thuần từ góc nhìn caller.
37. Cây rỗng/một node, cây cân bằng/lệch nhỏ, random AST có depth giới hạn. Với input rất sâu, không gọi recursion làm oracle vì có thể fail do stack thay vì phản ánh correctness.
38. Với AST hữu hạn nhưng rất sâu, explicit frames hoặc một evaluator lặp là lựa chọn hợp lý; kiểm input/cycle, ngân sách node, errors, overflow/tài nguyên, test value nhỏ và deep oracle. DP/memo chỉ cần nếu có shared subexpressions và semantics cho phép. Trampoline có thể dùng nhưng tăng allocation.

## 63. Checklist chuyển đệ quy thành vòng lặp

1. **Mục tiêu:** Chuyển do stack overflow, tối ưu số phép tính hay cần kiểm soát state?
2. **Miền đầu vào:** Dữ liệu hữu hạn, không âm, không null và không cycle theo hợp đồng?
3. **Base case:** Khi nào trả giá trị hoặc ném lỗi?
4. **Tiến triển:** Có thước đo giảm hoặc số node chưa thăm hữu hạn?
5. **Tail recursion:** Có còn công việc sau lời gọi con không?
6. **Accumulator:** Phần đã tính được giữ trong biến nào?
7. **Invariant:** Khởi tạo, bảo toàn và kết thúc đã được mô tả?
8. **Frames:** Mỗi lời gọi ngầm lưu tham số, stage, local, continuation nào?
9. **LIFO:** Push con ngược thứ tự mong muốn khi cần?
10. **Preorder:** Xử lý node trước con có đúng hợp đồng?
11. **Inorder:** Có giữ parent đang chờ giữa hai nhánh?
12. **Postorder:** Có marker xử lý parent sau con?
13. **Return values:** Có value stack hoặc field kết quả trên parent?
14. **Pop order:** Right pop trước left trong postorder binary đúng không?
15. **Không giao hoán:** Đã test phép trừ/nối chuỗi hoặc toán tử có thứ tự?
16. **Graph:** Có phân biệt tree, DAG và graph có cycle?
17. **Visited:** Đánh dấu lúc vào hay lúc pop, có đổi thứ tự/semantics không?
18. **GRAY/BLACK:** Có cần phân biệt active và finished?
19. **Memo:** Có thật sự muốn tính một node shared một lần?
20. **BFS/DFS:** Stack/queue có phù hợp kết quả cần thiết?
21. **Backtracking:** Có rollback state ở đúng stage?
22. **Snapshots:** Output có bị rò mutable path/reference không?
23. **Ngân sách:** Độ sâu, số node, số nghiệm, deadline và memory có giới hạn?
24. **Overflow:** Có kiểm số học bằng `Math.*Exact` hoặc kiểu phù hợp?
25. **Exceptions:** Có giữ đúng nhánh lỗi và short-circuit?
26. **Side effects:** Thứ tự I/O/log có bị thay không?
27. **Resources:** Có đóng mọi tài nguyên khi hoàn thành, exception và hủy?
28. **Purity:** Có phân biệt mutation cục bộ với state chia sẻ?
29. **Tests:** Có reference recursion cho input nông và oracle khác cho input sâu?
30. **Complexity:** Có tính đúng \(O(n)\), \(O(h)\), memo, BigInteger bit complexity?
31. **Performance:** Có profiler/benchmark, không chỉ giả định loop nhanh?
32. **Readability:** State machine tường minh có dễ bảo trì hơn recursion gốc?
33. **Java runtime:** Có tránh phụ thuộc vào tail-call optimization không được bảo đảm?
34. **Architecture:** Có giữ functional core rõ và đưa hiệu ứng/tài nguyên vào shell?

## 64. Tổng kết

Đệ quy cho ta một cách diễn đạt gần với cấu trúc toán học, nhưng mỗi lời gọi có thể giữ **tham số, biến cục bộ, vị trí quay lại và kết quả đang chờ** trên Java call stack. **Chuyển đệ quy thành vòng lặp với trạng thái tường minh** nghĩa là xác định chính xác những thông tin ấy rồi đưa chúng vào **biến trạng thái, accumulator, frame, value stack hoặc continuation được biểu diễn bằng dữ liệu**.

Với **đệ quy đuôi**, một `while` cùng các biến cập nhật thường là đủ. Với **đệ quy không đuôi**, nhất là khi phải kết hợp nhiều kết quả con, ta cần lưu **điểm tiếp diễn**: frame `ENTER/AFTER_CHILDREN`, stage 0/1/2, stack kết quả hoặc trampoline. Các phép duyệt preorder, inorder, postorder chỉ khác nhau vài thao tác push/pop, nhưng sai thứ tự có thể làm đổi semantics, đặc biệt với toán tử không giao hoán hoặc side effect.

Đối với **DAG và graph có chu trình**, `visited`, trạng thái **ACTIVE/FINISHED**, memoization và định nghĩa **đếm theo occurrence hay theo node duy nhất** quyết định tính đúng. Với **backtracking**, bước rollback và snapshot đường đi quan trọng không kém logic thử nhánh. Ví dụ AST Java 17 cho thấy một evaluator dùng frame/value stack có thể xử lý biểu thức sâu mà không tích lũy lời gọi Java đệ quy; đổi lại, explicit stack vẫn dùng bộ nhớ heap và có chi phí quản lý state.

Trong tư duy **FUNCTIONAL_PROGRAMMING**, mục tiêu không phải loại bỏ mọi recursion hay mọi mutation cục bộ. Mục tiêu là **biểu diễn rõ trạng thái, bảo vệ dữ liệu được công bố, giữ các luật về giá trị/lỗi/thứ tự và tách hiệu ứng khỏi phép tính**. Chọn recursion khi nó rõ và độ sâu được kiểm soát; chọn vòng lặp/explicit frame khi cần độ sâu lớn hoặc kiểm soát continuation; chọn memoization/DP khi bài toán thật sự có phép tính con lặp lại. Một phép chuyển đổi thành công không chỉ «chạy được», mà còn **có invariant, có test và có giới hạn tài nguyên được hiểu rõ**.
