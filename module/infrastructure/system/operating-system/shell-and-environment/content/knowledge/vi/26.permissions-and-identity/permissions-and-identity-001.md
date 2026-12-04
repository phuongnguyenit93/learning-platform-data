# Danh tính người dùng và quyền của tiến trình

Khi mở terminal và chạy một lệnh, người dùng thường nói “**tôi** có quyền đọc tệp này” hoặc “**tôi** không thể khởi động service”. Nhưng hệ điều hành không quyết định dựa trên người đang ngồi trước màn hình theo cách đơn giản như vậy. Nó xem **ngữ cảnh bảo mật của tiến trình đang thực hiện thao tác**, tài nguyên đích và các chính sách có hiệu lực. Hai cửa sổ terminal cùng xuất hiện dưới một tài khoản đăng nhập có thể có quyền khác nhau; một service chạy trên cùng máy có thể thuộc một danh tính khác hoàn toàn.

Bài **“Danh tính người dùng và quyền của tiến trình”** thuộc chương **Quyền và danh tính** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — học cách làm chủ môi trường dòng lệnh, shell, PATH, quoting, biến môi trường, luồng vào/ra, pipeline, script và tiến trình, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn và dễ kiểm tra.

**Sau bài này, bạn có thể:**

- Phân biệt người đang đăng nhập, tài khoản, danh tính bảo mật mà một tiến trình sử dụng và quyền truy cập vào từng tài nguyên.
- Giải thích mô hình **UID, GID, effective UID, supplementary groups** trên Linux/Unix-like, không nhầm tên user với mã định danh thực.
- Hiểu khái niệm **Windows SID, access token, group membership, privileges, integrity level** và ảnh hưởng của User Account Control (UAC).
- Dự đoán cách process con thông thường nhận danh tính/quyền từ process cha và khi nào cơ chế chuyên biệt có thể thay đổi điều đó.
- Phân biệt **quyền trên file/directory**, quyền thao tác với process/service và quyền ở mức ứng dụng hoặc network.
- Dùng `id`, `whoami`, `ps` trên Unix-like; `whoami /user`, `whoami /groups`, `whoami /priv` và PowerShell để quan sát ngữ cảnh mà **không nâng quyền**.
- Nhận biết rủi ro khi dùng `sudo`, Run as administrator, Windows services, CI runners và script được chạy bởi account khác.
- Giải thích vì sao `PATH`, `HOME`, `USERNAME` hoặc một file có cùng tên **không tự chứng minh** danh tính/quyền.
- Thực hành kiểm tra read-only với kết quả có thể xác minh và áp dụng nguyên tắc **đặc quyền tối thiểu** (*least privilege*).

## 1. “Người dùng” và “tiến trình” không phải cùng một đối tượng

**Tài khoản người dùng** là một danh tính do hệ điều hành hoặc hệ thống quản lý danh tính biết đến. **Tiến trình** là một thực thể đang thực thi chương trình. Tiến trình mang theo hoặc được gắn với **thông tin bảo mật** dùng khi yêu cầu tài nguyên.

~~~text
Người đăng nhập (human)
         |
         v
Tài khoản / thông tin xác thực
         |
         v
Phiên đăng nhập / launcher / service manager
         |
         v
Tiến trình A (security context A)
         |
         +----> yêu cầu đọc file X
         |
         +----> khởi chạy tiến trình B
                    |
                    +----> yêu cầu mở socket Y

OS kiểm tra security context của từng process
với quyền và chính sách áp dụng cho từng tài nguyên.
~~~

Đây là mô hình khái niệm, không phải mọi hệ điều hành đều tạo security context theo cùng cấu trúc. Một tài khoản có thể khởi chạy nhiều process; một process có thể khởi chạy nhiều child; và cơ chế được cho phép có thể thay đổi danh tính hoặc một phần quyền trong những process đó.

### 1.1. Bốn câu hỏi cần phân biệt

| Câu hỏi | Ví dụ | Nơi cần quan sát |
| --- | --- | --- |
| **Ai đăng nhập?** | Tài khoản mở desktop/SSH session | Login/session manager |
| **Lệnh đang chạy dưới ai?** | UID hiệu lực hoặc Windows token của process | Security context của process |
| **Process thuộc những nhóm/quyền nào?** | Unix groups; Windows groups/privileges | Credentials/access token |
| **Có được làm việc X trên tài nguyên Y?** | Đọc file, bind cổng, sửa service | ACL/mode, privileges, policy và trạng thái tài nguyên |

**Không thể kết luận quyền truy cập thực tế chỉ bằng một tên user**. Còn phải xét đối tượng, hành động và cơ chế kiểm soát tương ứng.

### 1.2. Một tài khoản, nhiều ngữ cảnh chạy

Cùng một tài khoản Windows có thể mở PowerShell bình thường và PowerShell được nâng quyền bằng UAC. Hai process này có thể có các token khác nhau. Trên Unix-like, một người dùng có thể chạy shell thường và một lệnh được phép chạy với effective UID khác thông qua cơ chế `sudo` hoặc set-user-ID trong điều kiện áp dụng.

Vì vậy, “tôi là administrator” hoặc “tôi thuộc nhóm sudo” **không phải bằng chứng** rằng command ngay lúc này đã có mọi quyền cần thiết.

## 2. Danh tính, xác thực và ủy quyền là ba khái niệm khác nhau

- **Identity (danh tính):** chủ thể được hệ thống định danh, như một local user, domain account, service identity, Unix UID hoặc Windows SID.
- **Authentication (xác thực):** cơ chế chứng minh hoặc xác lập ngữ cảnh đăng nhập, ví dụ password, key, ticket hoặc một credential được quản lý.
- **Authorization (ủy quyền/quyền truy cập):** quyết định xem subject được phép thực hiện một hành động trên resource cụ thể hay không.

~~~text
Danh tính:    user/service account nào?
Xác thực:     bằng cơ chế nào phiên/ngữ cảnh này được tạo?
Ủy quyền:     được đọc/ghi/thực thi/thay đổi resource này không?
~~~

### 2.1. “Đã xác thực” không đồng nghĩa “được phép”

Một process có thể đang chạy dưới danh tính đã xác thực hợp lệ nhưng vẫn không được đọc file riêng của tài khoản khác. Ngược lại, tệp public có thể được nhiều principal đọc mà không cần xác thực riêng ở từng lần mở.

### 2.2. Quyền tại hệ điều hành và quyền nghiệp vụ khác nhau

Một process có quyền đọc database connection file **không tự động** có quyền xem tất cả bản ghi trong database. Database server còn áp dụng cơ chế xác thực và phân quyền riêng. Tương tự, có quyền mở TCP connection không tự động cho phép gọi API quản trị.

### 2.3. Cùng tên hiển thị không có nghĩa cùng định danh

Tên người dùng là chuỗi thân thiện với con người. Mã định danh hệ thống mới là thứ cần quan sát khi phân tích quyền:

- Unix-like: **UID/GID** là các giá trị số.
- Windows: **SID** phân biệt tài khoản và nhóm bảo mật.

Một tài khoản bị xóa rồi tạo lại có thể có tên giống trước nhưng không giữ cùng identity theo cơ chế định danh của hệ thống.

## 3. Unix-like: UID, GID và thông tin xác thực của process

Trên Unix/Linux, mỗi process có một tập thông tin định danh, thường gồm:

| Trường | Vai trò cơ bản |
| --- | --- |
| **Real UID (RUID)** | Danh tính user gốc của process theo một số quy tắc hệ thống |
| **Effective UID (EUID)** | Danh tính hiệu lực dùng cho nhiều kiểm tra quyền |
| **Saved set-user-ID** | Giá trị được hệ thống giữ để hỗ trợ một số chuyển đổi danh tính được phép |
| **Real GID** | Group ID gốc |
| **Effective GID (EGID)** | Group ID hiệu lực |
| **Supplementary groups** | Các group bổ sung trong credential set |
| **Linux FSUID/FSGID** | Thông tin chuyên biệt có thể tham gia kiểm tra quyền file trên Linux |

Đây là **mô hình các UID/GID quan trọng**, không có nghĩa mọi OS Unix-like có cùng API/field và mọi access check chỉ dùng đúng EUID/EGID. Linux còn có capability, namespace và cơ chế Mandatory Access Control.

### 3.1. Vì sao có real và effective UID?

Trong một process bình thường, RUID và EUID thường giống nhau. Nhưng một executable có cơ chế **set-user-ID** và được OS cho phép có thể chạy với EUID khác RUID. Điều này giúp thực hiện một tác vụ đặc biệt mà không phải đổi danh tính của cả phiên người dùng.

~~~text
Người gọi: UID 1001
      |
      +--> chạy executable theo cơ chế đã được phép
                 |
                 +--> RUID có thể vẫn là 1001
                 +--> EUID có thể là UID của chủ sở hữu executable
~~~

Đây **không phải cách người học tự cấp đặc quyền**. Các cơ chế setuid/setgid bị hạn chế bởi hệ điều hành, filesystem, chính sách bảo mật, mount options và cơ chế sandbox; thiết kế sai rất nguy hiểm.

### 3.2. Effective identity là câu hỏi rất thường gặp

Khi command mở một file, nhiều kiểm tra quyền Unix-like dùng credential hiệu lực của **process gọi syscall**, không đơn giản dựa trên tên tài khoản ở prompt. Tuy vậy, một số operation lại dùng UID khác hoặc có chính sách bổ sung. Cần biết **loại thao tác** trước khi kết luận.

### 3.3. UID 0 không phải một tấm vé tuyệt đối

UID 0 thường là root trên Linux/Unix-like, nhưng trong container/user namespace, root có thể ánh xạ khác; capabilities có thể bị giảm; SELinux/AppArmor và các hạn chế khác vẫn có thể chặn operation. Nói “root luôn làm được mọi thứ ở mọi nơi” là không chính xác.

## 4. Nhóm chính và nhóm bổ sung trên Unix-like

Một Unix process thường có **effective GID** cùng tập **supplementary group IDs**. Khi quyền file cho phép group truy cập, OS có thể xét danh sách này theo các quy tắc liên quan.

~~~text
Process credential:
  effective UID = 1001
  effective GID = 1001
  supplementary groups = [1001, 27, 998]
~~~

Những con số chỉ minh họa. Một user có thể thuộc nhiều nhóm; **membership trong dữ liệu quản lý tài khoản** và **nhóm thực sự có mặt trong process đang chạy** không nhất thiết luôn đồng bộ ngay lập tức.

### 4.1. Thêm user vào nhóm không tự đổi mọi process đang chạy

Nếu quản trị viên cập nhật membership của account, một shell đã mở từ trước có thể vẫn dùng group list được thiết lập lúc phiên/process bắt đầu. Trong nhiều trường hợp cần phiên đăng nhập mới hoặc một cơ chế được phép tạo lại group credentials.

Không suy chỉ từ việc một hệ quản lý tài khoản ghi “user thuộc group X” mà process hiện tại đã có group X.

### 4.2. File mode và group membership kết hợp như thế nào?

Quyền POSIX cơ bản thường có ba lớp: **owner**, **group** và **other**. Với một process, OS kiểm tra theo danh tính và nhóm hiệu lực cùng các rule khác; nhóm bổ sung có thể giúp process khớp nhóm sở hữu file.

Không có group membership phù hợp không đồng nghĩa mọi thao tác đều bị chặn: lớp **other**, POSIX ACL hoặc đặc quyền cho phép khác cũng có thể tham gia. Ngược lại, membership không bảo đảm được quyền nếu mode/ACL từ chối.

## 5. Unix-like: quan sát danh tính của shell đang chạy

Trong một shell Bash trên Linux/macOS, các lệnh đọc-only thường dùng:

~~~bash
# In tổng hợp UID/GID và nhóm của process gọi lệnh.
id

# Effective user ID (theo công cụ id của hệ đích).
id -u

# Tên user tương ứng với effective UID.
id -un

# Effective group ID.
id -g

# Các group ID hiệu lực/bổ sung.
id -G

# Tên của những nhóm đó nếu hệ có thể resolve.
id -Gn
~~~

`id` hiển thị các thuộc tính định danh của quá trình gọi lệnh theo cơ chế OS. Với nhiều hệ Unix-like, `id -u` cho **effective UID**, còn `id -ru` có thể dùng để quan sát **real UID**. Hãy xác minh option trên hệ đích nếu viết script portable.

### 5.1. whoami hữu ích nhưng không nói hết

~~~bash
whoami
~~~

`whoami` thường in tên tương ứng với **effective identity**, không tự hiển thị toàn bộ groups, Linux capabilities hay các sandbox restrictions. Không xem nó là một báo cáo quyền truy cập hoàn chỉnh.

### 5.2. Nhìn tên user nhưng cần hiểu ID

~~~bash
id -u
id -un
~~~

Nếu script phải thực hiện authorization dựa trên định danh Unix, UID số và credential thực tế thường có ý nghĩa hơn string tên account. Không nên dùng `$USER` hoặc `$LOGNAME` để quyết định quyền bảo mật; chúng là environment variables có thể bị chỉnh sửa.

### 5.3. Tránh in thông tin nhạy cảm khi chẩn đoán

Tên user, group và cấu trúc identity có thể là thông tin nội bộ. Với CI/production, chỉ xuất những trường cần thiết cho việc xử lý lỗi, không dump toàn bộ environment hoặc các credential.

## 6. Unix/Linux: xem danh tính của một tiến trình khác

Không phải process nào cũng chạy dưới cùng tài khoản với shell đang gọi lệnh. Ví dụ một web service và terminal cá nhân có thể thuộc hai UID khác nhau.

Trên những hệ có `ps` hỗ trợ các cột tương ứng:

~~~bash
# Quan sát PID và user của process cụ thể nếu có quyền.
ps -o pid=,user=,group=,comm= -p 12345
~~~

Thay `12345` bằng PID được cung cấp một cách đáng tin từ hệ thống cần chẩn đoán. Đọc metadata process có thể bị hạn chế bởi OS, quyền, namespace, cấu hình `/proc` và các chính sách bảo vệ thông tin.

### 6.1. Tên hiển thị từ ps chưa phải toàn bộ credentials

Nhiều bản `ps` in **effective user name** dưới nhãn `USER`, trong khi những trường như `RUSER`, `EUSER` có thể được hỗ trợ riêng tùy triển khai. Không suy từ cột duy nhất “USER” rằng real UID, saved UID, effective groups và mọi capability đều giống nhau.

### 6.2. Trên Linux, /proc/PID/status có thông tin bổ sung

Nếu đang thực sự chạy trên Linux với procfs được mount, một phép đọc chẩn đoán có thể là:

~~~bash
# Chỉ quan sát shell Bash hiện tại trên Linux.
# $$ là PID của shell theo quy tắc Bash; xem lưu ý bên dưới.
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups):' "/proc/$$/status"
~~~

Đầu ra `Uid:` trên Linux thường có bốn cột: **real**, **effective**, **saved set-user-ID** và **filesystem UID**. `Gid:` có cấu trúc tương tự, còn `Groups:` liệt kê group credentials.

**Giới hạn:** trong Bash, `$$` có quy tắc riêng ở subshell; khi cần PID của shell Bash hiện đang thực thi trong ngữ cảnh phức tạp, `BASHPID` có thể hữu ích hơn. Linux procfs có thể bị ẩn, không mount, hoặc thể hiện PID theo namespace. Không dùng pathname `/proc` như API portable cho macOS, Windows hay mọi Unix.

### 6.3. Thấy process không đồng nghĩa được điều khiển process

~~~bash
ps -p 12345
~~~

Ngay cả khi bạn thấy PID và owner, hệ điều hành vẫn có thể từ chối gửi signal, gắn debugger, đọc memory hoặc thay scheduling policy. **Quyền quan sát metadata** và **quyền thao tác lên process** là những quyền khác nhau.

## 7. Windows: SID và access token

Trên Windows, tài khoản và nhóm bảo mật thường được biểu diễn bằng **Security Identifiers (SIDs)**. Khi một process chạy, những thao tác bảo mật được đánh giá trong ngữ cảnh một **access token** gắn với process hoặc thread trong điều kiện có impersonation.

Một access token có thể chứa hoặc tham chiếu các thông tin như:

- User SID của danh tính đang chạy.
- Group SIDs, kèm các trạng thái như enabled, deny-only hoặc các thuộc tính liên quan.
- Privileges được gán và trạng thái enabled/disabled.
- Integrity level (mức toàn vẹn) theo Mandatory Integrity Control.
- Logon session và thông tin xác thực/ngữ cảnh liên quan.
- Restriction/AppContainer hoặc các thuộc tính bổ sung tùy token và Windows version.

~~~text
Windows process
      |
      +--> Primary access token
                 |
                 +--> User SID
                 +--> Groups + attributes
                 +--> Privileges + attributes
                 +--> Integrity level
                 +--> Other restrictions / token properties

Thread có thể impersonate -> access check dùng
security context hiệu lực theo hành động đang thực hiện.
~~~

Không xem access token là “một role admin dạng boolean”. Windows authorization có nhiều tầng, và một SID hiện diện trong token không đồng nghĩa SID đó đang được **enabled để cấp quyền**.

### 7.1. SID không giống username

Một account local và account domain có thể cùng tên hiển thị, nhưng SID khác nhau. Một tên được đổi cũng không nhất thiết đổi SID. Khi phân tích ACL hoặc ownership, **SID** thường là định danh quan trọng hơn cách hiển thị tên.

### 7.2. Primary token và impersonation token

Một process thường có **primary token**, nhưng một thread có thể được cho phép **impersonate** một principal khác để truy cập tài nguyên dưới ngữ cảnh đó. Bởi vậy “process owner là A” không đủ để khẳng định mọi thao tác của mọi thread đều luôn được đánh giá dưới A.

Impersonation xuất hiện trong các tình huống như network server, Windows service và ứng dụng phục vụ nhiều người dùng. Người mới nên nắm nguyên tắc: **kiểm tra ngữ cảnh bảo mật thực sự được sử dụng tại điểm truy cập**, không suy từ một thông tin hiển thị duy nhất.

## 8. Windows: quan sát token bằng whoami

Trong CMD hoặc PowerShell **trên Windows**, `whoami.exe` có các tùy chọn chẩn đoán hữu ích:

~~~bat
whoami
whoami /user
whoami /groups
whoami /priv
~~~

| Lệnh | Thông tin thường nhận được |
| --- | --- |
| `whoami` | Tên domain/account trong ngữ cảnh command |
| `whoami /user` | User SID |
| `whoami /groups` | Các group SIDs và thuộc tính tương ứng |
| `whoami /priv` | Các privilege names và trạng thái |
| `whoami /all` | Nhiều trường token, có thể gồm thông tin nhạy cảm |

### 8.1. Không gộp group membership với elevated state

Trong `whoami /groups` có thể có Administrators SID nhưng mang thuộc tính **deny-only** hoặc không được dùng theo cách tương đương token nâng quyền. Khi đó, câu “process có Administrators trong danh sách nhóm” **không đủ** để nói process đang chạy elevated.

Ngược lại, việc token có một privilege ở trạng thái Disabled không có nghĩa process có thể tự do dùng privilege đó ngay tại thời điểm kiểm tra. Quyền bật/tắt privilege còn phụ thuộc token và cơ chế Windows.

### 8.2. Quan sát PowerShell WindowsIdentity

Trên Windows, trong PowerShell:

~~~powershell
# Chỉ đọc identity của ngữ cảnh thread hiện tại theo Windows API.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()

$identity.Name
$identity.User.Value
$identity.IsAuthenticated
~~~

`WindowsIdentity` là API Windows-specific. Trong PowerShell trên Linux/macOS không nên dùng nó làm cách portable để lấy UID; hãy sử dụng `id` và OS API thích hợp.

### 8.3. Không dump mọi token metadata vô điều kiện

`whoami /all`, `whoami /groups` hoặc log chứa SIDs có thể tiết lộ cấu trúc domain, local groups và thông tin quản trị nội bộ. Trong môi trường chia sẻ, chỉ xuất trường cần thiết; không đăng các log đó lên diễn đàn công khai.

## 9. User Account Control (UAC): đăng nhập Administrator không tự nâng mọi process

Trên các hệ Windows có UAC phù hợp, một tài khoản thuộc nhóm Administrators có thể có **token hạn chế** cho các ứng dụng bình thường và một token **elevated** được cấp sau khi đáp ứng cơ chế nâng quyền. Kết quả là hai cửa sổ PowerShell trông giống nhau nhưng quyền thao tác khác nhau.

~~~text
Tài khoản thuộc Administrators
            |
            +-- Process thường
            |      (filtered / limited token)
            |          |
            |          +--> Ghi system folder có thể bị từ chối
            |
            +-- Run as administrator + UAC
                   (elevated token khi được chấp thuận)
                       |
                       +--> Một số thao tác quản trị được phép hơn
~~~

Đây là mô hình điển hình, không phải mọi account/Windows edition/enterprise policy đều có cùng bước nhắc UAC. “Run as administrator” cũng **không phải** cấp quyền vô hạn vượt qua mọi ACL, bảo vệ hệ thống hoặc chính sách ứng dụng.

### 9.1. Cách xem kết quả một quyền cụ thể

~~~bat
whoami /groups
whoami /priv
~~~

Chạy cùng lệnh trong PowerShell/CMD thường và phiên elevated riêng (nếu tổ chức cho phép), rồi so sánh **các thuộc tính token thực tế**, thay vì chỉ dựa trên tiêu đề cửa sổ.

Bài học này **không yêu cầu mở phiên elevated**; nếu không có quyền hoặc không cần, chỉ quan sát phiên đang dùng.

### 9.2. Membership, elevation và authorization không phải một

| Câu hỏi | Không thể quyết định chỉ từ |
| --- | --- |
| Account có thuộc Administrators không? | Chữ “Administrator” trong cửa sổ |
| Process hiện đang elevated không? | Tên tài khoản hoặc môi trường `USERNAME` |
| Process sửa được file X không? | Có elevation mà không xét DACL/IL/policy |
| Service được phép restart không? | Có quyền truy cập file thực thi service |

### 9.3. Kiểm tra role trong PowerShell có giới hạn

~~~powershell
# Chỉ áp dụng trên Windows; xem membership enabled của current context.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

$principal.IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
~~~

Kết quả là một phép kiểm tra **role membership hiệu lực theo API đó**, không phải bài kiểm tra tổng quát “mọi thao tác quản trị sẽ thành công”. Một số ngữ cảnh đặc biệt, policy hoặc ACL còn có thể từ chối. Nếu bạn đang dùng Windows PowerShell phiên bản cũ hoặc môi trường không hỗ trợ cú pháp `::new`, cần dùng cú pháp constructor phù hợp.

## 10. Windows privileges, integrity level và ACL cùng tham gia quyết định

Windows có những **privileges** hệ thống (ví dụ quyền liên quan backup/restore hoặc quản lý một số đối tượng) khác với **permissions** trên một file hay registry key.

- **Privilege**: khả năng đặc biệt được hệ thống cho phép trong token, có điều kiện sử dụng/enable.
- **Discretionary ACL (DACL)**: quyền được gán cho principal/SID trên một đối tượng bảo mật.
- **Integrity level (IL)**: mức tin cậy/toàn vẹn dùng trong các quy tắc Mandatory Integrity Control.
- **Additional policy**: AppContainer, restricted token, protection, endpoint policy hoặc ứng dụng riêng.

### 10.1. Có privilege không tự được cấp mọi file permission

Một privilege như `SeBackupPrivilege` có các ngữ nghĩa truy cập đặc biệt khi được sử dụng đúng qua API/điều kiện, nhưng sự hiện diện hoặc trạng thái Disabled trong token không chứng minh người dùng đang có quyền đọc mọi file qua lệnh thông thường. Không gộp **privilege** với entry trong DACL.

### 10.2. Integrity level có thể ngăn thao tác ghi

Một process low-integrity có thể bị hạn chế ghi vào đối tượng medium/high-integrity ngay cả khi DACL có vẻ cho phép. Windows thường áp dụng các chính sách như **no-write-up** theo Mandatory Integrity Control; quy tắc chi tiết phụ thuộc đối tượng và mandatory label.

Có thể quan sát integrity group thông qua `whoami /groups` trên nhiều hệ Windows. Đừng coi nhãn “High Mandatory Level” là toàn bộ bài kiểm tra permission.

### 10.3. Quyết định quyền là kết quả của nhiều điều kiện

~~~text
Windows access request:
  Token (user SID / groups / privileges / integrity / restrictions)
                      |
                      v
       Security descriptor of resource
           (owner, DACL, mandatory label, ...)
                      |
                      v
        OS security reference monitor
                      |
               Allow / Deny
      + additional app/policy conditions
~~~

Nếu một lệnh được từ chối, cần xác định **lệnh đang yêu cầu quyền gì trên tài nguyên nào** trước khi khuyên “chạy Administrator”. Tăng quyền quá sớm có thể che thiết kế sai về đường dẫn, ACL hoặc service account.

## 11. Windows services, scheduled tasks và danh tính không phải người dùng desktop

Một Windows service có thể chạy dưới các account như **LocalSystem**, **LocalService**, **NetworkService**, service account chuyên biệt, virtual account hoặc domain-managed service account. Danh tính/khả năng truy cập resource của các account này khác nhau.

| Ví dụ loại account | Điều cần lưu ý |
| --- | --- |
| LocalSystem | Có quyền local cao trong một số ngữ cảnh; không đồng nghĩa mọi kết nối mạng dùng danh tính desktop user |
| LocalService | Quyền local hạn chế; khả năng network theo cơ chế của tài khoản |
| NetworkService | Quyền local hạn chế hơn System, network identity có quy tắc riêng |
| Virtual service account | Danh tính gắn với service, thường có SID phục vụ ACL isolation |
| Domain/service account | Quyền local và network theo account, token, policy và credential management |

Đừng suy “service do tôi cài nên nó chạy dưới tài khoản tôi”. Service Control Manager và cấu hình dịch vụ mới quyết định account/process context.

### 11.1. Quyền đọc file và quyền điều khiển service là khác nhau

Một người dùng có thể đọc executable của service nhưng **không có quyền stop/start hoặc thay cấu hình service**. Mặt khác, service account có thể được cấp quyền đọc riêng một data folder mà desktop user không được đọc.

### 11.2. Scheduled task cũng có token riêng

Task Scheduler có thể chạy dưới account đã cấu hình, trong kiểu logon nhất định và với tùy chọn như **Run with highest privileges** trong những điều kiện phù hợp. Trạng thái “highest privileges” không làm task trở thành một danh tính tùy ý; nó phụ thuộc account, policy, UAC và quyền mà OS cấp.

### 11.3. Chẩn đoán chỉ đọc trước khi đổi cấu hình

Trong PowerShell trên Windows:

~~~powershell
# Chỉ xem thuộc tính được phép truy vấn của một service có thật.
# Thay 'Spooler' bằng tên service được phép quan sát.
Get-CimInstance Win32_Service -Filter "Name='Spooler'" |
    Select-Object Name, State, StartName, ProcessId
~~~

`StartName` mô tả account cấu hình của service; nó không thay thế việc kiểm tra **token của process thực sự** nếu cần xác minh quyền. Truy vấn CIM có thể bị từ chối tùy policy và Windows edition.

## 12. Tiến trình con thường kế thừa security context, nhưng không luôn giống hệt

Khi một shell khởi chạy lệnh con, nhiều hệ điều hành tạo process child với credentials mặc định từ parent theo cơ chế phù hợp.

~~~text
Bash hoặc PowerShell thường
       |
       +--> tool.exe / program
                |
                +--> nhận credentials/token
                     theo quy tắc tạo process
~~~

Nhưng không được biến nhận xét này thành một quy tắc tuyệt đối. Cơ chế sau có thể thay đổi danh tính hoặc quyền của process mới:

- Unix-like: `sudo`, `su`, set-user-ID/set-group-ID executable, capabilities, service manager, namespaces.
- Windows: CreateProcessAsUser/WithLogonW và các API tương đương, UAC elevation, service/task scheduler, restricted token, impersonation.
- Containers/orchestrators: user mapping, identity do launcher/sandbox cấp, seccomp/capability policy.
- Remote execution: SSH, WinRM hoặc agent dùng account và authentication context của phía remote.

### 12.1. Environment inheritance khác security identity inheritance

Một process con có thể nhận `PATH`, `HOME`, `USERNAME` từ parent, nhưng những chuỗi đó **không phải cơ chế để tự thay access token hay UID**.

~~~bash
# Chỉ thay text trong environment của lệnh con, KHÔNG tự đổi UID.
USER=administrator id -u
~~~

Nếu OS không có thao tác đổi credential được phép, `id -u` vẫn phản ánh effective UID thực tế, không lấy chữ `administrator` từ environment.

### 12.2. Process cha đổi environment không đổi token của con đã chạy

Chỉnh `PATH` hoặc một biến user name trong parent sau khi child được tạo không làm child thay token, effective UID hoặc group list. Cần phân biệt **định danh bảo mật** và **dữ liệu cấu hình**.

### 12.3. Process parent không nhất thiết là người chịu quyền cho child

Sau khi child được tạo, access checks cho thao tác do child thực hiện dựa trên credentials/token hiệu lực của **child hoặc thread**, không đơn giản “mượn toàn bộ quyền của parent mãi mãi”. Child có thể giảm quyền, impersonate hoặc bị sandbox áp thêm restrictions.

## 13. sudo, su, runas và elevation: thay đổi có điều kiện

Một số lệnh có thể **yêu cầu** hệ thống khởi chạy command dưới danh tính hoặc security context khác:

| Nền tảng | Ví dụ | Điểm cần hiểu |
| --- | --- | --- |
| Unix-like | `sudo command` | Dùng chính sách sudo và xác thực/ngữ cảnh được phép |
| Unix-like | `su user` | Yêu cầu chuyển danh tính theo cơ chế `su` |
| Unix-like | `sudo -u serviceuser command` | Chạy dưới account đã được chính sách cho phép |
| Windows | Run as administrator | Yêu cầu UAC/elevation theo account/policy |
| Windows | `runas /user:... command` | Chạy với account khác theo cơ chế credential được phép |
| Windows | Service/Task Scheduler | Account, token và quyền được cấu hình bởi manager |

Các cách này **không phải một nhóm lệnh đồng nghĩa**. `sudo` có thể thay UID và có chính sách environment riêng; `runas` chọn account khác mà không nhất thiết tạo một token elevated kiểu Administrator; UAC elevation có thể dùng cùng account nhưng token khác.

### 13.1. Không chạy toàn bộ shell elevated khi chỉ một thao tác cần quyền

Nếu một công cụ chỉ cần ghi một file do hệ thống quản lý, nên thiết kế một bước riêng với quyền cần thiết, thay vì chạy cả pipeline build hoặc IDE dưới Administrator/root. Điều này giảm phạm vi ảnh hưởng nếu tool/extension/script khác có bug.

### 13.2. sudo không đảm bảo giữ nguyên PATH và HOME

`sudo` có thể áp dụng chính sách `env_reset`, `secure_path` hoặc các thiết lập khác theo hệ thống. Kết quả `PATH`/`HOME` ở lệnh chạy qua sudo có thể khác shell ban đầu. Điều này **không chứng minh UID không đổi**; môi trường và credentials là hai chiều khác nhau.

### 13.3. Thử nghiệm cần quyền không nên được suy từ tài khoản

Bài học này không yêu cầu người học nhập password, chạy `sudo` hoặc mở Administrator. Nếu nhiệm vụ thực tế cần quyền cao, hãy xác minh scope và cơ chế ủy quyền của tổ chức trước; không tìm cách vô hiệu UAC, ACL hay security policy.

## 14. Unix: mode bits trên file/directory và identity của process

Ví dụ một file trên Unix-like có thể được hiển thị:

~~~text
-rw-r----- 1 alice dev 1024 Dec  4  report.txt
~~~

Trong dạng permission cơ bản, các cột `-rw-r-----` có ý nghĩa:

~~~text
-  rw-  r--  ---
|   |    |    |
|   |    |    +-- other: không được cấp read/write/execute qua mode bits
|   |    +------- group: read
|   +------------ owner: read + write
+---------------- file type
~~~

Đây chỉ là **một phần** của cơ chế truy cập. Nếu filesystem hỗ trợ POSIX ACL, mandatory policy, capabilities hoặc có mount options, kết quả thực tế có thể khác điều bạn suy từ chín ký tự mode bits.

### 14.1. Cách quan sát read-only

~~~bash
# Chỉ đọc metadata, không đổi permission.
ls -l -- "report.txt"
stat -- "report.txt"
~~~

`--` giúp kết thúc phần options cho tên file bắt đầu bằng dấu trừ, trên những triển khai hỗ trợ. `stat` có các option/định dạng khác nhau giữa GNU/Linux và BSD/macOS; không coi mọi output của hai hệ hoàn toàn giống nhau.

### 14.2. Quyền directory khác quyền file

Đối với directory Unix-like:

- `r`: thường cho phép đọc danh sách tên entry.
- `w`: thường tham gia quyền tạo/xóa/đổi tên entry **khi có quyền search/execute phù hợp**.
- `x`: quyền search/traverse qua directory.

Một process có thể có quyền đọc nội dung của một file theo mode bits nhưng vẫn **không mở được file bằng path** vì một thư mục cha thiếu search/execute permission.

### 14.3. Xóa file thường phụ thuộc quyền directory

Trên Unix-like, việc xóa một file thường được kiểm tra đối với **directory chứa entry** (cùng các rule sticky bit/policy), không đơn giản chỉ xét file có writable bit hay không. Vì vậy “file read-only nên không xóa được” là kết luận không đầy đủ.

### 14.4. Quyền thực thi file không tự bảo đảm chạy thành công

Ngay cả khi mode bits có `x`, process vẫn có thể không chạy executable vì format sai, interpreter thiếu, mount `noexec`, MAC policy, dependency thiếu hoặc ràng buộc khác. Shell script còn có ngữ nghĩa liên quan interpreter và shebang.

## 15. Windows: NTFS ACL và access check cho tài nguyên

Windows NTFS thường dùng **Access Control Lists (ACLs)** chi tiết hơn một bộ ba owner/group/other đơn giản. Mỗi ACE trong DACL có thể cấp hoặc từ chối những quyền nhất định cho SID hoặc group.

Ví dụ quyền có thể bao gồm read, write, execute, modify, delete, change permissions hoặc take ownership (tên/bit cụ thể phụ thuộc object và công cụ hiển thị).

~~~text
Windows process access token
       |
       +-- User SID
       +-- Enabled group SIDs
       +-- Privileges, integrity, restrictions
                     |
                     v
            File security descriptor
                DACL / owner / label
                     |
                     v
          Access check: allow / deny
~~~

### 15.1. Đọc ACL bằng PowerShell, không sửa

~~~powershell
# Chỉ quan sát tệp hoặc thư mục do mình có quyền đọc metadata.
Get-Acl -LiteralPath 'C:\Users\Public' |
    Select-Object Owner, AccessToString
~~~

`Get-Acl` chỉ đọc thông tin ACL theo API/cấp quyền hiện có. Một số đường dẫn và một số thuộc tính có thể không đọc được tùy policy/đối tượng. Path này chỉ minh họa; xác minh có tồn tại trên máy đích.

Có thể xem bằng command-line trên Windows:

~~~bat
icacls "C:\Users\Public"
~~~

**Không dùng** `icacls /grant`, `/reset` hoặc `/inheritance` chỉ để quan sát. Chúng là các thao tác thay đổi security configuration.

### 15.2. Access Denied không tự có nghĩa “cần Administrator”

Có thể xảy ra do DACL từ chối, share permissions, file đang bị khóa, process integrity thấp, policy của ứng dụng, hoặc do account khác sở hữu tài nguyên. Thay vì chạy elevated ngay, hãy xác định **đường dẫn thực và loại quyền chính xác đang bị từ chối**.

### 15.3. Windows share permissions và NTFS permissions có thể cùng giới hạn

Khi truy cập file qua SMB/share, việc truy cập có thể bị giới hạn bởi **share permissions** và NTFS ACL cùng ngữ cảnh authentication tới server. Bởi vậy một process đọc được file local không chắc đọc được cùng dữ liệu qua share UNC; remote server nhìn thấy danh tính/authentication context riêng.

### 15.4. Owner không mặc nhiên là quyền read/write mọi lúc

Quyền sở hữu đối tượng ảnh hưởng khả năng điều chỉnh security descriptor theo quy tắc Windows, nhưng không nên đơn giản hóa thành “owner luôn đọc được mọi byte bất chấp DACL/policy”. Owner và access check cho thao tác cụ thể là hai vấn đề cần tách.

## 16. Không có một quyền “toàn cục” cho mọi thao tác

Câu “process có quyền” chỉ có ý nghĩa nếu bổ sung: **principal/security context nào**, **resource nào**, **operation nào**, **trên host/namespace nào** và **policy nào đang có hiệu lực**.

| Thao tác | Cơ chế có thể liên quan |
| --- | --- |
| Đọc file local Linux | Effective/filesystem credentials, groups, mode/ACL, mount, MAC |
| Đọc NTFS file | Token SIDs/privileges, DACL, integrity, restrictions |
| Gửi signal cho process Unix | Credential, capability, loại signal, policy |
| Dừng Windows service | Quyền trên service object và security token |
| Gọi REST API | Network access, xác thực và authorization của ứng dụng |
| Đọc object cloud | Identity/cloud IAM role, resource policy và điều kiện |
| Mở file qua SMB | Network authentication, share permissions, NTFS ACL |

### 16.1. UID, GID và SID khác role nghiệp vụ

Có UID 1001 hoặc Windows SID S-... không tự xác định process là “editor” trong ứng dụng. Role ứng dụng có thể đến từ database, JWT, identity provider hoặc cơ chế policy riêng.

### 16.2. Admin/root cũng có giới hạn

Root trong một container chưa chắc sửa được host filesystem; Administrator elevated trên Windows chưa chắc truy cập được share nếu network credentials/ACL không cho phép. **Quyền được quyết định tại điểm truy cập**, không chỉ bằng tên role.

## 17. Đường dẫn và danh tính cùng quyết định khả năng mở file

Giả sử một service cần đọc:

~~~text
/var/lib/myapp/config/settings.json
~~~

Trên Unix-like, việc mở bằng pathname còn phụ thuộc khả năng traverse từng directory cha, file tồn tại, symlink resolution, effective credentials/ACL, mount state, MAC/sandbox policy và những thay đổi đồng thời.

### 17.1. Kiểm tra mode ở file cuối không đủ

~~~bash
# Chỉ xem metadata của các directory trong một đường dẫn giả định.
ls -ld -- /var /var/lib /var/lib/myapp /var/lib/myapp/config
ls -l -- /var/lib/myapp/config/settings.json
~~~

Nếu có “Permission denied” hoặc “No such file”, đây là thông tin chẩn đoán. Không sửa permission của directory hệ thống để thực hành.

### 17.2. Path trong biến môi trường không tự cấp quyền

~~~bash
APP_CONFIG=/var/lib/myapp/config/settings.json
~~~

Đây chỉ là **text pathname**. Process cần được phép mở file thực tế theo OS/security policy; đặt một tên biến hay đổi chuỗi trong biến không thay credentials.

### 17.3. Kiểm tra sơ bộ không thay thế thao tác I/O thật

Trên Unix-like, `test -r file` kiểm tra sơ bộ; trên PowerShell, `Test-Path` giúp kiểm tra tồn tại theo provider. Ngay cả khi phép thử trả true, object/ACL có thể đổi trước khi operation thật chạy, hoặc operation cần loại quyền khác. Code production phải xử lý lỗi **ngay ở thao tác mở/đọc/ghi**.

## 18. Environment variables không là bằng chứng danh tính

Các biến `USER`, `LOGNAME`, `HOME`, `USERNAME`, `USERPROFILE`, `PATH` là dữ liệu cấu hình **có thể được shell/launcher sửa**; không phải chứng cứ xác thực.

~~~bash
# Không tự đổi effective UID của process chạy id.
USER=someone_else id -u
~~~

Trên Windows, `$env:USERNAME` có thể khác tên tài khoản trong access token do launcher/app gán biến, còn `[Security.Principal.WindowsIdentity]::GetCurrent().Name` phản ánh identity theo Windows API.

### 18.1. Không cấp quyền dựa trên giá trị environment

~~~bash
# Anti-pattern: kiểm tra một string dễ bị chỉnh sửa.
if [[ "$USER" == "admin" ]]; then
    echo "Assume access"
fi
~~~

Tương tự:

~~~powershell
# Anti-pattern: không chứng minh token đang elevated.
if ($env:USERNAME -eq 'Administrator') {
    'Assume elevated'
}
~~~

Đúng hơn là để OS thực hiện access check hoặc kiểm tra authorization qua API/policy chuyên dụng, rồi xử lý kết quả. Đừng tự đặt một bộ phân quyền dựa trên tên biến.

### 18.2. HOME/USERPROFILE vẫn hữu ích để xác định path

Những biến này có thể hướng ứng dụng tới vị trí dữ liệu cá nhân, nhưng **không cấp read/write permission** cho path đó. Nếu script có quyền cao sử dụng một path do bên khác điều khiển, cần đánh giá ownership, symlink/reparse points, ACL và nguy cơ ghi vào mục tiêu sai.

## 19. PATH, executable và nguy cơ chạy code dưới quyền cao

Một process tìm command theo `PATH` hoặc cơ chế command resolution của shell/OS. Nếu process có đặc quyền cao mà gọi executable **do bên không tin cậy kiểm soát**, code đó có thể chạy dưới chính security context của process.

~~~text
Process có quyền cao
       |
       +-- gọi tên command chung chung
               |
               +-- search order / PATH
                       |
                       +-- executable ở directory không tin cậy
                                  |
                                  +-- code chạy với quyền của process
~~~

### 19.1. Quan sát cách Bash tìm lệnh

~~~bash
command -v mytool
type -a mytool
~~~

`type -a` có thể hiển thị alias/function/executable trùng tên, tùy session. Nó không tự xác minh publisher, owner, mode hoặc nội dung executable.

### 19.2. Quan sát PowerShell command resolution

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
Get-Command mytool -CommandType Application -All -ErrorAction SilentlyContinue
~~~

PowerShell có alias, function, cmdlet và application precedence. `Get-Command` giúp biết tên đang được giải quyết ra sao; chưa đủ chứng minh binary đáng tin.

### 19.3. Permission denied khác command not found

- `command not found`: có thể liên quan PATH, installation, quoting, command name.
- `Permission denied`: có thể liên quan execute permission, file ACL, mount, policy hoặc directory traversal.
- `Access denied` khi ghi file: liên quan token/credentials và quyền trên resource, không tự do thiếu PATH.

Đừng thay PATH hoặc nâng quyền mù quáng khi chưa xác định loại lỗi.

## 20. Redirection và pipeline: tiến trình nào mở tài nguyên?

Các shell có thể thiết lập redirection trước khi chạy command. Điều này ảnh hưởng **security context được dùng để mở file output**.

### 20.1. Ví dụ Bash về sudo và dấu >

~~~bash
# Ví dụ minh họa, KHÔNG chạy với protected path:
# sudo some-command > /protected/output.txt
~~~

Shell hiện tại thường thiết lập `> /protected/output.txt`, trong khi `sudo` áp dụng cho `some-command`. Vì vậy phần output có thể bị từ chối theo quyền của **shell gọi lệnh**, dù command bên trong có thể chạy bằng sudo.

### 20.2. Pipeline có nhiều security contexts

~~~bash
producer | filter | consumer
~~~

Mỗi công đoạn có thể là process khác (hoặc một shell construct) với credentials được xác lập tại thời điểm thực thi. Một giai đoạn được nâng quyền không bảo đảm những giai đoạn còn lại cũng có quyền đó.

### 20.3. PowerShell output redirection dùng quyền của caller

Một PowerShell process không elevated gọi `Out-File` tới system folder có thể bị từ chối tại chính operation ghi. Chạy native child dưới account khác không tự cấp token của child cho PowerShell parent.

### 20.4. Stream handling không phải access control

`2>$null`, `2>nul` hoặc ghi stderr vào file chỉ thay nơi dữ liệu đi tới. Chúng không tăng UID, Windows token, privilege hay sửa ACL.

## 21. Quyền hiệu lực: không suy bằng một điều kiện đơn giản

Khi cần biết process có mở được file, gửi signal hay thay service không, phải xét credentials của process/thread, object thực, symlink/path, ACL/mode, mount, sandbox, network authentication và những thay đổi đồng thời.

### 21.1. Time-of-check to time-of-use (TOCTOU)

~~~text
T0: Kiểm tra file tồn tại và có vẻ đọc được
T1: File/symlink/ACL bị thay đổi
T2: Process mở file thực tế
~~~

Preflight check tại T0 **không cam kết** thao tác T2 thành công hoặc truy cập đúng object. Ứng dụng nhạy cảm cần API mở file theo handle và kỹ thuật chống race theo OS, thay vì chỉ `Test-Path`/`test -r` rồi tin tuyệt đối.

### 21.2. Không sửa quyền quá rộng cho lỗi mơ hồ

Phản xạ `chmod 777` hoặc `icacls /grant Everyone:F` thường mở phạm vi truy cập quá rộng. Bài học **không yêu cầu** chạy các lệnh đó. Xác định principal, resource, operation trước, rồi chỉ cấp permission tối thiểu cần thiết qua quy trình được duyệt.

### 21.3. Quyền xem metadata cũng bị giới hạn

`ps`, `Get-Acl` và `/proc` có thể từ chối hoặc ẩn thông tin. Không tự động nâng quyền chỉ để có thêm dữ liệu chẩn đoán; phải cân nhắc dữ liệu thực sự cần và policy của host.

## 22. Container, user namespace và Linux capabilities

Một Linux container vẫn chạy các process được kernel host quản lý, nhưng có thể được đặt trong **namespace** và **security boundaries** khiến các con số danh tính bên trong khác cách host nhìn nhận.

### 22.1. Root trong container không luôn là root của host

~~~text
Trong container/user namespace:
  UID 0 (root theo góc nhìn bên trong)
             |
             +-- UID mapping ở host
             |
             +-- Capability bounding set
             +-- Mount + namespace restrictions
             +-- LSM / seccomp / orchestrator policy

Kết quả: không suy từ "id -u = 0" rằng
process có toàn quyền trên host.
~~~

Trong **rootless container** hoặc user namespace, UID 0 bên trong có thể được ánh xạ tới một UID không có đặc quyền trên host. Ngay cả container chạy dưới host root cũng có thể bị giảm capabilities hoặc bị policy ngăn thao tác.

### 22.2. Capability là cách tách bớt quyền của root

Linux có cơ chế **capabilities**, chia một số quyền hệ thống thành các đơn vị cụ thể thay vì một nhãn root duy nhất. Một process có thể có capability liên quan một loại operation nhưng không có các capability khác.

Không phải cứ thiếu một capability thì mọi thao tác cùng tên đều luôn thất bại: còn các cơ chế cấu hình hệ thống, namespace, policy và loại tài nguyên. Muốn hiểu quyền thực, phải xét operation và credential/capability set đúng thời điểm.

### 22.3. Chẩn đoán read-only trong Linux container

~~~bash
id
id -u
id -G

# Nếu procfs hiện diện và có quyền đọc:
grep -E '^(Uid|Gid|Groups|CapEff|CapBnd):' "/proc/$$/status"
~~~

`CapEff` và `CapBnd` là những biểu diễn capability-set dạng bitmask trên Linux, **không tự dịch thành tên capability hoặc quyền tổng quát**. Bài này chỉ dùng để nhận biết rằng UID/GID không phải toàn bộ security context.

### 22.4. Container identity khác cloud identity

Một Pod có thể chạy UID/GID cố định nhưng còn sử dụng cloud workload identity để gọi API bên ngoài. Unix UID điều khiển nhiều quyền OS bên trong, còn cloud IAM role/token xác định quyền đối với dịch vụ cloud; hai hệ thống phân quyền **không tự đồng nhất**.

## 23. CI/CD: job identity, runner identity và artifact permissions

Một pipeline thường có nhiều lớp:

~~~text
CI control plane
        |
        +-- cấp job / secrets / workspace
                   |
                   v
             Runner/agent process
                   |
                   +-- shell (Bash / PowerShell / CMD)
                           |
                           +-- build command
                           |
                           +-- artifact writer
                           |
                           +-- deployment client
~~~

Các lớp này có thể sử dụng **nhiều loại danh tính**:

| Lớp | Ví dụ credential cần quan sát |
| --- | --- |
| Runner trên Linux | UID/GID/groups của service account hoặc container user |
| Runner trên Windows | Windows token của service/task process |
| Git hosting | Job token/permissions do CI cấp |
| Container registry | Registry credential hoặc workload identity |
| Cloud deployment | IAM/workload identity với scope theo môi trường |

### 23.1. “Chạy được trên máy tôi” khác runner identity

Developer có thể đọc `$HOME/.ssh` hoặc thư mục user, nhưng CI runner chạy dưới account riêng. Một lệnh chỉ thành công ở terminal cá nhân không chứng minh runner có cùng quyền đọc/ghi, cùng group membership hoặc cùng HOME.

### 23.2. Không nâng quyền runner một cách toàn cục

Nếu một build step chỉ cần quyền ghi workspace, không nên chạy toàn CI agent với root/Administrator để tránh lỗi. Thay vào đó xác minh workspace ownership/ACL và service account, rồi cấp **quyền hẹp nhất** theo chính sách.

### 23.3. File được tạo ra mang ownership theo process thực thi

Artifact được tạo trong container hoặc CI có thể thuộc UID/GID mà máy host không map giống user developer. Trên Windows, file tạo ra có ACL/owner theo token và inheritance của directory đích. Điều này giải thích lỗi “build xong nhưng cleanup ở bước khác không xóa được file”.

### 23.4. Secret của CI không đổi OS identity

Biến như `DEPLOY_TOKEN` có thể cho phép xác thực đến API đích nhưng không làm runner thành root/Admin tại local OS. Tương tự, chạy shell elevated không tự cấp token cloud hợp lệ để deploy.

## 24. Service, scheduled job và sự lệch quyền theo thời điểm

Một service hoặc scheduled job thường chạy không có terminal tương tác; chúng nhận credentials, working directory và environment theo launcher/scheduler.

### 24.1. Không giả định HOME của service là HOME của developer

Linux systemd service có thể chạy dưới user được cấu hình bằng `User=` và có environment/working directory riêng. Windows service có `StartName`/service account riêng. Cả hai không mặc định source dotfiles của shell developer.

### 24.2. Quyền một thư mục có thể khác khi service restart

Nếu user/group membership, ACL, token hoặc service configuration thay đổi, **process đã chạy từ trước** có thể giữ credentials/group list cũ; process mới tạo sau restart có thể nhận thông tin khác. Điều này tương tự environment inheritance nhưng là **security state**, không thể chữa đơn giản bằng `export USER=...`.

### 24.3. Không dùng desktop admin để kiểm tra thay cho service

Một administrator mở tệp thành công không chứng minh service account có quyền. Nên dùng cơ chế chẩn đoán được phê duyệt của service trong đúng security context hoặc kiểm tra ACL/account, không yêu cầu service chạy elevated chỉ để tránh một lỗi chẩn đoán.

### 24.4. Log cần ghi nhận identity khi cần thiết, nhưng không phơi bày quá mức

Một service có thể log tên account, PID và operation thất bại, nhưng không nên dump token, environment chứa secret hoặc toàn bộ directory tree. Cân bằng khả năng điều tra với bảo mật dữ liệu nội bộ.

## 25. Kết nối từ xa: user local không tự là user remote

Khi gọi SSH hoặc WinRM/PowerShell Remoting, command có thể chạy trong **security context trên remote host**, khác hẳn process client local.

~~~text
Máy A, local shell (UID A / token A)
          |
          +-- SSH / WinRM client
                    |
                    v
             Máy B, remote service
                    |
                    +-- xác thực user/credential
                    |
                    +-- tạo remote process/context B
                              |
                              +-- access check trên tài nguyên máy B
~~~

### 25.1. SSH username và remote effective UID

Một SSH command có thể dùng tài khoản đăng nhập trên server, nhưng remote script vẫn có thể thay effective UID theo những cơ chế hợp lệ, hoặc bị restricted environment. Kiểm tra `id`/**process identity ở server** nếu cần, không dùng `id` trên laptop để đoán.

~~~bash
# Chỉ minh họa lời gọi; không yêu cầu có remote server.
# ssh example-host 'id -u; id -un; id -G'
~~~

### 25.2. WinRM và credential delegation

PowerShell Remoting trên Windows có thể chạy lệnh qua WinRM với identity/token được thiết lập theo authentication mechanism và endpoint/session configuration. Quyền truy cập **remote resource thứ hai** từ remote session còn liên quan credential delegation và policy, thường được gọi là vấn đề “second hop”.

Không suy một remote session có thể dùng mọi credential và quyền network giống phiên đăng nhập desktop. Phải dùng cơ chế delegation/identity được tổ chức cho phép.

### 25.3. Nhiều lớp authorization trong remote operation

Một lệnh “copy file từ server” có thể cần:

1. Quyền xác thực kết nối remote.
2. Quyền chạy command trong endpoint.
3. Quyền đọc file theo process/token trên server.
4. Quyền ghi vào nơi nhận (local/remote).
5. Quyền network/share nếu có bước qua host thứ ba.

Được phép ở một lớp không chứng minh các lớp còn lại đều cho phép.

## 26. Quy trình chẩn đoán khi gặp Permission denied / Access denied

Dùng trình tự sau trước khi thay đổi quyền:

1. **Xác định operation thật:** read, write, execute, delete, signal, service control, bind hay gọi API?
2. **Xác định resource:** full path, file/dir, process PID, service, registry key, network endpoint.
3. **Xác định process phát yêu cầu:** command nào, PID nào, là shell hay native child?
4. **Xác định OS/host/namespace:** Linux, macOS, Windows, container, WSL hay remote.
5. **Đọc credentials đúng process:** UID/EUID/GID/groups trên Unix; token user/groups/privileges/IL trên Windows.
6. **Kiểm tra quyền của resource:** mode/ACL/parent directories/share permissions, theo quyền quan sát được phép.
7. **Kiểm tra policy bổ sung:** SELinux/AppArmor, mount, sandbox, UAC/MIC, app policy hoặc cloud IAM.
8. **Kiểm tra launcher:** CI runner, systemd, Task Scheduler, Windows service, SSH/WinRM account.
9. **Kiểm tra path và executable:** command có đúng binary? symlink có dẫn tới resource khác?
10. **Phân biệt cấu hình và credentials:** `HOME`/`USERNAME`/`PATH` chỉ là text environment.
11. **Thử operation nhỏ và an toàn trong đúng context**, nếu được phép, và ghi nhận mã lỗi thật.
12. **Chọn thay đổi hẹp nhất:** đổi target/path, sửa ACL đúng principal hoặc thay cấu hình service theo policy.
13. **Chuẩn bị rollback** nếu phải đổi permission/owner/service configuration.
14. **Xác minh sau thay đổi trong process mới đúng identity**, không chỉ terminal cá nhân.

### 26.1. Bảng triệu chứng – nguyên nhân thường gặp

| Triệu chứng | Khả năng nguyên nhân | Không nên làm ngay |
| --- | --- | --- |
| Shell thấy file, service không đọc được | Khác UID/token/group/ACL | Chạy service thành Administrator vô điều kiện |
| File có read bit, vẫn không mở được | Parent dir, ACL/MAC/mount hoặc race | Chỉ `chmod 644` file |
| Windows account thuộc Administrators, command bị từ chối | UAC filtered token hoặc ACL/policy | Kết luận máy hỏng |
| CI tạo file, developer không xóa được | Artifact owner/mode hoặc NTFS ACL | `chmod -R 777` toàn workspace |
| SSH command không truy cập network share | Remote identity/delegation | Giả định credential local được chuyển nguyên |
| Container báo root nhưng không sửa host file | Namespace/capability/mount policy | Tắt hết sandbox để thử |
| Lệnh không tìm thấy executable | PATH/installation/lookup | Tăng quyền root/Admin |
| CMD/PowerShell process đọc được nhưng child không đọc được | Child token/account/context khác | Chỉnh `USERNAME` |
| Không đọc được ACL của process khác | Restriction/privacy policy | Dump secret hoặc vô hiệu endpoint security |
| API trả 403 nhưng local file đọc được | App/cloud authorization | Sửa local filesystem ACL |

### 26.2. Phân biệt lỗi do capability với lỗi do path

Trên Linux, một operation có thể bị chặn do thiếu capability, nhưng lỗi tương tự cũng có thể đến từ namespace hoặc policy khác. Đừng phỏng đoán từ một tên errno duy nhất; quan sát syscall/resource, identity và security logs theo quyền được cấp.

### 26.3. Mục tiêu là quyền cần thiết, không phải “nhiều quyền hơn”

Một đề xuất tốt cho quản trị viên phải nêu: **principal nào**, **resource nào**, **operation nào**, **tại sao cần**, **trong bao lâu**, **cách xác minh và rollback**. Chỉ nói “cho full access” là thiếu hợp đồng và tăng rủi ro.

## 27. Tình huống thực tế: cùng lệnh, quyền khác nhau

### 27.1. Developer đọc được file, Linux service thì không

Một developer đọc được `/var/lib/myapp/config/settings.json`, nhưng service chạy dưới `User=myapp` báo `Permission denied`.

**Phân tích:** UID/GID/group list của terminal và service khác nhau; quyền traverse directory cha, ACL, mount, SELinux/AppArmor và policy cũng có thể khác.

**Hướng xử lý:** xác minh service account và context thật của process, đọc metadata trên directory chain theo quyền được phép, rồi sửa đúng principal/resource/operation. Không chạy service dưới root hoặc làm file world-readable chỉ vì lỗi này.

### 27.2. Windows PowerShell thường bị từ chối, elevated thành công

Cùng một account thuộc Administrators có thể mở PowerShell với **filtered token** và một phiên elevated. Một thao tác quản trị thất bại ở phiên thường.

**Phân tích:** hai process có thể có group attributes, privileges và integrity level khác nhau.

**Hướng xử lý:** xem `whoami /user`, `whoami /groups`, `whoami /priv` nếu được phép; xác định ACL/operation cụ thể. Không nâng toàn bộ IDE, build pipeline hoặc trình duyệt chỉ vì một bước cần quyền cao.

### 27.3. CI container tạo file khiến host không xóa được

Runner container tạo artifact có UID/GID/ACL không khớp user developer trên host. Trong user namespace, UID 0 của container còn có thể ánh xạ khác trên host.

**Hướng xử lý:** kiểm tra runner user, mapping/mount, owner/ACL của artifact và workflow trao file. Thiết kế group/permission cho workspace trước khi chạy, thay vì `chmod -R 777`.

### 27.4. Windows service đọc local file nhưng không đọc SMB share

Service đọc `C:\App\Data` thành công nhưng không truy cập được `\\server\share\report.csv`.

**Phân tích:** NTFS access local khác network authentication, share permissions và ACL remote. Service account không tự dùng credential của user desktop.

**Hướng xử lý:** xác định service identity, network principal, delegation policy, share ACL và NTFS ACL của server. Không hard-code credential vào batch hoặc environment lâu dài.

### 27.5. Được thêm vào group nhưng shell cũ vẫn không có quyền

Admin thêm tài khoản Linux vào group dự án; shell mở trước đó vẫn có group list cũ.

**Phân tích:** supplementary groups là một phần process credentials, không tự động sửa chỉ vì group database mới thay.

**Hướng xử lý:** quan sát `id -G` trong session hiện tại, đối chiếu session mới khi được phép; không vô hiệu hóa file permissions để né việc tạo credentials mới.

### 27.6. Đổi USERNAME nhưng không thành Administrator

Một ứng dụng gán `$env:USERNAME='Administrator'` rồi thử ghi vào system directory và bị từ chối.

**Phân tích:** text environment không thay user SID, token privileges hoặc integrity.

**Hướng xử lý:** dùng Windows API lấy identity của current context và xử lý theo quyền thật. Đừng kiểm tra authorization bằng string `USERNAME`.

### 27.7. sudo command chạy nhưng chuyển hướng output bị từ chối

~~~bash
# Ví dụ không thực thi:
# sudo mytool > /protected/output.txt
~~~

**Phân tích:** shell thường thiết lập redirection trước khi chạy `sudo mytool`; file output được shell cố mở theo credentials của nó.

**Hướng xử lý:** xác định chủ thể mở file và cơ chế cấp quyền ghi hợp lệ thay vì tăng quyền cho cả script.

## 28. Lab chỉ đọc danh tính và quyền của process hiện tại

Không yêu cầu `sudo`, Administrator, thay owner/ACL hoặc sửa PATH. Chọn **một** nhóm lệnh theo OS; kết quả có thể khác ở container, WSL, terminal thường, CI và service.

### 28.1. Lab A — Bash trên Unix-like

~~~bash
printf 'Effective UID: '
id -u

printf 'Effective username: '
id -un

printf 'Effective GID: '
id -g

printf 'Group IDs: '
id -G

printf 'Full summary: '
id
~~~

**Quan sát:** cùng một effective UID xuất hiện như thế nào trong `id -u` và `id`? Có những supplementary groups nào? Những con số này **không** chứng minh process được đọc mọi file.

### 28.2. Lab B — Linux procfs, khi có sẵn

~~~bash
# Chỉ chạy trên Linux với procfs được phép đọc.
if [[ -r "/proc/$$/status" ]]; then
    grep -E '^(Uid|Gid|Groups):' "/proc/$$/status"
else
    printf 'procfs unavailable in this context\n'
fi
~~~

`Uid:`/`Gid:` trên Linux có thể gồm real/effective/saved/fs IDs. `$$` trong Bash có quy tắc riêng trong subshell; không dùng ví dụ này để khẳng định PID của mọi loại child.

### 28.3. Lab C — CMD hoặc PowerShell trên Windows

~~~bat
whoami /user
whoami /groups
whoami /priv
~~~

**Quan sát:** user SID, group attributes và privileges. Nếu có Administrators SID, nó đang enabled hay deny-only? Có mandatory integrity label? Không suy một SID hoặc privilege Disabled nghĩa là mọi access check sẽ thành công.

### 28.4. Lab D — WindowsIdentity trong PowerShell

~~~powershell
# Windows only, read-only:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()

[pscustomobject]@{
    Account = $identity.Name
    Sid     = $identity.User.Value
    Authenticated = $identity.IsAuthenticated
}
~~~

Không dùng `WindowsIdentity` để lấy Linux UID. Chỉ công bố SID/account khi log được phép chứa danh tính.

### 28.5. Lab E — Xem metadata của file do bạn sở hữu

Trên Unix-like:

~~~bash
ls -l -- "./my-lab-file.txt"
~~~

Trên Windows PowerShell:

~~~powershell
Get-Acl -LiteralPath '.\my-lab-file.txt' |
    Select-Object Owner, AccessToString
~~~

Thay bằng file lab tồn tại và được phép quan sát; nếu không có file thì **bỏ qua**, không cần tạo hay sửa permission. Kết quả chỉ là metadata; quyền I/O thật còn có thể bị giới hạn bởi policy khác.

### 28.6. Lab F — Câu hỏi về environment

Nếu biến `USER` có chữ `root` hay `USERNAME` có chữ `Administrator`, effective UID hoặc access token có tự thay không?

**Đáp án:** Không. Biến environment là text trong process; cần cơ chế bảo mật OS thích hợp để đổi credentials/token.

### 28.7. Bảng ghi nhận kết quả lab

| Quan sát | Nguồn | Không được kết luận |
| --- | --- | --- |
| EUID hoặc user SID | `id` hoặc Windows token API | Có mọi permission |
| Groups | `id -G` hoặc `whoami /groups` | Mỗi group đều được phép mọi operation |
| Privilege state | `whoami /priv` | Disabled privilege vẫn đang tác động |
| File mode/ACL | `ls -l` hoặc `Get-Acl` | Không có MAC/sandbox/share policy khác |
| Env USER/USERNAME | Shell environment | Credentials đã thay |
| PATH/command lookup | `type`/`Get-Command` | Binary đáng tin hoặc có quyền thực thi |

**Kết luận của lab:** không có một dòng output duy nhất chứng minh chính xác mọi quyền. Phải nối thông tin **process security context**, **resource** và **operation cụ thể**.

## 29. Bài tập tình huống và đáp án

### Bài tập A — Người dùng và process có giống nhau không?

Một người mở hai cửa sổ PowerShell bằng cùng tài khoản Windows; một cửa sổ được nâng quyền, cửa sổ kia không.

**Hỏi:** Có được mặc định chúng có cùng permissions không?

**Đáp án:** Không. Security tokens có thể khác group attributes, privilege state và integrity. Phải quan sát process thực và access check đối với resource đích.

### Bài tập B — UID hiệu lực

**Hỏi:** Trong một trường hợp set-user-ID hợp lệ, real UID và effective UID có buộc bằng nhau không?

**Đáp án:** Không. Cơ chế này có thể tạo process với EUID khác RUID. Linux còn có saved UID, FSUID, capabilities và policy tác động đến access checks.

### Bài tập C — id -G

~~~bash
id -G
~~~

**Hỏi:** Đây là bằng chứng file dự án có quyền read/write không?

**Đáp án:** Không. Nó cho biết group credentials theo công cụ, còn file permission phụ thuộc owner/mode/ACL, directories và policy liên quan.

### Bài tập D — Thay biến USER

~~~bash
USER=root id -u
~~~

**Hỏi:** Vì sao `id -u` không tự chuyển thành 0?

**Đáp án:** Biến environment chỉ là text; kernel process credentials không đổi khi gán chuỗi `USER`.

### Bài tập E — Shell parent và child

**Hỏi:** Một process cha đang chạy dưới user A có thể tự gán `USERNAME=B` để child được token B không?

**Đáp án:** Không. Identity/token được quyết định bởi OS process-creation mechanism, không phải tên biến environment.

### Bài tập F — Windows SID

**Hỏi:** Nếu local account bị xóa và tạo account mới cùng username, nó có chắc là cùng security principal không?

**Đáp án:** Không. Windows SID có thể khác; ACL cũ vẫn tham chiếu SID trước đó.

### Bài tập G — Administrators group

Một account thuộc nhóm Administrators nhưng PowerShell chưa elevated.

**Hỏi:** Có thể giả định thao tác chỉnh service config sẽ thành công không?

**Đáp án:** Không. UAC token có thể filtered; quyền trên service object và policy vẫn cần kiểm tra.

### Bài tập H — Disabled privilege

`whoami /priv` hiển thị một privilege ở trạng thái Disabled.

**Hỏi:** Có thể dùng ngay privilege đó cho mọi access check không?

**Đáp án:** Không. Một privilege phải được sử dụng theo điều kiện API/token/policy; “present” khác “enabled và operation được phép”.

### Bài tập I — Process identity và owner của file

**Hỏi:** Process thuộc owner của file có chắc xóa được file trên Unix-like không?

**Đáp án:** Không. Delete thường liên quan quyền directory chứa entry, sticky bit và các policy bổ sung.

### Bài tập J — Directory traverse

Một file có mode read cho user nhưng directory cha không cho search/traverse.

**Hỏi:** Lệnh đọc file bằng pathname có chắc thành công không?

**Đáp án:** Không. Process còn cần quyền đi qua directory chain và giải quyết pathname.

### Bài tập K — Windows local ACL và SMB

Service đọc được `C:\Data\report.csv` nhưng bị từ chối `\\server\share\report.csv`.

**Hỏi:** Vì sao không thể suy chỉ từ local token?

**Đáp án:** SMB còn có network authentication, share permissions và ACL remote, đôi khi có giới hạn delegation.

### Bài tập L — Service account

**Hỏi:** User desktop đọc được config file có chứng minh Windows service account cũng đọc được không?

**Đáp án:** Không. Phải kiểm tra service StartName/token/context, file ACL và operation của service.

### Bài tập M — Container root

Trong container, `id -u` trả 0.

**Hỏi:** Nó có tự cho quyền sửa file host ngoài mount policy không?

**Đáp án:** Không. User namespace mapping, capabilities, mount, LSM và orchestrator policy có thể giới hạn.

### Bài tập N — Group membership mới

User được thêm vào group trên Linux nhưng phiên shell cũ vẫn không có quyền nhóm đó.

**Hỏi:** Điều gì cần xác minh?

**Đáp án:** Group list thực của process hiện tại bằng `id -G`, thời điểm cấp membership và chính sách tạo phiên/process mới. Không sửa rộng ACL chỉ để né vấn đề.

### Bài tập O — PATH và quyền thực thi

**Hỏi:** Một binary xuất hiện trong `command -v` hoặc `Get-Command` có tự chứng minh có thể chạy và đáng tin không?

**Đáp án:** Không. Command resolution không xác minh signature, owner, execute permission, dependency hay sandbox policy.

### Bài tập P — sudo và redirection

~~~bash
# Giả định, không chạy:
# sudo some-tool > /protected/file.txt
~~~

**Hỏi:** Vì sao redirection có thể bị từ chối trước khi tool chạy?

**Đáp án:** Shell caller thường mở file đích khi thiết lập redirection, dưới credentials của chính shell; `sudo` chỉ áp dụng cho command phù hợp.

### Bài tập Q — Cloud API 403

Một process root trên Linux gọi cloud API và nhận HTTP 403.

**Hỏi:** Có nên `chmod` hoặc đổi Linux UID để sửa?

**Đáp án:** Không suy như vậy. Cloud IAM/API authorization là một tầng riêng; cần kiểm tra workload identity, token scope, resource policy và operation.

### Bài tập R — Kiểm tra sớm khác thao tác thật

`Test-Path` báo file tồn tại, nhưng lệnh mở file ngay sau đó thất bại.

**Hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. Tồn tại không đồng nghĩa đủ quyền; file/ACL có thể đổi giữa hai thời điểm (TOCTOU) hoặc operation thật cần quyền khác.

### Bài tập S — Nguyên tắc quyền tối thiểu

Một build job chỉ cần ghi vào một thư mục workspace.

**Hỏi:** Chạy toàn runner dưới Administrator/root có phải lựa chọn đầu tiên không?

**Đáp án:** Không. Nên xác định service account/UID, workspace ACL/group, và cấp write permission chỉ trên đúng resource theo policy.

### Bài tập T — Remote SSH

Developer chạy `id -u` trên laptop ra 1001, rồi SSH vào một host khác.

**Hỏi:** Lệnh trên host remote có chắc chạy với UID 1001 không?

**Đáp án:** Không. Remote process dùng account/credentials và namespace của remote host; cần xác minh tại remote theo quyền được phép.

### 29.1. Bảng tự kiểm tra Đúng/Sai

| Phát biểu | Đúng/Sai | Vì sao |
| --- | --- | --- |
| “Tên user hiển thị chính là toàn bộ identity process” | Sai | Có UID/GID/token/groups/privileges |
| “Một account có thể có nhiều process với quyền khác nhau” | Đúng | Elevation, sandbox, launcher |
| “`id -u` thường cho effective UID” | Đúng | Theo `id` của Unix-like phù hợp |
| “`$USER` là chứng cứ UID của kernel” | Sai | Environment có thể bị đổi |
| “Nhóm bổ sung có thể tham gia file access check” | Đúng | Theo permission/group rules |
| “Được thêm vào group luôn sửa mọi process đã chạy” | Sai | Credentials có thể còn snapshot cũ |
| “Windows username và SID luôn tương đương vĩnh viễn” | Sai | SID mới khi principal mới |
| “Thấy Administrators SID nghĩa là mọi process đều elevated” | Sai | Filtered token/UAC |
| “Privilege trong token khác ACL permission” | Đúng | Hai cơ chế khác nhau |
| “Integrity level có thể ảnh hưởng quyền ghi” | Đúng | Mandatory Integrity Control |
| “Windows service mặc định chạy dưới user desktop” | Sai | Theo service account |
| “Một process root trong container có toàn quyền host” | Sai | Namespace/capabilities/policy |
| “File read bit đủ để mở path nếu directory cha cấm search” | Sai | Cần traverse directory chain |
| “File owner trên Unix luôn xóa được file” | Sai | Delete xét directory và policy |
| “Có quyền local file nghĩa là có quyền SMB share” | Sai | Remote auth/share ACL |
| “PATH có thể dẫn process privileged tới binary không tin cậy” | Đúng | Search order ảnh hưởng code thực thi |
| “`sudo cmd >file` tự nâng quyền ghi của shell redirection” | Sai | Shell thường mở output |
| “`Test-Path` true bảo đảm I/O tiếp theo thành công” | Sai | Khác operation và có race |
| “HTTP 403 được sửa bằng `chmod 777` local” | Sai | API/cloud authorization riêng |
| “Quyền tối thiểu làm giảm rủi ro nếu code bị lỗi” | Đúng | Giảm phạm vi thao tác được phép |

## 30. Checklist chẩn đoán danh tính và quyền của tiến trình

- [ ] Tôi xác định **process thực sự yêu cầu quyền**, không chỉ người đang dùng terminal?
- [ ] Tôi phân biệt người đăng nhập, account, session, process context và resource?
- [ ] Tôi hiểu **identity**, **authentication** và **authorization** khác nhau?
- [ ] Tôi biết một account có thể tạo nhiều process với quyền khác nhau?
- [ ] Trên Unix-like, tôi kiểm tra effective UID, GID và supplementary groups?
- [ ] Tôi phân biệt real UID, effective UID và saved UID khi có thay đổi danh tính?
- [ ] Tôi biết Linux còn có filesystem UID/GID, capabilities và policy?
- [ ] Tôi không xem `$USER`, `$LOGNAME` hoặc `$HOME` là chứng cứ kernel credentials?
- [ ] Tôi hiểu group membership mới không tự sửa credentials của mọi process đã chạy?
- [ ] Tôi kiểm tra quyền search/traverse của directory cha, không chỉ file cuối?
- [ ] Tôi phân biệt quyền file với quyền xóa/đổi tên entry trong parent directory?
- [ ] Tôi kiểm tra ACL, mount và SELinux/AppArmor nếu mode bits không giải thích lỗi?
- [ ] Tôi không xem UID 0 trong container là toàn quyền host?
- [ ] Tôi biết Linux capabilities và namespace giới hạn một số thao tác của process?
- [ ] Trên Windows, tôi xác định user SID của current security context khi cần?
- [ ] Tôi biết access token có groups, privileges, integrity và restrictions?
- [ ] Tôi không dùng biến `USERNAME` hoặc tên cửa sổ để chứng minh elevated state?
- [ ] Tôi phân biệt Administrators membership với process elevated?
- [ ] Tôi biết privilege hiện diện khác trạng thái Enabled và quyền dùng privilege?
- [ ] Tôi kiểm tra DACL, integrity, restriction và policy khi đánh giá quyền file?
- [ ] Tôi không coi NTFS owner là quyền đọc/ghi vô hạn?
- [ ] Tôi phân biệt share permissions và NTFS permissions trên remote SMB?
- [ ] Tôi hiểu service/scheduled task khác account và token của user desktop?
- [ ] Tôi đã xác định service account thực, không thử thay bằng desktop administrator?
- [ ] Tôi phân biệt quyền đọc executable với quyền điều khiển service?
- [ ] Tôi biết child thường nhận credentials từ parent nhưng launcher có thể tạo context khác?
- [ ] Tôi phân biệt environment inheritance với credential/token inheritance?
- [ ] Tôi không nghĩ đổi `PATH`, `HOME` hay `USERNAME` sẽ đổi UID/Windows token?
- [ ] Với SSH/WinRM, tôi xác định identity của remote process thay vì suy từ client?
- [ ] Với resource network, tôi đã xét authentication/delegation ở server?
- [ ] Tôi phân biệt local OS permissions với cloud IAM/application roles?
- [ ] Tôi xác minh executable thật được tìm khi script có quyền cao?
- [ ] Tôi không thêm directory writable không tin cậy lên đầu PATH privileged process?
- [ ] Tôi hiểu shell redirection có thể mở file bằng quyền của shell, không phải command sau `sudo`?
- [ ] Tôi hiểu pipeline có thể gồm nhiều process/security contexts?
- [ ] Tôi không xem `Test-Path`/`test -r` là cam kết I/O tương lai?
- [ ] Tôi đã xét symlink, race/TOCTOU và tài nguyên thực được mở?
- [ ] Tôi ghi **resource + operation + error cụ thể** trước khi yêu cầu đổi quyền?
- [ ] Tôi không dùng `chmod 777` hoặc cấp `Everyone:F` như cách sửa chung?
- [ ] Tôi ưu tiên quyền hẹp nhất, có owner và lý do rõ?
- [ ] Nếu thay ACL/owner/service settings, tôi có review và rollback?
- [ ] Lab chỉ đọc metadata, không yêu cầu Administrator/root?
- [ ] Log chẩn đoán tránh lộ secret hoặc thông tin nội bộ không cần thiết?
- [ ] Tôi xác minh quyền trong **đúng PID/account/container/host** chạy ứng dụng?
- [ ] Tôi nhớ access check thành công không chứng minh ứng dụng đúng nghiệp vụ?
- [ ] Tôi xử lý lỗi tại operation thật thay vì chỉ kiểm tra permission trước?

### 30.1. Tóm tắt mỗi môi trường

| Môi trường | Câu hỏi quan trọng |
| --- | --- |
| Unix/Linux | EUID/GID/groups/capabilities nào? Quyền mode/ACL/MAC của resource ra sao? |
| Windows | Access token, enabled SIDs, privileges, integrity và DACL cho operation nào? |
| Container | UID mapping, namespaces, capabilities, mounts và runtime policy có gì khác host? |
| CI hoặc service | Runner/service process chạy dưới account/token nào, với permission workspace nào? |
| SSH/WinRM/network | Remote identity/delegation và ACL/policy ở server đích ra sao? |

**Kết luận:** danh tính thực của process không được quyết định bởi tên hiển thị ở prompt hay các biến như `USER`/`USERNAME`. Hệ điều hành đánh giá **credentials hoặc access token hiệu lực của process (hoặc thread trong ngữ cảnh thích hợp)** với **một tài nguyên và thao tác cụ thể**, cùng mode/ACL, group, privilege, integrity, namespace và policy liên quan. Trên Unix-like, hãy bắt đầu từ UID/GID/groups; trên Windows, hãy quan sát SID/token và phân biệt UAC membership với elevation. Trong script, service, CI và remote command, luôn xác định **process đang thực sự chạy dưới ai**, bảo vệ PATH/executable, sử dụng đặc quyền tối thiểu và xử lý lỗi ở thao tác thật, thay vì mở rộng permission hoặc dựa vào biến môi trường. Đó là nền tảng để tự động hóa shell an toàn, có thể kiểm tra và tái hiện.
