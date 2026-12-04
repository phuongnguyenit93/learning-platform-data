# Lỗi kết thúc và lỗi không kết thúc trong PowerShell

Trong PowerShell, **không phải mọi thông báo lỗi đều dừng lệnh hoặc script**. Một cmdlet có thể báo lỗi cho một mục nhưng vẫn tiếp tục xử lý các mục khác; loại đó thường được gọi là **lỗi không kết thúc** (*non-terminating error*). Ngược lại, có lỗi khiến luồng thực thi hiện tại dừng lại, chuyển quyền điều khiển tới `catch` hoặc ra ngoài phạm vi gọi; đó là **lỗi kết thúc** (*terminating error*).

Khác biệt này quyết định liệu script có dừng khi thiếu file cấu hình, có bỏ qua một bản ghi hỏng khi duyệt dữ liệu, hay có âm thầm tạo ra báo cáo thiếu nội dung hay không. Đặc biệt, việc thấy chữ đỏ trên terminal hoặc redirect lỗi vào file **không đủ** để kết luận chương trình đã dừng.

Bài học thuộc chương **Mã thoát và lỗi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong bối cảnh sử dụng shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và tự động hóa Bash/PowerShell, chúng ta sẽ xây dựng một hợp đồng xử lý lỗi có thể kiểm tra thay vì chỉ dựa vào thông điệp hiển thị.

**Mục tiêu học tập:**

- Phân biệt **non-terminating** và **terminating error** trong PowerShell, bao gồm tác động lên vòng lặp, pipeline và script.
- Biết chọn `Write-Error`, `throw`, `-ErrorAction Stop` và `$ErrorActionPreference` theo mục đích.
- Hiểu vì sao `try/catch` không tự bắt mọi thông báo lỗi.
- Trích thông tin từ `ErrorRecord` mà không làm mất lỗi gốc hoặc tiết lộ dữ liệu nhạy cảm.
- Dùng `finally` để dọn tài nguyên và thiết kế chiến lược tiếp tục, bỏ qua, dừng, retry.
- Phân biệt lỗi PowerShell với **stderr, `$?` và `$LASTEXITCODE`** của chương trình native.
- Viết script kiểm tra mã thoát, báo lỗi rõ ràng, không vô tình xuất kết quả thành công khi công việc không hoàn tất.

## 1. Vì sao PowerShell có hai cách báo lỗi?

Giả sử một công cụ cần đọc thông tin của 20 file. Nếu một file bị thiếu, công cụ có thể:

1. **Báo lỗi cho file ấy rồi tiếp tục** đọc 19 file còn lại. Cách này phù hợp với một số bài toán liệt kê hoặc tổng hợp chấp nhận kết quả từng phần.
2. **Dừng xử lý ngay** vì nếu thiếu một file thì kết quả toàn bộ báo cáo không còn đáng tin. Cách này phù hợp với tác vụ xuất báo cáo chính thức, kiểm tra cấu hình bắt buộc hoặc CI.

PowerShell hỗ trợ cả hai cách thông qua cơ chế lỗi:

~~~text
PowerShell command
       |
       +-- Non-terminating error
       |       |
       |       +-- Phát ErrorRecord vào Error stream (2)
       |       +-- Có thể tiếp tục xử lý mục/lệnh khác
       |       +-- try/catch không tự động bắt như exception dừng
       |
       +-- Terminating error
               |
               +-- Dừng phạm vi thực thi đang chịu lỗi
               +-- Tìm catch phù hợp trên call stack
               +-- Nếu không được xử lý: truyền lỗi ra ngoài
~~~

Đây là mô hình để học. Mức độ dừng cụ thể còn phụ thuộc cách cmdlet/function sinh lỗi, preference, pipeline và phạm vi gọi. **“Không kết thúc” không có nghĩa “không nghiêm trọng”**: một script có thể tạo dữ liệu sai dù lỗi chỉ được phát ở dạng non-terminating.

## 2. Error stream khác Success stream

PowerShell có nhiều luồng đầu ra, trong đó:

| Luồng | Số | Chức năng |
| --- | ---: | --- |
| **Success** | `1` | Dữ liệu và đối tượng cho pipeline |
| **Error** | `2` | Thông tin lỗi, thường là `ErrorRecord` |
| Warning | `3` | Cảnh báo |
| Verbose | `4` | Chẩn đoán chi tiết |
| Debug | `5` | Chẩn đoán sâu |
| Information | `6` | Thông tin vận hành |

Ví dụ:

~~~powershell
Write-Output 'DATA'
Write-Error 'SAMPLE ERROR'
Write-Output 'MORE DATA'
~~~

Trong cấu hình thông thường, `Write-Error` phát thông báo qua **Error stream**; hai chuỗi `DATA` và `MORE DATA` đi qua **Success stream**. Việc cùng xuất hiện trên terminal không có nghĩa các giá trị ấy thuộc cùng một pipeline dữ liệu.

Chuyển hướng:

~~~powershell
Get-Item -LiteralPath './missing-file.txt' 2> errors.log
~~~

`2>` chỉ đổi **nơi ghi Error stream**. Nó không biến lỗi thành thành công, không tự thay đổi tính terminating/non-terminating và không thay cho `try/catch`.

**Lưu ý:** Success stream có dữ liệu không đồng nghĩa toàn bộ công việc đã thành công; một cmdlet có thể phát vài đối tượng thành công rồi báo lỗi cho mục khác. Khi tạo báo cáo máy đọc được, cần có quy tắc kiểm tra trạng thái hoàn tất riêng.

## 3. Lỗi không kết thúc: Write-Error và cmdlet có thể tiếp tục

`Write-Error` thường phát **non-terminating error** nếu không có preference hoặc tham số hành động khiến nó dừng.

~~~powershell
Write-Output 'Before error'
Write-Error 'Example: one item failed'
Write-Output 'After error'
~~~

Thông thường, bạn sẽ thấy thông báo lỗi và vẫn nhận dòng `After error`. Nếu script vận hành dưới `$ErrorActionPreference = 'Stop'`, kết quả sẽ khác — sẽ bàn ở phần 7.

Một ví dụ xử lý nhiều mục:

~~~powershell
$paths = @(
    './input-a.txt'
    './missing.txt'
    './input-b.txt'
)

foreach ($path in $paths) {
    Get-Item -LiteralPath $path -ErrorAction Continue
    Write-Verbose "Checked: $path" -Verbose
}
~~~

Nếu một pathname không tồn tại, `Get-Item` thường phát lỗi non-terminating và vòng `foreach` tiếp tục tới các phần tử còn lại. Điều này có ích khi **cố ý chấp nhận kết quả từng phần**, nhưng là rủi ro nếu nghiệp vụ yêu cầu “tất cả file đều phải có”.

### 3.1. Không đánh đồng “tiếp tục” với “bỏ qua lỗi”

Một lỗi non-terminating vẫn là lỗi. Nó có thể:

- Làm tập dữ liệu bị thiếu một phần.
- Khiến kết quả tổng hợp hoặc số đếm sai.
- Phát ErrorRecord để người dùng và hệ thống logging điều tra.
- Ảnh hưởng tới trạng thái `$?` của lệnh tương ứng theo quy tắc PowerShell.
- Bị nâng thành terminating khi người gọi dùng `-ErrorAction Stop` hoặc preference phù hợp.

Do đó, nếu chọn tiếp tục, nên có **báo cáo số lượng thất bại**, chính sách bỏ qua minh bạch và tín hiệu rõ ràng về việc kết quả có đầy đủ hay không.

## 4. Lỗi kết thúc: throw và exception

`throw` dùng để sinh một **terminating error**:

~~~powershell
Write-Output 'Before throw'
throw 'Required configuration is missing'
Write-Output 'Unreachable in this scope'
~~~

Khi `throw` chạy, dòng tiếp theo trong cùng phạm vi thực thi thông thường **không được thực hiện**. PowerShell tìm `catch` phù hợp ở call stack; nếu không có, lỗi được truyền ra ngoài và có thể chấm dứt script/câu lệnh liên quan.

Trong một function:

~~~powershell
function Assert-RequiredFile {
    param([string] $Path)

    if ([string]::IsNullOrWhiteSpace($Path)) {
        throw 'Path must not be empty'
    }

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Required file not found: $Path"
    }

    $true
}
~~~

Function này **không tiếp tục trả kết quả `$true`** nếu điều kiện bắt buộc thất bại. `throw` phù hợp khi tác vụ không thể tạo kết quả hợp lệ hoặc không an toàn để tiếp tục.

### 4.1. throw không phải mã thoát của tiến trình native

`throw` sinh lỗi trong **PowerShell execution engine**. Nó không giống một native executable trả exit code `1` qua hệ điều hành. Trong một script chạy từ terminal, lỗi không được xử lý có thể ảnh hưởng tới exit status của host, nhưng cần thiết kế ranh giới process rõ ràng (phần 17) thay vì suy rằng mọi `throw` và mọi lệnh native thất bại hoạt động giống nhau.

### 4.2. Những lỗi vốn đã terminating

Không phải cứ thấy một terminating error là có `throw`: lỗi binding tham số bắt buộc, lỗi phân tích cú pháp trong một số ngữ cảnh, lỗi runtime nghiêm trọng hoặc một cmdlet gọi API kết thúc đều có thể khiến xử lý dừng.

`-ErrorAction` chủ yếu điều khiển những lỗi **non-terminating** do command phát; không nên giả định nó có thể biến mọi lỗi terminating thành lỗi có thể bỏ qua. Lỗi parse khiến script không chạy còn không phải trường hợp `try/catch` trong chính script có thể luôn bắt được.

## 5. try/catch không tự bắt mọi thông báo lỗi

Một nhầm lẫn phổ biến:

~~~powershell
try {
    Get-Item -LiteralPath './definitely-missing.txt'
    Write-Output 'Still inside try'
}
catch {
    Write-Output 'Caught'
}
~~~

Với lỗi không tìm thấy file do `Get-Item` phát theo hành vi thường gặp và `$ErrorActionPreference = 'Continue'`, nhánh `catch` **không tự chạy**. Lệnh sau `Get-Item` vẫn có thể chạy. Vì thế code phía trên không đủ để bảo đảm yêu cầu “thiếu file phải dừng”.

Sửa bằng `-ErrorAction Stop` trên command có hỗ trợ:

~~~powershell
try {
    Get-Item -LiteralPath './definitely-missing.txt' -ErrorAction Stop
    Write-Output 'Only runs after successful Get-Item'
}
catch {
    Write-Warning "Caught error: $($_.Exception.Message)"
}
~~~

Bây giờ một non-terminating error phù hợp từ `Get-Item` được nâng thành điều kiện dừng và `catch` sẽ xử lý. Trong ví dụ này `catch` chỉ ghi cảnh báo; nếu **công việc phải thất bại**, cần xử lý lại hoặc ném lỗi tiếp thay vì âm thầm kết thúc bình thường.

**Nguyên tắc:** `try/catch` xử lý các **terminating errors**; muốn một lỗi non-terminating đi vào `catch`, thường cần `-ErrorAction Stop` hoặc cơ chế command thích hợp.

## 6. -ErrorAction Stop: ép lỗi không kết thúc thành lỗi dừng

Phần lớn cmdlet và advanced function PowerShell hỗ trợ **common parameter `-ErrorAction`**. Giá trị `Stop` có thể nâng lỗi non-terminating thành terminating error để caller xử lý:

~~~powershell
try {
    $item = Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
    Write-Output $item
}
catch {
    Write-Error "Cannot read item: $($_.Exception.Message)"
}
~~~

Khi đó:

1. Cmdlet cố xử lý pathname.
2. Nếu phát một lỗi non-terminating, PowerShell áp dụng `Stop`.
3. Quyền điều khiển nhảy vào `catch` phù hợp.
4. Các câu lệnh sau `Get-Item` trong cùng khối `try` không chạy.
5. Sau `catch`, script có thể tiếp tục ngoài khối, trừ khi bạn chủ động `throw`, `return` hoặc kết thúc phù hợp.

### 6.1. Stop không phải cơ chế xử lý cho mọi command

~~~powershell
Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
~~~

`-ErrorAction` là common parameter do PowerShell binder hỗ trợ trên cmdlet và advanced function thích hợp. Với một **native executable** (`git.exe`, `python.exe`, `curl.exe`), không được mặc định rằng thêm `-ErrorAction Stop` sẽ kích hoạt cùng cơ chế; executable có thể coi nó là một option/dữ liệu của chính nó.

Ngoài ra, `-ErrorAction Stop` **không sửa lỗi** và không xác nhận đường dẫn hợp lệ — nó thay đổi **cách lỗi được chuyển thành control flow**. Bạn vẫn cần kiểm tra dữ liệu và quyết định báo lỗi ở ranh giới nghiệp vụ.

### 6.2. Có thể đặt Stop cho function do mình định nghĩa

~~~powershell
function Get-RequiredItem {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    Get-Item -LiteralPath $Path -ErrorAction Stop
}

try {
    Get-RequiredItem -Path './missing.txt'
}
catch {
    throw
}
~~~

Trong ví dụ, `Get-Item` bên trong đã được đặt `Stop` nên caller có thể bắt lỗi. Nếu function dự định **cung cấp cho người gọi quyền quyết định** qua `-ErrorAction`, cần thiết kế nhất quán cách phát lỗi ở bên trong — không tùy tiện ép Stop mọi nơi rồi làm mất ý nghĩa của hợp đồng function.

## 7. $ErrorActionPreference: cấu hình hành vi trong phạm vi

Biến `$ErrorActionPreference` đặt **hành vi mặc định** khi xử lý non-terminating error trong phạm vi chịu ảnh hưởng. Một số giá trị quan trọng:

| Giá trị | Ý nghĩa thực hành |
| --- | --- |
| `Continue` | Hiển thị/báo lỗi, thường cho phép xử lý tiếp |
| `Stop` | Nâng lỗi non-terminating phù hợp thành terminating error |
| `SilentlyContinue` | Không hiển thị lỗi theo cách thông thường nhưng vẫn tiếp tục; không có nghĩa lệnh thành công |
| `Ignore` | Bỏ qua lỗi theo cơ chế của preference, kể cả việc không thêm vào `$Error` ở những trường hợp áp dụng |
| `Inquire` | Hỏi người dùng cách xử lý; không hợp với CI không tương tác |

Một số giá trị khác phụ thuộc phiên bản/cơ chế thực thi. Không dùng `Inquire` trong job nền nếu không có người để trả lời.

Quan sát:

~~~powershell
$ErrorActionPreference
~~~

Thử đặt `Stop` trong **phạm vi riêng**:

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    try {
        Get-Item -LiteralPath './missing.txt'
        'This is skipped on error'
    }
    catch {
        "Caught: $($_.Exception.Message)"
    }
}
~~~

`& { ... }` gọi script block trong child scope, giúp tránh thay đổi preference còn tồn tại sau ví dụ trong scope của caller. Nếu muốn tránh ảnh hưởng đến lệnh khác trong cùng block, dùng `-ErrorAction Stop` **trên chính command cần kiểm tra** thường dễ hiểu hơn.

### 7.1. Precedence của -ErrorAction và preference

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    # Override cho một lệnh cụ thể:
    Get-Item -LiteralPath './missing.txt' -ErrorAction Continue
}
~~~

Ở cmdlet hỗ trợ, `-ErrorAction` trong lời gọi có thể override preference cho command đó. Trong production, việc ép `Continue` hoặc `SilentlyContinue` giữa một script “fail fast” phải có lý do và hợp đồng cụ thể về kết quả từng phần.

### 7.2. Vì sao không gán Stop toàn session theo thói quen?

Việc thay đổi preference quá rộng có thể khiến các cmdlet vốn được viết để báo lỗi từng bản ghi và tiếp tục trở thành tác vụ dừng hoàn toàn. Nó cũng tác động đến thư viện/function gọi lồng. Khi cần kiểm soát, hãy dùng `-ErrorAction Stop` theo từng lệnh hoặc thiết lập trong phạm vi function/job rồi khôi phục/thoát scope đúng cách.
## 8. Continue, SilentlyContinue và Ignore: đều không phải “sửa lỗi”

Một số script xử lý lỗi bằng cách ẩn mọi thông báo:

~~~powershell
Get-Item -LiteralPath './missing.txt' -ErrorAction SilentlyContinue
~~~

Điều này có thể hợp lý với một phép thử không bắt buộc, nhưng **không được kết luận file tồn tại, command đã chạy thành công hoặc kết quả đủ dữ liệu chỉ vì màn hình không có lỗi**.

So sánh:

~~~powershell
& {
    # Thông báo lỗi theo cách thông thường và có thể tiếp tục.
    Get-Item -LiteralPath './missing.txt' -ErrorAction Continue

    # Giảm hiển thị, nhưng vẫn là một thao tác không tìm được file.
    Get-Item -LiteralPath './missing.txt' -ErrorAction SilentlyContinue

    # Bỏ qua record lỗi theo chính sách của Ignore khi được hỗ trợ.
    Get-Item -LiteralPath './missing.txt' -ErrorAction Ignore
}
~~~

Chỉ dùng hành vi bỏ qua lỗi khi đã xác định việc thiếu mục **là trường hợp dự kiến**. Với nhiệm vụ “báo cáo đầy đủ” hoặc “cấu hình bắt buộc”, `Stop` và `try/catch` thường phù hợp hơn.

### 8.1. Thử điều kiện không tồn tại bằng API thích hợp

Nếu mục tiêu là kiểm tra sự tồn tại của một file tùy chọn, thay vì cố gọi `Get-Item` và giấu lỗi:

~~~powershell
$path = './optional-config.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Verbose 'Optional config exists' -Verbose
}
else {
    Write-Information 'Optional config is absent' -InformationAction Continue
}
~~~

Đây là một kiểm tra tại thời điểm gọi; nó không bảo đảm file sẽ còn tồn tại sau đó hoặc người dùng có quyền đọc nội dung. Nếu file bắt buộc, tiếp tục bằng thao tác đọc **có `-ErrorAction Stop`** để không nhầm “đã tồn tại lúc kiểm tra” với “đọc thành công”.

### 8.2. Không lấy redirection làm phương tiện bỏ qua lỗi

~~~powershell
Get-Item -LiteralPath './missing.txt' 2> errors.log
Get-Item -LiteralPath './missing.txt' 2> $null
~~~

Hai lệnh chỉ thay đổi **đích của Error stream**, không đồng nghĩa với `-ErrorAction Ignore` hoặc `-ErrorAction Stop`. Nếu muốn quyết định chạy tiếp hay thất bại, hãy diễn đạt quyết định đó bằng control flow, không chỉ điều khiển màn hình.

## 9. Viết function: phát lỗi có thể tiếp tục bằng Write-Error

Với advanced function, `[CmdletBinding()]` và `Write-Error` cho phép function phát một lỗi liên quan tới mục đang xử lý mà không tự dừng mọi việc.

~~~powershell
function Convert-SampleNumber {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string[]] $Text
    )

    foreach ($value in $Text) {
        $number = 0

        if ([int]::TryParse($value, [ref] $number)) {
            $number
        }
        else {
            Write-Error -Message "Invalid integer: $value" `
                -Category InvalidData `
                -ErrorId 'InvalidSampleInteger' `
                -TargetObject $value
        }
    }
}

Convert-SampleNumber -Text @('12', 'oops', '30')
~~~

Thông thường, Success stream nhận `12` và `30`, còn Error stream có một record báo `oops` không hợp lệ. Kiểu xử lý này phù hợp nếu hợp đồng của function là **chuyển đổi từng phần tử, trả các phần tử hợp lệ và báo lỗi phần tử không hợp lệ**.

### 9.1. Khi caller yêu cầu dừng ngay

~~~powershell
try {
    Convert-SampleNumber -Text @('12', 'oops', '30') -ErrorAction Stop
    'All inputs were valid'
}
catch {
    Write-Warning "Conversion interrupted: $($_.Exception.Message)"
}
~~~

Với `-ErrorAction Stop`, ErrorRecord do function phát có thể trở thành điều kiện dừng, nên các phần tử tiếp theo không được xử lý theo quy tắc thông thường. Cảnh báo của `catch` không tự khiến tiến trình trả mã thoát thất bại; caller phải quyết định có cần báo lỗi tiếp hay không.

### 9.2. Đừng viết text lỗi vào Success stream

~~~powershell
function Convert-Bad {
    'ERROR: invalid data'
    42
}
~~~

Function này phát **hai giá trị Success**, gây nhầm lẫn nếu downstream cần số. Lỗi phải đi qua Error stream bằng `Write-Error` hoặc được ném bằng `throw`, không phải chỉ gắn tiền tố “ERROR” vào một chuỗi Success.

### 9.3. Write-Error với ErrorRecord có cấu trúc

Ngoài thông điệp văn bản, `Write-Error` hỗ trợ tham số như `-Category`, `-ErrorId`, `-TargetObject` trong ngữ cảnh phù hợp. Chúng giúp bên gọi phân biệt nguyên nhân và đối tượng liên quan mà không phải dựa vào phép tìm kiếm một chuỗi lỗi tiếng Anh.

Không ghi thông tin nhạy cảm vào `-TargetObject` nếu record có thể được lưu trong `$Error` hoặc file log. Một ErrorRecord có thể chứa đường dẫn nội bộ, tên người dùng hoặc nội dung lỗi từ thư viện ngoài.

## 10. Dùng throw khi thiếu điều kiện tiên quyết

Một lỗi nên **terminating** khi tiếp tục có thể tạo ra output sai hoặc thay đổi dữ liệu không hợp lệ. Ví dụ kiểm tra một input bắt buộc:

~~~powershell
function Get-RequiredText {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Path
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Required input file is absent: $Path"
    }

    Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
}
~~~

Nếu file không tồn tại hoặc không đọc được, function không được phép “trả chuỗi rỗng như kết quả thành công”. `-ErrorAction Stop` áp dụng cho thao tác `Get-Content` để caller xử lý lỗi đọc quyền, I/O hoặc race condition; `Test-Path` riêng nó chưa đủ xác nhận quá trình đọc thành công.

**Chú ý:** ví dụ này trả văn bản và dùng `Get-Content -Raw`, phù hợp dữ liệu text. Với nội dung nhị phân hoặc yêu cầu giữ nguyên byte, dùng API đọc byte/file stream thay vì giả định text command bảo toàn mọi encoding.

### 10.1. throw một ngoại lệ cụ thể

~~~powershell
function Assert-NonEmptyName {
    param([string] $Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw [System.ArgumentException]::new(
            'Name must not be empty or whitespace'
        )
    }
}
~~~

Sử dụng exception type có ý nghĩa giúp caller nhận biết trường hợp lỗi theo **loại ngoại lệ** khi thích hợp. Nhưng nhiều lỗi cmdlet được PowerShell bọc trong record/exception khác, nhất là khi `-ErrorAction Stop` chuyển một lỗi non-terminating thành terminating; không viết logic xử lý chỉ dựa vào một class exception giả định mà chưa kiểm tra thực tế.

### 10.2. $PSCmdlet.ThrowTerminatingError dành cho advanced function

Trong advanced function, `$PSCmdlet.ThrowTerminatingError()` cho phép tạo terminating error với **ErrorRecord có cấu trúc**:

~~~powershell
function Assert-RequiredCount {
    [CmdletBinding()]
    param([int] $Count)

    if ($Count -lt 0) {
        $exception = [System.ArgumentOutOfRangeException]::new(
            'Count', $Count, 'Count must not be negative'
        )
        $record = [System.Management.Automation.ErrorRecord]::new(
            $exception,
            'NegativeCount',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Count
        )

        $PSCmdlet.ThrowTerminatingError($record)
    }

    $Count
}
~~~

Cách này hữu ích cho module/cmdlet cần `FullyQualifiedErrorId`, `ErrorCategory` và `TargetObject` rõ ràng. Đối với script nhỏ, `throw` đơn giản và dễ bảo trì hơn. Không dùng `ThrowTerminatingError` chỉ để làm “mọi lỗi đều đỏ hơn”: nó thay đổi hợp đồng dừng của function.

## 11. try/catch/finally: luồng điều khiển có cấu trúc

Mẫu cơ bản:

~~~powershell
try {
    $content = Get-Content -LiteralPath './input.txt' -Raw -ErrorAction Stop
    Write-Output $content
}
catch {
    Write-Warning "Read failed: $($_.Exception.Message)"
}
finally {
    Write-Verbose 'Read attempt finished' -Verbose
}
~~~

Ý nghĩa:

- `try` chạy phần công việc có thể thất bại.
- `catch` xử lý **terminating error** từ `try` hoặc từ các lời gọi bên trong.
- `finally` chạy khi rời khỏi cấu trúc try/catch theo quy tắc của PowerShell, dù thành công hay có terminating error được xử lý; có các trường hợp kết thúc đột ngột tiến trình/host không bảo đảm finally chạy.
- Chạy xong `catch` **không đồng nghĩa** toàn bộ script buộc dừng: các lệnh tiếp theo bên ngoài cấu trúc có thể tiếp tục.

### 11.1. finally dành cho dọn tài nguyên

Ví dụ không tạo hay xóa file:

~~~powershell
$stream = $null

try {
    $stream = [System.IO.File]::OpenRead('./input.bin')
    Write-Information 'Input stream opened' -InformationAction Continue
}
catch {
    Write-Error "Cannot open input: $($_.Exception.Message)"
    throw
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
~~~

`finally` giúp giải phóng handle khi bước xử lý ném lỗi. Trong ứng dụng thật, sử dụng API quản lý tài nguyên phù hợp, chẳng hạn `using` của .NET hoặc `try/finally` để tránh rò rỉ file handle.

### 11.2. Đừng để lỗi trong finally che lỗi gốc

Một lời gọi dọn dẹp cũng có thể thất bại. Nếu thao tác dọn dẹp ném lỗi mới ngay khi đang xử lý một lỗi khác, thông tin quan trọng ban đầu có thể khó quan sát hơn. Với workflow phức tạp, ghi nhận lỗi dọn dẹp riêng và xác định rõ lỗi nào quyết định trạng thái cuối cùng.

### 11.3. Finally không thay thế rollback

Giải phóng handle không đồng nghĩa phục hồi dữ liệu đã ghi dở. Nếu script có giao dịch, cập nhật nhiều file hoặc thay đổi cấu hình, cần chiến lược rollback/idempotency riêng. Không dựa vào `finally` để cho rằng trạng thái hệ thống tự trở về ban đầu.

## 12. Đọc ErrorRecord khi bắt lỗi

Trong `catch`, biến tự động `$_` đại diện cho lỗi hiện tại, thường là một **ErrorRecord**:

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt' -ErrorAction Stop
}
catch {
    $record = $_

    Write-Output "Exception type: $($record.Exception.GetType().FullName)"
    Write-Output "Message: $($record.Exception.Message)"
    Write-Output "Category: $($record.CategoryInfo.Category)"
    Write-Output "Error id: $($record.FullyQualifiedErrorId)"
}
~~~

Những trường thường hữu ích:

| Trường/thuộc tính | Tác dụng |
| --- | --- |
| `$_.Exception` | Ngoại lệ liên quan, thông điệp và kiểu |
| `$_.Exception.Message` | Mô tả ngắn lỗi |
| `$_.CategoryInfo` | Nhóm lỗi và thông tin ngữ cảnh |
| `$_.FullyQualifiedErrorId` | Định danh lỗi do command/framework gán |
| `$_.TargetObject` | Đối tượng liên quan, nếu có |
| `$_.InvocationInfo` | Thông tin vị trí/lệnh phát lỗi, nếu có |
| `$_.ScriptStackTrace` | Vết gọi script ở những trường hợp hỗ trợ |

Nhiều thông điệp lỗi có thể được **bản địa hóa** hoặc thay đổi qua phiên bản. Khi phân loại lỗi để điều khiển code, ưu tiên loại exception/ID/category hoặc trạng thái hợp đồng rõ ràng, không chỉ tìm chữ “not found” trong message.

**Bảo mật:** ErrorRecord có thể chứa đường dẫn, tham số, giá trị từ ứng dụng hoặc dữ liệu nhạy cảm. Không dump toàn bộ `$_` hoặc `$Error` vào log công khai nếu chưa kiểm tra nội dung.

## 13. Rethrow: giữ lỗi gốc khi không thể xử lý

Nếu `catch` chỉ có trách nhiệm ghi thêm ngữ cảnh rồi muốn caller cao hơn quyết định:

~~~powershell
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop
}
catch {
    Write-Warning 'Reading required input failed; passing error to caller'
    throw
}
~~~

`throw` **không kèm đối số** bên trong `catch` là cách rethrow lỗi đang được xử lý. Cách này thường bảo toàn ngữ cảnh lỗi gốc tốt hơn việc chỉ viết `throw $_.Exception.Message`, vốn tạo lỗi mới chỉ từ một chuỗi.

Nếu muốn bổ sung ngữ cảnh:

~~~powershell
try {
    Get-Content -LiteralPath './required.txt' -ErrorAction Stop
}
catch {
    $reason = $_.Exception.Message

    # Đây là lỗi mới có ngữ cảnh nghiệp vụ cụ thể.
    throw "Import cannot continue because required input failed: $reason"
}
~~~

Lúc này bạn đang **tạo lỗi mới**; loại/stack/ID có thể khác lỗi ban đầu. Chỉ làm khi đó là hợp đồng lỗi bạn mong muốn, hoặc dùng exception có inner exception nếu cần cả chuỗi nguyên nhân.

### 13.1. Typed catch

PowerShell hỗ trợ các nhánh `catch` theo kiểu exception:

~~~powershell
try {
    throw [System.ArgumentException]::new('Bad argument')
}
catch [System.ArgumentException] {
    'Handled an argument exception'
}
catch {
    'Handled another terminating error'
}
~~~

Đặt nhánh chuyên biệt trước nhánh tổng quát. Khi dùng cmdlet có `-ErrorAction Stop`, kiểu ngoại lệ quan sát có thể là wrapper của PowerShell chứ không trực tiếp là loại nền tảng; hãy kiểm tra `$_.Exception` thực tế trước khi dựa vào typed catch.

## 14. Lưu ErrorRecord nhưng đừng nhầm $Error với trạng thái lần chạy

PowerShell lưu lịch sử lỗi trong biến tự động `$Error` ở một số phạm vi/ngữ cảnh; phần tử mới nhất thường ở `$Error[0]`:

~~~powershell
$Error.Count

if ($Error.Count -gt 0) {
    $Error[0].Exception.Message
}
~~~

**Lưu ý:**

- `$Error` có thể chứa lỗi từ **các lệnh trước đó**, không chỉ command vừa chạy.
- `$Error[0]` mới nhất không tự chứng minh lệnh hiện tại thất bại; lệnh có thể thành công nhưng không tạo lỗi mới.
- Một số preference như `Ignore` ảnh hưởng việc record được lưu vào lịch sử.
- Không dùng `$Error.Clear()` trong một module chung chỉ để “bắt đầu sạch”, vì nó thay đổi lịch sử chẩn đoán của người dùng/script khác.

Dùng `-ErrorVariable` để thu lỗi của **một lời gọi** khi command hỗ trợ:

~~~powershell
$errorsForThisCall = @()

Get-Item -LiteralPath './missing.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable errorsForThisCall

"Errors recorded for call: $($errorsForThisCall.Count)"
~~~

Nếu cần cộng dồn vào biến hiện có theo cú pháp common parameter phù hợp, PowerShell hỗ trợ tiền tố `+`:

~~~powershell
$errorsForThisCall = @()

Get-Item -LiteralPath './missing-a.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable +errorsForThisCall

Get-Item -LiteralPath './missing-b.txt' `
    -ErrorAction SilentlyContinue `
    -ErrorVariable +errorsForThisCall
~~~

`-ErrorVariable` cho phép báo cáo lỗi theo từng bước mà không phải đọc toàn bộ `$Error`. Nhưng thu lỗi và ẩn hiển thị **không tự quyết định** kết quả thành công/thất bại: policy nghiệp vụ vẫn phải được thực thi rõ ràng.
## 15. Lỗi trong pipeline: dữ liệu từng phần chưa chắc là kết quả hoàn chỉnh

Đặc điểm của PowerShell là pipeline có thể truyền từng đối tượng qua nhiều bước. Một cmdlet duyệt directory có thể phát các file đọc được, sau đó gặp thư mục không có quyền:

~~~powershell
Get-ChildItem -LiteralPath './data' -File -Recurse |
    Select-Object FullName, Length
~~~

Nếu một nhánh gặp lỗi non-terminating, downstream có thể đã nhận **một số đối tượng**. Việc thấy danh sách kết quả không đủ xác nhận quá trình quét hoàn tất.

### 15.1. Chính sách bắt buộc phải quét đầy đủ

~~~powershell
try {
    $items = @(
        Get-ChildItem -LiteralPath './data' -File -Recurse `
            -ErrorAction Stop
    )

    Write-Output "Completed scan: $($items.Count) files"
}
catch {
    throw "Directory scan failed or is incomplete: $($_.Exception.Message)"
}
~~~

Đoạn này dùng `@(...)` để thu đối tượng vào mảng và chỉ báo số lượng khi command hoàn thành mà không có lỗi dừng. Nó phù hợp khi tập dữ liệu vừa phải; với thư mục chứa hàng triệu tệp, cần thiết kế xử lý theo luồng và chính sách commit/rollback phù hợp thay vì giữ tất cả kết quả trong RAM.

### 15.2. Chính sách chấp nhận kết quả từng phần

~~~powershell
$scanErrors = @()

$items = @(
    Get-ChildItem -LiteralPath './data' -File -Recurse `
        -ErrorAction Continue `
        -ErrorVariable scanErrors
)

[pscustomobject]@{
    ItemsFound     = $items.Count
    ErrorsReported = $scanErrors.Count
    Complete       = ($scanErrors.Count -eq 0)
}
~~~

Kết quả `Complete = $false` phản ánh rằng có lỗi trong quá trình quét. Bản báo cáo này **không giả định những file không thấy được thật sự không tồn tại**.

### 15.3. Streaming và output sớm

Nếu function phát kết quả ngay khi duyệt, caller có thể đã bắt đầu tiêu thụ dữ liệu **trước khi** một lỗi xảy ra ở bước sau. `throw` ở cuối **không thu hồi tự động** các hành động mà downstream đã thực hiện.

Với workflow cần “tất cả hoặc không có gì”, nên cân nhắc bước xác minh trước, nơi lưu tạm, transaction phù hợp hoặc giao thức đánh dấu “đã hoàn thành” trước khi commit. Đây là khác biệt quan trọng giữa **cơ chế báo lỗi** và **tính nguyên tử của nghiệp vụ**.

## 16. $? và $LASTEXITCODE: trạng thái khác ErrorRecord

PowerShell có hai biến tự động dễ bị nhầm:

| Biến | Ý nghĩa chủ yếu | Điều cần tránh |
| --- | --- | --- |
| `$?` | Trạng thái thành công/thất bại của lệnh hoặc pipeline gần nhất theo quy tắc PowerShell | Đọc quá muộn sau lệnh khác; suy rằng nó là mã số exit code |
| `$LASTEXITCODE` | Mã thoát của chương trình native gần nhất phù hợp, hoặc một số kiểu gọi script đặc biệt | Dùng như trạng thái phổ quát của mọi cmdlet; giá trị có thể cũ nếu chưa chạy native command mới |

Ví dụ với cmdlet:

~~~powershell
Get-Item -LiteralPath './not-found.txt' -ErrorAction SilentlyContinue
$cmdletSucceeded = $?

"Cmdlet succeeded? $cmdletSucceeded"
~~~

Hãy lưu `$?` **ngay sau lời gọi cần kiểm tra**. Dòng `"Cmdlet succeeded?... "` là một lệnh/biểu thức khác và có thể khiến `$?` thay đổi.

Với native executable:

~~~powershell
# Chỉ chạy nếu python có trong PATH.
& python -c 'import sys; sys.exit(7)'
$nativeExitCode = $LASTEXITCODE

"Native exit code: $nativeExitCode"
~~~

`$nativeExitCode` là một số, không phải ErrorRecord. Khi xây script gọi lệnh ngoài, kiểm tra mã thoát theo hợp đồng CLI; một số chương trình dùng nhiều giá trị khác 0 để biểu thị các tình huống như “không tìm thấy”, “lỗi truy cập”, “sai cấu hình”.

### 16.1. $LASTEXITCODE có thể vẫn mang giá trị cũ

~~~powershell
& python -c 'import sys; sys.exit(7)'
$codeAfterPython = $LASTEXITCODE

# Cmdlet PowerShell không nhất thiết gán lại LASTEXITCODE.
Get-Date

$codeAfterPython
$LASTEXITCODE
~~~

Nếu không có native process mới thay đổi biến, `$LASTEXITCODE` vẫn có thể là giá trị cũ. **Đừng kiểm tra một lệnh cmdlet bằng cách đọc `$LASTEXITCODE`**. Với cmdlet, dùng xử lý error stream/terminating error hoặc trạng thái phù hợp.

### 16.2. return và exit khác nhau

- `return` trong function/script thường điều khiển việc rời phạm vi và có thể trả một giá trị Success.
- `throw` phát một terminating error PowerShell.
- `exit 1` đặt mã kết thúc trong những ngữ cảnh script/host tương ứng; khi dùng trực tiếp trong phiên PowerShell tương tác, `exit` có thể kết thúc phiên.
- Một native executable có contract mã thoát riêng, không tự biến mọi exit code khác 0 thành ngoại lệ `catch` của PowerShell trên mọi phiên bản/cấu hình.

Đối với script dùng trong CI, cần chủ động xác định **lỗi nghiệp vụ nào khiến job exit nonzero**.

## 17. Chạy chương trình native: stderr không phải terminating error

Một lệnh native có thể:

1. Ghi thông tin chẩn đoán vào **stderr**.
2. Ghi dữ liệu vào **stdout**.
3. Kết thúc với một **exit code**.

Ba điều này có liên quan nhưng không đồng nghĩa. Ví dụ:

~~~powershell
# Chương trình ghi stderr nhưng vẫn kết thúc thành công (code 0).
& python -c 'import sys; print("warning", file=sys.stderr); sys.exit(0)'
$code = $LASTEXITCODE
"Exit code: $code"
~~~

Trên nhiều toolchain, stderr còn dùng để in tiến độ/cảnh báo. Không coi mọi dòng stderr là lỗi kết thúc, cũng không coi không có stderr là bằng chứng thành công.

### 17.1. Kiểm tra sự có mặt của executable

~~~powershell
$python = Get-Command python -CommandType Application `
    -ErrorAction SilentlyContinue

if ($null -eq $python) {
    throw 'Python executable is not available in PATH'
}

& $python.Source -c 'import sys; sys.exit(7)'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Python exited with code $exitCode"
}
~~~

Đoạn này minh họa trình tự: xác minh lệnh có thể gọi, thực thi, **lưu exit code ngay**, áp dụng chính sách dừng khi nonzero. Trong ứng dụng thật, việc tìm thấy executable còn chưa đủ bảo đảm nó có quyền chạy hoặc có đúng phiên bản/API mong đợi.

### 17.2. -ErrorAction Stop không tự thay thế việc kiểm tra exit code

Không nên viết:

~~~powershell
# KHÔNG DỰA VÀO ĐÂY để bắt mọi native exit code:
# & python -c 'import sys; sys.exit(7)' -ErrorAction Stop
~~~

Chương trình native có thể nhận `-ErrorAction` như **đối số của chính nó** chứ không phải common parameter PowerShell. Khi dùng ứng dụng native, ưu tiên kiểm tra `$LASTEXITCODE` theo hợp đồng.

Một số phiên bản PowerShell mới hỗ trợ biến cấu hình như `$PSNativeCommandUseErrorActionPreference` để tích hợp hành vi native nonzero exit với error handling. Tính năng và mặc định phụ thuộc phiên bản/chế độ; **đừng giả định mọi PowerShell đều tự ném terminating error khi native trả code khác 0**.

### 17.3. Redirection stdout/stderr không phải bắt exception

~~~powershell
& python -c 'import sys; print("OUT"); print("ERR", file=sys.stderr)' `
    1> native-output.log `
    2> native-errors.log
~~~

Hai file này ghi dữ liệu stdout/stderr theo lớp redirection, không định nghĩa lại **mã thoát** của chương trình. Cách PowerShell chuyển native stderr thành stream record và xử lý encoding đã thay đổi theo phiên bản (đặc biệt các bản 7.x). Khi phải bảo toàn byte nhị phân, dùng API/file phù hợp và thử nghiệm đúng runtime, không mặc định `>` luôn bảo toàn byte.

## 18. Đối chiếu Bash và PowerShell

Bash và PowerShell có cách kiểm tra lỗi khác nhau. Khi viết script đa nền tảng, đừng chuyển máy móc từ shell này sang shell kia.

| Chủ đề | Bash/POSIX shell | PowerShell |
| --- | --- | --- |
| Lệnh thông thường trả trạng thái | Exit status số, xem bằng `$?` | Success/failure qua `$?`; riêng native dùng `$LASTEXITCODE` |
| Báo thông điệp lỗi | Ghi vào stderr với `>&2` hoặc API của chương trình | Error stream (`2`), thường `ErrorRecord` |
| Bắt lỗi có cấu trúc | Dùng status/nhánh `if`, `case`, `trap` theo quy tắc shell | `try/catch/finally` cho terminating error |
| Tác động của mã khác 0 | Dùng `if ! cmd`, `set -e` có nhiều ngoại lệ | Native nonzero không phải terminating error đồng nhất trên mọi version |
| Bỏ qua lỗi | Có thể dùng điều kiện/logic status; giấu stderr không sửa exit status | `-ErrorAction`, `$ErrorActionPreference` cho command hỗ trợ |
| Pipeline nhiều bước | Status thường của lệnh cuối; Bash có `pipefail` | Pipeline object và Error stream; cần xét lỗi command/điều kiện hoàn tất |

Ví dụ Bash đơn giản:

~~~bash
if cp -- "$source" "$destination"; then
    printf 'Copy succeeded\n'
else
    status=$?
    printf 'Copy failed, exit code=%s\n' "$status" >&2
    exit "$status"
fi
~~~

Ví dụ PowerShell chỉ minh họa quyết định control flow khi một thao tác đọc có thể thất bại:

~~~powershell
try {
    $item = Get-Item -LiteralPath './input.txt' -ErrorAction Stop
    "Input item: $($item.FullName)"
}
catch {
    throw "Cannot use input file: $($_.Exception.Message)"
}
~~~

Không so sánh trực tiếp `set -e` của Bash với `$ErrorActionPreference = 'Stop'` như hai công tắc tương đương: chúng tác động lên những cơ chế khác nhau và có các ngoại lệ ngữ cảnh riêng.

## 19. Chiến lược xử lý lỗi theo hợp đồng nghiệp vụ

Trước khi chọn `Write-Error` hay `throw`, xác định lỗi đó có làm **kết quả toàn bộ không thể chấp nhận** hay không.

| Tình huống | Cách xử lý thường hợp lý | Lý do |
| --- | --- | --- |
| Một bản ghi tùy chọn bị hỏng khi import dữ liệu cho phép partial | `Write-Error`, thu record lỗi, báo số mục bị bỏ qua | Tiếp tục có chủ đích, minh bạch rằng dữ liệu không đầy đủ |
| File cấu hình bắt buộc không thể đọc | `throw` hoặc `-ErrorAction Stop` + rethrow | Không có cơ sở để tiếp tục |
| Thao tác ghi không thể hoàn tất | Terminating error và cleanup/rollback phù hợp | Tránh tuyên bố thành công với trạng thái không hợp lệ |
| Thông tin cache cũ nhưng vẫn dùng được | `Write-Warning` | Điều kiện cần lưu ý, không nhất thiết là lỗi |
| Tên file tùy chọn không tồn tại | Nhánh điều kiện `Test-Path` hoặc lỗi được xử lý có chủ đích | Không phát lỗi bất ngờ khi đây là nhánh dự kiến |
| Native command báo exit code 7 | Xử lý riêng mã số 7 theo contract tool | Không suy mọi nonzero có cùng mức nghiêm trọng |
| Một retry gặp lỗi tạm thời | Bắt lỗi phù hợp, giới hạn số lần thử và độ trễ | Tránh vòng lặp vô hạn hoặc lặp một thao tác không idempotent |

### 19.1. Đừng retry mọi terminating error

Lỗi cú pháp, thiếu quyền lâu dài hoặc tham số không hợp lệ thường không tự biến mất nếu thử lại. Chỉ retry khi biết lỗi là **tạm thời**, thao tác có tính **idempotent** hoặc đã có kiểm soát việc thực thi lại; với tác vụ ghi dữ liệu phải cân nhắc liệu lần thử đầu đã gây hiệu ứng một phần hay chưa.

Ví dụ nguyên tắc (không thực hiện network hay ghi dữ liệu):

~~~powershell
$maxAttempts = 3

for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    try {
        # Thay bằng một hành động idempotent, có -ErrorAction Stop.
        $value = Get-Date -ErrorAction Stop
        Write-Output $value
        break
    }
    catch {
        if ($attempt -eq $maxAttempts) {
            throw
        }

        Write-Warning "Retrying after attempt $attempt"
    }
}
~~~

`Get-Date` không có mục đích thất bại trong ví dụ này; cấu trúc vòng lặp dùng để giải thích chính sách, không phải khẳng định mọi lỗi đều cần retry.

### 19.2. Bỏ qua có ghi nhận khác với nuốt lỗi

~~~powershell
$skipped = 0
$processed = 0

foreach ($text in @('10', 'bad', '20')) {
    $number = 0

    if ([int]::TryParse($text, [ref] $number)) {
        $processed++
    }
    else {
        $skipped++
        Write-Warning "Skipping invalid integer: $text"
    }
}

[pscustomobject]@{
    Processed = $processed
    Skipped   = $skipped
    Complete  = ($skipped -eq 0)
}
~~~

Ví dụ này **chủ động phân loại một giá trị không hợp lệ** qua nhánh điều kiện, không cần sinh một exception cho tình huống dữ liệu hỏng dự kiến. Với hệ thống thực, nếu policy yêu cầu lỗi thay vì warning, phải dùng đúng luồng và trạng thái theo hợp đồng.
## 20. Bài mẫu: đọc file bắt buộc và báo lỗi rõ ở ranh giới script

Đoạn dưới đây minh họa một script PowerShell hoàn chỉnh có thể lưu riêng dưới tên `read-report.ps1` khi thực hành. **Không cần tạo file script trong bài học này**; nội dung chỉ là ví dụ. Nó chỉ đọc file đầu vào, kiểm tra điều kiện, phát **JSON trên Success** khi thành công và trả **exit code khác 0** khi lỗi.

~~~powershell
# read-report.ps1
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string] $Path
)

try {
    # Không bỏ qua lỗi file/permission/IO.
    $item = Get-Item -LiteralPath $Path -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw "Expected a file but got a directory: $Path"
    }

    $content = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop

    # Chỉ xuất dữ liệu nghiệp vụ trên Success stream.
    [pscustomobject]@{
        InputPath  = $item.FullName
        Characters = $content.Length
        Status     = 'ok'
    } | ConvertTo-Json -Compress

    # Dành cho script chạy trong process PowerShell riêng.
    exit 0
}
catch {
    $message = $_.Exception.Message

    # Tiếp tục sau khi ghi lỗi để bảo đảm script đặt exit code.
    Write-Error -Message "Report failed: $message" -ErrorAction Continue

    exit 1
}
~~~

**Điểm cần kiểm tra:**

1. `-LiteralPath` bảo toàn dấu `[ ]`, `*` hoặc `?` literal trong pathname.
2. `-ErrorAction Stop` đưa lỗi non-terminating của cmdlet thích hợp vào `catch`.
3. `throw` được dùng khi đối tượng là directory nhưng chương trình cần file.
4. Đầu ra thành công chỉ gồm dữ liệu JSON; không trộn dòng log tùy ý vào Success.
5. `catch` báo Error stream và dùng `exit 1` tại **ranh giới process/script**.
6. `Write-Error -ErrorAction Continue` tránh để preference `Stop` ngoài ý muốn chặn dòng `exit 1`. Bản sản phẩm có thể dùng cơ chế logging/stderr khác theo nhu cầu.
7. `$content.Length` là độ dài chuỗi theo quy tắc .NET, **không phải số byte file**.
8. Script không sửa file nguồn, nhưng vẫn có thể lộ full path và thông điệp lỗi vào log; cân nhắc chính sách bảo mật.

Nếu script được gọi bằng process riêng trong PowerShell 7:

~~~powershell
# Chạy khi file read-report.ps1 đã được tạo riêng trong thư mục thử.
& pwsh -NoProfile -File './read-report.ps1' -Path './input.txt'

$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Warning "Report process failed: $exitCode"
}
~~~

Khi dùng Windows PowerShell 5.1, executable thường là `powershell.exe` thay cho `pwsh`. Chỉ chạy nếu script và file đầu vào thực sự tồn tại, đồng thời kiểm tra quyền thực thi/chính sách môi trường. Trong **interactive session**, không copy lệnh `exit` từ script ra top-level vì nó có thể đóng phiên làm việc.

### 20.1. Nếu cần tiếp tục với dữ liệu từng phần

Không thay toàn bộ `-ErrorAction Stop` bằng `SilentlyContinue`. Thay vào đó, định nghĩa contract rõ ràng: file nào có thể bỏ qua, lỗi nào không thể bỏ qua, giới hạn số lỗi, cách ghi ErrorRecord và cờ `Complete` của báo cáo. Với workflow cần kết quả tất-cả-hoặc-không, xử lý tạm/commit để downstream không tiêu thụ một báo cáo chưa đủ.

## 21. Quy trình chẩn đoán một lỗi PowerShell

Khi thấy lỗi nhưng script vẫn chạy, hoặc có `try/catch` mà `catch` không chạy, hãy kiểm tra theo thứ tự:

1. **Lệnh phát lỗi là gì?** Cmdlet PowerShell, advanced function hay native executable?
2. **Lỗi có thực sự thuộc Error stream?** `Write-Warning`/`Write-Information` không phải `Write-Error`. Native stderr còn có ngữ nghĩa riêng.
3. **Lỗi là non-terminating hay terminating?** Nếu lệnh tiếp tục với mục khác, có thể là non-terminating; hãy xem hợp đồng command.
4. **Preference đang là gì?** `$ErrorActionPreference`, `-ErrorAction` có override không?
5. **Có cần Stop để bắt lỗi?** Đặt `-ErrorAction Stop` trên command được hỗ trợ, hoặc dùng `throw` khi điều kiện bắt buộc không đạt.
6. **`catch` có xử lý thật hay chỉ in rồi tiếp tục?** Nếu phải fail, dùng `throw`/exit code hoặc trả trạng thái rõ.
7. **Đã xem ErrorRecord chưa?** Kiểm tra `Exception`, `CategoryInfo`, `FullyQualifiedErrorId` và `InvocationInfo` khi cần.
8. **Có dữ liệu partial trên Success không?** Đừng coi output hiện có là danh sách đầy đủ nếu một bước duyệt thất bại.
9. **Nếu là native:** lưu `$LASTEXITCODE` ngay sau lệnh, phân biệt exit code với nội dung stderr.
10. **Có redirection giấu thông báo không?** `2>` hoặc `*>` có thể làm lỗi không xuất hiện trên terminal mà vẫn tồn tại.
11. **Có lộ bí mật khi debug không?** Tránh in toàn bộ `$Error`, dữ liệu đầu vào và token vào log công khai.
12. **Kiểm tra kết quả bằng lệnh chỉ đọc** trước khi đưa cùng logic vào thao tác xóa, ghi đè hay cập nhật dữ liệu.

### 21.1. Bảng xử lý sự cố nhanh

| Hiện tượng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `try/catch` không bắt lỗi file thiếu | Cmdlet phát non-terminating error | Dùng `-ErrorAction Stop` |
| Script có dòng lỗi nhưng vẫn tạo báo cáo “ok” | Caller bỏ qua Error stream và partial output | Thiết kế contract Complete, fail khi nguồn bắt buộc lỗi |
| Lỗi bị “biến mất” sau `2> $null` | Chỉ ẩn/redirect output, không xử lý lỗi | Xử lý state/exception, không dựa vào màn hình |
| `$Error[0]` nói về lỗi cũ | Đọc lịch sử lỗi toàn session | Thu lỗi theo `-ErrorVariable` hoặc `catch` |
| Lệnh native trả code 7 nhưng catch không chạy | Native nonzero không tự tạo terminating exception trong cấu hình hiện có | Kiểm tra `$LASTEXITCODE` |
| `$LASTEXITCODE` của cmdlet trông như 7 | Mã cũ từ native command trước | Không dùng LASTEXITCODE cho cmdlet |
| `Write-Error` trong catch không làm script fail | Error non-terminating và catch đã kết thúc | Rethrow hoặc đặt exit code tại boundary |
| CI chờ mãi không chạy tiếp | Preference `Inquire` hoặc tương tác | Dùng policy không tương tác |
| Nâng preference Stop làm workflow duyệt dừng sớm | Thay đổi hành vi non-terminating của command | Chọn phạm vi/command và partial policy |
| Lỗi parse không lọt vào catch cùng script | Script có thể chưa bắt đầu thực thi | Sửa cú pháp; dùng parser/test riêng |

## 22. Bài tập tự luyện

### Bài tập A — Dự đoán Write-Error

~~~powershell
Write-Output 'A'
Write-Error 'Example failure'
Write-Output 'B'
~~~

**Câu hỏi:** Trong cấu hình ErrorAction thông thường `Continue`, dòng `B` có chạy không?

**Định hướng:** Có thể chạy; `Write-Error` mặc định thường là non-terminating. Hai giá trị dữ liệu Success là `A` và `B`, còn lỗi thuộc Error stream.

### Bài tập B — Vì sao catch không chạy?

~~~powershell
try {
    Get-Item -LiteralPath './missing.txt'
}
catch {
    'Caught!'
}
~~~

**Đáp án:** `Get-Item` thường phát non-terminating error khi không có file. Thêm `-ErrorAction Stop` để lỗi phù hợp đi vào `catch`.

### Bài tập C — Bắt lỗi và không nuốt lỗi

Viết khối `try/catch` đọc file bắt buộc bằng `Get-Content -LiteralPath -ErrorAction Stop`, thêm một dòng log chẩn đoán trong `catch` nhưng vẫn trả lỗi lên caller.

**Đáp án tham khảo:**

~~~powershell
try {
    $text = Get-Content -LiteralPath './required.txt' -Raw -ErrorAction Stop
    $text
}
catch {
    Write-Warning 'Required input cannot be read'
    throw
}
~~~

### Bài tập D — Warning hay Error?

Một chương trình dùng cache cũ nhưng vẫn có thể trả dữ liệu hợp lệ; trường hợp khác là file cấu hình bắt buộc không tồn tại. Hãy chọn `Write-Warning`, `Write-Error` hoặc `throw` cho từng tình huống và giải thích tác động lên control flow.

**Định hướng:** Cache cũ thường là Warning; thiếu input bắt buộc thường cần terminating error.

### Bài tập E — Giữ lỗi gốc

Khác biệt giữa `throw` và `throw $_.Exception.Message` bên trong `catch` là gì?

**Định hướng:** `throw` không đối số rethrow lỗi hiện tại; ném message tạo một lỗi mới, có thể mất bớt type/stack/context gốc.

### Bài tập F — Native exit code

Một chương trình in `warning` lên stderr và trả mã `0`; chương trình khác không in gì nhưng trả mã `2`. Nên xác định thành công/thất bại dựa vào đâu?

**Định hướng:** contract exit code của chương trình, `$LASTEXITCODE` và kết quả nghiệp vụ; không dựa riêng vào stderr.

### Bài tập G — $Error lịch sử

Vì sao `$Error[0]` không phải cách chắc chắn để biết lệnh vừa chạy có lỗi hay không?

**Định hướng:** Đây là lịch sử lỗi có thể chứa record cũ; dùng `catch`, `-ErrorVariable` hoặc trạng thái của lời gọi theo hợp đồng.

### Bài tập H — Kết quả từng phần

Một script quét 100 directory, bỏ qua lỗi truy cập của 3 directory nhưng vẫn báo “quét thành công”. Vấn đề là gì?

**Định hướng:** dữ liệu không hoàn chỉnh. Báo chính xác số directory lỗi và trạng thái `Complete=$false`, hoặc fail toàn bộ nếu nghiệp vụ yêu cầu quét đầy đủ.

### Bài tập I — Preference scope

Tại sao không nên gán `$ErrorActionPreference = 'Stop'` vĩnh viễn trong shell tương tác chỉ để debug một lệnh?

**Định hướng:** ảnh hưởng cả các lệnh/function tiếp theo; dùng `-ErrorAction Stop` cục bộ hoặc phạm vi child scope.

### Bài tập J — Thiết kế job CI

Một script tạo báo cáo chỉ đọc. File đầu vào bắt buộc không tồn tại. Hãy viết hợp đồng hành vi gồm Success output, Error message và exit code khi chạy trong process PowerShell riêng.

**Đáp án định hướng:** không xuất báo cáo thành công giả; phát ErrorRecord/stderr phù hợp, trả exit code nonzero, và ghi đủ ngữ cảnh nhưng không lộ secret.

## 23. Checklist ghi nhớ

- [ ] Tôi đã phân biệt **non-terminating** và **terminating error** của command?
- [ ] Lỗi có thể tiếp tục có **hợp đồng partial result** và cơ chế thu lỗi rõ ràng?
- [ ] Điều kiện bắt buộc được thực thi bằng `throw` hoặc `-ErrorAction Stop`?
- [ ] `try/catch` có nhận lỗi terminating, không giả định bắt mọi thông báo?
- [ ] `catch` quyết định **xử lý được** hay **rethrow**, thay vì chỉ in rồi quên?
- [ ] `finally` dọn tài nguyên và không được giả làm rollback?
- [ ] Preference được giới hạn scope hoặc đặt trên từng command?
- [ ] Tôi đã xem loại/cấu trúc ErrorRecord thay vì chỉ phân tích message?
- [ ] `$Error` không bị dùng nhầm như trạng thái duy nhất của lần chạy hiện tại?
- [ ] `$?` được đọc ngay sau lệnh khi cần, không bị lệnh khác thay đổi?
- [ ] Với native executable, đã kiểm tra `$LASTEXITCODE` đúng hợp đồng CLI?
- [ ] Tôi không đánh đồng stderr, redirection, ErrorRecord và mã thoát?
- [ ] Pipeline không tuyên bố hoàn tất khi chỉ nhận được dữ liệu từng phần?
- [ ] Có cảnh báo nào sẽ gây tương tác/treo job CI không?
- [ ] Log lỗi có bảo vệ đường dẫn, token và các dữ liệu nhạy cảm?
- [ ] Đã kiểm tra trạng thái ở ranh giới script/process trước thao tác có tác động?

**Kết luận:** **Lỗi không kết thúc** báo một sự cố nhưng có thể để PowerShell tiếp tục; **lỗi kết thúc** làm control flow chuyển tới xử lý ngoại lệ hoặc truyền lỗi ra caller. `Write-Error` phù hợp khi chủ ý chấp nhận kết quả từng phần; `throw` và `-ErrorAction Stop` giúp dừng khi không thể đảm bảo kết quả. `try/catch/finally` quản lý lỗi và tài nguyên, còn `$LASTEXITCODE` phục vụ các executable native theo hợp đồng mã thoát. Một script đáng tin cậy phải **diễn đạt rõ khi nào tiếp tục, khi nào dừng, và thế nào mới là thành công**, không chỉ tìm cách làm thông báo lỗi biến mất khỏi terminal.
