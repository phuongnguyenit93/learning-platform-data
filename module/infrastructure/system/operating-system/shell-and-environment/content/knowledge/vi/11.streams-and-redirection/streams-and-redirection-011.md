# Các luồng bổ sung trong PowerShell

Trong terminal, dữ liệu, lỗi, cảnh báo, tiến độ và thông tin gỡ lỗi thường cùng hiện lên màn hình. Nhưng **nhìn thấy cùng trên màn hình không có nghĩa chúng đi qua cùng một luồng** (*stream*). PowerShell có mô hình đầu ra giàu ngữ nghĩa hơn stdout/stderr thông thường: sáu luồng có thể chuyển hướng gồm **Success, Error, Warning, Verbose, Debug và Information**. Hiểu chúng giúp script trả dữ liệu sạch qua pipeline, báo lỗi đúng cách, và ghi log không làm hỏng JSON hay kết quả cho bước kế tiếp.

Bài này thuộc chương **Luồng và chuyển hướng** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Từ nền tảng shell, đường dẫn, quoting, biến môi trường, pipeline và mã thoát, chúng ta học cách phân loại đầu ra PowerShell, chuyển hướng theo luồng, kiểm soát thông báo bằng preference và phân biệt cmdlet với chương trình native.

**Sau bài này, bạn có thể:**

- Nhận diện sáu luồng đánh số `1` đến `6` và mục đích của từng luồng.
- Chuyển riêng Warning, Verbose, Debug, Information thay vì chỉ dùng `>` hoặc `2>`.
- Dùng `*>`, `n>&1` và toán tử nối thêm có chủ đích.
- Giải thích vì sao `Write-Progress` và một số hiển thị của host không phải dữ liệu chuyển hướng như sáu luồng trên.
- Phân biệt thông báo lỗi với lỗi dừng, mã thoát native và đối tượng trên pipeline.
- Thiết kế script PowerShell phát dữ liệu Success ổn định, log đủ dùng và tránh lộ secret.

## 1. PowerShell phân loại đầu ra như thế nào?

Trong Bash, người mới học thường biết ba file descriptor tiêu chuẩn: stdin (`0`), stdout (`1`) và stderr (`2`). PowerShell cũng kết nối với luồng hệ điều hành khi chạy chương trình ngoài, nhưng có thêm **luồng logic riêng** dành cho các thông điệp PowerShell.

Một lệnh PowerShell có thể đồng thời tạo dữ liệu kết quả và thông tin chẩn đoán:

~~~text
                       PowerShell command
                               |
                +--------------+-------------+
                |                            |
       Success stream (1)           Diagnostic streams
                |                            |
       Pipeline / data                     Error (2)
       for next command                   Warning (3)
                                           Verbose (4)
                                            Debug (5)
                                     Information (6)

Progress: hiển thị riêng, không chuyển hướng bằng 1> ... 6>
~~~

Ví dụ:

~~~powershell
Get-Process |
    Select-Object -First 3 Name, Id
~~~

`Get-Process` phát ra các **đối tượng tiến trình** trên Success stream, và `Select-Object` nhận những đối tượng đó để xử lý tiếp. Pipeline PowerShell giữa các cmdlet không chỉ là chuỗi văn bản được tách theo dòng.

Một thông báo lỗi, cảnh báo hay debug không mặc nhiên là đối tượng dữ liệu dành cho `Select-Object`. Đây là lý do nên tách nội dung điều khiển/vận hành khỏi kết quả chương trình.

## 2. Sáu luồng có thể chuyển hướng

| Số | Tên luồng | Lệnh thường phát | Mục đích |
| ---: | --- | --- | --- |
| `1` | **Success** | `Write-Output`, `Get-Item` | Kết quả cho caller và pipeline |
| `2` | **Error** | `Write-Error`, lỗi cmdlet | Lỗi có thể xử lý hoặc điều tra |
| `3` | **Warning** | `Write-Warning` | Cảnh báo chưa chắc phải dừng |
| `4` | **Verbose** | `Write-Verbose` | Chi tiết vận hành khi yêu cầu |
| `5` | **Debug** | `Write-Debug` | Chẩn đoán sâu, có thể tương tác |
| `6` | **Information** | `Write-Information`, cơ chế `Write-Host` hiện đại | Thông tin chung, sự kiện vận hành |

Luồng **Information (6)** được bổ sung từ **PowerShell 5.0**, nên có trong Windows PowerShell 5.1 và PowerShell 7.x. Hành vi hiển thị, encoding và luồng native có thể khác nhau theo phiên bản và host.

Một số lưu ý quan trọng:

- Có dữ liệu trên **Success (1)** không chứng minh toàn bộ lệnh đã thành công. Một lệnh có thể phát dữ liệu rồi báo lỗi non-terminating.
- Có Warning không mặc nhiên đồng nghĩa lỗi, và không tự đặt mã thoát native.
- Các stream khác Success thường phục vụ người dùng hoặc hệ thống logging; chỉ trộn chúng vào Success khi chương trình nhận thực sự cần.
- Số `3` trong PowerShell là **Warning**, không phải một file descriptor Unix mà bạn nên suy đoán từ `3>&1` của Bash.

## 3. Success stream (1): trả dữ liệu thay vì thông báo

`Write-Output` phát giá trị ra Success stream:

~~~powershell
Write-Output 'alpha'
Write-Output 'beta'
~~~

Có thể dùng pipeline:

~~~powershell
'alpha', 'beta' |
    ForEach-Object { $_.ToUpperInvariant() }
~~~

Kết quả:

~~~text
ALPHA
BETA
~~~

Trong PowerShell, biểu thức không được gán/loại bỏ ở vị trí phù hợp cũng có thể phát kết quả **ngầm định**:

~~~powershell
function Get-Double {
    param([int] $Value)
    $Value * 2
}

Get-Double -Value 8
~~~

Kết quả là một số `16`. Nhưng nếu thêm thông báo như dữ liệu:

~~~powershell
function Get-DoubleBad {
    param([int] $Value)

    "Processing $Value"
    $Value * 2
}

Get-DoubleBad -Value 8
~~~

function phát ra **hai đối tượng Success**: chuỗi chẩn đoán và số. Downstream như `Measure-Object` hoặc `ConvertTo-Json` có thể đếm hoặc serialize cả hai.

Cách làm phù hợp:

~~~powershell
function Get-DoubleSafe {
    [CmdletBinding()]
    param([int] $Value)

    Write-Verbose "Processing $Value"
    $Value * 2
}

Get-DoubleSafe -Value 8
Get-DoubleSafe -Value 8 -Verbose
~~~

Trong cả hai lời gọi, dữ liệu trên Success vẫn chỉ là số `16`. Lần thứ hai còn có Verbose message ở luồng riêng.

## 4. Error stream (2): lỗi PowerShell

`Write-Error` tạo `ErrorRecord`, thường là lỗi **non-terminating** theo hành vi mặc định: lệnh có thể tiếp tục chạy sau khi phát lỗi.

~~~powershell
Write-Error 'One item could not be processed'
Write-Output 'Continuing with next step'
~~~

Chuyển hướng Error vào file:

~~~powershell
Get-Item -LiteralPath './not-found.txt' 2> errors.log
~~~

Ví dụ chủ động truy cập đường dẫn không tồn tại để minh họa. `2>` đưa Error stream vào `errors.log`; **không có nghĩa lỗi được giải quyết hoặc quá trình tự trở thành thành công**.

### 4.1. Non-terminating và terminating error

Khi script không thể tiếp tục nếu một bước thất bại, sử dụng `-ErrorAction Stop` với cmdlet phù hợp và `try/catch`:

~~~powershell
try {
    Get-Item -LiteralPath './not-found.txt' -ErrorAction Stop
}
catch {
    Write-Warning "Cannot continue: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` có thể chuyển một lỗi non-terminating của cmdlet sang trường hợp dừng để `catch` xử lý. `throw` tạo lỗi terminating:

~~~powershell
function Assert-InputFile {
    param([string] $Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Missing input file: $Path"
    }
}
~~~

`Write-Warning` trong `catch` chỉ thông báo cho người dùng: nếu caller cần biết job thất bại, hãy dùng `throw` hoặc một kết quả/trạng thái có hợp đồng rõ ràng, không chỉ in warning.

### 4.2. Redirect khác với xử lý lỗi

`2> file` thay đổi **đích hiển thị/ghi nội dung lỗi**, không thay thế `try/catch`, validation, rollback hay kiểm tra kết quả thực thi. Không dùng việc “không còn thấy lỗi trên màn hình” làm bằng chứng tác vụ đã thành công.

## 5. Warning stream (3): điều kiện đáng chú ý

`Write-Warning` thường dùng khi một tác vụ vẫn có thể tiếp tục nhưng người dùng cần lưu ý:

~~~powershell
function Get-SampleReport {
    [CmdletBinding()]
    param()

    Write-Warning 'Using cached data'
    [pscustomobject]@{
        Source = 'cache'
        Count  = 12
    }
}
~~~

Gọi:

~~~powershell
Get-SampleReport |
    Select-Object Source, Count
~~~

Đối tượng report đi qua Success stream; warning không biến thành một dòng dữ liệu report. Chuyển hướng warning:

~~~powershell
Get-SampleReport 3> warnings.log
~~~

Chỉ warning được ghi vào `warnings.log`, còn kết quả Success vẫn có thể xuất hiện trên màn hình hoặc đi tiếp qua pipeline.

Nên chọn Error nếu kết quả thực chất **không còn hợp lệ**, thay vì dùng Warning để che giấu thất bại. Ngược lại, điều kiện cache cũ hoặc tính năng sắp bị bỏ hỗ trợ có thể hợp lý hơn ở Warning.

## 6. Verbose stream (4): thông tin chi tiết theo yêu cầu

`Write-Verbose` mô tả các bước xử lý, tùy chọn hoặc nguồn dữ liệu được dùng:

~~~powershell
function Get-ConfigValue {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string] $Name)

    Write-Verbose "Reading configuration: $Name"

    [pscustomobject]@{
        Name  = $Name
        Value = 'sample'
    }
}
~~~

Gọi bình thường:

~~~powershell
Get-ConfigValue -Name 'APP_MODE'
~~~

Gọi có thông tin chi tiết:

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose
~~~

`[CmdletBinding()]` giúp function sử dụng common parameters phù hợp, chẳng hạn `-Verbose`, `-Debug` và `-ErrorAction`. Dữ liệu trả về không đổi, chỉ thông báo Verbose được bật.

Chuyển Verbose riêng:

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log
~~~

Nếu chưa yêu cầu phát Verbose bằng `-Verbose` hoặc preference phù hợp, luồng này thường không hiển thị thông báo. Vì vậy chỉ đặt `4>` chưa phải bảo đảm mọi thông tin Verbose sẽ được phát.

### 6.1. Verbose không phải Success output

~~~powershell
function Get-CountBad {
    'Counting...'  # Vô tình lọt vào Success.
    5
}

Get-CountBad | Measure-Object
~~~

`Measure-Object` có thể đếm cả thông báo và số. Sửa bằng `Write-Verbose`:

~~~powershell
function Get-CountGood {
    [CmdletBinding()]
    param()

    Write-Verbose 'Counting...'
    5
}

Get-CountGood -Verbose | Measure-Object
~~~

Lúc này downstream nhận đúng **một đối tượng dữ liệu** trên Success. Đây là nguyên tắc nền tảng để tạo output dễ kiểm tra, nhất là khi xuất JSON/CSV.

## 7. Debug stream (5): chẩn đoán sâu

`Write-Debug` dùng cho các chi tiết phát hiện lỗi như nhánh quyết định, trạng thái tạm hoặc bước tính toán bên trong:

~~~powershell
function Test-Decision {
    [CmdletBinding()]
    param([int] $Value)

    Write-Debug "Raw input value=$Value"
    $Value -ge 10
}
~~~

Debug thường không hiển thị theo mặc định. `-Debug` và `$DebugPreference` kiểm soát hành vi, nhưng **một số cấu hình Debug có thể hỏi người dùng hoặc chuyển sang chế độ tương tác**. Tránh bật `-Debug` bừa bãi trong job CI.

Để quan sát Debug không hỏi tương tác, ví dụ sau đặt `Continue` trong phạm vi script block riêng:

~~~powershell
& {
    $oldPreference = $DebugPreference
    try {
        $DebugPreference = 'Continue'
        Write-Debug 'Diagnostic detail'
    }
    finally {
        $DebugPreference = $oldPreference
    }
} 5> debug.log
~~~

`5>` chuyển Debug stream sang file. Ví dụ chỉ dùng một thông điệp mô phỏng; trong hệ thống thật không ghi secret hoặc thông tin nhạy cảm vào Debug chỉ vì nó thường bị ẩn.

**Verbose** dùng cho người vận hành cần mô tả quá trình, **Debug** thường cho người phát triển phân tích trạng thái sâu hơn. Không phải mọi người vận hành cần bật cả hai.

## 8. Information stream (6): sự kiện vận hành

`Write-Information` phù hợp khi có sự kiện không phải dữ liệu của pipeline, lỗi, warning hoặc debug:

~~~powershell
Write-Information 'Import started' -InformationAction Continue
~~~

Theo preference mặc định thông thường, Information message có thể không hiển thị; `-InformationAction Continue` làm rõ ý định phát thông tin trong ví dụ.

PowerShell hỗ trợ gắn tag cho thông tin:

~~~powershell
Write-Information 'Import completed' -Tags 'Audit', 'Import' `
    -InformationAction Continue
~~~

Information stream có thể mang **InformationRecord** với message, tags và metadata. Nếu ứng dụng cần giữ metadata cho logging, ưu tiên thu record có cấu trúc bằng API/tham số phù hợp; khi redirect ra text, record có thể bị format.

Chuyển hướng:

~~~powershell
Write-Information 'Import completed' -InformationAction Continue 6> information.log
~~~

### 8.1. Information giúp không làm hỏng dữ liệu

~~~powershell
function Get-Count {
    [CmdletBinding()]
    param()

    Write-Information 'Counting sample items' -InformationAction Continue
    3
}

Get-Count | Measure-Object
~~~

`Measure-Object` chỉ nhận **một số** trên Success. Nếu dòng “Counting sample items” được viết bằng `Write-Output`, nó cũng trở thành dữ liệu của pipeline và có thể làm sai kết quả.

## 9. Write-Host và Information stream

`Write-Host` thường dùng cho nội dung trình bày trực tiếp trên terminal:

~~~powershell
Write-Host 'Job is starting'
Write-Output 3
~~~

Trong **PowerShell 5.0 trở lên**, `Write-Host` được triển khai qua cơ chế Information stream và thông điệp của nó có thể được chuyển hướng bằng `6>` trong những trường hợp phù hợp:

~~~powershell
Write-Host 'Host message' 6> host-information.log
~~~

Tuy nhiên, điều này **không có nghĩa mọi thành phần do host vẽ ra** (ví dụ giao diện tương tác, bảng tiến độ, màu sắc) đều được ghi nguyên vẹn vào file redirection.

Chọn đúng API theo mục tiêu:

- **`Write-Output`**: dữ liệu chính để caller xử lý.
- **`Write-Information`**: sự kiện vận hành và thông tin có thể kiểm soát theo luồng.
- **`Write-Host`**: thông báo dành cho người đang sử dụng terminal.
- **`Write-Verbose`**: mô tả thêm khi người dùng yêu cầu.
- **`Write-Debug`**: chi tiết debug chuyên sâu.

Không dùng `Write-Host` để trả dữ liệu cho một pipeline machine-readable.

## 10. Progress: khác sáu luồng có thể redirect

`Write-Progress` dùng để cập nhật tiến độ chạy:

~~~powershell
for ($i = 1; $i -le 5; $i++) {
    $percent = [int](100 * $i / 5)

    Write-Progress -Activity 'Sample task' `
        -Status "Item $i of 5" `
        -PercentComplete $percent
}

Write-Progress -Activity 'Sample task' -Completed
~~~

Progress được hiển thị theo cơ chế host và **không phải một trong sáu luồng chuyển hướng `1>` đến `6>`**. Đừng kỳ vọng `*> all.log` sẽ lưu đầy đủ giao diện progress bar hay mọi trạng thái vẽ trên màn hình.

Nếu job CI cần log tiến độ có thể audit, phát những mốc quan trọng bằng `Write-Information` hoặc structured logger, đồng thời dùng `Write-Progress` như phần hiển thị tùy chọn.

`$ProgressPreference` giúp kiểm soát hiển thị progress theo phạm vi; không thay đổi preference trên toàn bộ session chỉ để thử một lệnh nếu không biết ảnh hưởng đến các công việc khác.

## 11. Các toán tử chuyển hướng luồng

PowerShell cho phép chuyển hướng từng stream, gộp một stream vào Success hoặc gom tất cả stream có thể chuyển hướng:

| Toán tử | Tác dụng |
| --- | --- |
| `> file` hoặc `1> file` | Ghi Success stream ra file |
| `2> file` | Ghi Error stream |
| `3> file` | Ghi Warning stream |
| `4> file` | Ghi Verbose stream |
| `5> file` | Ghi Debug stream |
| `6> file` | Ghi Information stream |
| `*> file` | Ghi tất cả các stream có thể chuyển hướng |
| `n>> file` | Nối thêm nội dung stream n vào file |
| `n>&1` | Gộp stream n vào Success stream |
| `*>&1` | Gộp các stream có thể chuyển hướng vào Success stream |

`>` không có nghĩa “thu hết mọi thứ trên màn hình”; theo mặc định nó chuyển **Success (1)**. Cảnh báo, lỗi hoặc progress có thể vẫn được hiển thị nếu chúng không được xử lý theo luồng tương ứng.

### 11.1. Ghi đè và nối thêm

~~~powershell
Write-Warning 'First warning' 3> warnings.log
Write-Warning 'Second warning' 3>> warnings.log
~~~

`3>` thường tạo/ghi đè file; `3>>` nối thêm. Chỉ chạy ví dụ này trong **thư mục thực hành** mà file `warnings.log` không chứa dữ liệu cần giữ. Với log thật, cần xem xét quyền truy cập, dung lượng và khả năng nhiều tiến trình ghi đồng thời.

### 11.2. Tách kết quả khỏi cảnh báo

~~~powershell
function Invoke-Sample {
    [CmdletBinding()]
    param()

    Write-Warning 'Partial results'
    [pscustomobject]@{
        Item  = 'A'
        Count = 2
    }
}

Invoke-Sample 1> results.txt 3> warnings.txt
~~~

`results.txt` nhận kết quả Success đã format ra text; `warnings.txt` nhận cảnh báo. Nếu cần dữ liệu có cấu trúc cho máy đọc, hãy dùng `ConvertTo-Json` hoặc `Export-Csv` trên **Success objects** thay vì dựa vào format mặc định của `1>`.

### 11.3. Tách Verbose và Information

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log

Write-Information 'Test event' -InformationAction Continue `
    6> information.log
~~~

Toán tử `4>` không tự bắt buộc mọi Verbose message được phát: hành vi còn phụ thuộc `-Verbose` và preference. Với Information cũng cần lựa chọn rõ ý định phát/hiển thị thông tin.

## 12. Gộp stream vào Success bằng n>&1

Đôi khi caller muốn một stream chẩn đoán đi vào pipeline như dữ liệu:

~~~powershell
function Invoke-Check {
    [CmdletBinding()]
    param()

    Write-Output 'DATA'
    Write-Warning 'Check one condition'
}

Invoke-Check 3>&1 |
    ForEach-Object { "Received: $_" }
~~~

`3>&1` đưa Warning vào Success stream. Lệnh phía sau có thể nhận cả dữ liệu và warning record; không được mặc định tất cả cùng một kiểu với output nghiệp vụ.

Gộp mọi stream có thể redirect:

~~~powershell
Invoke-Check *>&1 |
    ForEach-Object { "Received: $_" }
~~~

Ghi mọi luồng có thể redirect vào một file:

~~~powershell
Invoke-Check *> combined.log
~~~

`*>` thuận tiện khi điều tra thủ công nhưng có thể làm mất cấu trúc phân biệt “dữ liệu” và “chẩn đoán” khi bị format ra văn bản. Nó **không thu toàn bộ UI** như progress bar.

### 12.1. Tại sao merge có thể làm sai pipeline?

~~~powershell
Invoke-Check | Measure-Object
Invoke-Check 3>&1 | Measure-Object
~~~

Số lượng đối tượng được đếm có thể khác nhau: lời gọi thứ hai có thêm warning trong Success. Nếu downstream dùng `ConvertTo-Json` hoặc `Export-Csv`, trộn record chẩn đoán có thể làm hỏng schema.

Với các chuyển hướng phức tạp, **thứ tự toán tử có thể ảnh hưởng kết quả**. Nếu không thật sự cần gộp, hãy giữ mỗi stream riêng biệt.


## 13. Thí nghiệm đủ sáu stream

Function sau chủ động phát từng loại thông tin, bao gồm một lỗi non-terminating để học cách phân biệt luồng:

~~~powershell
function Invoke-StreamLab {
    [CmdletBinding()]
    param()

    Write-Output 'SUCCESS: sample record'
    Write-Error 'ERROR: intentional sample' -ErrorAction Continue
    Write-Warning 'WARNING: fallback is active'
    Write-Verbose 'VERBOSE: reading settings' -Verbose

    # Tránh bật -Debug tương tác trong bài thực hành.
    $previous = $DebugPreference
    try {
        $DebugPreference = 'Continue'
        Write-Debug 'DEBUG: internal state'
    }
    finally {
        $DebugPreference = $previous
    }

    Write-Information 'INFORMATION: sample event' `
        -InformationAction Continue
}
~~~

Chạy trong một **thư mục thử nghiệm** đã kiểm tra không chứa các file log cần giữ:

~~~powershell
Invoke-StreamLab `
    1> success.log `
    2> error.log `
    3> warning.log `
    4> verbose.log `
    5> debug.log `
    6> information.log
~~~

Kỳ vọng:

| File | Stream |
| --- | --- |
| `success.log` | Success với `SUCCESS: sample record` |
| `error.log` | Error với thông báo lỗi chủ ý |
| `warning.log` | Warning |
| `verbose.log` | Verbose |
| `debug.log` | Debug |
| `information.log` | Information |

Format, tiền tố, encoding và metadata có thể khác theo PowerShell version/host; thí nghiệm kiểm tra **đúng luồng**, không yêu cầu kết quả byte-for-byte giống mọi máy.

**Chú ý:** function tạo ErrorRecord và Success data cùng lúc. Việc `success.log` có một record **không có nghĩa** toàn bộ job đã hoàn thành hợp lệ. Script thật cần chính sách rõ về lỗi và trạng thái kết thúc.

## 14. Biến Preference điều khiển các luồng

PowerShell có những biến `*Preference` kiểm soát việc xử lý và hiển thị thông báo.

| Biến | Liên quan | Một số giá trị thường gặp |
| --- | --- | --- |
| `$ErrorActionPreference` | Error | `Continue`, `Stop`, `SilentlyContinue` |
| `$WarningPreference` | Warning | `Continue`, `Stop`, `SilentlyContinue` |
| `$VerbosePreference` | Verbose | `SilentlyContinue`, `Continue` |
| `$DebugPreference` | Debug | `SilentlyContinue`, `Continue`, `Inquire` |
| `$InformationPreference` | Information | `SilentlyContinue`, `Continue` |
| `$ProgressPreference` | Progress | `Continue`, `SilentlyContinue` |

Có thêm các trạng thái khác tùy luồng/phiên bản. Một số giá trị `Stop` tạo điều kiện dừng; `Inquire` có thể hỏi tương tác và không thích hợp với CI không có terminal.

Kiểm tra preference hiện tại:

~~~powershell
$ErrorActionPreference
$WarningPreference
$VerbosePreference
$DebugPreference
$InformationPreference
$ProgressPreference
~~~

### 14.1. Ưu tiên common parameter theo từng lệnh

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose

Get-Item -LiteralPath './input.txt' -ErrorAction Stop
~~~

`-Verbose` yêu cầu phát thông tin Verbose ở lệnh hỗ trợ. `-ErrorAction Stop` giúp chuyển một số lỗi non-terminating thành điều kiện có thể bắt bằng `try/catch`.

Các tham số `-WarningAction` và `-InformationAction` kiểm soát thông điệp tương ứng khi command hỗ trợ. Không bật `-Debug` không kiểm soát trong job tự động vì có thể gây yêu cầu tương tác.

### 14.2. SilentlyContinue không chứng minh thành công

`SilentlyContinue` thường giảm hiển thị, **không khắc phục lỗi nghiệp vụ**. Với Error, ẩn thông báo không bảo đảm kết quả có thể sử dụng. Với Verbose/Information, việc phát và thu record phụ thuộc preference, command và redirection; nếu log quan trọng, hãy kiểm chứng trên đúng runtime.

## 15. Thu thông tin vào biến thay vì file

Cmdlet và advanced function hỗ trợ common parameters để lưu một số loại record vào biến.

~~~powershell
function Get-SampleItem {
    [CmdletBinding()]
    param()

    Write-Warning 'Using default item'
    Write-Information 'Fetching default' -InformationAction Continue

    [pscustomobject]@{
        Id     = 7
        Status = 'ready'
    }
}
~~~

Thu riêng kết quả, warning và information:

~~~powershell
$warnings = @()
$information = @()

$data = Get-SampleItem `
    -WarningVariable warnings `
    -InformationVariable information

$data
$warnings
$information
~~~

Một số common parameters hữu ích:

- `-ErrorVariable`: thu ErrorRecord.
- `-WarningVariable`: thu Warning record.
- `-InformationVariable`: thu InformationRecord.
- `-OutVariable`: thu Success data.
- `-ErrorAction`, `-WarningAction`, `-InformationAction`: điều khiển hành vi thông điệp.
- `-Verbose` và `-Debug`: bật chẩn đoán tương ứng.

Không mặc định mọi native executable hỗ trợ những common parameters của PowerShell; option của `git.exe`, `python.exe` hay ứng dụng khác thuộc hợp đồng CLI riêng. Cũng không có một common parameter duy nhất cho mọi stream với cùng semantics.


## 16. Native executable: stdout/stderr khác PowerShell record

Khi gọi chương trình native như `git`, `python` hoặc `node` từ PowerShell, chương trình thường ghi vào **stdout** và **stderr** của hệ điều hành. PowerShell kết nối chúng với redirection/pipeline, nhưng output native không hoàn toàn giống Success object hoặc ErrorRecord của cmdlet.

Ví dụ nếu Python có trong PATH:

~~~powershell
& python -c 'import sys; print("OUT"); print("ERR", file=sys.stderr)' `
    1> native-stdout.log `
    2> native-stderr.log
~~~

Thông thường `native-stdout.log` nhận `OUT`, còn `native-stderr.log` nhận `ERR`.

### 16.1. Stderr không đồng nghĩa process thất bại

Một CLI có thể ghi warning hoặc progress lên stderr nhưng vẫn thoát với **mã 0**. Vì vậy:

- Có dữ liệu trên stderr **không chứng minh** job thất bại.
- Không có dữ liệu stderr cũng **không chứng minh** job thành công.
- Khi kiểm tra native process, dựa vào **hợp đồng mã thoát** và `$LASTEXITCODE`.
- PowerShell 7.2+ có thay đổi trong cách native stderr được redirect tương tác với `$Error` và `$ErrorActionPreference`. Không áp đặt hành vi Windows PowerShell 5.1 lên mọi phiên bản PowerShell 7.x.

Ví dụ lấy exit code ngay sau native command:

~~~powershell
& python -c 'import sys; sys.exit(7)'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Error "Native process failed: exit code $exitCode"
}
~~~

`$LASTEXITCODE` chủ yếu liên quan mã thoát của lệnh native và một số trường hợp cụ thể, **không phải kết quả chung của mọi cmdlet**. `$?` cho biết tình trạng thành công/thất bại của lệnh/pipeline gần nhất theo quy tắc PowerShell và có thể thay đổi khi lệnh tiếp theo chạy; không dùng nó như nơi lưu trạng thái lâu dài.

### 16.2. Encoding và dữ liệu nhị phân

PowerShell redirection có hành vi encoding khác nhau theo phiên bản, đặc biệt khi redirect stdout native. **PowerShell 7.4** đã cải thiện việc bảo toàn byte từ stdout native khi chuyển sang file, nhưng không nên suy rằng mọi redirection ở mọi phiên bản đều giữ dữ liệu nhị phân nguyên dạng.

Với ảnh, archive, dữ liệu có NUL hoặc payload binary, chọn API byte stream/file phù hợp và kiểm thử tính toàn vẹn (ví dụ checksum) trên runtime đích.

## 17. Phân tách dữ liệu và log để pipeline ổn định

Một function phát đối tượng PowerShell:

~~~powershell
function Get-SafeProcessSample {
    [CmdletBinding()]
    param()

    Write-Verbose 'Collecting sample process objects'

    Get-Process |
        Select-Object -First 3 Name, Id
}
~~~

Chuyển thành JSON:

~~~powershell
Get-SafeProcessSample -Verbose | ConvertTo-Json
~~~

Verbose có thể được hiển thị riêng, còn `ConvertTo-Json` nhận **chỉ các đối tượng Success**. Nếu function lạm dụng `Write-Output` cho thông tin “Processing...”, JSON có thể bị thêm dữ liệu sai schema.

Một hợp đồng đầu ra rõ ràng nên phân chia:

1. **Success:** đối tượng hoặc dữ liệu chính, schema ổn định.
2. **Error:** lỗi cần xử lý hoặc điều tra.
3. **Warning:** điều kiện đáng lưu ý nhưng chưa nhất thiết dừng.
4. **Verbose:** mô tả vận hành khi yêu cầu.
5. **Debug:** trạng thái gỡ lỗi chuyên sâu.
6. **Information:** sự kiện vận hành không làm bẩn data pipeline.
7. **Progress:** cập nhật giao diện tùy chọn.

## 18. Mẫu tách dữ liệu và log trong job tự động

Function demo chỉ dùng dữ liệu mô phỏng:

~~~powershell
function Invoke-ReportPreview {
    [CmdletBinding()]
    param()

    Write-Information 'Preview started' -InformationAction Continue
    Write-Verbose 'Using synthetic data'
    Write-Warning 'Not production data'

    [pscustomobject]@{
        Name  = 'sample'
        Count = 3
    }
}
~~~

Chuyển từng luồng ở một thư mục thử nghiệm:

~~~powershell
Invoke-ReportPreview -Verbose `
    1> report-data.txt `
    3> report-warnings.txt `
    4> report-verbose.txt `
    6> report-events.txt
~~~

Nếu cần JSON thay vì bảng text, hãy chuyển đối tượng Success qua serializer:

~~~powershell
Invoke-ReportPreview -Verbose 3> warnings.log 4> verbose.log 6> events.log |
    ConvertTo-Json |
    Set-Content -LiteralPath './report.json' -Encoding utf8
~~~

Ví dụ cuối **ghi file `report.json`** và có thể ghi đè nếu đã tồn tại. Chỉ thực hiện với đường dẫn đích được kiểm tra, hoặc dùng file tạm và chính sách thay thế an toàn cho dữ liệu thật.

### 18.1. Khi nào gộp mọi luồng?

~~~powershell
Invoke-ReportPreview -Verbose *> all.log
~~~

Phù hợp khi muốn một bản chẩn đoán nhanh, nhưng có thể làm mất tính phân biệt object và stream sau khi format thành văn bản. Nếu downstream cần machine-readable JSON/CSV, nên giữ dữ liệu Success tách khỏi thông tin chẩn đoán.

## 19. An toàn và bảo mật khi ghi log

Phân loại stream không tự bảo vệ bí mật:

- Không ghi password, token, API key hay connection string vào Verbose/Debug chỉ vì chúng thường bị ẩn.
- Người vận hành/CI có thể bật `-Verbose` hoặc Debug và lưu tất cả output vào artifact.
- File `error.log`, `verbose.log`, `information.log` cần có quyền truy cập và chính sách lưu giữ phù hợp.
- `*>` có thể thu **nhiều thông tin nhạy cảm hơn dự kiến**.
- Không dùng redirect thay cho `try/catch`, xử lý mã thoát hoặc validation.
- Khi xử lý pathname có khoảng trắng, wildcard và symlink, cần xác minh đích và dùng `-LiteralPath` với cmdlet thích hợp.
- Khi gọi native executable, đọc stdout/stderr/exit code theo hợp đồng ứng dụng, không đồng nhất stderr với ErrorRecord trong mọi phiên bản.

Mục tiêu của log là **đủ dữ liệu điều tra nhưng không tiết lộ nội dung ngoài nhu cầu cần biết**.

## 20. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| JSON chứa chuỗi “Processing...” | Log viết bằng `Write-Output` | Dùng Verbose/Information |
| `1>` không chặn warning trên màn hình | Warning là stream `3` | Dùng `3>` hoặc WarningAction |
| Redirect lỗi rồi tưởng job thành công | Redirect chỉ đổi đích output | Kiểm tra exception/exit code |
| `4>` trống | Verbose chưa được bật | Thêm `-Verbose` nếu phù hợp |
| Debug làm CI chờ xác nhận | `-Debug`/`Inquire` tương tác | Chọn chế độ không hỏi |
| `*>` không chứa progress bar | Progress không phải stream 1..6 | Ghi event tiến độ riêng |
| Information không hiển thị | Preference thường im lặng | Dùng `-InformationAction Continue` |
| Native ghi stderr nhưng exit code 0 | Stderr còn dùng cho diagnostic | Kiểm tra `$LASTEXITCODE` |
| `2>&1` làm bẩn pipeline | Error record được gộp vào Success | Chỉ merge nếu muốn |
| File log format khác giữa môi trường | Phiên bản/encoding khác nhau | Kiểm tra runtime đích |

Kiểm tra nhanh:

~~~powershell
$PSVersionTable.PSVersion
$ErrorActionPreference
$VerbosePreference
$DebugPreference
$InformationPreference

# Chỉ ghi một warning thử nghiệm.
Write-Warning 'Test warning' 3> warnings-test.log
~~~

Khi debug vấn đề thật, kiểm tra **process nào đang chạy**, phiên bản PowerShell, host, working directory, quyền và đối số. Tránh bật log toàn bộ phiên với dữ liệu nhạy cảm.


## 21. Bài tập thực hành

### Bài tập A — Đếm dữ liệu Success

~~~powershell
function Get-TwoNumbers {
    [CmdletBinding()]
    param()

    Write-Warning 'Sample only'
    10
    20
}

Get-TwoNumbers | Measure-Object
~~~

**Câu hỏi:** `Measure-Object` nhận bao nhiêu đối tượng Success?

**Đáp án:** hai số; Warning nằm ở stream `3`, không tự trở thành một giá trị dữ liệu trên pipeline.

### Bài tập B — Chuyển riêng Warning

Viết lệnh để giữ hai số trong Success nhưng ghi warning ra file:

~~~powershell
Get-TwoNumbers 3> warnings.log
~~~

### Bài tập C — Khi Verbose không hiện

Function có `Write-Verbose 'Working'` nhưng bình thường không có thông báo. Hãy bật Verbose cho một lời gọi và ghi nó vào file.

~~~powershell
Get-ConfigValue -Name 'APP_MODE' -Verbose 4> verbose.log
~~~

**Giải thích:** `Write-Verbose` thường được kiểm soát bằng preference; cần yêu cầu phát chẩn đoán rồi mới redirect.

### Bài tập D — Native stderr và exit code

Một executable in `Warning: using cache` ra stderr rồi thoát code `0`. Có nên coi là thất bại chỉ vì có stderr?

**Định hướng:** Không. Xem hợp đồng ứng dụng, exit code và kết quả nghiệp vụ. Không coi mọi native stderr là PowerShell terminating error.

### Bài tập E — Merge stream và số lượng kết quả

So sánh:

~~~powershell
Get-TwoNumbers | Measure-Object
Get-TwoNumbers 3>&1 | Measure-Object
~~~

**Định hướng:** trong lời gọi thứ hai, warning được gộp vào Success và có thể làm số lượng record downstream khác nhau. Nếu cần dữ liệu thuần, không merge diagnostic stream.

### Bài tập F — Progress và log

Bạn sử dụng `Write-Progress` để vẽ phần trăm, nhưng `*> run.log` không ghi đầy đủ từng thay đổi trên progress bar. Thiết kế thế nào?

**Định hướng:** dùng Progress cho UI; phát các mốc tiến độ có ý nghĩa qua Information hoặc structured logger để lưu và audit.

### Bài tập G — Catch lỗi một cmdlet

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
}
catch {
    Write-Error "Cannot load input: $($_.Exception.Message)"
}
~~~

**Câu hỏi:** Vì sao `-ErrorAction Stop` hữu ích? Nếu script buộc phải dừng sau `catch`, chỉ `Write-Error` đã đủ chưa?

**Định hướng:** Stop chuyển lỗi non-terminating phù hợp thành tình huống catch. `Write-Error` trong catch có thể tiếp tục là non-terminating; hãy dùng `throw` hoặc logic trạng thái rõ ràng nếu bắt buộc dừng.

### Bài tập H — Chọn stream cho từng thông tin

Chọn stream phù hợp trong các tình huống:

1. Trả danh sách bản ghi cho lệnh tiếp theo.
2. Báo không đọc được một file bắt buộc.
3. Cảnh báo đang dùng cache cũ.
4. Thông tin chi tiết khi chạy `-Verbose`.
5. Trạng thái nội bộ phục vụ debug.
6. Sự kiện bắt đầu/hoàn thành job.
7. Hiển thị phần trăm chạy của job.

**Đáp án định hướng:** Success, Error, Warning, Verbose, Debug, Information và Progress. Một sự cố ở bước 2 có thể cần `throw` nếu công việc không thể tiếp tục.

### Bài tập I — Thiết kế log không làm bẩn JSON

Một function vừa trả `[pscustomobject]` vừa gọi `Write-Output 'Loading...'`, sau đó đưa kết quả qua `ConvertTo-Json`. Hãy giải thích lỗi thiết kế và viết lại theo nguyên tắc **Success chỉ có dữ liệu**.

**Định hướng:** chuyển thông điệp “Loading...” sang Verbose hoặc Information, dùng `ConvertTo-Json` chỉ trên đối tượng nghiệp vụ.

## 22. Checklist trước khi xây PowerShell pipeline

- [ ] Dữ liệu chính có được phát trên **Success stream**, đúng schema?
- [ ] Lỗi nghiêm trọng có được xử lý bằng Error/`throw` thay vì chỉ in warning?
- [ ] Warning có đúng mức độ nghiêm trọng và không lẫn vào dữ liệu?
- [ ] Verbose/Debug có thể bật có kiểm soát và không lộ secret?
- [ ] Information phục vụ sự kiện vận hành, không làm nhiễu JSON/CSV?
- [ ] Progress được xem như **hiển thị riêng**, không mong `*>` lưu toàn bộ giao diện?
- [ ] Tôi đã chọn đúng `1>`, `2>`, `3>`, `4>`, `5>`, `6>` hay `*>`?
- [ ] Có lệnh `n>&1` nào vô tình trộn diagnostic record vào dữ liệu?
- [ ] Native executable đã được kiểm tra **stdout, stderr và `$LASTEXITCODE`**?
- [ ] File log có đường dẫn, quyền, encoding và chính sách ghi đè/nối thêm rõ?
- [ ] Redirect có được dùng để **ghi nhận** thay vì giả làm **xử lý lỗi**?
- [ ] Tôi đã thử trên đúng PowerShell version, OS và host đích?

**Kết luận:** PowerShell phân biệt sáu luồng đầu ra có thể chuyển hướng: **Success (1), Error (2), Warning (3), Verbose (4), Debug (5), Information (6)**. Cách phân chia này cho phép giữ **dữ liệu pipeline sạch** trong khi chuyển chẩn đoán đến nơi thích hợp. `Write-Progress` và một số thành phần hiển thị của host có cơ chế riêng; `*>` không đồng nghĩa thu toàn bộ giao diện. Khi tự động hóa, hãy phát đúng stream, kiểm tra mã thoát/lỗi thực, và bảo vệ file log cũng như dữ liệu truyền giữa các tiến trình.
