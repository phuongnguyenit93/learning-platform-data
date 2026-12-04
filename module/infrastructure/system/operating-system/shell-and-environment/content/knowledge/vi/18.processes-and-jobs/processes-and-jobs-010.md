# Job, runspace và tiến trình trong PowerShell

Trong PowerShell, một công việc có thể chạy **đồng bộ trong phiên hiện tại**, chạy dưới dạng **background job**, chạy trên **runspace/thread** trong cùng process, hoặc là một **tiến trình hệ điều hành (OS process)** khác. Chúng không chỉ khác tên lệnh: chúng khác về môi trường thực thi, cách truyền tham số, bộ nhớ, lỗi, cách nhận output và trách nhiệm dọn dẹp.

Ví dụ:

~~~powershell
# Lệnh đồng bộ:
Get-Date

# Công việc được quản lý bằng PowerShell Job:
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    [pscustomobject]@{ Task = 'demo'; Ok = $true }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
$result
~~~

`Start-Job` trả về một **đối tượng quản lý job**, không trả ngay kết quả do script block tạo ra. Bạn phải chủ động **đợi**, **nhận output/error**, **xác nhận thành công nghiệp vụ** và **dọn job**.

Bài **“Job, runspace và tiến trình trong PowerShell”** thuộc chương **Tiến trình và tác vụ** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Chủ đề kết nối quản lý process, shell, biến môi trường, đường dẫn, luồng vào/ra, pipeline và mã thoát với các thao tác chạy đồng thời. Phần cuối đối chiếu Bash `&`/`wait` để phân biệt đúng các môi trường khi tự động hóa.

> **Phạm vi:** Nội dung chính dành cho PowerShell 7+ và nêu rõ những tính năng không có mặc định trong Windows PowerShell 5.1. Các ví dụ job chỉ chạy dữ liệu học tập, không dùng để xóa, dừng hay sửa các process khác trên máy. **Local job không phải scheduler bền vững**: không giả định job và output sẽ còn sau khi phiên PowerShell kết thúc.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt **job object**, **runspace**, **thread** và **OS process/PID**.
- Chọn đúng `Start-Job`, `Start-ThreadJob`, `ForEach-Object -Parallel` hoặc `Start-Process`.
- Dùng `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job` và `Remove-Job` theo đúng vòng đời.
- Phân biệt `Job.State = Completed` với thành công của thao tác bên trong.
- Truyền dữ liệu vào job bằng `-ArgumentList` và `$using:`; không dựa vào biến ở caller tự được sửa.
- Hiểu serialization của background process job và cách thread job chia sẻ process memory.
- Giới hạn concurrency, thu kết quả có ID và không dựa vào thứ tự hoàn tất.
- Kiểm tra mã thoát của native executable bằng `$LASTEXITCODE` ở đúng môi trường thực thi.
- Chẩn đoán lỗi module, working directory, dữ liệu bị consume, timeout và cleanup.
- Thiết kế một workflow kiểm tra tệp an toàn với output có cấu trúc và xử lý lỗi.
- Hiểu khác biệt của PowerShell 5.1 với 7+, và của PowerShell jobs với Bash background commands.

## 2. Bốn khái niệm không được nhầm lẫn

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Process** | Đơn vị OS quản lý; có PID và vùng nhớ riêng | `pwsh.exe`, `git.exe` |
| **Thread** | Luồng thực thi bên trong một process | Worker thread thực thi tác vụ |
| **Runspace** | Môi trường thực thi của PowerShell engine, với state/pipeline riêng | Runspace worker trong `-Parallel` |
| **Job** | Abstraction PowerShell quản lý công việc bất đồng bộ và các stream | Đối tượng từ `Start-Job` |

Một job **không bắt buộc** là một process. `Start-Job` local thông thường khởi chạy PowerShell process con. `Start-ThreadJob` thường dùng một thread/runspace trong **cùng process**. `ForEach-Object -Parallel` sử dụng runspace workers; thêm `-AsJob` mới trả job object để điều phối.

**Runspace không phải một PID**. Nhiều runspace có thể ở cùng process mà không mặc nhiên có chung PowerShell variables/scope. Ngược lại, nhiều worker trong cùng process có thể cùng nhìn thấy object .NET được chia sẻ bằng tham chiếu, dẫn tới yêu cầu thread safety.

~~~mermaid
flowchart TD
    A["Phiên PowerShell gọi"] --> B["Chạy đồng bộ"]
    A --> C["Start-Job"]
    A --> D["Start-ThreadJob"]
    A --> E["ForEach-Object -Parallel"]
    A --> F["Start-Process"]
    C --> G["PowerShell process con"]
    D --> H["Thread / runspace cùng process"]
    E --> H
    F --> I["OS process được tạo"]
    C --> J["Job object và stream output"]
    D --> J
    E --> K["Có thể tạo Job với -AsJob"]
    F --> L["Process object với -PassThru"]
~~~

## 3. Chạy đồng bộ, bất đồng bộ và song song

Một pipeline thông thường thực thi theo ngữ nghĩa đồng bộ của lệnh:

~~~powershell
Write-Output 'Before'
Start-Sleep -Seconds 1
Write-Output 'After'
~~~

Với background job, phiên gọi có thể tiếp tục:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job finished'
}

Write-Output 'Caller có thể làm việc khác'
~~~

- **Đồng bộ:** caller đợi công việc tại điểm gọi.
- **Bất đồng bộ:** caller có thể tiếp tục và đợi/nhận kết quả sau.
- **Song song:** nhiều tác vụ có thể thực thi đồng thời, phụ thuộc tài nguyên và lập lịch.
- **Concurrency:** nhiều tác vụ có thể cùng tiến triển; không đồng nghĩa chắc chắn tăng tốc.

Tạo quá nhiều job cho những phép tính rất nhỏ có thể chậm hơn chạy tuần tự vì khởi động process/runspace và truyền dữ liệu có chi phí.

## 4. Bảng chọn cơ chế

| Mục tiêu | Lựa chọn thường phù hợp | Điểm phải kiểm soát |
| --- | --- | --- |
| Chạy lệnh đơn giản và nhận ngay dữ liệu | Gọi trực tiếp trong phiên | Quoting và mã lỗi |
| Chạy PowerShell nền có cách ly process | `Start-Job` | Startup cost, serialization, Receive-Job |
| Tác vụ nhẹ và có module hỗ trợ | `Start-ThreadJob` | Runspace, shared memory, thread safety |
| Xử lý hàng loạt phần tử độc lập trên PowerShell 7+ | `ForEach-Object -Parallel` | `ThrottleLimit`, output order |
| Muốn quản lý tác vụ parallel như Job | `ForEach-Object -Parallel -AsJob` | Wait/Receive/Remove |
| Khởi chạy executable khác và theo dõi PID | `Start-Process -PassThru` | ExitCode, output redirect |
| Chạy native CLI và cần exit code ngay | `& executable args` | `$LASTEXITCODE` |
| Công việc phải tồn tại lâu sau phiên | Scheduler/service/orchestrator | Persistent state, retry, logs |

Không dùng `Start-Process` thay cho `Start-Job` chỉ vì cả hai đều chạy “nền”: **process object khác job object** và không dùng cùng API nhận output.

## 5. Kiểm tra phiên PowerShell và tính năng khả dụng

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PID

Get-Command Start-Job -ErrorAction SilentlyContinue
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue
(Get-Command ForEach-Object).Parameters.ContainsKey('Parallel')
~~~

- `$PID` nhận diện OS process của PowerShell đang chạy, **không** phải ID runspace.
- `Start-Job` là lệnh job phổ biến trong Windows PowerShell và PowerShell hiện đại.
- `Start-ThreadJob` thường có sẵn cùng PowerShell 7, thông qua module `Microsoft.PowerShell.ThreadJob`; Windows PowerShell 5.1 không mặc định luôn có module này.
- `ForEach-Object -Parallel` có trong PowerShell 7+, không có mặc định trong 5.1.

Với automation chạy nhiều phiên bản, **kiểm tra tính năng và interpreter trước** thay vì dùng thử `-Parallel` rồi mới xử lý “parameter not found”.

## 6. Tạo local background job với `Start-Job`

~~~powershell
$job = Start-Job -Name 'demo-check' -ScriptBlock {
    Start-Sleep -Milliseconds 300

    [pscustomobject]@{
        TaskId = 'demo-check'
        Ok = $true
        Value = 42
    }
}

$job | Select-Object Id, Name, State, HasMoreData
~~~

`Start-Job` trả **job object**, không phải object `TaskId/Ok/Value` từ thân script block.

| Thuộc tính job | Ý nghĩa |
| --- | --- |
| `Id` | ID do job subsystem quản lý; **không phải process PID** |
| `Name` | Tên để người vận hành nhận diện |
| `State` | Trạng thái vòng đời hiện tại |
| `HasMoreData` | Có dữ liệu còn chờ nhận qua job mechanism |
| `ChildJobs` | Các job con nếu loại job có |
| `PSJobTypeName` | Kiểu job như background hoặc thread job |

Không viết script quan trọng dựa vào một `Id` cố định; job ID không phải định danh toàn hệ thống bền vững qua các phiên.

## 7. Những trạng thái job thường gặp

| State | Giải thích |
| --- | --- |
| `NotStarted` | Chưa bắt đầu theo cơ chế job |
| `Running` | Đang chạy |
| `Completed` | Công việc đã kết thúc theo job lifecycle |
| `Failed` | Job gặp lỗi theo quy tắc job implementation |
| `Stopped` | Đã bị dừng |
| `Blocked` | Chờ một điều kiện/tình huống chặn |
| `Disconnected` | Mất kết nối, thường trong một số kịch bản remote |

Các loại job không nhất thiết hỗ trợ mọi trạng thái giống nhau.

**Quan trọng:** `Completed` không chứng minh tất cả câu lệnh trong job trả status 0, output đúng schema hoặc file đã được ghi thành công.

Một command native có thể thất bại mà job vẫn chạy tới cuối:

~~~powershell
$job = Start-Job -ScriptBlock {
    & cmd.exe /c exit 7
    'Bước tiếp theo đã chạy'
}
~~~

Ví dụ `cmd.exe` dành cho Windows. Đừng dựa vào `State` duy nhất để suy ra exit code 7; hãy nhận và trả một object kết quả rõ ràng.

## 8. Quan sát với `Get-Job`

~~~powershell
Get-Job | Select-Object Id, Name, State, HasMoreData
~~~

Nếu chỉ cần công việc vừa tạo:

~~~powershell
$job | Select-Object Id, Name, State, HasMoreData
~~~

Một tên job có thể bị dùng lại:

~~~powershell
Get-Job -Name 'demo-check' -ErrorAction SilentlyContinue
~~~

Do đó trong code, nên **giữ object `$job`**. Đừng dùng `Get-Job | Stop-Job` để dừng toàn bộ job trong phiên khi chỉ sở hữu một tác vụ.

Một số job tạo parent/child jobs:

~~~powershell
$job.ChildJobs | Select-Object Id, State, HasMoreData
~~~

Có thể cần kiểm tra child jobs để phân tích lỗi chi tiết.

## 9. `Wait-Job` không tự nhận output

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 100
    42
}

Wait-Job -Job $job | Out-Null
~~~

Đợi job không có nghĩa số 42 đã được đưa ra caller. Bước nhận dữ liệu:

~~~powershell
$result = Receive-Job -Job $job
Write-Output "Result=$result"

Remove-Job -Job $job
~~~

Vòng đời cơ bản:

1. **Start** — tạo công việc và lưu job object.
2. **Wait/observe** — đợi hoặc làm việc khác rồi xem trạng thái.
3. **Receive** — thu các luồng output/error.
4. **Validate** — kiểm tra business result và mã lỗi.
5. **Remove** — dọn job do mình tạo.

Với trường hợp đơn giản:

~~~powershell
$job = Start-Job -ScriptBlock { 'ready' }
$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

`-Wait` hữu ích, nhưng với thao tác có thể treo, hãy có deadline thay vì đợi mãi.

## 10. `Receive-Job` và bộ đệm dữ liệu

~~~powershell
$first = Receive-Job -Job $job
$second = Receive-Job -Job $job
~~~

Thông thường, `Receive-Job` **consume dữ liệu đã nhận**. Nếu không có output mới, `$second` có thể rỗng dù `$first` trước đó có dữ liệu.

Nếu có nhu cầu nhận lại dữ liệu mà job type hỗ trợ:

~~~powershell
$copy = Receive-Job -Job $job -Keep
~~~

`-Keep` giữ dữ liệu lại theo cơ chế job, nhưng có thể giữ nhiều object trong bộ nhớ. Khi output lớn, nên thu vào biến/file của caller hoặc một hệ thống lưu trữ có giới hạn thay vì giữ mọi thứ mãi trong job.

Để xử lý lại nhiều lần:

~~~powershell
$job = Start-Job -ScriptBlock { 1, 2, 3 }
Wait-Job -Job $job | Out-Null

$values = @(Receive-Job -Job $job)
Remove-Job -Job $job

$values | Measure-Object
~~~

## 11. Các luồng của PowerShell job

PowerShell có nhiều stream:

| Stream | Mục đích | Cách tạo điển hình |
| --- | --- | --- |
| Success | Dữ liệu kết quả | `Write-Output` hoặc object được emit |
| Error | Chẩn đoán lỗi | `Write-Error`, `throw` |
| Warning | Cảnh báo | `Write-Warning` |
| Verbose | Thông tin chi tiết | `Write-Verbose` |
| Debug | Chẩn đoán debug | `Write-Debug` |
| Information | Thông điệp information | `Write-Information` |
| Progress | Tiến độ | `Write-Progress` |

`Receive-Job` mang những stream của job về ngữ cảnh caller theo cơ chế PowerShell; **không phải mọi stream đều trở thành object trong biến `$result`**.

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Warning 'Chế độ thử nghiệm'
    [pscustomobject]@{ Ok = $true; Value = 42 }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

`$result` chứa success output; warning có thể được ghi ở warning stream. Không dùng một dòng warning như giá trị business.

## 12. `Completed` không đồng nghĩa mọi lệnh đã thành công

Một non-terminating error có thể không cắt ngang thân job:

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'Ví dụ lỗi không kết thúc'
    'Body continued'
}
~~~

Job có thể chuyển sang `Completed` và đồng thời giữ error records.

Một terminating error như:

~~~powershell
$job = Start-Job -ScriptBlock {
    throw 'Không thể tiếp tục'
}
~~~

thường khiến job hoặc child job báo thất bại. Nhưng không được xây bộ kiểm tra nghiệp vụ chỉ nhìn `State`: cần phân biệt **lỗi host/job**, **error stream** và **kết quả xử lý**.

Thay vì để caller đoán, job có thể phát:

~~~powershell
[pscustomobject]@{
    TaskId = 'check-001'
    Ok = $false
    ExitCode = 7
    ErrorMessage = 'Native command failed'
}
~~~

`ExitCode` là trường dữ liệu do workflow định nghĩa; với cmdlet PowerShell không có mã native thì có thể thay bằng mã nghiệp vụ và exception phù hợp.

## 13. Process job không trực tiếp sửa biến caller

~~~powershell
$count = 0

$job = Start-Job -ScriptBlock {
    $count = 100
    $count
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job

Write-Output "Caller count=$count"
Write-Output "Job result=$result"
~~~

Trong tình huống thông thường:

~~~text
Caller count=0
Job result=100
~~~

`Start-Job` local chạy trong môi trường PowerShell khác. Phép gán ở job không phải cập nhật biến cùng tên của caller. Không có cơ chế shared scalar state tự động qua process boundary.

Nếu muốn đưa kết quả về, dùng **job output**, file, IPC hoặc hợp đồng dữ liệu rõ ràng; đừng dựa vào tác dụng phụ trên biến của parent.

## 14. Truyền đối số bằng `-ArgumentList`

~~~powershell
$path = 'C:\Work\My Data\input.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)

    [pscustomobject]@{
        Path = $InputPath
        Exists = Test-Path -LiteralPath $InputPath
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Ưu điểm:

- `param(...)` cho biết input của job là gì.
- Chuỗi đường dẫn chứa dấu cách được truyền như **dữ liệu**, không nối thành mã PowerShell.
- `-LiteralPath` tránh diễn giải wildcard trong tên file.
- Kết quả object dễ kiểm tra và tổng hợp.

Không dùng `Invoke-Expression` hay `[ScriptBlock]::Create` trên chuỗi input không tin cậy chỉ để đưa path vào job.

## 15. `$using:`: đọc dữ liệu từ context ngoài

~~~powershell
$label = 'report-A'

$job = Start-Job -ScriptBlock {
    "Job label=$using:label"
}

Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

`$using:label` cho phép sử dụng giá trị caller trong script block được chạy ngoài ngữ cảnh thông thường. Nó **không tạo một liên kết hai chiều đến biến scalar**.

~~~powershell
$count = 10

$job = Start-Job -ScriptBlock {
    $copy = $using:count
    $copy += 1
    $copy
}

$value = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Caller vẫn có `$count = 10`; `$value` có thể là 11.

| Cơ chế | Khi nên dùng |
| --- | --- |
| `-ArgumentList` + `param` | Hợp đồng tham số dễ kiểm tra |
| `$using:variable` | Đọc giá trị từ caller trong script block hỗ trợ |
| Output object | Trả kết quả có schema từ job về caller |
| File/IPC | Dữ liệu lớn hoặc trao đổi nhiều lần/cần bền vững |

**Lưu ý:** Trong process job, dữ liệu có thể được serialize. Trong thread/runspace workers, object mutable có thể được truyền bằng reference. Không giả định hai cơ chế có cùng semantics khi sửa object.

## 16. Serialization: đầu ra của process job không còn là live object

Local `Start-Job` thông thường chạy trong **PowerShell process con**. Khi dữ liệu cần vượt qua ranh giới process, PowerShell dùng cơ chế **serialize/deserialize**.

Ví dụ:

~~~powershell
$job = Start-Job -ScriptBlock {
    Get-Process -Id $PID
}

$processInfo = @(Receive-Job -Job $job -Wait)
Remove-Job -Job $job

$processInfo | Select-Object ProcessName, Id
~~~

Caller nhận các property mô tả process, nhưng không nên mặc định đây là **live `System.Diagnostics.Process` object** với mọi method, handle và state giống lúc ở child. Nhiều đối tượng phức tạp có type name bắt đầu bằng `Deserialized.`, tùy loại.

### Cái gì truyền qua ranh giới tốt hơn?

| Loại dữ liệu | Khuyến nghị |
| --- | --- |
| String/number/boolean | Phù hợp để truyền |
| Array/object có property dữ liệu đơn giản | Phù hợp khi schema nhỏ và rõ |
| `[pscustomobject]` làm DTO | Phù hợp để trả kết quả |
| File stream/socket | Không giả định giữ nguyên live handle |
| Object kết nối DB/API | Mở/đóng trong job, truyền dữ liệu thuần |
| Custom object có methods đặc biệt | Có thể mất behavior khi deserialize |
| Credential/secret | Truyền tối thiểu, theo chính sách và cơ chế an toàn |

Một job tốt thường phát `[pscustomobject]@{ TaskId=...; Ok=...; Message=... }`, thay vì đưa cả session object của nhà cung cấp ra caller.

## 17. Function, module và profile không tự kế thừa hoàn toàn

Định nghĩa hàm tại caller:

~~~powershell
function Get-AppStatus { 'OK' }
~~~

không đồng nghĩa process job sau đây sẽ thấy hàm:

~~~powershell
$job = Start-Job -ScriptBlock {
    Get-AppStatus
}
~~~

Job chạy ở một **PowerShell execution environment khác**. Nó không tự được cấp mọi function/module/session state của phiên gọi.

### Cách nạp dependency nơi nó được sử dụng

~~~powershell
$module = 'MyTools'

$job = Start-Job -ArgumentList $module -ScriptBlock {
    param([string]$ModuleName)

    Import-Module -Name $ModuleName -ErrorAction Stop
    Get-AppStatus
}
~~~

Mẫu này chỉ hợp lệ khi module `MyTools` đáng tin cậy, có sẵn và export `Get-AppStatus`. Nếu dùng helper `.ps1`, job có thể dot-source file qua đường dẫn absolute đã được kiểm chứng.

### Khởi tạo trước thân job

`Start-Job` hỗ trợ những cơ chế chuẩn bị môi trường như `-InitializationScript` ở các phiên phù hợp. Nhưng init cũng là code có thể lỗi; đừng coi import thành công ở caller là chứng minh child job đã có dependency.

**Quy tắc:** Ghi rõ input, runtime, module và tool của mỗi job; không dựa vào profile người dùng hay trạng thái terminal trước đó.

## 18. Working directory và đường dẫn của job

Đường dẫn tương đối:

~~~powershell
Get-Content '.\config.json'
~~~

phụ thuộc **working directory** của context đang thực thi. Một script chạy từ thư mục khác, Task Scheduler hoặc PowerShell job có thể không có location bạn tưởng.

### Truyền đường dẫn tuyệt đối

~~~powershell
$configPath = (Resolve-Path -LiteralPath '.\config.json').ProviderPath

$job = Start-Job -ArgumentList $configPath -ScriptBlock {
    param([string]$Path)
    Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
}
~~~

`Resolve-Path` sẽ lỗi nếu file không tồn tại, vì thế caller nên kiểm tra và xử lý trước khi tạo job.

Nếu script muốn tham chiếu file nằm cùng thư mục với chính nó:

~~~powershell
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
~~~

rồi truyền `$configPath` vào job. Trong job script block, `$PSScriptRoot` không phải lúc nào cũng chỉ thư mục file script đã tạo job.

### `-WorkingDirectory`

Những phiên PowerShell hiện đại có thể hỗ trợ `Start-Job -WorkingDirectory`. Nếu cần tương thích Windows PowerShell 5.1, **kiểm tra tham số thực tế** qua `Get-Command Start-Job`; đừng coi mọi phiên đều hỗ trợ như nhau.

## 19. `Start-ThreadJob`: chạy trên thread trong cùng process

Nếu môi trường có lệnh:

~~~powershell
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue
~~~

bạn có thể tạo thread job:

~~~powershell
$job = Start-ThreadJob -ScriptBlock {
    Start-Sleep -Milliseconds 100
    [pscustomobject]@{
        Value = 21 * 2
        WorkerPid = $PID
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job
~~~

Thread job sử dụng thread/runspace trong **cùng process**, thường tránh một phần overhead của việc tạo `pwsh.exe` mới.

Nhưng nó không đơn giản là “một function chạy nền”:

- Có execution context/runspace riêng; không mặc nhiên thấy mọi biến/hàm trong scope caller.
- Object .NET truyền bằng tham chiếu có thể nằm trong **shared memory**.
- Cập nhật cùng object từ nhiều thread phải được **đồng bộ**.
- Một lỗi nghiêm trọng trong cùng process có thể ảnh hưởng toàn bộ host.
- Thứ tự output và hoàn tất không được bảo đảm giống thứ tự bắt đầu.

| Khía cạnh | `Start-Job` | `Start-ThreadJob` |
| --- | --- | --- |
| Process boundary | Thông thường có | Không |
| Startup overhead | Thường cao hơn | Thường thấp hơn |
| Truyền object | Serialization có thể đáng kể | Có thể giữ object .NET cùng process |
| Phạm vi biến PowerShell | Môi trường riêng | Runspace/context riêng |
| Race condition trên object chia sẻ | Ít chia sẻ memory trực tiếp | Có thể xuất hiện |
| Cách ly lỗi process | Tốt hơn với job child | Ít cách ly hơn |

Không chọn thread job chỉ vì nó nhẹ hơn; dùng khi bạn hiểu **thread safety** và kiểm soát được workload.

## 20. Runspace là môi trường thực thi của PowerShell engine

Runspace quản lý **PowerShell execution context**: session state, command resolution, biến, module và pipeline theo cơ chế host. Nó không phải OS process và không nhất thiết là một OS thread cố định trong mọi cách dùng.

~~~mermaid
flowchart TD
    P["Một PowerShell host process"] --> R1["Runspace A"]
    P --> R2["Runspace B"]
    P --> R3["Runspace C"]
    R1 --> S1["Session state A"]
    R2 --> S2["Session state B"]
    R3 --> S3["Session state C"]
    P --> M["Shared process memory"]
~~~

Điểm quan trọng:

1. Nhiều runspace có thể cùng PID.
2. Biến PowerShell của runspace A **không tự trở thành biến mutable của B**.
3. Những object .NET được chia sẻ có thể có **cùng reference** trong process.
4. Một host có thể tạo **runspace pool** để điều phối nhiều tác vụ.
5. Người viết script phải quản lý kết quả, exception, tài nguyên và số worker.

Runspace pool hữu ích trong PowerShell hosting nâng cao, nhưng tạo thêm trách nhiệm mở/đóng pool, đồng bộ, theo dõi lỗi và giải phóng resource. Với đa số script automation, `ForEach-Object -Parallel` hoặc thread jobs dễ dùng và dễ kiểm tra hơn việc tự triển khai .NET runspace APIs.

## 21. `ForEach-Object -Parallel` trong PowerShell 7+

~~~powershell
1..5 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Number = $_
        Square = $_ * $_
        WorkerPid = $PID
    }
} -ThrottleLimit 2
~~~

- `$_` là phần tử input đang xử lý.
- `-Parallel` thực thi script blocks trong runspace workers.
- `-ThrottleLimit 2` giới hạn số tác vụ có thể chạy đồng thời theo cơ chế cmdlet.
- Kết quả có thể đến **không theo thứ tự input**.
- Những phép nhân quá nhanh có thể chậm hơn khi dùng parallel vì overhead điều phối.

So sánh cách tuần tự:

~~~powershell
1..5 | ForEach-Object {
    [pscustomobject]@{ Number = $_; Square = $_ * $_ }
}
~~~

Với tác vụ I/O độc lập đủ lớn, parallel có thể cải thiện throughput. Với CPU-bound nặng, cần xem số lõi, chi phí memory và khả năng cạnh tranh tài nguyên.

## 22. `$using:` và dữ liệu đầu vào của parallel script block

~~~powershell
$prefix = 'record'

1..3 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Id = $_
        Label = "$using:prefix-$($_)"
    }
} -ThrottleLimit 2
~~~

`$using:prefix` giúp script block dùng giá trị từ caller. Cú pháp này không có nghĩa mọi sửa đổi biến scalar ở worker sẽ truyền về caller.

Nếu có cấu hình object:

~~~powershell
$config = [pscustomobject]@{ Prefix = 'entry' }
$prefix = $config.Prefix

1..3 | ForEach-Object -Parallel {
    "$using:prefix-$($_)"
}
~~~

Việc tách `$prefix` khỏi object ngoài giúp hợp đồng dễ đọc hơn và tránh phụ thuộc vào cú pháp diễn giải property access của `$using:`.

### Không truyền một connection object rồi mặc định thread-safe

Nếu một API client, stream hoặc mutable object được dùng chung, cần xem tài liệu thread safety của chính object đó. Đừng suy luận “PowerShell quản lý runspace nên object sẽ tự được khóa”.

## 23. Thứ tự hoàn tất không được bảo đảm

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds ((5 - $_) * 100)
    $_
} -ThrottleLimit 4
~~~

Output có thể xuất hiện theo thứ tự hoàn tất thay vì `1, 2, 3, 4`.

Nếu workflow cần kết quả ổn định:

~~~powershell
$results = @(
    1..4 | ForEach-Object -Parallel {
        [pscustomobject]@{
            Index = $_
            Value = $_ * 10
        }
    } -ThrottleLimit 2
)

$ordered = $results | Sort-Object Index
$ordered
~~~

**Nguyên tắc:** Mỗi tác vụ cần `TaskId`/`Index`/`Path` để caller ghép output đúng input. Không dùng `Start-Sleep` ở caller để đoán “mọi tác vụ đã xong”; dùng cơ chế chờ thích hợp.

## 24. `ThrottleLimit` không phải rate limit hoàn chỉnh

~~~powershell
$items | ForEach-Object -Parallel {
    $_
} -ThrottleLimit 4
~~~

Giới hạn concurrency không đồng nghĩa:

- Bốn lõi CPU luôn được sử dụng.
- Đúng bốn HTTP request mỗi giây.
- Tổng số process do worker mở bị giới hạn là bốn.
- Memory/handle/file descriptor được tự động giới hạn.
- Không xảy ra lỗi hoặc race condition.

Với job dùng API:

1. Giới hạn worker theo khả năng dịch vụ đích.
2. Có timeout và retry với backoff phù hợp.
3. Gắn correlation ID.
4. Giới hạn kích thước output.
5. Kiểm tra lỗi 429/5xx hoặc lỗi đặc thù thay vì retry vô hạn.
6. Đo throughput, thời gian và tài nguyên trước khi tăng throttle.

## 25. `ForEach-Object -Parallel -AsJob`

PowerShell 7+ hỗ trợ:

~~~powershell
$job = 1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 100

    [pscustomobject]@{
        Id = $_
        Double = $_ * 2
    }
} -ThrottleLimit 2 -AsJob

$job | Select-Object Id, State, HasMoreData

Wait-Job -Job $job | Out-Null
$results = @(Receive-Job -Job $job)

Remove-Job -Job $job
$results
~~~

`-AsJob` trả **job object** thay vì yêu cầu caller đợi trực tiếp pipeline song song. Tùy implementation, một parent job quản lý các child jobs tương ứng những tác vụ con.

Dùng khi caller cần thực hiện việc khác trước khi nhận kết quả. Nếu bạn chỉ cần xử lý một batch rồi tiếp tục, `-Parallel` thông thường có thể đơn giản hơn.

## 26. Shared mutable state và race condition

Trên thread/runspace workers, một object được chia sẻ bằng tham chiếu có thể bị nhiều worker sửa đồng thời. Đọc `Count`, cộng 1 rồi gán lại **không phải một thao tác atomic** nếu không có cơ chế đồng bộ.

Thay vì nhiều worker cùng sửa một counter, cho worker **xuất kết quả riêng**:

~~~powershell
$results = @(
    1..100 | ForEach-Object -Parallel {
        [pscustomobject]@{
            Id = $_
            Ok = $true
        }
    } -ThrottleLimit 4
)

$successCount = @($results | Where-Object { $_.Ok }).Count
Write-Output "Succeeded=$successCount"
~~~

Cách này giảm yêu cầu locking và dễ test. Khi bắt buộc dùng shared state, hãy chọn .NET concurrent collection, lock hoặc cơ chế synchronized phù hợp và xác minh không bị deadlock/race.

## 27. `Start-Process` trả process object, không phải job object

~~~powershell
$process = Start-Process -FilePath 'notepad.exe' -PassThru
$process | Select-Object Id, ProcessName
~~~

Ví dụ chỉ phù hợp trên Windows khi có Notepad và được phép mở cửa sổ. **Không nên dùng trong CI/headless automation**.

`Start-Process` tạo một OS process; `-PassThru` trả `System.Diagnostics.Process` (không phải `Job`). Do đó:

- Không thể dùng `Receive-Job -Job $process`.
- Có thể dùng `Wait-Process` hoặc các method của process object để chờ.
- Khi process đã thoát, có thể đọc `ExitCode` theo hợp đồng process.
- Thu stdout/stderr cần redirection hoặc IPC riêng; không tự có job buffer.

| Thao tác | PowerShell job | OS process |
| --- | --- | --- |
| Tạo | `Start-Job` | `Start-Process` |
| Đối tượng | Job object | Process object với `-PassThru` |
| Đợi | `Wait-Job` | `Wait-Process` / `-Wait` |
| Nhận output | `Receive-Job` | Redirect / pipes / files |
| Kết quả mã thoát | Phải thiết kế trong job nếu là native | `ExitCode` của process |
| Dọn thông tin quản lý | `Remove-Job` | Dispose/close handle tùy API |

## 28. Chờ process và lấy exit code

Nếu muốn bắt mã thoát của một native command, thường **gọi trực tiếp** là dễ nhất:

~~~powershell
& git --version | Out-Null
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Git failed with exit code $rc"
}
~~~

`$LASTEXITCODE` là biến của **context PowerShell đang gọi native executable**. Bạn phải lưu nó sau lệnh native thích hợp, trước khi một native command khác có thể thay đổi.

Nếu cần tạo process độc lập và handle:

~~~powershell
$exe = (Get-Command -Name 'pwsh' -CommandType Application -ErrorAction Stop).Source
$process = Start-Process -FilePath $exe -ArgumentList '-NoProfile', '-NonInteractive', '-Command', 'exit 7' -Wait -PassThru

Write-Output "ExitCode=$($process.ExitCode)"
~~~

Mẫu chỉ chạy khi `pwsh` có sẵn. `Start-Process -ArgumentList` có quy tắc quoting và chuyển đối số riêng: **một array không luôn có semantics argv tường minh trong mọi trường hợp phức tạp**. Với path/argument chứa quote, dấu cách hoặc dữ liệu không tin cậy, cần kiểm tra trên phiên PowerShell và OS mục tiêu.

## 29. Thu mã thoát native ở **bên trong job**

Một job có thể báo `Completed` dù native command trả non-zero:

~~~powershell
$job = Start-Job -ScriptBlock {
    & cmd.exe /c exit 7
    $rc = $LASTEXITCODE

    [pscustomobject]@{
        TaskId = 'native-check'
        Ok = ($rc -eq 0)
        ExitCode = $rc
    }
}

$result = Receive-Job -Job $job -Wait
Remove-Job -Job $job

if (-not $result.Ok) {
    Write-Error "Native exit code=$($result.ExitCode)"
}
~~~

Ví dụ dùng `cmd.exe` trên Windows, minh họa cách trả mã thất bại 7. Trong Linux/macOS, thay bằng một native executable phù hợp.

**Đừng đọc `$LASTEXITCODE` ở caller rồi mặc định nhận mã từ lệnh chạy trong process job.** Job có context riêng. Cho job phát object có `Ok`, `ExitCode` và `TaskId` rõ nghĩa, rồi để caller quyết định.

## 30. Xử lý lỗi cmdlet bên trong job

PowerShell phân biệt **non-terminating error** với **terminating error**. Khi một bước quan trọng cần abort hoặc chuyển nhánh, có thể dùng `-ErrorAction Stop`:

~~~powershell
$job = Start-Job -ArgumentList 'C:\Example\input.txt' -ScriptBlock {
    param([string]$Path)

    try {
        $item = Get-Item -LiteralPath $Path -ErrorAction Stop

        [pscustomobject]@{
            Path = $Path
            Ok = $true
            SizeBytes = $item.Length
            ErrorMessage = $null
        }
    }
    catch {
        [pscustomobject]@{
            Path = $Path
            Ok = $false
            SizeBytes = $null
            ErrorMessage = $_.Exception.Message
        }
    }
}
~~~

Hàm `Get-Item` có thể tạo error record; `-ErrorAction Stop` giúp những lỗi thuộc phạm vi tham số này được đưa vào `catch`. Job trả một **kết quả có cấu trúc** trong cả trường hợp thành công và lỗi được xử lý.

**Không giả định `$ErrorActionPreference = 'Stop'` tự biến mọi native exit code khác 0 thành exception trên tất cả PowerShell versions.** Kiểm tra `$LASTEXITCODE` cho native executable và phân biệt với lỗi cmdlet.

## 31. Quản lý một nhóm job và kết quả

Giả sử có hai công việc độc lập:

~~~powershell
$jobs = @(
    Start-Job -ScriptBlock {
        [pscustomobject]@{ TaskId = 'A'; Ok = $true; Value = 10 }
    }
    Start-Job -ScriptBlock {
        [pscustomobject]@{ TaskId = 'B'; Ok = $false; Value = 0 }
    }
)

Wait-Job -Job $jobs | Out-Null

$results = @(
    foreach ($job in $jobs) {
        Receive-Job -Job $job
    }
)

$jobs | Select-Object Id, Name, State
$jobs | Remove-Job

$results
~~~

Kết quả bao gồm trạng thái nghiệp vụ của từng task. Để xác định tác vụ không đạt:

~~~powershell
$failed = @(
    $results | Where-Object { -not $_.Ok }
)

if ($failed.Count -gt 0) {
    Write-Warning "$($failed.Count) tác vụ chưa đạt"
}
~~~

### Hai cấp độ thất bại

Một job có thể thất bại ở:

1. **Cấp job/runspace/process:** không khởi chạy được, script block ném terminating error, worker bị dừng hoặc môi trường mất kết nối.
2. **Cấp nghiệp vụ:** job hoàn tất nhưng object `Ok = $false`, file thiếu, HTTP response không hợp lệ, native exit code nonzero.

Ứng dụng cần quan sát **cả hai cấp**. Không chỉ đếm số job có `State = Completed` rồi kết luận toàn bộ công việc thành công.

## 32. `Wait-Job -Timeout` chỉ giới hạn việc đợi

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 20
    'finished'
}

$done = Wait-Job -Job $job -Timeout 2

if ($null -eq $done) {
    Write-Warning 'Job chưa kết thúc trong thời hạn đợi'

    Stop-Job -Job $job
    Wait-Job -Job $job | Out-Null
}

Receive-Job -Job $job
Remove-Job -Job $job
~~~

Trong ví dụ, script chỉ dừng **job do chính nó tạo**.

**Điểm quan trọng:** Hết thời gian của `Wait-Job -Timeout` **không tự hủy công việc**. Nếu job tiếp tục chạy, caller cần quyết định:

- Đợi thêm một khoảng.
- Yêu cầu dừng bằng `Stop-Job`.
- Báo lỗi timeout và thực hiện cleanup.
- Ghi trạng thái để một hệ thống giám sát xử lý.
- Thử lại **chỉ nếu tác vụ an toàn để lặp**.

### Dừng không đồng nghĩa rollback

Một background job đã gửi HTTP request, ghi file hay tạo process con có thể có side effect **không thể hoàn tác**. `Stop-Job` không bảo đảm mọi tiến trình con, yêu cầu mạng hoặc tài nguyên ngoài đã dừng hoặc bị đảo ngược.

Đối với tác vụ cập nhật dữ liệu quan trọng, nên thiết kế **idempotency key**, checkpoint, transaction hoặc rollback theo ứng dụng thay vì kỳ vọng job cancel sẽ khôi phục mọi thứ.

## 33. `Stop-Job` và `Remove-Job` khác nhau

~~~powershell
Stop-Job -Job $job
Remove-Job -Job $job
~~~

- `Stop-Job` yêu cầu job dừng theo cơ chế loại job.
- `Remove-Job` gỡ đối tượng job khỏi danh sách quản lý và dọn tài nguyên tương ứng khi được phép.
- Với job đã kết thúc, thường chỉ cần `Receive-Job` rồi `Remove-Job`.
- Với job đang chạy, có thể cần dừng và đợi trước khi remove.
- Nếu một job có child jobs hoặc remote session, hành vi cụ thể còn phụ thuộc provider.

### Không dừng toàn phiên chỉ để dọn job của mình

Tránh:

~~~powershell
# Không thực hiện khi có job không liên quan:
# Get-Job | Stop-Job
# Get-Job | Remove-Job
~~~

Thay vào đó lưu object trong `$job` hoặc `$jobs` và thao tác **chỉ trên những công việc do workflow tạo**.

### Dùng `try/finally`

~~~powershell
$job = Start-Job -ScriptBlock { 42 }

try {
    Wait-Job -Job $job | Out-Null
    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    if ($job.State -eq 'Running') {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }

    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
~~~

Đây là bản minh họa; ứng dụng thật còn cần xét trạng thái khác `Running` và lỗi cleanup. `finally` không thể bảo đảm chạy nếu OS giết cả process đột ngột.

## 34. Không dùng local job thay scheduler chạy bền

Local jobs được quản lý trong **PowerShell session/host**. Sau khi đóng phiên, bạn không nên kỳ vọng job vẫn còn, `Get-Job` của phiên mới thấy nó, hoặc output buffer tồn tại để `Receive-Job`.

Khi công việc phải:

- Chạy theo lịch hằng ngày.
- Tiếp tục sau logout/reboot.
- Tự retry sau crash.
- Có nhật ký bền vững và cảnh báo.
- Có quyền thực thi/secret được quản lý.

hãy dùng **Task Scheduler**, service, CI runner hoặc orchestrator phù hợp với nền tảng và chính sách tổ chức.

### Một job bền vững cần những thông tin gì?

| Câu hỏi | Quyết định thiết kế |
| --- | --- |
| Ai sở hữu công việc? | Tài khoản/agent/service |
| Input được lưu đâu? | Tệp, queue, database hoặc job specification |
| Result lưu ở đâu? | Persistent storage và schema |
| Ai retry và khi nào? | Số lần, backoff, điều kiện retry |
| Nếu chạy lặp thì sao? | Idempotency / khóa |
| Khi process chết? | Checkpoint, resume hoặc fail rõ ràng |
| Ai quan sát? | Log, metric, alert và dashboard |
| Ai dọn dữ liệu tạm? | Ownership và retention policy |

`Start-Job` chỉ cung cấp **cơ chế thực thi bất đồng bộ trong phiên**, không tự giải quyết các nhu cầu trên.

## 35. Output có cấu trúc cho job đáng tin cậy

Một job nên có hợp đồng kết quả nhất quán:

~~~powershell
[pscustomobject]@{
    TaskId = 'file-001'
    Path = 'C:\Data\sample.txt'
    Ok = $true
    ExitCode = 0
    SizeBytes = 1234
    ErrorMessage = $null
}
~~~

Khi thất bại:

~~~powershell
[pscustomobject]@{
    TaskId = 'file-001'
    Path = 'C:\Data\missing.txt'
    Ok = $false
    ExitCode = 2
    SizeBytes = $null
    ErrorMessage = 'File not found'
}
~~~

`ExitCode` trong mẫu là **mã do workflow đặt**. Với native executable, có thể điền `$LASTEXITCODE`; với cmdlet PowerShell, cần quy ước mã nghiệp vụ hoặc lưu exception.

Lợi ích:

- Dễ lọc theo `Ok`.
- Có `TaskId` để ghép kết quả với input dù thứ tự hoàn tất khác nhau.
- Có thể xuất JSON, CSV hoặc log có cấu trúc.
- Không phụ thuộc vào text warning/error để parse.
- Có thể kiểm thử bằng expected output.

**Tránh phát data và log thành cùng một stream** nếu một công cụ phía sau cần parse output. Log nên đi error/warning/information stream với chính sách rõ.

## 36. Ví dụ tổng hợp: kiểm tra nhiều file bằng background jobs

Mục tiêu: một script nhận danh sách path, tạo job kiểm tra metadata file, rồi trả kết quả có `Path`, `Ok`, `SizeBytes` và `ErrorMessage`. Không sửa/xóa file đầu vào.

Giả sử lưu thành `check-files.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string[]]$Paths
)

$jobs = @()

try {
    foreach ($path in $Paths) {
        $job = Start-Job -ArgumentList $path -ScriptBlock {
            param([string]$FilePath)

            try {
                $item = Get-Item -LiteralPath $FilePath -ErrorAction Stop

                if ($item -isnot [System.IO.FileInfo]) {
                    throw 'Path is not a regular file'
                }

                [pscustomobject]@{
                    Path = $FilePath
                    Ok = $true
                    SizeBytes = [long]$item.Length
                    ErrorMessage = $null
                }
            }
            catch {
                [pscustomobject]@{
                    Path = $FilePath
                    Ok = $false
                    SizeBytes = $null
                    ErrorMessage = $_.Exception.Message
                }
            }
        } -ErrorAction Stop

        $jobs += $job
    }

    Wait-Job -Job $jobs | Out-Null

    $results = @(
        foreach ($job in $jobs) {
            Receive-Job -Job $job -ErrorAction Stop
        }
    )

    $results | Sort-Object Path | Format-Table -AutoSize

    $failed = @($results | Where-Object { -not $_.Ok })

    if ($failed.Count -gt 0) {
        [Console]::Error.WriteLine(
            "$($failed.Count) file check(s) failed"
        )
        exit 2
    }
}
finally {
    foreach ($job in $jobs) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }

        Remove-Job -Job $job -ErrorAction SilentlyContinue
    }
}
~~~

Ví dụ gọi sau khi chuẩn bị file phù hợp:

~~~powershell
.\check-files.ps1 -Paths @(
    'C:\Work\A.txt',
    'C:\Work\My Folder\B.txt'
)
~~~

### Vì sao ví dụ này hữu ích?

1. Script dùng `-LiteralPath` để không coi dấu `[`/`]` trong tên file là wildcard.
2. Mỗi job nhận một path qua `-ArgumentList`/`param(...)`.
3. Lỗi `Get-Item` được chuyển thành terminating bằng `-ErrorAction Stop` để `catch` xử lý.
4. Tác vụ trả một object chung cho thành công và thất bại được xử lý.
5. Caller đợi, nhận kết quả rồi kiểm tra `Ok`.
6. `Sort-Object Path` tránh phụ thuộc vào thứ tự job hoàn tất.
7. `finally` quản lý các job do chính script tạo.
8. Exit code 2 là **quy ước của script** khi có file check không đạt.

### Giới hạn cần nhận thức

- Script tạo **một process job cho mỗi path**. Đây là minh họa với vài file; không dùng nguyên mẫu cho hàng nghìn file vì chi phí rất lớn.
- Nếu Start-Job hoặc Receive-Job lỗi nghiêm trọng, `$results` có thể thiếu bản ghi; hệ thống sản xuất cần kiểm tra **đủ số kết quả, job State và ChildJobs**.
- Kiểm tra metadata một lần không bảo đảm file không bị đổi sau đó.
- `Format-Table` phù hợp hiển thị cho người, **không phải output structured data** nếu caller khác cần parse.
- Một lệnh `exit` không thay thế xử lý lỗi chi tiết khi gọi script từ host/job khác.
- Job process riêng có thể dùng credential/working directory khác kỳ vọng theo môi trường.

## 37. Giới hạn số job đang chạy bằng từng đợt

Một kỹ thuật đơn giản khi cần tránh mở quá nhiều process là **batching**:

~~~powershell
$items = @('A', 'B', 'C', 'D', 'E')
$batchSize = 2

for ($start = 0; $start -lt $items.Count; $start += $batchSize) {
    $batch = @(
        $items | Select-Object -Skip $start -First $batchSize
    )

    $jobs = @(
        foreach ($item in $batch) {
            Start-Job -ArgumentList $item -ScriptBlock {
                param([string]$Name)

                [pscustomobject]@{
                    Name = $Name
                    Ok = $true
                }
            }
        }
    )

    Wait-Job -Job $jobs | Out-Null

    $results = @(
        foreach ($job in $jobs) {
            Receive-Job -Job $job
        }
    )

    $jobs | Remove-Job
    $results
}
~~~

Ở mỗi đợt chỉ có tối đa `$batchSize` job được tạo. Nhưng nếu job A xong sớm, scheduler này vẫn **chờ job chậm nhất của batch** trước khi bắt đầu batch sau; nó không phải worker pool liên tục lấp đầy slot.

Với PowerShell 7+, `ForEach-Object -Parallel -ThrottleLimit` thường gọn hơn để giới hạn concurrency. Với công việc dài hạn/phức tạp, cần job queue hoặc scheduler có thể theo dõi từng task.

## 38. Giới hạn tài nguyên, retry và dữ liệu

Các triệu chứng hay gặp:

- Tạo quá nhiều `Start-Job` gây tiêu tốn RAM và CPU.
- Không gọi `Receive-Job` khiến output tích lũy trong job buffer.
- Dùng `-Keep` trên kết quả lớn gây tăng bộ nhớ.
- Dùng parallel cho thao tác quá nhanh gây overhead lớn hơn lợi ích.
- Mỗi worker tự mở nhiều process hoặc HTTP request làm vượt giới hạn dự kiến.
- Retry liên tục khiến dịch vụ bị rate limit.
- Nhiều job đồng thời ghi một file làm dữ liệu hỏng.

Các giới hạn nên được quyết định **trước khi chạy**:

| Loại tài nguyên | Biện pháp |
| --- | --- |
| Số worker | Throttle/batch/pool |
| Thời gian | Timeout + cancellation/cleanup |
| Output | Giới hạn kích thước, ghi file/stream phù hợp |
| API | Rate limit và backoff |
| Tệp | Mỗi task ghi file riêng hoặc dùng lock/atomic replace |
| Kết quả | TaskId và status rõ |
| Retry | Điều kiện retry, số lần tối đa, idempotency |
| Log | Định dạng, retention, che secret |
| Job lifetime | Wait/Receive/Remove đúng owner |

**Song song chỉ hợp lý khi các tác vụ được thiết kế độc lập hoặc có đồng bộ rõ.**

## 39. PowerShell job và Bash background command

Trong Bash:

~~~bash
(
  sleep 1
  printf 'done\n'
) &

pid=$!
wait "$pid"
rc=$?

printf 'rc=%s\n' "$rc"
~~~

- `&` đưa command/group ra nền.
- `$!` cho PID liên quan job nền gần nhất theo quy tắc Bash.
- `wait` thu exit status khi job kết thúc.
- Dữ liệu qua stdout, file hoặc IPC; không tự thành PowerShell object.

Trong PowerShell:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'done'
}

Wait-Job -Job $job | Out-Null
$output = Receive-Job -Job $job
Remove-Job -Job $job
~~~

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Chạy nền | `command &` | `Start-Job`, `Start-ThreadJob`, `-AsJob` |
| Đợi | `wait` | `Wait-Job` |
| Xem tác vụ | `jobs`, `ps` | `Get-Job` / `Get-Process` |
| Lấy result | Pipe/file/IPC/command substitution | `Receive-Job` với jobs |
| Exit status native | `$?`, `wait` | `$LASTEXITCODE` trong đúng context |
| Truyền dữ liệu | Byte streams và biến môi trường theo process | Job streams, object, serialization |
| Song song nhiều input | `xargs -P`, worker scripts | `ForEach-Object -Parallel` |

**Không dùng suy luận “`wait` của Bash sẽ sửa biến parent”**: process/subshell vẫn có state riêng. Ngược lại, PowerShell job cũng không tự cho phép child gán biến ở caller.

## 40. Tình huống security: code, credentials và side effects

Một job chạy với quyền của account/host tương ứng có thể đọc/ghi file, gọi mạng và tạo process ngoài. Cơ chế background **không tự giới hạn quyền**.

### Không dựng script block từ input tùy ý

Tránh:

~~~powershell
# Rủi ro nếu data từ user trở thành mã:
# $sb = [ScriptBlock]::Create($userInput)
# Start-Job -ScriptBlock $sb
~~~

Cách an toàn hơn là dùng script block **cố định** và truyền dữ liệu:

~~~powershell
$path = 'C:\Work\input.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)
    Test-Path -LiteralPath $InputPath
}
~~~

### Không mặc định credentials tự chuyển qua

Một process job hoặc runspace mới không tự có toàn bộ connection/session token/module state của caller. Phải hiểu account, quyền filesystem, network access, authentication và chính sách secret của nơi chạy. Không đưa mật khẩu thô vào command line vì có thể bị lộ qua process inspection/log.

### Khi dừng job

- Không kill các process không thuộc workflow.
- Không xóa tệp tạm của workflow khác.
- Không coi cancellation là transaction rollback.
- Không retry tác vụ có side effect khi chưa có idempotency.
- Không ghi secret ra `Write-Verbose` hoặc error details trong CI log.

## 41. Chẩn đoán job không chạy đúng

Khi một job “không có output” hoặc “không tìm thấy lệnh”, kiểm tra theo thứ tự:

1. **Phiên PowerShell** đang dùng là 5.1 hay 7+, edition nào?
2. Lệnh `Start-ThreadJob` hoặc tham số `-Parallel` có sẵn không?
3. `$job.State` là Running, Completed, Failed hay Stopped?
4. `$job.HasMoreData` còn dữ liệu để nhận không?
5. Có gọi `Receive-Job` trước đó làm dữ liệu bị consume không?
6. `ChildJobs` có thông tin lỗi riêng không?
7. Job có được cấp path absolute và working directory phù hợp?
8. Module/function cần dùng đã được nạp trong **context của job** chưa?
9. `$using:` hoặc `-ArgumentList` có truyền đúng dữ liệu/kiểu không?
10. Object nhận về có bị deserialize và mất method/handle không?
11. Native executable có trả `$LASTEXITCODE` khác 0 không?
12. `$ErrorActionPreference` / `-ErrorAction Stop` có đúng cho lỗi cmdlet không?
13. `-ThrottleLimit` có quá cao hoặc API bị rate limit không?
14. Output có thiếu key để ghép lại theo thứ tự?
15. Có gọi `Stop-Job` trước khi output được nhận không?
16. Lệnh dừng có bỏ lại side effect hoặc process con không?
17. Có job của người khác trong cùng phiên mà script đang đụng tới không?
18. Job có cần tồn tại sau khi phiên đóng — tức cần scheduler khác?

Một cụm lệnh quan sát nhỏ:

~~~powershell
$PSVersionTable.PSVersion
Get-Command Start-Job, Start-ThreadJob -ErrorAction SilentlyContinue
Get-Job | Select-Object Id, Name, State, HasMoreData
~~~

Khi có `$job` cụ thể, dùng chính object ấy để giới hạn phạm vi chẩn đoán.

## 42. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| “`Start-Job` trả kết quả script ngay.” | Nó trả **job object**; kết quả qua `Receive-Job` |
| “`Wait-Job` tự nhận output.” | Nó chủ yếu **đợi**, không nhận dữ liệu nghiệp vụ |
| “`Completed` nghĩa là mọi lệnh thành công.” | Có thể có non-terminating error hoặc native exit code khác 0 |
| “Biến của parent được sửa trong process job.” | Process có state riêng; phải truyền kết quả rõ |
| “`$using:` tạo biến chia sẻ hai chiều.” | Cấp dữ liệu cho worker, không phải linked scalar |
| “Object trả về từ process job luôn là live .NET object.” | Serialization có thể làm mất methods/handles |
| “Thread job cũng tách process.” | Thường chạy trong cùng process, shared memory cần thread safety |
| “Runspace chỉ là một thread.” | Runspace là execution context của PowerShell engine |
| “Parallel output luôn theo thứ tự input.” | Workers hoàn tất khác nhau; cần TaskId/Index |
| “Tăng ThrottleLimit luôn tăng tốc.” | Overhead, CPU, RAM và rate limit có thể tăng |
| “`Start-Process` trả Job.” | Với `-PassThru` thường trả Process object |
| “`Wait-Job -Timeout` tự dừng job.” | Nó chỉ giới hạn việc **đợi** |
| “`Stop-Job` rollback mọi tác dụng phụ.” | Tệp, network và child process có thể đã thay đổi |
| “Local job sống qua mọi phiên.” | Không có hợp đồng persistent scheduling như service |
| “`Receive-Job -Keep` miễn phí.” | Có thể giữ nhiều dữ liệu trong bộ đệm |
| “PowerShell 5.1 có `-Parallel` như PowerShell 7.” | Không có mặc định |
| “`$LASTEXITCODE` của caller cho biết native tool chạy trong job.” | Phải đọc trong job rồi phát kết quả |

## 43. Bài tập có đáp án

### Bài 1 — `Start-Job` trả về gì?

~~~powershell
$job = Start-Job -ScriptBlock { 2 + 2 }
~~~

**Đáp án:** `$job` là job object, không phải số 4. Dùng `Receive-Job -Job $job -Wait` để nhận số 4, sau đó `Remove-Job`.

### Bài 2 — Đợi, nhận, dọn

**Yêu cầu:** Viết ba bước xử lý job đã có.

**Đáp án:**

~~~powershell
Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

### Bài 3 — `Completed` có phải thành công không?

**Đáp án:** Không luôn. Phải xem lỗi/stream và business output; native command có thể nonzero mà body job vẫn kết thúc bình thường.

### Bài 4 — Biến caller

~~~powershell
$n = 1
$job = Start-Job -ScriptBlock { $n = 9; $n }
$result = Receive-Job $job -Wait
~~~

**Đáp án:** `$result` có thể là 9, còn `$n` của caller vẫn 1. Process job không sửa biến scalar parent.

### Bài 5 — Tham số đường dẫn

**Yêu cầu:** Truyền một path có khoảng trắng mà không ghép mã.

**Đáp án:**

~~~powershell
$path = 'C:\Work\My File.txt'

$job = Start-Job -ArgumentList $path -ScriptBlock {
    param([string]$InputPath)
    Test-Path -LiteralPath $InputPath
}
~~~

### Bài 6 — `$using:`

**Câu hỏi:** `$using:x` có làm cho `$x` ở caller được gán lại từ job?

**Đáp án:** Không. Nó cung cấp dữ liệu ngoài cho script block theo cơ chế job/runspace; không tự gửi phép gán scalar ngược lại.

### Bài 7 — Object deserialized

**Câu hỏi:** Vì sao không nên dùng object `Get-Process` nhận từ `Start-Job` như một live process handle?

**Đáp án:** Kết quả đi qua serialization process boundary, các method/handle và state runtime có thể không còn nguyên. Trả property dữ liệu cần thiết.

### Bài 8 — Process job và thread job

**Đáp án:** `Start-Job` thường cách ly process nhưng tốn startup/serialization. `Start-ThreadJob` chạy trong cùng process qua thread/runspace; thường nhẹ hơn nhưng shared mutable object cần đồng bộ.

### Bài 9 — PowerShell 5.1 và 7+

**Câu hỏi:** Lệnh nào không có mặc định trong Windows PowerShell 5.1?

**Đáp án:** `ForEach-Object -Parallel`. `Start-ThreadJob` cũng không mặc định luôn có; phải kiểm tra module/tính năng môi trường.

### Bài 10 — Thứ tự kết quả

**Yêu cầu:** Parallel output không theo thứ tự input, xử lý thế nào?

**Đáp án:** Mỗi worker trả `Index`/`TaskId`, caller `Sort-Object` hoặc ghép theo key, không dùng thứ tự đến.

### Bài 11 — Throttle

**Yêu cầu:** Chạy các phần tử với giới hạn concurrency cơ bản là 3 trong PowerShell 7+.

**Đáp án:**

~~~powershell
1..10 | ForEach-Object -Parallel {
    [pscustomobject]@{ Id = $_; Double = $_ * 2 }
} -ThrottleLimit 3
~~~

### Bài 12 — AsJob

**Câu hỏi:** `-AsJob` khi dùng với `ForEach-Object -Parallel` mang lợi ích gì?

**Đáp án:** Caller nhận job object để tiếp tục việc khác rồi dùng `Wait-Job`/`Receive-Job`/`Remove-Job`; không cần đợi pipeline chạy xong ngay tại thời điểm gọi.

### Bài 13 — Timeout

**Câu hỏi:** `Wait-Job -Timeout 5` hết thời hạn có hủy job không?

**Đáp án:** Không. Nó chỉ dừng việc đợi; phải chủ động chọn dừng, chờ tiếp hoặc quản lý timeout theo chính sách.

### Bài 14 — Mã thoát native

**Yêu cầu:** Native tool trong job trả 7, caller cần nhìn số đó.

**Đáp án:** Trong job, gán `$rc = $LASTEXITCODE` ngay sau command native, rồi phát object `[pscustomobject]@{Ok=($rc -eq 0);ExitCode=$rc}`; caller `Receive-Job`.

### Bài 15 — Start-Process hay Start-Job?

**Câu hỏi:** `Start-Process -PassThru` trả gì?

**Đáp án:** Process object theo cơ chế `System.Diagnostics.Process`. Không dùng `Receive-Job` với nó; dùng process waiting/`ExitCode` và redirect output riêng nếu cần.

### Bài 16 — Job sống sau phiên

**Câu hỏi:** Có nên dùng một local `Start-Job` cho nhiệm vụ buộc chạy sau logout/reboot?

**Đáp án:** Không. Dùng scheduler/service/orchestrator có persistent state, retry, logging và quyền được quản lý.

### Bài 17 — Dọn resource đúng chủ sở hữu

**Yêu cầu:** Workflow tạo ba job; làm sao tránh dừng job của người khác?

**Đáp án:** Giữ ba **job objects** trong mảng `$jobs`, chỉ `Stop-Job` và `Remove-Job` những job đó, không thực hiện `Get-Job | Stop-Job` trên toàn phiên.

## 44. Checklist triển khai job đáng tin cậy

- [ ] Tôi phân biệt rõ job, runspace, thread và OS process.
- [ ] Tôi biết khi nào chạy tuần tự tốt hơn tạo job.
- [ ] Tôi kiểm tra phiên PowerShell và các tính năng `-Parallel`/`Start-ThreadJob`.
- [ ] Tôi không nhầm `Job.Id` với `Process.Id`.
- [ ] Tôi luôn quản lý vòng đời **start → wait → receive → validate → remove**.
- [ ] Tôi biết `Receive-Job` có thể consume dữ liệu, `-Keep` có chi phí bộ nhớ.
- [ ] Tôi không suy luận `Completed` đồng nghĩa thành công nghiệp vụ.
- [ ] Tôi kiểm tra error stream và object kết quả riêng.
- [ ] Tôi trả `TaskId`, `Ok`, `ExitCode`/mã nghiệp vụ và thông tin lỗi khi cần.
- [ ] Tôi không giả định biến/function/module của caller tự kế thừa trong process job.
- [ ] Tôi truyền tham số qua `-ArgumentList` hoặc `$using:` có chủ đích.
- [ ] Tôi không truyền live resource/handle qua process boundary rồi giả định giữ nguyên.
- [ ] Tôi không sửa shared mutable state từ nhiều thread mà thiếu đồng bộ.
- [ ] Tôi gắn index/ID để xử lý kết quả đến không đúng thứ tự.
- [ ] Tôi có concurrency limit, timeout và quy tắc retry.
- [ ] Tôi không tin `Wait-Job -Timeout` sẽ tự hủy job.
- [ ] Tôi xác định rõ working directory, đường dẫn và tool của job.
- [ ] Tôi dùng `$LASTEXITCODE` trong context native command thực sự chạy.
- [ ] Tôi phân biệt `Start-Process` với `Start-Job`.
- [ ] Tôi chỉ stop/remove đúng job thuộc workflow của mình.
- [ ] Tôi không dựa vào cancellation để rollback tác dụng phụ.
- [ ] Tôi không dùng local job như scheduler persistent.
- [ ] Tôi kiểm thử trường hợp output rỗng, job lỗi, native nonzero và thiếu module.
- [ ] Tôi không đưa input không tin cậy vào script block tạo động bằng code evaluation.
- [ ] Tôi tránh ghi secret vào job logs, command line hoặc output chẩn đoán.

## 45. Ghi nhớ

**Process** là tiến trình do OS quản lý, có PID và vùng nhớ riêng. **Runspace** là môi trường thực thi của PowerShell engine; nhiều runspace có thể nằm trong một process mà không tự chia sẻ scope biến PowerShell. **Job** là abstraction quản lý công việc bất đồng bộ, có trạng thái và luồng output. Bởi vậy `Start-Job` (thường process con), `Start-ThreadJob` (thread/runspace trong cùng process), `ForEach-Object -Parallel` (runspace workers) và `Start-Process` (OS process) **không phải bốn tên cho cùng một cơ chế**.

Với job, chu trình đáng tin là **tạo → đợi/quan sát → nhận dữ liệu và lỗi → kiểm tra kết quả → dọn tài nguyên**. `Job.State = Completed` không đủ để kết luận business success; một native executable có thể trả nonzero mà job vẫn chạy đến cuối. Thu `$LASTEXITCODE` **trong job**, đưa thông tin về caller bằng object có cấu trúc, và xử lý error stream riêng.

PowerShell 7+ cung cấp `ForEach-Object -Parallel` và `-AsJob`, nhưng **thứ tự hoàn tất không bảo đảm**, overhead có thể lớn và shared object cần thread safety. Process job chịu chi phí serialization nhưng có cách ly process; thread job nhẹ hơn song lỗi nghiêm trọng có thể ảnh hưởng cùng host. Chọn giải pháp bằng yêu cầu thực tế về cách ly, tài nguyên, độ trễ và độ tin cậy.

Tự động hóa chạy nền không chỉ là thêm một lệnh để caller “không phải đợi”. Hệ thống tốt phải biết **công việc thực thi ở đâu, nhận input thế nào, đưa kết quả và mã lỗi về đâu, khi nào quá hạn, ai dừng và ai dọn**. Khi những hợp đồng ấy rõ, PowerShell jobs, runspaces và native processes mới được sử dụng một cách an toàn, dễ quan sát và kiểm tra.
