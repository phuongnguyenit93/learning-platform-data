# Phân biệt Windows PowerShell và PowerShell đa nền tảng

Một script `.ps1` có thể chạy đúng trong **Windows PowerShell 5.1** nhưng báo lỗi khi mở bằng **PowerShell 7+**. Ngược lại, một script sử dụng cú pháp mới của PowerShell 7 có thể không được Windows PowerShell 5.1 phân tích cú pháp, dù cả hai đều đang chạy trên cùng một máy Windows. Khi đưa script sang Linux hoặc macOS, khác biệt còn nằm ở đường dẫn, filesystem, bộ lệnh hệ điều hành, mã hóa văn bản, module và chương trình native.

Nguyên nhân là **Windows PowerShell** và **PowerShell đa nền tảng** là hai dòng sản phẩm liên quan nhưng **không đồng nhất**:

- **Windows PowerShell 5.1**: dòng PowerShell cổ điển, chỉ chạy trên Windows, dùng **.NET Framework**, thường khởi chạy bằng `powershell.exe`.
- **PowerShell 7+**: dòng PowerShell hiện đại, xây dựng trên **.NET** đa nền tảng, chạy trên Windows, Linux và macOS, khởi chạy bằng `pwsh` (trên Windows thường là `pwsh.exe`). Nó kế thừa nhiều cú pháp và cmdlet, nhưng không bảo đảm tương thích với mọi module, API hay thói quen của Windows PowerShell.

Bài thuộc chương **PowerShell** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, hướng tới việc làm chủ môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tự động hóa an toàn. Mục tiêu của bài là **nhận diện chính xác runtime đang chạy, chọn cách viết script phù hợp và kiểm chứng khả năng tương thích trên từng nền tảng**, thay vì suy luận từ biểu tượng terminal hoặc phần mở rộng `.ps1`.

## 1. Phân biệt tên gọi trước khi so sánh tính năng

Trong tài liệu kỹ thuật, ba cụm từ sau dễ bị dùng lẫn:

| Cách gọi | Ý nghĩa cần hiểu | Tránh nhầm với |
| --- | --- | --- |
| **Windows PowerShell** | Dòng PowerShell 5.1 (và các phiên bản lịch sử), gắn với Windows và .NET Framework. | Không phải tên gọi chung cho mọi PowerShell chạy trên Windows. |
| **PowerShell 7+** | Dòng PowerShell dựa trên .NET hiện đại, hỗ trợ nhiều nền tảng. | Không phải Bash, zsh hay CMD chỉ vì nó chạy trên Linux/macOS. |
| **PowerShell trên Windows** | Có thể là Windows PowerShell **hoặc** PowerShell 7+ được cài trên Windows. | Không đủ để xác định edition/runtime. |

Vì vậy, câu “đang chạy PowerShell trên Windows” **không trả lời được** ứng dụng đang dùng `.NET Framework` hay `.NET`, có hỗ trợ cú pháp PowerShell 7 hay không, và module nào thực sự hoạt động.

### 1.1. Hai executable trên Windows

Trong môi trường có cài cả hai dòng:

```powershell
# Windows PowerShell 5.1 (khi có trên máy Windows):
powershell.exe -NoProfile -Command '$PSVersionTable'

# PowerShell 7+ (nếu đã cài và nằm trong PATH):
pwsh.exe -NoProfile -Command '$PSVersionTable'
```

`-NoProfile` chỉ yêu cầu không nạp profile PowerShell theo cơ chế tương ứng. Nó **không tạo sandbox**, không thay quyền và không tắt toàn bộ chính sách bảo mật.

Nếu `pwsh.exe` không được tìm thấy, **không suy ra Windows PowerShell đã hỏng**: PowerShell 7+ thường phải được cài hoặc cung cấp riêng, theo chính sách máy và phiên bản Windows. Nếu `powershell.exe` không có trên một host Linux/macOS, đó cũng không có nghĩa `pwsh` không tồn tại.

### 1.2. Trên Linux và macOS

Khi PowerShell 7+ đã được cài đặt theo cách được hỗ trợ:

```bash
pwsh
```

Lệnh `pwsh` mở PowerShell tương tác; đây **không phải** lệnh Bash builtin. Sau khi vào PowerShell, bạn sẽ dùng cú pháp như `$PSVersionTable` thay vì cú pháp Bash để kiểm tra runtime.

Trên Linux/macOS, việc PowerShell 7+ có được cài hay không phụ thuộc môi trường; không nên mặc định máy có `pwsh` chỉ vì có terminal.

## 2. Bảng so sánh nền tảng và kiến trúc

| Tiêu chí | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| Hệ điều hành | **Windows**. | **Windows, Linux, macOS**, với ma trận bản phân phối/kiến trúc phụ thuộc phiên bản phát hành. |
| Runtime | **.NET Framework**. | **.NET** hiện đại đa nền tảng. |
| Executable chính | `powershell.exe`. | `pwsh` / `pwsh.exe`. |
| Edition thông thường | `Desktop`. | `Core`. |
| Phiên bản chính | `5.1`. | `7.x` và các nhánh tương ứng. |
| Hệ module | Module dành cho Windows PowerShell và hệ sinh thái Windows cũ. | Module tương thích PowerShell/.NET hiện đại, trong đó có nhiều module dùng chung. |
| Hỗ trợ GUI/Windows API cổ điển | Có khả năng dùng các API .NET Framework/Windows tùy môi trường. | Chỉ dùng khi module/API có bản phù hợp; tính năng Windows-only **không tự trở nên đa nền tảng**. |
| Cú pháp ngôn ngữ mới | **Không** có mọi tính năng của PowerShell 7. | Có thêm nhiều tính năng ngôn ngữ và cmdlet. |
| Mặc định encoding văn bản | Nhiều lệnh dùng mặc định lịch sử khác nhau, dễ gặp UTF-16LE/ANSI/BOM. | Thống nhất hơn theo UTF-8 trong nhiều thao tác, nhưng vẫn phải xét cmdlet và phiên bản. |
| Native command passing | Cơ chế legacy với các giới hạn quoting. | Có cải tiến, đặc biệt các chế độ native argument passing trong những phiên bản 7.x mới hơn. |
| Cài đặt trên Windows | Thường có sẵn như thành phần Windows tùy phiên bản/cấu hình. | Thường là sản phẩm được cài và cập nhật **song song**, không thay thế mặc nhiên 5.1. |
| Vòng đời cập nhật | Gắn với thành phần Windows/.NET Framework và chính sách hỗ trợ Windows. | Phát hành PowerShell/.NET theo nhánh riêng; lịch hỗ trợ cụ thể cần kiểm tra nguồn chính thức. |

Không xem bảng là lời hứa rằng **mọi** phiên bản PowerShell 7 hỗ trợ **mọi** bản Linux/macOS, hay mọi module Windows PowerShell đều chạy trong PowerShell 7 trên Windows. Khả năng hỗ trợ cụ thể phụ thuộc phiên bản, runtime, hệ điều hành và nhà phát triển module.

### 2.1. `.NET Framework` và `.NET` không phải hai tên cho một runtime

Windows PowerShell 5.1 dùng **.NET Framework**; những module được biên dịch cho framework này có thể phụ thuộc Windows Registry, Windows Management Instrumentation (WMI), COM, Windows Forms, WPF hoặc DLL chỉ có trên Windows.

PowerShell 7+ dùng **.NET** hiện đại. Runtime này có API đa nền tảng, nhưng:

- Một assembly phụ thuộc **.NET Framework** cũ có thể không load trực tiếp trong `.NET` hiện đại.
- Một API .NET có thể tồn tại nhưng chỉ được hỗ trợ trên Windows.
- Một module PowerShell có thể chỉ dùng những cmdlet/script portable và chạy tốt ở cả hai dòng.
- Một module khác có thể chạy trên Windows PowerShell 5.1, nhưng cần phiên bản mới hoặc cơ chế tương thích khi dùng PowerShell 7.

**Cùng cú pháp PowerShell không đảm bảo cùng khả năng của runtime hoặc hệ điều hành.**

## 3. Nhận diện chính xác phiên PowerShell đang chạy

Cách đầu tiên là hỏi **chính process PowerShell hiện tại**, không đoán từ cửa sổ Windows Terminal, VS Code hay prompt.

```powershell
$PSVersionTable
```

Các thuộc tính hữu ích:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.PSCompatibleVersions
```

Tập thuộc tính có thể khác giữa các phiên bản. Hai dấu hiệu thông dụng:

- Windows PowerShell 5.1: `PSVersion` thuộc nhánh `5.1`, `PSEdition` là `Desktop`.
- PowerShell 7+: `PSVersion` thuộc nhánh `7.x`, `PSEdition` là `Core`.

Ở đây **`Core` không có nghĩa “Windows Server Core”** hay “PowerShell không chạy được trên Windows”; nó là tên **edition** được dùng cho dòng PowerShell hiện đại.

### 3.1. Xem host và process

```powershell
$Host.Name
$Host.Version
[System.Diagnostics.Process]::GetCurrentProcess().ProcessName
```

`$Host` cung cấp thông tin về **PowerShell host**, ví dụ ConsoleHost hoặc host do IDE cung cấp. Host version **không đồng nhất** với engine PowerShell version. Một host có thể thay đổi cách hiển thị/nhập lệnh mà không thay ngữ nghĩa core cmdlet.

`ProcessName` cũng không đủ để kết luận mọi tính năng: một IDE/remote session có thể chứa hoặc điều khiển PowerShell theo cách riêng. Dùng `$PSVersionTable` để hỏi về **engine đang thực thi lệnh**.

### 3.2. Script chẩn đoán chỉ đọc

Mẫu sau hoạt động theo các khái niệm chung của Windows PowerShell 5.1 và PowerShell 7+:

```powershell
[pscustomobject]@{
    EngineVersion = $PSVersionTable.PSVersion.ToString()
    Edition       = [string]$PSVersionTable.PSEdition
    HostName      = $Host.Name
    ProcessName   = [System.Diagnostics.Process]::GetCurrentProcess().ProcessName
    ModulePath    = $env:PSModulePath
}
```

Đây là object để quan sát, **không thay cấu hình**. `ModulePath` có thể chứa tên người dùng, thư mục ứng dụng hoặc đường dẫn tổ chức; **không đăng nguyên kết quả lên kênh công khai** nếu chưa loại bỏ thông tin riêng tư.

### 3.3. Không dùng `$PSVersionTable.PSVersion -eq '7'` một cách tùy tiện

`PSVersion` là đối tượng phiên bản có major/minor/patch. Nếu cần quyết định theo tính năng, nên kiểm tra:

```powershell
if ($PSVersionTable.PSVersion.Major -ge 7) {
    'PowerShell 7+ engine'
}
else {
    'Older engine'
}
```

Nhưng **đủ phiên bản chưa có nghĩa đủ API hay module**. Một module chỉ có trên Windows vẫn có thể thiếu trong PowerShell 7 Linux; một executable có thể chưa được cài dù PowerShell 7 đã sẵn sàng.

**Kiểm tra phiên bản để kiểm soát cú pháp**, còn kiểm tra **nền tảng và command/module thực tế** để kiểm soát tính năng phụ thuộc môi trường.

## 4. Phân biệt engine, host, terminal và hệ điều hành

Bốn lớp thường bị nhập làm một:

```mermaid
flowchart TD
    T["Ứng dụng terminal<br/>Windows Terminal / terminal Linux / VS Code"] --> H["Host PowerShell"]
    H --> E["PowerShell engine<br/>5.1 Desktop hoặc 7+ Core"]
    E --> R["Runtime .NET tương ứng"]
    R --> O["Hệ điều hành và thư viện hệ thống"]
    E --> M["Module / cmdlet / script"]
    E --> N["Native executables"]
```

- **Terminal** nhận phím và hiển thị ký tự.
- **Host** cung cấp giao diện tương tác/đường kết nối với engine.
- **Engine** phân tích cú pháp PowerShell, thực thi cmdlet/function/script.
- **Runtime** và **OS** quyết định những API thực sự có.
- **Module** và **native executable** quyết định những command cụ thể được phép dùng.

Do đó, mở Windows Terminal không khiến `powershell.exe` tự biến thành `pwsh`. Một profile của VS Code có thể khởi động engine khác so với terminal bình thường. Và dùng `pwsh` trên Linux không khiến `reg.exe` hay Windows Registry xuất hiện.

### 4.1. Phần mở rộng `.ps1` không tự khai báo phiên bản

Hai file cùng đuôi `.ps1` có thể yêu cầu những runtime khác nhau. PowerShell quyết định khả năng parse theo **phiên engine thực sự chạy file**. Khi thiết kế dự án, nên ghi rõ yêu cầu phiên bản và hệ điều hành trong tài liệu/CI.

Ví dụ phần đầu script:

```powershell
#requires -Version 7.0
```

Dòng này đưa ra yêu cầu **phiên bản PowerShell tối thiểu**. Nếu script có cú pháp chỉ PowerShell 7 hiểu, Windows PowerShell 5.1 **không thể chạy script đó** chỉ bằng cách thêm một biến môi trường.

**Version requirement không kiểm tra tất cả dependency**. Script PowerShell 7 vẫn có thể cần Windows, một module riêng hoặc native executable khác.

## 5. Hai dòng PowerShell có thể cùng tồn tại trên Windows

Trên nhiều máy Windows, `powershell.exe` 5.1 và `pwsh.exe` 7+ được cài **song song**. Việc cài PowerShell 7 thường không thay thế toàn bộ Windows PowerShell 5.1 vì một số công cụ quản trị cũ vẫn phụ thuộc Windows PowerShell.

### 5.1. Kiểm tra executable thực được gọi

Trong PowerShell:

```powershell
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
Get-Command pwsh.exe -All -ErrorAction SilentlyContinue
```

Trong CMD:

```bat
where powershell
where pwsh
```

Nếu không tìm thấy một executable, có thể là:

- Chương trình chưa được cài.
- Thư mục chứa executable chưa được thêm vào `PATH`.
- Có cấu hình launcher/permission riêng.
- Bạn đang ở hệ điều hành không hỗ trợ executable đó.

**Không chỉnh `PATH` toàn hệ thống trước khi hiểu nguyên nhân.** Một số công cụ được cài nhưng không đưa vào `PATH`; khi đó cần kiểm tra đường dẫn cài đặt tin cậy theo chính sách máy.

### 5.2. Hai profile và hai hệ module không hoàn toàn giống nhau

Trong từng engine, đọc:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$env:PSModulePath
```

Windows PowerShell và PowerShell 7+ thường có **đường dẫn profile khác nhau**, ví dụ ở thư mục `Documents\WindowsPowerShell` so với `Documents\PowerShell` trên Windows theo cấu hình mặc định. Trên Linux/macOS, PowerShell 7+ còn có đường dẫn profile khác.

Đường dẫn thực phụ thuộc hệ, host, chuyển hướng thư mục Documents và thiết lập người dùng. **Không hardcode** một path profile nếu PowerShell có sẵn `$PROFILE`.

Một alias/function chỉ nằm trong profile Windows PowerShell 5.1 **không chắc xuất hiện** trong profile PowerShell 7 và ngược lại. `PSModulePath` cũng khác, nên một module có sẵn ở engine A chưa chắc được tìm thấy ở engine B.

### 5.3. Kiểm tra profile mà không thực thi file

```powershell
Get-Help about_Profiles
Test-Path -LiteralPath $PROFILE
```

Nếu cần xác nhận nội dung một profile đáng tin:

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

Đọc nội dung vẫn có thể làm lộ path, hostname hoặc secret được cấu hình sai. **Không chia sẻ nguyên file profile** lên nơi công khai. Cũng không dot-source profile của engine khác chỉ để “lấy lại alias”: đó là **thực thi mã** và có thể không tương thích runtime.

## 6. Sự khác nhau giữa cú pháp PowerShell 5.1 và 7+

Một lượng lớn cú pháp cơ bản được dùng chung: biến `$name`, array `@(...)`, hashtable `@{...}`, pipeline `|`, `if`, `foreach`, function, `try/catch`, `Get-ChildItem`, `Where-Object`, `Select-Object`.

Ví dụ tương thích về mặt ngôn ngữ:

```powershell
$names = @('alpha', 'beta', 'gamma')

$names |
    Where-Object { $_ -like 'b*' } |
    ForEach-Object { $_.ToUpperInvariant() }
```

Nhưng PowerShell 7+ bổ sung những tính năng **Windows PowerShell 5.1 không phân tích được hoặc không có cùng API**.

### 6.1. Toán tử null-coalescing `??`

Trong PowerShell 7+:

```powershell
$value = $null
$result = $value ?? 'fallback'
$result
```

`??` lấy vế phải khi vế trái là `$null`. Windows PowerShell 5.1 **không có toán tử này**, nên có thể báo **parser error** trước khi script kịp chạy một nhánh `if` bảo vệ.

Cách dùng được trong Windows PowerShell 5.1 và PowerShell 7+:

```powershell
$value = $null

if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

**Bài học:** nếu cần hỗ trợ engine cũ, đừng đặt cú pháp mới trong cùng file mà engine cũ phải parse. Kiểm tra phiên bản **trong runtime** không giải quyết một script đã lỗi ngay ở bước parse.

### 6.2. Toán tử điều kiện và truy cập null

PowerShell 7+ có thêm các cú pháp như **ternary** và null-related operators theo từng phiên bản. Windows PowerShell 5.1 không hỗ trợ cùng tập toán tử đó. Đối với script đa phiên bản, **kiểm tra bản tối thiểu và cách parser hoạt động** trước khi chọn cú pháp mới.

Nếu cần minh họa hành vi phức tạp nhưng hỗ trợ 5.1, dùng `if`/`else` và kiểm tra `$null` tường minh thường dễ kiểm thử hơn.

### 6.3. `ForEach-Object -Parallel`

PowerShell 7 giới thiệu khả năng xử lý pipeline song song bằng `ForEach-Object -Parallel` trong những phiên bản hỗ trợ:

```powershell
# Chi danh cho PowerShell 7+; khong co trong Windows PowerShell 5.1.
1..3 | ForEach-Object -Parallel {
    "Item: $_"
}
```

Tính năng này có overhead, cơ chế truyền biến, runspaces và giới hạn concurrency cần hiểu; **không đơn giản tương đương** `&` của Bash hoặc `Start-Job`.

Nếu script cần chạy trên 5.1, phải chọn một cách thực hiện khác theo yêu cầu (ví dụ tuần tự hoặc job API tương ứng). Không viết một code path `-Parallel` rồi mong 5.1 tự bỏ qua tham số lạ.

### 6.4. Cmdlet có thể khác tham số dù trùng tên

Ngay cả khi cùng tồn tại `Get-ChildItem`, `ConvertFrom-Json`, `Join-Path` hay `Invoke-WebRequest`, **parameter sets và hành vi** có thể thay đổi giữa engine/module versions.

Đừng dựa vào một bài viết cho PowerShell 7 để mặc định Windows PowerShell 5.1 có cùng tham số. Kiểm tra trực tiếp:

```powershell
Get-Command ConvertFrom-Json -Syntax
Get-Help ConvertFrom-Json -Parameter *
```

Một tham số không có trên phiên bản cũ thường không được runtime “bỏ qua”; nó có thể gây lỗi parameter binding.

## 7. Module tương thích PowerShell không đồng nghĩa với module đa nền tảng

Mỗi module có thể gồm **script code**, **compiled cmdlets**, assembly .NET và dependency native/OS. Khả năng dùng chung phụ thuộc **toàn bộ dependency**, không chỉ file đuôi `.psm1`.

### 7.1. Phân loại module theo phụ thuộc

| Nhóm module | Windows PowerShell 5.1 | PowerShell 7 trên Windows | PowerShell 7 trên Linux/macOS |
| --- | --- | --- | --- |
| Chỉ dùng cmdlet và cú pháp chung, không phụ thuộc OS | Có khả năng phù hợp. | Có khả năng phù hợp. | Có khả năng phù hợp. |
| Compiled module chỉ dành cho .NET Framework | Có thể hoạt động nếu đúng version. | Có thể cần bản module .NET mới hoặc tương thích đặc biệt. | Thường không phù hợp nguyên trạng. |
| Module gọi Windows Registry/WMI/COM/API Win32 | Có thể phù hợp. | Tùy module/API, vẫn **Windows-only**. | Thường thiếu API tương ứng. |
| Module cho Linux/macOS native tooling | Thường không phải mục tiêu. | Có thể thiếu executable/tool tương ứng. | Tùy bản phân phối, thư viện và quyền. |
| Module hỗ trợ rõ PowerShell 7 cross-platform | Còn tùy yêu cầu version/module. | Có thể hoạt động. | Có thể hoạt động trên OS được module hỗ trợ. |

Bảng là **cách phân tích dependency**, không phải danh sách chứng nhận module cụ thể.

### 7.2. Tìm module thật trong từng engine

```powershell
Get-Module -ListAvailable |
    Select-Object -First 20 Name, Version, Path

Get-Module |
    Select-Object Name, Version
```

`Get-Module` không tham số thường cho biết **module đã nạp**; `-ListAvailable` tra những module có thể được tìm thấy theo cấu hình hiện hành. Nếu thiếu module, cần kiểm tra đường dẫn và version, **không tự cài từ Internet vào máy dùng chung**.

### 7.3. Manifest và `CompatiblePSEditions`

Một số module PowerShell khai báo metadata trong module manifest, chẳng hạn engine version hoặc các edition tương thích. Có thể dùng:

```powershell
# Chi chay neu module tin cay va da duoc cai.
# Test-ModuleManifest -Path 'C:\Path\To\Module.psd1'
```

**Metadata là một tín hiệu hữu ích nhưng không tự đảm bảo runtime compatibility.** Module có thể khai báo edition phù hợp nhưng vẫn phụ thuộc native executable, DLL hoặc OS-specific API. Một module không khai báo metadata cũng không tự chứng minh không chạy được.

### 7.4. Tương thích Windows PowerShell trong PowerShell 7 trên Windows

Một số phiên bản PowerShell 7 trên Windows cung cấp cơ chế **Windows PowerShell Compatibility** để dùng một số module Windows PowerShell thông qua **session tương thích** (thường liên quan đến Windows PowerShell 5.1). Trong các trường hợp hỗ trợ, có thể có tham số như:

```powershell
# CHI MINH HOA; dung khi module, OS va cau hinh ho tro.
# Import-Module -Name SomeWindowsOnlyModule -UseWindowsPowerShell
```

Điều quan trọng:

- Đây **không phải** cách chạy module .NET Framework trực tiếp trong runtime .NET của PowerShell 7.
- Một session/proxy layer có thể **serialize/deserialize** đối tượng; đối tượng trả về có thể không còn cùng method và kiểu mạnh như khi chạy trong 5.1.
- Không phải module nào cũng được hỗ trợ, đặc biệt với UI, interactive prompts hoặc object có dependency khó tuần tự hóa.
- Cơ chế này gắn với **Windows**, không làm module Windows-only hoạt động trực tiếp trên Linux/macOS.
- Cần kiểm tra version, policy, remoting và quyền của máy; không áp dụng máy móc cho mọi module.

Nếu nhiệm vụ phụ thuộc một module quản trị Windows cũ, đôi khi **chạy riêng bước đó bằng Windows PowerShell 5.1 trên host phù hợp** dễ kiểm soát hơn cố import xuyên engine.

## 8. API Windows-only: Registry, COM, WMI, GUI và native DLL

Một script có thể “viết bằng PowerShell” nhưng bên trong dùng tài nguyên chỉ tồn tại trên Windows:

- Registry provider (`HKLM:`, `HKCU:`) và Windows registry APIs.
- COM automation (`New-Object -ComObject ...`) của các thành phần Windows có liên quan.
- WMI/management interfaces, module quản trị Windows.
- Windows services/Event Log với API Windows riêng.
- Windows Forms, WPF, Windows UI automation hoặc tương tác desktop.
- DLL, executable `.exe`, `.bat`, `.cmd` chỉ tồn tại trên Windows.
- Đường dẫn Windows cụ thể và chính sách tài khoản/ACL.

**PowerShell 7 trên Linux/macOS không tự cung cấp những thành phần này.** Trên Windows, PowerShell 7 vẫn có thể gọi nhiều Windows APIs nhưng phải dùng bản/module tương thích với .NET hiện đại.

### 8.1. `HKLM:` không phải filesystem path

Trên Windows với Registry provider thích hợp, có thể có:

```powershell
Get-PSDrive
```

Các drive như `HKLM:`/`HKCU:` là **PowerShell provider drives**, không phải ổ đĩa vật lý của filesystem. Trên Linux/macOS, chúng thường không có vì Windows Registry không tồn tại.

Đoạn sau **chỉ đọc** và kiểm tra trước:

```powershell
$registryDrive = Get-PSDrive -Name HKLM -ErrorAction SilentlyContinue

if ($null -ne $registryDrive) {
    'Registry provider is available in this session'
}
else {
    'Registry drive is not available'
}
```

Không đọc hoặc ghi registry chỉ vì một script có thể phát hiện `HKLM:`. Quyền và tính hợp lệ của path/giá trị phải được kiểm tra riêng.

### 8.2. Có command không có nghĩa sử dụng được

Một lệnh hoặc module có thể xuất hiện trong `Get-Command` nhưng khi gọi thật vẫn thất bại do:

- Không đủ quyền.
- Dependency native không được cài.
- Hệ điều hành không hỗ trợ API.
- Remote target chưa cấu hình.
- Runtime không tương thích với assembly.
- Profile/module autoload thay command discovery.

Trước khi lập trình, kiểm tra cả **command availability** và **hợp đồng vận hành** của tác vụ.

## 9. Đường dẫn và filesystem: khác biệt xuyên nền tảng quan trọng

Trên Windows, nhiều đường dẫn quen thuộc có ổ đĩa và dấu gạch chéo ngược:

```text
C:\Users\Example\Documents\report.txt
```

Trên Linux/macOS, đường dẫn thông thường có dạng:

```text
/home/example/reports/report.txt
```

hoặc:

```text
/Users/example/reports/report.txt
```

Các đường dẫn trên **chỉ minh họa**, không đảm bảo tồn tại trên máy học.

### 9.1. Đừng ghép path bằng dấu `\` cứng

Không portable:

```powershell
$path = "$HOME\reports\summary.json"
```

Trên Windows, chuỗi có thể tạo path như mong muốn, nhưng với môi trường khác cần tránh dựa vào biểu diễn dấu phân cách.

Ưu tiên:

```powershell
$reportsDir = Join-Path -Path $HOME -ChildPath 'reports'
$outputPath = Join-Path -Path $reportsDir -ChildPath 'summary.json'
```

`Join-Path` xử lý theo provider và nền tảng phù hợp. Tuy nhiên, nó không tự tạo thư mục, không kiểm tra quyền và không bảo đảm path an toàn.

### 9.2. `-Path` và `-LiteralPath`

Các cmdlet như `Get-Item` hỗ trợ hai dạng tham số với ý nghĩa khác nhau:

```powershell
Get-Item -LiteralPath '.'
```

`-LiteralPath` tránh PowerShell provider diễn giải wildcard trong tên file. Điều này quan trọng với tên như `report[1].txt`, `data*.csv` hoặc đầu vào chưa được chuẩn hóa.

Quote một chuỗi **không đồng nghĩa** mọi cmdlet sẽ bỏ wildcard expansion cho tham số `-Path`. Luôn đọc help của cmdlet đích.

### 9.3. Case sensitivity của filesystem

Trên nhiều cấu hình Windows, filesystem xử lý tên file **không phân biệt hoa/thường** theo mặc định; Linux thường **phân biệt**. macOS có thể dùng volume case-insensitive hoặc case-sensitive tùy cấu hình.

Vì vậy:

```powershell
Test-Path -LiteralPath './Readme.txt'
```

và:

```powershell
Test-Path -LiteralPath './README.txt'
```

có thể cho kết quả khác nhau giữa hệ, tùy tên thật và filesystem. Đừng dựa vào thói quen Windows “gõ khác chữ hoa vẫn mở được”.

### 9.4. Path separator trong biến `PATH`

Trên Windows, danh sách thư mục trong `Path` thường phân cách bằng `;`. Trên Linux/macOS là `:`. Trong PowerShell đa nền tảng, nên dùng:

```powershell
[System.IO.Path]::PathSeparator
```

thay vì hardcode dấu `;` cho mọi hệ. Còn dấu phân cách thư mục trong path là một khái niệm khác:

```powershell
[System.IO.Path]::DirectorySeparatorChar
```

**Không nhầm `PathSeparator` (giữa các entry PATH) với `DirectorySeparatorChar` (giữa các thành phần đường dẫn).**

## 10. Environment variables: PowerShell đa nền tảng, nhưng nguồn lưu khác nhau

PowerShell ở cả hai dòng thường hỗ trợ truy cập biến môi trường của **process hiện tại** qua:

```powershell
$env:PATH
$env:TEMP
```

Nhưng `TEMP` thường có trên Windows, có thể không có ở Linux/macOS; biến `HOME`, `USER`, `TMPDIR` lại phụ thuộc launcher và hệ điều hành.

Một cách portable hơn để lấy thư mục tạm do runtime cung cấp:

```powershell
[System.IO.Path]::GetTempPath()
```

### 10.1. Process, User, Machine không tương đương ở mọi hệ

Trên Windows, .NET `System.Environment` có các target như `Process`, `User`, `Machine` để đọc/ghi thông tin môi trường và cấu hình bền vững theo cơ chế Windows. Trên Linux/macOS, việc sử dụng `User`/`Machine` theo API .NET **không có cùng semantics registry persistence**.

Vì vậy, đoạn:

```powershell
[Environment]::SetEnvironmentVariable('DEMO', 'x', 'User')
```

**không được coi là kỹ thuật đa nền tảng để lưu biến vĩnh viễn cho mọi phiên đăng nhập**. Trên Windows đây còn là một thay đổi bền vững có tác động đến các process mới và cần quyền/phạm vi phù hợp; **không chạy để thử** trên máy đang dùng.

Nếu chỉ cần giá trị cho script hiện tại và child:

```powershell
$env:DEMO_MODE = 'test'
```

đó là thay đổi **Process**. Một process khác đã mở không tự được cập nhật.

### 10.2. Biến môi trường và chữ hoa/thường

Trên Windows, tên environment variables nhìn chung được xử lý **không phân biệt hoa/thường**. Trên Linux/macOS, tên môi trường thường **phân biệt**, nên `PATH` và `Path` có thể là hai tên khác nhau theo quy tắc OS.

Vì vậy, khi viết script PowerShell chạy trên Unix, dùng đúng tên biến mà chương trình native mong đợi:

```powershell
$env:PATH
```

Đừng áp dụng thói quen Windows `$env:Path` cho mọi OS khi dữ liệu sẽ được truyền tới executable Unix.

### 10.3. Không xuất toàn bộ environment ra log

```powershell
Get-ChildItem Env:
```

là lệnh khám phá hữu ích, nhưng có thể in token, endpoint nội bộ, đường dẫn riêng tư và credential cấu hình sai. Trong CI, chỉ ghi **tên biến cần chẩn đoán** hoặc giá trị đã che bớt, không dump toàn bộ vào artifact công khai.

## 11. Encoding: khác biệt gây lỗi âm thầm khi chuyển script và dữ liệu

Windows PowerShell 5.1 và PowerShell 7+ có lịch sử mặc định **text encoding khác nhau**. Đây là nguyên nhân phổ biến của lỗi tiếng Việt, JSON/CSV bị sai ký tự, script không đọc được hoặc pipeline native nhận byte không mong đợi.

### 11.1. Một vài khác biệt cốt lõi

| Tình huống | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| `Out-File`/redirection `>` mặc định | Thường tạo **UTF-16LE có BOM** theo hành vi lịch sử. | Thường dùng **UTF-8 không BOM**, với chi tiết native byte redirection còn phụ thuộc phiên bản. |
| `Set-Content` khi tạo file mới | Có mặc định lịch sử phụ thuộc encoding/code page, không nên giả định UTF-8 không BOM. | Thường mặc định **UTF-8 không BOM**. |
| `-Encoding utf8` | Có thể tạo **UTF-8 có BOM** trong Windows PowerShell 5.1. | Thường dùng UTF-8 không BOM trong các bản 7+ hiện đại. |
| Đọc file thiếu BOM | Có thể chịu ảnh hưởng encoding mặc định/ANSI tùy cmdlet/ngữ cảnh. | Thường ưu tiên UTF-8. |
| Native process stdout/stderr | Có quá trình giải mã text và phụ thuộc console encoding. | Có thay đổi theo phiên bản và cách redirection; không coi mọi pipe là byte-transparent. |

Bảng mô tả **xu hướng quan trọng** chứ không thay thế tài liệu của từng cmdlet/version. Cùng tên `-Encoding utf8` **không đảm bảo cùng byte đầu ra** trong mọi thế hệ PowerShell.

### 11.2. Ví dụ: vì sao BOM quan trọng?

Một file UTF-8 có BOM bắt đầu bằng một chuỗi byte đặc biệt. Một số công cụ Unix hoặc chương trình đọc định dạng dòng lệnh có thể không xử lý BOM ở vị trí đầu file như bạn mong muốn.

Đối với script cần chạy trực tiếp theo shebang trên Unix, một BOM đứng trước `#!` có thể khiến kernel không nhận shebang như hai byte đầu tiên. Vì vậy, dự án đa nền tảng thường thống nhất **UTF-8** và quyết định rõ **có/không BOM**, thay vì dựa vào default của editor/PowerShell.

**Riêng file mã `.ps1`:** Windows PowerShell 5.1 có thể diễn giải file UTF-8 **không BOM** chứa ký tự non-ASCII theo code page của hệ thống, dẫn đến sai chữ tiếng Việt. Khi cần chạy `.ps1` có Unicode bằng 5.1, phải chọn encoding nguồn mà engine nhận diện đúng (UTF-8 **có BOM** thường hữu ích); còn file script có **Unix shebang thực thi trực tiếp** lại cần `#!` đứng đầu byte stream. Hai yêu cầu đó có thể xung đột, nên kiểm thử từng entry-point và chọn phương án phân phối rõ ràng, không đổi BOM hàng loạt theo phỏng đoán.

### 11.3. Ghi UTF-8 không BOM bằng .NET có chủ đích

Ví dụ sau dùng **thư mục tạm do chính bài thử tạo**. Nó viết một file ngắn, đọc lại rồi xóa; không sửa file cấu hình thật:

```powershell
$demoDir = Join-Path -Path ([IO.Path]::GetTempPath()) `
                     -ChildPath ([Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $file = Join-Path -Path $demoDir -ChildPath 'demo.txt'
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)

    [IO.File]::WriteAllText(
        $file,
        'Xin chào PowerShell',
        $utf8NoBom
    )

    $bytes = [IO.File]::ReadAllBytes($file)
    $decoded = [Text.Encoding]::UTF8.GetString($bytes)

    "Read back: $decoded"
    "Byte count: $($bytes.Length)"
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

Đoạn này minh họa API .NET chung được dùng ở các runtime tương ứng, nhưng vẫn phải kiểm tra **quyền ghi thư mục tạm**. `finally` dọn sau khi thực hiện thông thường; nếu process bị buộc kết thúc hoặc host lỗi, file tạm có thể còn.

**Không sửa file thật bằng `WriteAllText` mà không có backup:** phương thức có thể tạo hoặc ghi đè path đích. File kết quả cũng không tự bảo đảm được ghi bền vững sau mất điện.

### 11.4. Line endings và công cụ ngoài

Windows thường dùng CRLF (`\r\n`), Linux/macOS thường dùng LF (`\n`) trong nhiều file text. Công cụ đa nền tảng nên:

- Chọn encoding và newline policy rõ ràng.
- Không parse output chỉ bằng `-split "\r\n"` nếu dữ liệu có thể dùng LF.
- Tránh thay đổi line endings hàng loạt trong repository khi không cần.
- Kiểm thử các file có tiếng Việt, ký tự Unicode và tên đường dẫn chứa dấu cách.
- Tránh dùng `Format-Table` hoặc pipeline format để tạo file dữ liệu máy đọc được.

## 12. Native commands: cùng PowerShell, nhưng chương trình đích có thể khác

PowerShell 7 chạy trên Linux không tự tạo các executable Windows như `reg.exe`, `taskkill.exe` hoặc `cmd.exe`. Tương tự, Windows PowerShell 5.1 không có sẵn những công cụ Unix như `grep` hoặc `sed` trừ khi môi trường đã cài riêng.

### 12.1. Kiểm tra lệnh trước khi gọi

```powershell
$git = Get-Command git -CommandType Application `
    -ErrorAction SilentlyContinue

if ($null -eq $git) {
    'Git executable was not found'
}
else {
    "Git resolved to: $($git.Source)"
}
```

Dòng trên **chỉ tìm command**, chưa chạy `git`. Nếu bạn có nhiều bản Git trong `PATH`, cần xem `Get-Command git -All` và xác minh bản dự kiến.

**Không dựa vào tên `git` để chứng minh có executable đúng version hoặc đáng tin.**

### 12.2. PowerShell pipeline đối tượng khác native stdout

```powershell
Get-ChildItem -LiteralPath . |
    Select-Object Name, FullName
```

Cmdlet phát **object**. Nhưng một native executable thường phát dữ liệu qua **stdout/stderr dạng byte/text**, được PowerShell chuyển vào pipeline theo quy tắc engine/encoding.

Nếu chạy:

```powershell
# Chi khi executable da cai.
# & $git.Source '--version'
```

kết quả hiển thị thường là text. **Không tự giả định** output native có property `Version` như một object PowerShell.

Nếu native hỗ trợ JSON/machine-readable output, nên ưu tiên và parse rõ ràng, đồng thời kiểm tra **exit status** và độ đầy đủ của dữ liệu trước khi dùng.

### 12.3. Truyền đối số: 5.1 và 7+ có thể khác trong trường hợp biên

Một lời gọi PowerShell:

```powershell
$arguments = @('--input', 'file with spaces.txt')
# & $exe @arguments
```

dùng **array splatting** giúp tách ý định từng đối số. Tuy nhiên, native arguments trên Windows trải qua việc dựng command line và cách ứng dụng đích parse.

PowerShell 7.3+ có những cải tiến và preference như `$PSNativeCommandArgumentPassing` với chế độ phù hợp, giúp xử lý các trường hợp như **đối số rỗng và dấu nháy lồng nhau** khác so với cơ chế legacy của Windows PowerShell 5.1.

Không khẳng định một snippet phức tạp truyền **argv giống hệt** ở 5.1 và mọi phiên bản 7. Với CLI có đối số khó, test trực tiếp trên các engine/OS cần hỗ trợ.

### 12.4. `--%` không phải giải pháp portable

Windows PowerShell có **stop-parsing token `--%`** trong một số ngữ cảnh gọi native trên Windows. Đây không phải cú pháp chung cho mọi chương trình/shell và có các giới hạn (đặc biệt cách mở rộng biến và ranh giới dòng).

Đừng dùng `--%` làm phương pháp chuẩn của script cần chạy trên Linux/macOS. Ưu tiên:

- Tách executable path và arguments.
- Dùng array splatting.
- Đọc help của native command và kiểm tra cách nó parse argv.
- Tránh `Invoke-Expression` với chuỗi chứa dữ liệu chưa tin cậy.
- Test trên engine và nền tảng đích.

### 12.5. PowerShell gọi CMD không giống PowerShell gọi Bash

Trên Windows:

```powershell
& $env:ComSpec /d /c 'echo One&echo Two'
```

Bản thân PowerShell gọi **CMD con**; chuỗi sau `/c` được CMD parse, trong đó `&` nối các lệnh CMD.

Trên Unix:

```powershell
# Chi neu bash duoc cai.
# & bash -c 'printf "%s\n" hello'
```

Bash sẽ dùng parser Bash để xử lý chuỗi `-c`. **Không coi các ký tự `&`, `|`, `$`, `%`, `^`, backtick và dấu nháy là tương đương giữa PowerShell/CMD/Bash**.

## 13. Exit status và lỗi giữa PowerShell 5.1 và 7+

Hai dòng PowerShell đều có các khái niệm:

- `$?`: trạng thái thành công theo ngữ cảnh của PowerShell command/pipeline gần nhất.
- `$LASTEXITCODE`: mã thoát của native executable gần nhất theo quy tắc engine.
- `try/catch`, `throw`: xử lý **terminating errors**.
- `-ErrorAction Stop`: yêu cầu một số lỗi cmdlet trở thành terminating để catch.

### 13.1. Mã thoát native phải được lưu ngay

Ví dụ chỉ dành cho Windows có CMD:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$nativeStatus = $LASTEXITCODE

if ($nativeStatus -ne 0) {
    "Native process returned: $nativeStatus"
}
```

Một lệnh PowerShell khác chạy sau đó có thể thay `$?`, và một lệnh native khác có thể thay `$LASTEXITCODE`. Vì thế phải **thu status sát lời gọi** cần kiểm tra.

### 13.2. `try/catch` không mặc định bắt mọi native nonzero

```powershell
try {
    & $env:ComSpec /d /c 'exit /b 7'
    'Native command returned'
}
catch {
    'Caught a terminating error'
}
```

Trên nhiều môi trường, native exit `7` **không tự tạo terminating exception**. PowerShell mới có những preference/cơ chế bổ sung để xử lý native errors, nhưng default và tính khả dụng phụ thuộc version. Mẫu rõ ràng cho script đa phiên bản:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Native command failed: $code"
}
```

Với cmdlet:

```powershell
try {
    Get-Item -LiteralPath '.\file-not-found.txt' `
        -ErrorAction Stop |
        Out-Null
}
catch {
    "Cmdlet error: $($_.Exception.Message)"
}
```

Ví dụ này giả định file không tồn tại. Hai dạng lỗi **không nên gộp chung** thành logic “chỉ cần `catch` cho mọi command”.

### 13.3. `$?` có khác biệt theo ngữ cảnh và version

Lịch sử PowerShell có một số chi tiết khác nhau về `$?` khi dùng **subexpression**, pipeline, grouping hoặc native commands. Đối với logic nghiệp vụ cần ổn định:

- Dùng `-ErrorAction Stop`/`try/catch` cho cmdlet có lỗi phù hợp.
- Dùng `$LASTEXITCODE` cho native process khi cần mã số.
- Lưu kết quả **ngay sau lệnh cần kiểm tra**.
- Không dựa vào `$?` sau một câu `Write-Output` hay lệnh hiển thị khác để xác minh lệnh trước đó.
- Viết test để xác nhận hành vi trên Windows PowerShell 5.1 và PowerShell 7+ nếu phải hỗ trợ cả hai.

## 14. Execution policy: chủ yếu là chính sách Windows, không phải sandbox

Trên Windows, PowerShell có **execution policies** theo các phạm vi như MachinePolicy, UserPolicy, Process, CurrentUser và LocalMachine. Có thể chỉ đọc:

```powershell
Get-ExecutionPolicy -List
```

Các chính sách có thể ảnh hưởng việc chạy `.ps1` trên máy Windows. Nhưng:

- **Execution policy không phải ranh giới bảo mật đầy đủ**, không ngăn được mọi cách thực thi mã.
- Chính sách có thể do tổ chức quản lý, khác nhau giữa engine/host/phạm vi.
- PowerShell 7+ trên Linux/macOS **không có cùng cách thực thi chính sách Windows Registry**; không áp dụng máy móc câu lệnh `Set-ExecutionPolicy` của Windows.
- `-NoProfile` không có nghĩa tự động bypass execution policy hoặc quyền hệ điều hành.
- Một script được phép chạy vẫn có thể độc hại; phải kiểm tra nguồn và code.

**Không tự sửa Machine execution policy hoặc đề xuất lách Group Policy** chỉ để chạy ví dụ. Nếu script bị chặn, kiểm tra trust, chữ ký và chính sách tổ chức trước.

## 15. Quản trị hệ điều hành: không phải cmdlet nào cũng portable

Một số cmdlet/function gọi vào tính năng hệ điều hành, ví dụ:

- Windows Services và Service Control Manager.
- Windows Event Log.
- Registry/Certificate providers.
- Windows-specific management và các module quản trị máy chủ.
- Linux process/service tools.
- macOS system utilities và permission model.

Cùng PowerShell engine 7+ nhưng **điểm đích quản trị có thể hoàn toàn khác**. Trên Linux, thao tác service thường dùng manager như `systemd` khi có, nhưng không phải hệ nào cũng dùng systemd. Trên macOS có cơ chế service khác.

Không cố thay lệnh `Get-Service` bằng một executable Linux bất kỳ mà chưa phân tích hợp đồng: **đối tượng trả về, quyền, cách stop/start, exit code và logging** có thể rất khác.

### 15.1. Kiểm tra command có thật trước khi gọi

```powershell
$command = Get-Command -Name Get-Service `
    -ErrorAction SilentlyContinue

if ($null -eq $command) {
    'Get-Service is unavailable in this environment'
}
else {
    "Command type: $($command.CommandType)"
}
```

Thấy command tồn tại **không** đủ để đảm bảo nó hoạt động với service manager của host. Nếu script cần portable, tách **chức năng nghiệp vụ** khỏi **adapter OS** và test rõ.

### 15.2. Dùng capability detection thay vì chỉ so OS

Thay vì:

```powershell
# Vi du logic yeu; khong the suy ra module chi tu OS.
if ($IsWindows) {
    # assume a particular module is installed
}
```

nên kiểm tra **cả nền tảng lẫn dependency thật**:

```powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    $runningOnWindows = $true
}
else {
    $runningOnWindows = [bool]$IsWindows
}

$tool = Get-Command -Name 'git' -CommandType Application `
    -ErrorAction SilentlyContinue

[pscustomobject]@{
    Windows = $runningOnWindows
    HasGit  = ($null -ne $tool)
}
```

`$IsWindows` là biến automatic có trong PowerShell đa nền tảng hiện đại, **không mặc định tồn tại ở Windows PowerShell 5.1**. Mẫu trên xử lý nhánh `Desktop` trước nên phù hợp với hai dòng PowerShell trong phạm vi bài.

**Đừng chỉ đoán capability từ tên OS**: ngay trên Windows, module/executable có thể không được cài hoặc không đủ quyền.

## 16. Remoting và kết nối từ xa có thể có đường vận hành khác

PowerShell hỗ trợ remoting với nhiều cơ chế, nhưng **không có một kết nối mặc định chung cho mọi OS và mọi edition**.

### 16.1. WinRM/WSMan và SSH là những giao thức khác nhau

- **Windows PowerShell remoting** truyền thống thường dùng **WinRM/WSMan** trên Windows, với chính sách cấu hình và xác thực riêng.
- **PowerShell 7+** có thể hỗ trợ remoting qua **SSH** trong môi trường cấu hình phù hợp; hỗ trợ WSMan/WinRM có điều kiện phụ thuộc OS, phiên bản và thành phần.
- PowerShell 7+ trên Linux/macOS không tự có WinRM server hoặc cấu hình endpoint chỉ vì chạy được `pwsh`.
- Một máy Windows có thể có endpoint Windows PowerShell 5.1 và endpoint PowerShell 7 riêng; **kết nối tới đúng endpoint** mới quyết định engine remote.

Vì vậy, `New-PSSession`, `Enter-PSSession` hoặc `Invoke-Command` có thể gọi đến **engine khác với shell đang chạy tại máy local**. Trước khi gửi một script có cú pháp PowerShell 7 cho remote host, phải kiểm tra runtime **bên remote**.

### 16.2. Tránh giả định remoting bằng một lệnh

Không tự bật WinRM, mở firewall, thay SSH server config hoặc sửa execution policy trong bài thử không có authorization. Trong doanh nghiệp, các bước đó có tác động bảo mật và phải theo quy trình hạ tầng.

Nếu remoting đã được cấu hình, kết quả trả về có thể là **đối tượng đã được serialize**, không giữ toàn bộ method/type như object local. Không viết code phụ thuộc vô điều kiện vào một method trên object lấy từ session khác.

## 17. Windows Terminal, VS Code và profile không quyết định runtime

Một ứng dụng terminal có thể có nhiều **profiles**:

- Windows PowerShell (`powershell.exe`).
- PowerShell 7+ (`pwsh.exe`).
- CMD (`cmd.exe`).
- Bash qua WSL hoặc một shell khác.

Vì vậy “mở Windows Terminal” là thao tác mở **terminal emulator**, không phải bằng chứng bạn đã chọn PowerShell 7.

### 17.1. Kiểm tra nhanh từ trong terminal

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
```

Nếu lệnh không được phân tích theo PowerShell, có thể bạn đang ở **CMD/Bash** chứ không phải PowerShell; kiểm tra shell trước khi sao chép cú pháp.

### 17.2. VS Code có thể dùng engine khác terminal tích hợp

Extension PowerShell, terminal tích hợp, task runner và debugger có thể dùng process/engine khác nhau. Khi debug script lệch hành vi:

1. Kiểm tra `$PSVersionTable` ở **đúng nơi chạy script**.
2. Kiểm tra `$Host.Name` và profile được nạp.
3. Kiểm tra process/edition/OS thật.
4. Kiểm tra modules, `PSModulePath`, `PATH`, encoding.
5. Chạy lại test dưới đúng executable mà CI hoặc production dùng.

Không giải quyết bằng cách đổi mọi terminal sang 7+ nếu một module quản trị quan trọng chỉ tương thích 5.1.

## 18. Viết script chung cho Windows PowerShell 5.1 và PowerShell 7+

Một script được thiết kế để chạy cả hai nên chọn **ngữ pháp PowerShell 5.1** làm mức tối thiểu, rồi dùng runtime checks để xử lý những khác biệt mà parser cũ vẫn hiểu.

### 18.1. Dùng cú pháp chung

Nên dùng:

```powershell
if ($null -eq $value) {
    $value = 'default'
}
```

thay vì toán tử `??` nếu script phải được 5.1 parse.

Nên dùng:

```powershell
$items = @('a', 'b', 'c')
foreach ($item in $items) {
    $item.ToUpperInvariant()
}
```

nếu không cần `ForEach-Object -Parallel`.

### 18.2. Tránh phụ thuộc biến tự động chỉ có ở 7+

Các biến như `$IsWindows`, `$IsLinux`, `$IsMacOS` rất hữu ích trong PowerShell hiện đại, nhưng **không có theo cùng dạng** ở Windows PowerShell 5.1. Một nhánh an toàn cho dự án đang hỗ trợ cả hai:

```powershell
function Get-OperatingSystemFamily {
    if ($PSVersionTable.PSEdition -eq 'Desktop') {
        return 'Windows'
    }

    if ($IsWindows) { return 'Windows' }
    if ($IsLinux)   { return 'Linux' }
    if ($IsMacOS)   { return 'macOS' }

    return 'Unknown'
}

Get-OperatingSystemFamily
```

Function này chỉ dùng các cú pháp cơ bản và dựa vào biến platform cho PowerShell 7+. Nếu môi trường không khớp giả định, trả `Unknown` để caller xử lý thay vì đoán.

### 18.3. Tách thao tác Windows-specific ra function riêng

```powershell
function Test-WindowsRegistryAvailable {
    [CmdletBinding()]
    param()

    $drive = Get-PSDrive -Name HKLM `
        -ErrorAction SilentlyContinue

    return ($null -ne $drive)
}
```

Function trên chỉ kiểm tra một **capability**; nó không đọc nội dung registry hoặc thay đổi giá trị. Khi viết function thực sự truy cập registry, caller cần kiểm tra `Test-WindowsRegistryAvailable` và quyền phù hợp trước.

Tương tự, nếu cần chạy external executable, kiểm tra bằng `Get-Command -CommandType Application`. Không gọi `reg.exe` trên Linux rồi chỉ hy vọng `try/catch` “đổi nó thành portable”.

### 18.4. Ví dụ báo cáo môi trường tương thích

Script tự chứa:

```powershell
#requires -Version 5.1

function Get-RuntimeSummary {
    [CmdletBinding()]
    param()

    $osFamily = if ($PSVersionTable.PSEdition -eq 'Desktop') {
        'Windows'
    }
    elseif ($IsWindows) {
        'Windows'
    }
    elseif ($IsLinux) {
        'Linux'
    }
    elseif ($IsMacOS) {
        'macOS'
    }
    else {
        'Unknown'
    }

    $git = Get-Command git -CommandType Application `
        -ErrorAction SilentlyContinue

    [pscustomobject]@{
        Version      = $PSVersionTable.PSVersion.ToString()
        Edition      = [string]$PSVersionTable.PSEdition
        OSFamily     = $osFamily
        HasGit       = ($null -ne $git)
        TempDir      = [System.IO.Path]::GetTempPath()
        PathDivider  = [string][System.IO.Path]::PathSeparator
    }
}

Get-RuntimeSummary
```

Bài thử chỉ **đọc** environment/runtime và tìm tên executable, không chạy Git và không sửa file. Trên Windows PowerShell 5.1, `$IsWindows` chưa được định nghĩa nhưng nhánh `Desktop` đã được xử lý trước; PowerShell không cần đánh giá các nhánh `elseif` tiếp theo. Trên PowerShell 7+, các biến platform có sẵn trong ngữ cảnh thông thường.

`#requires -Version 5.1` chỉ kiểm tra engine version tối thiểu, **không cấp phép** cho những lệnh Windows-only. `Get-RuntimeSummary` cung cấp object để test tiếp hoặc hiển thị, thay vì in thông tin có cấu trúc thành một dòng text khó phân tích.

## 19. Hỗ trợ nhiều phiên bản bằng cách tách file khi cần

Có những khác biệt parser không thể che bằng một lệnh `if` trong cùng file:

```powershell
# PowerShell 7+ syntax:
# $result = $value ?? 'fallback'
```

Nếu cần thực sự dùng tính năng đó mà Windows PowerShell 5.1 vẫn phải gọi được workflow, có thể:

1. Viết **entry-point chung** chỉ dùng ngữ pháp 5.1.
2. Trong entry-point, kiểm tra engine/OS/dependencies.
3. Chọn file/module triển khai riêng cho PowerShell 5.1 hoặc PowerShell 7+.
4. Nạp **chỉ nhánh tương thích** bằng cơ chế được kiểm soát.
5. Ghi hợp đồng input/output giống nhau cho các nhánh, kiểm thử độc lập.

Một sơ đồ:

```mermaid
flowchart TD
    A["Entry-point dùng cú pháp 5.1"] --> B["Kiểm tra PSVersion/Edition/OS"]
    B --> C{"Hỗ trợ không?"}
    C -->|"5.1 + Windows"| D["Adapter cho Windows PowerShell"]
    C -->|"7+ Windows"| E["Adapter PowerShell 7 Windows"]
    C -->|"7+ Linux/macOS"| F["Adapter OS tương ứng"]
    C -->|"Không"| G["Báo lỗi rõ, không giả định"]
    D --> H["Output contract chung"]
    E --> H
    F --> H
```

Đối với dự án mới chỉ cần PowerShell 7+, có thể **không cần** hỗ trợ 5.1 và dùng cú pháp hiện đại. Nhưng phải ghi rõ phiên bản tối thiểu và đảm bảo CI/host dùng `pwsh`, không vô tình gọi `powershell.exe`.

## 20. `pwsh` và `powershell.exe` trong CI/CD

CI có thể chọn shell thực thi script qua cấu hình runner. Hai bước có tên “PowerShell” chưa chắc chạy cùng engine.

Ví dụ ý tưởng trong pipeline:

```text
Windows runner:
  powershell.exe -NoProfile -File build.ps1   # Windows PowerShell 5.1
  pwsh.exe       -NoProfile -File build.ps1   # PowerShell 7+ nếu đã cài

Linux/macOS runner:
  pwsh           -NoProfile -File build.ps1   # PowerShell 7+ nếu đã cài
```

Các dòng chỉ minh họa **lựa chọn engine**, không phải cấu hình YAML của một CI provider cụ thể. Đọc tài liệu runner để xác định cách nó tạo process, chọn shell và truyền biến môi trường.

### 20.1. Vì sao PATH, HOME và profile khác trong CI?

- CI runner có thể chạy dưới tài khoản khác người dùng terminal.
- `HOME`, `USERPROFILE`, `TEMP`, `PATH` và `PSModulePath` có thể khác.
- Script `.ps1` có thể chạy với `-NoProfile`, không nạp module/alias của người phát triển.
- Native executables và runtime cần thiết có thể không có.
- Container có filesystem và policy mạng khác host.

Một script đáng tin nên khai báo **dependency, version, OS, input, output và exit status** ở chính workflow, không phụ thuộc profile cá nhân.

### 20.2. Ma trận kiểm thử đề xuất

| Test target | Mục tiêu |
| --- | --- |
| Windows + Windows PowerShell 5.1 | Kiểm tra cú pháp cũ, .NET Framework, module Windows legacy, encoding. |
| Windows + PowerShell 7+ | Kiểm tra .NET hiện đại, module, native argv và profile khác. |
| Linux + PowerShell 7+ | Kiểm tra path/case, executable Unix, text encoding, quyền file. |
| macOS + PowerShell 7+ | Kiểm tra filesystem, native tools, path, module và host differences. |

Không phải dự án nào cũng cần tất cả các ô. **Chỉ chọn những nền tảng chính thức hỗ trợ**; các ô không hỗ trợ phải được ghi rõ thay vì im lặng bỏ qua.

## 21. Kế hoạch chuyển script từ 5.1 sang PowerShell 7+

Một migration có kiểm soát nên đi theo thứ tự:

### Bước 1 — Kiểm kê những gì script thật sự dùng

Tách thành các nhóm:

- Cú pháp PowerShell thuần.
- Cmdlet/core modules.
- Module quản trị Windows và compiled assemblies.
- Registry/COM/WMI/Windows Forms/WPF.
- Native executables `.exe`/`.cmd`/`.bat`.
- Đường dẫn hardcoded, encoding/newline và locale.
- Remoting/credential/permission requirements.
- Profiling, `PSModulePath` và dynamic module loading.

Không bắt đầu bằng cách thay tất cả `powershell.exe` thành `pwsh.exe` trên production.

### Bước 2 — Xác nhận engine, OS và module compatibility

Trên môi trường test:

```powershell
$PSVersionTable
Get-Module -ListAvailable |
    Select-Object Name, Version, Path
```

Đọc yêu cầu cụ thể của module, bao gồm runtime và OS. Nếu module legacy không tương thích trực tiếp với 7+, cần quyết định **nâng cấp module**, **thay API**, **tách một bước 5.1**, hoặc **dùng compatibility session được hỗ trợ**.

### Bước 3 — Chuẩn hóa đường dẫn, encoding và arguments

- Thay path nối chuỗi bằng `Join-Path` hoặc API file thích hợp.
- Tránh giả định tên file không phân biệt hoa/thường.
- Chọn UTF-8/BOM/newline policy rõ ràng.
- Kiểm thử dữ liệu có tiếng Việt và dấu cách.
- Dùng array arguments thay vì ghép native command thành một chuỗi rồi `Invoke-Expression`.
- Dùng `$LASTEXITCODE` để bắt native failures rõ ràng.

### Bước 4 — Test output object, error và exit code

Kiểm tra:

- Kiểu object có thay đổi không?
- Error là terminating hay non-terminating?
- `$LASTEXITCODE` có được thu đúng không?
- Native stdout/stderr có khác encoding không?
- CI có nhận nonzero exit status khi nhiệm vụ thất bại không?
- Các module remote/compatibility có trả **deserialized objects** không?

Một script chỉ in `"Done"` ở cuối không chứng minh toàn bộ native child hoặc pipeline đã thành công.

### Bước 5 — Rollout có rollback

Chạy trên dữ liệu thử, so sánh artifact, log và mã thoát giữa hai engine. Nếu gặp lỗi, có thể quay lại engine cũ trong phạm vi được hỗ trợ, thay vì chỉnh hệ thống Production một cách vội vàng.

Giữ policy rõ: **khi nào được phép dùng Windows PowerShell 5.1**, khi nào bắt buộc PowerShell 7+, ai quản lý version và module dependency.

## 22. Những giới hạn không thể xóa chỉ bằng PowerShell 7

PowerShell 7+ đa nền tảng là một **lợi thế về môi trường thực thi**, không phải lớp giả lập Windows trên Unix.

Nó **không tự**:

- Mang Registry/COM/WMI Windows sang Linux/macOS.
- Biến Windows `.exe` thành executable Unix.
- Đảm bảo mọi .NET Framework DLL tải được trên .NET mới.
- Tạo hệ service giống Windows Service Control Manager trên Linux.
- Làm chữ hoa/thường của filesystem thống nhất.
- Cài mọi module từ Windows PowerShell 5.1.
- Giữ raw bytes tuyệt đối khi mọi lệnh native đi qua pipeline text.
- Chuyển CMD batch script thành PowerShell syntax.
- Đổi một tài khoản thường thành admin/root.
- Vượt execution policy, quyền OS hoặc chính sách CI/SSH.
- Bảo đảm một script sử dụng phiên bản PowerShell mới có thể chạy bằng engine cũ.

Hãy xem PowerShell 7+ là **ngôn ngữ và runtime chung**, còn OS-specific operations là những adapter riêng.

## 23. Bảo mật và độ tin cậy khi chạy nhiều engine

Khi script di chuyển giữa Windows PowerShell 5.1 và PowerShell 7+:

1. **Xác minh executable**: `Get-Command powershell.exe/pwsh` và đường dẫn tin cậy trước khi launch.
2. **Đừng cài module lạ chỉ để chữa lỗi**. Module là mã thực thi với quyền của phiên.
3. **Không dot-source file từ nguồn chưa kiểm chứng** để “đồng bộ profile”.
4. **Không ghép chuỗi shell rồi `Invoke-Expression`** với input chưa tin cậy.
5. **Đừng ghi secrets ra log** qua `Get-ChildItem Env:`, trace hoặc dump error.
6. **Không ghi đè file dữ liệu khi thử encoding**; dùng thư mục tạm có ownership rõ.
7. **Kiểm tra quyền file và case sensitivity**; path hợp lệ trên Windows có thể trỏ sai hoặc không tồn tại trên Unix.
8. **Xác minh native command availability**, không chỉ PowerShell version.
9. **Thu `$LASTEXITCODE` sát lời gọi native** và phân loại status theo tài liệu của công cụ.
10. **Không dùng execution policy như bảo đảm mã an toàn**; review code/source/module.
11. **Chỉ dùng quyền quản trị khi thật sự cần**, tách thao tác đọc thông tin khỏi thao tác thay cấu hình.
12. **Đánh giá tác động profile**: mỗi engine/host có file startup khác, có thể nạp mã riêng.
13. **Thử nghiệm trong môi trường tương ứng** và kiểm tra khác biệt về encoding, module, runtime, OS.
14. **Ghi rõ phiên bản hỗ trợ và rollback** thay vì chạy “engine nào có sẵn cũng được” cho job quan trọng.

## 24. Checklist chẩn đoán lỗi khác nhau giữa 5.1 và 7+

Khi một script hoạt động ở engine A nhưng lỗi ở engine B:

1. **Engine hiện tại là gì?** `$PSVersionTable.PSVersion` và `.PSEdition`.
2. **Executable nào được gọi?** `powershell.exe` hay `pwsh`? `Get-Command -All` có nhiều kết quả?
3. **Host và terminal là gì?** Có phải VS Code/Windows Terminal đang chọn engine khác?
4. **Script có cú pháp PowerShell 7-only không?** `??`, `ForEach-Object -Parallel` hoặc tham số mới?
5. **Module nào được nạp?** `Get-Module`, `Get-Module -ListAvailable`, `PSModulePath`.
6. **Module có binary dependency .NET Framework/Windows không?**
7. **OS có capability cần thiết không?** Registry, COM, native executable, service manager?
8. **Đường dẫn có hardcode ổ C: hoặc `\` không?**
9. **Filesystem có phân biệt hoa/thường không?**
10. **File input/output dùng encoding và newline nào?** Có BOM không?
11. **Native argv có dấu nháy/chuỗi rỗng không?** PowerShell version có cơ chế khác?
12. **`$LASTEXITCODE` đã được lưu đúng lúc chưa?** Có lệnh native khác chen vào?
13. **Lỗi cmdlet có `-ErrorAction Stop` khi cần không?**
14. **Profile có nạp alias/function khác không?** Thử `-NoProfile` trên môi trường kiểm soát.
15. **Lỗi chỉ xảy ra qua remoting không?** Endpoint remote là engine nào?
16. **Quyền người dùng hoặc CI runner khác không?** Không quy lỗi cho edition khi nguyên nhân là permission.
17. **Có test theo platform matrix không?** Bổ sung regression test trước khi đổi production.

## 25. Bài thực hành

### Bài A — Nhận diện engine

Trong hai terminal PowerShell (nếu máy có đủ hai dòng):

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
```

Ghi lại `Major`, `Minor`, `PSEdition` và process executable. Tại sao một cửa sổ **Windows Terminal** không đủ để kết luận runtime là PowerShell 7?

### Bài B — Side-by-side PowerShell trên Windows

Nếu có cả `powershell.exe` và `pwsh.exe`, dùng `Get-Command ... -All` để tìm path của hai executable. So sánh kết quả `$PROFILE` và `$env:PSModulePath` trong từng engine. Vì sao một alias khai báo trong profile 5.1 không chắc xuất hiện ở 7?

Không chỉnh file profile thật trong bài này.

### Bài C — `.NET Framework` so với `.NET`

Một module PowerShell sử dụng assembly `.NET Framework` và COM automation. Vì sao module có thể chạy tốt trong Windows PowerShell 5.1 nhưng thất bại trong PowerShell 7 trên Linux? Kể ít nhất ba dependency cần phân tích trước khi quyết định chuyển runtime.

### Bài D — Parser compatibility

Dòng nào chạy được ở Windows PowerShell 5.1?

```powershell
$result = $value ?? 'fallback'
```

```powershell
if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

Giải thích vì sao đặt dòng đầu trong một nhánh `if ($PSVersionTable.PSVersion.Major -ge 7)` **không tự giải quyết** một parser error của 5.1 khi load toàn file.

### Bài E — Cmdlet portability

Trên hệ có PowerShell, dùng:

```powershell
Get-Command Get-Service -ErrorAction SilentlyContinue
Get-Command ConvertFrom-Json -Syntax
```

Vì sao thấy `Get-Service` trong danh sách không đảm bảo service manager trên mọi OS có cùng API? Vì sao option của `ConvertFrom-Json` cũng cần kiểm tra version?

### Bài F — Đường dẫn và filesystem

Hãy viết PowerShell dùng `Join-Path` để tạo đường dẫn:

```text
HOME / reports / annual data.csv
```

mà không hardcode `C:\` hoặc `/home`. Giải thích sự khác nhau giữa **PathSeparator** và **DirectorySeparatorChar**, cùng rủi ro tên `Report.csv` so với `report.csv` trên Linux.

### Bài G — Environment portable

Trong PowerShell trên Windows, đọc `$env:Path`; trên Linux/macOS, đọc `$env:PATH`. Vì sao không nên mặc định `User`/`Machine` target của .NET là cơ chế lưu bền vững giống nhau trên Unix?

Cho một job cần `DEMO_MODE=test` chỉ trong process chạy thử, chọn cách gán nào và vì sao?

### Bài H — Encoding và BOM

Dự đoán sự khác biệt của `Out-File` và `-Encoding utf8` giữa Windows PowerShell 5.1 và PowerShell 7+. Tại sao một file UTF-8 có BOM có thể gây rắc rối nếu phải thực thi trực tiếp qua Unix shebang?

Chạy ví dụ thư mục tạm ở phần 11.3 trên môi trường thử nếu có quyền tạo/xóa thư mục riêng; không ghi đè tài liệu thật.

### Bài I — Native arguments

Một CLI nhận:

```text
--input "file with spaces.txt"
```

Hãy biểu diễn executable path và arguments bằng mảng PowerShell. Vì sao phải kiểm thử thêm các case đối số rỗng/dấu nháy khi script cần hỗ trợ cả Windows PowerShell 5.1 và PowerShell 7.3+?

### Bài J — `$LASTEXITCODE` và lỗi cmdlet

Trên Windows, tạo một CMD child hữu hạn trả mã `7`, lưu `$LASTEXITCODE` ngay. Sau đó viết một `try/catch` cho `Get-Item -LiteralPath ... -ErrorAction Stop`. Giải thích vì sao hai kiểu lỗi không được xử lý giống nhau chỉ bằng một `catch`.

### Bài K — Windows-only provider

Dùng:

```powershell
Get-PSDrive
```

Kiểm tra xem `HKLM:` có xuất hiện không. Vì sao Registry provider có trên Windows nhưng thường không có trên Linux/macOS, dù PowerShell engine 7+ cùng tên?

Không sửa registry.

### Bài L — Cơ chế tương thích module

Một module legacy chỉ chạy trong Windows PowerShell 5.1. Hãy so sánh các lựa chọn: dùng bản module mới hỗ trợ 7+, chạy bước đó trong `powershell.exe`, hoặc dùng compatibility session trên Windows khi được hỗ trợ. Tại sao object trả về qua session có thể mất method/kiểu mạnh? Vì sao cách này không làm module Windows-only chạy tự nhiên trên Linux?

### Bài M — Remoting kiểm tra engine đích

Một kỹ sư gọi `Invoke-Command` từ PowerShell 7 để chạy script trên máy Windows từ xa. Có thể mặc định remote process là PowerShell 7 không? Cần kiểm tra endpoint và `$PSVersionTable` của remote ra sao? Vì sao không tự mở firewall/WinRM để thử?

### Bài N — Thiết kế script hỗ trợ 5.1 và 7+

Dùng function `Get-RuntimeSummary` trong phần 18.4, mô tả object mà nó trả. Vì sao `#requires -Version 5.1` chưa đủ xác nhận script sẽ hoạt động trên mọi OS? Nếu cần truy cập Windows Registry, nên tổ chức guard/adapter như thế nào?

### Bài O — Thiết kế CI matrix

Một dự án cần hỗ trợ **Windows PowerShell 5.1**, **PowerShell 7 Windows** và **PowerShell 7 Linux**. Lập bảng test cho:

- Parser và edition.
- Module dependency.
- Unicode encoding.
- Đường dẫn/case sensitivity.
- Native executable/argv.
- Exit status/error handling.
- Permissions và environment của runner.

Tại sao chỉ chạy `pwsh` trên một máy Windows không chứng minh script portable?

### Bài P — Chuyển một script Windows-only

Một script hiện dùng:

```text
C:\Data\input.csv
COM automation
cmd.exe /c tool.cmd
Out-File output.txt
```

Hãy phân loại từng phần: path, Windows API, Windows native command, encoding. Đề xuất biến đổi **không làm mất hành vi nghiệp vụ**, chia adapter OS khi cần và ghi cách rollback nếu PowerShell 7 deployment thất bại.

### Bài Q — Phân biệt Bash, CMD và PowerShell

Giải thích cú pháp và môi trường:

```powershell
& 'C:\Tools\app.exe' '--help'
```

```bash
command --help &
```

```bat
echo one & echo two
```

Dấu `&` mang nghĩa gì trong mỗi shell? Vì sao PowerShell 7 chạy trên Linux vẫn **không phải Bash**, dù đều có thể dùng terminal Unix?

### Bài R — Quyết định chọn engine cho công việc

Cho ba nhu cầu:

1. Một workflow Windows cũ dùng COM/WMI và module chỉ hỗ trợ .NET Framework.
2. Một script mới cần chạy trên Linux, macOS và Windows với xử lý object/JSON.
3. Một công cụ cần tạo log UTF-8 không BOM và gọi native executable có đối số Unicode.

Chọn runtime hoặc chiến lược tách module/adapter phù hợp, nêu điều kiện kiểm thử, phiên bản hỗ trợ và các rủi ro còn lại. Không chọn engine chỉ theo tiêu chí “mới hơn” hoặc “đã có sẵn”.

**Kết quả cần đạt:** người học xác định được **Windows PowerShell 5.1** (`powershell.exe`, .NET Framework, `Desktop`, Windows-only) và **PowerShell 7+** (`pwsh`, .NET hiện đại, `Core`, đa nền tảng), phân biệt shell/host/terminal, nhận diện khác biệt parser, module/API, filesystem, environment, encoding và native command; biết chọn runtime phù hợp, kiểm tra `$PSVersionTable`, `Get-Command`, `$PROFILE`, `PSModulePath`, `$LASTEXITCODE`, xây dựng script có guard và CI matrix, đồng thời không nhầm **PowerShell đa nền tảng** với việc mọi tính năng của Windows đều chạy trên mọi hệ điều hành.
