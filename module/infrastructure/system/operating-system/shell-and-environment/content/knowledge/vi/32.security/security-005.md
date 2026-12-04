# Rủi ro từ PATH, thư mục hiện tại và tệp khởi động

Một job CI gọi `report-tool` để tạo báo cáo. Trên laptop của tác giả, lệnh này trỏ tới `/usr/local/bin/report-tool`. Khi job chạy trong workspace được checkout từ một nhánh không đáng tin, biến `PATH` lại có dấu `.` ở đầu. Workspace chứa tệp thực thi cùng tên `report-tool`. Script không hề dùng `eval`, đường dẫn dữ liệu được quote đúng, nhưng hệ thống vẫn có thể **chạy nhầm chương trình** trước cả khi xử lý dữ liệu.

Ở một ví dụ khác, lệnh `git status` được gọi đúng executable, nhưng trước đó phiên shell đã nạp `.bashrc` hoặc PowerShell profile có nội dung bị sửa trái phép. Các lệnh trong file khởi động chạy **khi shell bắt đầu**, không cần người dùng chủ động gọi file đó. Đây là nhóm rủi ro khác với command injection, nhưng chúng có điểm chung: **ranh giới tin cậy của môi trường thực thi bị mở rộng mà người vận hành không kiểm soát**.

Bài thuộc chương **Bảo mật** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Từ kiến thức shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, exit code và script, ta phân tích cách `PATH`, thư mục hiện tại (current working directory, CWD) và tệp khởi động có thể đưa mã không tin cậy vào một công việc tưởng như an toàn. Nội dung đối chiếu Bash/POSIX shells, PowerShell, CMD, Windows, Linux, macOS, WSL, containers và CI.

> **Nguyên tắc thực hành:** các ví dụ nguy hiểm được ghi chú **KHÔNG CHẠY**. Chỉ kiểm tra môi trường và những tệp do chính bạn sở hữu; không thay `PATH` toàn máy, không chỉnh profile/registry của người khác, không chạy script từ repository chưa tin cậy với quyền cao và không vô hiệu hóa kiểm soát bảo mật chỉ để một lệnh hoạt động.

## 1. Mối đe dọa: ai kiểm soát được điều gì?

Trước khi chọn một cách phòng vệ, cần xác định nguồn có thể bị thay đổi.

```mermaid
flowchart TD
    A["Job / người dùng gọi tên lệnh"] --> B["Shell hoặc API tìm chương trình"]
    C["PATH và thứ tự tìm kiếm"] --> B
    D["CWD / vị trí chạy"] --> B
    E["Alias, function, module, extension"] --> B
    B --> F["Executable thực sự được chạy"]
    G["Startup files, profiles, environment"] --> H["Shell được khởi động"]
    H --> A
    I["Dữ liệu và đầu vào không tin cậy"] --> J["Parser / chương trình đích"]
    F --> J
```

Một actor có thể **không cần sửa script chính** nếu họ kiểm soát được:

- Một thư mục được đặt trước thư mục công cụ chuẩn trong `PATH`.
- Working directory của tác vụ.
- Tên executable hoặc script được gọi mà không kèm đường dẫn.
- File profile/startup được shell tự nạp.
- Biến môi trường làm shell, language runtime hoặc dynamic loader nạp mã.
- Module path, shell function hoặc alias đứng trước ứng dụng native.
- Thư mục chứa binary hoặc shared library mà chương trình tìm tới.

### 1.1. Những dạng rủi ro khác nhau

| Rủi ro | Ví dụ | Điểm cần kiểm soát |
| --- | --- | --- |
| **Executable/path hijacking** | `tool` trỏ tới file giả trong thư mục không tin cậy. | Search order, path tuyệt đối, quyền thư mục. |
| **Current-directory hijacking** | Tool tự tìm executable từ CWD hoặc có `.` trong PATH. | CWD của job, lookup rules, input directory. |
| **Startup/profile injection** | `.bashrc`/PowerShell profile bị sửa và chạy khi mở shell. | Ai sửa profile, khi nào shell đọc, chế độ NoProfile. |
| **Function/alias shadowing** | Tên `git` trở thành function hoặc alias trong shell. | Command resolution và bootstrap sạch. |
| **Module/import hijacking** | Tìm nhầm module trong `PSModulePath`, `PYTHONPATH` hoặc nơi import khác. | Module search paths, version, nguồn gốc. |
| **Library loading/sideloading** | Process nạp DLL/shared library giả từ nơi không tin cậy. | Loader search, dependency pin, safe loading APIs. |
| **Argument/command injection** | Dữ liệu được ghép vào shell command string. | Ranh giới data/code, quoting, argv và option parsing. |
| **Secret exposure** | Tool giả nhận toàn bộ environment/credential. | Quyền, xuất log, secret scope, executable trust. |

**Lưu ý:** path hijacking và command injection có thể xảy ra độc lập. Quoting đúng ngăn nhiều lỗi parser, nhưng **không xác minh binary** mà bạn gọi là đúng.

## 2. `PATH` là danh sách thư mục, không phải chứng nhận an toàn

`PATH` là environment variable được shell/runtime dùng trong một số cơ chế tìm executable khi tên lệnh không có đường dẫn cụ thể.

Ví dụ logic:

```text
PATH=/home/service/bin:/usr/local/bin:/usr/bin:/bin
Command: report-tool
```

Khi có cơ chế tìm theo `PATH`, một file phù hợp có tên `report-tool` trong `/home/service/bin` có thể được chọn trước file cùng tên trong `/usr/bin`.

### 2.1. Thứ tự quyết định kết quả

Giả sử:

```text
PATH=/workspace/tools:/usr/bin:/bin

/workspace/tools/report-tool     (do người khác có thể sửa)
/usr/bin/report-tool             (do quản trị viên cung cấp)
```

Nếu shell dùng PATH lookup bình thường và file ở `/workspace/tools` đáp ứng điều kiện chạy, **bản đầu tiên có thể được gọi**. Khi job có quyền truy cập secrets hoặc máy chủ, kẻ kiểm soát file có thể nhận quyền thực thi tương ứng với process gọi.

### 2.2. `PATH` có nhiều lớp sở hữu

`PATH` có thể đến từ:

- Shell startup/profile.
- Login manager, systemd, launchd, Windows User/Machine environment.
- Scheduler, CI runner, IDE hoặc terminal.
- Parent process truyền environment khi spawn.
- Virtual environment, language tool manager, package manager.
- Một script tự thêm đường dẫn bằng `export PATH=...` hoặc `$env:PATH=...`.

**Đừng chỉ nhìn một file profile** rồi kết luận biết nguồn PATH: giá trị process hiện tại có thể được ghép từ nhiều tầng.

### 2.3. Separator khác theo OS

| OS | Phân cách thư mục trong PATH thường dùng | Ví dụ |
| --- | --- | --- |
| Linux/macOS | Dấu `:` | `/usr/local/bin:/usr/bin:/bin` |
| Windows | Dấu `;` | `C:\Tools;C:\Windows\System32` |

Một giá trị PATH là **dữ liệu danh sách path**, không phải command string; không ghép tên file vào PATH để gọi chương trình. Với PowerShell đa nền tảng, có thể đọc `[IO.Path]::PathSeparator`.

## 3. Cách phân giải tên lệnh phụ thuộc shell

Một lệnh trần như `git` có thể được giải theo nhiều tầng:

```text
Tên lệnh: git
   |
   +-- alias?
   +-- function?
   +-- cmdlet/builtin?
   +-- script đã được nhận diện?
   +-- native application tìm theo PATH và quy tắc OS?
```

**Không dùng một bảng thứ tự duy nhất cho tất cả Bash, zsh, PowerShell và CMD.** Thứ tự thật còn phụ thuộc phiên bản, shell mode, hash cache và cách chương trình được gọi.

### 3.1. Bash: lệnh trong shell và file executable

Trong Bash, tên lệnh có thể được xác định là alias trong giai đoạn parsing, function, builtin hoặc executable tìm qua PATH. Shell có thể ghi nhớ vị trí executable từng gọi thông qua cơ chế **hash table**.

Các lệnh kiểm tra chỉ đọc:

```bash
type -a git
command -v git
```

`command -v` có thể báo một function/alias/builtin theo quy tắc shell, không nhất thiết trả đường dẫn binary. Trong Bash, có thể dùng `type -P git` để hỏi đường dẫn executable khi cần, nhưng kết quả **chưa chứng minh file đáng tin**.

### 3.2. PowerShell: alias, function, cmdlet, script, application

Trong PowerShell:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command ls -All
Get-Command curl -All -ErrorAction SilentlyContinue
```

PowerShell có các tầng phân giải tên lệnh; `ls` thường là alias cho `Get-ChildItem`, không phải chắc chắn GNU/BSD `ls`. `where` thường là alias cho `Where-Object`, khác Windows `where.exe`.

### 3.3. CMD: builtin và executable

Trong CMD có những commands built-in, cùng cách tìm external executables theo Windows/CMD semantics và extension rules. `where.exe` là tiện ích giúp tìm candidates, **không tự mô phỏng mọi thứ CMD sẽ thực hiện trong mọi trường hợp**.

Ví dụ chỉ đọc trong CMD:

```bat
where.exe git
echo %PATH%
echo %PATHEXT%
```

Các kết quả chỉ là bằng chứng tại **thời điểm quan sát**, không phải cam kết bất biến trong tương lai.

## 4. Thư mục `.` trong PATH: nguy cơ rõ trên Unix-like

Trên nhiều shell POSIX/Bash, PATH có thể chứa thư mục hiện tại:

```text
PATH=.:/usr/bin:/bin
```

hoặc một thành phần rỗng:

```text
PATH=:/usr/bin:/bin
PATH=/usr/bin::/bin
PATH=/usr/bin:/bin:
```

Theo ngữ nghĩa POSIX/Unix thường gặp, các **thành phần rỗng** và dấu `.` có thể khiến tra cứu lệnh xét **working directory hiện tại**. Cần kiểm tra chính shell/runtime nếu dữ liệu PATH được chuẩn hóa theo cách khác.

### 4.1. Vì sao `.` ở đầu PATH đặc biệt nguy hiểm?

Bạn `cd` vào repository do người khác cung cấp, rồi gọi `build`:

```text
Working directory: /workspace/untrusted-repo
PATH: .:/usr/local/bin:/usr/bin:/bin

./build            (không rõ nguồn)
 /usr/bin/build    (bản công cụ quản trị)
```

Nếu tên `build` bị tìm thấy ở `.` trước, shell có thể chạy file trong repository. Đây là tình huống **thay đổi vùng tin cậy theo mỗi lần `cd`**.

### 4.2. `.` ở cuối PATH cũng cần đánh giá

Đặt `.` cuối PATH làm giảm khả năng shadowing khi đã có tool trùng tên ở đầu, nhưng khi **không có tool chuẩn**, shell vẫn có thể chạy file cùng tên trong CWD.

Với automation chạy dữ liệu/repository từ nhiều nguồn, thường **không đưa `.` hoặc empty component vào PATH**.

### 4.3. Không đánh đồng `PATH=.` với chạy `./tool`

- `tool`: nhờ shell tra cứu tên theo các quy tắc.
- `./tool`: **chủ động** chạy file từ CWD.

`./tool` hợp lý khi bạn đã xác minh repository/script cụ thể đáng tin và muốn chạy đúng file đó. Nó không phải giải pháp an toàn nếu CWD được lấy từ dữ liệu không tin cậy.

## 5. CWD là ngữ cảnh thực thi, không phải một vùng an toàn mặc định

**Current working directory** ảnh hưởng nhiều hơn PATH lookup:

- Đường dẫn tương đối của file input/output.
- Việc nạp cấu hình theo tên tương đối.
- Script gọi `./helper` hoặc `source ./env.sh`.
- Runtime/language tìm module, plugin hoặc library theo cơ chế riêng.
- Tool tự tìm config trong CWD hoặc các thư mục cha.
- Những thao tác ghi log, cache hay build artifacts.

Một job đổi CWD sang thư mục upload, checkout hoặc archive giải nén có thể vô tình mở rộng phạm vi mã/cấu hình được thực thi.

### 5.1. Shell script không tự chạy từ thư mục chứa script

Trong Bash:

```bash
pwd
printf 'SCRIPT_ARG0=%s\n' "$0"
```

`pwd` là CWD của shell; `$0` liên quan tên shell/script theo cách gọi; cả hai **không mặc định trùng thư mục script**.

Trong PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` thường cho biết thư mục file script trong ngữ cảnh script, còn `Get-Location` cho biết location hiện tại. Trong interactive session, `$PSScriptRoot` có thể không có giá trị như khi chạy từ file.

### 5.2. Đặt CWD có chủ đích

Đối với công việc nhận dữ liệu chưa tin cậy, nên:

1. Chọn một working directory **được provision bởi hệ thống**, với quyền phù hợp.
2. Dùng đường dẫn tuyệt đối cho binary và những file config quan trọng.
3. Đọc file dữ liệu từ một thư mục riêng, không tự chạy executable trong đó.
4. Không tự `source`/dot-source những file do user upload.
5. Giữ quyền ghi của process nhỏ nhất cần thiết.

Ngay cả khi `PATH` an toàn, `./helper` trong một CWD không tin cậy vẫn là hành động chạy mã của người khác.

## 6. Windows: CMD thường xét current directory khi tìm lệnh

Trên Windows, CMD có tập quy tắc tìm external commands chịu ảnh hưởng của tên lệnh, extension, current directory, PATH và thiết lập hệ thống.

**Khác PowerShell:** ở các cấu hình CMD thông dụng, command trần có thể được tìm thấy trong **current directory** trước các thư mục PATH. Vì thế không thể sao chép kết luận “PATH của tôi không có `.` nên CWD không có rủi ro” từ Bash sang CMD.

### 6.1. Ví dụ giả định

```text
Current directory: C:\Work\Untrusted
PATH: C:\Windows\System32;C:\TrustedTools

C:\Work\Untrusted\analyze.cmd
C:\TrustedTools\analyze.exe
```

Với `analyze` không kèm phần mở rộng, kết quả còn phụ thuộc CMD search rules và `PATHEXT`. Một file script/command trong CWD có thể được ưu tiên trong một số cấu hình.

**Không chạy `analyze` trong thư mục không tin cậy** nếu bạn không biết target thực sự.

### 6.2. `NoDefaultCurrentDirectoryInExePath` có giới hạn

Windows có environment variable/behavior liên quan `NoDefaultCurrentDirectoryInExePath` trong một số cơ chế tìm executable qua Windows APIs. Nhưng:

- Đây không phải bảo đảm cho **mọi** chương trình, shell, shortcut, file association hay loader.
- API và phiên bản Windows có thể tìm theo thứ tự khác nhau.
- Chương trình có thể tự chọn CWD hoặc nhận một đường dẫn khác.
- Việc đặt một environment variable không thay thế kiểm soát thư mục/lookup.

Phòng vệ mạnh hơn là dùng **đường dẫn executable đầy đủ và nguồn đáng tin**, cộng với working directory hợp lý, không dựa vào một biến môi trường như sandbox.

## 7. Windows `PATHEXT` và tên lệnh không kèm đuôi

Windows/CMD có biến `PATHEXT` hỗ trợ chọn extension executable/script khi người dùng gõ tên không có extension.

Ví dụ một cấu hình có thể chứa:

```text
.COM;.EXE;.BAT;.CMD
```

Thứ tự và nội dung có thể bị thay theo process/launcher. `PATHEXT` không phải danh sách tin cậy; thêm một phần mở rộng script vào đầu có thể làm thay đổi lựa chọn command.

### 7.1. Vì sao phải kiểm tra cả tên và phần mở rộng?

Nếu bạn gõ `build`, có thể có:

```text
build.exe
build.cmd
build.bat
```

và quy tắc lựa chọn phụ thuộc shell/OS config. `build.cmd` có **một tầng CMD parsing riêng**, khác lời gọi `.exe` trực tiếp; dấu `%`, `!`, `&`, `|` và quoting có thể bị xử lý lại.

Khi cần binary cụ thể, tránh reliance vào tên trần không extension, nhất là trong script có quyền cao.

### 7.2. Chỉ đọc môi trường CMD

```bat
echo %CD%
echo %PATH%
echo %PATHEXT%
where.exe build
```

`where.exe build` là công cụ chẩn đoán, không chứng minh mọi consumer Windows API sẽ chọn đúng candidate theo cùng thứ tự.

## 8. PowerShell không mặc định chạy file ở CWD chỉ bằng tên trần

Trong PowerShell, một file executable/script nằm ở CWD thường phải được gọi tường minh qua đường dẫn tương đối hoặc tuyệt đối:

```powershell
# Chỉ khi file thuộc workspace tin cậy của bạn:
# & '.\my-tool.exe'
# & './my-script.ps1'
```

Điều này giảm một lớp accidental CWD lookup so với CMD, nhưng **không biến working directory thành an toàn**.

### 8.1. Những cách vẫn có thể bị ảnh hưởng

- Người viết chủ động gọi `.\tool.exe` từ CWD không tin cậy.
- `PATH` chứa CWD/đường dẫn repo.
- Alias/function che tên application.
- Profile nạp module từ directory không tin cậy.
- `Import-Module` hoặc dot-source file theo path không đáng tin.
- Executable native được gọi từ PowerShell **tự tìm** DLL/plugin/config theo search rules của nó.

### 8.2. Xem toàn bộ ứng viên tên command

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition

Get-Command git -CommandType Application -All |
    Select-Object Name, Source
```

Đây là **quan sát**, không phải một security audit toàn diện. Tên `git` có thể có alias/function/trình wrapper; lệnh trả về path ở thời điểm gọi không kiểm chứng quyền ghi hoặc tính toàn vẹn của file.

## 9. `where`, `which`, `command -v`, `type` và cache: dùng đúng công cụ

Các công cụ có mục đích gần nhau nhưng ngữ nghĩa khác nhau.

| Môi trường | Lệnh tham khảo | Cảnh báo |
| --- | --- | --- |
| Bash | `type -a name` | Hiển thị alias/function/builtin và đường dẫn theo khả năng Bash. |
| Bash/POSIX shell | `command -v name` | Có thể trả tên function/builtin, không chỉ binary. |
| Bash | `type -P name` | Tập trung tìm pathname executable, Bash-specific. |
| Linux/macOS | `which name` nếu có | Là utility ngoài; có thể không hiểu alias/functions của shell. |
| PowerShell | `Get-Command name -All` | Gồm nhiều command types; phân biệt `Application`. |
| CMD | `where.exe name` | Cho candidates, không mô phỏng mọi shell/API precedence. |
| Windows PowerShell | `where.exe name` | Tránh alias `where` của `Where-Object`. |

### 9.1. Bash có thể ghi nhớ đường dẫn lệnh

Bash có cơ chế **hash table** giúp tránh tra lại PATH cho một số commands. Khi PATH hoặc file thay đổi, chẩn đoán có thể cần xem/bỏ cache trong shell hiện tại:

```bash
hash
# Bash-only: làm sạch cache lệnh trong phiên nếu thật sự cần chẩn đoán.
# hash -r
```

`hash -r` không sửa executable trên đĩa hay xử lý thư mục không đáng tin. Nó chỉ thay trạng thái lookup cache của shell. Nếu PATH tiếp tục trỏ vào thư mục bị kiểm soát, lần tìm lại vẫn có thể chọn file giả.

### 9.2. Shell resolution khác native process APIs

`Get-Command`, `type` hoặc `which` không mô phỏng hoàn toàn `execve`, `CreateProcessW`, `SearchPathW` hoặc cơ chế loader. Khi điều tra một chương trình launch child, phải xem **API thực và arguments của launcher**, không chỉ chạy `which` trên máy dev.

## 10. PATH hijacking không cần dấu chấm hoặc command injection

Một ngộ nhận: “Không có `.` trong PATH và đã quote tên file thì ổn”.

Giả sử:

```text
PATH=/workspace/bin:/usr/bin
```

`/workspace/bin` là thư mục do pipeline checkout tạo ra, có quyền ghi từ một nhánh không đáng tin. Chỉ cần đặt executable cùng tên trong đó đã đủ thay tool chuẩn, dù PATH không chứa `.`.

### 10.1. Quoting không chứng minh executable identity

```bash
"$tool" "$input"
```

Quote `$tool` giúp không bị word splitting/globbing khi shell phân tích chuỗi. Nhưng nếu biến `tool` chứa path tới binary giả, shell vẫn chạy **đúng path giả đó**.

Tương tự:

```powershell
& $tool $input
```

Call operator `&` không xác minh trust của `$tool`.

### 10.2. Đường dẫn tuyệt đối tốt hơn nhưng không phải bùa hộ mệnh

Dùng:

```text
/usr/bin/some-tool
C:\Windows\System32\some-tool.exe
```

có thể tránh một số PATH lookup, nhưng vẫn phải xét:

- File thực có bị thay không?
- Các thư mục cha có writable bởi người không tin cậy không?
- Có symlink/reparse point chuyển hướng không?
- Tool có tự nạp plugin/DLL/config từ nơi khác không?
- Có sự khác biệt OS/architecture/installation path không?
- Giai đoạn kiểm tra và thực thi có **race** không?

Không coi việc string bắt đầu bằng `/usr/bin` hoặc `C:\Windows` là bằng chứng đã xác minh file.

## 11. Quyền của từng thư mục PATH mới quyết định ranh giới tin cậy

Một PATH trông “chuẩn” vẫn nguy hiểm nếu bất kỳ entry được dùng sớm có quyền ghi quá rộng.

### 11.1. Unix/Linux/macOS: ai được quyền thay file?

Ví dụ chỉ đọc các thư mục bạn được phép quan sát:

```bash
printf 'PATH=%s\n' "$PATH"
ls -ld /usr/bin /usr/local/bin
```

`ls -ld` với các đường dẫn tuyệt đối đã chọn là ví dụ quan sát phổ biến trên Unix-like. Output mode/owner chỉ là snapshot; vẫn cần xét ACL, mount options, symlink và namespaces.

Để kiểm tra một path cụ thể, phải xét **mọi thư mục cha** có thể cho phép rename/replace entry, không chỉ mode của executable.

### 11.2. Windows: DACL và reparse points

Trên NTFS, ownership, DACL/ACE và inherited permissions quyết định ai có thể thay file hoặc sửa directory. Một chương trình nằm trong `C:\TrustedTools` nhưng thư mục cho phép nhóm người dùng thông thường tạo hoặc thay file vẫn có thể bị hijack.

**Không sửa ACL bằng cách cho Everyone Full Control** chỉ để job hết báo Access Denied.

### 11.3. Path lookup và quyền thực thi

Một file có execute bit ở Linux không tự đáng tin; nó chỉ biểu thị một điều kiện OS cho phép chạy. Ngược lại, executable không có execute bit có thể bị nạp như dữ liệu/script bởi một interpreter được gọi tường minh theo ngữ nghĩa phù hợp.

Hãy phân biệt **có thể chạy** với **nên chạy**.

## 12. Symlink, junction và race khi kiểm tra executable

Một chương trình kiểm tra:

```text
resolve /trusted/bin/tool
check owner/signature
...
execute /trusted/bin/tool
```

Giữa kiểm tra và chạy, một attacker có quyền lên directory hoặc link có thể thay entry theo điều kiện filesystem. Đây là dạng **TOCTOU**.

### 12.1. Vì sao kiểm tra path string là chưa đủ?

- `/trusted/bin/tool` có thể là symlink trỏ ra ngoài.
- Một directory cha có thể là symlink/junction/reparse point.
- Một bind mount/volume có thể làm nội dung thay đổi.
- Một binary có thể ghi đè in-place nếu quyền cho phép.
- Kiến trúc container/CI có thể ghép overlay layers khác nhau.

### 12.2. Cách giảm rủi ro theo độ nghiêm ngặt

- Dùng filesystem directories do admin/service account sở hữu, quyền ghi hạn chế.
- Không để untrusted users thay executable hoặc parent directory.
- Pin dependency hash/signature/package source khi cần.
- Dùng code signing/integrity checks và APIs mở file an toàn trong hệ nhạy cảm.
- Trong một số Unix APIs, có thể sử dụng file descriptors để giảm khoảng kiểm tra/execute, nhưng triển khai cụ thể cần đúng OS và interpreter semantics.
- Giảm đặc quyền của process dù executable bị thay.
- Không xây “trusted executable validator” chỉ bằng `Test-Path` hay `stat` rồi sleep.

Không có một câu lệnh shell đơn giản loại bỏ mọi race nếu đối tượng đích đang được attacker có quyền đổi.

## 13. Tệp khởi động là mã được chạy ở thời điểm nhạy cảm

Khi shell khởi động, nó có thể đọc những file cấu hình nhất định và **thực thi nội dung như shell code**.

Đây là điểm khác với một file cấu hình chỉ chứa dữ liệu. Một dòng trong profile có thể:

- Đặt hoặc thay PATH.
- Khai báo alias/function che command.
- Gọi executable ngay lập tức.
- Nạp một file khác qua `source`, `.`, dot-sourcing.
- Chỉnh environment của mọi process con.
- Thêm plugin/module paths.
- In ra stdout/stderr, làm hỏng giao thức automation.
- Truy cập credential mà shell process có quyền sử dụng.

Vì thế, **ai có thể sửa file khởi động** chính là một phần threat model của tài khoản chạy job.

### 13.1. Đừng tin “người dùng chưa gõ lệnh gì”

Một terminal vừa được mở hoặc một shell do script khác gọi có thể đã nạp startup files. Mã có thể chạy **trước khi prompt xuất hiện**.

Đối với automation, phải hỏi: **launcher sử dụng shell nào, interactive/login không, có file startup nào được đọc và environment nào được kế thừa?**

## 14. Bash startup files: login, interactive và non-interactive

Bash không đọc một tập file giống nhau cho mọi lần khởi chạy. Những trường hợp thường gặp:

| Bash mode | File thường được đọc theo các điều kiện phù hợp |
| --- | --- |
| Login shell | `/etc/profile` và một trong các file user như `~/.bash_profile`, `~/.bash_login`, `~/.profile` theo thứ tự/quy tắc Bash. |
| Interactive non-login shell | `~/.bashrc` và đôi khi system configuration tùy distro. |
| Non-interactive Bash script | Thường không đọc `.bashrc` mặc định; có thể đọc file chỉ bởi biến **`BASH_ENV`**. |
| `bash --noprofile` | Không đọc login startup files theo chức năng option. |
| `bash --norc` | Không đọc `.bashrc` cho interactive shell theo chức năng option. |

Chi tiết có thể khác khi Bash được gọi tên `sh`, qua SSH/rsh daemon, POSIX mode hoặc distro integration; cần kiểm tra **đúng phiên bản và invocation**.

### 14.1. `.bash_profile` thường nạp `.bashrc`

Một pattern thường thấy:

```bash
# Chỉ minh họa cấu trúc, không tự động tạo/sửa file này.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

Nếu file login nạp `.bashrc`, nội dung `.bashrc` có thể chạy trong login session dù bản thân Bash lựa chọn file login trước. Một `.bashrc` bị attacker sửa trở thành **đường thực thi trong mọi lần login liên quan**.

### 14.2. Startup files ở `/etc` có phạm vi rộng hơn

Các file system-level như `/etc/profile` hoặc cấu hình distro có thể ảnh hưởng nhiều tài khoản. Một script tự nâng quyền để sửa chúng gây hậu quả cho mọi phiên shell tương lai.

Không thử nghiệm bằng cách chỉnh startup file hệ thống trên máy dùng chung.

## 15. `BASH_ENV`: biến môi trường làm script non-interactive nạp mã

Với một số chế độ non-interactive Bash, nếu `BASH_ENV` được đặt, Bash có thể **mở rộng giá trị và đọc file được chỉ ra** khi khởi chạy. Đây là điểm quan trọng vì nhiều CI systems chạy `bash -c` hoặc `bash script.sh`.

Một biến môi trường tưởng như vô hại có thể thay **script được thực thi trước mã công việc chính**.

### 15.1. Tình huống giả định

```text
Parent environment:
    BASH_ENV=/workspace/untrusted/setup.sh

Launcher:
    bash -c 'run-safe-command'
```

Trong ngữ cảnh Bash non-interactive phù hợp, file `setup.sh` có thể được nạp trước lệnh chính. Nếu workspace không tin cậy, một job có quyền secrets có thể chạy mã từ đó.

**Không tự tạo và đặt `BASH_ENV` vào file lạ để thử trong CI có credential.**

### 15.2. `--noprofile --norc` không thay thế việc kiểm soát environment

Hai options này liên quan login profiles và `.bashrc`; chúng **không nên được coi là bảo đảm chung rằng mọi chế độ non-interactive đều bỏ qua `BASH_ENV`**.

Một launcher muốn môi trường sạch phải xác định rõ:

- Có sử dụng Bash thật hay shell khác?
- Parent environment có `BASH_ENV` không?
- Có thể loại bỏ/kiểm soát biến đó trước khi khởi động child không?
- Có cách nạp cấu hình an toàn từ nguồn đã xác minh không?

Không chỉ lặp lại câu “chạy `bash --noprofile --norc` là sandbox”.

## 16. `ENV` của shell POSIX và startup của zsh

Các shell có quy tắc riêng:

- POSIX-compatible interactive shell có thể dùng biến `ENV` để xác định startup file theo điều kiện shell.
- Bash khi được gọi như `sh`, hoặc ở POSIX mode, có chi tiết startup khác khi gọi là `bash`.
- zsh có các file như `.zshenv`, `.zprofile`, `.zshrc`, `.zlogin` ở những mode tương ứng.
- zsh có biến `ZDOTDIR` giúp chọn vị trí user startup files theo cấu hình.

### 16.1. `.zshenv` cần đặc biệt chú ý

zsh thường đọc `.zshenv` trong nhiều mode, kể cả non-interactive theo cơ chế zsh. Nếu đặt logic nặng, output diagnostics hoặc code chưa tin cậy ở đây, **mọi invocation zsh tương ứng** có thể bị ảnh hưởng.

Không giả định zsh đọc `.bashrc` hoặc `BASH_ENV` như Bash. macOS có thể dùng zsh làm interactive login shell mặc định, nhưng một script có shebang `#!/bin/sh` không tự trở thành zsh.

### 16.2. Không tự “source mọi profile”

Một anti-pattern để có PATH mong muốn:

```sh
# KHÔNG áp dụng tùy tiện:
# . ~/.profile
# . ~/.bashrc
# . ~/.zshenv
```

Một file được thiết kế cho **shell cụ thể, mode cụ thể** có thể thực hiện lệnh không phù hợp hoặc phụ thuộc biến interactive. Dot-source nó từ một script có quyền cao còn đưa mã của tài khoản/nhánh khác vào cùng process.

Thay vì source mọi thứ, **cấu hình những environment variables cần thiết ở job launcher**.

## 17. PowerShell profiles: bốn scope và nhiều host

PowerShell có profile files theo tổ hợp:

- All Users / Current Host.
- All Users / All Hosts.
- Current User / Current Host.
- Current User / All Hosts.

Bạn có thể xem đường dẫn thực trong phiên:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Tên/đường dẫn thực phụ thuộc **PowerShell edition, phiên bản, OS và host**; Windows PowerShell 5.1 và PowerShell 7+ có thể không dùng cùng thư mục.

### 17.1. Profile là code, không chỉ là preferences

Trong profile, người dùng có thể khai báo:

```powershell
# Chỉ minh họa; KHÔNG yêu cầu chỉnh profile thật.
# function git { 'shadowed command' }
# Set-Alias deploy Invoke-SomethingElse
```

Một function/alias có thể che `git` hoặc `deploy` khi script sử dụng tên trần trong đúng scope. Profile cũng có thể tự gọi executable hoặc import module trước khi bạn thấy prompt.

### 17.2. `pwsh -NoProfile` giúp loại bỏ một nguồn biến thiên

Một launcher automation có thể gọi:

```powershell
# Minh họa khi pwsh và script đã được kiểm tra:
# pwsh -NoProfile -NonInteractive -File ./job.ps1
```

`-NoProfile` tránh nạp **PowerShell profile scripts** theo cơ chế host. Nhưng nó **không**:

- Xóa variables đã được parent truyền vào.
- Bảo vệ PATH khỏi thư mục không tin cậy.
- Ngăn script tự `Import-Module` hoặc dot-source file lạ.
- Biến process thành sandbox.
- Thay Windows execution policy/permissions.
- Loại bỏ tất cả startup/config của shells khác đã chạy trước đó.

### 17.3. Windows PowerShell 5.1 khác PowerShell 7

Executable:

```text
powershell.exe   Windows PowerShell 5.1
pwsh.exe         PowerShell 7+ trên Windows
pwsh            PowerShell 7+ trên Linux/macOS
```

Một Scheduled Task gọi `powershell.exe` sẽ không tự chuyển sang PowerShell 7 chỉ vì máy cài thêm nó. Phải kiểm tra executable path, host args và `$PSVersionTable` thực.

## 18. PowerShell dot-sourcing và module loading

Trong PowerShell, dấu chấm trước một script path có thể **dot-source** script vào current scope:

```powershell
# Chỉ minh họa cú pháp với file đáng tin:
# . ./helpers.ps1
```

Dot-sourcing khác với đọc file như dữ liệu. Nó có thể thực thi code, khai báo/thay functions và variables trong scope gọi.

### 18.1. Kỹ thuật thuận tiện nhưng cần ranh giới tin cậy

Nếu một script chạy elevated và dot-source một file ở workspace do PR chưa tin cậy kiểm soát, code từ PR có thể chạy với quyền elevated.

Không lấy một file như `.env`, `settings.txt` hoặc Markdown rồi dot-source vì “nó có vài biến cần dùng”. Dùng parser dữ liệu rõ ràng (JSON/YAML với thư viện đáng tin, policy phù hợp) thay vì coi data file là shell script.

### 18.2. `PSModulePath` cũng là đường tìm mã

`$env:PSModulePath` cho PowerShell biết các nơi tìm modules. Nếu thư mục không tin cậy được thêm sớm và có module trùng tên, `Import-Module` có thể nạp **mã không mong muốn**.

```powershell
$env:PSModulePath
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

`Get-Module -ListAvailable` là discovery; **không tự import module lạ** để thử. `Import-Module` có thể thực thi mã từ module.

### 18.3. Execution policy không là security boundary

Windows PowerShell execution policy có thể giúp hạn chế một số cách khởi chạy script, nhưng **không phải cơ chế bảo mật đầy đủ ngăn người dùng chạy mã tùy ý**.

Không dùng `Set-ExecutionPolicy Bypass` toàn máy làm cách giải quyết module/path bị sai hoặc profile bị hijack. Phải điều tra nguồn code, quyền directory và trust policy thật.

## 19. CMD AutoRun: một điểm khởi động riêng của Windows

Trên Windows, CMD có hỗ trợ thiết lập **AutoRun** thông qua các registry values ở những vị trí như:

```text
HKEY_CURRENT_USER\Software\Microsoft\Command Processor
HKEY_LOCAL_MACHINE\Software\Microsoft\Command Processor
```

Một giá trị `AutoRun` ở đúng nơi/cấu hình có thể khiến **command** được thực thi khi `cmd.exe` khởi tạo trong các mode phù hợp.

### 19.1. `cmd.exe /D` có mục đích gì?

`/D` dùng để vô hiệu hóa xử lý AutoRun registry commands cho invocation CMD đó theo contract của CMD:

```bat
rem Chỉ minh họa launcher khi cần CMD:
rem cmd.exe /D /C "echo environment ready"
```

Nhưng `/D` **không**:

- Xóa PATH/CWD hijacking.
- Bảo vệ `.bat` được gọi khỏi code injection.
- Xóa toàn bộ environment inherited từ parent.
- Ngăn mọi launcher/plugin khác.
- Thay kiểm soát registry permissions.

### 19.2. Chỉ đọc và xác minh theo policy

Không tự chỉnh `HKCU`/`HKLM` của máy dùng chung. Một Admin có thể dùng registry auditing/Group Policy theo quy trình quản trị để kiểm tra giá trị AutoRun khi có sự cố.

**Đừng nhầm CMD AutoRun registry với Windows Startup folder, Run keys hoặc PowerShell profile**: chúng là những cơ chế khác nhau, với thời điểm và phạm vi khác nhau.

## 20. Shell startup không phải nguồn duy nhất của mã tự nạp

Một ứng dụng có thể dùng environment variables hoặc config paths khác để tự nạp mã, ví dụ:

| Biến/cơ chế | Consumer ví dụ | Rủi ro |
| --- | --- | --- |
| `BASH_ENV` | Non-interactive Bash theo điều kiện. | Nạp file shell code trước script. |
| `ENV` | POSIX-like interactive shell theo điều kiện. | Startup code trong shell phù hợp. |
| `ZDOTDIR` | zsh startup location. | Thay nơi shell tìm startup files. |
| `PSModulePath` | PowerShell module discovery. | Nạp module giả/trùng tên. |
| `PYTHONPATH` | Python module search. | Import module khác nguồn. |
| `NODE_OPTIONS` | Node.js runtime options theo version. | Thay runtime behavior, có option tác động preload. |
| `RUBYOPT` | Ruby runtime options. | Thay flags và code loading theo runtime. |
| `LD_PRELOAD` | Linux dynamic loader trong điều kiện được phép. | Preload shared library; có giới hạn ở secure-execution mode. |
| `DYLD_*` | macOS dynamic loader trong điều kiện được phép. | Điều khiển dynamic loading, chịu SIP/platform restrictions. |
| Tool-specific plugin dirs | Compiler/build/package manager. | Tìm và nạp plugin/config từ nơi khác. |

Bảng trên minh họa **các mặt phẳng cấu hình**, không khẳng định mọi biến luôn có tác dụng trong mọi OS/runtime/privilege mode.

### 20.1. `PATH` không đồng nghĩa mọi search path

Một Python process có thể tìm đúng `/usr/bin/python3` qua PATH nhưng import sai module vì `PYTHONPATH` hoặc thư mục script. Một PowerShell process có thể tìm đúng `pwsh` nhưng import sai module vì `PSModulePath`.

Cần đặt câu hỏi: **thành phần nào đang tìm mã?** Shell, interpreter, package manager hay loader?

### 20.2. Secret injection làm tăng hậu quả

Nếu automation được cấp database credentials/API token qua environment, một chương trình giả được chọn qua PATH có thể truy cập các secret mà process nhận theo OS permissions.

Vì thế, hạn chế secret scope, không cung cấp secret cho build scripts của repository không tin cậy và tách CI jobs privileged khỏi untrusted pull-request execution.

## 21. Phân biệt executable hijacking với library loading

**Executable hijacking:** launcher chọn sai file chương trình khi phân giải tên lệnh.

**Library hijacking/sideloading:** launcher đã chọn đúng executable, nhưng executable hoặc runtime loader nạp **shared library/plugin** không mong muốn.

Trên Windows, cơ chế DLL search order phụ thuộc API, Safe DLL search mode, KnownDLLs, application directory, DLL redirection, package model, flags và nhiều điều kiện khác. Trên Linux, ELF loader có các nguồn như RUNPATH/RPATH, ld configuration, môi trường loader và những hạn chế khi chạy privileged. macOS có dyld rules/frameworks và các bảo vệ riêng.

### 21.1. Vì sao không nên chỉ “sửa PATH” khi tool nạp DLL lạ?

Một ứng dụng có thể dùng:

- DLL ngay trong application directory.
- Plugin directory tự khai báo.
- Relative path để mở shared library.
- Environment loader được process nhận.
- Config/manifest do package cung cấp.

Đường tìm library không nhất thiết giống tìm executable qua shell PATH.

### 21.2. Nguyên tắc phòng vệ

- Dùng loading APIs và flags an toàn theo OS.
- Pin/verify dependencies trong trusted directories.
- Không đặt library/plugin do user upload cạnh privileged executables.
- Hạn chế writable application directories.
- Không lạm dụng “current directory” cho plugin discovery.
- Dùng package signatures/integrity attestation khi policy yêu cầu.

**Không thể bảo vệ mọi dynamic library bằng cách chỉ đặt `/usr/bin` trước PATH.**

## 22. `source` và `.env`: dữ liệu không được tự biến thành mã

Một file `.env` thường chứa các cặp key-value, nhưng cú pháp và cách nạp phụ thuộc tool. Một anti-pattern:

```bash
# KHÔNG áp dụng cho file từ nguồn không tin cậy:
# . ./.env
```

Dấu `.` trong POSIX shell là **source**, nghĩa là chạy file bằng ngữ nghĩa shell. Nếu nội dung `.env` chứa command substitution, function hoặc lệnh khác, nó có thể chạy mã.

### 22.1. Thao tác biến môi trường đúng cách

Nếu dữ liệu cấu hình đến từ người dùng hoặc repository chưa tin cậy:

- Dùng parser chuyên cho **format dữ liệu**.
- Validate tên biến/value và giới hạn length.
- Không đưa input vào `eval`, `Invoke-Expression`, `source`, dot-source hoặc `cmd /c` string.
- Đặt environment scope **chỉ cho child process** cần giá trị.
- Không log nguyên secret hoặc connection string.

Với các file shell script đáng tin thuộc chính project, source có thể là kỹ thuật hợp lệ; điểm quyết định là **đã chấp nhận chạy code từ file ấy hay chưa**.

## 23. PATH và các tiện ích build/test trong repository

Build systems thường tìm tools từ:

- `node_modules/.bin`, `.venv/bin`, virtualenv `Scripts`, toolchain caches.
- Local package manager shims.
- Repo `scripts`/`bin`.
- Compiler/build plugin paths.
- CI runner preinstalled tools.
- Cache được tải về trước đó.

Các thư mục này có thể hoàn toàn hợp lệ **khi repository và dependencies là nguồn đáng tin**, nhưng không mặc định an toàn trước PR từ người ngoài.

### 23.1. Cùng tên executable, khác provenance

Một job gọi `eslint` có thể tìm local package binary; một job gọi `terraform` có thể tìm shim cache; một job gọi `git` có thể bị shadow bởi wrapper trong PATH.

Cần kiểm tra:

1. PATH của process job.
2. Candidate executable thực được chọn.
3. Ai có quyền thay candidate và những thư mục cha.
4. Tool version/hash/signature/package provenance.
5. Secrets và quyền của process khởi chạy.
6. CWD có bị user-controlled input chi phối không.

### 23.2. Dependency scripts là mã

Package manager lifecycle scripts, build hooks và repository-local tools có thể **chủ động thực thi mã**. Đặt đường dẫn trong PATH chỉ là một cách thực thi; không được coi việc dependency cài thành công là xác minh trust.

Nếu PR chưa tin cậy cần chạy tests, hãy dùng runner cô lập, secret-free và quyền tối thiểu, không chạy cùng context có deploy credentials.

## 24. Git hooks, editor và IDE: những đường chạy mã khác

Khi làm việc trong repository, shell startup không phải điểm chạy mã duy nhất:

- Git hooks có thể chạy ở các sự kiện Git theo cấu hình hooks path.
- IDE tasks/extension activation có thể khởi chạy scripts.
- Build/test tools có thể đọc config hoặc plugin từ repository.
- `direnv` và công cụ tương tự có thể thay environment khi đổi thư mục nếu người dùng **đã cài hook và cấp trust**.
- Editor terminals có thể nạp một profile khác terminal ngoài.

**Đừng mở repository chưa tin cậy bằng automation context có secrets** rồi cho mọi hooks/extensions/scripts tự chạy. Kiểm tra chính sách trust của IDE, SCM và package manager.

### 24.1. Cẩn trọng với “mở một thư mục là nó chạy”

Một số công cụ có tính năng auto-load environment khi vào directory. Nếu cấu hình tin cậy không đúng, việc thay CWD có thể kích hoạt code hoặc thay PATH trước khi bạn gõ lệnh.

Đây là lý do **directory trust** nên được coi là một quyết định bảo mật độc lập, không chỉ là tiện ích developer.

## 25. `sudo`, privilege boundary và environment

Trên Unix-like, `sudo` có chính sách kiểm soát environment, PATH, command selection và user identity; các option/config như `env_reset` hoặc `secure_path` **phụ thuộc sudoers policy và hệ thống**.

### 25.1. Không dựa vào PATH của user khi chạy privileged

Một script privileged dùng:

```text
PATH=/home/untrusted/bin:/usr/bin:/bin
```

có nguy cơ chạy một command shadowed với quyền cao nếu launcher không đặt environment an toàn.

Đặc biệt nguy hiểm khi script nhận environment từ user không tin cậy rồi dùng tên lệnh không kèm path.

### 25.2. `sudo -E` không phải giải pháp portable

Tùy cấu hình, `sudo -E` yêu cầu giữ nhiều environment variables từ user context. Việc giữ PATH, loader variables hoặc startup-related variables có thể mở rộng ranh giới tin cậy.

Không khuyên dùng `sudo -E` mù quáng để “giữ PATH cho chạy được”. Nên xây allowlist cho những variables thật sự cần, provision executable paths phù hợp và dựa vào policy của admin.

### 25.3. Tên command trong policy có thể khác runtime

Một command được allow trong sudoers hoặc service config có thể có đường dẫn tuyệt đối; việc một script con chạy nhiều native commands **lại mở thêm** những lookup riêng. Cần audit **toàn execution chain**, không chỉ entrypoint.

## 26. Cron, systemd, launchd: môi trường không giống terminal

Một tác vụ scheduled chạy dưới account/working directory/environment do scheduler cung cấp, thường khác interactive login.

| Hệ | Nơi cấu hình thường gặp | Cần kiểm chứng |
| --- | --- | --- |
| Cron (Unix-like) | Crontab và môi trường cron. | `PATH`, `HOME`, shell được chọn, account, cwd, timezone. |
| systemd service/timer | Unit environment, manager state. | `ExecStart`, working directory, User, Environment, sandbox/privileges. |
| macOS launchd | Launch agent/daemon config. | `ProgramArguments`, `WorkingDirectory`, account/domain, environment. |
| Windows Task Scheduler | Task action, account, triggers. | `powershell.exe` vs `pwsh`, `Start in`, privileges, environment. |
| CI runner | Workflow config + runner image. | PATH injection, repo workspace, caches, secrets. |

### 26.1. Đừng dùng profile cá nhân như dependency

Một cron job có thể không đọc `.bashrc`; systemd service không tự đọc PowerShell profile; Task Scheduler có thể mở PowerShell với `-NoProfile`. Để job portable/reproducible, **khai báo environment và dependencies ngay trong job configuration**.

### 26.2. Đặt working directory rõ

Trên service/scheduler, dùng working-directory option có chủ đích. Nếu job tạo hoặc đọc file tương đối, CWD sai có thể dẫn đến file ở thư mục không tin cậy hoặc lỗi quyền.

Không chỉ sửa bằng `cd /tmp` vì `/tmp` thường là nơi nhiều tài khoản cùng ghi. Dùng service-owned directory phù hợp.

### 26.3. CWD và script location khác nhau

Một file `script.sh` trong `/opt/app` được gọi từ cron vẫn có thể chạy với CWD khác `/opt/app`; trong PowerShell `$PSScriptRoot` cũng khác `Get-Location`. Nếu script cần file cạnh nó, xác định path tường minh và tránh nạp code từ CWD ngoài ý muốn.

## 27. SSH, remote shell và biến từ phiên cha

Một script được gọi qua SSH có thể được khởi động bằng:

- Login shell.
- Non-login command shell.
- SSH subsystem đã cấu hình.
- Forced command hoặc environment do SSH server cho phép.
- Remote PowerShell remoting endpoint.

Các mode này có thể đọc **startup files khác nhau** và truyền **một tập environment khác nhau**.

### 27.1. Ví dụ rủi ro

Một người kiểm tra `ssh host` rồi gõ `which deploy-tool` thấy path đúng. Nhưng automation dùng:

```text
ssh host deploy-tool
```

có thể vào non-interactive shell với startup behavior/PATH khác, dẫn tới command khác hoặc không tìm được command.

Ngược lại, một file `BASH_ENV` do environment không tin cậy điều khiển có thể chỉ tác động non-interactive Bash, không lộ ra trong phiên terminal đã thử.

### 27.2. Chẩn đoán đúng remote context

- Dùng absolute executable path khi hợp đồng phù hợp.
- Ghi nhận shell/OS/UID và version trong log chẩn đoán **không tiết lộ secret**.
- Xác định login vs non-login, interactive vs non-interactive.
- Đọc chính sách SSH server/authorized environment theo quyền quản trị.
- Không giả định `$HOME`, `$PATH`, locale, `PSModulePath` giống terminal.
- Không dùng string-building từ input vào `ssh host "command ..."` nếu chưa phân biệt parser địa phương và parser từ xa.

## 28. Windows user scope, machine scope và process inheritance

Trên Windows, environment có các phạm vi như **Process, User, Machine** theo API và cơ chế lưu cấu hình. Một process hiện tại thường nhận snapshot environment khi được tạo từ parent/launcher phù hợp.

### 28.1. Thay PATH trong phiên hiện tại không sửa những phiên đang chạy

Trong PowerShell:

```powershell
$env:PATH
```

Chỉnh `$env:PATH` tác động process hiện tại và có thể ảnh hưởng children tạo sau đó; nó không tự cập nhật tất cả programs đã chạy từ trước.

### 28.2. PATH bị ô nhiễm có thể được truyền xuống nhiều thế hệ

```text
Explorer / service / IDE
  |
  +-- Terminal / PowerShell
        |
        +-- build script
              |
              +-- compiler / tool
```

Nếu parent truyền PATH có directory không tin cậy ở đầu, con cháu có thể tiếp tục dùng PATH đó trừ khi một thành phần tự kiểm soát environment.

### 28.3. `setx` không phải sửa PATH runtime một cách an toàn

`setx` và chỉnh registry environment persistence có behavior và limits riêng; không dùng chúng để test một job ngay lập tức. Sửa persisted User/Machine PATH có thể làm thay lựa chọn executable của những tiến trình mở trong tương lai, ảnh hưởng nhiều chương trình khác.

Dùng process-scoped environment khi có thể; quy trình cập nhật PATH toàn máy phải có review, rollback và ownership rõ.

## 29. Native process APIs: tránh shell không đồng nghĩa tránh path hijack

Ứng dụng Python, Node.js, Java, Go hoặc .NET có thể gọi executable trực tiếp mà không đi qua shell command string. Điều này giúp giảm **shell injection**, nhưng nếu executable vẫn là tên trần và launcher thực hiện search theo PATH, còn rủi ro chọn sai binary.

### 29.1. Python `subprocess`

Minh họa:

```python
import subprocess

# Bản tốt hơn khi path và args đến từ cấu hình đã xác minh.
tool = "/usr/bin/printf"  # Ví dụ Linux; không portable sang Windows.
args = ["%s\n", "safe data"]

result = subprocess.run(
    [tool, *args],
    check=True,
    shell=False,
    capture_output=True,
    text=True,
    timeout=5,
)
print(result.stdout)
```

Ví dụ dùng executable path cụ thể trên Linux; **không có ý định áp dụng nguyên path cho Windows/macOS**. `shell=False` và mảng arguments tránh một số lớp shell parsing, nhưng không chứng nhận `tool` thật sự là binary được tin.

### 29.2. Node.js, Java, Go và .NET

Các API như Node `spawn`/`execFile`, Java `ProcessBuilder`, Go `os/exec` và .NET `ProcessStartInfo` thường có cách nhận executable path và arguments. Hãy kiểm tra:

- Nếu executable chỉ là `"tool"`, runtime có tra PATH không?
- Có parser shell trung gian không?
- `cwd` và `env` của child là gì?
- Có tự nạp `.cmd`/`.bat` hoặc `sh -c` không?
- Có quy tắc Windows `CreateProcessW` và child-side argv parsing khác POSIX không?
- Có timeout, stdout/stderr handling và exit status rõ không?

**“Không dùng shell” là một kiểm soát quan trọng, nhưng không thay việc xác minh executable và dependency search.**

## 30. Windows `CreateProcess` search order và current-directory risk

Khi ứng dụng Windows gọi `CreateProcessW`, lựa chọn executable phụ thuộc cách truyền `lpApplicationName`, `lpCommandLine`, path đầy đủ/tương đối và các quy tắc hệ thống liên quan.

Trong một số trường hợp `lpApplicationName` là null và chương trình được chỉ ra bằng tên không đủ path, Windows có thể dùng **một thứ tự tìm kiếm gồm application directory, current directory, các system directories, Windows directory và PATH**, theo quy định và ngoại lệ của API/phiên bản.

### 30.1. Vì sao đây là rủi ro riêng?

Một ứng dụng Windows có thể gọi executable bằng API trực tiếp thay vì CMD/PowerShell. Do đó, ngay cả khi PowerShell yêu cầu `.\tool.exe` cho file CWD, một ứng dụng **khác** dùng Win32 search API vẫn có thể có current-directory lookup.

Không áp dụng “PowerShell không tìm CWD mặc định” thành luật cho mọi chương trình Windows.

### 30.2. Cách giảm rủi ro cho developer

- Xác định absolute path tới executable đáng tin.
- Khi API hỗ trợ, truyền application path tường minh thay vì chỉ nhúng tên vào command line string.
- Không dùng CWD không tin cậy làm nơi tìm executable.
- Kiểm soát handles/environment inheritance.
- Dùng loader flags/paths an toàn cho DLL riêng.
- Kiểm tra đường dẫn và quyền trong context thực của service/worker.

Đừng tự viết lại toàn bộ Win32 search order trong script rồi mặc định đúng với mọi Windows release, packaged app hay file association.

## 31. Ví dụ Bash: kiểm tra đường tìm lệnh mà không chạy binary lạ

Một quy trình **chỉ đọc** có thể dùng trong terminal tự sở hữu:

```bash
printf 'Current directory: %s\n' "$PWD"
printf 'PATH: %s\n' "$PATH"

type -a git
command -v git
```

### 31.1. Xem có empty PATH entry không

Bash có thể đọc các entry PATH theo dấu `:`. Trong thực hành, chỉ cần nhìn giá trị đã được in và kiểm tra các trường hợp:

```text
: at start
:: in the middle
: at end
.
```

Nếu biến PATH dài và khó đọc, có thể dùng parser riêng để phát hiện empty/relative entries. Không tự “sửa” PATH của service production trong lúc điều tra; chỉ ghi nhận và đề xuất một cấu hình mới đã kiểm thử.

### 31.2. Soát function/alias shadowing

Trong Bash:

```bash
type -a git
alias
```

`alias` chỉ liệt kê aliases ở shell hiện tại; functions còn có thể tồn tại. `type -a` với tên cụ thể giúp phân biệt. Đừng in toàn bộ shell environment/secrets lên log công khai.

### 31.3. Điều gì không thể chứng minh chỉ bằng các lệnh trên?

- Rằng executable không bị sửa sau lúc kiểm tra.
- Rằng shared libraries/plugins đều đáng tin.
- Rằng chương trình thực thi trong một child khác có cùng PATH/CWD.
- Rằng một startup hook chưa thực thi code trước đó.
- Rằng shell có quyền file/namespace giống production.

Chẩn đoán là **thu thập bằng chứng**, không tự động là xác minh bảo mật hoàn chỉnh.

## 32. Ví dụ PowerShell: kiểm tra ứng viên command và PATH chỉ đọc

Ví dụ hoạt động trong PowerShell 7+ hoặc những bản hỗ trợ các cmdlets được dùng:

```powershell
$separator = [IO.Path]::PathSeparator

'Current PowerShell location:'
Get-Location

'Command candidates for git:'
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

'PATH entries:'
$env:PATH -split ([regex]::Escape([string]$separator)) |
    ForEach-Object {
        [pscustomobject]@{
            Directory = $_
            Empty     = ($_ -eq '')
            Relative  = (
                $_ -ne '' -and
                -not [IO.Path]::IsPathRooted($_)
            )
        }
    }
```

### 32.1. Vì sao chỉ liệt kê mà không sửa?

Một entry relative có thể mang ý nghĩa riêng trong một toolchain. Cần review phạm vi rồi mới thay cấu hình, đặc biệt khi team đã dựa vào nó. Script minh họa **không remove entry**, không đổi User/Machine PATH, không gọi executable được tìm.

### 32.2. Mọi path rooted đều đáng tin?

Không. Một đường dẫn tuyệt đối có thể trỏ vào thư mục user-writable hoặc network share, và có thể bị link/junction chuyển hướng. `[IO.Path]::IsPathRooted` trả lời câu hỏi **cú pháp**, không trả lời **ownership**.

### 32.3. Chú ý trên Windows

Các đường dẫn như `C:relative-to-drive` có semantics đặc thù; `IsPathRooted` và `IsPathFullyQualified` là hai phép kiểm tra khác nhau theo API/version. Khi xây executable allowlist, hãy dùng **fully-qualified trusted paths** và xem xét normalization/UNC/reparse points, không chỉ một boolean.

## 33. Launcher Bash an toàn hơn cho một tác vụ Linux xác định

Khi viết một launcher cho một OS đã biết, có thể đặt **một PATH allowlist tối thiểu** và dùng absolute executable paths.

Ví dụ **chỉ mô tả một job thử Linux**, không chạy thao tác privileged:

```sh
#!/bin/sh
set -eu

# Chỉ chọn những directories đã được owner hệ thống xác minh.
PATH=/usr/bin:/bin
export PATH

# Xóa các biến shell-startup do môi trường không tin cậy có thể truyền.
unset BASH_ENV ENV

# Không source file từ working directory.
# Không dựa vào ~/.profile hoặc ~/.bashrc.

# Chương trình này là ví dụ, không thao tác file/secret.
exec /usr/bin/printf '%s\n' 'Launcher reached a known executable'
```

### 33.1. Giới hạn rất quan trọng

- `#!/bin/sh` và `/usr/bin/printf` là paths **tùy OS/image**. Không dùng nguyên ví dụ trên Windows, macOS, Alpine cực tối giản hoặc hệ có layout khác mà chưa kiểm tra.
- Shebang được kernel/launcher xử lý **trước** khi script tự sửa PATH; nếu interpreter path bị thay hoặc launcher gọi shell khác, không được bảo vệ bởi việc gán PATH bên trong script.
- `unset BASH_ENV ENV` chỉ hạn chế các startup hooks liên quan **cho future child shells**; không hoàn tác mã đã chạy trong shell cha trước khi launcher bắt đầu.
- `PATH` chỉ là một environment variable; vẫn phải xét `PYTHONPATH`, `LD_PRELOAD`, module/plugin directories và dữ liệu config nếu child dùng.
- `exec` giảm một lớp wrapper process nhưng **không xác minh** executable hoặc các dynamic libraries nó nạp.

Đây là mẫu suy nghĩ về **đóng bớt ranh giới tin cậy**, không phải sandbox tuyệt đối cho code không tin cậy.

## 34. Launcher PowerShell: không phụ thuộc profile và tìm tool rõ

Một chương trình automation PowerShell có thể dùng các nguyên tắc:

```powershell
#requires -Version 7.0

$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
    throw 'Run this from a script file'
}

$toolPath = Join-Path -Path $PSScriptRoot -ChildPath 'trusted-tool'

if (-not (Test-Path -LiteralPath $toolPath -PathType Leaf)) {
    throw "Expected tool is missing: $toolPath"
}

# Không chạy tool ở đây: chỉ trình bày kiểm tra.
"Expected executable candidate: $toolPath"
```

### 34.1. Vì sao đây chưa phải kiểm tra trust hoàn chỉnh?

File có thể do repo chưa tin cậy thay hoặc symlink trỏ ra ngoài workspace. Nếu script được chạy với nhiều quyền, phải xác minh **ai có quyền sửa `$PSScriptRoot` và target**; không coi tệp “nằm cạnh script” mặc định đáng tin.

Khi job thực sự gọi executable:

- Dùng path đầy đủ đã được provision/verify.
- Truyền arguments như các phần tử, không ghép command text.
- Dùng `pwsh -NoProfile -NonInteractive` cho launcher khi thích hợp.
- Kiểm tra `$LASTEXITCODE` ngay sau native call.
- Giới hạn environment, secrets, cwd và output.
- Không dot-source config từ nơi không tin cậy.

## 35. Nguy cơ từ việc thêm thư mục toolchain vào đầu PATH

Một số hướng dẫn cài tool tự động thêm thư mục vào đầu PATH:

```text
PATH=<some-tool-directory>:<old-PATH>
```

Kỹ thuật này hữu ích cho virtualenv, language version managers và project tools, nhưng **đổi thứ tự lựa chọn mọi command trùng tên**.

### 35.1. Công việc cần kiểm tra trước

1. Thư mục mới do ai sở hữu?
2. Có writable bởi nhóm user khác hoặc PR checkout không?
3. File trong đó có được pin version/checksum?
4. Có tên tool trùng với system commands không?
5. PATH có được áp dụng chỉ trong **shell/job cụ thể** hay toàn máy?
6. Child processes có được nhận cùng PATH không?
7. Khi kết thúc job, PATH có được phục hồi nếu cần không?

### 35.2. Virtual environment không phải security boundary

Một Python virtualenv hoặc Node project-local bin đặt tools dự án trước PATH. Nó giúp quản lý dependencies, **không tự cô lập quyền OS**. Package script độc hại vẫn có quyền của người chạy; việc bật virtualenv không thay container sandbox, account isolation hoặc review dependencies.

## 36. CI chạy PR từ người ngoài: nơi nên giả định code không đáng tin

Một repository ở CI là đầu vào có thể bị sửa bởi contributor. Nếu workflow checkout code từ PR rồi chạy build scripts, đó thường là **thực thi code được gửi bởi PR**, không chỉ là kiểm thử dữ liệu.

### 36.1. Anti-pattern nguy hiểm

```text
1. Runner có deploy token và secret.
2. Checkout nhánh PR chưa tin cậy.
3. Thêm repo/bin vào đầu PATH.
4. Chạy "deploy-helper" bằng tên trần.
5. Tool được chọn từ repo/bin và có quyền thấy secret.
```

Dù tool không dùng `eval`, việc PATH đặt repository lên đầu đã tạo cơ hội thay executable.

### 36.2. Thiết kế an toàn hơn

- Chạy tests PR trên runner không có secret deploy.
- Dùng quyền ghi hạn chế và short-lived credentials khi có thể.
- Không để fork PR tự kiểm soát privileged job definitions hoặc executable path.
- Pin trusted actions/tool versions theo policy.
- Tách “build/test untrusted code” và “publish/deploy artifact” bằng trust boundary có kiểm tra provenance.
- Không cache executable từ untrusted run để privileged run sử dụng lại mà không verify.
- Xác minh nguồn binary và dependency script.
- Có approval gate cho hành động publish/deploy theo quy trình.

**Không có PATH allowlist nào cứu được một workflow cố ý chạy mã PR không tin cậy với toàn quyền deploy.** Đó là bài toán isolation, permissions và trust workflow.

## 37. Containers, WSL và môi trường từ xa

Một container có `PATH` riêng trong environment của process và filesystem/mount riêng. Một path `/usr/bin` bên trong container có thể khác `/usr/bin` trên host.

### 37.1. CWD hoặc volume mount có thể bị kiểm soát

Nếu container bind-mount repository từ host và chạy với CWD ở đó:

- Repo có thể chứa executable cùng tên.
- Scripts có thể đọc config/plugin ngay trong working directory.
- Permissions của container user có thể khác host user.
- Một startup script trong image có thể thay PATH.
- Secret mounts/environment có thể có quyền đọc khác nhau.

Không gắn secret production vào container đang chạy mã PR không tin cậy chỉ vì container có filesystem cô lập.

### 37.2. WSL: hai hệ command search khác nhau

Khi chạy Bash trong WSL, Linux PATH/ELF rules thường áp dụng cho Linux processes; khi gọi Windows executable thông qua WSL interop, lại có một lớp Windows executable lookup/argv semantics và mapping paths cần xem xét.

PowerShell Windows chạy `wsl.exe` vẫn là một Windows process trước khi tạo tác vụ Linux. Không coi WSL là “một PATH thống nhất” giữa CMD, PowerShell và Bash.

### 37.3. Remote hosts khác local

Một tool có đường dẫn an toàn ở máy local chưa chắc tồn tại trên remote. SSH/CI/scheduler có thể truyền environment khác. Đặt absolute path, identity và version kiểm chứng **trong context nơi process thực sự chạy**.

## 38. Tình huống: `git` tìm được nhưng bất ngờ chạy wrapper

**Triệu chứng:** `git` in thông điệp lạ hoặc gọi network khác dự kiến.

Cách điều tra ít xâm lấn:

1. **Không chạy thêm** một lệnh `git` nếu nghi binary bị giả.
2. Xem PATH/CWD của process hiện tại dưới account phù hợp.
3. Trong Bash dùng `type -a git`; trong PowerShell dùng `Get-Command git -All`.
4. Phân biệt alias/function/script/application và các candidates.
5. Kiểm tra permission/owner của executable và parent directories theo policy.
6. So hash/signature/package provenance với nguồn đáng tin.
7. Kiểm tra startup/profile/module injection.
8. Chạy xử lý sự cố trong môi trường cô lập/đã được người vận hành cho phép.

Không lập tức xóa file hoặc sửa profile; bằng chứng có thể quan trọng cho điều tra và có thể còn process đang sử dụng.

## 39. Tình huống: script chỉ lỗi khi `cd` vào repository

**Triệu chứng:** job ở `/opt/app` chạy đúng, vào `/workspace/repo` lại gọi tool khác.

Các nguyên nhân:

- PATH chứa `.` hoặc empty component.
- PATH chứa relative directory như `scripts` được hiểu theo CWD.
- Wrapper dùng `./tool`.
- File cấu hình/plugin được tìm từ CWD hoặc thư mục cha.
- `direnv`/IDE hook đã thay environment khi đổi directory.
- PATH được chèn repo-local `bin`.
- Symlink hoặc mount khiến path trỏ sang nơi khác.

Không chữa bằng cách cứng nhắc `cd /` trước mọi lệnh; script có thể cần đọc dữ liệu từ repository. Cần **tách đường dẫn code/executable tin cậy khỏi đường dẫn dữ liệu không tin cậy**.

## 40. Tình huống: cron chạy khác terminal tương tác

**Triệu chứng:** terminal gõ `report-tool` được; cron báo command not found hoặc chạy bản khác.

Kiểm tra:

- Cron chạy user nào?
- Shell thực cho cron command là gì?
- PATH/working directory do cron cung cấp?
- Có `.bashrc`, `.profile`, `BASH_ENV` hay profile nào được đọc?
- Script gọi `report-tool` bằng tên hay absolute path?
- Tool có trong trusted directory không?
- Có virtualenv/module dependency không?
- Output bị gửi đi đâu và exit code nào?
- Có cron parser nuances hoặc environment không được truyền?

**Đừng sửa cron bằng cách source toàn bộ `.bashrc`** nếu đây là một job có credentials; chuyển các biến tối thiểu vào job configuration.

## 41. Tình huống: PowerShell profile che công cụ chính thống

**Triệu chứng:** `Get-Command deploy` cho function thay vì application.

Điều tra:

1. `Get-Command deploy -All` để xem candidates.
2. Xác định function/alias được tạo từ profile, module hay session command nào.
3. Kiểm tra `$PROFILE` variants trong đúng host/edition.
4. Trong một phiên thử **không nạp profile** (được phép), so sánh kết quả.
5. Kiểm tra `PSModulePath` và nguồn module import.
6. Nếu chương trình native cần dùng, gọi absolute trusted executable path với argument list.
7. Đánh giá vì sao profile có quyền tạo function với tên này; không chỉ xóa function ngay trong phiên khi root cause còn tồn tại.

`-NoProfile` là một bước cô lập nguyên nhân, **không có nghĩa toàn bộ inherited environment đã sạch**.

## 42. Tình huống: lỗi trên Windows nhưng không trên Linux

Một script gọi `analyze` bằng tên không kèm extension:

- Trong Bash với PATH không có CWD, tool có thể được tìm từ `/usr/bin`.
- Trong CMD, CWD/`PATHEXT` và Windows lookup rules có thể chọn một `.cmd` hoặc `.exe` khác.
- Trong PowerShell, alias/function precedence và không implicit CWD execution khiến behavior khác CMD.
- Trong ứng dụng gọi `CreateProcessW` trực tiếp, search semantics lại phụ thuộc API arguments.
- Trên Linux, filename thường case-sensitive; trên Windows, nhiều thư mục thường case-insensitive.

Giải pháp là **xác định chính launcher**, path tuyệt đối và semantics của executable, không dùng một mẹo `which` cho cả ba hệ.

## 43. Quy trình phản ứng khi nghi PATH/profile bị can thiệp

Không mọi sự cố cần dừng toàn máy. Một quy trình hợp lý:

1. Xác định mức độ ảnh hưởng: tài khoản nào, host nào, secrets/credentials nào đã có trong process.
2. Ngừng những tác vụ **privileged nhạy cảm** có thể tiếp tục dùng môi trường bị nghi, theo quyền/quy trình vận hành.
3. Ghi nhận môi trường và command candidates ở mức cần thiết mà không lộ secrets vào logs.
4. Kiểm tra provenance/permissions/profile changes và các điểm tự nạp mã.
5. Nếu nghi compromise, phối hợp incident response để bảo toàn bằng chứng.
6. Cô lập runner/host hoặc rotate credentials theo chính sách khi có bằng chứng phù hợp.
7. Khôi phục binary/profile/CI configuration từ nguồn được xác minh.
8. Test trong môi trường ít quyền và sạch trước khi bật lại job.
9. Giám sát tái diễn và cập nhật policy.

Không dùng `rm -rf`, `taskkill /F` hay xóa mọi file `.bashrc` trên host như cách sửa nhanh; có thể làm mất dữ liệu, phá môi trường và xóa dấu vết cần điều tra.

## 44. Bảng đối chiếu phòng vệ theo từng tầng

| Tầng bị tấn công | Dấu hiệu | Kiểm soát ưu tiên |
| --- | --- | --- |
| User shell PATH | Tên lệnh trỏ vào repo/tmp/home khác dự kiến. | Trusted PATH allowlist, absolute executable path. |
| CWD | Đổi directory làm chọn executable/config khác. | CWD có chủ đích, tách code khỏi untrusted data. |
| Bash/zsh startup | Lệnh lạ chạy khi mở shell. | Profile ownership, mode/invocation audit, env control. |
| PowerShell profile | Alias/function/module khác trong session. | `-NoProfile` automation, kiểm tra module/source. |
| CMD AutoRun | Code chạy khi mở `cmd.exe`. | Registry policy/audit, `/D` khi phù hợp. |
| Modules/imports | Nạp module trùng tên từ thư mục khác. | Explicit module paths, pin source/hash/version. |
| Shared libraries | Đúng binary nhưng DLL/plugin sai. | Loader-safe APIs, trusted library directories, integrity. |
| Parent environment | Child nhận biến nguy hiểm/credentials. | Env allowlist, least privilege, process scope. |
| CI workspace | PR điều khiển scripts/tool bins. | Runner isolation, no secrets for untrusted code. |
| Scheduler/remote | Lệnh khác giữa terminal và job. | Explicit launcher, PATH, CWD, account, version. |
| Response/monitoring | Không rõ đã chạy binary nào. | Source/lookup telemetry, tamper-aware logs. |

Một hệ thống tốt thường dùng **nhiều lớp kiểm soát**, không phải một câu lệnh “sửa PATH là xong”.

## 45. Checklist trước khi cho một automation chạy

- [ ] Biết executable chính được chọn từ **đường dẫn nào**?
- [ ] Có dùng tên trần qua PATH ở vùng code nhạy cảm?
- [ ] PATH có `.` hoặc empty/relative entries không?
- [ ] Có thư mục user-writable/repo-writable trước system tools không?
- [ ] Tất cả parent directories của binary có trusted owner/ACL?
- [ ] Có symlink/junction/reparse point dẫn ra nơi khác?
- [ ] Native tool có tự nạp config/plugin/DLL từ CWD không?
- [ ] CWD được đặt rõ, không phụ thuộc thư mục upload?
- [ ] PATH, PATHEXT và command precedence được kiểm tra theo **đúng shell**?
- [ ] Có alias/function che native command không?
- [ ] Có shell hash cache gây kết quả khác khi chẩn đoán?
- [ ] Bash login/interactive/noninteractive mode được xác định?
- [ ] `BASH_ENV`/`ENV`/`ZDOTDIR` có bị môi trường không tin cậy điều khiển?
- [ ] `.bashrc`/`.profile`/`.zshenv` có nguồn và quyền sửa rõ?
- [ ] PowerShell `$PROFILE` variants có được kiểm tra?
- [ ] Automation cần `-NoProfile` hoặc shell bootstrap tối thiểu không?
- [ ] CMD AutoRun registry có ảnh hưởng ở Windows context không?
- [ ] `PSModulePath`, `PYTHONPATH`, loader vars và tool plugin paths được kiểm soát?
- [ ] Không `source`/dot-source file cấu hình chưa tin cậy?
- [ ] Không dùng `eval`/`Invoke-Expression` cho dữ liệu nhập?
- [ ] Arguments được truyền theo danh sách và có kiểm soát option injection?
- [ ] Child process nhận env, cwd, PATH và secrets tối thiểu?
- [ ] Không giữ deploy tokens trong job chạy mã PR chưa tin cậy?
- [ ] Không sửa PATH/registry/profile toàn máy để “thử nhanh”?
- [ ] Có log command provenance mà không lộ secrets?
- [ ] Có xử lý exit code và stderr, không ghi success giả?
- [ ] Có test Bash/CMD/PowerShell/CI/scheduler đúng mode thực?
- [ ] Có kế hoạch khôi phục và xử lý nếu phát hiện executable bị thay?

## 46. Bài thực hành

### Bài A — Tìm điểm tin cậy bị mở rộng

Một job chạy `report-tool` với `PATH=/workspace/bin:/usr/bin`, trong đó `/workspace/bin` có thể do PR sửa. Vì sao quoting arguments đầy đủ vẫn không bảo vệ job? Nêu chính xác attacker kiểm soát đường nào.

### Bài B — PATH không chứa `.`

PATH là `/repo/tools:/usr/bin` chứ không có `.`. Người học kết luận “không thể hijack”. Chỉ ra điểm sai và giải pháp phù hợp.

### Bài C — Empty PATH entry

Giải thích rủi ro với PATH bắt đầu `:`, chứa `::` hoặc kết thúc bằng `:` trên POSIX shell phù hợp. Vì sao đặt `.` cuối PATH vẫn cần đánh giá?

### Bài D — `tool` với `./tool`

So sánh tên trần và explicit relative path. Trong trường hợp nào `./tool` đúng chủ đích, trong trường hợp nào lại làm chạy mã từ CWD không tin cậy?

### Bài E — Tra cứu Bash

Với một Bash session thử, `type -a git` và `command -v git` cho biết những gì? Nếu shell có function `git`, nên dùng phép nào để xem executable candidates?

### Bài F — Bash hash cache

Một file executable đã bị thay nhưng shell vẫn ghi nhớ path cũ. `hash -r` sửa điều gì, và điều gì nó **không** sửa về trust của binary?

### Bài G — PowerShell alias

Một người chạy `where git` trong PowerShell rồi tưởng đã hỏi Windows `where.exe`. Giải thích sai lầm và cách chẩn đoán command candidates.

### Bài H — CMD và PATHEXT

Trong CWD có `build.cmd`, thư mục PATH có `build.exe`. Vì sao cần biết CMD search/`PATHEXT` trước khi khẳng định sẽ chạy file nào? Làm sao tránh phụ thuộc vào tên trần?

### Bài I — Current directory trên Windows

Vì sao CMD và PowerShell không nên được mô tả bằng một quy tắc CWD giống nhau? Khi ứng dụng dùng `CreateProcessW` thì cần xem những parameters/search semantics nào?

### Bài J — Trusted directory

Executable nằm ở path tuyệt đối nhưng thư mục cha writable bởi user không tin cậy. Vì sao path tuyệt đối vẫn chưa bảo đảm identity? Nêu biện pháp về ACL/ownership và package provenance.

### Bài K — Symlink race

Một script `Test-Path` rồi chạy file. Attacker có quyền thay symlink giữa hai bước. Đây là dạng lỗi gì? Vì sao kiểm tra string path không đủ?

### Bài L — Bash login và interactive

Phân biệt các file Bash login shell, interactive non-login shell và non-interactive script thường đọc. Vì sao một `.bash_profile` có thể kéo theo `.bashrc`?

### Bài M — `BASH_ENV`

Một non-interactive Bash chạy từ CI nhận `BASH_ENV` trỏ tới workspace PR. Rủi ro nằm ở đâu? Vì sao `--noprofile --norc` không nên là phòng vệ duy nhất?

### Bài N — POSIX `ENV` và zsh

Vì sao `.zshenv` có thể ảnh hưởng cả noninteractive zsh? Vai trò của `ZDOTDIR` là gì? Tại sao không source toàn bộ `.bashrc`, `.profile`, `.zshrc` từ một script POSIX?

### Bài O — PowerShell profile

Một profile khai báo `function git { ... }`. Trong phiên PS có profile, `Get-Command git -All` có thể hiển thị gì? `pwsh -NoProfile` thay đổi điều gì và không thay đổi điều gì?

### Bài P — PowerShell dot-sourcing

Một job elevated dùng `. ./settings.ps1` lấy giá trị từ repository do người khác gửi. Vì sao đây là thực thi code? Đề xuất cơ chế nạp cấu hình kiểu dữ liệu thay thế.

### Bài Q — PSModulePath

Hai thư mục chứa module cùng tên; thư mục đầu do user không tin cậy sửa được. Rủi ro gì khi `Import-Module`? Vì sao `Get-Module -ListAvailable` không chứng minh module đáng tin?

### Bài R — CMD AutoRun

Đọc về CMD AutoRun registry và option `/D`. `cmd.exe /D` ngăn điều gì? Tại sao nó không bảo vệ PATH hijacking hoặc script `.bat` chứa code không đáng tin?

### Bài S — Environment loading

So sánh `PATH`, `PSModulePath`, `PYTHONPATH`, `LD_PRELOAD`. Mỗi biến được consumer nào dùng? Vì sao sửa PATH không bảo đảm dynamic library và language module an toàn?

### Bài T — `.env` không phải shell code

Một job `source ./.env` từ directory user upload. Chỉ ra rủi ro và cách parser dữ liệu + allowlist keys giúp giữ data/code boundary.

### Bài U — `sudo` và PATH

Một script chạy bằng sudo, nhận PATH của tài khoản không đáng tin. Vì sao có nguy cơ escalated code execution? `sudo -E` có nên được dùng như mẹo sửa mọi lỗi “command not found” không?

### Bài V — CI PR và secret

Một workflow chạy `npm test` trên PR chưa tin cậy và đồng thời cấp production deploy token. Tại sao an toàn PATH thôi không đủ? Thiết kế separation giữa test và deploy.

### Bài W — CWD và scheduler

Một script chạy đúng ở terminal nhưng cron/task scheduler gọi từ CWD khác. Đề xuất cách xác định absolute executable/config path, tài khoản chạy, environment và kiểm tra đúng mode.

### Bài X — Python subprocess

So sánh Python `subprocess.run(["tool","arg"], shell=False)` với `subprocess.run([trustedAbsolutePath,"arg"], shell=False)`. `shell=False` ngăn nhóm lỗi nào và **không** ngăn PATH hijacking ra sao?

### Bài Y — Tình huống điều tra

Trong PowerShell, `Get-Command deploy -All` hiển thị function trước application. Trong Bash, `type -a deploy` hiển thị một path trong repo trước `/usr/bin`. Trình bày quy trình xác minh profile, PATH, quyền path, signature/version và log provenance mà không thực thi tool lạ.

### Bài Z — Thiết kế chống can thiệp tổng hợp

Một CI runner Linux chạy script Bash từ PR, runner Windows chạy batch và PowerShell, cả hai cần dùng một tool nội bộ để tạo artifact. Hãy thiết kế:

1. Chia trust boundary cho mã PR và release/deploy jobs.
2. Xác định account/permission/secrets của từng job.
3. Chỉ định executable và dependency versions từ trusted source.
4. Kiểm tra PATH, CWD và writable directories theo đúng shell.
5. Không để repo-local binary che công cụ privileged.
6. Vô hiệu hóa/kiểm soát shell startup không cần thiết và profile dependencies.
7. Quản lý `BASH_ENV`, PowerShell profile và CMD AutoRun theo platform.
8. Truyền argv tách phần tử, không `eval`/`Invoke-Expression`.
9. Kiểm soát module/library loading và file cấu hình.
10. Thiết kế logging provenance, exit code, rollback và xử lý sự cố.

Giải thích vì sao **chỉ loại dấu `.` khỏi PATH**, **chỉ thêm `-NoProfile`** hoặc **chỉ quote arguments** đều không đủ để bảo đảm pipeline chạy đúng code đáng tin.

**Kết quả cần đạt:** người học nhận ra rằng PATH là đường tìm mã chứ không chỉ là tiện ích; biết rủi ro từ thư mục hiện tại, PATH rỗng/relative entries, Windows CMD/PATHEXT, PowerShell alias/function và native API lookup; hiểu `.bashrc`, `.profile`, `BASH_ENV`, zsh startup, PowerShell `$PROFILE`, CMD AutoRun và module/loader variables có thể thực thi mã trước job; phân biệt quoting, executable identity và data/code boundaries; thiết kế PATH/working directory/launcher/CI phù hợp quyền tối thiểu, có quan sát và khôi phục khi môi trường bị can thiệp.
