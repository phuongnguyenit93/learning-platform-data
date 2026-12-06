# StackOverflowError và giới hạn độ sâu stack

StackOverflowError xảy ra khi một luồng cần thêm stack frame nhưng không còn đủ stack space theo giới hạn runtime. Trường hợp thường gặp nhất là đệ quy không có điểm dừng đúng, nhưng lỗi cũng có thể đến từ chuỗi lời gọi gián tiếp, callback lặp, cấu trúc dữ liệu lồng quá sâu hoặc một thuật toán duyệt cây/đồ thị dùng call stack không phù hợp với độ sâu đầu vào.

Khi điều tra lỗi, cần hiểu stack là tài nguyên riêng của từng thread, mỗi lần gọi method có thể tạo thêm frame, và độ sâu tối đa không phải một con số cố định cho mọi method. Kích thước frame phụ thuộc bytecode, local variables, operand stack, interpreter/JIT và cách JVM triển khai. Tăng kích thước stack bằng -Xss có thể làm thay đổi ngưỡng xảy ra lỗi, nhưng thường chỉ trì hoãn triệu chứng nếu nguyên nhân là recursion không giới hạn hoặc input depth không được kiểm soát.

Bài học thuộc chương **Lỗi và sự cố JVM** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích vai trò của thread stack và stack frame trong lời gọi method.
- Phân biệt StackOverflowError với OutOfMemoryError và lỗi tạo native thread.
- Nhận diện đệ quy trực tiếp, đệ quy gián tiếp và recursion do callback.
- Đọc stack trace để tìm chu kỳ lời gọi và điểm bắt đầu có ý nghĩa.
- Hiểu giới hạn của -Xss và ảnh hưởng tới số platform thread, native memory.
- Phân biệt stack của platform thread với cơ chế stack chunk của virtual thread.
- Dùng thread dump, JFR, logging có kiểm soát và test để tái hiện sự cố.
- Chuyển recursion sâu sang iteration/explicit stack khi phù hợp.
- Đặt giới hạn độ sâu, phát hiện chu trình và kiểm soát input không tin cậy.
- Viết kế hoạch xử lý production và kiểm chứng bản sửa.

## 1. Stack của một thread là gì?

Mỗi thread Java có vùng stack riêng để lưu trạng thái thực thi của các method invocation. Khi method được gọi, runtime tạo một stack frame; khi method trả về hoặc ném exception, frame được tháo khỏi stack theo luồng điều khiển.

Một frame có thể chứa:

- Local variables và tham số của method.
- Operand stack phục vụ thực thi bytecode.
- Thông tin phục vụ return, exception handling và liên kết tới frame gọi.
- Dữ liệu nội bộ cần thiết cho interpreter/JIT theo implementation.

Stack không phải heap. Object thường được cấp phát trên heap hoặc vùng quản lý khác, trong khi reference tới object có thể nằm trong local variables hoặc operand stack của frame.

### Mô hình lời gọi lồng nhau

~~~text
Thread T
  |
  +-- main()
       |
       +-- handleRequest()
            |
            +-- parseDocument()
                 |
                 +-- visitNode()
                      |
                      +-- visitNode()
                           |
                           +-- visitNode()
                                |
                                +-- ...
~~~

Mỗi lời gọi chưa hoàn tất vẫn cần trạng thái để quay lại caller. Nếu lời gọi tiếp tục lồng sâu, stack sử dụng tăng.

### Stack là tài nguyên theo thread

Hai thread có stack riêng. StackOverflowError ở một thread không đồng nghĩa tất cả thread đều hết stack. Tuy nhiên, nếu nhiều thread cùng chạy một đường đệ quy sâu, nhiều request có thể gặp lỗi cùng lúc.

## 2. Stack frame được tạo và thu hồi như thế nào?

Khi method A gọi method B, runtime phải lưu đủ trạng thái để tiếp tục A sau khi B hoàn tất. B có frame mới nằm phía trên frame A trong mô hình stack.

Ví dụ:

~~~java
static int calculate(int value) {
    int next = value + 1;
    return transform(next);
}

static int transform(int value) {
    return value * 2;
}
~~~

Khi calculate gọi transform, frame của transform được tạo. Khi transform trả về, frame đó được thu hồi và calculate tiếp tục xử lý kết quả.

### Độ lớn frame không cố định

Một method có nhiều local variables, operand stack lớn hoặc cách biên dịch khác có thể có footprint frame khác method đơn giản. Interpreter frame và compiled frame cũng không nhất thiết giống nhau.

Vì vậy không thể lấy kích thước stack chia cho một frame-size cố định để suy ra chính xác recursion depth. Chỉ có thể đo thực nghiệm trong cùng môi trường và dùng kết quả như một ngưỡng quan sát, không phải cam kết portable.

### Inlining và JIT

JIT có thể inline method và thay đổi cách biểu diễn frame vật lý. Stack trace logic vẫn có thể thể hiện các method đã inline theo thông tin debug/runtime, nhưng layout vật lý và ngưỡng overflow có thể khác giữa interpreter và compiled code.

## 3. StackOverflowError là gì?

StackOverflowError là một Error thuộc nhóm VirtualMachineError trong Java. JVM ném lỗi khi một thread cần thêm stack space nhưng không thể mở rộng stack theo giới hạn runtime.

Ví dụ đơn giản:

~~~java
public class OverflowDemo {
    static void recurse() {
        recurse();
    }

    public static void main(String[] args) {
        recurse();
    }
}
~~~

Method recurse gọi chính nó mà không có điều kiện dừng. Mỗi invocation tạo thêm trạng thái lời gọi. Cuối cùng thread không thể tiếp tục thêm frame và StackOverflowError được ném.

### Vì sao không phải mọi recursion đều lỗi?

Đệ quy có điểm dừng và độ sâu hữu hạn có thể hoàn toàn hợp lệ. Ví dụ tính factorial cho input nhỏ hoặc duyệt cây có độ sâu được giới hạn. Rủi ro phụ thuộc độ sâu tối đa, kích thước frame, stack budget và đầu vào.

### StackOverflowError không phải heap exhaustion

StackOverflowError liên quan stack của thread. OutOfMemoryError có thể liên quan heap, metaspace, direct/native memory hoặc khả năng tạo thread. Một process có thể còn nhiều heap nhưng một thread vẫn hết stack.

## 4. Đệ quy trực tiếp và đệ quy gián tiếp

### Đệ quy trực tiếp

Một method gọi lại chính nó:

~~~java
static long sum(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sum(n - 1);
}
~~~

Đây là recursion có base case. Độ sâu gần tỷ lệ với n; với input rất lớn, nó có thể vượt stack limit.

### Đệ quy gián tiếp

Nhiều method tạo thành chu kỳ:

~~~java
static void parseA(Node node) {
    parseB(node);
}

static void parseB(Node node) {
    parseC(node);
}

static void parseC(Node node) {
    parseA(node);
}
~~~

Stack trace có thể lặp một nhóm method thay vì một method duy nhất.

### Recursion qua callback hoặc framework

Đệ quy có thể không hiện rõ trong source:

- Listener phát event và listener khác phát lại event ban đầu.
- Observer cập nhật model, model kích hoạt observer.
- Proxy/interceptor gọi lại cùng operation.
- Serializer gọi getter mà getter lại kích hoạt serializer.
- equals/hashCode/toString đi qua object graph có chu kỳ.
- UI hoặc reactive callback phát đồng bộ sự kiện lặp.

Trong các trường hợp này, cần đọc stack trace và hiểu đường gọi qua framework, proxy hoặc callback.

## 5. Base case và tiến triển của recursion

Một thuật toán đệ quy an toàn cần hai thuộc tính:

1. Có base case xác định khi nào dừng.
2. Mỗi bước đệ quy tiến gần base case theo một đại lượng giảm hoặc một trạng thái đã được đánh dấu.

Ví dụ:

~~~java
static int factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

Base case là n <= 1; mỗi lần gọi giảm n một đơn vị.

### Base case sai

Các lỗi phổ biến:

- Điều kiện dừng không thể đạt được.
- Nhầm dấu hoặc biên.
- Không cập nhật biến trạng thái.
- Recursive call dùng lại input cũ.
- Điều kiện dừng chỉ áp dụng một nhánh.
- Null/cycle trong dữ liệu làm thuật toán quay lại node cũ.

### Đầu vào biên

Nếu n có thể rất lớn, base case đúng vẫn không bảo đảm stack đủ sâu. Cần phân tích complexity và chọn thuật toán phù hợp với giới hạn input.

## 6. Duyệt cây và đồ thị: recursion hay chu trình?

Duyệt cây thường được viết đệ quy vì mỗi node có con và cấu trúc tự nhiên lồng nhau. Nhưng cây thực tế có thể rất sâu, ví dụ danh sách liên kết được biểu diễn như cây lệch hoặc dữ liệu lồng từ người dùng.

Đồ thị còn có chu trình. Nếu không đánh dấu node đã thăm, DFS đệ quy có thể quay lại node trước đó vô hạn.

~~~java
void visit(Node node, Set<Node> visited) {
    if (node == null || !visited.add(node)) {
        return;
    }

    for (Node child : node.children()) {
        visit(child, visited);
    }
}
~~~

### Hai loại bảo vệ khác nhau

- Cycle detection ngăn duyệt lặp lại node trong đồ thị.
- Depth limit ngăn cấu trúc quá sâu tiêu thụ quá nhiều stack.

Có visited set không có nghĩa recursion depth luôn an toàn; một đồ thị không chu trình nhưng có đường đi rất dài vẫn có thể gây StackOverflowError.

## 7. Các nguồn recursion ngoài thuật toán rõ ràng

Một số lỗi phát sinh từ code tưởng như đơn giản.

### toString đệ quy

Hai object tham chiếu lẫn nhau và toString của mỗi object in object còn lại có thể tạo chu kỳ.

### equals và hashCode

Một object graph có tham chiếu vòng có thể khiến implementation equals/hashCode tự gọi qua lại nếu không xử lý identity/cycle.

### Getter và setter

Getter gọi getter khác theo chu kỳ, hoặc setter cập nhật property làm listener gọi lại setter.

### Serialization và mapping

Mapper, serializer hoặc ORM callback có thể đi qua quan hệ hai chiều. Framework có thể hỗ trợ identity reference hoặc cycle handling; nếu cấu hình sai, call graph có thể lặp.

### Logging

Log object bằng string interpolation có thể gọi toString và kích hoạt recursion. Khi điều tra, tránh log toàn bộ object graph nếu chưa biết cấu trúc.

## 8. Đọc stack trace của StackOverflowError

Stack trace thường chứa exception type và chuỗi frame tại thời điểm lỗi. Với recursion trực tiếp, nhiều dòng cùng method thường lặp lại.

Ví dụ minh họa:

~~~text
Exception in thread "http-nio-8080-exec-7" java.lang.StackOverflowError
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    ...
~~~

### Cách đọc

1. Xác định thread phát sinh lỗi.
2. Tìm frame đầu tiên thuộc code ứng dụng.
3. Quan sát chuỗi method lặp lại.
4. Xác định line number và nhánh recursive call.
5. Kiểm tra input/state dẫn tới lần gọi đầu.
6. Tìm base case và điều kiện tiến triển.
7. Kiểm tra dữ liệu có cycle hoặc depth bất thường không.

### Stack trace bị cắt ngắn

Runtime hoặc logging pipeline có thể giới hạn độ dài stack trace. Có thể chỉ thấy một phần frame. Tùy HotSpot/JDK, option như MaxJavaStackTraceDepth có thể ảnh hưởng số frame được ghi. Kiểm tra cấu hình thực tế và tránh giả định trace luôn đầy đủ.

### Frame đầu tiên không nhất thiết là root cause

Frame đầu tiên thường là vị trí đang thực thi khi stack cạn. Nguyên nhân có thể nằm ở input, callback hoặc method trước đó đã bắt đầu chuỗi recursion. Phân tích call cycle và dữ liệu gây lỗi, không chỉ sửa dòng cuối cùng trong trace.

## 9. Phân biệt StackOverflowError với các lỗi tài nguyên khác

| Hiện tượng | Tài nguyên/điều kiện liên quan | Dấu hiệu |
|---|---|---|
| StackOverflowError | Stack của một thread | Stack trace có recursion/depth lớn |
| OutOfMemoryError: Java heap space | Java heap | Allocation thất bại, heap pressure |
| OutOfMemoryError: Metaspace | Class metadata | Class metadata không còn đủ budget |
| OutOfMemoryError: unable to create native thread | OS/native thread resource hoặc giới hạn process | Không tạo được thread mới |
| Direct buffer memory | Direct/off-heap buffer budget | DirectByteBuffer allocation thất bại |
| Native stack exhaustion | Native stack/process runtime | Có thể gây fatal error hoặc process crash tùy tình huống |

### Vì sao phân biệt quan trọng?

Tăng heap không sửa StackOverflowError. Tăng -Xss không sửa heap leak. Giảm thread count có thể giúp lỗi tạo native thread nhưng không giải quyết recursion vô hạn trong một thread.

### Kiểm tra đúng loại lỗi

Đọc exception type, message, thread name, stack trace, JVM log và OS/container limit trước khi thay đổi flags.

## 10. -Xss điều khiển điều gì?

Trong HotSpot, -Xss đặt kích thước stack cho platform thread. Cú pháp thường gặp:

~~~bash
java -Xss1m -jar application.jar
~~~

Giá trị mặc định phụ thuộc platform, JDK build và cấu hình. Không có một con số default duy nhất áp dụng cho mọi môi trường.

### Tác động khi tăng -Xss

- Một thread có thể dùng stack lớn hơn trước khi chạm giới hạn.
- Một số recursion depth hữu hạn có thể chạy được.
- Stack reservation/native memory budget cho mỗi platform thread có thể tăng.
- Với nhiều platform thread, tổng virtual address space hoặc native resource requirement có thể tăng đáng kể.

### Tác động khi giảm -Xss

- Giảm budget stack cho mỗi platform thread.
- Có thể tăng khả năng tạo nhiều thread trong một số môi trường.
- StackOverflowError có thể xảy ra ở độ sâu nhỏ hơn.
- Code/library có call depth lớn có thể lỗi sớm.

### Không có công thức depth chung

Không thể nói -Xss1m luôn cho phép một số lượng method call cố định. Frame size khác nhau và thay đổi theo runtime, method, JIT và platform. Hãy benchmark/reproduce trên đúng JDK và workload.

## 11. Reserved stack và committed memory

Stack size thường được hiểu là budget/giới hạn cho stack, nhưng cách OS và JVM reserve/commit memory phụ thuộc platform.

Với nhiều platform thread, không nên chỉ lấy số thread nhân -Xss rồi khẳng định RSS bằng kết quả đó. Phần stack có thể được reserve theo virtual address space và chỉ commit một phần; guard pages và OS accounting cũng ảnh hưởng.

### Các metric cần đối chiếu

- Thread count trong JVM.
- OS process thread count.
- Process RSS/PSS.
- Virtual memory mappings.
- Container memory current/limit.
- JVM native memory tracking nếu đã bật.
- Stack size flags và platform defaults.

### NMT không phải toàn bộ native memory

Native Memory Tracking giúp quan sát một số category của HotSpot, nhưng không bao phủ mọi third-party native allocation hoặc mọi chi tiết OS mapping. Dùng cùng OS tools.

## 12. Ước lượng tác động của stack khi có nhiều thread

Giả sử một service chạy 300 platform threads và stack size cấu hình 1 MiB. Con số 300 MiB chỉ là phép nhân ngân sách danh nghĩa, không phải dự báo RSS chính xác.

Khi đánh giá, cần tính:

- Số thread tối đa ở peak.
- Stack size thực tế theo từng loại thread.
- Native memory khác như metaspace, code cache, direct buffers và JNI.
- Heap max và live set.
- Container memory limit và headroom.
- Số thread do agent/library tạo thêm.
- Thread lifecycle và pool sizing.

### Vì sao tăng Xss có thể gây vấn đề?

Nếu mỗi request tạo thread mới, tăng stack size có thể làm resource budget tăng theo thread count. Ngay cả khi thread pool cố định, nhiều thread vẫn có thể làm memory reservation lớn hơn và giảm headroom.

### Giới hạn thread pool

Bounded thread pool và bounded queue giúp kiểm soát số thread và lượng task đang chờ. Tuy nhiên, thread pool sizing phải theo workload và dependency capacity, không chỉ dựa trên stack budget.

## 13. Platform thread và virtual thread

Platform thread thường gắn với OS thread và có native stack riêng do JVM/OS quản lý. Virtual thread là thread do JVM quản lý, được mount lên platform/carrier thread khi chạy và có thể unmount trong nhiều điểm blocking phù hợp.

### Stack của virtual thread

Virtual thread sử dụng stack representation dạng heap-managed continuation/stack chunks trong các triển khai Loom hiện đại, thay vì reserve một native stack đầy đủ cho mỗi virtual thread. Stack chunks có thể tăng/giảm theo nhu cầu và được quản lý bởi JVM.

### Điều đó có loại bỏ StackOverflowError không?

Không. Virtual thread không cần một native stack cố định lớn cho mỗi virtual thread, nhưng recursion sâu vẫn có giới hạn runtime và có thể dẫn tới StackOverflowError. Heap-backed stack chunks cũng tiêu thụ heap khi cần.

### -Xss với virtual thread

Không nên áp dụng cách tính stack per platform thread trực tiếp cho virtual thread. -Xss chủ yếu liên quan platform thread stack; virtual thread stack behavior phụ thuộc implementation/JDK. Kiểm tra tài liệu đúng JDK và thử workload thực tế.

### Chọn thread model

Virtual threads hữu ích cho workload nhiều blocking operations, nhưng không làm CPU-bound code chạy nhanh hơn và không xóa giới hạn recursion. Cần tiếp tục giới hạn concurrency tới dependency và kiểm soát input depth.

## 14. Tail recursion và kỳ vọng tối ưu của Java

Tail recursion xảy ra khi recursive call là hành động cuối cùng của method. Một số ngôn ngữ/compiler có tail-call optimization, cho phép tái sử dụng frame.

Java không bảo đảm tail-call elimination như một ngữ nghĩa ngôn ngữ. Không dựa vào giả định rằng JIT sẽ biến mọi tail recursion thành loop.

Ví dụ:

~~~java
static long sum(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sum(n - 1, acc + n);
}
~~~

Dù recursive call nằm ở vị trí cuối, không nên giả định stack không tăng. Nếu cần xử lý n rất lớn, viết loop tường minh:

~~~java
static long sumIterative(long n) {
    long result = 0;
    for (long i = n; i > 0; i--) {
        result += i;
    }
    return result;
}
~~~
## 15. Chuyển recursion sang iteration

Với thuật toán có thể mô phỏng bằng state, iteration thường tránh tiêu thụ call stack theo độ sâu dữ liệu.

### Ví dụ duyệt cây theo chiều sâu

Bản đệ quy:

~~~java
void visit(Node node) {
    if (node == null) {
        return;
    }
    process(node);
    for (Node child : node.children()) {
        visit(child);
    }
}
~~~

Bản dùng explicit stack:

~~~java
void visitIterative(Node root) {
    if (root == null) {
        return;
    }

    Deque<Node> pending = new ArrayDeque<>();
    pending.push(root);

    while (!pending.isEmpty()) {
        Node current = pending.pop();
        process(current);

        List<Node> children = current.children();
        for (int i = children.size() - 1; i >= 0; i--) {
            pending.push(children.get(i));
        }
    }
}
~~~

Đẩy children theo thứ tự ngược có thể giữ thứ tự duyệt giống recursive DFS, tùy cấu trúc children và semantics của thuật toán.

### Trade-off

Explicit stack chuyển phần trạng thái từ call stack sang heap object/collection. Nó giúp kiểm soát depth và có thể xử lý dữ liệu sâu hơn, nhưng vẫn cần giới hạn số node, memory budget và cycle detection.

## 16. Đặt giới hạn độ sâu cho input không tin cậy

Nếu service nhận JSON/XML, expression, query, template, archive hoặc cấu trúc cây từ người dùng, depth có thể bị cố tình hoặc vô tình làm rất lớn.

### Defensive parsing

- Đặt maximum nesting depth.
- Giới hạn payload size và số node.
- Giới hạn số phần tử trong collection.
- Giới hạn recursion/expansion trong parser.
- Từ chối input vượt ngưỡng bằng lỗi nghiệp vụ rõ ràng.
- Đặt timeout và resource budget phù hợp.
- Không dùng StackOverflowError làm cơ chế kiểm soát input.

### Validate trước khi xử lý sâu

Nếu định dạng cho phép, kiểm tra depth trong parser hoặc dùng parser có cấu hình giới hạn. Với dữ liệu cây/đồ thị, có thể duyệt iterative để đo depth trước khi xử lý.

### Tránh giới hạn tùy tiện

Chọn max depth theo contract dữ liệu và khả năng tài nguyên. Ghi rõ ngưỡng, metric số lần từ chối và lý do để client có thể sửa input.

## 17. Xử lý chu trình trong object graph

Object graph có thể có cycle dù cấu trúc nghiệp vụ được mô tả như cây.

Ví dụ:

~~~text
A -> B -> C
     ^    |
     |____|
~~~

Nếu recursive traversal không có visited set, node B/C có thể bị thăm lặp vô hạn.

### Identity-based visited set

Khi mục tiêu là tránh thăm cùng object instance, dùng identity semantics thay vì equals/hashCode có thể tự đệ quy hoặc coi hai object khác nhau là bằng nhau.

~~~java
Set<Node> visited =
    Collections.newSetFromMap(new IdentityHashMap<>());

void visit(Node node) {
    if (node == null || !visited.add(node)) {
        return;
    }

    process(node);
    for (Node child : node.children()) {
        visit(child);
    }
}
~~~

### Cycle detection không thay depth limit

Một đường đi dài nhưng không có cycle vẫn có thể gây stack overflow. Kết hợp visited set với explicit stack hoặc maximum depth khi dữ liệu có thể lớn.

## 18. StackOverflowError trong thread pool

Một request handler chạy trên worker thread có thể gặp StackOverflowError. Cần hiểu error được xử lý ở đâu.

### Uncaught exception

Nếu Error không được bắt, thread có thể kết thúc sau khi exception thoát ra. Executor có thể tạo worker thay thế tùy implementation và trạng thái pool.

### Bắt Error để tiếp tục là rủi ro

Stack đã cạn hoặc gần giới hạn. Handler cố log object phức tạp, tạo thêm stack trace hoặc thực hiện cleanup đệ quy có thể gặp lỗi tiếp. Không nên catch Throwable/VirtualMachineError như cách khôi phục chung.

### Xử lý ở ranh giới request

Có thể ghi nhận loại lỗi và correlation ID bằng handler phù hợp, nhưng tránh tiếp tục xử lý operation thất bại. Xem xét loại bỏ request, đánh dấu worker health và để executor/container quản lý lifecycle theo thiết kế.

### Không để một input làm sập toàn service

Giới hạn depth/payload, validate sớm, rate limit và isolation giúp lỗi một request không lan rộng.

## 19. Chẩn đoán bằng stack trace và thread dump

StackOverflowError thường có stack trace gắn với thread xảy ra lỗi. Nếu process vẫn chạy, thread dump giúp quan sát các thread khác và trạng thái hệ thống xung quanh incident.

### Lấy thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng công cụ tương đương của JDK. Cú pháp và quyền truy cập phụ thuộc môi trường.

### Cần lấy nhiều snapshot?

Nếu lỗi xảy ra nhanh rồi thread kết thúc, thread dump sau incident có thể không còn thread đó. Khi đó dùng application error log, exception telemetry hoặc JFR recording đã bật trước.

Nhiều thread dump cách nhau một khoảng có ích khi nghi ngờ recursion đang chạy liên tục, deadlock hoặc thread pool bị kẹt. Tuy nhiên, StackOverflowError có thể kết thúc thread trước snapshot tiếp theo.

### Đọc thread dump

- Xác định thread name và ID.
- Tìm stack frame lặp hoặc call chain sâu.
- Phân biệt RUNNABLE, BLOCKED, WAITING và TIMED_WAITING.
- Xem các worker khác có cùng call path không.
- Đối chiếu executor queue và request correlation ID.

## 20. Dùng JFR để tìm đường gọi và điều kiện xảy ra lỗi

Java Flight Recorder có thể cung cấp execution samples, allocation, thread activity, lock events, exception events tùy JDK và recording settings.

### Những câu hỏi JFR có thể hỗ trợ

- Method nào tiêu thụ CPU nhiều trước incident?
- Có một call path lặp lại trong execution samples không?
- Allocation tăng khi input depth tăng không?
- Thread nào bị park/block ở dependency?
- Sự kiện exception có được recording cấu hình thu không?
- Có thay đổi workload hoặc thread activity gần thời điểm lỗi không?

### Giới hạn

Execution sampling không ghi mọi method invocation. Một recursion ngắn hoặc thread chết nhanh có thể không xuất hiện trong sample. Exception events cũng phụ thuộc JDK/settings và có overhead. StackOverflowError stack trace trực tiếp thường là bằng chứng quan trọng hơn để xác định chu kỳ method.

### Kết hợp timeline

Đồng bộ timestamp giữa application log, JFR, GC log, thread dump và request trace. Ghi process uptime, deployment revision và request ID để liên kết dữ liệu.

## 21. Logging và instrumentation an toàn

Instrumentation có thể giúp tìm recursion nhưng cũng có thể làm stack sâu hơn hoặc tạo recursion mới.

### Tránh log toàn object

Gọi toString có thể kích hoạt recursion trong object graph. Log ID, type, depth, kích thước và correlation ID thay vì toàn bộ graph.

### Tránh logging trong mỗi recursive call

Logging synchronous trong mỗi frame làm tăng CPU và I/O, thay đổi timing, có thể tạo allocation lớn. Nếu cần, chỉ ghi depth theo sampling hoặc tại các ngưỡng.

### Instrument depth có kiểm soát

Có thể truyền depth counter rõ ràng:

~~~java
void visit(Node node, int depth) {
    if (depth > MAX_DEPTH) {
        throw new IllegalArgumentException("maximum nesting exceeded");
    }
    // Process node and children with depth + 1.
}
~~~

Đây là minh họa; nếu dữ liệu có cycle cần visited set riêng. Không dùng StackOverflowError làm tín hiệu bình thường cho max depth.

## 22. Tái hiện lỗi có kiểm soát

Tái hiện giúp xác định liệu lỗi phụ thuộc input, stack size, JIT hoặc runtime environment.

### Test input depth

Tạo cây/JSON có độ sâu tăng dần và tìm ngưỡng ở đúng JDK/container target. Ghi seed, input size và depth.

### Test recursion cycle

Tạo object graph có cycle để xác minh visited set hoặc cycle policy.

### Test concurrency

Chạy nhiều request sâu đồng thời để quan sát worker behavior, error rate, thread pool và memory. Không đưa test cực đoan lên production.

### So sánh stack size

Có thể thử nhiều giá trị -Xss trong môi trường cô lập để hiểu sensitivity. Không lấy ngưỡng của một máy làm giới hạn portable.

### JIT và interpreter

Nếu nghi ngờ behavior khác nhau giữa interpreted/compiled code, so sánh có kiểm soát trên đúng JDK và flags. Đây là phép điều tra chuyên sâu; không tắt JIT trong production chỉ để tránh lỗi.

## 23. Ví dụ điều tra: recursion không có base case

Một endpoint xử lý expression tree thỉnh thoảng trả 500 với StackOverflowError.

### Bằng chứng

- Stack trace lặp Node.evaluate tại cùng line.
- Input có expression lồng sâu bất thường.
- Heap và GC không cho thấy pressure đáng kể.
- Chỉ request chứa một cấu trúc nhất định gây lỗi.

### Giả thuyết

Nhánh xử lý unary expression gọi evaluate trên cùng node thay vì child, nên không tiến triển.

### Cách sửa

- Kiểm tra node identity và child reference.
- Bổ sung base case và tiến triển rõ.
- Validate depth trước khi evaluate.
- Thêm test cho input sâu và malformed input.
- Ghi metric số request bị từ chối vì depth limit.

### Xác minh

Chạy regression test, fuzz depth/shape, load test endpoint và xác nhận error rate/p99 không tăng. Theo dõi StackOverflowError count sau rollout.

## 24. Ví dụ điều tra: cây hợp lệ nhưng quá sâu

Một service import dữ liệu phân cấp. Cây có 30.000 cấp hợp lệ theo định dạng nguồn nhưng recursive traversal gây StackOverflowError.

### Vì sao tăng -Xss không phải lựa chọn đầu tiên?

- Độ sâu có thể tăng trong tương lai.
- Frame size và threshold phụ thuộc implementation.
- Tăng stack cho mọi platform thread làm tăng resource budget.
- Import có thể chạy đồng thời nhiều job.

### Cách sửa

- Dùng iterative DFS/BFS với explicit deque.
- Giới hạn số node và tổng byte input.
- Theo dõi maximum observed depth.
- Có cancellation/timeout cho job lớn.
- Test thứ tự traversal và correctness.
- Đo heap allocation của explicit stack.

### Trade-off

Explicit stack dùng heap memory để giữ pending nodes. Nó chuyển tài nguyên từ call stack sang heap và cho phép kiểm soát rõ, nhưng vẫn cần budget và giới hạn input.

## 25. Ví dụ điều tra: callback lặp qua observer

Một thao tác cập nhật trạng thái làm observer gọi lại setter, setter phát event mới và observer lại chạy.

### Bằng chứng

Stack trace luân phiên:

~~~text
Model.setState
  Observer.onChange
    Controller.refresh
      Model.setState
        Observer.onChange
          Controller.refresh
            ...
~~~

### Cách sửa

- Tách command/update khỏi notification.
- Không phát event khi giá trị không đổi.
- Đánh dấu event origin hoặc dùng guard reentrancy có scope rõ.
- Dùng queue/event loop bất đồng bộ nếu semantics cho phép.
- Thêm test cho chuỗi callback và reentrancy.

Không chỉ tăng stack size vì chu kỳ callback không có điểm dừng vẫn tiếp tục.

## 26. Có nên tăng -Xss để xử lý sự cố?

Tăng -Xss chỉ hợp lý khi đã chứng minh recursion là hữu hạn, hợp lệ, có yêu cầu độ sâu cao và stack budget hiện tại không đủ.

### Trước khi tăng

- Xác định call path và depth tối đa.
- Kiểm tra base case/cycle.
- Xác định thread model và số platform threads.
- Đo native memory/RSS/cgroup headroom.
- Thử trên cùng JDK, OS và container limit.
- Kiểm tra concurrency và peak thread count.
- Có rollback và theo dõi OOME/native thread failures.

### Khi không nên tăng

- Recursion vô hạn hoặc không tiến triển.
- Input không giới hạn hoặc có thể bị attacker điều khiển.
- Cycle chưa được xử lý.
- Thread count đã cao hoặc native memory gần limit.
- Chưa biết root cause.

### Chọn giải pháp

Nếu recursion hợp lệ nhưng sâu, cân nhắc iterative algorithm, explicit stack, depth budget hoặc parser có giới hạn. Chỉ tăng -Xss sau khi đã tính resource impact và kiểm chứng.

## 27. Các anti-pattern khi xử lý StackOverflowError

| Anti-pattern | Vì sao nguy hiểm | Hướng đúng |
|---|---|---|
| Tăng -Xss ngay lập tức | Che recursion bug, tăng native budget | Tìm call cycle và depth |
| Catch StackOverflowError rồi tiếp tục | Stack có thể vẫn cạn, cleanup có thể lỗi tiếp | Dừng operation và xử lý ở boundary |
| Chỉ tăng heap | Không giải quyết thread stack | Phân biệt loại memory |
| Giả định tail recursion được tối ưu | Java không bảo đảm tail-call elimination | Viết loop/explicit stack |
| Chỉ thêm visited set | Không xử lý đường đi sâu nhưng không có cycle | Kết hợp depth limit/iteration |
| Log toàn object graph | toString có thể recursion thêm | Log ID/type/depth |
| Dùng một ngưỡng Xss từ máy khác | Stack/frame/platform khác nhau | Đo đúng môi trường |
| Dùng test input nông | Bỏ sót depth/cycle | Boundary, fuzz và property tests |
| Bỏ qua virtual thread khác biệt | Áp dụng sai mô hình native stack | Kiểm tra JDK/thread model |
| Coi thread dump sau incident luôn có lỗi | Thread có thể đã kết thúc | Lưu exception/JFR/log từ trước |

## 28. Checklist điều tra và phòng ngừa

### Khi incident xảy ra

- [ ] Ghi exception type, message, timestamp và thread name.
- [ ] Lưu đầy đủ stack trace nếu có.
- [ ] Ghi request/correlation ID và input shape.
- [ ] Xác định JDK, OS, container và JVM flags.
- [ ] Kiểm tra thread model và thread count.
- [ ] Đối chiếu heap, RSS, native memory và container limit.
- [ ] Lấy JFR/GC/thread evidence nếu recording có sẵn.
- [ ] Không gọi forced GC hoặc tăng Xss tùy tiện.

### Khi tìm root cause

- [ ] Xác định method/call cycle lặp lại.
- [ ] Kiểm tra base case và tiến triển recursion.
- [ ] Kiểm tra graph cycle và object identity.
- [ ] Xác định input depth và payload size.
- [ ] Kiểm tra callback, observer, proxy và toString/equals/hashCode.
- [ ] Phân biệt StackOverflowError với lỗi memory/thread khác.

### Khi sửa và triển khai

- [ ] Chọn iteration/explicit stack khi cần.
- [ ] Đặt maximum depth/node/payload limits.
- [ ] Thêm cycle detection phù hợp.
- [ ] Thêm regression, boundary và fuzz tests.
- [ ] Đo lại CPU, heap, GC, latency và throughput.
- [ ] Canary và theo dõi StackOverflowError rate.
- [ ] Kiểm tra rollback và resource headroom.

## 29. Bài tập tự kiểm tra

### Bài 1: Đệ quy không dừng

Một method parse gọi lại chính nó với cùng object reference và không có base case.

**Câu hỏi:** Stack trace sẽ có dạng gì? Làm sao xác định frame đầu tiên có ý nghĩa?

**Gợi ý:** Tìm method/line lặp, kiểm tra input và tiến triển của tham số.

### Bài 2: Cây sâu nhưng không có cycle

Một cây có 20.000 cấp, mỗi node chỉ có một child và dữ liệu hợp lệ.

**Câu hỏi:** Vì sao visited set không đủ? Hãy chọn recursive hay iterative traversal và giải thích.

**Gợi ý:** Không có cycle nhưng recursion depth vẫn lớn; explicit stack chuyển state sang heap.

### Bài 3: Tăng -Xss

Service có 500 platform threads và nhóm đề xuất tăng -Xss từ 512 KiB lên 2 MiB.

**Câu hỏi:** Những resource budget nào cần đánh giá? Vì sao phép nhân thread count với Xss không phải RSS chính xác?

**Gợi ý:** Stack reservation/commit, native memory, cgroup headroom, OS mappings và thread peak.

### Bài 4: Virtual threads

Một ứng dụng dùng virtual threads và vẫn gặp StackOverflowError khi parse dữ liệu lồng sâu.

**Câu hỏi:** Vì sao virtual thread không loại bỏ lỗi này? -Xss có ý nghĩa gì trong trường hợp này?

**Gợi ý:** Stack chunks heap-managed nhưng recursion vẫn có giới hạn runtime; phân biệt platform stack và virtual stack.

### Bài 5: Observer recursion

Setter phát event đồng bộ; observer cập nhật lại cùng setter và tạo chu kỳ.

**Câu hỏi:** Nên sửa event semantics thế nào? Có thể dùng queue/event loop trong trường hợp nào?

**Gợi ý:** Tránh phát event khi không đổi state, tách command/notification và kiểm soát reentrancy.

### Bài 6: Chẩn đoán production

StackOverflowError xuất hiện một lần rồi thread kết thúc trước khi operator lấy thread dump.

**Câu hỏi:** Bạn cần chuẩn bị evidence nào trước incident để vẫn tìm được root cause?

**Gợi ý:** Exception logging, request ID, JFR recording, input metadata an toàn và thread pool metrics.

### Bài 7: Thiết kế regression test

Một parser từng lỗi với cấu trúc sâu và graph có cycle.

**Câu hỏi:** Hãy thiết kế test cho depth boundary, cycle, payload size, cancellation và concurrent requests.

**Gợi ý:** Boundary tests, property/fuzz tests, resource limits và service-level load test.

## 30. Ghi nhớ khi điều tra StackOverflowError

StackOverflowError thường cho biết một thread đã dùng hết stack budget khi tiếp tục gọi method. Đệ quy không có base case, không tiến triển, chu kỳ callback hoặc cấu trúc dữ liệu quá sâu là những nguyên nhân phổ biến. Stack trace giúp nhận diện call cycle, nhưng cần nối với input, thread, JDK, thread model và resource limits để tìm root cause.

-Xss điều khiển stack budget của platform thread trong HotSpot; giá trị mặc định và cách reserve/commit phụ thuộc môi trường. Tăng stack có thể giúp recursion hữu hạn, hợp lệ nhưng cũng tăng resource budget và không sửa recursion vô hạn. Virtual thread dùng stack chunks do JVM quản lý trên heap trong các triển khai hiện đại, nhưng recursion sâu vẫn có thể vượt giới hạn.

Ưu tiên sửa thuật toán: bảo đảm base case và tiến triển, phát hiện cycle, chuyển sang iteration/explicit stack khi dữ liệu sâu, đặt giới hạn depth/node/payload và kiểm thử input biên. Dùng stack trace, thread dump, JFR, GC log, NMT và OS metrics theo giả thuyết. Sau khi sửa, xác minh correctness, latency, throughput, CPU, heap/native memory và behavior khi tải đồng thời trước khi rollout.