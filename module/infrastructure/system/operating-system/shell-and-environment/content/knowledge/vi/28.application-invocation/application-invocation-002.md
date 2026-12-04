# Khi nào cần shell và khi nào gọi trực tiếp

## 1. Hai cách khởi chạy chương trình, hai hợp đồng hoàn toàn khác nhau

Một ứng dụng web, tác vụ CI hoặc chương trình desktop cần gọi công cụ ngoài để nén file, kiểm tra phiên bản, sinh báo cáo hay chạy Git. Có hai hướng cơ bản:

1. **Gọi trực tiếp (direct process invocation):** ứng dụng chọn executable và truyền **một danh sách đối số có ranh giới rõ ràng**, cùng môi trường và thư mục làm việc; hệ điều hành/runtime tạo process. Không có shell xen vào để hiểu `|`, `>`, `&&`.
2. **Gọi qua shell (shell invocation):** ứng dụng chuyển **một đoạn lệnh dạng text** cho shell như `/bin/sh`, Bash, `cmd.exe` hay PowerShell; shell phân tích cú pháp, mở rộng biến, glob, quote, redirection, pipeline rồi mới gọi chương trình tương ứng.

Ví dụ về **ý định** (chưa phải mã cho một ngôn ngữ cụ thể):

```text
Direct:
    executable = /usr/bin/grep
    argv       = ["-F", "--", "hello world", "notes.txt"]

Shell:
    shell      = /bin/sh
    script     = "grep -F -- 'hello world' notes.txt | wc -l"
```

Ở ví dụ direct, argument `hello world` được truyền là **một phần tử**; dấu cách không tạo argument mới. Ở ví dụ shell, ký hiệu `|` chỉ hoạt động vì **shell** có mặt. Nếu đưa nguyên chuỗi `"grep -F ... | wc -l"` làm tên executable trong lời gọi direct, hệ điều hành sẽ không tự biến nó thành một pipeline.

**Nguyên tắc nền tảng của bài:** ưu tiên **gọi trực tiếp** khi đã biết executable và các arguments; dùng shell khi thực sự cần **ngữ nghĩa của shell** và đã kiểm soát input/đường dẫn/cú pháp.

Chủ đề này nằm trong chương **Gọi từ ứng dụng** thuộc module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nó kết nối kiến thức về quoting, PATH, biến môi trường, pipeline, luồng chuẩn, exit codes, tiến trình và sự khác biệt Bash/PowerShell/CMD để **tự động hóa công việc an toàn, dễ kiểm tra**.

Sau bài học, bạn sẽ:

- Hiểu shell là **trình thông dịch**, không phải thành phần bắt buộc của mọi process.
- Biết khi nào nên dùng API trực tiếp như `subprocess.run([...])`, `spawn(file, args)` hoặc `ProcessStartInfo.ArgumentList`.
- Quyết định lúc nào cần `sh -c`, `cmd /c`, PowerShell script hay một file script chuyên dụng.
- Truyền đúng đường dẫn chứa khoảng trắng, Unicode, chuỗi rỗng và argument bắt đầu bằng dấu `-`.
- Tránh command injection, option injection, PATH hijacking, mất exit code trong pipeline và deadlock I/O.
- Xây được contract về stdin/stdout/stderr, timeout, hủy process, working directory, encoding và error reporting.

## 2. Mô hình các tầng khi gọi từ ứng dụng

```mermaid
flowchart TD
    A["Ứng dụng: input + chính sách"] --> D{"Cần shell syntax?"}
    D -->|"Không"| E["Process API: executable + argv[]"]
    D -->|"Có"| S["Shell API: shell + script text"]
    S --> P["Shell parser: expansion, quote, pipe, redirect"]
    P --> C["Process APIs tạo stage(s)"]
    E --> C
    C --> O["OS: process + fd/handles + environment"]
    O --> R["Child chạy; stdout/stderr/exit status"]
    R --> A
```

**Điểm cần nhớ:** API tạo process **không đồng nghĩa** shell. Trên Unix, một chương trình thường dùng các biến thể `fork/exec`, `posix_spawn` hoặc `execve`. Trên Windows, nền tảng thường đi qua `CreateProcessW` và các API liên quan. Shell chỉ xuất hiện nếu **bạn yêu cầu shell hoặc runtime của API quyết định gọi qua shell**.

### 2.1. Direct invocation giữ ranh giới argument

Một lời gọi direct thường diễn tả bằng:

```text
program: "/usr/bin/tool"
args:    ["--input", "/data/my file.txt", "--format", "json"]
cwd:     "/workspace"
env:     {"APP_MODE": "safe", ...}
stdin:   inherit / pipe / file
stdout:  inherit / pipe / file
stderr:  inherit / pipe / file
timeout: 30s
```

Danh sách có **bốn** argument, không có việc shell tự tách `/data/my file.txt` thành hai. Tuy nhiên **program đích** vẫn có parser options riêng: argument `-x` có thể bị nó xem là option và đường dẫn có ký tự đặc biệt có thể chịu giới hạn API/filesystem.

### 2.2. Shell invocation thêm cả một ngôn ngữ lập trình

```sh
printf '%s\n' "line one" "line two" |
    grep -F -- "line" > "filtered.txt"
```

Shell xử lý pipe, quote, redirection và vị trí từng stage; `printf` có thể là builtin. **Ứng dụng gọi shell** phải quyết định escape input, shell cụ thể, working directory, exit status và các side effects như truncate file `filtered.txt`.

Một shell script có thể hợp lý khi workflow **được version-control**, review và test như mã nguồn. Rủi ro đặc biệt cao là khi ứng dụng **ghép string lệnh từ dữ liệu không tin cậy** rồi bảo shell diễn giải.

## 3. Cây quyết định: chọn direct hay shell?

| Nhu cầu | Ưu tiên | Lý do |
|---|---|---|
| Gọi một executable đã biết với các tham số cụ thể | **Direct** | Argument boundaries rõ, ít lớp parser |
| Gọi công cụ có input/output file đơn giản | **Direct + file/stream API** | Không cần `>` hay `<` của shell |
| Truyền stdin từ string/byte buffer | **Direct + pipe/stdin** | Giữ được dữ liệu không biến thành command |
| Chạy hai công cụ nối stdout→stdin | **Direct + hai child/pipe** khi cần kiểm soát mã từng stage; shell nếu workflow đơn giản, input tin cậy | Pipeline cũng có thể xây bằng process APIs |
| Cần shell builtins (`cd`, `export`, `set`) | **Shell hoặc API tương đương** | Builtin không phải executable độc lập cùng semantics |
| Cần glob, parameter expansion, conditionals shell | **Shell script có kiểm soát**, hoặc làm tương đương trong ngôn ngữ host | Các phép biến đổi chỉ xảy ra nếu có shell |
| Chạy file shell script đã review | **Gọi interpreter trực tiếp với file script và args** thường an toàn hơn dựng `sh -c` từ text | Script chứa logic, dữ liệu vẫn là arguments |
| Script phụ thuộc interactive shell/profile/job control | **Thiết kế lại hoặc dùng shell tương ứng có kiểm soát** | Khó tự động hóa, khó reproducible |
| Input là tên file/URL từ người dùng | **Direct với validation** | Tránh injection từ metacharacters |
| Lệnh được dựng từ template có dữ liệu không tin cậy | **Không chọn shell string**; ưu tiên API direct/typed | Escaping phức tạp, dễ qua nhiều parser |
| Cần native OS behavior và portable execution | **Direct API của runtime** rồi phân nhánh theo OS | Shell syntax khác nhau giữa POSIX, CMD, PowerShell |

### 3.1. Câu hỏi quyết định nhanh

Trước khi viết `shell=True`, `exec("...")`, `cmd /c` hoặc `sh -c`, tự hỏi:

1. Có cần **operator do shell xử lý** như `|`, `&&`, `>`, wildcard hay `$(...)` không?
2. Có thể thực hiện cùng việc bằng **API ngôn ngữ host** (đọc/ghi file, glob, nối stream, kiểm tra trạng thái) không?
3. Có **dữ liệu bên ngoài** đi vào command không? Dữ liệu ấy có chắc **không trở thành code** khi parser chạy không?
4. Có cần quan sát **exit status của từng chương trình**, hay chỉ cần tổng kết pipeline?
5. Shell nào hiện diện ở môi trường deployment? `/bin/sh` khác Bash; `cmd.exe` khác PowerShell.

Nếu không cần ngôn ngữ shell và đã có API typed, **direct invocation thường là lựa chọn chính xác nhất**.

## 4. Unix: `execve`, `posix_spawn` và `/bin/sh -c`

Trên Unix, tiến trình thường khởi chạy chương trình khác bằng họ API như `execve()`, kết hợp tạo process qua `fork()` hoặc `posix_spawn()`. Hàm `execve(path, argv, envp)` thể hiện ý tưởng cốt lõi: **đường dẫn executable**, một **mảng argv** và **environment** được truyền tách biệt.

```text
execve(
    "/usr/bin/grep",
    ["grep", "-F", "--", "some phrase", "input.txt"],
    ["LANG=C.UTF-8", "PATH=/usr/bin:/bin", ...]
)
```

Đây là mô tả khái niệm, không phải lệnh shell để chạy trực tiếp. Trên Unix, `argv[0]` là chuỗi chương trình nhận được, thường là tên của nó; shell không tự tham gia chỉ vì có dấu cách trong `"some phrase"`.

### 4.1. Vì sao `execve()` không cần shell để chạy lệnh?

Executable hoặc script có shebang hợp lệ có thể được kernel/loader xử lý theo hợp đồng hệ điều hành. Shell xuất hiện khi:

- Ứng dụng cố ý gọi `/bin/sh` / Bash với `-c` hoặc một script.
- Một wrapper/library mặc định đưa input qua shell.
- Một command/script target cần interpreter phù hợp để thực thi.

Direct execution **không** tự hiểu `&&`, `|`, `>`, `*` như shell. Nếu truyền `"*.log"` trực tiếp cho một executable, chương trình đó thường nhận đúng string chứa dấu sao, trừ khi **bản thân chương trình** xử lý glob.

### 4.2. Vai trò của `PATH` và đường dẫn tuyệt đối

`execve("/usr/bin/tool", ...)` dùng path đã chỉ định. Nhưng một số wrapper API hoặc `execvp`, `posix_spawnp` có thể **tìm tên qua PATH** nếu caller chỉ đưa `tool`.

**Rủi ro:** nếu PATH chứa thư mục user-writable nằm trước thư mục tin cậy, tên `tool` có thể phân giải đến một executable khác kỳ vọng. Với tác vụ nhạy cảm, xác định executable từ vị trí tin cậy, kiểm tra ownership/permission theo threat model; không mặc định PATH của caller là chính sách bảo mật.

### 4.3. Shell có thể là một script file, không cần `-c` với input ghép text

Khi workflow đủ phức tạp để cần Bash (loop, trap, pipeline, function), giữ logic trong file script được quản lý và gọi interpreter với argv:

```text
program = "/usr/bin/env"
args = ["bash", "/opt/app/scripts/process-report.sh", "--input", "my file.txt"]
```

Nhưng `/usr/bin/env bash` lại phụ thuộc vào **PATH** để tìm Bash; nếu yêu cầu executable phải cố định, chỉ định đường dẫn Bash đã xác minh thay cho `env`. Dữ liệu `my file.txt` là một argument riêng; **bên trong script** vẫn cần dùng `"$@"`, `"$1"` đúng cách và không `eval` input.

Script shell **cũng là mã nguồn**, không an toàn chỉ vì được đặt thành file. Cần kiểm soát quyền sửa, review, dependency, glob, expansion, shell version và secret handling.

### 4.4. `sh -c` có thể cần, nhưng hãy kiểm soát input

```sh
# Câu lệnh nội bộ do developer kiểm soát:
sh -c 'printf "%s\n" "ready" | wc -l'
```

Ở đây `sh` phân tích pipe và quote. Nếu chỉ cần một bước `wc` trên dữ liệu, ứng dụng có thể tạo một child `wc -l` rồi ghi stdin cho nó, không cần một shell chỉ để tạo pipe.

**Không dùng**:

```text
shell_script = "cat " + user_filename + " | grep ERROR"
```

Vì `user_filename` có thể chứa metacharacters, whitespace, quote hoặc command substitution. Việc quote theo nhiều tầng là nguồn lỗi; nên truyền **filename dưới dạng argument** và đưa logic lọc qua API trực tiếp hoặc một script riêng đã thiết kế đúng.

## 5. Python `subprocess`: ví dụ direct và shell

`subprocess` cung cấp cách thực tế để thấy khác biệt giữa **list arguments** và **shell command string**. Các đoạn dưới là mã ví dụ học thuật; không cần chạy Python để đọc bài này.

### 5.1. Direct: pattern và filename là hai dữ liệu khác nhau

```python
from pathlib import Path
import subprocess

input_file = Path("/home/app/reports/my notes.txt")
pattern = "ERROR: disk full"

# Giả định /usr/bin/grep tồn tại trên Linux/Unix mục tiêu.
result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", pattern, str(input_file)],
    check=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=15,
)

if result.returncode == 0:
    print("At least one matching line")
elif result.returncode == 1:
    print("No matching line")
else:
    raise RuntimeError(
        f"grep failed with exit code {result.returncode}"
    )
```

Những điểm quan trọng:

1. `subprocess.run([...])` mặc định `shell=False`: mỗi phần tử list biểu diễn một argument.
2. `"-F"` bật fixed-string matching của GNU grep; `"--"` thường kết thúc các tùy chọn để pattern/filename bắt đầu bằng `-` không bị coi là option. Không phải **mọi executable** đều hỗ trợ `--`.
3. `"ERROR: disk full"` và `"my notes.txt"` giữ nguyên dấu cách.
4. `grep` sử dụng return code 0 (match), 1 (không match), lớn hơn 1 cho nhiều loại lỗi theo hợp đồng; đừng dùng `check=True` mà không phân biệt mã 1 nếu “không match” là một kết quả bình thường.
5. `capture_output=True` thu stdout/stderr vào bộ nhớ. Không dùng cho output có thể rất lớn mà không có giới hạn.

### 5.2. Khi dùng `check=True`

```python
import subprocess

completed = subprocess.run(
    ["/usr/bin/git", "--version"],
    check=True,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
)
print(completed.stdout.strip())
```

`check=True` yêu cầu `subprocess` tạo `CalledProcessError` nếu child trả mã khác 0. Hữu ích khi **mọi nonzero đều là failure theo ứng dụng**, nhưng vẫn cần bắt/phân loại exception (không tìm thấy executable, timeout, permission denied và exit nonzero là những nhóm khác nhau).

`"/usr/bin/git"` là một path giả định trên một bản phân phối Linux, không chắc đúng mọi máy. Ứng dụng cần cấu hình/resolve executable tin cậy theo OS, không hard-code path tưởng tượng rồi báo “subprocess lỗi”.

### 5.3. Shell invocation trong Python

```python
import subprocess

# Chỉ dùng khi chuỗi script được developer kiểm soát hoàn toàn.
completed = subprocess.run(
    "printf '%s\\n' ready | wc -l",
    shell=True,
    executable="/bin/sh",
    check=True,
    capture_output=True,
    text=True,
    timeout=10,
)
print(completed.stdout.strip())
```

Trên POSIX, `shell=True` với command string thông thường gọi shell, mặc định là `/bin/sh` nếu không chỉ `executable`. Một số bashisms như arrays hoặc `[[ ... ]]` **không được POSIX sh bảo đảm**, nên đừng chọn `shell=True` rồi mặc định shell là Bash.

### 5.4. Anti-pattern có command injection

```python
# KHÔNG thực thi: dữ liệu bên ngoài có thể biến thành cú pháp shell.
user_path = get_path_from_request()
bad_command = "cat " + user_path + " | wc -l"
# subprocess.run(bad_command, shell=True)
```

Nếu user path chứa ` ; `, `&&`, `$(...)` hoặc quote đặc biệt, nó có thể thoát ra khỏi ngữ cảnh “tên file” và trở thành **mã shell**. Cách xử lý an toàn hơn là:

```python
from pathlib import Path

# Nếu chỉ cần đếm dòng, dùng API file của Python khi phù hợp.
path = Path(user_path)
with path.open("rb") as stream:
    line_count = sum(1 for _ in stream)
```

Ví dụ này đếm số đoạn kết thúc bằng newline và đoạn cuối theo semantics iterator nhị phân; **không tự giải quyết** path traversal, quyền truy cập, symlink hoặc file quá lớn. Ứng dụng vẫn phải áp chính sách đường dẫn, giới hạn tài nguyên và authorization. Điểm chính là **không cần shell** cho một thao tác đọc file đơn giản.

## 6. Node.js: `spawn`, `execFile` và `exec`

Trong Node.js, module `node:child_process` có ba lựa chọn phổ biến:

| API | Shell mặc định? | Dùng khi | Điều cần chú ý |
|---|---|---|---|
| `spawn(file, args, options)` | **Không** (trừ khi `shell: true`) | Child chạy lâu, stream lớn, cần kiểm soát stdin/stdout/stderr | Sự kiện `error`, `exit`, `close`, backpressure |
| `execFile(file, args, options, callback)` | **Không** theo mặc định | Chạy executable và thu output giới hạn | `maxBuffer`, lỗi nonzero, Windows batch nuance |
| `exec(command, options, callback)` | **Có**, qua shell | Cần shell syntax được kiểm soát | Command injection, quoting, maxBuffer, shell khác theo OS |

### 6.1. `spawn`: truyền argv tách biệt

```javascript
import { spawn } from "node:child_process";

const file = "/usr/bin/grep";
const inputPath = "/home/app/reports/my notes.txt";
const pattern = "ERROR: disk full";

const child = spawn(
  file,
  ["-F", "--", pattern, inputPath],
  {
    shell: false,
    cwd: "/home/app",
    stdio: ["ignore", "pipe", "pipe"],
  },
);

let stdout = "";
let stderr = "";
child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");
child.stdout.on("data", (chunk) => { stdout += chunk; });
child.stderr.on("data", (chunk) => { stderr += chunk; });

child.on("error", (error) => {
  console.error("Failed to start child:", error.code);
});

child.on("close", (code, signal) => {
  // Với grep: code 0 = match; 1 = no match; khác = lỗi.
  console.log({ code, signal, stdoutLength: stdout.length });
});
```

**Giới hạn:** mã trên minh họa sự kiện, chưa phải wrapper production. Việc cộng dồn `stdout`/`stderr` không giới hạn có thể dùng hết bộ nhớ khi child xuất dữ liệu lớn. Trong production phải đặt **hạn mức**, stream ra đích phù hợp, dừng/cleanup khi vượt hạn và tránh log nội dung nhạy cảm. Sự kiện `error` có thể xảy ra nếu không khởi chạy được; `close` xảy ra sau khi process kết thúc và stdio streams đã đóng, dùng để tổng kết I/O. Một process có thể không trả exit code mà bị kết thúc bởi signal.

### 6.2. `execFile`: tiện cho output nhỏ, bounded

```javascript
import { execFile } from "node:child_process";

execFile(
  "/usr/bin/git",
  ["--version"],
  { encoding: "utf8", timeout: 10000, maxBuffer: 64 * 1024 },
  (error, stdout, stderr) => {
    if (error) {
      console.error("Git failed:", error.code ?? error.message);
      return;
    }
    console.log(stdout.trim());
  },
);
```

`execFile` giúp ít boilerplate khi output nhỏ. Nhưng `error` không chỉ là exit code: còn có lỗi spawn, timeout, buffer limit, permission. Ví dụ path `/usr/bin/git` chỉ đúng trên một số Unix systems. Nếu executable path lấy từ cấu hình, cần kiểm tra **nguồn cấu hình và ownership**.

### 6.3. `exec`: shell command string

```javascript
import { exec } from "node:child_process";

// Script text cố định, không nối input của request.
exec(
  "printf '%s\\n' ready | wc -l",
  { shell: "/bin/sh", timeout: 10000, maxBuffer: 64 * 1024 },
  (error, stdout) => {
    if (error) throw error;
    console.log(stdout.trim());
  },
);
```

`exec` tự chọn shell theo môi trường (POSIX thường `/bin/sh`, Windows thường `ComSpec/cmd.exe`), hoặc qua option `shell` cụ thể. Vì vậy string lệnh này **không portable sang Windows** như nguyên dạng: `printf` có thể không có, cách quote và pipe thay đổi, shell builtin và exit status khác nhau.

### 6.4. Tránh `shell: true` chỉ để xử lý dấu cách trong path

Sai tư duy:

```javascript
// KHÔNG DÙNG cho input không tin cậy:
// spawn("my-tool " + userFilename, { shell: true });
```

Đúng cách với executable thực:

```javascript
spawn("/opt/tools/my-tool", [userFilename], { shell: false });
```

Tất nhiên, nếu `userFilename` bắt đầu bằng `-` và tool xem nó là option, còn phải dùng `--` hoặc API/option đã kiểm chứng của **chính tool đó**. `shell: false` giảm command injection nhưng không tự giải quyết **option injection**.

## 7. Windows: CreateProcess, command line và `.bat`/`.cmd`

Trên POSIX, kernel API `execve` nhận **mảng argv**. Trên Windows, `CreateProcessW` nhận **một command-line string** cùng application name và môi trường/process flags. Nhiều runtime (.NET, Python, Node) cung cấp API **danh sách arguments** rồi thực hiện escaping/quoting để xây command line.

Điều này có nghĩa:

- `args = ["a b", "c"]` vẫn là cách **đúng nhất ở mức API host** để phân biệt hai arguments.
- Nhưng ở Windows, cách **chương trình đích tách command line thành argv** phụ thuộc runtime/parser của nó (C runtime, `CommandLineToArgvW`, parser custom hoặc CMD).
- Các ca `"` bên trong argument, dấu backslash ngay trước quote và chuỗi rỗng cần kiểm thử trên **executable đích**.
- Không lấy một kết quả thử trên `cmd.exe` rồi kết luận mọi `.exe` nhận argv giống nhau.

### 7.1. Gọi `.exe` trực tiếp thường là đường đơn giản nhất

Trên Windows, một chương trình host có thể tạo `C:\Tools\report.exe` và truyền args theo API. Nếu `report.exe` nhận input path `C:\Work Files\report.txt`, một element trong argument list đủ để giữ **ý định một argument**; không cần dựng chuỗi `"C:\Tools\report.exe \"C:\Work Files\report.txt\""` rồi chuyển cho CMD.

**Nhưng** đường dẫn có dấu cách trong `executable path` phải được thiết lập theo đúng API; không thêm ký tự quote **vào giá trị path** khi API đã có trường FileName/ApplicationName riêng.

### 7.2. `.bat` và `.cmd` là script của CMD

Một file `.cmd` hoặc `.bat` chứa **cú pháp batch**, không phải executable machine code kiểu `.exe`. Hành vi khi gọi một batch file từ API có thể đi qua CMD, kể cả khi ở lớp host có đặt `shell=False` trong những trường hợp được OS/runtime xử lý đặc biệt.

Vì vậy:

- Đừng xem `shell=False` là bằng chứng **không có CMD parsing** nếu target là batch file.
- Đừng tự ghép các biến input vào `cmd /c` string rồi chỉ escape kiểu POSIX.
- Ưu tiên viết wrapper batch với **tham số đơn giản, giới hạn, được kiểm thử**, hoặc chuyển phần xử lý input không tin cậy sang một `.exe`/API có argv rõ.
- Khi buộc chạy `.cmd`, kiểm tra đúng cơ chế quoting/escaping của **host language và CMD**, bao gồm dấu `&`, `|`, `>`, `%`, `!` và dấu nháy.

Tài liệu Python `subprocess` nêu lưu ý riêng cho batch-file behavior trên Windows khi cần chuyển **đối số không tin cậy**. Vì có edge cases phụ thuộc phiên bản, **không áp một quy tắc trộn `shell=True`/`shell=False` cho mọi target**; chọn executable trực tiếp khi có thể và kiểm thử thật đối với batch.

### 7.3. CMD khác PowerShell

CMD có `&`, `&&`, `||`, `|`, `>` và `%VAR%`. PowerShell có parser, command discovery, object pipeline, `$var`, call operator `&`, script blocks và stream redirection riêng. Chuyển nguyên một string viết cho Bash sang `cmd /c` hoặc `powershell -Command` sẽ **không tự trở thành một script hợp lệ**.

Nếu chương trình host cần chạy PowerShell, hãy phân biệt **gọi executable PowerShell** với **gọi script/command bên trong PowerShell**. Một PowerShell script được quản lý ở file riêng thường dễ kiểm soát hơn nhét code và user input vào string `-Command`.

## 8. PowerShell: call operator `&` không phải `Invoke-Expression`

PowerShell vừa là **shell**, vừa là runtime có thể gọi native executable. Một lời gọi:

```powershell
$exe = 'C:\Tools\report.exe'
$arguments = @('--input', 'C:\Work Files\report.txt', '--format', 'json')

# Chỉ chạy nếu executable đã được xác minh là công cụ được phép:
# & $exe @arguments
```

`&` là **call operator**: PowerShell sử dụng tên command/path trong `$exe` và áp mảng args bằng array splatting `@arguments`. Nó **không** giải thích một biến string chứa nguyên `"report.exe --input ... --format json"` thành command mới như người dùng gõ trong prompt.

### 8.1. Vì sao `& $commandLine` sai khi chứa cả args?

```powershell
$commandLine = 'Get-Date -Format yyyy-MM-dd'

# Sai: PowerShell thử tìm command có nguyên tên "Get-Date -Format yyyy-MM-dd".
# & $commandLine

$command = 'Get-Date'
$parameters = @{ Format = 'yyyy-MM-dd' }
& $command @parameters
```

`& $command` gọi đúng cmdlet, `@parameters` bind named parameters. Với native executable, **array splatting** thường thích hợp cho ordered argv, nhưng hành vi quoting native phải test theo PowerShell version và OS.

### 8.2. `Invoke-Expression` đánh giá lại command text

```powershell
# Không dùng với input không tin cậy:
# Invoke-Expression "Get-Content $userPath"
```

`Invoke-Expression` parse và **thực thi text như code PowerShell**. Dùng nó để sửa lỗi dấu cách là lựa chọn nguy hiểm. Với đường dẫn file, dùng `-LiteralPath` hoặc executable và danh sách arguments; với workflow nhiều bước, viết code PowerShell chính thức thay vì dựng code string.

### 8.3. Native argument passing thay đổi theo phiên bản PowerShell

Windows PowerShell 5.1 sử dụng **legacy native argument passing**; PowerShell 7.3+ có cơ chế mới và biến `$PSNativeCommandArgumentPassing` trên phiên bản hỗ trợ, với mode `Standard`, `Windows`, `Legacy`.

```powershell
$argsForNative = @(
    '--text', 'two words',
    '--empty', '',
    '--quote', 'a"b',
    '--unicode', 'Tiếng Việt'
)
```

Mảng có đầy đủ phần tử, nhưng **native argv thực nhận** có thể khác giữa Windows PowerShell 5.1, PowerShell 7.3+, target `.exe` và `.cmd`. Đặc biệt là chuỗi rỗng, embedded quote và backslash. Dùng executable kiểm tra argv thật, in số lượng và chuỗi escaped; output của `Write-Host $argsForNative` không phải chứng cứ.

### 8.4. `Start-Process` không thay thế hoàn toàn `&`

```powershell
# Windows: giả định có tool tin cậy thực sự tồn tại:
# $p = Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList '--version' -Wait -PassThru
# $p.ExitCode
```

`Start-Process` hữu ích khi cần process object, `-Wait`, `-PassThru`, redirect vào file và cách khởi chạy theo chính sách Windows. Nhưng `-ArgumentList` (kể cả nhận `string[]`) **không bảo đảm biên argv giống `ProcessStartInfo.ArgumentList`**. Cần kiểm chứng khi arguments có quote và empty args.

`Start-Process -Verb RunAs` có thể yêu cầu elevation trên Windows; nó **tạo process khác** chứ không nâng quyền hiện tại, không phù hợp để tự động chữa mọi lỗi Access Denied. Với automation không tương tác, thiết kế principal được provision thay vì trông đợi UAC prompt.

## 9. .NET/C#: `ProcessStartInfo.ArgumentList` và `UseShellExecute`

.NET hiện đại cho phép tách executable, argument list, working directory, environment và streams trong `ProcessStartInfo`.

### 9.1. Direct `ArgumentList` trên .NET hiện đại

```csharp
using System;
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/git",
    WorkingDirectory = "/home/app",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
info.ArgumentList.Add("--version");

using var process = new Process { StartInfo = info };
if (!process.Start())
    throw new InvalidOperationException("Cannot start Git");

// Chỉ là ví dụ với output rất nhỏ của --version.
string stdout = process.StandardOutput.ReadToEnd();
string stderr = process.StandardError.ReadToEnd();
process.WaitForExit();

if (process.ExitCode != 0)
    throw new InvalidOperationException(
        $"Git failed with exit {process.ExitCode}: {stderr}");

Console.WriteLine(stdout.Trim());
```

`ArgumentList` có trong .NET hiện đại (.NET Core 2.1+ và .NET 5+), **không phải API mặc định của Windows PowerShell 5.1/.NET Framework**. Nếu target runtime cũ, việc dựng `Arguments` string đòi hỏi quoting đúng cho target; không sao chép code dành cho .NET hiện đại sang .NET Framework rồi giả định vẫn chạy.

Mã ví dụ đọc stdout rồi stderr **tuần tự** chỉ vì output của `git --version` rất nhỏ. Với child tạo nhiều dữ liệu trên hai luồng, cách đọc tuần tự có thể **deadlock**; xem phần 12 để xử lý đồng thời.

### 9.2. `UseShellExecute` không phải nút “chạy trong Bash/CMD”

`UseShellExecute` của .NET chọn cách khởi chạy thông qua **OS shell/association** hoặc direct process API, tùy platform/runtime. Trên Windows, ShellExecute có thể hỗ trợ **file associations**, verbs (như `runas`) và chức năng Windows Shell. Nhưng điều này **không đồng nghĩa** luôn gửi đoạn text tới `cmd.exe /c`.

Khi cần quản lý `RedirectStandardInput`, `RedirectStandardOutput`, `RedirectStandardError`, đặt `UseShellExecute = false`. Nếu cần **ngôn ngữ shell thực**, hãy chỉ rõ shell executable và args.

### 9.3. `Arguments` và `ArgumentList` có hợp đồng khác nhau

`Arguments` là **một command-line string**; `ArgumentList` là các giá trị để runtime escape/join theo hợp đồng API. Trong các phiên bản hỗ trợ `ArgumentList`, chọn **một** cơ chế, không đồng thời set cả hai; đừng tự thêm quote vào nội dung mỗi argument khi đã dùng ArgumentList.

Trên Windows, child có parser argv tự viết vẫn có thể đọc khác dự đoán. Nếu cần empty argument, embedded quote, backslash hay Unicode, kiểm tra bằng executable in argv và đối chiếu dữ liệu gốc.

### 9.4. `Verb = "runas"` và stream redirection

Một process khởi chạy qua ShellExecute verb `runas` để yêu cầu UAC elevation không có semantics giống một child thông thường được host điều khiển qua redirected pipes. Cơ chế này còn có thể thay working directory, environment hoặc hành vi khi từ chối UAC. **Không** dùng nó làm lối thoát mọi lỗi permission; cần phân tách privileged helper có quyền và API ổn định.

## 10. Có thể không gọi chương trình ngoài: dùng API nội tại khi phù hợp

Trước khi so sánh direct invocation và shell invocation, đôi khi lựa chọn tốt nhất là **không tạo child process**. Rất nhiều việc shell thường làm được host language thực hiện với API có kiểu dữ liệu và lỗi rõ:

| Mục tiêu | Cách viết bằng shell thường gặp | API nội tại có thể dùng |
|---|---|---|
| Đọc nội dung tệp | `cat file`, `type file` | File/stream APIs, `Path.read_text`, `Get-Content` |
| Liệt kê thư mục | `ls`, `dir` | Filesystem directory enumeration |
| Đếm kích thước file | `wc -c file` | File metadata length / stream reading |
| Đổi tên file | `mv old new` | Filesystem rename/move API với no-overwrite policy |
| Kiểm tra SHA-256 | `sha256sum` | Crypto hashing APIs |
| Parse JSON | `jq` | JSON parser của runtime |
| Đọc biến môi trường | `printenv` | Environment APIs |
| Lấy danh sách process | `ps`, `tasklist` | OS/runtime process APIs, có policy |
| Chuyển text encoding | `iconv` | Encoding libraries rõ charset |

**Lợi ích:** ít phụ thuộc shell/tool version, dễ kiểm thử theo unit test, ít lỗi quoting/command injection và có exception/return values dạng cấu trúc. **Giới hạn:** API host cũng có lỗ hổng path traversal, symlink/TOCTOU, data validation, memory usage và permission; direct API không phải bảo đảm an toàn tuyệt đối.

### 10.1. Khi nào vẫn nên dùng công cụ ngoài?

Gọi executable ngoài hợp lý nếu:

- Công cụ cung cấp **chức năng chuyên sâu** không có sẵn trong host language (compiler, Git, FFmpeg, công cụ quản trị có hợp đồng).
- Tính đúng đắn/phạm vi bảo trì của công cụ được ưu tiên hơn việc tự viết lại thuật toán.
- Cần **cách ly process**, tách crash/memory usage, hoặc chạy một runtime khác.
- Có thể kiểm soát version, executable path, arguments, input, output và exit status.

Đừng tự viết một implementation tar/zip/git parser phức tạp chỉ để “tránh tạo process”; thay vào đó, chọn công cụ tin cậy và gọi **trực tiếp** khi có thể.

### 10.2. Khi nào shell thật sự tăng giá trị?

Shell phù hợp khi logic vốn là một **script thao tác nhiều công cụ và shell builtins**, ví dụ:

- Một build/deployment script có `trap`, pipeline, conditionals và expansion đã được review.
- Một script tương tác cho người vận hành, có job control và terminal.
- Một workflow legacy phụ thuộc `cmd.exe` batch syntax hoặc một Bash feature cụ thể.

Với ứng dụng server nhận request từ bên ngoài, shell thường nên được coi là **thành phần đặc biệt cần kiểm soát**, không phải tiện ích để tránh học process API.

## 11. Ranh giới giữa code và dữ liệu: command injection, option injection, argument injection

Mọi lời gọi từ ứng dụng nên phân biệt rõ hai loại đầu vào:

- **Code/operation được cho phép:** executable nào chạy, chương trình được phép làm gì, options nào cố định hoặc thuộc allowlist.
- **Dữ liệu:** path, search pattern, URL, tên report, giá trị một field, content của stdin.

### 11.1. Command injection khi dùng shell string

Giả sử ứng dụng cần kiểm tra một file mà user đặt tên:

```text
Tên bình thường:
  monthly-report.txt

Tên chứa ký tự shell:
  budget & echo UNEXPECTED
```

Nếu ứng dụng ghép:

```text
cmd = "type " + filename
invoke_shell(cmd)
```

trên CMD, `&` có thể được parse như toán tử ghép lệnh. Trên POSIX shell, các ký tự `;`, `&&`, `|`, `$(...)` cũng có thể ảnh hưởng mã lệnh. **Cách sửa đúng:** không truyền filename như một phần **của mã shell**; dùng direct process args hoặc API đọc file.

### 11.2. Direct invocation không ngăn option injection

Ngay cả khi bạn gọi:

```text
program = "some-tool"
args = [user_input]
shell = false
```

`user_input` vẫn có thể bắt đầu bằng `--config=`, `-o` hoặc option làm thay đổi hành vi của executable. Ở trường hợp đó, **program đích** mới là interpreter của options, không phải shell.

Các biện pháp phòng thủ theo hợp đồng tool:

1. Dùng `--` để dừng option parsing khi tool hỗ trợ.
2. Dùng named option cố định và **value được bind tách biệt** khi tool cho phép.
3. Dùng file descriptor/stdin thay vì biến filename thành option nếu giao thức hỗ trợ.
4. Allowlist flag và thao tác; không để user chọn arbitrary argument list có quyền nguy hiểm.
5. Dùng absolute path hoặc prefix `./` khi việc diễn giải filename theo option phụ thuộc định dạng tool (nhưng không giả định mọi platform tương đương).

Đừng coi câu nói “dùng mảng arguments là chống mọi injection” là đúng. Nó **loại một tầng shell parsing**, còn quyền của chương trình đích và syntax options vẫn cần quản lý.

### 11.3. Argument injection khi wrapper chuyển tiếp mù quáng

Một wrapper có thể gọi trực tiếp executable, nhưng lại chấp nhận một chuỗi “additional arguments” từ user, sau đó tự tách theo dấu cách. Ví dụ:

```text
--extra="--output ../shared/report.txt --force"
```

Tách string theo whitespace không thể khôi phục đúng quote/empty args; thậm chí các flag như `--force` có thể thay đổi phạm vi thao tác. Thay bằng **schema đầu vào typed** (tên output, format, threshold...) và host code chuyển từng field đã được kiểm tra thành arguments **do ứng dụng kiểm soát**.

### 11.4. Không chọn đường dẫn executable từ input chưa kiểm soát

```python
# Anti-pattern:
# executable = request.query["command"]
# subprocess.run([executable, "--version"], ...)
```

`shell=False` không giúp gì nếu user được **tự chọn executable**. Phải định nghĩa mapping **tên operation nghiệp vụ → executable được phép** trên server, không biến API thành “remote code execution service” chỉ vì argv được truyền đúng.

## 12. Luồng chuẩn và deadlock khi quản lý child process

Mỗi child process thường có ba kênh:

| Kênh | Hướng so với child | Dữ liệu |
|---|---|---|
| stdin (fd 0 / handle đầu vào) | Parent → child | Text, byte stream, yêu cầu |
| stdout (fd 1 / handle đầu ra) | Child → parent | Kết quả bình thường |
| stderr (fd 2 / handle lỗi) | Child → parent | Chẩn đoán, lỗi |

Với direct process APIs, ứng dụng có thể chọn **inherit**, **pipe**, **file** hoặc **ignore/null** riêng cho từng kênh. Không cần shell redirection `>`/`2>&1` để ghi stdout/stderr vào file.

### 12.1. Pipe buffer có dung lượng hữu hạn

Một deadlock phổ biến:

1. Parent tạo child, redirect stdout **và stderr** vào hai pipe.
2. Parent chỉ `ReadToEnd(stdout)` và chờ EOF.
3. Child viết nhiều dữ liệu vào stderr tới mức pipe stderr đầy, bị block.
4. Child không thể kết thúc/đóng stdout; parent cứ chờ stdout EOF.

Sơ đồ:

```mermaid
flowchart LR
    P["Parent đang chờ stdout EOF"] --> R["stdout pipe: chưa EOF"]
    C["Child đang chờ ghi stderr"] --> S["stderr pipe: đầy"]
    R -. "chờ child kết thúc" .-> C
    S -. "parent chưa đọc" .-> P
```

**Cách xử lý:** đọc stdout và stderr **đồng thời**, hoặc redirect một/both stream tới file có quản lý, hoặc dùng API `communicate()`/`subprocess.run()` phù hợp. Bản thân việc `WaitForExit()` trước khi drain cũng có thể gây deadlock nếu child bị block do pipe đầy.

### 12.2. Python `communicate()` và `subprocess.run()`

```python
import subprocess

# subprocess.run quản lý việc truyền stdin và thu các kênh output.
result = subprocess.run(
    ["/usr/bin/git", "--version"],
    input=None,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

print(result.returncode)
print(len(result.stdout), len(result.stderr))
```

Điểm lợi: `subprocess.run` sử dụng cơ chế thu output tránh kịch bản **đọc tuần tự hai pipe** tự viết sai. Nhưng `PIPE` vẫn tích lũy output trong bộ nhớ; nếu child xuất log vô hạn, phải chọn logging/streaming có giới hạn hoặc thiết kế process runner có quota.

### 12.3. .NET: drain stdout và stderr đồng thời

```csharp
using System;
using System.Diagnostics;
using System.Threading.Tasks;

var start = new ProcessStartInfo
{
    FileName = "/usr/bin/git",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
start.ArgumentList.Add("--version");

using var child = new Process { StartInfo = start };
child.Start();

Task<string> stdoutTask = child.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = child.StandardError.ReadToEndAsync();

await child.WaitForExitAsync();
string stdout = await stdoutTask;
string stderr = await stderrTask;

if (child.ExitCode != 0)
    throw new InvalidOperationException(stderr);

Console.WriteLine(stdout.Trim());
```

Đây là mô tả .NET hiện đại; `WaitForExitAsync` không có trong .NET Framework cũ. Nó giải quyết tình huống **hai pipes phải được drain đồng thời**, nhưng **không có timeout, size limit hoặc cancellation policy**. Không dùng nguyên mẫu với process không tin cậy có thể in output vô hạn.

### 12.4. Muốn truyền nội dung vào stdin phải đóng đầu ghi đúng lúc

Nếu child đọc đến EOF, parent viết dữ liệu rồi **không đóng stdin** sẽ khiến child tiếp tục chờ dù dữ liệu đã đủ. Ví dụ Python:

```python
import subprocess

result = subprocess.run(
    ["/usr/bin/wc", "-l"],
    input=b"one\ntwo\n",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=True,
    timeout=5,
)
print(result.stdout)
```

Ở đây `subprocess.run` xử lý việc gửi input và đóng kênh thích hợp. Chuỗi `b"one\n..."` là **byte literal Python có escape newline**, khiến `wc -l` nhận hai dòng. Với dữ liệu text, `text=True`/`encoding` cần nhất quán với encoding của child.

### 12.5. Có thật sự cần nối stderr vào stdout?

Nếu output là JSON/CSV máy đọc, **đừng gộp stderr vào stdout** chỉ cho dễ hiển thị: một dòng log lỗi sẽ làm hỏng protocol. Giữ stdout là dữ liệu, stderr là diagnostic; thu exit code và phân loại riêng. Chỉ gộp khi contract của process **cho phép** stream pha trộn, và hiểu rằng bạn có thể mất ranh giới lỗi/dữ liệu.

## 13. Không cần shell để tạo pipeline: nối process bằng API

Shell pipeline tiện vì `producer | consumer` rất ngắn. Tuy nhiên một ứng dụng có thể tạo **hai child process** và nối stdout của child thứ nhất vào stdin child thứ hai, đồng thời lấy exit code **của cả hai**.

### 13.1. Pipeline direct trong Python

```python
import subprocess

# Linux/Unix, giả định grep và wc có ở các path sau.
# stdout của grep được nối vào stdin của wc.
producer = subprocess.Popen(
    ["/usr/bin/grep", "-F", "--", "READY", "/data/input.txt"],
    stdout=subprocess.PIPE,
    stderr=None,  # Kế thừa stderr của parent để không tạo pipe chưa drain.
)

try:
    consumer = subprocess.Popen(
        ["/usr/bin/wc", "-l"],
        stdin=producer.stdout,
        stdout=subprocess.PIPE,
        stderr=None,
    )
except Exception:
    producer.kill()
    producer.wait()
    raise

# Parent phải đóng bản sao đầu đọc của pipe, để producer có thể nhận
# broken pipe nếu consumer đóng sớm.
assert producer.stdout is not None
producer.stdout.close()

try:
    consumer_output, _ = consumer.communicate(timeout=15)
    producer_code = producer.wait(timeout=15)
except subprocess.TimeoutExpired:
    consumer.kill()
    producer.kill()
    consumer.communicate()
    producer.wait()
    raise

if producer_code not in (0, 1):
    raise RuntimeError(f"grep failed with {producer_code}")
if consumer.returncode != 0:
    raise RuntimeError(f"wc failed with {consumer.returncode}")

print(consumer_output.decode("ascii").strip())
```

**Giải thích:**

- Không có `shell=True` hay shell script text; chương trình host làm công việc kết nối pipes.
- `producer.stdout.close()` đóng bản sao pipe trong parent, tránh làm producer không nhận biết đầu đọc đã đóng khi consumer kết thúc sớm.
- `producer_code` và `consumer.returncode` là **hai trạng thái độc lập**, thay vì chỉ status của stage cuối.
- Mẫu dùng `stderr=None` để kế thừa stderr của ứng dụng, không bắt vào memory pipe. Trong môi trường server, stderr cần được định tuyến tới log **có quyền và giới hạn phù hợp**, tránh output bí mật.
- `communicate(timeout=15)` kiểm soát consumer; `wait(timeout=15)` kiểm soát producer. Cleanup nếu timeout là cần thiết.

Đây là ví dụ **dạy cơ chế**, chưa quản lý process groups, timeout tổng hợp, giới hạn output, rate-limit, child descendants hoặc exception trong mọi nhánh. Với producer không tin cậy, phải dùng runner có quản lý **process tree và resource limits**, không sao chép nguyên đoạn này làm sandbox.

### 13.2. Hợp đồng của pipeline quan trọng hơn biểu tượng `|`

Khi quyết định dùng shell hay direct API cho pipeline, định nghĩa:

1. **Producer phải thành công không?** Ví dụ grep không match trả 1; đó là trạng thái nghiệp vụ hay lỗi?
2. **Consumer cần toàn bộ input hay được phép dừng sớm?** Dừng sớm có thể làm producer nhận broken pipe.
3. **Có cần thu từng mã thoát?** Nếu có, direct API hữu ích; với Bash có `PIPESTATUS`/`pipefail`, nhưng CMD không có tương đương dễ dùng.
4. **Định dạng dữ liệu là gì?** Text newline-delimited, JSON, bytes nhị phân hay frames?
5. **Dòng lỗi phải đi đâu?** Đừng mặc định gộp stderr vào JSON stdout.
6. **Hủy/timeout thế nào?** Khi consumer chết, producer có còn chạy không?

Một shell pipeline rất đẹp để **biểu đạt nhanh trên CLI**, nhưng trong server cần **error handling có cấu trúc** thì direct process graph thường dễ kiểm soát hơn.

### 13.3. Khi cần tự viết pipeline bằng stream

Trong Node.js, có thể `spawn()` hai child rồi gọi `producer.stdout.pipe(consumer.stdin)`, đồng thời đợi `close` của cả hai, xử lý `error` và broken pipe, thiết lập timeout/cancellation. Node stream `pipeline()` hỗ trợ forwarding errors/backpressure, nhưng **không tự thay thế** việc thu exit codes và giết children khi công việc thất bại.

Trong .NET có thể dùng `StandardOutput.BaseStream.CopyToAsync(child.StandardInput.BaseStream)` và đợi các task + process exits. Cần tránh deadlock, flush, đóng stdin khi EOF, giới hạn lượng dữ liệu và bảo toàn failure của từng process.

### 13.4. Khi shell vẫn đơn giản hơn

Một **script nội bộ đã được review**:

```bash
#!/usr/bin/env bash
set -o pipefail
grep -F -- "READY" "input.txt" | wc -l
```

có thể phù hợp cho cron/job có input tin cậy và log được kiểm soát. Nhưng `pipefail` có semantics riêng của Bash: nếu grep **không thấy match** và trả 1, toàn pipeline có thể được xem là thất bại dù output `wc -l` là 0. Cần định nghĩa chính sách, không chỉ bật option rồi coi mọi status nonzero đều là lỗi hệ thống.

## 14. Process lifecycle: bắt đầu, đợi, timeout, hủy và con cháu

Một API gọi chương trình ngoài cần biết process có thể:

- **Không khởi chạy được**: executable/path không tồn tại, permission denied, working directory sai.
- **Chạy và trả nonzero**: ứng dụng đích báo lỗi nghiệp vụ/hệ thống.
- **Bị signal/kill**: không phải exit code 0 hoặc một mã lỗi ứng dụng thông thường.
- **Chạy mãi**: chờ stdin, lock, network, console prompt hoặc deadlock.
- **Tạo grandchildren**: shell, compiler, build tool hoặc batch có thể tạo thêm process chưa tự kết thúc.

### 14.1. Timeout cần đi kèm cleanup

Trong Python:

```python
import subprocess

try:
    result = subprocess.run(
        ["/usr/bin/git", "--version"],
        timeout=10,
        capture_output=True,
        check=False,
    )
except subprocess.TimeoutExpired:
    # subprocess.run() xử lý timeout/kill/wait của child trực tiếp.
    # Điều đó không bảo đảm mọi descendant cũng đã bị dừng.
    raise RuntimeError("The child timed out")
```

`subprocess.run()` xử lý timeout của process trực tiếp theo API. Nhưng nếu child spawn grandchildren (đặc biệt khi qua shell), các process kia có thể tồn tại sau timeout, thậm chí giữ pipe handles làm parent chờ EOF. Muốn hủy **cả nhóm**, cần dùng process group/session trên Unix hoặc cơ chế quản lý process như Job Objects trên Windows, với kiểm soát và quyền thích hợp.

### 14.2. Kill một PID không luôn đồng nghĩa dừng toàn workflow

```text
parent-server
  └─ shell (process A)
       ├─ compiler (process B)
       └─ postprocessor (process C)
```

Nếu chỉ kill process A, B/C có thể tiếp tục. Một số shell gửi signal cho job/children trong những tình huống, nhưng không thể mặc định mọi platform và API bảo đảm điều đó.

Thiết kế robust cần nêu:

1. Process group/job object nào sở hữu cả workflow?
2. Tín hiệu **graceful termination** trước, rồi force kill sau hạn nếu cần?
3. Có chờ child close và drain pipes không?
4. Có xóa workspace tạm thuộc **đúng workflow** sau khi tất cả process dừng không?
5. Side effects một phần được ghi nhận/rollback ra sao?

### 14.3. Interactive child và terminal

Nhiều chương trình hoạt động khác khi có TTY: prompt xác nhận, màu ANSI, progress bars, line buffering hoặc terminal resizing. Một process được gọi từ server với stdin là pipe/EOF **không có terminal tương tác**, dù lệnh chạy bình thường khi developer gõ tay.

Với automation, dùng **non-interactive flags do tool cung cấp**, thiết lập stdin rõ ràng, timeout, và không mở UAC/sudo password prompt nếu không có người vận hành. Chỉ tạo PTY khi tác vụ **thật sự cần** trải nghiệm terminal và có thể quản lý tương tác/resize/cancel.

### 14.4. Process start không phải process success

Một API trả “đã tạo process” không đồng nghĩa **công việc thành công**. `spawn()`/`Start()` có thể thành công, nhưng process vẫn trả 1 hoặc bị signal. Hãy phân biệt ba trạng thái:

```text
START_FAILED (không có child chạy)
STARTED -> EXITED(code 0 / code khác 0)
STARTED -> SIGNALLED / CANCELED / TIMED_OUT
```

Log và API trả về nên chứa sự phân loại đó, cùng stdout/stderr được giới hạn, chứ không chỉ một Boolean `success` mơ hồ.

## 15. Working directory, PATH và environment của child

Child process thừa hưởng hoặc được gán môi trường làm việc: working directory, environment variables, user identity, inherited file descriptors/handles và platform settings. Đây là nguồn lỗi lớn khi code chạy ổn trên máy dev nhưng thất bại trong CI/service.

### 15.1. `cwd` nên là cấu hình được kiểm soát

```python
import subprocess

result = subprocess.run(
    ["/usr/bin/git", "status", "--porcelain"],
    cwd="/home/app/repository",
    capture_output=True,
    text=True,
    check=False,
    timeout=15,
)
```

Nếu không set `cwd`, child thường kế thừa **current working directory của parent**. Nhưng khi chạy từ IDE, systemd, Task Scheduler, Docker hoặc web server, cwd có thể khác thư mục chứa source. Không dùng đường dẫn tương đối với kỳ vọng “lúc nào cũng ở thư mục dự án”.

Lưu ý: `cwd` chỉ là path tại lúc tạo process; nếu cwd hoặc các entry bên trong có thể bị người khác thay thế, cần kiểm soát ownership/ACL và xử lý TOCTOU theo threat model.

### 15.2. Đừng copy toàn bộ environment nếu không cần

```python
import os
import subprocess

# Ví dụ POSIX, cần cấu hình locale và PATH tối thiểu.
# Nên nêu rõ những biến thực sự cần bởi executable đích.
child_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C.UTF-8",
}

result = subprocess.run(
    ["/usr/bin/grep", "--version"],
    env=child_env,
    capture_output=True,
    timeout=10,
)
```

Environment tối thiểu **có thể làm hỏng** tool cần `HOME`, certificate paths, temp dir hoặc OS-specific vars. Vì vậy “minimal” nghĩa là **allowlist đủ dùng theo hợp đồng**, không phải xóa tất cả một cách máy móc. Trên Windows, một số biến hệ thống có thể cần để target hoạt động; với Unicode môi trường cần API đúng.

Không cho child có quyền cao tự kế thừa biến untrusted như các module search paths, plugin configs, proxy hoặc token mà nó không cần.

### 15.3. PATH resolution và alias/function chỉ thuộc shell tương ứng

Trong Bash, `type -a name`, `command -v name` có thể phân giải builtin/function/command. Trong PowerShell, `Get-Command -All` có thể trả Alias, Function, Cmdlet, Script và Application. Trong direct API, **không tồn tại shell alias/function** trừ khi bạn thật sự chạy shell tương ứng.

Ví dụ:

```text
Shell:
  alias ll='ls -l'
  ll

Direct:
  executable = "ll"      # Không phải executable nếu chỉ có alias trong shell.
```

Tương tự, `cd` và `export` là shell builtins/cú pháp; ứng dụng nên đặt `cwd`/`env` qua process API, không khởi chạy `sh -c 'cd ...; export ...; tool'` chỉ để thiết lập hai thuộc tính mà API đã hỗ trợ.

### 15.4. `HOME`, `USERPROFILE` và cấu hình ngầm

Ngay cả khi executable path được cố định, công cụ như Git, compiler hoặc package manager có thể đọc **cấu hình người dùng** theo `HOME`/`USERPROFILE`, working directory hoặc system config. Nếu bạn muốn reproducible build, hãy định nghĩa config và cách cô lập, kiểm soát plugin/hooks theo chính sách công cụ.

Một lệnh `git status` có thể chịu tác động của repository config, hooks và safe-directory checks tùy command/version. Không xem “direct child” là sandbox tuyệt đối.

## 16. Encoding và dữ liệu: byte pipe khác object pipeline

Direct process API thường trao đổi qua **byte streams**. Encoding xuất hiện khi ứng dụng **giải mã stdout**, **mã hóa stdin** hoặc **truyền arguments sang OS/runtime**. Khi shell tham gia, có thêm một tầng xử lý locale, quote, expansion và đôi khi encoding.

### 16.1. Không phải mọi stdout đều là UTF-8

Một native executable có thể xuất:

- UTF-8 text không BOM.
- Text theo locale/code page hiện tại.
- UTF-16 hoặc một encoding khác.
- Bytes nhị phân (ảnh, zip, protocol frames).
- ANSI escape/control sequences để hiển thị terminal.

Nếu dùng `text=True, encoding="utf-8"` trong Python, bạn **đang quyết định** stdout là UTF-8. Nếu tool phát bytes theo code page khác, decode có thể lỗi hoặc sinh dữ liệu sai. Với output nhị phân, **để bytes nguyên trạng** và không gọi `.decode()` bừa.

### 16.2. PowerShell pipeline khác native byte pipeline

PowerShell cmdlets thường truyền **.NET objects** qua pipeline. Khi kết nối một native program với cmdlet hoặc native program khác, PowerShell có những cơ chế chuyển đổi text/bytes tùy version và command position. Vì thế:

```powershell
Get-ChildItem -LiteralPath 'C:\Data' |
    Select-Object Name, Length
```

khác về bản chất với CMD:

```bat
dir "C:\Data" | findstr /C:".txt"
```

PowerShell pipe giữa cmdlets chuyển objects, CMD pipe đưa stdout text tới stdin của consumer. **Không** giả định object `FileInfo` tự biến thành một dòng filename chính xác mà một native tool mong đợi.

### 16.3. Dữ liệu nhị phân nên tránh xử lý qua shell text filter

Nếu ứng dụng muốn truyền bytes của ảnh, archive hoặc một protocol tới tool, dùng direct `stdin/stdout` pipes hoặc file API **ở chế độ nhị phân**. Không dùng `echo`, `for /f`, `findstr` hoặc `Get-Content` mặc định text để dựng lại byte stream tùy ý.

Trong các workflow số hóa/backup, chỉ một byte thay đổi cũng đủ làm checksum khác. Cần test binary round-trip và xác định liệu chương trình xử lý newline hoặc BOM không.

### 16.4. Unicode trong argv và đường dẫn Windows

Trên Windows, các process APIs có biến thể Unicode (như `CreateProcessW`) và command-line text kiểu UTF-16; một số chương trình cũ dùng ANSI APIs hoặc conversion theo code page nên vẫn có thể nhận tên file Unicode sai.

Trên Unix, arguments/path thường là dãy bytes ngoại trừ byte NUL. Ứng dụng host encode Unicode string sang bytes theo cơ chế/runtime/locale của mình. Vì thế **đường dẫn chứa tiếng Việt** cần kiểm thử trên executable và OS cụ thể, không chỉ kiểm tra shell quote.

## 17. Quyền thực thi và ranh giới bảo mật

Gọi trực tiếp tránh shell parsing nhưng **không hạ quyền process**. Child thường chạy với identity/capabilities/ACL của parent hoặc identity mà runner đã chỉ định theo OS API. Nếu ứng dụng web có quyền ghi database backups, một executable do nó gọi trực tiếp vẫn có thể dùng quyền ấy.

### 17.1. Chọn identity riêng cho tool nguy hiểm

Nếu chương trình ngoài có thể:

- Giải nén file không tin cậy.
- Parse media/document phức tạp.
- Thực hiện build từ source của người dùng.
- Kết nối mạng hoặc ghi dữ liệu vào storage.

thì nên cân nhắc chạy trong **sandbox/container/service identity** với quyền filesystem/network/CPU/memory/time phù hợp. `shell=False` không có nghĩa tool được sandbox.

### 17.2. Không gọi shell để tự nâng quyền

Anti-pattern:

```text
sudo sh -c "<constructed command from user input>"
powershell -Command "<constructed command>" with elevated token
cmd /c "<constructed command>" under a high-privilege scheduled task
```

Trường hợp này ghép cả **quyền cao** và **parser ngôn ngữ lệnh**. Một lỗi quoting hay PATH có thể biến dữ liệu thành operation ngoài phạm vi. Nếu cần quyền quản trị cho một bước, nên provision một **helper với executable/path/arguments được kiểm soát**, tự validate ở privileged boundary.

### 17.3. Process creation không phải authorization

Process API chỉ giúp tạo tiến trình và nối streams. Nó không tự xác nhận user được phép yêu cầu action `delete`, `publish` hay `restart service`. Backend vẫn phải:

1. Xác thực identity của caller.
2. Kiểm tra authorization theo operation/resource.
3. Validate và giới hạn arguments/paths.
4. Chạy tool dưới quyền tối thiểu.
5. Audit outcome và xử lý partial failure.

Một API server `/run?cmd=...` không trở nên an toàn chỉ nhờ chuyển từ `exec()` sang `spawn()` nếu caller vẫn có thể chọn bất kỳ executable nào.

## 18. Những lỗi thường gặp khi chuyển môi trường

### 18.1. Phụ thuộc PATH và executable tồn tại

Dev có thể có Git ở `/usr/bin/git`, nhưng Windows dùng đường dẫn khác và image container nhỏ chưa cài Git. Giải pháp là **cấu hình executable path từ deployment tin cậy**, xác minh file/version khi startup, không để request tùy ý chọn command.

### 18.2. Shell không tồn tại hoặc không đúng phiên bản

Một container tối giản có thể không có Bash. Trên Unix `/bin/sh` cũng không chắc là Bash; trên Windows CMD khác PowerShell. Gọi direct giúp giảm phụ thuộc shell, nhưng vẫn cần xác minh executable và runtime libraries có sẵn.

### 18.3. Shell builtin không phải executable

`cd`, `export` và `alias` thường là builtins hoặc cú pháp shell. `spawn("cd", ...)` không là cách đổi directory của child, còn `sh -c 'cd /tmp'` không đổi cwd của parent. Dùng thuộc tính `cwd` và `env` của process API.

### 18.4. Lẫn lộn quote của shell và argument list

Trong direct API, giá trị `"/data/my file.txt"` nên là một string chứa đường dẫn **không có quote thêm bên trong**. Nếu tự nhét dấu `"` vào giá trị khi API đã có một argument slot, target có thể nhận quote như dữ liệu. Trong shell script, quote lại có nghĩa cú pháp và phải theo đúng parser.

### 18.5. Dùng `shlex.split()` như một cơ chế chống injection

`shlex.split()` của Python tách string theo quy tắc shell-like, không xác thực command nào được phép. Nếu user chọn cả executable và options, việc chuyển string thành list vẫn cho phép họ quyết định hành vi. Cần schema **operation → executable cố định → arguments được validate**, không parse một “command line” do user chọn.

### 18.6. Buffer output có hạn

`exec()`/`execFile()` trong Node có `maxBuffer`; Python `capture_output=True` có thể tiêu thụ bộ nhớ theo kích thước output; .NET đọc hai streams sai thứ tự có thể deadlock. Cần quota/max bytes, streaming hoặc file log có rotation, không chỉ timeout.

### 18.7. Chương trình muốn tương tác dù chạy trong server

CLI có thể hỏi xác nhận, password, mở pager hoặc đợi TTY. Trong CI/headless, dùng noninteractive flags **do công cụ hỗ trợ**, thiết lập stdin và timeout. Không xây giải pháp bằng cách tự động nhập mật khẩu quản trị qua shell.

### 18.8. Status bị pipeline và lệnh log che

```bash
important-tool | tee "build.log"
echo "done"
```

Đây là anti-pattern nếu cần biết status `important-tool`. Shell có thể lấy status cuối pipeline (`tee`) và lệnh `echo` cuối có thể làm script trả 0. Dùng `pipefail` trong Bash khi phù hợp hoặc direct API thu mã của từng process.

### 18.9. Tạo process thành công chưa phải công việc hoàn tất

`Start-Process`, Node `spawn()` hay .NET `Process.Start()` có thể tạo child thành công nhưng **child vẫn thất bại**. Đợi process kết thúc, đọc exit code, xử lý signal, timeout và xác minh output/hậu điều kiện. Đối với PowerShell `Start-Process` khi cần mã exit, xem `-Wait -PassThru`.

### 18.10. Nhiều tầng parser trên Windows

Ứng dụng Python → `cmd.exe` → PowerShell → native `.exe` có nhiều vòng phân tích `"`, `^`, `%VAR%`, `$var` và backslash. Mỗi tầng có semantics riêng; càng nhiều tầng, càng khó giữ input là data. Giảm xuống **direct executable** hoặc **gọi file script đã review với args** khi cần.

## 19. Một thiết kế thực tế: dịch vụ đếm dòng khớp trong tệp upload

Backend nhận request có cấu trúc:

```json
{
  "operation": "count_matching_lines",
  "input_id": "upload-4b2f",
  "pattern": "READY"
}
```

Server có quyền đọc tệp upload đã cấp cho caller, nhưng **không cho caller cung cấp path tùy ý** trên server. Lựa chọn đúng có thể là (1) không spawn process, (2) direct spawn công cụ đã biết, hoặc (3) script workflow đã review nếu thực sự cần shell.

### 19.1. Anti-pattern: dựng shell command từ request

```python
# KHÔNG DÙNG với input từ HTTP request:
# command = f"cat {request['path']} | grep {request['pattern']} | wc -l"
# subprocess.run(command, shell=True, ...)
```

Sai ở nhiều tầng: dữ liệu thành command text, path traversal và quoting không có schema, ba processes chỉ để đếm dòng, trạng thái producer có thể bị che, khó đặt timeout/process tree policy.

### 19.2. Không gọi chương trình ngoài khi host language làm được

```python
from pathlib import Path

# get_authorized_upload_path là API trusted:
# xác thực caller, ánh xạ ID sang storage path được phép.
path: Path = get_authorized_upload_path(request["input_id"])
pattern: bytes = request["pattern"].encode("utf-8")

count = 0
with path.open("rb") as stream:
    for line in stream:
        if pattern in line:
            count += 1
            if count > 1_000_000:
                raise ValueError("Too many matching lines")
```

**Lợi ích:** không shell parser, không child process, dễ test, kiểm soát file handle và semantics đếm dòng. Tuy vậy, code minh họa chưa xử lý file size/time limits, path races, input validation, Unicode/case matching hoặc storage authorization. Giới hạn số match không phải giới hạn tổng số bytes phải đọc.

### 19.3. Nếu cần native tool, gọi trực tiếp

```python
import subprocess

path = get_authorized_upload_path(request["input_id"])
pattern = validate_literal_pattern(request["pattern"])

result = subprocess.run(
    ["/usr/bin/grep", "-F", "-c", "--", pattern, str(path)],
    capture_output=True,
    check=False,
    text=True,
    encoding="utf-8",
    timeout=20,
)

if result.returncode == 0:
    count = int(result.stdout.strip())
elif result.returncode == 1:
    count = 0
else:
    raise RuntimeError(f"grep exited {result.returncode}")
```

Giải thích: executable được server lựa chọn; input path đến từ **authorized upload ID**; pattern được validate; `-F` chọn literal matching, `-c` đếm dòng, `--` ngăn option parsing theo GNU grep. Child không thể hiểu `|`/`&&` từ pattern như shell command. Nhưng cần kiểm tra **đường dẫn executable**, quyền runtime, size limits và policy sandbox.

### 19.4. Workflow nhiều bước nên thành code/script được review

Nếu nghiệp vụ cần giải nén → validate → compile → publish, có thể dùng script Bash/PowerShell **được version-control và bảo vệ quyền sửa**, rồi gọi script bằng **file path và argument list** thay vì dựng một `-c` string từ request. Script bên trong vẫn phải validate input, giới hạn quyền, thu mã từng bước và xử lý partial failures.

**Chọn shell vì cần ngôn ngữ điều phối**, không phải vì một pipeline một dòng trông ngắn hơn cách viết process API.

## 20. Ma trận kiểm thử trước khi đưa process invocation vào CI/CD

Một lời gọi child cần được kiểm thử cả **cú pháp argv**, **dữ liệu I/O**, **vòng đời** và **ranh giới quyền**:

| Tình huống | Dữ liệu hoặc môi trường | Điều cần xác minh |
|---|---|---|
| Một argument thường | `alpha` | Child nhận đúng một argument |
| Đường dẫn có khoảng trắng | `my report.txt` | Không bị tách thành hai |
| Argument rỗng | `""` | Có được truyền và bảo toàn đúng không |
| Quote bên trong | `a"b` | Native argv vẫn đúng theo target runtime |
| Chuỗi Unicode | `Tiếng Việt` | Không bị lỗi encoding/chuyển mã |
| Dấu shell | `a&b`, `x;y` | Direct call không biến thành lệnh khác |
| Dấu `-` đầu dữ liệu | `-report.txt` | Program không coi là option ngoài ý muốn |
| Có glob | `*.log` | Direct call không tự mở rộng, trừ khi tool tự xử lý |
| Executable không tồn tại | Sai path | Lỗi spawn/ENOENT phân biệt với exit nonzero |
| Permission denied | Không có quyền execute | Spawn failure được phân loại |
| Child trả 0 | Tool thành công | Success đúng và dữ liệu đúng |
| Child trả 1 / mã nghiệp vụ | Tool như grep không match | Phân biệt “không có dữ liệu” với lỗi |
| Child bị signal | Process bị dừng | Không lẫn với exit code 0 |
| Không có stdin | CLI chờ input | Không treo vô hạn, timeout hữu hạn |
| stdout rất lớn | Nhiều MB/GB | Stream/limit, không dùng hết memory |
| stderr rất lớn | Child in chẩn đoán | Không deadlock do không drain |
| Consumer đóng sớm | Pipe bị đóng | Xử lý broken pipe và child cleanup |
| Timeout | Child sleep lâu | Terminate/wait, không để zombie/descendants ngoài policy |
| CWD khác | Task Scheduler/systemd | Path và config không phụ thuộc cwd của dev |
| PATH bị thay | Có executable trùng tên | Chỉ dùng tool tin cậy theo deployment policy |
| Environment thiếu | HOME/PATH/TMPDIR/... | Fail rõ hoặc cung cấp allowlist đủ dùng |
| CMD batch từ Windows | Target `.cmd` | Test đúng lớp CMD parsing |
| Shell version khác | `/bin/sh` vs Bash | Không dùng bashisms sai interpreter |
| Đầu ra binary | Bytes không phải UTF-8 | Không dùng text decoding |
| User request chọn operation | Input ngoài allowlist | Bị từ chối trước khi tạo process |

### 20.1. Fixture kiểm tra argv

Muốn chứng minh biên arguments, **đừng chỉ in lại mảng ở parent**. Cần một executable **đích thực** in số argument sau khi target runtime đã parse. Ví dụ định dạng output:

```text
argc=5
arg[0]=""
arg[1]="two words"
arg[2]="a\"b"
arg[3]="Tiếng Việt"
arg[4]="-leading-dash"
```

Đây là **định dạng kết quả minh họa**, không phải kết quả đã kiểm thử. Fixture nên ghi JSON escaped hoặc hex/byte lengths để phân biệt dấu cách, tab, quote và empty string. So sánh Windows PowerShell 5.1, PowerShell 7.3+, native exe và batch target nếu ứng dụng hỗ trợ nhiều môi trường.

### 20.2. Unit test không thay thế integration test

**Unit test** kiểm tra config, operation allowlist, arguments schema, timeout, selected executable, error mapping và logging policy, có thể mock process runner. **Integration test** dùng executable thật để xác nhận argument parsing, encoding, stdout/stderr, nonzero codes, signals và cancellation trên OS mục tiêu.

Không cần thực thi command phá hoại để kiểm thử nhánh lỗi: một fixture trả exit 7 hoặc in 1 MB dữ liệu là đủ để chứng minh status/stream policies. Các test permission nên chạy trong sandbox với identity và ACL được provision trước, không tự đổi quyền của máy thật.

### 20.3. Kỳ vọng có thể phụ thuộc platform

Ví dụ test:

```text
IF target is a native executable with a compatible argv parser:
    expect the intended argument boundaries.
ELSE IF target is a batch script:
    expect additional CMD parsing; verify escaping separately.

IN ALL CASES:
    arbitrary user input must not select a new executable/operation;
    stdout/stderr and exit status must be recorded independently.
```

Đặc biệt, “một lời gọi chạy được trên Linux” không chứng minh nó chạy đúng trên Windows, vì Windows API nhận command-line string và target runtime tách lại args theo quy tắc riêng.

### 20.4. Tạo một contract thống nhất cho process runner

Trong hệ thống lớn, nên gom việc gọi chương trình ngoài qua một **process-runner layer** với dữ liệu:

```text
ProcessRequest:
  executable_id: "grep-v1"     # khóa allowlist, không phải raw arbitrary path
  args: ["-F", "--", "READY", "input.txt"]
  cwd: "/managed/workdir"
  env_profile: "minimal-utf8"
  stdin_policy: "closed"
  stdout_policy: "bounded-memory" or "stream"
  stderr_policy: "bounded-log"
  timeout_ms: 20000
  identity_profile: "unprivileged-worker"

ProcessResult:
  start_status: STARTED / START_FAILED
  termination: EXITED / SIGNALLED / TIMED_OUT / CANCELED
  exit_code: nullable integer
  stdout: bounded bytes or artifact handle
  stderr: bounded bytes or log handle
  truncated: boolean
```

Đây là **schema kiến trúc minh họa**, không phải cấu hình của một thư viện có sẵn. Lợi ích là mọi tác vụ đều tuân thủ cùng chính sách security, logging, resource quotas và lifecycle, thay vì mỗi lập trình viên tự ghép command string riêng.

## 21. Bài tập thực hành có đáp án

### Bài A — Chọn direct hay shell cho một công cụ

**Tình huống:** Backend cần gọi `ffmpeg` với input path có dấu cách, output path cố định và các options định trước. Có cần shell không?

**Đáp án:** Thường **không**. Chọn executable FFmpeg đã được xác minh và truyền danh sách arguments bằng process API; dùng `cwd`, môi trường, timeout và stdio riêng. Shell không giúp ích nếu không cần pipe, glob hay các builtins. Cần sandbox vì FFmpeg xử lý media không tin cậy; direct invocation không thay thế sandbox.

### Bài B — `subprocess.run(["echo", "hello"])` có luôn dùng shell?

**Đáp án:** Không. `subprocess.run([...])` mặc định `shell=False`. Trên một số Unix, `echo` còn có external executable; nhưng trên Windows `echo` là **CMD builtin**, nên direct `echo` có thể không tìm thấy executable. Với dữ liệu cần in, ứng dụng nên dùng `print()` của host.

### Bài C — Shell operator trong một argument direct

```python
subprocess.run(["/usr/bin/printf", "%s", "a | b"], check=True)
```

**Câu hỏi:** `|` có tạo pipeline không?

**Đáp án:** Không. `"a | b"` là **một argument** cho `printf`, không phải cú pháp shell. Nếu target executable xử lý chuỗi theo cách riêng thì đó là logic của target, không phải shell pipeline.

### Bài D — Vì sao `shell=True` không cần thiết cho đường dẫn có dấu cách?

**Đáp án:** List args đã giữ ranh giới. `["--input", "my report.txt"]` tạo hai arguments và giữ dấu cách trong phần tử thứ hai. Đưa qua shell chỉ thêm parsing/escaping và nguy cơ injection.

### Bài E — Khi nào shell thực sự hợp lý?

**Tình huống:** Script nội bộ dùng vòng lặp Bash, `trap` để cleanup, glob và nhiều bước điều kiện đã review. Nên gọi thế nào từ backend?

**Đáp án:** Giữ nó thành **file script được bảo vệ**, gọi interpreter đã kiểm soát với **path script và từng đối số riêng**, không nối input vào `bash -c "..."`. Bên trong script vẫn cần quote đúng và kiểm soát exit code.

### Bài F — `execFile()` hay `exec()` trong Node?

**Tình huống:** Chỉ cần chạy `git --version` và đọc output nhỏ.

**Đáp án:** `execFile(file, ["--version"], ...)` thích hợp khi target là native executable và output bounded. `exec("git --version", ...)` gọi shell không cần thiết. Nếu output rất lớn/streaming, `spawn` thích hợp hơn.

### Bài G — Mảng arguments đã chống tất cả injection?

**Đáp án:** Không. Nó giảm **shell command injection**, nhưng còn option injection khi user input bắt đầu bằng `-`, arbitrary executable selection, path traversal và sai authorization. Host phải allowlist operation/tool/options và validate path/arguments.

### Bài H — Gọi `cd` từ process API để đổi cwd

**Câu hỏi:** Vì sao direct `spawn("cd", ["/work"])` không là cách phù hợp?

**Đáp án:** `cd` thường là shell builtin, không phải executable độc lập; process con dù đổi cwd cũng không đổi cwd của parent. Dùng option `cwd="/work"` trên lời gọi cần chạy.

### Bài I — Lệnh `grep` không tìm thấy

**Tình huống:** `grep` trả exit code 1. Có nên tự động retry bằng shell hoặc root?

**Đáp án:** Không. Theo hợp đồng grep, 1 thường nghĩa là **không có dòng khớp**, khác với lỗi bắt đầu process hoặc lỗi đọc file. Ứng dụng phải phân loại mã theo tool. Nâng quyền không biến một kết quả nghiệp vụ thành thành công và có thể gây tác động ngoài ý định.

### Bài J — Vì sao parent không nên đợi child trước khi đọc pipe?

**Đáp án:** Nếu child xuất quá nhiều bytes lên stdout/stderr và pipe đầy, child có thể block chờ parent đọc, trong khi parent đang chờ child kết thúc. Dùng `communicate()` hoặc drain streams đồng thời, kèm giới hạn output và timeout.

### Bài K — Child đã start nhưng sau đó trả 13

**Câu hỏi:** Process runner có được trả success chỉ vì `Start()` đã trả true?

**Đáp án:** Không. Start success chỉ xác nhận process **được tạo**, không xác nhận công việc đã hoàn tất. Phải đợi exit và phân loại exit code 13 là failure theo contract, kiểm tra stderr/output nếu cần.

### Bài L — Có dùng `PIPESTATUS` trong CMD được không?

**Đáp án:** Không. `PIPESTATUS` là Bash-specific; CMD thông thường không cung cấp builtin tương đương cho từng stage và không có `set -o pipefail`. Nếu cần status producer/consumer trên Windows, dùng process API hoặc tách các bước và kiểm tra riêng.

### Bài M — Empty argument trên Windows

**Tình huống:** Parent có list `["--tag", "", "--name", "x"]`. Độ dài list có chứng minh native executable nhận cả empty arg không?

**Đáp án:** Chưa đủ. Windows dùng command-line string ở OS API và target runtime có parser riêng; PowerShell version/batch file còn thêm behavior. Dùng **argv-printing fixture** chạy trong môi trường thật, so count và từng argument sau khi target parse.

### Bài N — `Start-Process -ArgumentList` có giống `ArgumentList` của .NET?

**Đáp án:** Không thể xem chúng là tương đương trong mọi trường hợp. `Start-Process -ArgumentList` có cách ghép command line riêng; `ProcessStartInfo.ArgumentList` trên .NET hiện đại cung cấp list API cho runtime escape. Embedded quotes/empty strings phải test theo API và target cụ thể.

### Bài O — Vì sao `UseShellExecute=true` không đồng nghĩa `cmd /c`?

**Đáp án:** Trong .NET, ShellExecute liên quan **Windows Shell/association/verbs**, không phải luôn khởi chạy một command interpreter. Nếu thực sự cần cú pháp CMD, hãy chỉ định CMD theo thiết kế; nếu cần redirect streams, thông thường dùng `UseShellExecute=false`.

### Bài P — Native stdout là bytes hay JSON object?

**Câu hỏi:** Vì sao stdout của một `.exe` gọi qua direct API không mặc định là PowerShell/.NET object?

**Đáp án:** Pipe chuẩn vận chuyển **bytes**; host có thể decode text hoặc parse JSON nhưng phải thực hiện bước đó. PowerShell cmdlets truyền objects trong pipeline của PowerShell, không phải mọi native executable cũng phát object có schema.

### Bài Q — Timeout có dừng toàn bộ cây process?

**Đáp án:** Không bảo đảm. API có thể kill process trực tiếp, nhưng shell/compiler/build tool có descendants còn chạy. Cần process group/session, Windows Job Object hoặc cơ chế runner phù hợp, cleanup và đợi children, theo OS và quyền.

### Bài R — Có nên dùng `shlex.split(user_command)` để tránh `shell=True`?

**Đáp án:** Không nếu user được chọn **arbitrary command/flags**. Tách thành list không ngăn việc user điều khiển executable hoặc option có tác dụng nguy hiểm. Thiết kế API input thành operation/fields có allowlist và build args từ dữ liệu đã validate.

### Bài S — Input file có tên Unicode và dấu cách

**Tình huống:** Một ứng dụng gọi tool bằng `C:\Tài liệu\Báo cáo năm.txt`. Có nên gửi một chuỗi command qua CMD để quote dễ hơn không?

**Đáp án:** Thường không. Chọn API direct có hỗ trợ Unicode, đặt path thành **một argument**, và kiểm thử executable đích nhận đúng tên/encoding. CMD thêm lớp parser/code page có thể làm lỗi phức tạp hơn.

### Bài T — Thiết kế một process runner an toàn

**Yêu cầu:** Nêu ít nhất sáu điều kiện khi backend được phép gọi một executable ngoài.

**Đáp án:** (1) Operation được authorized; (2) executable chọn từ allowlist/deployment tin cậy; (3) arguments typed/validated không bị đổi thành command string; (4) working directory và environment kiểm soát; (5) stdin/stdout/stderr có giới hạn và encoding rõ; (6) timeout/cancellation/process-tree cleanup; (7) identity quyền tối thiểu; (8) kiểm tra exit status/hậu điều kiện và log có chọn lọc. Shell chỉ được thêm khi workflow thực sự cần cú pháp shell đã review.

## 22. Checklist khi review code gọi chương trình ngoài

Trước khi merge một PR có `subprocess`, `child_process`, `Process.Start`, `Start-Process` hay `cmd /c`, kiểm tra:

- [ ] **Có cần tạo child?** Nếu host API có thể đọc file, parse JSON, hash dữ liệu thì ưu tiên API khi phù hợp.
- [ ] **Có thật sự cần shell syntax?** Nếu không cần pipe/glob/conditionals/builtins, dùng direct invocation.
- [ ] **Executable được biết trước và tin cậy?** Không cho user truyền tên/path command tùy ý.
- [ ] **Arguments là cấu trúc tách biệt?** Không dựng string rồi tách lại theo dấu cách.
- [ ] **Option injection được xử lý?** Dữ liệu bắt đầu bằng `-` không bị target xem là flag tùy ý.
- [ ] **Đường dẫn hợp lệ và authorized?** Không chỉ quote, còn phải kiểm tra scope, symlink, path traversal và permission.
- [ ] **Shell cụ thể được ghi rõ khi cần?** `/bin/sh`, Bash, CMD và PowerShell không có syntax tương đương hoàn toàn.
- [ ] **Windows `.cmd`/`.bat` được test riêng?** Không suy `shell=False` luôn loại bỏ CMD parsing.
- [ ] **CWD được định nghĩa?** Không phụ thuộc process current directory của IDE/CI.
- [ ] **Environment theo policy?** Không tự kế thừa toàn bộ token, PATH và dynamic-loader/module settings của caller.
- [ ] **stdin được quản lý?** Child không bị chờ prompt/EOF vô hạn.
- [ ] **stdout/stderr tách biệt?** Dữ liệu machine-readable không bị trộn log.
- [ ] **Stream được drain/giới hạn?** Không deadlock hoặc dùng hết memory nếu output lớn.
- [ ] **Encoding được xác định?** Không gọi `.decode("utf-8")` với binary output hay text không phải UTF-8.
- [ ] **Có deadline/timeout?** Không để child treo vĩnh viễn.
- [ ] **Có chính sách hủy descendant?** Không chỉ kill shell nhưng để compiler/child chạy tiếp.
- [ ] **Exit codes được phân loại theo tool?** `grep` no match không giống failed spawn.
- [ ] **Không nâng quyền toàn workflow?** Child chạy dưới identity tối thiểu.
- [ ] **Không log secret hoặc nguyên command nhạy cảm?** Có sanitize/truncate/audit theo quyền.
- [ ] **Đã test trên đúng OS/runtime?** Linux/macOS/Windows, Python/Node/.NET/PowerShell versions cần thiết.

### 22.1. Bốn quy tắc để ghi nhớ

1. **Dữ liệu không phải code.** Đặt tên file/pattern/URL vào argument hoặc stdin, không lắp chúng vào một đoạn shell script.
2. **Shell là ngôn ngữ điều phối, không phải API bắt buộc để chạy executable.** Dùng nó khi cần các tính năng shell và có thể review/test script tương ứng.
3. **Direct API là ranh giới rõ hơn, không phải sandbox.** Vẫn phải quản lý executable, options, path, quyền, môi trường và tool behavior.
4. **Process phải được quản lý trọn vòng đời.** Start, I/O, timeout, cleanup, exit status và partial output đều nằm trong contract.

**Kết luận:** Khi ứng dụng đã biết cần chạy **một chương trình cụ thể với các tham số cụ thể**, hãy ưu tiên gọi trực tiếp qua process API của host. Khi công việc cần **ngôn ngữ shell**, đặt logic trong shell script được kiểm soát hoặc dùng shell invocation có ranh giới code/data rõ ràng. Chọn đúng cách giúp giảm command injection, ổn định hành vi đa nền tảng và tăng khả năng kiểm tra lỗi, đúng tinh thần làm chủ **shell và môi trường dòng lệnh** trong `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`.

### Tài liệu kỹ thuật tham khảo

- [Python — subprocess: Subprocess management](https://docs.python.org/3/library/subprocess.html) — `run`, `Popen`, `shell=True`, `communicate`, timeout và batch-file note.
- [Python — shlex](https://docs.python.org/3/library/shlex.html) — phân tích chuỗi kiểu shell và giới hạn về portability/injection.
- [Node.js — child_process](https://nodejs.org/api/child_process.html) — `spawn`, `execFile`, `exec`, stdio và events.
- [.NET — ProcessStartInfo](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo) — executable, args, working directory, environment và stream redirection.
- [.NET — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist) — list arguments với API .NET hiện đại.
- [.NET — ProcessStartInfo.UseShellExecute](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.useshellexecute) — phân biệt Windows ShellExecute và direct process start.
- [Microsoft — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw) — process creation trên Windows.
- [Microsoft — CommandLineToArgvW](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-commandlinetoargvw) — một trong các cách tách Windows command line.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — cách PowerShell parse native arguments.
- [Microsoft Learn — about_Splatting](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_splatting) — truyền argument arrays và hashtables.
- [Microsoft Learn — about_Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_operators) — call operator `&` và các toán tử.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — tạo process từ PowerShell.
- [GNU Bash Manual — Shell Commands and Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html) — pipe và exit status của Bash.
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — cú pháp shell POSIX, expansion và redirection.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD parsing và `/c`.
