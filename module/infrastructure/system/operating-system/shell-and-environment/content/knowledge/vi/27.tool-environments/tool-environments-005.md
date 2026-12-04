# Biến tìm mô-đun, thư viện và chương trình hỗ trợ

Một chương trình chạy được khi gõ `python` nhưng `import mypackage` lại báo không tìm thấy mô-đun. Lệnh `gcc` biên dịch được một chương trình nhưng khi chạy lại báo thiếu `libexample.so`. Trong PowerShell, `Get-Command git` tìm thấy Git, còn `Import-Module CompanyTools` thất bại. Hoặc một script hoạt động trong terminal cá nhân nhưng không chạy được khi được CI runner, Windows Service hay cron gọi.

Những lỗi này thường liên quan **môi trường công cụ**, nhưng không thể giải quyết hết bằng một lệnh thêm thư mục vào `PATH`: chương trình thực thi, mô-đun ngôn ngữ, thư viện liên kết và chương trình hỗ trợ được tìm bằng **những cơ chế khác nhau**, ở **những thời điểm khác nhau**.

Bài thuộc chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là làm chủ đường dẫn, biến môi trường, quoting, shell và tiến trình để cấu hình công cụ an toàn, dễ kiểm tra; phân biệt Bash/CMD/PowerShell và hiểu vì sao một thay đổi trong terminal chưa chắc có hiệu lực với process khác.

> **Nguyên tắc an toàn:** các ví dụ mặc định chỉ đọc thông tin hoặc thay biến trong **subshell/process thử nghiệm**. Không chỉnh PATH toàn máy, không thay registry/User/Machine environment, không tải và chạy module lạ, không thêm thư mục writable bởi người khác vào đầu search path.

## 1. Bốn tầng tìm kiếm rất khác nhau

Trước khi sửa biến môi trường, xác định **đối tượng đang được tìm** và **thành phần nào thực hiện tìm kiếm**.

| Tầng | Ví dụ đầu vào | Ai thường tìm? | Biến/cơ chế liên quan |
| --- | --- | --- | --- |
| **Chương trình thực thi** | `python`, `git`, `node`, `mytool` | Shell và cơ chế command lookup của OS/launcher. | `PATH`/`Path`, `PATHEXT` trên Windows CMD; alias/function/builtin có thể được ưu tiên. |
| **Mô-đun của ngôn ngữ** | Python `import pkg`, PowerShell `Import-Module`, Java class, Node `import` | Runtime, interpreter hoặc module resolver của từng ngôn ngữ. | `PYTHONPATH`, `PSModulePath`, `CLASSPATH`, `NODE_PATH` trong những phạm vi tương ứng, virtual environment, package layout. |
| **Thư viện khi build** | Header `.h`, thư viện `.a`/`.so`/`.lib`, package `.pc` | Compiler, linker, build tool. | `CPATH`, `LIBRARY_PATH` với GCC, `PKG_CONFIG_PATH`, `CMAKE_PREFIX_PATH`, các option `-I`, `-L` và cấu hình build. |
| **Thư viện khi chạy** | `.so`, `.dylib`, `.dll` mà executable cần | Dynamic loader của OS/runtime. | `LD_LIBRARY_PATH` trên nhiều Linux, các cơ chế `DYLD_*` có giới hạn ở macOS, Windows DLL search order, embedded rpath/runpath, thư mục cài đặt. |
| **Chương trình hỗ trợ** | Editor, pager, SSH client, browser, credential helper | Chính ứng dụng gọi helper theo cấu hình của nó. | `EDITOR`, `VISUAL`, `PAGER`, `GIT_EDITOR`, `GIT_PAGER`, `GIT_SSH`, `GIT_SSH_COMMAND`, biến/tool-specific config. |

Bảng có **năm nhóm** để làm rõ nhóm helper ngoài bốn tầng tìm kiếm kỹ thuật. Đây không phải năm biến có thể thay cho nhau.

```mermaid
flowchart TD
    A["Bạn gọi: mytool"] --> B["Shell / command lookup"]
    B -->|"PATH + quy tắc shell"| C["Executable"]
    C --> D["OS dynamic loader"]
    D -->|"loader rules, rpath, thư viện"| E["Thư viện native"]
    C --> F["Language runtime"]
    F -->|"module resolver, package env"| G["Mô-đun"]
    C --> H["Ứng dụng gọi helper"]
    H -->|"EDITOR / tool-specific config"| I["Chương trình hỗ trợ"]
    J["Compiler và build tool"] -->|"header/lib/pkg search riêng"| K["Build dependencies"]
```

**Chẩn đoán sai tầng dẫn đến sửa sai chỗ.** Một `import` lỗi không tự được giải quyết bằng cách thêm Python executable vào `PATH`; một runtime thiếu `.so` không tự được giải quyết bằng `PYTHONPATH`.

## 2. Biến môi trường được process kế thừa, không phải cơ sở dữ liệu dùng chung

Biến môi trường là cặp **tên–giá trị chuỗi** trong ngữ cảnh một process, được truyền sang child process theo cơ chế OS và launcher. Shell thường có thể thay environment của **chính process shell** và các child được khởi chạy sau đó.

```mermaid
flowchart TB
    A["Terminal / launcher"] --> B["Shell process A"]
    B --> C["Child: python"]
    B --> D["Child: git"]
    A --> E["Service / CI shell B"]
    B -.->|"không tự sửa được"| E
```

Nếu thay `PATH` trong shell A, một service đã chạy, một terminal B hoặc child đã khởi chạy trước đó **không nhất thiết được cập nhật**.

### 2.1. Bash: biến shell và biến đã export

```bash
DEMO_MODE=test
printf '%s\n' "$DEMO_MODE"

export DEMO_MODE
```

`DEMO_MODE=test` định nghĩa biến trong shell; `export` đánh dấu biến để các child nhận được qua environment. Có thể đặt environment chỉ cho một invocation:

```bash
DEMO_MODE=test env | grep '^DEMO_MODE='
```

Câu trên chỉ minh họa nếu `env`, `grep` có sẵn. Đừng in toàn bộ `env` ra log công khai: có thể chứa token và secret. Trong tình huống thực tế, ưu tiên chỉ in tên/giá trị thử nghiệm đã biết.

### 2.2. PowerShell: process environment

```powershell
$env:DEMO_MODE = 'test'
$env:DEMO_MODE
```

`$env:` truy cập **biến môi trường** của process PowerShell, không phải biến PowerShell thông thường `$DEMO_MODE`. Process con được mở sau đó thường kế thừa những giá trị đã được gán phù hợp.

Trên Windows, còn có các mục tiêu Process/User/Machine theo .NET, registry và chính sách hệ thống. Chỉnh User/Machine là **thay đổi bền vững** theo cơ chế Windows, không phải một thao tác thử nhỏ. Trên Linux/macOS, những mục tiêu lưu bền vững không hoạt động theo cùng mô hình registry.

### 2.3. CMD: `set` và `setlocal`

```bat
@echo off
setlocal
set "DEMO_MODE=test"
echo %DEMO_MODE%
endlocal
```

`setlocal` giới hạn các thay đổi trong batch. `setx` trên Windows là công cụ ghi cấu hình cho process tương lai theo phạm vi hỗ trợ; nó **không** thay ngay environment của CMD hiện tại và có các rủi ro với PATH/expansion/giới hạn giá trị. Không dùng `setx PATH ...` để thử bài này.

### 2.4. Mỗi child có thể nhận một environment riêng

Một launcher CI, container, IDE hoặc service có thể quyết định không truyền một số biến, thay `PATH`, thiết lập `HOME` khác hoặc khởi chạy bằng tài khoản khác. Vì vậy, để chẩn đoán, hãy quan sát **đúng process đang lỗi**, không lấy kết quả từ một terminal không liên quan làm bằng chứng.

## 3. `PATH`: tìm executable, không phải mọi thứ

`PATH` là danh sách các thư mục thường được dùng khi shell hoặc chương trình cần phân giải một **tên executable không chứa đường dẫn**.

Ví dụ trên Bash:

```bash
printf '%s\n' "$PATH"
command -v python3
type -a python3
```

Với PowerShell:

```powershell
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
```

Với CMD:

```bat
echo %PATH%
where python
```

Kết quả phụ thuộc cài đặt thật. `command -v` hoặc `Get-Command` có thể tìm ra **alias/function/builtin** chứ không chỉ application. Trong CMD, `where` chủ yếu tìm file theo quy tắc Windows, không mô phỏng toàn bộ builtins của CMD.

### 3.1. `PATH` không phải một thư mục

Trên Unix-like, phần tử `PATH` thường cách nhau bằng dấu `:`:

```text
/usr/local/bin:/usr/bin:/bin
```

Trên Windows thường cách nhau bằng dấu `;`:

```text
C:\Tools\bin;C:\Windows\System32;C:\Windows
```

Những chuỗi này chỉ là ví dụ. **Thứ tự** các entry có thể thay executable được chọn nếu có nhiều bản trùng tên.

Trong PowerShell đa nền tảng:

```powershell
[IO.Path]::PathSeparator
[IO.Path]::DirectorySeparatorChar
```

Ký tự **tách các entry** của PATH và ký tự **tách các thành phần** của một đường dẫn là hai khái niệm khác nhau.

### 3.2. Thư mục hiện tại có được tìm không?

Bash/POSIX shell không nhất thiết tìm trong working directory nếu `.` không có trong `PATH`. PowerShell cũng thường yêu cầu đường dẫn tường minh như `.\tool.exe` hoặc `./script.ps1`, không mặc định gọi nội dung CWD chỉ bằng tên.

Trong CMD/Windows, cách tìm executable có quy tắc riêng và thường có tương tác với current directory, extension và cấu hình. **Không áp dụng cùng một giả định cho ba shell**.

Khi cần một file cụ thể:

```bash
./tools/mytool
```

hoặc PowerShell:

```powershell
& '.\tools\mytool.exe'
```

Đường dẫn là ví dụ, không mặc định file tồn tại. Dùng đường dẫn tường minh giảm rủi ro **chạy nhầm phiên bản**; vẫn phải kiểm tra nội dung/nguồn đáng tin.

### 3.3. `PATHEXT` và Windows CMD

CMD có `PATHEXT` để quyết định những phần mở rộng executable/script có thể được tìm khi người dùng không gõ extension:

```bat
echo %PATHEXT%
where tool
where tool.exe
```

Một tên `tool` có thể trỏ tới `.COM`, `.EXE`, `.BAT`, `.CMD` hoặc dạng phù hợp khác theo môi trường và thứ tự. PowerShell có cơ chế **command precedence** của riêng nó (alias, function, cmdlet, external commands) trước cả khi xét executable.

Không kết luận `Get-Command tool` và `where tool` luôn chọn cùng đích.

### 3.4. Thêm PATH tạm thời cho một bài thử

Bash, trong **subshell** để không đổi shell cha:

```bash
(
  tool_dir="$HOME/.local/bin"
  if [ -d "$tool_dir" ]; then
    PATH="$tool_dir:$PATH"
    export PATH
    command -v mytool || printf 'mytool not found\n'
  fi
)
```

Với PowerShell, có thể lưu và hoàn nguyên giá trị process:

```powershell
$originalPath = $env:PATH

try {
    $toolDir = Join-Path $HOME 'tools'
    if (Test-Path -LiteralPath $toolDir -PathType Container) {
        $env:PATH = $toolDir + [IO.Path]::PathSeparator + $env:PATH
        Get-Command mytool -All -ErrorAction SilentlyContinue
    }
}
finally {
    $env:PATH = $originalPath
}
```

Mẫu PowerShell chỉ **chỉnh process environment** rồi khôi phục, không ghi User/Machine registry. Nếu `toolDir` là thư mục không tin cậy thì **không nên đặt ở đầu PATH**; minh họa chỉ dành cho path do chính bạn kiểm soát.

## 4. Kiểm tra executable được chọn và phiên bản

Bài toán thường gặp: `python` có trên PATH nhưng chương trình thực tế dùng một bản khác kỳ vọng.

Bash:

```bash
type -a python3
command -v python3
```

PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Definition
```

CMD:

```bat
where python
```

Một số công cụ dùng **shim, wrapper hoặc launcher** nên đường dẫn tìm được không nhất thiết là binary thực hiện mọi việc. Ví dụ một executable giả tên `python` có thể là một launcher chọn runtime khác.

### 4.1. `which` không đủ cho mọi trường hợp

Trên Unix, `which` thường là chương trình bên ngoài hoặc shell-specific tool, có thể không nhìn thấy alias/function của shell hiện tại. Trong Bash, `type -a name` và `command -v name` thường mô tả command resolution gần hơn.

Tuy nhiên, ngay cả `type -a` cũng không chứng minh executable **được phép chạy**: mode, ACL, symlink, mount `noexec`, interpreter và policy có thể chặn. Kiểm tra quyền theo nhu cầu và đường dẫn cuối.

### 4.2. Cache command lookup của shell

Một số shell nhớ đường dẫn của executable đã tìm để tối ưu. Trong Bash:

```bash
hash
```

có thể cho thấy các mục đã được nhớ; trong bối cảnh bạn **đổi PATH có chủ đích** và xác nhận kết quả lookup còn cũ, có thể xem:

```bash
hash -r
```

Lệnh này làm trống cache command lookup của Bash hiện tại; không thay file hay cài đặt. **Không áp dụng nguyên văn `hash -r` cho CMD/PowerShell**.

### 4.3. Chương trình trong PATH có thể lỗi do thư viện

Nếu đã tìm đúng executable và vẫn nhận thông báo như:

```text
error while loading shared libraries: libexample.so: cannot open shared object file
```

đó thường là sự cố ở **dynamic library loader**, không phải shell `PATH` lookup. Đừng giải quyết bằng cách thêm thư mục `.so` vào PATH rồi bỏ qua loader.

## 5. Biến tìm mô-đun phải theo đúng ngôn ngữ

Một chương trình có thể có executable đúng nhưng không tìm thấy **package/module**.

Ví dụ:

```text
python executable ---> Python sys.path ---> Python module
pwsh executable   ---> PSModulePath      ---> PowerShell module
java executable   ---> classpath/module path ---> Java classes/modules
node executable   ---> Node resolver     ---> JavaScript package
```

**Mỗi runtime có resolver riêng**. `PATH` thường đưa bạn tới interpreter, còn interpreter tìm source/assembly/module bằng những quy tắc khác.

| Công nghệ | Cơ chế đường tìm thường gặp | Điểm phải nhớ |
| --- | --- | --- |
| Python | `sys.path`, `PYTHONPATH`, site-packages, virtual environment. | `PYTHONPATH` bổ sung vị trí import; không tự cài package. |
| PowerShell | `PSModulePath`, `Import-Module`, module autoload. | Không phải PATH executable. |
| Java | Classpath qua `-cp`/`-classpath` hoặc `CLASSPATH`; module path theo Java modules. | Classpath khác `java` executable PATH và native library path. |
| Node.js | Resolver từ vị trí importer, `node_modules`, `package.json`, ESM/CommonJS rules. | `NODE_PATH` chỉ ảnh hưởng một số đường CommonJS legacy; không phải giải pháp chung. |
| Ruby | `$LOAD_PATH`, `RUBYLIB`, RubyGems/Bundler. | Gem environment/version là yếu tố riêng. |
| Perl | `@INC`, `PERL5LIB`. | Không tự thay đổi executable PATH. |
| Go | Go modules/workspace và cache theo toolchain; `GOPATH`, `GOMODCACHE` khi áp dụng. | Go modules không đơn giản là thêm source dir vào một biến PATH. |
| Rust | Cargo registry/workspace, `CARGO_HOME`, `RUSTUP_HOME`. | Những biến này không biến một crate thành executable trong PATH. |

## 6. Python: `PYTHONPATH`, `sys.path` và virtual environment

Python có **module search path** biểu diễn qua `sys.path`. Khi chạy interpreter, `sys.path` được xây dựng từ nhiều nguồn, trong đó có:

- Vị trí script hoặc current directory tùy invocation mode.
- `PYTHONPATH` khi được môi trường và chế độ chạy cho phép.
- Các đường thư viện chuẩn.
- Site-packages và cấu hình environment/virtual environment.
- Các quy tắc khác theo phiên bản, cờ `-I`, `-S`, `.pth`, `pyvenv.cfg` và các cơ chế cụ thể.

### 6.1. Xem interpreter và search path cùng lúc

Chỉ chạy nếu Python đã được cài và tin cậy:

```bash
python3 -c 'import sys; print(sys.executable); print(*sys.path, sep="\n")'
```

Trong PowerShell:

```powershell
python -c "import sys; print(sys.executable); print(*sys.path, sep='\n')"
```

Cả hai là ví dụ chỉ đọc. Nếu command `python`/`python3` không có, không tự sửa PATH hoặc cài Python để thực hiện bài.

**Kết hợp hai thông tin là cần thiết:** cùng `import package` có thể hoạt động trên Python A nhưng không trên Python B vì `sys.executable` và site-packages khác.

### 6.2. `PYTHONPATH` là danh sách vị trí import, không phải nơi cài Python

Bash:

```bash
printf 'PYTHONPATH=%s\n' "${PYTHONPATH-}"
```

PowerShell:

```powershell
$env:PYTHONPATH
```

Trên Unix-like các entry thường dùng `:`; trên Windows thường dùng `;` theo quy tắc của runtime/OS. Nếu đặt sai dấu phân cách, Python có thể hiểu cả chuỗi như một entry hoặc không có được thư mục mong đợi.

**Không đặt `PYTHONPATH` toàn hệ thống chỉ để import một package trong một dự án**. Giá trị toàn cục dễ làm các project nhìn thấy version sai hoặc source không tin cậy.

### 6.3. Virtual environment giải quyết lớp dependency dự án

Python virtual environment thường chứa:

- Interpreter/launcher hoặc liên kết interpreter theo nền tảng.
- Bộ package được quản lý riêng.
- Scripts/entry points thích hợp.
- Cấu hình `sys.prefix` khác môi trường cơ sở.

Quan sát trong môi trường Python thích hợp:

```bash
python3 -c 'import sys; print("prefix:",sys.prefix); print("base:",sys.base_prefix)'
```

Khi `sys.prefix` khác `sys.base_prefix`, đó thường là một chỉ dấu đang dùng virtual environment. Không xem nó là bằng chứng toàn diện về loại công cụ quản lý dependency (venv, conda, pyenv, uv, v.v.).

**Kích hoạt venv** thường thay `PATH` của shell đang dùng để `python`/`pip` trỏ tới interpreter phù hợp; **không tự đảm bảo** CI, IDE, cron hoặc service khác cũng sử dụng interpreter đó.

### 6.4. `python -m pip` hạn chế sự lệch interpreter

Trong môi trường thực sự có Python và pip:

```bash
python3 -m pip --version
```

Thường giúp xác định pip thuộc Python được chọn ở lời gọi đó. Điều này rõ hơn việc gọi `pip` một cách mù quáng khi nhiều môi trường Python có mặt.

**Không cài package bằng pip ở bước kiểm tra chỉ đọc.** Nếu dự án cần dependency, dùng lockfile, venv và quy trình cấp quyền riêng.

### 6.5. Rủi ro Python import shadowing

Một directory trong `sys.path` có module `json.py` hoặc `requests.py` trùng tên package mong muốn có thể **che thư viện chuẩn hoặc package thật** trong một số cách import.

Đặc biệt, `PYTHONPATH` trỏ vào thư mục do người khác ghi được có thể cho phép mã Python không tin cậy được import và chạy. **Module import là thực thi code**, không chỉ đọc dữ liệu.

## 7. PowerShell: `PSModulePath` và `Import-Module`

PowerShell tìm modules qua các vị trí cấu hình trong `PSModulePath` và các quy tắc command discovery/autoload.

```powershell
$env:PSModulePath
Get-Module
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

- `Get-Module` không tham số thường liệt kê module đã import.
- `Get-Module -ListAvailable` tìm module có thể dùng theo đường tìm.
- `Import-Module` có thể nạp mã trong session hoặc dùng cơ chế thích hợp theo loại module/version.
- Module có thể export cmdlet, function và alias.

### 7.1. `PATH` khác `PSModulePath`

| Thao tác | Biến liên quan chính |
| --- | --- |
| Gọi `pwsh` bằng tên | `PATH` và cách shell tìm executable. |
| Import module `Company.Tools` | `PSModulePath` và PowerShell module resolver. |
| Chạy `.ps1` bằng `& .\file.ps1` | Đường dẫn script, quyền và execution policy thích hợp. |
| Tìm cmdlet trùng tên | Command precedence, modules, aliases/functions, `Get-Command -All`. |

Thêm `C:\Modules\Company.Tools` vào `PATH` **không** bảo đảm `Import-Module Company.Tools` tìm được. Ngược lại, đặt binary `.exe` vào `PSModulePath` không làm nó trở thành native command.

### 7.2. Một module có thể được import nhưng không dùng được

Module có thể phụ thuộc:

- Windows PowerShell 5.1/.NET Framework so với PowerShell 7+/.NET hiện đại.
- Hệ điều hành hoặc API Windows-only.
- DLL/native dependency và kiến trúc CPU.
- Quyền tài khoản, execution policy hoặc code signing.
- Một module khác với version cụ thể.

Do đó, việc module xuất hiện trong `Get-Module -ListAvailable` **không chứng minh toàn bộ lệnh của module hoạt động**.

### 7.3. Giữ cùng phiên và không sửa User/Machine

Nếu cần thử một vị trí module riêng, bạn có thể giới hạn trong **PowerShell process** rồi hoàn nguyên:

```powershell
$before = $env:PSModulePath

try {
    $moduleDir = Join-Path $HOME 'PrivateModules'

    if (Test-Path -LiteralPath $moduleDir -PathType Container) {
        $env:PSModulePath = $moduleDir +
            [IO.Path]::PathSeparator + $env:PSModulePath

        Get-Module -ListAvailable |
            Select-Object -First 5 Name, Path
    }
}
finally {
    $env:PSModulePath = $before
}
```

Ví dụ không import module; nó chỉ thay đường tìm trong process hiện tại rồi khôi phục. Nếu thư mục chứa module độc hại, một thao tác **autoload/import thực sự** có thể chạy code từ đó. Không dùng thư mục không tin cậy để thử module.

## 8. Java: `CLASSPATH`, `-cp` và module path

Java có ít nhất ba lớp cần phân biệt:

1. `java` executable được tìm qua shell/`PATH`.
2. Class loader tìm **classes/JARs** dựa trên classpath hoặc module path và cơ chế runtime.
3. Native libraries của JNI được tìm theo cơ chế `java.library.path` và dynamic loader của OS.

### 8.1. Classpath không phải PATH

Ví dụ (chỉ cú pháp, không giả định file tồn tại):

```bash
java -cp 'lib/example.jar:classes' com.example.Main
```

Dấu `:` là **classpath separator trên nhiều Unix-like OS**. Trên Windows, thường dùng `;`:

```bat
java -cp "lib\example.jar;classes" com.example.Main
```

**Không dùng cùng dấu phân cách cho mọi nền tảng.** Java có cơ chế xử lý `CLASSPATH` environment, nhưng trong automation thường nên dùng **`-cp`/`--class-path` tường minh** cho invocation, để tránh giá trị global làm classloader tìm nhầm class/JAR.

### 8.2. Java modules khác classpath cổ điển

Java Module System (JPMS) dùng **module path** qua những tùy chọn như:

```text
--module-path
```

Nó không phải một phần tử `CLASSPATH` mới với tên khác. Một dự án dùng Maven/Gradle có thể tạo classpath/module path theo build metadata; thường **không cần tự viết CLASSPATH global**.

### 8.3. `JAVA_HOME` là chỉ dẫn cho công cụ, không phải class resolver

`JAVA_HOME` thường được các build tools dùng để tìm JDK/JRE; `PATH` giúp shell tìm `java` executable. Có thể có tình huống:

- `java` trên PATH thuộc JDK A.
- `JAVA_HOME` trỏ JDK B.
- Build tool được cấu hình chọn JDK C.

Để chẩn đoán phải quan sát **công cụ đang chạy và cấu hình của chính nó**, không xem `JAVA_HOME` luôn là nguồn chân lý duy nhất.

### 8.4. JNI và native library path

Nếu Java báo lỗi như `UnsatisfiedLinkError`, nguyên nhân có thể ở **native library** hoặc ABI/architecture, khác hoàn toàn `ClassNotFoundException`.

`java.library.path` và quy tắc OS loader là một lớp riêng; thêm JAR vào `CLASSPATH` **không làm tự xuất hiện `.so`/`.dll` phù hợp**.

## 9. Node.js: resolver, `node_modules` và `NODE_PATH`

Node.js thường giải quyết module/package dựa trên:

- Đường dẫn của file importer.
- Thư mục `node_modules` theo quy tắc tra cứu.
- `package.json` (ví dụ `exports`, `type`).
- Quy tắc khác nhau giữa **CommonJS** và **ES modules**.
- Các điều kiện/version/loader cụ thể.

**Không coi `NODE_PATH` là công cụ chung để sửa mọi `ERR_MODULE_NOT_FOUND`.** Trong Node.js hiện đại, `NODE_PATH` là cơ chế legacy liên quan **CommonJS** và **không phải** cách module resolver ESM đi tìm import như với CommonJS.

### 9.1. Chẩn đoán đúng interpreter và package

Nếu Node đã cài:

```bash
node --version
```

Đối với CommonJS, có thể thử các API như `require.resolve` trong môi trường dự án. Tuy nhiên, thử resolve một package có dependency không tin cậy hoặc logic loader đặc biệt nên được thực hiện theo policy dự án.

Ví dụ chỉ đọc phiên bản và đường dẫn executable:

```bash
command -v node
```

Hoặc PowerShell:

```powershell
Get-Command node -All -ErrorAction SilentlyContinue
```

### 9.2. Đừng sửa module resolution bằng cách rải `NODE_PATH` toàn hệ thống

Một thư mục module global không được quản lý có thể che package project hoặc làm kết quả khác giữa máy dev và CI. Với dự án Node.js, ưu tiên **package manager**, lockfile và cấu trúc `node_modules`/workspace được hỗ trợ thay vì đặt global path tùy ý.

### 9.3. Npm scripts và PATH chỉ trong process con

Khi chạy scripts qua npm, package manager thường thêm đường dẫn thích hợp (như `node_modules/.bin`) vào `PATH` của **script process**. Do đó, một command có thể chạy bên trong `npm run` nhưng không chạy khi gõ trực tiếp ở terminal.

Đây là một ví dụ điển hình của **môi trường child process riêng**, không phải bằng chứng executable được cài toàn hệ thống.

## 10. Ruby, Perl, Go và Rust: đừng gom mọi đường dẫn vào PATH

### 10.1. Ruby

Ruby dùng đường tìm load path (`$LOAD_PATH`) và có thể xét `RUBYLIB`; RubyGems/Bundler thêm lớp quản lý package/version của riêng chúng.

```bash
# Chi khi Ruby da co san.
ruby -e 'puts $LOAD_PATH'
```

Một lỗi `require` có thể liên quan gem environment, không phải `ruby` executable PATH.

### 10.2. Perl

Perl dùng `@INC` và có thể xem `PERL5LIB` theo quy tắc interpreter:

```bash
# Chi khi Perl da co san.
perl -e 'print join("\n", @INC), "\n"'
```

`PERL5LIB` không tự cài Perl modules; nó chỉ ảnh hưởng nơi interpreter tìm mã theo điều kiện phù hợp.

### 10.3. Go

`GOPATH`, `GOMODCACHE`, `GOBIN`, `GOTOOLCHAIN` và Go workspaces có những tác dụng khác nhau theo phiên bản. Một project Go modules hiện đại không đơn giản giải quyết mọi import bằng cách đổi `GOPATH`.

```bash
# Chi khi Go da cai.
go env GOPATH GOMODCACHE GOBIN
```

Đừng nhầm nơi **cài executable** (`GOBIN`, `$GOPATH/bin` theo quy tắc tương ứng) với nơi **tìm dependency module**.

### 10.4. Rust

`CARGO_HOME`, `RUSTUP_HOME` và `PATH` tới Cargo binaries/toolchain shims khác nhau:

- `CARGO_HOME`: vùng dữ liệu/cache/config và binary cài qua Cargo theo cơ chế phù hợp.
- `RUSTUP_HOME`: dữ liệu/quản lý toolchains của rustup.
- `PATH`: giúp shell tìm `cargo`, `rustc` hoặc shim.

Không tự suy rằng đặt `CARGO_HOME` là đủ để có `cargo` trong PATH, hoặc Cargo registry directory sẽ được OS loader dùng để tìm thư viện native.

## 11. Build-time search: header, library và package metadata

Trong C/C++ và những công cụ build native, có ít nhất ba công đoạn:

```mermaid
flowchart LR
    A["Source code"] -->|"compiler tìm headers"| B["Object files"]
    B -->|"linker tìm libs"| C["Executable"]
    C -->|"runtime loader tìm .so/.dylib/.dll"| D["Process chạy"]
    E["CPATH / -I"] -.-> A
    F["LIBRARY_PATH / -L"] -.-> B
    G["LD_LIBRARY_PATH / rpath / loader rules"] -.-> C
```

Sơ đồ đơn giản hóa toolchain; **đường tìm header**, **đường tìm khi link**, **đường tìm runtime** không tự đồng bộ.

### 11.1. `CPATH` và option `-I`

Trong GCC, `CPATH` là một trong các biến liên quan nơi tìm header (cùng `C_INCLUDE_PATH`, `CPLUS_INCLUDE_PATH`, v.v. trong bối cảnh áp dụng). Compiler flags như `-I` có thể chỉ ra include directories cho lời gọi cụ thể.

Ví dụ dùng compiler nếu được cài:

```bash
printf 'CPATH=%s\n' "${CPATH-}"
```

Không cần export `CPATH` global để build một dự án nếu build system có cơ chế khai báo include dirs chính thức.

### 11.2. `LIBRARY_PATH` và `-L` lúc liên kết

Trong GCC, `LIBRARY_PATH` có thể ảnh hưởng tìm thư viện khi link; `-L` truyền thư mục cho linker theo quy tắc command. Đây **không phải** `LD_LIBRARY_PATH` của Linux runtime loader.

Ví dụ lỗi build:

```text
ld: cannot find -lexample
```

thường yêu cầu kiểm tra **linker search path, filename thư viện và bản thư viện/kiến trúc phù hợp**, không phải chỉ đổi loader environment khi chạy ứng dụng.

### 11.3. `PKG_CONFIG_PATH` tìm metadata `.pc`

`pkg-config` dùng các file metadata `.pc` để cung cấp compiler/linker flags theo package. `PKG_CONFIG_PATH` bổ sung nơi tìm `.pc` trong nhiều môi trường.

```bash
printf 'PKG_CONFIG_PATH=%s\n' "${PKG_CONFIG_PATH-}"
```

Một thư mục `.pc` **không phải** thư mục chứa `.so` mà runtime loader sẽ tự tìm. Một tệp `.pc` có thể mô tả đường include/lib, dependency và version, nhưng không xác minh chúng thực sự hợp lệ lúc chạy.

### 11.4. `CMAKE_PREFIX_PATH` phục vụ CMake discovery

CMake có các lệnh như `find_package`/`find_library`, dùng nhiều loại hint và prefix theo cấu hình. `CMAKE_PREFIX_PATH` là một trong những cách cung cấp **installation prefixes** cho discovery.

```bash
printf 'CMAKE_PREFIX_PATH=%s\n' "${CMAKE_PREFIX_PATH-}"
```

Nó không có nghĩa “cứ đặt absolute path tới một DLL là runtime loader tìm được”. Trong CMake còn có cache, toolchain files, sysroot và policy có thể chi phối kết quả.

### 11.5. Cách nhận diện lỗi ở đúng giai đoạn

| Lỗi | Giai đoạn nghi ngờ | Nên kiểm tra |
| --- | --- | --- |
| `fatal error: foo.h: No such file or directory` | Compiler/preprocessor. | Include dirs, `-I`, `CPATH`, dependency dev package. |
| `cannot find -lfoo` | Linker. | `-L`, `LIBRARY_PATH`, tên file phù hợp, architecture. |
| `undefined reference to ...` | Linker, symbol/dependency. | ABI, flags, thứ tự libraries, version. |
| `libfoo.so: cannot open shared object file` | Dynamic loader lúc chạy. | Loader rules, rpath/runpath, thư viện thực, architecture. |
| `ImportError`/`ModuleNotFoundError` | Interpreter/module resolver. | Python executable, `sys.path`, venv, dependency. |
| `ModuleNotFound` trong PowerShell | PS module resolver hoặc import path. | `PSModulePath`, module version, OS/.NET compatibility. |

Đọc **thông báo đầy đủ và bước nào thất bại** trước khi chọn biến môi trường để sửa.

## 12. Runtime loader trên Linux: `LD_LIBRARY_PATH` và rpath/runpath

Trên Linux dùng ELF dynamic linking, một executable có thể phụ thuộc các shared libraries `.so`. **Dynamic loader** cần tìm đúng thư viện, version và architecture theo quy tắc hệ thống.

Các nguồn thông thường có thể gồm:

- Thông tin `DT_NEEDED`, `DT_RPATH`, `DT_RUNPATH` trong executable/shared objects.
- Cache của loader và trusted/system library directories.
- `LD_LIBRARY_PATH` trong những điều kiện được cho phép.
- Những quy tắc phụ thuộc libc, loader, hệ thống và secure-execution mode.

**Thứ tự chính xác không đơn giản là “PATH rồi LD_LIBRARY_PATH rồi /usr/lib”**. Trên glibc ELF, `DT_RPATH` so với `DT_RUNPATH`, phạm vi dependency và secure mode tạo khác biệt. Phải kiểm tra loader/platform cụ thể khi debug.

### 12.1. `LD_LIBRARY_PATH` không phải `LIBRARY_PATH`

| Biến | Thời điểm | Ai xét? |
| --- | --- | --- |
| `LIBRARY_PATH` | **Build/link** trong toolchain GCC thích hợp. | Compiler/linker driver. |
| `LD_LIBRARY_PATH` | **Runtime dynamic loading** trên nhiều hệ Linux/ELF. | Dynamic loader, khi được phép. |

Một chương trình link thành công nhờ `-L`/`LIBRARY_PATH` vẫn có thể không tìm được `.so` lúc chạy. Ngược lại, đổi `LD_LIBRARY_PATH` không làm compiler tự tìm được header.

### 12.2. Thử PATH runtime chỉ trong một invocation

Bash:

```bash
# Chi minh hoa; khong goi executable chua duoc xac minh.
# LD_LIBRARY_PATH="$HOME/private-libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
#   ./my-program
```

Nếu thư viện trong `$HOME/private-libs` **không đáng tin**, đặt nó trước các thư viện chuẩn có thể khiến process nạp mã độc. Chỉ dùng với binary và library directory do mình quản lý, đã xác minh và đúng architecture/version.

### 12.3. Kiểm tra dependency mà không sửa hệ thống

Trên nhiều Linux có `readelf` và `ldd`:

```bash
# Chi tren binary tin cay duoc phep kiem tra.
# readelf -d -- ./my-program
# ldd -- ./my-program
```

`readelf -d` quan sát dynamic section khi tool hỗ trợ. `ldd` cho biết dependency theo môi trường loader, nhưng **không nên dùng `ldd` với executable không tin cậy**: trong một số môi trường/phiên bản, nó có rủi ro thực thi hoặc phụ thuộc loader trong quá trình kiểm tra. Với binary chưa tin cậy, ưu tiên công cụ phân tích metadata không chạy chương trình và quy trình security phù hợp.

`readelf`, `ldd` không bắt buộc được cài ở mọi hệ, nhất là container tối giản.

### 12.4. Rpath và runpath

Khi link, ứng dụng có thể lưu **đường dẫn tìm runtime** trong metadata ELF, ví dụ `RPATH`/`RUNPATH` với các quy tắc được loader hỗ trợ. Biến đặc biệt như `$ORIGIN` có thể biểu diễn thư mục chứa object theo cơ chế ELF loader; quoting phải bảo đảm shell **không mở rộng `$ORIGIN` sớm**.

Một package self-contained có thể dùng runtime path gắn với vị trí binary để không phụ thuộc `LD_LIBRARY_PATH` toàn hệ thống. Nhưng tính portable, security và priority giữa `RUNPATH`/`RPATH` phải được kiểm thử theo hệ và loader.

### 12.5. Secure-execution và biến loader

Các môi trường thực thi có đặc quyền hoặc security-sensitive, ví dụ một số chương trình setuid/setgid, có thể **bỏ qua hoặc vô hiệu hóa** `LD_LIBRARY_PATH` và các biến loader khác. Đây là một lớp bảo vệ để tránh nạp thư viện từ vị trí không tin cậy.

**Không tìm cách vượt qua secure-execution restrictions** khi đang debug dependency. Cần sửa packaging, cài thư viện đúng cơ chế hoặc tham vấn quản trị viên.

## 13. macOS: `DYLD_*` và giới hạn bảo vệ hệ thống

Trên macOS, dynamic loader thường là **dyld**. Một số môi trường có biến như:

- `DYLD_LIBRARY_PATH`
- `DYLD_FALLBACK_LIBRARY_PATH`
- `DYLD_FRAMEWORK_PATH`

Nhưng **đừng xem chúng là phiên bản tương đương trực tiếp của Linux `LD_LIBRARY_PATH`**. macOS dùng cơ chế liên quan install names, `@rpath`, `@loader_path`, `@executable_path`, framework search và các hạn chế bảo mật.

### 13.1. System Integrity Protection (SIP) và protected processes

Trên macOS có System Integrity Protection và các quy tắc bảo vệ process. Những biến `DYLD_*` có thể **không được truyền qua**, **không có tác dụng** hoặc bị hạn chế khi chạy qua protected/system binaries theo tình huống.

Vì vậy, một lệnh đặt `DYLD_LIBRARY_PATH` trong shell không đủ chứng minh binary được dyld nạp thư viện như ý. Không khuyến nghị tắt SIP để thử thư viện.

### 13.2. Kiểm tra library metadata bằng công cụ phù hợp

Trong môi trường có toolchain macOS phù hợp:

```bash
# Chi danh cho binary tin cay.
# otool -L ./my-program
```

Kết quả cho biết những library references, **không có nghĩa** mọi đường dẫn đã có thể đọc/nạp tại runtime. Kiểm tra architecture, signing, sandbox, install names và runtime policy khi cần.

### 13.3. Ưu tiên packaging đúng thay vì biến loader toàn cục

Một ứng dụng macOS chuẩn thường cần phân phối framework/dylib theo quy tắc package/bundle, rpath/install names và code signing phù hợp. Thiết lập `DYLD_*` rộng cho mọi tiến trình vừa không đáng tin vừa có thể bị chính hệ điều hành bỏ qua.

## 14. Windows DLL: PATH chỉ là một phần của loader rules

Trên Windows, executable `.exe` có thể phụ thuộc DLL. Windows DLL loader có **quy tắc tìm kiếm riêng**, liên quan các yếu tố như:

- DLL đã nạp, KnownDLLs và một số cơ chế đặc biệt.
- Thư mục ứng dụng, system directories và current directory theo chế độ search.
- API load DLL, `LoadLibraryEx`, `SetDefaultDllDirectories`, `AddDllDirectory` và flags.
- **Safe DLL search mode**, packaged applications, activation contexts/manifests và policy.
- PATH trong những **trường hợp cụ thể** của DLL search order.

**Không khẳng định mọi DLL luôn được tìm từ PATH trước**, cũng không khẳng định Windows loader tìm DLL giống `where.exe`.

### 14.1. `where app.exe` không kiểm tra dependency DLL

CMD:

```bat
where app.exe
```

chỉ giúp tìm **file executable theo quy tắc công cụ**, không đảm bảo DLL, architecture hoặc application policy thỏa mãn.

Ngay cả nếu `app.exe` được tìm thấy, nó có thể thất bại khi nạp library; cần xem thông báo lỗi, event logs hoặc tools chẩn đoán phù hợp theo policy.

### 14.2. Rủi ro DLL search-order hijacking

Nếu ứng dụng tìm DLL từ một thư mục mà người khác ghi được, một DLL độc hại **cùng tên** có thể bị nạp tùy điều kiện và search order. Nâng quyền cho executable hoặc đặt thư mục không tin cậy vào PATH có thể làm nguy cơ tăng.

Biện pháp thiết kế tốt thường gồm:

- Cài DLL vào vị trí ứng dụng kiểm soát và có ACL đúng.
- Sử dụng **absolute path hoặc directory-restricted loading API** khi phù hợp.
- Phân quyền thư mục cài đặt chống ghi bởi tài khoản không tin cậy.
- Không thêm arbitrary writable directories vào PATH toàn máy.
- Kiểm tra kiến trúc, chữ ký, provenance và version của DLL theo chính sách.

### 14.3. PowerShell và native DLL

Một module PowerShell có thể import thành công phần script nhưng thất bại khi gọi một compiled cmdlet do thiếu native DLL. **`PSModulePath` không giải quyết trực tiếp DLL loader path**. Cần phân biệt module discovery với dependency loading trong cùng một lỗi.

## 15. `EDITOR`, `VISUAL`, `PAGER`: chọn chương trình hỗ trợ

Một số công cụ dòng lệnh cần mở editor hoặc pager. Trên Unix, các biến phổ biến:

| Biến | Mục đích thường gặp | Lưu ý |
| --- | --- | --- |
| `EDITOR` | Chọn text editor mặc định cho ứng dụng có hỗ trợ. | Ứng dụng khác nhau có priority/cách parse command khác nhau. |
| `VISUAL` | Chọn editor cho tương tác trực quan trong một số ứng dụng. | Không phải mọi chương trình đều đọc. |
| `PAGER` | Chọn chương trình hiển thị nhiều trang của output. | Một số ứng dụng ưu tiên biến riêng của chúng. |
| `BROWSER` | Có thể được công cụ dùng để chọn browser/launcher theo hệ. | Không phải chuẩn thống nhất cho mọi app. |
| `GIT_EDITOR` | Editor mà Git có thể dùng theo quy tắc ưu tiên. | Git config và lệnh cụ thể có thể thay ưu tiên. |
| `GIT_PAGER` | Pager mà Git có thể dùng. | `core.pager`, flags và environment có thể thay. |

### 15.1. Biến helper có thể chứa command string, không chỉ path

Có ứng dụng mong `EDITOR` chỉ là tên executable; ứng dụng khác có thể parse cả string gồm options hoặc chạy thông qua shell. **Không có một ngữ nghĩa quoting thống nhất** cho mọi biến helper.

Ví dụ cú pháp mang tính mô tả:

```bash
# Khong dung mo file thuc neu chua biet cong cu nao doc bien.
# EDITOR=vi some-tool edit
```

Nếu một biến helper được lấy từ input không tin cậy và ứng dụng đưa nó qua shell parser, có thể hình thành **command injection**. Hãy dùng cấu hình helper được kiểm soát; ưu tiên đường dẫn executable tin cậy và cách truyền tham số rõ ràng do ứng dụng hỗ trợ.

### 15.2. `PAGER` có thể gây khác biệt trong CI

Một lệnh tương tác có thể chờ pager nhận input, khiến job CI tưởng bị treo. Trong automation, hãy dùng **option non-interactive/no-pager được chính ứng dụng hỗ trợ** (ví dụ một số Git commands có `--no-pager`) thay vì giả định `PAGER=cat` sẽ luôn được mọi tool hiểu.

Không in secret qua pager hoặc terminal logs. Tránh dùng editor/pager bất ngờ từ profile cá nhân trong CI.

## 16. Git và SSH helpers: biến chọn executable nhạy cảm

Git có thể gọi những chương trình ngoài như SSH, text editor, pager, diff/merge tools và credential helpers. Một số biến liên quan:

- `GIT_SSH`
- `GIT_SSH_COMMAND`
- `GIT_EDITOR`
- `GIT_PAGER`
- `GIT_ASKPASS`
- `SSH_ASKPASS`
- `GIT_CONFIG_*` theo các phiên bản và tình huống hỗ trợ.

### 16.1. `GIT_SSH` khác `GIT_SSH_COMMAND`

Theo cơ chế Git hỗ trợ:

- `GIT_SSH` thường dùng để chọn executable SSH thay thế theo quy tắc gọi của Git.
- `GIT_SSH_COMMAND` cho phép một **command** có thể chứa arguments; cách xử lý shell parsing của biến này có ý nghĩa bảo mật và khác đơn thuần một executable path.

**Không dùng giá trị `GIT_SSH_COMMAND` do người dùng không tin cậy cung cấp**, vì dữ liệu có thể bị xem là câu lệnh cần thực thi.

### 16.2. Chẩn đoán command helper không cần kết nối mạng

Có thể quan sát **tên biến đã được đặt hay chưa** mà không in secret:

Bash:

```bash
for name in EDITOR VISUAL PAGER GIT_EDITOR GIT_PAGER GIT_SSH GIT_SSH_COMMAND; do
  if [ "${!name+x}" = x ]; then
    printf '%s is set\n' "$name"
  else
    printf '%s is unset\n' "$name"
  fi
done
```

Đoạn này dùng **indirect expansion của Bash**, không phải sh POSIX chung. Nó không in nội dung biến, phù hợp hơn khi giá trị có path nội bộ hoặc argument nhạy cảm.

PowerShell:

```powershell
'EDITOR','VISUAL','PAGER','GIT_EDITOR','GIT_SSH_COMMAND' |
    ForEach-Object {
        $entry = Get-Item -LiteralPath ("Env:" + $_) `
            -ErrorAction SilentlyContinue

        [pscustomobject]@{
            Name = $_
            Set  = ($null -ne $entry)
        }
    }
```

Đây là phép đọc metadata environment hiện tại. Trong PowerShell, tránh in toàn bộ `Get-ChildItem Env:` lên log khi có thể chứa token.

### 16.3. Credential helper không phải biến PATH chung

Một Git credential helper có thể được chọn qua Git configuration và có khả năng truy cập credential theo policy. Không “sửa” authentication bằng cách tùy tiện thay `PATH`, `GIT_ASKPASS` hoặc chạy helper tải từ nguồn lạ.

Khi lỗi có liên quan authentication, tách: **program lookup**, **network/SSH connectivity**, **credential availability** và **authorization**. Mỗi lớp có diagnostic khác nhau.

## 17. Cấu hình dependency nên ở phạm vi dự án

Một bản sửa nhanh như:

```bash
export PYTHONPATH="/some/global/folder:$PYTHONPATH"
```

có thể hoạt động trong một terminal nhưng tạo tác dụng phụ lên mọi chương trình Python do shell đó khởi chạy. Nếu directory chứa code không tin cậy, còn có nguy cơ import code ngoài ý muốn.

Thứ tự lựa chọn thường hợp lý:

1. **Cấu hình chính thức của dự án/tool**: lockfile, manifest, virtual environment, workspace, project files.
2. **Option riêng cho invocation**: `java -cp`, `gcc -I/-L`, Python interpreter trong venv.
3. **Biến environment theo job/process**: khi tool thực sự định nghĩa hợp đồng tương ứng.
4. **Cấu hình persistent User/Machine**: chỉ khi có yêu cầu vận hành rõ, owner và quy trình rollout/rollback.

### 17.1. Đặt compiler/runtime version rõ

Nếu một dự án cần Python 3.x hay JDK version cụ thể, không chỉ kiểm tra có tên `python`/`java` trong PATH. Cần kiểm tra:

- Executable thực được gọi.
- Version của runtime.
- Package/module dependency đang được nạp.
- Native architecture/ABI.
- Host OS và working directory.
- Environment variables và config tool.

**Version manager** có thể đặt shims vào PATH; điều đó không làm mất yêu cầu kiểm tra binary được chọn trong CI/production.

### 17.2. Biến môi trường không thay thế lockfile

`PYTHONPATH`, `NODE_PATH` hoặc `PSModulePath` chỉ ảnh hưởng **nơi tìm**, không ghi lại chính xác dependency version, checksum, source và build compatibility.

Đối với reproducibility, dùng công cụ quản lý dependency chính thức, lockfiles/artifacts đã kiểm tra, pin engine và test từ môi trường sạch.

## 18. Ví dụ Bash: điều tra ba tầng mà không sửa hệ thống

Đoạn sau chỉ đọc environment và command availability, không cài package:

```bash
#!/usr/bin/env bash
set -u

printf 'Shell: %s\n' "${SHELL-unknown}"
printf 'PATH entries:\n'

IFS=':' read -r -a path_entries <<< "${PATH-}"
for directory in "${path_entries[@]}"; do
  printf '  %s\n' "$directory"
done

for executable in python3 git node; do
  if command -v "$executable" >/dev/null 2>&1; then
    printf '%s: found\n' "$executable"
  else
    printf '%s: missing\n' "$executable"
  fi
done

for name in PYTHONPATH LD_LIBRARY_PATH LIBRARY_PATH PKG_CONFIG_PATH; do
  if [ "${!name+x}" = x ]; then
    printf '%s: set\n' "$name"
  else
    printf '%s: unset\n' "$name"
  fi
done
```

### 18.1. Điểm đáng chú ý

- `command -v` chỉ kiểm tra tên command trong shell; **không chạy** executable.
- `PATH` được tách theo `:` vì đoạn ví dụ dành cho Unix-like.
- `IFS=:` được đặt **chỉ cho lệnh `read`** để tách PATH thành mảng; không đổi IFS của toàn shell.
- `SHELL` là một environment variable thường mô tả login shell, **không phải chứng cứ tuyệt đối** engine đang chạy script.
- Lặp qua `"${path_entries[@]}"` tránh việc shell lại phân tách hoặc mở rộng wildcard trong từng entry. Nhưng `read` theo dòng và array splitting vẫn **không phải parser lossless** cho mọi PATH (đặc biệt entry rỗng cuối, newline trong tên thư mục). Khi cần độ chính xác tuyệt đối, dùng giá trị raw và parser chuyên biệt.

### 18.2. Cách xem PATH mà không parse sai

Nếu cần quan sát giá trị raw:

```bash
printf 'PATH=%s\n' "$PATH"
```

Với dữ liệu path phức tạp, phải phân tích semantics đúng: trên Unix, **một entry rỗng** trong PATH có thể đại diện current directory trong những môi trường/shell phù hợp. Điều đó có rủi ro khi executable trong CWD bị thay thế.

Không coi PATH rỗng entry là vô hại; kiểm tra policy và quyền thư mục.

## 19. Ví dụ PowerShell: báo cáo môi trường công cụ dạng object

Một function chỉ đọc với PowerShell 5.1/7+ theo cú pháp dùng chung:

```powershell
function Get-ToolEnvironmentSummary {
    [CmdletBinding()]
    param()

    $python = Get-Command python -CommandType Application `
        -ErrorAction SilentlyContinue

    $git = Get-Command git -CommandType Application `
        -ErrorAction SilentlyContinue

    $psModulePathPresent = ($null -ne (
        Get-Item -LiteralPath Env:PSModulePath `
            -ErrorAction SilentlyContinue
    ))

    [pscustomobject]@{
        PowerShellVersion    = $PSVersionTable.PSVersion.ToString()
        Edition              = [string]$PSVersionTable.PSEdition
        PathSeparator        = [string][IO.Path]::PathSeparator
        HasPythonExecutable  = ($null -ne $python)
        HasGitExecutable     = ($null -ne $git)
        HasPSModulePath      = $psModulePathPresent
    }
}

Get-ToolEnvironmentSummary
```

Output là **object**, nên caller có thể tiếp tục:

```powershell
Get-ToolEnvironmentSummary |
    Select-Object PowerShellVersion, HasPythonExecutable, HasGitExecutable
```

Không đưa thông tin PATH/PSModulePath đầy đủ vào object theo mặc định để tránh vô tình lộ username, đường dẫn nội bộ hoặc vị trí chứa tool nhạy cảm. Function không tự import module hay chạy Python/Git; nó chỉ kiểm tra xem command có được tìm thấy không.

### 19.1. `Get-Command` không bảo đảm tool hoạt động

Python/Git có thể được tìm thấy nhưng:

- Launcher trỏ tới runtime đã bị gỡ.
- Không đủ quyền chạy file.
- Thiếu native dependency/DLL.
- Binary sai architecture.
- Tool không kết nối được service/network.
- Tool chạy nhưng version không đúng.

Vì vậy các cột `HasPythonExecutable`/`HasGitExecutable` ở ví dụ chỉ có nghĩa **tên executable được tìm thấy theo command discovery**, không phải “dependency đã đạt kiểm thử”.

## 20. Bảng đối chiếu Bash, PowerShell và CMD

| Nhu cầu | Bash/Linux | PowerShell | CMD |
| --- | --- | --- | --- |
| Xem executable search path | `printf '%s\n' "$PATH"` | `$env:PATH` | `echo %PATH%` |
| Tìm command | `type -a tool`, `command -v tool` | `Get-Command tool -All` | `where tool` |
| Sửa PATH trong shell hiện tại | `export PATH="dir:$PATH"` | `$env:PATH = 'dir' + [IO.Path]::PathSeparator + $env:PATH` | `set "PATH=dir;%PATH%"` |
| Sửa PATH chỉ trong subprocess | `PATH="dir:$PATH" command` | Process scope + `try/finally`, hoặc launcher riêng | `setlocal` + `set PATH` trong batch |
| Tìm Python modules | Python `sys.path`, `PYTHONPATH`, venv | Python interpreter được gọi từ PowerShell vẫn có `sys.path` riêng | Python interpreter được gọi từ CMD vẫn có `sys.path` riêng |
| Tìm PowerShell modules | Không phải tính năng của Bash | `PSModulePath`, `Get-Module -ListAvailable` | Không phải tính năng của CMD |
| Tìm Linux shared libs | Loader/`LD_LIBRARY_PATH`, rpath | Vẫn theo OS loader nếu PowerShell gọi native Linux | Không áp dụng trực tiếp cho CMD Windows |
| Tìm Windows DLL | Không áp dụng trong Bash Linux thuần | Windows DLL loader rules | Windows DLL loader rules |
| Chọn editor/pager | `EDITOR`, `VISUAL`, `PAGER` khi app dùng | Các biến tương ứng nếu app có hỗ trợ | Các biến tương ứng nếu app có hỗ trợ |
| Mã lỗi native | `$?` sát invocation, `PIPESTATUS` khi cần | `$LASTEXITCODE` sát native command | `%ERRORLEVEL%`, `if errorlevel N` theo ngưỡng |
| Giới hạn thay đổi | Subshell `(...)` hoặc `NAME=... command` | Process env, child riêng và restore | `setlocal`/`endlocal` |

**Chú ý:** PowerShell chạy trên Windows và PowerShell chạy trên Linux có cùng cú pháp `$env:` nhưng loader, PATH separator, filesystem và các biến hỗ trợ hệ điều hành vẫn khác.

## 21. Quy trình chẩn đoán khi công cụ “không tìm thấy”

### Bước 1 — Xác định lỗi chính xác

Ghi lại command, stderr, exit status và **lệnh đang chạy ở bước nào**.

| Thông báo | Lớp nghi ngờ đầu tiên |
| --- | --- |
| `command not found` | Shell command lookup/PATH/builtin/alias. |
| `ModuleNotFoundError` | Python interpreter/sys.path/venv/package. |
| `Import-Module ... could not be loaded` | PowerShell module search, dependencies, policy. |
| `ClassNotFoundException` | Java classpath/module path/dependency. |
| `ERR_MODULE_NOT_FOUND` | Node resolver/package exports/path. |
| `cannot find -l...` | Native build linker search. |
| `error while loading shared libraries` | Native runtime dynamic loader. |
| `DLL not found` / load failure | Windows loader/ABI/architecture/policy. |
| `permission denied` | Filesystem permissions, interpreter, loader/mount/policy. |

Không tự động sửa PATH chỉ vì thông báo có chữ “not found”.

### Bước 2 — Xác minh process và shell

Kiểm tra:

- CWD ở process đang lỗi.
- User/nhóm hoặc Windows token.
- Shell đang parse command (Bash, CMD, PowerShell).
- Environment nhận từ launcher.
- Container/venv/toolchain version.
- CI agent/service account.

Không dùng PATH từ terminal phát triển để suy về service đã chạy.

### Bước 3 — Kiểm tra executable

Dùng `Get-Command -All`, `type -a`, `where` theo shell. Nếu cần version, chỉ chạy executable **đã xác minh nguồn và được phép thực thi**, với option chỉ đọc như `--version` khi tool hỗ trợ.

### Bước 4 — Kiểm tra resolver đúng loại

- Python: `sys.executable`, `sys.path`, venv.
- PowerShell: module name/path/edition.
- Java: `-cp`, module path, JDK.
- Node: importer/package layout/CommonJS vs ESM.
- Compiler/linker: include dirs, `-L`, `.pc`, CMake.
- Runtime loader: library references, rpath/DLL search and security policy.

### Bước 5 — Xác định phạm vi sửa

Chọn configuration **project/invocation** trước. Nếu bắt buộc sửa machine-wide env/registry, cần owner và quy trình triển khai, rollback cùng kiểm tra trên tiến trình mới.

### Bước 6 — Kiểm thử từ môi trường sạch

Chạy cùng shell, cùng runtime, cùng filesystem layout, cùng account và cùng dependency versions mà CI/production sẽ dùng. Test cả trường hợp **không có dependency** để bảo đảm lỗi được báo rõ, không fallback sang tool không tin cậy.

## 22. Rủi ro search-path hijacking

Search path là một phần của **ranh giới tin cậy**. Kẻ tấn công hoặc một tool khác có thể lợi dụng những thư mục đứng trước vị trí chính thống trong search order.

### 22.1. Executable hijacking

Nếu PATH có thư mục writable bởi người không tin cậy, người đó có thể đặt executable trùng tên lệnh mà bạn định gọi. Khi script chạy bằng quyền cao hơn, hậu quả có thể nghiêm trọng.

**Biện pháp:** tránh untrusted PATH entries, gọi đường dẫn executable tin cậy và kiểm tra ACL/owner của thư mục.

### 22.2. Module import hijacking

Nếu `PYTHONPATH`, `PSModulePath` hoặc module resolver nhìn thấy source do người khác ghi được, việc `import` có thể chạy **code độc hại**. Đây không phải thao tác đọc thụ động.

**Biện pháp:** dùng dependency có provenance/version/lockfile rõ, không import từ workspace hoặc folder writable không kiểm soát trong tác vụ đặc quyền.

### 22.3. DLL/shared library hijacking

`LD_LIBRARY_PATH`, Windows DLL search order hoặc rpath sai có thể khiến chương trình nạp library không mong muốn. Các directory library nên được kiểm soát, với policy loader/packaging phù hợp.

### 22.4. Helper command hijacking

`EDITOR`, `GIT_EDITOR`, `GIT_SSH_COMMAND`, `PAGER` hoặc cấu hình helper chứa đường dẫn tới mã không tin cậy có thể khiến ứng dụng chạy chương trình khác dù bạn chỉ muốn “mở editor” hay “fetch Git”.

**Biện pháp:** quản lý cấu hình helper, tránh command strings động từ input, không log token, xác minh helper trước khi cấp credentials.

### 22.5. CWD và đường dẫn rỗng

Một PATH entry rỗng hoặc `.` trong nhiều môi trường Unix có thể làm current directory được xét khi tìm executable. Nếu người dùng vô tình làm việc trong directory không tin cậy, command lookup có thể chọn chương trình giả.

**Không đưa `.` vào đầu PATH** cho automation có quyền nhạy cảm.

## 23. Những cấu hình cần tránh sửa tùy tiện

| Đề xuất nhanh | Vì sao nguy hiểm/không đủ | Thay bằng |
| --- | --- | --- |
| Thêm mọi thư mục dependency vào PATH | Nhầm executable/module/library, shadowing. | Chọn resolver theo loại dependency. |
| `chmod -R 777` project folder | Phá quyền, mở đường thay executable/module. | Sửa quyền chính xác, least privilege. |
| Thêm folder không tin cậy vào `PYTHONPATH` | Python có thể import/thi hành mã từ folder. | Venv và package được quản lý. |
| Set `LD_LIBRARY_PATH` toàn hệ thống | Có thể thay libraries của nhiều ứng dụng; conflict/ABI/hijack. | Packaging/rpath, invocation-scoped, test. |
| Dùng `DYLD_*` để vượt policy macOS | Có thể không có tác dụng vì SIP/protected process; mất an toàn. | Cấu hình package/install name được hỗ trợ. |
| `setx PATH ...` không kiểm tra | Có thể gây expansion/truncation và không cập nhật shell hiện tại. | Sửa trong process hoặc quy trình cấu hình có backup. |
| Đặt `NODE_PATH` để sửa mọi ESM import | Không đúng cơ chế module ESM. | Đúng package layout/import mapping. |
| Import mọi module trong PSModulePath | Thực thi mã và tạo shadowing. | Chỉ import module có trust rõ, version phù hợp. |
| Đọc file `.pc` rồi coi dependency đã hoạt động | Metadata có thể stale, native loader vẫn thiếu lib. | Test build/link/runtime độc lập. |
| Dùng một `JAVA_HOME` rồi giả định `java` trên PATH khớp | Launcher/build tool có thể chọn JDK khác. | Xác minh toolchain được chọn ở từng bước. |
| Dump `env`/`Get-ChildItem Env:` trong CI | Có thể lộ token/credential. | Chỉ log tên biến và metadata đã che. |
| Dùng `Invoke-Expression` với biến helper | Re-parse dữ liệu thành PowerShell code. | Call operator và argument list tin cậy. |

## 24. Case study: build được nhưng runtime báo thiếu thư viện

Giả sử CI build C/C++ xong, nhưng khi chạy app Linux nhận:

```text
./app: error while loading shared libraries: libwidget.so: cannot open shared object file
```

Một người thử:

```bash
export PATH="/opt/widget/lib:$PATH"
```

rồi thất vọng vì lỗi không đổi.

### 24.1. Vì sao PATH không giải quyết?

`PATH` giúp shell tìm **`app` executable** (nếu gọi qua tên). Lỗi đang nói **runtime loader** không tìm được thư viện `libwidget.so`.

Các câu hỏi cần trả lời:

1. File `.so` có thật trong package không?
2. Loader đang tìm theo **RPATH/RUNPATH** hoặc default directories nào?
3. Library version/SONAME có khớp yêu cầu?
4. Architecture và ABI có tương thích?
5. Library nằm trong folder có quyền đọc/traverse không?
6. Đây là container image khác build stage không?
7. Loader có đang bỏ qua `LD_LIBRARY_PATH` vì secure-execution không?
8. Có dependency gián tiếp nào cũng thiếu?

### 24.2. Hướng sửa bền vững

Thường là đưa shared library đúng version vào **runtime artifact** và cấu hình loader theo cơ chế packaging được hỗ trợ, thay vì thêm library directory vào global PATH.

Nếu cần thử ngắn hạn, dùng `LD_LIBRARY_PATH` **chỉ cho invocation** với thư mục đã xác minh, không chạy privileged, không đổi toàn hệ thống. Sau đó viết regression test trên runtime image sạch.

## 25. Case study: CLI đúng nhưng Python `import` sai

Một máy có:

```text
python --version          -> Python 3.x
python -c 'import tools'  -> ModuleNotFoundError
```

Không nên ngay lập tức đặt:

```text
PATH=/source/of/tools:...
```

vì PATH là đường tìm executable, không phải Python import resolver.

### 25.1. Quy trình đúng

1. Xem `sys.executable` để biết interpreter.
2. Xem `sys.path` để biết module search path.
3. Kiểm tra venv active và project dependency.
4. Kiểm tra package thực có được cài vào môi trường đó.
5. Kiểm tra version, tên package và module export.
6. Kiểm tra CWD/script path có gây shadowing không.
7. Xác nhận IDE, CI, shell dùng **cùng interpreter**.
8. Fix qua venv/package configuration có thể tái tạo.

**Tránh** `PYTHONPATH` global vì có thể sửa lỗi của một project nhưng phá import của project khác.

## 26. Case study: PowerShell tìm executable nhưng không tìm module

Trên Windows:

```powershell
Get-Command git -All
Get-Module -ListAvailable | Select-Object -First 10
```

Git được tìm thấy nhưng một module PowerShell riêng không có trong danh sách. Có thể giải thích:

- `git.exe` được tìm qua `PATH`.
- Module được tìm qua `PSModulePath`.
- Module chưa cài hoặc đặt sai folder layout.
- PowerShell đang chạy Windows PowerShell 5.1 thay vì PowerShell 7+, hoặc ngược lại.
- Module có dependency không tương thích ngay cả khi đã được tìm thấy.

Cách đúng là xác định **engine**, **module manifest**, **thư mục được PowerShell search**, version và quyền; không thêm module folder vào PATH rồi kết luận xong.

## 27. Đầu ra, logging và exit status cần kiểm chứng riêng

Một job có thể tìm đúng executable/module nhưng vẫn thất bại vì:

- File output không có quyền ghi.
- Native process trả exit code nonzero.
- Helper editor/pager chờ input từ terminal không tồn tại.
- Thư viện native đúng tên nhưng ABI sai.
- Module có thể import nhưng runtime method không hỗ trợ.
- PATH có wrapper script trả `0` dù child fail.
- CI có current directory khác, nên relative path sai.

### 27.1. Bash và status

```bash
if command -v mytool >/dev/null 2>&1; then
  printf 'Name is discoverable\n'
else
  printf 'Name is unavailable\n'
fi
```

Đây là kiểm tra **discoverability**, không phải test tool hoạt động. Khi chạy tool thật, phải kiểm tra **status ngay tại lời gọi** và semantics exit code theo tài liệu.

### 27.2. PowerShell và `$LASTEXITCODE`

```powershell
# Chi chay native executable da xac minh.
# & $exe @arguments
# $code = $LASTEXITCODE
```

`$LASTEXITCODE` phản ánh status native executable gần nhất theo quy tắc PowerShell; cmdlet có mô hình terminating/non-terminating errors và `try/catch` riêng.

### 27.3. CMD và `ERRORLEVEL`

```bat
rem Chi minh hoa cau truc.
rem call "trusted-helper.cmd"
rem set "CODE=%ERRORLEVEL%"
```

Với batch-to-batch cần `call` nếu muốn quay về caller. `if errorlevel N` là **kiểm tra ngưỡng >=N**, không phải bằng N; phải lưu và phân loại status theo hợp đồng cụ thể.

## 28. Quy trình triển khai biến công cụ có kiểm soát

Khi cần thay đổi thật trong môi trường doanh nghiệp, hãy làm theo chuỗi sau:

1. **Xác định lỗi đúng tầng**: executable, module, build dependency, runtime library hay helper.
2. **Xác định consumer**: Bash/PowerShell/CMD process, Python/Java/Node runtime, compiler, dynamic loader hoặc Git/SSH.
3. **Đọc tài liệu biến được consumer hỗ trợ**: cú pháp separator, quoting, version, path precedence.
4. **Kiểm tra nguồn thư mục**: ownership, ACL/permissions, provenance của executable/module/library.
5. **Chọn phạm vi nhỏ nhất**: một invocation/job trước; project config trước; persistent User/Machine khi bắt buộc.
6. **Backup giá trị ban đầu** nếu cần mutate môi trường ổn định.
7. **Kiểm tra không che bản khác**: resolved path và version trước/sau.
8. **Kiểm tra bảo mật**: không đưa CWD/temp/writable folder lên trước search path nhạy cảm.
9. **Test từ process mới** và từ identity của service/CI thực.
10. **Test import/build/link/runtime riêng**, vì thành công ở bước trước không đảm bảo bước sau.
11. **Quan sát exit code, stdout/stderr, encoding**; tránh log secret.
12. **Roll back** nếu có dependency conflict; không chỉ xóa một biến mà bỏ qua changes của launcher/toolchain.
13. **Ghi tài liệu và lock dependency versions** cho team.

**Cấu hình đúng là cấu hình tái tạo được**, không phụ thuộc một dòng `export` người phát triển gõ từ tháng trước.

## 29. Checklist chẩn đoán nhanh

- [ ] Đang tìm **command**, **module**, **build lib**, **runtime lib** hay **helper**?
- [ ] Process/CI runner/service nào thực sự gặp lỗi?
- [ ] Tên command có bị alias/function/shim che không?
- [ ] Executable được phân giải từ path nào, version nào?
- [ ] `PATH` có entry rỗng, `.` hoặc folder writable không tin cậy không?
- [ ] Dấu phân cách PATH theo OS có đúng không?
- [ ] Interpreter `sys.executable` hoặc PowerShell edition có đúng không?
- [ ] Virtualenv, site-packages, package lockfile có khớp không?
- [ ] `PSModulePath` hoặc language resolver đã kiểm tra chưa?
- [ ] `NODE_PATH` có đang được dùng sai cho ESM không?
- [ ] Java `CLASSPATH` khác native library search được phân biệt chưa?
- [ ] Compiler/linker `-I`/`-L` khác runtime loader path chưa?
- [ ] Loader có rpath/runpath, cache, ABI/architecture phù hợp không?
- [ ] Có `noexec`, ACL, SIP, secure-execution hoặc DLL search policy không?
- [ ] Helper như `EDITOR`/`GIT_SSH_COMMAND` có được chọn từ nguồn tin cậy không?
- [ ] Có process khác đã chạy từ trước nên chưa nhận environment mới không?
- [ ] Có thử trong job-scoped env trước khi sửa persistent config chưa?
- [ ] Có lộ credentials trong log environment/trace không?
- [ ] Exit code, output object và native stderr được kiểm tra chưa?
- [ ] Có cách rollback và test trên clean environment không?

## 30. Bài thực hành

### Bài A — Phân loại đường tìm

Cho năm lỗi:

1. `git: command not found`.
2. `ModuleNotFoundError: No module named 'teamutils'`.
3. `ld: cannot find -lwidget`.
4. `libwidget.so: cannot open shared object file`.
5. Một công cụ gọi nhầm text editor của người dùng.

Hãy phân loại lỗi thuộc executable, Python module, linker, runtime loader hay helper; nêu biến/cơ chế liên quan và lý do không thể sửa cả năm bằng PATH.

### Bài B — PATH trên ba hệ

Trong Bash, PowerShell và CMD, viết lệnh **chỉ đọc** để xem PATH và tìm một executable đã có. So sánh dấu `:` với `;` và cách shell xử lý alias/function/builtin.

### Bài C — Thử thay PATH không bền vững

Trong Bash, sử dụng subshell để thêm `$HOME/.local/bin` vào PATH khi directory tồn tại, chạy `command -v` cho một tool thử, rồi thoát. Vì sao PATH của shell cha không bị thay? Khi nào cần export?

### Bài D — Windows `PATHEXT`

Trong CMD trên máy test:

```bat
echo %PATHEXT%
where python
where python.exe
```

Vì sao `python` và `python.exe` có thể được phân giải khác? Tại sao `where` không cho biết alias/function của PowerShell?

### Bài E — Python interpreter và `PYTHONPATH`

Trong một môi trường Python được cài, xem `sys.executable` và `sys.path`. Giải thích tại sao `python` có trong PATH vẫn có thể báo `ModuleNotFoundError`. Khi nào nên dùng virtualenv thay vì `PYTHONPATH` global?

### Bài F — Python module shadowing

Một project có file `json.py` do người dùng tự tạo. Tại sao `import json` có thể chọn code không như mong đợi? Nêu nguy cơ nếu thư mục được đưa vào `PYTHONPATH` có thể bị sửa bởi người không tin cậy.

### Bài G — `PSModulePath` khác PATH

Trong PowerShell, đọc `$env:PSModulePath`, `Get-Module -ListAvailable`, `Get-Command git -All` nếu Git có cài. Giải thích vì sao thêm thư mục module vào PATH không đủ cho `Import-Module`.

### Bài H — Module có nhưng không chạy được

Một module PowerShell xuất hiện trong `Get-Module -ListAvailable` nhưng compiled cmdlet báo lỗi DLL. Hãy liệt kê các lớp cần kiểm tra: edition, .NET runtime, OS, native DLL loader, quyền và architecture.

### Bài I — Java `CLASSPATH` và `JAVA_HOME`

Cho các biến `PATH`, `CLASSPATH`, `JAVA_HOME` và `java.library.path`. Xác định cái nào chọn executable, classes/JARs, JDK cho tool và JNI native libs. Vì sao `ClassNotFoundException` khác `UnsatisfiedLinkError`?

### Bài J — Node CommonJS so với ESM

Một ứng dụng ESM import thất bại. Đồng nghiệp đề nghị `export NODE_PATH=...`. Vì sao đó không phải cách sửa chuẩn của ESM resolver? Nêu những thứ cần kiểm tra trong project package layout và `package.json`.

### Bài K — Build-time và runtime

Giải thích công dụng khác nhau của:

```text
CPATH
LIBRARY_PATH
PKG_CONFIG_PATH
CMAKE_PREFIX_PATH
LD_LIBRARY_PATH
```

Cho một chương trình compile/link xong nhưng lúc chạy báo thiếu `.so`, chọn tầng chẩn đoán nào trước?

### Bài L — Dynamic loader Linux

Một executable tin cậy có rpath/runpath và phụ thuộc `libfoo.so`. Vì sao thứ tự tìm không thể được mô tả bằng một câu “LD_LIBRARY_PATH luôn ưu tiên”? Giải thích ảnh hưởng của `DT_RPATH`/`DT_RUNPATH`, loader cache và secure-execution ở mức khái niệm.

### Bài M — macOS dyld

Tại sao biến `DYLD_LIBRARY_PATH` đôi khi không có hiệu lực qua protected system process trên macOS? Những cơ chế package/install name/rpath nào thường phù hợp hơn và vì sao không nên vô hiệu hóa SIP?

### Bài N — Windows DLL search

Một `.exe` tìm thấy qua `where` nhưng báo thiếu `.dll`. Vì sao `where.exe` chỉ kiểm tra command lookup chứ không kiểm tra DLL loader? Nêu rủi ro search-order hijacking nếu thêm thư mục writable vào PATH.

### Bài O — Editor, pager và SSH helper

So sánh `EDITOR`, `VISUAL`, `PAGER`, `GIT_EDITOR`, `GIT_SSH` và `GIT_SSH_COMMAND`. Vì sao một biến có thể chứa **command string** nguy hiểm hơn một đường dẫn executable duy nhất? Nêu cách quản lý helper an toàn trong CI.

### Bài P — Npm script tìm thấy tool nhưng terminal không

Một command chỉ chạy bên trong `npm run test`, không chạy khi gõ riêng ở terminal. Giải thích vai trò `node_modules/.bin` và PATH của process con. Vì sao không phải cứ thế thêm `.bin` của mọi project vào global PATH?

### Bài Q — Cùng tool, khác môi trường

Một dev terminal chạy được Python project, CI báo thiếu module. Hãy lập checklist: process environment, working directory, `sys.executable`, venv, `sys.path`, dependency lockfile, package install, interpreter version và identity của runner.

### Bài R — Rủi ro khi sửa search path

Đánh giá bốn đề xuất:

```text
1. PATH=.:/usr/bin:/bin
2. PYTHONPATH=/tmp/shared
3. LD_LIBRARY_PATH=/tmp/shared-libs
4. GIT_SSH_COMMAND=<input-tu-nguoi-dung>
```

Trong giả định các thư mục/input **không tin cậy**, chỉ ra cách executable/module/shared library/helper có thể bị thay thế, và nguyên tắc phòng tránh.

### Bài S — Thiết kế CI có kiểm chứng

Một job CI cần Java, Python và một native executable. Thiết kế các bước:

1. Pin runtime/toolchain versions.
2. Kiểm tra executable path/version.
3. Dùng môi trường Python dự án.
4. Chọn Java classpath/module path tường minh.
5. Build với include/lib metadata rõ.
6. Kiểm tra runtime native libraries và exit status.
7. Không lộ biến nhạy cảm trong log.
8. Test trong container/runner đúng môi trường triển khai.
9. Rollback nếu dependency thay đổi.

Vì sao chỉ in `PATH` hoặc `"Build succeeded"` không chứng minh job dùng đúng dependency?

### Bài T — Case study tổng hợp

Một nhóm nhận ba sự cố cùng ngày:

- PowerShell 7 không import được module, nhưng `git` vẫn gọi được.
- Linux binary tìm đúng file trong PATH nhưng thiếu `.so`.
- Git tự mở helper/editor sai trong CI.

Hãy lập **ba nhánh chẩn đoán riêng**, chỉ rõ consumer, biến/cơ chế tương ứng, cách quan sát an toàn, ranh giới tin cậy và phương án sửa **trong phạm vi nhỏ nhất**. Kết luận vì sao “chỉ thêm thư mục vào PATH” không thể là giải pháp thống nhất.

**Kết quả cần đạt:** người học phân biệt được **`PATH` tìm executable** với **`PYTHONPATH`/`PSModulePath`/`CLASSPATH` và resolver mô-đun**, **`CPATH`/`LIBRARY_PATH`/`PKG_CONFIG_PATH`/`CMAKE_PREFIX_PATH` ở build time**, **`LD_LIBRARY_PATH`/dyld/Windows DLL search order ở runtime**, và **`EDITOR`/`PAGER`/Git SSH helpers** khi ứng dụng chọn chương trình phụ trợ; đồng thời biết kiểm tra môi trường của đúng process, phân biệt Windows/Bash/PowerShell, giới hạn thay đổi trong project/job, bảo vệ search paths và xử lý lỗi theo đúng giai đoạn.
