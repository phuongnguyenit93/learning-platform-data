# Trampoline để điều khiển các bước tính toán không tăng ngăn xếp

Trong lập trình hàm, đệ quy là một cách tự nhiên để mô tả việc xử lý danh sách, cây, trạng thái hoặc thuật toán lặp. Nhưng một định nghĩa đệ quy đúng về mặt toán học **không tự bảo đảm chạy an toàn với đầu vào rất sâu trên JVM**. Mỗi lời gọi phương thức Java thông thường tạo một *stack frame*; Java 17 không cam kết **tail-call optimization (TCO)**. Một phép tính đi qua vài trăm nghìn bước có thể ném `StackOverflowError` ngay cả khi logic chỉ cần mang một biến tích lũy từ bước này sang bước khác.

**Trampoline** là một kỹ thuật chuyển quá trình “hàm gọi tiếp hàm” thành **một chuỗi bước tính toán được biểu diễn bằng dữ liệu**. Thay vì gọi đệ quy ngay, hàm trả về một mô tả “bước tiếp theo” (thường được giữ trong `Supplier`); một **vòng lặp điều phối** nhận từng bước rồi thực thi lần lượt đến khi có kết quả. Sau mỗi bước, lời gọi trước có thể kết thúc, nên số stack frame dành cho điều phối **không tăng theo số bước**.

Ý tưởng cốt lõi:

```text
Đệ quy trực tiếp:
f(n) -> f(n-1) -> f(n-2) -> ... -> kết quả
        các lời gọi lồng nhau giữ call stack

Trampoline:
f(n) -> More(thunk cho n-1) -> trả về
driver.run:
  bước 1 -> More(thunk)
  bước 2 -> More(thunk)
  ...
  bước k -> Done(result)
        mỗi bước do cùng một vòng lặp gọi
```

Bài học thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**, nhấn mạnh tư duy hàm thuần, cấu trúc dữ liệu bất biến, hàm bậc cao, tác dụng phụ và đánh đổi khi áp dụng phong cách hàm trong Java. Trọng tâm là hiểu **cơ chế và giới hạn của trampoline** chứ không phải biến mọi phép đệ quy thành chuỗi lambda bằng mọi giá.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đệ quy thường**, **đệ quy đuôi (tail recursion)**, **TCO** và **trampoline**.
2. Giải thích vì sao đệ quy đuôi trong Java vẫn có thể tràn stack.
3. Mô hình hóa trạng thái tính toán bằng hai nhánh **`Done(result)`** và **`More(thunk)`**.
4. Hiểu vì sao `More` phải **trì hoãn** lời gọi tiếp theo thay vì tính đệ quy ngay khi tạo.
5. Xây một **driver loop** chạy các bước mà không tự gọi đệ quy.
6. Chuyển các hàm như tính tổng từ 1 đến n, giai thừa và kiểm tra chẵn/lẻ đệ quy lẫn nhau sang trampoline.
7. Phân biệt **stack của lời gọi Java**, **đối tượng thunk trên heap**, **cấu trúc tiếp diễn** và **bộ nhớ dành cho dữ liệu đầu vào**.
8. Nhận diện việc chuyển đệ quy không ở vị trí đuôi sang trampoline đòi **tái cấu trúc thuật toán hoặc biểu diễn continuation**.
9. Giải thích quan hệ với **continuation-passing style (CPS)** mà không mặc định CPS ngây thơ là stack-safe.
10. Biết vì sao một `flatMap` viết đệ quy có thể phá bảo đảm stack safety dù `run` dùng vòng lặp.
11. Phân biệt trampoline **đồng bộ, tuần tự** với async scheduling, parallelism và non-blocking I/O.
12. Quy định cách báo lỗi, hủy sớm, giới hạn bước và xử lý vô hạn một cách rõ ràng.
13. Đánh giá chi phí cấp phát closure, garbage collection và thời gian thực thi.
14. Viết chương trình Java 17 hoàn chỉnh dùng trampoline typed, stack-safe cho số bước lớn.
15. Kiểm thử tính tương đương trên miền nhỏ, kết quả tại biên và đặc tính không tràn stack ở đầu vào sâu.
16. Chọn giữa trampoline, vòng lặp, explicit stack, thuật toán chia để trị và các cấu trúc khác theo vấn đề thực tế.

## 2. Vì sao đệ quy có thể làm đầy call stack?

Xét phép tính:

\[
S(n)=1+2+\dots+n.
\]

Một cài đặt trực tiếp:

```java
static long sumRecursive(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    if (n == 0) {
        return 0L;
    }

    return Math.addExact(n, sumRecursive(n - 1));
}
```

Với `sumRecursive(4)`, lời gọi được lồng:

```text
sumRecursive(4)
  chờ kết quả sumRecursive(3)
    chờ kết quả sumRecursive(2)
      chờ kết quả sumRecursive(1)
        chờ kết quả sumRecursive(0)
        trả 0
      trả 1
    trả 3
  trả 6
trả 10
```

Ở mỗi mức, Java cần giữ thông tin về lời gọi đang chờ. Không gian stack do recursion dùng khoảng \(O(n)\). Nếu `n` rất lớn, có thể xảy ra `StackOverflowError` **trước khi tính xong**.

**Đây không phải lỗi của phép đệ quy theo toán học.** Đây là ràng buộc của mô hình thực thi với dung lượng call stack hữu hạn.

### Chi phí riêng của số học

`Math.addExact` phát hiện tràn `long`. Đừng nhầm hai nguyên nhân dừng:

- **Stack overflow:** quá nhiều lời gọi lồng nhau.
- **Arithmetic overflow:** kết quả số học vượt miền biểu diễn.

Dùng trampoline có thể tránh nguyên nhân thứ nhất cho vòng điều phối, nhưng không tự xử lý nguyên nhân thứ hai.

## 3. Đệ quy đuôi và vị trí đuôi

Một lời gọi là **tail call** khi kết quả của lời gọi đó được trả về trực tiếp, không còn việc tính toán cần làm sau nó trong nhánh hiện tại.

Không ở vị trí đuôi:

```java
return Math.addExact(n, sumRecursive(n - 1));
```

Sau khi `sumRecursive` trả về, còn phải **cộng n**, nên lời gọi con không phải thao tác cuối cùng.

Đổi sang accumulator:

```java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }

    return sumTail(
        n - 1,
        Math.addExact(acc, n)
    );
}
```

Lần này lời gọi `sumTail` là thao tác cuối trong nhánh.

### Tail-recursive chưa chắc stack-safe ở Java

Một compiler/runtime có TCO có thể tái sử dụng stack frame cho tail call trong điều kiện thích hợp. **Java 17/JVM không cam kết tối ưu này**, nên `sumTail(1_000_000,0)` vẫn có nguy cơ `StackOverflowError`.

Trampoline là một cách **chuyển lời gọi tail thành bước dữ liệu** để vòng lặp điều phối quản lý thực thi, thay vì trông chờ JVM tối ưu.

## 4. Bốn khái niệm không được đánh đồng

| Khái niệm | Là gì? | Có tự bảo đảm không tăng Java stack? |
| --- | --- | --- |
| **Recursion** | Hàm gọi trực tiếp hoặc gián tiếp chính nó | Không |
| **Tail recursion** | Lời gọi đệ quy nằm ở vị trí đuôi | Không, nếu runtime không tối ưu |
| **Tail-call optimization** | Compiler/runtime tái sử dụng hoặc loại stack frame thích hợp | Phụ thuộc runtime và ngữ nghĩa |
| **Trampoline** | Trả bước tính toán, chạy chúng bằng vòng lặp | Có cho **các bước do driver quản lý đúng**, không bảo đảm cho mọi code trong thunk |

Một hàm vẫn có thể gọi đệ quy sâu **bên trong một thunk**. Khi đó driver ở ngoài dùng vòng lặp cũng không cứu được stack. Tính an toàn đòi **mọi chuyển bước sâu liên quan** đều được đình hoãn, không lồng lời gọi Java trực tiếp.

### Một câu nhớ nhanh

> **Tail recursion** nói về vị trí lời gọi; **TCO** nói về tối ưu runtime; **trampoline** nói về cách tổ chức việc thực thi các bước.

## 5. “Bước tính toán là dữ liệu”: Done và More

Thay vì trả trực tiếp giá trị kết quả từ mỗi lời gọi, hàm trả **một trong hai biến thể**:

```text
Bounce<T> =
    Done(value: T)
  | More(next: () -> Bounce<T>)
```

- **`Done`:** tính toán hoàn tất, mang giá trị cuối.
- **`More`:** chưa hoàn tất, mang một **thunk** (hàm không đối số), khi được gọi sẽ tạo **bước tiếp theo**.

Đây là một **kiểu tổng** (algebraic data type) với hai trường hợp. `More` không chứa kết quả `T`, mà chứa **mô tả cách tiếp tục**.

### Vì sao `Supplier<Bounce<T>>`?

Trong Java, `Supplier<X>` có phương thức `get()` trả `X`. Khi giữ một `Supplier<Bounce<T>>`, ta có một callable không đối số để driver yêu cầu thực hiện **khi đến lượt**.

Kiểu:

\[
Bounce<T> \cong T + (() \rightarrow Bounce<T>)
\]

mô tả chính xác cơ chế: **hoàn thành bằng một T**, hoặc **một bước trì hoãn dẫn tới Bounce<T> tiếp theo**.

## 6. Sơ đồ hoạt động của trampoline

```mermaid
flowchart TD
    A["Bắt đầu với Bounce<T>"] --> B{"Done hay More?"}
    B -->|Done| C["Trả kết quả T"]
    B -->|More| D["Gọi thunk.get()"]
    D --> E["Nhận Bounce<T> mới"]
    E --> B
```

Chú ý mũi tên quay từ **`More` về điều kiện của vòng lặp**, không phải từ một Java method đang chạy tới **một lời gọi Java mới giữ stack frame cũ**.

### Không dùng một chuỗi gọi `get().get().get()`

Một chương trình có thể gọi một vài thunk trực tiếp, nhưng đó không phải mô hình điều phối chung. Trampoline dùng **driver** để chạy số bước không xác định mà không viết ra độ sâu lời gọi trong mã nguồn.

## 7. Dùng sealed interface trong Java 17

Một biểu diễn ADT có thể dùng:

```java
import java.util.function.Supplier;

sealed interface Bounce<T>
        permits Done, More {}

record Done<T>(T value) implements Bounce<T> {}

record More<T>(Supplier<Bounce<T>> thunk)
        implements Bounce<T> {
    More {
        java.util.Objects.requireNonNull(thunk);
    }
}
```

Ví dụ một bước đã hoàn thành:

```java
Bounce<Integer> finished = new Done<>(42);
```

Ví dụ một bước chưa hoàn thành:

```java
Bounce<Integer> suspended =
    new More<>(() -> new Done<>(42));
```

Điểm quan trọng: constructor của `More` nhận **lambda**. Nó không gọi ngay lambda; lời gọi `get()` là trách nhiệm của driver.

### Bất biến chưa hoàn toàn đồng nghĩa purity

`record More<T>(Supplier<...>)` có reference final tới Supplier. Nhưng Supplier có thể capture một bean mutable hoặc làm I/O. **Bất biến của wrapper không bảo đảm purity của phần tính toán trì hoãn**.

Một trampoline phù hợp functional core nên dùng các thunk có logic giá trị rõ ràng, không phụ thuộc mutable state ngoài một cách không kiểm soát.

## 8. Driver loop: điểm then chốt của stack safety

Trong một trình điều phối, ta giữ **biến local** cho trạng thái hiện tại:

```java
// Pseudocode mô tả cơ chế:
Bounce<T> current = initial;

while (current is More) {
    current = current.thunk().get();
}

return current.value();
```

Đây là **pseudocode**, không phải cú pháp Java hợp lệ. Ở phần lab, ta sẽ xây một implementation Java 17 chạy được mà không dùng cast generic không kiểm soát.

### Vì sao vòng lặp quan trọng?

Giả sử bước thứ k trả một `More` chứa thunk cho bước k+1.

1. Driver gọi `thunk.get()`.
2. Thunk thực hiện **một đơn vị** công việc rồi **trả Bounce tiếp**.
3. Thunk kết thúc; stack frame của lần gọi đó trở về driver.
4. Driver gán lại biến local `current`.
5. Driver lặp lại.

Không có `f(n)` đang chờ `f(n-1)` đang chờ `f(n-2)` trên call stack.

### Một điểm tinh tế

Số bước có thể là \(10^6\), nhưng trong mỗi vòng driver chỉ giữ **một bước đang chạy**, miễn phần code bên trong bước không tự gọi sâu. **Stack memory cho chuỗi điều phối** có thể giữ ở \(O(1)\) theo số bước; heap và tổng thời gian không nhất thiết \(O(1)\).

## 9. Thunk: trì hoãn là điều bắt buộc

**Sai:** tạo `More` nhưng vẫn thực thi đệ quy ngay:

```java
// Sai về ý tưởng, không trì hoãn lời gọi đệ quy:
static Bounce<Long> wrong(long n, long acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    Bounce<Long> alreadyComputed =
        wrong(n - 1, Math.addExact(acc, n));

    return new More<>(() -> alreadyComputed);
}
```

`wrong` tự gọi trước khi tạo `More`. Với n lớn, nó vẫn tràn stack.

**Đúng:** giữ lời gọi tiếp theo bên trong Supplier:

```java
static Bounce<Long> sumStep(long n, long acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    return new More<>(() ->
        sumStep(n - 1, Math.addExact(acc, n))
    );
}
```

Ở đây `sumStep(n-1,...)` **chỉ chạy khi driver gọi `thunk.get()`**.

### Phân biệt với eager argument evaluation

`new More<>(() -> sumStep(...))` trì hoãn phần thân lambda. Nhưng nếu viết:

```java
long nextAcc = Math.addExact(acc, n);
return new More<>(() -> sumStep(n - 1, nextAcc));
```

phép cộng `nextAcc` chạy **ngay ở bước hiện tại**; chỉ lời gọi `sumStep` được trì hoãn. Cả hai thiết kế có thể đúng, nhưng **thời điểm lỗi số học** và chi phí tạo thunk khác nhau. Hãy xác định rõ những gì nằm **ngoài/ trong lambda**.

## 10. Trampoline cho phép tính tổng 1 đến n

Biến đổi:

```text
sumTail(n, acc)
  nếu n == 0 -> acc
  nếu n > 0  -> sumTail(n-1, acc+n)
```

thành:

```text
sumBounce(n, acc)
  nếu n == 0 -> Done(acc)
  nếu n > 0  -> More(() -> sumBounce(n-1, acc+n))
```

Ví dụ `sumBounce(4,0)`:

```text
More(() -> sumBounce(3,4))
More(() -> sumBounce(2,7))
More(() -> sumBounce(1,9))
More(() -> sumBounce(0,10))
Done(10)
```

Mỗi bước diễn đạt **phần việc còn lại**, không giữ ngầm một chuỗi stack frames.

### Giá trị kết quả không thay đổi

Trên những input hợp lệ không overflow:

\[
run(sumBounce(n,0))=\sum_{k=1}^{n} k.
\]

Trampoline thay đổi **chiến lược thực thi** chứ không nên thay đổi giá trị của phép tính.

## 11. Trampoline không làm thuật toán nhanh hơn về độ phức tạp

`sumBounce` vẫn duyệt n lần:

- Thời gian: \(O(n)\).
- Dung lượng stack bổ sung để điều phối: \(O(1)\) theo n với driver lặp đúng.
- Có thể tạo tới \(O(n)\) đối tượng `More`/closure **theo tổng số lần cấp phát**, dù các bước cũ có thể được GC và không nhất thiết cùng tồn tại.
- Heap đang sống tại một thời điểm phụ thuộc closure capture, runtime, GC và các cấu trúc dữ liệu liên quan.

Trái lại, với đầu vào `long` và quy tắc số học thích hợp, công thức:

\[
S(n)=\frac{n(n+1)}{2}
\]

có thể tính trong \(O(1)\) phép toán cấp cao với miền biểu diễn có kiểm soát. Nếu chỉ cần tổng một dãy, đó có thể là giải pháp thuật toán tốt hơn trampoline.

**Trampoline giải quyết cách tiêu thụ stack, không tối ưu thuật toán về mặt toán học.**

## 12. Giai thừa với BigInteger: giá trị không bị giới hạn bởi long

Giai thừa:

\[
n!=n(n-1)\dots 2\cdot1,\qquad 0!=1.
\]

Đệ quy thuần trực tiếp:

```java
static java.math.BigInteger factorialDirect(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    if (n == 0) {
        return java.math.BigInteger.ONE;
    }

    return java.math.BigInteger.valueOf(n)
        .multiply(factorialDirect(n - 1));
}
```

Code này đúng cho n nhỏ, nhưng lời gọi đệ quy không ở vị trí đuôi và có stack depth \(O(n)\).

### Accumulator

```java
import java.math.BigInteger;

static Bounce<BigInteger> factorialStep(
        int n, BigInteger acc) {
    if (n == 0) {
        return new Done<>(acc);
    }

    return new More<>(() ->
        factorialStep(
            n - 1,
            acc.multiply(BigInteger.valueOf(n))
        )
    );
}
```

`BigInteger` bất biến, nên `acc.multiply(...)` trả value mới. Không cần sửa một accumulator được chia sẻ.

### Vẫn có chi phí số lớn

Với n rất lớn, số chữ số của \(n!\) tăng nhanh; nhân các số lớn tốn thời gian và heap. Trampoline không thể làm việc tính giai thừa có **bộ nhớ tổng thể hằng số**, chỉ kiểm soát **call stack của việc chuyển bước**.

## 13. Đệ quy lẫn nhau: even/odd

Hai hàm có thể gọi lẫn nhau:

\[
even(0)=true,\qquad odd(0)=false
\]

\[
even(n)=odd(n-1),\qquad odd(n)=even(n-1).
\]

Code trực tiếp:

```java
static boolean evenDirect(long n) {
    return n == 0 || oddDirect(n - 1);
}

static boolean oddDirect(long n) {
    return n != 0 && evenDirect(n - 1);
}
```

**Lưu ý:** các phiên bản trực tiếp này chỉ có ý nghĩa như minh họa cho `n≥0`; với n âm, chúng không có base case phù hợp và sẽ chạy sai/không kết thúc. Người dùng API phải được validation trước.

Trampoline:

```java
static Bounce<Boolean> evenStep(long n) {
    if (n == 0) {
        return new Done<>(true);
    }
    return new More<>(() -> oddStep(n - 1));
}

static Bounce<Boolean> oddStep(long n) {
    if (n == 0) {
        return new Done<>(false);
    }
    return new More<>(() -> evenStep(n - 1));
}
```

Các lần chuyển `evenStep → oddStep → evenStep` đều nằm **trong thunk**. Driver chạy từng lần rồi quay lại loop. Điều này cho thấy trampoline không chỉ dùng cho **một hàm tự gọi lại chính nó**, mà còn xử lý **mutual recursion** theo cùng cơ chế.

### Thuộc tính cần giữ

Với \(n\ge0\):

\[
run(evenStep(n))=\text{true}\iff n\bmod 2=0.
\]

\[
run(oddStep(n))=\neg run(evenStep(n)).
\]

Không nên dùng cách này để kiểm tra parity trong production khi `n % 2` hoặc bitwise operation là lời giải rõ hơn và \(O(1)\). Đây là ví dụ để hiểu cơ chế nhiều hàm cùng trả bước trì hoãn.

## 14. Đệ quy không ở vị trí đuôi: vấn đề khác

Xét định nghĩa Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2).
\]

Cài đặt đệ quy:

```java
static long fibDirect(int n) {
    if (n <= 1) {
        return n;
    }

    return Math.addExact(
        fibDirect(n - 1),
        fibDirect(n - 2)
    );
}
```

Ở mỗi nút, phải tính **hai nhánh con**, rồi cộng kết quả. Không thể chỉ thay:

```java
return new More<>(() -> fibDirect(n - 1));
```

vì đã **bỏ nhánh `n-2` và phép cộng**.

### Giải pháp khi phép tính có thể đổi công thức

Fibonacci có thể viết theo accumulator:

```text
fibTail(steps, a, b)
  nếu steps == 0 -> Done(a)
  nếu steps > 0  -> More(
      () -> fibTail(steps-1, b, a+b))
```

Điều này thay đệ quy phân nhánh bằng **một chuỗi trạng thái** và tính Fibonacci trong \(O(n)\) phép cộng, thay vì số lời gọi tăng theo hàm mũ.

### Nếu không thể đổi công thức dễ dàng?

Với AST, cây parser hoặc thuật toán có nhiều bước chờ kết quả con, cần thể hiện rõ **phần việc đang chờ** bằng *continuation* hoặc *explicit frames/work stack*, rồi để driver tiến từng bước. Trampoline kiểu `Done/More` đơn giản **không tự động biến mọi recursion thành stack-safe**.

## 15. Continuation là gì?

Một **continuation** mô tả “điều gì sẽ xảy ra tiếp theo sau khi bước hiện tại trả kết quả”.

Trong ví dụ:

```java
return 1 + countNodes(left) + countNodes(right);
```

tại thời điểm xử lý `left`, chương trình còn cần:

1. Lấy kết quả đếm của left;
2. Lấy kết quả đếm của right;
3. Cộng 1 và hai kết quả.

Khi dùng recursion trực tiếp, Java **call stack** âm thầm giữ phần việc đó. Muốn bỏ phụ thuộc vào stack frame, ta phải **biến phần việc còn lại thành dữ liệu**, ví dụ một node trong `Deque<Frame>` hoặc một bất biến `Pending`.

### Mô hình

```text
Call stack ngầm:
  đợi right
  đợi cộng
  đợi trả result

Continuation explicit:
  Frame(remainingRight, partialLeft, parentFrame)
```

Trampoline không tự xóa nhu cầu lưu tiếp diễn; nó chỉ **chuyển nơi và cách lưu** để không phụ thuộc vào stack của Java.

## 16. CPS (continuation-passing style) và cái bẫy stack

CPS viết hàm có thêm đối số “phải làm gì với kết quả”.

Thay vì:

```java
static long square(long n) {
    return Math.multiplyExact(n, n);
}
```

có thể viết dạng ý tưởng:

```java
static <R> R squareCps(
        long n,
        java.util.function.LongFunction<R> continuation) {
    return continuation.apply(
        Math.multiplyExact(n, n)
    );
}
```

Nhưng **truyền continuation như lambda chưa đủ để tránh stack overflow**. Ví dụ một chain như:

```java
// Minh họa anti-pattern: k được lồng qua từng tầng.
static Bounce<Long> naiveCps(
        long n,
        java.util.function.LongUnaryOperator k) {
    if (n == 0) {
        return new Done<>(k.applyAsLong(0));
    }

    return new More<>(() ->
        naiveCps(
            n - 1,
            result -> k.applyAsLong(
                Math.addExact(n, result)
            )
        )
    );
}
```

Driver có thể bước tới base case với call stack ổn định, **nhưng** khi `k.applyAsLong(0)` được gọi, hàng nghìn continuation đã được lồng sẽ gọi nhau **trực tiếp**, vẫn gây stack overflow.

### Cách giải

- Reify các continuation thành **các frame dữ liệu** để driver tiêu thụ từng frame; hoặc
- Dùng một trampoline có hỗ trợ `flatMap`/`Bind` với **interpreter stack-safe thực sự**; hoặc
- Refactor thuật toán về dạng tail recursion với accumulator nếu phép tính cho phép.

Đây là ranh giới quan trọng giữa **viết callback theo CPS** và **cài đặt một máy thực thi continuation thực sự stack-safe**.

## 17. Vòng lặp trực tiếp so với trampoline

Đôi khi đáp án tốt nhất trong Java chỉ là `while`:

```java
static long sumLoop(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("Negative n");
    }

    long acc = 0L;

    while (n > 0) {
        acc = Math.addExact(acc, n);
        n--;
    }

    return acc;
}
```

Ưu điểm:

- Không tăng call stack;
- Ít hoặc không cần cấp phát `More`/`Supplier` từng bước;
- Dễ đọc cho một vòng lặp nhỏ;
- Dễ profiling/debug.

### Khi trampoline có lợi hơn

- Muốn mô hình hóa một **giao thức tính toán nhiều bước** dưới dạng giá trị.
- Có **nhiều hàm đệ quy lẫn nhau** muốn cùng dùng driver.
- Muốn đặt một điểm điều khiển chung cho **step budget, cancellation, trace hoặc scheduling**.
- Muốn giữ cách viết gần đệ quy khai báo mà không phụ thuộc TCO.
- Muốn nâng cấp interpreter/DSL/continuation thành một **máy chạy bước** rõ ràng.

### Không nên ép trampoline

Nếu một `for`/`while` đơn giản diễn đạt ý định tốt hơn, tạo ADT, closure và driver chỉ để tránh vòng lặp có thể làm code phức tạp và chậm hơn không cần thiết.

## 18. Trampoline không phải là lập trình bất đồng bộ

Một driver đơn giản:

```java
while (!current.isDone()) {
    current = current.advance();
}
```

chạy **đồng bộ** trên thread hiện tại. Nó **không**:

- Tự tạo một thread khác;
- Tự trả quyền điều khiển cho event loop;
- Tự biến đọc file/DB/network thành non-blocking;
- Tự chia tính toán sang nhiều core;
- Tự cung cấp backpressure hay hủy qua network.

### Nếu thunk gọi I/O blocking?

```java
return new More<>(() -> {
    var response = blockingHttpClient.call();
    return new Done<>(response);
});
```

Đây là **pseudocode theo ứng dụng**, không phải Java SE runnable: `blockingHttpClient` chưa được định nghĩa. Trong bước gọi `thunk.get()`, thread vẫn **bị chặn** cho đến khi I/O kết thúc.

Trampoline giải quyết **độ sâu call stack**, không phải khả năng phản hồi của thread khi chờ I/O.

### Scheduler theo từng lát thời gian

Có thể xây một scheduler nâng cao chạy một số bước rồi nhường quyền điều khiển, nhưng nó cần chính sách quản lý task/thread/event loop, cancellation và lỗi riêng. `Done/More` là một **nền tảng tiềm năng**, không tự chứa các khả năng ấy.

## 19. Phân biệt stack frame và dữ liệu nằm trên heap

Trong thảo luận về trampoline, từ “stack” có thể chỉ hai thứ khác nhau:

1. **Java call stack:** vùng lưu các lời gọi phương thức đang hoạt động. Call stack quá sâu có thể gây `StackOverflowError`.
2. **Explicit stack / worklist:** cấu trúc dữ liệu như `Deque<Frame>` hoặc linked list bất biến, được cấp phát trên heap để nhớ những việc chưa hoàn thành.

Trampoline có thể giảm độ sâu của **call stack**, nhưng với thuật toán cây cần nhớ các nhánh chưa duyệt, ta vẫn phải lưu **worklist**.

```text
Đệ quy cây trực tiếp:
Java call stack:
  visit(root)
    visit(left)
      visit(left.left)
        ...

Trampoline + explicit worklist:
Java call stack:
  driver -> nextStep -> return

Heap:
  Pending(nodeA, Pending(nodeB, Pending(...)))
```

### Không có phép màu xóa thông tin

Để duyệt một cây phân nhánh mà không bỏ dữ liệu, thuật toán phải nhớ những nhánh cần xử lý. Nếu chuyển thông tin ấy từ call stack sang heap, **bộ nhớ vẫn được sử dụng**. Sự khác biệt là **khả năng kiểm soát, cấp phát và giới hạn tài nguyên**.

## 20. Biểu diễn worklist bất biến cho cây

Giả sử cây nhị phân:

```text
IntTree =
    Tip
  | Branch(value, left, right)
```

Ta dùng một danh sách công việc:

```text
Work =
    NoWork
  | WorkItem(tree, rest)
```

Đây cũng là một kiểu đệ quy. `WorkItem` giữ một cây cần duyệt và các việc còn lại.

### Mỗi bước xử lý một công việc

Nếu `Work` rỗng → `Done(count)`.

Nếu đầu Work là `Tip` → bỏ công việc này, trả `More` cho phần còn lại.

Nếu đầu Work là `Branch` → tăng count, thêm left và right vào Work, rồi trả `More`.

```mermaid
flowchart TD
  A["WorkItem(tree, rest)"] --> B{"Tree là Tip?"}
  B -->|Có| C["More(() -> step(rest, count))"]
  B -->|Không, Branch| D["Đưa left + right vào Work"]
  D --> E["More(() -> step(workMới, count+1))"]
  F["NoWork"] --> G["Done(count)"]
```

Driver vẫn **không biết** cây là loại nào: nó chỉ biết lặp qua `More` cho tới `Done`. Logic xử lý cây nằm ở `step`.

### Vì sao bất biến có ích?

Mỗi Work mới có thể được tạo bằng các `WorkItem` mới, chia sẻ phần `rest` cũ mà không sửa nó. Điều này giúp mô hình các trạng thái và test từng bước như một giá trị, dù vẫn cần đánh đổi số lượng allocation.

## 21. Điều kiện tiên quyết để driver thật sự stack-safe

Một driver dùng `while` là điều kiện cần, nhưng chưa đủ. Hãy kiểm tra:

- **Không gọi trực tiếp `step(n-1)` trước khi tạo `More`.**
- **Không gọi `run(...)` bên trong thunk** cho mỗi bước, vì sẽ lồng driver.
- **Không dùng `flatMap`/`map` có implementation gọi đệ quy sâu khi unwrap.**
- **Không giữ chuỗi continuation mà cuối cùng gọi nhau bằng các stack frame Java.**
- **Không gọi một thao tác đệ quy khác** (như `serializeTree`) bên trong mỗi bước trên một cấu trúc rất sâu mà không kiểm soát.
- **Không gọi `toString`/`equals`/`hashCode` tự động** trên graph record cực sâu trong quá trình trace nếu chúng cũng đệ quy.
- **Dữ liệu nguồn có thể chứa chu kỳ hay không?** Nếu có, cần visited hoặc quy tắc dừng.
- **Trình điều phối có giới hạn bước không?** Nếu không, một tính toán không kết thúc có thể chạy mãi.

### Câu hỏi kiểm chứng

> Khi driver gọi `More.advance()`, lời gọi ấy có **trả về một Bounce tiếp theo trong độ sâu stack hữu hạn, không tăng theo số bước trước đó** không?

Nếu câu trả lời là **có cho mọi bước**, trampoline có cơ sở đạt mục tiêu stack safety cho chuỗi điều phối.

## 22. Bẫy `flatMap` ngây thơ

Vì `Bounce<T>` chứa một ngữ cảnh tính toán, ta có thể muốn viết:

```java
// Ý tưởng API, chưa phải implementation stack-safe:
Bounce<B> flatMap(
    Bounce<A> source,
    Function<A, Bounce<B>> continuation
)
```

Một cách sai thường gặp là dùng đệ quy trong `flatMap` để “mở” các bước:

```java
// Pseudocode anti-pattern:
flatMap(More(next), f) =
    More(() -> flatMap(next(), f))

flatMap(Done(value), f) =
    f(value)
```

Pseudocode trên có thể dùng với **một tầng bind**, nhưng nếu `flatMap` được lồng hoặc kết hợp thành chuỗi rất sâu, cách cài đặt có thể tạo các lời gọi `flatMap` lồng nhau khi thực thi hoặc làm phân bổ tiếp diễn khó kiểm soát. **Đừng quảng bá một `flatMap` là stack-safe chỉ vì nó bao lời gọi trong `More`.**

### Muốn một Monad trampoline stack-safe?

Một thiết kế đầy đủ thường thêm biến thể `Bind(source, continuation)` hoặc **máy thực thi chứa explicit continuation stack**. Interpreter cần **quay vòng thay vì gọi interpreter đệ quy** khi gặp nested Bind.

Có thể mô tả:

```text
Trampoline =
    Pure(value)
  | Suspend(thunk)
  | Bind(source, continuation)

run:
  current = initial
  pending = explicit stack of continuations
  while true:
    nếu Pure -> áp pending kế tiếp hoặc trả kết quả
    nếu Suspend -> chuyển sang next thunk
    nếu Bind -> đẩy continuation vào pending, đi vào source
```

Đây là **pseudocode mô hình**, không phải một implementation Java có bảo đảm. Xây một `flatMap` generic thực sự stack-safe cần kiểm soát kỹ kiểu dữ liệu, thứ tự gọi và stack của các continuation; trong phạm vi bài này, mô hình `Done/More` với driver và state machine rõ sẽ dễ kiểm chứng hơn.

## 23. Trampoline và Functor/Monad: liên hệ đúng mức

Trong tư duy lập trình hàm:

- **Functor:** ánh xạ một hàm lên một giá trị nằm trong ngữ cảnh mà vẫn giữ cấu trúc ngữ cảnh, thường qua `map`.
- **Monad:** hợp thành phép tính mà kết quả có thể quyết định phép tính tiếp theo, thường qua `flatMap`/`bind`.
- **Trampoline:** một cấu trúc dữ liệu mô tả **một phép tính được chia thành nhiều bước** và một interpreter để thực thi chúng.

Một trampoline có thể được xây API Functor/Monad, nhưng tên `map`/`flatMap` **không tự chứng minh** stack safety. Phải kiểm tra **implementation** của interpreter và các luật/hạn chế về tác dụng phụ.

### Cần tách hai khía cạnh

1. **Ngữ nghĩa kết quả:** áp dụng map/flatMap tạo kết quả tương đương theo giá trị.
2. **Chiến lược thực thi:** chạy chuỗi một triệu Bind mà không tăng call stack.

Một API có thể đạt (1) nhưng thất bại (2). Đây là điểm quan trọng khi chọn thư viện trampoline.

## 24. Giới hạn bước: xử lý tính toán không kết thúc

Một trampoline có thể nhận một thunk luôn trả `More`:

```java
static Bounce<Integer> forever() {
    return new More<>(() -> forever());
}
```

Driver không bao giờ gặp `Done`. Dù call stack không tăng, chương trình vẫn có thể dùng CPU mãi và tạo nhiều object.

### Step budget

Một driver an toàn hơn có thể nhận `maxSteps`:

```text
steps = 0
while current chưa Done:
    nếu steps >= maxSteps:
        báo StepLimitExceeded
    current = current.advance()
    steps++
return current.result()
```

**Step budget** là số lần driver được phép chuyển từ trạng thái **More sang bước tiếp theo**, không nhất thiết bằng số node dữ liệu hay số phép toán máy. Mỗi thunk có thể thực hiện nhiều phép tính; vì vậy budget là một **giới hạn điều phối**, không phải đo chính xác thời gian CPU.

### Tình huống cần nêu rõ trong contract

- `maxSteps=0` và đầu vào đã là `Done` → có thể trả kết quả ngay.
- `maxSteps=0` và đầu vào là `More` → từ chối trước khi chạy thunk.
- Kết quả chỉ có sau một triệu bước → budget phải cho ít nhất một triệu lần chuyển.
- Nếu đạt giới hạn, báo trạng thái rõ, không trả kết quả tính dở như kết quả cuối hợp lệ.

## 25. Hủy sớm (cancellation) là một hợp đồng riêng

Một ứng dụng có thể muốn ngừng xử lý khi người dùng hủy hoặc một request hết hạn.

Với driver:

```java
while (!current.isDone()) {
    if (cancelSignal.getAsBoolean()) {
        throw new java.util.concurrent.CancellationException(
            "Trampoline cancelled"
        );
    }

    current = current.advance();
}
```

Đây là **snippet thiết kế**, giả định đã có `cancelSignal` kiểu `BooleanSupplier` và `current` kiểu `Bounce<T>` với `isDone/advance` như phần lab.

### Những giới hạn quan trọng

- Kiểm tra tín hiệu chỉ xảy ra **giữa hai bước**. Nếu một thunk chạy lâu hoặc chặn I/O, hủy **không tự ngắt được thunk ấy**.
- Nếu tín hiệu đọc từ thread khác, dùng **primitive đồng bộ hóa phù hợp** như `AtomicBoolean` hoặc `volatile`, không dùng một boolean mutable chia sẻ thiếu visibility.
- Nếu hủy một phép tính thuần chưa ghi ra ngoài, thường chỉ mất công tính dở. Nếu thunk đã thực hiện I/O, **hủy không tự hoàn tác side effect**.
- Nếu cần resume, phải lưu một trạng thái tiếp diễn có contract rõ và kiểm tra ownership; không mặc định mọi Supplier có thể serialize hay chạy lại an toàn.

## 26. Lỗi và ngoại lệ trong thunk

Một thunk có thể ném exception:

```java
return new More<>(() ->
    sumStep(n - 1, Math.addExact(acc, n))
);
```

Nếu `Math.addExact` tràn, driver sẽ nhận `ArithmeticException` khi gọi thunk. Việc stack-safe **không làm phép tính tự động thành công**.

### Ba nguồn lỗi thường gặp

| Nguồn | Ví dụ | Giai đoạn |
| --- | --- | --- |
| **Validation** | `n<0` | Trước khi tạo Bounce hoặc trong bước đầu |
| **Arithmetic/domain** | `Math.addExact` tràn | Trong một thunk |
| **Control** | Step budget/hủy | Driver |
| **Infrastructure** | DB/HTTP trong thunk | Trong thunk, nhưng không còn pure |

### Exception hay Result?

Có thể thiết kế:

```text
Outcome<T> =
    Completed(value: T)
  | InvalidInput(reason)
  | ArithmeticFailure(details)
  | BudgetExceeded(steps)
  | Cancelled
```

Một `sealed interface Outcome<T>` làm lỗi trở thành **giá trị**; driver có thể trả Outcome thay vì ném exception. Điều này phù hợp tư duy `Result/Either`, nhưng yêu cầu định nghĩa rõ trường hợp lỗi và cách giữ nguyên nguyên nhân.

Trong bài lab, ta dùng exception cho validation/budget vì mục tiêu là **cơ chế trampoline**, và kiểm thử cần xác nhận các nhánh lỗi cụ thể. Không có yêu cầu mọi exception đều phải được biến thành monad.

## 27. Trampoline và callback có side effect

Một thunk có thể gọi logging, counter hoặc gửi sự kiện. Khi đó số lần chạy, thứ tự chạy và semantics retry trở nên quan trọng.

Ví dụ:

```java
static Bounce<Integer> loggingStep(int n) {
    if (n == 0) {
        return new Done<>(0);
    }

    return new More<>(() -> {
        System.out.println("step " + n);
        return loggingStep(n - 1);
    });
}
```

Nếu driver chạy tới `Done`, log thường xuất hiện `n,n-1,...,1` một lần cho mỗi chuyển bước. Nhưng nếu:

- Dừng do budget;
- Hủy giữa chừng;
- Gọi `run` hai lần trên cùng một Bounce;
- Retry toàn bộ phép tính sau lỗi;

thì số lần log có thể khác.

### Không nhầm thunk với “exactly-once task”

`Supplier<Bounce<T>>` theo API **không cam kết chỉ được gọi một lần**. Một driver thường gọi một lần mỗi `More` trong một lượt chạy, nhưng caller có thể giữ reference hoặc chạy lại. Nếu chứa payment/email/audit, cần có giao thức idempotency/transaction tương ứng.

**Cách thiết kế tốt:** giữ các phép tính giá trị trong trampoline ở pure core, trả về **kết quả/command dữ liệu**. Phần shell thực hiện I/O theo chính sách riêng.

## 28. Vấn đề tính đúng: chứng minh theo bất biến của trạng thái

Trampoline có thể dễ kiểm chứng khi mỗi trạng thái có một invariant rõ.

Xét `sumStep(n, acc)` bắt đầu từ `(N, 0)`. Ở mỗi bước, ta có:

\[
acc+\sum_{k=1}^{n}k=\sum_{k=1}^{N}k
\]

trong số học nguyên chính xác, nếu không có overflow.

Bước chuyển:

\[
(n,acc)\rightarrow(n-1,acc+n)
\]

giữ invariant, vì:

\[
acc+n+\sum_{k=1}^{n-1}k
=acc+\sum_{k=1}^{n}k.
\]

Khi \(n=0\), phần tổng còn lại bằng 0, nên `acc` chính là kết quả cần tìm.

### Ba điều kiện kiểm chứng

1. **Khởi tạo đúng:** `(N,0)` thỏa invariant.
2. **Bảo toàn:** mỗi `More` chuyển tới trạng thái còn thỏa invariant.
3. **Kết thúc:** với \(N\ge0\), mỗi bước giảm n một đơn vị cho đến 0.

Trampoline không thay chứng minh này; nó chỉ thay **cách thực thi** các bước. Đây là lý do nên thiết kế một state transition thuần, dễ giải thích, trước khi thêm logging, cancellation hay optimization.

## 29. Không tăng call stack không có nghĩa O(1) heap

Một số tuyên bố cần phân biệt:

- **Đúng trong điều kiện thiết kế chuẩn:** driver không giữ một chuỗi call stack tỷ lệ với số bước `More`.
- **Không tự đúng:** chương trình không dùng thêm bộ nhớ khi tăng số bước.
- **Không tự đúng:** phép tính hoàn tất trong thời gian hữu hạn.
- **Không tự đúng:** input rất lớn không bao giờ tràn số.
- **Không tự đúng:** mọi thunk đều không có side effect.
- **Không tự đúng:** kết quả có thể lưu/serialize chỉ vì Bounce là record.

### Những nguồn chi phí heap

```text
[Driver state]
    |
    +-- current Bounce
    +-- Supplier / captured values
    +-- Pending worklist trên heap (nếu xử lý cây)
    +-- intermediate BigInteger / collection / AST
    +-- log/tracing/cancellation metadata
```

Một trampoline được viết tốt có thể để **đối tượng bước cũ trở thành unreachable** sau khi driver chuyển bước, giúp GC thu hồi. Nhưng nếu thunk giữ reference tới toàn bộ lịch sử hoặc cấu trúc continuation lồng nhau, retained heap có thể tăng theo độ sâu. **Phân tích closure capture và vòng đời đối tượng là thiết yếu.**

## 30. Chạy lại một Bounce có an toàn không?

Nếu một `More` chứa một thunk thuần trên các giá trị immutable, gọi thunk nhiều lần có thể trả các `Bounce` mới tương đương theo giá trị. Nhưng interface `Supplier` **không bắt buộc** điều đó.

```java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Bounce<Integer> state = new More<>(
    () -> new Done<>(counter.incrementAndGet())
);
```

Nếu chạy `state` hai lần, giá trị có thể là 1 và 2. Trampoline không biến thunk stateful thành pure.

### Cách phân loại dùng trong hệ thống

- **Replayable pure description:** các bước chỉ dùng giá trị immutable, có thể tái tính kết quả.
- **One-shot computation:** bước phụ thuộc stream/connection/transaction hay tài nguyên dùng một lần.
- **Effectful computation:** cần quy định retry, idempotency, timing và ownership.

Không gắn nhãn “có thể resume/replay” nếu chưa thiết kế rõ thuộc tính đó.

## 31. Thread safety và sự công bố dữ liệu

Một phép tính trampoline thuần theo các giá trị bất biến **có thể được sử dụng trong nhiều ngữ cảnh** mà không cần sửa shared state. Nhưng điều đó không tự bảo đảm mọi `Supplier` có thể chạy đồng thời an toàn.

Ví dụ rủi ro:

```java
List<String> mutable = new java.util.ArrayList<>();

Bounce<Integer> state = new More<>(
    () -> new Done<>(mutable.size())
);
```

Nếu thread khác sửa List trong lúc thunk đọc, kết quả phụ thuộc state ngoài. Trên `ArrayList` không có đồng bộ hóa, hành vi đọc/ghi đồng thời không bảo đảm snapshot nhất quán.

### Safe publication

Nếu truyền một Bounce qua thread, phải có quan hệ happens-before phù hợp (queue/concurrent structure/volatile/synchronized...) và bảo đảm các giá trị capture được xây nhất quán. `record` có final fields nhưng điều đó **không biến các object mà field trỏ tới thành immutable**.

### Chạy song song?

Một trampoline đơn giản có **một current state** và **một driver**; chạy các bước trên nhiều thread đồng thời có thể vi phạm thứ tự trạng thái. Muốn parallelism cần mô hình hóa các task độc lập, phép gộp và chính sách scheduling rõ, không chỉ thêm `parallelStream` lên các thunk.

## 32. Đọc trace để hiểu thời điểm thực thi

Giả sử:

```java
static Bounce<Integer> countdown(int n) {
    if (n == 0) {
        return new Done<>(0);
    }

    return new More<>(() -> countdown(n - 1));
}
```

Gọi `countdown(3)` **chỉ tạo trạng thái đầu**, không đi hết các bước. Nếu driver đếm bước:

| Lượt | Current trước bước | Thunk tạo state tiếp |
| --- | --- | --- |
| Khởi tạo | `More(countdown(2))` | Chưa chạy |
| 1 | `More(countdown(2))` | `More(countdown(1))` |
| 2 | `More(countdown(1))` | `More(countdown(0))` |
| 3 | `More(countdown(0))` | `Done(0)` |
| Kết thúc | `Done(0)` | Trả 0 |

**Số bước driver:** 3 (đúng bằng n). `Done` không phải một chuyển bước được tính vào budget trong hợp đồng bài lab.

### Thử với n = 0

`countdown(0)` trả `Done(0)` ngay; một driver với `maxSteps=0` vẫn có thể trả 0 mà không gọi thunk.

## 33. Những trường hợp trampoline không giúp được

1. **Đệ quy xảy ra bên trong một bước:** thunk gọi một hàm recursive sâu.
2. **Continuation lồng nhau:** cuối chuỗi thực thi một nghìn callback gọi nhau.
3. **Công việc đơn bước quá nặng:** mỗi thunk thực hiện phép tính/blocking I/O dài.
4. **Đồ thị có chu kỳ không có điều kiện dừng:** bước chạy mãi mà không tạo Done.
5. **Thuật toán cấp phát exponential state:** trampoline không sửa độ phức tạp.
6. **Giới hạn heap:** bộ nhớ cho input/output/continuation vẫn có thể cạn.
7. **Stack overflow ngoài trampoline:** logger, serializer, comparator hoặc `record.toString` tự đệ quy sâu.
8. **Lỗi số học:** `Math.*Exact` vẫn ném exception nếu vượt miền.
9. **Lỗi I/O:** DB/network không tự thành công nhờ chia bước.
10. **Sự cạnh tranh dữ liệu:** shared mutable capture có thể gây race.

**Trampoline là một công cụ kiểm soát *call depth*, không phải lời giải phổ quát cho độ phức tạp, lỗi ngữ nghĩa hoặc độ tin cậy vận hành.**

## 34. Lab Java 17: thiết kế một trampoline chạy được

Bài lab minh họa năm tình huống:

1. **Tổng 1..n:** biến tail recursion thành bước `More`.
2. **Giai thừa:** dùng `BigInteger` và accumulator bất biến.
3. **Chẵn/lẻ đệ quy lẫn nhau:** hai hàm trả bước cho nhau mà không lồng stack.
4. **Fibonacci:** biến đệ quy phân nhánh thành state machine với hai giá trị tích lũy.
5. **Đếm cây nhị phân sâu:** dùng **explicit worklist** để xử lý bài toán có hai nhánh, không nhầm việc bọc đệ quy cũ trong thunk với việc khử stack.

Driver cũng hỗ trợ:

- `maxSteps`: giới hạn số lần gọi bước kế tiếp;
- `BooleanSupplier`: hủy giữa hai bước;
- kiểm tra `null` cho trạng thái trả về;
- kết quả `Done<T>` giữ kiểu dữ liệu;
- không gọi đệ quy bên trong chính driver.

### Mô hình API

```text
Bounce<T>
  isDone(): boolean
  advance(): Bounce<T>       chỉ hợp lệ với More
  result(): T                chỉ hợp lệ với Done

Done<T>(value)
More<T>(Supplier<Bounce<T>>)

run(initial, maxSteps, cancelSignal) -> T
```

Các phương thức `advance`/`result` trên nhánh không phù hợp báo lỗi lập trình. Thiết kế đa hình này giúp driver Java 17 chạy **không cần unchecked cast** từ `More<?>` sang `More<T>`.

## 35. Chương trình hoàn chỉnh: `TrampolineLab.java`

Tạo file `TrampolineLab.java`, dùng Java 17 trở lên:

```java
import java.math.BigInteger;
import java.util.Objects;
import java.util.concurrent.CancellationException;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;

public class TrampolineLab {

    // ===== 1. Kiểu mô tả bước =====

    sealed interface Bounce<T> permits Done, More {
        boolean isDone();
        Bounce<T> advance();
        T result();
    }

    record Done<T>(T value) implements Bounce<T> {
        Done {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public boolean isDone() {
            return true;
        }

        @Override
        public Bounce<T> advance() {
            throw new IllegalStateException(
                "Done has no next step"
            );
        }

        @Override
        public T result() {
            return value;
        }
    }

    record More<T>(
            Supplier<Bounce<T>> thunk)
            implements Bounce<T> {

        More {
            Objects.requireNonNull(thunk, "thunk");
        }

        @Override
        public boolean isDone() {
            return false;
        }

        @Override
        public Bounce<T> advance() {
            return Objects.requireNonNull(
                thunk.get(),
                "Thunk returned null"
            );
        }

        @Override
        public T result() {
            throw new IllegalStateException(
                "More has no final result"
            );
        }
    }

    static final class StepLimitExceeded
            extends RuntimeException {

        StepLimitExceeded(long maxSteps) {
            super("Step budget exceeded: " + maxSteps);
        }
    }

    // ===== 2. Driver stack-safe =====

    static <T> T run(
            Bounce<T> start,
            long maxSteps) {
        return run(start, maxSteps, () -> false);
    }

    static <T> T run(
            Bounce<T> start,
            long maxSteps,
            BooleanSupplier cancelSignal) {

        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(
            cancelSignal, "cancelSignal"
        );

        if (maxSteps < 0L) {
            throw new IllegalArgumentException(
                "Negative step budget"
            );
        }

        Bounce<T> current = start;
        long steps = 0L;

        while (!current.isDone()) {
            // Kiểm tra hủy trước khi chạy bước.
            if (cancelSignal.getAsBoolean()) {
                throw new CancellationException(
                    "Computation cancelled"
                );
            }

            // Hết ngân sách thì không chạy thunk.
            if (steps >= maxSteps) {
                throw new StepLimitExceeded(maxSteps);
            }

            // Thunk chạy và TRẢ VỀ trước vòng tiếp.
            current = current.advance();
            steps++;
        }

        return current.result();
    }

    // ===== 3. Tổng từ 1 đến n =====

    private static Bounce<Long> sumStep(
            long remaining,
            long accumulator) {

        if (remaining == 0L) {
            return new Done<>(accumulator);
        }

        return new More<>(() ->
            sumStep(
                remaining - 1L,
                Math.addExact(
                    accumulator, remaining
                )
            )
        );
    }

    static long sumTo(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(sumStep(n, 0L), n);
    }

    // ===== 4. Giai thừa =====

    private static Bounce<BigInteger> factorialStep(
            int remaining,
            BigInteger accumulator) {

        if (remaining == 0) {
            return new Done<>(accumulator);
        }

        return new More<>(() ->
            factorialStep(
                remaining - 1,
                accumulator.multiply(
                    BigInteger.valueOf(remaining)
                )
            )
        );
    }

    static BigInteger factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(
            factorialStep(n, BigInteger.ONE),
            n
        );
    }

    // ===== 5. Đệ quy chẵn / lẻ lẫn nhau =====

    private static Bounce<Boolean> evenStep(long n) {
        if (n == 0L) {
            return new Done<>(true);
        }

        return new More<>(() -> oddStep(n - 1L));
    }

    private static Bounce<Boolean> oddStep(long n) {
        if (n == 0L) {
            return new Done<>(false);
        }

        return new More<>(() -> evenStep(n - 1L));
    }

    static boolean isEven(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(evenStep(n), n);
    }

    static boolean isOdd(long n) {
        if (n < 0L) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(oddStep(n), n);
    }

    // ===== 6. Fibonacci với state tích lũy =====

    private static Bounce<BigInteger> fibStep(
            int remaining,
            BigInteger current,
            BigInteger next) {

        if (remaining == 0) {
            return new Done<>(current);
        }

        return new More<>(() ->
            fibStep(
                remaining - 1,
                next,
                current.add(next)
            )
        );
    }

    static BigInteger fibonacci(int n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                "Negative n"
            );
        }

        return run(
            fibStep(
                n,
                BigInteger.ZERO,
                BigInteger.ONE
            ),
            n
        );
    }

    // ===== 7. Cây nhị phân bất biến =====

    sealed interface IntTree
            permits EmptyTree, Node {}

    record EmptyTree() implements IntTree {}

    record Node(
            int value,
            IntTree left,
            IntTree right) implements IntTree {

        Node {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    // Worklist là một ADT đệ quy bất biến.
    sealed interface Work
            permits NoWork, WorkItem {}

    record NoWork() implements Work {}

    record WorkItem(
            IntTree tree,
            Work rest) implements Work {

        WorkItem {
            Objects.requireNonNull(tree, "tree");
            Objects.requireNonNull(rest, "rest");
        }
    }

    private static Bounce<Long> countTreeStep(
            Work pending,
            long count) {

        if (pending instanceof NoWork) {
            return new Done<>(count);
        }

        WorkItem item = (WorkItem) pending;
        IntTree tree = item.tree();

        if (tree instanceof EmptyTree) {
            // Bỏ qua Empty và chuyển sang việc tiếp.
            return new More<>(() ->
                countTreeStep(item.rest(), count)
            );
        }

        Node node = (Node) tree;

        // Đưa left trước right vào worklist.
        Work next = new WorkItem(
            node.left(),
            new WorkItem(
                node.right(),
                item.rest()
            )
        );

        return new More<>(() ->
            countTreeStep(
                next,
                Math.addExact(count, 1L)
            )
        );
    }

    static long treeSize(
            IntTree root,
            long maxSteps) {

        Objects.requireNonNull(root, "root");

        return run(
            countTreeStep(
                new WorkItem(
                    root,
                    new NoWork()
                ),
                0L
            ),
            maxSteps
        );
    }

    static IntTree sampleTree() {
        // Gốc 1, trái 2, phải 3; 3 có con trái 4.
        return new Node(
            1,
            new Node(
                2, new EmptyTree(), new EmptyTree()
            ),
            new Node(
                3,
                new Node(
                    4, new EmptyTree(), new EmptyTree()
                ),
                new EmptyTree()
            )
        );
    }

    static IntTree deepTree(int depth) {
        if (depth < 0) {
            throw new IllegalArgumentException(
                "Negative depth"
            );
        }

        IntTree tree = new EmptyTree();

        // Xây cây lệch sâu mà không đệ quy.
        for (int i = 0; i < depth; i++) {
            tree = new Node(
                i,
                tree,
                new EmptyTree()
            );
        }

        return tree;
    }

    public static void main(String[] args) {
        System.out.println(sumTo(1_000_000L));
        // 500000500000

        System.out.println(
            factorial(100).toString().length()
        );
        // 158 chữ số

        System.out.println(isEven(1_000_001L));
        // false

        System.out.println(isOdd(1_000_001L));
        // true

        System.out.println(
            fibonacci(1000).toString().length()
        );
        // 209 chữ số

        System.out.println(
            treeSize(sampleTree(), 100L)
        );
        // 4 nút

        IntTree deep = deepTree(30_000);

        System.out.println(
            treeSize(deep, 100_000L)
        );
        // 30000

        // Done không cần chuyển bước.
        System.out.println(
            run(new Done<>(42), 0L)
        );
        // 42

        // More cần ít nhất một đơn vị budget.
        try {
            run(
                new More<>(() -> new Done<>(42)),
                0L
            );
        } catch (StepLimitExceeded expected) {
            System.out.println("step limit");
        }
        // step limit
    }
}
```

### Vì sao driver tránh tăng call stack?

Driver gọi `advance()` để lấy trạng thái kế tiếp. `advance()` gọi `thunk.get()`, thunk thực hiện **một bước** rồi **trả về**. `advance()` kết thúc trước vòng lặp tiếp theo. Không có chuỗi Java calls `sumStep(n)` đang chờ `sumStep(n-1)`.

Các wrapper `sumTo`, `factorial`, `fibonacci` và `treeSize` gọi `run` đúng **một lần** tại điểm vào. Mỗi bước nội bộ trả về `More` hoặc `Done` chứ không gọi `run` lồng nhau.

### Vì sao chọn phương thức đa hình?

Java 17 hỗ trợ `sealed` và `record`, nhưng các mẫu generic runtime có giới hạn do type erasure. Giao diện `Bounce<T>` với `isDone/advance/result` giúp driver **giữ nguyên `T`**, không phải ép `More<?>` sang `More<T>`. Chỉ driver gọi `advance()` trên More và `result()` trên Done, theo kiểm tra `isDone()`.

### Tại sao phần cây cần Worklist?

Cây có **hai nhánh cần duyệt**. Nếu chỉ dùng `new More<>(() -> countTreeStep(left,...))`, nhánh phải sẽ bị bỏ qua. `WorkItem` giữ các công việc chưa xử lý **như dữ liệu trên heap**, không giữ chúng trong các stack frame đệ quy.

## 36. Phân tích chi phí và số bước của lab

| Hàm | Thời gian theo số bước / độ lớn dữ liệu | Java call stack bổ sung | Dữ liệu và allocation |
| --- | --- | --- | --- |
| `sumTo(n)` | \(O(n)\) | \(O(1)\) theo n | `More`/thunk mỗi bước |
| `factorial(n)` | n phép nhân số lớn | \(O(1)\) theo n | `BigInteger` mới khi nhân |
| `isEven/isOdd(n)` | \(O(n)\) | \(O(1)\) theo n | `More`/thunk mỗi bước |
| `fibonacci(n)` | n phép cộng số lớn | \(O(1)\) theo n | Hai `BigInteger` tích lũy |
| `treeSize(tree,budget)` | \(O(n)\) với cây hữu hạn | \(O(1)\) cho driver/bước | Worklist \(O(h)\) với DFS |
| `deepTree(depth)` | \(O(depth)\) | \(O(1)\) | \(O(depth)\) node |

Dòng `factorial` và `fibonacci` không tuyên bố bit-complexity bằng \(O(n)\): **BigInteger có chi phí phép nhân/cộng phụ thuộc số chữ số**. `treeSize` đếm **số lần xuất hiện của Node** theo các nhánh cây; nếu hai nhánh chia sẻ một object trong DAG, nó có thể được đếm hai lần.

### Budget của `treeSize`

Với cây nhị phân hữu hạn có \(n\) node và mỗi node có hai child slot, khi diễn giải thành cây có \(n+1\) trường hợp Empty. Số `More` trong lab thường:

\[
n+(n+1)=2n+1.
\]

Với `deepTree(30_000)`, cần \(60\,001\) lần chuyển bước. `maxSteps=100_000` đủ; điều này **không** nói rằng `treeSize` chiếm heap hằng số cho mọi cây.

## 37. Vì sao đếm cây sâu vẫn stack-safe?

Mỗi lần xử lý một `Node`:

1. Tạo `WorkItem(left,WorkItem(right,rest))`.
2. Trả về `More(() -> countTreeStep(next,count+1))`.
3. Driver chờ tới vòng sau mới gọi thunk.
4. Không gọi `countTreeStep(left)` và `countTreeStep(right)` lồng nhau trên cùng Java stack.

`Work` lưu nhánh chưa xử lý trên heap. Với DFS nhị phân, số frame chờ tối đa liên quan tới độ sâu \(h\); trên cây lệch, số Node tổng thể có thể rất lớn nhưng chương trình vẫn không cần một call stack Java sâu tương ứng.

### Giới hạn phải công bố

- `countTreeStep` chỉ xử lý **một phần tử worklist** mỗi lần.
- Không có `run` lồng trong thunk.
- Không gọi `tree.toString()` đệ quy sâu khi trace.
- Không dùng `visited` vì lab chỉ dựng cây hữu hạn; nếu graph có chu kỳ cần thiết kế riêng.
- Cây có reference chia sẻ vẫn được đếm theo **lần xuất hiện**, không phải distinct identity.

Một **iterative DFS với `ArrayDeque` cục bộ** có thể nhanh và đơn giản hơn cho bài toán đếm cây thuần túy. Trampoline hữu ích ở đây vì nó mô hình hóa **continuation và điều phối từng bước**.

## 38. Điều khiển giới hạn và hủy trong lab

Với driver:

```java
run(new Done<>(42), 0L); // 42
```

Không cần chuyển bước nào nên budget 0 hợp lệ.

```java
run(
    new More<>(() -> new Done<>(42)),
    0L
);
```

Ném `StepLimitExceeded` **trước khi chạy thunk**.

### Tín hiệu hủy

```java
var cancelled =
    new java.util.concurrent.atomic.AtomicBoolean(true);

try {
    TrampolineLab.run(
        new TrampolineLab.More<>(
            () -> new TrampolineLab.Done<>(99)
        ),
        10L,
        cancelled::get
    );
} catch (java.util.concurrent.CancellationException expected) {
    // Thunk chưa được gọi do đã bị hủy.
}
```

Đoạn này giả định ở cùng package với `TrampolineLab` để có thể truy cập nested records package-private.

### Chính sách hủy được chọn

`cancelSignal` được kiểm tra khi `current` **chưa Done**, ở đầu vòng. Nếu phép tính đã Done trước khi loop bắt đầu, driver trả kết quả dù tín hiệu hủy true. Nếu muốn “hủy luôn có ưu tiên”, cần đổi contract và vị trí kiểm tra.

Một thunk blocking không thể bị driver dừng giữa chừng chỉ bằng `BooleanSupplier`. Cần API timeout/cancellation hỗ trợ ở tầng thao tác blocking.

## 39. JUnit 5: kiểm thử giá trị, budget và độ sâu

JUnit 5 là dependency ngoài Java SE. Ví dụ dưới đây nằm trong file `TrampolineLabTest.java` **cùng package** với `TrampolineLab` để truy cập kiểu nested package-private.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

class TrampolineLabTest {

    @Test
    void doneNeedsNoStepBudget() {
        Long value = TrampolineLab.run(
            new TrampolineLab.Done<>(42L), 0L
        );

        assertEquals(42L, value.longValue());
    }

    @Test
    void oneMoreRequiresOneBudgetUnit() {
        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(7)
            );

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.run(state, 0L)
        );

        Integer value = TrampolineLab.run(state, 1L);
        assertEquals(7, value.intValue());
    }

    @Test
    void sumsMatchSmallReferenceFormula() {
        for (long n = 0L; n <= 1000L; n++) {
            long expected = n * (n + 1L) / 2L;

            assertEquals(
                expected,
                TrampolineLab.sumTo(n)
            );
        }
    }

    @Test
    void oneMillionStepsProduceCorrectSum() {
        assertEquals(
            500_000_500_000L,
            TrampolineLab.sumTo(1_000_000L)
        );
    }

    @Test
    void factorialMatchesIndependentLoop() {
        BigInteger expected = BigInteger.ONE;

        for (int n = 0; n <= 100; n++) {
            if (n > 0) {
                expected = expected.multiply(
                    BigInteger.valueOf(n)
                );
            }

            assertEquals(
                expected,
                TrampolineLab.factorial(n)
            );
        }
    }

    @Test
    void evenAndOddMatchNumericParity() {
        for (long n = 0L; n < 100L; n++) {
            assertEquals(
                n % 2L == 0L,
                TrampolineLab.isEven(n)
            );

            assertEquals(
                n % 2L != 0L,
                TrampolineLab.isOdd(n)
            );
        }

        assertTrue(
            TrampolineLab.isEven(100_000L)
        );

        assertTrue(
            TrampolineLab.isOdd(100_001L)
        );
    }

    @Test
    void fibonacciMatchesAnIterativeReference() {
        BigInteger a = BigInteger.ZERO;
        BigInteger b = BigInteger.ONE;

        for (int n = 0; n <= 200; n++) {
            assertEquals(
                a,
                TrampolineLab.fibonacci(n)
            );

            BigInteger next = a.add(b);
            a = b;
            b = next;
        }

        assertEquals(
            209,
            TrampolineLab.fibonacci(1000)
                .toString()
                .length()
        );
    }

    @Test
    void treeSizeUsesWorklistForDeepTree() {
        assertEquals(
            4L,
            TrampolineLab.treeSize(
                TrampolineLab.sampleTree(), 100L
            )
        );

        int depth = 20_000;
        var deep = TrampolineLab.deepTree(depth);

        assertEquals(
            depth,
            TrampolineLab.treeSize(
                deep,
                2L * depth + 1L
            )
        );
    }

    @Test
    void zeroBudgetDoesNotRunThunk() {
        AtomicBoolean thunkRan = new AtomicBoolean();

        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> {
                    thunkRan.set(true);
                    return new TrampolineLab.Done<>(1);
                }
            );

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.run(state, 0L)
        );

        assertFalse(thunkRan.get());
    }

    @Test
    void cancellationIsCheckedBeforeNextThunk() {
        AtomicBoolean cancelled =
            new AtomicBoolean(true);

        TrampolineLab.Bounce<Integer> state =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(123)
            );

        assertThrows(
            CancellationException.class,
            () -> TrampolineLab.run(
                state, 10L, cancelled::get
            )
        );
    }

    @Test
    void invalidInputsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.sumTo(-1L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.factorial(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.fibonacci(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.deepTree(-1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.isEven(-1L)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> TrampolineLab.run(
                new TrampolineLab.Done<>(1),
                -1L
            )
        );
    }

    @Test
    void treeTraversalCanExhaustBudget() {
        var tree = TrampolineLab.sampleTree();

        assertThrows(
            TrampolineLab.StepLimitExceeded.class,
            () -> TrampolineLab.treeSize(tree, 2L)
        );
    }

    @Test
    void thunkReturningNullIsRejected() {
        TrampolineLab.Bounce<Integer> invalid =
            new TrampolineLab.More<>(() -> null);

        assertThrows(
            NullPointerException.class,
            () -> TrampolineLab.run(invalid, 1L)
        );
    }

    @Test
    void errorsInsideThunksRemainErrors() {
        TrampolineLab.Bounce<Long> invalid =
            new TrampolineLab.More<>(
                () -> new TrampolineLab.Done<>(
                    Math.addExact(Long.MAX_VALUE, 1L)
                )
            );

        assertThrows(
            ArithmeticException.class,
            () -> TrampolineLab.run(invalid, 1L)
        );
    }
}
```

### Các kiểm thử này chứng minh điều gì?

- `Done` trả kết quả không cần chuyển bước.
- `More` có budget 0 không chạy thunk.
- Tổng, giai thừa, chẵn/lẻ và Fibonacci khớp các reference tính toán độc lập trên miền được chọn.
- Một lượt chạy qua rất nhiều bước **không bắt buộc giữ số stack frame tỷ lệ với số bước** theo thiết kế.
- Đếm cây sâu không dùng recursion trên Java call stack.
- Hủy và budget được kiểm tra **giữa các bước**.
- Null/overflow/validation được báo lỗi, không chuyển thành kết quả giả.

### Chưa phải chứng minh hoàn toàn bằng test

Một bộ test hữu hạn không chứng minh mọi thunk có độ sâu ngăn xếp hằng số. Cần **đọc implementation** để chắc chắn không xuất hiện lời gọi đệ quy trực tiếp hay một continuation chain ẩn. Nếu sau này thêm bước gọi `recursiveSerialize(tree)` sâu vào thunk, sự bảo đảm có thể bị phá dù driver không thay đổi.

## 40. Những thuộc tính cần kiểm thử bằng property-based testing

### Luật tương đương của phép tính

Với n trong miền đủ nhỏ và không overflow:

\[
run(sumStep(n,0))=sumLoop(n).
\]

Mỗi phép tính có thể được so với một reference đơn giản bằng vòng lặp hoặc công thức toán học **trong miền an toàn của kiểu số**.

### Luật giai thừa

Với \(n\ge1\):

\[
factorial(n)=n\times factorial(n-1).
\]

Sử dụng `BigInteger` tránh mất giá trị vì `long` overflow, nhưng test nên giới hạn n vì kích thước số tăng.

### Luật Fibonacci

\[
F(n+2)=F(n+1)+F(n)
\]

với \(n\ge0\), trên số học BigInteger.

### Luật chẵn/lẻ

\[
isEven(n)=\neg isOdd(n).
\]

Ngoài ra, `isEven(0)=true` và `isOdd(0)=false`.

### Luật budget

Nếu một phép tính cần đúng \(k\) chuyển bước để đạt Done:

- Budget \(k\) đủ.
- Mọi budget \(b<k\) bị từ chối trước khi chạy chuyển bước thứ \(b+1\).
- Budget không làm thay đổi kết quả **khi đủ**.
- Một kết quả đã ở `Done` không cần budget.

### Luật cây

Với một cây hữu hạn không có chu kỳ và các node bất biến:

\[
treeSize(Node(v,l,r))=
1+treeSize(l)+treeSize(r).
\]

Ở đây `treeSize` đếm **số node xuất hiện theo các nhánh**; nếu cùng một node có nhiều đường dẫn, nó có thể được tính nhiều lần.

### Giới hạn generator

Một generator tạo cây/AST cần **giới hạn độ sâu** và **số node**, tránh sinh cấu trúc quá lớn chỉ vì muốn chứng minh một luật nhỏ. Các test tính toán trên `long` cũng cần miền tránh overflow hoặc so sánh **cùng loại kết quả lỗi**.

## 41. Từ hàm đệ quy cũ đến trampoline: quy trình refactor

### Bước 1 — Xác định mục tiêu

Có đúng là **call stack depth** đang gây vấn đề không? Nếu bottleneck là CPU, DB hoặc heap, trampoline có thể không giải quyết được.

### Bước 2 — Viết invariant và điều kiện dừng

Ví dụ `(remaining, accumulator)` cho tổng; `(n,a,b)` cho Fibonacci; `(pending,count)` cho cây.

### Bước 3 — Phân loại recursion

- Tail recursion đơn: chuyển sang `More` hoặc `while`.
- Mutual recursion: cho mọi nhánh gọi lẫn nhau **trả thunk**, không gọi trực tiếp.
- Non-tail recursion: chuyển sang accumulator hoặc explicit continuation/worklist.
- Recursion cần laziness: xác định khi nào thunk thực hiện và có short-circuit không.

### Bước 4 — Mô hình hóa bước

Dùng `Done(result)` và `More(() -> nextState)`. Không làm công việc đệ quy sâu trước khi tạo More.

### Bước 5 — Viết driver bằng vòng lặp

Driver có thể đếm bước, đo hiệu năng và xử lý cancellation. Tuy nhiên **đừng đặt side effect nghiệp vụ** vào callback chỉ vì driver có một điểm điều phối chung.

### Bước 6 — Test giá trị và điều kiện biên

So với implementation cũ ở đầu vào nhỏ; test base case, n âm, overflow, lỗi domain và trường hợp trần resource.

### Bước 7 — Test độ sâu lớn

Dùng input đủ sâu để phát hiện regression về stack nhưng không gây test quá chậm. Không cần cố tình chạy một đệ quy sai đến `StackOverflowError` trong test production.

### Bước 8 — Đo hiệu năng

So sánh trampoline với loop/explicit stack bằng workload thực tế. Đo CPU, allocation, GC, retained heap và latency.

### Bước 9 — Kiểm tra concurrency và I/O

Cần phân biệt thunk thuần có thể replay, thunk có state mutable và thunk gọi capability I/O. Nếu có retry/cancellation, chính sách hiệu ứng phải rõ.

### Bước 10 — Quyết định abstraction có xứng đáng không

Với vòng lặp đơn giản, `while` có thể là thiết kế tối ưu về cả đọc hiểu và hiệu năng. Trampoline đáng giữ khi mang lại một **mô hình tính toán tuần tự có thể kiểm soát, hợp thành và mở rộng** cho cả một nhóm use case.

## 42. Những hiểu lầm thường gặp

| Hiểu lầm | Điều đúng hơn |
| --- | --- |
| “Đệ quy đuôi trong Java chắc chắn an toàn stack” | JVM không cam kết TCO |
| “Trampoline là TCO do JVM tự làm” | Trampoline là **kỹ thuật thiết kế chương trình** |
| “Chỉ bọc recursion trong lambda là xong” | Lời gọi tiếp theo phải thực sự được trì hoãn |
| “`More(() -> run(next))` vẫn stack-safe” | Gọi driver lồng có thể tăng stack theo bước |
| “Trampoline giải quyết mọi đệ quy không ở đuôi” | Cần accumulator/continuation/worklist tương ứng |
| “CPS luôn tránh stack overflow” | Chuỗi continuation lồng trực tiếp có thể overflow |
| “Một `flatMap` có More thì tự stack-safe” | Cần kiểm tra interpreter của nested Bind |
| “Call stack O(1) tức heap O(1)” | Worklist/thunk/dữ liệu có thể chiếm heap |
| “Trampoline khiến Fibonacci ngây thơ thành O(n)” | Chỉ **đổi thuật toán sang accumulator** mới giảm phân nhánh |
| “Trampoline làm I/O non-blocking” | Một thunk có thể gọi blocking I/O |
| “Trampoline tự chạy đa luồng” | Driver mẫu đồng bộ, tuần tự |
| “Trampoline có scheduler/cancellation mặc định” | Phải thiết kế driver và chính sách riêng |
| “Step budget chính là thời gian CPU” | Mỗi thunk có thể tốn thời gian rất khác nhau |
| “Hủy giữa bước có thể ngắt mọi thao tác” | Không tự ngắt thunk đang blocking |
| “Replay cùng Bounce luôn cho cùng kết quả” | Supplier có thể stateful/effectful |
| “Các record là deep immutable” | Supplier có thể capture mutable state |
| “`BigInteger` khiến factorial O(1) bộ nhớ” | Kích thước số tăng theo n |
| “Tree size trên DAG luôn đếm distinct object” | Có thể đếm occurrences nhiều lần |
| “Không gọi lại hàm từ driver là đủ” | Bên trong thunk có thể còn recursion |
| “`Math.addExact` chữa stack overflow” | Chỉ phát hiện tràn số học |
| “Có trampoline thì không cần test termination” | Một chuỗi More có thể không kết thúc |
| “Giữ giá trị cũ đồng nghĩa dữ liệu DB mới nhất” | Snapshot có thể stale; ghi vẫn cần version/transaction |
| “Trampoline luôn nhanh hơn loop” | Closure/ADT có overhead, cần profiling |

## 43. Checklist review một trampoline

### Đúng cơ chế

- [ ] Có phân biệt `Done` và `More` bằng một kiểu/contract rõ?
- [ ] `More` giữ một thunk, **không tính recursion ngay khi tạo**?
- [ ] Driver dùng vòng lặp và **không tự gọi lại `run`**?
- [ ] Mỗi thunk trả Bounce trước khi driver gọi bước kế tiếp?
- [ ] Có lời gọi đệ quy sâu nằm trong thunk hoặc continuation callback không?
- [ ] Nếu dùng `flatMap`/`Bind`, interpreter có stack-safe trên chuỗi bind sâu?
- [ ] Với phép tính phân nhánh, các việc chưa làm có được lưu đúng trong worklist/continuation?
- [ ] Đường đi tới `Done` có điều kiện kết thúc chứng minh được?

### Giá trị, lỗi và tài nguyên

- [ ] Input được validate (n âm, null, path không hợp lệ)?
- [ ] Số học dùng miền và chính sách overflow phù hợp?
- [ ] Có test kết quả so với reference tính toán độc lập?
- [ ] Có step budget/timeout/cancellation nếu phép tính có thể kéo dài vô hạn?
- [ ] Budget đếm **các bước nào**, và xử lý `Done` với budget 0 thế nào?
- [ ] Null từ thunk có được phát hiện?
- [ ] Có giới hạn độ sâu/số node để tránh heap exhaustion?
- [ ] Trace/log có vô tình gọi `toString` đệ quy sâu trên dữ liệu không?
- [ ] Đã đo số allocation/GC và retained heap chưa?

### Tác dụng phụ và vận hành

- [ ] Thunk có I/O, clock, random, logging bắt buộc hoặc mutable state không?
- [ ] Thunk có thể được gọi lại khi chạy lại Bounce/driver/retry không?
- [ ] Cancellation có thể ngắt được gì và **không thể ngắt** được gì?
- [ ] Có cần lưu trạng thái để resume không; trạng thái đó có replayable không?
- [ ] Có dùng cấu trúc đồng bộ đúng khi chia sẻ signal giữa thread?
- [ ] Transaction/DB consistency được xử lý bên ngoài trampoline?
- [ ] Với use case chỉ cần vòng lặp, trampoline có thật sự cải thiện thiết kế?

## 44. Bài tập thực hành

### Bài 1 — Vì sao tràn stack?

Giải thích vì sao `sumRecursive(n) = n + sumRecursive(n-1)` có thể ném `StackOverflowError` ở n lớn dù công thức đúng.

### Bài 2 — Tail position

Trong `return sumTail(n-1,acc+n)`, lời gọi `sumTail` có ở vị trí đuôi không? `return n + sumTail(n-1,acc)` thì sao?

### Bài 3 — TCO và JVM

Có thể khẳng định `sumTail(1_000_000,0)` không tràn stack trên mọi Java 17 JVM không? Vì sao?

### Bài 4 — Done/More

Trong kiểu `Bounce<T> = Done(T) | More(Supplier<Bounce<T>>)`, mỗi nhánh mang thông tin gì?

### Bài 5 — Thunk trì hoãn

Chỉ ra khác biệt giữa `new More<>(() -> next(n-1))` và việc tính `next(n-1)` trước rồi mới bọc vào More.

### Bài 6 — Trace

Với `sumStep(3,0)`, hãy viết các trạng thái `More` và `Done` theo thứ tự, cùng giá trị cuối.

### Bài 7 — Budget

`run(Done(5),0)` và `run(More(() -> Done(5)),0)` khác nhau thế nào theo lab?

### Bài 8 — Giai thừa

Viết trạng thái accumulator của `factorialStep(4,1)` tới khi `Done`, và nêu lý do cần BigInteger cho n lớn.

### Bài 9 — Đệ quy lẫn nhau

Nếu `evenStep(n)` trả `More(() -> oddStep(n-1))`, tại sao stack không tăng theo số lần chuyển qua lại?

### Bài 10 — Fibonacci

Mô tả invariant của trạng thái `fibStep(remaining,a,b)`. Tại sao dùng hai giá trị tích lũy tránh đệ quy hai nhánh?

### Bài 11 — Non-tail recursion

Tại sao không thể đổi `fib(n-1)+fib(n-2)` thành `More(() -> fib(n-1))` mà vẫn giữ kết quả?

### Bài 12 — Continuation

Phân biệt continuation được lưu trên Java call stack với một `WorkItem` trên heap.

### Bài 13 — CPS

Vì sao một chuỗi `k = x -> previousK(x+1)` có thể gây stack overflow khi gọi continuation cuối, dù chuỗi được tạo qua More?

### Bài 14 — Worklist cây

Một `Node` có left và right. Cần đưa những mục nào vào worklist để không bỏ sót nhánh?

### Bài 15 — Chi phí cây

Với cây 4 Node, mỗi Node có 2 child slot và các lá là Empty, lab cần bao nhiêu lần chuyển `More` để đếm đủ?

### Bài 16 — Đếm distinct object

Nếu cùng một `Node` bất biến được dùng làm cả left và right, `treeSize` của lab đếm occurrence hay distinct identity?

### Bài 17 — Hủy

Một signal bị bật lên khi thunk đang gọi blocking I/O. Driver sẽ ngắt thunk ngay được không?

### Bài 18 — Forever

Một thunk luôn trả More mới. Call stack có thể ổn định nhưng điều gì xảy ra nếu không có step budget?

### Bài 19 — Lỗi

Một thunk tính `Math.addExact(Long.MAX_VALUE,1)`. Trampoline sẽ tự bù overflow hay báo lỗi?

### Bài 20 — Chạy lại

Vì sao một `More` capture `AtomicInteger.incrementAndGet()` không phải phép tính thuần, dù record của More là bất biến?

### Bài 21 — FlatMap

Muốn triển khai `flatMap` stack-safe cho một triệu nested Bind, interpreter cần lưu gì và điều gì cần tránh?

### Bài 22 — Heap

Trampoline giảm Java call stack. Kể hai nguồn heap vẫn có thể tăng theo kích thước bài toán.

### Bài 23 — Chọn giải pháp

Để tính tổng 1 đến một triệu một lần, giữa công thức \(n(n+1)/2\), `while` và trampoline, bạn sẽ cân nhắc tiêu chí gì?

### Bài 24 — Kiểm thử

Nêu ít nhất bốn phép kiểm thử độc lập chứng minh implementation gần đúng hợp đồng stack-safe/termination/giá trị/lỗi.

### Bài 25 — Phân chia core/shell

Một interpreter cần tải biến từ DB và gửi báo cáo sau khi đánh giá. Phần nào nên là bước tính toán thuần trong trampoline? Phần nào ở shell?

### Bài 26 — Refactor

Một hàm duyệt AST đệ quy có hai nhánh và thường tràn stack. Nêu một cách refactor **không chỉ bọc hàm cũ trong thunk**.

## 45. Hướng dẫn giải bài tập

**Bài 1.** Mỗi lời gọi `sumRecursive` phải chờ kết quả của lời gọi con để cộng `n`. Java giữ frame đang chờ trên call stack; độ sâu tỷ lệ với n và có thể vượt giới hạn stack.

**Bài 2.** `return sumTail(...)` là tail call; `return n + sumTail(...)` không phải tail call vì còn phép cộng sau khi hàm con trả về.

**Bài 3.** Không. Java 17/JVM không cam kết tail-call optimization. Dù cú pháp là tail recursion, implementation có thể giữ một frame cho mỗi lời gọi.

**Bài 4.** `Done` mang kết quả cuối kiểu T. `More` mang thunk không đối số, khi chạy sẽ tạo trạng thái Bounce<T> tiếp theo.

**Bài 5.** Lambda trì hoãn lời gọi `next` đến lượt driver gọi `get`. Nếu tính trước rồi mới bọc, lời gọi `next` đã đệ quy và vẫn có nguy cơ stack overflow.

**Bài 6.** `More(sumStep(2,3))` → `More(sumStep(1,5))` → `More(sumStep(0,6))` → `Done(6)`. Có 3 lần chuyển bước.

**Bài 7.** `Done(5)` hoàn tất nên trả 5 mà không cần chuyển bước. `More` chưa hoàn tất nên budget 0 làm driver ném `StepLimitExceeded` trước khi gọi thunk.

**Bài 8.** `(4,1) → (3,4) → (2,12) → (1,24) → (0,24)`, kết thúc `Done(24)`. BigInteger không tràn như `long` khi giá trị giai thừa rất lớn, nhưng vẫn tốn heap/CPU.

**Bài 9.** Mỗi `evenStep/oddStep` chỉ **trả thunk**. Driver gọi từng thunk rồi quay lại vòng lặp, nên không giữ các lời gọi chẵn/lẻ trước đó đang chờ trên stack.

**Bài 10.** Trạng thái `(remaining,a,b)` giữ hai số Fibonacci liên tiếp sau số bước đã xử lý; mỗi bước chuyển sang `(remaining-1,b,a+b)`. Thay vì tính hai nhánh đệ quy và cộng lại, ta cập nhật state theo một đường tuyến tính.

**Bài 11.** Vì công thức cần cả kết quả `fib(n-1)` và `fib(n-2)`. Chỉ giữ một nhánh làm mất phép cộng và nhánh còn lại. Cần đổi thuật toán thành accumulator hoặc dùng explicit continuation/worklist.

**Bài 12.** Continuation trên call stack là trạng thái runtime ngầm cho các lời gọi đang chờ. `WorkItem` biểu diễn công việc còn lại bằng dữ liệu trên heap, được driver xử lý từng bước.

**Bài 13.** Mỗi continuation gọi continuation trước theo Java method call bình thường. Khi chạy chain cuối, các frame lại lồng nhau, dù việc **xây** chain trước đó là stack-safe.

**Bài 14.** Cần giữ cả left và right trong Work. Trong lab, Work mới là `WorkItem(left,WorkItem(right,rest))`, rồi xử lý left trước.

**Bài 15.** Với 4 Node có 5 Empty, tổng cộng \(2\cdot4+1=9\) lần chuyển `More` để đi hết các mục và tới Done.

**Bài 16.** Theo **occurrences**: cùng object có thể được đếm nhiều lần nếu xuất hiện qua nhiều đường nhánh. Muốn đếm distinct objects cần visited theo identity.

**Bài 17.** Không. Driver chỉ kiểm tra giữa các bước. Một thunk blocking cần cơ chế timeout/cancellation do I/O API hỗ trợ hoặc thiết kế scheduler khác.

**Bài 18.** Driver có thể tiếp tục chạy vô hạn, sử dụng CPU và cấp phát object. Stack ổn định không đồng nghĩa termination; cần điều kiện dừng, budget hoặc cancellation.

**Bài 19.** Ném `ArithmeticException` khi thunk chạy phép `Math.addExact`. Trampoline không tự đổi luật số học hoặc che lỗi.

**Bài 20.** Callback đọc và sửa counter mutable, khiến kết quả phụ thuộc số lần gọi. Tính bất biến của record More không biến object capture thành immutable hay callback thành pure.

**Bài 21.** Interpreter cần **explicit continuation stack** để xử lý pending Bind, tránh gọi interpreter/continuation theo chuỗi đệ quy trực tiếp. Phải kiểm tra cả thứ tự thực thi và stack safety trên nested binds thực sự.

**Bài 22.** Ví dụ: cây đầu vào và WorkItem chưa xử lý; nhiều BigInteger trung gian; closures giữ dữ liệu; log/tracing; output collection. Driver chỉ kiểm soát stack frames, không xóa dữ liệu cần dùng.

**Bài 23.** Xác định yêu cầu về overflow/độ chính xác, tần suất gọi, khả năng đọc hiểu và performance. Công thức chính xác thường nhanh nhất cho tổng dãy; `while` phù hợp lặp đơn giản; trampoline phù hợp khi cần một giao thức các bước có thể điều phối.

**Bài 24.** Test Done budget 0, More budget 0, so kết quả trên miền nhỏ với reference, chạy một số bước rất lớn, test cancellation giữa bước, null/overflow, và kiểm tra code rằng driver/thunk không gọi đệ quy sâu.

**Bài 25.** Shell tải Env snapshot và phiên bản, core đánh giá AST thuần theo giá trị qua các bước, shell lưu/phát báo cáo và xử lý transaction/version/idempotency. Không đặt truy vấn DB tùy tiện trong từng thunk rồi gọi toàn bộ hàm thuần.

**Bài 26.** Dùng một explicit `Deque<Frame>` để giữ các nhánh chưa duyệt và kết quả trung gian, hoặc reify continuation thành các biến thể dữ liệu rồi để driver xử lý. Nếu có thể refactor thành accumulator, đó cũng là lựa chọn. **Không** tạo `More(() -> oldRecursive(ast))` vì recursion cũ vẫn sâu trong một bước.

## 46. Tổng kết

**Trampoline** là kỹ thuật điều khiển đệ quy bằng cách **biến lời gọi tiếp theo thành một giá trị trì hoãn**, sau đó dùng một **vòng lặp** để thực thi từng bước đến khi có `Done(result)`. Với những bước được thiết kế đúng — thunk trả về Bounce tiếp theo trong stack depth hữu hạn, không lồng driver/continuation — độ sâu **Java call stack dành cho điều phối** không tăng theo số bước.

Hãy phân biệt bốn tầng:

- **Đệ quy:** mô tả vấn đề bằng những trường hợp nhỏ hơn.
- **Đệ quy đuôi:** lời gọi đệ quy nằm ở vị trí đuôi, nhưng Java không cam kết TCO.
- **Trampoline:** chuyển tail call thành `More(thunk)`, để driver loop thực thi.
- **Explicit continuation/worklist:** cần khi logic còn phần việc phụ thuộc nhiều nhánh hoặc nhiều bước; thông tin chờ được chuyển từ call stack sang heap.

Trampoline **không tự động sửa độ phức tạp thuật toán**. Nó không làm Fibonacci đệ quy ngây thơ thành tuyến tính nếu chưa đổi công thức, không bảo đảm heap \(O(1)\), không giúp I/O thành non-blocking, không tự có scheduler/parallelism, và không che được exception hoặc lỗi overflow.

Trong một thiết kế lập trình hàm thực dụng, nên giữ **state transition trên giá trị bất biến**, làm rõ thời điểm thunk chạy và tránh side effect ẩn. Driver có thể tập trung cơ chế **step budget, hủy và điều phối**, còn database, network, logging bắt buộc và transaction cần nằm ở ranh giới hiệu ứng có hợp đồng phù hợp. Nếu một `while` đơn giản đã rõ và hiệu quả, không cần thay bằng trampoline chỉ để trông “functional” hơn.

**Câu hỏi quan trọng nhất khi review:** *“Sau khi một thunk chạy xong, nó có trả về trạng thái tiếp theo trước khi vòng driver lặp lại không, hay nó vẫn giữ các lời gọi Java đang chờ bên trong?”* Trả lời đúng câu hỏi đó, cùng với kiểm soát continuation, tài nguyên và điều kiện dừng, là nền tảng để sử dụng trampoline **đúng nghĩa và đáng tin cậy**.




