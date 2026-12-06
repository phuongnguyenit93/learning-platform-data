# `Runtime.getRuntime()` và các khả năng quan sát, điều khiển tiến trình

## 1. `Runtime` là gì?

`java.lang.Runtime` đại diện cho môi trường runtime gắn với tiến trình Java hiện tại. Lớp này cung cấp một số thao tác để quan sát tài nguyên JVM, yêu cầu garbage collection, đăng ký hành động khi JVM shutdown, khởi chạy tiến trình con và nạp thư viện native.

Ứng dụng lấy đối tượng Runtime hiện tại bằng:

```java
Runtime runtime = Runtime.getRuntime();
```

`getRuntime()` trả về đối tượng Runtime gắn với JVM đang chạy. Đây là điểm truy cập tới runtime của tiến trình hiện tại, không phải API để tạo một JVM mới hoặc điều khiển mọi tiến trình trên máy.

Các khả năng chính:

- Quan sát heap thông qua `freeMemory()`, `totalMemory()` và `maxMemory()`.
- Xem số bộ xử lý mà JVM hiện nhận diện qua `availableProcessors()`.
- Gửi yêu cầu GC bằng `gc()`.
- Đăng ký shutdown hook và yêu cầu JVM thoát.
- Khởi chạy tiến trình hệ điều hành bằng `exec()`.
- Nạp thư viện native bằng `load()` hoặc `loadLibrary()`.

`Runtime` là một API cấp thấp. Với nhiều nhu cầu hiện đại, nên kết hợp nó với `java.lang.management`, `ProcessBuilder`, `ProcessHandle`, JFR và các công cụ vận hành phù hợp.

## 2. Quan sát bộ nhớ heap

Ba phương thức thường được dùng nhất:

| Phương thức | Ý nghĩa |
|---|---|
| `freeMemory()` | Ước lượng dung lượng còn trống trong heap hiện tại |
| `totalMemory()` | Dung lượng heap JVM hiện đang có |
| `maxMemory()` | Mức heap tối đa JVM sẽ cố gắng sử dụng |

Ví dụ:

```java
public class RuntimeMemoryDemo {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long free = runtime.freeMemory();
        long total = runtime.totalMemory();
        long max = runtime.maxMemory();
        long used = total - free;

        System.out.printf("heap used:      %d MiB%n", toMiB(used));
        System.out.printf("heap free:      %d MiB%n", toMiB(free));
        System.out.printf("heap committed: %d MiB%n", toMiB(total));
        System.out.printf("heap max:       %d MiB%n", toMiB(max));
    }

    private static long toMiB(long bytes) {
        return bytes / (1024 * 1024);
    }
}
```

`totalMemory() - freeMemory()` là một ước lượng đơn giản cho heap đang được sử dụng tại thời điểm đọc. Các giá trị có thể thay đổi ngay sau đó do cấp phát object, GC hoặc heap expansion/contraction.

### 2.1. Phân biệt used, free, committed và max

Giả sử một lần đo trả về:

| Metric | Giá trị giả định | Diễn giải |
|---|---:|---|
| `totalMemory()` | 900 MiB | Heap JVM hiện có/đã commit |
| `freeMemory()` | 250 MiB | Phần trống ước lượng trong heap hiện tại |
| `total - free` | 650 MiB | Phần heap đang được dùng theo phép tính đơn giản |
| `maxMemory()` | 1500 MiB | Mức heap tối đa JVM sẽ cố gắng sử dụng |

Heap có thể tăng từ 900 MiB lên gần 1500 MiB khi cần, tùy collector và cấu hình. Vì vậy, `freeMemory()` thấp không tự động có nghĩa JVM sắp hết khả năng cấp phát; JVM có thể còn mở rộng heap.

Ngược lại, `freeMemory()` cao không chứng minh tiến trình còn nhiều RAM vật lý. Các giá trị này chỉ mô tả heap, không tính đầy đủ Metaspace, thread stacks, code cache, direct buffers, JNI/FFM và native libraries.

### 2.2. Không dùng `Runtime` để đo toàn bộ process memory

`Runtime` không cung cấp RSS, PSS, native memory tổng hoặc container memory. Nếu heap ổn định nhưng RSS tăng, cần kết hợp:

- `MemoryMXBean` và `MemoryPoolMXBean` cho heap/non-heap pool.
- Native Memory Tracking (NMT) nếu JVM được bật NMT từ lúc khởi động.
- `BufferPoolMXBean` cho direct/mapped buffer pool.
- OS metrics như `/proc/PID/smaps_rollup`, Process Explorer hoặc VMMap.
- cgroup metrics trong container.

Không suy ra native memory bằng cách lấy RSS trừ `totalMemory()`. Các metric có cách tính khác nhau và có thể bao gồm reserved, shared hoặc non-resident mappings.

## 3. Quan sát số bộ xử lý khả dụng

`availableProcessors()` trả về số bộ xử lý mà JVM hiện nhận diện là có thể sử dụng:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("available processors=" + processors);
```

Giá trị này hữu ích khi chọn mức parallelism cho executor hoặc workload CPU-bound. Tuy nhiên, không nên xem nó là số core vật lý cố định:

- JVM có thể chạy trong container với CPU quota hoặc cpuset giới hạn.
- Cấu hình JVM như `-XX:ActiveProcessorCount` có thể ảnh hưởng số CPU được JVM dùng trong ergonomics.
- Runtime hoặc môi trường có thể thay đổi số processor khả dụng trong vòng đời tiến trình.
- Số CPU khả dụng không phản ánh trực tiếp mức tải CPU hiện tại.

Ví dụ dùng để cấu hình pool CPU-bound:

```java
int parallelism = Runtime.getRuntime().availableProcessors();
ExecutorService cpuPool = Executors.newFixedThreadPool(parallelism);
```

Đây chỉ là điểm khởi đầu. Kích thước phù hợp còn phụ thuộc tỷ lệ CPU-bound/I/O-bound, thời gian tác vụ, quota container và các luồng khác trong tiến trình. Với tác vụ chờ I/O, virtual thread có thể phù hợp hơn; với tác vụ CPU-bound, tạo số worker lớn hơn số CPU không tự làm tăng throughput.

## 4. Yêu cầu garbage collection bằng `gc()`

`Runtime.gc()` yêu cầu JVM thực hiện nỗ lực thu hồi object không còn được sử dụng:

```java
Runtime.getRuntime().gc();
```

Phương thức này có ngữ nghĩa **request/best effort**. JVM không cam kết mọi object không còn reachable sẽ được thu hồi ngay tại thời điểm gọi, cũng không cam kết một thuật toán hoặc một chu kỳ GC cụ thể.

`System.gc()` là API quen thuộc khác để yêu cầu cùng loại hành động. Trong thực tế, việc explicit GC có thể:

- Kích hoạt một chu kỳ GC hoặc một hành động tương ứng tùy collector/JVM.
- Tạo pause hoặc công việc GC bổ sung.
- Làm thay đổi latency và throughput.
- Bị bỏ qua hoặc hạn chế nếu runtime được cấu hình như `-XX:+DisableExplicitGC`.

Không nên gọi `Runtime.gc()` sau mỗi request hoặc sau mỗi lần tạo object. GC vốn được thiết kế để tự quản lý heap dựa trên áp lực cấp phát và chính sách collector.

### 4.1. Khi nào explicit GC có thể hữu ích?

Trong ứng dụng thông thường, rất hiếm khi cần gọi explicit GC. Một số công cụ quản trị hoặc thí nghiệm có thể dùng nó để yêu cầu GC trước/sau một phép đo, nhưng cần hiểu rõ tác động và điều kiện runtime.

Nếu đang điều tra memory leak, gọi GC không giải quyết được đường reference giữ object. Object vẫn reachable từ GC root sẽ không được thu hồi chỉ vì gọi `gc()`.

### 4.2. Đo heap trước và sau GC

Có thể viết thí nghiệm quan sát đơn giản:

```java
static void printHeap(String label) {
    Runtime r = Runtime.getRuntime();
    long used = r.totalMemory() - r.freeMemory();
    System.out.printf("%s: used=%d MiB, total=%d MiB, max=%d MiB%n",
            label,
            used / (1024 * 1024),
            r.totalMemory() / (1024 * 1024),
            r.maxMemory() / (1024 * 1024));
}

printHeap("before request");
Runtime.getRuntime().gc();
printHeap("after request");
```

Đây không phải phép đo chính xác lượng object đã thu hồi: GC có thể chạy concurrent, heap committed có thể thay đổi và object có thể tiếp tục được giữ bởi reference. Với phân tích chuyên sâu, dùng GC log, JFR và heap dump.

## 5. Shutdown của JVM và shutdown hook

Một ứng dụng có thể cần thực hiện công việc cuối cùng khi JVM shutdown, ví dụ đóng service, flush log hoặc dừng worker. `Runtime` cung cấp shutdown hook để đăng ký thread sẽ chạy khi JVM bắt đầu quá trình shutdown bình thường.

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("JVM is shutting down");
    flushApplicationLogs();
}, "application-shutdown-hook"));
```

Shutdown hook là một thread được JVM khởi chạy trong giai đoạn shutdown. Nó không phải callback được gọi sau khi tiến trình đã kết thúc.

### 5.1. Những tình huống bắt đầu orderly shutdown

Orderly shutdown có thể bắt đầu khi:

- Tất cả platform thread non-daemon đã kết thúc và JVM không còn lý do tiếp tục chạy.
- Ứng dụng gọi `System.exit(status)` hoặc `Runtime.getRuntime().exit(status)`.
- JVM nhận tín hiệu hoặc sự kiện hệ điều hành được runtime xử lý như yêu cầu shutdown bình thường.

Khi shutdown bắt đầu, JVM khởi chạy các shutdown hook đã đăng ký. Sau khi các hook hoàn tất, JVM thực hiện các bước kết thúc tiến trình theo runtime.

### 5.2. Thứ tự chạy hook không được bảo đảm

Nhiều hook có thể chạy đồng thời. JVM không bảo đảm thứ tự đăng ký cũng là thứ tự thực thi. Vì vậy:

- Không để hook A phụ thuộc vào việc hook B chắc chắn chạy trước.
- Nếu cần thứ tự cleanup, hãy tạo một hook điều phối duy nhất hoặc shutdown coordinator có thứ tự rõ ràng.
- Không giữ lock toàn cục trong hook nếu hook khác cũng cần lock đó.
- Giữ công việc shutdown hữu hạn và có timeout ở tầng ứng dụng nếu phù hợp.

Nếu một hook không kết thúc, quá trình orderly shutdown có thể bị treo. JVM không tự động bảo đảm mọi hook sẽ hoàn tất trong một khoảng thời gian cố định.

### 5.3. Đăng ký và gỡ shutdown hook

`addShutdownHook(Thread hook)` đăng ký hook. Thread phải ở trạng thái `NEW` và chỉ được đăng ký một lần. Có thể gỡ một hook chưa chạy bằng:

```java
Thread hook = new Thread(this::cleanup, "cleanup-hook");
Runtime runtime = Runtime.getRuntime();

runtime.addShutdownHook(hook);

// Nếu ứng dụng tự cleanup trước shutdown và không cần hook nữa:
boolean removed = runtime.removeShutdownHook(hook);
```

`removeShutdownHook()` trả về `true` nếu hook được gỡ thành công, `false` nếu thread đó không phải hook đã đăng ký. Nếu shutdown đã bắt đầu, việc thêm/gỡ hook có thể ném `IllegalStateException`. Không thể gỡ một hook đã chạy hoặc đang chạy.

### 5.4. Shutdown hook không thay thế cleanup bình thường

Hook chỉ là lớp bảo vệ cuối cùng khi JVM shutdown bình thường. Ứng dụng nên đóng resource ngay khi không còn dùng:

```java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
```

Không dựa vào shutdown hook để đóng mọi file/socket/transaction sau mỗi request. Hook không chạy trong mọi tình huống kết thúc tiến trình, và cleanup có thể thất bại nếu phụ thuộc dịch vụ đã dừng.

## 6. `exit()` và `halt()` khác nhau thế nào?

Hai phương thức đều có thể kết thúc JVM hiện tại, nhưng ngữ nghĩa rất khác:

| API | Hành vi |
|---|---|
| `Runtime.exit(status)` | Bắt đầu orderly shutdown; các shutdown hook được chạy |
| `System.exit(status)` | Ủy quyền cho cơ chế exit của Runtime; cũng bắt đầu orderly shutdown |
| `Runtime.halt(status)` | Dừng JVM cưỡng bức; không chạy shutdown hook và bỏ qua các bước cleanup bình thường |

Ví dụ:

```java
Runtime.getRuntime().exit(1);
```

Ứng dụng thường dùng `System.exit(status)` ở điểm điều phối cấp cao hơn nếu thật sự cần kết thúc JVM. Không nên gọi exit tùy tiện từ thư viện dùng chung vì nó kết thúc toàn bộ tiến trình host, không chỉ module đang chạy.

`halt()` là API nguy hiểm hơn, thường chỉ dành cho tình huống cần dừng ngay và chấp nhận bỏ qua cleanup. Nó có thể làm mất dữ liệu chưa flush, không đóng resource và không chạy hook.

### 6.1. Trường hợp hook không chạy

Shutdown hook không được bảo đảm chạy nếu tiến trình bị kết thúc cưỡng bức bởi:

- `Runtime.halt()`.
- OS kill không được JVM xử lý như orderly shutdown.
- Container hoặc kernel OOM killer kết thúc tiến trình.
- Máy mất điện hoặc tiến trình crash nghiêm trọng.
- Một số tình huống runtime/native crash.

Do đó, dữ liệu quan trọng cần được ghi bền vững theo transaction/checkpoint trong lúc ứng dụng hoạt động, không chờ đến shutdown hook mới lưu.

## 7. Khởi chạy tiến trình con

`Runtime.exec()` cho phép JVM khởi chạy một chương trình hệ điều hành và trả về đối tượng `Process` để tương tác với tiến trình con.

Ví dụ cơ bản:

```java
String[] command = {"git", "--version"};
Process process = Runtime.getRuntime().exec(command);

int exitCode = process.waitFor();
System.out.println("exit code=" + exitCode);
```

Các overload của `exec()` nhận command string hoặc mảng token, có thể kèm environment và working directory. Tuy nhiên, với code mới, `ProcessBuilder` thường rõ ràng và linh hoạt hơn.

### 7.1. Ưu tiên `ProcessBuilder`

```java
ProcessBuilder builder = new ProcessBuilder(
        "git", "status", "--short");
builder.directory(new File("/workspace/project"));
builder.redirectErrorStream(true);

Process process = builder.start();
String output;
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
    output = reader.lines().collect(Collectors.joining("\n"));
}

int exitCode = process.waitFor();
System.out.println(output);
System.out.println("exit code=" + exitCode);
```

`ProcessBuilder` cho phép cấu hình:

- Danh sách executable và argument.
- Working directory bằng `directory(...)`.
- Environment qua `environment()`.
- Redirect stdin/stdout/stderr.
- Gộp stderr vào stdout bằng `redirectErrorStream(true)`.
- Tạo pipeline giữa nhiều process trong các JDK hỗ trợ.

### 7.2. Tránh deadlock khi đọc output

Một tiến trình con có thể ghi rất nhiều dữ liệu vào stdout hoặc stderr. Nếu buffer pipe đầy mà Java không đọc, tiến trình con có thể block; trong khi Java đang chờ `waitFor()`, cả hai bên có thể chờ nhau.

Các cách xử lý:

- Đọc stdout và stderr đồng thời nếu giữ hai stream riêng.
- Dùng `redirectErrorStream(true)` nếu không cần phân biệt hai loại output.
- Redirect output trực tiếp ra file hoặc `ProcessBuilder.Redirect.DISCARD` nếu phù hợp với JDK.
- Đặt timeout cho tiến trình con và hủy nếu quá hạn.

Ví dụ dùng timeout:

```java
Process process = new ProcessBuilder("some-command", "--version")
        .redirectErrorStream(true)
        .start();

boolean completed = process.waitFor(10, TimeUnit.SECONDS);
if (!completed) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

Nếu cần đọc output, phải tiếp tục tiêu thụ stream đồng thời hoặc redirect trước khi chờ. Đóng stream sau khi xử lý để giải phóng tài nguyên.

### 7.3. Không ghép input người dùng thành command string

Không nên xây command bằng cách nối chuỗi có dữ liệu không tin cậy:

```java
// Không an toàn: dữ liệu có thể thay đổi cách phân tích command.
String command = "tool --name " + userInput;
Runtime.getRuntime().exec(command);
```

Hãy truyền executable và từng argument riêng:

```java
List<String> command = List.of(
        "tool", "--name", userInput);
Process process = new ProcessBuilder(command).start();
```

`ProcessBuilder` không tự chạy qua shell theo mặc định; mỗi phần tử là một argument. Nếu chủ động gọi shell như `sh -c` hoặc `cmd /c`, ứng dụng phải tự kiểm soát quoting và input để tránh command injection.

### 7.4. Môi trường và thư mục làm việc

`ProcessBuilder.environment()` trả về map môi trường được truyền cho tiến trình con. Có thể đặt hoặc xóa biến môi trường trước `start()`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.environment().put("APP_MODE", "diagnostic");
builder.directory(new File("/opt/app"));
Process process = builder.start();
```

Không ghi secret vào log command hoặc environment dump. Environment của process con có thể được đọc bởi người có quyền phù hợp trên hệ thống và có thể xuất hiện trong diagnostics.

## 8. Quản lý đối tượng `Process`

Sau khi khởi chạy, `Process` đại diện cho tiến trình con. Một số phương thức quan trọng:

| Phương thức | Công dụng |
|---|---|
| `getInputStream()` | Đọc stdout của tiến trình con |
| `getErrorStream()` | Đọc stderr |
| `getOutputStream()` | Gửi dữ liệu vào stdin của tiến trình con |
| `waitFor()` | Chờ tiến trình kết thúc và trả exit code |
| `waitFor(timeout, unit)` | Chờ tối đa một khoảng thời gian |
| `exitValue()` | Đọc exit code nếu tiến trình đã kết thúc |
| `destroy()` | Yêu cầu kết thúc tiến trình |
| `destroyForcibly()` | Yêu cầu kết thúc cưỡng bức |
| `isAlive()` | Kiểm tra tiến trình còn chạy không |
| `toHandle()` | Lấy `ProcessHandle` tương ứng nếu hỗ trợ |

`destroy()` không bảo đảm tiến trình kết thúc ngay; hãy kiểm tra `isAlive()` hoặc dùng `waitFor(timeout, unit)`. Chỉ dùng `destroyForcibly()` khi đã cân nhắc hậu quả của việc dừng cưỡng bức.

### 8.1. Exit code

Exit code thường dùng `0` để biểu thị thành công, nhưng ý nghĩa cụ thể do chương trình con quy định. Không nên chỉ kiểm tra tiến trình đã kết thúc; hãy kiểm tra cả exit code và output/error.

### 8.2. ProcessHandle và tiến trình con

Từ Java 9, `ProcessHandle` cung cấp API quan sát và thao tác tiến trình ở mức hệ điều hành:

```java
ProcessHandle handle = process.toHandle();

System.out.println("pid=" + handle.pid());
System.out.println("alive=" + handle.isAlive());
handle.info().command().ifPresent(System.out::println);
```

`ProcessHandle.current()` đại diện tiến trình hiện tại. API này có thể cung cấp PID, thông tin command, start instant, CPU duration và quan hệ parent/children tùy nền tảng/quyền truy cập.

Không phải mọi thông tin đều có sẵn trên mọi OS. Các giá trị trong `ProcessHandle.Info` thường là `Optional`; code phải xử lý trường hợp không có dữ liệu.

## 9. Nạp thư viện native

`Runtime` cung cấp:

- `load(String filename)`: nạp thư viện native từ tên file/path tuyệt đối theo yêu cầu API.
- `loadLibrary(String libname)`: nạp thư viện theo tên logic; JVM tìm file theo quy tắc nền tảng và đường dẫn thư viện.

Ví dụ:

```java
System.loadLibrary("compression_native");
```

Trên nền tảng khác nhau, tên file thực tế có thể khác, ví dụ prefix/suffix như `lib...so`, `.dylib` hoặc `.dll`. Dùng `loadLibrary()` giúp tránh hard-code tên file theo một OS.

`System.load()` và `System.loadLibrary()` là cách gọi phổ biến ở mã Java; chúng sử dụng cơ chế nạp native library tương ứng với Runtime.

### 9.1. Các lỗi thường gặp

- `UnsatisfiedLinkError`: không tìm thấy thư viện, thiếu symbol hoặc không thể liên kết native method.
- Kiến trúc không tương thích: ví dụ thư viện 32-bit được nạp vào JVM 64-bit.
- ABI hoặc dependency native không tương thích.
- Native library phụ thuộc một thư viện hệ điều hành khác chưa được cài.
- Cùng một library bị nạp trong class-loader context không phù hợp.

Native library chạy trong cùng không gian tiến trình với JVM. Lỗi memory corruption hoặc crash trong native code có thể làm toàn bộ JVM sập, không chỉ ném Java exception.

## 10. Runtime API và các API quản lý hiện đại

`Runtime` là một điểm truy cập tiện lợi nhưng không phải công cụ quản trị đầy đủ. Có thể kết hợp:

| Nhu cầu | API/công cụ phù hợp |
|---|---|
| Heap/non-heap metrics | `MemoryMXBean`, `MemoryPoolMXBean` |
| Buffer direct/mapped | `BufferPoolMXBean` |
| Thread metrics và dump | `ThreadMXBean`, `jcmd`, JFR |
| Class loading metrics | `ClassLoadingMXBean` |
| Process PID, parent, children | `ProcessHandle` |
| Khởi chạy và cấu hình process con | `ProcessBuilder` |
| Recording runtime | Java Flight Recorder (`jcmd JFR.start`) |
| Native memory của HotSpot | Native Memory Tracking (`jcmd VM.native_memory`) |

Ví dụ lấy heap metrics qua `MemoryMXBean`:

```java
MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.println("used=" + heap.getUsed());
System.out.println("committed=" + heap.getCommitted());
System.out.println("max=" + heap.getMax());
```

`MemoryMXBean` cung cấp cấu trúc metric rõ ràng hơn khi xây dashboard. Nó vẫn không phải phép đo toàn bộ process RSS.

## 11. Các lỗi và giới hạn khi dùng Runtime API

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `freeMemory()` cao nhưng container vẫn OOM kill | Native memory, direct buffer, mapping hoặc thread stack tăng | NMT, OS RSS/PSS và cgroup metrics |
| `maxMemory()` nhỏ hơn kỳ vọng | `-Xmx`, ergonomics hoặc container-aware heap sizing | `jcmd VM.flags -all`, `VM.info` |
| `availableProcessors()` thấp | CPU quota/cpuset hoặc `ActiveProcessorCount` | Kiểm tra container CPU limit và JVM flags |
| `gc()` không làm heap giảm rõ rệt | Object vẫn reachable, explicit GC bị disable hoặc collector xử lý khác | GC log, heap dump, `DisableExplicitGC` |
| JVM không thoát sau khi gọi `exit()` | Shutdown hook bị treo hoặc task cleanup chờ vô hạn | Thread dump và log của hook |
| Hook không chạy khi container kết thúc | Tiến trình bị kill cưỡng bức hoặc crash | Container events, OS logs và shutdown signal handling |
| Process con treo | stdout/stderr pipe đầy, không có timeout hoặc child chờ stdin | Đọc stream, redirect, timeout và thread dump |
| `UnsatisfiedLinkError` | Thiếu library, symbol hoặc ABI không tương thích | OS library path, architecture và native dependency |

## 12. Quy trình sử dụng Runtime API an toàn

1. **Quan sát heap:** đọc `freeMemory()`, `totalMemory()` và `maxMemory()` như metric heap tại một thời điểm.
2. **Quan sát CPU:** dùng `availableProcessors()` làm đầu vào cho cấu hình parallelism, sau đó benchmark theo container quota.
3. **Không lạm dụng explicit GC:** chỉ yêu cầu GC trong tình huống có lý do đo lường/vận hành rõ ràng.
4. **Quản lý shutdown:** dùng hook cho cleanup cuối cùng, nhưng đóng resource bình thường trong vòng đời ứng dụng.
5. **Chọn exit đúng:** dùng orderly shutdown cho luồng kết thúc thông thường; tránh `halt()` trừ tình huống đặc biệt.
6. **Quản lý process con:** ưu tiên `ProcessBuilder`, truyền argument riêng, đọc stdout/stderr, đặt timeout và kiểm tra exit code.
7. **Giới hạn quyền process:** không chạy command từ input không tin cậy; giới hạn quyền OS/container của chương trình con.
8. **Quản lý native library:** xác nhận kiến trúc, ABI, dependency và class-loader lifecycle.
9. **Dùng API chuyên biệt:** bổ sung MXBeans, ProcessHandle, JFR, NMT và OS metrics cho điều tra sâu.
10. **Kiểm thử shutdown/crash path:** xác minh ứng dụng vẫn an toàn khi hook không chạy hoặc process con/native library lỗi.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `Runtime.getRuntime()` tạo một Runtime mới | Nó trả về Runtime gắn với JVM hiện tại |
| `freeMemory()` là RAM còn trống của máy | Nó chỉ ước lượng heap còn trống trong JVM |
| `maxMemory()` là giới hạn RSS | Nó là giới hạn heap, không phải process memory limit |
| `availableProcessors()` luôn bằng số core vật lý | Nó phản ánh số processor JVM hiện nhận diện, có thể bị container/JVM config giới hạn |
| `gc()` bảo đảm mọi object unreachable được thu hồi ngay | Đây là yêu cầu best-effort, không phải lệnh thu hồi đồng bộ có bảo đảm |
| Shutdown hook luôn chạy khi tiến trình kết thúc | Hook không chạy trong halt, kill cưỡng bức, crash hoặc mất điện |
| Shutdown hook chạy theo thứ tự đăng ký | JVM không bảo đảm thứ tự; nhiều hook có thể chạy đồng thời |
| `exit()` và `halt()` giống nhau | `exit()` chạy orderly shutdown; `halt()` bỏ qua hook và cleanup bình thường |
| `Runtime.exec(String)` tự hiểu cú pháp shell | Nó không mặc định chạy qua shell; nên dùng ProcessBuilder với argument list |
| `waitFor()` đủ để quản lý process con | Cần xử lý stdout/stderr, timeout, stdin, exit code và cancellation |
| Native library lỗi chỉ ảnh hưởng method đang gọi | Native crash/memory corruption có thể làm toàn JVM sập |

## 14. Tự kiểm tra kiến thức

1. `Runtime.getRuntime()` trả về đối tượng nào?
2. Phân biệt `freeMemory()`, `totalMemory()` và `maxMemory()`.
3. Vì sao các giá trị Runtime memory không phản ánh RSS hoặc native memory tổng?
4. `availableProcessors()` bị ảnh hưởng bởi container và JVM flags như thế nào?
5. Vì sao `Runtime.gc()` không bảo đảm object được thu hồi ngay?
6. Shutdown hook được chạy trong giai đoạn nào và vì sao không nên phụ thuộc thứ tự hook?
7. Phân biệt `exit()` với `halt()`.
8. Vì sao shutdown hook không thay thế try-with-resources?
9. Vì sao nên ưu tiên `ProcessBuilder` và truyền argument thành từng phần tử?
10. Cần làm gì để tránh deadlock khi tiến trình con ghi nhiều stdout/stderr?
11. `ProcessHandle` bổ sung khả năng gì so với `Process`?
12. Khi nào dùng `load()` và `loadLibrary()`? Các lỗi native library phổ biến là gì?

## 15. Ghi nhớ

`Runtime.getRuntime()` cung cấp điểm truy cập đến runtime của JVM hiện tại. Ba metric `freeMemory()`, `totalMemory()` và `maxMemory()` mô tả heap, không phải toàn bộ bộ nhớ tiến trình. `availableProcessors()` hỗ trợ cấu hình mức song song nhưng phải xét CPU quota và môi trường container. `gc()` chỉ là yêu cầu best-effort; shutdown hook hỗ trợ cleanup khi orderly shutdown nhưng không bảo đảm chạy khi process bị kill hoặc crash. Dùng `exit()` cho shutdown có trật tự và tránh `halt()` nếu không thật sự cần dừng cưỡng bức. Với tiến trình con, ưu tiên `ProcessBuilder`, đọc stream, đặt timeout và kiểm tra exit code. Kết hợp MXBeans, ProcessHandle, JFR, NMT và OS metrics khi cần quan sát runtime sâu hơn.
