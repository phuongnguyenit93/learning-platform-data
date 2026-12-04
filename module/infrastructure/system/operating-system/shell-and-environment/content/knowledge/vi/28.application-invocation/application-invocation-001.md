# Chạy chương trình với danh sách đối số

Trong terminal, ta nhập một dòng như `mytool --input "report 2026.csv" --format json`. Nhưng khi **một ứng dụng khác cần khởi chạy `mytool`**, cách ít nhập nhằng hơn là lưu **tên executable** và **danh sách các đối số** thành các giá trị riêng, thay vì ghép một chuỗi rồi nhờ shell đoán chỗ tách. Khác biệt này quyết định đường dẫn có khoảng trắng, chuỗi rỗng, dấu nháy, ký tự đặc biệt và input người dùng có được chuyển nguyên vẹn hay không.

Bài **“Chạy chương trình với danh sách đối số”** thuộc chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và PATH, phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài tập trung vào cách **ứng dụng tạo tiến trình con và truyền đối số có cấu trúc**, không giả định mọi hệ điều hành có cùng cơ chế truyền.

**Mục tiêu học tập**

- Biểu diễn một lời gọi bằng **executable + danh sách đối số**, biết phần tử nào đến chương trình con.
- Phân biệt **argument list** với **command string**, và hiểu vì sao gọi qua shell tạo thêm một tầng parser hoặc rủi ro injection.
- Hiểu cơ bản POSIX `execve`, `argv` và khác biệt của Windows `CreateProcessW`.
- Dùng Python `subprocess.run([...], shell=False)`, Node.js `spawn`/`execFile`, Java `ProcessBuilder` và Go `exec.Command`.
- Dùng Bash array với `"${args[@]}"` và PowerShell call operator với array, lưu ý khác biệt phiên bản.
- Giữ nguyên argument có khoảng trắng, dấu nháy, chuỗi rỗng và ký tự như `&`, `;` khi chúng là dữ liệu.
- Phân biệt arguments, environment, working directory, stdin/stdout/stderr, exit status và process lifecycle.
- Xử lý lỗi không tìm thấy executable, exit code nonzero, timeout, Unicode, output lớn và tiến trình con còn chạy.
- Kiểm thử bằng một chương trình chỉ in argument list nhận được, không phải thử với lệnh thay đổi dữ liệu hệ thống.
- Áp dụng validation, executable trust, quyền tối thiểu và logging không lộ secret.

## 1. Một dòng lệnh hiển thị không phải danh sách đối số

Xét lời gọi trong terminal:

~~~bash
mytool --input "report 2026.csv" --format json
~~~

Bash phân tích cú pháp/quoting rồi thường tạo các argument sau:

~~~text
executable: mytool
arguments:
  [0] --input
  [1] report 2026.csv
  [2] --format
  [3] json
~~~

Dấu nháy đôi dùng để **nhóm giá trị trong shell**; chúng thường không phải nội dung của đối số `report 2026.csv`. Nếu ứng dụng gửi nguyên chuỗi này tới một API/launcher khác, kết quả có thể thay đổi theo parser.

### 1.1. Vì sao không nên nối chuỗi thủ công?

~~~python
# Thiết kế dễ lỗi nếu file_name đến từ input:
command = "mytool --input " + file_name + " --format json"
~~~

Chuỗi không cho biết đối số chứa khoảng trắng cần tách thế nào hoặc ký tự `&`, `;`, newline có bị diễn giải như shell syntax khi gọi qua shell.

Thay bằng dữ liệu có cấu trúc:

~~~python
program = "mytool"
args = ["--input", file_name, "--format", "json"]
~~~

Dùng API **không qua shell** với một danh sách đối số để giữ từng phần tử như dữ liệu.

### 1.2. Argument list không làm nghiệp vụ tự an toàn

Nếu ứng dụng đích hỗ trợ `--delete`, `--output` hoặc đường dẫn nhạy cảm, dữ liệu đối số vẫn có thể làm công cụ thực hiện một tác vụ không mong muốn theo **logic của chính công cụ**. Argument list loại bỏ một lớp parser của shell; nó không thay authorization, validation hay giới hạn chức năng.

## 2. Mô hình dữ liệu: executable và arguments

Một lời gọi nên được mô tả rõ:

~~~text
launch(
    executable = "/opt/tools/mytool",
    arguments  = ["--input", "report 2026.csv", "--format", "json"],
    cwd        = "/workspace/reports",
    env        = {...},
    stdin      = ...,
    stdout     = ...,
    stderr     = ...
) -> {pid, exit_code, outputs}
~~~

`cwd`, `env`, stdin và output streams là thuộc tính **riêng với đối số**, không phải những chuỗi cần nhét vào command string.

### 2.1. Một phần tử là một đối số

~~~text
["--name", "Nguyễn An"]  -> hai đối số
["--name Nguyễn An"]    -> một đối số
~~~

Một CLI parser thường hiểu hai trường hợp khác nhau. Dấu cách trong phần tử thứ hai là **dữ liệu literal**, không tự tách khi API giữ ranh giới.

### 2.2. Cặp flag và value có thể khác flag bằng dấu bằng

~~~text
["--timeout", "30"]  -> hai đối số
["--timeout=30"]     -> một đối số
~~~

Hai cách **chỉ tương đương nếu chương trình đích hỗ trợ cả hai**. API truyền argument không tự quyết định semantics của option.

### 2.3. Dấu nháy có thực sự thuộc argument không?

~~~text
["--name", "Alice Smith"]       -> không có dấu nháy literal
["--name", "\"Alice Smith\""]   -> value có dấu nháy literal
~~~

Khi gọi API list, **đừng tự thêm dấu nháy chỉ vì chuỗi có khoảng trắng**. Trên POSIX, phần tử được truyền dưới dạng dữ liệu. Trên Windows, API/runtime có thể mã hóa thành command-line string; hãy sử dụng thư viện đã xử lý việc đó.

## 3. POSIX: execve nhận argv, environment và executable path

Trên nhiều hệ Unix-like, kernel interface `execve` có dạng:

~~~c
int execve(const char *pathname, char *const argv[], char *const envp[]);
~~~

- `pathname`: đường dẫn chương trình.
- `argv`: danh sách con trỏ tới các chuỗi kết thúc bởi NUL; kết thúc toàn danh sách bằng con trỏ null.
- `envp`: dữ liệu environment chuyển sang process image mới.

~~~text
argv[0] -> "/usr/bin/mytool"
argv[1] -> "--input"
argv[2] -> "report 2026.csv"
argv[3] -> "--format"
argv[4] -> "json"
argv[5] -> NULL
~~~

`argv[0]` thường là tên/path chương trình theo quy ước, các entry sau là đối số. **Kernel không dùng Bash để expand `*`, `$(...)` hoặc `;`** khi gọi `execve` trực tiếp.

### 3.1. execve không tự tìm trong PATH

`execve("/usr/bin/mytool", ...)` nhận pathname đã chỉ rõ; các interface khác như `execvp`, `posix_spawnp` hoặc wrapper thư viện có thể làm PATH lookup. Khi chương trình được chỉ định bằng tên `mytool`, cần hiểu chính sách của API được sử dụng.

### 3.2. argv[0] không phải bằng chứng executable thực

Phía gọi có thể cung cấp `argv[0]` khác pathname; một số công cụ có chủ đích thay tên hiển thị. Không dựa vào `argv[0]` để chứng minh file thực thi thật đã được nạp hoặc tin cậy.

### 3.3. Dấu nháy là cú pháp của shell, không phải của argv

`a b` và `"a b"` đều có thể được truyền dưới dạng một argument. Chuỗi thứ hai **thực sự chứa dấu nháy**. Shell mới là thành phần thường loại bỏ dấu nháy syntactic của dòng lệnh sau khi phân tích.

## 4. Windows: CreateProcess có chuỗi command line

Windows `CreateProcessW` nhận application name (khi tách được chỉ định) và **command-line string**. Không có một ABI argument vector thống nhất ở kernel như POSIX. Runtime trong process đích có thể parse chuỗi thành `argv` theo quy tắc của nó.

~~~text
Launcher
   |
   +-- executable path
   +-- Windows command-line string
              |
              v
       CreateProcessW
              |
              v
       Runtime/parser của ứng dụng đích
              |
              v
       Danh sách argument ứng dụng sử dụng
~~~

Ứng dụng dùng Microsoft C/C++ runtime thường có quy tắc parse quotes/backslashes; ứng dụng dùng `CommandLineToArgvW` hoặc parser riêng có thể khác. Một API `ArgumentList` của launcher trên Windows thường phải **mã hóa list thành command-line string** theo quy tắc thích hợp.

### 4.1. Phân biệt executable với command line

Khi có thể, đặt **absolute executable path** riêng thay vì xây cả executable lẫn options thành một chuỗi. Điều này giảm nhập nhằng về đường dẫn có khoảng trắng và search order, nhưng vẫn phải xác minh binary đáng tin, quyền và version.

### 4.2. Backslash trước dấu nháy là điểm khó

Một hàm ngây thơ như:

~~~text
quote(arg) = '"' + arg + '"'
~~~

không phải thuật toán quoting Windows tổng quát, đặc biệt khi argument chứa dấu `\` trước dấu `"` hoặc trailing backslash. Dùng thư viện chuẩn đã giải quyết cơ chế của runtime đích và kiểm thử edge cases thực.

### 4.3. CMD thêm một lớp parser

Nếu launcher gọi `cmd.exe /c`, chuỗi sau `/c` còn qua cú pháp CMD như `%VAR%`, `!VAR!`, `&`, `|`, `^`, redirection. Quoting cho Windows C runtime không tự bảo vệ lớp **CMD parser**. Đừng chọn shell chỉ để gọi một executable bình thường.

### 4.4. Không giả định mọi chương trình Windows đều qua CMD

`CreateProcessW` và thư viện tương ứng có thể khởi chạy executable trực tiếp, **không mở CMD**. Shell chỉ xuất hiện khi launcher chọn sử dụng nó hoặc loại chương trình/script cần một interpreter.

## 5. Giá trị đặc biệt trong danh sách đối số

Xét các giá trị:

~~~text
A = "one two"        (khoảng trắng)
B = ""               (chuỗi rỗng)
C = "a&b;c|d"        (ký tự đặc biệt với shell)
D = "line1\nline2"   (newline)
~~~

Một interface list không dùng shell có thể giữ nguyên các ranh giới này trong giới hạn OS/runtime; `C` không tự thành pipeline hay command separator.

### 5.1. Empty argument không giống không có argument

~~~text
["--label", ""]  -> có option và chuỗi rỗng
["--label"]      -> có option nhưng thiếu value
[]               -> không truyền option
~~~

Giữ argument rỗng có thể khác nhau giữa phiên bản PowerShell và parser Windows. Cần test với runtime đích, không chỉ nhìn cách hiển thị câu lệnh.

### 5.2. NUL không phải chuỗi argument hợp lệ

POSIX dùng NUL kết thúc chuỗi argument; Python subprocess cũng từ chối embedded NUL. Nếu cần chuyển binary data, dùng **stdin, file, pipe hoặc IPC**, không ép dữ liệu nhị phân tùy ý thành một argument.

### 5.3. Unicode và newline cần kiểm thử end-to-end

POSIX chuyển các byte strings; cách ứng dụng giải mã phụ thuộc runtime/locale. Windows `CreateProcessW` dùng command line UTF-16, nhưng đích có thể parse/convert khác. Với tên tiếng Việt, emoji, newline hoặc path đặc biệt, kiểm thử xem đích nhận **đúng từng ký tự và đúng số lượng đối số**.

### 5.4. Có giới hạn độ dài

Windows `CreateProcess` có giới hạn command line thường được nhắc đến khoảng **32.767 ký tự UTF-16** tính cả terminator, còn `cmd.exe` có giới hạn riêng. Trên POSIX, tổng argument + environment thường bị giới hạn theo `ARG_MAX` và các giới hạn runtime/kernel. Dữ liệu lớn nên gửi qua stdin/file/IPC, không nhét thành argument hoặc biến môi trường dài bất tận.

## 6. Vì sao argument list giảm rủi ro shell injection?

**Command injection** thường xảy ra khi dữ liệu người dùng được ghép thành một câu lệnh rồi đưa cho shell phân tích như **code**.

~~~python
import subprocess

user_path = "report 2026.csv"

# Anti-pattern nếu user_path không tin cậy:
command = f"mytool --input {user_path} --format json"
# subprocess.run(command, shell=True)  # Không thực hiện ví dụ nguy hiểm.
~~~

Nếu giá trị chứa dấu khoảng trắng, `;`, `&`, `|`, `$(...)` hoặc ký tự có ý nghĩa trong shell được gọi, việc nối chuỗi không bảo đảm giữ nguyên một đối số.

Dùng cấu trúc:

~~~python
import subprocess

user_path = "report 2026.csv"
subprocess.run(
    ["mytool", "--input", user_path, "--format", "json"],
    shell=False,
    check=True,
)
~~~

`user_path` đến chương trình như **một argument**, không bị shell phân tách theo nội dung khi launcher thực sự gọi executable trực tiếp.

### 6.1. Argument list không thay validation của công cụ đích

Nếu `user_path` bắt đầu bằng `-` và bị tool hiểu là một option ở vị trí đó, hoặc tool có một option cho phép thực thi code riêng, **shell=False chưa tự giải quyết**. Cần:

- Tách rõ option và value theo hợp đồng CLI.
- Dùng `--` kết thúc options nếu **tool đích hỗ trợ** và path được truyền positional.
- Validate path/URL/operation tương ứng; hạn chế nơi được đọc/ghi.
- Không cho input tùy ý chọn executable.
- Dùng quyền tối thiểu khi chạy child.

### 6.2. Không chuyển input thành một “chuỗi command tin cậy” sau khi kiểm tra

Câu lệnh có nhiều lớp parser: shell, wrapper script, CMD, runtime và application parser. Kiểm tra ban đầu có thể không còn đúng sau khi một lớp khác giải mã quote/escape. Lựa chọn ưu tiên là **truyền dữ liệu dưới dạng typed arguments tới API phù hợp**, không phát minh hệ thống escaping riêng khi không cần.

### 6.3. Không lạm dụng shell=True hoặc exec

`shell=True` trong Python hoặc `exec(commandString)` trong Node.js có chỗ dùng hợp lệ nếu ứng dụng cố ý cần cú pháp shell, nhưng khi đó **toàn bộ command string là source code cho shell**. Chỉ dùng với chuỗi cố định/được kiểm soát hoàn toàn hoặc một thiết kế có parser/validation chuyên dụng; không ghép đầu vào người dùng vào câu lệnh.

## 7. Python: subprocess.run với danh sách đối số

Python `subprocess.run` là API thuận tiện khi cần **chạy một child process, đợi kết thúc rồi lấy kết quả**:

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print('Hello from child')"],
    check=True,
)

print("Exit status:", completed.returncode)
~~~

Ở đây:

- `sys.executable` trỏ tới Python interpreter hiện chạy script (nếu giá trị có sẵn).
- `"-c"` là một argument riêng cho Python.
- `"print(...)"` là một argument khác, được **Python interpreter đích** hiểu là code vì chính ta chủ động dùng option `-c`.
- `check=True` yêu cầu Python raise `CalledProcessError` khi exit status khác 0.
- `subprocess.run` mặc định đợi child kết thúc.

### 7.1. Danh sách gồm executable ở vị trí đầu

~~~python
command = [
    sys.executable,
    "-c",
    "import sys; print(repr(sys.argv[1:]))",
    "first value",
    "",
    "a&b;c|d",
]
subprocess.run(command, check=True)
~~~

Kỳ vọng `sys.argv[1:]` trong child chứa ba giá trị tách biệt: `"first value"`, chuỗi rỗng và `"a&b;c|d"`. Dấu `&` hay `;` là **dữ liệu** trong argument chứ không thành toán tử shell.

### 7.2. Vì sao dùng sys.executable thay vì chuỗi "python"?

Tên `python` có thể giải quyết tới executable khác hoặc không tồn tại trong PATH; `sys.executable` chỉ tới interpreter thực của process Python hiện tại. Đây là ví dụ tự chứa để kiểm thử; nếu dự án cần một Python environment khác, phải chỉ định interpreter được quản lý theo chính sách.

### 7.3. Không tự viết dấu nháy vào mỗi phần tử

~~~python
filename = "quarter one.csv"

# Đúng: một argument chứa khoảng trắng.
args = ["mytool", "--input", filename]

# Sai về ý định với API list: quote trở thành dữ liệu literal.
wrong = ["mytool", "--input", '"' + filename + '"']
~~~

Trong trường hợp sai, tool có thể tìm file thực sự tên `"quarter one.csv"` (có dấu nháy), hoặc xử lý theo parser riêng, không phải file `quarter one.csv`.

### 7.4. Tránh dùng os.system để truyền input

`os.system(command)` tiếp nhận một command string và thường chạy qua shell. Với mục tiêu chỉ khởi chạy executable cùng đối số, `subprocess.run(list, shell=False)` rõ ràng hơn về argument boundaries, status và stream handling.

## 8. Python: nhận stdout, stderr mà không nhầm status

Một process có ba luồng quan trọng:

~~~text
Parent
  |
  +-- stdin ---------------> Child
  |
  +<---------------- stdout (data/normal output)
  |
  +<---------------- stderr (diagnostics/errors)
  |
  +<---------------- exit status (sau khi child kết thúc)
~~~

`stdout` và `stderr` là **luồng byte hoặc text**, còn exit status là một giá trị **riêng**.

### 8.1. Capture output khi kết quả vừa phải

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print('DATA'); print('WARN', file=sys.stderr)",
    ],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=False,
)

print("stdout:", repr(result.stdout))
print("stderr:", repr(result.stderr))
print("code:", result.returncode)
~~~

Nếu interpreter thực và encoding phù hợp, `stdout` chứa `DATA`, `stderr` chứa `WARN`, và mã trả có thể là `0`. Nội dung stderr không tự làm status khác 0.

### 8.2. text=True yêu cầu giải mã bytes

Với `text=True`, Python giải mã output theo `encoding` hoặc mặc định môi trường/runtime. Với dữ liệu nhị phân (ảnh, zip, protocol bytes), **không dùng text mode nếu không muốn giải mã**:

~~~python
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ABC')"],
    stdout=subprocess.PIPE,
    check=True,
)
payload = result.stdout  # bytes: b'ABC'
~~~

### 8.3. Capture lớn có thể ngốn bộ nhớ

`capture_output=True` thu stdout và stderr vào bộ nhớ. Nếu child in hàng GB dữ liệu, memory use có thể quá lớn. Dùng streaming, file/pipe được kiểm soát, xử lý giới hạn kích thước hoặc giao thức dữ liệu khác.

### 8.4. stderr không có nghĩa là lỗi nghiệp vụ

Nhiều công cụ ghi progress/warning vào stderr khi vẫn trả `0`. Ngược lại, tool có thể báo lỗi chỉ qua status nhưng stdout chứa dữ liệu một phần. Đừng tự áp chính sách “stderr không rỗng = luôn thất bại” nếu hợp đồng chương trình không nói vậy.

## 9. Python: exit code và ngoại lệ có ý nghĩa khác nhau

`subprocess.run` có thể cho những loại kết quả khác nhau:

| Tình huống | Biểu hiện thường gặp |
| --- | --- |
| Child kết thúc với code 0 | `returncode == 0` |
| Child kết thúc với code khác 0 | `returncode != 0`; với `check=True` raise `CalledProcessError` |
| Không tìm thấy executable | `FileNotFoundError` trước khi có kết quả child |
| Không có quyền chạy | Có thể `PermissionError` |
| Timeout | `TimeoutExpired` |
| Launch/OS error khác | `OSError` hoặc lớp con tương ứng |

### 9.1. Truyền ý nghĩa lỗi về caller

~~~python
import subprocess
import sys

cmd = [sys.executable, "-c", "import sys; sys.exit(7)"]

try:
    subprocess.run(cmd, check=True)
except subprocess.CalledProcessError as exc:
    print("Child returned:", exc.returncode)
~~~

Một wrapper ứng dụng có thể **chuyển nguyên mã** của child hoặc **ánh xạ** sang mã lỗi riêng. Nếu caller mong mã gốc, đừng vô tình bắt exception rồi `sys.exit(0)`.

### 9.2. Mã âm trên POSIX có cách diễn giải riêng trong Python

Khi một child được signal kết thúc trên POSIX, `Popen.returncode` thường âm, ví dụ `-15` có thể biểu thị signal 15. Không áp đặt quy ước âm này cho mọi loại kết thúc process trên Windows. Một công cụ CI có thể trình bày khác.

### 9.3. check=True không chứng minh output hợp lệ

Một child trả `0` chưa bảo đảm file output tồn tại, schema đúng hay dữ liệu đã được commit. Bên gọi còn phải kiểm tra các điều kiện nghiệp vụ sau khi child kết thúc.

## 10. Python: cwd và env là tham số khác arguments

~~~python
import os
import subprocess
import sys
from pathlib import Path

workspace = Path("/example/workspace")  # Chỉ là path minh họa.
custom_env = os.environ.copy()
custom_env["TOOL_MODE"] = "summary"

# Chỉ chạy sau khi đã xác minh workspace tồn tại và được phép dùng.
result = subprocess.run(
    [sys.executable, "-c", "import os; print(os.getcwd()); print(os.getenv('TOOL_MODE'))"],
    cwd=workspace,
    env=custom_env,
    check=True,
    text=True,
)
~~~

- `cwd`: working directory của child, ảnh hưởng relative paths mà child mở.
- `env`: mapping environment được cấp khi tạo child.
- Arguments: các chuỗi mà child nhận theo interface CLI.
- OS permissions: vẫn phụ thuộc identity của process và tài nguyên.

### 10.1. Không sửa global os.environ khi không cần

`os.environ["TOOL_MODE"]="..."` thay environment của Python parent và có thể ảnh hưởng child khác được tạo sau. Nếu chỉ cần một lời gọi riêng, truyền `env=...` vào `subprocess.run` giúp giảm side effects đối với parent.

### 10.2. os.environ.copy() vẫn có thể mang bí mật

Copy toàn bộ environment giữ cả secret hoặc path nhạy cảm do launcher cấp. Nếu cần **tách biệt**, xây allowlist những biến child thực sự cần, đồng thời cân nhắc các biến hệ thống cần cho runtime hoạt động đúng. Trên Windows, môi trường quá tối giản có thể làm một số process không khởi chạy đúng; cần test theo OS.

### 10.3. Relative executable path và cwd có thể tương tác khác nhau

Tìm executable và giải quyết `cwd`/relative path phụ thuộc OS, runtime và API. Python lưu ý rằng hành vi tìm executable với `cwd`/`env` khác giữa POSIX và Windows. Để tránh nhập nhằng, dùng **absolute executable path đáng tin** và **absolute cwd** khi triển khai quan trọng.

### 10.4. Không lấy env var làm danh tính bảo mật

`USER`, `USERNAME` hoặc `HOME` trong environment là text, không tự đổi UID, Windows access token hay permission của child. App vẫn phải xử lý `Access denied` ở operation thật.

## 11. Timeout không đồng nghĩa mọi công việc đã dừng

Một child có thể treo, chờ I/O hoặc không phản hồi. Python hỗ trợ timeout:

~~~python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        timeout=1.0,
        check=True,
    )
except subprocess.TimeoutExpired:
    print("Child exceeded the timeout")
~~~

Với `subprocess.run`, Python sẽ cố **kill child process trực tiếp và đợi thu hồi nó** trước khi raise `TimeoutExpired`. Điều này **không bảo đảm** mọi process cháu của child cũng bị dừng.

### 11.1. Timeout không là deadline tuyệt đối cho toàn hệ thống

Thời gian tạo process, OS scheduling và chi phí cleanup có thể làm tổng thời gian dài hơn một số giây đặt trước. Không coi `timeout=1.0` là cam kết toàn bộ call luôn trở về đúng sau một giây.

### 11.2. Process tree cần quản lý riêng

~~~text
Parent
   |
   +-- Child A (timeout -> kill)
           |
           +-- Grandchild B (có thể tiếp tục)
~~~

POSIX process groups/sessions và Windows Job Objects là một số cơ chế để quản lý nhóm process; chúng cần thiết kế riêng, không tự có khi chỉ dùng `timeout`.

### 11.3. Cleanup trong child không được bảo đảm khi bị kill

Nếu child bị terminate cưỡng bức, handler/`finally` của child có thể không chạy. Parent/supervisor nên có cách nhận biết output dở dang, dọn file tạm và phục hồi khi ứng dụng có tác dụng phụ.

## 12. Popen, stdin và deadlock của pipe

`subprocess.Popen` cho phép kiểm soát child đang chạy. Khi redirect stdout/stderr sang pipes, không được **đợi child** mà bỏ mặc các pipe có nguy cơ đầy.

### 12.1. Anti-pattern chờ process mà không đọc output

~~~python
import subprocess

# KHÔNG dùng với process in nhiều output:
# proc = subprocess.Popen(
#     ["mytool"],
#     stdout=subprocess.PIPE,
#     stderr=subprocess.PIPE,
# )
# proc.wait()  # Có thể deadlock vì child bị block khi pipe đầy.
~~~

Nếu child block khi ghi vào stdout/stderr đã đầy, còn parent chỉ chờ exit, cả hai có thể bị kẹt.

### 12.2. Dùng communicate cho output vừa phải

~~~python
import subprocess
import sys

proc = subprocess.Popen(
    [
        sys.executable,
        "-c",
        "import sys; print('OUT'); print('ERR', file=sys.stderr)",
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

stdout, stderr = proc.communicate(input="")
print("stdout =", repr(stdout))
print("stderr =", repr(stderr))
print("returncode =", proc.returncode)
~~~

`communicate` xử lý các pipe để tránh mẫu deadlock cơ bản, nhưng có thể giữ **toàn bộ output trong bộ nhớ**. Đối với dữ liệu nhiều, cần streaming/file redirect và giới hạn tài nguyên.

### 12.3. Đừng đọc hết stdout trước stderr khi chúng có thể đầy

Hai pipe có buffer độc lập. Một vòng đọc blocking chỉ trên stdout có thể kẹt nếu child đang ghi stderr quá nhiều. Dùng `communicate`, đọc đồng thời hoặc redirect có kiểm soát.

### 12.4. Truyền dữ liệu dài qua stdin

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(sys.stdin.read().upper())",
    ],
    input="dữ liệu\n",
    text=True,
    encoding="utf-8",
    capture_output=True,
    check=True,
)
print(result.stdout)
~~~

`input` là nội dung stdin, **không phải argument**. Cách này phù hợp dữ liệu có newline hoặc binary/large payload khi tool hỗ trợ giao thức stdin. Vẫn cần kiểm soát encoding, kích thước và quyền của child.

## 13. Tìm executable: PATH, absolute path và shell builtins

Với tên `mytool`, launcher có thể tìm trong PATH theo quy tắc runtime/OS. Với absolute path, caller chỉ rõ file. **Không dùng shell không có nghĩa bỏ qua executable lookup.**

### 13.1. Builtin không phải executable độc lập

~~~text
cd
export
alias
set
dir
~~~

Nhiều tên trên là **shell builtins** hoặc lệnh phụ thuộc shell. Gọi `subprocess.run(["cd", "..."])` không đổi working directory của process cha như người mới tưởng.

- Muốn child có working directory cụ thể: dùng `cwd`/`WorkingDirectory`.
- Muốn child có biến môi trường: dùng `env` hoặc environment map.
- Muốn thao tác filesystem: dùng filesystem API thay vì gọi shell khi có thể.
- Nếu thật sự cần shell syntax: gọi shell rõ ràng và xem xét trust boundary.

### 13.2. Windows batch là ngoại lệ đáng chú ý

`.bat` và `.cmd` được CMD phân tích, không phải native PE executable như `.exe`. Trên Windows, Python có cảnh báo rằng batch file có thể được hệ điều hành đưa qua shell **ngay cả khi caller dùng shell=False** trong một số tình huống.

Nếu arguments đến từ nguồn không tin cậy, ưu tiên gọi executable/API trực tiếp. Nếu bắt buộc gọi batch, phải xét parser CMD, path tin cậy, quoting/escaping và test với OS/runtime thực. Không kết luận máy móc “argument list luôn loại bỏ mọi shell layer” trong trường hợp batch.

### 13.3. Windows lookup không giống mọi shell

CMD, PowerShell, `CreateProcess` và ShellExecute có các quy tắc tìm executable khác nhau; `PATHEXT` có thể quan trọng ở một số cơ chế, không tự áp cho tất cả API. Chạy được ở CMD chưa chứng minh thư viện `subprocess` sẽ resolve cùng binary.

### 13.4. Chống executable shadowing

~~~text
PATH=/home/user/bin:/usr/bin:/bin
requested command=mytool
~~~

Nếu directory đầu do bên không tin cậy ghi và parent có quyền cao, `mytool` có thể trỏ tới code ngoài ý muốn. Với automation nhạy cảm, chọn absolute executable path đáng tin, kiểm tra nguồn/version và giảm quyền của child.

### 13.5. Phân biệt các loại lỗi

`FileNotFoundError`, `PermissionError`, lỗi loader hoặc thư viện thiếu và exit code không 0 là những điều khác nhau. Không giải quyết mọi lỗi bằng cách thêm PATH hoặc mở shell Administrator.

## 14. Node.js: spawn nhận tên chương trình và args array

Node.js `child_process.spawn` nhận executable và mảng arguments:

~~~javascript
const { spawn } = require('node:child_process');

const child = spawn(
  process.execPath,
  [
    '-e',
    'console.log(JSON.stringify(process.argv.slice(1)))',
    'value with spaces',
    'a&b;c|d',
  ],
  {
    shell: false,
    stdio: ['ignore', 'pipe', 'pipe'],
  }
);

child.stdout.setEncoding('utf8');
child.stderr.setEncoding('utf8');

child.stdout.on('data', chunk => process.stdout.write(chunk));
child.stderr.on('data', chunk => process.stderr.write(chunk));

child.on('error', error => {
  console.error('Could not start child:', error.message);
});

child.on('close', (code, signal) => {
  console.log('Child closed. code=', code, 'signal=', signal);
});
~~~

`spawn` bất đồng bộ, trả `ChildProcess` object. `process.execPath` trỏ tới Node executable đang chạy.

### 14.1. Sự kiện error, exit và close

- `error`: có thể phát ra nếu không khởi chạy được child hoặc có lỗi thao tác process.
- `exit`: process kết thúc, nhưng các stdio streams có thể chưa đóng hết.
- `close`: xảy ra sau khi process kết thúc và các streams liên quan đã đóng.

`code=null` **không đồng nghĩa thành công**; nếu child bị signal hoặc không khởi chạy, cần xét `signal`/`error` và trạng thái tổng.

### 14.2. Không quote thêm cho mỗi đối số

~~~javascript
spawn('mytool', ['--input', 'report 2026.csv'], { shell: false });
~~~

`report 2026.csv` là **một** argument. Đừng thay bằng chuỗi literal có hai dấu nháy trừ khi tool cần dấu nháy như dữ liệu thật.

### 14.3. Windows .bat/.cmd trong Node.js

Batch files thường không được `execFile`/`spawn` với `shell:false` xử lý như native `.exe` trên Windows. Node.js có các cách gọi CMD cho nhu cầu này, nhưng thêm `shell:true` sẽ khiến một chuỗi đi qua CMD parser: **không làm vậy với input không tin cậy mà chưa có thiết kế bảo vệ rõ**. Ưu tiên executable thực hoặc API phù hợp.

## 15. Node.js: execFile khác exec và spawn thế nào?

Node.js cung cấp nhiều API:

| API | Input | Output/lifecycle | Đặc điểm |
| --- | --- | --- | --- |
| `spawn(file, args)` | Executable + args array | Streams, asynchronous | Tốt cho output dài khi xử lý backpressure |
| `execFile(file, args)` | Executable + args array | Callback/buffer | Không dùng shell theo mặc định |
| `exec(commandString)` | Một command string | Callback/buffer | **Có shell**, rủi ro command injection |
| `spawnSync` / `execFileSync` | Executable + args array | Đồng bộ | Block event loop |

### 15.1. execFile với argument list

~~~javascript
const { execFile } = require('node:child_process');

execFile(
  process.execPath,
  [
    '-e',
    'console.log(JSON.stringify(process.argv.slice(1)))',
    'a b',
    'x&y',
  ],
  { encoding: 'utf8', timeout: 5000 },
  (error, stdout, stderr) => {
    if (error) {
      console.error('Child error:', error.message);
      console.error('Exit code:', error.code);
      return;
    }
    console.log('stdout:', stdout);
    if (stderr) console.error('stderr:', stderr);
  }
);
~~~

Callback `error` có thể do child trả nonzero, timeout, lỗi khởi chạy hoặc vượt giới hạn. Đọc loại lỗi và mã thay vì mặc định “không có executable”.

### 15.2. exec yêu cầu shell diễn giải command string

~~~javascript
const { exec } = require('node:child_process');

// Một câu lệnh literal do lập trình viên toàn quyền kiểm soát:
exec('echo fixed-text', (error, stdout, stderr) => {
  // ...
});

// Anti-pattern với dữ liệu ngoài:
// exec('mytool --input ' + userInput);
~~~

`exec` không giống `execFile`: dấu `&`, `;`, pipe/redirect có thể được shell hiểu thành cú pháp. Đừng chuyển sang `exec` chỉ vì path có khoảng trắng.

### 15.3. maxBuffer và output lớn

`execFile`/`exec` có giới hạn buffer output (`maxBuffer`). Khi vượt, child có thể bị terminate và callback báo lỗi. Với output lớn, dùng `spawn` với streaming/backpressure, file hoặc parser incremental thay vì tăng buffer không kiểm soát.

### 15.4. Kế thừa stdio khác capture

~~~javascript
spawn(process.execPath, ['-e', 'console.log("child")'], {
  shell: false,
  stdio: 'inherit',
});
~~~

Trong trường hợp `stdio: 'inherit'`, child dùng standard streams của parent và app không thu riêng stdout/stderr qua callback như `execFile`.

## 16. Java: ProcessBuilder chuyển từng argument trong command list

Java `ProcessBuilder` nhận executable và các đối số bằng list:

~~~java
import java.io.IOException;

public class LaunchExample {
    public static void main(String[] args)
        throws IOException, InterruptedException {

        ProcessBuilder pb = new ProcessBuilder("java", "-version");
        pb.inheritIO();

        Process process = pb.start();
        int code = process.waitFor();
        System.out.println("Exit code: " + code);
    }
}
~~~

Tên `java` được tìm theo runtime/OS; nếu công cụ phải dùng JDK cụ thể, định danh executable đáng tin thay vì trông cậy PATH.

### 16.1. Các string là những argument riêng

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/path/to/mytool",
    "--input",
    "report 2026.csv",
    "--format",
    "json"
);
~~~

`"report 2026.csv"` là một phần tử, không cần thêm dấu nháy literal. `ProcessBuilder` không tự thực thi Bash/CMD syntax chỉ vì argument chứa dấu `|` hoặc `>`.

### 16.2. CWD và environment map

~~~java
import java.io.File;
import java.util.Map;

ProcessBuilder pb = new ProcessBuilder("mytool", "--mode", "summary");
pb.directory(new File("/example/workspace")); // Path minh họa.

Map<String, String> env = pb.environment();
env.put("TOOL_MODE", "summary");

// Kiểm tra executable, directory và policy trước khi pb.start().
~~~

`pb.environment()` là environment mapping cho process mới, không tự sửa environment của mọi ứng dụng trên máy. Khi chạy Windows, case-sensitivity và một số system entries có quy tắc riêng; đừng tự tạo nhiều key chỉ khác hoa/thường.

### 16.3. Tránh tự tách command string bằng split(" ")

`Runtime.exec(String)` trong Java không tự xử lý như Bash/CMD; phiên bản dùng String có tokenization riêng. Nếu có khoảng trắng/quotes, ưu tiên `ProcessBuilder` hoặc `Runtime.exec(String[])`. Gọi `"mytool --input 'a b'".split(" ")` làm mất argument boundaries.

### 16.4. Tránh deadlock khi đọc stdout/stderr

Khi child output đi qua pipes, `waitFor` mà không đọc có thể kẹt nếu pipe đầy. `pb.inheritIO()` dùng streams của parent, phù hợp demo; khi cần capture hãy xử lý đồng thời hoặc redirect có kiểm soát.

### 16.5. InterruptedException không tự dừng child

Nếu Java thread bị interrupt trong `waitFor`, ứng dụng phải quyết định có cancel/terminate process hay giữ chạy. Nếu cần restore interrupt status, làm theo chính sách threading; với process tree, cần cơ chế quản lý riêng.

## 17. Go: exec.Command và exec.CommandContext

Go `os/exec` cũng phân biệt executable và danh sách đối số:

~~~go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    cmd := exec.Command("go", "version")
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr

    if err := cmd.Run(); err != nil {
        fmt.Fprintln(os.Stderr, "run failed:", err)
        os.Exit(1)
    }
}
~~~

`go version` là ví dụ với giả thiết Go đã cài và executable được tìm đúng. `exec.Command` không tự gọi Bash để expand `*` hoặc `;`.

### 17.1. Deadline qua context

~~~go
// Đặt trong một function với imports context, time, fmt, os/exec.
ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
defer cancel()

cmd := exec.CommandContext(ctx, "mytool", "--mode", "summary")
err := cmd.Run()

if ctx.Err() == context.DeadlineExceeded {
    fmt.Println("deadline exceeded")
} else if err != nil {
    fmt.Println("command failed:", err)
}
~~~

`CommandContext` dùng cơ chế cancel theo API để kill child trực tiếp trong cấu hình mặc định khi context kết thúc, **không cam kết mọi grandchild dừng**. Nếu cần quản lý process tree, phải thiết kế riêng.

### 17.2. Lỗi start khác exit code

`cmd.Run()` trả `error` khi child không được khởi chạy hoặc trả nonzero. Với `*exec.ExitError` có thể đọc `ExitCode()`. Không cố cast mọi error thành exit code; lỗi tìm executable hoặc permission có thể xảy ra trước khi process tạo thành công.

### 17.3. Stdin, stdout, stderr

`cmd.Stdin`, `cmd.Stdout` và `cmd.Stderr` điều khiển luồng. `cmd.Output()` và `cmd.CombinedOutput()` hỗ trợ thu kết quả có kích thước vừa phải; `CombinedOutput` trộn hai luồng, không phù hợp khi caller cần tách dữ liệu stdout khỏi lỗi stderr. Với output lớn, dùng streaming/file và giới hạn tài nguyên.

### 17.4. CWD và environment của child

`cmd.Dir` chọn working directory, `cmd.Env` có thể chỉ rõ environment; `Env=nil` thường dùng environment parent theo cơ chế Go. Khi tùy chỉnh, tránh vừa vô tình bỏ biến cần thiết cho runtime vừa kế thừa quá nhiều secret vào child không tin cậy. Trên Windows, cần kiểm thử trường hợp environment names và các biến hệ thống có semantics riêng.

## 18. Bash: array giữ đúng ranh giới đối số

Bash có kiểu array, tránh nối command string:

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool'
input_file='report 2026.csv'
label='a&b;c|d'

args=(--input "$input_file" --label "$label" --format json)

"$tool" "${args[@]}"
~~~

`"${args[@]}"` mở rộng thành **mỗi phần tử là một argument riêng**; với Bash, nó giữ cả phần tử rỗng.

### 18.1. Vì sao một string không thay được một array?

~~~bash
args='--input "report 2026.csv" --format json'

# Anti-pattern:
# mytool $args
~~~

Dấu nháy được lưu trong text biến không tự biến thành **cú pháp quoting của shell** khi mở rộng `$args`. Nếu không quote, còn có word splitting và pathname expansion.

### 18.2. Positional arguments với "$@"

~~~bash
#!/usr/bin/env bash

# Wrapper chuyển từng argument nguyên vẹn khi executable đáng tin.
tool_path='/usr/local/bin/mytool'
"$tool_path" "$@"
~~~

`"$@"` giữ từng positional argument, kể cả empty string. `$*` hoặc `"$*"` có semantics khác; không thay tùy tiện.

### 18.3. Bash exec có thể thay shell process

~~~bash
# Trong script entrypoint, nếu cố ý thay process shell:
# exec /usr/local/bin/mytool --mode summary
~~~

Builtin `exec` thường **thay process image của shell** bằng command đích, thay vì tạo child rồi tiếp tục chạy code phía sau. Có thể hữu ích trong entrypoint container/supervisor nhưng không phù hợp nếu script còn cần log/cleanup sau command.

### 18.4. Globbing là cơ chế shell, không phải kernel argv

~~~bash
pattern='*.log'

# Một argument literal "*.log".
mytool --pattern "$pattern"

# Unquoted: Bash có thể mở rộng thành nhiều pathname.
# mytool --pattern $pattern
~~~

Khi một ứng dụng gọi process API list mà không qua shell, chuỗi `*.log` thường đến child như dữ liệu literal; công cụ đích quyết định có hỗ trợ wildcard hay không.

### 18.5. Command substitution là một bước shell riêng

~~~bash
# Chỉ làm khi muốn lấy text output của command làm argument:
name="$(printf 'sample')"
mytool --name "$name"
~~~

`$(...)` chạy một command trong shell; nó không phải cú pháp để bảo toàn đối số. Không đưa text chưa xác thực vào một biểu thức `eval` hay tạo command substitution động.

## 19. PowerShell: call operator và array splatting

Trong PowerShell, `&` là **call operator**, dùng để gọi executable hoặc command được xác định bởi một biểu thức:

~~~powershell
# Chạy pwsh khi executable có sẵn và đáng tin.
$exe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source
$arguments = @('--version')

& $exe @arguments
$code = $LASTEXITCODE

"Native child exit code: $code"
~~~

`@arguments` ở đây là **array splatting**; trong ngữ cảnh gọi native command, PowerShell xử lý các phần tử thành native arguments theo cơ chế của phiên bản.

### 19.1. Chuỗi path có khoảng trắng

~~~powershell
$exe = 'C:\Program Files\MyTool\mytool.exe'
$arguments = @('--input', 'report 2026.csv', '--format', 'json')

# Chỉ chạy khi executable đã được kiểm chứng và tồn tại.
# & $exe @arguments
~~~

PowerShell `& $exe` giúp phân biệt **đường dẫn executable** với phần các đối số. Không ghép tất cả thành một chuỗi `"$exe --input ..."` rồi đưa vào `Invoke-Expression`.

### 19.2. $LASTEXITCODE khác $?

~~~powershell
& $exe @arguments
$rc = $LASTEXITCODE
~~~

`$LASTEXITCODE` lưu mã kết thúc của native command phù hợp, nhưng có thể tiếp tục giữ **mã cũ** nếu command sau không cập nhật nó. `$?` là boolean trạng thái của lệnh/pipeline PowerShell gần nhất, không phải số nguyên exit code. Chụp `$LASTEXITCODE` ngay sau lời gọi.

### 19.3. Windows PowerShell 5.1 và PowerShell 7+ có khác biệt

Native argument passing trong Windows PowerShell 5.1 có các trường hợp giữ **empty argument** hoặc **embedded quote** khác PowerShell hiện đại. Trong PowerShell 7.3+, `$PSNativeCommandArgumentPassing` có thể quyết định chế độ như `Standard`, `Windows` hoặc `Legacy` khi runtime hỗ trợ.

- `Standard`: sử dụng mô hình native argument mới theo hệ phù hợp.
- `Windows`: trên Windows có thể dùng hành vi legacy cho một số mục tiêu như batch hoặc script-type được liệt kê bởi runtime.
- `Legacy`: tương thích hơn với quy tắc cũ, nhưng có những giới hạn về ranh giới đối số.

Đừng giả định một câu lệnh hoạt động giống nhau giữa PowerShell 5.1, 7.2 và 7.4. Với argument có dấu nháy, empty string và whitespace, **test trên phiên bản được deploy**.

### 19.4. Không dùng Start-Process -ArgumentList như bảo đảm list boundary

~~~powershell
# Ví dụ phổ biến nhưng cần xét kỹ cách argument string được tạo:
# Start-Process -FilePath $exe -ArgumentList @('--input','report 2026.csv')
~~~

`Start-Process -ArgumentList` **nhận mảng về mặt cú pháp**, nhưng ở nhiều phiên bản nó kết hợp các giá trị thành một command-line string cho process. Vì vậy không coi mỗi entry được bảo toàn tuyệt đối, đặc biệt với quotes/empty arguments. Khi cần làm việc ở tầng native argument chắc chắn hơn trên .NET hiện đại, dùng `ProcessStartInfo.ArgumentList`.

## 20. .NET ProcessStartInfo.ArgumentList: tách executable và từng argument

Trong .NET hiện đại (ví dụ PowerShell 7+ dựa trên .NET phù hợp), `ProcessStartInfo.ArgumentList` cho phép thêm từng argument riêng, sau đó runtime thực hiện encoding cần thiết để khởi chạy process.

~~~powershell
# PowerShell 7+ có API ArgumentList.
$exe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--version')

$process = [System.Diagnostics.Process]::Start($psi)
try {
    $process.WaitForExit()
    "Exit code: $($process.ExitCode)"
}
finally {
    $process.Dispose()
}
~~~

`FileName` là executable được chỉ định, `ArgumentList` chứa từng đối số. Vì `UseShellExecute=false`, nó dùng cơ chế start process trực tiếp theo runtime; **không cần một CMD/Powershell parser trung gian** cho bản thân argument list.

### 20.1. Không dùng song song Arguments và ArgumentList

`ProcessStartInfo.Arguments` là một chuỗi command-line được gán theo cú pháp của runtime; `ArgumentList` là collection từng phần tử. Không mix hai cơ chế khi API/runtime quy định chúng loại trừ nhau. Chọn một cách và test.

### 20.2. Windows PowerShell 5.1 cần chiến lược khác

Windows PowerShell 5.1 dựa trên .NET Framework, không có cùng API `ProcessStartInfo.ArgumentList` như .NET hiện đại. Nếu cần chạy native program với dữ liệu phức tạp, cân nhắc dùng PowerShell hiện đại hoặc launcher có library encoding được kiểm thử thay vì tự triển khai quoting một cách sơ sài.

### 20.3. UseShellExecute và shell không hoàn toàn cùng nghĩa giữa framework

`ProcessStartInfo.UseShellExecute` chọn cách khởi chạy theo framework/OS. `true` có thể nhờ OS shell association để mở file/URL hoặc áp dụng hành vi khác; `false` phù hợp hơn khi cần start một executable cùng arguments/streams cụ thể. Không đồng nhất `UseShellExecute=true` với việc mọi platform đều mở Bash hoặc CMD theo cách giống nhau.

### 20.4. Streams và WaitForExit

Nếu bật `RedirectStandardOutput` và `RedirectStandardError`, phải đọc cả hai streams không gây deadlock trước/đồng thời với `WaitForExit`. Ví dụ trên không redirect nên dùng một cách đơn giản; code production cần thiết kế capture/log/timeout và cleanup rõ.

## 21. Windows: quoting đúng tầng và khi nào phải gọi CMD

Windows có thể có những tầng xử lý:

~~~text
Ứng dụng launcher
      |
      +-- Direct CreateProcess -> command line -> parser của executable
      |
      +-- cmd.exe /c -> CMD grammar -> executable/batch -> parser tiếp theo
      |
      +-- powershell.exe/pwsh -Command -> PowerShell grammar -> command đích
~~~

Chúng **không có cùng hệ thống escape**.

### 21.1. Một argument dữ liệu có dấu &

~~~text
argument = "a&b"
~~~

Khi được truyền trực tiếp tới một executable thông qua API list, `&` là dữ liệu. Trong `cmd /c mytool a&b`, `&` có thể là command separator, tạo hành vi khác. Chỉ đặt trong quote chưa chắc bảo vệ mọi trường hợp khi có variable expansion/reparse phức tạp.

### 21.2. Có nên tự gọi cmd.exe?

Nếu cần **CMD builtin**, batch script được tin cậy hoặc pipeline/redirection theo CMD, có thể cần interpreter tường minh. Nếu chỉ gọi native `mytool.exe`, nên chọn trực tiếp API process launch.

~~~python
# Native executable:
subprocess.run([r"C:\Tools\mytool.exe", "--name", "a&b"], check=True)

# Chỉ minh họa interpreter CMD; không ghép input ngoài thành string:
# subprocess.run(["cmd.exe", "/d", "/c", "echo fixed-text"], check=True)
~~~

### 21.3. Windows paths không nên được escape như Bash

`C:\Program Files\MyTool\mytool.exe` là một pathname Windows; `\` thông thường không phải escape character của CMD giống Bash. Trong ngôn ngữ Python, dùng raw string hoặc escape dấu `\` đúng cú pháp **Python source**; đó là một tầng khác với quoting của CMD hoặc Microsoft CRT.

### 21.4. Gọi PowerShell từ ứng dụng cũng có parser riêng

`pwsh -Command` yêu cầu PowerShell phân tích phần command text theo ngôn ngữ của nó. `pwsh -File script.ps1 args...` truyền script path và parameters theo cơ chế PowerShell entry point; dùng cơ chế nào phụ thuộc mục tiêu. Với dữ liệu không tin cậy, tránh nhúng input vào một command code string ở `-Command`; dùng file script có param binding hoặc một native executable/API rõ.

### 21.5. Batch được gọi từ app không có tính chất của native binary

Một `.bat` có thể đi qua CMD theo cơ chế OS/runtime, còn exit status, argument expansion, quoting và biến `%...%` chịu tác động của parser CMD. Không dùng quy tắc `argv` POSIX để suy tất cả trường hợp Windows batch, đặc biệt khi arguments chứa `%`, `!`, `^` và `&`.

## 22. Arguments, environment, cwd và danh tính là các kênh độc lập

Khi một application tạo child, nó có thể điều khiển nhiều khía cạnh:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Executable | `/usr/bin/mytool` | Binary/script nào được chạy |
| Arguments | `["--mode", "summary"]` | Dữ liệu/flags gửi đến CLI parser |
| Environment | `TOOL_MODE=summary` | Biến process mới có thể đọc |
| Working directory | `/workspace` | Base cho nhiều relative paths |
| Standard input | Dữ liệu từ pipe/file | Luồng đi vào child |
| stdout/stderr | Pipe/file/terminal | Dữ liệu/diagnostics của child |
| Identity/privileges | UID/GID hoặc Windows token | Quyền OS hiệu lực của process |
| Lifecycle | PID, timeout, signal/termination | Khi nào kết thúc và cách thu hồi |

### 22.1. Truyền env không đồng nghĩa truyền một đối số

~~~python
import os
import subprocess

env = os.environ.copy()
env["TOOL_MODE"] = "summary"

# Không truyền --mode, nhưng child có thể đọc TOOL_MODE nếu nó hỗ trợ.
# subprocess.run(["mytool"], env=env, check=True)
~~~

Tool chỉ áp dụng biến nếu nó **được thiết kế để đọc đúng tên**. Không mọi app tự dùng một biến tên TOOL_MODE.

### 22.2. CWD không tự biến thành tham số đường dẫn

Một lời gọi `cwd="/work"` với `--input "./a.txt"` khiến chương trình đích có thể giải quyết relative path theo `/work`, nhưng **giá trị argument vẫn là `./a.txt`**, không tự thành absolute path. Chỉ có tool/parser/OS file operations mới quyết định đường dẫn thực theo context.

### 22.3. Không giả định child luôn nhận toàn bộ environment

Một launcher có thể cấp env map custom, giảm secret hoặc thay PATH. Do vậy cùng argument list ở terminal và CI có thể cho kết quả khác vì **môi trường chạy** khác.

### 22.4. Process identity không đổi vì USER/USERNAME

Truyền `env={"USER":"root"}` không khiến child trở thành root. Linux UID/GID/groups và Windows token được thiết lập bởi cơ chế tạo process, account/service manager và chính sách OS. Một process có thể nhận đúng đối số nhưng vẫn bị `Permission denied` khi mở file.

### 22.5. Cấu hình output directory phải xét quyền thật

Một argument `--output /protected/data.json` chỉ đưa path đến chương trình, không tự cấp quyền ghi. Thao tác thật cần validate path, ownership/ACL, symlink/reparse points, sandbox, đồng thời xử lý race/IO errors.

## 23. Luồng dữ liệu, mã thoát và kết quả của child

Một chương trình con có thể **in ra nội dung hợp lệ nhưng trả mã lỗi**, hoặc **không in gì mà vẫn trả 0**. Bên gọi phải hiểu giao thức của tool.

~~~text
application parent
   |
   +--> spawn executable with args
   |
   +--> write to child stdin (optional)
   |
   +<-- read stdout (data stream)
   +<-- read stderr (diagnostic stream)
   |
   +<-- process exit status / termination reason
   |
   +--> validate result and apply business policy
~~~

### 23.1. stdout và stderr không tự chứa exit code

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print('READY'); sys.exit(9)"],
    capture_output=True,
    text=True,
    check=False,
)

print("Output:", result.stdout.strip())
print("Exit:", result.returncode)
~~~

`READY` là text; `9` mới là status. Nếu ứng dụng chỉ kiểm tra substring `READY` mà bỏ qua `returncode`, nó có thể đánh dấu thành công sai.

### 23.2. Kiểm tra mã của từng giai đoạn

Nếu app khởi chạy child A để lấy data, rồi child B để parse, các lệnh này có **hai exit codes riêng**. Khi chạy qua shell pipeline `A | B`, shell có thể có chính sách riêng về status cuối. Không mặc định một pipeline string sẽ tự báo mọi lỗi của A và B.

### 23.3. Capture stdout không thay thế kiểm tra dữ liệu

Child trả 0 nhưng JSON in ra sai schema: ứng dụng vẫn phải báo lỗi parse/validation. Child trả nonzero và stdout chứa phần data: ứng dụng phải quyết định có bỏ data, retry hoặc lưu diagnostic theo hợp đồng.

### 23.4. Mã thoát theo OS/runtime

POSIX process bị signal kết thúc có thể được wrapper Python hiển thị như mã âm; trên Windows các exit codes có thể mang giá trị 32-bit được công cụ hiển thị signed/unsigned khác nhau. **Không tự suy ý nghĩa từ một số đơn độc** ngoài hợp đồng công cụ và OS.

### 23.5. Timeout còn phải xét orphan process và output dở dang

Một timeout handler nên ghi nhận process có dừng thật không, còn grandchild không, file tạm có cần cleanup không. Với workflow quan trọng, cần một cơ chế supervisor/recovery, không chỉ thêm `timeout=5`.

## 24. Bảo mật khi khởi chạy chương trình bằng đối số

Argument list là lựa chọn cơ bản tốt cho executable trực tiếp, nhưng còn nhiều ranh giới tin cậy.

### 24.1. Không để người dùng chọn arbitrary executable

~~~python
# Anti-pattern nếu user_input_program đến từ một HTTP request:
# subprocess.run([user_input_program, "--check"], check=True)
~~~

Dù `shell=False`, một attacker được chọn executable vẫn có thể yêu cầu chạy chương trình nguy hiểm nếu process có quyền. **Allowlist executable** hoặc map operation đã được duyệt tới executable path/arguments cố định.

### 24.2. Option injection không cần shell

Một tool nhận positional argument có giá trị `--delete` có thể tự hiểu nó là flag. Không dùng trực tiếp tên tệp từ người dùng để quyết định CLI flags. Xem tool có hỗ trợ `--` và kiểm tra mode/operation:

~~~python
# Chỉ đúng nếu mytool hỗ trợ "--" kết thúc options.
args = ["mytool", "--mode", "summary", "--", user_filename]
~~~

Nếu tool không hỗ trợ `--`, cần hợp đồng truyền filename theo cơ chế khác hoặc validate input phù hợp.

### 24.3. Arguments có thể lộ trong process listing và logs

Một process argument như `--password secret` có thể bị ghi vào shell history, process diagnostic, telemetry, crash report hoặc CI log theo policy. **Argument list không biến secret thành bí mật**.

Ưu tiên kênh secret của tool được phê duyệt: credential store, file descriptor/stdin phù hợp, token injection có scope, workload identity. Environment cũng có rủi ro child inheritance và debug; không khẳng định đó là kho secret an toàn tuyệt đối.

### 24.4. Không dùng shell để “dễ nối thêm một option”

~~~python
# Anti-pattern: nối option từ người dùng vào một câu lệnh:
# subprocess.run("mytool " + user_options, shell=True)
~~~

Tốt hơn là parse options vào **dữ liệu có schema**, chỉ cho phép một tập key/value được duyệt rồi tạo list theo contract.

### 24.5. PATH và executable trust

Nếu `PATH` chứa directory writable bởi bên khác, executable có thể bị thay trước khi app khởi chạy. Với chương trình quyền cao, dùng absolute path đáng tin, kiểm tra nguồn/phân quyền, kiểm soát working directory và tránh auto-discovery plugin không tin cậy.

### 24.6. Resource exhaustion và hung child

Một child có thể in output vô hạn, tạo nhiều grandchild, dùng quá nhiều CPU/RAM hoặc không kết thúc. Đặt time/memory/output limits phù hợp, quản lý process group/job và giảm quyền. Một API argument list **không phải sandbox**.

### 24.7. Logging có redaction

Trong log chẩn đoán, có thể ghi:

~~~text
program: approved-tool
argument_count: 4
option_names: [--input, --format]
cwd: project-workspace
duration: ...
exit_status: 0
secret_values: [REDACTED]
~~~

Đây là template, không phải output có thật. Hãy không log raw argv nếu có token, customer path, PII hoặc thông tin mật. Nếu cần correlation, dùng run ID/audit ID với retention và access control.

## 25. Lab: quan sát chính xác argument list ở child

Chạy một chương trình **chỉ in những đối số nó nhận được** là cách tốt để kiểm tra caller có giữ ranh giới argument không. Lab không sửa quyền, xóa file hay dùng network.

Lưu `inspect_argv.py` trong thư mục lab riêng:

~~~python
#!/usr/bin/env python3
import json
import sys

received = sys.argv[1:]
print(json.dumps({
    "argument_count": len(received),
    "arguments": received,
}, ensure_ascii=True))
~~~

Dùng JSON thay vì echo text để phân biệt chuỗi có khoảng trắng, newline, dấu nháy và chuỗi rỗng:

~~~json
{
  "argument_count": 3,
  "arguments": ["alpha beta", "", "a&b"]
}
~~~

### 25.1. Test từ Python với cùng interpreter

Lưu `try_args.py` trong cùng thư mục:

~~~python
import subprocess
import sys
from pathlib import Path

inspector = Path(__file__).with_name("inspect_argv.py")
values = [
    "alpha beta",
    "",
    'literal "quotes"',
    "a&b;c|d",
    "-starts-with-dash",
    "dòng 1\ndòng 2",
    "tiếng Việt",
]

result = subprocess.run(
    [sys.executable, str(inspector), *values],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
)

print(result.stdout)
~~~

**Kỳ vọng:** child nhận 7 arguments; chuỗi rỗng không biến mất; dấu `&`, `;` và `|` không tạo thêm lệnh; newline nằm **trong một argument**.

### 25.2. Test từ Bash với array

~~~bash
# Chỉ chạy trong thư mục lab nếu python3 có sẵn.
args=('alpha beta' '' 'a&b;c|d' '-starts-with-dash')
python3 ./inspect_argv.py "${args[@]}"
~~~

Kỳ vọng đúng 4 arguments. Không thay Bash array bằng một string chứa nhiều dấu nháy rồi mở rộng không quote.

### 25.3. Test từ PowerShell với array

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$arguments = @(
    '.\inspect_argv.py',
    'alpha beta',
    '',
    'a&b;c|d'
)

& $python @arguments
$rc = $LASTEXITCODE
"Exit code: $rc"
~~~

Trên Windows PowerShell 5.1, argument rỗng có thể được xử lý khác PowerShell hiện đại. **Hãy quan sát output ở runtime đang dùng** thay vì giả định mọi phiên bản cho kết quả giống nhau.

### 25.4. .NET ProcessStartInfo.ArgumentList

Nếu dùng PowerShell 7+ và .NET hỗ trợ `ArgumentList`:

~~~powershell
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $python
$psi.UseShellExecute = $false

$psi.ArgumentList.Add('.\inspect_argv.py')
$psi.ArgumentList.Add('alpha beta')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('a&b;c|d')

$child = [Diagnostics.Process]::Start($psi)
try {
    $child.WaitForExit()
    "Exit code: $($child.ExitCode)"
}
finally {
    $child.Dispose()
}
~~~

Khi cần capture output của child, phải redirect stream và đọc đúng cách; ví dụ chỉ kiểm tra arguments và mã thoát.

### 25.5. Test literal có ký tự shell-like

~~~python
import subprocess
import sys

value = "literal; echo SHOULD_NOT_RUN"
subprocess.run(
    [sys.executable, "inspect_argv.py", value],
    check=True,
)
~~~

Kỳ vọng inspector in **một argument**; `echo SHOULD_NOT_RUN` là text, không được shell chạy.

### 25.6. Ma trận xác minh

| Điều cần kiểm tra | Bằng chứng |
| --- | --- |
| Số lượng arguments | `argument_count` |
| Ranh giới và thứ tự | So sánh từng array element |
| Empty string được giữ | Có phần tử `""` |
| Dấu cách không bị tách | `"alpha beta"` vẫn là một element |
| Ký tự đặc biệt là dữ liệu | `&`, `;`, `|` còn trong string |
| Unicode/newline đúng | Decode JSON, so sánh ký tự logic |
| Exit code đúng | Capture status riêng |
| Không lộ secret | Chỉ dùng dữ liệu lab giả |

### 25.7. Giới hạn của phép thử

Inspector chứng minh **Python runtime trên OS cụ thể** nhận đúng argument list. Nó không bảo đảm một ứng dụng khác có cùng parser, binary khác đáng tin, hoặc input đã được validate theo nghiệp vụ.

## 26. Python wrapper hoàn chỉnh: xác minh kết quả child

Đây là một ứng dụng Python **chỉ khởi chạy chương trình `inspect_argv.py` của lab**, không gọi shell, không thay file hay gửi network. Nó kết hợp executable path, argument list, cwd, output capture, timeout, status và validation.

Lưu `verify_launch.py` cạnh `inspect_argv.py`:

~~~python
#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path


def verify_arguments(expected: list[str]) -> dict:
    # Python 3.9+ cho kiểu chú thích list[str].
    if not isinstance(expected, list):
        raise TypeError("expected must be a list")
    if not all(isinstance(x, str) for x in expected):
        raise TypeError("arguments must be strings")

    inspector = Path(__file__).with_name("inspect_argv.py").resolve(
        strict=True
    )
    python_exe = Path(sys.executable).resolve(strict=True)
    cmd = [str(python_exe), str(inspector), *expected]

    try:
        result = subprocess.run(
            cmd,
            cwd=str(inspector.parent),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="strict",
            check=False,
            timeout=5,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("inspector timeout") from exc
    except OSError as exc:
        raise RuntimeError("inspector launch failed") from exc

    if result.returncode != 0:
        raise RuntimeError(
            f"inspector returned {result.returncode}"
        )

    try:
        received = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("invalid JSON from inspector") from exc

    if not isinstance(received, dict):
        raise RuntimeError("expected JSON object")

    values = received.get("arguments")
    count = received.get("argument_count")

    if not isinstance(values, list) or values != expected:
        raise RuntimeError("argument content/boundary mismatch")
    if type(count) is not int or count != len(expected):
        raise RuntimeError("argument count mismatch")

    return received


def main() -> int:
    demo_args = [
        "a b",
        "",
        "a&b;c|d",
        'literal "quote"',
        "dòng 1\ndòng 2",
    ]
    record = verify_arguments(demo_args)
    print(json.dumps(record, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 26.1. Vì sao executable path và inspector path là absolute?

`Path(...).resolve(strict=True)` giúp tạo path rõ ràng và xác nhận file có mặt tại thời điểm tra cứu, giảm lỗi working directory và PATH. **Nó không chứng minh file đáng tin**: nếu file lab thuộc về attacker hoặc có thể bị thay giữa lookup và start, phải áp dụng cơ chế trust, ownership/ACL và chống race theo OS.

### 26.2. Không có shell parser ở giữa

`cmd` là list, `subprocess.run` mặc định `shell=False`. Chuỗi chứa `;` không tự trở thành shell command. Nếu child nhận sai nội dung, wrapper phát hiện bằng phép so sánh JSON với `expected`.

### 26.3. stdout là giao thức, không phải thông báo trang trí

Wrapper parse JSON rồi xác minh object, count, array và từng string. Nó không coi chữ `READY` hoặc `OK` là bằng chứng. stderr chỉ phục vụ diagnostics; code production cần lọc thông tin nhạy cảm và giới hạn output.

### 26.4. Các giới hạn khi triển khai production

- `sys.executable` là interpreter của app hiện tại; ứng dụng thật có thể cần binary được pin version và nguồn tin cậy.
- Capture cả stdout/stderr có thể tốn RAM nếu child in dữ liệu lớn.
- `timeout` xử lý child trực tiếp, không tự dừng mọi descendant.
- Không có sandbox, quotas, process-tree supervisor hay chính sách secret riêng trong lab.
- Inspector chỉ chứng minh Python argv, không kiểm tra parser của tool khác.
- File có thể thay đổi giữa bước `resolve` và khởi chạy nếu thư mục không đáng tin.

### 26.5. Đọc kết quả thành công hay thất bại

Nếu script thành công, Python child nhận đúng ranh giới các giá trị có khoảng trắng, rỗng, dấu nháy, ký tự đặc biệt và newline. Nếu thất bại, cần tách **lỗi khởi chạy**, **timeout**, **nonzero exit**, **JSON không hợp lệ** và **argument mismatch** để sửa đúng nguyên nhân.

## 27. Tình huống thực tế: cùng dữ liệu nhưng lời gọi khác nhau

### 27.1. Tình huống A — Đường dẫn có khoảng trắng

Một ứng dụng cố gọi tool theo cách:

~~~python
# Không đúng nếu tool_path chứa khoảng trắng và có shell/parser khác:
command = tool_path + " --input " + input_path
~~~

Nếu `tool_path = "C:\\Program Files\\MyTool\\mytool.exe"` và `input_path = "Q1 Report.csv"`, câu lệnh có thể bị tách sai hoặc resolve executable khác.

**Thiết kế:** xác minh executable path rồi truyền `[tool_path, "--input", input_path]` tới API process launch. Test với path chứa khoảng trắng và argument inspector. Không tự chèn quotes vào value của list.

### 27.2. Tình huống B — User đặt tên file bắt đầu bằng dấu trừ

Một tool nhận positional input path `-draft.txt`. Argument list giữ đúng `-draft.txt`, nhưng parser của tool có thể hiểu đó là option.

**Thiết kế:** xác nhận tool hỗ trợ terminator `--` trước positional input hoặc dùng giao thức file path rõ ràng khác, rồi validate resource. Đây là **option injection**, không nhất thiết là shell injection.

### 27.3. Tình huống C — Node.js exec được thay bằng execFile

Ứng dụng dùng `exec('mytool --name ' + userInput)` để chạy công cụ và một input chứa `&` gây hiểu như command separator trong shell.

**Thiết kế:** dùng `execFile('mytool', ['--name', userInput], ...)` nếu đây là native executable và parser hỗ trợ, hoặc `spawn` để stream output lớn. Không chỉ thêm dấu quote thủ công vào một command string.

### 27.4. Tình huống D — Windows PowerShell 5.1 mất empty argument

Một script gọi native tool với một phần tử `''`, nhưng tool nhận thiếu một argument ở Windows PowerShell cũ. Cùng script trên PowerShell 7.4 có thể cho kết quả khác.

**Thiết kế:** dùng `inspect_argv.py` kiểm tra runtime/version thực, tránh tự phỏng đoán. Nếu cần giữ ranh giới chính xác trong .NET hiện đại, `ProcessStartInfo.ArgumentList` là một lựa chọn; với .NET Framework cũ phải kiểm tra giải pháp quoting tương thích.

### 27.5. Tình huống E — CI chạy khác máy cá nhân

Một app gọi `"mytool"` theo PATH. Trong terminal developer, PATH trỏ tới version 2, còn CI runner trỏ tới version 1; CLI flags đã đổi giữa hai phiên bản.

**Thiết kế:** pin version, chỉ định executable path/trusted installation, log **version và command identity** không nhạy cảm, không trông chờ PATH của shell profile người dùng được nạp trong CI. Giải quyết code nonzero và parser mismatch theo tool version thực.

### 27.6. Tình huống F — Child không dừng sau timeout

Ứng dụng parent đặt timeout 5 giây cho một tool. Tool tạo tiến trình cháu ghi dữ liệu, parent kill tool nhưng tiến trình cháu tiếp tục chạy và giữ file lock.

**Thiết kế:** coi lifecycle process **tree/group** là yêu cầu riêng. Dùng supervisor/process group/Job Object theo OS, cleanup và xác minh không còn công việc ngoài ý muốn. Không nghĩ `timeout=5` tự bảo đảm transactional rollback.

### 27.7. Tình huống G — Công cụ in dữ liệu nhưng vẫn báo lỗi

Một chương trình xuất JSON một phần ra stdout và trả mã 4 vì thất bại ở bước cuối. Caller chỉ parse JSON mà không kiểm tra returncode, dẫn tới ghi báo cáo sai.

**Thiết kế:** chụp stdout/stderr/status riêng; chỉ parse hoặc sử dụng dữ liệu theo hợp đồng của tool. Có thể cần discard output trên error, xác minh checksum, và thông báo exception/mã rõ cho caller.

### 27.8. Tình huống H — Script Bash nhận nhiều argument sai

Một wrapper lưu `args='--input "a b"'` rồi gọi `mytool $args`. Bash thực hiện word splitting, còn dấu nháy **bên trong biến** không được dùng như quotes syntactic ban đầu.

**Thiết kế:** dùng array:

~~~bash
args=(--input "a b")
mytool "${args[@]}"
~~~

Từng phần tử đến tool nguyên vẹn, không cần `eval`.

## 28. Quy trình chẩn đoán khi chương trình con chạy sai

Khi một launcher “truyền đúng input mà tool không nhận”, làm theo thứ tự:

1. **Xác định binary/script đích:** file nào thực sự được OS chạy, version nào?
2. **Xác định process API:** Python subprocess, Node spawn/execFile, Java ProcessBuilder, Go exec.Command hay shell string?
3. **Xác định shell có tham gia không:** `shell=True`, `exec`, `cmd /c`, `pwsh -Command`, batch hoặc shell association?
4. **Ghi ranh giới argument dự kiến:** executable riêng, index và text của từng element.
5. **Kiểm thử với inspector** và dữ liệu lab không nhạy cảm; so sánh count/order/empty/Unicode/quotes.
6. **Kiểm tra parser CLI của tool:** `--key value` hay `--key=value`, có `--`, duplicate flags, option injection?
7. **Kiểm tra executable lookup:** PATH, absolute path, runtime, quyền thực thi và binary trust.
8. **Kiểm tra working directory:** relative input/config/output paths giải quyết ở đâu?
9. **Kiểm tra environment của child:** không chỉ biến shell cha; biến nào được kế thừa/lọc?
10. **Kiểm tra identity/permissions:** child có UID/GID/token đủ để đọc/ghi resource không?
11. **Kiểm tra stdin:** tool có thực sự đọc stdin hay đòi filename/flag?
12. **Kiểm tra stdout/stderr riêng**, xem có pipeline hoặc redirect đã thay dữ liệu?
13. **Kiểm tra exit status:** 0, nonzero, signal, launch error hay timeout?
14. **Kiểm tra stream deadlock/size:** child có block khi pipe đầy hoặc vượt maxBuffer?
15. **Kiểm tra process tree:** child/grandchildren có dừng sau timeout/cancel?
16. **Kiểm tra encoding:** locale UTF-8, Windows Unicode, newline và bytes/binary data.
17. **Kiểm tra giới hạn hệ thống:** ARG_MAX, Windows command line, quyền/resource quota.
18. **Ghi lại nguyên nhân và cách tái hiện**, không lưu raw secret argv/environment.
19. **Chọn thay đổi ít nhất cần thiết:** sửa API/list, schema, executable path hoặc runtime; không chuyển sang shell chỉ để “làm chạy được”.
20. **Kiểm thử lại cả trường hợp thành công và lỗi**, gồm input có khoảng trắng, rỗng, dấu nháy, ký tự đặc biệt và timeout.

### 28.1. Các thông tin chẩn đoán có ích

~~~text
launcher_language: Python
launcher_runtime: version in approved environment
target_program: trusted path or identifier
target_version: checked and recorded
args_count: 4
args_shapes: [option, path, option, enum]
shell_used: false
working_directory: approved workspace
stdout_bytes: 128
stderr_bytes: 0
exit_code: 0
duration_ms: observed value
sensitive_values: omitted
~~~

Đây là **khuôn mẫu log**, không phải output thực tế. Những số liệu runtime phải thu thập từ lần chạy thật; không tự bịa giá trị khi điều tra.

### 28.2. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách tiếp cận |
| --- | --- | --- |
| Tool nhận nhiều args hơn dự kiến | Command string bị splitting | Dùng list và inspector |
| Path chứa dấu cách không mở được | Đã truyền nhiều phần tử hoặc quote literal sai | Kiểm tra argv và path thật |
| Chuỗi rỗng biến mất | Native argument passing/runtime khác version | Test PowerShell/.NET/Windows |
| Dấu `&` gây chạy lệnh khác | Có shell/CMD parser tham gia | Truyền trực tiếp executable và list |
| `--input` bị báo thiếu value | Flag/value ghép sai phần tử | Xem parser contract và argument count |
| Tên file bắt đầu `-` bị hiểu là flag | Option injection ở tool đích | Dùng `--` nếu tool hỗ trợ |
| `FileNotFoundError` | Executable/path/working directory sai | Dùng absolute trusted path |
| `PermissionError` | OS không cho thực thi/mở resource | Xác định identity, ACL và operation |
| Child trả 7 dù stdout có READY | Status khác text | Kiểm tra returncode và output riêng |
| Stderr có text nhưng code 0 | Tool dùng stderr cho warning/progress | Đọc contract |
| Đợi mãi khi đọc stdout | stderr pipe có thể đã đầy | `communicate`/async stream |
| Process bị kill nhưng file vẫn bị giữ | Grandchild còn chạy | Quản lý process tree |
| Output tiếng Việt hỏng | Encoding/locale/runtime mismatch | Test bytes và decoding |
| CI chạy tool khác local | PATH/version/launcher khác | Pin executable và log version |
| CMD batch chạy khác .exe | Batch đi qua CMD grammar | Kiểm soát parser/quoting |
| Node exec gặp injection | Command string chạy qua shell | `execFile`/`spawn` với args |
| Java waitFor bị treo | Child pipe đầy | Inherit/redirect/read streams |
| Go Run trả error không có ExitCode | Không start được child | Phân biệt ExitError và lỗi OS |
| Tool không thấy env mới | Chỉnh sai process/launcher | Kiểm tra env child lúc tạo |
| Exit code 0 nhưng output thiếu | Chưa kiểm tra nghiệp vụ | Validate file/schema/checksum |

### 28.3. Khi nào không nên gọi executable?

Nếu yêu cầu là thao tác đơn giản như tạo directory, đọc JSON, đổi tên file hoặc tính toán trong process, đôi khi **thư viện API trực tiếp** dễ kiểm thử và an toàn hơn spawn một công cụ shell. Không mở process mới chỉ vì đó là thao tác có thể gõ từ terminal. Cân nhắc performance, portability, error handling và việc truyền dữ liệu.

## 29. Bài tập tình huống và đáp án

Các câu hỏi dưới đây hướng tới **ranh giới argument**, không yêu cầu thực thi code nguy hiểm hay sửa hệ thống. Giả định tool là native executable được phép dùng, trừ khi câu hỏi nói khác.

### Bài tập A — Một argument hay hai arguments?

~~~python
a = ["mytool", "--name", "Nguyễn An"]
b = ["mytool", "--name Nguyễn An"]
~~~

**Hỏi:** Tool nhận sau executable bao nhiêu argument ở mỗi trường hợp?

**Đáp án:** `a`: 2; `b`: 1. Một string có dấu cách vẫn là một phần tử khi launcher giữ ranh giới list.

### Bài tập B — Quote trong list

~~~python
a = ["mytool", "--input", "Q1 Report.csv"]
b = ["mytool", "--input", '"Q1 Report.csv"']
~~~

**Hỏi:** Hai value có giống nhau không?

**Đáp án:** Không. `b` chứa hai dấu nháy literal; nếu tool xử lý path theo nguyên văn, nó có thể tìm sai tên.

### Bài tập C — Empty khác omitted

~~~text
["--label", ""]
["--label"]
[]
~~~

**Đáp án:** Lần lượt: option với empty string; option thiếu value (nếu parser cần value); và không cấp option. Đây là ba hợp đồng khác nhau.

### Bài tập D — Shell injection từ dấu chấm phẩy

Một input là `"alpha; echo EXTRA"` và được gửi dưới dạng phần tử string tới Python `subprocess.run(["mytool", "--name", value], shell=False)`.

**Đáp án:** Trường hợp gọi native executable trực tiếp, dấu `;` là dữ liệu gửi cho tool, không tự tạo lệnh `echo`. Nhưng tool vẫn có thể có parser/operation nguy hiểm riêng.

### Bài tập E — POSIX argv và Windows CreateProcess

**Hỏi:** Có thể coi Windows `CreateProcessW` nhận đúng một `argv[]` ở ranh giới kernel như POSIX `execve` không?

**Đáp án:** Không. Windows nhận command-line string; runtime ứng dụng đích có thể parse ra argv theo quy tắc của nó.

### Bài tập F — NUL trong đối số

**Hỏi:** Có thể truyền bytes tùy ý chứa `\0` vào một argument POSIX không?

**Đáp án:** Không. NUL kết thúc chuỗi argument; dùng stdin/file/IPC cho dữ liệu nhị phân.

### Bài tập G — Filename bắt đầu bằng dấu gạch ngang

User gửi `-report.txt` dưới dạng positional filename, nhưng tool báo unknown option.

**Đáp án:** Cần hợp đồng CLI: dùng `--` nếu được hỗ trợ, hoặc truyền filename qua option/path API khác. Đây là **option injection**, argument list không tự giải quyết.

### Bài tập H — Python check=True

~~~python
subprocess.run(["mytool", "--check"], check=True)
~~~

**Hỏi:** Khi tool trả mã 5, Python có trả bình thường một CompletedProcess không?

**Đáp án:** Với `check=True`, Python raise `CalledProcessError`; exception mang `returncode=5`. Nếu tool không start được, có thể là một `OSError` khác.

### Bài tập I — stdout và exit code

Tool in `SUCCESS` ra stdout nhưng trả code `9`.

**Đáp án:** Caller không nên tự kết luận thành công từ stdout. Cần xem contract về exit code và validate output.

### Bài tập J — Python interpreter path

**Hỏi:** Vì sao trong lab nên dùng `sys.executable` thay cho `"python"`?

**Đáp án:** `sys.executable` chỉ interpreter process hiện tại; tên `python` có thể resolve khác theo PATH/venv/launcher. Nó vẫn cần được xác minh trust/version nếu dùng production.

### Bài tập K — PATH khác executable path

Một chương trình gọi `"mytool"` theo PATH. Trên CI, nó chọn tool version khác local.

**Đáp án:** Không phải lỗi số lượng arguments. Cần kiểm soát executable resolution, pin version, chọn path đáng tin và chẩn đoán môi trường launcher.

### Bài tập L — Working directory

~~~python
subprocess.run(["mytool", "--input", "./data.csv"], cwd="/tmp/work")
~~~

**Hỏi:** `./data.csv` có tự thành absolute argument `/tmp/work/data.csv` không?

**Đáp án:** Không. Argument vẫn là chuỗi `./data.csv`; tool/OS thường giải quyết pathname khi mở file dựa trên working directory `/tmp/work`. Với URL/other parser, semantics có thể khác.

### Bài tập M — Environment không là argv

~~~python
subprocess.run(["mytool"], env={"TOOL_MODE": "summary"})
~~~

**Đáp án:** Child nhận environment chứa `TOOL_MODE` theo cơ chế process creation; không có `--mode summary` tự được thêm vào argv. Tool chỉ dùng biến nếu hợp đồng hỗ trợ. Một environment map quá tối giản còn có thể gây lỗi runtime trên một số OS.

### Bài tập N — Timeout và grandchild

Parent giết child sau 5 giây; child trước đó đã tạo grandchild.

**Đáp án:** Không được khẳng định grandchild chắc chắn chết. Cần process-group/Job Object hoặc supervisor được thiết kế rõ, đồng thời xử lý output/cleanup.

### Bài tập O — Node.js exec và execFile

**Hỏi:** API nào nhận một command string do shell phân tích theo mặc định?

**Đáp án:** `exec(commandString)`. `execFile(file,args)` nhận executable + args array và mặc định không chạy shell đối với native executable.

### Bài tập P — Java ProcessBuilder

~~~java
new ProcessBuilder("mytool", "--name", "Alice Smith");
~~~

**Hỏi:** `Alice Smith` trở thành một hay hai arguments?

**Đáp án:** Một argument; nó là một entry trong list của `ProcessBuilder`.

### Bài tập Q — Go CombinedOutput

**Hỏi:** `cmd.CombinedOutput()` có giữ stdout và stderr thành hai string riêng không?

**Đáp án:** Không. Nó kết hợp hai nguồn output, không thích hợp khi parser chỉ được đọc stdout còn stderr dành cho diagnostics.

### Bài tập R — PowerShell native arguments

**Hỏi:** Vì sao phải kiểm tra `$PSNativeCommandArgumentPassing`/version khi truyền `''` và dấu nháy?

**Đáp án:** Native argument passing có khác biệt giữa Windows PowerShell 5.1 và PowerShell hiện đại. Phải test ranh giới arguments ở runtime đích, không suy từ cú pháp nguồn.

### Bài tập S — Bash array và $@

~~~bash
args=(--name 'a b' --label '')
mytool "${args[@]}"
~~~

**Đáp án:** Tool nhận bốn arguments: `--name`, `a b`, `--label` và chuỗi rỗng. Quoted array expansion giữ ranh giới từng phần tử.

### Bài tập T — Có shell=False đã đủ an toàn chưa?

**Hỏi:** API dùng argument list, shell=False; nhưng user có quyền chọn một executable bất kỳ và caller chạy với quyền cao. Hệ thống đã an toàn chưa?

**Đáp án:** Chưa. Arbitrary executable selection vẫn có thể chạy code ngoài ý muốn; cần allowlist/binary trust, quyền tối thiểu, resource policy, kiểm soát output và xác minh operation được phép.

### Bài tập U — File có khoảng trắng và dấu nháy literal

Một app truyền value `"a \"quoted\" file.txt"` dưới dạng một argument vào Python child.

**Đáp án:** Nếu value thực sự chứa dấu nháy, child nhận chúng như dữ liệu; việc thêm quote thủ công trong API list có thể dẫn tới tên file khác. Cần phân biệt quote **để viết Python source** với quote thực sự **bên trong string**.

### Bài tập V — Streaming thay buffer

Một child xuất hàng GB log, app dùng `capture_output=True` hoặc Node `execFile` với default buffer.

**Đáp án:** Có nguy cơ quá bộ nhớ hoặc quá giới hạn buffer; cần thiết kế streaming, file redirect hoặc parser incremental với backpressure và giới hạn.

### Bài tập W — Shell builtin

**Hỏi:** Vì sao gọi `subprocess.run(["cd","/tmp"])` không thay current working directory của Python parent?

**Đáp án:** `cd` thường là shell builtin, không phải child executable theo cách đó; process con dù có đổi cwd cũng không đổi cwd của parent. Dùng filesystem/path API của parent hoặc tham số `cwd` cho child.

### Bài tập X — Process identity

**Hỏi:** `env={"USER":"root"}` có tự làm child thành root không?

**Đáp án:** Không. UID/GID hoặc Windows access token được thiết lập bằng cơ chế security/process creation của OS; environment strings không tự cấp quyền.

### Bài tập Y — Native output và exit status

Một child in JSON đúng schema nhưng trả mã 4.

**Đáp án:** Chưa được coi là success nếu tool contract yêu cầu exit 0. Phải quyết định có bỏ dữ liệu, retry hoặc báo lỗi tổng hợp; status và output là hai kênh khác nhau.

### 29.1. Bảng Đúng/Sai để tự kiểm tra

| Nhận định | Đúng/Sai | Vì sao |
| --- | --- | --- |
| “Một argument list và một command string là cùng kiểu dữ liệu” | Sai | List giữ từng value; string cần parser |
| “Quote trong terminal luôn được truyền literal vào argv” | Sai | Shell thường loại syntactic quotes |
| “Một entry chứa khoảng trắng vẫn có thể là một argument” | Đúng | Khi dùng API list |
| “Chuỗi rỗng và không truyền argument là một” | Sai | Ranh giới khác |
| “POSIX execve đưa arguments qua Bash” | Sai | execve không cần shell |
| “Windows CreateProcessW có argv ABI hệt POSIX” | Sai | Có command-line string |
| “Tự thêm dấu nháy vào mỗi string trong list luôn đúng” | Sai | Quote có thể thành dữ liệu literal |
| “shell=False loại bỏ mọi nguy cơ security” | Sai | Tool parser/options/executable còn rủi ro |
| “Ký tự NUL có thể nằm giữa POSIX argument” | Sai | NUL kết thúc string |
| “CLI parser quyết định --flag=value có hợp lệ hay không” | Đúng | Tùy interface tool |
| “Một argument chứa & là command separator dù không có shell” | Sai | Là dữ liệu khi gọi trực tiếp |
| “Python check=True raise khi child exit khác 0” | Đúng | CalledProcessError |
| “stderr có text nghĩa là exit code luôn nonzero” | Sai | Tool có thể in warning |
| “Timeout của child tự kill mọi grandchild” | Sai | Cần quản lý process tree |
| “PIPE output nhiều có thể gây deadlock khi parent chỉ wait” | Đúng | Buffer pipe có giới hạn |
| “Node execFile mặc định gọi shell” | Sai | Không với native executable |
| “Java ProcessBuilder tự chạy pipeline Bash với dấu |” | Sai | Dấu | trong argument là text |
| “Go exec.Command tự expand glob qua shell” | Sai | Không mặc định |
| “Bash quoted array expansion giữ từng element” | Đúng | `"${args[@]}"` |
| “Windows batch luôn có parser giống PE executable” | Sai | CMD semantics riêng |
| “PowerShell 5.1 và 7+ giữ empty argument giống nhau mọi trường hợp” | Sai | Khác native argument passing |
| “Argument list tự cấp quyền đọc output file” | Sai | OS access check riêng |
| “Một child trả 0 thì output nghiệp vụ chắc đúng” | Sai | Cần validation |
| “Có thể log mọi raw argv vì list không chứa secret” | Sai | Argument vẫn có thể lộ |
| “Kiểm tra bằng inspector giúp thấy argument boundaries thực” | Đúng | Dùng input demo và runtime đích |

## 30. Checklist trước khi gọi chương trình từ ứng dụng

- [ ] Tôi đã xác định executable cần chạy và phiên bản phù hợp?
- [ ] Tôi phân biệt executable path với danh sách đối số?
- [ ] Tôi không nhét toàn bộ command vào một string khi API hỗ trợ argument list?
- [ ] Tôi hiểu một list element với dấu cách vẫn là một argument?
- [ ] Tôi không tự thêm dấu nháy literal chỉ vì đường dẫn có khoảng trắng?
- [ ] Tôi phân biệt `--key value` và `--key=value` theo CLI contract?
- [ ] Tôi biết tool có hỗ trợ `--` kết thúc option parsing không?
- [ ] Tôi đã kiểm tra value bắt đầu `-` không thành option ngoài ý muốn?
- [ ] Tôi không ghép dữ liệu ngoài vào `shell=True` hoặc Node `exec(commandString)`?
- [ ] Tôi hiểu argument list không tự ngăn option injection hoặc tính năng nguy hiểm của tool?
- [ ] Tôi không cho input tùy ý lựa chọn executable?
- [ ] Tôi kiểm soát PATH và executable trust khi process có quyền cao?
- [ ] Tôi biết POSIX `execve` có `argv`/`envp` còn Windows `CreateProcess` dùng command-line string?
- [ ] Tôi không tự áp dụng POSIX quoting cho CMD hoặc Microsoft CRT?
- [ ] Tôi phân biệt chương trình `.exe` với batch `.bat`/`.cmd` trên Windows?
- [ ] Tôi biết shell builtin không phải lúc nào cũng là executable có thể spawn?
- [ ] Trong Python tôi dùng `subprocess.run(list, shell=False)` cho native tool?
- [ ] Tôi đã xét `check=True`/`returncode` và lỗi khởi chạy riêng?
- [ ] Tôi có xử lý `FileNotFoundError`, `PermissionError`, timeout và nonzero exit?
- [ ] Tôi đã đặt cwd tường minh khi phụ thuộc relative paths?
- [ ] Tôi biết env được cấp cho child độc lập với argument list?
- [ ] Tôi không dùng `USER`/`USERNAME` environment để chứng minh process identity?
- [ ] Tôi không vô tình chuyển mọi secret của parent cho child không tin cậy?
- [ ] Tôi phân biệt stdout là data, stderr là diagnostic và exit status là tín hiệu riêng?
- [ ] Tôi không kết luận thành công chỉ vì stdout chứa “READY”?
- [ ] Tôi validate data/schema và file output sau khi child trả 0?
- [ ] Tôi xử lý output nhiều bằng streaming/file thay vì capture không giới hạn?
- [ ] Tôi không chờ child với pipe đầy mà không đọc đồng thời?
- [ ] Tôi dùng stdin/file/IPC cho dữ liệu dài hoặc nhị phân, không ép vào argv?
- [ ] Tôi kiểm tra NUL, newline, Unicode, quote và empty argument trong runtime đích?
- [ ] Tôi hiểu timeout không bảo đảm kill toàn bộ process tree?
- [ ] Tôi có phương án cleanup/rollback nếu child hoặc OS bị terminate?
- [ ] Trong Node, tôi phân biệt `spawn`, `execFile` và `exec`?
- [ ] Trong Java, tôi dùng `ProcessBuilder` thay cho split command string thủ công?
- [ ] Trong Go, tôi dùng `exec.Command`/`CommandContext` theo đúng lifecycle?
- [ ] Trong Bash, tôi dùng `"${args[@]}"` hoặc `"$@"` để giữ argument boundaries?
- [ ] Trong PowerShell, tôi dùng `& $exe @arguments` và capture `$LASTEXITCODE`?
- [ ] Tôi đã thử trên đúng PowerShell version, kể cả empty string và embedded quotes?
- [ ] Tôi không coi `Start-Process -ArgumentList` là bảo đảm argv nguyên vẹn ở mọi version?
- [ ] Nếu dùng `ProcessStartInfo.ArgumentList`, tôi biết .NET/runtime thực có hỗ trợ?
- [ ] Tôi đã tránh kết hợp `Arguments` string và `ArgumentList` khi API không cho phép?
- [ ] Tôi kiểm tra `CreateProcess`/CMD quoting ở đúng tầng parser?
- [ ] Tôi không trộn `-Command` code với untrusted arguments trong PowerShell?
- [ ] Tôi biết Windows batch có thể được chạy qua CMD dù caller không chủ động viết shell command?
- [ ] Tôi có logging an toàn: executable identity, count, option names và status, không lộ token?
- [ ] Tôi không đưa API key/password vào raw argv nếu công cụ có kênh an toàn hơn?
- [ ] Tôi có output/CPU/time/process quota phù hợp với mức độ tin cậy của child?
- [ ] Tôi đã cân nhắc child có thể tạo grandchildren và cách dừng chúng?
- [ ] Tôi đã thử argument rỗng, chứa khoảng trắng, `&`, `;`, `|`, newline và Unicode?
- [ ] Tôi có một chương trình inspector để so sánh số lượng và từng value thực nhận?
- [ ] Tôi xác minh process đang chạy trong đúng cwd, env và identity, không chỉ terminal cá nhân?
- [ ] Tôi biết exit code, lỗi launch, lỗi đọc pipe và lỗi parse output khác nhau?
- [ ] Tôi đã kiểm thử trường hợp executable không tồn tại hoặc không có quyền chạy?
- [ ] Tôi đã kiểm thử child trả nonzero nhưng stdout có nội dung?
- [ ] Tôi đã kiểm thử timeout và trạng thái cleanup nếu workflow có side effects?
- [ ] Tôi không sửa PATH/User environment hoặc nâng quyền chỉ để “chữa” lỗi đối số?
- [ ] Tôi có cơ chế kiểm tra đường dẫn và quyền tại operation thật để tránh TOCTOU?
- [ ] Tôi đã ghi rõ hợp đồng CLI của tool: option, positional, mã thoát và output?
- [ ] Tôi đã xác minh code trên OS/runtime/version được deploy, không chỉ máy phát triển?

### 30.1. Tổng hợp nhanh: cách gọi khuyến nghị

| Môi trường | Cách bắt đầu phù hợp | Chú ý |
| --- | --- | --- |
| Python | `subprocess.run([exe, arg1, ...], shell=False)` | Capture/check/timeout/exception |
| Node.js | `spawn(exe, [args], {shell:false})` hoặc `execFile` | Streams so với buffered output |
| Java | `new ProcessBuilder(exe, arg1, ...)` | Đọc stdio, chờ đúng và cleanup |
| Go | `exec.Command(exe, args...)` | `Run`/`ExitError`, stream/context |
| Bash | `"$exe" "${args[@]}"` | Quote expansion, tránh eval |
| PowerShell | `& $exe @args` | Native argument passing theo version |
| PowerShell 7+/.NET | `ProcessStartInfo.ArgumentList` | Không trộn với Arguments string |
| Windows CMD/batch | Chỉ dùng interpreter khi thực sự cần | CMD quoting/expansion riêng |

### 30.2. Khi nào nên chọn API trực tiếp thay vì spawn?

Nếu ứng dụng chỉ cần đọc file, tạo directory, parse JSON, gửi HTTP request hoặc tính toán trong cùng process, **library API trực tiếp** có thể dễ kiểm thử, ít overhead và tránh việc chuyển đổi giữa các parser. Chỉ spawn khi cần sử dụng một chương trình ngoài theo hợp đồng, cô lập một tác vụ hoặc tích hợp hệ thống đã cung cấp CLI.

**Kết luận:** **chạy chương trình với danh sách đối số** nghĩa là chọn executable đáng tin và truyền **từng argument như một giá trị riêng**, thay vì ghép chuỗi rồi cho shell phân tích. Trên POSIX, `execve` sử dụng `argv`; trên Windows, `CreateProcess` nhận command-line string nên launcher/runtime cần mã hóa và chương trình đích phải parse theo quy tắc phù hợp. Python `subprocess.run(list)`, Node `spawn/execFile`, Java `ProcessBuilder`, Go `exec.Command`, Bash arrays và PowerShell native invocation đều giúp tổ chức lời gọi rõ hơn khi được dùng đúng phiên bản. Nhưng ranh giới argument không thay thế **validation, binary trust, quyền tối thiểu, stdout/stderr/exit handling, timeout/process-tree management và kiểm tra kết quả nghiệp vụ**. Dùng chương trình inspector, test dữ liệu rỗng/khoảng trắng/ký tự đặc biệt và xác minh tại OS/runtime thật để ứng dụng gọi chương trình an toàn, dễ chẩn đoán và tái hiện.
