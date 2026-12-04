# Khác biệt Windows PowerShell và PowerShell mới

## 1. Hai cửa sổ PowerShell trông giống nhau nhưng không nhất thiết chạy cùng một script

Một kỹ sư Windows đang dùng những lệnh quen thuộc:

~~~powershell
Get-ChildItem
Get-Process
Get-Content -LiteralPath '.\settings.txt'
~~~

Các lệnh đó có thể hoạt động trong cả **Windows PowerShell 5.1** và **PowerShell 7.x**. Nhưng khi đưa script vào CI, server hoặc máy Linux, những vấn đề ít thấy bắt đầu xuất hiện:

- Script ghi file text khác **encoding/BOM**, làm parser downstream đọc sai tiếng Việt.
- Một native executable nhận **argument có khoảng trắng hoặc dấu nháy kép** khác trước.
- Module quản trị Windows chỉ hoạt động với **.NET Framework/Windows PowerShell**.
- Một câu lệnh có <code>??</code> hay <code>ForEach-Object -Parallel</code> chạy trong PowerShell 7 nhưng không được parser của 5.1 hiểu.
- <code>powershell.exe</code> và <code>pwsh.exe</code> có **profile, PSModulePath, runtime và phiên bản độc lập**.
- Lệnh quản trị registry hoặc Windows service không thể chạy y hệt trên Linux.
- Dòng <code>curl</code> trỏ tới alias của PowerShell trên một môi trường nhưng lại là một executable native trên môi trường khác.
- CI kết thúc với status 0 dù native tool đã thất bại, vì script không xử lý <code>$LASTEXITCODE</code>.

Bài **“Khác biệt Windows PowerShell và PowerShell mới”** thuộc chương **Tính di động** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Theo mục tiêu module, người học cần làm chủ môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; thực hành script, PATH, tiến trình và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Vì vậy bài tập trung vào **những khác biệt có thể làm thay đổi kết quả thực thi** chứ không chỉ so sánh giao diện.

**Mục tiêu học tập:**

1. Nhận diện Windows PowerShell 5.1 và PowerShell hiện đại (chủ yếu PowerShell 7.x) bằng **process, version và edition thực**.
2. Hiểu vì sao cả hai có thể cài cùng máy nhưng **không dùng chung toàn bộ profile, module hoặc runtime**.
3. Phân tích khác biệt **.NET Framework** và **.NET hiện đại**, Windows-only APIs và khả năng chạy trên Linux/macOS.
4. Dùng ngôn ngữ PowerShell phù hợp version: toán tử mới, pipeline chaining, parallelism và feature detection.
5. Bảo toàn **native arguments, stdout/stderr, exit code** ở các phiên bản khác nhau.
6. Chọn encoding/BOM, newline, culture và serializer tường minh khi trao đổi file dữ liệu.
7. Đánh giá module compatibility và giới hạn của cơ chế **Windows PowerShell Compatibility**.
8. Thiết kế scripts, CI và migration tests có kiểm soát mà không phá hệ thống production.

**Phạm vi phiên bản:** Windows PowerShell 5.1 được so với dòng PowerShell 7.x hiện đại. Tại thời điểm biên soạn tháng 12/2026, tài liệu Microsoft đã công bố nhánh **PowerShell 7.6 (LTS)** trên nền .NET 10; 7.5 trên .NET 9 và 7.4 (LTS) trên .NET 8 là những mốc khác có ý nghĩa khi đối chiếu. Các phiên bản mới có thể tiếp tục thay đổi. **Mọi kết luận về feature và hỗ trợ OS cần kiểm tra đúng bản cài trên máy đích**, không suy từ tên cửa sổ terminal.

## 2. Tên gọi: Windows PowerShell, PowerShell Core và PowerShell 7

| Tên gọi | Phiên bản/nhánh | Runtime chính | Hệ điều hành |
| --- | --- | --- | --- |
| **Windows PowerShell** | Chủ yếu 5.1 trên Windows hiện đại | .NET Framework 4.x | Windows |
| PowerShell Core | Tên dùng phổ biến khi PowerShell 6 ra mắt | .NET Core | Windows, Linux, macOS |
| **PowerShell** (không kèm Windows) | 7.x | Các bản .NET hiện đại | Windows, Linux, macOS theo bản hỗ trợ |
| PowerShell 7.4 | Nhánh 7.x LTS dựa trên .NET 8 | .NET 8 | Đa nền tảng |
| PowerShell 7.5 | Nhánh stable dựa trên .NET 9 | .NET 9 | Đa nền tảng |
| PowerShell 7.6 | Nhánh 7.x LTS dựa trên .NET 10 | .NET 10 | Đa nền tảng |

**Không nhầm Windows PowerShell 5.1 với PowerShell 7 đang chạy trên Windows.** Hai process có thể cùng truy cập ổ C:, registry, services và cùng hiển thị một câu prompt quen thuộc, nhưng không dùng chung .NET runtime và không có cùng tập cmdlets/modules.

Một script PowerShell **không tự trở thành portable** chỉ vì PowerShell 7 có thể chạy trên Linux; script còn có thể gọi Windows-only commands, Win32 COM, native EXEs, registry hay đường dẫn kiểu Windows.

### 2.1. Phần lớn cú pháp cốt lõi vẫn quen thuộc

~~~powershell
$items = Get-ChildItem -LiteralPath '.'
$items | Where-Object { -not $_.PSIsContainer } |
    Select-Object Name, Length
~~~

Pipeline **truyền objects** giữa các cmdlets và nhiều cú pháp cơ bản đã có từ trước. Nhưng “vẫn parse được” không chứng minh cùng behavior: provider, file encoding, .NET APIs, module implementation và executable resolution có thể khác.

### 2.2. “PowerShell mới” không phải một binary riêng tên PowerShellNew

Trong thực hành, “PowerShell mới” chỉ dòng **PowerShell 7.x**, gọi bằng <code>pwsh</code>/<code>pwsh.exe</code>. Không chọn runtime từ nhãn giao diện “Windows Terminal”: **Windows Terminal chỉ là terminal host**, có thể mở Windows PowerShell, PowerShell 7, CMD hoặc WSL.

## 3. Nhận diện đúng process: powershell.exe và pwsh.exe

Trên Windows, hai tên executable phổ biến:

~~~powershell
# Windows PowerShell 5.1:
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'

# PowerShell 7+:
pwsh.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

Các lệnh chỉ có tác dụng khi executable tương ứng thực sự được cài và tìm thấy qua PATH. Để tránh vô tình chọn sai phiên bản, trong automation quan trọng nên xác minh **đường dẫn thực** của executable đã được triển khai.

### 3.1. Lệnh xác minh từ bên trong phiên

~~~powershell
$PSVersionTable |
    Select-Object PSVersion, PSEdition, OS, Platform

$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
$PSHOME
(Get-Process -Id $PID).Path
~~~

Các giá trị cần đọc:

- <code>PSVersion</code>: phiên bản engine thực tế.
- <code>PSEdition</code>: thường <code>Desktop</code> trên Windows PowerShell 5.1, <code>Core</code> trên PowerShell 7.x.
- <code>PSHOME</code>: thư mục cài bản PowerShell đang chạy.
- <code>PID</code> và process path: kiểm tra process thật đang thực thi, không chỉ profile/terminal icon.

**Lưu ý:** không phải thuộc tính nào của <code>$PSVersionTable</code> cũng có mặt/hình thức giống nhau giữa mọi version. Script cần kiểm tra tồn tại nếu muốn in thông tin diagnostic portable.

### 3.2. Kiểm tra lệnh được chọn từ PATH

~~~powershell
Get-Command powershell.exe -ErrorAction SilentlyContinue
Get-Command pwsh.exe -ErrorAction SilentlyContinue
Get-Command pwsh -All -ErrorAction SilentlyContinue
~~~

Các lệnh này giúp phân biệt program name resolution của shell hiện tại với **cấu hình runtime của job**. Khi chạy từ CI hoặc Task Scheduler, PATH có thể khác terminal cá nhân; pin executable path/version được quản trị là cách chắc chắn hơn.

### 3.3. Trên Linux và macOS

Thông thường chỉ có <code>pwsh</code> nếu PowerShell đã được cài đúng platform. <code>powershell.exe</code> là tên binary Windows PowerShell, không phải một alias portable.

~~~sh
# Chỉ nếu PowerShell đã được cài:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

Trong shell Unix, dấu nháy đơn ở ngoài bảo vệ <code>$PSVersionTable</code> để **PowerShell** xử lý, không phải Bash/zsh local. Nếu gọi từ CMD hoặc PowerShell khác, quoting ở tầng caller lại có quy tắc riêng.

## 4. Cài song song: nâng cấp PowerShell không thay thế Windows PowerShell

PowerShell 7 được thiết kế để có thể **cài song song** với Windows PowerShell 5.1. Trên Windows, một hệ thường có:

~~~text
Windows PowerShell 5.1
  powershell.exe
  C:\Windows\System32\WindowsPowerShell\v1.0\

PowerShell 7.x
  pwsh.exe
  C:\Program Files\PowerShell\7\
~~~

Đây là các vị trí **thường gặp**, không phải hứa hẹn với mọi ZIP installation, architecture hoặc packaging. PowerShell 7 có thể được cài theo MSI, winget, Microsoft Store hoặc ZIP tùy policy.

### 4.1. Vì sao side-by-side quan trọng?

- Ứng dụng Windows/management tools cũ có thể tiếp tục gọi <code>powershell.exe</code>.
- Script mới có thể dùng <code>pwsh.exe</code> và các tính năng hiện đại.
- Không cần “thay DLL bên trong” Windows PowerShell để nâng cấp 5.1 lên 7.
- Có thể thử migration trên bản mới, so outputs trước khi đổi launcher/scheduler.
- Nhưng **hai process không chia sẻ cùng session state** chỉ vì cài trên cùng host.

### 4.2. Task Scheduler và CI phải chọn đúng engine

Một task Windows có thể chứa:

~~~text
Program: powershell.exe
Arguments: -NoProfile -NonInteractive -File C:\Jobs\run.ps1
~~~

Nếu bạn cài PowerShell 7 nhưng giữ nguyên chương trình <code>powershell.exe</code>, task đó **vẫn gọi Windows PowerShell**. Muốn dùng PowerShell 7, Program/script phải được chuyển sang <code>pwsh.exe</code> hoặc path cụ thể của nó, sau khi kiểm thử compatibility.

**Không đổi hàng loạt Task Scheduler jobs** chỉ bằng find/replace. Phải kiểm tra module dependencies, argument parsing, execution policies, credentials, code pages và status propagation.

## 5. Vì sao dùng runtime khác là một thay đổi lớn?

Windows PowerShell 5.1 gắn với **.NET Framework 4.x**. PowerShell 7.x chạy trên **.NET hiện đại** và được nâng theo nhánh runtime tương ứng. Đây không chỉ là tăng số phiên bản engine.

~~~mermaid
flowchart TD
    A["PowerShell script"] --> B{"Engine?"}
    B --> C["Windows PowerShell 5.1 / Desktop"]
    B --> D["PowerShell 7.x / Core"]
    C --> E[".NET Framework 4.x"]
    D --> F["Modern .NET"]
    E --> G["Windows-specific assemblies / COM"]
    F --> H["Cross-platform APIs / khác biệt thư viện"]
    G --> I["Kết quả module, file, mạng, OS"]
    H --> I
~~~

### 5.1. Những loại code có thể bị ảnh hưởng

- Gọi trực tiếp <code>[System.*]</code> và .NET constructors/methods.
- Nạp một assembly chỉ được build cho .NET Framework.
- Sử dụng COM automation trên Windows.
- Reflection, serialization và xử lý culture.
- TLS, HTTP APIs, certificate stores và networking.
- Module binary chứa DLL phụ thuộc Windows-only/Framework-only.
- Native executable gọi qua shell có quoting/encoding khác.

### 5.2. Cùng tên type không có nghĩa tương thích binary

Một script có thể parse giống nhau nhưng fail khi chạy <code>Add-Type -AssemblyName ...</code>, load DLL hoặc gọi method overload. Cần kiểm thử **thao tác thực**, không chỉ kiểm tra <code>Import-Module</code> có trả lỗi hay không.

### 5.3. Không dùng string version để tự suy ra mọi tính năng

Đừng viết điều kiện kiểu “nếu major = 7 thì chắc chắn mọi API hoạt động”. Phiên bản engine, OS, kiến trúc, module version, host, runtime và quyền thực tế đều có thể ảnh hưởng. Dùng **capability checks** khi có thể: command có tồn tại, module có hợp version, parameters có sẵn và target OS hỗ trợ.

## 6. Chọn đúng môi trường chạy thay vì cố “di động mọi thứ”

Một số scripts phục vụ **quản trị Windows thuần túy**: registry, Active Directory, COM automation, Event Log, Windows services, group policy. Không có nghĩa các scripts ấy phải chạy trên Linux.

Ngược lại, các tasks chung như chuyển đổi JSON, tạo report, gọi REST API, xử lý text/path, orchestration với native executables có thể hưởng lợi lớn từ PowerShell 7.

### 6.1. Ma trận lựa chọn ban đầu

| Nhu cầu | Gợi ý runtime | Điều phải kiểm chứng |
| --- | --- | --- |
| Windows legacy module chỉ hỗ trợ 5.1 | Windows PowerShell 5.1 hoặc cơ chế compatibility | Module và dependencies thật |
| Script đa nền tảng | PowerShell 7.x | OS APIs, native tools, encoding |
| CI Linux/macOS | <code>pwsh</code> đã cài/pin | Version, filesystem, Bash caller |
| Legacy COM/Framework-specific DLL | Có thể cần Windows PowerShell | Platform/runtime support |
| JSON/CSV/report tự động | PowerShell 7.x thường thuận tiện | Schema, byte encoding, culture |
| PowerShell 7 script gọi module 5.1 | Windows compatibility được hỗ trợ nếu phù hợp | Implicit remoting, serialized results |
| Sử dụng tính năng 7.x mới | PowerShell 7 đúng minimum version | Runtime thực trong CI/Task Scheduler |
| Script có native tools đặc thù Windows | PowerShell theo policy Windows | PATH, executable, cmd/argv semantics |

**Kết luận phần đầu:** đừng dùng “PowerShell mới hơn chắc chạy được mọi thứ cũ”. Hãy chọn engine theo **contract của command/modules/OS**, rồi kiểm thử phiên bản thật với dữ liệu và quyền thật sự phù hợp.

## 7. Profile và startup: hai engine không dùng một cấu hình mặc định

Khi mở PowerShell tương tác, từng engine có thể đọc profile scripts cho scope user, host hoặc tất cả users. Vì hai phiên bản có cài đặt riêng, profile paths và nội dung **không cần giống nhau**.

### 7.1. Xem những profile liên quan trong chính engine

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

<code>$PROFILE</code> là đối tượng string có các properties bổ sung được PowerShell cung cấp. Chỉ kiểm tra các giá trị này trong **đúng engine đang điều tra**. Các file có thể chưa tồn tại và việc file path được hiển thị không có nghĩa profile tự được tạo.

### 7.2. Vì sao PowerShell 5.1 tìm thấy tool còn pwsh không?

Giả sử profile Windows PowerShell đã thêm một SDK vào PATH và định nghĩa function <code>build</code>. Sau khi cài PowerShell 7, terminal mới của <code>pwsh</code> có thể:

- Không chạy cùng user profile.
- Không nạp cùng module/tool integration.
- Có giá trị PATH được kế thừa từ launcher khác.
- Có version manager, PSReadLine hoặc alias phiên bản khác.

Không nên giải quyết bằng cách copy nguyên profile 5.1 sang profile 7 mà không review. Profile có thể chứa lệnh Windows-only, gọi assembly cũ, tạo prompt phụ thuộc terminal hoặc vô tình in output vào CI logs.

### 7.3. -NoProfile không làm environment rỗng

~~~powershell
# Xác minh phiên bản ở một process không nạp PowerShell profile.
pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

<code>-NoProfile</code> ngăn việc nạp profile theo quy tắc startup, nhưng process **vẫn kế thừa các biến môi trường từ launcher**. Trong CI, dùng executable version đã pin và job environment rõ ràng; không dựa vào profile interactive để tạo dependencies.

### 7.4. Cwd và profiles là hai bài toán khác

PowerShell thường bắt đầu ở current working directory do launcher quyết định. Cài cùng engine trong Windows Terminal hay Task Scheduler không chứng minh cwd là project root. Với script:

~~~powershell
# Thư mục chứa file script đang chạy, nếu ở trong script file.
$PSScriptRoot

# Vị trí làm việc của session:
Get-Location
~~~

<code>$PSScriptRoot</code> và cwd có thể khác. Dùng <code>Join-Path -Path $PSScriptRoot -ChildPath ...</code> với file resources đi cùng script; với input từ người dùng, xác định path resolution rõ ràng.

## 8. PSModulePath và module discovery: cùng tên module, khác nơi nạp

<code>$env:PSModulePath</code> là danh sách các thư mục để PowerShell tìm modules. Windows PowerShell và PowerShell 7 có **các location riêng**; trên Windows, PowerShell 7 còn có thể đưa một số Windows PowerShell module paths vào danh sách để hỗ trợ tương thích.

### 8.1. So nguồn module, không chỉ tên

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, PSEdition, Path
~~~

<code>[IO.Path]::PathSeparator</code> giúp tách PATH-like lists theo OS/runtime: Windows thường dùng dấu chấm phẩy, Unix dấu hai chấm. Các PowerShell modules cũng có cơ chế modules paths và module autoload theo edition.

### 8.2. Một module được tìm thấy chưa chắc dùng được

<code>Get-Module -ListAvailable</code> cho biết module có thể được phát hiện trong paths; nó **không đảm bảo**:

- Assembly DLL nạp được trên runtime hiện tại.
- Module hỗ trợ OS/architecture đó.
- Mọi cmdlet đều tồn tại hoặc có tham số giống nhau.
- Application/service backend tương ứng được cài.
- Chính sách quyền cho phép command chạy.
- Module version khớp script.

Sau <code>Import-Module</code>, cần kiểm tra những commands được dùng, types và kết quả thực trong **môi trường thử nghiệm**.

### 8.3. PowerShell Gallery và cài module có scope

Module installation có thể là <code>CurrentUser</code> hoặc <code>AllUsers</code>, phụ thuộc tool/version/OS. Một module được cài dưới Windows PowerShell không nhất thiết là module của PowerShell 7, hoặc ngược lại.

Trong automation, nên pin module versions và nguồn tin cậy, không chỉ dựa vào lệnh <code>Install-Module</code> chạy được trên laptop. Việc cài module có thể thay filesystem và môi trường dùng chung, nên không thực hiện trực tiếp trên production chỉ để kiểm tra bài này.

### 8.4. PSEdition không chứng minh mọi module portable

Module manifest có thể khai báo <code>CompatiblePSEditions</code>. Đây là metadata hữu ích, nhưng không thay thế kiểm thử compatibility với runtime/OS và các dependent DLLs. Module không khai báo một thuộc tính không đủ để kết luận tự động tương thích hoặc không tương thích.

## 9. Feature detection: kiểm tra khả năng thực thay vì đoán version

Một module có thể muốn chạy ở cả Windows PowerShell 5.1 và PowerShell 7.6. Thiết kế đúng thường là:

1. Chọn **minimum supported version**.
2. Nếu cú pháp mới không parse được trên 5.1, không đặt trực tiếp cú pháp đó trong một file cần parse bởi 5.1.
3. Kiểm tra runtime edition/platform, module và command requirements.
4. Dùng phương án cũ/fallback khi được kiểm thử.
5. Thất bại có thông báo rõ khi không có cách thực thi an toàn.

### 9.1. Kiểm tra engine

~~~powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    Write-Output 'Running Windows PowerShell or older engine'
}
else {
    Write-Output 'Running PowerShell 7 or newer'
}
~~~

Đoạn này dễ đọc nhưng không đủ để xác nhận OS. Một script có thể chạy trong PowerShell 7 trên **Windows, Linux hoặc macOS**; không cho rằng major 7 đồng nghĩa có Registry provider/Windows COM.

### 9.2. Kiểm tra cmdlet và parameter

~~~powershell
$cmd = Get-Command -Name 'ForEach-Object' -ErrorAction SilentlyContinue

$hasParallel = $false
if ($null -ne $cmd) {
    $hasParallel = $cmd.Parameters.ContainsKey('Parallel')
}

[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    HasParallel = $hasParallel
}
~~~

Ví dụ minh họa kiểm tra một parameter có sẵn. Trong các tình huống phức tạp, dynamic parameters, module versions và command shadowing/aliases có thể đòi kiểm tra kỹ hơn.

### 9.3. Không giấu cú pháp mới sau if nếu parser 5.1 không hiểu

~~~powershell
# KHONG đặt cú pháp PowerShell 7 vào cùng script cần parse bởi 5.1:
# if ($PSVersionTable.PSVersion.Major -ge 7) {
#     $value = $maybeNull ?? 'default'
# }
~~~

Windows PowerShell 5.1 **parse file trước khi chạy nhánh điều kiện**, nên toán tử <code>??</code> vẫn gây parser error dù nhánh sẽ không được gọi.

Nếu cần tương thích 5.1, hãy dùng cú pháp 5.1 hiểu được trong cùng file; hoặc đưa code PowerShell 7 vào script/module được chỉ chạy bằng pwsh sau bước chọn engine ở launcher.

### 9.4. Capability checks cũng cần gắn với quyền

Một lệnh có thể tồn tại nhưng không được phép truy cập registry, process hoặc service. Điều kiện thành công của automation cần kiểm tra **permissions**, input files, endpoint và trạng thái backend, không chỉ <code>Get-Command</code> trả object.

## 10. Những tính năng ngôn ngữ mới không tồn tại trong 5.1

PowerShell 7.x bổ sung nhiều constructs; đây là nhóm làm script **không parse được** ở Windows PowerShell 5.1.

| Tính năng | PowerShell 5.1 | PowerShell 7.x | Ví dụ |
| --- | --- | --- | --- |
| Ternary operator | Không hỗ trợ | Có từ 7.0 | <code>$ok ? 'yes' : 'no'</code> |
| Null-coalescing | Không hỗ trợ | Có từ 7.0 | <code>$x ?? 'default'</code> |
| Null-coalescing assignment | Không hỗ trợ | Có từ 7.0 | <code>$x ??= 'default'</code> |
| Pipeline chain operators | Không hỗ trợ | Có từ 7.0 | <code>command1 && command2</code> |
| <code>ForEach-Object -Parallel</code> | Không mặc định | Có từ 7.0 | Multi-runspace task |
| <code>??</code> liên quan null | Không | Có | Không gộp với empty string |
| Null-conditional operators | Không | Có từ PowerShell 7 | Truy cập thành viên null-safe |
| .NET APIs mới | Không mặc định | Tùy .NET và OS | Methods/types khác nhau |

**Không đồng nghĩa mọi tính năng PowerShell 7.0 có behavior y hệt 7.6.** Native argument passing, JSON formatting, error handling và các chi tiết engine có thay đổi theo subversion.

### 10.1. Ternary trong PowerShell 7

~~~powershell
$passed = $true
$message = $passed ? 'PASS' : 'FAIL'
$message
~~~

Cách viết tương đương trên 5.1:

~~~powershell
$passed = $true
if ($passed) {
    $message = 'PASS'
}
else {
    $message = 'FAIL'
}
$message
~~~

Cả hai dễ hiểu; nếu script phải hỗ trợ 5.1, dùng <code>if/else</code> tránh một cú pháp parser mới.

### 10.2. Null-coalescing không giống kiểm tra truthiness

~~~powershell
# Chỉ PowerShell 7+:
$value = $null
$effective = $value ?? 'fallback'
~~~

<code>??</code> dùng fallback khi giá trị là **null**, không đơn giản là khi boolean conversion false. Chuỗi rỗng <code>''</code>, số <code>0</code> và <code>$false</code> có nghĩa khác null trong rất nhiều application contracts.

Viết tương thích 5.1:

~~~powershell
$value = $null
if ($null -eq $value) {
    $effective = 'fallback'
}
else {
    $effective = $value
}
~~~

### 10.3. Pipeline chaining && và || không phải cmd.exe

~~~powershell
# PowerShell 7+, diễn đạt chạy tiếp theo thành công hoặc thất bại.
Get-Item -LiteralPath '.' && Write-Output 'Exists'
~~~

Windows PowerShell 5.1 không hiểu <code>&&</code> hay <code>||</code> như pipeline chain operators. Các toán tử này trong PowerShell 7 dựa vào **success/failure của pipeline PowerShell**, không nên suy là y hệt exit status handling của Bash/cmd.exe trong mọi tình huống.

Dùng <code>if</code>, <code>try/catch</code> và kiểm tra status tường minh nếu cần script 5.1-compatible.

### 10.4. PS7-only syntax phải nằm trong file riêng khi hỗ trợ 5.1

Đừng sinh code PowerShell 7 dưới dạng string rồi dùng <code>Invoke-Expression</code> như một “mẹo compatibility”: nó mở thêm parser và có rủi ro injection. Hãy để launcher chọn rõ <code>pwsh</code> cho script PS7, hoặc viết script dùng một tập cú pháp chung.

## 11. ForEach-Object -Parallel và ranh giới runspace

PowerShell 7 có:

~~~powershell
# PowerShell 7+:
1..4 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Item = $_
        Square = $_ * $_
    }
} -ThrottleLimit 2
~~~

Trong Windows PowerShell 5.1, <code>ForEach-Object -Parallel</code> không có mặc định. Một số module bên ngoài có thể cung cấp parallelism bằng cách khác, nhưng không biến ví dụ trên thành built-in của 5.1.

### 11.1. Parallelism không tự nhanh hơn

Nếu mỗi task rất nhỏ, chi phí tạo/chuyển runspaces, scheduler và serialization có thể cao hơn thời gian tính toán. Với I/O/network, parallelism có thể hữu ích nhưng cần throttle, timeouts và error collection.

### 11.2. Environment Process là shared state

Các parallel scriptblocks có thể chạy ở **runspaces trong cùng OS process**. Biến <code>$env:PATH</code> hoặc <code>$env:APP_MODE</code> thuộc environment Process và có thể được nhiều runspaces nhìn thấy/chỉnh sửa. Không coi <code>$env:</code> là thread-local state.

Truyền config qua immutable arguments hoặc các objects được quản lý rõ. Nếu mỗi task cần một environment khác nhau và executable native riêng, cân nhắc **process isolation** thay vì cùng sửa PATH trong một PowerShell process.

### 11.3. Output order và aggregation

Khi chạy parallel, thứ tự object hoàn tất có thể không trùng thứ tự input. Nếu downstream cần thứ tự, thêm sequence/index rồi sort theo khóa sau khi thu kết quả; không dựa vào timing ngẫu nhiên. Nếu jobs có side effects, cần locking/idempotency như với Bash automation.

### 11.4. Không nhầm ThreadJob với Start-Job

<code>Start-Job</code> thường sử dụng process riêng theo runtime; <code>Start-ThreadJob</code> dùng runspaces trong process theo module/hành vi phiên bản. Chúng có khác biệt về isolation, serialization, memory và environment. PowerShell 7.6 còn có thay đổi đóng gói module ThreadJob; nếu script gọi module-qualified cmdlet, cần kiểm thử theo bản cụ thể.

## 12. Native executables là nơi portability dễ “vỡ” nhất

Cmdlets PowerShell thường nhận arguments và objects theo parameter binding của PowerShell. Nhưng một native executable nhận **OS-level command-line arguments** và có cú pháp/quoting riêng.

Ví dụ:

~~~powershell
& 'C:\Tools\example.exe' '--name' 'A B' '--output' 'result.json'
~~~

Trong PowerShell 5.1, logic chuyển PowerShell arguments sang native Windows command line có các hạn chế lịch sử, đặc biệt với **empty strings** và **embedded quotes**.

### 12.1. PowerShell 7.3 thay native argument passing

Từ PowerShell 7.3, preference <code>$PSNativeCommandArgumentPassing</code> cho phép chọn behavior:

| Giá trị | Ý nghĩa chính |
| --- | --- |
| <code>Legacy</code> | Cách truyền native arguments lịch sử |
| <code>Standard</code> | Cách truyền arguments mới với bảo toàn tốt hơn |
| <code>Windows</code> | Tương tự Standard, nhưng tự fallback Legacy cho một số Windows legacy executables/file types |

Trên Windows, default PS7 hiện đại thường là <code>Windows</code>; trên Linux/macOS thường là <code>Standard</code>. Các tên executable/file types có fallback cần đối chiếu bản PowerShell đang chạy, đặc biệt với <code>cmd.exe</code>, <code>.bat</code> và <code>.cmd</code>.

### 12.2. Kiểm tra trước khi dùng preference mới

~~~powershell
if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    $PSNativeCommandArgumentPassing
}
else {
    Write-Output 'Using older native argument behavior'
}
~~~

**Không** viết script 5.1 với giả định setting mới làm thay behavior nếu engine không hỗ trợ nó. Nếu cần điều chỉnh preference, phải hiểu tác động toàn script/process và không ghi đè global session mà không restore.

### 12.3. Argument array giúp ở local, không xóa mọi parser

~~~powershell
$tool = 'C:\Tools\example.exe'
$arguments = @('--input', 'a b.txt', '--format', 'json')

# Chỉ chạy nếu executable được xác minh là đúng công cụ cần dùng:
# & $tool @arguments
~~~

Array/splatting giúp quản lý boundaries trong PowerShell source. Nhưng nếu tool là batch file/command processor, có thể xuất hiện **tầng CMD parsing**; với input chưa tin cậy có metacharacters, phải dùng API/data protocol khác hoặc validation phù hợp. Không khẳng định array luôn chống injection trong mọi launcher.

### 12.4. Stop-parsing token --% không phải phép sửa mọi thứ

Trên Windows, PowerShell có stop-parsing token <code>--%</code> trong một số tình huống gọi native command. Nó thay cách xử lý phần còn lại của một line, nhưng có nhiều giới hạn (ví dụ scope theo dòng và cách mở rộng biến môi trường kiểu Windows).

Không coi <code>--%</code> là bảo vệ toàn diện cho input tùy ý hoặc một cú pháp portable trên Unix. Nên đơn giản hóa launcher và dùng typed arguments/config file/structured stdin khi được hỗ trợ.
## 13. $LASTEXITCODE, $? và error records: không dùng thay thế nhau

Trong PowerShell, các cmdlets, scriptblocks và native executables có nhiều cơ chế báo lỗi. Chuyển từ 5.1 sang 7.x không loại bỏ nhu cầu hiểu các cơ chế này.

### 13.1. Ba tín hiệu khác nhau

| Tín hiệu | Dùng cho | Giới hạn |
| --- | --- | --- |
| <code>$LASTEXITCODE</code> | Numeric exit code từ native executable gần nhất liên quan | Có thể stale nếu không gọi native vừa rồi |
| <code>$?</code> | Boolean success của statement/pipeline PowerShell | Không lưu con số exit code |
| PowerShell ErrorRecord/exception | Cmdlet errors và terminating errors | Non-terminating error có thể không dừng script |

Ví dụ Windows dùng native executable luôn có trong Windows:

~~~powershell
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

Write-Output "Native code: $nativeCode"

if ($nativeCode -ne 0) {
    Write-Error "Native tool failed with code $nativeCode"
}
~~~

**Trong automation**, nếu chỉ <code>Write-Error</code> rồi vẫn để launcher thấy script kết thúc code 0, bạn có thể làm CI báo sai. Cần xác định job contract: <code>exit $nativeCode</code> hay <code>throw</code> với status được quản lý bởi launcher.

### 13.2. $ErrorActionPreference không tự bảo đảm native command thất bại

~~~powershell
$ErrorActionPreference = 'Stop'

# Không nên suy native tool nonzero chắc bị try/catch xử lý
# như một terminating cmdlet error trên mọi phiên bản:
# & some-native-tool.exe --check
~~~

PowerShell 7 có thêm preference <code>$PSNativeCommandUseErrorActionPreference</code> trong những phiên bản phù hợp để đưa nonzero native exit vào cơ chế error handling. Nhưng behavior và default **phụ thuộc version/setting**; một số native tools như <code>robocopy</code> dùng nonzero theo hợp đồng riêng.

**Cách portable và dễ chẩn đoán nhất:** bắt mã thoát ngay sau native command, map theo tài liệu tool và trả status có chủ đích.

### 13.3. Non-terminating cmdlet errors vẫn cần xử lý

~~~powershell
try {
    Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Input exists'
}
catch {
    Write-Output 'Input is not available'
}
~~~

<code>-ErrorAction Stop</code> cho phép chuyển lỗi cmdlet tương thích thành terminating error để catch. Nếu bỏ <code>-ErrorAction Stop</code>, một số errors có thể không dừng logic phía sau. Ngược lại, không nên tự bật <code>$ErrorActionPreference = 'Stop'</code> toàn session của người dùng nếu script được dot-source mà không xử lý scope/restore.

### 13.4. Pipeline và redirection có thể thay cách nhìn lỗi

~~~powershell
# 2>&1 trộn error stream vào success output theo behavior PowerShell.
# Không dùng stream trộn để xuất JSON machine-readable.
# & some-native-tool.exe 2>&1 | Out-String
~~~

Một native program có thể ghi stderr để báo progress nhưng vẫn trả 0. Không coi “có stderr” là điều kiện thất bại tuyệt đối; dùng exit status và tool contract. PowerShell 7 đã có nhiều thay đổi về native stderr handling so với Windows PowerShell 5.1, vì vậy test với lệnh thật, không chỉ một cmdlet giả lập.

## 14. Chuẩn hóa output cho CI: objects, strings, streams, transcript

PowerShell là **object pipeline shell**, nhưng native tools và external consumers thường trao đổi text/bytes. Một câu lệnh:

~~~powershell
Get-Process | Select-Object -First 2 Name, Id
~~~

truyền objects tới formatting system, không cam kết các cột text có cùng spacing trên terminal khác nhau.

### 14.1. Đừng parse text của Format-Table

~~~powershell
# Chỉ dành cho người đọc:
Get-Process | Select-Object -First 2 Name, Id | Format-Table
~~~

Output bảng có thể thay bởi terminal width, host, culture, object formatting hoặc version. Nếu CI cần data, dùng <code>ConvertTo-Json</code>, <code>Export-Csv</code> hoặc schema tường minh.

~~~powershell
[pscustomobject]@{
    Status = 'ok'
    Items  = 2
    Engine = $PSVersionTable.PSVersion.ToString()
} | ConvertTo-Json -Compress
~~~

### 14.2. Đừng in debug lên stdout dành cho JSON

Nếu contract là **một JSON document trên stdout**, câu lệnh <code>Write-Output 'Starting...'</code> phía trước sẽ làm consumer parse lỗi. Thay vì vậy, đưa diagnostics sang kênh phù hợp và để caller thu status.

~~~powershell
# Output dành cho máy:
[pscustomobject]@{ Passed = $true } | ConvertTo-Json -Compress

# Error diagnostics phải được xử lý khác output data.
~~~

### 14.3. Start-Transcript không phải serializer dữ liệu

Transcript ghi lại tương tác/session text phục vụ kiểm toán/debug, không phải byte-for-byte JSON artifact. Nó có thể ghi thông tin nhạy cảm và phụ thuộc host/culture. Không đặt transcript vào file công khai hoặc dùng làm nguồn dữ liệu downstream cho parser tự động.

### 14.4. Byte stream từ native output có thể bị chuyển đổi

Trong Windows PowerShell 5.1, native stdout khi redirect qua PowerShell có thể chịu giải mã/mã hóa text theo các thiết lập runtime; điều này có thể làm binary bytes thay đổi. PowerShell 7.4 bổ sung cải tiến giữ raw bytes cho những tình huống **native stdout redirection** nhất định.

**Không suy ra mọi pipeline native-to-cmdlet đều byte-preserving trên PowerShell 7.x.** Nếu một executable xuất tar/ZIP/image hoặc dữ liệu binary, dùng API streaming binary, native tool redirection hoặc file transfer có checksum được hỗ trợ; kiểm thử hash/length của artifact trước và sau.

## 15. Encoding/BOM: khác biệt làm hỏng file tiếng Việt dù nội dung trông như nhau

Đây là một trong những khác biệt có tác động lớn nhất đến script di động.

### 15.1. Default encoding không giống nhau

| Tác vụ | Windows PowerShell 5.1 thường gặp | PowerShell 7.x thường gặp |
| --- | --- | --- |
| <code>Out-File</code>, redirection <code>></code> | UTF-16LE với BOM | UTF-8 không BOM |
| <code>Set-Content</code> tạo file mới | Mặc định có thể dùng ANSI/default code page | UTF-8 không BOM |
| <code>Export-Csv</code> | Mặc định thường ASCII với behavior riêng | UTF-8 không BOM |
| <code>-Encoding UTF8</code> | Tạo UTF-8 **có BOM** | UTF-8 **không BOM** theo bản mới |
| <code>$OutputEncoding</code> khi pipe đến native | Có thể mặc định ASCII | Mặc định UTF-8 không BOM |
| Đọc script UTF-8 no BOM có non-ASCII | Có thể hiểu sai theo legacy code page | Thường đọc UTF-8 đúng |

Các dòng trên là các **mặc định điển hình được Microsoft ghi nhận**, không thay thế việc kiểm tra cmdlet/version/parameter cụ thể. File đang tồn tại, append và BOM có sẵn có thể làm kết quả khác.

### 15.2. Vì sao encoding tạo khác biệt rõ với tiếng Việt?

Chuỗi <code>Tiếng Việt có dấu</code> có những code points ngoài ASCII. Một file UTF-8 no BOM, UTF-8 có BOM và UTF-16LE BOM có thể hiển thị giống nhau trong editor hỗ trợ Unicode, nhưng byte sequences **khác**. Parser kỳ vọng UTF-8 có thể gặp BOM không mong đợi, NUL bytes hoặc ký tự sai.

Trong shell scripting, lỗi thường biểu hiện như:

- JSON/CSV import thất bại.
- Bash/Unix utilities thấy control characters.
- Hash/checksum khác giữa Windows và Linux.
- Unicode bị biến thành dấu hỏi hoặc mojibake.
- Script 5.1 chạy sai string literals tiếng Việt do source file UTF-8 no BOM.

### 15.3. Cách ghi UTF-8 no BOM tương thích cả 5.1 và 7

~~~powershell
# Chỉ chạy trong thư mục thử nghiệm bạn sở hữu.
$path = Join-Path ([IO.Path]::GetTempPath()) 'lesson-utf8.txt'

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Tiếng Việt', $utf8NoBom)

[byte[]]$bytes = [IO.File]::ReadAllBytes($path)
[pscustomobject]@{
    Path   = $path
    Bytes  = $bytes.Length
    HasBom = (
        $bytes.Length -ge 3 -and
        $bytes[0] -eq 239 -and
        $bytes[1] -eq 187 -and
        $bytes[2] -eq 191
    )
}
~~~

<code>WriteAllText</code> dùng .NET API với encoding object được chỉ định, không phụ thuộc <code>Out-File -Encoding</code> theo PowerShell edition. Tuy nhiên script source chứa literal tiếng Việt vẫn phải được **engine đọc đúng**: trên Windows PowerShell 5.1, file script UTF-8 có BOM có thể cần thiết để đọc Unicode literals đúng theo hoàn cảnh.

**Không chạy ví dụ trên vào file của người khác**: <code>WriteAllText</code> có thể ghi đè file hiện có. Khi thực hành thực, chọn tên/path riêng, kiểm tra conflict và dọn file thử nghiệm theo ownership.

### 15.4. BOM có thể cần cho source PS5.1 nhưng không nên lạm dụng với data

Một **.ps1 script** có text Unicode và chạy dưới Windows PowerShell 5.1 có thể cần lưu UTF-8 **có BOM** để engine nhận dạng đúng. Nhưng một **JSON/CSV artifact trao đổi với Unix tools** lại thường nên là UTF-8 no BOM theo contract consumer.

Vậy **“UTF-8 là đúng” chưa đủ**: phải định nghĩa rõ *UTF-8 với hay không với BOM*, file role, phiên bản parser và EOL.

### 15.5. LF/CRLF và code page

BOM chỉ là một yếu tố. Windows thường dùng CRLF trong nhiều file text, Unix thường dùng LF. Một script PowerShell có CRLF nhìn chung có thể chạy được trên cả nền tảng khi encoding phù hợp, nhưng dữ liệu được hash, ký số hoặc parser strict có thể yêu cầu EOL cụ thể.

Trên Windows có <code>[Console]::OutputEncoding</code>, <code>$OutputEncoding</code> và console code page; các cơ chế này không thay thế việc chỉ định **encoding của file**. Đừng sửa code page toàn máy để “chữa Unicode” nếu lỗi nằm ở chỗ đọc/ghi file.

## 16. CSV: #TYPE header, delimiter và culture

Một script xuất CSV có thể hoạt động trong cả hai phiên bản nhưng tạo file **không tương đương**.

### 16.1. -NoTypeInformation để có format rõ

Windows PowerShell 5.1 có thể tạo một dòng metadata <code>#TYPE ...</code> ở đầu CSV theo default; từ PowerShell 6, <code>Export-Csv</code> mặc định không thêm dòng đó.

~~~powershell
# Cấu trúc tương thích hai phiên bản, có explicit -NoTypeInformation.
$rows = @(
    [pscustomobject]@{ Name = 'alpha'; Count = 1 }
    [pscustomobject]@{ Name = 'beta';  Count = 2 }
)

# Chỉ ghi vào path mới trong thư mục thử nghiệm thuộc bạn.
# $rows | Export-Csv -LiteralPath './sample.csv' -NoTypeInformation
~~~

Với output thực, còn phải chỉ định encoding theo khả năng/version và consumer contract. Trong Windows PowerShell 5.1, tham số <code>-Encoding UTF8</code> tạo UTF-8 có BOM; PowerShell 7 coi <code>UTF8</code> là no BOM. Nếu consumer cần đúng no-BOM cross-version, dùng một API encoding được chỉ định như .NET, hoặc bước chuyển đổi có kiểm chứng.

### 16.2. Culture có thể thay dấu phân cách và dữ liệu số/ngày

~~~powershell
Get-Culture
(Get-Culture).TextInfo.ListSeparator
~~~

<code>Export-Csv -UseCulture</code> chọn list separator theo culture. CSV tạo trên một máy có separator chấm phẩy và một máy khác dùng dấu phẩy có thể không parse đúng với một consumer cứng.

Đừng coi delimiter của máy cá nhân là giao thức. Chọn delimiter, quoting, newline, encoding và date/number formats theo contract dữ liệu. Nếu cần xuất text số theo culture-invariant, dùng formatting options rõ hoặc .NET invariant culture theo schema.

### 16.3. CSV không giữ kiểu object ban đầu

<code>Export-Csv</code> biểu diễn property values thành strings; khi <code>Import-Csv</code>, bạn nhận những object có nhiều properties dạng string. Không kỳ vọng các kiểu như DateTime, Int32 hoặc arrays tự được khôi phục chính xác mà không có schema/parser.

## 17. JSON: depth, key casing, arrays và version-dependent behavior

PowerShell có <code>ConvertTo-Json</code>, <code>ConvertFrom-Json</code> từ lâu, nhưng details thay đổi qua các bản.

### 17.1. ConvertTo-Json có default depth cần kiểm soát

~~~powershell
$data = [pscustomobject]@{
    Name = 'example'
    Config = [pscustomobject]@{
        Limits = [pscustomobject]@{ Max = 3 }
    }
}

$data | ConvertTo-Json -Depth 8 -Compress
~~~

Default <code>-Depth</code> có thể làm nested data bị cắt hoặc serialized không như mong đợi. PowerShell mới có cảnh báo về việc depth chưa đủ trong những trường hợp mà bản cũ xử lý ít rõ ràng hơn. Hãy chọn depth hợp lý, xác thực JSON/schema sau serialize, không đoán.

### 17.2. -AsHashtable không có trong Windows PowerShell 5.1

~~~powershell
# Chỉ PowerShell 6+ với phiên bản có -AsHashtable:
# '{"Name":"A","name":"B"}' | ConvertFrom-Json -AsHashtable
~~~

Từ PowerShell 6, <code>ConvertFrom-Json -AsHashtable</code> giúp xử lý JSON keys khác nhau chỉ bởi chữ hoa/thường hoặc keys đặc biệt mà PSCustomObject khó biểu diễn. Từ PowerShell 7.3, output là OrderedHashtable bảo toàn key insertion order theo khả năng parser.

Nếu script phải chạy trên 5.1, đừng gọi <code>-AsHashtable</code> mà không có feature detection/fallback. Cần phân biệt JSON keys case-sensitive theo schema với property binding thường không phân biệt case trong PowerShell.

### 17.3. Comments, dates và single-element arrays

PowerShell 5.1 và các bản 6/7 có behavior khác đối với **JSON comments**, date conversion và một số advanced parameters. JSON chuẩn không cho comments, nên tốt nhất đừng dựa vào parser chấp nhận comments nếu format được dùng chung.

Một single-element JSON array có thể bị PowerShell pipeline enumeration làm mất hình dạng array khi round-trip trong một số trường hợp. Cần kiểm thử array shape và dùng options như <code>-NoEnumerate</code> nếu phù hợp với command/version, hoặc API JSON khác có contract cụ thể.

### 17.4. Không dùng JSON display làm bằng chứng schema đúng

Một object trả ra trong console có thể được format như bảng, nhưng khi serialize một nested object có thể đổi key casing, date formatting hoặc escaping. Khi migrate, so **parsed JSON values/schema** và bytes khi cần, không chỉ so màn hình.

## 18. Locale, timezone và normalization: những khác biệt vượt qua syntax

Một script lấy ngày/số/đường dẫn từ environment có thể chịu ảnh hưởng của:

- Current culture và UI culture.
- OS timezone, DST, locale data và .NET globalization backend.
- Encoding của process console và native tools.
- Filesystem case sensitivity và Unicode normalization.
- Nền tảng Windows/Linux/macOS và chính sách quyền.

### 18.1. Kiểm tra culture không cần sửa máy

~~~powershell
[pscustomobject]@{
    Culture    = (Get-Culture).Name
    UICulture  = (Get-UICulture).Name
    TimeZone   = [TimeZoneInfo]::Local.Id
    PowerShell = $PSVersionTable.PSVersion.ToString()
}
~~~

Đừng viết dữ liệu machine-readable bằng cách dùng <code>(Get-Date).ToString()</code> không kèm format nếu parser downstream kỳ vọng thứ tự ngày/tháng cụ thể.

### 18.2. Sử dụng ISO 8601 và UTC/offset trong contract

~~~powershell
$timestamp = [DateTimeOffset]::UtcNow.ToString('o')
$timestamp
~~~

Định dạng <code>o</code> của .NET là round-trip ISO 8601-like với timezone information thích hợp. Cần xác định trường nào ghi UTC, trường nào cần local offset, và cách xử lý DST. Không trộn local timestamps không offset giữa máy có timezone khác nhau.

### 18.3. Case sensitivity của filesystem

Trên Windows NTFS thông thường, tên file thường được truy xuất không phân biệt hoa/thường theo cấu hình mặc định; Linux filesystem thường phân biệt case. Script dùng <code>Config.JSON</code> nhưng file thực là <code>config.json</code> có thể chỉ lỗi khi migrate sang Linux.

Đừng normalize path bằng cách lowercase tất cả: trên filesystem case-sensitive, đó là một đường dẫn **khác**. Dùng path thật, API <code>Join-Path</code>/<code>Resolve-Path</code> và kiểm tra dưới target filesystem.

## 19. Command aliases và shadowing: một tên lệnh, nhiều thứ có thể chạy

PowerShell có thể phân giải một command name theo aliases, functions, cmdlets và external applications. Điều này đặc biệt quan trọng khi chuyển giữa Windows PowerShell và PowerShell 7 hoặc giữa Windows/Linux.

~~~powershell
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command wget -All -ErrorAction SilentlyContinue
Get-Command where -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Trong Windows PowerShell 5.1, <code>curl</code> và <code>wget</code> có thể là aliases tới <code>Invoke-WebRequest</code>. Trong PowerShell hiện đại, các aliases này không nên được mặc định tồn tại như cũ; trên Linux/macOS <code>curl</code> thường là native program nếu cài.

### 19.1. Get-Command dùng để phân biệt thật

Nếu bạn cần native tool, có thể chỉ định <code>curl.exe</code> trên Windows khi có và đúng version. Nếu bạn cần cmdlet, hãy gọi trực tiếp <code>Invoke-WebRequest</code> hoặc <code>Invoke-RestMethod</code> để không phụ thuộc alias.

Không kết luận một external program trên PATH là tin cậy chỉ vì command resolution trả path: kiểm tra provenance, file permissions và đường dẫn ưu tiên.

### 19.2. where trong PowerShell không đồng nghĩa where.exe

Trong PowerShell, <code>where</code> có thể là alias của <code>Where-Object</code>; trong Windows, <code>where.exe</code> là native executable khác. Hai lệnh có input/output và status khác nhau. Một script copy từ CMD sang PowerShell có thể làm việc sai nếu chỉ dùng tên rút gọn.

### 19.3. Trên Unix, các cmdlets không thay thế toàn bộ coreutils

PowerShell có aliases quen như <code>ls</code>, <code>cat</code> tùy phiên bản, nhưng options của <code>Get-ChildItem</code>/<code>Get-Content</code> không tự giống GNU/BSD utilities. Khi viết cross-platform automation, dùng **cmdlet đầy đủ tên** để rõ semantics, hoặc gọi đúng native executable đã được cài/pin.

### 19.4. Dùng Get-Command -All và PSModulePath để chẩn đoán

Một module/function tải từ profile có thể shadow command khác. Trong CI, <code>-NoProfile</code> giúp giảm phụ thuộc state interactive; nhưng PATH và modules vẫn cần kiểm tra theo launcher. Không dùng alias ngắn làm interface chính của scripts mà nhiều OS/version phải đọc.
## 20. Cmdlets bị bỏ hoặc thay thế: không phải cứ lên PowerShell 7 là có đủ module 5.1

Một số cmdlets/technologies gắn chặt với Windows PowerShell và .NET Framework đã **bị loại khỏi PowerShell 7**, hoặc không được đưa vào installation mặc định. Các ví dụ đáng chú ý:

| Windows PowerShell 5.1 thường gặp | Khi chuyển sang PowerShell 7 | Hướng xử lý |
| --- | --- | --- |
| <code>Get-WmiObject</code> | WMI v1 cmdlet không còn | Dùng <code>Get-CimInstance</code> khi phù hợp |
| <code>Invoke-WmiMethod</code> | WMI v1 cmdlet không còn | API/CIM method tương ứng, kiểm thử |
| <code>Add-PSSnapin</code> | Cơ chế snap-in cũ không còn | Module phù hợp PS7 hoặc giữ process 5.1 |
| <code>Get-EventLog</code> | Không có như cũ | <code>Get-WinEvent</code> trên Windows theo contract |
| <code>New-WebServiceProxy</code> | Không có | HTTP/API client phù hợp, hoặc giữ runtime cũ |
| Một số cmdlets transaction/restore system | Không có như cũ | Thiết kế lại theo API/service quản trị |
| Một số DSC cmdlets cũ | Đã thay đổi/chuyển package | Dùng DSC version được quản trị |
| Một số COM/GUI modules | Windows-only hoặc .NET Framework-only | Thử compatibility hoặc process 5.1 |

**Không coi bảng là danh sách tuyệt đối đầy đủ**; module/cmdlet availability còn tùy installation, OS, module version, compatibility layer và privilege.

### 20.1. Ví dụ chuyển Get-WmiObject sang CIM

Windows PowerShell 5.1:

~~~powershell
# Chỉ đọc, có thể hoạt động trong Windows PowerShell 5.1:
Get-WmiObject -Class Win32_OperatingSystem |
    Select-Object Caption, Version
~~~

PowerShell hiện đại trên Windows:

~~~powershell
# Chỉ đọc, cần platform và quyền phù hợp:
Get-CimInstance -ClassName Win32_OperatingSystem |
    Select-Object Caption, Version
~~~

**Không thay tên máy móc** từ <code>Get-WmiObject</code> sang <code>Get-CimInstance</code> rồi coi mọi semantics tương đương. Object types, methods, remote protocols, authentication, filtering và performance có thể khác. CIM trên Linux/macOS không tự có các Windows WMI classes.

### 20.2. Get-EventLog vs Get-WinEvent

Trên Windows, <code>Get-WinEvent</code> là lựa chọn linh hoạt để đọc Windows Event Logs theo quyền và filtering. Nhưng một script phụ thuộc output schema của <code>Get-EventLog</code> cần kiểm tra property mapping, IDs và format.

Không đọc logs nhạy cảm từ production để thực hành nếu chưa được cấp quyền; ví dụ nên dùng event test data hoặc query có giới hạn.

## 21. Windows PowerShell Compatibility: bridge chứ không biến module thành native PS7

Trên Windows, PowerShell 7 có cơ chế tương thích cho một số Windows PowerShell modules thông qua **implicit remoting tới một Windows PowerShell process**. Một cách gọi khi phù hợp:

~~~powershell
# Chỉ minh họa khi module được cấp và có cơ chế tương thích:
# Import-Module -Name LegacyModule -UseWindowsPowerShell
~~~

Việc dùng <code>-UseWindowsPowerShell</code> không làm DLL .NET Framework chạy trực tiếp trong .NET mới. Thay vào đó, các cmdlets có thể được gọi qua **proxy** với dữ liệu trao đổi giữa processes.

### 21.1. Những gì compatibility bridge giúp được

- Giữ một số modules cũ hoạt động khi script chính chạy trong PS7.
- Tách dependency .NET Framework khỏi process PowerShell 7.
- Cho phép từng bước migration thay vì buộc mọi module chuyển cùng lúc.

### 21.2. Những gì bridge không bảo đảm

- Module nào cũng tương thích.
- Trả về đúng object type với methods hoạt động như khi chạy 5.1.
- Tham số, performance, streaming và lỗi giống native commands.
- Remote/session state của module được chia sẻ trực tiếp với PS7.
- Không gặp serialization limitation.
- Hoạt động trên Linux/macOS (compatibility bridge này gắn với Windows PowerShell).
- Một service chạy không tương tác sẽ hoạt động nếu module yêu cầu desktop/COM/Windows-specific session.

### 21.3. Deserialized objects là khác biệt quan trọng

Khi objects truyền qua remoting boundary, kết quả thường là **serialized/deserialized representations**. Bạn có thể vẫn thấy các properties như Name, Id, Status, nhưng methods gắn với loại .NET gốc có thể không còn hoạt động.

~~~powershell
# Minh họa tư duy, không yêu cầu module thật.
# Object từ remote compatibility proxy có thể là
# Deserialized.Some.Namespace.Type, không phải instance runtime gốc.
~~~

Vì vậy script nên dựa trên **data properties được công bố**, hoặc thực hiện operations cần object sống trong cùng Windows PowerShell process tương ứng.

### 21.4. Khi nào giữ nguyên 5.1 tốt hơn?

Nếu module chỉ chạy được trên 5.1, cần COM/GUI hoặc stateful .NET objects phức tạp, có thể tốt hơn khi:

1. Giữ phần đó trong một **Windows PowerShell 5.1 process** do orchestrator gọi rõ ràng.
2. Định nghĩa input/output qua JSON/file/arguments có schema.
3. Chạy những bước portable khác trong PowerShell 7.
4. Kiểm tra exit status, logs, security, timeouts và quyền của hai processes.

**Không biến đây thành một lời khuyên “dùng 5.1 mãi mãi”**; cần kế hoạch thay module hoặc API theo vòng đời support. Nhưng migration từng bước có thể an toàn hơn việc ép tương thích không được kiểm chứng.

## 22. Remoting: WSMan/WinRM và SSH không phải cùng một giao thức

Windows PowerShell có các cơ chế remote management truyền thống trên Windows như PowerShell Remoting qua **WSMan/WinRM**. PowerShell 7 có hỗ trợ remoting qua SSH trong những phiên bản/hệ thống phù hợp và tiếp tục hỗ trợ những cấu hình WSMan tương ứng.

| Mô hình | Transport/điểm cuối | Những điều cần xem |
| --- | --- | --- |
| Windows PowerShell remoting | Thường WinRM/WSMan endpoint | OS policy, authentication, endpoint version |
| PowerShell 7 remoting | WSMan khi được hỗ trợ/cấu hình; SSH transport | Endpoint process/runtime, credentials, serialization |
| SSH gọi remote command | SSH exec qua shell đã cấu hình | Không tự biến command thành PS remoting session |
| CI gọi pwsh trên runner | Local process | Không có remote session trừ khi được tạo rõ |

### 22.1. Remoting endpoint cũng có engine riêng

Một client PowerShell 7 gọi một WinRM endpoint cấu hình cho Windows PowerShell 5.1 có thể thực thi command trong **engine 5.1 ở phía server**. Nhìn phiên bản client không đủ để biết engine remote.

Tại remote scriptblock, cần kiểm tra:

~~~powershell
# Chạy chỉ trong session/remoting endpoint được cấp quyền.
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
~~~

### 22.2. SSH remoting không giống ssh host 'pwsh -c ...'

PowerShell remoting qua SSH dùng một giao thức/session setup dành cho PowerShell (PSRP) với SSH subsystem/endpoint được cấu hình đúng; không chỉ là người dùng tự chạy <code>pwsh -Command</code> qua SSH exec string.

Một SSH host có thể cho phép shell command nhưng không cấu hình PowerShell SSH remoting subsystem, hoặc ngược lại theo policy. Đừng đổi SSH server config hay mở firewall chỉ để thử.

### 22.3. Serialization làm đổi object types

Trong remoting, objects thường được serialize qua wire protocol và deserialized ở client. Những type-specific methods, live handles và open connections không tự đi theo object. Một script phụ thuộc method của .NET object phía server nên thực thi thao tác tại server rồi trả **data result**.

### 22.4. Không dùng remoting làm cơ chế bypass quyền

PS remoting/SSH remoting không tự nâng quyền. Authorization thuộc endpoint, user identity, OS policy và authentication mechanisms. Không tự cấp <code>AllowUnencrypted</code>, bỏ kiểm tra host key hoặc mở rộng endpoint permissions khi migration fail.

## 23. Windows-only APIs: registry, COM, service control và GUI

PowerShell 7 vẫn chạy trên Windows và có thể dùng nhiều Windows-specific APIs, nhưng **cross-platform PowerShell** không đồng nghĩa có registry, Win32 process APIs hay COM trên Unix.

### 23.1. Registry provider là một ví dụ rõ

~~~powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    Write-Output 'Windows PowerShell edition'
}

# Chỉ thử đọc registry nếu đang chạy trên Windows
# và account được cấp quyền:
# Get-Item -LiteralPath 'HKLM:\SOFTWARE'
~~~

Đừng lấy <code>PSEdition=Core</code> để suy rằng registry không tồn tại: PowerShell 7 **trên Windows** có thể có Registry provider. Cần kiểm tra OS/platform, provider và quyền.

### 23.2. Xác định OS một cách tương thích

PowerShell 7 có các biến tự động như <code>$IsWindows</code>, <code>$IsLinux</code>, <code>$IsMacOS</code>. Windows PowerShell 5.1 **không mặc định** có cùng những biến đó.

Nếu một script phải parse và chạy ở cả hai:

~~~powershell
$isWindowsHost = ($env:OS -eq 'Windows_NT')

# Cách trên là một heuristic environment, không phải
# bằng chứng bảo mật hoặc OS detection tuyệt đối.
~~~

Khi cần OS detection chính xác, hãy kiểm tra runtime capability/API và điều kiện target cụ thể. Có thể xử lý PowerShell 5.1 mặc định là Windows sau khi xác minh edition, và trên PS7 dùng platform variables đúng mục đích.

### 23.3. COM và Windows desktop automation

Một script kiểu:

~~~powershell
# Mô hình Windows-specific, không thực thi trong bài:
# $excel = New-Object -ComObject Excel.Application
~~~

phụ thuộc COM và application tương ứng được cài/cấp quyền. PowerShell 7 có thể chạy trên Windows nhưng không có nghĩa **mọi COM automation chạy tương đương** hoặc phù hợp môi trường headless/server. Các phiên desktop, DCOM permissions, apartment model và runtime support đều quan trọng.

### 23.4. Service management

<code>Get-Service</code>, <code>Stop-Service</code> và service APIs không phải các portable abstractions cho systemd trên Linux hay launchd trên macOS trong mọi PowerShell version. Chọn công cụ service manager chính thức của platform, không cố gọi một cmdlet Windows-specific trên Unix.

## 24. Filesystem và path portability: không chỉ đổi dấu gạch chéo

Script Windows cũ thường chứa:

~~~powershell
$logPath = 'C:\Temp\reports\report.csv'
~~~

Đây là absolute path kiểu Windows. Trên Linux/macOS, <code>C:</code> không phải drive của Unix; một path tương tự không có ý nghĩa giống nhau.

### 24.1. Join-Path thay hard-code separator

~~~powershell
$workingDirectory = [IO.Path]::GetTempPath()
$reportPath = Join-Path -Path $workingDirectory -ChildPath 'report.csv'
$reportPath
~~~

<code>Join-Path</code> phù hợp cho việc nối paths do provider quản lý. Nó **không tự xác minh** file tồn tại hoặc path được phép; khi input chưa tin cậy, cần resolve dưới một root được kiểm soát và kiểm tra permission/escape.

### 24.2. Không gán PWD như string để đổi cwd

~~~powershell
$before = Get-Location
$pushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $pushed = $true
    Write-Output (Get-Location).Path
}
finally {
    if ($pushed) { Pop-Location }
}
~~~

Chỉ <code>Pop-Location</code> khi <code>Push-Location</code> đã thành công. Mẫu có cờ <code>$pushed</code> để không làm hỏng directory stack khi lệnh đổi thư mục thất bại trước khi push.

### 24.3. Drive letters và UNC paths

Windows có drive letters, UNC paths và có thể có mapped network drives trong một interactive user session. Một Windows CI service account có thể **không nhìn thấy mapped drive của developer**. Trên Unix, filesystem mount points và permissions có mô hình khác.

Không chạy scripts với assumption ổ <code>Z:</code> tồn tại trong scheduled task, hoặc đưa credentials share vào script theo text. Sử dụng identity/paths hợp policy của runner.

### 24.4. Case sensitivity và permission bits

Linux filesystem thường phân biệt <code>input.JSON</code> và <code>input.json</code>; Windows thông thường ít phân biệt case theo mặc định. Unix có executable permission bits và shebang; Windows thường dựa file extensions, execution policy, associations và PE executables.

Không sửa path case bằng cách lowercase hết khi port script. Và không suy <code>chmod +x</code> là cách chạy một script PowerShell trên Windows.

## 25. Process, child environment và PATH

Một PowerShell script gọi native executable không chỉ phụ thuộc PowerShell syntax:

1. Shell tìm executable qua PATH và command resolution.
2. OS khởi chạy process với argv/command line theo platform.
3. Child kế thừa một tập environment variables của parent.
4. Program đọc stdin, ghi stdout/stderr và trả exit code.
5. PowerShell chuyển status/output vào pipeline/runtime.

### 25.1. So environment ở hai engine

~~~powershell
[pscustomobject]@{
    Edition     = $PSVersionTable.PSEdition
    Version     = $PSVersionTable.PSVersion.ToString()
    PSHome      = $PSHOME
    CurrentPath = (Get-Location).Path
    ToolFound   = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

Không dump toàn bộ <code>Env:</code> vào logs: secrets có thể ở đó. Trường PATH có thể tiết lộ thư mục nội bộ; nếu dùng trong incident report, cần sanitize.

### 25.2. Dấu phân tách PATH khác OS

Trên Windows, <code>$env:PATH</code> thường dùng dấu chấm phẩy; trên Unix dùng dấu hai chấm. Không viết code ghép <code>";"</code> thành mặc định cross-platform:

~~~powershell
$separator = [IO.Path]::PathSeparator
$separator
~~~

Dùng separator phù hợp và kiểm tra empty entries, duplicates và writable directories. Không tự thêm thư mục không tin cậy lên đầu PATH trong một privileged process.

### 25.3. Process-level environment là shared state trong runspaces

Trong PowerShell 7, nhiều runspaces/ThreadJobs có thể cùng chạy trong một OS process. Việc sửa <code>$env:PATH</code> ở một runspace có thể ảnh hưởng command được gọi từ runspace khác cùng process. <code>try/finally</code> không tự tạo thread isolation.

Nếu workers cần native PATH khác nhau, ưu tiên **process riêng** hoặc launcher có explicit environment map, thay vì nhiều parallel runspaces sửa cùng một process variable.

## 26. Security: execution policy, AMSI, signing và trust không đồng nghĩa

Windows PowerShell 5.1 và PowerShell 7 trên Windows đều tương tác với các cơ chế bảo mật khác nhau: execution policy, code signing, Windows security features, constrained language/app control và quản trị tổ chức. Chi tiết phụ thuộc OS, engine, policy và module.

### 26.1. ExecutionPolicy không phải security boundary tuyệt đối

<code>Get-ExecutionPolicy -List</code> giúp quan sát scopes của execution policy trên Windows khi cơ chế áp dụng. Nhưng execution policy chủ yếu là cơ chế kiểm soát cách chạy scripts theo policy, **không phải hệ thống sandbox/authorization bất khả vượt**.

Đừng dùng <code>-ExecutionPolicy Bypass</code> như một bước migration mặc định để chữa script không chạy. Nếu policy chặn, cần hiểu nguồn policy, chữ ký file, Zone.Identifier/MOTW, signer và quy trình triển khai chính thức.

### 26.2. Trên Linux/macOS, execution policy có behavior khác

PowerShell trên non-Windows không áp dụng các cơ chế Windows Group Policy và Windows execution policy như trên Windows. Không đưa ra kết luận “PowerShell 7 luôn bỏ execution policy” vì trên **Windows**, engine mới vẫn có cơ chế và policy tương ứng.

### 26.3. PowerShell 7 không tự tạo sandbox

Chạy PowerShell mới trên Linux hoặc trong container không có nghĩa script không thể đọc dữ liệu, mở network hoặc xóa file. Tính bảo mật thuộc OS user, file permissions, MAC/sandboxing, container isolation, endpoint policy và process privileges.

### 26.4. Authenticode và profile/module trust

Một script ký số, module đến từ gallery, native executable trên PATH hoặc profile người dùng đều là các nguồn code cần đánh giá. Signature/trust policy, dependency provenance và version pinning cần được thực thi theo quy trình tổ chức.

Đừng <code>Import-Module</code> từ thư mục writable bởi bên không tin cậy trong một privileged job; cũng không chạy script nhận từ URL mà chưa verify chỉ vì nó “viết cho PowerShell 7”.

## 27. Một script đọc file chạy được trên Windows PowerShell 5.1 và PowerShell 7

Hãy đặt một mục tiêu nhỏ nhưng có hợp đồng rõ: nhận một file UTF-8, kiểm tra nó là file đọc được, xuất JSON chỉ gồm số ký tự, số bytes và tên engine; **không hỏi người dùng, không sửa file, không yêu cầu quyền quản trị**.

Ví dụ cố tình sử dụng cú pháp tương thích với Windows PowerShell 5.1 và PowerShell 7.x:

~~~powershell
param(
    [string] $InputPath
)

$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('Usage: script.ps1 -InputPath FILE')
    exit 2
}

try {
    $resolved = Resolve-Path -LiteralPath $InputPath -ErrorAction Stop
    $fullPath = $resolved.ProviderPath

    if (-not [IO.File]::Exists($fullPath)) {
        throw 'Input is not a regular file'
    }

    # Strict UTF-8 decoding, không chấp nhận bytes hỏng âm thầm.
    $encoding = New-Object System.Text.UTF8Encoding($false, $true)
    $text = [IO.File]::ReadAllText($fullPath, $encoding)
    $bytes = [IO.File]::ReadAllBytes($fullPath)

    [pscustomobject]@{
        Status     = 'ok'
        Edition    = $PSVersionTable.PSEdition
        Version    = $PSVersionTable.PSVersion.ToString()
        Characters = $text.Length
        Bytes      = $bytes.Length
    } | ConvertTo-Json -Depth 4 -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Failed to inspect UTF-8 input')
    exit 1
}
~~~

### 27.1. Vì sao mẫu này có cơ hội portable?

- Không có cú pháp <code>??</code>, ternary, <code>&&</code> hoặc <code>ForEach-Object -Parallel</code>.
- Không dùng Windows-specific registry, COM hoặc service APIs.
- Dùng <code>Resolve-Path -LiteralPath</code> để không hiểu wildcard từ dữ liệu path.
- Dùng .NET APIs đã có trên các runtimes liên quan với encoding được chỉ định.
- Không phụ thuộc PowerShell default text file encoding.
- Kiểm tra parameter sớm, thiếu input trả code 2 thay vì prompt.
- Data thành công là JSON trên stdout; lỗi được gửi stderr.
- Không dump toàn environment hoặc nội dung file lên logs.

### 27.2. Giới hạn của ví dụ

- <code>$text.Length</code> đếm **UTF-16 code units của .NET string**, không phải Unicode grapheme clusters/ký tự người dùng thấy. Một emoji có thể dùng hai code units.
- <code>[IO.File]::ReadAllBytes</code> và <code>ReadAllText</code> nạp toàn bộ file vào bộ nhớ. Với file lớn, cần streaming APIs và giới hạn input size.
- File có UTF-8 BOM được decoder xử lý tùy API; nếu contract cần không BOM, hãy kiểm tra ba bytes đầu và từ chối khi có BOM.
- <code>Resolve-Path</code> không ngăn symbolic links/reparse points dẫn tới path ngoài root được phép. Với input không tin cậy, cần kiểm tra security boundary ở tầng filesystem.
- <code>Exit 0</code> chỉ xác nhận thao tác đọc/serialize thành công, không đồng nghĩa toàn bộ nghiệp vụ đã được kiểm chứng.
- Việc đọc source <code>.ps1</code> chứa tiếng Việt trong comments/literals dưới 5.1 vẫn phụ thuộc **source encoding** phù hợp. Dùng editor ghi BOM khi cần tương thích Windows PowerShell 5.1.

### 27.3. Ví dụ gọi cùng script từ hai process

~~~powershell
# Trên Windows, nếu hai engines đã được cài và PATH đúng:
# powershell.exe -NoProfile -NonInteractive -File .\inspect.ps1 -InputPath .\sample.txt
# pwsh.exe       -NoProfile -NonInteractive -File .\inspect.ps1 -InputPath .\sample.txt
~~~

Trong workflow thật, capture exit code **của từng process**, validate output JSON và kiểm tra đặc điểm khác nhau. Không dùng cùng output file path rồi để lần chạy thứ hai tự ghi đè kết quả trước.

## 28. Thiết kế compatibility layer cho script hiện có

Một repository có thể chưa đủ điều kiện chuyển mọi script sang PowerShell 7. Thay vì tạo một script chứa hàng chục nhánh rối, có thể chia thành:

~~~text
Entrypoint / launcher
  |-- kiểm tra engine, OS, permissions
  |-- chọn portable core (data/config)
  |-- gọi adapter Windows PowerShell 5.1 khi cần
  |-- gọi adapter PowerShell 7 khi cần
  |-- chuẩn hóa output schema + exit status
  +-- test matrix và logging
~~~

### 28.1. Ưu tiên đặt giao diện ở tầng dữ liệu

Ví dụ portable core nhận <code>input.json</code> và xuất <code>result.json</code>. Một adapter 5.1 có nhiệm vụ gọi COM/legacy module nếu chỉ Windows PowerShell có hỗ trợ; adapter 7 có nhiệm vụ xử lý API/CSV/JSON và orchestration hiện đại.

Đặt **bản thân logic nghiệp vụ** càng nhiều càng tốt ở module portable; gói phần phụ thuộc OS/runtime vào những điểm nối nhỏ dễ kiểm thử.

### 28.2. Tránh chuyển object sống qua process boundary

Nếu Windows PowerShell 5.1 adapter trả một live COM object, PowerShell 7 không thể sử dụng nó như một reference cross-process trực tiếp. Thay bằng dữ liệu có schema: tên, ID, timestamps, status, numeric values và những thông tin đủ để bên tiếp theo xử lý.

### 28.3. Giữ exception và status được ánh xạ rõ

Một adapter nên phân biệt:

- Input/parameter error: sai file, thiếu path.
- Environment error: thiếu module hoặc runtime.
- Authorization error: không đủ quyền.
- Domain error: dữ liệu không hợp lệ.
- External tool failure: native exit code.
- Transport/IPC failure: JSON hoặc stdout corrupted.
- Cleanup failure: còn tài nguyên tồn đọng.

Không ném tất cả lỗi thành chuỗi <code>Script failed</code> rồi trả 0 cho caller. Nếu dùng process riêng, cần kế hoạch phân biệt stdout data, stderr diagnostics và exit status.

### 28.4. Không dùng Invoke-Expression để chọn code theo version

Một anti-pattern là dựng PowerShell source code thành string dựa trên version rồi <code>Invoke-Expression</code> nó. Cách này khó kiểm thử, khó static analysis và có thể mở lỗ hổng injection.

Tốt hơn: chọn đúng script file đã review, gọi bằng đúng executable/runtime và truyền dữ liệu dưới dạng arguments hoặc file/stream có validation.

## 29. Quy trình migration Windows PowerShell 5.1 sang PowerShell 7

Không phải cứ cài PowerShell 7 là phải lập tức chuyển toàn bộ công việc. Một quy trình giảm rủi ro có thể thực hiện theo 8 pha.

### 29.1. Pha 1 — Khảo sát runtime thật

Ghi nhận **không nhạy cảm**:

- Windows PowerShell 5.1 được gọi bởi những services, Task Scheduler tasks hoặc scripts nào.
- PowerShell 7 đang cài version nào, location nào.
- Các modules, DLL, COM components và native executables thực sự được sử dụng.
- Cwd, PATH, PSModulePath và profiles cần thiết cho application.
- Khi code được gọi qua remoting, endpoint remote chạy engine nào.

Không dựa vào icon hay câu “công cụ là PowerShell” để đoán engine.

### 29.2. Pha 2 — Phân loại portability

| Loại | Đặc trưng | Hành động |
| --- | --- | --- |
| Portable core | Data transforms, JSON, CSV, API dùng supported libraries | Chạy thử cả 5.1 và 7 |
| Windows-only nhưng PS7-compatible | Windows APIs/modules có hỗ trợ PS7 | Chạy 7 trên Windows, test quyền |
| .NET Framework/legacy module | Binary assemblies hoặc cmdlets cũ | Thử compatibility bridge/adapter riêng |
| Host/UI dependent | Read-Host, GUI, COM app, transcript | Thiết kế noninteractive contract |
| Native tool-dependent | argv/encoding/version khác | Pin executable, test special arguments |
| Security-policy dependent | Signing, Group Policy, service account | Review với quản trị hệ thống |

### 29.3. Pha 3 — Chọn minimum version và platforms

Ví dụ một tổ chức có thể đặt:

~~~text
Script group A:
  Windows PowerShell 5.1 on Windows Server, no PS7 syntax

Script group B:
  PowerShell 7.4+ on Windows and Linux
  UTF-8 no BOM data, JSON schema v1

Script group C:
  Windows-only, PowerShell 7.6
  Requires approved module XYZ v3
~~~

Đây là ví dụ **version contract**, không có yêu cầu cài đặt hay sử dụng module XYZ thật. Khi chọn nhánh LTS cần kiểm tra Microsoft support lifecycle hiện hành và chính sách OS của tổ chức.

### 29.4. Pha 4 — Kiểm tra parser/syntax

Tách các constructs mới: <code>??</code>, ternary, <code>&&</code>, parallel scriptblocks. Nếu code phải chạy trên 5.1, dùng cú pháp chung hoặc tách scripts theo engine.

Một file 5.1 không thể “bỏ qua parser error” chỉ bằng if version false. Static analysis và PSScriptAnalyzer với rules phù hợp có thể hỗ trợ, nhưng không thay việc thực thi test trên runtime thật.

### 29.5. Pha 5 — Kiểm tra I/O và encoding

Chạy cùng fixture (gồm tiếng Việt, emoji, CSV có comma, file không có newline cuối và JSON nested):

- So raw bytes, BOM, EOL.
- So parsed schema, number/date formatting.
- So stdout/stderr và native exit status.
- So command lookup, quotes và whitespace.
- Test file access errors, missing config và noninteractive launch.

### 29.6. Pha 6 — Kiểm tra module/runtime

Với mỗi module:

- <code>Get-Module -ListAvailable</code> chỉ là bước discovery.
- <code>Import-Module</code> cần được thử trên engine thực.
- Cmdlets/methods cần được chạy với fixture có quyền phù hợp.
- Nếu sử dụng <code>-UseWindowsPowerShell</code>, thử serialization và type requirements.
- Nếu module chỉ có cho 5.1, cân nhắc adapter process chính thức.

### 29.7. Pha 7 — Chuyển launcher có kiểm soát

Chỉ sau test pass, sửa đúng tasks được phép từ <code>powershell.exe</code> sang <code>pwsh.exe</code> hoặc đường dẫn version được quản trị. Kiểm tra:

- Program path và arguments.
- Service account, execution policy, certificates.
- Working directory và environment.
- Remoting endpoints, scheduler retry/overlap.
- Output file paths, logging permissions.
- Backward compatibility với consumers.

### 29.8. Pha 8 — Canary, rollback và release

Chạy thử trên một số jobs ít rủi ro, so outputs và SLO. Có kế hoạch rollback sang launcher 5.1 khi còn dependency tương thích, đồng thời theo dõi security support lifecycle của từng engine. Không tiếp tục dùng một bản đã hết hỗ trợ vô thời hạn chỉ vì migration test không được đầu tư.

## 30. Ma trận kiểm thử tối thiểu cho tính di động

Không cần đưa mọi tính năng vào một smoke test. Dùng một **ma trận kết hợp runtime và tình huống thực sự cần hỗ trợ**:

| Test dimension | Windows PowerShell 5.1 | PowerShell 7 trên Windows | PowerShell 7 trên Linux/macOS |
| --- | --- | --- | --- |
| Script parse | Cú pháp legacy-compatible | Parser 7.x | Parser 7.x |
| Required modules | Desktop/.NET Framework | Core + compat khi phù hợp | Cross-platform modules |
| PATH/native tool | Windows resolution | Windows resolution + new argv | POSIX filenames/argv |
| UTF-8/BOM | Cần kiểm chứng BOM | Mặc định UTF-8 no BOM | Mặc định UTF-8 no BOM |
| File permissions | ACL/Windows token | ACL/Windows token | POSIX mode/ACL |
| Paths | Drive/UNC | Drive/UNC | Root paths/mounts |
| Registry/COM | Có khi module/OS hỗ trợ | Có điều kiện trên Windows | Không |
| Date/culture | Windows/.NET Framework | Windows/modern .NET | Unix/modern .NET |
| Web/TLS | .NET Framework stack | Modern .NET HTTP stack | Modern .NET + OS trust |
| JSON/CSV | Params/defaults 5.1 | Params/defaults 7 | Same engine family nhưng OS khác |
| Native exit status | Legacy behavior | Cấu hình native behavior theo version | Native POSIX process behavior |
| Background jobs | Process jobs | Process/thread jobs | Process/thread jobs |
| Remoting | WinRM/WSMan truyền thống | Endpoints tùy triển khai | SSH remoting/other supported modes |
| Scheduled automation | Task Scheduler | Task Scheduler/CI | cron/systemd/CI |
| Security policy | Windows-specific controls | Windows-specific + PS7 | Unix/OS-specific controls |

### 30.1. Không phải mọi ô đều cần test nếu không hỗ trợ OS đó

Nếu module chỉ được triển khai trên Windows, **không cố chạy một bài kiểm tra registry trên Linux rồi coi lỗi là regression**. Thay vì vậy, ghi trong compatibility contract rằng module không hỗ trợ Linux, và kiểm tra launcher fail rõ nếu bị gọi sai platform.

### 30.2. Test outputs, không chỉ script exit code

Mỗi test nên có:

- Input fixture và expected result.
- Engine/version/platform ghi nhận.
- Exit code/exception category.
- stdout/stderr schema.
- File bytes/encoding/EOL.
- Permissions và side effects nếu có.
- Timeout/deadline và cleanup.
- Policy nếu có bước cần elevated privileges.

Với những tasks có external resources, test không được tự ghi/xóa production data. Sử dụng môi trường sandbox hoặc read-only input theo quyền được cấp.
## 31. Bảng chẩn đoán: lỗi thường gặp khi chuyển 5.1 sang PowerShell 7

| Triệu chứng | Nguyên nhân khả dĩ | Bước chẩn đoán |
| --- | --- | --- |
| Vẫn chạy engine 5.1 sau khi cài PS7 | Task gọi <code>powershell.exe</code> | Xem launcher/executable path |
| <code>pwsh</code> không tìm thấy | Chưa cài hoặc PATH thiếu | <code>Get-Command pwsh -All</code> |
| Script tiếng Việt bị sai dấu | Source BOM/encoding khác | Kiểm tra script bytes/encoding |
| Output file có kích thước khác | UTF-16LE chuyển UTF-8 | Kiểm tra BOM/bytes thay vì chỉ size |
| CSV có dòng <code>#TYPE</code> ở 5.1 | Default Export-Csv cũ | Dùng <code>-NoTypeInformation</code> |
| CSV delimiter không giống nhau | Culture/UseCulture | Pin delimiter/schema |
| JSON nested bị mất object fields | Default Depth hoặc serializer | Chỉ định Depth, validate JSON schema |
| Parser báo unexpected token ??/&& | Script PS7 chạy trên 5.1 | Chọn engine hoặc cú pháp chung |
| <code>-Parallel</code> không được nhận | Cmdlet/engine thiếu parameter | Kiểm tra version/capability |
| Import-Module lỗi DLL | Runtime .NET Framework vs .NET | Kiểm tra module/assembly support |
| Object từ legacy module mất methods | Implicit remoting/deserialization | Trả data properties, không live object |
| <code>Get-WmiObject</code> không tồn tại | WMI v1 cmdlet bị loại | Đánh giá <code>Get-CimInstance</code> |
| <code>Get-EventLog</code> không tồn tại | Legacy cmdlet không có | Xem Get-WinEvent trên Windows |
| Registry provider không tồn tại | Unix/restricted endpoint | Xem OS/provider/policy |
| Native tool nhận sai quotes | Argument passing thay đổi | Xem version và native preference |
| Native tool nonzero nhưng CI pass | Không check LASTEXITCODE | Capture code và exit theo contract |
| Native tool báo ErrorRecord mới | Native error preference thay | Kiểm tra native error setting |
| Lệnh <code>curl</code> hành xử khác | Alias vs executable | <code>Get-Command curl -All</code> |
| <code>where</code> lọc object thay vì tìm file | Alias Where-Object | Dùng where.exe hoặc đúng cmdlet |
| Binary stdout bị đổi bytes | Text encoding khi redirect | Dùng byte-safe streams, checksum |
| File không tìm thấy trong CI | Cwd khác/PSScriptRoot khác | Dùng explicit paths, kiểm tra launcher |
| Module load ở terminal nhưng không trong CI | Profile/PSModulePath khác | Kiểm tra process với -NoProfile |
| Mapped drive biến mất | Drive mapping gắn user session | Dùng network path/identity đúng |
| HTTP request khác kết quả | HTTP/TLS/certificate stack khác | Kiểm tra endpoint và trust |
| Remote command dùng engine sai | Endpoint chạy phiên bản khác | Đo PSVersionTable ở remote |
| JSON stdout chứa dòng debug | Logging trộn vào data | Tách data stdout/diagnostics |
| Filename hoa/thường không khớp | Filesystem case-sensitive | Xác định case path thật |
| Culture đổi cách format ngày/số | OS/runtime/culture khác | Pin invariant format/schema |
| Process song song đổi PATH của nhau | Shared process env giữa runspaces | Process isolation hoặc immutable config |
| Execution policy phản ứng khác | Scope/OS/policy khác | Xem chính sách từ nguồn quản trị |
| File ký số chạy lỗi | Signing/zone/policy | Xác minh source và quyền hợp lệ |

### 31.1. Trình tự chẩn đoán theo lớp

1. **Process:** engine/version/edition thực, PSHOME và executable path?
2. **Platform:** Windows/Linux/macOS, architecture, filesystem/permission?
3. **Parser:** cú pháp mới có được engine hiểu?
4. **Modules:** module path, version, DLL dependencies và binary compatibility?
5. **Native:** executable, argv quoting và exit code?
6. **Streams:** stdout/stderr, object pipeline và binary text transforms?
7. **Files:** encoding/BOM/EOL, path casing, cwd?
8. **Schema:** CSV delimiter/TYPE, JSON depth/dates/array shape?
9. **Locale:** culture, timezone và .NET globalization?
10. **Launcher:** profile, service identity, CI runner/Task Scheduler?
11. **Security:** policy, signatures, scopes, endpoint privileges?
12. **Regression:** cùng fixtures trên engines mà hệ thống cam kết hỗ trợ?

Không chạy elevated commands hoặc sửa registry/profiles để “thử vận may”. Một diagnostic tốt giúp phân biệt **runtime, OS, parser, native tool, data và launcher**.

## 32. Tình huống tổng hợp: chuyển job báo cáo từ 5.1 sang PowerShell 7

Một Task Scheduler job trên Windows sử dụng Windows PowerShell 5.1 để đọc CSV, lấy inventory qua module cũ và gửi báo cáo cho consumer Linux. Sau khi đổi Program từ <code>powershell.exe</code> sang <code>pwsh.exe</code>:

- CSV không còn dòng <code>#TYPE</code>.
- Output encoding chuyển sang UTF-8 no BOM, khiến consumer xử lý khác.
- Native signer nhận một argument có quote khác trước.
- Inventory module chỉ dành cho .NET Framework nên không nạp trực tiếp.
- Task đôi khi báo success dù native signer trả nonzero.

### 32.1. Sơ đồ các tầng cần xử lý

~~~mermaid
flowchart TD
    A["Task Scheduler / runner"] --> B{"powershell.exe 5.1 hay pwsh.exe 7?"}
    B --> C["Startup: profile, cwd, PATH, module path"]
    C --> D["CSV reader + PowerShell transforms"]
    D --> E["Legacy inventory module"]
    E --> F["Native signer/compressor"]
    F --> G["Output writer: CSV/JSON"]
    G --> H["Linux consumer: bytes/schema/status"]
    E -.->|"Binary incompatible"| I["WinPS adapter/module thay thế"]
    F -.->|"Native argv/exit"| J["Versioned tool interface"]
    G -.->|"BOM/culture"| K["Explicit writer/schema"]
~~~

Chuyển đổi thành công không chỉ là loại bỏ parser errors. Đây là **migration hợp đồng giữa nhiều tầng**.

### 32.2. Bảy bước xử lý có kiểm soát

1. **Xác minh launcher.** Task nào gọi powershell.exe, task nào gọi pwsh.exe? Ghi engine/version, service identity, cwd, PSModulePath và profile mode.
2. **Định nghĩa output schema.** CSV header/delimiter/encoding/BOM/EOL, JSON shape và expected file path. Nếu consumer Linux cần UTF-8 no BOM, phải có writer và byte-level check đúng.
3. **Đánh giá module.** Có module native PS7 không? Nếu không, cân nhắc WinPS Compatibility hoặc adapter process 5.1 xuất JSON có schema.
4. **Thử native tool.** Dùng executable đã pin, thử args có whitespace/empty/embedded quotes. Xem <code>$PSNativeCommandArgumentPassing</code> trên PowerShell 7.3+; không thay global mode khi chỉ một tool có vấn đề.
5. **Giữ lỗi.** Capture <code>$LASTEXITCODE</code> ngay sau signer; fail nếu không đáp ứng native tool contract.
6. **So outputs thực.** Cùng fixture ở cả hai runtime, so parsed values và file bytes, checksum nếu cần. Một file nhìn giống trong editor chưa chứng minh cùng dữ liệu.
7. **Canary và rollback.** Thử trong phạm vi ít rủi ro, theo dõi job status, lỗi module, quyền và artifact; giữ cơ chế trở lại launcher đã được xác minh nếu migration không đạt.

### 32.3. Trả data thay vì COM/.NET object sống

~~~powershell
# Minh họa trong adapter có module được cấp quyền:
# $raw = Get-LegacyInventory
# [pscustomobject]@{
#     DeviceId = [string]$raw.Id
#     State    = [string]$raw.State
# } | ConvertTo-Json -Depth 4 -Compress
~~~

PowerShell 7 đọc schema JSON, không cần hiểu .NET Framework object type gốc. Tuy vậy phải kiểm tra encoding, schema version, status và không trộn debug vào stdout.

### 32.4. Khi nào không nên ép migration ngay?

Nếu module critical chưa có bản PS7 hoặc adapter an toàn, COM/GUI phụ thuộc desktop hoặc native utility có behavior chưa kiểm thử, việc tạm giữ riêng job đó trên Windows PowerShell 5.1 với kế hoạch thay dependency có thể giảm rủi ro hơn đổi engine vội. Cần cân đối security support lifecycle và rủi ro vận hành; không dùng runtime cũ vô hạn mà không có kế hoạch bảo trì.

### 32.5. Tiêu chí nghiệm thu

- Đúng engine/version đã chọn và được hỗ trợ.
- Modules/assemblies tương thích, không cấp quyền thừa.
- Native tools nhận arguments đúng, status nonzero được truyền cho scheduler.
- CSV/JSON giữ schema/encoding/BOM/EOL theo consumer.
- Job không phụ thuộc interactive profile/GUI/mapped drive cá nhân.
- Có deadline, canary tests, logs an toàn và rollback rõ.
- Automation tests chạy trên đúng các runtimes còn nằm trong phạm vi hỗ trợ.

**Kết luận tình huống:** script migration không chỉ là đổi tên executable. Nó là kiểm thử một **hợp đồng xuyên runtime, module, OS, native tool và dữ liệu**.
## 33. Thí nghiệm thực hành an toàn không cần quyền quản trị

Các thí nghiệm dưới đây dùng lệnh **chỉ đọc**, hoặc file/thư mục tạm do người học sở hữu. Chạy chúng trong shell thử nghiệm, không sửa system PATH, registry, Task Scheduler, remoting endpoints hoặc modules production. Nếu máy không có một trong hai engines, chỉ làm phần tương ứng và ghi nhận “không có runtime”, không tự cài bằng quyền quản trị chỉ để hoàn thành bài.

### 33.1. Thí nghiệm A — xác định phiên bản và edition

~~~powershell
[pscustomobject]@{
    Version = $PSVersionTable.PSVersion.ToString()
    Edition = $PSVersionTable.PSEdition
    PSHome  = $PSHOME
    PID     = $PID
}
~~~

**Câu hỏi:** nếu mở PowerShell 7 từ Windows Terminal, PSEdition có trở thành Desktop không?

**Đáp án:** không. Terminal host không quyết định engine edition; PowerShell 7 thường là <code>Core</code>, còn Windows PowerShell 5.1 là <code>Desktop</code>.

### 33.2. Thí nghiệm B — command resolution

~~~powershell
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
Get-Command pwsh.exe -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
~~~

**Kỳ vọng:** thấy những executable/aliases thực có trên máy. Nếu không có <code>pwsh.exe</code> trên PATH, không có nghĩa hệ thống đã được cài bản mới. Một alias như <code>curl</code> không phải native curl trong mọi phiên bản.

### 33.3. Thí nghiệm C — profile paths

~~~powershell
[pscustomobject]@{
    CurrentUserCurrentHost = $PROFILE.CurrentUserCurrentHost
    CurrentUserAllHosts    = $PROFILE.CurrentUserAllHosts
    PSHome                 = $PSHOME
}
~~~

**Kỳ vọng:** profile paths có thể khác khi chạy từ Windows PowerShell 5.1 và PowerShell 7. Không tạo file hoặc dot-source script profile; chỉ quan sát.

### 33.4. Thí nghiệm D — module discovery

~~~powershell
Get-Module -ListAvailable |
    Sort-Object Name, Version |
    Select-Object -First 12 Name, Version, Path
~~~

**Câu hỏi:** có module trong danh sách có đủ chứng minh module import và chạy được không?

**Đáp án:** không. Đó là discovery; binary dependencies, edition, OS, permissions và runtime vẫn phải được kiểm thử.

### 33.5. Thí nghiệm E — phát hiện PS7-only parallel parameter

~~~powershell
$cmd = Get-Command ForEach-Object -ErrorAction Stop
[pscustomobject]@{
    Version     = $PSVersionTable.PSVersion.ToString()
    HasParallel = $cmd.Parameters.ContainsKey('Parallel')
}
~~~

**Kỳ vọng:** Windows PowerShell 5.1 thông thường không có parameter mới, còn PS7 phù hợp có. Đừng chỉ nhìn số version; output này giúp xác nhận capability đang quan sát.

### 33.6. Thí nghiệm F — so null và empty (cú pháp chung)

~~~powershell
$value = ''
if ($null -eq $value) {
    Write-Output 'null'
}
else {
    Write-Output 'not null'
}
~~~

**Kỳ vọng:** empty string không phải null. Trong PS7, toán tử <code>??</code> chỉ dùng fallback khi null; script 5.1 cần cú pháp chung như ví dụ.

### 33.7. Thí nghiệm G — pipeline object không phải bảng text

~~~powershell
$result = 1..3 | ForEach-Object {
    [pscustomobject]@{ Index = $_; Square = $_ * $_ }
}

$result | ConvertTo-Json -Depth 4 -Compress
~~~

**Kỳ vọng:** JSON biểu diễn objects, không phải spacing của <code>Format-Table</code>. Test shape (array/object) khi script đi vào consumer JSON thực.

### 33.8. Thí nghiệm H — in NativePreference nếu có

~~~powershell
if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output $PSNativeCommandArgumentPassing
}
else {
    Write-Output 'Legacy native argument behavior'
}
~~~

**Kỳ vọng:** PS7.3+ hiển thị mode như Windows/Standard/Legacy tùy OS và config; 5.1 không phụ thuộc setting mới. Không đổi preference global.

### 33.9. Thí nghiệm I — native exit code trên Windows

~~~powershell
# Chỉ Windows có cmd.exe:
cmd.exe /d /c exit /b 7
$code = $LASTEXITCODE

Write-Output "Exit code: $code"
~~~

**Kỳ vọng:** numeric code 7. Nếu dùng PowerShell 7 trên Linux/macOS, thay bằng executable/process hợp platform và giữ cùng nguyên tắc capture ngay.

### 33.10. Thí nghiệm J — UTF-8 no BOM dưới .NET

~~~powershell
# Chỉ ghi vào file test riêng trong temp dir của user.
$path = Join-Path ([IO.Path]::GetTempPath()) 'pwsh-encoding-lab.txt'
$encoding = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Unicode sample', $encoding)

[byte[]]$bytes = [IO.File]::ReadAllBytes($path)

$hasBom = ($bytes.Length -ge 3 -and
    $bytes[0] -eq 239 -and
    $bytes[1] -eq 187 -and
    $bytes[2] -eq 191)

Write-Output "UTF-8 BOM: $hasBom"

# Chỉ xóa file lab nếu xác nhận do chính bạn vừa tạo.
~~~

**Kỳ vọng:** <code>False</code>, vì <code>UTF8Encoding($false)</code> không yêu cầu BOM. Nếu file này đã tồn tại trước bài lab, không dùng mẫu ghi đè; tạo tên mới trong temp dir do mình quản lý.

### 33.11. Thí nghiệm K — kiểm tra bytes thay vì text preview

~~~powershell
# Chỉ với file thử nghiệm ở mục J nếu tồn tại:
# $bytes = [IO.File]::ReadAllBytes($path)
# [BitConverter]::ToString($bytes)
~~~

**Đáp án:** bytes cho biết có BOM, NUL hoặc encoding khác mà text display không thể chứng minh. Đừng dump file có secrets ra console/log.

### 33.12. Thí nghiệm L — CSV metadata

~~~powershell
$record = [pscustomobject]@{ Name = 'alpha'; Value = 42 }
$record | ConvertTo-Csv -NoTypeInformation
~~~

**Kỳ vọng:** header và một dòng data, không có <code>#TYPE</code>. Dùng flag tường minh làm contract rõ hơn trên 5.1 và 7.x. Nếu cần lưu file, chọn encoding/delimiter riêng, không dựa vào default.

### 33.13. Thí nghiệm M — JSON nesting và depth

~~~powershell
$inputData = [pscustomobject]@{
    Settings = [pscustomobject]@{
        Connection = [pscustomobject]@{ TimeoutSeconds = 5 }
    }
}

$inputData | ConvertTo-Json -Depth 8 -Compress
~~~

**Kỳ vọng:** JSON vẫn có field <code>TimeoutSeconds</code> theo nested structure. Để kiểm tra portability, parse output trở lại và so schema trong runtime thật.

### 33.14. Thí nghiệm N — culture và timezone

~~~powershell
[pscustomobject]@{
    Culture     = (Get-Culture).Name
    Zone        = [TimeZoneInfo]::Local.Id
    UtcNow      = [DateTimeOffset]::UtcNow.ToString('o')
    PathSep     = [string][IO.Path]::PathSeparator
}
~~~

**Kỳ vọng:** culture/timezone/path separator có thể khác OS hoặc tài khoản/job, dù engine cùng version. Job machine-readable cần định dạng được chỉ định, không chỉ thông số hiển thị mặc định.

### 33.15. Thí nghiệm O — Get-WmiObject và Get-CimInstance

~~~powershell
Get-Command Get-WmiObject -ErrorAction SilentlyContinue
Get-Command Get-CimInstance -ErrorAction SilentlyContinue
~~~

**Câu hỏi:** vì sao không lấy command availability làm bằng chứng có thể query Win32_OperatingSystem trên Linux?

**Đáp án:** command tồn tại chưa chứng minh Windows WMI class/provider/backing service có trên OS. Nếu được cấp quyền, chỉ test class trên máy Windows hỗ trợ CIM.

### 33.16. Thí nghiệm P — giữ stdout tách với debug

~~~powershell
[pscustomobject]@{ Status = 'ok' } | ConvertTo-Json -Compress
[Console]::Error.WriteLine('Diagnostic example')
~~~

**Kỳ vọng:** một JSON document trên stdout và một diagnostic trên stderr. Khi chạy trong terminal cả hai có thể hiện gần nhau; nếu redirect từ caller, kiểm tra đúng stream theo script interface.

### 33.17. Thí nghiệm Q — input path có khoảng trắng

~~~powershell
$path = Join-Path ([IO.Path]::GetTempPath()) 'example file name.txt'
Write-Output $path
~~~

**Kỳ vọng:** <code>Join-Path</code> tạo một path string đúng format platform. Khi truyền cho cmdlet, dùng <code>-LiteralPath</code> hoặc argument được quote; đừng ghép lệnh native thành source string rồi <code>Invoke-Expression</code>.

### 33.18. Thí nghiệm R — kiểm tra compatibility module một cách chỉ đọc

~~~powershell
$module = Get-Module -ListAvailable |
    Select-Object -First 1 Name, Version, Path

$module
~~~

**Câu hỏi:** có nên tự <code>Import-Module -UseWindowsPowerShell</code> cho module bất kỳ trên production để “thử” không?

**Đáp án:** không. Import có thể chạy initialization code hoặc tạo session/side effects. Trong migration, kiểm thử module được phê duyệt ở môi trường thử với dữ liệu phù hợp.

### 33.19. Thí nghiệm S — noninteractive CLI và error path

~~~powershell
# Chỉ khi pwsh đã cài và CLI được phép gọi:
# pwsh -NoProfile -NonInteractive -Command 'exit 9'
# $rc = $LASTEXITCODE
# Write-Output "Child exit: $rc"
~~~

**Kỳ vọng:** launcher có thể thu child status 9. Bài lab cần xác định engine/launcher, không dùng nội dung “Error” của console làm chứng cứ thay status.

### 33.20. Thí nghiệm T — kiểm tra sự khác nhau của OS path

~~~powershell
[pscustomobject]@{
    DirectorySeparator = [string][IO.Path]::DirectorySeparatorChar
    PathSeparator      = [string][IO.Path]::PathSeparator
    TempDirectory      = [IO.Path]::GetTempPath()
}
~~~

**Kỳ vọng:** Windows và Unix-like platforms khác nhau về separators, root layout và temp paths. Các script portable cần dùng API tương thích với platform và tránh hard-code <code>C:\Temp</code> cho môi trường Linux.

### 33.21. Thí nghiệm U — nhận diện script root với file .ps1

~~~powershell
# Khi đặt trong một .ps1 file:
# Write-Output "Script root: $PSScriptRoot"
# Write-Output "Working dir: $(Get-Location)"
~~~

**Đáp án:** script root là vị trí chứa file, còn working directory là vị trí process đang làm việc. Trong interactive console, <code>$PSScriptRoot</code> có thể không có giá trị như khi đang chạy file; không xem hai biến này đồng nghĩa.

### 33.22. Thí nghiệm V — so sánh phiên bản không dùng string lexicographic

~~~powershell
$current = $PSVersionTable.PSVersion
$minimum = [version]'7.3'

[pscustomobject]@{
    CurrentVersion = $current.ToString()
    MeetsMinimum   = ($current -ge $minimum)
}
~~~

**Kỳ vọng:** version objects so theo các thành phần số, không so chuỗi kiểu <code>'7.10' &lt; '7.9'</code> theo lexicographic. Tuy vậy minimum version không thay capability/module/OS checks.
## 34. Hai mươi câu hỏi tự kiểm tra kèm đáp án

### Câu 1. Windows PowerShell 5.1 và PowerShell 7 có phải hai tên cho cùng một binary?

**Đáp án:** không. Windows PowerShell 5.1 thường dùng <code>powershell.exe</code> và .NET Framework; PowerShell 7 dùng <code>pwsh.exe</code> trên Windows, dựa trên .NET hiện đại. Cả hai có thể cài và chạy song song.

### Câu 2. Mở PowerShell 7 trong Windows Terminal có làm PSEdition thành Desktop?

**Đáp án:** không. Windows Terminal là host ứng dụng terminal; engine PowerShell 7 vẫn mang PSEdition <code>Core</code> theo cách phân loại tương ứng. Cần xem <code>$PSVersionTable</code> trong process.

### Câu 3. Cài PowerShell 7 có tự đổi Task Scheduler từ powershell.exe sang pwsh.exe?

**Đáp án:** không. Task Scheduler chạy executable đã được cấu hình. Phải cập nhật launcher có chủ đích và chỉ sau khi kiểm thử modules, encoding, native args và status.

### Câu 4. Có thể dùng cú pháp ?? trong một nhánh if false của script 5.1?

**Đáp án:** không. Windows PowerShell 5.1 parse cả file trước khi thực thi; cú pháp không được parser hiểu vẫn gây lỗi dù nhánh không chạy. Dùng cú pháp chung hoặc tách file được gọi bởi pwsh.

### Câu 5. Vì sao module có trong Get-Module -ListAvailable nhưng Import-Module vẫn lỗi?

**Đáp án:** module discovery chỉ xác nhận có file/module metadata trong search paths. DLL có thể phụ thuộc .NET Framework, Windows-only APIs, OS/architecture hoặc module version; phải test import và commands thật.

### Câu 6. -UseWindowsPowerShell có biến một .NET Framework DLL thành DLL .NET 10 không?

**Đáp án:** không. Trên Windows, cơ chế compatibility thường tạo một Windows PowerShell process và proxy/implicit remoting, nên objects có thể bị deserialize. DLL không thực thi trực tiếp trong runtime PS7 nhờ option này.

### Câu 7. Có thể gọi Get-WmiObject trên PowerShell 7 theo cách 5.1?

**Đáp án:** không mặc định. WMI v1 cmdlets như <code>Get-WmiObject</code> đã bị bỏ khỏi PS7. Cân nhắc <code>Get-CimInstance</code> với hiểu biết về types, methods, OS/provider và quyền.

### Câu 8. -Encoding UTF8 có luôn tạo cùng bytes ở 5.1 và 7?

**Đáp án:** không. Trên Windows PowerShell 5.1, <code>-Encoding UTF8</code> thường tạo BOM; PS7 hiện đại hiểu UTF8 là UTF-8 no BOM. Với byte-level contract, dùng encoding API rõ ràng và xác minh bytes.

### Câu 9. Tại sao script source PS5.1 chứa tiếng Việt có thể lỗi dù editor lưu UTF-8?

**Đáp án:** UTF-8 no BOM có thể bị Windows PowerShell 5.1 đọc theo legacy code page khi source chứa non-ASCII. Trong một số workflow cần UTF-8 có BOM cho source file chạy dưới 5.1; data files lại có contract riêng.

### Câu 10. Vì sao Export-Csv có thể khác giữa 5.1 và 7 ngay cả khi objects giống nhau?

**Đáp án:** default dòng <code>#TYPE</code> thay đổi từ PowerShell 6; encoding/culture/quote rules có thể khác. Đặt <code>-NoTypeInformation</code>, delimiter, encoding và schema theo nhu cầu.

### Câu 11. ConvertFrom-Json -AsHashtable có trong 5.1 không?

**Đáp án:** không. Option này xuất hiện từ PowerShell 6. Trên bản 7 hiện đại, behavior liên quan key casing/order còn được cải tiến. Chọn parser phù hợp version và kiểm thử JSON keys/schema.

### Câu 12. set ErrorActionPreference Stop có luôn làm native tool exit 7 bị catch?

**Đáp án:** không thể mặc định. Native exit code và PowerShell error handling có những khác biệt theo engine/settings. Bắt <code>$LASTEXITCODE</code> ngay sau native program và ánh xạ code theo contract.

### Câu 13. $LASTEXITCODE và $? có cùng kiểu giá trị?

**Đáp án:** không. <code>$LASTEXITCODE</code> thường là numeric native exit code gần nhất liên quan; <code>$?</code> là Boolean về thành công của statement/pipeline PowerShell. Không dùng chúng thay thế lẫn nhau.

### Câu 14. Vì sao lời gọi native exe nhận argument trống/nháy kép khác khi nâng lên PS7?

**Đáp án:** PowerShell 7.3 thay native argument passing, có preference <code>$PSNativeCommandArgumentPassing</code> với các modes khác nhau. Cần test executable và argv thực; arrays không tự sửa mọi trường hợp có CMD reparsing.

### Câu 15. PowerShell 7 chạy trên Linux có Registry provider HKLM: như Windows không?

**Đáp án:** không nên giả định. PowerShell 7 là cross-platform nhưng Windows registry là chức năng OS-specific. Cần kiểm tra platform/capability và permissions.

### Câu 16. Một object từ Windows PowerShell Compatibility còn methods của type gốc không?

**Đáp án:** không được giả định. Qua remoting/serialization, object có thể là deserialized representation với dữ liệu properties chứ không còn live methods. Nên xử lý operations ở đúng process và trả schema data.

### Câu 17. ForEach-Object -Parallel có bảo đảm output order đúng như input không?

**Đáp án:** không. Parallel jobs hoàn thành không nhất thiết theo thứ tự input; thêm sequence numbers và sort khi cần. Shared process environment cũng có thể gây race nếu workers sửa <code>$env:</code>.

### Câu 18. -NoProfile có tạo một process với environment hoàn toàn mới không?

**Đáp án:** không. Nó chỉ bỏ PowerShell profile startup theo quy tắc. Process còn có environment kế thừa từ launcher và module/OS policies.

### Câu 19. Script chạy đúng trên Windows PowerShell 5.1 có tự chạy được trên PowerShell 7 Linux không?

**Đáp án:** không. Có thể phụ thuộc Windows APIs, COM, registry, drive letters, executable names, case-insensitive filesystem hoặc .NET Framework assemblies. Phải xác định OS/platform contract và test đúng Linux runner.

### Câu 20. Migration được coi là thành công chỉ khi không còn lỗi đỏ trong console?

**Đáp án:** không. Cần kiểm tra engine/permissions, outputs/data schema, encoding bytes, native exit status, modules, performance, security, CI scheduler behavior và rollback. Một job trả code 0 nhưng ghi artifact sai vẫn chưa đạt yêu cầu.

## 35. Checklist trước khi triển khai script sang PowerShell 7

### 35.1. Runtime và installer

- **Biết process hiện tại là Windows PowerShell hay PowerShell 7** bằng <code>$PSVersionTable</code>, <code>$PSHOME</code> và executable path.
- **Không nhầm Windows Terminal với engine**; terminal không quyết định PowerShell version.
- **Không mặc định việc cài PS7 thay powershell.exe**; chúng thường chạy song song.
- **Pin đúng executable trong Task Scheduler/CI**, không chỉ dùng tên có thể resolve khác.
- **Chọn minimum version/LTS policy** và kiểm tra support lifecycle hiện hành.
- **Đừng kết luận mọi PowerShell 7 có cùng feature**; phân biệt 7.0, 7.3, 7.4, 7.5, 7.6.

### 35.2. Cú pháp và module

- **Tránh dùng ??, ternary, &&, ||** trong file phải parse bởi Windows PowerShell 5.1.
- **Không che cú pháp mới trong if false**; parser 5.1 vẫn thấy nó.
- **Kiểm tra Get-Command và parameter availability**, không chỉ major version.
- **Đối chiếu PSModulePath** và versions của modules trong đúng engine.
- **Không coi Get-Module -ListAvailable là test import thành công**.
- **Test DLL/.NET dependencies**, đặc biệt các modules binary từ Framework.
- **Nếu dùng -UseWindowsPowerShell, hiểu implicit remoting và object deserialization**.
- **Không assume Get-WmiObject/Add-PSSnapin/Get-EventLog còn trong PS7**.
- **Dùng platform-specific adapters cho Windows-only code** khi cần.
- **Không import module nguồn chưa tin cậy** trong privileged jobs.

### 35.3. Native commands và pipeline

- **Kiểm tra native argv có whitespace, quotes, empty strings** trên đúng engine.
- **Biết chế độ PSNativeCommandArgumentPassing trên 7.3+** và fallback Windows/Legacy.
- **Không xem --% là cách khử command injection tổng quát**.
- **Capture LASTEXITCODE ngay sau native executable** và trả code đúng cho caller.
- **Phân biệt $? (Boolean), LASTEXITCODE (numeric) và ErrorRecord/exception**.
- **Không gộp stderr vào stdout JSON** trừ khi protocol cho phép.
- **Tránh đưa binary qua text pipelines/redirections chưa kiểm chứng**.
- **Kiểm tra output schema ngoài process exit code**, không chỉ console text.
- **Không tin aliases như curl, wget, where luôn có cùng nghĩa**.
- **Pin executable path/version được quản trị**, tránh PATH hijacking.

### 35.4. Encoding, dữ liệu và hệ điều hành

- **Chỉ định UTF-8 BOM/no-BOM phù hợp với file role và consumer**.
- **Nhớ source .ps1 Unicode trên PS5.1 có thể cần BOM**.
- **Không dựa default Out-File/Set-Content/Export-Csv giữa hai engines**.
- **Dùng -NoTypeInformation** nếu CSV không được phép có #TYPE metadata.
- **Pin delimiter, newline, culture và cách serialize số/ngày**.
- **Với ConvertTo-Json, chọn Depth đủ và kiểm tra schema**.
- **Với ConvertFrom-Json, kiểm tra support AsHashtable/array shape**.
- **Không coi số ký tự UTF-16 string giống số Unicode graphemes hoặc bytes**.
- **Kiểm tra đường dẫn với whitespace, symlinks, drive letters, UNC và file casing**.
- **Dùng Join-Path/LiteralPath**, không chỉ nối string với backslash.
- **Không coi Windows registry/COM/service APIs có trên Unix**.
- **Đặt timezone/UTC contract**, đặc biệt nếu scheduler chạy khác máy.

### 35.5. Automation, quyền và migration

- **Không phụ thuộc profile tương tác** để có PATH, functions hoặc secrets.
- **Biết cwd, service account, permissions và launcher context** ở runtime đích.
- **Không tự bypass execution policy/signatures** khi script bị chặn.
- **Không coi execution policy là sandbox thay OS credentials**.
- **Nếu remoting, đo version của remote endpoint**, không chỉ client.
- **Bảo vệ host keys/credentials khi dùng SSH remoting**.
- **Tách dữ liệu và code ở boundaries**, tránh Invoke-Expression từ input.
- **Không chỉnh PSModulePath/PATH system-wide để sửa một command tạm**.
- **Thử trên đúng runtimes/platforms cam kết hỗ trợ** với fixtures hữu hạn.
- **Thử failure paths, encoding, secrets và cleanup** trong CI.
- **Có canary/rollback cho Task Scheduler và services** trước khi đổi launcher hàng loạt.
- **Theo dõi tool/module security support** để không duy trì legacy runtime vô hạn.
- **Không tuyên bố migration hoàn tất khi chỉ parser không lỗi**; yêu cầu output verification.

### 35.6. Bảy câu hỏi rà soát

1. **Đúng engine nào?** Windows PowerShell 5.1 hay PowerShell 7.x, ở đúng process/endpoint?
2. **Cú pháp có parse không?** Có code chỉ PS7 trong file cần chạy 5.1 không?
3. **Module nào thực sự chạy?** DLL, providers và permissions có tương thích không?
4. **Native process nhận gì?** Arguments/streams/exit codes có giữ nguyên contract không?
5. **Dữ liệu có đúng bytes?** BOM, EOL, JSON/CSV schema, locale và file path?
6. **Trên OS nào?** Windows-specific APIs và path có bị dùng ngoài phạm vi không?
7. **Khi lỗi/lặp/triển khai lại sẽ ra sao?** Có log, tests, rollback và quyền tối thiểu không?

**Một script đạt tiêu chí portability khi nó chạy đúng trên những môi trường được khai báo là hỗ trợ**, không phải khi nó cố chạy trên mọi PowerShell/OS mà không có ranh giới rõ.
## 36. Tài liệu chính thức và cách cập nhật kiến thức

PowerShell là phần mềm được phát hành và sửa lỗi liên tục. Với câu hỏi “PowerShell mới hiện nay là bản nào?”, “bản 7.x này có LTS không?” hoặc “tham số có được hỗ trợ trong patch mới không?”, hãy đọc tài liệu **có version cụ thể** và kiểm tra engine đang cài.

Các nguồn Microsoft Learn để tra cứu khi cần:

1. [Differences between Windows PowerShell 5.1 and PowerShell 7.x](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell?view=powershell-7.6) — phạm vi .NET, cmdlets bị bỏ, native behavior và compatibility.
2. [Migrating from Windows PowerShell 5.1 to PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/migrating-from-windows-powershell-51-to-powershell-7?view=powershell-7.5) — side-by-side, module paths và migration.
3. [PowerShell Support Lifecycle](https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle?view=powershell-7.6) — thời hạn hỗ trợ của các nhánh Stable và LTS.
4. [What's New in PowerShell 7.6](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/what-s-new-in-powershell-76) — thay đổi, phiên bản .NET và breaking changes ở nhánh 7.6.
5. [about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables?view=powershell-7.6) — các preferences liên quan native argument/error handling.
6. [about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing?view=powershell-7.6) — parser và cách truyền arguments.
7. [about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7.6) — BOM, UTF-8/UTF-16 và mặc định text I/O.
8. [Export-Csv trong Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/export-csv?view=powershell-5.1) — hành vi legacy metadata và parameters.
9. [ConvertFrom-Json trong PowerShell 7.6](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertfrom-json?view=powershell-7.6) — AsHashtable, JSON keys, arrays và version-dependent options.
10. [about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh?view=powershell-7.6) — cách gọi executable PowerShell mới và CLI options.

**Khi dùng tài liệu:** chú ý trang có thể chuyển sang phiên bản mặc định khác khi được cập nhật. Ghi nhận <code>$PSVersionTable.PSVersion</code> và <code>$PSVersionTable.PSEdition</code> trên máy thật, so với tài liệu tương ứng. Phân biệt **tính năng có trong engine** với **module được cài/được cấp phép trên máy**. Đừng suy support lifecycle từ số major version hoặc từ một blog cũ.

---

**Ghi nhớ:** **Windows PowerShell 5.1** và **PowerShell 7.x** dùng nhiều cú pháp chung nhưng **không phải cùng engine/runtime**. Windows PowerShell 5.1 chạy trên .NET Framework và thường gọi bằng <code>powershell.exe</code>; PowerShell 7 dùng .NET hiện đại, chạy đa nền tảng và gọi bằng <code>pwsh</code>/<code>pwsh.exe</code>. Chúng có thể cài song song nhưng không chia sẻ toàn bộ profiles, module paths, cmdlets hoặc native argument behavior. Những thay đổi dễ ảnh hưởng thực tế nhất nằm ở **module/.NET compatibility, PS7-only syntax, native arguments/exit status, UTF-8/BOM, JSON/CSV schema, alias resolution, OS paths và security/remoting policy**. Để viết script bền vững, hãy **chọn rõ runtime tối thiểu, kiểm tra capabilities, tách code phụ thuộc OS, dùng encoding và data schema tường minh, kiểm tra native code/streams, thử trên đúng engines và có rollback**. Tính di động không phải là “chạy được ở mọi nơi”, mà là **chạy đúng, an toàn, có thể dự đoán và kiểm chứng trên những nền tảng đã cam kết hỗ trợ**.