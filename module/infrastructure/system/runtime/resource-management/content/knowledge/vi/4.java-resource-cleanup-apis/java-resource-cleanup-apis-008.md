# Giới hạn của garbage collection đối với tài nguyên bên ngoài heap

## 1. Garbage collection giải quyết vấn đề gì?

Garbage collection (GC) quản lý bộ nhớ heap của JVM. GC xác định những đối tượng Java còn có thể truy cập từ các GC root, giữ lại các đối tượng còn sống và thu hồi vùng nhớ của những đối tượng không còn reachable theo thuật toán của collector. Cơ chế này giúp ứng dụng không phải tự giải phóng từng object trên heap.

Tuy nhiên, một đối tượng Java có thể chỉ là **tay cầm (handle hoặc wrapper)** đại diện cho tài nguyên do hệ điều hành, database, thư viện native hoặc một runtime khác quản lý. Ví dụ:

- `FileInputStream` đại diện cho một file descriptor do hệ điều hành cấp.
- `Socket` đại diện cho socket và trạng thái kết nối mạng.
- `Connection` đại diện cho một connection được mượn từ connection pool hoặc được driver quản lý.
- `DirectByteBuffer` là object Java trên heap nhưng vùng dữ liệu chính có thể nằm ngoài heap.
- Một object JNI có thể giữ con trỏ tới vùng nhớ native được cấp phát bằng `malloc` hoặc API của thư viện C/C++.

Khi wrapper không còn reachable, GC có thể thu hồi phần bộ nhớ heap của wrapper. Điều đó không đồng nghĩa tài nguyên bên ngoài heap được đóng hoặc trả lại đúng thời điểm. Tài nguyên bên ngoài có giới hạn riêng: file descriptor, socket, connection, native allocation và bộ nhớ container đều có thể cạn trước khi heap gặp áp lực.

Trong module `RUNTIME_RESOURCE_MANAGEMENT`, cần xem GC là một phần của quản lý bộ nhớ Java, còn vòng đời tài nguyên bên ngoài phải được kiểm soát bằng API cleanup có chủ đích. GC có thể hỗ trợ thu hồi dự phòng ở một số API, nhưng không phải đồng hồ xác định thời điểm đóng tài nguyên.

## 2. Heap object và tài nguyên bên ngoài heap

| Loại | Được quản lý bởi | Ví dụ | Cách kết thúc vòng đời chính |
|---|---|---|---|
| Object trên heap | JVM/GC | DTO, collection, object nghiệp vụ | Bỏ các tham chiếu không còn cần; GC thu hồi khi unreachable |
| File descriptor | Hệ điều hành và API Java | File, pipe, socket | Gọi `close()` |
| Network socket | Hệ điều hành, network stack và API Java | TCP connection | Đóng socket/stream hoặc trả connection theo hợp đồng |
| Database connection | JDBC driver và connection pool | `Connection` | Gọi `Connection.close()` để trả về pool hoặc đóng theo hợp đồng driver |
| Native memory | Thư viện native/JVM | JNI allocation, native struct | Gọi hàm giải phóng tương ứng hoặc đóng scope quản lý |
| Direct buffer | JVM và cơ chế quản lý direct buffer | `ByteBuffer.allocateDirect()` | Giải phóng theo cơ chế của API/runtime; không dựa vào thời điểm GC |
| Thread và executor | JVM và ứng dụng | Worker thread, scheduler | Ngừng nhận việc, shutdown, chờ kết thúc và giải phóng tài nguyên liên quan |

Một wrapper trên heap có thể trở thành unreachable trong khi tài nguyên mà nó đại diện vẫn đang mở. Ngược lại, một object vẫn reachable có thể không còn cần tài nguyên nhưng vẫn giữ file, socket hoặc connection. Vì thế, reachability không diễn tả đầy đủ trạng thái sử dụng tài nguyên bên ngoài.

Ví dụ, một cache giữ `Socket` trong map vô thời hạn. Socket vẫn reachable nên GC không có lý do thu hồi wrapper. Nếu ứng dụng xóa entry nhưng quên đóng socket, wrapper có thể trở thành unreachable; việc GC thu hồi wrapper vẫn không bảo đảm socket được đóng ngay lập tức. Cả hai trường hợp đều cần quy tắc ownership và cleanup rõ ràng.

## 3. Vì sao không thể dựa vào GC để đóng tài nguyên đúng lúc?

### 3.1. GC hoạt động theo reachability và chính sách bộ nhớ

GC không theo dõi ý nghĩa nghiệp vụ như “request đã hoàn tất”, “file đã đọc xong” hoặc “kết nối không còn cần”. Nó chỉ quan sát đồ thị tham chiếu và trạng thái bộ nhớ theo collector. Một tài nguyên có thể không còn hữu ích nhưng wrapper vẫn được giữ bởi collection, static field, callback, listener, thread local hoặc một stack frame.

Ngay cả khi wrapper đã unreachable, thời điểm GC chạy không được xác định bởi thời điểm ứng dụng hoàn thành công việc. JVM có thể chưa cần thu hồi heap, đang ở giữa chu kỳ thu gom hoặc bị giới hạn bởi ngân sách CPU. Do đó, thời gian từ lúc wrapper unreachable đến lúc cơ chế cleanup phụ trợ được thực thi có thể kéo dài và không có deadline ứng dụng đáng tin cậy.

### 3.2. Áp lực heap và áp lực tài nguyên ngoài heap khác nhau

Một tiến trình có thể còn nhiều heap trống nhưng đã hết file descriptor hoặc socket. Nó cũng có thể gặp áp lực native memory dù heap chưa đầy. Nếu chỉ nhìn `Heap Used` hoặc số lần GC, người vận hành có thể bỏ sót nguyên nhân khiến thao tác mở file, tạo direct buffer hoặc mượn connection thất bại.

Ví dụ, ứng dụng liên tục mở file nhưng bỏ quên `close()`. Mỗi wrapper Java có thể nhỏ và được GC thu hồi sau đó, nhưng file descriptor đã mở vẫn bị giữ cho đến khi hệ điều hành hoặc cơ chế cleanup cụ thể đóng nó. Khi số descriptor chạm giới hạn, thao tác mở file hoặc socket mới có thể thất bại dù heap vẫn bình thường.

### 3.3. Cleanup trì hoãn làm tăng mức sử dụng đỉnh

Giả sử ứng dụng tạo 500 native buffer mỗi giây, mỗi buffer 1 MiB, và wrapper chỉ được thu hồi sau một khoảng thời gian không dự đoán được. Lượng native memory đang giữ có thể tăng nhanh trong thời gian chờ cleanup. GC có thể cuối cùng phát hiện wrapper không còn reachable, nhưng sự kiện đó đến sau khi ứng dụng đã chịu áp lực bộ nhớ.

Tương tự, connection bị giữ lâu có thể làm pool hết kết nối rảnh. Chờ GC xử lý wrapper không thể thay thế việc trả connection ngay khi thao tác database hoàn tất.

### 3.4. Không có bảo đảm thời điểm hoặc thứ tự cleanup

GC không cung cấp một lịch đóng file, socket, connection hoặc native allocation theo thứ tự phụ thuộc của ứng dụng. Các đối tượng có thể được thu gom ở những chu kỳ khác nhau. Nếu tài nguyên B cần tài nguyên A còn hoạt động để giải phóng đúng cách, ứng dụng không nên giao thứ tự kết thúc cho GC.

Kết luận vận hành: **GC thu hồi bộ nhớ heap khi đối tượng không còn reachable; ứng dụng phải chủ động kết thúc vòng đời tài nguyên bên ngoài heap.**

## 4. Dùng API đóng tường minh: `AutoCloseable` và `try-with-resources`

Java cung cấp `AutoCloseable` cho những đối tượng có thao tác kết thúc vòng đời. `Closeable` mở rộng `AutoCloseable` và thường dùng cho I/O. Cú pháp `try-with-resources` gọi `close()` khi rời khỏi phạm vi, kể cả khi thân khối lệnh kết thúc do exception hoặc `return`.

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public String readFirstLine(Path path) throws Exception {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

Trong ví dụ, `reader` sở hữu stream được tạo bởi `Files.newBufferedReader`. Khi thoát khỏi khối `try`, Java gọi `reader.close()`, từ đó đóng các lớp stream bên dưới theo hợp đồng của chúng. Người gọi không cần chờ GC để file được giải phóng.

### 4.1. Đóng nhiều tài nguyên theo thứ tự

Khi khai báo nhiều resource trong một câu lệnh `try`, Java đóng chúng theo thứ tự ngược với thứ tự khai báo:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
// output đóng trước, sau đó input.
```

Nếu thân khối lệnh ném exception và một hoặc nhiều thao tác `close()` cũng thất bại, exception từ thân khối lệnh vẫn là lỗi chính; lỗi đóng được lưu dưới dạng suppressed exception. Cơ chế này giúp không mất nguyên nhân ban đầu và vẫn giữ thông tin lỗi cleanup.

### 4.2. Dùng `finally` khi không thể dùng try-with-resources

Với API cũ hoặc một loại tài nguyên không triển khai `AutoCloseable`, đặt thao tác giải phóng trong `finally`:

```java
LegacyHandle handle = legacyApi.open();
try {
    legacyApi.process(handle);
} finally {
    legacyApi.release(handle);
}
```

Đảm bảo thao tác giải phóng không bị bỏ qua khi có exception hoặc đường đi sớm. Nếu `release()` cũng có thể ném lỗi, cần quyết định cách bảo toàn exception chính và lỗi cleanup. Với tài nguyên mới, ưu tiên tạo abstraction triển khai `AutoCloseable` để caller có thể dùng `try-with-resources`.

## 5. Áp dụng cho file, socket và database connection

### 5.1. File và stream

Các API trong `java.nio.file.Files` trả về stream hoặc channel cần được đóng khi hoàn tất. Ví dụ:

```java
try (var lines = Files.lines(Path.of("application.log"))) {
    long errors = lines.filter(line -> line.contains("ERROR")).count();
    System.out.println(errors);
}
```

`Files.lines()` có thể giữ file handle trong suốt quá trình stream được sử dụng. Phải đóng stream kể cả khi pipeline kết thúc do exception. Việc bỏ stream cho GC xử lý có thể khiến descriptor tồn tại lâu hơn cần thiết.

### 5.2. Socket

Socket đại diện cho tài nguyên hệ điều hành và trạng thái kết nối. Khi hoàn tất giao tiếp, đóng socket hoặc các stream theo hợp đồng của API:

```java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

try (Socket socket = new Socket(host, port)) {
    var input = socket.getInputStream();
    var output = socket.getOutputStream();
    output.write("PING\n".getBytes(StandardCharsets.UTF_8));
    output.flush();
    int response = input.read();
}
```

Trong code thực tế, cần xác định rõ timeout kết nối và timeout đọc, xử lý protocol framing, và phân biệt đóng một stream với đóng toàn bộ socket. Nếu socket thuộc một pool hoặc một client dùng chung, component chỉ mượn socket phải tuân theo hợp đồng trả lại hoặc release của pool, không tự ý đóng tài nguyên do component khác sở hữu.

### 5.3. JDBC connection và connection pool

Với JDBC, `Connection.close()` thường trả connection handle về pool để tái sử dụng. Nó không nhất thiết đóng kết nối TCP vật lý. Điều quan trọng là gọi `close()` ngay khi transaction hoặc thao tác cần connection hoàn tất:

```java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
         "SELECT id, email FROM account WHERE id = ?")) {

    statement.setLong(1, accountId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("email");
        }
    }
}
```

Giữ connection trong lúc gọi dịch vụ HTTP, chờ người dùng hoặc thực hiện công việc CPU dài làm tăng connection hold time và giảm số request mà pool có thể phục vụ. GC không thể biết lúc nào transaction đã hoàn tất để trả connection về pool.

### 5.4. Executor và thread

Thread và executor có vòng đời riêng. Với các phiên bản Java có `ExecutorService` hỗ trợ `AutoCloseable`, có thể dùng try-with-resources theo semantics của phiên bản đó. Với các phiên bản khác, cần gọi `shutdown()`, chờ kết thúc bằng `awaitTermination()` và dùng `shutdownNow()` theo chính sách nếu hết deadline. Không dựa vào GC để dừng worker thread hoặc tác vụ nền.

## 6. Direct buffer và native memory

`ByteBuffer.allocateDirect()` cấp phát vùng dữ liệu ngoài heap để hỗ trợ I/O với ít bước sao chép hơn trong một số tình huống. Bản thân `DirectByteBuffer` vẫn là object Java trên heap. Khi wrapper không còn reachable, JVM có cơ chế cleanup nội bộ để giải phóng vùng native tương ứng, nhưng thời điểm cleanup gắn với quá trình thu gom và không phải hợp đồng giải phóng tức thời của ứng dụng.

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024 * 1024);
// Sử dụng buffer cho I/O...
buffer = null;
// Gán null không đồng nghĩa native memory được giải phóng ngay.
```

Không dùng `buffer = null`, gọi `System.gc()` hoặc tạo áp lực heap như một cách giải phóng direct memory có deadline. Cần quản lý số lượng buffer đang hoạt động, giới hạn kích thước, tái sử dụng buffer có kiểm soát và theo dõi bộ nhớ direct/native.

### 6.1. Giới hạn cấu hình không thay thế cleanup

JVM có các giới hạn liên quan đến direct buffer, ví dụ `-XX:MaxDirectMemorySize` trong những môi trường hỗ trợ. Giới hạn này có thể giúp kiểm soát dung lượng direct buffer mà JVM quản lý, nhưng không phải giới hạn tổng cho mọi native allocation của JNI, thư viện bên thứ ba, thread stack hoặc memory mapping. Cần kiểm tra tài liệu đúng phiên bản JVM đang chạy và đối chiếu với memory limit của container.

### 6.2. Native allocation qua JNI

Nếu native code cấp phát bằng `malloc`, `new` hoặc API của thư viện C/C++, phần native đó phải được giải phóng bằng hàm tương ứng như `free`, `delete` hoặc API release do thư viện công bố. GC không tự hiểu con trỏ native và không thể thay thế hợp đồng ownership của thư viện.

Một wrapper Java có thể cung cấp `close()` để gọi hàm native release. Wrapper cần giữ địa chỉ hoặc handle hợp lệ, ngăn giải phóng lặp, chặn truy cập sau close và phối hợp các luồng đang sử dụng native resource. Khi native allocation thất bại hoặc release ném lỗi qua JNI, cần xử lý trạng thái theo hợp đồng của thư viện.

## 7. Foreign Function & Memory API và Arena

Với các ứng dụng dùng Foreign Function & Memory API đã được hoàn thiện trong JDK 22, `Arena` cung cấp scope quản lý vòng đời cho các `MemorySegment`. Khi đóng arena, các segment thuộc arena không còn được phép truy cập và vùng nhớ do arena quản lý được giải phóng theo hợp đồng API.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Ghi/đọc segment trong thời gian arena còn mở.
}
// Arena được đóng khi thoát khối try; segment không còn hợp lệ.
```

`Arena.ofConfined()` gắn arena với luồng tạo nó; chỉ luồng sở hữu được truy cập hoặc đóng theo quy tắc confinement. Với nhu cầu chia sẻ giữa nhiều luồng, API cung cấp shared arena như `Arena.ofShared()`, có quy tắc đồng bộ và đóng khác. Cần chọn loại arena theo mô hình sử dụng thực tế.

Arena thể hiện rõ lợi ích của cleanup tường minh: vùng nhớ có scope xác định, caller biết thời điểm kết thúc và các segment bị vô hiệu hóa sau close. Điều này vẫn đòi hỏi quản lý đúng thứ tự và không để segment thoát khỏi scope rồi tiếp tục được sử dụng.

Không phải mọi native resource đều thuộc một arena. File descriptor, socket, JDBC connection hoặc handle do thư viện tự quản lý vẫn phải đóng bằng API tương ứng. Không gom các loại tài nguyên khác nhau vào một khái niệm “GC sẽ xử lý”.

## 8. Cleaner: cơ chế dự phòng, không phải vòng đời chính

`java.lang.ref.Cleaner` cho phép đăng ký một cleaning action sẽ được thực thi khi đối tượng được đăng ký không còn reachable, hoặc khi caller chủ động gọi `Cleanable.clean()`. Cơ chế này hữu ích để giảm hậu quả khi caller quên đóng một wrapper native, nhưng thời điểm tự động chạy vẫn phụ thuộc quá trình phát hiện unreachable và lịch thực thi của cleaner.

Cleaning action phải được thiết kế cẩn thận:

- Không giữ tham chiếu mạnh tới đối tượng được đăng ký; nếu action giữ referent, đối tượng sẽ không trở thành unreachable.
- Không thực hiện công việc dài hoặc blocking trên cleaner thread.
- Bảo đảm release chỉ chạy một lần, kể cả khi `close()` chủ động và Cleaner cùng kích hoạt.
- Không dựa vào Cleaner để đáp ứng deadline đóng socket, trả connection hoặc giải phóng tài nguyên cần thiết cho shutdown.
- Không để exception trong cleaning action làm mất thông tin; ghi nhận lỗi theo cách phù hợp, vì không có caller đồng bộ để nhận exception như khi gọi `close()`.

Ví dụ minh họa một wrapper native có action độc lập:

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

public final class NativeHandle implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State không giữ tham chiếu tới NativeHandle.
    private static final class State implements Runnable {
        private final AtomicLong address;

        State(long address) {
            this.address = new AtomicLong(address);
        }

        @Override
        public void run() {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                try {
                    NativeApi.release(value);
                } catch (RuntimeException failure) {
                    CleanupLog.record(failure);
                }
            }
        }

        void releaseExplicitly() throws Exception {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                NativeApi.release(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeHandle(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() throws Exception {
        try {
            state.releaseExplicitly();
        } finally {
            // Đăng ký Cleaner được gỡ; action thấy address đã được lấy.
            cleanable.clean();
        }
    }
}
```

`NativeApi.release` đại diện cho hàm native do ứng dụng hoặc thư viện cung cấp; `CleanupLog.record` đại diện cho cơ chế ghi nhận lỗi cleanup. `State` là lớp static và chỉ giữ native address; nó không tham chiếu ngược tới `NativeHandle`. `getAndSet(0L)` bảo đảm nhiều đường gọi action không release cùng địa chỉ hai lần. `close()` gọi đường release tường minh để lỗi có thể được trả về caller, rồi gọi `cleanable.clean()` để hủy đăng ký; action Cleaner nhìn thấy địa chỉ đã được lấy nên không giải phóng lần hai. Nếu caller không gọi `close()` và wrapper trở thành unreachable, action dự phòng có thể chạy và ghi nhận lỗi theo chính sách của ứng dụng.

Ví dụ rút gọn này minh họa việc chia sẻ trạng thái giữa đường đóng chủ động và fallback. Code production còn phải đồng bộ hóa để các luồng sử dụng handle không truy cập native address trong khi release đang diễn ra, và để nhiều lời gọi `close()` có semantics chờ kết thúc nhất quán. Hàm native release cần có hợp đồng rõ ràng về lỗi và khả năng retry; việc lấy address khỏi state trước khi release thể hiện chính sách chỉ thử giải phóng một lần.

Gọi `cleanable.clean()` trong `close()` làm cleanup diễn ra theo đường đi chủ động. Nếu caller quên close, Cleaner có thể là lớp dự phòng sau khi wrapper unreachable. Không nên đảo ngược ưu tiên này.

## 9. Vì sao finalization không phải giải pháp cleanup?

Finalization từng cho phép một object ghi đè `finalize()` để chạy logic trước khi object bị thu hồi. Cơ chế này không bảo đảm thời điểm thực thi, không bảo đảm thứ tự giữa các object và có thể làm object sống lại bằng cách tạo tham chiếu mới tới chính nó. Một finalizer chậm hoặc bị block còn có thể làm backlog cleanup tăng lên.

Finalization đã bị deprecated for removal trong các phiên bản Java hiện đại. Không dùng `finalize()` để đóng file, socket, connection hoặc native allocation. Với code mới, dùng `AutoCloseable`, `try-with-resources`, API release tường minh và chỉ cân nhắc Cleaner như biện pháp dự phòng.

`System.gc()` cũng không phải lệnh giải phóng tài nguyên. Đây chỉ là gợi ý cho JVM xem xét chạy GC; JVM có thể bỏ qua hoặc trì hoãn, và gọi GC không tạo hợp đồng đóng tài nguyên bên ngoài heap. Gọi GC cưỡng bức trong request path còn có thể làm tăng pause và giảm throughput.

## 10. Đóng tài nguyên khi ứng dụng shutdown

Shutdown cần một thứ tự rõ ràng để công việc đang chạy không truy cập tài nguyên đã đóng:

1. Ngừng nhận request hoặc tác vụ mới.
2. Ngừng phát sinh công việc nền mới và đóng admission vào các queue.
3. Chờ các request/tác vụ đang chạy hoàn tất trong một khoảng thời gian có giới hạn.
4. Hủy hoặc dừng những tác vụ còn lại theo chính sách và deadline.
5. Đóng các resource do ứng dụng sở hữu theo thứ tự phụ thuộc: stream, client, scheduler, connection pool và các native handle.
6. Ghi nhận lỗi cleanup, thời gian shutdown và tài nguyên chưa giải phóng được.

Thứ tự cụ thể phụ thuộc kiến trúc. Ví dụ, scheduler có thể cần được dừng trước connection pool để không tạo thêm truy vấn trong lúc pool đang đóng. Một client HTTP cần hoàn tất request đang chạy trước khi connection manager bị đóng. Mục tiêu là chặn công việc mới trước, kết thúc công việc đang chạy, rồi mới đóng tài nguyên mà chúng phụ thuộc.

Shutdown có deadline nên mỗi bước cần timeout phù hợp. Không giữ vô hạn một thread shutdown để chờ một tác vụ không thể kết thúc. Nếu quá deadline, log đủ ngữ cảnh và để runtime/orchestrator áp dụng chính sách kết thúc tiến trình.

## 11. Quan sát để phát hiện tài nguyên ngoài heap bị giữ

Heap usage không đại diện cho toàn bộ memory hoặc tài nguyên tiến trình. Theo dõi các nhóm sau cùng thời điểm:

| Nhóm | Chỉ số gợi ý | Dấu hiệu cần điều tra |
|---|---|---|
| Heap | Heap used/committed, live set sau GC, allocation rate | Heap leak hoặc allocation pressure |
| Direct buffer | Direct buffer count và memory used, giới hạn direct memory nếu có | Native buffer tăng dù heap ổn định |
| Native memory | RSS, NMT theo nhóm, số native handle do ứng dụng quản lý | Native allocation tăng hoặc không giảm sau workload |
| Container | Memory working set, memory limit, OOM event | Tổng memory vượt giới hạn container dù heap chưa chạm `-Xmx` |
| File descriptor | Số descriptor đang mở, lỗi mở file/socket | Descriptor tăng dần qua các chu kỳ tải |
| Socket | Kết nối đang mở, trạng thái TCP, connection age và timeout | Socket không đóng hoặc kết nối bị giữ lâu |
| JDBC pool | Active/idle/pending, acquire latency, connection hold duration | Connection leak hoặc pool bị giữ hết |
| Thread | Thread count, thread state, executor queue và task age | Thread không dừng hoặc tác vụ nền còn giữ resource |

Với JVM, Java Flight Recorder có thể hỗ trợ điều tra allocation, I/O và hoạt động thread. Native Memory Tracking (NMT) giúp phân tích một số nhóm native memory do JVM theo dõi khi được bật phù hợp. NMT không nhất thiết bao phủ mọi allocation của thư viện native bên ngoài JVM. Luôn đối chiếu với RSS, container metrics và chỉ số riêng của thư viện/pool.

Một tín hiệu hữu ích là mức sử dụng tài nguyên sau khi workload kết thúc. Nếu heap trở về mức nền nhưng direct memory, descriptor hoặc connection active không giảm, hãy điều tra vòng đời của tài nguyên ngoài heap. Nếu số lượng chỉ tăng khi tải tăng rồi giảm chậm, cần đo thời gian cleanup và dung lượng đỉnh để biết headroom có đủ hay không.

## 12. Ví dụ điều tra: heap bình thường nhưng hết file descriptor

Một dịch vụ đọc nhiều file trong một batch. Mỗi file được mở bằng `Files.newInputStream()`, nhưng code không dùng try-with-resources. Sau nhiều batch, số file descriptor tăng và ứng dụng bắt đầu gặp lỗi khi mở file mới. Heap usage vẫn dao động trong giới hạn bình thường.

Các bước điều tra:

1. Đối chiếu thời điểm lỗi mở file với số descriptor đang dùng.
2. Kiểm tra đường đi mở stream và các nhánh exception/return để tìm nơi thiếu `close()`.
3. Xác định thành phần sở hữu stream; tránh để nhiều lớp cùng đóng hoặc không lớp nào đóng.
4. Chuyển sang `try-with-resources` để stream được đóng ngay sau mỗi file.
5. Chạy lại workload và xác nhận descriptor count trở về mức nền sau mỗi batch.

GC có thể thu hồi các wrapper stream không còn reachable, nhưng không cung cấp deadline để descriptor được trả lại. Sửa vòng đời ở code giải quyết nguyên nhân trực tiếp và làm mức sử dụng descriptor có thể dự đoán.

## 13. Những sai lầm thường gặp

- **Cho rằng object unreachable thì mọi tài nguyên nó đại diện được đóng ngay:** GC không bảo đảm thời điểm cleanup tài nguyên ngoài heap.
- **Gán wrapper thành `null` để giải phóng socket hoặc file:** việc này chỉ bỏ một tham chiếu; không thay thế `close()`.
- **Gọi `System.gc()` trong đường xử lý request:** đây không phải API cleanup và có thể gây pause.
- **Dùng finalizer để giải phóng native memory:** finalization không xác định và đã bị deprecated for removal.
- **Chỉ dùng Cleaner:** Cleaner là cơ chế dự phòng; thời điểm tự động chạy không phù hợp với deadline nghiệp vụ.
- **Chỉ theo dõi heap:** native memory, direct buffer, descriptor, socket và connection pool có giới hạn riêng.
- **Đóng tài nguyên mượn từ component khác:** cần phân biệt quyền sở hữu với quyền sử dụng.
- **Giữ resource trong lúc không cần:** giữ connection trong khi gọi HTTP hoặc giữ stream qua nhiều giai đoạn làm tăng thời gian chiếm dụng.
- **Bỏ qua lỗi close:** lỗi cleanup có thể che giấu tài nguyên chưa được giải phóng.

## 14. Nguyên tắc lựa chọn cơ chế cleanup

| Nhu cầu | Cơ chế ưu tiên | Vai trò của GC |
|---|---|---|
| Đóng file/stream/channel | `AutoCloseable` và `try-with-resources` | Không dùng GC làm cơ chế chính |
| Đóng socket | `close()` theo ownership và timeout rõ ràng | Không bảo đảm thời điểm đóng |
| Trả JDBC connection | `Connection.close()` ngay sau khi xong việc | Không trả connection đúng deadline |
| Giải phóng JNI/native allocation | API release tường minh, wrapper `AutoCloseable` | Có thể hỗ trợ fallback nếu được thiết kế riêng |
| Direct buffer | Giới hạn, tái sử dụng và API phù hợp với runtime | Cleanup nội bộ có thể phụ thuộc GC, không xác định thời điểm |
| Native memory theo scope | `Arena`/`MemorySegment` khi phù hợp với JDK và API | Không cần chờ GC để đóng arena |
| Cleanup dự phòng khi caller quên close | `Cleaner` với action độc lập, idempotent | Kích hoạt sau khi referent unreachable, không có deadline |

Trước khi chọn API, hãy xác định ai sở hữu tài nguyên, thời điểm cần giải phóng, cách xử lý lỗi và cách đo xem tài nguyên đã được trả lại hay chưa. Một lớp wrapper nên công bố rõ `close()` có idempotent hay không, có an toàn đa luồng không và hành vi khi sử dụng sau close. Đối với tài nguyên quan trọng, việc đóng tường minh phải là đường đi bình thường.

## 15. Checklist vận hành

- Mỗi file, socket, connection và native handle có owner chịu trách nhiệm giải phóng.
- Dùng `try-with-resources` cho `AutoCloseable`/`Closeable` trong phạm vi đồng bộ.
- Trả connection về pool ngay khi phần công việc cần database hoàn tất.
- Đặt timeout cho I/O và dependency; không giữ tài nguyên vô hạn khi chờ.
- Không dựa vào GC, `System.gc()` hoặc finalization để đáp ứng thời hạn cleanup.
- Nếu dùng Cleaner, action không giữ referent, có thể chạy an toàn và chỉ là fallback.
- Với direct/native memory, theo dõi riêng bộ nhớ ngoài heap và giới hạn container.
- Khi dùng `Arena`, giữ `MemorySegment` trong đúng scope và đóng arena tường minh.
- Shutdown theo thứ tự dependency, có deadline và ghi nhận lỗi cleanup.
- Đo descriptor, socket, active/pending connection, direct memory, RSS và heap cùng nhau.

Garbage collection là nền tảng quản lý bộ nhớ heap, nhưng không thay thế quản lý vòng đời tài nguyên bên ngoài heap. Dùng API cleanup tường minh, ownership rõ ràng và telemetry phù hợp giúp ứng dụng tránh cạn file descriptor, socket, connection và native memory ngay cả khi heap vẫn còn dung lượng.
