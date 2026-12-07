# Giới hạn ngăn xếp trong Java và nguy cơ StackOverflowError

Một hàm đệ quy có **điểm dừng đúng** vẫn có thể làm ứng dụng Java thất bại trước khi tới điểm dừng. Nguyên nhân phổ biến là mỗi lời gọi chưa hoàn tất cần một **stack frame**; khi số lời gọi lồng nhau vượt khả năng ngăn xếp của thread, JVM có thể ném `StackOverflowError`. Đệ quy có tính biểu đạt cao trong **FUNCTIONAL_PROGRAMMING**, nhưng tính đúng của thuật toán không thể tách rời mô hình thực thi, độ sâu dữ liệu và giới hạn tài nguyên.

Bài thuộc chương **Đệ quy** trong module **FUNCTIONAL_PROGRAMMING**, nơi người học rèn tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation. Tập trung của bài này là **nguy cơ tràn ngăn xếp ở Java**, cách suy luận về tài nguyên và cách lựa chọn giải pháp thay thế mà vẫn giữ cấu trúc biến đổi dữ liệu rõ ràng, dễ kiểm thử.

~~~text
Hàm đệ quy:
   compute(100000)
       |
       v
   compute(99999)
       |
       v
   compute(99998)
       |
      ...
       |
   Mỗi lời gọi chưa trả về giữ một stack frame
       |
       v
   Stack budget của thread có giới hạn
       |
       v
   StackOverflowError có thể xuất hiện
   trước khi tới base case
~~~

**Kết quả học tập:** sau bài, bạn có thể:

- Giải thích **call stack**, **stack frame**, vòng đời của lời gọi đệ quy, và khác biệt giữa độ sâu đệ quy với kích thước input.
- Phân biệt **termination** (có kết thúc về toán học), **stack safety** (không vượt stack) và **resource boundedness** (đáp ứng CPU/heap/deadline).
- Nêu đúng vai trò của `StackOverflowError`, `OutOfMemoryError`, `Error`, `RuntimeException` và ranh giới khôi phục.
- Hiểu vì sao **tail recursion không được Java 17 bảo đảm tối ưu thành vòng lặp**.
- Nhận diện lỗi đệ quy vô hạn, chu trình object graph, dữ liệu lồng nhau quá sâu và recursion được gọi gián tiếp qua callback.
- Ước lượng độ phức tạp \(O(n)\), \(O(h)\), số frame tồn tại đồng thời và chi phí của ngăn xếp tường minh.
- Chuyển các ví dụ thành **vòng lặp**, **DFS với `ArrayDeque`**, **postorder bằng frame state**, hoặc **trampoline có heap allocation**.
- Thiết kế và kiểm thử một chương trình **Java 17** xử lý cây dữ liệu sâu mà không dựa vào recursive call stack.
- Đặt giới hạn độ sâu, kích thước input, request timeout và metric phù hợp trước khi đưa thuật toán vào production.

**Quy ước:** “stack” trong bài thường nói tới **JVM stack của một thread đang chạy Java**, không phải `java.util.Stack`, `Deque` do lập trình viên cấp phát trên heap. Các ví dụ dùng Java 17; độ sâu cụ thể gây `StackOverflowError` **không cố định** giữa các máy/JVM/cấu hình.

## 1. Call stack: tại sao hàm gọi chính nó lại tốn ngăn xếp?

Một lời gọi method thông thường cần trạng thái thực thi như: method đang chạy, các biến cục bộ/đối số, operand stack của JVM và thông tin để quay lại method gọi. JVM mô tả vùng trạng thái này qua **frame**.

Khi một method gọi method khác (kể cả gọi chính nó), frame của method gọi **chưa biến mất** vì nó còn chờ kết quả. Một frame mới được sử dụng cho lời gọi con.

~~~java
static int addDown(int n) {
    if (n == 0) {
        return 0;
    }
    return n + addDown(n - 1);
}
~~~

Với `addDown(3)`:

~~~text
Call stack tại thời điểm sâu nhất:

TOP   addDown(0)  -> trả 0
      addDown(1)  -> chờ 1 + kết quả con
      addDown(2)  -> chờ 2 + kết quả con
BASE  addDown(3)  -> chờ 3 + kết quả con

Trả ngược:
  addDown(0) = 0
  addDown(1) = 1
  addDown(2) = 3
  addDown(3) = 6
~~~

Độ sâu frame của riêng chuỗi `addDown` lúc sâu nhất là **4** cho `n=3` theo cách đếm có cả base case. Trong chương trình thật còn có các frame gọi tới `addDown` và các lời gọi khác.

### 1.1. Frame không chỉ chứa một biến `n`

Một JVM frame có khu vực local variables, operand stack và dữ liệu liên quan. Kích thước sử dụng phụ thuộc:

- Bytecode và biểu thức của method.
- Số lượng, kiểu đối số/local variables.
- Chế độ interpreter/JIT và tối ưu của JVM.
- Cách debug/profiling/instrumentation.
- Kiến trúc CPU và chi tiết triển khai.

Vì thế **không có một công thức chuẩn** kiểu “mỗi lời gọi Java mất đúng 32 byte” áp dụng cho mọi method/JVM.

### 1.2. Stack theo thread, không chia chung một call stack cho tất cả

Mỗi thread Java truyền thống có một JVM stack riêng phục vụ lời gọi của nó. Hai thread chạy cùng một hàm đệ quy **không sử dụng cùng một danh sách frame**.

~~~text
Thread A           Thread B
  f(1000)             f(800)
   f(999)              f(799)
    ...                 ...

  stack A             stack B
~~~

Điều này không có nghĩa nhiều thread có bộ nhớ vô hạn: số thread và kích thước stack của từng thread cùng góp vào **giới hạn tài nguyên của process/hệ điều hành**.

## 2. `StackOverflowError` là gì?

`java.lang.StackOverflowError` là một **subclass của `VirtualMachineError`**, qua đó thuộc họ `Error`:

~~~text
Throwable
 ├─ Exception
 │   └─ RuntimeException
 └─ Error
     └─ VirtualMachineError
         ├─ StackOverflowError
         └─ OutOfMemoryError
~~~

Theo mô hình JVM, `StackOverflowError` có thể xảy ra khi việc thực thi một thread cần mở rộng vùng stack vượt khả năng cho phép; `OutOfMemoryError` liên quan tới những trường hợp JVM thiếu tài nguyên bộ nhớ cần thiết, bao gồm một số tình huống tạo/duy trì stack hoặc cấp phát khác.

### 2.1. Ví dụ đệ quy không có base case

~~~java
static void forever() {
    forever();
}
~~~

Hàm không có điểm dừng; nếu tiếp tục mở frame, nó có thể tràn stack. **Không chạy một ví dụ như thế trong service thật hoặc bài demo đang dùng chung tài nguyên.** Nó minh họa bug termination, không phải cách đo stack limit.

### 2.2. Đệ quy có base case cũng có thể tràn

~~~java
static long countDown(long n) {
    if (n == 0) {
        return 0;
    }
    return 1 + countDown(n - 1);
}
~~~

Với `n=100_000` và môi trường Java phổ biến, nguy cơ `StackOverflowError` lớn dù về toán học hàm kết thúc sau 100.000 bước. Ngưỡng thực tế phụ thuộc JVM, cấu hình và code, nên **không khẳng định mọi máy đều tràn ở 100.000 hoặc mọi máy đều chịu được 10.000**.

### 2.3. Đây không phải lỗi kiểm tra input thông thường

~~~java
try {
    // someDeepRecursiveCall();
} catch (StackOverflowError error) {
    // Không nên xem đây là đường xử lý nghiệp vụ bình thường.
}
~~~

Vì `StackOverflowError` là `Error`, không nên biến nó thành nhánh control flow kiểu “nếu stack đầy thì thử lại”. Khi stack bị cạn, chính thao tác ghi log, tạo exception, cleanup hoặc tiếp tục tính cũng có thể gặp khó khăn; trạng thái ứng dụng và tài nguyên cần được đánh giá lại.

**Cách chính** là sửa thuật toán, giới hạn input hoặc chọn cấu trúc xử lý không làm sâu call stack, thay vì bao quanh toàn bộ code bằng `catch (Error)`.

## 3. `StackOverflowError` khác `OutOfMemoryError` thế nào?

| Khía cạnh | `StackOverflowError` | `OutOfMemoryError` |
| --- | --- | --- |
| Liên quan trực tiếp | Độ sâu/lượng frame vượt khả năng stack của thread | JVM không thể cấp phát hoặc duy trì một tài nguyên bộ nhớ cần thiết |
| Ví dụ phổ biến | Đệ quy quá sâu, gọi vòng tròn vô hạn | Heap cạn, không tạo được thread, thiếu native memory |
| Mở rộng `Throwable` | `Error` → `VirtualMachineError` | `Error` → `VirtualMachineError` |
| Tăng heap `-Xmx` có sửa trực tiếp không? | Không giải quyết gốc stack depth | Có thể liên quan đến heap OOM, nhưng không chữa mọi loại OOM |
| Tăng stack `-Xss` có sửa trực tiếp không? | Có thể cho phép sâu hơn, không bảo đảm thuật toán an toàn | Có thể **tăng** tổng native memory của threads |
| Chiến lược đáng tin | Sửa recursion, đặt depth limit, iterative/trampoline | Giảm allocation/retention, memory budget, kiểm loại OOM |

Một thuật toán chuyển từ **stack call frames** sang **explicit stack `ArrayDeque`** có thể tránh `StackOverflowError` nhưng lại dùng nhiều **heap**. Nếu vẫn phải giữ hàng triệu frame tự quản hoặc object graph khổng lồ, có thể gặp `OutOfMemoryError`.

### 3.1. `StackOverflowError` không luôn biểu thị recursion

Một chuỗi lời gọi không gọi lại cùng method trực tiếp vẫn có thể sâu:

~~~text
resolve()
  -> validate()
     -> normalize()
        -> dispatch()
           -> resolve()
              ...
~~~

Đây là **mutual/indirect recursion**. Dynamic proxies, listener callbacks, serializer, ORM mapping, `equals/hashCode/toString` trên object graph lồng nhau và parser đệ quy cũng có thể tạo call chain sâu hoặc vòng lặp.

### 3.2. Không suy ngược từ tên exception

Một stack trace dài có cùng method lặp lại là chỉ dấu hữu ích, nhưng không tự chứng minh nguyên nhân là **vô hạn**. Có thể là input hợp lệ nhưng **quá sâu**. Cần xem base case, invariant giảm độ đo, shape input, chiều cao thực tế và các lời gọi gián tiếp.

## 4. Ba câu hỏi riêng: termination, stack safety, tài nguyên

Một hàm đệ quy tốt phải được đánh giá theo ba chiều:

1. **Termination:** liệu mọi lời gọi trên miền cam kết có tới base case không?
2. **Stack safety:** có thể chạy trong giới hạn stack của môi trường mục tiêu không?
3. **Resource boundedness:** có đáp ứng CPU, heap, I/O và deadline không?

~~~text
                   Có base case?
                        |
                        v
               Độ đo có giảm không?
                        |
                        v
                 Termination
                        |
                        v
               Stack depth tối đa?
                        |
                        v
                  Stack safety
                        |
                        v
              CPU + heap + timeout?
                        |
                        v
                Production safety
~~~

### 4.1. Trường hợp kết thúc nhưng không stack-safe

`sum(n)` gọi `sum(n-1)` từ `n=1_000_000` xuống `0`. Độ đo `n` giảm, nên về mặt toán học thuật toán kết thúc; nhưng số frame đồng thời là \(O(n)\), không phù hợp với stack hữu hạn của thread.

### 4.2. Trường hợp stack-safe nhưng tốn tài nguyên khác

Một vòng lặp:

~~~java
static long linearSum(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long result = 0;
    for (long i = 1; i <= n; i++) {
        result = Math.addExact(result, i);
    }
    return result;
}
~~~

sử dụng \(O(1)\) call stack bổ sung nhưng thời gian \(O(n)\). Nếu `n` rất lớn hoặc phải sinh dữ liệu nhiều gigabyte, nó vẫn có thể vượt deadline/heap. Biến đếm `long i` trong ví dụ tránh việc `int i` wraparound khi tăng qua `Integer.MAX_VALUE`.

### 4.3. Bảo đảm vận hành cần miền cụ thể

Một API “xử lý cây” nên nói cây tối đa bao nhiêu node, độ sâu tối đa, tổng kích thước payload và giới hạn thời gian; chỉ nói “xử lý được cây hợp lệ” là chưa đủ cho input đến từ bên ngoài.

## 5. Trực quan hóa frame bằng đệ quy tính giai thừa

~~~java
static long factorialRecursive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorialRecursive(n - 1));
}
~~~

Với `factorialRecursive(4)`:

~~~text
factorial(4)
   needs 4 * factorial(3)
              needs 3 * factorial(2)
                         needs 2 * factorial(1)
                                    returns 1
                         returns 2
              returns 6
   returns 24
~~~

Ở mỗi tầng, phép nhân **chưa thể hoàn thành** cho tới khi lời gọi con trả về. Vì thế frame của các tầng trước vẫn được giữ.

### 5.1. Độ sâu, thời gian, bộ nhớ

Với `n >= 1`:

- Số lời gọi trong chuỗi gần \(n\).
- **Thời gian:** \(O(n)\) phép nhân, chưa kể chi phí số học.
- **Call stack:** \(O(n)\) frame.
- **Miền số:** `long` không biểu diễn đúng giai thừa lớn; dùng `Math.multiplyExact` để báo overflow thay vì âm thầm quấn số.

`factorialRecursive(21)` đã vượt giới hạn `long` về kết quả; ta không nên diễn giải `StackOverflowError` và **integer overflow** là cùng một vấn đề.

### 5.2. Dùng `BigInteger` giải quyết overflow số, không giải quyết stack

~~~java
static java.math.BigInteger factorialBig(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return java.math.BigInteger.ONE;
    }
    return java.math.BigInteger.valueOf(n)
        .multiply(factorialBig(n - 1));
}
~~~

`BigInteger` cho độ rộng số nguyên động, nhưng lời gọi đệ quy vẫn cần \(O(n)\) frame và phép nhân số lớn có chi phí tăng theo độ dài số. **Thay kiểu dữ liệu số không xóa nguy cơ tràn call stack.**

## 6. Chiều sâu đệ quy không luôn bằng số phần tử

Trên danh sách liên kết đơn:

~~~text
head -> node1 -> node2 -> ... -> nodeN -> null
~~~

Hàm `sum(node.next)` đi qua từng node một, nên số frame đồng thời có thể là \(O(n)\).

Trên cây:

~~~text
           root
          /    \
         A      B
        / \    / \
       C   D  E   F
~~~

Một DFS đệ quy chạy tuần tự từng nhánh có độ sâu frame \(O(h)\), với `h` là **chiều cao cây**, không phải tổng số node trong cây. Cây cân bằng có \(h=O(\log n)\); cây dạng dây chuyền có \(h=O(n)\).

### 6.1. Bảng độ sâu

| Cấu trúc và thuật toán | Số phần tử | Độ sâu call stack bổ sung điển hình |
| --- | --- | --- |
| Sum danh sách đệ quy | \(n\) node | \(O(n)\) |
| DFS cây cân bằng | \(n\) node | \(O(\log n)\) |
| DFS cây lệch | \(n\) node | \(O(n)\) |
| Divide-and-conquer chia gần nửa | \(n\) | \(O(\log n)\) nếu hai nhánh thực hiện tuần tự |
| Fibonacci naive `fib(n-1)+fib(n-2)` | Tham số \(n\) | \(O(n)\) chiều sâu, **thời gian hàm mũ** |
| Mutual recursion với tham số giảm 1 | \(n\) | \(O(n)\) |

Phân biệt **số lời gọi tổng cộng** với **số lời gọi đang hoạt động đồng thời**. Fibonacci naive có rất nhiều lời gọi nhưng chiều sâu call stack vẫn \(O(n)\) vì các nhánh được gọi tuần tự trong một thread.

### 6.2. Cây đầu vào mất cân bằng bất ngờ

Hai cây đều có 100.000 node:

~~~text
Cây khá cân bằng:
   height khoảng vài chục tầng

Cây dạng chain:
   height = 100.000 tầng
~~~

Một hàm đệ quy có thể xử lý cây thứ nhất nhưng tràn stack ở cây thứ hai. Vì vậy đánh giá API cần đo **độ sâu tối đa** chứ không chỉ `nodeCount`.

## 7. Chứng minh termination bằng một độ đo giảm dần

Một kỹ thuật phổ biến là tìm **ranking function** hay độ đo \(m(x)\) không âm, giảm ở mọi lời gọi đệ quy và có đáy.

Ví dụ:

~~~java
static int steps(int remaining) {
    if (remaining < 0) {
        throw new IllegalArgumentException("remaining < 0");
    }
    if (remaining == 0) {
        return 0;
    }
    return 1 + steps(remaining - 1);
}
~~~

Với miền `remaining >= 0`:

- Độ đo là `remaining`.
- Mỗi lần gọi con dùng `remaining-1`.
- Độ đo giảm 1 và không âm.
- Cuối cùng tới `0`.

Đó là lý do **kết thúc về logic**. Nó **không** chứng minh đủ stack để chạy với `remaining=1_000_000`.

### 7.1. Base case nhưng không giảm độ đo

~~~java
static int broken(int n) {
    if (n == 0) return 0;
    return 1 + broken(n);
}
~~~

Với `n != 0`, lời gọi dùng lại `n`; base case **không thể đến được**. Đây là lỗi termination.

### 7.2. Giảm nhưng đi sai hướng

~~~java
static int alsoBroken(int n) {
    if (n == 0) return 0;
    return 1 + alsoBroken(n - 1);
}
~~~

Với `n < 0`, bước `n-1` rời xa 0. Số nguyên Java còn có wraparound, nhưng trước đó ứng dụng có thể tràn stack. Cần xác định miền hợp lệ và validate trước khi đệ quy.

### 7.3. Đệ quy với nhiều nhánh

Với một cây hữu hạn **không có chu trình**, mỗi lần gọi `dfs(child)` chuyển xuống subtree nhỏ hơn. Tính termination phụ thuộc **đồ thị đầu vào**: nếu “tree” thực chất là graph có cycle, một DFS không kiểm `visited` có thể quay lại node cũ vô hạn.

## 8. Hàm thuần và bất biến không đồng nghĩa stack-safe

Một hàm có thể:

- Không ghi I/O.
- Không sửa global state.
- Chỉ đọc record bất biến.
- Với input hữu hạn, trả kết quả xác định.

...và vẫn tràn stack vì tạo quá nhiều lời gọi lồng nhau.

~~~java
record Link(int value, Link next) {}

static long sum(Link node) {
    if (node == null) return 0L;
    return node.value() + sum(node.next());
}
~~~

Không có side effect; vẫn cần \(O(n)\) stack trên chuỗi `Link` dài `n` node.

### 8.1. `record` cũng có phương thức sinh tự động

Với record tự tham chiếu như `Link`, `toString`, `equals`, `hashCode` được tạo theo thành phần. Gọi `toString()` trên chuỗi rất sâu hoặc so sánh hai chuỗi qua các record lồng nhau **cũng có thể đi qua recursion/chuỗi lời gọi sâu**.

Không nên đưa toàn bộ `root.toString()` vào logging khi object graph có độ sâu không kiểm soát. Hãy log **ID, count, depth, hash được tính an toàn**, hoặc một preview có giới hạn thay vì serialize sâu vô hạn.

## 9. Tail recursion là gì?

**Tail recursion** là trường hợp lời gọi đệ quy là **thao tác cuối cùng** của nhánh hàm; sau khi lời gọi trả về, hàm hiện tại không còn phép toán cần thực hiện.

Không phải tail recursion:

~~~java
static long sumNonTail(int n) {
    if (n < 0) throw new IllegalArgumentException("n < 0");
    if (n == 0) return 0;
    return n + sumNonTail(n - 1);
}
~~~

Sau khi lời gọi con trả về, frame hiện tại còn phải cộng `n`.

Tail recursion với accumulator:

~~~java
static long sumTail(int n, long accumulator) {
    if (n < 0) throw new IllegalArgumentException("n < 0");
    if (n == 0) return accumulator;
    return sumTail(n - 1, Math.addExact(accumulator, n));
}
~~~

Biểu thức `sumTail(...)` là kết quả trực tiếp của nhánh: không có phép cộng nào diễn ra **sau** khi nó trả về.

### 9.1. Tail recursion giảm việc còn làm, không tự giảm stack của Java

Trong một runtime hỗ trợ **tail-call optimization** (TCO), lời gọi tail có thể được tái sử dụng frame thay vì cấp frame mới. Tuy nhiên, **Java 17 và ngôn ngữ Java không bảo đảm tối ưu đệ quy đuôi thành vòng lặp**.

Không được viết:

> “Chỉ cần sửa thành tail recursive là Java không thể `StackOverflowError`.”

Hàm `sumTail(1_000_000,0)` vẫn có thể tạo chuỗi frame sâu và tràn stack trong một JVM Java thông thường.

### 9.2. Viết vòng lặp khi cần bảo đảm dùng O(1) call stack

~~~java
static long sumLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long acc = 0L;
    for (long i = n; i > 0; i--) {
        acc = Math.addExact(acc, i);
    }
    return acc;
}
~~~

Vòng lặp **không tạo một frame mới cho từng phần tử** và có thể kiểm overflow bằng `Math.addExact`. Nó vẫn mất \(O(n)\) thời gian, nhưng call stack bổ sung là \(O(1)\).

### 9.3. Một sắc thái về accumulator

Nếu accumulator là **một collection mutable do caller sở hữu**, việc chuyển sang tail recursion hoặc vòng lặp có thể làm thay đổi input qua alias. Muốn giữ ý nghĩa thuần, dùng accumulator **cục bộ không rò**, hoặc một giá trị bất biến được tạo ra sau mỗi bước, và công bố kết quả không cho sửa ngoài ý muốn.

## 10. JVM có thực hiện tail-call optimization không?

Một số ngôn ngữ hỗ trợ tối ưu tail call thành phần bắt buộc hoặc là tính năng ngôn ngữ được đảm bảo trong các trường hợp cụ thể. Với Java:

- **Không có bảo đảm ở mức đặc tả ngôn ngữ Java 17** rằng lời gọi tail sẽ không dùng stack.
- HotSpot JIT có thể **inline**, loại bỏ một số lời gọi hoặc tối ưu code tùy tình huống, nhưng inlining **khác** lời hứa TCO cho đệ quy tùy ý.
- Không có annotation Java SE phổ thông kiểu `@TailRec` biến đệ quy thành vòng lặp.
- Các runtime JVM hoặc thư viện khác có thể triển khai **trampoline**, **continuation** hay code generation để cải thiện; phải xem hợp đồng cụ thể chứ không suy cho Java method recursion thuần.

### 10.1. Vì sao tail call khó được giả định?

Mô hình Java gồm exception stack traces, stack walking, debugging, security/observability và nhiều chi tiết tương tác với các frame. Các tối ưu call stack phải tuân thủ ngữ nghĩa của runtime và công cụ; đây là một phần lý do ta **không nên dựa vào một tối ưu không được bảo đảm** để xử lý input từ người dùng.

### 10.2. TCO và recursion qua hai method

~~~java
static boolean even(int n) {
    if (n == 0) return true;
    return odd(n - 1);
}

static boolean odd(int n) {
    if (n == 0) return false;
    return even(n - 1);
}
~~~

Đây là **mutual tail recursion** với miền `n >= 0`; vẫn không được Java 17 bảo đảm chạy với call stack hằng số. Nếu `n` rất lớn, nên dùng phương thức không đệ quy phù hợp, ví dụ `n % 2 == 0` cho bài toán cụ thể.

## 11. Giới hạn stack thực tế phụ thuộc môi trường

JVM thường cho cấu hình stack của thread bằng tùy chọn `-Xss`, chẳng hạn:

~~~text
java -Xss1m MyProgram
~~~

`-Xss1m` là ví dụ cú pháp **trên một JVM hỗ trợ lựa chọn này**, không phải khuyến nghị kích thước chung. Các giới hạn tối thiểu/tối đa, default, đơn vị và cách xử lý stack giữa nền tảng/phiên bản JVM có thể khác nhau; cần kiểm tài liệu và runtime của môi trường triển khai.

### 11.1. Cần phân biệt “stack size” với “số frame”

Số lời gọi có thể chạy được gần phụ thuộc:

~~~text
usable stack budget
-------------------------
cost of active stack frames
~~~

Nhưng đây chỉ là hình dung; **không phải công thức bảo đảm** vì frame size không cố định, có stack guard pages, các frame thư viện/runtime, JIT và hoạt động của thread.

### 11.2. Tăng `-Xss` có đánh đổi

Giả sử có 1.000 platform threads và mỗi thread được cấp/giữ một vùng stack lớn hơn, tổng nhu cầu **không gian địa chỉ/native memory** của các stack có thể tăng đáng kể. Tăng `-Xss` có thể làm **ít thread chạy được hơn** hoặc gây thiếu tài nguyên.

~~~text
Recursion depth cao
    |
    +--> Tăng -Xss (giảm rủi ro cục bộ, tăng tài nguyên/thread)
    |
    +--> Đổi thuật toán iterative (đặt giới hạn dữ liệu)
    |
    +--> Giới hạn max depth trước khi xử lý
~~~

**Ưu tiên sửa thuật toán hoặc chặn dữ liệu quá sâu** khi stack depth phụ thuộc input không đáng tin. Chỉ tăng `-Xss` khi đã hiểu workload, tài nguyên, tính tương thích và giới hạn đã được kiểm thử.

### 11.3. Cấu hình không phải hợp đồng portable

Một test chạy được với `-Xss2m` trên máy phát triển không chứng minh production với cài đặt khác luôn chạy được. Độ sâu gây `StackOverflowError` có thể thay đổi theo debug mode, instrumentation, JIT warmup, architecture, stack của thread và các khung gọi đang hoạt động.

### 11.4. Thread ảo không xóa bài toán recursion

Với các JVM hiện đại có **virtual threads**, cơ chế quản lý stack khác platform threads và có tính chất cấp phát/điều phối riêng. Tuy nhiên, virtual threads **không biến đệ quy vô hạn thành thuật toán hợp lệ**, không bảo đảm recursion sâu tùy ý và không thay giới hạn heap/CPU/độ sâu dữ liệu. Trong Java 17, **virtual threads chưa là tính năng Java SE ổn định**, nên không đưa chúng thành một cách sửa trực tiếp cho ví dụ Java 17.

## 12. Đệ quy trong parser, serializer, deserializer và object graph

Những dữ liệu kiểu cây lồng nhau xuất hiện thường xuyên:

- JSON/XML với object/array lồng nhiều cấp.
- AST của biểu thức hoặc trình biên dịch.
- Cây thư mục, menu, category, UI components.
- Template/validation schema gọi lại chính nó.
- Graph dependency của các service/module.
- Cấu trúc `record` chứa `List<Node>` hoặc node con.

Một parser hoặc serializer có thể xử lý:

~~~text
{"a":{"a":{"a":{"a": ... }}}}
~~~

Nếu dùng **recursive descent** cho mỗi dấu `{` hoặc `[`, depth của dữ liệu ngoài có thể đi thẳng thành depth của call stack. Đây còn là vấn đề **an toàn dịch vụ** nếu client có thể gửi input lồng sâu để khiến request/thread lỗi.

### 12.1. Giới hạn độ sâu từ boundary

Một giải pháp quan trọng:

~~~text
read bytes
   |
   +--> giới hạn kích thước request
   |
   +--> giới hạn nesting depth
   |
   +--> giới hạn số node/element
   |
   +--> deadline và cancellation
   |
   v
decode into validated domain data
   |
   v
process by algorithm with resource contract
~~~

**Đặt giới hạn trước khi dựng object graph khổng lồ.** Chỉ kiểm depth sau khi đã deserialize cả payload có thể quá muộn về CPU/heap. Tùy parser, cần cấu hình depth limit hoặc parser dạng streaming có ngân sách công việc.

### 12.2. Chu trình không phải độ sâu hữu hạn

Một graph có thể chứa:

~~~text
A -> B -> C -> A
~~~

Hàm `visit(node)` cứ gọi `visit(next)` mà không có `visited` sẽ không kết thúc. Chuyển thành vòng lặp mà **không sửa invariant** cũng có thể chạy vô hạn hoặc tốn heap. Cần **cycle detection**, thường dựa trên ID/identity và mô hình quan sát.

### 12.3. Record-generated `equals/hashCode/toString` có nguy cơ đệ quy

~~~java
record Category(String name, Category parent) {}
~~~

Với một chuỗi parent rất sâu, việc gọi `category.toString()` có thể dựng một chuỗi biểu diễn lồng nhau và stack sâu. Một cây không cycle vẫn có thể quá sâu; không nên log nguyên object khi nhận input lồng sâu.

## 13. Chuyển đệ quy tuyến tính thành vòng lặp

Mẫu:

~~~java
static long sumRecursive(Link node) {
    if (node == null) return 0L;
    return Math.addExact(
        node.value(), sumRecursive(node.next())
    );
}
~~~

Nếu mỗi bước chỉ cần **node hiện tại** và một **accumulator**, hãy chuyển sang vòng lặp:

~~~java
static long sumIterative(Link node) {
    long total = 0L;
    for (Link cursor = node;
         cursor != null;
         cursor = cursor.next()) {
        total = Math.addExact(total, cursor.value());
    }
    return total;
}
~~~

Ở đây:

| Thuộc tính | Đệ quy trên linked list | Vòng lặp |
| --- | --- | --- |
| Thời gian | \(O(n)\) | \(O(n)\) |
| Call stack bổ sung | \(O(n)\) | \(O(1)\) |
| Heap mới bắt buộc | Không cho sum thuần | Không cho sum thuần |
| Nguy cơ `StackOverflowError` từ độ dài list | Có | Không từ chuỗi lời gọi theo từng node |
| Xử lý cycle | Cần | Vẫn cần |
| Nguy cơ overflow số | Có nếu không kiểm | Có nếu không kiểm |

### 13.1. Không sửa input để “tối ưu”

Vòng lặp duyệt qua `Link` **không cần thay `node.next` hoặc mutate các record**. Với `Link` bất biến và đầu vào không cycle, hàm có thể tiếp tục là phép tính thuần theo giá trị.

### 13.2. `for` không kém functional chỉ vì là câu lệnh

Phong cách FP nói về khả năng suy luận qua **giá trị, hàm thuần, bất biến và kiểm soát side effects**, không bắt buộc mọi thuật toán dùng recursion. Một local accumulator mutable không thoát ra ngoài có thể là chi tiết implementation an toàn và hiệu quả.

### 13.3. Không áp dụng công thức vòng lặp một cách mù quáng

Nếu một bước cần **kết quả của nhiều nhánh con trước khi kết hợp** (ví dụ tính tổng cây hoặc xây AST), một `for` đơn giản với `cursor=next` chưa đủ. Ta cần **ngăn xếp tường minh**, **work queue**, hoặc một mô hình trạng thái xử lý phù hợp.

## 14. DFS trên cây bằng `ArrayDeque`

Một cây có thể có độ sâu dữ liệu không giới hạn, đặc biệt khi nhận từ API ngoài. DFS đệ quy:

~~~java
static long countRecursive(Section section) {
    long result = 1L;
    for (Section child : section.children()) {
        result = Math.addExact(
            result, countRecursive(child)
        );
    }
    return result;
}
~~~

Ở đây `Section` là record cây sẽ định nghĩa ở case study. Nếu một cây có 100.000 node nối thành dây chuyền, số frame lúc sâu nhất xấp xỉ chiều cao cây.

DFS không dùng recursion:

~~~java
static long countIterative(Section root) {
    java.util.Objects.requireNonNull(root, "root");
    java.util.ArrayDeque<Section> work =
        new java.util.ArrayDeque<>();
    work.push(root);
    long count = 0L;

    while (!work.isEmpty()) {
        Section current = work.pop();
        count = Math.addExact(count, 1L);

        for (Section child : current.children()) {
            work.push(child);
        }
    }
    return count;
}
~~~

**Khác biệt:** `ArrayDeque` lưu các node đang chờ xử lý dưới dạng object trên **heap**, không phải mỗi lời duyệt là một Java call frame mới. Nếu graph có cycle, vòng lặp này vẫn không dừng — cần visited policy.

### 14.1. Độ phức tạp

Với một cây hữu hạn có `n` node:

- Mỗi node được `push` và `pop` một lần: **thời gian \(O(n)\)**.
- Call stack bổ sung: **\(O(1)\)** theo độ sâu thuật toán, ngoài các frame cố định của method.
- `Deque` có thể giữ \(O(n)\) node trên heap trong trường hợp cây nhiều nhánh rộng; thường số phần tử chờ tỷ lệ với frontier của DFS, tùy thứ tự duyệt/cấu trúc.

Với cây dạng chain, `Deque` chỉ chứa ít node tại một thời điểm; với cây rất rộng, có thể giữ nhiều node cùng lúc. **Tránh SOE không bảo đảm heap không tăng.**

### 14.2. Đảo thứ tự push nếu encounter order quan trọng

`Deque.push` hoạt động LIFO. Nếu `children = [A,B,C]` và push theo thứ tự A,B,C, bước pop đầu sẽ là C. Nếu cần DFS theo thứ tự A trước, hãy push các child **từ cuối về đầu**:

~~~java
var children = current.children();
for (int i = children.size() - 1; i >= 0; i--) {
    work.push(children.get(i));
}
~~~

Với phép **cộng** số nguyên, thứ tự không đổi tổng nếu không overflow và mọi giá trị đều được cộng; với **nối chuỗi, emit event hoặc kiểm logic short-circuit**, thứ tự duyệt có thể là yêu cầu nghiệp vụ.

## 15. Khi cần kết quả con trước kết quả cha: postorder

Nhiều thuật toán cây phải xử lý **children trước parent**:

~~~text
total(node) = node.ownValue + sum(total(child))
~~~

Một DFS tiền thứ tự có thể cộng ngay `node.ownValue` nếu phép tổng là associative và không cần lưu kết quả con riêng; nhưng để xây AST đã đánh giá, tính checksum subtree, fold tree hay xác định dependency, ta thường cần **kết quả từng child trước khi hoàn thành parent**.

Đệ quy diễn tả điều này rất gọn:

~~~java
static long totalRecursive(Section node) {
    long result = node.ownPoints();
    for (Section child : node.children()) {
        result = Math.addExact(
            result, totalRecursive(child)
        );
    }
    return result;
}
~~~

Ta có thể mô phỏng call frame bằng **frame object tường minh** trên heap:

~~~text
Frame(node):
  nextChildIndex
  subtotal

Algorithm:
  push Frame(root)
  while stack chưa rỗng:
    nếu frame còn child:
      push Frame(child)
    ngược lại:
      pop frame hoàn thành
      cộng subtotal của nó vào frame cha
  trả subtotal của root khi root hoàn thành
~~~

### 15.1. Vì sao frame phải nhớ `nextChildIndex`?

Khi quay về từ child thứ nhất, cha cần biết nó đã xử lý child thứ nhất và phải chuyển sang child thứ hai. Trong recursion, **instruction pointer, locals và operand stack** làm việc này. Trong iterative algorithm, `Frame` lưu lại trạng thái đó một cách tường minh.

### 15.2. Đây không phải recursion “ẩn” nếu triển khai đúng

Nếu `step()` vẫn gọi lại `step()` cho child, ta chỉ chuyển vị trí recursion chứ không loại bỏ frame. Trong mô hình explicit stack, vòng lặp `while` quản lý tất cả tiến trình và **không gọi method xử lý child một cách đệ quy**.

### 15.3. Bộ nhớ chuyển từ call stack sang heap

Với cây height `h`, explicit frame stack có \(O(h)\) frame object trên heap, thay vì \(O(h)\) Java call frames. Điều này cho phép:

- Đặt **giới hạn frame** theo input và trả lỗi validation có kiểu.
- Chủ động quan sát/huỷ work.
- Tránh JVM stack exhaustion do sâu quá mức.

Nhưng \(O(h)\) trên heap vẫn là chi phí thực; với `h` cực lớn và yêu cầu giữ nhiều nhánh, cần RAM/timeout budget.

## 16. Trampoline: mô phỏng tail recursion bằng bước trì hoãn

Một **trampoline** biểu diễn “kết thúc với giá trị” hoặc “còn một bước cần thực hiện”. Thay vì gọi đệ quy ngay, mỗi bước trả **một mô tả**; một vòng lặp ngoài liên tục thực thi các bước.

Mô hình:

~~~text
Bounce<T> =
  Done(T)
  | More(() -> Bounce<T>)

run:
  while Bounce là More:
    Bounce = More.next()
  return Done.value
~~~

Ví dụ Java 17:

~~~java
import java.util.function.Supplier;

sealed interface Bounce<T> permits Done, More {}
record Done<T>(T value) implements Bounce<T> {}
record More<T>(Supplier<Bounce<T>> next) implements Bounce<T> {}

static Bounce<Long> sumStep(int n, long acc) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return new Done<>(acc);
    }
    return new More<>(() -> sumStep(
        n - 1, Math.addExact(acc, n)
    ));
}

static <T> T runBounce(Bounce<T> bounce) {
    while (bounce instanceof More<T> more) {
        bounce = more.next().get();
    }
    return ((Done<T>) bounce).value();
}
~~~

Với `n >= 0`, `sumStep(n,acc)` trả ngay `Done` hoặc `More` và không gọi `sumStep` bên trong nó **ngay lập tức**; lời gọi chỉ chạy khi trampoline gọi `Supplier.get()` trong một vòng lặp.

### 16.1. Trampoline không miễn phí

- Mỗi bước có thể tạo `More` và closure `Supplier`, tăng **allocation/GC**.
- `runBounce` dùng \(O(1)\) Java call stack bổ sung theo số bước, nhưng \(O(n)\) thời gian.
- Nếu một `Supplier` tự gọi nhiều lớp `Supplier.get()` một cách đệ quy, vẫn có thể tràn stack; phải bảo đảm mỗi bước chỉ **trả bước kế tiếp**.
- Độ đo/termination không được tự chứng minh: `More(() -> More(...))` vô hạn vẫn có thể chạy mãi.
- Với phép tổng tuyến tính, vòng lặp trực tiếp thường đơn giản và dễ đo hơn trampoline.

### 16.2. Khi trampoline hữu ích

Trampoline phù hợp khi muốn giữ **API biểu đạt theo bước**, biến đổi CPS hoặc xử lý một state machine được mô tả bằng hàm mà không mở hàng nghìn frame. Nhưng nếu cần branch/backtracking với nhiều kết quả con, có thể phải dùng **continuation frames** phức tạp; explicit stack vẫn thường rõ hơn cho cây.

## 17. Graph và cycle detection: tránh vòng lặp vô hạn sau khi đổi thuật toán

Trong dữ liệu có khả năng là graph, cần phân biệt **node identity**, **value equality**, **số lượt xuất hiện qua cạnh** và **số node phân biệt**.

~~~text
A -> B -> D
 \-> C -> D

Đây là DAG:
  D được tham chiếu từ cả B và C.
~~~

Nếu muốn **đếm node phân biệt**, `D` chỉ được tính **một lần**. Nếu muốn **đếm số lần xuất hiện theo đường đi cây mở rộng**, có thể tính `D` nhiều lần. Không có một quy tắc `visited` đúng cho mọi nghiệp vụ.

### 17.1. `IdentityHashMap` khi nhận dạng bằng object reference

~~~java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

Set<Node> visited = Collections.newSetFromMap(
    new IdentityHashMap<Node, Boolean>()
);
~~~

Trong ví dụ, `Node` là một class/record đại diện node graph. `IdentityHashMap` so reference (`==`) thay vì gọi `equals/hashCode` có thể đệ quy theo graph hoặc tốn kém.

### 17.2. `visited` toàn cục khác `activePath`

- **Visited:** tránh xử lý lại node đã gặp; phù hợp để đếm **node phân biệt** trong graph.
- **Active path / gray set:** phát hiện cạnh quay lại một node **đang nằm trên đường DFS hiện tại**, tức cycle trong directed graph.

Nếu dùng `visited` để kiểm cycle theo cách “gặp lại node là cycle”, DAG hình kim cương ở trên sẽ **bị báo sai** vì D có hai parent nhưng không có chu trình.

### 17.3. Cẩn trọng với `equals` của record sâu

Nếu `Node.equals` so các child recursively, `HashSet<Node>` có thể đi sâu khi so/hash node và gây stack overflow ngay cả khi DFS chính đã dùng vòng lặp. Với graph đa dạng, dùng **ID ổn định**, identity set hoặc equality được định nghĩa cẩn thận theo miền.

## 18. Functional Programming không đòi dùng đệ quy mọi lúc

Trong FP, đệ quy giúp diễn tả:

~~~text
map(Empty)    = Empty
map(Node(x,t)) = Node(f(x), map(t))
~~~

Đây là mô hình rất dễ đọc, và trên một runtime có TCO hoặc những phép fold tối ưu, có thể hoạt động hiệu quả. Nhưng **Java 17 không có cam kết TCO chung**, nên việc chọn biểu diễn trên JVM phải cân nhắc độ sâu input.

Một cách phối hợp phù hợp:

~~~text
Public API:
  transform(ImmutableInput) -> ImmutableOutput

Implementation:
  ArrayDeque<Frame> + while + local accumulator

Contract:
  Không sửa input, không đọc state ẩn,
  kết quả bất biến, có giới hạn tài nguyên rõ.
~~~

Thuật toán cài đặt bằng vòng lặp với mutable state **cục bộ không rò** vẫn có thể giữ **referential transparency ở API** nếu cùng input bất biến dẫn tới cùng output và không có side effect quan sát được.

### 18.1. `Stream` không tự biến đệ quy thành stack-safe

~~~java
static java.util.stream.Stream<Integer> naturals(int n) {
    return java.util.stream.Stream.concat(
        java.util.stream.Stream.of(n),
        naturals(n + 1)
    );
}
~~~

Đây **không phải** cách tạo dãy vô hạn an toàn: Java phải đánh giá tham số `naturals(n+1)` để gọi `concat`, tạo recursion ngay khi dựng stream; đồng thời chuỗi concat lồng sâu cũng có chi phí stack/traversal.

Với Java 17, `Stream.iterate` phù hợp hơn khi cần biểu diễn dãy tuần tự lazy:

~~~java
java.util.List<Integer> firstFive =
    java.util.stream.Stream.iterate(1, x -> x + 1)
        .limit(5)
        .toList();
// [1, 2, 3, 4, 5]
~~~

**Lưu ý:** lazy evaluation giúp tránh tính trước mọi phần tử, nhưng một pipeline vẫn có thể tiêu tốn vô hạn tài nguyên nếu không có điều kiện dừng/short-circuit. Dãy vô hạn phải được **tiêu thụ hữu hạn** khi yêu cầu chỉ xử lý một phần.

### 18.2. `flatMap` có thể che đệ quy trong callback

~~~java
// Đừng mặc định rằng pipeline này stack-safe nếu flatten
// được định nghĩa đệ quy trên cây cực sâu.
// nodes.stream().flatMap(node -> flattenRecursive(node))
~~~

`Stream.flatMap` không “sửa” một callback recursive; phải phân tích implementation của `flattenRecursive`, độ sâu tree và cách stream đóng/mở resource.

### 18.3. Vòng lặp và bất biến có thể cùng tồn tại

Một local `ArrayDeque` làm work queue, một biến `long total` làm accumulator và output là `long`/record bất biến: đây là ví dụ **functional core với kỹ thuật imperative bên trong** hợp lý hơn một recursion không stack-safe chỉ để giữ hình thức mã hàm.

## 19. Case study: báo cáo cây nội dung lồng sâu

Hãy tưởng tượng một hệ thống học tập có cấu trúc:

~~~text
Course
  ├── Module A
  │    ├── Lesson A1
  │    └── Lesson A2
  └── Module B
       └── Lesson B1
~~~

Mỗi node có **điểm quy định** (`ownPoints`), một tên và danh sách các mục con. API báo cáo cần trả:

- `nodeCount`: tổng số **lượt xuất hiện node trong cây**.
- `totalPoints`: tổng `ownPoints` trên tất cả node.
- `maxDepth`: độ sâu tối đa, tính root ở depth 1.

Với cây nhỏ, recursion rất tự nhiên. Nhưng dữ liệu được nạp từ file hoặc một kho nội dung có thể chứa **một chuỗi 50.000 cấp**, vì mỗi mục chỉ có một mục con. Không nên dựa vào stack Java để xử lý trường hợp ấy.

### 19.1. Yêu cầu thiết kế

1. Dữ liệu đầu vào bất biến theo giá trị: `Section(String label,long ownPoints,List<Section> children)` dùng defensive copy.
2. `ownPoints` không âm; `label` không blank; children không chứa null.
3. Có bản **đệ quy** để giải thích semantics và kiểm trên cây nông.
4. Có bản **iterative postorder** dùng stack frame tường minh để xử lý cây rất sâu.
5. Có **budget** gồm `maxNodes` và `maxDepth`; nếu vượt, trả **kết quả thất bại có kiểu**, không cố tiếp tục cho đến khi SOE/OOM.
6. Dùng `Math.addExact` để không giấu **overflow `long`**.
7. Không đọc clock, database, cấu hình global hoặc ghi log bên trong hàm scan.
8. Có thể xây cây dây chuyền **bằng vòng lặp từ dưới lên**, không phụ thuộc recursion ở bước tạo input.

### 19.2. Cây bất biến vẫn cần chính sách cấu trúc

`Section` chứa `List<Section>` được đóng bằng `List.copyOf`, nên mỗi node không thể bị sửa danh sách children sau khi tạo. Việc tạo graph có cycle **không khả thi qua API tạo bottom-up thông thường nếu không phá các ràng buộc bất biến**, nhưng một node con có thể được **chia sẻ reference** từ hai cha:

~~~text
root
 ├── branch A ──> shared leaf
 └── branch B ──> shared leaf
~~~

Trong case study, mỗi lần gặp leaf theo một **cạnh của cây hiển thị** được tính như một lượt xuất hiện; shared leaf có thể được tính nhiều lần. Nếu yêu cầu đếm **node phân biệt trong DAG**, cần dùng `visited` theo identity/ID và xác định luật tổng điểm khác.

### 19.3. Một lần scan trả một giá trị thống nhất

~~~java
record Report(long nodeCount, long totalPoints, int maxDepth) {}
~~~

Ba giá trị được tính từ cùng **snapshot cây**, không phải ba lần traverse có thể gặp những phiên bản dữ liệu khác nhau.

## 20. Java 17 hoàn chỉnh: `DeepTreeWalkDemo`

Đoạn sau là một file Java 17 độc lập, không cần thư viện ngoài. Code sử dụng `instanceof` pattern thông thường và `record`, đều phù hợp Java 17. Không có lệnh cố ý gây tràn stack khi chạy `main`.

~~~java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Objects;

public final class DeepTreeWalkDemo {
    private DeepTreeWalkDemo() {}

    // Immutable tree node: giữ List không cho sửa qua alias.
    record Section(
        String label,
        long ownPoints,
        List<Section> children
    ) {
        Section {
            label = Objects.requireNonNull(
                label, "label"
            ).strip();
            if (label.isEmpty()) {
                throw new IllegalArgumentException("Blank label");
            }
            if (ownPoints < 0) {
                throw new IllegalArgumentException(
                    "Negative own points"
                );
            }
            children = List.copyOf(
                Objects.requireNonNull(children, "children")
            );
        }
    }

    record Report(
        long nodeCount,
        long totalPoints,
        int maxDepth
    ) {
        Report {
            if (nodeCount <= 0 || totalPoints < 0
                    || maxDepth <= 0) {
                throw new IllegalArgumentException(
                    "Invalid report"
                );
            }
        }
    }

    record Budget(long maxNodes, int maxDepth) {
        Budget {
            if (maxNodes <= 0 || maxDepth <= 0) {
                throw new IllegalArgumentException(
                    "Invalid budget"
                );
            }
        }
    }

    enum LimitCode {
        TOO_MANY_NODES,
        TOO_DEEP
    }

    sealed interface ScanResult permits Completed, Rejected {}

    record Completed(Report report) implements ScanResult {
        Completed {
            Objects.requireNonNull(report, "report");
        }
    }

    record Rejected(LimitCode code) implements ScanResult {
        Rejected {
            Objects.requireNonNull(code, "code");
        }
    }

    // Dùng cho input nông và làm reference oracle.
    // Vẫn có O(height) JVM call stack.
    static Report scanRecursive(Section node) {
        Objects.requireNonNull(node, "node");
        long count = 1L;
        long points = node.ownPoints();
        int maxDepth = 1;

        for (Section child : node.children()) {
            Report nested = scanRecursive(child);
            count = Math.addExact(
                count, nested.nodeCount()
            );
            points = Math.addExact(
                points, nested.totalPoints()
            );
            maxDepth = Math.max(
                maxDepth,
                Math.addExact(nested.maxDepth(), 1)
            );
        }
        return new Report(count, points, maxDepth);
    }

    // Một frame biểu diễn đúng công việc còn dở
    // tại một lời gọi trong mô hình recursion.
    private static final class Frame {
        final Section section;
        final int depth;
        int nextChildIndex;
        long count;
        long points;
        int maxDepth;

        Frame(Section section, int depth) {
            this.section = section;
            this.depth = depth;
            this.nextChildIndex = 0;
            this.count = 1L;
            this.points = section.ownPoints();
            this.maxDepth = depth;
        }
    }

    // FUNCTIONAL CORE: không sửa cây đầu vào,
    // không I/O; local mutable frames chỉ phục vụ xử lý.
    static ScanResult scanBounded(
            Section root, Budget budget) {
        Objects.requireNonNull(root, "root");
        Objects.requireNonNull(budget, "budget");

        ArrayDeque<Frame> frames = new ArrayDeque<>();
        frames.push(new Frame(root, 1));
        long discovered = 1L;

        while (!frames.isEmpty()) {
            Frame current = frames.peek();
            List<Section> children =
                current.section.children();

            if (current.nextChildIndex < children.size()) {
                Section child = children.get(
                    current.nextChildIndex++
                );

                // Kiểm budget TRƯỚC khi push frame mới.
                if (current.depth >= budget.maxDepth()) {
                    return new Rejected(LimitCode.TOO_DEEP);
                }
                if (discovered >= budget.maxNodes()) {
                    return new Rejected(
                        LimitCode.TOO_MANY_NODES
                    );
                }

                int childDepth =
                    Math.addExact(current.depth, 1);
                discovered = Math.addExact(
                    discovered, 1L
                );
                frames.push(new Frame(child, childDepth));
                continue;
            }

            // Tất cả children đã hoàn tất: postorder.
            Frame completed = frames.pop();
            if (frames.isEmpty()) {
                return new Completed(new Report(
                    completed.count,
                    completed.points,
                    completed.maxDepth
                ));
            }

            Frame parent = frames.peek();
            parent.count = Math.addExact(
                parent.count, completed.count
            );
            parent.points = Math.addExact(
                parent.points, completed.points
            );
            parent.maxDepth = Math.max(
                parent.maxDepth,
                completed.maxDepth
            );
        }
        throw new IllegalStateException(
            "A valid tree scan must complete at root"
        );
    }

    // Tạo input chain từ dưới lên, không dùng recursion.
    static Section chain(int length, long ownPoints) {
        if (length <= 0 || length > 200_000) {
            throw new IllegalArgumentException(
                "Length outside demo limit"
            );
        }
        if (ownPoints < 0) {
            throw new IllegalArgumentException(
                "Negative own points"
            );
        }

        Section result = new Section(
            "node", ownPoints, List.of()
        );
        for (int i = 1; i < length; i++) {
            result = new Section(
                "node", ownPoints, List.of(result)
            );
        }
        return result;
    }

    static Section sample() {
        Section leaf = new Section(
            "lesson", 3, List.of()
        );
        Section branch = new Section(
            "module", 2, List.of(leaf)
        );
        Section other = new Section(
            "exercise", 4, List.of()
        );
        return new Section(
            "course", 1, List.of(branch, other)
        );
    }

    public static void main(String[] args) {
        Section small = sample();
        Report recursive = scanRecursive(small);
        ScanResult iterative = scanBounded(
            small, new Budget(100, 10)
        );

        System.out.println(recursive);
        // Report[nodeCount=4, totalPoints=10, maxDepth=3]
        System.out.println(iterative);
        // Completed[report=Report[nodeCount=4,
        // totalPoints=10, maxDepth=3]]

        // Bài toán độ sâu lớn: CHỈ dùng iterative.
        Section deep = chain(50_000, 1);
        ScanResult okay = scanBounded(
            deep, new Budget(60_000, 60_000)
        );
        System.out.println(okay);
        // Completed[report=Report[nodeCount=50000,
        // totalPoints=50000, maxDepth=50000]]

        ScanResult limited = scanBounded(
            deep, new Budget(60_000, 2_000)
        );
        System.out.println(limited);
        // Rejected[code=TOO_DEEP]
    }
}
~~~

### 20.1. Trace trên cây nông

~~~text
             course:1
             /      \
         module:2  exercise:4
            |
         lesson:3

scanRecursive:
  node count = 4
  points = 1 + 2 + 3 + 4 = 10
  max depth = 3

scanBounded:
  push Frame(course, depth=1)
  push Frame(module, depth=2)
  push Frame(lesson, depth=3)
  finish lesson -> merge into module
  finish module -> merge into course
  push Frame(exercise, depth=2)
  finish exercise -> merge into course
  finish course -> Report(4,10,3)
~~~

### 20.2. Vì sao `Frame` mutable không làm `scanBounded` có side effect ngoài?

Mọi `Frame` được tạo cục bộ trong một lần gọi. Không frame nào thoát ra ngoài API; output là `Completed(Report)` hoặc `Rejected(LimitCode)` bất biến. Đầu vào là một tree value bất biến. Vì vậy **hành vi công khai của hàm** là một phép biến đổi thuần theo giá trị trong miền không overflow và đủ tài nguyên, dù implementation có biến local mutable.

### 20.3. Vì sao `scanBounded` chưa phải bộ decoder chống tấn công hoàn chỉnh?

Trong `main`, cây `deep` đã được **tạo trước khi scan**. Nếu input từ JSON cực lớn, application vẫn có thể tốn nhiều heap trước khi đi vào `scanBounded`. Production cần **giới hạn byte size, nesting depth và node count tại parser/boundary**, trước khi cấp phát toàn bộ graph.

### 20.4. Chiều sâu được kiểm trước khi thêm frame

Khi `current.depth >= budget.maxDepth()` mà vẫn còn child, thêm child sẽ có depth **lớn hơn** budget. Hàm trả `Rejected(TOO_DEEP)` ngay và không push frame ấy.

Với `root` depth 1:

~~~text
Budget(maxDepth=1)
  root là leaf -> Completed
  root có child -> Rejected(TOO_DEEP)
~~~

### 20.5. Ngân sách node là số lượt được phát hiện

`discovered` bắt đầu bằng 1 cho root. Trước khi push child:

~~~text
if discovered >= maxNodes:
    return TOO_MANY_NODES
~~~

Chính sách nghĩa là **không vượt quá `maxNodes` lượt node**. Nếu một node được tham chiếu nhiều lần từ các parent, case study đếm nó **mỗi lượt xuất hiện**. Một graph có cycle không thuộc hợp đồng `Section` tree xây dựng bình thường; khi dùng graph của nguồn khác cần thêm visited/cycle detection.

### 20.6. Không dùng `toString()` để in cây sâu

`Section` là record chứa `children: List<Section>`. Gọi `System.out.println(deep)` có thể làm JVM duyệt nested structure khi tạo chuỗi và gặp vấn đề stack/time/output size. Trong `main`, ta chỉ in **Report** và **ScanResult**, không in toàn bộ `Section`.

### 20.7. Chi phí đã tách đúng

| Phép | Thời gian | Java call stack bổ sung | Heap phụ trợ |
| --- | --- | --- | --- |
| `scanRecursive(root)` | \(O(n)\) | \(O(h)\) | Gần \(O(1)\) ngoài dữ liệu/return objects; report objects được tạo theo node |
| `scanBounded(root,budget)` | \(O(n)\) với input hợp lệ trong budget | \(O(1)\) theo chiều cao duyệt | \(O(h)\) `Frame` trên `ArrayDeque` |
| `chain(length,points)` | \(O(n)\) | \(O(1)\) | \(O(n)\) `Section` + list values |

Với `scanRecursive`, mỗi subtree trả `Report` riêng và có thể tạo object trung gian, dù call stack là rủi ro chính. Với `scanBounded`, frame đang xử lý chứa kết quả tích lũy cho subtree nên không cần tạo `Report` mới ở mỗi node.

## 21. Chứng minh `scanBounded` tính đúng

Ta có thể dùng **bất biến vòng lặp** thay cho một câu “vòng lặp chắc đúng”.

### 21.1. Bất biến của mỗi frame

Với một `Frame(node)`:

- `nextChildIndex` cho biết số child đã được **đẩy vào xử lý**.
- `count` ban đầu là 1, rồi nhận thêm số node của **các child đã hoàn tất**.
- `points` ban đầu là `node.ownPoints`, rồi cộng tổng của **các child đã hoàn tất**.
- `maxDepth` là depth lớn nhất của node và các subtree đã hoàn tất.

Một child **đang được xử lý** có frame riêng; kết quả của nó chỉ được cộng vào parent **sau khi child đã hoàn tất**.

### 21.2. Khi một frame hoàn tất

Nếu `nextChildIndex == children.size()`, không còn child chưa xử lý. Theo giả thiết quy nạp, mọi subtree con đã trả count/points/depth đúng; cộng chúng vào node hiện tại cho kết quả đúng của cả subtree. Ta pop frame và chuyển kết quả cho parent.

### 21.3. Khi frame root hoàn tất

Vì root không có parent, kết quả `count`, `points`, `maxDepth` của nó là kết quả **toàn cây**. Đây là vị trí duy nhất trả `Completed`.

### 21.4. Tính kết thúc của vòng lặp

Với một cây hữu hạn acyclic:

- Mỗi cạnh child được xét đúng một lần.
- Mỗi node được push đúng một lần **theo lượt xuất hiện trong cây**.
- Mỗi frame được pop sau khi đã xử lý các child.
- Số frame đang chờ có giới hạn bởi số node (và chặt hơn là chiều cao đối với triển khai postorder này).

Vì thế thuật toán kết thúc nếu không dừng sớm bởi budget hoặc lỗi arithmetic. Với graph có cycle, giả thiết “cây hữu hạn acyclic” không đúng, nên cần một thuật toán graph khác.

## 22. Cơ chế giới hạn: từ `StackOverflowError` sang lỗi miền có kiểu

Đặt `Budget(maxNodes,maxDepth)` nhằm **chuyển input quá lớn/thừa độ sâu thành một nhánh thất bại có thể dự đoán**:

~~~text
Input sâu 3 cấp, maxDepth=5
    -> Completed(Report)

Input sâu 50.000 cấp, maxDepth=2.000
    -> Rejected(TOO_DEEP)

Input 5.000 node, maxNodes=1.000
    -> Rejected(TOO_MANY_NODES)
~~~

Đây là một cách xử lý tốt hơn:

~~~java
// Không nên coi SOE là validation:
// try {
//     scanRecursive(untrustedRoot);
// } catch (StackOverflowError error) {
//     return "too deep";
// }
~~~

**Giới hạn quan trọng:** `scanBounded` kiểm số node và độ sâu **sau khi có `Section root`**, nên không thể thay **bộ giới hạn parser cấp bytes/depth**. Nó cũng không có deadline/cancellation mechanism; production cần thêm chính sách thời gian và work budget nếu node có chi phí xử lý không đồng đều.

### 22.1. Mã lỗi khác exception runtime

`Rejected(TOO_DEEP)` là một kết quả có nghĩa từ **quy tắc ngân sách**; `StackOverflowError` là dấu hiệu môi trường không thể tiếp tục mở frame. `ArithmeticException` từ `Math.addExact` báo tổng không biểu diễn được bằng `long`. Ba trường hợp cần **những hợp đồng xử lý khác nhau**.

### 22.2. Có thể dùng `BigInteger` cho tổng lớn

Nếu mỗi node có điểm số khổng lồ hoặc tổng vượt `long`, thay `totalPoints` bằng `BigInteger` sẽ tránh integer overflow toán học trong phép cộng, nhưng tăng chi phí CPU/heap; `BigInteger` **không xóa giới hạn số node, độ sâu hay thời gian**. Một API production nên chọn kiểu số và limit theo nhu cầu miền, không đợi test cực đoan mới quyết định.

## 23. JUnit Jupiter: kiểm kết quả, độ sâu và giới hạn ngân sách

Một test kiểu “gọi recursion với 1.000.000 cấp rồi `assertThrows(StackOverflowError.class)`” **không đáng tin**. Độ sâu tràn phụ thuộc stack budget, JIT, JVM và môi trường CI; test đó còn có thể làm ảnh hưởng worker test hoặc chẩn đoán sai.

Thay vào đó, kiểm:

- **Hai implementation cùng semantics** trên cây nhỏ.
- Bản iterative **đi hết một chain sâu** với ngân sách đủ.
- Giới hạn depth/nodes trả kết quả có kiểu đúng.
- Không thay đổi children hoặc output khi caller sửa collection nguồn.
- Phép cộng được kiểm bằng `Math.addExact` thay vì âm thầm overflow.
- Các tính chất trên được xác định theo **miền cây hữu hạn không cycle**.

### 23.1. Mã kiểm thử JUnit 5

Đặt `DeepTreeWalkDemoTest.java` trong cùng package với `DeepTreeWalkDemo`, thêm dependency **JUnit Jupiter 5** của dự án. Đây là mã kiểm thử minh họa, **không phải kết quả đã chạy biên dịch hoặc JUnit trong STEP 4**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import org.junit.jupiter.api.Test;

class DeepTreeWalkDemoTest {

    private static DeepTreeWalkDemo.Report completed(
            DeepTreeWalkDemo.ScanResult result) {
        if (result instanceof DeepTreeWalkDemo.Completed ok) {
            return ok.report();
        }
        fail("Expected Completed, got " + result);
        throw new AssertionError("unreachable");
    }

    private static DeepTreeWalkDemo.LimitCode rejected(
            DeepTreeWalkDemo.ScanResult result) {
        if (result instanceof DeepTreeWalkDemo.Rejected bad) {
            return bad.code();
        }
        fail("Expected Rejected, got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void shallowTreeMatchesIndependentExpectations() {
        var root = DeepTreeWalkDemo.sample();
        var expected = new DeepTreeWalkDemo.Report(
            4, 10, 3
        );

        assertEquals(expected,
            DeepTreeWalkDemo.scanRecursive(root));
        assertEquals(expected,
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(20, 10)
            )));
    }

    @Test
    void chainOfOneNodeWorksAtDepthBudgetOne() {
        var root = DeepTreeWalkDemo.chain(1, 7);

        assertEquals(
            new DeepTreeWalkDemo.Report(1, 7, 1),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(1, 1)
            ))
        );
    }

    @Test
    void deepChainIsProcessedWithoutRecursiveCallChain() {
        var root = DeepTreeWalkDemo.chain(50_000, 1);
        var result = completed(
            DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(
                    60_000, 60_000
                )
            )
        );

        assertEquals(50_000, result.nodeCount());
        assertEquals(50_000, result.totalPoints());
        assertEquals(50_000, result.maxDepth());
        // Không gọi scanRecursive(root) ở ca này.
    }

    @Test
    void depthBudgetRejectsBeforePushingDeeperFrame() {
        var deep = DeepTreeWalkDemo.chain(100, 1);

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_DEEP,
            rejected(DeepTreeWalkDemo.scanBounded(
                deep, new DeepTreeWalkDemo.Budget(200, 10)
            ))
        );
    }

    @Test
    void rootWithChildrenFailsBudgetOneDepth() {
        var root = DeepTreeWalkDemo.sample();

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_DEEP,
            rejected(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(100, 1)
            ))
        );
    }

    @Test
    void nodeBudgetRejectsBeforeVisitingFifthNode() {
        var root = DeepTreeWalkDemo.chain(5, 1);

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_MANY_NODES,
            rejected(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(4, 10)
            ))
        );
    }

    @Test
    void exactNodeBudgetIsAccepted() {
        var root = DeepTreeWalkDemo.sample();

        assertEquals(
            new DeepTreeWalkDemo.Report(4, 10, 3),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(4, 3)
            ))
        );
    }

    @Test
    void childrenAreDefensivelyCopied() {
        List<DeepTreeWalkDemo.Section> source =
            new ArrayList<>();
        source.add(new DeepTreeWalkDemo.Section(
            "child", 2, List.of()
        ));
        var parent = new DeepTreeWalkDemo.Section(
            "parent", 1, source
        );

        source.clear();
        assertEquals(1, parent.children().size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> parent.children().clear()
        );
        assertEquals(
            new DeepTreeWalkDemo.Report(2, 3, 2),
            completed(DeepTreeWalkDemo.scanBounded(
                parent,
                new DeepTreeWalkDemo.Budget(10, 10)
            ))
        );
    }

    @Test
    void invalidNodeDataAndBudgetAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Section(
                " ", 1, List.of()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Section(
                "x", -1, List.of()
            ));
        assertThrows(NullPointerException.class,
            () -> new DeepTreeWalkDemo.Section(
                "x", 0, null
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Budget(0, 5));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Budget(5, 0));
        assertThrows(IllegalArgumentException.class,
            () -> DeepTreeWalkDemo.chain(0, 1));
    }

    @Test
    void reportIsIndependentOfScanCallOrder() {
        var root = DeepTreeWalkDemo.sample();
        var budget = new DeepTreeWalkDemo.Budget(20, 10);

        var first = DeepTreeWalkDemo.scanBounded(root, budget);
        var second = DeepTreeWalkDemo.scanBounded(root, budget);

        assertEquals(first, second);
        assertEquals(
            new DeepTreeWalkDemo.Report(4, 10, 3),
            DeepTreeWalkDemo.scanRecursive(root)
        );
    }

    @Test
    void sharedSubtreeCountsEveryOccurrence() {
        var leaf = new DeepTreeWalkDemo.Section(
            "shared", 5, List.of()
        );
        var root = new DeepTreeWalkDemo.Section(
            "parent", 1, List.of(leaf, leaf)
        );

        assertEquals(
            new DeepTreeWalkDemo.Report(3, 11, 2),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(10, 10)
            ))
        );
    }

    @Test
    void arithmeticOverflowIsNotSilentlyWrapped() {
        var child = new DeepTreeWalkDemo.Section(
            "child", 1, List.of()
        );
        var root = new DeepTreeWalkDemo.Section(
            "parent", Long.MAX_VALUE, List.of(child)
        );

        assertThrows(ArithmeticException.class,
            () -> DeepTreeWalkDemo.scanRecursive(root));
        assertThrows(ArithmeticException.class,
            () -> DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(10, 10)
            ));
    }

    @Test
    void wideTreeAndDeepTreeMayHaveSameNodeCount() {
        var child = new DeepTreeWalkDemo.Section(
            "leaf", 1, List.of()
        );
        var wide = new DeepTreeWalkDemo.Section(
            "root", 1, List.of(child, child, child, child)
        );
        var deep = DeepTreeWalkDemo.chain(5, 1);
        var budget = new DeepTreeWalkDemo.Budget(10, 10);

        var a = completed(DeepTreeWalkDemo.scanBounded(
            wide, budget
        ));
        var b = completed(DeepTreeWalkDemo.scanBounded(
            deep, budget
        ));

        assertEquals(a.nodeCount(), b.nodeCount());
        assertEquals(a.totalPoints(), b.totalPoints());
        assertEquals(2, a.maxDepth());
        assertEquals(5, b.maxDepth());
    }

    @Test
    void zeroPointsAreValid() {
        var root = DeepTreeWalkDemo.chain(15, 0);

        assertEquals(
            new DeepTreeWalkDemo.Report(15, 0, 15),
            completed(DeepTreeWalkDemo.scanBounded(
                root,
                new DeepTreeWalkDemo.Budget(15, 15)
            ))
        );
    }

    @Test
    void resultNeverExceedsApprovedBudget() {
        var root = DeepTreeWalkDemo.sample();
        var budget = new DeepTreeWalkDemo.Budget(10, 10);
        var report = completed(
            DeepTreeWalkDemo.scanBounded(root, budget)
        );

        assertTrue(report.nodeCount() <= budget.maxNodes());
        assertTrue(report.maxDepth() <= budget.maxDepth());
    }

    @Test
    void finiteRandomShallowTreesMatchRecursiveOracle() {
        var random = new SplittableRandom(20261207);
        var budget = new DeepTreeWalkDemo.Budget(10_000, 10);

        for (int i = 0; i < 200; i++) {
            var root = randomTree(random, 4);
            var actual = completed(
                DeepTreeWalkDemo.scanBounded(root, budget)
            );
            var expected = DeepTreeWalkDemo.scanRecursive(root);
            assertEquals(expected, actual);
        }
    }

    private static DeepTreeWalkDemo.Section randomTree(
            SplittableRandom random, int depthRemaining) {
        int childCount = depthRemaining <= 1
            ? 0 : random.nextInt(0, 4);
        List<DeepTreeWalkDemo.Section> children =
            new ArrayList<>();
        for (int i = 0; i < childCount; i++) {
            children.add(randomTree(
                random, depthRemaining - 1
            ));
        }
        return new DeepTreeWalkDemo.Section(
            "node", random.nextLong(0, 100), children
        );
    }
}
~~~

### 23.2. Vì sao test sâu không dựa vào `assertThrows(StackOverflowError.class)`?

Một lời gọi recursive với input 50.000 cấp có thể tràn trên JVM này nhưng khác trên JVM khác. Đó không phải đặc tả portable của thuật toán.

Ta kiểm **điều tích cực**:

~~~text
Given một chain 50.000 cấp đã được tạo an toàn
When scanBounded với đủ budget
Then trả Completed(Report)
And nodeCount=50.000, maxDepth=50.000
And không cần recursion 50.000 frame.
~~~

Như vậy test có thể dùng cho nhiều môi trường hơn và tập trung vào contract của bản iterative.

### 23.3. Ngẫu nhiên nhưng có seed

Property test mẫu dùng `SplittableRandom(20261207)` để có dãy cây lặp lại được. Cây được giới hạn depth 4, nên bản recursive dùng làm **oracle trên dữ liệu nông**. Không lấy kết quả recursive trên input cực sâu làm điều kiện phải thành công; đó chính là giới hạn bài đang xử lý.

### 23.4. Hai implementation cùng sai vẫn có thể qua test đối chiếu

Vì vậy test nông đầu tiên dùng expected **tính tay** `Report(4,10,3)`, và các test có điều kiện về `TOO_DEEP`, `TOO_MANY_NODES`. Kết quả đối chiếu recursive/iterative là thêm bằng chứng, không phải một phép chứng minh độc lập hoàn toàn.

### 23.5. Test trên cây sâu cũng có chi phí heap

50.000 node `Section` được tạo và giữ trong bộ nhớ. Test có thể chạy chậm/thiếu RAM trong môi trường rất giới hạn. Nếu CI có hạn mức chặt, tách thành **stress test profile** hoặc dùng số cấp được benchmark phù hợp; không thay kết luận stack-safety bằng một ngưỡng cố định.

## 24. Property-based testing: viết luật thay vì chỉ thử ví dụ

Một thuộc tính cho scanner:

\[
\text{nodeCount}(root)
=1+\sum_{c\in children(root)}\text{nodeCount}(c).
\]

Tương tự:

\[
\text{totalPoints}(root)
=\text{ownPoints}(root)+\sum_{c}\text{totalPoints}(c).
\]

Và:

\[
\text{maxDepth}(root)
=
\begin{cases}
1 & children(root)=\varnothing\\
1+\max_c\text{maxDepth}(c) & \text{ngược lại}.
\end{cases}
\]

Các công thức này có thể được dùng để định nghĩa một **reference model** độc lập hoặc các metamorphic relations.

### 24.1. Thêm một leaf

Cho một cây `root` có điểm tổng `p` và số node `n`. Thêm một leaf điểm `w` vào vị trí hợp lệ dưới node cha:

~~~text
newCount = n + 1
newTotal = p + w
newMaxDepth >= oldMaxDepth
~~~

`newMaxDepth` không nhất thiết tăng 1: nếu thêm leaf vào nhánh nông, chiều sâu tối đa có thể giữ nguyên.

### 24.2. Đổi thứ tự sibling

Nếu phép tính chỉ cộng `ownPoints` và đếm node:

~~~text
count(permutation(children)) == count(children)
total(permutation(children)) == total(children)
maxDepth(permutation(children)) == maxDepth(children)
~~~

Trong `DeepTreeWalkDemo`, không có side effect output theo thứ tự, nên kết quả `Report` giữ nguyên khi hoán vị sibling. Với thuật toán **xuất danh sách theo preorder**, thứ tự sibling sẽ quan trọng.

### 24.3. Thay `ownPoints` của một leaf

Nếu điểm tăng từ `a` lên `b` và không overflow:

~~~text
newCount = oldCount
newDepth = oldDepth
newTotal = oldTotal - a + b
~~~

Đây là phép kiểm nội dung kết quả **khác** kiểm đơn thuần output của hai implementation.

### 24.4. Kết quả bị từ chối phải thuộc loại lỗi có nghĩa

Trong đoạn `scanBounded` hiện tại, thứ tự ưu tiên khi chuẩn bị push child là:

~~~text
1. depth budget
2. node budget
~~~

Nếu cả hai bị vi phạm tại cùng một thời điểm, hàm trả `TOO_DEEP`. Đây là **chính sách cụ thể** của implementation; test không nên kỳ vọng ngẫu nhiên `TOO_MANY_NODES`.

### 24.5. Shrinking

Nếu property fail trên một cây 200 node, framework có thể rút về:

~~~text
root: 1
  |
  +-- child: 2
       |
       +-- leaf: 3
~~~

với `maxDepth=2`, để thấy ngay lỗi **kiểm depth trước push**. Phản ví dụ nhỏ, giữ invariant của tree, thường dễ phân tích hơn log hàng nghìn node.

## 25. Mutation testing: thay sai thuật toán để kiểm suite có phát hiện

| Mutant cố ý | Hậu quả | Test/property cần bắt |
| --- | --- | --- |
| Bỏ base case của bản recursive | Không kết thúc/stack overflow | Review + test input leaf |
| `nextChildIndex` không tăng | Xử lý cùng child nhiều lần, vòng lặp | Test nông + timeout |
| Pop parent trước khi xong children | Count/sum thiếu | Expected tính tay, property |
| Cộng `count` hai lần | Số node sai | Report(4,10,3) |
| Quên cộng ownPoints | Tổng thiếu | Test shallow |
| Dùng depth root=0 khi hợp đồng root=1 | Depth lệch 1 | Test root leaf |
| Dùng `>` thay `>=` khi kiểm depth trước push | Cho sâu quá một cấp | Budget depth=1 |
| Chỉ kiểm maxNodes sau khi push | Vượt budget trước reject | Test exact boundary |
| Đổi `Math.addExact` thành `+` | Overflow âm thầm | Test Long.MAX_VALUE + 1 |
| Trả `Completed` trước khi xử lý mọi child | Kết quả thiếu | Wide/deep tree tests |
| Dùng `Set` visited để đếm tree occurrences | Shared subtree bị đếm thiếu | Shared leaf test |
| Sửa `Section.children` nguồn | Purity/alias vi phạm | Defensive-copy test |
| Dùng `child.toString()` trong DFS | Gây recursion gián tiếp | Static review/log policy |
| Retry sau `StackOverflowError` | Lỗi tài nguyên lặp | Design review |
| Bỏ giới hạn parser khi input ngoài | Resource exhaustion trước scanner | Integration boundary tests |

Mutation testing không chứng minh **không tồn tại lỗi**; một số mutant có thể tương đương với original trên miền input đã định. Mục tiêu là xem bộ test có thực sự bảo vệ **các invariant quan trọng của thuật toán** hay không.

## 26. Hiệu năng: so recursion, vòng lặp và explicit stack đúng cách

Khả năng tránh `StackOverflowError` **không tự làm thuật toán nhanh hơn**. Ba phương pháp có overhead khác nhau:

| Cách | Call stack bổ sung | Heap phụ trợ | Ưu điểm | Hạn chế |
| --- | --- | --- | --- | --- |
| Recursion trực tiếp | \(O(h)\) | Tùy output, thường ít frame heap | Rõ cấu trúc cây; code ngắn | Stack limit, frame overhead |
| Tail recursion Java | \(O(h)\) có thể xảy ra | Tùy accumulator | Dễ biến đổi từ toán học | Không có TCO guarantee |
| Vòng lặp tuyến tính | \(O(1)\) | \(O(1)\) nếu accumulator nhỏ | Thực dụng, dễ tối ưu | Không mô tả branch/backtracking trực tiếp |
| DFS với `Deque<Node>` | \(O(1)\) Java call stack | \(O(\text{frontier})\) | Hợp cây/graph, depth lớn | Thứ tự duyệt, visited và heap cần quản |
| Postorder với `Deque<Frame>` | \(O(1)\) Java call stack | \(O(h)\) | Hỗ trợ kết quả child trước parent | Cần state `nextChildIndex` |
| Trampoline | \(O(1)\) Java call stack | Nhiều `Bounce`/closure ngắn hạn | Giữ phong cách biểu đạt tail steps | Allocation, GC, khó debug hơn vòng lặp |
| Queue/BFS | \(O(1)\) Java call stack | \(O(\text{width})\) hoặc cao hơn | Tốt cho tìm đường ngắn trên đồ thị không trọng số | Queue lớn với tree rộng |

### 26.1. Độ phức tạp \(O(n)\) không quyết định latency

Hai thuật toán cùng \(O(n)\) có thể khác tốc độ vì:

- Số Java method calls và khả năng JIT inline.
- Cache locality của input và cấu trúc auxiliary.
- Cấp phát `Frame`, `Supplier`, `Report` và GC.
- Kiểm `Math.addExact`/`BigInteger` và chi phí số học.
- Tần suất logging, instrumentation, metrics.
- Branch prediction và thứ tự duyệt.

Một scanner iterative có thể chạy nhanh hoặc chậm hơn recursion trên cây **nông**, tùy JVM và dữ liệu. Với cây cực sâu, điểm khác biệt quan trọng là bản iterative **có hợp đồng stack safety rõ hơn**.

### 26.2. Dùng JMH cho microbenchmark thay vì đo một lần

~~~java
long start = System.nanoTime();
var report = DeepTreeWalkDemo.scanRecursive(
    DeepTreeWalkDemo.sample()
);
long elapsed = System.nanoTime() - start;
~~~

Đo một lần như vậy chịu ảnh hưởng JIT warmup, GC, CPU scaling và scheduling; không đáng tin để khẳng định “recursion nhanh gấp 2 lần”.

Nếu đo:

~~~text
Inputs:
  balanced tree: 10, 1.000, 100.000 nodes
  chain: 10, 1.000, 50.000 nodes
  star/wide tree: root + 10.000 children

Variants:
  recursive on safe shallow inputs
  iterative simple DFS
  iterative postorder
  trampoline (tail-like workloads)

Metrics:
  ns/op, bytes/op, allocation rate
  retained heap, GC, p95/p99 under load
  rejection rate with depth/node budget
~~~

Với recursion, **không chạy benchmark ở độ sâu cố tình vượt giới hạn** của môi trường. Dùng JMH warmup/forks/state, tách chi phí **tạo input** khỏi **scan** và dùng kết quả để tránh compiler loại bỏ công việc.

### 26.3. So trên cùng semantics

`countRecursive` chỉ đếm node không tương đương về chức năng với `scanBounded` vừa đếm, tính tổng, độ sâu và kiểm budget. Muốn benchmark công bằng, hai implementation phải:

1. Tính cùng số liệu.
2. Dùng cùng input snapshot.
3. Có cùng chính sách arithmetic.
4. Tách hoặc công bố chênh lệch do validation/budget.
5. Không đọc clock/I/O trong hot path nếu một bên không làm.

### 26.4. TCO không phải một nút “bật tối ưu” chung

Kể cả một JVM cụ thể tối ưu được một mẫu recursion nào đó, **không thể suy ra mọi hình dạng recursion đều an toàn**. Chiến lược thiết kế tốt phải dựa vào tính chất **được bảo đảm**, không dựa vào việc JIT tình cờ tối ưu một benchmark mẫu.

## 27. Debug `StackOverflowError` trong môi trường thật

Khi gặp stack overflow, cần tìm **chuỗi gọi lặp**, **điểm dừng bị bỏ lỡ** hay **input sâu bất thường**. Những bước điều tra có giá trị:

1. Xác định request/job/thao tác đã gây lỗi mà không ghi toàn bộ dữ liệu nhạy cảm.
2. Xem phần có ích của stack trace: method nào lặp và có chu kỳ giữa nhiều methods không.
3. Kiểm base case, độ đo giảm và nhánh có thể gọi lại với cùng input.
4. Xác định input có `depth`, `nodeCount`, chu trình hoặc giá trị cực biên.
5. Tìm những điểm recursion **gián tiếp** như serialization, record `toString`, logging, schema traversal, `equals/hashCode`.
6. Kiểm cấu hình JVM/thread liên quan, không suy từ máy phát triển sang production.
7. Cố gắng tái hiện bằng **input nhỏ nhất vẫn kích hoạt lỗi logic**, không đo stack bằng lời gọi vô hạn.
8. Đưa ra sửa thuật toán/limit và test ngăn tái diễn.

### 27.1. Trường hợp A: base case đúng nhưng input quá sâu

~~~text
process(10.000 nested nodes)
  -> process(child)
     -> process(child)
        ...
~~~

Điều tra thấy input là một chain hợp lệ về cấu trúc, nhưng `depth=10.000`. Cách sửa: xử lý bằng postorder/DFS iterative và đặt **maxDepth** phù hợp. Tăng `-Xss` chỉ là cân nhắc phụ nếu không thể đổi thuật toán và có thông số vận hành rõ.

### 27.2. Trường hợp B: cycle

~~~text
visit(A)
  visit(B)
    visit(C)
      visit(A)
        ...
~~~

Root cause là **chưa kiểm cycle**, không phải stack nhỏ. Chuyển sang iterative mà không có `visited` hoặc `activePath` sẽ vẫn lặp vô hạn. Cách sửa: định nghĩa graph semantics, phát hiện chu trình và báo lỗi/loại cạnh theo policy.

### 27.3. Trường hợp C: tự gọi qua `toString`

~~~java
static void logCategory(Category category) {
    System.out.println(category); // Có thể gọi toString sâu.
}
~~~

Nếu `Category` là record sâu hoặc có chu trình qua field mutable, logging có thể kích hoạt chuỗi lời gọi mới. Cách sửa: log ID/count/depth, giới hạn độ sâu hiển thị, không serialize toàn bộ graph vào một message.

### 27.4. Bắt lỗi ở ranh giới cuối cùng có thể có ích cho giám sát, không phải “recover rồi tiếp tục”

Một tầng giám sát cuối cùng đôi khi nhận được một `Error` để ghi sự cố hoặc khởi động lại workload theo cơ chế quản lý process. Tuy nhiên:

- Không giả định còn đủ stack để tạo báo cáo lớn.
- Không cố retry chính input đó vô hạn.
- Không đổi `StackOverflowError` thành HTTP 400 tùy tiện nếu chưa có phân loại input.
- Không nuốt toàn bộ `Throwable` rồi coi transaction đã an toàn.

Ưu tiên **ngăn lỗi bằng validation và thuật toán có budget**, sau đó kiểm cơ chế xử lý sự cố ở mức hệ thống.

## 28. Quyết định thiết kế: khi nào giữ recursion?

Không có luật “đệ quy Java luôn sai”. Khi chọn:

| Tình huống | Hướng thường phù hợp | Lý do |
| --- | --- | --- |
| Cây nông với chiều sâu bảo đảm, ví dụ AST parser giới hạn | Recursion | Ngắn gọn, gần định nghĩa toán học |
| Danh sách có thể dài hàng trăm nghìn node | Vòng lặp | \(O(1)\) call stack |
| Cây sâu không biết trước, cần duyệt từng node | DFS `ArrayDeque` | Không mở frame theo depth |
| Cây sâu cần xử lý child trước parent | Postorder với explicit frames | Mô phỏng continuation stack |
| Thuật toán tail-like trong mô hình functional library | Trampoline hoặc loop | Bước trì hoãn tránh recursion Java sâu |
| Graph có cycle | Iterative DFS/BFS + visited/activePath | Kiểm termination và semantics graph |
| JSON/XML do client cung cấp | Parser có depth/node/byte budget | Chặn resource attack trước object graph |
| Chỉ tăng stack để “chữa” recursion vô hạn | Không phù hợp | Không sửa termination |
| Recursion depth được chứng minh tối đa vài chục | Recursion có thể rất hợp lý | Độ rõ và chi phí nhỏ |

### 28.1. Một quy tắc thực dụng

Nếu **độ sâu tối đa là hằng số nhỏ được kiểm chứng từ domain** và stack của môi trường mục tiêu có dư địa hợp lý, recursion có thể là lựa chọn tốt.

Nếu **độ sâu phụ thuộc input ngoài hoặc kích thước dữ liệu không giới hạn**, hãy chọn iterative/explicit stack hoặc kiểm ngân sách ở boundary. Tránh chọn chỉ vì “hàm này chạy được trên dữ liệu thử”.

### 28.2. Giới hạn depth không thay giới hạn nodes

Một cây chỉ sâu 2 cấp nhưng root có một triệu children vẫn có thể tốn **heap và CPU** rất lớn. Ngược lại, một chain chỉ một child mỗi node có thể ít nhánh nhưng depth rất cao. Cần ít nhất **hai ngân sách độc lập**: độ sâu và tổng số node/work items.

### 28.3. Giới hạn node không thay timeout

Ngay cả khi cây có 100 node, mỗi node có thể thực hiện phép tính số lớn hoặc I/O chậm. Một deadline/cancellation policy vẫn cần nếu workload có SLA. Việc bỏ recursion chỉ giải quyết **một chiều tài nguyên**.

### 28.4. Trường hợp stack vẫn là lựa chọn kỹ thuật đúng

Một parser recursive descent có thể dễ debug hơn nhiều so với state machine tường minh. Nếu parser có **hard nesting limit thấp** đã kiểm tại boundary và test trên runtime mục tiêu, recursion hoàn toàn có thể phù hợp. Không cần tự viết trampoline khổng lồ cho một grammar không cho nesting quá 20 cấp.

## 29. Những ngộ nhận dễ dẫn tới lỗi

| Ngộ nhận | Hệ quả | Cách hiểu đúng |
| --- | --- | --- |
| “Có base case thì không thể `StackOverflowError`.” | Input sâu vẫn tràn | Termination khác stack safety |
| “SOE luôn là do vòng lặp vô hạn.” | Bỏ sót chain hữu hạn rất sâu | Kiểm độ sâu input |
| “`StackOverflowError` là `RuntimeException`.” | Catch sai loại | Nó thuộc `Error`, `VirtualMachineError` |
| “Chỉ cần tăng heap `-Xmx`.” | Không giải quyết frame exhaustion | Stack và heap có giới hạn khác nhau |
| “Tăng `-Xss` là fix vĩnh viễn.” | Tăng native memory/thread | Sửa thuật toán và input limits |
| “Java tự tối ưu mọi tail recursion.” | Recursion sâu tràn stack | Java 17 không bảo đảm TCO |
| “Đệ quy đuôi là lúc có `return` cuối.” | Nhận diện tail call sai | Lời gọi phải là thao tác cuối không còn công việc sau |
| “`return n + f(n-1)` là tail recursive.” | Trả về vẫn cần cộng | `f` chưa ở tail position |
| “BigInteger chữa cả stack overflow.” | Stack vẫn O(n) | Nó chỉ xử lý độ rộng số học |
| “Dùng `record` là không thể tràn stack.” | `toString/equals` có thể đi sâu | Bất biến khác resource safety |
| “Cây nhiều node luôn sâu.” | Chọn sai thuật toán | Depth phụ thuộc shape |
| “Cây có ít node thì sâu không đáng kể.” | Chain vẫn h=n | Cần kiểm `maxDepth` |
| “Chỉ đếm lời gọi tổng cộng để đo stack.” | Fibonacci hiểu sai | Đếm concurrent active frames |
| “Chuyển recursion sang `while` tự sửa cycle.” | Vòng lặp vẫn chạy vô hạn | Cần visited/active path |
| “Gặp lại node là luôn có cycle.” | DAG bị báo sai | Phân biệt visited với activePath |
| “`HashSet<Node>` luôn an toàn trên graph.” | equals/hashCode recursive | Dùng ID/identity phù hợp |
| “Explicit stack không tốn bộ nhớ.” | Heap/OOM khi frontier lớn | Phân tích heap budget |
| “DFS push children theo thứ tự vẫn pop cùng thứ tự.” | Output bị đảo | `Deque` là LIFO |
| “`Deque` chỉ dùng cho DFS preorder.” | Không dùng được subtree aggregation | Dùng frame nextChildIndex cho postorder |
| “Trampoline không tạo object.” | GC pressure | More/closure có thể allocation mỗi bước |
| “Stream lazy thì đệ quy bên trong an toàn.” | Dựng Stream có recursion | Lazy outer API không sửa recursive callback |
| “`peek` chắc chắn ghi log mọi node.” | Mất audit/traces | Stream có short-circuit/tối ưu |
| “`long` sum không bao giờ overflow với 50k node.” | Dữ liệu điểm lớn vẫn vượt long | Dùng checked arithmetic |
| “Một test SOE ở 10k cấp portable.” | CI không ổn định | Kiểm iterative result/budget |
| “JIT warmup chứng minh runtime luôn tối ưu.” | Prod khác debug/test | Không dựa vào tối ưu không cam kết |
| “Bắt SOE rồi retry là resiliency.” | Lặp lỗi, tài nguyên không an toàn | Prevent/limit; handle incidents ở boundary |
| “Budget scanner đủ bảo vệ HTTP.” | Payload đã OOM trước scan | Limit tại decoder |
| “Depth=2 nghĩa là tree nhỏ.” | Root có triệu children | Giới hạn node/byte riêng |
| “Đúng kết quả là đủ.” | Vượt deadline/heap/stack | Thêm resource contract |
| “FP bắt buộc viết đệ quy, không được dùng vòng lặp.” | Thiết kế kém an toàn trên JVM | Pure API có thể dùng loop cục bộ |

### 29.1. Câu hỏi chẩn đoán

Khi review một method recursive, đặt câu hỏi:

> **Độ đo nào giảm để bảo đảm kết thúc? Độ sâu frame lớn nhất được tính từ hình dạng input nào? Nếu input vượt giới hạn đó, hệ thống trả lỗi có nghĩa hay ném `StackOverflowError`?**

Nếu chưa trả lời được, một kết quả chạy thành công trên fixture nhỏ **chưa đủ bằng chứng** để đưa thuật toán vào production.

## 30. Bài tập thực hành có lời giải

Các bài tập đi từ mô hình stack, nhận diện lỗi termination, đến thiết kế DFS, postorder và giới hạn tài nguyên. Nếu một bài hỏi liệu Java 17 “chắc chắn” ném SOE ở một depth cụ thể, đáp án cần phân biệt **nguy cơ cao** với **bảo đảm portable**.

### Bài 1 — Đếm lời gọi còn hoạt động

~~~java
static int f(int n) {
    if (n == 0) return 0;
    return 1 + f(n - 1);
}
~~~

Với `f(4)`, có tối đa bao nhiêu lời gọi của chính `f` đang hoạt động nếu tính cả base case?

**Lời giải:** **5** lời gọi: `f(4)`, `f(3)`, `f(2)`, `f(1)`, `f(0)`. Chưa tính caller method và runtime frames.

### Bài 2 — Có base case có đủ không?

~~~java
static int broken(int n) {
    if (n == 0) return 0;
    return 1 + broken(n);
}
~~~

Tại sao `broken(5)` có thể tràn stack?

**Lời giải:** Tham số vẫn là `5` trong mọi lời gọi, base case `n==0` không thể tới được. Đây là lỗi **termination**, không phải chỉ do cấu hình `-Xss` nhỏ.

### Bài 3 — Giảm sai hướng

`f(n) = n==0 ? 0 : 1+f(n-1)` có được xác định trên mọi `int` theo nghĩa lập trình thực dụng không?

**Lời giải:** Không. Với `n<0`, độ đo đi xa base case; phép trừ int có thể overflow/wraparound, và trước đó recursion có thể vượt stack. Cần giới hạn miền `n>=0` hoặc xử lý trường hợp âm riêng.

### Bài 4 — Termination vs stack safety

Hàm `countDown(1_000_000)` luôn giảm tham số về 0. Điều đó chứng minh được gì?

**Lời giải:** Với số học phù hợp và miền dương, chứng minh **termination về logic**, không chứng minh **stack safety** trên JVM hữu hạn. Call depth là \(O(n)\); nên dùng vòng lặp nếu input lớn.

### Bài 5 — Tên lỗi

`StackOverflowError` là subtype của `RuntimeException` hay `Error`?

**Lời giải:** Nó là `Error`, cụ thể là `VirtualMachineError`. Không nên xử lý như một lỗi validation thông thường hoặc `catch (Exception)` rồi cho rằng đã bắt được nó.

### Bài 6 — Stack hay heap?

`ArrayDeque<Frame>` lưu frame tường minh nằm ở đâu trong mô hình Java thông thường?

**Lời giải:** Các object `Frame` và backing array của `ArrayDeque` thường được cấp phát/quản lý trên **heap theo mô hình quan sát**, không tạo một Java method frame mới cho từng node. JIT có thể tối ưu allocation cụ thể; về độ phức tạp ta vẫn tính heap phụ trợ.

### Bài 7 — Chi phí DFS cây cân bằng

Cây nhị phân cân bằng có \(n=65.535\) node, chiều cao theo số tầng khoảng bao nhiêu?

**Lời giải:** \(2^{16}-1=65.535\), nên cây nhị phân hoàn hảo có **16 tầng**. DFS recursive có call stack \(O(16)\) trong mô hình này, dù duyệt tổng cộng hàng chục nghìn node.

### Bài 8 — Cây chain

Cây có 65.535 node nhưng mỗi node chỉ có một child. Độ sâu recursion DFS là bao nhiêu theo số tầng?

**Lời giải:** **65.535 tầng**. Cùng nodeCount với bài 7 nhưng độ sâu lớn hơn rất nhiều. Đây là lý do maxDepth phải được đo riêng với nodeCount.

### Bài 9 — Fibonacci naive

~~~java
static long fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
~~~

Tại sao thời gian lớn nhưng độ sâu không cùng cấp với số lời gọi tổng?

**Lời giải:** Mỗi lời gọi có hai nhánh nhưng thực thi lần lượt; một đường sâu nhất giảm `n` tới base case, nên **call stack O(n)**, trong khi **số lời gọi tổng tăng theo hàm mũ**. Cần thêm giới hạn `n>=0` và kiểm overflow số.

### Bài 10 — Nhận diện tail recursion

Trong hai phương thức:

~~~java
static long a(int n) {
    return n == 0 ? 0 : n + a(n - 1);
}
static long b(int n, long acc) {
    return n == 0 ? acc : b(n - 1, acc + n);
}
~~~

Phương thức nào tail-recursive?

**Lời giải:** `b`, vì lời gọi `b(n-1,...)` là thao tác cuối; `a` phải cộng `n` sau lời gọi con. Cần thêm guard `n<0`, và `acc+n` có thể overflow nếu không kiểm.

### Bài 11 — Tail recursion có bảo đảm tránh SOE trong Java 17?

**Lời giải:** Không. Java 17 không bảo đảm TCO. Khi depth phụ thuộc input lớn, dùng loop/trampoline/explicit stack hoặc ràng buộc depth.

### Bài 12 — Sửa hàm đệ quy đuôi thành vòng lặp

Viết `sum(1..n)` với \(O(1)\) call stack, giả sử `n>=0`.

**Gợi ý lời giải:**

~~~java
static long safeSum(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long sum = 0;
    for (long i = 1; i <= n; i++) {
        sum = Math.addExact(sum, i);
    }
    return sum;
}
~~~

Dùng `long i` tránh wraparound của `int i` tại biên `Integer.MAX_VALUE`. Hàm vẫn tốn \(O(n)\) CPU; với `n` cực lớn cần deadline.

### Bài 13 — Giai thừa và overflow

`factorialRecursive(21)` có hai rủi ro gì nếu không dùng `Math.multiplyExact`?

**Lời giải:** Về số học, `21!` vượt `long` nên có thể overflow âm thầm. Về call stack, recursion cần \(O(n)\) frame; với 21 tầng thường chưa là vấn đề trên JVM phổ biến, nhưng với `n` rất lớn rủi ro SOE tồn tại. Hai rủi ro **khác nhau**.

### Bài 14 — `BigInteger` có chữa SOE không?

Một hàm `factorialBig(n)` vẫn gọi chính nó `n` lần. Có stack-safe cho `n=1_000_000` không?

**Lời giải:** Không có bảo đảm. `BigInteger` giải quyết độ rộng kết quả, không giảm call depth. Nó còn tăng chi phí arithmetic/heap khi kết quả phình lớn.

### Bài 15 — `-Xss` dùng để làm gì?

**Lời giải:** Trên JVM hỗ trợ, `-Xss` cấu hình kích thước stack của thread theo nền tảng/runtime. Tăng giá trị có thể cho phép chuỗi gọi sâu hơn nhưng tăng chi phí bộ nhớ/native address space theo thread. Nó không sửa recursion vô hạn và không là giải pháp portable tuyệt đối.

### Bài 16 — Multiple threads

Hai platform threads cùng chạy recursion có chia sẻ một JVM call stack không?

**Lời giải:** Không. Mỗi thread có stack riêng trong mô hình JVM. Nhiều thread + stack lớn làm tổng nhu cầu tài nguyên process tăng.

### Bài 17 — Duyệt linked list dài

Một `Link` 100.000 node cần tính tổng. Nên dùng recursion trực tiếp hay vòng lặp?

**Lời giải:** Vòng lặp qua `cursor = cursor.next()` phù hợp hơn vì dùng \(O(1)\) call stack. Có thể dùng `Math.addExact` để phát hiện overflow. Nếu linked structure có cycle do nguồn ngoài, cần visited policy.

### Bài 18 — DFS dùng stack nào?

Khi dùng `ArrayDeque<Node> pending`, độ phức tạp bổ sung có chắc \(O(1)\) không?

**Lời giải:** Call stack theo depth \(O(1)\), nhưng `pending` cần **heap** và có thể giữ nhiều node theo frontier — tối đa \(O(n)\) trong một số hình dạng cây/thuật toán.

### Bài 19 — Thứ tự LIFO

Root có children `[A,B,C]`. Nếu `push(A)`, `push(B)`, `push(C)` vào `ArrayDeque`, node nào được `pop()` trước?

**Lời giải:** `C`, vì `push`/`pop` là **LIFO**. Nếu cần A trước, push từ C tới A.

### Bài 20 — Postorder cần nhớ gì?

Để tính `total(node) = own + totals(children)` bằng explicit stack, một frame cần ít nhất những thông tin nào?

**Lời giải:** Node đang xử lý, **vị trí child tiếp theo** (`nextChildIndex`), accumulator `subtotal` và thông tin độ sâu/kết quả bổ sung nếu cần. Sau khi child hoàn thành, chuyển subtotal của child vào frame cha.

### Bài 21 — Vì sao không pop cha ngay khi push child?

**Lời giải:** Cha còn nhiệm vụ xử lý những child khác và kết hợp kết quả. Nếu pop sớm mà không giữ continuation riêng, có thể bỏ sót child hoặc mất subtotal đã tích lũy.

### Bài 22 — Kết quả case study

Với cây:

~~~text
course:1
  module:2
    lesson:3
  exercise:4
~~~

Tính `Report`.

**Lời giải:** `nodeCount=4`, `totalPoints=10`, `maxDepth=3`. Root ở depth 1.

### Bài 23 — Budget depth=1

`scanBounded(rootLeaf,Budget(1,1))` trả gì? Còn `rootWithChild` với budget giống vậy?

**Lời giải:** Leaf trả `Completed(Report(nodeCount=1,maxDepth=1,...))`. Root có child trả `Rejected(TOO_DEEP)` trước khi push child depth 2.

### Bài 24 — Budget node count

Cây có 5 node, budget `maxNodes=4`, `maxDepth=10`; với shape cho phép đi đủ sâu, kết quả?

**Lời giải:** `Rejected(TOO_MANY_NODES)` khi sắp khám phá node thứ 5. Không tăng `discovered` vượt budget rồi mới kiểm.

### Bài 25 — Cả depth và count cùng vi phạm

Trong `scanBounded`, nhánh ưu tiên mã lỗi nào khi muốn push child vừa quá depth vừa quá maxNodes?

**Lời giải:** `TOO_DEEP`, vì code kiểm `current.depth >= maxDepth` trước `discovered >= maxNodes`. Đây là một policy của ví dụ; muốn chính sách khác phải đổi code/test.

### Bài 26 — Deep chain 50.000 node

`chain(50_000,1)` được scan với `Budget(60_000,60_000)`. `Report` nào được mong đợi?

**Lời giải:** `Report(50_000,50_000,50_000)`. Bản iterative dùng heap frames theo chiều sâu, **không tạo 50.000 Java recursive call frames**.

### Bài 27 — Shared subtree

Một root có hai vị trí children đều trỏ cùng `leaf` có 5 điểm, root có 1 điểm. Theo semantics **tree occurrence** của case study, result?

**Lời giải:** `nodeCount=3`, `totalPoints=11`, `maxDepth=2`, vì `leaf` được tính **hai lượt**. Nếu yêu cầu DAG unique nodes, kết quả khác và phải dùng visited set/ID riêng.

### Bài 28 — Graph có cycle

`A -> B -> C -> A` được xử lý bằng DFS iterative nhưng không có `visited`. Đã sửa termination chưa?

**Lời giải:** Chưa. Vòng lặp vẫn có thể push vô hạn và cuối cùng hết heap/timeout. Cần cycle detection/visited theo semantics graph.

### Bài 29 — Diamond DAG có phải cycle?

~~~text
A -> B -> D
 \-> C -> D
~~~

Việc gặp D hai lần có chứng minh graph có cycle không?

**Lời giải:** Không. D là node shared. Dùng **activePath/gray state** để phát hiện back-edge trên đường DFS hiện tại; visited global chỉ dùng để tránh duyệt lại nếu muốn đếm unique nodes.

### Bài 30 — `toString` trên record sâu

Vì sao in nguyên `Section` chain 50.000 cấp có thể gặp vấn đề dù scan iterative đã an toàn?

**Lời giải:** `Section.toString()` do record sinh có thể đi theo trường `children` qua nhiều lớp; việc định dạng đối tượng là **một thuật toán duyệt khác**, có thể sâu/đắt đỏ. Hãy log summary hoặc preview giới hạn độ sâu, không in cả tree.

### Bài 31 — Stream vô hạn

`Stream.iterate(1,x->x+1)` có cần giới hạn khi chỉ muốn 10 phần tử?

**Lời giải:** Có: dùng `.limit(10)` hoặc terminal short-circuit phù hợp. Stream lazy không có nghĩa tiêu thụ vô hạn phần tử mà vẫn kết thúc.

### Bài 32 — Trampoline

Tại sao `More(() -> step(next))` có thể tránh deep Java call stack, nhưng `More(step(next))` không có cùng ý nghĩa?

**Lời giải:** Lambda trì hoãn việc tạo bước tiếp theo cho tới khi **vòng lặp trampoline** gọi `Supplier.get`. Nếu gọi `step(next)` ngay khi tạo đối tượng, ta lại thực thi recursion tức thời. Ngoài ra, trampoline có allocation và vẫn cần termination.

### Bài 33 — Checked arithmetic

Cây root có `Long.MAX_VALUE` điểm và một child có 1 điểm. Với `Math.addExact`, scanner nên làm gì?

**Lời giải:** Ném `ArithmeticException` thay vì trả một số âm do overflow. Production có thể đổi sang `BigInteger` hoặc trả lỗi `TOTAL_OUT_OF_RANGE` có kiểu nếu đây là lỗi miền dự kiến. **Stack safety không chứng minh numerical safety.**

### Bài 34 — Giới hạn tại parser

Một JSON 500 MB được deserialize thành cây trước khi gọi `scanBounded(maxNodes=1000,maxDepth=20)`. Đã bảo vệ service đủ chưa?

**Lời giải:** Chưa. Heap/CPU có thể bị tiêu thụ trước scanner. Cần byte/depth/node limits **ngay trong decoder/streaming parser** và áp chính sách timeout, request concurrency.

### Bài 35 — Chọn giải pháp cho cây nông

Một AST có độ sâu tối đa được chứng minh **12** bởi grammar/decoder và cần viết parser dễ đọc. Có cần bắt buộc chuyển toàn bộ recursion thành frame objects?

**Lời giải:** Không nhất thiết. Recursion có thể là lựa chọn rõ ràng, an toàn đủ trong miền đó sau khi kiểm runtime/stack budget. Đừng đánh đổi readability mà không có rủi ro thực tế.

### Bài 36 — Nhận diện nhiều lớp an toàn

Một PR đổi recursion thành DFS iterative, bổ sung `maxDepth`, nhưng không giới hạn số node, không xử lý cycle, và gọi `logger.info(root.toString())`. Đã sẵn sàng production chưa?

**Lời giải:** Chưa. Vẫn có nguy cơ heap/CPU exhaustion, nontermination trên graph cycle và recursion sâu qua `toString`. Cần tổng hợp **termination, stack safety, resource budget, graph semantics và logging policy**.

## 31. Checklist review trước khi dùng recursion trong Java

### 31.1. Termination và miền đầu vào

1. **Base case được mô tả chính xác chưa?**
2. **Mọi lời gọi con có làm giảm một độ đo có giới hạn dưới không?**
3. **Hàm có xử lý `null`, empty, số âm và dữ liệu sai miền không?**
4. **Có mutual recursion/indirect recursion không?**
5. **Đối tượng nguồn là tree hay graph có cycle?**
6. **Nếu graph có cycle, visited/activePath policy đã rõ chưa?**
7. **Có tách loại lỗi input sai khỏi lỗi runtime/hạ tầng không?**
8. **Có kiểm overflow số học hoặc nguy cơ chia cho 0 không?**
9. **Có trường hợp branch không thể đến base case không?**
10. **Có test phản ví dụ nhỏ cho base case và điều kiện giảm không?**

### 31.2. Stack và cấu hình JVM

11. **Đã tính độ sâu stack theo input shape chưa?**
12. **Có phân biệt total calls với active frames không?**
13. **Có số đo `maxDepth` của input thật không?**
14. **Có hiểu Java 17 không bảo đảm tail-call optimization không?**
15. **Có tránh giả định tail recursion tự động O(1) stack không?**
16. **Có mô tả giới hạn stack theo môi trường chứ không gán một ngưỡng cố định không?**
17. **Có dùng `-Xss` như biện pháp đánh đổi được đo, không là fix cho termination không?**
18. **Có cân nhắc tổng native memory của nhiều platform threads không?**
19. **Có tránh cố chạy input cực sâu trong test chỉ để chờ `StackOverflowError` không?**
20. **Có biết `StackOverflowError` thuộc `Error` và không xử lý như validation không?**

### 31.3. Thuật toán thay thế và tính đúng

21. **Nếu input dài/sâu, có thể dùng vòng lặp hoặc explicit stack không?**
22. **Nếu child result cần trước parent, có frame với `nextChildIndex` không?**
23. **Có đặt invariant rõ cho mỗi frame/accumulator không?**
24. **Có kiểm stack tường minh không bị tăng vô hạn với cycle không?**
25. **Có phân tích heap `Deque` theo width/frontier và depth không?**
26. **Có bảo toàn encounter order nếu output phụ thuộc thứ tự không?**
27. **Có dùng visited theo identity/ID đúng ngữ nghĩa DAG không?**
28. **Có test cả cây rộng, cây chain và cây nhiều mức không?**
29. **Có test kết quả trên cây nông bằng oracle độc lập không?**
30. **Có test cùng input bất biến cho cùng output mà không sửa source không?**

### 31.4. Giới hạn tài nguyên và vận hành

31. **Có giới hạn request bytes trước khi parse không?**
32. **Có giới hạn nesting depth tại decoder và tại thuật toán không?**
33. **Có giới hạn node count/work items không?**
34. **Có deadline, cancellation và concurrency budget thích hợp không?**
35. **Có số liệu GC, allocation và latency trên workload mục tiêu không?**
36. **Có tránh `toString`/serialization không giới hạn với object graph sâu không?**
37. **Có phân loại `TOO_DEEP`, `TOO_MANY_NODES`, overflow và lỗi input riêng không?**
38. **Có test boundary khi đúng bằng limit và vừa vượt limit không?**
39. **Có ghi nhận rủi ro I/O, timeout và error recovery ở shell không?**
40. **Có tài liệu nói rõ giả thiết tree hữu hạn, acyclic và semantics khi shared subtree không?**

Một checklist chỉ có ý nghĩa khi mỗi câu trả lời gắn với **code, test hoặc bằng chứng**. Viết “đã kiểm depth” nhưng check sau khi đã tạo 1.000.000 frame không phải biện pháp bảo vệ stack hữu hiệu.

## 32. Tổng kết: đệ quy là công cụ biểu đạt, stack safety là hợp đồng vận hành

Đệ quy giúp mô tả những cấu trúc tự tương tự rất tự nhiên:

~~~text
sum(node)
  = ownValue(node) + sum(children)
~~~

Nhưng Java phải thực thi các lời gọi trong một mô hình có **stack frame hữu hạn**. Với input quá sâu, một hàm **thuần, bất biến, có điểm dừng** vẫn có thể gây `StackOverflowError`. Khả năng kết thúc về toán học **không** suy ra stack safety; việc tránh stack overflow **không** suy ra an toàn heap, CPU hoặc deadline.

~~~text
        THUẬT TOÁN ĐỆ QUY
                |
                v
         Có base case?
                |
                v
        Độ đo luôn giảm?
                |
                v
       Độ sâu stack tối đa?
          /             \
  Giới hạn nhỏ       Không kiểm soát
       |                  |
       v                  v
 Recursion có thể      Vòng lặp hoặc
 hợp lý               explicit stack
       |                  |
       +-------+----------+
               |
               v
          RESOURCE BUDGET
     maxDepth + maxNodes + bytes
      + deadline + concurrency
               |
               v
       IMMUTABLE RESULT / ERROR
               |
               v
         IMPERATIVE SHELL
       I/O, logging, monitoring
~~~

**Java 17 không bảo đảm tối ưu đệ quy đuôi** thành vòng lặp. Tăng `-Xss` có thể thay đổi ngưỡng tràn nhưng tăng chi phí stack của thread và không chữa recursion vô hạn. Trong đa số bài toán tuyến tính lớn, **vòng lặp** vừa đơn giản vừa stack-safe. Với cây sâu cần tính sau khi xử lý con, **postorder bằng `ArrayDeque<Frame>`** là một lựa chọn thực tế. Trampoline có thể mô phỏng tail calls nhưng cần tính chi phí cấp phát.

Case study `DeepTreeWalkDemo` minh họa cách giữ **functional core**: đầu vào là các `Section` bất biến, output là `Completed(Report)` hoặc `Rejected(LimitCode)`, local mutable frame không rò ra ngoài, và mỗi thao tác được thực hiện dưới ngân sách `maxNodes`/`maxDepth`. Những giới hạn tại thuật toán vẫn phải được kết hợp với **parser byte/depth limits**, kiểm graph cycle, timeout và memory budget ở production.

**Nguyên tắc thực hành:** trước khi dùng recursion trên JVM, hãy hỏi ba câu — **“Có kết thúc với mọi input được cam kết không?”, “Độ sâu call stack tối đa là bao nhiêu?”, “Nếu vượt ngân sách, chương trình trả lỗi có kiểm soát hay thất bại vì tài nguyên?”**. Sự kết hợp giữa **mô hình hàm thuần** và **thuật toán phù hợp JVM** mới tạo ra phần mềm vừa dễ suy luận vừa vận hành an toàn.
