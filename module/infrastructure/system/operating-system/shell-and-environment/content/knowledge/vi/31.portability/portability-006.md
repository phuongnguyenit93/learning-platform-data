# PowerShell trên Windows, Linux và macOS

Bạn viết một script PowerShell trên máy Windows, chạy thành công và commit vào repository. Trong CI Linux, script không tìm được một executable, ghi ra file với đường dẫn sai, rồi thất bại ở bước gọi một cmdlet Windows-only. Trên macOS, cùng script lại mở file có tên khác vì filesystem không phân biệt chữ hoa–thường như bạn tưởng. Cú pháp `Get-ChildItem`, `Where-Object`, `ForEach-Object` và `$env:NAME` trông giống nhau, nhưng **PowerShell chạy đa nền tảng không có nghĩa cả hệ điều hành và mọi công cụ xung quanh đều giống nhau**.

PowerShell 7+ (`pwsh`) là môi trường dòng lệnh và ngôn ngữ tự động hóa đa nền tảng. Windows PowerShell 5.1 (`powershell.exe`) là một sản phẩm/edition khác, gắn với Windows và .NET Framework. Giữa Windows, Linux và macOS, những khác biệt về shell, filesystem, environment, encoding, quyền, tiến trình, module và executable thực tế thường quan trọng hơn khác biệt cú pháp của một lệnh PowerShell.

Bài thuộc chương **Tính di động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là dùng thành thạo shell, đường dẫn, quoting, biến môi trường, I/O, pipeline, mã thoát, script và quản lý tiến trình để **thiết kế, chạy và kiểm chứng** cùng một quy trình PowerShell trên nhiều hệ. Nội dung phân biệt rõ *cú pháp portable*, *runtime portable*, *dữ liệu portable* và *dependency portable*.

> **Phạm vi an toàn:** tất cả lệnh minh họa mặc định chỉ đọc hoặc thay environment của process thử. Không chỉnh `PATH` toàn máy, registry, execution policy, ACL, profile, repository hay dịch vụ thật để thực hành. Lệnh cần quyền hoặc tạo file được ghi rõ nơi/thời điểm dùng và phải thực hiện trong workspace thử do bạn quản lý.

## 1. Cùng ngôn ngữ, khác môi trường thực thi

Một script PowerShell có thể dùng object pipeline giống nhau trên các hệ, nhưng khi ra khỏi runtime để truy cập filesystem hoặc executable native, nó chịu quy tắc của host.

```mermaid
flowchart TD
    A["Script .ps1"] --> B["PowerShell engine: parser, objects, cmdlets"]
    B --> C[".NET APIs và PowerShell providers"]
    B --> D["Native executable / subprocess"]
    C --> E["Windows / Linux / macOS OS APIs"]
    D --> E
    E --> F["Filesystem, accounts, locale, permissions, terminals"]
```

| Tầng | Thường giống nhau khi dùng PowerShell 7+ | Có thể khác giữa các hệ |
| --- | --- | --- |
| Parser | Biến `$x`, pipelines, `if`, `foreach`, functions, modules script. | Tính năng theo **phiên bản** engine, không chỉ OS. |
| PowerShell objects | `Select-Object`, `Where-Object`, `Sort-Object`, property access. | Dữ liệu object/cmdlet available và native output. |
| Built-in providers | `FileSystem`, `Environment` và provider phù hợp. | Đường dẫn, phân quyền, case sensitivity, registry provider. |
| Native commands | Call operator `&`, `$LASTEXITCODE`. | `.exe`/ELF/Mach-O, flags, command lookup, code page. |
| Modules | `Import-Module`, `Get-Module`. | Module chỉ chạy trên Windows, .NET/OS/architecture dependencies. |
| Script lifecycle | `-File`, `-NoProfile`, `exit`, exceptions. | Shebang, executable bit, execution policy, scheduler. |
| Text and bytes | `string`, `[byte[]]`, .NET APIs. | Encoding mặc định của tool native, line endings, locale. |

**Tiêu chí portable không phải “script chạy được ở máy tác giả” mà là “đường dữ liệu và dependency có hợp đồng rõ trên từng hệ được hỗ trợ”.**

## 2. Windows PowerShell 5.1 khác PowerShell 7+

Từ “PowerShell” thường chỉ ít nhất hai thế hệ khác nhau:

| Đặc tính | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| Executable thường gặp | `powershell.exe` | `pwsh` / `pwsh.exe` theo OS. |
| Hệ điều hành | Windows. | Windows, Linux, macOS trong các bản được hỗ trợ. |
| Runtime nền | .NET Framework. | .NET hiện đại theo phiên bản. |
| `$PSVersionTable.PSEdition` | Thường `Desktop`. | Thường `Core`. |
| `$IsWindows`, `$IsLinux`, `$IsMacOS` | Không phải automatic variables chuẩn của 5.1. | Có cho phân nhánh platform. |
| Encoding file text mặc định | Nhiều cmdlet dùng UTF-16LE hoặc ANSI tùy lệnh; thiếu nhất quán. | Nhiều cmdlet dùng UTF-8 không BOM theo mặc định. |
| Native argument passing | Cơ chế legacy. | Có cải tiến, đặc biệt PowerShell 7.3+. |
| Một số WMI/EventLog/Windows modules | Có trên Windows theo thành phần OS. | Có thể không có hoặc phải dùng module/giải pháp khác. |

### 2.1. Kiểm tra engine đang chạy

Trong một phiên PowerShell:

```powershell
$PSVersionTable
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSHOME
```

`$PSHOME` cho biết thư mục engine, **không phải thư mục home của người dùng**. `$HOME` là biến khác.

Cũng có thể kiểm tra executable được tìm qua shell hiện tại:

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
```

Nếu không tìm thấy một trong hai, điều đó không tự có nghĩa engine hiện tại không chạy; chương trình có thể được khởi chạy theo absolute path hoặc launcher ngoài `PATH`.

### 2.2. Windows có thể cài song song hai bản

Trên một máy Windows, `powershell.exe` và `pwsh.exe` có thể cùng tồn tại. Cài PowerShell 7 không đồng nghĩa **nâng cấp tại chỗ** Windows PowerShell 5.1, cũng không tự biến mọi Scheduled Task/IDE sang `pwsh`.

Nếu một script dùng cú pháp chỉ có ở PowerShell 7, hãy định nghĩa rõ yêu cầu:

```powershell
#requires -Version 7.0
```

Chỉ thị này giúp từ chối engine quá cũ, nhưng **không kiểm tra OS, module hay executable phụ thuộc**.

### 2.3. Vì sao cùng bản PowerShell 7 vẫn có thể khác?

- Windows PowerShell 7 chạy trên Windows APIs, drive letters, NTFS ACL.
- Linux PowerShell 7 chạy trên POSIX permissions, Linux paths và ELF executables.
- macOS PowerShell 7 chạy trên APFS, Mach-O/dyld, launchd và quyền của macOS.
- Kiến trúc CPU x64/ARM64, phiên bản .NET, runtime dependencies và môi trường shell cũng khác.

**Engine version là một điều kiện cần**, không phải điều kiện đủ cho tính di động.

## 3. Lấy thông tin platform đáng tin cậy

Trong PowerShell 7+:

```powershell
$IsWindows
$IsLinux
$IsMacOS

$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
```

Trên một hệ thông thường chỉ một biến `$IsWindows`, `$IsLinux`, `$IsMacOS` là `True`. Đây là **automatic variables** dành cho PowerShell đa nền tảng; không đặt lại chúng trong script.

### 3.1. Phân nhánh rõ theo OS

```powershell
# Ví dụ dành cho PowerShell 7+.
if ($IsWindows) {
    'Windows branch'
}
elseif ($IsLinux) {
    'Linux branch'
}
elseif ($IsMacOS) {
    'macOS branch'
}
else {
    throw 'Unsupported platform'
}
```

Đừng suy platform chỉ từ dấu `\` trong một đường dẫn, sự tồn tại của `$env:HOME`, kết quả `uname` hoặc tên người dùng.

### 3.2. Code vẫn phải chạy trên Windows PowerShell 5.1?

Nếu cần hỗ trợ cả 5.1 và 7+, xác định engine trước khi tham chiếu các tính năng mới:

```powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    # Windows PowerShell 5.1 branch.
    'Windows PowerShell Desktop'
}
else {
    # PowerShell Core; có thể dùng $IsWindows/$IsLinux/$IsMacOS
    # khi phiên bản hỗ trợ.
    "PowerShell Core: $($PSVersionTable.PSVersion)"
}
```

Không phải mọi PowerShell Core version cũ đều có feature giống 7.3/7.4/7.5. Nếu script cần xử lý native arguments theo chế độ mới, hãy kiểm tra **version feature** trước khi gọi.

### 3.3. Phân biệt OS với phiên bản/kênh của shell chủ

Một phiên PowerShell có thể được mở từ Windows Terminal, VS Code, SSH, Docker, WSL hoặc một process không có terminal. Những yếu tố này **không thay OS kernel** mà PowerShell đang chạy trên đó.

Ví dụ: PowerShell trong WSL là process Linux khi bạn cài `pwsh` vào distribution; còn PowerShell Windows gọi `wsl.exe` là process Windows đang khởi chạy một môi trường Linux bên ngoài.

## 4. Lệnh PowerShell và lệnh native được tìm khác nhau

PowerShell có nhiều loại command: alias, function, cmdlet, script và application. Tên giống nhau không bảo đảm cùng một thực thể.

```powershell
Get-Command Get-ChildItem -All
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

`Get-Command` có thể trả nhiều command ở các scope/location khác nhau. `Get-Command tool` không đồng nghĩa “file binary tên tool chắc chắn tồn tại và chạy được”.

### 4.1. Các tên dễ đụng nhau

- `ls` có thể là alias `Get-ChildItem` trong PowerShell, không phải GNU/BSD `ls`.
- `cat` có thể là alias `Get-Content`, không phải Unix `cat`.
- `where` thường là alias `Where-Object` trong PowerShell, khác Windows `where.exe`.
- `curl` hoặc `wget` từng có alias liên quan `Invoke-WebRequest` trong Windows PowerShell 5.1; phiên bản PowerShell 7 và môi trường native có thể khác.
- `find` trên Windows có thể là `find.exe` của Windows chứ không phải Unix `find`.

Vì vậy:

```powershell
Get-Command ls -All
Get-Command curl -All -ErrorAction SilentlyContinue
```

Cần gọi **đúng binary** khi phụ thuộc semantics native. Ví dụ trên Windows `where.exe` là một executable rõ hơn `where`, còn trên Linux/macOS có thể không tồn tại `where.exe`.

### 4.2. Dùng cmdlet portable khi phù hợp

Để liệt kê file và lọc theo property:

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Length -gt 0 } |
    Select-Object Name, Length
```

Tuy có tính di động cú pháp cao, `-File`/provider behavior vẫn phụ thuộc PowerShell version, filesystem và quyền; hidden/system files, symbolic links và reparse points cần xem thêm.

### 4.3. Đừng giả định native utility tồn tại

Linux containers tối giản có thể không có `bash`, `find`, `grep`, `sed`, `awk`, `ps` hay `python`. macOS cung cấp BSD-derived tools và có thể khác GNU options. Windows có CMD utilities và các executable riêng.

Một script portable nên:

1. Ưu tiên cmdlets/.NET APIs phù hợp khi hành vi portable.
2. Nếu cần native program, kiểm tra availability và version.
3. Truyền arguments đúng theo **CLI đó**, không sao chép flags từ hệ khác.
4. Thông báo lỗi rõ khi dependency thiếu.
5. Pin toolchain trong CI nếu logic phụ thuộc output/flags cụ thể.

## 5. Filesystem: đường dẫn là dữ liệu của OS, không phải command string

Những đường dẫn ví dụ:

```text
Windows: C:\Users\sample\Reports\Q4.csv
Linux:   /home/sample/reports/q4.csv
macOS:   /Users/sample/Reports/Q4.csv
```

Đường dẫn không chỉ khác dấu `/` hoặc `\`; chúng có thể khác case sensitivity, drive letters, mount points, symbolic links, quyền, Unicode normalization và ký tự không được phép.

### 5.1. Ưu tiên `Join-Path` thay vì nối string

```powershell
$reportDir = Join-Path -Path $HOME -ChildPath 'reports'
$csvPath   = Join-Path -Path $reportDir -ChildPath 'q4.csv'
$csvPath
```

`Join-Path` hiểu PowerShell provider và separator phù hợp hơn việc viết:

```powershell
# Không nên dùng làm quy tắc chung:
# $csvPath = "$HOME\reports\q4.csv"
```

Việc PowerShell có thể chấp nhận backslash trong một số provider/OS **không bảo đảm chương trình native trên Linux hiểu `\` là directory separator**.

### 5.2. Hai ký tự tách path khác nhau

```powershell
[IO.Path]::DirectorySeparatorChar
[IO.Path]::PathSeparator
```

- **Directory separator:** phân tách các thành phần *bên trong một đường dẫn* (`/`, `\`).
- **Path-list separator:** phân tách **nhiều thư mục** trong biến tìm executable (`PATH`), thường `;` ở Windows và `:` trên Unix-like.

Không dùng `DirectorySeparatorChar` để nối PATH; không dùng `PathSeparator` để ghép tên thư mục và file.

### 5.3. Đường dẫn tương đối phụ thuộc working directory

```powershell
Get-Location
Get-ChildItem -LiteralPath .
```

`.` là working directory hiện tại của runspace/process theo ngữ cảnh PowerShell, **không nhất thiết** là thư mục chứa script. Một script được gọi từ cron, SSH, Task Scheduler hoặc VS Code có CWD khác.

Trong script:

```powershell
$PSScriptRoot
$PSCommandPath
```

`$PSScriptRoot` là đường dẫn thư mục chứa script file khi chạy từ file phù hợp; trong console interactive không có file script, giá trị có thể trống/không như dự kiến. `$PSCommandPath` phản ánh đường dẫn script tương ứng trong ngữ cảnh hỗ trợ.

### 5.4. Lưu ý providers

PowerShell có khái niệm **provider paths**, không phải mọi path đều là filesystem path:

```powershell
Get-PSDrive
Get-PSProvider
```

`Env:\` là environment provider. Trên Windows có thể có registry providers như `HKLM:`/`HKCU:`. Đưa `Env:\PATH` vào native utility mong một filesystem pathname sẽ không có ý nghĩa như `/etc/hosts`.

Sử dụng `-LiteralPath` khi path đã là dữ liệu cụ thể, đặc biệt tên có `[ ]`, `*` hoặc `?`; `-Path` thường hỗ trợ wildcard semantics riêng.

## 6. Case sensitivity: ngôn ngữ và filesystem là hai lớp khác

PowerShell mặc định nhiều thao tác so sánh chuỗi **không phân biệt chữ hoa–thường**:

```powershell
'Abc' -eq 'abc'    # True trong cách so sánh PowerShell thông thường
'Abc' -ceq 'abc'   # False: so sánh có phân biệt case
'Abc' -ieq 'abc'   # True: chỉ rõ không phân biệt case
```

Nhưng điều này **không quyết định** filesystem có phân biệt tên file hay không.

### 6.1. OS filesystems có cấu hình khác nhau

| Nền tảng | Xu hướng phổ biến | Không được giả định |
| --- | --- | --- |
| Windows NTFS thông dụng | Nhiều thư mục tra cứu không phân biệt case theo mặc định. | Mọi volume/folder đều giống nhau; có thể có per-directory case sensitivity. |
| Linux ext4 thông dụng | Tên file thường phân biệt case. | Mọi filesystem/mount đều theo một quy tắc. |
| macOS APFS thông dụng | Có cấu hình case-insensitive phổ biến. | Mọi APFS volume case-insensitive; có loại case-sensitive. |

Hai file `config.json` và `Config.json` có thể cùng tồn tại ở một môi trường nhưng không ở môi trường khác. Một repository có casing không nhất quán có thể pass trên Windows/macOS mặc định rồi fail trên Linux.

### 6.2. Kiểm tra file theo đúng tên, không đoán

```powershell
$path = Join-Path $PSScriptRoot 'config.json'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    throw "Required file was not found: $path"
}
```

Đoạn trên thuộc ngữ cảnh **script file có `$PSScriptRoot`**. Không dùng `Test-Path` làm bảo đảm file chưa thể biến đổi trước thao tác mở; nếu có race hoặc attacker, cần open APIs/permissions thích hợp.

### 6.3. PowerShell hashtable keys và case

Hashtable literal PowerShell thông thường có semantics so key không phân biệt case trừ khi được tạo theo cấu trúc comparer phù hợp. Đừng dùng một hashtable mặc định để mô hình hóa chính xác một tập tên file hoặc tên environment **phân biệt case** trên Linux khi dữ liệu cần bảo toàn khác biệt.

Nếu cần dictionary phân biệt case, lựa chọn explicit comparer trong .NET:

```powershell
$map = [System.Collections.Generic.Dictionary[string,string]]::new(
    [System.StringComparer]::Ordinal
)
$map.Add('Name', 'one')
$map.Add('name', 'two')
$map.Count
```

Mẫu dùng APIs .NET có sẵn trong môi trường phù hợp; nếu cần tương thích chặt với Windows PowerShell 5.1, kiểm thử overload cụ thể trước.

## 7. Home directory, temp và các biến môi trường user

`$HOME` trong PowerShell biểu diễn home directory được runtime xác định. Mỗi OS có convention khác nhau:

| Mục tiêu | Windows thường có | Linux/macOS thường có |
| --- | --- | --- |
| User home | `$HOME`, `$env:USERPROFILE` trong một số ngữ cảnh. | `$HOME`, `$env:HOME` theo launcher. |
| Temporary directory | `$env:TEMP`, `$env:TMP` hoặc OS temp API. | `$env:TMPDIR` khi được đặt hoặc OS temp API. |
| App config | AppData/config policy riêng. | XDG variables trên Linux nếu app hỗ trợ; macOS conventions riêng. |
| Executable search | `$env:PATH`, dấu `;`. | `$env:PATH`, dấu `:`. |

### 7.1. Dùng .NET API khi cần temp path

```powershell
[IO.Path]::GetTempPath()
[Environment]::GetFolderPath('UserProfile')
```

Nhưng **đường dẫn temp không tự bảo đảm filename unique hay file đã được tạo an toàn**. Với dữ liệu nhạy cảm, cần OS API tạo temporary file/directory đúng race/permissions và cleanup policy.

### 7.2. Không dùng tên biến kiểu Unix để suy rằng đang trên Unix

Windows có thể có `$env:HOME` do Git Bash/WSL/ứng dụng tạo; Linux process có thể được launcher truyền `$env:USERPROFILE`. Biến môi trường là dữ liệu **do process nhận**, không là bằng chứng OS.

## 8. Environment variables: tên, scope và cách kế thừa

Trong PowerShell, environment provider truy cập bằng `$env:NAME`:

```powershell
$env:PATH
$env:HOME
$env:LANG
```

Process con khởi chạy sau đó thường nhận environment từ PowerShell parent theo cơ chế launcher/API.

### 8.1. Khác với biến PowerShell thường

```powershell
$demo = 'internal-variable'
$env:DEMO_MODE = 'child-visible'

$demo
$env:DEMO_MODE
```

`$demo` là biến của PowerShell session; `$env:DEMO_MODE` là environment variable của process, thường được chuyển sang child theo quy tắc OS.

### 8.2. Environment names khác về case

- Trên Windows, environment variables thường được xử lý **không phân biệt case** ở các API thông dụng.
- Trên Unix-like, environment variable names có thể **phân biệt case** ở OS/process environment.
- PowerShell environment provider trên Unix có quy tắc tương ứng với nền tảng/version.

Không tạo hai key `Path` và `PATH` rồi kỳ vọng chúng là hai cấu hình độc lập portable trên mọi OS.

### 8.3. Giá trị rỗng và biến không tồn tại

Một số phiên bản PowerShell xử lý assignment `''` hoặc `$null` vào `$env:NAME` khác nhau, đặc biệt Windows PowerShell 5.1 so với PowerShell 7.5+. Không dựa hoàn toàn vào `$env:NAME -eq ''` để phân biệt **unset** và **set thành chuỗi rỗng**.

Dùng API thích hợp và kiểm tra version nếu cần phân biệt chính xác, ví dụ:

```powershell
Get-Item -LiteralPath Env:DEMO_MODE -ErrorAction SilentlyContinue
```

Bài thử trên chỉ đọc metadata biến. Việc thiết lập environment rỗng phải được test với PowerShell version và OS đích.

### 8.4. Windows User/Machine persistence khác process-scoped environment

Trên Windows có cơ chế lưu environment theo User/Machine (với quyền và registry policy phù hợp). Trên Linux/macOS, các file shell profile/service config là một phần của launcher environment, không dùng chung cơ chế registry.

Thay `$env:PATH` trong một phiên PowerShell **không tự cập nhật**:

- Terminal đang mở khác.
- Service đang chạy.
- Process con đã khởi động từ trước.
- Cron/systemd/launchd jobs.
- Windows User/Machine environment persisted settings.

Không dùng `setx`/registry edits hay thay profile toàn hệ để sửa một job trước khi chẩn đoán process thật.

## 9. `PATH` và separator của từng OS

PowerShell dùng `$env:PATH` để tương tác với environment executable search, nhưng quy tắc OS về dấu phân cách, executable extensions và current directory khác nhau.

```powershell
[IO.Path]::PathSeparator
$env:PATH
Get-Command git -All -ErrorAction SilentlyContinue
```

Trên Windows, `PATHEXT` có thể ảnh hưởng cách tìm tên lệnh không kèm phần mở rộng. Trên Linux/macOS, executable files phụ thuộc tên/path và permission/shebang, không theo quy tắc CMD `PATHEXT` tương tự.

### 9.1. Thử thêm PATH chỉ trong process hiện tại rồi khôi phục

```powershell
$before = $env:PATH

try {
    $privateTools = Join-Path $HOME 'tools'

    if (Test-Path -LiteralPath $privateTools -PathType Container) {
        $sep = [IO.Path]::PathSeparator
        $env:PATH = "$privateTools$sep$before"

        # Chỉ tra cứu, không chạy tool.
        Get-Command mytool -All -ErrorAction SilentlyContinue
    }
}
finally {
    $env:PATH = $before
}
```

**Điều kiện bảo mật:** thư mục thêm vào đầu PATH phải do bạn kiểm soát và không writable bởi user khác. Nếu không, một executable trùng tên có thể che công cụ chính thống.

### 9.2. `PATH` không phải module path

| Biến | Consumer thường gặp | Không dùng để |
| --- | --- | --- |
| `PATH` | Shell/runtime tìm executable. | Tự giải quyết Python import hoặc PowerShell module. |
| `PATHEXT` | Windows command extension lookup theo tình huống. | Quy tắc ELF/Mach-O trên Unix. |
| `PSModulePath` | PowerShell module discovery. | Tìm native `.exe`/ELF/Mach-O. |
| `PYTHONPATH` | Python module resolver. | Tìm `python` executable. |
| `LD_LIBRARY_PATH` | Linux dynamic loader trong điều kiện cho phép. | Tìm executable bằng shell. |
| `DYLD_*` | macOS dyld trong giới hạn hệ thống. | Mặc định thay mọi cơ chế DLL/ELF. |

Một tool đã được tìm đúng qua `PATH` vẫn có thể thiếu native library, module hoặc quyền. Đừng giải mọi “not found” bằng cách thêm thư mục vào PATH.

## 10. `PSModulePath` và module compatibility

```powershell
$env:PSModulePath
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

`PSModulePath` là danh sách những vị trí PowerShell có thể tìm modules. Nó **không phải** cùng biến `PATH` và không làm executable native tự xuất hiện.

### 10.1. Module được tìm thấy chưa chắc chạy được

Một module có thể:

- Dựa vào registry, WMI hoặc Windows-only APIs.
- Dựa vào .NET Framework assemblies không có trên PowerShell 7.
- Chứa binary module chỉ có cho Windows/x64.
- Gọi `.exe` chỉ có trên một OS.
- Yêu cầu permission, certificate store hoặc native library khác.
- Đòi một PowerShell edition/version cụ thể.

`Get-Module -ListAvailable` chỉ là bước **discovery**, không chứng minh mọi cmdlet đã chạy thành công.

### 10.2. Manifest và hỗ trợ nền tảng

Module manifests có thể mô tả PowerShell version, compatible editions, required assemblies/modules. Nhưng compatibility còn cần test **code path thực tế** và native dependencies.

**Không import module không tin cậy chỉ để thử**: `Import-Module` có thể thực thi mã.

### 10.3. Giữ module dependencies trong project

Với automation đa nền tảng, ưu tiên khai báo:

- Phiên bản PowerShell và .NET hỗ trợ.
- Phiên bản modules.
- Các module có code path Windows-only.
- OS/architecture tối thiểu.
- Cách cài package và xác minh nguồn.

Chỉ thêm thư mục module global vào `PSModulePath` có thể gây shadowing phiên bản và làm CI khác dev machine.

## 11. Profile: `$PROFILE` không là startup config dùng chung mọi host

PowerShell có các profile scripts cho phạm vi current user/all users và current host/all hosts. Đường dẫn thực phụ thuộc **OS, PowerShell edition và host**.

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersAllHosts
Test-Path -LiteralPath $PROFILE
```

Một số paths có thể không tồn tại; điều đó không có nghĩa shell bị lỗi. Trên Windows, Windows PowerShell 5.1 và PowerShell 7 có thể dùng các thư mục profile khác nhau. Trên Linux/macOS, PowerShell có conventions under user config paths; để đúng với phiên hiện tại, nên **đọc `$PROFILE`**, không hardcode directory.

### 11.1. Vì sao không dựa vào profile trong script CI?

- CI/cron/Task Scheduler có thể mở PowerShell với `-NoProfile`.
- SSH remote sessions, hosted runspaces và IDE hosts có thể khác interactive console.
- Profile cá nhân có thể đổi PATH, aliases, functions hoặc module versions.
- Một profile có thể in banner/diagnostics ra stdout và phá protocol.
- Profile có thể không tồn tại trên container image.

Để automation tái tạo được, hãy khai báo dependencies tường minh và tránh yêu cầu user profile.

### 11.2. Chạy không nạp profile

```powershell
# Ví dụ gọi PowerShell 7 khi pwsh đã có trên PATH.
# pwsh -NoProfile -File ./script.ps1
```

Trên Windows PowerShell 5.1, executable thường là `powershell.exe`; nhưng nếu script yêu cầu PS7, không thể thay `pwsh` bằng `powershell.exe` rồi hy vọng giống nhau.

### 11.3. `-NonInteractive` và `-NoProfile` khác nhau

- `-NoProfile` tránh nạp profile scripts.
- `-NonInteractive` ảnh hưởng những thao tác hỏi tương tác theo môi trường runtime.
- Không tùy chọn nào tự giới hạn quyền file/network hoặc biến script thành sandbox.
- Khi dùng scheduler, còn cần cấu hình stdin/stdout, errors và timeout.

## 12. `.ps1` có chạy được không? Phụ thuộc OS và launcher

Một script PowerShell dùng extension `.ps1` thường được gọi trực tiếp qua engine:

```powershell
& './scripts/build.ps1'
```

Đó là **PowerShell call operator** trong phiên PowerShell đã chạy; không phải shell Bash tự hiểu `.ps1`.

Trong Bash trên Linux/macOS:

```bash
# Chỉ khi pwsh đã cài và file tồn tại:
# pwsh -NoProfile -File ./scripts/build.ps1
```

### 12.1. Windows Execution Policy

Trên Windows có PowerShell execution policies như `Restricted`, `RemoteSigned`, `AllSigned`, `Bypass` theo scope và group policy. Chúng là **cơ chế điều khiển thực thi script ở mức PowerShell**, **không phải security boundary** chống mọi khả năng chạy mã.

```powershell
Get-ExecutionPolicy -List
```

Trên Linux/macOS, cơ chế execution policy theo PowerShell 7 có cách áp dụng khác Windows và thường không hỗ trợ cùng những controls/thay đổi chính sách. Không dùng `Set-ExecutionPolicy` như một giải pháp portable hoặc cách vô hiệu hóa kiểm soát bảo mật.

### 12.2. `-File`, `-Command` và exit code

`pwsh -File path.ps1` được thiết kế để gọi script file, còn `pwsh -Command ...` xử lý command text theo parser PowerShell. **Không ghép input chưa tin cậy vào `-Command`**.

Các cách khác nhau có semantics return code theo engine, exception/exit và last command; trong automation cần đặt mã thoát rõ:

```powershell
try {
    # Do required work.
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.ToString())
    exit 1
}
```

Đoạn này chỉ minh họa control flow; trong function/called script, `exit` có thể kết thúc host process theo invocation context. Quyết định rõ nơi dùng `throw`, `return` hoặc `exit`.

## 13. Unix shebang, executable bit và line endings

Trên Linux/macOS, một file `.ps1` có thể được chạy như executable nếu OS/shebang/filesystem cho phép. Shebang ví dụ:

```powershell
#!/usr/bin/env pwsh
param(
    [string]$Name = 'world'
)
"Hello, $Name"
```

Điều kiện ngoài nội dung:

1. `pwsh` có trong `PATH` của launcher.
2. Script file có **executable permission**.
3. Filesystem/mount cho phép thực thi.
4. Dòng đầu tiên thực sự là `#!` với line ending/encoding phù hợp.
5. Nội dung và dependency tương thích PowerShell version đang dùng.

### 13.1. Chạy qua engine không nhất thiết cần executable bit

```bash
# Trên Unix-like: gọi pwsh trực tiếp với file.
# pwsh -NoProfile -File ./hello.ps1
```

Trong trường hợp này, engine đọc script file bằng API file; nó khác yêu cầu OS chạy file trực tiếp như executable qua shebang.

### 13.2. BOM và shebang không hợp nhau trong nhiều launcher Unix

Nếu file bắt đầu bằng **UTF-8 BOM**, byte đầu là BOM chứ không phải `#`, khiến kernel/shebang processing không nhận như mong đợi. Vì vậy script muốn dùng shebang thường cần **UTF-8 không BOM**, LF và `#!` ngay đầu file.

Nhưng **Windows PowerShell 5.1** có khả năng diễn giải nội dung UTF-8 **không BOM** không giống PowerShell 7 đối với các file chứa non-ASCII. Đây là một xung đột thực khi muốn hỗ trợ cả legacy Windows PowerShell 5.1 và executable-shebang Unix trong cùng source file.

Giải pháp thường là dùng **PowerShell 7 làm baseline**, hoặc có build/packaging riêng cho legacy engine, thay vì tự tin “một encoding mặc định chạy ở mọi nơi”.

### 13.3. CRLF và LF

Windows files thường dùng CRLF, Unix thường dùng LF; Git có thể tự chuyển theo cấu hình. Với shebang trên Unix, CRLF ở dòng đầu có thể khiến interpreter path bị dính `\r` và lỗi.

Khi lưu script portable, hãy định nghĩa line endings trong repository và CI. Điều này khác với newline của **dữ liệu nghiệp vụ**, nơi bạn có thể cần bảo toàn raw bytes.

## 14. Native argument passing: một điểm di động rất quan trọng

PowerShell gọi executable native qua API của hệ điều hành. Mục tiêu thường là truyền **đúng một mảng arguments**, nhưng cơ chế và compatibility của Windows khác POSIX.

```powershell
$exe = 'some-tool'
$argsForTool = @('--input', 'Báo cáo quý 4.csv', '--mode', 'strict')

# Chỉ khi executable có thật và đã được xác minh nguồn:
# & $exe @argsForTool
```

Dùng call operator và array giúp tránh tự xây một shell command string. Nhưng chương trình con vẫn có **parser của chính nó**.

### 14.1. POSIX có vector `argv`, Windows có command line string

- Trên Unix-like, API process truyền một vector arguments tới executable theo cơ chế `execve` tương ứng.
- Trên Windows, `CreateProcessW` có command line dạng UTF-16; runtime tạo/quote chuỗi và child có thể dùng parser của riêng mình.
- Vì thế việc có `@argsForTool` **không hứa mọi Windows executable nhận argv giống nhau** nếu child có parser đặc thù.
- Nếu đích là `.cmd`/`.bat`, CMD parsing có thể xuất hiện thêm, kể cả khi gọi từ PowerShell.

### 14.2. PowerShell 7.3+ và `$PSNativeCommandArgumentPassing`

PowerShell 7.3+ có cơ chế native argument passing cải tiến, liên quan các chế độ như `Legacy`, `Standard` và `Windows` theo platform/version.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

Trong những môi trường phù hợp, chế độ `Windows` có xử lý tương thích legacy cho một số loại executable/script như `.bat`/`.cmd`; non-Windows thường dùng phương thức phù hợp với vector `argv`.

**Không gán biến này không điều kiện trong Windows PowerShell 5.1**, vì nó không phải cùng feature. Nếu script phụ thuộc argument rỗng hoặc dấu nháy literal, ghi yêu cầu engine version và chạy test thực.

### 14.3. `Start-Process -ArgumentList` không bảo đảm cùng semantics

Tên tham số `-ArgumentList` của cmdlet `Start-Process` **không phải lúc nào cũng tương đương** `.NET ProcessStartInfo.ArgumentList` mà các phiên bản .NET hiện đại hỗ trợ. Có trường hợp PowerShell ghép danh sách thành một command line string.

Khi yêu cầu bảo toàn arguments có dấu nháy, chuỗi rỗng hoặc backslash, cần:

- Kiểm tra phiên bản PowerShell/.NET.
- Dùng API có hợp đồng phù hợp.
- Test round-trip với **chương trình con kiểm tra argv** trên từng OS.

### 14.4. Tránh `Invoke-Expression`

Sai:

```powershell
# KHÔNG dùng với filename do user đưa:
# Invoke-Expression ('tool --input ' + $fileName)
```

Câu trên biến **dữ liệu thành mã PowerShell**. Dùng arguments tách phần tử và không đi qua shell text khi không cần. Nếu chương trình đích coi filename bắt đầu `-` là option, hãy dùng dấu kết thúc options `--` **khi CLI hỗ trợ** hoặc một chiến lược operand khác theo tài liệu CLI.

## 15. Test vòng khứ hồi argument trên ba nền tảng

Một bài test có ích là parent PowerShell gọi **một child `pwsh`** bằng array rồi nhận lại danh sách arguments qua JSON. Hai tệp dưới đây do người học tự lưu vào **cùng thư mục thử nghiệm riêng**, với UTF-8 không BOM; ví dụ không yêu cầu tạo tệp bên ngoài workspace thử.

**Tệp `argv-child.ps1`:**

```powershell
#requires -Version 7.0

# Không định nghĩa param: các operands được nhận trong $args.
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$json = ConvertTo-Json -InputObject @($args) -Compress -Depth 5
[Console]::Out.WriteLine($json)
```

**Tệp `argv-parent.ps1`:**

```powershell
#requires -Version 7.3

$childPath = Join-Path $PSScriptRoot 'argv-child.ps1'
$pwsh = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$samples = @(
    'a b',
    '',
    'a"b',
    'C:\a\b',
    'alpha&beta|gamma',
    'dữ liệu tiếng Việt',
    'emoji 😀'
)

# Gọi một file qua -File, không ghép input thành chuỗi -Command.
$rawLines = @(& $pwsh -NoProfile -File $childPath @samples)
$code = $LASTEXITCODE
if ($code -ne 0) { throw "Child exited with $code" }

$received = @(ConvertFrom-Json -InputObject ($rawLines -join "`n"))
if ($received.Count -ne $samples.Count) {
    throw "Count mismatch: expected $($samples.Count), got $($received.Count)"
}

for ($i = 0; $i -lt $samples.Count; $i++) {
    if ([string]$received[$i] -cne $samples[$i]) {
        throw "Argument mismatch at index $i"
    }
}

'PASS: 7 arguments preserved, including the empty string'
```

### 15.1. Phép kiểm thử này chứng minh điều gì?

Nếu đoạn mã báo `PASS`, ta biết **trên phiên bản PowerShell/OS đã chạy test** thì child script nhận đủ số lượng và đúng giá trị các đối số, kể cả chuỗi rỗng, dấu nháy, đường dẫn có backslash và Unicode. Nếu không khớp, bài kiểm thử phải fail để điều tra native argument passing, không được loại bỏ mẫu khó.

Các điều kiện và giới hạn:

1. Bản parent chủ ý yêu cầu **PowerShell 7.3+**, nơi cải tiến native argument passing được hỗ trợ; nếu chọn `Legacy` hoặc dùng engine cũ, test có thể phát hiện sai khác.
2. Test dùng **`pwsh` làm child**; nó không thay parser riêng của mọi `.exe`, `.cmd` hoặc native tool khác.
3. Test dùng các chuỗi Unicode thường, **không** thử truyền byte NUL hay dữ liệu nhị phân qua argv.
4. Cần chạy trên **cả Windows, Linux và macOS** mà dự án tuyên bố hỗ trợ.
5. Hai file phải được lưu đúng encoding; code sẽ không tự sửa tệp hoặc cài phần mềm.

Nếu một phiên làm mất empty argument, không được im lặng xóa mẫu khỏi test. Với legacy Windows PowerShell 5.1, tạo bài kiểm tra riêng phù hợp giới hạn engine thay vì tuyên bố đã được xác minh bằng bài này.

### 15.2. Script content không được đưa từ người dùng vào `-Command`

Một payload chứa dấu `&`, `|`, `$`, `;` và quotes là **dữ liệu**. Nếu đưa nó vào một string cho `-Command` hoặc CMD `/c`, ký tự có thể trở thành cú pháp.

Trong integration tests, hãy kiểm tra ranh giới này. Dùng argument list là cách bắt đầu tốt, nhưng đừng bỏ qua option injection và parser của executable đích.

## 16. Native command có exit code, cmdlets có error records

Trong PowerShell:

```powershell
$ErrorActionPreference
$LASTEXITCODE
$?
```

- `$LASTEXITCODE` thường phản ánh exit code của native executable gần nhất hoặc một số invocation script theo semantics runtime.
- `$?` phản ánh trạng thái thành công của lệnh/statement gần nhất trong PowerShell, không phải một exit code portable của mọi command.
- `$ErrorActionPreference` chi phối nhiều **PowerShell non-terminating errors**, không tự làm mọi native nonzero thành exception trong mọi phiên bản.

### 16.1. Thu exit code ngay sau native command

```powershell
# Chỉ khi executable đã được xác minh:
# & $nativeTool @arguments
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native tool failed with exit code $nativeCode"
# }
```

Không chạy cmdlet khác rồi mới đọc `$LASTEXITCODE` với kỳ vọng nó mô tả cmdlet đó; cmdlets không bắt buộc cập nhật biến này.

### 16.2. Native code 1 có thể là nghiệp vụ chứ không phải lỗi hạ tầng

Một số grep/search tools trả code 1 khi **không tìm thấy kết quả**; một số chương trình dùng bitmask. Đọc tài liệu tool trước khi phân loại nonzero thành failure.

Cần kiểm tra đủ **stdout, stderr, exit code và contract** của executable.

### 16.3. PowerShell errors là object, không phải một dòng stderr

```powershell
try {
    Get-Item -LiteralPath './not-a-real-file' -ErrorAction Stop
}
catch {
    "PowerShell error type: $($_.Exception.GetType().FullName)"
}
```

Đoạn này chỉ đọc một path giả và bắt lỗi. Không coi việc PowerShell hiển thị đỏ trên terminal là một stream byte chung với stderr của mọi native tool; PowerShell có **error stream với records**.

## 17. Text encoding: Windows PowerShell 5.1 và PowerShell 7 khác nhau

Encoding là nguyên nhân lớn khiến một script “chạy được nhưng dữ liệu sai”.

PowerShell 7+ thường dùng **UTF-8 không BOM** cho các file text được ghi bởi nhiều cmdlets theo mặc định. Windows PowerShell 5.1 có các default khác nhau:

- `Out-File` và redirect `>` thường tạo UTF-16LE trong Windows PowerShell 5.1.
- Một số cmdlet có thể dùng default encoding kiểu ANSI hoặc Unicode tùy lệnh.
- `-Encoding UTF8` trên Windows PowerShell 5.1 khi ghi có thể thêm BOM.
- `-Encoding utf8NoBOM` là lựa chọn thường gặp trong PowerShell 7, **không phải value được hỗ trợ giống nhau trong 5.1**.

Không viết một pipeline đọc/ghi file rồi mặc định bytes giống hệt giữa hai editions.

### 17.1. Nếu cần exact bytes, dùng .NET APIs tường minh

Ví dụ **không ghi file**:

```powershell
$payload = "Tiếng Việt 😀"
$utf8 = [System.Text.UTF8Encoding]::new($false, $true)
$bytes = $utf8.GetBytes($payload)
$recovered = $utf8.GetString($bytes)

if ($recovered -cne $payload) {
    throw 'UTF-8 round trip mismatch'
}

"UTF-8 bytes: $($bytes.Length)"
```

- `$false`: encoder instance này không phát BOM trong preamble.
- `$true`: strict decoding/encoding behavior theo overload phù hợp.
- Code chỉ làm việc trên memory, không dùng code page terminal.

Khi thật sự ghi file, có thể dùng `[IO.File]::WriteAllBytes` hoặc `[IO.File]::WriteAllText(path, content, encoding)` với path do chương trình kiểm soát, rồi đọc lại strict để xác nhận.

### 17.2. `Get-Content` không phải byte-preserving protocol

```powershell
Get-Content -LiteralPath './report.txt'
```

Thông thường trả các dòng text, có thể loại newline khi tạo objects. Nếu cần toàn nội dung text:

```powershell
Get-Content -LiteralPath './report.txt' -Raw -Encoding UTF8
```

Nhưng **`-Raw` vẫn là text decoding**; nếu file chứa arbitrary binary hoặc cần bảo toàn BOM/newlines byte-for-byte, dùng byte APIs. Trong PowerShell 7 có các options như `-AsByteStream` cho provider phù hợp; trong Windows PowerShell 5.1, option và syntax có thể khác.

### 17.3. Native tool tự quyết định stdout encoding

Một command Linux có thể xuất UTF-8 theo locale; một program Windows cũ có thể xuất OEM/ANSI code page hoặc UTF-16LE. Dù PowerShell 7 sử dụng UTF-8 default cho nhiều hành vi text, nó không thể phục hồi ký tự mà native tool đã thay bằng dấu `?` trước khi ghi bytes.

Phải xác minh **producer encoding, decoder và dữ liệu gốc**, không chỉ font terminal.

## 18. BOM, newline và Git: chỗ “đúng về chữ” nhưng sai về byte

Một file UTF-8 có BOM và một file UTF-8 không BOM có thể hiển thị cùng nội dung trong editor, nhưng bytes khác:

```text
UTF-8 BOM: EF BB BF
CRLF:      0D 0A
LF:        0A
```

Khác biệt tác động tới:

- Unix shebang.
- Checksum hoặc chữ ký file.
- Protocol yêu cầu exact bytes.
- CSV/JSON parser có xử lý BOM hay không.
- Công cụ shell native kiểm tra line endings.
- Git `core.autocrlf` hoặc `.gitattributes` khi checkout.

### 18.1. Hợp đồng repository nên rõ

Với PowerShell 7+ đa nền tảng:

- Script có shebang: UTF-8 không BOM và LF.
- File dữ liệu: encoding/newline theo protocol được định nghĩa.
- Không phụ thuộc editor tự đổi CRLF/LF.
- Test cả checkouts từ Windows/Linux/macOS.
- Không sửa toàn repo chỉ vì một script gặp BOM; dùng phạm vi thay đổi được review.

### 18.2. `>` với native output có thể thay đổi theo version

Trong PowerShell 7.4+, redirection của native stdout có cải tiến nhằm bảo toàn byte stream trong một số tình huống. Các phiên bản cũ có thể đi qua text decoding/encoding.

**Không tuyên bố** `native.exe > file.bin` luôn byte-for-byte trên tất cả PowerShell versions. Với dữ liệu binary quan trọng, dùng API/binary stream và kiểm tra hash trên engine được pin.

## 19. Object pipeline và native text pipeline

PowerShell chủ yếu truyền **objects** giữa cmdlets:

```powershell
Get-ChildItem -File |
    Where-Object { $_.Length -gt 1024 } |
    Select-Object Name, Length
```

Native commands thường trao đổi **bytes/text** qua stdin/stdout và exit status:

```powershell
# Chỉ minh họa nếu native executable đã có và được tin cậy.
# & $nativeTool --list
```

### 19.1. `|` không biến native output thành .NET object có cấu trúc

Khi native process in JSON text, PowerShell không tự biến mọi dòng thành object `Name/Length`. Cần parse theo protocol (ví dụ `ConvertFrom-Json`), kiểm tra encoding, exit code và output completeness.

### 19.2. Không parse `Format-Table`

```powershell
Get-Process | Format-Table Name, Id
```

`Format-Table` phục vụ hiển thị, không phải serializer dữ liệu machine-readable. Nếu muốn kết quả dùng trong CI, dùng `Select-Object`, `ConvertTo-Json`, CSV theo encoding/schema đã định, hoặc một API dữ liệu rõ.

### 19.3. JSON cũng cần contract

Một vài điểm cần quan tâm:

- `ConvertTo-Json` có tham số `-Depth`, nếu object sâu có thể bị truncate/giản lược theo version và warnings.
- Date/time và số có thể serialize khác nếu input types khác.
- Có tool chờ một JSON document, tool khác chờ NDJSON.
- Newlines bên trong string không được coi là ranh giới record.
- Output file encoding phải tường minh nếu hệ downstream yêu cầu.

## 20. Locale, culture, ngày giờ và số

Một script PowerShell có thể chạy với culture khác nhau:

```powershell
[Globalization.CultureInfo]::CurrentCulture.Name
[Globalization.CultureInfo]::CurrentUICulture.Name
[TimeZoneInfo]::Local.Id
```

Sự khác biệt ảnh hưởng:

- Format số thập phân và dấu phân cách.
- Date/time string, tháng/ngày và timezone.
- Thứ tự sort/collation khi so sánh theo culture.
- Native tool messages/output localization.
- Cách chương trình đọc/ghi CSV.

### 20.1. Không dùng format mặc định làm protocol

Thay vì serialize một timestamp bằng local culture, chọn chuẩn tường minh, ví dụ ISO 8601 với UTC:

```powershell
[DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)
```

Thực tế nên lưu timestamp theo định dạng nhất quán và định rõ timezone, không dùng tên ngày/tháng theo ngôn ngữ UI.

### 20.2. So sánh và sort

PowerShell string comparisons có semantics riêng (bao gồm case/culture). Khi cần key định danh máy tính, hãy chọn **ordinal comparison** bằng .NET API phù hợp thay vì sort theo culture mặc định.

Khi cần tôn trọng quy tắc ngôn ngữ của người dùng, dùng culture được chỉ định. **Không áp đặt ordinal cho giao diện ngôn ngữ tự nhiên** rồi coi đó là đúng.

## 21. Quyền thực thi và quyền đọc/ghi trên các hệ

Windows và Unix-like có mô hình quyền khác nhau:

| Khái niệm | Windows | Linux/macOS |
| --- | --- | --- |
| File ACL | NTFS/Windows DACL/ACE, inherited permissions. | POSIX mode bits, ACL tùy filesystem. |
| Executable file | File type/extension, policy và OS launcher. | Execute bit, interpreter/shebang, mount policy. |
| Directory traversal | DACL rights, share permissions khi qua SMB. | Directory search/execute permission. |
| Elevated privilege | UAC/admin token, rights. | UID/GID, sudo/capabilities/policies. |
| Script policy | Windows PowerShell execution policy và các controls khác. | Kernel exec permission và policy; PowerShell execution policy khác. |

`Test-Path` xác nhận sự tồn tại/khả năng quan sát trong thời điểm đó, không chứng minh executable sẽ chạy.

### 21.1. Một `.ps1` đọc được không nhất thiết được chạy trực tiếp

Trên Linux:

- `pwsh -File script.ps1` yêu cầu engine có thể **đọc** file.
- `./script.ps1` còn cần **execute permission, shebang hợp lệ và mount cho phép**.

Trên Windows, `.ps1` không mặc định giống `.exe`; phương thức gọi qua PowerShell engine/host mới là điều cần kiểm tra.

### 21.2. Không sửa quyền bừa

Tránh `chmod -R 777`, bỏ execution policy toàn máy hoặc chạy Administrator/root chỉ để một bài test qua. Trước hết xác định file nào không có quyền và account nào chạy job.

### 21.3. Symbolic links và reparse points

Trên Unix, symbolic links phổ biến và theo permission của target; trên Windows có symlinks/reparse points với quyền/policy riêng. Một path đi qua symlink có thể trỏ ra ngoài project.

Nếu script có quyền cao hoặc xử lý dữ liệu không tin cậy, không xác minh path bằng một string prefix duy nhất; cần OS/path APIs, directory ownership và kiểm tra race.

## 22. Registry, certificate và các providers không portable 1:1

PowerShell provider làm cú pháp quen thuộc:

```powershell
Get-PSDrive
Get-PSProvider
```

Nhưng dữ liệu phía sau khác nhau.

### 22.1. Registry Windows

Trên Windows có registry paths như:

```powershell
# Chỉ tồn tại trong Windows PowerShell/PowerShell trên Windows khi provider hỗ trợ.
# Get-Item -LiteralPath 'HKLM:\SOFTWARE'
```

Không có một Windows Registry tương đương trên Linux/macOS để `HKLM:` luôn chạy được. Một script dùng registry để đọc cấu hình Windows cần **platform branch hoặc cơ chế config portable khác**.

### 22.2. Certificate stores

Certificate store của Windows khác layout/nguồn chứng chỉ của Linux/macOS. PowerShell `Cert:` provider hoặc .NET certificate APIs có availability/semantics phụ thuộc OS.

Không chuyển nguyên đường dẫn `Cert:\LocalMachine\My` thành `/etc/ssl/certs` mà giả định permissions, trust anchors, keys và APIs tương đương.

### 22.3. Service/process/firewall cmdlets

`Get-Service`, `Restart-Service`, `Get-NetTCPConnection`, `Get-WinEvent`, `Get-CimInstance` và các module như `NetSecurity` có mức hỗ trợ khác nhau theo OS/PowerShell version. Nhiều cmdlets Windows-only không tự xuất hiện trên Linux/macOS vì engine `pwsh` đã cài.

**Kiểm tra capability thật**:

```powershell
Get-Command Get-CimInstance -ErrorAction SilentlyContinue
Get-Command Get-Service -ErrorAction SilentlyContinue
```

Command có tồn tại vẫn chưa bảo đảm backend API/permission đang hỗ trợ operation trên OS đó.

## 23. WMI, CIM và management APIs phụ thuộc nền tảng

Windows PowerShell 5.1 có những WMI cmdlets/cơ chế cũ; PowerShell 7 và non-Windows có availability khác nhau. Không dùng `Get-WmiObject` như một lệnh portable.

Thay vì cố ép các OS dùng một cmdlet Windows-only, hãy xác định mục tiêu:

- Cần **thông tin CPU/RAM**? Có thể dùng một cross-platform .NET API hoặc module đã test, nhưng semantics số liệu/container scope vẫn khác.
- Cần **danh sách service**? Windows SCM, systemd và launchd là những hệ quản lý khác nhau.
- Cần **event logs**? Windows Event Log, journald và macOS Unified Logging dùng cơ chế riêng.
- Cần **process list**? `Get-Process` có khả năng đa nền tảng nhất định, nhưng properties/permissions khác.

Một API được xuất hiện trong editor autocomplete **không chứng minh** nó trả dữ liệu cùng schema/ý nghĩa ở cả ba hệ.

## 24. Mở URL, file và ứng dụng GUI

Thói quen trên Windows:

```powershell
# Windows-specific behavior:
# Start-Process 'C:\Reports\report.html'
```

Không suy rằng một lệnh mở bằng ứng dụng mặc định sẽ hoạt động giống nhau trên Linux desktop, macOS, container hoặc server headless.

- Windows thường có ShellExecute/file associations.
- macOS thường dùng Launch Services và các công cụ như `open` khi có desktop.
- Linux desktop có thể dùng `xdg-open`, nhưng server/container thường không có GUI hoặc session bus.
- PowerShell `Start-Process` có các tính năng/behavior không giống nhau khi sang Unix-like.

### 24.1. Tách “xử lý file” khỏi “mở GUI”

Nếu mục tiêu là đọc, parse, chuyển đổi hoặc upload, hãy dùng APIs **không cần desktop**. Chỉ mở GUI khi yêu cầu nghiệp vụ thực sự cần tương tác người dùng, và kiểm tra session có hỗ trợ.

### 24.2. Không dựa vào `start` của CMD

Trong CMD, `start` là builtin có grammar đặc thù (đối số title); trong PowerShell `Start-Process` là cmdlet với contract khác; trên Unix `start` không là một lệnh chuẩn chung.

Một script portable không thể chỉ đổi chữ hoa/thường giữa `start`, `Start-Process`, `open` và `xdg-open`.

## 25. Tạo process: parent, child và cách hủy

PowerShell gọi native executable thường theo dạng:

```powershell
# Chỉ khi tool có thật và đã được xác minh:
# & $tool @arguments
# $exitCode = $LASTEXITCODE
```

Có thể dùng `.NET System.Diagnostics.Process` hoặc `Start-Process` khi cần cấu hình stdin/stdout/stderr, environment, CWD và timeout.

### 25.1. Kiểm soát working directory

Một child chạy với CWD khác có thể đọc sai relative paths. Khi dùng process API, đặt `WorkingDirectory` tường minh theo project hoặc chuyển operands thành absolute path.

**Đường dẫn của script, executable và working directory là ba thứ khác nhau.**

### 25.2. Dừng direct child không tự dừng toàn process tree

- Linux/Unix có process groups/sessions, cgroups và signal semantics.
- Windows có console control events, Job Objects và process handles.
- `.NET Process.Kill()` có những overload/semantics theo version; `Kill(entireProcessTree: true)` không tự là một cgroup/Job Object lâu dài.
- `Stop-Process` nhắm process được chọn, không mặc định là mọi descendant.

Không dùng process name/PID lấy từ user input để dừng chương trình trên shared host. Nếu cần lifecycle toàn công việc, tạo **nhóm có ownership** từ khi spawn hoặc dùng supervisor.

### 25.3. `Start-Process -Wait` và `$proc.WaitForExit()` có thể khác

Một số behavior của `Start-Process -Wait` và .NET `Process.WaitForExit` không tương đương về descendant handling. Khi thực sự quản lý subprocess tree, kiểm thử **API cụ thể, version và OS** thay vì suy chung từ chữ “wait”.

## 26. Remote PowerShell qua SSH và WSMan

PowerShell có các cơ chế remoting, nhưng **transport và server setup** khác nhau.

### 26.1. SSH-based PowerShell remoting

Trên các môi trường PowerShell 7 hỗ trợ, SSH transport có thể được cấu hình để chạy PowerShell remoting qua SSH. Điều đó đòi hỏi:

- OpenSSH server/SSH client phù hợp.
- Cấu hình PowerShell subsystem trên host.
- Authentication/authorization/host keys.
- Version/protocol compatibility.
- Quyền account, filesystem, environment và execution context.

SSH đăng nhập thành công **không tự chứng minh** PowerShell remoting subsystem đã được cấu hình.

### 26.2. WSMan/WinRM

Trên Windows, PowerShell remoting truyền thống có thể dùng WSMan/WinRM. Không suy rằng một Linux/macOS host mặc định có chính server transport, endpoint và policies tương ứng.

Nếu cần một bộ script portable qua SSH, hãy xác định rõ:

- Chạy **local** hay **remote**?
- Remote shell là `/bin/sh`, `bash`, CMD, Windows PowerShell hay `pwsh`?
- Biến environment nào được SSH server truyền?
- Có TTY/interactive profile không?
- File paths được giải thích ở **máy nào**?
- Output encoding và exit status được serialize qua transport nào?

### 26.3. Không nhúng password trong command line

Credentials trong argv, command strings hoặc logs dễ rò qua process listing/telemetry/history. Dùng key-based auth, secret manager, OS credential stores và remoting APIs được tổ chức kiểm soát.

## 27. Tự động hóa theo lịch: mỗi OS có scheduler riêng

| Nền tảng | Scheduler/manager thông dụng | Cần chú ý |
| --- | --- | --- |
| Windows | Task Scheduler, Windows Service, CI agent. | Account/logon rights, working dir, 5.1 vs 7, execution policy. |
| Linux | cron, systemd timer/service, container orchestrator. | Noninteractive shell, PATH tối giản, permissions, stdout/stderr. |
| macOS | launchd và các cơ chế launcher của hệ. | User vs system domain, GUI session, environment, sandbox. |
| Cross-platform CI | Runner/container job. | Tool version pin, OS matrix, secrets, artifact/encoding. |

### 27.1. Đường dẫn executable của scheduler

Không giả định scheduler sẽ tìm `pwsh` như terminal cá nhân. Khi triển khai:

- Xác định absolute path tới đúng `pwsh` được cài.
- Đặt arguments `-NoProfile -NonInteractive -File ...` theo phiên bản/host.
- Đặt working directory và file config.
- Dùng service account có quyền tối thiểu.
- Thu stdout/stderr và return code.
- Có timeout, retry policy, không chạy chồng nếu resource bị cạnh tranh.

### 27.2. Không đồng nhất “đã được kích hoạt” với “đã hoàn tất”

Một task có thể trigger thành công nhưng PowerShell không khởi động, module import fail, native tool trả nonzero hoặc artifact không được tạo. Monitor **exit status và business outcome**, không chỉ lịch.

### 27.3. Cron/systemd/launchd không tự cùng một environment

Không đặt dependency vào `.bashrc`, `$PROFILE` hoặc một `PATH` interactive rồi kỳ vọng mọi scheduler đọc. Khai báo environment ở process/job configuration một cách tường minh.

## 28. PowerShell trong Linux containers và WSL

PowerShell 7 có thể chạy trong Linux container image và trong WSL distribution đã cài `pwsh`.

### 28.1. Container hạn chế nhiều thứ

- Image có thể không có shell native, compilers hoặc diagnostic tools.
- Container process có UID/permissions khác host.
- Filesystem paths và volume mounts khác.
- PID namespace và PID 1 signal handling cần thiết kế.
- `PATH`, `$HOME`, locale/encoding và certificate store có thể tối giản.
- Host network/USB/desktop APIs không tự có bên trong container.

Nếu một script chạy được trên laptop Linux nhưng fail trong container Linux, đó không nhất thiết là bug của PowerShell: **container là một môi trường khác**.

### 28.2. WSL không biến PowerShell Windows thành Linux

Có hai hình thức dễ nhầm:

1. Chạy `pwsh` **bên trong Linux distribution**: PowerShell là Linux process, `$IsLinux` thường đúng.
2. Chạy `pwsh.exe`/`powershell.exe` **trên Windows** rồi gọi `wsl.exe`: PowerShell hiện tại vẫn là Windows process.

File path `C:\...` và `/mnt/c/...` có những cơ chế chuyển đổi riêng theo WSL; không chỉ replace `\` thành `/` rồi mặc định mọi đường dẫn đúng.

### 28.3. Khi cần quản lý host OS, không assume container permission

Quyền root trong một container không tự bảo đảm quyền root trên host; user namespaces, mounts, security profiles, macOS virtualization và Windows isolation có thể đổi cách truy cập.

Không tăng đặc quyền container chỉ vì script không tìm được executable hay file host.

## 29. Thiết kế một script PowerShell portable

Mẫu dưới đây hướng tới PowerShell 7+ trên Windows/Linux/macOS. Nó:

- Xác nhận phiên bản/engine.
- Chọn một thư mục project theo **vị trí script**, không theo CWD.
- Đọc một file UTF-8 với encoding tường minh.
- Tránh native dependencies khi không cần.
- Dùng `-LiteralPath` để không mở rộng wildcard trong tên file.
- Có mã lỗi được kiểm soát.

```powershell
#requires -Version 7.0

[CmdletBinding()]
param(
    [string]$InputName = 'input.txt'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Invoke-PortableRead {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Root,

        [Parameter(Mandatory)]
        [string]$FileName
    )

    # Demo: chỉ chấp nhận một tên file, không nhận path segments của cả hai OS.
    if ([string]::IsNullOrWhiteSpace($FileName) -or
        $FileName -in @('.', '..') -or
        $FileName.Contains('/') -or
        $FileName.Contains('\') -or
        [IO.Path]::GetFileName($FileName) -cne $FileName) {
        throw 'InputName must be a file name without path segments'
    }

    $inputPath = Join-Path -Path $Root -ChildPath $FileName

    if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
        throw "Input file is missing: $inputPath"
    }

    $rawText = Get-Content -LiteralPath $inputPath -Raw -Encoding UTF8
    if ($null -eq $rawText) { $rawText = '' }

    $platformName = 'macOS'
    if ($IsWindows) { $platformName = 'Windows' }
    elseif ($IsLinux) { $platformName = 'Linux' }

    [pscustomobject]@{
        Platform  = $platformName
        InputName = $FileName
        Chars     = $rawText.Length
        IsEmpty   = ($rawText.Length -eq 0)
    }
}

try {
    if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
        throw 'Run this example from a .ps1 script file'
    }

    $result = Invoke-PortableRead -Root $PSScriptRoot -FileName $InputName
    $result | Format-List
    exit 0
}
catch {
    # Không tạo thêm terminating error do $ErrorActionPreference='Stop'.
    [Console]::Error.WriteLine($_.ToString())
    exit 1
}
```

### 29.1. Mẫu chỉ là điểm khởi đầu

Nó **không** tự bảo vệ hoàn toàn trước symlink/path-race hoặc file bị thay giữa `Test-Path` và `Get-Content`. Trong script có dữ liệu không tin cậy hoặc chạy quyền cao, cần security design khác: kiểm tra canonical path, directory trust, safe open APIs và giới hạn input.

Nếu dữ liệu cần giữ **byte-for-byte**, không dùng `Get-Content -Raw -Encoding UTF8`: hãy dùng byte APIs và strict decoder khi giao thức thực sự là UTF-8.

### 29.2. Lý do dùng `-Version 7.0`

Bài hướng tới một baseline có mặt trên Windows/Linux/macOS. Nếu muốn hỗ trợ Windows PowerShell 5.1, hãy kiểm thử riêng syntax và encoding, đồng thời thay những APIs/features không có. Không xóa `#requires` để “hỗ trợ ngược” mà chưa chạy test trên engine cũ.

### 29.3. Vì sao có thể dùng `Format-List` ở cuối?

Đây là script demo xuất thông tin để người học xem, không phải machine-readable JSON protocol. Với CI cần parse ổn định, thay bằng `ConvertTo-Json` với `-Depth` và encoding/version hợp đồng; không parse text do `Format-List` tạo.

## 30. Mẫu gọi native tool an toàn trong PowerShell

Một function khi cần gọi một executable native đáng tin, nhận **arguments tách phần tử** và kiểm tra mã thoát ngay:

```powershell
function Invoke-CheckedNative {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Executable,

        [string[]]$ArgumentList = @()
    )

    $command = Get-Command -Name $Executable `
        -CommandType Application -ErrorAction Stop

    # Chỉ cho phép chính command ứng dụng đã được xác minh.
    & $command.Source @ArgumentList
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native command failed with exit code $code"
    }
}
```

### 30.1. Những điều cần bổ sung trong production

- `Get-Command` theo PATH có thể trỏ tới executable bị shadow bởi untrusted directory; **absolute path/trust validation** vẫn cần.
- Nếu `Get-Command` trả nhiều items, chọn một kết quả deterministic và đúng.
- CLI có thể coi filename bắt đầu `-` là option.
- Nếu target là `.cmd`/`.bat` hoặc parser legacy, argument array vẫn có giới hạn Windows parsing.
- Native stdout/stderr có encoding và volume riêng; cần buffer/deadline đúng.
- Một số lệnh có nonzero code hợp lệ về mặt nghiệp vụ; function phải có success-code policy theo executable.
- Không xuất nguyên argv/env ra log nếu có credentials.

## 31. CI matrix: kiểm tra thay vì suy đoán

Một script portable nên được test trên **các hệ được tuyên bố hỗ trợ**, không chỉ Windows dev box.

| Lớp kiểm thử | Windows | Linux | macOS |
| --- | --- | --- | --- |
| `pwsh` version | Đúng PowerShell 7/architecture. | Đúng PowerShell 7 và distro. | Đúng PowerShell 7 và x64/arm64. |
| Parser/scripts | `#requires`, modules. | Shebang/LF/permissions nếu chạy trực tiếp. | Shebang/LF/permissions nếu chạy trực tiếp. |
| Paths | Drive letters/ACL/case config. | Mount paths/permissions/case. | APFS case/normalization/symlinks. |
| Environment | `PATH` `;`, `PATHEXT`. | `PATH` `:`, locale. | `PATH` `:`, launchd env. |
| Native args | Win32 command line, .bat/.cmd. | POSIX argv/ELF. | POSIX argv/Mach-O. |
| Encoding | Legacy native code pages. | UTF-8 locale/tool output. | UTF-8/locale/tool output. |
| Modules | Windows-only APIs có thể có. | Module compatibility. | Module compatibility. |
| Process | Job Objects, console events. | Signals, groups/cgroups. | Signals, launchd. |
| Scheduler | Task Scheduler. | cron/systemd. | launchd. |
| Security | UAC/DACL/code-signing. | UID/GID/mount/noexec. | UID/GID/TCC/Gatekeeper. |

### 31.1. Các input dùng để tìm lỗi di động

- Đường dẫn có dấu cách.
- Tên file `[draft] final.txt` dùng như **literal**.
- Unicode tiếng Việt và emoji.
- Tên file khác nhau chỉ ở case.
- Chữ `-` ở đầu filename truyền cho native CLI.
- Argument rỗng.
- Đường dẫn có symlink.
- File UTF-8 không BOM, UTF-8 có BOM, CRLF và LF.
- Không có native dependency trong PATH.
- Permission denied và file không tồn tại.
- Command native trả nonzero.
- Chạy dưới `-NoProfile`, headless, CI/container.
- Localized date/decimal settings.
- Tool xuất stdout quá lớn hoặc stderr chứa warnings.

### 31.2. Không thể kiểm tra hết bằng một matrix

Windows có nhiều phiên bản, Linux có nhiều distro, macOS có nhiều kiến trúc/versions. Chọn **support matrix có chủ đích** và pin phiên bản thực tế; khi một trường hợp chưa được test, nói rõ giới hạn thay vì tuyên bố “chạy trên mọi nơi”.

## 32. Chẩn đoán khi script portable bị lỗi

### Tình huống 1: Windows chạy, Linux báo không tìm thấy module

Kiểm tra:

1. Script đã dùng `pwsh` version phù hợp chưa?
2. Module có trong `PSModulePath` của Linux runner không?
3. Module có chứa Windows-specific cmdlets/assemblies không?
4. Module import có dependency native không?
5. Dùng module/project manifest và version pin chưa?
6. Có import từ folder không tin cậy hoặc phụ thuộc `$PROFILE` không?

Không chỉ thêm executable directory vào PATH, vì module search là lớp riêng.

### Tình huống 2: Path trong Windows hoạt động, Linux báo không tồn tại

Kiểm tra:

- Case của filename trong Git/filesystem.
- `$PSScriptRoot` và `Get-Location`.
- `Join-Path` vs string concatenation.
- `-Path` wildcard vs `-LiteralPath`.
- Symlink/mount/permissions.
- File đã thực sự được checkout/generated chưa?
- Đường dẫn được truyền cho **native Linux tool** hay PowerShell provider?

### Tình huống 3: Văn bản tiếng Việt lỗi

Kiểm tra:

- Bytes của file nguồn có BOM/encoding nào?
- Engine là Windows PowerShell 5.1 hay PowerShell 7?
- Native executable ghi stdout theo encoding nào?
- Có đi qua text redirection/re-encoding không?
- Terminal chỉ hiển thị sai hay dữ liệu đã bị thay bằng `?`?
- Consumer parse strict UTF-8 hay locale encoding?
- Có cần bảo toàn bytes thay vì text không?

### Tình huống 4: `Get-Command tool` thành công nhưng child chạy sai

Kiểm tra:

- Alias/function/application precedence.
- Absolute path/source của command.
- Native tool version.
- PATH shadowing.
- Arguments bị mất dấu nháy/chuỗi rỗng trên Windows?
- CLI option parser/flags có khác GNU/BSD/Windows?
- Loader thiếu DLL/ELF dependency?
- Status/permissions đúng không?

### Tình huống 5: Chạy trong terminal nhưng lỗi ở scheduler

Kiểm tra:

- Scheduler gọi `powershell.exe` hay `pwsh`?
- Account/service identity.
- `PATH`, `PSModulePath`, `$HOME`, `CWD`.
- `-NoProfile`/execution policy trên Windows.
- Credential availability.
- Không có terminal/GUI hoặc input interactivity.
- Encoding của output và log.
- Timeout, exit status và dữ liệu đã được ghi ở đâu.

## 33. Những anti-pattern cần tránh

| Anti-pattern | Vì sao không portable/an toàn | Cách tốt hơn |
| --- | --- | --- |
| Hardcode `C:\Users\...` trong logic chung | Không tồn tại trên Unix. | `$HOME`, `$PSScriptRoot`, `Join-Path`. |
| Nối `$PATH` bằng `;` ở mọi OS | Linux/macOS thường dùng `:`. | `[IO.Path]::PathSeparator`. |
| Coi `ls` là GNU `ls` trong PowerShell | Có thể là alias `Get-ChildItem`. | `Get-Command -All`, cmdlet rõ hoặc native path. |
| Dùng `Get-WmiObject` ở mọi OS | Windows/legacy dependent. | Platform capability branch. |
| Tin cùng tên file sẽ cùng case trên Linux | Linux FS thường case-sensitive. | Casing nhất quán trong repo. |
| Dùng `-Path` với filename chứa `[ ]` | Wildcard expansion. | `-LiteralPath` khi đã có path cụ thể. |
| `Invoke-Expression` với filename | Dữ liệu bị parse thành code. | `& $exe @args`, validate CLI options. |
| Coi `Start-Process -ArgumentList` luôn giữ ranh giới | Có version/quoting nuances. | Integration test argv, dùng API phù hợp. |
| Dùng default encoding để tạo artifact | PS 5.1 và 7 khác nhau. | Encoding/bytes protocol tường minh. |
| Dùng UTF-8 BOM cho Unix shebang | BOM che `#!`. | UTF-8 không BOM + LF khi dùng shebang. |
| Chỉ test Windows dev machine | Không thấy case, POSIX permissions, native flags. | CI matrix Windows/Linux/macOS. |
| Chỉnh User/Machine PATH để sửa một job | Tác động process khác, khó rollback. | Process/job-scoped config. |
| Bật policy bypass toàn hệ | Không giải đúng permission/module dependency. | Chẩn đoán đúng tầng và policy chính thức. |
| Log toàn bộ `Get-ChildItem Env:` | Có thể lộ token và đường dẫn nhạy cảm. | Log tên biến/metadata đã che. |
| Coi `Get-Process` trả cùng properties mọi OS | OS API/permission khác. | Kiểm tra capabilities và schema. |
| Dùng `Stop-Process -Name python` để cleanup | Dừng nhầm process không thuộc job. | Giữ process handle/ownership. |
| `Format-Table` rồi parse output | Presentation format không ổn định. | Object/JSON/schema có kiểm chứng. |
| Dùng profile cá nhân làm dependency CI | Profile không nhất thiết được nạp. | Project/toolchain config + `-NoProfile`. |

## 34. Checklist trước khi công bố “PowerShell script portable”

- [ ] Xác định baseline PowerShell 7+ hay cần cả Windows PowerShell 5.1?
- [ ] Ghi engine version, PSEdition, OS và architecture được hỗ trợ?
- [ ] Có sử dụng `$IsWindows`/`$IsLinux`/`$IsMacOS` trong bản phù hợp?
- [ ] Tên executable và module được tra bằng `Get-Command`/`Get-Module`?
- [ ] Không dựa vào alias của command native?
- [ ] `PATH` dùng đúng path-list separator trên từng OS?
- [ ] Không đưa thư mục untrusted lên đầu PATH?
- [ ] `PSModulePath` được khai báo độc lập executable PATH?
- [ ] File paths dùng `Join-Path` và `-LiteralPath` khi thích hợp?
- [ ] Không giả định CWD là thư mục script?
- [ ] Không giả định filesystem case-insensitive trên mọi platform?
- [ ] Có xử lý symbolic links, permissions và file naming restrictions?
- [ ] Không dùng Windows Registry/WMI/SCM cmdlets trong code path Unix?
- [ ] Execution policy chỉ được áp dụng đúng phạm vi Windows?
- [ ] Script dùng shebang có UTF-8 no BOM, LF và executable bit trên Unix?
- [ ] Không ghép input chưa tin cậy vào `-Command`, `cmd /c` hoặc `Invoke-Expression`?
- [ ] Native arguments được test với quotes, spaces, empty strings và Unicode?
- [ ] Có kiểm tra `$LASTEXITCODE` ngay sau native call và theo contract?
- [ ] Có phân biệt cmdlet non-terminating errors với native exit status?
- [ ] Encoding file/stdout/stderr và newline được định nghĩa?
- [ ] Binary streams không đi qua text decoding khi cần exact bytes?
- [ ] Date/time/decimal serialization dùng culture/timezone rõ?
- [ ] Scheduler/CI có `pwsh -NoProfile` và environment/working directory rõ?
- [ ] Có kiểm soát timeout/child processes và không dừng nhầm ứng dụng?
- [ ] Có CI matrix Windows/Linux/macOS và đủ phiên bản được hỗ trợ?
- [ ] Có test từ môi trường sạch, ít quyền và không dùng profile cá nhân?
- [ ] Có logs/metrics hữu ích nhưng không lộ secret?
- [ ] Có rollback và phương án xử lý khi module/native tool không hỗ trợ OS?

## 35. Bài thực hành

### Bài A — Nhận diện edition và OS

Trong môi trường PowerShell 7 được cấp phép sử dụng, đọc `$PSVersionTable`, `$IsWindows`, `$IsLinux`, `$IsMacOS` và `$PSHOME`. Đâu là **engine**, đâu là **host OS**, đâu là **thư mục engine**?

### Bài B — Hai PowerShell trên Windows

Giải thích khác nhau giữa `powershell.exe` và `pwsh.exe` khi cả hai cùng có trên Windows. Một Scheduled Task dùng bản nào nếu command là `powershell.exe`? Làm sao xác nhận mà không đoán?

### Bài C — `Get-Command` vs aliases

Trong PowerShell, thử `Get-Command ls -All`, `Get-Command where -All` và `Get-Command curl -All`. Vì sao tên giống nhau không bảo đảm bạn đang dùng GNU `ls` hoặc Windows `where.exe`?

### Bài D — Join-Path

Tạo đường dẫn logic từ `$HOME`, thư mục `reports`, file `Báo cáo Q4.csv` bằng `Join-Path`. Vì sao nối thủ công `"$HOME\reports\..."` không phù hợp làm hợp đồng cho native tools Unix?

### Bài E — Separator

Đọc `[IO.Path]::DirectorySeparatorChar` và `[IO.Path]::PathSeparator` trên platform thực. Dùng mỗi ký tự cho mục đích nào? Nêu ví dụ lỗi nếu dùng `;` để nối PATH trên Linux.

### Bài F — Case sensitivity

Một repo có `Config.JSON`, script mở `config.json`. Tại sao lỗi có thể chỉ xuất hiện trên Linux? PowerShell `-eq` không phân biệt case có làm filesystem tự bỏ qua khác biệt không?

### Bài G — LiteralPath

Một file có tên `[draft] final.txt`. Vì sao `Get-Content -Path` có thể diễn giải dấu ngoặc vuông theo wildcard rules, còn `-LiteralPath` thường phù hợp hơn?

### Bài H — Working directory

Một script đọc `./config.json`. Khi chạy qua Task Scheduler hoặc cron, file bị thiếu. Dùng `$PSScriptRoot` và `Join-Path` để xác định file cạnh script; nêu trường hợp `$PSScriptRoot` có thể trống.

### Bài I — Environment case

So sánh tên environment variables `Path`, `PATH` trên Windows và Linux. Tại sao một hashtable PowerShell không phân biệt case có thể không phù hợp để mô phỏng Linux environment?

### Bài J — PATH process scope

Viết đoạn `try/finally` chỉ thêm `$HOME/tools` vào `$env:PATH` cho process hiện tại bằng `[IO.Path]::PathSeparator` rồi khôi phục. Vì sao không nên dùng `setx PATH` hoặc sửa User/Machine PATH để thử?

### Bài K — PSModulePath

Một module không tìm thấy trên Linux dù `pwsh` có trong PATH. Chẩn đoán `PSModulePath`, module manifest, binary dependencies và PowerShell editions. Vì sao thêm module vào executable PATH không đủ?

### Bài L — Profiles

Đọc `$PROFILE` và `$PROFILE.CurrentUserAllHosts`. Giải thích vì sao profile khác theo engine/host/OS và tại sao script CI nên chạy không phụ thuộc profile cá nhân.

### Bài M — Execution policy

Phân biệt Windows execution policy với Unix executable bit/shebang. Tại sao đổi `Set-ExecutionPolicy` không giải được một file Linux thiếu execute permission hoặc một module Windows-only?

### Bài N — Shebang và BOM

Một `.ps1` có `#!/usr/bin/env pwsh` nhưng lưu UTF-8 với BOM và CRLF. Những lỗi nào có thể xuất hiện khi gọi trực tiếp trên Unix? Vì sao chạy qua `pwsh -File` có thể khác? Nếu cần hỗ trợ Windows PowerShell 5.1, cần xét encoding thế nào?

### Bài O — Native arguments

Thiết kế test truyền chuỗi rỗng, `a"b`, `a b`, `alpha&beta` và Unicode tới một child argv-inspector. So sánh PS7.3+ với Windows PowerShell 5.1; vì sao không thể chỉ nhìn command string được log?

### Bài P — CMD batch và PowerShell

Một `.cmd` nhận filename chứa `&`, `%`, `!` qua PowerShell. Vì sao argument array vẫn cần xem xét CMD parsing boundary? Tại sao `Invoke-Expression` là lựa chọn nguy hiểm hơn?

### Bài Q — Exit status

Một native tool trả exit code 2 nhưng stdout chứa dữ liệu. Vì sao `$?`/stdout không đủ xác định job thành công? Viết mẫu lưu `$LASTEXITCODE` ngay sau native invocation.

### Bài R — Byte và text

Một tool ghi byte `00`, `0D 0A` và `FF` vào stdout. Vì sao không thể coi đó là UTF-8 text mặc định? So sánh `Get-Content -Raw -Encoding UTF8` với `[IO.File]::ReadAllBytes`.

### Bài S — Windows PowerShell 5.1 encoding

Giải thích vì sao `>` có thể tạo UTF-16LE trong Windows PowerShell 5.1 nhưng PowerShell 7 dùng default khác. Với artifact cần UTF-8 không BOM, bạn chọn API/cấu hình nào?

### Bài T — Culture và timezone

Một CSV lưu số `1.5` và timestamp UTC. Nếu job chạy với culture có dấu phẩy thập phân và timezone địa phương, cần định nghĩa serializer/deserializer thế nào để không hiểu nhầm?

### Bài U — Windows-only providers

Một script dùng `HKLM:`, `Get-WmiObject` và `Get-WinEvent` rồi chạy trên macOS. Những phần nào không portable? Đề xuất cách tách platform-specific adapters hoặc kiểm tra capability.

### Bài V — Scheduler

So sánh một job Windows Task Scheduler, Linux cron và macOS launchd cùng gọi `pwsh`. Bạn phải thiết lập executable path, account, working dir, environment và log/exit code ra sao?

### Bài W — WSL và containers

Phân biệt `pwsh` chạy trong WSL Linux với `pwsh.exe` trên Windows gọi `wsl.exe`. `$IsLinux`/`$IsWindows`, path formats và quyền truy cập của hai process có giống nhau không?

### Bài X — Security

Một service script có `$env:PATH` chứa thư mục writable bởi nhiều users. Rủi ro executable shadowing là gì? Vì sao absolute path, quyền thư mục và xác minh dependency quan trọng hơn chỉ gọi `Get-Command`?

### Bài Y — Case study tổng hợp

Một nhóm muốn dùng **một automation PowerShell** cho laptop Windows, Linux CI và macOS developer machines. Script hiện tại dùng `powershell.exe`, hardcode `C:\Temp`, gọi `where`, `Get-WmiObject`, `Start-Process -ArgumentList`, xuất report qua `>` và đọc profile cá nhân.

Hãy đề xuất kế hoạch cải tiến:

1. Chọn PowerShell 7+ baseline.
2. Dùng `$PSVersionTable` và `$IsWindows`/`$IsLinux`/`$IsMacOS`.
3. Tách OS-specific capabilities khỏi logic chung.
4. Chuẩn hóa paths với `Join-Path`, `$PSScriptRoot`, `-LiteralPath`.
5. Chọn temporary path và permissions an toàn.
6. Kiểm tra native executable/module version và nguồn đáng tin.
7. Truyền argv như danh sách và test quotes/empty/Unicode.
8. Định nghĩa encoding UTF-8, BOM và newline policy.
9. Đọc `$LASTEXITCODE`/PowerShell errors theo đúng loại command.
10. Chạy CI matrix trên cả ba OS, không nạp profile.
11. Tích hợp logging, secrets redaction, timeout và rollback.

Giải thích vì sao “PowerShell hỗ trợ ba OS” **không đủ để chứng minh** script trên đã portable.

**Kết quả cần đạt:** người học phân biệt được **Windows PowerShell 5.1 và PowerShell 7+**, hiểu sự khác nhau giữa engine và hệ điều hành; viết script với `Join-Path`, `$PSScriptRoot`, `-LiteralPath`, đúng case/permissions; quản lý `PATH`, `PSModulePath`, `$PROFILE` và execution policy theo phạm vi; gọi native commands và kiểm tra `$LASTEXITCODE` an toàn; bảo toàn Unicode/bytes/line endings, tránh Windows-only modules trong đường code chung; đồng thời thiết lập CI matrix Windows/Linux/macOS và biết chẩn đoán khi môi trường, scheduler hoặc launcher làm thay đổi hành vi script.
