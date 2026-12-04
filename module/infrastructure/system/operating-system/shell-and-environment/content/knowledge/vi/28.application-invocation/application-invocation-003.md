# Chỉ định thư mục làm việc và môi trường của tiến trình con

> **Chương:** Gọi từ ứng dụng
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một ứng dụng gọi công cụ chuyển đổi bằng đường dẫn tương đối `input/report.csv`, nhưng khi chạy từ IDE thì thành công, còn trong CI lại báo *file not found*. Trên máy phát triển, một script gọi `java` từ JDK 21; trong dịch vụ chạy cùng script, Java được chọn lại là JDK 17. Một lập trình viên cố sửa bằng cách gọi `cd` hoặc `export` trong shell con, nhưng thư mục và biến của ứng dụng cha không đổi. Các lỗi này có cùng nguyên nhân: **thư mục làm việc và môi trường của tiến trình con phải được xác định tại đúng thời điểm tạo process**.

Khi ứng dụng gọi một chương trình khác, hệ điều hành tạo hoặc khởi chạy **process mới** với những thông tin như executable, arguments, environment, working directory, quyền và các luồng I/O. Trong đa số trường hợp, process con ban đầu kế thừa một số trạng thái từ cha, nhưng **không chia sẻ một đối tượng biến môi trường có thể sửa ngược từ con sang cha**. Trên Unix-like, cơ chế `fork`/`execve` và các API spawn thực hiện công việc theo cách cụ thể; trên Windows, `CreateProcess` nhận environment block và current directory cùng các thông tin khởi chạy. API của Python, Node.js, .NET, Java, Go và PowerShell che giấu các chi tiết đó ở mức khác nhau.

Bài học này tập trung vào **chỉ định `cwd` và environment khi gọi tiến trình con từ ứng dụng**, không giới hạn ở một language. Mục tiêu là biết điều gì thuộc ứng dụng cha, điều gì được chuyển cho con, cách dùng API trực tiếp thay cho ghép một chuỗi lệnh shell và cách kiểm tra kết quả mà không thay đổi cấu hình hệ thống. Các lab chỉ quan sát hoặc dùng thư mục tạm riêng; không cần `sudo`, chỉnh Registry, thay PATH persistent hay chạy chương trình không rõ nguồn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **working directory**, đường dẫn executable, đường dẫn script và các đối số.
2. Giải thích cách environment được cấp cho process tại thời điểm khởi chạy.
3. Hiểu rằng `cwd` và environment có thể được **chỉ định riêng cho một child**, không cần đổi trạng thái toàn cục của parent.
4. Phân biệt **kế thừa environment**, **ghi đè một số biến** và **thay thế toàn bộ environment**.
5. Hiểu `PATH` dùng tìm executable trong một số cơ chế, nhưng không phải một lựa chọn JDK/ứng dụng tuyệt đối.
6. Tránh nhầm current directory của caller với directory chứa executable.
7. Dự đoán đường dẫn tương đối được diễn giải theo `cwd` nào.
8. Dùng Python `subprocess.run(..., cwd=..., env=..., shell=False)`.
9. Dùng Node.js `spawn(..., { cwd, env, shell: false })`.
10. Biết `execFile` khác `exec` trong Node.js.
11. Phân biệt PowerShell direct invocation `&` với `Start-Process -WorkingDirectory`.
12. Thay environment process-local trong PowerShell có khôi phục, và hiểu giới hạn khi có đồng thời nhiều tác vụ.
13. Sử dụng `ProcessStartInfo.WorkingDirectory` và environment của .NET khi phù hợp.
14. Dùng `ProcessBuilder.directory()` và `environment()` trong Java.
15. Hiểu ý nghĩa `Cmd.Dir`/`Cmd.Env` khi dùng Go `os/exec`.
16. Nêu các khác biệt của `cmd.exe /c`, Bash `-c` và PowerShell `-Command`.
17. Truyền argument riêng biệt để tránh lỗi quoting/injection.
18. Kiểm tra process identity, current directory, PATH và environment **từ chính process con**.
19. Thu đúng exit status và stdout/stderr khi tạo process.
20. Hiểu process con và cháu tiếp tục kế thừa những environment đã nhận.
21. Tránh làm lộ token/secret bằng env dump, debug log hoặc lời gọi shell động.
22. Thiết kế workflow ổn định cho CLI, service, CI/container và task scheduler.

## 2. Năm đầu vào cần suy nghĩ khi khởi chạy process

Một ứng dụng gọi lệnh ngoài không chỉ cần một chuỗi lệnh:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Executable** | File/chương trình nào thật sự được gọi? | `/usr/bin/git`, `C:\Tools\app.exe`. |
| **Arguments** | Những giá trị nào, ranh giới từng giá trị ra sao? | `["-C", "/srv/project", "status"]`. |
| **Working directory (`cwd`)** | Process con bắt đầu ở thư mục nào? | `/srv/project`. |
| **Environment** | Process con được cấp những biến nào? | `PATH`, `HOME`, `LANG`, `JAVA_HOME`, `APP_MODE`. |
| **I/O và lifecycle** | Stdin/stdout/stderr nối đi đâu, chờ bao lâu, lấy status thế nào? | Capture output, timeout, exit code. |

Các thành phần **độc lập về ý nghĩa**. Một executable có thể được gọi bằng đường dẫn tuyệt đối nhưng chạy với `cwd` khác hoàn toàn. Một environment chứa `HOME=/home/runner` không làm `cwd` tự trở thành `/home/runner`.

## 3. Sơ đồ truyền trạng thái từ cha sang con

```mermaid
flowchart TD
    A["Ứng dụng cha\ncwd, environment, credentials"] --> B["API tạo process"]
    C["Executable + argv"] --> B
    D["cwd override (tùy chọn)"] --> B
    E["env overlay / env replacement (tùy chọn)"] --> B
    B --> F["Process con\ncwd và environment ban đầu"]
    F --> G["Đọc path tương đối / env"]
    F --> H["Có thể tạo process cháu"]
    H --> I["Cháu nhận trạng thái theo lần spawn mới"]
    F -. "Sửa biến ở con không tự sửa cha" .-> J["Cha giữ môi trường riêng"]
```

Đây là mô hình khái niệm. Hệ điều hành và thư viện có cơ chế triển khai khác nhau; **đặc điểm cần nhớ** là chỉ định state ở **lúc tạo child** và không kỳ vọng cập nhật ngược từ child qua environment.

## 4. Working directory là gì?

**Working directory** hay `cwd` (*current working directory*) là thư mục mà process dùng làm điểm gốc khi giải quyết **đường dẫn tương đối** trong nhiều thao tác filesystem.

Ví dụ:

```text
cwd = /srv/jobs/reporting
argument = data/input.csv
```

Nếu ứng dụng mở `data/input.csv` theo path tương đối, hệ thống thường tra cứu theo đường dẫn tương đương:

```text
/srv/jobs/reporting/data/input.csv
```

Nếu `cwd = /srv`, cùng một chuỗi `data/input.csv` lại trỏ tới:

```text
/srv/data/input.csv
```

### `cwd` không phải nơi executable nằm

Process có thể chạy:

```text
Executable: /usr/local/bin/report-tool
cwd:        /srv/jobs/reporting
```

Hai đường dẫn phục vụ **hai chức năng khác nhau**. Không nên giả định công cụ luôn tìm data/config “cạnh binary”.

## 5. Directory chứa script không đồng nhất với cwd

Giả sử ứng dụng gọi:

```text
Script path: /opt/apps/jobs/runner.py
cwd:         /srv/batch/2026-12-04
```

Trong Python, một phép mở:

```python
open("config.json", encoding="utf-8")
```

thường đọc `config.json` theo **working directory**, không tự theo directory chứa `runner.py`.

Nếu script muốn file **đi kèm source code**:

```python
from pathlib import Path

script_dir = Path(__file__).resolve().parent
config_path = script_dir / "config.json"
```

Nếu script muốn file **do caller quyết định**:

```python
from pathlib import Path

config_path = Path("config.json")
```

thì giữ semantics theo cwd có thể là thiết kế đúng.

**Phải chọn chủ đích**: config thuộc ứng dụng, dữ liệu thuộc workspace, hay dữ liệu do argument chỉ rõ.

## 6. Đường dẫn tuyệt đối và tương đối trong argv

Khi gọi native tool:

```text
executable = /usr/bin/git
cwd        = /srv/repo
argv       = ["status", "--short"]
```

`git` có thể thực hiện thao tác trong repository nằm ở cwd, tùy các lựa chọn của chính Git.

Ngược lại:

```text
executable = /usr/bin/git
cwd        = /tmp
argv       = ["-C", "/srv/repo", "status", "--short"]
```

chương trình đích có thể tự chọn repository dựa vào option `-C`. Đây là **logic của Git**, khác với `cwd` do OS cấp cho process.

Một số tool có option `--directory` hoặc `-C`, một số không; không có một option chuẩn toàn hệ thống cho mọi native application.

## 7. Environment của process là gì?

**Environment** là tập các tên–giá trị dạng chuỗi được cung cấp cho process tại thời điểm chạy. Những biến thường gặp:

| Biến | Thông tin thường được dùng |
| --- | --- |
| `PATH` | Danh sách vị trí tìm command. |
| `HOME` | Home directory convention trên Unix-like. |
| `USER` / `LOGNAME` | Tên user theo convention; không thay credentials kernel. |
| `LANG`, `LC_*` | Locale/encoding của nhiều chương trình. |
| `TZ` | Timezone interpretation của các tool hỗ trợ. |
| `TMPDIR`, `TEMP`, `TMP` | Vị trí file tạm theo convention. |
| `JAVA_HOME` | JDK home theo convention của nhiều tool. |
| `PYTHONPATH`, `NODE_OPTIONS` | Hành vi runtime theo language/tool. |
| `APP_MODE`, `APP_CONFIG` | Cấu hình riêng của ứng dụng. |

**Environment không phải nơi mặc định lưu mọi cấu hình bí mật một cách an toàn**. Biến có thể xuất hiện trong dump process, log, crash report, child processes hoặc công cụ chẩn đoán tùy OS và policy.

## 8. Kế thừa environment: snapshot chứ không chia sẻ biến sống

Giả sử parent có:

```text
APP_MODE=staging
```

Nó tạo child C. Sau đó parent đổi:

```text
APP_MODE=production
```

Child C đã chạy **không tự thấy** giá trị mới chỉ vì parent đổi sau khi spawn. Ngược lại, child đổi `APP_MODE` cũng không tự thay biến ở parent.

### Hai trường hợp cần tách

1. **Child được tạo sau thay đổi của parent**: có thể nhận môi trường mới nếu caller dùng cơ chế kế thừa/overlay đúng.
2. **Child đã tồn tại trước thay đổi**: thường giữ environment block của chính nó.

Các hệ có thể cung cấp IPC hoặc API cấu hình khác để hai process trao đổi trạng thái; đó **không phải cơ chế environment inheritance thông thường**.

## 9. Kế thừa cwd của tiến trình con

Khi API không yêu cầu `cwd` cụ thể, child thường nhận current working directory theo quy tắc khởi chạy của caller.

Nhưng cần phân biệt:

- Một lời gọi **direct process API** thường có default cwd từ parent, trừ khi API/OS đưa ra quy tắc khác.
- Một shell `cmd`, PowerShell hay Bash có thể **chuyển directory** trước khi tạo target.
- `Start-Process`/shell execution có option working directory và default riêng theo nền tảng.
- IDE, scheduler, service manager và container runtime có thể tự đặt cwd.
- Một ứng dụng chạy nền có thể gọi `chdir()` sau khi khởi động.

**Không viết logic dựa trên cwd mặc định của một host chưa được xác minh.** Khi cwd là một phần hợp đồng dữ liệu, hãy **chỉ định tường minh** tại điểm spawn.

## 10. Cwd của child có sửa cwd của parent không?

Không. Ví dụ mô hình:

```text
Parent cwd = /srv/jobs
    |
    +-- Child cwd = /tmp/job-123
            |
            +-- chdir("/tmp/job-123/output")
```

Các thay đổi directory bên trong child không tự làm parent đổi cwd.

Điều này đúng về nguyên tắc với:

- Python `subprocess.run(..., cwd=...)`.
- Node.js `spawn(..., {cwd:...})`.
- Java `ProcessBuilder.directory(...)`.
- .NET `ProcessStartInfo.WorkingDirectory`.
- `cmd.exe /c cd ...` chạy như child.
- Shell script được thực thi như process riêng.

**Ngoại lệ về thiết kế:** Nếu bạn chạy code **trong chính shell/process hiện tại** (ví dụ `source file.sh`, PowerShell dot-sourcing), lệnh đổi directory trong đó có thể đổi trạng thái của shell hiện tại. Đây không phải child process độc lập.

## 11. Đọc cwd của process con bằng gì?

Trong từng môi trường:

| Môi trường | Cách quan sát |
| --- | --- |
| POSIX shell | `pwd` hoặc `pwd -P` tùy nhu cầu. |
| Python | `os.getcwd()`. |
| Node.js | `process.cwd()`. |
| Java | `System.getProperty("user.dir")` là điểm quan sát thường dùng; behavior khi đổi directory bằng native API có thể khác. |
| .NET | `Environment.CurrentDirectory`. |
| PowerShell | `Get-Location` cho vị trí PowerShell hiện tại; khi làm việc với provider khác filesystem cần phân biệt với OS cwd. |
| Windows CMD | `cd` hoặc `%CD%` theo cơ chế CMD. |

Biến môi trường `PWD` trên Unix-like thường do shell quản lý và có thể là **đường dẫn logic** hoặc bị stale khi ứng dụng đổi cwd ngoài shell. Khi cần cwd thực của Python/Node hoặc API, dùng hàm cung cấp từ runtime.

## 12. Cwd hợp lệ còn phụ thuộc filesystem và quyền

Chỉ định:

```text
cwd = /srv/workspace
```

không đủ nếu directory:

- Không tồn tại.
- Không phải directory.
- Không có quyền search/traverse.
- Bị xóa/đổi tên giữa kiểm tra và spawn.
- Thuộc mount/namespace khác với target.
- Không accessible theo user/token của process mới.

API tạo process có thể thất bại **ngay ở bước spawn**, trước khi chương trình đích bắt đầu. Hãy phân biệt lỗi này với trường hợp executable đã chạy rồi trả exit code khác 0.

**Không tự chuyển `cwd` thành một directory bất kỳ** khi không tồn tại, nếu task yêu cầu làm việc đúng trong repository hoặc workspace cụ thể.

## 13. Chọn executable và chọn cwd là hai bài toán

Khi ứng dụng nhận:

```text
executable = "git"
cwd        = "/srv/repo"
```

đường tìm `"git"` có thể chịu ảnh hưởng PATH, API runtime, OS và shell trung gian.

Trường hợp:

```text
executable = "/usr/bin/git"
cwd        = "/srv/repo"
```

giảm phụ thuộc PATH để chọn **đúng file executable**, nhưng vẫn cần bảo đảm `/usr/bin/git` thực sự đáng tin và tồn tại trong filesystem/namespace của child.

### Nuance giữa các runtime

Python document cảnh báo sự khác biệt giữa POSIX và Windows khi kết hợp `cwd`, `env` và việc tìm executable với `shell=False`: trên POSIX, cwd/env override có thể ảnh hưởng cách executable được tìm trong các trường hợp nhất định; trên Windows, việc tìm tên executable có những giới hạn và quy tắc khác. **Đừng lấy một quy tắc PATH duy nhất áp cho mọi API/OS.**

Đối với workflow nghiêm ngặt, dùng **đường dẫn executable tuyệt đối** và xác minh provenance/version thay vì dựa vào side effect của `cwd` để tìm command.

## 14. Vì sao không nên dùng `chdir()` toàn cục khi có nhiều request?

Một server xử lý đồng thời hai job:

```text
Job A cần cwd=/srv/project-A
Job B cần cwd=/srv/project-B
```

Nếu server gọi `os.chdir()` hoặc `process.chdir()` để phục vụ từng job, **current directory là trạng thái của process**, không phải biến riêng cho từng request ở đa số runtime. Hai tác vụ có thể làm thay đổi cwd mà tác vụ kia đang dùng.

### Hướng an toàn hơn

- Giữ cwd của parent ổn định.
- Truyền `cwd` riêng ở lệnh spawn của từng child.
- Với thao tác file trong parent, dùng path tuyệt đối hoặc kết hợp root directory rõ.
- Không dựa vào “đổi directory, chạy việc A, đổi lại” khi có asynchronous/concurrent code.
- Nếu cần isolation mạnh, mỗi job chạy trong process/container riêng với workspace được cấp quyền phù hợp.

**Đặt cwd per-child là công cụ cô lập**, không phải lời khuyên chuyển cả service sang cwd của user input.

## 15. Shell trung gian là một tầng khác

Có hai mô hình:

```text
Ứng dụng → executable trực tiếp + args + cwd + env
```

và:

```text
Ứng dụng → shell -c "command text" → executable
```

Ở mô hình thứ hai, **shell** có thể parse:

- Quote/escape.
- Variable expansion.
- Pipeline và redirection.
- Globbing hoặc command substitution.
- Command chaining.
- Những biến/cwd được shell thay đổi trước khi chạy executable.

Vì vậy, việc chỉ định `cwd`/env cho shell **không đồng nghĩa** shell tự chuyển mọi string qua executable dưới dạng literal args. Nếu có dữ liệu động không tin cậy, ưu tiên **direct invocation** không qua shell.

## 16. Một đối số không phải một chuỗi lệnh

Cách tốt:

```text
file = "/usr/bin/git"
args = ["-C", "/srv/repo", "status", "--short"]
cwd  = "/srv/repo"
```

Cách dễ gây lỗi:

```text
command = "git -C " + userPath + " status --short"
shell = true
```

Khi `userPath` chứa dấu cách, quote hoặc metacharacters, một shell có thể diễn giải nó thành những token hoặc cấu trúc lệnh khác.

**Cả cwd và environment cũng có thể chứa dữ liệu nhạy cảm.** Đừng chuyển `cwd` thành một đoạn `cd <dynamic path> && ...` để tránh sử dụng option `cwd` có sẵn.

## 17. Python: `subprocess.run` là điểm khởi đầu

Trong Python:

```python
import subprocess

completed = subprocess.run(
    ["/usr/bin/git", "--version"],
    shell=False,
    check=False,
    capture_output=True,
    text=True,
)

print("exit code:", completed.returncode)
print(completed.stdout)
```

Đây là ví dụ POSIX, yêu cầu `/usr/bin/git` tồn tại. Với Windows, dùng đường dẫn executable đáng tin phù hợp OS.

### Những tham số quan trọng

- `args`: danh sách gồm executable và từng argument.
- `cwd`: working directory cho child.
- `env`: environment mapping được cung cấp cho child.
- `shell=False`: không yêu cầu shell giải thích một command string.
- `capture_output=True`: thu stdout và stderr.
- `text=True`: decode output sang text theo encoding tương ứng.
- `check=True`: ném `CalledProcessError` khi program trả nonzero.
- `timeout`: giới hạn thời gian chờ theo cơ chế của subprocess.

Nếu executable không tìm thấy hoặc cwd không hợp lệ, có thể gặp **exception khởi chạy**; lúc đó chưa có `returncode` của một process đã chạy.

## 18. Python: dùng `cwd=` thay cho `os.chdir()`

Một lời gọi theo project:

```python
import subprocess
from pathlib import Path

project = Path("/srv/repo").resolve()

if not project.is_dir():
    raise RuntimeError("Project directory missing")

result = subprocess.run(
    ["/usr/bin/git", "status", "--short"],
    cwd=project,
    check=False,
    text=True,
    capture_output=True,
)

print(result.returncode)
```

Lệnh trên **không thay cwd của Python parent**. Đây là khác biệt đáng giá với:

```python
import os

os.chdir(project)
```

vốn đổi cwd **của Python process hiện tại** và có thể ảnh hưởng phần code khác.

### Một giới hạn

`Path.resolve()` hoặc `is_dir()` kiểm tra trước không bảo đảm directory không đổi giữa check và spawn. Khi xử lý path không tin cậy trong một service nhiều người dùng, cần thiết kế quyền và isolation mạnh hơn.

## 19. Python: `env=None` khác cung cấp một dict

Mặc định phổ biến:

```python
subprocess.run(["/usr/bin/env"], env=None)
```

yêu cầu child **kế thừa environment** theo API/hệ điều hành. Đối số `"/usr/bin/env"` chỉ có tính minh họa trên POSIX và có thể in ra thông tin nhạy cảm; **không chạy env dump trong log công khai**.

Khi truyền `env` bằng dict:

```python
subprocess.run(
    ["/usr/bin/git", "--version"],
    env={"APP_MODE": "test"},
)
```

đó thường là **thay thế environment** được cung cấp cho child, không phải “thêm APP_MODE vào environment hiện tại”. Các biến quan trọng như `PATH`, `HOME`, locale hoặc credentials có thể bị mất.

### Mẫu overlay đúng ý định

```python
import os

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/usr/bin/git", "--version"],
    env=child_env,
    check=False,
)
```

`child_env` là một dict riêng. Thay nó không trực tiếp sửa `os.environ` của parent.

## 20. Python: loại một biến khỏi child mà không sửa parent

Ví dụ chỉ dùng cho một child:

```python
import os
import subprocess

child_env = os.environ.copy()
child_env.pop("LAB_UNUSED_TOKEN", None)
child_env["APP_MODE"] = "test"

result = subprocess.run(
    ["/usr/bin/git", "--version"],
    env=child_env,
    check=False,
)

print(result.returncode)
```

**Khác biệt giữa unset và empty string:** `"APP_MODE": ""` chuyển một giá trị rỗng (tùy nền tảng), còn `pop("APP_MODE", None)` là loại entry khỏi mapping. Một ứng dụng có thể phân biệt hai trường hợp.

Không nhất thiết nên chuyển **toàn bộ secret environment** cho child chỉ vì dùng `os.environ.copy()`. Khi child chạy công cụ không đáng tin, tốt hơn là xây một **allowlist tối thiểu** của những biến thực sự cần, có tính đến yêu cầu của OS/runtime.

## 21. Python: lab chuẩn không cần binary ngoài

Có thể dùng **chính Python interpreter** làm process con để đo cwd/env, tránh phụ thuộc `git`, `java` hoặc tool không có trên máy:

```python
import os
import subprocess
import sys
import tempfile

probe = (
    "import os; "
    "print('cwd=' + os.getcwd()); "
    "print('LAB_CHILD=' + repr(os.getenv('LAB_CHILD')))"
)

with tempfile.TemporaryDirectory(prefix="child-cwd-") as lab_dir:
    child_env = os.environ.copy()
    child_env["LAB_CHILD"] = "demo"

    completed = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=lab_dir,
        env=child_env,
        text=True,
        capture_output=True,
        check=True,
    )

    print(completed.stdout, end="")
    print("parent cwd:", os.getcwd())
    print("parent LAB_CHILD:", os.getenv("LAB_CHILD"))
```

### Vì sao đây là lab tương đối an toàn?

- Thư mục làm việc được tạo **trong vùng tạm do runtime quản lý**, không đụng path hệ thống khác.
- Child chỉ in cwd và giá trị biến thử nghiệm.
- `sys.executable` chọn interpreter đã chạy script, hạn chế phụ thuộc PATH.
- `TemporaryDirectory` tự dọn thư mục lab khi context kết thúc bình thường; dọn có thể thất bại nếu permission/file handle có vấn đề.
- Parent **không bị `chdir()`** hoặc ghi đè `os.environ`.

**Kỳ vọng:** cwd của child là thư mục tạm; biến `LAB_CHILD` ở child là `demo`; parent vẫn có cwd và environment trước thí nghiệm.

## 22. Python: tự phân loại lỗi khởi chạy và lỗi chương trình

Một mẫu xử lý rõ:

```python
import subprocess

try:
    completed = subprocess.run(
        ["/usr/bin/git", "--version"],
        cwd="/srv/repo",
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
except FileNotFoundError as exc:
    print("Executable or cwd path could not be found:", exc)
except PermissionError as exc:
    print("Process could not start due to access restrictions:", exc)
except subprocess.TimeoutExpired:
    print("Timed out while waiting for child process")
else:
    print("Child exit code:", completed.returncode)
```

Đây là **mẫu chẩn đoán**, các path chỉ là ví dụ. Phân biệt:

- **Spawn failure**: không có process ứng dụng hoạt động để trả exit code.
- **Nonzero exit**: executable đã khởi chạy rồi thông báo trạng thái thất bại/cảnh báo theo contract của nó.
- **Timeout**: caller ngừng chờ và thư viện áp chính sách hủy/kill theo API; cần hiểu các process cháu có thể còn chạy.

Không trả mọi lỗi về mã `1` mà không giữ nguyên ngữ cảnh chẩn đoán.

## 23. Python: shell=True không phải cách đặt cwd

Để chạy trong directory khác, **không cần**:

```python
# Không nên: tạo command text động chỉ để cd.
# command = "cd " + user_dir + " && tool --check"
# subprocess.run(command, shell=True)
```

Dùng:

```python
subprocess.run(
    ["/path/to/tool", "--check"],
    cwd=user_dir,
    shell=False,
)
```

với executable/path đã được xác minh và `user_dir` được cấp quyền.

### Tình huống batch Windows

Trong một số môi trường Windows, `.bat`/`.cmd` có thể được hệ thống đưa qua command processor ngay cả khi Python dùng `shell=False`; vì thế **không coi việc đặt shell=False đủ để vô hiệu mọi CMD parsing khi đích là batch**. Nếu có thể, dùng executable `.exe` trực tiếp hoặc API khác, test quoting khi bắt buộc dùng batch.

## 24. Python: absolute path cho executable và input

Ví dụ an toàn hơn trong service:

```python
from pathlib import Path
import subprocess

tool = Path("/opt/tools/report-tool")
workspace = Path("/srv/work/report-42")
input_file = workspace / "input.json"

if not tool.is_file() or not workspace.is_dir():
    raise RuntimeError("Invalid tool or workspace")

result = subprocess.run(
    [str(tool), "--input", str(input_file)],
    cwd=workspace,
    check=False,
)
```

**Không nên** dùng một chuỗi do user gửi làm executable path tùy ý trong service có quyền cao. Cách chọn đúng còn cần:

- Kiểm tra quyền ghi vào directory chứa tool.
- Xác minh nguồn executable, version và architecture.
- Giới hạn workspace trong phạm vi được cấp phép.
- Không đi theo symlink do user kiểm soát nếu điều đó phá security boundary.
- Giữ secret ngoài argv/log khi có giao thức tốt hơn.

`cwd` đúng **không phải biện pháp sandbox** tự nó.

## 25. Node.js: `spawn(file, args, options)`

Trong Node.js, API `child_process.spawn` hỗ trợ thiết lập per-child cwd và environment:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "/usr/bin/git",
  ["status", "--short"],
  {
    cwd: "/srv/repo",
    env: { ...process.env, APP_MODE: "test" },
    shell: false
  }
);

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));

child.on("error", err => {
  console.error("Could not start child:", err.message);
});

child.on("close", (code, signal) => {
  console.log("Child closed:", { code, signal });
});
```

Đây là ví dụ POSIX với git/repository giả định. Trong sản phẩm, phải xác định `cwd`, executable path và input trusted.

### Những điểm then chốt

- `cwd` thuộc **child**, không gọi `process.chdir()` trong server.
- `env` là object dùng tạo environment của child.
- `shell: false` tránh một tầng shell parse không cần thiết cho executable trực tiếp.
- `error` là lỗi ở giai đoạn khởi chạy/thực thi API; `close` liên quan việc process/streams đóng.
- `close` có thể báo `code` hoặc `signal` theo kết quả termination, không phải mọi trường hợp đều có số exit code.

## 26. Node.js: overlay environment thay vì bỏ quên PATH

Dùng:

```javascript
const childEnv = {
  ...process.env,
  APP_MODE: "test",
  APP_REGION: "ap-southeast"
};
```

Nếu viết:

```javascript
const childEnv = { APP_MODE: "test" };
```

thì nhiều biến inherited có thể bị **loại khỏi environment cấp cho child** theo API, khiến công cụ không tìm executable/locale/home như dự kiến.

### Tối thiểu hóa environment có chủ đích

Đôi khi thay cả environment lại là **mục đích bảo mật**; ví dụ chạy công cụ cần environment sạch. Khi đó cần xây allowlist gồm các biến **bắt buộc**, chứ không chỉ `PATH` trong mọi OS. Runtime/native program có thể cần system-specific variables.

Đừng kết luận một dict environment rỗng là “an toàn” hoặc “portable” khi chưa kiểm tra yêu cầu startup trên hệ đích.

## 27. Node.js `exec`, `execFile`, `spawn` khác mục đích

| API | Đầu vào chính | Lựa chọn thực hành |
| --- | --- | --- |
| `spawn(file,args,options)` | Executable và arguments tách biệt. | Phù hợp CLI chạy lâu/stream output. |
| `execFile(file,args,options)` | Executable và arguments tách biệt. | Phù hợp command ngắn, capture output; để ý buffer limits. |
| `exec(command,options)` | **Một command string** chạy qua shell. | Chỉ dùng khi thật sự cần shell grammar và command text được kiểm soát. |

Cả ba có thể có các options như `cwd` và `env` theo API, nhưng **`exec(command)` vẫn yêu cầu shell parse command text**. Chỉ định cwd không biến command string thành các argument an toàn.

### Windows `.cmd`/`.bat`

Các batch files có giới hạn thực thi khác native `.exe`; Node.js documentation phân biệt cách chạy batch, có thể cần `shell` hoặc gọi `cmd.exe` phù hợp trên Windows. Đừng giả định một `.cmd` là executable direct giống `.exe`, nhất là với dữ liệu động không tin cậy.

## 28. Node.js lab dùng chính Node làm child

Nếu muốn test không cần công cụ ngoài:

```javascript
const { spawnSync } = require("node:child_process");
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "child-cwd-"));

try {
  const script =
    "console.log(JSON.stringify({" +
    "cwd: process.cwd()," +
    "value: process.env.LAB_CHILD" +
    "}))";

  const result = spawnSync(
    process.execPath,
    ["-e", script],
    {
      cwd: dir,
      env: { ...process.env, LAB_CHILD: "from-parent" },
      encoding: "utf8"
    }
  );

  if (result.error) throw result.error;

  console.log("child:", result.stdout.trim());
  console.log("exit:", result.status);
  console.log("parent cwd:", process.cwd());
  console.log("parent variable:", process.env.LAB_CHILD);
}
finally {
  fs.rmdirSync(dir);
}
```

### Giới hạn của lab

- Tạo và dọn **một directory tạm mới**; không dùng recursive delete.
- Trước khi chạy trong môi trường lạ, cần xác nhận quyền thư mục tạm và không có file khác do ai đó tạo vào đó.
- `spawnSync` chặn event loop đến khi child xong; lab ngắn thì phù hợp, production server thường dùng async `spawn`.
- `process.execPath` giảm phụ thuộc PATH khi chọn executable Node.
- `result.error` và `result.status` phải kiểm tra riêng.

## 29. Node.js: tránh `process.chdir()` trong server đồng thời

Một anti-pattern:

```javascript
// Không dùng như giải pháp per-request trong server nhiều request:
// process.chdir(request.workspace);
// spawn("tool", ["--check"]);
```

Vì `process.chdir()` thay cwd của **toàn Node process**, request khác có thể bị ảnh hưởng.

Hướng tốt hơn:

```javascript
spawn("/path/to/trusted-tool", ["--check"], {
  cwd: request.workspace,
  env: { ...process.env },
  shell: false
});
```

Dĩ nhiên `request.workspace` vẫn phải được **kiểm tra và ràng buộc trong khu vực cho phép**. `cwd` chỉ cô lập đường dẫn tương đối của child, không giới hạn quyền truy cập của nó vào nơi khác.

## 30. PowerShell: `&` kế thừa môi trường process hiện tại

Trong PowerShell:

```powershell
$env:LAB_CHILD = 'demo'
& $exe '--check'
$rc = $LASTEXITCODE
```

Nếu `$exe` là executable hợp lệ, nó thường nhận environment của PowerShell process hiện tại, gồm `LAB_CHILD`.

Tuy nhiên:

- `&` không có parameter phổ quát `-WorkingDirectory` hay `-Environment` cho mọi native command.
- `$exe` được resolve theo command lookup hoặc path bạn truyền.
- `$env:LAB_CHILD` thay **PowerShell process environment**; không ghi User/Machine environment persistent.
- Child có thể tạo thêm child khác, mang environment đã kế thừa.
- Nếu code PowerShell chạy đồng thời, chỉnh biến process-wide có thể ảnh hưởng một lời gọi khác.

Đừng dùng cách gán `$env` toàn session nếu chỉ muốn cấu hình riêng một job chạy đồng thời với job khác.

## 31. PowerShell: khôi phục environment bằng `try/finally`

Trong một phiên PowerShell đơn luồng và công việc có phạm vi rõ:

```powershell
$before = [Environment]::GetEnvironmentVariable(
    'LAB_CHILD', 'Process'
)

try {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', 'demo', 'Process'
    )

    # Chỉ gọi executable đã xác minh ở đây.
    Write-Output "Temporary child setting: $env:LAB_CHILD"
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', $before, 'Process'
    )
}
```

Ở ví dụ này không có executable nào thực sự được khởi chạy.

### Giới hạn

- `finally` khôi phục biến khi luồng code rời phạm vi theo cơ chế exception/control flow phù hợp.
- Nó **không bảo vệ** khỏi process bị kill đột ngột.
- Nó không thu hồi environment đã kế thừa bởi child/daemon đã chạy.
- Đây là thay đổi **process-wide tạm thời**; không an toàn như per-child environment map nếu có nhiều invocation đồng thời.
- Trên Windows, biến environment trong process có quy tắc case-insensitive; không viết code dựa vào hai tên chỉ khác chữ hoa/thường.

## 32. PowerShell: `Push-Location`/`Pop-Location`

Khi cần gọi một công cụ theo cwd của PowerShell và code chạy tuần tự:

```powershell
$workspace = 'C:\Work\Example'

if (-not (Test-Path -LiteralPath $workspace -PathType Container)) {
    throw 'Workspace not found'
}

Push-Location -LiteralPath $workspace
try {
    Get-Location
    # & $trustedExe '--check'
}
finally {
    Pop-Location
}
```

Cấu trúc này giúp khôi phục **location state** của PowerShell, nhưng không phải API per-child cwd. Khi thực thi đồng thời hoặc async, việc thay location của process/runspace có thể ảnh hưởng lệnh khác tùy môi trường.

**Đối với ứng dụng tạo process có API `cwd` riêng, ưu tiên truyền cwd trực tiếp thay vì đổi location toàn cục.**

## 33. PowerShell: `Start-Process -WorkingDirectory`

PowerShell có thể dùng `Start-Process` để chỉ định working directory cho một process mới:

```powershell
$workspace = 'C:\Work\Example'
$exe = 'C:\Tools\trusted.exe'

if (-not (Test-Path -LiteralPath $workspace -PathType Container)) {
    throw 'Workspace missing'
}

if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'Executable missing'
}

$process = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -WorkingDirectory $workspace `
    -Wait `
    -PassThru

$rc = $process.ExitCode
Write-Output "Exit code: $rc"
```

Các path chỉ minh họa; **không chạy với file không rõ nguồn**. Mục tiêu là cho thấy **working directory được chọn riêng lúc spawn**.

### Lưu ý

- `-WorkingDirectory` là directory của child, không phải path executable.
- `-Wait -PassThru` giúp thu process object và `.ExitCode`.
- `Start-Process -ArgumentList` có semantics xử lý string khác với array argv của một số API; nhiều phần tử string có thể bị nối bằng dấu cách.
- Một số tham số môi trường mới khác nhau theo PowerShell version; không mặc định mọi parameter có trong Windows PowerShell 5.1.
- Không dựa vào `$LASTEXITCODE` để đọc status của `Start-Process` như đối với direct native invocation.

## 34. PowerShell: per-child environment phụ thuộc phiên bản

Các phiên PowerShell mới có thể cung cấp tham số `-Environment` cho `Start-Process`, nhưng **không giả định nó tồn tại trên mọi phiên bản**. Hãy kiểm tra:

```powershell
$PSVersionTable.PSVersion
(Get-Command Start-Process).Parameters.ContainsKey('Environment')
```

Nếu parameter được hỗ trợ, dùng theo hợp đồng của **phiên bản đó** (bao gồm quy tắc xử lý PATH và giá trị rỗng/null). Nếu không, có thể dùng:

- Process scope thay đổi tạm có khôi phục cho tác vụ tuần tự.
- `.NET ProcessStartInfo` để cấu hình environment riêng cho child.
- Tool quản lý job/container/service có option environment phù hợp.

**Không tự động lưu environment của User/Machine** khi chỉ muốn điều chỉnh một lần chạy.

## 35. .NET: `ProcessStartInfo` biểu diễn child startup

Một ví dụ cho **PowerShell 7+ dùng .NET hiện đại**, với executable đã xác minh:

```powershell
$exe = (Get-Command git -CommandType Application -ErrorAction Stop).Source
$cwd = (Get-Location).ProviderPath

$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.WorkingDirectory = $cwd
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true

$psi.ArgumentList.Add('--version')
$psi.Environment['LAB_CHILD'] = 'demo'

$p = [Diagnostics.Process]::Start($psi)
try {
    $output = $p.StandardOutput.ReadToEnd()
    $p.WaitForExit()

    Write-Output $output
    Write-Output "Exit code=$($p.ExitCode)"
}
finally {
    $p.Dispose()
}
```

**Điều kiện:** `git` phải được cài và xác minh tin cậy. Code trên không phù hợp nguyên xi với Windows PowerShell 5.1/.NET Framework do một số API như `ArgumentList` hoặc environment dictionary hiện đại không được hỗ trợ theo cùng cách.

### Quan trọng về `UseShellExecute`

Trong `.NET ProcessStartInfo`, khi `UseShellExecute = $false`, working directory dùng như **cwd của process con**, không phải một cơ chế bảo đảm tìm executable theo cwd. Khi `UseShellExecute = $true`, một số hành vi lookup/shell integration khác được áp dụng. Đừng lẫn hai mode.

## 36. .NET: `ArgumentList` khác `Arguments`

Trong .NET hiện đại:

```csharp
var start = new System.Diagnostics.ProcessStartInfo();
start.FileName = "/usr/bin/git";
start.UseShellExecute = false;
start.ArgumentList.Add("status");
start.ArgumentList.Add("--short");
```

`ArgumentList` biểu diễn **từng argument**. Trong khi:

```csharp
start.Arguments = "status --short";
```

là **một string command-line arguments** cần tuân thủ quy tắc parse phù hợp với OS/runtime đích.

### Không nhầm API

- `ProcessStartInfo.ArgumentList` của .NET hiện đại không phải `Start-Process -ArgumentList` của PowerShell.
- `Arguments` là string, không tự bảo toàn mọi giá trị có dấu cách/quote khi bạn nối thủ công.
- `UseShellExecute=false` cho phép môi trường và redirection theo API.
- Phải chọn đúng executable và working directory.
- Nếu đích là `.cmd`/`.bat`, CMD parsing vẫn có thể tham gia theo cách khởi chạy.

Ưu tiên API **argument list** nếu runtime có hỗ trợ, thay vì serialize argv thành một chuỗi khó kiểm chứng.

## 37. .NET: tránh deadlock khi capture stdout/stderr lớn

Một process có thể ghi nhiều dữ liệu vào **cả stdout và stderr**. Nếu caller chỉ đọc stdout đến hết trong khi stderr pipe của child đầy, child có thể bị chặn trước khi kết thúc; caller lại đang chờ stdout EOF.

Ví dụ ở mục 35 chỉ redirect stdout cho một command ngắn, nên không làm mẫu capture hai luồng tùy ý.

### Với workload thực tế

- Đọc cả hai stream **bất đồng bộ** hoặc dùng cơ chế capture của framework đúng cách.
- Không giữ toàn bộ output rất lớn trong RAM nếu có thể stream ra file/consumer.
- Chọn encoding phù hợp.
- Có timeout/cancellation và đảm bảo xử lý process còn sống.
- Chụp exit code sau khi process thật sự kết thúc.

**Thiết lập cwd/env đúng không thay thế thiết kế I/O lifecycle**.

## 38. Java: `ProcessBuilder.directory()` và `environment()`

Trong Java, `ProcessBuilder` cho phép cấu hình process con:

```java
import java.io.File;
import java.util.Map;

public class ChildExample {
    public static void main(String[] args) throws Exception {
        String javaExe = new File(
            new File(System.getProperty("java.home"), "bin"),
            "java"
        ).getPath();

        ProcessBuilder pb = new ProcessBuilder(
            javaExe,
            "-version"
        );

        pb.directory(new File(System.getProperty("user.dir")));

        Map<String, String> env = pb.environment();
        env.put("LAB_CHILD", "demo");

        pb.inheritIO();

        Process child = pb.start();
        int exitCode = child.waitFor();

        System.out.println("Child exit code: " + exitCode);
    }
}
```

Trên Windows, Java executable thường có đuôi `.exe`; đường dẫn ví dụ dùng tên `java` không đuôi có thể không phù hợp ở mọi hệ. Trong ứng dụng thật, hãy dựng **đường dẫn launcher theo OS/JDK** và kiểm tra nó tồn tại.

### Điểm chính

- `directory()` đặt cwd cho child.
- `environment()` trả map cấu hình environment của child.
- Nếu không đặt `directory`, mặc định của ProcessBuilder thường liên quan cwd của Java process theo API.
- `pb.inheritIO()` làm child dùng I/O của parent theo cơ chế Java; không phù hợp mọi tác vụ cần capture.
- `waitFor()` nhận status sau khi child kết thúc.
- `pb.command(...)` nhận danh sách command/arguments; không nhất thiết cần shell.

## 39. Java: map environment thuộc builder, không phải `System.getenv()` để sửa

Trong Java:

```java
ProcessBuilder pb = new ProcessBuilder("mytool", "--check");
Map<String, String> env = pb.environment();

env.put("APP_MODE", "test");
env.remove("LAB_UNUSED_TOKEN");
```

Map từ `pb.environment()` dùng khi khởi chạy **process con** từ builder. Nó không biến `System.getenv()` của **JVM cha** thành một map có thể sửa tùy ý.

### Hệ quả

- Nếu một `ProcessBuilder` được **tái sử dụng**, các thay đổi environment trên builder có thể ảnh hưởng những lần spawn tiếp theo từ cùng builder.
- Nếu nhiều thread dùng chung builder, cần quản lý mutation/concurrency cẩn thận.
- Khi cần môi trường tách biệt cho từng request, tạo builder/config riêng theo request.
- Cũng như Python/Node, đừng in toàn bộ env map nếu có secret.

## 40. Go: `os/exec.Cmd.Dir` và `Cmd.Env`

Trong Go:

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    cmd := exec.Command("/usr/bin/git", "--version")
    cmd.Dir = "/srv/repo"
    cmd.Env = append(os.Environ(), "LAB_CHILD=demo")

    out, err := cmd.CombinedOutput()
    fmt.Printf("output=%s\n", out)
    fmt.Printf("error=%v\n", err)
}
```

Đây là ví dụ POSIX với đường dẫn giả định. `cmd.Dir` là cwd của child; `cmd.Env` là danh sách environment entries được cấp cho child; `CombinedOutput` capture cả stdout/stderr.

### Nuance quan trọng

Việc tìm executable theo tên ngắn của `exec.Command("git",...)` có thể diễn ra **trước** hoặc độc lập với lúc bạn gán `Cmd.Dir` và `Cmd.Env` theo cơ chế thư viện Go. Do đó, **đừng giả định đặt `cmd.Dir`/`cmd.Env["PATH"]` sau sẽ thay đổi mọi quy tắc LookPath đã áp dụng**. Với yêu cầu nghiêm ngặt, resolve đường dẫn executable tường minh.

## 41. POSIX shell: environment tạm cho một command

Trong shell POSIX:

```sh
APP_MODE=test /usr/bin/env
```

minh họa cú pháp đặt một biến environment cho **lời gọi command**. Tuy nhiên `/usr/bin/env` sẽ in toàn bộ environment, có thể gồm secret; **không chạy env dump trong CI log công khai**.

Một ví dụ ít lộ dữ liệu hơn:

```sh
APP_MODE=test sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Kỳ vọng in `APP_MODE=test`; biến ở shell cha không tự thay đổi vì đây là environment của child invocation.

### Với cwd

Thay vì `cd` trong parent, có thể dùng shell con:

```sh
(
    cd /tmp || exit 2
    pwd
)
```

Cặp ngoặc `(...)` tạo **subshell context** theo cơ chế shell; thay cwd trong đó không đổi cwd của parent shell. Nhưng để gọi process từ **ứng dụng**, option `cwd` của spawn API vẫn rõ ràng hơn.

## 42. Bash `export` và `cd` chỉ ảnh hưởng đúng shell/process

Trong Bash:

```bash
export APP_MODE=test
cd /srv/project
./run.sh
```

Khi chạy trực tiếp tại terminal, hai lệnh đầu thay state **shell đang dùng**, và script `run.sh` có thể kế thừa biến và cwd khi được exec.

Ngược lại:

```bash
bash -c 'export APP_MODE=test; cd /srv/project'
```

không làm shell cha tự nhận `APP_MODE=test` hoặc cwd mới sau khi Bash con thoát.

### Bài học khi viết ứng dụng

Đừng gọi một shell con với `export`/`cd` **như một bước thiết lập cho process con khác độc lập** rồi mong state được chia sẻ. Hoặc thực hiện `export; cd; tool` trong **cùng shell con**, hoặc tốt hơn, chỉ định cwd/env trực tiếp cho **tool** tại thời điểm spawn.

## 43. Windows CMD: `cd`, `set` và `cmd /c`

Trong CMD:

```cmd
set "LAB_CHILD=demo"
cd
```

thay/hiển thị state của **CMD hiện tại**.

Nhưng:

```cmd
cmd.exe /d /c "set LAB_CHILD=demo"
```

chỉ thay environment của **CMD con**, không ghi biến vào CMD cha.

### CMD khác Bash/PowerShell

- `%NAME%` là biến CMD expansion thông thường.
- Trong batch có thể dùng `!NAME!` khi delayed expansion bật.
- Cú pháp `&`, `|`, `>`, `<`, `^`, quote chịu parser CMD.
- Windows có các trạng thái per-drive current directory và path-drive behavior phức tạp hơn POSIX.
- Khi dùng `cmd /c`, chuỗi command được **parse thêm lần nữa**.

Vì vậy, với ứng dụng có `cwd`/`env` API, **không nên ghép `cmd /c "cd ... & set ... & tool"`** từ input động nếu có thể gọi tool trực tiếp.

## 44. Windows: environment của process khác User/Machine Registry

Một ứng dụng chạy trên Windows có thể nhận environment khi được tạo từ:

- Process cha.
- User/Machine environment được launcher/service/OS tổng hợp theo cơ chế cụ thể.
- Những biến bổ sung do Task Scheduler, IDE, runner hoặc service manager cấp.

Khi đổi `$env:PATH` trong PowerShell, bạn đổi **process environment** của PowerShell hiện tại, không tự ghi PATH của User/Machine trong Registry.

Khi đổi persistent User/Machine environment, **các process đã chạy thường không tự cập nhật**. Vì vậy một service hoặc terminal cũ có thể giữ giá trị trước đó.

**Không dùng `setx PATH "%PATH%;..."` làm cách cấu hình một child**, vì rủi ro ghi sai scope, mở rộng tham chiếu và cắt giá trị PATH. Child-scoped `env` là mục tiêu đúng hơn.

## 45. Windows: working directory và đường dẫn UNC

Một số ứng dụng Windows chấp nhận working directory là đường dẫn UNC dạng:

```text
\\server\share\jobs
```

Tuy nhiên **`cmd.exe` có hạn chế khi dùng UNC làm current directory** trong những ngữ cảnh thông thường; nó có thể báo rằng UNC paths không được hỗ trợ làm cwd rồi chuyển sang directory khác.

### Hệ quả

- Cấu hình `cwd` của một native `.exe` theo API có thể có khả năng khác việc chạy `cmd /c` rồi `cd` tới UNC.
- `pushd` của CMD có cơ chế ánh xạ ổ đĩa tạm trong một số điều kiện, nhưng đó là **một side effect/đặc điểm riêng của CMD**, không phải giải pháp mặc định cho service.
- Network share còn cần credentials và quyền SMB/NTFS phù hợp.
- Khi CI/service chạy dưới account khác, share có thể không được phép truy cập dù user tương tác mở được.

Chỉ dùng network directory khi chính ứng dụng và runtime đã được kiểm chứng hỗ trợ, không tùy ý map drive ở máy production để chữa lỗi.

## 46. Environment variable names: Windows và Unix khác nhau

Trên nhiều Unix-like systems, environment variable names về cơ bản **phân biệt chữ hoa/chữ thường** theo quy tắc tương ứng:

```text
PATH
Path
path
```

có thể là ba tên khác nhau ở tầng process environment, dù không phải đều có ý nghĩa với shell/app.

Trên Windows, environment variable lookup thường **không phân biệt chữ hoa/chữ thường**. Một library trên Windows có thể coi `PATH` và `Path` là một entry logic.

### Khi viết ứng dụng đa nền tảng

- Dùng đúng casing quy ước: `PATH`, `HOME`, `JAVA_HOME`.
- Đừng tạo những key chỉ khác casing rồi dựa vào precedence.
- Kiểm tra API tạo environment đối với duplicate keys.
- Không coi các biến Windows như `SystemRoot` hay `ComSpec` luôn có trên Linux.
- Tránh tự parse environment block dưới dạng text khi có API dictionary/map.

## 47. `HOME`, `PWD`, `USER` không tự đổi quyền của process

Ví dụ một child được cấp:

```text
HOME=/home/other-user
USER=admin
PWD=/srv/work
```

không có nghĩa:

- Kernel đã đổi UID thành user đó.
- Process có quyền admin/root.
- cwd thực sự bằng chuỗi `PWD`.
- Child được phép đọc mọi file trong HOME đã chỉ định.

### Chìa khóa

**Environment là dữ liệu cấu hình, không phải danh tính bảo mật**. Trên Unix-like, quyền còn phụ thuộc UID/GID/capabilities; trên Windows còn phụ thuộc access token và ACL. Đổi environment không tự thay những credentials đó.

Nếu thực sự cần chạy dưới identity khác, cần API/policy được ủy quyền (service account, container user, `sudo -u`, logon token...), không phải `env["USER"]="root"`.

## 48. Ngôn ngữ/locale/encoding có thể khác giữa parent và child

Một child có thể phụ thuộc:

```text
LANG
LC_ALL
LC_CTYPE
TZ
PYTHONIOENCODING
PYTHONUTF8
```

hoặc các biến riêng của runtime.

Đặt cwd đúng không giải quyết được lỗi encoding, và environment hợp lệ không bảo đảm output được decode đúng nếu caller dùng encoding khác.

Ví dụ trong Python:

```python
completed = subprocess.run(
    ["/path/to/tool", "--version"],
    env=child_env,
    cwd=workspace,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
)
```

Chỉ phù hợp nếu tool thực sự phát text có encoding đó; `errors="replace"` giúp tránh lỗi decode nhưng **có thể làm mất thông tin**. Khi cần byte-for-byte chính xác, capture bytes và xử lý theo contract.

**Không đặt `LC_ALL=C` hoặc ép UTF-8 một cách mù quáng** nếu tool đích có yêu cầu locale/encoding cụ thể.

## 49. Biến môi trường có thể làm thay đổi cách executable chạy

Các biến như:

```text
PATH
LD_PRELOAD
LD_LIBRARY_PATH
PYTHONPATH
PYTHONSTARTUP
NODE_OPTIONS
JAVA_TOOL_OPTIONS
CLASSPATH
GIT_CONFIG_*
```

có thể tác động sâu tới executable, thư viện, plugin hoặc cấu hình của process con, tùy runtime và OS.

### Hệ quả bảo mật

Một child chạy với quyền cao hoặc xử lý dữ liệu quan trọng có thể bị ảnh hưởng nếu kế thừa environment không tin cậy. Đặc biệt:

- PATH bị chèn executable giả.
- Library/plugin search path trỏ tới code không tin cậy.
- Runtime option khiến chương trình chạy với instrumentation hoặc flag ngoài ý muốn.
- HOME thay đổi làm chương trình đọc config người dùng khác.
- Các biến proxy/certificate ảnh hưởng kết nối mạng.

**Đừng tự “xóa sạch” mọi biến mà không hiểu OS**, nhưng hãy dùng allowlist/normalization phù hợp khi tạo môi trường giới hạn cho command đáng tin.

## 50. Secrets trong environment: tiện dụng nhưng cần kiểm soát

Environment thường được dùng để đưa API key hoặc token cho child. Điều đó có thể phù hợp một số platform, nhưng không phải không có rủi ro:

- Child hoặc grandchildren có thể kế thừa secret nếu không loại bỏ.
- Debug `print(os.environ)` có thể làm lộ secret.
- Crash dumps/process inspection có thể phơi bày biến tùy hệ và quyền.
- Một số công cụ in environment trong trace/verbose log.
- CI runner có thể mask một số secret nhưng **không tự che mọi biểu diễn**.
- Một child không tin cậy có thể chủ động đọc secret đã cấp.

### Hướng giảm rủi ro

- Chỉ cấp những secret mà **child cụ thể** cần.
- Không truyền secret trên argv nếu có giao thức an toàn hơn; command line có thể lộ qua process listing.
- Dùng cơ chế secret injection/credential store của platform khi có.
- Không log environment đầy đủ.
- Không cho child không tin cậy nhận toàn bộ inherited env.
- Hủy hoặc thu hồi credential khi có nghi ngờ bị lộ.

## 51. Chỉ định PATH cho child, tránh executable hijacking

Một ứng dụng chạy:

```python
subprocess.run(["tool", "--check"], env=child_env)
```

có thể phụ thuộc command lookup theo OS/runtime. Nếu PATH của child hoặc môi trường giải quyết executable chứa directory không tin cậy, nó có thể chạy file khác cùng tên.

### Thiết kế chặt hơn

1. Chọn executable có nguồn tin cậy và **đường dẫn tuyệt đối**.
2. Xác minh directory chứa executable không writable bởi attacker phù hợp threat model.
3. Dùng `cwd` trong workspace có quyền kiểm soát rõ.
4. Không cho user chọn executable path tùy ý khi job chạy đặc quyền.
5. Cấp PATH tối thiểu phù hợp runtime/tool, tránh entry rỗng hoặc current directory trên POSIX.
6. Kiểm tra version/hash/signature nếu chính sách yêu cầu.
7. Không ghép `PATH` từ dữ liệu chưa validate.

**Có executable path tuyệt đối cũng không tự sandbox những file mà executable có quyền mở.** Cần identity/ACL/container hoặc policy riêng khi chạy mã không tin cậy.

## 52. Cwd không phải sandbox

Giả sử child được đặt:

```text
cwd = /srv/jobs/job-1
```

Điều đó chỉ thay cách giải quyết **relative paths**. Child vẫn có thể cố mở:

```text
/etc/passwd
C:\Windows\System32\...
../job-2/secret.txt
```

nếu đường dẫn tồn tại và quyền bảo mật cho phép.

### Không nhầm

- **Cwd**: trạng thái định vị tương đối.
- **Filesystem permissions**: quyền truy cập theo identity.
- **Sandbox/container**: giới hạn khả năng truy cập và tài nguyên theo cơ chế riêng.
- **Path validation**: kiểm soát path do user cung cấp.
- **Chroot/mount namespace**: thay hoặc giới hạn góc nhìn filesystem trong một số hệ, có điều kiện bảo mật riêng.

Đặt cwd vào một thư mục riêng là hữu ích cho tổ chức output, nhưng không bảo đảm child không thể truy cập file ngoài thư mục đó.

## 53. Xác thực workspace path và symlink

Khi ứng dụng nhận workspace từ user:

```text
requested cwd = /srv/jobs/user-input
```

cần biết:

- Path có nằm trong root được phép không?
- Có symlink trỏ ra ngoài không?
- Directory tồn tại và thuộc chủ/quyền phù hợp không?
- Process có quyền traverse không?
- Job khác có thể thay path giữa check và use không?
- Workspace có bị chia sẻ với user khác hay không?

### Một sai lầm

Chỉ kiểm tra substring:

```text
path starts with "/srv/jobs"
```

có thể chấp nhận cả `/srv/jobs-evil` hoặc những đường chứa `..`/symlink tùy cách parse. Hãy dùng API path normalization và **kiểm tra quan hệ đường dẫn theo từng thành phần**, cùng chính sách symlink/TOCTOU phù hợp.

Không đưa workspace không tin cậy vào lệnh xóa/đổi quyền đệ quy nếu chưa ràng buộc chặt.

## 54. Cwd của process và nơi tạo file output

Một tool nhận:

```text
cwd        = /srv/repo
--output   = results/output.json
```

có thể ghi file tại:

```text
/srv/repo/results/output.json
```

nếu nó dùng standard relative path resolution. Nhưng tool cũng có thể tự giải quyết đường dẫn tương đối theo location của config, input file hoặc project root tùy contract.

### Trước khi gọi tool thực tế

- Đọc help/docs của tool về `--output`.
- Xác định parent directories đã tồn tại hay tool sẽ tạo.
- Cần quyền ghi và không bị mount read-only.
- Kiểm tra overwrite behavior.
- Với output quan trọng, dùng path tuyệt đối trong argument nếu API chấp nhận.
- Kiểm tra exit code và sự tồn tại/nội dung output sau khi chạy.

Không mặc định mọi CLI đều dùng cwd cho mọi relative argument; **ứng dụng đích có thể định nghĩa quy tắc riêng**.

## 55. Process con có thể tạo cháu: propagation có nhiều bước

Giả sử:

```text
Parent:
  APP_MODE=test
  cwd=/srv/job-1
       |
       v
Wrapper child:
  nhận APP_MODE=test, cwd=/srv/job-1
       |
       v
Compiler grandchild:
  nhận environment/cwd do wrapper quyết định
```

Wrapper có thể:

- Thay APP_MODE trước khi spawn grandchild.
- Đổi cwd.
- Dùng toolchain cấu hình riêng.
- Gọi shell trung gian.
- Loại bỏ hoặc thêm secret env.
- Tạo daemon tiếp tục sống sau wrapper.

Bởi vậy, đặt cwd/env cho **wrapper** không tự chứng minh executable cuối nhận cùng trạng thái. Nếu lỗi ở Java compiler do Gradle/Maven gọi, cần đo **trong chính process cuối hoặc log toolchain** khi có thể.

## 56. Daemon và service đã chạy không tự nhận config mới

Một service manager khởi chạy process lúc 08:00. Bạn đổi `JAVA_HOME` trong terminal lúc 09:00. Service vẫn có thể dùng environment lúc được tạo.

Tương tự, Gradle daemon, language server, IDE process, worker pool và background services có lifecycle dài.

### Quy trình phù hợp

1. Xác định process nào thật sự chạy tác vụ.
2. Đọc cấu hình launch environment/cwd của process đó.
3. Xác định có daemon/worker con hay không.
4. Trước khi thay production, chuẩn bị phương án restart/rollout theo policy.
5. Sau thay đổi, kiểm chứng **process mới** và version/paths thực.
6. Không restart dịch vụ production chỉ để kiểm tra một giả thuyết chưa xác nhận.

**Một dòng `echo $JAVA_HOME` trong terminal mới không chứng minh daemon đang dùng giá trị ấy.**

## 57. CI, scheduler và container có cwd/env riêng

Các môi trường gọi khác nhau:

| Môi trường | Điều dễ khác terminal |
| --- | --- |
| CI runner | Workspace path, shell non-interactive, step-local environment, tool caches. |
| Windows Task Scheduler | Working directory mặc định, account/token, PATH và profile. |
| systemd | `WorkingDirectory`, `Environment`, `EnvironmentFile` theo unit/configuration. |
| Docker/container | Image `WORKDIR`, `ENV`, runtime overrides, mount và user. |
| IDE | Project root, run configuration, SDK, shell launch environment. |
| Cron | Environment tối thiểu, PATH/HOME khác login shell. |
| SSH remote command | Shell startup rules, remote cwd và variables được phép forward. |

### Nguyên tắc

- Khai báo cwd **ở nơi job được tạo**, đừng trông chờ script tự đoán.
- Khai báo các biến bắt buộc **ở scope job/child**.
- Không phụ thuộc profile cá nhân được source tự động.
- Chọn executable path và version theo hợp đồng.
- Kiểm tra permission/identity của account thực sự chạy job.
- Không sửa cấu hình global để chữa một workflow riêng.

## 58. systemd và Docker: ví dụ khái niệm cấu hình

Một systemd service unit có thể dùng:

```ini
[Service]
User=reportuser
WorkingDirectory=/srv/reports
Environment=APP_MODE=production
ExecStart=/usr/local/bin/report-tool --check
```

Đây là **ví dụ cấu hình**, không phải nội dung cần cài lên máy. Các giá trị cần phù hợp service user, quyền đường dẫn và policy systemd. `Environment=` không phải nơi thích hợp để tùy tiện lưu secret dưới dạng plaintext.

Một Dockerfile có thể dùng:

```dockerfile
WORKDIR /app
ENV APP_MODE=production
CMD ["./report-tool", "--check"]
```

### Phân biệt các lớp

- `WORKDIR` định nghĩa cwd mặc định của bước build/runtime theo cơ chế container image, có thể được override khi chạy.
- `ENV` đặt biến cho các process trong image/runtime theo cơ chế Docker, cũng có thể được override.
- `CMD` theo **exec form** truyền executable/arguments mà không yêu cầu shell tự động như shell form.
- `USER`, mounts, filesystem permissions và entrypoint còn quyết định process chạy được không.

Không chạy build/deploy chỉ để học các dòng minh họa.

## 59. Kiểm tra exit status và process startup là hai việc

Một lời gọi có thể thất bại trước khi child chạy:

```text
Failed to start:
  cwd not found
  executable not found
  permission denied
  invalid environment entry
```

Hoặc child chạy được rồi trả:

```text
exit code = 2
stderr = "invalid configuration"
```

### Cách ghi nhận đúng

- **Python**: exception từ `subprocess.run` hoặc `CompletedProcess.returncode`.
- **Node.js**: `error` event khi start lỗi và `close` code/signal khi process kết thúc.
- **PowerShell direct native**: `$LASTEXITCODE` ngay sau invocation; một số lỗi start được PowerShell báo theo error mechanism.
- **Start-Process**: process object `.ExitCode` với `-Wait -PassThru`.
- **.NET**: exception khi `Process.Start`, `.ExitCode` sau `WaitForExit`.
- **Java**: exception từ `ProcessBuilder.start()` hoặc `waitFor()` exit status.
- **Go**: error từ `Run/Output/CombinedOutput`, `ExitError` nếu process chạy rồi exit nonzero.

**Không coi mọi lỗi là cùng một exit code**; phân loại start failure, timeout, signal, nonzero status và lỗi parse output.

## 60. Lab tổng hợp: quan sát parent và child trong Python

Chạy như script Python riêng, không cần tool ngoài:

```python
import os
import subprocess
import sys
import tempfile

probe = """
import os
print("CHILD_CWD=" + os.getcwd())
print("CHILD_MODE=" + str(os.getenv("LAB_MODE")))
"""

before_cwd = os.getcwd()
before_mode = os.getenv("LAB_MODE")

with tempfile.TemporaryDirectory(prefix="cwd-env-") as workdir:
    env = os.environ.copy()
    env["LAB_MODE"] = "child-only"

    completed = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=workdir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )

    print(completed.stdout, end="")

print("PARENT_CWD_UNCHANGED=", os.getcwd() == before_cwd)
print("PARENT_MODE_UNCHANGED=", os.getenv("LAB_MODE") == before_mode)
```

### Kết quả dự kiến

- Child in cwd là thư mục tạm.
- Child in `LAB_MODE=child-only`.
- Parent có cwd và `LAB_MODE` giống trước.
- Thư mục tạm được cleanup khi block kết thúc, trong điều kiện runtime hoạt động bình thường.
- Không có persistent environment hay file hệ thống nào được thay.

Nếu hệ thống hạn chế tạo file tạm hoặc spawn Python process, bài lab có thể thất bại với thông báo quyền; đó là điều kiện môi trường, không phải lý do dùng `sudo`.

## 61. Lab trên POSIX shell: child đổi cwd mà cha không đổi

Chỉ đọc directory hệ thống thường tồn tại:

```sh
printf 'Parent before: '
pwd

(
    cd /tmp || exit 2
    printf 'Child/subshell: '
    pwd
)

printf 'Parent after: '
pwd
```

Cặp ngoặc dùng **subshell context**, không đổi cwd của parent shell.

### Khi cần process mới thật

```sh
sh -c '
    cd /tmp || exit 2
    pwd
'
```

chạy shell con. Tương tự, child có thể nhận một environment tạm:

```sh
LAB_MODE=test sh -c 'printf "Child mode=%s\n" "$LAB_MODE"'
```

Những lệnh chỉ in thông tin; nếu `/tmp` không tồn tại hoặc không được truy cập trong container đặc biệt, chọn một directory được phép khác.

## 62. Lab trên PowerShell: quan sát Process scope không ghi persistent

Trong PowerShell:

```powershell
$before = [Environment]::GetEnvironmentVariable(
    'LAB_CHILD', 'Process'
)

try {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', 'temporary', 'Process'
    )

    [pscustomobject]@{
        CurrentLocation = (Get-Location).Path
        LabValue        = $env:LAB_CHILD
        ProcessPathSet  = [bool]$env:Path
    }
}
finally {
    [Environment]::SetEnvironmentVariable(
        'LAB_CHILD', $before, 'Process'
    )
}
```

Đây là lab **process-local**, không thay User/Machine Registry. Mục đích là hiểu scope, không cung cấp secret cho process nào.

Nếu muốn thử child trong PowerShell Windows, có thể dùng một `cmd.exe /d /c` với command **tĩnh, vô hại** và kiểm tra kết quả, nhưng không dùng `cmd /c` ghép dữ liệu động từ user làm cách truyền cwd/env.

## 63. Bảng chẩn đoán nhanh

| Triệu chứng | Giả thuyết phổ biến | Cách xác minh |
| --- | --- | --- |
| Chạy terminal được, CI báo file không tồn tại. | Cwd của CI khác. | In cwd **trong child**, dùng absolute path hoặc cwd option. |
| `env` chỉ có `APP_MODE`, thiếu PATH. | Truyền mapping thay thế environment. | So `env=None` với `copy()+overlay`. |
| Child thay biến mà parent không thấy. | Environment không cập nhật ngược. | Đo parent trước/sau; dùng IPC nếu cần. |
| Child dùng JDK sai. | PATH/JAVA_HOME/toolchain/daemon khác nhau. | Đo executable và Java version trong process thực. |
| Node server đôi lúc mở sai file. | `process.chdir()` cạnh tranh giữa requests. | Dùng per-child cwd và absolute paths. |
| Python báo `FileNotFoundError`. | Cwd hoặc executable không tìm thấy. | Kiểm tra từng path và exception detail. |
| Child chạy rồi trả mã 2. | Error của ứng dụng, không phải spawn failure. | Đọc stderr và CLI exit-code contract. |
| Path có dấu cách bị tách. | Ghép command string/shell parse. | Dùng argument list; tránh `shell=True`. |
| `.exe` chạy đúng, `.cmd` lỗi. | Batch/CMD parse thêm lần. | Kiểm thử riêng hoặc gọi binary trực tiếp. |
| Dùng `sudo`/đổi `USER` vẫn sai. | Identity và environment khác nhau. | Kiểm tra UID/token, quyền path, policy. |
| Service không thấy env mới. | Process đã chạy trước thay đổi. | Xem launch config và lifecycle/daemon. |
| UNC path không hoạt động trong CMD. | Giới hạn CMD với UNC cwd. | Dùng API native hoặc đường được hỗ trợ. |
| Thêm PATH nhưng chạy file không tin cậy. | PATH hijacking. | Dùng executable absolute path trusted. |
| Log vô tình lộ token. | Dump toàn bộ env hoặc argv. | Redact và chỉ ghi metadata cần thiết. |
| Tool ghi output ở folder sai. | Relative output path lấy theo cwd/config khác. | Kiểm tra contract và child cwd. |
| `cwd` đã đặt nhưng vẫn đọc ngoài workspace. | Cwd không sandbox filesystem. | Dùng quyền/sandbox và path validation. |

## 64. Bài tập tự kiểm tra

### Bài 1 — Cwd và executable

**Hỏi:** Executable ở `/usr/bin/git` có bắt buộc chạy với cwd `/usr/bin` không?

**Đáp án:** Không. Path executable và cwd là hai giá trị riêng.

### Bài 2 — Relative input

**Hỏi:** Child có cwd `/srv/job`, nhận `data/a.csv`. Path thường được giải quyết thế nào?

**Đáp án:** Thường tương đương `/srv/job/data/a.csv`, nếu công cụ dùng filesystem relative path theo cwd.

### Bài 3 — Kế thừa

**Hỏi:** Parent đổi `APP_MODE` sau khi tạo child. Child đã chạy có tự thấy giá trị mới không?

**Đáp án:** Không theo environment inheritance thông thường.

### Bài 4 — Cập nhật ngược

**Hỏi:** Child `set/export` một biến, parent có tự nhận không?

**Đáp án:** Không; cần IPC/output/config hoặc thay trực tiếp ở parent nếu muốn truyền kết quả.

### Bài 5 — Python cwd

**Hỏi:** Dùng `os.chdir()` hay `subprocess.run(cwd=...)` khi server có nhiều request?

**Đáp án:** Ưu tiên `cwd=` cho từng child để tránh đổi cwd process-wide.

### Bài 6 — Python environment

**Hỏi:** `env={"APP_MODE":"test"}` có tự giữ PATH/HOME hiện tại không?

**Đáp án:** Không nên giả định. `env` thay mapping cấp cho child; muốn overlay thường copy `os.environ` rồi sửa.

### Bài 7 — Unset khác empty

**Hỏi:** Trong mapping environment, xóa key khác đặt value rỗng thế nào?

**Đáp án:** Xóa key là **không cấp biến**; đặt `""` là cấp giá trị rỗng (theo semantics OS/API), có thể được ứng dụng phân biệt.

### Bài 8 — Node.js

**Hỏi:** API nào cho phép chỉ định `cwd` và `env` cho child mà không phải đổi `process.chdir()`?

**Đáp án:** Ví dụ `spawn(file, args, {cwd, env, shell:false})`.

### Bài 9 — Node exec

**Hỏi:** Vì sao `exec(command)` có rủi ro hơn `spawn(file,args)` với dữ liệu động?

**Đáp án:** `exec` chạy command string qua shell, tạo thêm tầng parsing và nguy cơ injection.

### Bài 10 — PowerShell

**Hỏi:** `& $exe` có một parameter chung `-WorkingDirectory` cho native command không?

**Đáp án:** Không. Có thể dùng `Start-Process -WorkingDirectory` hoặc API process tương ứng.

### Bài 11 — PowerShell status

**Hỏi:** Sau lời gọi trực tiếp native process nên chụp gì?

**Đáp án:** `$LASTEXITCODE` ngay sau command.

### Bài 12 — Start-Process

**Hỏi:** Lấy exit code từ `Start-Process` thế nào?

**Đáp án:** Thường dùng `-Wait -PassThru`, rồi đọc `.ExitCode`.

### Bài 13 — .NET

**Hỏi:** `ProcessStartInfo.WorkingDirectory` có cùng nghĩa với file executable không?

**Đáp án:** Không. Với `UseShellExecute=false`, nó được dùng làm cwd của child, không phải bảo đảm tìm executable ở đó.

### Bài 14 — Argument list

**Hỏi:** `.NET ProcessStartInfo.ArgumentList` khác chuỗi `Arguments` ở đâu?

**Đáp án:** `ArgumentList` biểu diễn các argument tách biệt trong .NET hiện đại; `Arguments` là một string phải đáp ứng parser tương ứng.

### Bài 15 — Java

**Hỏi:** Java API nào cho phép đặt cwd và env của child?

**Đáp án:** `ProcessBuilder.directory()` và `ProcessBuilder.environment()`.

### Bài 16 — Go

**Hỏi:** Đặt `Cmd.Dir` rồi có chắc executable tên ngắn được tìm theo directory đó không?

**Đáp án:** Không. Cần xem cơ chế LookPath của `os/exec` và ưu tiên executable path tường minh khi quan trọng.

### Bài 17 — `shell=False`

**Hỏi:** Trên Windows, `shell=False` có bảo đảm `.bat` không qua CMD parser không?

**Đáp án:** Không. Batch có thể được Windows/Python xử lý qua shell ở một số trường hợp; cần test hoặc dùng binary trực tiếp.

### Bài 18 — Working directory bảo mật

**Hỏi:** Đặt cwd vào `/srv/job` có làm child không thể đọc file ngoài đó không?

**Đáp án:** Không. Cwd không phải sandbox; quyền và policy mới quyết định access.

### Bài 19 — UID

**Hỏi:** Đặt environment `USER=root` có làm process có quyền root không?

**Đáp án:** Không. Environment không thay credentials kernel/access token.

### Bài 20 — CI

**Hỏi:** Vì sao một script chạy được trong terminal nhưng sai path trong CI?

**Đáp án:** Runner có cwd/env/shell/account khác. Cần đặt cwd/env tại đúng job hoặc process spawn.

### Bài 21 — Child và cháu

**Hỏi:** Child đổi `APP_MODE` trước khi spawn cháu; cháu có thể nhận giá trị mới không?

**Đáp án:** Có, nếu child dùng cơ chế kế thừa/override phù hợp khi tạo cháu; parent ban đầu vẫn không tự đổi.

### Bài 22 — Secret

**Hỏi:** Có nên log toàn bộ environment của child để debug?

**Đáp án:** Không. Nó có thể chứa secret hoặc thông tin nội bộ; log những metadata cần thiết đã được làm sạch.

### Bài 23 — Spawn failure

**Hỏi:** Nếu cwd không tồn tại và API ném exception trước khi tạo child, có `exit code` của ứng dụng đích không?

**Đáp án:** Không. Phải phân biệt spawn failure với process đã khởi chạy rồi trả nonzero.

### Bài 24 — Process-wide mutation

**Hỏi:** Tại sao dùng `os.chdir()` hoặc thay PATH global trong service đồng thời là rủi ro?

**Đáp án:** Cwd/environment trong parent là trạng thái process-wide; các requests có thể ảnh hưởng nhau. Nên dùng per-child options.

## 65. Checklist khi gọi chương trình từ ứng dụng

- [ ] Đã xác định executable path thật sự, không chỉ một tên ngắn mơ hồ?
- [ ] Executable là native binary, batch hay một shell script wrapper?
- [ ] Có đường dẫn absolute/nguồn đáng tin cho executable?
- [ ] Arguments được truyền như **các giá trị riêng biệt**?
- [ ] Không ghép dữ liệu user thành `shell -c`/`cmd /c`?
- [ ] Đã xác định rõ **cwd yêu cầu của child**?
- [ ] Cwd là directory hợp lệ, accessible theo identity của child?
- [ ] Cwd không bị nhầm với directory chứa binary/script?
- [ ] Relative input/output paths được giải quyết theo contract của tool?
- [ ] Có tránh `chdir()` process-wide trong server đồng thời?
- [ ] Đã xác định child **inherit env**, overlay hay replace env?
- [ ] Có giữ các biến hệ thống cần thiết khi replace env?
- [ ] Có loại những secret không cần cấp cho child?
- [ ] Có kiểm tra PATH, plugin/runtime options và biến injection-sensitive?
- [ ] Trên Windows, có xét case-insensitive environment names?
- [ ] Có tránh sửa User/Machine environment persistent cho một child?
- [ ] Có phân biệt environment values với UID/token/quyền bảo mật?
- [ ] Nếu dùng PowerShell, đã xem version và `Start-Process` options có hỗ trợ?
- [ ] Nếu dùng .NET, có `UseShellExecute` phù hợp với environment/redirection?
- [ ] Nếu dùng Python, đã phân biệt `shell=False`, `cwd`, `env` và batch caveat?
- [ ] Nếu dùng Node.js, đã phân biệt `spawn/execFile` với `exec`?
- [ ] Nếu dùng Java/Go, đã cấu hình builder/command riêng cho mỗi job?
- [ ] Có phân biệt lỗi **spawn** với exit code của chương trình?
- [ ] Đã giới hạn timeout và định nghĩa cancellation?
- [ ] Có xử lý stdout/stderr mà không deadlock hoặc tràn bộ nhớ?
- [ ] Có kiểm tra encoding và locale của child?
- [ ] Đã xác định có process cháu, daemon hay worker pool không?
- [ ] Có tránh giả định environment thay đổi sau spawn sẽ lan đến process đã chạy?
- [ ] Với CI/container/service, đã đo cwd/env **ngay trong process thực thi**?
- [ ] Có ràng buộc workspace path, symlink và quyền phù hợp?
- [ ] Không dùng cwd như một giải pháp sandbox?
- [ ] Không in secret/đường dẫn nhạy cảm ra log không cần thiết?
- [ ] Đã có một lab/test chứng minh cwd/env và exit status thực tế?

## 66. Tài liệu tham khảo

Các API và hành vi chi tiết có thể thay đổi theo phiên bản runtime/OS. Khi triển khai, kiểm tra tài liệu cho **đúng phiên bản** đang chạy:

1. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): `cwd`, `env`, `shell`, `check`, `timeout` và ngoại lệ khi khởi chạy.
2. [Python documentation — `os`](https://docs.python.org/3/library/os.html): `environ`, `getcwd`, environment và process state.
3. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `exec`, `cwd`, `env`, `error`/`close`.
4. [Node.js documentation — `process`](https://nodejs.org/api/process.html): `cwd`, `chdir`, `env` và process-wide state.
5. [.NET — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): `WorkingDirectory`, `Environment`, `UseShellExecute`, arguments và I/O.
6. [Microsoft Learn — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): working directory, argument list và process status.
7. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): process/User/Machine scopes.
8. [Java SE — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): command, directory, environment, I/O.
9. [Go package documentation — `os/exec`](https://pkg.go.dev/os/exec): `Cmd.Dir`, `Cmd.Env`, `LookPath`, process execution.
10. [POSIX — `exec`](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html): khái niệm exec và environment.
11. [Linux man-pages — `execve(2)`](https://man7.org/linux/man-pages/man2/execve.2.html): `argv`, `envp` và exec.
12. [Microsoft Learn — `CreateProcess`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): process creation, current directory, environment block.
13. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): `/c`, `/d` và cơ chế CMD parser.
14. [Docker documentation — `WORKDIR`](https://docs.docker.com/reference/dockerfile/#workdir): working directory trong image.
15. [systemd documentation — `systemd.exec`](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `WorkingDirectory`, `Environment` và identity.

**Giới hạn:** Một số chi tiết ví dụ được giản lược để tập trung vào cwd/env; hành vi executable lookup, command line parsing, environment serialization, process privileges và wrapper batch khác nhau giữa Windows, Linux, macOS, phiên bản Python/.NET/Java/Node/Go và cách cấu hình shell. Không dùng một test trên hệ duy nhất để kết luận mọi platform giống nhau.

## 67. Tổng kết

**Cwd và environment của process con phải được coi là hai đầu vào rõ ràng của thao tác khởi chạy**, cùng với executable, arguments, I/O và lifecycle. `cwd` quyết định cách nhiều relative paths được diễn giải; environment cung cấp các biến như PATH, HOME, LANG, JAVA_HOME và cấu hình riêng của ứng dụng. Hai loại trạng thái này thường được kế thừa hoặc override tại **thời điểm tạo process**; child sửa cwd/env của chính nó không tự sửa cha.

Khi gọi từ ứng dụng, ưu tiên **API spawn có `cwd`/`env` riêng cho child**: Python `subprocess.run`, Node.js `spawn`, .NET `ProcessStartInfo`, Java `ProcessBuilder` hoặc Go `os/exec`. Trong PowerShell, `Start-Process -WorkingDirectory` thích hợp khi cần điều khiển cwd; thay biến `$env` trong phiên chỉ nên thực hiện trong phạm vi kiểm soát và có khôi phục, đặc biệt khi không có API per-child tương ứng. Với các ứng dụng đồng thời, tránh thay `cwd` hoặc PATH process-wide chỉ để chạy một job.

Cuối cùng, **không biến dữ liệu thành chuỗi lệnh shell** để thay thế một tham số `cwd`/`env` đã có. Hãy phân biệt executable thật với shell wrapper, kiểm tra path và quyền truy cập, chỉ cấp biến/secret cần thiết, đo cwd và env trong **chính process thực thi**, và xử lý riêng lỗi spawn, nonzero exit, timeout và I/O. Cách tổ chức này giúp công cụ chạy ổn định từ terminal đến IDE, CI, service và container mà không phải chỉnh môi trường toàn hệ thống.
