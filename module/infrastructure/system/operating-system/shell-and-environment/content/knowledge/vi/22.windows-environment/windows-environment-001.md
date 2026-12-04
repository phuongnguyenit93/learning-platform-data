# Phạm vi Process, User và Machine

Bạn mở PowerShell rồi chạy `$env:MY_TOOL_HOME = 'C:\Tools'`; trong cửa sổ đó, chương trình nhận được giá trị mới. Nhưng khi mở một terminal khác, biến có thể biến mất. Ngược lại, bạn sửa biến trong giao diện **Environment Variables** của Windows, nhưng PowerShell đang mở vẫn hiển thị giá trị cũ. Hoặc bạn đặt một đường dẫn vào `Path` ở phạm vi User, rồi một dịch vụ chạy dưới tài khoản khác không tìm thấy executable.

Những hiện tượng này thường đến từ việc nhầm lẫn giữa ba phạm vi biến môi trường trên Windows:

- **Process:** môi trường thực tế của **một tiến trình đang chạy**, thường được kế thừa khi tạo tiến trình con.
- **User:** giá trị môi trường **được lưu bền vững cho một tài khoản Windows**, dùng khi môi trường của những tiến trình mới được xây dựng theo cơ chế Windows/launcher.
- **Machine:** giá trị môi trường **được lưu bền vững ở cấp máy**, áp dụng làm nguồn cấu hình chung cho những tiến trình tương lai theo chính sách hệ thống.

Bài thuộc chương **Môi trường Windows** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là hiểu biến môi trường khi chạy CMD, PowerShell và các chương trình native; biết truy vấn và chỉnh sửa đúng phạm vi, phân biệt giá trị **đang dùng** với giá trị **đã lưu**, bảo vệ `Path`/`PATHEXT`, và chẩn đoán lỗi “terminal này chạy được, terminal khác không”. Các ví dụ ưu tiên **chỉ đọc hoặc thay đổi Process tạm thời**, tránh sửa cấu hình User/Machine thật khi chưa có nhu cầu rõ ràng.

## 1. Mô hình tư duy: Process là ảnh chụp, User và Machine là nguồn cấu hình

Trong Windows, mỗi tiến trình có một **environment block**: tập hợp các cặp **tên → giá trị**, ví dụ `TEMP`, `USERNAME`, `PATH`, `COMSPEC`. Chương trình và shell trong tiến trình đó đọc những biến mà **tiến trình hiện có**, không tự hỏi registry cho từng lần mở rộng biến.

User và Machine lại là những **nguồn cấu hình bền vững**. Khi một tiến trình mới được tạo, thành phần tạo tiến trình có thể dựng môi trường từ các nguồn hệ thống, người dùng, hoặc **sao chép môi trường của tiến trình cha**, thậm chí cung cấp một block tùy chỉnh.

```mermaid
flowchart TD
    M["Machine variables<br/>cấu hình hệ thống"] --> L["Cơ chế dựng environment<br/>khi đăng nhập/khởi chạy"]
    U["User variables<br/>cấu hình tài khoản"] --> L
    L --> E["Environment block của launcher<br/>ví dụ Explorer, terminal host"]
    E --> P["PowerShell/CMD process"]
    P -->|"thừa hưởng snapshot khi tạo"| C["Child process"]
    P -->|"chỉnh $env: hoặc set"| P
    M -.->|"không tự viết lại mọi process đang chạy"| P
    U -.->|"không tự viết lại mọi process đang chạy"| P
```

**Sơ đồ là mô hình khái quát**, không phải cam kết thứ tự ghép biến giống nhau cho mọi launcher, service, session và Windows version. Một tiến trình mới thường thừa hưởng environment của **chương trình thực sự tạo ra nó**, không phải tự động lấy lại mọi giá trị User/Machine từ registry.

### 1.1. Bảng phân biệt nhanh

| Thuộc tính | Process | User | Machine |
| --- | --- | --- | --- |
| Đối tượng chính | Một process đang chạy và những child kế thừa nó. | Cấu hình bền vững của một tài khoản. | Cấu hình bền vững chung cấp máy. |
| Có tự lưu cho phiên đăng nhập sau? | **Không** nếu chỉ chỉnh Process. | **Có** khi được ghi bằng API/công cụ phù hợp. | **Có** khi được ghi bằng API/công cụ phù hợp. |
| Có ngay trong PowerShell/CMD hiện tại? | Có, khi sửa environment của chính process đó. | **Không tự động** cập nhật process đã mở. | **Không tự động** cập nhật process đã mở. |
| Quyền chỉnh sửa | Thường chỉ cần quyền của process đang chạy. | Quyền với cấu hình của tài khoản tương ứng. | Thường cần quyền quản trị/chính sách cho phép. |
| Dữ liệu lưu ở đâu? | Environment block trong process. | Thường là registry dưới `HKCU\Environment`. | Thường là registry dưới nhánh Environment của Session Manager. |
| Cách xem trong PowerShell | `$env:NAME`, `[Environment]::GetEnvironmentVariable(..., 'Process')`. | `[Environment]::GetEnvironmentVariable(..., 'User')`. | `[Environment]::GetEnvironmentVariable(..., 'Machine')`. |
| Ứng dụng phù hợp | Test, wrapper script, job có biến tạm, child processes. | Công cụ riêng của user, cấu hình workstation có chủ đích. | Toolchain/chính sách chung cần quản trị. |

**Một thay đổi Process không phải “thay đổi tất cả tiến trình”.** Một thay đổi User/Machine không phải “lệnh cập nhật trực tiếp cho mọi tiến trình đang mở”.

## 2. Process: môi trường thực của tiến trình hiện tại

Trong PowerShell trên Windows:

```powershell
$env:DEMO_SCOPE = 'process-only'
"Current value: $env:DEMO_SCOPE"
```

`$env:DEMO_SCOPE` đọc/ghi biến môi trường của **tiến trình PowerShell hiện tại**. Chương trình khác đã mở trước đó không tự thay đổi theo. Khi PowerShell thoát, phép gán này **không được tự lưu vào cấu hình User/Machine**.

Trong CMD:

```bat
set "DEMO_SCOPE=process-only"
echo %DEMO_SCOPE%
```

Lệnh `set` của CMD cũng đặt biến trong **môi trường của CMD hiện tại**. Nó không ghi bền vững vào User/Machine. Dạng `set "NAME=VALUE"` giúp tránh vô tình đưa khoảng trắng ở cuối thành một phần giá trị; dấu nháy bao ngoài không phải một phần giá trị theo cú pháp này.

### 2.1. Biến môi trường là dữ liệu, không phải biến nội bộ shell

PowerShell còn có các biến thông thường:

```powershell
$localValue = 'shell-variable'
$env:DEMO_SCOPE = 'environment-variable'

"PowerShell variable: $localValue"
"Environment variable: $env:DEMO_SCOPE"
```

`$localValue` là biến PowerShell, không tự trở thành environment variable cho ứng dụng native. `$env:DEMO_SCOPE` nằm trong environment block để các chương trình con thường có thể nhận được.

Tương tự, `Set-Variable` hoặc alias `set` **trong PowerShell** không giống builtin `set` **trong CMD**. Khi chuyển lệnh giữa hai shell, phải xác định bạn đang thao tác biến PowerShell hay biến môi trường Windows.

### 2.2. Process không có phạm vi chia sẻ toàn hệ thống

Hai cửa sổ PowerShell đang chạy là **hai process riêng**. Nếu cửa sổ A gán `$env:DEMO_SCOPE`, cửa sổ B không tự được cập nhật. Một ứng dụng thứ ba không nhận được giá trị chỉ vì biến có cùng tên trên máy.

Nếu bạn thực sự cần truyền dữ liệu giữa hai process đã tồn tại, hãy dùng cơ chế giao tiếp phù hợp như file, pipe, socket, database, API hoặc IPC khác. **Environment variable không phải bộ nhớ chia sẻ để đồng bộ trực tiếp các tiến trình đang chạy.**

## 3. Tiến trình con nhận môi trường bằng cách nào?

Khi một process tạo child, hệ điều hành và API tạo process thường cho phép child **thừa hưởng một bản sao environment** từ parent; launcher cũng có thể chỉ định một environment block riêng.

Ví dụ trong PowerShell trên Windows:

```powershell
$env:DEMO_SCOPE = 'inherited-by-child'

& $env:ComSpec /d /c 'set DEMO_SCOPE'
```

Ở hệ Windows thông thường, `$env:ComSpec` trỏ tới `cmd.exe`. CMD con được gọi trực tiếp từ PowerShell sẽ thấy biến `DEMO_SCOPE` nếu không có launcher sửa environment.

**Mẫu quan trọng:**

```text
PowerShell cha: DEMO_SCOPE=inherited-by-child
       |
       +-- cmd.exe con: bắt đầu với DEMO_SCOPE=inherited-by-child
       |
       +-- app.exe con: thường nhận DEMO_SCOPE tương tự
```

Việc child thừa hưởng giá trị ban đầu không có nghĩa child giữ liên kết trực tiếp đến biến của cha. Sau khi khởi chạy:

- Parent thay environment: child **không tự đồng bộ** theo.
- Child thay environment: parent **không tự đổi** theo.
- Child mới được tạo sau đó: thường thừa hưởng snapshot **tại thời điểm child được tạo**, nếu launcher không tùy chỉnh.

### 3.1. Thực nghiệm chỉ sửa Process và khôi phục trạng thái

Đoạn PowerShell dưới đây thay một tên biến thử nghiệm trong **Process hiện tại**, chạy CMD con để đọc nó, rồi khôi phục giá trị trước đó. Nó **không ghi registry User/Machine**.

```powershell
$name = 'LP_SCOPE_PROCESS_DEMO'
$before = [Environment]::GetEnvironmentVariable(
    $name,
    [EnvironmentVariableTarget]::Process
)

try {
    [Environment]::SetEnvironmentVariable(
        $name,
        'child-can-see-this',
        [EnvironmentVariableTarget]::Process
    )

    "Parent: $env:LP_SCOPE_PROCESS_DEMO"
    & $env:ComSpec /d /c 'set LP_SCOPE_PROCESS_DEMO'
}
finally {
    [Environment]::SetEnvironmentVariable(
        $name,
        $before,
        [EnvironmentVariableTarget]::Process
    )
}
```

Khi `before` là `$null` (chưa có biến), lệnh khôi phục sẽ gỡ giá trị tạm của Process. Nếu tên thử nghiệm đã tồn tại, giá trị trước được đặt lại. Hành vi với giá trị rỗng có thể khác giữa các phiên bản PowerShell/.NET; ví dụ dùng một tên hiếm để giảm va chạm.

**Không chạy ví dụ trong một phiên PowerShell đang giữ môi trường đặc biệt khó tái tạo** nếu không hiểu code. Tác dụng của `finally` giúp khôi phục khi có lỗi PowerShell thông thường, nhưng không bảo đảm chạy nếu process bị buộc kết thúc.

### 3.2. Tại sao mở PowerShell mới vẫn có thể thấy giá trị cũ?

Ví dụ bạn sửa `User:MY_TOOL` trong Registry hoặc GUI. Một **Windows Terminal** đã mở từ trước có thể giữ environment block cũ. Các tab PowerShell mới do terminal host đó tạo có thể tiếp tục kế thừa block cũ, tùy cách host dựng môi trường.

Tương tự, một IDE, CI agent hoặc service manager chạy lâu có thể tạo child với các biến đã được nạp từ lúc chương trình quản lý khởi động. **Mở một tab mới không nhất thiết là dựng lại environment từ User/Machine registry.**

## 4. User: cấu hình môi trường bền vững theo tài khoản

Phạm vi **User** lưu giá trị dành cho một tài khoản Windows, thường dưới nhánh registry:

```text
HKEY_CURRENT_USER\Environment
```

`HKEY_CURRENT_USER` (HKCU) là hạng mục registry của **tài khoản đang chạy process**. Nếu bạn dùng tài khoản khác, session khác hoặc service account, **User environment khác nhau**.

### 4.1. Đọc User scope bằng PowerShell

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE',
    [EnvironmentVariableTarget]::User
)
```

Lệnh này hỏi giá trị được lưu ở phạm vi User. Nó **không nhất thiết trùng** với `$env:DEMO_SCOPE` trong PowerShell đang chạy.

Với một tên không tồn tại ở User scope, API thường trả `$null`. Không suy luận từ việc Process có giá trị rằng User scope nhất định có giá trị.

### 4.2. Ghi User scope là thay đổi bền vững

Cú pháp .NET/PowerShell để ghi một biến User:

```powershell
# CHI MINH HOA: thay doi cau hinh ben vung cua tai khoan.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_USER_SETTING',
    'example-value',
    [EnvironmentVariableTarget]::User
)
```

Lệnh này thực sự **ghi cấu hình User**, không chỉ thay Process hiện tại. Để xóa biến User do bạn sở hữu:

```powershell
# CHI MINH HOA: xoa cau hinh User co ten nay.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_USER_SETTING',
    $null,
    [EnvironmentVariableTarget]::User
)
```

**Không chạy hai lệnh trên như bài test mặc định trên máy dùng cho công việc.** Chỉ chỉnh biến bạn sở hữu, đã kiểm tra có trùng tên ứng dụng khác không và có phương án khôi phục. Đặc biệt, **không xóa hoặc ghi đè `Path`, `TEMP`, `USERPROFILE` hay biến được tổ chức quản lý** chỉ để thử scope.

### 4.3. User không có nghĩa “chỉ một process”

User là **nguồn cấu hình dài hạn của tài khoản**. Nhiều tiến trình tương lai của tài khoản đó có thể nhận nó khi launcher dựng environment phù hợp. Nó không bị ràng buộc với một cửa sổ CMD riêng, nhưng cũng không tự tạo một biến “dùng chung tức thời” cho các CMD/PowerShell đang chạy.

Nếu ứng dụng đang hoạt động nhận một thông báo thay đổi môi trường, ứng dụng **có thể** quyết định nạp lại cấu hình của nó; nhưng điều này là logic của ứng dụng/launcher, không phải Windows tự viết đè environment block của mọi process.

## 5. Machine: cấu hình môi trường bền vững cấp máy

Phạm vi **Machine** thường được lưu ở nhánh registry hệ thống:

```text
HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment
```

Một biến Machine có thể góp phần vào môi trường mặc định của nhiều tài khoản, tùy cách Windows và launcher dựng môi trường cho process. Chỉnh Machine scope thường cần **quyền quản trị** hoặc quyền registry cụ thể được cấp.

### 5.1. Đọc Machine scope

Trong PowerShell:

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO_SCOPE',
    [EnvironmentVariableTarget]::Machine
)
```

Đọc Machine scope không đồng nghĩa yêu cầu quyền admin trong mọi trường hợp. Tuy nhiên, một số chính sách có thể giới hạn quyền hoặc khả năng quan sát các giá trị.

### 5.2. Ghi Machine scope ảnh hưởng rộng

Cú pháp ghi Machine scope:

```powershell
# CHI MINH HOA, KHONG CHAY: thay doi cau hinh cap may.
[Environment]::SetEnvironmentVariable(
    'LP_DEMO_MACHINE_SETTING',
    'example-value',
    [EnvironmentVariableTarget]::Machine
)
```

Không dùng ví dụ này làm thử nghiệm trên máy đang phục vụ công việc. Chỉnh Machine environment là một **thay đổi quản trị có tác động diện rộng**: process tương lai, dịch vụ, toolchain hoặc tài khoản khác có thể bị ảnh hưởng.

Nếu cần thay đổi thực sự, phải theo quy trình quản lý cấu hình của tổ chức, kiểm tra quyền, backup giá trị cũ, xác định ứng dụng/agent cần khởi động lại và có rollback. **Chạy PowerShell với quyền admin không làm một thay đổi sai trở nên an toàn.**

### 5.3. Machine không phải environment của kernel cho mọi process

Không có một environment block Machine duy nhất được “gắn trực tiếp” vào tất cả process đang chạy. Dữ liệu Machine được lưu ở cấp hệ thống, còn mỗi process vẫn có **environment riêng** được tạo trước hoặc sau thay đổi.

Một service có thể có môi trường riêng được cấu hình qua Service Control Manager, tài khoản dịch vụ, manager hoặc biến bổ sung của ứng dụng. Thay Machine environment **không bảo đảm** service đang chạy sẽ nhận giá trị mới; đôi khi cần restart service/manager theo quy trình phù hợp.

## 6. Cùng một tên biến ở nhiều scope: biến nào có hiệu lực?

Giả sử cả Machine và User cùng có biến `APP_MODE` với giá trị khác nhau, còn một PowerShell đang chạy lại tự đặt `$env:APP_MODE='local-test'`.

Ba giá trị có thể cùng tồn tại **ở ba nơi khác nhau**:

| Nơi đọc | Ví dụ giá trị | Điều nó phản ánh |
| --- | --- | --- |
| `[Environment]::GetEnvironmentVariable('APP_MODE','Machine')` | `machine-default` | Giá trị lưu Machine. |
| `[Environment]::GetEnvironmentVariable('APP_MODE','User')` | `user-choice` | Giá trị lưu User của tài khoản hiện tại. |
| `$env:APP_MODE` hoặc target `'Process'` | `local-test` | Giá trị mà PowerShell hiện tại **đang sử dụng**. |

Khi Windows tạo môi trường người dùng bình thường, giá trị cùng tên ở User thường được ưu tiên trong cơ chế ghép cấu hình, nhưng **không nên áp dụng một quy tắc thứ tự đơn giản cho mọi process/launcher**: launcher có thể cung cấp environment block riêng, parent có thể override, service có cơ chế riêng. Đặc biệt, **`Path` có cách kết hợp User/Machine đặc thù**, không nên coi nó như biến thường được ghi đè nguyên chuỗi.

Điều có tính quyết định đối với **một chương trình đang chạy** là **giá trị trong environment của chính process đó**, không phải giá trị bạn nhìn thấy trong một registry scope riêng.

### 6.1. PowerShell: xem cả ba scope mà không sửa gì

```powershell
$name = 'APP_MODE'

foreach ($scope in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable($name, $scope)

    if ($null -eq $value) {
        ('{0}: <not defined>' -f $scope)
    }
    else {
        ('{0}: [{1}]' -f $scope, $value)
    }
}
```

Đây là mẫu **chỉ đọc**. Hãy thay `APP_MODE` bằng tên bạn muốn kiểm tra. Không dùng kết quả để công khai những biến chứa token, mật khẩu hoặc dữ liệu riêng tư.

**Lưu ý:** PowerShell có thể diễn giải `$scope:` theo quy tắc tên biến scope/drive. Vì vậy, ví dụ trên đã dùng **format string** để tạo câu hiển thị thay vì đặt ngay dấu `:` sau tên biến. Trong script khác, cũng có thể viết `${scope}:` để làm rõ ranh giới tên biến:

```powershell
'{0} = [{1}]' -f $scope, $value
```

Trong code production, cách format tường minh thường dễ đọc và ít gặp lỗi parser hơn.

### 6.2. Chỉnh đúng scope thay vì chỉ nhìn tên giống nhau

Nếu chạy:

```powershell
$env:APP_MODE = 'local-test'
```

bạn đã thay **Process**, không phải User. Nếu chạy:

```powershell
[Environment]::SetEnvironmentVariable(
    'APP_MODE', 'user-choice', 'User'
)
```

bạn đã ghi **User** theo cơ chế .NET. Process hiện tại có thể **vẫn** thấy `local-test`, vì registry change không tự thay environment block hiện có.

Không viết code đọc User rồi ghi Process và tuyên bố “đã đổi User”. Cần xác định rõ **đích đọc**, **đích ghi** và **thời điểm ứng dụng cần nhận giá trị**.

## 7. PowerShell: `$env:`, `Env:` và API `System.Environment`

Trong PowerShell, biến môi trường được trình bày qua **Environment provider**, với drive `Env:`.

Ví dụ chỉ đọc:

```powershell
$env:PATH
Get-ChildItem Env:
Get-Item Env:PATH
```

Những lệnh trên hiển thị environment **của PowerShell hiện tại**. Chúng không liệt kê tách biệt toàn bộ cấu hình User và Machine đã lưu.

### 7.1. Các lệnh thường gặp

| Cú pháp PowerShell | Phạm vi chính | Lưu ý |
| --- | --- | --- |
| `$env:DEMO = 'x'` | Process hiện tại. | Child khởi chạy sau đó thường kế thừa. |
| `$env:DEMO` | Đọc Process hiện tại. | Có thể khác User/Machine registry. |
| `Get-ChildItem Env:` | Liệt kê Process environment. | Dễ lộ thông tin nhạy cảm khi chia sẻ output. |
| `Remove-Item Env:DEMO` | Gỡ biến ở Process hiện tại. | Không xóa cấu hình User/Machine. |
| `[Environment]::GetEnvironmentVariable('DEMO','Process')` | Đọc Process. | Tương ứng environment block hiện có. |
| `[Environment]::GetEnvironmentVariable('DEMO','User')` | Đọc giá trị User lưu. | Windows-specific khi nói về registry persistence. |
| `[Environment]::GetEnvironmentVariable('DEMO','Machine')` | Đọc giá trị Machine lưu. | Không tự phản ánh mọi process. |
| `[Environment]::SetEnvironmentVariable('DEMO','x','User')` | Ghi User bền vững. | Không mặc định cập nhật `$env:DEMO` ngay. |
| `[Environment]::SetEnvironmentVariable('DEMO','x','Machine')` | Ghi Machine bền vững. | Quyền cao hơn và tác động rộng hơn. |

Trong những lời gọi ví dụ, PowerShell có thể chuyển chuỗi `'User'`/`'Machine'` thành enum `System.EnvironmentVariableTarget`. Nếu muốn mã rõ kiểu hơn:

```powershell
[Environment]::GetEnvironmentVariable(
    'DEMO',
    [EnvironmentVariableTarget]::Process
)
```

### 7.2. Gỡ Process khác với gỡ User/Machine

Xóa giá trị Process thử nghiệm:

```powershell
Remove-Item Env:LP_SCOPE_PROCESS_DEMO -ErrorAction SilentlyContinue
```

Lệnh trên **không** xóa tên đó ở registry User/Machine. Ngược lại, `SetEnvironmentVariable(name, $null, 'User')` xóa giá trị **User** bền vững; nếu Process đang có bản sao, nó có thể vẫn tiếp tục dùng bản sao cho đến khi thay đổi riêng.

### 7.3. Giá trị rỗng, thiếu biến và PowerShell version

Ở Windows, tên biến môi trường không phân biệt hoa thường theo cách lookup thông dụng, nhưng **giá trị** vẫn có thể chứa chữ hoa/thường có ý nghĩa đối với ứng dụng. Hành vi gán chuỗi rỗng vào `Env:` có thay đổi giữa các phiên bản PowerShell/.NET: một số phiên bản cũ coi gán `''` như xóa biến, trong khi những phiên bản mới cho phép phân biệt giá trị rỗng và giá trị không tồn tại theo quy tắc tương ứng.

Khi viết script portable giữa Windows PowerShell 5.1 và PowerShell 7+, hãy:

- Dùng tên biến chính xác, không dựa vào khác biệt viết hoa tên để tạo hai biến.
- Dùng `$null` hoặc thao tác xóa **có chủ đích** khi muốn biến không tồn tại.
- Dùng phép thử rõ để phân biệt *undefined* và *empty* nếu ứng dụng phụ thuộc vào điều đó.
- Kiểm tra version và nền tảng trước khi dựa vào chi tiết provider/encoding.

Không hiểu `$null` và `''` là giống nhau trong mọi trường hợp.

## 8. CMD: `set` là Process, `setx` là cấu hình bền vững

Trong **Command Prompt (`cmd.exe`)**:

```bat
set "DEMO_SCOPE=from-current-cmd"
echo %DEMO_SCOPE%
```

đặt biến **trong CMD process hiện tại**. Với child tạo từ CMD, biến có thể được kế thừa theo cơ chế Windows. Khi CMD đóng, giá trị do `set` đặt không tự ghi User/Machine.

### 8.1. Liệt kê và kiểm tra biến trong CMD

```bat
set
set PATH
echo %PATH%
```

- `set` không đối số thường liệt kê môi trường của **CMD hiện tại**.
- `set PATH` liệt kê các tên bắt đầu bằng tiền tố `PATH` theo quy tắc CMD.
- `echo %PATH%` mở rộng biến thành chuỗi ngay khi CMD phân tích dòng.

**Không đăng nguyên output của `set` lên issue công khai**: môi trường có thể chứa secret, URL nội bộ, tên máy hoặc đường dẫn riêng tư.

### 8.2. `setlocal` và `endlocal` giới hạn thay đổi trong batch

Trong file `.cmd`/`.bat`:

```bat
@echo off
setlocal

set "LP_SCOPE_CMD_DEMO=inside-batch"
echo In batch: %LP_SCOPE_CMD_DEMO%

endlocal
```

`setlocal` bắt đầu phạm vi environment cục bộ cho batch; `endlocal` khôi phục trạng thái môi trường theo cơ chế CMD. Đây là một kỹ thuật tránh để batch sửa environment của CMD gọi ngoài ý định.

Các trường hợp phức tạp có `endlocal & set ...`, delayed expansion hoặc nhiều lớp batch có quy tắc parse riêng; đừng coi `setlocal` là kiểu `local` của Bash hay một sandbox filesystem.

### 8.3. `setx` viết giá trị bền vững, không cập nhật CMD đang mở

Trên Windows có tiện ích `setx`, dạng thường gặp:

```bat
rem CHI MINH HOA, KHONG CHAY: ghi bien User ben vung.
setx LP_DEMO_USER_SETTING example-value
```

Và một biến thể Machine:

```bat
rem CHI MINH HOA, KHONG CHAY: can quyen va chinh sach Machine.
setx LP_DEMO_MACHINE_SETTING example-value /M
```

Các ví dụ này **sửa cấu hình thật** nếu chạy; chúng không phải bài thử Process. `setx` thường **không thay biến trong chính CMD đang gọi**. Vì vậy:

```bat
setx DEMO_SCOPE new-value
echo %DEMO_SCOPE%
```

có thể vẫn in giá trị cũ hoặc không có gì, dù User store đã thay. Mở một terminal mới cũng chỉ nhận giá trị mới khi launcher của terminal dựng environment cập nhật.

### 8.4. Vì sao tránh dùng `setx PATH ...`?

`setx` có các rủi ro đã được ghi nhận trên những bản Windows/tooling:

- Giới hạn độ dài/truncation trong một số phiên bản và ngữ cảnh (lịch sử `setx` có giới hạn **1.024 ký tự** đối với giá trị được ghi).
- Mở rộng tham chiếu biến và làm mất cấu trúc tham chiếu ban đầu, ví dụ những đoạn `%SystemRoot%`.
- Ghi đè cả `Path` thay vì thêm an toàn một mục.
- Không cập nhật Process đang chạy.
- Với `/M`, phạm vi ảnh hưởng là Machine và thường cần quyền quản trị.

**Không sửa Path User hoặc Machine bằng cách chạy `setx PATH "%PATH%;..."`**. `%PATH%` trong CMD hiện tại thường đã là **chuỗi hiệu lực đã được ghép** từ nhiều nguồn; ghi nó nguyên vào một scope có thể nhân đôi các mục, tạo vòng lặp giá trị hoặc phá ưu tiên.

Nếu cần một thay đổi bền vững, ưu tiên giao diện Environment Variables hoặc API/automation có kiểm soát, đọc **giá trị đúng scope**, backup và kiểm tra sau ghi.

## 9. User/Machine được lưu ở registry ở đâu?

Các vị trí phổ biến trên Windows:

| Scope | Nhánh registry thường gặp | Ý nghĩa |
| --- | --- | --- |
| User | `HKEY_CURRENT_USER\Environment` | Cấu hình môi trường bền vững của tài khoản hiện hành. |
| Machine | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | Cấu hình môi trường bền vững cấp máy. |
| Process | **Không có một registry key Process chung** | Environment block thuộc tiến trình đang chạy. |

Ví dụ **chỉ đọc** từ CMD:

```bat
reg query "HKCU\Environment"
reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
```

**Chú ý:** `reg query` có thể in nhiều giá trị, gồm đường dẫn nhạy cảm hoặc cấu hình nội bộ. Khi cần tra một biến cụ thể, có thể dùng tham số `/v NAME` của công cụ để giảm dữ liệu bị lộ.

### 9.1. Truy vấn registry và truy vấn .NET không hoàn toàn giống nhau

Registry có thể lưu các loại giá trị như `REG_SZ` hoặc `REG_EXPAND_SZ`; một chuỗi chứa `%SystemRoot%` có thể được xử lý theo quy tắc mở rộng khi môi trường được dựng. API .NET và công cụ registry có thể trình bày/diễn giải giá trị khác nhau trong một số tình huống.

Khi điều tra một `Path` bất thường, cần phân biệt:

1. **Raw stored value** trong registry (đường dẫn hoặc tham chiếu chưa mở rộng).
2. **Giá trị API trả về** cho scope cụ thể.
3. **Giá trị Process thực đang dùng** sau khi môi trường đã được dựng/ghi đè.

Không lấy một kết quả đọc registry duy nhất để suy luận chắc chắn ứng dụng đang có environment gì.

### 9.2. Không chỉnh registry trực tiếp khi không cần thiết

`reg add`, `reg delete` hoặc Registry Editor có thể thay biến bền vững mà không kiểm tra hợp đồng của ứng dụng. Một thao tác ghi sai `Path` có thể ảnh hưởng nhiều chương trình, kể cả sau lần đăng nhập tiếp theo.

Ưu tiên giao diện môi trường của Windows hoặc API được thiết kế cho biến môi trường, theo chính sách thay đổi cấu hình. Nếu buộc phải viết registry trực tiếp, phải hiểu loại registry value, cách expansion, thông báo thay đổi, quyền và rollback; bài học này **không yêu cầu** thực hiện thao tác đó.

## 10. Thay đổi User/Machine có đến mọi terminal đang mở không?

**Không tự động.** Windows không ép mọi process đang chạy thay đổi environment block chỉ vì registry User hoặc Machine đổi.

Windows có cơ chế phát thông báo **`WM_SETTINGCHANGE`** với nội dung liên quan `Environment`, để các ứng dụng/launcher quan tâm có cơ hội nhận biết cấu hình đã thay. Tuy nhiên:

- Ứng dụng có thể không xử lý thông báo.
- Service, terminal host, IDE hoặc process không có message loop phù hợp có thể không nạp lại.
- Child mới có thể thừa hưởng môi trường **cũ** từ parent đang chạy.
- Một process tự đặt biến Process sẽ không tự bỏ override khi registry thay đổi.
- CI/container/remote session có thể dựng environment theo chính sách riêng.

Do đó không có câu trả lời đúng cho mọi tình huống như “chỉ cần mở tab mới” hoặc “luôn phải reboot máy”.

### 10.1. Cách chẩn đoán sau khi chỉnh biến bền vững

1. Đọc đúng scope User/Machine bằng API, xác nhận giá trị **đã lưu**.
2. Đọc `$env:NAME` trong PowerShell hiện tại, xác nhận **giá trị Process**.
3. Xác định process thực sự **tạo terminal mới**: Explorer, Windows Terminal, IDE, SSH server, CI agent hay service manager.
4. Kiểm tra nó đã cập nhật environment chưa; nếu chưa, **đóng/mở lại launcher theo quy trình an toàn**, đăng xuất/đăng nhập hoặc restart service khi thích hợp.
5. Mở phiên mới và kiểm tra Process scope ngay trong phiên đó.
6. Nếu khác kỳ vọng, kiểm tra biến trùng tên ở User/Machine, process override và các profile/startup scripts.

**Không tự restart dịch vụ hoặc yêu cầu reboot chỉ để thử.** Trong môi trường tổ chức, restart có thể làm gián đoạn công việc của người khác; cần xác nhận owner và thời điểm phù hợp.

### 10.2. PowerShell profile khác Windows User scope

Một profile PowerShell có thể chứa:

```powershell
$env:APP_MODE = 'from-profile'
```

Mỗi khi một PowerShell thích hợp tải profile đó, nó sẽ **đặt biến trong Process**. Đây **không phải** một lệnh ghi User environment registry, dù profile nằm trong thư mục của user và được chạy ở nhiều phiên.

Ngược lại, một biến User được ghi vào registry có thể xuất hiện trong process **không chạy PowerShell**, nếu launcher dựng environment từ nguồn đó. Đừng nhầm `$PROFILE` với tham số `'User'` của `[Environment]::SetEnvironmentVariable`.

## 11. `Path` là trường hợp đặc biệt: ghép scope và tìm executable

Trên Windows, biến `Path`/`PATH` chứa danh sách đường dẫn thư mục, thường phân cách bằng dấu **`;`**. CMD, PowerShell và cơ chế khởi chạy process native có quy tắc tìm executable liên quan tới `Path`, nhưng **không hoàn toàn giống nhau**.

### 11.1. Ghép Machine Path và User Path

Khi Windows dựng môi trường user thông thường, `Path` từ Machine và User thường được **kết hợp** theo quy tắc đặc biệt thay vì đơn giản dùng User để thay toàn bộ Machine như một biến thông thường.

Hình dung:

```text
Machine Path: C:\Windows\System32;C:\Windows
User Path:    C:\Users\Example\Tools
Effective Process Path (minh họa):
              C:\Windows\System32;C:\Windows;C:\Users\Example\Tools
```

**Chỉ là minh họa**, không phải giá trị thật của máy, cũng không bảo đảm mọi launcher giữ cùng thứ tự/chuỗi. Process hoặc launcher có thể thêm, bỏ, reorder hoặc đặt `Path` tùy chỉnh.

Vì thế, khi so sánh:

```powershell
$env:Path
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
```

ba chuỗi có thể khác nhau mà **không phải lỗi**. `Process Path` thường là điều quan trọng nhất khi tìm executable mà **một process cụ thể** sẽ gọi.

### 11.2. Tìm executable đúng ngữ cảnh

Trong CMD:

```bat
where cmd
echo %PATH%
echo %PATHEXT%
```

Trong PowerShell:

```powershell
Get-Command cmd.exe -All
Get-Command git -All
$env:Path
$env:PATHEXT
```

- `where.exe`/`where` theo ngữ cảnh CMD tìm file/executable theo quy tắc công cụ.
- `Get-Command` xem cách PowerShell phân giải command, kể cả alias/function/cmdlet tùy tên.
- `PATHEXT` ảnh hưởng việc tìm phần mở rộng lệnh trên Windows ở những ngữ cảnh phù hợp.
- Có những quy tắc ưu tiên của `CreateProcess`, CMD và PowerShell ngoài bản thân Path, nên không suy ra chính xác mọi hành vi chỉ từ thứ tự chuỗi.

Trong PowerShell, `where` có thể là alias của `Where-Object`; khi cần tiện ích Windows dùng `where.exe` để tránh nhập nhằng.

### 11.3. Thêm Path tạm trong Process, không ghi registry

Ví dụ PowerShell **chỉ sửa Process**:

```powershell
$toolDirectory = Join-Path $HOME 'Tools'

if (Test-Path -LiteralPath $toolDirectory -PathType Container) {
    $entries = $env:Path -split ';'

    if ($entries -notcontains $toolDirectory) {
        $env:Path = "$env:Path;$toolDirectory"
    }
}
```

Ví dụ thêm vào cuối `Path` để giảm nguy cơ **che** executable hệ thống hiện tại. Nó còn có những giới hạn:

- Không chuẩn hóa mọi biến thể dấu gạch, dấu `\` cuối, junction/symlink hoặc tham chiếu môi trường.
- `-notcontains` là so sánh phù hợp với danh sách chuỗi đơn giản, không phải bộ chuẩn hóa path hoàn chỉnh.
- Chỉ nên thêm thư mục **đáng tin**, do bạn/đơn vị quản lý.
- Không bảo đảm chương trình trong thư mục có version và signature mong muốn.
- Không tự cập nhật User/Machine store; thay đổi mất khi Process kết thúc.

Trong **script quan trọng**, dùng đường dẫn executable đã xác minh hoặc cơ chế quản lý toolchain có phiên bản rõ thay vì tự chỉnh PATH rồi hy vọng chọn đúng command.

## 12. Khi nào nên chọn Process, User hoặc Machine?

| Nhu cầu | Scope thường hợp lý | Giải thích |
| --- | --- | --- |
| Test cấu hình một lệnh hoặc một script. | **Process** | Dễ giới hạn, không để lại registry thay đổi. |
| Truyền token tạm cho child trong job. | **Process** hoặc kênh secret chuyên dụng. | Không ghi secret bền vững, nhưng vẫn phải bảo vệ environment/process logs. |
| Thêm một CLI riêng cho tài khoản người dùng, theo chính sách. | **User** khi cần bền vững. | Không tác động toàn bộ tài khoản khác. |
| Toolchain chung cấp máy được quản trị. | **Machine** khi có quyền và yêu cầu. | Cần quản lý thay đổi cho nhiều user/process tương lai. |
| Biến riêng của một Windows Service. | **Cấu hình service/manager** nếu hỗ trợ. | Ranh giới vận hành thường tốt hơn ghi Machine toàn hệ thống. |
| Giá trị theo job trong CI. | **Job/process environment** của CI. | Tái lập, rõ dependency, tránh registry máy runner. |
| Một biến cho các app đang chạy cùng cập nhật tức thời. | **Không scope environment nào giải quyết trực tiếp** | Dùng IPC/cấu hình đọc lại, không coi User/Machine là shared memory. |
| Thay PATH cho phiên terminal duy nhất. | **Process** | Tránh để thay đổi thử nghiệm ảnh hưởng các phiên sau. |
| Cấu hình chung cho nhiều container. | **Orchestrator/job specification** | Windows registry của host không tự là nguồn environment của container. |

**Câu hỏi ra quyết định:** biến cần tồn tại **bao lâu**, **ai được phép nhìn thấy**, **tiến trình nào cần nhận**, **ai chịu trách nhiệm rollback** và **khi nào launcher tạo environment mới**?

## 13. Quyền truy cập và rủi ro bảo mật

Biến môi trường là cách truyền cấu hình tiện dụng, **không phải kho bí mật an toàn mặc định**.

### 13.1. Tại sao không nên đặt secret trong User/Machine tùy tiện?

- Giá trị có thể được lưu bền vững và lộ qua công cụ quản trị, log, dump hoặc các cơ chế quan sát phù hợp quyền.
- Mọi process con kế thừa environment có thể vô tình nhận dữ liệu không cần thiết.
- Chương trình debug hoặc script `Get-ChildItem Env:` có thể in token.
- Machine scope tăng phạm vi tiếp cận của cấu hình so với biến chỉ dành cho job.
- Thay biến cho một tài khoản không đồng nghĩa tạo được phân quyền đọc chỉ cho một chương trình.

Với credential, ưu tiên **secret store/cơ chế cấp phát theo job hoặc ứng dụng** có quản lý quyền, thời hạn và rotation. Nếu buộc phải truyền qua environment, hạn chế vòng đời, process nhận được, log và quyền truy cập.

### 13.2. `PATH` và `PATHEXT` là đầu vào ảnh hưởng thực thi

Đưa thư mục mà người khác có thể ghi được lên đầu PATH có thể khiến một tên như `git`, `python` hoặc `node` được giải quyết tới file khác. `PATHEXT` có thể ảnh hưởng phần mở rộng được thử.

Với một biến Machine hoặc User có khả năng thay môi trường của nhiều process:

1. Kiểm tra nguồn executable.
2. Kiểm tra thứ tự Path ở **Process thực**.
3. Tránh thêm thư mục tạm/CWD không tin cậy.
4. Pin version và sử dụng path cụ thể với thao tác nhạy cảm.
5. Không nhận tên command từ dữ liệu người dùng rồi ghép thành chuỗi shell `cmd /c` hoặc `Invoke-Expression`.

### 13.3. Quyền admin không phải lý do để ghi Machine

Ngay cả khi đang chạy PowerShell với quyền quản trị, nên sử dụng phạm vi **ít tác động nhất**. Nếu công cụ chỉ dành cho một người dùng, ghi Machine có thể gây xung đột PATH cho toàn máy. Nếu chỉ cần biến cho một công việc, Process hoặc cấu hình job tốt hơn User.

Nguyên tắc này là **least privilege cho cấu hình**, không chỉ quyền process.

## 14. Các điểm khác nhau giữa PowerShell và CMD dễ gây lỗi

| Câu hỏi | PowerShell | CMD |
| --- | --- | --- |
| Đọc biến Process | `$env:NAME` | `%NAME%` |
| Đặt biến Process | `$env:NAME = 'value'` | `set "NAME=value"` |
| Xóa Process | `Remove-Item Env:NAME` | `set "NAME="` |
| Liệt kê Process | `Get-ChildItem Env:` | `set` |
| Ghi User | `.NET SetEnvironmentVariable(..., 'User')` | `setx NAME VALUE` hoặc công cụ phù hợp |
| Ghi Machine | `.NET SetEnvironmentVariable(..., 'Machine')` | `setx NAME VALUE /M` hoặc công cụ quản trị |
| Giới hạn biến trong script | Scope biến và process; `Env:` vẫn là môi trường tiến trình. | `setlocal`/`endlocal` trong batch. |
| Biến nội bộ của shell | `$name`, `$script:name`, v.v. | `set` thao tác environment CMD; không có mô hình PowerShell variables. |
| Cách kiểm tra executable | `Get-Command`, `where.exe` nếu cần. | `where`, `%PATH%`, `%PATHEXT%`. |
| Nguồn trợ giúp | `Get-Help`, `about_Environment_Variables`. | `help set`, `set /?`, `setx /?`. |

Một lệnh có tên giống nhau có thể có ý nghĩa khác nhau: `set` trong PowerShell thường là alias `Set-Variable`, trong CMD là builtin chỉnh environment. `where` trong PowerShell thường là alias `Where-Object`, trong CMD là tiện ích tìm file. **Luôn xác định shell trước khi sao chép cú pháp.**

### 14.1. Cú pháp dấu `%` và `$env:` không thay thế trực tiếp cho nhau

Trong CMD:

```bat
echo %DEMO_SCOPE%
```

Trong PowerShell:

```powershell
"Demo: $env:DEMO_SCOPE"
```

Nếu viết `%DEMO_SCOPE%` trong PowerShell như chuỗi văn bản, nó không được mở rộng như trong CMD. Nếu viết `$env:DEMO_SCOPE` trong CMD, CMD không hiểu theo cách PowerShell.

Khi gọi `cmd /c` từ PowerShell, chú ý parser **của cả PowerShell và CMD**; cách quote và dấu đặc biệt như `&`, `|`, `^`, `%`, `!` có thể bị xử lý ở những lớp khác nhau. Không dùng nối chuỗi command với input chưa tin cậy.

### 14.2. CMD mở rộng biến sớm trong khối ngoặc

Ví dụ trong file `.cmd`:

```bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=0"

for /L %%I in (1,1,3) do (
    set /a COUNT+=1
    echo !COUNT!
)

endlocal
```

Dấu `!COUNT!` được mở rộng trì hoãn khi bật delayed expansion. `%COUNT%` trong khối ngoặc có thể bị mở rộng **ngay lúc parser đọc cả khối**, cho kết quả cũ.

Delayed expansion có thể làm biến đổi dữ liệu có dấu `!`; không dùng nó một cách máy móc cho pathname hoặc input bất kỳ.

## 15. Thực nghiệm an toàn: tách ba nguồn bằng phép đọc

Một bài thực hành **chỉ đọc, không ghi registry** trong PowerShell:

```powershell
$names = @('TEMP', 'Path', 'DEMO_SCOPE')

foreach ($name in $names) {
    Write-Output "Variable: $name"

    foreach ($target in @(
        [EnvironmentVariableTarget]::Process,
        [EnvironmentVariableTarget]::User,
        [EnvironmentVariableTarget]::Machine
    )) {
        $value = [Environment]::GetEnvironmentVariable(
            $name, $target
        )

        if ($null -eq $value) {
            Write-Output ('  {0}: <undefined>' -f $target)
        }
        else {
            Write-Output ('  {0}: {1}' -f $target, $value)
        }
    }
}
```

Những giá trị mà bạn quan sát có thể bao gồm:

- `TEMP` Process cụ thể do launcher cung cấp.
- `Path` Process dài hơn/khác so với User hoặc Machine.
- `DEMO_SCOPE` không tồn tại ở cả ba scope nếu chưa được định nghĩa.

**Không đăng toàn bộ output ra công khai** vì `Path`/`TEMP` có thể chứa tên tài khoản, đường dẫn cá nhân hoặc vị trí nội bộ. Khi chia sẻ cần ẩn thông tin nhạy cảm.

### 15.1. Khi kết quả khác kỳ vọng, hãy hỏi đúng câu hỏi

Ví dụ:

```text
Process APP_MODE = local
User APP_MODE    = dev
Machine APP_MODE = prod
```

Không phải “Windows có ba biến xung đột cần xóa hai biến”. Đây là ba lớp cấu hình. Cần hỏi **process nào đang chạy app**, **nó đã nhận value từ đâu**, và **mục tiêu là đổi bản hiện tại hay những process tương lai**.

Nếu muốn Process dùng `dev` tạm thời:

```powershell
# Minh hoa: chi Process, khong sua User registry.
$env:APP_MODE = 'dev'
```

Nếu muốn mọi process mới trong một job dùng `dev`, tốt hơn khai báo tại **launcher/job definition**. Nếu muốn bền vững cho tài khoản, cần yêu cầu và quy trình chỉnh User scope, không chỉ gán `$env:`.

## 16. Vì sao một process mới có thể không có User/Machine vừa sửa?

Nguyên nhân thường gặp:

1. **Launcher cũ:** Windows Terminal/IDE/Explorer hoặc agent chưa refresh environment.
2. **Child thừa hưởng snapshot cũ:** `cmd.exe` mới được tạo từ PowerShell cũ.
3. **Override Process:** script/profile đặt `$env:NAME` hoặc CMD `set NAME=...`.
4. **Scope khác tài khoản:** service chạy dưới tài khoản riêng; HKCU không giống user đang đăng nhập.
5. **Biến trùng tên:** User và Machine có giá trị khác nhau; cách tạo environment quyết định effective value.
6. **Path ghép đặc biệt:** không thể suy từ một registry `Path` đơn lẻ.
7. **Registry kiểu expandable:** giá trị có tham chiếu cần expansion tại thời điểm dựng môi trường.
8. **Runner/container tùy chỉnh environment:** cấu hình job có thể thay biến ngoài registry.
9. **PowerShell profile:** đặt lại biến Process lúc shell startup.
10. **Thiếu quyền/đọc sai registry view:** tool hoặc tài khoản thực không như bạn nghĩ.

Đừng sửa thêm User/Machine nhiều lần trước khi xác định **process nào đang có giá trị sai và nó được tạo từ đâu**. Việc ghi đi ghi lại có thể tạo ra lịch sử cấu hình khó rollback.

## 17. Biến của service, scheduled task, CI và container

### 17.1. Windows Service

Một Windows Service có thể được khởi động bởi Service Control Manager, chạy dưới LocalSystem, NetworkService hoặc một service account riêng. **User** scope của tài khoản đang đăng nhập không mặc định là User scope của service.

Service đang chạy có environment riêng. Nếu thay Machine scope, cần kiểm tra **cơ chế mà service nhận environment** và quy trình restart/refresh phù hợp. Không tự restart service quan trọng chỉ để đoán biến.

### 17.2. Task Scheduler

Scheduled Task có thể chạy khi người dùng chưa mở desktop session hoặc dưới tài khoản khác. Những biến nó nhận được phụ thuộc cấu hình task, tài khoản, launcher và môi trường thực thi.

Đừng giả định task có mọi biến từ PowerShell tương tác của bạn; nên cung cấp dữ liệu qua task definition, file config phù hợp hoặc wrapper được quản lý.

### 17.3. CI runner

CI runner và các agent chạy lâu có thể kế thừa môi trường từ lúc service/runner được khởi động. Nếu job cần một toolchain, khai báo biến ngay trong job hoặc runner config, không trông chờ một thao tác `setx` từ terminal người phát triển.

Job cũng có thể sử dụng **process isolation** hoặc container. Machine/User environment của host Windows không nhất thiết được đưa tự động vào container và thường **không nên** được truyền tất cả vì rủi ro lộ cấu hình/secret.

### 17.4. WSL và các shell Unix

Trong Bash của WSL:

```bash
export DEMO_SCOPE='bash-process'
```

là biến của môi trường **process Bash/Unix** và những child phù hợp, không phải một lệnh ghi trực tiếp vào `HKCU\Environment` hoặc `HKLM\...\Environment`.

WSL có cơ chế tương tác/interop với environment Windows theo cấu hình, nhưng không nên giả định `export` của Bash tương đương việc ghi Windows User/Machine. Tương tự, PowerShell 7+ chạy trên Linux/macOS có environment process, nhưng **User/Machine persistent scope theo registry Windows** không áp dụng y nguyên ngoài Windows.

## 18. Điều chỉnh cấu hình bền vững qua giao diện Windows

Trên nhiều bản Windows, người dùng có thể mở phần **Environment Variables** từ System Properties/Advanced system settings hoặc tìm trong Start/Search với cụm như *Edit environment variables*. Giao diện thường tách **User variables** và **System variables**.

Quy trình thay đổi an toàn:

1. **Xác định scope** thực sự cần và quyền được phép.
2. Ghi lại giá trị hiện tại tại **đúng scope**; với `Path`, sao lưu các mục và thứ tự riêng.
3. Xác nhận thư mục/executable mới là đáng tin và có thật.
4. Nếu là `Path`, dùng giao diện chỉnh **từng mục** khi có, tránh dán đè toàn chuỗi.
5. Chỉ thêm một thay đổi nhỏ, không sửa biến hệ thống không liên quan.
6. Lưu cấu hình, đọc lại User/Machine bằng API.
7. Tạo một **process mới từ launcher đã được cập nhật** theo chính sách, rồi đọc `$env:NAME`.
8. Kiểm tra chương trình chạy thực sự đúng executable/version.
9. Nếu không đạt, rollback về giá trị đã ghi lại.

**Không tự thay Machine Path hoặc xóa entry của phần mềm khác.** Đó là tài nguyên dùng chung, có thể ảnh hưởng service, developer tools và khả năng vận hành của hệ thống.

## 19. Một số lỗi phổ biến với `Path`

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `$env:Path=...` rồi kỳ vọng bền vững. | Chỉ thay Process đang chạy. | Dùng User/Machine theo yêu cầu hoặc job config. |
| Dùng `setx Path "%Path%;X"`. | Có thể ghi lại chuỗi ghép, nhân đôi/mất mục, truncate/expand sai. | Đọc và chỉnh **đúng scope**, backup trước. |
| Ghi `Path` vào Machine khi chỉ một user cần. | Tác động rộng và cần quyền cao. | Chọn User hoặc Process. |
| Chỉ xem User Path rồi cho rằng process không có Machine Path. | Bỏ qua cơ chế ghép đặc biệt. | So sánh cả ba scope. |
| Thêm đường dẫn không tin cậy ở đầu PATH. | Executable giả có thể được ưu tiên. | Kiểm soát quyền/sở hữu, chọn thứ tự thích hợp. |
| Đã sửa registry nhưng chỉ mở tab mới trong terminal host cũ. | Child vẫn kế thừa snapshot cũ. | Kiểm tra/refresh launcher, không chỉ tab. |
| Dùng `where` trong PowerShell và nhầm alias. | Chạy `Where-Object` thay `where.exe`. | `Get-Command`, `where.exe`. |
| Dùng path có dấu cách nhưng không quote khi gọi CLI. | Tham số bị tách hoặc parse sai. | Quote đúng theo shell và API. |
| Thêm cùng một thư mục nhiều lần. | Path phình to, khó tra thứ tự. | Kiểm tra trùng ở scope đang sửa. |
| Tự cập nhật Machine Path trong CI ephemeral. | Sai ownership, khó rollback. | Thiết lập môi trường job/container. |

## 20. Checklist chẩn đoán Process / User / Machine

1. **Chạy đúng Windows và shell nào?** CMD, Windows PowerShell 5.1, PowerShell 7+, WSL Bash?
2. **Process nào đang dùng biến?** Terminal, IDE, service, scheduled task, CI agent hay child?
3. **Giá trị trong Process là gì?** `$env:NAME` hoặc `set NAME`.
4. **User store chứa gì?** `[Environment]::GetEnvironmentVariable('NAME','User')`.
5. **Machine store chứa gì?** `[Environment]::GetEnvironmentVariable('NAME','Machine')`.
6. **Có biến trùng tên ở nhiều scope không?** User, Machine và Process có thể cùng khác nhau.
7. **Launcher mới đã refresh chưa?** Process con có thể kế thừa snapshot cũ.
8. **Tài khoản chạy ứng dụng có đúng không?** Service account và user hiện tại khác nhau.
9. **Có script/profile override Process không?** `$PROFILE`, CMD batch, CI variables, service config.
10. **Nếu là `Path`, đã xét cách ghép đặc biệt chưa?** Đừng đọc một scope đơn lẻ.
11. **Có kiểm tra lookup executable?** `Get-Command`, `where.exe`, quyền và version.
12. **Có phân biệt lệnh `set` PowerShell và CMD không?** Không sao chép máy móc.
13. **Có dùng `setx` gây truncate/expansion không?** Kiểm tra registry raw/value đúng scope.
14. **Biến có thể chứa secret không?** Không in environment toàn bộ vào log.
15. **Thay đổi đã có backup/rollback chưa?** Nhất là User/Machine Path.
16. **Có thể tránh biến persistent bằng cấu hình job/process không?** Chọn phạm vi hẹp nhất giải quyết mục tiêu.

## 21. Bài thực hành

### Bài A — Phân loại ba scope

Cho ba tình huống:

1. Chỉ muốn `DEMO_MODE=test` khi chạy một script.
2. Muốn một CLI cá nhân được nhận biết trong những lần đăng nhập tương lai.
3. Quản trị viên cần cấu hình toolchain chung cho nhiều user.

Hãy chọn Process, User hoặc Machine; giải thích thời gian sống, phạm vi ảnh hưởng, quyền chỉnh sửa và ai chịu trách nhiệm rollback.

### Bài B — Process snapshot và child inheritance

Trong PowerShell, đặt một biến thử Process, gọi CMD con để đọc nó, rồi khôi phục biến bằng mẫu `try/finally` ở phần 3.1. Tại sao child thấy giá trị ban đầu, và vì sao child không thể sửa ngược environment của PowerShell cha bằng lệnh `set` thông thường?

### Bài C — Đọc cả ba scope không ghi registry

Dùng:

```powershell
[Environment]::GetEnvironmentVariable('TEMP', 'Process')
[Environment]::GetEnvironmentVariable('TEMP', 'User')
[Environment]::GetEnvironmentVariable('TEMP', 'Machine')
```

Dự đoán vì sao kết quả có thể khác nhau hoặc một scope trả `$null`. Nếu Process có `TEMP`, có thể kết luận biến tồn tại ở User không? Vì sao?

### Bài D — CMD `set` khác `setx`

Giải thích:

```bat
set "LP_DEMO=one"
echo %LP_DEMO%
```

và cú pháp minh họa:

```bat
rem KHONG CHAY TREN MAY THAT CHI DE THU
setx LP_DEMO two
```

Lệnh nào đổi Process? Lệnh nào đổi User store? Khi chạy `echo %LP_DEMO%` ngay sau `setx`, vì sao có thể vẫn thấy `one`?

### Bài E — Biến cùng tên ở ba scope

Giả sử Machine `APP_MODE=prod`, User `APP_MODE=dev`, Process `APP_MODE=test`. Hãy nêu kết quả của ba lệnh `GetEnvironmentVariable` theo target; ứng dụng đang chạy trong Process thực sự nhận giá trị nào?

### Bài F — `Path` không phải biến thường

Machine Path chứa `C:\Windows\System32`, User Path chứa `C:\Users\Example\Tools`. Vì sao Process Path có thể chứa cả hai? Tại sao **không** nên lấy toàn bộ `$env:Path` rồi ghi nguyên chuỗi đó trở lại User Path?

### Bài G — `setx PATH` có rủi ro gì?

Một người định dùng:

```bat
rem MAU NGUY HIEM, KHONG CHAY
setx PATH "%PATH%;C:\Example\Bin"
```

Liệt kê ít nhất bốn rủi ro liên quan độ dài, chuỗi ghép từ nhiều scope, tham chiếu `%VAR%`, nhân đôi path và sự không cập nhật CMD hiện tại. Đề xuất quy trình chỉnh một mục Path an toàn hơn.

### Bài H — Terminal mới vẫn thấy biến cũ

Sau khi đổi User variable qua GUI, một tab PowerShell mới trong Windows Terminal vẫn thấy giá trị cũ. Giải thích theo môi trường của **terminal host**, mối quan hệ parent-child và thời điểm chụp snapshot. Nên kiểm tra giá trị User store bằng API nào trước khi quyết định restart launcher?

### Bài I — PowerShell `set` không phải CMD `set`

Trong PowerShell, dùng `Get-Command set` để xem alias/command đang được phân giải. Giải thích vì sao:

```powershell
set DEMO_SCOPE value
```

không thể được giả định tương đương:

```bat
set "DEMO_SCOPE=value"
```

trong CMD. Viết cách đặt Process environment đúng cho cả hai shell.

### Bài J — Service account và Machine

Một Windows Service chạy bằng tài khoản khác với người dùng đang đăng nhập. Người dùng đặt `MY_TOOL_HOME` ở User scope nhưng service không thấy. Vì sao điều này có thể hoàn toàn đúng? Nên cấu hình biến ở đâu khi cần phục vụ riêng service, và vì sao không nhất thiết phải sửa Machine scope?

### Bài K — CI runner đang dùng môi trường cũ

CI agent chạy như service từ trước. Một người đổi Machine Path rồi rerun job, nhưng job vẫn tìm tool cũ. Hãy lập quy trình chẩn đoán: Machine store, environment của service/runner, Process Path của job, executable resolution, restart/rollout do owner quản lý. Vì sao không nên tự restart runner trên máy đang phục vụ nhiều job?

### Bài L — Bảo vệ secret trong environment

Một script chẩn đoán đề xuất đăng toàn bộ kết quả `Get-ChildItem Env:` vào một issue. Hãy nêu rủi ro và thiết kế bản báo cáo an toàn hơn: chỉ chọn tên biến cần kiểm tra, che giá trị nhạy cảm, ghi trạng thái có/không hoặc độ dài khi phù hợp và không để lộ token.

### Bài M — Cấu hình trong WSL khác Windows User

Trong WSL Bash, một người chạy:

```bash
export DEMO_SCOPE='value'
```

Có thể kết luận Windows `HKCU\Environment` đã thay chưa? Vì sao không? So sánh môi trường Process Bash và nguồn cấu hình User/Machine của Windows.

### Bài N — Thiết kế thử nghiệm có rollback

Một nhóm muốn xác minh một executable mới chỉ chạy đúng khi được thêm vào Path. Hãy đề xuất bài thử **chỉ thay Process Path** trong một PowerShell con hoặc phiên thử nghiệm riêng, xác nhận executable bằng `Get-Command`, đọc phiên bản, rồi đóng phiên. Sau khi đủ dữ liệu, mô tả các bước review trước khi quyết định có thay User hoặc Machine Path bền vững.

**Kết quả cần đạt:** người học phân biệt được **Process (environment đang chạy)**, **User (cấu hình tài khoản lưu bền vững)** và **Machine (cấu hình cấp máy)**; hiểu inheritance/snapshot, cách đọc/ghi đúng scope trong PowerShell/CMD, giới hạn của `setx`, cách `Path` được kết hợp và vì sao chỉnh registry không cập nhật mọi process cũ; đồng thời áp dụng nguyên tắc phạm vi tối thiểu, quyền phù hợp, bảo vệ secret và rollback khi cấu hình môi trường Windows.
