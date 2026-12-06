# ProcessBuilder và mô hình tạo tiến trình con

## 1. ProcessBuilder giải quyết việc chạy chương trình bên ngoài

Một ứng dụng Java đôi khi cần gọi một chương trình hệ điều hành để thực hiện tác vụ riêng: chạy công cụ dòng lệnh, gọi trình biên dịch, chuyển đổi tệp, thực thi tiện ích quản trị hoặc phối hợp với một tiến trình khác. `ProcessBuilder` cung cấp API chuẩn để cấu hình và khởi chạy tiến trình con.

`ProcessBuilder` được đưa vào từ Java 5. Nó nhận lệnh cùng các đối số, cho phép đặt thư mục làm việc, điều chỉnh môi trường, chọn cách gộp luồng lỗi và khởi chạy bằng `start()`. Kết quả là một đối tượng `Process` để ứng dụng giao tiếp với tiến trình con, đọc đầu ra, gửi đầu vào, chờ kết thúc và lấy mã thoát.

Bài thuộc chương **ProcessBuilder** của module **JAVA_VERSION_JAVA5**. Nội dung đặt ProcessBuilder trong bối cảnh phát triển Java hiện đại, tập trung vào ranh giới giữa tiến trình cha và con, command arguments, môi trường, thư mục làm việc, quản lý ba luồng, deadlock do không đọc output, timeout, dọn dẹp tài nguyên và những API được bổ sung ở các phiên bản Java sau.

## 2. ProcessBuilder, Process và hệ điều hành

Hai lớp có vai trò khác nhau:

- `ProcessBuilder` mô tả cách tạo tiến trình: chương trình nào, đối số nào, thư mục nào, môi trường nào và cách chuyển hướng luồng.
- `Process` đại diện cho tiến trình đã chạy: cung cấp luồng vào/ra, chờ kết thúc, đọc exit code và yêu cầu dừng tiến trình.

Luồng làm việc cơ bản:

~~~text
Ứng dụng Java (process cha)
        |
        | cấu hình ProcessBuilder
        v
    ProcessBuilder
        |
        | start()
        v
Tiến trình con của hệ điều hành
        |
        +---- stdin  <---- Process.getOutputStream()
        |
        +---- stdout ----> Process.getInputStream()
        |
        +---- stderr ----> Process.getErrorStream()
~~~

Tên các stream được đặt theo góc nhìn của tiến trình cha:

| API trên Process | Ý nghĩa đối với tiến trình con |
|---|---|
| `getOutputStream()` | Cha ghi vào stdin của con |
| `getInputStream()` | Cha đọc stdout của con |
| `getErrorStream()` | Cha đọc stderr của con |

Đây là điểm dễ nhầm: `Process.getOutputStream()` là luồng cha dùng để gửi dữ liệu cho chương trình con, không phải stdout của con.

Tiến trình con chạy độc lập theo cơ chế của hệ điều hành. Việc tạo tiến trình có chi phí cao hơn một lời gọi method thông thường, có thể thất bại vì executable không tồn tại, thiếu quyền, hết tài nguyên hoặc môi trường không đáp ứng.

## 3. Tạo ProcessBuilder từ danh sách lệnh và đối số

Cách tạo cơ bản:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);
~~~

Phần tử đầu tiên là executable; các phần tử tiếp theo là đối số riêng biệt. Có thể truyền danh sách:

~~~java
List<String> command = new ArrayList<String>();
command.add("git");
command.add("status");
command.add("--short");

ProcessBuilder builder = new ProcessBuilder(command);
~~~

Hoặc cấu hình lại command:

~~~java
builder.command("git", "log", "-5", "--oneline");
~~~

Mỗi phần tử trong danh sách là một argument. Ví dụ:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "tool",
    "--input",
    "report final.csv"
);
~~~

`report final.csv` là một đối số duy nhất có chứa dấu cách. Không cần thêm dấu nháy bao quanh nó; dấu nháy chỉ là cú pháp của một số shell và nếu đưa vào danh sách, chúng có thể trở thành ký tự thực sự của đối số.

Không tự ghép toàn bộ lệnh thành một chuỗi rồi dựa vào quy tắc tách từ của shell. Danh sách argument giúp giữ ranh giới đối số rõ ràng và tránh nhiều lỗi escaping.

## 4. ProcessBuilder không tự chạy qua shell

`ProcessBuilder` khởi chạy executable trực tiếp theo cơ chế của nền tảng. Nó không tự diễn giải các ký hiệu shell như:

- Pipe `|`.
- Redirect `>` hoặc `2>`.
- Wildcard `*`.
- Biến môi trường theo cú pháp shell.
- Chuỗi nối lệnh như `&&` hoặc `;`.

Ví dụ sau không tạo pipeline shell:

~~~java
new ProcessBuilder("tool-a", "|", "tool-b");
~~~

Nó yêu cầu chạy chương trình `tool-a` với hai đối số tiếp theo là `|` và `tool-b`.

Nếu thật sự cần tính năng shell, phải gọi shell như một executable riêng và truyền script theo cú pháp của shell đó. Cách này phụ thuộc hệ điều hành và cần kiểm soát chặt dữ liệu đầu vào. Không nối trực tiếp dữ liệu do người dùng cung cấp vào script shell.

Trong phần lớn trường hợp, hãy gọi executable cần thiết trực tiếp và truyền từng argument. Nếu cần pipeline giữa hai tiến trình, có thể tự nối stream hoặc dùng API pipeline ở Java phiên bản mới hơn.

## 5. Xử lý argument có dấu cách và đường dẫn

Một argument có thể chứa dấu cách, dấu gạch chéo hoặc ký tự Unicode. Hãy đặt toàn bộ giá trị vào một phần tử riêng:

~~~java
String inputFile = "data/report final.csv";

ProcessBuilder builder = new ProcessBuilder(
    "converter",
    "--input",
    inputFile,
    "--format",
    "json"
);
~~~

Không tự thêm dấu nháy quanh `inputFile`. Với đường dẫn executable chứa dấu cách, cũng truyền đường dẫn như một phần tử riêng:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "C:/Program Files/Tools/converter.exe",
    "--version"
);
~~~

Đường dẫn và cách tìm executable phụ thuộc nền tảng. Nếu executable không nằm trong PATH, nên dùng đường dẫn đã xác định theo cấu hình ứng dụng. Trên Windows, tên executable có thể có phần mở rộng; trên Unix-like, file cần quyền thực thi.

Ranh giới argument không thay thế việc xác thực nghiệp vụ. Một chương trình được gọi có thể diễn giải argument bắt đầu bằng dấu gạch ngang thành option. Nếu truyền tên tệp do người dùng chọn, hãy kiểm tra đường dẫn và dùng dấu phân cách kết thúc option như `--` nếu chính executable hỗ trợ.

## 6. Cấu hình thư mục làm việc với directory()

Mặc định, tiến trình con thừa hưởng thư mục làm việc hiện tại của tiến trình Java. Có thể đặt thư mục làm việc bằng `directory(File)`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "git",
    "status",
    "--short"
);

builder.directory(new File("/workspace/project"));
Process process = builder.start();
~~~

Đường dẫn tương đối được chương trình con phân giải theo thư mục làm việc của nó. Điều này ảnh hưởng tới:

- Đường dẫn tệp đầu vào và đầu ra.
- File cấu hình được tìm tương đối.
- Các lệnh thao tác repository.
- Các chương trình sử dụng current working directory để tìm tài nguyên.

Có thể đọc lại thư mục đã cấu hình bằng `builder.directory()`. Nếu giá trị là null, tiến trình dùng thư mục làm việc mặc định của tiến trình cha theo môi trường thực thi.

Dùng đường dẫn tuyệt đối khi vị trí dữ liệu phải rõ ràng. Kiểm tra thư mục tồn tại và có quyền truy cập trước khi chạy nếu tác vụ phụ thuộc vào nó.

## 7. Môi trường của tiến trình con

`builder.environment()` trả về Map chứa các biến môi trường được cung cấp cho tiến trình con. Ban đầu, map thường được khởi tạo từ môi trường của tiến trình Java:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "tool",
    "--check"
);

Map<String, String> environment = builder.environment();
environment.put("APP_MODE", "production");
environment.put("LOG_LEVEL", "info");
~~~

Chỉ ghi đè hoặc thêm biến cần thiết. Không gọi `clear()` nếu chương trình con vẫn cần PATH, HOME, SystemRoot hoặc các biến nền tảng khác.

Có thể xóa một biến cụ thể:

~~~java
builder.environment().remove("UNWANTED_OPTION");
~~~

Tên biến môi trường có phân biệt hoa thường hay không phụ thuộc nền tảng. Windows thường xử lý tên biến không phân biệt hoa thường, trong khi các hệ Unix-like thường phân biệt.

Không truyền bí mật như mật khẩu hoặc token qua command line nếu có lựa chọn an toàn hơn: argument có thể xuất hiện trong danh sách tiến trình, log hoặc công cụ giám sát. Biến môi trường cũng có thể bị tiến trình con hoặc công cụ chẩn đoán quan sát; hãy chọn kênh truyền bí mật theo threat model của hệ thống.

## 8. Khởi chạy bằng start()

`start()` yêu cầu hệ điều hành tạo tiến trình và trả về `Process`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);

Process process = builder.start();
~~~

Các lỗi phổ biến:

- `IOException` nếu executable không thể khởi chạy, không tìm thấy hoặc lỗi I/O khi tạo tiến trình.
- `SecurityException` nếu chính sách bảo mật của runtime/hệ thống từ chối hành động.
- `NullPointerException` hoặc `IllegalArgumentException` nếu command hay cấu hình không hợp lệ theo hợp đồng API.

`start()` không có nghĩa chương trình con đã chạy xong. Nó chỉ tạo tiến trình và trả handle để cha quản lý. Chương trình con có thể kết thúc rất nhanh, tiếp tục chạy lâu, chờ input hoặc bị lỗi khi xử lý tác vụ.

Một ProcessBuilder có thể được cấu hình rồi dùng để gọi `start()` nhiều lần. Mỗi lần gọi tạo một tiến trình mới với cấu hình hiện tại. Không sửa cùng một builder đồng thời từ nhiều thread; hãy tạo builder riêng cho từng tác vụ hoặc đồng bộ việc thay đổi cấu hình.

## 9. Đọc stdout và stderr

Sau khi start, cha có thể đọc đầu ra:

~~~java
Process process = new ProcessBuilder(
    "java",
    "-version"
).start();

BufferedReader stdout = new BufferedReader(
    new InputStreamReader(process.getInputStream())
);

String line;
while ((line = stdout.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
System.out.println("exit=" + exitCode);
~~~

Ví dụ đơn giản này chỉ đọc stdout. Nhiều chương trình ghi thông tin chẩn đoán vào stderr; nếu không đọc, ứng dụng có thể bỏ sót thông báo lỗi.

Để đọc riêng hai stream, phải tiêu thụ cả hai trong lúc tiến trình chạy. Không nên đọc hết stdout rồi mới đọc stderr hoặc ngược lại nếu tiến trình có thể ghi nhiều dữ liệu vào cả hai luồng. Buffer pipe của hệ điều hành có giới hạn; nếu một pipe đầy, tiến trình con có thể chặn khi ghi.

## 10. Gộp stderr vào stdout bằng redirectErrorStream

Nếu không cần phân biệt đầu ra thường và lỗi, có thể gộp hai stream:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);

builder.redirectErrorStream(true);

Process process = builder.start();

BufferedReader output = new BufferedReader(
    new InputStreamReader(process.getInputStream())
);

String line;
while ((line = output.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
~~~

`redirectErrorStream(true)` có từ Java 5. Khi bật, dữ liệu stderr được gộp vào stdout của tiến trình con và cha đọc chung qua `process.getInputStream()`.

Cách này đơn giản khi cần gom log theo một luồng. Tuy nhiên, ứng dụng không còn phân biệt được dòng nào đến từ stdout và dòng nào đến từ stderr. Nếu cần phân loại lỗi hoặc xử lý hai stream khác nhau, hãy đọc đồng thời cả hai thay vì gộp.

Không đọc riêng `getErrorStream()` với kỳ vọng sẽ nhận lại dữ liệu stderr đã được gộp; khi bật chế độ gộp, dữ liệu cần đọc qua input stream của Process.

## 11. Vì sao phải đọc output đồng thời?

Mỗi process thường có pipe riêng cho stdout và stderr. Nếu chương trình con ghi nhiều dữ liệu vào một pipe mà cha không đọc, pipe có thể đầy. Khi đó:

1. Tiến trình con chặn ở thao tác ghi.
2. Tiến trình cha đang chờ một luồng khác hoặc đang chờ process kết thúc.
3. Hai phía không thể tiến tiếp, dẫn tới deadlock.

Mẫu sai thường gặp:

~~~java
String stdout = readAll(process.getInputStream());
int exitCode = process.waitFor();
String stderr = readAll(process.getErrorStream());
~~~

Nếu stderr đầy trong lúc cha đang đọc stdout, tiến trình con có thể bị chặn và không bao giờ đóng stdout.

Các cách xử lý:

- Gộp stderr vào stdout nếu không cần phân biệt.
- Đọc stdout và stderr trên hai thread khác nhau.
- Chuyển hướng output sang file nếu API và nền tảng hỗ trợ.
- Dùng executor để quản lý hai tác vụ đọc stream.
- Giới hạn lượng dữ liệu lưu trong bộ nhớ hoặc ghi dần ra sink.

Không đợi `waitFor()` trước khi bắt đầu tiêu thụ output khi tiến trình có thể tạo nhiều dữ liệu. Reader phải hoạt động trong khi child đang chạy.

## 12. Ví dụ đọc hai stream đồng thời bằng ExecutorService

Ví dụ dưới đây dùng một Callable cho mỗi stream. Đây là cách có thể triển khai từ Java 5:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.concurrent.Callable;

final class StreamCollector implements Callable<String> {
    private final InputStream input;

    StreamCollector(InputStream input) {
        this.input = input;
    }

    public String call() throws IOException {
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, "UTF-8")
        );

        try {
            StringBuilder result = new StringBuilder();
            String line;

            while ((line = reader.readLine()) != null) {
                result.append(line).append('\n');
            }

            return result.toString();
        } finally {
            reader.close();
        }
    }
}
~~~

Khởi chạy hai collector (đoạn mã nằm trong một method có khai báo các exception phù hợp):

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder(
    "tool",
    "--verbose"
).start();

Future<String> stdout = readers.submit(
    new StreamCollector(process.getInputStream())
);

Future<String> stderr = readers.submit(
    new StreamCollector(process.getErrorStream())
);

// Nếu chương trình con không cần input, gửi EOF cho stdin.
process.getOutputStream().close();

int exitCode = process.waitFor();

String out = stdout.get();
String err = stderr.get();

readers.shutdown();

System.out.println("exit=" + exitCode);
System.out.println("stdout=" + out);
System.out.println("stderr=" + err);
~~~

Hai collector bắt đầu đọc ngay sau khi process được tạo. Tiến trình cha có thể chờ process kết thúc rồi lấy kết quả Future, vì các reader vẫn chạy độc lập và tiêu thụ pipe.

Ví dụ minh họa cơ chế. Trong code production, cần xử lý `InterruptedException`, `ExecutionException`, đóng stream trong `finally`, dừng process khi tác vụ bị hủy và giới hạn dung lượng output. Không tích lũy vô hạn stdout/stderr trong StringBuilder nếu chương trình con có thể tạo lượng dữ liệu lớn; hãy ghi theo chunk vào file, log sink hoặc bộ xử lý có giới hạn.

## 13. Gửi dữ liệu vào stdin của tiến trình con

`process.getOutputStream()` là nơi cha ghi dữ liệu mà chương trình con đọc từ stdin:

~~~java
Process process = new ProcessBuilder(
    "sort"
).start();

OutputStream childInput = process.getOutputStream();

childInput.write("banana\napple\n".getBytes("UTF-8"));
childInput.flush();
childInput.close();

BufferedReader result = new BufferedReader(
    new InputStreamReader(process.getInputStream(), "UTF-8")
);

String line;
while ((line = result.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
~~~

Đóng stream stdin báo cho chương trình con rằng cha đã gửi xong input (EOF). Nếu giữ stream mở, chương trình con có thể tiếp tục chờ thêm dữ liệu và không kết thúc.

Nếu giao thức input yêu cầu nhiều message hoặc cần tương tác hai chiều, không đóng stream ngay; hãy thiết kế framing, flush và điều kiện kết thúc rõ ràng. Đồng thời vẫn phải đọc stdout/stderr trong lúc gửi dữ liệu để tránh pipe bị đầy.

Ví dụ gọi `sort` phụ thuộc nền tảng. Trong ứng dụng thực tế, chọn executable có mặt trong môi trường triển khai và xác định encoding mà chương trình đó mong đợi.

## 14. Chờ tiến trình và đọc exit code

`Process.waitFor()` chặn thread hiện tại cho đến khi tiến trình kết thúc và trả mã thoát:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--check"
).start();

int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Thành công");
} else {
    System.err.println("Tiến trình thất bại: " + exitCode);
}
~~~

Mã 0 thường được dùng để biểu thị thành công, nhưng ý nghĩa mã thoát cụ thể do chương trình con quy định. Hãy đọc tài liệu executable thay vì mặc định mọi chương trình dùng cùng một bảng mã lỗi.

`exitValue()` lấy mã thoát nếu process đã kết thúc. Nếu tiến trình còn chạy, phương thức ném `IllegalThreadStateException`:

~~~java
// Chỉ gọi sau khi đã biết process kết thúc.
int exitCode = process.exitValue();
~~~

Trong code thật, có thể dùng `waitFor()` để chờ trước khi gọi `exitValue()`, hoặc xử lý trạng thái theo API có sẵn trong phiên bản Java mục tiêu.

Không gọi waitFor trên thread giao diện hoặc thread phục vụ request nếu tác vụ có thể kéo dài và làm nghẽn xử lý. Có thể gửi công việc chạy tiến trình vào executor riêng và áp dụng timeout theo chính sách của ứng dụng.

## 15. Timeout và hủy tiến trình

Trong Java 5, `Process.waitFor()` không có overload nhận timeout. Nếu cần giới hạn thời gian trên Java 5, ứng dụng phải tự tổ chức watchdog hoặc chạy thao tác chờ trong thread riêng và quản lý hủy tiến trình cẩn thận.

Java 8 bổ sung:

- `Process.waitFor(long, TimeUnit)`: chờ tối đa một khoảng thời gian và trả boolean cho biết process đã kết thúc hay chưa.
- `Process.isAlive()`: kiểm tra tiến trình còn chạy.
- `Process.destroyForcibly()`: yêu cầu kết thúc cưỡng bức.

Ví dụ Java 8+:

~~~java
import java.util.concurrent.TimeUnit;

Process process = new ProcessBuilder("long-task").start();

boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}
~~~

`destroy()` yêu cầu dừng tiến trình theo khả năng của nền tảng; nó không đảm bảo process dừng ngay. `destroyForcibly()` yêu cầu kết thúc cưỡng bức nhưng vẫn cần chờ hoặc kiểm tra trạng thái nếu ứng dụng phải xác nhận process đã kết thúc.

Timeout của tiến trình không tự giới hạn thời gian đọc output, thời gian khởi tạo executable hay thời gian cleanup. Cần xác định rõ timeout toàn tác vụ và cách xử lý khi bị timeout.

## 16. Dừng tiến trình và quản lý vòng đời

Java 5 cung cấp `destroy()` để yêu cầu kết thúc tiến trình khi tác vụ cần bị hủy:

~~~java
Process process = builder.start();

try {
    // đọc/ghi stream và chờ tiến trình hoàn tất bình thường
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Không nên gọi destroy ngay khi tác vụ thành công trước khi đọc hết output hoặc lấy exit code, vì dữ liệu còn trong pipe có thể bị mất. Hãy xác định process đã hoàn tất bình thường trước; chỉ dùng destroy khi cần hủy hoặc cleanup theo chính sách.

Một quy trình quản lý tốt thường gồm:

1. Tạo process.
2. Bắt đầu tiêu thụ stdout/stderr.
3. Gửi stdin nếu cần và đóng khi đã gửi xong.
4. Chờ process trong giới hạn thời gian phù hợp.
5. Đọc kết quả stream và exit code.
6. Nếu timeout hoặc bị hủy, yêu cầu dừng process.
7. Đóng stream và giải phóng executor/reader.

Không bỏ mặc tiến trình con chạy nền ngoài ý muốn khi request cha đã thất bại. Nếu chương trình con tạo thêm tiến trình con, việc dừng process cha có thể không dừng toàn bộ cây tiến trình trên mọi nền tảng.

## 17. Redirect file và inheritIO trong Java 7+

Java 7 bổ sung các API redirect của `ProcessBuilder` thông qua `ProcessBuilder.Redirect`:

- `redirectInput(File)` đọc stdin của process từ file.
- `redirectOutput(File)` ghi stdout ra file.
- `redirectError(File)` ghi stderr ra file.
- `inheritIO()` cho process dùng chung các stream chuẩn của tiến trình Java.

Ví dụ:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "compiler",
    "--version"
);

builder.redirectOutput(new File("compiler-output.txt"));
builder.redirectError(new File("compiler-error.txt"));

Process process = builder.start();
int exitCode = process.waitFor();
~~~

Khi redirect stdout/stderr ra file, cha không cần tự đọc các stream đã được chuyển hướng đó. Tuy nhiên, vẫn phải xem xét stdin và mã thoát.

`inheritIO()` phù hợp với công cụ dòng lệnh muốn hiển thị trực tiếp trên console của ứng dụng cha:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--interactive");
builder.inheritIO();

Process process = builder.start();
int exitCode = process.waitFor();
~~~

Các API redirect và inheritIO thuộc Java 7+, không phải API có từ Java 5. Khi code phải chạy trên Java 5, dùng stream của Process và tự đọc/ghi như các phần trước.

## 18. ProcessHandle trong Java 9+

Java 9 bổ sung `ProcessHandle` để truy vấn thông tin tiến trình và thao tác với tiến trình theo mô hình hiện đại hơn. Từ một Process đã tạo:

~~~java
Process process = new ProcessBuilder("tool").start();

ProcessHandle handle = process.toHandle();

System.out.println(handle.pid());
System.out.println(handle.isAlive());
~~~

`ProcessHandle` có thể cung cấp PID, thông tin tiến trình và quan hệ tiến trình con. API này hữu ích khi cần giám sát process hoặc làm việc với cây tiến trình.

Không giả định PID là định danh bền vững qua các lần khởi động máy hoặc có thể lưu làm khóa nghiệp vụ lâu dài. PID có thể được tái sử dụng sau khi process kết thúc.

`ProcessHandle` và `Process.toHandle()` yêu cầu Java 9+. Chúng bổ sung khả năng quan sát và quản lý, không thay thế việc đọc stdout/stderr, kiểm tra exit code hoặc quy trình cleanup của ứng dụng.

## 19. An toàn khi gọi chương trình ngoài

Chạy executable ngoài mở rộng ranh giới tin cậy của ứng dụng. Cần kiểm soát:

- **Executable:** dùng đường dẫn hoặc tên chương trình đã được cấu hình và kiểm soát; tránh để dữ liệu không tin cậy quyết định chương trình nào sẽ chạy.
- **Arguments:** truyền từng đối số riêng qua danh sách; validate giá trị theo hợp đồng của executable.
- **Shell:** không ghép input người dùng vào script shell. ProcessBuilder không tự cần shell cho lệnh thông thường.
- **Environment:** chỉ truyền biến cần thiết, không vô tình làm lộ token hoặc credential.
- **Working directory:** đặt thư mục làm việc rõ ràng và hạn chế quyền truy cập của process.
- **Output:** giới hạn kích thước dữ liệu được giữ trong bộ nhớ; không ghi log vô hạn hoặc làm lộ bí mật.
- **Timeout:** giới hạn thời gian chạy và xác định hành vi khi process treo.
- **Quyền hệ điều hành:** chạy với tài khoản và quyền tối thiểu cần thiết.

Danh sách argument giảm rủi ro lỗi tách lệnh và shell injection, nhưng không tự ngăn mọi dạng argument injection. Ví dụ, nếu giá trị người dùng bắt đầu bằng `--delete-all`, executable có thể diễn giải nó thành option. Hãy kiểm tra input, dùng option separator nếu chương trình hỗ trợ và không trao quyền rộng hơn nhu cầu.

## 20. Xử lý lỗi và cleanup có cấu trúc

Các tình huống cần xử lý riêng:

| Tình huống | Biểu hiện | Hướng xử lý |
|---|---|---|
| Không khởi chạy được | `IOException` từ `start()` | Kiểm tra executable, quyền và môi trường |
| Process kết thúc với lỗi | Exit code khác quy ước thành công | Đọc stderr và tài liệu mã thoát |
| Output lớn | Pipe đầy hoặc bộ nhớ tăng liên tục | Đọc đồng thời, ghi streaming hoặc redirect |
| Process chờ stdin | `waitFor()` không kết thúc | Gửi dữ liệu và đóng stdin khi hoàn tất |
| Process chạy quá lâu | Không kết thúc trong thời hạn | Áp timeout, destroy và cleanup |
| Thread bị interrupt | `InterruptedException` | Dừng/cleanup process phù hợp và khôi phục interrupt |
| Reader lỗi | `IOException` hoặc `ExecutionException` | Ghi nhận lỗi, dừng process nếu không thể tiếp tục |

Khi bắt `InterruptedException`, đừng nuốt tín hiệu interrupt:

~~~java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Ví dụ trên thể hiện nguyên tắc khôi phục interrupt. Trong code hoàn chỉnh, cần đóng stream và kết thúc executor trong `finally`, đồng thời tránh chặn cleanup vô hạn.

Dùng try-with-resources cho reader/writer trong Java 7+ khi phù hợp. Với Java 5, đóng tài nguyên trong finally. Quy định rõ thành phần nào sở hữu stream để tránh đóng hai lần hoặc đóng trước khi consumer hoàn tất.

## 21. Ví dụ thực hành: chạy công cụ và thu thập kết quả

Ví dụ sau dùng Java 5 API, gộp stderr vào stdout để chỉ cần một reader:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;

public final class ProcessBuilderExample {

    public static int runVersionCommand(File workingDirectory)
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

            return process.waitFor();
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            reader.close();
        }
    }

    public static void main(String[] args) throws Exception {
        int exitCode = runVersionCommand(new File("."));

        if (exitCode != 0) {
            throw new IllegalStateException(
                "Lệnh java -version thất bại: " + exitCode
            );
        }
    }
}
~~~

Ví dụ minh họa cách cấu hình thư mục, gộp stream, đọc output và lấy mã thoát. Lệnh `java` phải có trong PATH của môi trường chạy. Trong hệ thống thật, nên dùng đường dẫn executable đã được cấu hình, xác định charset mà chương trình con sử dụng và bổ sung timeout.

Với chương trình tạo output lớn hoặc có stdout/stderr riêng, dùng hai reader chạy đồng thời như mục 12. Nếu tác vụ cần thời hạn thực thi, dùng API timeout từ Java 8+ hoặc cơ chế watchdog phù hợp với phiên bản mục tiêu.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghép lệnh thành một chuỗi có dấu nháy | Argument bị tách sai hoặc dấu nháy thành dữ liệu | Truyền từng argument |
| Nghĩ ProcessBuilder tự chạy shell | Pipe/redirect/wildcard không được diễn giải | Gọi executable trực tiếp hoặc shell tường minh khi thật sự cần |
| Đọc stdout xong mới đọc stderr | Pipe stderr đầy, process bị chặn | Đọc đồng thời hoặc gộp stream |
| Chờ waitFor trước khi đọc output | Process có thể treo do pipe đầy | Bắt đầu reader trước khi chờ |
| Quên đóng stdin | Child tiếp tục chờ input và không kết thúc | Đóng getOutputStream khi gửi xong |
| Không đọc exit code | Bỏ sót thất bại của lệnh | Kiểm tra mã thoát theo hợp đồng |
| Giữ toàn bộ output không giới hạn | Tăng bộ nhớ hoặc OutOfMemoryError | Giới hạn, stream ra file hoặc sink |
| Không đặt working directory | Tệp tương đối được tìm sai vị trí | Gọi directory(File) |
| Dùng default charset để đọc output | Sai ký tự giữa các môi trường | Chọn charset theo hợp đồng |
| Gọi destroy trước khi thu thập kết quả | Mất output hoặc tác vụ chưa hoàn tất | Chỉ hủy khi timeout/cancel |
| Không xử lý interrupt | Thread mất tín hiệu hủy | Cleanup và khôi phục interrupt |
| Truyền input người dùng vào shell | Nguy cơ command injection | Dùng argument list, validate và tránh shell |
| Dùng API redirect Java 7+ trên Java 5 | Không biên dịch với target cũ | Phân biệt API theo phiên bản |
| Giả định dừng process cha sẽ dừng mọi hậu duệ | Process con có thể còn chạy | Quản lý cây process theo nền tảng và API phù hợp |

## 23. Bài tập tự kiểm tra

### Bài 1 — Vai trò của ProcessBuilder

`ProcessBuilder` và `Process` khác nhau ở điểm nào?

**Đáp án:** ProcessBuilder chứa cấu hình tạo tiến trình; Process đại diện tiến trình đã chạy và cung cấp API giao tiếp, chờ, đọc exit code và dừng.

### Bài 2 — Argument có dấu cách

Muốn truyền một đường dẫn `report final.csv` thành một argument, nên làm thế nào?

**Đáp án:** Đặt toàn bộ đường dẫn vào một phần tử riêng của danh sách command. Không tự thêm dấu nháy shell.

### Bài 3 — Không có shell

`new ProcessBuilder("tool", "|", "other")` có tạo pipeline không?

**Đáp án:** Không. Nó chạy tool với các đối số `|` và `other`. ProcessBuilder không tự diễn giải cú pháp shell.

### Bài 4 — Luồng stdin

API nào của Process dùng để cha ghi dữ liệu vào stdin của tiến trình con?

**Đáp án:** `process.getOutputStream()`.

### Bài 5 — Deadlock output

Vì sao phải đọc stdout và stderr đồng thời khi tiến trình có thể ghi nhiều dữ liệu?

**Đáp án:** Một pipe có thể đầy và làm child chặn khi ghi. Nếu cha đang chờ stream khác hoặc waitFor, hai phía có thể deadlock.

### Bài 6 — Gộp stderr

API nào gộp stderr vào stdout trong ProcessBuilder?

**Đáp án:** `redirectErrorStream(true)`, có từ Java 5.

### Bài 7 — Timeout

Overload `Process.waitFor(timeout, unit)` có từ phiên bản nào?

**Đáp án:** Java 8. Java 5 chỉ có waitFor không timeout; cần tự tổ chức watchdog hoặc cơ chế chờ riêng.

### Bài 8 — Exit code

Có thể mặc định mọi chương trình đều dùng exit code 0 là thành công không?

**Đáp án:** 0 thường là quy ước phổ biến, nhưng ý nghĩa cụ thể do executable quy định. Cần tham chiếu hợp đồng của chương trình.

## 24. Ghi nhớ khi áp dụng trong Java hiện đại

**ProcessBuilder cấu hình và khởi chạy tiến trình con; Process là handle để giao tiếp và quản lý vòng đời của tiến trình đó.** Truyền executable và từng argument riêng, đặt working directory và environment có chủ đích, rồi gọi start. Process.getOutputStream là stdin của child; getInputStream và getErrorStream lần lượt là stdout và stderr của child.

Bắt đầu đọc output ngay khi process chạy. Nếu cần phân biệt stdout/stderr, tiêu thụ hai stream đồng thời; nếu không, có thể gộp bằng redirectErrorStream. Gửi xong stdin thì đóng stream để child nhận EOF. Chờ kết thúc, kiểm tra exit code, áp timeout và dọn dẹp process/reader/executor theo chính sách.

Các API cốt lõi của ProcessBuilder có từ Java 5. Redirect file và inheritIO có từ Java 7; timeout waitFor và destroyForcibly có từ Java 8; ProcessHandle có từ Java 9. Phân biệt rõ phiên bản để chọn API phù hợp với runtime mục tiêu. Khi chạy công cụ bên ngoài, kiểm soát executable, arguments, environment, quyền hệ điều hành, output và thời gian chạy để tiến trình con trở thành một phần có thể quản lý của ứng dụng.
