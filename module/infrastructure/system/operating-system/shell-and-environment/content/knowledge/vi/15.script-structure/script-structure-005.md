# Đuôi tệp và cơ chế chạy trên Windows

Trên Windows, cùng một tệp có thể chạy được bằng cách gọi trực tiếp, phải mở qua một trình thông dịch, hoặc chỉ mở bằng ứng dụng liên kết. Ví dụ:

~~~powershell
.\deploy.cmd
.\deploy.ps1
& 'C:\Tools\report.exe' --help
~~~

Ba câu lệnh trên có thể cùng được nhập từ PowerShell, nhưng **cách hệ thống xử lý chúng không giống nhau**. Tệp `.cmd` được xử lý theo ngôn ngữ batch của Command Prompt; `.ps1` là script của PowerShell; `.exe` thông thường là chương trình thực thi native mà Windows loader có thể chạy. Một tệp `.sh` lại cần môi trường shell tương thích như Bash trong WSL hoặc Git Bash — **đổi đuôi tệp không tự chuyển ngôn ngữ lập trình**.

Câu hỏi “tại sao máy tôi chạy được còn máy khác không?” thường liên quan nhiều yếu tố: **đuôi tệp, trình thông dịch, lệnh gọi, `PATH` và `PATHEXT`, thư mục làm việc, file association, quyền/chính sách thực thi, encoding và mã thoát**.

Bài thuộc chương **Cấu trúc script** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, tập trung vào kỹ năng tổ chức và chạy script, phân biệt Bash với PowerShell, cấu hình đường dẫn và biến môi trường, kiểm soát luồng vào/ra và kiểm tra mã thoát khi tự động hóa công việc trên Windows.

> **Phạm vi:** Các ví dụ chủ yếu dành cho Windows 10/11 và PowerShell 7 hoặc Windows PowerShell 5.1. Những khả năng có thể bị giới hạn bởi chính sách quản trị của tổ chức, phiên bản Windows, chương trình đã cài và môi trường terminal. Tệp và lệnh trong bài là ví dụ để học; không giả định thư mục `C:\Tools` hoặc công cụ Git/Python đã có trên máy.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân biệt vai trò của `.exe`, `.com`, `.bat`, `.cmd`, `.ps1`, `.psm1`, `.psd1`, `.sh`, `.py` và một số định dạng liên quan.
- Giải thích tại sao **đuôi tệp là một tín hiệu về loại tệp**, không phải phép bảo đảm nội dung chạy được hoặc an toàn.
- Chọn đúng **trình thông dịch**: `cmd.exe` cho batch, `powershell.exe`/`pwsh.exe` cho PowerShell, Bash cho shell script và Python cho `.py`.
- Hiểu cơ chế Windows sử dụng `PATH`, `PATHEXT`, tên lệnh, thư mục hiện tại và file association khi tìm/chạy chương trình.
- Biết vì sao PowerShell thường yêu cầu `.\script.ps1` thay vì chỉ gõ `script.ps1` trong thư mục hiện tại.
- Gọi chương trình và script chứa khoảng trắng trong đường dẫn bằng quoting và call operator đúng cách.
- Phân biệt **chạy script**, **dot-sourcing** và **mở tiến trình PowerShell mới**.
- Kiểm tra lỗi bằng `%ERRORLEVEL%`/`exit /b` trong batch hoặc `$LASTEXITCODE`/`exit` trong PowerShell.
- Nhận ra tác động của encoding, BOM, CRLF/LF và shebang khi trao đổi script giữa Windows và Unix-like.
- Xây dựng wrapper nhỏ từ CMD đến PowerShell hoặc từ Windows đến WSL, giữ đúng đường dẫn, đối số và mã thoát.
- Chẩn đoán các lỗi “not recognized”, “running scripts is disabled”, “access denied” và “file opens in editor instead of running”.

## 2. Phân biệt tệp thực thi và tệp cần trình thông dịch

Một **native executable** chứa mã theo định dạng mà hệ điều hành/loader hoặc môi trường thực thi tương ứng có thể nạp để chạy. Một **script** lại chứa câu lệnh trong một ngôn ngữ; nó cần trình thông dịch hiểu ngôn ngữ đó.

Ví dụ:

| Tệp minh họa | Định dạng/vai trò điển hình | Công cụ xử lý |
| --- | --- | --- |
| `tool.exe` | Windows executable, phổ biến là PE | Windows loader; khi cần có runtime tương ứng |
| `legacy.com` | Đuôi `.com`, lịch sử gắn với executable kiểu COM | Phụ thuộc thực tế nội dung và khả năng hệ Windows |
| `deploy.bat` | Batch script | `cmd.exe` |
| `deploy.cmd` | Command script | `cmd.exe` |
| `deploy.ps1` | PowerShell script | Windows PowerShell hoặc PowerShell 7+ |
| `helpers.psm1` | PowerShell script module | PowerShell module system, thường qua `Import-Module` |
| `helpers.psd1` | PowerShell data file/module manifest | PowerShell phân tích theo quy tắc data/manifest |
| `build.sh` | Shell script, thường viết cho Bash/POSIX shell | Bash/`sh` phù hợp qua WSL, Git Bash, MSYS2, v.v. |
| `build.py` | Python script | Python interpreter/launcher được cài |
| `job.vbs` | VBScript | Windows Script Host nếu được cài/bật |
| `job.js` | JScript dành cho Windows Script Host (không mặc định là Node.js) | `cscript.exe`/`wscript.exe` khi hỗ trợ |

**Điểm quan trọng:** `.ps1` khác `.psm1` và `.psd1`. Tệp module/manifest không nên được coi đơn giản là “một script `.ps1` đã đổi đuôi”. Mỗi loại có hợp đồng tải và sử dụng riêng.

Tương tự, một tệp `.js` có thể là mã JavaScript cho Node.js, trình duyệt hoặc Windows Script Host. **Chỉ nhìn đuôi tệp không xác định được runtime đúng**.

## 3. Đuôi tệp không quyết định toàn bộ khả năng chạy

Windows có nhiều con đường đưa một đường dẫn thành hành động:

1. Shell như `cmd.exe` phân tích lệnh và xác định chương trình/script cần gọi.
2. PowerShell phân tích câu lệnh, tìm command theo metadata và quy tắc precedence của nó.
3. API hệ điều hành có thể tạo **process mới** cho executable tương thích.
4. Một cơ chế khác có thể sử dụng **file association** để mở tệp bằng ứng dụng liên kết.
5. Chính sách bảo mật, quyền truy cập, định dạng file và kiến trúc CPU có thể chặn hoặc làm thất bại quá trình.

Bởi vậy:

- `.exe` không có nghĩa mọi executable đều chạy được trên mọi bản Windows: có thể thiếu DLL/runtime, sai kiến trúc, file bị hỏng hoặc bị chính sách chặn.
- `.ps1` không có nghĩa double-click sẽ thực thi script. Trên nhiều máy, thao tác mở có thể đưa tệp vào editor.
- `.sh` không được Windows native tự diễn giải như Bash chỉ nhờ đuôi `.sh`.
- Một tệp không có extension đôi khi vẫn là executable hợp lệ hoặc được xử lý bằng runtime khác, nhưng đường gọi sẽ phụ thuộc hệ và shell.
- Đổi `report.txt` thành `report.exe` **không biến text thành chương trình thực thi**.

### Sơ đồ xử lý lệnh

~~~mermaid
flowchart TD
    A["Người dùng nhập tên lệnh hoặc đường dẫn"] --> B{"Shell đang chạy?"}
    B -->|cmd.exe| C["Builtin? PATH / PATHEXT? .bat/.cmd?"]
    B -->|PowerShell| D["Alias / function / cmdlet / script / native command?"]
    C --> E["cmd.exe xử lý batch hoặc gọi executable / handler"]
    D --> F["PowerShell chạy script / native executable"]
    E --> G["Quyền, policy, runtime, đường dẫn, đối số"]
    F --> G
    G --> H["stdout / stderr / exit status"]
~~~

Sơ đồ cho thấy quyết định không chỉ dựa trên extension: **shell và cơ chế thực thi** là một phần của hợp đồng.

## 4. Tệp `.exe`: chương trình native và cơ chế tạo process

Trên Windows hiện đại, nhiều chương trình `.exe` dùng định dạng **Portable Executable (PE)**. Khi shell khởi chạy chúng, Windows sử dụng các cơ chế tạo tiến trình và nạp mã phù hợp; chương trình có thể yêu cầu thêm DLL, runtime hoặc quyền.

Từ PowerShell:

~~~powershell
& 'C:\Tools\report.exe' --help
~~~

Từ CMD:

~~~bat
"C:\Tools\report.exe" --help
~~~

Đường dẫn ví dụ chứa thư mục có thể không tồn tại; hãy thay bằng chương trình thật.

### Chạy executable không có nghĩa mở bằng file association

Với executable native, shell thường có thể khởi chạy chương trình trực tiếp. Nhưng khi bạn double-click một tệp tài liệu, Windows có thể dùng **file association** để mở ứng dụng tương ứng. Hai đường xử lý này khác nhau.

Ở tầng hệ thống, các API như `CreateProcess` và `ShellExecuteEx` phục vụ những nhu cầu khác nhau:

- `CreateProcess` tập trung tạo tiến trình cho executable phù hợp.
- `ShellExecuteEx` có thể thực hiện hành động trên file/tài liệu thông qua association hoặc verb đã đăng ký, bên cạnh các trường hợp chạy ứng dụng.

Đừng suy luận rằng việc **double-click mở được một tệp** chứng minh bạn có thể gọi đường dẫn ấy như một executable native từ PowerShell.

### `.com` cần hiểu đúng lịch sử

`.com` có nguồn gốc lịch sử từ các chương trình DOS với cấu trúc COM; trên Windows hiện đại, hỗ trợ chạy các executable kiểu DOS cũ phụ thuộc kiến trúc và môi trường tương thích. Đuôi `.com` vẫn thường xuất hiện trong `PATHEXT`, nhưng **không nên giả định một `.com` 16-bit cũ sẽ chạy trực tiếp trên Windows 64-bit hiện đại**.

## 5. `.bat` và `.cmd`: batch script được `cmd.exe` diễn giải

Hai extension phổ biến cho batch script là `.bat` và `.cmd`. Trong tình huống thông thường, cả hai được xử lý theo ngôn ngữ **Command Prompt**, không phải PowerShell:

~~~bat
@echo off
setlocal

echo Starting batch job...
echo Current directory: %CD%
echo First argument: %~1

endlocal
exit /b 0
~~~

Giải thích:

- `@echo off` tắt việc echo từng lệnh lên màn hình.
- `setlocal` bắt đầu vùng thay đổi environment cục bộ của batch.
- `%CD%` thể hiện thư mục làm việc hiện tại theo quy tắc `cmd.exe`.
- `%~1` đọc tham số vị trí thứ nhất sau khi loại bỏ cặp dấu nháy bao ngoài theo cú pháp batch.
- `exit /b 0` kết thúc batch hiện tại với mã 0 mà không chủ động đóng toàn bộ phiên `cmd.exe` đang gọi.

### Khác biệt giữa `.bat` và `.cmd`

Đối với phần lớn batch automation hiện nay, hai extension có nhiều hành vi tương tự và dùng cùng ngữ pháp `cmd.exe`. Tuy nhiên, có **một số khác biệt lịch sử và góc cạnh** trong cách Command Prompt xử lý chúng, đặc biệt liên quan trạng thái `ERRORLEVEL` của vài builtin và những tình huống tương thích cũ.

Vì thế:

- Đừng khẳng định `.bat` và `.cmd` **luôn giống nhau tuyệt đối**.
- Nếu mục tiêu là viết script mới cho Windows NT và các bản Windows hiện đại, `.cmd` là một lựa chọn phổ biến.
- Nếu phải hỗ trợ một công cụ hoặc hệ thống cũ yêu cầu `.bat`, hãy làm đúng hợp đồng đó.
- **Không đổi đuôi giữa hai loại như một cách tự động sửa lỗi**, nhất là khi script phụ thuộc trạng thái của builtin hoặc logic batch cổ.

### Batch không dùng cú pháp biến Bash

~~~bat
set "MODE=staging"
echo %MODE%
~~~

Không tương đương với:

~~~bash
MODE='staging'
printf '%s\n' "$MODE"
~~~

Mỗi trình thông dịch có cú pháp biến, quoting, điều kiện và cách xử lý lỗi riêng.

## 6. `call` khi một batch script gọi batch script khác

Một vấn đề thường gặp: bạn viết `main.cmd`, cần chạy `helper.cmd` rồi quay lại `main.cmd`.

Mẫu rõ ràng:

~~~bat
@echo off
setlocal

echo Before helper
call "%~dp0helper.cmd"
set "HELPER_RC=%ERRORLEVEL%"

echo Helper returned: %HELPER_RC%
if not "%HELPER_RC%"=="0" exit /b %HELPER_RC%

echo After helper
exit /b 0
~~~

Ở đây:

- `call` yêu cầu `cmd.exe` **trả điều khiển về batch đang gọi** sau khi helper kết thúc.
- `%~dp0` mở rộng thành **ổ đĩa và thư mục chứa batch đang chạy**, giúp xác định helper cùng thư mục.
- Dấu nháy bao đường dẫn bảo vệ khoảng trắng trong tên thư mục.
- `%ERRORLEVEL%` được lưu **ngay sau helper** để tránh lệnh khác làm thay đổi trạng thái.
- `exit /b` trả mã cho caller.

**Không bỏ qua `call` khi gọi một batch khác từ trong batch nếu vẫn cần thực hiện các bước sau lời gọi.** Với cấu trúc điều khiển của `cmd.exe`, gọi một batch khác mà không dùng `call` có thể chuyển quyền điều khiển sang batch đó thay vì quay về lệnh tiếp theo của caller.

### Đối số trong batch

~~~bat
@echo off
echo Argument 1: %~1
echo Argument 2: %~2
echo All argument tokens: %*
~~~

`%*` biểu diễn các tham số đã được cung cấp theo cú pháp batch, nhưng **không phải một mảng đối số có cấu trúc** như PowerShell hoặc Bash. Khi tái dựng một lệnh từ `%*`, cần hiểu chính xác quoting và ký tự metacharacter; đừng đưa input không tin cậy vào một chuỗi lệnh mới rồi gọi lại như mã.

## 7. `.ps1`: PowerShell script không phải batch script

Tệp `.ps1` chứa câu lệnh PowerShell:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name,

    [ValidateRange(1, 10)]
    [int]$Attempts = 1
)

Write-Output "Hello $Name; attempts=$Attempts"
~~~

Lưu ví dụ thành `hello.ps1` rồi chạy từ một phiên PowerShell theo đường dẫn:

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen' -Attempts 2
~~~

Trong PowerShell, dấu `.\` thể hiện đường dẫn tương đối tới **thư mục hiện tại**. Đây là cú pháp đường dẫn Windows; trên PowerShell chạy ở Unix-like, có thể dùng `./hello.ps1`.

### `param(...)` là hợp đồng tham số của script

Một script PowerShell có thể khai báo tham số có kiểu và validation. Khi gọi:

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen' -Attempts 2
~~~

PowerShell binding nhận `-Name` và `-Attempts`, chuyển kiểu nếu được phép, kiểm tra ràng buộc, rồi mới thực thi phần thân.

Điều này khác `%1`/`%2` của batch và `$1`/`$2` của Bash. Không dùng cùng một đoạn cú pháp ở ba ngôn ngữ.

### `.ps1` không được `cmd.exe` tự hiểu là PowerShell code

Nhập vào CMD:

~~~bat
.\hello.ps1
~~~

không phải một cách **đảm bảo** thực thi script bằng PowerShell. Tùy association, policy và môi trường, lệnh có thể không được tìm thấy, bị từ chối hoặc mở bằng ứng dụng khác. Cách tường minh là gọi đúng interpreter:

~~~bat
powershell.exe -NoProfile -NonInteractive -File ".\hello.ps1" -Name "Lan Nguyen"
~~~

Hoặc PowerShell 7 nếu `pwsh.exe` đã được cài:

~~~bat
pwsh.exe -NoProfile -NonInteractive -File ".\hello.ps1" -Name "Lan Nguyen"
~~~

Không giả định `pwsh.exe` luôn có sẵn trên mọi máy Windows.

## 8. PowerShell 5.1 và PowerShell 7: chọn đúng executable

Hai tên lệnh phổ biến:

| Tên chương trình | Diễn giải |
| --- | --- |
| `powershell.exe` | Windows PowerShell, phổ biến là bản **5.1** tích hợp trên Windows hiện đại |
| `pwsh.exe` | PowerShell 7+ được cài riêng hoặc triển khai bởi tổ chức |

Kiểm tra phiên bản bên trong PowerShell:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
~~~

Kiểm tra khả năng tìm executable:

~~~powershell
Get-Command powershell.exe -CommandType Application -ErrorAction SilentlyContinue
Get-Command pwsh.exe -CommandType Application -ErrorAction SilentlyContinue
~~~

**Không khẳng định cả hai hoàn toàn tương thích.** PowerShell 7 có nhiều cải tiến về runtime, pipeline native, argument passing và encoding; Windows PowerShell 5.1 có một số hành vi khác, đặc biệt với UTF-8 không BOM và đối số của native executable.

### Chạy script trong tiến trình PowerShell mới

~~~powershell
& pwsh.exe -NoProfile -NonInteractive -File '.\hello.ps1' -Name 'Lan Nguyen'
$rc = $LASTEXITCODE
Write-Output "Child PowerShell exit code: $rc"
~~~

Mẫu này chỉ chạy khi `pwsh.exe` hiện diện. Nó tạo **một tiến trình PowerShell riêng**, không phải thực thi code vào scope hiện tại.

Với Windows PowerShell:

~~~powershell
& powershell.exe -NoProfile -NonInteractive -File '.\hello.ps1' -Name 'Lan Nguyen'
$rc = $LASTEXITCODE
~~~

Tùy runtime, encoding và tham số, kết quả có thể khác. Với automation yêu cầu ổn định, nên xác định chính xác phiên PowerShell được hỗ trợ và kiểm tra trên môi trường triển khai thật.

## 9. Chạy `.ps1` trong PowerShell: `&`, đường dẫn và dot-sourcing

PowerShell có ít nhất ba cách thực hiện công việc liên quan một script.

### Cách A — Gọi script bằng đường dẫn

~~~powershell
.\hello.ps1 -Name 'Lan Nguyen'
~~~

Đây là cách chạy script tại đường dẫn tương đối. Script thường thực thi trong **script scope** của lời gọi, không tự đưa toàn bộ biến/hàm cục bộ của nó ra scope caller.

### Cách B — Call operator `&`

Khi đường dẫn được lưu trong biến hoặc có khoảng trắng:

~~~powershell
$scriptPath = 'C:\Work\My Scripts\hello.ps1'

& $scriptPath -Name 'Lan Nguyen'
~~~

`&` cho biết PowerShell cần **gọi tên lệnh hoặc đường dẫn** có trong giá trị biến. Đường dẫn vẫn là **một giá trị**, không cần ghép thành một câu lệnh dạng text.

So sánh:

~~~powershell
# Chỉ trả về nội dung chuỗi:
$scriptPath

# Thực thi script theo đường dẫn trong biến:
& $scriptPath -Name 'Lan Nguyen'
~~~

**Không dùng `Invoke-Expression` để thực thi một đường dẫn lưu trong biến.** Nó phân tích lại dữ liệu như mã PowerShell, tăng nguy cơ command injection.

### Cách C — Dot-sourcing `.`

~~~powershell
. .\functions.ps1
~~~

Giữa dấu chấm và đường dẫn có **khoảng trắng**. Dot-sourcing yêu cầu thực thi nội dung trong **scope hiện tại**, phù hợp khi tệp cố ý khai báo những hàm/biến cần được dùng sau khi nạp.

Ví dụ `functions.ps1`:

~~~powershell
function Get-Greeting {
    param([string]$Name)
    "Hello $Name"
}
~~~

Trong phiên PowerShell:

~~~powershell
. .\functions.ps1
Get-Greeting -Name 'Lan'
~~~

**Lưu ý:** Dot-sourcing mang thay đổi scope vào phiên hiện tại. Nếu tệp có phép gán, xóa biến, thay location hoặc gọi lệnh có tác dụng phụ, các thay đổi đó có thể ảnh hưởng caller. Chỉ dot-source **mã mà bạn tin cậy và dự định nạp vào scope hiện tại**.

| Cách gọi | Tiến trình | Scope/chia sẻ trạng thái |
| --- | --- | --- |
| `.\hello.ps1` | PowerShell hiện tại | Script scope của lời gọi |
| `& $scriptPath` | PowerShell hiện tại | Thực thi script/lệnh qua call operator |
| `. .\functions.ps1` | PowerShell hiện tại | Dot-source vào current scope |
| `pwsh -File .\hello.ps1` | Tiến trình PowerShell mới | Scope, environment và exit status của process con |

## 10. `.psm1` và `.psd1`: cấu trúc module PowerShell

Một chương trình PowerShell có thể phát triển từ một script thành **module** để quản lý hàm/cmdlet được export.

### Script module `.psm1`

Ví dụ `Tools.psm1`:

~~~powershell
function Get-TaskName {
    param([string]$Name)
    "Task: $Name"
}

Export-ModuleMember -Function Get-TaskName
~~~

Nạp vào PowerShell:

~~~powershell
Import-Module '.\Tools.psm1'
Get-TaskName -Name 'backup'
~~~

Các hàm được export sẽ được truy cập theo quy tắc module. Module có scope và cơ chế import riêng; đừng coi nó như một `.ps1` được chạy trực tiếp để hoàn thành một tác vụ.

### Module manifest `.psd1`

`.psd1` thường chứa dữ liệu PowerShell dùng làm manifest cho module, mô tả metadata, module gốc, phiên bản, export và phụ thuộc theo quy tắc PowerShell.

Không dùng manifest như một tệp cấu hình chạy tùy ý bằng `Invoke-Expression`. PowerShell có API/cmdlet dành cho data/manifest; file manifest vẫn phải đến từ nguồn tin cậy vì nó tham gia quá trình tải module.

**Phạm vi bài:** Nhận biết cách chạy/nạp là đủ; cách xây module hoàn chỉnh, ký số và phân phối module là chủ đề chuyên sâu riêng.

## 11. `PATH`: Windows tìm lệnh ở đâu?

Biến môi trường `PATH` thường chứa các thư mục mà shell hoặc cơ chế tìm lệnh sử dụng. Trên Windows, các phần tử PATH thường được phân tách bằng dấu **chấm phẩy `;`**.

Trong CMD:

~~~bat
echo %PATH%
~~~

Trong PowerShell:

~~~powershell
$env:PATH
$env:PATH -split ';'
~~~

Điểm khác quan trọng với Unix-like:

| Thành phần | Windows (CMD/PowerShell) | Bash/Unix-like |
| --- | --- | --- |
| Biến PATH | `%PATH%` trong CMD; `$env:PATH` trong PowerShell | `$PATH` |
| Delimiter thông dụng | `;` | `:` |
| Đường dẫn ví dụ | `C:\Tools\bin` | `/usr/local/bin` |
| Gọi executable trong thư mục hiện tại | CMD thường tìm theo quy tắc current directory | Bash thông thường không tìm current directory nếu `.` không ở PATH |
| PowerShell gọi file local | Thường dùng `.\tool.exe` hoặc `.\task.ps1` | Dùng `./tool` hoặc đường dẫn tương ứng |

### PATH không chứa tên tệp

Một lỗi thường gặp:

~~~powershell
# Không phải mô hình PATH mong muốn:
# $env:PATH += ';C:\Tools\report.exe'
~~~

PATH liệt kê **thư mục**, không phải từng executable. Cách đúng nếu bạn chủ động thêm một thư mục cho phiên hiện tại:

~~~powershell
$env:PATH = 'C:\Tools;' + $env:PATH
~~~

Đây chỉ là ví dụ minh họa, không nên chạy nếu `C:\Tools` không tồn tại hoặc không đáng tin cậy. Thay đổi `$env:PATH` trong phiên PowerShell chỉ thay đổi môi trường của **tiến trình đang chạy và tiến trình con kế tiếp**, không tự sửa vĩnh viễn User/System PATH.

**Bảo mật:** Thêm một thư mục không kiểm soát được vào đầu PATH có thể khiến lệnh chạy nhầm executable cùng tên. Chỉ thêm thư mục đáng tin cậy và kiểm tra thứ tự tìm lệnh.

## 12. `PATHEXT`: đuôi tệp nào được thử khi gõ tên lệnh?

Trong Command Prompt, biến `PATHEXT` cho biết những extension được xét như executable khi người dùng gõ tên lệnh **không kèm extension**.

~~~bat
echo %PATHEXT%
~~~

Một danh sách phổ biến có thể bắt đầu:

~~~text
.COM;.EXE;.BAT;.CMD
~~~

Danh sách thực tế có thể có thêm extension hoặc thứ tự khác, tùy cài đặt và phần mềm được cài. Không giả định giá trị cố định trên mọi máy.

Ví dụ: nếu một thư mục phù hợp chứa `report.cmd`, thì trong nhiều cấu hình CMD:

~~~bat
report
~~~

có thể tìm và gọi `report.cmd` dựa vào quy tắc tìm kiếm và `PATHEXT`.

### Thứ tự `PATHEXT` có ý nghĩa

Nếu trong cùng một vị trí có nhiều tệp trùng phần tên chính, chẳng hạn:

~~~text
report.exe
report.cmd
~~~

cách shell tìm tệp có thể phụ thuộc vào **thứ tự extension, đường dẫn, current directory và quy tắc tìm kiếm hiện hành**. Đừng mặc định gõ `report` sẽ luôn chạy `report.cmd` chỉ vì bạn vừa viết nó.

**Cách giảm mơ hồ:** gọi đầy đủ đường dẫn và extension mong muốn:

~~~bat
"C:\Tools\report.cmd"
~~~

hoặc:

~~~powershell
& 'C:\Tools\report.exe'
~~~

### `PATHEXT` không cài trình thông dịch

Thêm `.PY` hay `.PS1` vào `PATHEXT` **không tự cài Python/PowerShell**, không vượt qua policy và không bảo đảm file association phù hợp. Đối với script quan trọng, **gọi tường minh interpreter** thường đáng tin cậy hơn phụ thuộc association hoặc cài đặt `PATHEXT` của máy.

## 13. CMD và PowerShell tìm lệnh khác nhau như thế nào?

Điều gây ngạc nhiên phổ biến:

- Trong CMD, người dùng thường có thể chạy `task.cmd` ở thư mục hiện tại bằng cách gõ tên đó.
- Trong PowerShell, khi một executable hoặc script chỉ ở thư mục hiện tại và thư mục đó không thuộc PATH, người dùng thường phải ghi **đường dẫn tường minh** như `.\task.cmd` hoặc `.\task.ps1`.

### CMD

~~~bat
cd /d "C:\Work\Scripts"
task.cmd
~~~

CMD có thể tìm `task.cmd` ở thư mục hiện tại theo quy tắc command search.

### PowerShell

~~~powershell
Set-Location -LiteralPath 'C:\Work\Scripts'

.\task.cmd
.\task.ps1
~~~

Nếu chỉ gõ:

~~~powershell
task.ps1
~~~

PowerShell có thể báo tên lệnh không được nhận diện dù tệp `task.ps1` tồn tại ở current directory, vì việc tìm lệnh **không mặc nhiên coi current directory là PATH** theo cùng cách CMD.

### Tại sao PowerShell thiết kế như vậy?

Việc yêu cầu `.\` làm **ý định gọi file local** rõ ràng hơn và giảm rủi ro vô tình chạy một tệp cùng tên trong thư mục không đáng tin cậy. Nhưng đây **không phải cơ chế sandbox tuyệt đối**: PATH, alias/function, policy, quyền và nguồn gốc file vẫn cần được kiểm soát.

## 14. Kiểm tra chương trình nào thực sự sẽ chạy

Khi lệnh `python`, `git` hoặc `tool` chạy sai phiên bản, đừng đoán từ tên.

### Trong CMD

~~~bat
where.exe python
where.exe git
where.exe pwsh
~~~

`where.exe` tìm tệp phù hợp theo đường dẫn và quy tắc extension của Windows. Nó không báo mọi alias/function PowerShell vì đó không phải tệp executable trên PATH.

### Trong PowerShell

~~~powershell
Get-Command python -All
Get-Command git -All
Get-Command task -All
~~~

`Get-Command` cho biết command discovery trong PowerShell, có thể nhận diện **alias, function, cmdlet, script và application**.

Muốn xác định đúng file native:

~~~powershell
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

Nếu bạn gõ `where` trong PowerShell, tên đó có thể là **alias của `Where-Object`**, không phải `where.exe`. Hãy dùng **`where.exe`** tường minh khi cần lệnh Windows.

### Lệnh nào được ưu tiên?

PowerShell có các quy tắc **command precedence**: alias/function/cmdlet/script/application không phải lúc nào cũng được giải quyết bằng thứ tự file trên PATH. Một function hoặc alias có thể che tên executable dự định gọi. Vì vậy:

- Dùng `Get-Command -All` để kiểm tra các ứng viên.
- Dùng **đường dẫn tường minh** nếu bắt buộc gọi đúng chương trình.
- Không cho rằng `where.exe name` và `Get-Command name` sẽ luôn báo cùng kết quả.

## 15. Quoting: đường dẫn Windows có khoảng trắng

Đường dẫn:

~~~text
C:\Work\My Scripts\deploy.ps1
~~~

chứa khoảng trắng. Nếu tách thành nhiều token, shell có thể hiểu sai tên chương trình và đối số.

### PowerShell

~~~powershell
$path = 'C:\Work\My Scripts\deploy.ps1'

& $path -Target 'staging'
~~~

Biến `$path` chứa toàn bộ đường dẫn. Call operator `&` thực thi tệp được chỉ định; **không chèn dấu nháy vào nội dung biến** để “tự sửa” parsing.

### CMD

~~~bat
"C:\Work\My Scripts\deploy.cmd" "staging"
~~~

Quoting CMD là cú pháp của `cmd.exe`, có khác biệt với PowerShell và Bash, nhất là khi đối số chứa dấu nháy, `%`, `!`, `^`, `&`, `|`, `<` hoặc `>`.

### Không xây một dòng lệnh text rồi đánh giá lại

Tránh:

~~~powershell
# Không khuyến nghị với dữ liệu động:
# $command = 'C:\Tools\report.exe "' + $userInput + '"'
# Invoke-Expression $command
~~~

`Invoke-Expression` parse chuỗi thành **mã PowerShell**, có thể khiến dữ liệu không tin cậy trở thành toán tử hoặc câu lệnh. Dùng **đường dẫn executable riêng** và **mảng đối số**:

~~~powershell
$exe = 'C:\Tools\report.exe'
$argsForExe = @('--target', 'staging', '--output', 'C:\Reports\Daily Report.json')

& $exe @argsForExe
~~~

Với native executable, PowerShell phải chuyển các giá trị thành argv. Các trường hợp có **dấu nháy nhúng hoặc đối số rỗng** còn phụ thuộc phiên PowerShell và cơ chế native argument passing; kiểm tra bằng một chương trình in argv nếu bài toán có dữ liệu phức tạp.

## 16. Script có extension đúng nhưng vẫn không chạy: Execution Policy

Trên Windows, PowerShell có **Execution Policy** điều khiển việc tải/chạy script trong các trường hợp phù hợp. Nếu policy chặn một `.ps1`, thông báo có thể cho biết việc chạy script đã bị vô hiệu hóa hoặc script không được ký theo yêu cầu.

Kiểm tra chính sách thực tế:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Một số phạm vi phổ biến:

| Scope | Ý nghĩa |
| --- | --- |
| `MachinePolicy` | Chính sách từ Group Policy cấp máy nếu được đặt |
| `UserPolicy` | Chính sách từ Group Policy cấp người dùng nếu được đặt |
| `Process` | Thiết lập cho phiên/tiến trình PowerShell theo cơ chế policy |
| `CurrentUser` | Thiết lập cho người dùng hiện tại |
| `LocalMachine` | Thiết lập cho máy, có thể cần quyền cao hơn |

Thứ tự ưu tiên và chính sách tổ chức quyết định hiệu lực cuối cùng; một thay đổi ở scope thấp hơn **không nhất thiết ghi đè** Group Policy.

### Các tên policy thường gặp

- `Restricted`: hạn chế chạy script theo quy tắc Windows PowerShell.
- `RemoteSigned`: có yêu cầu khác nhau đối với script gắn nguồn từ xa và script local.
- `AllSigned`: yêu cầu chữ ký hợp lệ cho script theo chính sách.
- `Unrestricted`: cho phép rộng hơn nhưng vẫn có thể có cảnh báo/giới hạn.
- `Bypass`: giảm kiểm tra ở lớp Execution Policy; **không nên coi đây là cách mặc định để xử lý mọi thông báo lỗi**.

**Điều cực kỳ quan trọng:** Execution Policy **không phải ranh giới bảo mật tuyệt đối**. Nó không thay thế quyền NTFS, AppLocker/WDAC, bảo vệ endpoint, chữ ký số, kiểm tra nguồn gốc mã hay quy trình phê duyệt tổ chức.

### Xử lý đúng khi policy chặn

1. Kiểm tra `Get-ExecutionPolicy -List` để hiểu scope nào đang có hiệu lực.
2. Xác định script đến từ nguồn nào và có **được phép chạy** trong môi trường này hay không.
3. Nếu script có chữ ký, kiểm tra nó bằng `Get-AuthenticodeSignature` và quy trình tin cậy thích hợp.
4. Với file tải từ Internet, hiểu cơ chế **Mark of the Web** và chính sách RemoteSigned; không tự bỏ đánh dấu nguồn gốc nếu chưa xác minh và được phép.
5. Tham khảo chính sách quản trị trước khi thay đổi Execution Policy. Không tự vô hiệu hóa policy chỉ để một script không rõ nguồn gốc chạy được.

Trên PowerShell chạy ngoài Windows, Execution Policy có hành vi/enforcement khác và không nên được hiểu giống Windows.

## 17. Mark of the Web, chữ ký số và nguồn gốc tệp

Một số tệp được tải từ Internet hoặc nhận từ nguồn có đánh dấu vùng bảo mật bằng thông tin thường gọi là **Mark of the Web (MOTW)** trên Windows. Trong những chính sách PowerShell như `RemoteSigned`, trạng thái nguồn gốc có thể ảnh hưởng việc script được phép chạy hay phải có chữ ký.

Kiểm tra chữ ký khi phù hợp:

~~~powershell
Get-AuthenticodeSignature -LiteralPath '.\deploy.ps1'
~~~

Kết quả gồm trạng thái chữ ký theo hệ thống và nội dung tệp. Một chữ ký hợp lệ chứng minh những thuộc tính về người ký và tính toàn vẹn theo chuỗi tin cậy, **không chứng minh logic script không có lỗi hoặc không độc hại**.

PowerShell có lệnh `Unblock-File` để gỡ đánh dấu vùng theo quy tắc của Windows. Chỉ dùng nó khi **đã xác minh nguồn gốc và được chính sách cho phép**; không tự đưa nó vào mọi wrapper như một bước bắt buộc.

**Đừng nhầm:** Chính sách PowerShell không tự áp dụng giống hệt cho mọi `.cmd`, `.exe` hoặc tệp script của runtime khác. Những tệp đó vẫn có thể bị Windows Defender, SmartScreen, WDAC, AppLocker hoặc biện pháp an ninh khác xử lý theo cơ chế riêng.

## 18. File association và double-click không giống chạy từ terminal

Trong Windows Explorer, double-click một file có thể dẫn tới một **file association** đã đăng ký:

- Tệp text được mở bằng editor.
- Một tài liệu được mở bằng ứng dụng tương ứng.
- Một tệp `.ps1` có thể được mở để chỉnh sửa thay vì thực thi.
- Một tệp `.py` có thể được xử lý theo association hoặc được mở bằng editor tùy cài đặt.

Vì thế **“double-click được” không phải phép kiểm tra tương đương với “terminal thực thi script thành công”**.

### Các công cụ kiểm tra association

Trong CMD, với một số extension có association phù hợp:

~~~bat
assoc .py
ftype
~~~

`assoc` và `ftype` là các lệnh của CMD liên quan kiểu tệp và command được đăng ký. Cơ chế mặc định của ứng dụng hiện đại trên Windows còn có các lớp association per-user và Windows API khác; vì vậy output của chúng **không phải toàn bộ bức tranh** cho mọi cách double-click.

### Khi chạy qua automation

Trong CI, Task Scheduler hoặc công cụ quản lý tác vụ, ưu tiên gọi interpreter/executable **tường minh**:

~~~text
Program: pwsh.exe
Arguments: -NoProfile -NonInteractive -File "C:\Jobs\deploy.ps1"
~~~

Ví dụ này chỉ đúng nếu `pwsh.exe` có sẵn và tổ chức cho phép script chạy. Nếu cần độ chắc chắn cao, chỉ định **đường dẫn tuyệt đối đến executable PowerShell đã được phê duyệt**, không phụ thuộc PATH.

## 19. `.sh` trên Windows: cần môi trường Bash tương thích

Tệp:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Bash is running\n'
~~~

thường được lưu với đuôi `.sh`. Trên Linux/macOS, nếu chạy trực tiếp như executable, shebang có thể giúp hệ thống chọn interpreter theo cơ chế Unix. Nhưng trên Windows native:

- `cmd.exe` **không hiểu** cú pháp `set -euo pipefail` của Bash.
- PowerShell **không hiểu** cú pháp `#!/usr/bin/env bash` theo cùng cơ chế chạy script của Unix.
- Đổi `build.sh` thành `build.cmd` không chuyển được ngôn ngữ.
- Muốn chạy, cần **Bash interpreter phù hợp**.

Các môi trường phổ biến:

| Môi trường | Cách tiếp cận |
| --- | --- |
| **WSL** | Bash chạy trong môi trường Linux của Windows Subsystem for Linux |
| **Git Bash** | Bash và công cụ Unix-like qua lớp tương thích cài cùng Git for Windows |
| **MSYS2** | Shell/runtime Unix-like phục vụ nhiều workflow trên Windows |
| **Máy Linux/container Linux** | Bash/`sh` chạy trực tiếp trong hệ Linux tương ứng |

Không giả định một script `.sh` sẽ chạy hoàn toàn giống nhau trên WSL, Git Bash và MSYS2: filesystem, mapping đường dẫn, symlink, permissions, locale và tiện ích có thể khác.

## 20. Chạy script Bash trong WSL

Nếu một phân phối WSL đã được cài và cấu hình, Windows có thể dùng `wsl.exe` để gọi chương trình bên trong Linux.

Ví dụ từ PowerShell/CMD:

~~~text
wsl.exe --exec bash /mnt/c/Work/scripts/build.sh
~~~

Đây là ví dụ minh họa khi đường dẫn Linux `/mnt/c/Work/scripts/build.sh` thực sự tồn tại trong WSL. Đường dẫn Windows:

~~~text
C:\Work\scripts\build.sh
~~~

thường được ánh xạ thành `/mnt/c/...` trong một thiết lập WSL thông dụng, nhưng đường mount có thể được tùy chỉnh. **Không tự nối một đường dẫn Windows tùy ý thành đường dẫn Linux** mà chưa kiểm tra mapping.

### Shell và đường dẫn là hai thế giới khác nhau

Trong PowerShell:

~~~powershell
$env:HOME
$env:USERPROFILE
~~~

không đồng nghĩa chúng phải có cùng giá trị như:

~~~bash
printf '%s\n' "$HOME"
~~~

bên trong WSL. WSL có filesystem Linux, shell environment và quy tắc PATH riêng; sự chuyển đổi môi trường giữa Windows và WSL là một cơ chế có điều kiện.

Nếu cần script phụ thuộc công cụ Linux như `sed`, `awk`, `find` hoặc `bash`, hãy xác nhận chúng có sẵn **bên trong đúng WSL distro**, không chỉ tồn tại phiên bản Windows native ở PATH.

### CRLF có thể làm shebang sai

Một script Bash dùng CRLF của Windows có thể gặp lỗi liên quan ký tự `\r` ở cuối shebang hoặc cuối lệnh. Hãy lưu script Unix-like bằng **LF** khi runtime mong LF. Đây là vấn đề **nội dung byte của file**, không phải chỉ đuôi `.sh`.

## 21. Git Bash: tương thích shell nhưng không phải Linux đầy đủ

Git Bash trên Windows cung cấp Bash và một bộ công cụ Unix-like thông dụng. Bạn có thể chạy:

~~~bash
bash ./build.sh
~~~

nếu Bash và file có sẵn trong môi trường tương ứng.

Nhưng cần nhớ:

- Đường dẫn `C:\Work\...` thường cần dạng khác khi dùng trong Bash/MSYS.
- Một tiện ích Unix-like có thể khác với bản cùng tên trên Linux ở tuỳ chọn và đường dẫn.
- Chương trình Windows native được gọi từ Git Bash có thể có quy tắc chuyển đường dẫn/đối số đặc biệt.
- Các quyền file, symlink và hành vi tín hiệu có thể không giống một máy Linux.

Khi viết script **đa nền tảng**, hãy quyết định rõ mục tiêu là Bash trên Linux/WSL, Bash của Git for Windows, PowerShell hay CMD. “Có Bash” không tự có nghĩa hệ thống hoàn toàn tương đồng.

## 22. Tệp `.py`: Python và Python launcher

Tệp `.py` là mã nguồn Python, cần interpreter phù hợp:

~~~python
import sys

print("Python executable:", sys.executable)
print("Arguments:", sys.argv[1:])
~~~

Giả sử lưu thành `show_args.py`. Từ CMD, khi Python launcher được cài và hỗ trợ cách gọi này:

~~~bat
py -3 show_args.py "one argument"
~~~

Nếu executable `python` nằm trên PATH:

~~~bat
python show_args.py "one argument"
~~~

Từ PowerShell:

~~~powershell
& python '.\show_args.py' 'one argument'
~~~

**Không giả định cả `py` và `python` luôn hoạt động.** Cách cài Python trên Windows, Python launcher/installer và App Execution Aliases có thể khác theo máy. Kiểm tra:

~~~powershell
Get-Command py -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Nếu `python` mở Microsoft Store hoặc chỉ trỏ tới một alias không phải interpreter bạn mong muốn, hãy kiểm tra ứng dụng được chọn thay vì sửa nội dung script ngay.

### File association cho `.py` không nên là hợp đồng automation

Một máy có thể cho phép gọi `script.py` dựa vào association/PATHEXT; máy khác có thể mở editor. Để CI ổn định, gọi **interpreter tường minh và phiên bản được hỗ trợ**, ví dụ đường dẫn Python trong virtual environment.

## 23. Encoding, BOM và kết thúc dòng trên Windows

Cùng một nội dung nhìn được trong editor nhưng có thể chạy khác nhau nếu **byte encoding** khác.

### Windows PowerShell 5.1 và PowerShell 7+

- Windows PowerShell 5.1 có các lựa chọn mặc định và cách đọc file khác PowerShell 7+, đặc biệt với **UTF-8 không BOM chứa ký tự ngoài ASCII**.
- PowerShell 7+ thường sử dụng **UTF-8 không BOM** làm mặc định cho nhiều thao tác text.
- Nếu một script `.ps1` có tiếng Việt và cần chạy bằng **Windows PowerShell 5.1**, dùng encoding thích hợp như **UTF-8 có BOM** là một hướng tương thích thường gặp.
- Trong hệ đa runtime, xác định **đúng yêu cầu encoding của interpreter và chương trình đọc**, không chỉ dựa vào extension.

### CMD/batch và code page

Batch file đi qua `cmd.exe` và cơ chế code page/terminal của Windows. Các ký tự tiếng Việt trong `.cmd`/`.bat` có thể bị hiển thị hoặc parse không đúng nếu file encoding và active code page không phù hợp.

Đối với batch cần tương thích rộng, hãy giữ cú pháp/ký tự điều khiển ở mức đơn giản, và để **PowerShell/Python** xử lý dữ liệu Unicode phức tạp khi thích hợp. Không kỳ vọng `chcp 65001` sửa mọi vấn đề encoding cho tất cả công cụ native.

### CRLF và LF

| Hệ và ngữ cảnh | Quy ước thường gặp | Cảnh báo |
| --- | --- | --- |
| Batch `.cmd`/`.bat` trên Windows | CRLF phổ biến | Cách editor lưu BOM/encoding có thể ảnh hưởng parser |
| PowerShell `.ps1` trên Windows | CRLF hoặc LF thường được chấp nhận | Encoding và policy quan trọng hơn việc chỉ đổi line ending |
| Bash `.sh` trên Linux/WSL | LF | CRLF có thể khiến shebang hoặc lệnh nhận ký tự `\r` ngoài ý muốn |
| Python `.py` | Thường xử lý nhiều kiểu newline | Encoding source và interpreter vẫn cần đúng |

**Chọn extension, encoding và line ending là ba quyết định khác nhau.** Đổi extension không tự sửa BOM/CRLF, cũng không thay interpreter.

## 24. Shebang `#!` trong script Unix không thay thế Windows launcher

Trên Unix-like:

~~~bash
#!/usr/bin/env bash
~~~

đặt ở dòng đầu file có thể được kernel hoặc cơ chế exec liên quan sử dụng để chọn interpreter khi file được gọi trực tiếp theo cách hỗ trợ shebang.

Nhưng trong CMD và PowerShell trên Windows, **shebang không phải cơ chế chọn trình thông dịch tổng quát** cho mọi loại file. Một file `.sh` chứa `#!/usr/bin/env bash` vẫn cần môi trường Bash được gọi phù hợp.

### Tránh nhầm shebang với comment của PowerShell

PowerShell dùng `#` để viết comment; một dòng bắt đầu bằng `#!` có thể được PowerShell xem như comment về mặt cú pháp, nhưng **không khiến Windows tự khởi chạy Bash** khi gọi tệp từ CMD hoặc PowerShell.

### Chạy Bash bằng tường minh

~~~bash
bash ./build.sh
~~~

Ở đây người dùng đã chỉ định interpreter `bash`, nên không cần phụ thuộc vào cơ chế file association của Windows.

## 25. Chọn thư mục làm việc và đường dẫn script

Một script thường dùng cả hai khái niệm:

- **Working directory:** nơi process đang chạy; các đường dẫn tương đối thường được tính từ đây.
- **Script directory:** nơi chứa file script.

Hai vị trí **không nhất thiết giống nhau**. Chạy:

~~~powershell
& 'C:\Jobs\deploy.ps1'
~~~

từ `C:\Users\Lan` không có nghĩa PowerShell tự chuyển directory thành `C:\Jobs`.

### Trong PowerShell

Biến tự động `$PSScriptRoot` thường chỉ thư mục chứa script/module hiện tại:

~~~powershell
$scriptConfig = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'

if (-not (Test-Path -LiteralPath $scriptConfig -PathType Leaf)) {
    throw "Missing config: $scriptConfig"
}
~~~

Dùng `Join-Path` để dựng đường dẫn cùng thư mục script, không mặc định current directory là nơi chứa script.

### Trong batch

`%~dp0` thường là thư mục chứa batch đang chạy:

~~~bat
@echo off
setlocal

set "CONFIG=%~dp0config.ini"
if not exist "%CONFIG%" (
    >&2 echo Config file not found.
    exit /b 2
)

echo Config: %CONFIG%
exit /b 0
~~~

### Với Bash

Một script Bash có thể dùng đường dẫn của chính script theo `BASH_SOURCE` để định vị tài nguyên, nhưng symlink, source, working directory và đường dẫn tương đối cần được xét kỹ. Không viết thuật toán “lấy dirname script” rồi cho rằng nó luôn cho canonical physical path trong mọi ngữ cảnh.

**Nguyên tắc:** Đường dẫn phụ thuộc người gọi nên là tham số; tài nguyên đi kèm script nên xác định qua script directory khi phù hợp.

## 26. Exit code của `.cmd` và `.bat`

Trong Command Prompt, `ERRORLEVEL` thường biểu thị trạng thái lệnh hoặc chương trình gần nhất theo cơ chế CMD.

~~~bat
@echo off
setlocal

where.exe git >NUL 2>&1
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    >&2 echo Git not found in PATH.
    exit /b 127
)

echo Git is available.
exit /b 0
~~~

Lưu ý:

- `set "RC=%ERRORLEVEL%"` lưu trạng thái sau `where.exe`.
- `exit /b 127` thoát batch hiện tại và trả mã 127 theo hợp đồng ví dụ; không có nghĩa 127 là mã chuẩn bắt buộc cho mọi chương trình Windows.
- `if errorlevel 1` của CMD kiểm tra **giá trị lớn hơn hoặc bằng 1**, không phải so sánh bằng đúng 1.
- Trong khối `(...)`, `%VAR%` có thể được mở rộng khi toàn khối được parse, tạo ra giá trị cũ nếu thay đổi rồi đọc trong chính khối đó.

### Cẩn thận trong khối ngoặc

~~~bat
@echo off
setlocal

set "X=old"
(
    set "X=new"
    echo X=%X%
)
~~~

`echo` bên trong khối có thể vẫn hiển thị giá trị `old` do **percent expansion tại thời điểm parse**. Delayed expansion `!X!` có thể giải quyết một số tình huống, nhưng cần hiểu tác động đối với dữ liệu chứa ký tự `!`.

Đừng áp dụng nguyên xi cách lấy biến và exit status của Bash cho `cmd.exe`.

## 27. Exit code của PowerShell script và native executable

Trong PowerShell có hai khái niệm hay bị nhầm:

- `$?`: trạng thái thành công/thất bại theo logic **Boolean** của PowerShell.
- `$LASTEXITCODE`: mã thoát số của **native executable** hoặc những lệnh cập nhật biến này theo quy tắc PowerShell.

Ví dụ gọi Git:

~~~powershell
& git status --short
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "git status failed: $rc"
}
~~~

Bạn phải đọc `$LASTEXITCODE` **ngay sau native command thích hợp**, trước một native command khác có thể ghi đè biến.

### Trả exit code tường minh từ script PowerShell

Một tệp `task.ps1`:

~~~powershell
param(
    [string]$InputPath
)

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('InputPath is required')
    exit 2
}

Write-Output "Input: $InputPath"
exit 0
~~~

Khi gọi qua process:

~~~powershell
& pwsh.exe -NoProfile -NonInteractive -File '.\task.ps1' -InputPath 'data.txt'
$rc = $LASTEXITCODE
Write-Output "PowerShell process exit code: $rc"
~~~

`exit 2` được dùng để **cố ý trả mã số 2** cho tiến trình được gọi bằng `-File`. Nếu script phát sinh terminating error không được xử lý, cách PowerShell process trả trạng thái phụ thuộc vào cách gọi và phiên bản; nên kiểm tra theo hợp đồng và thử thực tế.

### Tính không tương đương khi gọi trong cùng phiên

~~~powershell
.\task.ps1 -InputPath 'data.txt'
~~~

khác với việc khởi chạy một `pwsh.exe` mới qua `-File`. Quy tắc scope, thay đổi trạng thái process và cách caller quan sát lỗi cần được quyết định theo **kiểu lời gọi**, không chỉ tên đuôi `.ps1`.

## 28. Wrapper CMD gọi PowerShell: một mẫu triển khai nhỏ

Một số hệ thống tự động hóa hoặc thao tác double-click quen dùng `.cmd` làm entry point, nhưng logic chính được viết bằng PowerShell.

Cấu trúc dự kiến:

~~~text
C:\Jobs\
  run.cmd
  task.ps1
~~~

Tệp `run.cmd`:

~~~bat
@echo off
setlocal

set "SCRIPT=%~dp0task.ps1"

where.exe pwsh.exe >NUL 2>&1
if not errorlevel 1 goto run_pwsh

>&2 echo PowerShell 7 was not found.
exit /b 127

:run_pwsh
pwsh.exe -NoProfile -NonInteractive -File "%SCRIPT%" -InputPath "%~1"
set "RC=%ERRORLEVEL%"

exit /b %RC%
~~~

Tệp `task.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    [Console]::Error.WriteLine("Input file not found: $InputPath")
    exit 2
}

Write-Output "Input file: $InputPath"
exit 0
~~~

Cách gọi từ CMD:

~~~bat
"C:\Jobs\run.cmd" "C:\Work\my data.json"
~~~

**Ý tưởng kiến trúc:**

1. `run.cmd` là entry point cho môi trường cần batch.
2. `%~dp0task.ps1` xác định script PowerShell cùng thư mục với wrapper.
3. Wrapper kiểm tra `pwsh.exe` có trong đường tìm lệnh.
4. `-NoProfile` giảm phụ thuộc vào profile PowerShell của người dùng.
5. `-NonInteractive` phù hợp với job không được đòi nhập liệu, nhưng không tự thay thế việc cung cấp đủ tham số.
6. `-File` gọi script PowerShell với đường dẫn được quote.
7. `%ERRORLEVEL%` lưu mã thoát của tiến trình PowerShell; wrapper trả mã đó bằng `exit /b`.
8. `task.ps1` kiểm tra file và dùng `-LiteralPath` để tránh wildcard trong đường dẫn.

**Giới hạn:** Wrapper minh họa nhận **một đối số đường dẫn**. Nếu truyền nhiều đối số hoặc chuỗi có ký tự đặc biệt của CMD, phải thiết kế quoting/binding cẩn thận hơn; `%~1` không phải bộ mã hóa argv tổng quát cho mọi dữ liệu không tin cậy. Script chỉ nên được triển khai khi được policy cho phép, và có thể cần đường dẫn tuyệt đối tới `pwsh.exe` được tổ chức phê duyệt.

## 29. Wrapper PowerShell gọi batch hoặc executable native

Ở chiều ngược lại, PowerShell có thể gọi batch script:

~~~powershell
$batchPath = 'C:\Jobs\legacy-task.cmd'

& $batchPath 'staging'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Legacy batch failed with exit code $rc"
}
~~~

Trong nhiều trường hợp Windows, PowerShell nhận biết `.cmd`/`.bat` và thực thi chúng qua cơ chế command processor phù hợp. Nếu cần hành vi của CMD cụ thể, bạn có thể gọi `cmd.exe` rõ ràng:

~~~powershell
& cmd.exe /c 'C:\Jobs\legacy-task.cmd'
$rc = $LASTEXITCODE
~~~

**Cảnh báo:** Dấu nháy và metacharacter của `cmd.exe /c` có thể gây lỗi nếu đường dẫn hoặc đối số động phức tạp. Đừng tự ghép thành chuỗi CMD từ dữ liệu không tin cậy; nếu logic mới không phụ thuộc batch, cân nhắc dùng PowerShell trực tiếp để giữ kiểu và ranh giới đối số.

### Có nên dùng `Start-Process`?

PowerShell có `Start-Process` để tạo tiến trình với tùy chọn phù hợp:

~~~powershell
$process = Start-Process -FilePath 'notepad.exe' -PassThru
~~~

Ví dụ có thể mở cửa sổ Notepad. Trong automation không muốn UI, đừng dùng chương trình giao diện như mẫu này. Khi cần đợi và lấy mã:

~~~powershell
$process = Start-Process -FilePath 'C:\Tools\report.exe' -Wait -PassThru
$process.ExitCode
~~~

`Start-Process` có cách truyền `-ArgumentList` và quoting cần được xem theo tài liệu/phiên bản; **không mặc định nó bảo toàn argv giống `& executable @array` trong mọi trường hợp**.

## 30. Security: PATH hijacking, extension ẩn và tệp giả mạo

Đuôi tệp và command search không chỉ là vấn đề tiện lợi; chúng có thể ảnh hưởng an toàn.

### PATH hijacking

Giả sử bạn định gọi `git.exe` đáng tin cậy, nhưng một thư mục không được kiểm soát nằm trước thư mục cài Git trong PATH và chứa executable tên tương tự. Nếu chỉ gõ `git`, shell có thể chạy công cụ không mong muốn theo quy tắc tìm lệnh.

Giảm rủi ro bằng:

- Giới hạn những thư mục được đưa vào PATH.
- Không thêm thư mục download/thư mục công khai vào đầu PATH.
- Dùng `Get-Command -All` hoặc `where.exe` để xem các ứng viên.
- Với job quan trọng, chỉ định đường dẫn executable **đã kiểm chứng**.
- Không tự tin vào tên lệnh hoặc extension khi không biết nguồn gốc file.

### Ẩn phần mở rộng trong Windows Explorer

Một tệp có thể hiển thị giống “report.pdf” nhưng tên thật lại là `report.pdf.exe` nếu Explorer ẩn extension của loại file đã biết. Điều này có thể bị lợi dụng để khiến người dùng nhầm tài liệu với executable.

Khi kiểm tra tệp không tin cậy, hãy hiển thị **file name extensions** trong Explorer hoặc xem tên thực bằng PowerShell:

~~~powershell
Get-Item -LiteralPath '.\report.pdf.exe' |
    Select-Object Name, Extension, Length
~~~

Mẫu này chỉ có tác dụng nếu file thực sự có; không phải yêu cầu tạo hoặc chạy nó.

### File association bị thay đổi

Một ứng dụng có thể đăng ký hoặc thay đổi association, khiến double-click tệp chạy ứng dụng khác. **Không chạy thử bằng double-click một tệp không rõ nguồn gốc** chỉ để “xem nó mở bằng gì”. Kiểm tra metadata và nguồn gốc trước.

### Quyền và policy

Quyền NTFS, tài khoản đang chạy, UAC, Defender, WDAC/AppLocker, execution policy và signed script có thể quyết định tệp nào được phép chạy. Nếu bị chặn, hãy xác định đúng lớp gây chặn; **không vô hiệu hóa hàng loạt bảo vệ** để tránh một thông báo lỗi.

## 31. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| CMD báo “not recognized” | Sai tên, không có trong PATH/PATHEXT, file không tồn tại | `where.exe name`; kiểm tra working directory |
| PowerShell báo không tìm thấy script trong current directory | Không ghi đường dẫn tường minh | Thử `.\script.ps1` sau khi xác minh file |
| `.ps1` không chạy do policy | Execution Policy, Mark of the Web hoặc chính sách tổ chức | `Get-ExecutionPolicy -List`; kiểm tra nguồn gốc |
| Double-click `.ps1` mở editor | File association/verb mở tệp | Gọi trong PowerShell bằng đường dẫn đúng |
| `.cmd` hiển thị tiếng Việt lỗi | Code page/encoding không phù hợp | Kiểm tra byte encoding, terminal, thử output ASCII |
| `.sh` trong WSL báo `^M` hoặc interpreter không tồn tại | CRLF ở shebang hoặc khác biệt môi trường | Kiểm tra LF/CRLF và dòng đầu `#!` |
| `.py` mở Store hoặc interpreter sai | App Execution Alias, launcher/PATH | `Get-Command python -All`; xác minh runtime |
| Script chạy từ Task Scheduler không tìm file | Working directory khác script directory | `$PSScriptRoot` hoặc `%~dp0` |
| Đường dẫn có khoảng trắng bị chia | Quoting sai, ghép một lệnh text | PowerShell `& $path @args`, CMD quote đường dẫn |
| Từ PowerShell gọi batch rồi không biết lỗi | Không đọc mã thoát sau lệnh native | Lưu `$LASTEXITCODE` ngay sau khi gọi |
| Từ batch gọi batch rồi không quay lại | Thiếu `call` | Dùng `call helper.cmd` khi muốn tiếp tục |
| Gõ tên lệnh chạy sai ứng dụng | Xung đột PATH/PATHEXT/alias/function | `Get-Command -All`, gọi tường minh đường dẫn |
| Một wrapper trả mã 0 dù bước con lỗi | Không truyền exit status về caller | CMD `exit /b %RC%` hoặc PowerShell `exit N` |
| `.exe` chạy ở máy A nhưng không chạy máy B | Kiến trúc, runtime, quyền, file hoặc policy | Xác minh error cụ thể; không chỉ đổi extension |

### Trình tự chẩn đoán đề xuất

1. **Xác định shell:** tab terminal đang dùng `cmd.exe`, Windows PowerShell hay PowerShell 7?
2. **Xác định tệp thật:** đường dẫn, extension, tồn tại, nguồn gốc và quyền.
3. **Xác định cách chạy:** native executable, interpreter, file association hay module loader?
4. **Xác định interpreter và phiên bản:** `powershell.exe`, `pwsh.exe`, Python, Bash/WSL?
5. **Kiểm tra PATH/PATHEXT:** shell có tìm đúng chương trình không?
6. **Kiểm tra quoting:** tên đường dẫn và đối số có bị tách/tokenize sai không?
7. **Kiểm tra policy:** lỗi do Execution Policy, quyền, Defender hay chương trình?
8. **Kiểm tra working directory và resource path:** file cấu hình nằm ở đâu?
9. **Kiểm tra encoding/line ending:** đặc biệt script chuyển giữa Windows và Linux.
10. **Kiểm tra stderr/exit code:** có đang nuốt lỗi hoặc trả mã 0 giả không?

## 32. Bài tập có đáp án

### Bài 1 — Chọn interpreter

**Câu hỏi:** Một tệp `task.cmd` viết bằng `@echo off`, `set "X=1"` và `exit /b`. Trình nào hiểu những câu lệnh này?

**Đáp án:** `cmd.exe`. Đó là batch script, không phải PowerShell/Bash script, dù bạn có thể gọi file từ một terminal PowerShell.

### Bài 2 — PowerShell script trong thư mục hiện tại

Bạn đã `Set-Location C:\Work\Scripts` và tệp `hello.ps1` nằm tại đó. Lệnh nào thể hiện rõ ý định gọi tệp local?

~~~powershell
.\hello.ps1 -Name 'Lan'
~~~

**Đáp án:** `.\hello.ps1` chỉ định đường dẫn tường minh. Gõ `hello.ps1` không mặc nhiên khiến PowerShell tìm current directory như CMD.

### Bài 3 — Đường dẫn chứa khoảng trắng

Cho:

~~~powershell
$script = 'C:\Work\My Scripts\hello.ps1'
~~~

**Yêu cầu:** Gọi script với `Name = Lan Nguyen`.

**Đáp án:**

~~~powershell
& $script -Name 'Lan Nguyen'
~~~

Không dùng `Invoke-Expression` hoặc ghép string lệnh.

### Bài 4 — Xem PATH và PATHEXT trong CMD

**Yêu cầu:** Xem các thư mục tìm lệnh và extension có thể được CMD thử khi gọi tên không có đuôi.

**Đáp án:**

~~~bat
echo %PATH%
echo %PATHEXT%
~~~

PATH thường phân tách bằng dấu `;`, còn PATHEXT thường có `.COM;.EXE;.BAT;.CMD` và các mục khác tùy hệ.

### Bài 5 — `where.exe` và `Get-Command`

**Câu hỏi:** Tại sao hai lệnh có thể không đưa cùng danh sách?

~~~powershell
where.exe git
Get-Command git -All
~~~

**Đáp án:** `where.exe` tìm file theo cơ chế Windows; `Get-Command` áp dụng command discovery của PowerShell và có thể xét alias, function, cmdlet, script và application.

### Bài 6 — Batch gọi batch

**Câu hỏi:** Tại sao nên viết `call helper.cmd` từ `main.cmd` nếu muốn xử lý tiếp kết quả helper?

**Đáp án:** `call` giúp điều khiển quay về batch caller. Thiếu nó có thể làm control chuyển sang batch helper mà không quay lại phần còn lại của main batch.

### Bài 7 — Script PowerShell với dữ liệu đầu vào

Tệp `task.ps1` khai báo:

~~~powershell
param([string]$InputPath)
Write-Output $InputPath
~~~

**Yêu cầu:** Gọi từ CMD với PowerShell 7 nếu có sẵn.

**Đáp án:**

~~~bat
pwsh.exe -NoProfile -NonInteractive -File ".\task.ps1" -InputPath "C:\Work\my data.json"
~~~

Phải có `pwsh.exe` được cài và Execution Policy cho phép. Từ CMD không nên gọi `.\task.ps1` rồi mặc định nó được chạy bằng PowerShell.

### Bài 8 — Khi double-click mở editor

**Câu hỏi:** Tệp `deploy.ps1` double-click chỉ mở editor. Có chứng minh nội dung `.ps1` sai không?

**Đáp án:** Không. File association quy định thao tác mở tệp trong Explorer. Để chạy, dùng PowerShell và đường dẫn hợp lệ; policy và quyền vẫn có thể ảnh hưởng.

### Bài 9 — Vì sao `.sh` không chạy trực tiếp trong CMD?

**Đáp án:** `cmd.exe` không phải Bash interpreter. Tệp `.sh` cần Bash hoặc shell tương thích trong WSL, Git Bash, MSYS2 hay môi trường Unix-like phù hợp. Shebang không tự cài Bash trên Windows.

### Bài 10 — Working directory khác script directory

Bạn gọi `C:\Jobs\task.ps1` khi current directory là `C:\Users\Lan`. Script cần đọc `C:\Jobs\config.json`.

**Đáp án:**

~~~powershell
$config = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
~~~

`$PSScriptRoot` cho biết thư mục script, không phụ thuộc current directory của caller.

### Bài 11 — Lấy mã thoát từ executable native

~~~powershell
& git status --short
$rc = $LASTEXITCODE
~~~

**Câu hỏi:** Vì sao nên lưu `$rc` ngay sau `git`?

**Đáp án:** Vì `$LASTEXITCODE` có thể bị cập nhật khi chạy native command khác. Nếu cần quyết định thành công/thất bại, phải kiểm tra đúng trạng thái của chương trình vừa gọi.

### Bài 12 — Batch trả mã lỗi

**Yêu cầu:** Một batch phát hiện lỗi cấu hình và trả mã `2` cho caller mà không dùng `exit` đóng toàn bộ CMD.

**Đáp án:**

~~~bat
@echo off
>&2 echo Invalid configuration.
exit /b 2
~~~

`exit /b` là lựa chọn phù hợp để kết thúc batch hiện tại và trả mã được chỉ định.

### Bài 13 — Extension bị ẩn

Một file hiển thị trong Explorer giống `invoice.pdf` nhưng tên thật là `invoice.pdf.exe`.

**Câu hỏi:** Tại sao nguy hiểm?

**Đáp án:** Extension cuối là `.exe`, nên tệp có thể được xử lý như executable, không phải PDF. Cần hiển thị phần mở rộng, xác minh nguồn file và không thử chạy tệp chưa tin cậy.

### Bài 14 — Script đa nền tảng

**Câu hỏi:** Bạn có một script dùng Bash `set -euo pipefail` và `grep`. Có thể chỉ đổi đuôi `.sh` thành `.ps1` để chạy trong PowerShell không?

**Đáp án:** Không. Bash và PowerShell khác ngôn ngữ, cú pháp, pipeline và mô hình lỗi. Hoặc chạy bằng Bash trong môi trường tương thích, hoặc **viết lại logic** theo API và quy tắc PowerShell.

### Bài 15 — Policy chặn script

PowerShell báo script bị chặn bởi Execution Policy. **Việc đầu tiên cần làm là gì?**

**Đáp án:** Xem `Get-ExecutionPolicy -List`, xác minh nguồn gốc script và chính sách tổ chức. Không vô hiệu hóa các lớp bảo vệ chỉ để chạy tệp không rõ nguồn gốc.

## 33. Checklist trước khi đưa script Windows vào automation

- [ ] Tôi biết tệp là **native executable, batch, PowerShell, Python hay Bash script**.
- [ ] Tôi gọi đúng **interpreter và phiên bản runtime** đã được cài/phê duyệt.
- [ ] Tôi không phụ thuộc vào **file association** hoặc double-click cho CI/Task Scheduler.
- [ ] Tôi dùng đường dẫn tường minh khi cần gọi đúng file trong current directory.
- [ ] Tôi đã kiểm tra `PATH`, `PATHEXT` và precedence của lệnh khi có nhiều ứng viên.
- [ ] Tôi không thêm thư mục không tin cậy vào đầu PATH.
- [ ] Tôi đã quote đúng đường dẫn chứa dấu cách và không ghép dữ liệu động thành lệnh executable.
- [ ] Tôi dùng `call` phù hợp nếu một batch gọi batch khác rồi phải tiếp tục.
- [ ] Tôi dùng `$PSScriptRoot` hoặc `%~dp0` nếu tài nguyên nằm cùng thư mục script.
- [ ] Tôi phân biệt scope PowerShell, dot-sourcing và process PowerShell mới.
- [ ] Tôi biết giới hạn của Execution Policy và không coi nó là bảo đảm bảo mật tuyệt đối.
- [ ] Tôi đã kiểm tra quyền file, chữ ký/nguồn gốc khi cần và không chạy tệp không rõ nguồn.
- [ ] Tôi đã quyết định encoding/BOM/line ending theo interpreter thực tế.
- [ ] Tôi kiểm tra CRLF khi chạy `.sh` trong WSL/Linux.
- [ ] Tôi biết chương trình ghi gì ở stdout, stderr và trả mã thoát nào.
- [ ] Tôi lưu và truyền **exit code đúng** từ tiến trình con về caller.
- [ ] Tôi đã thử với trường hợp lỗi: file thiếu, đường dẫn có khoảng trắng, interpreter thiếu và quyền bị chặn.
- [ ] Tôi không bật tracing/logging có thể làm lộ token, mật khẩu hoặc dữ liệu nhạy cảm.

## 34. Ghi nhớ

**Đuôi tệp là dấu hiệu về cách sử dụng, không phải phép tự động chuyển đổi ngôn ngữ hoặc chứng minh an toàn.** `.exe` thường là chương trình Windows native; `.bat`/`.cmd` được `cmd.exe` diễn giải; `.ps1` cần PowerShell; `.psm1`/`.psd1` tham gia cơ chế module; `.sh` cần Bash hoặc shell tương thích; `.py` cần Python runtime phù hợp.

**Cách gọi phụ thuộc shell.** Trong CMD, `PATH` và `PATHEXT` ảnh hưởng tìm executable/script; trong PowerShell, đường dẫn cục bộ thường cần `.\`, còn `&` giúp gọi đường dẫn lưu trong biến. `Get-Command` và `where.exe` hỗ trợ kiểm tra chương trình thực sự sẽ chạy. Double-click và file association không thay thế việc gọi interpreter tường minh trong script/CI.

**Hãy phân biệt chạy, nạp và gọi tiến trình mới.** `.\script.ps1`, `. .\functions.ps1` và `pwsh -File script.ps1` có tác động scope/vòng đời khác nhau. Với batch, `call` và `exit /b` giúp kiểm soát điều khiển/mã trả. Với PowerShell, kiểm tra `$LASTEXITCODE` cho native executable và dùng `exit N` khi cần trả mã từ `-File`.

Cuối cùng, một script Windows đáng tin cậy cần **đường dẫn và quoting chính xác, interpreter được hỗ trợ, encoding phù hợp, policy/quyền đúng, stdout/stderr tách bạch và mã thoát được kiểm tra**. Những yếu tố ấy quan trọng hơn việc chỉ đặt một extension trông giống “tệp chạy được”.
