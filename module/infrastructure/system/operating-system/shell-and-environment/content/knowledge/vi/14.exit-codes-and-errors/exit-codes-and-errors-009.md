# Phân biệt trạng thái PowerShell và mã thoát chương trình native

## 1. Cùng là “thất bại” nhưng có ba cách quan sát khác nhau

Giả sử một tác vụ PowerShell kiểm tra đường dẫn, chạy ứng dụng bên ngoài và quyết định có xuất bản báo cáo hay không. Những sự kiện sau **không có cùng ý nghĩa**:

- `Test-Path` trả dữ liệu Boolean `$false`: đường dẫn không tồn tại, nhưng thao tác kiểm tra có thể đã chạy thành công.
- Một cmdlet phát `ErrorRecord`: PowerShell có thể báo lỗi **không kết thúc** (*non-terminating*) và vẫn tiếp tục lệnh khác.
- Một executable native kết thúc với mã `7`: tiến trình báo một **exit code dạng số**, không phải dữ liệu Boolean.

PowerShell có hai biến tự động quan trọng: `$?` là **trạng thái thành công/thất bại của lệnh hoặc pipeline gần nhất**, thường là Boolean; `$LASTEXITCODE` là **mã thoát số của chương trình native** (hoặc script trong một số tình huống). Không được coi hai biến là đồng nghĩa.

Bài thuộc chương **Mã thoát và lỗi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; viết script, quản lý tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Sau bài học, bạn sẽ biết cách đọc đúng ba loại kết quả, xử lý lỗi PowerShell có và không kết thúc, kiểm tra executable native, chuyển mã lỗi ra CI và tránh mất trạng thái khi có nhiều lệnh liên tiếp.

## 2. Mô hình dữ liệu, lỗi và trạng thái

| Thứ cần quan sát | Ví dụ | Trả lời câu hỏi gì? |
|---|---|---|
| **Success output** | `Write-Output $false`, `Get-Process` | Lệnh trả ra dữ liệu gì? |
| **Error stream** | `Write-Error`, lỗi `Get-Item` | PowerShell có phát bản ghi lỗi nào? |
| **Native stdout/stderr** | Văn bản hoặc byte của executable | Process đã ghi gì ra các luồng? |
| **`$?`** | `$true` / `$false` | Lệnh/pipeline PowerShell gần nhất được xem là thành công không? |
| **`$LASTEXITCODE`** | `0`, `2`, `7` | Native process trả mã thoát cụ thể nào? |
| **Boolean nghiệp vụ** | Kết quả `Test-Path` | Điều kiện mà cmdlet kiểm tra đúng hay sai? |

```mermaid
flowchart TD
    A["PowerShell gọi một lệnh"] --> B{"Loại lệnh"}
    B -->|"Cmdlet / script block"| C["Object output và PowerShell errors"]
    B -->|"Native executable"| D["stdout, stderr và process exit code"]
    C --> E["$? cho trạng thái lệnh gần nhất"]
    D --> F["$LASTEXITCODE lưu mã native"]
    F --> E
    C --> G["Output Boolean False vẫn có thể hợp lệ"]
    D --> H["stderr có nội dung chưa chắc là lỗi"]
```

Phần lớn CLI dùng quy ước **`0` là thành công, khác `0` là kết quả không thành công**. Nhưng ý nghĩa từng mã phụ thuộc hợp đồng của ứng dụng: một công cụ tìm kiếm có thể dùng `1` để nói “không tìm thấy” thay vì “hỏng hệ thống”.

PowerShell còn có Warning, Verbose, Debug và Information streams. Không suy exit code bằng cách đếm số dòng log hoặc nhìn thấy từ “ERROR”.

## 3. `$?`: Boolean của lệnh gần nhất và rủi ro đọc quá muộn

Ví dụ chạy được cả Windows PowerShell 5.1 và PowerShell 7+:

```powershell
Write-Output 'Hello'
$commandSucceeded = $?
Write-Output "Success: $commandSucceeded"
```

`$commandSucceeded` thường là `True`. Nhưng nếu xen một lệnh khác vào trước khi chụp:

```powershell
Write-Error 'Lỗi ví dụ' -ErrorAction Continue
Write-Output 'Đã in thông báo'
$wrongStatus = $?
```

`$wrongStatus` thường phản ánh `Write-Output` **vừa chạy**, không còn là trạng thái của `Write-Error`.

Cách đúng:

```powershell
Write-Error 'Lỗi ví dụ' -ErrorAction Continue
$immediateStatus = $?
Write-Output "Status ngay sau lỗi: $immediateStatus"
```

**Quy tắc:** chụp `$?` ngay sau đúng lệnh cần kiểm tra; sau đó mới được log, gán biến khác hoặc tiếp tục pipeline. `$?` không phải lịch sử trạng thái của cả script và không cung cấp mã lỗi số chi tiết.

## 4. `$false` ở output không chứng minh cmdlet thất bại

```powershell
Write-Output $false
$status = $?

Write-Output "Kết quả là False, status là $status"
```

Dù cmdlet xuất Boolean `False`, bản thân `Write-Output` vẫn thành công nên `$status` là `True`.

Ví dụ thực tế:

```powershell
$exists = Test-Path -LiteralPath './khong-duoc-bai-hoc-tao-009.txt'
$testCommandSucceeded = $?

Write-Output "File exists: $exists"
Write-Output "Test-Path succeeded: $testCommandSucceeded"
```

Khi file không tồn tại, `$exists` thường là `False` nhưng `$testCommandSucceeded` vẫn là `True`: cmdlet đã kiểm tra và trả lời đúng câu hỏi.

Nếu mục tiêu là **chỉ xử lý khi file tồn tại**:

```powershell
if (Test-Path -LiteralPath './input.csv') {
    Write-Output 'Input tồn tại.'
}
else {
    Write-Output 'Input không tồn tại.'
}
```

Không thay bằng `if ($?)` sau `Test-Path`: đó là kiểm tra việc **lệnh có thực thi thành công**, chứ không phải giá trị Boolean trả ra.

## 5. `$LASTEXITCODE`: mã native cụ thể

Khi PowerShell trực tiếp gọi executable native, mã thoát của process thường được ghi vào `$LASTEXITCODE`. Trên máy có PowerShell 7 và lệnh `pwsh`:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "PowerShell success: $nativeSucceeded"
Write-Output "Native exit code: $nativeCode"
```

Trong cấu hình native bình thường, kết quả dự kiến là `False` và `7`. `&` là call operator, `pwsh` là **một executable con**. `-NoProfile` tránh profile ảnh hưởng ví dụ.

Trên Windows PowerShell 5.1, thử executable `powershell.exe`:

```powershell
& powershell.exe -NoProfile -NonInteractive -Command 'exit 7'
$nativeSucceeded = $?
$nativeCode = $LASTEXITCODE

Write-Output "PowerShell success: $nativeSucceeded"
Write-Output "Native exit code: $nativeCode"
```

**Phân biệt phạm vi:** `exit 7` được thực thi trong **tiến trình con** ở ví dụ này. Không gõ `exit 7` trực tiếp trong phiên PowerShell đang làm việc nếu không muốn kết thúc phiên.

Khi cần biết exit code là `2` hay `7`, chỉ `$LASTEXITCODE` cho câu trả lời số; `$?` chỉ cho biết thành công/thất bại theo trạng thái của PowerShell.

## 6. `$LASTEXITCODE` có thể giữ giá trị từ lệnh native trước

`$LASTEXITCODE` không tự trở về `0` mỗi khi một cmdlet thành công:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$firstCode = $LASTEXITCODE

Write-Output 'Một cmdlet đã chạy thành công.'
$cmdletStatus = $?
$storedCode = $LASTEXITCODE

Write-Output "Native trước đó: $firstCode"
Write-Output "Cmdlet thành công: $cmdletStatus"
Write-Output "Mã native còn lưu: $storedCode"
```

Trong trường hợp thông thường, `$storedCode` vẫn là `7` sau lệnh `Write-Output`. Biến này không phải một nguồn tin về **cmdlet gần nhất**. Trong phiên chưa từng chạy native hoặc script `exit`, giá trị `$LASTEXITCODE` cũng có thể chưa mang ý nghĩa cần thiết cho workflow.

**Mẫu chuẩn:** ngay sau executable, lưu `$code = $LASTEXITCODE`. Nếu cần quan sát cả `$?`, hãy chụp Boolean đó **trước phép gán đầu tiên khác**:

```powershell
# Đặt ngay sau lời gọi native:
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE
```

Một native call khác có thể ghi đè `$LASTEXITCODE`; bất kỳ lệnh PowerShell kế tiếp có thể cập nhật `$?`.

## 7. Ma trận tình huống thường gặp

| Tình huống | Output | `$?` ngay sau | `$LASTEXITCODE` |
|---|---|---|---|
| `Write-Output 'OK'` | Chuỗi `OK` | Thường `True` | Không nhất thiết đổi |
| `Write-Output $false` | Boolean `False` | `True` | Không nhất thiết đổi |
| `Test-Path` với đường dẫn không tồn tại | Boolean `False` | Thường `True` | Không nhất thiết đổi |
| Cmdlet phát non-terminating error | Có ErrorRecord, có thể còn output | Thường `False` ở lệnh đó | Không nhất thiết đổi |
| Cmdlet ném terminating error | Control flow có thể dừng | Không phải lúc nào đọc được ở dòng sau | Không là mã của cmdlet |
| Native executable trả `0` | Tùy chương trình | Thường `True` | `0` |
| Native executable trả `7` | Tùy chương trình | Thường `False` | `7` |
| Cmdlet thành công sau native trả `7` | Output mới | `True` sau cmdlet | Có thể vẫn `7` |

Bảng phản ánh các tình huống **mặc định thông thường**. Biến cấu hình native error action trên PowerShell mới có thể thay đổi việc nonzero exit được nâng thành PowerShell error. Phần sau trình bày giới hạn này.

## 8. Non-terminating errors: báo lỗi mà vẫn tiếp tục

PowerShell cmdlet có thể phát **non-terminating error**, tức ErrorRecord vào Error stream nhưng lệnh sau vẫn chạy:

```powershell
Write-Error -Message 'Ví dụ non-terminating error' -ErrorAction Continue
$afterWriteError = $?

Write-Output "Status: $afterWriteError"
Write-Output 'Script vẫn tiếp tục.'
```

`$?` của `Write-Error` thường là `False`, nhưng **điều đó không tự chấm dứt script**. Ví dụ dùng đường dẫn:

```powershell
Get-Item -LiteralPath './khong-ton-tai-trong-bai-009' -ErrorAction Continue
Write-Output 'Lệnh này vẫn có thể chạy sau lỗi.'
```

Không tự suy rằng CI sẽ trả mã khác `0` chỉ vì Error stream từng có thông báo. Cần biết entrypoint có kết thúc bằng `exit`, có exception chưa được xử lý và nó được gọi qua `-File` hay `-Command` như thế nào.

## 9. Terminating error: `throw` đổi luồng điều khiển

```powershell
try {
    Write-Output 'Trước lỗi'
    throw 'Lỗi bắt buộc dừng nhánh try'
    Write-Output 'Dòng này không chạy'
}
catch {
    Write-Output "Bắt được: $($_.Exception.Message)"
}
Write-Output 'Có thể tiếp tục sau catch.'
```

`throw` tạo **terminating error**, nên dòng sau `throw` trong `try` bị bỏ qua. Khối `catch` xử lý lỗi và có biến tự động `$_` tham chiếu bản ghi lỗi đang xử lý.

Ba cơ chế không giống nhau:

- `Write-Error ... -ErrorAction Continue`: báo lỗi nhưng thông thường tiếp tục.
- `throw`: phát terminating error để xử lý trong `try/catch` hoặc lan ra caller.
- `exit 7`: yêu cầu kết thúc script/process theo ngữ cảnh với mã số; không phải lỗi để `catch` bắt theo cách của `throw`.

## 10. `try/catch` cần terminating error, `-ErrorAction Stop`

Một `catch` không tự động bắt mọi non-terminating error:

```powershell
try {
    Write-Error 'Cảnh báo lỗi ví dụ' -ErrorAction Continue
    Write-Output 'Sau lỗi không kết thúc'
}
catch {
    Write-Output 'Thông thường không vào nhánh này.'
}
```

Nếu cmdlet hỗ trợ common parameter `-ErrorAction`, có thể chọn `Stop` để nâng non-terminating error thành terminating error:

```powershell
try {
    Write-Error 'Lỗi cần bắt' -ErrorAction Stop
    Write-Output 'Không thực hiện nếu Stop có hiệu lực'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}
```

Ví dụ kiểm tra file:

```powershell
try {
    Get-Item -LiteralPath './khong-ton-tai-trong-bai-009' -ErrorAction Stop |
        Out-Null
    Write-Output 'Đã kiểm tra file.'
}
catch {
    Write-Output "Không thể truy cập: $($_.Exception.Message)"
}
```

**Không thêm `-ErrorAction Stop` như một tùy chọn cho mọi chương trình native.** Executable ngoài phân tích argv theo cú pháp riêng, không phải PowerShell cmdlet. Với native, cần quy tắc exit code riêng.

## 11. `$ErrorActionPreference` là chính sách lỗi PowerShell, không phải mã native

PowerShell có biến preference `$ErrorActionPreference` điều khiển cách xử lý nhiều **non-terminating errors** từ cmdlet.

| Giá trị | Hành vi thường gặp |
|---|---|
| `Continue` | Hiển thị ErrorRecord và tiếp tục; thường là mặc định |
| `SilentlyContinue` | Không hiển thị lỗi trên host nhưng vẫn cần kiểm tra thực thi |
| `Stop` | Nâng nhiều non-terminating errors thành terminating errors |
| `Inquire` | Có thể hỏi người dùng; ít thích hợp chạy không tương tác |
| `Ignore` | Bỏ qua theo cơ chế preference; không phải phương án kiểm soát lỗi tổng quát |

Trong script thực tế, ưu tiên `-ErrorAction Stop` trên **lệnh bắt buộc thành công** thay vì thay đổi preference cho toàn bộ phiên:

```powershell
try {
    Get-Item -LiteralPath './input.csv' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Output "Không thể mở input: $($_.Exception.Message)"
}
```

Nếu cần thay đổi `$ErrorActionPreference` trong một workflow, hãy giới hạn phạm vi hoặc khôi phục bằng `try/finally`. Không bật `Stop` toàn cục chỉ để “mọi thứ tự động fail” vì mỗi cmdlet và chương trình native có hợp đồng khác nhau.

**Lưu ý:** `SilentlyContinue` chủ yếu điều chỉnh cách hiển thị lỗi, không bảo đảm status của lệnh biến thành thành công. Dữ liệu đầu ra và trạng thái vẫn cần xác minh.

## 12. `$Error` là lịch sử ErrorRecord, không phải trạng thái lệnh cuối

`$Error` chứa các bản ghi lỗi PowerShell đã ghi nhận, có thể bao gồm lỗi **từ trước**.

```powershell
Write-Output "Số ErrorRecord đang lưu: $($Error.Count)"

if ($Error.Count -gt 0) {
    Write-Output "Loại record mới nhất: $($Error[0].GetType().Name)"
}
```

Không suy luận:

- `$Error.Count -gt 0` nghĩa là lệnh mới nhất thất bại.
- `$Error[0]` luôn là lỗi đang cần xử lý, bất kể có nhiều tác vụ xen kẽ.
- Mỗi ErrorRecord đều tương ứng một exit code khác 0 của executable.

Trong `catch`, dùng `$_` để xem lỗi đang bắt; thuộc tính như `Exception.Message`, `FullyQualifiedErrorId` hoặc `CategoryInfo` có thể hữu ích. Khi ghi log cần tránh in dữ liệu nhạy cảm hoặc toàn bộ stack trace không cần thiết.

## 13. Native stderr có văn bản nhưng exit code có thể là 0

Một chương trình native có thể in cảnh báo lên stderr mà vẫn kết thúc thành công.

Ví dụ từ PowerShell 7, khi `pwsh` có sẵn:

```powershell
& pwsh -NoProfile -NonInteractive -Command '
    [Console]::Error.WriteLine("WARN: demo only")
    exit 0
'
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE

Write-Output "Success=$nativeSuccess; Exit=$nativeCode"
```

Theo hợp đồng process, executable kết thúc với mã `0`, mặc dù stderr không rỗng. Một trường hợp đối nghịch:

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$nativeSuccess = $?
$nativeCode = $LASTEXITCODE

Write-Output "Success=$nativeSuccess; Exit=$nativeCode"
```

Process có thể kết thúc `7` **không cần** ghi lỗi ra màn hình. Khi chạy Windows PowerShell 5.1, thay `pwsh` bằng `powershell.exe` để thử cùng ý tưởng.

Không viết logic “nếu stderr có chữ thì fail, nếu không có chữ thì success” trừ khi **giao thức cụ thể của ứng dụng** thực sự định nghĩa như vậy.

## 14. Native nonzero exit không mặc nhiên bị `try/catch` bắt

Ở các cấu hình thường gặp, chương trình native trả mã khác 0 sẽ cập nhật `$LASTEXITCODE` và `$?`, nhưng **không tự động ném terminating exception** mà `catch` bắt được.

```powershell
try {
    & pwsh -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE
    Write-Output "Native đã trả mã $code"
}
catch {
    Write-Output "Catch: $($_.Exception.Message)"
}
```

Trên cấu hình native error mặc định thông thường, nhánh `catch` **không chạy chỉ vì mã 7**. Nếu muốn biến mã native thành exception nghiệp vụ, hãy **chủ động kiểm tra và ném lỗi**:

```powershell
try {
    & pwsh -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native command trả mã $code"
    }

    Write-Output 'Native command thành công.'
}
catch {
    Write-Output "Đã xử lý: $($_.Exception.Message)"
}
```

Trong script CI, cần giữ `$code` nếu muốn trả lại **chính mã 7** cho runner; chỉ `throw` mà không có chính sách exit tường minh có thể khiến runner nhận một mã khác.

## 15. PowerShell mới: `$PSNativeCommandUseErrorActionPreference`

Ở các phiên bản PowerShell 7 mới có biến `$PSNativeCommandUseErrorActionPreference`, có thể ảnh hưởng cách **native exit code khác 0** được biểu diễn thành PowerShell error. Khi được hỗ trợ và bật, nonzero code có thể tạo non-terminating error, và `$ErrorActionPreference='Stop'` có thể khiến nó trở thành terminating error.

Hãy kiểm tra khả năng hỗ trợ **trên runtime thực tế**:

```powershell
$PSVersionTable.PSVersion.ToString()
Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
```

Windows PowerShell 5.1 không có cơ chế mới này như PowerShell 7.4+. Việc hỗ trợ, mặc định và hành vi native error cũng thay đổi qua các bản PowerShell, nên đừng dựa hoàn toàn vào biến ấy nếu workflow cần chạy nhiều phiên bản.

Ví dụ mô tả có chú thích, **không tự bật preference trong phiên đang làm việc**:

```powershell
# Chỉ trong runtime hỗ trợ biến này và trong scope được kiểm soát:
# $PSNativeCommandUseErrorActionPreference = $true
# $ErrorActionPreference = 'Stop'
# try {
#     & pwsh -NoProfile -NonInteractive -Command 'exit 7'
# }
# catch {
#     $code = $LASTEXITCODE
#     Write-Output "Native code=$code"
# }
```

**Thiết kế tương thích rộng:** không phụ thuộc cài đặt preference ngầm; sau native call, chụp mã số và xử lý tường minh theo tài liệu của executable.

## 16. `$PSNativeCommandArgumentPassing` là một mối quan tâm khác

PowerShell 7.3+ còn có `$PSNativeCommandArgumentPassing` (chẳng hạn `Standard`, `Windows`, `Legacy`), chi phối **cách truyền argv tới executable**: dấu nháy, chuỗi rỗng và một số trường hợp platform-specific.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
```

Đừng nhầm:

- `$PSNativeCommandArgumentPassing`: cách **gửi tham số**.
- `$PSNativeCommandUseErrorActionPreference`: cách **phản ánh nonzero exit thành PowerShell error** khi được hỗ trợ.
- `$LASTEXITCODE`: **mã thoát native**.
- `$?`: **Boolean status** của lệnh/pipeline gần nhất.

Thay đổi chế độ quoting không phải biện pháp khắc phục mã thoát khác 0; thay đổi error action không giải quyết được một đối số rỗng bị truyền sai.

## 17. PowerShell object pipeline và lỗi giữa chừng

PowerShell pipeline có thể truyền các đối tượng .NET thay vì chỉ byte:

```powershell
1, 2, 3 |
    Where-Object { $_ -gt 1 } |
    ForEach-Object { $_ * 10 }

$pipelineSucceeded = $?
Write-Output "Pipeline status: $pipelineSucceeded"
```

Đầu ra `20` và `30` là dữ liệu, còn `$pipelineSucceeded` là status của pipeline vừa chạy.

Nếu một cmdlet trong pipeline phát non-terminating error, các object khác vẫn có thể đi tiếp. Vì vậy, chỉ thấy file output hoặc nhìn consumer in dữ liệu **không chứng minh** mọi bước đã thành công. Với bước không được phép lỗi, dùng `-ErrorAction Stop` trong phạm vi phù hợp và `try/catch`.

PowerShell **không có mảng `PIPESTATUS` của Bash** để tự đọc mã exit của từng thành phần native theo cùng cơ chế. Khi cần mã chi tiết của nhiều executable, gọi từng bước tường minh và chụp mã sau mỗi lời gọi, hoặc xây workflow có giao thức trạng thái riêng.

## 18. PowerShell 7+ có `&&`/`||` nhưng chúng không kiểm tra Boolean output

Trong PowerShell 7 trở lên:

```powershell
Write-Output 'A' && Write-Output 'B'
```

`&&` là pipeline chain operator chạy vế phải nếu vế trái thành công; `||` chạy vế phải nếu vế trái thất bại.

Ví dụ quan trọng:

```powershell
# Chỉ cho PowerShell 7+:
Write-Output $false && Write-Output 'Vế phải vẫn có thể chạy'
```

`Write-Output` **thành công** dù giá trị được in là `False`. Khi muốn chạy bước sau **nếu file tồn tại**, dùng:

```powershell
if (Test-Path -LiteralPath './input.csv') {
    Write-Output 'File tồn tại.'
}
```

Đây là kiểm tra dữ liệu Boolean của `Test-Path`, không phải kiểm tra trạng thái lệnh.

**Windows PowerShell 5.1 không hỗ trợ `&&`/`||` như PowerShell 7+.** Nếu cần tương thích, dùng `if` và chụp `$?` hoặc `$LASTEXITCODE` phù hợp; đừng đặt cú pháp PowerShell 7+ trong file PowerShell 5.1 rồi hy vọng nhánh ấy sẽ không được parse.

## 19. `$?` ở Bash và PowerShell: cùng ký hiệu, khác kiểu dữ liệu

| Thuộc tính | Bash | PowerShell |
|---|---|---|
| `$?` | **Số nguyên** mã thoát lệnh/pipeline gần nhất | **Boolean** trạng thái lệnh/pipeline gần nhất |
| Thành công | `0` | `$true` |
| Native program trả `7` | `$?` là `7` nếu chụp ngay | `$LASTEXITCODE` là `7`, `$?` thường `$false` |
| Mã từng lệnh pipeline | Bash có `PIPESTATUS` | Không có tương đương trực tiếp cho mọi pipeline |
| Chính sách lỗi pipeline | Bash hỗ trợ `pipefail` | Cần cơ chế xử lý native/cmdlet phù hợp |

Ví dụ Bash:

```bash
false
code=$?
printf 'Bash exit status: %s\n' "$code"
```

Ví dụ PowerShell:

```powershell
Write-Output 'PowerShell cmdlet'
$status = $?
Write-Output "Success Boolean: $status"
```

Không dịch điều kiện Bash `[ "$?" -ne 0 ]` thành so sánh tương tự với `$?` trong PowerShell; nếu cần so sánh **mã số** native, dùng `$LASTEXITCODE`.

## 20. Windows PowerShell 5.1: cách viết tương thích bằng `if`

PowerShell 5.1 không có pipeline chain operators `&&`/`||`. Với cmdlet:

```powershell
Write-Output 'Đang chạy'
$ok = $?

if ($ok) {
    Write-Output 'Cmdlet thành công.'
}
else {
    Write-Output 'Cmdlet báo thất bại.'
}
```

Với native trên Windows PowerShell 5.1:

```powershell
& powershell.exe -NoProfile -NonInteractive -Command 'exit 7'
$code = $LASTEXITCODE

if ($code -eq 0) {
    Write-Output 'Native thành công.'
}
else {
    Write-Output "Native thất bại: $code"
}
```

Logic này vẫn có thể dùng trên PowerShell mới nếu thay `powershell.exe` bằng executable phù hợp. `if ($ok)` kiểm tra trạng thái, không nhất thiết là **giá trị Boolean trả ra** của một cmdlet như `Test-Path`.

## 21. Ngoặc và subexpression: khác biệt `$?` giữa PowerShell 5.1 và 7+

Một khác biệt tinh tế là Windows PowerShell 5.1 có các trường hợp `$?` bị **đặt lại thành True** khi dùng `(...)`, `$(...)` hoặc `@(...)`. PowerShell 7 đã sửa nhiều trường hợp này để bảo toàn trạng thái lỗi tốt hơn.

Nếu code đọc `$?` **sau khi bọc lệnh thất bại trong biểu thức** và tiếp tục biến đổi dữ liệu, kết quả có thể không giống nhau ở hai phiên bản. Để hỗ trợ cả hai, đặt lệnh quan trọng riêng và chụp status ngay sau:

```powershell
Write-Output 'Ví dụ lệnh'
$commandSucceeded = $?

if (-not $commandSucceeded) {
    Write-Output 'Xử lý thất bại.'
}
```

Với executable native, dùng `$LASTEXITCODE` đã chụp để phân loại mã cụ thể; không suy từ một Boolean đã bị thao tác qua nhiều biểu thức.

## 22. `return`, `Write-Error`, `throw` và `exit` khác nhau

| Cơ chế | Ý nghĩa trong PowerShell | Có trực tiếp là mã thoát của process? |
|---|---|---|
| `return value` | Kết thúc hàm/scriptblock và có thể trả dữ liệu | Không |
| `Write-Output value` | Gửi dữ liệu vào Success stream | Không |
| `Write-Error` | Gửi ErrorRecord, có thể tiếp tục | Không tự là một mã số |
| `throw` | Tạo terminating error | Có thể khiến process nonzero nếu không xử lý |
| `exit n` | Yêu cầu kết thúc script/process theo ngữ cảnh với mã `n` | Dùng ở entrypoint cần báo mã rõ |

Ví dụ **nội dung của một script**, không phải lệnh để dán vào terminal đang sử dụng:

```powershell
# check-input.ps1
param([string]$InputPath)

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('Thiếu InputPath.')
    exit 2
}

Write-Output "Đã nhận InputPath: $InputPath"
exit 0
```

Khi CI chạy `pwsh -NoProfile -NonInteractive -File ./check-input.ps1`, entrypoint chủ động trả mã cho **tiến trình cha**. Không đưa `exit` tùy tiện vào hàm thư viện hoặc code dot-sourced vì có thể kết thúc ngữ cảnh gọi; thư viện nên trả dữ liệu/`throw`, còn entrypoint quyết định mã.

## 23. `pwsh -File` và `pwsh -Command` là ranh giới tiến trình

Runner có thể gọi:

```text
pwsh -NoProfile -NonInteractive -File ./job.ps1
```

Runner quan sát **mã thoát của process pwsh**, không thấy trực tiếp biến `$?` nội bộ của script.

Khi chạy:

```text
pwsh -NoProfile -NonInteractive -Command "exit 7"
```

process con được yêu cầu trả mã `7`. Nếu không có `exit` tường minh, mã trả về phụ thuộc tình trạng kết thúc script, lỗi chưa xử lý và semantics của `-File`/`-Command` theo phiên bản. Vì vậy, workflow CI nghiêm ngặt nên **định nghĩa exit code ở entrypoint**.

Trên hệ Unix, mã process được shell quan sát thường quy về phạm vi 0–255; trên Windows cơ chế mã process có thể rộng hơn. Chọn bộ mã đơn giản, đã đặc tả và được kiểm tra trên nền tảng mục tiêu.

## 24. Bash gọi PowerShell, PowerShell gọi Bash

Từ Bash, `$?` là mã số của process vừa chạy:

```bash
pwsh -NoProfile -NonInteractive -Command 'exit 7'
code=$?
printf 'Bash nhan exit=%s\n' "$code"
```

Từ PowerShell gọi executable `bash`:

```powershell
& bash -c 'exit 7'
$code = $LASTEXITCODE

Write-Output "PowerShell nhan Bash exit=$code"
```

Cần có executable tương ứng trên máy. Không lấy `$?` của PowerShell để so sánh `-eq 7` vì nó là Boolean; cũng không dùng `$LASTEXITCODE` như biến chuẩn của Bash.

## 25. `Start-Process`: lấy mã từ Process object

`Start-Process` là cơ chế PowerShell khác với gọi trực tiếp executable bằng `&`. Khi sử dụng `-Wait -PassThru`, nó có thể trả một `Process` object để lấy `ExitCode`:

```powershell
# Minh họa với executable đã tin cậy:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $arguments -Wait -PassThru
# $code = $process.ExitCode
```

Không mặc định `$LASTEXITCODE` được cập nhật theo cùng cách như một native call trực tiếp. Đồng thời, `-ArgumentList` có quy tắc ghép và quote riêng, nên **mảng truyền cho Start-Process không bảo đảm ranh giới argv** trong mọi trường hợp; khi dữ liệu có dấu cách, dấu nháy hoặc chuỗi rỗng, hãy kiểm tra argv bên nhận.

Nếu mục tiêu là đọc mã process sau một lời gọi đồng bộ đơn giản, `& $trustedExe @arguments` rồi đọc `$LASTEXITCODE` thường trực quan hơn.

## 26. Redirect stderr và PowerShell Error stream là hai lớp khác nhau

PowerShell có Success, Error, Warning, Verbose, Debug và Information streams. Trong pipeline giữa cmdlet, `2>&1` **merge Error stream sang Success stream**; downstream có thể nhận `ErrorRecord` cùng những chuỗi dữ liệu:

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

Trong Bash, `2>&1` là thao tác **sao chép đích file descriptor**; stdout/stderr là byte streams của process. Hai cơ chế không tương đương hoàn toàn chỉ vì ký hiệu giống nhau.

Khi stdout phải chứa JSON/CSV để consumer parse, không gộp diagnostics vào success data một cách vô điều kiện. Và không dùng việc “stderr có/không có chữ” thay cho mã process.

## 27. Mã exit khác 0 phải đọc theo hợp đồng của từng CLI

| Mã ví dụ | Ý nghĩa có thể gặp | Kết luận đúng |
|---|---|---|
| `0` | Thành công | Có thể tiếp tục nếu output hợp lệ |
| `1` | Không có dòng khớp ở một số lệnh search | Không nhất thiết là lỗi hệ thống |
| `2` | Lỗi tham số/I/O ở một số CLI | Đọc tài liệu cụ thể |
| `7` | Mã do ứng dụng tự định nghĩa | Không suy chung từ số 7 |
| `127` | Một số POSIX shell dùng cho command not found | Không suy giống hệt trên mọi OS/tool |

Ví dụ Bash phân loại `grep`:

```bash
printf 'alpha\nbeta\n' | grep -F gamma
code=$?

if [[ $code -eq 0 ]]; then
  printf 'Da tim thay\n'
elif [[ $code -eq 1 ]]; then
  printf 'Khong co ket qua khop\n'
else
  printf 'Grep gap loi, code=%s\n' "$code" >&2
fi
```

Nếu PowerShell gọi `grep` như **native program**, dùng `$LASTEXITCODE` để phân biệt 1 với 2. Đừng coi mọi nonzero là một loại lỗi giống nhau khi ý nghĩa công cụ được định nghĩa khác.

## 28. Thực hành A: Boolean output, non-terminating và terminating error

Đoạn sau hoạt động trên Windows PowerShell 5.1 và PowerShell 7+; không sửa file:

```powershell
Write-Output '--- Boolean dữ liệu ---'
Write-Output $false
$afterFalse = $?
Write-Output "Status sau False output: $afterFalse"

Write-Output '--- Non-terminating error ---'
Write-Error 'Demo non-terminating' -ErrorAction Continue
$afterWriteError = $?
Write-Output "Status sau Write-Error: $afterWriteError"

Write-Output '--- Terminating error ---'
try {
    Write-Error 'Demo terminating' -ErrorAction Stop
    Write-Output 'Không được in'
}
catch {
    Write-Output "Caught: $($_.Exception.Message)"
}
```

Kết quả quan trọng:

- `Write-Output $false` xuất dữ liệu False nhưng status sau lệnh là True.
- `Write-Error ... Continue` phát ErrorRecord; status của lệnh thường False nhưng PowerShell tiếp tục.
- `Write-Error ... Stop` làm `catch` chạy, dòng sau lỗi trong `try` không chạy.

Không dùng `exit` trong bài này vì đang quan sát **trạng thái bên trong phiên PowerShell**, không phải tạo một process trả lỗi cho CI.

## 29. Thực hành B: native code 0 và 7, chụp đúng thứ tự

Trên máy có executable `pwsh` (PowerShell 7+):

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 0'
$successZero = $?
$codeZero = $LASTEXITCODE

& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$successSeven = $?
$codeSeven = $LASTEXITCODE

Write-Output "Code 0: success=$successZero exit=$codeZero"
Write-Output "Code 7: success=$successSeven exit=$codeSeven"
```

Trong cấu hình native thông thường, code 0 tương ứng status True, code 7 tương ứng False. **Chụp `$?` trước các phép gán khác** vì phép gán cũng có thể ảnh hưởng trạng thái lệnh gần nhất; tiếp theo lấy mã `$LASTEXITCODE`.

Trong Windows PowerShell 5.1, thay `pwsh` bằng `powershell.exe`; ví dụ chỉ thực thi `exit` trong **tiến trình con**, không kết thúc phiên cha.

## 30. Thực hành C: stderr có cảnh báo nhưng exit code là 0

```powershell
& pwsh -NoProfile -NonInteractive -Command '
    [Console]::Error.WriteLine("WARN: demo")
    exit 0
'
$success = $?
$code = $LASTEXITCODE

Write-Output "Native success=$success; exit=$code"
```

Tiến trình được thiết kế để trả mã `0` dù có dòng `WARN` ở stderr. Hãy giải thích vì sao CI không nên tự đánh dấu job là failure chỉ vì có chữ WARN/ERROR trong output, trừ khi **hợp đồng tool** yêu cầu điều đó.

Để chẩn đoán tốt, tách log stderr khỏi stdout dữ liệu và luôn ghi nhận exit status. Nếu stdout chứa JSON, một dòng cảnh báo bị trộn vào stdout có thể khiến parser downstream bị hỏng.

## 31. Thực hành D: entrypoint trả mã rõ ràng cho CI

Đây là **mẫu nội dung file script**, không phải đoạn cần dán trực tiếp vào terminal đang sử dụng, vì `exit` có thể kết thúc phiên:

```powershell
# check-input.ps1
param([string]$InputPath)

try {
    if ([string]::IsNullOrWhiteSpace($InputPath)) {
        throw 'Thiếu InputPath.'
    }

    Get-Item -LiteralPath $InputPath -ErrorAction Stop |
        Out-Null

    Write-Output 'Input hợp lệ.'
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 2
}
```

Khi runner gọi `pwsh -NoProfile -NonInteractive -File ./check-input.ps1`, script chủ động báo:

- `0` khi có input và việc truy cập item thành công;
- `2` khi input thiếu hoặc lỗi bắt buộc xảy ra.

Ứng dụng thực tế có thể định nghĩa nhiều mã lỗi khác nhau. Nếu wrapper gọi native executable, nó còn phải chụp mã native riêng và quyết định **trả nguyên mã hoặc ánh xạ sang mã của ứng dụng**.

## 32. Bẫy kiểm tra status quá muộn

### Bẫy 1: một lệnh log ghi đè `$?`

```powershell
Write-Error 'Demo' -ErrorAction Continue
Write-Output 'Đã nhận lỗi.'
$wrong = $?  # phản ánh Write-Output, không phải Write-Error
```

Sửa bằng cách chụp ngay:

```powershell
Write-Error 'Demo' -ErrorAction Continue
$right = $?
Write-Output "Error command status: $right"
```

### Bẫy 2: native call sau ghi đè `$LASTEXITCODE`

```powershell
& pwsh -NoProfile -NonInteractive -Command 'exit 7'
$first = $LASTEXITCODE

& pwsh -NoProfile -NonInteractive -Command 'exit 0'
$second = $LASTEXITCODE

Write-Output "First=$first; Second=$second"
```

Nếu chỉ đọc `$LASTEXITCODE` sau lệnh native thứ hai, bạn sẽ thấy `0`, **không phải** `7` của lệnh đầu.

### Bẫy 3: Boolean nghiệp vụ bị nhầm thành execution status

```powershell
# Không đúng nếu ý định là "file tồn tại":
Test-Path -LiteralPath './missing-item-for-lesson-009'
if ($?) {
    Write-Output 'Chỉ chứng minh phép kiểm tra có thể thành công.'
}
```

Đúng hơn:

```powershell
$exists = Test-Path -LiteralPath './missing-item-for-lesson-009'
if ($exists) {
    Write-Output 'File tồn tại.'
}
else {
    Write-Output 'File không tồn tại.'
}
```

## 33. Bảng chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Test-Path` in False nhưng `$?` True | False là dữ liệu hợp lệ | Kiểm tra kết quả Boolean |
| `$LASTEXITCODE` vẫn là 7 sau cmdlet thành công | Mã native còn lưu | Chụp ngay sau native call |
| `$?` True dù vừa có ErrorRecord | Một lệnh khác đã cập nhật status | Chụp trước khi log |
| `try/catch` không chạy với `Write-Error` | Non-terminating error | Dùng `-ErrorAction Stop` |
| Native trả 7 nhưng catch không chạy | Native nonzero không tự ném exception ở nhiều cấu hình | Kiểm tra mã, chủ động xử lý |
| Stderr có warning nhưng exit 0 | Diagnostics không quyết định process status | Tin hợp đồng exit code |
| CI xanh dù script có thông báo lỗi | Entry không truyền exit status phù hợp | Dùng `exit n` ở entrypoint |
| PowerShell 5.1 lỗi parser với `&&` | Chỉ có trong PowerShell 7+ | Dùng `if` |
| Subexpression thay đổi `$?` giữa phiên bản | Khác biệt PS5.1/7+ | Chụp sớm; test runtime |
| Native code không khớp sau nhiều executable | `$LASTEXITCODE` đã bị ghi đè | Lưu từng mã riêng |
| JSON bị lỗi sau `2>&1` | ErrorRecord bị trộn vào data | Tách output và error |
| `Start-Process` không giống gọi `&` | Cơ chế tạo process khác | Dùng process `ExitCode` |
| Mã 1 bị xem là lỗi hệ thống | CLI dùng 1 cho “no match” | Đọc tài liệu công cụ |
| Job chỉ lỗi ở CI | Runner, shell version, policy và môi trường khác | Ghi lại runtime và exit contract |

**Thứ tự chẩn đoán:** xác định **cmdlet hay native → dữ liệu đầu ra hay status → non-terminating hay terminating → mã native chụp lúc nào → preference/version → entrypoint báo gì cho caller**.

## 34. Nguyên tắc an toàn và vận hành

1. **Không lấy mã native bằng `$?`.** PowerShell `$?` là Boolean, mã số nằm ở `$LASTEXITCODE`.
2. **Không dùng `$LASTEXITCODE` để đo trạng thái cmdlet.** Nó có thể giữ mã từ lần gọi native trước.
3. **Chụp `$?` ngay sau lệnh cần theo dõi.** Một lệnh khác có thể ghi đè trạng thái.
4. **Chụp `$LASTEXITCODE` sau mỗi native call** trước khi một native call khác chạy.
5. **Dùng `-ErrorAction Stop` với cmdlet bắt buộc** và `try/catch` để kiểm soát lỗi tường minh.
6. **Tách Boolean nghiệp vụ với success status**, như trường hợp `Test-Path`.
7. **Tách stderr diagnostics với exit code.** Một dòng cảnh báo không nhất thiết là thất bại.
8. **Phân loại mã theo hợp đồng CLI**, không coi mọi nonzero có cùng nghĩa.
9. **Entrypoint CI cần hợp đồng exit rõ ràng** ngay cả khi lỗi đã được `catch` xử lý.
10. **Không dùng `exit` tùy tiện trong thư viện hoặc phiên tương tác.** Nên dùng return/throw thích hợp.
11. **Không đổi preference toàn cục vô ý**; nếu đổi chính sách native error, kiểm tra phiên bản và giới hạn scope.
12. **Không in bí mật vào argv, ErrorRecord hoặc CI logs**; tránh dùng `Invoke-Expression` với chuỗi lệnh dựng từ input chưa tin cậy.
13. **Kiểm thử trên đúng shell và phiên bản**, kể cả Windows PowerShell 5.1 so với PowerShell 7+.
14. **Chỉ xuất bản artifact khi cả status lẫn nội dung hợp lệ**, vì một file được tạo một phần chưa chứng minh workflow hoàn tất.

## 35. Câu hỏi tự kiểm tra và đáp án

1. `$?` trong PowerShell có kiểu dữ liệu gì và phản ánh lệnh nào?
2. `$LASTEXITCODE` được cập nhật bởi những lệnh nào?
3. Vì sao `Write-Output $false` có thể đi cùng `$?` True?
4. `Test-Path` trả False có nghĩa cmdlet thất bại không?
5. Vì sao `$LASTEXITCODE` vẫn có thể là 7 sau `Write-Output` thành công?
6. Muốn quan sát cả `$?` và `$LASTEXITCODE` sau native, chụp theo thứ tự nào?
7. Lỗi non-terminating khác terminating ở điểm gì?
8. Vì sao `try/catch` không tự bắt tất cả `Write-Error`?
9. `-ErrorAction Stop` có ích gì?
10. `$ErrorActionPreference` có tự thay thế kiểm tra exit code native không?
11. `$PSNativeCommandUseErrorActionPreference` khác `$PSNativeCommandArgumentPassing` ở mục tiêu gì?
12. Tại sao stderr có nội dung chưa đủ để kết luận native thất bại?
13. Vì sao native trả mã 7 chưa chắc khiến `catch` chạy?
14. Khi cần phân biệt exit 2 và exit 7, dùng biến nào?
15. Bash `$?` khác PowerShell `$?` thế nào?
16. PowerShell 5.1 có chain operators `&&`/`||` không?
17. Tại sao `Write-Output $false && ...` ở PowerShell 7+ vẫn có thể chạy?
18. `return` và `exit n` khác nhau về vai trò gì?
19. CI runner quan sát gì khi gọi `pwsh -File job.ps1`?
20. Vì sao `$Error.Count -gt 0` không chứng minh lệnh gần nhất lỗi?
21. Khi dùng `Start-Process -Wait -PassThru`, mã ở đâu?
22. Vì sao không thể dùng cùng một ý nghĩa cho mã 1 của tất cả công cụ?
23. Nếu native exit 0 nhưng JSON output sai schema, có nên publish không?
24. Để tái hiện lỗi CI, cần ghi lại những yếu tố môi trường nào?

**Gợi ý:** (1) Boolean, lệnh/pipeline gần nhất; (2) native hoặc script `exit` trong các ngữ cảnh thích hợp; (3) False là dữ liệu; (4) không; (5) cmdlet không reset mã native; (6) chụp `$?` trước, mã native sau; (7) tiếp tục so với thay đổi control flow; (8) catch dành cho terminating errors; (9) nâng non-terminating error để bắt; (10) không; (11) xử lý nonzero native so với truyền argv; (12) stderr có thể là warning; (13) nonzero không luôn là exception; (14) `$LASTEXITCODE`; (15) Bash là số, PowerShell Boolean; (16) không; (17) cmdlet thành công dù xuất False; (18) trả giá trị/hàm so với mã exit entrypoint; (19) exit code của process; (20) lịch sử lỗi cũ; (21) `Process.ExitCode`; (22) phụ thuộc hợp đồng tool; (23) không; (24) shell, version, native tool, working directory, PATH, error preferences và trạng thái đã chụp.

**Ghi nhớ:** trong PowerShell, **`$?` trả lời lệnh gần nhất có thành công không, `$LASTEXITCODE` cho biết executable native đã trả mã nào, còn Boolean của cmdlet là dữ liệu nghiệp vụ**. PowerShell errors có thể non-terminating hoặc terminating, và `try/catch` không tự biến mọi nonzero native thành exception. Muốn script đáng tin cậy, hãy chụp trạng thái đúng thời điểm, phân loại mã theo hợp đồng của tool và trả kết quả tường minh cho CI.
