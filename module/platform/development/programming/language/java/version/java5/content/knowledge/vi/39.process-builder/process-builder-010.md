# Nguy cơ đầy bộ đệm và deadlock khi không tiêu thụ đầu ra

## 1. Bối cảnh và mục tiêu

Khi Java chạy chương trình bên ngoài bằng `ProcessBuilder`, tiến trình con thường gửi kết quả qua standard output (stdout) và lỗi qua standard error (stderr). Hai luồng này được Java biểu diễn bằng `Process.getInputStream()` và `Process.getErrorStream()`.

Đầu ra thường đi qua pipe có bộ đệm hữu hạn của hệ điều hành. Nếu chương trình con ghi nhiều dữ liệu hơn pipe có thể giữ trong khi JVM cha không đọc, tiến trình con có thể bị chặn ngay tại thao tác ghi. Nếu JVM cha đồng thời gọi `waitFor()` và chờ tiến trình kết thúc, hai bên có thể chờ nhau vô hạn: đây là một dạng deadlock.

Vấn đề vẫn áp dụng với Java hiện đại vì `ProcessBuilder` và các stream của `Process` tiếp tục là API chuẩn. Cách xử lý cốt lõi là tiêu thụ stdout và stderr trong lúc tiến trình chạy, hoặc gộp chúng bằng `redirectErrorStream(true)` rồi đọc một stream. Nếu chương trình không cần dữ liệu stdin, hãy đóng stdin của tiến trình con để nó nhận EOF.

Sau bài học, bạn có thể:

- Giải thích vì sao pipe buffer hữu hạn có thể chặn tiến trình con.
- Nhận diện lỗi gọi `waitFor()` trước khi đọc output.
- Hiểu vì sao đọc stdout rồi mới đọc stderr vẫn có thể deadlock.
- Chọn giữa gộp stderr vào stdout và đọc hai stream đồng thời.
- Đóng stdin đúng lúc và tránh deadlock hai chiều.
- Chọn nơi lưu output để không làm đầy heap.
- Xử lý lỗi đọc/ghi stream, interrupt và vòng đời tiến trình.

## 2. Ba stream của Process

Nhìn từ JVM cha, ba stream có ý nghĩa:

| API | Hướng dữ liệu | Nội dung |
| --- | --- | --- |
| `process.getOutputStream()` | JVM cha → tiến trình con | Standard input (stdin) của tiến trình con. |
| `process.getInputStream()` | Tiến trình con → JVM cha | Standard output (stdout) của tiến trình con. |
| `process.getErrorStream()` | Tiến trình con → JVM cha | Standard error (stderr) của tiến trình con. |

Tên gọi dễ gây nhầm: `getInputStream()` là stream để JVM cha đọc, vì dữ liệu được tiến trình con gửi ra. `getOutputStream()` là stream để JVM cha ghi, vì dữ liệu đi vào tiến trình con.

Ví dụ:

~~~java
Process process = new ProcessBuilder("tool", "--version").start();

OutputStream childStdin = process.getOutputStream();
InputStream childStdout = process.getInputStream();
InputStream childStderr = process.getErrorStream();
~~~

Khi khởi chạy, hệ điều hành nối các stream này với các pipe hoặc cơ chế chuyển tiếp tương ứng. Dung lượng pipe hữu hạn và phụ thuộc nền tảng; không dựa vào một con số buffer cố định.

## 3. Vì sao pipe đầy làm tiến trình bị chặn?

Giả sử tiến trình con ghi liên tục vào stdout:

1. Dữ liệu được đưa vào pipe nối stdout của con với input stream của cha.
2. JVM cha không đọc `process.getInputStream()`.
3. Bộ đệm pipe đầy.
4. Lệnh ghi tiếp theo của tiến trình con phải chờ đến khi có chỗ trống.
5. Tiến trình con chưa thể kết thúc vì đang bị chặn khi ghi.

Nếu JVM cha gọi `waitFor()` trước khi đọc stream, cha chờ tiến trình con kết thúc còn con chờ cha đọc dữ liệu. Không bên nào tiến triển.

~~~text
JVM cha                         Tiến trình con
-------                         -------------
waitFor() --------------------> chờ process exit
không đọc stdout                 ghi stdout
                                |
                                v
                         pipe buffer đầy
                                |
                                v
                         bị chặn khi ghi

Cha chờ con kết thúc; con chờ cha tiêu thụ pipe.
~~~

Một chương trình có thể chạy thành công khi output nhỏ vì pipe chưa đầy. Khi output tăng, dữ liệu thay đổi hoặc runtime/hệ điều hành khác, lỗi mới xuất hiện. Đây là lý do không nên xem việc chạy thử với vài dòng output là bằng chứng an toàn.

## 4. Lỗi thường gặp: waitFor trước khi đọc output

Đoạn code sau có nguy cơ deadlock:

~~~java
Process process = new ProcessBuilder("verbose-tool").start();

int exitCode = process.waitFor();

BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()));
String line;
while ((line = reader.readLine()) != null) {
    System.out.println(line);
}
~~~

JVM cha chỉ bắt đầu đọc stdout sau khi tiến trình con đã kết thúc. Nếu output vượt dung lượng pipe, tiến trình con không thể kết thúc để `waitFor()` trả về.

Đọc sau `waitFor()` chỉ có vẻ hoạt động với output nhỏ. Cách đúng là bắt đầu tiêu thụ stream trước hoặc đồng thời với thời gian chạy của tiến trình.

## 5. Chỉ đọc stdout rồi mới đọc stderr cũng có thể deadlock

Một lỗi tinh vi hơn là đọc stdout đến EOF, sau đó mới đọc stderr:

~~~java
// Có nguy cơ deadlock: không dùng cách tuần tự này cho output không giới hạn.
copy(process.getInputStream(), stdoutSink);
copy(process.getErrorStream(), stderrSink);
int exitCode = process.waitFor();
~~~

Giả sử chương trình con ghi stdout và stderr xen kẽ:

1. JVM cha đang đọc stdout và chờ EOF.
2. Tiến trình con ghi nhiều stderr; pipe stderr đầy.
3. Tiến trình con bị chặn khi ghi stderr.
4. Vì tiến trình con chưa kết thúc, stdout chưa đóng; JVM cha không nhận EOF để chuyển sang đọc stderr.

Kết quả là cả hai bên chờ nhau. Đọc từng stream đến EOF theo thứ tự không an toàn nếu tiến trình có thể ghi nhiều dữ liệu lên stream còn lại.

Nếu cần giữ stdout và stderr riêng, phải tiêu thụ đồng thời cả hai. Nếu không cần phân biệt chúng, có thể gộp stderr vào stdout trước khi start.

## 6. Cách đơn giản: gộp stderr vào stdout

`redirectErrorStream(true)` yêu cầu ProcessBuilder chuyển stderr của tiến trình con vào cùng stream với stdout:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("verbose-tool", "--report");
builder.redirectErrorStream(true);

Process process = builder.start();
process.getOutputStream().close(); // Tool không cần stdin.

BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()));
try {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
} finally {
    reader.close();
}

int exitCode = process.waitFor();
~~~

Ở đây:

- stderr được gộp vào stdout khi tạo tiến trình.
- JVM cha chỉ cần đọc `getInputStream()`.
- Reader tiêu thụ dữ liệu trong khi tiến trình đang chạy.
- stdin được đóng vì ví dụ giả định tool không cần input.
- Chỉ gọi `waitFor()` sau khi stream đã được đọc đến EOF.

`redirectErrorStream(true)` có trong Java 5. Nó không ghi output ra file và cũng không giới hạn lượng dữ liệu; JVM cha vẫn phải đọc stream. Khi gộp, ứng dụng không còn nhận stdout và stderr thành hai stream riêng. Thứ tự quan sát là thứ tự dữ liệu đi vào stream gộp, không nên dùng nó để suy luận chính xác thứ tự thời gian của các thao tác bên trong nhiều thread của tiến trình con.

### 6.1. Đọc theo byte khi output không phải văn bản dòng

Nếu output là binary hoặc có thể chứa dòng rất dài, không nên dùng `readLine()` để tích lũy cả dòng trong bộ nhớ. Có thể copy theo buffer:

~~~java
InputStream input = process.getInputStream();
OutputStream sink = new FileOutputStream("combined-output.bin");

try {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        sink.write(buffer, 0, count);
    }
    sink.flush();
} finally {
    input.close();
    sink.close();
}

int exitCode = process.waitFor();
~~~

Đọc theo buffer giúp giới hạn bộ nhớ trung gian. File đích vẫn cần quota, dung lượng trống và chính sách xoay vòng/xóa phù hợp.

## 7. Giữ stdout và stderr riêng: đọc đồng thời

Nếu ứng dụng cần phân loại log hoặc xử lý stderr khác stdout, hãy tạo một luồng đọc cho mỗi stream. Hai luồng đọc phải chạy trong lúc tiến trình con còn hoạt động.

Sơ đồ:

~~~text
                  Process
              +-------------+
stdout pipe <-| stdout      |----> StreamDrainer stdout
stderr pipe <-| stderr      |----> StreamDrainer stderr
stdin  pipe ->| stdin       |<---- JVM cha đóng/gửi input
              +-------------+

                waitFor()
          sau khi hai drainer đã chạy
~~~

Một lớp drainer tối thiểu có thể đọc liên tục và chuyển dữ liệu sang file:

~~~java
import java.io.Closeable;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class StreamDrainer extends Thread {
    private final InputStream source;
    private final OutputStream sink;
    private volatile IOException failure;

    public StreamDrainer(InputStream source, OutputStream sink) {
        this.source = source;
        this.sink = sink;
    }

    public IOException getFailure() {
        return failure;
    }

    public void run() {
        byte[] buffer = new byte[8192];
        boolean sinkAvailable = true;

        try {
            int count;
            while ((count = source.read(buffer)) != -1) {
                if (sinkAvailable) {
                    try {
                        sink.write(buffer, 0, count);
                    } catch (IOException e) {
                        failure = e;
                        sinkAvailable = false;
                        closeQuietly(sink);
                        // Vẫn đọc và bỏ dữ liệu còn lại để pipe không đầy.
                    }
                }
            }

            if (sinkAvailable) {
                sink.flush();
            }
        } catch (IOException e) {
            if (failure == null) {
                failure = e;
            }
        } finally {
            closeQuietly(source);
            closeQuietly(sink);
        }
    }

    private static void closeQuietly(Closeable closeable) {
        try {
            closeable.close();
        } catch (IOException ignored) {
            // Lỗi đóng được bỏ qua ở ví dụ tối giản này.
        }
    }
}
~~~

Điểm quan trọng trong lớp này là nếu ghi file thất bại, drainer vẫn tiếp tục đọc source và bỏ phần dữ liệu còn lại. Nếu thread dừng đọc ngay khi disk đầy, pipe của tiến trình con có thể lại đầy và gây deadlock. Ứng dụng thật cần ghi nhận lỗi sink, giới hạn dung lượng, quyết định hủy process hay tiếp tục bỏ output, và báo lỗi cho caller.

### 7.1. Khởi chạy hai drainer

~~~java
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;

ProcessBuilder builder = new ProcessBuilder(
        Arrays.asList("verbose-tool", "--run"));

FileOutputStream stdoutFile =
        new FileOutputStream("stdout.log");
FileOutputStream stderrFile =
        new FileOutputStream("stderr.log");

Process process = builder.start();
StreamDrainer stdoutDrainer =
        new StreamDrainer(process.getInputStream(), stdoutFile);
StreamDrainer stderrDrainer =
        new StreamDrainer(process.getErrorStream(), stderrFile);

stdoutDrainer.start();
stderrDrainer.start();

// Ví dụ giả định tiến trình con không cần dữ liệu stdin.
process.getOutputStream().close();

int exitCode;
try {
    exitCode = process.waitFor();
    stdoutDrainer.join();
    stderrDrainer.join();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}

if (stdoutDrainer.getFailure() != null) {
    throw stdoutDrainer.getFailure();
}
if (stderrDrainer.getFailure() != null) {
    throw stderrDrainer.getFailure();
}
~~~

Ví dụ cho thấy thứ tự chính:

1. Mở nơi nhận output.
2. Khởi chạy process.
3. Tạo và start cả hai drainer.
4. Đóng stdin nếu không gửi dữ liệu.
5. Chờ process kết thúc.
6. Join hai thread để bảo đảm chúng đã đọc hết và đóng file.
7. Kiểm tra lỗi đọc/ghi sau khi các thread hoàn tất.

Trong code production, cần đóng các file sink nếu `start()` thất bại trước khi tạo drainer; cần dọn stream và process trong mọi nhánh exception. Nếu một sink lỗi, drainer ở trên tiếp tục bỏ output để tránh pipe đầy nhưng báo lỗi qua `getFailure()`. Chính sách có thể thay đổi nếu output phải được bảo toàn tuyệt đối: khi đó hủy process và báo lỗi thay vì tiếp tục chạy mà mất log.

## 8. Đóng stdin để tránh tiến trình con chờ input

Một tiến trình có thể đọc stdin cho đến EOF trước khi xử lý hoặc kết thúc. Nếu JVM cha không gửi dữ liệu nhưng cũng không đóng `process.getOutputStream()`, tiến trình con có thể chờ mãi.

Ví dụ:

~~~java
Process process = new ProcessBuilder("read-until-eof-tool").start();

// Không gửi input; đóng stream để child nhận EOF.
process.getOutputStream().close();
~~~

Nếu cần gửi input, ghi dữ liệu rồi đóng stream:

~~~java
OutputStream childStdin = process.getOutputStream();
try {
    childStdin.write("job=42\n".getBytes("UTF-8"));
    childStdin.flush();
} finally {
    childStdin.close();
}
~~~

Không giữ stdin mở sau khi đã gửi xong dữ liệu nếu chương trình con cần EOF để tiếp tục.

## 9. Deadlock hai chiều khi vừa gửi input vừa nhận output

Một giao thức full-duplex có thể deadlock nếu JVM cha ghi một lượng lớn stdin trước khi đọc stdout/stderr:

1. JVM cha tiếp tục ghi stdin; pipe stdin của tiến trình con đầy.
2. Tiến trình con đang ghi stdout; pipe stdout cũng đầy vì JVM cha chưa đọc.
3. JVM cha bị chặn khi ghi stdin.
4. Tiến trình con bị chặn khi ghi stdout và không đọc thêm stdin.

Hai bên chờ nhau. Khi phải truyền input lớn đồng thời nhận output lớn, cần có writer thread riêng và drainer thread cho stdout/stderr. Đừng ghi toàn bộ input đồng bộ rồi mới bắt đầu đọc output.

Nếu input nhỏ và giao thức của chương trình bảo đảm nó đọc hết input trước khi ghi output, ghi rồi đóng stdin có thể đủ. Nhưng với công cụ không kiểm soát hoặc output không giới hạn, hãy thiết kế tiêu thụ đồng thời cả hai chiều.

## 10. Không để output làm đầy heap

Đọc stream liên tục không đồng nghĩa phải giữ toàn bộ dữ liệu trong RAM. Ví dụ dùng `ByteArrayOutputStream` để capture toàn bộ output có thể làm heap tăng theo kích thước output:

~~~java
ByteArrayOutputStream capture = new ByteArrayOutputStream();
copy(process.getInputStream(), capture);
byte[] allOutput = capture.toByteArray();
~~~

Cách này phù hợp với output nhỏ có giới hạn rõ ràng. Với output lớn:

- Ghi ra file hoặc log sink có quota/rotation.
- Chỉ giữ một phần cuối (tail) nếu mục tiêu là chẩn đoán.
- Đếm byte và từ chối/hủy tác vụ khi vượt giới hạn.
- Bỏ output không cần thiết nhưng vẫn phải đọc stream đến EOF.
- Không dùng readLine() nếu một dòng có thể dài tùy ý.

Không có phương thức Java 5 trong `ProcessBuilder` để redirect stdout/stderr thẳng tới file. `redirectOutput(File)` và `redirectError(File)` được bổ sung từ Java 7; có thể dùng trong ứng dụng chạy trên Java 7+ nếu hợp đồng runtime cho phép. Java 5 cần tự đọc stream và chuyển dữ liệu đến sink.

## 11. Xử lý lỗi của drainer và process

Các lỗi có thể xuất hiện ở những nơi khác nhau:

| Lỗi | Ý nghĩa và cách xử lý |
| --- | --- |
| `IOException` từ `start()` | Không thể tạo process, ví dụ executable hoặc working directory không hợp lệ. |
| `IOException` khi đọc stream | Kết nối stream gặp lỗi; ghi nhận và quyết định hủy process hoặc báo lỗi. |
| `IOException` khi ghi sink | File/log đích có thể đầy hoặc mất quyền; tiếp tục drain-and-discard hoặc hủy process theo chính sách. |
| `InterruptedException` từ `waitFor()/join()` | Thread điều phối bị interrupt; dừng process theo chính sách, khôi phục interrupt flag và truyền lỗi lên. |
| Exit code khác 0 | Process đã kết thúc nhưng báo thất bại theo hợp đồng executable. |

`waitFor()` không tự tiêu thụ stdout/stderr. Nó chỉ đợi tiến trình kết thúc và trả exit code. Phải quản lý stream độc lập.

Khi bị interrupt, không nên nuốt exception rồi tiếp tục chờ. Có thể gọi `destroy()` để yêu cầu kết thúc process, sau đó khôi phục trạng thái interrupt:

~~~java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

`destroy()` yêu cầu kết thúc process; không nên giả định mọi chương trình hoặc process con cháu sẽ dừng tức thì. Java 5 không có overload `waitFor(timeout, TimeUnit)`; overload chờ có timeout được thêm từ Java 8. Với Java 5, timeout cần được thiết kế bằng cơ chế điều phối riêng và phải cân nhắc race condition giữa kiểm tra trạng thái, destroy và process exit.

## 12. Chọn chiến lược tiêu thụ output

| Nhu cầu | Chiến lược |
| --- | --- |
| Không cần phân biệt stdout và stderr | `redirectErrorStream(true)` rồi drain một stream. |
| Cần phân loại stdout và stderr | Hai drainer thread chạy đồng thời. |
| Output lớn hoặc binary | Copy theo byte buffer vào file/sink có quota. |
| Chỉ cần vài dòng chẩn đoán | Capture có giới hạn; vẫn drain phần dư. |
| Không cần output | Drain và bỏ dữ liệu, hoặc redirect tới sink phù hợp; không bỏ mặc pipe. |
| Cần gửi input lớn và nhận output lớn | Writer thread và các reader thread hoạt động đồng thời. |
| Chương trình chờ EOF trên stdin | Gửi xong thì đóng getOutputStream(). |

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `waitFor()` tự đọc output. | Nó chỉ chờ process exit; stdout/stderr vẫn phải được tiêu thụ riêng. |
| Output nhỏ chạy được thì output lớn cũng an toàn. | Pipe buffer hữu hạn; lỗi có thể chỉ xuất hiện khi vượt ngưỡng. |
| Đọc stdout xong rồi đọc stderr luôn an toàn. | Pipe stderr có thể đầy trong khi JVM cha chờ EOF stdout. |
| Chỉ cần một thread đọc stdout. | Nếu stderr riêng có thể đầy, cần đọc stderr đồng thời hoặc gộp stream. |
| redirectErrorStream(true) loại bỏ nhu cầu đọc output. | Nó chỉ gộp hai stream; pipe kết quả vẫn hữu hạn. |
| Có thể giữ toàn bộ output trong ByteArrayOutputStream. | Output lớn có thể làm cạn heap; cần giới hạn hoặc sink ngoài bộ nhớ. |
| Không gửi stdin thì có thể để stream mở. | Child có thể chờ EOF; đóng stdin khi không dùng. |
| Gửi toàn bộ stdin rồi mới đọc stdout luôn ổn. | Hai chiều cùng có thể đầy pipe và chờ nhau. |
| Drainer dừng khi file sink lỗi là vô hại. | Pipe có thể đầy trở lại; cần tiếp tục drain-and-discard hoặc hủy process. |
| destroy() chắc chắn kết thúc toàn bộ process tree. | Hành vi phụ thuộc nền tảng và process con cháu; cần chính sách quản lý riêng. |
| Java 5 có waitFor(timeout, unit). | Overload timeout được thêm từ Java 8. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao gọi `waitFor()` trước khi đọc stdout có thể treo?

**Đáp án:** Pipe stdout có thể đầy; tiến trình con bị chặn khi ghi nên không kết thúc, trong khi JVM cha chờ nó kết thúc.

**Câu 2.** Vì sao đọc stdout đến EOF rồi mới đọc stderr vẫn có thể deadlock?

**Đáp án:** stderr có thể đầy và chặn child trước khi child đóng stdout; parent đang chờ EOF stdout nên không chuyển sang đọc stderr.

**Câu 3.** Khi nào dùng redirectErrorStream(true)?

**Đáp án:** Khi không cần phân biệt hai loại output và muốn chỉ đọc một stream.

**Câu 4.** Nếu cần giữ stdout và stderr riêng thì làm thế nào?

**Đáp án:** Dùng hai reader/drainer hoạt động đồng thời, mỗi reader tiêu thụ một stream.

**Câu 5.** Vì sao phải đóng getOutputStream() khi không gửi stdin?

**Đáp án:** Để tiến trình con nhận EOF nếu nó đang chờ input kết thúc.

**Câu 6.** Nếu ghi file log thất bại, drainer nên làm gì để tránh pipe đầy?

**Đáp án:** Theo chính sách đã chọn, tiếp tục đọc và bỏ phần dư hoặc yêu cầu dừng process; không đơn giản ngừng đọc mà vẫn để child chạy.

**Câu 7.** Vì sao không capture output lớn toàn bộ vào ByteArrayOutputStream?

**Đáp án:** Bộ nhớ tăng theo output và có thể làm cạn heap; nên dùng file/quota, tail buffer hoặc giới hạn byte.

## Ghi nhớ

stdout và stderr của tiến trình con đi qua các stream có bộ đệm hữu hạn. Nếu JVM cha không đọc, pipe đầy có thể chặn child; gọi waitFor trước khi drain hoặc đọc hai stream theo thứ tự có thể gây deadlock. Hãy gộp stderr bằng redirectErrorStream(true) khi không cần phân biệt, hoặc dùng hai drainer chạy đồng thời khi cần tách stream. Đóng stdin khi không dùng, xử lý full-duplex bằng writer/reader đồng thời, và giới hạn nơi lưu output để bảo vệ heap và đĩa. waitFor chỉ chờ exit; nó không thay thế việc tiêu thụ stream.

### Tài liệu tham khảo

- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): stdin/stdout/stderr streams, waitFor và destroy.
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): redirectErrorStream và cấu hình tiến trình.
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html): đọc dữ liệu theo buffer và quản lý stream.
- [Java SE API — OutputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html): ghi dữ liệu và flush/close.
