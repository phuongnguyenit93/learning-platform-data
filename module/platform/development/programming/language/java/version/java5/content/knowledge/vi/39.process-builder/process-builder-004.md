# Thiết lập thư mục làm việc

## 1. Bối cảnh và mục tiêu

Khi Java khởi chạy một chương trình bên ngoài, chương trình con cần một thư mục làm việc để đọc file tương đối, ghi kết quả, tìm cấu hình hoặc tạo log. Thư mục này có thể khác thư mục làm việc của JVM đang chạy ứng dụng.

Java cung cấp ProcessBuilder để cấu hình tiến trình con trước khi gọi start(). Phương thức directory(File) xác định thư mục làm việc của tiến trình con. Nếu không đặt thư mục hoặc truyền null, tiến trình con sử dụng thư mục làm việc hiện tại của tiến trình Java cha tại thời điểm khởi chạy.

Đây là API có từ Java 5 và vẫn được dùng trong ứng dụng Java hiện đại khi gọi công cụ hệ thống, compiler, Git, bộ chuyển đổi tài liệu hoặc chương trình nghiệp vụ. Việc đặt đúng working directory giúp đường dẫn tương đối có ý nghĩa ổn định, nhưng không tự thay đổi thư mục của JVM cha.

Sau bài học, bạn có thể:

- Thiết lập và đọc thư mục làm việc bằng ProcessBuilder.directory().
- Phân biệt working directory của tiến trình con với user.dir của JVM cha.
- Hiểu cách đường dẫn tương đối được diễn giải trong chương trình con.
- Chuẩn hóa và xác thực File trước khi khởi chạy.
- Phân biệt working directory với executable path, classpath và environment.
- Truyền command arguments an toàn, không phụ thuộc shell.
- Thu thập output và xử lý lỗi khởi chạy mà không gây deadlock.

## 2. directory(File) hoạt động như thế nào?

ProcessBuilder cung cấp hai phương thức:

~~~java
ProcessBuilder directory(File directory);
File directory();
~~~

- directory(File) đặt thư mục làm việc cho tiến trình con và trả về chính ProcessBuilder để có thể nối chuỗi cấu hình.
- directory() trả về thư mục đã cấu hình; nếu kết quả là null, ProcessBuilder sẽ dùng working directory hiện tại của tiến trình Java cha khi gọi start().

Ví dụ:

~~~java
import java.io.File;
import java.util.Arrays;

File projectDirectory = new File("D:/workspace/report-job");

ProcessBuilder builder = new ProcessBuilder(
        Arrays.asList("report-tool", "--input", "input.csv"));
builder.directory(projectDirectory);

File configuredDirectory = builder.directory();
System.out.println(configuredDirectory);
~~~

Khi chương trình report-tool mở file tương đối input.csv, hệ điều hành cung cấp working directory của tiến trình con là projectDirectory. Chương trình con có thể tìm file trong thư mục đó mà không cần nhận đường dẫn tuyệt đối cho mọi file.

Trong ví dụ thực tế, executable report-tool phải có thể được hệ điều hành tìm thấy. Việc đặt directory không bảo đảm executable được tìm thấy; vấn đề phân giải executable được trình bày riêng ở phần sau.

### 2.1. Đặt thư mục trước start()

Thay đổi directory sau khi tiến trình đã được tạo không thể đổi working directory của tiến trình đó. Cấu hình ProcessBuilder phải hoàn tất trước lời gọi start():

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.directory(new File("/opt/app/work"));

Process process = builder.start();
~~~

Mỗi lần start() tạo một tiến trình con mới dựa trên cấu hình hiện tại của builder. Nếu muốn chạy tiến trình tiếp theo trong thư mục khác, hãy cập nhật builder trước lần start() tiếp theo hoặc tạo ProcessBuilder mới.

## 3. null và thư mục mặc định

Nếu directory chưa được đặt hoặc được đặt về null:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(null);

System.out.println(builder.directory()); // null
Process process = builder.start();
~~~

Tiến trình con dùng working directory hiện tại của tiến trình Java cha tại thời điểm khởi chạy. null không có nghĩa là thư mục gốc của hệ điều hành, thư mục chứa file JAR hoặc thư mục chứa executable.

Để tránh phụ thuộc môi trường triển khai, nên đặt thư mục rõ ràng khi chương trình con cần đọc/ghi file tương đối. Chỉ dùng null khi kế thừa working directory của ứng dụng cha là chủ đích.

## 4. Working directory của tiến trình con khác user.dir của JVM cha

System.getProperty("user.dir") thường phản ánh thư mục làm việc của JVM hiện tại. ProcessBuilder.directory() chỉ cấu hình thư mục của tiến trình con:

~~~java
String parentDirectory = System.getProperty("user.dir");

ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(new File("/srv/app/jobs"));

System.out.println(parentDirectory);
System.out.println(builder.directory());
~~~

Sau khi gọi start(), thư mục làm việc của JVM cha vẫn như cũ. Các thao tác File tương đối trong code Java cha tiếp tục được diễn giải theo môi trường của JVM cha; chỉ tiến trình con nhận working directory đã cấu hình.

Không có thao tác ProcessBuilder.directory() nào tương đương đổi current directory của toàn bộ JVM. Java cũng không cung cấp API chuẩn để thay đổi working directory của tiến trình cha theo cách portable.

### 4.1. Không suy luận đường dẫn tương đối của Java cha từ directory()

Ví dụ:

~~~java
File childInput = new File("input.csv");
ProcessBuilder builder = new ProcessBuilder("tool", "input.csv");
builder.directory(new File("/srv/app/jobs"));
~~~

Hai đối tượng có ý nghĩa khác nhau:

- File childInput được tạo trong JVM cha; đường dẫn tương đối của nó được diễn giải theo working directory của JVM cha.
- Chuỗi input.csv trong command là đối số gửi cho tiến trình con; chương trình con sẽ diễn giải nó theo working directory /srv/app/jobs nếu nó mở file tương đối đó.

Nếu JVM cha cần đọc chính file đó, hãy tạo File bằng đường dẫn tuyệt đối dựa trên thư mục tương ứng, thay vì giả định directory() đã thay đổi cách Java cha phân giải File.

## 5. Đường dẫn tuyệt đối, canonical path và kiểm tra thư mục

Một File có thể được tạo từ đường dẫn tương đối hoặc tuyệt đối. Với ProcessBuilder, nên chuẩn hóa thư mục làm việc thành đường dẫn tuyệt đối để cấu hình rõ ràng và dễ ghi log:

~~~java
File requestedDirectory = new File("work/jobs");
File absoluteDirectory = requestedDirectory.getAbsoluteFile();

ProcessBuilder builder = new ProcessBuilder("tool");
builder.directory(absoluteDirectory);
~~~

getAbsoluteFile() tạo biểu diễn tuyệt đối dựa trên working directory của JVM cha. Nó không nhất thiết giải quyết symlink hoặc chuẩn hóa mọi khác biệt của hệ thống file.

Nếu cần đường dẫn đã chuẩn hóa hơn, có thể dùng getCanonicalFile():

~~~java
File canonicalDirectory = requestedDirectory.getCanonicalFile();
~~~

getCanonicalFile() có thể ném IOException. Canonical path giúp loại bỏ một số thành phần . và .., giải quyết symlink theo khả năng của hệ thống file và hỗ trợ kiểm tra đường dẫn. Nó không thay thế kiểm tra quyền truy cập.

### 5.1. Xác thực trước khi start()

directory(File) không thay thế validation nghiệp vụ. Trước khi chạy tiến trình, hãy kiểm tra thư mục tồn tại, là directory và có thể truy cập:

~~~java
public static File validateWorkingDirectory(File requested)
        throws java.io.IOException {
    if (requested == null) {
        throw new IllegalArgumentException("Working directory is required");
    }

    File canonical = requested.getCanonicalFile();
    if (!canonical.exists()) {
        throw new IllegalArgumentException("Working directory does not exist");
    }
    if (!canonical.isDirectory()) {
        throw new IllegalArgumentException("Path is not a directory");
    }
    if (!canonical.canRead()) {
        throw new IllegalArgumentException("Working directory is not readable");
    }

    return canonical;
}
~~~

Khả năng đọc không bảo đảm mọi thao tác của chương trình con sẽ thành công. Chương trình có thể cần quyền ghi, quyền thực thi, quyền truy cập file con hoặc quyền theo chính sách của hệ điều hành. Hãy xác định quyền cần thiết theo công việc cụ thể.

Nếu chương trình con cần tạo file trong thư mục, có thể kiểm tra canWrite() như một bước sơ bộ; quyền thực tế vẫn có thể thay đổi giữa lúc kiểm tra và lúc tiến trình ghi file. Luôn xử lý lỗi I/O từ tiến trình con.

### 5.2. Tạo thư mục nếu chưa tồn tại

Trong Java 5, có thể dùng File.mkdirs():

~~~java
File outputDirectory = new File("/srv/app/output/job-42");
if (!outputDirectory.isDirectory()) {
    if (!outputDirectory.mkdirs() && !outputDirectory.isDirectory()) {
        throw new java.io.IOException(
                "Cannot create output directory: " + outputDirectory);
    }
}
~~~

mkdirs() tạo cả các thư mục cha còn thiếu. Nếu nhiều thread hoặc tiến trình cùng tạo thư mục, kết quả false có thể xuất hiện vì một bên khác vừa tạo xong; do đó kiểm tra lại isDirectory().

Không dùng java.nio.file.Files.createDirectories() trong ví dụ yêu cầu tương thích Java 5; API đó được bổ sung ở Java 7. Với code Java hiện đại không bị ràng buộc Java 5, Files.createDirectories là lựa chọn NIO thuận tiện.

## 6. Đường dẫn tương đối trong tiến trình con

Working directory là điểm bắt đầu để chương trình con diễn giải các đường dẫn tương đối theo quy tắc của chính chương trình và hệ điều hành.

Ví dụ command:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--input", "data/source.csv",
        "--output", "result/converted.json");
builder.directory(new File("/srv/app/job-42"));
~~~

Nếu converter sử dụng đường dẫn tương đối theo current directory, nó sẽ tìm input tại:

~~~text
/srv/app/job-42/data/source.csv
~~~

và ghi output tại:

~~~text
/srv/app/job-42/result/converted.json
~~~

Thư mục result phải tồn tại nếu converter không tự tạo thư mục. Việc tạo thư mục đầu ra nên được thực hiện trước bằng Java hoặc theo hợp đồng của công cụ con.

### 6.1. Dùng đường dẫn tuyệt đối khi cần ổn định

Nếu công cụ con nhận đường dẫn tuyệt đối, có thể truyền đường dẫn đó thay vì phụ thuộc working directory:

~~~java
File input = new File("/srv/app/data/source.csv").getCanonicalFile();
File output = new File("/srv/app/result/converted.json").getCanonicalFile();

ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--input", input.getPath(),
        "--output", output.getPath());
builder.directory(new File("/srv/app"));
~~~

Đường dẫn tuyệt đối giúp ý nghĩa input/output rõ ràng dù thư mục làm việc thay đổi. Tuy nhiên, đường dẫn phải tồn tại hoặc có thể được tạo, và phải phù hợp hệ điều hành nơi ứng dụng chạy.

## 7. Working directory không phải executable path

Có ba khái niệm cần tách:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Working directory | Thư mục hiện tại của tiến trình con; ảnh hưởng cách xử lý đường dẫn tương đối của nó. |
| Executable path | Chương trình mà ProcessBuilder cần khởi chạy, ví dụ git hoặc một đường dẫn đến tool. |
| Classpath | Nơi JVM tìm class và resource; chỉ có ý nghĩa khi command khởi chạy một JVM hoặc công cụ có cơ chế classpath riêng. |

Đặt directory("/srv/app") không có nghĩa executable sẽ tự động được tìm trong /srv/app/bin. Nếu muốn gọi executable trong một thư mục cụ thể, truyền đường dẫn executable rõ ràng theo nền tảng hoặc cấu hình PATH phù hợp.

Việc tìm executable theo tên như git phụ thuộc quy tắc tìm kiếm của hệ điều hành và môi trường tiến trình. Nếu cần xác định chính xác binary, dùng đường dẫn tuyệt đối đã được cấu hình và xác thực. Không dựa vào giả định rằng executable path tương đối luôn được phân giải theo directory() trên mọi hệ điều hành.

## 8. Working directory không phải environment

ProcessBuilder.directory() và ProcessBuilder.environment() cấu hình hai phần khác nhau:

- directory đặt current working directory của tiến trình con.
- environment trả map biến môi trường được truyền cho tiến trình con.

Ví dụ:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.directory(new File("/srv/app"));
builder.environment().put("APP_MODE", "batch");
~~~

Biến APP_MODE không tự tạo thư mục làm việc; directory cũng không tự đặt biến môi trường. Một số chương trình có thể đọc biến môi trường để chọn cấu hình, nhưng đó là hợp đồng riêng của chương trình.

Không giả định biến PWD luôn phản ánh directory đã đặt. PWD là biến môi trường thông thường và có thể không được cập nhật bởi ProcessBuilder; nếu chương trình cần working directory, hãy dựa vào current directory của hệ điều hành hoặc truyền đường dẫn cấu hình riêng.

## 9. Truyền command và argument an toàn

ProcessBuilder nhận command dưới dạng danh sách chuỗi. Mỗi phần tử là một thành phần command/argument:

~~~java
List<String> command = new ArrayList<String>();
command.add("converter");
command.add("--input");
command.add("monthly report.csv");

ProcessBuilder builder = new ProcessBuilder(command);
builder.directory(new File("/srv/app"));
~~~

Tên file có khoảng trắng vẫn là một đối số đơn. Không tự thêm dấu nháy kép quanh mỗi đối số khi truyền qua List; việc tách argument được ProcessBuilder và hệ điều hành xử lý theo cơ chế khởi chạy của nền tảng.

ProcessBuilder không tự chạy command thông qua shell. Vì vậy:

- Không có tự động mở rộng wildcard như *.csv.
- Không có tự động thay thế biến $HOME hoặc %TEMP%.
- Không có pipe, redirect hay toán tử && theo cú pháp shell.
- Các ký tự như dấu chấm phẩy hoặc dấu nháy trong argument được truyền như dữ liệu theo cơ chế argument, không tự trở thành cú pháp shell.

Nếu cần pipe hoặc shell expansion, phải gọi shell một cách tường minh và truyền script/argument theo quy tắc của shell đó. Việc ghép input không tin cậy vào chuỗi lệnh shell có thể gây command injection. Ưu tiên truyền executable và từng argument riêng trong ProcessBuilder.

## 10. Ví dụ chạy công cụ trong thư mục dự án

Ví dụ sau chạy Git status trong một thư mục repository, gộp stderr vào stdout để đọc một stream và đóng stdin vì lệnh không cần dữ liệu đầu vào:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.List;

public static int runGitStatus(File repository)
        throws IOException, InterruptedException {
    File workingDirectory = repository.getCanonicalFile();
    if (!workingDirectory.isDirectory()) {
        throw new IllegalArgumentException("Repository directory is invalid");
    }

    List<String> command = new ArrayList<String>();
    command.add("git");
    command.add("status");
    command.add("--short");

    ProcessBuilder builder = new ProcessBuilder(command);
    builder.directory(workingDirectory);
    builder.redirectErrorStream(true);

    Process process = builder.start();
    process.getOutputStream().close();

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

    return process.waitFor();
}
~~~

Điểm chính:

1. Repository được chuẩn hóa thành đường dẫn canonical.
2. Command và argument được truyền riêng, không ghép thành shell command.
3. directory đặt working directory cho Git; Git đọc repository theo current directory.
4. redirectErrorStream(true) gộp lỗi và output để chỉ cần đọc một stream.
5. Output được đọc trước khi waitFor() để tránh pipe đầy khiến tiến trình con bị chặn.
6. Giá trị trả về là exit code; 0 thường biểu thị thành công theo quy ước của nhiều công cụ, nhưng cần xem hợp đồng của executable cụ thể.

Ví dụ cần Git được cài đặt và có thể tìm thấy qua môi trường thực thi. Nếu muốn cố định binary, hãy cấu hình executable path tuyệt đối theo hệ điều hành.

## 11. Output stream và nguy cơ deadlock

Process có ba stream:

- getOutputStream(): dữ liệu JVM cha gửi vào standard input của tiến trình con.
- getInputStream(): standard output của tiến trình con.
- getErrorStream(): standard error của tiến trình con.

Nếu tiến trình con ghi nhiều dữ liệu vào pipe nhưng JVM cha không đọc, buffer pipe có thể đầy. Khi đó tiến trình con bị chặn lúc ghi; JVM cha lại có thể đang chờ waitFor(), dẫn đến deadlock.

Các lựa chọn:

- Gộp stderr vào stdout bằng redirectErrorStream(true), sau đó đọc một stream.
- Nếu cần giữ stdout và stderr riêng, đọc đồng thời cả hai stream bằng hai thread hoặc cơ chế I/O phù hợp.
- Nếu chương trình cần stdin, ghi dữ liệu rồi đóng stream khi đã gửi xong.
- Nếu không cần stdin, đóng getOutputStream() để chương trình con nhận EOF.

Không gọi waitFor() trước rồi mới đọc output nếu chương trình có thể ghi nhiều dữ liệu. Thứ tự an toàn phụ thuộc cách chương trình dùng các stream; với output lớn và stdout/stderr riêng, phải tiêu thụ cả hai trong lúc tiến trình chạy.

## 12. Xử lý lỗi khởi chạy và gián đoạn

start() có thể ném IOException nếu executable không tìm thấy, thư mục làm việc không hợp lệ, không đủ quyền hoặc hệ điều hành không thể tạo tiến trình.

waitFor() có thể ném InterruptedException khi thread đang chờ bị interrupt. Hãy giữ nguyên tín hiệu interrupt nếu bắt exception để chuyển đổi hoặc xử lý:

~~~java
Process process = builder.start();
try {
    int exitCode = process.waitFor();
    return exitCode;
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

Nếu đang đọc stream, cần đóng reader/stream trong finally và có chính sách kết thúc tiến trình phù hợp. destroy() yêu cầu kết thúc tiến trình; hành vi và khả năng kết thúc cưỡng bức phụ thuộc nền tảng. Không bỏ qua interrupt rồi tiếp tục chờ vô hạn.

## 13. An toàn khi nhận working directory từ input

Nếu người dùng hoặc request API có thể chỉ định thư mục, không truyền trực tiếp mọi giá trị vào ProcessBuilder.directory(). Working directory quyết định nơi chương trình con đọc và ghi file; một thư mục tùy ý có thể khiến công cụ truy cập dữ liệu ngoài phạm vi dự kiến.

Các nguyên tắc:

- Chỉ cho phép thư mục nằm trong vùng workspace được cấp quyền.
- Chuẩn hóa đường dẫn trước khi kiểm tra.
- Xử lý symlink và khác biệt phân biệt hoa thường của hệ điều hành.
- Kiểm tra thư mục là directory và quyền truy cập phù hợp.
- Không coi kiểm tra trước start() là bảo đảm tuyệt đối; quyền và file có thể đổi sau kiểm tra.
- Không ghép đường dẫn không tin cậy vào shell command.

Khi kiểm tra một path nằm dưới root cho phép, tránh so sánh chuỗi startsWith đơn giản mà không xét ranh giới thư mục. Ví dụ /srv/app-safe cũng bắt đầu bằng /srv/app nhưng không nằm trong /srv/app. Cần canonicalize root và candidate, kiểm tra equality hoặc prefix có separator ở ranh giới; trên Windows còn phải xử lý quy tắc case-insensitive và drive/UNC path. Với yêu cầu bảo mật cao, giới hạn quyền của tài khoản chạy process và sandbox ở cấp hệ điều hành.

## 14. Tái sử dụng ProcessBuilder và thread safety

ProcessBuilder giữ trạng thái mutable: command, directory, environment và redirect settings. Tài liệu API không bảo đảm đồng bộ hóa cho truy cập đồng thời.

Không nên chia sẻ một ProcessBuilder cho nhiều thread nếu chúng có thể thay đổi directory hoặc command cùng lúc. Một thread có thể vô tình start() với thư mục mà thread khác vừa đặt.

Thiết kế dễ kiểm soát:

- Tạo ProcessBuilder mới cho mỗi tác vụ độc lập.
- Nếu cần tái sử dụng, cấu hình tuần tự và không thay đổi trong lúc start().
- Không dùng chung Process object để đại diện cho nhiều lần chạy; mỗi start() trả một Process riêng.
- Ghi log command, working directory và exit code theo chính sách bảo vệ dữ liệu.

## 15. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| directory() đổi thư mục làm việc của JVM cha. | Nó chỉ cấu hình working directory của tiến trình con. |
| directory(null) có nghĩa là thư mục gốc. | null kế thừa working directory hiện tại của JVM cha khi start(). |
| Đặt working directory tự tìm executable trong thư mục đó. | Executable lookup là vấn đề riêng; dùng đường dẫn tuyệt đối nếu cần xác định rõ. |
| Working directory và classpath là một. | Working directory phục vụ đường dẫn tương đối của tiến trình; classpath phục vụ tìm class của JVM con. |
| File tương đối tạo trong JVM cha tự dùng directory() của builder. | File của JVM cha vẫn theo working directory của JVM cha. |
| ProcessBuilder tự chạy qua shell. | Nó truyền command và arguments trực tiếp; shell expansion không tự diễn ra. |
| Có thể nối input không tin cậy vào command string. | Dễ tạo command injection nếu shell được gọi; truyền từng argument riêng. |
| Chỉ cần waitFor() rồi đọc output. | Pipe có thể đầy và làm tiến trình con bị chặn; phải tiêu thụ stream trong lúc chạy. |
| redirectErrorStream(true) đổi working directory. | Nó chỉ gộp stderr vào stdout. |
| canRead() bảo đảm mọi thao tác con sẽ thành công. | Quyền ghi, quyền thực thi, ACL và trạng thái file vẫn có thể gây lỗi. |
| Một ProcessBuilder dùng chung an toàn cho nhiều thread. | Builder mutable; không có bảo đảm thread-safe. |

## 16. Bài tập tự kiểm tra

**Câu 1.** ProcessBuilder.directory(File) cấu hình thư mục cho tiến trình nào?

**Đáp án:** Tiến trình con được tạo bởi start(); không đổi working directory của JVM cha.

**Câu 2.** Nếu directory() trả null, tiến trình con dùng thư mục nào?

**Đáp án:** Working directory hiện tại của tiến trình Java cha tại thời điểm start().

**Câu 3.** Vì sao nên dùng canonical/absolute path cho thư mục làm việc?

**Đáp án:** Để giảm phụ thuộc vào working directory của JVM cha, chuẩn hóa đường dẫn và hỗ trợ validation/logging.

**Câu 4.** directory() có bảo đảm executable được tìm trong thư mục đó không?

**Đáp án:** Không. Executable lookup và working directory là hai khái niệm riêng; dùng executable path rõ ràng khi cần.

**Câu 5.** Vì sao không nên truyền một chuỗi command đã ghép từ input người dùng?

**Đáp án:** ProcessBuilder nhận danh sách argument; ghép chuỗi và gọi shell có thể gây command injection hoặc lỗi quoting.

**Câu 6.** Vì sao đọc output trước hoặc đồng thời với waitFor()?

**Đáp án:** Nếu pipe đầy, tiến trình con có thể bị chặn khi ghi và JVM cha chờ tiến trình kết thúc, gây deadlock.

**Câu 7.** Có thể chia sẻ một ProcessBuilder mutable giữa nhiều thread không?

**Đáp án:** Không nên. Hãy tạo builder riêng cho mỗi tác vụ hoặc đồng bộ toàn bộ thao tác cấu hình và start().

## Ghi nhớ

ProcessBuilder.directory(File) đặt working directory cho tiến trình con; null dùng working directory hiện tại của JVM cha khi start(). Nó không thay đổi user.dir của JVM cha và không quyết định executable path, classpath hay environment. Dùng absolute/canonical path khi cần cấu hình rõ ràng, xác thực thư mục theo quyền nghiệp vụ, truyền command và từng argument riêng, đồng thời tiêu thụ output stream để tránh deadlock. Tạo ProcessBuilder riêng cho tác vụ độc lập để tránh thay đổi cấu hình cạnh tranh.

### Tài liệu tham khảo

- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): directory, environment, command, redirectErrorStream và start.
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): process streams, waitFor, exitValue và destroy.
- [Java SE API — File](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/File.html): absolute path, canonical path và kiểm tra thư mục.
