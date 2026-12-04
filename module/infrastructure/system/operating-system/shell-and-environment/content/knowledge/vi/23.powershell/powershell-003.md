# Pipeline đối tượng và liên kết tham số

Trong Bash, một pipeline như `ps aux | grep python` thường chuyển **các byte văn bản** từ stdout của lệnh trước vào stdin của lệnh sau. PowerShell có một lựa chọn thiết kế khác: khi nối các **cmdlet và function PowerShell** bằng `|`, đối tượng .NET có thể được chuyển qua **success output stream**, giữ lại kiểu dữ liệu và thuộc tính. Nhờ đó, thay vì tự cắt các cột văn bản để tìm tiến trình, ta có thể làm việc trực tiếp với các thuộc tính như `ProcessName`, `Id` và `CPU`.

Vì PowerShell còn tự **liên kết tham số (parameter binding)**, một đối tượng được truyền qua pipeline có thể được gán vào tham số đầu vào của lệnh phía sau **theo kiểu của cả đối tượng** hoặc **theo tên thuộc tính**. Đây là điểm quan trọng để hiểu vì sao `Get-Process | Stop-Process` hoạt động, trong khi đổi một đối tượng thành chuỗi có thể khiến pipeline bị lỗi hoặc chọn sai tham số.

Trong chương **PowerShell** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này đặt pipeline đối tượng vào bối cảnh thao tác shell, biến môi trường, đường dẫn, quoting, luồng vào ra, mã thoát, điều khiển tiến trình và tự động hóa. Mục đích là giúp bạn **thiết kế, quan sát và kiểm thử các pipeline rõ kiểu dữ liệu**, an toàn khi kết hợp với executable ngoài và dễ tái sử dụng trong script, IDE, CI/CD.

Sau bài học, bạn có thể:

- Giải thích PowerShell pipeline chuyển **đối tượng** trong những đoạn nào, và đoạn nào trở thành luồng văn bản/byte.
- Dùng `Get-Member`, `Get-Command` và `Get-Help` để xác định kiểu, thuộc tính và khả năng nhận input của cmdlet.
- Phân biệt `Where-Object`, `Select-Object`, `ForEach-Object`, `Sort-Object`, `Group-Object`, `Measure-Object` và các lệnh định dạng.
- Hiểu hai cơ chế parameter binding: **`ValueFromPipeline` (ByValue)** và **`ValueFromPipelineByPropertyName` (ByPropertyName)**.
- Tạo advanced function có `[CmdletBinding()]`, tham số được khai báo bằng `[Parameter(...)]` và các khối `begin`, `process`, `end`.
- Tránh nhầm tên hiển thị với tên property, tên lệnh với tên tham số, output object với string, `stdout` với error stream.
- Phát hiện những trường hợp pipeline chuyển object vào cmdlet **có tác dụng phụ** và dùng `-WhatIf`/`-Confirm` hoặc bước kiểm tra an toàn.
- Xây dựng pipeline hoạt động dự đoán được ở PowerShell 5.1/7+, terminal cá nhân, script và CI.

## 1. Mô hình cốt lõi: pipeline nối các lệnh nhưng có thể giữ nguyên đối tượng

Ví dụ PowerShell:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -like '*power*' } |
    Select-Object ProcessName, Id, CPU
```

Diễn giải theo từng bước:

1. `Get-Process` tạo các đối tượng mô tả tiến trình.
2. `Where-Object` nhận từng đối tượng, kiểm tra thuộc tính `ProcessName` và giữ những đối tượng phù hợp.
3. `Select-Object` tạo các đối tượng kết quả với những thuộc tính đã chọn.
4. **Sau đó** PowerShell host mới quyết định cách hiển thị chúng trên terminal.

Giữa các cmdlet trên, bạn không cần biến mỗi đối tượng thành một dòng chữ rồi tự tách bằng khoảng trắng.

```mermaid
flowchart LR
    A["Get-Process: đối tượng Process"] --> B["Where-Object: lọc theo property"]
    B --> C["Select-Object: tạo đối tượng với property đã chọn"]
    C --> D["PowerShell host: hiển thị khi không có bước xử lý thêm"]
```

**Chú ý:** pipeline PowerShell không có nghĩa *bất kỳ* lệnh nào cũng trao đổi object .NET. Khi có chương trình native như `git.exe`, `python.exe` hoặc `find`, dữ liệu qua ranh giới native thường được xử lý như text hoặc byte theo ngữ cảnh và phiên bản PowerShell. Nội dung đó sẽ được phân biệt ở phần sau.

## 2. So sánh pipeline của Bash với PowerShell

| Khía cạnh | Pipeline shell Unix thông dụng | Pipeline giữa cmdlet PowerShell |
| --- | --- | --- |
| Giá trị chuyển sang lệnh sau | Dữ liệu từ stdout (thường là byte/text) | Các đối tượng trên success output stream |
| Cách lấy tên tiến trình | Thường parse văn bản hoặc dùng API/tool có cấu trúc | `$_.ProcessName` |
| Cách lấy PID | Parse cột, dùng `pgrep` hoặc định dạng chuyên biệt | `$_.Id` |
| Cách lọc | `grep`, `awk`, `sed` hoặc bộ lọc khác | `Where-Object` |
| Cách chọn trường | Parse hoặc xuất định dạng như JSON/TSV | `Select-Object` |
| Hỗ trợ kiểu dữ liệu | Do giao thức, codec và công cụ quy định | Kiểu .NET của object/property |
| Ranh giới native executable | Thường tự nhiên vì stdout/stdin | Cần hiểu chuyển đổi object ↔ text/argv |

Ví dụ Bash:

```bash
ps -eo pid=,comm= | grep -F python
```

Ví dụ PowerShell:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -eq 'python' } |
    Select-Object Id, ProcessName
```

Hai ví dụ có mục đích gần nhau nhưng **không bảo đảm tập tiến trình, cách đặt tên hay quyền truy cập hoàn toàn giống nhau** giữa OS/runtime. Đừng suy luận một pipeline là bản dịch từng token của pipeline còn lại.

## 3. PowerShell success output stream chứa các đối tượng

Trong PowerShell, biểu thức trả giá trị hoặc `Write-Output` có thể gửi dữ liệu vào **success output stream** (thường gọi là stream 1):

```powershell
42
'hello'
[pscustomobject]@{ Name = 'alpha'; Count = 3 }
```

Các giá trị này có thể là đối tượng `System.Int32`, `System.String` và `System.Management.Automation.PSCustomObject`. Khi gọi lệnh ở vị trí cuối của một dòng lệnh tương tác, host sẽ hiển thị giá trị theo hệ thống định dạng mặc định.

Thử truyền tới lệnh phía sau:

```powershell
[pscustomobject]@{ Name = 'alpha'; Count = 3 } |
    ForEach-Object {
        "Name=$($_.Name), Count=$($_.Count)"
    }
```

Ở đây đối tượng được đọc bằng các property thực, **không cần phân tích chuỗi hiển thị**.

Khái niệm “output” khác “điều gì được in lên màn hình”. Cmdlet có thể phát một object mà PowerShell format thành bảng, list hoặc văn bản tùy vào loại object và hệ thống hiển thị.

## 4. `Get-Member`: nhìn kiểu và các thành viên thật

Một trong những công cụ quan trọng nhất khi viết pipeline:

```powershell
Get-Process | Get-Member
```

`Get-Member` mô tả kiểu đối tượng và những member như `Property`, `Method`, `ScriptProperty`, `AliasProperty`. Với dữ liệu được xử lý động, đây là cách kiểm tra **cấu trúc thật**, thay vì đoán từ phần hiển thị.

Ví dụ:

```powershell
$record = [pscustomobject]@{
    UserName = 'Linh'
    Score    = 82
    Active   = $true
}

$record | Get-Member
$record | Get-Member -MemberType NoteProperty
```

Hãy nhìn các property `UserName`, `Score` và `Active`. Một object có thể có **những thuộc tính không được format ra terminal** theo mặc định; ngược lại, một cột hiển thị có thể đến từ view/formatting chứ không phải property đơn giản với đúng tên cột.

Với một object cụ thể:

```powershell
$record.GetType().FullName
```

cho biết kiểu .NET của nó. Khi dùng với **mảng** hoặc đầu ra gồm nhiều object, hãy xác định mình đang hỏi kiểu của **container** hay của **từng phần tử**. `Get-Member` trong pipeline thường quan sát các phần tử được đưa qua pipeline, trong khi phương thức `.GetType()` áp lên đúng object phía trước dấu chấm.

## 5. Màn hình hiển thị không phải dữ liệu truyền trong pipeline

PowerShell có hệ thống format mặc định. Một lệnh:

```powershell
Get-Process | Select-Object -First 3
```

có thể hiển thị nhiều cột. Nhưng phần hiển thị **không quyết định** object chỉ có những cột ấy. Bạn có thể kiểm tra:

```powershell
Get-Process |
    Select-Object -First 1 |
    Get-Member
```

Nếu bạn gọi `Format-Table` hay `Format-List`, kết quả không còn là object nghiệp vụ ban đầu theo cùng nghĩa:

```powershell
# Không dùng như input cho xử lý property:
Get-Process |
    Format-Table ProcessName, Id |
    Get-Member
```

Những object được tạo ra trong pipeline định dạng phục vụ **hệ thống hiển thị**, chứ không phải các đối tượng tiến trình để thao tác tiếp.

Quy tắc quan trọng: **lọc, chọn, sắp xếp, tổng hợp và xuất dữ liệu có cấu trúc trước; chỉ format ở cuối pipeline dành cho con người**.

## 6. `Where-Object` giữ hoặc loại bỏ từng đối tượng

`Where-Object` nhận từng object và kiểm tra điều kiện:

```powershell
1..10 |
    Where-Object { $_ -gt 5 }
```

Kết quả là các số nguyên `6` đến `10`. `$_` biểu thị **object hiện tại** trong script block của pipeline.

Ví dụ với các bản ghi:

```powershell
$records = @(
    [pscustomobject]@{ Name = 'A'; Score = 60 }
    [pscustomobject]@{ Name = 'B'; Score = 91 }
    [pscustomobject]@{ Name = 'C'; Score = 85 }
)

$records |
    Where-Object { $_.Score -ge 80 }
```

Các object có `Score` ít nhất `80` được giữ **nguyên cấu trúc ban đầu**. `Where-Object` không tự đổi tên property hoặc tạo schema mới.

Có thể dùng cú pháp rút gọn:

```powershell
$records | Where-Object Score -ge 80
```

Nhưng với điều kiện nhiều bước, script block thường dễ đọc hơn. Phân biệt `-ge` (lớn hơn hoặc bằng) với `-gt` (lớn hơn), và tránh so sánh dữ liệu chuỗi như số khi schema chưa xác định kiểu.

## 7. `Select-Object` chọn property và tạo object mới

`Select-Object` dùng để chọn những property cần thiết:

```powershell
$records |
    Select-Object Name, Score
```

Các object mới thường thuộc dạng `PSCustomObject` với tập property đã chọn. Chúng **không còn nhất thiết là đối tượng cùng kiểu** với object gốc và có thể không giữ các method chuyên biệt.

Có thể tạo property tính toán:

```powershell
$records |
    Select-Object Name,
        @{ Name = 'Passed'; Expression = { $_.Score -ge 80 } }
```

`Name` là tên property kết quả; `Expression` được đánh giá cho từng input object. `Passed` là Boolean, không phải chuỗi `'True'`/`'False'` được tạo bằng cách cắt text.

Chú ý `Select-Object -First 2` giới hạn số object được đưa tiếp trong nhiều trường hợp và có thể yêu cầu upstream ngừng sớm. Nếu upstream có **tác dụng phụ**, không dùng `-First` với giả định mọi object đã được xử lý trước đó.

## 8. `-ExpandProperty` khác chọn một property làm object

So sánh:

```powershell
$records | Select-Object -Property Name
$records | Select-Object -ExpandProperty Name
```

Lời gọi thứ nhất trả những object có property `Name`. Lời gọi thứ hai trả **giá trị của property `Name`**, ví dụ các chuỗi `'A'`, `'B'`, `'C'`.

Đây là khác biệt quan trọng với parameter binding:

```powershell
# Đầu ra còn property Name:
$records | Select-Object -Property Name | Get-Member

# Đầu ra là các giá trị chuỗi:
$records | Select-Object -ExpandProperty Name | Get-Member
```

Nếu cmdlet sau cần nhận một object có property `Name`, `-ExpandProperty` có thể phá vỡ schema cần thiết. Nếu cmdlet sau cần chuỗi trực tiếp, `-ExpandProperty` thường là lựa chọn phù hợp.

Khi property chứa **mảng**, việc expand có thể đưa từng phần tử của mảng vào pipeline; cần hiểu mục tiêu là một collection hay từng giá trị riêng.

## 9. `ForEach-Object` biến đổi từng phần tử của pipeline

`ForEach-Object` thường dùng khi cần áp logic lên từng object:

```powershell
$records |
    ForEach-Object {
        [pscustomobject]@{
            Name   = $_.Name
            Score  = $_.Score
            Grade  = $(if ($_.Score -ge 90) { 'A' } else { 'B-or-lower' })
        }
    }
```

Mỗi lần xử lý, `$_` là input object hiện tại. Script block có thể tạo một hoặc nhiều output object; câu lệnh phát ra trên success stream sẽ được đưa tiếp xuống pipeline.

So sánh hai cách lặp:

```powershell
# Pipeline: từng input object đi qua cmdlet ForEach-Object
$records | ForEach-Object { $_.Name }

# Cú pháp vòng lặp của ngôn ngữ PowerShell
foreach ($record in $records) {
    $record.Name
}
```

Hai cách có thể cho đầu ra tương tự nhưng khác cách tổ chức thực thi, biến lặp, khả năng streaming và hiệu năng. `foreach` statement thường phù hợp xử lý collection đã có trong bộ nhớ; `ForEach-Object` phù hợp phối hợp trực tiếp với pipeline. Không dùng `ForEach-Object` chỉ để thay thế một phép chiếu property đơn giản nếu `Select-Object -ExpandProperty` đã thể hiện rõ ý định.

## 10. `Sort-Object`, `Group-Object` và `Measure-Object` thay đổi dạng kết quả

Sắp xếp các record theo điểm giảm dần:

```powershell
$records |
    Sort-Object -Property Score -Descending
```

Nhóm theo trạng thái đạt:

```powershell
$records |
    Group-Object -Property {
        if ($_.Score -ge 80) { 'pass' } else { 'retry' }
    }
```

`Group-Object` trả các **group objects** có những property như `Name`, `Count` và `Group`, không đơn giản trả lại từng record đã phân nhóm.

Tính toán:

```powershell
$records |
    Measure-Object -Property Score -Average -Sum -Maximum -Minimum
```

`Measure-Object` phát **đối tượng kết quả thống kê**; có thể truy xuất bằng property:

```powershell
$stats = $records |
    Measure-Object -Property Score -Average -Sum

Write-Output "Average=$($stats.Average); Sum=$($stats.Sum)"
```

**Không phải cmdlet nào cũng có thể streaming toàn bộ pipeline từng object ngay lập tức.** `Sort-Object` thường cần thu thập dữ liệu để sắp xếp; `Group-Object` cần thấy đủ những phần tử liên quan; còn bộ lọc như `Where-Object` thường có thể chuyển từng object qua ngay.

## 11. `Format-Table` và `Format-List` dành cho hiển thị

Ví dụ đọc cho con người:

```powershell
$records |
    Sort-Object Score -Descending |
    Format-Table Name, Score -AutoSize
```

Nhưng không nên tiếp tục xử lý nghiệp vụ **sau** `Format-Table`:

```powershell
# SAI MỤC TIÊU: sau Format-Table không còn pipeline record gốc.
$records |
    Format-Table Name, Score |
    Export-Csv -Path './grades.csv' -NoTypeInformation
```

Đoạn trên minh họa **sai lầm**, không phải cách xuất CSV đúng. Cmdlet định dạng tạo dữ liệu nội bộ cho hệ thống formatting. Nếu chuyển chúng tới `Export-Csv`, file có thể chứa các thuộc tính của đối tượng formatting thay vì các cột `Name`/`Score` như mong muốn.

Mẫu đúng:

```powershell
$records |
    Select-Object Name, Score |
    ConvertTo-Csv -NoTypeInformation
```

`ConvertTo-Csv` chỉ phát **những dòng CSV trên pipeline**, nên ví dụ kiểm tra được mà **không tạo tệp**. Nếu muốn lưu file thật, dùng `Export-Csv -LiteralPath ...` ở bước cuối và xác định encoding, quyền ghi, chính sách ghi đè.

## 12. JSON/CSV là ranh giới giữa đối tượng và văn bản

PowerShell giúp xử lý object trong bộ nhớ, nhưng khi giao tiếp với mạng, file hoặc chương trình khác, cần **serialize/deserialize**:

```powershell
$records |
    Select-Object Name, Score |
    ConvertTo-Json -Depth 4
```

`ConvertTo-Json` trả **chuỗi JSON**, không phải các record object. Dòng JSON đó có thể được lưu, truyền qua stdout hoặc gửi qua API, nhưng phía nhận phải biết **schema và encoding**.

Chiều ngược lại:

```powershell
$json = '[{"Name":"A","Score":60},{"Name":"B","Score":91}]'
$fromJson = $json | ConvertFrom-Json
$fromJson | Where-Object { $_.Score -ge 80 }
```

`ConvertFrom-Json` tạo các object theo dữ liệu đã parse; kiểu, null, mảng và số có thể được biểu diễn khác object .NET gốc. Không dùng chuyển đổi JSON như phép bảo toàn đầy đủ các method hoặc danh tính object.

Với CSV:

```powershell
$csv = @'
Name,Score
A,60
B,91
'@

$rows = $csv | ConvertFrom-Csv
$rows | Get-Member -MemberType NoteProperty
```

**Bẫy kiểu:** `ConvertFrom-Csv` thường trả giá trị cột dưới dạng **chuỗi**. `Score='91'` nhìn giống số nhưng chưa chắc là `[int]91`; khi so sánh số, cần parse/validate tường minh.

## 13. PowerShell pipeline có quy tắc liệt kê collection

Một script block phát một array qua success output stream thường khiến PowerShell **liệt kê các phần tử**:

```powershell
function Get-Numbers {
    @(10, 20, 30)
}

Get-Numbers | ForEach-Object { "Item=$_" }
```

Kết quả có ba phần tử, không phải một object array duy nhất được xử lý ba lần. Điều này rất hữu ích cho pipeline nhưng cần chú ý khi muốn gửi **một collection như một đơn vị dữ liệu**.

Những cơ chế như toán tử unary comma `,` hoặc `Write-Output -NoEnumerate` giúp kiểm soát việc liệt kê trong những ngữ cảnh phù hợp:

```powershell
$array = @(10, 20, 30)

# Giữ array thành một object khi phát trực tiếp từ hàm:
function Get-ArrayAsOneObject {
    ,@(10, 20, 30)
}
```

Tuy nhiên, các cmdlet **sau đó** vẫn có thể chủ động liệt kê collection theo hợp đồng riêng của chúng. Khi cần phân biệt “một mảng” với “nhiều bản ghi”, phải kiểm tra bằng `GetType()` và thiết kế input/output type rõ ràng, không chỉ dựa vào cách terminal in kết quả.

## 14. PowerShell có nhiều output stream, không phải mọi thứ đều là success object

Trong PowerShell, success output stream là dòng được nối bằng `|` một cách thông thường. Ngoài ra còn có các stream chẩn đoán/điều khiển:

| Stream | Số hiệu khi redirect | Cơ chế ví dụ |
| --- | ---: | --- |
| Success | `1` | Biểu thức xuất giá trị, `Write-Output` |
| Error | `2` | `Write-Error`, error record |
| Warning | `3` | `Write-Warning` |
| Verbose | `4` | `Write-Verbose` khi được bật |
| Debug | `5` | `Write-Debug` |
| Information | `6` | `Write-Information`; `Write-Host` sử dụng cơ chế Information trong PowerShell 5+ |

Ví dụ:

```powershell
function Test-Streams {
    Write-Output 17
    Write-Warning 'Đây là cảnh báo'
    Write-Error 'Đây là lỗi minh họa'
}

Test-Streams | ForEach-Object { "Success item: $_" }
```

Thông thường chỉ `17` đi vào `ForEach-Object` dưới dạng success input. Cảnh báo và lỗi có thể xuất ra host theo cơ chế stream khác, **không phải những object để tính số liệu nghiệp vụ** trong pipeline trên.

Có thể redirect có chủ đích, ví dụ `2>&1` để gộp error vào success stream, nhưng **khi đó object lỗi có thể là `ErrorRecord`**, không phải bản ghi nghiệp vụ. Không gộp stream chỉ để bỏ qua lỗi và tiếp tục giả vờ dữ liệu đồng nhất.

## 15. Native executable là ranh giới khác với pipeline cmdlet

Các executable như `git.exe`, `python.exe` hay `curl.exe` thường giao tiếp bằng **stdout/stderr dạng dữ liệu văn bản hoặc byte**, không phải tự phát object `PSCustomObject` qua PowerShell success pipeline.

Ví dụ:

```powershell
# git phải được cài và khả dụng trên PATH:
git status --short | ForEach-Object { "Git line: $_" }
```

`git` xuất dữ liệu text theo giao thức riêng, rồi PowerShell chuyển để lệnh tiếp nhận trong pipeline. Bạn không thể viết `$_.FileName` trên mỗi dòng git và mong đó là property có sẵn trừ khi đã **parse** kết quả.

Khi đưa object PowerShell tới native executable:

```powershell
# Chỉ minh họa một hướng dễ sai:
# Get-Process | some-native-tool.exe
```

PowerShell phải **chuyển dữ liệu đầu vào** sang cách mà chương trình native hiểu; object .NET không thể tự trở thành một cấu trúc nhị phân typed được native app nhận theo cùng nghĩa. Nếu cần giao tiếp chắc chắn, **serialize có schema** (JSON/CSV/TSV) hoặc truyền **danh sách argv có cấu trúc** đúng giao thức của chương trình.

Phiên bản PowerShell, hệ điều hành và các tùy chọn về encoding/native arguments có thể ảnh hưởng ranh giới này. Đặc biệt với dữ liệu Unicode, chuỗi rỗng, dấu nháy và binary output, không suy ra hành vi chỉ từ một ví dụ ASCII đơn giản.

## 16. Parameter binding là gì?

Trong PowerShell, mỗi cmdlet/function có một tập **tham số** với tên, kiểu, thuộc tính và khả năng nhận input khác nhau. Khi bạn gọi:

```powershell
Get-Process -Name 'pwsh'
```

`-Name` là tham số được gán tường minh bằng argv/cú pháp PowerShell. Nhưng khi gọi:

```powershell
Get-Process | Select-Object -Property Name, Id
```

`Select-Object` nhận input **từ pipeline** thông qua tham số mà cmdlet hỗ trợ. PowerShell có **parameter binder** cố gắng ánh xạ object từ lệnh trước vào những tham số nhận pipeline input của lệnh sau.

Hai cơ chế chính:

1. **ByValue (`ValueFromPipeline`):** object đầu vào được xét như **một giá trị hoàn chỉnh** cần gán vào tham số phù hợp.
2. **ByPropertyName (`ValueFromPipelineByPropertyName`):** binder kiểm tra **tên property của object** có khớp tên hoặc alias của tham số nhận input hay không, rồi dùng giá trị property đó.

**Không phải mọi tham số đều hỗ trợ pipeline input.** Một lệnh có tham số `-Path` không đồng nghĩa việc truyền một object bất kỳ vào `lệnh | ...` sẽ tự bind `-Path`.

## 17. ByValue: nhận chính object được gửi đến

Ta tạo một advanced function không có tác dụng phụ:

```powershell
function Add-Label {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )

    process {
        "item: $Text"
    }
}

'alpha', 'beta' | Add-Label
```

Các chuỗi `'alpha'` và `'beta'` được bind vào `-Text` theo **giá trị**. Khối `process` chạy cho từng input object; hàm phát hai dòng output mới.

Để quan sát cơ chế tương tự ở cmdlet có sẵn nhưng **không gây thay đổi hệ thống**:

```powershell
Get-Process |
    Select-Object -First 2 |
    Get-Member
```

`Get-Member` có tham số nhận object từ pipeline. Khi đó các object tiến trình được dùng để xác định kiểu/member, thay vì tự phân tích nội dung text của `Get-Process`.

Điểm cốt lõi của ByValue là **kiểu input có phù hợp với kiểu tham số** theo quy tắc binder, chứ không phải string được hiển thị ra màn hình trông như thế nào.

## 18. ByPropertyName: dùng giá trị của property trùng tên tham số

Hàm sau chọn tên và số lượng từ **property** của input object:

```powershell
function Show-InventoryItem {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $Name,

        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [int] $Count
    )

    process {
        "Name=$Name; Count=$Count"
    }
}

$items = @(
    [pscustomobject]@{ Name = 'Keyboard'; Count = 2 }
    [pscustomobject]@{ Name = 'Mouse'; Count = 4 }
)

$items | Show-InventoryItem
```

Input là hai object có property `Name` và `Count`. Binder tìm các tham số được đánh dấu `ValueFromPipelineByPropertyName` và dùng giá trị của property tương ứng.

Nếu dùng object có property `ProductName` thay cho `Name`, binder **không tự đoán** rằng `ProductName` và `Name` có cùng ý nghĩa. Cần đổi schema đầu vào, đặt alias cho parameter hoặc chỉ định mapping tường minh.

Lời gọi không qua pipeline vẫn có thể dùng tham số rõ ràng:

```powershell
Show-InventoryItem -Name 'Keyboard' -Count 2
```

## 19. ByValue khác ByPropertyName qua sơ đồ

```text
Input object:
    [pscustomobject]@{
        Name  = 'Keyboard'
        Count = 2
    }

ByValue:
    truyền TOÀN BỘ object vào một tham số có kiểu phù hợp

ByPropertyName:
    object.Name  -> parameter -Name
    object.Count -> parameter -Count
```

Một tham số có thể khai báo **cả hai cờ**:

```powershell
[Parameter(
    ValueFromPipeline = $true,
    ValueFromPipelineByPropertyName = $true
)]
```

Nhưng điều đó **không có nghĩa PowerShell tự chọn đúng ý định nghiệp vụ trong mọi trường hợp**. Khi nhiều tham số, parameter sets và quy tắc chuyển kiểu có thể cùng phù hợp, quá trình binding có thể khó đoán nếu thiết kế function mơ hồ.

**Kinh nghiệm thực hành:** viết hàm nhận object theo ByValue khi có một **kiểu object đầu vào rõ ràng**; dùng ByPropertyName khi schema property ổn định và bạn muốn tái sử dụng một hàm có các tham số riêng.

## 20. Parameter alias cũng tham gia ByPropertyName

Bạn có thể khai báo alias cho một tham số:

```powershell
function Show-UserLabel {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [Alias('UserName')]
        [string] $Name
    )

    process {
        "Hello, $Name"
    }
}

[pscustomobject]@{ UserName = 'Linh' } |
    Show-UserLabel
```

Ở đây input có property `UserName`, trong khi tham số thực là `Name`. Vì `UserName` được khai báo như alias cho parameter, binder có thể liên kết **theo tên property alias**.

Đừng thêm quá nhiều alias mơ hồ chỉ để mọi schema đều “chạy được”: khi một object có cả `Name` và `UserName` với giá trị khác nhau, thiết kế giao diện cần xác định rõ dữ liệu nào được ưu tiên, hoặc chủ động từ chối input mâu thuẫn.

## 21. Kiểu dữ liệu và chuyển đổi kiểu khi binding

Binder xét kiểu object đầu vào cùng quy tắc chuyển kiểu của PowerShell. Không nên giả định một đối tượng chỉ cần hiển thị giống chuỗi là đã tương thích với tham số nhận input.

Một mô hình giải thích các bước PowerShell xét pipeline binding:

1. **ByValue**, không cần chuyển đổi kiểu.
2. **ByPropertyName**, không cần chuyển đổi kiểu.
3. **ByValue**, có chuyển đổi kiểu.
4. **ByPropertyName**, có chuyển đổi kiểu.

Đây là mô hình tổng quát, **không thay thế** việc xét parameter sets, tham số được cung cấp tường minh và cơ chế riêng của cmdlet.

```powershell
function Show-Double {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int] $Number
    )
    process {
        $Number * 2
    }
}

10 | Show-Double
'10' | Show-Double
```

`10` dưới dạng `Int32` khớp trực tiếp. Chuỗi `'10'` có thể được chuyển thành số; chuỗi `'ten'` không phải số hợp lệ nên có thể gây lỗi binding.

**Đừng coi chuyển kiểu tự động là xác thực đầy đủ**: văn bản ngày giờ, số thực và nguồn CSV/JSON có thể cần parser/schema riêng.

## 22. Tham số tường minh và tham số pipeline đóng vai trò khác nhau

```powershell
function Prefix-Text {
    [CmdletBinding()]
    param(
        [string] $Prefix = '[item]',
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )
    process {
        "$Prefix $Text"
    }
}

'alpha', 'beta' | Prefix-Text -Prefix '[test]'
```

`-Prefix` là cấu hình chung của lời gọi; `-Text` nhận từng object qua pipeline. Nếu một tham số đã được truyền **tường minh**, đừng mặc định PowerShell sẽ tự ghi đè tham số ấy bằng dữ liệu pipeline để phù hợp với ý định chưa khai báo.

Khi thiết kế hàm, hãy xác định tham số nào là **cấu hình một lần cho toàn bộ pipeline** và tham số nào là **dữ liệu riêng của mỗi phần tử**. Điều đó giúp tránh nhiều tham số cùng tranh chấp một kiểu input.

## 23. Xem metadata và help trước khi nối pipeline

```powershell
Get-Help Get-Item -Parameter LiteralPath
Get-Help Stop-Process -Parameter InputObject
Get-Help Stop-Process -Parameter Id
```

Help có thể ghi **Accept pipeline input?** với dạng **ByValue** hoặc **ByPropertyName**. Dùng chúng để biết hợp đồng của cmdlet thay vì đoán từ một ví dụ tình cờ chạy được.

```powershell
$command = Get-Command Show-InventoryItem
$parameter = $command.Parameters['Name']

$parameter.Attributes |
    Where-Object {
        $_ -is [System.Management.Automation.ParameterAttribute]
    } |
    Select-Object ParameterSetName,
                  ValueFromPipeline,
                  ValueFromPipelineByPropertyName
```

Đoạn này cần định nghĩa `Show-InventoryItem` ở mục 18; chỉ đọc metadata, **không thực thi** hàm. Chú ý parameter sets: một tham số có thể nhận pipeline ở set này nhưng không nhận ở set khác.

## 24. `Trace-Command` quan sát trình liên kết tham số

Khi một object được bind không như mong muốn:

```powershell
Trace-Command -Name ParameterBinding -PSHost -Expression {
    [pscustomobject]@{ Name = 'Demo'; Count = 2 } |
        Show-InventoryItem
}
```

`Trace-Command` giúp xác định binder đã xét tham số và giá trị nào. **Không bật trace trên dữ liệu nhạy cảm**, vì log có thể chứa đối số và nội dung biến. Hãy tái hiện bằng object giả.

Kết quả trace phục vụ gỡ lỗi, không phải schema ổn định cho ứng dụng. Dựa vào help/metadata và kiểm thử để xác định hợp đồng giữa các phiên bản PowerShell.

## 25. Advanced function và `[CmdletBinding()]`

```powershell
function ConvertTo-TaggedRecord {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [psobject] $InputObject,

        [string] $Tag = 'default'
    )

    process {
        [pscustomobject]@{
            Tag   = $Tag
            Value = $InputObject
        }
    }
}

1, 2, 3 | ConvertTo-TaggedRecord -Tag 'number'
```

`[CmdletBinding()]` cung cấp cơ chế **advanced function** như common parameters và parameter binding giống cmdlet. `[Parameter(ValueFromPipeline = $true)]` khai báo `InputObject` nhận input theo ByValue.

Kiểu `[psobject]` rất rộng. Nó hữu ích cho ví dụ, nhưng không bảo đảm dữ liệu đúng schema nghiệp vụ: module thật nên dùng kiểu rõ hơn hoặc validation logic.

Function trả các object `PSCustomObject` có `Tag` và `Value`; không format chúng thành string trước khi chuyển cho lệnh khác.

## 26. `begin`, `process` và `end`

```powershell
function Measure-InputNumber {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int] $Number
    )

    begin {
        $count = 0
        $sum = 0
    }

    process {
        $count += 1
        $sum += $Number
        [pscustomobject]@{
            Number = $Number
            Double = $Number * 2
        }
    }

    end {
        Write-Verbose "Đã xử lý $count số; tổng=$sum"
    }
}

1..4 | Measure-InputNumber -Verbose
```

- **`begin`:** chạy một lần trước các input object; khởi tạo tài nguyên/trạng thái.
- **`process`:** xử lý từng input object đã được bind và phát output.
- **`end`:** chạy sau phần input; phù hợp tổng kết hoặc đóng tài nguyên.

`Write-Verbose` phát chẩn đoán ở verbose stream, không biến chúng thành record nghiệp vụ trên success stream. Nếu pipeline bị dừng bất thường, không nên giả định `end` luôn có cơ hội cleanup; tài nguyên quan trọng cần `try/finally` hoặc cơ chế quản lý phù hợp.

## 27. Có khối `process` không đồng nghĩa tự động bind đúng tham số

```powershell
function Show-EachInput {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )

    process {
        "Received: $Text"
    }
}

'a', 'b', 'c' | Show-EachInput
```

PowerShell binder gán từng object vào `-Text` **trước khi `process` sử dụng nó**. Nếu bỏ khai báo `ValueFromPipeline`, khối `process` không tự động suy ra rằng tham số `Text` cần nhận object đầu vào.

Biến tự động `$input` có vai trò riêng trong một số function/script block; cách nó duyệt input và phạm vi không tương đương việc có **tham số pipeline đã được kiểm soát kiểu**. Với API công khai, khai báo rõ tham số và xử lý ở `process` sẽ dễ kiểm chứng hơn.

## 28. Parameter sets diễn đạt những cách gọi hợp lệ

```powershell
function Get-DemoValue {
    [CmdletBinding(DefaultParameterSetName = 'ByName')]
    param(
        [Parameter(ParameterSetName = 'ByName', Mandatory = $true)]
        [string] $Name,

        [Parameter(ParameterSetName = 'ById', Mandatory = $true)]
        [int] $Id
    )

    switch ($PSCmdlet.ParameterSetName) {
        'ByName' { "Find by Name: $Name" }
        'ById'   { "Find by Id: $Id" }
    }
}

Get-DemoValue -Name 'alpha'
Get-DemoValue -Id 42
```

`ParameterSetName` nêu những tổ hợp tham số hợp lệ. Ví dụ không xem `-Name` và `-Id` là hai cách tìm kiếm nên đưa đồng thời trong một lời gọi.

Khi thêm `ValueFromPipeline` hoặc `ValueFromPipelineByPropertyName` vào function có nhiều parameter sets, cần xác định một object được bind vào **set nào**. Nếu nhiều set đều phù hợp mà không thể chọn, binder có thể phát lỗi thay vì đoán ý định.

## 29. Validation attributes không thay thế việc kiểm tra schema

```powershell
function Show-ValidatedName {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [Alias('UserName')]
        [ValidateNotNullOrEmpty()]
        [string] $Name
    )

    process {
        if (-not $PSBoundParameters.ContainsKey('Name')) {
            throw 'Thiếu thuộc tính Name/UserName'
        }
        "Hello, $Name"
    }
}
```

`ValidateNotNullOrEmpty` xác thực **giá trị đã được bind**, nhưng không tự làm tham số trở thành bắt buộc. Nếu một record hoàn toàn thiếu `Name` và `UserName`, cần chính sách báo lỗi hoặc giá trị mặc định rõ ràng.

`$PSBoundParameters` chứa những tham số đã được bind trong ngữ cảnh hàm/lời gọi; với pipeline nhiều record, nên kiểm thử sự hiện diện và giá trị trên **từng input** nếu schema có thể thay đổi. Đừng dùng một kiểm tra tại `begin` để suy ra mọi record phía sau đều có các property cần thiết.

Nếu định nghĩa `Mandatory = $true`, PowerShell có thể yêu cầu nhập giá trị trong một số lời gọi thiếu tham số. Với CI và script không tương tác, cần thiết kế để lỗi **rõ ràng và dừng**, không lặng lẽ hiện prompt không có người trả lời.

## 30. Common parameters và stream lỗi

Cmdlets/advanced functions thường hỗ trợ các **common parameters** như `-ErrorAction`, `-Verbose`, `-WarningAction`, `-OutVariable` và `-ErrorVariable` theo khả năng tương ứng.

```powershell
Get-Item -LiteralPath './missing-demo-file.txt' `
    -ErrorAction SilentlyContinue
```

`SilentlyContinue` có thể ẩn hiển thị **non-terminating error**, nhưng không có nghĩa thao tác đã thành công. **Không dùng nó để giả vờ file tồn tại**.

Để một lỗi non-terminating trở thành terminating error có thể xử lý:

```powershell
try {
    $item = Get-Item -LiteralPath './missing-demo-file.txt' `
        -ErrorAction Stop
    $item
}
catch {
    Write-Error "Không đọc được tệp: $($_.Exception.Message)"
}
```

`throw` thường tạo terminating error, `Write-Error` thường phát non-terminating error. Điều này ảnh hưởng `try/catch` và cách pipeline dừng. Với CI, cần định nghĩa rõ **gặp lỗi một record thì tiếp tục hay dừng cả job**.

## 31. `$?` và `$LASTEXITCODE` với native commands

```powershell
# Chỉ chạy khi git có trên PATH.
git --version
$nativeStatus = $LASTEXITCODE

if ($nativeStatus -ne 0) {
    throw "git thất bại với exit code $nativeStatus"
}
```

`$LASTEXITCODE` thường là mã thoát của native executable gần nhất. `$?` phản ánh trạng thái thành công của lệnh PowerShell gần nhất, có chi tiết khác nhau theo loại lệnh và phiên bản. **Đừng coi hai biến là một**; lưu `$LASTEXITCODE` ngay sau native command cần kiểm tra.

Lỗi của cmdlet thường được biểu diễn qua **error records**, không đồng nghĩa một mã exit từ chương trình native. Khi pipeline nối cả hai, phải xác định **nguồn lỗi và hợp đồng mã thoát** của toàn workflow.

## 32. `SupportsShouldProcess`, `-WhatIf` và `-Confirm`

Pipeline object có thể đi thẳng vào cmdlet **thực hiện thay đổi**. Trước khi tự tạo chức năng như vậy, cần cho phép xem trước và xác nhận phù hợp.

```powershell
function Invoke-DemoChange {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $Name
    )

    process {
        if ($PSCmdlet.ShouldProcess($Name, 'Simulate update')) {
            # Demo chỉ in thông tin, không sửa hệ thống.
            "Would update: $Name"
        }
    }
}

[pscustomobject]@{ Name = 'sample' } |
    Invoke-DemoChange -WhatIf
```

`-WhatIf` yêu cầu mô phỏng hành động được kiểm soát bằng `ShouldProcess`. Trong ví dụ, **không có thay đổi thật**, kể cả khi gọi không có `-WhatIf`, vì thân hàm chỉ in thông tin.

**Không xem `[CmdletBinding(SupportsShouldProcess = $true)]` là bảo đảm an toàn tuyệt đối.** Nếu code vẫn gọi API xóa file bên ngoài nhánh `ShouldProcess` thì `-WhatIf` không tự ngăn hành động ấy.

`-Confirm` và mức `ConfirmImpact` ảnh hưởng chính sách xác nhận trong các cmdlet phù hợp. Với CI không tương tác, nên có hợp đồng riêng cho cách xác nhận, không mặc định lệnh sẽ tự hỏi người dùng.

## 33. `Get-Process | Stop-Process` cho thấy sức mạnh và rủi ro ByValue

Pipeline:

```powershell
# KHÔNG chạy thật trong bài học:
# Get-Process -Name 'some-app' | Stop-Process
```

có thể đưa **Process objects** vào tham số `InputObject` của `Stop-Process` theo ByValue. Đây là thao tác **có tác dụng phụ**: nếu chọn sai process, hậu quả có thể nghiêm trọng.

Trước hết xem trước danh sách:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -eq 'some-app' } |
    Select-Object Id, ProcessName
```

Khi chỉ cần thử khả năng hủy, có thể dùng:

```powershell
Get-Process -Name 'some-app' -ErrorAction SilentlyContinue |
    Stop-Process -WhatIf
```

`'some-app'` là tên giả định, không phải process thực dùng làm mục tiêu. Không đổi nó thành tiến trình của người khác hoặc process hệ thống để thử.

Với tác vụ thật, cần xác minh **định danh, chủ sở hữu và thời điểm**; PID có thể thay đổi và tiến trình có thể tự thoát giữa bước xem trước và thực thi. Không nên chuyển object thành text rồi hy vọng binder hiểu đúng như trước.

## 34. Kế hoạch xử lý file: property khác tham số `-LiteralPath`

Một pipeline chỉ đọc:

```powershell
Get-ChildItem -LiteralPath './reports' -File -ErrorAction Stop |
    Where-Object { $_.Extension -eq '.tmp' } |
    Select-Object FullName, Length, LastWriteTime
```

Nếu thư mục không tồn tại, ví dụ sẽ báo lỗi; không tự tạo tệp để buộc nó chạy. Mục đích là xem **danh sách chính xác** trước khi thực hiện thao tác.

Khi một tên file chứa `[`, `]`, `*` hoặc `?`, `-LiteralPath` giúp giữ nguyên chuỗi tên, không coi nó là wildcard:

```powershell
# Chỉ xem trước, không xóa:
Get-ChildItem -LiteralPath './reports' -File |
    Where-Object { $_.Extension -eq '.tmp' } |
    ForEach-Object {
        Remove-Item -LiteralPath $_.FullName -WhatIf
    }
```

Mẫu này cần kiểm tra thêm **phạm vi thư mục, reparse points, quyền và race condition** khi chuyển sang thao tác thật.

Không tự mặc định `FullName` hay `PSPath` có thể bind vào **mọi** tham số `Path` ở mọi cmdlet. Cần xem metadata ByPropertyName, alias, kiểu tham số và cách cmdlet xử lý wildcard.

## 35. Case study: từ CSV đến tham số ByPropertyName

Giả sử một file CSV chứa hai cột `Name` và `Count`. Ta dùng chuỗi minh họa **trong bộ nhớ**, không ghi file:

```powershell
$csv = @'
Name,Count
Keyboard,2
Mouse,4
'@

$rows = $csv | ConvertFrom-Csv
$rows | Get-Member -MemberType NoteProperty
```

Đầu vào có tên property đúng với `Show-InventoryItem` ở mục 18. Nhưng `Count` từ CSV thường là **chuỗi**, trong khi hàm nhận `[int]`. Một số giá trị có thể được binder chuyển đổi; tốt hơn kiểm tra tường minh:

```powershell
$validated = $rows | ForEach-Object {
    $countNumber = 0
    if (-not [int]::TryParse($_.Count, [ref]$countNumber)) {
        throw "Count không hợp lệ cho $($_.Name)"
    }
    if ($countNumber -lt 0) {
        throw "Count không được âm cho $($_.Name)"
    }

    [pscustomobject]@{
        Name  = $_.Name
        Count = $countNumber
    }
}

$validated | Show-InventoryItem
```

Từng `PSCustomObject` được tạo lại với `Name` chuỗi và `Count` số nguyên. Khi đi tới `Show-InventoryItem`, binder nhận đúng property và kiểu đã kiểm tra.

Đây là lợi ích lớn của pipeline đối tượng: một bước **parse/validate schema** có thể tách riêng với bước **thực hiện nghiệp vụ**. Với một ứng dụng thật, còn cần quy tắc cho cột thiếu, trùng tên, dòng trống và giới hạn số lượng record.

## 36. Case study: đổi tên property trước khi binding

Giả sử cmdlet/hàm nhận tham số tên `-LiteralPath`:

```powershell
function Show-LiteralPath {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $LiteralPath
    )

    process {
        "Path=<$LiteralPath>"
    }
}
```

Object `FileInfo` thường có property `FullName`, **không tự đồng nghĩa** với `LiteralPath`. Có thể map tên property tường minh:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Select-Object @{
        Name       = 'LiteralPath'
        Expression = { $_.FullName }
    } |
    Show-LiteralPath
```

`Select-Object` tạo object mới có property `LiteralPath`; binder có thể map property đó vào `-LiteralPath` theo tên. Hàm chỉ in thông tin, **không sửa file**.

Nếu tên property không chính xác hoặc giá trị không đúng kiểu, sẽ không có phép ánh xạ mong muốn; dùng `Get-Member` để kiểm tra sau bước `Select-Object`:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Select-Object @{
        Name = 'LiteralPath'
        Expression = { $_.FullName }
    } |
    Get-Member -MemberType NoteProperty
```

## 37. Case study: báo cáo tiến trình có kiểu rõ ràng

Ta muốn xem một vài process có tổng CPU time đã báo, không dừng process:

```powershell
$report = Get-Process |
    Where-Object { $null -ne $_.CPU } |
    Sort-Object -Property CPU -Descending |
    Select-Object -First 5 -Property ProcessName, Id, CPU

$report | Format-Table -AutoSize
```

`CPU` của `Get-Process` biểu diễn thông tin thời gian CPU tích lũy theo hợp đồng của loại object/runtime, **không phải tỷ lệ sử dụng CPU tức thời dạng phần trăm**. Quyền truy cập một số process và sự tồn tại của property có thể khác trên các hệ điều hành; bài báo cáo cần kiểm tra dữ liệu thiếu.

Nếu cần xuất báo cáo cho chương trình khác:

```powershell
$report | ConvertTo-Json -Depth 3
```

Không đưa `Format-Table` vào trước `ConvertTo-Json`. Tách hai đường output **hiển thị** và **machine-readable** giúp tránh biến dữ liệu thành đối tượng format.

## 38. Case study: đưa dữ liệu dạng bảng vào hàm có đầu vào typed

Trong Bash, một bảng TSV thường cần công cụ parse cột. Trong PowerShell, ta có thể biến mỗi record thành object trước:

```powershell
$data = @(
    [pscustomobject]@{ HostName = 'web-01'; Port = 8080; Enabled = $true }
    [pscustomobject]@{ HostName = 'web-02'; Port = 8081; Enabled = $false }
)

$data |
    Where-Object { $_.Enabled -eq $true } |
    Select-Object HostName, Port |
    ConvertTo-Json -Depth 3
```

Ở đây `Enabled` vẫn là Boolean và `Port` vẫn là số, không phải cột văn bản. Nếu nguồn thật đến từ CSV, hai property đó thường cần **parse** lại kiểu trước khi lọc hoặc gọi API.

Không dùng `Invoke-Expression` để tạo object từ chuỗi dữ liệu: nó có thể **thực thi mã tùy ý**. Với input bên ngoài, dùng parser CSV/JSON phù hợp, schema validation và giới hạn nguồn tin cậy.

## 39. Hiệu năng và cách pipeline xử lý nhiều bản ghi

Một số bộ lọc như `Where-Object` và phép chiếu như `ForEach-Object` thường có thể xử lý **từng object khi nó xuất hiện**, giảm nhu cầu giữ toàn bộ dữ liệu trong một mảng lớn.

Ngược lại:

- `Sort-Object` thường cần thu thập dữ liệu đầu vào để sắp xếp.
- `Group-Object` cần duy trì thông tin nhóm.
- `Measure-Object` có thể tổng hợp thống kê mà không cần xuất lại mọi object, nhưng kết quả thường chỉ hoàn chỉnh khi đã nhận đủ dữ liệu.
- `Select-Object -First N` có thể ngừng upstream trước khi các tác dụng phụ dự định của upstream hoàn tất.

Không coi `Get-Content file | ForEach-Object {...}` là giải pháp mặc định cho **file nhị phân lớn**: `Get-Content` đọc theo quy tắc text/encoding và có thể tạo nhiều object. Cần API streaming byte khi làm việc với dữ liệu nhị phân.

Khi xây pipeline cho hàng triệu record, nên xác định **bộ nhớ, số object cần materialize, thứ tự xử lý và chính sách khi một record lỗi**. Việc đọc code ngắn không đảm bảo pipeline dùng ít tài nguyên hay không có trạng thái ẩn.

## 40. Checklist chẩn đoán khi pipeline cho kết quả sai

Khi lệnh `A | B` không mang lại kết quả mong muốn:

1. **Xác định runtime:** Windows PowerShell 5.1 hay PowerShell 7+? Có module nào khác theo OS?
2. **Kiểm tra đối tượng ở giữa pipeline:** chèn `Get-Member` để xác định kiểu và property, không dựa vào cột hiển thị.
3. **Kiểm tra stream:** success output, error stream hay native stdout?
4. **Kiểm tra format:** có `Format-Table`/`Format-List` trước bước cần object nghiệp vụ không?
5. **Kiểm tra enumeration:** object là array, phần tử, `$null` hay collection lồng nhau?
6. **Kiểm tra schema:** property `Name`, `FullName`, `LiteralPath` có đúng tên; `-ExpandProperty` đã thay đổi output chưa?
7. **Kiểm tra kiểu:** `Int32`, `String`, Boolean, DateTime? Đã parse CSV/JSON đúng chưa?
8. **Kiểm tra metadata:** `Get-Help -Parameter` cho biết ByValue hay ByPropertyName, parameter set nào?
9. **Kiểm tra alias và type conversion:** nhiều cách binding có mơ hồ không?
10. **Kiểm tra tham số trực tiếp:** `-Name ...` có đang tranh chấp với input pipeline không?
11. **Kiểm tra `begin/process/end`:** tham số có khai báo `ValueFromPipeline` hoặc ByPropertyName không?
12. **Kiểm tra lỗi:** `-ErrorAction SilentlyContinue` có che lỗi, hoặc có record lỗi chưa xử lý không?
13. **Kiểm tra native exit:** `$LASTEXITCODE` đã được lưu đúng lúc chưa?
14. **Kiểm tra side effect:** cmdlet cuối có sửa file, process, service? Đã kiểm tra phạm vi và `-WhatIf`?
15. **Dùng dữ liệu thử:** chỉ trace/bắt lỗi với object không chứa bí mật, không chạy thao tác nguy hiểm.

Ví dụ tách từng bước:

```powershell
$source = Get-Process | Select-Object -First 3
$source | Get-Member

$selected = $source | Select-Object ProcessName, Id
$selected | Get-Member -MemberType NoteProperty
$selected | ConvertTo-Json -Depth 3
```

Các bước này chỉ đọc. **Kiểm tra kiểu trước và sau phép biến đổi** thường giúp tìm nơi schema bị thay đổi nhanh hơn việc đoán từ kết quả format.

## 41. Ma trận kiểm thử parameter binding

Giả sử thử các advanced functions từ những mục trước:

| Input | Function | Kỳ vọng |
| --- | --- | --- |
| `'alpha'` | `Add-Label` | Bind ByValue, sinh `item: alpha` |
| `'beta'` | `Add-Label` | Bind ByValue, sinh `item: beta` |
| Object `{Name='A';Count=2}` | `Show-InventoryItem` | Bind `Name` và `Count` bằng property |
| Object chỉ có `ProductName` | `Show-InventoryItem` | `Name` không tự được ánh xạ |
| Object `{UserName='Linh'}` | `Show-UserLabel` | Bind `Name` qua alias `UserName` |
| Số `10` | `Show-Double` | Bind trực tiếp `Int32` |
| Chuỗi `'10'` | `Show-Double` | Có thể chuyển thành `Int32` |
| Chuỗi `'abc'` | `Show-Double` | Lỗi chuyển kiểu, không coi là `0` |
| CSV `Count='2'` | `Show-InventoryItem` | Cần parse/validate nguồn trước nghiệp vụ |
| Object sau `Select-Object Name` | Hàm nhận property `Name` | Property vẫn tồn tại |
| Giá trị sau `-ExpandProperty Name` | Hàm nhận property `Name` | Đầu vào là chuỗi, không còn schema ấy |
| Object sau `Format-Table` | Hàm nhận record gốc | Không kỳ vọng nhận record như trước format |
| Native stdout dạng dòng | Hàm nhận typed object | Cần parser có schema |

Với mỗi trường hợp, không chỉ kiểm tra giá trị hiển thị mà phải xác minh **type, output object, error stream và việc không có tác dụng phụ**.

## 42. Khác biệt Windows PowerShell 5.1 và PowerShell 7+

Các khái niệm **object pipeline, ByValue/ByPropertyName, advanced function, `Get-Member` và `Get-Help`** tồn tại trong cả hai dòng PowerShell. Nhưng không nên suy ra mọi ví dụ native hoặc module có hành vi giống nhau.

| Lĩnh vực | Cần xác minh |
| --- | --- |
| Cmdlet/module | Có sẵn trên runtime/OS và có trả cùng loại object không? |
| Native argument passing | Quoting, chuỗi rỗng và danh sách đối số |
| Native stdout/stderr | Encoding, redirection và phân loại lỗi |
| `ForEach-Object -Parallel` | Có trong PowerShell 7+ phù hợp, không phải PS 5.1 mặc định |
| File output | Encoding mặc định của `Out-File`/`Export-Csv` |
| `Get-Process` | Thuộc tính và quyền đọc process phụ thuộc hệ điều hành |
| Help/module | Đúng phiên bản help và module đang được sử dụng? |

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

Khi chênh lệch xảy ra ở CI, IDE hoặc service, phải kiểm tra **đúng process đang chạy tác vụ**, không suy ra từ terminal cá nhân.

## 43. Thiết kế hợp đồng pipeline cho module tái sử dụng

Một advanced function dùng trong dự án nên công bố rõ:

- **Input type/schema:** nhận object nguyên vẹn hay những property cụ thể? Property nào bắt buộc?
- **Kiểu dữ liệu:** `Count` là `Int32`, `Name` là string, `Enabled` là Boolean — hay phải parse từ text?
- **Pipeline binding:** tham số nào `ValueFromPipeline`, tham số nào `ValueFromPipelineByPropertyName`?
- **Output type/schema:** loại object nào được phát sau mỗi record? Có giữ thứ tự không?
- **Lỗi:** record sai được bỏ qua, phát non-terminating error hay dừng bằng terminating error?
- **Tác dụng phụ:** có ghi file, dừng process, gọi mạng không? Có `ShouldProcess`/`-WhatIf` khi phù hợp?
- **Streaming:** xử lý từng record hay giữ toàn bộ input trong bộ nhớ?
- **Native boundaries:** khi nào đổi sang JSON/CSV/text/argv; encoding/exit status được xử lý ra sao?
- **Runtime:** hỗ trợ Windows PowerShell 5.1, PowerShell 7+ hay giới hạn nền tảng cụ thể?

Tên hàm cũng nên nói đúng ý định. `ConvertTo-ValidatedRecord` gợi ý thao tác biến đổi/kiểm tra không gây tác dụng phụ; các hàm `Set-...`, `Remove-...` hoặc `Stop-...` nên được xem là có thể thay đổi trạng thái. Giữ đúng convention và viết help cho tham số pipeline là cách giúp người dùng phát hiện rủi ro trước khi ghép lệnh.

**Quy tắc thiết kế:** dùng **property và type** để biểu diễn dữ liệu, **parameter** để công bố hợp đồng gọi và **stream** để phân biệt kết quả với lỗi. Không dùng chuỗi format của terminal làm giao thức ngầm giữa các bước.

## 44. Bài tập thực hành

**Bài 1 — Khái niệm.** Giải thích sự khác nhau giữa `ps ... | grep ...` trong Bash và `Get-Process | Where-Object` trong PowerShell. Ở đoạn nào PowerShell còn giữ object .NET?

**Bài 2 — Success stream.** Truyền `42`, `'hello'` và một `PSCustomObject` vào `Get-Member`. Vì sao output không cùng kiểu?

**Bài 3 — Không đoán từ màn hình.** Dùng `Get-Process | Select-Object -First 1 | Get-Member` để tìm property không nhất thiết hiển thị mặc định. Giải thích sự khác biệt giữa **member** và **cột hiển thị**.

**Bài 4 — Where-Object.** Tạo ba record có `Score` là các số nguyên. Lọc `Score -ge 80` và xác minh record giữ nguyên những property trước lọc.

**Bài 5 — Select-Object.** Chỉ chọn `Name` và `Score` từ record, sau đó tạo property tính toán `Passed`. Kiểm tra kiểu `Passed` bằng `Get-Member`.

**Bài 6 — ExpandProperty.** So sánh `Select-Object -Property Name` với `-ExpandProperty Name`. Lệnh nào còn phát object có property `Name`?

**Bài 7 — ForEach-Object.** Viết phép biến đổi tăng `Count` thêm 1 cho từng record, phát `PSCustomObject` mới và không sửa nguồn.

**Bài 8 — Sort/Group/Measure.** Sắp xếp theo `Score`, nhóm theo đạt/chưa đạt, tính trung bình. Nêu loại object đầu ra của mỗi cmdlet.

**Bài 9 — Format ở cuối.** Giải thích vì sao `Get-Process | Format-Table | Export-Csv` không phải cách xuất các property tiến trình. Viết pipeline đúng.

**Bài 10 — JSON.** Tạo hai record, chuyển bằng `ConvertTo-Json` rồi đọc lại bằng `ConvertFrom-Json`. Xác định khi nào là chuỗi, khi nào là object.

**Bài 11 — CSV và kiểu.** Dùng `ConvertFrom-Csv` có cột `Score=91`. Vì sao phải kiểm tra kiểu trước khi làm phép tính số học hoặc so sánh?

**Bài 12 — Array enumeration.** Viết function phát `@(1,2,3)`, quan sát ba phần tử pipeline. Dùng unary comma để minh họa trường hợp muốn phát collection như một object.

**Bài 13 — Output streams.** Tạo function `Write-Output` một số và `Write-Warning` một dòng. Kiểm tra object nào tới `ForEach-Object` qua `|`.

**Bài 14 — Error stream.** Dùng `Write-Error` trong function test không có tác dụng phụ. Vì sao một lỗi in trên màn hình không tự biến thành record cùng schema với output bình thường?

**Bài 15 — Native boundary.** Dùng `git status --short` trong repo thử nghiệm nếu đã cài Git, hoặc lấy một native command chỉ đọc khác. Kiểm tra đầu ra thành chuỗi và nêu yêu cầu parse nếu muốn tạo property.

**Bài 16 — ByValue.** Chạy `'a','b' | Add-Label`. Nêu lý do PowerShell có thể bind input vào `[string]$Text`.

**Bài 17 — ByPropertyName.** Tạo object có `Name` và `Count` rồi truyền vào `Show-InventoryItem`. Vì sao không cần viết `-Name ... -Count ...` cho từng record?

**Bài 18 — Sai tên property.** Đổi `Name` thành `ProductName`. Hãy thử và giải thích khác biệt; sửa schema bằng `Select-Object` hoặc thêm alias có chủ đích.

**Bài 19 — Alias parameter.** Tạo object `UserName='Linh'` và truyền vào `Show-UserLabel`. Giải thích điều kiện khiến property alias được bind.

**Bài 20 — Kiểu và chuyển đổi.** Đưa `10`, `'10'` và `'abc'` vào `Show-Double`. Phân biệt trường hợp khớp kiểu, có thể chuyển kiểu và lỗi.

**Bài 21 — Metadata.** Dùng `Get-Help -Parameter` và metadata `Get-Command` để biết tham số nào hỗ trợ ByValue hoặc ByPropertyName. Nếu có nhiều parameter sets, hãy trình bày khác biệt.

**Bài 22 — Trace.** Dùng `Trace-Command -Name ParameterBinding` với object giả không nhạy cảm và `Show-InventoryItem`. Vì sao không nên bật trace trên dữ liệu chứa secret?

**Bài 23 — Advanced function.** Viết một hàm nhận `[Parameter(ValueFromPipeline = $true)]` và trả `PSCustomObject` gồm input gốc cộng một nhãn. Thử truyền ba giá trị.

**Bài 24 — begin/process/end.** Đếm số input trong `begin`/`process` và viết tổng số bằng `Write-Verbose` tại `end`. Vì sao verbose output không nên trộn vào object stream nghiệp vụ?

**Bài 25 — Parameter sets.** Tạo hàm cho phép `-Name` **hoặc** `-Id`. Thử cố truyền cả hai và giải thích lỗi binding.

**Bài 26 — Validation.** Viết function nhận property `Name` không được rỗng. Phân biệt một value rỗng với object không có property.

**Bài 27 — ErrorAction.** So sánh `Get-Item` với `-ErrorAction SilentlyContinue` và `-ErrorAction Stop` trong `try/catch` khi đường dẫn thử không tồn tại. Nêu cách CI cần báo lỗi.

**Bài 28 — Native exit.** Sau một native command chỉ đọc, lưu `$LASTEXITCODE` rồi kiểm tra. Vì sao đọc `$?` sau vài lệnh PowerShell khác chưa chắc cho thông tin cần thiết?

**Bài 29 — WhatIf.** Tạo advanced function có `SupportsShouldProcess` nhưng chỉ in kết quả. Thử `-WhatIf` và xác nhận nó không có tác dụng phụ. Nêu nguy cơ khi code thật bỏ qua `ShouldProcess`.

**Bài 30 — Pipeline có thể thay đổi hệ thống.** Giải thích cách `Get-Process | Stop-Process` liên kết `Process` object và những bước xem trước cần có. **Không dừng process thật** trong bài tập.

**Bài 31 — Đường dẫn literal.** Dùng `Get-ChildItem` tạo danh sách các file thử rồi in `FullName`. Vì sao file tên có `[` hoặc `]` phù hợp với `-LiteralPath` hơn `-Path`?

**Bài 32 — Ánh xạ property.** Tạo object `FullName='C:\Demo\a.txt'`. Viết phép chiếu thành `LiteralPath` rồi truyền vào function `Show-LiteralPath`, chỉ in giá trị.

**Bài 33 — CSV tới hàm.** Dùng dữ liệu CSV giả `Name,Count`; parse `Count` thành số nguyên, từ chối `abc` và số âm, sau đó bind bằng ByPropertyName.

**Bài 34 — Báo cáo process.** Chọn một vài process, lọc/sắp xếp, chọn property rồi xuất JSON. Giải thích vì sao không đặt `Format-Table` trước JSON.

**Bài 35 — Kiểm thử tổng hợp.** Thiết kế một function nhận các object bản ghi từ pipeline, có tham số cấu hình chung, validate từng record, phát success objects, ghi lỗi rõ, hỗ trợ xem trước nếu có thay đổi. Viết bảng test cho type hợp lệ, property thiếu, CSV chuỗi, lỗi parse, pipeline rỗng, nhiều record và native command.

## 45. Ghi nhớ

- **Pipeline PowerShell giữa cmdlet/function có thể chuyển object .NET**, không chỉ text; nhưng khi qua native executable cần hiểu ranh giới text/byte và encoding.
- **Success stream khác error, warning, verbose, debug và information streams**. Một thông báo hiện trên màn hình chưa chắc là một record được truyền qua `|`.
- **`Get-Member`, `Get-Help` và `Get-Command`** giúp xác định type, property, parameter sets và khả năng nhận pipeline input trước khi nối lệnh.
- **`Where-Object` lọc, `Select-Object` tạo schema mới, `ForEach-Object` biến đổi**, còn `Sort-Object`/`Group-Object`/`Measure-Object` tổng hợp hoặc sắp xếp theo hợp đồng riêng.
- **`Select-Object -ExpandProperty` phát giá trị property**, có thể làm mất schema object trước đó; không xem nó như `Select-Object -Property`.
- **`Format-Table`/`Format-List` nên ở cuối luồng hiển thị**, không đặt trước `Export-Csv` hoặc `ConvertTo-Json` khi cần dữ liệu nghiệp vụ.
- **ByValue (`ValueFromPipeline`) bind cả object**, còn **ByPropertyName (`ValueFromPipelineByPropertyName`) bind property trùng tên hoặc alias** với tham số.
- **Parameter binding còn phụ thuộc type conversion, tham số truyền tường minh và parameter sets**. Không thiết kế API dựa trên việc PowerShell luôn đoán được ý định.
- **Advanced function dùng `[CmdletBinding()]`, `param` và `begin/process/end`** để công bố hợp đồng pipeline; validation cần áp dụng rõ với mỗi record.
- **`Write-Error` và `throw` khác nhau**, cũng như `$?` và `$LASTEXITCODE`; không để lỗi bị ẩn hoặc mất trước khi runner/CI kiểm tra.
- **`-WhatIf` chỉ bảo vệ những hành động thực sự đi qua `ShouldProcess`**. Pipeline có thể gửi object tới cmdlet xóa/dừng, nên phải kiểm tra phạm vi và quyền trước.
- **CSV/JSON có thể thay đổi kiểu dữ liệu**. Parse và validate schema trước khi bind tham số typed, nhất là dữ liệu từ nguồn ngoài.
- **Kiểm thử object, property, type, error stream, output schema và side effects** trên đúng phiên bản PowerShell/OS mà công cụ sẽ chạy.

Hiểu **pipeline đối tượng và liên kết tham số** giúp bạn viết các lệnh PowerShell vừa ngắn vừa có cấu trúc, nhưng quan trọng hơn là **dễ lý giải dữ liệu nào được chuyển đi, tham số nào nhận nó, và liệu bước kế tiếp có thể gây tác dụng phụ hay không**. Đó là nền tảng để chuyển từ thao tác terminal thủ công sang script và module tự động hóa an toàn, dễ kiểm tra.
