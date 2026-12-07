# Độ sâu đệ quy, ngăn xếp và cách chọn thuật toán phù hợp

Đệ quy là một cách diễn đạt tự nhiên nhiều thuật toán: giải quyết bài toán bằng kết quả của những bài toán nhỏ hơn. Trong lập trình hàm, nó còn giúp mô tả dữ liệu quy nạp, hợp thành phép tính, duyệt cây và viết những hàm ít thay đổi trạng thái bên ngoài. Nhưng **mỗi lời gọi hàm đệ quy trong Java thông thường vẫn cần tài nguyên thực thi**. Một thuật toán đúng về mặt toán học có thể gặp `StackOverflowError` trước khi xử lý xong dữ liệu thực tế.

Bài học này thuộc chương **Hiệu năng và tài nguyên** của module **`FUNCTIONAL_PROGRAMMING`**. Chúng ta không xem “đệ quy hay vòng lặp” là cuộc tranh luận phong cách. Quyết định kỹ thuật phải dựa trên **chiều sâu lời gọi**, **độ phức tạp thời gian**, **bộ nhớ cần giữ**, **đặc điểm dữ liệu**, **khả năng chặn đầu vào** và **hợp đồng vận hành của JVM**.

Sau bài học, bạn sẽ có thể:

- Giải thích **call stack**, **stack frame**, **độ sâu đệ quy** và vì sao `StackOverflowError` xảy ra.
- Phân biệt **độ sâu lời gọi** với **số lượng phép tính**, cũng như phân biệt bộ nhớ **stack** với **heap**.
- Tính giới hạn độ sâu đối với đệ quy tuyến tính, đệ quy trên cây cân bằng/cây lệch và các thuật toán chia để trị.
- Hiểu vì sao **tail recursion không được Java bảo đảm tối ưu thành vòng lặp**.
- Chuyển những thuật toán có thể gặp cây/danh sách quá sâu sang **vòng lặp** hoặc **ngăn xếp tường minh**.
- So sánh đệ quy, dynamic programming, DFS/BFS, tìm kiếm nhị phân và các lựa chọn sắp xếp.
- Viết kiểm thử và lập kế hoạch đo đạc hiệu năng mà không phụ thuộc vào một ngưỡng stack “ma thuật”.

## 1. Đệ quy đúng vẫn có thể không chạy xong

Xét một hàm cộng các số nguyên từ `1` đến `n`:

```java
static long sumTo(long n) {
    if (n == 0L) {
        return 0L;
    }

    return Math.addExact(n, sumTo(n - 1L));
}
```

Đoạn mã chỉ minh họa hình dạng đệ quy. Nó **chưa** kiểm tra `n < 0`, có thể gọi rất sâu và có thể bị tràn `long`.

Với `n = 4`, chuỗi lời gọi có thể hình dung như sau:

```text
sumTo(4)
  └── cần sumTo(3)
        └── cần sumTo(2)
              └── cần sumTo(1)
                    └── sumTo(0) = 0
              ← kết quả 1
        ← kết quả 3
  ← kết quả 6
← kết quả 10
```

Tại lúc đi sâu nhất, các lời gọi `sumTo(4)`, `sumTo(3)`, ..., `sumTo(0)` đều đang chờ kết quả. JVM cần giữ thông tin thực thi cho các lời gọi ấy trên **ngăn xếp** (*call stack*) của thread.

Nếu `n` quá lớn, số lời gọi lồng nhau tăng theo `n`. Chương trình có thể hết không gian stack **ngay cả khi tổng số học vẫn vừa kiểu `long`**.

Một phiên bản không đệ quy:

```java
static long sumToIterative(long n) {
    if (n < 0L) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    long sum = 0L;

    for (long i = 1L; i <= n; i++) {
        sum = Math.addExact(sum, i);
    }

    return sum;
}
```

Phiên bản vòng lặp dùng một số lượng cố định biến cục bộ và không tạo thêm lời gọi đệ quy cho mỗi giá trị. Mục đích của ví dụ là so sánh **call-stack usage**, không khuyến nghị vòng lặp này khi `n` cực lớn. Với trường hợp chỉ tính tổng `1..n`, công thức số học có thể nhanh hơn nếu triển khai chống overflow đúng cách.

## 2. Call stack và stack frame là gì?

Mỗi Java thread có **ngăn xếp thực thi riêng**. Khi gọi một method, JVM thường cần một *frame* chứa thông tin cần thiết cho lời gọi đó, chẳng hạn:

- Những biến cục bộ và tham số liên quan.
- Các giá trị trung gian phục vụ tính toán.
- Vị trí và thông tin để tiếp tục thực thi sau lời gọi.
- Dữ liệu phục vụ thực thi bytecode và quản lý lời gọi method.

Một mô hình khái niệm:

```mermaid
flowchart TB
    A["Frame: sumTo(0)"] --> B["Frame: sumTo(1)"]
    B --> C["Frame: sumTo(2)"]
    C --> D["Frame: sumTo(3)"]
    D --> E["Frame: sumTo(4)"]
    E --> F["Lời gọi bên ngoài"]
```

Trong thực tế JVM/JIT có thể tối ưu cách thực thi và kích thước frame; sơ đồ không đại diện cho một layout bộ nhớ vật lý bắt buộc.

Khi method trả về, frame tương ứng được rút khỏi stack. Khi đệ quy, **nhiều frame của cùng một method** có thể tồn tại đồng thời.

### 2.1. Stack khác heap như thế nào?

| Khía cạnh | Call stack | Heap |
| --- | --- | --- |
| Vai trò chính | Trạng thái lời gọi và thực thi của mỗi thread | Đối tượng, mảng và cấu trúc dữ liệu được cấp phát |
| Ai sử dụng? | Mỗi thread có stack riêng | Nhiều thread có thể cùng tham chiếu đối tượng |
| Khi đệ quy sâu | Có thể cần thêm frame theo độ sâu | Có thể cấp phát thêm dữ liệu, memo hoặc stack tường minh |
| Khi cạn tài nguyên | Có thể gặp `StackOverflowError` | Có thể gặp `OutOfMemoryError` hoặc áp lực GC |
| Có nên xem là thay thế hoàn toàn? | Không | Không |

Một `ArrayDeque` dùng làm stack tường minh thường giữ cấu trúc dữ liệu trên **heap**, nhưng **không có nghĩa sử dụng heap là miễn phí**. Nó giảm phụ thuộc vào độ sâu call stack đổi lại phải tự quản lý các phần tử/khung trạng thái; nếu giữ quá nhiều dữ liệu, heap cũng có thể cạn.

### 2.2. Không có ngưỡng đệ quy an toàn phổ quát

Có thể nghe lời khuyên “Java đệ quy 10.000 lần là ổn” hoặc “mặc định chỉ chịu được 1.000 lần”. Cả hai đều **không phải hợp đồng portable**.

Độ sâu tối đa trước khi xảy ra stack overflow phụ thuộc vào:

- Cấu hình stack của thread/JVM, có thể chịu ảnh hưởng từ `-Xss`.
- Hệ điều hành, kiến trúc và runtime.
- Độ lớn frame của các method trên đường gọi.
- Mã biên dịch/JIT, inlining và các tối ưu cụ thể.
- Những method khác đang nằm trên stack trước khi đi vào đệ quy.
- Cách tạo thread và môi trường triển khai.

Vì vậy, không nên viết business rule kiểu “chỉ cho phép depth ≤ 5.000 vì máy lập trình viên đã chạy được”. Cần đặt giới hạn dựa trên **đặc tả dữ liệu và ngân sách tài nguyên** của hệ thống.

## 3. Hai đại lượng khác nhau: thời gian và độ sâu đệ quy

Một thuật toán có thể xử lý `n` phần tử nhưng không nhất thiết cần `n` frame cùng lúc.

Khi phân tích thuật toán, hãy tách:

- **Thời gian `T(n)`:** tổng số bước xử lý khi kích thước đầu vào là `n`.
- **Độ sâu gọi `D(n)`:** số frame đệ quy lớn nhất tồn tại đồng thời.
- **Bộ nhớ phụ `S(n)`:** cấu trúc bổ sung như mảng tạm, cache, queue, stack tường minh; nếu xét đầy đủ phải tính cả call stack.
- **Kích thước đầu ra:** bản thân kết quả có thể cần `O(n)` bộ nhớ dù thuật toán chỉ dùng vài biến tạm.

Một bảng định hướng:

| Thuật toán | Thời gian điển hình | Độ sâu call stack | Điều kiện |
| --- | --- | --- | --- |
| Tổng tuyến tính đệ quy | `O(n)` | `O(n)` | Mỗi lần giảm `n` đi 1 |
| Tổng tuyến tính vòng lặp | `O(n)` | `O(1)` | Không gọi đệ quy |
| Tìm kiếm nhị phân đệ quy | `O(log n)` | `O(log n)` | Mỗi bước giảm nửa khoảng |
| Duyệt cây đệ quy | `O(n)` | `O(h)` | `h` là chiều cao cây |
| Fibonacci đệ quy ngây thơ | `O(φ^n)` (xấp xỉ) | `O(n)` | Tính trùng nhiều bài toán con |
| Quicksort phân hoạch cân bằng | `O(n log n)` | `O(log n)` | Pivot cho phân hoạch tương đối đều |
| Quicksort phân hoạch lệch nặng | `O(n²)` | `O(n)` ở dạng đệ quy thông thường | Pivot tạo nhánh gần như toàn bộ phần tử |
| Merge sort top-down | `O(n log n)` | `O(log n)` | Còn có chi phí mảng tạm tùy cách triển khai |

`φ ≈ 1,618` là tỷ lệ vàng. Đây là mô hình tiệm cận, không phải số đo thời gian cụ thể cho máy của bạn.

**Không được đánh đồng `O(n)` thời gian với `O(n)` stack**. Một vòng lặp duyệt `n` phần tử dùng `O(1)` frame, còn một thuật toán chia để trị có thể xử lý toàn bộ `n` phần tử nhưng chỉ lồng `O(log n)` lời gọi.

## 4. Ba điều kiện để đệ quy có ý nghĩa

Đệ quy rõ ràng thường có ba thành phần.

### 4.1. Trường hợp cơ sở (*base case*)

Khi bài toán đủ nhỏ, kết quả được xác định mà không cần gọi tiếp:

```java
if (n <= 1) {
    return 1;
}
```

### 4.2. Bước tiến về cơ sở (*progress*)

Mỗi lời gọi con phải tiến gần hơn đến việc dừng:

```java
factorial(n - 1);
```

Nếu `n` âm hoặc không giảm, một lời gọi có thể không bao giờ tới base case. Vì vậy phải **xác định miền hợp lệ của đầu vào**, không chỉ thêm một dòng `if`.

### 4.3. Quy tắc ghép kết quả (*combine*)

Kết quả của bài toán lớn được tính từ kết quả bài toán nhỏ:

```java
return Math.multiplyExact(
        n,
        factorial(n - 1)
);
```

Trong thiết kế theo phong cách hàm, lời gọi có thể dùng đầu vào bất biến và trả kết quả mới. Điều này giúp chứng minh tính đúng theo quy nạp, nhưng **không loại bỏ chi phí tài nguyên của việc gọi method**.

Một hàm được xem là thuần nếu cùng đầu vào hợp lệ cho cùng kết quả và không tạo tác dụng phụ. Sự thuần túy nói về **ngữ nghĩa**, không bảo đảm độ sâu stack hay độ phức tạp tốt.

## 5. Ví dụ: giai thừa và giới hạn của long

Giai thừa có định nghĩa:

\[
0! = 1,\qquad n! = n \cdot (n-1)!\quad (n\ge 1)
\]

Đây là cấu trúc đệ quy tự nhiên. Nhưng `long` chỉ đủ chứa giai thừa đến `20!`; `21!` vượt `Long.MAX_VALUE`.

Phiên bản Java 17 có kiểm tra miền:

```java
public final class FactorialExamples {
    private FactorialExamples() {}

    private static void validate(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                    "n must be between 0 and 20"
            );
        }
    }

    static long recursive(int n) {
        validate(n);

        if (n <= 1) {
            return 1L;
        }

        return Math.multiplyExact(n, recursive(n - 1));
    }

    static long iterative(int n) {
        validate(n);

        long result = 1L;

        for (int i = 2; i <= n; i++) {
            result = Math.multiplyExact(result, i);
        }

        return result;
    }

    public static void main(String[] args) {
        System.out.println(recursive(5)); // 120
        System.out.println(iterative(5)); // 120
        System.out.println(iterative(20)); // 2432902008176640000
    }
}
```

### 5.1. Phân tích

Với `n` trong miền đã chặn:

| Phiên bản | Thời gian | Call-stack phụ | Ghi chú |
| --- | --- | --- | --- |
| `recursive` | `O(n)` | `O(n)` | Dễ đọc theo định nghĩa quy nạp |
| `iterative` | `O(n)` | `O(1)` | Một khung lời gọi; không có chuỗi đệ quy |

Trong code này `n ≤ 20` nên **cả hai đều an toàn với độ sâu rất nhỏ**. Việc chuyển sang vòng lặp không phải vì `recursive(20)` nguy hiểm, mà để hiểu cách xử lý khi **độ sâu không có giới hạn nhỏ được bảo đảm**.

Nếu cần tính `n!` lớn hơn, `BigInteger` có thể giải quyết **tràn giá trị số học**, nhưng **không** giải quyết stack overflow của phiên bản đệ quy tuyến tính.

```java
import java.math.BigInteger;

static BigInteger factorialBig(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;

    for (int i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }

    return result;
}
```

Ở phiên bản này, số lượng biến cục bộ là cố định, nhưng kích thước bit của `BigInteger` **tăng theo kết quả**. Không nên ghi “`O(1)` tổng bộ nhớ” cho một thuật toán tạo số lớn chỉ vì vòng lặp không thêm stack frame.

## 6. Tail recursion không được Java bảo đảm tối ưu

Một lời gọi đệ quy là **tail call** khi lời gọi ấy là thao tác cuối cùng của nhánh, không còn phép tính phải thực hiện sau khi lời gọi con trả về.

Đệ quy **không đuôi**:

```java
static long factorialRegular(int n) {
    if (n <= 1) {
        return 1L;
    }

    return Math.multiplyExact(n, factorialRegular(n - 1));
}
```

Sau `factorialRegular(n - 1)` còn phải nhân với `n`, nên phương thức gọi cần giữ trạng thái để tiếp tục tính.

Đệ quy **đuôi** với accumulator:

```java
static long factorialTail(int n, long accumulated) {
    if (n == 0) {
        return accumulated;
    }

    return factorialTail(
            n - 1,
            Math.multiplyExact(accumulated, n)
    );
}
```

Về mặt thuật toán, nếu runtime hỗ trợ **tail-call optimization (TCO)**, một lời gọi đuôi có thể được thực thi bằng cách tái sử dụng frame thay vì thêm frame. Tuy nhiên:

> **Java/JVM không cam kết tối ưu đệ quy đuôi trong ngữ nghĩa ngôn ngữ.** Không được giả định một method đệ quy đuôi sẽ chạy với `O(1)` call stack trong mọi JVM.

Do đó, trên Java, `factorialTail` vẫn có thể cần `O(n)` stack và tràn khi độ sâu quá lớn. Việc JIT có thể tối ưu một số chi tiết không phải hợp đồng để xây hệ thống tin cậy.

### 6.1. Vòng lặp là biến đổi chắc chắn hơn

Một accumulator có thể được chuyển thành trạng thái vòng lặp:

```java
static long factorialLoop(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("n out of range");
    }

    long accumulated = 1L;

    while (n > 0) {
        accumulated = Math.multiplyExact(accumulated, n);
        n--;
    }

    return accumulated;
}
```

Đây là cách chủ động bỏ chuỗi lời gọi đệ quy. Một số ngôn ngữ hoặc compiler có hỗ trợ tối ưu tail calls tốt hơn; điều đó **không nên suy rộng sang Java 17**.

### 6.2. Trampoline là lựa chọn nhưng có đánh đổi

Một kỹ thuật khác là biểu diễn bước tính tiếp theo dưới dạng giá trị/lambda rồi dùng vòng lặp để “nhún” qua các bước (*trampoline*). Nó có thể làm giảm độ sâu stack bằng cách dời tiến trình tính sang các đối tượng trên heap.

Nhưng trampoline có thể:

- Tạo thêm object/closure, gây phân bổ bộ nhớ và áp lực GC.
- Làm code và stack trace khó đọc hơn.
- Khiến mã nghiệp vụ đơn giản bị bọc trong abstraction lớn.

Khi có thể viết một vòng lặp rõ nghĩa hoặc dùng một thuật toán tốt hơn, đừng chọn trampoline chỉ để giữ hình thức “mọi thứ đều phải đệ quy”.

## 7. Độ sâu tuyến tính và độ sâu logarit

Điểm khác nhau quan trọng nhất là **mỗi bước giảm bài toán bao nhiêu**.

### 7.1. Giảm từng đơn vị

```java
solve(n) -> solve(n - 1)
```

Có khoảng `n` mức gọi. Do đó `D(n) = O(n)`.

### 7.2. Giảm một nửa

```java
solve(n) -> solve(n / 2)
```

Độ sâu khoảng:

\[
D(n)=1+D(\lfloor n/2\rfloor)=O(\log n)
\]

Với `n` khoảng một triệu phần tử, số lần chia đôi chỉ vào khoảng hai mươi. Con số này minh họa tốc độ tăng theo logarit; không phải tuyên bố một frame luôn có kích thước cố định trên mọi runtime.

### 7.3. Chia thành hai bài toán con

```text
solve(n)
  ├── solve(n/2)
  └── solve(n/2)
```

Nếu xử lý nhánh trái xong mới đi sang nhánh phải, **không phải mọi frame của cả hai nhánh cùng tồn tại trên call stack**. Độ sâu có thể vẫn là `O(log n)` khi cây đệ quy cân bằng, dù tổng số lời gọi nhiều hơn.

Điều này cũng giải thích tại sao **đệ quy nhiều nhánh không tự động có độ sâu stack bằng số lượng toàn bộ node trong cây lời gọi**. Phải phân tích **đường đi sâu nhất tại một thời điểm**.

## 8. Cây: độ cao quyết định độ sâu đệ quy

Một cây có `n` node có thể cân bằng hoặc rất lệch.

<text color="secondary">Mô hình hai trường hợp:</text>

```text
Cây gần cân bằng:             Cây chỉ có một nhánh:

          1                         1
       /     \                      |
      2       3                     2
     / \     / \                    |
    4   5   6   7                   3
                                   |
                                   4
                                   |
                                   5
```

Đặt `h` là **số node trên đường đi từ gốc tới lá sâu nhất**:

- Cây cân bằng với branching factor giới hạn thường có `h = O(log n)`.
- Cây suy biến thành chuỗi có `h = O(n)`.
- Một hàm duyệt đệ quy theo chiều sâu có độ sâu gọi `O(h)`, không phải lúc nào cũng `O(log n)`.

Đây là lý do **định dạng đầu vào** đặc biệt quan trọng. Một tập dữ liệu gần cân bằng trong môi trường phát triển có thể chuyển thành cây sâu hàng chục nghìn mức khi nhận dữ liệu từ ngoài.

### 8.1. Một hàm duyệt cây tự nhiên

Giả sử node có một giá trị và danh sách node con:

```java
record Node(int value, List<Node> children) {
    Node {
        children = List.copyOf(children);
    }
}
```

Hàm tính tổng đệ quy:

```java
static long sumRecursive(Node root) {
    long total = root.value();

    for (Node child : root.children()) {
        total = Math.addExact(total, sumRecursive(child));
    }

    return total;
}
```

Trong mỗi lần duyệt node, ta cộng tổng của từng cây con. Nếu cây hợp lệ, không có chu trình và mọi node được xử lý một lần, thời gian là `O(n)`, **call stack là `O(h)`**.

Nếu dữ liệu thực tế có thể là một cấu trúc **đồ thị có chu trình**, cách đệ quy trên không còn an toàn hoặc thậm chí không kết thúc. Khi đó cần thêm quy tắc phát hiện node đã thăm. Bài toán cây và bài toán đồ thị không được đánh đồng.

## 9. Duyệt cây sâu bằng ngăn xếp tường minh

Nếu `h` có thể lớn và không có giới hạn đáng tin cậy, ta có thể chuyển các frame đệ quy thành **frame dữ liệu do chương trình kiểm soát**.

Một cách đơn giản là đẩy toàn bộ node con vào `ArrayDeque<Node>`. Tuy nhiên, nếu cây có **một node gốc chứa cực nhiều node con**, worklist có thể giữ gần `n` node cùng lúc. Vì vậy, để minh họa phương án sát với `O(h)` bộ nhớ phụ, ta dùng **iterator frame**: chỉ giữ trạng thái duyệt của **từng mức trên đường hiện tại**.

### 9.1. Chương trình Java 17 hoàn chỉnh

Lưu mã thành `DeepTreeTraversalDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public class DeepTreeTraversalDemo {

    record Node(int value, List<Node> children) {
        Node {
            Objects.requireNonNull(children, "children");
            children = List.copyOf(children);
        }
    }

    // Chỉ phù hợp khi chiều cao cây có giới hạn an toàn.
    static long sumRecursive(Node node) {
        long result = node.value();

        for (Node child : node.children()) {
            result = Math.addExact(result, sumRecursive(child));
        }

        return result;
    }

    // Một frame dữ liệu thay cho frame lời gọi Java.
    record Frame(Iterator<Node> remainingChildren) {}

    // Duyệt sâu không tạo chuỗi lời gọi đệ quy.
    static long sumIterative(Node root) {
        Objects.requireNonNull(root, "root");

        long total = root.value();
        Deque<Frame> stack = new ArrayDeque<>();

        stack.push(new Frame(root.children().iterator()));

        while (!stack.isEmpty()) {
            Frame current = stack.peek();

            if (!current.remainingChildren().hasNext()) {
                stack.pop();
                continue;
            }

            Node child = current.remainingChildren().next();
            total = Math.addExact(total, child.value());

            stack.push(new Frame(child.children().iterator()));
        }

        return total;
    }

    static Node makeChain(int length) {
        if (length <= 0) {
            throw new IllegalArgumentException(
                    "length must be positive"
            );
        }

        Node current = new Node(1, List.of());

        // Xây chuỗi từ lá lên gốc bằng vòng lặp.
        for (int i = 1; i < length; i++) {
            current = new Node(1, List.of(current));
        }

        return current;
    }

    public static void main(String[] args) {
        Node small = new Node(1, List.of(
                new Node(2, List.of()),
                new Node(3, List.of(
                        new Node(4, List.of())
                ))
        ));

        System.out.println(sumRecursive(small)); // 10
        System.out.println(sumIterative(small)); // 10

        Node veryDeep = makeChain(50_000);

        // Không gọi sumRecursive trên veryDeep:
        // stack của JVM có thể không chịu được độ sâu này.
        System.out.println(sumIterative(veryDeep)); // 50000
    }
}
```

### 9.2. Chương trình đã giải quyết điều gì?

- `Node` là record; danh sách con được sao chép bằng `List.copyOf` trong constructor. Trong ví dụ, các node được xây như một cây **không có chu trình**.
- `sumRecursive` dùng một Java frame trên mỗi cấp dọc đường gọi; độ sâu `O(h)`.
- `sumIterative` dùng **một phương thức** với vòng lặp; thông tin “đang xử lý con thứ mấy” được giữ trong `Frame` trên `ArrayDeque`.
- Mỗi mức đang mở giữ một iterator, nên worklist tường minh có kích thước `O(h)` trên một cây hợp lệ; call-stack Java của chính `sumIterative` không tăng theo `h`.
- `makeChain(50_000)` cố tình dựng cây suy biến; đoạn demo **không** yêu cầu thử gây `StackOverflowError` để chứng minh.
- `Math.addExact` làm lộ tình huống tràn `long` thay vì âm thầm cho kết quả sai.

**Đánh đổi:** Phiên bản iterative tạo `Frame` và `Iterator` trên heap, phải tự giữ trạng thái duyệt. Với cây nhỏ và chiều cao được kiểm soát, phiên bản đệ quy ngắn gọn hơn. Với cây rất sâu hoặc dữ liệu đầu vào không đáng tin, phiên bản iterative dễ kiểm soát nguy cơ stack overflow hơn.

### 9.3. Đừng nhầm O(h) với O(1) bộ nhớ tổng

Ngay cả thuật toán iterative ở trên vẫn dùng **O(h) frame dữ liệu trên heap**. Ngoài ra, chính cây có `n` node tồn tại trong heap. Chúng ta chỉ loại bỏ **chuỗi Java call stack sâu theo h**, chứ không biến toàn bộ phép duyệt thành phép tính sử dụng không gian cố định.

Nếu muốn không lưu toàn bộ cây, có thể cần cách đọc dữ liệu streaming, xử lý theo lô hoặc cấu trúc lưu trữ khác. Những giải pháp đó có hợp đồng I/O và tài nguyên riêng.

## 10. Đồ thị và chu trình: độ sâu chưa phải vấn đề duy nhất

Một cây có một đường từ gốc đến mỗi node. Đồ thị tổng quát có thể có **chu trình**, nên quy tắc “mỗi node gọi tiếp các node kề” có thể không dừng:

```text
A → B → C
↑       |
└───────┘
```

Duyệt đồ thị cần đánh dấu những node đã thăm, hoặc dùng chiến lược phù hợp với yêu cầu đường đi.

Ví dụ DFS lặp, có khả năng xử lý chu trình:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class GraphTraversalDemo {

    static Set<String> reachable(
            Map<String, List<String>> graph,
            String start
    ) {
        Set<String> visited = new HashSet<>();
        Deque<String> pending = new ArrayDeque<>();

        pending.push(start);

        while (!pending.isEmpty()) {
            String node = pending.pop();

            if (!visited.add(node)) {
                continue;
            }

            for (String neighbor : graph.getOrDefault(
                    node, List.of()
            )) {
                if (!visited.contains(neighbor)) {
                    pending.push(neighbor);
                }
            }
        }

        return visited;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
                "A", List.of("B"),
                "B", List.of("C"),
                "C", List.of("A", "D"),
                "D", List.of()
        );

        System.out.println(reachable(graph, "A").size()); // 4
    }
}
```

Phân tích:

- Nếu đồ thị có `V` đỉnh và `E` cạnh, DFS với adjacency list và `visited` thường có thời gian `O(V + E)`.
- `visited` cần bộ nhớ `O(V)` trong trường hợp xấu nhất.
- Worklist lưu những node chưa xử lý; với đoạn code này, nó có thể chứa nhiều mục trùng trước khi node được đánh dấu đã thăm, nên bộ nhớ pending có thể tăng theo số cạnh trong trường hợp tổng quát. Có thể tránh nhiều mục trùng bằng cách đánh dấu khi đưa vào stack nếu ngữ nghĩa duyệt cho phép.
- Kết quả trả về là `Set`, không cam kết thứ tự duyệt; code chỉ cần **tập các node đến được**, không phải một thứ tự DFS cụ thể.

Đệ quy hoặc vòng lặp đều phải xác định quy tắc **visited**, **thứ tự duyệt**, **giới hạn bộ nhớ** và có thể cả chính sách với dữ liệu thay đổi đồng thời.

### 10.1. DFS và BFS có đánh đổi khác nhau

| Chiến lược | Cấu trúc thường dùng | Tài nguyên cần quan tâm | Thích hợp |
| --- | --- | --- | --- |
| DFS đệ quy | Call stack | `O(h)` trên cây; có thể tràn stack | Cây có chiều cao nhỏ/giới hạn |
| DFS lặp | `Deque` trên heap | Kích thước frontier/visited | Đồ thị hoặc cây sâu |
| DFS với iterator frames | `Deque<Frame>` | `O(h)` frame trên cây | Cần tránh Java recursion sâu nhưng muốn duyệt theo từng cấp |
| BFS | Queue | Có thể giữ cả một lớp rất rộng | Tìm đường đi ít cạnh nhất trên đồ thị không trọng số |

**BFS không mặc nhiên tiết kiệm bộ nhớ hơn DFS.** Trên cây rất rộng, queue của BFS có thể lớn hơn nhiều so với đường sâu nhất của DFS.

Nếu yêu cầu là tìm đường đi ngắn nhất theo số cạnh, BFS có lý do nghiệp vụ rõ. Nếu chỉ duyệt mọi node để tính tổng và cây có chiều cao đã biết, DFS có thể đơn giản hơn.

## 11. Fibonacci: đệ quy nông hơn không có nghĩa là nhanh

Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)
\]

Phiên bản đệ quy trực tiếp:

```java
static long fibonacciNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n < 2) {
        return n;
    }

    return fibonacciNaive(n - 1) + fibonacciNaive(n - 2);
}
```

Với `n` nhỏ, code rất gần định nghĩa toán học. Nhưng mỗi lời gọi lại tính các bài toán con trùng:

```text
F(5)
 ├─ F(4)
 │   ├─ F(3)
 │   │   ├─ F(2)
 │   │   └─ F(1)
 │   └─ F(2)
 └─ F(3)
     ├─ F(2)
     └─ F(1)
```

`F(3)`, `F(2)`... bị tính lặp lại. Độ sâu call stack chỉ khoảng `O(n)` nhưng **thời gian xấp xỉ `O(φ^n)`**, rất tốn kém khi `n` tăng.

**Rút ra:** Ngay cả khi stack chưa tràn, một thuật toán đệ quy vẫn có thể không phù hợp vì **số lời gọi quá lớn**.

### 11.1. Memoization: giảm thời gian, chưa giải quyết chiều sâu

Memoization lưu kết quả các bài toán con đã tính:

```java
import java.util.HashMap;
import java.util.Map;

static long fibonacciMemo(
        int n,
        Map<Integer, Long> memo
) {
    if (n < 2) {
        return n;
    }

    Long cached = memo.get(n);

    if (cached != null) {
        return cached;
    }

    long value = Math.addExact(
            fibonacciMemo(n - 1, memo),
            fibonacciMemo(n - 2, memo)
    );

    memo.put(n, value);
    return value;
}
```

Trong miền `0 ≤ n ≤ 92`, memoization giảm thời gian từ cấp số mũ về `O(n)`, nhưng lần đi sâu đầu tiên vẫn có **`O(n)` call stack**, đồng thời cache cần `O(n)` phần tử.

Đừng nói “dùng cache là hết stack overflow”. **Memo giải quyết tính toán trùng, không tự loại bỏ lời gọi đệ quy sâu**.

### 11.2. Dynamic programming từ dưới lên

Phiên bản lặp có thể tránh cả số lời gọi cấp số mũ lẫn stack sâu:

```java
public final class FibonacciIterative {
    private FibonacciIterative() {}

    static long calculate(int n) {
        // F(92) còn vừa long; F(93) thì không.
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException(
                    "n must be between 0 and 92"
            );
        }

        if (n < 2) {
            return n;
        }

        long previous = 0L;
        long current = 1L;

        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }

        return current;
    }

    public static void main(String[] args) {
        System.out.println(calculate(10)); // 55
        System.out.println(calculate(92)); // 7540113804746346429
    }
}
```

| Giải pháp | Thời gian | Call stack | Dữ liệu bổ sung |
| --- | --- | --- | --- |
| Đệ quy ngây thơ | `O(φ^n)` | `O(n)` | Không có cache |
| Đệ quy memo | `O(n)` | `O(n)` | Cache `O(n)` |
| Lặp hai biến `long` | `O(n)` | `O(1)` | `O(1)` với số học fixed-width |

Nếu muốn Fibonacci cho `n` rất lớn, dùng `BigInteger` hoặc thuật toán khác như **fast doubling** với số bước phụ thuộc `log n`. Tuy nhiên, với `BigInteger`, kích thước số và chi phí phép toán tăng theo `n`; không được diễn giải “`O(log n)` bước đệ quy” thành “`O(log n)` toàn bộ thời gian và bộ nhớ” khi bỏ qua chi phí số nguyên lớn.

## 12. Chia để trị: khi đệ quy là lựa chọn hợp lý

Không phải luôn nên tránh đệ quy. Nhiều thuật toán giảm kích thước đầu vào đủ nhanh nên độ sâu nhỏ.

### 12.1. Tìm kiếm nhị phân

Trên mảng **đã sắp xếp tăng dần**, tìm kiếm nhị phân chia đôi khoảng tìm kiếm:

```java
static int binarySearchRecursive(
        int[] sorted,
        int target,
        int low,
        int high
) {
    if (low > high) {
        return -1;
    }

    int middle = low + (high - low) / 2;

    if (sorted[middle] == target) {
        return middle;
    }

    if (sorted[middle] < target) {
        return binarySearchRecursive(
                sorted, target, middle + 1, high
        );
    }

    return binarySearchRecursive(
            sorted, target, low, middle - 1
    );
}
```

Mỗi bước giảm khoảng còn lại khoảng một nửa, nên:

- Thời gian `O(log n)`.
- Call-stack đệ quy `O(log n)`.
- Điều kiện đúng: mảng đã được sắp xếp theo thứ tự tương ứng với phép so sánh.

Một phiên bản vòng lặp `O(1)` call stack:

```java
static int binarySearchIterative(int[] sorted, int target) {
    int low = 0;
    int high = sorted.length - 1;

    while (low <= high) {
        int middle = low + (high - low) / 2;

        if (sorted[middle] == target) {
            return middle;
        }

        if (sorted[middle] < target) {
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }

    return -1;
}
```

Với tìm kiếm nhị phân, cả hai lựa chọn đều dễ hiểu và depth nhỏ; không nên tuyên bố một phiên bản luôn nhanh hơn nếu chưa có phép đo với compiler/runtime thực tế.

### 12.2. Merge sort

Merge sort phân mảng làm hai phần, sắp từng phần rồi gộp. Độ sâu lời gọi là `O(log n)` nếu luôn chia gần nửa, thời gian `O(n log n)`, nhưng thường cần **mảng tạm `O(n)`** ở những cách triển khai chuẩn trên mảng.

Vì vậy, nói “merge sort dùng `O(log n)` bộ nhớ vì recursion depth là log n” là **thiếu**: đó chỉ là một phần của bộ nhớ phụ; còn có cấu trúc phục vụ merge.

### 12.3. Quicksort và bẫy phân hoạch lệch

Quicksort có thể rất nhanh trên nhiều kiểu dữ liệu, nhưng nếu pivot liên tục tạo một phân hoạch có `n - 1` phần tử và một phân hoạch rỗng:

```text
sort(n)
  └─ sort(n-1)
      └─ sort(n-2)
          └─ ...
```

Thuật toán có thể rơi vào:

- Thời gian `O(n²)`.
- Độ sâu call stack `O(n)` nếu cài đặt gọi đệ quy thông thường trên nhánh dài.

Một chiến lược là **chỉ đệ quy trên phân hoạch nhỏ hơn, xử lý phân hoạch lớn hơn bằng vòng lặp**, giúp chặn độ sâu đệ quy còn `O(log n)` ngay cả khi các phân hoạch lệch, trong khi thời gian xấu nhất của quy tắc pivot vẫn có thể là `O(n²)`.

Các biện pháp như chọn pivot tốt hơn, randomization hoặc introspective sort còn giúp hạn chế những trường hợp cực đoan. Khi phát triển ứng dụng thông thường, hãy ưu tiên **`Arrays.sort`/`List.sort` và thư viện đã được kiểm chứng** thay vì tự viết một quicksort không xử lý đầu vào suy biến.

## 13. Stream không phải thuốc giải tự động cho đệ quy sâu

Stream API giúp biểu diễn pipeline:

```java
import java.util.stream.LongStream;

long sum = LongStream.rangeClosed(1, 100_000)
        .sum();

System.out.println(sum); // 5000050000
```

Pipeline này không cần người viết tự gọi đệ quy trên từng số. Tuy nhiên, **đổi code sang Stream không làm mọi phép toán bên trong trở nên an toàn với độ sâu**.

Ví dụ:

```java
List<Node> roots = getRoots();

List<Long> totals = roots.stream()
        .map(MyTreeUtils::sumRecursive)
        .toList();
```

Đây là mã phác họa với `Node`, `getRoots` và `MyTreeUtils` do ứng dụng định nghĩa. Nếu `sumRecursive` vẫn đệ quy theo một cây cực sâu, **mỗi lời gọi mapper vẫn có thể tràn call stack**. Stream chỉ thay đổi cách duyệt `roots`; nó không biến lời gọi đệ quy nằm trong mapper thành vòng lặp.

### 13.1. Lazy evaluation và độ sâu của nguồn

Một số Stream có thể sinh dữ liệu mà không giữ toàn bộ danh sách:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> countdown = Stream.iterate(
        5,
        n -> n > 0,
        n -> n - 1
).toList();

System.out.println(countdown); // [5, 4, 3, 2, 1]
```

Nhưng `toList()` vẫn phải giữ toàn bộ kết quả, và một Stream vô hạn không có thao tác dừng có thể không hoàn tất.

Các thuật toán trên cây/đồ thị đôi khi phù hợp với một `Spliterator` hoặc iterator tùy chỉnh. Điều đó không làm biến mất yêu cầu quản lý worklist, visited set và giới hạn bộ nhớ; chỉ **đưa trạng thái duyệt sang abstraction khác**.

### 13.2. Parallel stream có làm giảm recursion depth không?

Không thể khẳng định. Nếu callback gọi một hàm đệ quy sâu, chạy trên nhiều worker thread có thể tạo nhiều call stack sâu đồng thời. Song song hóa không chữa bản chất độ sâu, và còn tăng áp lực tài nguyên.

Nếu pipeline dùng phép giảm có tính kết hợp và các callback thuần, xử lý song song có thể phù hợp cho **bài toán đủ lớn**. Nhưng trước hết phải có thuật toán đúng, dữ liệu có bất biến, cơ chế gộp an toàn và hiểu giới hạn thread/stack.

## 14. StackOverflowError: nên phản ứng thế nào?

`StackOverflowError` là một loại `Error`, không phải ngoại lệ nghiệp vụ để xử lý theo luồng bình thường.

Trong ứng dụng sản xuất, khi gặp stack overflow:

1. **Xác định chuỗi lời gọi:** có vô tình gọi vòng qua lại không, hoặc có chu trình trong đối tượng/dữ liệu không?
2. **Xem miền dữ liệu:** cây có thể lệch, đầu vào có thể tạo độ sâu bất thường, có phải dữ liệu do bên ngoài kiểm soát không?
3. **Xem độ phức tạp:** thuật toán đang làm việc tuyến tính hay lặp lại bài toán con?
4. **Chọn thay đổi gốc:** sửa base case, đổi sang vòng lặp, explicit stack, DP hoặc thuật toán khác.
5. **Thiết kế giới hạn:** chặn độ sâu/độ lớn hợp lệ ở ranh giới nếu nghiệp vụ cho phép.

**Không nên dùng `catch (StackOverflowError)` làm cách điều khiển bình thường** để “thử đệ quy, nếu lỗi thì chuyển sang vòng lặp”. Khi stack đã cạn, ứng dụng có thể không còn đủ tài nguyên để thực hiện một nhánh phục hồi đáng tin, còn các tác dụng phụ trước đó có thể đã xảy ra.

### 14.1. Vì sao không chỉ tăng `-Xss`?

`-Xss` có thể ảnh hưởng đến stack size của thread, nhưng:

- Nó chỉ **dời ngưỡng** nếu thuật toán có độ sâu không bị chặn.
- Mỗi thread có stack riêng; tăng stack cho nhiều thread có thể làm tăng đáng kể nhu cầu bộ nhớ/native memory.
- Hành vi và giới hạn còn phụ thuộc JVM, hệ điều hành và môi trường.
- Nó không sửa trường hợp **đệ quy vô hạn** hoặc **độ phức tạp thời gian quá tệ**.

Điều chỉnh `-Xss` có thể hữu ích khi workload đã được phân tích và có **giới hạn độ sâu rõ ràng**. Đây là quyết định vận hành cần thử nghiệm với cấu hình thực tế, không phải bản sửa mặc định cho lỗi thiết kế thuật toán.

## 15. Nhiều thread, nhiều stack và áp lực bộ nhớ

Trong ứng dụng server, số thread không chỉ ảnh hưởng CPU mà còn ảnh hưởng đến bộ nhớ dành cho stack và nhiều loại tài nguyên khác.

Giả sử mỗi request dùng một worker thread và xử lý một cây có thể sâu. Nếu `k` request cùng gọi một hàm đệ quy trên những cây sâu, hệ thống có thể có **k call stack tăng sâu đồng thời**.

Sơ đồ:

```text
Thread A: request A → DFS depth hA → nhiều frames
Thread B: request B → DFS depth hB → nhiều frames
Thread C: request C → DFS depth hC → nhiều frames
...
Heap dùng chung: các cây, cache, ArrayDeque, kết quả
```

Một thuật toán trông ổn khi chỉ có một request có thể gặp giới hạn khác khi có hàng trăm request.

Những câu hỏi cần cân nhắc:

- Một request có thể giữ bao nhiêu node/level?
- Có thể có bao nhiêu request đồng thời?
- Thread stack và native memory có được dự trù?
- Có giới hạn thời gian thực thi và cơ chế hủy không?
- Có phải tạo toàn bộ kết quả trong RAM không?
- Có thể phân trang, streaming hoặc chia lô mà vẫn giữ đúng bất biến nghiệp vụ không?

Dù dùng vòng lặp thay đệ quy, một worklist lớn cũng có thể làm tăng **heap pressure** và hoạt động GC. Không có phương án nào “không tốn bộ nhớ”; chỉ có **mô hình tiêu thụ tài nguyên khác nhau**.

## 16. Lựa chọn thuật toán dựa trên dữ liệu và mục tiêu

Bảng quyết định dưới đây là gợi ý, không phải một luật máy móc.

| Bài toán và ràng buộc | Lựa chọn nên cân nhắc | Tránh giả định |
| --- | --- | --- |
| Cây nhỏ, chiều cao chặn chắc chắn | Đệ quy trực tiếp | “Cây có ít node thì luôn nông”; một chuỗi vẫn có thể sâu |
| Cây/AST nhập từ bên ngoài, có thể sâu | Vòng lặp + explicit frames | Heap stack không có giới hạn |
| Duyệt đồ thị có chu trình | DFS/BFS + visited | Chỉ cần base case là chống được cycle |
| Tìm kiếm trên mảng có thứ tự | Binary search đệ quy hoặc vòng lặp | Mảng chưa sắp cũng dùng được |
| Đệ quy giảm gần nửa mỗi lần | Chia để trị với depth `O(log n)` | Cứ chia nhiều nhánh thì depth bằng n |
| Fibonacci/số cách đếm có bài toán con trùng | Memoization hoặc bottom-up DP | Memo tự loại bỏ stack sâu |
| Sắp xếp dữ liệu ứng dụng | Thư viện sort và comparator phù hợp | Quicksort tự viết luôn nhanh và an toàn |
| Tổng hợp có phép gộp kết hợp | `reduce`/`collect`, cân nhắc parallel khi có đo đạc | Parallel luôn nhanh hơn |
| Chuỗi tác vụ dài có bước trạng thái đơn giản | Vòng lặp/state machine | Tail recursion Java chắc chắn TCO |
| Dữ liệu rất lớn và không cần giữ hết | Iterator, streaming, batching | Chuyển sang Stream rồi `toList` là tiết kiệm RAM |
| Tính toán lớn trên một số nguyên lớn | `BigInteger` và thuật toán phù hợp | Bỏ overflow là bỏ luôn mọi chi phí bộ nhớ |

### 16.1. Lưu đồ lựa chọn

```mermaid
flowchart TD
    A["Bài toán có thể dùng đệ quy"] --> B{"Độ sâu tối đa được chứng minh là nhỏ?"}
    B -->|Có| C{"Số bài toán con bị tính lại nhiều?"}
    C -->|Có| D["Memoization / DP"]
    C -->|Không| E["Đệ quy có thể phù hợp"]
    B -->|Không hoặc không biết| F{"Mỗi bước có trạng thái lặp rõ ràng?"}
    F -->|Có| G["Vòng lặp / state machine"]
    F -->|Không| H["Explicit stack / queue / thuật toán khác"]
    D --> I["Đánh giá cả time, stack, heap"]
    E --> I
    G --> I
    H --> I
    I --> J["Kiểm thử dữ liệu biên + đo thực tế"]
```

Lưu đồ gợi ý một cách suy luận: **không biết độ sâu tối đa** là một tín hiệu phải nghiêm túc đánh giá rủi ro, đặc biệt với dữ liệu người dùng có thể kiểm soát.

## 17. Kiểm thử với dữ liệu sâu mà không cố gây crash

Một bộ kiểm thử tốt không cần cố tình làm JVM cạn stack trong mỗi lần chạy CI. Có thể kiểm tra:

1. **Tính đúng với dữ liệu nhỏ:** so sánh đệ quy và iterative trên cây nhỏ.
2. **Độ sâu được tạo có kiểm soát:** xây cây chuỗi bằng vòng lặp, chạy thuật toán iterative.
3. **Tài nguyên giới hạn:** đặt timeout của test và kiểm soát kích thước input.
4. **Các bất biến:** tổng node được tính đúng, không thay đổi cây nguồn, visited không lặp vô hạn.
5. **Tràn số:** kiểm tra khi phép tính `long` vượt miền.
6. **Cấu trúc khác nhau:** cây cân bằng, cây lệch, cây rất rộng, cây chỉ một node.
7. **Chu trình:** chỉ áp dụng cho thuật toán đồ thị có visited, không đưa cycle vào API yêu cầu tree thuần.

### 17.1. JUnit 5: hai phép duyệt phải đồng nhất trên cây nhỏ

Giả sử `DeepTreeTraversalDemo` được đặt trong cùng package test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class DeepTreeTraversalDemoTest {

    @Test
    void recursiveAndIterativeAgreeOnSmallTree() {
        var tree = new DeepTreeTraversalDemo.Node(
                10, List.of(
                        new DeepTreeTraversalDemo.Node(
                                20, List.of()
                        ),
                        new DeepTreeTraversalDemo.Node(
                                30, List.of(
                                        new DeepTreeTraversalDemo.Node(
                                                40, List.of()
                                        )
                                )
                        )
                )
        );

        assertEquals(
                DeepTreeTraversalDemo.sumRecursive(tree),
                DeepTreeTraversalDemo.sumIterative(tree)
        );
    }

    @Test
    void iterativeTraversalHandlesDeepChain() {
        var chain = DeepTreeTraversalDemo.makeChain(50_000);

        assertEquals(
                50_000L,
                DeepTreeTraversalDemo.sumIterative(chain)
        );
    }
}
```

Bài test thứ hai **không gọi** `sumRecursive` trên cây 50.000 mức. Vì giới hạn stack phụ thuộc runtime, một test trông đợi “nhất định sẽ ném `StackOverflowError`” là không portable và có thể ảnh hưởng ổn định của cả test process.

### 17.2. Metamorphic test trên cấu trúc cây

Khi đã có một hàm tính tổng, có thể kiểm tra quan hệ:

> Hoán vị thứ tự các cây con của một node **không làm đổi tổng**, nếu phép tổng không có side effect và số học hợp lệ.

Một quan hệ khác:

> Thêm một node lá với giá trị `k` phải làm tổng tăng đúng `k`, nếu không tràn và node mới chỉ xuất hiện một lần.

Các quan hệ này giúp kiểm chứng thuật toán iterative mà không cần tạo expected thủ công cho mọi cây lớn. Nhưng một hàm sai luôn trả `0` vẫn có thể vượt qua quan hệ hoán vị, nên phải kết hợp các ví dụ nhỏ có expected cụ thể.

## 18. Đo hiệu năng: đo điều gì và làm sao tránh kết luận sai?

Khi lựa chọn đệ quy hay vòng lặp, không nên dựa vào một vòng `System.nanoTime()` chạy một lần rồi kết luận chung.

Cần phân biệt:

- **Wall-clock latency:** thời gian đáp ứng một phép xử lý.
- **Throughput:** số lượng công việc hoàn tất trong một khoảng thời gian.
- **CPU usage:** chi phí tính toán thực tế.
- **Call-stack depth:** đường lời gọi sâu nhất.
- **Heap allocation:** số object/frame dữ liệu được tạo.
- **GC pressure:** chi phí thu gom rác.
- **Peak memory và native memory:** đặc biệt khi có nhiều thread.
- **Tỷ lệ lỗi và tail latency:** khi có dữ liệu bất thường hoặc tải đồng thời.

### 18.1. Vì sao microbenchmark Java dễ sai?

Các yếu tố gây nhiễu:

- JIT warmup và compilation tier.
- Dead-code elimination nếu kết quả không được dùng.
- Constant folding khi dữ liệu quá đơn giản.
- GC, CPU frequency scaling, cache, thermal throttling.
- Dữ liệu không phản ánh tỷ lệ cây cân bằng/cây lệch của production.
- Benchmark trộn cả thời gian **xây dữ liệu** với thời gian **duyệt dữ liệu**.
- Nhiều thread hoặc những tiến trình khác trên máy tác động vào kết quả.

Nếu cần so sánh microbenchmark nghiêm túc, cân nhắc **JMH** với input được xây đúng cách và kết quả được tiêu thụ. Kết quả đo chỉ có ý nghĩa với **phiên bản JDK, cấu hình, workload và môi trường** đã thử.

### 18.2. Phương pháp kiểm chứng hợp lý

1. Xác định **tính đúng của thuật toán** bằng unit/property/metamorphic tests.
2. Phân tích `T(n)`, `D(n)` và cấu trúc bộ nhớ trước khi đo.
3. Chuẩn bị ít nhất ba dạng dữ liệu: **cân bằng**, **suy biến sâu**, **rất rộng**.
4. Tách đo phần **xây input** khỏi phần **xử lý input**.
5. Ghi JDK, JVM options, CPU, số thread và dataset.
6. Đo latency/throughput, allocations và peak memory; dùng profiler/JFR khi cần.
7. Đánh giá giới hạn vận hành dưới tải đồng thời, không chỉ thời gian chạy một lần.

Không nên tăng `-Xss` và gọi kết quả đo đó là “đã tối ưu thuật toán”, hoặc giảm độ sâu test đến mức bỏ qua toàn bộ trường hợp gây vấn đề.

## 19. Các lỗi suy luận thường gặp

**“Hàm thuần không gây stack overflow.”** Sai. Hàm thuần vẫn có thể đệ quy quá sâu, lặp vô hạn hoặc dùng quá nhiều bộ nhớ.

**“Độ phức tạp thời gian `O(n)` nghĩa là call stack `O(n)`.”** Sai. Vòng lặp có thể dùng `O(1)` call stack.

**“Tail recursion trong Java chắc chắn được tối ưu.”** Sai. Không có bảo đảm tail-call optimization để dựa vào khi xác định giới hạn tài nguyên.

**“Memoization làm Fibonacci đệ quy vừa nhanh vừa không cần stack.”** Sai. Nó giảm số bài toán con tính lại nhưng vẫn có thể giữ `O(n)` frame.

**“Cây có nhiều node thì phải sâu.”** Không nhất thiết. Cây cân bằng có chiều cao nhỏ so với số node; cây suy biến mới có chiều cao tuyến tính.

**“Duyệt DFS lặp sử dụng `O(1)` tổng bộ nhớ.”** Sai. Worklist hoặc iterator frames nằm trên heap và có thể tăng theo cấu trúc dữ liệu.

**“BFS luôn tiết kiệm bộ nhớ hơn DFS.”** Sai. BFS có thể giữ cả một lớp cực rộng.

**“Đổi sang Stream là không còn recursion.”** Sai. Mapper hoặc collector tùy chỉnh vẫn có thể đệ quy.

**“Chạy parallel sẽ chia recursion depth cho số thread.”** Không có hợp đồng như vậy. Mỗi worker vẫn có stack riêng và có thể xử lý một input rất sâu.

**“Gặp `StackOverflowError` thì bắt lỗi rồi chạy lại.”** Không nên dùng `Error` do cạn tài nguyên như luồng nghiệp vụ bình thường; phải giải quyết độ sâu và quyền sở hữu tài nguyên.

**“Tăng `-Xss` là cách sửa an toàn, không có chi phí.”** Sai. Ngưỡng có thể tăng nhưng chi phí bộ nhớ mỗi thread và rủi ro vận hành cũng thay đổi.

**“BigInteger giúp giải quyết cả stack overflow.”** Sai. Nó giải quyết giới hạn biểu diễn số, không tự thay đổi cách gọi đệ quy.

**“Một quicksort luôn có `O(log n)` stack.”** Sai với cài đặt đệ quy thông thường khi phân hoạch quá lệch; phải xét thuật toán và cách xử lý nhánh lớn.

**“Độ sâu gọi là `O(log n)` nghĩa là tổng bộ nhớ phụ cũng `O(log n)`.”** Sai nếu thuật toán còn mảng tạm, cache hoặc kết quả lớn.

**“Một test gây stack overflow ở máy A thì máy B phải lỗi đúng ở depth ấy.”** Sai. Giới hạn phụ thuộc JVM và cấu hình, không nên dùng số lần gọi cụ thể như một API contract.

## 20. Bài tập vận dụng

### Bài 1 — Xác định độ sâu và thời gian

Cho:

```java
static int count(int n) {
    if (n == 0) return 0;
    return 1 + count(n - 1);
}
```

Hãy xác định `T(n)` và `D(n)` với `n ≥ 0`. Viết phiên bản vòng lặp có cùng kết quả, bổ sung chính sách đầu vào âm, và nêu vì sao input âm khiến bản gốc không tới base case.

**Gợi ý:** `T(n) = O(n)`; `D(n) = O(n)`; vòng lặp có `O(1)` call stack.

### Bài 2 — Đệ quy đuôi và Java

Cho `factorialTail(n, acc)`. Nó có phải tail recursive không? Java 17 có cam kết biến nó thành vòng lặp không? Nếu không, hãy chuyển sang `while` và nêu giới hạn `long` tại `20!`.

### Bài 3 — Hai cây cùng số node

Một cây có `2^20 - 1` node gần cân bằng; một cây khác là một chuỗi cùng số node. Hãy so sánh chiều cao và mức call-stack DFS đệ quy. Vì sao dùng số lượng node để suy ra độ sâu an toàn là sai?

### Bài 4 — Cây cực rộng

Một gốc có một triệu node con là lá. So sánh:

1. DFS đệ quy.
2. DFS lặp đẩy tất cả con vào `Deque<Node>`.
3. DFS lặp dùng iterator frame như `DeepTreeTraversalDemo`.
4. BFS dùng queue.

Hãy phân tích thứ tự thời gian `O(n)` chung và **kích thước frontier** của từng cách. Phương án nào có thể dùng ít bộ nhớ phụ hơn khi chiều cao chỉ 2?

### Bài 5 — Fibonacci và cache

Tính `F(40)` bằng đệ quy ngây thơ, memoization và DP lặp về mặt độ phức tạp, **không bắt buộc chạy benchmark**. Nêu vì sao memoization giảm số lời gọi thực thi nhưng không làm biến mất chuỗi recursion sâu đầu tiên.

### Bài 6 — Chu trình trong đồ thị

Cho đồ thị `A → B → C → A`. Vì sao một DFS đệ quy không có visited có thể chạy mãi? Hãy viết DFS lặp trả tập node đến được; xác định độ phức tạp theo số đỉnh và cạnh.

### Bài 7 — Quicksort gặp đầu vào xấu

Một implementation quicksort luôn chọn phần tử cuối làm pivot. Với một mảng đã sắp theo một hướng phù hợp, các phân hoạch có thể lệch như thế nào? Nêu ảnh hưởng tới thời gian và call stack, rồi đề xuất ít nhất hai chiến lược giảm rủi ro.

### Bài 8 — Tìm kiếm nhị phân

Với mảng đã sắp xếp tăng dần, viết binary search đệ quy và lặp. Cả hai có thời gian `O(log n)`, nhưng khác nhau ở call stack ra sao? Tại sao tính `middle = low + (high - low)/2` hợp lý hơn `(low + high)/2` với chỉ số nguyên lớn?

### Bài 9 — Stream không loại bỏ recursion

Một pipeline:

```java
roots.stream()
     .map(TreeUtils::sumRecursive)
     .toList();
```

được dùng cho những cây sâu do người dùng gửi lên. Vì sao pipeline có thể vẫn gặp `StackOverflowError`? Đề xuất sửa phương thức `sumRecursive` hoặc đổi cách xử lý dữ liệu; giải thích tại sao chỉ thêm `parallel()` không đủ.

### Bài 10 — Kiểm thử độ sâu an toàn

Thiết kế JUnit 5 test:

- So sánh recursive và iterative trên cây nhỏ.
- Xây cây chuỗi dài bằng vòng lặp và xác minh kết quả iterative.
- Kiểm tra tràn số bằng `Math.addExact`.
- Không viết test dựa vào việc phải có `StackOverflowError` đúng tại độ sâu cố định.

Nêu dữ liệu mà test nên ghi lại khi chạy trên nhiều JDK/môi trường.

### Bài 11 — Thay đổi `-Xss`

Một nhóm muốn tăng `-Xss` thay vì sửa DFS recursion trên cây không giới hạn chiều cao. Hãy phân tích chi phí native memory khi có nhiều thread và nêu điều kiện nào khiến việc tăng stack chỉ là biện pháp hỗ trợ tạm thời, không giải quyết rủi ro cốt lõi.

### Bài 12 — Chọn thuật toán cho một hệ thống thật

Ứng dụng cần đọc tệp JSON biểu diễn cây thư mục mà người dùng có thể tạo chuỗi lồng nhau rất sâu. Hãy đề xuất:

1. Chính sách kiểm tra giới hạn kích thước và độ sâu ở parser.
2. Cách lưu biểu diễn dữ liệu để tránh chi phí dư thừa.
3. Thuật toán duyệt không phụ thuộc Java call stack sâu.
4. Giới hạn thời gian, bộ nhớ và số request đồng thời.
5. Các bộ test cây cân bằng, cây sâu, cây rộng, dữ liệu không hợp lệ và khả năng phục hồi lỗi.

Giải thích vì sao “dùng Java record và Stream” chưa đủ để giải quyết vấn đề tài nguyên.

### Câu hỏi tự kiểm tra

**Một thuật toán đệ quy có thời gian `O(n)` và là hàm thuần. Có được kết luận nó an toàn với đầu vào có thể rất sâu không?**

**Không.** Tính thuần không quyết định lượng call stack. Cần tính **độ sâu đệ quy `D(n)`**, kiểm tra giới hạn của dữ liệu và runtime, rồi chọn vòng lặp, explicit stack hoặc thuật toán có độ sâu được chặn nếu đầu vào có thể làm stack tăng không kiểm soát.

## 21. Tổng kết

**Đệ quy là một công cụ mô tả thuật toán, không phải mục tiêu tự thân.** Nó đặc biệt hữu ích khi dữ liệu và quy tắc có cấu trúc quy nạp, nhưng mọi lời gọi phải được xem xét cùng **độ sâu call stack** và **bộ nhớ của dữ liệu đi kèm**.

Trên Java, hãy nhớ ba nguyên tắc thực dụng:

1. **Tách thời gian, độ sâu và bộ nhớ.** Một thuật toán có thể đúng, chạy `O(n)` thời gian nhưng vẫn gặp `StackOverflowError` vì cần `O(n)` frame. Một cây có nhiều node có thể nông hoặc cực sâu.
2. **Không dựa vào tail-call optimization không được Java cam kết.** Khi đầu vào có độ sâu không biết trước, cân nhắc vòng lặp, dynamic programming, iterator frame hoặc worklist trên heap, đồng thời tính cả chi phí của những cấu trúc ấy.
3. **Chọn thuật toán theo miền đầu vào và đo đạc đúng.** Kiểm thử cân bằng/suy biến/rộng, xác minh tính đúng trước, rồi mới so sánh hiệu năng và ngân sách tài nguyên trên workload đại diện.

Tư duy lập trình hàm giúp các bước tính rõ nghĩa, thuần và dễ hợp thành; tư duy hiệu năng giúp chúng **hoàn tất trong giới hạn tài nguyên thực tế**. Hai cách nhìn ấy bổ sung cho nhau: một thiết kế tốt phải vừa dễ suy luận về giá trị, vừa có kế hoạch cụ thể cho **thời gian, stack, heap và vòng đời xử lý**.
