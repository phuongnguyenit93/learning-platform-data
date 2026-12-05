# redirectErrorStream và hợp nhất luồng lỗi

## 1. Vì sao cần hợp nhất stdout và stderr?

Một tiến trình con thường có hai luồng output độc lập:

- **Standard output (stdout):** dữ liệu hoặc kết quả chính mà chương trình xuất ra.
- **Standard error (stderr):** thông báo chẩn đoán, cảnh báo và lỗi.

Trong Java, `Process.getInputStream()` đọc stdout của tiến trình con, còn `Process.getErrorStream()` đọc stderr. Nếu ứng dụng chỉ muốn thu thập tất cả output vào một luồng để hiển thị hoặc ghi log, có thể cấu hình `ProcessBuilder.redirectErrorStream(true)`.

Khi bật tùy chọn này, stderr của tiến trình con được hợp nhất vào stdout. Ứng dụng đọc cả hai loại output qua `Process.getInputStream()`; không còn một luồng stderr riêng để thu thập dữ liệu.

`ProcessBuilder` và `redirectErrorStream(boolean)` có từ Java 5 và vẫn là API chuẩn trong Java hiện đại.

## 2. Hai luồng mặc định của Process

Nếu không bật hợp nhất và không chuyển hướng output ra file hoặc console, Process cung cấp ba stream:

| Method | Hướng dữ liệu | Ý nghĩa |
|---|---|---|
| `getOutputStream()` | Java parent → child | Ghi vào stdin của tiến trình con |
| `getInputStream()` | Child → Java parent | Đọc stdout của tiến trình con |
| `getErrorStream()` | Child → Java parent | Đọc stderr của tiến trình con |

Tên method được đặt theo góc nhìn của tiến trình Java đang điều khiển Process. Vì vậy, `getOutputStream()` thực chất là nơi parent gửi dữ liệu vào stdin của child.

Mặc định stdout và stderr là hai pipe riêng. Nếu ứng dụng không đọc một pipe mà tiến trình con ghi đủ dữ liệu vào đó, pipe có thể đầy và làm tiến trình con bị chặn khi ghi.

## 3. Bật redirectErrorStream(true)

Có thể bật hợp nhất ngay trên ProcessBuilder trước khi gọi `start()`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.redirectErrorStream(true);

Process process = builder.start();
```

Sau khi bật, output từ stdout và stderr của child cùng đi vào stream trả về bởi `process.getInputStream()`.

Lời gọi `redirectErrorStream(true)` trả về chính ProcessBuilder để có thể nối chuỗi cấu hình:

```java
Process process = new ProcessBuilder("tool", "--check")
        .redirectErrorStream(true)
        .start();
```

Tên executable và tham số trong ví dụ phụ thuộc chương trình có trên PATH. Truyền từng argument thành phần tử riêng giúp tránh phải tự ghép câu lệnh shell.

## 4. Đọc output đã hợp nhất qua getInputStream()

Khi hợp nhất, chỉ cần một reader để nhận cả stdout và stderr:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

Process process = new ProcessBuilder("tool", "--check")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Child không cần dữ liệu stdin.

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                Charset.defaultCharset()))) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}

int exitCode = process.waitFor();
System.out.println("exitCode=" + exitCode);
```

Ví dụ dùng try-with-resources (Java 7 trở lên). Với chương trình thực tế, chọn charset theo tài liệu của công cụ con; `Charset.defaultCharset()` chỉ phù hợp nếu encoding của child khớp với charset mặc định của JVM.

Đọc đến EOF trước khi gọi `waitFor()` giúp tiến trình con tiếp tục ghi output mà không bị pipe đầy. Ví dụ này giả định child sẽ kết thúc; nếu child chạy lâu hoặc có thể treo, cần thêm chính sách timeout và hủy tiến trình.

## 5. getErrorStream() còn dữ liệu không?

Khi `redirectErrorStream(true)` được bật, stderr đã được nối vào stdout. Theo hợp đồng Process, stream trả về bởi `getErrorStream()` sẽ không cung cấp byte output riêng của stderr; việc đọc stream này cho kết quả EOF.

```java
import java.io.InputStream;

Process process = new ProcessBuilder("tool")
        .redirectErrorStream(true)
        .start();

InputStream combined = process.getInputStream();
InputStream separateError = process.getErrorStream();

// Đọc output đã hợp nhất từ combined.
// separateError không còn chứa stderr riêng.
```

Không tạo hai reader rồi chờ dữ liệu từ cả hai stream sau khi đã bật hợp nhất. Reader cho stderr riêng sẽ không nhận được thông báo lỗi; chúng đã nằm trong stream kết hợp.

Nếu cần phân biệt output chính và lỗi để áp dụng mức log, xử lý hoặc lưu trữ khác nhau, không bật hợp nhất.

## 6. Sơ đồ luồng dữ liệu trước và sau khi hợp nhất

Mặc định, hai luồng độc lập:

```text
Java parent                         Child process
-----------                         -------------
process.getInputStream()  <--------- stdout
process.getErrorStream()  <--------- stderr
process.getOutputStream() ---------> stdin
```

Khi bật `redirectErrorStream(true)`:

```text
Java parent                         Child process
-----------                         -------------
process.getInputStream()  <--------- stdout
                           <--------- stderr (merged)
process.getErrorStream()  <--------- no separate error bytes
process.getOutputStream() ---------> stdin
```

Hợp nhất chỉ thay đổi đường đi của output. Nó không làm thay đổi stdin và không tự gửi dữ liệu đầu vào cho child.

## 7. Hợp nhất không gắn nhãn nguồn của từng dòng

Sau khi hợp nhất, ứng dụng nhận một luồng byte chung. Mỗi dòng không tự mang metadata cho biết nó đến từ stdout hay stderr.

Ví dụ child có thể ghi:

```text
Starting task
WARNING: configuration is incomplete
Task completed
```

Ứng dụng chỉ đọc được các byte theo thứ tự xuất hiện trên luồng kết hợp. Nếu cần biết dòng cảnh báo vốn được ghi qua stderr hay stdout, thông tin đó đã không còn được biểu diễn thành hai kênh riêng.

Nếu cần giữ provenance, hãy để hai stream độc lập và gắn nhãn ở phía parent khi đọc từng stream.

## 8. Thứ tự output khi hợp nhất

Hợp nhất giúp parent quan sát một luồng thay vì hai pipe, nhưng không bảo đảm thứ tự logic mà các thread trong child dự định ghi.

Các yếu tố có thể ảnh hưởng thứ tự quan sát:

- stdout và stderr có thể được buffer khác nhau.
- Nhiều thread trong child có thể ghi đồng thời.
- Child có thể gom dữ liệu trong buffer rồi mới flush.
- Một lần ghi lớn có thể được chia thành nhiều thao tác ghi ở tầng thấp.

Do đó, đừng dùng thứ tự dòng hợp nhất như một giao thức đồng bộ hoặc bằng chứng chính xác về thứ tự sự kiện nội bộ của child. Nếu thứ tự nghiệp vụ quan trọng, child nên ghi sequence number/timestamp hoặc phát một kênh event có cấu trúc.

## 9. redirectErrorStream(true) và redirectError(...)

ProcessBuilder cũng có `redirectError(File)` và `redirectError(Redirect)` để chuyển stderr tới một đích riêng. Khi `redirectErrorStream(true)` được bật, cấu hình redirectError riêng bị bỏ qua vì stderr đã được nhập vào stdout.

Ví dụ:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder("tool", "--run");

builder.redirectError(new File("error.log"));
builder.redirectErrorStream(true);

// stderr được nhập vào stdout; error.log không còn là đích riêng.
Process process = builder.start();
```

Không cấu hình redirectError riêng rồi kỳ vọng vừa hợp nhất vừa ghi stderr sang file đó. Hai chính sách này loại trừ nhau ở cấp ProcessBuilder.

Nếu muốn stdout và stderr cùng ghi vào một file, hãy hợp nhất trước rồi chuyển hướng stdout tới file bằng `redirectOutput`.

## 10. Hợp nhất và redirectOutput(file)

Có thể hợp nhất stderr vào stdout rồi chuyển luồng kết hợp tới một file:

```java
import java.io.File;

File logFile = new File("process.log");

ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);
builder.redirectOutput(logFile);

Process process = builder.start();
process.getOutputStream().close(); // Không gửi input cho child.
int exitCode = process.waitFor();
```

Cả stdout lẫn stderr của child được ghi vào `process.log`. Parent không cần đọc pipe output trong trường hợp này.

Khi stdout đã được redirect ra file, `process.getInputStream()` không cung cấp dữ liệu output để đọc từ parent. Tương tự, do stderr đã được hợp nhất, `getErrorStream()` không cung cấp kênh stderr riêng.

`redirectOutput(File)` và các kiểu Redirect được bổ sung sau Java 5; đây là API hiện hành trong Java hiện đại. Ví dụ dùng File để thể hiện đích redirect.

## 11. Hợp nhất và redirectOutput(INHERIT)

Nếu muốn output của child xuất hiện trực tiếp ở console hoặc nơi nhận output của tiến trình cha, dùng `Redirect.INHERIT`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);
builder.redirectOutput(ProcessBuilder.Redirect.INHERIT);

Process process = builder.start();
process.getOutputStream().close(); // Không gửi input cho child.
int exitCode = process.waitFor();
```

stdout và stderr của child cùng đi tới đích stdout được kế thừa. Parent không cần đọc output qua `getInputStream()`.

Vì output đã được chuyển hướng khỏi pipe của parent, `getInputStream()` không cung cấp dữ liệu output để đọc ở parent.

Cách này tiện cho lệnh tương tác hoặc tác vụ quản trị mà người vận hành cần nhìn log trực tiếp. Nó làm giảm khả năng parent xử lý từng dòng, lọc nội dung hoặc lưu theo cấu trúc riêng.

## 12. Không để pipe đầy gây deadlock

Một lỗi phổ biến là gọi `waitFor()` trước khi đọc output:

```java
Process process = new ProcessBuilder("tool", "--verbose")
        .redirectErrorStream(true)
        .start();

int exitCode = process.waitFor(); // Có thể chờ mãi nếu pipe đầy.

// Chỉ đọc sau waitFor là quá muộn nếu child bị chặn khi ghi.
```

Nếu child ghi nhiều output hơn dung lượng pipe, child sẽ bị chặn chờ parent đọc. Parent lại đang chờ child kết thúc bằng `waitFor()`. Hai phía chờ nhau tạo thành deadlock.

Với output được capture vào pipe, hãy bắt đầu đọc ngay sau `start()` và tiếp tục đọc cho tới EOF. Chỉ sau khi stream kết thúc mới gọi waitFor trong mô hình đọc đồng bộ đơn giản.

Khi giữ stdout/stderr riêng, cần đọc đồng thời cả hai stream; đọc tuần tự một stream có thể khiến pipe còn lại đầy.

## 13. Đóng stdin khi child không cần input

Một số chương trình con chỉ kết thúc sau khi nhận EOF từ stdin. Nếu parent không gửi dữ liệu nhưng vẫn để `process.getOutputStream()` mở, child có thể chờ input vô hạn.

Đóng stream này để báo EOF:

```java
Process process = new ProcessBuilder("tool", "--batch")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close();

// Tiếp tục đọc process.getInputStream() đến EOF.
// Sau đó gọi process.waitFor().
```

Chỉ đóng stdin sau khi đã gửi xong dữ liệu cần thiết. Nếu child cần nhận input, hãy ghi dữ liệu, flush khi phù hợp và đóng stream khi không còn dữ liệu nữa.

Đóng stdin không đồng nghĩa đóng stdout hoặc stderr của child.

## 14. Charset của output tiến trình con

Process cung cấp byte stream, không phải Reader có encoding được khai báo. Parent phải giải mã byte thành ký tự bằng charset mà child sử dụng.

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

Process process = new ProcessBuilder("tool", "--help")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Ví dụ child không cần stdin.

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
```

Ví dụ giả định công cụ con xuất UTF-8. `StandardCharsets` có từ Java 7. Nếu công cụ dùng encoding theo locale hoặc cấu hình riêng, hãy đọc tài liệu công cụ và cấu hình child/parent đồng bộ.

Không dùng charset sai rồi kết luận dữ liệu bị hỏng trong child. Lỗi có thể chỉ nằm ở bước decode của parent.

## 15. Khi output có thể rất lớn

Đọc toàn bộ output vào một String hoặc byte array có thể tiêu tốn nhiều bộ nhớ. Với công cụ tạo log dài, xử lý từng dòng hoặc chuyển tiếp theo chunk:

```java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {

    String line;
    while ((line = reader.readLine()) != null) {
        logLine(line);
    }
}
```

`logLine` là hàm ứng dụng tự định nghĩa. Cần tránh xử lý mỗi dòng quá chậm khiến parent không đọc kịp tốc độ child; nếu sink log bị nghẽn, pipe vẫn có thể đầy.

Với output nhị phân, không dùng BufferedReader hoặc readLine. Đọc byte theo buffer và ghi sang đích tương ứng.

## 16. Timeout và hủy tiến trình

`Process.waitFor(timeout, unit)` có từ Java 8 và cho phép chờ tiến trình trong một khoảng thời gian. Nếu output vẫn được capture qua pipe, việc đọc đồng bộ có thể đang block và không quay lại để kiểm tra timeout.

Một phương án đơn giản cho lệnh không cần xử lý output trực tiếp là redirect output ra file/inherit rồi chờ có timeout:

```java
import java.io.File;
import java.util.concurrent.TimeUnit;

ProcessBuilder builder = new ProcessBuilder("tool", "--batch");
builder.redirectErrorStream(true);
builder.redirectOutput(new File("process.log"));

Process process = builder.start();
process.getOutputStream().close();

boolean finished = process.waitFor(30, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();

    if (!process.waitFor(5, TimeUnit.SECONDS)) {
        process.destroyForcibly().waitFor();
    }
}
```

`destroyForcibly()` có từ Java 8. Nếu cần capture output đồng thời với timeout, tổ chức một task đọc stream riêng và phối hợp timeout, hủy process, đóng stream và chờ task reader kết thúc. Không block thread điều phối ở thao tác read vô hạn rồi kỳ vọng cùng thread đó tự kiểm tra timeout.

Việc hủy Process không nhất thiết tự hủy mọi tiến trình con do child tạo ra. Nếu công cụ khởi chạy thêm process, cần chính sách quản lý process tree phù hợp với nền tảng và quyền của ứng dụng.

## 17. Đọc riêng stdout và stderr khi cần phân loại

Nếu cần gắn nhãn output, giữ `redirectErrorStream(false)` (mặc định) và đọc đồng thời hai stream.

Ví dụ dùng hai task độc lập:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void copyLines(InputStream stream, String label) {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(stream, StandardCharsets.UTF_8))) {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println(label + ": " + line);
        }
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
}

Process process = new ProcessBuilder("tool", "--run").start();
process.getOutputStream().close(); // Ví dụ child không cần stdin.
ExecutorService readers = Executors.newFixedThreadPool(2);

Future<?> stdout = readers.submit(
        () -> copyLines(process.getInputStream(), "OUT"));
Future<?> stderr = readers.submit(
        () -> copyLines(process.getErrorStream(), "ERR"));

int exitCode = process.waitFor();
stdout.get();
stderr.get();
readers.shutdown();
```

Đây là fragment minh họa cho Java 8 trở lên vì dùng lambda. Code sản phẩm cần bảo đảm executor được shutdown trong finally hoặc try-with-resources phù hợp với phiên bản JDK. Nếu reader task lỗi, phải thu thập lỗi và hủy process theo chính sách thay vì bỏ qua Future.

Không dùng mẫu này khi đã bật redirectErrorStream(true): stream stderr riêng không còn dữ liệu để đọc.

## 18. Khi nào nên hợp nhất, khi nào nên giữ riêng?

| Nhu cầu | Cấu hình phù hợp |
|---|---|
| Hiển thị tất cả output như một log | `redirectErrorStream(true)` |
| Ghi stdout và stderr chung một file | Hợp nhất rồi `redirectOutput(file)` |
| Hiển thị trực tiếp output ở console | Hợp nhất rồi redirect output INHERIT |
| Lưu stdout thành kết quả, stderr thành log lỗi riêng | Giữ hai stream riêng và đọc đồng thời |
| Gắn mức INFO/ERROR theo nguồn | Giữ hai stream riêng |
| Giao thức yêu cầu stdout chỉ chứa dữ liệu máy đọc | Giữ stdout riêng, stderr riêng |
| Tool nhỏ chỉ cần thu thập chẩn đoán | Hợp nhất thường đơn giản hơn |

Không có cấu hình tối ưu cho mọi chương trình. Quyết định dựa vào việc parent có cần biết nguồn output, có cần xử lý hai kênh khác nhau và có cần bảo toàn stdout thuần dữ liệu hay không.

## 19. Không dùng shell redirection thay cho ProcessBuilder khi không cần

Có thể thấy các lệnh shell như `2>&1` để hợp nhất stderr vào stdout. Tuy nhiên, khi chỉ cần hành vi này trong Java, dùng `redirectErrorStream(true)` sẽ rõ ràng hơn và không phụ thuộc cú pháp shell.

```java
Process process = new ProcessBuilder(
        "tool", "--input", "data.txt")
        .redirectErrorStream(true)
        .start();
```

ProcessBuilder truyền command và từng argument cho tiến trình được khởi chạy; nó không tự động diễn giải pipe, wildcard, biến môi trường hay toán tử redirect của shell.

Nếu thật sự cần shell pipeline, phải gọi shell phù hợp với hệ điều hành và truyền câu lệnh theo cú pháp shell đó. Không ghép dữ liệu không tin cậy vào một chuỗi shell; ưu tiên argument list để tránh command injection.

## 20. ProcessBuilder là cấu hình có thể thay đổi

`ProcessBuilder` giữ command, environment, working directory và redirect configuration trước khi start. Cần hoàn tất cấu hình trước khi khởi chạy:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(
        "tool", "--report", "daily");

builder.directory(new File("work"));
builder.redirectErrorStream(true);

Process process = builder.start();
```

Không nên chia sẻ một ProcessBuilder đang được thay đổi giữa nhiều thread mà không đồng bộ. Mỗi lần chạy độc lập thường nên tạo builder riêng để tránh lẫn command, directory hoặc redirect configuration giữa các lần khởi chạy.

Thay đổi builder sau khi đã gọi start không làm thay đổi cấu hình của Process đã chạy.

## 21. Exit code không thay thế việc đọc output

Sau khi tiến trình kết thúc, `waitFor()` trả về exit code. Đây là tín hiệu thành công/thất bại theo quy ước của chương trình con; nội dung stdout/stderr là dữ liệu chẩn đoán hoặc kết quả.

```java
Process process = new ProcessBuilder("tool", "--validate")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Child chỉ tạo output.

StringBuilder output = new StringBuilder();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        output.append(line).append(System.lineSeparator());
    }
}

int exitCode = process.waitFor();

if (exitCode != 0) {
    throw new IllegalStateException(
            "Tool failed with exit code " + exitCode
            + ": " + output);
}
```

Không giả định mọi chương trình đều dùng exit code 0/1 giống nhau; đọc tài liệu của tool. Một số công cụ dùng mã riêng cho cảnh báo, lỗi cú pháp hoặc trạng thái cần xử lý.

Nếu output rất lớn, không tích lũy toàn bộ trong StringBuilder; ghi log theo dòng hoặc file.

## 22. Xử lý lỗi khi start và khi đọc process

`ProcessBuilder.start()` có thể ném IOException nếu executable không tồn tại, không có quyền chạy hoặc không thể tạo process. Việc đọc stream cũng có thể gặp IOException. `waitFor()` có thể bị interrupt.

Mẫu xử lý cần giữ nguyên nguyên nhân và khôi phục interrupt flag khi phù hợp:

```java
try {
    Process process = new ProcessBuilder("tool", "--run")
            .redirectErrorStream(true)
            .start();

    // Đọc output và chờ process tại đây.
} catch (IOException e) {
    throw new IllegalStateException("Cannot start/read tool", e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for tool was interrupted", e);
}
```

Ví dụ trên là khung xử lý; code thực tế phải đặt reader và cleanup trong try/finally để stream được đóng và process không bị bỏ chạy ngoài ý muốn khi lỗi xảy ra.

Không nuốt IOException hoặc InterruptedException rồi tiếp tục coi tiến trình thành công. Trạng thái output không đầy đủ cần được báo rõ.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Bật hợp nhất nhưng vẫn đọc getErrorStream | Không nhận stderr riêng | Đọc getInputStream |
| Chờ waitFor trước khi drain pipe | Child có thể block vì pipe đầy | Đọc output ngay hoặc redirect ra file |
| Chỉ đọc stdout khi hai stream tách riêng | stderr đầy và child bị block | Đọc đồng thời cả hai |
| Nghĩ hợp nhất giữ nhãn nguồn | Không phân biệt được stdout/stderr | Giữ hai stream nếu cần provenance |
| Bật redirectErrorStream rồi redirectError(file) | Redirect stderr riêng bị bỏ qua | Hợp nhất rồi redirectOutput(file), hoặc giữ riêng |
| Giả định thứ tự dòng là thứ tự logic trong child | Buffer/thread có thể làm thứ tự khác dự kiến | Dùng sequence/timestamp trong protocol |
| Decode bằng charset không đúng | Log lỗi ký tự | Thống nhất charset với child |
| Không đóng stdin khi child chờ EOF | Child có thể chờ input vô hạn | Gửi xong thì đóng getOutputStream |
| Capture output không giới hạn vào bộ nhớ | Có thể OutOfMemoryError | Stream ra file hoặc xử lý theo chunk |
| Chờ read vô hạn rồi mới kiểm tra timeout | Thread điều phối không kiểm tra được timeout | Reader task riêng hoặc redirect file |
| Nghĩ ProcessBuilder tự chạy shell | Pipe/redirect shell không hoạt động như mong đợi | Dùng API redirect hoặc gọi shell tường minh |
| Bỏ qua exit code và lỗi đọc | Báo thành công dù tool thất bại | Kiểm tra exit code, IOException và trạng thái reader |

## 24. Bài thực hành

**Bối cảnh:** Một ứng dụng Java gọi công cụ kiểm tra cấu hình. Công cụ ghi kết quả ra stdout, cảnh báo ra stderr và trả exit code khác 0 khi phát hiện lỗi.

### Bài A — Quan sát hai stream mặc định

1. Chạy một command có output trên cả stdout và stderr.
2. Đọc `getInputStream()` và `getErrorStream()` bằng hai reader.
3. Gắn nhãn OUT và ERR cho từng dòng.
4. Đọc đồng thời hai stream để tránh pipe đầy.
5. Kiểm tra exit code sau khi child kết thúc.

### Bài B — Hợp nhất bằng redirectErrorStream

1. Bật `redirectErrorStream(true)` trước start.
2. Chỉ đọc `getInputStream()`.
3. Xác minh cả stdout và stderr xuất hiện.
4. Kiểm tra `getErrorStream()` không còn dữ liệu riêng.
5. Giải thích vì sao không thể phân loại lại nguồn sau khi hợp nhất.

### Bài C — Ghi output hợp nhất ra file

1. Bật redirectErrorStream.
2. Cấu hình redirectOutput tới file log.
3. Chạy công cụ có cả stdout và stderr.
4. Chờ process và kiểm tra exit code.
5. Xác minh file chứa cả hai loại output và parent không cần drain input pipe.

### Bài D — Xử lý timeout và output lớn

1. Tạo child tạo lượng output lớn.
2. Thử chờ waitFor trước khi đọc để quan sát nguy cơ deadlock.
3. Viết reader tiêu thụ output theo dòng hoặc chunk.
4. Thêm timeout và hủy process khi quá hạn.
5. Kiểm tra cleanup stream, reader task và process.

### Bài E — Chọn cấu hình theo hợp đồng

1. Thiết kế command mà stdout là JSON, stderr là diagnostic.
2. Chọn giữ hai stream riêng.
3. Thiết kế command chỉ tạo log văn bản để con người đọc.
4. Chọn hợp nhất và redirectOutput(file).
5. Viết tài liệu charset, exit code và quy tắc version của output contract.

**Tiêu chí hoàn thành:** giải thích đúng tác dụng redirectErrorStream, đọc đúng stream sau hợp nhất, tránh pipe deadlock, chọn đúng redirectOutput, xử lý charset/timeout/exit code và biết khi nào cần giữ stdout/stderr riêng.

## 25. Ghi nhớ trọng tâm

- `ProcessBuilder.redirectErrorStream(true)` hợp nhất stderr của child vào stdout.
- Khi hợp nhất, đọc cả hai loại output qua `Process.getInputStream()`; `getErrorStream()` không còn dữ liệu stderr riêng.
- `getOutputStream()` của Process là stdin của child, không bị ảnh hưởng bởi redirectErrorStream.
- Hợp nhất không gắn nhãn nguồn và không bảo đảm thứ tự logic giữa các thread ghi trong child.
- Có thể hợp nhất rồi redirectOutput ra file hoặc INHERIT để không phải drain pipe trong parent.
- Khi capture qua pipe, đọc output ngay; không gọi waitFor trước rồi mới drain.
- Nếu giữ hai stream riêng, phải tiêu thụ đồng thời stdout và stderr.
- Đóng stdin khi child không cần thêm input để gửi EOF.
- Chọn charset theo output contract của child; Process cung cấp byte stream.
- Dùng timeout và hủy process có phối hợp với reader task; tránh block vô hạn trong thread điều phối.
- Kiểm tra exit code và lỗi I/O; output không thay thế trạng thái kết thúc của process.
- ProcessBuilder và redirectErrorStream có từ Java 5; Redirect, try-with-resources, StandardCharsets, timeout và destroyForcibly được bổ sung ở các phiên bản Java sau nhưng vẫn là API hiện hành.

### Tài liệu tham khảo chuẩn

- [Java SE API — ProcessBuilder.redirectErrorStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html#redirectErrorStream())
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html)
- [Java SE API — ProcessBuilder.Redirect](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html)
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
