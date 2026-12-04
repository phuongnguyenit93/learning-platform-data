# Dot-sourcing và mô-đun trong PowerShell

> **Chương:** Hàm và thư viện
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi một script PowerShell dài dần, bạn sẽ muốn tách những hàm dùng chung sang file khác: kiểm tra tham số, tính đường dẫn, xử lý log, gọi chương trình native hoặc tạo báo cáo. Có hai cách thường gặp để tái sử dụng mã:

- **Dot-sourcing** một file `.ps1` bằng toán tử dấu chấm `.`, nhằm thực thi nội dung file **trong scope hiện tại** và thường làm cho các function được khai báo trong file khả dụng tại scope đó.
- **Nạp mô-đun** bằng `Import-Module`, thường từ một file `.psm1` hoặc manifest `.psd1`, để tổ chức chức năng thành một đơn vị có **module session state**, các lệnh được **export** và hợp đồng sử dụng rõ ràng.

Hai phương pháp đều hữu ích nhưng **không tương đương**. Dot-sourcing là thao tác đưa mã vào phạm vi hiện tại; `Import-Module` là cơ chế quản lý đơn vị chức năng. Lựa chọn sai có thể làm rò biến, ghi đè tên hàm có sẵn, phát sinh side effect lúc import hoặc khiến script chỉ chạy đúng khi đứng ở một thư mục cụ thể.

Bài học hướng dẫn dot-sourcing và mô-đun PowerShell từ cú pháp, phạm vi, đường dẫn, phiên bản đến kiểm thử, đóng gói và an toàn vận hành; đồng thời đối chiếu ngắn với `source`/`.` của shell POSIX.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thực thi file bằng `&` với dot-source file bằng `.` trong PowerShell.
2. Hiểu **current scope**, script scope, function scope, module scope và tác động của việc nạp mã.
3. Sử dụng `$PSScriptRoot`, `$PSCommandPath`, `Join-Path`, `Test-Path -LiteralPath` khi nạp file hỗ trợ.
4. Tách hàm dùng chung thành file `.ps1` mà không phụ thuộc thư mục làm việc hiện tại.
5. Hiểu vai trò của `.psm1`, `.psd1`, module directory và `PSModulePath`.
6. Viết script module đơn giản có hàm công khai, hàm nội bộ và `Export-ModuleMember`.
7. Dùng `Import-Module`, `Get-Module`, `Get-Command`, `Remove-Module` và `Test-ModuleManifest` đúng mục đích.
8. Nhận diện command name collisions, autoloading, import side effects và giới hạn của `-Force`.
9. Chọn dot-sourcing, script module hoặc module có manifest theo nhu cầu bảo trì và phân phối.
10. Hiểu cơ chế gọi lệnh theo tên mô-đun và cách quản lý phụ thuộc/phiên bản.
11. Kiểm tra kết quả và mã lỗi của script/module mà không đánh đồng `$?` với `$LASTEXITCODE`.
12. Tránh thực thi mã PowerShell không đáng tin chỉ vì một file được gọi là “thư viện”.

## 2. Ba hình thức cần phân biệt ngay từ đầu

Giả sử có file `Shared.ps1` với nội dung:

```powershell
function Get-LabGreeting {
    param([string] $Name)

    "Xin chào, $Name"
}
```

Ba thao tác dưới đây khác nhau:

```powershell
# A. Chạy file như một script trong script scope riêng.
& './Shared.ps1'

# B. Dot-source file vào scope hiện tại.
. './Shared.ps1'

# C. Import một script module, không phải tùy ý dùng .ps1 như module.
Import-Module -Name './MessageTools.psm1'
```

| Phương pháp | Mục đích | Kết quả đáng chú ý |
| --- | --- | --- |
| `& './Shared.ps1'` | **Thực thi** script. | Function/biến khai báo trong scope script thường **không tồn tại lâu dài** ở scope caller. Dữ liệu xuất ra pipeline vẫn được chuyển tới caller. |
| `. './Shared.ps1'` | **Dot-source** script. | Nội dung thực thi trong **scope hiện tại**; function/biến được tạo có thể được sử dụng sau lệnh dot-source trong scope đó. |
| `Import-Module -Name './MessageTools.psm1'` | **Nạp module**. | Module có session state riêng; các function/cmdlet/alias được export trở thành lệnh có thể dùng từ bên ngoài theo quy tắc import. |

Đây là khác biệt **về phạm vi và vòng đời mã**, không chỉ là ba cách viết đường dẫn tới một file.

## 3. Dot-sourcing dùng dấu chấm có khoảng trắng

Cú pháp cơ bản:

```powershell
. './Shared.ps1'
```

Dấu `.` đứng đầu là **dot-sourcing operator**, sau nó có **khoảng trắng**, rồi đến biểu thức chỉ file hoặc scriptblock.

So sánh:

```powershell
. './Shared.ps1'     # Dot-source: chạy trong current scope.
& './Shared.ps1'     # Call operator: thực thi script trong script scope.
.\Shared.ps1         # Path tương đối để thực thi script, không phải dot-source.
```

Dòng cuối `.\Shared.ps1` dùng dấu chấm + backslash để biểu thị đường dẫn tương đối trên Windows. Nó **không** có ý nghĩa dot-sourcing vì **không có khoảng trắng sau dấu chấm**.

### Dot-source một đường dẫn lưu trong biến

```powershell
$libraryPath = 'C:\Work\My Project\Shared.ps1'

. $libraryPath
```

Giá trị biến được truyền như một **đối số đường dẫn**, không bị tách theo dấu cách kiểu POSIX. Với đường dẫn do mã tự tính, đây là cách dễ đọc. Đừng ghép đường dẫn không tin cậy thành chuỗi lệnh rồi `Invoke-Expression`.

### File có thể sinh output khi được dot-source

Dot-sourcing **thực thi** tất cả câu lệnh top-level của file, không chỉ nhập function:

```powershell
# Nội dung một file thư viện không nên chứa side effect không cần thiết:
Write-Output 'Initializing library'
function Get-LabGreeting { 'Hello' }
```

Khi dot-source file đó, chuỗi `Initializing library` có thể đi vào pipeline của caller. Nếu caller đang tạo JSON/CSV, dữ liệu bất ngờ này có thể làm hỏng kết quả. Vì vậy, một file thư viện thường nên **chỉ khai báo function và thiết lập tối thiểu cần thiết**.

## 4. Scope là chìa khóa hiểu dot-sourcing

PowerShell có các phạm vi như **global**, **script**, **local** và **private**, cùng hệ thống session state dành cho module. Khi gọi một script bình thường, PowerShell thường tạo **script scope**; khi dot-source, các lệnh thực thi trong **scope của nơi gọi**.

Ví dụ:

```powershell
# File Library.ps1
$LabStatus = 'Ready'

function Get-LabStatus {
    $LabStatus
}
```

Khi một script caller dot-source:

```powershell
. './Library.ps1'

$LabStatus
Get-LabStatus
```

Trong scope caller này, `$LabStatus` và `Get-LabStatus` có thể tiếp tục được sử dụng.

Nếu thay bằng:

```powershell
& './Library.ps1'
```

biến và function được định nghĩa trong scope của script được gọi thường **không tự xuất hiện trong scope caller** sau khi script kết thúc.

### Phạm vi hiện tại không nhất thiết là toàn cục

Nếu dot-source bên trong một function:

```powershell
function Invoke-LabJob {
    . './Library.ps1'
    Get-LabStatus
}
```

function được nạp vào **scope đang thực thi function**, không mặc định là `global:` cho cả phiên PowerShell. Khi `Invoke-LabJob` kết thúc, các định nghĩa local của nó không tự trở thành public API của toàn phiên.

**Bài học:** Dot-sourcing không đồng nghĩa “import global”. Nó có nghĩa là **chạy mã trong scope hiện tại ở vị trí thực hiện dot-source**.

## 5. So sánh `.` với toán tử gọi `&`

Một trường hợp thực tế: bạn muốn **chạy script** hay muốn **giữ function mà script khai báo**?

```powershell
# Dùng để chạy tác vụ và lấy output/status.
& './Build-Report.ps1'

# Dùng để nạp định nghĩa vào scope caller.
. './Library.ps1'
Get-LabGreeting -Name 'Lan'
```

`&` là **call operator**. Nó có thể chạy file script theo đường dẫn hoặc một scriptblock. Đối với file `.ps1`, các biến/định nghĩa local thường nằm trong script scope riêng. Đây là hành vi phù hợp khi một file đại diện cho **tác vụ hoàn chỉnh**.

Dot-sourcing thích hợp khi file được thiết kế như **tập hợp khai báo**. Không dùng dot-source chỉ để “chạy script cho dễ”, vì tác dụng phụ có thể tồn tại trong scope caller.

### Với scriptblock

```powershell
& {
    $labValue = 10
}

# $labValue không mặc định được đưa từ child scope ra ngoài.

. {
    $labValue = 20
}

# Lúc này biến được gán trong current scope.
$labValue
```

Ví dụ minh họa cùng một nguyên tắc đối với scriptblock. Trong môi trường thực, nếu một biến cùng tên đã tồn tại, cần xét scope và quy tắc tìm kiếm biến thay vì giả định mọi lần gán có tác dụng giống nhau.

## 6. Hình dung ba lớp phạm vi

```mermaid
flowchart TB
    P["PowerShell session / caller scope"]
    D["Dot-source . ./Library.ps1"]
    C["Call & ./Task.ps1"]
    M["Import-Module MessageTools.psm1"]
    F["Function và biến trong caller scope"]
    S["Script scope riêng của Task.ps1"]
    MS["Module session state"]
    EX["Các command được export"]

    P --> D --> F
    P --> C --> S
    P --> M --> MS
    MS --> EX --> P
```

Điểm cần ghi nhớ:

- Dot-sourcing đưa việc thực thi vào **scope nơi gọi**.
- Gọi file bằng `&` thường tạo **script scope** riêng cho biến/hàm local.
- Module có **session state riêng**, nhưng có thể **export command** để caller gọi.
- Trong function export của module, những function và biến nội bộ có thể được truy cập theo quy tắc **module scope**, không nhất thiết tồn tại trong scope người dùng.

Sơ đồ chỉ mô tả ý tưởng cơ bản; PowerShell có thêm các quy tắc cho class, nested module, scriptblock, runspace và scope modifier.

## 7. `$PSScriptRoot`: nạp thư viện không phụ thuộc CWD

Một lỗi thường gặp:

```powershell
. './lib/Shared.ps1'
```

Lệnh này tìm `./lib/Shared.ps1` theo **current location** của caller. Nếu chạy script từ thư mục khác, đường dẫn có thể sai.

Trong một **file `.ps1`**, `$PSScriptRoot` thường cung cấp thư mục chứa file đang thực thi theo ngữ cảnh:

```powershell
# File Main.ps1, có thư mục con lib.
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Shared.ps1'

. $libraryPath
Get-LabGreeting -Name 'Lan'
```

Khi `Main.ps1` được chạy từ nơi khác, `$PSScriptRoot` vẫn gắn với vị trí file script, thay vì location ngẫu nhiên của caller.

### CWD và script directory khác nhau

```powershell
Write-Output "Current location: $((Get-Location).Path)"
Write-Output "Script root: $PSScriptRoot"
Write-Output "Script file: $PSCommandPath"
```

| Biến/biểu thức | Ý nghĩa |
| --- | --- |
| `$PWD` | Current location của PowerShell, là đối tượng `PathInfo`. |
| `(Get-Location).Path` | Chuỗi biểu diễn current location. |
| `$PSScriptRoot` | Thư mục chứa script trong ngữ cảnh file script. |
| `$PSCommandPath` | Đường dẫn file script hiện tại theo ngữ cảnh. |
| `$HOME` | Home directory, **không phải** project root. |

Khi gõ trực tiếp tại prompt, `$PSScriptRoot` có thể rỗng vì không có file script hiện tại. **Đừng kiểm tra đoạn dùng `$PSScriptRoot` bằng cách chép từng dòng ra prompt rồi kết luận file bị lỗi.** Hãy chạy nó **bên trong một file `.ps1`**.

## 8. `Join-Path` và đường dẫn có dấu cách

Một dự án thường chứa tên thư mục có dấu cách:

```text
C:\Projects\Internal Tools\
├── Main.ps1
└── lib\
    └── Shared.ps1
```

Trong `Main.ps1`:

```powershell
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Shared.ps1'

if (-not (Test-Path -LiteralPath $libraryPath -PathType Leaf)) {
    throw "Missing library file: $libraryPath"
}

. $libraryPath
```

- `Join-Path` ghép các thành phần theo quy tắc path/provider.
- `Test-Path -LiteralPath` kiểm tra **đường dẫn literal** thay vì mẫu wildcard.
- `-PathType Leaf` yêu cầu mục tiêu là file/item dạng leaf, không phải directory.
- `throw` tạo terminating error khi không có file.

Đường dẫn được quote theo cú pháp PowerShell; chúng **không bị word-splitting kiểu shell POSIX** khi truyền qua biến. Tuy nhiên, nếu đường dẫn chứa những ký tự đặc biệt với cmdlet, vẫn nên ưu tiên các tham số `-LiteralPath` khi được hỗ trợ.

### Kiểm tra tồn tại không thay thế xử lý lỗi thực tế

Một file có thể bị thay đổi sau `Test-Path`; do đó thao tác dot-source/`Import-Module` vẫn có thể thất bại. Với ứng dụng cần kiểm soát lỗi, dùng `try`/`catch` và `-ErrorAction Stop` cho cmdlet hỗ trợ, đồng thời ghi nhận ngữ cảnh lỗi mà không làm lộ thông tin nhạy cảm.

## 9. Dot-sourcing không phải thao tác đọc dữ liệu thụ động

Câu lệnh:

```powershell
. $libraryPath
```

**thực thi mã PowerShell** trong file. Nếu file có:

```powershell
Set-Location -LiteralPath 'C:\Somewhere'
$ErrorActionPreference = 'SilentlyContinue'
function Get-Item { 'unexpected replacement' }
```

thì khi dot-source ở scope phù hợp, nó có thể **đổi location, thay preference variable hoặc tạo function trùng tên**. Đây không phải file “khai báo vô hại” chỉ vì có đuôi `.ps1`.

### Quy tắc khi viết file dùng dot-source

1. Giữ file tập trung vào định nghĩa function và biến cấu hình cần thiết.
2. Tránh `Set-Location`, thay `PATH`, sửa profile hoặc ghi/đọc file lúc nạp nếu không phải hợp đồng đã công bố.
3. Không tự động in dữ liệu ra pipeline trong giai đoạn nạp.
4. Không tự động `exit` từ file thư viện vì có thể ảnh hưởng caller.
5. Không khai báo function trùng tên cmdlet phổ biến nếu không có lý do rõ.
6. Dùng tên function theo động từ–danh từ nhất quán.
7. Trả lỗi có ngữ cảnh nếu phụ thuộc thiếu; không nuốt lỗi rồi thông báo “nạp thành công”.

**Bảo mật:** Chỉ dot-source file có **nguồn gốc đáng tin**, đặc biệt nếu phiên PowerShell đang chạy với quyền cao. Dot-sourcing mã từ share/thư mục writable bởi người khác có thể làm bên gọi thực thi mã không mong muốn.

## 10. Ví dụ thư viện `.ps1` chỉ khai báo function

Bố cục:

```text
ReportApp/
├── Main.ps1
└── lib/
    └── Greeting.ps1
```

Nội dung `lib/Greeting.ps1`:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "Xin chào, $Name"
}

function Test-LabName {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    -not [string]::IsNullOrWhiteSpace($Name)
}
```

Nội dung `Main.ps1`:

```powershell
$library = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Greeting.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Cannot find library: $library"
}

. $library

if (Test-LabName -Name 'Lan') {
    Get-LabGreeting -Name 'Lan'
}
```

Kết quả:

```text
Xin chào, Lan
```

Đây là mô hình hợp lý khi một **script ứng dụng** dùng vài hàm nội bộ và không cần đóng gói thành module riêng. Nếu số lượng file tăng, nhiều chương trình cùng tái sử dụng hoặc cần kiểm soát public API, mô-đun thường thích hợp hơn.

## 11. Dot-source trong function: vòng đời định nghĩa ngắn hơn

Giả sử bạn viết:

```powershell
function Invoke-LabDemo {
    $library = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Greeting.ps1'

    . $library
    Get-LabGreeting -Name 'Mai'
}

Invoke-LabDemo
```

Vì dot-source chạy trong scope của function, function `Get-LabGreeting` được nạp **trong phạm vi đó**, không mặc định xuất ra scope toàn cục sau khi `Invoke-LabDemo` hoàn thành.

Mô hình này có ích khi chỉ một function cần thư viện phụ trợ và bạn muốn **hạn chế rò tên hàm**. Tuy nhiên, việc dot-source file mỗi lần gọi cũng có thể định nghĩa lại function, làm tăng chi phí và khiến side effect lặp lại.

### Không mặc định dùng `global:` để sửa lỗi scope

Một giải pháp hấp tấp:

```powershell
function global:Get-LabGreeting { ... }
```

có thể khiến tên hàm tồn tại ở global scope ngoài ý định, gây đụng độ giữa các dự án hoặc phiên làm việc. Nếu cần lệnh công khai dùng lại, **module export** thường rõ hợp đồng hơn việc tạo hàng loạt function `global:`.

## 12. Khi nào file `.ps1` là “thư viện” và khi nào nó là “tác vụ”?

Đặt tên file không quyết định hành vi. Hãy phân loại theo **hợp đồng**:

| Loại file | Hành vi thường mong muốn | Cách gọi hợp lý |
| --- | --- | --- |
| File chứa các function dùng chung | Khai báo function, không tự chạy job. | Dot-source từ script caller hoặc đặt trong module. |
| Script chạy tác vụ cụ thể | Nhận tham số, thực thi xử lý, trả output/status. | `& './Task.ps1'`, chạy bằng `pwsh -File ...`, hoặc tương đương. |
| Script module `.psm1` | Có private state, export public command. | `Import-Module`. |
| Module manifest `.psd1` | Mô tả module, version, files, dependencies và export metadata. | `Import-Module` thông qua manifest. |
| Config/data | Chứa dữ liệu cấu hình, không phải lệnh thực thi. | Parser như `Import-PowerShellDataFile`, `ConvertFrom-Json`, `Import-Csv` khi định dạng phù hợp. |

**Không dot-source một file cấu hình không đáng tin chỉ để lấy giá trị biến.** Một `.ps1` là **mã thực thi**. Dữ liệu thuần nên được đọc bằng parser phù hợp với định dạng, không nạp như source code.

## 13. Mô-đun PowerShell là gì?

Một **module** đóng gói các command và state liên quan thành đơn vị tái sử dụng. Các dạng thường gặp:

- **Script module** (`.psm1`): chứa PowerShell function, biến và code khởi tạo module.
- **Module manifest** (`.psd1`): file dữ liệu mô tả metadata, version, root module, dependencies, export.
- **Binary module** (`.dll`): chứa cmdlet hoặc provider được biên dịch.
- **Dynamic module**: có thể tạo trong bộ nhớ với `New-Module` theo những nhu cầu chuyên biệt.

Trong phạm vi bài này, ta tập trung vào **script module `.psm1`** và manifest `.psd1`.

### Khác biệt với dot-sourcing file `.ps1`

Khi nạp module, các function/biến bên trong module thường có **module session state riêng**. Các command được export trở thành điểm truy cập công khai, nhưng không đồng nghĩa tất cả biến nội bộ tự được chèn vào scope của caller.

Điều này cho phép module:

1. Giữ helper nội bộ.
2. Có public API rõ ràng.
3. Quản lý version và dependency.
4. Được phát hiện qua `PSModulePath`.
5. Được kiểm thử và phân phối độc lập với script gọi.

## 14. Kiến trúc phạm vi của mô-đun

```mermaid
flowchart TB
    CALLER["Caller: Main.ps1"]
    IMP["Import-Module MessageTools"]
    MOD["Module session state"]
    PVT["Private helper: Format-LabLabel"]
    PUB["Public function: Get-LabGreeting"]
    EXP["Export-ModuleMember -Function"]
    CALL["MessageTools\\Get-LabGreeting"]

    CALLER --> IMP --> MOD
    MOD --> PVT
    MOD --> PUB
    PUB --> EXP --> CALL
    CALLER --> CALL
    PUB -.-> PVT
```

Điểm khác biệt: caller chỉ cần biết **Get-LabGreeting** là public command. Helper **Format-LabLabel** có thể được module gọi nội bộ mà không cần đưa ra ngoài.

Module scope không phải một “hộp cát bảo mật”. Mã của module vẫn có thể ghi file, gọi mạng, tạo tiến trình hoặc đổi state bên ngoài. Scope giúp **tổ chức** mã và hạn chế va chạm tên, không thay quyền hệ điều hành hay review bảo mật.

## 15. Viết script module `.psm1` tối giản

Bố cục:

```text
MessageTools/
└── MessageTools.psm1
```

Nội dung `MessageTools.psm1`:

```powershell
$script:LabPrefix = 'Xin chào'

function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "$script:LabPrefix, $Name"
}

function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}

Export-ModuleMember -Function 'Get-LabGreeting'
```

Giải thích:

- `$script:LabPrefix` lưu giá trị thuộc **script scope trong ngữ cảnh module**, được các function module truy cập.
- `Get-LabGreeting` là **public function**.
- `Format-LabLabel` là **helper nội bộ**, không được export vì `Export-ModuleMember` chỉ liệt kê `Get-LabGreeting`.
- `Export-ModuleMember` xác định API được xuất ra ngoài module.

Nạp:

```powershell
$modulePath = 'C:\Work\MessageTools\MessageTools.psm1'

Import-Module -Name $modulePath -ErrorAction Stop

Get-LabGreeting -Name 'Lan'
```

Kết quả:

```text
Xin chào, Lan
```

Đường dẫn ví dụ phải được thay bằng đường dẫn thực tế; không mặc định module đã có trên máy.

## 16. `Export-ModuleMember`: kiểm soát public API

Trong module `.psm1`:

```powershell
Export-ModuleMember -Function 'Get-LabGreeting'
```

chỉ định function được export. Có thể xuất nhiều function:

```powershell
Export-ModuleMember -Function @(
    'Get-LabGreeting',
    'Test-LabName'
)
```

PowerShell module có quy tắc export mặc định khi không gọi `Export-ModuleMember`; trong script module, các function/alias có thể được export theo mặc định tùy cấu hình và manifest. **Không nên dựa vào việc “nếu không export tường minh thì helper chắc chắn private”.** Tốt hơn là nêu danh sách public API cụ thể.

### Chỉ export thứ người dùng cần

Các helper như `Read-InternalConfig` hoặc `Convert-InternalValue` thường không cần xuất. Một API nhỏ giúp:

- Giảm khả năng trùng lệnh trong session.
- Dễ document và đặt kiểm thử hợp đồng.
- Tránh người dùng dựa vào function nội bộ sẽ đổi khi nâng cấp.
- Phân biệt thay đổi tương thích với thay đổi breaking.

### Không đặt `Export-ModuleMember` ở file `.ps1` bất kỳ

`Export-ModuleMember` dành cho **ngữ cảnh module**. Dot-source một `.ps1` chứa lệnh này trực tiếp trong scope phiên bình thường có thể gây lỗi vì không có module context phù hợp. Nếu một file helper được dùng cả độc lập và trong module, nên phân tách **khai báo function** khỏi **lệnh export** để tránh phụ thuộc ngữ cảnh.

## 17. Tách Public và Private file trong module

Khi module phát triển, có thể tách file:

```text
MessageTools/
├── MessageTools.psm1
├── Private/
│   └── Format-LabLabel.ps1
└── Public/
    └── Get-LabGreeting.ps1
```

Nội dung `Private/Format-LabLabel.ps1`:

```powershell
function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}
```

Nội dung `Public/Get-LabGreeting.ps1`:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    Format-LabLabel -Text "Xin chào, $Name"
}
```

Nội dung `MessageTools.psm1`:

```powershell
$privateFile = Join-Path -Path $PSScriptRoot -ChildPath 'Private/Format-LabLabel.ps1'
$publicFile = Join-Path -Path $PSScriptRoot -ChildPath 'Public/Get-LabGreeting.ps1'

. $privateFile
. $publicFile

Export-ModuleMember -Function 'Get-LabGreeting'
```

**Điểm then chốt:** Dot-sourcing **bên trong module** làm các function từ file phụ được định nghĩa trong **module scope**, không trực tiếp trong scope người dùng import module.

Do đó, hai phương pháp **bổ sung cho nhau**:

- Bên trong `.psm1`, dùng dot-sourcing để tổ chức code thành nhiều file.
- Bên ngoài module, dùng `Import-Module` để nạp gói chức năng và public API đã export.

### Không tự động dot-source mọi file trong thư mục không tin cậy

Một pattern có thể bắt gặp:

```powershell
Get-ChildItem -Path './Private' -Filter '*.ps1' | ForEach-Object {
    . $_.FullName
}
```

Nó có hai vấn đề cần xem xét: đường dẫn phụ thuộc CWD và mọi `.ps1` trong thư mục đều bị **thực thi**. Nếu có người khác chèn thêm file, việc import module có thể chạy mã ngoài ý muốn.

Khi số file nhỏ hoặc yêu cầu an toàn cao, **liệt kê file helper tường minh** như ví dụ ở trên, lưu trong thư mục source đã được kiểm soát và review thay đổi trước khi phát hành.

## 18. `Import-Module`: nạp module theo tên hoặc đường dẫn

Hai dạng phổ biến:

```powershell
# Nạp theo tên nếu module nằm ở nơi PowerShell có thể tìm.
Import-Module -Name 'MessageTools' -ErrorAction Stop

# Nạp theo đường dẫn cụ thể.
$moduleFile = Join-Path -Path $PSScriptRoot -ChildPath 'MessageTools/MessageTools.psm1'
Import-Module -Name $moduleFile -ErrorAction Stop
```

Khi viết script ứng dụng, dùng `$PSScriptRoot` giúp không phụ thuộc CWD. Nếu cần chạy độc lập với file `.ps1` cụ thể, truyền đường dẫn root bằng tham số rõ ràng.

### Kiểm tra module đã được import

```powershell
Get-Module -Name 'MessageTools'
```

Đây là những module đã được nạp trong session hiện tại. Để tìm module có thể nạp nhưng chưa import:

```powershell
Get-Module -ListAvailable -Name 'MessageTools'
```

`-ListAvailable` phụ thuộc thư mục tìm kiếm và metadata module. Nếu module nằm ở đường dẫn không thuộc `PSModulePath`, bạn vẫn có thể nạp bằng **đường dẫn trực tiếp** mà không cần thêm vào biến môi trường toàn cục.

### Xem các command được export

```powershell
Get-Command -Module 'MessageTools'
```

Cách này giúp xác minh bạn đã import đúng module và đúng public API, thay vì chỉ thấy một function trùng tên tồn tại từ trước.

## 19. Mã top-level trong module chạy lúc import

Tương tự dot-sourcing, `Import-Module` không phải thao tác “chỉ tải định nghĩa”. File `.psm1` có thể có code top-level chạy khi module được nạp:

```powershell
# Tránh lạm dụng side effect lúc import:
$script:Cache = @{}

function Get-LabGreeting {
    param([string] $Name)
    "Xin chào, $Name"
}

Export-ModuleMember -Function 'Get-LabGreeting'
```

Việc khởi tạo một cấu trúc dữ liệu nội bộ đơn giản thường có thể chấp nhận. Nhưng những thao tác sau đáng cân nhắc kỹ khi xảy ra trong **import phase**:

- Ghi hoặc xóa file trên đĩa.
- Gọi mạng hoặc dịch vụ cần credential.
- Chạy installer hoặc native executable.
- Thay `$env:PATH`, provider location hoặc preference toàn phiên.
- In text lên success pipeline.
- Đặt biến toàn cục hoặc sửa profile.

Mẫu thiết kế tốt: giữ **import rẻ và dễ dự đoán**; đưa hoạt động tốn chi phí hoặc có side effect vào function công khai như `Initialize-LabWorkspace`, để caller quyết định thời điểm gọi.

## 20. Tên lệnh bị trùng và module-qualified command

Nhiều module có thể export command cùng tên. PowerShell có quy tắc **command precedence** giữa alias, function, cmdlet và chương trình native; lệnh import sau hoặc định nghĩa cục bộ cũng có thể ảnh hưởng tên nào được gọi.

Để điều tra:

```powershell
Get-Command -Name 'Get-LabGreeting' -All
```

Nếu muốn gọi lệnh theo module cụ thể, PowerShell hỗ trợ tên dạng:

```powershell
MessageTools\Get-LabGreeting -Name 'Lan'
```

Dấu `\` ở đây là **module qualification** giữa tên module và command, không phải đường dẫn filesystem tới file `.psm1`.

### Ngăn ghi đè tên ở import

`Import-Module` có những tùy chọn như `-NoClobber` để tránh đưa command export vào session khi bị trùng theo quy tắc tương ứng. Tuy nhiên, một chiến lược bền vững hơn là:

1. Đặt tên module và function đặc trưng, nhất quán.
2. Chỉ export API thật sự cần.
3. Dùng `Get-Command -All` để kiểm tra khi nghi ngờ.
4. Dùng module-qualified invocation khi có xung đột.
5. Viết test xác nhận command nguồn đúng module.

## 21. `PSModulePath` và cơ chế tìm module

PowerShell tìm module dựa trên tập thư mục trong biến môi trường:

```powershell
$env:PSModulePath
```

Giá trị gồm nhiều thư mục phân cách theo **ký tự phân cách đường dẫn môi trường** của hệ điều hành. Trên Windows thường dùng dấu chấm phẩy `;`, còn Unix-like thường dùng dấu hai chấm `:`.

Nếu cần xem từng mục một cách đa nền tảng:

```powershell
$separator = [regex]::Escape([string][System.IO.Path]::PathSeparator)
$env:PSModulePath -split $separator
```

Một bố cục phổ biến khi cài module theo tên:

```text
SomeModuleDirectoryOnPSModulePath/
└── MessageTools/
    ├── MessageTools.psd1
    └── MessageTools.psm1
```

PowerShell có thể phát hiện module theo tên `MessageTools` khi thư mục module nằm dưới một mục của `PSModulePath` và cấu trúc phù hợp với cơ chế tìm kiếm.

### Tránh sửa biến PSModulePath hệ thống chỉ để chạy một script

Nếu module được đóng gói cùng ứng dụng, bạn có thể import bằng **đường dẫn rõ ràng** thay vì sửa environment toàn máy:

```powershell
$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'
Import-Module -Name $moduleFile -ErrorAction Stop
```

Cách này giúp app ít phụ thuộc cài đặt global, dễ chạy trong CI và không làm ảnh hưởng các script khác. Khi cần phân phối lâu dài, hãy cài module theo một thư mục chuẩn và quản lý version.

## 22. Autoloading có ích nhưng không thay thế phụ thuộc tường minh

Trong các phiên PowerShell hiện đại, module có thể được **nạp tự động** khi người dùng gọi một command mà PowerShell phát hiện thuộc module có sẵn, tùy cấu hình như `$PSModuleAutoLoadingPreference` và cơ chế tìm module.

Ví dụ:

```powershell
Get-Command -Name 'Get-LabGreeting'
```

có thể giúp khám phá command thuộc module đã có sẵn, nhưng khả năng tự nạp một module không phải hợp đồng ổn định cho mọi môi trường.

**Khi một script phụ thuộc module bắt buộc**, nên nạp rõ:

```powershell
Import-Module -Name 'MessageTools' -ErrorAction Stop
```

Ưu điểm:

- Thất bại sớm nếu module không tồn tại.
- Xác định rõ dependency.
- Dễ ghi log module version đã được nạp.
- Tránh hiện tượng script “tình cờ chạy được” vì một phiên người dùng có profile đặc biệt.

Đặc biệt trong CI/container, đừng giả định module PowerShell cài trên máy phát triển đã có sẵn ở runner.

## 23. Module manifest `.psd1` dùng để làm gì?

Manifest mô tả metadata và cấu hình của module. Bố cục phổ biến:

```text
MessageTools/
├── MessageTools.psd1
├── MessageTools.psm1
├── Private/
│   └── Format-LabLabel.ps1
└── Public/
    └── Get-LabGreeting.ps1
```

Một manifest thường có các trường:

| Trường | Vai trò |
| --- | --- |
| `RootModule` | File module chính, ví dụ `MessageTools.psm1`. |
| `ModuleVersion` | Phiên bản của module. |
| `GUID` | Định danh module. |
| `Author`, `Description` | Metadata cho người dùng và công cụ quản lý. |
| `FunctionsToExport` | Danh sách function được công bố. |
| `CmdletsToExport`, `AliasesToExport`, `VariablesToExport` | Kiểm soát các loại lệnh/thành phần được export khác. |
| `RequiredModules` | Các module phụ thuộc cần thiết. |
| `PowerShellVersion` | Phiên bản PowerShell tối thiểu yêu cầu khi được đặt phù hợp. |

Không phải manifest nào cũng cần mọi trường. Manifest là **mô hình metadata**, không phải lý do để nạp bất kỳ file `.psd1` nào không rõ nguồn gốc.

### Tạo manifest bằng cmdlet

Trong một thư mục module mới do bạn kiểm soát:

```powershell
$moduleDir = 'C:\Work\MessageTools'
$manifest = Join-Path -Path $moduleDir -ChildPath 'MessageTools.psd1'

# Chỉ chạy khi thư mục đã được tạo và manifest chưa tồn tại.
if (Test-Path -LiteralPath $manifest) {
    throw "Manifest already exists: $manifest"
}

New-ModuleManifest `
    -Path $manifest `
    -RootModule 'MessageTools.psm1' `
    -ModuleVersion '1.0.0' `
    -Author 'Training Team' `
    -Description 'Demo module for shell lessons' `
    -FunctionsToExport @('Get-LabGreeting')
```

`New-ModuleManifest` có thể sinh những trường metadata mặc định, trong đó có GUID phù hợp; bạn không cần tự ghi một GUID giả hoặc dùng chung cho mọi module.

**Đây là ví dụ thao tác tạo file**: nó chỉ nên được chạy sau khi người học xác minh đúng directory, quyền ghi và tên manifest. Không chạy trên một module sản xuất đang tồn tại chỉ để thực hành.

## 24. Xác thực và import module qua manifest

Sau khi có manifest và `.psm1`:

```powershell
$manifest = 'C:\Work\MessageTools\MessageTools.psd1'

Test-ModuleManifest -Path $manifest
Import-Module -Name $manifest -ErrorAction Stop

Get-Module -Name 'MessageTools'
Get-Command -Module 'MessageTools'
```

`Test-ModuleManifest` giúp kiểm tra manifest và những điều kiện liên quan đến khả năng dùng module; nó **không** chứng minh rằng toàn bộ logic công việc an toàn hoặc không có lỗi nghiệp vụ.

### Export ở hai lớp

Nếu dùng cả:

```powershell
# Trong .psm1:
Export-ModuleMember -Function 'Get-LabGreeting'
```

và:

```powershell
# Trong manifest:
FunctionsToExport = @('Get-LabGreeting')
```

thì nên giữ hai danh sách **nhất quán**. Manifest cung cấp metadata phục vụ khám phá/kiểm soát export, còn mã module xác định những thành phần có thể export từ bên trong.

Đừng cho rằng chỉ sửa tên trong manifest có thể tự tạo một function mà `.psm1` chưa định nghĩa hoặc chưa export hợp lệ.

## 25. `Import-Module -Force` và `Remove-Module`

Trong lúc phát triển, bạn có thể sửa nội dung `.psm1` rồi muốn import lại:

```powershell
Import-Module -Name 'MessageTools' -Force
```

`-Force` yêu cầu import lại module theo quy tắc của PowerShell, hữu ích để thử thay đổi. Nhưng nó **không** phải thao tác “đặt lại hoàn toàn mọi thứ”:

- Các biến/global side effect đã tạo trước đó có thể vẫn tồn tại.
- Đối tượng được caller giữ từ phiên module cũ có thể còn tham chiếu tới giá trị đã được tạo.
- Module phụ thuộc hoặc nested module có thể có vòng đời/phiên bản riêng.
- Function/module đã được import theo cách khác có thể tạo xung đột.
- Không thể giả định mọi tài nguyên ngoài process đã được cleanup.

Có thể gỡ module khỏi session:

```powershell
Remove-Module -Name 'MessageTools' -ErrorAction Stop
```

Điều này làm các command export từ module không còn được import trong session theo quy tắc tương ứng, **không xóa file module khỏi đĩa** và không tự đảo ngược các side effect như ghi file hay gọi mạng.

### Phương pháp kiểm thử sạch hơn

Với bài kiểm tra có yêu cầu cách ly:

```powershell
pwsh -NoProfile -File './Test-Module.ps1'
```

trong máy có PowerShell 7 (`pwsh`). Trên Windows PowerShell 5.1, có thể dùng `powershell.exe -NoProfile -File ...` khi môi trường cung cấp lệnh đó.

Mỗi process mới có session state riêng, giúp tránh phụ thuộc những function hoặc module đã được import trong terminal trước đó.

## 26. Version và phụ thuộc module

Một script có thể vô tình chạy với module có API khác dự tính nếu nhiều phiên bản cùng được cài. Hãy kiểm tra version đã nạp:

```powershell
Get-Module -Name 'MessageTools' |
    Select-Object Name, Version, Path
```

PowerShell hỗ trợ các cách ràng buộc version trong câu lệnh `Import-Module` và manifest. Ví dụ chọn phiên bản tối thiểu theo khả năng của PowerShell:

```powershell
Import-Module -Name 'MessageTools' -MinimumVersion '1.0.0' -ErrorAction Stop
```

Đây là **ràng buộc tối thiểu**, không phải bảo đảm chỉ nạp chính xác `1.0.0`; nếu ứng dụng yêu cầu một phiên bản chính xác hoặc giới hạn tối đa, phải dùng cơ chế version phù hợp và kiểm thử với module đã chọn.

### Phân phối module theo phiên bản

Một số cơ chế quản lý module cho phép nhiều thư mục version nằm dưới module directory:

```text
MessageTools/
├── 1.0.0/
│   ├── MessageTools.psd1
│   └── MessageTools.psm1
└── 1.1.0/
    ├── MessageTools.psd1
    └── MessageTools.psm1
```

Cơ chế tìm kiếm và chọn version tùy đường dẫn, PowerShell và cách import. Trong môi trường CI, nên khai báo **module cần cài**, nguồn phân phối đáng tin, phiên bản đã kiểm chứng và cách xác minh checksum/chữ ký khi phù hợp.

## 27. `using module` khác `Import-Module`

PowerShell hỗ trợ từ khóa:

```powershell
using module MessageTools
```

Nó có vai trò đặc biệt khi cần làm cho **class hoặc enum định nghĩa trong script module** khả dụng ở **parse time**. `using module` được xử lý trong giai đoạn phân tích script và có các ràng buộc về vị trí/cách khai báo đường dẫn.

Trong khi đó:

```powershell
Import-Module -Name 'MessageTools'
```

là một **lệnh runtime** được dùng phổ biến để nạp các function, cmdlet và alias của module.

### Khi nào chọn cách nào?

- Cần **function/cmdlet thông thường**: `Import-Module` thường là lựa chọn dễ hiểu.
- Cần tham chiếu trực tiếp **PowerShell class/enum trong cú pháp type** của file đang được parse: `using module` có thể cần thiết.
- Không chuyển tùy tiện `using module` vào trong `if` hoặc function rồi trông chờ nó hoạt động như runtime import; nó có yêu cầu về vị trí ở đầu script.

Đối với bài học này, phần ví dụ chủ yếu sử dụng **function** nên `Import-Module` là trọng tâm.

## 28. Scope modifier `global:`, `script:` và `private:` cần thận trọng

PowerShell cho phép nêu rõ phạm vi biến hoặc function:

```powershell
$global:SessionFlag = $true
$script:Cache = @{}
```

Nhưng dùng scope modifier không phải giải pháp thay thế thiết kế module:

- `global:` có thể tạo hoặc thay giá trị ở scope chung của phiên, gây xung đột.
- `script:` mô tả script scope theo ngữ cảnh; **trong module** nó gắn với module session state và thích hợp cho state nội bộ.
- `private:` có những quy tắc về visibility trong phạm vi, không tương đương một cơ chế bảo mật chống mã tùy ý cùng quyền.
- Function public nên được điều khiển bằng API export, không bằng cách rải `global:` vào file `.ps1`.

Ví dụ state nội bộ module:

```powershell
$script:InvocationCount = 0

function Get-LabInvocationCount {
    $script:InvocationCount++
    $script:InvocationCount
}

Export-ModuleMember -Function 'Get-LabInvocationCount'
```

Caller có thể gọi function để đọc giá trị, nhưng không nên dựa vào việc sửa trực tiếp biến `InvocationCount` trong scope của caller để điều khiển module.

## 29. Phân biệt output, return và mã lỗi trong thư viện PowerShell

Một function PowerShell có thể tạo output bằng biểu thức hoặc `Write-Output`:

```powershell
function Get-LabSum {
    param(
        [int] $A,
        [int] $B
    )

    $A + $B
}
```

Gọi:

```powershell
$result = Get-LabSum -A 2 -B 3
```

`$result` nhận `5`. Nhưng đây là **dữ liệu output**, không phải exit code.

### `return` không phải lệnh đặt mã thoát native

Trong PowerShell, `return $value` kết thúc phần thực thi function theo ngữ cảnh và gửi giá trị ra pipeline. Nó **không** có cùng ý nghĩa với `exit N` của một tiến trình native/POSIX.

```powershell
function Get-LabAnswer {
    return 42
}
```

Đoạn này trả **giá trị 42** cho caller, không đặt `$LASTEXITCODE=42`.

### Lỗi trong function/module

Có thể dùng:

```powershell
function Get-LabConfig {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Configuration not found: $Path"
    }

    Get-Content -LiteralPath $Path -ErrorAction Stop
}
```

`throw` tạo terminating error. Khi gọi lệnh native bên trong function, đọc `$LASTEXITCODE` **ngay sau** native command nếu cần mã số. `$?` của PowerShell là Boolean theo quy tắc lệnh/câu lệnh gần nhất, không phải số exit code giống Bash.

## 30. Chuyển tiếp lỗi giữa module và script ứng dụng

Giả sử `MessageTools` export `Get-LabConfig`. Script dùng module có thể:

```powershell
$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'

try {
    Import-Module -Name $moduleFile -ErrorAction Stop
    $configFile = Join-Path $PSScriptRoot 'config/settings.txt'
    $config = Get-LabConfig -Path $configFile
}
catch {
    Write-Error "Cannot initialize report: $($_.Exception.Message)"
    exit 3
}

Write-Output $config
```

**Lưu ý:** `exit 3` nên được dùng ở **script ứng dụng chạy như một tác vụ**, không chép nguyên vào file thư viện dự định dot-source tại prompt. Một module công khai thường nên **ném lỗi hoặc trả kết quả theo hợp đồng**, để caller lựa chọn retry, báo lỗi hay kết thúc.

### Nếu module gọi chương trình native

```powershell
function Invoke-LabNativeCheck {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string] $Executable)

    & $Executable '--version'
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native tool failed with code $code"
    }
}
```

Đây là ví dụ dạng API. Trong sản xuất, cần xác thực đường dẫn executable, tham số và chẩn đoán; không chạy một tên chương trình do nguồn không tin cậy cung cấp mà không kiểm soát.

## 31. Module name và API command naming

PowerShell khuyến khích đặt tên function theo dạng **Verb-Noun** như `Get-LabGreeting` hoặc `Test-LabName`, với động từ phù hợp danh sách được công nhận.

```powershell
Get-Verb
```

giúp tra cứu verb được khuyến nghị. Tên rõ ràng có giá trị thực tế:

- `Get-` cho thao tác lấy dữ liệu.
- `Test-` cho kiểm tra điều kiện.
- `Set-` cho thay đổi giá trị.
- `Invoke-` cho tác vụ thực thi.
- `New-` cho tạo đối tượng/tài nguyên.

Không cần dùng tên `Get-Item` hoặc `Select-Object` cho hàm ứng dụng riêng vì những tên đó đã thuộc command phổ biến. Tên rõ có namespace nghiệp vụ giúp tránh vô tình che cmdlet.

### Thiết kế tham số theo chuẩn PowerShell

Function public nên cân nhắc:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Name
    )

    "Xin chào, $Name"
}
```

`[CmdletBinding()]` biến function thành **advanced function** với hỗ trợ common parameters như `-Verbose`, `-ErrorAction` theo quy tắc PowerShell. Các thuộc tính validation giúp xác định hợp đồng trước khi thực hiện logic.

## 32. Đường dẫn module chứa ký tự đặc biệt

PowerShell có cú pháp wildcard trong nhiều cmdlet. Khi làm việc với đường dẫn chứa `[` hoặc `]`, việc dùng `-LiteralPath` ở thao tác đọc/kiểm tra là quan trọng:

```powershell
$moduleDir = 'C:\Projects\[Training]\MessageTools'
$moduleFile = Join-Path -Path $moduleDir -ChildPath 'MessageTools.psm1'

if (-not (Test-Path -LiteralPath $moduleFile -PathType Leaf)) {
    throw "Module file not found: $moduleFile"
}
```

Khi dùng `Import-Module -Name $moduleFile`, phải hiểu **quy tắc nhận diện Name/path của chính cmdlet** theo phiên bản. Việc quote một chuỗi chỉ bảo vệ ở **lớp parser**, không tự biến mọi tham số của cmdlet thành literal-path.

Đối với đường dẫn chứa wildcard characters hoặc môi trường đặc biệt, kiểm thử trực tiếp trên phiên bản mục tiêu và cân nhắc layout không chứa tên có ý nghĩa wildcard cho thành phần module.

### Symlink và module path

`$PSScriptRoot` giúp gắn path với file script theo ngữ cảnh, nhưng nếu script/module được truy cập qua symlink, đường dẫn quan sát được và thư mục file đích có thể khác tùy cơ chế giải quyết của PowerShell/hệ điều hành. Nếu ứng dụng cần tài nguyên theo **install root** ổn định, nên truyền hoặc cấu hình root thay vì đoán tất cả trường hợp từ symlink.

## 33. Thư viện, module và bài toán bảo mật

Cả hai câu lệnh đều có khả năng **thực thi mã**:

```powershell
. $libraryFile
Import-Module -Name $moduleFile
```

Do đó:

1. **Không dot-source file tải từ Internet hoặc share không tin cậy** khi chưa kiểm tra nguồn và nội dung.
2. **Không import module chỉ dựa vào tên** nếu `PSModulePath` có thư mục writable bởi người khác hoặc môi trường có nguy cơ module giả mạo.
3. Không cho module tự chạy `Invoke-Expression` với dữ liệu đầu vào tùy ý.
4. Không dùng `Set-ExecutionPolicy Unrestricted` như câu trả lời mặc định cho mọi lỗi nạp script.
5. Hiểu rằng **execution policy không phải ranh giới bảo mật** chống mã độc.
6. Với mã tổ chức cần tin cậy, dùng quản lý nguồn, review, code signing/checksum phù hợp, quyền thư mục và phân phối phiên bản được kiểm soát.
7. Khi debug, chỉ ghi đường dẫn/module version và thông tin cần thiết; không in token, mật khẩu hay connection string.

### Kiểm tra execution policy

```powershell
Get-ExecutionPolicy -List
```

Trên Windows, chính sách có thể chịu kiểm soát Group Policy và cơ chế đánh dấu file tải từ Internet. Nếu một file đáng tin bị chặn, tìm **nguyên nhân và quy định của tổ chức** trước khi thay đổi chính sách. Không mặc định bypass security control để chạy bài thực hành.

## 34. Module không thay thế quyền truy cập hệ điều hành

`Export-ModuleMember` chỉ quyết định command nào được export qua API module; nó không ngăn mã đang chạy với cùng quyền user truy cập file hoặc gọi native command theo khả năng của tiến trình.

Tương tự:

- `private` trong module không phải sandbox.
- `Remove-Module` không tự gỡ bỏ file đã tạo.
- Một function chỉ đọc theo thiết kế vẫn có thể gọi helper gây side effect nếu helper làm điều đó.
- Một module đã import có thể gắn event handler, mở resource hoặc tạo state cần cleanup riêng.
- Chạy với quyền Administrator/Root khiến mọi code được import có quyền cao tương ứng.

**Ranh giới bảo mật thực** đến từ quyền hệ điều hành, isolation, policy phân phối, quản lý nguồn tin cậy và review code — không từ tên file `.ps1`/`.psm1`.

## 35. Kiểm thử dot-sourcing trong phiên mới

Một test đơn giản cần xác nhận:

1. File thư viện có thể được dot-source thành công.
2. Public function được khai báo đúng.
3. Function xử lý dữ liệu hợp lệ.
4. Không có output/side effect bất ngờ lúc import.
5. Khi chạy file bằng `&` thay vì `.`, định nghĩa không tự rò sang caller scope.

Một bài kiểm tra viết trong file `Test-DotSource.ps1`:

```powershell
$ErrorActionPreference = 'Stop'

$library = Join-Path $PSScriptRoot 'lib/Greeting.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Missing library file: $library"
}

. $library

$actual = Get-LabGreeting -Name 'Lan'

if ($actual -ne 'Xin chào, Lan') {
    throw "Unexpected greeting: $actual"
}

Write-Output 'PASS: dot-sourcing and function output'
```

Chạy trong process riêng nếu đã cài PowerShell 7:

```powershell
pwsh -NoProfile -File './Test-DotSource.ps1'
```

Trên Windows PowerShell 5.1, dùng `powershell.exe -NoProfile -File ...` nếu đó là runtime cần hỗ trợ. Tác vụ test không nên dựa vào những function vô tình đã có trong profile người dùng.

## 36. Kiểm thử module và API được export

Một bài kiểm tra module tối thiểu trong file `Test-Module.ps1`:

```powershell
$ErrorActionPreference = 'Stop'

$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'

Import-Module -Name $moduleFile -Force -ErrorAction Stop

$public = Get-Command -Name 'Get-LabGreeting' -Module 'MessageTools' -ErrorAction Stop

if ($public.Name -ne 'Get-LabGreeting') {
    throw 'Public command name mismatch'
}

$actual = MessageTools\Get-LabGreeting -Name 'Lan'

if ($actual -ne 'Xin chào, Lan') {
    throw "Unexpected output: $actual"
}

$allExports = @(Get-Command -Module 'MessageTools')

if ($allExports.Name -contains 'Format-LabLabel') {
    throw 'Private helper was unexpectedly exported'
}

Write-Output 'PASS: module public API'
```

**Lưu ý cấu hình ví dụ:** Code này giả định module demo có file `.psm1` đúng đường dẫn, export `Get-LabGreeting` và helper không export. Nếu bạn dùng cấu trúc `MessageTools.psm1` ở mục 15, lời gọi `Get-LabGreeting` trả chuỗi dự kiến.

### Nên kiểm thử thêm

- Gọi function khi thiếu tham số bắt buộc.
- Đầu vào rỗng, Unicode và tên file có dấu cách.
- Import nhiều lần theo cách ứng dụng thực hiện.
- Import thất bại khi thiếu file helper.
- Public API không trùng với cmdlet có sẵn.
- Module version/PowerShell version phù hợp.
- Không có side effect không mong muốn khi import.

## 37. Lab tự chứa: tạo thư mục thực hành mới

Nếu bạn muốn thử mà không chỉnh sửa dự án đang dùng, có thể tạo một **thư mục mới duy nhất** dưới thư mục tạm:

```powershell
$labRoot = Join-Path ([System.IO.Path]::GetTempPath()) (
    'pwsh-library-lab-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $labRoot -ErrorAction Stop | Out-Null

$libraryFile = Join-Path $labRoot 'Greeting.ps1'
$moduleDir = Join-Path $labRoot 'MessageTools'

New-Item -ItemType Directory -Path $moduleDir -ErrorAction Stop | Out-Null

Write-Output "Lab root: $labRoot"
```

Đoạn này **tạo thư mục thật khi người học chủ động chạy**, không đụng project khác. Tên dùng GUID mới để giảm nguy cơ trùng. Không tự xóa để người học có thể xem kết quả.

### Viết thư viện vào lab

```powershell
@'
function Get-LabGreeting {
    param([string] $Name)
    "Xin chào, $Name"
}
'@ | Set-Content -LiteralPath $libraryFile -Encoding utf8
```

Delimiter `@'` và `'@` tạo **single-quoted here-string**: nội dung được giữ literal, các biến `$Name` bên trong **không bị mở rộng khi tạo file**.

### Thử dot-source

```powershell
. $libraryFile

Get-LabGreeting -Name 'Lan'
```

Kết quả dự kiến:

```text
Xin chào, Lan
```

### Thử module độc lập

```powershell
$moduleFile = Join-Path $moduleDir 'MessageTools.psm1'

@'
function Get-LabGreeting {
    param([string] $Name)
    "Module chào $Name"
}

function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}

Export-ModuleMember -Function 'Get-LabGreeting'
'@ | Set-Content -LiteralPath $moduleFile -Encoding utf8

Import-Module -Name $moduleFile -ErrorAction Stop

MessageTools\Get-LabGreeting -Name 'Lan'
Get-Command -Module 'MessageTools'
```

Kết quả từ lời gọi module-qualified dự kiến:

```text
Module chào Lan
```

Trong phiên đã dot-source function cùng tên ở bước trước, việc gọi `Get-LabGreeting` **không có module qualification** có thể chịu ảnh hưởng xung đột tên. Do vậy lab chủ động dùng `MessageTools\Get-LabGreeting` để kiểm tra đúng function của module.

### Không tự động dọn dẹp dữ liệu học viên

Bạn có thể giữ lại `$labRoot` để xem nội dung. Nếu muốn xóa sau học, hãy xác minh **đúng đường dẫn và dữ liệu bên trong** trước khi sử dụng lệnh xóa. Bài không khuyến khích `Remove-Item -Recurse -Force` trên một biến root chưa kiểm soát.

## 38. Khi nào nên chọn dot-sourcing hoặc module?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một script có 2–3 hàm helper, chỉ dùng nội bộ. | Dot-source `.ps1`. | Đơn giản, ít cấu trúc, dễ đọc. |
| Nhiều script dùng chung một API. | Script module `.psm1`. | Dễ tái sử dụng, export rõ. |
| Cần private helper và state nội bộ. | Module. | Module session state và API export. |
| Cần phát hành/version/phụ thuộc. | Module + manifest `.psd1`. | Metadata và quản lý phiên bản. |
| Cần nạp class/enum vào compile/parse-time của script. | `using module` khi phù hợp. | Khác runtime `Import-Module`. |
| Chỉ muốn chạy một tác vụ độc lập. | `& './Task.ps1'` hoặc `pwsh -File`. | Không cần nạp định nghĩa vào scope caller. |
| File đầu vào là JSON/CSV/config data. | Parser dữ liệu, không dot-source. | Tránh thực thi dữ liệu như code. |
| Tool chạy trong CI ở nơi không cài module toàn cục. | Import bằng đường dẫn bên cạnh script hoặc đóng gói dependency. | Giảm phụ thuộc môi trường. |
| Mã được lấy từ nguồn không tin cậy. | Không thực thi cho tới khi xác minh. | Dot-source và import đều có thể chạy code. |

**Không nhất thiết phải chọn một trong hai ở toàn bộ dự án.** Một module `.psm1` thường dot-source nhiều file helper **bên trong module**, rồi export một API nhỏ ra ngoài.

## 39. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân điển hình | Cách khắc phục |
| --- | --- | --- |
| `. .\lib.ps1` chạy từ repo, lỗi khi chạy từ nơi khác. | Đường dẫn tương đối tính theo CWD. | Dùng `Join-Path $PSScriptRoot ...` trong file script. |
| `& .\lib.ps1` chạy xong nhưng function không xuất hiện ở caller. | Call operator tạo script scope riêng. | Dùng dot-sourcing khi thực sự cần định nghĩa trong current scope. |
| Dot-source thành công nhưng biến/function rò ra toàn phiên. | File thực thi trong scope caller. | Chuyển sang module hoặc dot-source trong phạm vi giới hạn. |
| Một file library in text làm hỏng JSON output. | Code top-level ghi ra success pipeline. | Giữ import sạch, chỉ định nghĩa function/khởi tạo cần thiết. |
| `Get-LabGreeting` gọi nhầm function. | Trùng tên giữa function local và module export. | `Get-Command -All`, module-qualified command. |
| Helper xuất hiện trong `Get-Command -Module ...`. | Module export mặc định hoặc danh sách export quá rộng. | `Export-ModuleMember -Function` rõ ràng, manifest tương ứng. |
| Import module không được tìm thấy dù folder tồn tại. | Folder không nằm dưới `PSModulePath` hoặc layout sai. | Import bằng path trực tiếp hoặc cài module đúng layout. |
| `Export-ModuleMember` báo lỗi khi dot-source `.ps1`. | Dùng lệnh export ngoài module context. | Giữ export trong `.psm1`, không đặt trong helper độc lập. |
| Import lại bằng `-Force` nhưng side effect còn. | Reload module không đảo mọi thay đổi ngoài module. | Test process mới, thiết kế cleanup rõ. |
| `Remove-Module` nhưng file module vẫn còn. | Gỡ khỏi session không phải uninstall. | Quản lý gói cài đặt/file bằng quy trình riêng. |
| `using module` không hoạt động khi đặt trong function. | Là statement parse-time với ràng buộc vị trí. | Đặt đúng đầu script hoặc dùng runtime `Import-Module` cho function. |
| `$PSScriptRoot` rỗng khi chạy ở prompt. | Không có ngữ cảnh file script. | Thực hiện trong file `.ps1` hoặc nhận root rõ. |
| Script chỉ chạy trên máy phát triển. | Phụ thuộc profile, module global hoặc version khác. | `-NoProfile`, khai báo dependency, test môi trường sạch. |
| Dot-source module helper từ thư mục writable công khai. | Mã không tin cậy có thể được thực thi khi import. | Chỉ nạp file được review và kiểm soát quyền thư mục. |
| PowerShell script báo thành công dù native tool thất bại. | Không kiểm tra `$LASTEXITCODE` sau lời gọi native. | Lưu và phân loại mã ngay theo hợp đồng công cụ. |

## 40. Bài tập tự kiểm tra

### Bài 1 — Cú pháp dot-source

**Hỏi:** Trong PowerShell, `. .\Shared.ps1` khác `.\Shared.ps1` thế nào?

**Đáp án:** `. .\Shared.ps1` có dấu chấm operator rồi khoảng trắng, chạy file trong current scope. `.\Shared.ps1` là đường dẫn tương đối để **thực thi** script, không phải dot-source.

### Bài 2 — Call operator

**Hỏi:** Vì sao `& './Shared.ps1'` có thể chạy bình thường nhưng function khai báo trong file không tồn tại ở scope caller sau đó?

**Đáp án:** Script chạy với script scope riêng; function local thường không được giữ trong caller scope. Dot-sourcing được dùng khi muốn định nghĩa trong current scope.

### Bài 3 — `$PSScriptRoot`

**Hỏi:** Một file `Main.ps1` chạy từ `C:\Temp` nhưng đặt trong `C:\Work\ReportApp`. Làm sao tìm file `lib/Greeting.ps1` cạnh script?

**Đáp án:**

```powershell
$library = Join-Path $PSScriptRoot 'lib/Greeting.ps1'
. $library
```

### Bài 4 — Scope function

**Hỏi:** Dot-source một file trong thân function có tự làm các function mới xuất hiện global không?

**Đáp án:** Không. Nó chạy trong scope tại điểm dot-source, ở đây thường là scope của function.

### Bài 5 — Module và dot-sourcing

**Hỏi:** Điểm khác quan trọng giữa `. './Shared.ps1'` và `Import-Module './MessageTools.psm1'` là gì?

**Đáp án:** Dot-sourcing chạy code trong current scope; `Import-Module` nạp module với module session state và API export. Cả hai đều có thể thực thi code top-level.

### Bài 6 — Private helper

**Hỏi:** Trong module có `Get-LabGreeting` và `Format-LabLabel`, làm sao chỉ export một function?

**Đáp án:**

```powershell
Export-ModuleMember -Function 'Get-LabGreeting'
```

Đặt câu lệnh bên trong `.psm1` và giữ manifest tương thích nếu có.

### Bài 7 — Module import path

**Hỏi:** Module nằm cạnh script, nhưng không có trong `PSModulePath`. Có bắt buộc thêm path toàn cục không?

**Đáp án:** Không. Có thể import bằng đường dẫn file `.psm1` hoặc `.psd1` được tính từ `$PSScriptRoot`.

### Bài 8 — Kiểm tra API

**Hỏi:** Dùng lệnh nào để xem các command export từ `MessageTools`?

**Đáp án:**

```powershell
Get-Command -Module 'MessageTools'
```

### Bài 9 — Command collision

**Hỏi:** Khi hai module export function `Get-LabGreeting`, làm sao gọi đúng command của module `MessageTools`?

**Đáp án:**

```powershell
MessageTools\Get-LabGreeting -Name 'Lan'
```

Đồng thời dùng `Get-Command -All` để điều tra command precedence.

### Bài 10 — Module manifest

**Hỏi:** `RootModule` và `FunctionsToExport` trong `.psd1` để làm gì?

**Đáp án:** `RootModule` chỉ file module chính; `FunctionsToExport` mô tả danh sách function được công bố/giới hạn export theo cơ chế manifest.

### Bài 11 — `Remove-Module`

**Hỏi:** `Remove-Module MessageTools` có xóa file `.psm1` hoặc hoàn nguyên file đã bị module ghi đè không?

**Đáp án:** Không. Nó gỡ module khỏi session theo quy tắc tương ứng, không phải thao tác uninstall hoặc rollback side effect ngoài module.

### Bài 12 — `using module`

**Hỏi:** Khi nào `using module` phù hợp hơn `Import-Module`?

**Đáp án:** Đặc biệt khi cần PowerShell class/enum của module khả dụng ở parse time của script. Với function/cmdlet thông thường, `Import-Module` đủ trong nhiều tình huống.

### Bài 13 — Execution policy

**Hỏi:** Có nên tự động `Set-ExecutionPolicy Unrestricted` khi một file tải từ Internet không chạy được?

**Đáp án:** Không. Phải xác minh nguồn, nội dung, quyền và chính sách của tổ chức. Execution policy không phải ranh giới bảo mật và không nên bypass đại trà.

### Bài 14 — Output khi import

**Hỏi:** Vì sao file thư viện không nên `Write-Output 'Loading...'` ở top level nếu caller tạo JSON?

**Đáp án:** Dòng text đó có thể đi vào success pipeline, trộn với dữ liệu JSON và làm hỏng hợp đồng output.

### Bài 15 — Kết quả function và exit code

**Hỏi:** `return 42` trong function PowerShell có đặt mã native `$LASTEXITCODE` thành `42` không?

**Đáp án:** Không. `return` trả giá trị qua pipeline/function scope; `$LASTEXITCODE` là mã số kết thúc từ native command hoặc những ngữ cảnh script đặc biệt.

### Bài 16 — Test isolation

**Hỏi:** Vì sao chạy `pwsh -NoProfile -File ./Test-Module.ps1` có thể đáng tin hơn test ngay trong phiên đã import nhiều module?

**Đáp án:** Nó bắt đầu session/process mới, tránh lệ thuộc function và module đã nạp trước đó hoặc profile tự cấu hình. Nếu dùng Windows PowerShell 5.1, cần chạy trong runtime tương ứng để kiểm tra khả năng tương thích.

## 41. Checklist trước khi công bố thư viện hoặc module

- [ ] Đã chọn đúng **dot-source**, `&` hay `Import-Module` theo mục đích?
- [ ] Có sử dụng `$PSScriptRoot`/root tường minh thay vì CWD ngẫu nhiên?
- [ ] File thư viện có code top-level tạo side effect không mong muốn không?
- [ ] Dot-source có đưa biến/function vào scope người gọi ngoài dự tính không?
- [ ] Public API của module đã được export rõ và kiểm thử?
- [ ] Helper/private state có nằm trong module thay vì global scope?
- [ ] Có command name collision với cmdlet/module khác không?
- [ ] `Get-Command -Module` có chỉ ra đúng các public command?
- [ ] Module có version, manifest, required module khi cần phân phối?
- [ ] Script có nạp dependency rõ ràng, không mặc định dựa vào profile/PSModulePath cá nhân?
- [ ] Đã thử trên PowerShell 5.1 và PowerShell 7 nếu phải hỗ trợ cả hai?
- [ ] Đã xác minh source code/module đáng tin, không nằm ở thư mục có thể bị chèn file tùy ý?
- [ ] Có kiểm tra lỗi import, lỗi file thiếu và lỗi native exit status?
- [ ] `-Force`/`Remove-Module` có bị hiểu nhầm là rollback side effect không?
- [ ] Đã test bằng session sạch với `-NoProfile`?
- [ ] Thông báo lỗi và output có giữ đúng hợp đồng cho chương trình gọi/CI không?

## 42. So sánh ngắn với Bash/POSIX shell

Trong POSIX shell có:

```sh
. ./library.sh
```

Trong Bash còn có:

```bash
source ./library.sh
```

Những lệnh này cũng thực thi nội dung file trong môi trường shell hiện tại, gần với ý tưởng dot-sourcing của PowerShell. Tuy nhiên, **quy tắc scope, biến, function, module và cách nạp file không giống PowerShell**.

Một số điểm cần nhớ:

| Khía cạnh | POSIX sh / Bash | PowerShell |
| --- | --- | --- |
| Nạp source vào shell hiện tại | `. ./file.sh`, Bash có `source`. | `. './file.ps1'`. |
| Thực thi script như tác vụ | `sh ./file.sh`, `./file.sh` theo quyền/ shebang. | `& './file.ps1'`, `pwsh -File`. |
| Mô-đun chuẩn của ngôn ngữ | Không có một mô hình module đồng nhất như PowerShell trong POSIX shell. | `.psm1`, `.psd1`, `Import-Module`, export API. |
| Truyền dữ liệu giữa command | Thường là **dòng byte/text** qua pipe. | Thường là **đối tượng .NET** giữa cmdlet. |
| Mã thoát | `$?` là số status gần nhất. | `$?` Boolean; `$LASTEXITCODE` cho native code. |
| Vị trí file script | `$0`/Bash `BASH_SOURCE`, có giới hạn. | `$PSScriptRoot`, `$PSCommandPath` trong ngữ cảnh script. |

**Không đồng nhất hai hệ** chỉ vì đều có một dấu chấm đặt đầu lệnh. Khi di chuyển code giữa shell, kiểm tra lại scope, quoting, luồng I/O, module discovery và exit status.

## 43. Tổng kết

**Dot-sourcing** bằng `. './Library.ps1'` là cách nạp **mã PowerShell vào scope hiện tại**. Nó tiện cho những thư viện nhỏ, nhưng cũng có thể làm thay đổi biến, function, location và preference của caller. Toán tử `&` lại dùng để **thực thi script** với scope riêng; nó phù hợp khi file đại diện cho một tác vụ hoàn chỉnh.

**Mô-đun PowerShell** (`.psm1`, có thể kèm manifest `.psd1`) là cách đóng gói những chức năng tái sử dụng với **module session state**, **public API qua export**, metadata version và cơ chế tìm/nạp. Dot-sourcing vẫn hữu ích **bên trong module** để chia code thành file helper; caller nên sử dụng những command đã được module export.

Trong thực tế, hãy xác định đường dẫn nạp bằng `$PSScriptRoot` hoặc root được truyền tường minh, chỉ import code đáng tin cậy, giữ giai đoạn nạp ít side effect, kiểm tra command collisions, và thử module trong session sạch trước khi đưa vào CI/CD.

Chọn đúng giữa `.`, `&` và `Import-Module` giúp hệ thống script **có ranh giới rõ ràng, dễ tái sử dụng, dễ kiểm thử và an toàn hơn khi bảo trì**.
