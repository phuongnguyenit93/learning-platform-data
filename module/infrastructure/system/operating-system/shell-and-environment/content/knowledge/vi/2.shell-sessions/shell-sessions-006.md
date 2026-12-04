# Thư mục làm việc, người dùng và quyền hiệu lực

## 1. Ba yếu tố quyết định lệnh có chạy đúng hay không

Khi nhập `cat config.json` hoặc `./deploy.sh`, shell không thực thi lệnh trong một khoảng trống. Mỗi phiên dòng lệnh có ngữ cảnh: **thư mục làm việc hiện tại** xác định nhiều đường dẫn tương đối; **danh tính đang chạy** xác định chương trình đại diện cho ai; và **quyền hiệu lực** xác định thao tác nào thực sự được hệ điều hành cho phép. Ba yếu tố này tương tác nhưng không đồng nhất.

Ví dụ, một người dùng có thể mở đúng dự án nhưng không sửa được tệp vì thiếu quyền ghi. Ngược lại, cùng người dùng có quyền ghi tệp nhưng chạy script từ thư mục khác khiến `./config.json` trỏ nhầm vị trí. Một tác vụ chạy trong CI hoặc dịch vụ có thể gặp cả hai vấn đề vì thư mục làm việc và tài khoản chạy không giống terminal tương tác.

Mục tiêu của bài thuộc chương **Phiên làm việc** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: xác định rõ đường dẫn được giải quyết ở đâu, chương trình được chạy dưới danh tính nào, quyền được kiểm tra bằng cơ chế nào, và chẩn đoán sự khác biệt giữa Bash với PowerShell. Kỹ năng này là nền tảng để viết script, cấu hình `PATH`, điều khiển tiến trình và tự động hóa an toàn, có thể kiểm tra.

## 2. Thư mục làm việc hiện tại (current working directory)

**Thư mục làm việc hiện tại (CWD)** là vị trí gốc để hệ thống giải quyết các đường dẫn tương đối trong ngữ cảnh một tiến trình hoặc phiên shell. Đường dẫn tuyệt đối không phụ thuộc CWD, còn `./data/report.csv`, `../config/app.yml` thường phụ thuộc vào nó.

Giả sử dự án có cấu trúc:

```text
workspace/
├── app/
│   └── run.sh
├── config/
│   └── settings.json
└── data/
    └── input.csv
```

Khi CWD là `workspace/`, `./config/settings.json` trỏ đến tệp cấu hình. Khi CWD là `workspace/app/`, cùng chuỗi ấy lại trỏ đến `workspace/app/config/settings.json`, có thể không tồn tại. Vị trí của script `run.sh` **không tự động** trở thành CWD chỉ vì nó đang được chạy.

### 2.1. Xem và đổi CWD trong Bash

```bash
pwd                 # In thư mục làm việc hiện tại
pwd -P              # In đường dẫn vật lý, giải quyết symlink khi có thể
ls -ld .            # Xem metadata của chính thư mục hiện tại
cd /tmp             # Đi đến /tmp trên hệ Unix
cd -                # Quay về thư mục trước đó
cd                 # Về home theo cấu hình phiên shell
```

Trong Bash, `cd` là builtin đổi thư mục làm việc của **shell hiện tại**. Chương trình ngoài được gọi sau đó thông thường kế thừa CWD mới tại lúc khởi chạy:

```bash
pwd
bash -c 'echo "Thu muc cua tien trinh con: $PWD"; cd /; pwd'
pwd
```

Trong ví dụ, Bash con bắt đầu từ vị trí được kế thừa rồi tự chuyển đến `/`. Câu lệnh `pwd` sau cùng ở shell cha vẫn ở thư mục trước đó: một tiến trình con không thể dùng `cd` để đổi CWD của tiến trình cha.

Một số shell giữ đường dẫn **logic** đã đi qua symbolic link. Vì thế `pwd` hoặc biến `$PWD` có thể cho chuỗi đường dẫn khác với `pwd -P`. Khi cần xác định đường dẫn vật lý, hãy dùng `pwd -P`; khi cần hiển thị chính đường dẫn người dùng đã điều hướng, `pwd -L` thường phù hợp.

### 2.2. Xem và đổi vị trí trong PowerShell

```powershell
Get-Location
Set-Location -LiteralPath $env:TEMP
Get-Location
Push-Location -Path $HOME
Get-Location
Pop-Location
```

Trong PowerShell, `pwd` là alias của `Get-Location`, `cd` là alias của `Set-Location`. `Push-Location` ghi nhớ vị trí trước khi chuyển, còn `Pop-Location` khôi phục vị trí từ ngăn xếp.

Có một khác biệt: PowerShell hỗ trợ **provider**, ví dụ `FileSystem`, `Env:` và trên Windows còn có `Registry`. `Get-Location` có thể trả về một vị trí provider thay vì đường dẫn thư mục bình thường. Biến `$PWD` là đối tượng vị trí PowerShell, không phải cùng kiểu chuỗi với `$PWD` của Bash. Với đường dẫn dùng cho chương trình native, nên chọn rõ vị trí trong FileSystem và chuyển thành đường dẫn tệp thích hợp.

```powershell
Get-Location -PSProvider FileSystem
$currentPath = (Get-Location -PSProvider FileSystem).Path
Join-Path $currentPath 'config.json'
```

Các chương trình native được PowerShell khởi chạy vẫn chạy trong một ngữ cảnh có thư mục làm việc; còn lệnh thao tác trực tiếp trên provider PowerShell có quy tắc đường dẫn của provider tương ứng.

### 2.3. Thư mục làm việc khác thư mục chứa script

Đây là nguyên nhân thường gặp khiến “chạy tay được, chạy CI lỗi”. Ví dụ khi ở `workspace/` và gọi `bash app/run.sh`, đường dẫn tương đối trong script vẫn có thể tính từ `workspace/`. Nếu cần tải tài nguyên đặt **cạnh script**, hãy xây dựng đường dẫn dựa trên vị trí script thay vì dựa mù vào CWD.

Ví dụ đặt trong một script Bash:

```bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
config_file="$script_dir/../config/settings.json"
echo "Doc cau hinh tu: $config_file"
```

Biến `BASH_SOURCE` là tính năng Bash; đoạn mã nhằm lấy thư mục của tệp script rồi tạo đường dẫn đến cấu hình. Với cách triển khai phức tạp có liên kết tượng trưng đến **chính tệp script**, vẫn cần quy tắc riêng về việc theo đường dẫn liên kết hay đích cuối cùng.

Ví dụ tương đương trong tệp `.ps1`:

```powershell
$configPath = Join-Path $PSScriptRoot '../config/settings.json'
Write-Output "Doc cau hinh tu: $configPath"
```

`$PSScriptRoot` phản ánh thư mục chứa script đang chạy; khi gõ lệnh trực tiếp ở prompt mà không ở trong script, giá trị có thể không có ý nghĩa tương tự. `Join-Path` giúp ghép các thành phần đường dẫn phù hợp với PowerShell.

### 2.4. Quoting, đường dẫn và tính tái lập

Tên thư mục có khoảng trắng là bình thường, ví dụ `Project Files`. Trong Bash, đặt đường dẫn trong dấu nháy khi truyền như một đối số để tránh tách thành nhiều từ:

```bash
cd "$HOME/Project Files"
cat "./input files/data.csv"
```

Trong PowerShell, cũng nên truyền đối số đường dẫn dưới dạng chuỗi và ưu tiên tham số `-LiteralPath` khi muốn xử lý chính xác ký tự có thể mang nghĩa wildcard:

```powershell
Set-Location -LiteralPath (Join-Path $HOME 'Project Files')
Get-Content -LiteralPath './input files/data.csv'
```

Nếu thư mục chưa tồn tại, các ví dụ sẽ báo lỗi; đó là hành vi cần được xử lý, không phải bằng chứng thiếu quyền. Khi viết automation, nên chủ động chọn thư mục khởi chạy và đường dẫn đầu vào. Không giả định rằng terminal, IDE, cron, service hay CI đều bắt đầu ở cùng một CWD.

## 3. Danh tính người dùng của tiến trình

**Người dùng đăng nhập** là thông tin về phiên đăng nhập, còn **danh tính mà tiến trình đang sử dụng** là dữ liệu hệ điều hành kiểm tra khi chương trình yêu cầu truy cập tài nguyên. Hai giá trị thường trùng nhau nhưng có thể khác trong môi trường có `sudo`, tài khoản dịch vụ, cơ chế chạy dưới tài khoản khác hoặc nâng quyền.

### 3.1. Unix/Linux: UID, EUID, GID và nhóm bổ sung

Trên Unix/Linux, tài khoản được đại diện bằng các mã số. Những khái niệm quan trọng:

| Thành phần | Vai trò |
| --- | --- |
| UID thực (real UID) | Ghi nhận danh tính gốc liên quan đến tiến trình, hữu ích khi giải thích sự thay đổi danh tính. |
| UID hiệu lực (effective UID, EUID) | Thường là danh tính được sử dụng trong nhiều quyết định kiểm tra quyền. |
| GID hiệu lực (effective GID) | Nhóm chính hiệu lực của tiến trình. |
| Nhóm bổ sung | Các nhóm khác của tiến trình, có thể cho thêm quyền truy cập. |
| Quyền bổ sung/capabilities | Một số cơ chế có thể cấp quyền đặc biệt vượt mô hình owner/group/other cơ bản. |

Đa số shell tương tác thông thường có UID thực và UID hiệu lực giống nhau. Tuy nhiên, chạy qua công cụ chuyển người dùng hoặc một chương trình có cơ chế đặc biệt có thể làm thay đổi quan hệ này. Linux còn có *filesystem UID/GID*, ACL và cơ chế bảo mật bổ sung; do đó EUID là mô hình khởi đầu hữu ích, chưa phải toàn bộ thuật toán quyết định quyền.

Các lệnh chẩn đoán:

```bash
whoami         # Tên người dùng theo danh tính hiệu lực
id             # UID, GID và nhóm
id -u          # UID hiệu lực
id -ru         # UID thực trên hệ hỗ trợ tùy chọn này
id -G          # Các ID nhóm
groups         # Danh sách nhóm ở dạng dễ đọc
```

Không nên coi `$USER`, `$LOGNAME` hoặc tên thư mục home là bằng chứng chắc chắn về quyền hiện tại. Chúng có thể là biến môi trường được kế thừa, được đặt lại hoặc không phản ánh một lần chuyển danh tính.

Một tiến trình có thể được khởi chạy với danh tính khác bằng công cụ như `sudo -u ten_nguoi_dung lenh` nếu chính sách hệ thống cho phép. Việc chạy dưới danh tính khác ảnh hưởng quyền đọc/ghi, quyền mở cổng, quyền gửi tín hiệu và nhiều tài nguyên khác. Không nên thêm `sudo` theo thói quen chỉ để làm biến mất thông báo lỗi.

### 3.2. Windows: tài khoản, security token và UAC

Trên Windows, tiến trình thường có **access token** chứa SID của người dùng, các nhóm, quyền đặc biệt (*privileges*) và thông tin liên quan. Hệ thống so sánh token với chính sách bảo vệ của tài nguyên. Hai phiên PowerShell mở dưới cùng tên tài khoản vẫn có thể mang token khác nhau khi một phiên chạy bình thường và phiên kia đã được nâng quyền bằng UAC.

Chạy trong PowerShell trên Windows:

```powershell
whoami
whoami /user
whoami /groups
whoami /priv
```

Kiểm tra token hiện tại có vai trò Administrators đang được bật hay không:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
```

Giá trị Boolean ở đây là chỉ báo hữu ích về phiên quản trị trên Windows, nhưng không bảo đảm **mọi** thao tác đều được phép: quyền NTFS, quyền chia sẻ mạng, quyền riêng của dịch vụ, trạng thái UAC và chính sách bổ sung vẫn có thể hạn chế truy cập.

### 3.3. Tiến trình con thừa hưởng danh tính như thế nào?

Thông thường, tiến trình con được tạo ra với thông tin bảo mật thích hợp từ tiến trình gọi và kế thừa CWD ban đầu, trừ khi API hoặc công cụ khởi chạy yêu cầu cấu hình khác. **Kế thừa thông thường** không đồng nghĩa **vĩnh viễn giống nhau**: các cơ chế chuyển tài khoản, token, UID hay đặc quyền có thể tạo ra môi trường thực thi khác.

```mermaid
flowchart TD
    A["Phiên shell"] --> B["CWD + môi trường"]
    A --> C["Danh tính tiến trình / token"]
    B --> D["Khởi chạy chương trình con"]
    C --> D
    D --> E["Yêu cầu mở, đọc, ghi hoặc thực thi"]
    E --> F{"Hệ điều hành kiểm tra quyền"}
    F -->|Được phép| G["Thao tác thành công"]
    F -->|Bị từ chối| H["Permission denied / Access is denied"]
```

Nếu script sửa biến môi trường hoặc thư mục làm việc ở tiến trình con, thay đổi đó không tự chảy ngược về shell cha. Tương tự, chạy một lệnh qua tài khoản dịch vụ không có nghĩa terminal người dùng hiện tại đã mang danh tính dịch vụ ấy.

## 4. Quyền hiệu lực là quyền thực sự có tại thời điểm truy cập

**Quyền hiệu lực (effective permissions)** là kết quả của việc hệ điều hành xem xét danh tính bảo mật, quyền gán cho tài nguyên và những quy tắc bổ sung tại lúc thao tác. Quyền sở hữu tệp, tên đăng nhập hoặc một dòng `ls -l` đơn lẻ chưa đủ để kết luận chắc chắn.

### 4.1. Linux/Unix: owner, group, other và rwx

Trong cách biểu diễn quyền truyền thống, mỗi tệp hoặc thư mục có ba bộ quyền:

| Bộ quyền | Áp dụng cho |
| --- | --- |
| Owner | Người dùng sở hữu tệp/thư mục. |
| Group | Nhóm sở hữu khi tiến trình phù hợp theo quy tắc kiểm tra quyền. |
| Other | Các tiến trình không thuộc hai trường hợp trên. |

Ba ký tự `rwx` lần lượt biểu thị read, write và execute. Ví dụ:

```text
-rw-r----- 1 alice dev 2048 ... settings.json
drwxr-x--- 2 alice dev 4096 ... reports/
```

- Tệp `settings.json` có mode `640`: owner đọc/ghi; group đọc; other không có quyền nào theo mode bits.
- Thư mục `reports/` có mode `750`: owner đọc/ghi/truy cập; group đọc/truy cập; other không có quyền theo mode bits.
- Dấu đầu `-` biểu thị tệp thông thường; `d` biểu thị thư mục. Dấu `+` hoặc ký hiệu mở rộng có thể cho biết còn ACL hoặc metadata bổ sung, tùy hệ thống.

Không thể áp dụng `rwx` cho thư mục như cho tệp:

| Quyền | Tệp thông thường | Thư mục |
| --- | --- | --- |
| `r` | Đọc nội dung tệp. | Liệt kê tên mục bên trong, tùy quyền bổ sung. |
| `w` | Sửa nội dung tệp. | Tạo/xóa/đổi tên mục khi kết hợp quyền truy cập thư mục và các quy tắc khác. |
| `x` | Cho phép thực thi tệp theo cơ chế hệ thống. | Đi xuyên qua thư mục và tra cứu tên bên trong. |

Ví dụ, thiếu `x` trên một thư mục cha có thể khiến truy cập một tệp con bị từ chối dù tệp có quyền đọc. Ngược lại, có quyền `w` trên một tệp chưa chắc cho phép xóa tệp ấy: thao tác xóa thường được quyết định bởi quyền trên **thư mục chứa** và những quy tắc như sticky bit.

Xem thông tin trong Bash trên hệ Unix:

```bash
pwd
id
ls -ld .
ls -ld ..
ls -l ./settings.json  # Chạy khi tệp này thực sự tồn tại
```

Trên Linux có thể dùng `namei -l /duong/dan/toi/tep` để xem từng thành phần đường dẫn, hoặc `getfacl` khi máy có hỗ trợ ACL. Những tiện ích này không đồng nhất trên mọi bản Unix/macOS.

**Chú ý:** kể cả khi bảng mode bits cho phép, ACL, mount ở chế độ chỉ đọc, SELinux/AppArmor, filesystem flags, container policy hoặc thiếu quyền trên thư mục cha vẫn có thể khiến thao tác thất bại.

### 4.2. `umask` ảnh hưởng việc tạo tệp mới

Trên Unix, `umask` là mặt nạ được áp vào quyền mà chương trình yêu cầu khi **tạo** tệp hoặc thư mục; nó không sửa quyền của những tệp đã có. Với chế độ tạo thông dụng, mặt nạ `027` dẫn đến tối đa `640` cho tệp mới (từ quyền yêu cầu `666`) và `750` cho thư mục mới (từ `777`), trước các cơ chế quyền bổ sung.

Ví dụ chỉ chạy bên trong một thư mục thực hành riêng, tránh trùng tên:

```bash
(
    umask 027
    : > example-created-file.txt
    mkdir example-created-dir
    ls -l example-created-file.txt
    ls -ld example-created-dir
)
```

Dấu ngoặc tạo ngữ cảnh subshell Bash nên việc thay đổi `umask` không ảnh hưởng shell cha. Kết quả thực tế có thể khác khi chương trình yêu cầu mode hạn chế hơn hoặc hệ thống áp dụng ACL mặc định. Không dùng `chmod -R 777` để “chữa” lỗi truy cập; thao tác này thường mở quyền quá rộng và che giấu nguyên nhân.

### 4.3. Windows: quyền NTFS, kế thừa ACL và chia sẻ mạng

Trên Windows, đối với tệp/thư mục NTFS, quyền được biểu diễn bằng **ACL** gồm những mục cấp hoặc từ chối quyền cho SID của người dùng/nhóm. Những mức quyền thường gặp là Read, Write, Modify, Read & Execute, Full Control. Quyền có thể được kế thừa từ thư mục cha, và mục **deny** có thể ảnh hưởng kết quả kiểm tra theo cách không thể suy từ việc một nhóm được cấp quyền.

Trong PowerShell ở một vị trí hệ thống tệp:

```powershell
Get-Location -PSProvider FileSystem
Get-Acl -LiteralPath . | Format-List Owner, Access
```

`Get-Acl` hiển thị các mục quyền khai báo cho đối tượng, **không tự tính chính xác quyền hiệu lực cuối cùng** của tài khoản đang chạy trong mọi tình huống. Khi truy cập đường dẫn chia sẻ qua mạng, còn cần xét **share permissions** ngoài quyền của hệ thống tệp. File bị ứng dụng khác giữ khóa, cơ chế bảo vệ khác hoặc tài nguyên không tồn tại cũng có thể tạo ra lỗi mà người dùng dễ nhầm với thiếu quyền.

## 5. CWD và quyền kết hợp với nhau ra sao?

Giả sử script dùng `./logs/output.log`:

1. Shell hoặc chương trình giải quyết `./logs/output.log` dựa trên CWD tại thời điểm thao tác.
2. Hệ điều hành kiểm tra khả năng đi qua các thư mục dẫn đến `logs`.
3. Nếu tệp chưa tồn tại, hệ điều hành kiểm tra quyền tạo mục trong thư mục đích, cùng các chính sách liên quan.
4. Nếu tệp đã tồn tại, hệ điều hành kiểm tra quyền mở/ghi vào tệp theo cờ truy cập được yêu cầu.
5. Nếu kiểm tra thất bại, chương trình nhận lỗi; shell có thể hiển thị thông báo và mã thoát tương ứng.

Vì thế, thông báo “không thể ghi `output.log`” có thể xuất phát từ **đường dẫn sai**, **không có thư mục cha**, **thiếu quyền ghi**, **thiếu quyền đi xuyên thư mục**, **môi trường chỉ đọc** hoặc **một quy tắc bảo mật khác**. Không nên kết luận ngay phải nâng quyền.

Mô hình này cũng lý giải tác động của `PATH`: `PATH` hỗ trợ chọn **chương trình sẽ thực thi**, trong khi CWD góp phần chọn **tệp dữ liệu chương trình mở**. Một lệnh chạy được vì `PATH` đúng vẫn có thể thất bại khi đọc tài nguyên tương đối vì CWD không đúng.

## 6. So sánh lệnh chẩn đoán Bash và PowerShell

| Câu hỏi cần trả lời | Bash trên Unix/Linux | PowerShell trên Windows |
| --- | --- | --- |
| Đang ở đâu? | `pwd`, `pwd -P` | `Get-Location`, `Get-Location -PSProvider FileSystem` |
| Đổi thư mục? | `cd /path` | `Set-Location -LiteralPath 'path'` |
| Danh tính hiện tại? | `id`, `whoami` | `whoami /all` |
| UID thực và hiệu lực? | `id -ru`, `id -u` | Không dùng UID Unix; kiểm tra token/SID và UAC |
| Quyền của tệp/thư mục? | `ls -l`, `ls -ld`; ACL nếu hỗ trợ | `Get-Acl` |
| Đường dẫn cạnh script? | `BASH_SOURCE` khi dùng Bash | `$PSScriptRoot` khi chạy tệp `.ps1` |
| Tài khoản của tiến trình khác? | `ps -o user,pid,comm -p PID` | `Get-CimInstance Win32_Process` và phương thức truy vấn owner, tùy quyền |

Các lệnh ở bảng này là **công cụ quan sát**, không phải phép xác nhận tuyệt đối cho mọi quyền truy cập. Lệnh kiểm tra `test -r`, `test -w` hoặc `Test-Path` có thể hỗ trợ bước đầu, nhưng phép kiểm tra trước khi dùng tệp có thể lỗi thời nếu trạng thái tài nguyên thay đổi ngay sau đó. Chương trình tự động vẫn cần xử lý lỗi của chính thao tác mở/đọc/ghi.

### Quy trình chẩn đoán `Permission denied`

Khi gặp lỗi, thực hiện có thứ tự:

1. **Xác minh đường dẫn:** in CWD, in đường dẫn đã được ghép và xác nhận tệp/thư mục tồn tại ở đúng vị trí. Với shell có provider, xác nhận đang thao tác trong FileSystem.
2. **Xác minh tiến trình:** chương trình chạy dưới người dùng/tài khoản nào, trong shell tương tác hay CI/service; có thay đổi danh tính, nhóm hoặc UAC không?
3. **Kiểm tra thư mục cha và tài nguyên:** quyền đi xuyên thư mục, quyền tạo/ghi/xóa; ACL và quyền nhóm, quyền chia sẻ nếu qua mạng.
4. **Kiểm tra chính sách bổ sung:** tệp bị khóa, ổ đĩa chỉ đọc, mount/container policy, cơ chế bảo mật hệ thống, quyền được thiết kế riêng cho dịch vụ.
5. **Sửa đúng nguồn:** điều chỉnh đường dẫn, tài khoản chạy hoặc cấp **quyền nhỏ nhất cần thiết** cho tác vụ; sau đó chạy lại thao tác thực tế và kiểm tra mã thoát.

Nếu cần ghi log nhưng không có quyền tại thư mục cài đặt, cách đúng thường là chọn thư mục log được cấp quyền rõ ràng, thay vì chạy cả script bằng tài khoản quản trị.

## 7. Thực hành dự đoán kết quả

### Bài tập A: CWD của shell cha và shell con

Chạy trong Bash trên Unix/Linux:

```bash
start_dir=$PWD
bash -c 'echo "Con ban dau: $PWD"; cd /; echo "Con sau cd: $PWD"'
echo "Cha sau khi con ket thuc: $PWD"
```

**Dự đoán:** tiến trình con ban đầu nhận CWD của cha; sau `cd /` nó in `/`. Shell cha vẫn in đúng `start_dir`. Giải thích được hiện tượng này là đã nắm quan hệ CWD và ranh giới tiến trình.

### Bài tập B: Quyền thư mục khác quyền tệp

Giả sử:

```text
drwxr-x--- alice dev shared/
-rw-r----- alice dev shared/data.txt
```

Một tiến trình chạy dưới tài khoản **khác `alice` nhưng thuộc nhóm `dev`** (và có quyền đi qua các thư mục cha) thường có thể **đọc** tệp nhưng không **ghi** tệp. Một tiến trình không phải `alice` và cũng không thuộc nhóm `dev` thì không được đi xuyên `shared/` theo mode bits trên. Tại sao việc cấp thêm quyền đọc cho nhóm `other` trên `data.txt` chưa chắc giúp những tiến trình ấy đọc được tệp? Vì chúng vẫn thiếu quyền truy cập `x` trên thư mục chứa.

### Bài tập C: Xác minh quyền trong PowerShell

Chạy trên Windows ở một thư mục mà bạn được phép quan sát:

```powershell
Get-Location -PSProvider FileSystem
whoami /user
whoami /groups
Get-Acl -LiteralPath . | Format-List Owner, Access
```

**Quan sát:** danh tính in từ `whoami` có giống tên hiển thị trên terminal không? Nhóm Administrators có ở trạng thái enabled hay chỉ có dạng bị hạn chế bởi token? Các dòng `Get-Acl` mô tả quyền khai báo của thư mục; muốn khẳng định một thao tác cụ thể có thành công, cần kiểm tra thêm điều kiện và thử thao tác đó theo cách an toàn.

### Bài tập D: Phân biệt lỗi đường dẫn và lỗi quyền

Giả sử lệnh `cat ./settings.json` thất bại khi chạy trong pipeline CI, trong khi trên máy cá nhân lại thành công. Hãy xác minh CWD và đường dẫn đã giải quyết trước; sau đó mới xét danh tính tiến trình CI và quyền đọc/đi xuyên thư mục. Nếu đặt cùng quyền nhưng đổi CWD khiến lệnh chạy được, nguyên nhân ban đầu là đường dẫn tương đối chứ không phải quyền truy cập.

## 8. Những nguyên tắc giúp script dễ kiểm tra

- **Xác định đầu vào của đường dẫn:** dùng đường dẫn tuyệt đối, đường dẫn cấu hình rõ ràng hoặc đường dẫn xây dựng từ thư mục chứa script khi thích hợp. Đặt dấu nháy cho đường dẫn có khoảng trắng và phân biệt `Path` với `LiteralPath` trong PowerShell.
- **Xác định danh tính vận hành:** tài khoản chạy bằng terminal, cron, CI, container và service có thể khác nhau. Không suy danh tính hiện tại chỉ từ biến môi trường hoặc tên hiển thị trên giao diện.
- **Phân biệt quyền khai báo và quyền hiệu lực:** mode bits, ACL, nhóm, token và chính sách hệ thống cùng ảnh hưởng kết quả; thử thao tác theo cách an toàn để xác minh.
- **Dùng quyền tối thiểu:** chỉ cấp khả năng đọc, ghi hoặc thực thi đủ cho nhiệm vụ; tránh chạy mọi bước bằng root/Administrator và tránh mở quyền cả cây thư mục.
- **Không làm mất nguyên nhân lỗi:** ghi rõ CWD, đường dẫn đích, loại thao tác và mã thoát; không ghi token hoặc thông tin nhạy cảm vào log.

Một script đáng tin cậy bắt đầu bằng việc biết **nó đang ở đâu**, **nó đang chạy với danh tính nào** và **hệ điều hành thực sự cho phép điều gì**. Bash và PowerShell có cú pháp khác nhau, nhưng cùng tuân theo nguyên tắc: vị trí xác định tài nguyên được nhắm tới, danh tính cùng chính sách quyền quyết định có thể truy cập tài nguyên ấy hay không.
