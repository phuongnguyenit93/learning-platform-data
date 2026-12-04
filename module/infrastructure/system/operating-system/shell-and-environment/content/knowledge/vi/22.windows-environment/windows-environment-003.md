# Phân biệt thay đổi phiên hiện tại và lưu cấu hình lâu dài

Một người dùng mở PowerShell, chạy `$env:APP_HOME = 'C:\Tools\App'` và thấy ứng dụng hoạt động. Sau khi đóng terminal, mở lại cửa sổ khác thì giá trị biến biến mất. Người khác chạy `setx APP_HOME C:\Tools\App`, thấy thông báo thành công nhưng gõ `$env:APP_HOME` trong **chính cửa sổ PowerShell đang mở** lại không thấy thay đổi. Cả hai hiện tượng đều hợp lý nếu phân biệt **môi trường của tiến trình hiện tại** và **cấu hình môi trường được lưu để tạo các tiến trình trong tương lai**.

Bài thuộc chương **Môi trường Windows** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, PATH, quoting, biến môi trường, luồng dữ liệu, script, tiến trình và khác biệt giữa Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Bài học tập trung vào Windows, nhưng sử dụng PowerShell và Command Prompt (CMD) để chỉ ra ba phạm vi: **Process**, **User** và **Machine**. Những phạm vi này liên quan với nhau chứ **không phải một kho biến duy nhất được tất cả ứng dụng đọc trực tiếp ở mọi thời điểm**.

**Sau bài này, bạn có thể:**

- Giải thích vì sao một thay đổi biến môi trường chỉ có hiệu lực trong terminal hiện tại và các tiến trình con khởi chạy từ nó.
- Phân biệt biến môi trường ở phạm vi **Process**, cấu hình lâu dài cho **User** và cho **Machine**.
- Sử dụng `$env:NAME`, `[Environment]::SetEnvironmentVariable(...)`, `set` và `setx` đúng mục đích.
- Đọc và so sánh giá trị biến theo từng phạm vi thay vì dựa vào kết quả một lệnh `echo`.
- Hiểu vì sao lưu biến User/Machine không tự cập nhật môi trường của process đã chạy.
- Biết khi nào cần mở một shell mới, khởi động lại terminal host, đăng xuất/đăng nhập hoặc restart service.
- Thay đổi `PATH` thận trọng, không vô tình ghi đè cấu hình dùng chung hoặc làm mất những directory có sẵn.
- Phân biệt cấu hình biến môi trường lâu dài với **PowerShell profile**, CMD AutoRun và startup files của Bash.
- Thực hành các phép thử **chỉ ở Process scope** trước khi cân nhắc ghi cấu hình lâu dài.
- Chẩn đoán tình huống “terminal thấy nhưng IDE/service/CI không thấy” với quy trình có thể kiểm chứng.

## 1. Ba phạm vi môi trường quan trọng trên Windows

| Phạm vi | Nơi trạng thái được quản lý | Thời điểm thường có hiệu lực | Tính lâu dài |
| --- | --- | --- | --- |
| **Process** | Environment block của một tiến trình | Ngay khi chính process cập nhật và khi nó khởi chạy process con sau đó | Mất khi process kết thúc |
| **User** | Cấu hình environment cho tài khoản Windows | Với **tiến trình tương lai** được tạo từ môi trường đã cập nhật phù hợp | Lưu qua các lần mở shell/đăng nhập |
| **Machine** | Cấu hình environment cấp máy | Với **tiến trình tương lai** sau khi môi trường được cập nhật phù hợp | Lưu cấp hệ thống; thường cần quyền quản trị để sửa |

Các biến được cài ở User/Machine **không phải vùng nhớ chung mà process hiện tại luôn tra cứu lại**. Windows tạo một môi trường cho process khi process khởi chạy. Từ đó, process có thể thay đổi bản môi trường của chính nó mà không làm sửa process cha hoặc process khác.

### 1.1. Hình dung bằng sơ đồ

~~~text
Cấu hình tồn tại lâu dài:
 User environment ───┐
                     ├──> tạo environment phù hợp khi đăng nhập /
 Machine environment ┘     khi host nhận cập nhật
                              |
                              v
                     Explorer / Terminal / IDE (process cha)
                              |
                    sao chép environment khi tạo child
                              |
                  +-----------+------------+
                  |                        |
             PowerShell A               PowerShell B
                  |
          sửa $env:APP_MODE
                  |
                  +----> Child C khởi chạy sau thay đổi
                         có thể thừa hưởng giá trị mới
~~~

Thay đổi `$env:APP_MODE` trong PowerShell A **không quay ngược** sửa Explorer và không tự truyền ngang tới PowerShell B vốn đã chạy.

### 1.2. “Lâu dài” không nghĩa “đồng bộ tức thì”

Ghi một biến ở User hoặc Machine scope có nghĩa cấu hình được lưu để cơ chế tạo environment sử dụng về sau. Nó **không phát phép gán vào mọi tiến trình đang tồn tại**. Một chương trình có thể chỉ đọc biến môi trường lúc khởi động, nên ngay cả khi môi trường process bị sửa qua API, ứng dụng cũng chưa chắc đọc lại.

**Quy tắc dễ nhớ:** thay đổi ở Process là **trực tiếp tại tiến trình đang chạy**; thay đổi ở User/Machine là **cấu hình cho những lần tạo môi trường sau**.

## 2. Environment block và cơ chế kế thừa

Khi Windows tạo một process, process thường nhận **bản sao môi trường** do bên tạo process cung cấp. Phần lớn chương trình khởi chạy child sử dụng environment hiện tại của parent, nhưng một số launcher/service API có thể truyền **môi trường tùy chỉnh**.

~~~text
Parent environment tại thời điểm tạo child:
APP_MODE=development
APP_DATA=C:\Data\A
          |
          v
Child được tạo với bản sao:
APP_MODE=development
APP_DATA=C:\Data\A
~~~

Sau khi child được tạo, parent đổi `APP_MODE` thành `production` thì child **không tự thay đổi**. Ngược lại, child đổi biến của mình cũng không đẩy giá trị đó trở về parent.

### 2.1. Thử nghiệm trong PowerShell, chỉ thay đổi Process

~~~powershell
$env:DEMO_SCOPE = 'parent-before'

# Lệnh này đọc giá trị ở ngay process hiện tại.
"Parent: $env:DEMO_SCOPE"

# Nếu có một PowerShell child được tạo ở bước kế tiếp,
# child thường thừa hưởng giá trị tại thời điểm khởi chạy.
$env:DEMO_SCOPE = 'parent-after'

"Parent now: $env:DEMO_SCOPE"
~~~

Không có thao tác lưu lâu dài trong ví dụ này. Khi session PowerShell đó kết thúc, thay đổi **không biến thành cấu hình User/Machine**.

### 2.2. Tạo terminal mới không phải lúc nào cũng là parent mới

Một tab mới trong Windows Terminal hoặc cửa sổ lệnh do IDE tạo ra có thể được tạo bởi **host process đã chạy từ trước**, còn đang giữ environment cũ. Vì vậy, sau khi thay đổi User PATH, mở “tab mới” chưa chắc đủ; có thể cần đóng rồi mở lại ứng dụng terminal/IDE hoặc khởi động lại launcher liên quan.

Không đổ lỗi cho PowerShell khi nguồn thật là **process cha vẫn có môi trường cũ**.

## 3. PowerShell: thay đổi cho phiên hiện tại bằng $env:

PowerShell sử dụng environment provider với cú pháp `$env:NAME`:

~~~powershell
# Chỉ tác động environment của PowerShell process hiện tại.
$env:DEMO_SCOPE = 'temporary-value'

# Đọc giá trị.
$env:DEMO_SCOPE

# Quan sát một biến khác nếu có.
$env:TEMP
~~~

Tên variable trên Windows thông thường được xử lý **không phân biệt hoa/thường**:

~~~powershell
$env:DEMO_SCOPE = 'testing'

$env:demo_scope
$env:Demo_Scope
~~~

Hai biểu thức sau đọc cùng biến trên Windows. Trên hệ Unix-like, environment thường phân biệt hoa/thường; đừng bê giả định Windows sang Bash/Linux.

### 3.1. Thay đổi $env:PATH trong process hiện tại

~~~powershell
# Minh họa: chỉ dùng với thư mục tin cậy đã kiểm tra.
$trustedDirectory = 'C:\Tools\MyApp\bin'

# Giá trị PATH mới chỉ nằm ở process hiện tại và child sau đó.
$env:Path = "$trustedDirectory;$env:Path"
~~~

Trên Windows, PATH list thông thường phân cách bằng `;`. Cách nối ví dụ có thể thêm directory trùng nếu chạy lặp, và có thể thay đổi thứ tự ưu tiên tìm executable. **Đừng dùng trực tiếp ở máy thật nếu chưa kiểm tra directory, nội dung PATH và hậu quả về an ninh.**

### 3.2. Xóa giá trị ở Process không xóa User/Machine

~~~powershell
# Chỉ minh họa tác động tại scope hiện tại:
$env:DEMO_SCOPE = $null
~~~

Phép gán này có các khác biệt tinh tế theo PowerShell version khi phân biệt biến **không tồn tại** và biến có **giá trị rỗng**. Trong PowerShell 7.5 trở lên, gán chuỗi rỗng có thể giữ biến tồn tại với giá trị rỗng; các phiên bản trước có cách xử lý khác. Khi cần đảm bảo kết quả trên nhiều phiên bản, kiểm tra hành vi của runtime đích và phân biệt `Get-Item Env:NAME` với giá trị đọc thông thường.

Dù biến Process bị xóa, cấu hình User/Machine được lưu trước đó vẫn có thể còn; chúng **không bị xóa chỉ bởi lệnh này**.

### 3.3. Hiển thị environment provider

~~~powershell
# Chỉ đọc giá trị cụ thể, tránh dump toàn bộ secrets.
Get-Item -Path Env:DEMO_SCOPE -ErrorAction SilentlyContinue

# Quan sát provider nói chung.
Get-PSDrive Env
~~~

`Env:` là PowerShell provider/drive, không phải thư mục ổ đĩa vật lý. Không dùng `Set-Location Env:` rồi nghĩ đó là cách vào một thư mục Windows chứa các biến registry.

## 4. CMD: lệnh set thay đổi chỉ Command Prompt hiện tại

Trong `cmd.exe`, lệnh `set` quản lý biến environment của **process CMD hiện tại**:

~~~bat
@echo off
set "DEMO_SCOPE=temporary-value"
echo %DEMO_SCOPE%
~~~

Cú pháp `set "NAME=value"` hữu ích vì dấu nháy nằm ngoài biểu thức gán, giúp tránh vô tình nhận khoảng trắng cuối dòng thành một phần giá trị.

### 4.1. Xóa biến ở CMD hiện tại

~~~bat
set "DEMO_SCOPE="
~~~

Lệnh này xóa giá trị khỏi environment của CMD process hiện tại theo hành vi `set`, **không xóa cấu hình lâu dài** đã lưu ở User/Machine registry.

### 4.2. CMD không dùng cú pháp PowerShell

| Việc cần làm | CMD | PowerShell |
| --- | --- | --- |
| Gán Process variable | `set "NAME=value"` | `$env:NAME = 'value'` |
| Đọc biến | `echo %NAME%` | `$env:NAME` |
| Dùng biến làm pathname | `"%NAME%\file.txt"` | `Join-Path $env:NAME 'file.txt'` |
| Xóa biến Process | `set "NAME="` | Xóa trong `Env:` hoặc gán `$null` theo runtime |

Nếu gõ `set APP_MODE=...` trong một **CMD process con**, PowerShell cha không tự nhận biến đó. Nếu gõ `$env:APP_MODE=...` trong PowerShell, cửa sổ CMD đã mở từ trước cũng không tự cập nhật.

## 5. PowerShell .NET API: chọn rõ Process, User hoặc Machine

PowerShell có thể gọi `System.Environment`:

~~~powershell
# Đọc từ ba scope; chỉ quan sát.
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_SCOPE', 'Machine')
~~~

Trên Windows, các overload này giúp quan sát **ba nguồn khác nhau**. Dùng chúng để phân biệt “process đang thấy gì” với “registry đã lưu gì”, thay vì chỉ quan sát `$env:DEMO_SCOPE`.

### 5.1. Cập nhật chỉ Process qua .NET

~~~powershell
[Environment]::SetEnvironmentVariable(
    'DEMO_SCOPE',
    'process-only',
    'Process'
)

$env:DEMO_SCOPE
~~~

`Process` trong API .NET là phạm vi process hiện tại. Giá trị chỉ được các child kế thừa theo đường khởi chạy tương ứng; nó **không trở thành biến User/Machine lâu dài**.

### 5.2. Cập nhật User scope

Đây là lệnh **có ghi cấu hình lâu dài**; không cần chạy trong bài tập cơ bản:

~~~powershell
# MINH HỌA, KHÔNG TỰ ĐỘNG CHẠY:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_CONFIG',
#     'C:\Users\Example\MyApp\config',
#     'User'
# )
~~~

Trên Windows, API này ghi cấu hình environment cấp tài khoản. Khi thành công, giá trị có thể được thấy ở những process mới có environment được tạo/refreshed thích hợp. **Nó không tự sửa `$env:MYAPP_CONFIG` trong PowerShell đang thực thi lệnh.**

### 5.3. Cập nhật Machine scope

~~~powershell
# MINH HỌA, KHÔNG TỰ ĐỘNG CHẠY:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_CONFIG',
#     'C:\ProgramData\MyApp\config',
#     'Machine'
# )
~~~

Ghi Machine environment thường yêu cầu quyền quản trị và ảnh hưởng đến nhiều tài khoản/ứng dụng. Đây là tác vụ cấu hình hệ thống, không phải workaround cho việc một cửa sổ terminal hiện tại thiếu PATH.

**Không sử dụng quyền Administrator chỉ để thử một bài về Process scope.**

## 6. User và Machine được lưu ở đâu?

Trên Windows, nhiều environment variables lâu dài được lưu trong registry. Những vị trí thường thấy:

| Phạm vi | Vị trí thường gặp |
| --- | --- |
| User | `HKEY_CURRENT_USER\Environment` |
| Machine | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` |

Không phải mọi giá trị môi trường của mọi chương trình chỉ đến từ hai nhánh này. Process còn có thể nhận biến do launcher, service, session logon, policy, app hoặc container/CI cung cấp. Một số giá trị đặc biệt cũng được Windows tạo hoặc xử lý theo cơ chế riêng.

### 6.1. Không sửa registry trực tiếp khi đã có giao diện an toàn hơn

PowerShell/.NET API và giao diện **Environment Variables** của Windows thường là lựa chọn dễ kiểm tra hơn thao tác thủ công với registry. Sửa sai loại registry value, PATH hoặc entry hệ thống có thể làm các process mới không tìm được command quan trọng.

Nếu phải quản lý registry ở quy mô triển khai, hãy dùng công cụ cấu hình phù hợp, thay đổi có kiểm soát, backup và quy trình rollback.

### 6.2. Không đọc HKCU của tài khoản khác bằng cách suy đoán

`HKEY_CURRENT_USER` phản ánh hive của **tài khoản/ngữ cảnh bảo mật đang chạy process**, không nhất thiết là account mà người dùng đang nhìn trong desktop. Khi chạy script với account service, tác vụ scheduled hoặc quyền khác, User environment có thể là **của tài khoản đó**, không phải của desktop user.
## 7. CMD: setx lưu cho lần sau, không thay đổi cửa sổ hiện tại

Windows cung cấp lệnh `setx` để ghi environment variable lâu dài:

~~~bat
rem CHỈ MINH HỌA - lệnh này ghi cấu hình User:
rem setx MYAPP_MODE development

rem CHỈ MINH HỌA - /M ghi cấu hình Machine,
rem thường cần quyền Administrator:
rem setx /M MYAPP_MODE production
~~~

So sánh với `set`:

| Câu lệnh CMD | Phạm vi ảnh hưởng chính | CMD đang chạy thấy ngay? | Lưu sau khi đóng terminal? |
| --- | --- | --- | --- |
| `set "MYAPP_MODE=dev"` | Process hiện tại | Có | Không |
| `setx MYAPP_MODE dev` | User persistence | **Không tự cập nhật** | Có, cho những môi trường process được tạo/phục hồi thích hợp |
| `setx /M MYAPP_MODE prod` | Machine persistence | **Không tự cập nhật** | Có, nếu ghi được bằng quyền phù hợp |

Một ví dụ về cách **dễ hiểu nhầm**:

~~~bat
rem Ví dụ lý thuyết, không chạy nếu chưa muốn lưu biến User.
setx DEMO_PERSIST "saved"

rem CMD này có thể vẫn thấy giá trị cũ hoặc chưa có biến:
echo %DEMO_PERSIST%
~~~

`setx` ghi cấu hình lâu dài, nhưng không sửa environment block của CMD process đang chạy lệnh. Để thấy giá trị ở process hiện tại, dùng `set` hoặc khởi chạy một shell từ **nguồn environment đã được cập nhật**.

### 7.1. setx không thích hợp để sửa PATH tùy tiện

**Không dùng** một lệnh như sau để thêm PATH theo kiểu đoán chừng:

~~~bat
rem KHÔNG KHUYẾN NGHỊ:
rem setx PATH "%PATH%;C:\Tools\MyApp\bin"
~~~

Các nguy cơ:

- `%PATH%` thường là **PATH đã kết hợp** từ nhiều nguồn, thậm chí có các giá trị Process-only; ghi nó trở lại User PATH sẽ trộn lẫn các scope.
- `setx` có thể **mở rộng các tham chiếu biến** trong giá trị được ghi, khiến `%SystemRoot%` hoặc `%JAVA_HOME%` bị thay bằng pathname cụ thể.
- `setx` có **giới hạn xử lý độ dài giá trị** tùy phiên bản/công cụ; có rủi ro PATH dài bị cắt hoặc thay đổi ngoài ý muốn.
- Chạy nhiều lần tạo directory trùng và tăng độ dài PATH.
- Thay đổi không cập nhật CMD/PowerShell đang mở, khiến người vận hành lặp lại lệnh vì tưởng chưa có hiệu lực.

Khi sửa PATH lâu dài, đọc đúng **User PATH hoặc Machine PATH riêng biệt**, chuẩn bị giá trị mới, xác minh không mất các entry cũ, chọn công cụ và quyền ghi phù hợp.

### 7.2. setx không dùng để “kiểm tra cho nhanh”

Vì `setx` thực sự ghi cấu hình registry, nó không phải công cụ quan sát. Bài thực hành cơ bản nên dùng `set` hoặc PowerShell `$env:` để tránh làm thay đổi các lần đăng nhập sau.

## 8. Giao diện Environment Variables của Windows

Windows có giao diện chỉnh sửa environment variables lâu dài, thường truy cập qua tìm kiếm hệ thống “Edit environment variables for your account” hoặc **System Properties → Advanced → Environment Variables**. Tên màn hình có thể khác theo phiên bản Windows.

Giao diện thường phân hai nhóm:

- **User variables:** cấu hình dành cho tài khoản người dùng liên quan.
- **System variables:** cấu hình cấp máy cho process trong những điều kiện tương ứng.

Chọn đúng phạm vi trước khi sửa. Cấu hình cho một ứng dụng cá nhân thường không cần thay đổi Machine variables.

### 8.1. PATH dạng danh sách dễ kiểm tra hơn

Trình chỉnh sửa PATH hiện đại thường trình bày các entry thành từng dòng. Khi thay đổi:

1. Xác định cần User PATH hay Machine PATH.
2. Ghi nhận giá trị cũ để có phương án rollback.
3. Chỉ thêm đúng thư mục chứa **executable tin cậy**, không phải tên file `.exe`.
4. Không xóa các entry hệ thống chưa biết chức năng.
5. Kiểm tra trùng lặp, đường dẫn rỗng, thư mục không tồn tại hoặc có quyền ghi không an toàn.
6. Xác nhận rồi thử bằng **process mới từ môi trường đã cập nhật**.
7. Nếu chương trình khác lỗi, phục hồi cấu hình đã lưu.

Không cần dùng quyền Administrator để thay User variables của tài khoản đang hoạt động khi cơ chế cho phép; với System/Machine variables thường cần elevation.

### 8.2. Giao diện đã lưu không nghĩa mọi chương trình đang mở thay đổi

Kể cả khi hộp thoại hiển thị giá trị mới, PowerShell, CMD, IDE hoặc service **đang chạy** có thể còn environment block cũ. Một số host phản ứng với thông báo thay đổi, nhưng **không có cam kết mọi process tự cập nhật**.

## 9. WM_SETTINGCHANGE và giới hạn phát tán cập nhật

Windows có cơ chế thông báo như `WM_SETTINGCHANGE` để các ứng dụng quan tâm biết cấu hình hệ thống/user đã thay đổi. Một số công cụ và giao diện cấu hình có thể phát thông báo này sau khi ghi môi trường.

Nhưng đây **không phải lệnh ghi đè environment block của tất cả process**:

~~~text
User/Machine configuration thay đổi
                 |
                 v
       Có thể phát thông báo
                 |
        +--------+--------+
        |                 |
 Process A xử lý      Process B bỏ qua
 thông báo            hoặc không hỗ trợ
        |                 |
 Có thể làm mới       Giữ môi trường cũ
 việc tạo child
~~~

Một chương trình muốn nhận giá trị mới có thể đọc lại cấu hình hoặc xây environment mới cho child. Rất nhiều chương trình **không làm vậy**.

### 9.1. Explorer, Windows Terminal và IDE

Explorer có thể phản ứng với thông báo để các process tạo sau đó từ Explorer nhận cấu hình mới. Tuy nhiên hành vi thực tế phụ thuộc Windows version, launcher và môi trường đăng nhập.

Windows Terminal, IDE hoặc shell host đã mở từ trước có thể tạo tab/terminal mới từ **host process đang giữ môi trường cũ**. Vì vậy mở tab mới không luôn có tác dụng; có thể phải đóng/mở lại host phù hợp.

### 9.2. Khi nào cần logoff hoặc restart service?

- Chỉ thay Process scope: **không cần** đăng xuất để process hiện tại dùng giá trị.
- Ghi User/Machine scope: một **process mới từ nguồn environment cập nhật** thường đủ.
- Parent còn môi trường cũ: cân nhắc restart **ứng dụng cha/launcher**.
- Service đã chạy: cần cập nhật cấu hình service hoặc **restart service** theo quy trình.
- Một số tình huống liên quan login/session/policy có thể cần **logoff/logon**.
- Đừng hứa “luôn phải restart cả máy”; cũng đừng hứa “mở tab mới chắc chắn đủ”.

## 10. PATH trên Windows: ba phạm vi có thể có giá trị khác

`Path` là biến environment dùng để tìm executable. Trên Windows, PATH của process thường được xây từ cấu hình Machine và User, sau đó launcher hoặc ứng dụng có thể sửa thêm.

~~~powershell
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')
$userPath    = [Environment]::GetEnvironmentVariable('Path', 'User')
$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')

# Chỉ in độ dài, không dump toàn bộ đường dẫn.
"Process length: $(([string]$processPath).Length)"
"User length: $(([string]$userPath).Length)"
"Machine length: $(([string]$machinePath).Length)"
~~~

Nếu biến không tồn tại thì API có thể trả `$null`. Cast sang `[string]` trong ví dụ chỉ giúp hiển thị độ dài; khi kiểm tra **unset khác empty**, phải giữ phân biệt `$null` với chuỗi rỗng.

### 10.1. Không ghi Process PATH trở lại User PATH

Process PATH thường là kết quả **tổng hợp nhiều nguồn và chỉnh sửa của parent**. Nó không giống nguyên giá trị riêng `User Path` hay `Machine Path`.

~~~text
Process PATH không đơn giản bằng User PATH
Process PATH không đơn giản bằng Machine PATH
~~~

Windows thường kết hợp Machine PATH và User PATH khi xây môi trường người dùng, nhưng giá trị cuối có thể khác do launcher. Không dùng toàn bộ `$env:Path` để ghi đè User PATH, vì điều đó dễ nhập nhằng nguồn và lặp/mất entry.

### 10.2. Chỉ quan sát, không thay PATH

~~~powershell
# Những entry process đang thấy trên Windows.
$env:Path -split ';'

# Lệnh được PowerShell giải quyết từ đâu?
Get-Command git -ErrorAction SilentlyContinue

# Chỉ tìm executable native trùng tên.
Get-Command git -All -CommandType Application -ErrorAction SilentlyContinue
~~~

`Get-Command` có thể thấy alias/function/cmdlet khi không lọc CommandType. Để xác minh đúng executable, kiểm tra `-CommandType Application` và pathname thực.

### 10.3. Service và CI không dùng PATH của desktop user theo mặc định

Một service hoặc CI job có thể chạy dưới account khác hoặc được launcher truyền environment riêng. Nó không tự lấy User PATH của tài khoản đang nhìn trong GUI. Với dependency thiết yếu, xác định executable path và version bằng cách có thể tái lập trong **ngữ cảnh chạy thật**.
## 11. Khi User và Machine cùng có một tên biến

Giả sử Windows lưu hai giá trị:

~~~text
Machine: MYAPP_MODE=shared
User:    MYAPP_MODE=personal
~~~

Trong môi trường người dùng thông thường, giá trị **User** của một biến thông thường có thể được ưu tiên hơn giá trị Machine cùng tên khi xây environment. `Path` là trường hợp được xử lý khác, thường liên quan việc **kết hợp** các thành phần từ Machine và User.

Không nên vì thế tự viết một hàm ghép tất cả biến User/Machine bằng một quy tắc đơn giản: Windows có biến đặc biệt, quá trình expansion, môi trường do launcher truyền và policy mà cách xây environment có thể khác.

### 11.1. Xác minh ba nguồn thay vì đoán

~~~powershell
$names = @('MYAPP_MODE', 'TEMP', 'Path')

foreach ($name in $names) {
    $processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
    $userValue = [Environment]::GetEnvironmentVariable($name, 'User')
    $machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

    [pscustomobject]@{
        Name          = $name
        ProcessIsSet  = $null -ne $processValue
        UserIsSet     = $null -ne $userValue
        MachineIsSet  = $null -ne $machineValue
    }
}
~~~

Ví dụ chỉ hiển thị **sự tồn tại**, không ghi giá trị có thể chứa secret ra màn hình. Nếu cần phân tích PATH thật, hãy làm trong log được kiểm soát và lọc những entry nhạy cảm theo chính sách.

### 11.2. User scope không nhất thiết là người dùng desktop

Một scheduled task, Windows service hoặc process chạy bằng `Run as different user` có thể được khởi tạo dưới account khác. Khi đó `User` environment được xác định theo **ngữ cảnh account và cách logon/launcher tải environment**; không được gán mọi biến trong `HKCU` của desktop account cho service account.

## 12. Một process mới có thể vẫn nhận giá trị cũ

Đây là điểm rất dễ nhầm:

~~~text
T0: Explorer/IDE/Terminal host bắt đầu, đọc environment E0
T1: Người dùng lưu User variable mới E1
T2: Host process ở T0 vẫn đang chạy với E0
T3: Host khởi chạy một shell con -> có thể truyền E0
T4: Người dùng thấy shell "mới" nhưng variable vẫn cũ
~~~

Điều cần thay đổi là **nguồn environment mà shell con nhận**, không nhất thiết file cấu hình trên đĩa.

### 12.1. Cách phân biệt “tab mới” và “host mới”

- Đóng tab rồi mở tab trong **cùng Windows Terminal process**: có thể vẫn kế thừa environment cũ từ host.
- Đóng hẳn host rồi mở ứng dụng lại từ Explorer đã cập nhật: có cơ hội nhận environment mới.
- Mở shell từ một IDE chưa restart: có thể vẫn dùng environment IDE giữ từ trước.
- Dùng command tạo child với một environment block tùy chỉnh: kết quả có thể **không giống Explorer**, dù cùng user account.

Không dùng lời hứa cứng rằng mọi host tuân theo cùng một quy tắc cập nhật tự động; kiểm tra trên đúng app/OS.

### 12.2. Đọc registry không giống biến của process

Nếu:

~~~powershell
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

trả `production`, nhưng:

~~~powershell
$env:MYAPP_MODE
~~~

vẫn là `development`, điều đó **không mâu thuẫn**. Giá trị được lưu cho User scope có thể khác môi trường đã được process hiện tại nhận và chỉnh sửa.

## 13. PowerShell profile không phải User environment registry

PowerShell có **profile scripts**, thường là tệp `.ps1` được chạy khi một session PowerShell bắt đầu theo host và tùy chọn profile.

~~~powershell
# Chỉ quan sát các path:
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Một profile có thể gán:

~~~powershell
# Chỉ minh họa nội dung profile.
# $env:MYAPP_MODE = 'profile-session'
~~~

Khi profile được thực thi, phép gán này thường **chỉ sửa environment của PowerShell process đang chạy**. Nó **không giống ghi giá trị User/Machine vào registry** bằng `SetEnvironmentVariable(..., 'User')`.

### 13.1. Tại sao mở PowerShell mới thấy còn CMD không thấy?

Nếu giá trị chỉ được gán trong PowerShell profile:

- PowerShell session mới có chạy profile có thể nhận giá trị.
- CMD mới **không chạy PowerShell profile**, nên không tự được gán giá trị đó.
- PowerShell chạy với `-NoProfile` có thể **không nhận gán từ profile**.
- Các script chạy trong một PowerShell child mới có profile hay không còn phụ thuộc invocation.

Một giá trị “tồn tại qua nhiều lần mở PowerShell” **không chứng minh** nó đã được lưu ở User environment registry.

### 13.2. CMD AutoRun cũng không là User environment registry

CMD có thể được cấu hình để thực thi lệnh khởi động (AutoRun) trong một số hoàn cảnh. Lệnh `cmd /d` bỏ qua AutoRun khi phù hợp. Nếu AutoRun gọi `set NAME=value`, môi trường CMD có thể thay đổi khi mở CMD, nhưng đó là **startup code của CMD**, không tự chứng minh có biến User/Machine lâu dài.

Đừng dùng các cơ chế startup shell để che đi việc ứng dụng/service thiếu một biến cấu hình cần có hợp đồng rõ.

## 14. Tương tác giữa PowerShell, CMD, Bash và WSL

Các shell sử dụng **cú pháp khác nhau** để đọc và sửa environment của process chúng quản lý:

| Môi trường | Gán Process variable | Đọc biến | Lưu Windows User/Machine trực tiếp? |
| --- | --- | --- | --- |
| PowerShell trên Windows | `$env:MYAPP_MODE = 'dev'` | `$env:MYAPP_MODE` | Có qua API/công cụ Windows, nếu được phép |
| CMD | `set "MYAPP_MODE=dev"` | `%MYAPP_MODE%` | Có qua `setx` hoặc giao diện Windows |
| Bash trên Linux | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Không dùng Windows registry scopes |
| Bash trong WSL | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Không tự đồng nhất với Windows User/Machine environment |
| Git Bash/MSYS | `export MYAPP_MODE=dev` | `$MYAPP_MODE` | Có cơ chế tương tác Windows riêng; không suy cú pháp giống PowerShell |

Bash trong WSL là process Linux trong môi trường WSL, nên biến môi trường và PATH bên trong nó không **tự động** phản ánh mọi thay đổi Windows User/Machine theo cùng cơ chế mà CMD/PowerShell native sử dụng. WSL có các cơ chế interoperablity/cấu hình environment riêng, chẳng hạn `WSLENV` trong ngữ cảnh phù hợp.

### 14.1. Đừng dịch dấu phân cách PATH máy móc

Trên Windows, PATH dùng dấu `;`. Trong Bash/Linux/WSL, PATH thường dùng dấu `:`. Một chuỗi PATH Windows như:

~~~text
C:\Windows\System32;C:\Tools\MyApp\bin
~~~

không thể được copy nguyên xi vào Bash Linux rồi mong nó có cùng danh sách executable. Các đường dẫn cũng có cấu trúc khác (`C:\...` so với `/mnt/c/...` trong một số cấu hình WSL).

### 14.2. Tiến trình chạy từ PowerShell có thể kế thừa environment

Nếu PowerShell đặt:

~~~powershell
$env:MYAPP_MODE = 'windows-shell'
~~~

rồi khởi chạy một CMD child sau đó, CMD có thể nhận giá trị này vì **kế thừa environment khi tạo process**. Điều này không phải vì CMD đọc PowerShell profile hay PowerShell ghi registry.

## 15. Thử nghiệm an toàn: đổi Process, quan sát trong child, phục hồi

Mục tiêu của lab là thấy **Process change và child inheritance** mà **không ghi User/Machine configuration**, không cần Administrator.

Chạy trong PowerShell trên Windows:

~~~powershell
# Dùng một tên biến riêng cho lab.
$name = 'MYAPP_SCOPE_DEMO'

$hadVariable = Test-Path "Env:$name"
$oldValue = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    # Chỉ thay đổi PowerShell process hiện tại.
    $env:MYAPP_SCOPE_DEMO = 'created-in-parent'
    "Parent sees: $env:MYAPP_SCOPE_DEMO"

    # Chọn executable PowerShell đang có trên Windows.
    $executableName = if ($PSVersionTable.PSEdition -eq 'Core') {
        'pwsh.exe'
    }
    else {
        'powershell.exe'
    }

    $childExe = Join-Path $PSHOME $executableName

    # Process con mới đọc snapshot từ parent.
    & $childExe -NoProfile -Command '$env:MYAPP_SCOPE_DEMO'

    # Parent vẫn thấy giá trị mình đặt.
    "Parent after child: $env:MYAPP_SCOPE_DEMO"
}
finally {
    # Phục hồi đúng trạng thái đã quan sát, không xóa cấu hình User.
    if ($hadVariable) {
        [Environment]::SetEnvironmentVariable($name, $oldValue, 'Process')
    }
    else {
        Remove-Item -Path "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

**Kết quả dự kiến:** parent và child in `created-in-parent`. Nếu executable child không tồn tại ở vị trí dự kiến trên một phiên bản/cách đóng gói đặc biệt, lab nên báo lỗi chứ **không cố cài/ghi đè gì**.

### 15.1. Vì sao dùng try/finally?

Nếu việc tạo child phát sinh lỗi, khối `finally` vẫn có cơ hội phục hồi **environment process** của buổi thử. Điều này chỉ áp dụng khi PowerShell process còn có thể tiếp tục xử lý; không phải transaction bảo đảm khi host bị terminate cưỡng bức.

### 15.2. Kiểm tra User scope trước và sau lab

~~~powershell
# Chỉ đọc: cùng tên biến ở User scope (nếu có).
[Environment]::GetEnvironmentVariable('MYAPP_SCOPE_DEMO', 'User')
~~~

Lab không gọi API ghi `User` hoặc `Machine`, nên không làm thay đổi hai cấu hình lâu dài đó. Nếu có một giá trị User trùng tên từ trước, nó có thể vẫn tồn tại sau lab, dù Process variable đã được phục hồi.

### 15.3. Lab thứ hai: CMD process-only

Trong một CMD riêng:

~~~bat
@echo off
set "MYAPP_SCOPE_DEMO=cmd-only"
echo Parent CMD: %MYAPP_SCOPE_DEMO%

cmd /d /c set MYAPP_SCOPE_DEMO
~~~

Trong lệnh con, `set MYAPP_SCOPE_DEMO` liệt kê biến bắt đầu bằng tên đó mà không cần dùng cú pháp `%NAME%` xuyên qua hai lớp CMD. Điều này tránh lỗi **mở rộng biến quá sớm** ở CMD cha. Lab chỉ thay đổi environment của CMD đang chạy và child, không dùng `setx` hay ghi registry.
## 16. Khi nào cần lưu cấu hình lâu dài?

Trước khi ghi environment User/Machine, xác định:

1. **Ai cần biến?** Chỉ task, một tài khoản hay mọi tài khoản/service?
2. **Có cần tồn tại qua phiên mới?** Nếu không, Process scope là đủ.
3. **Có chứa secret?** Ưu tiên secret store thay vì User/Machine registry.
4. **Có trùng tên?** Kiểm tra cả Process, User và Machine.
5. **Process nào cần restart?** Launcher, terminal host, IDE hay service?
6. **Làm sao rollback?** Biết giá trị cũ, kể cả trường hợp biến không tồn tại.
7. **Ai có quyền ghi?** User scope và Machine scope có yêu cầu quyền khác nhau.

| Trường hợp | Phạm vi thường phù hợp | Lý do |
| --- | --- | --- |
| Build một lần | Process | Không ảnh hưởng lần chạy khác |
| Script trong terminal hiện tại | `$env:NAME` / CMD `set` | Hiệu lực trực tiếp |
| Ứng dụng cá nhân cần giá trị ổn định | User hoặc file config ứng dụng | Giữ qua phiên |
| Cấu hình chung cho nhiều user | Machine hoặc system configuration | Quản lý tập trung; cần kiểm soát quyền |
| Windows service | Service manager/environment riêng | Không dựa vào user shell |
| CI credential | Secret manager/CI injection | Tránh lưu secret rộng |
| PowerShell prompt/alias | PowerShell profile | Chỉ mang tính tương tác |

**Chọn phạm vi hẹp nhất đáp ứng yêu cầu.**

### 16.1. Ví dụ ghi User configuration (chỉ tham khảo)

~~~powershell
# CẢNH BÁO: Các dòng dưới thay đổi cấu hình User lâu dài nếu bỏ comment.
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_DATA',
#     'C:\Users\Example\AppData\Local\MyApp',
#     'User'
# )
~~~

Sau khi ghi thật, phải **kiểm tra User scope** và kiểm tra riêng **process tương lai** được tạo từ môi trường đã cập nhật. Hai phép kiểm tra không tương đương.

### 16.2. Xóa giá trị User cũng là thay đổi lâu dài

~~~powershell
# Không chạy nếu chưa xác định ownership và muốn xóa biến:
# [Environment]::SetEnvironmentVariable('MYAPP_DATA', $null, 'User')
~~~

Truyền `$null` với User/Machine target trong Windows API tương ứng thường dùng để xóa cấu hình ở scope đó. Xóa User variable không tự xóa Machine variable trùng tên; các process đã chạy vẫn có thể tiếp tục dùng giá trị cũ.

## 17. Muốn hiệu lực ngay và lâu dài phải xét hai phạm vi

Giả sử ứng dụng cần thấy `MYAPP_HOME` trong **PowerShell hiện tại**, đồng thời muốn giữ sau khi mở terminal mới. Về nguyên tắc, cần hai thao tác riêng:

~~~powershell
# CHỈ MINH HỌA, KHÔNG TỰ ĐỘNG THỰC THI.
# $value = 'C:\Tools\MyApp'
#
# # Ghi User scope.
# [Environment]::SetEnvironmentVariable('MYAPP_HOME', $value, 'User')
#
# # Ghi Process scope cho PowerShell hiện tại.
# $env:MYAPP_HOME = $value
~~~

Nếu chỉ ghi User, `$env:MYAPP_HOME` trong cửa sổ đang chạy có thể vẫn cũ. Nếu chỉ ghi Process, giá trị mất khi process kết thúc. Hai phép ghi cũng **không phải một giao dịch nguyên tử**: mỗi bước cần kiểm tra lỗi và phương án rollback.

### 17.1. Không “refresh” toàn bộ environment bằng cách ghi đè

Một cách sửa vội là đọc tất cả User/Machine variables rồi gán đè toàn bộ `$env:`. Việc này có thể làm mất các biến Process-only, PATH của build toolchain, environment do IDE/CI truyền hoặc secret injected.

**Ưu tiên cập nhật đúng biến cần thiết**, hoặc tạo process mới từ launcher/environment đúng.

## 18. Unset, chuỗi rỗng và giá trị khác rỗng

Ba trường hợp có ý nghĩa khác nhau:

| Trạng thái | Ví dụ ý nghĩa |
| --- | --- |
| Không tồn tại | Áp dụng default của ứng dụng |
| Tồn tại nhưng rỗng | Có thể là chỉ định rỗng cố ý hoặc cấu hình sai |
| Có nội dung | Dùng sau khi validation |

Đọc theo scope:

~~~powershell
$value = [Environment]::GetEnvironmentVariable('MYAPP_OPTION', 'User')

if ($null -eq $value) {
    'Variable is absent at User scope'
}
elseif ($value -eq '') {
    'User variable is empty'
}
else {
    'User variable is nonempty'
}
~~~

`if ($env:MYAPP_OPTION)` thông thường không phân biệt được hai tình huống đầu. PowerShell 7.5 có thay đổi liên quan việc gán chuỗi rỗng cho environment variable so với một số phiên bản trước; khi tính tương thích quan trọng, kiểm tra phiên bản PowerShell và sự tồn tại bằng provider/API.

## 19. CMD: thời điểm expansion khác với thời điểm gán

CMD đọc `%NAME%` theo quy tắc parsing. Với nhóm lệnh `(...)`, variable expansion bằng `%NAME%` trong batch có thể xảy ra **trước khi lệnh `set` bên trong nhóm thực thi**:

~~~bat
@echo off
set "MYAPP_STEP=before"

(
    set "MYAPP_STEP=after"
    echo Seen by percent expansion: %MYAPP_STEP%
)
~~~

Dòng `echo` có thể hiển thị `before` dù lệnh `set` đã cập nhật environment Process. Đây là **thời điểm mở rộng biến** chứ không phải lỗi ghi environment.

CMD có delayed expansion `!NAME!` khi bật tùy chọn phù hợp, nhưng nó có quy tắc escaping riêng và dữ liệu chứa `!` có thể bị tác động. Không dùng như một bản sửa chung nếu chưa kiểm tra input.

### 19.1. setx không sửa process hiện tại

`setx NAME value` ghi cấu hình lâu dài nhưng `echo %NAME%` trong CMD đang mở vẫn có thể hiển thị giá trị cũ. Đừng chạy lại `setx` liên tục; kiểm tra User/Machine scope rồi tạo một process mới từ nguồn environment phù hợp.

### 19.2. PowerShell set khác CMD set

Trong PowerShell, `set` thường là alias của `Set-Variable`:

~~~powershell
Get-Alias set -ErrorAction SilentlyContinue
~~~

Nó **không tương đương** CMD builtin `set`. Để sửa environment process trong PowerShell dùng `$env:NAME`, không lấy ví dụ batch và dán nguyên vào PowerShell.

## 20. Truyền environment từ PowerShell sang CMD child

~~~powershell
# Chỉ thay Process hiện tại.
$env:MYAPP_SCOPE_DEMO = 'from-powershell'

# Child CMD dùng environment kế thừa.
# Single quote ở PowerShell ngăn việc nội suy ký tự %...%.
& $env:ComSpec /d /c 'set MYAPP_SCOPE_DEMO'
~~~

`$env:ComSpec` thông thường chỉ executable CMD trên Windows. Nếu biến bị thay hoặc không tồn tại, xác minh đường dẫn executable trước khi gọi; không dùng một đường dẫn từ input không tin cậy.

CMD child nhìn thấy giá trị vì **kế thừa environment** khi được tạo, không phải PowerShell đã lưu User variable. Một tiến trình được tạo bởi launcher với environment tùy chỉnh có thể nhận giá trị khác với parent; cơ chế kế thừa là hành vi phổ biến, **không phải bất biến của mọi CreateProcess invocation**.

## 21. Environment variables khác file cấu hình ứng dụng

| Loại giá trị | Phương án phù hợp |
| --- | --- |
| Directory build tạm | Process variable của job |
| Cấu hình dùng riêng ứng dụng | File config hoặc User variable |
| Cấu hình cấp máy | Machine variable sau khi được phê duyệt |
| Nhiều trường dữ liệu có schema | JSON/TOML/config parser |
| Token/password/key | Credential store/secret manager |
| Alias, prompt, completion | PowerShell profile |
| Cấu hình Windows service | Service-specific configuration |
| Một tham số chỉ áp dụng lần chạy | CLI argument |

User/Machine environment ảnh hưởng rộng tới process tương lai trong phạm vi đó. Nếu một giá trị chỉ liên quan một ứng dụng, file cấu hình hoặc CLI parameter thường dễ kiểm soát version, validation và rollback hơn.
## 22. Tình huống: cài công cụ xong, terminal vẫn không thấy

Giả sử một trình cài đặt thêm directory chứa `mytool.exe` vào **User PATH**. Trong PowerShell đã mở trước khi cài:

~~~powershell
Get-Command mytool -CommandType Application -ErrorAction SilentlyContinue
~~~

không thấy tool. Nhưng sau khi đóng hẳn Windows Terminal và mở lại từ môi trường mới, command lại hoạt động.

**Giải thích:**

1. Trình cài đặt đã ghi User PATH lâu dài.
2. Windows Terminal/PowerShell trước đó vẫn giữ Process PATH cũ.
3. Một tab mới có thể vẫn được tạo từ host cũ.
4. Khi ứng dụng/launcher phù hợp được khởi động lại với môi trường đã cập nhật, child mới có thể nhận PATH mới.
5. `Get-Command` chỉ tìm được tool khi directory chứa executable nằm trong Process PATH và có quyền truy cập phù hợp.

### 22.1. Chẩn đoán mà không thay PATH

~~~powershell
$tool = Get-Command mytool -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $tool) {
    'mytool unavailable in this process'
}
else {
    "mytool path: $($tool.Source)"
}

$storedPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$processPath = [Environment]::GetEnvironmentVariable('Path', 'Process')

"User Path exists: $($null -ne $storedPath)"
"Process Path exists: $($null -ne $processPath)"
~~~

Không nên thực hiện `setx PATH ...` thêm lần nữa khi chưa xác định nguyên nhân; rủi ro trùng lặp/cắt mất entry sẽ lớn hơn lợi ích.

### 22.2. Có thể không phải lỗi PATH

Nếu đã làm mới process mà vẫn không thấy tool, hãy xác minh tool **thực sự được cài**, đúng architecture/OS, không bị chặn, có quyền thực thi và không bị một executable/alias cùng tên che khuất.

## 23. Tình huống: Windows service không nhận User variable

Một service chạy dưới tài khoản riêng cần `MYAPP_DATA_DIR`. Quản trị viên ghi biến này vào User variables của **tài khoản desktop**, rồi restart PowerShell; service vẫn không nhận.

Đây không nhất thiết là lỗi PowerShell: service thường chạy dưới **identity, launcher và vòng đời khác**.

Quy trình phù hợp:

1. Xác định service account thực tế.
2. Xác định service nhận environment qua Service Control Manager, policy hay config ứng dụng nào.
3. Kiểm tra quyền của service account với thư mục đích.
4. Cung cấp cấu hình trong **phạm vi service** nếu service hỗ trợ.
5. Restart service theo quy trình, rồi kiểm tra **service process mới**.
6. Đừng nâng biến từ User lên Machine chỉ vì service không thấy: Machine scope tác động tới nhiều ứng dụng khác.

Không đưa secret của service vào User/Machine environment thiếu kiểm soát; dùng credential provider hoặc secret management được phê duyệt.

## 24. Tình huống: IDE terminal thấy PATH cũ

Một IDE được mở lúc `T0`, sau đó User PATH được chỉnh ở `T1`. Terminal tích hợp mở ở `T2` vẫn không thấy tool, nhưng PowerShell mở từ Explorer mới lại có.

~~~text
T0: IDE host tạo environment E0
T1: User PATH lưu E1
T2: IDE host E0 tạo terminal con -> E0
T3: PowerShell từ nguồn environment E1 -> E1
~~~

Cần phân biệt **terminal mới** và **host process mới**. Nếu IDE host còn E0, restart đúng IDE/launcher sau khi đã xác minh User PATH. Không ghi đè PATH nhiều lần để thử.

### 24.1. Launcher có thể nằm ngoài IDE

Một ứng dụng quản lý IDE hoặc background daemon cũng có thể giữ environment từ phiên cũ. Khi restart IDE mà vẫn không được, xác định process thực sự khởi chạy terminal/IDE và environment mà launcher đó sử dụng.

## 25. Quy trình chẩn đoán biến không xuất hiện

Hãy làm theo thứ tự:

1. Xác định shell: PowerShell, CMD, Bash/WSL hay executable trực tiếp.
2. Xác định process cần biến và tài khoản chạy nó.
3. Đọc **Process scope** trong chính process cần kiểm tra.
4. Đọc **User và Machine scope** bằng API hoặc giao diện chỉ đọc.
5. Xác minh biến có bị trùng tên, override hoặc rỗng không.
6. Xác định người sửa dùng `set`, `setx`, `$env:`, PowerShell profile hay Windows Settings.
7. Kiểm tra launcher/host được mở **trước hay sau** lần lưu biến.
8. Với PATH, kiểm tra executable thật và thứ tự directory, không chỉ nhìn độ dài.
9. Chỉ thử restart đúng host/service theo quy trình; tránh restart toàn máy vô cớ.
10. Chọn scope sửa nhỏ nhất và chuẩn bị rollback nếu cần ghi lâu dài.

### 25.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `$env:NAME` mất khi đóng PowerShell | Chỉ thay Process | Cấu hình User/app nếu cần persist |
| `setx` thành công nhưng CMD cũ vẫn thấy giá trị cũ | setx không cập nhật process | Kiểm tra User scope; chạy process mới |
| Tab mới trong Windows Terminal không thấy PATH mới | Terminal host giữ E0 | Restart đúng host |
| Terminal trong IDE không tìm được tool | IDE parent vẫn có PATH cũ | Restart IDE/launcher phù hợp |
| Service không thấy biến User của desktop | Service account/môi trường khác | Dùng service configuration |
| CI không thấy PATH trong terminal cá nhân | CI runner có environment khác | Cài/khai báo dependency trong CI |
| User và Machine cùng tên, giá trị Process bất ngờ | Scope resolution hoặc parent edits | Đọc cả ba scope |
| CMD `set` không giữ qua lần mở mới | Process scope | Chọn User/app config |
| PowerShell `set` không cập nhật `$env:` | Alias Set-Variable khác CMD set | Dùng `$env:NAME` |
| PATH trùng lặp hoặc bị rút ngắn | `setx PATH "%PATH%;..."` hay nối nhiều lần | Phục hồi từng nguồn User/Machine |
| PowerShell profile có biến nhưng CMD không thấy | Profile không ghi User registry | Chọn đúng phạm vi |
| Xóa User variable mà process vẫn còn | Process snapshot cũ | Restart đúng process hoặc sửa Process |
| Chuỗi rỗng bị xử lý như không có biến | Logic truthiness và runtime | Phân biệt null/empty |
| Tool chạy sai phiên bản | PATH order/alias trùng | `Get-Command -All`, xác minh executable |
| Elevated shell có biến khác desktop shell | Identity/launcher khác | Xác minh account và scope |

### 25.2. Không dump mọi biến lên log

`Get-ChildItem Env:` hoặc CMD `set` không đối số có thể in token, password hoặc dữ liệu riêng. Khi debug production/CI, nên chỉ xuất **sự tồn tại của một biến cụ thể**, và không công bố giá trị nhạy cảm.

### 25.3. Environment không là kho secret an toàn

Environment có thể bị child process, crash dump hoặc công cụ debug/monitoring truy cập tùy quyền. User/Machine persistence làm dữ liệu tồn tại lâu hơn dự định. Hãy dùng secret manager/credential store được chấp thuận và cấp quyền tối thiểu.
## 26. Xem trước một thay đổi User PATH, không ghi registry

Một script muốn thêm `C:\Tools\MyApp\bin` vào User PATH không nên gán thẳng:

~~~powershell
# KHÔNG KHUYẾN NGHỊ:
# [Environment]::SetEnvironmentVariable(
#     'Path', "$env:Path;C:\Tools\MyApp\bin", 'User'
# )
~~~

Lý do: `$env:Path` là **Process PATH tổng hợp**, trong khi target `'User'` yêu cầu giá trị User PATH riêng. Việc ghi đè có thể tạo nhiều directory trùng, làm mất tham chiếu, mở rộng giá trị ngoài ý định hoặc thay đổi thứ tự ưu tiên executable.

### 26.1. Chỉ xây một bản preview trong biến cục bộ

~~~powershell
# Không ghi User/Machine, chỉ tính toán.
$directoryToAdd = 'C:\Tools\MyApp\bin'

$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($null -eq $userPath) {
    $userPath = ''
}

# Chỉ split theo separator Windows để minh họa.
$existingDirectories = @(
    $userPath -split ';' | Where-Object { $_ -ne '' }
)

$alreadyPresent = $existingDirectories -contains $directoryToAdd

if ($alreadyPresent) {
    'Directory already appears in User Path'
}
else {
    $previewUserPath = if ([string]::IsNullOrEmpty($userPath)) {
        $directoryToAdd
    }
    else {
        "$userPath;$directoryToAdd"
    }

    "Current User Path length: $($userPath.Length)"
    "Preview User Path length: $($previewUserPath.Length)"
    'No configuration was changed'
}
~~~

`-contains` trong PowerShell trên Windows thông thường so sánh chuỗi không phân biệt hoa/thường, nhưng **không** chuẩn hóa symlink, `..`, dấu gạch chéo hoặc các dạng path tương đương. Đây là preview cho một pathname cụ thể, **không phải bộ chỉnh PATH production hoàn chỉnh**.

Trước khi áp dụng thực tế cần thêm:

- `Test-Path -LiteralPath $directoryToAdd -PathType Container` để kiểm tra sơ bộ thư mục.
- Xác minh quyền ghi directory và executable bên trong có đáng tin.
- Kiểm tra entry rỗng/trùng, path expansion, quoting và giới hạn độ dài.
- Backup giá trị User PATH cũ và xem diff.
- Được cho phép sửa User/Machine configuration.
- Có phương án rollback nếu executable khác bị che khuất.

### 26.2. Rollback không phải “chụp Process PATH và gán lại”

Khi ghi User PATH lâu dài, rollback cần khôi phục **giá trị User PATH đã lưu trước thay đổi**, không lấy Process PATH đang có của một terminal. Hai phạm vi này có thể khác từ đầu.

Nếu biến trước đó **không tồn tại**, rollback phải phân biệt “xóa User value đã thêm” với “ghi một chuỗi rỗng”. Với cấu hình cấp máy, rollback còn cần quyền và policy tương ứng.

## 27. Quy tắc làm việc nhóm và triển khai cấu hình

Environment variables cấp máy/tài khoản là **trạng thái hệ thống**, nên thay đổi có thể ảnh hưởng tới code bên ngoài project đang sửa. Khi triển khai:

1. **Mô tả mục đích**: tên biến, dữ liệu cho phép, scope và ứng dụng cần đọc.
2. **Định nghĩa owner**: ai có quyền thay đổi và quy trình review.
3. **Ghi nhận trạng thái trước thay đổi**: có/không có biến, giá trị cũ, thuộc User hay Machine.
4. **Tránh bí mật**: chỉ đặt giá trị môi trường phù hợp, không password/token lâu dài.
5. **Tách cấu hình dùng chung và cấu hình theo job**.
6. **Dựng kịch bản áp dụng**: config UI, API, installer, GPO hoặc service deployment.
7. **Kiểm tra sau thay đổi trong một process mới** tạo từ đúng host.
8. **Kiểm tra toàn vẹn ứng dụng khác** nếu đổi PATH hoặc biến hệ thống.
9. **Có rollback và đầu mối hỗ trợ** nếu process khác bị ảnh hưởng.
10. **Lưu tài liệu nguồn gốc**: vì sao biến có mặt, ở scope nào và khi nào được dùng.

### 27.1. Tránh cấu hình thủ công không thể tái hiện

Một developer sửa User PATH bằng giao diện, một người sửa trong PowerShell profile, người khác sửa bằng `setx`. Cùng tên biến cuối cùng có thể đến từ **nhiều nguồn**, gây khác biệt giữa terminal, CI, IDE và service.

Dự án nên công bố rõ:

~~~text
Dependency:
  tool: mytool
  version: version được kiểm thử
  source: installer/package được phép
  environment scope: Process của job
  expected PATH entry: đường dẫn được kiểm tra
  validation: Get-Command + version check
~~~

Với ứng dụng có deployment tự động, cấu hình theo job/CI và infrastructure-as-code thường giúp audit và rollback tốt hơn các thay đổi User/Machine do từng người tự làm.

### 27.2. Không đổi Machine PATH để sửa một lỗi hiển thị

Nếu một terminal cũ chưa thấy PATH mới, việc chạy installer lần nữa hay sửa Machine PATH không giải quyết đúng nguyên nhân, mà còn mở rộng phạm vi ảnh hưởng. Hãy kiểm tra snapshot môi trường của parent/host trước.

## 28. Bài tập thực hành

### Bài tập A — set và setx

Trong CMD, người dùng gọi:

~~~bat
set "MYAPP_MODE=dev"
echo %MYAPP_MODE%
~~~

Sau đó đóng cửa sổ và mở CMD mới. Giá trị `dev` có bắt buộc còn không?

**Đáp án:** Không. `set` sửa environment của CMD process hiện tại; nếu không có nguồn lâu dài/launcher nào cung cấp lại, giá trị sẽ mất khi CMD cũ đóng.

### Bài tập B — setx thành công nhưng echo vẫn cũ

Một người chạy `setx MYAPP_MODE prod`, sau đó `echo %MYAPP_MODE%` trong chính CMD cũ vẫn in `dev`. Vì sao?

**Đáp án:** `setx` cập nhật cấu hình User lâu dài, không ghi đè environment của CMD process hiện tại. Cần xem User scope và process mới được tạo từ môi trường đã cập nhật.

### Bài tập C — PowerShell $env: và User scope

~~~powershell
$env:MYAPP_MODE = 'temporary'
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

Lời gọi thứ hai có nhất thiết trả `temporary` không?

**Đáp án:** Không. `$env:` chỉ sửa Process scope; User scope có thể không có biến hoặc có giá trị đã lưu khác.

### Bài tập D — User persistence

Giả sử User configuration lưu `MYAPP_HOME=C:\Tools\MyApp`, nhưng PowerShell đang mở trước đó có `$env:MYAPP_HOME='C:\OldApp'`. Giá trị User có bị lỗi ghi không?

**Định hướng:** Không thể kết luận chỉ từ Process value. Đọc lại `GetEnvironmentVariable('MYAPP_HOME','User')`, rồi thử process mới từ host có environment phù hợp.

### Bài tập E — Parent và child

PowerShell A gán `$env:DEMO_SCOPE='one'` rồi khởi chạy child B. Sau đó A đổi thành `'two'`. B có tự chuyển sang `two` không?

**Đáp án:** Không. B thường giữ environment snapshot từ thời điểm khởi chạy, trừ khi app B có một cơ chế cập nhật riêng.

### Bài tập F — Hai PowerShell độc lập

PowerShell A và B đã mở. A sửa `$env:DEMO_SCOPE`. B có tự cập nhật không?

**Đáp án:** Không. Mỗi process giữ environment riêng; A không truyền ngược tới launcher hay ngang sang B.

### Bài tập G — Windows Terminal tab mới

User PATH thay đổi nhưng một tab mới vẫn thấy PATH cũ. Có chứng minh Windows không lưu giá trị mới không?

**Đáp án:** Không. Tab có thể nhận environment từ Windows Terminal host cũ. Kiểm tra User PATH, rồi khởi chạy lại đúng host nếu cần.

### Bài tập H — PATH được ghi bằng setx

Tại sao lệnh sau không nên dùng để thêm PATH lâu dài?

~~~bat
setx PATH "%PATH%;C:\Tools\MyApp\bin"
~~~

**Định hướng:** Trộn Process PATH (có thể tổng hợp User/Machine và chỉnh sửa khác) vào User PATH, nguy cơ mất cấu trúc, duplicate, expansion và giới hạn độ dài của `setx`.

### Bài tập I — Không tìm thấy executable

PowerShell thấy `C:\Tools\MyApp\bin` trong PATH nhưng `Get-Command mytool -CommandType Application` vẫn trống. Còn khả năng nào?

**Định hướng:** File không tồn tại, thư mục sai, không đủ quyền, executable không phù hợp, hoặc PATH entry không được phân tích như tưởng. Không sửa registry trước khi xác minh tool thật.

### Bài tập J — Service account

Một service chạy dưới account riêng, desktop User PATH có `C:\Tools\X`. Service có chắc nhận entry đó không?

**Đáp án:** Không. Service nhận environment theo service account/launcher/config; cần kiểm tra đúng identity và deployment.

### Bài tập K — Profile không giống registry

Một dòng trong PowerShell profile:

~~~powershell
$env:MYAPP_MODE = 'profile-value'
~~~

có khiến CMD mới do Explorer mở tự nhận biến không?

**Đáp án:** Không. Profile chạy trong PowerShell session phù hợp; nó không tự ghi User/Machine environment registry.

### Bài tập L — User vs Machine

User và Machine cùng khai báo `MYAPP_MODE` với hai giá trị khác nhau. Process nào cũng thấy giống nhau không?

**Định hướng:** Không được suy như vậy. Ordinary variables được giải quyết theo ngữ cảnh account và launcher; `Path` có quy tắc kết hợp riêng, process có thể ghi đè thêm. Đọc cả ba scope trong process cần xác minh.

### Bài tập M — Delayed expansion CMD

Vì sao `echo %NAME%` trong một nhóm lệnh CMD `(...)` có thể in giá trị trước khi `set "NAME=..."` chạy?

**Định hướng:** CMD có quy tắc parse/percent expansion theo khối lệnh; cần hiểu `!NAME!` và delayed expansion khi sử dụng, nhưng không bật nếu chưa xét dữ liệu chứa `!`.

### Bài tập N — Đổi User variable và rollback

Một tool cài đặt thay User variable, sau đó app khác bị lỗi. Cần ghi gì trước thay đổi để rollback chính xác?

**Định hướng:** Lưu giá trị cũ **theo User scope**, ghi nhận biến có tồn tại hay không, tên, target scope và thời điểm; không lấy Process value để phục hồi User configuration.

### Bài tập O — Secret trong environment

Vì sao không nên lưu password dạng User/Machine environment chỉ để script tiện đọc?

**Định hướng:** Tồn tại lâu, được process/child/debug tool truy cập tùy quyền, có thể bị log. Dùng secret manager/credential store được phê duyệt, cấp quyền và vòng đời hẹp.
## 29. Bảng tự kiểm tra Đúng/Sai

| Phát biểu | Đúng/Sai | Vì sao |
| --- | --- | --- |
| “`$env:MYAPP_MODE = 'dev'` lưu biến cho lần đăng nhập sau” | Sai | Chỉ thay Process của PowerShell hiện tại |
| “CMD `set` và `setx` có cùng phạm vi tác động” | Sai | `set` là Process, `setx` ghi persistent configuration |
| “setx cập nhật CMD đang chạy ngay lập tức” | Sai | Cửa sổ cũ giữ environment block của nó |
| “`[Environment]::SetEnvironmentVariable` có target Process/User/Machine” | Đúng | Cần truyền đúng target và kiểm tra trên Windows |
| “Một child thường kế thừa bản sao environment của parent” | Đúng | Trừ khi launcher cung cấp environment riêng |
| “Child đổi environment làm parent tự thay đổi” | Sai | Không có chia sẻ hai chiều mặc định |
| “Ghi User value nghĩa là mọi process đang mở thấy giá trị mới” | Sai | Process cũ vẫn có snapshot riêng |
| “User variable của desktop account là biến của mọi Windows service” | Sai | Service identity và launcher có thể khác |
| “Tab mới từ Windows Terminal cũ có thể nhận PATH cũ” | Đúng | Host process có thể giữ environment trước thay đổi |
| “Mọi thay đổi User/Machine cần restart toàn máy” | Sai | Thường có thể dùng process/host mới phù hợp |
| “WM_SETTINGCHANGE tự ghi đè environment của mọi process” | Sai | Nó là thông báo, app quyết định phản ứng |
| “Machine variable thường ảnh hưởng phạm vi rộng hơn User” | Đúng | Cần quyền và quy trình bảo vệ thích hợp |
| “`Path` cần xử lý như một biến thông thường đơn giản” | Sai | Có cơ chế kết hợp và thứ tự lookup quan trọng |
| “Có thể dùng nguyên `$env:Path` để ghi User PATH an toàn” | Sai | Process PATH có thể chứa Machine/User/launcher modifications |
| “`setx PATH "%PATH%;..."` có nguy cơ làm hỏng PATH” | Đúng | Expansion, giới hạn độ dài, trùng lặp và nhập nhằng scope |
| “PowerShell profile gán `$env:` tương đương lưu registry User” | Sai | Profile là startup script của shell |
| “PowerShell `set` và CMD `set` là một lệnh” | Sai | `set` ở PowerShell thường là alias Set-Variable |
| “Chỉ biết một biến rỗng là đủ để kết luận nó không tồn tại” | Sai | Phải kiểm tra null/empty tùy API và runtime |
| “Bash trong WSL và CMD có cùng cơ chế User/Machine registry” | Sai | WSL có môi trường Linux/interoperability riêng |
| “User/Machine environment luôn là nơi tốt để lưu token” | Sai | Dữ liệu tồn tại rộng/lâu và có rủi ro lộ |
| “Thử nghiệm Process-only là cách mở đầu ít rủi ro” | Đúng | Có thể phục hồi mà không chạm registry |
| “Một value lưu lâu dài vẫn có thể không hiện trong IDE đang chạy” | Đúng | IDE có thể còn giữ environment cũ |
| “Xóa User variable sẽ xóa luôn bản Process của mọi app đang mở” | Sai | Process cũ giữ bản môi trường riêng |
| “Rollback User PATH phải dùng giá trị User PATH trước khi thay” | Đúng | Không được lấy Process PATH tổng hợp làm bản gốc |

## 30. Checklist trước khi thay đổi môi trường Windows

- [ ] Tôi biết đang làm việc trong **PowerShell, CMD hay Bash/WSL**?
- [ ] Tôi đã xác định biến này chỉ cần ở **Process**, **User** hay **Machine**?
- [ ] Tôi phân biệt rõ sửa phiên hiện tại với lưu cấu hình qua phiên mới?
- [ ] Nếu chỉ thử nghiệm, tôi sử dụng `$env:NAME` hoặc CMD `set` thay vì `setx`?
- [ ] Tôi biết `setx` không cập nhật môi trường của CMD/PowerShell đang chạy?
- [ ] Tôi đã đọc cả ba target bằng `GetEnvironmentVariable(..., target)` khi cần?
- [ ] Tôi phân biệt **không có biến**, **biến rỗng** và **biến có giá trị**?
- [ ] Tôi biết PowerShell version có thể ảnh hưởng cách biểu diễn empty environment variable?
- [ ] Tôi hiểu process con thường kế thừa snapshot environment khi được tạo?
- [ ] Tôi không suy rằng parent hoặc sibling process tự nhận thay đổi từ child?
- [ ] Tôi đã kiểm tra **launcher/host process** của terminal hoặc IDE?
- [ ] Khi mở tab mới còn thấy giá trị cũ, tôi chưa vội ghi PATH một lần nữa?
- [ ] Nếu cần môi trường mới, tôi biết nên restart đúng terminal host/IDE/service khi phù hợp?
- [ ] Tôi không mặc định mọi thay đổi phải restart Windows?
- [ ] Tôi hiểu thông báo `WM_SETTINGCHANGE` không tự cập nhật mọi process?
- [ ] Tôi không lẫn PowerShell profile/CMD AutoRun với registry User/Machine?
- [ ] Với Windows service, tôi đã xác minh service account và service configuration?
- [ ] Với CI, tôi dùng environment/secret management của CI thay vì phụ thuộc user desktop?
- [ ] Tôi không áp dụng cú pháp CMD `set` trong PowerShell với ý nghĩa tương đương?
- [ ] Tôi không dùng `setx PATH "%PATH%;..."` để nối PATH lâu dài?
- [ ] Tôi chỉ sửa **User PATH hoặc Machine PATH đúng nguồn**, không ghi Process PATH tổng hợp?
- [ ] Tôi đã kiểm tra directory PATH thật, quyền ghi và thứ tự executable lookup?
- [ ] Có giới hạn độ dài PATH, giá trị trùng và directory rỗng cần xử lý không?
- [ ] Nếu cần sửa lâu dài, tôi đã ghi nhận giá trị trước thay đổi và cách rollback?
- [ ] Tôi có quyền/policy rõ trước khi sửa Machine variables?
- [ ] Tôi không ghi password, token hoặc key vào User/Machine environment tùy tiện?
- [ ] Nếu gọi native child, tôi xác minh environment được kế thừa hoặc override thế nào?
- [ ] Tôi không cho rằng WSL PATH/biến Linux tự giống Windows registry environment?
- [ ] Tôi thử nghiệm trong **Process scope** và phục hồi sau thử, không để lại cấu hình lâu dài ngoài yêu cầu?
- [ ] Tôi xác minh kết quả ở **đúng process thực tế** cần dùng biến, không chỉ PowerShell của mình?
- [ ] Khi giá trị chưa xuất hiện, tôi phân biệt lỗi cấu hình lâu dài với parent snapshot cũ?
- [ ] Tôi có tài liệu về owner, mục đích, phạm vi, kiểm thử và rollback của các biến dùng chung?

**Kết luận:** trong Windows, một lệnh như `$env:NAME = 'value'` ở PowerShell hoặc `set "NAME=value"` ở CMD chủ yếu thay đổi **Process environment**, có hiệu lực ngay trong tiến trình đó và thường được các child khởi chạy về sau kế thừa. Ngược lại, `setx`, giao diện Environment Variables và API `[Environment]::SetEnvironmentVariable(..., 'User'/'Machine')` có thể **lưu cấu hình lâu dài** nhưng không tự sửa mọi terminal, IDE hay service đã chạy. Khi cần cả hai, phải hiểu đây là **hai thao tác ở hai phạm vi khác nhau**. Với `PATH`, không lấy Process PATH tổng hợp ghi đè User PATH; hãy kiểm tra đúng nguồn, quyền sở hữu, thứ tự executable và phương án rollback. Thực hành an toàn là bắt đầu với Process scope, xác minh bằng process con, và chỉ lưu User/Machine configuration khi thật sự cần và có kiểm soát.
