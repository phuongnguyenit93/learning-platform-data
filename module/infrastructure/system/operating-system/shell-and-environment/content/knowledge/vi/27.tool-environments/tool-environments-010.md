# Môi trường dự án, môi trường ảo và cơ chế kích hoạt

Một dự án Python chạy đúng trên máy cá nhân nhưng báo thiếu thư viện khi vào CI; mở terminal mới làm lệnh `python` trỏ về phiên bản khác; kích hoạt môi trường ảo trong Bash rồi chuyển sang PowerShell khiến `pip` cài gói vào nơi không mong muốn. Một dự án Node cần một phiên bản Node khác dự án bên cạnh, trong khi một ứng dụng Java lại có `JAVA_HOME` và `PATH` riêng. Đây không chỉ là “lỗi cài thư viện”: nó là bài toán **chọn đúng công cụ, môi trường process, bộ phụ thuộc và cơ chế kích hoạt**.

Bài thuộc chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu của module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tự động hóa an toàn giữa Bash và PowerShell. Trong bài này, chúng ta xây dựng một mô hình rõ ràng cho **môi trường dự án (project environment)**, **môi trường ảo (virtual environment)** và **kích hoạt (activation)**, rồi áp dụng cho Python, Node.js, các trình quản lý phiên bản, CI và container mà không nhầm lớp nào đang có hiệu lực.

> **Ý chính:** “Kích hoạt” thường là **sửa trạng thái shell hiện tại**, nhất là `PATH`, prompt và một vài biến khác. Nó **không chuyển cả hệ điều hành vào môi trường mới**, không tự cài dependency, không bảo đảm shell khác cùng nhận thay đổi và không thay thế việc khóa phiên bản hay xác minh executable thực tế.

## 1. Môi trường dự án không phải một khái niệm duy nhất

Một dự án có thể phụ thuộc vào nhiều lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Hệ điều hành và architecture | Binary chạy trên platform nào? | Linux x86-64, Windows ARM64 |
| Shell / terminal | Chuỗi command được parser nào đọc? | Bash, POSIX sh, PowerShell, CMD |
| Interpreter/runtime | Phiên bản chương trình thực thi nào? | Python 3.x, Node.js, Java JDK |
| Công cụ trên `PATH` | Gõ `python`/`node` chọn executable nào? | `.venv/bin/python`, `node.exe` |
| Dependency environment | Gói nào có sẵn cho runtime ấy? | Python site-packages, `node_modules` |
| Biến environment | Configuration runtime được truyền ra sao? | `APP_ENV`, `JAVA_HOME`, `VIRTUAL_ENV` |
| Working directory | Đường dẫn tương đối trỏ tới đâu? | Root của repository hoặc thư mục test |
| Lockfile/build metadata | Làm sao dựng lại cùng dependency? | `requirements.txt`, `package-lock.json` |
| Credential/secret | Dữ liệu nhạy cảm được cấp ở đâu? | Secret manager/CI secret |
| Container/runner | Process thật chạy dưới identity và filesystem nào? | Container image, CI worker |

Một **project environment** là tổng hợp có chủ đích của các lớp cần cho dự án, chứ không phải chỉ tên folder `.venv` hoặc việc terminal đổi màu prompt.

### 1.1. Mục đích của việc tách môi trường theo dự án

Giả sử dự án A yêu cầu thư viện phiên bản 1 còn dự án B yêu cầu phiên bản 2. Nếu mọi dự án ghi chung vào gói toàn cục, một lệnh cài đặt cho B có thể làm A hỏng. Cơ chế môi trường riêng giúp:

- Giảm xung đột giữa những tập dependency.
- Biết rõ interpreter và công cụ của từng dự án.
- Hạn chế việc cài package vào system Python hoặc toolchain toàn cục.
- Tái hiện môi trường trong CI và trên máy đồng nghiệp.
- Dọn/tạo lại môi trường từ nguồn khai báo khi nó hỏng.
- Giảm phụ thuộc vào profile cá nhân và PATH của user.

**Giới hạn:** Môi trường riêng không tự bảo vệ khỏi mã độc trong package, lỗ hổng dependency, quyền truy cập filesystem hoặc kết nối mạng.

## 2. Phân biệt project environment, virtual environment và container

| Khái niệm | Ranh giới chính | Có gì thường được tách riêng? | Điều không tự tách |
| --- | --- | --- | --- |
| Python `venv` | Interpreter + nơi cài Python packages | `python`/`pip` trong venv, site-packages | Hệ điều hành, network, user privileges |
| Conda environment | Bộ packages/runtime được quản lý bằng Conda | Python và nhiều thư viện/native dependencies | Toàn bộ kernel, OS permissions |
| Node project local install | Package tree của dự án | `node_modules`, executables dưới `node_modules/.bin` | Node runtime tự động, trừ khi manager chọn version |
| Runtime version manager | Phiên bản executable đang được chọn | Python/Node/Java theo project hoặc shell | Dependencies ứng dụng nếu không có cơ chế riêng |
| Container | Filesystem/process/network namespace theo cấu hình runtime | Image, binaries, libraries, process view | Kernel host; không mặc định là sandbox bảo mật tuyệt đối |
| Shell activation | Một số biến/trạng thái của shell đang mở | Thường là `PATH` và prompt | Gói, OS, process đã chạy, shell khác |

### 2.1. Virtual environment không phải virtual machine

Python venv không khởi chạy kernel riêng và không dùng hypervisor. Process Python trong venv vẫn chạy với **quyền của user/service process**, có thể truy cập filesystem và network theo quyền thông thường.

### 2.2. Container cũng không thay thế version pinning

Một image container cung cấp base runtime xác định hơn, nhưng nếu Dockerfile cài package qua nhãn `latest` hoặc dùng dependency ranges không khóa, lần build sau vẫn có thể ra kết quả khác. **Isolation** và **reproducibility** là hai mục tiêu liên quan nhưng tách biệt.

### 2.3. Activation khác cài package

`source .venv/bin/activate` không tải thư viện. `python -m pip install ...` mới là một thao tác có thể thay dependency (khi môi trường đúng, có mạng/cache và quyền). Đừng gọi activation là “install môi trường” nếu nó chỉ đổi shell state.

## 3. Shell, process và phạm vi thay đổi environment

Mỗi process thường nhận một **environment block** lúc được tạo. Shell có thể cập nhật environment của chính nó rồi truyền bản sao cho child process **sau đó**. Child đổi environment của nó không tự cập nhật parent hay các shell đã chạy.

```text
Terminal / IDE launcher
          |
          +-- Shell A  [PATH=system]
          |       |
          |       +-- activate  -> Shell A [PATH=project-first]
          |       |
          |       +-- python    -> child nhận PATH từ A
          |
          +-- Shell B  [PATH=system] (có thể không nhận thay đổi ở A)
```

Vì vậy, kích hoạt venv ở tab A thường **không** làm tab B, task runner, service hoặc terminal tích hợp IDE đang chạy tự kích hoạt.

### 3.1. Biến shell cục bộ và environment được export trong Bash

```bash
PROJECT_MODE=dev

# Chương trình con chỉ nhận biến khi được export,
# trừ khi đã export từ trước hoặc truyền ngay trước lệnh.
export PROJECT_MODE

bash -c 'printf "child PROJECT_MODE=%s\n" "$PROJECT_MODE"'
```

Trong Bash, `source file` (hoặc `. file`) chạy nội dung **trong shell hiện tại**; chạy `bash file` sẽ tạo shell/process con và các phép gán trong con không tự đổi shell cha.

### 3.2. PowerShell có cú pháp environment khác

```powershell
$env:PROJECT_MODE = 'dev'
$env:PROJECT_MODE
```

PowerShell dùng `Env:` provider/`$env:NAME`, không dùng `export PROJECT_MODE=dev` như Bash. Trong CMD:

```bat
set "PROJECT_MODE=dev"
echo PROJECT_MODE=%PROJECT_MODE%
```

Không copy cú pháp activation của một shell sang shell khác; đường dẫn script và quyền thực thi cũng có thể khác.

## 4. `PATH` là cơ chế chính nhưng không phải tất cả

Nhiều activation script đưa directory chứa executable của môi trường dự án lên đầu `PATH`. Khi người dùng gõ một tên trần, shell/OS có thể tìm binary trong directory mới trước directory hệ thống.

```text
Trước:
  /usr/local/bin : /usr/bin : /bin

Sau khi activate venv Python (minh họa):
  /work/app/.venv/bin : /usr/local/bin : /usr/bin : /bin
```

Trên Windows, các PATH entries thường được phân tách bằng dấu `;` thay vì `:`, và Python venv thường chứa `Scripts\python.exe`.

### 4.1. Vì sao thứ tự PATH quan trọng?

Một project cần `python` nằm trong `.venv`. Nếu `PATH` trỏ tới `/usr/bin` trước, lệnh tên trần có thể chọn Python hệ thống, trong khi `python -m pip install` cài package vào nơi khác mong đợi.

Ngược lại, nếu một directory do user không tin cậy có quyền ghi đứng đầu PATH, kẻ khác có thể đặt executable cùng tên để **hijack command lookup**. Activation là một thay đổi có tác động bảo mật; chỉ dùng môi trường và script thuộc dự án đáng tin.

### 4.2. Lookup của shell còn có nhiều lớp

Bash có thể có alias/function/builtin/hash table; PowerShell có alias/function/cmdlet/application; CMD có builtin, current directory và `PATHEXT`. Do đó, **PATH giống nhau chưa bảo đảm cùng tên lệnh chọn cùng executable**.

### 4.3. Đọc PATH không sửa nó

Trong Bash:

```bash
printf '%s\n' "$PATH"
type -a python
command -v python
```

Trong PowerShell:

```powershell
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
```

Trong CMD:

```bat
echo %PATH%
where.exe python
```

Các kết quả trên là ảnh chụp **process/shell hiện tại**. `where.exe` không liệt kê alias/function của PowerShell; `command -v` trong Bash có thể tìm shell command chứ không chỉ file ngoài PATH. Hãy đọc đúng loại command mà bạn cần xác minh.

## 5. Python venv: cấu trúc và nguyên tắc vận hành

Với một Python interpreter có module `venv`, có thể tạo môi trường riêng tại đường dẫn của dự án:

```bash
# Ví dụ: chạy trong một project test được phép tạo thư mục.
python3 -m venv .venv
```

Trên Windows PowerShell, khi `py` launcher được cài và cấu hình phù hợp:

```powershell
py -m venv .venv
```

Đây là **lệnh tạo file/directory thật**. Nó không chỉ kiểm tra thông tin. Trên Linux distro có thể cần cài gói hệ thống cung cấp `venv`; trên Windows, `py` không nhất thiết tồn tại.

### 5.1. Cấu trúc minh họa

```text
project/
├── app/
├── tests/
├── pyproject.toml
└── .venv/
    ├── pyvenv.cfg
    ├── bin/              # POSIX: python, pip, activate
    └── ...               # packages và metadata
```

Trên Windows, folder executable/script thường là `.venv\Scripts` thay cho `.venv/bin`. Không tự suy layout giống nhau cho mọi Python version/OS.

### 5.2. `venv` là dự án hay artifact?

Directory `.venv` thường là **artifact tái tạo được**, không phải mã nguồn chính. Thường không commit cả `.venv` vào Git vì chứa binary, path và dependency gắn hệ điều hành. Nhưng file khai báo dependency, lockfile và hướng dẫn setup **nên được quản lý** để dựng môi trường mới.

### 5.3. Không cần activation để dùng venv

Một Python interpreter bên trong venv có thể được gọi trực tiếp:

```bash
.venv/bin/python -V
.venv/bin/python -m pip --version
```

Trên PowerShell Windows:

```powershell
& '.\.venv\Scripts\python.exe' -V
& '.\.venv\Scripts\python.exe' -m pip --version
```

Điều này thường rõ ràng hơn trong automation: bạn chọn **đúng executable bằng path**, không phụ thuộc shell có chạy activation trước hay không.

## 6. Kích hoạt Python venv trong Bash và POSIX shell

Trong Bash, câu lệnh quen thuộc là:

```bash
# Chạy khi project có sẵn .venv đáng tin và bạn đang ở project root:
source .venv/bin/activate
```

Với POSIX shell hỗ trợ cú pháp dot:

```sh
. .venv/bin/activate
```

Nội dung `activate` được chạy **trong shell hiện tại**, thường sửa `PATH`, đặt `VIRTUAL_ENV`, giữ một số trạng thái cũ để phục hồi và có thể đổi prompt. Nếu chạy:

```bash
bash .venv/bin/activate
```

bạn khởi chạy **shell con** rồi để nó thoát: thay đổi environment của shell con không được tự đồng bộ vào shell cha. Vì vậy câu lệnh này thường không đạt mục tiêu activation cho prompt đang sử dụng.

### 6.1. Trước và sau activation nên kiểm tra những gì?

Trên Bash:

```bash
printf 'VIRTUAL_ENV=%s\n'  "${VIRTUAL_ENV-<unset>}"
command -v python
python -V
```

Sau khi activation thành công, `command -v python` thường trả đường dẫn executable trong `.venv/bin`. Nhưng nếu trong shell tồn tại function/alias `python`, cần dùng thêm `type -a python` và gọi interpreter tuyệt đối để xác nhận.

### 6.2. Vì sao prompt có `(.venv)` không đủ chứng minh?

Prompt được thay đổi bởi script và theme. Người dùng có thể tự viết prompt hiển thị `(.venv)` dù không kích hoạt; hoặc activation được cấu hình **không thay prompt**, nhất là khi `VIRTUAL_ENV_DISABLE_PROMPT` được dùng theo hỗ trợ của venv.

Do đó, dấu `(.venv)` chỉ là gợi ý trực quan, **không thay** kiểm tra executable path và `sys.prefix`.

### 6.3. Trả shell về trạng thái trước khi kích hoạt

```bash
deactivate
```

Khi activation script tạo helper `deactivate`, helper thường khôi phục `PATH`, unset `VIRTUAL_ENV` và sửa prompt theo dữ liệu đã lưu. Nhưng điều đó **không đảo ngược** các thay đổi dependency đã cài bên trong venv, file đã ghi hoặc process con đã khởi chạy.

Nếu chỉ cần thoát một môi trường demo, bạn có thể khởi chạy **shell con riêng**, kích hoạt và sau đó `exit`; cách này hạn chế làm bẩn terminal chính.

### 6.4. Kích hoạt không di chuyển working directory

```bash
pwd
source .venv/bin/activate
pwd
```

Activation mặc định không có mục đích `cd` vào project root. Nếu một lệnh dùng relative path như `./config.toml`, nó vẫn phụ thuộc current directory thực sự, không phụ thuộc tên venv. IDE, CI và launchers có thể chọn directory khác.

## 7. Kích hoạt Python venv trong PowerShell và CMD trên Windows

Cùng một venv Python trên Windows có những activation scripts khác nhau cho từng shell, thường nằm trong `Scripts`.

| Shell | Cách gọi activation phổ biến | Cách đọc executable |
| --- | --- | --- |
| Bash/`sh` trên POSIX | `. .venv/bin/activate` | `command -v python` |
| PowerShell trên Windows | `.\.venv\Scripts\Activate.ps1` | `Get-Command python -All` |
| CMD trên Windows | `.venv\Scripts\activate.bat` | `where.exe python` |
| PowerShell khi muốn gọi trực tiếp | `& '.\.venv\Scripts\python.exe'` | Không cần activation |
| CMD khi muốn gọi trực tiếp | `".venv\Scripts\python.exe"` | Không cần activation |

### 7.1. PowerShell

```powershell
# Chạy từ project root trong phiên PowerShell được phép:
.\.venv\Scripts\Activate.ps1

$env:VIRTUAL_ENV
Get-Command python -All -ErrorAction SilentlyContinue
```

PowerShell chạy `Activate.ps1` theo cơ chế script của nó. Các thay đổi biến environment trong cùng process có thể tồn tại sau khi script kết thúc, và activation script thường cài helper để hủy kích hoạt.

**Lưu ý:** PowerShell có **Execution Policy** trên Windows. Một lỗi chạy `Activate.ps1` có thể liên quan chính sách thực thi script, không phải Python venv hỏng. Đừng tự tắt policy ở mức Machine hoặc thay chính sách tổ chức chỉ để chạy venv. Gọi trực tiếp `.\.venv\Scripts\python.exe` cho lệnh cần chạy là lựa chọn thường không cần chạy activation script.

### 7.2. CMD

```bat
rem Chạy trong CMD, tại project root:
.venv\Scripts\activate.bat

echo VIRTUAL_ENV=%VIRTUAL_ENV%
where.exe python
```

Cú pháp `%VIRTUAL_ENV%` chỉ dành cho CMD. Nếu CMD batch của bạn gọi một batch activation từ **bên trong batch khác** rồi muốn trở về dòng kế tiếp, `CALL` là cần thiết theo semantics CMD:

```bat
@echo off
call ".venv\Scripts\activate.bat"
python -V
```

Không phải lúc nào user gõ trực tiếp `activate.bat` ở prompt tương tác cũng cần `call`: điểm khác biệt là **batch gọi batch**.

### 7.3. Không dùng activation của Windows cho WSL

Bash trong WSL chạy môi trường Linux. Venv cho Python Windows (`Scripts\python.exe`) không tương đương venv cho Python Linux (`bin/python`), dù cả hai thấy cùng repository qua mount. Thực hành đáng tin là **tạo riêng environment theo OS/runtime** thay vì tái sử dụng thư mục binary venv giữa Windows, WSL và container.

### 7.4. Path có khoảng trắng cần quote đúng shell

Trong PowerShell:

```powershell
& 'C:\Work Projects\Demo\.venv\Scripts\python.exe' --version
```

Trong CMD:

```bat
"C:\Work Projects\Demo\.venv\Scripts\python.exe" --version
```

Các đường dẫn trên chỉ minh họa; executable thực tế phải tồn tại. Dấu `&` trong PowerShell là **call operator** cho string/path chứa khoảng trắng, không dùng cùng ngữ nghĩa với `&` nối command trong CMD.

## 8. Xác minh Python có thực sự đang dùng venv

Một cách kiểm tra mạnh hơn prompt là hỏi trực tiếp **interpreter đang chạy**:

```python
import sys

print("Executable:", sys.executable)
print("Prefix:", sys.prefix)
print("Base prefix:", sys.base_prefix)
print("Inside standard venv:", sys.prefix != sys.base_prefix)
```

Có thể chạy code trên qua file `diagnose.py` hoặc lệnh `-c` với quoting đúng shell. `sys.prefix != sys.base_prefix` là tín hiệu phổ biến để phân biệt môi trường ảo `venv` với base interpreter trong CPython, nhưng không đại diện đầy đủ cho mọi environment manager như Conda hoặc mọi custom Python distribution.

### 8.1. Chạy một dòng trên Bash

```bash
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

### 8.2. Chạy một dòng trên PowerShell

```powershell
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

Cú pháp nháy đơn ở đây có thể dùng trong cả Bash/PowerShell; **không suy** mọi câu lệnh có nested quotes đều portable giữa hai parser.

### 8.3. Những chứng cứ nên đối chiếu

1. `sys.executable` trỏ tới interpreter dự định?
2. `sys.prefix` nằm trong environment phù hợp?
3. `python -m pip --version` báo pip/module path thuộc đúng môi trường?
4. `python -c 'import package; ...'` có import được package cần thiết?
5. Tool chạy thật (IDE task, CI, cron) có dùng **cùng interpreter path** không?

Dấu `VIRTUAL_ENV` có thể bị set thủ công và prompt có thể giả; **interpreter thực và import path** mới là bằng chứng đáng tin hơn.

## 9. `pip` có thể thuộc Python khác với lệnh `python`

Một lỗi kinh điển:

```bash
pip install example-package
python app.py
```

Bạn có thể vô tình chạy `pip` từ một environment còn `python` từ environment khác. Tên trần `pip` được giải quyết qua PATH như executable; bản thân interpreter trong script `pip` còn có thể gắn với path cụ thể.

### 9.1. Chọn pip gắn với interpreter

```bash
python -m pip --version
python -m pip list
```

`python -m pip` chạy module `pip` bằng **chính interpreter đã chọn bởi lệnh `python`** (nếu pip có sẵn ở đó). Điều này tránh một lớp lệch phổ biến giữa executable `pip` và `python`, nhưng không tự bảo đảm tên `python` chọn đúng interpreter: vẫn phải kiểm tra PATH hoặc gọi Python bằng path.

### 9.2. Gọi pip của venv không cần activation

```bash
.venv/bin/python -m pip --version
```

Trên Windows PowerShell:

```powershell
& '.\.venv\Scripts\python.exe' -m pip --version
```

Nếu `pip` chưa cài trong venv, lệnh sẽ báo module missing. Tạo venv với option đặc biệt như `--without-pip` hoặc runtime phân phối khác có thể tạo environment chưa có pip.

### 9.3. Bằng chứng kiểm tra version của executable

Trong Bash:

```bash
type -a python pip
python -V
python -m pip --version
```

Trong PowerShell:

```powershell
Get-Command python,pip -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
python -V
python -m pip --version
```

Nếu hai phiên trả kết quả khác nhau, đừng vội cài lại toàn bộ Python. Hãy kiểm tra **process PATH, activation, version manager và executable đã được giải quyết**.

### 9.4. Không cài vào system Python để “chữa nhanh”

Trên một số Linux, Python hệ thống được distro quản lý và từ chối thao tác pip toàn cục theo chính sách **externally managed environment**. Dùng venv hoặc package manager phù hợp thường tốt hơn. Không dùng quyền root, flag ép ghi vào system packages hoặc xóa file của distro chỉ vì activation thất bại.

## 10. Package isolation khác dependency reproducibility

Có venv không đồng nghĩa cùng một yêu cầu dependency sẽ tạo ra đúng các phiên bản và artifact giống nhau trong mọi lần cài. Cần phân biệt:

- **Isolation:** Gói của dự án không xung đột với site-packages toàn cục theo cấu hình thông thường.
- **Version constraints:** Định nghĩa phiên bản được phép.
- **Locking:** Ghi cụ thể phiên bản và khi phù hợp hash/source/transitive dependencies.
- **Platform compatibility:** Binary wheels/native libraries có thể khác OS/architecture/Python ABI.
- **Supply-chain trust:** Package đến từ đâu, có được xác thực và review?
- **Rebuildability:** Có thể dựng lại bằng công cụ/version có quản lý?

Ví dụ thao tác có thể thay project environment khi chạy:

```bash
# Chỉ minh họa, chạy trong project test được phép:
python -m pip install -r requirements.txt
```

Lệnh này có **side effect cài đặt packages**, có thể truy cập mạng/registry và thực thi build hooks. Không dùng package file chưa tin cậy trên workstation có secret hoặc CI credential với quyền cao.

### 10.1. `pip freeze` không phải khóa dependency toàn diện

```bash
python -m pip freeze
```

Lệnh liệt kê nhiều package đã cài trong interpreter environment. Output có thể hữu ích để quan sát, nhưng không tự đảm bảo reproducibility trên OS khác, không thay một lockfile có hashes/metadata phù hợp, và có thể ghi ra cả package không phải direct dependency của dự án.

### 10.2. `pyproject.toml` là nguồn mô tả, không nhất thiết là môi trường đang chạy

Một repository có `pyproject.toml` nhưng shell vẫn dùng Python hệ thống nếu chưa chọn interpreter/venv đúng. File cấu hình và trạng thái process là hai lớp riêng: cần xác minh cả hai.

### 10.3. Khi nào nên tái tạo venv?

Khi venv chứa path nội bộ đã đổi (repository bị chuyển folder), Python base đã được nâng cấp hoặc binary environment không còn tương thích, đôi khi **xóa và tạo lại venv được quản lý** hiệu quả hơn “sửa PATH” của venv hiện hữu. Chỉ thực hiện trên venv đúng của dự án và sau khi biết dependency/lockfile đủ để dựng lại; không xóa directory tùy ý theo biến từ môi trường.

## 11. Conda: một environment manager rộng hơn Python venv

Conda có thể quản lý Python, gói thư viện native và những runtime dependencies khác trong một **named environment** hoặc environment theo prefix path. Nó không đơn thuần tạo thêm một thư mục `site-packages` cho interpreter đã có.

Ví dụ cú pháp phổ biến:

```bash
conda env list

# Chỉ dùng nếu project-env thực sự tồn tại và Conda đã cấu hình:
conda activate project-env
python -V
conda list
```

`conda env list`/`conda list` thông thường đọc danh sách môi trường/gói; `conda activate` thay đổi **trạng thái shell hiện tại** khi shell integration được cấu hình đúng.

### 11.1. Vì sao `conda activate` có thể yêu cầu `conda init`?

Một chương trình con không thể tự sửa environment của parent shell. Conda thường cài **shell hook/function** để thực hiện các thay đổi PATH và biến trong process shell đang mở. `conda init bash` hoặc `conda init powershell` có thể sửa startup profile để hook được nạp.

**Cẩn trọng:** `conda init` là thao tác có side effect lên cấu hình shell của user. Không tự chạy nó khi profile được tổ chức quản lý; đọc tài liệu và policy trước.

### 11.2. Gọi command trong environment mà không cần activate terminal

Trên bản Conda hỗ trợ:

```bash
conda run -n project-env python -V
```

`conda run` cung cấp cơ chế chạy một chương trình trong environment theo lựa chọn. Với CI, kiểm tra output, buffering và exit code của **đúng phiên bản Conda**; đừng coi đây là cú pháp chuẩn của mọi environment manager.

### 11.3. Conda và venv lồng nhau

Một venv có thể được tạo từ Python nằm trong Conda environment, nhưng như vậy có **hai lớp chọn runtime/dependency**. Nếu không có lý do kỹ thuật rõ, chọn một chiến lược quản lý Python cho dự án rồi ghi nó vào tài liệu. Khi cần lồng, đo interpreter path, `sys.prefix`, Conda prefix và thứ tự PATH tại đúng thời điểm.

### 11.4. `conda deactivate` không xóa environment

```bash
conda deactivate
```

Lệnh thường phục hồi trạng thái shell theo cơ chế Conda. Nó không uninstall packages và không tự dọn file được tạo trong project. `deactivate` của venv và `conda deactivate` không nhất thiết quản lý cùng một stack.

## 12. Node.js: local packages và Node runtime là hai lớp

Dự án Node thường dùng `node_modules` để giữ dependencies gần project và `package.json`/lockfile để mô tả cài đặt. Điều này **khác** việc lựa chọn Node interpreter version.

```text
web-app/
├── package.json
├── package-lock.json
├── src/
└── node_modules/
    ├── package-a/
    └── .bin/
        └── my-tool
```

### 12.1. Local binaries và `npm run`

Khi chạy npm scripts, npm thường thêm `node_modules/.bin` vào PATH của process chạy script. Một command local có thể được gọi bằng tên ngắn bên trong `scripts`, dù terminal tương tác không tìm thấy cùng tên.

```json
{
  "scripts": {
    "test": "my-test-tool"
  }
}
```

`my-test-tool` chỉ là ví dụ: tool phải được khai báo/cài đúng. Không suy rằng package `node_modules` của dự án bên cạnh sẽ được dùng.

### 12.2. `npm ci` và `npm install` không chỉ đọc

```bash
# Chỉ chạy trong project thử có lockfile phù hợp:
npm ci
```

`npm ci` thường phục vụ cài đặt bám lockfile trong CI và có thể **xóa/thay nội dung `node_modules`**; `npm install` cũng có thể thay dependency tree/lockfile. Cả hai có thể chạy lifecycle scripts của package và truy cập network/registry. Không chạy trên repository chưa tin cậy khi process có credential cao.

### 12.3. `npx`/`npm exec` có thể tải package

Tùy option và phiên bản, các công cụ này có thể chọn package local **hoặc tải package từ registry**. `npx tên-không-rõ` không nên được xem là thao tác “chỉ dùng phần mềm đã cài sẵn”. Pin version, xác minh nguồn và policy trước khi dùng trong automation.

### 12.4. Chọn Node runtime nào?

```bash
node --version
npm --version
node -p "process.execPath"
```

`process.execPath` phản ánh executable của Node process, còn `node --version` là runtime version. Hai lệnh không tự chứng minh mọi package trong `node_modules` tương thích hoặc lockfile đã được cài đúng.

## 13. Runtime version managers: `pyenv`, `nvm`, `asdf` và `mise`

Các version managers giúp chọn interpreter/runtime cho project, thường dựa trên file version và shell integration.

| Nhóm | Runtime hay được quản lý | Cơ chế thường gặp |
| --- | --- | --- |
| `pyenv` | Python | Shims và lựa chọn version ở shell/project |
| `nvm` trên Unix-like | Node | Shell functions đổi PATH cho runtime được chọn |
| nvm-windows | Node trên Windows | Implementation riêng, không đồng nhất Unix nvm |
| `asdf` / `mise` | Nhiều runtimes | Plugin/backend, shim hoặc activation |
| Java version manager | JDK | Chọn `JAVA_HOME` và PATH |

### 13.1. File version không tự kích hoạt manager

Những file thường gặp:

```text
.python-version
.nvmrc
.tool-versions
```

Các file đó không bắt buộc làm `python` hoặc `node` đổi version. Manager tương ứng phải được **cài, nạp hook hoặc gọi một command chọn phiên bản**. Cú pháp file và cách chọn phụ thuộc manager/version.

### 13.2. Shim path không phải interpreter cuối

Một lệnh `command -v python` có thể trả:

```text
/home/user/.pyenv/shims/python
```

Đây là một shim dùng để chọn interpreter thực theo configuration. Để biết chương trình nào chạy, kiểm tra cả version, `sys.executable` và manager state — không chỉ thấy tên `python` trên PATH.

### 13.3. Nhiều manager cùng điều chỉnh PATH

```text
project/.venv/bin : pyenv/shims : node-manager/bin : /usr/bin
```

Một activation mới có thể đưa folder lên đầu; startup hook có thể tiếp tục sửa PATH khi đổi directory. Nếu hai terminal cùng dự án chọn runtime khác, đo **thứ tự PATH thực tế và command lookup trong mỗi process** trước khi cài lại toolchain.

### 13.4. Tránh hardcode PATH để “đè” version manager

Việc thêm một thư mục Python/Node cố định vào đầu `~/.bashrc` hoặc Windows User PATH có thể làm project version file mất tác dụng. Trước khi sửa startup config, hãy biết manager nào sở hữu executable và khi nào hook của nó chạy.

## 14. Java và các toolchain khác: `JAVA_HOME`, PATH và wrappers

Java thường dùng `JAVA_HOME` để chỉ JDK mà ứng dụng/build tool nhận biết; PATH có thể chứa directory `bin` để chọn `java` hoặc `javac`. **Hai cấu hình có thể lệch nhau**.

Trong Bash:

```bash
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
command -v java
java -version
```

Trong PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java -All -ErrorAction SilentlyContinue
java -version
```

Nếu `JAVA_HOME` trỏ JDK A còn `java` trên PATH trỏ JDK B, các build steps khác nhau có thể sử dụng hai runtimes. Không kết luận từ `JAVA_HOME` rằng lệnh `java` đã chọn đúng executable.

### 14.1. Build-tool wrappers giảm lệ thuộc phiên bản cài toàn cục

Một repository có thể dùng Gradle Wrapper (`gradlew`/`gradlew.bat`), Maven Wrapper hoặc công cụ tương tự để chọn **phiên bản build tool**. Wrapper không tự bảo đảm JDK, plugins và toàn bộ dependency graph đã được khóa; còn cần phiên bản Java, checksums, repositories và configuration.

### 14.2. Wrapper script là code có thể thực thi

Chạy wrapper từ repository chưa tin cậy có thể thực thi shell code, download runtime/tool và truy cập network. Khi workspace có credential hoặc file nhạy cảm, phải review wrapper source, version và distribution policy trước khi chạy.

### 14.3. Thư viện native nằm ngoài venv Python

Một Python wheel hoặc Node native addon có thể cần OS shared libraries/headers. Venv/Python site-packages không bao bọc toàn bộ `LD_LIBRARY_PATH`, system libraries, C compiler hoặc driver. Nếu lỗi load shared library, điều tra cả **ABI, architecture, package manager và runtime image**, không chỉ `pip list`.

## 15. File `.env`, project environment và venv khác nhau

Một file `.env` thường lưu cặp tên/giá trị cấu hình để một tool hoặc ứng dụng đưa vào process environment. Nó **không tự tạo Python venv**, không tự chọn Node version và không nhất thiết có cú pháp tương đồng trong mọi framework.

```text
# Ví dụ .env không chứa secret:
APP_MODE=development
API_BASE_URL=http://localhost:8080
```

### 15.1. File `.env` không được shell tự đọc

Một số framework có dotenv loader, một số yêu cầu gọi API nạp biến, IDE có `envFile` và container orchestrator có định dạng riêng. Chỉ việc `cd` vào directory có `.env` **không có nghĩa shell đã nạp các giá trị**.

### 15.2. Đừng dùng `source` trên `.env` chưa kiểm chứng

```bash
# KHÔNG chạy với .env đến từ nguồn chưa tin cậy:
# source .env
```

`source` thực thi shell code, không phải parser dữ liệu thụ động. Một file chứa command substitution hoặc câu lệnh có side effect có thể chạy với quyền của user đang kích hoạt. Điều tương tự áp dụng cho `Invoke-Expression` trong PowerShell.

### 15.3. Environment và file config có thứ tự ưu tiên do ứng dụng định nghĩa

Một app có thể ưu tiên CLI flags hơn environment, hoặc .env thấp hơn process env, hoặc có config file riêng. **Không có một precedence thống nhất cho mọi framework**. Xem tài liệu công cụ và kiểm tra trong process thật.

### 15.4. Không commit secret qua file `.env`

Một convention thường gặp:

```text
.env.example     # Mẫu tên biến + placeholder không nhạy cảm
.env             # File local, không commit nếu chứa secret
```

`.gitignore` chỉ tránh thêm một số file trong tương lai; nếu credential đã bị commit, nó vẫn có thể tồn tại trong Git history/CI artifacts. Với dữ liệu nhạy cảm, dùng secret manager, CI secret injection và quyền file tối thiểu. Không in `env` toàn bộ vào log chẩn đoán.

## 16. `direnv` và activation tự động khi đổi directory

Những công cụ như `direnv` có thể tích hợp với shell để khi bạn vào một folder dự án, shell set/unset các biến từ configuration tương ứng.

### 16.1. Auto-activation cũng cần hook trong shell

Một executable con không tự thay PATH của parent. Do đó, công cụ thường cài hook/function trong shell hiện tại để áp các thay đổi. Sự tồn tại của file `.envrc` **không bảo đảm hook hoạt động**.

### 16.2. `.envrc` có thể chứa code

Trong hệ như direnv, file `.envrc` có thể thực thi logic shell. Vì vậy:

- Chỉ chấp thuận script trong repository đã review.
- Không tự động `allow` cho tất cả folders được clone.
- Kiểm tra thư mục nào được thêm vào PATH.
- Không truyền secret có quyền cao vào workflow của code chưa tin cậy.
- Kiểm tra shell state sau khi rời project hoặc đổi sang directory khác.

### 16.3. Không nhầm auto-activation với sandbox

Auto-activation giúp tiện chuyển dự án, nhưng không giới hạn OS permissions, network, package lifecycle scripts hay executable độc hại. Nếu project thêm một directory writable bởi user khác lên đầu PATH, tool được chọn có thể không phải executable mà bạn kỳ vọng.

## 17. Activation “biến mất” khi chạy script trong child shell

Một lỗi dễ gây nhầm:

```bash
# setup.sh có dòng: source .venv/bin/activate
bash setup.sh

# Parent có thể vẫn chưa được activate:
command -v python
```

`bash setup.sh` chạy script trong **Bash process con**. Khi child kết thúc, các thay đổi PATH ở child không chảy ngược về shell cha.

### 17.1. Nếu chủ đích là sửa shell hiện tại

```bash
# Chỉ source file đáng tin: nó chạy cùng quyền và shell state.
source ./setup.sh
```

`source` cũng cho script khả năng `cd`, thay biến, alias/function, trap, option shell và thực thi bất kỳ command nào. Chỉ dùng trên script bạn sở hữu/đã review, không source file từ PR chưa tin cậy.

### 17.2. Nếu mục tiêu là thực thi một lệnh, đừng ép parent phải activate

```bash
.venv/bin/python -m pytest
```

Nếu gói `pytest` đã được cài ở venv, đây là cách gọi trực tiếp, dễ kiểm chứng trong CI. Lệnh là execution thật của test suite và có thể có side effects từ test; chỉ chạy trong môi trường phù hợp. Không cần sửa PATH của terminal cha.

### 17.3. Chạy activation trong subshell để tránh giữ trạng thái

```bash
(
  source .venv/bin/activate
  python -V
  python -m pip --version
)
```

Bash subshell giữ thay đổi activation trong phạm vi block; parent không tự được activate. Lệnh không thay Python packages trong ví dụ, nhưng bất kỳ command ghi file bên trong subshell **vẫn có side effect lên filesystem**.

### 17.4. Dấu `.` trong Bash và PowerShell không phải cùng cú pháp

Bash dùng:

```bash
. .venv/bin/activate
```

PowerShell có **dot sourcing** khi dấu chấm và đường dẫn được tách bởi khoảng trắng, nhưng cách phổ biến để chạy venv trên Windows là trực tiếp gọi `.\.venv\Scripts\Activate.ps1`. Hai shell có parser, script type và profile khác nhau. Đừng copy cú pháp Bash thành PowerShell theo suy đoán.

## 18. Vòng đời activation: enter, use, leave, re-enter

Một quy trình ổn định cho môi trường cục bộ:

1. Chọn đúng project root và interpreter version.
2. Tạo venv/environment nếu chưa có theo công cụ được hỗ trợ.
3. Kiểm tra package declarations/lockfiles.
4. Kích hoạt trong **shell hiện tại** hoặc chọn absolute interpreter path.
5. Xác minh executable path, version và package manager association.
6. Chạy công việc với quyền/credential phù hợp.
7. Đọc exit status/stderr, không chỉ nhìn prompt.
8. Khi xong, `deactivate` hoặc thoát shell con.
9. Đổi sang dự án khác thì **xác minh lại** PATH, active version manager và cwd.
10. Khi environment hỏng, dựng lại từ dependency spec đáng tin thay vì patch mù quáng.

### 18.1. Activation có thể lồng nhau

Một user có thể activate Conda rồi venv, hoặc activate venv A rồi venv B. Cách restore và stack behavior **phụ thuộc từng activation implementation**. Không có hợp đồng POSIX chung rằng `deactivate` một lần luôn trả về hệ thống nguyên trạng.

### 18.2. Startup file có thể ghi đè activation

Một shell profile có thể đặt `PATH`, tự chọn pyenv version hoặc chạy Conda hook. Nếu trong shell con mới bạn thấy Python khác, kiểm tra **startup file, thời điểm tạo process và thứ tự hook**. Đừng sửa global PATH trước khi xác định lớp nào đã thay đổi.

### 18.3. Một lệnh vẫn chạy sau khi deactivate có thể là bình thường

Nếu lệnh dùng absolute interpreter path, nó vẫn chạy khi không activate. Nếu package cài trong system Python, tên tool cũng có thể còn trên PATH. `deactivate` không xóa Python, không xóa dependencies và không ngăn toàn bộ access tới directory `.venv`.

## 19. Shell có thể cache vị trí command và che kết quả PATH mới

Trong Bash, shell có thể ghi nhớ đường dẫn một số external commands đã tìm trước đó. Việc thay PATH thường có cơ chế invalidation theo implementation, nhưng trong tình huống nhiều manager/hook, **không nên chỉ dựa vào cache chưa được kiểm chứng**.

### 19.1. Các lệnh quan sát trong Bash

```bash
type -a python
command -v python
hash
```

`hash` là shell builtin trên Bash và một số shell khác, nhưng option/semantics không hoàn toàn portable. Nếu nghi lookup bị cache khi thử môi trường test:

```bash
hash -r
```

`hash -r` xóa các đường dẫn đã hash trong shell hỗ trợ nó. Đây **không phải** thao tác reset venv, gỡ package hay cập nhật shell khác. Không lặp lại như “mẹo chữa mọi lỗi PATH”; trước hết kiểm tra alias/function và giá trị PATH thực.

### 19.2. Alias/function có thể thắng executable trên PATH

```bash
type -a python
```

Nếu kết quả gồm một alias/function tên `python`, có thể bạn đang chạy logic custom chứ không phải executable `.venv/bin/python`. Trong PowerShell, `Get-Command python -All` cũng giúp xem các command types.

Khi viết automation quan trọng, **gọi đúng interpreter bằng absolute/known project path** thường đáng tin hơn việc phụ thuộc alias/function theo profile.

### 19.3. `PATHEXT` và Windows App Execution Aliases

Trong CMD, `PATHEXT` ảnh hưởng cách tên không đuôi được mở rộng thành `.EXE`, `.CMD`...; trên Windows, App Execution Aliases/shims có thể khiến `python` tìm trúng launcher/stub thay vì Python bạn muốn.

Trong PowerShell Windows:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
```

Hai lệnh không hoàn toàn đồng nhất: `where.exe` là công cụ Windows tìm file, không liệt kê đầy đủ alias/function/cmdlet PowerShell.

## 20. Shebang và direct executable có thể bỏ qua activation theo cách khác

Một shell script trên Unix có thể mở đầu:

```sh
#!/usr/bin/env python3
```

Khi OS và launcher hỗ trợ cách chạy đó, `/usr/bin/env` tìm `python3` dựa trên PATH của **process chạy script**. Nếu venv đã được activation và `.venv/bin` đứng đầu PATH, script có thể chọn Python trong venv.

Ngược lại, shebang cố định:

```sh
#!/usr/bin/python3
```

chỉ đường tới một interpreter path cụ thể, **không tự chuyển** sang venv khi bạn đổi PATH. Path đó có thể không tồn tại trên mọi host.

### 20.1. Console scripts của Python có thể có shebang gắn interpreter

Khi cài một Python package cung cấp CLI entry point, script wrapper thường được tạo với interpreter path của environment cài đặt. Do đó, một executable `pytest` có thể vẫn gọi Python khác với tên trần `python` nếu PATH chứa wrapper cũ.

Cách phân biệt:

```bash
command -v pytest
python -m pytest --version
```

`python -m pytest` dùng module của Python đã được chọn, nếu module đó tồn tại. Nó không có nghĩa mọi công cụ CLI đều hỗ trợ gọi `python -m ...`; phải xem package cụ thể.

### 20.2. Venv có thể không portable khi copy directory

Một venv chứa shebang, cấu hình và symlink/launcher gắn với interpreter path hoặc OS. Copy nguyên `.venv` từ Linux sang Windows, từ một absolute path sang path khác hoặc giữa architectures có thể thất bại. Cách đáng tin hơn là **dựng lại environment** từ specification trên môi trường đích.

### 20.3. Script executable bit không thay interpreter selection

Trên Unix, script muốn chạy dạng `./tool.sh` thường cần permission execute và shebang phù hợp. Chạy `bash tool.sh` có semantics khác (chỉ định interpreter Bash), và quyền đọc file vẫn cần. Không đổi `chmod 777` chỉ để executable được chạy: phải kiểm tra interpreter, shebang, mount `noexec` và quyền file/directory.

## 21. IDE, integrated terminal, debugger và notebook không nhất thiết dùng cùng runtime

Một IDE có thể có **nhiều runtime selectors**:

- Interpreter mà IDE chọn cho code completion/linting.
- Interpreter của terminal tích hợp.
- Interpreter của debug configuration.
- Interpreter của test runner/task configuration.
- Jupyter kernel thực sự chạy notebook.
- Python interpreter trong remote environment/container.
- Runtime dùng bởi extension/plugin riêng.

### 21.1. Chọn interpreter trong IDE không luôn activate terminal

Một IDE có thể biết `.venv/bin/python` cho language server nhưng task debug vẫn chạy command `python` từ PATH, hoặc ngược lại. Không dùng màu thanh trạng thái IDE để khẳng định mọi component đang dùng cùng interpreter.

### 21.2. Jupyter kernel là process riêng

Một notebook có thể hiển thị tên kernel `Python 3`, nhưng kernel thật được khởi chạy với executable/argv nằm trong kernel specification hoặc cơ chế runtime. Bên trong notebook, xác minh:

```python
import sys
print(sys.executable)
print(sys.prefix)
```

Nếu user cài package từ terminal vào một venv còn notebook kernel chạy Python khác, `import` có thể fail dù `pip install` đã “success”.

### 21.3. Integrated terminal có thể kế thừa môi trường cũ từ IDE

Nếu IDE mở trước khi PATH/User Environment thay đổi, tab terminal mới có thể nhận environment từ parent IDE vẫn còn chạy. Cũng có thể terminal profile của IDE thiết lập `PATH` riêng.

Quy trình: xác minh **IDE parent**, terminal shell, interpreter path, task configuration rồi relaunch parent theo quy trình cho phép. Không sửa Machine PATH liên tục chỉ vì terminal tích hợp chưa nhận giá trị.

### 21.4. Remote development là một runtime khác

Nếu IDE đang kết nối SSH host, WSL, dev container hoặc remote kernel, executable có thể nằm trên remote filesystem. Một path local như `C:\Projects\App\.venv\Scripts\python.exe` **không phải** interpreter path hợp lệ trong Linux container, dù IDE hiển thị cùng project.

## 22. CI: chọn môi trường theo job, không theo profile của developer

Một job CI thường có shell non-interactive, user/service account, filesystem, PATH và secrets khác terminal cá nhân. Quy trình đáng tin không được ngầm đòi người vận hành đã chạy `source .venv/bin/activate` trong một tab khác.

### 22.1. Mẫu Bash dùng interpreter venv trực tiếp

```bash
#!/usr/bin/env bash
set -euo pipefail

# Giả sử job đã cấp Python phù hợp và checkout project.
python3 -m venv .venv

# Chỉ chạy khi repo và dependency specification đáng tin.
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest
```

Đây là **mẫu có side effect**: tạo venv, cài packages và chạy tests. `set -euo pipefail` là tùy chọn Bash, không áp dụng nguyên văn cho POSIX `sh` hay PowerShell. Mẫu cũng giả định `pytest` có trong dependencies và CI runner có network/cache cần thiết.

### 22.2. Mẫu PowerShell tương ứng trên Windows

```powershell
# Minh họa job đã cài Python và có project source đáng tin.
py -m venv .venv

$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python -m pytest
exit $LASTEXITCODE
```

Trên CI thực, cần kiểm tra file `$python` tồn tại, xử lý lỗi `py -m venv` trước khi dùng và bảo đảm `$LASTEXITCODE` được đọc ngay sau native executable. Đây là mẫu giảng dạy, không phải workflow được bảo đảm cho mọi runner/version.

### 22.3. Cache là tối ưu, không phải nguồn chân lý

Cache pip/npm/Conda có thể giảm thời gian tải, nhưng một cache sai hoặc hỏng không nên thay vai trò lockfile/constraints. Bảo mật cache keys, scope giữa untrusted PR và protected branch, và policy cho artifact thực thi là điều quan trọng khi job có credential.

### 22.4. Không in toàn bộ environment vào log

`env`, `printenv` hoặc `Get-ChildItem Env:` không đối số có thể đưa token/secret vào log. Chỉ quan sát biến không nhạy cảm như PATH đã mask hoặc interpreter path; không in `API_TOKEN` chỉ để chứng minh package manager đã thấy biến.

## 23. Container: runtime environment và activation là hai tầng khác nhau

Container image có thể cung cấp OS packages, runtime và dependencies, nhưng process trong container vẫn có `PATH`, working directory, user và environment variables của riêng nó.

### 23.1. Chọn interpreter venv trong container không cần interactive activation

Một Dockerfile minh họa:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN python -m pip install -r requirements.txt

COPY . .
CMD ["python", "-m", "myapp"]
```

Đây là **minh họa**, không phải production Dockerfile an toàn đầy đủ. Nó cần base image/package source được xác minh; lệnh `COPY . .` còn phải loại trừ `.env`/secrets bằng build context rules, và nên dùng non-root runtime theo yêu cầu hệ thống.

`ENV PATH=...` trong image đưa interpreter venv lên PATH cho process con khi container khởi chạy; **không có terminal interactive nào phải `source activate`**. Việc chỉnh PATH ở Dockerfile khác với activation trong một Bash tab.

### 23.2. Bind mount có thể che thư mục dependency trong image

Một container đã cài packages trong `/app/node_modules` nhưng runtime mount project host vào `/app` có thể che mất directory được build trước đó. Đây là **filesystem/mount behavior**, không phải chỉ PATH. Kiểm tra volume/bind mount và nơi dependency thực sự tồn tại.

### 23.3. UID/GID và file ownership không phải vấn đề activation

Nếu container không ghi được cache, temp hoặc directory môi trường, hãy kiểm tra process identity, mount permissions và writable filesystem. `conda activate` hay `source .venv/bin/activate` không cấp thêm quyền OS.

### 23.4. Image tags có thể không bất biến

Một tag dễ thay đổi như `latest` không bảo đảm lần build sau dùng cùng binaries. Khi cần reproducibility hoặc supply-chain assurances, pin image digest/runtime version, dependency locks và xác thực artifact theo policy.

## 24. Bảo mật: activation và dependency installation đều có thể chạy mã

Một môi trường riêng giúp quản lý dependency nhưng **không làm package hoặc activation script trở nên an toàn mặc định**.

### 24.1. Nguồn code thực thi có thể gồm

- `source .venv/bin/activate` chạy code shell trong process hiện tại.
- `source .env` có thể chạy shell expressions nếu file không chỉ chứa dữ liệu.
- `direnv allow` cho phép áp dụng logic của `.envrc` theo cơ chế direnv.
- `npm install` và một số package managers có thể chạy lifecycle scripts.
- `pip install` từ source distribution có thể chạy build backend/hook.
- `conda activate` có thể chạy activation scripts liên quan packages.
- Build wrappers trong repository có thể download/execute toolchain.
- Test runners và IDE tasks cũng thực thi code của project.

Với repository do bên khác cung cấp, không chạy activation/install với **production credentials hoặc quyền cao** nếu chưa kiểm tra nguồn và policy.

### 24.2. PATH hijacking

Một project đưa `./bin`, `node_modules/.bin` hoặc manager shims lên đầu PATH. Nếu thư mục ấy writable bởi user không tin cậy, lệnh `python`, `git` hoặc `curl` có thể chọn executable giả.

Cần kiểm tra ownership/quyền ghi của các PATH entries quan trọng, dùng absolute tool path cho bước nhạy cảm, khóa nguồn dependency và chạy untrusted build trong runner hạn chế quyền/network.

### 24.3. Môi trường ảo không cấp quyền OS

`venv` không thay UID/GID/Windows access token. Nếu job không đọc được config hoặc không ghi được cache, điều tra ACL/mount/permission và service account, không chữa bằng `sudo pip install` hoặc `chmod -R 777`.

### 24.4. Đừng in toàn bộ environment khi debug

`env`, `printenv`, `set` hay `Get-ChildItem Env:` không đối số có thể công bố token, password và đường dẫn nội bộ. Chỉ xem những tên biến được phép, không bật `set -x` khi command có secret. Môi trường ảo không chặn mã độc trong dependency truy cập file mà user process được phép đọc.

## 25. Playbook: lệnh đang chọn sai công cụ hay thiếu package?

Bắt đầu bằng **bằng chứng ở chính process thất bại**.

### 25.1. Python: pip báo cài xong nhưng import lỗi

Trong Bash:

```bash
pwd
type -a python pip
python -V
python -m pip --version
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

Nếu `pip` và `python -m pip` khác interpreter, nghi package-manager mismatch. Nếu `sys.executable` không nằm trong venv, nghi PATH/activation. Nếu interpreter đúng nhưng import fail, kiểm tra tên package/import, version, ABI và dependency gốc trước khi cài lại.

### 25.2. PowerShell: trỏ nhầm Python trên Windows

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
Get-Command py -All -ErrorAction SilentlyContinue
```

App Execution Alias, shims và PATH order có thể khiến `python` chọn executable khác. Đừng đổi Machine PATH toàn hệ khi chưa xác định lệnh được giải quyết thế nào.

### 25.3. Conda activate không hoạt động

Kiểm tra đúng shell, hook/function đã được nạp chưa, configuration có quản lý tập trung không. Nếu chỉ cần one-shot command, `conda run -n tên-env command` có thể phù hợp hơn việc chạy `conda init` sửa profile.

### 25.4. CLI local Node chỉ chạy trong `npm run`

Có thể npm scripts tự thêm `node_modules/.bin` vào PATH của child. Dùng `npm run` hoặc cơ chế được manager hỗ trợ thay vì cài tool global để lách.

### 25.5. Một bảng định tuyến lỗi

| Triệu chứng | Nơi kiểm tra trước |
| --- | --- |
| `python: command not found` | Interpreter installation, PATH, activation |
| `ModuleNotFoundError` | Interpreter và import path, dependency list |
| `No module named pip` | Interpreter có pip hay được tạo `--without-pip`? |
| `externally-managed-environment` | System Python theo policy của distro |
| `Activate.ps1 cannot be loaded` | Execution Policy/trust trên PowerShell Windows |
| `conda activate` không thay PATH | Shell integration và profile |
| `node -v` khác `.nvmrc` | Runtime manager chưa chọn version |
| IDE import được, terminal không | IDE interpreter vs terminal interpreter |
| Notebook import fail, shell có gói | Kernel interpreter khác |
| Lệnh tên trần chọn CLI cũ | PATH, alias/function/shim/hash table |
| CI thiếu package | Fresh install, lockfile, runner env |
| Container báo sai thư viện | Image, bind mount, OS libraries, architecture |
| `Permission denied` | Identity, ACL, volume/writable directory |
| Command chạy được nhưng stdout kỳ lạ | Shell quoting, encoding, pipeline, profile |

### 25.6. So sánh đúng hai runtime

Ghi lại shell/version, process PATH, cwd, executable path, runtime version, package manager association, toolchain manager và dependency source **trong cả hai môi trường**. Không sửa PATH hay cài thêm packages trước khi có giả thuyết kiểm chứng được.

## 26. Hàm Bash đọc thông tin Python environment

Helper chủ yếu quan sát, không sửa project hay kích hoạt môi trường:

```bash
check_python_env() {
  printf 'PWD: %s\n' "$PWD"
  printf 'VIRTUAL_ENV: %s\n' "${VIRTUAL_ENV-<unset>}"

  if command -v python >/dev/null 2>&1; then
    printf 'python: %s\n' "$(command -v python)"
    python -V
    python -c 'import sys; print("exe:", sys.executable); print("prefix:", sys.prefix); print("base:", sys.base_prefix)'
    python -m pip --version
  else
    printf 'python not found in this shell\n' >&2
    return 127
  fi
}

check_python_env
```

Lệnh `python -V`/`python -c` **thực thi interpreter** được PATH chọn; nếu PATH chưa đáng tin, cần kiểm tra nguồn executable trước. `python -m pip` có thể báo lỗi khi Python không có pip; đây không phải bằng chứng activation sai.

### 26.1. Thử activation chỉ trong Bash subshell

```bash
(
  source .venv/bin/activate
  check_python_env
)
```

Chỉ chạy với venv thuộc project đáng tin. Khi subshell thoát, PATH/`VIRTUAL_ENV` của parent thường không đổi; các thao tác ghi file bên trong nếu có vẫn tồn tại.

### 26.2. Không dùng một helper để suy runtime khác

Output của helper trong tab terminal không chứng minh VS Code debug task, CI runner hoặc Jupyter kernel dùng cùng Python. Hãy đo trực tiếp **ở nơi chương trình thực sự chạy**.

## 27. Hợp đồng môi trường dự án (project environment contract)

Một dự án tốt không chỉ nói “chạy trên máy tôi được”. Nó có **hợp đồng setup và chạy** có thể giao cho đồng nghiệp hoặc CI.

### 27.1. Những trường cần ghi rõ

| Thành phần | Ví dụ mô tả | Câu hỏi kiểm chứng |
| --- | --- | --- |
| OS/platform | Linux hoặc Windows, architecture cụ thể | Binary và path có phù hợp? |
| Shell | Bash 5.x, PowerShell 7 hoặc CMD | Parser/quoting nào được dùng? |
| Runtime | Python 3.x / Node version được pin | Interpreter path/version thực là gì? |
| Manager | venv/Conda/nvm/mise/pyenv | Ai được quyền chọn version? |
| Dependencies | Lockfile/constraints và package source | Có thể dựng từ clean checkout? |
| Working directory | Project root hoặc path được khai báo | Relative paths được giải quyết thế nào? |
| Variables | Tên, kiểu, required/default, precedence | Values đến từ đâu; có secret không? |
| Executables | CLI được gọi trực tiếp hay qua wrapper | PATH có chọn nhầm shim/global không? |
| I/O | Encoding, input/output paths | Có ghi đè và log lộ dữ liệu không? |
| Exit contract | 0 là thành công; nonzero phân loại lỗi | CI có nhận đúng status? |
| Security | User, network, registry, secret injection | Quyền tối thiểu đã đủ? |
| Cleanup/cache | Venv có tái tạo được? artifacts ở đâu? | Không xóa nhầm dữ liệu khi reset? |

### 27.2. Một README setup giả định

```text
Project: example-api
Platforms: Linux and Windows (tested separately)
Python: chosen compatible version according to project config
Environment: .venv per workspace
Dependency source: locked requirements + approved package index
Run:
  Linux:   .venv/bin/python -m myapp
  Windows: .venv\Scripts\python.exe -m myapp
Configuration:
  APP_ENV required; secrets supplied by runner, never committed
Validation:
  runtime Python executable/version and import check
```

Đây là **hợp đồng minh họa**, không phải đề nghị bỏ qua version pinning bằng một chuỗi “Python mới nhất”. Trong dự án thật, ghi chính xác các phiên bản/toolchain đã được test và cách xác minh package integrity.

### 27.3. Quy tắc “rebuild, don't transplant”

Khi chuyển repository sang máy khác, nên đem theo source code, version declarations, lockfiles và setup instructions; **không copy nguyên venv chứa binaries từ hệ khác** rồi hy vọng mọi shebang/path/ABI giữ nguyên.

Đối với Node, `node_modules` cũng có thể chứa native addon đặc thù OS/architecture. Khi gặp lỗi, dựng lại dependency tree trong runtime mục tiêu theo lockfile, không ép xóa cache/toolchain toàn cục.

### 27.4. Không phụ thuộc vào activation tương tác khi tự động hóa

Một script CI đáng tin nên **chọn interpreter bằng path hoặc tool action rõ ràng**, không yêu cầu người dùng gõ `source` trên một terminal khác trước. Dù vậy, một workflow có chủ đích dùng `conda activate` với shell hook được pin cũng có thể đúng: quan trọng là nó chạy **trong đúng shell process** và được kiểm chứng.

## 28. Năm tình huống thực tế và hướng giải

### 28.1. “Tôi đã cài package, nhưng Python báo thiếu”

**Quan sát:** `pip install` báo successful, `python -c 'import...'` vẫn thất bại.

**Giả thuyết:** `pip` là wrapper của Python A, còn `python` trên PATH là Python B hoặc project có nhiều venv.

**Điều tra:** `type -a python pip`, `python -m pip --version`, `sys.executable`, `sys.prefix`. Không cần cài lại global Python trước khi hiểu lệch ở đâu.

**Sửa:** Dùng đúng interpreter từ venv và `-m pip`; kiểm tra package import từ interpreter của application/job thật.

### 28.2. “PowerShell báo Activate.ps1 bị chặn”

**Quan sát:** `.\.venv\Scripts\Activate.ps1` không chạy, nhưng `.\.venv\Scripts\python.exe` tồn tại.

**Giả thuyết:** Execution Policy hoặc policy tổ chức chặn chạy activation script.

**Sửa ít tác động:** Gọi trực tiếp Python trong venv bằng `& '.\.venv\Scripts\python.exe'`; khi cần thay Execution Policy, thực hiện qua quy trình được ủy quyền, không tắt bảo vệ ở mức Machine.

### 28.3. “Notebook khác với terminal dù cùng project”

**Quan sát:** Terminal có `pandas`, notebook kernel báo `ModuleNotFoundError`.

**Giả thuyết:** Kernel chạy Python khác venv của terminal.

**Điều tra:** In `sys.executable` trong notebook, so với `sys.executable` từ Python terminal. Kiểm tra kernel configuration/registration.

**Sửa:** Chọn/đăng ký kernel thuộc environment dự án theo cơ chế Jupyter/IDE phù hợp; tránh cài thêm package vào một interpreter không được notebook sử dụng.

### 28.4. “npm script tìm thấy tool nhưng CMD không”

**Quan sát:** `npm run test` gọi được local CLI; gõ tên CLI trực tiếp ở CMD báo “not recognized”.

**Giả thuyết:** npm chỉ thêm `node_modules/.bin` vào PATH của script child.

**Sửa:** Chạy qua npm script/manager theo project contract. Không mặc định cần `npm install -g`.

### 28.5. “CI chạy sai Python sau khi cache được restore”

**Quan sát:** Job restore venv từ lần build trước rồi crash trên runtime mới.

**Giả thuyết:** Venv chứa binary/shebang/path gắn interpreter/OS/Python ABI cũ, cache key thiếu các yếu tố quyết định.

**Sửa:** Dựng lại venv trên runner tương thích từ dependency spec; thiết kế cache keys cho runtime/platform/lockfile và không coi thư mục venv đã cache là source of truth.

## 29. Bài thực hành có đáp án

**Nguyên tắc:** Nhiều bài là phép **dự đoán và giải thích**, không buộc chạy install/build. Với lệnh có thể tạo file, tải package hoặc thực thi project code, chỉ làm trong môi trường thử đáng tin và được phép.

### Bài A — Python venv có phải máy ảo?

**Đáp án:** Không. Venv quản lý interpreter entry points và Python packages, không tạo kernel riêng hay tự hạn chế OS permissions.

### Bài B — Kích hoạt thay đổi điều gì?

```bash
source .venv/bin/activate
```

**Đáp án:** Script được chạy trong shell hiện tại, thường thay PATH/`VIRTUAL_ENV`/prompt; nó không tự cài dependency hoặc cập nhật mọi terminal khác.

### Bài C — Vì sao chạy `bash activate` thường không có tác dụng?

**Đáp án:** `bash` tạo shell process con; thay đổi của child không quay về parent. Muốn activation trong current Bash, dùng `source` hoặc `.` với script đáng tin.

### Bài D — Truy vấn venv không cần activation?

```bash
.venv/bin/python -V
```

**Đáp án:** Có thể gọi interpreter bằng path trực tiếp và vẫn dùng environment đó, miễn executable tồn tại và compatible.

### Bài E — Windows venv có thư mục `bin` như Linux không?

**Đáp án:** Thông thường không; Windows dùng `.venv\Scripts\python.exe`, còn POSIX dùng `.venv/bin/python`.

### Bài F — PowerShell không nhận cú pháp `source`

**Đáp án:** `source` là Bash-like; PowerShell dùng `.\.venv\Scripts\Activate.ps1` hoặc gọi Python bằng `& '<path>'`. Hai parser không đồng nhất.

### Bài G — CMD batch gọi batch activation

```bat
@echo off
call ".venv\Scripts\activate.bat"
python -V
```

**Đáp án:** `CALL` giúp batch cha tiếp tục sau khi batch activation hoàn tất; gọi batch khác không `CALL` có control flow khác.

### Bài H — Prompt có `(.venv)` chứng minh interpreter đúng?

**Đáp án:** Không. Prompt có thể tùy biến; cần xem executable path, `sys.prefix` và package manager association.

### Bài I — `VIRTUAL_ENV` không rỗng, nhưng Python vẫn là system?

**Đáp án:** Có thể `VIRTUAL_ENV` bị set thủ công hoặc PATH/alias/function bị override. Kiểm tra `sys.executable` trong Python đang chạy.

### Bài J — `pip` và `python -m pip` khác nơi

**Đáp án:** Lệnh tên trần `pip` có thể chọn wrapper thuộc runtime khác. Dùng `python -m pip` của interpreter đích và xem path/version thực.

### Bài K — `python -m pip` có chắc cài đúng dự án?

**Đáp án:** Nó gắn pip với Python được chọn, nhưng Python ấy vẫn có thể không phải interpreter của dự án. Cần chọn path/manager trước.

### Bài L — `sys.prefix != sys.base_prefix` có nghĩa gì?

**Đáp án:** Thường là dấu hiệu CPython đang chạy trong môi trường venv kiểu chuẩn; không áp dụng như detector tổng quát cho mọi manager.

### Bài M — Venv đã activate thì file `requirements.txt` tự cài?

**Đáp án:** Không. Activation không install; phải chạy package installer trong môi trường phù hợp theo dependency spec đáng tin.

### Bài N — `pip freeze` là lockfile đầy đủ cho mọi OS?

**Đáp án:** Không; nó phản ánh phần lớn package đã cài và chưa bảo đảm hashes, platform/native compatibility hoặc dependency solver reproducibility.

### Bài O — Conda activation không đổi PATH vì sao?

**Đáp án:** Shell hook/function có thể chưa được nạp. `conda init` sửa startup profile, còn `conda run` có thể dùng cho command đơn khi được hỗ trợ.

### Bài P — Conda environment có giống venv hoàn toàn?

**Đáp án:** Không. Conda có thể quản lý cả runtime và native packages; venv chủ yếu quản lý Python interpreter context và Python packages.

### Bài Q — `conda deactivate` có xóa packages không?

**Đáp án:** Không. Lệnh thường bỏ activation trong shell, không gỡ environment hoặc các file project.

### Bài R — `node_modules/.bin` từ đâu?

**Đáp án:** Đây thường là nơi cung cấp executables của packages cục bộ. `npm run` đưa đường dẫn này vào PATH của scripts do nó chạy.

### Bài S — `npm ci` là lệnh đọc-only?

**Đáp án:** Không. Nó có thể thay/xóa thư mục `node_modules` và thực thi scripts trong dependency installation; chỉ chạy trên project đáng tin.

### Bài T — `npx` có chắc chỉ chạy tool local?

**Đáp án:** Không. Tùy option/version, nó có thể tìm hoặc tải package từ registry. Cần kiểm tra version, source và policy.

### Bài U — `.nvmrc` có tự đổi Node runtime?

**Đáp án:** Không bắt buộc. Version manager phải được cài/hook/chạy theo hợp đồng của manager.

### Bài V — `command -v python` trỏ pyenv shim?

**Đáp án:** Shim là executable trung gian. Kiểm tra `sys.executable`, Python version và manager configuration để biết interpreter thực.

### Bài W — `JAVA_HOME` đúng thì `java` trên PATH luôn đúng?

**Đáp án:** Không. PATH có thể ưu tiên JDK khác; cần kiểm tra cả `JAVA_HOME` và command lookup/version.

### Bài X — `.env` có phải môi trường ảo?

**Đáp án:** Không. File `.env` thường là cấu hình key/value; Python venv là interpreter/dependency environment. Loader và precedence của `.env` phụ thuộc framework.

### Bài Y — Có nên `source .env` của một PR chưa review?

**Đáp án:** Không. `source` có thể thực thi shell code với quyền của process hiện tại, kể cả command substitutions.

### Bài Z — `direnv allow` có nên tự động chạy cho mọi repo?

**Đáp án:** Không. `.envrc` có thể chứa code; cần review và chỉ cho phép nơi đáng tin.

### Bài AA — Notebook có package khác terminal?

**Đáp án:** Kernel notebook là process riêng và có thể dùng Python khác. Kiểm tra `sys.executable` **bên trong kernel**.

### Bài AB — `#!/usr/bin/env python3` chọn interpreter nào?

**Đáp án:** Trên Unix hệ hỗ trợ shebang này, `env` thường tra `python3` qua PATH của process chạy script; có thể là Python trong venv nếu PATH được chuẩn bị đúng.

### Bài AC — CI restore venv từ OS/architecture khác?

**Đáp án:** Có thể lỗi binary/shebang/ABI. Dựng lại environment trên runtime đích với dependency spec và cache keys phù hợp.

### Bài AD — Vì sao không dùng `sudo pip install` để sửa lỗi project?

**Đáp án:** Nó có thể ghi đè system Python, tăng quyền cho package install hooks và không giải quyết interpreter mismatch. Chọn đúng venv/manager và dùng quyền tối thiểu.

### Bài AE — Dockerfile đã chỉnh `ENV PATH` nhưng app còn thiếu module?

**Đáp án:** PATH chọn interpreter, không tự cài gói. Kiểm tra đúng executable của container và bước install/lockfile, build layers và mount có thể che files.

### Bài AF — Venv được copy sang directory mới nhưng script lỗi

**Đáp án:** Entry points/shebang hoặc cấu hình có thể chứa path cũ. Tái tạo venv ở vị trí mới từ dependency spec là hướng thông dụng.

### Bài AG — `deactivate` làm mất Python trên máy?

**Đáp án:** Không. Nó thường khôi phục PATH/prompt của shell, không xóa runtime hay package files.

### Bài AH — PATH có thư mục của project chưa tin cậy ở đầu

**Đáp án:** Có nguy cơ command hijacking khi gõ tên trần. Kiểm tra quyền ghi/source, dùng interpreter tuyệt đối và không thực thi code chưa review với credential cao.

### Bài AI — Hai tab cùng IDE có cùng môi trường?

**Đáp án:** Không bắt buộc. IDE terminal, task, debugger và notebook kernel có các cấu hình/parent/interpreter selectors khác nhau.

### Bài AJ — Cách kết luận “đã sửa đúng environment”?

**Đáp án:** Xác minh trong runtime đích: executable path/version, package import, cwd, PATH, exit code và kết quả công việc thực; không chỉ dựa vào prompt hay thông báo “installed successfully”.

## 30. Câu hỏi tự kiểm tra

1. **Môi trường dự án gồm những lớp nào?** OS, shell, runtime, PATH, dependency, configuration, cwd, runner và permissions.
2. **Python venv có tạo kernel mới không?** Không.
3. **Virtual environment và container có hoàn toàn giống nhau không?** Không; isolation boundaries khác.
4. **Activation thường thay gì?** PATH, VIRTUAL_ENV, prompt và một số biến khác theo script/manager.
5. **Activation có tự cài dependencies không?** Không.
6. **Process con có thể tự sửa environment parent không?** Không theo cơ chế process thông thường.
7. **`source activate` khác `bash activate` thế nào?** `source` chạy trong shell hiện tại; `bash` tạo shell con.
8. **Bash và PowerShell có cùng cú pháp activation không?** Không.
9. **Dấu `(.venv)` trên prompt chứng minh đúng Python không?** Không.
10. **`VIRTUAL_ENV` có là bằng chứng tuyệt đối không?** Không.
11. **Dùng venv mà không activate được không?** Có, gọi interpreter path trực tiếp.
12. **`sys.executable` dùng để làm gì?** Xác định executable của Python đang chạy.
13. **`sys.prefix` khác `sys.base_prefix` gợi ý điều gì?** Thường đang trong Python venv kiểu chuẩn.
14. **`pip` và `python -m pip` có thể khác nhau không?** Có, do PATH/wrapper/interpreter.
15. **`python -m pip` tự bảo đảm Python được chọn đúng không?** Không; cần kiểm tra lệnh `python`.
16. **Tại sao không cài toàn cục khi dự án cần package?** Có thể gây xung đột hoặc vi phạm policy system Python.
17. **`pip freeze` có là giải pháp reproducibility đầy đủ không?** Không.
18. **`pyproject.toml` có tự activate venv không?** Không.
19. **Venv có portable giữa Windows và Linux không?** Thường không; nên tái tạo theo OS.
20. **`conda activate` cần gì ở shell?** Hook/function/integration phù hợp.
21. **`conda init` chỉ đọc thông tin không?** Không; có thể sửa startup profile.
22. **`conda run` hữu ích trong trường hợp nào?** Chạy one-shot command trong environment được chọn.
23. **Conda có chỉ quản lý Python packages không?** Không; có thể quản lý runtime/native dependencies.
24. **`npm run` tìm local CLI bằng cách nào?** Thường thêm `node_modules/.bin` cho child script.
25. **`npm ci` có thể thay `node_modules` không?** Có.
26. **`npx` có thể download package không?** Có, tùy version/options.
27. **`.nvmrc` có tự chọn Node version không?** Không, cần manager.
28. **Shim là gì?** Executable trung gian chọn phiên bản tool/runtime.
29. **`JAVA_HOME` có bắt buộc khớp `java` trên PATH không?** Không.
30. **`.env` có tạo Python virtual environment không?** Không.
31. **Shell tự load mọi `.env` khi `cd` vào project không?** Không.
32. **`source .env` với file chưa tin cậy có rủi ro gì?** Thực thi shell code.
33. **`direnv allow` có nghĩa gì?** Cho phép áp dụng logic configuration đã chấp thuận theo cơ chế direnv.
34. **Auto-activation có phải security sandbox không?** Không.
35. **`hash -r` trong Bash có tác dụng gì?** Xóa hashed command paths theo Bash, không reset packages.
36. **`Get-Command -All` giúp gì?** Xem command types và khả năng tên bị alias/function override.
37. **Shebang `/usr/bin/env python3` chọn theo gì?** Thường theo PATH tại runtime.
38. **IDE terminal và debugger có phải cùng interpreter không?** Không bắt buộc.
39. **Jupyter kernel có process interpreter riêng không?** Có.
40. **CI có cần developer đã activate venv ở terminal cá nhân không?** Không; job phải tự thiết lập runtime.
41. **Container có cần `source activate` để PATH chọn venv không?** Không, có thể cấu hình ENV PATH hoặc dùng absolute interpreter.
42. **Dependency isolation có bảo vệ khỏi package mã độc không?** Không.
43. **Vì sao không dump toàn environment khi debug?** Có thể lộ secret và dữ liệu nhạy cảm.
44. **Version manager giải quyết dependency app đầy đủ chưa?** Không; nó chủ yếu chọn runtime.
45. **Khi nào coi environment đã được xác minh?** Khi interpreter, packages, paths, permissions và job thật chạy đúng hợp đồng.

## 31. Checklist vận hành môi trường dự án và cơ chế kích hoạt

### 31.1. Xác định đúng runtime

- [ ] Đã biết process chạy trong Bash, POSIX sh, PowerShell, CMD, WSL hay container?
- [ ] Đã phân biệt terminal emulator với shell interpreter thực sự?
- [ ] Đã xác định OS, architecture và version runtime cần cho dự án?
- [ ] Đã xác định working directory và cách các đường dẫn tương đối được resolve?
- [ ] Đã kiểm tra `PATH` **trong process cần chạy**, không chỉ terminal khác?
- [ ] Đã xem executable thực của `python`, `node`, `java` hoặc tool liên quan?
- [ ] Đã loại trừ alias/function/cmdlet/shim trùng tên executable?
- [ ] Đã xem version manager nào đang sở hữu runtime?
- [ ] Đã phân biệt file version trong repo với việc manager thực sự đã áp nó?
- [ ] Đã kiểm tra executable và packages của **IDE task/Jupyter kernel/CI job thật** nếu đó là nơi thất bại?

### 31.2. Python venv và Conda

- [ ] Đã tạo venv bằng interpreter version thực sự mong muốn?
- [ ] Đã hiểu venv khác container/VM và không cấp thêm quyền OS?
- [ ] Đã gọi đúng activation script cho shell hiện tại?
- [ ] Đã hiểu `source`/`.` trong Bash khác chạy script ở shell con?
- [ ] Đã biết PowerShell `Activate.ps1` khác CMD `activate.bat`?
- [ ] Đã biết `CALL` khi batch gọi batch activation rồi cần quay về?
- [ ] Đã kiểm tra `VIRTUAL_ENV` chỉ là dấu hiệu, không phải chứng cứ duy nhất?
- [ ] Đã xác minh `sys.executable`, `sys.prefix` và khi phù hợp `sys.base_prefix`?
- [ ] Đã dùng `python -m pip` với interpreter đích thay vì gõ `pip` mơ hồ?
- [ ] Đã kiểm tra module pip có tồn tại trong interpreter này chưa?
- [ ] Đã tránh ghi vào system Python bằng quyền cao khi không cần?
- [ ] Nếu Conda, đã kiểm tra shell hook/`conda run` theo đúng version?
- [ ] Đã hiểu `deactivate` không xóa dependency/venv?
- [ ] Không copy nguyên venv qua OS/architecture hoặc path khác rồi coi là portable?

### 31.3. Node và các toolchain khác

- [ ] Đã phân biệt Node runtime version với local packages ở `node_modules`?
- [ ] Đã hiểu `npm run` có thể thêm `node_modules/.bin` cho child process?
- [ ] Đã dùng lockfile và package manager/version mà dự án quy định?
- [ ] Đã biết `npm ci` có thể thay `node_modules` và chạy lifecycle scripts?
- [ ] Đã xác minh `npx`/`npm exec` có thể truy cập registry khi thiếu tool local?
- [ ] Nếu dùng `nvm`/`pyenv`/`asdf`/`mise`, đã xác minh shell integration?
- [ ] Đã kiểm tra shim path khác interpreter path thực?
- [ ] Với Java, đã so `JAVA_HOME` cùng executable `java` trên PATH?
- [ ] Đã kiểm tra OS libraries/native ABI nếu package cần native extension?
- [ ] Đã xác định build wrapper đáng tin và version/distribution được pin?

### 31.4. Configuration và security

- [ ] Đã phân biệt file `.env` với environment/virtual environment?
- [ ] Đã biết app có thực sự nạp `.env` và precedence là gì?
- [ ] Không tự `source`/`eval` file config từ repository chưa kiểm duyệt?
- [ ] Đã review `.envrc` trước khi cho auto-activation chạy code?
- [ ] Đã xác định ai có quyền ghi các directory đứng đầu PATH?
- [ ] Không đặt untrusted directory vào PATH của job mang credential cao?
- [ ] Đã xác minh source/package index và package installation hooks được phép?
- [ ] Đã chạy install/build với OS permissions và network privileges tối thiểu?
- [ ] Không commit `.env` chứa token, private key hoặc credentials?
- [ ] Đã dùng `.env.example` chỉ với placeholder không nhạy cảm?
- [ ] Không dump toàn bộ environment hoặc in token vào CI logs?
- [ ] Đã phân biệt isolation/reproducibility với bảo mật sandbox?

### 31.5. CI, container và việc tái tạo

- [ ] Setup từ clean checkout có được mô tả trong tài liệu dự án?
- [ ] Runtime versions, package manager và dependencies có được pin/lock thích hợp?
- [ ] Có thể dựng lại venv/dependency tree thay vì cần copy binary từ máy khác?
- [ ] CI có tự chọn interpreter mà không dựa vào tab shell cá nhân?
- [ ] Nếu dùng absolute interpreter path, đã xác minh nó tồn tại trên runner?
- [ ] Nếu dùng activation, script chạy trong đúng shell process và hook được nạp?
- [ ] Đã xử lý error status từ các lệnh install/build/test bằng cơ chế shell tương ứng?
- [ ] Đã kiểm tra cache keys theo runtime/platform/lockfile và policy bảo mật?
- [ ] Container image/runtime được pin phù hợp, không dựa hoàn toàn vào `latest`?
- [ ] Đã kiểm tra bind mounts không che `node_modules`/venv đã cài trong image?
- [ ] Đã kiểm tra writable directories/UID/GID nếu runner báo permission denied?
- [ ] Đã kiểm tra environment của service/SSH/IDE runner **thay vì** chỉ interactive login?

### 31.6. Xác minh kết quả cuối

- [ ] Đã ghi output của `python -V`/`node -v` và executable path đúng process?
- [ ] Đã kiểm tra package import/module resolution trong interpreter thực?
- [ ] Đã phân biệt kết quả từ PATH và absolute executable path?
- [ ] Đã thử trường hợp active environment không có trên máy mới?
- [ ] Đã thử khi activation script bị policy chặn và có phương án gọi trực tiếp?
- [ ] Đã kiểm tra lệnh sau `deactivate` không còn dựa vào trạng thái cũ?
- [ ] Đã kiểm tra working directory, config paths và dữ liệu đầu vào đúng?
- [ ] Đã kiểm chứng stdout/stderr và exit code của **job thực**, không chỉ prompt?
- [ ] Khi sửa môi trường, đã chọn **phạm vi nhỏ nhất** và tránh đổi Machine/User PATH toàn cục?
- [ ] Đã ghi nguyên nhân được hỗ trợ bằng bằng chứng và hướng tái tạo/rollback?

**Ghi nhớ:** Một **môi trường dự án** là hợp đồng về interpreter, toolchain, dependencies, đường dẫn, configuration, quyền và runtime — không chỉ tên folder `.venv`. **Môi trường ảo** giúp tách dependency; **activation** thường thay `PATH` và biến của shell hiện tại; **version manager** chọn phiên bản runtime; **container/CI runner** cung cấp thêm một môi trường thực thi riêng. Để tránh “works on my machine”, hãy **xác minh executable thực, dùng package manager gắn với interpreter, khóa dependencies, không chạy activation/install từ nguồn chưa tin cậy với credential cao và kiểm tra trực tiếp trong process sẽ chạy công việc**. Khi tự động hóa, việc gọi interpreter hoặc tool wrapper được chọn một cách tường minh thường dễ kiểm soát hơn phụ thuộc vào một terminal đã được kích hoạt thủ công.
