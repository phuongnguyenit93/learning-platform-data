# Phân biệt kết thúc có kiểm soát, bị buộc dừng và sự cố native

## 1. Vì sao cần phân biệt ba kiểu kết thúc tiến trình?

Khi một ứng dụng Java dừng, chỉ nhìn thấy tiến trình biến mất hoặc service chuyển sang trạng thái stopped là chưa đủ để biết điều gì đã xảy ra. JVM có thể đã kết thúc bình thường sau khi hoàn tất công việc, đang thực hiện quy trình shutdown, bị hệ điều hành buộc chấm dứt, hoặc gặp lỗi nghiêm trọng trong mã native hay chính máy ảo.

Ba nhóm tình huống chính:

1. **Kết thúc có kiểm soát (orderly shutdown):** JVM bắt đầu quy trình tắt có trật tự. Các shutdown hook đã đăng ký được chạy, ứng dụng có cơ hội dừng nhận việc mới, đóng tài nguyên và hoàn tất công việc đang xử lý.
2. **Bị buộc dừng (forced termination):** tiến trình bị chấm dứt mà không hoàn tất quy trình shutdown của JVM. Shutdown hook, `finally` và các bước dọn dẹp thông thường không được bảo đảm chạy.
3. **Sự cố native (native crash):** JVM hoặc mã native mà ứng dụng gọi gặp lỗi nghiêm trọng, chẳng hạn truy cập bộ nhớ không hợp lệ. Tiến trình thường kết thúc bất thường và có thể tạo fatal error log hoặc core dump.

Sự phân biệt này ảnh hưởng trực tiếp đến cách điều tra. Nếu ứng dụng kết thúc có kiểm soát, log shutdown và trạng thái tài nguyên có thể giải thích diễn biến. Nếu bị kill cưỡng bức, dữ liệu cuối cùng có thể chưa được flush. Nếu native crash, cần xem fatal error log, core dump và các thành phần JNI/native thay vì chỉ tìm exception Java.

| Tình huống | Quy trình shutdown của JVM | Dữ liệu chẩn đoán thường gặp |
|---|---|---|
| Kết thúc có kiểm soát | Có | Log ứng dụng, shutdown hook, exit code |
| Bị buộc dừng | Không được bảo đảm | Log hệ điều hành/orchestrator, trạng thái tiến trình, dữ liệu đã ghi trước đó |
| Sự cố native | Không đi theo orderly shutdown thông thường | `hs_err_pid*.log`, core dump/minidump, log hệ điều hành |

## 2. Vòng đời kết thúc của một JVM

Một tiến trình Java thường bắt đầu từ Java launcher, tạo JVM, nạp lớp main và thực thi các luồng. Khi chương trình kết thúc, JVM cần quyết định liệu có thể shutdown bình thường hay phải dừng theo một cơ chế khác.

### 2.1. Những sự kiện có thể khởi động orderly shutdown

Theo mô hình runtime Java, quy trình shutdown có thể bắt đầu khi:

- Tất cả thread không phải daemon đã kết thúc.
- Mã ứng dụng gọi `System.exit(status)` hoặc `Runtime.getRuntime().exit(status)`.
- Một sự kiện bên ngoài được JVM xử lý như yêu cầu shutdown, ví dụ tín hiệu ngắt hoặc yêu cầu dừng từ môi trường chạy.

Điểm quan trọng là JVM không tự kết thúc chỉ vì method `main` đã return nếu vẫn còn thread không phải daemon đang chạy. Những thread này có thể là worker, server thread, scheduler hoặc thread do thư viện tạo.

Thread daemon không giữ JVM sống. Khi không còn thread không phải daemon và quá trình shutdown bắt đầu, các daemon thread không được bảo đảm hoàn tất công việc của mình. Vì vậy, không nên đặt công việc cần commit dữ liệu hoặc đóng tài nguyên quan trọng vào một daemon thread với giả định nó sẽ luôn chạy đến cuối.

### 2.2. Sơ đồ ba nhánh kết thúc

```mermaid
flowchart TD
    A["Tiến trình JVM đang chạy"] --> B{"Điều gì xảy ra?"}
    B -->|"Main và mọi non-daemon thread kết thúc"| C["Orderly shutdown"]
    B -->|"System.exit hoặc tín hiệu shutdown được JVM xử lý"| C
    B -->|"Runtime.halt hoặc OS force kill"| D["Forced termination"]
    B -->|"Lỗi native nghiêm trọng / lỗi VM"| E["Native crash"]
    C --> F["Chạy shutdown hooks"]
    F --> G["Hooks hoàn tất"]
    G --> H["JVM dừng"]
    D --> I["Không bảo đảm cleanup hooks"]
    E --> J["Fatal error handling / dump nếu tạo được"]
```

Sơ đồ mô tả các nhánh khái quát. Tín hiệu hệ điều hành, hành vi launcher và cách tạo dump còn phụ thuộc nền tảng, cấu hình JVM và môi trường triển khai.

### 2.3. Main return không đồng nghĩa tiến trình đã dừng

Ví dụ:

```java
public class Main {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(60_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        worker.start();
        System.out.println("Main finished");
    }
}
```

Sau khi `main` return, thread `worker` vẫn là thread không phải daemon theo mặc định. JVM tiếp tục chạy cho đến khi thread đó kết thúc hoặc một yêu cầu shutdown khác được xử lý.

Nếu thread được tạo là daemon:

```java
Thread worker = new Thread(task, "background-worker");
worker.setDaemon(true);
worker.start();
```

thread này không giữ JVM sống. Khi các thread không phải daemon đã kết thúc, JVM có thể bắt đầu shutdown dù daemon worker chưa hoàn tất. Chỉ đặt daemon cho công việc có thể bị bỏ dở mà không gây mất tính đúng đắn của ứng dụng.

## 3. Kết thúc có kiểm soát (orderly shutdown)

### 3.1. Điều gì xảy ra khi JVM shutdown bình thường?

Khi quy trình shutdown bắt đầu, JVM khởi chạy các shutdown hook đã đăng ký. Các hook được chạy đồng thời; thứ tự khởi chạy giữa các hook không được bảo đảm. Khi các hook hoàn tất, JVM tiếp tục kết thúc.

Một shutdown hook là một thread được đăng ký trước:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        System.out.println("JVM is shutting down");
        // Dừng nhận việc mới và giải phóng tài nguyên cần thiết.
    }, "application-shutdown")
);
```

Hook chỉ chạy khi JVM đi qua quy trình shutdown có trật tự. Nó không phải callback được gọi sau mọi cách tiến trình biến mất.

Các điểm cần nhớ:

- Hook phải được đăng ký trước khi shutdown bắt đầu.
- Nhiều hook chạy đồng thời và không có thứ tự thực thi được bảo đảm.
- Hook có thể bị treo nếu chờ vô hạn vào lock, thread hoặc dịch vụ đã ngừng hoạt động.
- Nếu một hook không kết thúc, JVM có thể bị giữ ở giai đoạn shutdown cho đến khi bị môi trường bên ngoài buộc dừng.
- Không nên tạo thêm phụ thuộc giữa các hook dựa trên thứ tự ngầm định.
- Không dùng hook để thực hiện một giao dịch nghiệp vụ lớn hoặc công việc có thể mất nhiều phút.

`Runtime.removeShutdownHook` có thể gỡ một hook trước khi shutdown bắt đầu. Việc thêm hoặc gỡ hook sau khi shutdown đã bắt đầu không phải là cách điều phối cleanup; thao tác đăng ký khi đó có thể thất bại với `IllegalStateException`.

### 3.2. `System.exit` và `Runtime.exit`

`System.exit(status)` yêu cầu JVM bắt đầu shutdown và truyền mã trạng thái cho môi trường gọi. Nó không chỉ dừng thread hiện tại mà kết thúc toàn bộ JVM sau khi shutdown hooks được xử lý.

```java
public class Main {
    public static void main(String[] args) {
        if (!configurationIsValid()) {
            System.err.println("Invalid configuration");
            System.exit(2);
        }

        runApplication();
    }

    private static boolean configurationIsValid() {
        return true;
    }

    private static void runApplication() {
        System.out.println("Application started");
    }
}
```

`Runtime.getRuntime().exit(status)` có cùng mục đích ở cấp Runtime API. Trong ứng dụng thông thường, `System.exit` là cách gọi dễ nhận biết hơn.

Quy ước phổ biến:

- `0`: kết thúc thành công.
- Khác `0`: có lỗi hoặc một trạng thái cần hệ thống bên ngoài chú ý.

Đây là quy ước giao tiếp với shell, service manager và orchestrator, không phải hệ thống mã lỗi nghiệp vụ chuẩn hóa cho mọi ứng dụng. Hãy định nghĩa mã thoát có ý nghĩa nhất quán trong phạm vi hệ thống.

Không nên gọi `System.exit` từ thư viện dùng chung, plugin hoặc code chạy bên trong application server. Lệnh này kết thúc toàn bộ tiến trình host, có thể làm dừng các ứng dụng khác đang dùng chung JVM. Thư viện nên ném exception, trả kết quả hoặc để ứng dụng chủ quyết định khi nào kết thúc.

### 3.3. Shutdown hook không thay thế `finally` và try-with-resources

`finally` và try-with-resources xử lý việc đóng tài nguyên gắn với một phạm vi thực thi. Chúng chạy khi luồng điều khiển rời khỏi phạm vi đó theo các cách Java xử lý được, chẳng hạn return hoặc exception.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;

try (InputStream input = Files.newInputStream(Paths.get("input.txt"))) {
    process(input);
} // input được đóng khi rời khỏi khối theo cơ chế Java.
```

Shutdown hook là cơ chế cấp tiến trình, dùng cho những thành phần sống lâu như server, connection pool hoặc executor. Hook có thể dừng dịch vụ và giải phóng tài nguyên còn tồn tại khi JVM shutdown.

Lưu ý: gọi `System.exit` không unwind stack của các method đang chạy. Vì vậy, dù JVM bắt đầu orderly shutdown và chạy shutdown hooks, các block `finally` hoặc try-with-resources đang mở tại thời điểm gọi `System.exit` không được thực thi như khi method return hoặc ném exception. Cần đóng tài nguyên trong luồng điều khiển thông thường trước khi yêu cầu JVM thoát.

Cả `finally`, try-with-resources lẫn shutdown hook đều không thể bảo đảm chạy khi tiến trình bị kill cưỡng bức, máy bị mất điện hoặc JVM/native code crash nghiêm trọng. Vì vậy:

- Commit giao dịch theo ranh giới nghiệp vụ, không chờ đến shutdown.
- Dùng transaction log, write-ahead log, checkpoint hoặc cơ chế lưu bền vững phù hợp.
- Flush dữ liệu quan trọng theo chu kỳ hoặc ngay khi hoàn tất thao tác.
- Giữ thao tác cleanup có thể gọi lặp lại an toàn nếu phù hợp.

### 3.4. Thiết kế shutdown hook an toàn

Một ứng dụng server có thể dùng hook để ngừng nhận request, yêu cầu executor kết thúc và đóng tài nguyên:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ApplicationLifecycle {
    private final ExecutorService executor;
    private final Server server;

    public ApplicationLifecycle(ExecutorService executor, Server server) {
        this.executor = executor;
        this.server = server;
    }

    public void registerShutdownHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(this::shutdown, "application-shutdown")
        );
    }

    private void shutdown() {
        server.stopAcceptingRequests();

        executor.shutdown();
        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        server.close();
    }
}
```

`Server` ở đây đại diện cho abstraction của ứng dụng. Ví dụ cần được điều chỉnh theo framework và thứ tự phụ thuộc thực tế.

Các nguyên tắc thiết kế:

1. Ngừng nhận công việc mới trước khi chờ công việc đang chạy.
2. Chờ trong thời gian hữu hạn để tránh hook treo vô hạn.
3. Nếu hết thời gian, yêu cầu hủy tác vụ còn lại và xử lý interrupt đúng cách.
4. Đóng tài nguyên theo thứ tự phụ thuộc: thành phần dùng tài nguyên nên dừng trước, tài nguyên nền tảng đóng sau.
5. Làm cleanup có tính idempotent khi có thể, vì một số framework có thể đã bắt đầu shutdown trước khi hook chạy.

`shutdownNow()` chỉ cố gắng ngắt các task đang chạy và trả về task chưa bắt đầu; nó không thể ép một task bỏ qua interrupt phải dừng. Vì thế, task cần có điểm kiểm tra interrupt và timeout I/O hợp lý.

### 3.5. Shutdown hooks chạy đồng thời

Giả sử một ứng dụng đăng ký hai hook:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(database::close, "close-database")
);

Runtime.getRuntime().addShutdownHook(
    new Thread(server::stop, "stop-server")
);
```

Không có bảo đảm `server.stop()` luôn chạy xong trước `database.close()`. Nếu server vẫn đang xử lý request và cần database, hai hook có thể tạo race condition.

Khi thứ tự quan trọng, nên có một hook điều phối duy nhất gọi tuần tự các bước cleanup:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        server.stopAcceptingRequests();
        server.awaitDrained();
        database.close();
    }, "ordered-shutdown")
);
```

Cách này làm rõ quan hệ phụ thuộc. Các phương thức cleanup vẫn cần timeout, xử lý lỗi và khả năng chịu việc một bước thất bại để các bước còn lại có cơ hội chạy.

## 4. Bị buộc dừng (forced termination)

### 4.1. Forced termination là gì?

Forced termination xảy ra khi tiến trình bị chấm dứt mà không hoàn tất quy trình shutdown của JVM. Nguyên nhân có thể là:

- Quản trị viên hoặc script dùng lệnh kill cưỡng bức.
- Container/orchestrator hết thời gian chờ graceful shutdown và gửi tín hiệu kill.
- Hệ điều hành kết thúc tiến trình do áp lực tài nguyên hoặc chính sách.
- Process cha buộc chấm dứt process con.
- Một công cụ giám sát hoặc service manager áp dụng hành động force-stop.

Trong trường hợp này, JVM không có cơ hội thực hiện đầy đủ shutdown hooks. Các block `finally`, bộ đệm log, transaction chưa commit và tài nguyên đang mở có thể bị bỏ dở.

### 4.2. Phân biệt SIGTERM và SIGKILL trên Unix-like OS

Trên Linux/macOS, hai tín hiệu thường được dùng khi dừng process:

```bash
kill -TERM <pid>
```

`SIGTERM` là yêu cầu kết thúc có thể được process xử lý. Với HotSpot trên các hệ thống Unix-like và cấu hình thông thường, JVM xử lý tín hiệu này như yêu cầu shutdown, cho phép shutdown hooks chạy.

```bash
kill -KILL <pid>
```

`SIGKILL` là tín hiệu không thể bị process bắt, chặn hoặc bỏ qua. Hệ điều hành kết thúc process ngay, không có cơ hội chạy shutdown hook hoặc cleanup Java.

Không nên dùng `kill -9` như thao tác dừng mặc định. Hãy dùng `SIGTERM` trước và chỉ chuyển sang `SIGKILL` khi tiến trình không thể dừng trong thời hạn cho phép hoặc đang ở trạng thái cần buộc kết thúc.

Trên Windows, cơ chế kết thúc process khác Unix signal. `taskkill /F` hoặc thao tác End Task cưỡng bức có thể kết thúc JVM mà không chạy shutdown hooks. Để dừng ứng dụng Java như một service, ưu tiên cơ chế stop do service wrapper/service manager cung cấp; với ứng dụng console, dùng cách ngắt có hỗ trợ của môi trường chạy.

### 4.3. `Runtime.halt` khác `System.exit`

`Runtime.halt(status)` yêu cầu JVM dừng ngay, bỏ qua quy trình shutdown thông thường:

```java
Runtime.getRuntime().halt(1);
```

Khác biệt chính:

| API | Bắt đầu orderly shutdown | Chạy shutdown hooks |
|---|---|---|
| `System.exit(status)` | Có | Có |
| `Runtime.getRuntime().exit(status)` | Có | Có |
| `Runtime.getRuntime().halt(status)` | Không | Không |

`halt` là API đặc biệt, có thể dùng trong tình huống khẩn cấp khi shutdown bị treo và cần kết thúc tiến trình. Không nên dùng nó để thay thế `System.exit` trong luồng xử lý thông thường.

### 4.4. `Process.destroy()` và `destroyForcibly()`

Khi Java tạo process con bằng `ProcessBuilder`, ứng dụng có thể yêu cầu process con kết thúc:

```java
Process child = new ProcessBuilder("worker-tool", "--run")
    .start();

child.destroy(); // Yêu cầu kết thúc; cách thực hiện phụ thuộc nền tảng.

if (child.isAlive()) {
    child.destroyForcibly();
}
```

`destroy()` yêu cầu process kết thúc theo cơ chế của nền tảng; implementation có thể hỗ trợ terminate bình thường hoặc có thể buộc dừng. Trên Java 9 trở lên, `supportsNormalTermination()` cho biết implementation có hỗ trợ kết thúc bình thường qua `destroy()` hay không. `destroyForcibly()` yêu cầu buộc kết thúc. Nếu process con là một JVM, chỉ cách dừng mà JVM xử lý như yêu cầu shutdown mới tạo cơ hội cho shutdown hooks.

Trên Java 9 trở lên, `ProcessHandle` cung cấp API quan sát và quản lý process của hệ điều hành. Quyền truy cập và hành vi cụ thể vẫn chịu giới hạn của nền tảng và người dùng đang chạy.

### 4.5. Điều gì có thể mất khi bị kill?

Giả sử ứng dụng đang:

- Ghi một dòng log nhưng bộ đệm chưa được flush.
- Cập nhật dữ liệu trong bộ nhớ nhưng chưa commit transaction.
- Gửi request sang dịch vụ khác nhưng chưa nhận phản hồi.
- Ghi file tạm rồi chưa đổi tên thành file hoàn chỉnh.
- Xử lý request nhưng chưa gửi response về client.

Nếu process bị force kill, những thao tác này có thể ở trạng thái không hoàn tất. Hệ thống phân tán cần giả định rằng client có thể retry và một thao tác có thể đã được xử lý một phần.

Các biện pháp giảm rủi ro gồm transaction, idempotency key, durable queue, checkpoint, atomic file replacement khi phù hợp, timeout và cơ chế phục hồi sau restart. Shutdown hook không thể thay thế các cơ chế đảm bảo tính bền vững đó.

## 5. Sự cố native và JVM fatal error

### 5.1. Native crash là gì?

Native crash là sự cố xảy ra trong mã chạy ngoài mô hình exception Java thông thường, ví dụ:

- JNI library truy cập vùng nhớ không hợp lệ.
- Native code ghi đè bộ nhớ hoặc dùng con trỏ đã hết hiệu lực.
- Thư viện native không tương thích ABI hoặc dùng sai quy ước gọi hàm.
- Lỗi nghiêm trọng trong JVM hoặc JIT compiler.
- Một lỗi nền tảng khiến tiến trình nhận fatal signal/exception.

Trên Linux, một số tín hiệu thường gặp khi có lỗi bộ nhớ là `SIGSEGV` và `SIGBUS`. Trên Windows, lỗi truy cập bộ nhớ có thể xuất hiện dưới dạng `EXCEPTION_ACCESS_VIOLATION`.

Khi native crash xảy ra, JVM có thể không còn ở trạng thái an toàn để tiếp tục. HotSpot thường ghi fatal error log, sau đó kết thúc process. Đây không phải là một exception Java mà ứng dụng có thể bắt bằng `try/catch`.

### 5.2. Phân biệt Java exception với native crash

| Hiện tượng | Bản chất | Dấu hiệu thường thấy |
|---|---|---|
| Uncaught exception | Exception/Error trong mô hình Java | Stack trace Java, thread kết thúc hoặc ứng dụng xử lý theo handler |
| `OutOfMemoryError` | Java-level Error do không cấp phát được tài nguyên theo yêu cầu | Stack trace Java; có thể vẫn còn khả năng chạy cleanup hạn chế |
| `UnsatisfiedLinkError` | JVM không nạp hoặc liên kết được native library/method | Exception/Error Java với tên thư viện hoặc symbol |
| Native access violation | Mã native hoặc VM truy cập bộ nhớ sai | Fatal error log, problematic frame, core dump/minidump nếu có |
| Process bị SIGKILL/force kill | Hệ điều hành buộc kết thúc process | Không có Java stack trace cuối cùng được bảo đảm; log hệ điều hành/orchestrator |

Một `OutOfMemoryError` không đồng nghĩa với native crash. Java heap hết chỗ thường tạo `OutOfMemoryError` trong mô hình Java. Tuy nhiên, cạn native memory, lỗi cấp phát ở tầng VM hoặc hành động của OS có thể dẫn đến biểu hiện khác. Cần xem log và bằng chứng hệ thống trước khi kết luận.

Tương tự, `UnsatisfiedLinkError` thường là lỗi liên kết/nạp thư viện được biểu diễn thành throwable Java; nó không nhất thiết có nghĩa thư viện đã gây memory corruption.

### 5.3. Fatal error log `hs_err_pid`

HotSpot thường tạo một tệp fatal error log khi gặp lỗi nghiêm trọng. Tên mặc định thường có dạng:

```text
hs_err_pid12345.log
```

Tệp có thể chứa:

- Phiên bản JVM, nhà cung cấp và hệ điều hành.
- Loại tín hiệu hoặc exception gây lỗi.
- Thread đang gặp sự cố và stack trace liên quan.
- Dòng `Problematic frame` giúp xác định vùng code tại thời điểm crash.
- Command line và một số system properties.
- Danh sách thread, register, native library và thông tin bộ nhớ tùy nền tảng.
- Thông tin nơi JVM cố ghi core dump nếu có.

`Problematic frame` là manh mối quan trọng, nhưng không luôn chỉ ra đúng nguyên nhân gốc. Native code có thể làm hỏng bộ nhớ trước đó; crash chỉ xuất hiện sau khi JVM hoặc một thư viện khác chạm vào vùng nhớ bị hỏng.

Có thể chỉ định vị trí fatal error log:

```bash
java -XX:ErrorFile=/var/log/acme/hs_err_pid%p.log -jar app.jar
```

`%p` được thay bằng process ID. Thư mục đích cần tồn tại và user chạy JVM phải có quyền ghi. Nếu JVM không ghi được vào vị trí chỉ định, cơ chế fallback phụ thuộc triển khai và nền tảng; vì vậy hãy xác minh file thực tế sau khi chạy.

### 5.4. Core dump và minidump

Fatal error log thường là văn bản. Core dump trên Unix-like OS hoặc minidump trên Windows lưu thêm trạng thái process tại thời điểm crash, có thể gồm vùng nhớ, thread và register. Dữ liệu này hữu ích khi cần phân tích sâu bằng debugger hoặc công cụ native.

Trên Linux, việc tạo core dump phụ thuộc giới hạn process, cấu hình kernel và service manager. Có thể kiểm tra giới hạn từ shell:

```bash
ulimit -c
```

Trong một phiên shell thử nghiệm, có thể cho phép core dump không giới hạn:

```bash
ulimit -c unlimited
```

Cấu hình thực tế của service có thể khác shell tương tác; `core_pattern`, systemd-coredump, quyền ghi và dung lượng đĩa cũng ảnh hưởng nơi lưu dump. Không giả định core file luôn nằm ở thư mục làm việc.

Trên Windows, Windows Error Reporting và cấu hình dump của hệ thống có thể cung cấp minidump hoặc dump đầy đủ. Việc bật và thu thập thường cần cấu hình hệ điều hành hoặc quyền quản trị phù hợp.

Core dump có thể chứa dữ liệu nhạy cảm trong bộ nhớ tiến trình: token, password, dữ liệu khách hàng hoặc nội dung request. Hãy giới hạn quyền truy cập, mã hóa khi lưu/truyền và áp dụng chính sách retention phù hợp.

## 6. Dừng ứng dụng theo cách có kiểm soát trong môi trường vận hành

### 6.1. Quy trình graceful stop

Một service Java nên có quy trình dừng rõ ràng:

1. Nhận yêu cầu stop từ service manager hoặc orchestrator.
2. Ngừng nhận request hoặc message mới.
3. Đánh dấu instance không còn nhận traffic nếu có health/readiness check.
4. Chờ request hoặc tác vụ đang chạy hoàn tất trong khoảng thời gian được cấu hình.
5. Đóng executor, connection pool, client và tài nguyên dùng chung theo thứ tự.
6. Flush log và hoàn tất các thao tác cleanup cần thiết.
7. Kết thúc JVM với trạng thái phù hợp.

Quy trình này nên được triển khai ở tầng application/framework và kết nối với shutdown hook như cơ chế cuối cùng để kích hoạt. Nhiều framework server đã có lifecycle callback riêng; hãy dùng cơ chế đó để dừng server và dependency theo thứ tự mà framework hiểu.

### 6.2. Grace period và forced kill

Môi trường vận hành thường chỉ chờ một khoảng thời gian hữu hạn. Ví dụ:

- Container runtime gửi tín hiệu dừng trước.
- Orchestrator chờ trong termination grace period.
- Nếu process không dừng trước deadline, hệ thống gửi tín hiệu buộc kết thúc.

Vì vậy, tổng thời gian cleanup phải ngắn hơn grace period mà hệ thống triển khai cấp. Nếu ứng dụng chờ vô hạn, hook có thể bị treo và cuối cùng vẫn bị force kill.

Không đặt timeout riêng lẻ quá dài ở từng thành phần đến mức tổng thời gian vượt quá deadline. Nên có một deadline shutdown tổng thể và chia ngân sách thời gian cho việc drain request, dừng executor và đóng kết nối.

### 6.3. Xử lý tín hiệu dừng ở mức ứng dụng

Không nên cài native signal handler riêng để xử lý shutdown nếu không có lý do đặc biệt. Trên HotSpot, JVM đã quản lý các tín hiệu hệ thống mà nó cần; can thiệp không đúng có thể xung đột với runtime.

Ứng dụng nên dùng shutdown hook hoặc lifecycle API của framework. Nếu cần điều khiển từ xa, có thể xây dựng endpoint quản trị hoặc lệnh IPC được bảo vệ để bắt đầu quy trình graceful stop; service manager vẫn chịu trách nhiệm timeout và force kill nếu quy trình không hoàn tất.

### 6.4. Một lưu ý về SIGQUIT và thread dump

Trên HotSpot Unix-like, `SIGQUIT` thường được dùng để yêu cầu in thread dump ra standard error/log mà không kết thúc tiến trình:

```bash
kill -QUIT <pid>
```

Đây là hành vi chẩn đoán thường gặp của HotSpot, không nên nhầm với `SIGTERM` hoặc `SIGKILL`. Hành vi có thể khác theo nền tảng và JVM. Hãy dùng công cụ được hỗ trợ như `jcmd` khi có thể.

## 7. Công cụ và dữ liệu để điều tra

### 7.1. Khi ứng dụng shutdown chậm hoặc bị treo

Nếu process vẫn còn sống trong giai đoạn shutdown, hãy lấy thread dump để biết hook hoặc thread nào đang giữ JVM:

```bash
jcmd <pid> Thread.print -l
```

Có thể dùng `jstack -l <pid>` nếu công cụ và quyền truy cập phù hợp. Tìm các dấu hiệu:

- Thread `application-shutdown` đang chờ lock hoặc condition.
- Executor worker chưa dừng.
- Thread đang chờ I/O hoặc network timeout.
- Deadlock giữa các thành phần cleanup.
- Hook chờ một thread khác nhưng thread đó lại chờ hook.

Thread dump chỉ phản ánh trạng thái tại thời điểm chụp. Nếu vấn đề có tính gián đoạn, lấy nhiều dump cách nhau một khoảng ngắn để so sánh stack và trạng thái.

### 7.2. Khi JVM native crash

Thu thập:

- `hs_err_pid*.log`.
- Core dump/minidump nếu hệ thống đã cấu hình tạo.
- Log của ứng dụng ngay trước thời điểm crash.
- Phiên bản JDK, kiến trúc CPU, OS và thư viện native đã nạp.
- Command line, JVM flags và biến môi trường liên quan.
- Thay đổi gần nhất của JNI/native dependency hoặc JDK.

Có thể tìm fatal error log bằng cách kiểm tra thư mục đã cấu hình trong `-XX:ErrorFile`, thư mục làm việc và vị trí fallback mà JVM báo trong log. Không chỉ tìm trong thư mục dự án nếu ứng dụng chạy dưới service account hoặc container.

### 7.3. Dùng Java Flight Recorder để giữ ngữ cảnh trước sự cố

Java Flight Recorder (JFR) có thể ghi lại sự kiện runtime như thread, allocation, lock contention, GC và một số sự kiện JVM. Nếu ứng dụng đã chạy recording trước khi crash, dữ liệu được lưu hoặc dump định kỳ có thể giúp hiểu điều gì diễn ra trước đó.

Ví dụ bắt đầu recording khi khởi chạy:

```bash
java -XX:StartFlightRecording=name=runtime,filename=/var/log/acme/runtime.jfr,dumponexit=true -jar app.jar
```

`dumponexit=true` yêu cầu ghi recording khi JVM kết thúc theo đường đi mà tính năng hỗ trợ. Không nên giả định JFR luôn được ghi hoàn chỉnh khi có force kill hoặc native crash. Với hệ thống quan trọng, hãy cân nhắc recording liên tục và cơ chế lưu dữ liệu định kỳ, đồng thời kiểm tra khả năng ghi file và dung lượng đĩa.

### 7.4. Không dùng exit code như bằng chứng duy nhất

Exit code là một tín hiệu hữu ích cho service manager và pipeline, nhưng không đủ để xác định nguyên nhân:

- `0` thường biểu thị kết thúc thành công.
- Mã khác `0` có thể do ứng dụng chủ động gọi `System.exit`, launcher, lỗi khởi chạy hoặc một quy ước nội bộ.
- Process bị signal có thể được shell biểu diễn bằng mã đặc thù, thường theo quy ước `128 + signal` trên một số shell Unix.
- Windows có quy tắc exit status khác; không nên diễn giải mã Unix theo cùng cách.

Hãy đối chiếu exit code với log JVM, log ứng dụng, sự kiện hệ điều hành và trạng thái orchestrator.

## 8. Quy trình phân loại một lần tiến trình Java kết thúc

Khi nhận báo cáo “ứng dụng tự tắt”, hãy thu thập bằng chứng theo thứ tự:

### Bước 1: Xác định process có kết thúc hay chỉ ngừng phục vụ

Kiểm tra PID, service status, health check và log. Ứng dụng có thể vẫn sống nhưng server thread đã dừng hoặc listener không còn nhận kết nối.

### Bước 2: Ghi nhận thời điểm và exit status

Lấy timestamp từ service manager, container/orchestrator và ứng dụng. Ghi lại exit code hoặc thông tin signal nếu có. Tránh suy luận nguyên nhân chỉ từ một mã số.

### Bước 3: Tìm dấu hiệu orderly shutdown

Tìm log như:

- Bắt đầu dừng nhận request.
- Bắt đầu drain request hoặc message.
- Shutdown hook được gọi.
- Executor và connection pool đã đóng.
- Framework báo context stopped.
- Ứng dụng ghi thông báo kết thúc cuối cùng.

Nếu các bước này xuất hiện theo trình tự hợp lý, khả năng cao JVM đã đi qua orderly shutdown. Tuy nhiên, log cuối cùng có thể bị mất nếu chưa flush hoặc tiến trình bị dừng ngay sau đó.

### Bước 4: Tìm bằng chứng forced termination

Kiểm tra:

- Orchestrator có hết grace period và force kill không?
- Quản trị viên hoặc script có gửi kill signal không?
- Kernel có ghi nhận OOM killer kết thúc process không?
- Service manager có báo timeout, restart policy hoặc stop timeout không?
- Có khoảng trống đột ngột trong log mà không có shutdown sequence không?

Trên Linux, cần phân biệt Java heap `OutOfMemoryError` với kernel OOM killer. Kernel OOM killer có thể kết thúc process trực tiếp, thường không có Java exception hoặc shutdown hook. Kiểm tra kernel/system logs và sự kiện container để xác nhận.

### Bước 5: Tìm bằng chứng native crash

Tìm `hs_err_pid*.log`, core dump/minidump, thông báo `SIGSEGV`, `SIGBUS`, `EXCEPTION_ACCESS_VIOLATION`, `Problematic frame` hoặc lỗi native library. Nếu có, đối chiếu thư viện và phiên bản JDK được nêu trong báo cáo.

### Bước 6: Tái hiện và thu thập dữ liệu có mục tiêu

Nếu nghi ngờ JNI hoặc thư viện native, tạo kịch bản tái hiện nhỏ nhất và thử so sánh với phiên bản thư viện/JDK khác trong môi trường kiểm soát. Nếu nghi shutdown treo, lấy nhiều thread dump khi process còn sống. Nếu nghi runtime hoặc GC, bật JFR/GC log theo kế hoạch quan sát trước lần tái hiện.

## 9. Ví dụ phân tích ba tình huống

### Tình huống A: Service dừng và log ghi đủ cleanup

Log:

```text
10:00:00.100 Received stop request
10:00:00.110 Stop accepting new requests
10:00:01.400 In-flight requests drained
10:00:01.450 Executor terminated
10:00:01.500 Database pool closed
10:00:01.510 Shutdown complete
```

Diễn giải: service có vẻ đã nhận yêu cầu stop và thực hiện cleanup. Cần đối chiếu thêm exit code và trạng thái service manager để xác nhận tiến trình kết thúc bình thường.

### Tình huống B: Không có log shutdown, orchestrator báo force kill

Sự kiện triển khai cho thấy process nhận yêu cầu stop, không kết thúc trong grace period và sau đó bị buộc dừng.

Diễn giải: đây là forced termination. Tìm nguyên nhân shutdown kéo dài bằng thread dump nếu còn cơ hội tái hiện; kiểm tra request drain, executor, hook, network timeout và deadlock. Không kỳ vọng shutdown hook đã hoàn tất ở lần dừng bị force kill.

### Tình huống C: Fatal error log chỉ ra native frame

Fatal error log có thông tin tương tự:

```text
# A fatal error has been detected by the Java Runtime Environment
# SIGSEGV (0xb) at pc=...
# Problematic frame:
# C  [libnativecodec.so+...]
```

Diễn giải: JVM báo một fatal signal với problematic frame trong native library. Đây là bằng chứng cần điều tra thư viện `libnativecodec.so`, ABI, JNI contract và dữ liệu đầu vào. Tuy nhiên, cần phân tích core dump và stack liên quan để xác định root cause; dòng problematic frame không luôn chứng minh lỗi bắt đầu chính xác ở đó.

## 10. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| `main` return thì JVM dừng ngay | Non-daemon thread còn sống có thể giữ JVM tiếp tục chạy. |
| Shutdown hook luôn chạy khi process kết thúc | Hook chỉ chạy trong orderly shutdown mà JVM có cơ hội thực hiện. |
| `finally` bảo đảm cleanup khi bị kill | Forced termination, mất điện hoặc native crash có thể bỏ qua `finally`. |
| `System.exit` chỉ dừng thread gọi | Nó yêu cầu kết thúc toàn bộ JVM qua shutdown sequence. |
| `Runtime.halt` giống `System.exit` | `halt` bỏ qua shutdown hooks và quy trình shutdown thông thường. |
| Java exception là native crash | Exception Java và lỗi truy cập bộ nhớ native là hai loại sự cố khác nhau. |
| Có `hs_err_pid` là chắc chắn do JNI | Lỗi có thể ở JVM, JIT, thư viện native hoặc tương tác nền tảng; cần phân tích thêm. |
| Exit code khác 0 chứng minh process bị crash | Ứng dụng có thể chủ động trả mã khác 0 khi kết thúc có kiểm soát. |
| Shutdown hook là nơi lưu mọi dữ liệu quan trọng | Hook là best-effort; dữ liệu quan trọng cần được ghi bền vững trong lúc ứng dụng hoạt động. |

## 11. Checklist vận hành và điều tra

**Trước khi triển khai**

- Định nghĩa mã exit code và cách service manager diễn giải.
- Có lifecycle callback để ngừng nhận request và drain công việc.
- Đăng ký shutdown hook đơn giản, có timeout và không phụ thuộc thứ tự hook khác.
- Kiểm tra executor, connection pool và client có thể dừng an toàn.
- Đặt grace period đủ dài nhưng hữu hạn.
- Bảo đảm log và dữ liệu nghiệp vụ quan trọng được lưu bền vững trước shutdown.
- Cấu hình nơi lưu fatal error log và quyền ghi.
- Xem xét core dump/minidump và chính sách bảo vệ dữ liệu nhạy cảm.
- Với ứng dụng có JNI, quản lý phiên bản native library theo OS/CPU.

**Khi sự cố xảy ra**

- Ghi PID, timestamp, exit code và signal nếu có.
- Thu thập log ứng dụng, service manager, container và hệ điều hành.
- Tìm shutdown hook/lifecycle log để nhận diện orderly shutdown.
- Tìm bằng chứng timeout, force kill hoặc OOM killer.
- Tìm `hs_err_pid*.log`, core dump hoặc minidump khi nghi native crash.
- Nếu process còn sống nhưng shutdown treo, lấy `jcmd <pid> Thread.print -l`.
- Nếu cần bối cảnh trước sự cố, kiểm tra JFR recording và GC log đã lưu.
- Không kết luận chỉ dựa vào việc thiếu log cuối cùng hoặc một exit code.

## 12. Ghi nhớ

Kết thúc có kiểm soát là đường đi mà JVM có thể chạy shutdown hooks và cho ứng dụng cơ hội đóng tài nguyên. Bị buộc dừng là khi hệ điều hành hoặc công cụ quản lý process chấm dứt tiến trình trước khi cleanup hoàn tất. Native crash là lỗi nghiêm trọng trong JVM hoặc mã native, thường cần fatal error log và dump để điều tra.

Trong vận hành, hãy thiết kế graceful shutdown ở cấp ứng dụng, đặt timeout phù hợp với grace period, và lưu dữ liệu quan trọng theo cơ chế bền vững khi ứng dụng còn hoạt động. Khi tiến trình biến mất, phân loại bằng log shutdown, exit status, sự kiện OS/orchestrator, `hs_err_pid` và dump. Việc phân biệt đúng ba kiểu kết thúc giúp tránh nhầm một lần dừng bình thường với lỗi runtime, đồng thời hướng điều tra đến đúng tầng Java, JVM, native hay hệ điều hành.
