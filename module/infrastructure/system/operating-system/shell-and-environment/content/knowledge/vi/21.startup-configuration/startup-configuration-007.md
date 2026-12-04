# Profile theo người dùng và host trong PowerShell

Bạn mở PowerShell trong Windows Terminal và thấy một hàm gõ tắt, một prompt tùy chỉnh cùng đường dẫn công cụ đã được cấu hình sẵn. Nhưng khi mở **Windows PowerShell 5.1** hoặc terminal tích hợp **Visual Studio Code**, hàm đó không tồn tại. Đôi khi `pwsh -NoProfile` chạy script ổn định, còn một phiên `pwsh` thông thường lại in thêm thông báo lạ vào stdout hoặc khởi động rất chậm.

Nguyên nhân thường là **PowerShell profile**: những tệp script được PowerShell host nạp khi khởi động trong các trường hợp phù hợp. Profile có **phạm vi người dùng** và **phạm vi host** khác nhau, có thứ tự nạp, có đường dẫn phụ thuộc phiên bản/nền tảng và có thể mang theo cấu hình, chức năng, lỗi hoặc tác dụng phụ.

Trong chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này hướng dẫn thiết kế, nhận diện và quản lý profile an toàn. Kiến thức gắn với mục tiêu làm chủ môi trường dòng lệnh: shell, đường dẫn, quoting, biến môi trường, `PATH`, luồng vào/ra, mã thoát, script, quy trình tự động hóa và sự khác biệt giữa Bash với PowerShell.

**Phạm vi thực hành:** Những lệnh đọc `$PROFILE`, `$PSVersionTable` và kiểm tra đường dẫn trong bài có thể dùng để quan sát. Các ví dụ **tạo, sửa hoặc nạp profile** là thao tác có tác dụng phụ lên phiên/người dùng; chỉ thực hiện trong môi trường hoặc tài khoản thử nghiệm đã được phép. Bài không yêu cầu sửa profile thật trên máy đang làm việc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích PowerShell profile là gì và khác **tệp script chạy theo yêu cầu**, **module**, **biến môi trường** và **cấu hình của terminal** ở đâu.
- Phân biệt bốn phạm vi **All Users / Current User** và **All Hosts / Current Host**, hiểu **thứ tự nạp** và thứ tự ghi đè.
- Truy xuất đúng đường dẫn bằng `$PROFILE`, `$PROFILE.CurrentUserAllHosts`, `$PROFILE.AllUsersCurrentHost` và các thuộc tính liên quan, thay vì tự đoán tên folder.
- Hiểu vì sao **Windows PowerShell 5.1** thường dùng đường dẫn `WindowsPowerShell`, còn **PowerShell 7+** thường dùng `PowerShell`, và vì sao profile của console, VS Code và ISE có thể khác nhau.
- Viết profile nhỏ, dễ đọc, kiểm tra module/đường dẫn trước khi dùng, hạn chế làm chậm startup và giữ hành vi ổn định qua nhiều lần nạp.
- Nhận ra rủi ro từ `PATH`, module imports, file profile không đáng tin, token bị hardcode, ghi stdout khi startup và execution policy.
- Chẩn đoán khác biệt giữa phiên khởi động bình thường, `-NoProfile`, terminal tích hợp IDE, remote session, CI/service và các phiên chạy không tương tác.
- Dùng kiểm tra cú pháp, thử nghiệm với phiên cô lập và quy trình rollback an toàn khi cần sửa cấu hình thực tế.

## 2. Profile là gì? Điều gì xảy ra lúc khởi động?

PowerShell profile là **tệp chứa lệnh PowerShell** mà một PowerShell host phù hợp có thể thực thi trong quá trình khởi tạo phiên. Profile thường có phần mở rộng `.ps1`; nó không phải file dữ liệu JSON/YAML và không phải lệnh tự có của hệ điều hành.

```text
      Khởi chạy PowerShell host
               │
               ▼
      Chọn runtime + phiên bản
       powershell.exe / pwsh
               │
               ▼
      Host và chế độ khởi tạo
       ConsoleHost, IDE, ...
               │
               ▼
       Xác định profile paths
      theo người dùng và host
               │
               ▼
     Nếu được phép, nạp các file
       profile đang tồn tại
               │
               ▼
       Hiện prompt / chạy lệnh
```

Một profile có thể định nghĩa:

```powershell
function Get-SessionContext {
    [pscustomobject]@{
        HostName = $Host.Name
        Edition  = $PSVersionTable.PSEdition
        Version  = $PSVersionTable.PSVersion.ToString()
    }
}
```

Nếu function này nằm trong một profile đã được nạp thành công, `Get-SessionContext` thường sẵn sàng ở phiên tương tác tương ứng. Không cần sửa code của PowerShell để định nghĩa một helper cá nhân.

### 2.1. Profile không phải module hoặc policy

| Thành phần | Vai trò | Điều cần tránh nhầm |
| --- | --- | --- |
| **Profile `.ps1`** | Khởi tạo tùy chỉnh cho phiên/host nếu được nạp | Không bảo đảm chạy trong mọi loại phiên |
| **Script `.ps1` thông thường** | Chạy một công việc cụ thể khi được gọi | Không phải mọi script `.ps1` đều là startup profile |
| **Module** (`.psm1`, manifest...) | Đóng gói hàm, cmdlet, tài nguyên có thể import | Nên dùng khi logic lớn cần tái sử dụng/kiểm thử |
| **`$env:...`** | Biến môi trường của tiến trình và tiến trình con theo quy tắc OS | Đặt trong profile thường chỉ ảnh hưởng phiên hiện tại và các child |
| **`$PROFILE`** | Thông tin các đường dẫn profile áp dụng cho phiên | Không phải nội dung profile hoặc bằng chứng file đã tồn tại |
| **Execution policy** | Cơ chế PowerShell kiểm soát điều kiện chạy script trên một số nền tảng | Không phải ranh giới bảo mật đầy đủ hoặc cách cấp quyền filesystem |
| **Terminal settings** | Font, tab, theme, startup command, keymap của terminal | Không giống `$Host.Name` hay PowerShell profile |

Một profile phù hợp để **khởi tạo trải nghiệm phiên**, không phải nơi mặc định để thực hiện thao tác triển khai, thay đổi hệ thống, gọi mạng hoặc xuất báo cáo lớn mỗi khi mở terminal.

### 2.2. Những tác dụng phụ cần cân nhắc

Profile thực thi **mã lệnh**, nên có thể:

- Tạo hoặc ghi file, thay thư mục làm việc.
- Thay `PATH`, `PSModulePath`, biến môi trường hoặc giá trị `$PSDefaultParameterValues`.
- Import module và chạy code khởi tạo module.
- Tạo alias/function trùng tên có sẵn.
- Gửi thông báo ra các stream hoặc làm chậm khởi động.
- Thất bại do module thiếu, permission hoặc execution policy.

Vì vậy, chỉ nạp profile **đã kiểm tra và đáng tin cậy**. Đừng `Invoke-Expression` nội dung không kiểm soát hoặc tải rồi thực thi script từ mạng trong startup profile.

## 3. Bốn phạm vi profile của PowerShell

PowerShell công bố bốn **vị trí profile** theo hai trục:

- **Người dùng:** `AllUsers` (áp dụng cho những phiên phù hợp của nhiều tài khoản trên máy) hoặc `CurrentUser` (tài khoản đang dùng).
- **Host:** `AllHosts` (dùng chung giữa các host PowerShell phù hợp) hoặc `CurrentHost` (riêng host hiện tại).

| Phạm vi | Thuộc tính của `$PROFILE` | Ý nghĩa |
| --- | --- | --- |
| All Users, All Hosts | `$PROFILE.AllUsersAllHosts` | Cấu hình toàn máy cho mọi host PowerShell phù hợp |
| All Users, Current Host | `$PROFILE.AllUsersCurrentHost` | Cấu hình toàn máy riêng một loại host |
| Current User, All Hosts | `$PROFILE.CurrentUserAllHosts` | Cấu hình của tài khoản, chia sẻ giữa các host phù hợp |
| Current User, Current Host | `$PROFILE.CurrentUserCurrentHost` | Cấu hình của tài khoản và host đang chạy |

`$PROFILE` nếu được dùng trực tiếp như **một chuỗi đường dẫn** thường trỏ tới **Current User, Current Host**, và đồng thời cung cấp các **note properties** cho những vị trí còn lại. Đó là lý do cùng một biến có thể được dùng như:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

### 3.1. “All Hosts” không có nghĩa mọi shell trên máy

`AllHosts` nói về **các PowerShell hosts tương ứng với runtime/profile location**, không phải Bash, CMD, Git Bash, WSL shell hoặc tất cả phần mềm terminal. Một file profile của **PowerShell 7** cũng không tự động trở thành profile của **Windows PowerShell 5.1**.

Không nên hứa rằng thay `$PROFILE.CurrentUserAllHosts` trong `pwsh` sẽ đổi hành vi của `powershell.exe` hoặc script chạy dưới `cmd.exe`. Các runtime có thể dùng **cây thư mục khác**.

### 3.2. “Current Host” không phải tên cửa sổ terminal

Khái niệm **PowerShell host** là chương trình/cơ chế cung cấp môi trường chạy PowerShell, không đơn thuần là ứng dụng vẽ terminal. Ví dụ, chạy `pwsh` trong Windows Terminal **thường vẫn là ConsoleHost**; dùng PowerShell extension trong VS Code có thể là một host có profile riêng.

Xem trong phiên PowerShell hiện tại:

```powershell
$Host.Name
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
```

Đừng suy host profile chỉ từ việc giao diện ngoài cùng trông giống Windows Terminal, tab IDE hoặc SSH.

## 4. Thứ tự nạp: file nào có cơ hội ghi đè file nào?

Khi các file liên quan **tồn tại, được phép chạy và được host nạp**, PowerShell có thứ tự profile thông dụng từ phạm vi rộng đến hẹp:

```text
  1. AllUsersAllHosts
            │
            ▼
  2. AllUsersCurrentHost
            │
            ▼
  3. CurrentUserAllHosts
            │
            ▼
  4. CurrentUserCurrentHost
            │
            ▼
      Phiên sẵn sàng
```

| Bước | Phạm vi | Vai trò thường dùng |
| --- | --- | --- |
| 1 | AllUsersAllHosts | Defaults dùng chung cho nhiều tài khoản |
| 2 | AllUsersCurrentHost | Bổ sung thiết lập toàn máy cho host hiện tại |
| 3 | CurrentUserAllHosts | Tùy chỉnh cá nhân chung cho các host |
| 4 | CurrentUserCurrentHost | Ghi đè/tùy chỉnh đặc thù host của cá nhân |

Nếu tất cả các profile đều đặt cùng một biến, **giá trị được gán sau cùng** thường thắng, trừ khi code có điều kiện, dùng scope riêng, hoặc tự khóa/thay đổi cách xử lý.

### 4.1. Ví dụ thứ tự ghi đè (mang tính minh họa)

Giả sử những file thực sự được nạp theo đúng thứ tự:

```powershell
# AllUsersAllHosts
$global:ExampleTheme = 'neutral'

# CurrentUserAllHosts
$global:ExampleTheme = 'dark'

# CurrentUserCurrentHost
$global:ExampleTheme = 'light'
```

Nếu không có đoạn code nào khác thay đổi, giá trị cuối cùng là `'light'`. Ví dụ chỉ giải thích **thứ tự áp dụng**, không hướng dẫn bạn sửa file AllUsers hoặc một profile đang dùng.

**Điểm tinh tế:** đây là thứ tự **thực thi các file**, không phải thuật toán hợp nhất cấu hình. Một file profile có thể đặt `PATH`, khai báo function, xóa alias hoặc gọi module; ảnh hưởng cuối cùng phụ thuộc **code thực tế** và scope của từng lệnh.

### 4.2. Thiết kế phạm vi rộng/hẹp

Một cách tổ chức dễ bảo trì:

- **AllUsersAllHosts:** chỉ các quy tắc toàn máy do quản trị viên quản lý; hạn chế thay đổi không cần thiết.
- **AllUsersCurrentHost:** tùy chỉnh toàn máy thực sự phụ thuộc host, ít gặp trong máy cá nhân.
- **CurrentUserAllHosts:** function, helper và lựa chọn cá nhân không phụ thuộc host.
- **CurrentUserCurrentHost:** key bindings, prompt, màu sắc, PSReadLine và các tính năng chỉ tương thích với host hiện tại.

Đừng lặp cùng một đoạn cấu hình trong bốn file rồi kỳ vọng PowerShell tự loại trừ bản trùng. Nếu cần chia sẻ code, nên **tách logic thành module hoặc một script đáng tin** và chỉ nạp từ một nơi đã thống nhất.

## 5. `$PROFILE` cung cấp đường dẫn thật cho phiên đang chạy

Cách an toàn nhất để nhận diện profile là **hỏi PowerShell đang chạy**, không hardcode đường dẫn đọc được từ bài hướng dẫn trên máy khác.

```powershell
$PROFILE

[pscustomobject]@{
    AllUsersAllHosts       = $PROFILE.AllUsersAllHosts
    AllUsersCurrentHost    = $PROFILE.AllUsersCurrentHost
    CurrentUserAllHosts    = $PROFILE.CurrentUserAllHosts
    CurrentUserCurrentHost = $PROFILE.CurrentUserCurrentHost
} | Format-List
```

Ví dụ này **chỉ hiển thị đường dẫn**, không tạo file, không thay đổi permission và không nạp lại profile.

### 5.1. Kiểm tra file nào hiện đã có

```powershell
$candidates = @(
    [pscustomobject]@{ Scope = 'AllUsersAllHosts';       Path = $PROFILE.AllUsersAllHosts }
    [pscustomobject]@{ Scope = 'AllUsersCurrentHost';    Path = $PROFILE.AllUsersCurrentHost }
    [pscustomobject]@{ Scope = 'CurrentUserAllHosts';    Path = $PROFILE.CurrentUserAllHosts }
    [pscustomobject]@{ Scope = 'CurrentUserCurrentHost'; Path = $PROFILE.CurrentUserCurrentHost }
)

$candidates | ForEach-Object {
    [pscustomobject]@{
        Scope  = $_.Scope
        Path   = $_.Path
        Exists = Test-Path -LiteralPath $_.Path -PathType Leaf
    }
} | Format-Table -AutoSize
```

`Test-Path -PathType Leaf` kiểm tra đối tượng dạng file theo khả năng truy cập hiện tại. **File tồn tại không chứng minh nó đã được chạy**: startup có thể dùng `-NoProfile`, execution policy chặn, host không nạp hoặc file có lỗi.

### 5.2. Tên `$PROFILE` không bảo đảm là file đã tồn tại

PowerShell thường cung cấp **đường dẫn dự kiến** dù file profile chưa được tạo. Vì vậy:

```powershell
Test-Path -LiteralPath $PROFILE
```

có thể trả `False` trong một phiên hoàn toàn bình thường.

Đừng kết luận PowerShell bị hỏng hoặc buộc tạo đủ bốn file chỉ vì vài đường dẫn không tồn tại. **Không có file profile là trạng thái hợp lệ.**

## 6. Đường dẫn profile thay đổi theo runtime, host và nền tảng

Những tên thư mục trong tài liệu bên dưới là **ví dụ thường gặp**, không phải định nghĩa bắt buộc của mọi máy. PowerShell dùng các đường dẫn được tính từ môi trường hiện tại; thư mục Documents có thể bị chuyển hướng, home khác, cài đặt trong môi trường đóng gói hoặc do chính host quyết định.

### 6.1. Windows PowerShell 5.1 và PowerShell 7+ trên Windows

| Thuộc tính | Windows PowerShell 5.1 (thường gặp) | PowerShell 7+ trên Windows (thường gặp) |
| --- | --- | --- |
| Executable | `powershell.exe` | `pwsh.exe` |
| Runtime / edition | Desktop / .NET Framework | Core / .NET hiện đại |
| Thư mục CurrentUser | `Documents\WindowsPowerShell` | `Documents\PowerShell` |
| AllHosts của người dùng | `profile.ps1` | `profile.ps1` |
| CurrentHost của console | `Microsoft.PowerShell_profile.ps1` | `Microsoft.PowerShell_profile.ps1` |
| AllUsers | Thường trong `$PSHOME` của runtime đó | Thường trong `$PSHOME` của runtime đó |

Ví dụ cấu trúc minh họa:

```text
Windows PowerShell 5.1:
  C:\Users\<user>\Documents\WindowsPowerShell\profile.ps1
  C:\Users\<user>\Documents\WindowsPowerShell\Microsoft.PowerShell_profile.ps1

PowerShell 7+:
  C:\Users\<user>\Documents\PowerShell\profile.ps1
  C:\Users\<user>\Documents\PowerShell\Microsoft.PowerShell_profile.ps1
```

`<user>` là placeholder, không phải tên thư mục literal. Một máy có tài khoản roaming, OneDrive redirection, policies hoặc profile path tùy chỉnh có thể khác hoàn toàn. **Luôn dùng `$PROFILE` để lấy đường dẫn đúng**, thay vì ghép thủ công `C:\Users\...`.

### 6.2. Windows PowerShell ISE và VS Code

PowerShell ISE là host thuộc hệ Windows PowerShell, có thể dùng một file CurrentHost như:

```text
Microsoft.PowerShellISE_profile.ps1
```

PowerShell extension trong VS Code có thể tạo **host-specific profile** riêng, thường được thấy với tên như:

```text
Microsoft.VSCode_profile.ps1
```

Nhưng **terminal tích hợp VS Code** chỉ chạy `pwsh` hoặc `powershell.exe` như một chương trình console có thể vẫn dùng **ConsoleHost**, khác với phiên của **PowerShell extension / Integrated Console**. Hãy xem **`$Host.Name` và `$PROFILE.CurrentUserCurrentHost` ngay trong phiên cụ thể**.

Đừng cố nạp profile ISE trong PowerShell 7 nếu host ISE đó không tồn tại hoặc không hỗ trợ runtime hiện tại.

### 6.3. Linux và macOS với PowerShell

Trong nhiều bản PowerShell hiện đại trên Linux/macOS, profile CurrentUser thường nằm trong:

```text
~/.config/powershell/profile.ps1
~/.config/powershell/Microsoft.PowerShell_profile.ps1
```

Các file AllUsers thường nằm dưới `$PSHOME` của runtime, ví dụ đường dẫn cài đặt PowerShell của hệ thống; location thay đổi tùy phương thức cài gói.

Ví dụ **chỉ quan sát**:

```powershell
$HOME
$PSHOME
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersAllHosts
```

**Không đồng nhất `$HOME` của PowerShell với chuỗi đường dẫn cố định** trong mọi trường hợp. Ngoài ra, cấu hình `PATH` trên Unix sử dụng dấu phân cách `:`, còn Windows thường dùng `;`, nên một đoạn chỉnh `PATH` trong profile phải xét nền tảng.

### 6.4. Tại sao cùng tên profile vẫn có nội dung khác?

Giả sử cả hai runtime đều có tên `profile.ps1`, nhưng nằm trong hai thư mục khác nhau:

```text
.../WindowsPowerShell/profile.ps1
.../PowerShell/profile.ps1
```

Đây là **hai file độc lập**. Khi bạn đổi một file, runtime khác không tự nhìn thấy thay đổi. Nếu muốn chia sẻ logic, nên tách thành module hoặc file chung được quản lý rõ ràng, sau đó import từ từng profile phù hợp. Chỉ nên làm vậy sau khi đã cân nhắc quyền, phiên bản và tính tương thích.

## 7. Profile được nạp khi nào, và khi nào không?

Không phải mọi lần gọi PowerShell đều có trải nghiệm startup như phiên tương tác thông thường.

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Mở phiên console PowerShell thông thường | Những profile thích hợp có tồn tại và được phép chạy không? |
| Dùng `pwsh -NoProfile` | **Không tải profile** theo tùy chọn khởi động này |
| Dùng `powershell.exe -NoProfile` | **Không tải profile** của Windows PowerShell trong phiên mới |
| Chạy command hoặc file bằng PowerShell executable | Kiểm tra options của launcher, host và profile policy; tránh phụ thuộc profile |
| Remote session / PowerShell remoting | **Không mặc định** nạp profile giống phiên console; phải xác minh loại session |
| Scheduled task / service / CI | Thường dùng khởi chạy có kiểm soát; không giả định profile cá nhân được nạp |
| PowerShell embedded host trong ứng dụng | Host tự quyết định cách dựng runspace và việc dùng profile |
| VS Code Integrated Console | Kiểm tra host, extension, runtime, cấu hình profile cụ thể |

### 7.1. `-NoProfile` là công cụ chẩn đoán quan trọng

Để mở **một tiến trình mới** bỏ qua profile, khi executable có sẵn:

```powershell
# Với PowerShell 7+:
pwsh -NoProfile

# Với Windows PowerShell 5.1 trên Windows:
powershell.exe -NoProfile
```

Đây là **các lệnh khởi chạy phiên mới**, không phải lệnh “xóa profile”. Chúng không chỉnh sửa hoặc đổi tên file hiện có.

Nếu phiên bình thường có lỗi nhưng phiên `-NoProfile` không có, profile là **một giả thuyết cần kiểm tra**. Không kết luận 100% profile là nguyên nhân: các tùy chọn startup, biến môi trường, host hoặc lệnh gọi cũng có thể khác.

### 7.2. Không dựa vào profile cho script vận hành quan trọng

Giả sử một script automation cần module `Az.Accounts`, thư mục công cụ hoặc biến `APP_CONFIG`. Nếu những phụ thuộc đó chỉ được import/đặt trong **profile cá nhân**, script có thể chạy trên laptop nhưng thất bại trong CI:

```text
Laptop:
  Mở PowerShell → profile import module → chạy script → thành công

CI:
  pwsh -NoProfile -File job.ps1 → không có setup từ profile
                                   → lỗi phụ thuộc
```

Thiết kế tốt hơn là cho **script hoặc bootstrap đã kiểm soát** khai báo dependency, kiểm tra module/biến đầu vào và tạo lỗi có ý nghĩa nếu thiếu. Profile phục vụ người dùng; **hợp đồng script** không nên ẩn bên trong file khởi động cá nhân.

### 7.3. Remote session không giống local host

PowerShell remoting có thể dựng session/runspace trên máy xa bằng cơ chế riêng. Đừng mặc định profile CurrentUser của terminal local được sao chép hoặc thực thi trên server. Nếu remote job cần helper/module, dùng **session configuration, module import hoặc bước khởi tạo rõ ràng** theo chính sách triển khai.

**Quan trọng:** không tự chạy một chuỗi profile script không đáng tin trên máy xa chỉ để “đồng bộ cấu hình”, bởi đó là thực thi code với quyền của session.

## 8. Kiểm tra profile trước khi tạo hoặc sửa

Một chuỗi quan sát an toàn trong **PowerShell hiện tại**:

```powershell
# Xem runtime và host.
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name

# Xem các đường dẫn profile.
$PROFILE
$PROFILE.CurrentUserAllHosts

# Kiểm tra tồn tại file, không đọc hoặc chạy nội dung.
Test-Path -LiteralPath $PROFILE -PathType Leaf
Test-Path -LiteralPath $PROFILE.CurrentUserAllHosts -PathType Leaf
```

Nếu cần xem **nội dung** profile của chính mình, hãy mở file bằng editor đáng tin hoặc lệnh đọc tệp có chủ đích sau khi xác minh quyền/nguồn. **Đừng dot-source file chưa kiểm tra** chỉ để biết nó chứa gì.

### 8.1. Tạo profile CurrentUserCurrentHost một cách có kiểm soát

Ví dụ dưới đây minh họa **quy trình tạo file**, không phải bước bắt buộc phải thực thi trên máy này:

```powershell
$target = $PROFILE.CurrentUserCurrentHost
$parent = Split-Path -Parent $target

# Chỉ tạo thư mục nếu bạn chủ động quyết định cấu hình tài khoản này.
if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
    $null = New-Item -ItemType Directory -Path $parent -Force
}

# Không ghi đè file profile đang có.
if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
    $null = New-Item -ItemType File -Path $target
}

# Mở tệp bằng editor phù hợp chỉ sau khi đã xác minh đường dẫn.
```

**Cảnh báo:** đoạn code này thực sự **tạo thư mục và file** nếu bạn chạy. Chỉ dùng khi đã chọn đúng tài khoản/host và được phép. `-Force` ở lệnh tạo **directory** không thay đổi quy tắc bảo vệ mọi file bên trong; ví dụ không xóa hoặc ghi đè profile cũ. Với file đã tồn tại, cần xem quyền và backup trước khi chỉnh sửa.

### 8.2. Tạo AllUsers profile cần quyền và chính sách rõ

Các path dưới `$PSHOME` thường nằm ở vị trí cài đặt PowerShell, không phải nơi user thường có quyền ghi. Thay đổi file **AllUsers** có thể tác động **nhiều tài khoản**, làm hỏng terminal của đồng nghiệp hoặc gây lỗi startup khi runtime được nâng cấp.

Vì vậy:

1. Chỉ quản trị viên có thẩm quyền và quy trình thay đổi rõ mới sửa profile AllUsers.
2. Xác định runtime (`powershell.exe`/`pwsh`), host và đúng path từ `$PROFILE`.
3. Review code và quyền truy cập trước khi phân phối.
4. Có backup/rollback phù hợp.
5. Kiểm thử cả phiên bình thường, `-NoProfile` và những host bị ảnh hưởng.

Không khuyến nghị khởi chạy PowerShell bằng quyền Administrator chỉ để tạo một hàm cá nhân. Nhu cầu của người dùng riêng lẻ thường đặt ở **CurrentUser** hoặc một module trong vùng user.

## 9. Nạp lại profile trong một phiên đang chạy

Sau khi **đã xem và tin cậy file** profile, bạn có thể chọn nạp thủ công bằng dot-sourcing:

```powershell
# Chỉ chạy khi file thực sự tồn tại và đã được kiểm tra.
if (Test-Path -LiteralPath $PROFILE -PathType Leaf) {
    . $PROFILE
}
```

**Dấu chấm + khoảng trắng** ở đầu `. $PROFILE` là toán tử **dot-sourcing** trong PowerShell. Nó thực thi code **trong phạm vi hiện tại**, cho phép định nghĩa function/biến ảnh hưởng trực tiếp tới phiên đang dùng.

### 9.1. Nạp lại không tương đương khởi động phiên mới

Dot-source một file có thể:

- Khai báo lại function hoặc ghi đè alias.
- Import lại module, đăng ký handler hoặc thay biến môi trường.
- Thêm một đường dẫn **lần nữa** vào `PATH` nếu code không kiểm tra trùng.
- Ghi thêm log, tạo tài nguyên hoặc chạy tác vụ ngoài ý muốn.

Tức là **profile phải được viết có ý thức về idempotency** nếu người dùng thường nạp lại. Đừng coi `. $PROFILE` là lệnh vô hại khi chưa xem nội dung.

### 9.2. Một profile nạp muộn không tự thay lại thứ tự startup

Khi một phiên đã được khởi động, ` . $PROFILE` chỉ nạp file được chỉ định **tại thời điểm đó**, không tự chạy lại toàn bộ bốn profile theo thứ tự chính thức. Nếu muốn kiểm tra kết quả startup thực tế, cách tin cậy hơn là tạo **một phiên PowerShell mới** trong môi trường thử nghiệm đã kiểm soát.

Nếu một profile CurrentUserAllHosts đặt biến A và một profile CurrentUserCurrentHost ghi đè biến A, việc dot-source **chỉ** file AllHosts sau đó có thể cho kết quả khác với một lần startup thông thường. Đây là hành vi code, không phải lỗi của `$PROFILE`.

## 10. Thiết kế profile gọn, idempotent và ít tác dụng phụ

Một profile đáng bảo trì thường:

- Ngắn, có chú thích về lý do thiết lập.
- Chỉ định nghĩa helper, aliases nhỏ, setting tương tác phù hợp host.
- Chỉ import module khi có, có điều kiện và không làm khởi động thất bại nếu thiếu module tùy chọn.
- Không ghi stdout dữ liệu tùy tiện khi startup.
- Không chứa passwords, access tokens, khóa riêng hoặc lệnh tự động gửi secret ra mạng.
- Không tự động tạo/xóa/cập nhật file hay gọi deployment khi mở shell.
- Có thể nạp lại mà không tạo nhiều mục `PATH`, duplicate event handler hoặc hook.
- Có cách bỏ qua bằng `-NoProfile` để xử lý sự cố.

### 10.1. Mẫu profile ngắn với function thuần

```powershell
# Ví dụ nội dung đặt trong CurrentUserAllHosts profile nếu muốn.

function Get-PromptEnvironment {
    [pscustomobject]@{
        HostName  = $Host.Name
        PSEdition = $PSVersionTable.PSEdition
        PSVersion = $PSVersionTable.PSVersion.ToString()
        Location  = (Get-Location).Path
    }
}
```

Mẫu này **chỉ định nghĩa một function**; không in nội dung và không đổi filesystem khi nạp. Khi người dùng **chủ động gọi** `Get-PromptEnvironment`, nó trả đối tượng có cấu trúc trên success pipeline.

Đó thường là lựa chọn an toàn hơn việc đưa lệnh `Get-ChildItem` hay `Get-Process` vào cấp cao nhất của profile để tự in ngay mỗi lần mở terminal.

### 10.2. Tự kiểm tra tác dụng phụ

Hãy tự hỏi trước khi thêm mỗi dòng vào profile:

1. Dòng này có chạy **mọi lần khởi tạo phiên** không?
2. Nếu máy offline/module chưa cài, startup có bị chặn không?
3. Nếu profile được nạp lại **hai lần**, có thêm phần tử trùng, hook trùng hay tạo file không?
4. Nếu chạy trên host không có tương tác bàn phím, có báo lỗi không?
5. Nếu file ở phạm vi AllUsers, ảnh hưởng của nó tới tài khoản khác là gì?
6. Nếu người dùng gọi `pwsh -NoProfile`, script công việc có còn chạy được không?

Nếu câu trả lời chưa rõ, chuyển logic sang **function được gọi tường minh** hoặc một module thay vì tự chạy ở startup.

## 11. Thiết lập `PATH` trong profile: đúng nền tảng và không thêm trùng

Một nhu cầu phổ biến là thêm thư mục chứa công cụ cá nhân vào `PATH`, để từ terminal có thể gõ tên executable mà không cần nhập đường dẫn đầy đủ.

Trong PowerShell:

```powershell
$env:PATH
```

biểu thị PATH của **tiến trình PowerShell hiện tại**. Nếu bạn thay `$env:PATH` trong profile, tiến trình shell đang chạy và các tiến trình con được khởi tạo sau đó thường thấy giá trị mới. Thao tác này **không tự ghi cấu hình PATH vĩnh viễn của toàn hệ thống**.

### 11.1. Tránh ghép dấu `;` cứng trên mọi OS

Trên Windows, các phần tử `PATH` thông thường được ngăn cách bằng **`;`**; trên Unix-like OS thường dùng **`:`**. PowerShell 7+ chạy được trên cả hai, nên một profile chia sẻ giữa nền tảng không nên mặc định dùng:

```powershell
# KHÔNG portable sang Linux/macOS:
$env:PATH = $env:PATH + ';' + $HOME + '\bin'
```

Thay vào đó, PowerShell/.NET cung cấp:

```powershell
[System.IO.Path]::PathSeparator
```

để lấy ký tự phân cách của môi trường .NET hiện tại. Dùng `Join-Path` để tạo đường dẫn cũng tốt hơn việc nối chuỗi với backslash cố định.

### 11.2. Mẫu có kiểm tra thư mục và phần tử trùng

Đây là một **ví dụ có tác dụng thay đổi PATH của phiên nếu được chạy**; chỉ đặt vào profile của chính mình sau khi xác minh mục đích:

```powershell
$toolDirectory = Join-Path -Path $HOME -ChildPath 'bin'

if (Test-Path -LiteralPath $toolDirectory -PathType Container) {
    $separator = [System.IO.Path]::PathSeparator
    $entries = @(
        $env:PATH -split [regex]::Escape([string]$separator)
    )

    $comparison = if ([Environment]::OSVersion.Platform -eq
        [PlatformID]::Win32NT) {
        [StringComparison]::OrdinalIgnoreCase
    }
    else {
        [StringComparison]::Ordinal
    }

    $alreadyPresent = $false
    foreach ($entry in $entries) {
        if ([string]::Equals($entry, $toolDirectory, $comparison)) {
            $alreadyPresent = $true
            break
        }
    }

    if (-not $alreadyPresent) {
        if ([string]::IsNullOrEmpty($env:PATH)) {
            $env:PATH = $toolDirectory
        }
        else {
            $env:PATH = "$env:PATH$separator$toolDirectory"
        }
    }
}
```

Mẫu trên:

- Chỉ thực hiện khi **thư mục thực sự tồn tại**.
- Dùng dấu phân cách phù hợp nền tảng.
- So sánh **không phân biệt hoa/thường trên Windows**, còn nền tảng khác dùng so sánh phân biệt hoa/thường theo chính sách ví dụ.
- Không thêm **chuỗi đường dẫn giống hệt** lần thứ hai khi nạp lại.

Nó **chưa phải thuật toán chuẩn hóa PATH toàn diện**: đường dẫn có thể tương đương sau khi giải symlink, bỏ dấu phân cách cuối, đổi dạng tương đối/tuyệt đối hoặc mở rộng biến. Khi bảo trì môi trường sản xuất, cần xử lý các dạng tương đương đó theo yêu cầu thực tế. **Không xóa/ghi đè toàn bộ PATH** chỉ để loại một mục trùng.

### 11.3. Thứ tự PATH còn là vấn đề bảo mật

Nếu thư mục không đáng tin được đặt ở đầu `PATH`, tên lệnh gõ trong PowerShell có thể phân giải tới **một executable không như dự kiến**. Ngoài PATH, PowerShell còn có cơ chế phân giải **alias, function, cmdlet, script, executable** với những quy tắc riêng.

Để kiểm tra một tên lệnh mà không thực thi nó:

```powershell
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Nếu `git` không được cài, kết quả có thể rỗng. `Get-Command` cho thấy các ứng viên mà PowerShell tìm thấy trong phiên, không tự chứng minh tính tin cậy của binary. Hạn chế thêm thư mục chứa file do nhiều người có thể ghi vào đầu PATH của tài khoản có quyền cao.

## 12. Module, alias, function và PSReadLine nên đặt ở profile nào?

Profile có thể tùy chỉnh nhiều thành phần, nhưng mỗi loại có mức phụ thuộc **host** khác nhau.

| Tùy chỉnh | Phạm vi thường hợp lý | Lý do |
| --- | --- | --- |
| Function helper thuần PowerShell, không cần console | CurrentUserAllHosts | Dùng chung ở nhiều host phù hợp |
| Alias cá nhân chỉ đổi tên lệnh | CurrentUserAllHosts, nếu không xung đột | Không phụ thuộc giao diện console |
| Prompt nhiều màu, ký tự điều khiển terminal | CurrentUserCurrentHost | Có thể làm lỗi output trên host không tương thích |
| PSReadLine key bindings | CurrentUserCurrentHost cho host tương tác có PSReadLine | Không phải mọi host đều hỗ trợ line editor |
| Module quản trị chung được tổ chức hỗ trợ | Có thể AllUsers, qua quy trình quản trị | Ảnh hưởng nhiều tài khoản; cần chính sách |
| Module phục vụ đúng một dự án/CI | Script/bootstrap của dự án | Tránh phụ thuộc cấu hình user |
| Đường dẫn công cụ cá nhân | CurrentUserAllHosts nếu có kiểm tra | Không cần thay PATH toàn máy |

### 12.1. Module optional: kiểm tra trước khi nạp

Ví dụ **minh họa**, không cần đặt trực tiếp vào profile nếu không có nhu cầu:

```powershell
$moduleName = 'SomeOptionalModule'

if (Get-Module -ListAvailable -Name $moduleName) {
    Import-Module -Name $moduleName -ErrorAction Stop
}
```

`SomeOptionalModule` là placeholder, **không phải lời yêu cầu cài module**. Đoạn này cho phép bỏ qua khi module không được phát hiện, nhưng khi module **có sẵn mà import lỗi**, `-ErrorAction Stop` có thể gây lỗi startup. Với module thực tế, cần quyết định **nên fail rõ hay bỏ qua có chẩn đoán**, không nuốt mọi exception một cách vô điều kiện.

**Lưu ý:** `Get-Module -ListAvailable` có thể tìm trong nhiều vị trí module, còn `Import-Module` thực thi code của module theo cách PowerShell định nghĩa. Chỉ import **module đáng tin, phiên bản tương thích**, và không biến startup thành quá trình tải/cài package từ mạng.

### 12.2. PSReadLine chỉ dành cho host tương thích

Trong nhiều phiên PowerShell console, module **PSReadLine** cung cấp lịch sử, key bindings, autocomplete và chế độ chỉnh sửa dòng. Nhưng các host không tương tác, IDE hoặc phiên PowerShell embedded không nhất thiết dùng PSReadLine.

Ví dụ **phân nhánh theo điều kiện có sẵn**, chủ đích thay keymap nếu áp dụng:

```powershell
if ($Host.Name -eq 'ConsoleHost') {
    if (Get-Module -Name PSReadLine) {
        Set-PSReadLineOption -EditMode Emacs
    }
}
```

Mẫu trên **không tự import PSReadLine**; nếu module không được nạp thì bỏ qua. Trước khi dùng, kiểm tra cmdlet và phiên bản PSReadLine để bảo đảm `-EditMode Emacs` được hỗ trợ. Nếu host console trong môi trường tự động hóa không dùng PSReadLine, không ép load chỉ để có keymap.

Để quan sát, không thay cấu hình:

```powershell
Get-Module -Name PSReadLine
Get-Command -Name Get-PSReadLineOption -ErrorAction SilentlyContinue
```

Đừng đặt các phím Readline `bind -P` hoặc `set -o vi` của Bash vào PowerShell profile. PowerShell có cú pháp và cơ chế line editor khác.

### 12.3. Đừng đặt code in dữ liệu ở cấp cao nhất

**Ví dụ gây nhiễu:**

```powershell
# Nếu là nội dung profile, lệnh này in vào success pipeline lúc startup:
Get-ChildItem -LiteralPath $HOME
```

Lệnh trên có thể làm nội dung stdout khác mong đợi khi tiến trình PowerShell được dùng để chạy một lệnh/tác vụ. Ngoài ra, nó có thể gây chậm trên thư mục lớn hoặc tài nguyên mạng.

Tốt hơn là định nghĩa function:

```powershell
function Get-MyHomeItems {
    Get-ChildItem -LiteralPath $HOME
}
```

Chỉ khi người dùng gọi function, nó mới thực hiện công việc và xuất dữ liệu. **Chọn lazy execution thay vì tự chạy tại startup.**

## 13. Profile theo host: dùng `CurrentHost` và kiểm tra khả năng

Một kiểu phân chia hay gặp:

```text
CurrentUserAllHosts/profile.ps1
  └── Các function và config không phụ thuộc giao diện

CurrentUserCurrentHost/<host-name>_profile.ps1
  └── Prompt, key bindings, màu sắc, hành vi terminal riêng
```

Sơ đồ chỉ minh họa việc tách trách nhiệm; **tên file thực tế phải đọc từ `$PROFILE`**.

### 13.1. Mẫu cấu hình chỉ hoạt động khi có PSReadLine

```powershell
if (Get-Module -Name PSReadLine) {
    $command = Get-Command -Name Set-PSReadLineKeyHandler `
        -ErrorAction SilentlyContinue

    if ($null -ne $command) {
        # Ví dụ: dùng cmdlet để chỉnh key binding nếu thật sự cần.
        # Hãy xác minh tên function/key trong phiên PSReadLine hiện tại.
    }
}
```

Mẫu này **chỉ kiểm tra khả năng** và không thực sự thay keymap. Nó minh họa lý do một cấu hình host-specific nên có **capability detection**, không chỉ xem host name rồi giả định mọi module luôn tồn tại.

### 13.2. Tại sao prompt tùy chỉnh cần cẩn thận?

PowerShell có function đặc biệt tên `prompt`. Bạn có thể định nghĩa lại nó để thay nội dung dấu nhắc:

```powershell
function prompt {
    'PS ' + (Get-Location).Path + '> '
}
```

Nhưng một prompt function có thể được gọi **rất nhiều lần**, nên:

- Tránh gọi network, database hoặc thao tác filesystem nặng mỗi lần render.
- Tránh in stdout không chủ ý từ các cmdlet mà bạn chỉ dùng để kiểm tra.
- Đảm bảo xử lý đường dẫn dài, ký tự Unicode và màu sắc trên host phù hợp.
- Không giả định một terminal IDE có cùng quy tắc vẽ prompt với ConsoleHost.

Nếu cần prompt nâng cao, cân nhắc module được duy trì và tương thích với runtime/host; không nên thêm hàng trăm dòng prompt logic vào mọi profile.

### 13.3. Trong VS Code có hai trải nghiệm khác nhau

Người học thường thấy:

1. **Integrated terminal:** mở một tab terminal trong VS Code và chạy `pwsh`. Nó có thể giống ConsoleHost thông thường.
2. **PowerShell Integrated Console / extension host:** phiên do PowerShell extension điều khiển, có thể dùng host name và profile riêng.

Hai phiên trong cùng ứng dụng **không nhất thiết dùng cùng `$PROFILE.CurrentUserCurrentHost`**. Khi cấu hình không áp dụng, hãy chạy ngay trong **từng phiên**:

```powershell
"Host: $($Host.Name)"
"Profile: $($PROFILE.CurrentUserCurrentHost)"
"Runtime: $($PSVersionTable.PSVersion)"
```

Đoạn này chỉ hiển thị thông tin và không nạp hay sửa file.

## 14. Bảo mật: profile là code chạy với quyền của phiên

Một profile có thể được chạy tự động mỗi lần mở shell bằng quyền của tài khoản. Nếu profile bị sửa bởi một nguồn không tin cậy, nó có thể:

- Thay `PATH` để chạy công cụ giả mạo.
- Khai báo function/alias trùng tên `git`, `ssh`, `kubectl`...
- Đọc biến môi trường hoặc file chứa token rồi đưa ra nơi khác.
- Tự động kết nối mạng, tạo tệp hoặc sửa cấu hình.
- Làm lỗi quy trình quản trị và gây hiểu lầm khi debug.

**Đừng chạy profile tải từ diễn đàn hoặc repository chưa kiểm chứng** như một bước cài đặt đơn giản. Hãy đọc code và hiểu tác dụng phụ trước khi dùng.

### 14.1. Quyền filesystem và kiểm tra nguồn

Profile CurrentUser cần chỉ được người dùng và các chủ thể được phép sửa theo quyền filesystem của nền tảng. AllUsers profile thường nằm trong thư mục yêu cầu quyền quản trị.

Một số thông tin có thể quan sát:

```powershell
$path = $PROFILE.CurrentUserCurrentHost

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Item -LiteralPath $path |
        Select-Object FullName, Length, LastWriteTime
}
```

**Tồn tại và LastWriteTime không đủ để chứng minh file an toàn.** Khi cần audit, còn phải xem ACL/permissions, hash, chữ ký nếu quy trình hỗ trợ và nội dung code đã được review.

### 14.2. Execution policy không phải sandbox

Trên Windows, **execution policy** có thể giới hạn điều kiện tải/chạy profile, tùy phạm vi chính sách và nguồn file:

```powershell
Get-ExecutionPolicy -List
```

Các scope như `MachinePolicy`, `UserPolicy`, `Process`, `CurrentUser`, `LocalMachine` có mức ưu tiên riêng. Group Policy của tổ chức có thể áp chính sách cao hơn lựa chọn cá nhân.

**Không khuyến nghị tắt hoặc bypass execution policy** chỉ để profile chạy được. Hãy xem thông báo lỗi, nguồn file, chữ ký và chính sách của tổ chức. Execution policy **không phải ranh giới bảo mật toàn diện** và trên nền tảng không phải Windows có ngữ nghĩa khác; kiểm soát file và phân quyền vẫn là nền tảng.

### 14.3. Không để secrets trong profile

**Không nên:**

```powershell
# Ví dụ PHẢN DIỆN: không lưu token thật trong profile.
$env:API_TOKEN = 'hard-coded-secret'
```

Một bí mật được hardcode có thể bị lộ qua backup, đồng bộ hóa, quyền đọc file, lịch sử Git, màn hình hoặc cách chương trình con dùng environment. Profile cá nhân có thể được backup/sync ngoài ý muốn.

Ưu tiên **credential manager, vault, managed identity** hoặc cơ chế truyền secret được công bố bởi hệ thống, không echo hoặc in token ra log. Nếu cần biến môi trường, hãy xác định rõ lifecycle và nguồn giá trị an toàn.

### 14.4. “AllUsers” không đồng nghĩa cấu hình dùng chung được tin cậy

AllUsers profile có phạm vi ảnh hưởng lớn hơn. Nếu mọi người có quyền sửa nó, đó là nguy cơ can thiệp vào phiên người khác. Nếu file bị sửa mà không qua code review, nó có thể gây lỗi cùng lúc cho nhiều nhân viên.

Quy trình triển khai tốt thường quản lý AllUsers profiles bằng **phân quyền hệ thống, review, kiểm thử và rollback**, không cho mọi user ghi trực tiếp.

## 15. Profile phải hỗ trợ quản trị sự cố, không che lỗi

Một lỗi profile có thể xuất hiện trước khi prompt sẵn sàng. Những tình huống phổ biến:

- Module không tồn tại hoặc import lỗi.
- Syntax error trong `.ps1`.
- Execution policy hoặc ACL chặn chạy.
- Script gọi `Set-PSReadLineOption` trên host không có PSReadLine.
- Profile dùng `$IsWindows` trong **Windows PowerShell 5.1**, nơi biến đó không mặc nhiên có như PowerShell 7+.
- File profile chạy lệnh cần network khi máy offline.
- File path CurrentUser sai do Documents redirect hoặc đang ở runtime khác.
- Một profile AllUsers/CurrentHost ghi đè function/alias của user.
- Logic nạp lại khiến PATH chứa nhiều entry trùng hoặc hook bị đăng ký lặp.

### 15.1. Checklist chẩn đoán nhanh

1. **Ghi nhận thông báo lỗi** đúng như PowerShell hiển thị, không xóa file vội.
2. **Xác nhận executable/runtime**: `powershell.exe` hay `pwsh`; phiên bản nào?
3. **Xác nhận host** bằng `$Host.Name` và in đủ bốn `$PROFILE` paths.
4. **Kiểm tra file tồn tại và quyền** bằng `Test-Path`.
5. **So sánh phiên bình thường với `-NoProfile`** trong một tiến trình mới.
6. **Đọc code từ nguồn đáng tin**, kiểm tra syntax trước khi nạp lại.
7. **Kiểm tra module/host-dependent commands**, loại startup side effects không cần thiết.
8. Nếu cần rollback, **phục hồi phiên bản đã được review**, không tùy tiện xóa các profile chia sẻ của hệ thống.

### 15.2. Kiểm tra cú pháp file mà không thực thi nội dung

PowerShell có parser API, có thể dùng trong phiên đang chạy để phân tích file profile **đã xác minh nguồn**:

```powershell
$path = $PROFILE.CurrentUserCurrentHost

if (Test-Path -LiteralPath $path -PathType Leaf) {
    $tokens = $null
    $parseErrors = $null

    $null = [System.Management.Automation.Language.Parser]::ParseFile(
        $path,
        [ref]$tokens,
        [ref]$parseErrors
    )

    $parseErrors |
        Select-Object Message, Extent
}
```

`ParseFile` **phân tích cú pháp chứ không chạy công việc của profile**. Nó có thể giúp phát hiện lỗi syntax, nhưng **không phát hiện được** thiếu module, sai quyền, lệnh gọi mạng, sai host, dữ liệu nhạy cảm hoặc side effects khi thực thi.

### 15.3. Nếu profile hỏng đến mức không mở được prompt

Một cách an toàn là **mở phiên mới bỏ qua profile** bằng executable đúng runtime:

```powershell
pwsh -NoProfile
```

Nếu máy chỉ có Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile
```

Sau đó, **quan sát đường dẫn profile của runtime cần sửa**, backup file đã xác minh và dùng editor tin cậy để chỉnh. Không giả định `-NoProfile` làm mất `$PROFILE`; nó chỉ **bỏ qua việc nạp profile** khi khởi tạo phiên đó.

## 16. Thiết kế một cấu trúc profile cho người dùng làm việc trên nhiều host

Giả sử một người dùng làm việc với:

- Windows PowerShell 5.1 cho công việc cũ.
- PowerShell 7+ để tự động hóa đa nền tảng.
- Terminal console và PowerShell Integrated Console trong VS Code.
- Một số CI jobs chỉ nhận script, không nên nhận tùy chỉnh cá nhân.

Thay vì sao chép mọi cài đặt vào tất cả profile, có thể chia trách nhiệm như sau:

```text
PowerShell 7+ (ví dụ)
CurrentUserAllHosts
  profile.ps1
    ├── Function helper không phụ thuộc host
    ├── Tùy chỉnh PATH cá nhân có điều kiện
    └── Không in kết quả khi startup

CurrentUserCurrentHost / ConsoleHost
  Microsoft.PowerShell_profile.ps1
    ├── PSReadLine bindings nếu module đang hoạt động
    └── Prompt cho terminal hỗ trợ

CurrentUserCurrentHost / VS Code host
  <host-specific-profile>.ps1
    └── Cấu hình riêng cho host đó, nếu thật sự cần

CI script
  job.ps1
    ├── Khai báo dependency rõ
    ├── Validate input
    ├── Không dựa vào CurrentUser profile
    └── Stdout/stderr và exit status đã công bố
```

Tên `<host-specific-profile>` là **placeholder**. File chính xác được xác định bằng `$PROFILE.CurrentUserCurrentHost` trong host thực tế, không tự dựa vào cấu trúc ví dụ.

### 16.1. Mẫu CurrentUserAllHosts chỉ khai báo helper

```powershell
# Mẫu profile dành cho user, không tự thực thi công việc.

function Test-CommandAvailable {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    $null -ne (Get-Command -Name $Name -ErrorAction SilentlyContinue)
}

function Get-SessionInfo {
    [pscustomobject]@{
        PowerShellVersion = $PSVersionTable.PSVersion.ToString()
        Edition           = $PSVersionTable.PSEdition
        Host              = $Host.Name
        CurrentDirectory  = (Get-Location).Path
    }
}
```

Hai function này chỉ có tác dụng khi người dùng chủ động gọi. Chúng không gọi mạng, tạo file hay ghi dữ liệu ở cấp cao nhất của profile.

`Test-CommandAvailable` kiểm tra **khả năng phân giải tên lệnh** trong phiên hiện tại, không bảo đảm executable hay module đó thực sự hoạt động ở runtime đích, không chứng minh nguồn code an toàn.

### 16.2. Mẫu CurrentUserCurrentHost cho console có PSReadLine

```powershell
# Chỉ xét PSReadLine khi đây là ConsoleHost.
if ($Host.Name -eq 'ConsoleHost') {
    $readLine = Get-Module -Name PSReadLine

    if ($null -ne $readLine) {
        # Chọn theo nhu cầu của user; đây là thay đổi phiên.
        Set-PSReadLineOption -EditMode Emacs
    }
}
```

Nếu code này được đặt vào profile khác trong nhiều host, các host không tương thích sẽ bỏ qua nhánh. Nhưng vẫn cần biết `Set-PSReadLineOption` có hỗ trợ `-EditMode` trong **phiên bản module** hiện có hay không.

### 16.3. Vì sao không nên dot-source bừa bãi từ file AllHosts?

Một số người đặt vào profile CurrentHost:

```powershell
. $PROFILE.CurrentUserAllHosts
```

Điều này trông như cách tái sử dụng code, nhưng **trong một startup PowerShell bình thường, CurrentUserAllHosts đã được nạp trước CurrentUserCurrentHost** nếu file tồn tại và được phép. Dot-source lại ở CurrentHost có thể khiến hàm, PATH changes, module hooks hoặc side effects chạy **hai lần**.

Nếu muốn logic dùng chung ngoài profile, tốt hơn là **một module** được nạp rõ ràng; nếu cần nạp tệp phụ, có thể sử dụng kiểm tra một lần (guard) và xác định thứ tự, nhưng đừng mặc định đặt `. $PROFILE.CurrentUserAllHosts` vào mọi file CurrentHost.

### 16.4. Profile là công cụ hỗ trợ người dùng, không phải tiền điều kiện của production

Trong môi trường tự động hóa, một lệnh phải có khả năng chạy với **phụ thuộc được khai báo rõ**. CI runner, service account hoặc remote host có thể không sở hữu profile giống workstation.

Ví dụ một script nên tự kiểm tra dependency:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Không tìm thấy tệp đầu vào: $InputPath"
}

# Logic xử lý tệp được đặt sau validate, không phụ thuộc profile user.
```

Đây là **ví dụ template**, không yêu cầu đọc hay ghi file thật. Nó minh họa việc xác thực input và xác định hợp đồng script rõ hơn là tin vào một alias/function chỉ được tạo trong terminal cá nhân.

## 17. Kiểm thử profile trước khi đưa vào sử dụng

Một chương trình startup là **một phần của môi trường vận hành**, nên nên kiểm thử với các ca xác định thay vì chỉ “mở PowerShell thấy không lỗi”.

### 17.1. Lập ma trận runtime và host

| Ca kiểm thử | Runtime/host | Điều cần xác nhận |
| --- | --- | --- |
| Console bình thường | PowerShell 7+ ConsoleHost | Những profile phù hợp được nạp đúng thứ tự |
| Không profile | `pwsh -NoProfile` | Script chính không phụ thuộc helper trong profile |
| Windows PowerShell | `powershell.exe` 5.1 | Không dùng nhầm thư mục `PowerShell` của PS7 |
| VS Code Integrated Console | Host thực tế của extension | File CurrentHost đúng theo `$PROFILE` |
| VS Code integrated terminal | `pwsh` hoặc `powershell.exe` trong terminal | Không đánh đồng với extension host |
| Linux/macOS | PowerShell phiên bản được hỗ trợ | PATH separator, casing và vị trí profile phù hợp |
| Không có module tùy chọn | Host thử nghiệm | Profile vẫn có thể khởi động không lỗi nghiêm trọng |
| PATH đã có entry | Nạp profile lần hai | Không sinh thêm chuỗi entry trùng |
| Không có kết nối mạng | Phiên offline | Startup không treo vì cập nhật/download không cần thiết |
| CI/job/script | Launcher đã chuẩn hóa | Kết quả ổn định khi bỏ qua profile cá nhân |

Mỗi ca cần được đánh giá **trên runtime thực có trong hệ thống**. Nếu chỉ có Windows PowerShell 5.1 thì không thể kết luận tương thích PowerShell 7/macOS/Linux bằng một lần chạy trên 5.1.

### 17.2. Mẫu kiểm tra chỉ đọc ở phiên hiện tại

```powershell
[pscustomobject]@{
    Version     = $PSVersionTable.PSVersion.ToString()
    Edition     = $PSVersionTable.PSEdition
    Host        = $Host.Name
    ProfilePath = $PROFILE.CurrentUserCurrentHost
    ProfileFile = Test-Path -LiteralPath $PROFILE.CurrentUserCurrentHost `
        -PathType Leaf
}
```

Mẫu này xuất **một đối tượng** vào pipeline, không nạp lại file. Có thể dùng nó trong PowerShell console, VS Code Integrated Console và một phiên `-NoProfile` để so sánh; tuy nhiên việc file tồn tại không xác nhận file đã chạy.

### 17.3. Đo khởi động chậm có kiểm soát

Nếu nghi profile làm PowerShell mở chậm, hãy so sánh **những lần khởi động phiên mới** trong cùng môi trường thay vì đo mỗi một lần:

```powershell
# Chỉ minh họa cấu trúc đo, đòi hỏi pwsh đã được cài.
Measure-Command {
    & pwsh -NoLogo -NoProfile -Command '$PSVersionTable.PSVersion'
}

Measure-Command {
    & pwsh -NoLogo -Command '$PSVersionTable.PSVersion'
}
```

Ví dụ trên tạo **hai tiến trình PowerShell mới** và có thể in version vào output trong bước đo tùy cách xử lý pipeline. Không làm điều này trong profile ở mỗi lần startup. Muốn so sánh công bằng, cần chạy nhiều lần và xét cache, antivirus, cold start, phiên bản runtime, tải module và tài nguyên máy.

**Đừng kết luận chỉ từ một số đo** rằng profile là nguyên nhân: bước khởi động runtime, file system và modules cũng tác động đáng kể.

### 17.4. Kiểm thử nạp lại và trạng thái sau hai lần

Nếu chọn dot-source một profile đã tin cậy trong môi trường thử:

1. Ghi nhận PATH/aliases/functions trước khi nạp.
2. Nạp lần thứ nhất, xem thay đổi dự kiến.
3. Nạp lần thứ hai và xác minh **không có entry `PATH` trùng, handler trùng, log thừa**.
4. Xác minh function đúng phiên bản mong muốn, không che lệnh quan trọng.
5. Xác minh việc mở **phiên mới bình thường** có kết quả giống thứ tự profile thực tế.

Đừng thử bằng cách nạp lại profile AllUsers chưa được review hoặc bằng lệnh `Remove-Item` xóa cấu hình thật. Nếu cần cô lập, dùng một tài khoản/VM/container test được phép và file profile tạo riêng trong phạm vi đó.

## 18. Bảng chẩn đoán: cấu hình không áp dụng hoặc gây lỗi

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra an toàn |
| --- | --- | --- |
| `$PROFILE` có đường dẫn nhưng file chưa có | Path được công bố dù profile chưa được tạo | `Test-Path -LiteralPath $PROFILE -PathType Leaf` |
| Function có trong PS5.1 nhưng mất ở PS7 | Hai runtime có **thư mục profile khác nhau** | Xem `$PSVersionTable` và `$PROFILE.CurrentUserAllHosts` ở từng runtime |
| Profile không áp dụng trong VS Code | Extension host có `CurrentHost` khác console | Xem `$Host.Name`, `$PROFILE.CurrentUserCurrentHost` ở đúng phiên |
| Integrated terminal VS Code khác Integrated Console | Hai kiểu host/terminal, có thể khác runtime | Kiểm tra runtime và host thật, không so sánh tên ứng dụng |
| Đổi file profile nhưng phiên hiện tại không đổi | Profile thường được nạp lúc startup | Tạo phiên mới hoặc nạp file đã review có kiểm soát |
| Nạp lại làm `PATH` tăng độ dài | Append vào PATH mỗi lần không kiểm tra trùng | Viết logic idempotent; không xóa toàn bộ PATH |
| Startup phát output ngoài ý muốn | Cmdlet in stdout ở cấp cao nhất của profile | Chuyển logic vào function chỉ gọi khi cần |
| Mở PowerShell rất chậm | Import module nặng, kết nối mạng, prompt logic | So sánh với `-NoProfile`, đo nhiều lần |
| Execution policy chặn profile | Policy, chữ ký hoặc nguồn file không phù hợp | `Get-ExecutionPolicy -List`; theo chính sách hệ thống |
| AllUsers profile lỗi ở nhiều tài khoản | Code hoặc dependency phạm vi toàn máy | Báo người quản trị, rollback theo quy trình |
| PSReadLine command không tồn tại | Module chưa nạp hoặc host không hỗ trợ | `Get-Module PSReadLine`, kiểm tra host |
| Script chạy trong terminal nhưng lỗi ở CI | Phụ thuộc helper/biến chỉ có trong profile cá nhân | Khai báo dependency trong script CI |
| Remote session thiếu helper | Remote runspace không nạp profile giống local | Dùng session configuration hoặc bootstrap rõ |
| `$IsWindows` gây lỗi trong PS5.1 strict mode | Không mặc định có biến như PowerShell 7+ | Dùng kiểm tra OS tương thích runtime |
| File `.ps1` bị lỗi cú pháp | Dấu nháy, ngoặc hoặc cú pháp mới không được hỗ trợ | PowerShell Parser trước khi dot-source |
| `PATH` trên Linux chứa dấu `;` | Ghép PATH theo quy ước Windows | `[IO.Path]::PathSeparator` và `Join-Path` |
| Prompt không đúng trong host IDE | Terminal rendering hoặc logic prompt không tương thích | Giới hạn host-specific, capability check |
| Alias/function che lệnh ngoài | Tên trùng từ profile hoặc module | `Get-Command -All NAME`, đặt tên rõ |
| Profile không được tải với `-NoProfile` | **Đúng hành vi tùy chọn** | Script không nên phụ thuộc profile |
| Bốn file cùng sửa một giá trị | Thứ tự thực thi từ rộng tới hẹp | Kiểm tra đúng bốn file theo scope |

### 18.1. Quy trình sáu bước khi hai host cho kết quả khác nhau

1. **Ghi runtime:** `$PSVersionTable.PSVersion`, `.PSEdition`.
2. **Ghi host:** `$Host.Name`, xác định console, extension hay embedded host.
3. **Đối chiếu bốn đường dẫn:** các thuộc tính `$PROFILE`, kiểm tra file tồn tại.
4. **Kiểm tra thứ tự và nội dung đáng tin:** AllUsersAllHosts → AllUsersCurrentHost → CurrentUserAllHosts → CurrentUserCurrentHost.
5. **Thử một phiên mới với `-NoProfile`** và so sánh hành vi.
6. **Sửa có kiểm soát:** backup, code review, syntax check, test idempotency, rollback nếu cần.

### 18.2. Những quan sát chưa đủ để kết luận

- **File tồn tại** không chứng minh đã được nạp.
- **`$PROFILE` có giá trị** không chứng minh code trong file là an toàn.
- **Function đang có** có thể đến từ module, profile, script dot-sourced hoặc session bootstrap.
- **`-NoProfile` chạy được** gợi ý lỗi liên quan startup nhưng không tự xác định file nào.
- **Host name giống nhau** không chứng minh runtime, policy, quyền và environment cũng giống.

## 19. Bài tập thực hành có lời giải

### Bài 1 — Chọn phạm vi cho helper cá nhân

Bạn muốn function `Get-SessionInfo` khả dụng trong nhiều PowerShell host của **cùng tài khoản**, không phụ thuộc PSReadLine.

**Đáp án:** Cân nhắc `$PROFILE.CurrentUserAllHosts` trong runtime phù hợp. Dùng function thuần không chạy công việc khi nạp. Nếu helper còn dùng trong CI, đóng gói thành module hoặc bootstrap rõ thay vì phụ thuộc profile user.

### Bài 2 — Bốn file được nạp theo thứ tự nào?

Giả sử cả bốn profile đều tồn tại và được host cho phép nạp.

**Đáp án:**

```text
1. AllUsersAllHosts
2. AllUsersCurrentHost
3. CurrentUserAllHosts
4. CurrentUserCurrentHost
```

File cuối cùng có thể ghi đè giá trị do file trước đặt, nhưng không có cơ chế “tự xóa toàn bộ cấu hình cũ”.

### Bài 3 — `$PROFILE` trỏ tới scope nào khi dùng như chuỗi?

```powershell
$PROFILE
```

**Đáp án:** Thông thường là **CurrentUserCurrentHost** của PowerShell host hiện tại. Các thuộc tính như `.CurrentUserAllHosts` cung cấp đường dẫn khác. `$PROFILE` có giá trị không có nghĩa file tồn tại hoặc đã chạy.

### Bài 4 — ConsoleHost có giống Windows Terminal?

**Câu hỏi:** Mở `pwsh` trong Windows Terminal có nhất thiết tạo PowerShell host tên `Windows Terminal` không?

**Đáp án:** Không. Windows Terminal là terminal emulator; `pwsh` chạy trong nó thường là **ConsoleHost**. Kiểm tra `$Host.Name` thay vì đoán từ tên ứng dụng hiển thị.

### Bài 5 — VS Code có thể sử dụng hai profile CurrentHost?

**Đáp án:** Có. Integrated terminal chạy `pwsh` có thể là ConsoleHost, còn PowerShell extension Integrated Console có thể dùng host riêng. Xem `$Host.Name` và `$PROFILE.CurrentUserCurrentHost` **trong từng phiên**.

### Bài 6 — Vì sao sửa WindowsPowerShell profile không tác động PS7?

**Tình huống:** Bạn chỉnh `Documents\WindowsPowerShell\profile.ps1`, nhưng một phiên `pwsh` mới không có function vừa thêm.

**Đáp án:** Windows PowerShell 5.1 và PowerShell 7+ thường dùng hai cây CurrentUser profile khác nhau: `WindowsPowerShell` và `PowerShell`. Xem `$PROFILE.CurrentUserAllHosts` của từng runtime; không tự copy code chưa kiểm tra tương thích.

### Bài 7 — File nào phù hợp cho PSReadLine keymap?

**Đáp án:** Thường là **CurrentUserCurrentHost** của host tương tác thực sự có PSReadLine, kèm điều kiện kiểm tra module/cmdlet. Không đặt vô điều kiện trong AllUsersAllHosts rồi giả định mọi host có cùng line editor.

### Bài 8 — Script chạy trong CI có nên cần profile người dùng?

**Đáp án:** Không nên. Script automation cần khai báo dependency, biến đầu vào và module một cách tường minh, có thể chạy với `pwsh -NoProfile`. Profile user là tùy chỉnh tương tác, không phải môi trường triển khai tái hiện được.

### Bài 9 — `-NoProfile` có xóa file profile không?

```powershell
pwsh -NoProfile
```

**Đáp án:** Không. Nó yêu cầu tiến trình mới **bỏ qua việc nạp profile**, không xóa hoặc ghi file. Biến `$PROFILE` vẫn có thể cho biết các đường dẫn profile dự kiến.

### Bài 10 — Tại sao `Test-Path` trả False có thể hoàn toàn bình thường?

```powershell
Test-Path -LiteralPath $PROFILE -PathType Leaf
```

**Đáp án:** `$PROFILE` thường có đường dẫn ngay cả khi chưa từng tạo file. Không có profile là trạng thái hợp lệ, không cần tạo đủ bốn file cho mỗi host.

### Bài 11 — Kiểm tra bốn profile mà không tạo file

**Yêu cầu:** Viết lệnh PowerShell kiểm tra file của bốn scope có tồn tại không.

**Đáp án gợi ý:**

```powershell
@(
    $PROFILE.AllUsersAllHosts
    $PROFILE.AllUsersCurrentHost
    $PROFILE.CurrentUserAllHosts
    $PROFILE.CurrentUserCurrentHost
) | ForEach-Object {
    [pscustomobject]@{
        Path   = $_
        Exists = Test-Path -LiteralPath $_ -PathType Leaf
    }
}
```

Đoạn này **chỉ kiểm tra**; `Exists = True` không bảo đảm file đã nạp hoặc đáng tin.

### Bài 12 — Đặt `PATH` theo nền tảng

Một profile chạy cả Windows/Linux dùng:

```powershell
$env:PATH += ';' + $HOME + '\bin'
```

**Câu hỏi:** Có những lỗi gì?

**Đáp án:** Dấu `;` và backslash được viết cứng theo Windows, trên Linux/macOS có thể sai; nạp lại có thể thêm đường dẫn trùng; không kiểm tra thư mục tồn tại. Dùng `Join-Path`, `[IO.Path]::PathSeparator`, kiểm tra `Test-Path` và membership trong PATH trước khi thêm.

### Bài 13 — Vì sao profile nạp hai lần làm PATH khác?

```powershell
$env:PATH = "$env:PATH;$HOME\bin"
```

**Đáp án:** Mỗi lần dot-source dòng này lại **append** một entry, có thể làm chuỗi PATH dài ra. Dùng kiểm tra trùng và dấu phân cách OS; không dùng `Set-Content` hoặc ghi vĩnh viễn PATH toàn máy chỉ để sửa vấn đề phiên.

### Bài 14 — AllUsersAllHosts và CurrentUserCurrentHost cùng đặt một biến

Giả sử:

```powershell
# AllUsersAllHosts:
$global:DemoTheme = 'dark'

# CurrentUserCurrentHost:
$global:DemoTheme = 'light'
```

**Đáp án:** Trong startup chuẩn khi cả hai đều chạy, giá trị cuối cùng thường là `'light'` vì profile CurrentUserCurrentHost được nạp sau. Nhưng một profile thứ ba hoặc module khác có thể thay biến, nên cần xem toàn bộ code thực tế.

### Bài 15 — File profile báo lỗi do module chưa cài

```powershell
Import-Module -Name SomeOptionalModule -ErrorAction Stop
```

**Đáp án:** Nếu module chưa cài, startup có thể phát lỗi. Đầu tiên xác định module có thực sự cần cho **mọi phiên** hay không. Nếu chỉ là helper tùy chọn, kiểm tra `Get-Module -ListAvailable`, import có chủ đích và báo chẩn đoán phù hợp; không tự tải module từ mạng trong mọi lần startup.

### Bài 16 — Execution policy chặn profile

**Yêu cầu:** Nêu cách kiểm tra trước khi sửa policy.

**Đáp án:** Dùng `Get-ExecutionPolicy -List`, xem thông báo lỗi, nguồn/độ tin cậy của file, chữ ký và policy của tổ chức. Không tự khuyên `Bypass` hay nâng quyền chỉ để ép profile chạy. Execution policy không thay thế ACL và đánh giá code.

### Bài 17 — Tại sao không dot-source file từ mạng?

```powershell
. ./downloaded-profile.ps1
```

**Đáp án:** Dot-source **thực thi code** với quyền phiên hiện tại và cho code ảnh hưởng scope đang dùng. Nếu chưa xem nguồn, quyền và nội dung, file có thể sửa PATH, đọc secrets, gọi mạng hoặc thay module. Chỉ nạp code đáng tin đã được review.

### Bài 18 — Vì sao thêm `. $PROFILE.CurrentUserAllHosts` vào CurrentHost dễ bị lặp?

**Đáp án:** Trong startup bình thường, `CurrentUserAllHosts` đã được nạp **trước** `CurrentUserCurrentHost` nếu hợp lệ. Dot-source lại từ CurrentHost khiến logic ở AllHosts có thể chạy thêm lần nữa, làm lặp PATH entries, event handlers hoặc side effects. Thay vì thế, dùng module/function được tổ chức rõ.

### Bài 19 — Parser check khác execution test ở đâu?

```powershell
$tokens = $null
$errors = $null

$null = [System.Management.Automation.Language.Parser]::ParseInput(
    'function Test-Demo { "ok" }',
    [ref]$tokens,
    [ref]$errors
)
```

**Đáp án:** Parser chỉ xác minh khả năng đọc cú pháp. Nó **không thực thi function**, không kiểm tra module thực sự tồn tại, file có quyền, network có sẵn hay code có side effects nguy hiểm. Cần kết hợp syntax check với thực hành trên môi trường cô lập.

### Bài 20 — Làm gì khi mở PowerShell bình thường rất chậm?

**Đáp án:** Trước tiên xác minh runtime và host. So sánh những lần mở phiên mới có/không có `-NoProfile`; kiểm tra các profile đang tồn tại, module import, network calls và prompt function. Đo nhiều lần để giảm nhiễu cold start. Review và sửa **đúng file, đúng scope**, backup/rollback thay vì xóa bừa tất cả file startup.

## 20. Ghi nhớ

- **PowerShell profile là script khởi tạo phiên**, không phải tệp dữ liệu vô hại. Nó có thể thay biến, PATH, function, alias, module, stream và hành vi startup.
- **Có bốn phạm vi:** AllUsersAllHosts, AllUsersCurrentHost, CurrentUserAllHosts, CurrentUserCurrentHost. Khi được nạp bình thường, thứ tự từ rộng đến hẹp và scope cuối có cơ hội ghi đè kết quả trước.
- **`$PROFILE` dùng như chuỗi thường là CurrentUserCurrentHost**, đồng thời có thuộc tính cho cả bốn đường dẫn. Đường dẫn có giá trị **không chứng minh file tồn tại hoặc đã chạy**.
- **PowerShell host khác terminal emulator.** Windows Terminal thường chạy ConsoleHost; VS Code Integrated Console có thể có host riêng. Xem `$Host.Name`, không đoán từ tên cửa sổ.
- **Windows PowerShell 5.1 và PowerShell 7+ thường dùng các thư mục profile khác nhau**, lần lượt `WindowsPowerShell` và `PowerShell` trên Windows. Unix-like OS có đường dẫn khác; luôn hỏi `$PROFILE`.
- **Profile cho người dùng, không phải dependency ẩn của script.** CI, service, remote session và automation nên khai báo dependency rõ, có thể dùng `-NoProfile` để kiểm thử.
- **Thay đổi PATH/module cần có điều kiện và idempotent.** Dùng `Join-Path`, dấu phân cách theo OS, tránh entry trùng và không import module tải từ nguồn không tin.
- **Cấu hình PSReadLine, prompt, key bindings cần xét host.** Chỉ bật khi capability/runtime hỗ trợ; không ép các host không tương tác dùng tính năng console.
- **`-NoProfile` là công cụ chẩn đoán không xóa file**. Khi startup lỗi, kiểm tra đường dẫn, policy, syntax, module, quyền và tác dụng phụ; không bypass execution policy như một mẹo sửa lỗi mặc định.
- **Chỉ tạo, sửa hoặc dot-source profile đã được review và được phép.** Phạm vi AllUsers ảnh hưởng nhiều tài khoản; không lưu secrets trong profile và phải có kế hoạch backup/rollback.
