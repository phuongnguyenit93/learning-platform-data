# Danh sách lệnh và đối số tách biệt

## 1. ProcessBuilder nhận executable và từng argument

`ProcessBuilder` khởi chạy một tiến trình mới bằng cách nhận tên executable cùng các đối số của nó. Constructor nhận một danh sách chuỗi hoặc một dãy chuỗi; phần tử đầu tiên là chương trình cần chạy, các phần tử còn lại lần lượt là argument truyền cho chương trình đó.

Ví dụ:

```java
ProcessBuilder builder = new ProcessBuilder(
        "git",
        "log",
        "-1",
        "--oneline");

Process process = builder.start();
```

Lệnh trên có cấu trúc:

| Vị trí | Giá trị | Vai trò |
| ---: | --- | --- |
| 0 | `git` | Executable |
| 1 | `log` | Argument thứ nhất |
| 2 | `-1` | Argument thứ hai |
| 3 | `--oneline` | Argument thứ ba |

ProcessBuilder không nhận một dòng lệnh hoàn chỉnh rồi tự tách theo dấu cách. Mỗi phần tử trong danh sách đã là một argument riêng. Vì thế, cách viết sau là sai trong trường hợp muốn chạy git với hai tham số:

```java
// Sai: toàn bộ chuỗi có thể bị xem là tên executable.
new ProcessBuilder("git log -1 --oneline");
```

Hãy truyền executable và từng argument tách biệt:

```java
new ProcessBuilder("git", "log", "-1", "--oneline");
```

Quy tắc này là nền tảng để xử lý đúng đường dẫn có khoảng trắng và tránh ghép input thành một lệnh shell.

## 2. Mỗi phần tử là một argument, kể cả khi có khoảng trắng

Giả sử đường dẫn file là:

```text
C:\Data Files\reports\monthly report.csv
```

Đường dẫn phải được truyền nguyên vẹn như một phần tử:

```java
Path input = Path.of("C:\\Data Files\\reports\\monthly report.csv");

ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--input",
        input.toString());
```

Không cần tự thêm dấu nháy kép quanh đường dẫn. Nếu viết:

```java
new ProcessBuilder(
        "report-tool",
        "--input",
        "\"C:\\Data Files\\reports\\monthly report.csv\"");
```

thì dấu nháy kép là ký tự nằm trong argument được truyền đi; nó không phải cú pháp bao quanh argument như khi gõ lệnh trong shell. Chỉ thêm dấu nháy nếu chính chương trình đích yêu cầu các ký tự dấu nháy như dữ liệu.

Hai dạng dưới đây cũng có ngữ nghĩa khác nhau:

```java
new ProcessBuilder("tool", "--name", "Alice Smith");
new ProcessBuilder("tool", "--name=Alice Smith");
```

Dạng thứ nhất truyền ba argument: `tool`, `--name` và `Alice Smith`. Dạng thứ hai truyền hai argument: `tool` và `--name=Alice Smith`. Chương trình đích quyết định cú pháp option nào được hỗ trợ.

## 3. Tạo command list rõ ràng

Khi command có nhiều argument hoặc được xây dựng theo điều kiện, tạo danh sách từng bước giúp code dễ kiểm tra:

```java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

Path input = Path.of("data/input file.txt");
Path output = Path.of("build/result file.txt");

List<String> command = new ArrayList<>();
command.add("converter");
command.add("--input");
command.add(input.toString());
command.add("--output");
command.add(output.toString());
command.add("--format");
command.add("json");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Danh sách trên tương đương:

```text
converter
--input
data/input file.txt
--output
build/result file.txt
--format
json
```

Đây là cách biểu diễn argument theo cấu trúc, không phải dòng lệnh để copy nguyên văn vào terminal. Khi debug, có thể log từng phần tử có đánh số hoặc hiển thị dạng escaped để nhận biết chính xác ranh giới argument.

Với danh sách cố định, có thể dùng constructor varargs:

```java
ProcessBuilder builder = new ProcessBuilder(
        "converter",
        "--format", "json",
        "--input", input.toString(),
        "--output", output.toString());
```

Varargs vẫn áp dụng quy tắc một String cho mỗi argument.

## 4. Không tự phân tích dấu cách, dấu nháy hoặc ký tự shell

Khi chạy executable trực tiếp, ProcessBuilder không tự gọi shell để diễn giải cú pháp như:

| Chuỗi/ký tự | Ý nghĩa trong shell thường gặp | Với ProcessBuilder chạy trực tiếp |
| --- | --- | --- |
| Khoảng trắng | Phân tách từ/lệnh | Chỉ là ký tự trong một argument nếu nằm trong cùng phần tử |
| Dấu nháy đơn/kép | Gom từ hoặc mở rộng biến theo quy tắc shell | Là ký tự thông thường trong argument |
| `*` và `?` | Wildcard/globbing | Không tự mở rộng thành danh sách file |
| `$HOME` | Mở rộng biến môi trường trong một số shell | Không tự thay bằng giá trị biến |
| `~` | Mở rộng home directory trong một số shell | Không tự mở rộng |
| `|` | Pipe giữa các tiến trình | Ký tự thường trong argument |
| `>` và `>>` | Chuyển hướng output | Không tự tạo file hoặc chuyển hướng |
| `;`, `&&` | Phân tách hoặc nối lệnh | Không tự thực thi lệnh thứ hai |

Ví dụ:

```java
new ProcessBuilder("search-tool", "*.log");
```

Chương trình nhận chuỗi literal `*.log`. Nếu cần chọn các file khớp mẫu, hãy liệt kê file trong Java rồi truyền từng path:

```java
try (var paths = Files.list(Path.of("logs"))) {
    paths.filter(path -> path.getFileName().toString().endsWith(".log"))
         .forEach(path -> command.add(path.toString()));
}
```

Đoạn code này minh họa việc mở rộng danh sách file ở tầng Java. Trong ứng dụng thật, hãy xây dựng và khởi chạy command sau khi danh sách đã được thu thập, đồng thời xử lý trường hợp không có file phù hợp.

Nếu cần chuyển hướng input/output/error, dùng các API của ProcessBuilder như `redirectInput`, `redirectOutput`, `redirectError` hoặc đọc/ghi các stream của Process. Không thêm ký tự `>` hay `|` vào command với kỳ vọng ProcessBuilder sẽ hiểu chúng như shell.

## 5. ProcessBuilder không tự chạy shell

ProcessBuilder khởi chạy executable được chỉ định. Nó không tự thực thi cú pháp shell. Đây là khác biệt quan trọng so với việc người dùng gõ một dòng lệnh trong terminal.

Khi thật sự truyền một shell làm executable, shell sẽ diễn giải argument theo cú pháp riêng của nó. Ví dụ các chương trình như `sh`, `bash`, `cmd.exe` hoặc PowerShell có chế độ nhận script/command string. Khi đó, rủi ro injection xuất hiện nếu ghép dữ liệu không tin cậy vào script string.

Không xây dựng command kiểu:

```java
String userName = request.getParameter("name");
String script = "lookup-user " + userName;
ProcessBuilder builder = new ProcessBuilder("sh", "-c", script);
```

Nếu userName chứa cú pháp shell, shell có thể diễn giải nó thành lệnh hoặc biểu thức khác. Việc truyền script thành một argument duy nhất không làm nội dung script an toàn.

Ưu tiên gọi executable trực tiếp và truyền mỗi giá trị thành một argument:

```java
String userName = request.getParameter("name");

ProcessBuilder builder = new ProcessBuilder(
        "/usr/local/bin/lookup-user",
        "--",
        userName);
```

Ở đây `--` là quy ước kết thúc option được nhiều CLI hỗ trợ; chỉ dùng khi chương trình đích có hỗ trợ. Dù không có shell injection, vẫn phải kiểm tra userName theo quy tắc nghiệp vụ và hiểu cách chương trình đích xử lý argument.

Nếu bắt buộc gọi shell vì cần pipe hoặc shell builtin, dùng script cố định, truyền dữ liệu qua stdin hoặc một kênh dữ liệu riêng, và tuân thủ escaping/quoting chính xác của shell cụ thể. Không nối input người dùng trực tiếp vào command string.

## 6. Tách argument không loại bỏ mọi dạng injection

Truyền đối số thành các phần tử riêng giúp tránh việc shell diễn giải các metacharacter. Tuy nhiên, chương trình đích vẫn có parser và quy tắc riêng.

Ví dụ một input tên file bắt đầu bằng dấu gạch ngang:

```java
String fileName = request.getParameter("file");

ProcessBuilder builder = new ProcessBuilder(
        "archive-tool",
        "extract",
        fileName);
```

Nếu fileName là `--delete-all`, chương trình đích có thể hiểu nó là option thay vì tên file. Đây là **argument/option injection**, không phải shell injection.

Biện pháp phù hợp:

- Dùng allowlist cho executable và subcommand.
- Validate kiểu dữ liệu, độ dài, định dạng và phạm vi của từng argument.
- Chuẩn hóa và kiểm tra path theo thư mục gốc được phép; không chỉ kiểm tra chuỗi prefix.
- Dùng dấu phân cách option `--` nếu chương trình đích hỗ trợ.
- Không cho input không tin cậy quyết định executable hoặc đường dẫn script.
- Kiểm tra quyền truy cập tài nguyên ở ứng dụng trước khi khởi chạy process.

Ví dụ kiểm tra path nằm dưới thư mục cho phép:

```java
Path root = Path.of("/srv/imports").toRealPath();
Path candidate = root.resolve(fileName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside the import directory");
}
```

Đối với file đã tồn tại, `toRealPath()` giúp xử lý symlink theo filesystem. Nếu file chưa tồn tại, cần thiết kế kiểm tra parent directory và chính sách symlink phù hợp; kiểm tra chuỗi đường dẫn đơn thuần không đủ chống mọi race condition.

## 7. Xác định executable và working directory

Phần tử đầu tiên của command list xác định executable. Có thể dùng tên chương trình để hệ điều hành tìm theo môi trường thực thi hoặc cung cấp đường dẫn rõ ràng:

```java
ProcessBuilder byName = new ProcessBuilder(
        "git", "status", "--short");

ProcessBuilder byPath = new ProcessBuilder(
        "/usr/bin/git", "status", "--short");
```

Tên executable như `git` thường phụ thuộc `PATH` của tiến trình cha. Với tác vụ nhạy cảm hoặc môi trường production, cân nhắc đường dẫn executable được cấu hình và kiểm soát, thay vì tin vào PATH có thể bị thay đổi.

Working directory của tiến trình con được thiết lập riêng:

```java
ProcessBuilder builder = new ProcessBuilder(
        "git", "status", "--short");
builder.directory(Path.of("/srv/project").toFile());
```

`directory()` không thêm một argument và cũng không thay đổi command list. Nó chỉ đặt thư mục làm việc cho tiến trình con. Các path tương đối mà chương trình đích xử lý thường được diễn giải từ working directory này.

Không giả định working directory là thư mục chứa file Java hoặc thư mục dự án. Hãy cấu hình rõ nếu command phụ thuộc vào file tương đối.

## 8. Môi trường tiến trình là cấu hình riêng

Biến môi trường không phải argument. ProcessBuilder cho phép cấu hình môi trường qua `environment()`:

```java
ProcessBuilder builder = new ProcessBuilder(
        "report-tool", "--format", "json");

builder.environment().put("APP_MODE", "batch");
builder.environment().put("LANG", "en_US.UTF-8");
```

Nếu chương trình đích cần một giá trị như token hoặc mật khẩu, cân nhắc cơ chế credential chuyên dụng và quyền truy cập môi trường. Không ghi secret vào command line vì command line có thể xuất hiện trong process listing, log chẩn đoán hoặc công cụ giám sát.

Không đưa toàn bộ chuỗi kiểu `APP_MODE=batch report-tool --format json` vào một argument với kỳ vọng ProcessBuilder tách nó thành environment và command. Hãy cấu hình environment map và command list riêng.

## 9. Command list có thể thay đổi

`ProcessBuilder.command()` trả về danh sách command hiện tại. Danh sách này có thể được sửa và những thay đổi ảnh hưởng đến cấu hình builder:

Constructor nhận `List<String>` và phương thức `command(List<String>)` giữ tham chiếu đến danh sách được truyền vào, không tạo bản sao độc lập. Vì vậy, nếu caller sửa danh sách gốc sau khi truyền vào, cấu hình ProcessBuilder cũng thay đổi. Nếu danh sách là bất biến, chẳng hạn tạo bằng `List.of(...)`, các thao tác sửa qua `builder.command()` có thể ném `UnsupportedOperationException`.

```java
ProcessBuilder builder = new ProcessBuilder(
        "tool", "--mode", "safe");

List<String> command = builder.command();
command.set(2, "fast");
command.add("--verbose");

Process process = builder.start();
```

Sau các thay đổi, builder sẽ chạy command mới. Vì vậy:

- Không chia sẻ cùng một ProcessBuilder mutable cho nhiều tác vụ đồng thời.
- Không để một thành phần khác sửa command list trong lúc thành phần khác đang chuẩn bị gọi `start()`.
- Nếu cần snapshot để log hoặc kiểm tra, tạo bản sao bằng `new ArrayList<>(builder.command())`.
- Nếu cần ProcessBuilder có danh sách độc lập với caller, truyền một bản sao mutable như `new ArrayList<>(sourceCommand)` vào constructor.
- Mỗi lần chạy với bộ argument khác nhau nên tạo ProcessBuilder riêng để tránh trạng thái cũ lọt sang lần chạy mới.

ProcessBuilder không được bảo đảm thread-safe. Đồng bộ bên ngoài nếu thật sự cần chia sẻ, nhưng thông thường mỗi lần thực thi nên có builder riêng.

## 10. Kiểm tra command trước khi start

Có thể tách logic tạo danh sách argument thành một hàm để kiểm tra và tái sử dụng:

```java
static List<String> buildCommand(Path input, Path output) {
    List<String> command = new ArrayList<>();
    command.add("/opt/tools/converter");
    command.add("--input");
    command.add(input.toAbsolutePath().normalize().toString());
    command.add("--output");
    command.add(output.toAbsolutePath().normalize().toString());
    command.add("--format");
    command.add("json");
    return command;
}

List<String> command = buildCommand(inputPath, outputPath);
if (command.isEmpty() || command.get(0).isBlank()) {
    throw new IllegalArgumentException("Executable is missing");
}

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Trong ứng dụng thật, cần kiểm tra executable có nằm trong vị trí được cho phép, path đầu vào/đầu ra đáp ứng chính sách và các option được hỗ trợ. `isBlank()` có từ Java 11; nếu cần tương thích JDK cũ hơn, dùng kiểm tra chuỗi rỗng/whitespace phù hợp.

`start()` có thể ném `IOException` nếu không tìm thấy executable, không đủ quyền, không thể tạo process hoặc có lỗi hệ thống khác. Đây là lỗi khởi chạy, khác với exit code khác 0 do chương trình chạy xong và báo thất bại.

## 11. Quan sát argument thực tế khi debug

Không nên chỉ log command bằng cách nối các phần tử với dấu cách rồi xem đó là dòng lệnh có thể chạy lại. Cách nối đó làm mất ranh giới giữa argument chứa khoảng trắng và nhiều argument riêng.

Ví dụ hai command sau khác nhau:

```java
List<String> first = List.of("tool", "--label", "monthly report");
List<String> second = List.of("tool", "--label", "monthly", "report");
```

Command đầu có ba phần tử; command thứ hai có bốn phần tử. Nếu log cả hai thành chuỗi phân cách bằng dấu cách, chúng có thể trông giống nhau.

Nên log có cấu trúc:

```java
List<String> command = builder.command();
for (int i = 0; i < command.size(); i++) {
    logger.debug("process argument[{}]={}", i, command.get(i));
}
```

Với dữ liệu nhạy cảm, phải redaction trước khi log. Không ghi password, access token hoặc dữ liệu cá nhân vào log chỉ để debug command.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Truyền cả dòng lệnh vào một String | JVM tìm executable có tên chứa cả phần argument | Tách executable và từng argument |
| Tự thêm dấu nháy quanh path có khoảng trắng | Dấu nháy có thể trở thành ký tự của argument | Truyền path như một phần tử riêng |
| Mong `*` tự mở rộng thành file | Chương trình nhận wildcard literal | Liệt kê file bằng Java rồi truyền từng path |
| Mong `>` hoặc `|` được shell xử lý | Không có chuyển hướng/pipe tự động | Dùng redirect/stream API hoặc shell cố định có kiểm soát |
| Ghép input vào `sh -c`/`cmd /c` | Có thể tạo shell command injection | Gọi executable trực tiếp, truyền argument riêng |
| Nghĩ tách argument đã chặn mọi injection | Chương trình đích vẫn có thể hiểu input là option | Validate theo CLI đích và dùng `--` nếu hỗ trợ |
| Dùng input để chọn executable | Có thể chạy chương trình ngoài allowlist | Cấu hình executable cố định hoặc allowlist |
| Dùng path tương đối mà không đặt directory | Process có thể tìm file ở working directory ngoài dự kiến | Đặt working directory rõ ràng hoặc dùng absolute path |
| Gộp environment vào command string | Chương trình nhận một argument sai cấu trúc | Dùng `environment()` riêng |
| Chia sẻ builder và command list giữa thread | Command có thể thay đổi ngoài dự kiến | Tạo builder riêng cho mỗi lần chạy |
| Log command bằng chuỗi nối dấu cách | Không nhìn thấy chính xác ranh giới argument | Log từng argument có chỉ số và redaction |
| Không xử lý IOException từ start | Không phân biệt được lỗi khởi chạy | Bắt và xử lý lỗi khởi chạy riêng với exit code |

## 13. Bài tập tự kiểm tra

### Bài 1: Phân tách command

Muốn chạy `tool --input report.csv`, nên tạo ProcessBuilder với một String hay ba String?

**Đáp án:** Ba String: `tool`, `--input`, `report.csv`. Phần tử đầu là executable, hai phần tử sau là argument.

### Bài 2: Đường dẫn có khoảng trắng

Đường dẫn `C:\Reports\Annual Report.csv` cần được đặt trong command list như thế nào?

**Đáp án:** Đưa toàn bộ `Path.toString()` vào một phần tử. Không cần tự bọc dấu nháy kép.

### Bài 3: Dấu nháy

Nếu argument là chuỗi chứa hai dấu nháy quanh tên file, hai dấu nháy có tự bị loại bỏ không?

**Đáp án:** Không. Khi chạy trực tiếp executable, dấu nháy là ký tự của argument. Chỉ thêm chúng nếu chương trình đích yêu cầu dữ liệu có dấu nháy.

### Bài 4: Wildcard

`new ProcessBuilder("tool", "*.txt")` có tự truyền tất cả file TXT không?

**Đáp án:** Không. Wildcard không tự được shell mở rộng. Hãy liệt kê file trong Java và truyền từng đường dẫn.

### Bài 5: Shell injection

Truyền input người dùng thành một phần tử argument có loại bỏ shell injection không?

**Đáp án:** Khi gọi executable trực tiếp, shell không diễn giải metacharacter. Tuy nhiên vẫn phải kiểm tra option injection và cách parser của chương trình đích xử lý argument.

### Bài 6: Option injection

Tên file bắt đầu bằng `--delete` có thể gây vấn đề gì?

**Đáp án:** Chương trình đích có thể hiểu nó là option. Validate input và dùng dấu kết thúc option `--` nếu CLI hỗ trợ.

### Bài 7: Working directory

Gọi `builder.directory(path.toFile())` có thêm path vào command list không?

**Đáp án:** Không. Nó cấu hình thư mục làm việc của tiến trình con; command và arguments không thay đổi.

### Bài 8: Command list mutable

Sửa danh sách trả về từ `builder.command()` có ảnh hưởng lần `start()` sau không?

**Đáp án:** Có. Đây là danh sách command của builder; thay đổi nó làm thay đổi cấu hình sẽ được dùng khi khởi chạy.

## 14. Tài liệu đối chiếu

- [Java SE 25 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): constructor, command list, working directory, environment, redirects và start.
- [Java SE 25 API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): vòng đời process, stream, wait và exit value.
- [Java SE 25 API — Path](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): biểu diễn và chuẩn hóa đường dẫn.
- [Java SE 25 API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): duyệt và thao tác file từ Java.

**Ghi nhớ:** Phần tử đầu tiên của command list là executable; mỗi phần tử tiếp theo là một argument. ProcessBuilder không tự tách dòng lệnh, mở rộng wildcard hoặc diễn giải pipe/redirection như shell. Truyền path và dữ liệu có khoảng trắng thành một phần tử, gọi executable trực tiếp, validate theo parser của chương trình đích và chỉ gọi shell khi thật sự cần với script cố định, được kiểm soát.
