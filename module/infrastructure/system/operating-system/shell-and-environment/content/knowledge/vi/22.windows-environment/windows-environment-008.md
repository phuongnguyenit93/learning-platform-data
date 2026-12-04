# Quyền thay đổi cấu hình người dùng và cấu hình máy

Bạn mở PowerShell và chạy:

```powershell
$env:DEMO_MODE = 'test'
```

Lệnh thành công mà **không cần Run as administrator**. Nhưng sau khi đóng terminal rồi mở lại, `DEMO_MODE` có thể không còn. Bạn thử thêm biến qua giao diện *Environment Variables* của Windows thì biến tồn tại qua các phiên mới. Khi muốn sửa phần **System variables**, máy yêu cầu quyền quản trị hoặc chính sách tổ chức không cho sửa. Ba hành vi đó không mâu thuẫn: chúng xảy ra ở **những phạm vi cấu hình khác nhau**.

Trong chương **Môi trường Windows** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích **ai được thay đổi cấu hình, thay đổi lưu ở đâu, tiến trình nào quan sát được thay đổi và khi nào cần nâng quyền**. Nội dung gắn với mục tiêu làm chủ shell, `PATH`, biến môi trường, quoting, đường dẫn, pipeline, mã thoát và viết script có thể kiểm tra; đồng thời phân biệt hành vi của PowerShell, CMD và Bash/Unix.

**Nguyên tắc an toàn:** chỉ dùng các ví dụ **quan sát** để tự kiểm tra máy thật. Các đoạn có `SetEnvironmentVariable`, sửa Registry, `setx`, thay `PATH`, cài phần mềm hoặc nâng quyền là **ví dụ có tác dụng phụ**, không phải lệnh bắt buộc thực hiện. Nếu có nhu cầu áp dụng, chọn tài khoản/máy thử được phép, backup chính xác giá trị cũ, kiểm thử rồi mới đưa vào sản xuất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt phạm vi **Process**, **User** và **Machine** của biến môi trường trên Windows.
- Giải thích sự khác nhau giữa biến `$env:NAME`, biến lưu ở **HKCU**, cấu hình lưu ở **HKLM** và các thiết lập của ứng dụng.
- Biết khi nào một **tài khoản tiêu chuẩn** có thể tự thay đổi cấu hình cá nhân, khi nào cần quyền Administrator đã được nâng qua **UAC**, và khi nào tổ chức có thể áp chính sách khác.
- Dùng PowerShell để **đọc** ba phạm vi cấu hình mà không sửa dữ liệu, đồng thời hiểu `Get-ChildItem Env:`, `GetEnvironmentVariable(...)` và Registry không phải lúc nào cũng biểu diễn cùng một ảnh chụp.
- Hiểu cơ chế **kế thừa environment block** khi khởi tạo tiến trình; vì sao thay đổi User/Machine không tự cập nhật mọi terminal, IDE, service và job đang chạy.
- Thiết kế việc cập nhật `PATH` có kiểm soát, không làm mất phần tử cũ hoặc vô tình cấp ưu tiên cho executable không đáng tin.
- Phân biệt `set` với `setx` trong CMD, các thao tác session/persistent trong PowerShell, và tùy chọn cấu hình qua GUI.
- Hiểu vai trò của **ACL, Registry, Group Policy, MDM, service identity, UAC** và nguyên tắc đặc quyền tối thiểu.
- Tự xây quy trình **xác định scope → kiểm tra quyền → snapshot → thay đổi → xác minh → rollback** cho một yêu cầu cấu hình.

## 2. Ba phạm vi dễ nhầm nhất: Process, User, Machine

Các biến môi trường Windows có thể được nhìn theo ba scope:

| Scope | Đối tượng | Sống bao lâu? | Quyền thay đổi điển hình |
| --- | --- | --- | --- |
| **Process** | Environment block của tiến trình đang chạy | Trong vòng đời tiến trình; tiến trình con có thể kế thừa | Tiến trình thường thay được **environment của chính mình** |
| **User** | Cấu hình môi trường bền vững liên quan tới tài khoản | Có thể được dùng khi xây dựng môi trường cho những tiến trình/phiên về sau | Tài khoản thường có quyền ghi vùng cấu hình của chính mình, tùy ACL/policy |
| **Machine** | Cấu hình môi trường bền vững toàn máy | Được dùng làm nguồn cấu hình cho nhiều tài khoản/tiến trình | Thường cần quyền quản trị **đã được nâng** hoặc quyền ACL được ủy quyền |

**Phân biệt quan trọng:** “User” không có nghĩa mọi tiến trình của tài khoản sẽ lập tức nhìn thấy giá trị mới, còn “Machine” không có nghĩa mọi ứng dụng đang chạy sẽ được cập nhật cùng lúc.

```text
  Nguồn cấu hình bền vững
  +----------------------------+     +----------------------------+
  | Machine (HKLM)             |     | User (HKCU của tài khoản)  |
  | PATH, APP_SETTING, ...     |     | PATH, APP_SETTING, ...     |
  +----------------------------+     +----------------------------+
                \                             /
                 \  khi hệ thống/launcher dựng
                  \ environment cho tiến trình
                   v
            +-------------------------+
            | Process A               |
            | environment snapshot    |
            +-------------------------+
                        |
                        | tạo tiến trình con
                        v
            +-------------------------+
            | Process B               |
            | có thể kế thừa bản A    |
            +-------------------------+
```

Trên Windows, **process environment** là một bộ key-value strings riêng của tiến trình. Dữ liệu User/Machine là **nguồn để thiết lập môi trường** trong các tình huống khởi tạo phù hợp; không có một phép “liên kết sống” buộc các process liên tục đồng bộ với Registry.

### 2.1. Đọc Process từ PowerShell

```powershell
$env:PATH
$env:TEMP

# Xem các biến môi trường đang nằm trong tiến trình.
Get-ChildItem Env:
```

Đây là thao tác **đọc** môi trường của PowerShell hiện tại. Không kết luận một biến có trong `$env:` là được định nghĩa ở scope User: giá trị có thể đến từ Machine, tài khoản, launcher, script/profile, hoặc do chính tiến trình vừa đặt.

### 2.2. Đọc một biến theo ba scope qua .NET

```powershell
$name = 'PATH'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
```

Trên **Windows**, những overload của .NET này cho phép xem environment theo target scope. `Process` là giá trị hiện có của tiến trình, còn `User`/`Machine` phản ánh dữ liệu bền vững theo các cơ chế Windows/.NET. Ba giá trị **có thể khác nhau**, nhất là với `PATH`.

**Không in toàn bộ biến môi trường vào ticket công khai**: chúng có thể chứa đường dẫn riêng, token, endpoint nội bộ hoặc thông tin nhạy cảm. Dùng biến và cột cụ thể phù hợp với nhu cầu chẩn đoán.

### 2.3. Một tên biến có thể tồn tại ở nhiều scope

Ví dụ:

```text
Machine: DEMO_LEVEL = standard
User:    DEMO_LEVEL = personal
Process: DEMO_LEVEL = session-override
```

Đây là tình huống **minh họa**, không yêu cầu tạo ba biến thật. Một tiến trình chỉ nhìn thấy **giá trị cuối của mình** khi đọc `%DEMO_LEVEL%` hoặc `$env:DEMO_LEVEL`, chứ không tự kèm metadata nguồn User/Machine.

Giá trị tiến trình có thể được trình khởi chạy tự thiết lập, nên **không phải lúc nào cũng suy được** “giá trị Process chắc chắn là giá trị User ghi đè Machine”. Thứ tự hợp nhất và các trường hợp ngoại lệ phụ thuộc cơ chế tạo environment block, chính sách và launcher.

## 3. Hai vùng Registry phổ biến trên Windows: HKCU và HKLM

Các biến môi trường bền vững thường liên quan tới những vùng Registry:

| Cấu hình | Registry path thường gặp | Quyền |
| --- | --- | --- |
| **User environment** | `HKEY_CURRENT_USER\Environment` | Quyền của tài khoản hiện tại, chịu ACL/chính sách |
| **Machine environment** | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | Thường hạn chế ghi với tài khoản tiêu chuẩn |

PowerShell Registry provider sử dụng dạng:

```powershell
# Chỉ đọc tên các giá trị, KHÔNG chỉnh Registry.
Get-Item -LiteralPath 'HKCU:\Environment' -ErrorAction SilentlyContinue

Get-Item -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment' `
    -ErrorAction SilentlyContinue
```

**HKCU là viết tắt của HKEY_CURRENT_USER**, đại diện hive của **tài khoản dưới ngữ cảnh hiện tại**. Khi chạy phiên khác dưới tài khoản Administrator riêng, HKCU có thể là của **tài khoản khác**, không còn là profile của người dùng ban đầu.

### 3.1. Cẩn thận khi đọc Registry từ script

`Get-Item` xác minh key tồn tại; để đọc từng giá trị cần đọc property của key tương ứng. Ví dụ:

```powershell
$key = 'HKCU:\Environment'

if (Test-Path -LiteralPath $key) {
    Get-ItemProperty -LiteralPath $key |
        Select-Object -Property * -ExcludeProperty PSPath, PSParentPath,
            PSChildName, PSDrive, PSProvider
}
```

Đầu ra của thao tác này có thể chứa **nhiều giá trị** của người dùng, không phù hợp để dán nguyên văn lên công cụ chia sẻ. Nếu chỉ điều tra một biến, hãy dùng `GetEnvironmentVariable(NAME, 'User')` hoặc đọc đúng property với quyền phù hợp.

### 3.2. Đừng sửa Registry theo trí nhớ đường dẫn

Registry là một cấu trúc dữ liệu hệ thống; sai loại giá trị (`REG_SZ` so với `REG_EXPAND_SZ`), sai key, quyền truy cập hoặc thứ tự phần tử có thể gây tác động rộng. Các biến có chuỗi tham chiếu như `%SystemRoot%` còn có ngữ nghĩa mở rộng ở thời điểm dựng environment.

Ưu tiên **API có chủ đích** của Windows hoặc .NET để quản lý biến môi trường theo scope; không trực tiếp dùng `reg add`/`Set-ItemProperty` vào key hệ thống nếu không có runbook và kiểm thử. Một thao tác “chỉ thêm PATH” cũng có thể làm mất các đường dẫn hệ thống nếu ghi đè sai.

## 4. Quyền thay đổi: user thường, Administrator và UAC

Trên Windows, việc một tài khoản **thuộc nhóm Administrators** không có nghĩa mọi tiến trình nó mở đều chạy bằng full administrative token. **User Account Control (UAC)** có thể cho những chương trình thông thường chạy bằng token **chưa elevated** và yêu cầu xác nhận hoặc thông tin đăng nhập khi cần nâng quyền.

```text
  User mở terminal bình thường
               |
               v
      Standard/filtered token
               |
        +------+------+
        |             |
   Chỉnh HKCU       Chỉnh HKLM có
   được phép?       ACL hạn chế?
        |             |
       Có         Thường KHÔNG
                       |
                Phải theo quy trình
                elevation/ủy quyền
```

**Không nhầm “có quyền sửa cấu hình User” với “có quyền sửa cấu hình Machine”**. Một user tiêu chuẩn thường được cập nhật một số khóa trong profile của chính mình, nhưng không mặc định được ghi toàn bộ HKLM hoặc cấu hình ảnh hưởng tất cả tài khoản.

### 4.1. “Run as administrator” là hành động có phạm vi lớn

Nếu được mở elevated, terminal có thể sửa nhiều cấu hình hệ thống hơn. Tuy nhiên:

- Vẫn phải tuân thủ ACL, quyền được cấp, policies và quy trình thay đổi.
- Nếu đăng nhập bằng **một tài khoản quản trị khác**, `$HOME`, `$env:USERPROFILE` và **HKCU** có thể thuộc tài khoản đó.
- Lệnh `setx ... /M` hoặc chỉnh HKLM có thể ảnh hưởng các phiên mới của nhiều tài khoản.
- Chạy mọi lệnh thường ngày bằng quyền cao làm tăng rủi ro ghi đè file, chạy nhầm executable và lộ secrets.

**Nguyên tắc đặc quyền tối thiểu:** chỉnh scope **nhỏ nhất đáp ứng mục tiêu**. Nếu công cụ chỉ cần dùng trong phiên đang chạy, thường không cần persistent User/Machine. Nếu chỉ dành cho một user, không tự chọn Machine.

### 4.2. ACL mới quyết định quyền cụ thể

Khác với cách hiểu “HKCU luôn sửa được, HKLM luôn cần Admin”, hệ thống quyền Windows dựa trên **security descriptors/ACL**, token của tiến trình và policy. Quản trị viên có thể ủy quyền ghi một số key cụ thể, còn domain policy có thể khóa một cấu hình User.

Khi được phép kiểm tra quyền một Registry key, bạn có thể dùng **Registry Editor** để xem mục **Permissions** của đúng key, hoặc công cụ quản trị/kiểm tra security descriptor được tổ chức hỗ trợ. Khả năng đọc security descriptor qua PowerShell provider có thể phụ thuộc phiên bản, host, quyền và môi trường. Đừng xem việc `Get-Item` đọc được Registry key là bằng chứng rằng một lệnh đọc ACL sẽ thành công hay tài khoản có quyền sửa key.

Không dùng `Set-Acl`, `takeown` hoặc thay owner để “vượt” hạn chế nếu không có nhiệm vụ và thẩm quyền rõ. **Quyền đọc key/ACL không đồng nghĩa quyền ghi key**; cần xét quyền cụ thể và phạm vi thay đổi.

## 5. Cấu hình User và Machine không chỉ có biến môi trường

Windows có nhiều loại cấu hình ở scope user/machine:

| Loại cấu hình | Ví dụ User | Ví dụ Machine | Ràng buộc |
| --- | --- | --- | --- |
| Biến môi trường | `HKCU\Environment` | `HKLM\...\Environment` | Gồm giá trị được dùng khi tạo process |
| Tùy chọn ứng dụng | `HKCU\Software\Vendor\App` | `HKLM\Software\Vendor\App` | Chính ứng dụng định nghĩa ưu tiên/ý nghĩa |
| File config | Dữ liệu trong vùng người dùng, ví dụ `%APPDATA%` | Vùng dùng chung, ví dụ `%ProgramData%` | Phụ thuộc ACL và cách ứng dụng nạp |
| Cài phần mềm | Có ứng dụng hỗ trợ per-user install | Installer cho mọi user | Quyền ghi location/registry và chính sách |
| PowerShell profile | File profile dưới CurrentUser | Profile AllUsers dưới installation path | Runtime/host-specific |
| Chính sách tổ chức | Một số user policies | Computer policies | Có thể do GPO/MDM áp đặt và ghi lại |

**Mọi phần mềm không buộc dùng cùng cơ chế ưu tiên cấu hình.** Một ứng dụng có thể lấy giá trị từ command-line arguments trước, rồi environment, rồi file config, rồi Registry; ứng dụng khác theo thứ tự khác. Không áp quy tắc merge environment của Windows cho mọi loại settings.

### 5.1. User setting vẫn có thể ảnh hưởng người khác qua side effects

Một user có thể tự thay PATH, editor config hay profile. Nhưng một chương trình họ chạy có thể thao tác thư mục chia sẻ, gọi network hoặc ghi dữ liệu nhóm. Vì vậy **scope cấu hình** và **phạm vi tác dụng phụ của chương trình sử dụng cấu hình** không phải một.

Ví dụ, user cấu hình sai endpoint trong ứng dụng có thể gửi dữ liệu đến máy khác; dù chỉ sửa HKCU, tác động nghiệp vụ có thể vượt máy cá nhân. Hãy review cả **lệnh sử dụng cấu hình**, không chỉ quyền ghi key.

## 6. Tại sao thay đổi bền vững không xuất hiện ngay ở mọi terminal?

Khi Windows tạo một tiến trình, tiến trình đó có một **environment block**. Theo cách khởi chạy, nó có thể được xây dựng từ Machine/User settings, environment của tiến trình cha hoặc một block được launcher truyền tường minh.

```text
  09:00: Explorer/Terminal chạy với PATH cũ
          |
          +-- PowerShell A: PATH snapshot A
          |
          +-- IDE: PATH snapshot IDE

  09:05: Đổi User PATH trong cấu hình bền vững
          |
          +-- PowerShell A vẫn có PATH snapshot A
          +-- IDE vẫn có PATH snapshot IDE
          +-- Tiến trình mới từ cha cũ có thể vẫn thừa kế PATH cũ

  09:10: Launcher cập nhật environment hoặc khởi động phiên
         với block mới
          |
          +-- PowerShell B có thể thấy PATH mới
```

**Thay đổi Registry không có nghĩa tự sửa memory của những tiến trình đã chạy.** Một ứng dụng nghe thông báo thay đổi môi trường có thể tự cập nhật giá trị; ứng dụng khác không. Khi môi trường tiến trình cha cũ, mở một tab terminal mới trong **cùng IDE/terminal process** có thể vẫn kế thừa `PATH` cũ.

### 6.1. `WM_SETTINGCHANGE` và việc khởi tạo phiên mới

Trên Windows, một số giao diện/công cụ cập nhật cấu hình môi trường có thể phát thông báo `WM_SETTINGCHANGE` với thông tin liên quan tới environment để ứng dụng **có cơ hội** làm mới môi trường.

Tuy nhiên:

- Không phải mọi tiến trình đều lắng nghe hoặc phản ứng.
- Windows service, scheduled task, IDE và terminal host có lifecycle khác nhau.
- Không nên suy **một thông báo** sẽ sửa environment block của mọi tiến trình.
- Dù Registry đã có giá trị mới, một process tạo con từ block cũ có thể truyền nguyên giá trị cũ.

**Quy trình kiểm tra:** so sánh giá trị **User/Machine persistent** bằng API với **Process** của phiên đang chạy, sau đó thử mở phiên mới theo launcher thực sự sẽ sử dụng. Khi cần, khởi động lại **đúng ứng dụng/launcher** theo chính sách, không vội reboot cả máy hoặc giết tiến trình tùy tiện.

### 6.2. Hai cửa sổ PowerShell vẫn có thể khác nhau

```powershell
# Ghi nhận giá trị trong PROCESS hiện tại:
$env:DEMO_MODE

# Ghi nhận cấu hình USER bền vững:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
```

Nếu hai giá trị khác nhau, điều đó **không tự chứng minh lỗi**: chúng đọc hai phạm vi khác nhau. Những chương trình con khởi chạy từ PowerShell hiện tại thường thừa kế **Process** environment, trừ khi launcher chủ động cung cấp environment block khác.

### 6.3. Service account, Task Scheduler và Run as

Một dịch vụ chạy với tài khoản `LocalSystem`, `NetworkService`, managed service account hoặc tài khoản riêng **không nhất thiết dùng HKCU của user đang mở terminal**. Scheduled task cũng có thể chạy trong một security context khác hoặc cách dựng environment riêng.

Vì vậy, việc sửa biến User trong tài khoản cá nhân **không phải cách cấu hình chắc chắn** cho service/job. Hãy xác định tài khoản thực thi và dùng **cơ chế cấu hình chính thức của service hoặc job**. Thay Machine PATH chỉ để sửa một service đơn lẻ thường là phạm vi quá rộng.

## 7. Phân biệt thay đổi Process và User bằng PowerShell

### 7.1. Biến tạm thời cho phiên hiện tại

Trong PowerShell:

```powershell
# Ví dụ có tác dụng phụ CHỈ trong process hiện tại:
$env:DEMO_MODE = 'test'

# Quan sát bản đang chạy:
$env:DEMO_MODE
```

Đây là cú pháp của **PowerShell**, không yêu cầu Registry User/Machine thay đổi. Giá trị này có thể được tiến trình con kế thừa. Khi PowerShell kết thúc, thay đổi Process đó **không tự biến thành cấu hình vĩnh viễn**.

Nếu mục đích chỉ là một lệnh, nên giới hạn thời gian tác dụng thay vì phụ thuộc vào việc người dùng nhớ xóa biến sau đó:

```powershell
$old = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')

try {
    $env:DEMO_MODE = 'temporary'
    # Gọi công việc thử nghiệm đã kiểm tra ở đây.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_MODE', $old, 'Process'
    )
}
```

Mẫu này lưu giá trị cũ, thiết lập tạm và phục hồi qua `finally` **khi runtime còn cơ hội thực thi cleanup**. Nó không bảo đảm hoạt động nếu tiến trình bị terminate cưỡng bức, nhưng thay đổi chỉ nằm ở process nên biến mất cùng process đó.

### 7.2. Ghi User: một thay đổi bền vững

API .NET của PowerShell trên **Windows** có thể ghi một giá trị vào phạm vi `User`:

```powershell
# CHỈ MINH HỌA: lệnh này thay đổi cấu hình USER persistent.
[Environment]::SetEnvironmentVariable(
    'DEMO_MODE', 'user-default', 'User'
)
```

Nó **không chỉ thiết lập biến session**. Hãy chỉ áp dụng khi mục đích rõ ràng và không có policy ngăn cấm.

Đọc lại giá trị persistent:

```powershell
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
```

Giá trị `$env:DEMO_MODE` trong chính phiên cũ **có thể vẫn khác** cho tới khi bạn tự cập nhật process hoặc mở một phiên với environment được dựng lại. Đừng lấy mỗi `$env:DEMO_MODE` làm kiểm chứng duy nhất cho thay đổi User.

### 7.3. Xóa một biến User đã tạo

Khi thật sự cần rollback một biến **đã được phép chỉnh**:

```powershell
# CẢNH BÁO: thay đổi dữ liệu bền vững. Không chạy trên key thật
# nếu chưa snapshot và xác nhận phạm vi.
[Environment]::SetEnvironmentVariable(
    'DEMO_MODE', $null, 'User'
)
```

Trên Windows, đặt giá trị null thông qua API `SetEnvironmentVariable` cho User/Machine thường dùng để **xóa giá trị persistent**. Điều này **khác** với việc đặt một chuỗi rỗng có chủ đích ở API khác; khi ứng dụng phân biệt rỗng và không tồn tại, cần đọc hợp đồng của nó.

Không xóa `PATH`, `TEMP`, `USERPROFILE`, `SystemRoot` hoặc biến hệ thống chỉ để thử. `DEMO_MODE` ở trên là **tên giả định**; trước khi tạo/xóa trên máy thật phải kiểm tra tên chưa được công cụ khác dùng.

### 7.4. Bài học quyền: không cần Administrator cho mọi biến

Thay đổi **Process** thường chỉ cần quyền sửa môi trường của tiến trình **đang chạy**. Với **User**, tài khoản có thể được cấp quyền ghi vào vùng HKCU của mình. Điều đó không có nghĩa user được ghi bất kỳ key HKLM, sửa profile của user khác hoặc vượt GPO/MDM.

Khi một script yêu cầu Administrator chỉ để thêm biến cho phiên hiện tại, hãy xem lại **scope** trước khi chấp nhận yêu cầu nâng quyền.

## 8. Ghi Machine: tác động rộng và quyền cần thiết

Ví dụ API đích Machine:

```powershell
# KHÔNG chạy trừ khi đã được quản trị viên ủy quyền, xác minh
# chính xác biến và có phương án phục hồi.
[Environment]::SetEnvironmentVariable(
    'CONTOSO_TOOL_HOME',
    'C:\Program Files\Contoso\Tools',
    'Machine'
)
```

Tên `CONTOSO_TOOL_HOME` và đường dẫn trên là **ví dụ giả định**, không ngụ ý phần mềm này đang tồn tại hoặc nên được cài.

Khác User scope:

- Machine settings thường ghi vào Registry thuộc **HKLM**.
- Người gọi thường cần **elevated administrator token** hoặc một ACE cho phép ghi.
- Có thể ảnh hưởng môi trường của nhiều user/launcher khi chúng được dựng lại.
- Một thay đổi lỗi có thể làm hỏng công cụ ở nhiều phiên và nhiều tài khoản.
- Group Policy/MDM hoặc quản lý cấu hình doanh nghiệp có thể áp lại giá trị sau đó.

**Không nên tự động mở PowerShell elevated rồi ghi Machine PATH** trong script cài đặt cá nhân khi không có lý do rõ. Hãy cân nhắc per-user install, path tường minh hoặc dùng bootstrap độc lập.

### 8.1. `GetEnvironmentVariable('X','Machine')` chỉ đọc

```powershell
[Environment]::GetEnvironmentVariable('CONTOSO_TOOL_HOME', 'Machine')
```

Lệnh đọc này **không yêu cầu** tạo/sửa registry value. Nếu trả `$null`, có thể là chưa tồn tại hoặc điều kiện truy cập/runtime khác, nên không tự suy rằng máy đang hỏng.

### 8.2. Nâng quyền không tự cấp phép về mặt nghiệp vụ

Tài khoản thuộc nhóm Administrators, nút **Run as administrator** hay một phiên PowerShell chạy elevated **không thay thế quy trình ủy quyền**. Trong hệ thống công ty, sửa Machine `PATH`, service config hay policy có thể cần change ticket, review và cách rollback. Quyền kỹ thuật trả lời “lệnh có thể ghi được không”, không trả lời “bạn có nên ghi không”.

### 8.3. Group Policy và MDM có thể quản lý kết quả

Một cấu hình được tổ chức quản lý có thể:

- Đặt hoặc hạn chế thay đổi một key/setting.
- Áp lại giá trị định kỳ khi thiết bị đồng bộ policy.
- Chạy script management trong bối cảnh SYSTEM/managed service account.
- Giới hạn quyền đọc/ghi cấu hình bằng ACL.

Khi một thay đổi bị “tự quay về giá trị cũ”, không nên viết loop liên tục để chống lại policy; hãy xác định **nguồn quản lý cấu hình** và làm việc qua kênh quản trị đúng.

## 9. CMD: `set` khác `setx`

Trong Command Prompt:

```bat
REM Đặt biến cho cmd.exe hiện tại và những tiến trình con thích hợp:
set DEMO_MODE=test

REM Xem giá trị trong phiên CMD hiện tại:
echo %DEMO_MODE%
```

`set` là builtin của CMD; nó thay **environment của process CMD hiện tại**, không tự tạo cấu hình User/Machine bền vững.

Ngược lại, trên Windows có tiện ích **`setx`** để đặt biến bền vững:

```bat
REM CHỈ MINH HỌA: ghi User persistent; KHÔNG thực hiện
REM nếu không có nhu cầu, snapshot và quyền hợp lệ.
setx DEMO_MODE user-default
```

Với tùy chọn `/M`, `setx` yêu cầu ghi **Machine scope** và thường cần quyền nâng:

```bat
REM CHỈ MINH HỌA: thay cấu hình nhiều người dùng.
setx DEMO_MODE machine-default /M
```

### 9.1. Tại sao `setx` không làm đổi ngay `%NAME%`?

`setx` ghi giá trị vào nguồn cấu hình bền vững. Một phiên CMD đã mở thường giữ environment block riêng; sau `setx`, gọi:

```bat
echo %DEMO_MODE%
```

trong **cùng** phiên không bảo đảm thấy giá trị mới. Muốn kiểm chứng, cần đọc persistent store phù hợp hoặc dùng một phiên mới được khởi tạo với môi trường cập nhật.

### 9.2. Tránh `setx PATH ...` như mẹo cấu hình nhanh

`setx` có những khác biệt về giới hạn độ dài, mở rộng tham chiếu biến và cách ghi so với thao tác trực tiếp trên một chuỗi PATH lớn. Các bản Windows/công cụ khác nhau có thể tạo kết quả không như mong đợi nếu dùng một chuỗi PATH đã hợp nhất rồi ghi lại.

**Không khuyến nghị:**

```bat
REM PHẢN DIỆN: có thể ghi lại và làm hỏng PATH persistent.
setx PATH "%PATH%;C:\some-tool\bin"
```

`%PATH%` ở đây là **PATH hiện tại của process**, có thể đã chứa cả Machine + User entries, cộng các thay đổi tạm; ghi toàn bộ trở lại User PATH có nguy cơ **lặp, mở rộng sai, mất dữ liệu hoặc vượt giới hạn**. Với PATH quan trọng, luôn đọc từng scope, snapshot, tính toán cập nhật riêng phạm vi định sửa và kiểm tra kết quả.

### 9.3. Cú pháp CMD và PowerShell khác nhau

| Mục đích | PowerShell | CMD |
| --- | --- | --- |
| Đọc process var | `$env:DEMO_MODE` | `echo %DEMO_MODE%` |
| Gán process var | `$env:DEMO_MODE = 'x'` | `set DEMO_MODE=x` |
| Đọc User persistent | `[Environment]::GetEnvironmentVariable('DEMO_MODE','User')` | Dùng công cụ/GUI phù hợp |
| Ghi User persistent | `[Environment]::SetEnvironmentVariable('DEMO_MODE','x','User')` | `setx DEMO_MODE x` |
| Ghi Machine persistent | Target `'Machine'`, cần quyền | `setx DEMO_MODE x /M`, thường cần quyền |

Không gõ lệnh PowerShell `[Environment]::...` vào CMD rồi mong nó được phân tích như một cmdlet; cũng đừng gõ `set NAME=x` trong PowerShell và kỳ vọng được hiểu là cú pháp CMD.

## 10. Giao diện Windows: User variables và System variables

Windows cung cấp giao diện cấu hình biến môi trường, thường được mở từ **System Properties** → **Advanced** → **Environment Variables**, hoặc qua mục tìm kiếm môi trường tương ứng trong Settings/Start. Cách truy cập có thể thay đổi theo phiên bản Windows và policy của tổ chức.

Giao diện thường tách thành hai nhóm:

```text
Environment Variables

  User variables for <account>
  ┌──────────────────────────────────────────────┐
  │ NAME                  VALUE                  │
  │ MY_TOOL_HOME          ...                    │
  │ Path                  ...                    │
  └──────────────────────────────────────────────┘

  System variables
  ┌──────────────────────────────────────────────┐
  │ NAME                  VALUE                  │
  │ Path                  ...                    │
  │ SystemRoot            ...                    │
  └──────────────────────────────────────────────┘
```

Sơ đồ chỉ minh họa cấu trúc, không phải ảnh chụp giao diện hay lời khẳng định mọi máy có đúng các dòng này. **Không thay hoặc xóa `SystemRoot`, `ComSpec`, `TEMP`, `TMP`, `PATH`** khi chỉ đang thực hành.

### 10.1. Quyền trong giao diện

- Mục **User variables** thường cho phép người dùng sửa biến của **chính tài khoản hiện tại**, nếu không bị policy hạn chế.
- Mục **System variables** thường đòi quyền quản trị phù hợp. GUI có thể yêu cầu UAC hoặc chỉ cho xem khi thiếu quyền.
- Máy do doanh nghiệp quản lý có thể khóa một số tùy chọn hoặc đồng bộ lại giá trị qua chính sách.
- Một ứng dụng vẫn có thể chọn **cấu hình riêng trong Registry/file**, không nhất thiết đọc biến được đặt qua GUI.

### 10.2. Kiểm tra đúng scope trước khi bấm Save

Trước khi thêm thư mục công cụ:

1. Xác định chỉ **tài khoản hiện tại** hay **mọi tài khoản phù hợp** cần công cụ.
2. Tìm xem biến `Path` đã có ở **User** chưa; đừng xóa bừa các entries hiện hữu.
3. Chọn chính xác **User** hoặc **System** theo nhu cầu và quyền được cấp.
4. Với GUI liệt kê PATH thành nhiều dòng, xác minh không vô tình xóa/sắp xếp sai entries cũ.
5. Lưu lại **giá trị trước khi sửa** bằng phương pháp được tổ chức phê duyệt.
6. Lưu một thay đổi nhỏ, mở phiên mới phù hợp và kiểm tra executable thực tế được tìm thấy.

**Một nút “Edit” trong giao diện không tự chứng minh bạn đã chọn đúng scope.** Đọc tiêu đề vùng User/System trước khi lưu.

### 10.3. Tại sao đôi khi phải đóng/mở lại ứng dụng?

Thay đổi User/System variables được dùng cho **những environment blocks được tạo hoặc làm mới**. Một terminal/IDE mở từ trước có thể vẫn truyền `PATH` cũ xuống các tab mới. Đóng/mở lại **đúng launcher** thường hữu ích khi chẩn đoán; không nên reboot hoặc log off toàn bộ máy theo phản xạ nếu chưa biết chương trình nào giữ block cũ.

## 11. PATH: phạm vi, thứ tự và những rủi ro đặc biệt

`PATH` là danh sách thư mục mà một số cơ chế phân giải tên executable sử dụng. Trên Windows, danh sách thường dùng dấu phân cách **`;`**. Thứ tự các phần tử có thể ảnh hưởng executable nào được tìm thấy.

```text
Machine Path
   C:\Windows\System32
   C:\Program Files\Vendor\bin

User Path
   C:\Users\<account>\bin

Process Path
   Các giá trị được launcher dựng/kế thừa,
   có thể gồm Machine + User + thay đổi tạm
```

Các dòng là **ví dụ**; không dựa vào chúng để sửa PATH của máy mình. Theo một số cơ chế tạo user environment trên Windows, **Machine PATH và User PATH được kết hợp đặc biệt**; nhưng environment của process không bắt buộc phản ánh đầy đủ hai nguồn khi launcher đã tự truyền một block khác.

### 11.1. Đọc từng PATH scope mà không ghi

```powershell
foreach ($scope in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable('Path', $scope)

    [pscustomobject]@{
        Scope      = $scope
        IsDefined  = ($null -ne $value)
        CharCount  = if ($null -ne $value) { $value.Length } else { 0 }
    }
}
```

Lệnh **chỉ xuất thống kê**; tránh in toàn bộ PATH khi không cần, vì PATH có thể lộ tên tài khoản/đường dẫn nội bộ. Nếu cần xem entries:

```powershell
$separator = [IO.Path]::PathSeparator
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')

if (-not [string]::IsNullOrEmpty($userPath)) {
    $userPath -split [regex]::Escape([string]$separator)
}
```

Trên Windows, `[IO.Path]::PathSeparator` thường là `;`. Trên Unix-like OS thường là `:`, nhưng các API Target User/Machine của .NET **không có cùng semantics persistent như Windows**.

### 11.2. Thêm PATH cho một tiến trình, không sửa máy

Trong **phiên PowerShell thử nghiệm**:

```powershell
$oldPath = $env:PATH
$candidate = 'C:\DemoTools\bin'   # Chỉ là ví dụ; không cần tồn tại.

try {
    $env:PATH = $candidate + [IO.Path]::PathSeparator + $oldPath

    # Ở đây chỉ đánh giá tên lệnh/dữ liệu của phiên thử.
    # Không chạy executable không rõ nguồn chỉ vì nó được tìm thấy.
}
finally {
    $env:PATH = $oldPath
}
```

Đoạn này tạm sửa **PATH của tiến trình PowerShell**, rồi phục hồi nếu luồng thực thi còn chạy được `finally`. Nó **không ghi User/Machine PATH**. Trong script có nhiều bước, nên xử lý cả trường hợp `$oldPath` rỗng và tránh prepend một thư mục không đáng tin.

### 11.3. Thêm PATH User cần tách nguồn, không lấy Process PATH

Một ý tưởng sai:

```powershell
# PHẢN DIỆN: không lấy Process PATH rồi ghi đè User PATH.
[Environment]::SetEnvironmentVariable(
    'Path',
    $env:PATH + ';C:\DemoTools\bin',
    'User'
)
```

Vì `$env:PATH` **có thể chứa Machine entries và các biến đổi tạm**, câu lệnh này có thể nhân đôi phần tử, thay đổi thứ tự, làm mất chuỗi tham chiếu nguyên gốc hoặc đưa đường dẫn sai vào User scope.

Thay vì vậy, quy trình cần:

1. Đọc **User PATH persistent** riêng.
2. Snapshot **giá trị và loại dữ liệu Registry khi cần** theo quy trình.
3. Kiểm tra thư mục muốn thêm đã tồn tại và nguồn executable đáng tin.
4. Phân tách entries đúng delimiter, kiểm tra trùng và thứ tự.
5. Chỉ xây **User PATH mới** từ User PATH cũ, không từ Process PATH đã merged.
6. Ghi qua công cụ/API được phép; xác minh User persistent sau ghi.
7. Kiểm tra bằng **một tiến trình mới** với đúng tài khoản/launcher và sẵn phương án rollback.

### 11.4. Tại sao thay thứ tự PATH có thể đổi chương trình thực thi?

Giả sử có hai executable cùng tên trong hai thư mục:

```text
C:\ToolsTrusted\bin\foo.exe
C:\Downloads\foo.exe
```

Nếu đường dẫn không đáng tin được ưu tiên trong một bước tra cứu, người dùng có thể vô tình chạy chương trình khác. Trong PowerShell, lệnh còn có thể bị che bởi alias, function, cmdlet hoặc script. Do đó, kiểm tra:

```powershell
Get-Command -Name foo -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

`foo` là **placeholder**; câu lệnh chỉ tìm thông tin, không chạy `foo`. Nếu cần tính toàn vẹn cao, dùng đường dẫn tuyệt đối đã xác minh hoặc giải pháp quản lý package/executable đáng tin, không chỉ dựa vào `PATH`.

### 11.5. Bảo toàn chuỗi PATH và registry type

Một số nguồn PATH có thể lưu chuỗi chứa tham chiếu `%SystemRoot%`, `%JAVA_HOME%`... hoặc dùng Registry value type cho phép expansion. Khi đọc qua API, giá trị bạn nhận **có thể đã được mở rộng hoặc xử lý**; ghi lại không cẩn thận có thể đổi kiểu/ý nghĩa dù chuỗi nhìn giống.

Với thay đổi Machine PATH quan trọng, không chỉ backup text đã hiển thị trong `$env:PATH`. Cần quy trình backup/restore **đúng persistent source, giá trị và loại registry**, đồng thời kiểm tra ứng dụng phụ thuộc trước khi lưu.

## 12. Các phần mềm có hỗ trợ per-user install và all-users install

Một trình cài đặt có thể hỏi:

```text
Install just for me
Install for all users
```

Về mặt ý tưởng:

| Phương án | Nơi file thường được đặt | Quyền | Rủi ro cần xét |
| --- | --- | --- | --- |
| Per-user | Thư mục thuộc profile user | Có thể không cần Administrator nếu ACL cho phép | Chỉ user đó có cấu hình/launcher, cần quản lý PATH user |
| All-users | Vị trí hệ thống như Program Files | Thường yêu cầu nâng quyền | Cập nhật hệ thống, ảnh hưởng nhiều tài khoản |

Không phải **mọi installer** đều tuân theo đúng hai lựa chọn hoặc cùng cơ chế. Có trình cài dùng cả file shared và cấu hình per-user; một số bản cài doanh nghiệp quản lý riêng bằng MDM hoặc package manager.

### 12.1. `%APPDATA%`, `%LOCALAPPDATA%`, `%ProgramData%`

- `%APPDATA%`: thường chỉ vùng **dữ liệu ứng dụng roaming** theo tài khoản.
- `%LOCALAPPDATA%`: thường chỉ vùng **dữ liệu local** theo tài khoản trên Windows.
- `%ProgramData%`: thường chỉ vùng **dữ liệu ứng dụng chung cho máy**.
- `%ProgramFiles%`: thường là vùng chứa phần mềm đã cài đặt cho máy, có quyền ghi hạn chế theo thiết kế.

Các đường dẫn thực tế có thể bị **redirect**, chịu profile container, policy hoặc phiên bản Windows. Thư mục thuộc ProgramData **không mặc nhiên có ACL cho mọi user ghi**, và thư mục thuộc user profile **không có nghĩa mọi dữ liệu trong đó là riêng tư nếu ACL/ứng dụng sai**.

Để chỉ đọc đường dẫn của tiến trình:

```powershell
$env:APPDATA
$env:LOCALAPPDATA
$env:ProgramData
$env:ProgramFiles
```

Chúng là **đường dẫn từ process environment hiện tại**, không phải phép kiểm định quyền filesystem thực tế.

### 12.2. Quyền ghi file khác quyền thay environment

Có quyền đặt một biến `MY_CONFIG_PATH` không đồng nghĩa bạn có quyền ghi file tại đường dẫn nó trỏ tới. Ngược lại, có quyền sửa tệp cấu hình trong thư mục user không bảo đảm application sẽ đọc tệp đó nếu được chạy dưới service account khác.

Hãy tách ba câu hỏi: **“tôi sửa được giá trị không?”, “tiến trình đích có nhìn thấy không?”, “tiến trình có đủ quyền dùng tài nguyên đó không?”**

## 13. Quyền Registry, file, service và policy là các cơ chế khác nhau

Khi người dùng nói “Tôi không có quyền thay cấu hình máy”, cần xác định **loại tài nguyên cụ thể**:

```text
                  Cần thay cấu hình?
                        |
       +----------------+-------------------+
       |                |                   |
   Registry          Config file           Service
       |                |                   |
   ACL key          ACL file/folder     Service permissions
       |                |                   |
       +----------------+-------------------+
                        |
                 Policy / runtime
                 có thể áp thêm
```

### 13.1. HKCU và HKLM không phải một bài kiểm tra Administrator đơn giản

Trên Windows:

- HKCU thông thường được ánh xạ tới **hive của người dùng hiện tại**.
- HKLM lưu nhiều thiết lập máy, thường có khu vực hạn chế ghi.
- Quyền thực tế do **security token** + **ACL** + cơ chế bảo vệ/chính sách quyết định.
- Ứng dụng 32-bit và 64-bit có thể gặp **Registry view** khác nhau với một số vùng như `HKLM\SOFTWARE`, nhưng không nên suy mọi key môi trường đều bị redirect theo cách đó.

Không tự tắt Registry virtualization hoặc chỉnh WOW6432Node nếu chỉ cần đổi biến môi trường. Nếu ứng dụng vẫn thấy giá trị “cũ”, hãy kiểm tra **key/view nó thật sự đọc** theo tài liệu ứng dụng.

### 13.2. GPO/MDM không nhất thiết chỉ là ACL

**Group Policy** và **Mobile Device Management** có thể triển khai settings, scripts, restrictions và lifecycle cập nhật riêng. Một giá trị người dùng tự sửa được hôm nay có thể bị hệ thống quản lý **áp lại** trong lần đồng bộ sau.

Nếu tổ chức quản lý một setting:

1. Xác định nguồn cấu hình chuẩn.
2. Xem tài liệu/runbook về quyền sửa và scope.
3. Không dùng lệnh đăng ký chạy lặp để “thắng” chính sách.
4. Gửi yêu cầu thay đổi qua người/quy trình có thẩm quyền.

### 13.3. UAC khác execution policy của PowerShell

| Cơ chế | Điều nó kiểm soát chủ yếu | Không nên hiểu thành |
| --- | --- | --- |
| **UAC/elevation** | Cách cấp token quyền cao cho một tiến trình phù hợp | Cấp quyền đạo đức/nghiệp vụ cho mọi thay đổi |
| **Registry/file ACL** | Quyền đọc/ghi đối tượng cụ thể | Bảo đảm chương trình dùng dữ liệu đúng |
| **PowerShell execution policy** | Điều kiện thực thi script theo policy/runtime | Sandbox bảo mật hoặc quyền sửa HKLM |
| **GPO/MDM** | Cấu hình và hạn chế do tổ chức quản lý | Tự động đồng bộ mọi process đang chạy |
| **Application authorization** | Quyền thao tác dữ liệu nghiệp vụ | Phụ thuộc hoàn toàn Windows admin membership |

Đừng đề xuất `Set-ExecutionPolicy Bypass` như cách giải quyết một lỗi **Access denied** khi ghi HKLM; hai cơ chế giải quyết những vấn đề khác nhau. Tương tự, đổi UAC policy không phải cách hợp lệ để tạo một biến User cho một script đơn giản.

### 13.4. Kiểm tra ngữ cảnh người gọi mà không nâng quyền

```powershell
# Chỉ quan sát identity đang chạy PowerShell trên Windows.
[Security.Principal.WindowsIdentity]::GetCurrent().Name

# Chỉ quan sát bối cảnh token/nhóm; kết quả có thể dài.
whoami /groups
```

**Không nhầm danh sách nhóm với việc hiện tại có full elevated token.** Thành viên nhóm Administrators có thể chạy trong phiên token lọc bởi UAC; quyền truy cập tài nguyên vẫn phụ thuộc ACL và cách token được dùng. Không đăng đầu ra identity/group membership lên môi trường công khai khi không cần.

## 14. Windows GUI, PowerShell, CMD và ứng dụng: chọn công cụ đúng

| Mục tiêu | Cách tiếp cận phù hợp | Phạm vi tác động |
| --- | --- | --- |
| Đổi biến chỉ để thử một lệnh | PowerShell `$env:NAME` hoặc CMD `set NAME=x` | Process hiện tại và những child kế thừa |
| Xem biến của process | `$env:NAME`, `Get-ChildItem Env:`, CMD `set` | Đọc Process |
| Đọc User/Machine persistent | .NET `GetEnvironmentVariable(NAME, target)` trên Windows | Không ghi cấu hình |
| Đổi một biến User bền vững | GUI **User variables** hoặc API Target `User` được phép | Tài khoản tương ứng |
| Đổi một biến Machine bền vững | GUI **System variables**, API Target `Machine` theo runbook | Nhiều tài khoản/tiến trình tương lai |
| Chỉnh cấu hình ứng dụng | UI, CLI hoặc file/Registry **do ứng dụng hỗ trợ** | Theo semantics của ứng dụng |
| Cài công cụ cho riêng tài khoản | Installer per-user nếu hỗ trợ | Thường hạn chế tác động tài khoản khác |
| Cài cho toàn máy hoặc sửa service | Installer/management tool chính thức, quyền đã cấp | Có thể ảnh hưởng toàn máy |
| Môi trường CI/job | Job config/bootstrap tường minh | Scope của job/runner |

Không chọn công cụ chỉ vì nó “chạy được”. Chọn **scope nhỏ nhất, nguồn cấu hình đúng, công cụ được hỗ trợ và quyền hợp lệ**.

### 14.1. Vì sao không dùng môi trường Process để bảo đảm persistence?

Lệnh:

```powershell
$env:JAVA_HOME = 'C:\Demo\JDK'
```

không tự tạo giá trị bền vững tại User/Machine. Nó chỉ sửa environment của process. Các child được tạo sau đó có thể thấy giá trị ấy, nhưng một PowerShell mới từ một launcher khác **không nhất thiết** có.

### 14.2. Vì sao không chọn Machine chỉ để “chắc ăn”?

Một Machine setting sai có thể ảnh hưởng:

- Developer shells của nhiều user.
- Task Scheduler/service sau lần khởi tạo môi trường phù hợp.
- Các công cụ cần phiên bản executable khác nhau.
- Ứng dụng 32-bit/64-bit và những phần mềm đọc registry/path khác.

Nếu nhiệm vụ chỉ chạy một công cụ cho một người dùng, scope Process/User thường là lựa chọn cần xem trước. Mọi lựa chọn Machine phải có **lý do vận hành và phương án rollback**.

## 15. Quy trình thay đổi cấu hình có kiểm soát

Một thay đổi môi trường Windows đáng tin nên theo trình tự:

1. **Xác định mục tiêu.** Công việc nào cần biến, tài khoản nào chạy công việc, tiến trình nào phải nhìn thấy giá trị?
2. **Chọn scope thấp nhất.** Process nếu chỉ một phiên/job; User nếu cần các phiên của tài khoản; Machine chỉ khi nhiều tài khoản và có quyền.
3. **Xác nhận quyền và chính sách.** Ai có quyền sửa Registry/config? UAC/ACL/GPO/MDM có hạn chế không?
4. **Snapshot cấu hình cũ.** Ghi chính xác tên, scope, giá trị, Registry value kind khi phù hợp, thứ tự PATH và các dependency quan trọng theo quy trình được phê duyệt.
5. **Áp dụng một thay đổi tối thiểu.** Không thay các biến khác; không ghi toàn bộ Process PATH vào User/Machine.
6. **Xác minh persistent store và môi trường chạy thực.** Đọc User/Machine sau khi ghi; mở tiến trình mới theo launcher đúng; kiểm tra `Get-Command`, quyền và behavior ứng dụng.
7. **Chuẩn bị rollback.** Khôi phục chính xác giá trị cũ, xác nhận phiên/process mới nhận giá trị phục hồi và ghi lại thay đổi theo chính sách.

Các bước trên là **quy trình thiết kế**, không yêu cầu sửa máy thật. Thực thi sai phạm vi có thể tác động nhiều ứng dụng; nếu đang làm trong công ty, cần tuân thủ change management.

### 15.1. Snapshot một biến cụ thể chỉ bằng cách đọc

```powershell
$name = 'DEMO_CONFIG_DIR'

$snapshot = [pscustomobject]@{
    Name    = $name
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}

$snapshot
```

Lệnh chỉ đọc ba phạm vi. **Không mặc định in snapshot này lên hệ thống log công khai**, kể cả khi tên biến trông vô hại. Nếu giá trị có thể chứa secret, không lưu bản snapshot bằng plaintext không bảo vệ.

### 15.2. Phân biệt “không tồn tại” và “chuỗi rỗng”

Một ứng dụng có thể xem một biến **không được định nghĩa** (`null` trong API đọc) khác với biến **được định nghĩa nhưng rỗng**; cách API/Registry biểu diễn chuỗi rỗng khác nhau theo scope/runtime.

Vì vậy, khi rollback cần biết giá trị cũ **có tồn tại không**, không chỉ biết chuỗi cũ có ký tự hay không. Với PATH, thậm chí cần bảo toàn **thứ tự, các entry rỗng và loại Registry value** nếu việc đó có ý nghĩa trong môi trường đích.

### 15.3. Đừng cố “tự sửa” environment của tiến trình khác

Một script PowerShell bình thường không nên được thiết kế với giả định nó có thể **đẩy biến môi trường mới trực tiếp vào tất cả process đã chạy**. Windows không có API thông thường cho user để an toàn cập nhật arbitrary environment blocks của mọi process. Dùng **cấu hình chính thức và restart đúng thành phần** khi cần.

Việc injection hoặc sửa memory tiến trình khác bằng cơ chế quyền cao không phải cách quản lý biến môi trường thông thường, có thể không an toàn và không thuộc phạm vi bài học.

## 16. Rollback: khôi phục đúng phạm vi và kiểm tra tác động

Giả sử bạn được phép đặt một biến User thử nghiệm. Quy trình rollback cần xác định **giá trị User cũ** chứ không phải giá trị `$env:NAME` của Process.

Mẫu tư duy:

```powershell
# Chỉ là ví dụ CHUẨN BỊ dữ liệu, chưa ghi User/Machine.
$name = 'DEMO_MODE'
$oldUserValue = [Environment]::GetEnvironmentVariable($name, 'User')

# Nếu đã có thay đổi được cấp phép, rollback sẽ dùng
# giá trị User cũ và Target 'User', KHÔNG dùng giá trị
# Process làm bản sao lưu.
```

Khi cần sửa thật, phải tính tới:

- Giá trị User trước đó có **tồn tại** hay không.
- Những tiến trình cũ đã nhận giá trị mới chưa, đã restart chưa.
- Có policy/management tool nào sẽ **áp lại** một giá trị.
- Có script cùng lúc đang sửa biến đó không; tránh rollback ghi đè thay đổi hợp lệ mới hơn.
- Với Machine PATH và các key nhạy cảm, phải bảo toàn **registry type, nội dung gốc và thứ tự** theo runbook.

Không tự xóa Registry key chứa nhiều biến để rollback **một giá trị**. Không dùng `reg delete` nguyên key hoặc `Remove-Item HKCU:\Environment` chỉ vì muốn xóa một biến.

### 16.1. Rollback không có nghĩa mọi process sẽ quay lại ngay

Khi persistent source được khôi phục, **các process đã nhận giá trị mới vẫn giữ snapshot** của chúng. Kiểm tra bằng cách mở lại đúng ứng dụng/launcher theo chính sách, chứ không tin rằng một lệnh rollback ở Registry sửa memory của mọi tiến trình đang chạy.

### 16.2. Tác dụng phụ đã xảy ra không được rollback bằng cách sửa env

Ví dụ chương trình đã dùng cấu hình endpoint để gửi dữ liệu, hoặc đã chọn một executable khác theo PATH. Sau đó bạn khôi phục biến môi trường, **giao dịch và tác dụng phụ đã phát sinh vẫn tồn tại**. Những phần đó cần cơ chế nghiệp vụ, sao lưu, audit và phục hồi riêng.

## 17. PowerShell, CMD và Bash/WSL có mô hình khác nhau

| Khía cạnh | PowerShell trên Windows | CMD | Bash trên Unix/WSL |
| --- | --- | --- | --- |
| Process variable | `$env:NAME` | `%NAME%` / `set` | `$NAME`, `export NAME=...` |
| Persistent User/Machine | Windows/.NET API, GUI, Registry | `setx`, GUI hoặc công cụ Windows | Không có khái niệm Registry HKCU/HKLM tương đương |
| Dấu ngăn cách PATH thông dụng | `;` trên Windows | `;` | `:` |
| Cấu hình khởi động | PowerShell profile `.ps1` | CMD AutoRun/shortcut tùy môi trường | Bash startup files theo shell/session |
| Phân quyền | Token/UAC + ACL/policy | Cùng nền tảng Windows | UID/GID, file permissions, sudo/policy |
| Phân giải lệnh | Alias/function/cmdlet/script/executable và PATH | CMD internal commands và executable lookup | Builtin/function/alias/executable và PATH |

Không mặc định `export PATH=...` trong Bash của WSL thay được **Windows Machine PATH**. WSL có environment Linux của distribution/process; nó có thể nhận một số thông tin từ Windows tùy cấu hình, nhưng không phải một màn hình chỉnh HKLM.

### 17.1. PowerShell 7 trên Linux không có Registry Windows

PowerShell có cú pháp `$env:NAME` và `[Environment]::GetEnvironmentVariable(...)` đa nền tảng. Nhưng Target `User`/`Machine` **không có cùng cơ chế Registry persistent** khi chạy trên Linux/macOS. Không sao chép script Windows quản lý HKCU/HKLM sang PowerShell trên Unix rồi hứa nó sẽ chỉnh cấu hình bền vững của hệ điều hành đó.

### 17.2. Phân quyền Machine trên Unix không dựa vào nhóm Administrators

Trên Unix, sửa file cấu hình toàn hệ có thể yêu cầu UID/root hoặc các permission/capabilities tương ứng, còn cấu hình cá nhân thường nằm trong home và startup files. **`sudo` không hoàn toàn tương đương UAC**: cách ủy quyền và phạm vi process/environment khác nhau.

Mục tiêu của bài là hiểu *tại sao cần chọn đúng scope và quyền*, không phải thuộc lòng một lệnh “nâng quyền” rồi áp dụng ở mọi shell.

## 18. Bảng chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `$env:NAME` đổi nhưng mở terminal mới lại mất | Chỉ sửa Process | Kiểm tra API Target User/Machine và launcher |
| `GetEnvironmentVariable(NAME,'User')` mới nhưng `$env:NAME` cũ | Process vẫn giữ snapshot | So sánh scope, mở process mới thích hợp |
| Terminal mới trong IDE vẫn có PATH cũ | IDE cha giữ environment cũ | Khởi động lại đúng launcher nếu được phép |
| `setx` báo thành công nhưng CMD cũ không đổi | Persistent write không cập nhật Process hiện tại | Dùng persistent read và phiên mới |
| `setx PATH ...` làm mất hoặc trùng PATH | Ghi Process PATH đã merged vào User/Machine | Khôi phục snapshot đúng scope, sửa phương pháp cập nhật |
| Không chỉnh được System variables | Thiếu quyền elevated, ACL hoặc policy | Xác định quyền/ủy quyền, không bypass |
| UAC hiện tài khoản khác, User env đổi “nhầm người” | HKCU của security identity elevated khác | Kiểm tra identity và HKCU context |
| User thay giá trị được nhưng sau đó bị đổi lại | GPO/MDM/management agent áp cấu hình | Theo runbook nguồn quản lý |
| Một service không thấy biến User cá nhân | Service account khác, môi trường khởi tạo khác | Xác định service identity và config chính thức |
| PATH đã đúng nhưng lệnh chạy nhầm chương trình | Nhiều executable cùng tên, alias/function hoặc PATH order | `Get-Command -All`, xác minh đường dẫn thật |
| `GetEnvironmentVariable('Machine')` trả null | Value không tồn tại/khác scope/khác context | Kiểm tra tên/scope, không kết luận hỏng Windows |
| App đọc config User nhưng chạy dưới account khác | HKCU khác tài khoản | Quan sát identity và cơ chế ứng dụng |
| Thay `%ProgramData%` mà vẫn không ghi được file | ACL file/folder không cho phép | Xem quyền đối tượng thực, không suy từ tên vùng |
| PowerShell script thiếu quyền dù đã đổi ExecutionPolicy | Execution policy không cấp quyền Registry/file | Kiểm tra UAC token, ACL và policy |
| 32-bit app không thấy một registry setting ở HKLM\SOFTWARE | Registry view/redirection cho loại key đó | Xác minh vị trí app đọc, không đoán mọi key giống nhau |
| Cập nhật Machine env ảnh hưởng nhiều chương trình | Scope quá rộng | Xem lại yêu cầu, khả năng dùng Process/User |
| Đã rollback Registry nhưng process vẫn hành xử cũ | Process đang giữ snapshot hoặc side effects đã xảy ra | Restart đúng thành phần, xem transaction/recovery |

### 18.1. Checklist chẩn đoán sáu câu hỏi

1. **Biến/config đang nói tới là gì?** Có thuộc environment hay ứng dụng quản lý riêng?
2. **Ai chạy chương trình?** User tương tác, elevated admin account, service hay CI runner?
3. **Nguồn hiện tại ở đâu?** Process, HKCU, HKLM, file config, GPO/MDM hoặc argument của launcher?
4. **Ai có quyền sửa?** Có ACL, UAC, GPO và change approval phù hợp không?
5. **Ai cần thấy giá trị mới?** Process đang chạy hay process/launcher được khởi tạo sau?
6. **Khôi phục thế nào?** Snapshot đúng scope, kiểm tra loại Registry và ảnh hưởng tới workload.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Biến tạm có cần quyền Administrator?

Bạn chỉ muốn script PowerShell thử nghiệm dùng `DEMO_MODE=test` trong một phiên, không cần lưu cho lần mở terminal sau.

**Đáp án:** Chọn **Process scope**:

```powershell
$env:DEMO_MODE = 'test'
```

Đây là biến của tiến trình hiện tại; thường không cần nâng quyền để tự sửa environment của chính mình. Nếu cần phục hồi, lưu giá trị Process cũ và đặt lại bằng `try/finally`.

### Bài 2 — Chọn User hay Machine?

Một lập trình viên cài công cụ trong thư mục chỉ thuộc tài khoản của mình. Chỉ các terminal của chính người đó cần tìm công cụ theo tên.

**Đáp án:** **User PATH** hoặc chỉ **Process PATH** thường hợp lý hơn Machine PATH. Xác nhận trình cài và cấu hình được tổ chức hỗ trợ. Không cần viết Machine PATH nếu không có nhu cầu toàn máy.

### Bài 3 — Vì sao cùng tên biến có ba giá trị?

```text
Machine = server-a
User    = server-b
Process = server-c
```

**Đáp án:** Ba giá trị đến từ **ba phạm vi khác nhau**. Process chứa environment block đã được dựng hoặc thay đổi; nó có thể khác nguồn persistent User/Machine. Không tự lấy Process value làm bản sao lưu cho User.

### Bài 4 — Đọc User và Machine mà không ghi

**Yêu cầu:** Xem biến `DEMO_MODE` theo hai scope persistent trên Windows.

**Đáp án:**

```powershell
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
```

Hai lệnh chỉ đọc. Nếu trả null, cần kiểm tra tên, scope và identity, không tự tạo biến Machine.

### Bài 5 — HKCU của phiên “Run as different user” thuộc ai?

Bạn đăng nhập Windows bằng user A, nhưng mở một công cụ quản trị bằng thông tin đăng nhập user B.

**Đáp án:** Bối cảnh **HKCU và environment User của tiến trình B** có thể thuộc user B, không phải user A. Kiểm tra identity trước khi sửa User scope. Nâng quyền bằng chính tài khoản A và dùng tài khoản B là hai tình huống khác.

### Bài 6 — Tại sao admin group chưa đủ?

Một tài khoản thuộc nhóm Administrators vẫn nhận “Access denied” khi ghi Machine Registry từ PowerShell mở bình thường.

**Đáp án:** UAC có thể dùng **filtered token** cho tiến trình chưa elevated; quyền còn phụ thuộc ACL/policy. Không mặc định tư cách thành viên nhóm = mọi quyền đang được kích hoạt. Nếu yêu cầu sửa Machine hợp lệ, thực hiện qua quy trình elevation/ủy quyền đúng.

### Bài 7 — Thay đổi User đã lưu, sao IDE không thấy?

Bạn đã ghi biến User persistent qua giao diện Windows. IDE vẫn đang chạy từ trước và mở tab terminal mới mà giá trị không thay đổi.

**Đáp án:** IDE có thể giữ **process environment snapshot cũ** và truyền nó cho terminal con. So sánh Process với User persistent; khi được phép, khởi động lại **đúng launcher/IDE** rồi kiểm tra trong phiên mới.

### Bài 8 — `set` khác `setx` thế nào?

```bat
set DEMO_MODE=a
setx DEMO_MODE b
```

**Đáp án:** `set` đổi environment của CMD process hiện tại; `setx` là lệnh **ghi persistent** (thường User khi không có `/M`). CMD đang mở không nhất thiết thấy `b` sau khi `setx`, do nó vẫn có process environment riêng.

### Bài 9 — `setx /M` có tác động gì?

**Đáp án:** `/M` yêu cầu dùng **Machine scope**, có thể ảnh hưởng nhiều tài khoản/process được khởi tạo sau và thường đòi quyền cao. Không dùng `/M` cho nhu cầu cấu hình cá nhân; cần ACL/approval/backup hợp lệ.

### Bài 10 — Vì sao không dùng `setx PATH "%PATH%;..."`?

**Đáp án:** `%PATH%` là **Process PATH**, có thể chứa Machine + User PATH và thay đổi tạm. Ghi lại vào User PATH sẽ dễ nhân đôi, thay đổi thứ tự, gây giới hạn/đứt chuỗi hoặc mất ngữ nghĩa tham chiếu. Hãy đọc/sửa **đúng persistent scope** và snapshot trước.

### Bài 11 — Đọc PATH User thành danh sách

**Yêu cầu:** Chỉ in các mục PATH User trên Windows bằng PowerShell, không sửa.

**Đáp án:**

```powershell
$value = [Environment]::GetEnvironmentVariable('Path', 'User')
if (-not [string]::IsNullOrEmpty($value)) {
    $value -split [regex]::Escape([string][IO.Path]::PathSeparator)
}
```

Không gửi kết quả cho bên ngoài nếu path có thông tin nhạy cảm. Mẫu còn cần xử lý entries rỗng/trùng nếu dùng để thay đổi thật.

### Bài 12 — Ai quyết định quyền ghi thư mục ProgramData?

**Đáp án:** **ACL của thư mục/tệp cụ thể**, token và policy liên quan. Tên `ProgramData` không bảo đảm mọi user có quyền tạo/sửa mọi file; ứng dụng có thể cấp quyền cho một thư mục con riêng.

### Bài 13 — App chạy bằng service account không thấy biến của developer

Một service chạy dưới tài khoản riêng; developer đặt biến User trong terminal cá nhân.

**Đáp án:** HKCU của service account **khác** developer và service có cơ chế dựng environment riêng. Dùng giao diện cấu hình service/job được hỗ trợ; không sửa Machine env chỉ để che một dependency thiếu trong service.

### Bài 14 — Registry kind quan trọng khi sửa PATH?

**Đáp án:** Có thể quan trọng. Giá trị được lưu với kiểu hỗ trợ tham chiếu như `%SystemRoot%` có thể có quy tắc expansion; lấy Process PATH rồi ghi lại thành chuỗi khác có nguy cơ mất tham chiếu gốc. Với PATH quan trọng, lưu **raw persistent value và kind** theo runbook, không chỉ một ảnh chụp đã mở rộng.

### Bài 15 — Lỗi bị policy ghi đè

Bạn sửa một biến đúng scope nhưng hôm sau nó trở lại giá trị do công ty quản lý.

**Đáp án:** Có thể GPO/MDM/management agent áp lại theo policy. Không tạo script chạy định kỳ để chống policy. Xác định nguồn cấu hình và đề nghị thay đổi qua quy trình quản trị.

### Bài 16 — Có quyền ghi Registry nhưng executable vẫn lỗi

Một tài khoản sửa được `MY_TOOL_HOME=C:\Shared\Tools`, nhưng chạy công cụ vẫn báo không đọc được file config bên trong thư mục.

**Đáp án:** Quyền ghi biến **khác** quyền đọc/chạy đường dẫn đích. Kiểm tra ACL filesystem của file config và security identity chạy tool, không tự suy môi trường đã cấu hình thì mọi tài nguyên cũng được cấp quyền.

### Bài 17 — Khi nào dùng Run as administrator?

Một script chỉ in biến môi trường đang có rồi báo thiếu quyền nếu không elevated.

**Đáp án:** Không nên yêu cầu Administrator chỉ để đọc Process/đa số User settings hoặc viết biến Process. Trước tiên xác định thao tác nào thật sự cần quyền cao, scope nào được phép sửa, và có giải pháp ít quyền hơn không.

### Bài 18 — Vì sao thay Environment Variable không sửa process đang chạy?

**Đáp án:** Các process giữ **environment block riêng**; persistent User/Machine values không phải một bảng live được mọi process liên tục đọc. Cần một process/launcher được khởi tạo hoặc làm mới môi trường phù hợp. Không tự đẩy biến vào arbitrary running processes.

### Bài 19 — PowerShell trên Linux có Registry Machine như Windows?

**Đáp án:** Không. Cú pháp `$env:NAME` tồn tại trong PowerShell đa nền tảng, nhưng HKCU/HKLM và API persistent User/Machine theo Windows **không tương đương** với cách Linux lưu cấu hình user/system. Không copy nguyên script quản lý Registry sang Linux.

### Bài 20 — Một thay đổi Machine PATH cần những bằng chứng nào?

**Yêu cầu:** Nêu checklist trước khi sửa một giá trị PATH toàn máy.

**Đáp án:** Cần mục đích và owner, quyền/approval, danh sách user/service bị ảnh hưởng, snapshot raw Machine PATH đúng registry kind, thư mục đáng tin cần thêm, kiểm tra trùng/thứ tự, thời điểm áp dụng cho process mới, test tên executable được phân giải đúng, kế hoạch rollback và cách theo dõi tác dụng phụ.

## 20. Ghi nhớ

- **Process, User và Machine là ba phạm vi cấu hình khác nhau.** Đổi `$env:NAME` hoặc CMD `set` chủ yếu đổi environment process; không đồng nghĩa ghi User/Machine persistent.
- **User thường liên quan HKCU, Machine thường liên quan HKLM.** Quyền thực tế theo token/UAC, ACL và policy; Admin membership chưa chắc là elevated token đang chạy.
- **Scope càng rộng, rủi ro càng cao.** Cần cho một session thì chọn Process; cần cho một tài khoản thì xem User; Machine chỉ khi nhiệm vụ thực sự cần và đã được ủy quyền.
- **Persistent change không cập nhật tự động mọi process.** Terminal, IDE, service và task có environment snapshot riêng; xác minh cả source persistent và environment của process thật sẽ dùng.
- **`setx` khác `set`; đừng ghi Process PATH trở lại User/Machine PATH.** PATH có thứ tự, entries trùng, registry type và rủi ro chạy nhầm executable không đáng tin.
- **Cấu hình ứng dụng còn chịu ACL, GPO/MDM, service identity và đường dẫn filesystem.** Có quyền sửa một biến không cấp quyền dùng tài nguyên mà biến trỏ đến.
- **Snapshot và rollback đúng scope** bao gồm giá trị trước đó, trạng thái có/không có biến, PATH order và registry kind khi cần. Rollback Registry không đảo ngược những side effects ứng dụng đã làm.
- **PowerShell, CMD, Bash/WSL có cú pháp và cơ chế persistence khác nhau.** Không áp UAC/HKCU/HKLM như quy tắc phổ quát cho Unix shell.
- **Thực hành ít quyền và có thể kiểm chứng.** Đọc trước khi sửa, tuân thủ chính sách, thay đổi tối thiểu, test process mới theo launcher phù hợp rồi mới coi tác vụ hoàn tất.
