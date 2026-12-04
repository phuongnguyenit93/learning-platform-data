# try, catch, finally và điều kiện lỗi kết thúc

> **Chương:** PowerShell  
> **Phạm vi:** Hiểu cách PowerShell nhận diện lỗi, vì sao có lỗi chỉ được ghi ra *error stream* mà script vẫn chạy, khi nào `try/catch` bắt được lỗi, cách chuyển lỗi quan trọng thành **terminating error**, và dùng `finally` để đóng tài nguyên. Bài kết nối với shell, pipeline, luồng vào/ra, mã thoát và script tự động hóa trong môi trường Windows lẫn PowerShell đa nền tảng.

## 1. Mục tiêu và bối cảnh

Sau bài này, bạn có thể:

1. Phân biệt **non-terminating error**, **statement-terminating error** và **script-terminating error** trong PowerShell.
2. Nêu đúng điều kiện để một lỗi đi vào `catch` và giải thích vì sao `Write-Error` thường không tự đi vào `catch`.
3. Dùng `-ErrorAction Stop` cục bộ, hoặc `$ErrorActionPreference = 'Stop'` trong phạm vi được kiểm soát.
4. Dùng `throw` để báo lỗi không thể tiếp tục, khác `Write-Error` dùng cho lỗi có thể tiếp tục.
5. Viết `catch` theo loại exception, truy cập ErrorRecord qua `$_` và chọn cách xử lý hoặc ném lại lỗi.
6. Dùng `finally` để đóng stream, dispose đối tượng, dọn file tạm; hiểu giới hạn khi process bị terminate cưỡng bức.
7. Xử lý lỗi native command bằng `$LASTEXITCODE`; phân biệt với `$?` và tùy chọn hành vi PowerShell 7 mới.
8. Phân biệt error stream với stdout/stderr của chương trình ngoài, và không che mất exit status cuối.
9. Viết workflow thực tế: kiểm tra dữ liệu đầu vào, dùng `-LiteralPath`, xử lý lỗi đọc file, ghi output một cách an toàn, báo mã kết thúc.
10. Thực hiện ba bài lab an toàn, có kết quả dự kiến, không sửa dữ liệu thật hoặc tiến trình của người khác.

**Điều kiện học:** Biết cú pháp biến `$name`, pipeline `|`, cmdlet, script block, argument quoting, environment variables và lệnh native. Ví dụ tương thích chủ yếu với Windows PowerShell 5.1 và PowerShell 7 trên các nền tảng phù hợp; chỗ nào phụ thuộc phiên bản được ghi rõ.

## 2. Mô hình ba lớp: lỗi, luồng lỗi và dừng luồng điều khiển

PowerShell không có quy tắc “mọi command trả lỗi thì script dừng ngay”. Nó phân biệt **loại lỗi** và **cách xử lý lỗi**:

~~~text
            Một command gặp vấn đề
                      |
              Phân loại lỗi
             /        |         \
    non-terminating  statement-   script-
         error       terminating  terminating
           |            |             |
     Có thể ghi       Dừng câu       Unwind ngữ
     error record     lệnh hiện tại  cảnh gọi
     và tiếp tục        |             |
           |             +------+------+
           |                    |
     -ErrorAction Stop?        try/catch
         /        \               |
       Có         Không         Có catch?
       |            |          /        \
       v            v        Có        Không
   Nâng cấp      Script có    |          |
   để catch     thể tiếp tục Xử lý     Truyền lên
       |                         |
       +-------------> finally <-+
                          |
                        Cleanup
~~~

**Hai trục khác nhau:** *Có một ErrorRecord* chưa có nghĩa *control flow đã chuyển sang catch*. `catch` chỉ bắt **terminating errors** phát sinh trong khối `try` hoặc từ lệnh/hàm được gọi trong ngữ cảnh đó.

### 2.1. Non-terminating error: lỗi nhưng không tự dừng lệnh/script

Nhiều cmdlet có thể gặp một mục lỗi, ghi ErrorRecord vào **error stream** rồi tiếp tục xử lý mục khác. Ví dụ đọc một đường dẫn không tồn tại:

~~~powershell
& {
    Get-Item -LiteralPath './not-a-real-item-for-lesson-xyz' -ErrorAction Continue
    Write-Output 'script continues'
}
~~~

Thông thường sẽ có thông báo lỗi từ `Get-Item` và dòng:

~~~text
script continues
~~~

Đây là minh họa **non-terminating error** của cmdlet. Nó không làm PowerShell tự nhảy vào `catch` nếu không nâng cấp lỗi.

### 2.2. Statement-terminating error

Loại này kết thúc câu lệnh đang thực thi; PowerShell có thể chạy tiếp câu lệnh sau đó ở cùng script nếu không có cơ chế xử lý khác. Nó **có thể được bắt bằng try/catch** khi phát sinh bên trong `try`.

Ví dụ dùng một expression ném ngoại lệ:

~~~powershell
& {
    try {
        [int]::Parse('not-an-integer')
        Write-Output 'not reached in this try'
    }
    catch {
        Write-Output 'caught parse failure'
    }
    Write-Output 'execution continues after catch'
}
~~~

Kết quả:

~~~text
caught parse failure
execution continues after catch
~~~

### 2.3. Script-terminating error

`throw` là cách rõ ràng để yêu cầu chấm dứt luồng điều khiển bình thường và chuyển tới handler phù hợp:

~~~powershell
& {
    try {
        throw 'required configuration is missing'
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'error handled'
    }
}
~~~

Kết quả:

~~~text
error handled
~~~

Nếu không có handler phù hợp, terminating error lan ra scope gọi; trong script hoặc automation, nó có thể làm tác vụ thất bại và ảnh hưởng exit status. Chi tiết cách host báo mã thoát còn phụ thuộc cách gọi script.

### 2.4. Vì sao ba loại lỗi quan trọng?

| Tình huống | Có ErrorRecord? | Command/script tự dừng? | `catch` tự chạy? |
|---|---|---|---|
| Cmdlet ghi non-terminating error | Thường có | Không nhất thiết | Không, trừ khi nâng cấp. |
| Cmdlet với `-ErrorAction Stop` gặp non-terminating error | Có | Luồng đang chạy bị dừng để xử lý | Có, nếu nằm trong `try`. |
| `throw` trong `try` | Có | Luồng bình thường ngừng | Có, nếu catch phù hợp. |
| Method .NET ném exception trong `try` | Có | Câu lệnh/đường chạy hiện tại ngừng | Có, nếu catch phù hợp. |
| Native executable trả exit code khác 0 | Có thể không có ErrorRecord, tùy phiên bản/chế độ | Thường command đã kết thúc và shell tiếp tục | Không mặc định theo mọi phiên bản. |

**Nguyên tắc thiết kế:** Nêu rõ lỗi nào có thể bỏ qua, lỗi nào bắt buộc phải dừng, và đặt *error contract* ngay tại ranh giới gọi lệnh.

## 3. Cú pháp và thứ tự của try, catch, finally

Mẫu tổng quát:

~~~powershell
try {
    # Các bước có thể gây terminating error.
}
catch [System.IO.IOException] {
    # Xử lý IOException (hoặc loại kế thừa tương ứng).
}
catch {
    # Fallback cho lỗi còn lại.
}
finally {
    # Dọn dẹp khi thoát khối try/catch theo cơ chế bình thường.
}
~~~

- Một cấu trúc `try` cần có **ít nhất một** `catch` hoặc `finally`.
- Có thể có nhiều `catch` với loại exception riêng; đặt handler **cụ thể** trước handler **tổng quát**.
- `finally` là tùy chọn; nếu có, nó đứng **sau các catch**.
- `catch` chỉ xử lý lỗi thuộc khối `try` tương ứng hoặc lỗi lan tới scope phù hợp.
- Khi lỗi được xử lý và `catch` hoàn thành, execution thông thường tiếp tục **sau** cấu trúc.

### 3.1. Không có lỗi: finally vẫn chạy

~~~powershell
& {
    try {
        Write-Output 'step 1'
    }
    catch {
        Write-Output 'not executed'
    }
    finally {
        Write-Output 'cleanup'
    }
    Write-Output 'after block'
}
~~~

Kết quả:

~~~text
step 1
cleanup
after block
~~~

### 3.2. Có lỗi được catch: finally chạy sau catch

~~~powershell
& {
    try {
        Write-Output 'start'
        throw 'demo'
    }
    catch {
        Write-Output 'recover'
    }
    finally {
        Write-Output 'cleanup'
    }
    Write-Output 'done'
}
~~~

Kết quả:

~~~text
start
recover
cleanup
done
~~~

### 3.3. Không catch được: finally vẫn chạy rồi lỗi lan ra

~~~powershell
& {
    try {
        try {
            throw 'inner failure'
        }
        finally {
            Write-Output 'inner cleanup'
        }
    }
    catch {
        Write-Output 'outer handler received the failure'
    }
}
~~~

Kết quả:

~~~text
inner cleanup
outer handler received the failure
~~~

Ở đây `try/finally` **không có catch**, nên lỗi được truyền ra `catch` của khối bên ngoài. Điều này rất hữu ích khi function ở tầng thấp chỉ chịu trách nhiệm cleanup, còn tầng cao quyết định retry, rollback hoặc thoát.

## 4. -ErrorAction Stop: chìa khóa bắt lỗi của cmdlet

### 4.1. Mẫu đúng cho một thao tác bắt buộc thành công

~~~powershell
& {
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction Stop |
            Out-Null
        Write-Output 'item found'
    }
    catch {
        Write-Output 'caught missing item'
    }
}
~~~

Kết quả điển hình:

~~~text
caught missing item
~~~

`-ErrorAction Stop` yêu cầu PowerShell nâng cấp **non-terminating error từ cmdlet này** thành terminating error, nên `catch` xử lý được.

### 4.2. So sánh có và không có -ErrorAction Stop

~~~powershell
& {
    Write-Output '--- without Stop ---'
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction SilentlyContinue |
            Out-Null
        Write-Output 'after Get-Item'
    }
    catch {
        Write-Output 'catch was entered'
    }

    Write-Output '--- with Stop ---'
    try {
        Get-Item -LiteralPath './definitely-missing-demo-2026' -ErrorAction Stop |
            Out-Null
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'catch was entered'
    }
}
~~~

Kết quả:

~~~text
--- without Stop ---
after Get-Item
--- with Stop ---
catch was entered
~~~

Ở phần đầu, `SilentlyContinue` **ẩn thông báo** từ non-terminating error chứ không biến thao tác thất bại thành thành công. Nếu script thực sự cần item, ẩn lỗi có thể gây dữ liệu sai ở bước sau.

### 4.3. Vì sao Stop được gọi là nâng cấp lỗi?

PowerShell có thể tạo `System.Management.Automation.ActionPreferenceStopException` khi áp `Stop` lên một non-terminating error. Trong `catch`, ErrorRecord nhận được có thể bọc exception này hoặc chứa thông tin lỗi gốc qua các thuộc tính như `Exception` và `InnerException`.

Do đó, khi cần biết **lỗi nguyên thủy** của cmdlet, không chỉ in tên exception bên ngoài. Kiểm tra ErrorRecord và chain của exception, nhưng không phụ thuộc một kiểu wrapper duy nhất trên mọi PowerShell/provider.

### 4.4. -ErrorAction là common parameter, không phải mọi lỗi đều chịu ảnh hưởng

`-ErrorAction` hỗ trợ trên cmdlet và các advanced functions phù hợp. Nó **không** tự:

- Chuyển toàn bộ exit code khác 0 từ mọi native executable thành exception trong Windows PowerShell 5.1.
- Bắt lỗi cú pháp của script **trước khi script được parse thành công**.
- Thay thế cơ chế transaction, file rollback hoặc cleanup của ứng dụng.
- Biến mọi lời gọi .NET thành non-terminating error.

Đặc biệt, một statement-terminating error vẫn là lỗi kết thúc câu lệnh; `-ErrorAction SilentlyContinue` không phải lời hứa “bỏ qua mọi exception”.

## 5. $ErrorActionPreference và phạm vi áp dụng

### 5.1. Biến preference kiểm soát cách xử lý lỗi

`$ErrorActionPreference` điều khiển hành vi của **non-terminating errors** khi lệnh không truyền `-ErrorAction` riêng. Mặc định thường là `Continue`.

| Giá trị | Ý nghĩa chính | Rủi ro |
|---|---|---|
| `Continue` | Hiện lỗi, script có thể chạy tiếp. | Bước sau tưởng thao tác đã thành công. |
| `Stop` | Nâng cấp non-terminating error thành terminating error. | Một lỗi có thể chấp nhận lại làm ngừng tác vụ. |
| `SilentlyContinue` | Ẩn thông báo, lỗi thường vẫn được ghi vào `$Error`. | Che khuất lỗi quan trọng. |
| `Ignore` | Ẩn lỗi non-terminating và không đưa vào `$Error`. | Khó điều tra sự cố. |
| `Inquire` | Hỏi người dùng trước khi tiếp tục. | CI có thể treo vì chờ input. |
| `Break` | Bật debugger khi có lỗi. | Không nên dùng trong script tự động hóa thường ngày. |

Giá trị `Suspend` gắn với PowerShell Workflow cũ, không phải chính sách portable cho PowerShell hiện đại.

### 5.2. Giới hạn preference trong một scope con

~~~powershell
& {
    $ErrorActionPreference = 'Stop'

    try {
        Write-Error 'simulated operation failure'
        Write-Output 'not reached'
    }
    catch {
        Write-Output 'caught under local Stop preference'
    }
}
~~~

Kết quả:

~~~text
caught under local Stop preference
~~~

Khối `& { ... }` có scope riêng; phép gán preference ở đây không nhằm thay đổi preference của terminal cha. Trong module, runspace hoặc host khác, scope và biến có quy tắc riêng; đừng giả định một biến trong phiên của bạn điều khiển toàn bộ hệ thống.

### 5.3. Ưu tiên -ErrorAction Stop ở thao tác bắt buộc

~~~powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
}
catch {
    # Phục hồi hay báo lỗi riêng cho bước đọc item.
}
~~~

Mẫu này thể hiện rõ **thao tác đọc item bắt buộc phải thành công**. Đừng đặt `$ErrorActionPreference = 'Stop'` ở profile chung chỉ để sửa một script.

### 5.4. -ErrorAction truyền vào function không luôn giống sửa biến trong mọi scope

`-ErrorAction` là common parameter của cmdlet/advanced function, nhưng không đơn giản là thay thế toàn bộ biến `$ErrorActionPreference` cho mọi lệnh con trong mọi module. Với function có nhiều bước quan trọng, hãy kiểm soát lỗi **ngay tại từng bước** hoặc thiết lập policy trong scope của function.

### 5.5. Đừng dùng SilentlyContinue làm chính sách xử lý lỗi toàn cục

~~~powershell
# Mẫu sai nếu lỗi khiến kết quả không đáng tin:
# $ErrorActionPreference = 'SilentlyContinue'
# Invoke-ImportantTask
# Write-Output 'SUCCESS'
~~~

Nếu bước quan trọng chỉ ghi non-terminating error, log `SUCCESS` có thể xuất hiện dù tác vụ thất bại. Hãy phân loại điều kiện lỗi, kiểm tra kết quả và đưa ra status có ý nghĩa.

### 5.6. Chú ý: preference có thể ảnh hưởng cả throw

Tài liệu Microsoft về error handling nêu rằng `$ErrorActionPreference` với giá trị `SilentlyContinue` hoặc `Ignore` có thể **suppress** một số script-terminating errors phát bởi `throw`. Điều này khác với `-ErrorAction` trên một cmdlet. Nếu script phụ thuộc `throw` để dừng toàn bộ workflow, tránh để các preference suppression chi phối ngữ cảnh mà chưa kiểm thử.

## 6. Write-Error, throw và Write-Warning

### 6.1. Write-Error thường là lỗi không kết thúc

~~~powershell
& {
    Write-Error 'cannot parse item 2' -ErrorAction SilentlyContinue
    Write-Output 'item 3 can still be processed'
}
~~~

Kết quả:

~~~text
item 3 can still be processed
~~~

Khi xử lý nhiều item độc lập, đây có thể là chủ đích: một item không hợp lệ nhưng những item khác vẫn được xử lý. Controller cần thu thập lỗi để báo kết quả tổng hợp phù hợp.

### 6.2. Write-Error với Stop trở thành lỗi có thể catch

~~~powershell
& {
    try {
        Write-Error 'validation failed' -ErrorAction Stop
        Write-Output 'unreachable'
    }
    catch {
        Write-Output 'caught validation failure'
    }
}
~~~

Kết quả:

~~~text
caught validation failure
~~~

### 6.3. throw cho điều kiện không thể tiếp tục

~~~powershell
& {
    function Assert-PositiveCount {
        param([int]$Count)

        if ($Count -le 0) {
            throw [System.ArgumentOutOfRangeException]::new(
                'Count', $Count, 'Count must be greater than zero'
            )
        }
        return $Count
    }

    try {
        Assert-PositiveCount -Count 0
    }
    catch [System.ArgumentOutOfRangeException] {
        Write-Output 'invalid count was rejected'
    }
}
~~~

Kết quả:

~~~text
invalid count was rejected
~~~

Khi dữ liệu không hợp lệ khiến kết quả **không thể đúng**, `throw` diễn đạt ý định rõ hơn việc chỉ ghi một thông báo lỗi rồi tiếp tục.

### 6.4. Write-Warning không phải ErrorRecord

~~~powershell
Write-Warning 'optional metadata is missing'
Write-Output 'continuing with documented default'
~~~

`Write-Warning` sử dụng warning stream và `$WarningPreference`, không tự động tạo terminating error cho `catch`.

### 6.5. Chọn phương thức theo hợp đồng function

| Trường hợp | Cách báo phù hợp |
|---|---|
| Một item lỗi, phần còn lại vẫn có thể xử lý | `Write-Error` hoặc `$PSCmdlet.WriteError()`. |
| Không thể tạo kết quả đúng cho toàn tác vụ | `throw` hoặc cơ chế terminating error phù hợp. |
| Có fallback an toàn đã quy định | `Write-Warning` rồi chọn default rõ ràng. |
| Chỉ cần thông tin chẩn đoán | `Write-Verbose`, `Write-Information`. |
| Tầng thấp chỉ chịu trách nhiệm dọn dẹp | `finally` rồi để lỗi lan lên tầng gọi. |

**Không nên:** `catch { Write-Host 'failed' }` rồi coi như hoàn tất công việc nếu caller bắt buộc phải biết lỗi. Lỗi bị nuốt có thể khiến pipeline CI báo sai thành công.

## 7. $_ trong catch và cấu trúc ErrorRecord

### 7.1. ErrorRecord không phải chuỗi message

~~~powershell
& {
    try {
        throw [System.InvalidOperationException]::new('demo failure')
    }
    catch {
        $record = $_
        Write-Output ('type={0}' -f $record.Exception.GetType().Name)
        Write-Output ('message={0}' -f $record.Exception.Message)
    }
}
~~~

Kết quả điển hình:

~~~text
type=InvalidOperationException
message=demo failure
~~~

Trong `catch`, `$_` hoặc `$PSItem` chỉ ErrorRecord đang được xử lý. Dùng `$_.Exception.Message` để đọc thông điệp của exception chứ không phụ thuộc chuyển toàn bộ ErrorRecord thành string.

### 7.2. Những thuộc tính thường dùng

| Thuộc tính | Ý nghĩa | Lưu ý |
|---|---|---|
| `$_.Exception` | Exception liên quan. | Có thể là lớp bọc, không phải lỗi gốc. |
| `$_.Exception.Message` | Thông điệp. | Có thể chứa path/input nhạy cảm. |
| `$_.Exception.InnerException` | Exception bên trong nếu có. | Có thể rỗng. |
| `$_.FullyQualifiedErrorId` | ID do command/provider cung cấp. | Không luôn cố định giữa phiên bản. |
| `$_.CategoryInfo` | Loại lỗi, ví dụ ObjectNotFound. | Giúp phân nhóm log. |
| `$_.InvocationInfo` | Vị trí/lệnh phát sinh khi có dữ liệu. | Có thể lộ path/argument. |
| `$_.ScriptStackTrace` | Stack script khi khả dụng. | Dùng chủ yếu để debug. |
| `$_.TargetObject` | Item liên quan nếu command cung cấp. | Không luôn khác null. |

### 7.3. Xem lớp lỗi gốc khi có wrapper

~~~powershell
try {
    [int]::Parse('not-an-integer') | Out-Null
}
catch {
    $outer = $_.Exception
    Write-Output ('outer type={0}' -f $outer.GetType().Name)

    if ($null -ne $outer.InnerException) {
        Write-Output ('inner type={0}' -f $outer.InnerException.GetType().Name)
    }
}
~~~

Output kiểu exception cụ thể phụ thuộc PowerShell/.NET. Không cố suy rằng mọi lỗi parse phát ra cùng lớp `FormatException` ở **lớp ngoài**; lời gọi .NET có thể được PowerShell bọc thành một exception khác.

### 7.4. $Error là lịch sử, không phải trạng thái thành công của lệnh hiện tại

`$Error` chứa các error records gần đây trong session. `$Error[0]` thường là lỗi mới nhất nhưng không nhất thiết thuộc lệnh bạn vừa muốn kiểm tra nếu command không tạo lỗi mới.

~~~powershell
# Không nên đánh giá lệnh chỉ bằng số lỗi lịch sử:
# Invoke-Operation
# if ($Error.Count -gt 0) { throw 'operation failed' }
~~~

Để biết một lệnh cụ thể có lỗi, sử dụng `-ErrorAction Stop` và `try/catch`, hoặc `-ErrorVariable` với phạm vi riêng.

### 7.5. -ErrorVariable thu thập non-terminating errors của command

~~~powershell
& {
    $operationErrors = @()

    Get-Item -LiteralPath './missing-lesson-demo-xyzz' -ErrorAction SilentlyContinue -ErrorVariable operationErrors | Out-Null

    Write-Output ('captured={0}' -f $operationErrors.Count)
}
~~~

Output thông thường:

~~~text
captured=1
~~~

Đây là cách ghi nhận lỗi được phép bỏ qua trong một bước xử lý hàng loạt. Nếu item bắt buộc tồn tại, dùng `-ErrorAction Stop` để không lỡ tiếp tục bằng output thiếu.

### 7.6. Không dump toàn bộ ErrorRecord vào log chia sẻ

`InvocationInfo`, exception message và stack có thể chứa path cá nhân hoặc dữ liệu nhạy cảm. Với log production, ghi **mã lỗi, category, loại exception, tác vụ và thông báo đã lọc**, không tự in toàn bộ `$_ | Format-List * -Force`.

## 8. Typed catch và phân loại lỗi có chủ đích

### 8.1. Ví dụ tự tạo các loại exception

~~~powershell
& {
    function Invoke-DemoFailure {
        param([ValidateSet('io', 'argument', 'other')][string]$Kind)

        switch ($Kind) {
            'io'       { throw [System.IO.IOException]::new('read failed') }
            'argument' { throw [System.ArgumentException]::new('bad input') }
            'other'    { throw [System.InvalidOperationException]::new('other') }
        }
    }

    foreach ($kind in @('io', 'argument', 'other')) {
        try {
            Invoke-DemoFailure -Kind $kind
        }
        catch [System.IO.IOException] {
            Write-Output 'handled: io'
        }
        catch [System.ArgumentException] {
            Write-Output 'handled: argument'
        }
        catch {
            Write-Output 'handled: fallback'
        }
    }
}
~~~

Kết quả:

~~~text
handled: io
handled: argument
handled: fallback
~~~

`catch [Type]` xử lý exception khớp Type hoặc lớp dẫn xuất; `catch {}` không nêu type là nhánh fallback. Đặt nhánh **cụ thể** trước nhánh rộng.

### 8.2. Một catch có thể nhóm nhiều loại exception

~~~powershell
try {
    # Thao tác thật được đặt ở đây.
}
catch [System.IO.IOException], [System.UnauthorizedAccessException] {
    Write-Warning 'resource cannot be accessed'
}
catch {
    throw
}
~~~

Đây là mẫu cấu trúc. Khi một cmdlet phát non-terminating error, phải nâng cấp lỗi đúng nơi cần thiết rồi mới bàn tới typed catch.

### 8.3. Chú ý lớp wrapper của PowerShell

PowerShell có thể bọc exception .NET hoặc lỗi cmdlet trong các lớp `MethodInvocationException` hoặc `ActionPreferenceStopException`. Typed catch ở lớp ngoài không nhất thiết khớp nguyên nhân gốc bên trong.

Nên:

1. Ghi lại type thực tế trong `$_.Exception.GetType().FullName` khi debug.
2. Kiểm tra `InnerException` nếu có.
3. Phân loại dựa vào hợp đồng ổn định của API và mã lỗi.
4. Có fallback `catch {}` để log ngắn và ném lại khi không thể phục hồi.

Không catch tất cả rồi giả định mọi lỗi đều là lỗi đầu vào. Permission, hỏng file, timeout và bug code cần những chiến lược khác nhau.

### 8.4. Exception nào có thể được phục hồi?

| Trường hợp | Phản ứng phù hợp |
|---|---|
| File optional không có | Dùng default **đã quy định**, ghi cảnh báo nếu cần. |
| File bắt buộc không có | Báo lỗi và ngừng thao tác phụ thuộc. |
| Permission denied | Dừng hoặc yêu cầu quyền hợp lệ, không âm thầm bỏ qua. |
| JSON bắt buộc sai schema | Dừng và nêu trường không hợp lệ. |
| Network timeout với thao tác idempotent | Có thể retry giới hạn, backoff theo hợp đồng. |
| API ngoài đã nhận request nhưng chưa rõ kết quả | Không retry mù quáng; cần idempotency hoặc tra trạng thái. |

## 9. Rethrow và bảo toàn ngữ cảnh lỗi

### 9.1. Ném lại lỗi hiện tại

~~~powershell
& {
    function Invoke-LowerLayer {
        try {
            throw [System.IO.IOException]::new('simulated read failure')
        }
        catch {
            Write-Verbose 'lower layer cannot recover' -Verbose
            throw
        }
    }

    try {
        Invoke-LowerLayer
    }
    catch {
        Write-Output 'upper layer received the failure'
    }
}
~~~

Kết quả có dòng verbose và:

~~~text
upper layer received the failure
~~~

`throw` **không có đối số trong catch** là mẫu rethrow lỗi hiện tại. Nó giúp giữ ngữ cảnh gốc tốt hơn việc ném một string mới không cần thiết.

### 9.2. Nuốt lỗi là một quyết định nghiệp vụ, không phải mặc định

~~~powershell
# Mẫu rủi ro:
# try {
#     Invoke-RequiredOperation
# }
# catch {
#     Write-Output 'operation failed'
# }
# Write-Output 'all done'
~~~

Nếu caller cần biết bước bắt buộc đã thất bại, chỉ ghi `operation failed` rồi chạy tiếp có thể làm CI hiểu nhầm là thành công. Nếu chưa có cách phục hồi, `throw` hoặc cơ chế báo lỗi rõ là lựa chọn đúng hơn.

### 9.3. Bọc lỗi bằng ngữ cảnh nghiệp vụ

Tầng điều phối có thể cần báo “không thể tải cấu hình cho tác vụ X”, đồng thời giữ exception gốc. Một cách là tạo exception mới với `InnerException`:

~~~powershell
& {
    try {
        try {
            throw [System.IO.IOException]::new('low-level demo')
        }
        catch {
            $cause = $_.Exception
            throw [System.InvalidOperationException]::new(
                'Cannot load required demo configuration',
                $cause
            )
        }
    }
    catch {
        Write-Output ('wrapped={0}' -f $_.Exception.GetType().Name)
        Write-Output ('cause-present={0}' -f
            ($null -ne $_.Exception.InnerException))
    }
}
~~~

Ở ứng dụng thật, thông điệp exception có thể chứa token, URL chứa credential hoặc path cá nhân. Chỉ đưa ngữ cảnh an toàn vào log và không xuất nguyên exception nội bộ cho người dùng cuối.

## 10. finally để quản lý tài nguyên đúng vòng đời

### 10.1. finally chạy trên đường thành công và lỗi

~~~powershell
& {
    foreach ($scenario in @('success', 'failure')) {
        $resourceOpen = $false

        try {
            $resourceOpen = $true
            Write-Output ("start: {0}" -f $scenario)
            if ($scenario -eq 'failure') {
                throw 'simulated failure'
            }
            Write-Output 'work completed'
        }
        catch {
            Write-Output 'error handled'
        }
        finally {
            if ($resourceOpen) {
                Write-Output 'resource closed'
            }
        }
    }
}
~~~

Kết quả:

~~~text
start: success
work completed
resource closed
start: failure
error handled
resource closed
~~~

Mẫu có biến `$resourceOpen` giúp tránh cleanup một tài nguyên **chưa mở thành công**.

### 10.2. Dùng Dispose cho đối tượng IDisposable

~~~powershell
& {
    $stream = $null
    try {
        $stream = [System.IO.MemoryStream]::new()
        $stream.WriteByte(65)
        Write-Output ('stream length={0}' -f $stream.Length)
    }
    finally {
        if ($null -ne $stream) {
            $stream.Dispose()
        }
    }
}
~~~

Kết quả:

~~~text
stream length=1
~~~

`MemoryStream` là tài nguyên trong bộ nhớ, nên lab không ghi file. Với `FileStream` hoặc kết nối database thật, `Dispose()` cần nằm ở đường cleanup dù thao tác giữa chừng ném exception.

### 10.3. return trong try vẫn đi qua finally

~~~powershell
& {
    $trace = [System.Collections.Generic.List[string]]::new()

    function Get-DemoResult {
        try {
            $trace.Add('try')
            return 'result'
        }
        finally {
            $trace.Add('finally')
        }
    }

    $value = Get-DemoResult
    $trace
    Write-Output ('value={0}' -f $value)
}
~~~

Kết quả theo thứ tự hiển thị thường là:

~~~text
try
finally
value=result
~~~

Mẫu ghi dấu vào danh sách để chứng minh `finally` chạy trước khi hàm hoàn tất, tránh phụ thuộc thứ tự hiển thị của pipeline khi `return` phát output. Ý nghĩa chính: **finally được thực thi khi rời try theo đường điều khiển bình thường**.

### 10.4. finally có thể tự thất bại

Nếu `Dispose()` hoặc dọn file gặp lỗi, exception từ bước cleanup có thể ảnh hưởng hoặc che khuất lỗi nghiệp vụ ban đầu. Khi cần ghi nhận cả hai:

- Giữ lại ErrorRecord gốc nếu có.
- Thử cleanup trong `finally` bằng `try/catch` riêng.
- Báo lỗi cleanup ở kênh phù hợp.
- Không âm thầm coi transaction an toàn chỉ vì một bước dọn đã được gọi.

**Tránh:** `return` hoặc `throw` không cần thiết ở giữa `finally` nếu nó làm mất thông tin lỗi gốc.

## 11. Giới hạn của finally khi script bị ngắt

### 11.1. Điều gì được bảo đảm trong vòng đời PowerShell?

Theo tài liệu PowerShell, `finally` được chạy khi rời khối `try`, kể cả nếu:

- Không có lỗi.
- Lỗi đã được `catch` xử lý.
- Lỗi chưa xử lý đang lan lên caller.
- Luồng điều khiển dùng `return` hoặc `exit` theo quy tắc unwind của PowerShell.
- Người dùng nhấn Ctrl+C để **dừng pipeline**, trong nhiều tình huống engine vẫn chạy `finally` trước khi hoàn tất việc dừng.

**Ngoại lệ quan trọng:** Khi nhấn Ctrl+C, PowerShell có thể hủy việc hiển thị **pipeline output**. Vì thế một dòng `Write-Output 'cleanup done'` bên trong `finally` có thể **không xuất hiện** dù code cleanup thật sự đã chạy. Không dùng một dòng output bị thiếu làm bằng chứng chắc chắn rằng `finally` đã bị bỏ qua.

### 11.2. Khi nào finally không thể cứu tình huống?

Không thể trông chờ `finally` chạy nếu:

1. Process bị dừng cưỡng bức bằng `TerminateProcess` / `Stop-Process` trên Windows hoặc `SIGKILL` trên Unix.
2. Máy mất điện, kernel crash, ổ đĩa lỗi hoặc process runtime bị phá hủy đột ngột.
3. Script **chưa parse thành công** đến mức cấu trúc try/finally có thể thực thi.
4. Host hoặc process bị hủy mà engine không có cơ hội unwind code.

Do đó cần thiết kế **khôi phục sau crash**: file tạm được đánh dấu chưa hoàn tất, giao dịch có commit/rollback, thao tác idempotent và supervisor giám sát.

### 11.3. Đừng bấm Ctrl+C trong bài lab để “chứng minh” finally

Lab trong bài sử dụng `throw` giả lập và tài nguyên trong bộ nhớ để có kết quả lặp lại. Thử nghiệm Ctrl+C phụ thuộc host/terminal/SSH/CI; nếu muốn kiểm thử trong dự án thực, dùng harness có timeout và cơ chế kiểm tra tài nguyên độc lập thay vì phụ thuộc chữ in ra terminal.

### 11.4. finally không đồng nghĩa transaction

~~~text
try -> gửi request tới service ngoài
    -> kết nối bị mất, nhận exception
finally -> đóng connection cục bộ

Request bên ngoài có thể đã được service chấp nhận!
~~~

`finally` giải phóng tài nguyên **mình sở hữu**, không tự rollback giao dịch đã ghi thành công ở hệ thống khác. Nếu retry có thể gây ghi trùng, dùng idempotency key hoặc truy vấn trạng thái nghiệp vụ.

## 12. Error stream, output stream và pipeline

### 12.1. PowerShell truyền đối tượng, không chỉ dòng text

PowerShell có nhiều stream logic: Success (1), Error (2), Warning (3), Verbose (4), Debug (5), Information (6) ở các phiên bản hiện đại. `Write-Error` tạo ErrorRecord trên error stream; `Write-Output` đẩy đối tượng vào success pipeline.

| Stream | Ví dụ | Mục đích |
|---|---|---|
| 1 — Success | `Write-Output` | Kết quả để các command sau xử lý. |
| 2 — Error | `Write-Error` | ErrorRecord và xử lý lỗi. |
| 3 — Warning | `Write-Warning` | Cảnh báo không kết thúc. |
| 4 — Verbose | `Write-Verbose` | Thông tin chẩn đoán tùy mức bật. |
| 5 — Debug | `Write-Debug` | Debug khi được bật. |
| 6 — Information | `Write-Information` | Thông tin không phải dữ liệu kết quả. |

`Write-Host` sử dụng cơ chế hiển thị host/information stream trong PowerShell mới; không nên dùng nó để trả object cho pipeline dữ liệu.

### 12.2. Đừng trộn error stream vào pipeline dữ liệu nếu cần phân loại

~~~powershell
# Mẫu chỉ để minh họa chuyển stream:
# Get-Item './missing-path' 2>&1
~~~

`2>&1` có thể đưa các ErrorRecord vào stream success. Điều này đôi lúc hữu ích cho log, nhưng nếu pipeline sau chờ chỉ string/file object thì việc trộn ErrorRecord vào dữ liệu có thể làm nó xử lý sai.

### 12.3. Ẩn hiển thị lỗi không có nghĩa command thành công

~~~powershell
& {
    $items = Get-Item -LiteralPath './missing-demo-path-xyz' -ErrorAction SilentlyContinue
    Write-Output ('item count={0}' -f @($items).Count)
}
~~~

Kết quả:

~~~text
item count=0
~~~

Đây chỉ là “không nhận được item”, không phải xác minh file không cần thiết. Với một config bắt buộc, dùng `-ErrorAction Stop`, catch và báo status phù hợp.

### 12.4. ErrorRecord không nhất thiết là stderr của chương trình native

Một executable native có thể:

- Ghi text lên **stderr** nhưng trả exit code 0 (một số công cụ dùng stderr cho progress).
- Trả exit code khác 0 nhưng chỉ ghi text trên stdout.
- Ghi cảnh báo và lỗi theo quy ước riêng.

Vì vậy đừng coi “có dữ liệu trên stderr” là bằng chứng đủ để catch một terminating error PowerShell. Cần đọc **exit code và hợp đồng tool**.

## 13. Native executable: $LASTEXITCODE, $? và mã trả về

### 13.1. Trường hợp native command không tự tạo terminating error

Ví dụ chạy một PowerShell con như **chương trình native** để tạo mã 7:

~~~powershell
& {
    $executable = (Get-Process -Id $PID).Path
    if ([string]::IsNullOrEmpty($executable)) {
        throw 'Cannot determine executable path for demo'
    }

    & $executable -NoProfile -NonInteractive -Command 'exit 7'
    $code = $LASTEXITCODE
    Write-Output ('native exit code={0}' -f $code)
}
~~~

Kết quả trong môi trường phù hợp thường là:

~~~text
native exit code=7
~~~

**Lưu ý:** Một số host hoặc hệ điều hành không cho đọc `(Get-Process -Id $PID).Path`; khi đó bài lab có thể dùng đường dẫn `pwsh.exe` hoặc `powershell.exe` đã xác minh riêng. Không đoán đường dẫn executable của hệ thống.

### 13.2. $LASTEXITCODE dùng cho native process

Sau khi một chương trình native hoàn tất, `$LASTEXITCODE` chứa mã thoát của nó theo quy tắc PowerShell. Đọc/ghi nó **ngay sau lệnh native** vì một lệnh native khác có thể cập nhật giá trị.

~~~powershell
# Mẫu sử dụng trong script thực:
# & $program @arguments
# $code = $LASTEXITCODE
# if ($code -ne 0) { throw "Native command failed: $code" }
~~~

Hợp đồng của từng executable rất quan trọng: có công cụ dùng mã 1 hoặc các mã khác để biểu thị trạng thái **không nhất thiết lỗi** (ví dụ tìm kiếm không có kết quả, hoặc tiện ích có mã cảnh báo). Đừng coi mọi nonzero là fatal nếu công cụ có bảng mã riêng.

### 13.3. $? là Boolean trạng thái lệnh gần nhất

`$?` thể hiện thành công/thất bại gần nhất theo quy tắc PowerShell, **không phải exit code số** như `$?` trong Bash.

~~~powershell
Write-Output 'ok' | Out-Null
Write-Output ('last command success={0}' -f $?)
~~~

Kết quả:

~~~text
last command success=True
~~~

Chú ý lệnh mới cũng có thể cập nhật `$?`; vì vậy kiểm tra ngay sau thao tác cần quan sát. Sự khác biệt trong cách dấu ngoặc/biểu thức con bảo toàn `$?` cũng từng thay đổi giữa Windows PowerShell 5.1 và PowerShell 7.

### 13.4. Tùy chọn $PSNativeCommandUseErrorActionPreference

Ở các phiên bản PowerShell 7 hỗ trợ biến `$PSNativeCommandUseErrorActionPreference`, khi nó là `$true`, native command trả nonzero có thể phát lỗi theo `$ErrorActionPreference`.

~~~powershell
& {
    if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
        $PSNativeCommandUseErrorActionPreference = $true
        $ErrorActionPreference = 'Stop'

        try {
            # Ví dụ có chủ đích: khi gọi native app trả nonzero,
            # chế độ này có thể làm error thành terminating.
            # & $program @arguments
        }
        catch {
            Write-Warning 'Native command failed'
        }
    }
}
~~~

Nếu biến không tồn tại hoặc feature chưa được hỗ trợ ở phiên bản đang chạy, không tự áp quy tắc đó cho Windows PowerShell 5.1. Hãy dùng `$LASTEXITCODE` theo hợp đồng của tool để có cách kiểm soát tương thích rộng hơn.

### 13.5. Vì sao không mặc định bật native error preference ở mọi script?

Một số executable có ý nghĩa riêng cho mã nonzero. Chẳng hạn một công cụ sao chép/phân tích có thể dùng mã để báo “đã có khác biệt” chứ không phải “thất bại”. Tắt hoặc điều chỉnh tùy chọn native error handling **trong scope hẹp** khi tool có quy ước đặc biệt, rồi tự kiểm tra mã trả về của nó.

### 13.6. Không lẫn mã exit của tool với lỗi của cmdlet

| Tác vụ | Công cụ kiểm tra |
|---|---|
| `Get-Item` phát non-terminating error | `-ErrorAction Stop` và `catch`. |
| `throw` từ function | `catch` hoặc để lan lên caller. |
| Native executable trả mã 7 | `$LASTEXITCODE`. |
| Lệnh vừa chạy thành công theo PowerShell | `$?`, đọc ngay và hiểu phiên bản. |
| Script được chạy trong CI qua `pwsh -File` | Exit status của process PowerShell và hợp đồng script/host. |

Trong CI, một script có thể ghi `Write-Error` nhưng vẫn hoàn tất bình thường nếu không biến nó thành terminating error hoặc tự báo exit code nonzero phù hợp. Đây là lý do **xử lý lỗi** phải đi liền với **hợp đồng exit status**.

## 14. Advanced function: WriteError và ThrowTerminatingError

### 14.1. Vì sao advanced functions có API riêng?

Khi tạo function có `[CmdletBinding()]`, biến `$PSCmdlet` cung cấp API ghi và xử lý lỗi theo mô hình cmdlet:

- `$PSCmdlet.WriteError($errorRecord)`: tạo non-terminating error; caller có thể quyết định `-ErrorAction`.
- `$PSCmdlet.ThrowTerminatingError($errorRecord)`: phát **statement-terminating error** khi function không thể tiếp tục. Hành vi này khác `throw` ở mức scope/engine.
- `throw`: thường dùng khi cần script-terminating error lan toàn call stack trừ khi được catch.

Những phân biệt này quan trọng khi xây công cụ tái sử dụng: function nên cho caller quyết định khi nào nâng một item-error thành lỗi dừng cả workflow.

### 14.2. Viết ErrorRecord với ErrorCategory và error ID

~~~powershell
function Test-LessonInput {
    [CmdletBinding()]
    param([string]$Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        $exception = [System.ArgumentException]::new('Name cannot be empty')
        $record = [System.Management.Automation.ErrorRecord]::new(
            $exception,
            'NameMissing',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Name
        )
        $PSCmdlet.WriteError($record)
        return
    }

    Write-Output ('accepted: {0}' -f $Name)
}

& {
    Test-LessonInput -Name '' -ErrorAction SilentlyContinue
    Test-LessonInput -Name 'demo'
}
~~~

Kết quả hiển thị:

~~~text
accepted: demo
~~~

Lần đầu có non-terminating error nhưng `SilentlyContinue` ẩn thông báo; lần hai trả dữ liệu hợp lệ. **Không** lặp cách ẩn lỗi này ở production khi item lỗi là bắt buộc.

### 14.3. ThrowTerminatingError với ErrorRecord riêng

~~~powershell
function Assert-LessonArgument {
    [CmdletBinding()]
    param([string]$Name)

    if ([string]::IsNullOrWhiteSpace($Name)) {
        $record = [System.Management.Automation.ErrorRecord]::new(
            [System.ArgumentException]::new('Name must not be blank'),
            'MissingRequiredName',
            [System.Management.Automation.ErrorCategory]::InvalidArgument,
            $Name
        )
        $PSCmdlet.ThrowTerminatingError($record)
    }

    Write-Output ('valid: {0}' -f $Name)
}

& {
    try {
        Assert-LessonArgument -Name '' -ErrorAction Stop
    }
    catch {
        Write-Output ('handled category={0}' -f $_.CategoryInfo.Category)
    }
}
~~~

Kết quả:

~~~text
handled category=InvalidArgument
~~~

`ThrowTerminatingError` không giống một `Write-Error` đơn thuần. Tài liệu Microsoft nêu khác biệt giữa `-ErrorAction` và `$ErrorActionPreference` đối với statement-terminating errors; không viết script dựa trên một phép suppression không được kiểm tra rõ.

### 14.4. Khi nào dùng throw thay vì ThrowTerminatingError?

| Loại code | Gợi ý |
|---|---|
| Script điều phối, mọi bước phụ thuộc thành công | `throw` khi điều kiện quan trọng không đạt. |
| Advanced function xử lý từng pipeline item | `$PSCmdlet.WriteError()` cho item có thể bỏ qua. |
| Advanced function không thể tiếp tục xử lý hiện tại | `$PSCmdlet.ThrowTerminatingError()` khi muốn cung cấp ErrorRecord có ID/category. |
| Caller muốn quyết định policy | Để API phát lỗi đúng kiểu, caller chọn `-ErrorAction Stop` và catch ở ranh giới. |

Không biến **mọi** lỗi thành terminating error nếu function được thiết kế xử lý hàng trăm item độc lập; ngược lại không trả result giả khi dữ liệu bắt buộc đã lỗi.

## 15. Workflow thực tế: đọc file cấu hình bắt buộc

### 15.1. Mục tiêu và đường đi

Giả sử script cần đọc một file JSON cấu hình, parse dữ liệu rồi sử dụng. Quy trình hợp lý:

~~~text
Path do caller truyền
        |
        v
Kiểm tra path không rỗng
        |
        v
Get-Content -LiteralPath -Raw -ErrorAction Stop
        |
        v
ConvertFrom-Json -ErrorAction Stop
        |
        v
Validate schema / required fields
        |
    Thành công? ---- Không --> terminating error
        |
       Có
        |
        v
Trả object cấu hình
        |
        v
Caller tiếp tục tác vụ
~~~

### 15.2. Function mẫu đọc JSON

~~~powershell
function Read-RequiredJsonConfig {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if ([string]::IsNullOrWhiteSpace($Path)) {
        throw [System.ArgumentException]::new('Config path is empty')
    }

    try {
        $json = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
        $config = ConvertFrom-Json -InputObject $json -ErrorAction Stop

        if ($null -eq $config) {
            throw [System.InvalidDataException]::new('Config parsed as null')
        }

        return $config
    }
    catch {
        # Không sửa dữ liệu hoặc nuốt lỗi; caller có thông tin gốc.
        throw
    }
}
~~~

**Lưu ý:** Cần thêm kiểm tra các field bắt buộc theo schema ứng dụng. Việc JSON parse thành công chưa chứng minh cấu hình hợp lệ; `{}` cũng là JSON nhưng có thể thiếu tất cả các key cần thiết.

### 15.3. Gọi function trong try

~~~powershell
& {
    $path = './lesson-config-not-present-demo-2026.json'

    try {
        $config = Read-RequiredJsonConfig -Path $path
        Write-Output 'config loaded'
    }
    catch {
        Write-Warning ('config could not be loaded: {0}' -f
            $_.Exception.GetType().Name)
    }
}
~~~

Đây là ví dụ **file không tồn tại** để quan sát catch; không tạo, xóa hoặc ghi file thật. Nếu vô tình file cùng tên tồn tại, kết quả có thể khác, nên trong lab chuyên biệt bên dưới sẽ sử dụng tên ngẫu nhiên.

### 15.4. Tại sao -LiteralPath?

`-LiteralPath` yêu cầu cmdlet hiểu path như chuỗi **không mở rộng wildcard**, tránh `[`, `]` hoặc `*` trong tên file bị diễn giải như pattern. Vẫn phải kiểm soát quyền truy cập, đường dẫn được phép và các vấn đề traversal nếu input đến từ người không đáng tin.

### 15.5. Khi nào cần finally trong workflow đọc file?

`Get-Content` thường tự đóng handle khi cmdlet kết thúc, nên ví dụ ở trên không phải tự giải phóng FileStream. Nếu tự mở FileStream, kết nối hoặc temp file, cần `finally`:

~~~powershell
& {
    $stream = $null
    try {
        $stream = [System.IO.MemoryStream]::new()
        $stream.WriteByte(42)
        Write-Output 'processing completed'
    }
    finally {
        if ($null -ne $stream) {
            $stream.Dispose()
        }
    }
}
~~~

Đây là tài nguyên trong **memory**, an toàn cho lab. Với file thật, chỉ ghi vào workspace/đường dẫn được phép và có kế hoạch tránh ghi đè.

## 16. Kiểm thử error contract: không chỉ nhìn dòng chữ màu đỏ

### 16.1. Ba điều cần đo

Với function/cmdlet có thể thất bại, kiểm tra:

1. **Flow:** Có chạy vào `catch` không? Code phía sau lỗi có chạy không?
2. **Data:** Có trả object hợp lệ hay chỉ là `$null` / collection rỗng?
3. **Status:** Caller/CI nhận exception hoặc mã thoát nào? Có bị handler nuốt lỗi không?

~~~powershell
& {
    $caught = $false
    $continuedInsideTry = $false

    try {
        Write-Error 'demo' -ErrorAction Stop
        $continuedInsideTry = $true
    }
    catch {
        $caught = $true
    }

    Write-Output ('caught={0}' -f $caught)
    Write-Output ('continued-inside-try={0}' -f $continuedInsideTry)
}
~~~

Kết quả:

~~~text
caught=True
continued-inside-try=False
~~~

Test đo **hành vi điều khiển luồng**, không phụ thuộc màu text hoặc message do host hiển thị.

### 16.2. Đừng tin exit 0 nếu catch nuốt lỗi

~~~powershell
# Mẫu rủi ro, không chạy job thật:
# try {
#     Invoke-MandatoryDeployment -ErrorAction Stop
# }
# catch {
#     Write-Warning 'deployment failed'
# }
# # Script có thể đi tới cuối và được host coi thành công.
~~~

Nếu deployment lỗi, handler phải trả trạng thái thất bại hoặc rethrow, trừ khi có phục hồi thực sự.

### 16.3. -File, -Command và host có quy tắc exit status riêng

`pwsh -File`, `powershell.exe -File` và `pwsh -Command` có quy tắc xử lý exit status theo kiểu gọi và phiên bản. Nếu script dùng `exit N`, gặp terminating error chưa xử lý hoặc hoàn thành thông thường thì caller sẽ thấy các kết quả khác nhau.

Để CI đáng tin, hãy làm lỗi bắt buộc thành terminating error, chỉ catch khi có phục hồi, kiểm tra status của chương trình native và thử gọi script từ **process PowerShell mới** trong đúng pipeline vận hành.

### 16.4. Đừng viết test phụ thuộc message tiếng Anh

Exception message có thể được bản địa hóa hoặc thay đổi theo PowerShell/.NET. Ưu tiên loại exception, error ID, category và hậu điều kiện khi chúng có hợp đồng ổn định; không so khớp toàn bộ đoạn văn tiếng Anh.

## 17. Lab 1: non-terminating và terminating error

**Mục tiêu:** Xác minh điều kiện để catch chạy. Lab chỉ tạo lỗi giả `Write-Error` trong PowerShell, không đọc/xóa file hệ thống.

### 17.1. Chạy toàn khối

~~~powershell
& {
    function Invoke-DemoCommand {
        param([ValidateSet('continue', 'stop', 'throw')][string]$Mode)

        Write-Output ('begin={0}' -f $Mode)

        try {
            switch ($Mode) {
                'continue' {
                    Write-Error 'demo non-terminating' -ErrorAction SilentlyContinue
                }
                'stop' {
                    Write-Error 'demo escalated' -ErrorAction Stop
                }
                'throw' {
                    throw 'demo script-terminating'
                }
            }
            Write-Output 'inside-try: after error'
        }
        catch {
            Write-Output 'catch: entered'
        }
        finally {
            Write-Output 'finally: entered'
        }

        Write-Output ('after-block={0}' -f $Mode)
    }

    # Giữ preference ở mức bình thường trong lab, không phụ thuộc
    # thiết lập SilentlyContinue/Ignore có thể có trong terminal cha.
    $ErrorActionPreference = 'Continue'

    Invoke-DemoCommand -Mode continue
    Invoke-DemoCommand -Mode stop
    Invoke-DemoCommand -Mode throw
}
~~~

### 17.2. Kết quả dự kiến

~~~text
begin=continue
inside-try: after error
finally: entered
after-block=continue
begin=stop
catch: entered
finally: entered
after-block=stop
begin=throw
catch: entered
finally: entered
after-block=throw
~~~

### 17.3. Giải thích

- Với `continue`, `Write-Error -ErrorAction SilentlyContinue` là lỗi **không kết thúc** nên `catch` không chạy.
- Với `stop`, `-ErrorAction Stop` nâng lỗi lên terminating error; dòng còn lại trong `try` bị bỏ qua.
- Với `throw`, lỗi được ném trực tiếp vào handler phù hợp.
- `finally` chạy trong cả ba trường hợp; code sau khối cũng chạy vì lỗi đã xử lý hoặc được bỏ qua có chủ đích.

### 17.4. Bài tập

1. Bỏ `-ErrorAction SilentlyContinue` ở nhánh đầu. Catch có chạy không khi preference mặc định Continue? **Không**, nhưng lỗi sẽ được hiển thị.
2. Đổi nhánh `stop` thành `Write-Warning`. Catch có chạy không? **Không**.
3. Bỏ `catch` và chỉ giữ `finally`. Với `throw`, lỗi sẽ đi đâu? **Lan lên caller sau cleanup**.
4. Trong scope con, đặt `$ErrorActionPreference='Stop'` trước `Write-Error` không có `-ErrorAction`. Catch có chạy không? **Có**.
5. Thêm biến đánh dấu sau `Write-Error -ErrorAction Stop`. Nó có được gán không? **Không**, code trong try đã bị ngắt.

**Tiêu chí đạt:** Dự đoán đúng khi nào catch chạy mà không dựa vào màu thông báo lỗi.

## 18. Lab 2: cleanup tài nguyên trong bộ nhớ

**Mục tiêu:** Chứng minh `Dispose` trong `finally` diễn ra dù thao tác thành công hay lỗi, không ghi file hoặc mở kết nối thật.

### 18.1. Chạy code

~~~powershell
& {
    function Invoke-MemoryOperation {
        param([bool]$ShouldFail)

        $stream = $null
        $disposed = $false

        try {
            $stream = [System.IO.MemoryStream]::new()
            $stream.WriteByte(65)

            if ($ShouldFail) {
                throw [System.InvalidOperationException]::new('demo failure')
            }
            Write-Output 'operation=success'
        }
        catch {
            Write-Output 'operation=failed-handled'
        }
        finally {
            if ($null -ne $stream) {
                $stream.Dispose()
                $disposed = $true
            }
            Write-Output ('disposed={0}' -f $disposed)
        }
    }

    Invoke-MemoryOperation -ShouldFail:$false
    Invoke-MemoryOperation -ShouldFail:$true
}
~~~

### 18.2. Kết quả dự kiến

~~~text
operation=success
disposed=True
operation=failed-handled
disposed=True
~~~

### 18.3. Phân tích

`MemoryStream` trong ví dụ không tạo file. `finally` kiểm tra tài nguyên đã tạo hay chưa trước khi gọi `Dispose`. Với connection/file thật, mẫu tương tự giúp tránh resource leak trên đường lỗi **mà engine có cơ hội xử lý**, nhưng không chống được force kill hay crash.

### 18.4. Tự thay đổi

1. Gây lỗi **trước** khi tạo `MemoryStream`. Vì sao điều kiện `$null -ne $stream` quan trọng?
2. Bỏ `catch` bên trong function nhưng đặt `try/catch` phía ngoài. Cleanup có diễn ra không? **Có**, rồi lỗi lan lên caller.
3. Nếu `Dispose` tự ném lỗi, điều gì xảy ra? **Lỗi cleanup có thể che lỗi cũ**; cần chiến lược giữ cả hai thông tin.
4. Nếu thay tài nguyên bằng file/socket thật, có nên dùng path và endpoint bất kỳ không? **Không**, chỉ trong môi trường lab được phép.

## 19. Lab 3: mã thoát của native command và catch

**Mục tiêu:** Quan sát một native executable **cố ý trả mã 7**, phân biệt `$LASTEXITCODE` với `try/catch`. Lab không thay đổi file, biến hệ thống hoặc process không thuộc bài.

### 19.1. Chạy ở Windows PowerShell hoặc PowerShell 7

~~~powershell
& {
    # Trên PS phiên bản hỗ trợ biến này, vô hiệu hóa trong scope lab
    # để minh họa cách xử lý mã native truyền thống.
    if (Test-Path Variable:PSNativeCommandUseErrorActionPreference) {
        $PSNativeCommandUseErrorActionPreference = $false
    }

    $isWindowsPlatform =
        ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT)

    if ($isWindowsPlatform) {
        & cmd.exe /D /C 'exit /B 7'
    }
    else {
        & sh -c 'exit 7'
    }

    $code = $LASTEXITCODE
    Write-Output ('native-exit={0}' -f $code)

    try {
        if ($code -ne 0) {
            throw ('native command failed: {0}' -f $code)
        }
        Write-Output 'native command succeeded'
    }
    catch {
        Write-Output 'caught because the script explicitly threw'
    }
}
~~~

### 19.2. Kết quả dự kiến

~~~text
native-exit=7
caught because the script explicitly threw
~~~

### 19.3. Vì sao phải kiểm tra $LASTEXITCODE?

Native process `cmd.exe` hoặc `sh` kết thúc với mã 7. Trong chế độ error handling truyền thống, PowerShell không tự biến mã đó thành exception cho `catch`. Đoạn `if ($code -ne 0) { throw ... }` tạo error contract rõ ràng.

**Cẩn trọng:** Với các bản PowerShell có `$PSNativeCommandUseErrorActionPreference`, nếu chính sách native error được bật và preference là `Stop`, nonzero có thể được chuyển thành terminating error **trước** khi code tới dòng đọc `$LASTEXITCODE`. Lab vô hiệu hóa chính sách đó trong scope con để thử hành vi truyền thống.

### 19.4. Câu hỏi thực hành

1. Đổi mã 7 thành 0. Lệnh `throw` có chạy không? **Không**.
2. Bỏ `if ($code -ne 0)`. Với chế độ truyền thống, `catch` có tự chạy chỉ vì native return 7 không? **Không**.
3. Vì sao phải lưu `$code = $LASTEXITCODE` ngay sau native command? **Một native command khác có thể ghi đè giá trị**.
4. Nếu tool quy định mã 1 nghĩa là “không có kết quả” nhưng không phải lỗi fatal, có nên throw vô điều kiện cho mọi nonzero? **Không**; tuân theo bảng mã của tool.

### 19.5. Giới hạn môi trường

Ví dụ giả định có `cmd.exe` trên Windows hoặc `sh` trên nền tảng Unix. Nếu môi trường container hạn chế thiếu công cụ, hãy bỏ qua lab này thay vì thay executable tùy tiện. Đoạn chạy chỉ tạo **process con thoát ngay**, không dừng/chạm process của người dùng khác.

## 20. Các chính sách lỗi cần xác định trước khi viết script

### 20.1. Một item lỗi trong pipeline

Nếu đang xử lý hàng trăm item, cần quyết định **dừng toàn bộ** hay tiếp tục với phần hợp lệ. Không tự suy rằng xử lý được 99 item nghĩa tác vụ thành công.

~~~powershell
& {
    $failures = [System.Collections.Generic.List[string]]::new()

    foreach ($item in @('valid', 'invalid', 'valid-again')) {
        try {
            if ($item -eq 'invalid') {
                throw 'invalid demo item'
            }
            Write-Output ('processed={0}' -f $item)
        }
        catch {
            $failures.Add($item)
        }
    }

    Write-Output ('failed-count={0}' -f $failures.Count)
}
~~~

Kết quả:

~~~text
processed=valid
processed=valid-again
failed-count=1
~~~

Caller cần biết đây là **partial success**. Nếu kết quả phải đầy đủ thì một item thất bại có thể phải làm toàn bộ tác vụ nonzero.

### 20.2. Retry phải có giới hạn và bảo đảm tính idempotent

Chỉ retry những lỗi được xác định là tạm thời. Không tự retry upload/thanh toán/ghi dữ liệu nếu chưa rõ server đã nhận lần trước hay chưa. Cần timeout, số lượt tối đa, backoff và idempotency key khi phù hợp.

### 20.3. Background job và remoting là ranh giới riêng

`Start-Job`, `Start-ThreadJob` và `Invoke-Command` có thể thực thi tại process/runspace/session khác. `try/catch` quanh **lệnh tạo job** không bắt hết lỗi **phát sinh sau đó** trong job. Cần đọc trạng thái job, `Receive-Job`, ErrorRecord và kết quả thực tế.

### 20.4. WhatIf và StrictMode không thay cho xử lý lỗi

`-WhatIf` chỉ xem trước hành động đối với cmdlet hỗ trợ `ShouldProcess`; không bảo đảm thao tác thật sẽ thành công. `Set-StrictMode` giúp phát hiện một số lỗi code, nhưng không tự quản lý timeout, I/O hay cleanup.

### 20.5. Không trông chờ catch chạy khi command treo vô hạn

Nếu một operation vẫn đang chờ và không phát lỗi, `catch` chưa thể xử lý. Hãy thiết kế timeout/cancellation ở API hoặc supervisor, rồi xác minh trạng thái sau khi hết thời gian.

## 21. Lỗi thường gặp và cách chẩn đoán

### 21.1. “Có lỗi đỏ nhưng catch không chạy”

**Nguyên nhân:** Cmdlet phát non-terminating error với preference `Continue`. **Sửa:** Đặt `-ErrorAction Stop` trên thao tác bắt buộc hoặc kiểm tra ErrorRecord/result riêng.

### 21.2. “Tôi đã có try, tại sao dòng sau lỗi vẫn chạy?”

**Nguyên nhân:** `try` không tự nâng mọi non-terminating error. **Sửa:** Phân loại lỗi, áp `Stop` khi cần chuyển luồng sang catch.

### 21.3. “Write-Error và throw cho kết quả khác nhau”

**Nguyên nhân:** `Write-Error` thường non-terminating; `throw` tạo script-terminating error mặc định. **Sửa:** Chọn phương thức theo error contract.

### 21.4. “Native command trả 7 nhưng catch không chạy”

**Nguyên nhân:** Exit code native khác cơ chế ErrorRecord của cmdlet theo nhiều phiên bản. **Sửa:** Đọc `$LASTEXITCODE` và ném lỗi khi mã vi phạm contract; tìm hiểu native preference nếu phiên bản hỗ trợ.

### 21.5. “Đặt ErrorActionPreference rồi ảnh hưởng cả phiên”

**Nguyên nhân:** Sửa ở scope quá rộng. **Sửa:** Dùng `-ErrorAction Stop` cục bộ hoặc khoanh vùng trong `& { ... }`.

### 21.6. “SilentlyContinue khiến CI báo success giả”

**Nguyên nhân:** Chỉ ẩn lỗi, không kiểm tra dữ liệu. **Sửa:** Không suppress lỗi bắt buộc; ghi nhận failure và đặt exit status phù hợp.

### 21.7. “Typed catch không khớp FormatException”

**Nguyên nhân:** Exception có thể được PowerShell bọc trong `MethodInvocationException`. **Sửa:** Kiểm tra lớp ngoài và `InnerException` rồi thiết kế handler phù hợp.

### 21.8. “Catch mọi lỗi rồi trả về output rỗng”

**Nguyên nhân:** Catch tổng quát đã nuốt lỗi quan trọng. **Sửa:** Chỉ phục hồi với fallback hợp lệ; nếu không, `throw` lại.

### 21.9. “Finally không chạy khi process bị Stop-Process”

**Nguyên nhân:** Forced termination không cho runtime unwind. **Sửa:** Dùng shutdown hợp tác và khôi phục sau crash.

### 21.10. “Bấm Ctrl+C không thấy dòng Write-Output trong finally”

**Nguyên nhân:** Output của pipeline bị ngắt dù finally có thể đã chạy. **Sửa:** Kiểm chứng qua trạng thái tài nguyên, không dựa chỉ vào dòng chữ.

### 21.11. “Cleanup gây lỗi và lỗi ban đầu không còn rõ”

**Nguyên nhân:** `finally` tự phát exception mới. **Sửa:** Ghi nhận cả lỗi nghiệp vụ và cleanup, tránh `return`/`throw` không cần thiết trong finally.

### 21.12. “Tôi dùng $? để lấy exit code 7”

**Nguyên nhân:** `$?` là Boolean PowerShell. **Sửa:** Dùng `$LASTEXITCODE` ngay sau native command.

### 21.13. “Đọc $Error[0] mà thấy lỗi cũ”

**Nguyên nhân:** `$Error` là lịch sử error records. **Sửa:** Kiểm tra status từ lệnh hiện tại, hoặc thu thập `-ErrorVariable` riêng.

### 21.14. “Dùng -ErrorAction Ignore và không tìm thấy log”

**Nguyên nhân:** `Ignore` không ghi non-terminating error vào `$Error`. **Sửa:** Chỉ dùng khi việc bỏ qua lỗi đã được chấp nhận; nếu cần theo dõi, thu thập ErrorRecord.

### 21.15. “Write-Warning không làm catch chạy”

**Nguyên nhân:** Warning stream không phải terminating error. **Sửa:** Nếu bắt buộc ngừng, dùng `throw` hoặc terminating error phù hợp.

### 21.16. “ErrorAction Stop làm hỏng bước có lỗi dự kiến”

**Nguyên nhân:** Nâng cả lỗi có thể chấp nhận thành fatal. **Sửa:** Đặt policy theo từng command, không bật toàn cục vô điều kiện.

### 21.17. “Bị lỗi parse dù có try/catch”

**Nguyên nhân:** Một lỗi cú pháp có thể xảy ra **trước khi** cấu trúc try được thực thi. **Sửa:** Chạy lint/parse trong pipeline, test script bằng một process/harness khác; không kỳ vọng catch bên trong file cú pháp sai sẽ cứu chính file đó.

### 21.18. “Function có ErrorAction Stop nhưng bước nội bộ vẫn tiếp tục”

**Nguyên nhân:** Common parameter của advanced function không đơn giản thay preference trong mọi scope/module. **Sửa:** Kiểm tra `-ErrorAction Stop` tại các command thiết yếu bên trong.

### 21.19. “Log ErrorRecord làm lộ thông tin nhạy cảm”

**Nguyên nhân:** `InvocationInfo` hoặc exception message chứa path, input, token. **Sửa:** Redact trước khi log, tách thông báo công khai và debug nội bộ.

### 21.20. “Thêm catch rồi job trả exit 0 dù fail”

**Nguyên nhân:** Lỗi đã bị xử lý về mặt control flow nhưng chưa được **báo thất bại** cho caller. **Sửa:** Rethrow khi không phục hồi, hoặc dùng contract exit status ở script entrypoint.

### 21.21. “Catch lỗi network rồi retry nhiều lần tạo dữ liệu trùng”

**Nguyên nhân:** Không biết request trước đã thành công phía server chưa. **Sửa:** Sử dụng idempotency key, checkpoint và retry có giới hạn.

### 21.22. “Tôi nhận lỗi từ Start-Job muộn hơn catch”

**Nguyên nhân:** Job chạy bất đồng bộ, error phát sinh sau lời gọi tạo job. **Sửa:** Theo dõi job, `Receive-Job` và trạng thái kết thúc.

### 21.23. “Lỗi ở remote host không khớp exception type local”

**Nguyên nhân:** Remoting có thể serialize/wrap exception. **Sửa:** Phân loại qua error record, dữ liệu remote được trả và hợp đồng API.

### 21.24. “Dùng finally để rollback mọi thứ”

**Nguyên nhân:** Cleanup local không tự rollback remote transaction. **Sửa:** Thiết kế idempotency, transaction, checkpoint hoặc quy trình bù trừ theo hệ thống đích.

## 22. Câu hỏi tự kiểm tra

1. PowerShell khác Bash thế nào về mô hình ErrorRecord và exit status?
2. Non-terminating error có tự làm `catch` chạy không?
3. Phân biệt statement-terminating và script-terminating errors.
4. Khi nào nên đặt `-ErrorAction Stop`?
5. `-ErrorAction Stop` có tự áp dụng cho mọi native executable trên Windows PowerShell 5.1 không?
6. Giá trị mặc định phổ biến của `$ErrorActionPreference` là gì?
7. `SilentlyContinue` khác `Ignore` thế nào với non-terminating errors?
8. `Inquire` có phù hợp CI không?
9. Vì sao không đặt preference suppression toàn cục?
10. `Write-Error` khác `throw` như thế nào?
11. Khi nào dùng `Write-Warning` thay vì error?
12. Cấu trúc `try` cần có ít nhất phần nào kèm theo?
13. Trong cùng try có thể có nhiều typed catch không?
14. Tại sao `catch {}` nên đứng sau typed catch?
15. Trong catch, `$_` là kiểu thông tin gì?
16. `$_.Exception.InnerException` dùng để làm gì?
17. Vì sao không dùng `$Error.Count` để đo lệnh vừa chạy thành công?
18. `-ErrorVariable` hữu ích khi nào?
19. Khi nào nên dùng `throw` không đối số trong catch?
20. `finally` có chạy khi try thành công không?
21. `finally` có chạy khi error chưa xử lý lan ra outer catch không?
22. Tại sao không dùng việc không thấy output sau Ctrl+C để kết luận finally không chạy?
23. Vì sao forced termination khác đường cleanup bình thường?
24. `Dispose()` cần được gọi khi nào?
25. Nếu cleanup tự ném exception, lỗi gốc có thể bị ảnh hưởng không?
26. `$LASTEXITCODE` khác `$?` trong PowerShell như thế nào?
27. Tại sao cần đọc `$LASTEXITCODE` ngay sau native command?
28. `$PSNativeCommandUseErrorActionPreference` giúp gì trên các PowerShell 7 hỗ trợ nó?
29. Vì sao không throw với mọi mã native khác 0 mà chưa đọc hợp đồng tool?
30. Sự khác nhau giữa `$PSCmdlet.WriteError` và `$PSCmdlet.ThrowTerminatingError`?
31. Tại sao `Get-Content -LiteralPath -ErrorAction Stop` phù hợp với file bắt buộc?
32. Vì sao JSON parse thành công vẫn chưa chắc cấu hình hợp lệ?
33. Vì sao try/catch quanh `Start-Job` chưa bắt hết lỗi xảy ra bên trong job?
34. Catch có tự đặt timeout cho command không?
35. Nếu catch in warning rồi chạy tiếp, CI có chắc nhận failure không?

## 23. Đáp án gợi ý

1. PowerShell có error stream chứa ErrorRecord, trong khi Bash thường chủ yếu dựa vào exit status của command và stderr; không ánh xạ một–một.
2. Không; chỉ terminating error có thể chuyển vào catch.
3. Statement-terminating dừng statement hiện tại; script-terminating thường unwind toàn script/call stack trừ khi được xử lý.
4. Khi non-terminating error của một cmdlet phải được coi là thất bại bắt buộc, không được tiếp tục với kết quả thiếu.
5. Không; Windows PowerShell 5.1 cần kiểm tra mã native, ví dụ `$LASTEXITCODE`.
6. Thường là `Continue`.
7. `SilentlyContinue` thường vẫn ghi ErrorRecord vào `$Error`; `Ignore` không ghi non-terminating error tương ứng.
8. Thường không; CI không có người trực để trả lời prompt.
9. Vì nó có thể che cả lỗi bắt buộc, khiến CI báo thành công giả; preference còn có tác dụng vượt khỏi một lệnh.
10. `Write-Error` mặc định non-terminating; `throw` mặc định script-terminating.
11. Khi có điều kiện đáng chú ý nhưng vẫn có fallback hợp lệ hoặc công việc vẫn tiếp tục đúng.
12. Ít nhất một `catch` hoặc `finally`.
13. Có; PowerShell chọn handler có type khớp, xét thứ tự và lớp kế thừa.
14. Vì catch không type là fallback bắt được những lỗi còn lại.
15. ErrorRecord đang được catch xử lý.
16. Xem nguyên nhân sâu hơn nếu engine/method bọc exception gốc.
17. `$Error` là lịch sử, có thể chứa lỗi không liên quan đến lệnh hiện tại.
18. Khi muốn thu thập non-terminating errors riêng của một command mà vẫn tiếp tục xử lý.
19. Khi tầng hiện tại không thể phục hồi và muốn chuyển lỗi gốc lên caller.
20. Có.
21. Có; finally chạy trên đường unwind phù hợp rồi lỗi được xử lý ở tầng ngoài.
22. Vì Ctrl+C có thể hủy pipeline output dù finally vẫn được thực thi.
23. Force kill có thể bỏ qua runtime cleanup, không cho finally cơ hội chạy.
24. Khi tài nguyên được mở/tạo thành công và không còn cần, ngay cả khi bước giữa chừng lỗi.
25. Có; lỗi mới trong finally có thể che lấp hoặc thay đổi cách báo lỗi gốc.
26. `$LASTEXITCODE` là mã thoát số của native process; `$?` là Boolean trạng thái gần nhất của PowerShell.
27. Vì lệnh native kế tiếp có thể thay giá trị này.
28. Nó cho phép nonzero native exit phát lỗi theo preference ở các phiên bản hỗ trợ.
29. Vì công cụ có thể dùng nonzero cho trạng thái hợp lệ như “không tìm thấy kết quả”.
30. `WriteError` phát non-terminating ErrorRecord; `ThrowTerminatingError` yêu cầu chấm dứt statement trong mô hình cmdlet.
31. Nó coi lỗi đọc file thành terminating error để catch xử lý, và `-LiteralPath` tránh wildcard expansion.
32. JSON hợp cú pháp có thể thiếu field bắt buộc hoặc sai giá trị nghiệp vụ.
33. Job có thể chạy bất đồng bộ ở process/runspace khác; lỗi đến sau thời điểm tạo job.
34. Không; timeout/cancellation phải do API hoặc supervisor cung cấp.
35. Không; handler có thể đã nuốt terminating error và script kết thúc bình thường. Cần rethrow hoặc báo exit status theo contract.

## 24. Checklist trước khi đưa try/catch/finally vào automation

| Câu hỏi | Hành động kiểm tra |
|---|---|
| **Lỗi này có bắt buộc dừng tác vụ?** | Xác định error contract; không dùng catch chung để ẩn lỗi. |
| **Cmdlet thường tạo non-terminating error?** | Dùng `-ErrorAction Stop` cho bước bắt buộc. |
| **Đang dùng Windows PowerShell 5.1 hay PS7?** | Kiểm tra `$PSVersionTable.PSVersion` và native error behavior. |
| **Có dùng native executable?** | Đọc `$LASTEXITCODE` ngay sau lệnh và theo bảng mã riêng của tool. |
| **Có gán preference toàn cục?** | Tránh; dùng scope hẹp hoặc common parameter theo command. |
| **Có dùng SilentlyContinue/Ignore?** | Chỉ với lỗi được phép bỏ qua, giữ dấu vết nếu cần điều tra. |
| **Typed catch có đúng exception type?** | Kiểm tra wrapper và `InnerException`. |
| **Catch fallback có rethrow khi chưa phục hồi?** | Không nuốt lỗi bắt buộc và làm CI báo success giả. |
| **Có tài nguyên cần đóng?** | Đặt Dispose/Close trong finally, kiểm tra đã tạo tài nguyên trước khi dọn. |
| **Finally có thể tự lỗi?** | Có kế hoạch ghi nhận lỗi cleanup mà không mất thông tin lỗi gốc. |
| **Có bị force kill/crash?** | Không dựa vào finally như bảo đảm tuyệt đối; thiết kế recovery. |
| **Có rủi ro retry tạo dữ liệu trùng?** | Chỉ retry idempotent, đặt số lần/timeout/điều kiện. |
| **Có path không đáng tin hoặc ký tự wildcard?** | Sử dụng `-LiteralPath` và kiểm tra quyền/đường dẫn. |
| **Có chạy pipeline nhiều item?** | Quy định partial success, failed-items và exit status tổng hợp. |
| **Có background jobs hoặc remoting?** | Kiểm tra job state, error records và nhận output đúng thời điểm. |
| **Có log thông tin nhạy cảm?** | Không dump toàn bộ stack/command line/URI chứa secret. |
| **Có cần báo lỗi cho CI?** | Đặt terminating error hoặc exit status rõ và test từ process khác. |
| **Có chạy lab trên dữ liệu thật?** | Chỉ dùng lỗi giả, MemoryStream và process do lab tạo. |

### 24.1. Bảng quyết định nhanh

| Tình huống | Lựa chọn chính |
|---|---|
| Cmdlet cần kết quả đầy đủ | `try { Cmdlet -ErrorAction Stop } catch { ... }` |
| Một item lỗi nhưng được tiếp tục | `Write-Error` / `$PSCmdlet.WriteError()` và ghi nhận partial failure. |
| Điều kiện logic không thể tiếp tục | `throw`. |
| Advanced function muốn cung cấp ErrorRecord có category/ID | `$PSCmdlet.ThrowTerminatingError()`. |
| Cần giải phóng stream/connection | `finally` và `Dispose()`. |
| Native tool trả nonzero | `$LASTEXITCODE` và hợp đồng exit code của tool. |
| Lỗi chưa có cách phục hồi | `catch { throw }` hoặc để propagate. |
| Có lỗi có thể retry | Retry giới hạn, timeout, backoff và idempotency. |
| Nhiều job bất đồng bộ | Đợi, nhận error/output và kiểm tra job state. |

### 24.2. Một mẫu controller ngắn

~~~powershell
& {
    $failed = $false

    try {
        # Đây là bước giả an toàn, không động tới hệ thống.
        $result = [int]::Parse('42')
        Write-Output ('result={0}' -f $result)
    }
    catch {
        $failed = $true
        Write-Warning 'required step failed'
    }
    finally {
        Write-Verbose 'cleanup point reached' -Verbose
    }

    if ($failed) {
        throw 'controller must report failure to caller'
    }
}
~~~

Kết quả bình thường:

~~~text
result=42
VERBOSE: cleanup point reached
~~~

Nếu đổi `'42'` thành `'not-a-number'`, đoạn controller sẽ ném lỗi sau cleanup vì bước bắt buộc chưa hoàn thành. Đây là cách phân biệt **đã thực thi handler** với **đã hoàn tất nghiệp vụ**.

## 25. Tài liệu tham khảo chính thức

Đọc tài liệu **đúng phiên bản** đang triển khai, vì một số behavior khác nhau giữa Windows PowerShell 5.1 và PowerShell 7:

- [Microsoft Learn — about_Try_Catch_Finally](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): cú pháp, typed catch, ErrorRecord, chạy finally khi dừng pipeline và khi có lỗi.
- [Microsoft Learn — about_Error_Handling](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_error_handling): phân biệt non-terminating, statement-terminating, script-terminating; API `WriteError` và `ThrowTerminatingError`.
- [Microsoft Learn — about_CommonParameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_commonparameters): `-ErrorAction`, `-ErrorVariable`, `-WhatIf` và common parameters.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$ErrorActionPreference`, `$WarningPreference` và `$PSNativeCommandUseErrorActionPreference`.
- [Microsoft Learn — about_Throw](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_throw): tạo script-terminating error và hành vi của `throw` với preference.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, `$Error` và `$_`.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): các stream và toán tử chuyển hướng.

Các tài liệu trên giải thích ngữ nghĩa của PowerShell, nhưng **không** thay thế hướng dẫn về exit code, idempotency, retry hay shutdown của chương trình native/API cụ thể. Khi hai tài liệu mô tả lỗi ở mức độ khác nhau, hãy xác định đúng **loại lỗi**, **scope**, **phiên bản** và **caller** trước khi áp dụng.

## 26. Tổng kết

Để viết automation PowerShell đáng tin, không thể chỉ bọc code bằng `try/catch` rồi cho rằng mọi lỗi sẽ được xử lý. Nhiều cmdlet phát **non-terminating errors** và vẫn chạy tiếp. Khi một bước **bắt buộc phải thành công**, hãy dùng `-ErrorAction Stop` trên cmdlet đó hoặc error contract tương ứng. Dùng `throw` khi không thể tiếp tục, và dùng `catch` để phục hồi chỉ những lỗi bạn thực sự hiểu; nếu không thể phục hồi, **rethrow**.

`finally` là nơi giải phóng tài nguyên trong những đường thoát mà engine có cơ hội thực thi cleanup, nhưng không phải lá chắn trước forced termination hoặc crash. Việc log một lỗi hoặc chạy finally **không tự bảo đảm** dữ liệu đã nhất quán hay CI nhận được status thất bại.

Đối với **native commands**, đọc `$LASTEXITCODE` ngay sau lệnh, hiểu hợp đồng mã thoát của tool và cân nhắc chế độ native error handling của PowerShell 7. Với script/CI/remote job, hãy xác minh **ErrorRecord, kết quả nghiệp vụ và exit status**, không chỉ kiểm tra thông báo màu đỏ.

**Ghi nhớ cuối bài:** Phân biệt ba câu hỏi — *có lỗi nào được báo?*, *lỗi đó có làm chuyển luồng điều khiển?*, và *tác vụ thực sự thành công chưa?* — rồi mới chọn `Write-Error`, `-ErrorAction Stop`, `throw`, `catch` và `finally`. Đó là nền tảng để viết script PowerShell an toàn, dễ kiểm tra và có thể bảo trì.
