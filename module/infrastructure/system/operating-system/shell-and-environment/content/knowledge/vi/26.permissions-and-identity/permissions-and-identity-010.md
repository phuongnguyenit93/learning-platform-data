# Thiết kế script hoạt động với đặc quyền tối thiểu

## 1. Đặc quyền tối thiểu là thuộc tính thiết kế, không phải một tùy chọn của `sudo`

Một script triển khai ứng dụng cần kiểm tra cấu hình, tải/generate dữ liệu, xác minh nội dung, rồi cuối cùng có thể phải ghi vào một thư mục do quản trị viên sở hữu. Cách viết dễ gặp là **chạy toàn bộ script với quyền root hoặc Administrator** cho tiện. Khi đó, một lỗi parsing, nhầm đường dẫn, symlink độc hại hoặc command được tìm thấy sai qua `PATH` đều có thể gây ảnh hưởng **bằng đặc quyền cao nhất**, dù chỉ bước cuối cần quyền ấy.

Nguyên tắc **least privilege** (đặc quyền tối thiểu) yêu cầu mỗi process, bước và tài nguyên chỉ nhận **quyền vừa đủ cho tác vụ hợp lệ, tại thời điểm cần thiết, trong phạm vi nhỏ nhất**. Trong script shell, điều này không chỉ là bỏ `sudo` ở đầu dòng: còn phải xác định **ai chạy**, **thao tác lên cái gì**, **quyền nào thật sự cần**, **quyền được cấp trong bao lâu**, và **đường nào để dữ liệu/command ít tin cậy đi vào bước có quyền cao**.

Ví dụ mục tiêu:

```text
Khảo sát trạng thái / kiểm tra tham số / chuẩn bị artifact:   user thường
Xác minh checksum, chính sách, nguồn, đường dẫn:              user thường
Thao tác có bảo vệ trên đích quản trị:                        helper quyền hẹp
Chạy lại thử nghiệm và đọc kết quả:                           user thường
```

Đây là bài thuộc chương **Quyền và danh tính** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Chủ đề gắn liền với việc làm chủ shell, biến môi trường, `PATH`, quoting, pipeline, mã thoát, script và kiểm soát tiến trình; các ví dụ nhấn mạnh sự khác biệt **Bash/POSIX shell, PowerShell và CMD trên Windows**.

**Mục tiêu sau bài học:**

1. Nhận diện danh tính process và phân biệt **quyền của tài khoản** với **quyền hiệu lực của process/token**.
2. Thiết kế script chia bước thường và bước cần quyền cao, **không nâng quyền cả session/script nếu không cần**.
3. Hiểu `UID/EUID/GID`, permission bits, ACL, `umask`, `sudo`; đối chiếu với Windows `SID`, access token, UAC, ACL và integrity level.
4. Giới hạn tác động của `PATH`, current working directory, biến môi trường, tệp tạm, symbolic links, redirection và external commands.
5. Xây dựng hành vi khi **không đủ quyền**: không tự sửa ACL/chạy lại bằng admin, có mã lỗi và thông điệp rõ.
6. Tạo kế hoạch kiểm thử quyền với tài khoản thường, tài khoản dịch vụ, quyền thiếu và quyền đủ, **không cần thực hiện các thao tác quản trị thật** trong bài học.

## 2. Mô hình đe dọa: script đúng chức năng vẫn có thể quá quyền

Trong một quy trình automation, các nguồn rủi ro thường gồm:

- **Input**: tham số CLI, tên file, file cấu hình, biến môi trường, stdin, nội dung tải về.
- **Command resolution**: tên tiện ích được tìm qua `PATH`, alias/function, extension lookup, thư mục làm việc.
- **Filesystem**: file cùng tên, symbolic link, junction, quyền của thư mục cha, tệp tạm dùng chung.
- **Identity**: shell đang chạy dưới user khác kỳ vọng, service account, scheduled task, container root, token bị lọc bởi UAC.
- **Outputs**: script ghi đè file, log có secret, thay ACL hoặc xóa rộng hơn đích mong muốn.
- **Privilege boundary**: nội dung đã được chuẩn bị dưới quyền thường đi vào một lệnh đang chạy với quyền cao.

```mermaid
flowchart LR
    U["Input không tin cậy<br/>CLI/config/env/path"] --> V["Validate/parse<br/>quyền thường"]
    V --> P["Prepare artifact<br/>quyền thường"]
    P --> G{"Authorization boundary<br/>đích + thao tác hợp lệ?"}
    G -->|"Không"| X["Fail có kiểm soát<br/>không đổi trạng thái"]
    G -->|"Có"| H["Helper quyền hẹp<br/>một thao tác cụ thể"]
    H --> C["Kiểm tra hậu điều kiện<br/>quyền thường"]
    H --> L["Audit & exit status"]
```

**Giới hạn an toàn:** Ví dụ trong bài dùng lệnh **chỉ đọc**, đường dẫn giả định hoặc thao tác vào thư mục demo do chính người học sở hữu. Mọi ví dụ can thiệp quyền root, Administrator, system configuration hoặc ACL được trình bày như **mẫu thiết kế cần review/ủy quyền**, không yêu cầu chạy trên máy sản xuất.

### 2.1. “Không dùng root” chưa đủ

Một script chạy bằng user thường vẫn có thể gây thiệt hại lớn nếu user ấy có quyền ghi kho mã nguồn, tài liệu, credential hoặc thư mục dùng chung. Ngược lại, một process tên là `root` trong container **không mặc định** có toàn bộ quyền của host. Least privilege phải căn cứ **quyền có hiệu lực đối với tài nguyên thực**, không dựa vào tên vai trò bề ngoài.

### 2.2. Ba câu hỏi về mỗi bước

Trước khi thêm bất kỳ lệnh nào vào script, hỏi:

1. **Operation:** đọc file, tạo file, bind cổng, thay cấu hình dịch vụ, thay ownership, đổi ACL hay xóa?
2. **Resource:** tập file/directory/process nào được phép tác động; có thể viết cụ thể hơn một thư mục/volume rộng không?
3. **Identity:** process nào thực hiện; permission/privilege nào đủ; có thể dùng service/helper hẹp hoặc cấu hình do admin cấp trước thay vì chạy root không?

Nếu trả lời là “cần root để khỏi gặp lỗi”, yêu cầu chức năng có thể chưa được phân rã đủ.

## 3. Danh tính khi chạy trên Unix: real UID, effective UID và nhóm

Một process Unix thường có **real UID (RUID)**, **effective UID (EUID)**, saved UID, real/effective GID cùng nhóm bổ sung. Kernel dùng các định danh và cơ chế bảo mật liên quan để quyết định quyền cho nhiều thao tác. Trong shell thông dụng, không nên chỉ nhìn tên hiển thị ở prompt.

### 3.1. Quan sát danh tính mà không nâng quyền

```sh
id
id -u
id -g
id -G
whoami
```

Ý nghĩa:

- `id -u`: UID có hiệu lực theo lệnh `id` trên các hệ Unix phổ biến.
- `id -g`: GID có hiệu lực.
- `id -G`: danh sách group IDs.
- `id` đầy đủ hiển thị UID/GID/group, đôi khi bao gồm các trường identity khác.
- `whoami` thường in tên gắn với EUID; **không xác nhận** process có quyền ghi vào một file cụ thể.

Đừng tin biến môi trường `USER`, `LOGNAME` hay `HOME` như bằng chứng xác thực quyền: chúng có thể được set lại. UID/GID còn có thể chịu **user namespace**, container mapping, ACL, capabilities hoặc MAC policy như SELinux/AppArmor.

### 3.2. Bash `$EUID` không phải biến POSIX sh phổ quát

Trong Bash, `$EUID` là biến shell có thể đọc để biết effective UID. Nhưng nếu script khai báo `#!/bin/sh`, đừng dùng `$EUID` rồi cho rằng mọi POSIX shell đều có. Mẫu kiểm tra có tính portable hơn:

```sh
effective_uid=$(id -u) || {
    printf 'Cannot determine current UID\n' >&2
    exit 70
}
printf 'Effective UID: %s\n' "$effective_uid"
```

Script trên **chỉ đọc** danh tính. Mã `70` là quy ước lỗi của ví dụ, không phải exit code chuẩn bắt buộc của `id`.

### 3.3. EUID bằng 0 không là chứng nhận mọi quyền

Trong Unix truyền thống UID 0 có đặc quyền rộng, nhưng container/rootless namespace, Linux capabilities, seccomp và policy MAC có thể giới hạn thao tác. Ngược lại, một process có EUID khác 0 vẫn có thể thực hiện một số thao tác được ủy quyền qua group, ACL hoặc capability.

Vì vậy:

- **Kiểm tra EUID** có thể hữu ích để phát hiện script bị chạy toàn bộ dưới root ngoài ý muốn.
- **Kiểm tra permission cụ thể** giúp chuẩn bị thông điệp lỗi tốt hơn.
- **Chính thao tác thực** và exit status/error từ kernel mới cho biết quyền có đủ vào thời điểm thực thi hay không.

Không xem `if [ "$(id -u)" -eq 0 ]` là phép kiểm tra authorization đầy đủ.

## 4. Windows: SID, access token, UAC và integrity level

Trong Windows, danh tính user được biểu diễn bằng **Security Identifier (SID)**, không chỉ bằng chuỗi `DOMAIN\name`. Khi tiến trình được tạo, nó nhận một **access token** gắn với user SID, group SIDs, privileges, integrity level và trạng thái hạn chế khác. Windows đánh giá quyền truy cập bằng token cùng **security descriptor** của object, policy và cơ chế liên quan.

### 4.1. Xem người dùng, nhóm và privilege của CMD/PowerShell hiện tại

```powershell
whoami
whoami /user
whoami /groups
whoami /priv
```

Đây là các lệnh **chỉ đọc**. Chúng có thể in các định danh nhạy cảm trong tổ chức, nên hạn chế sao chép toàn bộ vào ticket/log công khai. `whoami /groups` hiển thị SID và trạng thái nhóm; `whoami /priv` hiển thị các privilege và trạng thái enable/disable tùy token.

### 4.2. Tài khoản thuộc Administrators chưa chắc process đang elevated

Với User Account Control (UAC), thành viên nhóm Administrators thông thường có thể chạy một process bằng **filtered token**, và một process khác được cấp **elevated token** sau khi hệ thống cho phép. Vì vậy:

| Khái niệm | Có nói lên điều gì? | Không kết luận được |
|---|---|---|
| User thuộc nhóm Administrators | Danh tính user có tư cách thành viên nhóm | CMD/PowerShell hiện tại đã elevated |
| Token của process đang elevated | Process có access token quyền cao trong ngữ cảnh UAC tương ứng | Có toàn quyền lên mọi file/network/service |
| Integrity level cao | Có tác động đến Mandatory Integrity Control | Thay thế toàn bộ DACL/privilege checks |
| Run as another user | Process có identity/token của account khác | Chắc chắn elevated hoặc có đúng quyền trên tài nguyên |
| Service chạy dưới LocalSystem | Identity dịch vụ mạnh trên máy local | Tự động có quyền mạng/SMB đúng mong đợi |

### 4.3. Kiểm tra token có thuộc vai trò Administrator bằng .NET

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$role = [Security.Principal.WindowsBuiltInRole]::Administrator

"User: $($identity.Name)"
"Current token has Administrator role: $($principal.IsInRole($role))"
```

Ví dụ này dành cho **PowerShell trên Windows**, không áp dụng nguyên vẹn cho PowerShell chạy trên Linux/macOS. Kết quả là kiểm tra vai trò Administrator của token hiện hành theo cơ chế .NET/Windows, **không** chứng minh mọi API/file đều cho phép ghi.

Không dùng `([Security.Principal.WindowsIdentity]::GetCurrent()).Name` làm bằng chứng có quyền admin: tên account không cho biết quyền token ở trạng thái hiện tại.

### 4.4. UAC elevation là ranh giới rõ, không phải phép gọi hàm

```powershell
# Chỉ minh họa một cách yêu cầu hệ thống mở process elevated trên Windows.
# KHÔNG chạy trong bài thực hành nếu không có yêu cầu/ủy quyền quản trị.
# Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'
```

`Start-Process -Verb RunAs` có thể khởi chạy **một process khác** qua cơ chế elevation, theo tương tác/chính sách UAC. Nó không biến shell cha thành elevated và không có nghĩa các biến, working directory hoặc stdout/stderr được tự động đồng bộ giữa hai process.

Thiết kế tốt **không tự bật UAC cho cả script** khi chỉ một lệnh cần quyền cao: nên tách helper, cho phép người vận hành/runner chọn ngữ cảnh cần thiết và giới hạn tham số helper được phép xử lý.

## 5. Quyền của tài nguyên khác quyền của process

Quyền truy cập không chỉ là thuộc tính của account. Nó là quan hệ giữa **process identity/token**, **đối tượng đích** và **operation**. Có quyền đọc thư mục không có nghĩa có quyền tạo file trong thư mục; có quyền đọc file không có nghĩa có quyền sửa; có quyền ghi file không có nghĩa có quyền thay owner.

### 5.1. Phân tích theo operation thay vì “chạy được hay không”

| Operation | Cần phân tích |
|---|---|
| Đọc nội dung file | Quyền đọc file, quyền đi qua path component, policy bảo mật liên quan |
| Liệt kê thư mục | Quyền liệt kê thư mục, quyền traverse tùy OS và ACL |
| Tạo file mới | Quyền tạo entry trong thư mục cha và chính sách tên |
| Ghi vào file sẵn có | Quyền ghi file (và mở theo mode đúng) |
| Rename/move | Quyền trên thư mục nguồn/đích, delete permissions, share locks và volume |
| Xóa entry | Quyền thư mục và/hoặc object, sticky bit, ACL/ownership, policy |
| Bind cổng mạng thấp | Quy tắc OS/capability/socket và cấu hình platform |
| Khởi động lại service | Service control permissions/authorization riêng |
| Thay owner/ACL | Privilege thích hợp, ownership, ACL và policy |
| Đọc secret/key | Chính sách secret store, ACL, token và khả năng audit |

**Không suy từ một quyền nhỏ sang quyền lớn.** Trên Unix, một user có thể xóa một file mà không có quyền ghi **nội dung file** nếu quyền và policy của thư mục cha cho phép; sticky bit có thể thay điều đó. Trên Windows, delete quyền và DACL có quy tắc riêng.

### 5.2. Principle of least authority: cấp capability theo thao tác

Thay vì bảo “script cần admin”, hãy xem liệu có thể:

- Cấp **quyền ghi một thư mục dữ liệu cụ thể** cho service account mà không cấp admin.
- Dùng API dịch vụ đã cung cấp `restart` hoặc `reload` theo policy thay vì sửa file hệ thống trực tiếp.
- Dùng **unprivileged port** và reverse proxy do hệ thống quản trị vận hành, thay vì chạy ứng dụng thường xuyên dưới root chỉ để bind một cổng.
- Cung cấp **service token/secret có scope hẹp**, chỉ được thực hiện action cần thiết.
- Tạo một **privileged helper** có allowlist operation và input validation thay vì cho chạy shell tùy ý.

Đặc quyền có thể hẹp theo **tập tài nguyên**, **loại thao tác**, **thời gian hiệu lực**, **đường gọi API** hoặc **định danh dịch vụ**. Thiết kế càng tường minh, dễ kiểm thử và audit.

### 5.3. Không dùng `chmod 777` hoặc “Everyone: Full Control” để chữa lỗi

Khi gặp `Permission denied`, đổi toàn bộ thư mục thành writable cho mọi user có thể giải quyết tức thì nhưng mở ra quyền sửa, xóa hoặc thay thế file cho người không được phép. Cách đúng là xác định **identity đang chạy** và **operation cần thiết**, rồi cấp một ACL/group permission **cụ thể** nếu có thẩm quyền.

Ví dụ tình huống: script cần tạo báo cáo trong `/srv/app/reports`. Giải pháp tốt hơn có thể là **thư mục báo cáo được provision trước, thuộc nhóm dịch vụ chuyên biệt** với group write hoặc ACL phù hợp, thay vì chạy script root hoặc `chmod -R 777 /srv`.

## 6. Quyền file và thư mục Unix: mode bits, owner, group và ACL

Trong Unix, file thường có quyền `r`, `w`, `x` cho owner/group/other. Đối với **thư mục**, `x` thường biểu thị **search/traverse**, `r` liên quan liệt kê entry, `w` liên quan tạo/xóa entry nếu các điều kiện khác cũng thỏa.

### 6.1. Chỉ đọc metadata để hiểu vì sao thao tác bị từ chối

```sh
id
pwd
ls -ld -- .
ls -ld -- ./data 2>/dev/null
ls -l -- ./data 2>/dev/null
umask
```

Mẫu này giả định `ls` hỗ trợ `--` (GNU và nhiều hệ Unix hiện đại), `./data` có thể không tồn tại. Khi đòi portability nghiêm ngặt, kiểm tra tool flags trên OS đích. `2>/dev/null` ở đây chỉ làm ví dụ ít tiếng ồn; trong một script chẩn đoán thực tế, **không nên nuốt lỗi cần biết**, hãy giữ stderr có định danh.

### 6.2. File `rwx` khác directory `rwx`

| Quyền | Đối với file thường | Đối với thư mục |
|---|---|---|
| `r` | Đọc nội dung | Liệt kê tên entry theo quy tắc filesystem |
| `w` | Sửa nội dung file | Thêm/xóa/đổi tên entry khi các điều kiện khác cho phép |
| `x` | Được phép thực thi (còn phụ thuộc format, mount, interpreter) | Traverse/search trong thư mục, dùng tên entry khi có quyền phù hợp |

**Bẫy thường gặp:** để một script chạy, cần nhiều hơn bit `x` trên file: interpreter, quyền đọc khi script được interpreter đọc, quyền đi qua thư mục cha, mount `noexec` và chính sách MAC có thể ảnh hưởng. Trên một số OS, có thể gọi `sh script.sh` nếu script có quyền đọc dù không có bit execute; đó là **một cách chạy interpreter đọc script**, không phải chứng minh file được quyền thực thi trực tiếp.

### 6.3. `umask` giới hạn permission khi tạo mới

`umask` của process ảnh hưởng quyền mặc định của các file/thư mục **mới tạo** (khi API tạo dùng mode), không sửa ACL/permission của file đã tồn tại:

```sh
(
    umask 077
    printf 'private demo\n' > "./private-demo.txt"
)
```

Đoạn này **tạo hoặc ghi đè** `private-demo.txt`; chỉ thử trong thư mục demo sạch. `umask 077` giúp hạn chế group/other permissions khi file được tạo mới theo mode thông thường. Tuy nhiên file đã tồn tại vẫn giữ quyền sẵn có; **redirection `>` có thể truncate file tồn tại** trước khi bạn kiểm tra chính xác owner/path.

Thực hành an toàn hơn là tạo file **mới, độc quyền** qua `mktemp` trong thư mục riêng và dùng API phù hợp thay vì dựa vào `umask` để bảo vệ mọi overwrite.

### 6.4. Group và ACL: cấp đúng cho đối tượng cụ thể

Trên Linux, lệnh `getfacl` (nếu được cài) có thể **đọc** ACL mở rộng:

```sh
getfacl -- ./data
```

Không suy ACL từ chuỗi `-rw-r-----` của `ls -l` nếu ACL mở rộng, SELinux/AppArmor, mount options hoặc policy khác còn tác động. Một số công cụ hiển thị dấu `+` sau mode khi có ACL, nhưng cách render khác nhau. Nếu cần thay ACL, thao tác đó thuộc **provisioning có thẩm quyền**, không phải logic tự chữa permission của một script nghiệp vụ.

### 6.5. Sticky bit và shared directory

Trong thư mục dùng chung như `/tmp`, bit sticky (thường thấy `t` trong permission của directory) hạn chế việc xóa/đổi tên entry của người khác theo quy tắc OS. Nhưng sticky bit **không biến mọi tệp trong /tmp thành bí mật hoặc an toàn**: tên file đoán được vẫn có thể gặp race, symlink và thông tin metadata có thể bị quan sát.

Không tạo tên tạm bằng một chuỗi dự đoán được như `/tmp/report_123.txt` rồi ghi với quyền cao. Dùng tạo file/thư mục độc quyền và xác minh quyền trên thư mục cha.

## 7. Windows ACL: chỉ đọc và phân tích đúng quyền của identity

Windows sử dụng **Discretionary Access Control List (DACL)** trong security descriptor của file, folder và nhiều object khác. Access check so sánh các Access Control Entries (ACE) với SID/nhóm/privileges của token, thứ tự và ngữ cảnh bảo mật. Một folder có inherited ACE và explicit ACE, các deny/allow entries, owner và cả Mandatory Integrity Control.

### 7.1. Đọc ACL từ PowerShell

```powershell
$path = 'C:\Data'

if (Test-Path -LiteralPath $path) {
    $acl = Get-Acl -LiteralPath $path
    "Owner: $($acl.Owner)"
    $acl.Access | Select-Object IdentityReference, FileSystemRights,
        AccessControlType, IsInherited
}
```

Đoạn code **chỉ đọc**, chỉ chạy khi `C:\Data` tồn tại và caller có quyền xem security descriptor. Quyền hiển thị trong DACL **không thể diễn giải chỉ bằng một hàng Allow**: phải xét effective token, ACE deny, kế thừa, quyền thư mục cha, share permissions trên SMB và policy khác.

### 7.2. `icacls` để quan sát quyền

```bat
icacls "C:\Data"
```

`icacls` có nhiều chức năng **thay ACL**, nhưng ví dụ trên chỉ đọc. Không đưa `/grant Everyone:(F)` hoặc các lệnh `/reset`, `/inheritance` vào một script nghiệp vụ chỉ để tránh lỗi access denied; chúng có thể thay đổi quyền ngoài phạm vi được ủy quyền.

### 7.3. Windows file ACL và share permissions

Khi truy cập UNC path như `\\server\share\reports`, quyền thực tế có thể phụ thuộc đồng thời:

1. Token/credential **được dùng đối với máy chủ từ xa**.
2. **Share permissions** và chính sách SMB/session.
3. **Filesystem ACL** của máy chủ trên file/folder thật.
4. Authentication, network connectivity, policy dịch vụ và cách client khai báo path.

Một scheduled task chạy elevated trên máy local **không tự có** quyền ghi mạng tương ứng với phiên PowerShell tương tác. “Run as Administrator” và “có credential/permission được server chia sẻ chấp nhận” là hai mục tiêu khác nhau.

### 7.4. DACL và UAC không phải cơ chế thay thế nhau

Một file có thể từ chối **cả** user thường và administrator nếu DACL/policy không cho phép. Ngược lại, có những thư mục mà user không elevated vẫn ghi được vì quyền được cấp đúng. Nếu operation chỉ cần write dưới thư mục ứng dụng, chỉnh **scope của quyền tài nguyên** qua bước provisioning được kiểm soát có thể an toàn hơn chạy automation với elevated token.

## 8. Ranh giới nâng quyền trên Unix: `sudo`, `su` và helper hẹp

`sudo` (và các công cụ tương tự tùy OS/chính sách như `doas`) cho phép thực thi một **command** theo identity được ủy quyền. Nhưng `sudo` không phải lệnh “cấp admin cho một chuỗi bất kỳ”: quyền có hay không phụ thuộc sudoers/policy, identity được chọn, command/path/argument và xác thực.

### 8.1. Không làm thế này

```sh
# ANTI-PATTERN — không chạy với script không được kiểm chứng:
# sudo sh ./automation.sh
# sudo bash -c "$user_supplied_command"
```

Chạy toàn script bằng root khiến **mọi** thao tác trong đó — parsing config, đọc environment, tải file, chạy tool tìm qua PATH, ghi temp, cleanup — đều diễn ra trong quyền cao. Cách `sudo bash -c "$..."` còn đưa **một chuỗi** qua interpreter có quyền cao, mở ra nguy cơ shell injection nếu dữ liệu không tin cậy.

### 8.2. Phân tách bước chuẩn bị và bước được ủy quyền

Một cấu trúc tốt hơn:

```text
automation.sh (user thường):
    - validate input và tham số
    - tạo artifact ở workspace của user
    - kiểm tra định dạng/chữ ký/hash theo policy
    - yêu cầu privileged helper làm thao tác xác định
    - xác minh trạng thái bằng lệnh chỉ đọc

privileged helper (được quản trị viên provision trước):
    - chấp nhận input hẹp, không nhận command string tùy ý
    - kiểm tra path/owner/định dạng đối với authority của mình
    - ghi đúng một đích hợp lệ với quyền/mode được xác định
    - trả exit code và audit thông tin an toàn
```

**Quan trọng:** dữ liệu đã được user thường “validate” vẫn có thể bị sửa giữa lúc validate và lúc helper đọc nó. Helper quyền cao phải **tự xác thực tính hợp lệ và quyền nguồn/đích ở ranh giới trust**, không hoàn toàn tin manifest, path hoặc hash được chuyển từ process ít quyền.

### 8.3. Tránh `sudo -E` và `sudo sh -c` không cần thiết

```sh
# Cách kiểm tra chính sách của identity hiện tại, không tự chạy admin tool:
sudo -l
```

`sudo -l` có thể yêu cầu nhập mật khẩu theo chính sách và tiết lộ mô tả quyền nên không đưa output lên log công khai. Nó chỉ cho biết một phần policy **tại thời điểm kiểm tra**, không thay cho authorization của thao tác thật.

Các mẫu nguy hiểm nên tránh:

- `sudo -E` bảo tồn rộng biến môi trường vào privileged process khi không có nhu cầu; thư viện, PATH, dynamic linker settings và tool-specific config có thể ảnh hưởng chương trình (tùy cơ chế lọc của sudo).
- `sudo bash -c '...'` mở cả interpreter quyền cao, khiến boundary rộng hơn một executable có nhiệm vụ hẹp.
- Cho phép trong sudoers các lệnh shell tổng quát hoặc editor với quyền root rồi tin argument của chúng không tạo được side effects khác.
- Dùng `sudo -S` với mật khẩu hard-code/đọc từ pipeline để “tự động hóa”; dễ lộ secret và che lỗi vận hành.

### 8.4. `sudo -n` trong CI không có terminal

```sh
# Chỉ là cách gọi mẫu; cần đúng policy đã provision sẵn.
# sudo -n -- /usr/local/libexec/approved-helper --validate "$artifact"
```

`-n` (non-interactive) yêu cầu `sudo` **thất bại thay vì hỏi mật khẩu** khi policy cần authentication. Rất hữu ích cho CI hoặc service không có terminal, nhưng **không tự cấp quyền**. Nếu lệnh thất bại, script phải báo rõ và dừng, không tự thử nhiều đường nâng quyền khác.

Khi helper được phép chạy, dùng đường dẫn **tuyệt đối và tin cậy**. Không nhận helper path từ biến môi trường không kiểm soát và không cho caller chọn tùy ý command/flag có quyền root.

### 8.5. Quy tắc sudoers nên được provision riêng

Quản trị viên có thể cấp quyền cho **một executable hẹp** thay vì cấp mọi lệnh root, kèm ràng buộc command arguments theo khả năng policy. Nhưng:

- **Không viết/đổi `/etc/sudoers` trong script nghiệp vụ**.
- Cần dùng công cụ cấu hình có kiểm tra cú pháp như `visudo` trong quy trình quản trị được phê duyệt, không ghép echo/redirect thô.
- Command được allowlist phải **không chứa shell escape** hay chức năng thực thi command tùy ý.
- Bản thân helper cần chống path traversal, symlink following, TOCTOU, file replacement và unsafe environment.
- Sudoers arguments matching không thể thay thế validation bên trong helper.

Một chương trình đã có sẵn **service API, package manager hoặc deployment agent** được quản trị có thể an toàn hơn việc tự phát triển privileged shell helper.

### 8.6. Đừng coi `sudo echo ... > protected-file` là atomic privileged write

```sh
# Ví dụ lỗi tư duy; KHÔNG chạy:
# sudo echo "new value" > /etc/example.conf
```

Trong shell thường, toán tử `>` được **shell hiện tại** thiết lập trước khi chạy command; `sudo` chỉ ảnh hưởng chương trình `echo`. Redirection tới file bảo vệ có thể bị từ chối bởi shell không có quyền. Sửa bằng cách chạy **toàn bộ shell root** là một cách mở rộng quyền đáng kể và không phải giải pháp mặc định.

Thiết kế đúng hơn: helper có quyền cho phép thao tác **write có xác thực**, mode/owner/đường dẫn đích cố định hoặc do policy kiểm soát; nó đọc artifact qua API an toàn, kiểm tra và tạo/ghi đích phù hợp. Với quy trình admin được phê duyệt, công cụ như `install` có thể giúp đặt owner/mode, nhưng **không tự biến việc đọc file từ workspace ít tin cậy thành an toàn**.

## 9. Windows: elevation hẹp, scheduled task và service identity

### 9.1. Không “tự chạy lại bằng admin” vô điều kiện

Một script PowerShell thường tự kiểm tra quyền rồi gọi `Start-Process -Verb RunAs` để chạy lại **toàn bộ** nếu chưa elevated. Đây có thể là trải nghiệm có chủ đích của công cụ quản trị, nhưng không phải mặc định an toàn cho mọi automation:

- Một nửa script trước khi relaunch đã tạo file/đổi trạng thái, nửa sau có thể chạy lặp lại.
- Command line mới cần quoting/argument passing riêng, dễ mất tham số có dấu cách hoặc secret.
- UAC có thể không hoạt động trong CI/service headless; prompt không ai trả lời.
- Working directory/environment khác khi tạo process mới.
- Script được tải từ vị trí user-writable có thể bị sửa trước khi process elevated đọc lại.

Nếu cần một thao tác admin, hãy thiết kế thành **bước/agent riêng có hợp đồng** được cấp quyền rõ ràng. Đừng tự động thử chuyển sang account quyền cao khác khi gặp Access Denied.

### 9.2. Scheduled Task “Run with highest privileges” không là giải pháp tổng quát

Windows Task Scheduler có tùy chọn **Run with highest privileges** cho task phù hợp identity/policy. Nó không làm script **an toàn hơn**; nó làm task chạy với token có quyền cao hơn khi được phép. Cần giới hạn:

1. Identity được phép chạy task.
2. User/principal nào có quyền **chỉnh action, arguments, working directory** của task.
3. Script/executable được task gọi có nằm ở thư mục **không thể bị user ít quyền sửa** hay không.
4. Nguồn input của task có được validate lại bằng quyền cao không.
5. Lịch chạy, log, quyền truy cập secret và thư mục output có phù hợp không.

Một task chạy elevated nhưng script nằm trong thư mục mà người khác có quyền ghi là một ranh giới nguy hiểm: người ít quyền có thể thay nội dung sẽ được chạy với quyền cao sau đó.

### 9.3. Service account thay vì interactive Administrator

Trong Windows và Linux, dịch vụ nên chạy bằng **identity chuyên dụng** với quyền đúng thư mục, socket và API. Trên Windows có các mô hình như virtual service accounts hoặc gMSA trong domain (nếu tổ chức hỗ trợ). Trên Unix có service users và các cơ chế sandbox của service manager.

Không dùng account cá nhân có quyền admin để chạy một dịch vụ định kỳ chỉ để truy cập `C:\ProgramData\App\Reports` hoặc `/var/lib/app/reports`. Provision **quyền ghi đúng đích** cho identity dịch vụ, và giữ các phần khác của hệ thống không writable đối với nó.

### 9.4. Local quyền cao không giải quyết remote access

Một Windows service chạy dưới LocalSystem có identity/network behavior khác một PowerShell tương tác chạy bằng domain user. Trên Linux, process EUID 0 cũng không tự có credential cho một bucket cloud hay SMB server. Thiết kế quyền cần tách:

- **OS local permissions**.
- **Network identity và authentication**.
- **API authorization**: role/scope trên dịch vụ đích.

Nếu script không ghi được share hoặc cloud object, **đừng mặc định nâng local privilege**. Kiểm tra đúng network identity và remote ACL/role.

## 10. `PATH`, command lookup và môi trường của privileged process

Một script dùng `sudo` đúng lúc vẫn có thể gặp **command hijacking** nếu helper có quyền cao tìm executable qua một `PATH` hoặc working directory không được kiểm soát.

### 10.1. Command name không đủ để xác định executable

```sh
# Quan sát tên command được phân giải trên Unix.
command -v ls
command -v id
printf 'PATH=%s\n' "$PATH"
```

Trong Bash:

```bash
type -a ls
type -a id
```

`type -a` là cách kiểm tra Bash-specific; POSIX `command -v` có ý nghĩa portable hơn. Kết quả phụ thuộc shell và file trên hệ thống. Với thao tác nhạy cảm, việc dùng **đường dẫn tuyệt đối đến executable đã xác minh** giúp giảm khả năng một command từ thư mục user-writable được tìm trước.

Trong PowerShell:

```powershell
Get-Command -Name 'Get-ChildItem' -All
Get-Command -Name 'where.exe' -CommandType Application -All
$env:PATH -split [IO.Path]::PathSeparator
```

`Get-Command` có thể trả Alias, Function, Cmdlet, ExternalScript và Application. Với external tool, xem `CommandType` và `Source`/`Path` trước khi dùng dưới quyền cao. Đường dẫn đến executable cũng phải được đặt trên filesystem **được bảo vệ khỏi sửa bởi tài khoản ít quyền**.

### 10.2. PATH cố định không đồng nghĩa thư viện/cấu hình đã an toàn

Một số runtime dùng biến môi trường hoặc file config cho:

- Search path của shared libraries/modules.
- Proxy/endpoints và credential helpers.
- Git hooks, plugins, shell profile hoặc loadable modules.
- Tên thư mục tạm, working directory, locale và encoding.

`sudo` thường có cơ chế lọc/đặt lại environment tùy policy, nhưng không được giả định mọi biến nguy hiểm đều đã bị loại. Không truyền nguyên environment của caller vào privileged process; định nghĩa danh sách **biến thực sự cần** và giá trị được xác minh.

### 10.3. Shell startup files là code, không chỉ là dữ liệu

`.bashrc`, `.profile`, PowerShell profile và các shell startup files có thể chứa lệnh, alias/function hoặc cấu hình PATH. Nếu privileged automation khởi động shell dạng interactive/login và đọc profile user-writable, code không tin cậy có thể chạy trước tác vụ chính.

Trong môi trường kiểm soát, có thể chọn shell không tải profile hoặc gọi executable/hàm qua API rõ ràng. Tuy nhiên các flag như `-NoProfile` chỉ giải quyết **một nguồn cấu hình startup**, không thay thế kiểm tra path/module/plugin/cấu hình khác.

### 10.4. Không gọi helper thông qua string được eval

```powershell
$exe = 'C:\Program Files\Approved Tool\helper.exe'
$args = @('--check', 'C:\Data\report.txt')

# Chỉ thực thi khi exe được xác minh, và check được ủy quyền:
# & $exe @args
```

Sự tách biệt `$exe` và `$args` tránh lỗi khi dựng một chuỗi chứa cả command/arguments rồi dùng `Invoke-Expression`. Nhưng **chưa đủ** nếu attacker được chọn `$exe` hoặc argument trở thành một flag đặc quyền nguy hiểm. Vẫn phải allowlist command và tham số, xác minh đường dẫn.

## 11. Current directory, symlink, TOCTOU và xác thực đường dẫn

Một script có thể có quyền đúng, dùng `PATH` cố định, nhưng vẫn ghi nhầm file vì **đường dẫn không phải đối tượng bất biến**. Relative paths được diễn giải theo working directory; symlink/junction có thể trỏ sang nơi khác; người khác có thể đổi entry giữa lúc script kiểm tra và lúc ghi.

### 11.1. Không dựa vào current working directory ngầm

```sh
# Quan sát, không thay quyền.
pwd -P
```

`pwd -P` trong shell hỗ trợ hiển thị đường dẫn vật lý sau khi xử lý các thành phần symbolic link theo ngữ cảnh shell. Nhưng một đường dẫn có thể bị thay đổi sau thời điểm kiểm tra, và `pwd -P` không là kiểm tra quyền hoặc chống TOCTOU.

Trong PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` được PowerShell gán trong ngữ cảnh script/module khi phù hợp; ở interactive prompt có thể rỗng. Muốn tạo path đến tài nguyên của script, `Join-Path` với root được xác định là lựa chọn rõ hơn việc giả định process luôn khởi động từ thư mục của script.

### 11.2. Relative input và absolute output gây nhầm quyền

Giả sử script chạy dưới root, từ working directory do user chọn, rồi mở:

```sh
# Không chạy mẫu này trên hệ thống thật:
# root-run-tool --config ./config.yml --output ./result.txt
```

User có thể kiểm soát `./config.yml` hoặc biến `./result.txt` thành symlink. Nếu process quyền cao tin những path đó, phạm vi tác động có thể mở rộng. Cách phòng thủ gồm:

- Không dùng working directory do caller chọn làm **nguồn code/config tin cậy** của helper.
- Tách input user-provided với các **path đích được allowlist**.
- Từ chối hoặc xử lý có chủ đích symbolic links/reparse points tại boundary.
- Mở file theo API hỗ trợ **no-follow/dirfd/handle-based operations** khi cần chống race.
- Kiểm tra **object/handle thực đã mở** rồi mới thao tác; không chỉ `realpath` hoặc `Resolve-Path` một lần.

### 11.3. TOCTOU: `Test-Path` và `-w` không phải authorization atomic

```powershell
$path = 'C:\Data\report.txt'

# Chỉ kiểm tra sự tồn tại tại thời điểm gọi:
$exists = Test-Path -LiteralPath $path
```

Trên Unix:

```sh
file='./report.txt'
if [ -w "$file" ]; then
    printf 'Writable at check time\n'
fi
```

Giữa kiểm tra và lệnh mở/ghi, entry hoặc ACL có thể đổi. Đây là **time-of-check-to-time-of-use** (TOCTOU). Với tác vụ quan trọng, dùng API mở/tạo thực và **xử lý lỗi phát sinh**. Với yêu cầu no-overwrite, dùng `O_EXCL`, `FileMode.CreateNew` hoặc primitive tương ứng, không chỉ `if not exists` rồi ghi thường.

### 11.4. Symlink/junction có thể thay đổi phạm vi cleanup

Không đưa path từ user input vào lệnh xóa recursive có quyền cao rồi hy vọng quoting đủ an toàn. Quoting bảo vệ **cú pháp shell**, không bảo đảm **đối tượng path trỏ tới** nằm trong phạm vi cho phép.

Trước cleanup, thiết kế workspace **được tạo độc quyền** với ownership/ACL đúng, giữ đường dẫn đã tạo và bảo đảm không cho untrusted process thay nội dung/path. Tránh `rm -rf` hoặc `Remove-Item -Recurse` với path đến từ metadata chưa xác minh; trong bài này không yêu cầu chạy thao tác xóa nào trên dữ liệu thật.

## 12. Tệp tạm, `umask` và đầu ra có quyền phù hợp

Các script thường cần ghi dữ liệu trung gian. Nếu chạy bằng root/Admin, tệp tạm hoặc thư mục output có thể trở thành **root-owned**, user thường không thể sửa hoặc xóa; tệ hơn, một tệp tạm trong thư mục chung có thể bị người khác thay trước khi helper dùng.

### 12.1. Mẫu Bash: tạo workspace riêng với `mktemp -d`

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# mktemp phổ biến trên Linux/macOS, không phải tiện ích POSIX bắt buộc.
workdir=$(mktemp -d) || {
    printf 'ERROR: cannot create private workspace\n' >&2
    exit 73
}

cleanup() {
    # workdir chỉ do mktemp trả về và đã được kiểm tra.
    if [[ -n $workdir && -d $workdir ]]; then
        rm -rf -- "$workdir"
    fi
}
trap cleanup EXIT

printf 'sample data\n' > "$workdir/result.txt"
printf 'Prepared an artifact in a private temporary directory\n'
```

**Lưu ý:**

- Code được thiết kế để chạy **dưới user thường**, không với `sudo bash ...`. Nó có tạo rồi xóa thư mục demo trong vùng tạm của process.
- `mktemp -d` tạo thư mục với tên khó đoán và kiểm tra độc quyền theo công cụ hỗ trợ. `umask 077` hạn chế quyền trên file mới theo mode thông thường.
- Việc cleanup bằng `rm -rf` chỉ được chấp nhận ở đây vì `$workdir` được tạo bởi `mktemp`, **không** lấy từ command-line argument hoặc file cấu hình. Với môi trường tạm dùng chung không tin cậy, cần đánh giá thêm symlink/hardlink và quyền thư mục.
- Một script có thể bị kill bằng `SIGKILL` hoặc máy mất điện nên `trap EXIT` không chạy; quy trình vận hành cần có policy thu gom tệp tạm tồn đọng.
- `set -Eeuo pipefail` là cú pháp **Bash**, không dùng nguyên cho POSIX `/bin/sh`. `pipefail` và `ERR trap` không bảo đảm trong POSIX sh.

### 12.2. Không gửi path tạm user-writable cho root rồi tin ngay

Giả sử script chuẩn bị `/tmp/report.tmp` để root copy vào config. Giữa bước tạo và copy, một user khác có thể thay một entry nếu quyền thư mục/file không phù hợp, hoặc chính user gọi có thể sửa artifact. Đây là **ranh giới trust**, không chỉ một vấn đề permission.

Helper quyền cao nên:

- Nhận **input format hẹp**, validate lại nội dung, kích thước, owner và chính sách.
- Dùng handle-based/open flags phù hợp để chống link/race; tránh `lstat` rồi `open` rời rạc nếu cần guarantee.
- Ghi tới **đích cố định do helper kiểm soát** với mode/ACL cụ thể và no-overwrite/atomic replace theo chính sách.
- Không đọc secret từ input tạm của caller trừ khi được thiết kế và xác thực đúng.

**Không có công thức shell một dòng** nào thay được việc thiết kế privileged helper nếu dữ liệu/path do user ít tin cậy kiểm soát.

### 12.3. File permission mới và permission hiện có

`umask` chỉ ảnh hưởng **quyền tạo mới** dựa trên mode mà ứng dụng xin. Nếu tệp output đã tồn tại với quyền quá rộng, `> file` không tự làm nó hẹp lại. Trên Windows, ACL của file mới có thể được **kế thừa** từ thư mục cha, không có bảng chuyển thẳng `umask 077` sang một DACL Windows.

Thiết kế output nên xác định:

1. File/dir có cần **độc quyền** không?
2. Ai được đọc hoặc ghi dữ liệu?
3. Có được phép ghi đè hay chỉ append?
4. Output có bí mật/PII không?
5. Ai sẽ dọn dẹp, và sau lỗi partial output được xử lý ra sao?

### 12.4. Atomic rename không tự giải quyết authorization

Một workflow thường ghi nội dung vào tệp mới rồi **rename** sang đích nhằm tránh độc giả thấy file ghi dở. Nhưng rename atomic (khi filesystem/API hỗ trợ và đúng điều kiện) **không tự bảo vệ khỏi ghi đè sai đích**, kiểm tra nguồn hoặc thay ACL. Đặc biệt, rename qua filesystem khác có thể không có cùng semantics, và thư mục đích do người khác writable có thể tạo collision/race.

Nếu đích quan trọng, cần hợp đồng cụ thể về **không ghi đè**, xác thực file đã tạo, metadata, rollback và authorization cho từng operation.

## 13. Secrets, environment và log: ít quyền nhưng vẫn có thể rò rỉ dữ liệu

Đặc quyền tối thiểu không chỉ là quyền OS; **secret scope** cũng là quyền. Một token có quyền xóa mọi object trong bucket cloud có thể gây tác hại lớn dù process chạy bằng user thường.

### 13.1. Tránh secret trong command line và log

Các chuỗi argument của process có thể bị công cụ giám sát hoặc người có quyền phù hợp quan sát. Không dùng mẫu:

```sh
# KHÔNG khuyến nghị: secret xuất hiện trong process args/history/log.
# tool --password "secret-value"
```

Tùy API đích, dùng **credential manager/secret store**, ephemeral identity, short-lived token hoặc file descriptor/stdin có bảo vệ. Những kênh này cũng có rủi ro riêng; cần chọn theo threat model, không mặc định stdin luôn bí mật.

### 13.2. Biến môi trường không phải secret store

```powershell
# Ví dụ quan sát tên biến thay vì giá trị:
$present = [bool]$env:APP_TOKEN
"Token configured: $present"
```

Environment có thể bị child kế thừa và có thể xuất hiện trong crash dump, debug tools hoặc log nếu script in toàn bộ environment. `sudo -E`, `Start-Process` với môi trường thừa hoặc CI runner không cô lập có thể khuếch đại phạm vi lộ secret.

Giao quyền bí mật đúng cách:

- Chỉ inject secret cho **bước thực sự dùng**, không cho toàn workflow.
- Dùng secret có **scope hẹp**: read-only nếu chỉ tải, write-to-one-bucket nếu chỉ upload.
- Đặt expiry/rotation theo chính sách.
- Không log input/command-line chứa secret; mask trong lỗi và telemetry.
- Không truyền secret tiếp tới grandchildren nếu chúng không cần.

### 13.3. Không nâng quyền để đọc secret của user khác

Nếu script thiếu quyền đọc private key, không “chữa” bằng root rồi copy key về thư mục world-readable. Hãy xác định identity nào **được phép sở hữu và dùng key**, cấp quyền hẹp tại nơi key nằm hoặc dùng service quản lý secret. Một script nghiệp vụ không nên sửa ownership/ACL của secret một cách tự động vì một lỗi tên đường dẫn.

### 13.4. Error messages cũng là đầu ra bảo mật

Trong log, tốt hơn ghi:

```text
Step=publish-config
Status=denied
Identity=service-account-alias
TargetClass=managed-config
ExitCode=E_PERMISSION
```

thay vì in toàn bộ credential, đường dẫn nội bộ nhạy cảm, nội dung config hoặc environment dump. Tuy vậy, khi điều tra vấn đề quyền thực, **định danh đủ cụ thể** và correlation ID có thể cần được ghi vào hệ thống log có quyền truy cập phù hợp.

## 14. Bash mẫu: script chỉ đọc, từ chối chạy toàn bộ với root

Tình huống: một script muốn **đếm file thường** trong một thư mục do người vận hành chỉ định để làm báo cáo. Không cần quyền quản trị, nên script được thiết kế **fail rõ** nếu chạy với EUID 0.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    printf 'Usage: %s DIRECTORY\n' "${0##*/}" >&2
}

if (( $# != 1 )); then
    usage
    exit 64
fi

if [[ $(id -u) == 0 ]]; then
    printf 'ERROR: do not run this read-only report as root\n' >&2
    exit 77
fi

directory=$1

if [[ ! -d $directory ]]; then
    printf 'ERROR: input is not a directory\n' >&2
    exit 66
fi

# Chỉ là preflight để báo lỗi sớm; thao tác thực vẫn có thể báo EACCES.
if [[ ! -r $directory || ! -x $directory ]]; then
    printf 'ERROR: cannot list/traverse requested directory\n' >&2
    exit 77
fi

# Báo cáo một mức; không đệ quy hoặc ghi/xóa file.
shopt -s nullglob dotglob
count=0
for item in "$directory"/*; do
    if [[ -f $item ]]; then
        ((count += 1))
    fi
done

printf 'File count (top level): %d\n' "$count"
```

### 14.1. Những điểm phòng thủ trong script

1. `set -Eeuo pipefail` áp dụng strict-ish mode trong Bash: thoát khi gặp một số lỗi, biến unset, xử lý pipeline với `pipefail`. Đây **không phải** một hệ thống exception hoàn chỉnh; điều kiện `if`, `!`, `&&`, subshell, command substitution và các ngữ cảnh khác có quy tắc phức tạp của `errexit`.
2. `id -u` đọc EUID; nếu bằng 0, script **từ chối** chạy dưới root vì **không cần thiết**. Không tự gọi `sudo -u` để đoán danh tính người gọi, vì có nhiều cách launch và mapping khác nhau.
3. `directory=$1` lấy đúng một argument. Khi sử dụng, `"$directory"/*` giữ phần path từ biến được quote, còn `*` cố ý dùng glob.
4. `shopt -s nullglob dotglob` là Bash-specific; nó cho phép glob không có match trả danh sách rỗng và bao gồm hidden entries. Không dùng đoạn này trong POSIX sh nguyên văn.
5. `[[ -f $item ]]` thường đi theo symlink tới file trong phép test, nên count không nhất thiết phản ánh số inode “file thường không phải symlink”. Nếu nghiệp vụ yêu cầu loại symlink, thêm kiểm tra `[[ ! -L $item ]]` và cân nhắc race giữa lúc test và lúc đọc.
6. `((count += 1))` được dùng thay `((count++))` vì một biểu thức số học có giá trị 0 có thể trả exit status nonzero và tương tác với `set -e` ngoài ý muốn.
7. Script không cần `sudo`, `chmod`, `chown`, `setfacl` hoặc ghi vào thư mục admin.

### 14.2. Giới hạn của mẫu read-only

`[[ -r $directory && -x $directory ]]` **không là authorization atomic**, và directory có thể bị thay giữa preflight và glob. Việc glob file trong một directory có nhiều triệu entry có thể tiêu tốn bộ nhớ/thời gian. Hơn nữa, `-f` thường kiểm tra file path sau symlink resolution và có thể thấy trạng thái khác tại thời điểm khác.

Với production, cần giới hạn input, timeout, lượng output, policy xử lý symbolic links và nguồn directory. Nhưng điều quan trọng nhất của ví dụ vẫn đúng: một tác vụ chỉ đọc **không cần được chạy bằng root**.

### 14.3. Gợi ý kiểm thử

Trong một thư mục demo **do user hiện tại sở hữu**, tạo hai file rỗng rồi gọi script với đường dẫn có khoảng trắng. Tránh viết đường dẫn vào code rồi dùng `eval`, tránh đổi quyền của thư mục thật để tạo lỗi. Để kiểm tra nhánh thiếu permission, dùng một test account hoặc sandbox được provision sẵn thay vì `chmod 000` lên dữ liệu đang sử dụng.

Nếu script trả `77` khi chạy bằng root, **không chuyển nó thành success** bằng cách nuốt mã lỗi. Runner phải hiểu đó là violation của **execution contract**.

## 15. PowerShell mẫu: inventory chỉ đọc và kiểm tra token rõ ràng

Mẫu sau dùng PowerShell trên **Windows**, nhận một thư mục, chỉ liệt kê số file, từ chối chạy khi token có vai trò Administrator theo UAC do công việc không cần quyền cao. Nó không thay ACL, Registry, service hoặc quyền user.

```powershell
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$Directory
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    $adminRole = [Security.Principal.WindowsBuiltInRole]::Administrator

    if ($principal.IsInRole($adminRole)) {
        throw 'This inventory task should not run elevated.'
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw 'Input directory does not exist or is not accessible.'
    }

    $files = @(
        Get-ChildItem -LiteralPath $Directory -File -Force `
            -ErrorAction Stop
    )

    [pscustomobject]@{
        Success     = $true
        FileCount   = $files.Count
        Identity    = $identity.Name
        Elevated    = $false
    }
}
catch {
    [Console]::Error.WriteLine(
        'ERROR: inventory failed; verify the token, path and access policy.'
    )
    exit 1
}
```

**Chú ý khi chạy:** đoạn `param(...)` cần nằm ở đầu **file `.ps1` hoặc script block** (sau comment/attribute hợp lệ), không dán giữa phiên tương tác rồi mong nó nhận tham số file. Đây là ví dụ đọc/validate/đếm/báo lỗi; **không cần tạo file thực hành** để nghiên cứu cú pháp.

### 15.1. Vì sao có `try/catch` mà vẫn kiểm tra thao tác thực?

`Test-Path` chỉ là preflight. `Get-ChildItem` vẫn có thể lỗi **ngay sau** nếu ACL đổi, share ngắt hoặc directory bị rename. `-ErrorAction Stop` yêu cầu nhiều nonterminating errors của cmdlet trở thành terminating errors; `catch` xử lý rồi script thoát mã 1.

Lỗi chi tiết có thể chứa đường dẫn nhạy cảm, nên bản minh họa chỉ in message ngắn. Trong production cần log nội bộ có hạn chế truy cập, ghi correlation ID và đủ error record để điều tra mà không làm lộ dữ liệu cho caller không được phép.

### 15.2. `-File` là dynamic parameter của FileSystem provider

`Get-ChildItem -File` được hỗ trợ với FileSystem provider trên Windows PowerShell 5.1/PowerShell 7 thông dụng, nhưng không phải mọi provider (Registry, certificates, custom) đều có `-File`. Hàm này dành cho **đường dẫn thư mục filesystem**; nếu muốn xử lý các provider khác, cần khai báo hợp đồng riêng.

### 15.3. Đếm file không chứng minh có quyền đọc mọi file

Một user có thể liệt kê tên file nhưng không đọc nội dung từng file. Ngược lại, trong một số mô hình quyền, file cụ thể đọc được dù directory listing bị hạn chế. Vì vậy, script chỉ tuyên bố **đếm các entry được liệt kê**, không tuyên bố **có quyền đọc dữ liệu bên trong mọi file**.

### 15.4. Windows PowerShell khác PowerShell trên Unix

`WindowsIdentity` và `WindowsPrincipal` là API Windows identity/token, không áp dụng như nhau trên Linux/macOS. Khi xây công cụ đa nền tảng, hãy dùng cơ chế xác định OS của runtime và kiểm tra UID/permissions trên Unix, token/ACL trên Windows. Không suy từ `$PSVersionTable` rằng mọi host đều là Windows.

## 16. CMD/batch: nhận diện identity và giữ lỗi khi không có quyền

Trong batch trên Windows, `whoami` và `whoami /groups` giúp xem identity/token hiện hành. CMD không cung cấp một API native tương đương việc đọc `WindowsPrincipal` theo cách đơn giản; những mẹo thử lệnh quản trị để đo elevation có thể không portable, gây tác dụng phụ hoặc bị giới hạn theo policy.

### 16.1. Batch chỉ đọc, trả mã rõ khi thư mục không truy cập được

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    1>&2 echo ERROR: A directory argument is required
    endlocal & exit /b 64
)

set "TARGET=%~1"

if not exist "%TARGET%\." (
    1>&2 echo ERROR: Directory is unavailable
    endlocal & exit /b 66
)

rem Ví dụ chỉ đọc: thử liệt kê, giữ mã của lệnh vừa chạy.
dir /a "%TARGET%" >nul 2>&1
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: Cannot list directory
    endlocal & exit /b 77
)

echo Directory listing succeeded
endlocal & exit /b 0
```

Đoạn này là minh họa **không tạo/xóa file**, nhưng CMD `dir` vẫn chịu quy tắc path parser, Unicode/code page và quyền. `if exist` không là authorization check; `dir` mới là thao tác đang thử. Một mã lỗi của `dir` cũng có thể do nguyên nhân khác ngoài permission (path biến đổi, lỗi I/O), nên không xem nó là bằng chứng duy nhất của Access Denied. `>nul 2>&1` giúp không phát nội dung file ra stdout, song trong production cần giữ **thông tin lỗi thích hợp** trong log hạn chế thay vì im lặng hoàn toàn.

### 16.2. Không dùng `net session` như kiểm tra quyền chung

Một số batch scripts cũ thử `net session` để suy admin vì lệnh thường cần quyền cao. Nhưng dịch vụ liên quan có thể bị tắt, policy có thể khác, và status của **một command cụ thể** không chứng minh toàn bộ token/quyền. Nếu yêu cầu một permission cụ thể, kiểm tra **chính operation** hoặc dùng helper/API được thiết kế cho mục đích đó.

### 16.3. Khi cần behavior theo mã lỗi

CMD `if errorlevel N` kiểm tra ngưỡng **lớn hơn hoặc bằng N** (thường với mã dương), không phải bằng N. Đọc `%ERRORLEVEL%` trong `( ... )` có thể bị **percent expansion sớm**, nên lưu mã trên dòng riêng ngoài block hoặc dùng delayed expansion có kiểm soát. Đừng thay mã thật của thao tác quyền bằng status của một lệnh `echo` chạy sau.

### 16.4. Hạn chế của `%~1` và path từ người dùng

`%~1` bỏ dấu nháy bao quanh argument thứ nhất theo cú pháp batch, **không xác minh path an toàn**. Một giá trị có chứa dấu nháy lồng, ký tự điều khiển CMD hoặc expansion patterns có thể làm hỏng parser khi được đưa vào lệnh khác. Nếu script nhận path không tin cậy và thực hiện thao tác quan trọng, ưu tiên PowerShell/.NET APIs nhận `-LiteralPath` hoặc file handles, không dựng thêm một lệnh `cmd /c` từ string user cung cấp.

## 17. CI/CD, container và service: danh tính của runner mới là danh tính thực

Một pipeline thành công khi chạy tại máy developer chưa chứng minh nó an toàn dưới CI agent, scheduled task hay service. Các môi trường thường khác về account, group, token, `PATH`, working directory, mount và secret scopes.

### 17.1. Chọn identity của job trước khi viết lệnh

| Môi trường | Nguồn danh tính/quyền phổ biến | Sai lầm thường gặp |
|---|---|---|
| GitHub/GitLab/CI runner | OS user của runner + service tokens | Giả định mọi runner có quyền root/admin |
| Scheduled Task Windows | Task principal/token và tùy chọn “highest privileges” | Chạy highest privileges chỉ để ghi một folder output |
| Windows service | Service account / LocalService / NetworkService / virtual account / gMSA tùy cấu hình | Đồng nhất quyền local và remote SMB |
| Linux systemd service | `User=`, `Group=`, sandbox options và capabilities khi được cấu hình | Chạy mặc định root thay vì provision đúng directory |
| Container | User bên trong image + namespaces/capabilities/mounts | Nghĩ UID 0 trong container = root toàn quyền trên host |
| Kubernetes workload | SecurityContext, service account, mounted tokens, pod policy | Cấp cluster-admin hoặc hostPath write cho app không cần |
| WSL workflow | Linux UID/GID, Windows host identity và mount translation | Giả định chmod/ACL luôn ánh xạ 1:1 giữa WSL và NTFS |

Không cấu hình quyền trực tiếp trong một script nghiệp vụ chạy định kỳ nếu cơ chế orchestrator/deployment có thể **provision identity và permission trước**.

### 17.2. Root trong container là một ngữ cảnh riêng

Container có thể chạy UID 0 bên trong namespace nhưng bị giới hạn bởi Linux capabilities, seccomp, AppArmor/SELinux và mount settings. Ngược lại, nếu container được cấp privileged mode, host PID namespace, writable host mounts hoặc socket quản trị, tác động có thể mở rộng rất lớn.

Giảm quyền container cần phối hợp:

- Image chạy bằng **non-root user** nếu workload cho phép.
- Giảm Linux capabilities (và chỉ cấp capability thật sự cần).
- Filesystem/mount **read-only** cho code/config nếu phù hợp; volume ghi riêng.
- Không mount socket điều khiển host cho app không cần.
- Secret được cấp theo pod/job, không dùng cluster-admin cho mọi tác vụ.
- Thiết lập process limits, network policy và admission policy theo tổ chức.

UID 0/non-root chỉ là một phần; không kết luận bảo mật của container từ một flag duy nhất.

### 17.3. Dịch vụ nên được provision writable directory

Ví dụ một báo cáo chỉ cần ghi dưới `/var/lib/report-service/output`. Thiết kế hợp lý: deployment provision thư mục cho user nhóm `report-service` theo quyền phù hợp, rồi chạy script bằng user đó. Tránh để script tự `chown -R` mọi lần chạy hoặc yêu cầu root vì không biết directory permission.

Trên Windows, tương tự với một directory dưới `C:\ProgramData\ReportService\Output`: ACL nên được provision đúng cho service identity, thay vì toàn bộ job chạy elevated.

### 17.4. CI không tương tác phải fail rõ

Nếu workflow cần privileged operation mà runner chưa được cấp quyền, **đừng rơi vào prompt**:

```sh
# Mẫu gọi khi policy đã có sẵn; không cần thực thi ở bài này:
# sudo -n -- /usr/local/libexec/approved-helper --check
```

Job nên trả nonzero, log yêu cầu quyền cụ thể và để người quản trị sửa provisioning qua quy trình phê duyệt. Không nhét password vào stdin, không tự `chmod 777` workspace, không thử nhiều tài khoản admin được hard-code.

## 18. Luồng lỗi, pipeline và exit code ở ranh giới privilege

Một bước bị từ chối quyền phải được hệ thống điều phối **nhận biết là thất bại**. Việc in `Permission denied` ra stderr là hữu ích nhưng không thay thế exit code; một pipeline có thể che mã của producer; hoặc log command chạy sau có thể ghi đè trạng thái.

### 18.1. Bash: giữ status trong pipeline

```bash
#!/usr/bin/env bash
set -o pipefail

# Minh họa không cần quyền root; producer cố ý báo lỗi.
{ printf 'data\n'; false; } | cat
rc=$?

if (( rc != 0 )); then
    printf 'ERROR: pipeline failed with status %d\n' "$rc" >&2
    exit "$rc"
fi
```

Trong Bash, `set -o pipefail` khiến status pipeline phản ánh một stage nonzero theo quy tắc Bash, thay vì chỉ status stage cuối. Nếu cần biết **mã từng stage**, Bash còn có mảng `PIPESTATUS`, nhưng phải lưu/đọc **ngay sau pipeline**: một lệnh xen giữa có thể thay trạng thái.

Mẫu này **không phải** cách POSIX sh chung, vì POSIX không yêu cầu `pipefail` hoặc `PIPESTATUS`. Với bước privileged quan trọng, thường nên **tách command ra khỏi pipeline** hoặc dùng process manager thu exit code thật của từng child.

### 18.2. PowerShell: nonterminating errors khác native exit code

```powershell
try {
    # Cmdlet chỉ đọc, nhưng path có thể không tồn tại.
    Get-Item -LiteralPath 'C:\NonexistentLessonFile.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Warning 'Read operation failed; do not auto-elevate.'
}
```

Với **cmdlet**, `-ErrorAction Stop` chuyển nhiều nonterminating errors thành terminating errors mà `catch` có thể xử lý. Với native executable, mã exit thường cần đọc từ `$LASTEXITCODE` ngay sau lời gọi. `$?` là Boolean của lệnh gần nhất, **không** là mã exit numeric.

```powershell
# Windows: chạy CMD con trả mã 13, không có thao tác quản trị.
& $env:ComSpec /d /c 'exit /b 13'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    "Native step failed with code $rc"
}
```

Không kết luận “có `try/catch` là tự động bắt mọi native nonzero” trong Windows PowerShell 5.1. Trên các phiên bản PowerShell mới hơn có preference riêng cho native error handling, vì thế script cần **nêu phiên bản/chính sách** và kiểm tra `$LASTEXITCODE` khi muốn hành vi nhất quán.

### 18.3. CMD: không che mã của command quyền cao bằng `echo`

```bat
@echo off
setlocal DisableDelayedExpansion

cmd /d /c exit /b 13
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: Required operation failed
    endlocal & exit /b 13
)

echo Completed
endlocal & exit /b 0
```

Ở đây CMD con **cố ý** trả mã 13 để kiểm thử nhánh lỗi. Mã lỗi được lưu ngay trên dòng kế tiếp và script thoát nonzero. Không dùng `some-important-tool | findstr ...` rồi lấy status của `findstr` làm bằng chứng công cụ bên trái thành công.

### 18.4. Lỗi thiếu quyền không phải lý do retry bằng quyền cao hơn

Lỗi `EACCES`/`EPERM` trên Unix hoặc `Access denied` trên Windows có thể do ACL, file lock/share mode, sandbox policy, path sai, account khác hoặc object đã đổi. Retry với root/Admin không giải quyết đúng nguyên nhân trong mọi trường hợp, và có thể tạo **một đường hành vi có tác dụng phụ khác**.

Script nên:

1. Phân loại lỗi và **resource/operation** thất bại.
2. Dừng ở bước an toàn, giữ exit code/semantic error cho caller.
3. Ghi hướng khắc phục **theo provisioning**: “cấp write cho service account ở directory X”, không “hãy chạy cả job như Administrator”.
4. Không tự retry nếu thao tác đã có thể **thực hiện được một phần** và không idempotent.

## 19. Chống privilege escalation qua dữ liệu và command cấu hình

Một script có thể chạy user thường nhưng **được service/tác vụ elevated gọi lại** sau đó. Khi code hoặc file cấu hình của script ở thư mục user-writable, một user ít quyền có thể thay nội dung để được thực thi với quyền cao. Đây là lý do tách **code tin cậy** và **input data**.

### 19.1. Bản kiểm soát trust boundary

| Thành phần | Thường do ai sửa? | Quy tắc với privileged helper |
|---|---|---|
| Executable/script code | Maintainer/administrator đã được phê duyệt | Không lấy từ path do user thường ghi được |
| Config có thể thay command/hook/module | Người có quyền cấu hình | Xem như **code-equivalent** nếu có khả năng thay cách thực thi |
| File dữ liệu nhập | Caller hoặc bên ngoài | Parse theo định dạng hạn chế, không `eval` |
| Đích ghi quản trị | Provisioning policy | Cố định hoặc allowlist bằng kiểm tra path/handle an toàn |
| PATH, environment, locale | Launcher/caller | Chọn lọc và validate ở boundary |
| Temp directory | Process/caller | Private, độc quyền, không dùng path đoán được |
| stdout/stderr/exit code | Process đang thực thi | Không trộn với dữ liệu nhạy cảm; kiểm tra ở caller |

### 19.2. Không nạp module/plugin ở thư mục do người ít quyền ghi

PowerShell `Import-Module`, Bash `source`, POSIX `. script.sh`, hoặc `cmd /c` một batch file đều có thể thực thi logic. Nếu helper privileged tải module từ current directory hay user-provided path, đó là **thực thi code theo nguồn không tin cậy**, không chỉ “đọc configuration”.

Chọn module/command theo absolute path đã provision, kiểm tra signature/hash hoặc cơ chế trust thích hợp, và không dùng plugin search path có phần tử writable bởi user không được ủy quyền.

### 19.3. Option injection không biến mất chỉ vì quoting đúng

Ví dụ: một filename bắt đầu bằng `-` có thể bị một native tool coi là option. Trên một số CLI POSIX, `--` đánh dấu kết thúc options, nhưng không phải mọi executable hỗ trợ.

```sh
filename='-dangerous-looking-name.txt'
# Nếu công cụ hỗ trợ -- và đã được xác minh:
# tool -- "$filename"
```

Quoting đúng giúp **giữ một argument**, nhưng ứng dụng đích vẫn cần phân biệt **data argument** với **option argument**. Với privileged helper, không cho user chọn option quyền mạnh dưới danh nghĩa tên file hay field cấu hình.

### 19.4. Việc kiểm tra chữ ký và hash cũng có boundary

Hash/checksum xác minh **byte nội dung** tại thời điểm tính. Nếu privileged helper sau đó mở lại path do user ít quyền kiểm soát, file có thể bị thay thế. Đối với hệ thống cần bảo đảm mạnh, helper nên đọc/validate từ **handle nhất quán** hoặc cơ chế artifact store bảo vệ chống thay đổi giữa validation và use, thay vì chỉ tin hash được unprivileged caller khai báo.

## 20. Ma trận kiểm thử least privilege

Không thể kiểm tra thiết kế quyền chỉ bằng “chạy bằng admin và thấy thành công”. Cần có **negative tests**: thiếu quyền, sai identity, thư mục không writable, input path đổi và CI không tương tác.

| Tình huống | Điều kiện kiểm thử | Kết quả mong đợi |
|---|---|---|
| User thường chạy tác vụ chỉ đọc | Có quyền list directory | Success, không yêu cầu nâng quyền |
| User root chạy tác vụ chỉ đọc của mục 14 | EUID = 0 | Từ chối có chủ đích, exit 77 |
| File không tồn tại | Input path sai | Thông báo rõ, nonzero; không tự tạo file thay thế |
| Directory không truy cập được | ACL/mode từ chối | Fail có kiểm soát; không tự `chmod`/`icacls` |
| Runner không có sudo permission | `sudo -n` được policy từ chối | Fail-fast, không hỏi mật khẩu trong CI |
| Administrator member nhưng token filtered | Windows UAC standard token | Không giả định đang elevated |
| Elevated process thiếu remote permission | Share ACL/auth khác local | Report đúng remote permission, không tự tăng local privilege |
| Command path bị trỏ nhầm | `PATH` có thư mục khác thứ tự | Dùng allowlisted/verified absolute command path |
| Shell profile/module không tin cậy | Profile nằm trong user-writable location | Privileged workflow không phụ thuộc code ấy |
| Config/helper path bị sửa giữa chừng | Race hoặc symlink | Không ghi sai đích; authorization ở boundary dùng operation/handle an toàn |
| Tệp output đã tồn tại | No-overwrite policy | Từ chối, giữ nguyên dữ liệu gốc |
| Temp workspace collision | Tên tạm giống trước đó | Tạo độc quyền hoặc fail; không ghi đè |
| Secret bị child kế thừa | Child không cần token | Không inject token vào child; log không tiết lộ |
| Native tool trả nonzero | Simulated failure | Job exit nonzero, không bị filter/log command che |
| CMD group mở rộng status sớm | Đọc `%ERRORLEVEL%` trong ngoặc | Test phát hiện và sửa flow |
| Unicode/path chứa dấu cách | `C:\Work Files\...` | Truyền đúng một path, không `eval` |
| File bị đổi giữa check/use | Parallel rename test sandbox | Không thao tác ngoài scope/không overwrite |
| Service restart sau khi cập nhật config | Helper permission cụ thể | Chỉ đúng service được ủy quyền, không cấp full admin cho job |

### 20.1. Kiểm thử theo hai danh tính độc lập

Để kiểm tra **tách quyền**, nên xây ít nhất hai vai trò trong môi trường thử nghiệm do quản trị cung cấp:

- **Caller (user thường):** có quyền chuẩn bị artifact trong workspace riêng; không có quyền sửa config system/service.
- **Helper identity:** chỉ có quyền thực hiện một operation được cho phép, trên một đích đã quy định.

**Các phép thử cần có:** caller gửi input hợp lệ, input sai dạng, path vượt scope, symlink, file quá lớn, duplicate request, và trường hợp helper bị gọi từ account không được ủy quyền. Kỳ vọng helper từ chối mọi input vượt policy **dù caller đã kiểm tra trước đó**.

Không cần tạo user/admin thật trong bài học. Có thể mô tả và chạy test trong sandbox do team quản trị provision, hoặc dùng mock helper để kiểm tra flow/exit code.

### 20.2. Kiểm thử trong CI nên có hai tầng

**Unit tests** cho code và input validation: chạy user thường, xác minh command/argument arrays, các path được phép, thông báo, error code và không bị log secret. **Integration tests** cho quyền OS thực: chạy trên một runner/VM được provision với ACL/UID/GID/token đúng; xác minh chỉ operation đã cấp là thành công, operation ngoài scope bị từ chối.

Trong CI thông thường, không chạy các phép thử thay owner, đổi sudoers, sửa ACL của máy thật hoặc mở rộng quyền runner chỉ để “test nhanh”.

### 20.3. Mã lỗi nên có ý nghĩa, không phụ thuộc nguyên văn stderr

Mỗi script nên công bố quy ước của riêng nó, ví dụ:

| Mã ví dụ | Ý nghĩa do script định nghĩa | Hành động caller |
|---:|---|---|
| 0 | Hoàn tất tác vụ hợp lệ | Tiếp tục |
| 64 | Tham số sai/thiếu | Sửa input |
| 66 | Tài nguyên đầu vào không có hoặc không dùng được | Kiểm tra input/path |
| 73 | Không thể tạo artifact/workspace | Kiểm tra dung lượng, quota, permission |
| 77 | Không đủ quyền/vi phạm execution policy của script | Kiểm tra provisioning, không tự sudo |
| 70 | Lỗi nội bộ khác trong ví dụ | Điều tra |

Đây là **quy ước minh họa gần với một số tên trong `sysexits`**, không có nghĩa tất cả shell/tool trên mọi OS bắt buộc dùng đúng bảng này. Windows process exit codes và các mã native/tool cụ thể có thể có ngữ nghĩa khác. Luôn tài liệu hóa contract của **script hiện tại** và phân biệt với mã lỗi gốc.

### 20.4. Cơ chế log có thể làm lộ quyền

Log debug không nên chứa `sudo -l` đầy đủ, danh sách ACL của mọi thư mục nhạy cảm, nội dung secret, toàn bộ environment hoặc bất kỳ artifact nào từ account có quyền cao nếu không có policy. Để audit vẫn hữu ích, ghi identity alias đã kiểm duyệt, operation, resource class, decision, exit code, timestamp và correlation ID vào **kho log có quyền truy cập phù hợp**.

### 20.5. Không dùng test “bất cứ user nào cũng ghi được” làm tiêu chí thành công

Nếu test dưới account quyền cao luôn pass, nhưng test account chuẩn cũng pass bằng cách cấp quyền ghi rộng cho mọi user, thì mục tiêu least privilege vẫn **thất bại**. Phép thử phải có:

1. Một operation hợp lệ **được phép thành công** với identity được chỉ định.
2. Một operation **ngoài scope được kỳ vọng bị từ chối**.
3. Bằng chứng rằng không có process nào của workflow **được cấp quyền rộng hơn** cần thiết.

## 21. Bảng đối chiếu Bash/POSIX, PowerShell và CMD

| Nhu cầu | Unix/Bash/POSIX | PowerShell Windows | CMD |
|---|---|---|---|
| Identity hiện hành | `id`, `id -u`, `id -G` | `whoami /user`, `WindowsIdentity.GetCurrent()` | `whoami /user` |
| Nhóm/quyền token | `id -G`, mode/ACL/capabilities | `whoami /groups`, `/priv`, token API | `whoami /groups` |
| Xem permission file | `ls -l`, `getfacl` nếu có | `Get-Acl`, `icacls` | `icacls` |
| Kiểm tra thực thi quá quyền | `id -u` (không đủ cho mọi quyền) | WindowsPrincipal token role; access check theo object | Cần API/logic bổ sung; không dựa vào một mẹo |
| Hạn chế permission file mới | `umask`, mode/ACL, create-exclusive | DACL/ACL kế thừa, `FileMode.CreateNew` | Thường theo ACL của thư mục cha |
| Chạy một bước có quyền cao | `sudo`/doas/polkit/helper đã provision | Helper/service/UAC riêng có chủ đích | Gọi helper/quy trình được cấp quyền, không tự toàn batch elevated |
| Chạy CI không hỏi password | `sudo -n` khi policy cho phép | Dùng task/service principal đã provision | Chạy đúng identity runner |
| Bảo toàn mã thoát | `$?`, `PIPESTATUS` (Bash), `pipefail` | Native `$LASTEXITCODE`, cmdlet `-ErrorAction Stop` | `%ERRORLEVEL%`, `if errorlevel` |
| Path không tin cậy | Quote và xử lý symlink/TOCTOU bằng API | `-LiteralPath`, handle/ACL; không `Invoke-Expression` | Quote/escape CMD phức tạp, hạn chế input |
| Scope của permission | UID/GID, mode, ACL, capabilities, MAC | SID/token/DACL/integrity, share permissions | Dựa vào token/DACL Windows |

Sự khác nhau không chỉ là lệnh kiểm tra quyền. Cấu trúc **token/identity**, **file permission**, **process creation**, **shell quoting** và **cơ chế elevation** của các OS khác nhau; khi chuyển script, cần chuyển **mục tiêu authorization** thay vì dịch từng cú pháp.

## 22. Bài tập tình huống có đáp án

### Bài A — Script đọc báo cáo có cần root?

**Tình huống:** Script đọc danh sách file mà user đang làm việc có quyền liệt kê, sau đó in số lượng ra stdout. Người vận hành đề xuất `sudo ./report.sh` để khỏi gặp lỗi.

**Đáp án:** Không cần. Chạy bằng user thường, khai báo quyền đọc/list chính xác và fail khi đường dẫn không truy cập được. Chạy bằng root mở rộng tác động của lỗi parsing/PATH mà không đem lại lợi ích cho tác vụ hợp lệ. Có thể chủ động **từ chối EUID 0** như mẫu mục 14.

### Bài B — Phân biệt RUID và EUID

**Câu hỏi:** Vì sao `echo "$USER"` không phải cách xác minh Unix effective UID?

**Đáp án:** `USER` là biến môi trường, có thể bị set lại. `id -u` lấy effective UID theo cơ chế của lệnh `id` trong môi trường Unix, nhưng **có EUID 0 cũng không chứng minh được mọi quyền** khi namespace/capability/MAC policy giới hạn.

### Bài C — User thuộc Administrators nhưng PowerShell không được phép ghi

**Tình huống:** Windows user là thành viên Administrators, nhưng một PowerShell đang chạy không ghi được file bảo vệ.

**Đáp án:** UAC có thể cho PowerShell một **filtered token** chưa elevated. Ngoài ra DACL, share permissions hoặc policy khác vẫn có thể từ chối cả process elevated. Dùng `whoami /groups` và token API để xem ngữ cảnh; **không nâng quyền toàn script** khi chỉ một operation cần authorization riêng.

### Bài D — Cần ghi một report dưới thư mục dịch vụ

**Tình huống:** Một job được chạy mỗi giờ, chỉ cần tạo file trong `/var/lib/app/reports`. Hiện job chạy root.

**Đáp án:** Provision directory với owner/group/ACL đúng cho **service user** chuyên biệt; chạy job dưới identity đó. Đảm bảo job không có quyền sửa code, config hoặc dữ liệu ngoài phạm vi. Không `chmod -R 777 /var/lib` và không tự chown toàn tree ở mỗi lần chạy.

### Bài E — Vì sao `sudo echo ... > /etc/file` thường thất bại?

**Đáp án:** Toán tử `>` được **shell gọi** xử lý, không phải chương trình `echo` được nâng quyền. Shell không có quyền vẫn không thể mở file protected để ghi. Không sửa bằng cách cho toàn interpreter root một command string không tin cậy; hãy dùng privileged helper có nhiệm vụ **ghi đúng một đích** với validation và authorization.

### Bài F — `sudo -E` có phải cách luôn đúng để giữ cấu hình?

**Đáp án:** Không. Việc bảo tồn environment rộng có thể đưa PATH, library/module search paths, proxy và config của user vào privileged process, tạo đường hành vi bất ngờ. Chỉ truyền **biến thật sự cần** qua policy có kiểm soát; để tool quyền cao có environment deterministic.

### Bài G — `sudo -n` làm gì khi thiếu quyền?

**Đáp án:** `-n` là chế độ **non-interactive**: sudo không hỏi password, sẽ fail khi cần xác thực mà không có sẵn cơ chế đáp ứng. Nó **không cấp quyền** và **không tự cho chạy** command chưa được sudoers/policy ủy quyền. CI phải báo nonzero và dừng, không nhúng mật khẩu.

### Bài H — Vì sao `Test-Path` trước `Rename-Item` chưa chống race?

**Đáp án:** Entry/ACL có thể đổi **giữa** kiểm tra và rename, tạo lỗi TOCTOU. Với no-overwrite và tác vụ nhạy cảm, phải dùng primitive/API thao tác filesystem có bảo đảm phù hợp, kiểm tra status của operation **thực**, thay vì cho phép ghi dựa trên kết quả `Test-Path` vài mili-giây trước đó.

### Bài I — Thư mục có quyền `r` nhưng không có `x`

**Câu hỏi:** Trên Unix, có thể luôn mở mọi file bên trong chỉ vì directory cho phép đọc danh sách tên không?

**Đáp án:** Không. Đối với thư mục, `x` liên quan **search/traverse**; quyền đọc directory và quyền đi qua component là hai khía cạnh khác nhau. Cần xét quyền từng path component và file đích, ACL và policy khác. `r` directory không đồng nghĩa có quyền đọc nội dung mọi file.

### Bài J — `umask 077` sửa quyền file đã có?

**Đáp án:** Không. `umask` giới hạn mode khi **tạo mới** theo API tương ứng, không tự đổi ACL/mode của existing file. Nếu `> file` mở file đã tồn tại, file có thể bị truncate và giữ permission cũ. Với artifact bí mật, tạo độc quyền trong private workspace và kiểm soát đích.

### Bài K — Tệp tạm trong thư mục dùng chung

**Tình huống:** Script quản trị tạo `/tmp/config.tmp` rồi copy nó vào file cấu hình hệ thống. Có vấn đề gì?

**Đáp án:** Tên tạm dễ đoán và thư mục dùng chung có thể tạo race/symlink/path replacement. Privileged helper không được tin một path tạm do user ít quyền kiểm soát. Cần workspace private và thao tác tạo độc quyền; helper xác minh input qua handle/policy và chỉ ghi vào đích đã cho phép, không dùng path user-writable làm authority.

### Bài L — Tại sao file thuộc root xuất hiện sau khi chạy script?

**Tình huống:** User chạy `sudo ./build.sh` để build artifact trong workspace của mình, sau đó không thể sửa file build.

**Đáp án:** Khi toàn script chạy dưới root, file được tạo có thể thuộc root và khiến workflow user thường bị lỗi. Cách khắc phục đúng là chạy **bước build dưới user thường**, chỉ tách thao tác cần quyền cao sau khi artifact đã được xác minh, không `chown -R` bừa vào workspace không kiểm soát.

### Bài M — File ACL Allow có bảo đảm ghi được?

**Đáp án:** Không. Effective access có thể phụ thuộc ACE khác (đặc biệt Deny), inheritance, token SIDs, share permissions, integrity, service policy và quyền trên đường dẫn cha. `Get-Acl` giúp điều tra nhưng không thay thế **kết quả thao tác thật** ở đúng identity.

### Bài N — Windows service elevated không ghi được SMB share

**Đáp án:** Remote identity/credential và quyền trên SMB server khác local admin token. Xác định principal dùng cho network access, share permissions và server-side ACL; không giải quyết bằng việc tiếp tục tăng local privilege hoặc chạy service dưới tài khoản người dùng có quyền quá rộng.

### Bài O — PATH và fake executable

**Tình huống:** Helper privileged gọi `backup-tool` không có absolute path. User có thể ghi một thư mục nằm trước trong `PATH` mà helper dùng.

**Đáp án:** Rủi ro **command hijacking**: helper có thể chạy executable khác với kỳ vọng. Cần resolve từ vị trí tin cậy, path/cấu hình đã được bảo vệ, tránh môi trường search path của caller. Absolute path chỉ hữu ích nếu file và các thành phần thư mục cha cũng **không bị user không được ủy quyền thay thế**.

### Bài P — Secret trong environment có đủ an toàn?

**Đáp án:** Không. Environment có thể được child kế thừa, xuất hiện trong debug/crash dump hoặc log, bị quan sát bởi process có quyền thích hợp. Chỉ cấp token có scope hẹp vào process cần dùng; tránh in biến và dùng secret store/identity mechanism của platform khi có.

### Bài Q — Container chạy UID 0 là root trên host?

**Đáp án:** Không thể khẳng định. User namespace, capabilities, seccomp, mounts và policy quyết định thực quyền; container root không nhất thiết tương đương host root. Tuy nhiên privileged container hoặc writable host mounts có thể tạo quyền rất lớn. Phải đánh giá **tập tài nguyên và operation thực**, không chỉ `id -u`.

### Bài R — Pipeline có thể giấu mã lỗi của bước cần quyền?

```bash
{ printf 'report\n'; false; } | cat
```

**Đáp án:** Có. Nếu không có `pipefail` trong Bash, status pipeline thông thường phản ánh stage cuối, có thể là 0 dù producer thất bại. Với bước quan trọng, bật `pipefail` theo đúng Bash, giữ trạng thái ngay và/hoặc tách bước để thu exit code của process thật. POSIX sh và CMD không có cùng semantics.

### Bài S — Một task elevated thực thi script từ thư mục user-writable

**Tình huống:** Scheduled task Windows được cấu hình “Run with highest privileges”; file `C:\Users\Public\job.ps1` có thể bị user ít quyền sửa.

**Đáp án:** Đây là ranh giới rất rủi ro. Người sửa code có thể thay logic task sẽ chạy dưới token cao. Script/executable và config có khả năng điều khiển command phải nằm tại vị trí được **bảo vệ quyền sửa**, task definition cần quyền chỉnh hạn chế; input user được xem là data và validate tại boundary.

### Bài T — Phân rã một tác vụ triển khai

**Yêu cầu:** Quy trình cần (1) tải artifact, (2) giải nén, (3) xác minh hash/ký, (4) đặt đúng config vào directory được quản trị và (5) kiểm tra service. Hãy xác định bước có thể chạy quyền thường.

**Đáp án:** Các bước chuẩn bị, giải nén trong workspace private và xác minh theo nguồn/chữ ký tin cậy có thể chạy **user thường**. Bước ghi config được quản trị nên là **helper/operation quyền hẹp**, helper cần tự xác minh input ở boundary và đặt file đúng owner/mode/path. Bước kiểm tra service nên dùng **API read-only** bằng user thường nếu policy cho phép; nếu service control/reload cần quyền, lại tách thao tác hẹp đó. Tất cả bước phải có exit code, log an toàn và rollback plan, không chạy toàn pipeline root chỉ vì bước 4 có yêu cầu bảo vệ.

## 23. Checklist thiết kế và tổng kết

### 23.1. Checklist trước khi review một automation script

- [ ] **Mục tiêu rõ:** tài nguyên và operation nào script thực sự cần?
- [ ] **Danh tính rõ:** user/group/token nào khởi chạy dưới interactive shell, CI, service và scheduled task?
- [ ] **Không root/admin mặc định:** mọi bước có thể chạy quyền thường đều được chạy quyền thường.
- [ ] **Phần cần quyền được tách:** chỉ một executable/helper/operation xác định nhận quyền cao.
- [ ] **Code privileged được bảo vệ:** executable, module, profile, cấu hình có khả năng điều khiển code không user-writable.
- [ ] **Command path kiểm soát:** helper không tìm nhầm executable qua PATH hay current directory của caller.
- [ ] **Environment tối thiểu:** không tự kế thừa toàn bộ biến môi trường/secret từ process ít tin cậy.
- [ ] **Input ở boundary được xác thực lại:** kiểu dữ liệu, kích thước, allowlist path, quyền owner, format và nguồn.
- [ ] **Không eval command string:** không đưa user input vào `sudo bash -c`, `Invoke-Expression` hoặc `cmd /c` bừa bãi.
- [ ] **Path traversal/symlink/TOCTOU được xét:** không chỉ kiểm tra existence rồi tin kết quả mãi.
- [ ] **Tệp mới có permission đúng:** `umask`/mode/ACL, tạo độc quyền khi cần, xử lý existing files.
- [ ] **Workspace tạm private:** tên không đoán được, không dùng `/tmp/name-fixed` cho bước quyền cao.
- [ ] **Không overwrite ngoài scope:** destination fixed/allowlisted; không có recursive delete trên path chưa xác minh.
- [ ] **Secrets hạn chế scope:** token chỉ có quyền cần, không log hoặc truyền qua command line khi tránh được.
- [ ] **Luồng output có hợp đồng:** stdout cho dữ liệu, stderr cho diagnostic, log có quyền phù hợp.
- [ ] **Exit status không bị che:** giữ mã native/permission errors ngay sau thao tác, không nhầm pipeline status.
- [ ] **Không auto-elevation khi thiếu quyền:** fail rõ, yêu cầu provisioning có phê duyệt.
- [ ] **Kiểm thử negative:** tài khoản thường bị từ chối đúng các operation ngoài phạm vi.
- [ ] **Kiểm thử headless:** không prompt password/UAC trong CI/service không tương tác.
- [ ] **Có hậu kiểm và rollback:** trạng thái sau thất bại/partial completion được thiết kế rõ.

### 23.2. Bốn nguyên tắc ngắn nhất

**1. Chỉ cấp quyền theo thao tác và đích.** Không biến một nhu cầu ghi một file thành toàn bộ session root/Administrator.

**2. Coi dữ liệu đến từ process ít quyền là không tin cậy tại boundary.** Đừng để path/config/argument của caller lựa chọn hoạt động ngoài scope của helper.

**3. Quyền thực tế là thuộc tính process + object + operation.** `id -u`, `whoami`, membership hay một DACL entry riêng lẻ không thay cho access check thật.

**4. Thất bại phải an toàn và quan sát được.** Thiếu quyền → mã lỗi và chẩn đoán; không tự mở rộng ACL, tự nâng quyền, bỏ stderr hay báo success giả.

**Kết luận:** Một script đáng tin cậy không phải script “chạy được ở mọi nơi” nhờ quyền cao. Nó là script **chỉ có quyền cần thiết**, biết giới hạn thao tác, có ranh giới tin cậy rõ giữa bước thường và bước được ủy quyền, không để đường dẫn/biến môi trường dẫn tới command hijacking và trả kết quả có thể kiểm tra. Đó là nền tảng để tự động hóa Bash, PowerShell và CMD an toàn trong máy cá nhân, server, CI và dịch vụ.

### Tài liệu tham khảo kỹ thuật

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — shell, expansion, redirection và exit status.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — `set`, traps, pipelines, parameter expansion.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html) — UIDs, GIDs và identity trong process.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capabilities và giới hạn đặc quyền.
- [Linux man-pages — open(2)](https://man7.org/linux/man-pages/man2/open.2.html) — file descriptors, flags như `O_EXCL`/`O_NOFOLLOW`.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — path lookup và permission.
- [Linux man-pages — sudoers(5) (sudo project)](https://www.sudo.ws/docs/man/sudoers.man/) — sudo policy và giới hạn command authorization.
- [Microsoft Learn — Access Tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-tokens) — user, groups, privileges trong token.
- [Microsoft Learn — Access Control Lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists) — DACL/ACE.
- [Microsoft Learn — How User Account Control Works](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works) — UAC và tokens.
- [Microsoft Learn — Windows Integrity Mechanism](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control) — integrity levels.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl) — đọc ACL với PowerShell.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — process creation/RunAs.
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem) — liệt kê filesystem.
- [Microsoft Learn — icacls](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls) — quyền Windows filesystem.
- [Microsoft Learn — Task Security Context](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks) — principal và permissions của scheduled tasks.
- [Microsoft Learn — FileMode.CreateNew](https://learn.microsoft.com/en-us/dotnet/api/system.io.filemode) — tạo file không ghi đè.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — chạy service với identity và sandbox policy.
