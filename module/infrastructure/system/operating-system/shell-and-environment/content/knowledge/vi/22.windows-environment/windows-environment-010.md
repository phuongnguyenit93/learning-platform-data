# Sao lưu giá trị trước khi thay đổi cấu hình lâu dài

> **Chương:** Môi trường Windows
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Bạn muốn thêm một thư mục chứa công cụ vào `Path` của Windows để mọi terminal mở sau đều tìm thấy lệnh. Bạn sửa biến trong **Environment Variables**, hoặc gọi `setx`, rồi mới phát hiện mất một số thư mục trước đó. PowerShell vẫn chạy được vì cửa sổ cũ đang giữ một bản environment khác; terminal mới không nhận ra Python, Git hoặc công cụ build. Nếu không lưu **giá trị ban đầu, phạm vi và kiểu Registry**, việc khôi phục có thể khó hơn nhiều so với thao tác chỉnh sửa.

Bài học này tập trung vào một nguyên tắc vận hành: **trước mọi thay đổi cấu hình Windows có hiệu lực lâu dài, hãy tạo bản sao có thể kiểm chứng và xác định trước cách quay lại**. Các đối tượng phổ biến gồm `Path`, biến môi trường User/Machine, khóa Registry có liên quan, đường dẫn module hoặc biến cấu hình ứng dụng. Mục tiêu không phải sao chép toàn bộ hệ thống rồi chỉnh tùy tiện: ta xác định **đúng đối tượng, đúng scope, đúng giá trị gốc, đúng kiểu lưu trữ**, sau đó mới xem xét thay đổi nhỏ nhất.

Ví dụ ưu tiên lệnh **chỉ đọc**, sao lưu vào thư mục riêng và bài lab **chỉ thay đổi Process scope**. Những đoạn có thể làm thay đổi cấu hình `User` hoặc `Machine` được đánh dấu rõ là thao tác phải kiểm tra quyền, phạm vi và phương án khôi phục; không cần chạy chúng để hoàn thành phần thực hành an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt environment ở phạm vi **Process**, **User** và **Machine** trên Windows.
2. Giải thích vì sao `$env:Path` hiện tại có thể khác giá trị `Path` được lưu lâu dài.
3. Xác định nơi Windows lưu cấu hình môi trường User/Machine trong Registry.
4. Biết khi nào chỉ cần snapshot một biến, khi nào cần xuất cả khóa Registry.
5. Lưu **giá trị, phạm vi, sự tồn tại, kiểu dữ liệu và thời điểm** trước khi chỉnh sửa.
6. Phân biệt `REG_SZ` với `REG_EXPAND_SZ`, và giữ nguyên `%VARIABLE%` chưa mở rộng.
7. Dùng PowerShell để đọc giá trị mà **không thay đổi cấu hình**.
8. Dùng `reg.exe export` để tạo bản sao `.reg` và kiểm tra mã thoát.
9. Giải thích nguy cơ khi dùng `setx` cho `Path` dài hoặc có tham chiếu biến.
10. Tránh nối `User Path` từ `$env:Path` đã gộp từ nhiều nguồn.
11. Biết cách sao lưu bằng giao diện **Environment Variables** trước khi sửa.
12. Phân biệt khôi phục một entry với import lại **toàn bộ** Registry key.
13. Hiểu vì sao `reg import` không phải “undo transaction” hoàn chỉnh.
14. Bảo vệ bản sao chứa đường dẫn nội bộ hoặc thông tin bí mật.
15. Kiểm tra cấu hình sau thay đổi bằng **process mới** với môi trường phù hợp.
16. Xây một bài lab snapshot → thay đổi → verify → restore mà không đụng cấu hình persistent.
17. Thiết kế quy trình rollback an toàn khi nhiều installer hoặc người dùng có thể chỉnh cùng cấu hình.
18. Báo lỗi rõ ràng trong CMD, PowerShell, CI và công cụ triển khai.

## 2. Vì sao “lưu lại chuỗi PATH hiện tại” chưa đủ?

Giả sử một PowerShell đang chạy in:

```powershell
$env:Path
```

Kết quả có thể đã kết hợp đường dẫn máy, đường dẫn người dùng và những thay đổi **chỉ trong phiên hiện tại**. Khi bạn lấy toàn bộ chuỗi này để ghi thành **User Path**, bạn có thể vô tình:

- Sao chép các entry của **Machine** vào **User**.
- Chèn lại các directory đã được thêm tạm trong phiên.
- Làm trùng entry và đổi thứ tự ưu tiên tìm executable.
- Chuyển tham chiếu như `%SystemRoot%` thành đường dẫn đã được mở rộng.
- Lưu một trạng thái đã bị lỗi do installer khác tác động.

Vì thế, cần biết **bạn định thay đổi thành phần nào**, không chỉ nhìn chuỗi mà process hiện tại nhận được.

### Ba câu hỏi bắt buộc trước khi chỉnh

- Tôi đang sửa **User** hay **Machine**?
- Giá trị gốc **được lưu lâu dài** ở đâu, và kiểu dữ liệu của nó là gì?
- Tôi có thể phục hồi **đúng phần mình thay đổi** mà không ghi đè các thay đổi hợp lệ của người khác không?

## 3. Mô hình Process → User/Machine → process mới

```mermaid
flowchart TD
    HKLM["Machine environment\nRegistry HKLM"]
    HKCU["User environment\nRegistry HKCU"]
    P["Process mới\nkế thừa environment từ parent"]
    CUR["PowerShell / CMD đang mở"]
    SNAP["Bản sao trước thay đổi\nvalue + scope + type"]
    CHANGE["Thao tác cập nhật có kiểm soát"]

    HKLM --> P
    HKCU --> P
    P --> CUR
    HKLM -.-> SNAP
    HKCU -.-> SNAP
    SNAP --> CHANGE
    CHANGE --> HKCU
```

Sơ đồ là **mô hình tư duy**. Trên Windows, môi trường của process mới thường được truyền từ **process cha**; các ứng dụng như Explorer có thể cập nhật môi trường sau thông báo thay đổi, nhưng **không phải mọi process đang chạy đều tự đồng bộ** với Registry.

Hệ quả: chỉnh User/Machine thành công không đồng nghĩa `$env:Path` trong **cửa sổ PowerShell hiện tại** phải đổi ngay. Một terminal mới mở từ **parent cũ chưa cập nhật environment** cũng có thể còn nhận trạng thái cũ.

## 4. Ba scope của environment trên Windows

| Scope | Ví dụ đọc | Phạm vi ảnh hưởng |
| --- | --- | --- |
| **Process** | `$env:Path` hoặc `[Environment]::GetEnvironmentVariable('Path','Process')` | Chỉ process đang chạy và các child kế thừa môi trường của nó. |
| **User** | `[Environment]::GetEnvironmentVariable('Path','User')` | Cấu hình lưu cho tài khoản người dùng; được dùng khi tạo environment phù hợp cho các process mới. |
| **Machine** | `[Environment]::GetEnvironmentVariable('Path','Machine')` | Cấu hình cấp máy, ảnh hưởng nhiều tài khoản/process mới; thay đổi thường đòi quyền cao. |

Trong PowerShell:

```powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
```

Các lệnh **chỉ đọc**.

**Đừng hiểu User + Machine đơn giản là hai chuỗi luôn nối đúng như một công thức** cho mọi biến. `Path` có quy tắc tổng hợp thực tế riêng; một số biến khác có thể ghi đè theo phạm vi hoặc do parent process cung cấp. Luôn kiểm tra ngữ nghĩa của biến cần chỉnh.

## 5. Registry lưu environment lâu dài ở đâu?

Trên Windows, các vị trí quen thuộc là:

| Phạm vi | Registry key |
| --- | --- |
| User | `HKEY_CURRENT_USER\Environment` |
| Machine | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` |

Có thể quan sát **không chỉnh sửa** từ PowerShell/CMD trên Windows:

```powershell
reg.exe query 'HKCU\Environment'
```

```powershell
reg.exe query 'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
```

`reg.exe query` in tên, kiểu và dữ liệu mà công cụ trình bày. Kết quả có thể chứa đường dẫn cá nhân hoặc dữ liệu nhạy cảm; không đăng nguyên output lên issue công khai.

### Vì sao không sửa trực tiếp Registry ngay?

Registry là nguồn dữ liệu cấu hình quan trọng. Một lệnh `reg add` hoặc thao tác Editor có thể viết sai kiểu, sai key, sai phạm vi hoặc ghi đè giá trị hiện hữu. Trước tiên dùng **API và GUI chính thức** cho thay đổi thông thường; chỉ đụng Registry trực tiếp khi có lý do, kế hoạch rollback và quyền được cấp.

## 6. Thế nào là một bản sao có thể khôi phục?

Một snapshot hữu ích cần chứa:

- **Tên** biến/entry, ví dụ `Path`, `JAVA_HOME`, `SDK_HOME`.
- **Scope**: `User`, `Machine` hoặc chỉ `Process`.
- **Có tồn tại trước đó không**; đừng đánh đồng vắng mặt với chuỗi rỗng.
- **Giá trị gốc chính xác**, gồm separator, khoảng trắng, thứ tự và tham chiếu `%VAR%`.
- **Kiểu dữ liệu Registry** nếu liên quan, ví dụ `REG_SZ`, `REG_EXPAND_SZ`.
- **Thời gian** và danh tính môi trường của lần sao lưu (máy, tài khoản theo quy tắc bảo mật).
- **Đường dẫn file backup** và mức quyền truy cập.
- **Đối tượng dự định thay đổi**, lý do và cách verify.
- **Cách rollback có giới hạn**, không phục hồi tràn lan một khóa khi người khác đã chỉnh tiếp.

Bản copy chỉ có chuỗi:

```text
C:\Tools;C:\Windows\System32
```

mà không ghi scope và kiểu dữ liệu sẽ **không đủ đáng tin** nếu bạn định khôi phục một `REG_EXPAND_SZ` gốc chứa `%SystemRoot%` hoặc không biết chuỗi lấy từ process nào.

## 7. Sao lưu khác “tạo lệnh khôi phục luôn đúng”

Một bản sao mô tả trạng thái **trước thay đổi**. Nhưng nếu giữa lúc bạn backup và lúc bạn rollback, một installer khác đã thêm phần tử hợp lệ vào `Path`, việc ghi đè toàn bộ chuỗi cũ sẽ làm mất thay đổi đó.

Vì vậy có hai công việc riêng:

1. **Backup:** Ghi nhận chính xác trạng thái trước khi chạm vào cấu hình.
2. **Rollback:** Đối chiếu trạng thái hiện tại, xác định phần thuộc thao tác của mình, rồi phục hồi có chọn lọc.

**Không coi `reg import` một file cũ là nút Undo tự động an toàn cho mọi tình huống.** Import dữ liệu Registry có thể ghi đè giá trị hiện tại và không tự đảo ngược mọi giá trị mới đã thêm sau ngày backup.

## 8. Quy trình bảo vệ trước khi chỉnh

```mermaid
flowchart TD
    A["Xác định mục tiêu và scope"] --> B["Chụp snapshot giá trị hiện tại"]
    B --> C["Export khóa Registry khi cần giữ type/raw"]
    C --> D{"Kiểm chứng file backup?"}
    D -->|Không| X["Dừng; chưa được chỉnh"]
    D -->|Có| E["Review thay đổi nhỏ nhất"]
    E --> F["Thực hiện thay đổi có quyền"]
    F --> G["Đọc lại persistent value"]
    G --> H["Kiểm tra bằng process mới"]
    H --> I{"Đạt điều kiện?"}
    I -->|Có| J["Ghi nhận kết quả; giữ backup theo policy"]
    I -->|Không| K["Đối chiếu diff và rollback có chọn lọc"]
```

**Cửa chặn quan trọng:** Nếu không đọc lại được bản sao, không rõ phạm vi hoặc phát hiện snapshot chứa dữ liệu bí mật ở chỗ không an toàn, **dừng trước bước chỉnh**, không tiếp tục vì nghĩ “có thể sửa lại sau”.

## 9. Snapshot nhanh chỉ đọc bằng PowerShell

Bạn có thể kiểm tra ba phạm vi bằng một đoạn PowerShell **không ghi Registry**:

```powershell
foreach ($scope in 'Process', 'User', 'Machine') {
    $value = [Environment]::GetEnvironmentVariable('Path', $scope)

    [pscustomobject]@{
        Scope   = $scope
        Present = ($null -ne $value)
        Length  = if ($null -eq $value) { 0 } else { $value.Length }
    }
}
```

Ví dụ này cố ý chỉ hiển thị **sự tồn tại và độ dài**, không in toàn bộ `Path`, vì đường dẫn có thể chứa tên tài khoản, đường dẫn nội bộ và thông tin không nên đưa vào log.

Nó hữu ích để **xác định tình trạng ban đầu**, nhưng chưa phải bản sao đủ để khôi phục giá trị. Để backup thật, cần lưu **nội dung** trong tệp được bảo vệ và, khi làm việc với Registry, giữ **kiểu dữ liệu**.

## 10. Cấu hình trong PowerShell hiện tại không phải backup lâu dài

Lệnh:

```powershell
$oldPath = $env:Path
```

lưu chuỗi vào biến PowerShell **trong process hiện tại**. Nếu terminal đóng, biến này biến mất. Nó cũng có thể chứa một giá trị đã tổng hợp hoặc đã bị sửa tạm.

Lệnh:

```powershell
$env:Path = $oldPath
```

chỉ khôi phục environment của **process PowerShell hiện tại**, không tự sửa lại `User Path` hoặc `Machine Path` đã được ghi Registry.

### Khi nào biến tạm vẫn hữu ích?

Khi thử nghiệm an toàn trong **Process scope**, biến `$oldPath` rất phù hợp để rollback bằng `try/finally`. Nhưng với thay đổi **lâu dài**, phải có snapshot ngoài process và đọc đúng nguồn persistent.

## 11. Sao lưu `User Path` bằng file văn bản: đủ trong trường hợp nào?

Ví dụ chỉ đọc:

```powershell
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
```

Bạn có thể lưu vào một file riêng trong vùng lưu trữ cá nhân được bảo vệ. Cách này hữu ích để so sánh **giá trị** nhưng có giới hạn:

- Không tự lưu **Registry type**.
- Có thể không bảo toàn hình thức chưa mở rộng của `REG_EXPAND_SZ` theo mọi API và phiên bản.
- Không cho biết entry **không tồn tại** hay có chuỗi rỗng nếu không lưu marker.
- Không ghi nhận những giá trị khác trong cùng khóa có thể liên quan.
- Nếu lưu trong repo hoặc thư mục đồng bộ công khai, có thể lộ đường dẫn nội bộ.

Với `Path` quan trọng, **xuất khóa Registry** hoặc lưu snapshot có cả type/raw là phương án đầy đủ hơn.

## 12. `REG_SZ` và `REG_EXPAND_SZ`: vì sao phải giữ kiểu?

Windows Registry có các kiểu lưu chuỗi. Hai kiểu thường gặp trong environment:

| Kiểu | Dữ liệu ví dụ | Ý nghĩa |
| --- | --- | --- |
| `REG_SZ` | `C:\Tools\bin` | Chuỗi thông thường. |
| `REG_EXPAND_SZ` | `%SystemRoot%\System32` | Chuỗi có thể chứa tham chiếu environment để mở rộng ở thời điểm phù hợp. |

Nếu trước thay đổi giá trị là:

```text
%SystemRoot%\System32
```

nhưng thao tác backup/restore chỉ giữ giá trị đã mở rộng:

```text
C:\Windows\System32
```

thì cấu hình có thể hoạt động trước mắt nhưng **đã thay ngữ nghĩa**: những thay đổi hợp lệ với biến gốc sau này không được phản ánh.

**Backup có khả năng phục hồi phải giữ cả dữ liệu raw và type**, đặc biệt khi `Path` hoặc biến ứng dụng chứa `%...%`.

## 13. Đọc raw value không mở rộng tham chiếu

Trên Windows, .NET có API đọc registry value với tùy chọn **không mở rộng** biến:

```powershell
$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey(
    'Environment',
    $false
)

if ($null -eq $key) {
    throw 'User Environment registry key not found'
}

try {
    $name = 'Path'
    $exists = @($key.GetValueNames()) -icontains $name

    if ($exists) {
        $kind = $key.GetValueKind($name).ToString()
        $raw = $key.GetValue(
            $name,
            $null,
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )

        [pscustomobject]@{
            Exists = $true
            Name   = $name
            Kind   = $kind
            Length = ([string]$raw).Length
        }
    }
    else {
        [pscustomobject]@{
            Exists = $false
            Name   = $name
            Kind   = $null
            Length = 0
        }
    }
}
finally {
    $key.Dispose()
}
```

Đây là ví dụ **chỉ đọc**, thích hợp để quan sát raw Registry metadata. Giá trị `$raw` có nội dung thực, nhưng ví dụ không in ra để tránh lộ dữ liệu. Trong bài lab sao lưu thật, có thể ghi raw value vào file được bảo vệ.

### Giới hạn

- Cần thực thi trên **Windows**; registry User/Machine không có cùng ý nghĩa trên Linux/macOS.
- Nếu key không tồn tại hoặc quyền đọc bị từ chối, phải xử lý lỗi; không suy giá trị mặc định.
- Dữ liệu Registry có nhiều kiểu khác nữa; ví dụ tập trung vào `Path` dạng chuỗi.
- Đọc raw không tự xác nhận file backup đã được lưu hay có thể khôi phục.

## 14. Cần lưu cả “không tồn tại” và “đang rỗng”

Hai trạng thái khác nhau:

```text
A. User variable MY_TOOL_HOME không tồn tại.
B. User variable MY_TOOL_HOME tồn tại nhưng giá trị rỗng.
```

Nếu chỉ lưu `''` vào file, bạn có thể không biết cần **xóa biến khi rollback** hay **đặt lại giá trị rỗng**.

Một snapshot có cấu trúc nên ghi:

```json
{
  "Scope": "User",
  "Name": "MY_TOOL_HOME",
  "Exists": false,
  "Kind": null,
  "RawValue": null
}
```

Đây là **dữ liệu mẫu**, không phải kết quả đo của máy bạn.

Lưu ý phiên bản: hành vi đặt một environment variable thành `null` hoặc chuỗi rỗng khác nhau theo một số .NET/runtime; đặc biệt các API cũ có thể coi rỗng là yêu cầu xóa. Muốn phục hồi trung thực một giá trị **rỗng đã tồn tại**, cần xác minh semantics của runtime/Registry API đang dùng.

## 15. `reg.exe export`: sao lưu cả Registry key

Công cụ `reg.exe export` của Windows tạo file `.reg` chứa key và các value được xuất, bao gồm **kiểu dữ liệu** phù hợp cho việc phục hồi có kiểm soát.

Ví dụ PowerShell, **chỉ sao lưu**:

```powershell
$backupDir = Join-Path $env:LOCALAPPDATA (
    'EnvBackups\before-' + (Get-Date -Format 'yyyyMMdd-HHmmss') +
    '-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop |
    Out-Null

$userBackup = Join-Path $backupDir 'HKCU_Environment.reg'
$machineBackup = Join-Path $backupDir 'HKLM_Environment.reg'

& reg.exe export 'HKCU\Environment' $userBackup
if ($LASTEXITCODE -ne 0) {
    throw 'Export HKCU Environment failed; do not change settings'
}

& reg.exe export `
    'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment' `
    $machineBackup

if ($LASTEXITCODE -ne 0) {
    throw 'Export HKLM Environment failed; do not change settings'
}

foreach ($file in @($userBackup, $machineBackup)) {
    $item = Get-Item -LiteralPath $file -ErrorAction Stop

    if ($item.Length -le 0) {
        throw "Backup empty: $file"
    }

    Write-Output "Backup created: $($item.FullName)"
}
```

### Tại sao dùng một thư mục tên riêng?

- Không vô tình ghi đè backup cũ.
- Có thể gắn mốc thời gian và một ID ngẫu nhiên để phân biệt nhiều lần chạy.
- Tách hai nguồn User/Machine.
- Dễ áp quyền truy cập và kiểm tra đủ tệp.
- Tạo ranh giới rõ trước khi chỉnh sửa.

**Cảnh báo:** `$env:LOCALAPPDATA` và ACL của thư mục mới cần được kiểm tra theo chính sách của tổ chức. Một file `.reg` xuất cả khóa Environment có thể chứa **secret**, token hoặc đường dẫn nhạy cảm. Không đặt nó vào Git, tệp đính kèm công khai, thư mục chia sẻ hoặc kho lưu trữ không được mã hóa/chặn truy cập thích hợp.

## 16. Kiểm tra `reg export` thật sự thành công

`reg.exe` trả mã thoát; theo tài liệu Microsoft, `0` là thành công và `1` là thất bại với `reg export`.

Trong PowerShell:

```powershell
& reg.exe export 'HKCU\Environment' $userBackup
$exportCode = $LASTEXITCODE

if ($exportCode -ne 0) {
    throw "reg export failed: $exportCode"
}
```

**Lưu `$LASTEXITCODE` ngay sau native command**. Một cmdlet chạy tiếp có thể làm việc kiểm tra tình trạng bị trễ hoặc nhầm, đặc biệt nếu giữa các bước có native command khác.

Chỉ kiểm tra file “có tồn tại” là **chưa đủ**: file có thể là bản cũ hoặc bị cắt. Trong kịch bản có tính đảm bảo cao, xác minh cả **đường dẫn mới, kích thước, checksum, quyền và khả năng đọc/parse file** trước khi thực hiện bất kỳ thao tác ghi nào.

## 17. Kiểm tra checksum của bản sao

Trên PowerShell có `Get-FileHash`:

```powershell
Get-FileHash -LiteralPath $userBackup -Algorithm SHA256
Get-FileHash -LiteralPath $machineBackup -Algorithm SHA256
```

Hash giúp phát hiện file thay đổi ngoài ý muốn khi sao chép/lưu trữ. Nhưng:

- SHA-256 không bảo đảm file được tạo **trước** khi thay đổi nếu quy trình sai thứ tự.
- Không chứng minh bản sao chứa **đúng khóa** hoặc đầy đủ dữ liệu khi nguồn truy cập lỗi.
- Không thay thế quyền truy cập, mã hóa hoặc kiểm soát danh tính người sửa.
- Hash không giúp biết được nên rollback **toàn bộ** key hay chỉ một value.

Lý tưởng, snapshot manifest ghi **thời điểm, host, phạm vi, file name và hash**; nếu chứa tên tài khoản/đường dẫn nhạy cảm, manifest cũng cần được bảo vệ.

## 18. `reg export` và `reg save` không cùng mục đích

Các lệnh Registry của Windows có nhiều định dạng và quy trình:

| Công cụ | Sử dụng chính | Điểm cần nhớ |
| --- | --- | --- |
| `reg query` | Đọc key/value. | Không tự tạo bản backup. |
| `reg export` | Xuất key/values thành `.reg`. | Có thể xem xét/nhập lại từng phần, nhưng import không transactional. |
| `reg import` | Nhập nội dung từ `.reg`. | Có thể ghi đè giá trị hiện tại; **không phải rollback thông minh**. |
| `reg save` | Lưu hive/keys theo định dạng registry hive. | Quy trình phục hồi khác `.reg`, có yêu cầu quyền và công cụ riêng. |
| `reg restore` | Phục hồi theo định dạng/cơ chế phù hợp. | Mức ảnh hưởng lớn, không phải thao tác mặc định cho sửa một PATH entry. |

**Không hoán đổi file `.reg` với bản backup hive**. Với người học chỉ muốn thêm một directory vào User Path, `reg export` cộng với snapshot có cấu trúc thường dễ đánh giá hơn thao tác phục hồi cả hive.

## 19. Tại sao không `reg import` toàn bộ mỗi khi rollback?

Giả sử trình tự:

1. 09:00: xuất `HKCU\Environment`.
2. 09:10: bạn thêm `C:\LabTools` vào User Path.
3. 09:20: một installer khác thêm `C:\OtherTool` hợp lệ.
4. 09:30: bạn import lại file `.reg` từ 09:00.

Kết quả có thể **ghi đè Path** của 09:20, làm mất `C:\OtherTool`. Những value **mới tạo sau thời điểm export** nhưng không nằm trong file `.reg` cũng không tự bị loại bỏ chỉ vì bạn import.

Vì vậy, rollback phải:

- So sánh snapshot với trạng thái hiện tại.
- Xác định chính xác phần thay đổi do bạn thực hiện.
- Cân nhắc những cập nhật khác sau snapshot.
- Chỉ sửa **giá trị/mục nhập** cần phục hồi, ở đúng scope.
- Kiểm thử đường tìm executable và mở process mới.

Một file backup là **dữ liệu để ra quyết định**, không phải mệnh lệnh ghi đè mọi thay đổi mới hơn.

## 20. Sao lưu bằng giao diện Windows trước khi chỉnh

Đối với thao tác thủ công:

1. Mở **System Properties** (ví dụ qua tìm kiếm *Edit the system environment variables*) hoặc truy cập **Advanced system settings** theo giao diện Windows.
2. Chọn **Environment Variables…**.
3. Xác định rõ bảng **User variables** hay **System variables**.
4. Chọn biến định sửa; đối với `Path`, kiểm tra **toàn bộ danh sách entry** và thứ tự trước khi thay.
5. Ghi bản sao hiện trạng vào vị trí được bảo vệ; với thay đổi quan trọng, xuất Registry key để giữ kiểu/raw.
6. Kiểm tra backup đã đọc được; mới tiến hành chỉnh **đúng một entry**.
7. Xác nhận, đóng hộp thoại, rồi kiểm tra process mới.

Giao diện có thể hiển thị Path thành các dòng riêng, nhưng **đừng coi ảnh chụp màn hình là backup đầy đủ** nếu danh sách dài, có dòng ẩn hoặc cần khôi phục kiểu Registry.

### User hay System?

Một tool chỉ dùng bởi tài khoản hiện tại thường nên được cấu hình ở **User** nếu hợp đồng cho phép. Đổi **System/Machine** cần thận trọng hơn: có thể ảnh hưởng mọi tài khoản và dịch vụ, và thường đòi quyền quản trị.

## 21. Đổi `Path` có thể ảnh hưởng lựa chọn executable

Windows thường tìm executable theo nhiều quy tắc, trong đó `Path` là một thành phần. Thêm thư mục vào **đầu** thay vì **cuối** có thể khiến chương trình khác cùng tên được ưu tiên.

Ví dụ:

```text
Trước: C:\Windows\System32;C:\Tools\Stable
Sau:   C:\Untrusted\bin;C:\Windows\System32;C:\Tools\Stable
```

Nếu `C:\Untrusted\bin` cho người khác quyền ghi, kẻ tấn công có thể đặt executable giả mạo. Việc sửa Path đúng cấu trúc nhưng sai **nguồn tin cậy/thứ tự** vẫn là một lỗi bảo mật.

Checklist trước khi thêm một entry:

- Directory tồn tại và đúng ý định.
- Quyền ghi, owner, symlink/junction được đánh giá.
- Đường dẫn không trỏ tới thư mục dùng chung không đáng tin.
- Không có entry rỗng hoặc separator dư.
- Không tạo bản sao nếu đã có.
- Thứ tự ưu tiên executable được chấp thuận.
- Có thể khôi phục mà không xóa những entry có trước.

## 22. `set` và `setx` trong CMD khác nhau thế nào?

Trong CMD:

```cmd
set "LAB_TOOL_HOME=C:\LabTools"
```

đặt biến trong **CMD process hiện tại** và các child được tạo sau có thể kế thừa nó. Nó không ghi giá trị User/Machine lâu dài.

`setx` lại **ghi môi trường persistent** cho các cửa sổ/process tương lai theo phạm vi tương ứng. Ví dụ minh họa, **không cần chạy**:

```cmd
setx LAB_TOOL_HOME C:\LabTools
```

Tùy chọn `/M` của `setx` hướng tới **Machine** và thường cần quyền thích hợp.

### Cảnh báo đặc biệt với `setx`

Tài liệu Microsoft nêu hai rủi ro quan trọng:

1. `setx` có giới hạn **1.024 ký tự** khi gán nội dung giá trị; nội dung dài có thể bị **cắt**.
2. Khi sửa biến đang chứa tham chiếu, ví dụ `%JAVA_HOME%`, `setx` có thể ghi **giá trị đã mở rộng** thay vì giữ tham chiếu.

Đặc biệt **không dùng `setx PATH "%PATH%;C:\NewTool"` làm mẫu chung**. Nó có thể sao chép Path đã gộp/đã mở rộng của process hiện tại vào scope không đúng, thêm trùng entry hoặc làm mất dữ liệu khi quá dài.

## 23. `setx` không cập nhật cửa sổ đang chạy

Một thay đổi `setx` thường dành cho **các process/cửa sổ mới**. CMD hoặc PowerShell đang mở không tự nhận giá trị đó ngay.

Điều này tạo ảo giác:

```text
setx báo thành công
echo %PATH% vẫn là giá trị cũ
```

Khi đó người dùng có thể chạy lại cùng `setx`, tạo thêm nguy cơ ghi đè, thay vì mở process mới và đọc đúng scope persistent.

**Đừng kiểm tra thành công của persistent write chỉ bằng `$env:Path` hoặc `%PATH%` trong cửa sổ cũ.** Hãy đọc lại User/Machine source, rồi thử từ một terminal mới được khởi tạo bằng môi trường đúng.

## 24. Không lấy Process PATH làm User PATH mới

Phản ví dụ:

```powershell
# KHÔNG chạy: nguy cơ ghi đè User Path bằng chuỗi đã gộp.
# [Environment]::SetEnvironmentVariable(
#     'Path', "$env:Path;C:\NewTool", 'User'
# )
```

Vấn đề là `$env:Path` không nhất thiết bằng **User Path gốc**. Nó có thể gồm Machine Path, User Path và thay đổi tạm của process cha.

Một thiết kế đúng về mặt khái niệm:

1. Đọc **User Path persistent riêng**.
2. Snapshot giá trị gốc, kiểu Registry và các entry.
3. Kiểm tra directory đích đã có chưa.
4. Chọn append/prepend đúng chính sách.
5. Ghi đúng **User Path**, không đụng Machine.
6. Đọc lại raw value và kiểm tra thứ tự.
7. Thử trong một process mới.

Với `Path` đang dùng `REG_EXPAND_SZ`, lưu và ghi qua công cụ phù hợp để **không biến `%VAR%` thành literal đã mở rộng**.

## 25. Ghi `User` với .NET khác sửa `$env:Path`

Trong PowerShell, .NET có overload:

```powershell
[Environment]::SetEnvironmentVariable(
    'LAB_SAMPLE_VAR',
    'example',
    [EnvironmentVariableTarget]::User
)
```

Đoạn trên **có tác dụng ghi cấu hình lâu dài của tài khoản**; không chạy trong phần lab nếu không chủ động muốn tạo biến. Nó minh họa khác biệt với:

```powershell
$env:LAB_SAMPLE_VAR = 'example'
```

câu này chỉ chỉnh **process hiện tại**.

### Giới hạn cần nắm

- `User` và `Machine` được hỗ trợ theo cơ chế Windows Registry; trên nền tảng Unix-like, cách lưu persistent khác.
- Ghi Machine thường cần quyền cao và ảnh hưởng phạm vi rộng.
- Sử dụng setter generic để sửa `Path` có thể không giữ mọi metadata kiểu Registry gốc, vì vậy cần kiểm tra/cân nhắc công cụ chuyên dụng.
- Một biến môi trường **không phải nơi lưu secret an toàn mặc định**; việc persist nó có thể tăng bề mặt lộ thông tin.

**Không dùng setter chỉ vì code dễ viết trước khi có snapshot và kế hoạch rollback.**

## 26. Đọc `Path` sau thay đổi: kiểm tra cái gì?

Đối với một thay đổi đã được phê duyệt, cần kiểm tra ít nhất ba lớp:

| Lớp | Cách kiểm tra | Kết luận |
| --- | --- | --- |
| **Persistent source** | Registry raw value hoặc `GetEnvironmentVariable(...,'User'/'Machine')`. | Giá trị được lưu ở đúng scope. |
| **Process mới** | Mở terminal mới rồi kiểm tra `$env:Path`, `Get-Command`, `where.exe`. | Công cụ có thể được tìm từ môi trường process mới phù hợp. |
| **Ứng dụng thực tế** | Chạy lệnh không phá dữ liệu như `tool --version`, `Get-Command tool`. | Command lookup vận hành như kỳ vọng. |

Một lệnh in PATH chứa directory mới chưa chứng minh **executable đúng** sẽ chạy: cùng tên lệnh có thể tồn tại ở nhiều directory, hoặc PowerShell có alias/function che một native executable.

### Lưu ý PowerShell

`where` trong PowerShell có thể là alias của `Where-Object`; để gọi công cụ Windows, dùng:

```powershell
where.exe git
```

Nếu công cụ không tồn tại, sẽ có mã lỗi phù hợp. Không coi việc in ra một đường dẫn bất kỳ là bằng chứng phiên bản/nguồn tin cậy đã đúng.

## 27. Vì sao cửa sổ mở mới vẫn có thể thấy giá trị cũ?

Khi sửa User/Machine environment, hệ thống và công cụ có thể gửi thông báo thay đổi cho một số ứng dụng, nhưng **các process đã tồn tại thường giữ bản environment của riêng chúng**. Terminal mới được mở từ một parent chưa cập nhật cũng có thể kế thừa bản cũ.

Cách xác minh thực tế:

1. Đọc lại Registry/User/Machine value từ đúng scope.
2. Đóng và mở cửa sổ terminal bằng một cơ chế tạo phiên mới phù hợp.
3. Nếu cần, khởi động lại ứng dụng launcher hoặc đăng xuất/đăng nhập theo chính sách hệ thống.
4. Kiểm tra process của terminal mới và executable resolution.
5. Không ghi lại cùng một biến nhiều lần chỉ vì cửa sổ hiện tại chưa đổi.

**Không dùng việc restart máy như bước đầu tiên** khi chỉ cần phân biệt process environment cũ với persistent source.

## 28. Snapshot một biến User bằng JSON có cả type

Một file `.reg` là dạng backup đầy đủ của **key**; khi muốn lưu **một value** để review, có thể tạo snapshot JSON riêng.

Ví dụ PowerShell **chỉ đọc Registry và ghi file snapshot**:

```powershell
$backupRoot = Join-Path $env:LOCALAPPDATA (
    'EnvSnapshots\snapshot-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $backupRoot -ErrorAction Stop |
    Out-Null

$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey(
    'Environment',
    $false
)

try {
    $variableName = 'Path'
    $exists = $false
    $kind = $null
    $rawValue = $null

    if ($null -ne $key) {
        $exists = @($key.GetValueNames()) -icontains $variableName

        if ($exists) {
            $kind = $key.GetValueKind($variableName).ToString()
            $rawValue = $key.GetValue(
                $variableName,
                $null,
                [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
            )
        }
    }

    $snapshot = [ordered]@{
        Scope      = 'User'
        Key        = 'HKCU\Environment'
        Name       = $variableName
        Exists     = $exists
        Kind       = $kind
        RawValue   = $rawValue
        CapturedAt = (Get-Date).ToString('o')
    }

    $snapshotFile = Join-Path $backupRoot 'UserPath.snapshot.json'
    $snapshot | ConvertTo-Json -Depth 4 |
        Set-Content -LiteralPath $snapshotFile -Encoding UTF8

    if ((Get-Item -LiteralPath $snapshotFile).Length -eq 0) {
        throw 'Snapshot file is empty'
    }

    Write-Output "Snapshot saved: $snapshotFile"
}
finally {
    if ($null -ne $key) {
        $key.Dispose()
    }
}
```

### Giới hạn và an toàn

- `RawValue` có thể mang dữ liệu nhạy cảm; file JSON phải được bảo vệ.
- Ví dụ thiết kế cho `Path` với kiểu chuỗi thông thường; không dùng nó như serializer lossless cho **mọi kiểu Registry**.
- JSON là bản review thuận tiện; `.reg` export phù hợp hơn khi cần bảo toàn định dạng Registry cho một key.
- Snapshot thành công không tự cấp phép thay đổi giá trị lâu dài.
- Không đem snapshot JSON này ghi ngược vào Registry bằng một vòng lặp chung khi chưa xác minh `Kind`, sự tồn tại và tình trạng hiện tại.

## 29. Kiểu chuỗi, ký tự và encoding trong backup

Một file backup có thể được tạo bởi:

- PowerShell `Set-Content -Encoding UTF8`.
- `Export-Clixml`, JSON, CSV hoặc format khác.
- `reg.exe export` với định dạng `.reg`.
- Một ứng dụng GUI sao chép danh sách `Path` thành text.

Các định dạng **không tương đương nhau**. Ví dụ:

- JSON có escaping cho `\`, dấu quote và newline.
- `.reg` thể hiện Registry value cùng type/encoding phù hợp với tiện ích.
- CSV có quy tắc quoting, separator và encoding riêng.
- Windows PowerShell 5.1 và PowerShell 7 có mặc định encoding khác nhau ở một số cmdlet.
- Một bản copy từ GUI có thể bỏ sót phần chưa được hiển thị trên màn hình.

**Dùng định dạng phù hợp mục đích** và xác thực bằng cách **đọc lại**. Không dùng một câu `Out-File` không chỉ định encoding rồi tự cho là bản sao byte-for-byte của Registry.

## 30. Lưu bản sao ở đâu và trong bao lâu?

Bản sao environment có thể chứa:

- Tên người dùng, tên dự án, thư mục nội bộ.
- Đường dẫn network share hoặc server.
- URL tới dịch vụ nội bộ.
- Secret bị cấu hình sai vào environment.
- Dấu vết của công cụ kiểm thử/bảo mật.

Do đó:

1. Chọn thư mục chỉ những người được cấp quyền mới truy cập.
2. Kiểm tra ACL theo tiêu chuẩn tổ chức.
3. Không đặt backup trong source repository, thư mục public hoặc artifact CI công khai.
4. Hạn chế sao chép sang cloud/sync chưa được phê duyệt.
5. Nếu có dữ liệu nhạy cảm, cân nhắc mã hóa/secret-handling theo policy.
6. Ghi ID và thời gian để phân biệt các phiên bản.
7. Đặt thời gian retention và tiêu hủy bản sao theo quy trình, không tích lũy vô hạn.

**Không có chuyện backup “chỉ là text nên không cần bảo mật”.**

## 31. So sánh before/after mà không làm lộ giá trị

Khi snapshot đã được lưu an toàn, trong log CI có thể chỉ in summary:

```powershell
$before = [Environment]::GetEnvironmentVariable('Path', 'User')
$length = if ($null -eq $before) { 0 } else { $before.Length }

[pscustomobject]@{
    Scope   = 'User'
    Name    = 'Path'
    Present = ($null -ne $before)
    Length  = $length
}
```

Nếu cần so sánh **trực tiếp**, hãy làm trong phiên quản trị được cấp quyền, hoặc ghi diff vào file được bảo vệ. Không đưa nguyên Path hoặc secret ra log chỉ vì muốn audit.

### Diff đúng đơn vị

Với `Path`, so sánh **các entry** và thứ tự, không chỉ độ dài:

```powershell
$separator = [string][IO.Path]::PathSeparator
$entries = @($before -split [regex]::Escape($separator))
```

Mẫu trên dùng để quan sát; trên Windows separator thường là `;`. Nếu `$before` rỗng/null, phải xử lý riêng để tránh tạo một entry giả rỗng.

## 32. Đừng xóa entry trùng bằng `Sort-Object -Unique` một cách mù quáng

`Path` là danh sách **có thứ tự ưu tiên**. Ví dụ:

```text
C:\Tools\v2;C:\Windows\System32;C:\Tools\v1
```

Nếu bạn tự sắp xếp lại theo chữ cái để loại trùng, thứ tự lookup executable có thể thay đổi.

Một cách sửa an toàn hơn:

- Giữ **thứ tự gốc** của các entry không liên quan.
- Xác định đúng entry được thêm bởi thay đổi của bạn.
- Chỉ bỏ entry đó khi rollback, nếu chưa có thay đổi hợp lệ đan xen.
- Với một thay đổi phức tạp, so sánh bản sao before/after và review thủ công.
- Đừng chuẩn hóa symlink/junction hoặc chữ hoa/thường toàn danh sách mà không hiểu hệ quả.

Bản sao giá trị trước thay đổi là cơ sở để **chứng minh phần nào đã đổi**, không phải giấy phép sắp xếp lại mọi thứ.

## 33. Phân biệt `Path` trùng với thư mục tương đương

Ví dụ hai entry:

```text
C:\Tools\bin
C:\Tools\bin\
```

có thể trỏ cùng directory trên nhiều hệ thống. Tương tự, junction/symlink có thể khiến hai chuỗi khác nhau trỏ một đối tượng filesystem.

Việc quyết định xem chúng có “trùng” không cần một policy:

- So khớp **chuỗi chính xác**: ít xâm phạm, dễ kiểm chứng.
- So khớp **không phân biệt hoa/thường**: phù hợp nhiều cấu hình Windows, nhưng không giải quyết mọi trường hợp.
- Chuẩn hóa đường dẫn: có thể thay đổi ý nghĩa junction/symlink hoặc path chưa tồn tại.
- Query filesystem: cần quyền, I/O và có thể gặp race.

Đối với bài toán **sao lưu trước thay đổi**, phải bảo toàn **chuỗi ban đầu chính xác**, kể cả các entry bạn nghi ngờ đang trùng. Đừng chỉnh dữ liệu trong quá trình backup.

## 34. Không đưa secret vào biến môi trường User/Machine nếu không cần

Một số ứng dụng dùng environment variable để nhận credential, nhưng **persist** secret ở User/Machine là quyết định rủi ro. Nhiều process mới theo scope có thể đọc environment, và Registry backup có thể lưu lại credential.

Nếu một biến chứa bí mật:

- Không in giá trị vào terminal hoặc CI log.
- Không đưa nó vào `.reg`/JSON backup lưu chung với tài liệu công khai.
- Sử dụng secret store hoặc cơ chế identity được cấp quyền khi khả thi.
- Giới hạn quyền đọc của backup.
- Nếu bản backup đã bị lộ, quy trình xử lý có thể cần **rotate credential**, không chỉ xóa file.
- Không chia sẻ nguyên snapshot để hỏi người khác “vì sao PATH hỏng”.

**Backup môi trường không phải một cơ chế quản lý secret chuyên dụng**.

## 35. Kiểm tra quyền trước khi sửa Machine scope

Machine environment tác động rộng và thường đòi quyền quản trị. Ngay cả khi PowerShell được mở elevated, điều đó **không phải lý do tự động thay Machine Path**.

Trước khi chỉnh:

1. Xác định yêu cầu nghiệp vụ thật sự cần toàn máy.
2. Kiểm tra có thể dùng User scope hay path tuyệt đối trong ứng dụng thay thế.
3. Sao lưu **Machine** và **User** nếu sự cố có thể liên quan cả hai.
4. Kiểm tra quyền và chính sách thay đổi của máy/đơn vị.
5. Xác định dịch vụ/process nào cần restart sau khi đổi.
6. Lập phương án rollback và thời gian triển khai.
7. Chỉ thực hiện khi được phê duyệt cho đúng phạm vi.

Không thử thay Machine Path trên máy đang phục vụ người khác chỉ để học cú pháp.

## 36. Khi sửa GUI, sao lưu phải xảy ra **trước khi nhấn Save**

Một quy trình sai:

```text
Mở Environment Variables
    → sửa Path
    → nhấn OK
    → thấy lỗi
    → mới đi tìm giá trị cũ
```

Lúc đó cửa sổ cũ có thể vẫn có `$env:Path`, nhưng nó **không phải bản sao bảo đảm đúng User/Machine persistent**.

Quy trình đúng:

```text
Mở GUI
    → xác định User/Machine
    → snapshot raw value + type / export key
    → kiểm tra file backup
    → mô tả phần sửa
    → áp dụng đúng một thay đổi
    → kiểm tra persistent scope và process mới
```

Nếu chưa có backup, **đóng hộp thoại mà không lưu**, xác minh lại trạng thái rồi mới thực hiện.

## 37. Rollback một User Path entry: nguyên tắc

Giả sử bạn đã thêm duy nhất:

```text
C:\LabTools\bin
```

vào User Path. Khi rollback:

1. Xác định entry do bạn thêm có còn đúng ở vị trí dự kiến không.
2. Kiểm tra người/installer khác có thay cùng danh sách từ lúc backup không.
3. Nếu không có xung đột, gỡ **đúng entry của bạn**, giữ nguyên những entry khác.
4. Nếu có xung đột, review diff, không dán đè cả chuỗi cũ.
5. Đọc lại raw User Path, xác minh kiểu còn phù hợp.
6. Mở process mới kiểm tra công cụ trước và sau vẫn hoạt động.
7. Ghi nhận kết quả rollback, giữ bản sao theo policy.

Nếu thao tác ban đầu đã làm hỏng toàn bộ Path, snapshot trước thay đổi là **đầu vào đáng tin nhất** để phục hồi, nhưng vẫn phải cân nhắc những thay đổi hợp lệ xảy ra sau đó.

## 38. Rollback một biến User vừa tạo

Nếu bạn đã tạo một biến **mới hoàn toàn** và snapshot xác nhận `Exists=false`, rollback đúng thường là **xóa value đó**, không thay bằng chuỗi rỗng.

Nếu snapshot xác nhận `Exists=true`, rollback phải phục hồi:

- Giá trị gốc.
- Kiểu dữ liệu gốc.
- Đúng key User/Machine.
- Phạm vi/ quyền tương ứng.

Trong PowerShell/.NET trên Windows, có API đặt hoặc xóa environment variable theo scope; nhưng cần kiểm tra hành vi với null/empty theo runtime. Nếu cần giữ `REG_EXPAND_SZ`, dùng cơ chế thích hợp để bảo toàn type và raw reference.

**Không đưa một snippet “xóa tất cả biến `LAB_*`” vào quy trình phục hồi**: prefix giống nhau không bảo đảm bạn sở hữu mọi value đó.

## 39. `reg import`: khi nào mới cân nhắc?

`reg import` có thể đưa nội dung `.reg` vào Registry hiện tại. Đây là **thao tác ghi** và có thể đòi quyền tùy scope.

Chỉ cân nhắc sau khi:

- Đã đọc nội dung `.reg` và xác minh nguồn tin cậy.
- Đã so sánh với giá trị hiện tại.
- Đã hiểu value nào sẽ bị overwrite.
- Đã biết import **không tự xóa mọi value mới** không có trong file.
- Đã xác định quyền quản trị và tác động lên ứng dụng.
- Có kế hoạch kiểm tra sau restore và cách phục hồi nếu import lỗi một phần.
- Có phê duyệt cho đúng máy/tài khoản.

Với một sửa đổi nhỏ trên Path, **khôi phục một entry/value được review** thường ít rủi ro hơn import cả HKCU/HKLM Environment key.

## 40. Bài lab an toàn: chỉ thay đổi Process scope

Bài lab sau chạy trong một phiên PowerShell bình thường, chỉ tạo **biến môi trường của process hiện tại**. Nó không đụng `User`, `Machine` hoặc Registry.

```powershell
# Dùng tên rất khó đụng biến có sẵn của phiên đang chạy.
$name = 'LAB_ENV_' + [guid]::NewGuid().ToString('N')

$before = [Environment]::GetEnvironmentVariable(
    $name, [EnvironmentVariableTarget]::Process
)

try {
    [Environment]::SetEnvironmentVariable(
        $name, 'before-change', [EnvironmentVariableTarget]::Process
    )

    $snapshot = [Environment]::GetEnvironmentVariable(
        $name, [EnvironmentVariableTarget]::Process
    )

    [Environment]::SetEnvironmentVariable(
        $name, 'after-change', [EnvironmentVariableTarget]::Process
    )

    $current = [Environment]::GetEnvironmentVariable(
        $name, [EnvironmentVariableTarget]::Process
    )

    if ($current -ne 'after-change') {
        throw 'Demo write verification failed'
    }

    # Rollback giá trị của giai đoạn demo.
    [Environment]::SetEnvironmentVariable(
        $name, $snapshot, [EnvironmentVariableTarget]::Process
    )

    $restored = [Environment]::GetEnvironmentVariable(
        $name, [EnvironmentVariableTarget]::Process
    )

    if ($restored -ne $snapshot) {
        throw 'Demo restore verification failed'
    }

    Write-Output 'PASS: snapshot -> modify -> restore in Process scope'
}
finally {
    # Phục hồi giá trị trước khi bắt đầu lab (thường là null).
    [Environment]::SetEnvironmentVariable(
        $name, $before, [EnvironmentVariableTarget]::Process
    )
}
```

### Điều cần quan sát

- Snapshot được lấy **trước** thao tác thay đổi.
- So sánh rõ giá trị “sau thay đổi”.
- Phục hồi từ snapshot được kiểm chứng.
- `finally` phục hồi trạng thái trước khi thử nghiệm khi đường thực thi bình thường hoặc gặp exception mà runtime xử lý.
- Không cần quyền administrator, không sửa Registry.

**Giới hạn:** Vì chỉ dùng Process scope, bản lab này minh họa **kỷ luật backup/restore**, không phải quy trình phục hồi Registry persistent. Process có thể bị kill trước `finally`; trong trường hợp đó nó cũng không còn tồn tại để giữ biến process-local.

## 41. Mở rộng lab: lưu snapshot vào file riêng

Nếu muốn thử kỹ năng backup bằng file nhưng **không dùng dữ liệu nhạy cảm**, hãy lưu một object giả lập:

```powershell
$testSnapshot = [pscustomobject]@{
    Scope      = 'Process'
    Name       = 'LAB_ENV_EXAMPLE'
    Exists     = $true
    Kind       = 'String'
    RawValue   = 'before-change'
    CapturedAt = (Get-Date).ToString('o')
}

$labFile = Join-Path ([IO.Path]::GetTempPath()) (
    'lab-env-snapshot-' + [guid]::NewGuid().ToString('N') + '.json'
)

$testSnapshot | ConvertTo-Json -Depth 4 |
    Set-Content -LiteralPath $labFile -Encoding UTF8

$readBack = Get-Content -LiteralPath $labFile -Raw |
    ConvertFrom-Json

if ($readBack.RawValue -ne $testSnapshot.RawValue) {
    throw 'Snapshot readback mismatch'
}

Write-Output "PASS: snapshot persisted and read back: $labFile"
```

Ví dụ tạo **một file JSON chứa dữ liệu giả lập**, không đọc Registry và không tự xóa file để người học có thể kiểm tra.

### Nếu dùng với dữ liệu thật

- Chọn thư mục lưu trữ có ACL đúng, không mặc định `%TEMP%` đủ an toàn cho secret.
- Ghi scope, type, existence và raw value thay vì chỉ một string.
- Chỉ đọc lại qua chương trình tin cậy.
- Dọn file theo policy sau khi xác minh, tránh thao tác xóa rộng.

## 42. Kiểm tra khác biệt giữa `User` và `Process` trong PowerShell

Một đoạn quan sát không chỉnh Registry:

```powershell
$name = 'Path'

$userValue = [Environment]::GetEnvironmentVariable($name, 'User')
$processValue = [Environment]::GetEnvironmentVariable($name, 'Process')

[pscustomobject]@{
    Name              = $name
    UserPresent       = $null -ne $userValue
    ProcessPresent    = $null -ne $processValue
    UserLength        = if ($null -eq $userValue) { 0 } else { $userValue.Length }
    ProcessLength     = if ($null -eq $processValue) { 0 } else { $processValue.Length }
    EqualAsString     = $userValue -ceq $processValue
}
```

Kết quả có thể cho thấy hai chuỗi **khác nhau**, điều đó hoàn toàn có thể đúng vì process có thể có Machine Path và các chỉnh sửa được kế thừa.

Đừng tự sửa User Path chỉ để làm `EqualAsString = True`. Đó **không** phải yêu cầu vận hành đúng.

## 43. CMD: đọc và sao lưu trước khi thay đổi

Trong CMD:

```cmd
echo %PATH%
```

hiển thị PATH của **CMD process hiện tại**, không phải một bản backup đầy đủ của `HKCU\Environment` và `HKLM\...\Environment`.

Có thể đọc Registry trực tiếp:

```cmd
reg query "HKCU\Environment" /v Path
```

```cmd
reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path
```

Các lệnh này **chỉ đọc**. Trên một máy, tên value có thể được ghi `Path` hoặc `PATH` (Windows Registry value names thường so sánh không phân biệt chữ hoa/thường).

### Vì sao không dùng `echo %PATH% > backup.txt` làm phương án duy nhất?

- Nó lấy **Process** value, có thể đã gộp hoặc mở rộng.
- Không giữ Registry type.
- Dấu `%` và cú pháp batch có thể gây khác biệt khi xử lý dữ liệu.
- Dễ ghi đè file cũ bằng `>`.
- File text được lưu không kèm scope hoặc trạng thái tồn tại.

Nếu cần backup persistent, dùng `reg export` hoặc phương pháp snapshot được kiểm chứng.

## 44. PowerShell: `$LASTEXITCODE` khi gọi `reg.exe`

`reg.exe` là chương trình native. Khi gọi từ PowerShell:

```powershell
& reg.exe export 'HKCU\Environment' $userBackup
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Registry export did not succeed: $rc"
}
```

Đây là mẫu tốt vì **đọc mã ngay sau lệnh native**. Đừng chạy thêm một command native khác rồi mới kiểm tra `$LASTEXITCODE`.

Trong PowerShell, `$?` chủ yếu là Boolean thành công/thất bại của lệnh gần nhất, còn `$LASTEXITCODE` là mã numeric của native executable theo ngữ cảnh. Một quy trình backup không nên coi việc **có output text** đồng nghĩa lệnh export thành công.

## 45. Windows PowerShell 5.1 và PowerShell 7: chỗ khác nhau

Cả hai đều có thể đọc Environment API trên Windows, nhưng:

- Windows PowerShell 5.1 dùng .NET Framework; PowerShell 7 dùng .NET hiện đại.
- Mặc định encoding của một số cmdlet ghi file khác nhau.
- Hành vi giá trị environment rỗng/null có thể thay đổi theo runtime.
- PowerShell 7 có thể chạy đa nền tảng, trong khi registry scopes `User`/`Machine` được nói ở đây là cơ chế **Windows**.
- Một số cmdlet/parameter khác nhau theo phiên bản.

Khi viết script phục hồi cho nhiều máy, cần **khóa runtime mục tiêu, test đường đọc/ghi và giữ raw registry type**. Không chỉ thử trên laptop PowerShell 7 rồi áp lên tất cả server PowerShell 5.1.

## 46. Windows và WSL: cùng máy không phải cùng environment

WSL chạy môi trường Linux với cách cấu hình shell và PATH khác Windows. Một thay đổi trong Windows User Path không phải lúc nào cũng được phản ánh tức thì vào shell WSL đang mở, và startup của Bash/Zsh trong WSL còn có các file riêng.

Đừng dùng:

```sh
export PATH="/some/linux/path:$PATH"
```

trong WSL rồi xem đó là bản sao của **Windows Registry Path**. Tương tự, `$env:Path` trong PowerShell Windows khác `PATH` trong Bash WSL.

**Scope phải gắn với runtime và OS cụ thể.** Khi làm tài liệu rollback, ghi rõ biến được chỉnh tại Windows Host, PowerShell session, WSL distribution hay container.

## 47. Một số cấu hình lâu dài khác ngoài `Path`

Nguyên tắc sao lưu trước thay đổi còn áp dụng cho:

| Đối tượng | Rủi ro nếu chỉ lưu một chuỗi |
| --- | --- |
| `JAVA_HOME`, `SDK_HOME`, `TOOL_HOME` User/Machine | Mất phiên bản/toolchain dự kiến; nhầm scope. |
| `PSModulePath` | Đổi thứ tự tìm module hoặc mất directory custom. |
| Registry của một ứng dụng | Kiểu dữ liệu/entry phụ thuộc nhau; import lại có thể overwrite cấu hình mới hơn. |
| Profile PowerShell | Source lại nhiều lần có thể thêm PATH/hook trùng. |
| CMD AutoRun (nếu có cấu hình) | Script khởi động có thể gây side effect cho mọi cửa sổ CMD. |
| Chính sách/proxy của một công cụ | Có thể nằm trong file, Registry hoặc manager riêng, không phải environment. |

Đối với cấu hình **không** nằm trong Environment Registry, phải xác định nguồn sự thật riêng: file cấu hình, policy hệ thống, GUI ứng dụng, dịch vụ hoặc database. Không giả định `reg export HKCU\Environment` là backup đầy đủ cho mọi cấu hình Windows.

## 48. Backup các file cấu hình ngoài Registry

Một ứng dụng có thể lưu cấu hình trong `.json`, `.ini`, `.config`, profile `.ps1`, XML hoặc thư mục per-user. Nếu thay đổi **lâu dài** các file đó:

1. Xác minh đường dẫn file là nguồn cấu hình thật.
2. Tạo bản sao **trước khi ghi** với tên phiên bản và phạm vi rõ.
3. Giữ encoding, line endings và quyền file khi quan trọng.
4. So sánh diff thay vì ghi đè toàn file không cần thiết.
5. Chỉ chỉnh mục cần thiết và kiểm thử parse/cấu hình.
6. Đảm bảo không có process khác đồng thời sửa file.
7. Rollback có chọn lọc nếu phần mềm cũng chỉnh file sau snapshot.

**Không mở rộng quyền đọc/ghi sang file bất kỳ** chỉ vì đang quản lý environment. Mỗi thay đổi cần được cấp quyền riêng và thực hiện trong phạm vi người vận hành sở hữu.

## 49. Snapshot trước khi update installer hoặc toolchain

Các installer thường sửa PATH và biến môi trường khi cài/uninstall. Khi một hệ thống build phụ thuộc vào toolchain:

- Ghi phiên bản hiện tại của tool.
- Snapshot User/Machine environment.
- Ghi những directory đang có mặt trong PATH.
- Lập danh sách các project sử dụng compiler/interpreter này.
- Sau cài đặt, mở process mới để kiểm tra executable được chọn.
- Nếu cần rollback, phục hồi **đúng thay đổi của installer**, không xóa toàn bộ biến.
- Kiểm tra ứng dụng/dịch vụ đang chạy trước khi restart.

Một backup Path **không đủ** để rollback toàn bộ installer nếu nó còn cài file, service, driver, registry key khác. Cần phương án rollback đúng sản phẩm, không chỉ đặt lại environment.

## 50. Tính nhất quán khi có nhiều người hoặc installer

Environment lâu dài có thể được thay đổi bởi:

- Người dùng trong GUI.
- Installer chạy elevated.
- Công cụ quản lý thiết bị hoặc policy.
- Script PowerShell/CMD.
- Phần mềm phát triển tự thêm tool path.
- Hệ điều hành hoặc phần mềm cập nhật.

Để giảm xung đột, quy trình nên:

1. Đọc snapshot trước thay đổi.
2. Chỉ định **expected current value** cho phần định sửa.
3. Ngay trước khi ghi, đọc lại và so sánh expected với actual.
4. Nếu khác, **dừng để review**, không ghi đè “last writer wins”.
5. Ghi đúng scope và key; cập nhật trạng thái sau khi thành công.
6. Sau ghi, verify lại đúng dữ liệu và loại value.
7. Ghi nhận ai/điều gì đã thực hiện thay đổi theo policy.

**Một phép check-then-write riêng lẻ không phải transaction atomic**; người khác vẫn có thể sửa giữa hai bước. Trong môi trường cạnh tranh cao, cần cơ chế quản lý cấu hình tập trung hoặc lock/transaction ở cấp phù hợp, không chỉ script tự so sánh chuỗi.

## 51. Đừng giả định backup tự động khôi phục mọi thứ

Bản sao Registry hoặc JSON không tự giải quyết:

- File executable đã bị gỡ.
- Service đang chạy với environment cũ.
- User không có quyền truy cập directory mới.
- DLL/plugin thay phiên bản.
- Cache của toolchain hoặc IDE.
- PATH bị sửa ở cấp process bởi launcher.
- Registry view/permissions hoặc policy đang áp đặt.
- Một tiến trình đã nạp module/lib cũ.
- Thay đổi của ứng dụng lưu bên ngoài Registry Environment.

Vì vậy, khôi phục cần **kiểm tra trạng thái ứng dụng** sau rollback, chứ không chỉ so chuỗi giá trị trước/sau.

## 52. Các tình huống sai phổ biến

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Chỉnh Path rồi mới nghĩ đến backup. | Không còn nguồn gốc đáng tin. | Snapshot **trước** khi mở thao tác ghi. |
| Chỉ lưu `$env:Path`. | Lưu process PATH đã gộp. | Lưu đúng User/Machine raw value. |
| Gộp User và Machine rồi ghi vào User. | Trùng entry, mất phân tách scope. | Chỉ đọc và sửa đúng scope được chọn. |
| Dùng `setx PATH "%PATH%;..."`. | Có thể bị cắt, mở rộng tham chiếu, nhân bản. | Dùng công cụ phù hợp, backup type/raw trước. |
| Tưởng `setx` đổi terminal hiện tại. | Kiểm tra sai, chạy sửa lặp. | Đọc persistent source và mở process mới. |
| Chỉ lưu raw string không lưu kind. | `REG_EXPAND_SZ` có thể thành `REG_SZ`. | Lưu cả Registry type. |
| Nhầm biến chưa có với biến đang rỗng. | Restore sai: xóa hoặc ghi rỗng. | Lưu marker `Exists`. |
| Lưu `.reg` vào Git/artifact public. | Rò đường dẫn/secret. | Folder có ACL, retention và bảo mật. |
| `reg export` lỗi nhưng vẫn chỉnh. | Không có backup dùng được. | Kiểm tra `$LASTEXITCODE`, kích thước/readback. |
| Import nguyên file `.reg` cũ không review. | Ghi đè cập nhật hợp lệ gần đây. | Rollback có chọn lọc sau diff. |
| Sắp xếp PATH rồi remove duplicate. | Đổi ưu tiên executable. | Giữ thứ tự và chỉ sửa entry liên quan. |
| Thêm directory không đáng tin lên đầu PATH. | Nguy cơ chạy executable giả. | Kiểm tra ACL và order. |
| Thay Machine PATH khi chỉ cần User. | Ảnh hưởng nhiều tài khoản/dịch vụ. | Chọn scope tối thiểu. |
| Dùng PowerShell SetEnvironmentVariable trên Linux và kỳ vọng Registry. | Không có User/Machine Registry Windows. | Phân biệt OS/runtime. |
| Kiểm tra bằng cửa sổ cũ. | Process giữ environment snapshot cũ. | Kiểm tra Registry rồi process mới. |
| Coi `.reg` là rollback cả installer. | Không khôi phục file/service/driver. | Dùng rollback plan của sản phẩm. |
| Chạy `reg import` từ file không rõ nguồn. | Có thể sửa registry ngoài phạm vi. | Review/verify nguồn, không chạy tự động. |
| Xóa tất cả biến có cùng prefix. | Có thể xóa cấu hình không thuộc mình. | Xác định đúng value và ownership. |
| Sao lưu secret vào JSON không mã hóa. | Tăng rủi ro lộ dữ liệu. | Secret-handling policy, ACL và rotation. |

## 53. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa “lâu dài”

**Hỏi:** Vì sao `$env:LAB_HOME = 'C:\Tools'` trong PowerShell không tương đương thay User environment?

**Đáp án:** `$env:` chỉnh environment của **process hiện tại**; giá trị User/Machine persistent trên Windows được lưu theo cơ chế Registry và được dùng cho những process mới phù hợp.

### Bài 2 — Scope gốc

**Hỏi:** Bạn muốn sửa chỉ User Path. Có đủ để lưu `$env:Path` không?

**Đáp án:** Không. `$env:Path` có thể chứa Machine Path và thay đổi process-local. Cần backup **User Path** riêng, tốt nhất gồm raw value và type Registry.

### Bài 3 — Vị trí Registry

**Hỏi:** User environment thường được lưu dưới key nào?

**Đáp án:** `HKEY_CURRENT_USER\Environment`.

### Bài 4 — Machine environment

**Hỏi:** Vì sao thay Machine Path cần thận trọng hơn User Path?

**Đáp án:** Nó có thể ảnh hưởng nhiều tài khoản/process và thường đòi quyền cao; cần đánh giá tác động, backup, review và rollback plan.

### Bài 5 — Kiểu dữ liệu

**Hỏi:** `REG_SZ` và `REG_EXPAND_SZ` khác nhau ở điểm nào?

**Đáp án:** `REG_EXPAND_SZ` có thể chứa tham chiếu environment để được mở rộng khi thích hợp; một backup chỉ lưu giá trị đã mở rộng có thể làm mất ngữ nghĩa gốc.

### Bài 6 — Raw Registry value

**Hỏi:** Tùy chọn nào của .NET RegistryKey giúp đọc `%VAR%` mà không mở rộng?

**Đáp án:** `[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames` dùng với `GetValue(...)` overload tương ứng.

### Bài 7 — File `.reg`

**Hỏi:** Công cụ Windows nào tạo bản export Registry key thành `.reg`?

**Đáp án:** `reg.exe export`, ví dụ `reg.exe export 'HKCU\Environment' $userBackup` trong PowerShell với đường dẫn backup được chọn an toàn.

### Bài 8 — Kiểm tra native status

**Hỏi:** Khi gọi `reg.exe` từ PowerShell, nên đọc biến nào ngay để biết export thành công?

**Đáp án:** `$LASTEXITCODE`, đồng thời kiểm tra file đầu ra mới được tạo và đọc được.

### Bài 9 — `setx`

**Hỏi:** Hai rủi ro quan trọng khi dùng `setx` thay PATH dài là gì?

**Đáp án:** Có thể **cắt** giá trị khi vượt giới hạn gán **1.024 ký tự**, và có thể **mở rộng tham chiếu** như `%JAVA_HOME%` thành chuỗi literal.

### Bài 10 — Môi trường của cửa sổ cũ

**Hỏi:** Chỉnh User Path persistent rồi `$env:Path` trong cửa sổ PowerShell đang mở chưa đổi: có chắc thao tác thất bại không?

**Đáp án:** Không. Process hiện tại có environment riêng; cần đọc lại persistent value và thử trong process mới phù hợp.

### Bài 11 — Import không phải Undo

**Hỏi:** Vì sao import `.reg` từ buổi sáng có thể làm mất thay đổi của installer buổi chiều?

**Đáp án:** Import có thể ghi đè giá trị hiện tại, không tự hòa giải thay đổi mới hơn hoặc hoàn tác chỉ phần do bạn chỉnh.

### Bài 12 — Trạng thái vắng mặt

**Hỏi:** Vì sao phải lưu trường `Exists` khi backup một biến?

**Đáp án:** Để phân biệt biến **chưa từng tồn tại** với biến có giá trị rỗng; phục hồi hai trường hợp có thể khác nhau.

### Bài 13 — PATH order

**Hỏi:** Có nên dùng `Sort-Object -Unique` để viết lại PATH không?

**Đáp án:** Không mặc định. PATH có thứ tự ưu tiên; sắp xếp lại có thể thay executable được chạy.

### Bài 14 — Secret trong backup

**Hỏi:** Tại sao không đính kèm nguyên file `HKCU_Environment.reg` vào một issue công khai?

**Đáp án:** File có thể chứa secret, username, directory và endpoint nội bộ. Cần ACL và cơ chế chia sẻ an toàn.

### Bài 15 — Process-only lab

**Hỏi:** Bài lab dùng `SetEnvironmentVariable(...,'Process')` có làm thay User/Machine Registry không?

**Đáp án:** Không. Nó chỉ đổi environment block của process hiện tại; vì vậy phù hợp để luyện snapshot/verify/restore an toàn.

### Bài 16 — PowerShell và `where`

**Hỏi:** Trong PowerShell Windows, nên gõ gì để gọi đúng công cụ tìm executable `where` của Windows?

**Đáp án:** `where.exe`, vì `where` có thể là alias của PowerShell `Where-Object`.

### Bài 17 — Khôi phục có chọn lọc

**Hỏi:** Bạn thêm `C:\LabTools` vào User Path, sau đó một installer khác thêm `C:\AnotherTool`. Rollback an toàn phải làm gì?

**Đáp án:** So sánh before/current, xác định entry mình đã thêm và chỉ bỏ phần đó nếu không có xung đột; không dán đè nguyên Path cũ làm mất `C:\AnotherTool`.

### Bài 18 — Backup của installer

**Hỏi:** Một `.reg` export Environment có đủ để rollback một installer đã thay service và file executable không?

**Đáp án:** Không. Nó chỉ lưu trạng thái Registry key được xuất; cần kế hoạch rollback của installer và kiểm tra các thành phần khác.

### Bài 19 — WSL

**Hỏi:** Vì sao `export PATH=...` trong Bash WSL không phải backup của Windows User Path?

**Đáp án:** WSL có environment/OS và cơ chế startup riêng; Windows persistent User/Machine environment nằm ở Registry Windows.

### Bài 20 — Kiểm tra backup

**Hỏi:** Nếu `reg export` trả lỗi và file backup rỗng, có nên tiếp tục chỉnh Machine Path không?

**Đáp án:** Không. **Dừng trước thay đổi**, xử lý lỗi backup/permission, tạo và xác minh bản sao hợp lệ rồi mới làm tiếp.

### Bài 21 — Null/empty

**Hỏi:** Vì sao phục hồi một biến bằng chuỗi rỗng có thể không giống phục hồi biến ban đầu không tồn tại?

**Đáp án:** Hai trạng thái khác nhau; thêm nữa, một số runtime/.NET version xử lý chuỗi rỗng thành yêu cầu xóa. Phải lưu `Exists` và kiểm tra semantics của API/Registry.

### Bài 22 — Nguyên tắc quyền

**Hỏi:** Khi chỉ một người dùng cần tool path, tại sao nên cân nhắc User scope trước Machine?

**Đáp án:** User có phạm vi nhỏ hơn, giảm ảnh hưởng lên account/dịch vụ khác và có thể không cần quyền quản trị, nếu hợp đồng ứng dụng cho phép.

## 54. Checklist trước khi thay đổi cấu hình thật

- [ ] Đã xác định **đúng biến, scope, host, runtime và người sở hữu**?
- [ ] Đã xác nhận thay đổi persistent thật sự cần thiết, thay vì chỉ cần Process scope?
- [ ] Đã chụp **giá trị trước thay đổi** từ nguồn User/Machine đúng?
- [ ] Đã giữ marker **Exists**, kể cả trường hợp null/empty?
- [ ] Đã giữ **Registry type** và raw `%VARIABLE%` khi cần?
- [ ] Nếu sửa Path, đã lưu **thứ tự toàn bộ entry**?
- [ ] Đã export `.reg` đúng Registry key khi cần?
- [ ] Đã kiểm tra mã thoát `reg.exe`?
- [ ] Đã kiểm tra file backup mới, không rỗng và có thể đọc lại?
- [ ] File backup có quyền truy cập phù hợp và không bị đưa vào repo/public CI artifact?
- [ ] Đã loại rủi ro lưu lộ secret, token hoặc endpoint nội bộ?
- [ ] Đã tránh `setx Path "%PATH%;..."`?
- [ ] Đã phân biệt Process `$env:Path` với User/Machine Path persistent?
- [ ] Có dùng công cụ giữ được type/raw khi thay `REG_EXPAND_SZ`?
- [ ] Đã kiểm tra entry mới có sẵn/trùng hay không?
- [ ] Directory mới có quyền/owner đáng tin và thứ tự PATH an toàn?
- [ ] Đã tránh thay cả Machine Path nếu chỉ cần User?
- [ ] Đã xác định **thay đổi tối thiểu** sẽ thực hiện?
- [ ] Ngay trước ghi đã đọc lại trạng thái để phát hiện thay đổi cạnh tranh?
- [ ] Nếu trạng thái khác snapshot, có dừng và review thay vì overwrite?
- [ ] Sau chỉnh đã đọc lại persistent source?
- [ ] Đã kiểm tra từ **process mới** có environment phù hợp?
- [ ] Đã xác minh executable được chọn đúng phiên bản/đường dẫn?
- [ ] Có kế hoạch rollback **có chọn lọc**, không import toàn bộ key mù quáng?
- [ ] Có ghi nhận kết quả và bảo quản backup theo thời hạn/ACL?
- [ ] Đã kiểm thử bài lab Process-only trước khi cân nhắc thay đổi User/Machine thật?

## 55. Tài liệu tham khảo chính thức

Các tài liệu dưới đây mô tả những API và công cụ quan trọng; cần đối chiếu với phiên bản Windows/.NET/PowerShell thật của môi trường vận hành:

1. [Microsoft Learn — PowerShell `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables).
2. [Microsoft Learn — `EnvironmentVariableTarget` (`Process`, `User`, `Machine`)](https://learn.microsoft.com/en-us/dotnet/api/system.environmentvariabletarget).
3. [Microsoft Learn — `Environment.GetEnvironmentVariable`](https://learn.microsoft.com/en-us/dotnet/api/system.environment.getenvironmentvariable).
4. [Microsoft Learn — `Environment.SetEnvironmentVariable`](https://learn.microsoft.com/en-us/dotnet/api/system.environment.setenvironmentvariable).
5. [Microsoft Learn — `RegistryKey.GetValue` và `DoNotExpandEnvironmentNames`](https://learn.microsoft.com/en-us/dotnet/api/microsoft.win32.registrykey.getvalue).
6. [Microsoft Learn — `reg export`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/reg-export).
7. [Microsoft Learn — `reg import`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/reg-import).
8. [Microsoft Learn — `setx` và các giới hạn](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx).

## 56. Tổng kết

**Trước khi thay đổi cấu hình Windows có hiệu lực lâu dài, hãy sao lưu đúng nguồn dữ liệu và chuẩn bị cách phục hồi.** `$env:Path` trong PowerShell hiện tại không tương đương User Path hoặc Machine Path trong Registry. Một bản sao đáng tin cần giữ **scope, sự tồn tại, giá trị raw, kiểu dữ liệu, thứ tự thành phần và thời điểm**; khi phù hợp, `reg.exe export` có thể lưu cả Environment key vào `.reg`, nhưng file backup phải được kiểm tra và bảo vệ như dữ liệu nhạy cảm.

Tránh dùng `setx` để chép nguyên Path đang hiển thị trong process sang cấu hình lâu dài: công cụ có giới hạn độ dài gán và có thể mở rộng tham chiếu `%VAR%`. Không sửa Machine scope khi User/Process là đủ, không sắp xếp lại Path tùy tiện và không import nguyên một `.reg` cũ như thao tác Undo không cần kiểm tra.

Quy trình đáng tin là **snapshot → xác minh backup → review thay đổi tối thiểu → thực hiện ở đúng scope → kiểm tra giá trị persistent → thử process mới → rollback có chọn lọc khi cần**. Với bài lab, chỉ sử dụng Process scope để học an toàn; với cấu hình User/Machine thật, cần quyền, kế hoạch vận hành và phương án hồi phục phù hợp.

Khi duy trì thói quen này, bạn có thể cấu hình shell, command lookup và môi trường Windows **mà không đánh đổi khả năng khôi phục hoặc làm mất cấu hình đã hoạt động trước đó**.
