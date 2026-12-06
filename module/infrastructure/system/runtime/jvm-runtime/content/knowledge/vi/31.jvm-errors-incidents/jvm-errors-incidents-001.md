# Phân biệt ngoại lệ ứng dụng, VirtualMachineError và lỗi tiến trình

## 1. Vì sao cần phân loại đúng lỗi JVM?

Khi một dịch vụ Java gặp sự cố, log có thể hiển thị exception, `OutOfMemoryError`, thông báo fatal error hoặc chỉ ghi nhận rằng process đã biến mất. Các hiện tượng này có mức độ và cách xử lý rất khác nhau.

Ba nhóm cần phân biệt:

1. **Ngoại lệ ứng dụng:** lỗi phát sinh trong logic hoặc tương tác nghiệp vụ, thường được biểu diễn bằng `Exception` hoặc một subclass của nó. Ứng dụng có thể xử lý, retry, trả lỗi cho caller hoặc kết thúc riêng tác vụ bị lỗi.
2. **Lỗi thuộc `VirtualMachineError`:** báo hiệu JVM gặp điều kiện nghiêm trọng trong khả năng thực thi, ví dụ hết bộ nhớ hoặc tràn stack. Đây là `Error` trong hệ thống kiểu Java và thường không an toàn để tiếp tục xử lý như lỗi nghiệp vụ thông thường.
3. **Lỗi ở cấp tiến trình/hệ điều hành:** JVM process bị crash, bị kill, bị OOM killer/container runtime kết thúc, nhận tín hiệu dừng cưỡng bức hoặc chủ động thoát. Sự kiện này có thể xảy ra mà không có Java exception nào được ném ra.

Không thể kết luận process đã chết chỉ vì có một exception trong log. Ngược lại, process có thể bị kill mà không có stack trace Java. Chẩn đoán đúng phải kết hợp exception type, thread, JVM fatal log, exit status, OS/container events và timeline.

## 2. Vị trí của Exception và Error trong hệ thống kiểu Java

Các đối tượng có thể được ném trong Java đều bắt nguồn từ `Throwable`:

```text
java.lang.Object
  └── java.lang.Throwable
      ├── java.lang.Error
      │   ├── VirtualMachineError
      │   │   ├── OutOfMemoryError
      │   │   ├── StackOverflowError
      │   │   ├── InternalError
      │   │   └── UnknownError
      │   ├── LinkageError
      │   ├── AssertionError
      │   └── ...
      └── java.lang.Exception
          ├── RuntimeException
          │   ├── NullPointerException
          │   ├── IllegalArgumentException
          │   └── ...
          └── checked exceptions
              ├── IOException
              ├── SQLException
              └── ...
```

Sơ đồ chỉ nêu một số nhánh phổ biến. `VirtualMachineError` là một nhánh con của `Error`; nó không đồng nghĩa với mọi `Error`, và cũng không đồng nghĩa với mọi lỗi khiến process kết thúc.

### 2.1. Ngoại lệ ứng dụng

`Exception` biểu diễn các tình huống mà ứng dụng có thể dự kiến và xử lý theo hợp đồng. Ví dụ:

- `IOException`: lỗi đọc/ghi hoặc giao tiếp I/O.
- `SQLException`: lỗi từ database driver hoặc câu lệnh SQL.
- `TimeoutException`: thao tác vượt quá thời gian chờ.
- `IllegalArgumentException`: đầu vào không hợp lệ.
- `NullPointerException`: code truy cập reference null.
- `NumberFormatException`: chuỗi không thể chuyển thành số.

Một số exception là checked exception, buộc code khai báo hoặc bắt; `RuntimeException` là unchecked exception. Cả hai đều là exception, và việc chúng có thể khôi phục được hay không phụ thuộc ngữ cảnh nghiệp vụ.

Ví dụ:

```java
try {
    Order order = orderRepository.findById(orderId);
    paymentService.charge(order);
} catch (PaymentDeclinedException e) {
    return PaymentResult.declined(e.getReason());
} catch (SQLException e) {
    throw new OrderPersistenceException("Cannot load order", e);
}
```

Ở đây, từ chối thanh toán có thể là kết quả nghiệp vụ cần trả về; lỗi database có thể được chuyển thành exception ở tầng ứng dụng để xử lý tại boundary phù hợp.

### 2.2. `Error` không phải lúc nào cũng làm JVM process chết

`Error` thường biểu thị vấn đề nghiêm trọng hơn exception nghiệp vụ hoặc điều kiện mà ứng dụng thông thường không nên cố xử lý. Tuy nhiên, `Error` vẫn là một đối tượng `Throwable` được ném trong luồng Java. Một số loại `Error`, chẳng hạn `LinkageError` hoặc `AssertionError`, có thể chỉ làm một thao tác hoặc thread thất bại; chúng không tự động đồng nghĩa với process termination.

Điểm cần nhớ:

- `Error` là nhánh kiểu Java.
- `VirtualMachineError` là một nhánh con của `Error`.
- Process-level failure là sự kiện của tiến trình/hệ điều hành, không nhất thiết là một `Throwable`.

## 3. Ngoại lệ ứng dụng ảnh hưởng đến thread và process như thế nào?

Một exception được ném trong thread và không được bắt sẽ đi đến uncaught exception handler của thread. Thông thường, thread đó kết thúc sau khi handler được gọi.

Điều này không có nghĩa toàn bộ JVM tự động kết thúc. JVM tiếp tục chạy nếu vẫn còn platform thread non-daemon khác đang hoạt động. Nếu thread `main` kết thúc vì exception nhưng worker non-daemon vẫn chạy, process có thể tiếp tục tồn tại.

Ví dụ:

```java
public class WorkerFailureDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            throw new IllegalStateException("worker failed");
        }, "worker-1");
        worker.start();

        Thread.sleep(500);
        System.out.println("main is still running");
    }
}
```

Exception không được bắt làm `worker-1` kết thúc. Thread `main` vẫn có thể tiếp tục và JVM chỉ kết thúc khi không còn non-daemon thread nào cần giữ process sống hoặc có lệnh kết thúc khác.

### 3.1. Uncaught exception handler

Có thể đăng ký handler toàn cục:

```java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    System.err.printf("uncaught in %s: %s%n",
            thread.getName(), error);
    error.printStackTrace(System.err);
});
```

Handler giúp ghi nhận lỗi của thread không có handler riêng. Nó không tự phục hồi thread đã chết, không tự retry tác vụ và không bảo đảm JVM kết thúc. Cần tránh để handler ném thêm exception hoặc thực hiện I/O không giới hạn trong lúc xử lý lỗi.

### 3.2. Exception trong Executor và Future

Với `ExecutorService`, exception từ task submit qua `submit()` thường được lưu trong `Future`. Nó có thể không xuất hiện như uncaught exception trên worker thread. Caller cần gọi `Future.get()` để nhận `ExecutionException` và xem cause.

```java
Future<String> future = executor.submit(() -> {
    throw new IOException("remote file unavailable");
});

try {
    future.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Ghi nhận hoặc xử lý lỗi gốc theo hợp đồng task.
}
```

Với `CompletableFuture`, lỗi thường được biểu diễn bằng exceptional completion và cần quan sát qua `join()`, `get()`, `handle()`, `whenComplete()` hoặc pipeline xử lý tương ứng.

## 4. `VirtualMachineError` là gì?

`VirtualMachineError` là lớp lỗi cho biết JVM gặp sự cố nghiêm trọng khi thực hiện. Các subclass phổ biến gồm:

- `OutOfMemoryError`.
- `StackOverflowError`.
- `InternalError`.
- `UnknownError`.

Ứng dụng thường không thể đảm bảo tiếp tục hoạt động đúng sau các lỗi này. Một `VirtualMachineError` có thể được ném trong một thread; việc JVM còn sống hay không phụ thuộc loại lỗi, trạng thái runtime, cấu hình và hành vi sau đó. Không nên dựa vào khả năng process tiếp tục để thiết kế recovery nghiệp vụ.

### 4.1. OutOfMemoryError

`OutOfMemoryError` xuất hiện khi JVM hoặc một thành phần liên quan không thể đáp ứng yêu cầu cấp phát bộ nhớ. Thông báo cụ thể giúp xác định vùng nhớ có vấn đề.

| Thông báo thường gặp | Khu vực/nguyên nhân cần xem xét |
|---|---|
| `Java heap space` | Không thể cấp phát object/array trong Java heap; có thể do live set lớn, allocation burst hoặc heap quá nhỏ |
| `GC overhead limit exceeded` | GC dành phần lớn thời gian thu gom nhưng thu hồi rất ít heap theo heuristic của HotSpot |
| `Metaspace` | Không đủ native memory cho class metadata hoặc chạm giới hạn Metaspace |
| `Compressed class space` | Hết vùng compressed class space theo cấu hình/runtime |
| `Direct buffer memory` | Không cấp phát được direct buffer theo giới hạn hoặc khả năng native memory hiện có |
| `unable to create native thread` | Không tạo được thread do giới hạn OS/container, native memory, process/thread limit hoặc tài nguyên hệ thống |
| `Requested array size exceeds VM limit` | Kích thước array yêu cầu vượt giới hạn mà VM hỗ trợ |

Không phải mọi OOME đều là heap leak. Ví dụ, `unable to create native thread` cần kiểm tra số thread, `ulimit`, cgroup PID limit, stack reservation và native memory; tăng `-Xmx` có thể làm tình hình tệ hơn.

### 4.2. StackOverflowError

`StackOverflowError` thường xảy ra khi một thread dùng hết stack, ví dụ recursion không có điều kiện dừng:

```java
static int recurse(int value) {
    return recurse(value + 1);
}
```

Mỗi lần gọi tạo thêm frame; khi stack không còn đủ chỗ, JVM ném `StackOverflowError`. Cần tìm chuỗi gọi đệ quy hoặc call cycle trong stack trace. Tăng `-Xss` đôi khi chỉ trì hoãn lỗi và làm tăng native memory cho mỗi platform thread; không thay thế việc sửa recursion hoặc giới hạn độ sâu.

### 4.3. InternalError và UnknownError

`InternalError` có thể chỉ ra lỗi nội bộ của JVM hoặc điều kiện runtime không mong đợi. `UnknownError` biểu thị lỗi không xác định theo cách phân loại cụ thể hơn. Khi gặp các lỗi này, lưu stack trace, JVM version/vendor/build, flags và log gần thời điểm xảy ra; kiểm tra xem có native crash hoặc fatal error log đi kèm không.

## 5. Không phải mọi Error đều là VirtualMachineError

Một số nhóm Error khác thường gặp:

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| `LinkageError` | `NoClassDefFoundError`, `UnsupportedClassVersionError`, `UnsatisfiedLinkError` | JVM không thể liên kết lớp/thư viện theo yêu cầu; `ClassNotFoundException` là checked exception riêng |
| `ExceptionInInitializerError` | Lỗi trong static initializer | Khởi tạo lớp thất bại; lớp có thể ở trạng thái initialization error |
| `AssertionError` | Điều kiện `assert` thất bại | Giả định trong code không đúng khi assertions được bật |
| `ThreadDeath` | Từ cơ chế dừng thread cũ | Có thể được ném trong thread; không phải `VirtualMachineError` |

`NoClassDefFoundError` là `LinkageError`; `ClassNotFoundException` là checked exception. Hai tên gần nhau nhưng nằm ở nhánh khác nhau và thường xuất hiện trong các tình huống class loading khác nhau.

`UnsatisfiedLinkError` có thể xảy ra khi thiếu native library hoặc symbol. Nó là `LinkageError`, không phải `VirtualMachineError`; tuy nhiên, lỗi bên trong native code sau khi nạp thành công vẫn có thể làm process crash.

## 6. `catch (Throwable)` có nguy hiểm không?

`Throwable` bao gồm cả `Exception` và `Error`. Bắt mọi `Throwable` ở tầng ứng dụng có thể che giấu `VirtualMachineError`, `ThreadDeath` hoặc lỗi nghiêm trọng khác.

Ví dụ không nên dùng làm recovery chung:

```java
try {
    processPayment();
} catch (Throwable t) {
    log.error("failed", t);
    return PaymentResult.failed();
}
```

Nếu lỗi là `OutOfMemoryError`, code xử lý lỗi có thể tiếp tục cấp phát log object, tạo response hoặc ghi vào queue trong lúc JVM đã thiếu bộ nhớ. Điều này có thể khiến tình trạng tệ hơn hoặc tạo kết quả sai.

Nên bắt loại exception cụ thể mà tầng hiện tại có thể xử lý:

```java
try {
    processPayment();
} catch (PaymentDeclinedException e) {
    return PaymentResult.declined(e.getMessage());
} catch (IOException e) {
    throw new PaymentGatewayUnavailableException(e);
}
```

Nếu một boundary rất thấp buộc phải bắt `Throwable` để ghi nhận hoặc cleanup, cần xử lý cẩn thận và không giả định có thể phục hồi. Một chính sách thường dùng là nhận diện `VirtualMachineError`, thực hiện phần cleanup tối thiểu an toàn nếu có thể, rồi ném lại lỗi:

```java
try {
    runTask();
} catch (VirtualMachineError fatal) {
    // Chỉ cleanup tối thiểu, không cấp phát hoặc retry phức tạp.
    throw fatal;
} catch (Exception expected) {
    handleApplicationFailure(expected);
}
```

Đoạn code là minh họa. Không cần thêm catch `VirtualMachineError` ở mọi method; phần lớn ứng dụng nên để lỗi nghiêm trọng truyền lên boundary/runtime phù hợp và có chiến lược vận hành rõ ràng.

## 7. Uncaught VirtualMachineError có làm JVM kết thúc không?

Không có quy tắc đơn giản rằng mọi `VirtualMachineError` đều lập tức kill process. Đây là lỗi được ném trong Java execution; thread hiện tại có thể kết thúc nếu lỗi không được xử lý. JVM có thể tiếp tục chạy trong một số trường hợp, nhưng trạng thái runtime/ứng dụng có thể không còn đáng tin cậy.

Ví dụ:

- `StackOverflowError` ở một worker có thể làm worker đó kết thúc trong khi các thread khác vẫn chạy.
- `OutOfMemoryError` có thể được ném ở một thread khi allocation thất bại; process có thể còn hoạt động nhưng các hoạt động tiếp theo cũng có thể tiếp tục thất bại.
- JVM hoặc ứng dụng có thể được cấu hình để kết thúc khi gặp OOME.
- Một lỗi native/fatal khác có thể làm process crash thay vì được biểu diễn bằng `VirtualMachineError`.

Vì vậy, không nên chỉ dựa vào việc có hay không có dòng `OutOfMemoryError` để xác định process còn sống. Kiểm tra process state, exit status, fatal log và container events.

## 8. Các cờ HotSpot liên quan đến OutOfMemoryError

HotSpot cung cấp một số cờ giúp thu thập bằng chứng hoặc quyết định hành vi khi gặp OOME. Cần kiểm tra cờ có sẵn và hành vi trên đúng JDK/vendor trước khi triển khai.

### 8.1. Tạo heap dump khi có OOME

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java/heapdump.hprof
```

Khi xảy ra OOME phù hợp và JVM còn đủ khả năng tạo dump, heap dump có thể giúp phân tích object graph. Dump cần dung lượng đĩa lớn và có thể chứa dữ liệu nhạy cảm. Đảm bảo thư mục tồn tại, đủ chỗ, quyền ghi đúng và chính sách bảo vệ file.

Heap dump chủ yếu giúp phân tích heap object. Nó không giải thích đầy đủ OOME do native thread, Metaspace, direct buffer hoặc native allocator.

### 8.2. Kết thúc process khi gặp OOME

Một số HotSpot build hỗ trợ:

```bash
-XX:+ExitOnOutOfMemoryError
```

Flag này yêu cầu JVM thoát khi gặp OOME. Nó có thể hữu ích trong môi trường orchestration có supervisor tự khởi động lại instance, nhưng phải hiểu rằng process sẽ mất và request đang chạy có thể thất bại.

### 8.3. Crash JVM khi gặp OOME

Một số HotSpot build hỗ trợ:

```bash
-XX:+CrashOnOutOfMemoryError
```

Flag này yêu cầu JVM tạo fatal error khi gặp OOME. Nó phục vụ một số quy trình thu thập core dump/fatal diagnostics, nhưng tạo crash có chủ đích và cần kế hoạch vận hành rõ ràng.

### 8.4. Chạy command khi gặp OOME

HotSpot có thể hỗ trợ flag `-XX:OnOutOfMemoryError` để chạy command được cấu hình khi OOME xảy ra. Command phải ngắn, an toàn và không phụ thuộc vào tài nguyên đã cạn. Không đưa secret vào command line; xác nhận quoting và quyền thực thi trên OS.

Không bật đồng thời các hành vi exit/crash một cách máy móc. Chọn chính sách theo yêu cầu availability, khả năng restart, nhu cầu forensic và cách nền tảng quản lý process.

## 9. Lỗi ở cấp JVM process và OS

Một process Java có thể kết thúc mà không có Java exception. Các nhóm nguyên nhân phổ biến:

- JVM fatal error hoặc native crash.
- Kernel OOM killer kết thúc process do memory pressure.
- Container runtime dừng container vì vượt memory limit hoặc policy.
- Supervisor/orchestrator chủ động restart hoặc kill process.
- Người vận hành gửi tín hiệu dừng.
- Ứng dụng gọi `System.exit()` hoặc `Runtime.halt()`.
- Máy chủ/VM bị reboot, mất điện hoặc host failure.

### 9.1. Orderly shutdown và tín hiệu dừng

Trên Unix-like systems, `SIGTERM` thường được HotSpot xử lý như yêu cầu shutdown bình thường, cho phép JVM bắt đầu orderly shutdown và chạy shutdown hooks. `SIGINT` cũng có thể được xử lý theo cấu hình/runtime.

`SIGKILL` không thể bị process bắt hoặc xử lý. Khi process nhận `SIGKILL`, shutdown hook không chạy và JVM không có cơ hội flush log hoặc cleanup.

Trên Windows, cơ chế kết thúc process khác Unix signal; một lệnh terminate cưỡng bức có thể kết thúc process mà không chạy Java shutdown hooks.

### 9.2. Exit code không tự giải thích nguyên nhân

Trên Unix shell, status `128 + signal number` thường được dùng để biểu diễn process kết thúc do signal. Vì vậy:

- `137` thường tương ứng `SIGKILL` (128 + 9).
- `143` thường tương ứng `SIGTERM` (128 + 15).

Những giá trị này là quy ước thường gặp, không phải bằng chứng duy nhất cho OOM hoặc nguyên nhân dừng. Exit code `137` có thể do một actor khác gửi SIGKILL; cần đối chiếu cgroup/kernel logs và orchestrator state. Trên Windows hoặc lớp orchestration, cách báo mã thoát có thể khác.

Trong Kubernetes, trạng thái container có thể hiển thị `reason: OOMKilled`; đây là bằng chứng mạnh về container memory kill. Hãy xem thêm `lastState`, restart count, pod events và cgroup metrics.

## 10. JVM fatal error và native crash

Một lỗi native có thể làm JVM dừng đột ngột, ví dụ:

- JNI code ghi vượt vùng nhớ hoặc dùng con trỏ đã giải phóng.
- Native library có race condition hoặc memory corruption.
- Lỗi trong JVM/JIT/GC/runtime native code.
- Lỗi phần cứng hoặc hệ điều hành.
- Native call gây access violation/segmentation fault.

Trong trường hợp HotSpot xử lý được fatal error, JVM thường tạo file `hs_err_pid<PID>.log` ở thư mục làm việc hoặc vị trí được cấu hình. File có thể chứa:

- Signal hoặc exception code gây crash.
- `Problematic frame` để chỉ frame liên quan tại thời điểm crash.
- Thread hiện tại và native/Java stack.
- JVM version, vendor, build, command line và flags.
- Thông tin OS, CPU, memory và loaded libraries.
- Một số thông tin heap, thread và runtime state.

`Problematic frame` là manh mối, không phải kết luận chắc chắn rằng thư viện được nêu là thủ phạm. Memory corruption có thể xảy ra trước đó và chỉ biểu hiện ở một frame khác.

### 10.1. Core dump

Trên hệ điều hành hỗ trợ, core dump có thể lưu trạng thái process tại thời điểm crash để phân tích bằng debugger như `gdb` hoặc công cụ phù hợp. Việc tạo core dump phụ thuộc OS policy, `ulimit`, container security, dung lượng đĩa và cấu hình JVM.

Core dump và `hs_err_pid` có thể chứa dữ liệu nhạy cảm trong memory. Hạn chế quyền truy cập, mã hóa khi lưu/chuyển và tuân thủ thời hạn retention.

### 10.2. Không có `hs_err_pid` không có nghĩa không có crash

Nếu process bị `SIGKILL`, OOM killer hoặc container runtime kill, JVM thường không có cơ hội chạy fatal error handler để ghi `hs_err_pid`. Tương tự, host crash hoặc mất điện có thể không tạo file.

Nếu process biến mất mà không có fatal log, kiểm tra OS/container events, supervisor logs, exit status và host lifecycle.

## 11. So sánh ba nhóm sự cố

| Tiêu chí | Ngoại lệ ứng dụng | `VirtualMachineError` | Process-level failure |
|---|---|---|---|
| Bản chất | `Exception` hoặc lỗi logic/IO nghiệp vụ | Subclass của `Error` do điều kiện JVM nghiêm trọng | Process/OS/container termination hoặc crash |
| Có Java stack trace? | Thường có nếu được log | Thường có nếu lỗi được quan sát/log; có thể thiếu nếu process crash | Không nhất thiết |
| Phạm vi | Một thao tác, task hoặc thread | Thường ảnh hưởng nghiêm trọng đến thread/runtime | Toàn bộ process bị dừng hoặc mất khả năng chạy |
| Có thể catch? | Thường có thể bắt loại cụ thể | Có thể bắt về mặt ngôn ngữ nhưng không nên giả định phục hồi | Không thể catch bằng Java nếu process đã bị OS kill |
| Process có thể tiếp tục? | Thường có | Có thể, nhưng trạng thái có thể không an toàn | Không; process đã kết thúc |
| Bằng chứng chính | Exception type, cause, request/task context | OOME message, stack, GC/native metrics | Exit status, OS/container events, fatal log/core dump |
| Hướng xử lý | Sửa logic, retry có kiểm soát, trả lỗi nghiệp vụ | Bảo toàn bằng chứng, phân tích vùng tài nguyên, cân nhắc restart | Xác định actor/OS reason, khôi phục instance và ngăn tái diễn |

## 12. Quy trình phân loại khi service đột ngột lỗi hoặc biến mất

### Bước 1: xác nhận process còn sống không

Kiểm tra supervisor/orchestrator, PID, restart count và thời điểm process kết thúc. Không bắt đầu bằng giả định rằng log exception cuối cùng là nguyên nhân.

### Bước 2: tìm bằng chứng Java

- Tìm exception stack trace và cause chain.
- Xác định loại exception/error, thread name và request/task liên quan.
- Kiểm tra uncaught exception logs.
- Kiểm tra `OutOfMemoryError`, `StackOverflowError` hoặc các `VirtualMachineError` khác.
- Kiểm tra `hs_err_pid*.log` và core dump nếu có.

### Bước 3: tìm bằng chứng hệ điều hành/container

- Kiểm tra exit status và signal.
- Kiểm tra kernel OOM logs, cgroup `memory.events` hoặc container state.
- Với Kubernetes, xem pod/container `lastState`, `reason`, events và restart count.
- Kiểm tra supervisor/system service logs để biết ai yêu cầu stop/restart.

### Bước 4: đối chiếu JVM version và cấu hình

Ghi lại vendor/build, command line, heap flags, GC selection, direct memory, thread stack, OOME flags và container limits. Cùng một exception message có thể có nguyên nhân khác nhau tùy vùng memory và cấu hình.

### Bước 5: thu thập dữ liệu tương ứng

| Giả thuyết | Bằng chứng nên thu thập |
|---|---|
| Java heap exhaustion | GC log, heap dump, JFR allocation, `jcmd GC.heap_info` |
| Metaspace/class loader growth | Metaspace metrics, class loading stats, heap dump/root path |
| Native/direct memory exhaustion | NMT, BufferPoolMXBean, RSS/PSS, OS mappings |
| Native thread creation failure | Thread dump, thread count, PID limits, `ulimit`, cgroup PID/memory |
| Stack overflow | Stack trace, recursion/call cycle, `-Xss` và code path |
| Native crash | `hs_err_pid`, core dump, native library/build/symbols |
| OS/container kill | Exit status, kernel/cgroup/orchestrator events |

### Bước 6: xác định hành vi phục hồi

Quyết định nên tiếp tục, dừng task, restart process hoặc fail fast dựa trên loại lỗi và tính toàn vẹn dữ liệu. Không retry vô hạn một thao tác gây OOME hoặc native crash. Với lỗi nghiệp vụ tạm thời, retry cần có giới hạn, backoff, idempotency và timeout.

## 13. Một số lệnh hỗ trợ điều tra

Các lệnh sau là ví dụ; thay PID và đường dẫn theo môi trường thực tế.

Xác định JVM:

```bash
jcmd -l
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags
```

Kiểm tra heap/GC:

```bash
jcmd 18420 GC.heap_info
jcmd 18420 GC.class_histogram
```

Thu thread dump:

```bash
jcmd 18420 Thread.print -l > /tmp/threads.txt
```

Ghi JFR trong cửa sổ ngắn:

```bash
jcmd 18420 JFR.start name=incident settings=profile duration=120s filename=/tmp/incident.jfr
```

Kiểm tra container cgroup v2 nếu có quyền truy cập:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Các lệnh `jcmd` cần attach được vào target JVM. Nếu process đã chết, không thể dùng attach để hỏi trạng thái runtime đã mất; hãy dùng log, dump và OS evidence đã được ghi trước đó.

## 14. Thiết kế logging và monitoring để không mất bằng chứng

Một hệ thống production nên lưu đủ context để phân loại sự cố:

- Exception class, cause chain, stack trace và correlation/request ID phù hợp.
- Thread name và task/request context.
- JVM vendor/version/build và flags quan trọng.
- Heap, Metaspace, direct buffer, thread count và GC metrics.
- Process CPU, RSS/PSS và container memory/PID metrics.
- Restart count, exit status, termination reason và timestamp.
- JFR continuous recording hoặc GC log khi yêu cầu vận hành cần dữ liệu lịch sử.

Không ghi password, token, session cookie hoặc payload nhạy cảm trong exception message hay diagnostic metadata. Heap dump, core dump, JFR và thread dump có thể chứa dữ liệu nội bộ; cần kiểm soát quyền và retention.

### 14.1. Phân biệt alert theo symptom

- **Exception rate tăng nhưng process còn sống:** xem lỗi nghiệp vụ, dependency và thread/task failure.
- **OOME xuất hiện nhưng process còn sống:** xem loại OOME, vùng memory, thread tiếp tục hoạt động và chính sách fail-fast.
- **Process restart không có Java stack trace:** xem exit status, OOMKilled, signal và supervisor logs.
- **Fatal error log xuất hiện:** kiểm tra problematic frame, native stack, JVM build và thư viện liên quan.
- **Container restart kèm memory event:** xác định cgroup limit, RSS và native/heap breakdown.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi exception đều làm JVM chết | Exception không bắt thường chỉ kết thúc thread; JVM có thể tiếp tục nếu còn non-daemon threads |
| Mọi `Error` đều là `VirtualMachineError` | `LinkageError`, `AssertionError` và `ThreadDeath` là các nhánh khác |
| Mọi `VirtualMachineError` lập tức kill process | Nó được ném trong Java execution; process có thể còn sống nhưng không nên giả định recovery an toàn |
| `OutOfMemoryError` luôn là Java heap leak | Có thể do Metaspace, direct buffer, native thread, array limit hoặc native memory |
| `unable to create native thread` cần tăng `-Xmx` | Cần xem thread/PID limits, stack và native memory; tăng heap có thể làm giảm headroom |
| Bắt `Throwable` rồi trả lỗi là recovery tốt | Có thể che giấu lỗi nghiêm trọng và tiếp tục trong trạng thái không an toàn |
| Uncaught exception ở thread bất kỳ làm process thoát | Thread đó kết thúc; JVM chỉ tự shutdown khi không còn non-daemon thread hoặc có lệnh kết thúc |
| Không có `hs_err_pid` nghĩa là JVM không crash | SIGKILL/OOM kill có thể không cho JVM cơ hội ghi fatal log |
| Exit code 137 luôn chứng minh OOM | Thường biểu diễn SIGKILL trên Unix convention; phải đối chiếu kernel/container events |
| Shutdown hook luôn chạy khi process kết thúc | Hook không chạy khi SIGKILL, halt, crash hoặc host mất điện |
| `LinkageError` là lỗi native crash | Đây là Java Error về linking; native crash là sự kiện process/runtime khác |

## 16. Tự kiểm tra kiến thức

1. Phân biệt `Exception`, `Error`, `VirtualMachineError` và process-level failure.
2. Vì sao uncaught exception trong worker thread không nhất thiết làm JVM kết thúc?
3. Exception từ `ExecutorService.submit()` được quan sát qua `Future` như thế nào?
4. Những subclass phổ biến nào thuộc `VirtualMachineError`?
5. Phân biệt `Java heap space`, `Metaspace`, `Direct buffer memory` và `unable to create native thread`.
6. Vì sao `StackOverflowError` thường liên quan recursion/call depth và tại sao tăng `-Xss` không phải lúc nào cũng là giải pháp?
7. `LinkageError` khác `VirtualMachineError` ra sao?
8. Vì sao không nên catch `Throwable` để tiếp tục xử lý như lỗi nghiệp vụ?
9. Phân biệt `ExitOnOutOfMemoryError`, `CrashOnOutOfMemoryError` và `HeapDumpOnOutOfMemoryError`.
10. Tại sao SIGKILL/OOM killer có thể không tạo Java stack trace hoặc `hs_err_pid`?
11. Exit code 137 và trạng thái Kubernetes `OOMKilled` cung cấp bằng chứng gì, và giới hạn của chúng là gì?
12. Xây dựng quy trình phân loại khi JVM process biến mất mà không có exception log.

## 17. Ghi nhớ

Ngoại lệ ứng dụng là lỗi ở tầng Java có thể được xử lý theo hợp đồng nghiệp vụ; uncaught exception thường kết thúc thread chứ không mặc định kết thúc JVM. `VirtualMachineError` như `OutOfMemoryError` và `StackOverflowError` báo hiệu điều kiện runtime nghiêm trọng, không nên được xem như lỗi có thể retry tùy tiện. Process-level failure xảy ra khi JVM crash, OS/container kill hoặc tiến trình được yêu cầu thoát; nó có thể không tạo Java exception hay shutdown hook. Khi phân loại, hãy xác minh process state, exception type, thread, JVM fatal log, exit status, kernel/cgroup events và cấu hình OOME. Thu thập heap dump, JFR, GC log, thread dump, NMT hoặc core dump theo đúng giả thuyết, đồng thời bảo vệ dữ liệu nhạy cảm trong artifact.
