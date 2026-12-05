# waitFor, exitValue và mã thoát

## 1. Vì sao cần chờ tiến trình và đọc mã thoát?

Khi Java khởi chạy chương trình bên ngoài bằng `ProcessBuilder.start()`, tiến trình con có thể chạy tiếp sau khi `start()` trả về. Ứng dụng cha cần biết khi nào tiến trình kết thúc và chương trình đó báo kết quả gì.

API `Process` cung cấp hai phương thức quan trọng:

- `waitFor()` chờ tiến trình kết thúc, sau đó trả về mã thoát (exit value).
- `exitValue()` trả về mã thoát nếu tiến trình đã kết thúc; nếu tiến trình vẫn đang chạy, phương thức ném `IllegalThreadStateException` ngay.

Hai phương thức có mục đích khác nhau. `waitFor()` là thao tác chờ có thể chặn thread gọi; `exitValue()` là thao tác truy vấn trạng thái đã hoàn tất, không phải một cách chờ.

Bài thuộc chương **ProcessBuilder** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào semantics của hai phương thức, ý nghĩa mã thoát, xử lý interrupt, timeout, đọc stdout/stderr đồng thời, tránh deadlock, kiểm tra kết quả và các API bất đồng bộ bổ sung trong Java hiện đại.

## 2. Vòng đời cơ bản của Process

Quy trình thường gặp:

~~~text
Ứng dụng Java
    |
    | ProcessBuilder.start()
    v
Tiến trình con bắt đầu chạy
    |
    | waitFor() chờ
    v
Tiến trình con kết thúc
    |
    | waitFor() trả exit code
    v
Ứng dụng kiểm tra kết quả
~~~

`start()` trả về `Process` khi tiến trình đã được tạo. Nó không chờ chương trình con chạy xong. Tiến trình con có thể kết thúc ngay, chạy trong thời gian dài, chờ dữ liệu stdin hoặc bị chặn khi ghi stdout/stderr.

`waitFor()` không làm tiến trình chạy nhanh hơn và cũng không đọc dữ liệu output thay ứng dụng. Nó chỉ chờ trạng thái tiến trình chuyển sang kết thúc.

Mã thoát là kết quả mà chương trình con trả về cho hệ điều hành. Nó độc lập với exception Java phát sinh khi khởi chạy hoặc giao tiếp với tiến trình. Ví dụ, `start()` có thể ném `IOException`; còn một process khởi chạy thành công có thể kết thúc với exit code khác 0 mà không làm `waitFor()` ném exception.

## 3. waitFor() chờ đến khi tiến trình kết thúc

`Process.waitFor()` chặn thread hiện tại cho đến khi tiến trình con kết thúc và trả về mã thoát dạng int:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--check"
).start();

int exitCode = process.waitFor();

System.out.println("exit code = " + exitCode);
~~~

Nếu process đã kết thúc trước khi gọi `waitFor()`, phương thức trả về ngay với mã thoát đã có. Nếu process còn chạy, thread gọi sẽ chờ.

Phương thức này có từ Java 1.0 và vẫn là API cơ bản trong Java hiện đại. Trong Java 5, đây là overload chờ không có timeout.

Không nên gọi `waitFor()` trên thread giao diện, event loop hoặc thread phục vụ request nếu tiến trình có thể chạy lâu. Một lời gọi chờ kéo dài sẽ giữ thread đó và có thể làm giảm khả năng phục vụ các công việc khác. Hãy cân nhắc đưa việc chạy process vào executor hoặc cơ chế tác vụ nền.

## 4. waitFor() trả mã thoát, không tự đánh giá thành công

`waitFor()` trả về một số nguyên. Nó không tự ném exception chỉ vì mã thoát khác 0:

~~~java
int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Chương trình báo thành công");
} else {
    System.err.println("Chương trình báo thất bại: " + exitCode);
}
~~~

Quy ước phổ biến của nhiều công cụ dòng lệnh là:

- `0`: thao tác thành công.
- Khác `0`: có lỗi, cảnh báo hoặc một trạng thái đặc biệt.

Tuy nhiên, ý nghĩa chính xác của từng mã do chương trình con định nghĩa. Một số công cụ dùng nhiều mã khác nhau để phân biệt loại kết quả; có công cụ còn dùng mã khác 0 cho tình huống không phải lỗi nghiêm trọng.

Vì vậy, ứng dụng phải đọc hợp đồng của executable đang gọi. Không suy luận rằng mọi mã khác 0 đều có cùng nguyên nhân hoặc mọi chương trình đều tuân thủ cùng một bảng mã.

## 5. exitValue() chỉ đọc trạng thái đã kết thúc

`Process.exitValue()` trả mã thoát nếu tiến trình đã kết thúc:

~~~java
Process process = new ProcessBuilder("tool").start();

// Chỉ gọi khi đã biết process kết thúc.
int exitCode = process.waitFor();

System.out.println(process.exitValue()); // cùng mã thoát
~~~

Nếu tiến trình vẫn chạy, `exitValue()` ném `IllegalThreadStateException`:

~~~java
Process process = new ProcessBuilder("long-task").start();

try {
    int exitCode = process.exitValue();
    System.out.println(exitCode);
} catch (IllegalThreadStateException e) {
    System.out.println("Process vẫn đang chạy");
}
~~~

Phương thức này không chờ và không tự kiểm tra định kỳ. Nó trả về ngay nếu process đã kết thúc hoặc ném exception nếu chưa.

Trong code thông thường, dùng `waitFor()` khi cần chờ và nhận exit code. Dùng `exitValue()` khi luồng điều khiển đã xác định process kết thúc, hoặc khi cần truy vấn trạng thái theo cách không chặn và chấp nhận xử lý trường hợp process vẫn chạy.

## 6. So sánh waitFor() và exitValue()

| Tiêu chí | `waitFor()` | `exitValue()` |
|---|---|---|
| Mục đích | Chờ process kết thúc | Đọc mã thoát đã có |
| Có thể chặn thread | Có | Không |
| Khi process còn chạy | Tiếp tục chờ | Ném `IllegalThreadStateException` |
| Kết quả | Mã thoát dạng int | Mã thoát dạng int |
| Có từ | Java 1.0 | Java 1.0 |
| Timeout tích hợp trong overload cơ bản | Không | Không áp dụng |

Một lỗi thường gặp là gọi `exitValue()` ngay sau `start()` với giả định tiến trình đã hoàn tất. Thời gian chạy của process không được bảo đảm; ngay cả lệnh rất ngắn cũng có thể chưa kết thúc tại thời điểm truy vấn.

Một lỗi khác là gọi `waitFor()` rồi tiếp tục gọi `exitValue()` chỉ để lấy cùng kết quả. Điều này thường không cần thiết vì `waitFor()` đã trả exit code. Tuy nhiên, truy vấn `exitValue()` sau khi đã chờ xong là hợp lệ nếu code cần minh họa hoặc kiểm tra trạng thái.

## 7. Trường hợp tiến trình kết thúc rất nhanh

Tiến trình con có thể kết thúc trước khi thread cha gọi `waitFor()` hoặc `exitValue()`. Khi đó:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--version"
).start();

int exitCode = process.waitFor();
~~~

`waitFor()` vẫn trả về mã thoát ngay nếu process đã hoàn tất. Không cần một nhánh riêng để xử lý “process kết thúc trước khi bắt đầu chờ”.

Ngược lại, đoạn sau có thể không ổn định:

~~~java
Process process = new ProcessBuilder("tool").start();
int exitCode = process.exitValue();
~~~

Nếu process chưa kết thúc tại thời điểm gọi, code ném `IllegalThreadStateException`. Trên một máy hoặc lần chạy, process có thể kết thúc đủ nhanh và đoạn code tưởng như hoạt động; trên môi trường khác, nó có thể lỗi.

Không dựa vào tốc độ thực thi của chương trình con để quyết định có cần chờ hay không. Dùng API thể hiện rõ điều kiện đồng bộ.

## 8. InterruptedException khi thread đang waitFor

`waitFor()` ném `InterruptedException` nếu thread đang chờ bị interrupt. Đây là cơ chế cho phép ứng dụng yêu cầu thread ngừng chờ, thường xuất hiện khi task bị hủy hoặc executor đang shutdown.

~~~java
try {
    int exitCode = process.waitFor();
    handleExitCode(exitCode);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Khi `InterruptedException` được ném, trạng thái interrupt của thread bị xóa. Nếu không xử lý interrupt tại chỗ và muốn truyền tín hiệu lên tầng gọi, cần gọi `Thread.currentThread().interrupt()` trước khi ném tiếp hoặc kết thúc.

`InterruptedException` không có nghĩa tiến trình con đã tự kết thúc. Nó chỉ cho biết thread Java không tiếp tục chờ theo cách hiện tại. Nếu ứng dụng muốn hủy process khi task bị interrupt, phải yêu cầu dừng process một cách rõ ràng và thực hiện cleanup.

Không bắt exception rồi bỏ qua. Nuốt tín hiệu interrupt có thể khiến cơ chế hủy task của ứng dụng không còn hiệu lực.

## 9. Interrupt thread không tự động hủy tiến trình con

Thread Java và process hệ điều hành là hai thực thể khác nhau. Gọi `Thread.interrupt()` lên thread đang chờ không tự động gửi lệnh kết thúc tới process con.

Ví dụ:

~~~java
workerThread.interrupt();
~~~

Lời gọi này tác động lên worker thread. Nếu worker đang ở `waitFor()`, nó có thể nhận `InterruptedException`. Process con vẫn có thể tiếp tục chạy nếu ứng dụng không gọi API quản lý process.

Khi task bị hủy, cần quyết định rõ chính sách:

1. Chỉ dừng việc chờ và để process tiếp tục chạy có chủ đích.
2. Yêu cầu process dừng bằng `destroy()`.
3. Với Java 8+, chờ một khoảng grace period rồi dùng `destroyForcibly()` nếu cần.
4. Đóng các stream và giải phóng reader/executor.
5. Ghi nhận kết quả hủy riêng với exit code của một lần chạy bình thường.

Không đánh đồng “thread đã bị interrupt” với “process đã kết thúc”. Nếu ứng dụng cần bảo đảm không để process mồ côi, phải quản lý vòng đời process trong nhánh hủy.

## 10. Mã thoát khác exception Java

Có hai nhóm kết quả cần phân biệt:

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| Lỗi ở tầng Java/API | `IOException` từ `start()`, `InterruptedException` từ `waitFor()` | Java không khởi chạy được hoặc thread không tiếp tục chờ |
| Kết quả của chương trình con | `exitCode != 0` | Process đã chạy và trả mã thoát theo hợp đồng của nó |

Một process có thể chạy thành công về mặt tạo tiến trình nhưng thực hiện tác vụ thất bại và trả exit code 2. Khi đó `waitFor()` trả 2 bình thường.

Ngược lại, nếu executable không tồn tại, `start()` có thể ném `IOException` và không có mã thoát của tiến trình con để đọc.

Không chuyển mọi exit code khác 0 thành `IOException` theo mặc định. Nếu ứng dụng muốn mô hình hóa non-zero là lỗi nghiệp vụ, hãy tạo exception domain riêng sau khi đã nhận và diễn giải exit code theo hợp đồng của executable.

## 11. waitFor() không đọc stdout hoặc stderr

Đây là điểm quan trọng khi quản lý process. `waitFor()` chỉ chờ tiến trình kết thúc; nó không tiêu thụ dữ liệu từ:

- `process.getInputStream()` — stdout của tiến trình con.
- `process.getErrorStream()` — stderr của tiến trình con.
- `process.getOutputStream()` — stdin mà cha gửi cho tiến trình con.

Pipe có dung lượng hữu hạn. Nếu process ghi nhiều dữ liệu vào stdout hoặc stderr mà cha không đọc, pipe có thể đầy. Khi đó child bị chặn ở thao tác ghi và không thể kết thúc; thread cha lại đang chờ trong `waitFor()`. Hai phía có thể deadlock.

Mẫu có rủi ro:

~~~java
Process process = builder.start();

int exitCode = process.waitFor(); // có thể chờ vô hạn nếu pipe bị đầy

String output = readAll(process.getInputStream());
~~~

Đọc output sau khi waitFor chỉ an toàn khi biết chương trình con không thể làm đầy pipe, hoặc output đã được redirect ra nơi khác.

Hãy bắt đầu đọc stdout/stderr trong lúc process chạy. Nếu không cần phân biệt hai luồng, có thể gộp bằng `redirectErrorStream(true)`. Nếu cần phân biệt, dùng hai reader đồng thời.

## 12. Chờ process và thu thập stdout/stderr đồng thời

Một cách phổ biến từ Java 5 là gửi mỗi stream reader vào một tác vụ riêng:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.concurrent.Callable;

final class StreamReader implements Callable<String> {
    private final InputStream input;

    StreamReader(InputStream input) {
        this.input = input;
    }

    public String call() throws IOException {
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, "UTF-8")
        );

        try {
            StringBuilder output = new StringBuilder();
            String line;

            while ((line = reader.readLine()) != null) {
                output.append(line).append('\n');
            }

            return output.toString();
        } finally {
            reader.close();
        }
    }
}
~~~

Khởi chạy process và reader trong một method có khai báo `IOException`, `InterruptedException` và `ExecutionException`:

~~~java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class ProcessRunner {

static void runProcess()
        throws IOException, InterruptedException, ExecutionException {

ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder("tool", "--verbose").start();

try {
    Future<String> stdout = readers.submit(
        new StreamReader(process.getInputStream())
    );

    Future<String> stderr = readers.submit(
        new StreamReader(process.getErrorStream())
    );

    // Công cụ không cần stdin: đóng để gửi EOF.
    process.getOutputStream().close();

    int exitCode = process.waitFor();

    String out = stdout.get();
    String err = stderr.get();

    readers.shutdown();
    System.out.println("exit=" + exitCode);
    System.out.println("stdout=" + out);
    System.out.println("stderr=" + err);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
} catch (ExecutionException e) {
    process.destroy();
    throw e;
} catch (IOException e) {
    process.destroy();
    throw e;
} finally {
    readers.shutdownNow();
}
}
}
~~~

Hai reader tiêu thụ pipe trong lúc process chạy. `waitFor()` có thể chờ process vì các pipe đã được đọc đồng thời; sau khi process kết thúc, `Future.get()` đợi reader đọc nốt dữ liệu còn lại đến EOF.

Ví dụ là khung minh họa. Trong code production, cần cleanup executor/stream trong `finally`, xử lý `InterruptedException` và `ExecutionException`, áp giới hạn output và hủy process khi tác vụ bị hủy. Không tích lũy vô hạn output vào StringBuilder nếu chương trình có thể xuất lượng dữ liệu lớn.

## 13. Chờ xong rồi mới lấy Future của stream reader

Khi dùng reader task, cần phân biệt hai mốc:

- Process đã kết thúc: `waitFor()` đã trả mã thoát.
- Reader đã đọc hết dữ liệu: `Future.get()` đã trả kết quả.

Hai mốc có liên quan nhưng không đồng nhất. Sau khi child kết thúc, reader có thể vẫn còn dữ liệu trong pipe cần đọc trước khi nhận EOF.

Vì vậy, trình tự thường dùng là:

1. Bắt đầu reader task trước hoặc ngay sau khi process được tạo.
2. Gửi input nếu cần, sau đó đóng stdin khi đã gửi xong.
3. Chờ process bằng `waitFor()`.
4. Lấy kết quả reader bằng `Future.get()`.
5. Kiểm tra exit code và output theo hợp đồng.
6. Shutdown executor và đóng tài nguyên còn lại.

Nếu reader task gặp IOException, `Future.get()` ném `ExecutionException`. Ứng dụng cần kiểm tra cause và quyết định có coi tác vụ là thất bại, dừng process hoặc báo lỗi dữ liệu hay không.

Không gọi `Future.get()` trước khi bắt đầu reader hoặc dùng một executor không còn thread rảnh để đọc pipe. Một cấu hình executor sai có thể tái tạo deadlock ở tầng ứng dụng.

## 14. Chỉ dùng exitValue() để kiểm tra không chặn

Có thể dùng `exitValue()` khi muốn kiểm tra process đã kết thúc mà không chờ:

~~~java
try {
    int exitCode = process.exitValue();
    System.out.println("Đã kết thúc: " + exitCode);
} catch (IllegalThreadStateException e) {
    System.out.println("Vẫn đang chạy");
}
~~~

Cách này hữu ích khi một vòng điều phối đang quản lý nhiều process và chỉ muốn truy vấn trạng thái tức thời. Tuy nhiên, không nên tạo vòng lặp bận:

~~~java
while (true) {
    try {
        return process.exitValue();
    } catch (IllegalThreadStateException stillRunning) {
        // lặp ngay liên tục
    }
}
~~~

Vòng lặp trên tiêu thụ CPU mà không có tiến triển hữu ích. Nếu cần chờ, dùng `waitFor()`; nếu cần polling có khoảng nghỉ, thiết kế chu kỳ kiểm tra có giới hạn và có điều kiện dừng. API timeout hoặc bất đồng bộ ở Java mới thường phù hợp hơn.

Java 8 bổ sung `Process.isAlive()` để truy vấn trạng thái chạy rõ nghĩa hơn. Tuy vậy, nếu cần kết quả cuối, vẫn phải lấy exit code sau khi process kết thúc.

## 15. waitFor với timeout trong Java 8+

Java 8 bổ sung overload `waitFor(long timeout, TimeUnit unit)`. Phương thức trả về boolean:

- `true` nếu tiến trình đã kết thúc trong thời gian chờ.
- `false` nếu hết thời gian mà tiến trình vẫn chạy.

Ví dụ:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (finished) {
    int exitCode = process.exitValue();
    handleExitCode(exitCode);
} else {
    System.out.println("Quá thời gian chờ");
}
~~~

Overload này không tự hủy process khi timeout. Nếu cần dừng, ứng dụng phải gọi `destroy()` hoặc `destroyForcibly()` theo chính sách.

Ví dụ có grace period:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}

int exitCode = process.exitValue();
~~~

`destroyForcibly()` và overload waitFor có timeout thuộc Java 8+. Sau khi yêu cầu dừng cưỡng bức, vẫn cần chờ kết thúc nếu ứng dụng cần xác nhận trạng thái và lấy mã thoát cuối cùng.

Timeout chờ process không tự giới hạn thời gian đọc stream hoặc cleanup. Reader cũng phải có chính sách dừng và tài nguyên phải được đóng khi task timeout.

## 16. Xử lý timeout khác với exit code

Timeout là kết quả của chính sách chờ phía ứng dụng; nó không phải exit code của chương trình con.

Ví dụ, nếu `waitFor(30, SECONDS)` trả false, điều đó có nghĩa process vẫn chạy sau 30 giây. Không được gán tùy ý exit code 1 hoặc 124 rồi tuyên bố đó là mã thoát thực tế của child.

Có thể mô hình hóa kết quả ứng dụng bằng các trạng thái riêng:

| Trạng thái tác vụ | Ý nghĩa |
|---|---|
| COMPLETED | Process kết thúc và có exit code |
| TIMED_OUT | Hết thời gian chờ trước khi process kết thúc |
| CANCELLED | Người gọi yêu cầu hủy |
| START_FAILED | Không tạo được process |
| INTERRUPTED | Thread điều phối bị interrupt |
| OUTPUT_FAILED | Không đọc được stdout/stderr theo yêu cầu |

Nếu hệ thống cần một mã trạng thái nội bộ, hãy đặt tên riêng như `TaskOutcome` hoặc `ExecutionStatus`. Không trộn trạng thái nội bộ đó với exit code do executable trả về.

## 17. onExit() và chờ bất đồng bộ trong Java 9+

Java 9 bổ sung `Process.onExit()` trả về `CompletableFuture<Process>`. API này cho phép tiếp tục xử lý khi process kết thúc mà không phải chặn thread gọi:

~~~java
Process process = new ProcessBuilder("tool").start();

CompletableFuture<Process> completion = process.onExit();

completion.thenAccept(finishedProcess -> {
    int exitCode = finishedProcess.exitValue();
    System.out.println("exit=" + exitCode);
});
~~~

`onExit()` hoàn tất khi process kết thúc. Trong callback, có thể lấy exit code bằng `exitValue()` vì tiến trình đã hoàn tất.

Đây là API bổ sung từ Java 9; Java 5 không có CompletableFuture hay onExit. Với ứng dụng hiện đại, nó hữu ích khi phối hợp nhiều tiến trình hoặc tích hợp với pipeline bất đồng bộ.

onExit không tự đọc stdout/stderr và không tự áp timeout. Vẫn phải bắt đầu tiêu thụ output, quản lý tài nguyên và xác định hành vi khi process chạy quá lâu. Tránh thực hiện thao tác blocking dài ngay trong callback nếu callback đang chạy trên thread dùng chung cho nhiều completion.

## 18. Kiểm tra exit code theo hợp đồng executable

Không có một bảng exit code thống nhất cho mọi chương trình. Khi tích hợp một công cụ, cần xác định:

- Mã nào biểu thị thành công.
- Mã nào biểu thị input không hợp lệ.
- Mã nào biểu thị tài nguyên không tồn tại.
- Mã nào biểu thị lỗi nội bộ.
- Mã nào biểu thị trạng thái hợp lệ nhưng khác kết quả mong muốn.
- stdout/stderr có quy ước định dạng gì và có cần parse không.

Ví dụ một ứng dụng có thể định nghĩa:

~~~java
static void verifyExitCode(int exitCode) {
    if (exitCode == 0) {
        return;
    }

    if (exitCode == 2) {
        throw new IllegalArgumentException(
            "Tham số dòng lệnh không hợp lệ"
        );
    }

    throw new IllegalStateException(
        "Công cụ thất bại, exit code=" + exitCode
    );
}
~~~

Các giá trị 2 trong ví dụ chỉ là quy ước giả định của công cụ đang tích hợp, không phải ý nghĩa chung của Java hoặc hệ điều hành.

Nếu executable dùng mã thoát khác 0 cho kết quả “có thay đổi”, “không tìm thấy” hoặc “cần xử lý tiếp”, ứng dụng phải phân loại theo tài liệu của executable thay vì đánh đồng tất cả với lỗi nghiêm trọng.

## 19. Exit code không thay thế stdout và stderr

Exit code thường chỉ là một giá trị nguyên ngắn gọn. Nó không chứa đầy đủ thông tin chẩn đoán.

Một process có thể trả exit code 1 và ghi chi tiết lỗi vào stderr. Một process khác có thể trả exit code 0 nhưng in cảnh báo vào stderr. Có công cụ ghi kết quả máy đọc được ra stdout và log chẩn đoán ra stderr.

Cần kết hợp:

- Exit code để xác định trạng thái theo hợp đồng.
- stdout để lấy kết quả hoặc dữ liệu đầu ra.
- stderr để lấy chẩn đoán, cảnh báo hoặc thông tin lỗi.
- Exception Java để nhận biết lỗi ở tầng tạo tiến trình, đọc/ghi stream hoặc điều phối thread.

Không parse stderr để quyết định thành công nếu executable đã có hợp đồng exit code ổn định, trừ khi tài liệu của nó yêu cầu như vậy. Không coi stdout rỗng là lỗi nếu công cụ không có nghĩa vụ tạo output.

## 20. Mã thoát và tính di động giữa các hệ điều hành

`Process` trả exit value dạng int, nhưng ý nghĩa và cách ánh xạ mã thoát phụ thuộc executable và nền tảng. Java không cung cấp một danh mục mã lỗi portable cho mọi chương trình bên ngoài.

Khi viết ứng dụng đa nền tảng:

- Dùng executable có hỗ trợ trên các hệ điều hành mục tiêu.
- Đọc tài liệu mã thoát của từng nền tảng hoặc từng phiên bản công cụ.
- Tránh giả định mọi hệ thống đều dùng cùng shell hoặc cùng cách truyền signal.
- Kiểm thử cả thành công, lỗi tham số, lỗi quyền và tình huống process bị dừng.
- Ghi nhận command, thời gian chạy, exit code và chẩn đoán theo chính sách bảo mật; không log bí mật hoặc dữ liệu nhạy cảm.

Không diễn giải exit code như mã HTTP, errno hay signal number nếu chưa có hợp đồng chuyển đổi cụ thể.

## 21. Ví dụ thực hành: chạy lệnh và phân loại kết quả

Ví dụ Java 5 dùng waitFor, đọc output gộp và kiểm tra exit code:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;

public final class ProcessResultExample {

    public static int run(File workingDirectory)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(
            "java",
            "-version"
        );

        builder.directory(workingDirectory);
        builder.redirectErrorStream(true);

        Process process = builder.start();

        BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                process.getInputStream(),
                "UTF-8"
            )
        );

        try {
            String line;

            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }

            int exitCode = process.waitFor();
            verifyExitCode(exitCode);
            return exitCode;
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            reader.close();
        }
    }

    private static void verifyExitCode(int exitCode) {
        if (exitCode != 0) {
            throw new IllegalStateException(
                "Lệnh thất bại, exit code=" + exitCode
            );
        }
    }

    public static void main(String[] args) throws Exception {
        run(new File("."));
    }
}
~~~

Ví dụ minh họa việc gộp stream, đọc output đến EOF, chờ process và diễn giải exit code. Lệnh `java -version` thường ghi thông tin phiên bản vào stderr trên một số runtime, nên bật `redirectErrorStream(true)` giúp thu thập chung.

Trong ứng dụng production, nếu output có thể lớn hoặc không muốn gộp hai stream, hãy chạy reader đồng thời như mục 12. Cũng cần timeout, cleanup khi interrupt và hợp đồng mã thoát riêng cho executable đang dùng.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi exitValue ngay sau start | `IllegalThreadStateException` nếu process chưa kết thúc | Dùng waitFor hoặc API completion |
| Nghĩ waitFor ném exception khi exit code khác 0 | Bỏ qua kết quả thất bại | Kiểm tra int trả về |
| Nghĩ interrupt thread tự dừng process | Process có thể tiếp tục chạy | Gọi destroy theo chính sách hủy |
| Bắt InterruptedException rồi bỏ qua | Mất tín hiệu hủy | Cleanup và khôi phục interrupt |
| Chờ waitFor trước khi đọc pipe output lớn | Deadlock do pipe đầy | Đọc stdout/stderr đồng thời |
| Nghĩ waitFor đã đọc hết output | Mất dữ liệu hoặc reader chưa nhận EOF | Chờ reader Future hoàn tất |
| Dùng exit code như mã portable | Phân loại sai giữa các công cụ | Theo hợp đồng executable |
| Gán exit code giả cho timeout | Trộn trạng thái ứng dụng và kết quả child | Biểu diễn timeout riêng |
| Poll exitValue liên tục | Busy loop, tốn CPU | Dùng waitFor, timeout hoặc onExit |
| Nghĩ onExit tự thu thập output | Pipe vẫn có thể đầy | Quản lý reader độc lập |
| Không kiểm tra mã thoát | Bỏ sót lỗi của chương trình ngoài | Phân loại mã theo tài liệu |
| Đóng stream trước khi reader hoàn tất | Reader mất dữ liệu hoặc nhận lỗi | Quản lý ownership và thứ tự cleanup |

## 23. Bài tập tự kiểm tra

### Bài 1 — waitFor()

`Process.waitFor()` làm gì và trả về kiểu dữ liệu nào?

**Đáp án:** Chặn thread hiện tại đến khi process kết thúc và trả exit code kiểu int.

### Bài 2 — exitValue()

Nếu process vẫn đang chạy, `exitValue()` làm gì?

**Đáp án:** Ném `IllegalThreadStateException` ngay, không chờ.

### Bài 3 — Exit code khác 0

`waitFor()` có ném exception khi child trả exit code 1 không?

**Đáp án:** Không. Nó trả về số 1; ứng dụng tự diễn giải theo hợp đồng executable.

### Bài 4 — Interrupt

Thread bị interrupt khi đang gọi waitFor thì process có tự dừng không?

**Đáp án:** Không. Thread nhận InterruptedException; ứng dụng phải quyết định có gọi destroy để hủy process hay không.

### Bài 5 — Pipe deadlock

Vì sao không nên gọi waitFor trước khi đọc stdout/stderr của process có thể tạo output lớn?

**Đáp án:** Pipe có thể đầy, child bị chặn khi ghi và không thể kết thúc; thread cha tiếp tục chờ nên có thể deadlock.

### Bài 6 — Timeout

Overload waitFor nhận timeout có từ phiên bản Java nào và trả gì khi hết thời gian?

**Đáp án:** Java 8; trả false nếu process vẫn chưa kết thúc.

### Bài 7 — onExit

`Process.onExit()` có từ phiên bản nào và trả về kiểu gì?

**Đáp án:** Java 9; trả `CompletableFuture<Process>` hoàn tất khi process kết thúc.

### Bài 8 — Phân biệt trạng thái timeout

Timeout có phải exit code do chương trình con trả về không?

**Đáp án:** Không. Timeout là trạng thái chờ của ứng dụng; chỉ khi process kết thúc mới có exit code thực tế.

## 24. Ghi nhớ khi áp dụng trong Java hiện đại

**`waitFor()` chờ tiến trình kết thúc và trả mã thoát; `exitValue()` chỉ đọc mã thoát đã có và ném `IllegalThreadStateException` nếu process vẫn chạy.** Mã 0 thường biểu thị thành công, nhưng ý nghĩa mọi mã phải theo hợp đồng của executable. Exit code khác 0 không tự làm waitFor ném exception.

`waitFor()` có thể bị interrupt; interrupt thread không tự động hủy process. Nếu task bị hủy, ứng dụng cần quyết định có destroy process, đóng stream và giải phóng reader/executor hay không. Không chờ process trước khi tiêu thụ output lớn: đọc stdout/stderr đồng thời để tránh pipe deadlock, sau đó chờ reader hoàn tất và kiểm tra exit code.

Java 8 bổ sung waitFor có timeout, isAlive và destroyForcibly; Java 9 bổ sung onExit với CompletableFuture. Timeout, cancellation, lỗi khởi chạy và exit code là các kết quả khác nhau, nên được biểu diễn riêng. Các nguyên tắc này giúp tích hợp chương trình ngoài có thể quan sát, kiểm soát và xử lý lỗi đúng trong Java hiện đại.
