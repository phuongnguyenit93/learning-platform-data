# Ảnh hưởng của shell, dấu cách và ký tự đặc biệt

## 1. ProcessBuilder truyền lệnh và đối số như thế nào?

`ProcessBuilder` khởi chạy một tiến trình từ danh sách phần tử lệnh. Phần tử đầu tiên là chương trình cần chạy; các phần tử tiếp theo là các đối số được truyền cho chương trình đó. Mỗi phần tử trong danh sách là một argument riêng.

Điểm quan trọng: `ProcessBuilder` **không tự mở shell** và không tự phân tích một chuỗi lệnh theo dấu cách. Các ký hiệu như dấu cách, dấu nháy, dấu chấm phẩy, pipe, dấu lớn hơn, dấu sao hoặc biến môi trường không tự có ý nghĩa cú pháp shell khi chúng chỉ là nội dung của một argument.

Ví dụ:

```java
ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--input",
        "annual report.csv",
        "--label",
        "Quarter 1 & 2");
```

Chương trình nhận các argument theo đúng ranh giới danh sách:

1. `--input`
2. `annual report.csv`
3. `--label`
4. `Quarter 1 & 2`

Dấu cách trong tên tệp không chia argument thành nhiều phần. Dấu `&` trong nhãn cũng chỉ là ký tự dữ liệu. Không cần thêm dấu nháy quanh các argument này.

Sau bài học, bạn có thể:

- Phân biệt danh sách argument với cú pháp của shell.
- Truyền đường dẫn có dấu cách và argument chứa ký tự đặc biệt.
- Hiểu vì sao dấu nháy trong danh sách có thể trở thành ký tự literal.
- Chủ động gọi shell khi thực sự cần pipeline, redirection hoặc shell builtin.
- Nhận biết khác biệt giữa Windows Command Prompt, PowerShell và POSIX shell.
- Giảm nguy cơ command injection bằng cách tách executable khỏi dữ liệu đầu vào.

## 2. Danh sách argument là ranh giới dữ liệu

Hai constructor thường dùng của `ProcessBuilder` nhận một danh sách hoặc một dãy chuỗi:

```java
ProcessBuilder fromList =
        new ProcessBuilder(commandList);

ProcessBuilder fromArguments =
        new ProcessBuilder("git", "status", "--short");
```

Trong cả hai trường hợp, mỗi phần tử là một argument. Không có bước tự động tách chuỗi theo dấu cách như khi người dùng nhập lệnh vào terminal.

### 2.1. Không truyền cả câu lệnh thành một chuỗi duy nhất

Đoạn sau thường sai:

```java
ProcessBuilder wrong = new ProcessBuilder(
        "git status --short");
```

Java coi toàn bộ `git status --short` là tên chương trình cần chạy. Nó không tự hiểu `git` là executable và `status`, `--short` là các argument.

Viết đúng:

```java
ProcessBuilder correct = new ProcessBuilder(
        "git", "status", "--short");
```

Nếu đường dẫn executable có dấu cách, toàn bộ đường dẫn vẫn nằm trong phần tử đầu tiên:

```java
ProcessBuilder builder = new ProcessBuilder(
        "C:\\Program Files\\Acme\\bin\\report-tool.exe",
        "--input",
        "C:\\Data Files\\annual report.csv");
```

Không chia đường dẫn executable thành nhiều phần tử chỉ vì nó có dấu cách. Cũng không thêm dấu nháy vào chuỗi đường dẫn; danh sách argument đã giữ ranh giới cho bạn.

## 3. Dấu cách và dấu nháy trong argument

Khi gọi trực tiếp executable, argument có dấu cách vẫn là một phần tử độc lập:

```java
String fileName = "annual report final.csv";
String title = "Report for Q1 and Q2";

ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--file", fileName,
        "--title", title);
```

Không nên thêm dấu nháy vào giá trị:

```java
String fileName = "\"annual report final.csv\"";
```

Trong cách gọi trực tiếp, dấu nháy này không còn là cú pháp bao argument. Nó có thể được truyền nguyên văn cho chương trình đích, khiến chương trình nhận tên tệp có cả ký tự nháy và không tìm thấy tệp.

Nếu tên tệp thật sự chứa dấu nháy hợp lệ trên hệ điều hành và filesystem tương ứng, dấu nháy phải được truyền như dữ liệu theo đúng API của nền tảng. Không thêm dấu nháy chỉ để bảo vệ khoảng trắng trong danh sách argument.

### 3.1. Chuỗi Java và dấu gạch chéo ngược

Trên Windows, đường dẫn thường dùng dấu gạch chéo ngược. Trong Java String literal, dấu `\` cần được escape:

```java
String executable =
        "C:\\Program Files\\Acme\\tool.exe";
String input =
        "C:\\Data Files\\report.csv";

ProcessBuilder builder =
        new ProcessBuilder(executable, "--input", input);
```

Hai dấu gạch chéo ngược trong mã nguồn tạo thành một dấu gạch chéo ngược trong giá trị String. Đây là quy tắc escape của Java, không phải quy tắc quote của shell.

## 4. Ký tự đặc biệt không tự được shell diễn giải

Các ký tự sau thường có ý nghĩa đặc biệt trong một số shell:

| Ký tự/cú pháp | Ý nghĩa có thể có trong shell | Khi là argument trực tiếp |
| --- | --- | --- |
| `&` | Chạy lệnh nền hoặc nối lệnh tùy shell | Ký tự dữ liệu |
| `;` | Phân tách lệnh | Ký tự dữ liệu |
| `|` | Pipe giữa hai lệnh | Ký tự dữ liệu |
| `>` / `<` | Chuyển hướng output/input | Ký tự dữ liệu |
| `*` / `?` | Mở rộng wildcard/glob | Ký tự dữ liệu |
| `$NAME` | Mở rộng biến trong POSIX shell | Chuỗi literal |
| `%NAME%` | Mở rộng biến trong `cmd.exe` | Chuỗi literal |
| `$(...)` | Command substitution trong POSIX shell | Chuỗi literal |
| Dấu nháy đơn/kép | Nhóm hoặc bảo vệ từ trong shell | Ký tự dữ liệu |

Ví dụ truyền một argument có nhiều ký tự như vậy:

```java
String pattern = "*.csv";
String label = "draft & review; phase 2";
String literal = "$HOME/$(whoami) > output.txt";

ProcessBuilder builder = new ProcessBuilder(
        "tool",
        "--pattern", pattern,
        "--label", label,
        "--description", literal);
```

Khi `tool` được chạy trực tiếp, Java không yêu cầu shell mở rộng `*.csv`, thay `$HOME`, thực thi `whoami` hoặc chuyển hướng `> output.txt`. Chương trình đích nhận các chuỗi này và tự quyết định ý nghĩa của chúng theo cú pháp riêng.

Lưu ý: chương trình đích vẫn có thể diễn giải argument như glob, biểu thức, tên option hoặc truy vấn. Việc không có shell chỉ loại bỏ bước phân tích cú pháp shell; nó không tự xác thực dữ liệu theo quy tắc của chương trình đích.

## 5. Dấu nháy không phải thứ cần tự thêm khi dùng ProcessBuilder

Một lỗi phổ biến là tự nối dấu nháy vào từng argument vì nghĩ Java sẽ ghép tất cả phần tử thành một dòng terminal:

```java
String path = "C:\\Data Files\\report.csv";

// Không nên: dấu nháy trở thành một phần của argument.
ProcessBuilder wrong = new ProcessBuilder(
        "tool", "--input", "\"" + path + "\"");

// Đúng: giữ nguyên giá trị argument.
ProcessBuilder right = new ProcessBuilder(
        "tool", "--input", path);
```

Với cách gọi trực tiếp, danh sách phần tử đã thể hiện ranh giới argument. Việc tự thêm dấu nháy có thể khiến chương trình đích nhận thêm ký tự không mong muốn.

### 5.1. Lưu ý về Windows

Trên nhiều hệ thống POSIX, API tạo tiến trình nhận danh sách argument tách biệt. Trên Windows, việc khởi chạy tiến trình thường đi qua command line dạng chuỗi; chương trình đích tự phân tích chuỗi đó thành argument theo quy tắc của runtime hoặc ứng dụng.

Java xử lý việc chuyển danh sách argument sang cơ chế khởi chạy của nền tảng, nhưng các chương trình Windows có thể dùng quy tắc phân tích command line khác nhau. Vì thế:

- Vẫn truyền từng argument bằng danh sách `ProcessBuilder`.
- Không tự ghép một command line bằng cách nối dấu cách.
- Kiểm thử với executable đích thực tế, đặc biệt khi nó dùng parser argument riêng.
- Không giả định quy tắc quote của `cmd.exe`, PowerShell và parser của chương trình đích là giống nhau.

Danh sách argument là cách thể hiện ý định đúng ở tầng Java; nó không loại bỏ khác biệt giữa hệ điều hành và parser của executable.

## 6. Shell không tự chạy các lệnh builtin hoặc cú pháp pipeline

Những lệnh như `cd`, `dir` trong `cmd.exe`, `copy` hoặc pipeline không nhất thiết là executable độc lập có thể gọi trực tiếp. Một số lệnh là builtin của shell.

Ví dụ sau không có nghĩa là chạy lệnh shell:

```java
ProcessBuilder builder = new ProcessBuilder(
        "echo", "hello", ">", "output.txt");
```

Nếu môi trường có executable tên `echo`, Java sẽ chạy nó và truyền `hello`, `>`, `output.txt` thành các argument. Trên Windows, `echo` thường là builtin của `cmd.exe`, nên gọi trực tiếp như executable có thể không chạy được. Trong cả hai trường hợp, dấu `>` không tự chuyển hướng output.

Nếu muốn ghi output ra file, có thể dùng API I/O của Java. Các API redirect trực tiếp tới file của ProcessBuilder được bổ sung từ Java 7; khi cần tương thích Java 5, hãy tự đọc/ghi các stream của tiến trình. Nếu cần pipeline, biến môi trường shell hoặc builtin, phải chủ động gọi một shell cụ thể.

## 7. Chủ động gọi shell khi thực sự cần

Khi cần shell syntax, hãy đưa shell executable vào danh sách command một cách tường minh. Chuỗi script là một argument riêng được shell phân tích:

- POSIX: thường gọi `/bin/sh -c`.
- Windows Command Prompt: thường gọi `cmd.exe /c`.
- PowerShell: gọi executable PowerShell với tham số phù hợp.

Các shell không dùng chung cú pháp quoting, escaping, biến môi trường hay pipeline. Chọn đúng shell theo nền tảng và yêu cầu triển khai.

### 7.1. Ví dụ POSIX shell với script cố định

Ví dụ sau dùng pipeline trong một script cố định:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/bin/sh",
        "-c",
        "printf '%s\\n' 'first line' | tr a-z A-Z");
```

`/bin/sh` là chương trình được chạy; `-c` yêu cầu shell phân tích argument tiếp theo như một script. Lúc này pipe `|`, dấu nháy và các cú pháp khác mới có ý nghĩa shell.

### 7.2. Truyền dữ liệu động cho POSIX shell

Nếu cần đưa một giá trị động vào script POSIX, không nối trực tiếp giá trị đó vào chuỗi script. Truyền nó thành positional argument và tham chiếu có quote trong script:

```java
String fileName = "report & review; final.txt";

ProcessBuilder builder = new ProcessBuilder(
        "/bin/sh",
        "-c",
        "printf '%s\\n' \"$1\"",
        "sh",
        fileName);
```

Với dạng gọi `sh -c command_string command_name argument...`, chuỗi `sh` được dùng làm `$0`, còn `fileName` trở thành `$1`. Trong script, `"$1"` được quote nên nội dung của biến được xem là một giá trị, không được phân tích lại thành dấu `&`, dấu `;` hay lệnh shell mới.

Đây là quy tắc cho POSIX shell. Không sao chép cách truyền positional argument này sang `cmd.exe` hoặc PowerShell rồi kỳ vọng có cùng semantics.

### 7.3. Ví dụ Windows Command Prompt

Khi cần gọi builtin hoặc cú pháp của Command Prompt, có thể gọi `cmd.exe /c` với script cố định:

```java
ProcessBuilder builder = new ProcessBuilder(
        "cmd.exe",
        "/c",
        "echo First & echo Second");
```

Ở đây `&` được `cmd.exe` phân tích để chạy hai lệnh. Nếu bỏ `cmd.exe /c`, dấu `&` chỉ là một phần tử argument thông thường.

Quy tắc xử lý dấu nháy, `%`, `^`, `&`, `|` và dấu ngoặc trong `cmd.exe` khá phức tạp, đồng thời còn chịu ảnh hưởng của cách Windows tạo command line. Không tự viết một hàm escape chung cho mọi shell. Nếu dữ liệu động có thể đến từ người dùng, ưu tiên gọi executable trực tiếp và truyền từng argument; chỉ dùng shell khi có lý do rõ ràng và có quy tắc xử lý đầu vào riêng cho shell đó.

## 8. Dấu cách trong đường dẫn executable và working directory

Đường dẫn chương trình có dấu cách vẫn là phần tử đầu tiên:

```java
String executable =
        "C:\\Program Files\\Vendor\\bin\\converter.exe";

ProcessBuilder builder = new ProcessBuilder(
        executable,
        "--format",
        "pdf");
```

Không cần đặt đường dẫn trong dấu nháy. Nếu executable không nằm trong `PATH`, nên dùng đường dẫn đã xác định rõ thay vì phụ thuộc thư mục hiện tại.

Thư mục làm việc của tiến trình con có thể được đặt bằng `directory()`:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(
        "converter", "--input", "source file.txt");

builder.directory(new File("C:\\Work Area\\job 17"));
```

Đây là cách đặt working directory cho tiến trình con. Không cần gọi shell với `cd` chỉ để đổi thư mục trước khi chạy chương trình.

## 9. Biến môi trường không tự được mở rộng

`ProcessBuilder.environment()` cho phép đọc và thay đổi environment map của tiến trình con:

```java
ProcessBuilder builder = new ProcessBuilder(
        "tool", "--config", "config file.json");

builder.environment().put("APP_MODE", "production");
```

Trong cách gọi trực tiếp, argument `"$HOME/config"` hoặc `"%USERPROFILE%\\config"` không tự được Java thay bằng giá trị biến môi trường. Nếu muốn truyền giá trị đã mở rộng, hãy đọc biến từ `System.getenv()` rồi tạo argument cụ thể. Nếu muốn shell mở rộng biến, phải gọi shell và chấp nhận semantics của shell đó.

Không ghi secret vào command line hoặc log nếu có thể tránh. Argument có thể bị quan sát bởi công cụ quản trị hệ thống hoặc hệ thống giám sát tiến trình tùy nền tảng. Với dữ liệu nhạy cảm, cân nhắc cơ chế cấu hình hoặc kênh trao đổi an toàn mà chương trình đích hỗ trợ.

## 10. Tránh command injection và argument injection

Command injection thường xảy ra khi ứng dụng nối dữ liệu không tin cậy vào một chuỗi script rồi đưa chuỗi đó cho shell:

```java
String userInput = "report.txt; remove-important-data";

// Nguy hiểm: dữ liệu trở thành một phần của cú pháp shell.
String script = "tool --input " + userInput;
ProcessBuilder unsafe = new ProcessBuilder(
        "/bin/sh", "-c", script);
```

Shell có thể phân tích dấu chấm phẩy thành dấu phân tách lệnh. Người dùng vì thế có thể thay đổi cấu trúc lệnh mà ứng dụng định chạy.

Ưu tiên gọi trực tiếp executable và truyền dữ liệu thành một argument:

```java
String userInput = "report.txt; remove-important-data";

ProcessBuilder safer = new ProcessBuilder(
        "tool",
        "--input",
        userInput);
```

Trong trường hợp này dấu chấm phẩy không trở thành cú pháp shell. Tuy nhiên, vẫn cần kiểm tra theo quy tắc của `tool`: nếu chương trình đích coi giá trị bắt đầu bằng dấu `-` là option, dữ liệu có thể gây **argument injection** dù không có shell.

Các biện pháp nên áp dụng:

- Dùng executable cố định hoặc allowlist executable được phép.
- Truyền mỗi argument thành một phần tử riêng; không ghép command line bằng nối chuỗi.
- Xác thực dữ liệu theo kiểu và miền giá trị mong đợi.
- Nếu chương trình hỗ trợ, đặt `--` trước các argument dữ liệu để kết thúc việc phân tích option.
- Dùng đường dẫn được kiểm soát và kiểm tra quyền truy cập đối với tệp.
- Tránh đưa dữ liệu không tin cậy vào shell script; nếu bắt buộc dùng shell, dùng cơ chế truyền argument riêng và quote đúng cú pháp shell cụ thể.
- Không dựa vào một hàm escape dùng chung cho POSIX shell, `cmd.exe` và PowerShell.

### 10.1. Dấu -- chỉ có tác dụng khi chương trình đích hỗ trợ

Ví dụ:

```java
ProcessBuilder builder = new ProcessBuilder(
        "file-tool",
        "--delete",
        "--",
        userSuppliedFileName);
```

Với chương trình hỗ trợ quy ước `--`, các giá trị sau dấu này được xử lý như operand thay vì option. Đây không phải quy tắc do ProcessBuilder áp đặt; cần đọc hợp đồng CLI của executable.

## 11. Khác biệt giữa POSIX shell, cmd.exe và PowerShell

Không có một quy tắc quote duy nhất áp dụng cho mọi shell:

| Đặc điểm | POSIX shell (sh, bash) | Windows cmd.exe | PowerShell |
| --- | --- | --- | --- |
| Chạy script | `-c` | `/c` | `-Command` hoặc tham số tương ứng |
| Biến môi trường | `$NAME` | `%NAME%` | `$env:NAME` |
| Pipeline | `|` | `|` | `|` |
| Phân tách lệnh | `;` | `&` hoặc cú pháp khác | `;` |
| Quote thông dụng | `'...'`, `"..."` | Quy tắc riêng, có `^` và `%` | `'...'`, `"..."` với semantics PowerShell |

Bảng chỉ nêu cú pháp khái quát. Chi tiết escaping còn phụ thuộc shell version, cách gọi, expansion và parser của executable cuối cùng.

Với ứng dụng đa nền tảng, cách đơn giản và an toàn hơn thường là không gọi shell: xác định executable phù hợp theo hệ điều hành và truyền danh sách argument. Nếu sản phẩm thực sự cần shell, hãy viết và kiểm thử riêng phần tích hợp cho từng shell được hỗ trợ.

## 12. ProcessBuilder không thay thế parser của chương trình đích

Khi một argument đã tới chương trình con, chương trình đó có thể tiếp tục diễn giải nó theo quy tắc riêng:

- Một argument bắt đầu bằng `-` có thể là option.
- Một argument có `*` có thể được chương trình coi là pattern.
- Một chuỗi có dấu phẩy có thể được parse như danh sách.
- Một đường dẫn có `..` có thể truy cập thư mục cha nếu không được kiểm tra.
- Một truy vấn SQL hoặc biểu thức vẫn có thể có injection theo ngôn ngữ riêng của nó.

Vì thế, bỏ shell chỉ giải quyết một lớp phân tích cú pháp. Ứng dụng vẫn cần xác thực dữ liệu và dùng API tham số hóa của chương trình đích nếu có.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Truyền `"git status"` thành một phần tử | ProcessBuilder không tự tách theo dấu cách | Truyền `"git"`, `"status"` thành hai phần tử |
| Tự thêm dấu nháy quanh đường dẫn | Dấu nháy có thể trở thành dữ liệu literal | Truyền nguyên đường dẫn như một argument |
| Nghĩ `>` tự chuyển hướng output | Không có shell phân tích cú pháp | Dùng API I/O hoặc chủ động gọi shell |
| Nghĩ `*.txt` tự mở rộng | Wildcard expansion là việc của shell hoặc chương trình đích | Truyền pattern cho chương trình hỗ trợ nó hoặc gọi shell có chủ đích |
| Nghĩ `$HOME` hoặc `%TEMP%` tự được thay thế | ProcessBuilder không tự mở rộng biến | Đọc giá trị từ Java hoặc gọi shell phù hợp |
| Nối input vào chuỗi `sh -c`/`cmd /c` | Input có thể thay đổi cú pháp lệnh | Tránh shell; truyền dữ liệu tách biệt và xác thực |
| Dùng cùng một cách escape cho mọi OS | Shell và parser command line khác nhau | Tích hợp riêng theo shell cụ thể |
| Nghĩ không có shell là hết injection | Executable đích vẫn có thể diễn giải option/pattern/query | Kiểm tra argument theo hợp đồng CLI |
| Dùng tên lệnh builtin như executable độc lập | Lệnh có thể chỉ tồn tại trong shell | Gọi shell cụ thể hoặc dùng API Java tương đương |
| Dựa vào working directory mặc định | Kết quả phụ thuộc nơi khởi chạy ứng dụng | Đặt `directory()` rõ ràng khi cần |

## 14. Bài tập tự kiểm tra

1. Tạo ProcessBuilder chạy một executable với đường dẫn có dấu cách và hai argument khác nhau.
2. Vì sao `new ProcessBuilder("git status")` không tương đương `new ProcessBuilder("git", "status")`?
3. Truyền chuỗi `report & review; *.csv` như một argument và giải thích ký tự nào được shell diễn giải khi không có shell.
4. Vì sao không nên tự thêm dấu nháy vào đường dẫn trước khi truyền cho ProcessBuilder?
5. Viết ví dụ gọi `/bin/sh -c` với một script pipeline cố định.
6. Truyền một tên tệp động vào POSIX shell bằng positional argument `$1` và quote đúng cách.
7. Nêu vì sao không thể dùng cùng một hàm escaping cho POSIX shell và `cmd.exe`.
8. Đặt working directory bằng `ProcessBuilder.directory()`.
9. Đặt biến môi trường cho tiến trình con bằng `environment()`.
10. Phân biệt command injection với argument injection.
11. Khi nào `--` có thể bảo vệ một giá trị bắt đầu bằng dấu `-`?
12. Thiết kế cách chạy công cụ đa nền tảng mà không phụ thuộc shell.

## 15. Nguyên tắc áp dụng trong Java hiện đại

- Dùng danh sách argument của ProcessBuilder; mỗi phần tử tương ứng một giá trị argument.
- Không truyền cả câu lệnh thành một String và mong Java tự tách token.
- Không thêm dấu nháy để bảo vệ dấu cách khi gọi executable trực tiếp.
- Xem dấu cách và ký tự shell đặc biệt là dữ liệu bình thường khi không có shell.
- Dùng `directory()` và `environment()` để cấu hình working directory và môi trường tiến trình con.
- Chỉ gọi `/bin/sh`, `cmd.exe` hoặc PowerShell khi thật sự cần shell syntax/builtin.
- Không nối dữ liệu không tin cậy vào script; với POSIX shell, truyền dữ liệu thành positional argument và quote biến đúng cách.
- Không giả định quy tắc quote giống nhau trên các shell hoặc parser của executable.
- Kiểm tra cả argument injection theo cú pháp của chương trình đích; dùng `--` nếu CLI hỗ trợ.
- Ưu tiên executable và đường dẫn được kiểm soát, xác thực dữ liệu trước khi khởi chạy.

## Tài liệu tham khảo

- [Java SE 25 API – ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html) — danh sách command, working directory, environment và khởi chạy tiến trình.
- [Java SE 25 API – Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html) — vòng đời tiến trình và các luồng I/O.
- [POSIX sh utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/sh.html) — tùy chọn -c, positional parameters và shell command language.
- [Microsoft cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — cách gọi Command Prompt và tham số /c.
- [Microsoft PowerShell quoting rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quy tắc dấu nháy trong PowerShell.
