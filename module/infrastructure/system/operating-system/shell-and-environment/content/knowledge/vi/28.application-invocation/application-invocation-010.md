# Vì sao script con không trực tiếp kích hoạt môi trường cho ứng dụng cha

Bạn có một ứng dụng mở terminal, rồi từ terminal chạy script `activate` để chọn môi trường Python, thêm công cụ vào `PATH` hoặc đặt `APP_MODE=dev`. Script thông báo thành công, nhưng ứng dụng đã mở terminal vẫn dùng biến cũ. Hoặc bạn viết một chương trình gọi shell script có `export`, đợi chương trình con kết thúc rồi kiểm tra lại environment của chương trình cha và thấy **không có gì thay đổi**.

Đây không nhất thiết là lỗi của `export`, PowerShell hay virtual environment. Nguyên nhân cốt lõi là **ranh giới giữa các tiến trình**: một tiến trình con thường nhận **bản môi trường riêng** khi được tạo. Thay đổi environment trong con **không tự động chảy ngược** lên cha; thay đổi trong một shell cũng không làm ứng dụng GUI đã khởi chạy shell đó phải cập nhật.

Trong chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này phân tích cách ứng dụng khởi chạy shell/script, quan hệ cha–con, `PATH`, biến môi trường, shell scope, mã thoát và giao thức trả kết quả. Chúng ta sẽ so sánh **Bash, CMD, PowerShell và ứng dụng Python/Node.js** để chọn đúng cách kích hoạt môi trường mà không dựa vào giả định sai hoặc thủ thuật nguy hiểm.

> **Giới hạn thực hành:** Ví dụ dùng tên biến giả `DEMO_CHILD_FLAG`, `APP_MODE` và đường dẫn minh họa, không có thông tin xác thực thật. Các lệnh thay biến chỉ nhằm thử trong tiến trình/phiên riêng. Đừng `source` hoặc dot-source script chưa kiểm tra và đừng thay `PATH`, Registry hoặc profile trên máy thật chỉ vì muốn một ứng dụng đang chạy nhận biến mới.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả **environment block** của tiến trình và cách child process thường kế thừa môi trường từ launcher khi được tạo.
- Giải thích vì sao `export` trong child script không tự sửa environment của ứng dụng cha hoặc một terminal đã tồn tại.
- Phân biệt **chạy script trong tiến trình mới**, **chạy trong chính shell**, **subshell** và **script scope**.
- Hiểu các trường hợp quan trọng: Bash `source`/`.`/`bash script.sh`; CMD `call`/`cmd /c`/`setlocal`; PowerShell `&`/dot-sourcing/`Start-Process`.
- Biết ngoại lệ tinh tế: **PowerShell script chạy bằng `&` thường vẫn nằm trong cùng PowerShell process**, nên `$env:NAME` có thể tiếp tục tồn tại dù biến PowerShell thông thường thuộc script scope không còn.
- Giải thích tại sao kích hoạt Python virtual environment, Conda, SDK manager hoặc toolchain cần **hook trong shell hiện tại** nếu muốn thay đổi chính shell đó.
- Chọn cách đáng tin để ứng dụng cha tạo môi trường trước khi spawn child bằng Python `subprocess`, Node.js `child_process` hoặc API tương đương.
- Thiết kế giao thức **child trả dữ liệu → parent kiểm tra → parent tự đặt biến**, thay vì hy vọng child sẽ “export lên cha”.
- Phân biệt cấu hình `User`/`Machine` bền vững với environment của process đã chạy.
- Xử lý lỗi, xác minh `PATH`, bảo vệ secrets và kiểm thử an toàn trên Bash, CMD, PowerShell.

## 2. Mô hình nền tảng: mỗi tiến trình có môi trường của riêng mình

Một **process environment** là tập các tên và giá trị được cung cấp cho tiến trình. Các API và cách lưu nội bộ khác nhau theo hệ điều hành, nhưng ý nghĩa thực tế thường là:

```text
ỨNG DỤNG CHA                           Environment của cha
PID 1000                                APP_MODE=prod
  |
  | Tạo tiến trình con bằng launcher/API
  | Truyền một environment block/array
  v
TIẾN TRÌNH CON                          Environment của con
PID 1010                                APP_MODE=prod
  |
  | Con tự đổi APP_MODE=dev
  v
TIẾN TRÌNH CON                          APP_MODE=dev
                                         |
                                         x Không tự ghi ngược
                                           sang environment cha

ỨNG DỤNG CHA vẫn giữ                   APP_MODE=prod
```

Thông thường, lúc tạo child process, hệ điều hành/runtime chuẩn bị **môi trường ban đầu** cho child từ cha hoặc một bản environment do launcher **chủ động truyền**. Từ đó, hai process có **không gian trạng thái riêng**, không phải một bảng environment dùng chung tự đồng bộ.

### 2.1. Chiều kế thừa và chiều thay đổi

```text
Cha đặt biến TRƯỚC khi spawn
               |
               +----> Con mới có thể nhận biến mới

Con đặt biến SAU khi được spawn
               |
               X----> Cha không tự được cập nhật

Cha đặt biến SAU khi con đang chạy
               |
               X----> Con cũ không tự được cập nhật
```

Nhớ phân biệt **giá trị ở thời điểm khởi tạo con** với **các thay đổi sau đó**. Một child có thể được tạo với environment hoàn toàn riêng, không bắt buộc kế thừa y nguyên từ cha: API spawn thường cho phép truyền danh sách biến tùy chọn.

### 2.2. Environment không phải một biến toàn hệ thống

Trên Unix, hàm `setenv()`/thao tác `export` trong shell thay trạng thái môi trường **của tiến trình hiện tại** cho các child sẽ được tạo. Trên Windows, environment block của một process cũng tách biệt với **User/Machine environment variables** được lưu bền vững.

Vì vậy:

- `export APP_MODE=dev` không gửi một “sự kiện cập nhật” tới mọi ứng dụng.
- `$env:APP_MODE = 'dev'` trong PowerShell không sửa process environment của ứng dụng GUI đã mở terminal.
- `set APP_MODE=dev` trong CMD không đổi environment của một cửa sổ CMD khác.
- Một script sửa registry User/Machine không bảo đảm process đang chạy cập nhật environment block ngay tức thì.

### 2.3. Quan hệ process cha–con là thực, không phải tên script

Một script có thể **không tạo tiến trình mới** khi được shell thực thi trong chính process hiện tại. Ngược lại, một file script giống hệt nhưng được gọi bằng `bash file.sh`, `cmd /c file.cmd` hoặc `pwsh -File file.ps1` có thể chạy trong **process mới**.

Để trả lời “biến có còn sau khi script chạy không?”, phải hỏi **script thực thi ở đâu?**, chứ không chỉ hỏi “nó có phải file `.sh`, `.bat` hoặc `.ps1` không?”.

## 3. Phân biệt process, shell scope và ngôn ngữ

Từ **scope** dùng cho nhiều cơ chế khác nhau:

| Khái niệm | Ranh giới | Ví dụ | Thường ảnh hưởng |
| --- | --- | --- | --- |
| **Process** | Một tiến trình OS | App A và child B có PID khác | Environment được OS/runtime quản lý |
| **Shell session** | Một shell đang chạy | Bash tương tác, CMD, PowerShell | Shell variables, functions, builtins, current directory |
| **Subshell environment** | Môi trường shell con/nhánh tách | Bash `(...)`, `bash -c` | Thay đổi không tự quay về shell cha |
| **Script scope** | Phạm vi biến của ngôn ngữ | PowerShell script gọi bằng `&` | Biến/hàm của script theo quy tắc scope |
| **User/Machine settings** | Cấu hình bền vững ngoài process | Windows registry hoặc profile | Có thể được process mới nạp hoặc kế thừa |
| **Ứng dụng GUI** | Một process đang chạy | IDE, terminal emulator | Tự có environment và chính sách launch child |

**Điểm then chốt:** một *script scope* **không nhất thiết là process khác**. Trong PowerShell, script chạy bằng `& .\script.ps1` thường có script scope riêng nhưng vẫn ở **cùng PowerShell process**. Do đó, `$env:*` có thể còn hiệu lực trong process đó sau khi script kết thúc; đây không mâu thuẫn với quy tắc “child process không sửa parent”.

### 3.1. Vì sao đôi khi `export` có vẻ tác động đến “cha”?

Bạn thực hiện:

```bash
source ./activate.sh
```

Lệnh `source` yêu cầu **shell hiện tại** đọc và chạy nội dung script. Khi script đặt biến, nó không phải một child process độc lập vừa xuất biến lên cha: thực ra **người đặt biến chính là shell hiện tại**.

Trên Windows, batch file có thể được thực hiện trong cùng CMD process; PowerShell có cách xử lý riêng. Cần đọc phần cụ thể theo shell, không áp cùng lời giải cho mọi nền tảng.

## 4. Trực quan hóa bằng một thử nghiệm process riêng

Với Bash được phép chạy, có thể thử **không tạo file** và không thay shell cha:

```bash
unset DEMO_CHILD_FLAG
printf 'Parent before: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"

bash -c 'export DEMO_CHILD_FLAG=child; printf "Child: <%s>\n" "$DEMO_CHILD_FLAG"'

printf 'Parent after: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
```

Kết quả kỳ vọng:

```text
Parent before: <UNSET>
Child: <child>
Parent after: <UNSET>
```

Vì `bash -c` là **process Bash con**, lệnh `export` chỉ thay environment của child Bash và các child mà nó tạo sau đó.

**Lưu ý:** câu `unset` đầu tiên sửa biến giả trong shell đang thử; nếu không muốn sửa bất cứ biến nào của phiên hiện tại, chạy cả đoạn trong một **subshell riêng** như `(...)` hoặc một terminal thử nghiệm. Tuyệt đối không dùng tên biến có credentials thật.

### 4.1. Không phải `export` bị lỗi

`export DEMO_CHILD_FLAG=child` trong child thành công. Kiểm tra biến **ngay trong child** cho thấy đã thay đổi. Chỉ là **process cha không nhận một thông điệp “đổi environment”** từ child.

### 4.2. Mã thoát cũng không chứa environment mới

Child có thể trả **exit status** `0` nếu thao tác thành công. Nhưng mã thoát chỉ là **tín hiệu kết quả**, không phải cơ chế truyền một tập biến môi trường. Caller cần giao thức khác nếu muốn nhận cấu hình.

## 5. Bash: chạy script mới khác `source`

Bash cung cấp hai nhóm thao tác phải phân biệt:

| Cách gọi | Script chạy ở đâu? | Thay shell variable của caller? | Thay environment của caller? |
| --- | --- | --- | --- |
| `bash script.sh` | Bash process mới | Không | Không |
| `./script.sh` | Chương trình/script process mới qua OS, với interpreter phù hợp | Không | Không |
| `bash -c '...'` | Bash process mới | Không | Không |
| `( commands )` | Subshell environment | Không | Không |
| `source ./script.sh` | **Bash hiện tại** | Có thể | Có thể |
| `. ./script.sh` | **Shell hiện tại** | Có thể | Có thể |
| `{ commands; }` | Nhóm lệnh trong shell hiện tại (trường hợp thông thường) | Có thể | Có thể |

`source` là tên thường dùng trong Bash; **`.`** là dot command được nhiều POSIX shells hỗ trợ. Shell chỉ nạp những gì được viết trong script, nên **source file là chạy code trong shell hiện tại**, không phải thao tác đọc config vô hại.

### 5.1. Chạy bằng `bash -c` không sửa caller

```bash
# Chỉ lệnh con đặt biến, không tạo file:
bash -c 'export DEMO_CHILD_FLAG=child'

# Shell gọi không được tự cập nhật:
printf 'Caller value: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
```

Nếu caller trước đó đã có biến, giá trị ấy **vẫn như cũ**. Để tránh tưởng kết quả là do child, nên dùng tên biến thử độc lập hoặc quan sát snapshot trước và sau.

### 5.2. Chạy bằng `source` có thể sửa shell hiện tại

Một file đáng tin có nội dung giả định:

```bash
# Nội dung file configure-env.sh — không tạo file khi đọc bài:
export APP_MODE='development'
export APP_ROOT='/opt/example-app'
```

Khi caller **chủ động** chạy:

```bash
# CHỈ dùng khi đã kiểm tra nội dung script:
. ./configure-env.sh

printf '%s\n' "$APP_MODE"
```

shell hiện tại thực thi các lệnh `export`. Vì vậy biến được đặt **ngay trong process shell**, rồi các child được spawn **sau đó** có thể kế thừa.

Ngược lại, nếu chạy `bash ./configure-env.sh`, **child Bash** đổi biến của nó và kết thúc; shell caller không tự nhận được hai biến đó.

### 5.3. `export` khác biến shell không export

```bash
SHELL_ONLY='local'
export CHILD_VISIBLE='yes'

bash -c 'printf "SHELL_ONLY=<%s>\n" "${SHELL_ONLY-UNSET}"; printf "CHILD_VISIBLE=<%s>\n" "${CHILD_VISIBLE-UNSET}"'
```

Kết quả trong child thường là `SHELL_ONLY=<UNSET>` và `CHILD_VISIBLE=<yes>`. Hai biến có thể cùng có trong shell cha, nhưng **chỉ biến được đánh dấu export** nằm trong environment truyền cho child.

Không nhầm việc `source` đặt **shell variable** với việc một native application bất kỳ sẽ đọc được biến ấy: các native children thường cần biến được **export**.

### 5.4. `source` không thể làm ứng dụng mở terminal thay đổi theo

Nếu cây tiến trình:

```text
IDE process
   └─ Terminal shell process
         └─ Source script (thực thi trong shell)
```

Script được source vào **terminal shell**, không phải process IDE. IDE vẫn giữ environment cũ. **Terminal mới** được IDE mở sau đó có thể tiếp tục kế thừa environment của IDE (cũ), không nhất thiết kế thừa environment của terminal shell vừa source.

### 5.5. Các phép tách môi trường khác trong Bash

```bash
# Subshell: thay đổi không kéo về shell cha.
(
    export DEMO_CHILD_FLAG=inside
    printf 'Subshell: %s\n' "$DEMO_CHILD_FLAG"
)

# Command substitution cũng chạy với một subshell environment.
captured=$(DEMO_CHILD_FLAG=inside; printf '%s' "$DEMO_CHILD_FLAG")
printf 'Captured text: %s\n' "$captured"
```

Trong ví dụ này, caller nhận được **chuỗi output** qua `captured`, chứ không được đồng bộ environment. Trong Bash pipeline, nhiều stage cũng có subshell environment, với ngoại lệ tùy shell và các lựa chọn như `lastpipe`; **không đặt thay đổi cần giữ cho shell cha vào pipeline rồi dựa vào hành vi ngẫu nhiên**.

### 5.6. `exec` thay tiến trình, không “truyền ngược lên cha”

Trong shell:

```bash
# MINH HỌA cấu trúc; nếu chạy exec sẽ thay shell hiện tại:
export APP_MODE=dev
exec some-program
```

`exec` thường **thay image chương trình** của shell bằng `some-program` trong cùng process (khi thành công). Chương trình thay thế nhận environment được shell chuẩn bị. Nhưng **ứng dụng đã khởi chạy shell đó** vẫn không bị sửa environment, và shell ban đầu không còn để quay về sau `exec` thành công.

Đây là chiến lược hợp lệ cho launcher script, không phải cách kích hoạt môi trường cho parent process.

## 6. `cd`, alias, function và PATH: giới hạn tương tự

Nhiều thao tác cấu hình shell **không phải environment variables**:

| Thao tác | Trạng thái bị thay | Child có tự sửa caller không? |
| --- | --- | --- |
| `export PATH=...` | Environment của shell process | Không |
| `cd /some/dir` | Current working directory của shell | Không |
| `alias ll=...` | Bảng alias của shell | Không |
| `function f() {...}` | Bảng function/scope của shell | Không theo mặc định |
| `umask 077` | File creation mask của process | Không |
| `ulimit ...` | Giới hạn tài nguyên liên quan process | Không |

Một script con có thể thay `cwd`, `PATH`, alias, function hoặc `umask` của nó, rồi thoát. **Caller không tự được cập nhật** những giá trị đó.

### 6.1. Vì sao `cd` phải chạy trong shell hiện tại?

```bash
bash -c 'cd /; pwd'
pwd
```

Lệnh đầu đổi cwd **của child**, nên `pwd` trong child có thể hiển thị `/`. Lệnh `pwd` ở shell gọi sau đó vẫn hiển thị thư mục hiện tại của caller (nếu caller chưa tự đổi).

Chính lý do này khiến nhiều **shell navigation tools** cần function/hook trong shell hoặc in directory để parent thực hiện `cd` sau khi child trả kết quả.

### 6.2. Cẩn thận với `PATH`

```bash
(
    export PATH="/opt/example-app/bin:$PATH"
    command -v example-tool || :
)

# PATH của shell ngoài ngoặc không tự thay.
```

Ví dụ chỉ minh họa path. `PATH` của process con quyết định việc tìm executable **trong process đó**. Không thêm thư mục không tin cậy hoặc thư mục current working directory vào đầu `PATH`, nhất là khi chạy với quyền cao; điều này có thể khiến ứng dụng gọi **nhầm executable**.

## 7. Ứng dụng tạo child: phải chuẩn bị environment ở phía caller

Khi một ứng dụng Python, Node.js, IDE hoặc service cần chạy công cụ bằng một môi trường đặc biệt, mô hình trực tiếp và đáng tin nhất là **ứng dụng cha tự xây environment để truyền cho child**:

```text
Application A
   |
   | Tạo environment dự kiến:
   | APP_MODE=dev
   | APP_ROOT=/some/approved/path
   | PATH=<đường dẫn công cụ được kiểm tra>
   |
   v
spawn child với environment này
   |
   v
Child chạy công việc theo env được cấp

Application A vẫn giữ env của chính mình,
trừ khi code trong A chủ động sửa nó.
```

### 7.1. Khởi chạy là thời điểm cấp environment

Điểm quyết định không phải tên của file script, mà là **API khởi chạy**. Trên Unix-like OS, các hàm dạng `execve()`/`posix_spawn()` có thể nhận một environment array hoặc kế thừa từ caller theo biến thể API. Trên Windows, `CreateProcess` có thể dùng environment block được truyền riêng hoặc kế thừa khi không cấp block mới.

**Không phụ thuộc môi trường global của developer** khi ứng dụng thực sự cần một cấu hình xác định: đưa cấu hình vào launcher/host/service theo cơ chế được hỗ trợ.

### 7.2. Khi nào nên sửa environment của ứng dụng đang chạy?

Nếu **chính mã ứng dụng A** gọi API phù hợp để đổi environment trong process A, các child được tạo **sau đó** có thể nhận biến mới. Nhưng điều này khác với việc để một child độc lập thay environment A. Hơn nữa, việc đổi environment của một process đa luồng có thể gây vấn đề đồng bộ hoặc các thư viện đã cache settings.

Với app đa luồng hoặc dịch vụ, thường nên **truyền environment riêng theo từng child** thay vì sửa biến process-wide rồi hoàn nguyên giữa các lần spawn đồng thời.

## 8. Python `subprocess`: `env=` do caller quyết định

Python có API `subprocess.run()`, `Popen()` và các biến thể khác để khởi chạy child process. Tham số `env=` cho phép ứng dụng **truyền môi trường riêng cho child**, không phải đợi child cố thay môi trường cha.

### 8.1. Mẫu chỉ chạy một Python child, không tạo file

```python
import os
import subprocess
import sys

name = "DEMO_CHILD_FLAG_TRAINING"

# Sao chép môi trường của parent thành mapping riêng.
child_env = os.environ.copy()
child_env[name] = "child-value"

# Con in đúng biến mà parent cấp khi spawn.
program = "import os; print(os.environ.get('DEMO_CHILD_FLAG_TRAINING'))"
result = subprocess.run(
    [sys.executable, "-c", program],
    env=child_env,
    text=True,
    capture_output=True,
    check=True,
)

print("Child stdout:", result.stdout.strip())
print("Parent value:", os.environ.get(name, "UNSET"))
```

Khi môi trường ban đầu **không có** `DEMO_CHILD_FLAG_TRAINING`, kết quả mong đợi:

```text
Child stdout: child-value
Parent value: UNSET
```

Ứng dụng cha **chỉ sửa bản sao `child_env`**, không sửa `os.environ` của chính nó. Nếu tên biến đã được đặt từ trước, dòng parent sẽ in **giá trị đã có**, không nhất thiết `UNSET`.

### 8.2. Child Python tự sửa `os.environ` cũng không đẩy ngược lên cha

Nếu ứng dụng gọi:

```python
import subprocess
import sys

child_code = (
    "import os; "
    "os.environ['DEMO_CHILD_FLAG_TRAINING'] = 'from-child'; "
    "print(os.environ['DEMO_CHILD_FLAG_TRAINING'])"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    text=True,
    capture_output=True,
    check=True,
)
print("Child:", result.stdout.strip())
```

Việc child in `from-child` chứng minh **nó đặt biến thành công trong process của nó**. Không có thao tác nào ở ví dụ làm ứng dụng Python cha tự đổi `os.environ`.

### 8.3. Không chuyển toàn bộ môi trường nếu không cần

`os.environ.copy()` tiện lợi, nhưng nó có thể gồm **tokens, credentials, proxy URLs, debug flags hoặc cấu hình nguy hiểm**. Với hệ thống yêu cầu isolation chặt hơn, tạo **allowlist** environment tối thiểu mà child thực sự cần, đồng thời giữ các biến nền thiết yếu cho runtime.

Ngược lại, cấp một mapping quá thiếu có thể làm child **không tìm thấy executable, encoding/locale, thư mục tạm hoặc chứng thư**. Thiết kế allowlist phải dựa trên nhu cầu thực tế và kiểm thử hệ điều hành đích.

### 8.4. Tránh `shell=True` khi chỉ muốn chạy một chương trình

```python
subprocess.run(
    [sys.executable, "--version"],
    check=True,
)
```

Danh sách đối số tách bạch **executable** và **arguments**, không cần ghép một chuỗi shell command. Với input không tin cậy, tạo shell command string bằng nối chuỗi và dùng `shell=True` có thể gây **command injection**. Đặt environment riêng qua `env=` không tự sửa được một lỗi quoting/injection ở phần lệnh.

### 8.5. Môi trường và thư mục làm việc là hai tham số khác nhau

Python `subprocess.run(..., env=..., cwd=...)` cho phép **chọn environment** và **working directory** cho child theo mục tiêu khác nhau. Đặt `cwd` không tự thay `PATH`, và đặt `PATH` không tự thay `cwd`.

Nếu child cần làm việc trong một thư mục cụ thể, hãy chỉ định đường dẫn đã kiểm tra thay vì dựa vào `cd` mà một child trước đó đã thực hiện.

## 9. Node.js `child_process`: `env` trong options

Node.js dùng `spawn`, `execFile`, `spawnSync` và những API tương tự. Khi chọn `env` trong options, bạn **định nghĩa environment của child**:

```javascript
const { spawnSync } = require("node:child_process");

const name = "DEMO_CHILD_FLAG_TRAINING";
const childEnv = {
  ...process.env,
  [name]: "child-value",
};

const script = "process.stdout.write(process.env.DEMO_CHILD_FLAG_TRAINING)";
const result = spawnSync(process.execPath, ["-e", script], {
  env: childEnv,
  encoding: "utf8",
});

if (result.error) throw result.error;
if (result.status !== 0) {
  throw new Error("Child exited with status " + result.status);
}

console.log("Child stdout:", result.stdout);
console.log("Parent value:", process.env[name] ?? "UNSET");
```

Giá trị `child-value` chỉ nằm trong **environment được Node cấp cho child**; mapping `childEnv` là object riêng, không tự ghi `process.env[name]` trong process cha. Code ví dụ không dùng network hay tạo file.

### 9.1. `spawn` không phải “chạy trong Node parent”

```text
Node process A
   |
   | spawn(executable, arguments, { env: childEnv })
   v
Node/native process B
   |
   | B có thể tự đổi process.env / native environment
   v
Environment của A không tự thay đổi
```

`stdout`, `stderr`, exit code và signal của B được Node A nhận qua **kênh dữ liệu/điều khiển**, không phải thông qua một bản vá environment cha vô hình.

### 9.2. `execFile`, `spawn` và `exec` không tương đương

- `spawn`/`execFile` thường giúp truyền executable và arguments **tách biệt** mà không cần shell ở trường hợp mặc định.
- `exec` chạy command theo shell; ghép input không tin cậy có thể thành **shell injection**.
- `spawnSync` chặn event loop khi đang chạy child, chỉ phù hợp ví dụ nhỏ hoặc bối cảnh chủ động cho phép.
- Khi child là script, launcher có thể cần chọn **đúng interpreter** hoặc executable theo nền tảng.

Không sửa vấn đề environment bằng cách chuyển mọi lời gọi sang `exec("source ...")`: ngoài nguy cơ injection, lệnh `source` trong một shell process **do `exec` khởi tạo** cũng không thể tự sửa environment của Node parent.

### 9.3. Phải dùng đúng environment của ứng dụng thật

Nếu Node chạy trong service và người dùng mở Bash terminal rồi gõ `export`, Node service **đã chạy trước đó** không tự cập nhật. Đặt biến tại **service/runner launcher** hoặc truyền env theo child trong mã Node mới là ranh giới cần sửa.

## 10. CMD và batch: `call` khác `cmd /c`

Trên Windows, `cmd.exe` có các lệnh **nội bộ** như `set`, `call`, `setlocal`, `endlocal`. Cách batch được chạy quan trọng hơn phần mở rộng `.bat` hay `.cmd`.

### 10.1. `cmd /c` tạo một Command Prompt process mới

Trong CMD đang mở, ví dụ:

```bat
rem Child cmd.exe tự đặt và tự in biến:
cmd /d /c "set DEMO_CHILD_FLAG_TRAINING=child& set DEMO_CHILD_FLAG_TRAINING"

rem Caller vẫn giữ giá trị ban đầu:
set DEMO_CHILD_FLAG_TRAINING
```

Vế cuối `set NAME` để **child in trạng thái của chính nó**. CMD parent không tự nhận thay đổi từ child khi `cmd /c` kết thúc. `set NAME` trong caller khi biến chưa có có thể in thông báo biến không tồn tại; đó không chứng minh thao tác của child thất bại. Không dùng `echo %NAME%` trong chuỗi lệnh phức tạp làm phép kiểm tra duy nhất: CMD có **quy tắc mở rộng biến theo thời điểm parse**, đôi khi `%NAME%` đã được mở rộng trước bước `set`.

### 10.2. `call child.cmd` có thể thực thi trong cùng CMD process

Giả sử `child.cmd` chứa:

```bat
@echo off
set "APP_MODE=development"
```

Từ một **batch caller**:

```bat
@echo off
call child.cmd
echo APP_MODE=%APP_MODE%
```

`call` cho phép quay lại batch caller sau khi child batch chạy. Vì hai batch thực thi trong **cùng môi trường CMD process** theo cơ chế thông thường, một biến được `set` trong `child.cmd` **có thể còn hiệu lực** ở caller nếu không có `setlocal` hoặc thao tác hoàn nguyên khác.

Trong batch, gọi một batch khác **không có `call`** có thể chuyển quyền thực thi sang batch kia, không quay lại các dòng tiếp của batch caller theo cách `call` làm. Đây là **control flow của CMD**, không phải chiều đồng bộ environment giữa hai OS processes.

### 10.3. `setlocal` giới hạn thay đổi trong batch

```bat
@echo off
setlocal
set "APP_MODE=development"
echo Inside=%APP_MODE%
endlocal
rem APP_MODE ở ngoài trở lại trạng thái trước setlocal
```

`setlocal` lưu môi trường và cho phép thay đổi **cục bộ trong batch**; `endlocal` khôi phục trạng thái trước đó. Nhiều batch scripts dùng `setlocal` mặc định để tránh thay biến của caller, nên **`call` không đảm bảo biến vẫn còn** nếu batch tự bao thay đổi trong scope riêng.

Khi batch kết thúc, các `setlocal` còn mở thường được tự kết thúc; đừng dựa vào “gọi bằng `call`” như một cách bypass vùng cục bộ có chủ đích.

### 10.4. `%VAR%` mở rộng theo thời điểm parse

Trong CMD:

```bat
(
    set "APP_MODE=development"
    echo APP_MODE=%APP_MODE%
)
```

`%APP_MODE%` có thể được mở rộng khi **cả khối ngoặc được parse**, trước khi `set` bên trong chạy. Do đó, kết quả có thể là giá trị cũ, khiến người học nhầm biến không hề được đặt.

Giải pháp liên quan **delayed expansion** (`!VAR!`) khi đã bật đúng cách, nhưng cần lưu ý `!` trong dữ liệu có thể bị xử lý đặc biệt. Không bật delayed expansion bừa bãi nếu dữ liệu có dấu `!` hoặc mang input không tin cậy.

### 10.5. `setx` không sửa process cha đang chạy

`setx` trên Windows ghi biến environment **bền vững** vào scope tương ứng, không đồng nghĩa cập nhật biến trong CMD đang mở hoặc ứng dụng GUI đã chạy. Đây là trường hợp khác với `set`:

```text
set NAME=value       → Environment của CMD process hiện tại
setx NAME value      → Ghi persistent setting cho các phiên sau
```

Không dùng `setx PATH "%PATH%;..."` như cách kích hoạt môi trường an toàn: nó có thể ghi một **Process PATH đã gộp** trở lại persistent scope, gây lặp/trộn/sai thứ tự và rủi ro. Việc chỉnh User/Machine env cần approval, snapshot đúng scope và xác minh launcher của process mới.

## 11. PowerShell: phân biệt `&`, dot-sourcing và tiến trình mới

Trong PowerShell, `&` là **call operator**. Nó **không có nghĩa lúc nào cũng tạo một OS process mới**.

| Cách gọi | Process | Scope ngôn ngữ | Tác động có thể còn trong PowerShell caller |
| --- | --- | --- | --- |
| `& { ... }` | PowerShell process hiện tại | Scope con của script block | `$env:NAME` có thể còn; biến PowerShell local có thể không |
| `& .\script.ps1` | PowerShell process hiện tại trong lời gọi thông thường | **Script scope** | `$env:NAME` có thể còn; local variables/functions thường không vào caller |
| `. .\script.ps1` | PowerShell process hiện tại | **Scope của caller** | Biến PowerShell, functions và `$env:NAME` có thể còn |
| `powershell.exe -File script.ps1` | **Process Windows PowerShell mới** | Scope của process đó | Không tự cập nhật caller |
| `pwsh -File script.ps1` | **Process PowerShell mới** | Scope của process đó | Không tự cập nhật caller |
| `Start-Process ...` | Process mới khi thành công | Không phải script scope của caller | Không tự cập nhật caller |

**Đây là điểm dễ sai nhất của bài:** “Một script `.ps1` chạy với `&`” **khác** “một script được chạy trong child `powershell.exe`/`pwsh.exe`”. Vì `$env:*` là **process environment**, một thay đổi trong `.ps1` cùng process có thể tồn tại sau khi script scope biến mất.

### 11.1. Thử `&` với script block, không tạo tệp

Chạy trong một **PowerShell phiên thử**:

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'DEMO_CHILD_FLAG_TRAINING', 'Process'
)

try {
    & {
        $localVariable = 'script-scope-only'
        $env:DEMO_CHILD_FLAG_TRAINING = 'same-process'
    }

    'Env after &: ' + $env:DEMO_CHILD_FLAG_TRAINING
    'Local var visible: ' + [bool](
        Get-Variable -Name localVariable -ErrorAction SilentlyContinue
    )
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_CHILD_FLAG_TRAINING', $original, 'Process'
    )
}
```

Thường thấy:

```text
Env after &: same-process
Local var visible: False
```

Script block tạo **scope mới**, nên `$localVariable` thường không có ở caller. Nhưng `$env:*` sửa environment **của cùng process**, nên caller thấy giá trị mới. `finally` phục hồi biến thử Process sau bài thực hành.

### 11.2. Dot-source ảnh hưởng cả biến và function PowerShell

Giả sử file đáng tin `setup.ps1` có:

```powershell
$ProjectName = 'DemoProject'
function Get-ProjectName { $ProjectName }
$env:APP_MODE = 'development'
```

Nếu gọi:

```powershell
# CHỈ thực hiện với script tin cậy:
. .\setup.ps1
```

PowerShell chạy file trong **scope hiện tại**, nên biến/function có thể tồn tại ở caller, bên cạnh environment. Nếu dùng:

```powershell
& .\setup.ps1
```

`$ProjectName` và `Get-ProjectName` được khai báo trong script scope thông thường **không nhất thiết còn ở caller**, nhưng `$env:APP_MODE` có thể còn vì vẫn là cùng process.

**Không nên dot-source file tải Internet hoặc scripts chưa review**. Dot-sourcing là thực thi code ở scope tin cậy của caller; file có thể thay functions, aliases, biến, working directory, PATH và nhiều trạng thái khác.

### 11.3. Chạy `powershell.exe` từ PowerShell là child process khác

```powershell
# Không tạo file, không thay biến của caller:
& powershell.exe -NoProfile -Command `
    '$env:DEMO_CHILD_FLAG_TRAINING = 42; Write-Output $env:DEMO_CHILD_FLAG_TRAINING'
```

Chương trình con có thể in `42`, nhưng PowerShell caller không tự thấy biến đó đổi. Giá trị `42` được dùng để tránh sự khác biệt **quoting khi truyền dấu nháy lồng nhau vào native `powershell.exe`** trên Windows PowerShell 5.1; biến môi trường vẫn được biểu diễn dưới dạng text. `powershell.exe` là Windows PowerShell; muốn chạy PowerShell 7+ trên máy có cài, launcher thường là `pwsh`.

Để kiểm chứng parent, hãy **chụp giá trị trước lời gọi và đối chiếu sau**; nếu biến đã có sẵn trong parent, nó vẫn giữ giá trị ấy, không phải nhất thiết rỗng.

### 11.4. `Start-Process` cũng tạo tiến trình, không sửa caller

```powershell
# MẪU: nếu chạy sẽ khởi chạy process mới.
Start-Process -FilePath 'notepad.exe'
```

`Start-Process` không dùng làm cầu nối tự động để **cập nhật environment PowerShell caller**. Ngoài ra, options môi trường của `Start-Process` khác theo phiên bản PowerShell; nếu muốn đặt env riêng cho child, kiểm tra các tham số chính thức của runtime hoặc dùng API `.NET ProcessStartInfo.Environment` phù hợp.

### 11.5. `scope` và `Process` không đồng nhất

Một script PowerShell có thể tạo biến script scope:

```powershell
$script:state = 'value'
```

hoặc đặt environment:

```powershell
$env:APP_MODE = 'development'
```

`$script:state` được quản lý bởi **scope ngôn ngữ**, còn `$env:APP_MODE` thuộc **process environment**. Nếu script `.ps1` chạy trong cùng PowerShell process, hai giá trị có thể có vòng đời khác nhau. Đừng gộp chúng thành một khái niệm “biến trong script”.

### 11.6. Thiết lập User/Machine không phải sửa process đang chạy

```powershell
# Đọc riêng từng phạm vi trên Windows:
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

Đây là các API đọc. Ghi `User`/`Machine` khi được phép có thể thay **nguồn persistent cho những lần khởi tạo sau**, không ghi trực tiếp vào environment block của ứng dụng đang mở. Nếu một chương trình nhận thông báo thay đổi settings, nó vẫn phải **chủ động phản ứng/reload**; không có quy tắc mọi process sẽ được OS tự patch.

## 12. Virtual environment và toolchain: vì sao “activate” phải chạy trong đúng shell

Khi bạn kích hoạt môi trường phát triển, tác vụ thường không phải “bật một máy ảo”; nó có thể đơn giản là:

- Đặt biến `VIRTUAL_ENV` hoặc đường dẫn môi trường.
- Đưa thư mục executable của môi trường lên trước `PATH`.
- Đổi prompt để cho biết môi trường hiện tại.
- Lưu `PATH` cũ và định nghĩa function `deactivate` trong shell.

Những thay đổi này nhằm **tác động đến shell đang chạy** và các chương trình shell khởi tạo sau đó.

### 12.1. Python `venv` trên Bash

Mẫu thường gặp trên Unix-like systems:

```bash
# Giả định môi trường .venv đã tồn tại, được tạo từ nguồn tin cậy:
source .venv/bin/activate

python --version
```

`activate` được **source** để sửa `PATH`/prompt của shell hiện tại. Nếu chạy trong:

```bash
bash -c 'source .venv/bin/activate'
```

thì activation chỉ tác động đến **child Bash**, và shell gọi ngoài cùng không tự chuyển sang môi trường đó. Điều này đúng ngay cả khi child in thông báo kích hoạt thành công.

### 12.2. Python `venv` trên PowerShell và CMD

Trên Windows, những môi trường `venv` hỗ trợ script activation tương ứng:

```powershell
# PowerShell: script chạy cùng process, thay $env:PATH theo thiết kế.
& .\.venv\Scripts\Activate.ps1
```

```bat
rem CMD: batch activation chạy trong phiên CMD hiện tại khi gọi phù hợp.
call .venv\Scripts\activate.bat
```

Trong PowerShell, `$env:PATH` có thể tồn tại sau `& .\Activate.ps1` vì script **vẫn ở cùng PowerShell process**. Không cần cho rằng mọi `.ps1` đều phải dot-source để `$env:*` còn hiệu lực. Trong CMD, `call` đưa control quay về caller batch và activation có thể sửa environment **cùng CMD process**.

Một venv có thể không có đúng các script trên nếu tạo trên OS khác hoặc environment đã được chuyển/copy; không dựa vào tên file giả định khi triển khai trên nền tảng lạ.

### 12.3. Có thể dùng đúng interpreter mà không activate

Trên Unix-like:

```bash
# Chỉ minh họa executable, nếu đã có môi trường:
.venv/bin/python -m pip --version
```

Trên Windows:

```powershell
# Chỉ minh họa executable, nếu đã có môi trường:
& .\.venv\Scripts\python.exe -m pip --version
```

Nhiều công việc Python có thể gọi trực tiếp interpreter **trong venv** mà không cần thay `PATH` hoặc prompt của shell. Đây thường là cách đơn giản và có thể tái hiện tốt trong CI/IDE. Nhưng nếu tool con phụ thuộc các biến do activation script đặt, hãy kiểm tra hợp đồng của toolchain thay vì khẳng định activation luôn không cần.

### 12.4. Conda/SDK manager và shell hooks

Một số công cụ như Conda, `nvm`, SDK manager và version manager có **shell hook/function** để đổi `PATH`, alias và shell state. Một native executable được chạy như child không thể tự thay trực tiếp shell cha, nên những công cụ này có thể:

- Yêu cầu cài **shell integration** đã được review.
- Xuất một đoạn cấu hình shell để **caller chủ động thực thi**.
- Dùng shell function để trực tiếp đổi environment.
- Cung cấp command riêng như `run` để thực thi **một ứng dụng trong môi trường** mà không đổi shell hiện tại.

**Cảnh báo:** chạy `eval "$(some-tool ...)"` là thực thi code do công cụ trả ra trong shell hiện tại. Chỉ dùng khi tool/hook đáng tin, nguồn và phiên bản được kiểm soát; tuyệt đối không `eval` output đến từ tài liệu hoặc endpoint chưa xác thực.

### 12.5. `.env` không phải biến môi trường tự động của OS

Một file `.env` dạng:

```text
APP_MODE=development
APP_PORT=8000
```

chỉ là **dữ liệu cấu hình trên đĩa**. OS không tự đọc file này để patch mọi process. Framework, dotenv library, shell tool hoặc application launcher phải **chủ động parse và đưa dữ liệu vào process tương ứng**.

Không được coi `.env` là **shell script an toàn để `source` mặc định**: file có thể có cú pháp khác Bash, quotes đặc biệt, expansion không mong muốn hoặc nội dung không tin cậy. Không commit secret `.env` vào repository công khai.

## 13. GUI, IDE và terminal tích hợp: ai thực sự là cha?

Ứng dụng mở terminal **không đồng nghĩa** terminal nắm environment của ứng dụng:

```text
Desktop/session launcher (env A)
       |
       +-- IDE / GUI app (env A)
               |
               +-- Terminal shell (env A khi spawn)
                       |
                       | source ./activate.sh
                       | env trở thành B
                       |
                       +-- Build command (env B)
               |
               +-- Một terminal mới (có thể lại env A)
               |
               +-- Background language server (có thể env A)
```

Ứng dụng IDE đã chạy là **cha/launcher** của terminal shell hoặc một bộ phận trong cây process. Terminal shell không thể thông qua `source` sửa environment block đang tồn tại của IDE. Nếu IDE sau đó tạo language server, nó có thể truyền **env A**, chứ không phải env B từ một terminal shell khác.

### 13.1. Vì sao “mở terminal mới” có thể mất activation?

Terminal mới thường được tạo bởi **terminal emulator/IDE đang chạy**, không phải bằng cách clone mọi trạng thái trong terminal cũ. Shell mới có thể đọc startup files, venv auto-activation hoặc config khác, nhưng **không tự thừa hưởng shell variables/functions của terminal cũ**.

Trên Windows, desktop launcher, Explorer và IDE có thể có environment snapshots khác nhau. Thay biến User/Machine sau khi IDE chạy không bảo đảm mọi child do IDE mở sau đó đã nhận giá trị mới.

### 13.2. Những cách hợp lệ để ứng dụng có đúng environment

1. **Khởi chạy ứng dụng từ shell đã được cấu hình trước**, nếu ứng dụng hỗ trợ chế độ chạy và launcher đó thực sự tạo process mới:

   ```bash
   # MẪU: công cụ chỉ tồn tại nếu đã cài và được phép chạy.
   export APP_MODE=development
   some-application
   ```

   Ứng dụng được tạo **sau khi** shell đặt biến có thể nhận environment ấy.

2. **Cấu hình launcher của ứng dụng** bằng cách được hỗ trợ: run/debug configuration, task configuration, service manager, container manifest hoặc biến environment ở job runner.
3. **Sửa code parent app** để truyền environment thích hợp vào API spawn.
4. **Khởi động lại đúng ứng dụng/launcher** sau khi thiết lập nguồn persistent, nếu quy trình của nền tảng/ứng dụng yêu cầu.

Đừng dùng process memory manipulation, sửa registry tùy tiện hoặc lệnh nâng quyền chỉ để “ép” environment vào một app đã chạy.

### 13.3. IDE process và terminal process có thể không có quan hệ cha–con trực tiếp đơn giản

Một IDE có thể dùng **helper process, terminal server, pty host hoặc process manager**. Mô hình cây ở trên là ý tưởng logic; cây PID thực có thể nhiều tầng. Mục tiêu chẩn đoán là xác định **thành phần nào tạo tiến trình cần cấu hình** và nó xây environment bằng cách nào.

Không khẳng định “vì tab terminal là con của IDE nên mọi plugin đều là con của tab terminal”. Mỗi plugin/task có thể được IDE hoặc helper khác launch.

### 13.4. Không suy từ giá trị `$PATH` trong terminal

Một terminal hiển thị:

```bash
printf '%s\n' "$PATH"
```

chỉ cho biết `PATH` của **shell đó**. Nếu một ngôn ngữ server, debugger, formatter hoặc extension được IDE spawn riêng, nó có thể dùng path khác. Kiểm tra **run configuration/process thực**, không sửa global PATH để che ranh giới launcher.

## 14. Service, CI và container: sửa ở điểm khởi tạo workload

Trong tự động hóa, mỗi lớp có thể có môi trường riêng:

```text
CI Controller
   |
   +-- Runner agent
          |
          +-- Job shell
          |      +-- Setup script
          |      +-- Build script
          |
          +-- Container runtime
                 +-- Container process
                         +-- Test process
```

Một setup script là child process của runner **không thể tự sửa runner environment**. Nếu hai step CI là **hai shell processes độc lập**, `export` trong step A không đảm bảo biến tồn tại trong step B.

### 14.1. Các bước CI không nhất thiết chung shell

Ví dụ về **hai job steps**:

```text
Step A:
  export TOOL_HOME=/opt/tool

Step B:
  tool --version
```

Nội dung trên chỉ hoạt động nếu CI bảo đảm cơ chế chia sẻ env phù hợp. Nhiều hệ CI tạo **một shell mới cho mỗi step**, nên biến process trong Step A biến mất khi step đó kết thúc.

Cần sử dụng **output/environment propagation mechanism chính thức** của CI, hoặc đặt biến ở cấu hình **job/step** thích hợp. Không tự tạo file tên giống kênh output bí mật của CI khi chưa đọc tài liệu hệ thống đó; không có một cú pháp chung cho mọi CI provider.

### 14.2. systemd service

Trên Linux dùng systemd, service unit có thể hỗ trợ cấu hình:

```ini
[Service]
Environment=APP_MODE=development
```

hoặc những nguồn environment có kiểm soát theo tài liệu systemd. Đoạn trên **chỉ là ví dụ định dạng**, không yêu cầu sửa unit thật.

Đặt `export` trong terminal cá nhân không tự sửa environment của service do systemd quản lý. Thay đổi unit cần quyền quản trị, theo quy trình reload/restart phù hợp, và phải chú ý credentials không nên được lưu plaintext trong unit files.

### 14.3. Docker: env của container được cấp khi tạo

```bash
# MẪU CÓ TÁC DỤNG TẠO CONTAINER nếu thực thi:
docker run --env APP_MODE=development example-image:tag
```

Biến được truyền cho process trong container theo cơ chế runtime. Nhưng một script chạy **bên trong container** không tự thay biến process của Docker daemon, host shell hoặc ứng dụng GUI trên host.

`docker exec` tạo process mới trong container đã chạy, không tự patch environment của process chính trong container. Nếu workload cần env mới, phải dùng cơ chế cấu hình/redeploy/recreate thích hợp và đã được phê duyệt.

### 14.4. Windows service và scheduled task

Chúng có thể chạy dưới **service account** hoặc identity khác tài khoản developer. Set environment User của developer không bảo đảm service nhận được biến, dù hai process dùng cùng máy.

Đặt cấu hình ở **service/Task Scheduler/application launcher** theo cơ chế chính thức. Không trông chờ PowerShell profile của user tương tác được nạp bởi service.

### 14.5. Thứ tự launch quan trọng

Một rule có thể áp dụng cho cả Bash, CMD, PowerShell và service:

```text
Thiết lập env ở host hoặc parent
            |
            v
Khởi tạo process cần dùng biến
            |
            v
Process dùng biến / tự tải config
```

Nếu cài đặt sau khi workload đã khởi tạo, ứng dụng có thể cần **reload** hoặc **restart** tùy contract. Một số chương trình đọc environment một lần rồi cache cấu hình; `setenv` ngay trong process cũng không nhất thiết cập nhật mọi subsystem đã được khởi tạo.

## 15. Muốn child “trả” môi trường? Dùng giao thức dữ liệu và cập nhật ở parent

Nếu script con có nhiệm vụ **tính toán giá trị cấu hình** cho ứng dụng cha, hãy xem nó là một **producer dữ liệu**:

```text
Parent app
   |
   +--> Child tính toán cấu hình
           |
           +--> stdout / JSON / IPC / file tạm được kiểm soát
   |
   +<-- Parent nhận dữ liệu
   |
   +--> Parent validate
   |
   +--> Parent chủ động cập nhật env của chính nó
   |
   +--> Parent spawn workload tiếp theo
```

**Điểm quyết định:** bước cập nhật phải do **mã trong parent (hoặc scope của shell cha)** thực hiện. Child không cần và không nên được trao quyền tùy tiện để thay environment của một process không thuộc quyền kiểm soát.

### 15.1. Bash: nhận output và gán trong shell hiện tại

```bash
# bash -c chỉ in giá trị minh họa; không tạo file.
if mode=$(bash -c 'printf development'); then
    case "$mode" in
        development|production)
            export APP_MODE="$mode"
            printf 'Caller set APP_MODE to an approved value\n'
            ;;
        *)
            printf 'Unexpected mode from child\n' >&2
            ;;
    esac
else
    printf 'Child failed\n' >&2
fi
```

Đoạn này **có thể thay biến `APP_MODE` trong shell hiện tại nếu chạy**, nên chỉ thử với biến giả trong shell test; tốt hơn bao cả ví dụ trong `(...)` nếu muốn giữ shell thật không đổi.

Giá trị được thu về bằng **command substitution**. Đó là dữ liệu text, không phải environment tự đồng bộ. Caller tự validate theo **allowlist** rồi mới `export`.

### 15.2. Không `eval` trực tiếp output chưa được xác thực

Mẫu có rủi ro:

```bash
# PHẢN DIỆN — không dùng với nguồn không tin cậy:
eval "$(untrusted-child)"
```

`eval` biến stdout của child thành **code shell trong caller**. Nếu output chứa command substitutions, redirections hoặc lệnh nguy hiểm, caller có thể thực thi chúng với quyền của mình.

Ngay cả khi “định dạng mong muốn” chỉ là `KEY=value`, vẫn phải kiểm tra tên biến, giá trị, newline, control characters và mục tiêu sử dụng. Ưu tiên **JSON/structured output được parse bằng API tin cậy**, schema/allowlist và cập nhật biến bằng API của parent thay vì chạy động shell code.

### 15.3. Output và exit code là hai kênh khác nhau

Một child có thể:

```text
stdout: {"mode":"development"}
stderr: Warning: using fallback
exit:   0
```

Parent cần **đọc kết quả**, kiểm tra code thành công/thất bại và xem liệu output hợp lệ hay không. Một child trả status `0` nhưng stdout sai schema **không nên được coi** là đã cung cấp cấu hình hợp lệ.

Trong Bash, gán `mode=$(tool)` lấy exit status của lời gọi phù hợp nếu không bị câu lệnh khác che mất trạng thái. Trong PowerShell/Python/Node.js có cơ chế bắt exit code và output riêng; mọi hệ phải xử lý lỗi có chủ đích.

### 15.4. PowerShell: child in giá trị, caller tự đặt `$env:`

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'DEMO_CHILD_FLAG_TRAINING', 'Process'
)

try {
    $value = & powershell.exe -NoProfile -Command `
        'Write-Output development'
    $exitStatus = $LASTEXITCODE

    if ($exitStatus -ne 0) {
        throw "Child exited with code $exitStatus"
    }
    if (@('development', 'production') -cnotcontains $value) {
        throw 'Child returned an invalid mode'
    }

    # Chính caller sửa Process environment của nó:
    $env:DEMO_CHILD_FLAG_TRAINING = $value
    'Caller set its own environment variable'
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_CHILD_FLAG_TRAINING', $original, 'Process'
    )
}
```

Mẫu dành cho Windows PowerShell được gọi từ một PowerShell phiên thử có `powershell.exe` trên `PATH`. `-NoProfile` làm ví dụ ít phụ thuộc startup; nó **không** chứng minh mọi child process đều an toàn. Khi chạy, parent chủ động nhận giá trị, kiểm tra mã thoát và chỉ chấp nhận giá trị trong danh sách rồi mới sửa biến của chính mình.

### 15.5. Python/Node.js: parse structured result

Trong ứng dụng thực, child có thể trả một JSON object giới hạn:

```json
{
  "version": 1,
  "environment": {
    "APP_MODE": "development",
    "TOOL_HOME": "/opt/example-tool"
  }
}
```

Parent cần xác thực **schema, số lượng biến, key allowlist, kiểu dữ liệu, độ dài, path, encoding, giá trị được phép và nguồn child**, rồi lựa chọn:

- Cập nhật environment riêng của parent nếu thật sự cần.
- Chỉ truyền các biến đó vào **child tiếp theo** mà không thay process-wide environment.
- Lưu cấu hình qua một API được kiểm soát nếu cần persistence.

**Không lấy JSON keys bất kỳ để gán vào environment**: các biến như `PATH`, `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS` hoặc các biến liên quan loader/runtime có thể ảnh hưởng cách thực thi code, nên cần policy riêng.

### 15.6. IPC và file cấu hình là các lựa chọn khác

Nếu child và parent cần trao đổi lâu dài, có thể dùng:

- Pipe/stdout có giao thức xác định.
- Socket, named pipe hoặc IPC channel được ứng dụng hỗ trợ.
- Configuration file được ghi **an toàn**, kiểm soát quyền, định dạng và reload rõ ràng.
- Database, service API hoặc message bus do tổ chức quản lý.

**Không có phương án nào tự làm OS cập nhật environment block của parent.** Parent cần *nhận thông điệp và xử lý*, hoặc chịu trách nhiệm reload cấu hình của nó.

## 16. Ranh giới tin cậy và các lỗi bảo mật thường gặp

Muốn “kích hoạt môi trường” có thể dẫn đến việc **cho script quyền sửa shell process của người dùng**. Vì vậy, đây vừa là vấn đề vòng đời process vừa là vấn đề **tin cậy code và dữ liệu**.

### 16.1. `source`/dot-sourcing thực thi code trong caller

```bash
# KHÔNG làm điều này với file chưa được xem xét:
source ./unknown-setup.sh
```

Không nên hiểu `source` là “nạp một file biến môi trường” như thao tác đọc thuần túy. File được source có thể:

- Chạy lệnh xóa/ghi tệp, gọi network hoặc sửa cấu hình.
- Ghi đè `PATH`, alias, function, shell options hoặc trap handlers.
- Thay `cd`, `umask`, environment hoặc exit luôn khỏi shell.
- Đọc secrets đang có trong process.
- Tạo child processes kế thừa những secrets đã export.

PowerShell dot-source và CMD `call` cũng phải được thực thi **chỉ với file tin cậy**. Một file `.env` đến từ nguồn chưa xác thực không nên được nâng thành script chỉ vì muốn nhanh chóng đặt biến.

### 16.2. `eval "$(child)"` trao quyền thực thi cho stdout

Một chương trình in code theo “activation hook” có thể là cơ chế được **công cụ tin cậy chính thức thiết kế**. Nhưng nếu nguồn bị kiểm soát bởi bên khác, `eval` tạo cơ hội **code injection**. Không eval nội dung network, output của plugin chưa review hoặc file cấu hình có quyền ghi quá rộng.

Giải pháp tốt hơn cho dữ liệu thông thường là **chọn một định dạng không thực thi**, parse nó, kiểm tra schema và allowlist, rồi cập nhật biến bằng API có sẵn.

### 16.3. `PATH` và những biến điều khiển loader có rủi ro cao

Không phải biến environment nào cũng chỉ là dữ liệu ứng dụng. Một số tên ảnh hưởng trực tiếp đến **việc tìm executable, thư viện, module hoặc hooks**:

```text
PATH
PYTHONPATH
NODE_OPTIONS
LD_LIBRARY_PATH
LD_PRELOAD
JAVA_TOOL_OPTIONS
```

Tác dụng chính xác còn tùy OS/runtime và các hạn chế bảo mật, nhưng **không chấp nhận giá trị tùy ý từ child không tin cậy**. Với `PATH`, ưu tiên đường dẫn tuyệt đối đã kiểm tra, đặt thứ tự một cách có chủ đích và tránh cho thư mục do người lạ ghi lên đầu search path.

### 16.4. Environment không phải kho bí mật an toàn

Credentials có thể bị lộ qua **child inheritance, debug logs, process introspection theo quyền, crash reports, build logs hoặc cấu hình container**. Một chương trình nhận secret qua environment có thể vô tình truyền nó cho tất cả child processes nếu dùng bản sao environment không lọc.

Sử dụng secret store, scoped credentials, file descriptor hoặc API bảo mật phù hợp; không in `env`, `printenv`, `set` hay `Get-ChildItem Env:` nguyên vẹn khi báo lỗi. Nếu cần chẩn đoán, chỉ lấy **tên biến cần thiết**, không lộ giá trị.

### 16.5. Đổi process-wide environment trong ứng dụng đa luồng

Nếu ứng dụng có nhiều luồng cùng spawn child:

```text
Thread A: set APP_MODE=dev
Thread B: spawn worker B
Thread A: restore APP_MODE=prod
```

Worker B có thể kế thừa giá trị **không mong muốn** tùy thời điểm. Cách tránh là tạo **environment riêng cho từng lời gọi spawn** thay vì thay process-global env giữa các threads. Cần xem API và mô hình đồng bộ của runtime thật.

### 16.6. Quyền OS vẫn áp dụng sau activation

Đổi PATH hoặc `APP_MODE` không cấp thêm quyền đọc/ghi theo ACL, không làm process trở thành Administrator/root và không vượt application control. Nếu child cần quyền truy cập một tài nguyên, phải giải quyết **đúng identity, ownership, token và permission**, không coi environment activation như lệnh nâng quyền.

### 16.7. Tránh sửa persistent environment để chữa một subprocess

Nếu chỉ một tool con cần biến, ghi biến **User/Machine** làm rộng ảnh hưởng cho nhiều chương trình và có thể kéo secrets vào những phiên tương lai. Chọn process/job/child scope hẹp nhất, lưu snapshot nếu có thay đổi thật và xác minh launcher sẽ nạp cấu hình như dự kiến.

## 17. Thực hành cách ly: chỉ dùng biến giả và tiến trình thử

Các ca dưới đây không ghi file. Mục tiêu là xác minh **sự thay đổi không tự vượt ranh giới process**. Chọn đúng shell trên máy thử; không chuyển nguyên cú pháp Bash sang CMD hoặc PowerShell.

### 17.1. Bash: nhận env khi spawn, nhưng child không trả ngược

```bash
(
    export DEMO_PARENT_FLAG='from-parent'

    bash -c '
        printf "Child inherited: %s\n" "$DEMO_PARENT_FLAG"
        export DEMO_CHILD_FLAG="from-child"
        printf "Child set: %s\n" "$DEMO_CHILD_FLAG"
    '

    printf 'Parent child-flag: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
)
```

Kỳ vọng:

```text
Child inherited: from-parent
Child set: from-child
Parent child-flag: <UNSET>
```

Vòng `(...)` giữ biến giả trong subshell, tránh làm shell tương tác bên ngoài thay đổi. Đây là thử nghiệm **của Bash trên Unix/Git Bash**, không là kiểm thử tất cả khả năng kernel/host.

### 17.2. Bash: một nhóm lệnh trong shell hiện tại

```bash
(
    DEMO_SAME_SHELL='before'

    {
        DEMO_SAME_SHELL='after'
    }

    printf 'Within the same shell: %s\n' "$DEMO_SAME_SHELL"
)
```

Kết quả `after` thể hiện nhóm `{ ...; }` chạy trong shell hiện tại (ở đây là subshell do cặp ngoặc ngoài tạo). Nó không chứng minh một process khác có thể sửa parent: **các lệnh đều thực thi trong cùng logical shell environment**.

### 17.3. CMD: khác biệt giữa phiên CMD và child CMD

Trong một **CMD thử**, sử dụng tên biến giả chưa dùng cho mục đích khác:

```bat
rem Child cmd.exe thay biến rồi tự in.
cmd /d /c "set DEMO_CHILD_FLAG_TRAINING=child& set DEMO_CHILD_FLAG_TRAINING"

rem Caller chỉ xem giá trị của chính nó:
set DEMO_CHILD_FLAG_TRAINING
```

Child có thể in `DEMO_CHILD_FLAG_TRAINING=child`. Caller vẫn giữ giá trị của nó (hoặc báo biến không tồn tại). Không cần tạo `.bat` để minh họa child process.

### 17.4. PowerShell: cùng process và child process

```powershell
$name = 'DEMO_CHILD_FLAG_TRAINING'
$old = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    & { $env:DEMO_CHILD_FLAG_TRAINING = 'same-process' }
    'After script block: ' + $env:DEMO_CHILD_FLAG_TRAINING

    & powershell.exe -NoProfile -Command `
        '$env:DEMO_CHILD_FLAG_TRAINING = 42; Write-Output $env:DEMO_CHILD_FLAG_TRAINING'

    'After child process: ' + $env:DEMO_CHILD_FLAG_TRAINING
}
finally {
    [Environment]::SetEnvironmentVariable($name, $old, 'Process')
}
```

Kỳ vọng lần lượt:

```text
After script block: same-process
42
After child process: same-process
```

Điều này cho thấy `& { ... }` chạy **trong cùng PowerShell process** và đổi `$env:*`, trong khi gọi `powershell.exe` tạo một child process với environment riêng. `finally` hoàn nguyên biến giả.

### 17.5. Python: chỉ truyền env riêng cho child

Sử dụng ví dụ `subprocess.run(..., env=child_env)` ở mục 8. Kỳ vọng parent environment không đổi, con in giá trị được truyền. Không cần thay User/Machine environment hoặc cấp quyền Administrator để thử.

### 17.6. Kiểm tra không làm thay PATH thật

Nếu chỉ muốn xem **child có thể nhận PATH tùy chỉnh**:

```bash
(
    PATH="/opt/example-tool/bin:$PATH"
    printf 'This subshell has a modified PATH\n'
)
```

Shell ngoài ngoặc giữ PATH cũ. Tuy nhiên `/opt/example-tool/bin` là **placeholder**, không bảo đảm thư mục tồn tại. Không thực thi binary từ thư mục tùy ý khi chưa xác minh nguồn.

## 18. Quy trình chẩn đoán: biến bị mất ở ranh giới nào?

Một người báo “script activate chạy thành công nhưng ứng dụng vẫn không thấy biến”. Đừng lập tức đổi User/Machine environment. Hãy theo chuỗi:

```text
           Biến không có ở nơi ứng dụng cần?
                         |
                         v
            Xác định process cần dùng biến
                  (app hay child?)
                         |
                         v
            Ai tạo process đó, khi nào?
                         |
                         v
          Script chạy CÙNG process hay process MỚI?
                  /                    \
             Cùng process          Process mới
                  |                    |
                  v                    v
           Xem scope/khả năng      Không tự trả env
           export/cache của app    về parent
                  \                    /
                   \                  /
                         v
            Chọn: parent set env / truyền env
              khi spawn / shell integration
                         |
                         v
             Kiểm tra consumer và rollback
```

### 18.1. Bảng tình huống và nguyên nhân

| Triệu chứng | Giải thích thường gặp | Hướng xử lý đúng |
| --- | --- | --- |
| Bash script chạy `export` xong caller không có biến | Chạy bằng `bash script.sh` hoặc `./script.sh` ở process con | `source` script tin cậy nếu muốn sửa shell; hoặc parent tự đặt biến |
| `source activate.sh` thành công nhưng IDE plugin không thấy | IDE đã chạy trước, không phải child của shell đã source | Cấu hình IDE/run configuration hoặc launch IDE sau khi chuẩn bị env |
| Chạy `bash -c 'cd ...'` mà shell vẫn ở chỗ cũ | `cwd` là trạng thái process | `cd` trong shell hiện tại hoặc dùng output path rồi caller tự `cd` |
| Pipeline `producer | read variable` không giữ biến | `read` có thể chạy trong subshell environment | Dùng command substitution/đọc trong caller, xét shell và `lastpipe` |
| PowerShell `& { $env:NAME=... }` vẫn thấy NAME | Scriptblock chạy cùng PowerShell process | Đây là hành vi hợp lệ, không phải child OS ghi ngược |
| PowerShell `& .\setup.ps1` không giữ `$LocalName` | Script scope khác scope của caller | Dot-source script tin cậy nếu thật sự cần variables/functions |
| PowerShell `& .\setup.ps1` vẫn giữ `$env:NAME` | `$env:*` là process environment chung | Nếu cần cách ly, gọi process PowerShell mới |
| PowerShell `powershell.exe -File ...` không sửa caller | OS process con riêng | Parent set env hoặc nhận dữ liệu từ child |
| CMD `cmd /c` set biến rồi biến mất | CMD process mới đã thoát | Parent CMD cần `set`/`call` phù hợp hoặc truyền từ launcher |
| CMD `call child.cmd` vẫn không giữ biến | Batch dùng `setlocal` hoặc tự hoàn nguyên | Kiểm tra `setlocal`/`endlocal`, tránh sửa file ngoài quyền |
| CMD `echo %VAR%` sau `set` trong `( ... )` hiển thị cũ | `%VAR%` mở rộng khi parse cả block | Hiểu expansion timing/delayed expansion |
| CI step A đặt biến, step B không có | Step B thường chạy shell process khác | Dùng output/env propagation của CI hoặc job env |
| `.env` có biến nhưng app không thấy | `.env` không tự được OS tải | Chỉ định dotenv loader/launcher cho đúng process |
| Python `subprocess` child set `os.environ`, parent không đổi | Process isolation | Caller parse output hoặc tự xây `env=` |
| Node `spawn` child sửa `process.env`, parent không đổi | Process isolation | Truyền `env` theo child hoặc IPC |
| `venv` activate trong `bash -c` nhưng shell caller không đổi | Activate trong child Bash | `source` trong shell mong muốn hoặc dùng venv interpreter trực tiếp |
| App thay User environment nhưng terminal cũ không đổi | Persistent config khác environment block đang chạy | Khởi tạo process phù hợp từ launcher đã cập nhật |
| Đổi PATH trong terminal không sửa service | Service có process/identity/launcher riêng | Cấu hình service đúng scope, restart/reload theo runbook |
| Tool đã nhận env nhưng vẫn dùng settings cũ | App/library cache config hoặc có CLI/config ưu tiên khác | Xác định ưu tiên config và thời điểm reload |
| Child được cấp PATH nhưng báo không tìm executable | Path sai OS, quoting sai hoặc executable thiếu | Xem đúng path/executable, env whitelist và quyền |
| `source` script làm shell gặp hành vi lạ | Code được thực thi trong caller và có side effects | Review/rollback, tránh source file không tin cậy |

### 18.2. Thu thập bằng chứng không làm lộ secrets

| Điều cần biết | Bash/Unix | PowerShell/Windows |
| --- | --- | --- |
| Shell/runtime | `printf '%s\n' "$BASH_VERSION"` khi là Bash | `$PSVersionTable.PSVersion`, `$Host.Name` |
| Process hiện tại | `printf '%s\n' "$$"` trong Bash | `$PID` |
| Parent process | `ps`/OS API phù hợp khi được phép | OS process inspection phù hợp |
| CWD | `pwd` | `Get-Location` |
| Một biến cụ thể có được đặt? | `test "${NAME+x}" = x` (không in giá trị) | `[Environment]::GetEnvironmentVariable('NAME', 'Process') -ne $null` |
| Interpreter được gọi | `command -v bash` hoặc đường tuyệt đối | `Get-Command powershell.exe,pwsh -ErrorAction SilentlyContinue` |
| Exit status | `$?` ngay sau command, trước khi ghi đè | `$LASTEXITCODE` sau native child; exception/error tương ứng |

**Chỉ kiểm tra đúng biến cần thiết**. Một số biến như `PATH` hoặc proxy settings cũng có thể lộ đường dẫn nội bộ; không xuất toàn bộ process environment ra log/ticket.

### 18.3. Bảy bước sửa đúng điểm

1. **Xác định process đang thiếu biến**: ứng dụng GUI, terminal, worker service hay child native command?
2. **Xác định parent/launcher và thời điểm spawn**: ứng dụng cần được cấp env **trước khi chạy**, hay có API reload?
3. **Xác định lệnh thực**: `source`, `bash -c`, `cmd /c`, `call`, PowerShell `&`, dot-source hay `Start-Process`?
4. **Chụp trạng thái trước/sau trong đúng process**, chỉ với tên biến giả hoặc đọc trạng thái của biến cần thiết, không in secrets.
5. **Phân biệt env với shell-local scope**: `export`, `$env:*`, `set`, biến PowerShell, `PATH`, cwd và aliases.
6. **Chọn biện pháp ít ảnh hưởng nhất**: source file tin cậy, parent env mapping, config job/service, gọi interpreter trực tiếp hoặc parse output của child.
7. **Xác minh consumer thật**: tool tìm đúng executable, nhận đúng biến, xuất đúng mã thoát; rollback/cleanup đúng scope.

### 18.4. “Con thông báo thành công” chưa đủ

Nếu child in:

```text
Environment activated successfully
```

thông điệp đó có thể hoàn toàn đúng **trong process của child**. Nếu caller chưa thay env của chính nó hoặc chưa truyền env cho workload khác, câu thông báo không chứng minh **ứng dụng cha đã được kích hoạt**.

### 18.5. Khi nào phải nhờ admin?

Đặt biến Process cho shell/child của chính bạn thường không cần nâng quyền. Nếu nhiệm vụ đòi thay config service, User/Machine persistent environment, global PATH, container orchestrator hoặc IDE-managed settings của người khác, phải dùng quyền và quy trình quản trị phù hợp. **Nâng quyền không giải quyết được bản chất process isolation**.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Vì sao child không sửa được parent?

**Câu hỏi:** Ứng dụng A spawn shell B. B chạy `export APP_MODE=dev` rồi exit `0`. Vì sao A vẫn thấy `APP_MODE=prod`?

**Đáp án:** B có **environment riêng** được chuẩn bị khi spawn. Export trong B thay B và các child mới của B, không tự ghi lại environment block của A. Exit code `0` chỉ cho biết B hoàn thành theo quy tắc của nó.

### Bài 2 — Bash `bash script.sh` so với `source script.sh`

**Đáp án:** `bash script.sh` thường tạo Bash process mới, nên `export` trong script không tồn tại ở shell caller. `source script.sh` thực thi code trong shell hiện tại, nên thay đổi shell/env có thể còn. Chỉ source script **được tin cậy**.

### Bài 3 — Bash `export` so với shell variable

```bash
SHELL_ONLY=abc
export EXPORTED=xyz
```

**Đáp án:** Native child được spawn sau đó thường có `EXPORTED=xyz`, nhưng `SHELL_ONLY` không được truyền vào environment chỉ vì biến ấy tồn tại trong Bash. Cần `export` để child thấy theo cơ chế shell.

### Bài 4 — Dấu ngoặc tròn trong Bash

```bash
(
    APP_MODE=development
)
```

**Đáp án:** Bash thực thi trong **subshell environment**, nên `APP_MODE` của shell ngoài ngoặc không tự thay. Đây là công cụ hữu ích để **khoanh vùng thay đổi** trong một nhóm lệnh.

### Bài 5 — `exec some-program` có sửa parent không?

**Đáp án:** Không. `exec` thường thay shell process bằng chương trình mới và chuyển môi trường đã chuẩn bị cho chương trình ấy. Process cha đã launch shell **không tự bị sửa**; shell ban đầu cũng không còn sau khi `exec` thành công.

### Bài 6 — Vì sao `cd` trong child không đổi thư mục caller?

**Đáp án:** Current directory là trạng thái process. Child có thể `cd` rồi hoàn thành; caller vẫn ở working directory của nó. Muốn caller đổi chỗ, thực hiện `cd` trong caller hoặc nhận path từ child rồi caller chủ động `cd`.

### Bài 7 — CMD `call` có giống `cmd /c` không?

**Đáp án:** Không. `call child.cmd` có thể thực thi child batch trong **cùng CMD process** và quay về batch caller; `cmd /c child.cmd` khởi tạo **CMD process mới**. Biến được set trong process mới không tự cập nhật CMD parent.

### Bài 8 — CMD `setlocal` làm gì?

**Đáp án:** Nó bắt đầu phạm vi **cục bộ cho environment** trong batch; `endlocal` hoặc kết thúc batch khôi phục trạng thái tương ứng. Vì vậy batch được gọi bằng `call` vẫn có thể không để lại biến cho caller nếu có `setlocal`.

### Bài 9 — Biến `%NAME%` trong CMD block có thể sai lúc nào?

**Đáp án:** Trong khối `(...)`, CMD có thể mở rộng `%NAME%` **ngay khi parse block** trước khi chạy một lệnh `set` nằm bên trong. Cần hiểu timing và delayed expansion, không kết luận child/parent isolation chỉ từ một dòng `echo`.

### Bài 10 — PowerShell `& .\setup.ps1` có phải process khác?

**Đáp án:** Thường **không**. File được thực thi trong cùng PowerShell process nhưng có script scope riêng. Vì vậy `$env:APP_MODE` có thể còn ở caller, trong khi `$LocalName` hoặc function khai báo trong script scope thường không tự xuất hiện ở caller.

### Bài 11 — PowerShell dot-source khác call operator?

**Đáp án:** `. .\setup.ps1` chạy script trong **scope hiện tại**, nên variables/functions có thể còn trong caller. `& .\setup.ps1` tạo **script scope** thông thường, nhưng vẫn có thể sửa process environment vì cùng PowerShell process. Chỉ dot-source script đã review.

### Bài 12 — PowerShell `powershell.exe -File` có sửa caller không?

**Đáp án:** Không tự sửa. `powershell.exe` là process riêng, nhận environment khi khởi chạy. `$env:NAME` do script bên trong process đó đặt không được đồng bộ ngược vào PowerShell đã gọi nó.

### Bài 13 — PowerShell `Start-Process` dùng khi nào?

**Đáp án:** Khi cần tạo process mới. Nó không phải thao tác “source script trong caller”. Nếu cần env riêng, dùng các tham số/API được **phiên bản PowerShell hỗ trợ** hoặc host launcher, thay vì mong child process sẽ cập nhật parent.

### Bài 14 — Python `subprocess.run(env=...)` thay environment của ai?

**Đáp án:** Tham số `env` cung cấp environment cho **child được tạo**. Nếu `env = os.environ.copy()` rồi chỉnh mapping riêng, `os.environ` của Python parent vẫn nguyên. Child có thể đổi environment của chính nó mà không sửa parent.

### Bài 15 — Node.js `spawn` và `process.env`

**Câu hỏi:** Một child Node chạy `process.env.APP_MODE='dev'`; Node parent có thấy cập nhật sau khi child thoát không?

**Đáp án:** Không tự cập nhật. Nếu parent muốn child chạy với `dev`, parent truyền `{ env: { ...process.env, APP_MODE: 'dev' } }`. Nếu parent muốn học giá trị được child tính toán, hãy nhận dữ liệu qua stdout/IPC rồi **parent tự xử lý**.

### Bài 16 — Venv Python có luôn cần `source activate` không?

**Đáp án:** Không. Trong nhiều tác vụ, có thể gọi trực tiếp `.venv/bin/python` hoặc `.venv\Scripts\python.exe` và `-m pip` đúng interpreter. Activation hữu ích khi muốn **sửa PATH/prompt của shell hiện tại** và các biến khác mà toolchain yêu cầu.

### Bài 17 — Vì sao script activate trong một CI step không ảnh hưởng step sau?

**Đáp án:** Nhiều CI systems tạo **shell process riêng theo step**. `export`/activation trong step trước chỉ tác động shell đó và child nó spawn, không tự thay launcher hoặc shell của step sau. Dùng cơ chế **output/environment persistence do CI hỗ trợ** hoặc cấu hình ở phạm vi job.

### Bài 18 — IDE đã mở trước activation

**Câu hỏi:** Từ terminal tích hợp của IDE, bạn `source .venv/bin/activate`; tại sao IDE extension vẫn dùng Python cũ?

**Đáp án:** Extension/language server có thể do **IDE process/helper** khởi chạy, không bởi terminal shell đã source. Cấu hình interpreter/run configuration của IDE hoặc khởi chạy ứng dụng từ môi trường được chuẩn bị trước, theo quy trình chính thức.

### Bài 19 — `eval "$(child)"` có an toàn nếu child chỉ in `export`?

**Đáp án:** Chỉ có thể xét khi tool/hook **được tin cậy và kiểm soát nguồn**. `eval` thực thi bất kỳ code shell nào do child in ra với quyền của caller. Với dữ liệu ứng dụng thông thường, nên dùng **structured output, schema/allowlist và API parent**, không eval dữ liệu không tin cậy.

### Bài 20 — Thiết kế công việc automation an toàn

**Tình huống:** Ứng dụng Python desktop cần chạy `analyze.py` trong một venv với `APP_MODE=production`, trong khi môi trường của Python desktop app không được thay và secrets không được lộ qua logs.

**Đáp án đề xuất:**

1. Xác định **đúng interpreter** trong venv, tránh dựa vào `PATH` của shell khác.
2. Dùng `subprocess.run([venv_python, script_path], env=child_env, cwd=approved_dir, ...)` với danh sách đối số, không tự ghép một shell string.
3. Tạo `child_env` từ allowlist cần thiết hoặc bản sao đã lọc, thêm `APP_MODE=production`, kiểm tra các đường dẫn.
4. Không sửa `os.environ` process-wide của desktop app để tránh race với các worker khác.
5. Chỉ cấp secrets thực sự cần qua cơ chế bảo mật phù hợp; không log toàn bộ `child_env`.
6. Kiểm tra `returncode`, stdout/stderr và timeout theo quy trình; tránh in token vào output.
7. Nếu `analyze.py` tính thêm cấu hình cho parent, xuất kết quả **định dạng có schema**, parent validate trước khi tự áp dụng.
8. Test thực tế trên OS/launcher phù hợp; xác minh parent env **không đổi** và child nhận đúng interpreter/variables.

## 20. Ghi nhớ

- **Một child process thường có environment riêng được cấp lúc spawn.** Nó có thể nhận giá trị từ parent, nhưng việc con tự `export`/`set`/`os.environ` không đồng bộ ngược vào environment của cha.
- **Muốn thay shell hiện tại, lệnh phải chạy trong chính shell đó hoặc shell chủ động nhận dữ liệu rồi tự thay.** Bash `source`/`.` là thực thi code trong caller, không phải child gửi biến ngược lên.
- **Trong CMD, `call child.cmd` khác `cmd /c child.cmd`; `setlocal` có thể hoàn nguyên thay đổi.** Đừng suy biến tồn tại chỉ từ tên `.bat` hoặc từ kết quả `echo` chưa xét expansion timing.
- **Trong PowerShell, `& .\script.ps1` thường vẫn ở cùng process nhưng chạy script scope riêng.** `$env:*` có thể còn, còn PowerShell variables/functions có quy tắc scope khác. Dot-sourcing `. .\script.ps1` là chủ động chạy trong caller scope.
- **`powershell.exe -File`, `pwsh -File`, Bash `bash -c`, Python `subprocess` và Node.js `spawn` tạo child processes** theo launcher/API tương ứng; không tự sửa parent đang chạy.
- **Ứng dụng cha nên chuẩn bị environment trước khi spawn** hoặc truyền mapping riêng cho từng child. Với app đa luồng, tránh thay process-wide environment rồi hoàn nguyên vì có race.
- **IDE, CI, service, container và terminal tích hợp có launcher/process riêng.** Activation ở một terminal không tự lan sang IDE hoặc step/job khác.
- **Kích hoạt venv/toolchain chủ yếu là cấu hình PATH và shell state.** Nếu không cần prompt/shell state, có thể gọi trực tiếp executable/interpreter trong môi trường đã chọn.
- **Nếu child tính cấu hình cho parent, dùng stdout/IPC/file/API có schema rồi parent tự cập nhật.** Exit code thành công không mang theo environment; không `eval` output không tin cậy.
- **Environment có ranh giới bảo mật.** Không source/dot-source scripts chưa review, không để child điều khiển PATH/loader flags tùy ý, không phát tán credentials qua env/logs và không sửa global User/Machine settings để che lỗi process isolation.
- **Chẩn đoán bằng process và scope thực**, đối chiếu trước/sau ở đúng launcher, xác nhận mã thoát, command resolution và consumer thực tế thay vì chỉ tin thông điệp “activated”.

## Tài liệu tham khảo

Các nguồn sau mô tả cơ chế ở từng nền tảng. Khi triển khai, đọc tài liệu **đúng phiên bản runtime** và tuân thủ chính sách của ứng dụng:

- [GNU Bash Manual — Command Execution Environment](https://www.gnu.org/software/bash/manual/html_node/Command-Execution-Environment.html): môi trường tạo command, export và child execution.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): dot command, `eval`, `exec`, `umask`.
- [Python Documentation — subprocess](https://docs.python.org/3/library/subprocess.html): API khởi chạy child, `env`, `cwd`, output và exit status.
- [Python Documentation — venv](https://docs.python.org/3/library/venv.html): activation và cách chạy interpreter của virtual environment.
- [Node.js Documentation — child_process](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `env` và xử lý process output.
- [Microsoft Learn — about_Scopes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_scopes): script scope, call operator và dot-sourcing.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): process/user/machine environments và `$env:`.
- [Microsoft Learn — call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): gọi batch file từ batch file.
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): local environment của batch process.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): khởi tạo process và các tham số theo phiên bản.

**Kết luận:** Quy tắc thực dụng là **“parent quyết định environment của child; child trả kết quả qua dữ liệu, không tự sửa environment parent”**. Những trường hợp Bash `source`, CMD `call` và PowerShell `&` còn hiệu lực trong caller đều cần hiểu đúng **ranh giới process và scope**, thay vì xem chúng là ngoại lệ cho phép một child process tùy ý sửa cha.
