# Quản lý quyền sở hữu và đóng các luồng I/O

## 1. ProcessBuilder tạo ranh giới I/O giữa hai tiến trình

Khi Java khởi chạy một chương trình bằng `ProcessBuilder`, JVM của ứng dụng cha và chương trình con là hai tiến trình riêng. Chúng trao đổi dữ liệu qua các luồng mà đối tượng `Process` cung cấp.

Ba phương thức cần nhớ:

- `getOutputStream()`: luồng để tiến trình cha gửi byte vào standard input (stdin) của tiến trình con.
- `getInputStream()`: luồng để tiến trình cha đọc standard output (stdout) của tiến trình con.
- `getErrorStream()`: luồng để tiến trình cha đọc standard error (stderr) của tiến trình con.

Tên phương thức được nhìn từ phía Java parent. Vì vậy, `Process.getOutputStream()` là đầu ra của parent nhưng là đầu vào của child; `getInputStream()` là đầu vào của parent nhưng là đầu ra của child.

Hiểu đúng hướng dữ liệu là nền tảng để đóng stream đúng lúc và tránh deadlock.

Các đoạn mã tập trung vào thao tác I/O đang giải thích. Khi ghép thành lớp hoàn chỉnh, thêm import cho các kiểu được dùng, thường gồm `java.io.*`, `java.nio.charset.Charset` và các kiểu concurrency nếu dùng executor. Những tên như `command`, `requestBytes` và destination là dữ liệu do ứng dụng cung cấp.

## 2. Ai sở hữu các stream?

Khi tiến trình được khởi chạy với pipe mặc định, ứng dụng cha nhận các stream đại diện cho ba kênh I/O của tiến trình con. Ứng dụng cha chịu trách nhiệm đọc hoặc ghi các stream đó và đóng chúng khi hoàn tất.

| Stream từ Process | Phía tiến trình con | Việc parent thực hiện |
| --- | --- | --- |
| `getOutputStream()` | stdin | Ghi request/input vào child |
| `getInputStream()` | stdout | Đọc output bình thường của child |
| `getErrorStream()` | stderr | Đọc thông báo lỗi/chẩn đoán của child |

Đóng một stream chỉ kết thúc kênh I/O tương ứng. Nó không thay thế việc chờ hoặc kết thúc tiến trình. Đóng stdin không đồng nghĩa child đã thoát; đóng stdout ở parent không đồng nghĩa child đã ngừng chạy.

Nếu cấu hình redirect khiến một kênh không còn dùng pipe, stream tương ứng có thể trở thành null stream theo hợp đồng Process. Khi đó không có dữ liệu để đọc/ghi qua stream đó.

## 3. Vòng đời I/O điển hình

Một luồng xử lý thông thường gồm các bước:

1. Tạo ProcessBuilder và cấu hình command, working directory, environment hoặc redirect.
2. Gọi `start()` để tạo tiến trình con.
3. Bắt đầu đọc stdout và stderr ngay khi có thể.
4. Gửi dữ liệu vào stdin nếu giao thức cần input.
5. Flush khi cần đẩy dữ liệu trước khi đóng stdin.
6. Đóng stdin khi parent đã gửi xong và muốn child nhận EOF.
7. Chờ child kết thúc bằng `waitFor()`.
8. Chờ các tác vụ drain hoàn tất và kiểm tra lỗi I/O.
9. Đóng các stream/sink còn thuộc quyền sở hữu của parent.

Điểm quan trọng là phải drain output trong lúc child đang chạy. Không nên chờ child thoát rồi mới bắt đầu đọc output nếu child có thể ghi nhiều dữ liệu.

## 4. Đóng stdin để báo EOF cho tiến trình con

Khi parent ghi xong dữ liệu mà giao thức yêu cầu child đọc đến EOF, hãy đóng `Process.getOutputStream()`. Việc đóng pipe báo cho child rằng parent sẽ không gửi thêm byte nào.

~~~java
Process process = new ProcessBuilder(command).start();

OutputStream childStdin = process.getOutputStream();
try {
    childStdin.write(requestBytes);
    childStdin.flush();
} finally {
    childStdin.close();
}

int exitCode = process.waitFor();
~~~

Ví dụ là đoạn mã minh họa; cần khai báo kiểu dữ liệu và xử lý IOException/InterruptedException trong phương thức bao quanh.

Ví dụ chỉ tập trung vào vòng đời stdin. Chương trình thật phải khởi chạy drain stdout/stderr trước khi chờ process hoặc thực hiện thao tác có thể block.

Nếu không đóng stdin trong một giao thức đọc đến EOF, child có thể tiếp tục chờ dữ liệu và không kết thúc. Parent gọi `waitFor()` trong khi child đang đợi EOF sẽ khiến cả hai chờ nhau.

Chỉ đóng stdin khi đã gửi xong toàn bộ input. Với giao thức tương tác nhiều lượt, giữ stream mở, gửi từng message và flush theo framing/protocol; không đóng sau mỗi message.

## 5. Flush và close có ý nghĩa khác nhau

`flush()` yêu cầu đẩy dữ liệu đang được buffer ở phía parent xuống stream. Nó không báo rằng parent đã gửi xong input.

`close()` kết thúc stream và với stdin của child sẽ báo EOF sau khi dữ liệu đã ghi được chuyển đi.

| Thao tác | Ý nghĩa |
| --- | --- |
| `write(...)` | Ghi thêm byte vào stdin của child |
| `flush()` | Đẩy dữ liệu đang buffer để child có thể nhận |
| `close()` | Kết thúc kênh stdin; child có thể quan sát EOF |

Với child chạy tương tác, parent có thể cần flush sau mỗi request để child phản hồi trước khi parent gửi tiếp. Việc flush chỉ có tác dụng nếu child cũng đọc và xử lý dữ liệu theo giao thức, đồng thời tự flush stdout khi cần gửi phản hồi.

Không dùng close thay cho flush khi vẫn còn cần gửi request tiếp theo.

## 6. Đọc stdout và stderr đến EOF

Hai stream đọc của parent cần được tiêu thụ trong khi child chạy. Nếu child ghi nhiều dữ liệu hơn dung lượng pipe của hệ điều hành, pipe đầy và thao tác ghi của child sẽ bị chặn cho đến khi parent đọc bớt.

~~~java
static void drain(InputStream input, OutputStream destination)
        throws IOException {
    byte[] buffer = new byte[8192];
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            destination.write(buffer, 0, count);
        }
        destination.flush();
    } finally {
        input.close();
    }
}
~~~

Hàm này đọc đến EOF và đóng stream nguồn. Destination thuộc quyền sở hữu của caller; hàm không đóng destination để caller có thể quản lý vòng đời file hoặc sink.

Nếu destination là một bộ nhớ đệm, cần giới hạn dung lượng. Nếu destination là file, cần quản lý lỗi đĩa đầy, quyền ghi và thời hạn lưu trữ.

## 7. Vì sao phải đọc stdout và stderr đồng thời?

stdout và stderr là hai pipe độc lập. Nếu parent chỉ đọc stdout, child có thể ghi đầy pipe stderr rồi bị chặn. Child không thể tiếp tục để đóng stdout, trong khi parent vẫn đang đợi thêm stdout. Đây là một dạng deadlock.

Tình huống tương tự xảy ra nếu parent chỉ đọc stderr mà không đọc stdout.

Cách xử lý:

- Drain cả hai stream đồng thời bằng hai thread hoặc hai tác vụ I/O.
- Hoặc cấu hình gộp stderr vào stdout nếu không cần phân biệt hai kênh.
- Hoặc redirect một/both stream sang file hoặc nơi nhận khác phù hợp.

Không dựa vào việc “chương trình thường chỉ in ít log”. Một phiên bản mới, dữ liệu bất thường hoặc lỗi runtime có thể tạo lượng output lớn hơn dự kiến.

## 8. Khởi chạy hai tác vụ drain riêng

Ví dụ sau dùng hai thread để đọc hai pipe độc lập. Nó dùng cú pháp Java cơ bản, phù hợp với mô hình ProcessBuilder từ Java 5:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

final class StreamDrain implements Runnable {
    private final InputStream input;
    private final OutputStream destination;
    private IOException failure;

    StreamDrain(InputStream input, OutputStream destination) {
        this.input = input;
        this.destination = destination;
    }

    public void run() {
        try {
            drain(input, destination);
        } catch (IOException e) {
            failure = e;
        }
    }

    IOException failure() {
        return failure;
    }
}

Process process = new ProcessBuilder(command).start();

StreamDrain stdoutDrain = new StreamDrain(
        process.getInputStream(), stdoutDestination);
StreamDrain stderrDrain = new StreamDrain(
        process.getErrorStream(), stderrDestination);
Thread stdoutThread = new Thread(stdoutDrain);
Thread stderrThread = new Thread(stderrDrain);

stdoutThread.start();
stderrThread.start();

// Nếu child không cần input, đóng stdin để child nhận EOF.
process.getOutputStream().close();

int exitCode = process.waitFor();

stdoutThread.join();
stderrThread.join();
if (stdoutDrain.failure() != null) {
    throw stdoutDrain.failure();
}
if (stderrDrain.failure() != null) {
    throw stderrDrain.failure();
}
~~~

Ví dụ minh họa một cấu trúc đơn giản; `stdoutDestination` và `stderrDestination` do caller mở và caller phải đóng sau khi hai thread kết thúc. Sau `join()`, thread điều phối có thể đọc trường failure vì join tạo quan hệ happens-before với các hành động của thread đã kết thúc. Ứng dụng thật cần xử lý cả lỗi khởi chạy thread, lỗi đóng stdin và interruption trong cleanup.

Phải bắt đầu hai thread drain trước khi gọi waitFor. Nếu chờ process trước, child có thể bị chặn vì pipe đầy và không bao giờ đạt trạng thái kết thúc.

## 9. Không để một pipe bị bỏ quên khi đọc pipe còn lại

Một cách tưởng như hợp lý nhưng nguy hiểm:

~~~java
readAll(process.getInputStream());
readAll(process.getErrorStream());
int exitCode = process.waitFor();
~~~

Nếu child ghi nhiều stderr trước khi đóng stdout, parent đang đợi EOF của stdout trong khi child bị chặn ghi stderr. Parent không bao giờ chuyển sang đọc stderr.

Đọc tuần tự chỉ an toàn nếu có bảo đảm mạnh rằng một stream không thể đầy trước khi stream kia kết thúc. Với chương trình tổng quát, không nên giả định điều đó.

Nếu cần giữ stdout và stderr riêng, hãy drain đồng thời. Nếu thứ tự liên dòng giữa hai stream quan trọng, lưu ý rằng hai pipe độc lập không cung cấp một thứ tự toàn cục đáng tin cậy.

## 10. Gộp stderr vào stdout khi không cần phân biệt

`ProcessBuilder.redirectErrorStream(true)` yêu cầu stderr của child được gộp vào stdout. Khi đó parent chỉ cần đọc `getInputStream()` để nhận cả hai luồng; `getErrorStream()` trở thành null input stream theo hợp đồng API.

~~~java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectErrorStream(true);

Process process = builder.start();

drain(process.getInputStream(), combinedDestination);
int exitCode = process.waitFor();
~~~

API `redirectErrorStream(boolean)` có từ Java 5. Dùng nó khi một kênh log hợp nhất là đủ, chẳng hạn ghi output của công cụ CLI vào một file.

Không gộp nếu ứng dụng cần phân loại stdout là dữ liệu máy đọc và stderr là chẩn đoán. Khi gộp, ranh giới hai loại output không còn được giữ riêng; thứ tự quan sát cũng phụ thuộc cách child ghi và buffer.

## 11. Redirect stream sang file hoặc kế thừa console

Từ Java 7, `ProcessBuilder` hỗ trợ cấu hình redirect input/output/error qua `ProcessBuilder.Redirect`. Ví dụ redirect output và error sang file:

~~~java
ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectOutput(new File("child.out"));
builder.redirectError(new File("child.err"));

Process process = builder.start();
int exitCode = process.waitFor();
~~~

Có thể dùng `Redirect.INHERIT` để child kế thừa kênh tương ứng của tiến trình cha. Khi redirect, parent không cần tự drain pipe cho kênh đã được redirect; accessor stream tương ứng không còn cung cấp dữ liệu pipe như cấu hình mặc định.

Redirect sang file giúp tránh phải giữ toàn bộ output trong heap. Đổi lại, cần quản lý dung lượng file, quyền truy cập, đường dẫn, retention và thông tin nhạy cảm mà child có thể ghi ra.

## 12. Redirect DISCARD và giới hạn phiên bản

Từ Java 9, `ProcessBuilder.Redirect.DISCARD` cho phép bỏ output trực tiếp thay vì ghi vào pipe hoặc file:

~~~java
ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
builder.redirectError(ProcessBuilder.Redirect.DISCARD);

Process process = builder.start();
int exitCode = process.waitFor();
~~~

Chỉ dùng khi output thực sự không cần cho chẩn đoán, audit hoặc xử lý nghiệp vụ. Bỏ stderr có thể làm mất thông tin cần thiết để điều tra lỗi.

Các mốc phiên bản liên quan:

| API | Phiên bản |
| --- | --- |
| `ProcessBuilder`, `redirectErrorStream` | Java 5 |
| `ProcessBuilder.Redirect`, redirect file và `INHERIT` | Java 7 |
| `Redirect.DISCARD` | Java 9 |

Nếu cần chạy trên Java 5, không dùng `Redirect` hay `DISCARD`; dùng pipe và tự drain, hoặc thiết kế cách chuyển output phù hợp với baseline runtime.

## 13. Stream accessor khi đã redirect

Nếu một kênh được redirect ra file, inherit hoặc discard, parent không còn đọc kênh đó qua pipe mặc định. Theo hợp đồng Process, accessor tương ứng trả về null stream: input stream luôn EOF hoặc output stream bỏ qua byte ghi.

Điều này giúp code có thể đóng stream mà không cần kiểm tra null reference trong những trường hợp redirect chuẩn. Tuy nhiên, không nên dựa vào việc đọc accessor để lấy lại dữ liệu đã redirect ra file.

Hãy cấu hình redirect trước khi gọi `start()`. Thay đổi ProcessBuilder sau khi process đã chạy không làm thay đổi cấu hình I/O của process hiện tại.

## 14. Luồng là byte stream; charset thuộc hợp đồng ứng dụng

Các stream của Process là byte stream. Chúng không tự biết dữ liệu là UTF-8, UTF-16 hay charset khác.

Nếu child phát text, hai bên phải thống nhất encoding. Ví dụ đọc UTF-8 bằng InputStreamReader:

~~~java
InputStreamReader reader = new InputStreamReader(
        process.getInputStream(), Charset.forName("UTF-8"));

BufferedReader text = new BufferedReader(reader);
String line;

while ((line = text.readLine()) != null) {
    handleLine(line);
}
~~~

`Charset.forName` có từ Java 5. `StandardCharsets.UTF_8` có từ Java 7; có thể dùng hằng này trong code có baseline phù hợp.

Không phụ thuộc charset mặc định của máy nếu child và parent trao đổi giao thức văn bản. Nếu output là binary, không chuyển qua Reader; giữ byte stream để tránh hỏng dữ liệu.

## 15. readLine có thể chờ newline hoặc EOF

`BufferedReader.readLine()` trả về một dòng khi gặp dấu kết thúc dòng hoặc EOF. Nếu child ghi một phần phản hồi nhưng không gửi newline và vẫn giữ stdout mở, parent có thể tiếp tục chờ.

Với giao thức tương tác, cần định nghĩa framing rõ:

- Mỗi message kết thúc bằng newline.
- Hoặc có prefix độ dài.
- Hoặc một delimiter được escape theo quy tắc.
- Hoặc biết chính xác số byte cần đọc.

Không dùng readLine cho binary stream hoặc protocol không có newline framing. Cũng không đóng stdin để ép stdout flush; hai hướng stream độc lập và EOF chỉ có ý nghĩa theo giao thức của child.

## 16. Giới hạn output và tránh giữ toàn bộ trong heap

Không nên mặc định đọc toàn bộ output vào `ByteArrayOutputStream` hoặc String nếu child có thể sinh dữ liệu lớn. Một tiến trình lỗi hoặc input bất thường có thể tạo output không giới hạn, gây tăng heap và OutOfMemoryError.

Các lựa chọn:

- Ghi stream vào file với quota/retention.
- Xử lý từng chunk và bỏ phần không cần lưu.
- Giữ một prefix hoặc tail giới hạn để chẩn đoán.
- Đếm số byte và dừng/terminate process nếu vượt policy.
- Dùng bounded queue khi chuyển chunk sang worker khác.

Nếu chỉ giới hạn phần lưu, vẫn phải tiếp tục đọc và bỏ các byte dư cho đến EOF để giải phóng pipe. Ngừng đọc ngay khi đủ quota có thể làm child bị block ở lần ghi tiếp theo.

## 17. Drain nhưng chỉ lưu một lượng dữ liệu giới hạn

Ví dụ sau lưu tối đa `limit` byte vào destination nhưng vẫn đọc hết stream. Caller sở hữu destination và phải đóng nó:

~~~java
static long drainLimited(InputStream input,
                         OutputStream destination,
                         long limit) throws IOException {
    byte[] buffer = new byte[8192];
    long stored = 0;
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            int keep = (int) Math.min((long) count, limit - stored);
            if (keep > 0) {
                destination.write(buffer, 0, keep);
                stored += keep;
            }
            // Các byte vượt limit vẫn được đọc để pipe không bị đầy.
        }
        destination.flush();
        return stored;
    } finally {
        input.close();
    }
}
~~~

Trong ứng dụng thật, xác thực `limit` không âm trước khi đọc và xác định policy khi vượt ngưỡng: chỉ cắt phần lưu, ghi marker, hoặc kết thúc process. Ví dụ này minh họa cắt dữ liệu lưu trữ nhưng vẫn drain; nó không tự giới hạn thời gian hoặc tổng CPU của child.

Nếu destination chậm, thread drain cũng chậm theo. Cần thiết kế backpressure, queue có giới hạn hoặc file sink phù hợp thay vì chuyển output vào một queue không giới hạn.

## 18. Lỗi I/O và exit code là hai tín hiệu khác nhau

Exit code cho biết trạng thái kết thúc mà child báo về. IOException trong thread drain cho biết parent gặp lỗi khi đọc hoặc ghi sink. Hai tín hiệu này cần được kiểm tra độc lập.

Ví dụ:

- Child exit code 0 nhưng parent không ghi được log vì disk full.
- Child exit code khác 0 nhưng stdout/stderr vẫn đọc thành công.
- Parent bị lỗi đọc pipe do process bị terminate.
- Sink bị đóng sớm trong khi drain thread vẫn ghi.

Không bỏ qua exception trong thread drain. Hãy lưu exception vào một Future, AtomicReference hoặc một đối tượng kết quả thread-safe, sau đó kiểm tra sau khi các tác vụ kết thúc.

Không coi exit code 0 là bằng chứng toàn bộ output đã được lưu thành công.

## 19. Đóng stream khi thành công, lỗi hoặc timeout

Cần có cleanup cho mọi đường đi:

- Thành công: gửi xong stdin, drain stdout/stderr, waitFor, join pump và đóng sink.
- Lỗi ghi stdin: đóng stdin, dừng/thu hồi process theo policy và vẫn xử lý output còn lại.
- Lỗi đọc output: ghi nhận lỗi; cân nhắc terminate process vì pipe có thể không còn được drain.
- Timeout: yêu cầu child dừng, chờ trong giới hạn, sau đó cưỡng chế dừng nếu runtime hỗ trợ.
- Thread bị interrupt: khôi phục interrupt status sau cleanup.

`Process.destroy()` có từ Java 5. `destroyForcibly()` và `waitFor(timeout, TimeUnit)` có từ Java 8. Với baseline cũ hơn, ứng dụng cần chiến lược timeout tương thích riêng; không giả định một lời gọi waitFor không giới hạn sẽ tự kết thúc.

Đóng stream không thay thế việc terminate child. Ngược lại, terminate child cũng không thay thế việc đóng stream và join các thread drain.

## 20. Mẫu điều phối và cleanup

Một cấu trúc điều phối nên tách ba việc: gửi input, drain hai output và quản lý process. Pseudocode sau thể hiện thứ tự, không phải một lớp tiện ích hoàn chỉnh:

~~~text
start process
start stdout drain
start stderr drain

try:
    write request to child stdin
    flush if protocol needs immediate delivery
    close child stdin when input is complete

    wait for process completion
    wait for both drain tasks
    inspect exit code and I/O failures
finally:
    close child stdin if still open
    if process is still running:
        destroy according to timeout/failure policy
    close remaining process streams
    close parent-owned output sinks
    join or cancel drain tasks
~~~

Trong triển khai thật, không đóng stdout/stderr trước khi drain task hoàn tất bình thường. Nếu cần hủy, đóng stream có thể giúp unblock reader nhưng phải phối hợp với việc terminate process và xử lý IOException phát sinh do cancellation.

Dùng một lớp quản lý process để gom quyền sở hữu và cleanup, thay vì để nhiều tầng code cùng đóng một stream mà không biết ai chịu trách nhiệm.

## 21. Không nhầm đóng stream với đóng process

Các hành động sau có ý nghĩa riêng:

| Hành động | Tác dụng |
| --- | --- |
| Đóng child stdin | Báo parent đã gửi xong dữ liệu; child nhận EOF |
| Đọc stdout đến EOF | Tiêu thụ toàn bộ output bình thường của child |
| Đọc stderr đến EOF | Tiêu thụ toàn bộ output chẩn đoán của child |
| `waitFor()` | Chờ process kết thúc và nhận exit code |
| `destroy()` | Yêu cầu process kết thúc |
| Đóng sink/file của parent | Giải phóng tài nguyên mà parent mở |

Không dùng `waitFor()` như một cách drain output. Không dùng `close()` như một cách chờ child hoàn tất. Một quy trình đúng cần phối hợp cả I/O và lifecycle.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm getOutputStream là stdout của child | Ghi/đọc sai hướng dữ liệu | Nhớ đây là stdin của child |
| Không đóng stdin sau khi gửi xong | Child đọc đến EOF có thể chờ vô hạn | Close khi giao thức yêu cầu EOF |
| Gọi waitFor trước khi drain output | Child có thể block vì pipe đầy | Drain stdout/stderr ngay khi process chạy |
| Đọc stdout rồi mới đọc stderr | Pipe còn lại có thể đầy và gây deadlock | Drain đồng thời hoặc merge/redirect |
| Chỉ đọc stdout, bỏ stderr | Child có thể block khi ghi log lỗi | Drain stderr hoặc redirect |
| Đóng stdout/stderr quá sớm | Mất output hoặc gây lỗi ghi phía child | Chỉ đóng sau khi drain xong, trừ khi hủy có chủ đích |
| Giữ toàn bộ output trong heap | Có thể OOM với output lớn | Streaming, quota và bounded storage |
| Dùng readLine với protocol không có newline | Reader có thể chờ mãi | Định nghĩa framing theo byte/length/delimiter |
| Dùng charset mặc định | Text có thể lỗi khi chạy khác môi trường | Chọn charset trong hợp đồng process |
| Bỏ qua exception của drain thread | Mất log nhưng vẫn báo thành công | Thu thập và kiểm tra lỗi I/O |
| Nghĩ exit code 0 nghĩa là I/O thành công | Không phát hiện lỗi sink hoặc log | Kiểm tra exit code và lỗi I/O riêng |
| Dùng Redirect.DISCARD trên Java cũ | Không biên dịch | Kiểm tra mốc Java 9 |
| Đóng stream và cho rằng child đã dừng | Process có thể vẫn chạy | Quản lý waitFor/destroy riêng |

## 23. Bài tập thực hành

**Bài tập 1 — Xác định hướng stream.** Viết chương trình cha gửi một dòng vào stdin của child. Child đọc dòng rồi ghi kết quả ra stdout. Chỉ rõ stream nào thuộc phía parent và child.

**Bài tập 2 — EOF.** Viết child đọc đến EOF. Chạy thử khi parent đóng stdin và khi parent giữ stdin mở; giải thích khác biệt.

**Bài tập 3 — Deadlock hai pipe.** Tạo child ghi lượng dữ liệu lớn đồng thời ra stdout và stderr. Viết parent đọc tuần tự để tái hiện nguy cơ block, sau đó sửa thành hai drain thread.

**Bài tập 4 — Gộp stderr.** Dùng redirectErrorStream(true), xác minh output được đọc qua getInputStream và không còn pipe stderr riêng.

**Bài tập 5 — Redirect file.** Trên JDK 7+, redirect stdout/stderr sang hai file. So sánh với pipe và xác định ai chịu trách nhiệm đóng file.

**Bài tập 6 — Giới hạn output.** Viết drainLimited để chỉ lưu prefix có giới hạn nhưng vẫn đọc đến EOF. Kiểm tra child không bị block sau khi vượt quota lưu.

**Bài tập 7 — Charset và framing.** Tạo child ghi UTF-8 có ký tự ngoài ASCII. Đọc bằng charset tường minh; thử readLine khi child không gửi newline và thiết kế framing thay thế.

**Bài tập 8 — Lỗi và timeout.** Mô phỏng sink không ghi được, child không kết thúc và thread drain bị interrupt. Thiết kế cleanup bảo đảm đóng tài nguyên và không bỏ sót lỗi.

**Bài tập 9 — Redirect DISCARD.** Trên JDK 9+, bỏ output không cần thiết. Xác định log nào vẫn phải được giữ để hỗ trợ vận hành và audit.

## 24. Ghi nhớ

- `Process.getOutputStream()` là stdin của child; `getInputStream()` là stdout; `getErrorStream()` là stderr.
- Parent chịu trách nhiệm gửi/đọc và đóng các stream mà nó sở hữu.
- Đóng stdin sau khi gửi xong để child nhận EOF nếu giao thức đọc đến EOF; flush chỉ đẩy dữ liệu và không kết thúc stream.
- Drain stdout và stderr đồng thời trong lúc child chạy để tránh pipe đầy và deadlock.
- Dùng `redirectErrorStream(true)` khi không cần phân biệt hai kênh; dùng redirect file/inherit/discard khi phù hợp với baseline JDK.
- Process stream là byte stream; thống nhất charset và framing với child.
- Giới hạn lượng output lưu nhưng vẫn drain phần dư nếu muốn child tiếp tục chạy bình thường.
- Kiểm tra lỗi I/O của drain/sink riêng với exit code của process.
- `waitFor`, `destroy` và đóng stream là các thao tác khác nhau; cần cleanup cả success, failure, timeout và interruption.
- Ghi rõ phiên bản API: ProcessBuilder và redirectErrorStream có từ Java 5; Redirect từ Java 7; DISCARD từ Java 9; timeout waitFor và destroyForcibly từ Java 8.

