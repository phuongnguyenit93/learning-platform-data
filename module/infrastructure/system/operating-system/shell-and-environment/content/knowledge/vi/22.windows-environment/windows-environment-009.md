# Ứng dụng GUI, trình khởi chạy và môi trường được kế thừa

Một ứng dụng Windows mở bình thường từ **Start menu** nhưng báo “không tìm thấy Git”; cũng chính ứng dụng ấy khi khởi chạy từ **PowerShell** lại nhìn thấy `git.exe`. Một IDE mở từ biểu tượng trên Desktop không nhận biến `JAVA_HOME` vừa cập nhật, trong khi IDE được mở từ một terminal mới nhận đúng. Một script dùng `Start-Process` khởi động được chương trình nhưng không tìm thấy tệp `config.json` khi chương trình truy cập đường dẫn tương đối.

Các tình huống này không nhất thiết là lỗi của bản thân chương trình. Trên Windows, một process nhận **khối biến môi trường (environment block)** ban đầu khi được tạo, có **current working directory**, **token/quyền**, **standard handles** và cách tìm executable phụ thuộc **trình khởi chạy**. Nhấp đúp một file, mở qua Explorer, chạy từ `cmd.exe`, PowerShell, Windows Terminal, Task Scheduler hoặc một service có thể đi qua **những cơ chế khác nhau**.

Bài **“Ứng dụng GUI, trình khởi chạy và môi trường được kế thừa”** thuộc chương **Môi trường Windows** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu là kết nối shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và tiến trình; phân biệt Bash với PowerShell để xây các workflow **dễ kiểm chứng, an toàn và nhất quán**.

> **Phạm vi:** Ví dụ tập trung Windows 10/11 và Windows Server hiện đại, PowerShell 7+ hoặc Windows PowerShell 5.1 khi được nêu. Chi tiết giao diện Start menu, broker process và đường dẫn cài phần mềm thay đổi theo phiên bản, ứng dụng và quản trị hệ thống. Chỉ quan sát, khởi chạy process thử và sửa **biến ở phạm vi process** trong ví dụ; không yêu cầu chỉnh registry, PATH toàn máy, UAC hoặc chính sách bảo mật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **environment block** của process Windows và cơ chế kế thừa theo thời điểm tạo process.
- Phân biệt biến **Process**, **User**, **Machine** và tác động của việc cập nhật chúng đến process đang chạy.
- Hiểu vì sao Explorer, Start menu, shortcut, PowerShell, `cmd.exe`, IDE, Task Scheduler, service và SSH có thể tạo process với environment khác nhau.
- Phân biệt `PATH`, `PATHEXT`, `App Paths`, Windows **App Execution Aliases** và file association khi tìm/chạy chương trình.
- Dùng `$env:VAR`, `Get-ChildItem Env:` theo phạm vi an toàn và `[Environment]::GetEnvironmentVariable` để chẩn đoán.
- Dùng `Start-Process`, call operator `&` và `System.Diagnostics.ProcessStartInfo` theo đúng nhu cầu; hiểu giới hạn của quoting/argv.
- Biết `-WorkingDirectory`, `-ArgumentList`, `-Wait`, `-PassThru`, `-NoNewWindow` và `-RedirectStandardOutput` giải quyết các vấn đề khác nhau.
- Phân biệt ứng dụng GUI với console application trong cách giao tiếp bằng stdin/stdout/stderr, cửa sổ và exit code.
- Giải thích tại sao việc mở URL/document từ shell không giống chạy executable trực tiếp.
- Kiểm tra tác động của **UAC elevation**, security token, user profile, session 0 và background services.
- Thiết kế ma trận thử nghiệm cùng một ứng dụng qua các launcher, lưu PID, environment, working directory, stdout/stderr và mã thoát.
- Phân biệt PowerShell/cmd/WSL/Bash khi thiết lập và truy cập biến môi trường.
- Tránh lộ secret, sai quoting, process injection, chỉnh PATH bừa bãi và phụ thuộc vào environment ngẫu nhiên của GUI.

## 2. Bức tranh tổng thể: ai mở ứng dụng?

~~~mermaid
flowchart TD
    U["Người dùng / scheduler / service"] --> A{"Nguồn khởi chạy"}
    A --> E["Explorer / Start / shortcut"]
    A --> P["PowerShell / cmd"]
    A --> I["IDE / Windows Terminal / SSH"]
    A --> S["Task Scheduler / Service Control Manager"]
    E --> L["Shell launch / association / broker"]
    P --> C["Direct native command / Start-Process / cmd start"]
    I --> C
    S --> X["Hệ quản lý process/session tương ứng"]
    L --> N["Process mới"]
    C --> N
    X --> N
    N --> V["Environment block ban đầu"]
    N --> W["Working directory"]
    N --> T["Token, session, desktop"]
    N --> H["stdin, stdout, stderr, console"]
    N --> R["Executable + arguments + config"]
~~~

**Một đường dẫn executable giống nhau không bảo đảm hai lần chạy có cùng môi trường.** Ngoài `PATH`, hãy xem **process nào đóng vai trò launcher**, environment nó cung cấp, current directory, account, quyền, TTY/console và cách truyền tham số.

Cũng không nên suy luận rằng “nhấp Start menu tức Explorer.exe luôn là parent trực tiếp”. Trên các bản Windows và loại ứng dụng khác nhau, shell, broker, app container hoặc dịch vụ có thể tham gia tạo process. Trình khởi chạy **theo nghĩa chức năng** quan trọng hơn một tên PID cha cố định.

## 3. Environment block của process là gì?

Windows cung cấp cho một process một tập cặp **tên = giá trị** môi trường. Trong process, chương trình có thể đọc một giá trị như `PATH` hoặc `TEMP` qua Win32 API, .NET runtime hoặc thư viện ngôn ngữ.

Ví dụ trong PowerShell:

~~~powershell
$env:PATH
$env:TEMP
$env:USERPROFILE
~~~

### Quy tắc chính

1. Process mới thường **nhận một bản environment ban đầu** được lấy từ process tạo nó, trừ khi launcher chỉ định một block khác.
2. Đó là trạng thái ban đầu **tại thời điểm khởi tạo**, không phải một reference sống liên kết mọi process.
3. Thay đổi environment **trong process A** không tự cập nhật process B đã tồn tại.
4. Child thay đổi biến của chính nó không tự thay đổi environment của parent.
5. Hai process cùng tên executable có thể có biến môi trường khác nhau.
6. Environment không phải nơi lưu thông tin an toàn để chia sẻ secret giữa các tài khoản hoặc làm kho cấu hình bền vững.

Ví dụ khái niệm:

~~~text
PowerShell A: APP_MODE=development
    │ tạo
    └── Process B: APP_MODE=development (bản ban đầu)
          │ tự đổi APP_MODE=testing
          └── Process C: APP_MODE=testing

PowerShell A vẫn APP_MODE=development.
Process B/C không tự thấy những thay đổi sau này của A.
~~~

**Lưu ý:** Mô hình trên minh họa cơ chế kế thừa mặc định. Một launcher có thể tạo environment block riêng, lọc/ghi đè biến, chạy dưới tài khoản khác hoặc nhờ broker/service tạo process. Vì vậy không phải mọi process “trông như child” đều nhận nguyên trạng toàn bộ môi trường của giao diện đã bấm.

## 4. Process, User và Machine là ba phạm vi khác nhau

Windows hỗ trợ cấu hình biến môi trường từ nhiều phạm vi. Trong .NET/PowerShell trên Windows thường phân biệt:

| Phạm vi | Ý nghĩa | Thời điểm tác động |
| --- | --- | --- |
| **Process** | Environment hiện thời của một process | Ngay trong process đó; process con được tạo sau có thể kế thừa |
| **User** | Cấu hình biến môi trường bền vững cho user hiện tại | Những environment block mới được xây dựng phù hợp từ user config |
| **Machine** | Cấu hình biến môi trường bền vững ở phạm vi máy | Những environment block mới theo policy và quyền truy cập |

Trên Windows, các giá trị bền vững phổ biến được lưu ở những vùng như:

~~~text
User:    HKEY_CURRENT_USER\Environment
Machine: HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
~~~

Đây là mô tả **vị trí cấu hình**, không phải lời khuyên sửa registry thủ công. Một số biến đặc biệt có nguồn khác; profile, logon và system components có thể xây dựng environment block theo quy tắc riêng.

### PATH là trường hợp đáng chú ý

`PATH` có thể được tạo/kết hợp từ những phần cấu hình User và Machine theo cách Windows/session manager xây environment, cùng những thay đổi của launcher. Không suy luận giản đơn rằng:

~~~text
PATH_process luôn bằng Machine_PATH + User_PATH
~~~

cho **mọi process**, vì process đã có thể kế thừa một PATH được sửa, có runtime appends, PATH của venv, hoặc được tạo bằng custom environment.

## 5. Environment được kế thừa là “ảnh chụp”, không phải bảng điều khiển trực tiếp

Giả sử bạn mở PowerShell A:

~~~powershell
$env:DEMO_SETTING = 'first'
~~~

Từ PowerShell A khởi chạy PowerShell B:

~~~powershell
pwsh -NoProfile -Command '$env:DEMO_SETTING'
~~~

B thông thường nhận `first` khi được tạo.

Sau đó A sửa:

~~~powershell
$env:DEMO_SETTING = 'second'
~~~

Điều này **không tự cập nhật** process B nếu B còn đang chạy. Một process C được tạo **sau** từ A có thể nhận `second`.

### Biến môi trường không truyền ngược qua process boundary

B có thể chạy:

~~~powershell
$env:DEMO_SETTING = 'child-value'
~~~

nhưng A vẫn giữ giá trị của mình.

### Không coi registry update là “broadcast trực tiếp tới mọi process”

Khi một user hoặc công cụ cập nhật cấu hình môi trường bền vững, các process **đang chạy** không tự thay bản environment block hiện có. Một số Windows components có thể nhận thông báo thay đổi môi trường và cập nhật **cách chúng khởi chạy process sau**, nhưng không có bảo đảm đồng bộ tất cả process cũ.

## 6. Thay đổi biến ở phạm vi process trong PowerShell

Trong PowerShell:

~~~powershell
$env:APP_STAGE = 'diagnostic'
Write-Output $env:APP_STAGE
~~~

Đây là thay đổi cho **PowerShell process hiện tại**. Một child process tạo sau có thể nhận giá trị này theo cơ chế kế thừa.

Khôi phục giá trị trong **cùng process**:

~~~powershell
$old = [Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Process
)

try {
    $env:APP_STAGE = 'diagnostic'
    # Chạy tác vụ kiểm tra tại đây.
    Write-Output $env:APP_STAGE
}
finally {
    [Environment]::SetEnvironmentVariable(
        'APP_STAGE',
        $old,
        [EnvironmentVariableTarget]::Process
    )
}
~~~

**Điểm thiết kế:** Thay vì thay environment của phiên chính rồi cố rollback, mở **process thử riêng** hoặc tạo custom environment cho child thường dễ cô lập hơn. Khi script có nhiều thao tác đồng thời trong cùng process/runspace, chỉnh `$env:PATH` tạm thời có thể ảnh hưởng các lệnh khác chạy cùng lúc.

### Tránh đổi User/Machine trong bài chẩn đoán

Không dùng:

~~~powershell
# KHÔNG chạy chỉ để thử một lỗi GUI:
# [Environment]::SetEnvironmentVariable(
#     'PATH', 'C:\Something', 'Machine'
# )
~~~

Lệnh đó có thể ảnh hưởng nhiều ứng dụng hoặc phá command lookup khi không ghép giá trị cũ đúng cách. Các thay đổi persistent cần được review, backup và tuân quyền quản trị.

## 7. `cmd.exe` có cách biểu diễn biến môi trường khác PowerShell

Trong Command Prompt:

~~~bat
set APP_STAGE=diagnostic
echo %APP_STAGE%
~~~

`set` thay biến **trong process cmd hiện tại**. Các process được tạo sau từ nó thường kế thừa giá trị, còn chương trình đang chạy ở nơi khác không tự thay đổi.

Trong PowerShell:

~~~powershell
$env:APP_STAGE = 'diagnostic'
Write-Output $env:APP_STAGE
~~~

**Không dùng `%APP_STAGE%` trong PowerShell** và không dùng `$env:APP_STAGE` trong `cmd.exe` với kỳ vọng hai interpreter có cùng cú pháp.

### Dùng `setlocal` trong batch

~~~bat
@echo off
setlocal
set "APP_STAGE=diagnostic"
echo %APP_STAGE%
endlocal
~~~

`setlocal`/`endlocal` giới hạn những thay đổi của batch theo cơ chế `cmd.exe`. Cú pháp `set "NAME=value"` giúp hạn chế khoảng trắng vô tình ở cuối giá trị.

### `setx` không thay thế `set`

`setx` thường dùng để **lưu giá trị môi trường bền vững** cho những process về sau; nó **không cập nhật ngay environment của cmd/PowerShell đang chạy**. Dùng `setx PATH ...` thiếu kiểm soát có nguy cơ làm hỏng PATH hoặc làm mất/thay dữ liệu vì khác biệt expansion/giới hạn implementation.

**Trong chẩn đoán, không dùng `setx` để “làm mới” một phiên hiện tại**. Ưu tiên process-local `set` hoặc `$env:...`.

## 8. Mở GUI từ Start menu hoặc Explorer nhận môi trường nào?

Khi người dùng nhấp biểu tượng ứng dụng trong Start menu, Explorer hoặc một shortcut, Windows Shell (và có thể các broker liên quan) sẽ thực hiện logic khởi chạy. Environment của ứng dụng có thể dựa vào **launcher/broker tạo process thực tế**, môi trường logon của user hoặc block được cung cấp có chủ đích.

### Tại sao khác với terminal?

Giả sử trong PowerShell:

~~~powershell
$env:TOOL_HOME = 'C:\Tools\Lab'
~~~

Rồi bạn:

1. Chạy app từ PowerShell này.
2. Mở app bằng biểu tượng trên Start menu.

Bản app mở từ PowerShell có thể nhận `TOOL_HOME`. Bản app mở từ Start menu **không đương nhiên nhận** thay đổi process-local vừa thực hiện trong PowerShell, vì nó không được tạo theo đường kế thừa môi trường từ process đó.

### Đừng giả định “Explorer luôn tự cập nhật”

Một số cấu hình môi trường User/Machine có thể được cập nhật lúc logon hoặc sau thông báo hệ thống và những launcher đáp ứng. Nhưng một Explorer/IDE đã chạy lâu có thể tiếp tục sử dụng state cũ, và broker có thể xử lý riêng.

**Bước chẩn đoán:** So sánh app được tạo từ **một terminal mới**, **terminal cũ** và **GUI launcher**. Nếu khác nhau, thu process environment hoặc tạo ứng dụng quan sát có kiểm soát; không suy đoán nguyên nhân chỉ từ tên cửa sổ.

## 9. Windows Terminal chỉ là một mắt xích của chuỗi khởi chạy

Một sơ đồ thường gặp:

~~~text
User mở Windows Terminal
    └── Windows Terminal/host
          └── PowerShell tab
                └── git.exe
~~~

Nhưng Windows Terminal, conhost/OpenConsole, ConPTY, shell profile và các process trung gian có thể tạo ra cấu trúc cụ thể khác theo phiên bản.

### Các điểm có thể ảnh hưởng environment

- Terminal được mở từ Start menu hay từ PowerShell cũ.
- Settings/profile của terminal chọn executable và startup directory nào.
- Shell profile script có sửa PATH hoặc biến môi trường sau khi process chạy hay không.
- Một tab mới tạo shell process riêng, có thể nhận môi trường theo launcher và cấu hình terminal.
- Terminal app đã mở từ trước có thể giữ môi trường không giống terminal app khởi chạy sau update.

**Đừng đồng nhất “tab mới” với “đăng nhập mới”**. Nó có thể là shell mới trong một terminal host còn chạy lâu.

### Kiểm tra PowerShell process hiện tại

~~~powershell
[pscustomobject]@{
    PID = $PID
    Shell = $PSVersionTable.PSEdition
    Version = $PSVersionTable.PSVersion.ToString()
    Cwd = (Get-Location).Path
    Path = $env:PATH
}
~~~

`$env:PATH` có thể là dữ liệu dài hoặc chứa đường dẫn nhạy cảm; khi chia sẻ log nên hạn chế/redact phù hợp.

## 10. Shortcut `.lnk` và trường “Start in” khác đường dẫn executable

Một shortcut GUI có thể chứa:

- **Target**: chương trình hoặc tài nguyên cần mở.
- **Arguments**: tham số được truyền.
- **Start in**: working directory của tiến trình được mở trong những tình huống phù hợp.
- **Run mode**: cách hiển thị cửa sổ.
- Cấu hình đặc thù của ứng dụng/shell.

Ví dụ:

~~~text
Target:   C:\Tools\My App\app.exe
Args:     --config "C:\Data\Project A\settings.json"
Start in: C:\Data\Project A
~~~

`Start in` **không phải** vị trí file `.exe`, và không mặc định tương đương `%USERPROFILE%`.

### Rủi ro của đường dẫn tương đối

App gọi:

~~~text
.\settings.json
~~~

sẽ tìm theo **current working directory của process**, không tự lấy thư mục executable. Khi mở từ shortcut có Start in khác, app có thể lấy file không đúng.

**Thiết kế bền vững:** xác định config bằng absolute path, hoặc dựa vào một vị trí được xác định rõ theo hợp đồng ứng dụng. Không lấy `.\` là “thư mục chứa app”.

## 11. File association: mở tài liệu không đồng nghĩa chạy chương trình CLI

Khi double-click `report.csv` hoặc mở `https://example.org`, Shell có thể tra **file association/protocol handler**, chọn ứng dụng mặc định và gửi yêu cầu mở tài nguyên.

Với PowerShell:

~~~powershell
Invoke-Item -LiteralPath 'C:\Work\report.csv'
~~~

Hoặc với một tài nguyên do bạn tin cậy:

~~~powershell
Start-Process -FilePath 'C:\Work\report.csv'
~~~

Những cách này thường hướng tới **mở bằng ứng dụng đã đăng ký**, không phải cách chắc chắn gọi một CLI và đọc stdout/stderr.

### Giới hạn phải hiểu

- File có thể không tồn tại hoặc không có association.
- Một app GUI đã tồn tại có thể **nhận yêu cầu mở file**, không tạo process mới riêng.
- Default app có thể thay đổi theo user/policy.
- Hành động mở có thể gây side effect; file tài liệu không tin cậy vẫn có thể kích hoạt macro hoặc nội dung nguy hiểm tùy ứng dụng.
- Exit code của “mở tài liệu” không phải exit code xử lý nghiệp vụ của ứng dụng đích.

**Không dùng `Start-Process report.csv` để xác nhận đã xử lý thành công file CSV.** Đối với automation, chọn executable và API xử lý có kết quả có thể kiểm tra.

## 12. Windows “Run” và Start menu search không phải PATH thuần

Khi nhập tên chương trình vào **Win+R**, Start menu search, Explorer address bar hoặc hộp mở file, Windows có thể dùng **ShellExecute**, các đăng ký ứng dụng, association, App Paths, search UI hoặc logic riêng.

Điều đó khác với command lookup của PowerShell hay `cmd.exe`:

~~~powershell
Get-Command mytool -All
~~~

~~~bat
where mytool
~~~

Nếu ứng dụng mở được từ Win+R nhưng `Get-Command mytool` không thấy, **không thể kết luận PATH hỏng**. Có thể GUI launcher giải quyết tên bằng một cơ chế khác.

### Các lớp lookup cần tách riêng

| Cơ chế | Được dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| `PATH` | Danh sách thư mục tìm executable theo quy tắc CLI | `C:\Windows\System32` |
| `PATHEXT` | Các extension được xét cho một số command lookup Windows | `.COM;.EXE;.BAT;.CMD` |
| App Paths registry | Shell có thể biết executable qua đăng ký ứng dụng | Mở app theo tên trong một số shell paths |
| File association | Mở `.txt`, `.pdf`, protocol | Double-click tài liệu |
| App Execution Alias | Tên CLI có thể chuyển tới app/installer/shortcut khác | Một số alias ở WindowsApps |
| Current directory | Có thể tham gia lookup theo interpreter/API | `.\mytool.exe` |

**Không có một thuật toán lookup duy nhất** cho mọi GUI launcher, PowerShell, CMD, Windows API, ShellExecute và WSL.

## 13. `PATH` trên Windows: danh sách thư mục, không phải file

Trong PowerShell trên Windows:

~~~powershell
$env:PATH -split ';'
~~~

Trong `cmd.exe`:

~~~bat
echo %PATH%
~~~

PATH thường gồm những **thư mục**, ngăn cách bằng dấu chấm phẩy (`;`) trên Windows. Khi cần câu lệnh đa nền tảng từ PowerShell:

~~~powershell
$entries = $env:PATH -split [IO.Path]::PathSeparator
$entries
~~~

`[IO.Path]::PathSeparator` chọn ký tự separator theo hệ đang chạy. Trên Unix-like nó thường là `:`.

### Một số lỗi thường gặp

- PATH trong process GUI cũ khác PATH trong terminal mới.
- Một thư mục cần thiết chưa được thêm vào PATH của **process khởi chạy ứng dụng**.
- Path có dấu cách bị ghép/quote sai trong cấu hình startup hoặc lệnh.
- PATH trỏ tới thư mục có executable khác version.
- Một thư mục không tin cậy nằm ở đầu PATH.
- PATH bị chỉnh bằng công cụ persistent mà bỏ sót phần cũ.
- Tool thực tế chỉ nằm trong một virtual environment/SDK.

### Bảo mật PATH

Không đặt working directory, thư mục Downloads hoặc thư mục world-writable lên trước các đường dẫn đáng tin cậy chỉ để “sửa command not found”. Điều đó có thể làm một process chạy **executable giả mạo** có tên trùng command hợp lệ.

## 14. `PATHEXT` và lệnh không ghi phần mở rộng

Trên Windows, `PATHEXT` có thể ảnh hưởng việc thực thi tên command không có extension trong `cmd.exe` và một số môi trường.

Quan sát:

~~~powershell
$env:PATHEXT -split ';'
~~~

Các extension thường gặp:

~~~text
.COM
.EXE
.BAT
.CMD
~~~

Danh sách chính xác phụ thuộc cấu hình. Một số setup thêm `.PS1` hoặc các loại file khác; **không coi chúng có cùng quy tắc thực thi hoặc bảo mật**.

### Đừng mặc định mọi API dùng PATHEXT giống CMD

- `cmd.exe` có command resolution riêng.
- PowerShell có command types riêng (alias, function, cmdlet, script, application) và chính sách chạy script.
- `CreateProcess` có các quy tắc riêng về tên executable.
- ShellExecute có thể dùng association/App Paths.
- WSL Bash dùng quy tắc PATH/Linux riêng.

Khi viết automation cần chính xác, ưu tiên **đường dẫn executable đầy đủ** và arguments tường minh thay vì dựa vào PATHEXT hoặc association chưa xác minh.

## 15. App Paths: vì sao GUI launcher mở được app dù `Get-Command` không tìm thấy?

Windows Shell có thể dùng thông tin đăng ký **App Paths** để tìm ứng dụng qua một tên executable khi thực hiện một số kiểu shell launch.

Một số đường dẫn registry thường liên quan:

~~~text
HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\App Paths
HKEY_LOCAL_MACHINE\Software\Microsoft\Windows\CurrentVersion\App Paths
~~~

Các key ứng dụng có thể đăng ký **đường dẫn executable** và thông tin hỗ trợ như PATH phụ trợ cho việc khởi chạy bằng Shell. Đây **không phải** cơ chế chung của mọi lệnh gọi trong `cmd.exe` hoặc PowerShell.

### Tại sao cần phân biệt?

| Cách gọi | Câu hỏi |
| --- | --- |
| Double-click shortcut | Shortcut/Shell sẽ giải quyết target ra sao? |
| Win+R với tên app | Shell có thể tra App Paths/alias/association không? |
| `Get-Command app -All` | PowerShell tìm thấy command types nào? |
| `where.exe app` | Các file executable trong PATH theo cách `where.exe` tìm? |
| `CreateProcess` với file path | API có executable path rõ và environment block nào? |

App Paths là một lớp **đăng ký khởi chạy**, không phải bằng chứng app directory phải xuất hiện trong PATH mọi process.

### Không sửa App Paths để chữa một lệnh CLI thiếu

Nếu automation dùng `& "C:\Tools\App\app.exe" ...`, hãy giữ absolute executable path hoặc cấu hình dependency rõ. Đừng tự tạo registry App Paths machine-wide chỉ để tránh chỉ định đường dẫn trong một script.

## 16. App Execution Aliases và thư mục WindowsApps

Một số Windows installations có **App Execution Aliases**, cho phép một tên lệnh như `python.exe` hoặc tên ứng dụng khác được ánh xạ đến cơ chế app/installer. Alias khả dụng tùy bản Windows, các ứng dụng đã cài và cài đặt của user.

PowerShell:

~~~powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
~~~

Nếu một command trỏ tới thư mục kiểu `WindowsApps`, nó có thể là alias chứ không nhất thiết một bản Python runtime đầy đủ. **Không suy ra chắc chắn** chỉ từ tên file; cần kiểm tra hành vi và version thực tế của command.

### Những tình huống thường gặp

- Có nhiều Python cài qua Store, installer, package manager hoặc virtual environment.
- `python` và `py` có thể đi qua **các launcher khác nhau**.
- Windows Terminal mở từ một process có PATH khác nên gọi alias/binary khác.
- Một IDE dùng interpreter path được lưu trong project, không dùng PATH của shell.
- Một terminal WSL dùng `/usr/bin/python3` của Linux, không phải alias Windows cùng tên.

### Cách xác minh

1. Ghi nhận phiên shell và PATH.
2. Quan sát `Get-Command -All` hoặc `where.exe`.
3. Gọi chương trình với tùy chọn version được hỗ trợ.
4. Dùng absolute path của interpreter/venv nếu workflow cần đúng version.
5. Tránh xóa/tắt toàn bộ aliases của máy khi chưa phân biệt công cụ đang sử dụng.

## 17. `Get-Command`, `where.exe` và `where` là ba chuyện khác

Trong PowerShell:

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
where.exe git
~~~

`Get-Command` có thể trả:

- Alias.
- Function.
- Cmdlet.
- Script.
- External application.

`where.exe` là executable Windows, tìm file theo quy tắc của chương trình `where.exe`, hữu ích để kiểm tra nhiều path candidate.

### Lỗi kinh điển: gõ `where` trong PowerShell

~~~powershell
Get-Alias where
~~~

Trong PowerShell, `where` thường là alias của `Where-Object`, không phải `where.exe`. Để gọi công cụ ngoài, chỉ định rõ:

~~~powershell
where.exe git
~~~

Trong Command Prompt:

~~~bat
where git
~~~

Thông thường gọi Windows `where.exe` theo cơ chế command lookup của CMD.

**Cảnh báo:** Những công cụ này không đảm bảo trả “đúng chương trình mà ShellExecute/Start menu sẽ mở”. Chúng chỉ giúp quan sát **một cơ chế lookup cụ thể**.

## 18. PowerShell call operator `&`: khi đã có executable rõ ràng

Trong PowerShell:

~~~powershell
$exe = 'C:\Program Files\My Tool\tool.exe'
& $exe --version
$rc = $LASTEXITCODE
~~~

Đây là mẫu minh họa, chỉ chạy khi executable tồn tại và hỗ trợ `--version`.

### Tại sao cần `&`?

Khi executable path chứa khoảng trắng và được lưu trong một biến/string, `&` yêu cầu PowerShell **gọi giá trị đó như một command**.

Không đúng:

~~~powershell
# Không chạy như một command:
# 'C:\Program Files\My Tool\tool.exe' --version
~~~

Không nên:

~~~powershell
# Rủi ro: biến dữ liệu thành mã PowerShell:
# Invoke-Expression "$exe --version"
~~~

### Đối số là dữ liệu, không phải một command string

~~~powershell
$exe = 'C:\Tools\safe-check.exe'
$file = 'C:\Data\Project A\input.json'

& $exe --input $file
~~~

PowerShell nhận các thành phần argument theo cú pháp native-command invocation của phiên hiện tại. Quy tắc chuyển argument sang native Windows process có **khác biệt giữa Windows PowerShell 5.1 và PowerShell 7 hiện đại**; cần kiểm thử riêng những đối số có dấu quote, khoảng trắng hoặc empty strings.

**Không dùng `Invoke-Expression` để chữa quoting.** Nó làm input từ người dùng có nguy cơ trở thành code.

## 19. `Start-Process` và cách điều khiển việc mở ứng dụng

PowerShell:

~~~powershell
Start-Process -FilePath 'notepad.exe'
~~~

Trên Windows có Notepad, lệnh có thể yêu cầu mở ứng dụng GUI. Đây là ví dụ tương tác; không nên chạy trong môi trường không có desktop.

### Các tham số đáng chú ý

| Tham số | Vai trò |
| --- | --- |
| `-FilePath` | Executable hoặc tài nguyên được xử lý theo khả năng launcher |
| `-ArgumentList` | Tham số truyền cho ứng dụng |
| `-WorkingDirectory` | Thư mục làm việc ban đầu theo cơ chế start |
| `-Wait` | Chờ theo hợp đồng cmdlet và platform |
| `-PassThru` | Trả process object khi có thể |
| `-NoNewWindow` | Dùng cửa sổ console hiện tại trong những trường hợp phù hợp |
| `-WindowStyle` | Gợi ý kiểu hiển thị trên nền tảng hỗ trợ |
| `-Verb RunAs` | Yêu cầu elevation qua cơ chế shell khi phù hợp |
| `-RedirectStandardOutput` | Đưa stdout vào file nếu process hỗ trợ |
| `-RedirectStandardError` | Đưa stderr vào file nếu process hỗ trợ |
| `-Environment` | Chỉnh môi trường của child trong các PowerShell versions có hỗ trợ |
| `-UseNewEnvironment` | Chọn environment mới theo hợp đồng của cmdlet, có hạn chế Windows |

Không phải mọi tham số có thể dùng đồng thời. Những tham số như `-Verb` thường phụ thuộc ShellExecute, trong khi redirection/custom environment thường đòi cấu hình tạo process khác.

### Kiểm tra tham số theo phiên thật

~~~powershell
(Get-Command Start-Process).Parameters.Keys |
    Sort-Object
~~~

Đây là cách an toàn khi cần hỗ trợ Windows PowerShell 5.1 và PowerShell 7+, vì **một parameter xuất hiện ở phiên mới không có nghĩa phiên cũ hỗ trợ**.

## 20. `Start-Process -WorkingDirectory`: sửa đúng lỗi file tương đối

Giả sử app đọc `.\config.json` trong working directory. Thay vì hi vọng “thư mục chứa exe” được dùng, đặt working directory tường minh:

~~~powershell
Start-Process -FilePath 'C:\Tools\My App\app.exe' -WorkingDirectory 'C:\Work\Project A'
~~~

Ví dụ chỉ có ý nghĩa khi executable và folder tồn tại.

### Phân biệt ba đường dẫn

~~~text
Executable:         C:\Tools\My App\app.exe
Working directory:  C:\Work\Project A
Config argument:    C:\Work\Project A\settings.json
~~~

Ba đường dẫn này giải quyết **ba nhu cầu riêng**.

Nếu ứng dụng nhận `--config`, ưu tiên truyền **absolute config path** thay vì phụ thuộc vào relative path:

~~~powershell
Start-Process -FilePath 'C:\Tools\My App\app.exe' -ArgumentList @('--config', '"C:\Work\Project A\settings.json"') -WorkingDirectory 'C:\Work\Project A'
~~~

Nhưng cần hiểu `Start-Process -ArgumentList` thường **nối mảng thành một command-line string**, không bảo đảm mỗi phần tử array trở thành một argv theo cách người đọc trực giác đoán. Ví dụ chuỗi đã quote minh họa nhu cầu kiểm tra quoting; với dữ liệu không tin cậy hoặc parser phức tạp, dùng API argv có hợp đồng rõ, kiểm thử app đích, hoặc truyền cấu hình qua file/IPC.

## 21. `Start-Process -ArgumentList` và bẫy quoting

Windows API có thể chuyển một command-line string tới process; sau đó **runtime của chương trình đích** diễn giải chuỗi đó thành arguments theo quy tắc của nó. Không có một phép tách argv áp dụng hoàn toàn giống nhau cho mọi executable Windows.

Ví dụ tên file có khoảng trắng:

~~~text
C:\Data\Project A\report.csv
~~~

Nếu bị truyền thành hai argument `C:\Data\Project` và `A\report.csv`, chương trình có thể báo “file not found”.

### Cách giảm rủi ro

1. Gọi native CLI trực tiếp bằng PowerShell `&` khi phù hợp.
2. Giữ file path như **một biến string**, không tự tách theo dấu cách.
3. Không ghép shell command string từ input chưa kiểm chứng.
4. Nếu dùng `Start-Process -ArgumentList`, kiểm tra **đúng cách chương trình đích parse argv**, nhất là quote/backslash.
5. Nếu cần kiểm soát từng đối số nghiêm ngặt, xem API `ProcessStartInfo.ArgumentList` trên runtime .NET hỗ trợ; Windows PowerShell 5.1/.NET Framework không mặc định có API giống .NET hiện đại.
6. Dùng test executable chỉ in arguments trong sandbox để xác nhận, không đoán.

### Hai cấp parser nếu lồng `cmd.exe /c`

~~~text
PowerShell parse → cmd.exe parse → executable parse
~~~

Càng nhiều interpreter, càng dễ có **double-expansion, quote mismatch hoặc command injection**. Với automation, gọi executable trực tiếp khi có thể thay vì bọc thêm `cmd.exe /c` mà không cần.

## 22. `cmd.exe start`: chuỗi quoted đầu tiên có thể là tiêu đề cửa sổ

Trong Command Prompt:

~~~bat
start "" "C:\Program Files\My App\app.exe"
~~~

Sau `start`, đối số quoted đầu tiên có thể được hiểu là **window title**. Vì thế chuỗi rỗng `""` đóng vai trò placeholder tiêu đề, còn chuỗi thứ hai là đường dẫn app.

Dạng dễ gây nhầm:

~~~bat
rem Cẩn thận: quoted argument đầu có thể được xem như title.
rem start "C:\Program Files\My App\app.exe"
~~~

Câu lệnh đó có thể không chạy đúng app bạn muốn.

### `start` khác trực tiếp chạy exe

- `start` là built-in của `cmd.exe`, không phải một executable độc lập cần gọi như mọi CLI.
- Nó có thể yêu cầu mở file theo association hoặc tạo cửa sổ mới.
- Nó có tùy chọn như `/wait` với ngữ nghĩa tùy loại lệnh và môi trường.
- Đường dẫn, title, quote và working directory có quy tắc riêng.

Trong PowerShell, `start` thường là **alias của `Start-Process`**, không phải cú pháp `cmd.exe start`:

~~~powershell
Get-Alias start
~~~

**Đừng copy `start "" "C:\...exe"` từ CMD sang PowerShell** rồi kỳ vọng hai trình thông dịch hiểu giống nhau.

## 23. `Start-Process -Wait -PassThru` và exit code

Với **một executable console thông thường**:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

$process = Start-Process -FilePath $exe -Wait -PassThru
Write-Output "PID=$($process.Id) ExitCode=$($process.ExitCode)"
~~~

Ví dụ chỉ chạy trên Windows có `whoami.exe`.

`-PassThru` trả process object, có `Id` và `ExitCode` khi process đã kết thúc. `-Wait` yêu cầu chờ theo cơ chế cmdlet.

### Với GUI, “chờ” có những ngoại lệ thực tế

- Một ứng dụng GUI có thể **reuse một instance đang chạy** và chỉ gửi yêu cầu mở tài liệu.
- Một executable launcher nhỏ có thể start một process khác rồi tự thoát.
- Một app có thể được broker tạo ở một process/session khác.
- Một số GUI app không có exit code nghiệp vụ hữu ích ngay cả khi process cuối cùng đóng.
- Hành vi chờ descendant processes có thể khác theo API/cmdlet/OS.

Do đó **đừng coi launcher process thoát 0 là bằng chứng tài liệu đã lưu, import đã xong hoặc GUI workflow thành công**. Nếu cần automation xác minh, dùng API/CLI chuyên dụng của ứng dụng hoặc log/kết quả nghiệp vụ.

## 24. Phân biệt GUI app và console app qua standard handles

Nhiều CLI chạy trong console có stdin/stdout/stderr kết nối được với terminal hoặc pipes:

~~~text
Parent PowerShell
    │ stdin/stdout/stderr
    ▼
CLI executable
    ├── stdout: data
    └── stderr: diagnostics
~~~

Trong khi đó một GUI app thường giao tiếp bằng **cửa sổ, message loop, IPC và GUI controls**. Nó có thể không ghi ra stdout/stderr, hoặc vẫn có thể dùng chúng nếu được lập trình tương ứng.

### Đừng gán quy tắc tuyệt đối

- Một executable GUI có thể ghi log ra file, ETW hoặc stderr khi được cấu hình.
- Một console app có thể tạo cửa sổ GUI.
- Một GUI app có thể không có console nhưng vẫn xử lý CLI flags.
- Một chương trình mở qua file association có thể bàn giao request cho instance khác.

**Mục tiêu chẩn đoán:** biết output thực sự nằm ở **đâu**. Nếu app không phát dữ liệu ra stdout, redirection sẽ không biến các thông báo GUI thành text log.

## 25. Redirect stdout/stderr: chỉ thu những gì ứng dụng thực sự ghi

Ví dụ một Windows CLI:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source
$logPath = Join-Path $env:TEMP 'whoami-diagnostic.txt'

$process = Start-Process -FilePath $exe -RedirectStandardOutput $logPath -Wait -PassThru

$content = Get-Content -LiteralPath $logPath -Raw
Write-Output "ExitCode=$($process.ExitCode)"
Write-Output $content
~~~

Chỉ chạy trong thư mục test do bạn quản lý; file `whoami-diagnostic.txt` có thể bị tạo/ghi đè, và output chứa thông tin tài khoản. Không upload log ra nơi công khai.

### Phân biệt những trường hợp

| Hiện tượng | Giải thích có thể |
| --- | --- |
| File stdout có text | App thực sự ghi stdout |
| Stdout rỗng, GUI có popup | App có thể không ghi stdout |
| Exit code 0, GUI không làm gì | Launcher/instance broker, xử lý nghiệp vụ khác |
| Stderr rỗng, app gặp lỗi | App ghi lỗi ra event log/UI/file khác |
| Log có ký tự lạ | Encoding/console code page hoặc output binary |
| Redirect không hoạt động cùng một số startup options | Không tương thích phương thức launch/redirection |

Khi stdout/stderr là byte stream, encoding cũng cần được chỉ định/kiểm tra theo app và PowerShell version. Không tự kết luận dữ liệu hỏng nếu chỉ là decode sai.

## 26. `Start-Process -Environment` và giới hạn tương thích

Trên **PowerShell 7.4+**, `Start-Process` có tham số `-Environment` cho phép chỉ định các biến môi trường của **process được tạo** mà không cần thay toàn bộ environment của PowerShell caller.

Kiểm tra trước:

~~~powershell
$command = Get-Command Start-Process
$command.Parameters.ContainsKey('Environment')
~~~

Nếu trả `True` và app đích phù hợp:

~~~powershell
$exe = (Get-Command 'notepad.exe' -CommandType Application -ErrorAction Stop).Source

Start-Process -FilePath $exe -Environment @{
    APP_DIAGNOSTIC = 'enabled'
}
~~~

Ví dụ mở GUI chỉ nên chạy khi có desktop và bạn thật sự muốn mở Notepad. Nó cho thấy **cách yêu cầu một environment value cho child**; không phải công cụ quan sát biến trong Notepad, và ứng dụng có thể reuse process đang chạy.

### Không coi `-Environment` là “môi trường sạch hoàn toàn”

Tham số áp dụng quy tắc của Start-Process về kết hợp/ghi đè biến; những tên đặc biệt như `PATH` có thể được xử lý có điều kiện theo implementation. Nó **không tự tạo một sandbox** hoặc cách ly hoàn toàn user/Machine environment.

Nếu không có `-Environment` ở PowerShell 5.1, đừng cố thêm tùy chọn không tồn tại; dùng một phương pháp tương thích khác như `ProcessStartInfo` hoặc wrapper với môi trường được thiết lập riêng.

## 27. `-UseNewEnvironment` không phải tương đương với `env -i` của Bash

PowerShell `Start-Process` có tham số `-UseNewEnvironment` trên Windows theo những phiên bản hỗ trợ. Nó không chỉ đơn thuần “xóa mọi biến”.

Trong môi trường Windows, tham số này có thể xây environment theo **những biến mặc định ở phạm vi Machine**, không giữ toàn bộ User environment như process caller; tài liệu PowerShell còn cảnh báo những giá trị như `USERNAME` có thể trở thành `SYSTEM` theo cơ chế đó.

**Không dùng `-UseNewEnvironment` để “sửa GUI không nhận PATH” một cách mù quáng.** Điều này có thể khiến chương trình mất những biến quan trọng từ user profile, proxy, SDK, home directory hoặc authentication context.

### So sánh đúng

| Công cụ | Điều kiểm soát |
| --- | --- |
| Bash `env -i` | Tạo environment rỗng theo utility, sau đó thêm biến được khai báo |
| PowerShell `-NoProfile` | Không chạy profile scripts của PowerShell |
| `Start-Process -Environment` | Chỉ định một số biến khi tạo child theo cmdlet |
| `Start-Process -UseNewEnvironment` | Chọn môi trường khởi tạo riêng theo hành vi Windows/cmdlet |
| `ProcessStartInfo` | Kiểm soát các trường tạo process với API .NET |
| Container/VM | Tách runtime/filesystem/process theo mức cấu hình, không mặc nhiên bảo mật tuyệt đối |

Cần hỏi **muốn cô lập startup script, biến environment, user account hay toàn bộ OS runtime?** Chúng là các lớp khác nhau.

## 28. `ProcessStartInfo`: khởi chạy process với environment chỉ định

Khi cần tùy biến tạo process ở mức .NET, `System.Diagnostics.ProcessStartInfo` là lựa chọn thường dùng. Trên Windows, ví dụ sau dùng một executable console (`whoami.exe`) và lấy **stdout**:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

$info = [System.Diagnostics.ProcessStartInfo]::new()
$info.FileName = $exe
$info.UseShellExecute = $false
$info.RedirectStandardOutput = $true
$info.RedirectStandardError = $true
$info.CreateNoWindow = $true
$info.WorkingDirectory = (Get-Location).Path

# Trong .NET Framework/Windows PowerShell, EnvironmentVariables khả dụng.
$info.EnvironmentVariables['APP_DIAGNOSTIC'] = 'isolated-check'

$process = [System.Diagnostics.Process]::Start($info)

try {
    $stdout = $process.StandardOutput.ReadToEnd()
    $stderr = $process.StandardError.ReadToEnd()
    $process.WaitForExit()

    [pscustomobject]@{
        Id = $process.Id
        ExitCode = $process.ExitCode
        StdOut = $stdout.TrimEnd()
        StdErr = $stderr.TrimEnd()
    }
}
finally {
    $process.Dispose()
}
~~~

### Phân tích

1. `UseShellExecute = $false`: tạo process theo đường phù hợp redirection/custom environment.
2. `FileName`: executable đã được xác định, không dựa vào file association.
3. `WorkingDirectory`: current directory của process con.
4. `EnvironmentVariables`: chỉ định/ghi đè giá trị cho process con mà không sửa environment của caller.
5. `RedirectStandardOutput/Error`: thu các luồng mà ứng dụng thực sự ghi.
6. `WaitForExit` và `ExitCode`: quan sát kết quả process theo API.
7. `Dispose`: dọn handle của caller, **không** phải “kill process”.

**Giới hạn của ví dụ:** `ReadToEnd` từng stream theo thứ tự có thể **deadlock** nếu chương trình ghi lượng dữ liệu lớn vào stream còn lại làm đầy pipe. Đối với ứng dụng sản xuất, đọc hai stream **đồng thời/asynchronously**, dùng timeout và kiểm soát kích thước output. `whoami.exe` phát output nhỏ nên ví dụ thường đủ để minh họa API.

### `UseShellExecute = $true` có gì khác?

Khi dùng cơ chế shell execution, Windows có thể mở file association/verb khác, nhưng khả năng redirect stdout hoặc chỉ định environment custom theo `ProcessStartInfo` bị hạn chế. Không có một cách gọi API duy nhất vừa tận dụng mọi tiện ích ShellExecute vừa bảo đảm kiểm soát mọi tham số của CreateProcess.

## 29. GUI process có thể tồn tại ngoài cửa sổ nhìn thấy

Một user double-click vào file hoặc mở app, nhưng công việc có thể xảy ra trong:

- Process GUI đã chạy từ trước (single-instance).
- Background helper hoặc broker.
- Process mới chạy rồi tự đóng sau khi chuyển request.
- Process không có cửa sổ hiện ra ngay.
- Dịch vụ hậu trường giao tiếp với GUI.
- UWP/packaged app có lifecycle do Windows quản lý.

Do đó **không lấy số lượng cửa sổ làm số lượng process** hoặc ngược lại. Một process có thể có nhiều cửa sổ, không có cửa sổ, hoặc nhiều process có thể phối hợp để cung cấp một app.

### Kiểm tra đúng đối tượng

~~~powershell
Get-Process | Where-Object {
    $_.ProcessName -like '*notepad*'
} | Select-Object Id, ProcessName, StartTime
~~~

Đây là thao tác đọc quan sát; dữ liệu có thể thiếu thuộc tính do permission hoặc process kết thúc giữa lúc truy vấn.

**Không dùng `Stop-Process -Name notepad` để “cleanup” một bài test** nếu người dùng có những phiên Notepad khác. Muốn dừng thử, chỉ quản lý đúng process object/PID được tạo và biết rằng single-instance/broker có thể làm mờ ownership.

## 30. UAC elevation thay đổi quyền và có thể thay đổi cả đường khởi chạy

Khi một ứng dụng được chạy qua **Run as administrator**, Windows có thể tạo process với **elevated token**, qua một luồng launch/elevation khác với lệnh thường.

### Những thứ có thể khác

- **Integrity level** và các quyền có hiệu lực.
- Working directory.
- Khả năng truy cập file/registry/network share.
- Account context nếu hộp thoại elevation yêu cầu credential của **người dùng khác**.
- Environment block mà process nhận.
- Khả năng giao tiếp/drag-drop/IPC với process không elevated.

**Không mặc định “elevated app vẫn có đúng environment của terminal đã gọi”** trong mọi trường hợp. Tùy cơ chế UAC, app có thể nhận các biến hoặc bối cảnh khác; nếu được cấp credential một user khác, `USERPROFILE` và những cấu hình user cũng có thể khác.

### Ví dụ PowerShell về yêu cầu elevation

~~~powershell
# Chỉ minh họa cú pháp, không chạy khi chưa có lý do và quyền:
# Start-Process -FilePath 'C:\Tools\My App\app.exe' -Verb RunAs
~~~

Không sử dụng quyền admin chỉ để “thử xem lỗi PATH có biến mất không”. Kết quả thành công khi elevated có thể đến từ **permission khác**, executable khác hoặc config khác, chứ không chứng minh app cần admin.

### Một sai lầm phổ biến

Lỗi “access denied” trong một app GUI có thể do:

- NTFS ACL.
- Account không có quyền.
- File đang bị lock.
- Windows Defender/application control policy.
- Elevation boundary.
- Working directory sai.
- App cố ghi vào Program Files thay vì vùng dữ liệu user.

**Bật admin không phải cách sửa mặc định**; xác định đúng tài nguyên và quyền cần thiết theo nguyên tắc least privilege.

## 31. Explorer và phiên đăng nhập user không giống Service Control Manager

Một Windows service thường do **Service Control Manager (SCM)** khởi chạy theo tài khoản và cấu hình dịch vụ. Nó không phải app GUI người dùng mở từ Explorer.

Một service có thể chạy dưới:

- LocalSystem.
- NetworkService/LocalService.
- Một dedicated service account.
- Một user account được cấu hình cho dịch vụ.

### Environment và profile của service

Service có thể có:

- Environment không giống user interactive session.
- `PATH` và `TEMP` khác.
- Working directory khác (nhiều ứng dụng thấy đường dẫn system directory nếu không đặt).
- Quyền filesystem/network khác.
- Không có interactive desktop như terminal của người dùng.

Không suy luận rằng thay `PATH` của tài khoản đang đăng nhập sẽ ảnh hưởng ngay tới service đang chạy. **Service đang hoạt động có environment của riêng nó**, và cách tạo block mới phụ thuộc service host, account, phiên và cấu hình.

### Session 0 isolation

Các service hiện đại thường chạy trong **Session 0**, không tương tác trực tiếp với desktop người dùng đang đăng nhập theo cách một GUI app thông thường. Một service cố mở hộp thoại để hỏi người dùng có thể khiến công việc treo hoặc không hiển thị.

**Thiết kế đúng:** service dùng log, event, IPC hoặc giao diện quản trị riêng; không dựa vào một window cần người dùng bấm OK trong session tương tác.

## 32. Task Scheduler tạo process không theo môi trường PowerShell bạn đang mở

Windows Task Scheduler có thể chạy task:

- Khi user đăng nhập hoặc không đăng nhập tùy cấu hình.
- Dưới một account/token cụ thể.
- Với tùy chọn highest privileges.
- Theo lịch hoặc trigger.
- Với **Start in (optional)** trong action.
- Với policy về phiên và desktop không tương tác.

Vì vậy một script chạy tốt trong PowerShell interactive nhưng lỗi trong scheduled task có thể do **working directory, môi trường, account, network drive hoặc UI**.

### Các thông tin cần xác định

| Thành phần task | Câu hỏi |
| --- | --- |
| Program/script | Có chỉ absolute executable/script path không? |
| Arguments | Có quote đúng để giữ tên file chứa dấu cách không? |
| Start in | Có đặt working directory đúng không? |
| Run as user | Tài khoản nào và có profile/credential phù hợp không? |
| Run whether user logged on or not | Task có desktop tương tác không? |
| Run with highest privileges | Có thay token/quyền và bối cảnh không? |
| Trigger | Chạy khi startup, logon hay theo lịch? |
| Output | Log/stdout/stderr được ghi ở đâu? |
| Result | Có status và exit code có thể xác minh không? |

### Không phụ thuộc mapped drives

Các ổ gắn bằng ký tự `Z:`/`X:` có thể tồn tại trong một user interactive session nhưng không có trong scheduled task/service session. Nếu cần tài nguyên mạng, dùng **UNC path** và quyền truy cập được cấu hình đúng:

~~~text
\\fileserver\share\reports\input.csv
~~~

Nhưng UNC path cũng cần network availability và credential; không phải giải pháp mặc định cho mọi host.

### Không hỏi input tương tác trong scheduled task

Một tác vụ `Read-Host` chờ người dùng, một GUI file picker hoặc hộp thoại UAC có thể gây treo/không hiển thị khi task không có desktop. Automation phải nhận input qua parameter, file config hoặc secret store thích hợp.

## 33. IDE launcher và môi trường được “đóng băng” theo process mẹ

Một IDE như VS Code, IntelliJ hoặc một công cụ GUI có thể được mở:

1. Từ Start menu hoặc shortcut.
2. Từ một PowerShell có `PATH` đã chỉnh.
3. Từ terminal trong WSL.
4. Từ một launcher/broker hoặc process IDE đã chạy từ trước.

Các cách đó có thể tạo **những bối cảnh khác nhau**.

### Một ví dụ với PATH

~~~powershell
$env:PATH = 'C:\Tools\Lab;' + $env:PATH
~~~

Nếu từ **chính PowerShell này** tạo một process IDE mới, IDE có thể nhận PATH đã thêm.

Nhưng khi IDE đã chạy và lệnh chỉ gửi yêu cầu mở workspace vào **instance hiện tại**, IDE đó có thể **giữ PATH cũ**. Việc gọi lại app không bảo đảm có process IDE mới.

### Integrated terminal không tự tương đương terminal login

Một terminal được mở **bên trong IDE** có thể được tạo từ environment của IDE, sau đó được shell profile sửa thêm. Vì vậy:

~~~text
Explorer → IDE cũ → integrated terminal mới → script
~~~

có thể khác:

~~~text
PowerShell mới → script
~~~

Dù cùng user và cùng executable shell. Xác định **IDE instance đang sống lâu** và cơ chế terminal integration trước khi thay system PATH.

### Cách kiểm tra

- So `$env:PATH` và `Get-Command mytool -All` trong hai terminal.
- So PowerShell version/shell executable và cwd.
- Thử mở **một IDE process mới** qua đường đã kiểm soát, khi policy cho phép.
- Kiểm tra IDE có setting để chỉ định environment/interpreter của terminal/debugger không.
- Không dựa vào một lựa chọn menu “Reload Window” như bằng chứng environment process host đã được xây lại hoàn toàn.

## 34. Trình khởi chạy ứng dụng có thể tự sửa environment của child

Không phải mọi app nhận nguyên trạng environment của launcher. Một chương trình khởi chạy có thể chủ động:

- Đặt `JAVA_HOME` cho worker child.
- Chèn virtualenv/SDK path lên đầu `PATH`.
- Loại bỏ secret khỏi environment.
- Thiết lập `LANG`, `TMPDIR` hoặc thư mục làm việc.
- Tạo process qua service/broker có identity khác.
- Dùng custom environment block của Windows API.
- Chạy qua một wrapper hoặc installer bootstrapper.

Do đó hướng phân tích phù hợp không phải chỉ hỏi “ai là parent PID?”, mà còn:

**Launcher tạo process bằng API nào, có custom environment không, các biến nào được override, và app tự cấu hình gì sau khi khởi động?**

### Quy tắc xác nhận

Để chứng minh environment mà chương trình nhận, tốt nhất **instrument chính chương trình hoặc một helper test do bạn kiểm soát** để ghi tên biến được phép, PID, cwd và status.

Không đọc memory của GUI process khác, không dump mọi environment/secret bằng công cụ không được phép và không suy đoán từ output `echo %PATH%` của một shell không liên quan.

## 35. Profile scripts của PowerShell không tự chạy cho GUI app

Trong PowerShell, người dùng có thể cấu hình `$PROFILE` để sửa PATH:

~~~powershell
$env:PATH = 'C:\MyTools;' + $env:PATH
~~~

Khi một PowerShell process đọc profile, environment **trong process đó** thay đổi. Một GUI app được mở từ **Start menu** không tự chạy PowerShell profile chỉ vì cùng user.

### Khi nào GUI có thể nhận thay đổi này?

Nếu PowerShell đã sửa `$env:PATH`, rồi chính PowerShell đó khởi chạy GUI process phù hợp:

~~~powershell
# Ví dụ chỉ có ý nghĩa khi ứng dụng tồn tại:
# Start-Process -FilePath 'C:\Tools\My App\app.exe'
~~~

GUI child có thể kế thừa PATH mà PowerShell đã sửa theo cơ chế launcher. Nhưng nếu app được mở qua cơ chế broker/instance reuse, phải quan sát thực tế.

### Sửa profile khác sửa User/Machine PATH

| Hành động | Tác động trực tiếp |
| --- | --- |
| Chỉnh `$env:PATH` trong PowerShell | PowerShell hiện tại và những child phù hợp được tạo sau |
| Chỉnh `$PROFILE` | Những PowerShell process **đọc profile đó trong tương lai** |
| Chỉnh User PATH bền vững | Những environment block user được xây mới theo policy |
| Chỉnh Machine PATH bền vững | Các environment block mới theo policy/hệ thống; cần quản lý cẩn thận |
| Khởi động lại GUI app | Có thể nhận môi trường mới từ launcher, phụ thuộc cơ chế thực tế |
| Đóng một terminal tab | Không tự sửa môi trường của GUI process khác |

**Không sửa `$PROFILE` nhằm “thiết lập PATH cho mọi GUI Windows”.** Đó là hai lớp startup khác nhau.

## 36. WSL, Bash và Windows environment không có một PATH duy nhất

Một mô hình phổ biến:

~~~text
Windows Terminal trên Windows
    ├── PowerShell (Windows process, Windows PATH)
    └── WSL Bash (Linux process, Linux PATH)
          └── Linux executable
~~~

WSL có cơ chế tương tác giữa Windows và Linux; việc thêm các đường dẫn Windows vào Linux PATH hoặc gọi `.exe` từ WSL tùy phiên bản/cấu hình. Tuy nhiên:

- `C:\Tools\app.exe` là Windows path; Linux Bash dùng những đường dẫn như `/mnt/c/Tools/app.exe` khi mapping phù hợp.
- Windows PATH thường dùng `;`; Linux PATH dùng `:`.
- PowerShell trên Windows xử lý `$env:PATH`; Bash trong WSL dùng `$PATH`.
- Linux process và Windows process là hai môi trường chạy khác nhau, không phải mọi biến được truyền hai chiều.
- WSL có các cơ chế như `WSLENV` trong những trường hợp liên thông, nhưng không nên xem nó là đồng bộ environment tức thời giữa mọi process.

### Không dùng kết quả `which git` của WSL để kết luận Windows GUI tìm thấy Git

WSL có thể dùng `/usr/bin/git`, trong khi Windows PowerShell dùng `C:\Program Files\Git\cmd\git.exe` hoặc một bản khác. Cùng tên `git` không có nghĩa cùng executable, version, config hoặc credentials.

### Cẩn thận khi gọi Windows GUI từ WSL

Cách launch và chuyển đổi arguments/path từ Bash/WSL sang Windows process phụ thuộc interop. Không truyền Windows path chưa quote hoặc nhầm slash/escaping rồi quy lỗi cho PATH. Nên dùng absolute path và cơ chế chuyển đường dẫn được hỗ trợ khi cần.

## 37. Mã thoát của launcher khác trạng thái nghiệp vụ của GUI

Một trong những lỗi mô hình hóa phổ biến:

~~~text
Launcher process:
  đã gửi yêu cầu mở file thành công
  → exit code 0

GUI app:
  vẫn đang import file
  hoặc hiển thị dialog lỗi
  hoặc đã chuyển request tới instance khác
~~~

**Exit code 0 của launcher không chứng minh công việc trong GUI đã hoàn thành.**

### Những tín hiệu cần xác định

| Nguồn | Có thể cho biết |
| --- | --- |
| Process ExitCode | Trạng thái kết thúc **process được theo dõi** |
| Standard output/error | Thông tin do chính process ghi ra |
| Application log | Chẩn đoán/transaction event của app |
| Windows Event Log | Sự kiện OS/app nếu đã ghi |
| File kết quả | Output đã tồn tại và có thể validate |
| IPC/API result | Kết quả nghiệp vụ từ app/service |
| GUI window/dialog | Trạng thái hiển thị, không tự thành API ổn định |

Đối với automation lặp lại, ưu tiên **CLI/API có hợp đồng kết quả**. Nếu chỉ có GUI, cần công cụ tự động hóa giao diện được phép và hiểu rằng cửa sổ mở/đóng không phải phép đo đầy đủ của nghiệp vụ.

## 38. Environment, quoting và secrets: các ranh giới bảo mật

Các biến môi trường thường chứa thông tin cấu hình; đôi khi chúng cũng chứa credential. Nhưng environment **không phải secret vault**.

Rủi ro:

- Environment bị in vào diagnostic logs.
- Child process không đáng tin kế thừa token.
- App crash dump/telemetry ghi biến nhạy cảm.
- Process command line có password hiển thị trong process listings.
- Path chứa executable không tin cậy được chọn do lookup.
- Script dùng `Invoke-Expression` hoặc `cmd /c` ghép input không kiểm chứng.
- RunAs/elevation làm app có quyền vượt nhu cầu.

### Giảm rủi ro

1. Chỉ truyền **những biến cần thiết** cho child nếu policy cho phép.
2. Không xuất toàn bộ `Env:` hoặc registry values vào log công khai.
3. Dùng secret store/credential mechanism phù hợp thay vì embed password vào argument string.
4. Giữ executable path rõ, có nguồn gốc đáng tin.
5. Không thêm thư mục tạm/Downloads vào đầu PATH.
6. Phân biệt ShellExecute “mở file” với CreateProcess chạy executable.
7. Không tự động yêu cầu admin chỉ vì lỗi chẩn đoán.
8. Khi dùng custom environment, bảo đảm không làm mất biến runtime/certificate quan trọng của app đích.
9. Ghi rõ ownership trước khi stop/kill một GUI process.

### File association là một đường thực thi

Nhấp đúp file có thể mở ứng dụng xử lý nội dung không tin cậy. Nếu mục tiêu chỉ là kiểm tra tên/metadata file, dùng thao tác đọc an toàn thay vì kích hoạt GUI handler chưa được đánh giá.

## 39. Quy trình chẩn đoán theo ma trận launcher

Khi một app nhận environment khác nhau, giữ **cùng executable, cùng arguments, cùng input và account** trong khả năng kiểm soát, rồi thay **một launcher** mỗi lần.

~~~mermaid
flowchart TD
    A["Một ứng dụng GUI/CLI chạy khác nhau"] --> B["Xác định executable và cách mở"]
    B --> C["Ghi PID, cwd, account và biến cho phép"]
    C --> D{"Chạy từ PowerShell với path rõ?"}
    D --> E["So với CMD/Terminal/Explorer/shortcut"]
    E --> F{"Khác environment/cwd/quyền?"}
    F -->|Có| G["Cô lập launcher, PATH, Start in, token"]
    F -->|Không| H["Kiểm tra app config, instance reuse, broker, I/O"]
    G --> I["Chạy thử lại với một thay đổi"]
    H --> I
    I --> J["Xác nhận exit status/kết quả nghiệp vụ"]
    J --> K["Đề xuất sửa đúng phạm vi"]
~~~

### Bảng thử gợi ý

| Kịch bản | Launcher | Biến cần kiểm tra | Điểm khác có thể xảy ra |
| --- | --- | --- | --- |
| A | PowerShell đang mở từ trước | PATH, APP_STAGE, cwd | Profile/process-local state |
| B | PowerShell mới trong Windows Terminal | PATH, APP_STAGE, cwd | Terminal host state và shell profile |
| C | CMD mở mới | PATH, PATHEXT, cwd | CMD lookup, profile không chạy |
| D | GUI shortcut trên Desktop | PATH, cwd, token | Start in/association/Shell launch |
| E | Start menu | PATH, token | Broker/instance reuse |
| F | Task Scheduler chạy thử | PATH, cwd, account | No interactive desktop/Start in |
| G | Windows service (nếu có quyền khảo sát) | PATH, temp, service account | Session 0/SCM/permission |
| H | WSL Bash | Linux PATH/WSLENV | Khác OS runtime/interpreter |

Không cần chạy tất cả kịch bản khi không liên quan. Quan trọng là xác định **khác biệt nhỏ nhất giải thích lỗi**.

## 40. Các phép đọc an toàn để chẩn đoán một launcher

Một số giá trị đọc trong PowerShell:

~~~powershell
[pscustomobject]@{
    Pid = $PID
    Edition = $PSVersionTable.PSEdition
    ShellVersion = $PSVersionTable.PSVersion.ToString()
    WorkingDirectory = (Get-Location).Path
    UserProfile = $env:USERPROFILE
    ComSpec = $env:ComSpec
    Temp = $env:TEMP
    PathEntryCount = @($env:PATH -split [IO.Path]::PathSeparator).Count
}
~~~

### Kiểm tra một executable duy nhất

~~~powershell
Get-Command 'git.exe' -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
~~~

### Kiểm tra User/Machine value ở chế độ đọc

~~~powershell
[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Process
)

[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::User
)

[Environment]::GetEnvironmentVariable(
    'APP_STAGE',
    [EnvironmentVariableTarget]::Machine
)
~~~

Hành vi của các target persistent có khác biệt trên Unix/PowerShell đa nền tảng; bảng trên áp dụng cho **Windows**.

**Không in nguyên secret-bearing values** trong một báo cáo được chia sẻ. Nếu đang điều tra PATH, có thể báo số mục, các path chứa executable mục tiêu và các path bất thường đã được phép công khai, thay vì dump toàn bộ môi trường.

## 41. Dựng một mẫu launcher CLI có trạng thái kiểm chứng

Khi mục tiêu là gọi một CLI có đường dẫn rõ ràng và lấy status:

~~~powershell
$exe = (Get-Command 'whoami.exe' -CommandType Application -ErrorAction Stop).Source

& $exe
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "whoami.exe failed with exit code $rc"
}
~~~

### Khi cần custom environment riêng mà không sửa caller

Ở PowerShell 7.4+ có thể xét `Start-Process -Environment` theo ràng buộc phiên thực tế. Với control chi tiết, dùng `ProcessStartInfo` như mục 28.

### Khi cần GUI

Không lấy từ `Start-Process` một lời cam kết rằng app đã xử lý xong dữ liệu. Dùng CLI/API của app nếu có; nếu không, tạo một cơ chế quan sát nghiệp vụ được phép ngoài GUI.

**Điểm quan trọng:** Luồng chạy GUI, luồng chạy CLI và phương pháp cấu hình environment nên được quyết định bởi hợp đồng ứng dụng, không phải chỉ bởi sự thuận tiện của syntax PowerShell.

## 42. Ca thực hành: GUI không tìm thấy công cụ nhưng PowerShell chạy được

### Bối cảnh

Một ứng dụng GUI cần gọi `git.exe` để xử lý repository. Khi mở bằng biểu tượng Start menu, GUI báo:

~~~text
Git executable not found
~~~

Nhưng trong PowerShell đang mở:

~~~powershell
Get-Command git.exe -CommandType Application
~~~

trả một executable hợp lệ.

**Không nên vội sửa PATH toàn máy.** Có ít nhất năm giả thuyết:

1. PowerShell đang dùng PATH được profile hoặc venv/SDK sửa, GUI Start menu không có.
2. GUI là instance cũ được mở trước khi PATH thay đổi.
3. GUI tìm trong một thư mục khác vì working directory/relative config.
4. GUI có cấu hình Git executable riêng, không dùng PATH.
5. GUI được tạo qua launcher/broker hoặc elevated account khác.

### Bước 1 — Xác định điều đã được chứng minh

Kết quả `Get-Command` chỉ cho biết **PowerShell hiện tại** tìm được executable theo cách lookup của PowerShell. Nó **chưa chứng minh** GUI đang có cùng PATH.

Ghi nhận:

~~~powershell
$git = Get-Command git.exe -CommandType Application -ErrorAction Stop

[pscustomobject]@{
    ShellPid = $PID
    GitPath = $git.Source
    GitVersion = (& $git.Source --version)
    CurrentDirectory = (Get-Location).Path
}
~~~

Không log toàn bộ environment khi chỉ cần biết một executable cụ thể.

### Bước 2 — Kiểm tra GUI có cho chọn absolute path không

Nếu app có setting **Git executable path**, nhập đường dẫn được xác minh ở bước 1 theo giao diện cấu hình chính thức.

Khi GUI hoạt động với absolute path nhưng không hoạt động với tên `git`, đó là bằng chứng lỗi liên quan **command discovery/environment/config**; chưa đủ để chỉ định chắc nơi sai trong PATH.

### Bước 3 — Tạo thử app qua một launcher đã kiểm soát

Nếu app hỗ trợ mở instance mới và không có rủi ro ghi dữ liệu:

~~~powershell
# Chỉ minh họa cú pháp; phải thay bằng executable đáng tin, có thật.
# Start-Process -FilePath 'C:\Tools\GUI\app.exe' -WorkingDirectory 'C:\Work\Project'
~~~

Sau đó so với app mở từ Start menu.

Cần biết ứng dụng có dùng **single-instance** không: nếu chỉ chuyển request đến app cũ, kết quả thử không đại diện cho environment của một process mới.

### Bước 4 — So PATH nhưng không chỉnh registry

- Trong PowerShell hiện tại: xác định thư mục chứa `git.exe` có nằm trong PATH hay không.
- Trong GUI: dùng diagnostic feature của app hoặc helper test được phép nếu app hỗ trợ.
- Trong PowerShell mới từ Start menu: so kết quả với terminal cũ.
- Kiểm tra profile PowerShell có thêm PATH hay không.
- Kiểm tra launcher/shortcut của GUI có làm thay working directory hoặc gọi app dưới account khác không.

### Bước 5 — Sửa đúng lớp

| Phát hiện | Hướng xử lý phù hợp |
| --- | --- |
| GUI hỗ trợ absolute executable path | Cấu hình Git path tường minh, tránh phụ thuộc PATH |
| PATH chỉ được thêm trong PowerShell profile | Không mặc định profile ảnh hưởng GUI; chọn cơ chế cấu hình được app hỗ trợ |
| App là instance cũ | Đóng/mở đúng instance khi an toàn; xác minh có thực sự tạo process mới |
| Task Scheduler chạy bằng service account | Cấu hình môi trường và quyền theo tài khoản task |
| Sai working directory | Đặt `-WorkingDirectory`/Start in hoặc absolute config paths |
| Executable không đáng tin đứng đầu PATH | Xác minh và khắc phục đường lookup theo chính sách bảo mật |
| GUI có config riêng | Sửa đúng config của GUI, không thay system PATH |

### Tiêu chí hoàn thành chẩn đoán

- Biết **app process nào** thực hiện việc gọi Git.
- Biết executable Git nào được tìm bằng launcher ban đầu và launcher thử.
- Tái hiện thành công/thất bại với cùng input.
- Sửa được ở **phạm vi nhỏ nhất**.
- Có cách kiểm chứng sau sửa, không chỉ “cửa sổ đã mở”.

## 43. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| GUI không thấy tool, PowerShell thấy | PATH/profile của PowerShell không truyền qua Start menu | So launcher và environment của process thật |
| GUI cũ không nhận User PATH mới | Environment process không tự refresh | Tạo process mới có kiểm soát, xem launcher |
| Terminal tab mới vẫn PATH cũ | Terminal host chạy từ trước | Xác minh parent/host và shell profile |
| `setx` báo thành công nhưng cmd hiện tại vẫn giá trị cũ | Persistent update không sửa process hiện tại | Dùng `set`/`$env:VAR` để test process-local |
| Lệnh mở được bằng Win+R nhưng `Get-Command` không thấy | Shell App Paths/association/alias | Phân biệt ShellExecute và CLI lookup |
| `where git` trong PowerShell không như dự kiến | `where` là alias `Where-Object` | Gọi `where.exe git` |
| `python` mở Store/installer | App Execution Alias hoặc mapping khác | `Get-Command -All`, `where.exe`, interpreter path |
| CMD chạy `mytool` nhưng PowerShell gọi function | Command resolution khác interpreter | `Get-Command -All` và `where.exe` |
| Executable path có dấu cách gây lỗi | Quoting/argv sai | `& $exe $arg` hoặc kiểm tra `Start-Process -ArgumentList` |
| `cmd start "C:\App\app.exe"` không mở app | Quoted first argument có thể là window title | Dùng `start "" "C:\App\app.exe"` |
| GUI không đọc `.\config.json` | Current directory không như mặc định | `-WorkingDirectory`, Start in, absolute path |
| Task Scheduler không thấy file | Start in/cwd/account khác | Kiểm tra action, path và quyền |
| Task không thấy mapped drive | Drive mapping theo interactive logon/session | UNC path và credential được phép |
| Service không nhìn thấy user PATH | Service environment/identity khác Explorer | Kiểm tra SCM account, config và restart policy |
| Service mở GUI nhưng không thấy | Session 0, không có desktop tương tác | Dùng service IPC/log thay GUI prompt |
| UAC elevated app thấy file khác | Token/account/profile khác | Xác định account, integrity và path |
| IDE không nhận PATH mới | IDE process giữ environment cũ hoặc đã reuse | Kiểm tra launcher/instance mới |
| GUI mở được nhưng stdout file rỗng | App không ghi stdout | Dùng app logs/API, không trông chờ TTY |
| `-Wait` kết thúc dù GUI còn thao tác | Launcher chuyển request đến instance khác | Dùng business completion API/log |
| `-UseNewEnvironment` làm mất biến user | Hành vi khởi tạo environment khác | Không dùng như `env -i`; khai báo biến cần |
| `-Environment` không được nhận | PowerShell version chưa hỗ trợ | Kiểm tra `Get-Command Start-Process` |
| `Start-Process` không redirect cùng `-Verb` | Cơ chế ShellExecute và redirection khác | Chọn launch API phù hợp, tách yêu cầu |
| Child không sửa được biến của parent | Environment không liên kết hai chiều | Truyền output/IPC có chủ đích |
| Process chết nhưng result nghiệp vụ chưa xong | Launcher/helper exit khác app workflow | Kiểm tra app result/status, không chỉ exit code |
| WSL có `git`, Windows GUI không | Linux và Windows PATH khác | Xác định executable path/runtime |
| Gọi GUI qua SSH/CI không hiện cửa sổ | Không có desktop/session phù hợp | Dùng CLI/headless app/scheduler thích hợp |
| In `Env:` lộ token | Diagnostic quá rộng | Chỉ log key được phép; che secret |
| `Start-Process` mở instance đã có | Single-instance activation/broker | Phân biệt process thật và yêu cầu mở tài liệu |
| PATH trỏ file không đúng version | Thứ tự directory/alias thay đổi | Resolve absolute executable và version |
| PID đã bị tái sử dụng khi cleanup | Theo dõi process bằng ID cũ | Giữ process handle và xác minh ownership |

### Quy tắc xử lý lỗi

**Đừng sửa toàn bộ Windows environment chỉ vì một lỗi của GUI.** Hãy xác định process thực thi, launcher, quyền, executable path và working directory trước; chẩn đoán bằng một thay đổi nhỏ có thể rollback và kiểm chứng được.

## 44. Bài tập có đáp án

### Bài 1 — Environment block là gì?

**Câu hỏi:** Khi PowerShell tạo một child process, child có nhìn thấy mọi thay đổi environment của parent trong tương lai không?

**Đáp án:** Không. Child nhận environment **ban đầu khi tạo process**, có thể theo mặc định từ parent hoặc do launcher cung cấp. Thay đổi của parent về sau không tự đẩy vào child đã tồn tại.

### Bài 2 — Process-local environment

**Yêu cầu:** Đặt `APP_STAGE=development` chỉ trong PowerShell process hiện tại.

**Đáp án:**

~~~powershell
$env:APP_STAGE = 'development'
~~~

Lệnh không tạo User/Machine persistent value và không thay environment của một GUI process khác đang chạy.

### Bài 3 — CMD khác PowerShell

**Yêu cầu:** Trong Command Prompt, đặt một biến cho session hiện tại.

**Đáp án:**

~~~bat
set "APP_STAGE=development"
echo %APP_STAGE%
~~~

`set` thuộc CMD; trong PowerShell dùng `$env:APP_STAGE`.

### Bài 4 — `setx` giải quyết điều gì?

**Câu hỏi:** `setx APP_STAGE development` có làm `%APP_STAGE%` trong cmd đang chạy đổi ngay không?

**Đáp án:** Không. `setx` nhằm ghi cấu hình persistent cho môi trường process mới theo cách Windows xây block về sau; nó không chỉnh trực tiếp environment của cmd đã chạy. Cẩn thận nếu dùng `setx PATH`.

### Bài 5 — User/Machine/Process khác nhau

**Đáp án:** Process scope là trạng thái đang có trong một process; User/Machine là những nguồn cấu hình bền vững mà Windows/launcher có thể dùng khi xây environment block mới. Không nên coi môi trường của process luôn phản ánh registry ngay tức thời.

### Bài 6 — PowerShell profile và Start menu

**Tình huống:** `$PROFILE` thêm `C:\SDK\bin` vào PATH. Tại sao app mở từ Start menu vẫn không thấy SDK?

**Đáp án:** Start menu không tự chạy PowerShell profile. Thay đổi PATH chỉ xảy ra trong các PowerShell process đã đọc profile và các child phù hợp; GUI launcher có thể nhận block khác.

### Bài 7 — Windows Terminal tab mới

**Câu hỏi:** Tab mới trong Windows Terminal có chắc nhận environment mới nhất từ registry không?

**Đáp án:** Không. Terminal host có thể đã chạy từ trước; shell process mới nhận môi trường theo launcher/host và profile. Kiểm tra từng lớp, không coi tab mới là logon session mới.

### Bài 8 — Quoting một executable path

**Yêu cầu:** Gọi một executable có đường dẫn chứa khoảng trắng từ PowerShell mà không dùng `Invoke-Expression`.

**Đáp án:**

~~~powershell
$exe = 'C:\Program Files\My Tool\tool.exe'
& $exe --help
~~~

Ví dụ chỉ chạy khi file thật tồn tại. `&` gọi giá trị biến như command, các tham số theo cú pháp PowerShell/native của phiên hiện tại.

### Bài 9 — Cần làm gì khi `where` không trả path?

**Đáp án:** Trong PowerShell, `where` thường là alias của `Where-Object`. Dùng:

~~~powershell
where.exe git
Get-Command git -All
~~~

Hai lệnh có cơ chế lookup khác nhau; không suy luận kết quả Win+R từ chúng.

### Bài 10 — `PATHEXT`

**Câu hỏi:** Vì sao tên `tool` trong CMD có thể chạy `tool.exe` hoặc `tool.cmd`?

**Đáp án:** Một phần do `PATHEXT` và cách CMD tìm executable/script. ShellExecute, PowerShell và CreateProcess có lookup rules khác; nếu yêu cầu chính xác, chỉ định executable/extension rõ.

### Bài 11 — App Paths

**Tình huống:** App mở được khi nhập tên ở Win+R nhưng không có trong `where.exe`.

**Đáp án:** Có thể shell dùng App Paths, association hoặc alias thay vì CLI PATH lookup. Kiểm tra cơ chế launcher trước khi chỉnh PATH.

### Bài 12 — App Execution Alias

**Câu hỏi:** `python.exe` trỏ vào WindowsApps có chắc là runtime Python bạn cài trong project không?

**Đáp án:** Không. Có thể là alias/launcher. Kiểm tra command resolution, version và interpreter path của project; dùng absolute path/virtual environment phù hợp.

### Bài 13 — Shortcut Start in

**Tình huống:** App đọc `.\config.json` từ thư mục lạ khi mở bằng shortcut.

**Đáp án:** `.\` là working directory của **process**, không mặc định là thư mục exe. Kiểm tra **Start in** trong shortcut, dùng `-WorkingDirectory` hoặc absolute config path.

### Bài 14 — CMD start và chuỗi quoted đầu tiên

**Yêu cầu:** Mở app có path chứa khoảng trắng bằng CMD `start`.

**Đáp án:**

~~~bat
start "" "C:\Program Files\My App\app.exe"
~~~

Chuỗi `""` là placeholder window title; đừng đưa thẳng một quoted executable path vào vị trí title.

### Bài 15 — `Start-Process -PassThru`

**Câu hỏi:** Nó trả loại đối tượng gì khi có process handle?

**Đáp án:** Process object, thường `System.Diagnostics.Process`. Muốn xem mã thoát, phải đợi process kết thúc theo hợp đồng API. Không dùng `Receive-Job` vì process object không phải PowerShell Job.

### Bài 16 — GUI không ghi stdout

**Tình huống:** `Start-Process -RedirectStandardOutput` tạo file rỗng, nhưng app GUI hiển thị một hộp thoại cảnh báo.

**Đáp án:** GUI có thể không ghi thông báo đó ra stdout. Cần ứng dụng cung cấp log/API/event hoặc cơ chế kiểm tra phù hợp; redirect không biến UI thành byte stream.

### Bài 17 — Launcher exit code 0

**Câu hỏi:** Nếu process launcher đóng với exit code 0, có chắc GUI đã import xong tệp chưa?

**Đáp án:** Không. Có thể launcher chỉ chuyển request tới instance khác; business completion phải được xác nhận bằng app log/API/file kết quả.

### Bài 18 — `Start-Process -Environment`

**Câu hỏi:** Khi nào có thể dùng tham số này và nó có tạo environment rỗng không?

**Đáp án:** Nó có trong những phiên PowerShell hiện đại (PowerShell 7.4+), cần kiểm tra `Get-Command Start-Process`. Nó chỉ định/ghi đè biến theo hợp đồng cmdlet, không mặc định tạo môi trường sạch hoàn toàn.

### Bài 19 — `-UseNewEnvironment`

**Câu hỏi:** Có thể coi đây là bản dịch một-một của Bash `env -i` trên Windows không?

**Đáp án:** Không. Nó có semantics Windows đặc thù về những biến mặc định, có thể bỏ User environment; hãy kiểm tra runtime và chỉ dùng khi thật sự hiểu các biến app đích cần.

### Bài 20 — ProcessStartInfo

**Yêu cầu:** Nêu ba thiết lập để tạo process với custom environment và redirect stdout trên .NET.

**Đáp án:**

~~~powershell
$info = [System.Diagnostics.ProcessStartInfo]::new()
$info.FileName = 'C:\Windows\System32\whoami.exe'
$info.UseShellExecute = $false
$info.RedirectStandardOutput = $true
$info.EnvironmentVariables['APP_DIAGNOSTIC'] = 'on'
~~~

Đây là đoạn **chuẩn bị đối tượng**, chưa thực thi. File path giả định Windows có `whoami.exe`. Khi chạy thật phải quản lý lifecycle, timeout, đọc streams và Dispose hợp lý.

### Bài 21 — UAC

**Tình huống:** App chỉ chạy được khi “Run as administrator”. Có nên làm mọi user chạy app với quyền admin?

**Đáp án:** Không. Phải xác định lỗi quyền, working directory, config và account thực tế; elevation còn có thể đổi context environment. Sửa permission/path ở phạm vi cần thiết theo least privilege.

### Bài 22 — Scheduled task không tìm thấy input

**Tình huống:** Task Scheduler chạy script nhưng `.\input.csv` không tồn tại, còn terminal chạy bình thường.

**Đáp án:** Kiểm tra **Start in**, working directory, absolute path, tài khoản và quyền của task. Đừng coi cwd của scheduled task giống terminal của người dùng.

### Bài 23 — Service không hiện GUI

**Câu hỏi:** Vì sao service chạy dưới LocalSystem mở hộp thoại mà user không nhìn thấy?

**Đáp án:** Service có thể ở Session 0, không gắn interactive desktop của user. Dùng log/IPC/API hoặc một GUI client tách biệt; không yêu cầu service chờ click trên desktop.

### Bài 24 — WSL PATH

**Tình huống:** `which git` trong WSL thấy Git Linux, nhưng Windows GUI báo không có Git.

**Đáp án:** Chúng là những process/runtime khác nhau; Linux PATH khác Windows PATH. Kiểm tra executable và đường dẫn trong môi trường Windows GUI thật.

### Bài 25 — Mapped drive trong scheduler

**Tình huống:** Interactive PowerShell thấy `Z:\Reports` nhưng scheduled task không.

**Đáp án:** Mapped drive có thể chỉ tồn tại trong user/session tương tác. Dùng tài nguyên mạng được chỉ định bằng UNC path và credential được quản lý phù hợp, nếu policy cho phép.

### Bài 26 — Không log secret

**Yêu cầu:** Chẩn đoán một GUI không nhận PATH, có nên xuất `Get-ChildItem Env:` nguyên vẹn ra file chia sẻ?

**Đáp án:** Không. Environment có thể chứa token/secret. Chỉ lấy biến cần thiết, che đường dẫn/giá trị nhạy cảm và dùng nơi lưu có quyền/retention phù hợp.

### Bài 27 — Dừng process an toàn

**Câu hỏi:** Vì sao không dùng `Stop-Process -Name notepad` để dọn một bài thử?

**Đáp án:** Có thể có nhiều phiên Notepad không thuộc workflow. Chỉ dừng process mà bạn tạo và biết chắc ownership; single-instance/broker có thể khiến việc này không đơn giản.

### Bài 28 — Chọn cơ chế cho GUI và CLI

**Tình huống:** Bạn cần chạy công cụ chuyển đổi tài liệu và lấy JSON status, nhưng người dùng cũng có một GUI editor mở cùng loại file.

**Đáp án:** Ưu tiên CLI/API có hợp đồng output và exit code, gọi executable rõ ràng, tránh file association/GUI launcher làm con đường xác nhận. Không dùng sự tồn tại của cửa sổ GUI làm bằng chứng chuyển đổi hoàn thành.

## 45. Checklist khi chẩn đoán ứng dụng Windows

- [ ] Tôi biết application cần chạy là **GUI, console executable, script hay document handler**.
- [ ] Tôi phân biệt process environment **ban đầu** và cấu hình User/Machine persistent.
- [ ] Tôi không kỳ vọng thay environment parent cập nhật child đã sống.
- [ ] Tôi không kỳ vọng child sửa environment của parent.
- [ ] Tôi xác định app được mở từ Start, Explorer, shortcut, CMD, PowerShell, IDE, scheduler hay service.
- [ ] Tôi không giả định Explorer.exe là parent PID trực tiếp trong mọi launch.
- [ ] Tôi biết PATH không phải thuật toán lookup duy nhất của GUI Shell.
- [ ] Tôi phân biệt PATH, PATHEXT, App Paths, alias, file association.
- [ ] Tôi dùng `Get-Command -All` và `where.exe` đúng môi trường.
- [ ] Tôi nhớ `where` trong PowerShell thường là alias của `Where-Object`.
- [ ] Tôi xác minh tuyệt đối executable path và version khi cần reproducibility.
- [ ] Tôi biết `set` (CMD) khác `$env:VAR` (PowerShell), `setx` là persistent update.
- [ ] Tôi không dùng `setx PATH` hoặc registry edits làm bước thử đầu.
- [ ] Tôi không coi một tab terminal mới đồng nghĩa logon mới.
- [ ] Tôi kiểm tra GUI instance có được reuse từ process cũ không.
- [ ] Tôi phân biệt shortcut target, arguments và **Start in**.
- [ ] Tôi dùng absolute path/`-WorkingDirectory` thay cho `.\` mơ hồ.
- [ ] Tôi không dùng `Invoke-Expression` để ghép command từ dữ liệu.
- [ ] Tôi hiểu `Start-Process -ArgumentList` có quoting/native parser nuances.
- [ ] Tôi biết CMD `start` cần placeholder title khi target nằm trong nháy kép.
- [ ] Tôi phân biệt `Start-Process` với direct call `&` và `Invoke-Item`.
- [ ] Tôi kiểm tra tham số `-Environment` theo phiên PowerShell thực tế.
- [ ] Tôi không coi `-UseNewEnvironment` là một môi trường sạch portable.
- [ ] Tôi dùng `ProcessStartInfo.UseShellExecute = $false` khi cần custom environment/redirection phù hợp.
- [ ] Tôi biết redirect stdout/stderr chỉ bắt dữ liệu app thực sự ghi vào stream.
- [ ] Tôi đọc mã thoát của **process thực sự cần theo dõi**, không chỉ launcher helper.
- [ ] Tôi không coi “GUI window xuất hiện” là bằng chứng business success.
- [ ] Tôi kiểm tra UAC account/token và quyền theo least privilege.
- [ ] Tôi nhớ Windows services có session/environment khác interactive GUI.
- [ ] Tôi nhớ Task Scheduler có account, Start in và desktop policy riêng.
- [ ] Tôi không dựa vào mapped drive chỉ có ở interactive logon.
- [ ] Tôi biết IDE host có thể giữ environment cũ sau update.
- [ ] Tôi phân biệt WSL/Linux PATH với Windows PATH.
- [ ] Tôi chỉ log biến cần thiết, không dump secret-bearing environment.
- [ ] Tôi không đặt thư mục không tin cậy ở đầu PATH.
- [ ] Tôi không stop toàn bộ process theo tên để dọn một launcher thử.
- [ ] Tôi giữ một ma trận thử với executable/input/account tương đương.
- [ ] Tôi sửa đúng launcher/environment scope thay vì thay mọi cấu hình Windows.
- [ ] Tôi có cách kiểm chứng lại kết quả sau thay đổi, cùng rollback nếu cần.

## 46. Ghi nhớ

**Environment của Windows gắn với từng process, không phải một bảng biến sống chung trên toàn hệ thống.** Khi process được tạo, nó nhận một environment block ban đầu theo cơ chế launcher và OS; thay đổi sau đó ở parent hoặc registry **không tự cập nhật** mọi process đã tồn tại. Biến Process, User và Machine giải quyết các phạm vi khác nhau, còn `setx` không thay `set`/`$env:...` để sửa ngay một terminal hiện tại.

**Trình khởi chạy quyết định nhiều thứ hơn tên file executable.** Explorer/Start menu/shortcut, `cmd.exe start`, PowerShell `Start-Process`, Windows Terminal, IDE, Task Scheduler và Service Control Manager có thể khác về **PATH, working directory, user token, desktop/console, file association và phương pháp truyền đối số**. Vì vậy cùng một app có thể hoạt động khác nhau khi mở bằng các con đường khác nhau. Trên Windows, **PATH/PATHEXT, App Paths, App Execution Aliases và file association** là những lớp lookup khác nhau; đừng sửa PATH khi thực tế ShellExecute hoặc app config mới là nguyên nhân.

**GUI không phải CLI có cửa sổ.** Một GUI app có thể không ghi stdout/stderr, reuse instance cũ, chuyển yêu cầu mở file cho process khác hoặc hiển thị trạng thái không được phản ánh trong exit code launcher. `-PassThru`/`-Wait` giúp theo dõi process theo hợp đồng, nhưng **business success** cần được xác nhận bằng kết quả/log/API của ứng dụng. Khi automation cần output có thể parse và mã lỗi ổn định, ưu tiên executable CLI hoặc API với arguments và working directory được xác định rõ.

**Chẩn đoán tốt là so sánh có kiểm soát.** Giữ cùng executable/arguments/input, rồi thay launcher, PATH, cwd hoặc account **từng yếu tố một**. Ghi PID, vị trí executable và biến cần thiết; kiểm tra `Get-Command`, `where.exe` và profile/IDE environment; không dump secret, nâng quyền tùy tiện hoặc ghi registry toàn máy. Mục tiêu là **biết ứng dụng nào thực sự chạy, nó nhận môi trường nào từ đâu, và bằng chứng nào xác nhận công việc hoàn thành**. Đó là nền tảng để tự động hóa Windows bằng PowerShell, CMD và GUI một cách an toàn, nhất quán và dễ kiểm tra.
