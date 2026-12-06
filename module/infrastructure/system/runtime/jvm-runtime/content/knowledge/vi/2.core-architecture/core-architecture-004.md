# Vai trò bộ thu gom rác và quản lý tài nguyên tự động

JVM tự động quản lý vòng đời của phần lớn đối tượng Java trên heap. Bộ thu gom rác (Garbage Collector, GC) tìm những đối tượng không còn có thể được chương trình sử dụng và thu hồi vùng nhớ của chúng. Cơ chế này giúp lập trình viên không phải tự giải phóng từng đối tượng như trong nhiều môi trường quản lý bộ nhớ thủ công.

Tuy nhiên, **GC chỉ quản lý bộ nhớ theo mô hình của JVM**. Nó không thay thế việc đóng tệp, socket, kết nối cơ sở dữ liệu, khóa, thread pool hay những tài nguyên bên ngoài heap. Những tài nguyên này cần được giải phóng đúng thời điểm bằng các API quản lý vòng đời, thường là `try-with-resources` và `AutoCloseable`. Hiểu ranh giới này là nền tảng để tránh memory leak, resource leak và lỗi cạn kiệt tài nguyên khi ứng dụng chạy lâu.

## 1. Hai trách nhiệm khác nhau: thu hồi bộ nhớ và đóng tài nguyên

Trong một ứng dụng Java, có nhiều loại tài nguyên cùng tồn tại:

| Loại | Ví dụ | Cơ chế quản lý chính |
|---|---|---|
| Đối tượng trên Java heap | DTO, collection, object graph, mảng | GC thu hồi khi đối tượng không còn reachable theo quy tắc của JVM. |
| Metadata và bộ nhớ runtime | Metadata lớp, code cache, stack của luồng | JVM và runtime quản lý; một số vùng có cấu hình hoặc giới hạn riêng. |
| Tài nguyên hệ điều hành | File descriptor, socket, pipe, process handle | API phải đóng hoặc giải phóng rõ ràng, thường qua `close()`. |
| Tài nguyên dịch vụ bên ngoài | Kết nối DB, transaction, cursor, session | API hoặc giao thức tương ứng phải hoàn tất, commit/rollback và đóng. |
| Bộ nhớ native hoặc off-heap | Direct buffer, vùng nhớ cấp phát qua JNI hoặc Foreign Function & Memory API | Cần cơ chế giải phóng phù hợp với API sở hữu vùng nhớ; GC không bảo đảm thời điểm giải phóng. |
| Tài nguyên thực thi đồng thời | Executor, scheduler, thread, tác vụ đang chờ | Cần quản lý shutdown, hủy tác vụ, interrupt và chờ kết thúc khi phù hợp. |

Một đối tượng Java có thể là *wrapper* đại diện cho tài nguyên bên ngoài. Khi wrapper trở nên unreachable, GC có thể thu hồi phần wrapper trên heap, nhưng điều đó không có nghĩa file descriptor hoặc kết nối bên ngoài đã được đóng đúng lúc. Vì vậy, không nên dùng việc “để GC dọn” làm chiến lược đóng tài nguyên.

## 2. GC xác định đối tượng nào có thể được thu hồi như thế nào?

### 2.1 Reachability thay vì đếm số biến trỏ đến đối tượng

JVM xác định khả năng tiếp cận (reachability) của đối tượng bằng cách lần theo các tham chiếu từ những điểm bắt đầu được gọi là **GC roots**. Nếu một đối tượng vẫn có thể được truy cập từ root thông qua một chuỗi tham chiếu hợp lệ, đối tượng đó còn reachable và phải được giữ lại theo quy tắc tương ứng.

Các GC roots thường bao gồm:

- Tham chiếu trong stack frame của các luồng đang hoạt động, chẳng hạn biến cục bộ còn sống và tham số phương thức.
- Tham chiếu trong các trường `static` của lớp đã được nạp.
- Tham chiếu JNI được giữ bởi mã native, tùy loại global/local reference và vòng đời của chúng.
- Một số tham chiếu nội bộ của JVM, chẳng hạn đối tượng đang được runtime giữ để thực hiện công việc.

Sơ đồ đơn giản:

```mermaid
flowchart TD
    R[GC roots] --> A[Service đang hoạt động]
    A --> B[Request hiện tại]
    B --> C[Đối tượng dữ liệu]
    A --> D[Cache]
    D --> E[Đối tượng được cache giữ]
    X[Đối tượng tạm không còn đường tham chiếu]:::dead
    Y[Đối tượng chỉ tham chiếu vòng lặp]:::dead
    classDef dead stroke-dasharray: 4 3;
```

Đối tượng `X` và nhóm `Y` không có đường đi từ GC roots nên có thể được thu hồi. Một chu trình tham chiếu không làm đối tượng sống mãi: nếu các đối tượng chỉ tham chiếu lẫn nhau nhưng không thể đi tới từ root, GC vẫn nhận diện được chúng là unreachable.

Điều này khác với reference counting đơn giản. Với đếm tham chiếu, hai đối tượng giữ tham chiếu vòng lặp có thể duy trì bộ đếm khác 0. GC theo reachability có thể phát hiện cả nhóm đối tượng vòng lặp đó.

### 2.2 Các bước thu gom ở mức khái niệm

Một chu kỳ GC có thể được mô tả khái quát bằng các hoạt động sau:

1. Xác định các root và lần theo những tham chiếu cần giữ.
2. Đánh dấu hoặc phân loại vùng nhớ chứa đối tượng còn sống.
3. Thu hồi vùng nhớ của đối tượng không còn reachable.
4. Trong những collector có hỗ trợ, di chuyển hoặc compact đối tượng còn sống để giảm phân mảnh và tạo vùng cấp phát liên tục.

Đây là mô hình khái niệm, không phải chuỗi bước bắt buộc của mọi collector. Có collector đánh dấu và quét, collector sao chép đối tượng, collector chia heap thành vùng, collector thu gom đồng thời với ứng dụng hoặc kết hợp nhiều chiến lược. Một số công việc có thể chạy song song hoặc đồng thời; một số pha vẫn cần dừng các luồng ứng dụng trong một khoảng thời gian.

### 2.3 Đối tượng unreachable không bị thu hồi ngay lập tức

Khi đối tượng mất đường tham chiếu mạnh từ GC roots, nó trở thành ứng viên để thu hồi. GC có thể chạy sau đó theo quyết định của runtime. Java không quy định rằng bộ nhớ phải được thu hồi ngay tại câu lệnh làm tham chiếu cuối cùng biến mất.

Ví dụ:

```java
public class AllocationExample {
    public static void main(String[] args) {
        byte[] payload = new byte[10 * 1024 * 1024];
        System.out.println(payload.length);

        payload = null;
        // Mảng không còn được tham chiếu qua biến payload,
        // nhưng GC không bắt buộc phải chạy ngay tại đây.
    }
}
```

Gán `null` chỉ loại bỏ tham chiếu qua biến `payload`. Nếu một nơi khác vẫn giữ mảng, mảng vẫn reachable. Ngay cả khi mảng thật sự unreachable, thời điểm thu hồi vẫn do GC quyết định.

`System.gc()` chỉ là yêu cầu hoặc gợi ý cho runtime xem xét việc thu gom; JVM có thể bỏ qua hoặc xử lý theo cấu hình. Không nên gọi nó sau mỗi request hay sau mỗi lần tạo đối tượng với kỳ vọng bộ nhớ sẽ được giải phóng tức thì.

## 3. Các loại tham chiếu và ảnh hưởng đến reachability

Java có nhiều loại tham chiếu để biểu diễn những mức độ gắn kết khác nhau giữa chương trình và đối tượng.

| Loại tham chiếu | Ý nghĩa khái quát | Trường hợp sử dụng và giới hạn |
|---|---|---|
| Strong reference | Tham chiếu thông thường; đối tượng được giữ sống khi còn đường reachable mạnh từ root. | Loại tham chiếu mặc định trong biến, trường và collection. |
| Soft reference | Cho phép runtime thu hồi đối tượng khi cần bộ nhớ theo chính sách của VM. | Từng được dùng cho cache nhạy với bộ nhớ, nhưng thời điểm xóa không dự đoán được; không nên thay thế cache có giới hạn rõ ràng. |
| Weak reference | Không giữ đối tượng sống trước GC chỉ vì có tham chiếu yếu. | Hữu ích trong một số registry, map hoặc cấu trúc gắn với vòng đời đối tượng; cần xử lý việc entry biến mất. |
| Phantom reference | Cho phép theo dõi đối tượng sau khi nó không còn được truy cập bình thường và đã qua các điều kiện tham chiếu liên quan. | Dùng cùng `ReferenceQueue` cho một số quy trình cleanup nâng cao; không thể lấy lại referent bằng `get()`. |

Ví dụ về weak reference:

```java
import java.lang.ref.WeakReference;

public class WeakReferenceExample {
    public static void main(String[] args) {
        Object value = new Object();
        WeakReference<Object> weak = new WeakReference<>(value);

        System.out.println(weak.get() != null); // true khi value còn được giữ mạnh
        value = null;

        // Sau khi không còn strong reference, weak.get() có thể trở thành null
        // sau một chu kỳ GC; không có bảo đảm thời điểm chính xác.
    }
}
```

Các loại tham chiếu này không phải công cụ thay thế cho việc đóng tài nguyên. Một weak reference tới wrapper của socket không tự đóng socket khi referent bị thu hồi. Cần dùng API quản lý tài nguyên để thực hiện `close()`.

## 4. GC giúp tránh lỗi gì và không giải quyết được vấn đề nào?

GC giảm gánh nặng quản lý bộ nhớ thủ công. Lập trình viên không phải tự giải phóng từng object và tránh được nhiều lỗi như giải phóng object quá sớm hoặc truy cập vùng nhớ đã giải phóng theo cách thường gặp trong môi trường quản lý thủ công.

GC không thể ngăn mọi dạng rò rỉ bộ nhớ. Nếu ứng dụng vẫn giữ tham chiếu tới dữ liệu không còn cần thiết, đối tượng vẫn reachable và GC phải giữ nó lại. Đây là một nguyên nhân phổ biến của memory leak trong Java.

Ví dụ cache không giới hạn:

```java
import java.util.HashMap;
import java.util.Map;

public class UnboundedCache {
    private static final Map<String, byte[]> CACHE = new HashMap<>();

    public static void put(String key, byte[] value) {
        CACHE.put(key, value);
    }
}
```

Vì `CACHE` là trường `static`, map và các giá trị được giữ reachable từ root. Nếu ứng dụng thêm dữ liệu liên tục mà không có chính sách giới hạn hoặc loại bỏ, heap có thể tăng đến khi gặp `OutOfMemoryError`, dù GC hoạt động đúng.

Một số nguyên nhân giữ object ngoài ý muốn:

- Collection hoặc cache không có giới hạn kích thước, thời gian sống hoặc chính sách eviction.
- Listener, callback hoặc observer không được hủy đăng ký sau khi thành phần sử dụng đã kết thúc.
- Thread-local giữ dữ liệu lớn trên các worker thread tồn tại lâu.
- Task queue tích lũy các tác vụ hoặc payload mà tốc độ xử lý không theo kịp tốc độ gửi vào.
- Class loader hoặc static registry giữ tham chiếu tới lớp và đối tượng của ứng dụng đã được triển khai lại.

Vì vậy, khi thấy heap tăng liên tục, cần tìm đường tham chiếu giữ object thay vì chỉ đổi GC hoặc tăng `-Xmx`.

## 5. Tại sao GC không thể thay thế quản lý tài nguyên xác định?

Tài nguyên bên ngoài heap có thể khan hiếm dù heap vẫn còn nhiều chỗ trống. Hệ điều hành có giới hạn file descriptor, socket, process handle; database có giới hạn connection; dịch vụ từ xa có giới hạn session hoặc transaction. Nếu ứng dụng chờ GC mới đóng wrapper, số tài nguyên đang mở có thể tăng vượt giới hạn.

Ví dụ một luồng đọc file:

```java
import java.io.BufferedReader;
import java.io.FileReader;

public class FileExample {
    public static void main(String[] args) throws Exception {
        BufferedReader reader = new BufferedReader(new FileReader("input.txt"));
        System.out.println(reader.readLine());
        // Nếu không gọi close(), file handle có thể tiếp tục mở
        // dù biến reader không còn được sử dụng.
    }
}
```

Đối tượng `reader` có thể trở thành unreachable sau khi phương thức kết thúc, nhưng không có cam kết rằng GC sẽ chạy ngay hoặc rằng việc thu hồi wrapper sẽ đóng file ngay. Nếu chương trình mở file theo vòng lặp, nó có thể gặp lỗi cạn file descriptor trước khi GC thu hồi các wrapper.

Tương tự, một JDBC connection bị bỏ quên có thể chiếm slot trong connection pool hoặc giữ transaction và lock. Việc wrapper không còn được tham chiếu không phải là cách kết thúc transaction hay trả connection về pool.

Nguyên tắc là: **đóng tài nguyên ngay tại nơi xác định được thời điểm sở hữu kết thúc**. GC tiếp tục quản lý bộ nhớ của wrapper và các object Java liên quan.

## 6. `AutoCloseable` và `try-with-resources`

### 6.1 Hợp đồng `AutoCloseable`

`AutoCloseable` là interface chuẩn của Java cho đối tượng có thể đóng. Nó định nghĩa phương thức `close()`:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

Nhiều API như stream, reader/writer, channel, socket và các loại tài nguyên JDBC triển khai `AutoCloseable` trực tiếp hoặc thông qua interface liên quan. Người dùng cũng có thể triển khai interface này cho wrapper tài nguyên của mình.

Phương thức `close()` nên giải phóng tài nguyên mà đối tượng sở hữu, xử lý trạng thái đã đóng một cách nhất quán và tránh giải phóng lặp gây lỗi. `AutoCloseable` không tự ép mọi triển khai phải idempotent, vì vậy hợp đồng của từng lớp cần được đọc rõ.

### 6.2 Cú pháp `try-with-resources`

`try-with-resources` tự gọi `close()` cho các tài nguyên khai báo trong phần đầu `try`, kể cả khi thân khối ném exception hoặc kết thúc sớm:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadConfig {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("application.properties");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
```

Khi rời khối `try`, `reader.close()` được gọi tự động. Đây là cách ưu tiên cho phần lớn tài nguyên có vòng đời đóng rõ ràng.

Có thể khai báo nhiều tài nguyên trong cùng một câu lệnh:

```java
try (var input = Files.newInputStream(Path.of("input.bin"));
     var output = Files.newOutputStream(Path.of("copy.bin"))) {
    input.transferTo(output);
}
```

Các tài nguyên được đóng theo thứ tự ngược với thứ tự khai báo: `output` đóng trước, sau đó `input`. Điều này phù hợp khi tài nguyên sau phụ thuộc vào tài nguyên được tạo trước.

Từ Java 9, có thể dùng biến tài nguyên đã được khai báo trước nếu biến đó là `final` hoặc effectively final:

```java
var reader = Files.newBufferedReader(Path.of("input.txt"));
try (reader) {
    System.out.println(reader.readLine());
}
```

### 6.3 Exception trong quá trình đóng tài nguyên

Thân khối `try` có thể ném exception và `close()` cũng có thể ném exception. `try-with-resources` giữ exception từ thân khối làm exception chính, còn exception phát sinh khi đóng tài nguyên được lưu dưới dạng *suppressed exception* nếu có exception chính.

Có thể xem các exception bị suppress bằng `getSuppressed()`:

```java
try (var resource = openResource()) {
    use(resource);
} catch (Exception primary) {
    System.err.println("Primary failure: " + primary);

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Close failure: " + suppressed);
    }
}
```

Điều này giúp giữ lại cả lỗi xử lý chính lẫn lỗi dọn dẹp. Khi điều tra, không nên bỏ qua suppressed exception vì nó có thể cho biết tài nguyên không được đóng hoàn chỉnh.

## 7. Tự triển khai một wrapper tài nguyên

Ví dụ sau minh họa một lớp quản lý tài nguyên có thể đóng. Trong ứng dụng thực tế, phần cấp phát và giải phóng native resource cần gọi API native tương ứng; ví dụ chỉ tập trung vào cấu trúc vòng đời:

```java
public final class ManagedResource implements AutoCloseable {
    private boolean closed;

    public void use() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
        System.out.println("using resource");
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }

        // Giải phóng tài nguyên thực tế tại đây.
        closed = true;
        System.out.println("resource released");
    }
}
```

Sử dụng:

```java
public class ResourceUsage {
    public static void main(String[] args) {
        try (ManagedResource resource = new ManagedResource()) {
            resource.use();
        }
        // close() đã được gọi khi rời khối try.
    }
}
```

Trong thiết kế thật, cần xác định rõ ai sở hữu tài nguyên, ai có quyền đóng và liệu `close()` có thể được gọi đồng thời từ nhiều luồng hay không. Nếu có nhiều wrapper cùng tham chiếu một tài nguyên, cần một quy tắc ownership rõ ràng để tránh đóng quá sớm hoặc giải phóng hai lần.

## 8. Quản lý thread pool và tác vụ nền

GC không kết thúc thread pool chỉ vì một biến tham chiếu tới executor không còn được dùng. Worker thread có thể vẫn sống, chờ tác vụ mới và giữ tài nguyên. Với `ExecutorService`, cần yêu cầu shutdown và xử lý thời gian chờ phù hợp.

Ví dụ tương thích với các JDK phổ biến:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycle {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            executor.submit(() -> System.out.println("background work"));
        } finally {
            executor.shutdown();

            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();

                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor did not terminate");
                    }
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

`shutdown()` ngừng nhận tác vụ mới và cho phép tác vụ đã gửi hoàn thành. `shutdownNow()` yêu cầu dừng bằng cách interrupt các worker đang chạy và trả về các tác vụ chưa bắt đầu; nó không thể cưỡng ép một tác vụ bỏ qua interrupt phải kết thúc. Vì vậy, tác vụ cần phản hồi interrupt và có giới hạn thời gian cho I/O hoặc chờ khóa.

Nếu `awaitTermination()` bị interrupt, ứng dụng cần quyết định chính sách dừng và thường khôi phục trạng thái interrupt sau khi xử lý phù hợp. Không nên nuốt `InterruptedException` rồi tiếp tục chạy như thể không có yêu cầu hủy.

Với thread do ứng dụng tự tạo, cần có cơ chế báo dừng, gọi `interrupt()` khi phù hợp và `join()` để chờ kết thúc. Luồng đang chạy có thể giữ tham chiếu tới nhiều object, vì vậy một worker không dừng cũng có thể làm dữ liệu tiếp tục reachable.

## 9. Tài nguyên native, direct buffer và Cleaner

Một số API cấp phát bộ nhớ ngoài heap để phục vụ I/O hoặc tương tác native. Ví dụ, `ByteBuffer.allocateDirect()` tạo direct buffer có thể sử dụng bộ nhớ native. Bộ nhớ này không được phản ánh đầy đủ trong số liệu heap thông thường.

```java
import java.nio.ByteBuffer;

public class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
        buffer.putInt(42);
        buffer.flip();
        System.out.println(buffer.getInt());

        // Không có phương thức close() công khai trên ByteBuffer.
        // Không nên giả định bộ nhớ native được thu hồi ngay khi biến hết scope.
    }
}
```

Direct buffer có vòng đời gắn với cơ chế quản lý nội bộ của runtime và có thể chịu giới hạn bộ nhớ direct riêng. Tạo nhiều buffer lớn hoặc giữ tham chiếu lâu có thể gây lỗi như `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`, ngay cả khi Java heap chưa đầy.

Với vùng nhớ native được cấp phát qua API có quyền sở hữu rõ ràng, hãy dùng cơ chế giải phóng tương ứng và giới hạn scope sử dụng. Foreign Function & Memory API trong các JDK hiện đại cung cấp mô hình `MemorySegment` và `Arena` để quản lý vòng đời một số vùng nhớ native theo scope; API và mức hỗ trợ cần đối chiếu phiên bản JDK triển khai.

`Cleaner` và phantom reference có thể hỗ trợ cleanup dự phòng khi đối tượng không còn reachable. Tuy nhiên, cleanup có thể diễn ra trễ, chạy trên luồng dọn dẹp và có thể không hoàn tất trước khi tiến trình bị dừng đột ngột. Do đó, Cleaner không thay thế lời gọi đóng hoặc giải phóng tường minh ở đường chạy bình thường.

Không nên dựa vào `finalize()`. Finalization đã bị deprecated for removal từ JDK 18 vì thời điểm chạy không xác định, tác động khó kiểm soát tới hiệu năng và rủi ro bảo mật/vòng đời. Hãy ưu tiên `try-with-resources`, `AutoCloseable`, Cleaner như cơ chế dự phòng có kiểm soát hoặc API quản lý scope thích hợp.

## 10. Nhận diện memory leak và resource leak

Hai lỗi này có thể xuất hiện cùng nhau nhưng biểu hiện và cách điều tra khác nhau:

| Dấu hiệu | Memory leak | Resource leak |
|---|---|---|
| Bản chất | Object không còn cần thiết nhưng vẫn reachable. | Tài nguyên bên ngoài không được đóng hoặc giải phóng đúng hạn. |
| Biểu hiện | Heap occupancy tăng, GC chạy thường xuyên, có thể `OutOfMemoryError: Java heap space`. | `Too many open files`, cạn connection pool, không mở được socket, transaction/lock tồn tại quá lâu. |
| Bằng chứng hữu ích | Heap dump, histogram lớp, dominator tree, đường tham chiếu tới GC root. | Số file descriptor/socket/connection, thread dump, log đóng/mở, metric pool và trace. |
| Hướng sửa | Loại bỏ tham chiếu thừa, giới hạn cache/queue, hủy listener, sửa vòng đời object. | Đóng tài nguyên xác định, dùng `try-with-resources`, hoàn tất transaction, shutdown executor. |

Một ứng dụng có thể có heap ổn định nhưng liên tục mở file mà không đóng, dẫn đến resource leak. Ngược lại, ứng dụng có thể đóng mọi file đúng cách nhưng vẫn giữ hàng triệu object trong cache, dẫn đến memory leak.

## 11. Quan sát GC và tài nguyên trong runtime

### 11.1 GC log

Trên HotSpot dùng unified logging, có thể bật GC log từ lúc khởi động:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

GC log giúp quan sát thời điểm thu gom, loại sự kiện, dung lượng heap trước/sau và thời gian các pha GC. Cú pháp unified logging này là đặc điểm của HotSpot/OpenJDK; runtime khác có thể dùng tùy chọn và định dạng log khác.

Khi đọc log, cần đặt các sự kiện trong bối cảnh tải ứng dụng. Một lần GC không đồng nghĩa có memory leak. Cần theo dõi xu hướng heap sau GC, tần suất và thời gian pause, allocation rate, kích thước live set và giới hạn heap.

### 11.2 Heap dump và histogram

Với HotSpot, `jcmd` có thể cung cấp thông tin heap và tạo heap dump:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Histogram cho thấy lớp nào có nhiều instance hoặc chiếm nhiều byte. Heap dump cho phép phân tích dominator, retained size và đường tham chiếu tới GC roots. Đây là dữ liệu nhạy cảm vì có thể chứa token, thông tin người dùng hoặc dữ liệu nghiệp vụ trong heap; cần lưu trữ và chia sẻ theo chính sách bảo vệ dữ liệu của hệ thống.

### 11.3 Thread dump và Java Flight Recorder

Thread dump giúp phát hiện worker còn sống, thread pool không shutdown, luồng bị block hoặc chờ tài nguyên. Với HotSpot có thể dùng:

```bash
jcmd <pid> Thread.print
```

Java Flight Recorder (JFR) có thể ghi nhận sự kiện allocation, GC, thread scheduling, lock contention và I/O tùy cấu hình recording. Trên JDK hỗ trợ JFR, có thể bắt đầu recording bằng `jcmd`:

```bash
jcmd <pid> JFR.start name=runtime-diagnostics settings=profile duration=60s filename=runtime.jfr
```

Sau khi recording hoàn tất, mở file bằng Java Mission Control hoặc công cụ hỗ trợ JFR để đối chiếu allocation, GC pause, hoạt động luồng và các điểm nghẽn. Tùy runtime, phiên bản JDK và quyền attach, lệnh hoặc tập sự kiện được hỗ trợ có thể khác nhau.

### 11.4 Chẩn đoán native memory trên HotSpot

Khi heap không tăng nhưng RSS hoặc bộ nhớ tiến trình tăng, cần kiểm tra bộ nhớ native. HotSpot có Native Memory Tracking (NMT), cần bật lúc khởi động:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Sau đó có thể truy vấn:

```bash
jcmd <pid> VM.native_memory summary
```

NMT có overhead và chỉ theo dõi những vùng mà HotSpot quản lý được; nó không nhất thiết ghi nhận mọi allocation do thư viện native bên thứ ba tự thực hiện. Đây là công cụ đặc thù HotSpot, không phải yêu cầu của JVMS.

## 12. Quy trình xử lý khi ứng dụng cạn tài nguyên

Khi nhận cảnh báo memory hoặc resource exhaustion, nên phân loại trước khi thay đổi cấu hình:

1. **Xác định loại tài nguyên:** heap, metaspace, direct/native memory, stack, file descriptor, socket hay connection pool.
2. **Ghi nhận xu hướng:** bộ nhớ sau GC có tăng dần không? số kết nối/file mở có giảm sau mỗi request không? thread pool có số worker tăng bất thường không?
3. **Thu thập bằng chứng:** GC log, heap dump, thread dump, JFR và metric của hệ điều hành hoặc pool tương ứng.
4. **Tìm chủ sở hữu:** xác định component tạo tài nguyên, component chịu trách nhiệm đóng và đường thoát khi exception/cancel/timeout.
5. **Sửa vòng đời:** dùng `try-with-resources`, giới hạn cache/queue, trả connection về pool, shutdown executor hoặc giải phóng native allocation.
6. **Kiểm tra lại dưới tải:** theo dõi số lượng tài nguyên qua nhiều chu kỳ request và cả đường lỗi, timeout, retry, shutdown.

Tăng `-Xmx` chỉ có ý nghĩa nếu giới hạn heap hiện tại thực sự quá thấp so với live set hợp lệ và container/máy chủ còn đủ ngân sách cho native memory, stack và các vùng khác. Nếu nguyên nhân là tài nguyên không đóng hoặc object bị giữ tham chiếu ngoài ý muốn, tăng giới hạn thường chỉ trì hoãn lỗi.

## 13. Những nguyên tắc cần ghi nhớ

- GC quản lý bộ nhớ đối tượng theo reachability từ GC roots; nó không đếm biến và cũng thu gom được nhóm đối tượng chỉ tham chiếu vòng lặp nhưng không còn đường tới root.
- Đối tượng unreachable trở thành ứng viên thu hồi; thời điểm GC chạy và thời điểm bộ nhớ được tái sử dụng không được bảo đảm ngay lập tức.
- GC không đóng file, socket, JDBC connection, transaction, executor hoặc mọi vùng nhớ native một cách xác định.
- Dùng `AutoCloseable` và `try-with-resources` để đóng tài nguyên ngay khi scope sở hữu kết thúc; hiểu thứ tự đóng và suppressed exception.
- Quản lý thread pool, thread, task và native memory theo vòng đời riêng; Cleaner chỉ nên là cơ chế dự phòng, không phải đường cleanup chính.
- Memory leak là object không cần nhưng còn reachable; resource leak là tài nguyên bên ngoài không được giải phóng. Hai loại cần bằng chứng và cách sửa khác nhau.
- Kết hợp GC log, heap dump, thread dump, JFR và metric hệ điều hành để xác định chính xác loại tài nguyên đang cạn.
