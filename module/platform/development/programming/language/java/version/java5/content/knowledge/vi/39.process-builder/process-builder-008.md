# Các luồng stdin, stdout và stderr của Process

Khi Java khởi chạy một chương trình bên ngoài bằng `ProcessBuilder`, tiến trình cha có thể giao tiếp với tiến trình con qua ba luồng chuẩn: stdin (đầu vào chuẩn), stdout (đầu ra chuẩn) và stderr (đầu ra lỗi). Trong API `Process`, tên method được đặt theo góc nhìn của tiến trình cha: `getOutputStream()` gửi byte vào stdin của tiến trình con; `getInputStream()` đọc stdout; `getErrorStream()` đọc stderr.

Ba luồng này thường được nối bằng pipe. Nếu tiến trình con ghi nhiều dữ liệu vào stdout hoặc stderr mà tiến trình cha không đọc kịp, pipe có thể đầy và khiến tiến trình con bị chặn. Nếu cha gọi `waitFor()` trước khi tiêu thụ output, cả hai bên có thể chờ nhau và tạo deadlock. Vì vậy, cần thiết kế cách gửi stdin, đọc đồng thời stdout/stderr, đóng luồng và thu hồi tiến trình theo đúng vòng đời.

Bài thuộc chương **ProcessBuilder** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn áp dụng trong Java hiện đại; bài tập trung vào hợp đồng stream của `Process`, quản lý pipe, chuyển hướng output, encoding, xử lý lỗi và phối hợp tiến trình an toàn.

## 1. Ba luồng chuẩn của một tiến trình

Một tiến trình thông thường có ba kênh:

| Luồng | Vai trò trong tiến trình con | Vai trò của tiến trình Java cha |
| --- | --- | --- |
| stdin | Nhận dữ liệu đầu vào | Ghi qua `Process.getOutputStream()` |
| stdout | Ghi kết quả thông thường | Đọc qua `Process.getInputStream()` |
| stderr | Ghi thông báo lỗi/chẩn đoán | Đọc qua `Process.getErrorStream()` |

Tên method có thể gây nhầm vì `getOutputStream()` là output từ phía Java cha, nhưng dữ liệu đi vào stdin của tiến trình con. Ngược lại, `getInputStream()` là input đối với Java cha, nhưng dữ liệu đến từ stdout của tiến trình con.

## 2. Sơ đồ hướng dữ liệu

```text
              Tiến trình Java cha
        +--------------------------------+
        |                                |
        |  Process.getOutputStream()     |
        |          ghi byte              |
        +-------------+------------------+
                      |
                      v
                stdin của con
        +-------------+------------------+
        |          Tiến trình con        |
        |                                |
        |  stdout              stderr   |
        +----+--------------------+------+
             |                    |
             v                    v
       getInputStream()     getErrorStream()
        cha đọc byte          cha đọc byte
```

Khi dùng cấu hình mặc định, `ProcessBuilder` tạo các pipe cho ba luồng. Java cha chịu trách nhiệm gửi dữ liệu đầu vào nếu cần và tiêu thụ output nếu muốn giữ hoặc xử lý kết quả.

## 3. ProcessBuilder và cấu hình pipe mặc định

Ví dụ khởi chạy một chương trình:

```java
ProcessBuilder builder = new ProcessBuilder("some-command", "--version");
Process process = builder.start();
```

`ProcessBuilder` nhận command cùng các đối số thành các phần tử riêng. Không nên ghép toàn bộ lệnh thành một chuỗi rồi giả định Java sẽ tự phân tích cú pháp shell. Nếu thực sự cần shell, phải gọi shell executable và truyền từng đối số theo đúng quy tắc của hệ điều hành.

Với cấu hình mặc định, stdin, stdout và stderr của tiến trình con được nối với các stream của đối tượng `Process`. Nếu ứng dụng không cần tương tác stdin, có thể đóng stream gửi vào để báo cho tiến trình con rằng không còn dữ liệu đầu vào.

`ProcessBuilder` và `redirectErrorStream(boolean)` có từ Java 5; các accessor stream của `Process` đã có từ Java 1.0. Một số tiện ích trong ví dụ dùng phiên bản Java mới hơn: try-with-resources, `StandardCharsets` và redirect file có từ Java 7; lambda có từ Java 8; overload `waitFor(timeout, unit)` và `destroyForcibly()` cũng có từ Java 8. Khi biên dịch cho runtime cũ hơn, cần thay cú pháp/tiện ích tương ứng nhưng vẫn giữ nguyên nguyên tắc quản lý pipe.

## 4. Gửi dữ liệu vào stdin bằng getOutputStream()

`Process.getOutputStream()` trả về output stream của tiến trình cha, được nối tới stdin của tiến trình con:

```java
Process process = new ProcessBuilder("some-command").start();

try (OutputStream childStdin = process.getOutputStream()) {
    childStdin.write("hello\n".getBytes(StandardCharsets.UTF_8));
    childStdin.flush();
}
```

Khi đóng stream, tiến trình con nhận EOF (end-of-file) sau các byte đã gửi. Nhiều chương trình đọc stdin cho đến EOF mới bắt đầu xử lý hoặc mới kết thúc; vì vậy, đóng stream là một phần của giao thức, không chỉ là dọn tài nguyên.

Nếu tiến trình con cần nhiều lượt tương tác, hãy giữ stream mở trong thời gian trao đổi, ghi và flush từng thông điệp theo giao thức, rồi đóng khi hoàn tất. Không đóng ngay sau khi gửi một phần dữ liệu nếu chương trình còn chờ input tiếp theo.

## 5. Đọc stdout bằng getInputStream()

`Process.getInputStream()` cho phép Java cha đọc dữ liệu mà tiến trình con ghi vào stdout:

```java
Process process = new ProcessBuilder("some-command").start();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
            process.getInputStream(),
            StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println("OUT: " + line);
    }
}
```

Đoạn code trên phù hợp khi output là văn bản theo dòng và tiến trình con dùng UTF-8. Nếu output là binary, không dùng `Reader` hoặc `readLine()`; hãy đọc byte trực tiếp từ `InputStream`.

## 6. Đọc stderr bằng getErrorStream()

`Process.getErrorStream()` đọc dữ liệu tiến trình con ghi vào stderr:

```java
Process process = new ProcessBuilder("some-command").start();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
            process.getErrorStream(),
            StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.err.println("ERR: " + line);
    }
}
```

stderr thường dùng cho cảnh báo, lỗi và thông tin chẩn đoán. Tuy nhiên, không nên giả định mọi chương trình đều chỉ ghi lỗi vào stderr hoặc mọi stdout đều là dữ liệu sạch; hợp đồng output tùy thuộc chương trình con.

## 7. Vì sao phải đọc stdout và stderr đồng thời?

Pipe có dung lượng hữu hạn. Nếu tiến trình con ghi stderr liên tục trong khi Java cha chỉ đọc stdout, pipe stderr có thể đầy. Khi đó tiến trình con bị chặn ở lệnh ghi stderr. Java cha lại có thể đang chờ stdout hoặc chờ tiến trình kết thúc, khiến cả hai bên không tiến triển.

Tình huống nguy hiểm:

```text
Java cha: đọc stdout --------------------> chờ thêm output
Tiến trình con: ghi stderr -> pipe đầy -> bị block
Tiến trình con không thể tiếp tục xử lý để tạo stdout
Java cha không đọc stderr nên không giải phóng pipe
```

Không được coi việc gọi `waitFor()` là đủ để tiến trình tự kết thúc. Cha phải tiêu thụ các pipe đang được nối trước hoặc trong lúc chờ tiến trình.

## 8. Deadlock khi waitFor() trước khi đọc output

Mẫu sau có thể deadlock nếu tiến trình con ghi nhiều output:

```java
Process process = new ProcessBuilder("some-command").start();

int exitCode = process.waitFor();
String output = readText(process.getInputStream());
```

Cha chờ tiến trình kết thúc trước khi đọc stdout. Nếu pipe stdout đầy, tiến trình con bị block khi ghi và không thể kết thúc. Cả cha lẫn con đều chờ. `readText()` là helper đọc stream được trình bày ở mục 10; dùng nó ở đây để tập trung vào thứ tự thao tác.

Đọc output trong lúc tiến trình đang chạy; chỉ gọi `waitFor()` theo cách phối hợp với việc drain stdout và stderr.

## 9. Đọc hai luồng bằng hai task đồng thời

Một cách phổ biến là dùng hai task chuyên đọc stdout và stderr. Ví dụ dưới đây dùng executor để hai pipe được tiêu thụ song song:

```java
ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder("some-command").start();

Future<String> stdout = readers.submit(
    () -> readText(process.getInputStream())
);
Future<String> stderr = readers.submit(
    () -> readText(process.getErrorStream())
);

try (OutputStream childStdin = process.getOutputStream()) {
    // Không có input cần gửi; đóng để phát EOF.
}

int exitCode = process.waitFor();
String out = stdout.get();
String err = stderr.get();
readers.shutdown();
```

Hàm `readText()` phải đọc đến EOF và xử lý encoding đúng. Trong ứng dụng thật, cần bảo đảm executor được shutdown trong `finally` hoặc dùng cơ chế quản lý tài nguyên phù hợp; ví dụ này tập trung minh họa hai luồng reader chạy đồng thời.

Nếu tiến trình con cần stdin, gửi đủ dữ liệu và flush trước khi đóng stream. Hai reader vẫn phải chạy trong thời gian con có thể ghi output.

Nếu `waitFor()` hoặc `Future.get()` bị ngắt, cần hủy/dừng tiến trình theo chính sách, khôi phục interrupt flag và đóng các tài nguyên còn sở hữu. Nếu reader task thất bại, không bỏ mặc tiến trình tiếp tục ghi vào pipe mà không có consumer.

## 10. Hàm đọc văn bản theo UTF-8

Một helper đơn giản:

```java
static String readText(InputStream input) throws IOException {
    StringBuilder result = new StringBuilder();
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8))) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
    }
    return result.toString();
}
```

Helper này đọc đến EOF và đóng stream được truyền vào. Nó giữ toàn bộ nội dung trong bộ nhớ, nên chỉ dùng khi output có kích thước được giới hạn hoặc đã biết. Với output lớn/không giới hạn, nên stream từng chunk sang file, parser hoặc consumer thay vì tích lũy tất cả vào một `StringBuilder`.

## 11. Gộp stderr vào stdout bằng redirectErrorStream()

Nếu không cần phân biệt hai kênh, có thể yêu cầu ProcessBuilder gộp stderr vào stdout:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectErrorStream(true);

Process process = builder.start();
try (InputStream combined = process.getInputStream()) {
    // Đọc cả stdout và stderr từ cùng một stream.
}
```

Khi bật `redirectErrorStream(true)`, dữ liệu stderr được nhập vào luồng stdout. Cha chỉ cần tiêu thụ `getInputStream()`; không cần một reader riêng cho stderr. Điều này giảm nguy cơ bỏ quên một pipe, nhưng mất thông tin nguồn của từng dòng: cha không còn biết một byte đến từ stdout hay stderr.

## 12. Chuyển hướng stdout và stderr ra file

Nếu chỉ cần lưu output, có thể chuyển hướng trực tiếp từ tiến trình con ra file:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectOutput(new File("command.out"));
builder.redirectError(new File("command.err"));

Process process = builder.start();
process.getOutputStream().close(); // Không gửi stdin; phát EOF cho tiến trình con.
int exitCode = process.waitFor();
```

Các API redirect file được bổ sung từ Java 7 và vẫn được dùng trong Java hiện đại. Khi đã chuyển hướng ra file, Java cha không đọc nội dung đó qua pipe `getInputStream()` hoặc `getErrorStream()` như cấu hình mặc định. Hãy đọc file sau khi tiến trình hoàn tất nếu cần phân tích kết quả.

Ví dụ cũng chuyển hướng stderr để không còn một pipe lỗi mặc định bị bỏ quên trong lúc cha gọi `waitFor()`.

## 13. Dùng inheritIO() khi muốn kế thừa console của cha

`inheritIO()` nối stdin, stdout và stderr của tiến trình con với các luồng tương ứng của tiến trình Java hiện tại:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.inheritIO();

Process process = builder.start();
int exitCode = process.waitFor();
```

Cách này hữu ích cho công cụ dòng lệnh hoặc tác vụ mà người vận hành cần thấy output trực tiếp trên console. Khi dùng `inheritIO()`, ứng dụng không tự thu thập các stream đó qua `Process` theo cách pipe mặc định.

## 14. Chuyển hướng stdin từ file

Nếu tiến trình con cần đọc dữ liệu từ file, có thể chuyển hướng input:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectInput(new File("input.txt"));
builder.redirectOutput(new File("output.txt"));
builder.redirectError(new File("error.txt"));

Process process = builder.start();
int exitCode = process.waitFor();
```

Java không cần tự copy từng byte vào `getOutputStream()`; hệ điều hành chuyển nội dung file vào stdin của tiến trình. Chọn cách này khi input đã có sẵn trong file và chương trình con hỗ trợ định dạng đó.

## 15. Chọn giữa pipe, merge, file và inheritIO

| Cách cấu hình | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| Pipe mặc định | Cần trao đổi input/output trực tiếp với Java | Phải đọc các pipe kịp thời |
| `redirectErrorStream(true)` | Không cần phân biệt stdout và stderr | Hai kênh được gộp |
| `redirectOutput(file)` / `redirectError(file)` | Cần lưu output để xử lý sau | Quản lý file, dung lượng và quyền truy cập |
| `redirectInput(file)` | Input đã nằm trong file | Không cần ghi qua stream |
| `inheritIO()` | Muốn con dùng console của cha | Java không thu thập stream như pipe riêng |

Chọn theo nhu cầu tương tác, khả năng kiểm soát dung lượng và cách quan sát lỗi. Không mở pipe nếu không có kế hoạch tiêu thụ dữ liệu.

## 16. Encoding: stream là byte, không phải String

Các method của `Process` trả về byte stream. Chúng không tự biết output của chương trình con là UTF-8, Windows-1252 hay encoding khác.

Khi chuyển byte thành text, hai bên phải thống nhất charset:

```java
BufferedReader reader = new BufferedReader(
    new InputStreamReader(
        process.getInputStream(),
        StandardCharsets.UTF_8
    )
);
```

Nếu chương trình con dùng encoding theo locale hoặc cấu hình môi trường, hãy thiết lập encoding rõ ràng cho chương trình đó hoặc đọc byte và giải mã theo giao thức thực tế. Không dùng charset mặc định của JVM như một giả định giao tiếp liên tiến trình.

## 17. Flush, EOF và giao thức stdin

`flush()` đẩy dữ liệu đã buffer xuống stream để tiến trình con có thể nhận sớm. `close()` đóng stdin của tiến trình con và báo EOF:

```java
try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(
            process.getOutputStream(),
            StandardCharsets.UTF_8))) {
    writer.write("first request");
    writer.newLine();
    writer.flush();

    writer.write("second request");
    writer.newLine();
}
// close() phát EOF sau request cuối.
```

Nếu giao thức yêu cầu nhiều request trên cùng một tiến trình, không đóng stream sau từng request. Hãy định nghĩa delimiter, framing, phản hồi và điều kiện kết thúc rõ ràng.

## 18. Kiểm tra exit code và xử lý InterruptedException

Sau khi tiến trình kết thúc, `waitFor()` trả về exit code. Thông thường 0 biểu thị thành công theo quy ước của chương trình; ý nghĩa cụ thể vẫn do chương trình con định nghĩa.

Đoạn kiểm tra exit code dưới đây giả định stdout/stderr đã được drain đồng thời hoặc đã chuyển hướng khỏi pipe. Không dùng `waitFor()` đơn lẻ khi tiến trình con vẫn có thể ghi nhiều dữ liệu vào pipe chưa được đọc.

```java
int exitCode = process.waitFor();
if (exitCode != 0) {
    throw new IOException("Child process failed: " + exitCode);
}
```

`waitFor()` có thể ném `InterruptedException`. Nếu method hiện tại không thể truyền exception lên trên, hãy khôi phục interrupt flag trước khi xử lý hoặc trả về:

```java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for process", e);
}
```

Không nuốt interrupt một cách im lặng. Đây là tín hiệu hủy hoặc điều phối thread từ tầng gọi.

## 19. Timeout và dừng tiến trình

Trong Java hiện đại, có thể chờ với timeout:

```java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

Các overload timeout và `destroyForcibly()` có từ Java 8. Nếu ứng dụng cần tương thích Java 5, phải thiết kế timeout bằng cơ chế riêng; trong ứng dụng hiện đại, ưu tiên API timeout chuẩn.

Dừng tiến trình cha không nhất thiết dừng toàn bộ tiến trình con cháu mà nó đã tạo. Nếu command tạo process tree, cần chính sách quản lý process tree phù hợp với hệ điều hành và phiên bản Java.

## 20. Giới hạn bộ nhớ khi thu thập output

Đọc stdout/stderr vào `StringBuilder` tiện cho output nhỏ, nhưng có thể làm heap tăng không giới hạn nếu chương trình con sinh log lớn hoặc bị lỗi lặp vô tận.

Các lựa chọn an toàn hơn:

- Chuyển hướng ra file có chính sách giới hạn dung lượng và rotation.
- Đọc theo chunk rồi xử lý hoặc ghi tiếp sang sink.
- Giới hạn số byte/ký tự được giữ trong bộ nhớ.
- Chỉ giữ phần đầu/cuối cần cho chẩn đoán, đồng thời ghi nhận rằng output đã bị cắt.
- Đặt timeout và giới hạn tài nguyên cho tiến trình con.

Không dừng đọc pipe chỉ vì buffer capture đã đầy nếu tiến trình con vẫn tiếp tục ghi. Khi không cần giữ thêm dữ liệu, vẫn phải drain và loại bỏ phần dư hoặc chuyển hướng sang sink khác; nếu ngừng đọc, pipe có thể đầy và gây block tiến trình.

## 21. Đóng stream và quản lý vòng đời

Mỗi pipe cần một chủ sở hữu rõ ràng. Với pipe mặc định:

- Đóng `getOutputStream()` khi cha đã gửi xong stdin.
- Đọc `getInputStream()` đến EOF hoặc chủ động hủy quá trình đọc theo chính sách.
- Đọc `getErrorStream()` đến EOF hoặc gộp/chuyển hướng nó.
- Chờ tiến trình kết thúc và kiểm tra exit code.
- Dọn executor, reader, file và process khi có lỗi hoặc timeout.

Nếu dùng task đọc bất đồng bộ, đừng đóng stream từ thread khác một cách tùy tiện trong khi reader đang hoạt động, trừ khi đó là cơ chế hủy đã được thiết kế. Hãy xác định rõ ai chịu trách nhiệm đóng từng stream để tránh đọc dở, treo task hoặc rò rỉ tài nguyên.

## 22. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm hướng `getOutputStream()` | Ghi dữ liệu sai luồng | Đây là stdin của tiến trình con |
| Chỉ đọc stdout, bỏ stderr | Pipe stderr đầy và tiến trình con bị block | Drain đồng thời hoặc gộp/chuyển hướng |
| Gọi waitFor trước khi đọc pipe | Deadlock khi output vượt dung lượng pipe | Đọc output trong lúc tiến trình chạy |
| Không đóng stdin khi con chờ EOF | Tiến trình con chờ mãi input | Flush dữ liệu và đóng khi hoàn tất |
| Giải mã bằng charset mặc định | Văn bản lỗi dấu hoặc sai dữ liệu | Thống nhất charset rõ ràng |
| Thu toàn bộ output vào StringBuilder | Heap có thể tăng không giới hạn | Giới hạn capture hoặc stream ra sink |
| Gộp stderr nhưng vẫn chờ reader stderr có dữ liệu | Luồng stderr riêng không còn output | Đọc stream đã gộp từ getInputStream |
| Nuốt InterruptedException | Mất tín hiệu hủy thread | Khôi phục interrupt flag hoặc truyền exception |
| Retry mọi exit code khác 0 | Lặp tác vụ không an toàn | Xác định exit code và tính idempotent của command |
| Nghĩ destroy() luôn dừng cả process tree | Tiến trình con cháu có thể còn chạy | Quản lý process tree theo môi trường |

## 23. Bài thực hành

### Bài 1: Xác định hướng stream

**Câu hỏi:** Java cha ghi vào `process.getOutputStream()` thì byte đi đâu?

**Đáp án:** Byte đi vào stdin của tiến trình con.

### Bài 2: Tránh deadlock

Tiến trình con ghi 10 MB vào stdout và 10 MB vào stderr. Java cha chỉ đọc stdout rồi gọi waitFor.

**Câu hỏi:** Vì sao tiến trình có thể treo?

**Đáp án:** Pipe stderr có thể đầy. Tiến trình con bị block khi ghi stderr và không kết thúc; cha đang chờ tiến trình thay vì đọc stderr.

### Bài 3: Gửi EOF

Một chương trình con đọc stdin cho đến EOF rồi mới xử lý.

**Câu hỏi:** Sau khi gửi xong input, Java cha phải làm gì?

**Đáp án:** Flush dữ liệu còn buffer và đóng `process.getOutputStream()` để phát EOF.

### Bài 4: Gộp output

**Câu hỏi:** Khi bật `redirectErrorStream(true)`, Java cha đọc output từ stream nào?

**Đáp án:** Đọc stdout qua `getInputStream()`; stderr đã được gộp vào đó.

### Bài 5: Encoding

**Câu hỏi:** Vì sao `new String(bytes)` có thể giải mã sai output của chương trình con?

**Đáp án:** Constructor đó dùng charset mặc định. Cần biết charset của giao thức và chỉ định rõ khi giải mã.

### Bài 6: Output lớn

**Câu hỏi:** Nếu chỉ lưu 1 MB đầu tiên của output, có thể dừng đọc pipe ngay khi đủ 1 MB không?

**Đáp án:** Không nếu tiến trình con còn ghi. Tiếp tục drain và loại bỏ phần dư hoặc chuyển sang sink khác để tránh pipe đầy.

## 24. Quy tắc áp dụng trong Java hiện đại

1. Hiểu đúng hướng dữ liệu: `getOutputStream()` gửi vào stdin; `getInputStream()` đọc stdout; `getErrorStream()` đọc stderr.
2. Với pipe mặc định, luôn có kế hoạch tiêu thụ cả stdout và stderr.
3. Đọc hai luồng đồng thời nếu giữ chúng tách biệt.
4. Dùng `redirectErrorStream(true)` khi không cần phân biệt hai kênh.
5. Đóng stdin sau khi gửi xong để tiến trình con nhận EOF.
6. Thống nhất charset và phân biệt text với binary.
7. Không gọi `waitFor()` trước khi bảo đảm output pipe được drain.
8. Giới hạn bộ nhớ khi capture output; tiếp tục drain ngay cả khi đã ngừng lưu.
9. Kiểm tra exit code, xử lý interrupt và timeout theo vòng đời ứng dụng.
10. Dọn stream, executor và process cả khi có lỗi hoặc hủy.
11. Dùng command arguments riêng và tránh ghép lệnh thành shell string không kiểm soát.
12. Chọn pipe, redirect file hoặc inheritIO theo yêu cầu quan sát và tương tác.

Ba luồng chuẩn là giao thức giao tiếp cơ bản giữa tiến trình cha và tiến trình con. Khi nắm rõ hướng stream, EOF, encoding, dung lượng pipe và cách đọc đồng thời, ứng dụng Java có thể khởi chạy công cụ bên ngoài mà không bị treo, mất output hoặc tiêu thụ bộ nhớ không kiểm soát.

## Tài liệu API tham khảo

- [Process — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html)
- [ProcessBuilder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
- [ProcessBuilder.Redirect — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html)
