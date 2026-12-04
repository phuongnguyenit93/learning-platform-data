# Cmdlet, hàm, alias, script và chương trình native

Khi gõ một tên lệnh trong PowerShell, bạn có thể đang gọi **cmdlet**, **hàm PowerShell**, **alias**, **script `.ps1`** hoặc **chương trình native** như `git.exe`, `python.exe` hay `cmd.exe`. Những loại lệnh này đều có thể xuất hiện trong cùng một dòng nhập, nhưng **không có cùng cách nhận tham số, xử lý dữ liệu, báo lỗi hoặc chia sẻ trạng thái**.

Ví dụ, `ls` trong một phiên PowerShell có thể là alias của `Get-ChildItem`, chứ không phải chương trình GNU `ls`; `where` có thể là alias của `Where-Object`, chứ không phải `where.exe` của Windows. Dùng `return 7` trong hàm PowerShell cũng **không tương đương** `return 7` trong hàm Bash. Và `git status` cần kiểm tra mã thoát native theo cách khác với `Get-Item -ErrorAction Stop`.

Bài thuộc chương **PowerShell** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là phân biệt năm loại lệnh, hiểu cơ chế tìm tên lệnh và `PATH`, nắm cách dữ liệu đi qua pipeline **đối tượng**, viết hàm và script an toàn, gọi executable bên ngoài với đối số chính xác, phân loại lỗi qua `try/catch`, `$?`, `$LASTEXITCODE`, đồng thời đối chiếu Bash/CMD để tự động hóa dễ kiểm tra.

## 1. Bản đồ năm loại lệnh

| Loại | Ví dụ thường gặp | Được triển khai bởi | Kênh dữ liệu/kết quả chính |
| --- | --- | --- | --- |
| **Cmdlet** | `Get-ChildItem`, `Get-Item`, `Where-Object` | Thành phần lệnh PowerShell, thường viết bằng .NET và đóng gói trong module. | Tham số PowerShell, success pipeline chứa **đối tượng**, error records/streams. |
| **Function (hàm)** | `function Get-Report { ... }` | Script block PowerShell do người dùng/module định nghĩa. | Có thể khai báo `param`, `process`, phát đối tượng qua pipeline, `throw`. |
| **Alias** | `gci` cho `Get-ChildItem` ở nhiều phiên | Một **tên thay thế** trỏ tới command khác. | Bản thân alias không có phần thân xử lý tùy ý hay danh sách đối số cố định. |
| **Script** | `.\scripts\audit.ps1` | Tệp mã PowerShell được interpreter thực thi. | Tham số, script scope, output streams, lỗi/exit theo ngữ cảnh chạy. |
| **Native application** | `git.exe`, `cmd.exe`, `python.exe`, `grep` nếu đã cài | Executable bên ngoài PowerShell. | **argv**, stdin/stdout/stderr theo chương trình, **mã thoát số**. |

Điều quan trọng là **cùng một tên** có thể tồn tại dưới nhiều loại. PowerShell có quy tắc **command discovery và precedence** để chọn đích thực thi. Nếu chưa xác định đích, bạn không thể chắc rằng ví dụ `-Path`, `--help`, `/?` hay `-ErrorAction` áp dụng được.

```mermaid
flowchart TD
    A["Người dùng nhập tên lệnh"] --> B["PowerShell phân giải command"]
    B --> C["Alias"]
    B --> D["Function"]
    B --> E["Cmdlet"]
    B --> F["Script .ps1"]
    B --> G["Native application"]
    C --> H["Lệnh đích của alias"]
    D --> I["Đối tượng/streams PowerShell"]
    E --> I
    F --> I
    G --> J["argv + stdin/stdout/stderr + exit code"]
    J --> K["PowerShell chuyển output và nhận status"]
```

Sơ đồ minh họa những nhánh lệnh có thể được tìm thấy, **không phải thứ tự mà từng loại luôn được gọi**; thứ tự phân giải được giải thích ở phần tiếp theo.

### 1.1. Kiểm tra môi trường trước

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
```

Các thuộc tính trả về phụ thuộc phiên bản và hệ điều hành; `Platform` có thể không có hoặc không cung cấp kết quả như nhau trong Windows PowerShell 5.1 và PowerShell 7+. Không suy luận rằng PowerShell nào cũng chạy trên Windows: **PowerShell 7+** có thể chạy trên Linux/macOS, còn **Windows PowerShell 5.1** có tính năng và nền tảng khác.

## 2. Khám phá loại lệnh bằng `Get-Command`

Trước khi thực thi một command không chắc nguồn, dùng:

```powershell
Get-Command Get-ChildItem
Get-Command Get-ChildItem -All
Get-Command Get-ChildItem -Syntax
```

`Get-Command` trả về **đối tượng mô tả command**. Tùy loại, bạn có thể thấy các thuộc tính như `Name`, `CommandType`, `Source`, `Definition`, `Path` hoặc `ModuleName`.

```powershell
Get-Command -Name Get-ChildItem -All |
    Select-Object Name, CommandType, Source, Definition
```

`-All` giúp nhìn các command cùng tên, kể cả những command **bị che** bởi command được ưu tiên hơn. `-Syntax` hữu ích để khám phá cú pháp của cmdlet/function; chi tiết tùy command.

### 2.1. Các giá trị `CommandType` phổ biến

| `CommandType` | Ý nghĩa trong kết quả |
| --- | --- |
| `Cmdlet` | Cmdlet PowerShell. |
| `Function` | Function được định nghĩa trong session, script hoặc module. |
| `Alias` | Tên thay thế cho một command khác. |
| `ExternalScript` | File script thực thi bởi PowerShell như `.ps1`. |
| `Application` | Executable native tìm thấy qua cơ chế khám phá lệnh. |
| `Filter` | Một dạng lệnh PowerShell liên quan function/filter. |

Có thể liệt kê các command hiện có theo loại:

```powershell
Get-Command -CommandType Cmdlet, Function |
    Select-Object -First 10 Name, CommandType

Get-Command -CommandType Application |
    Select-Object -First 10 Name, Source
```

Kết quả khác nhau giữa máy, module đã nạp và `PATH`. Không giả định `git`, `python`, `curl` hoặc một tool cụ thể đã được cài đặt.

### 2.2. Quy tắc ưu tiên khi trùng tên

Trong PowerShell, khi gọi **tên không kèm đường dẫn** và có nhiều command cạnh tranh, thứ tự ưu tiên thông thường là:

1. **Alias**
2. **Function**
3. **Cmdlet**
4. **External commands** như script và executable, theo quy tắc tìm kiếm tương ứng.

Đây là khung tư duy hữu ích, nhưng có những chi tiết về command được import/autoload, command từ module, extension, path và việc chỉ định đầy đủ tên. **Không giả định luôn xác định được mọi tình huống chỉ từ bảng ưu tiên**. `Get-Command -All` là công cụ kiểm chứng trên máy thực.

```powershell
Get-Command -Name where -All
Get-Command -Name where.exe -All
```

Trên nhiều Windows PowerShell, `where` là alias của `Where-Object`; `where.exe` mới là tiện ích Windows tìm file/executable. Gọi sai tên có thể làm pipeline hành xử hoàn toàn khác.

### 2.3. Tránh trùng tên với command quan trọng

Giả sử bạn viết:

```powershell
function Get-Item {
    'My custom function'
}
```

Function này có thể **che cmdlet** `Get-Item` trong những lời gọi không đủ định danh, gây hậu quả khó đoán cho script khác trong session. Đây là **ví dụ xung đột, không nên định nghĩa trong session công việc thật**.

Nếu cần gọi cmdlet thuộc module cụ thể, PowerShell có cú pháp **module-qualified command name**:

```powershell
Microsoft.PowerShell.Management\Get-Item -LiteralPath .
```

Cách chỉ định module giúp giảm nhầm lẫn với alias/function trùng tên. Nó không thay thế việc xác minh module đang được nạp và nguồn module đáng tin.

### 2.4. Alias và ứng dụng native trùng tên

Một phiên có thể có alias `curl` trỏ tới `Invoke-WebRequest`, trong khi phiên khác chạy chương trình native `curl.exe`. Sự khác nhau theo phiên bản và cấu hình có thể làm tùy chọn `-H`, `--data`, `-OutFile` hoặc cách xử lý response bị hiểu sai.

Trước khi sao chép ví dụ từ Bash/CMD:

```powershell
Get-Command curl -All
Get-Command curl.exe -All
```

Nếu muốn dùng executable native trên Windows và nó có thật, **gọi rõ tên executable** là một cách giảm nhập nhằng. Nhưng `curl.exe` cũng có thể có nhiều bản trong `PATH`, nên vẫn cần kiểm tra `Source`/đường dẫn.

## 3. Cmdlet: lệnh PowerShell làm việc với đối tượng

Cmdlet thường có tên **Verb-Noun**, ví dụ:

```powershell
Get-ChildItem
Get-Item
Get-Process
Set-Location
Where-Object
Select-Object
```

Nhiều cmdlet nhận **named parameters** có thể được binder của PowerShell kiểm tra và chuyển kiểu.

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length
```

Ở đây `Get-ChildItem` trả về các **đối tượng file**, không in một bảng văn bản như một bước giao tiếp bắt buộc. `Select-Object` chọn property trên các object đó. Chỉ khi cần hiển thị, host mới định dạng output.

### 3.1. Cmdlet không phải executable được tìm qua `PATH`

`Get-ChildItem` không cần có `Get-ChildItem.exe` trong `PATH`. Nó được tìm theo cơ chế command/module PowerShell. Một file `.exe` lại được tìm qua đường dẫn và command lookup phù hợp nền tảng.

Vì vậy, lỗi `Get-ChildItem` không tìm thấy có thể liên quan module/session/command shadowing, trong khi lỗi `git` không tìm thấy có thể liên quan cài đặt, `PATH` hoặc tên executable.

### 3.2. Cú pháp named parameters

```powershell
Get-ChildItem -LiteralPath . -File -Force
```

- `-LiteralPath`: xử lý đường dẫn theo nghĩa **literal**, không dùng wildcard như `-Path` ở những command hỗ trợ.
- `-File`: chỉ mục tệp trên file-system provider phù hợp.
- `-Force`: thay đổi cách bao gồm các mục bị ẩn hoặc thuộc tính đặc biệt theo provider.

**Không mặc định** mọi cmdlet có cùng `-LiteralPath`, `-File`, `-Force`. Đọc help cho đúng cmdlet và parameter set.

### 3.3. Dữ liệu object đi qua pipeline

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Length -gt 0 } |
    Sort-Object Length -Descending |
    Select-Object -First 5 Name, Length
```

Giải thích:

1. `Get-ChildItem` phát object đại diện file.
2. `Where-Object` chỉ giữ file có `Length` lớn hơn 0.
3. `Sort-Object` sắp xếp dựa trên property `Length`.
4. `Select-Object` chọn năm object đầu và property muốn xem.

Dữ liệu đi giữa cmdlet **không phải text đã được định dạng thành cột rồi parse lại**. Điều này quan trọng khi pathname chứa dấu cách hoặc khi cần so sánh số thay vì chuỗi.

### 3.4. Khám phá property thay vì đoán

```powershell
Get-Item -LiteralPath . | Get-Member
Get-Process | Select-Object -First 1 | Get-Member
```

`Get-Member` cho biết type, property và method của object. Không phải mọi object đều có `Length`, `Name`, `Path` hoặc `ExitCode` theo cùng nghĩa.

Lưu ý `Get-Process` quan sát process hệ thống; việc một process có mặt không chứng minh job của bạn đã hoàn thành hoặc có quyền quản lý nó.

## 4. Tra cứu cmdlet và cơ chế parameter binding

PowerShell cung cấp help có cấu trúc:

```powershell
Get-Help Get-ChildItem
Get-Help Get-ChildItem -Syntax
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Parameter LiteralPath
```

Khi không biết bộ tham số thực tế:

```powershell
(Get-Command Get-ChildItem).Parameters.Keys
```

Các command có thể có **parameter sets** khác nhau; một số tham số hợp lệ nhưng không thể dùng chung ở cùng lời gọi. `Get-Help -Full` hoặc `Get-Command -Syntax` giúp phát hiện ràng buộc.

### 4.1. Positional và named arguments

```powershell
Get-Item .
Get-Item -LiteralPath .
```

Một số cmdlet có **positional parameter**, nhưng với code cần bảo trì, named parameters thường rõ hơn, đặc biệt khi có nhiều tham số và kiểu dữ liệu.

Trong PowerShell, dấu nháy bảo vệ chuỗi có dấu cách:

```powershell
Get-Item -LiteralPath '.\project data\input.txt'
```

Đường dẫn trên là **ví dụ**, không giả định file có thật.

### 4.2. `-Path` có thể hiểu wildcard, `-LiteralPath` thì không

Một file tên `report[1].txt` có dấu ngoặc vuông. Với cmdlet hỗ trợ wildcard, `-Path 'report[1].txt'` có thể được hiểu là mẫu wildcard thay vì tên literal. `-LiteralPath` cho biết không diễn giải wildcard theo ngữ nghĩa provider tương ứng.

Đừng dịch việc quote đường dẫn trong Bash sang kết luận `-Path` của PowerShell luôn là literal: **quoting của shell** và **wildcard parsing của parameter** là hai lớp khác nhau.

### 4.3. `-WhatIf` và `-Confirm`

Một số cmdlet có tác động hỗ trợ các **common parameters** hoặc cơ chế ShouldProcess như `-WhatIf`, `-Confirm`:

```powershell
# Chỉ dùng khi cmdlet đích thực sự hỗ trợ -WhatIf.
Get-Help Remove-Item -Parameter WhatIf
```

Không mặc định mọi cmdlet/function đều hỗ trợ `-WhatIf`; một function tự viết cần được thiết kế với `SupportsShouldProcess` nếu muốn dùng đúng. `-WhatIf` cũng không phải sandbox thay cho review, kiểm soát quyền và backup.

## 5. Function: định nghĩa hành vi bằng PowerShell

Một function đơn giản:

```powershell
function Say-Hello {
    param(
        [string]$Name
    )

    "Xin chào, $Name"
}

Say-Hello -Name 'Lan'
```

Function có tên `Say-Hello`, khai báo tham số `Name`, và **phát một chuỗi lên success pipeline**. Không cần `echo`/`printf` của Bash mới có output; trong PowerShell, một biểu thức không được thu hay loại bỏ có thể trở thành output.

### 5.1. Một function nên có hợp đồng rõ

Trước khi định nghĩa hàm, hãy xác định:

- **Đầu vào:** named parameters, positional parameters được khai báo hoặc object từ pipeline.
- **Kiểu:** string, integer, file object hay object tùy chỉnh?
- **Đầu ra:** những object nào được phát lên success pipeline?
- **Lỗi:** `throw`, `Write-Error`, `-ErrorAction`, hay một trạng thái nghiệp vụ dạng object?
- **Side effect:** đổi process environment, ghi file, gọi executable hay sửa scope?
- **Chính sách báo cáo:** function thuần dữ liệu hay function điều phối workflow?

Không nên đặt tên `Get-*` cho một function tự động **xóa dữ liệu** hoặc triển khai hạ tầng mà không nêu tác động. Verb-Noun là quy ước giúp người đọc dự đoán hành vi, không tạo bảo đảm bảo mật.

### 5.2. `return` trong PowerShell không giống Bash

```powershell
function Get-Number {
    1
    return 2
}

Get-Number
```

Function trên có thể phát **cả `1` và `2`** vào success pipeline. `return 2` kết thúc phần thân và phát giá trị `2`; nó **không** đặt exit status số 2 như `return 2` trong hàm Bash.

So sánh:

| Hành vi | Function Bash | Function PowerShell |
| --- | --- | --- |
| `return 2` | Status `2` của hàm, không phải giá trị dữ liệu. | Phát giá trị `2` và kết thúc function. |
| Dữ liệu cho caller | Thường stdout, FD, biến caller theo hợp đồng. | Object trên success pipeline. |
| Lỗi thông thường | Exit status nonzero, stderr, trap. | Error records, terminating/non-terminating errors, exception. |
| Kết thúc toàn script/process | `exit N` ở điểm điều phối. | `exit N` ở script/process theo ngữ cảnh; không phải `return` của function. |

Nếu cần function **trả đúng một object**, tránh để các biểu thức debug, lệnh phụ hoặc method trả giá trị ngoài ý muốn lên pipeline.

### 5.3. Chặn output phụ không cần thiết

```powershell
function Set-DemoList {
    $items = [System.Collections.Generic.List[string]]::new()

    [void]$items.Add('alpha')
    [void]$items.Add('beta')

    return $items.ToArray()
}
```

`List.Add` trả void, nên `[void]` ở đây minh họa quy tắc bỏ output một cách tường minh; với các method thực sự trả giá trị, `[void]`, `$null = ...` hoặc `| Out-Null` có thể giúp tránh làm lẫn output.

Khi một expression trả về array, PowerShell có thể **enumerate các phần tử** vào pipeline. Nếu caller cần một array như **một object duy nhất**, phải thiết kế rõ quy tắc `Write-Output -NoEnumerate`, unary comma hoặc object wrapper phù hợp. Không giả định `return $array` luôn giữ toàn bộ array thành một bản ghi duy nhất.

## 6. Advanced function: trải nghiệm gần cmdlet hơn

PowerShell có **advanced functions** với `[CmdletBinding()]` và metadata tham số:

```powershell
function ConvertTo-Stage {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Stage
    )

    $Stage.ToLowerInvariant()
}
```

Gọi:

```powershell
ConvertTo-Stage -Stage 'TEST'
```

Trên những bản PowerShell thông dụng, `[ValidateSet()]` kiểm tra bộ giá trị và việc ràng buộc tham số. `$Stage.ToLowerInvariant()` phát chuỗi chuẩn hóa ra output.

Các lợi ích:

- **Named parameters** và kiểm tra kiểu.
- Một số **common parameters** như `-Verbose`, `-Debug`, `-ErrorAction`.
- Khả năng tích hợp với pipeline, verbose messages và help.
- Có thể tổ chức các nhánh `begin`, `process`, `end` cho input qua pipeline.

### 6.1. `begin`, `process`, `end` khi nhận pipeline input

```powershell
function Measure-PositiveNumber {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int]$Number
    )

    begin {
        $count = 0
    }

    process {
        if ($Number -gt 0) {
            $count++
        }
    }

    end {
        [pscustomobject]@{ PositiveCount = $count }
    }
}

1, -2, 3, 0 | Measure-PositiveNumber
```

`process` thường được thực thi cho từng object được bind từ pipeline; `begin` và `end` phù hợp khởi tạo/tổng hợp. Đây là một function xử lý object pipeline, không phải vòng đọc từng dòng văn bản từ stdin như một filter shell truyền thống.

### 6.2. Kiểm tra input trước khi có side effect

```powershell
function Assert-AllowedStage {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Stage
    )

    return $Stage
}
```

Bản function này chỉ xác thực và phát dữ liệu, không đụng file. Một function **thực thi deployment** nên tách bước kiểm tra input khỏi bước thực hiện thay đổi và cung cấp `-WhatIf`/`ShouldProcess` nếu phù hợp.

### 6.3. Dùng object thay vì chuỗi có cột

```powershell
function Get-FileSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralPath
    )

    $file = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

    if ($file.PSIsContainer) {
        throw "Expected a file, got a directory: $LiteralPath"
    }

    [pscustomobject]@{
        Name     = $file.Name
        Bytes    = $file.Length
        FullName = $file.FullName
    }
}
```

Function trả object có property `Name`, `Bytes`, `FullName`. Caller có thể dùng:

```powershell
# Chỉ chạy nếu đường dẫn ví dụ tồn tại.
Get-FileSummary -LiteralPath '.\example.txt' |
    Select-Object Name, Bytes
```

`Get-Item -ErrorAction Stop` giúp biến non-terminating error tương ứng thành terminating error để caller có thể `catch`. **Không dùng `Format-Table` bên trong function dữ liệu**; chỉ format ở lớp hiển thị cuối pipeline.

## 7. Scope của function và biến trong PowerShell

Scope trong PowerShell không giống `local` hoặc dynamic scoping của Bash dù có một số tương đồng ở cách tra tên.

PowerShell thường có các scope như:

- **Global:** dùng trong phiên PowerShell rộng hơn, nhưng phải thận trọng với ảnh hưởng ngoài ý định.
- **Script:** trạng thái thuộc script/module theo ngữ cảnh.
- **Local:** scope hiện tại của function/script block.
- **Private:** một số quy tắc giới hạn cách truy cập tên ở scope khác.

Ví dụ:

```powershell
$Message = 'caller'

function Show-Message {
    $Message = 'inside-function'
    "Inside: $Message"
}

Show-Message
"Outside: $Message"
```

Hàm gán biến trong function scope của nó, nên `Message` ở caller **thường không bị thay** bởi phép gán ấy. Tuy nhiên function vẫn có thể **đọc biến từ scope cha** và có thể sửa biến scope khác nếu dùng modifier như `$global:...` hoặc `$script:...`.

### 7.1. Đừng ngầm phụ thuộc biến global

Khó kiểm thử:

```powershell
function Get-ConfigName {
    $global:ConfigName
}
```

Rõ hơn:

```powershell
function Get-ConfigName {
    param([string]$ConfigName)
    return $ConfigName
}

Get-ConfigName -ConfigName 'demo'
```

Truyền dependency dưới dạng tham số làm hợp đồng function dễ đọc và dễ kiểm thử trong một phiên trống, không cần trạng thái global đã nạp từ profile.

### 7.2. Function ở session khác không tự xuất hiện

Một function được khai báo trong PowerShell A **không tự được chia sẻ** cho PowerShell B hoặc tiến trình native. Nếu muốn tái sử dụng, đặt function trong **script/module đáng tin** và import/dot-source theo thiết kế. Environment variables cũng không truyền một function PowerShell sang process con như object có thể gọi trực tiếp.

## 8. Alias: tên ngắn, không phải macro tham số

Alias trong PowerShell trỏ một tên ngắn tới command, ví dụ một số phiên có:

```powershell
Get-Alias -Name gci
Get-Alias -Name ls -ErrorAction SilentlyContinue
```

Đừng giả định `ls`, `curl`, `wget` có alias giống nhau trên Windows PowerShell 5.1, PowerShell 7+ và các hệ Linux/macOS. Kiểm tra phiên thật.

### 8.1. Tạo alias thử trong phạm vi phiên

```powershell
Set-Alias -Name listfiles -Value Get-ChildItem

Get-Command listfiles
```

Lệnh `Set-Alias` có thể định nghĩa hoặc sửa tên alias trong scope phù hợp. **Chỉ thực hiện với tên thử nghiệm không trùng alias đang dùng**.

Có thể kiểm tra:

```powershell
Get-Alias -Name listfiles
```

Nếu tự tạo và không còn cần:

```powershell
Remove-Item Alias:listfiles
```

Không dùng `Remove-Item Alias:...` đối với alias quan trọng được cấu hình bởi hệ thống hoặc người khác mà chưa xác định quyền sở hữu.

### 8.2. Alias không chứa sẵn các tham số tùy ý

Giả sử bạn muốn gõ `ll` với ý nghĩa `Get-ChildItem -Force`. Một alias trỏ tới `Get-ChildItem` **không tự lưu `-Force` như tham số cố định**. Thay vì cố gắn cả câu lệnh vào alias, hãy viết function:

```powershell
function Get-AllLocalItems {
    Get-ChildItem -LiteralPath . -Force
}

Get-AllLocalItems
```

Khi cần truyền tham số cho lệnh đích, function là lớp wrapper hợp lý. Không dùng `Invoke-Expression` để mô phỏng alias nhiều từ với input người dùng vì nó phân tích lại chuỗi thành code.

### 8.3. Alias phù hợp tương tác hơn script lâu dài

Alias tiện trong terminal nhưng có thể bị thay đổi qua profile hoặc module. Với script cần bảo trì:

- Gọi tên đầy đủ `Get-ChildItem`, `Where-Object`, `ForEach-Object`.
- Tránh phụ thuộc alias cá nhân `gci`, `ls`, `?`.
- Nếu tên trùng với lệnh khác, xác minh `Get-Command -All`.
- Không mặc định alias tồn tại trong session CI, container hoặc PowerShell khác phiên bản.

## 9. Script `.ps1`: chạy một file mã PowerShell

Một script PowerShell thường có phần mở rộng `.ps1`. Nó có thể khai báo tham số, định nghĩa function, gọi cmdlet, native executable và xử lý status.

Ví dụ file `show-item.ps1` chỉ đọc thông tin một file:

```powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$LiteralPath
)

try {
    $item = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw 'Input must be a file'
    }

    [pscustomobject]@{
        Name  = $item.Name
        Bytes = $item.Length
        Path  = $item.FullName
    }
}
catch {
    Write-Error -ErrorRecord $_
    exit 1
}
```

Đường dẫn file được cung cấp là dữ liệu; script không tự tạo/xóa file. **Cần lưu mã vào tệp `.ps1` thật** trước khi gọi; đây là mẫu học tập, không phải một script đang tồn tại trong workspace của người đọc.

### 9.1. Thực thi một `.ps1` bằng đường dẫn rõ ràng

Trong PowerShell, khi file có thật:

```powershell
.\show-item.ps1 -LiteralPath '.\input data.txt'
```

Hoặc dùng **call operator** `&`:

```powershell
$scriptPath = '.\show-item.ps1'
& $scriptPath -LiteralPath '.\input data.txt'
```

`&` yêu cầu PowerShell **gọi** command được biểu diễn bằng expression hoặc một đường dẫn trong biến. Nếu chỉ gõ `$scriptPath`, PowerShell thường **in giá trị chuỗi** thay vì thực thi nó.

Đừng nhầm **`&` của PowerShell** với **`&` chạy nền của Bash**. Trong PowerShell, `&` ở vị trí call operator là **invoke**, không phải “đặt process vào background” theo quy tắc Bash.

### 9.2. Đường dẫn hiện tại thường cần `.\` hoặc `./`

PowerShell không mặc định chạy executable/script nằm trong thư mục hiện tại **chỉ bằng tên** nếu thư mục đó không có trong command search path. Vì thế:

```powershell
.\show-item.ps1
```

khác với:

```powershell
show-item.ps1
```

Lời gọi thứ hai có thể không tìm thấy file trong CWD. Cách chỉ định `.\` giúp tránh việc vô tình chạy một executable **trùng tên** ở nơi khác trong `PATH`.

Quoting là cần thiết cho đường dẫn chứa dấu cách, ví dụ:

```powershell
& '.\scripts\report monthly.ps1' -LiteralPath '.\sample.txt'
```

Đường dẫn chỉ là ví dụ; lời gọi thực tế yêu cầu script/file tồn tại.

### 9.3. Script scope khi chạy bằng `&`

Khi gọi:

```powershell
& .\show-item.ps1 -LiteralPath '.\sample.txt'
```

PowerShell thực thi script trong một **script scope** phù hợp, thường không để những biến/function script-local trở thành định nghĩa vĩnh viễn của caller sau khi script trả về.

Tuy nhiên **không phải sandbox**: script vẫn có thể ghi file, gọi mạng, sửa `$env:PATH`, set biến global hoặc thực hiện action khác theo quyền tài khoản. Scope chỉ quy định cách tên/biến PowerShell được nhìn thấy, không hạn chế quyền truy cập filesystem.

## 10. Dot-sourcing: chạy script trong scope hiện tại

Trong PowerShell, cú pháp **dot-sourcing** có dấu chấm và khoảng trắng:

```powershell
. .\trusted-functions.ps1
```

Nó thực thi file trong **scope hiện tại**, nên các function được định nghĩa có thể tiếp tục khả dụng sau khi file hoàn tất.

So sánh:

```powershell
& .\trusted-functions.ps1
. .\trusted-functions.ps1
```

| Cách gọi | Scope thường dùng | Hệ quả |
| --- | --- | --- |
| `& .\file.ps1` | Script scope riêng theo ngữ cảnh PowerShell. | Biến/function script-local thường không ở lại caller. |
| `. .\file.ps1` | Scope của caller. | Function, biến và thay đổi trạng thái có thể còn trong caller. |
| `pwsh -File .\file.ps1` | **Tiến trình PowerShell mới** khi `pwsh` tồn tại. | Môi trường của child tách khỏi parent; có mã thoát process. |

**Dot-source là thực thi code có quyền của phiên hiện tại**, không phải “import dữ liệu tĩnh”. Không dot-source một file không tin cậy chỉ để lấy function; nó có thể `exit`, thay PATH, xóa file hoặc ghi đè biến/trap.

### 10.1. Khi nào dùng module thay vì dot-source?

Nếu có nhiều functions, versioning, manifest, dependency và nhu cầu import rõ ràng, **PowerShell module** thường dễ quản lý hơn việc dot-source hàng loạt `.ps1`.

```powershell
Get-Module
Get-Module -ListAvailable
```

Với module đã cài và đáng tin:

```powershell
Import-Module -Name Microsoft.PowerShell.Management
```

Đây là module ví dụ thuộc PowerShell thông dụng; `Import-Module` có thể thay command discovery trong session, nhưng **không mặc định có quyền cài đặt package mới**. Không import module lạ hoặc tải mã từ nguồn chưa kiểm tra.

## 11. Chương trình native: executable bên ngoài PowerShell

Một native application là chương trình thực thi ngoài PowerShell. Trên Windows đó có thể là `.exe`, `.com` hoặc command wrapper/launcher phù hợp; trên Linux/macOS là executable có quyền chạy, gồm chương trình ELF/Mach-O hoặc script có shebang hợp lệ.

PowerShell **không tự hiểu semantics của option** cho một native command. Nó chuẩn bị arguments/standard streams rồi chương trình đích tự parse theo quy tắc của nó.

Ví dụ có sẵn trên hầu hết Windows:

```powershell
& $env:ComSpec /d /c 'echo Native CMD child'
```

`$env:ComSpec` thông thường trỏ đến `cmd.exe`. Dòng này khởi chạy chương trình **CMD con**, dùng `/d` để tránh AutoRun theo cơ chế CMD, `/c` để chạy lệnh rồi thoát. Đây là **ví dụ Windows**, không giả định `$env:ComSpec` có ở Linux/macOS.

### 11.1. Nhìn sự khác nhau giữa cmdlet và native command

Cmdlet:

```powershell
Get-ChildItem -LiteralPath .
```

Native Windows command:

```powershell
& $env:ComSpec /d /c 'dir'
```

Dù cùng mục đích “xem thư mục”, chúng khác nhau:

- `Get-ChildItem` phát **đối tượng**; tiếp theo có thể truy vấn `Length`, `LastWriteTime`, `PSIsContainer`.
- `cmd.exe /c dir` thông thường in **text**, theo định dạng của CMD, locale và command.
- Lỗi `Get-ChildItem` thuộc mô hình **PowerShell error records**.
- Lỗi từ `cmd.exe` cần xem **mã thoát native** và stderr theo ngữ nghĩa chương trình.

Không parse text `dir` thành tên file bằng cách tách dấu cách nếu có thể dùng `Get-ChildItem`.

### 11.2. Đặt đường dẫn executable trong biến rồi gọi

```powershell
$exe = Join-Path $env:SystemRoot 'System32\where.exe'

if (Test-Path -LiteralPath $exe -PathType Leaf) {
    & $exe 'cmd.exe'
    $nativeStatus = $LASTEXITCODE
    "Native exit status: $nativeStatus"
}
```

Đây là mẫu Windows chỉ tra cứu executable. `& $exe` **không phải thực thi chuỗi biểu thức shell tùy ý**: path được coi là tên chương trình; các argument được truyền riêng.

Lưu ý không có gì bảo đảm chỉ vì path nằm trong `System32` mà process không thể bị thay thế trong một môi trường đã bị xâm phạm; với tác vụ nhạy cảm, vẫn cần chính sách tin cậy phần mềm.

### 11.3. Khác biệt giữa application và script wrapper

Trong một toolchain, tên `tool` có thể trỏ tới:

- Một executable native thật.
- `.cmd`/`.bat` wrapper trên Windows.
- `.ps1` script.
- Alias/function PowerShell được người dùng định nghĩa.
- Module cmdlet cùng tên.

Những dạng này có cách parse đối số, quoting và exit status khác nhau. Dùng:

```powershell
Get-Command tool -All
```

trong môi trường đã cài `tool` để **xem đích thực**, thay vì suy luận từ tên.

## 12. Truyền đối số chính xác cho native command

Trong PowerShell, một lời gọi:

```powershell
& $exe $arg1 $arg2
```

có parser PowerShell **trước** khi arguments được chuyển đến process đích. Khi chương trình đích tự parse command line/argv, có thêm một lớp diễn giải. Đây là nguồn gốc của nhiều lỗi khi dữ liệu chứa dấu cách, dấu nháy, backslash hoặc các ký tự có nghĩa riêng với CMD.

### 12.1. Dùng mảng argument riêng biệt

```powershell
$arguments = @(
    '--name'
    'file with spaces.txt'
    '--mode'
    'test'
)

# Chi goi neu executable da duoc xac minh.
# & $exe @arguments
```

`@arguments` thực hiện **array splatting** cho positional arguments. Nó giúp bạn không phải nối cả danh sách thành một chuỗi có dấu cách tự tạo.

**Quan trọng:** chương trình đích vẫn có thể hiểu `--name` và `--mode` theo quy tắc riêng; mảng không tự kiểm tra option hợp lệ. Trên Windows, quá trình chuyển danh sách đối số thành command line của native executable có các chi tiết phụ thuộc phiên bản PowerShell và chế độ passing.

### 12.2. Quoting PowerShell khác quoting CMD và Bash

Trong PowerShell:

```powershell
$literal = 'file with spaces.txt'
$expanded = "File: $literal"
```

- Dấu nháy đơn là chuỗi literal theo quy tắc PowerShell (với cách escape dấu nháy đơn riêng).
- Dấu nháy kép cho phép mở rộng biến/expression theo cú pháp PowerShell.
- Backtick `` ` `` là escape character của PowerShell, không phải dấu backslash escape như Bash trong mọi ngữ cảnh.
- Khi gọi `cmd.exe /c`, bản thân **CMD sẽ parse chuỗi lệnh lần nữa**; `&`, `|`, `%`, `!`, `^`, dấu nháy có thể có nghĩa ở lớp CMD.

Ví dụ một đường dẫn có dấu cách:

```powershell
& 'C:\Program Files\Example\tool.exe' '--input' 'C:\Data Files\in.txt'
```

Đây là cú pháp minh họa; executable có thể không tồn tại. Dấu nháy giúp PowerShell hiểu **đường dẫn command như một chuỗi** và argument là một mục, nhưng không tự giải quyết mọi quy tắc parsing của native program.

### 12.3. Đừng dùng `Invoke-Expression` để gọi executable từ input

Không nên:

```powershell
# VI DU SAI: co the bien data thanh ma PowerShell
Invoke-Expression "$exe $userInput"
```

Nếu `$userInput` chứa `;`, pipe, command substitution hoặc cú pháp PowerShell khác, đoạn trên có thể khiến dữ liệu bị **diễn giải thành code**. Không ghép lệnh từ input chưa tin cậy rồi chạy `Invoke-Expression`, dù tên biến là `safeArgs`.

Nên dùng:

```powershell
# $exe la path da xac minh, khong phai chuoi lenh tuy y.
& $exe @arguments
```

Với executable có yêu cầu parsing phức tạp, xem tài liệu của **PowerShell version** và ứng dụng; không tự dựng quote bằng cách thay dấu nháy nhiều lần.

### 12.4. Khác biệt native argument passing giữa các phiên bản

PowerShell 7.3+ có các cải tiến về truyền đối số native và biến preference như `$PSNativeCommandArgumentPassing` với những chế độ phụ thuộc nền tảng (`Standard`, `Windows`, `Legacy` trong những phiên bản phù hợp). Windows PowerShell 5.1 và các bản PowerShell cũ có hành vi legacy khác, đặc biệt ở đối số rỗng và dấu nháy lồng nhau.

Vì vậy:

- Nếu script phải chạy trên **Windows PowerShell 5.1** lẫn **PowerShell 7+**, hãy kiểm tra các ca có dấu nháy, chuỗi rỗng, khoảng trắng cuối và đường dẫn phức tạp.
- Đối với `.bat`/`.cmd`, PowerShell 7 có thể dùng chế độ tương thích theo quy tắc phiên bản.
- Không khẳng định một lệnh `& $exe ...` có cách truyền từng byte giống nhau trên mọi Windows/Unix environment.
- Tránh truyền bí mật trong command-line arguments nếu ứng dụng hỗ trợ kênh bảo mật hơn; process arguments có thể được quan sát bởi những công cụ phù hợp quyền.

## 13. Thực thi native rồi kiểm tra `$LASTEXITCODE`

Native executable thường báo kết quả bằng **process exit code**. Trong PowerShell, `$LASTEXITCODE` lưu mã thoát của ứng dụng native gần nhất theo quy tắc của PowerShell.

Ví dụ Windows an toàn:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

"Native exit code = $code"

if ($code -ne 0) {
    "Native application failed"
}
```

Trong trường hợp thông thường, `$code` là `7`. **Lưu ngay** sau native command, trước một lời gọi native khác có thể thay giá trị.

### 13.1. `$?` không phải `$LASTEXITCODE`

| Biến | Kiểu/ý nghĩa thông thường | Dùng khi |
| --- | --- | --- |
| `$?` | Boolean: trạng thái thành công của lệnh/pipeline PowerShell vừa thực thi theo ngữ cảnh. | Kiểm tra nhanh một lời gọi PowerShell, nhưng có ngoại lệ theo ngữ cảnh/phiên bản. |
| `$LASTEXITCODE` | Số nguyên status của native executable gần nhất, hoặc một số cách chạy script theo quy tắc PowerShell. | **Phân loại kết quả native**. |

Không dùng:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
Write-Output 'Done'
if ($?) {
    'All succeeded'
}
```

để kiểm tra native command: `$?` sau `Write-Output` thường phản ánh chính `Write-Output`, **không phải** status của CMD con. Nếu cần mã native, lưu `$LASTEXITCODE` **ngay sau** lời gọi.

### 13.2. `$LASTEXITCODE` có thể còn giá trị cũ

Một cmdlet thành công như `Get-Date` không nhất thiết thay `$LASTEXITCODE`. Vì vậy **không** dùng `$LASTEXITCODE` để suy ra kết quả của mọi cmdlet.

Mẫu hợp lý:

```powershell
try {
    $item = Get-Item -LiteralPath . -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error -ErrorRecord $_
}
```

Với cmdlet, dùng mô hình **terminating/non-terminating errors** và `-ErrorAction` phù hợp.

### 13.3. Khi native exit code là một kết quả nghiệp vụ

Một số CLI dùng các mã khác `0` cho trường hợp bình thường như “không tìm thấy match”, “có thay đổi”, “điều kiện chưa đạt”. Đừng tự động coi mọi nonzero là lỗi giống nhau.

Ví dụ công cụ tìm kiếm có thể dùng:

- `0`: có match.
- `1`: không có match.
- Mã khác: lỗi.

**Phải đọc tài liệu exit status của chính công cụ.** Một pipeline PowerShell gọi native executable rồi phân loại status phải phân biệt “không có kết quả” với I/O hoặc lỗi cú pháp.

## 14. Terminating và non-terminating errors của PowerShell

Một điểm khác Bash/CMD: nhiều cmdlet phát **non-terminating error**, làm pipeline có thể tiếp tục. Trong khi đó, `throw` hoặc một lỗi terminating sẽ chuyển điều khiển tới `catch` khi có `try/catch` phù hợp.

### 14.1. Dùng `-ErrorAction Stop` khi cần fail-fast

```powershell
try {
    $file = Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop
    "Found: $($file.FullName)"
}
catch {
    "Cannot read input: $($_.Exception.Message)"
}
```

Ví dụ giả định file không tồn tại. `-ErrorAction Stop` buộc một số non-terminating errors của cmdlet trở thành terminating, giúp xử lý ở `catch`.

**Không hiểu `-ErrorAction Stop` là option của mọi native executable.** Lệnh native tự parse `-ErrorAction` như một argument hoặc có thể báo không hợp lệ; đây không phải common parameter của `git.exe`/`cmd.exe`.

### 14.2. `throw` và `Write-Error` khác nhau

```powershell
function Test-InputMode {
    param([string]$Mode)

    if ($Mode -notin @('dev', 'test', 'prod')) {
        throw "Invalid mode: $Mode"
    }

    return $Mode
}
```

`throw` tạo lỗi terminating để caller có thể `catch`. Trong khi đó:

```powershell
Write-Error 'Something went wrong'
```

thường phát **non-terminating error** theo mặc định, với điều kiện preference/context phù hợp. Caller có thể cần `-ErrorAction Stop` hoặc một cơ chế lỗi rõ để dừng workflow.

### 14.3. Không dùng `try/catch` như thể tự bắt mọi native exit code

```powershell
try {
    & $env:ComSpec /d /c 'exit /b 7'
    'Native command finished'
}
catch {
    'PowerShell caught an error'
}
```

Trong nhiều môi trường, mã thoát `7` **không tự trở thành terminating exception** để `catch` xử lý. Một số phiên bản PowerShell mới có preference cho native error handling, nhưng **không nên dựa vào giá trị mặc định không được xác minh**.

Mẫu rõ ràng:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Native command failed with exit code $code"
}
```

Nếu muốn caller của một **script** nhận mã thoát, quyết định `exit N` ở entry point phù hợp; trong function tái sử dụng, ưu tiên `throw` hoặc object kết quả được định nghĩa rõ.

## 15. Các stream trong PowerShell và native program

PowerShell có các logical streams:

| Stream PowerShell | Số thường dùng | Ví dụ |
| --- | --- | --- |
| **Success** | 1 | Object do `Write-Output` hoặc expression phát ra. |
| **Error** | 2 | Error records như `Write-Error`. |
| **Warning** | 3 | `Write-Warning`. |
| **Verbose** | 4 | `Write-Verbose` khi bật. |
| **Debug** | 5 | `Write-Debug` khi bật. |
| **Information** | 6 | `Write-Information`, một số cơ chế host output. |

Ví dụ:

```powershell
function Get-DemoStatus {
    [CmdletBinding()]
    param()

    Write-Verbose 'Checking state'
    Write-Warning 'This is only a demonstration'

    [pscustomobject]@{
        Name = 'demo'
        Ok   = $true
    }
}

Get-DemoStatus -Verbose
```

Caller nhận object trên success pipeline. Warning và Verbose không nên bị trộn vào dữ liệu mà function dùng để tự động hóa.

### 15.1. `Write-Host` không thay cho structured output

`Write-Host` nhằm hiển thị tới host (trong PowerShell hiện đại liên quan information stream), không phải cách thông thường để trả object máy có thể xử lý.

Nếu muốn caller lọc theo property:

```powershell
[pscustomobject]@{ Name = 'demo'; Count = 3 }
```

sẽ hữu ích hơn:

```powershell
Write-Host 'demo | 3'
```

Dòng văn bản buộc caller phải parse lại, dễ sai khi format hoặc ngôn ngữ hiển thị thay đổi.

### 15.2. Redirection và native streams

PowerShell hỗ trợ redirection như:

```powershell
# Chi la vi du cu phap; khong ghi de file quan trong.
# & $exe @arguments > .\stdout.log 2> .\stderr.log
```

Các ký hiệu `1>`, `2>`, `2>&1`, `*>` có ngữ nghĩa PowerShell stream, không phải lúc nào cũng giữ nguyên object/byte như Bash. Native stdout/stderr khi đi vào PowerShell có cơ chế chuyển đổi/encoding và đã có thay đổi giữa các phiên bản, nhất là PowerShell 7.4+ trong một số dạng redirection.

Khi cần **byte-exact binary output**, không tự động dùng pipeline văn bản hoặc `Out-File`; dùng API/process redirection binary phù hợp và kiểm thử theo phiên bản. Khi cần log, bảo vệ secret và xác định quyền/retention trước khi redirect.

## 16. Cùng một pipeline nhưng đối tượng và text khác nhau

PowerShell:

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object Length -gt 0 |
    Measure-Object
```

Các thành phần PowerShell trao đổi object. `Measure-Object` nhận object rồi đưa ra một object thống kê.

Khi có native executable trong pipeline:

```powershell
# Vi du tren Windows
& $env:ComSpec /d /c 'echo alpha&echo beta' |
    Where-Object { $_ -match '^a' }
```

PowerShell có thể nhận **các dòng text** từ stdout native rồi lọc bằng regex. Chuỗi dành cho `cmd /c` ở đây là một command string của CMD (`&` trong CMD nối hai lệnh), không phải Bash background operator. Ví dụ hữu hạn, chỉ in chữ.

### 16.1. Không giả định native output tự thành object mạnh kiểu

Nếu native program in:

```text
NAME SIZE
alpha 100
beta  20
```

PowerShell thường nhận text, **không tự tạo object** có property `NAME` và `SIZE`. Các script cần structured data có thể ưu tiên native command hỗ trợ **JSON** hoặc định dạng máy đọc được, rồi parse bằng `ConvertFrom-Json` với kiểm tra lỗi.

Ngay cả khi dùng JSON, phải kiểm tra status native trước khi tin output: chương trình có thể in một phần dữ liệu rồi thất bại.

### 16.2. `Format-Table` dành cho lớp hiển thị

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length |
    Format-Table
```

Mẫu này phù hợp khi **đích cuối là người đọc trên terminal**. Nếu pipeline còn cần xử lý dữ liệu, không đặt `Format-Table` ở giữa: các lệnh format có thể phát **formatting objects** thay vì những file objects ban đầu.

Một function thư viện nên phát dữ liệu có cấu trúc; **caller** quyết định hiển thị bảng, CSV hoặc JSON.

## 17. Chạy script và chạy executable từ một tiến trình mới

Một file `.ps1` có thể được thực thi trong **PowerShell process hiện tại** với `&`, nhưng điều này **khác** việc tạo process mới:

```powershell
& .\show-item.ps1 -LiteralPath '.\sample.txt'
```

so với:

```powershell
pwsh -NoProfile -File .\show-item.ps1 -LiteralPath .\sample.txt
```

Lệnh thứ hai chỉ chạy khi `pwsh` (PowerShell 7+) đã cài, tạo **một PowerShell process mới** với environment kế thừa tùy launcher. Trên Windows PowerShell 5.1, executable tương ứng thường là `powershell.exe`.

### 17.1. Lấy mã thoát của PowerShell child

Nếu một script/process thực sự chạy qua `pwsh -File`, shell gọi nhìn thấy kết quả theo cơ chế native executable:

```powershell
# Minh hoa: chi dung khi pwsh va script that su ton tai.
# pwsh -NoProfile -File .\show-item.ps1 -LiteralPath .\sample.txt
# $code = $LASTEXITCODE
```

Đừng suy luận quá mức từ việc script phát một object hoặc có `return 1`: mã thoát process phụ thuộc quy tắc `exit`, exception và cách PowerShell được gọi.

### 17.2. `Start-Process` khác `&`

Trên Windows, có thể dùng `Start-Process` để quản lý process theo object và tùy chọn chờ:

```powershell
$process = Start-Process `
    -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Process exit code = $($process.ExitCode)"
```

`& $exe args` chạy native command và thông thường **chờ lệnh kết thúc trong dòng lệnh đang chạy**. `Start-Process` tạo một process được quản lý qua API, có thể không chờ nếu không yêu cầu; với `-PassThru -Wait`, caller dùng `.ExitCode`.

Đừng trộn `$LASTEXITCODE` của một lời gọi native gần nhất với `.ExitCode` của một process object mà `Start-Process` trả. Đối với PowerShell job (`Start-Job`), `Wait-Job`/`Receive-Job` lại là một API khác.

## 18. Execution policy và trust với `.ps1`

Trên Windows, script `.ps1` có thể chịu **PowerShell execution policy** theo các scope như Process, CurrentUser, LocalMachine hoặc Group Policy. Có thể **chỉ đọc**:

```powershell
Get-ExecutionPolicy -List
```

Những policy như Restricted, RemoteSigned, AllSigned và các scope liên quan có ý nghĩa theo phiên bản/nền tảng. Một file script có thể không được thực thi dù bạn gọi đường dẫn đúng.

Điểm quan trọng:

- **Execution policy không phải ranh giới bảo mật** đủ để tin một script; nó giúp giảm chạy nhầm trong các tình huống, không thay kiểm tra mã, chữ ký và nguồn.
- Trên Linux/macOS với PowerShell 7+, behavior của execution policy không giống Windows registry policy.
- Không khuyến nghị đổi Machine policy, bỏ qua policy hoặc thay Group Policy chỉ để chạy một ví dụ chưa được kiểm toán.
- `-NoProfile` chỉ tránh nạp PowerShell profiles theo cơ chế command-line, **không** có nghĩa vô hiệu mọi chính sách thực thi.

Nếu script bị chặn, kiểm tra nguồn file, chính sách tổ chức và cơ chế ký/phê duyệt trước khi thực thi. Không tự động dùng các lệnh vượt policy khi chưa có thẩm quyền.

## 19. Modules, `PSModulePath` và `PATH`

Hai biến rất dễ nhầm:

| Tên | Dùng chủ yếu để tìm | Ví dụ |
| --- | --- | --- |
| **`PATH` / `Path`** | Native executable và một số cơ chế tìm command hệ điều hành. | `git.exe`, `python.exe`, `cmd.exe`. |
| **`PSModulePath`** | Các vị trí PowerShell dùng để tìm **module** theo quy tắc import/autoload. | Module cung cấp cmdlet/function. |

PowerShell:

```powershell
$env:Path
$env:PSModulePath
Get-Module -ListAvailable | Select-Object -First 10 Name, Version, Path
```

Các giá trị và phân cách danh sách path thay đổi theo hệ điều hành (Windows thường `;`, Unix thường `:`). Không ghép `PSModulePath` như thể đó là `PATH` của executable hoặc ngược lại.

### 19.1. `Import-Module` thay command discovery

Khi một module được import, các exported cmdlet/function/alias của nó có thể xuất hiện trong session và thay cách tên command được phân giải. PowerShell còn có cơ chế **module autoload**, nhưng không phải mọi module đều được import trong mọi phiên.

Để kiểm tra command đến từ đâu:

```powershell
Get-Command Get-ChildItem |
    Select-Object Name, CommandType, ModuleName, Source
```

Không giả định Source luôn là đường dẫn file thực thi. Với cmdlet từ module, `Source` có thể là tên module; với application, trường tương ứng có thể là path.

### 19.2. Phiên bản module và cập nhật

Nếu một command có option ở máy A nhưng không có ở máy B:

1. Kiểm tra PowerShell version/edition.
2. Kiểm tra command type.
3. Kiểm tra module name/version.
4. Kiểm tra application version nếu là native.
5. Đọc help cài đặt cho đúng bản.

**Không tự cài hoặc cập nhật module** chỉ để làm một ví dụ trong bài; module là mã có thể thực thi trong phiên của bạn và có quyền tương ứng.

## 20. So sánh với Bash và CMD để tránh dịch lệnh sai

| Nhu cầu | PowerShell | Bash | CMD |
| --- | --- | --- | --- |
| Liệt kê lệnh cùng tên | `Get-Command name -All` | `type -a name` | `where name` cho executable, `help` cho nội bộ. |
| Định nghĩa hàm | `function Get-Thing { ... }` | `get_thing() { ...; }` | `call :label` trong batch như subroutine. |
| Alias | `Get-Alias`, `Set-Alias` | `alias`, `type` | Không cùng hệ alias shell tổng quát. |
| Thực thi script cùng interpreter | `& .\file.ps1` | `bash ./file.sh` (Bash con) hoặc `./file.sh` theo shebang | `call file.cmd` khi gọi từ batch và muốn quay lại. |
| Nạp mã vào scope hiện tại | `. .\file.ps1` | `source ./file.sh` hoặc `. ./file.sh` | `call` có quy tắc batch, không cùng scope model. |
| Gọi native với đối số | `& $exe @args` | `"$exe" "${args[@]}"` trong Bash. | Gọi `program.exe` với parser CMD. |
| Status native | `$LASTEXITCODE` | `$?` ngay sau command. | `%ERRORLEVEL%` hoặc `if errorlevel N`. |
| Dữ liệu pipeline | **Object** đối với cmdlet/function. | Byte stream qua stdout/stdin. | Chủ yếu text/byte stream qua pipe. |
| Lỗi cmdlet/function | Error records, `try/catch`, `-ErrorAction Stop`. | Exit status, stderr, `trap`. | `ERRORLEVEL`, kiểm tra lệnh. |
| Nền và job | `Start-Job`, `Start-Process` theo mục đích. | `&`, `$!`, `wait`, job control. | `start`/`start /wait` theo CMD. |

Không có ánh xạ một-một hoàn toàn:

- `&` ở đầu lời gọi PowerShell là **call operator**; trong Bash đặt cuối lệnh là **background operator**; trong CMD thường là **command separator**.
- `return 1` trong function PowerShell phát dữ liệu, còn `return 1` trong function Bash là status.
- `where` trong PowerShell có thể là alias `Where-Object`; trong CMD `where` là tiện ích tìm executable.
- `ls` trong PowerShell có thể là alias `Get-ChildItem`; trong Bash thường là native `ls`.
- `Get-ChildItem` phát object; `ls -l` phát text. Không parse text PowerShell bằng logic Bash nếu có property sẵn.

### 20.1. PowerShell cũng có execution/scope semantics riêng

`$env:NAME = ...` thay environment trong **PowerShell process hiện tại**; `export NAME=value` của Bash thay biến export trong Bash hiện tại. Hai câu lệnh có mục tiêu gần nhau nhưng parser, cách chạy child, scope và quoting khác.

Khi PowerShell chạy một `.cmd`/`.bat`, **CMD parser** có thể tham gia thêm; đừng áp dụng quy tắc dấu nháy của PowerShell làm giả định về `%VAR%`, `^`, `!` và delayed expansion của CMD.

## 21. Ví dụ đầy đủ: phân loại một file bằng PowerShell function

Mục tiêu: kiểm tra một đường dẫn file **đã tồn tại**, phát object chứa tên và kích thước, đồng thời trả lỗi rõ nếu path không thể đọc. Đây là ví dụ không ghi file, không gọi mạng và không dựa vào native command.

```powershell
function Get-SafeFileInfo {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralPath
    )

    try {
        $file = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

        if ($file.PSIsContainer) {
            throw "Not a regular file: $LiteralPath"
        }

        [pscustomobject]@{
            Name         = $file.Name
            FullName     = $file.FullName
            SizeBytes    = $file.Length
            LastWriteUtc = $file.LastWriteTimeUtc
        }
    }
    catch {
        throw
    }
}

try {
    $report = Get-SafeFileInfo -LiteralPath '.\sample file.txt'

    $report |
        Select-Object Name, SizeBytes, LastWriteUtc
}
catch {
    Write-Error -ErrorRecord $_
}
```

Thay đường dẫn `.\sample file.txt` bằng một file thử nghiệm thực sự tồn tại. Khi file không có, `Get-Item -ErrorAction Stop` tạo terminating error và caller nhận lỗi ở `catch`.

### 21.1. Vì sao mẫu này dễ bảo trì?

- Function có nhiệm vụ **đọc metadata**, không sửa file.
- Input được cung cấp bằng named parameter `-LiteralPath` để tránh wildcard parsing ngoài ý muốn.
- Dữ liệu thành công là **object có property rõ**, không phải bảng văn bản cố định.
- Lỗi có thể được caller xử lý như terminating error.
- Lớp presentation (`Select-Object`) nằm **ở ngoài function**, nên caller có thể chọn format khác.
- Không cần `PATH`, `where.exe`, `cmd.exe` hoặc phần mềm thứ ba.

### 21.2. Giới hạn cần biết

- File có thể bị thay đổi giữa `Get-Item` và lúc sử dụng tiếp (TOCTOU).
- Nhận metadata không chứng minh nội dung file đọc được hoặc có định dạng hợp lệ.
- Path có thể là symlink/reparse point hoặc provider item có hành vi khác; nếu yêu cầu “regular file”, cần kiểm tra chặt theo nền tảng và policy hơn là chỉ `PSIsContainer`.
- Exceptions khi ứng dụng không đủ quyền cần được phân loại theo nghiệp vụ, không chỉ in một message rồi coi như success.

Trong script sản xuất, tách **validation**, **processing**, **output** và **workflow policy** khi chúng có những lý do thay đổi khác nhau.

## 22. Test không gây tác động và cách quan sát output

Có thể test một function thuần dữ liệu:

```powershell
function ConvertTo-UpperText {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Value
    )

    return $Value.ToUpperInvariant()
}

$result = ConvertTo-UpperText -Value 'hello world'

if ($result -ceq 'HELLO WORLD') {
    'PASS'
}
else {
    throw 'Unexpected result'
}
```

Dùng `-ceq` khi muốn so sánh có phân biệt chữ hoa/chữ thường. Test function không cần gọi executable lạ hoặc sửa PATH.

### 22.1. Kiểm tra loại đầu ra thật

```powershell
$result = ConvertTo-UpperText -Value 'test'
$result.GetType().FullName
```

Với object output:

```powershell
Get-Item -LiteralPath . | Get-Member
```

Đừng suy kiểu chỉ từ cách dữ liệu được **hiển thị**. Một object có thể format thành bảng, nhưng vẫn là object với property và method.

### 22.2. Test lỗi của function đúng ngữ nghĩa

```powershell
function Assert-PositiveInteger {
    param([int]$Value)

    if ($Value -le 0) {
        throw 'Value must be positive'
    }
}

$expectedErrorSeen = $false

try {
    Assert-PositiveInteger -Value 0
}
catch {
    if ($_.Exception.Message -eq 'Value must be positive') {
        $expectedErrorSeen = $true
    }
    else {
        throw
    }
}

if (-not $expectedErrorSeen) {
    throw 'FAIL: expected validation error was not raised'
}

'PASS: expected validation error observed'
```

Mẫu này chỉ thông báo **PASS** nếu bắt được lỗi có thông điệp mong đợi. Biến cờ được khởi tạo **trước `try`** để trường hợp không có exception làm test thất bại; lỗi bất ngờ được ném lại, không bị coi là thành công.

Một test tốt phải kiểm tra **thông điệp hoặc loại exception chính xác**, và khi không có lỗi mong đợi thì kết thúc kiểm thử thất bại **bên ngoài nhánh bắt lỗi chung**. Dùng Pester hoặc framework tương ứng khi xây dựng bộ test thực tế.

## 23. Các lỗi thường gặp theo loại command

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| `ls` khác lệnh Unix mong đợi | Alias PowerShell hoặc function trùng tên. | `Get-Command ls -All`; gọi đúng command mong muốn. |
| `where` không tìm file | Alias `Where-Object` đã được phân giải. | `Get-Command where -All`, `where.exe` trên Windows. |
| Script `.ps1` không tìm thấy dù nằm ở CWD | PowerShell yêu cầu path rõ như `.\`. | `Test-Path`, gọi `.\script.ps1` hoặc `& $path`. |
| Script có `return 7` nhưng caller không nhận exit code 7 | `return` phát giá trị trong PowerShell. | Dùng exception/result/`exit` đúng ngữ cảnh. |
| Function phát thêm một giá trị lạ | Một expression/lời gọi trong function có output không được thu. | Kiểm tra tất cả expression trên success stream. |
| `catch` không bắt lỗi native exit 7 | Native status không tự thành terminating error. | Kiểm tra `$LASTEXITCODE` ngay sau native. |
| `$LASTEXITCODE` vẫn là 7 dù cmdlet sau đó thành công | Cmdlet không mặc định cập nhật `$LASTEXITCODE`. | Đừng dùng mã native để kết luận trạng thái cmdlet. |
| `-ErrorAction Stop` không hoạt động như mong đợi với `.exe` | Native program không phải cmdlet. | Đọc help của executable, kiểm tra exit code. |
| `Get-ChildItem -Path` khó tìm tên có `[]` | Wildcard parsing. | Dùng `-LiteralPath` khi tham số hỗ trợ. |
| Đường dẫn có dấu cách bị phân tách | Quoting/parser native/CMD không đúng. | Dùng `&` và argv tách riêng, kiểm tra shell đích. |
| Function có trong terminal nhưng CI không thấy | Function chỉ nằm trong session/profile. | Import module hoặc nạp script tin cậy có chủ đích. |
| Module command không xuất hiện | Module không cài/chưa import/autoload hoặc version khác. | `Get-Module -ListAvailable`, `Get-Command -All`. |
| `.ps1` bị từ chối chạy | Execution policy, quyền hoặc nguồn script. | `Get-ExecutionPolicy -List`, xem trust/chính sách. |
| Native stdout thành text, mất property | Native command không phát PowerShell object. | Dùng JSON/structured output hoặc parser rõ. |
| `Format-Table` ở giữa làm pipeline sai | Dữ liệu bị chuyển thành formatting records. | Format ở cuối hoặc giữ object tới bước xử lý cuối. |
| `PATH` đúng nhưng command sai bản | Trùng tên, alias/function/extension hoặc launcher khác. | `Get-Command -All`, kiểm tra `Source` và phiên bản. |

## 24. Bảo mật khi gọi command trong PowerShell

PowerShell là ngôn ngữ lập trình có thể truy cập filesystem, registry, network và process API. Command discovery hoặc scope **không tự tạo vùng an toàn**.

1. **Xác minh command đích** bằng `Get-Command -All` khi có nguy cơ trùng tên hoặc PATH không tin cậy.
2. **Không dot-source/import script không tin cậy**; `.ps1` và module là **mã thực thi**.
3. **Không `Invoke-Expression` với chuỗi có dữ liệu người dùng**; dùng command path cùng arguments riêng.
4. **Đặt đường dẫn bằng `-LiteralPath`** khi cần path không có wildcard; vẫn phải xét symlink/reparse point và quyền.
5. **Không nhầm input validation với authorization**: một path hợp lệ có thể trỏ tới tệp nhạy cảm.
6. **Không coi execution policy là sandbox**; chữ ký/nguồn/trust và least privilege là lớp bảo vệ khác.
7. **Không in toàn bộ environment hoặc error dump chứa secret** vào log công khai.
8. **Đối với native executable, thu `$LASTEXITCODE`** và báo đúng điều kiện thành công của ứng dụng.
9. **Không dùng `-WhatIf` như bảo đảm cho mọi command**: nó chỉ có ý nghĩa khi đích hỗ trợ.
10. **Giữ dữ liệu dạng object**, tránh parse text locale-dependent khi có API mạnh kiểu.
11. **Tách file script chạy tác vụ khỏi thư viện function** để việc import không vô tình thực hiện deployment/xóa file.
12. **Hạn chế privilege**: không chạy PowerShell với quyền admin chỉ để thử `Get-Command` hoặc xem metadata.
13. **Không sửa global PATH/profile** để ép một ví dụ hoạt động, nếu một process test hoặc đường dẫn executable đủ dùng.
14. **Kiểm tra phiên bản** trước khi dựa vào cú pháp native argument passing, encoding hoặc module của PowerShell 7+.

## 25. Checklist trước khi tự động hóa một command

1. **Đây là loại lệnh gì?** Cmdlet, Function, Alias, ExternalScript hay Application?
2. **Tên có bị che không?** `Get-Command name -All`.
3. **Nó đến từ đâu?** Module, function hiện có, `.ps1` hay executable trong PATH?
4. **Cách gọi đúng là gì?** Named parameters PowerShell hay native argv?
5. **Đường dẫn có chứa dấu cách hoặc wildcard không?** `-LiteralPath` nếu cmdlet hỗ trợ; quote/splat args cho native.
6. **Đầu ra là object hay text?** Dùng `Get-Member` hoặc tài liệu format output.
7. **Có output thừa từ function không?** Thu hoặc bỏ biểu thức debug không mong muốn.
8. **Lỗi là terminating hay non-terminating?** Cmdlet có `-ErrorAction Stop` khi cần.
9. **Native exit status được kiểm tra chưa?** Lưu `$LASTEXITCODE` ngay sau lời gọi.
10. **Tác vụ có ghi/xóa dữ liệu không?** Xem `-WhatIf`/ShouldProcess, backup và quyền phù hợp.
11. **Script chạy trong scope nào?** `&` hay dot-source, process hiện tại hay `pwsh -File`?
12. **Có phụ thuộc profile/module cục bộ không?** CI có thể thiếu; import explicit khi cần.
13. **Execution policy/trust có đúng không?** Không bỏ qua chính sách bảo mật để thử.
14. **Có native quoting khác giữa phiên bản?** Test trên Windows PowerShell và PowerShell 7 nếu phải hỗ trợ cả hai.
15. **Đã kiểm tra output và mã lỗi bằng test nhỏ chưa?** Không để log “Done” che một child đã fail.

## 26. Bài thực hành

### Bài A — Phân loại năm loại command

Cho các tên `Get-ChildItem`, `gci`, `Get-Report` do người dùng định nghĩa, `.\report.ps1` và `git.exe` (nếu cài). Hãy xác định từng loại và mô tả dữ liệu nhận/trả của nó.

Dùng `Get-Command -All` trên một phiên PowerShell thực; giải thích tại sao cùng một tên có thể cho kết quả khác nhau giữa hai máy.

### Bài B — Command precedence và alias

Trong PowerShell:

```powershell
Get-Command ls -All
Get-Command where -All
Get-Command where.exe -All
```

Vì sao `where` và `where.exe` có thể khác? Một function tên trùng cmdlet có nguy cơ gì? Dùng cú pháp module-qualified thế nào để gọi đúng cmdlet?

### Bài C — Đọc help trước khi chạy

Chọn `Get-ChildItem` và làm các bước:

1. `Get-Command Get-ChildItem -Syntax`.
2. `Get-Help Get-ChildItem -Examples`.
3. Tra `-LiteralPath` và `-Path`.
4. Giải thích khi nào wildcard `[]` có thể gây nhầm.

Không cần đọc/xóa file ngoài thư mục thử nghiệm.

### Bài D — Object pipeline so với native text

So sánh output của `Get-ChildItem` với `cmd.exe /c dir` trên Windows. Lệnh nào có object property `Length`? Dùng `Get-Member` để xác minh thay vì đoán từ bảng đang hiển thị.

### Bài E — Function và `return`

```powershell
function Get-Values {
    1
    return 2
}
Get-Values
```

Dự đoán output. Giải thích vì sao đây không phải “return mã thoát 2” như trong Bash. Viết function chỉ phát **một object** và không có log trên success pipeline.

### Bài F — Advanced function có validation

Viết `ConvertTo-Stage` với `[CmdletBinding()]`, `[ValidateSet('dev','test','prod')]`, tham số `Stage`, rồi chuẩn hóa thành chữ thường. Test input hợp lệ và không hợp lệ; mô tả loại lỗi PowerShell phát ra.

### Bài G — Alias không phải macro

Hãy tạo một alias thử nghiệm tên không trùng command đang có, trỏ tới `Get-ChildItem`. Vì sao alias không biểu diễn trực tiếp `Get-ChildItem -Force` cùng đối số? Viết function wrapper thay thế và gỡ alias bạn vừa tạo.

### Bài H — `&` so với dot-source

Có file `.ps1` tin cậy định nghĩa function `Get-Report`. So sánh:

```powershell
& .\helpers.ps1
. .\helpers.ps1
```

Trường hợp nào function có thể ở lại scope caller? Vì sao dot-source file chưa kiểm tra có rủi ro? PowerShell `&` ở đây khác Bash `sleep 1 &` ở đâu?

### Bài I — Native argv

Một executable nhận `--input "file with spaces.txt"` và `--mode test`. Viết lời gọi PowerShell dùng `$exe` và mảng `$arguments` rồi `& $exe @arguments`; giải thích vì sao ghép cả lệnh thành một chuỗi để `Invoke-Expression` là sai khi input không tin cậy.

### Bài J — `$LASTEXITCODE` so với `$?`

Trên Windows, chạy:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE
"Saved: $code"
```

Dự đoán `$code`. Vì sao đọc `$?` **sau** lệnh in `Saved` không trả lời được câu hỏi native command đã thành công? Khi nào `$LASTEXITCODE` có thể còn giá trị cũ?

### Bài K — Cmdlet errors và native errors

Viết một đoạn `try/catch` dùng `Get-Item -ErrorAction Stop` cho path không tồn tại. Sau đó viết một đoạn gọi native exit `7` rồi kiểm tra `$LASTEXITCODE` và `throw`. So sánh hai cơ chế lỗi.

### Bài L — PowerShell streams

Viết function phát một `[pscustomobject]` và đồng thời dùng `Write-Verbose`/`Write-Warning`. Khi caller chỉ muốn object, vì sao không in log bằng `Write-Output`? Chỉ rõ các stream phù hợp và cách bật verbose.

### Bài M — Script scope và process scope

Giải thích khác biệt của:

```powershell
& .\report.ps1
pwsh -NoProfile -File .\report.ps1
```

khi `pwsh` có sẵn. Lời gọi nào tạo process mới? Biến của caller và `$LASTEXITCODE` cần được hiểu như thế nào?

### Bài N — Module và PATH

Trong một máy đã có PowerShell, so sánh:

```powershell
$env:Path
$env:PSModulePath
Get-Module -ListAvailable
```

Vì sao việc thêm một thư mục module vào `PATH` chưa chắc giúp PowerShell import module? `Get-Command` và `ModuleName` giúp chẩn đoán ra sao?

### Bài O — Kịch bản CI dùng cả cmdlet và native

Một job CI cần:

1. Xác thực đường dẫn input bằng cmdlet.
2. Gọi executable native để kiểm thử.
3. Thu stdout/stderr theo chính sách log.
4. Thu **mã thoát native** trước khi chạy native khác.
5. Phát object báo cáo nếu thành công.
6. Trả failure status cho CI nếu bất kỳ bước bắt buộc nào thất bại.

Hãy thiết kế hai function `Test-Input` và `Invoke-NativeCheck` với hợp đồng dữ liệu/lỗi rõ ràng, rồi một entry-point script điều phối. Giải thích vì sao không thể chỉ viết `Write-Output 'Done'` để chứng minh native check thành công.

### Bài P — Phân biệt Bash, CMD, PowerShell

Nêu ý nghĩa của dấu `&` trong ba câu lệnh:

```powershell
& '.\tool with spaces.exe' '--help'
```

```bash
sleep 3 &
```

```bat
echo One & echo Two
```

Tại sao không thể chuyển nguyên một dòng giữa ba shell rồi mong parser và semantics tương đương?

**Kết quả cần đạt:** người học phân biệt được **cmdlet, function, alias, script và native application**, kiểm tra tên được phân giải bằng `Get-Command -All`, hiểu sự khác nhau giữa **object pipeline** và native text, viết function/script có hợp đồng rõ, dùng `&`/dot-source đúng mục đích, truyền đối số native an toàn, phân loại `$?` với `$LASTEXITCODE` và `try/catch`, đồng thời tránh nhầm cú pháp PowerShell với Bash hoặc CMD.
