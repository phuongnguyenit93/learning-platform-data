# Đệ quy, kích thước stack và điều kiện phát sinh StackOverflowError

Mỗi lần một phương thức Java được gọi, JVM cần lưu trạng thái thực thi của lần gọi đó. Trong mô hình JVM, trạng thái này được biểu diễn bằng một **frame** trên stack của luồng. Khi phương thức gọi chính nó hoặc gọi một chuỗi phương thức lặp lại, mỗi lời gọi đang chờ hoàn thành cần một frame tương ứng. Nếu stack của luồng không còn đủ chỗ cho lời gọi tiếp theo, JVM có thể ném `StackOverflowError`.

Đệ quy là kỹ thuật hữu ích cho cây, đồ thị, chia để trị và các bài toán có cấu trúc tự đồng dạng. Vấn đề xuất hiện khi độ sâu lời gọi lớn hơn khả năng stack của luồng, điều kiện dừng không đạt được hoặc một chuỗi callback vô tình quay lại chính nó. Hiểu mối quan hệ giữa call stack, frame, `-Xss` và giới hạn tài nguyên giúp phân biệt lỗi thuật toán với lỗi cấu hình runtime.

## 1. Stack của luồng và frame phương thức

### 1.1 Mỗi luồng có stack thực thi riêng

Trong mô hình của JVM, mỗi luồng có một JVM stack riêng. Stack lưu các frame cho những phương thức đang được thực thi trên luồng đó. Khi một phương thức được gọi, một frame mới được tạo; khi phương thức trả về hoặc kết thúc bằng exception chưa được xử lý trong phương thức, frame được loại khỏi stack khi quá trình unwind diễn ra.

```mermaid
flowchart TD
    A[Thread main] --> B[JVM stack của main]
    B --> C[Frame: main]
    C --> D[Frame: service]
    D --> E[Frame: calculate]
    E --> F[Frame: calculate gọi đệ quy]
```

Các frame đang chờ được vẽ theo thứ tự lời gọi. Trong ví dụ này, `calculate` gọi lại chính nó; frame mới nằm trên frame cũ. Khi lời gọi sâu nhất trả về, các frame được gỡ lần lượt theo thứ tự ngược với thứ tự gọi.

JVMS mô tả JVM stack như một cấu trúc logic. Một implementation có thể hiện thực stack bằng native stack, vùng nhớ riêng hoặc cách tổ chức khác. Không nên đồng nhất hoàn toàn mô hình frame trừu tượng với một bố cục bộ nhớ vật lý giống nhau trên mọi JVM.

Theo mô hình JVMS, JVM stack có thể có kích thước cố định hoặc được mở rộng/thu nhỏ động. Nếu một phép tính cần stack lớn hơn giới hạn cho phép, JVM có thể ném `StackOverflowError`. Nếu implementation hỗ trợ mở rộng động nhưng không thể cấp phát thêm bộ nhớ khi mở rộng, nó có thể ném `OutOfMemoryError`.

### 1.2 Frame chứa những gì?

Một frame có các thành phần logic chính:

| Thành phần | Vai trò |
|---|---|
| Local variable array | Chứa tham số và biến cục bộ của phương thức theo các slot. |
| Operand stack | Nơi bytecode lấy toán hạng và đẩy kết quả của phép tính. |
| Runtime constant pool reference | Hỗ trợ liên kết runtime tới constant pool của lớp hoặc interface chứa phương thức. |
| Dữ liệu điều khiển thực thi | Hỗ trợ trả về caller và xử lý trạng thái của lời gọi. |

Trong class file, Code attribute mô tả `max_locals` và `max_stack` cho phương thức. Đây là giới hạn logic của local variable array và operand stack theo bytecode. Khi chạy, implementation còn có thể cần dữ liệu nội bộ khác; frame do JIT biên dịch cũng không nhất thiết có bố cục vật lý giống frame của interpreter.

Một phương thức có nhiều biến cục bộ hoặc biểu thức cần operand stack sâu có thể cần frame lớn hơn. Vì vậy, cùng một giới hạn stack có thể cho phép số lần gọi khác nhau tùy phương thức và cách JVM thực thi. Không có một con số độ sâu đệ quy cố định áp dụng cho mọi chương trình.

### 1.3 Stack khác heap

Stack và heap đảm nhiệm những vai trò khác nhau:

| Đặc điểm | Stack của luồng | Java heap |
|---|---|---|
| Nội dung chính | Frame của các lời gọi phương thức và trạng thái thực thi theo luồng. | Đối tượng và mảng Java. |
| Phạm vi | Mỗi luồng có stack riêng theo mô hình JVM. | Được chia sẻ giữa các luồng. |
| Vòng đời | Frame được thêm khi gọi phương thức và gỡ khi phương thức kết thúc. | Đối tượng được thu hồi theo reachability bởi GC. |
| Lỗi thường gặp | `StackOverflowError` khi stack không đủ chỗ; có thể có lỗi cấp phát stack khi tạo luồng. | `OutOfMemoryError: Java heap space` khi không thể cấp phát object trong heap. |

Một đối tượng được tạo bằng `new` thường nằm trên heap, còn biến cục bộ chứa tham chiếu tới đối tượng có thể nằm trong frame. Việc frame bị gỡ không đồng nghĩa đối tượng chắc chắn bị thu hồi: nếu đối tượng còn được tham chiếu từ nơi khác, nó vẫn reachable.

## 2. Đệ quy hoạt động như thế nào?

Đệ quy xảy ra khi một phương thức gọi lại chính nó, trực tiếp hoặc gián tiếp thông qua phương thức khác. Một lời giải đệ quy thường có hai phần:

1. **Điều kiện dừng (base case):** xác định trường hợp có thể trả kết quả mà không gọi đệ quy thêm.
2. **Bước thu nhỏ (recursive step):** chuyển bài toán thành một hoặc nhiều bài toán con nhỏ hơn, tiến gần tới điều kiện dừng.

Ví dụ tính tổng từ 1 đến `n`:

```java
public class RecursiveSum {
    static long sumTo(int n) {
        if (n <= 0) {
            return 0;
        }
        return n + sumTo(n - 1);
    }

    public static void main(String[] args) {
        System.out.println(sumTo(5)); // 15
    }
}
```

Với `sumTo(5)`, chuỗi lời gọi là `sumTo(5)`, `sumTo(4)`, `sumTo(3)`, `sumTo(2)`, `sumTo(1)`, `sumTo(0)`. Sau khi điều kiện dừng trả về 0, các lời gọi trước đó tiếp tục cộng kết quả rồi trả về caller.

```mermaid
flowchart TD
    A[sumTo 5] --> B[sumTo 4]
    B --> C[sumTo 3]
    C --> D[sumTo 2]
    D --> E[sumTo 1]
    E --> F[sumTo 0: trả về 0]
    F --> G[Trả ngược: 1, 3, 6, 10, 15]
```

Mỗi lời gọi đang chờ kết quả giữ một frame cho tới khi lời gọi con trả về. Với cách triển khai này, độ sâu stack tăng tuyến tính theo `n`, tức O(n). Dù thuật toán có điều kiện dừng đúng, đầu vào đủ lớn vẫn có thể làm độ sâu vượt giới hạn stack.

Hãy phân biệt **tổng số lần gọi** với **độ sâu lời gọi đồng thời**. Một thuật toán đệ quy có thể thực hiện rất nhiều lời gọi theo thời gian nhưng chỉ giữ một số frame giới hạn tại một thời điểm. Stack tiêu thụ theo đường lời gọi sâu nhất đang chờ, không phải cộng dồn mọi lời gọi đã hoàn tất. Với DFS, độ sâu stack thường liên quan tới chiều cao đường đi sâu nhất; tổng số node quyết định lượng công việc nhưng không nhất thiết là độ sâu stack.

## 3. Những dạng đệ quy dễ gây StackOverflowError

### 3.1 Không có điều kiện dừng hoặc điều kiện dừng không thể đạt

Ví dụ lỗi:

```java
static int loop(int value) {
    return loop(value + 1);
}
```

Phương thức luôn gọi lại chính nó và không có nhánh trả về. Mỗi lần gọi thêm một frame, vì vậy stack tiếp tục tăng cho đến khi JVM không thể đáp ứng lời gọi tiếp theo.

Một lỗi khó nhận ra hơn là điều kiện dừng có tồn tại nhưng dữ liệu không bao giờ thỏa mãn:

```java
static int search(int value) {
    if (value == 0) {
        return 0;
    }
    return search(value + 1); // Nếu value dương, bước này đi xa khỏi 0
}
```

Khi thiết kế đệ quy, hãy xác định một đại lượng tiến triển (ví dụ độ dài mảng còn lại, độ sâu cây hoặc giá trị đầu vào) và chứng minh rằng mỗi bước làm đại lượng đó tiến gần base case.

### 3.2 Đệ quy gián tiếp hoặc đệ quy tương hỗ

Một phương thức không nhất thiết gọi chính nó trực tiếp mới gây đệ quy:

```java
static boolean isEven(int n) {
    if (n == 0) return true;
    return isOdd(n - 1);
}

static boolean isOdd(int n) {
    if (n == 0) return false;
    return isEven(n - 1);
}
```

Đây là đệ quy tương hỗ. Với `n` không âm, hai phương thức tiến dần tới 0. Nếu hàm được gọi với số âm mà không có xử lý phù hợp, phép trừ có thể tiếp tục đi xa khỏi điều kiện dừng. Khi đọc stack trace, các frame có thể luân phiên giữa `isEven` và `isOdd` thay vì lặp lại một tên phương thức duy nhất.

### 3.3 Độ sâu hợp lệ nhưng vượt giới hạn stack

Một thuật toán có base case đúng vẫn có thể cần quá nhiều frame. Ví dụ, duyệt một cây lệch sâu hàng trăm nghìn node bằng DFS đệ quy có thể làm stack tràn, dù cấu trúc cây hợp lệ và không có chu trình.

Độ sâu thực tế phụ thuộc vào:

- Số lời gọi đang chờ tại thời điểm sâu nhất.
- Kích thước frame của từng phương thức.
- Stack size được cấp cho luồng.
- JVM implementation, hệ điều hành, kiến trúc và trạng thái interpreter/JIT.

Vì vậy, không nên dùng một ngưỡng đầu vào cố định dựa trên kết quả chạy ở máy phát triển để kết luận rằng thuật toán sẽ an toàn trong mọi môi trường.

### 3.4 Chu trình trong dữ liệu hoặc callback

Đệ quy cũng có thể xuất hiện khi xử lý dữ liệu có chu trình hoặc các lời gọi callback quay lại nhau:

- Duyệt đồ thị mà không có tập `visited`, khiến hai node tham chiếu lẫn nhau được duyệt lặp vô hạn.
- `toString()`, `equals()` hoặc `hashCode()` của các object liên kết vòng gọi lại nhau.
- Listener A gọi B, B gọi C, rồi C kích hoạt A.
- Serializer hoặc mapper duyệt object graph hai chiều mà không quản lý identity/cycle.
- Một getter hoặc proxy gọi lại chính getter đó qua lớp trung gian.

Ví dụ đồ thị cần đánh dấu node đã thăm:

```java
import java.util.HashSet;
import java.util.Set;

static void visit(Node node, Set<Node> visited) {
    if (node == null || !visited.add(node)) {
        return;
    }

    process(node);
    for (Node next : node.neighbors()) {
        visit(next, visited);
    }
}
```

`visited.add(node)` trả về `false` khi node đã được thêm trước đó, giúp kết thúc nhánh gặp chu trình. Trong ứng dụng thật, cách định nghĩa identity của node phải phù hợp với mô hình dữ liệu; nếu `equals()` hoặc `hashCode()` cũng đệ quy theo graph, cần tránh dùng chúng theo cách tạo vòng gọi mới.

## 4. Điều gì xảy ra khi stack cạn?

Khi một luồng cần thêm frame nhưng stack đã đạt giới hạn cho phép, JVM có thể ném `StackOverflowError` cho luồng đó. Nếu stack được mở rộng động nhưng không thể cấp phát thêm bộ nhớ, lỗi có thể là `OutOfMemoryError`. `StackOverflowError` là một lớp con của `VirtualMachineError`, thuộc nhánh `Error` chứ không phải `Exception` thông thường.

Stack trace có thể có dạng:

```text
Exception in thread "main" java.lang.StackOverflowError
    at demo.RecursiveSum.sumTo(RecursiveSum.java:8)
    at demo.RecursiveSum.sumTo(RecursiveSum.java:8)
    at demo.RecursiveSum.sumTo(RecursiveSum.java:8)
    at demo.RecursiveSum.sumTo(RecursiveSum.java:8)
    ...
```

Các frame lặp lại là dấu hiệu mạnh của đệ quy sâu hoặc đệ quy không kết thúc. Với đệ quy gián tiếp, stack trace có thể cho thấy một chuỗi nhiều phương thức lặp lại. Nếu stack trace dừng ở một phương thức khác với nơi bắt đầu lỗi, hãy xem toàn bộ chuỗi lời gọi và đường gọi ngược từ frame đó.

Không phải mọi lỗi liên quan stack đều là `StackOverflowError`:

| Lỗi | Ngữ cảnh thường gặp |
|---|---|
| `StackOverflowError` | Một luồng cần stack sâu hơn giới hạn cho phép, thường do đệ quy hoặc chuỗi lời gọi quá sâu. |
| `OutOfMemoryError: unable to create native thread` | Không thể tạo thêm platform thread do giới hạn hệ điều hành, native memory hoặc giới hạn tiến trình. |
| `OutOfMemoryError: Java heap space` | Không thể cấp phát đối tượng trong heap. |
| `OutOfMemoryError` liên quan native memory | Không thể cấp phát một vùng nhớ native hoặc tài nguyên bộ nhớ ngoài heap. |

Khi tạo nhiều platform thread, mỗi luồng thường cần vùng stack native được reserve/commit theo implementation và hệ điều hành. Vì vậy, tăng stack size có thể làm số luồng tối đa tạo được giảm xuống. Đây là vấn đề ngân sách tài nguyên khác với việc một luồng duy nhất đệ quy quá sâu.

`StackOverflowError` không nên được dùng làm cơ chế điều khiển chương trình. Khi stack đã cạn, trạng thái thực thi của luồng có thể không phù hợp để tiếp tục xử lý nghiệp vụ; hãy tìm và sửa nguyên nhân đệ quy hoặc độ sâu lời gọi.

## 5. `-Xss`: cấu hình kích thước stack

### 5.1 Tham số `-Xss`

Trong HotSpot, `-Xss` đặt kích thước stack cho platform thread. Ví dụ:

```bash
# Yêu cầu stack khoảng 1 MiB cho mỗi platform thread
java -Xss1m -jar service.jar

# Yêu cầu stack khoảng 512 KiB cho mỗi platform thread
java -Xss512k -jar service.jar
```

Có thể dùng các hậu tố như `k`, `m` hoặc `g` để chỉ đơn vị. Giá trị mặc định và kích thước tối thiểu được hỗ trợ phụ thuộc JVM, hệ điều hành, kiến trúc và bản dựng. Một số nền tảng có thể áp dụng giới hạn hoặc làm tròn kích thước theo trang bộ nhớ. Không có một giá trị mặc định duy nhất đúng cho mọi máy.

### 5.2 Tăng `-Xss` có thể giúp gì?

Stack lớn hơn cho phép một platform thread giữ được nhiều frame hơn trong một số trường hợp. Điều này có thể hữu ích khi ứng dụng có thuật toán đệ quy sâu hợp lệ hoặc framework tạo chuỗi lời gọi sâu.

Tuy nhiên, tăng `-Xss` chỉ làm dịch chuyển giới hạn. Nó không sửa được đệ quy vô hạn, chu trình callback hoặc thuật toán có độ sâu không kiểm soát. Nếu đầu vào có thể lớn tùy ý, việc chỉ tăng stack sẽ trì hoãn lỗi và khiến vấn đề xuất hiện ở mức đầu vào lớn hơn.

### 5.3 Đánh đổi bộ nhớ khi tăng stack

Với platform thread, stack là một phần ngân sách bộ nhớ native của tiến trình. Nếu ứng dụng có `N` luồng và mỗi stack được cấu hình với kích thước `S`, tổng không gian stack tiềm năng có quy mô tỷ lệ với `N × S`, dù lượng thực sự được commit có thể thấp hơn và tùy hệ điều hành.

Ví dụ minh họa ngân sách reserve:

| Số platform thread | Stack yêu cầu mỗi luồng | Tổng kích thước danh nghĩa |
|---:|---:|---:|
| 100 | 1 MiB | 100 MiB |
| 500 | 1 MiB | 500 MiB |
| 1.000 | 1 MiB | 1.000 MiB, xấp xỉ 0,98 GiB |
| 1.000 | 2 MiB | 2.000 MiB, xấp xỉ 1,95 GiB |

Đây là phép tính quy mô để lập ngân sách, không phải dự đoán chính xác RSS. Bộ nhớ stack có thể được reserve và commit theo cách khác nhau tùy nền tảng. Dù vậy, nó cho thấy tăng `-Xss` trên hệ thống có nhiều luồng có thể tiêu tốn đáng kể không gian địa chỉ và tài nguyên native.

### 5.4 Khi nào nên thay đổi `-Xss`?

Chỉ cân nhắc thay đổi sau khi:

1. Đã xác định stack trace cho thấy độ sâu lời gọi hợp lệ và có giới hạn.
2. Đã kiểm tra base case, điều kiện tiến triển và chu trình dữ liệu/callback.
3. Đã cân nhắc chuyển sang thuật toán lặp hoặc dùng cấu trúc stack tường minh.
4. Đã tính số lượng platform thread và ngân sách native memory.
5. Đã thử nghiệm trên đúng JDK, hệ điều hành và workload triển khai.

Không nên giảm `-Xss` chỉ để tiết kiệm bộ nhớ nếu chưa kiểm tra độ sâu lời gọi thực tế. Stack quá nhỏ có thể khiến lỗi chỉ xuất hiện trong một request hiếm, một đường xử lý exception sâu hoặc một đầu vào đặc biệt.

## 6. Vì sao Java không bảo đảm tối ưu tail recursion?

Một lời gọi là *tail call* khi lời gọi khác là thao tác cuối cùng của phương thức, không còn phép tính nào cần thực hiện sau khi lời gọi trả về.

Ví dụ:

```java
static long sumTail(int n, long result) {
    if (n <= 0) {
        return result;
    }
    return sumTail(n - 1, result + n);
}
```

Về mặt toán học, đây là dạng đệ quy đuôi. Một số ngôn ngữ và runtime có thể tối ưu tail call để tái sử dụng frame. Tuy nhiên, Java không đưa ra bảo đảm ngôn ngữ hoặc JVM rằng lời gọi đệ quy đuôi sẽ được chuyển thành vòng lặp hay tái sử dụng frame.

Do đó, không nên giả định `sumTail` dùng stack O(1). Nếu cần bảo đảm bộ nhớ stack không tăng theo `n`, hãy viết vòng lặp:

```java
static long sumIterative(int n) {
    long result = 0;
    for (int current = n; current > 0; current--) {
        result += current;
    }
    return result;
}
```

JIT có thể tối ưu một số đoạn mã, nhưng tối ưu hóa phụ thuộc implementation, phiên bản, profiling và trạng thái chạy. Không dùng khả năng tối ưu tình cờ làm cam kết về tính đúng đắn hoặc giới hạn stack.

## 7. Chuyển đệ quy thành thuật toán lặp

Khi độ sâu có thể lớn hoặc không biết trước, chuyển sang vòng lặp thường giúp kiểm soát bộ nhớ rõ hơn.

### 7.1 Duyệt cây bằng stack tường minh

Đệ quy DFS:

```java
void visit(Node node) {
    if (node == null) return;
    process(node);
    for (Node child : node.children()) {
        visit(child);
    }
}
```

Phiên bản lặp sử dụng `Deque`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

void visitIterative(Node root) {
    if (root == null) return;

    Deque<Node> pending = new ArrayDeque<>();
    pending.push(root);

    while (!pending.isEmpty()) {
        Node current = pending.pop();
        process(current);

        for (Node child : current.children()) {
            if (child != null) {
                pending.push(child);
            }
        }
    }
}
```

Stack tường minh chuyển trạng thái chờ từ JVM call stack sang cấu trúc dữ liệu trên heap. Điều này tránh tăng frame theo độ sâu đệ quy của thuật toán, nhưng không làm biến mất nhu cầu bộ nhớ: `Deque` vẫn có thể tăng lớn và cần chính sách giới hạn phù hợp. Nếu duyệt đồ thị có chu trình, vẫn cần `visited` để tránh xử lý lặp vô hạn.

### 7.2 Chọn cấu trúc phù hợp với bài toán

| Tình huống | Hướng xử lý |
|---|---|
| Đệ quy giảm đều và độ sâu nhỏ, có giới hạn rõ | Có thể giữ đệ quy vì code ngắn và thể hiện cấu trúc bài toán. |
| Độ sâu phụ thuộc input bên ngoài, có thể rất lớn | Ưu tiên vòng lặp hoặc stack/queue tường minh. |
| Duyệt cây/đồ thị | Dùng stack/queue tường minh; thêm `visited` nếu có chu trình. |
| Chia để trị tạo nhiều nhánh | Đánh giá cả độ sâu lẫn số bài toán con; cân nhắc giới hạn kích thước và chiến lược xử lý. |
| Callback hoặc object graph có chu trình | Quản lý trạng thái, identity, reentrancy hoặc phát hiện chu trình. |

## 8. Platform thread và virtual thread

Trên platform thread, JVM thường gắn luồng Java với một luồng hệ điều hành và stack native tương ứng. `-Xss` có ý nghĩa trực tiếp đối với kích thước stack của loại luồng này trong HotSpot.

Virtual thread (Java 21 trở lên) có mô hình khác. Virtual thread không giữ một native stack riêng có kích thước cố định tương ứng trong suốt vòng đời như platform thread. Stack của virtual thread được runtime quản lý dưới dạng các stack chunk có thể lưu trong heap và thay đổi theo nhu cầu khi virtual thread được mount/unmount trên carrier thread.

Điều này cho phép tạo số lượng virtual thread lớn mà không cần reserve một native stack lớn cho từng virtual thread. Tuy nhiên:

- Đệ quy sâu vẫn cần lưu trạng thái lời gọi và vẫn có thể dẫn đến `StackOverflowError`.
- `-Xss` không phải cách đặt một native stack riêng cho từng virtual thread theo cùng ý nghĩa với platform thread.
- Bộ nhớ heap dùng cho stack chunk và các object được giữ bởi frame vẫn cần được tính vào ngân sách bộ nhớ.
- Native method, pinning hoặc các tương tác runtime đặc biệt có thể ảnh hưởng cách virtual thread được mount và quản lý.

Vì vậy, khi điều tra lỗi stack, cần xác định luồng gặp lỗi là platform thread hay virtual thread. Đừng áp dụng trực tiếp phép tính `số luồng × -Xss` cho số lượng virtual thread.

## 9. Chẩn đoán StackOverflowError

### 9.1 Đọc stack trace

Khi gặp `StackOverflowError`, hãy kiểm tra:

- Một frame có lặp lại hàng trăm hoặc hàng nghìn lần không?
- Có hai hay nhiều phương thức luân phiên xuất hiện không?
- Frame lặp bắt đầu từ method nào và được gọi từ component nào?
- Có một base case không đạt được, hoặc giá trị đầu vào không tiến về base case không?
- Có chu trình trong graph, listener, serializer, `toString()`, `equals()` hoặc `hashCode()` không?

Nếu lỗi chỉ xuất hiện ở một số request, so sánh độ sâu dữ liệu và đường gọi giữa request thành công và request lỗi. Với cây/JSON/XML lồng sâu, độ sâu nesting có thể quan trọng hơn tổng số phần tử.

### 9.2 Dùng thread dump

Thread dump cho biết các luồng đang chạy và stack trace của chúng tại thời điểm chụp. Với HotSpot có thể dùng:

```bash
jcmd <pid> Thread.print
```

Hoặc:

```bash
jstack <pid>
```

Thread dump hữu ích để xem các luồng khác có đang bị block, deadlock hoặc chờ executor hay không. Với `StackOverflowError`, stack trace của exception thường là bằng chứng trực tiếp hơn về chuỗi frame tại thời điểm lỗi; thread dump sau khi luồng đã unwind có thể không còn giữ nguyên trạng thái đã gây lỗi.

### 9.3 Xác nhận stack size và cờ VM

Trên HotSpot, có thể xem các cờ liên quan:

```bash
java -XX:+PrintFlagsFinal -version
```

Với tiến trình đang chạy:

```bash
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
```

Tìm cờ như `ThreadStackSize` trong output nếu bản dựng công bố. Cách hiển thị đơn vị và giá trị mặc định phụ thuộc phiên bản. Hãy kết hợp thông tin đó với lệnh khởi chạy thực tế, biến môi trường, argument file và cấu hình service.

### 9.4 Kiểm tra độ sâu bằng thử nghiệm có kiểm soát

Nếu nghi ngờ thuật toán có độ sâu lớn nhưng không rõ ngưỡng, hãy kiểm thử trong tiến trình riêng với đầu vào tăng dần và cùng JDK/cấu hình triển khai. Ghi lại:

- Kích thước input và độ sâu lớn nhất.
- Thời gian chạy và mức bộ nhớ.
- JDK vendor/version, OS, kiến trúc và loại thread.
- `-Xss` và các cờ liên quan.
- Stack trace nếu có lỗi.

Không có ngưỡng đệ quy phổ quát. Kết quả thử nghiệm chỉ có ý nghĩa với cấu hình và phương thức cụ thể; thay đổi compiler, JIT, frame size hoặc JDK có thể làm ngưỡng thay đổi.

## 10. Ví dụ phân tích một lỗi thực tế

Giả sử một API nhận cấu trúc cây do người dùng gửi lên. Hầu hết request có độ sâu vài chục cấp và chạy bình thường; một request chứa cấu trúc lồng sâu hơn nhiều khiến service ghi log `StackOverflowError` trong hàm `mapNode`.

Quy trình điều tra:

1. Đọc stack trace và xác nhận `mapNode` lặp lại liên tục.
2. Kiểm tra hàm có base case cho node rỗng hay không.
3. Đo độ sâu cây của request lỗi; phân biệt độ sâu với tổng số node.
4. Kiểm tra dữ liệu có tham chiếu vòng hoặc proxy tạo chuỗi callback quay lại node cũ không.
5. Xác định giới hạn nesting hợp lệ của API và từ chối input vượt giới hạn ở biên hệ thống.
6. Nếu dữ liệu sâu hợp lệ là yêu cầu nghiệp vụ, chuyển mapper sang thuật toán lặp dùng `Deque` và theo dõi bộ nhớ heap của cấu trúc tường minh.
7. Chỉ cân nhắc điều chỉnh `-Xss` nếu đã chứng minh độ sâu hợp lệ cần thêm stack và ngân sách native memory cho phép.

Trong tình huống này, tăng `-Xss` có thể giảm tần suất lỗi nhưng không thay thế việc giới hạn input hoặc sửa thuật toán. Nếu API cho phép cấu trúc lồng sâu tùy ý, một giới hạn nesting rõ ràng cũng là biện pháp bảo vệ tài nguyên và giảm nguy cơ bị khai thác bằng input gây cạn stack.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Mỗi biến Java luôn được lưu trên stack. | Frame có local variable slots, nhưng object thường nằm trên heap; JIT còn có thể tối ưu hoặc loại bỏ một số giá trị vật lý. |
| Chỉ đệ quy trực tiếp mới gây `StackOverflowError`. | Đệ quy gián tiếp, callback cycle và chuỗi phương thức sâu cũng có thể làm stack tăng. |
| Có base case thì không thể tràn stack. | Base case có thể hợp lệ nhưng độ sâu cần thiết vẫn vượt giới hạn stack. |
| Tăng `-Xss` sửa được đệ quy vô hạn. | Nó chỉ tăng giới hạn; chuỗi gọi không kết thúc vẫn tiếp tục tiêu thụ stack. |
| Java tự tối ưu mọi tail recursion. | Java không bảo đảm tail-call optimization; hãy dùng vòng lặp nếu cần stack O(1). |
| `StackOverflowError` giống `OutOfMemoryError: Java heap space`. | Một lỗi liên quan stack của luồng; lỗi kia liên quan cấp phát object trong heap. |
| `-Xss` đặt stack riêng cho từng virtual thread như platform thread. | Virtual thread dùng stack chunk do runtime quản lý; mô hình `-Xss` không tương đương. |

## 12. Những điểm cần ghi nhớ

- JVM stack là cấu trúc thực thi riêng theo luồng trong mô hình JVM; mỗi lời gọi phương thức cần một frame.
- Frame chứa local variables, operand stack và dữ liệu điều khiển; `max_locals`/`max_stack` mô tả giới hạn logic trong Code attribute.
- Đệ quy cần base case và bước thu nhỏ bảo đảm tiến tới base case. Đệ quy gián tiếp hoặc chu trình callback cũng có thể làm stack tăng.
- `StackOverflowError` xảy ra khi một luồng không thể đáp ứng nhu cầu stack tiếp theo trong giới hạn runtime cho phép; độ sâu tối đa không cố định cho mọi phương thức hoặc JVM.
- `-Xss` điều chỉnh stack của platform thread trong HotSpot; stack lớn hơn có thể cho phép sâu hơn nhưng làm tăng ngân sách native memory theo số luồng.
- Java không bảo đảm tail recursion được tối ưu thành vòng lặp. Dùng vòng lặp hoặc stack tường minh khi độ sâu lớn hoặc không biết trước.
- Virtual thread quản lý stack bằng các stack chunk trong heap; không áp dụng máy móc phép tính stack native của platform thread.
- Dùng stack trace, thread dump, cờ VM và thử nghiệm có kiểm soát để tìm nguyên nhân; sửa base case, chu trình hoặc thuật toán trước khi tăng stack size.
