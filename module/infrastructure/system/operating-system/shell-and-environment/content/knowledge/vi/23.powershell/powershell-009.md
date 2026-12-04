# Các luồng output, error, warning, verbose và information

## 1. Vì sao PowerShell có nhiều luồng thay vì một loại output?

Trong một lệnh shell, những gì xuất hiện trên màn hình không nhất thiết đều có cùng ý nghĩa. Một chương trình có thể trả **dữ liệu để bước sau xử lý**, đồng thời cần báo **lỗi**, **cảnh báo**, **thông tin vận hành** và **chi tiết chẩn đoán**. Nếu mọi nội dung bị trộn thành một chuỗi văn bản, script gọi rất khó phân biệt bản ghi kết quả với thông điệp phụ.

PowerShell giải quyết vấn đề đó bằng **các luồng đầu ra có mục đích khác nhau** (*output streams*). Dữ liệu thành công thông thường đi qua **Success stream số 1**, còn lỗi, cảnh báo, verbose, debug và information có các luồng riêng. Đây là trọng tâm của chương **PowerShell** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát để tự động hóa công việc **an toàn, có thể kiểm tra**, đồng thời phân biệt PowerShell với Bash.

### 1.1. Mục tiêu sau bài học

Người học có thể:

- Kể tên sáu luồng PowerShell, nhận biết số luồng và vai trò của từng luồng.
- Viết lệnh xuất **đối tượng kết quả** mà không làm nhiễu pipeline bằng log.
- Phân biệt `Write-Output`, `Write-Error`, `Write-Warning`, `Write-Verbose`, `Write-Debug`, `Write-Information` và `Write-Host`.
- Dùng **preference variables**, **CommonParameters** để chọn điều gì được hiển thị hoặc xử lý.
- Chuyển hướng `1>`, `2>`, `3>`, `4>`, `5>`, `6>`, `*>` và `2>&1` đúng mục đích.
- Giải thích vì sao `Write-Error` không đồng nghĩa `throw` và vì sao `try/catch` không tự bắt mọi non-terminating error.
- Hiểu điểm khác biệt khi gọi chương trình native trên Windows PowerShell 5.1 và PowerShell 7+, đặc biệt stdout/stderr và encoding.
- Thiết kế log, kiểm tra trạng thái và thử nghiệm mà không để thông báo phụ phá dữ liệu JSON/CSV hay làm mất lỗi.

### 1.2. Sơ đồ luồng ở mức khái niệm

```mermaid
flowchart LR
    C["Cmdlet / function / script"] --> S1["1 Success: object data"]
    C --> S2["2 Error: ErrorRecord"]
    C --> S3["3 Warning"]
    C --> S4["4 Verbose"]
    C --> S5["5 Debug"]
    C --> S6["6 Information"]
    S1 --> P["PowerShell pipeline"]
    S2 --> H["Hiển thị / redirect / error handling"]
    S3 --> H
    S4 --> H
    S5 --> H
    S6 --> H
    P --> R["Bước lọc, định dạng, export"]
```

Sơ đồ nhấn mạnh một điểm: **luồng Success là tuyến dữ liệu pipeline bình thường**. Các luồng còn lại thường là thông điệp/record riêng, không tự động trở thành đối tượng đầu vào của lệnh kế tiếp, trừ khi bạn **chủ động gộp hoặc chuyển hướng**.

## 2. Bảng tra cứu sáu luồng PowerShell

| Số | Tên luồng | Lệnh tạo điển hình | Dùng cho |
| --- | --- | --- | --- |
| **1** | **Success / Output** | `Write-Output`, biểu thức, `return` | Đối tượng kết quả cho pipeline |
| **2** | **Error** | `Write-Error`, lỗi của cmdlet | ErrorRecord phục vụ chẩn đoán và xử lý lỗi |
| **3** | **Warning** | `Write-Warning` | Tình huống đáng chú ý nhưng chưa chắc làm thao tác thất bại |
| **4** | **Verbose** | `Write-Verbose` | Thông tin bước thực thi chi tiết khi người dùng yêu cầu |
| **5** | **Debug** | `Write-Debug` | Thông tin gỡ lỗi, có thể kèm hành vi hỏi tương tác theo cấu hình |
| **6** | **Information** | `Write-Information`, nhiều cách dùng `Write-Host` hiện đại | Thông tin vận hành, thông điệp có thể gắn tag |

**Lưu ý phiên bản:** luồng **Information số 6** được giới thiệu trong **PowerShell 5.0**. PowerShell 7 vẫn có đủ sáu luồng, nhưng hành vi redirection của **chương trình native** và encoding có thay đổi giữa các phiên bản. Khi cần hỗ trợ Windows PowerShell 5.1 và PowerShell 7, hãy kiểm thử trên cả hai.

### 2.1. Sáu luồng này không phải sáu file descriptor Unix

Trong Bash hoặc chương trình Unix native, thường gặp **stdin fd 0**, **stdout fd 1** và **stderr fd 2**. Trong PowerShell, các luồng 1–6 mô tả **kênh logic của engine PowerShell**. Chúng không tương đương với việc một process Unix tự sở hữu file descriptor 3, 4, 5, 6 cho warning/verbose/debug/information.

Điều đó giải thích tại sao:

- Một **cmdlet** có thể phát `WarningRecord` riêng mà chương trình native không có cơ chế tương đương trực tiếp.
- Pipeline PowerShell **truyền đối tượng .NET** trên success stream, không nhất thiết là chuỗi byte stdout.
- Các toán tử chuyển hướng có vẻ giống shell Unix nhưng quy tắc chuyển đổi object, record và encoding phụ thuộc PowerShell.

### 2.2. Đừng dùng số luồng 0 cho stdin kiểu Unix

PowerShell có cách nhận input qua **pipeline**, tham số, đường dẫn, `Get-Content` và stdin của chương trình native. Bảng 1–6 là **bảng luồng đầu ra PowerShell**. Đừng suy rằng mọi lệnh PowerShell hỗ trợ toán tử `0<` giống POSIX sh hoặc PowerShell có một luồng riêng tên `Input số 0` cùng cú pháp redirection.

### 2.3. “Được hiển thị” không có nghĩa “đi qua pipeline”

Một `Write-Warning '...'` có thể hiện chữ trên màn hình nhưng lệnh sau dấu `|` không nhận một chuỗi warning như input thành công. Để hiểu điều này, cần phân biệt **host hiển thị thông báo** với **Success stream đưa dữ liệu cho lệnh kế tiếp**.

## 3. Success stream (1): dữ liệu dành cho pipeline

PowerShell là shell **hướng đối tượng**. Một cmdlet như `Get-Process` thường đưa **đối tượng tiến trình** vào Success stream; lệnh sau có thể lọc theo thuộc tính `ProcessName` hoặc `Id` mà không phải parse bảng văn bản.

```powershell
Get-Process |
    Select-Object -First 3 ProcessName, Id
```

Danh sách này phụ thuộc máy và quyền truy cập nên không có output cố định. Những đối tượng được chọn ở giữa pipeline vẫn là dữ liệu có cấu trúc; chỉ khi ra cuối pipeline, hệ thống định dạng hiển thị mới có thể tạo bảng nhìn thấy trên màn hình.

### 3.1. `Write-Output` phát đối tượng, không chỉ “in chữ”

```powershell
$record = [pscustomobject]@{
    Task = 'import'
    Processed = 12
    Succeeded = $true
}

Write-Output $record |
    Select-Object Task, Processed
```

Lệnh sau `|` nhận một **đối tượng PowerShell** có thuộc tính, không phải chuỗi chứa hình dạng bảng in ra màn hình.

### 3.2. Biểu thức trần trong function cũng phát kết quả

```powershell
function Get-Answer {
    42
}

$answer = Get-Answer
$answer
```

Giá trị `42` đi ra Success stream ngay cả khi không có `Write-Output`. Trong PowerShell, kết quả của **biểu thức hoặc câu lệnh không được thu giữ/triệt tiêu** trong function/script có thể thành output.

Điều này khác trực giác của người quen một số ngôn ngữ lập trình nơi `return` là cách duy nhất trả dữ liệu.

### 3.3. `return` không phải “in ra rồi chắc chắn thoát cả script”

Trong PowerShell, `return $value` gửi giá trị vào output và kết thúc **phạm vi thực thi hiện tại** (như function/scriptblock tương ứng), không phải luôn đóng cả process PowerShell. `Write-Output` thì phát dữ liệu rồi có thể tiếp tục các lệnh còn lại.

```powershell
function Get-Mode {
    return 'Safe'
}

Get-Mode
```

Muốn script có **mã thoát process** rõ ràng cho CI, phải thiết kế `exit <code>` tại entrypoint hoặc dùng cơ chế kết thúc thích hợp; **giá trị object ở Success stream không tự là mã thoát**.

### 3.4. Một giá trị phát ngoài ý muốn có thể phá pipeline

```powershell
function Get-Result {
    'Starting work...'
    [pscustomobject]@{ Result = 'OK' }
}

$result = Get-Result
$result.Count
```

Ở đây function có thể phát **hai đối tượng**: một string log và một object kết quả. Nếu caller kỳ vọng chỉ có một object, nó có thể xử lý sai.

**Cách tốt hơn:**

```powershell
function Get-Result {
    [CmdletBinding()]
    param()
    Write-Verbose 'Starting work...'
    [pscustomobject]@{ Result = 'OK' }
}

$result = Get-Result -Verbose
$result.Result
```

Đoạn `Write-Verbose` dành cho chẩn đoán, còn kết quả nghiệp vụ nằm ở **Success**. Khai báo **`[CmdletBinding()]`** giúp function nhận `-Verbose` theo CommonParameters, thay vì làm nhiễu dữ liệu pipeline.

### 3.5. Những lệnh tưởng “phụ” vẫn có thể phát output

Một phương thức .NET có giá trị trả về có thể vô tình làm output của function chứa cả dữ liệu phụ:

```powershell
function Get-Items {
    $list = [System.Collections.ArrayList]::new()
    $list.Add('alpha')       # Add() tra ve chi so 0
    $list.Add('beta')        # Add() tra ve chi so 1
    $list.ToArray()
}

Get-Items
```

Hàm có thể phát **0, 1, alpha, beta**, không chỉ hai chuỗi mong muốn. Lý do là `ArrayList.Add()` trả chỉ số, và PowerShell phát giá trị của biểu thức không được thu giữ qua Success stream.

Sửa bằng cách loại bỏ **chỉ output phụ**:

```powershell
function Get-Items {
    $list = [System.Collections.ArrayList]::new()
    [void]$list.Add('alpha')
    [void]$list.Add('beta')
    $list.ToArray()
}
```

Có thể dùng `$null = ...` hoặc `... | Out-Null` với kết quả cần bỏ, nhưng không tự triệt tiêu lỗi thật chỉ để màn hình “sạch”.

## 4. Error stream (2): lỗi thường là ErrorRecord

PowerShell dành **luồng 2** cho lỗi. Đối với cmdlet/function chuẩn, lỗi thường được biểu diễn dưới dạng **ErrorRecord**, chứa thông tin như exception, loại lỗi, vị trí và đối tượng liên quan.

```powershell
Write-Error 'Khong doc duoc tep dau vao'
```

Mặc định, `Write-Error` thường tạo **non-terminating error**: báo lỗi nhưng không bắt buộc dừng toàn bộ script. Đây là khác biệt quan trọng với `throw`.

### 4.1. Non-terminating không đồng nghĩa terminating

```powershell
Write-Error 'Buoc 1 gap loi'
Write-Output 'Buoc 2 van co the chay'
```

Với thiết lập thông dụng `$ErrorActionPreference = 'Continue'`, bạn có thể thấy cả lỗi lẫn output sau. Ngược lại:

```powershell
try {
    throw 'Thao tac bat buoc that bai'
    'This will not be produced'
}
catch {
    Write-Warning "Caught: $($_.Exception.Message)"
}
```

`throw` tạo **terminating error**, làm PowerShell rời nhánh thực thi và tìm handler `catch` thích hợp.

### 4.2. `try/catch` không tự bắt mọi non-terminating error

```powershell
try {
    Get-Content -LiteralPath './missing-input-file-xyz.txt'
    'After Get-Content'
}
catch {
    'Catch ran'
}
```

Nếu `Get-Content` chỉ tạo non-terminating error theo chính sách Continue, `catch` có thể **không chạy** và câu sau vẫn được thực thi. Khi đọc file là thao tác bắt buộc:

```powershell
try {
    $lines = Get-Content -LiteralPath './missing-input-file-xyz.txt' -ErrorAction Stop
    Write-Output $lines
}
catch {
    Write-Error "Khong doc duoc input: $($_.Exception.Message)"
    throw
}
```

- `-ErrorAction Stop` chuyển những non-terminating error thích hợp của cmdlet thành lỗi dừng để `catch` xử lý.

- `throw` sau chẩn đoán truyền lỗi lên caller, thay vì che lỗi bắt buộc rồi báo thành công.

- Cần tránh log cùng một lỗi quá nhiều lần nếu hệ thống đã có cơ chế ghi lại exception ở lớp gọi cao hơn.

### 4.3. `$Error` là lịch sử lỗi, không phải mã thoát

Biến tự động `$Error` lưu các error records gần đây theo chính sách PowerShell. Nhưng nó có thể chứa **lỗi của lệnh trước**, không phải chỉ tác vụ hiện tại. `$Error.Count > 0` không phải hợp đồng thành công/thất bại, và error records có thể chứa thông tin nhạy cảm.

### 4.4. `$?` và `$LASTEXITCODE` khác Error stream

`$?` phản ánh trạng thái thao tác gần nhất theo ngữ nghĩa PowerShell. `$LASTEXITCODE` thường liên quan **mã thoát của chương trình native** hoặc script được gọi theo cách tương ứng.

```powershell
Get-Item -LiteralPath './missing-input-file-xyz.txt' -ErrorAction SilentlyContinue
$lastCmdSucceeded = $?
"Last cmdlet succeeded: $lastCmdSucceeded"
```

Ẩn lỗi bằng `SilentlyContinue` không nhất thiết biến một thao tác thất bại thành thành công. Ngược lại, `$LASTEXITCODE` có thể giữ giá trị của một chương trình native **đã chạy trước đó**; không dùng nó như mã lỗi của `Write-Warning` hay mọi cmdlet PowerShell.

## 5. Warning stream (3): cảnh báo chưa chắc là thất bại

Luồng **Warning** dành cho tình huống cần người dùng chú ý nhưng tác vụ có thể tiếp tục **theo đúng hợp đồng**.

```powershell
Write-Warning 'Hai dong trong se duoc bo qua'

[pscustomobject]@{
    ValidRows   = 8
    IgnoredRows = 2
}
```

Object kết quả được đưa qua Success stream, còn cảnh báo qua **luồng 3**. Nếu việc bỏ qua hai dòng là chấp nhận được, đây có thể là cách truyền thông tin phù hợp. Nếu dữ liệu bắt buộc phải đầy đủ thì **phải xử lý lỗi**, không chỉ cảnh báo rồi trả `Success=$true`.

### 5.1. CommonParameter `-WarningAction`

```powershell
function Invoke-WarningDemo {
    [CmdletBinding()]
    param()

    Write-Warning 'Sample warning'
    Write-Output 'OK'
}

Invoke-WarningDemo -WarningAction SilentlyContinue
Invoke-WarningDemo -WarningAction Continue
```

Trong function advanced khai báo `[CmdletBinding()]`, `-WarningAction` là CommonParameter giúp chọn cách xử lý cảnh báo cho lời gọi. `SilentlyContinue` thường giấu warning ở hiển thị thông thường, **không** chuyển warning thành Success data.

Có thể dùng những hành động khác, như Stop hoặc Inquire, nếu hợp đồng script thực sự cần. Tuy nhiên, lựa chọn hỏi người dùng không phù hợp cho CI không có terminal; lựa chọn Stop cần được kiểm tra với exception handling.

### 5.2. Lưu riêng warning

```powershell
Invoke-WarningDemo 3> './warnings.log'
```

Warning được chuyển hướng tới file, còn output `OK` có thể vẫn đi qua Success. Toán tử `>` **có thể ghi đè** nội dung file đích: chỉ sử dụng đường dẫn file thử nghiệm hoặc đã được cho phép.

## 6. Verbose stream (4): chi tiết vận hành theo yêu cầu

Thông tin verbose dùng để giải thích chương trình đang làm gì: nhận bao nhiêu đầu vào, sắp kiểm tra thư mục nào, bước nào hoàn tất. Nó không nên là dữ liệu bắt buộc của pipeline và cũng không phải nơi duy nhất thông báo lỗi quan trọng.

```powershell
function Get-ReportSummary {
    [CmdletBinding()]
    param([Parameter(Mandatory)][int]$InputRows)

    Write-Verbose "Received $InputRows rows"
    $accepted = [math]::Max(0, $InputRows - 2)
    Write-Verbose "Accepted $accepted rows"

    [pscustomobject]@{
        Total    = $InputRows
        Accepted = $accepted
    }
}

Get-ReportSummary -InputRows 10
Get-ReportSummary -InputRows 10 -Verbose
```

Lời gọi đầu thường chỉ cho **đối tượng kết quả**. Lời gọi sau hiển thị thêm thông báo verbose, nhưng object của Success stream vẫn giữ cấu trúc.

### 6.1. Verbose có lợi cho định dạng máy đọc

```powershell
Get-ReportSummary -InputRows 10 |
    ConvertTo-Json -Compress
```

Khi log chỉ dùng `Write-Verbose` thay vì phát chuỗi `Write-Output 'Processing...'`, JSON nhận từ Success stream không bị trộn với log. Bật `-Verbose` khi cần chẩn đoán là một lựa chọn riêng, không làm thay cấu trúc đối tượng đầu ra.

### 6.2. Verbose không phải mặc định luôn hiển thị

Ở cấu hình thông thường, `Write-Verbose` có thể không hiển thị vì preference mặc định là **SilentlyContinue**. Với function/cmdlet hỗ trợ CommonParameters, dùng `-Verbose` để xem chi tiết hoặc đặt preference trong **phạm vi thử nghiệm** phù hợp.

Không gọi một thông tin **bắt buộc phải được xử lý** là verbose rồi giả định mọi caller đều nhận nó. Nó có thể bị bỏ qua theo chính sách mặc định.

## 7. Debug stream (5): hỗ trợ điều tra, không dùng thay log bình thường

Luồng Debug phục vụ điều tra sâu, ví dụ giá trị trung gian không nhạy cảm hoặc nhánh code nào được chọn.

```powershell
function Invoke-Calculation {
    [CmdletBinding()]
    param([int]$Count)

    Write-Debug "Input count: $Count"
    $result = $Count * 2
    Write-Output $result
}

Invoke-Calculation -Count 4
```

Trong phiên thông thường, Debug stream có thể **không hiển thị**. Trái với suy nghĩ “thêm `-Debug` là chỉ in thêm log”, một số thiết lập Debug có thể **tạm dừng và hỏi xác nhận** khi phát debug message. Vì vậy:

- Không tùy tiện bật `-Debug` trong job CI có thể không trả lời prompt.
- Nếu muốn xem nhiều thông tin nhưng không tương tác, cân nhắc **Verbose** hoặc chủ động chọn `$DebugPreference` phù hợp trong phạm vi riêng và khôi phục sau đó.
- Không ghi password, token, access key hoặc dữ liệu nhạy cảm vào Debug/Verbose dù bình thường chúng bị ẩn; người khác có thể bật chúng.

### 7.1. Một mẫu quan sát Debug không đổi cấu hình toàn phiên

```powershell
& {
    $DebugPreference = 'Continue'
    Write-Debug 'Diagnostic checkpoint'
    Write-Output 'DONE'
}
```

Scriptblock `& { ... }` tạo phạm vi thực thi phù hợp để hạn chế thay đổi preference cho **toàn phiên**. Với giá trị Continue, `Write-Debug` có thể hiển thị thông báo mà không yêu cầu confirm như chế độ Inquire.

### 7.2. Debug không bảo đảm là error

Một dòng `Write-Debug 'Something unexpected'` không có cùng ý nghĩa với `Write-Error` hoặc `throw`. Caller không nên phải parse câu văn debug để biết tác vụ thành công hay thất bại. Hãy truyền trạng thái qua luồng lỗi và hợp đồng rõ ràng.

## 8. Information stream (6): thông tin vận hành có thể gắn thẻ

Information là luồng số **6**, được thêm từ PowerShell 5.0 để hỗ trợ phát thông tin không phải dữ liệu chính, lỗi hay warning. `Write-Information` có thể nhận thông điệp hoặc đối tượng làm MessageData và cho phép gắn **Tags** nhằm phân loại.

```powershell
Write-Information -MessageData 'Started data import' -Tags 'Job','Import'
Write-Output ([pscustomobject]@{ Imported = 5 })
```

Ở cấu hình thông thường, `Write-Information` có thể **không hiện** thông báo vì preference mặc định là SilentlyContinue. Trong khi đó object `Imported` vẫn đi qua Success.

### 8.1. Hiển thị information có chủ đích

```powershell
Write-Information -MessageData 'Import checkpoint' -InformationAction Continue
```

`-InformationAction Continue` yêu cầu hiển thị thông tin của lời gọi ấy theo cơ chế PowerShell. Đây là cách chọn **một thông báo riêng**; không cần đặt `$InformationPreference` cho cả phiên nếu chỉ muốn quan sát một bước.

### 8.2. `-InformationVariable` để thu thông tin riêng

Với lệnh có hỗ trợ CommonParameters:

```powershell
$records = $null
Write-Information -MessageData 'Phase 1' -Tags 'Phase' -InformationVariable records

$records | ForEach-Object {
    $_.MessageData
}
```

`-InformationVariable` có thể thu các **InformationRecord** để caller xử lý. Mặc dù thông báo có thể bị ẩn khỏi host theo preference, cách bắt record qua biến giúp quan sát theo hợp đồng riêng.

### 8.3. Tags giúp phân loại, không tự gửi record đến hệ thống log

```powershell
Write-Information -MessageData 'Imported 15 rows' -Tags 'Import','Metrics'
```

Tags chỉ là metadata hữu ích cho bộ thu nhận thông tin hoặc cách xử lý sau đó; chúng **không tự đẩy log lên máy chủ**, không tự lưu vào file và không tạo bảo đảm lưu trữ lâu dài. Bạn vẫn phải thiết kế nơi ghi, định dạng và chính sách retention.

## 9. `Write-Host` và lý do không dùng nó làm output dữ liệu

`Write-Host` được thiết kế để **hiển thị thông điệp hướng tới người dùng/host**, ví dụ lời nhắc trực quan hoặc trạng thái thao tác. Từ Windows PowerShell 5.0, nó được tích hợp với cơ chế **Information stream** ở những điểm quan trọng, nên có thể chịu tác động của redirection luồng 6.

```powershell
Write-Host 'Ready for interactive user'
Write-Output ([pscustomobject]@{ Ready = $true })
```

**Khác biệt quan trọng:**

- `Write-Host` không phải API nên dùng để trả đối tượng dữ liệu cho pipeline.
- `Write-Output`/biểu thức trả object cho Success stream, thích hợp với `Where-Object`, `Export-Csv`, `ConvertTo-Json`.
- Thông điệp `Write-Host` có thể được host hiển thị ngay cả khi `$InformationPreference` mặc định là SilentlyContinue; không dựa vào preference ấy để bảo đảm ẩn mọi `Write-Host`.
- Muốn chặn hiển thị Write-Host ở các phiên hiện đại, có thể dùng cơ chế đặc biệt như `6> $null` hoặc action thích hợp được hỗ trợ, nhưng cần kiểm tra host/phiên bản.

### 9.1. Tình huống sai: log của người dùng bị dùng làm dữ liệu

```powershell
function Get-DataBad {
    Write-Output 'Loading...'
    [pscustomobject]@{ Name = 'A'; Count = 3 }
}

Get-DataBad | ConvertTo-Json
```

Kết quả JSON có thể chứa **cả string Loading... lẫn object**, khiến caller không nhận đúng schema dự kiến.

### 9.2. Tình huống tốt: tách luồng dữ liệu và thông báo

```powershell
function Get-Data {
    [CmdletBinding()]
    param()

    Write-Verbose 'Loading data'
    Write-Information 'Data source: local demo' -Tags 'Source'
    [pscustomobject]@{ Name = 'A'; Count = 3 }
}

Get-Data -Verbose | ConvertTo-Json
```

Phần JSON đến từ **Success stream**, còn thông điệp Verbose/Information vẫn ở luồng riêng (trừ khi caller chủ động gộp). Điều này đặc biệt quan trọng khi stdout được một chương trình khác đọc như giao thức dữ liệu.

## 10. Preference variables và CommonParameters: ai quyết định mức hiển thị?

PowerShell có **preference variables** để chọn hành vi mặc định khi một luồng thông điệp được phát ra. Nhiều cmdlet và advanced function còn hỗ trợ **CommonParameters** để ghi đè hành vi cho từng lời gọi.

| Luồng | Preference liên quan | CommonParameter thông dụng |
| --- | --- | --- |
| Error (2) | `$ErrorActionPreference` | `-ErrorAction`, `-ErrorVariable` |
| Warning (3) | `$WarningPreference` | `-WarningAction`, `-WarningVariable` |
| Verbose (4) | `$VerbosePreference` | `-Verbose` |
| Debug (5) | `$DebugPreference` | `-Debug` |
| Information (6) | `$InformationPreference` | `-InformationAction`, `-InformationVariable` |
| Success (1) | Không có preference “ẩn dữ liệu thành công” tương đương trực tiếp | Lọc pipeline, nhận vào biến hoặc chuyển hướng `1>` |

Các preference có giá trị như `Continue`, `SilentlyContinue`, `Stop`, `Inquire`, `Ignore` hoặc các lựa chọn khác **tùy loại preference, phiên bản và ngữ cảnh**. Không phải mọi giá trị đều hợp lệ hoặc có cùng hiệu ứng trên mọi luồng.

### 10.1. Khám phá preference hiện tại mà không sửa phiên

```powershell
[pscustomobject]@{
    Error       = $ErrorActionPreference
    Warning     = $WarningPreference
    Verbose     = $VerbosePreference
    Debug       = $DebugPreference
    Information = $InformationPreference
}
```

Đây chỉ là phép **đọc** các biến. Thông thường, Error và Warning có xu hướng hiển thị kiểu Continue, trong khi Verbose/Debug/Information có xu hướng ẩn theo SilentlyContinue. Tuy nhiên, file profile, module hoặc host có thể thiết lập lại giá trị; luôn xem cấu hình **đang chạy** trước khi kết luận.

### 10.2. Ưu tiên CommonParameter ở điểm gọi

```powershell
function Invoke-Check {
    [CmdletBinding()]
    param()

    Write-Verbose 'Checking prerequisites'
    Write-Warning 'Optional cache is missing'
    Write-Output 'CHECK_OK'
}

Invoke-Check -Verbose -WarningAction SilentlyContinue
```

Đoạn này chỉ yêu cầu verbose và ẩn warning **cho lời gọi đang thực hiện** theo ngữ nghĩa của advanced function. Nó dễ kiểm tra hơn việc sửa biến preference trên phạm vi toàn phiên rồi quên khôi phục.

Không giả định mọi chương trình ngoài như `git.exe` hoặc `python.exe` đều chấp nhận `-WarningAction`/`-Verbose` theo nghĩa PowerShell. CommonParameters thuộc hệ cmdlet/advanced function PowerShell; tùy chọn của chương trình native là hợp đồng riêng của chương trình đó.

### 10.3. Phạm vi biến preference trong scriptblock

```powershell
$outside = $VerbosePreference
& {
    $VerbosePreference = 'Continue'
    Write-Verbose 'Visible in this example scope'
}

"Outer preference unchanged: $($VerbosePreference -eq $outside)"
```

Toán tử gọi `&` thực thi scriptblock trong phạm vi phù hợp; mẫu này cho thấy cách tránh thay cấu hình verbose toàn phiên. Tuy nhiên, việc dùng `. { ... }` (*dot sourcing*) hoặc sửa biến ở scope khác có thể mang hiệu ứng khác. Với thư viện, nên giữ thay đổi **cục bộ và khôi phục có chủ đích**.

### 10.4. `SilentlyContinue`, `Ignore` và `Stop` không đồng nghĩa

- **SilentlyContinue** thường chặn hiển thị thông điệp của loại tương ứng nhưng vẫn có những tác động khác, ví dụ một non-terminating error có thể được ghi nhận tùy luồng/ngữ nghĩa.
- **Ignore** có thể bỏ hẳn thông điệp ở một số ngữ cảnh phù hợp và không nên coi là tương đương với `SilentlyContinue` cho việc thu biến lỗi.
- **Stop** có thể biến một thông điệp/lỗi không kết thúc thành tình huống **dừng** cần xử lý.
- **Inquire** có thể hỏi người dùng; tránh áp dụng trong job CI hoặc script không có terminal.

Một chương trình đã gọi `throw` tạo terminating error không thể được “cứu” chỉ bằng cách thay `$ErrorActionPreference` thành `SilentlyContinue`. Cần thiết kế `try/catch` hoặc cấu trúc kiểm soát lỗi tương ứng.

### 10.5. `$PSDefaultParameterValues` cũng có thể thay hành vi

PowerShell hỗ trợ cấu hình giá trị mặc định cho một số tham số qua `$PSDefaultParameterValues`. Trong các phiên có profile/plugin phức tạp, một function có thể nhận `-ErrorAction` hoặc `-Verbose` mặc định khác kỳ vọng của tác giả.

Do đó, nếu một lệnh hiển thị/ẩn thông tin khác khi chạy trên máy khác, hãy kiểm tra cả **preference**, CommonParameters được truyền, profile và các giá trị mặc định do môi trường thiết lập.

## 11. Chuyển hướng các luồng PowerShell đúng mục đích

PowerShell có cú pháp chuyển hướng dựa trên **số luồng**. Những toán tử thông dụng:

| Toán tử | Mục đích |
| --- | --- |
| `1> file` hoặc `> file` | Chuyển Success stream sang file |
| `1>> file` hoặc `>> file` | Nối tiếp Success stream vào file |
| `2> file` | Chuyển Error stream vào file |
| `3> file` | Chuyển Warning stream vào file |
| `4> file` | Chuyển Verbose stream vào file |
| `5> file` | Chuyển Debug stream vào file |
| `6> file` | Chuyển Information stream vào file |
| `*> file` | Chuyển tất cả các PowerShell output streams được hỗ trợ vào file |
| `*>> file` | Nối tiếp output của các luồng vào file |
| `2>&1` | Gộp Error stream vào Success stream |
| `3>&1`, `4>&1`, `5>&1`, `6>&1` | Chuyển luồng tương ứng vào Success stream |
| `2> $null` | Bỏ output của Error stream theo phạm vi redirection |

**Quy tắc nhớ:** `>` có thể ghi đè file đích; `>>` thường nối tiếp nội dung. Chỉ thử với **file log của chính bài tập**, không dùng đường dẫn tới tài liệu thật mà bạn không muốn thay thế.

### 11.1. Ví dụ phát đồng thời nhiều luồng

```powershell
function Invoke-StreamSample {
    [CmdletBinding()]
    param()

    Write-Output ([pscustomobject]@{
        Stage  = 'demo'
        Result = 1
    })
    Write-Error 'Sample recoverable error'
    Write-Warning 'Sample warning'
    Write-Verbose 'Sample verbose detail'
    Write-Debug 'Sample debug detail'
    Write-Information 'Sample information message' -Tags 'Demo'
}

Invoke-StreamSample -Verbose
```

Theo cấu hình thông thường, bạn thấy **Success object**, Error và Warning, cộng với Verbose do `-Verbose` được bật. Debug/Information có thể không hiển thị nếu preference tương ứng vẫn ẩn. Nhưng **không hiển thị không đồng nghĩa dữ liệu không tồn tại như record hoặc không thể chuyển hướng**.

### 11.2. Thu riêng Success và Error

```powershell
Invoke-StreamSample -Verbose 1> './success.log' 2> './errors.log'
```

Lời gọi trên gửi Success và Error vào **hai file khác nhau**. Warning/Verbose và các luồng khác vẫn được xử lý theo preference/redirection hiện hành.

Đặc biệt, nội dung từ Success stream ghi vào file sẽ trở thành **biểu diễn văn bản** theo cơ chế formatting/redirection PowerShell; file đó không phải tệp nhị phân chứa nguyên đối tượng .NET. Nếu cần giữ cấu trúc, dùng `Export-Clixml`, JSON/CSV có schema rõ hoặc định dạng dữ liệu phù hợp.

### 11.3. Chuyển riêng verbose và information

```powershell
Invoke-StreamSample -Verbose -InformationAction Continue 4> './verbose.log' 6> './information.log'
```

Output của Verbose đi tới file `verbose.log`; Information đi tới `information.log` khi lệnh thực sự phát luồng tương ứng. Những stream khác vẫn có thể xuất trên host.

Không phải mọi luồng được chuyển hướng đều có cùng **format record nguyên gốc** trong file. Khi dùng toán tử `>`, việc stringify/format là một bước cần tính tới.

### 11.4. `*>` hữu ích khi chẩn đoán, nhưng không phải log có cấu trúc

```powershell
Invoke-StreamSample -Verbose -InformationAction Continue *> './all-streams.log'
```

Điều này có thể gom thông điệp từ nhiều stream vào một file, rất hữu ích cho một lần điều tra. Tuy nhiên, một file text đã trộn stream **không còn cấu trúc phân loại rõ ràng**, có thể thiếu thông tin type hoặc thứ tự theo thời gian thực khi nhiều thành phần chạy đồng thời.

Đối với workflow sản xuất, thường nên giữ **dữ liệu chính riêng**, log/chẩn đoán riêng, và lưu dấu loại sự kiện khi cần truy vấn.

### 11.5. Bỏ một luồng bằng `$null` phải là quyết định có chủ đích

```powershell
# Chi vi du ve redirect, khong co thao tac file nguy hiem:
Write-Warning 'Noncritical note' 3> $null
```

Thông điệp warning có thể không hiện. Nhưng **ẩn warning không thay đổi ngữ nghĩa nghiệp vụ**. Tránh dùng `*> $null` cho một script quan trọng chỉ để output “sạch”, bởi bạn có thể mất cả lỗi cần chẩn đoán.

## 12. Gộp các luồng: `2>&1` không chỉ là “in chung màn hình”

Một toán tử như `2>&1` hướng **Error stream vào Success stream**. Sau thao tác ấy, một lệnh pipeline kế tiếp có thể nhận **cả dữ liệu thành công lẫn thông tin lỗi**. Đây vừa là tính năng mạnh vừa là nguồn phát sinh lỗi thiết kế nếu caller tưởng mọi phần tử đều có cùng schema.

### 12.1. Quan sát loại phần tử khi gộp

```powershell
$items = & {
    Write-Output ([pscustomobject]@{ Name = 'alpha' })
    Write-Error 'Sample failure'
} 2>&1

$items | ForEach-Object {
    $_.GetType().FullName
}
```

Trong luồng của cmdlet/function PowerShell, lỗi thường được biểu diễn dưới dạng **ErrorRecord** (hoặc đối tượng liên quan tùy bối cảnh/phiên bản), trong khi object `Name='alpha'` là một đối tượng kết quả khác. Sau khi merge, `$items` có thể chứa **nhiều loại phần tử**.

Không nên nối `2>&1` rồi đưa thẳng tất cả phần tử vào `Export-Csv` hoặc `ConvertTo-Json` với kỳ vọng schema của dữ liệu chính không thay đổi.

### 12.2. Chỉ chuyển hướng Error và vẫn giữ Success

```powershell
$results = & {
    Write-Output ([pscustomobject]@{ Name = 'alpha' })
    Write-Error 'Sample failure'
} 2> './errors-only.log'

$results | Select-Object Name
```

Khi chuyển lỗi tới file, `$results` không phải nhận ErrorRecord qua Success chỉ vì Error đã xảy ra. Nhưng việc lưu `$results` không chứng minh toàn bộ workflow thành công: cần xử lý **trạng thái lỗi của thao tác**, ví dụ `-ErrorAction Stop` ở bước bắt buộc.

### 12.3. Gộp Warning/Verbose/Information vào Success

Trong PowerShell có thể dùng cú pháp như:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARN'
    Write-Information 'INFO' -InformationAction Continue
} 3>&1 6>&1 |
    ForEach-Object { $_.GetType().Name }
```

Khi gộp, pipeline nhận dữ liệu từ các loại stream và chúng **có thể có kiểu record khác nhau**. Phân loại bằng type và metadata thay vì parse màu sắc của text hiển thị.

Nếu muốn tạo log thống nhất có cấu trúc, nên **chủ động chuyển record** sang mô hình sự kiện như `Level`, `Timestamp`, `Message`, `Tags`, thay vì trộn rồi phỏng đoán loại log từ chuỗi được format.

### 12.4. Thứ tự chuyển hướng và việc ghi đè

Các chuyển hướng PowerShell có quy tắc đánh giá trong lệnh; khi kết hợp nhiều toán tử, không nên sao chép vô điều kiện một mẹo đổi thứ tự `2>&1 >file` từ Bash rồi kết luận có cùng kết quả trong mọi phiên bản PowerShell.

Mẫu dễ đọc hơn khi mục đích là hai file riêng:

```powershell
Invoke-StreamSample 1> './data.log' 2> './error.log'
```

Và khi thực sự muốn gộp:

```powershell
Invoke-StreamSample 2>&1 > './merged-output.log'
```

Tuy nhiên, trước khi dùng mẫu kết hợp phức tạp trong script có tính tương thích cao, hãy **thử bằng một command phát cả Success và Error** trên chính phiên PowerShell đích, thay vì suy từ cách Bash đóng/mở file descriptor. Nếu chỉ cần tất cả luồng ở một tệp, `*> file` diễn đạt ý định trực tiếp hơn.

## 13. `Write-Progress` và hiển thị host không hoàn toàn giống sáu luồng

PowerShell còn có cơ chế thể hiện **tiến độ** thông qua `Write-Progress`, ví dụ:

```powershell
Write-Progress -Activity 'Demo import' -Status 'Working' -PercentComplete 50
Write-Progress -Activity 'Demo import' -Completed
```

Đây là cơ chế hiển thị tiến độ theo host/engine, không nên xem như một **Success object** hoặc một “luồng số 7” tương đương sáu luồng trong bảng. Một file được tạo bởi `*> file` không nhất thiết giữ lại trạng thái hiển thị tiến độ theo cách người dùng nhìn thấy.

### 13.1. Progress khác Verbose

**Progress** phù hợp khi cần phản ánh tiến độ thay đổi theo thời gian; **Verbose** phù hợp với thông tin có thể ghi lại, ví dụ “đã bắt đầu bước 2/5” hoặc “đã xử lý 120 bản ghi”. Một giao diện progress có thể cập nhật cùng một vùng hiển thị, không phải từng dòng log bền vững.

Đối với job không có host tương tác, cần kiểm tra `$ProgressPreference` và cơ chế logging riêng. Không phụ thuộc vào thanh progress để giải thích vì sao một batch thất bại nhiều giờ trước.

### 13.2. `Clear-Host`, prompt và thông báo host

Lệnh `Clear-Host` hoặc các thao tác UI của host không được mặc định coi là object data trong Success stream. Mọi thứ **nhìn thấy trên terminal** không nhất thiết có cùng nguồn hoặc có thể bắt lại bằng `>` theo cách giống nhau.

Một chức năng trả dữ liệu nên hạn chế điều khiển UI, vì nó có thể được gọi từ API, CI hoặc PowerShell host không hỗ trợ cùng thao tác.

## 14. Gọi chương trình native: stdout/stderr là dòng byte ở tầng OS

Khi gọi `git.exe`, `python.exe`, `cmd.exe` hoặc chương trình native khác từ PowerShell, chúng thường ghi ra **stdout/stderr của hệ điều hành**. PowerShell nhận và xử lý dữ liệu này để phù hợp với pipeline/redirection của nó; hành vi không hoàn toàn giống cmdlet phát ErrorRecord/WarningRecord.

### 14.1. Chương trình native không có Warning stream riêng của PowerShell

Một executable native in:

```text
warning: configuration is missing
```

ra **stderr** không có nghĩa nó đã phát `Write-Warning` tới **luồng 3** của PowerShell. Nó chỉ ghi chuỗi vào stderr theo hợp đồng của chương trình. PowerShell có thể hiển thị/chuyển hướng nó qua kênh tương ứng với native stderr.

Tương tự, một chương trình native in “ERROR” trên stdout **không tự biến chuỗi ấy** thành ErrorRecord/luồng 2.

### 14.2. Lời gọi native và mã thoát

```powershell
# Thay bang mot executable co that va da duoc xac minh:
# & 'C:\Tools\MyTool\mytool.exe' --version
# $exitCode = $LASTEXITCODE
# "Exit code: $exitCode"
```

`$LASTEXITCODE` thường là mã mà tiến trình native trả khi kết thúc. Theo thông lệ nhiều công cụ sử dụng **0** là thành công và **khác 0** là lỗi, nhưng chương trình có thể định nghĩa thêm trạng thái như “không tìm thấy kết quả” hoặc “thay đổi cần thực hiện”. Luôn tham khảo hợp đồng của **chính công cụ ấy**.

Không dùng `$Error.Count` thay mã thoát của native command, và không coi “stderr có một dòng” là luôn thất bại: một số công cụ ghi progress/diagnostic trên stderr nhưng vẫn trả 0.

### 14.3. Chuyển native stdout/stderr vào file

```powershell
# Chi minh hoa; chi chay khi duong dan executable co that:
# & 'C:\Tools\MyTool\mytool.exe' 1> './native-out.log' 2> './native-err.log'
# $nativeExitCode = $LASTEXITCODE
```

PowerShell hỗ trợ các toán tử này, nhưng **quy tắc biến đổi từ byte sang text và encoding có khác biệt theo phiên bản**. Nếu đang xử lý JSON, file nén, ảnh hoặc một giao thức nhị phân, cần kiểm tra rõ liệu dữ liệu được giữ nguyên byte hay đã qua pipeline chuỗi.

### 14.4. PowerShell 7.4 thay đổi quan trọng với redirect stdout native

Từ **PowerShell 7.4**, khi chuyển stdout của **chương trình native** trực tiếp sang file bằng redirection, PowerShell có hỗ trợ **bảo toàn byte stream** thay vì nhất thiết decode thành text rồi encode lại như các phiên bản trước ở trường hợp tương ứng.

Điều này rất quan trọng với nội dung nhị phân hoặc mã hóa không chuẩn. Tuy nhiên:

- Đừng suy mọi pipeline native qua cmdlet vẫn bảo toàn byte: đưa stdout vào `ForEach-Object`/`Out-String` thường đưa dữ liệu qua biểu diễn PowerShell.
- Đừng suy toàn bộ hành vi stderr, stream merge hoặc `*>` đều giống trường hợp native stdout trực tiếp.
- Windows PowerShell 5.1 và các phiên bản PowerShell 7 trước 7.4 có thể khác đáng kể.
- Khi tính toàn vẹn byte là yêu cầu bắt buộc, thử trên **phiên bản thực tế** hoặc dùng cơ chế I/O byte-safe rõ ràng.

### 14.5. Native stderr và `2>&1` có thể khác giữa các phiên bản

Ở các bản PowerShell, cách biến native stderr thành text/ErrorRecord và tương tác với `$ErrorActionPreference` đã thay đổi. Đặc biệt, từ PowerShell 7.2 có những thay đổi nhằm tránh coi native stderr được redirect như ErrorRecord kiểu cmdlet trong một số ngữ cảnh.

Vì vậy, đừng xây logic kiểu “chỉ cần `2>&1` rồi `-is [ErrorRecord]` sẽ nhận diện mọi stderr của native executable ở mọi phiên bản”. Với chương trình native, **mã thoát** và giao thức log của công cụ là tín hiệu đáng tin hơn để quyết định thành công theo hợp đồng.

## 15. Encoding khi ghi log: Windows PowerShell 5.1 không giống PowerShell 7

Đối với output của PowerShell cmdlet/object, chuyển hướng `> file` có hành vi định dạng và encoding tương tự cơ chế `Out-File` ở phiên bản tương ứng. Những mặc định đáng lưu ý:

| Trường hợp | Điều cần biết |
| --- | --- |
| Windows PowerShell 5.1 với `>`/`Out-File` | Mặc định thường ghi text dạng UTF-16LE |
| PowerShell 7+ với `>`/`Out-File` cho PowerShell objects | Mặc định thường dùng UTF-8 không BOM |
| PowerShell 7.4+ redirect trực tiếp stdout native | Có đường đi bảo toàn byte native theo ngữ nghĩa mới |
| `>>` hoặc ghi nối vào file có encoding khác | Có thể làm tệp khó đọc hoặc trộn encoding khi không có chính sách thống nhất |

Nếu một hệ thống ngoài cần UTF-8, hãy xác định phiên bản PowerShell và ghi dữ liệu bằng công cụ có **encoding tường minh**, thay vì phụ thuộc mặc định của một lệnh chuyển hướng. Ví dụ với output dạng text:

```powershell
Get-Date -Format o |
    Out-File -LiteralPath './time.log' -Encoding utf8
```

**Cảnh báo:** tên encoding `utf8` ở Windows PowerShell 5.1 thường tạo BOM, còn PowerShell 7 dùng UTF-8 không BOM theo mặc định tương ứng. Vì vậy cùng câu lệnh có thể tạo file byte khác nhau; nếu giao thức đích yêu cầu **UTF-8 không BOM**, phải chọn cách ghi đáp ứng yêu cầu trên đúng runtime.

Với JSON/CSV, lựa chọn cmdlet export tương ứng và `-Encoding` khi có hỗ trợ sẽ dễ kiểm soát định dạng hơn việc format đối tượng ra màn hình rồi ghi `>`.

## 16. Thu thông điệp bằng biến: giữ output chính riêng

Đôi khi caller cần **biết có warning/error nào xuất hiện** mà vẫn muốn xử lý Success objects bình thường. Nhiều CommonParameters hỗ trợ cách thu record bằng biến.

### 16.1. `-WarningVariable` và `-ErrorVariable`

```powershell
function Invoke-DataCheck {
    [CmdletBinding()]
    param([int]$Rows)

    if ($Rows -lt 0) {
        Write-Error 'Row count cannot be negative'
        return
    }
    if ($Rows -eq 0) {
        Write-Warning 'No rows were found'
    }
    [pscustomobject]@{ Rows = $Rows }
}

$warnings = $null
$errors = $null
$data = Invoke-DataCheck -Rows 0 -WarningVariable warnings -ErrorVariable errors

"Result count: $(@($data).Count)"
"Warnings: $(@($warnings).Count)"
"Errors: $(@($errors).Count)"
```

Nhờ `-WarningVariable` và `-ErrorVariable`, caller có thể thu các record tương ứng mà không cần nhúng thông điệp chẩn đoán vào object dữ liệu. Một biến được thu có thể là tập/chuỗi record tùy quy tắc PowerShell; **không nên giả định đó luôn là một string duy nhất**.

Với dữ liệu thực, không in nội dung error record chứa secret hoặc đường dẫn cá nhân vào file log chia sẻ mà chưa xử lý bảo mật.

### 16.2. `-OutVariable` khác redirection Success

- `-OutVariable` là CommonParameter giúp thu Success output vào một biến theo quy tắc của cmdlet/function, **không mặc định tắt việc truyền output xuống pipeline**.

- `$result = Command` thường là cách lấy Success output của một lời gọi vào biến; chú ý PowerShell có thể rút gọn thành một object nếu chỉ có một phần tử hoặc trả mảng khi nhiều phần tử.

- `1> file` chuyển Success output sang file, thường không cho caller bên ngoài nhận lại object ấy như trước.

Khi cần vừa dùng object nội bộ vừa lưu dữ liệu, có thể giữ biến kết quả rồi xuất ra JSON/CSV ở bước độc lập, thay vì dùng redirection làm chức năng lưu cấu trúc.

### 16.3. Một lời gọi có thể ghi nhiều luồng, nhưng caller phải có chính sách

Nếu function vừa trả một object báo cáo vừa tạo Warning, caller nên quyết định:

1. Cảnh báo chỉ ghi log hay đủ nghiêm trọng để làm task fail?
2. Có phải tất cả warning đều giống nhau không, hay cần mã/tag riêng?
3. Có cần xuất báo cáo dù có warning không?
4. Có cần chặn output khi Error đã xảy ra không?
5. Có lưu record lỗi riêng và giữ mã thoát cho CI đúng không?

Đây là **hợp đồng ứng dụng**, không phải một lựa chọn tự động do PowerShell quyết định chỉ từ màu chữ.

## 17. Logging có cấu trúc: đừng bắt người đọc parse màu sắc

Các stream hỗ trợ phân loại thông điệp, nhưng một hệ thống log dùng nhiều ngày thường cần **thời gian, mức độ, thao tác và mã sự kiện** rõ ràng. Khi cần schema ổn định, bạn có thể xây **object sự kiện** rồi ghi ra tệp bằng cơ chế có định dạng.

### 17.1. Một hàm tạo record log trong Success stream để export riêng

```powershell
function New-LogRecord {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateSet('Info', 'Warning', 'Error')]
        [string]$Level,

        [Parameter(Mandatory)]
        [string]$Message
    )

    [pscustomobject]@{
        TimestampUtc = [DateTime]::UtcNow.ToString('o')
        Level        = $Level
        Message      = $Message
    }
}

$events = @(
    New-LogRecord -Level Info -Message 'Job started'
    New-LogRecord -Level Warning -Message 'Optional cache missing'
    New-LogRecord -Level Info -Message 'Job completed'
)

$events | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath './events.json' -Encoding utf8
```

**Lưu ý:** ở ví dụ này, log records là **đối tượng dữ liệu trong một pipeline riêng dành cho logging**. Nó không có nghĩa hàm nghiệp vụ nên phát các log records lẫn với đối tượng kết quả của chính nó. Nếu cần dùng hai kênh, hãy **tách collector/đường ghi** rõ ràng.

Tệp `events.json` chỉ được tạo trong thư mục bạn đang làm việc; `Set-Content` có thể ghi đè file cũ. Chỉ chạy trong thư mục bài tập hoặc đường dẫn đã được cho phép.

### 17.2. Log trên Information stream và collector là hai bước khác nhau

```powershell
Write-Information -MessageData 'Checkpoint reached' -Tags 'Audit','Step2'
```

Việc gắn tag **không tự tạo file JSON hay gửi sự kiện vào hệ thống SIEM**. Nếu muốn thu metadata, cần chốt rõ cách lấy InformationRecord, cách biến đổi thành dữ liệu log, đường ghi, kiểm soát lỗi ghi và quyền truy cập.

Mỗi record log nên giữ đủ thông tin để đọc được **mà không phụ thuộc màu sắc do host tô**. Màu chữ Warning hay Error có thể khác trên các host, phiên bản và khi output bị redirect.

### 17.3. `Start-Transcript` dùng khi nào?

PowerShell có `Start-Transcript`/`Stop-Transcript` ở các host hỗ trợ để ghi lại một phần hoạt động phiên và output hiển thị. Đây là công cụ hữu ích khi điều tra thao tác tương tác, nhưng:

- Không phải bản lưu **chuẩn hóa** của mọi object trên mọi luồng.
- Không thay thế mã thoát, output JSON/CSV hay application logging.
- Không được bảo đảm ghi đủ hoạt động của executable native nhị phân, GUI hoặc thao tác không thuộc host.
- Có thể vô tình ghi dữ liệu nhạy cảm đã hiển thị trong phiên, cần quyền file và retention thích hợp.

Ví dụ cấu trúc, **chỉ thực hành trong nơi có quyền ghi**:

```powershell
# Start-Transcript -Path './demo-transcript.txt'
# try {
#     Write-Output 'A visible result'
#     Write-Warning 'A visible warning'
# }
# finally {
#     Stop-Transcript
# }
```

Không khởi động transcript trong profile dùng chung mà không có chính sách bảo mật/lưu trữ rõ ràng.

### 17.4. `Tee-Object` không thay thế cách thu mọi luồng

```powershell
1..3 | Tee-Object -FilePath './numbers.txt' | Measure-Object
```

`Tee-Object` cho phép nhìn/ghi lại **Success pipeline** đi qua nó, không tự động trở thành một công cụ thu trọn Error, Warning, Verbose, Information và tiến độ. Nếu cần lưu tất cả stream, phải chọn redirection hoặc cơ chế collector riêng.

Không gộp stream chỉ để `Tee-Object` có thể “thấy tất cả”, rồi quên rằng kết quả đầu ra lúc ấy chứa record có **nhiều loại khác nhau**.

## 18. Thiết kế script trả dữ liệu và mã lỗi cho CI

Một tác vụ tự động hóa có thể cần:

1. Success object để bước sau dùng hoặc xuất dữ liệu máy đọc.
2. Warning cho tình trạng không lý tưởng nhưng cho phép tiếp tục.
3. Verbose để hỗ trợ chẩn đoán khi được yêu cầu.
4. Error/terminating error khi thao tác bắt buộc thất bại.
5. Exit code rõ ràng khi process được CI gọi từ bên ngoài.

### 18.1. Advanced function có hợp đồng kết quả rõ

```powershell
function Test-InputRecord {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$InputText
    )

    Write-Verbose 'Validating input record'

    if ([string]::IsNullOrWhiteSpace($InputText)) {
        throw 'InputText must not be empty'
    }

    if ($InputText.Length -lt 3) {
        Write-Warning 'Input is shorter than recommended'
    }

    [pscustomobject]@{
        Normalized = $InputText.Trim().ToUpperInvariant()
        Length     = $InputText.Length
    }
}

Test-InputRecord -InputText 'demo' -Verbose
```

Function chỉ trả **một object hợp lệ qua Success** khi kiểm tra đạt. Nếu input không hợp lệ, `throw` tạo terminating error. Warning chỉ dành cho điều kiện đã được hợp đồng cho phép.

### 18.2. Entry point của script có trách nhiệm cuối cùng

Giả sử lưu function trên trong một script có phần entrypoint:

```powershell
try {
    $result = Test-InputRecord -InputText 'demo' -Verbose
    $result | ConvertTo-Json -Compress
    exit 0
}
catch {
    [Console]::Error.WriteLine("Fatal: $($_.Exception.Message)")
    exit 2
}
```

**Chỉ chạy `exit` ở entrypoint/script con** khi có chủ đích: nếu dán trực tiếp vào PowerShell đang dùng, `exit` có thể kết thúc phiên. Trong mã thật, nên quyết định stdout chỉ chứa JSON còn stderr chứa thông báo lỗi theo giao thức của caller; dùng `[Console]::Error` cũng là một lựa chọn I/O native/host, không phải hoàn toàn giống `Write-Error` tạo ErrorRecord cho pipeline PowerShell.

Khi caller là PowerShell khác, cơ chế gọi script có thể giữ thông tin ErrorRecord khác nhau tùy `& ./script.ps1`, `pwsh -File ...` hay gọi qua API. Do đó cần **kiểm thử đúng kiểu caller** mà CI thật sử dụng.

### 18.3. Chú ý `Write-Error` và `throw` khi muốn job fail

```powershell
# KHONG NEN neu buoc nay la bat buoc:
# Write-Error 'Cannot load source data'
# Write-Output '{ "ok": true }'
```

Nếu đã biết dữ liệu bắt buộc bị thiếu, tiếp tục in JSON thành công là sai thiết kế, dù Error stream đã có thông điệp. Dùng terminating error, hoặc bắt/kiểm tra trạng thái rõ ràng và kết thúc bằng mã lỗi theo hợp đồng.

### 18.4. Native command dùng mã thoát của chính nó

```powershell
# Vi du cau truc cho mot cong cu native da duoc cai:
# & 'C:\Tools\MyTool\mytool.exe' --check
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native check failed with code $nativeCode"
# }
```

Đừng chỉ kiểm tra có text đỏ trên màn hình hay không. Màu sắc/ghi stderr không phải giao thức mã lỗi đáng tin cho mọi executable.

## 19. Bảng chẩn đoán khi PowerShell “in sai chỗ”

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| JSON chứa chuỗi “Starting...” cùng kết quả | Function dùng `Write-Output` để log hoặc phát biểu thức phụ | Tách log sang Verbose/Information, giữ object kết quả riêng |
| Pipeline `Where-Object` nhận cả ErrorRecord | Đã dùng `2>&1` để gộp Error vào Success | Bỏ merge nếu cần dữ liệu thuần; phân loại record trước khi xử lý |
| `catch` không chạy dù có chữ đỏ | Cmdlet tạo **non-terminating error** | Dùng `-ErrorAction Stop` khi bước bắt buộc |
| `Write-Error` xuất hiện nhưng script vẫn chạy | `$ErrorActionPreference`/`-ErrorAction` cho phép Continue | Quy định dừng/tiếp tục rõ; dùng `throw` khi phải dừng |
| Lệnh `-Verbose` không hiển thị log | Function không khai báo advanced function hoặc log không dùng Verbose stream | Kiểm tra `[CmdletBinding()]`, scope/preference, `Write-Verbose` |
| `Write-Information` không hiện | InformationPreference thường là SilentlyContinue | Thử `-InformationAction Continue` ở lời gọi |
| `Write-Host` vẫn hiện dù InformationPreference ẩn | Write-Host có semantics hiển thị host đặc biệt | Xác định nhu cầu: host UI hay information record; kiểm thử `6> $null` |
| `-Debug` khiến CI bị treo | Debug action có thể hỏi người dùng | Tránh Inquire trong CI; chọn Verbose hoặc Continue có kiểm soát |
| `*> file` không chứa thanh progress | `Write-Progress` là cơ chế riêng của host | Ghi progress checkpoints trong log có cấu trúc |
| `Tee-Object` bỏ qua cảnh báo/lỗi trong file | Nó làm việc với pipeline Success mặc định | Thu luồng riêng hoặc dùng redirection/collector phù hợp |
| File từ `>` có encoding không tương thích | Mặc định encoding khác giữa Windows PowerShell 5.1 và PS7 | Xác định version và dùng encoding tường minh |
| File native nhị phân bị thay byte | Output đã đi qua giải mã/encode text | Kiểm tra PS 7.4 native direct redirection hoặc API byte-safe |
| Chương trình native ghi stderr nhưng trả 0 | Công cụ dùng stderr cho diagnostic/progress | Kiểm tra `$LASTEXITCODE` và hợp đồng công cụ |
| `$LASTEXITCODE` có giá trị lỗi cũ | Lệnh gần nhất là cmdlet, không phải native process | Không dùng mã cũ để đánh giá cmdlet |
| Lỗi mới không thấy trong `$Error` như mong đợi | Preference/Ignore, scope hoặc cách xử lý phiên bản | Bắt lỗi tại điểm phát sinh, không dựa một mảng toàn cục |
| `$?` đổi sau khi ghi log | Đã chạy một lệnh khác trước khi lưu trạng thái | Lưu `$?` hoặc `$LASTEXITCODE` ngay ở mốc cần kiểm tra |
| File log bị mất nội dung cũ | Dùng `>` thay cho `>>` | Chọn append rõ ràng và có chiến lược rotate log |
| Output khác khi gọi từ PowerShell 5.1 so với PS7 | Khác native stderr, encoding hoặc host | Kiểm tra `$PSVersionTable` và chạy bài test mục tiêu |
| Profile thay preference khiến lệnh im lặng | Profile/module thay biến hoặc default parameters | Quan sát preference và `$PSDefaultParameterValues` trong đúng phiên |
| Một job không trả mã lỗi dù đã in warning | Warning không tự làm task thất bại | Định nghĩa contract exit status và điều kiện lỗi bắt buộc |

### 19.1. Một trình tự điều tra nhỏ, không ghi file

```powershell
$PSVersionTable.PSVersion

[pscustomobject]@{
    Error       = $ErrorActionPreference
    Warning     = $WarningPreference
    Verbose     = $VerbosePreference
    Debug       = $DebugPreference
    Information = $InformationPreference
}

Get-Command Write-Output, Write-Error, Write-Warning,
    Write-Verbose, Write-Debug, Write-Information, Write-Host
```

Đoạn trên chỉ **quan sát** thông tin phiên. Nếu một lệnh được import/ghi đè từ module không đáng tin, cần kiểm tra nguồn lệnh/command type theo chính sách hệ thống. Không tự source profile lạ hoặc đổi environment để tái hiện lỗi nếu chưa biết tác động.

### 19.2. Ba câu hỏi trước khi thêm redirect

1. **Đang muốn đưa gì đi đâu?** Object nghiệp vụ, ErrorRecord, warning, thông tin vận hành hay byte stdout của một executable?
2. **Có cần dữ liệu có cấu trúc hay chỉ cần text để đọc?** `> file` có thể làm mất kiểu dữ liệu; dùng export serializer phù hợp nếu cần schema.
3. **Ai quyết định thành công?** Error/terminating exception của PowerShell, `$LASTEXITCODE` native, hay một quy tắc nghiệp vụ khác?

Khi không trả lời được các câu này, thêm `*> file` hoặc `2>&1` có thể chỉ che triệu chứng bằng một file text khó phân tích.

## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — Sáu luồng dùng cho mục đích nào?

**Câu hỏi:** hãy ghép sáu số luồng 1–6 với Success, Error, Warning, Verbose, Debug, Information.

**Đáp án:** **1 Success**, **2 Error**, **3 Warning**, **4 Verbose**, **5 Debug**, **6 Information**. Đây là **luồng logic của PowerShell**, không phải sáu file descriptor của ứng dụng native Unix.

### Bài tập B — Vì sao log qua `Write-Output` làm hỏng pipeline?

```powershell
function Get-CountBad {
    Write-Output 'Loading'
    [pscustomobject]@{ Count = 3 }
}

Get-CountBad | ConvertTo-Json
```

**Đáp án:** `Loading` là một string được đưa vào Success stream cùng object kết quả. Bộ chuyển đổi JSON có thể nhận **hai đối tượng khác kiểu**, không phải object Count duy nhất. Dùng `Write-Verbose` hoặc `Write-Information` cho log, để Success chỉ mang dữ liệu có schema dự kiến.

### Bài tập C — Phân biệt `Write-Error` với `throw`

```powershell
Write-Error 'Something failed'
'Next step'
```

**Câu hỏi:** vì sao có thể vẫn thấy `Next step`?

**Đáp án:** `Write-Error` thường tạo **non-terminating error** khi preference cho phép Continue. `throw` là terminating error. Khi lỗi bắt buộc phải chặn việc đi tiếp, cần `throw` hoặc cmdlet với `-ErrorAction Stop` và handler phù hợp.

### Bài tập D — `try/catch` không bắt lỗi gì?

Một cmdlet tạo non-terminating error bên trong `try` nhưng `catch` không chạy. Đó có nhất thiết là PowerShell bị lỗi không?

**Đáp án:** không. `catch` phản ứng với **terminating error**. Với cmdlet hỗ trợ, `-ErrorAction Stop` có thể yêu cầu lỗi không kết thúc trở thành lỗi dừng để catch. Không nên làm mọi lời gọi `-ErrorAction Stop` mà không cân nhắc chức năng có cần tiếp tục khi lỗi một phần hay không.

### Bài tập E — Cảnh báo có tự đổi exit code thành 1?

```powershell
Write-Warning 'No optional cache'
Write-Output 'OK'
```

**Đáp án:** không có quy tắc chung rằng mọi Warning sẽ tự làm process trả mã 1. Warning là luồng thông điệp riêng; caller phải định nghĩa **điều kiện thất bại** theo hợp đồng nghiệp vụ và cách kết thúc script.

### Bài tập F — Tại sao `Write-Verbose` không thấy?

```powershell
function Invoke-Demo {
    [CmdletBinding()]
    param()
    Write-Verbose 'Detail'
    'DATA'
}

Invoke-Demo
```

**Đáp án:** preference thông thường ẩn Verbose. Gọi `Invoke-Demo -Verbose` để yêu cầu chi tiết cho lời gọi. Dữ liệu `DATA` vẫn nằm ở Success.

### Bài tập G — Debug có thể chờ người dùng không?

**Câu hỏi:** có nên tự thêm `-Debug` cho mọi lệnh trong CI nhằm thấy log đầy đủ?

**Đáp án:** không. Một số Debug action có thể **hỏi xác nhận** hoặc chặn khi không có người nhập. Nên dùng `-Verbose` hoặc logging không tương tác có chủ đích, và tránh ghi bí mật vào Debug.

### Bài tập H — Information có cần hiện mặc định không?

```powershell
Write-Information 'Checkpoint'
```

**Đáp án:** không. Với preference thường gặp, message không hiển thị. Muốn xem, có thể dùng `Write-Information 'Checkpoint' -InformationAction Continue`. Đây vẫn là Information stream, không tự là Success data.

### Bài tập I — `Write-Host` có phải cách trả object tốt nhất?

Một function dùng `Write-Host $result` rồi caller muốn `| ConvertTo-Json` xử lý object.

**Đáp án:** không. `Write-Host` phục vụ host/UI; dùng `Write-Output` hoặc biểu thức `$result` để trả object qua Success stream. Đừng dùng host formatting làm giao thức dữ liệu.

### Bài tập J — `2>&1` ảnh hưởng pipeline ra sao?

**Câu hỏi:** sau khi gộp Error vào Success, caller có chắc chỉ nhận object nghiệp vụ không?

**Đáp án:** không. Nó có thể nhận cả ErrorRecord/đại diện lỗi và object dữ liệu. Khi cần schema đồng nhất, giữ lỗi riêng hoặc phân loại các record trước khi xử lý. Đối với native stderr, còn có khác biệt theo phiên bản PowerShell.

### Bài tập K — Chuyển hướng riêng Warning

Bạn muốn ghi cảnh báo vào `warning.txt` nhưng vẫn cho output thành công đi qua pipeline. Dùng cú pháp nào?

**Đáp án mẫu:**

```powershell
Invoke-WarningDemo 3> './warning.txt'
```

Toán tử `3>` nhắm Warning stream; không tự ghi Success stream vào file đó. Cần chắc chắn file có thể bị ghi đè và đường dẫn là của bài thực hành.

### Bài tập L — `*> file` có chứa mọi thứ trên màn hình không?

**Đáp án:** không thể khẳng định mọi host UI/progress/nội dung native đều được lưu giống những gì nhìn thấy. `*>` hướng các **PowerShell output streams** được hỗ trợ tới file; `Write-Progress` và một số hành vi hiển thị của host/native cần xem riêng.

### Bài tập M — Vì sao `$Error.Count` không phải trạng thái lệnh cuối?

Bạn chạy một cmdlet thành công nhưng `$Error.Count` vẫn lớn hơn 0. Lệnh cuối có nhất thiết thất bại?

**Đáp án:** không. `$Error` có thể giữ lịch sử lỗi trước đó của phiên; nó không phải một status code cho duy nhất lệnh gần nhất. Hãy kiểm tra exception/trạng thái **ngay tại điểm gọi** theo hợp đồng của cmdlet.

### Bài tập N — `$LASTEXITCODE` sau một cmdlet

Một script từng chạy native tool lỗi 7, sau đó gọi `Get-Date` thành công rồi đọc `$LASTEXITCODE`. Giá trị 7 có chứng minh `Get-Date` lỗi không?

**Đáp án:** không. `$LASTEXITCODE` chủ yếu theo dõi mã thoát **native/script** theo ngữ nghĩa tương ứng, và có thể vẫn là mã của lời gọi trước. Dùng cách xử lý lỗi phù hợp với cmdlet PowerShell, không gán mã cũ cho `Get-Date`.

### Bài tập O — Native stderr có phải Warning stream số 3?

Một chương trình ngoài in `warning: slow query` vào stderr. Trong PowerShell, có chắc đây là `WarningRecord` đi qua luồng 3 không?

**Đáp án:** không. Stderr của executable native là **kênh I/O của chương trình ngoài**, được PowerShell tiếp nhận/chuyển hướng theo cơ chế tương ứng. Một chuỗi bắt đầu bằng `warning:` không tự trở thành `Write-Warning` hay record stream 3.

### Bài tập P — Encoding khi xuất text

Một file được ghi bằng `> log.txt` trong Windows PowerShell 5.1, rồi được một ứng dụng chỉ chấp nhận UTF-8 không BOM đọc. Có thể xảy ra vấn đề gì?

**Đáp án:** Windows PowerShell 5.1 thường dùng **UTF-16LE** cho kiểu output PowerShell qua `>`/`Out-File`, không phải UTF-8 không BOM. Cần chọn encoding rõ và kiểm tra **byte thực tế** theo yêu cầu chương trình nhận. Trong PowerShell 7, mặc định có khác, nên không lấy kết quả từ PS7 làm bằng chứng PS5.1 tương đương.

### Bài tập Q — Binary stdout của native tool

Một chương trình native xuất file nhị phân qua stdout. Có nên dùng `& tool | ForEach-Object { $_ } | Out-File data.bin` rồi giả định file byte-identical không?

**Đáp án:** không. Việc đưa output qua cmdlet và stringify có thể thay đổi byte/encoding. PowerShell 7.4 hỗ trợ trường hợp **redirect trực tiếp native stdout** bảo toàn byte, nhưng vẫn phải kiểm thử trên đúng runtime và chọn API I/O byte-safe nếu cần độ chính xác byte tuyệt đối.

### Bài tập R — Tại sao không đặt secrets vào Verbose?

```powershell
# VI DU CAN TRANH:
# Write-Verbose "Token: $token"
```

**Đáp án:** Verbose thường bị ẩn không có nghĩa nội dung an toàn. Người dùng có thể bật `-Verbose`, redirect luồng 4 hoặc bật logging ở host. Token/password/secret không nên được đưa vào bất kỳ stream chẩn đoán nào nếu không có cơ chế bảo vệ rõ.

### Bài tập S — Success object và thông tin vận hành nên đi đâu?

Bạn thiết kế một function trả danh sách tiến trình hợp lệ, nhưng cần báo đã bỏ qua 3 dòng cấu hình không bắt buộc. Dùng luồng nào?

**Đáp án:** đối tượng tiến trình hợp lệ qua **Success (1)**; cảnh báo “bỏ qua 3 dòng” qua **Warning (3)** nếu người dùng cần được thông báo; chi tiết đọc từng dòng qua **Verbose (4)**; dữ liệu thống kê quan trọng cho caller nên nằm trong object kết quả/schema riêng, không chỉ trong câu văn warning.

### Bài tập T — Bài tổng hợp: phân loại năm lệnh

Xem đoạn:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARN'
    Write-Verbose 'VERBOSE'
    Write-Information 'INFO'
    Write-Error 'ERROR'
}
```

**Câu hỏi:** những lời gọi này tạo thông điệp qua luồng nào, và điều gì thường thấy mặc định?

**Đáp án:** lần lượt **1, 3, 4, 6, 2**. Ở cấu hình thông thường, Success, Warning và Error có thể hiển thị; Verbose và Information thường ẩn theo preference. Tuy nhiên, phải kiểm tra preference của **phiên thực tế** và không mặc định lỗi `Write-Error` buộc cả script dừng.

## 21. Checklist thiết kế output và xử lý lỗi trong PowerShell

- **Loại dữ liệu:** output của function có phải object/schema cho caller, hay chỉ là thông báo người dùng?
- **Success (1):** có vô tình phát string log, chỉ số từ method `.Add()` hoặc các biểu thức phụ vào pipeline không?
- **Error (2):** thao tác bắt buộc thất bại có tạo ErrorRecord/terminating error và mã kết thúc hợp lệ không?
- **Warning (3):** cảnh báo chỉ nói tình huống chấp nhận được hay đang che lỗi thật?
- **Verbose (4):** đã dùng cho bước chẩn đoán tùy chọn, có `[CmdletBinding()]` và `-Verbose` khi cần chưa?
- **Debug (5):** có tránh bật chế độ hỏi tương tác trong CI và tránh log bí mật không?
- **Information (6):** có phân biệt record được phát, preference hiển thị và nơi lưu log thật sự không?
- **Write-Host:** có giữ nó cho host/UI thay vì dùng trả đối tượng nghiệp vụ không?
- **Preferences:** có biết `$ErrorActionPreference`, `$WarningPreference`, `$VerbosePreference`, `$DebugPreference` và `$InformationPreference` của phiên thực tế không?
- **CommonParameters:** có ưu tiên `-Verbose`, `-ErrorAction`, `-InformationAction` cho đúng lời gọi thay vì sửa preference toàn phiên không?
- **Try/catch:** có nhớ non-terminating error không tự kích hoạt `catch`, và dùng `-ErrorAction Stop` khi hợp đồng đòi dừng không?
- **Chuyển hướng:** đã chọn `1>`, `2>`, `3>`, `4>`, `5>`, `6>` hoặc `*>` đúng luồng?
- **Gộp:** nếu dùng `2>&1` hay `6>&1`, caller có sẵn sàng xử lý **nhiều loại record** trong Success stream không?
- **Ghi file:** có tránh ghi đè file quan trọng bằng `>` và có chính sách append/rotate hợp lý không?
- **Dữ liệu có cấu trúc:** có dùng serializer như JSON/CSV/CLIXML thay vì trông cậy vào bảng console khi cần schema không?
- **Native command:** có kiểm tra `$LASTEXITCODE` đúng sau lời gọi và không nhầm native stderr với Warning stream không?
- **Phiên bản:** đã kiểm tra `$PSVersionTable`, native redirection và encoding giữa Windows PowerShell 5.1 với PowerShell 7 chưa?
- **Bảo toàn byte:** có phân biệt redirect native stdout trực tiếp với pipeline qua cmdlet khi cần file nhị phân không?
- **Logging:** có tách dữ liệu, message vận hành, timestamp và thông tin nhạy cảm; bảo vệ file log không?
- **CI:** có hợp đồng rõ stdout/stderr, exit code, schema dữ liệu và hành vi khi nhận lỗi không?
- **Kiểm thử:** có thử cả trường hợp thành công, warning, non-terminating error, terminating error, native exit code khác 0 và chuyển hướng từng stream không?

### 21.1. Sơ đồ chọn luồng cho một thông điệp

```mermaid
flowchart TD
    A["Có một giá trị hoặc thông điệp"] --> B{"Caller cần xử lý như dữ liệu?"}
    B -->|"Có"| C["Success stream 1: object rõ schema"]
    B -->|"Không"| D{"Đây là lỗi thao tác bắt buộc?"}
    D -->|"Có"| E["Error stream 2 / terminating error"]
    D -->|"Không"| F{"Cần người dùng chú ý?"}
    F -->|"Có"| G["Warning stream 3"]
    F -->|"Không"| H{"Đây là chi tiết điều tra?"}
    H -->|"Có"| I["Verbose 4 / Debug 5"]
    H -->|"Không"| J["Information 6 hoặc host UI"]
    E --> K["Kiểm tra policy dừng / exit code"]
    C --> L["Pipeline / serializer"]
```

Sơ đồ là hướng dẫn **chọn mục đích**, không phải một hệ thống phân loại tự động hoàn hảo. Một chương trình có thể đồng thời trả Success object, phát Warning và ghi Information; phần quan trọng là **mỗi luồng giữ hợp đồng riêng**.

**Kết luận:** PowerShell có sáu output streams **Success (1), Error (2), Warning (3), Verbose (4), Debug (5) và Information (6)**. Success đặc biệt quan trọng vì mang **đối tượng cho pipeline**, không chỉ chữ in ra terminal. Các luồng phụ cho phép phân biệt chẩn đoán với dữ liệu; preference và CommonParameters quyết định mức hiển thị; redirection chọn nơi đến; và `try/catch` cùng mã thoát quản lý lỗi theo hợp đồng. Khi dùng chương trình native, phải lưu ý stderr/stdout, encoding và sự khác nhau giữa phiên bản PowerShell. Viết function chỉ trả dữ liệu qua Success, xử lý lỗi tại nơi phát sinh và thiết kế log rõ ràng sẽ giúp các script PowerShell kết hợp với Bash, CI và công cụ ngoài **an toàn, ổn định và dễ kiểm tra**.
