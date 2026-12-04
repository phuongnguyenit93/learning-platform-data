# Tránh ghép dữ liệu không tin cậy vào chuỗi lệnh

> **Chương:** Gọi từ ứng dụng
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một ứng dụng cần tạo báo cáo từ file người dùng vừa chọn. Lập trình viên viết `command = "report-tool --input " + fileName`, rồi chuyển chuỗi đó cho shell thực thi. Với tên file `report.csv`, chương trình chạy như mong đợi. Nhưng nếu tên file chứa dấu cách, dấu nháy, `&`, `;`, `|`, dấu xuống dòng hoặc ký tự mở rộng biến, **chuỗi dữ liệu có thể bị shell hiểu thành một phần cú pháp**. Kết quả có thể chỉ là lỗi chia đối số; trong trường hợp xấu hơn, những hành động ngoài ý muốn được thực hiện dưới quyền của ứng dụng.

Điểm nguy hiểm không nằm ở việc một tên file có ký tự lạ. Dữ liệu tùy ý, kể cả ký tự được dùng làm toán tử, hoàn toàn có thể hợp lệ trong văn bản hoặc tên đối tượng. Rủi ro phát sinh tại **ranh giới tin cậy**: ứng dụng đưa dữ liệu từ HTTP request, form, tên file, thông báo hệ thống, database, biến môi trường hoặc output của chương trình khác vào **chuỗi mã lệnh** rồi yêu cầu Bash, CMD hay PowerShell diễn giải.

Bài này tập trung vào nguyên tắc thiết kế **giữ code và data tách biệt**. Khi cần gọi một chương trình ngoài, ưu tiên API nhận **executable và từng argument riêng rẽ**, khai báo `cwd`/`env` riêng và đọc exit status. Khi chỉ cần thao tác filesystem, HTTP hoặc nội dung text, ưu tiên API chuyên dụng thay vì gọi shell. Nếu một hệ thống legacy bắt buộc phải dùng shell hoặc file batch, phải xác định đầy đủ parser, nguồn dữ liệu, giới hạn giao thức, và xác minh bằng kiểm thử. Không có một hàm thêm dấu nháy duy nhất có thể biến mọi command string động thành an toàn trên mọi shell.

**Phạm vi an toàn:** Các ví dụ cố ý dùng chuỗi/lệnh vô hại như `printf`, `echo`, trình quan sát `argv` hoặc xử lý text trong bộ nhớ. Không cần thử payload xóa file, tải mã từ mạng, thay quyền, sửa Registry hay chạy với quyền quản trị để hiểu cơ chế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định dữ liệu không tin cậy và ranh giới tin cậy khi ứng dụng gọi hệ điều hành.
2. Giải thích khác biệt giữa **command string** và **executable + argument vector**.
3. Mô tả cách shell parse quote, expansion, pipeline, redirection và command separator.
4. Phân biệt lỗi **shell command injection** với lỗi chia argument thông thường.
5. Nhận diện dữ liệu có thể gây nguy hiểm dù nó không xuất phát trực tiếp từ request người dùng.
6. Biết vì sao tự ghép `"tool " + input` với `shell=True` là thiết kế rủi ro.
7. Truyền argv bằng Python `subprocess.run([...], shell=False)` khi gọi native executable thật.
8. Hiểu ngoại lệ `.bat`/`.cmd` trên Windows và parser CMD.
9. Sử dụng Node.js `spawn`/`execFile` thay cho `exec` khi không cần shell.
10. Sử dụng Go `exec.Command`, Java `ProcessBuilder` và .NET `ProcessStartInfo.ArgumentList`.
11. Gọi native executable trong PowerShell bằng `& $exe @args` khi thích hợp.
12. Hiểu rằng mảng argv vẫn có các giới hạn theo OS, runtime và parser chương trình đích.
13. Phân biệt **command injection** với **argument/option injection**.
14. Dùng `--`, tùy chọn nhận giá trị hoặc API dữ liệu khi chương trình có hỗ trợ.
15. Biết tại sao quoting/escaping chỉ có giá trị khi xác định đúng parser và số lượt parse.
16. Hiểu khác biệt giữa Bash `-c`, PowerShell `-Command`, CMD `/c` và file batch.
17. Kiểm soát đường dẫn executable, `PATH`, `cwd` và `env`.
18. Không tin `filename`, environment hoặc output của process khác chỉ vì do OS cung cấp.
19. Sử dụng API filesystem, file dữ liệu hoặc `stdin` khi phù hợp.
20. Không lạm dụng allowlist/regex để biến dữ liệu tùy ý thành source code shell.
21. Thu stdout/stderr, exit code và lỗi spawn mà không bỏ qua trạng thái thất bại.
22. Thiết kế kiểm thử vô hại cho dấu cách, quote, Unicode và metacharacters.
23. Đưa ra lựa chọn rõ ràng khi bắt buộc gọi wrapper `.cmd`/`.bat` hoặc shell legacy.
24. Viết checklist bảo mật cho đường thực thi từ ứng dụng đến chương trình đích.

## 2. Định nghĩa: command text là mã nguồn của một shell

Xét hai giao diện trông gần giống nhau:

```text
A. run_shell("report-tool --input " + file_name)

B. run_process(
       executable = "/opt/tools/report-tool",
       arguments  = ["--input", file_name]
   )
```

Ở **A**, ứng dụng xây một **chuỗi chứa command syntax**. Shell nhận chuỗi và diễn giải khoảng trắng, quote, toán tử, mở rộng biến và các cấu trúc khác trước khi tạo chương trình đích.

Ở **B**, ứng dụng chỉ định executable và hai argument có ranh giới: `--input` và `file_name`. **Không yêu cầu một shell phân tích command text động**. Hệ điều hành/runtime vẫn cần chuyển arguments cho chương trình đích, và ứng dụng đích vẫn diễn giải options theo hợp đồng của nó; nhưng đã loại được một tầng parser shell không cần thiết.

Quy tắc chung: **Nếu bạn không cần chức năng của shell, đừng yêu cầu shell chạy chuỗi lệnh.**

## 3. Dữ liệu không tin cậy đến từ đâu?

Không chỉ trường `name` của biểu mẫu web. Nguồn đầu vào có thể bị thay đổi ngoài quyền kiểm soát của code gọi gồm:

| Nguồn | Ví dụ | Vì sao phải thận trọng |
| --- | --- | --- |
| HTTP request | `filename`, `projectId`, query parameter | Client có thể gửi chuỗi khác giao diện dự kiến. |
| Tên file/thư mục | `Annual report & notes.csv` | Dấu cách và metacharacters có thể là tên hợp lệ. |
| Database record | Tên dự án, mã ticket, tên branch | Nội dung đã được lưu không tự trở thành tin cậy. |
| Git metadata | Branch name, tag, commit message | Người có quyền tạo branch/message có thể kiểm soát text. |
| Environment | `PATH`, `HOME`, `APP_INPUT` | Parent process/runner có thể cấu hình khác dự kiến. |
| External API | Tên tài nguyên, đường dẫn tải về | Dữ liệu từ dịch vụ khác vẫn có trust boundary. |
| Output command khác | Danh sách file, tên container, text log | Output được chuyển tiếp vẫn là dữ liệu. |
| CI variables | Tên PR, branch, artifact name | Có thể do contributor bên ngoài kiểm soát. |
| Cấu hình user | Tên workspace, tên profile, plugin path | User config không đồng nghĩa code đáng tin. |
| Secret manager | Token và credential | Không được biến secret thành command syntax hoặc log. |

**Taint không biến mất** chỉ vì dữ liệu đi qua một database, JSON parser hay biến nội bộ. Muốn dùng nó, cần chọn đúng **kênh dữ liệu** cho thao tác đích.

## 4. Sơ đồ ranh giới tin cậy

```mermaid
flowchart TD
    U["Input bên ngoài\nHTTP, file, DB, CI"] --> V["Ứng dụng kiểm tra hợp đồng dữ liệu"]
    V --> D{"Ứng dụng thật sự cần gì?"}
    D -->|"Đọc/ghi file, HTTP, text"| API["API chuyên dụng\npathlib, fs, HTTP client"]
    D -->|"Chạy native executable"| ARGV["Executable tin cậy\n+ argv riêng + cwd/env"]
    D -->|"Bắt buộc dùng shell grammar"| SHELL["Command template tĩnh\n+ giao thức dữ liệu riêng"]
    ARGV --> TARGET["Process đích\nvẫn cần kiểm tra options"]
    SHELL --> PARSER["Shell parse command text\nrủi ro nếu nối input"]
    PARSER --> TARGET
    API --> RESULT["Kết quả theo API"]
    TARGET --> RESULT
```

Đường được ưu tiên là **API chuyên dụng** hoặc **direct executable + arguments**. Dùng shell là lựa chọn có chủ đích, không phải cách mặc định để gọi mọi công cụ.

## 5. Một ví dụ vô hại cho thấy khác biệt code và data

Trong Bash hoặc shell POSIX, hãy quan sát:

```sh
printf '%s\n' 'ALPHA; BETA'
```

Dấu `;` nằm trong một **argument được quote**, nên kết quả là một dòng:

```text
ALPHA; BETA
```

Nếu command text là:

```sh
printf '%s\n' ALPHA; printf '%s\n' BETA
```

shell hiểu `;` là **dấu phân cách hai command**. Kết quả có hai dòng.

Điều này không đòi hỏi hành động nguy hiểm: cùng ký tự `;` được xử lý như **data** hoặc **code** tùy vị trí và parser.

## 6. Lỗi thường gặp: nối dữ liệu vào một chuỗi lệnh

Một kiểu code cần tránh:

```python
# Minh họa MẪU SAI; không chạy với dữ liệu tùy ý.
command = "report-tool --input " + file_name
# subprocess.run(command, shell=True)
```

Vấn đề không chỉ là đường dẫn có dấu cách. Một chuỗi do user kiểm soát có thể chứa các ký tự/ngữ cảnh mà shell xem là:

- Dấu phân cách command.
- Pipeline hoặc redirection.
- Command substitution.
- Variable expansion.
- Dấu nháy làm thay đổi ranh giới token.
- Glob pattern hoặc newline.
- Syntax riêng của shell đang chạy.

**Đừng dùng `"..."` bao cả câu lệnh rồi coi input đã an toàn.** Dấu nháy là một phần ngôn ngữ shell; nếu dữ liệu có thể ảnh hưởng chính những dấu nháy đó, bạn vẫn có rủi ro.

## 7. Shell nào đang nhận command string?

Các runtime có thể dùng shell khác nhau:

| Môi trường | Ví dụ gọi shell | Parser |
| --- | --- | --- |
| Linux/Unix | `sh -c '...'` | POSIX shell được gọi. |
| Bash | `bash -c '...'` | Bash. |
| Windows CMD | `cmd.exe /d /c "..."` | CMD với quy tắc `%`, `^`, `&`, `|`, quotes. |
| PowerShell | `pwsh -Command '...'` | PowerShell parser. |
| Python `shell=True` | Phụ thuộc OS và API. | Trên Windows thường CMD; POSIX thường `/bin/sh`. |
| Node.js `exec()` | Shell mặc định của runtime/platform. | Phụ thuộc Windows/POSIX và tùy chọn shell. |
| CI | Shell được khai báo hoặc do runner chọn. | Không nhất thiết là shell bạn dùng ở terminal. |

Không có một quy tắc escape duy nhất dùng được cho **Bash, CMD và PowerShell**. Đừng đoán parser dựa trên phần mở rộng file hoặc ngôn ngữ của ứng dụng cha.

## 8. Các ký tự quan trọng trong POSIX shell

Khi nằm trong **command text**, các ký tự/cấu trúc sau có vai trò ngôn ngữ:

| Syntax | Ý nghĩa cơ bản |
| --- | --- |
| `;`, newline | Ngăn cách command. |
| `&&`, `||` | Điều kiện chạy command tiếp theo. |
| `|` | Pipeline. |
| `<`, `>`, `>>`, `2>` | I/O redirection. |
| `$VAR`, `${VAR}` | Variable expansion. |
| `$(command)` | Command substitution. |
| `*`, `?`, `[pattern]` | Filename globbing trong ngữ cảnh thích hợp. |
| `\`, `'...'`, `"..."` | Escape và quoting. |
| `&` | Chạy asynchronous/background theo ngữ cảnh. |

Dấu nháy đơn thường ngăn nhiều kiểu expansion trong POSIX shell **khi bạn viết source shell tĩnh**. Nhưng khi ghép một giá trị bất kỳ vào source code shell, bạn phải quản lý cả các dấu nháy nằm trong giá trị đó.

**Giới hạn:** Các shell khác POSIX có thêm tính năng và semantics riêng. Không dùng kiến thức từ Bash để kết luận CMD xử lý cùng một string như thế.

## 9. CMD có quy tắc khác Bash

Trong CMD, các ký tự thường cần xem xét gồm:

```text
&  &&  ||  |  <  >  ^  "  (  )  %NAME%  !NAME!
```

Ví dụ vô hại trong **CMD**:

```cmd
echo ALPHA & echo BETA
```

CMD thực hiện hai lệnh `echo`.

Dữ liệu có `%PATH%` có thể bị CMD **mở rộng biến**. Khi delayed expansion bật, `!NAME!` có thể được phân tích. Dấu caret `^` có thể bị tiêu thụ khi đi qua nhiều tầng `cmd /c`, `call` hoặc block.

### Đừng giả định quote là đủ

Một path có dấu cách có thể cần quote, nhưng dữ liệu tùy ý đi qua CMD có thể còn chứa `%`, `!`, quote và nhiều ngữ cảnh parsing khác. **Việc đặt một chuỗi trong dấu quote không tự tạo giao diện truyền argv tùy ý qua CMD.**

## 10. PowerShell cũng có parser riêng

PowerShell hỗ trợ:

- `$variable` và `$(...)`.
- `;`, `|` và các toán tử có ngữ nghĩa PowerShell.
- Dấu nháy đơn/đôi với quy tắc interpolation khác nhau.
- Call operator `&`.
- Script blocks và expression syntax.
- Command invocation và native argument passing.

Ví dụ:

```powershell
$value = 'ALPHA & BETA'
Write-Output $value
```

cho thấy `$value` vẫn là dữ liệu trong một biến PowerShell.

Nhưng:

```powershell
Invoke-Expression $value
```

lại yêu cầu PowerShell **đánh giá text như mã lệnh**. Đây không phải API cần thiết để in một chuỗi hoặc gọi native executable có path được lưu trong biến.

**Không dùng `Invoke-Expression` để “sửa lỗi dấu cách trong đường dẫn”.** Gọi executable bằng `& $exe @args` khi đích và arguments đã được xác định rõ.

## 11. Dữ liệu không tin cậy không nhất thiết có ký tự lạ

Một giá trị chỉ gồm chữ/số vẫn có thể không hợp lệ về mặt nghiệp vụ.

Ví dụ:

```text
userRequestedExecutable = "format"
```

Nếu code cho phép user chọn trực tiếp **tên chương trình được chạy**, việc loại hết `&`, `|` hoặc quote không giải quyết vấn đề: tên command đã được chọn ngoài ý định.

Tương tự, giá trị path hợp lệ về mặt cú pháp có thể trỏ tới file người dùng khác hoặc ra ngoài workspace được phép.

### Hai quyết định riêng

1. **Executable nào được phép chạy?** Do ứng dụng quyết định bằng policy/allowlist.
2. **Dữ liệu nào được phép truyền cho executable đó?** Do hợp đồng nghiệp vụ và API của tool quyết định.

Không dùng input trực tiếp làm `FileName`/`executable` trong một service có quyền cao chỉ vì input đã qua regex ký tự.

## 12. Ưu tiên API nghiệp vụ trước CLI

Nếu mục đích chỉ là liệt kê file, đọc JSON, sao chép dữ liệu hay thực hiện HTTP request, thường có API phù hợp:

| Nhu cầu | API ưu tiên | Tránh dùng chỉ để thuận tiện |
| --- | --- | --- |
| Liệt kê thư mục | Python `pathlib`, Node `fs`, .NET `Directory`. | `shell -c "ls <path>"`. |
| Đọc file | File I/O API, path validation. | `cat` qua command string động. |
| Đọc JSON | JSON parser của ngôn ngữ. | `echo <json> | ...` qua nhiều shell. |
| Gọi HTTP | HTTP client library. | Ghép một chuỗi `curl <url>` không kiểm soát. |
| Sao chép file | File copy API với quyền/overwrite policy. | Ghép `cp`/`copy` với path nhập từ user. |
| Xử lý text | String/regex library. | Gọi `grep`/`findstr` qua shell string khi không cần. |
| Quản lý dữ liệu app | API nghiệp vụ của hệ thống đích. | Ghép command của một CLI quyền cao. |

Dùng CLI vẫn hợp lệ khi nó là giao diện chính thức cần gọi. Nhưng khi có API chuyên dụng, bạn thường loại bỏ được shell parser, giảm phụ thuộc PATH, encoding, locale và output text.

## 13. Executable và argv là hai đầu vào khác nhau

Một API tạo process tốt thường có cấu trúc:

```text
executable = "/usr/bin/tool"
argv       = ["--input", userPath, "--format", "json"]
cwd        = "/srv/jobs/current"
env        = { ... }
```

Tại đây `userPath` là **một argument**. Nếu là:

```text
C:\Reports\Annual plan & notes.csv
```

ứng dụng không cần chia giá trị theo khoảng trắng hay coi `&` là dấu phân cách command.

### Nhưng không phải mọi rủi ro đã biến mất

Chương trình đích vẫn có thể:

- Diễn giải một argument bắt đầu bằng `-` như option.
- Nhận path đi ra ngoài workspace.
- Đọc file không tin cậy và parse nội dung.
- Gọi shell khác bằng command string.
- Bị lỗi do encoding/argument length.
- Truy cập tài nguyên vượt phạm vi nếu process có quá nhiều quyền.

**Argv tách biệt xử lý một lớp rủi ro quan trọng, không thay thế toàn bộ validation và authorization.**

## 14. Python: gọi native executable bằng danh sách đối số

Một ví dụ sử dụng **chính Python interpreter** để tránh phụ thuộc executable ngoài:

```python
import subprocess
import sys

user_value = "Annual plan & notes.csv"

code = (
    "import sys; "
    "print('argc=', len(sys.argv)-1); "
    "print('arg1=', repr(sys.argv[1]))"
)

completed = subprocess.run(
    [sys.executable, "-c", code, user_value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)

print(completed.stdout, end="")
```

Kỳ vọng child nhận **một** argument `Annual plan & notes.csv` sau `-c`, không có command ngoài nào được tạo vì dấu `&`.

### Ý nghĩa

- `sys.executable` chọn interpreter đã chạy mã parent.
- `subprocess.run` nhận **list**, không phải command string.
- `shell=False` tránh yêu cầu CMD/Bash parse input như shell source trong trường hợp native executable trực tiếp.
- `capture_output=True` thu stdout/stderr.
- `check=True` ném exception nếu process trả nonzero.

Đây là ví dụ quan sát argument, không ghi file hoặc chạy lệnh của user.

## 15. Python: mẫu cần tránh với `shell=True`

Không nên viết:

```python
# Minh họa anti-pattern; không gọi thực thi.
user_path = request["file"]
command = "report-tool --input " + user_path

# subprocess.run(command, shell=True)
```

Vấn đề:

1. Đường dẫn có dấu cách bị chia nếu không quote đúng.
2. Ký tự shell có thể thay đổi command text.
3. Parser khác giữa POSIX/Windows.
4. Shell có thể đọc biến hoặc xử lý wildcard ngoài ý định.
5. Mã thoát có thể phản ánh shell trung gian.
6. Input bị trộn với code và khó kiểm tra lại.

**Sửa đúng:** Tách `executable` và `arguments`, thêm `cwd`/`env` nếu cần, rồi gọi process trực tiếp.

## 16. Python: mẫu tốt cho công cụ ngoài

Giả sử đã xác minh một executable đáng tin:

```python
import subprocess
from pathlib import Path

tool = Path("/opt/tools/report-tool")
workspace = Path("/srv/jobs/job-42")
input_file = workspace / "input data.json"

if not tool.is_file():
    raise RuntimeError("Trusted tool is missing")

if not workspace.is_dir():
    raise RuntimeError("Workspace is missing")

result = subprocess.run(
    [str(tool), "--input", str(input_file)],
    cwd=workspace,
    shell=False,
    capture_output=True,
    text=True,
    check=False,
    timeout=30,
)

if result.returncode != 0:
    raise RuntimeError(
        f"Report tool failed with exit code {result.returncode}"
    )
```

Các path **chỉ minh họa**, không mặc định tồn tại. Mẫu tránh shell command string nhưng vẫn cần:

- Authorization đối với workspace và input file.
- Chính sách cho phép overwrite/output.
- Kiểm tra executable provenance.
- Encoding phù hợp để đọc stderr/stdout.
- Xử lý lỗi spawn/timeout.
- Không log đường dẫn hoặc input nhạy cảm ngoài mức cần thiết.

## 17. Python: `env=` và `cwd=` nên được truyền riêng

Đừng ghép một câu lệnh shell để chọn environment và directory:

```python
# Anti-pattern:
# command = f"cd {workspace} && APP_MODE=test report-tool {user_data}"
```

Dùng:

```python
import os
import subprocess

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/opt/tools/report-tool", "--check"],
    cwd=workspace,
    env=child_env,
    shell=False,
    check=False,
)
```

**Lưu ý:** `os.environ.copy()` có thể đem theo secret không cần cho child. Với executable ít tin cậy, nên tạo **allowlist environment tối thiểu** theo hợp đồng startup.

Việc thay `cwd`/`env` của child không cần sửa `os.chdir()` hoặc `os.environ` của parent, tránh tác động tới các tác vụ khác trong server.

## 18. Python: lỗi spawn khác lỗi chương trình đích

Một ví dụ bắt lỗi:

```python
import subprocess

try:
    completed = subprocess.run(
        ["/opt/tools/report-tool", "--check"],
        cwd="/srv/jobs/job-42",
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
except FileNotFoundError:
    print("Executable or working directory was not found")
except PermissionError:
    print("Process launch was denied")
except subprocess.TimeoutExpired:
    print("Process exceeded its time limit")
else:
    print("Process exit code:", completed.returncode)
```

Nếu executable không tồn tại, chưa có exit code của ứng dụng đích. Nếu executable đã khởi chạy và trả `2`, đó là **trạng thái ứng dụng**, cần đọc contract của tool.

Đừng dùng `except Exception: pass` hoặc tiếp tục pipeline như thể bước đã thành công. Sự tách biệt giữa **spawn errors**, **nonzero exits** và **timeouts** là một phần của automation an toàn.

## 19. Windows: `.bat`/`.cmd` không phải native `.exe`

Trên Windows, một file `.cmd` hoặc `.bat` được **CMD diễn giải**. Khi một ứng dụng gọi file batch, **một tầng parser CMD có thể tham gia**, kể cả trong một số trường hợp Python sử dụng `shell=False`. Tài liệu Python nêu rõ ngoại lệ batch và khuyên xem xét cách thoát/quote arguments khi phải chạy batch với input không tin cậy.

### Hệ quả

```text
Python list of arguments
     ↓
Batch wrapper .cmd
     ↓
CMD argument expansion/parsing
     ↓
Underlying program .exe
```

Không được suy từ thành công của:

```text
tool.exe + argv
```

rằng:

```text
tool.cmd + argv
```

nhận y hệt mọi ký tự. Wrapper có thể dùng `%1`, `%*`, `call`, delayed expansion hoặc tự ghép lại thành command text.

**Nếu tool có binary `.exe` thực và wrapper không thiết yếu, cân nhắc gọi executable trực tiếp.** Nếu bắt buộc dùng batch, phải xác định rõ quy tắc input được hỗ trợ và test end-to-end trên Windows mục tiêu.

## 20. Vì sao thêm `shell=True` không phải cách sửa mọi batch

Đôi khi developer gặp lỗi batch trên Windows rồi chuyển sang:

```python
# Không phải lời giải chung cho dữ liệu chưa tin cậy:
# subprocess.run(dynamic_command, shell=True)
```

Việc này có thể làm một số đường gọi hoạt động, nhưng cũng chủ động yêu cầu **shell diễn giải chuỗi**. Bạn phải chịu trách nhiệm cách CMD xử lý `&`, `|`, `%VAR%`, `!VAR!`, quote và các lượt parse phụ.

### Nếu bắt buộc phải gọi batch

1. Xác định file `.cmd` tin cậy, không nhận tên batch từ user.
2. Review các chỗ batch dùng `%1`, `%*`, `call`, `for /f`, delayed expansion.
3. Giới hạn và xác thực đầu vào theo contract của batch.
4. Tách dữ liệu ra file/stdin nếu batch/tool hỗ trợ.
5. Không ghép input thành tên lệnh hoặc syntax CMD động.
6. Dùng dữ liệu thử vô hại để xác nhận argument nhận thực tế.
7. Thu exit code và log đã được làm sạch.

Trong tình huống không thể bảo đảm ranh giới code/data, **đừng chạy input đó qua wrapper**; cần đổi giao diện hoặc kiến trúc.

## 21. Node.js: `spawn` giữ executable và arguments riêng

Ví dụ dùng **Node interpreter hiện tại** làm child:

```javascript
const { spawnSync } = require("node:child_process");

const value = "Annual plan & notes.csv";

const script =
  "console.log(process.argv.length, JSON.stringify(process.argv[1]))";

const result = spawnSync(
  process.execPath,
  ["-e", script, value],
  {
    shell: false,
    encoding: "utf8"
  }
);

if (result.error) throw result.error;
if (result.status !== 0) {
  throw new Error(`Child failed: ${result.status}`);
}

console.log(result.stdout);
```

`process.execPath` chọn executable Node đang chạy parent; `value` được chuyển là một argument, không thành syntax CMD/Bash.

### Khi dùng trong ứng dụng thật

- `spawn` phiên bản async thường phù hợp server hơn `spawnSync` vì không chặn event loop.
- Truyền `cwd`/`env` trong options khi cần.
- Theo dõi cả `error`, `close`, `code` và `signal`.
- Không giữ output không giới hạn trong bộ nhớ.
- Dùng absolute executable path và không để user tùy ý chọn command.

## 22. Node.js: `exec` có parser shell

Trong Node.js:

```javascript
const { exec } = require("node:child_process");

// Anti-pattern, không thực thi:
// exec("report-tool --input " + userPath, callback);
```

`exec(command)` nhận **một chuỗi command** và thường chạy qua shell. Nếu `userPath` không tin cậy, dữ liệu đi qua parser của shell được chọn.

Thay vì vậy:

```javascript
const { execFile } = require("node:child_process");

execFile(
  "/opt/tools/report-tool",
  ["--input", userPath],
  { cwd: "/srv/jobs/job-42" },
  (error, stdout, stderr) => {
    if (error) {
      // Kiểm tra error.code, signal và thông tin phù hợp.
      return;
    }

    // Xử lý stdout theo hợp đồng dữ liệu của tool.
  }
);
```

`execFile` phù hợp executable trực tiếp và output ngắn; với output lớn/streaming, `spawn` thường tốt hơn. Ví dụ này yêu cầu executable và workspace thật; không chạy nếu chưa kiểm tra.

## 23. Node.js: `shell: true` thay đổi ranh giới tin cậy

Với `spawn`:

```javascript
spawn(exe, args, { shell: false });
```

là mô hình direct executable nếu `exe` phù hợp.

Trong khi:

```javascript
spawn(exe, args, { shell: true });
```

yêu cầu một shell tham gia. Tùy Node version/platform, việc chuyển `args` vào shell command có những quy tắc riêng và có thể phát sinh rủi ro nếu chứa dữ liệu động.

**Không coi `args` vẫn là array ở phía code Node là bằng chứng shell không parse lại.** Đánh giá đường chuyển đến executable thực trên đúng runtime, nhất là khi phải chạy `.cmd`/`.bat` trên Windows.

## 24. Go: `exec.Command` không tự chạy qua shell

Trong Go:

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    input := "Annual plan & notes.csv"

    cmd := exec.Command(
        os.Args[0],
        "show-argument",
        input,
    )

    // Đây là ví dụ về cấu trúc argument, không phải chương trình
    // hoàn chỉnh xử lý subcommand show-argument.
    fmt.Println("argv entries:", cmd.Args)
}
```

`exec.Command` lưu executable/arguments thành các phần tử, không tự phân tích command string như shell.

### Khi gọi executable thực

```go
cmd := exec.Command("/usr/bin/git", "--version")
cmd.Dir = "/srv/repo"
cmd.Env = os.Environ()

out, err := cmd.CombinedOutput()
fmt.Printf("output=%s\nerr=%v\n", out, err)
```

Đây là **mẫu POSIX với đường dẫn giả định**. `CombinedOutput` thu stdout/stderr chung; trong ứng dụng production cần xử lý output lớn, status, cancellation và encoding theo nhu cầu.

**Không chuyển sang `exec.Command("sh", "-c", dynamicCommand)` chỉ để ghép dấu cách.**

## 25. Java: `ProcessBuilder` nhận từng phần tử

Java:

```java
import java.util.List;

List<String> command = List.of(
    "/usr/bin/git",
    "status",
    "--short"
);

ProcessBuilder pb = new ProcessBuilder(command);
pb.directory(new java.io.File("/srv/repo"));

Process process = pb.start();
int status = process.waitFor();
```

Các path giả định và chỉ hợp lý khi executable thực sự tồn tại.

Nếu cần truyền dữ liệu như `userPath` cho một tool có option `--input`:

```java
ProcessBuilder pb = new ProcessBuilder(
    "/opt/tools/report-tool",
    "--input",
    userPath
);
```

**Không làm:**

```java
// Anti-pattern: biến dữ liệu thành shell source.
// new ProcessBuilder("sh", "-c",
//     "report-tool --input " + userPath);
```

Bên cạnh việc chọn đường dẫn executable, `ProcessBuilder.environment()` và `.directory()` cho phép cấu hình child riêng, không cần chèn lệnh `export`, `cd` vào command text.

## 26. Java: `Runtime.exec(String)` không phải shell tùy ý

Java có những API lịch sử nhận **một string** và tách token theo quy tắc Java, khác với việc chạy qua POSIX shell thật. Vì vậy không được suy rằng:

```java
Runtime.getRuntime().exec("echo A && echo B")
```

sẽ có semantics của Bash.

### Vấn đề với kiểu API string

- Có thể chia path có dấu cách sai.
- Không giữ ranh giới argument một cách rõ ràng.
- Dễ bị hiểu nhầm là hỗ trợ shell operators.
- Developer có thể thêm `"sh", "-c"` để đạt shell behavior rồi mở lại injection risk.

**Ưu tiên `ProcessBuilder(List<String>)` hoặc overload nhận string array**, và chỉ dùng shell khi thực sự cần grammar shell đã được kiểm soát.

## 27. .NET: `ArgumentList` tốt hơn nối `Arguments`

Trong .NET hiện đại:

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo
{
    FileName = "/opt/tools/report-tool",
    WorkingDirectory = "/srv/jobs/job-42",
    UseShellExecute = false
};

start.ArgumentList.Add("--input");
start.ArgumentList.Add(userPath);

using var process = Process.Start(start)
    ?? throw new InvalidOperationException("Process did not start");

process.WaitForExit();
int exitCode = process.ExitCode;
```

`ArgumentList` thể hiện **từng argument tách biệt**; `Arguments` là một **string** phải tuân theo quy tắc phân tích đối số của runtime/target.

### Giới hạn

- Cấu trúc `ArgumentList` của .NET hiện đại không đồng nhất với `Start-Process -ArgumentList` của PowerShell.
- Windows sử dụng command-line string trong API process creation ở mức OS; runtime xây chuỗi thích hợp và đích có thể dùng parser riêng.
- Một executable có thể tự interpret argument thành chương trình, query hoặc file path nguy hiểm.
- Không cho user quyết định `FileName` hoặc `WorkingDirectory` khi policy không cho phép.

Tách argv là cơ sở đúng, **không phải thay thế kiểm tra nghiệp vụ**.

## 28. PowerShell: gọi trực tiếp bằng `&` và splatting

Khi cần gọi một native executable đáng tin:

```powershell
$exe = 'C:\TrustedTools\report-tool.exe'
$userPath = 'C:\Reports\Annual plan & notes.csv'

$arguments = @(
    '--input'
    $userPath
    '--mode'
    'check'
)

& $exe @arguments
$rc = $LASTEXITCODE

Write-Output "Process exit code: $rc"
```

Đường dẫn tool chỉ là ví dụ.

### Vì sao tốt hơn?

- `&` là call operator của PowerShell.
- `$exe` là **một executable path**, không phải cả dòng command.
- `@arguments` splat danh sách argument.
- Giá trị `$userPath` được chuyển như một phần tử, không đưa cho `Invoke-Expression`.
- Status native command được lấy ngay qua `$LASTEXITCODE`.

**Lưu ý:** PowerShell 5.1 và 7.3+ khác nhau trong native argument passing; với `.cmd`/`.bat`, CMD vẫn có thể tham gia. Cần test empty argument và embedded quotes trên phiên bản/đích thật.

## 29. PowerShell: tránh `Invoke-Expression`

Một mẫu sai thường xuất hiện khi code lưu toàn bộ câu lệnh trong string:

```powershell
# Anti-pattern; không thực thi.
$line = "report-tool.exe --input $userPath"

# Invoke-Expression $line
```

`Invoke-Expression` yêu cầu PowerShell **phân tích lại string thành code**. Dữ liệu trong `$userPath` không còn được bảo đảm ở vai trò một argument.

Đừng thay bằng:

```powershell
# Cũng không phải cách đúng:
# & $line
```

Toán tử `&` không tự tách một chuỗi chứa executable và mọi arguments theo quy tắc shell; nó dùng chuỗi như **tên command**.

**Sửa ở cấu trúc dữ liệu:** có `$exe` riêng và `@args` riêng.

## 30. `Start-Process -ArgumentList`: cần hiểu hợp đồng thật

PowerShell:

```powershell
Start-Process -FilePath $exe -ArgumentList $args -Wait
```

không nên được xem máy móc như một API **argv array giữ nguyên từng phần tử**. Tài liệu PowerShell cho biết `-ArgumentList` nhận string array nhưng các phần tử có thể được **nối lại thành một chuỗi** phân cách bằng dấu cách ở cách triển khai phù hợp.

Nếu dữ liệu chứa khoảng trắng, empty argument hoặc embedded quote, cần kiểm tra quoting theo **PowerShell version, OS và executable**.

Khi không cần quản lý process lifecycle đặc biệt, `& $exe @args` thường dễ hiểu hơn. Khi cần per-child environment và working directory, cân nhắc `.NET ProcessStartInfo.ArgumentList` hiện đại với `UseShellExecute=false`.

## 31. PowerShell 7.3+ và native argument passing

Từ PowerShell 7.3, biến preference:

```powershell
$PSNativeCommandArgumentPassing
```

có những chế độ như:

- `Legacy`.
- `Standard`.
- `Windows`.

Trên Windows, chế độ `Windows` có fallback tương thích với một số executable/extension như `.cmd`/`.bat`; `Standard` và `Legacy` có những hành vi khác đối với empty arguments và embedded quotes.

### Điều phải hiểu

Việc chọn chế độ phù hợp giúp PowerShell chuyển arguments đến **native executable** đúng hơn, nhưng **không tắt parser CMD** nếu đích là batch hoặc bạn cố tình chạy `cmd.exe /c` với một command string động.

Không sửa global preference một cách mù quáng để “chống injection”; ưu tiên kiến trúc không cần parse lại dữ liệu.

## 32. Stop-parsing `--%` không phải lớp bảo mật

PowerShell trên Windows có stop-parsing token:

```text
--%
```

Nó ảnh hưởng một số bước parsing của PowerShell khi gọi native commands trong bối cảnh được hỗ trợ.

**Không coi nó là cơ chế bảo vệ chung**:

- CMD vẫn parse command text nếu bạn gọi `cmd /c`.
- Các giá trị `%ENVVAR%` có quy tắc xử lý riêng.
- Nội suy biến PowerShell sau token không hoạt động như trước token.
- Hành vi thay đổi theo platform/ngữ cảnh.
- Một chương trình đích vẫn có parser argument riêng.

Đối với input động, nên chuyển **giá trị thật** cho executable bằng API có ranh giới rõ, không cố làm parser ngừng hiểu toàn bộ command text.

## 33. Quoting không thay thế mô hình code/data

Giả sử developer muốn “sửa” một command string bằng cách tự thêm dấu quote quanh input. Điều đó có thể giải quyết **một trường hợp khoảng trắng**, nhưng chưa đủ cho:

- Dấu quote **nằm trong input**.
- Command substitution ở shell tương ứng.
- Percent/delayed expansion trong CMD.
- Một lượt parse bổ sung qua `cmd /c`, `call`, `sh -c`.
- Truyền tới executable có parser argument đặc thù.
- Newline hoặc chuỗi rỗng.
- Trường hợp shell ngoài và shell trong có luật quote khác nhau.

### Kết luận

Quoting/escaping là kiến thức cần cho shell scripts tĩnh hoặc những giao thức thật sự yêu cầu command text. Nhưng với API gọi process từ ứng dụng, hãy **loại shell parser thừa** thay vì cố bao mọi dữ liệu bằng một chuỗi quote nhiều tầng.

## 34. Có bao giờ được dùng shell với dữ liệu không tin cậy?

Có trường hợp cần dùng cú pháp shell nhưng vẫn có thể **giữ command template tĩnh và truyền dữ liệu qua positional parameter** theo API shell phù hợp.

Ví dụ POSIX sh với command text **không đổi**:

```sh
sh -c 'printf "%s\n" "$1"' safe-shell 'Annual plan & notes.csv'
```

Ý nghĩa:

- String `printf "%s\n" "$1"` là **shell code tĩnh** do ứng dụng kiểm soát.
- `safe-shell` trở thành `$0` bên trong shell con.
- Giá trị `Annual plan & notes.csv` trở thành `$1`.
- `"$1"` được shell trích dẫn để giữ là một argument của `printf`.

### Giới hạn quan trọng

- Chỉ phù hợp khi API thật sự chuyển các argument riêng cho shell như ví dụ.
- Không dùng một user string để thay **nội dung sau `-c`**.
- Nếu code tĩnh dùng `eval "$1"` hoặc `sh -c "$1"` lần nữa, bảo vệ bị phá.
- Nếu command được gọi bên trong tự parse giá trị như script, query hay option thì còn rủi ro tầng đó.
- CMD `/c` **không có giao diện positional argv tương đương hoàn toàn** cho mọi cách lồng CMD.

**Direct executable hoặc API vẫn là lựa chọn ưu tiên** khi không cần shell operators.

## 35. Khi bắt buộc dùng `sh -c`, đừng xây code từ dữ liệu

Trường hợp đã được kiểm soát:

```python
import subprocess

user_value = "Annual plan & notes.csv"

result = subprocess.run(
    ["sh", "-c", 'printf "%s\\n" "$1"', "safe-shell", user_value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)
```

Đây là ví dụ dành cho môi trường POSIX có `sh`. **Shell code là hằng số**, giá trị user trở thành một positional argument.

Nhưng nếu mục tiêu chỉ là in text, Python `print(user_value)` đơn giản hơn. Đoạn code này nhằm chứng minh ranh giới, không khuyến khích dùng shell cho tác vụ có API tương đương.

### Chỗ không được làm

```text
sh -c <user_value>
```

hoặc:

```text
sh -c "printf ... " + <user_value>
```

khi giá trị chưa tin cậy. Các biến ở vị trí **shell source code** là nguyên nhân cốt lõi của injection.

## 36. `--` và option injection: một rủi ro khác

Giả sử app gọi trực tiếp:

```text
tool + [userValue]
```

Không có shell, nên dấu `&` không bị shell diễn giải. Nhưng nếu `userValue` bắt đầu bằng `-` và tool hiểu nó là option, chức năng tool có thể đổi.

Đây là **argument/option injection**, không phải shell command injection.

### Ví dụ cách phòng vệ của tool có hỗ trợ

Trên các tiện ích như GNU `grep`, thông thường:

```sh
grep -F -- 'pattern-starting-with-a-dash' file.txt
```

`--` báo kết thúc options cho parser của tool nếu nó hỗ trợ. Với một pattern bắt đầu bằng `-`, một mẫu thường rõ hơn là dùng option nhận giá trị cụ thể:

```sh
grep -F -e '-n' -- file.txt
```

### Giới hạn

- **Không phải mọi CLI đều hỗ trợ `--`.**
- Một số tool dùng cú pháp `/option` thay vì `-option`.
- Có tool tiếp tục diễn giải nội dung của một argument như lệnh riêng.
- Một path có tên `-` có thể được tool coi là stdin/stdout sentinel.
- `--` không phải biện pháp kiểm soát authorization đối với path.

Cần đọc **hợp đồng của executable đích**, không áp một công thức POSIX cho mọi chương trình Windows.

## 37. Đối số có thể chứa một ngôn ngữ khác

Ngay cả khi truyền argv đúng, giá trị của argument có thể là:

- SQL query.
- Regular expression.
- Tên resource có cú pháp path traversal.
- Biểu thức template.
- Script hoặc code.
- Git refspec/pathspec.
- Tùy chọn build-tool chấp nhận expression.
- Nội dung cấu hình khiến tool chạy subprocess.

Ví dụ một tool nhận option `--script` và đánh giá giá trị như code. Khi đó dữ liệu nằm trong một argument riêng **vẫn có thể là code đối với tool đích**.

### Quy tắc tầng sau

Tách argv giúp tránh **shell parse ngoài ý muốn**, nhưng phải tiếp tục hỏi: “Đích có phân tích nội dung argument như một ngôn ngữ khác không?”

Nếu có, dùng parameterization/API của **ngôn ngữ đích** hoặc cấm chức năng đó khi không cần, thay vì chỉ thêm quote ở tầng shell.

## 38. Regex injection và dữ liệu pattern

Một giá trị người dùng nhập được đưa vào:

```text
grep <pattern>
```

ngay cả khi đã dùng argv array, ký tự như `.` hoặc `*` có thể mang nghĩa **regular expression** thay vì literal text.

Nếu mục tiêu là tìm chuỗi chính xác, tool hỗ trợ fixed-string mode có thể phù hợp:

```sh
grep -F -e 'a.b' -- file.txt
```

hoặc dùng API tìm substring của ngôn ngữ lập trình.

### Phân biệt ba vấn đề

1. **Shell injection**: input được shell diễn giải thành command syntax.
2. **Option injection**: input được CLI parser diễn giải thành options.
3. **Pattern injection**: input được engine biểu thức/regex diễn giải thành cú pháp pattern.

Không coi việc sửa vấn đề thứ nhất đồng nghĩa tự sửa cả hai vấn đề còn lại.

## 39. Đường dẫn không tin cậy và directory traversal

Giả sử API chỉ cho phép đọc file trong `/srv/reports`, nhưng user gửi:

```text
../private/secret.txt
```

Nếu app gọi executable bằng argv list, shell command injection đã được tránh. Tuy nhiên path có thể trỏ ra ngoài workspace.

### Biện pháp riêng

- Đặt root directory được phép từ cấu hình đáng tin.
- Chuẩn hóa path bằng API filesystem.
- Kiểm tra quan hệ **theo thành phần đường dẫn**, không dùng substring.
- Xác định policy đối với symlink và đường dẫn tuyệt đối.
- Kiểm tra quyền và identity của child.
- Hạn chế việc tool tự xử lý `..`, link hoặc glob theo contract của nó.
- Với hệ đa người dùng, xét race giữa kiểm tra và sử dụng.

**Cwd không phải sandbox.** Đặt child `cwd=/srv/reports` không ngăn nó mở file bên ngoài nếu process có quyền truy cập.

## 40. Chọn executable bằng allowlist, không để user đặt tên lệnh

Một service có ba hành động hợp lệ:

```text
validate
summarize
export
```

Thay vì nhận trực tiếp tên executable:

```text
requestedCommand = HTTP query parameter
```

hãy map **action ID** sang lời gọi đã được code phê duyệt:

```python
ACTIONS = {
    "validate": ["/opt/tools/report-tool", "--validate"],
    "summarize": ["/opt/tools/report-tool", "--summary"],
    "export": ["/opt/tools/report-tool", "--export"],
}

action = request_action
base_argv = ACTIONS.get(action)

if base_argv is None:
    raise ValueError("Unsupported action")

argv = [*base_argv, "--input", approved_input_path]
```

Bản thân `approved_input_path` vẫn cần validation/authorization; tool có thể cần `--` hoặc option riêng để phân biệt argument.

### Tại sao enum tốt hơn regex lệnh?

Bạn không phải cho user tự chọn một executable hợp lệ theo syntax rồi mới hy vọng nó không gây hại; **chức năng được phép đã là một tập nhỏ do ứng dụng thiết kế**.

## 41. `PATH` và executable hijacking

Một lời gọi:

```python
subprocess.run(["report-tool", "--check"])
```

có thể cần runtime/OS tìm file `report-tool` theo cơ chế PATH và platform cụ thể.

Nếu PATH có directory writable bởi actor không tin cậy, một file cùng tên có thể được tìm và chạy thay cho executable bạn dự định.

### Giảm rủi ro

1. Dùng executable path **tuyệt đối** do cấu hình đáng tin cung cấp.
2. Kiểm tra file là executable và directory cha có quyền phù hợp.
3. Pin version/hash/signature khi policy yêu cầu.
4. Đừng đặt `.` hoặc entry rỗng không chủ đích lên đầu PATH.
5. Không nhận PATH từ request để mở rộng phạm vi tìm lệnh.
6. Không chỉ dựa vào `where.exe`/`which` để xác nhận **mức độ tin cậy**.
7. Khi cần chạy tool bằng tên ngắn, hiểu command resolution của runtime/OS.

Đường dẫn tuyệt đối làm rõ file cần chạy nhưng **không cấp sandbox** cho quyền của process đó.

## 42. Environment của child cũng là đầu vào cần kiểm soát

Environment có thể ảnh hưởng mạnh tới tool:

```text
PATH
HOME
TMPDIR
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
NODE_OPTIONS
JAVA_TOOL_OPTIONS
GIT_CONFIG_*
```

Tùy tool/platform, những biến này có thể đổi executable/library được nạp, config được đọc hoặc hành vi runtime.

### Mẫu suy nghĩ đúng

- `env=None`: thường kế thừa environment của parent.
- `env=customMap`: trong nhiều API nghĩa là **thay environment cấp cho child**, không phải tự động overlay.
- `env=copy+overlay`: tiện lợi, nhưng có thể lộ secret hoặc config không cần thiết.
- `env=allowlist`: giới hạn dữ liệu chuyển cho child, nhưng phải đủ các biến hệ thống/runtime cần thiết.

Không cố dùng shell command động như:

```text
export VAR=<input>; tool ...
```

để thay cho cơ chế `env` của API spawn.

## 43. Cwd và symlink có thể làm thay đổi ranh giới tin cậy

Trong các ứng dụng nhận workspace từ user, việc đặt:

```text
cwd = /srv/jobs/user-42
```

không bảo đảm mọi file path child dùng nằm trong workspace:

- Path tuyệt đối vẫn có thể trỏ nơi khác.
- `../` có thể đi lên thư mục cha.
- Symlink có thể trỏ ra ngoài.
- Tool có thể truy cập HOME, cache hoặc config.
- Worker có thể có quyền đọc rộng hơn dự kiến.
- Kiểm tra path trước spawn có thể gặp race.

### Chính sách cần có

- Dùng directory workspace được tạo và sở hữu theo contract.
- Chạy child với identity/quyền tối thiểu.
- Dùng sandbox/container nếu chạy code không tin cậy.
- Xác định chính sách đối với symlink.
- Dùng descriptor-based APIs nếu cần bảo vệ chống TOCTOU.
- Không chỉ lấy `startswith("/srv/jobs")` làm ranh giới quyền.

Cwd chỉ là **ngữ cảnh giải quyết đường dẫn tương đối**, không thay authorization.

## 44. Tên file và Unicode: không ép dữ liệu vào whitelist quá hẹp

Đầu vào hợp lệ có thể là:

```text
Báo cáo tháng 12.csv
A&B-summary.txt
notes (final).md
résumé.txt
```

Một “giải pháp” là chỉ cho chữ Latin ASCII và số, nhưng làm vậy có thể phá tính năng hợp lệ của người dùng mà không giải quyết các vấn đề khác như executable selection, option injection và path traversal.

### Giải pháp theo tầng

- Dùng **argv array** để bảo toàn giá trị argument thay vì tự shell-escape.
- Dùng API path để phân tích đường dẫn và kiểm tra vùng được phép.
- Dùng encoding Unicode phù hợp với runtime/OS.
- Dùng rule nghiệp vụ có mục đích (ví dụ extension, file size, workspace).
- Kiểm tra executable/tool parser có hỗ trợ tên Unicode không.
- Không chuẩn hóa/biến đổi tên file theo cách làm hai tên khác nhau trở thành một mà không kiểm soát collision.

**Validation đúng là kiểm tra hợp đồng, không phải cắt bỏ mọi ký tự lạ để vừa command string.**

## 45. Dấu xuống dòng cũng là dữ liệu

Một số hệ Unix-like cho phép tên file chứa dấu xuống dòng. Input JSON hoặc text nhiều dòng là hoàn toàn bình thường. Nhưng trong shell source, newline có thể là **ranh giới command**.

Nếu bạn ghép nội dung nhiều dòng vào command text, việc quote/line continuation và command separator trở nên đặc biệt phức tạp.

### Cách truyền tốt hơn

- Argument riêng nếu dung lượng và executable hỗ trợ.
- `stdin` theo protocol rõ.
- File dữ liệu theo định dạng/encoding xác định.
- API trực tiếp nếu chỉ cần xử lý text.

Không sử dụng lệnh `echo` để vận chuyển tùy ý byte dữ liệu qua nhiều shell: `echo` có sự khác biệt về escape/newline giữa các implementation và shell.

## 46. `stdin` là kênh dữ liệu, nếu đích hỗ trợ

Một executable có giao diện đọc dữ liệu từ stdin có thể nhận text mà không cần đưa toàn bộ nội dung vào command line.

Python:

```python
import subprocess

payload = "Annual plan & notes.csv\nSecond line"

completed = subprocess.run(
    ["/opt/tools/report-tool", "--stdin"],
    input=payload,
    text=True,
    capture_output=True,
    check=False,
)
```

Đây là **mẫu giả định**, chỉ phù hợp khi tool thực sự hỗ trợ `--stdin` và format dữ liệu như bạn dùng.

### Cần kiểm tra

- Giao thức input: JSON, text, binary, newline framing?
- Encoding của stdin/stdout.
- Giới hạn kích thước và memory use.
- Cách tool báo lỗi parse.
- Việc child có mở terminal để hỏi người dùng không.
- Không log payload chứa secret.

**Stdin là data channel** khi tool dùng nó làm dữ liệu. Nếu tool lại lấy dữ liệu đó rồi `eval` như shell code, rủi ro quay lại ở tầng bên trong.

## 47. File dữ liệu có thể phù hợp cho input dài

Khi nội dung lớn hoặc có cấu trúc, một file input được tạo bằng API có thể giúp:

- Tránh giới hạn độ dài command line.
- Giữ Unicode/bytes theo encoding được chọn.
- Tách dữ liệu khỏi shell source.
- Cho phép process đọc theo streaming.
- Có log/quy trình kiểm tra rõ ràng.

### Phải quản lý file an toàn

- Tạo trong directory do ứng dụng kiểm soát.
- Đặt permission phù hợp, nhất là với secret.
- Dùng tên không dễ đoán hoặc API tạo file an toàn.
- Cân nhắc symlink race, overwrite và cleanup.
- Truyền **đường dẫn file** cho executable qua argv riêng.
- Không chuyển file dữ liệu thành `.sh`, `.cmd` rồi thực thi.
- Không dùng một thư mục world-writable thiếu kiểm soát cho output đặc quyền.

File tạm chỉ giúp giữ dữ liệu tách code **nếu công cụ đích đọc nó như dữ liệu**.

## 48. Không nhận lệnh trực tiếp từ một cấu hình không tin cậy

Một số ứng dụng có setting:

```text
postProcessCommand = "..."
```

và chạy nội dung ấy sau khi xử lý file. Nếu user có thể sửa setting, bạn đang trao cho họ **khả năng điều khiển thực thi lệnh**.

### Nếu thực sự cần extension point

- Chỉ cho các plugin/action đã được cài đặt và phê duyệt.
- Cấu hình bằng ID/enum thay vì arbitrary shell source.
- Ràng buộc identity, filesystem, network, resource limits.
- Audit người có quyền chỉnh cấu hình.
- Giới hạn secret chuyển cho plugin.
- Phân biệt chức năng do admin chủ động cài với dữ liệu do user submit.

Đôi khi khả năng chạy command tùy ý là tính năng có chủ đích của một công cụ phát triển. Khi đó nó phải được coi là **quyền thực thi code** với sự cách ly thích hợp, không quảng bá như một input “an toàn sau regex”.

## 49. CI/CD: tên branch và PR có thể là input không tin cậy

Trong CI, nhiều giá trị đến từ Git hoặc hệ thống quản lý mã nguồn:

```text
branch name
pull request title
commit message
artifact name
repository path
```

Một workflow có thể dùng giá trị ấy để đặt tên artifact hoặc chọn bước build.

### Cạm bẫy

```text
runner shell command = "deploy --branch " + branchName
```

nếu `branchName` được đưa trực tiếp vào shell source.

### Cách làm

1. Chuyển các giá trị thành **environment hoặc dữ liệu** qua cơ chế job variable mà runner hỗ trợ.
2. Trong step, dùng argument list/API nếu có.
3. Không dùng dynamic shell command cho build/deploy.
4. Với script shell tĩnh, quote đúng **biến dữ liệu** ở đúng tầng.
5. Giới hạn quyền/token đặc biệt cho builds từ nguồn không tin cậy.
6. Không chạy workflow có quyền phát hành từ nội dung PR chưa được phê duyệt.
7. Giữ log và artifact name theo hợp đồng, không để dữ liệu điều khiển executable.

Quyền của CI token thường quan trọng **hơn một ký tự shell**: command injection trong job được cấp secret/deploy permission có hậu quả nghiêm trọng hơn job sandbox hạn chế.

## 50. Khi shell script là sản phẩm chính

Không phải mọi shell script đều phải được thay bằng Python/Go. Bash/CMD/PowerShell vẫn phù hợp cho automation. Điểm mấu chốt là **viết command structure trong source code tĩnh** và chuyển data như data.

Trong Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

input_path=$1

# report-tool phải là executable tin cậy và hỗ trợ --input.
"/opt/tools/report-tool" --input "$input_path"
```

Ở đây `"$input_path"` giữ là một argument ở tầng Bash. Script không làm:

```bash
# Anti-pattern:
# eval "/opt/tools/report-tool --input $input_path"
```

### Giới hạn

- `"$input_path"` không ngăn option injection nếu đặt ở vị trí tool hiểu là option.
- File path vẫn cần authorization.
- Bash `set -e` không phải hệ thống xử lý lỗi hoàn chỉnh; phải hiểu exception/context.
- `report-tool` có thể xử lý input và tự chạy chương trình khác.
- Shell script vẫn cần quote các variables trong các thao tác như `cp`, `find`, `rm`, loops.

Vì vậy, **shell code tĩnh + argument quoted đúng nơi** tốt hơn **dynamic shell source**, nhưng không miễn trách nhiệm kiểm tra nghiệp vụ.

## 51. Tránh `eval`, `source` và command substitution động

Trong shell:

```bash
eval "$userInput"
```

cho phép input trở thành **code shell**.

Tương tự, nếu bạn lưu dữ liệu vào file rồi:

```bash
source "$userControlledFile"
```

thì bạn thực thi **nội dung file như code**, không chỉ đọc dữ liệu.

Command substitution:

```bash
value=$(some-command)
```

là cơ chế chạy một command đã được tác giả xác định; không nên tạo `some-command` bằng cách ghép dữ liệu không tin cậy rồi truyền vào `eval`.

### Thay thế

- Parse JSON bằng JSON parser.
- Parse key-value bằng format có kiểm soát.
- Truyền dữ liệu qua env/argv/stdin hoặc file.
- Dùng function/command được chọn từ allowlist.
- Không tạo source shell tạm từ dữ liệu người dùng.

**Đổi hình thức lưu từ string sang file không giúp an toàn nếu bước tiếp theo vẫn thực thi file như shell code.**

## 52. CMD batch: `%1`, `%*` và `call` cần xem kỹ

Một batch có thể nhận arguments:

```bat
@echo off
echo First argument: %1
```

Nhưng trong batch, `%1`, `%~1`, `%*`, percent expansion, delayed `!VAR!`, `call` và nhóm câu lệnh `(...)` có ngữ nghĩa phức tạp hơn một API argv thông thường.

### Rủi ro nổi bật

- `call` có thể tạo thêm một lượt expansion.
- `cmd /c` có thể parse command text thêm lần nữa.
- Dấu `%` có thể là variable expansion.
- Dấu `!` có thể bị xử lý khi delayed expansion bật.
- Dấu `&`, `|`, `>` có thể biến thành syntax nếu xuất hiện ở vị trí không được bảo vệ.
- Quote escaping phụ thuộc ngữ cảnh.
- Batch có thể gọi tiếp một executable hoặc batch khác.

**Không nhận input bất kỳ vào một batch rồi nghĩ `"%1"` luôn bảo toàn hoàn toàn dữ liệu.** Với wrapper legacy, cần xác định các giá trị hợp lệ và test end-to-end hoặc chuyển sang giao thức file/stdin.

## 53. Quá nhiều shell lồng nhau là dấu hiệu cần thiết kế lại

Một đường gọi phức tạp:

```text
Web app
  → Python subprocess shell=True
    → cmd.exe /c
      → launcher.cmd
        → call helper.cmd
          → tool.exe
```

Mỗi tầng có thể:

- Parse hoặc expand text.
- Thay cwd và env.
- Tìm executable trên PATH.
- Truyền tiếp dữ liệu sai ranh giới.
- Che exit code của tầng dưới.
- Ghi log chứa argument/secret.
- Mở rộng quyền nếu chạy qua service account mạnh.

### Câu hỏi điều tra

1. Tầng nào thực sự **cần** shell?
2. Có binary `.exe` để gọi trực tiếp không?
3. Wrapper đặt biến/logic gì không thể bỏ?
4. Dữ liệu user đi qua bao nhiêu lần expansion?
5. Có thể dùng file/stdin thay cho command text ở chỗ nào?
6. Exit code và stderr có được truyền đúng lên caller không?
7. Có thể kiểm thử bằng một argv observer vô hại không?

Một thiết kế ít tầng parse hơn thường dễ **bảo mật, đọc hiểu và bảo trì** hơn.

## 54. Không viết “shell escape” chung cho mọi OS

Cùng một dấu nháy không có nghĩa giống nhau:

| Tình huống | Điểm dễ nhầm |
| --- | --- |
| Bash/POSIX single quotes | Ngăn expansion theo quy tắc POSIX, nhưng dấu `'` trong dữ liệu cần cách biểu diễn đúng. |
| PowerShell single quotes | Là literal string trong PowerShell, không phải cú pháp CMD. |
| CMD double quotes | Có quy tắc riêng và tương tác với `%`, `!`, `^`, block. |
| Windows native argv | OS chuyển command line string cho process, runtime đích phân tích theo quy tắc riêng. |
| `cmd /c` từ PowerShell | PowerShell parse trước, rồi CMD parse sau. |
| `.cmd` qua Python/Node | Batch parser có thể tham gia dù caller có mảng arguments. |

Đừng viết một hàm `escapeShell(s)` rồi dùng cho mọi shell/OS/version. Nếu bắt buộc phải serialize command text, phải **chọn đúng parser và test chính đường gọi đó**, ưu tiên thư viện đã được kiểm chứng cho ngữ cảnh cụ thể.

## 55. Chống lỗi bằng kiểm thử argv thực nhận

Một cách kiểm tra tốt là **dùng executable quan sát arguments**, không chạy công cụ thật với input có thể gây tác dụng phụ.

Python observer:

```python
import json
import sys

print(json.dumps(sys.argv[1:], ensure_ascii=False))
```

Nếu có một môi trường Python tin cậy, caller có thể chuyển những giá trị thử nghiệm qua API argv và so mảng nhận được với mảng gốc.

### Các trường hợp cần thử

- String rỗng.
- Một string có khoảng trắng.
- Dấu quote đôi và quote đơn.
- Dấu `&`, `|`, `;`, `<`, `>`.
- Dấu `%` và `!`.
- Đường dẫn Windows có dấu `\` cuối.
- Unicode tiếng Việt.
- String bắt đầu bằng `-`.
- Giá trị dài sát giới hạn được công cụ hỗ trợ.

**Không lấy kết quả từ `.exe` observer để suy `.cmd` wrapper dùng đúng cùng cách parse.** Với batch, cần bài test riêng ở đường gọi thực.

## 56. Lab 1 — Nhận diện dữ liệu và code bằng ví dụ in text

Trong POSIX shell:

```sh
printf '%s\n' 'A;B'
printf '%s\n' A; printf '%s\n' B
```

### Câu hỏi

1. Câu nào in đúng một argument `A;B`?
2. Câu nào chạy hai command?
3. Dấu `;` tự nó có nguy hiểm không?

**Đáp án:** Câu đầu in một argument literal. Câu thứ hai chạy hai command, do shell nhận `;` làm syntax. Ký tự `;` không nguy hiểm tự thân; nguy cơ xuất hiện khi nó nằm trong **command source được parse**.

## 57. Lab 2 — Python giữ nguyên đối số bất kỳ

Lab này dùng Python interpreter hiện tại, không gọi command bên ngoài:

```python
import subprocess
import sys

values = [
    "",
    "two words",
    "A&B",
    "x|y",
    "%PATH%",
    "quote\"inside",
    "Tệp tiếng Việt",
]

probe = "import json,sys; print(json.dumps(sys.argv[1:],ensure_ascii=False))"

result = subprocess.run(
    [sys.executable, "-c", probe, *values],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
)

print(result.stdout)
```

### Quan sát

- Các phần tử vẫn tách biệt.
- Dấu `&`, `|` không tự kích hoạt command khi đi qua native executable trực tiếp.
- `%PATH%` không bị CMD mở rộng nếu không có CMD ở giữa.
- Chuỗi rỗng và embedded quote có thể được quan sát rõ.
- Kết quả vẫn phụ thuộc cách runtime xử lý native arguments theo OS; Python hiện đại có cơ chế truyền phù hợp với chính Python đích.

Bài lab chỉ in JSON ra stdout, không sửa file hệ thống.

## 58. Lab 3 — Node.js quan sát argv của child

Trong Node.js:

```javascript
const { spawnSync } = require("node:child_process");

const values = ["", "two words", "A&B", "%PATH%", "Tệp tiếng Việt"];

const code = "console.log(JSON.stringify(process.argv.slice(1)))";

const child = spawnSync(
  process.execPath,
  ["-e", code, ...values],
  { shell: false, encoding: "utf8" }
);

if (child.error) throw child.error;
if (child.status !== 0) throw new Error(child.stderr);

console.log(child.stdout);
```

**Câu hỏi:** Có cần tự thêm quote quanh `"two words"` khi dùng `spawnSync(file,args)` không?

**Đáp án:** Thông thường không; runtime nhận mỗi phần tử của mảng args và xây lời gọi native thích hợp. Tự đưa dấu quote như một phần dữ liệu có thể làm chương trình đích nhận **thêm ký tự quote** ngoài ý định.

Lưu ý đặc điểm Node `-e` và `process.argv` được dùng để quan sát; nếu runtime version khác, xác minh vị trí chỉ số thay vì suy từ một output.

## 59. Lab 4 — Phân biệt option injection bằng bảng

Cho một executable `tool` có contract:

```text
tool --input FILE
tool --mode MODE
```

User có thể điều khiển tên file.

| Input | Shell injection đã tránh nếu argv đúng? | Còn điều cần xét |
| --- | --- | --- |
| `report.csv` | Có | File có thuộc workspace được phép không? |
| `monthly report.csv` | Có | Có được giữ một argument không? |
| `-help` | Có | Tool có coi đây là option/switch không? |
| `../secrets.txt` | Có | Path traversal/authorization. |
| `A&B.csv` | Có | Có batch/shell wrapper parse lại không? |
| `input.json` | Có | Tool có tự parse JSON như code không? |

**Kết luận:** Tránh shell injection là cần thiết nhưng **không đủ**. Hợp đồng của tool và authorization vẫn quyết định an toàn.

## 60. Lab 5 — Mô phỏng action allowlist trong Python

Không cần gọi executable thật:

```python
ACTIONS = {
    "validate": ("report-tool", "--validate"),
    "preview": ("report-tool", "--preview"),
}

def plan_action(action: str, file_path: str) -> list[str]:
    prefix = ACTIONS.get(action)
    if prefix is None:
        raise ValueError("Unsupported action")

    return [*prefix, "--input", file_path]

print(plan_action("preview", "Annual plan & notes.csv"))
```

### Điểm học được

- User chọn **ID hành động đã được phép**, không chọn command tùy ý.
- Dữ liệu filename giữ là một phần tử.
- Đoạn code chỉ tạo kế hoạch argv, **không thực thi chương trình**.
- File path và executable path trong ứng dụng thật vẫn phải được kiểm tra.
- Mỗi option được build bằng code đáng tin.

Đây là một cách thiết kế API nghiệp vụ để giảm cả command-selection risk và lỗi ghép chuỗi.

## 61. Lab 6 — Quan sát CMD parse một command text tĩnh

Trong **CMD**:

```cmd
echo ALPHA & echo BETA
```

Quan sát hai dòng xuất hiện. Trong PowerShell trên Windows:

```powershell
$text = 'echo ALPHA & echo BETA'
& $env:ComSpec '/d' '/c' $text
```

PowerShell chỉ giữ một **string literal**. CMD con phân tích nội dung và thực hiện hai `echo`.

### Bài học

Dấu quote ở **PowerShell** không ngăn CMD parser chạy, vì `/c` yêu cầu CMD xử lý **command source**. Đây là ví dụ vô hại giải thích vì sao không được ghép dữ liệu chưa tin cậy vào command text.

Không dùng ví dụ này như mẫu triển khai ứng dụng; ứng dụng muốn in text thì dùng API/log trực tiếp.

## 62. Lab 7 — Chọn kênh truyền dữ liệu cho ba bài toán

### Tình huống A: In một đoạn text lên giao diện

**Giải pháp:** Dùng API string/output của ngôn ngữ, không gọi shell `echo` qua process.

### Tình huống B: Chạy compiler với đường dẫn source file

**Giải pháp:** Chọn compiler executable tin cậy; truyền source path thành **một argument**; kiểm tra path và options theo compiler contract.

### Tình huống C: Chuyển JSON nhiều dòng cho một công cụ

**Giải pháp:** Dùng `stdin` hoặc file JSON đã được tạo an toàn **nếu tool hỗ trợ**; không ghép JSON vào `sh -c`, `cmd /c` hay `-Command`.

### Tình huống D: Người dùng chọn chức năng “validate” hoặc “preview”

**Giải pháp:** Dùng enum/allowlist ánh xạ sang executable cố định và arguments cố định; không dùng giá trị làm tên shell command.

### Tình huống E: Phải gọi `.cmd` legacy trên Windows

**Giải pháp:** Review wrapper, giới hạn hợp đồng input, dùng dữ liệu qua file/stdin nếu có thể và test ở đúng phiên bản CMD/Windows; không coi quote thủ công là phép màu.

## 63. Ma trận chẩn đoán nhanh

| Triệu chứng | Giả thuyết | Hướng xử lý |
| --- | --- | --- |
| Path có dấu cách bị chia. | Ghép command string hoặc serializing argv sai. | Truyền executable + argument list. |
| Input `A&B` tạo nhiều lệnh. | CMD parse input thành command source. | Không dùng `cmd /c` với dữ liệu động. |
| Input `A;B` thay đổi luồng lệnh. | POSIX shell coi `;` là separator. | Dùng API/argv, tránh `sh -c` động. |
| `%NAME%` bị thay khi qua batch. | CMD percent expansion. | Bỏ CMD layer hoặc đổi kênh dữ liệu. |
| `!` bị biến đổi trong batch. | Delayed expansion. | Review `setlocal`/`/v`, test wrapper. |
| `--%` không giải quyết lỗi batch. | Stop parser PowerShell không tắt CMD. | Tránh parse lại, chọn executable direct. |
| `shell=False` nhưng `.cmd` vẫn lỗi. | Batch được CMD xử lý theo ngữ cảnh Windows. | Test batch riêng hoặc gọi binary thực. |
| `Start-Process -ArgumentList` mất empty arg. | Join/quoting semantics của cmdlet. | Dùng `&` hoặc .NET `ArgumentList` phù hợp. |
| Giá trị bắt đầu `-` đổi chức năng tool. | Option injection tại executable. | Xem `--`, option `-e`, contract của tool. |
| `../file` đọc ra ngoài workspace. | Path traversal/authorization. | Kiểm tra path root, symlink, identity. |
| App chạy executable lạ cùng tên. | PATH hijacking. | Pin executable path và provenance. |
| CI chỉ lỗi ở PR từ fork. | Dữ liệu PR được ghép vào shell command có secret. | Cố định command, giảm quyền CI, data channel. |
| Tool chạy được nhưng output ghi sai chỗ. | Cwd hoặc relative path khác. | Chỉ định cwd/output path bằng API. |
| Tool trả code 2 nhưng job báo success. | Wrapper che exit status. | Truyền status qua từng process. |
| Log lộ token. | Dump env/argv hoặc in command dynamic. | Log metadata đã redact, giới hạn secret. |
| Input Unicode lỗi. | Encoding/launcher mismatch. | Dùng API Unicode/byte protocol phù hợp. |
| File name hợp lệ bị regex từ chối. | Validation dựa trên nhu cầu shell escaping. | Tách argv; validate theo nghiệp vụ. |
| Command string dài quá giới hạn. | Nhét dữ liệu lớn vào argv/shell. | Chuyển sang stdin/file dữ liệu. |
| `which` thấy command nhưng chạy sai. | Alias/shim/PATH khác, file bị thay. | Kiểm tra source thực và permission. |
| Exception khi spawn bị coi là exit=1. | Nhầm lỗi tạo process và lỗi ứng dụng. | Tách exception/exit/timeout rõ. |

## 64. Bài tập tự kiểm tra

### Bài 1 — Dữ liệu không tin cậy

**Hỏi:** Dữ liệu đọc từ database có tự trở thành tin cậy để nối vào command string không?

**Đáp án:** Không. Nguồn đầu tiên của dữ liệu và quyền ai được sửa nó mới quyết định trust boundary.

### Bài 2 — Command string

**Hỏi:** Khác biệt chính giữa `run("tool " + input, shell=True)` và `run([tool,input], shell=False)`?

**Đáp án:** Mẫu đầu đưa dữ liệu vào shell source; mẫu sau truyền executable và một argument riêng khi đích là native executable trực tiếp.

### Bài 3 — Ký tự `&`

**Hỏi:** `&` trong tên file luôn nguy hiểm?

**Đáp án:** Không. Nó hợp lệ như dữ liệu; chỉ nguy hiểm nếu được parser shell hiểu thành syntax hoặc tool đích có nghĩa riêng.

### Bài 4 — PowerShell `Invoke-Expression`

**Hỏi:** Có nên dùng `Invoke-Expression` để chạy path executable có dấu cách?

**Đáp án:** Không. Dùng `& $exe @args` khi phù hợp.

### Bài 5 — Python

**Hỏi:** API nào nên dùng để gọi native `.exe` với arguments tách biệt?

**Đáp án:** `subprocess.run([exe, arg1, arg2], shell=False, ...)` hoặc API subprocess tương đương.

### Bài 6 — Windows batch

**Hỏi:** `shell=False` bảo đảm file `.cmd` không bị CMD parse?

**Đáp án:** Không. Batch có thể được diễn giải bởi CMD trên Windows theo cơ chế platform/runtime.

### Bài 7 — Node.js

**Hỏi:** `exec(command)` khác `spawn(file,args,{shell:false})` ở đâu?

**Đáp án:** `exec` chạy command string qua shell; `spawn` cho native executable trực tiếp dùng file/args tách biệt.

### Bài 8 — .NET

**Hỏi:** Vì sao nên dùng `ProcessStartInfo.ArgumentList` của .NET hiện đại?

**Đáp án:** Nó biểu diễn từng argument mà không cần tự serialize một chuỗi `Arguments` ghép từ dữ liệu.

### Bài 9 — Java

**Hỏi:** Dùng `new ProcessBuilder(exe, arg)` hay `new ProcessBuilder("sh","-c",exe+" "+arg)`?

**Đáp án:** Ưu tiên mẫu đầu khi gọi executable trực tiếp; mẫu sau tạo tầng shell parse dữ liệu.

### Bài 10 — Go

**Hỏi:** `exec.Command` có tự dùng shell để hiểu `|` và `&&` không?

**Đáp án:** Không. Nó tạo process/argv theo API, không tự parse shell grammar.

### Bài 11 — Quoting

**Hỏi:** Một hàm `escapeShell` chung cho Bash, CMD và PowerShell có đáng tin tuyệt đối không?

**Đáp án:** Không. Parser, quote, expansion và số lượt parse khác nhau.

### Bài 12 — CMD `%`

**Hỏi:** Vì sao `%NAME%` trong input có thể đổi khi qua CMD?

**Đáp án:** CMD có percent-variable expansion, làm text bị diễn giải theo environment.

### Bài 13 — PowerShell `--%`

**Hỏi:** Stop-parsing `--%` có tắt CMD parsing phía sau không?

**Đáp án:** Không. Nó chỉ tác động một phần parsing của PowerShell theo bối cảnh được hỗ trợ.

### Bài 14 — Option injection

**Hỏi:** Dùng argv array có tự ngăn tool hiểu `-help` là option?

**Đáp án:** Không. Cần hợp đồng của CLI, ví dụ `--` nếu hỗ trợ, option nhận giá trị hoặc API khác.

### Bài 15 — Path traversal

**Hỏi:** Đặt cwd vào workspace có bảo đảm path `../private` không truy cập được không?

**Đáp án:** Không. Cwd không phải sandbox; cần kiểm tra path và quyền.

### Bài 16 — Shell code tĩnh

**Hỏi:** Trong `sh -c 'printf "%s\n" "$1"' shell-name "$data"`, shell source có lấy từ dữ liệu user không?

**Đáp án:** Không nếu script string được code giữ tĩnh; `$data` được truyền như positional parameter và dùng có quote.

### Bài 17 — `eval`

**Hỏi:** Vì sao `eval "$userInput"` nguy hiểm?

**Đáp án:** Nó biến một string dữ liệu thành shell code để parser chạy.

### Bài 18 — File dữ liệu

**Hỏi:** Lưu JSON vào file rồi dùng `source file.json` có giữ JSON là dữ liệu không?

**Đáp án:** Không. `source` thực thi nội dung như shell source; phải đọc bằng JSON parser.

### Bài 19 — stdin

**Hỏi:** Dùng stdin luôn an toàn với mọi tool?

**Đáp án:** Không. Chỉ an toàn về ranh giới shell nếu executable xem stdin là data theo protocol; tool vẫn có thể thực thi input như code.

### Bài 20 — Allowlist

**Hỏi:** Chỉ regex executable name gồm chữ và số có đủ để ngăn chạy command trái phép không?

**Đáp án:** Không. Cần giới hạn **chức năng được phép** bằng allowlist/enum và kiểm tra executable.

### Bài 21 — PATH

**Hỏi:** Vì sao dùng tên ngắn `report-tool` vẫn có rủi ro dù argv không bị shell parse?

**Đáp án:** Runtime/OS có thể chọn executable không đúng trên PATH; cần kiểm soát provenance và command lookup.

### Bài 22 — Secret

**Hỏi:** Có nên in toàn bộ argv/env khi debug một job chứa token?

**Đáp án:** Không. Log có thể lộ credential; chỉ ghi metadata cần thiết đã làm sạch.

### Bài 23 — CI

**Hỏi:** Tên branch lấy từ PR có thể nối vào lệnh deploy qua shell không?

**Đáp án:** Không nên. Dùng biến dữ liệu/argv, action cố định và chính sách quyền CI phù hợp.

### Bài 24 — Trường hợp nhiều parser

**Hỏi:** Khi thấy `app → cmd /c → wrapper.cmd → call helper.cmd → tool.exe`, nên làm gì đầu tiên?

**Đáp án:** Vẽ rõ các tầng parse, xác định chỗ dữ liệu trở thành source, thử gọi binary trực tiếp hoặc giao thức dữ liệu riêng và kiểm chứng argv/status end-to-end.

## 65. Checklist triển khai an toàn

- [ ] Đã xác định toàn bộ nguồn input chưa tin cậy?
- [ ] Dữ liệu từ DB, API, tên file và CI variables vẫn được xem là data?
- [ ] Đã xác định shell/command processor nếu có?
- [ ] Có thể **không dùng shell** cho tác vụ này không?
- [ ] Nếu chỉ thao tác file/text/network, đã ưu tiên API chuyên dụng?
- [ ] Đã dùng executable path riêng với argument array?
- [ ] Không dùng `shell=True` chỉ vì tên file chứa khoảng trắng?
- [ ] Không dùng `Invoke-Expression`, `eval` hoặc `sh -c` với command động?
- [ ] Nếu cần shell, command template có cố định và data được truyền riêng không?
- [ ] Trên Windows, đã kiểm tra `.exe` so với `.bat`/`.cmd`?
- [ ] Có tránh CMD percent/delayed expansion trên dữ liệu tùy ý?
- [ ] Có tránh lồng `cmd /c`, `call` không cần thiết?
- [ ] Đã biết PowerShell version và native argument passing mode nếu cần?
- [ ] Không dùng `--%` như “công tắc chống injection”?
- [ ] Đã kiểm tra executable đích có tự diễn giải đối số như code/query không?
- [ ] Đã kiểm tra option injection với argument bắt đầu bằng `-` hoặc `/`?
- [ ] Có dùng `--` hoặc option theo contract thật của tool nếu hỗ trợ?
- [ ] Đã phân biệt path traversal với shell injection?
- [ ] Có kiểm tra root workspace, symlink và permission?
- [ ] Có tránh user chọn arbitrary executable path?
- [ ] Đã dùng enum/allowlist cho danh sách hành động được phép?
- [ ] Có kiểm soát PATH, cwd và environment của child?
- [ ] Có tránh environment không tin cậy như preload/plugin variables?
- [ ] Có giảm quyền/secret cấp cho process con?
- [ ] Có tránh ghi secret vào argv/log/stdout không cần thiết?
- [ ] Có stdin/file data protocol cho input lớn hoặc nhiều dòng?
- [ ] File tạm có được tạo trong directory được kiểm soát?
- [ ] Có xử lý spawn failure, exit code và timeout riêng?
- [ ] Có chính sách thu stdout/stderr và giới hạn kích thước output?
- [ ] Có test empty string, whitespace, quote và metacharacters vô hại?
- [ ] Có test Unicode và Windows backslash/đường dẫn chứa dấu cách?
- [ ] Có test batch wrapper riêng với native executable?
- [ ] Có ghi nhận đúng command/executable cuối và argv thực nhận?
- [ ] Có giới hạn quyền CI đối với dữ liệu từ PR bên ngoài?
- [ ] Có kế hoạch thay kiến trúc nếu không thể giữ ranh giới code/data?

## 66. Tài liệu tham khảo

Khi triển khai, đối chiếu tài liệu **đúng phiên bản runtime, shell và OS**:

1. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): danh sách đối số, `shell`, Windows batch caveats, cwd/env và status.
2. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `exec`, shell options, `.bat`/`.cmd` trên Windows.
3. [Go documentation — `os/exec`](https://pkg.go.dev/os/exec): `exec.Command`, executable lookup và environment.
4. [Java documentation — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): command list, directory, environment và I/O.
5. [.NET documentation — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): `ArgumentList`, `Arguments`, `UseShellExecute`, process creation.
6. [PowerShell — `about_Parsing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): parsing, native command argument passing và stop-parsing token.
7. [PowerShell — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): arguments, process startup và exit code.
8. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/d`, quote rules và metacharacters.
9. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): tokenization, expansions, quoting và command execution.
10. [OWASP — OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): nguyên tắc tránh command injection và kiểm soát arguments.
11. [CWE-78 — Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html): phân loại rủi ro command injection.
12. [CWE-88 — Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html): argument/option injection.

Các API và shell có khác biệt theo Windows, Linux, macOS, runtime version, launcher native, wrapper script và chương trình đích. Vì vậy, **không có một cách escape hoặc một ví dụ thử nghiệm đơn lẻ chứng minh an toàn cho mọi hệ thống**. Cần thiết kế theo contract, kiểm thử tại ranh giới thực và giảm đặc quyền.

## 67. Tổng kết

**Đừng ghép dữ liệu không tin cậy vào chuỗi lệnh rồi giao cho shell thực thi.** Command string là **mã nguồn của shell**, nơi dấu cách, quote, `&`, `|`, `;`, `%`, `!`, redirection và expansion có thể làm dữ liệu trở thành cú pháp. Rủi ro này không biến mất chỉ vì dữ liệu đến từ database, file name, CI variable hoặc đã được đặt trong dấu quote của một shell bên ngoài.

Khi cần chạy chương trình ngoài, hãy tách rõ **executable, từng argument, cwd, env và I/O**. Sử dụng Python `subprocess.run([...], shell=False)`, Node.js `spawn`/`execFile`, Go `exec.Command`, Java `ProcessBuilder`, .NET `ProcessStartInfo.ArgumentList` hoặc PowerShell `& $exe @args` theo đúng runtime. Trên Windows, nhớ rằng `.bat`/`.cmd` vẫn có thể đi qua **CMD parser**, và các wrapper có thể parse lại dữ liệu qua `%1`, `%*`, `call` hoặc delayed expansion.

Sau khi loại tầng shell, tiếp tục kiểm tra **option injection, path traversal, authorization, executable provenance, PATH/env/cwd, secret và parser nội bộ của tool**. Với nội dung lớn hoặc nhiều dòng, ưu tiên API, file dữ liệu hoặc `stdin` có giao thức xác định. Khi buộc phải dùng shell, giữ phần **code tĩnh và trusted**, truyền dữ liệu qua một kênh riêng, thử các ký tự biên bằng bài lab vô hại và thu đúng trạng thái lỗi. Sự phân tách **code và data** là nền tảng để tự động hóa an toàn, dễ kiểm tra và dễ bảo trì.
