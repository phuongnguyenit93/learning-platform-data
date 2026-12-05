# Giới hạn dữ liệu đầu vào khi tạo lệnh từ nội dung bên ngoài

## 1. Mục tiêu và phạm vi

Ứng dụng Java đôi khi cần gọi một chương trình hệ điều hành để chuyển đổi tệp, nén dữ liệu, chạy công cụ xử lý ảnh, gọi tiện ích hệ thống hoặc thực hiện một tác vụ vận hành. Khi tên chương trình, tham số hoặc đường dẫn được xây dựng từ request, file cấu hình hay dữ liệu người dùng, dữ liệu đó có thể làm thay đổi hành vi của tiến trình được khởi chạy.

`java.lang.ProcessBuilder` là API chuẩn từ Java 5 để mô tả command và tạo tiến trình con. API này nhận command dưới dạng danh sách các phần tử; mỗi phần tử đại diện cho executable hoặc một argument. Cách biểu diễn đó giúp ứng dụng giữ ranh giới giữa cấu trúc lệnh do chương trình kiểm soát và dữ liệu đầu vào bên ngoài.

Tuy vậy, `ProcessBuilder` không tự xác thực hoặc làm sạch dữ liệu. Ứng dụng vẫn phải kiểm soát executable, option, argument, đường dẫn, môi trường và quyền của tiến trình con.

Trong module `JAVA_VERSION_JAVA5`, bài học áp dụng các API còn hữu ích trong Java hiện đại và tập trung vào việc tạo lệnh an toàn. Sau bài học, bạn có thể:

1. Phân biệt command injection, argument injection và option injection.
2. Xây dựng command bằng danh sách argument thay vì ghép chuỗi shell.
3. Chỉ cho phép executable và option đã được ứng dụng định nghĩa.
4. Kiểm tra dữ liệu theo grammar và miền giá trị của tác vụ.
5. Giới hạn đường dẫn để ngăn path traversal.
6. Giảm quyền, môi trường và dữ liệu mà tiến trình con nhận được.
7. Kiểm thử cả dữ liệu hợp lệ lẫn payload có ý đồ thay đổi lệnh.
8. Quản lý output, thời gian chạy và tài nguyên của tiến trình con.

## 2. Rủi ro khi đưa dữ liệu bên ngoài vào lệnh

Giả sử ứng dụng nhận tên tệp hoặc nội dung tìm kiếm từ người dùng rồi gọi một chương trình bên ngoài. Nếu ứng dụng trộn dữ liệu đó vào cấu trúc lệnh, đầu vào có thể bị diễn giải thành cú pháp điều khiển.

Có ba nhóm lỗi cần phân biệt:

| Nhóm | Điều xảy ra | Ví dụ về rủi ro |
| --- | --- | --- |
| Command injection | Shell diễn giải dữ liệu như toán tử hoặc câu lệnh mới | Dấu phân cách lệnh, pipeline hoặc command substitution |
| Argument injection | Dữ liệu làm thay đổi cách chương trình đích hiểu danh sách argument | Một giá trị được hiểu như tùy chọn thay vì dữ liệu |
| Option injection | Giá trị bắt đầu bằng tiền tố option làm bật cờ hoặc thay đổi chế độ chương trình | Tên tệp bắt đầu bằng `--` hoặc `-` |

Ngoài ra còn có path traversal, executable hijacking, môi trường không an toàn và tiêu thụ tài nguyên quá mức. Một ứng dụng có thể tránh shell injection nhưng vẫn mắc argument injection hoặc path traversal nếu chỉ chuyển sang `ProcessBuilder` mà không xác thực dữ liệu.

Không xem mọi ký tự đặc biệt là nguy hiểm trong mọi ngữ cảnh. Dấu chấm phẩy nằm trong một argument bình thường không tự chạy câu lệnh thứ hai; nó trở nên nguy hiểm khi một shell hoặc chương trình đích diễn giải nó theo grammar riêng. Cần xác định chính xác thành phần nào sẽ phân tích dữ liệu.

## 3. ProcessBuilder nhận danh sách argument

Cách dùng nên ưu tiên là truyền executable và từng argument thành các phần tử riêng:

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public class ProcessExample {
    public static void main(String[] args) throws IOException {
        List<String> command = new ArrayList<String>();
        command.add("/usr/bin/tool");
        command.add("--version");

        ProcessBuilder builder = new ProcessBuilder(command);
        Process process = builder.start();
    }
}
```

Trong ví dụ:

- Phần tử đầu tiên là executable.
- Các phần tử tiếp theo là argument theo thứ tự.
- Mỗi phần tử được truyền như một đơn vị argument.
- `ProcessBuilder` không tự mở shell để diễn giải `;`, `&&`, `|`, `$()` hoặc wildcard.

Khi cần thêm dữ liệu đầu vào, thêm dữ liệu đó thành một phần tử riêng sau khi đã xác thực:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/search-tool");
command.add("--fixed-strings");
command.add("--");
command.add(validatedSearchText);
command.add(validatedFilePath);

Process process = new ProcessBuilder(command).start();
```

Ví dụ này giả định chương trình đích hỗ trợ option `--` để kết thúc danh sách option. Cần đọc contract của executable cụ thể; không phải công cụ nào cũng hỗ trợ cùng một cú pháp.

### 3.1. Một argument có thể chứa khoảng trắng

Không cần tự đặt dấu nháy kép quanh một argument chỉ vì nó chứa khoảng trắng. Khi dùng danh sách, hãy đưa toàn bộ giá trị vào một phần tử:

```java
command.add("--output");
command.add("/srv/app/results/monthly report.txt");
```

Không thêm dấu nháy vào dữ liệu một cách thủ công:

```java
command.add("\"/srv/app/results/monthly report.txt\"");
```

Trong trường hợp sau, dấu nháy có thể trở thành ký tự thực tế của tên đường dẫn hoặc giá trị được truyền cho chương trình đích. Việc phân nhóm argument đã được thể hiện bằng cấu trúc danh sách.

## 4. Không ghép dữ liệu vào chuỗi lệnh shell

Mẫu nguy hiểm là nối dữ liệu bên ngoài vào một chuỗi rồi yêu cầu shell phân tích:

```java
String userFile = request.getParameter("file");

String command = "tool --input " + userFile;
Process process =
        new ProcessBuilder("sh", "-c", command).start();
```

Nếu dữ liệu chứa cú pháp shell, shell có thể diễn giải nó như một phần cấu trúc lệnh. Cách này tạo ra command injection.

Một số cách gọi shell thường gặp:

- `sh -c` hoặc `bash -c` trên Unix-like.
- `cmd.exe /c` trên Windows.
- `powershell -Command` khi chạy PowerShell.

Không đưa chuỗi lệnh có chứa dữ liệu không tin cậy vào các chế độ này. Dùng `ProcessBuilder` với executable cố định và danh sách argument riêng:

```java
String userFile = validateFileId(request.getParameter("file"));

List<String> command = new ArrayList<String>();
command.add("/usr/local/libexec/tool");
command.add("--input");
command.add(resolveTrustedInput(userFile).getAbsolutePath());

Process process = new ProcessBuilder(command).start();
```

`Runtime.exec(String)` cũng không phải cơ chế shell an toàn. Nó không phải lời gọi shell tổng quát và việc tách một chuỗi thành token có quy tắc riêng; dùng `ProcessBuilder(List<String>)` giúp thể hiện ranh giới argument rõ ràng và dễ kiểm tra hơn.

### 4.1. Không có một quy tắc escape shell dùng chung

Quoting và escaping phụ thuộc shell, nền tảng và vị trí dữ liệu trong grammar. Quy tắc của Bash không thể áp dụng nguyên xi cho PowerShell hoặc Windows command processor. Ngay trong cùng shell, cách escape argument có thể khác khi dữ liệu nằm trong chuỗi, command substitution hay redirect.

Vì vậy, không cố xây một hàm `escapeCommand()` dùng chung cho mọi hệ điều hành. Tránh shell là lựa chọn dễ kiểm soát nhất. Nếu một yêu cầu đặc biệt buộc phải dùng shell, script phải cố định và được quản lý bởi ứng dụng; dữ liệu phải được truyền theo cơ chế argument hoặc input riêng mà shell và script xử lý an toàn.

## 5. Phân biệt shell injection và argument injection

Dùng danh sách argument loại bỏ việc shell tự diễn giải metacharacter khi không khởi chạy shell. Nhưng chương trình đích vẫn có grammar command-line riêng.

Ví dụ, ứng dụng muốn chuyển tên tệp `report.txt` cho một công cụ. Một giá trị bên ngoài như `--delete-all` có thể bị công cụ hiểu là option nếu vị trí argument cho phép.

Do đó cần hai lớp bảo vệ:

1. **Ranh giới tiến trình:** không để shell diễn giải dữ liệu thành cú pháp lệnh.
2. **Ranh giới chương trình đích:** chỉ truyền các argument đúng vị trí và đúng grammar mà công cụ mong đợi.

Các biện pháp thực tế:

- Chương trình, subcommand và option phải do code hoặc cấu hình triển khai tin cậy quyết định.
- Giá trị do người dùng cung cấp chỉ được đi vào vị trí dữ liệu đã xác định.
- Dùng dấu phân cách `--` trước các positional argument nếu công cụ hỗ trợ.
- Nếu option nhận giá trị, xác nhận cách parser của công cụ xử lý giá trị bắt đầu bằng `-`.
- Từ chối option do người dùng tự cung cấp.
- Không để một trường dữ liệu tùy ý quyết định executable hoặc subcommand.

## 6. Chỉ cho phép executable và thao tác đã biết

Executable là một phần của cấu trúc lệnh và không nên lấy trực tiếp từ request:

```java
// Không an toàn: người dùng quyết định chương trình được chạy.
String executable = request.getParameter("program");
Process process =
        new ProcessBuilder(executable, "--version").start();
```

Hãy ánh xạ lựa chọn nghiệp vụ sang một tập executable cố định:

```java
private static String executableFor(String operation) {
    if ("thumbnail".equals(operation)) {
        return "/usr/local/libexec/thumbnail-tool";
    }
    if ("archive".equals(operation)) {
        return "/usr/local/libexec/archive-tool";
    }

    throw new IllegalArgumentException("Unsupported operation");
}
```

Các lựa chọn khác cũng nên được ánh xạ bằng allowlist:

```java
private static String formatOption(String format) {
    if ("png".equals(format)) {
        return "png";
    }
    if ("jpeg".equals(format)) {
        return "jpeg";
    }

    throw new IllegalArgumentException("Unsupported format");
}
```

Không nối trực tiếp giá trị bên ngoài vào đường dẫn executable hoặc tên option. Nếu executable được cấu hình qua deployment, cấu hình đó phải do người quản trị tin cậy kiểm soát, không phải do request của người dùng.

### 6.1. Dùng đường dẫn executable đáng tin cậy

Nếu chỉ truyền tên chương trình như `tool`, hệ điều hành có thể tìm executable theo quy tắc tìm kiếm của môi trường tiến trình. Một thư mục không đáng tin cậy xuất hiện sớm trong `PATH` có thể khiến chương trình khác được chạy.

Khi yêu cầu bảo mật cao:

- Dùng đường dẫn tuyệt đối tới executable đã được triển khai và kiểm soát.
- Giới hạn quyền ghi vào thư mục chứa executable.
- Không đặt thư mục làm việc của ứng dụng vào vị trí có executable do người dùng tạo.
- Không để biến môi trường không tin cậy quyết định `PATH` dùng để tìm chương trình.
- Kiểm tra quyền và nguồn gốc executable trong quy trình triển khai.

Đường dẫn tuyệt đối giảm phụ thuộc vào `PATH`, nhưng vẫn phải bảo vệ file executable và các thư mục cha khỏi bị thay thế.

## 7. Xác thực dữ liệu theo allowlist và miền giá trị

Không dùng blacklist vài ký tự như `;`, `&` hoặc `|` làm biện pháp bảo vệ duy nhất. Danh sách ký tự cấm thường bỏ sót grammar của chương trình đích và dễ bị phá vỡ bởi encoding hoặc cách diễn giải khác.

Hãy xác định dữ liệu hợp lệ theo chức năng:

| Loại dữ liệu | Quy tắc kiểm tra phù hợp |
| --- | --- |
| Mã tác vụ | Tập ký tự và độ dài giới hạn |
| Định dạng tệp | Allowlist như `png`, `jpeg` |
| Số lượng hoặc cổng | Parse số và kiểm tra miền hợp lệ |
| Chế độ xử lý | Enum hoặc ánh xạ từ tập lựa chọn cố định |
| Tên tệp | Dùng ID nội bộ hoặc grammar tên tệp cụ thể |
| Văn bản tự do | Giới hạn độ dài, ký tự điều khiển và quy tắc của chương trình nhận |
| Đường dẫn | Resolve trong thư mục được phép và kiểm tra containment |

Ví dụ kiểm tra mã tác vụ:

```java
import java.util.regex.Pattern;

private static final Pattern JOB_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,40}");

private static String validateJobId(String value) {
    if (value == null || !JOB_ID.matcher(value).matches()) {
        throw new IllegalArgumentException("Invalid job id");
    }
    return value;
}
```

Allowlist giúp dữ liệu chỉ biểu diễn một giá trị thuộc domain. Đối với văn bản tự do, không phải lúc nào cũng có thể giới hạn vào ASCII; khi đó hãy đặt giới hạn độ dài, từ chối ký tự điều khiển không cần thiết và xác định rõ chương trình đích sẽ xử lý Unicode như thế nào.

### 7.1. Parse thành kiểu dữ liệu trước khi tạo command

Đừng truyền chuỗi số trực tiếp vào command khi ứng dụng có thể parse và xác thực trước:

```java
private static int validatePageCount(String raw) {
    final int count;
    try {
        count = Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("Invalid page count", ex);
    }

    if (count < 1 || count > 500) {
        throw new IllegalArgumentException("Page count is out of range");
    }
    return count;
}
```

Sau đó chuyển lại thành chuỗi từ giá trị số đã được kiểm tra. Cách này đảm bảo dữ liệu mang ý nghĩa số nguyên trong miền nghiệp vụ, không phải một đoạn command tùy ý.

## 8. Ngăn option injection bằng cách cố định cấu trúc argument

Một tên tệp hoặc giá trị văn bản bắt đầu bằng `-` có thể bị chương trình đích hiểu là option. Nếu công cụ hỗ trợ, đặt `--` trước positional argument để báo rằng các phần tử tiếp theo là dữ liệu:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/file-tool");
command.add("--inspect");
command.add("--");
command.add(validatedFilePath);
```

`--` là quy ước phổ biến nhưng không được mọi chương trình hỗ trợ. Phải xác nhận tài liệu của executable cụ thể trước khi dựa vào nó.

Với option có giá trị, kiểm tra cách parser xử lý dạng:

```text
--label VALUE
--label=VALUE
```

Nếu parser hỗ trợ dạng gắn liền, `--label=` có thể giúp giữ giá trị cùng option. Nhưng đây không phải quy tắc chung. Luôn tuân thủ contract của công cụ, không tự suy luận cách parse.

Không cho phép request gửi nguyên danh sách option. Nếu giao diện cần cho phép chọn một số chế độ, ánh xạ từng lựa chọn hợp lệ sang argument cố định do ứng dụng tạo.

## 9. Kiểm soát đường dẫn và ngăn path traversal

Đường dẫn là dữ liệu đặc biệt vì nó quyết định tiến trình con có thể đọc hoặc ghi tệp nào. Một chuỗi như `../../private/secret` có thể thoát khỏi thư mục dự kiến nếu ứng dụng ghép đường dẫn mà không kiểm tra.

Tốt nhất là nhận một ID nghiệp vụ đã được xác thực rồi ánh xạ sang tệp trong thư mục do ứng dụng quản lý:

```java
private static File resolveInput(String jobId) throws IOException {
    String safeId = validateJobId(jobId);

    File inputDirectory =
            new File("/srv/app/incoming").getCanonicalFile();
    File inputFile =
            new File(inputDirectory, safeId + ".data").getCanonicalFile();

    String root = inputDirectory.getPath();
    String prefix = root + File.separator;

    if (!inputFile.getPath().startsWith(prefix)) {
        throw new SecurityException("Input path is outside allowed directory");
    }

    if (!inputFile.isFile()) {
        throw new IllegalArgumentException("Input file is unavailable");
    }

    return inputFile;
}
```

Đoạn ví dụ giả định thư mục staging có quyền truy cập được kiểm soát và quy tắc so sánh đường dẫn phù hợp hệ điều hành triển khai. Trong ứng dụng đa nền tảng, hãy dùng thao tác containment phù hợp với filesystem provider và chuẩn hóa cách xử lý case của nền tảng.

`getCanonicalFile()` giúp chuẩn hóa đường dẫn và giải quyết symlink tại thời điểm kiểm tra. Tuy nhiên, nếu người không tin cậy có thể thay đổi thư mục hoặc symlink giữa lúc kiểm tra và lúc tiến trình con mở tệp, vẫn có race condition kiểu TOCTOU (*time of check to time of use*).

Để giảm rủi ro:

- Dùng thư mục staging do tài khoản ứng dụng sở hữu và người dùng không có quyền tạo symlink tùy ý.
- Tạo tên tệp từ ID nội bộ thay vì nhận đường dẫn tuyệt đối từ request.
- Không cho tiến trình con chạy với quyền đọc toàn bộ filesystem nếu chỉ cần một thư mục.
- Đảm bảo tệp không bị thay thế trong khoảng thời gian từ kiểm tra tới xử lý.
- Nếu cần mức bảo đảm cao hơn, dùng cơ chế file handle hoặc sandbox phù hợp với hệ điều hành và kiến trúc triển khai.

Không dựa riêng vào việc loại bỏ chuỗi `../`; path traversal có thể có nhiều biểu diễn và còn phụ thuộc filesystem.

## 10. Giới hạn độ dài và số lượng argument

Dữ liệu đầu vào không giới hạn có thể gây lỗi tạo tiến trình, tiêu thụ bộ nhớ hoặc vượt giới hạn command line của hệ điều hành. Giới hạn phải phù hợp với nghiệp vụ và executable:

- Giới hạn số lượng argument.
- Giới hạn độ dài từng giá trị.
- Giới hạn tổng kích thước dữ liệu truyền trên command line.
- Từ chối chuỗi rỗng nếu tham số đó bắt buộc.
- Không truyền nội dung tệp lớn như một argument.
- Giới hạn số tiến trình đồng thời mà một người dùng hoặc tenant có thể tạo.

Nếu cần truyền lượng dữ liệu lớn, dùng file đầu vào trong thư mục staging có quyền kiểm soát hoặc gửi dữ liệu qua `Process.getOutputStream()` (stdin của tiến trình con). Không biến dữ liệu lớn thành một chuỗi command line.

## 11. Truyền dữ liệu nhạy cảm và stdin

Argument có thể xuất hiện trong công cụ giám sát tiến trình, diagnostic dump, log hoặc báo cáo lỗi tùy nền tảng. Vì vậy, tránh truyền mật khẩu, access token hoặc secret dài hạn trực tiếp trên command line.

Nếu executable hỗ trợ đọc dữ liệu từ stdin, có thể dùng stream của tiến trình:

```java
ProcessBuilder builder =
        new ProcessBuilder("/usr/local/libexec/credential-tool", "--read-stdin");

Process process = builder.start();

java.io.OutputStream input = process.getOutputStream();
try {
    input.write(secretBytes);
    input.flush();
} finally {
    input.close();
}
```

Ví dụ này chỉ phù hợp khi công cụ có contract nhận dữ liệu từ stdin và ứng dụng quản lý được vòng đời dữ liệu nhạy cảm. Việc ghi vào stream không tự bảo đảm secret được xóa khỏi mọi bản sao trong bộ nhớ.

Với secret, cần thêm các biện pháp:

- Không đưa secret vào log hoặc exception message.
- Không đặt secret trong tên tệp hay argument.
- Giới hạn quyền truy cập file staging nếu buộc phải dùng file.
- Dùng secret manager hoặc credential mechanism của nền tảng khi phù hợp.
- Giảm thời gian secret tồn tại và tránh tạo nhiều bản sao chuỗi không cần thiết.

Không truyền dữ liệu nhạy cảm vào shell script thông qua interpolation.

## 12. Kiểm soát working directory và environment của tiến trình con

Tiến trình con thường kế thừa môi trường từ tiến trình Java và chạy trong thư mục làm việc mặc định theo cách khởi chạy. Cả hai yếu tố đều có thể ảnh hưởng đến chương trình đích.

Đặt working directory rõ ràng:

```java
ProcessBuilder builder =
        new ProcessBuilder(command);

builder.directory(new File("/srv/app/work"));
Process process = builder.start();
```

Nếu công cụ cần một số biến môi trường, chỉ cung cấp những giá trị cần thiết và đã được kiểm soát:

```java
Map<String, String> environment = builder.environment();

environment.put("APP_MODE", "batch");
environment.remove("UNUSED_DEBUG_SETTING");
```

Map từ `ProcessBuilder.environment()` dùng để cấu hình môi trường của tiến trình con. Thao tác này không sửa `System.getenv()` của JVM hiện tại.

Không xóa toàn bộ environment một cách tùy tiện vì executable hoặc hệ điều hành có thể cần một số biến nền tảng. Nếu dùng allowlist, xác định các biến tối thiểu theo nền tảng và kiểm thử trong môi trường triển khai thực tế.

Tránh kế thừa secret không cần thiết, `PATH` không tin cậy hoặc biến cấu hình có thể làm executable thay đổi hành vi.

## 13. Ví dụ tổng hợp: khởi chạy công cụ xử lý tệp an toàn hơn

Ví dụ dưới đây giả định công cụ xử lý tệp hỗ trợ các option `--format` và dấu phân cách `--`. Đường dẫn executable, thư mục đầu vào và thư mục làm việc là cấu hình triển khai cố định, được bảo vệ bằng quyền hệ điều hành.

```java
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class ThumbnailLauncher {
    private static final String TOOL =
            "/usr/local/libexec/thumbnail-tool";

    private static final File INPUT_DIRECTORY =
            new File("/srv/app/incoming");

    private static final File WORK_DIRECTORY =
            new File("/srv/app/work");

    private static final Pattern JOB_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    public Process start(String jobId, String format)
            throws IOException {

        String safeJobId = validateJobId(jobId);
        String safeFormat = validateFormat(format);

        File input = resolveInput(safeJobId);

        List<String> command = new ArrayList<String>();
        command.add(TOOL);
        command.add("--format");
        command.add(safeFormat);
        command.add("--");
        command.add(input.getAbsolutePath());

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(WORK_DIRECTORY);
        builder.redirectErrorStream(true);

        return builder.start();
    }

    private static String validateJobId(String value) {
        if (value == null || !JOB_ID.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid job id");
        }
        return value;
    }

    private static String validateFormat(String value) {
        if ("png".equals(value)) {
            return "png";
        }
        if ("jpeg".equals(value)) {
            return "jpeg";
        }
        throw new IllegalArgumentException("Unsupported format");
    }

    private static File resolveInput(String jobId)
            throws IOException {
        File root = INPUT_DIRECTORY.getCanonicalFile();
        File input = new File(root, jobId + ".data").getCanonicalFile();

        String prefix = root.getPath() + File.separator;
        if (!input.getPath().startsWith(prefix)) {
            throw new SecurityException("Input path is outside the job directory");
        }

        if (!input.isFile()) {
            throw new IllegalArgumentException("Input file does not exist");
        }

        return input;
    }
}
```

Điểm quan trọng trong ví dụ:

1. Người dùng chỉ cung cấp ID tác vụ và định dạng thuộc allowlist.
2. Executable được cố định trong cấu hình triển khai.
3. Tên tệp được tạo từ ID đã xác thực trong thư mục staging.
4. Command được biểu diễn bằng danh sách argument.
5. `--` kết thúc option theo contract giả định của công cụ.
6. Working directory được đặt tường minh.
7. Không đưa dữ liệu request vào shell command.

Ví dụ vẫn cần được điều chỉnh theo executable thực tế. Phải xác minh công cụ hỗ trợ các option được dùng, quyền thư mục staging, chính sách symlink và cách đọc output. `ProcessBuilder` không tự sandbox tiến trình con; tiến trình thường chạy với quyền của tài khoản hệ điều hành đang chạy JVM.

## 14. Quản lý output, exit code và thời gian chạy

Kiểm soát input không đủ nếu tiến trình con có thể ghi output vô hạn hoặc chạy mãi. Một request không tin cậy có thể tạo nhiều tiến trình hoặc yêu cầu tác vụ tốn tài nguyên.

Các điểm cần kiểm soát:

- Đọc stdout và stderr để tránh pipe đầy khiến tiến trình con bị chặn.
- Nếu gộp lỗi vào output bằng `redirectErrorStream(true)`, vẫn phải đọc stream hợp nhất.
- Giới hạn số byte output được giữ trong bộ nhớ hoặc ghi vào log.
- Kiểm tra exit code sau khi tiến trình kết thúc.
- Đặt timeout và giới hạn số tiến trình đồng thời.
- Khi timeout, hủy tiến trình và xử lý tiến trình con/cháu nếu công cụ tạo thêm process.
- Không trả nguyên output lỗi cho người dùng nếu nó chứa đường dẫn nội bộ hoặc dữ liệu nhạy cảm.

`Process.waitFor()` có từ Java 5 và chờ tiến trình kết thúc. Trên JDK hiện đại, overload `waitFor(long, TimeUnit)` có từ Java 8 hỗ trợ timeout; `destroyForcibly()` cũng có từ Java 8 để yêu cầu kết thúc tiến trình mạnh hơn. Hủy tiến trình cha không nhất thiết tự động dọn mọi tiến trình con mà executable đã tạo, vì vậy cần thiết kế process group/job object hoặc supervisor theo nền tảng nếu tác vụ có thể tạo cây tiến trình.

Không chờ tiến trình kết thúc trong khi bỏ mặc stdout/stderr có dung lượng hữu hạn mà công cụ ghi nhiều dữ liệu. Hãy tiêu thụ stream đồng thời hoặc cấu hình redirect tới đích có giới hạn phù hợp.

## 15. Tiến trình con không phải sandbox

`ProcessBuilder` tạo tiến trình mới, nhưng bản thân nó không cô lập filesystem, network, CPU, memory hoặc quyền người dùng. Nếu JVM chạy dưới một tài khoản có quyền cao, tiến trình con thường kế thừa quyền đó.

Đối với công cụ xử lý dữ liệu không tin cậy:

- Chạy dưới tài khoản hệ điều hành có quyền tối thiểu.
- Giới hạn thư mục được đọc và ghi.
- Giới hạn network nếu công cụ không cần kết nối.
- Dùng container, sandbox hoặc cơ chế cô lập của hệ điều hành khi threat model yêu cầu.
- Áp dụng quota CPU, memory, process count và thời gian.
- Cập nhật executable và thư viện phụ thuộc theo quy trình bảo trì.
- Không coi việc ẩn tên executable hoặc UUID của job là biện pháp phân quyền.

Kiểm soát argument ngăn dữ liệu làm thay đổi cấu trúc lệnh; nó không thay thế sandbox và authorization.

## 16. Kiểm thử dữ liệu đầu vào và command được tạo

Tách phần xây dựng command khỏi thao tác start tiến trình để kiểm thử dễ hơn. Có thể tạo một hàm trả về danh sách argument sau khi xác thực; production truyền danh sách đó cho `ProcessBuilder`, test kiểm tra từng phần tử.

Test nên bao gồm:

| Nhóm | Dữ liệu kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ | ID đúng grammar, format được hỗ trợ | Command có executable và argument mong đợi |
| Giá trị thiếu | null hoặc chuỗi rỗng | Bị từ chối nếu trường bắt buộc |
| Sai grammar | Dấu phân cách đường dẫn hoặc ký tự ngoài allowlist | Bị từ chối trước khi start |
| Shell metacharacter | `;`, `&&`, `|`, `$()` | Không bao giờ được nối vào shell command; kiểm tra giá trị bị từ chối hoặc truyền như một argument literal theo contract |
| Option injection | Giá trị bắt đầu bằng `-` hoặc `--` | Bị từ chối hoặc được bảo vệ bằng `--` nếu tool hỗ trợ |
| Path traversal | `../`, đường dẫn tuyệt đối, symlink ngoài vùng | Không thể truy cập ngoài thư mục cho phép |
| Quá dài | Argument hoặc tổng payload vượt giới hạn | Bị từ chối trước khi tạo tiến trình |
| Secret | Token hoặc mật khẩu giả lập | Không xuất hiện trong log và command line |

Không chỉ kiểm tra chuỗi command hiển thị trong log; hãy kiểm tra danh sách argument thực tế mà builder nhận. Trong integration test, có thể dùng một executable test nhỏ được triển khai cùng bộ test để ghi lại từng argument theo cách có cấu trúc.

Không chạy payload nguy hiểm trên máy thật để chứng minh phòng vệ. Dùng executable giả lập hoặc test harness cô lập để xác nhận chương trình nhận đúng các argument dự kiến.

## 17. Lỗi thường gặp

| Lỗi | Vì sao nguy hiểm hoặc sai | Cách khắc phục |
| --- | --- | --- |
| Ghép input vào `sh -c` hoặc `cmd /c` | Shell có thể diễn giải input thành cú pháp | Dùng executable cố định và argument list |
| Nghĩ ProcessBuilder tự validate input | API chỉ khởi chạy tiến trình | Xác thực theo contract của ứng dụng và tool |
| Lấy executable từ request | Người dùng có thể chọn chương trình bất kỳ | Allowlist thao tác và executable |
| Chỉ chặn dấu `;` | Bỏ sót argument/option/path injection | Validate grammar và miền giá trị |
| Đặt mọi thứ trong một String | Khó phân biệt command và argument | Dùng `List<String>` |
| Tự thêm dấu nháy vào argument | Dấu nháy có thể trở thành dữ liệu thực | Một phần tử list tương ứng một argument |
| Cho người dùng truyền option | Có thể bật chế độ nguy hiểm của tool | Tự xây option từ allowlist |
| Tin rằng `--` luôn được hỗ trợ | Cú pháp phụ thuộc executable | Kiểm tra tài liệu chương trình đích |
| Nhận đường dẫn tuyệt đối tùy ý | Có thể đọc/ghi tệp ngoài phạm vi | Dùng ID nội bộ và thư mục staging |
| Chỉ kiểm tra `../` | Không xử lý đầy đủ symlink và biến thể path | Chuẩn hóa, containment, quyền thư mục và chống race |
| Dùng executable theo PATH không kiểm soát | Có thể chạy nhầm binary | Dùng đường dẫn tuyệt đối và bảo vệ thư mục |
| Truyền secret qua argument | Có thể lộ trong process inspection hoặc log | Dùng stdin hoặc secret mechanism phù hợp |
| Không giới hạn output hoặc runtime | Có thể gây cạn tài nguyên | Timeout, output cap, quota và concurrency limit |
| Nghĩ process mới là sandbox | Process vẫn có quyền của tài khoản chạy JVM | Least privilege và sandbox hệ điều hành |

## 18. Bài tập tự đánh giá

### Bài 1. Argument list

Vì sao nên dùng `new ProcessBuilder(List<String>)` thay vì nối dữ liệu vào một chuỗi command?

**Đáp án:** Danh sách thể hiện executable và từng argument riêng biệt. Khi không gọi shell, các ký tự như `;` hoặc `&&` trong một argument không tự trở thành cú pháp shell.

### Bài 2. Giới hạn bảo vệ

Dùng argument list đã loại bỏ mọi dạng injection chưa?

**Đáp án:** Chưa. Chương trình đích vẫn có thể hiểu dữ liệu là option, subcommand hoặc đường dẫn. Cần kiểm soát grammar của executable và xác thực giá trị.

### Bài 3. Option injection

Một tên tệp bắt đầu bằng `--delete` có thể gây vấn đề gì?

**Đáp án:** Công cụ có thể hiểu tên đó là option. Nếu công cụ hỗ trợ, dùng `--` để kết thúc option; nếu không, áp dụng quy tắc tên tệp và cách truyền dữ liệu theo contract cụ thể.

### Bài 4. Executable

Có nên lấy đường dẫn chương trình từ request để người dùng chọn công cụ?

**Đáp án:** Không. Dùng allowlist ánh xạ lựa chọn nghiệp vụ sang executable đã triển khai và kiểm soát.

### Bài 5. Path traversal

Vì sao chỉ loại bỏ chuỗi `../` là chưa đủ để bảo vệ đường dẫn?

**Đáp án:** Có biến thể đường dẫn, symlink và race condition giữa kiểm tra với lúc chương trình mở tệp. Nên dùng ID nội bộ, thư mục staging được bảo vệ và kiểm tra containment phù hợp.

### Bài 6. Shell quoting

Có thể dùng một hàm escape chung cho Bash, PowerShell và Windows command processor không?

**Đáp án:** Không. Cú pháp quoting phụ thuộc shell và ngữ cảnh. Ưu tiên không gọi shell và truyền argument riêng.

### Bài 7. Secret

Vì sao không nên truyền password qua command-line argument?

**Đáp án:** Argument có thể xuất hiện trong process inspection, diagnostic dump hoặc log tùy hệ điều hành. Dùng stdin hoặc secret mechanism được công cụ hỗ trợ.

### Bài 8. Sandbox

ProcessBuilder có tự giới hạn quyền filesystem và network của tiến trình con không?

**Đáp án:** Không. Tiến trình thường chạy dưới quyền tài khoản JVM. Cần least privilege và cơ chế sandbox/container của hệ điều hành khi phù hợp.

## 19. Checklist trước khi start tiến trình

1. Executable có được cố định hoặc chọn từ allowlist tin cậy không?
2. Đường dẫn executable và thư mục chứa nó có được bảo vệ không?
3. Command có được biểu diễn bằng danh sách argument riêng không?
4. Có tránh shell và tránh ghép input vào chuỗi command không?
5. Option và subcommand có do ứng dụng kiểm soát không?
6. Mọi input có được parse, giới hạn độ dài và validate theo domain không?
7. Giá trị bắt đầu bằng `-` có được xử lý theo contract của tool không?
8. Dấu `--` có thực sự được executable hỗ trợ trước khi sử dụng không?
9. Đường dẫn có được resolve trong thư mục cho phép và bảo vệ trước symlink/race không?
10. Working directory và environment có được cấu hình có chủ đích không?
11. Secret có bị loại khỏi command line, log và environment không cần thiết không?
12. Số tiến trình, runtime và output có giới hạn không?
13. Tiến trình có chạy dưới quyền hệ điều hành tối thiểu không?
14. Test có kiểm tra cả command list, option injection, path traversal và input quá dài không?
15. Error message có tránh tiết lộ command, secret và đường dẫn nội bộ không?

## 20. Tài liệu tham khảo

- [Java SE 26 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): command list, working directory, environment, redirect và start process.
- [Java SE 26 API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): stream, wait, exit value và lifecycle của tiến trình.
- [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): phòng tránh command injection, allowlist và cách gọi chương trình hệ điều hành.
- [MITRE CWE-78 — Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html): mô tả điểm yếu command injection và tác động.

**Ghi nhớ:** Dùng `ProcessBuilder(List<String>)` để giữ executable và từng argument riêng biệt, nhưng vẫn phải xác thực grammar của chương trình đích. Executable, option, thư mục và quyền phải do ứng dụng kiểm soát; dữ liệu bên ngoài chỉ được đưa vào vị trí đã định nghĩa, có giới hạn và được kiểm tra. Tránh shell, giới hạn đường dẫn và tài nguyên, đồng thời chạy tiến trình con với quyền tối thiểu.
