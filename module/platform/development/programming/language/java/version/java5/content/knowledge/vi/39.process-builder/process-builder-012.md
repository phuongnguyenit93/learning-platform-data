# destroy và quản lý vòng đời tiến trình

## 1. Vòng đời của một tiến trình do Java khởi chạy

`ProcessBuilder.start()` tạo một tiến trình hệ điều hành mới và trả về đối tượng `Process` để ứng dụng theo dõi, trao đổi dữ liệu và yêu cầu kết thúc. Việc gọi `start()` chỉ xác nhận thao tác khởi chạy đã thành công; nó không có nghĩa chương trình con đã hoàn thành.

Một vòng đời thường gặp gồm các bước:

1. Chuẩn bị executable, arguments, working directory và environment.
2. Gọi `start()` để tạo tiến trình.
3. Gửi dữ liệu vào stdin nếu chương trình con cần input.
4. Đọc hoặc chuyển hướng stdout và stderr để tiến trình không bị nghẽn vì pipe đầy.
5. Chờ hoàn tất bằng `waitFor()` hoặc theo dõi bất đồng bộ.
6. Kiểm tra exit code và xử lý kết quả.
7. Nếu quá thời hạn hoặc ứng dụng hủy tác vụ, yêu cầu tiến trình kết thúc bằng `destroy()`; nếu cần thì dùng `destroyForcibly()`.
8. Đóng stream và giải phóng tài nguyên.

Không nên xem `Process` như một lời gọi hàm đồng bộ. Tiến trình con có luồng thực thi, tài nguyên hệ điều hành, trạng thái kết thúc và có thể tạo thêm tiến trình con.

## 2. Process.destroy() và destroyForcibly()

Java cung cấp hai cách yêu cầu kết thúc tiến trình:

| API | Ý nghĩa | Đặc điểm |
| --- | --- | --- |
| `destroy()` | Yêu cầu kết thúc tiến trình | Việc kết thúc bình thường hay cưỡng bức phụ thuộc implementation và hệ điều hành |
| `destroyForcibly()` | Yêu cầu cưỡng bức kết thúc tiến trình | Tiến trình có thể chưa dừng ngay tại thời điểm phương thức trả về |

Ví dụ:

```java
Process process = new ProcessBuilder("long-running-tool").start();

// Khi ứng dụng quyết định hủy tác vụ:
process.destroy();
```

`destroy()` không phải cam kết rằng tiến trình sẽ thực hiện cleanup, flush dữ liệu hoặc chạy shutdown handler. Java không chuẩn hóa một cơ chế graceful shutdown liên nền tảng cho mọi chương trình con. Hành vi cụ thể phụ thuộc hệ điều hành và cách chương trình con xử lý tín hiệu kết thúc.

Nếu tiến trình không kết thúc sau yêu cầu đầu tiên, ứng dụng có thể chuyển sang `destroyForcibly()`:

```java
process.destroy();

if (!process.waitFor(2, TimeUnit.SECONDS)) {
    process.destroyForcibly();
    process.waitFor();
}
```

Lệnh `waitFor()` cuối cùng chờ cho đến khi tiến trình kết thúc sau yêu cầu cưỡng bức. Nếu chính thread chờ bị interrupt, cần xử lý `InterruptedException` và giữ đúng chính sách hủy của ứng dụng.

Không gọi `destroyForcibly()` ngay cho mọi tình huống. Hãy cho tiến trình một khoảng thời gian hợp lý để kết thúc theo cách thông thường nếu ứng dụng có yêu cầu giữ dữ liệu hoặc cho phép chương trình con dọn dẹp.

## 3. Kiểm tra trạng thái và lấy exit code

Các phương thức cơ bản:

| API | Công dụng |
| --- | --- |
| `isAlive()` | Kiểm tra tiến trình còn chạy hay đã kết thúc |
| `waitFor()` | Chờ đến khi tiến trình kết thúc và trả exit code |
| `waitFor(timeout, unit)` | Chờ tối đa thời gian chỉ định; trả `true` nếu tiến trình kết thúc |
| `exitValue()` | Lấy exit code nếu tiến trình đã kết thúc |

Ví dụ:

```java
Process process = new ProcessBuilder("tool", "--check").start();

boolean finished = process.waitFor(10, TimeUnit.SECONDS);
if (finished) {
    int exitCode = process.exitValue();
    System.out.println("exitCode=" + exitCode);
} else {
    System.out.println("Process is still running");
}
```

`exitValue()` ném `IllegalThreadStateException` nếu tiến trình chưa kết thúc. Vì vậy hãy dùng nó sau khi `waitFor()` trả về true hoặc khi `isAlive()` trả về false.

Exit code là kết quả do chương trình con quy ước. Thông thường zero biểu thị thành công và khác zero biểu thị một dạng thất bại, nhưng ý nghĩa chính xác phải theo tài liệu của executable. Không đồng nhất exit code khác zero với lỗi khởi chạy: lỗi khởi chạy thường được báo qua `IOException` từ `start()`.

## 4. Quản lý timeout với grace period

Một tác vụ chạy bên ngoài nên có giới hạn thời gian nếu ứng dụng không thể chờ vô hạn. Quy trình thường dùng:

1. Chờ tiến trình trong thời hạn nghiệp vụ.
2. Hết thời hạn thì gọi `destroy()`.
3. Chờ thêm grace period cho cleanup.
4. Nếu vẫn còn chạy, gọi `destroyForcibly()`.
5. Chờ trạng thái kết thúc và ghi nhận timeout.

Ví dụ dùng file để nhận output, tránh pipe stdout/stderr đầy khi chương trình chạy lâu:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static int runWithTimeout(
        List<String> command,
        Path outputFile)
        throws IOException, InterruptedException, TimeoutException {

    Process process = new ProcessBuilder(command)
            .redirectErrorStream(true)
            .redirectOutput(ProcessBuilder.Redirect.to(outputFile.toFile()))
            .start();

    try {
        if (process.waitFor(30, TimeUnit.SECONDS)) {
            return process.exitValue();
        }

        process.destroy();
        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
        }

        throw new TimeoutException("External process exceeded 30 seconds");
    } catch (InterruptedException ex) {
        process.destroyForcibly();
        Thread.currentThread().interrupt();
        throw ex;
    }
}
```

Ví dụ minh họa chính sách timeout: chờ 30 giây, cho thêm 2 giây sau yêu cầu kết thúc thông thường rồi mới yêu cầu cưỡng bức. Các giá trị thời gian cần lấy từ cấu hình hoặc SLA của tác vụ thực tế.

Nếu ứng dụng cần lưu output, nên chọn file đích an toàn, giới hạn dung lượng và kiểm soát quyền đọc. `Redirect.to(file)` thường tạo mới hoặc ghi đè nội dung file đích theo semantics của API; nếu muốn nối thêm, dùng redirect append phù hợp.

Trong catch `InterruptedException`, thread đã bị interrupt trong lúc chờ. Ví dụ yêu cầu kết thúc cưỡng bức, khôi phục interrupt flag rồi ném exception để caller tiếp tục xử lý hủy. Tùy nghiệp vụ, ứng dụng có thể chọn chính sách graceful trước khi force; điều quan trọng là không nuốt tín hiệu interrupt.

## 5. Interruption và hủy tác vụ

`waitFor()` có thể ném `InterruptedException` khi thread đang chờ bị interrupt. Interruption là yêu cầu hợp tác để dừng công việc của thread Java; nó không tự động giết tiến trình hệ điều hành mà thread đang theo dõi.

Khi nhận interrupt:

- Quyết định rõ tiến trình con phải được giữ lại hay hủy.
- Nếu hủy, gọi `destroy()` hoặc `destroyForcibly()` theo chính sách.
- Không bỏ qua `InterruptedException` rồi tiếp tục chờ vô hạn.
- Nếu bắt exception mà không ném tiếp, khôi phục trạng thái bằng `Thread.currentThread().interrupt()` khi phù hợp.
- Đóng stream sau khi không còn trao đổi dữ liệu.

Ví dụ helper kết thúc tiến trình theo chính sách đơn giản:

```java
static void stopOnInterrupt(Process process) {
    if (process.isAlive()) {
        process.destroyForcibly();
    }
}
```

Helper này chỉ gửi yêu cầu kết thúc cưỡng bức. Nếu cần bảo đảm đã quan sát trạng thái kết thúc, caller phải chờ và xử lý interruption của chính thao tác chờ đó.

Không nhầm interrupt thread Java với tín hiệu hệ điều hành gửi cho process. Hai cơ chế có mục đích và phạm vi khác nhau.

## 6. Đóng stdin và xử lý stdout/stderr

Một tiến trình có ba stream liên quan:

| API trên Process | Hướng dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `getOutputStream()` | Java → process | stdin của tiến trình con |
| `getInputStream()` | process → Java | stdout của tiến trình con |
| `getErrorStream()` | process → Java | stderr của tiến trình con |

Nếu chương trình con đọc stdin đến EOF, ứng dụng cần đóng stream ghi vào process sau khi gửi xong dữ liệu:

```java
Process process = new ProcessBuilder("tool", "--read-stdin").start();

try (var childStdin = process.getOutputStream()) {
    childStdin.write("input data\n".getBytes(StandardCharsets.UTF_8));
}

int exitCode = process.waitFor();
```

Đóng stdin báo cho chương trình con biết không còn dữ liệu đầu vào. Nếu không đóng trong khi chương trình chờ EOF, tiến trình có thể chờ mãi và ứng dụng cũng không nhận được kết quả.

Ngược lại, không được chờ tiến trình kết thúc trước khi đọc stdout/stderr nếu các stream vẫn là pipe và chương trình có thể ghi nhiều dữ liệu. Pipe có buffer hữu hạn; khi buffer đầy, tiến trình con có thể bị block khi ghi, trong khi Java đang block ở `waitFor()`. Đây là deadlock phổ biến.

Các cách xử lý:

- Redirect stdout/stderr ra file hoặc thiết bị phù hợp.
- Dùng `redirectErrorStream(true)` để gộp stderr vào stdout nếu không cần phân biệt.
- Đọc stdout và stderr đồng thời bằng các tác vụ riêng.
- Nếu dùng pipe, giới hạn hoặc xử lý dung lượng output theo chính sách ứng dụng.

Không chỉ gọi `close()` trên stream để mong tiến trình tự kết thúc. Đóng stream giải phóng kênh I/O; vòng đời tiến trình cần được quản lý bằng wait/destroy riêng.

## 7. Redirect output để giảm rủi ro nghẽn pipe

Nếu không cần xử lý output theo thời gian thực, redirect có thể đơn giản hóa vòng đời:

```java
Path logFile = Path.of("logs", "worker.log");

ProcessBuilder builder = new ProcessBuilder(
        "worker-tool", "--batch");
builder.redirectOutput(logFile.toFile());
builder.redirectErrorStream(true);

Process process = builder.start();
boolean finished = process.waitFor(1, TimeUnit.MINUTES);
```

Với cách này, Java không cần đọc hai pipe để giải phóng buffer. Nếu cần giữ riêng stdout và stderr, cấu hình redirect riêng cho từng stream. Nếu cần bỏ output, dùng `ProcessBuilder.Redirect.DISCARD` trên các JDK hỗ trợ.

Redirect file không tự giới hạn kích thước log. Với tiến trình có thể ghi dữ liệu lớn hoặc chạy dài, cần rotation, quota, thư mục tạm hoặc một cơ chế thu thập log có giới hạn.

## 8. Theo dõi bất đồng bộ bằng Process.onExit()

Từ Java 9, `Process.onExit()` trả về `CompletableFuture<Process>` hoàn thành khi tiến trình kết thúc. Cách này hữu ích khi không muốn block thread hiện tại chỉ để chờ process:

```java
Process process = new ProcessBuilder("worker-tool").start();

process.onExit().thenAccept(completed -> {
    System.out.println("Process ended with exit code "
            + completed.exitValue());
});

// Thread hiện tại có thể tiếp tục xử lý công việc khác.
```

Future hoàn thành khi process kết thúc; nó không tự đọc stdout/stderr, không tự áp timeout và không tự hủy process khi caller không còn quan tâm. Những trách nhiệm đó vẫn thuộc ứng dụng.

Có thể kết hợp timeout ở tầng CompletableFuture, nhưng timeout của future không mặc nhiên kết thúc process. Nếu dùng `orTimeout()` hoặc `completeOnTimeout()` để điều khiển luồng chờ, callback timeout cần chủ động gọi `destroy()`/`destroyForcibly()` nếu chính sách yêu cầu hủy tiến trình.

## 9. ProcessHandle và vòng đời tiến trình hiện đại

Từ Java 9, `ProcessHandle` cung cấp API theo dõi tiến trình hệ điều hành:

- `pid()` lấy process identifier.
- `isAlive()` kiểm tra tiến trình còn tồn tại.
- `info()` cung cấp thông tin khả dụng như command, arguments, start instant hoặc user.
- `onExit()` trả về CompletableFuture khi tiến trình kết thúc.
- `destroy()` và `destroyForcibly()` gửi yêu cầu kết thúc.
- `children()` và `descendants()` duyệt tiến trình con và hậu duệ.

Lấy handle từ Process:

```java
Process process = new ProcessBuilder("worker-tool").start();
ProcessHandle handle = process.toHandle();

System.out.println("pid=" + handle.pid());
System.out.println("alive=" + handle.isAlive());
System.out.println("normalTermination="
        + handle.supportsNormalTermination());
```

`supportsNormalTermination()` cho biết implementation có hỗ trợ yêu cầu kết thúc bình thường cho handle hay không. Kết quả này giúp hiểu khả năng của môi trường; nó không đảm bảo process chắc chắn sẽ tự cleanup hoặc kết thúc trong một thời hạn.

Không lưu PID rồi giả định PID đó luôn đại diện cho cùng một process. Sau khi process kết thúc, hệ điều hành có thể tái sử dụng PID. Nếu cần thao tác với process đang theo dõi, giữ `ProcessHandle` và kiểm tra `isAlive()`.

## 10. Kết thúc process tree

`Process.destroy()` tác động đến tiến trình được đại diện bởi đối tượng Process. Nếu chương trình con đã tạo thêm process khác, việc kết thúc process cha không bảo đảm mọi hậu duệ đều kết thúc.

Java 9+ cung cấp `ProcessHandle.descendants()` để lấy các tiến trình con cháu tại thời điểm truy vấn. Có thể yêu cầu dừng chúng:

```java
import java.util.List;
import java.util.stream.Collectors;

Process process = new ProcessBuilder("parent-tool").start();
ProcessHandle root = process.toHandle();

List<ProcessHandle> descendants =
        root.descendants().collect(Collectors.toList());

for (ProcessHandle child : descendants) {
    if (child.isAlive()) {
        child.destroy();
    }
}
root.destroy();
```

Đây là thao tác best-effort, không phải transaction nguyên tử:

- Danh sách descendants là snapshot và có thể không phản ánh process vừa được tạo hoặc vừa kết thúc.
- Thứ tự các phần tử trong stream không phải cam kết thứ tự cha/con.
- Process có thể tạo thêm child sau khi snapshot được lấy.
- Quyền của tiến trình hiện tại có thể không đủ để kết thúc một số process.
- Một process có thể thoát giữa lúc kiểm tra `isAlive()` và lúc gọi `destroy()`.

Nếu cần cleanup cây process nghiêm ngặt trong production, cân nhắc cơ chế của hệ điều hành như process group/session trên Unix, Job Object trên Windows, service manager hoặc container runtime. API Java portable giúp quan sát và gửi yêu cầu, nhưng không thay thế mọi tính năng quản lý process tree của OS.

## 11. Graceful shutdown và giao thức ứng dụng

Nếu chương trình con do chính đội phát triển kiểm soát, thiết kế một giao thức dừng rõ ràng thường tốt hơn việc phụ thuộc hoàn toàn vào tín hiệu hệ điều hành:

1. Java gửi yêu cầu shutdown qua stdin, socket hoặc control channel.
2. Process ngừng nhận công việc mới.
3. Process hoàn tất hoặc lưu trạng thái công việc đang chạy.
4. Process đóng tài nguyên và kết thúc với exit code đã quy ước.
5. Nếu quá grace period, Java mới gọi `destroy()` rồi `destroyForcibly()` theo chính sách.

Ví dụ giao thức stdin đơn giản:

```java
Process process = new ProcessBuilder("managed-worker").start();

try (var writer = new BufferedWriter(
        new OutputStreamWriter(
                process.getOutputStream(),
                StandardCharsets.UTF_8))) {
    writer.write("SHUTDOWN");
    writer.newLine();
    writer.flush();
}

if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

Đây chỉ là minh họa giao thức; worker phải được thiết kế để đọc lệnh shutdown và phản hồi. Với chương trình bên thứ ba, không giả định nó hiểu một chuỗi shutdown tùy ý.

## 12. Quản lý tài nguyên sau khi process kết thúc

Sau khi process kết thúc:

- Lấy exit code nếu cần.
- Đọc hết dữ liệu còn trong stdout/stderr pipe nếu ứng dụng dùng pipe.
- Đóng các stream của Process.
- Xóa file tạm theo chính sách.
- Ghi nhận thời gian chạy, lý do dừng và trạng thái kết quả.

Ví dụ đóng các stream khi không còn cần sử dụng:

```java
try {
    process.getOutputStream().close();
} catch (IOException ignored) {
    // Ghi log nếu lỗi đóng stream có ý nghĩa với ứng dụng.
}

try {
    process.getInputStream().close();
} catch (IOException ignored) {
    // Xử lý theo chính sách log.
}

try {
    process.getErrorStream().close();
} catch (IOException ignored) {
    // Xử lý theo chính sách log.
}
```

Trong code production, nên gom việc đóng stream vào helper và ghi log có kiểm soát. Không bỏ qua mọi IOException một cách im lặng nếu dữ liệu output là một phần của kết quả nghiệp vụ.

## 13. Phân biệt các trạng thái kết thúc

Ứng dụng nên ghi nhận lý do kết thúc riêng biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Start failed | Không tạo được process; thường nhận IOException |
| Exited normally | Process kết thúc trước timeout; kiểm tra exit code |
| Exited with error | Process kết thúc nhưng exit code biểu thị thất bại |
| Timed out | Quá thời hạn chờ; ứng dụng yêu cầu dừng |
| Cancelled | Caller hoặc hệ thống hủy tác vụ |
| Destroy requested | Đã gửi yêu cầu destroy; chưa đồng nghĩa process đã chết |
| Force destroy requested | Đã gửi yêu cầu kết thúc cưỡng bức; cần xác nhận trạng thái |
| Cleanup incomplete | Process hoặc hậu duệ chưa kết thúc/stream chưa giải phóng như mong đợi |

Không gộp timeout, cancellation và exit code khác zero thành một lỗi chung. Các trạng thái này cần hành vi retry, cảnh báo và báo cáo khác nhau.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `destroy()` rồi giả định process đã dừng | Tiến trình có thể vẫn còn sống | Kiểm tra `isAlive()` và chờ có timeout |
| Gọi `destroyForcibly()` rồi đọc exit code ngay | Process có thể chưa kết thúc | Chờ `waitFor()` hoặc theo dõi `onExit()` |
| Chờ vô hạn không có timeout | Worker có thể treo mãi | Dùng timed `waitFor` và chính sách hủy |
| Chỉ chờ process mà không đọc pipe | stdout/stderr đầy buffer gây deadlock | Redirect hoặc đọc hai stream đồng thời |
| Không đóng stdin khi đã gửi xong | Child có thể chờ EOF | Đóng `getOutputStream()` sau khi gửi dữ liệu |
| Nghĩ interrupt thread sẽ tự giết child process | Process hệ điều hành vẫn có thể chạy | Xử lý `InterruptedException` và yêu cầu dừng process |
| Nghĩ destroy cha sẽ dừng toàn bộ descendants | Child process có thể còn chạy | Dùng ProcessHandle descendants hoặc cơ chế OS |
| Dựa vào thứ tự stream descendants | Có thể dừng sai thứ tự hoặc bỏ sót process | Không giả định thứ tự; dùng process group/job khi cần bảo đảm |
| Coi timeout của CompletableFuture là timeout process | Future hết hạn nhưng process vẫn chạy | Callback timeout phải chủ động hủy process |
| Xem exit code khác zero là lỗi start | Phân loại sai nguyên nhân | Tách IOException khi start khỏi exit code sau khi chạy |
| Nuốt InterruptedException | Caller mất tín hiệu hủy | Ném tiếp hoặc khôi phục interrupt flag |
| Không đóng stream/file tạm | Rò rỉ file descriptor và tài nguyên | Đóng stream và cleanup sau khi hoàn tất |

## 15. Bài tập tự kiểm tra

### Bài 1: destroy và destroyForcibly

Hai phương thức này khác nhau thế nào?

**Đáp án:** `destroy()` yêu cầu kết thúc với hành vi phụ thuộc implementation/OS; `destroyForcibly()` yêu cầu cưỡng bức kết thúc. Cả hai đều không nên được hiểu là process chắc chắn đã chết ngay khi lời gọi trả về.

### Bài 2: waitFor(timeout)

`waitFor(10, TimeUnit.SECONDS)` trả về false nghĩa là gì?

**Đáp án:** Process chưa kết thúc trong thời hạn chờ. Ứng dụng cần quyết định chờ thêm, yêu cầu destroy hoặc hủy theo chính sách.

### Bài 3: exitValue

Vì sao gọi `exitValue()` ngay sau `start()` có thể ném exception?

**Đáp án:** Process có thể vẫn đang chạy. Chờ kết thúc hoặc kiểm tra `isAlive()` trước khi lấy exit code.

### Bài 4: Pipe deadlock

Vì sao `waitFor()` trước khi đọc stdout/stderr có thể khiến chương trình treo?

**Đáp án:** Pipe có buffer hữu hạn. Khi buffer đầy, child block lúc ghi; Java lại đang chờ child kết thúc. Redirect hoặc đọc stream đồng thời.

### Bài 5: Interrupt

Interrupt thread đang gọi `waitFor()` có tự kết thúc process con không?

**Đáp án:** Không. Nó làm thao tác chờ ném `InterruptedException`; ứng dụng phải quyết định có gọi destroy hay không.

### Bài 6: ProcessHandle

`ProcessHandle.descendants()` có bảo đảm bao gồm process được tạo sau thời điểm gọi không?

**Đáp án:** Không. Stream phản ánh snapshot tại thời điểm truy vấn và không phải danh sách động được cập nhật liên tục.

### Bài 7: CompletableFuture timeout

Đặt timeout cho `process.onExit()` có tự dừng tiến trình không?

**Đáp án:** Không. Timeout của future chỉ ảnh hưởng việc chờ future; callback cần chủ động gửi yêu cầu destroy nếu muốn hủy process.

### Bài 8: Graceful shutdown

Vì sao nên có giao thức shutdown riêng nếu kiểm soát được chương trình con?

**Đáp án:** Child có thể ngừng nhận việc mới, hoàn tất công việc đang chạy, lưu trạng thái và đóng tài nguyên trước khi Java phải dùng destroy hoặc destroyForcibly.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): destroy, destroyForcibly, waitFor, onExit, streams và exit value.
- [Java SE 25 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): start, redirects và cấu hình tiến trình.
- [Java SE 25 API — ProcessHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessHandle.html): PID, lifecycle, descendants, destroy và onExit.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): theo dõi hoàn thành bất đồng bộ và timeout của future.
- [Java SE 25 API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): đơn vị thời gian cho timed wait.

**Ghi nhớ:** destroy() và destroyForcibly() là yêu cầu kết thúc, không phải xác nhận process đã dừng. Dùng timed waitFor, grace period và xác nhận trạng thái; xử lý interrupt có chủ đích; quản lý stdin/stdout/stderr để tránh deadlock. Với process tree, ProcessHandle hỗ trợ thao tác best-effort nhưng không thay thế process group hoặc Job Object khi cần bảo đảm ở cấp hệ điều hành.
