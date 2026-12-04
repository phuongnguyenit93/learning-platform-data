# Môi trường WSL và môi trường Windows

Bạn mở PowerShell trên Windows, chạy `python --version` rồi nhận Python 3.x. Sau đó mở một tab Ubuntu trong Windows Terminal, chạy `python3 --version` và nhận phiên bản khác. Khi tìm file `C:\Projects\demo\app.py` trong Ubuntu, đường dẫn lại có dạng `/mnt/c/Projects/demo/app.py`. Một script chạy được ở PowerShell có thể báo `command not found` trong Bash; một file `.sh` nhận từ Windows có thể lỗi `/bin/bash^M: bad interpreter`. Những khác biệt ấy là kết quả của **hai môi trường thực thi cùng tồn tại**, không phải một terminal “bị hỏng”.

Trong chương **Môi trường từ xa**, bài học này khảo sát ranh giới giữa **Windows** và **Windows Subsystem for Linux (WSL)**. Đây là phần của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, I/O, pipeline và mã thoát, đồng thời phân biệt Bash với PowerShell để tự động hóa an toàn, có thể kiểm tra.

**Mục tiêu học tập:**

- Phân biệt **Windows host**, **bản phân phối Linux trong WSL** và **tiến trình thực thi** trong mỗi môi trường.
- Hiểu khác biệt WSL 1/WSL 2 ở mức khái quát, không đồng nhất WSL với container hoặc Windows CMD.
- Gọi lệnh Linux từ PowerShell/CMD và gọi executable Windows từ WSL, kiểm soát shell parsing, quoting, argv và mã thoát.
- Phân biệt đường dẫn `C:\...` và `/mnt/c/...`, dùng `wslpath` và nhận biết ranh giới filesystem/permissions.
- Hiểu `PATH`, biến môi trường, `WSLENV`, CWD, Linux user, Windows account, `sudo` và UAC.
- Chẩn đoán encoding/CRLF, hiệu năng file, cổng mạng, stdin/stdout/stderr, tiến trình, terminal và CI.
- Viết automation không tự giả định hai hệ dùng cùng executable, shell, quyền hoặc cấu hình.

> **Phạm vi an toàn:** Các ví dụ quan sát dùng lệnh chỉ đọc. Lệnh thay đổi phân phối, file cấu hình, cài package, mở cổng hoặc chạy process có quyền cao chỉ được mô tả và phải thực hiện trên máy thử có quyền quản lý phù hợp, không sao chép nguyên vào hệ thống production.

## 1. WSL là gì và không phải là gì?

**Windows Subsystem for Linux (WSL)** cho phép chạy môi trường Linux và nhiều công cụ dòng lệnh Linux trên một máy Windows được hỗ trợ. Người dùng có thể mở Bash trong một bản phân phối Linux, dùng package manager của phân phối ấy, và tương tác với tài nguyên Windows thông qua cơ chế tích hợp.

Tuy nhiên:

| Khái niệm | Môi trường thực tế |
| --- | --- |
| PowerShell/CMD chạy trực tiếp | **Process Windows**, chịu quy tắc Windows |
| Bash trong Ubuntu trên WSL | **Process Linux** theo ngữ nghĩa Linux |
| `wsl.exe` | **Windows executable** để tương tác với WSL |
| `bash` trong WSL | **Linux shell**, không phải parser PowerShell |
| Docker container | Runtime/container riêng; có thể dùng WSL 2 làm backend nhưng không đồng nghĩa một distro WSL |
| Terminal UI | Ứng dụng hiển thị; không tự quyết định process bên trong là Windows hay Linux |

Windows Terminal có thể hiển thị các tab PowerShell, CMD và Ubuntu cạnh nhau. **Tên và màu tab không phải bằng chứng về OS, user hoặc quyền của process**. Hãy kiểm tra bên trong đúng phiên đang chạy.

## 2. Mô hình hệ thống: cùng máy vật lý, hai thế giới tiến trình

```mermaid
flowchart TD
    A["Windows host"] --> B["Windows Terminal / PowerShell / CMD"]
    A --> C["wsl.exe: cầu nối khởi chạy"]
    C --> D["Linux distro trong WSL"]
    D --> E["Bash / zsh / sh"]
    E --> F["Linux executable & process"]
    D --> G["Linux filesystem"]
    A --> H["Windows filesystem"]
    G <-->|"Mounts / interoperability"| H
    D <-->|"Cơ chế tích hợp"| I["Windows executables / network"]
```

Một lời gọi `wsl.exe` thường chuyển yêu cầu từ Windows sang môi trường Linux; nó **không biến PowerShell hiện tại thành Bash**. Tương tự, gọi `notepad.exe` từ Bash trong WSL (khi interop được bật) tạo **Windows process**, không biến ứng dụng ấy thành Linux executable.

Vì vậy, trước mỗi câu hỏi “lệnh này chạy ở đâu?”, cần xác định **process nào parse command**, **OS nào thực thi executable** và **filesystem/environment nào được thấy**.

## 3. WSL 1 và WSL 2 khác nhau về kiến trúc

| Đặc điểm | WSL 1 | WSL 2 |
| --- | --- | --- |
| Nền tảng Linux | Lớp tương thích/chuyển đổi system calls | Linux kernel chạy trong môi trường virtualized được tối ưu |
| Ngữ nghĩa kernel | Không giống một Linux kernel đầy đủ | Tương thích kernel Linux rộng hơn |
| Filesystem Linux | Mô hình gắn với filesystem Windows | Thường dùng filesystem Linux trên virtual disk |
| Tương tác network | Phụ thuộc mô hình WSL 1 | Có mô hình mạng riêng; cấu hình NAT/mirrored khác theo phiên bản |
| Hiệu năng I/O | Tùy workload và vị trí file | Thường thuận lợi cho nhiều thao tác file trong Linux filesystem |

**Không suy ra “WSL 2 luôn nhanh hơn mọi thứ”**. Truy cập hàng nghìn file nhỏ dưới `/mnt/c` có thể có đặc tính khác so với thao tác trong thư mục `~/project` của Linux filesystem, và hành vi còn tùy phiên bản Windows/WSL, ổ lưu trữ, antivirus và cách mount.

Một máy có thể có **nhiều distro**, mỗi distro mang phiên bản WSL 1 hoặc 2 và bộ package/user/config riêng.

## 4. Kiểm tra WSL đang có trên máy từ Windows

Trong **PowerShell hoặc CMD trên Windows**, lệnh chỉ đọc:

```powershell
wsl.exe --list --verbose
```

Kết quả thường gồm tên distro, trạng thái và version, nhưng cách hiển thị phụ thuộc phiên bản WSL. Nếu `wsl.exe` không được tìm thấy hoặc subsystem chưa bật, cần kiểm trạng thái cài đặt và chính sách của máy; **đừng tự cài/chỉnh Windows features trên máy tổ chức nếu chưa được phép**.

Một số bản WSL hỗ trợ:

```powershell
wsl.exe --status
wsl.exe --version
```

`--version` không được hỗ trợ đồng nhất trên mọi phiên bản WSL cũ; lỗi “invalid option” không có nghĩa Linux distro đã hỏng. Hãy xác nhận tool/Windows version cụ thể.

## 5. Kiểm tra mình đang ở Linux hay Windows

Trong **Bash của WSL**, chạy:

```bash
uname -s
uname -r
id
pwd
printf 'SHELL=%s\n' "${SHELL-}"
```

Lệnh `uname` báo thông tin Linux kernel/OS; `id` cho UID/GID Linux; `pwd` cho current working directory Linux. `SHELL` chỉ là biến environment nói về login shell mặc định, **không nhất thiết chính là executable đang parse lệnh hiện tại**.

Trong **PowerShell Windows**:

```powershell
$PSVersionTable.PSVersion
[Environment]::OSVersion.VersionString
[Security.Principal.WindowsIdentity]::GetCurrent().Name
(Get-Location).Path
```

Hai nhóm lệnh cho biết **hai security context và hai môi trường shell**, không có ý nghĩa “user Linux chính là cùng một security principal Windows”.

## 6. Bản phân phối WSL không đồng nghĩa một môi trường Linux duy nhất

Bạn có thể có distro Ubuntu, Debian hoặc bản phân phối khác với package, shell, home directory, locale và filesystem riêng. Một tool được cài trong distro A **không đương nhiên tồn tại** trong distro B.

Ví dụ:

```powershell
# Liệt kê distro, không thay đổi gì:
wsl.exe --list --quiet
```

Khi thao tác tự động hóa, nên **chọn distro tường minh** thay vì dựa hoàn toàn vào “default distro”. Nếu default đổi giữa hai lần chạy, cùng một `wsl.exe --exec ...` có thể khởi động tool ở môi trường khác.

Chính sách ứng dụng nên nêu rõ: distro, Linux user, tool version, working directory, biến môi trường cần thiết và cách thu exit code.

## 7. Windows account và Linux user trong WSL là hai khái niệm khác

Trong Windows, danh tính thường hiển thị `MACHINE\Alice` hay `DOMAIN\Alice`. Trong distro Linux, người dùng có UID/GID, ví dụ `uid=1000(alice)`, với `/home/alice` và cơ chế quyền POSIX riêng.

```bash
id -u
id -un
id -G
printf 'HOME=%s\n' "$HOME"
```

Mọi giá trị đều là kết quả **bên trong distro**. Linux root `uid=0` không phải tài khoản Windows Administrator; ngược lại, mở PowerShell **Run as administrator** không tự chuyển Bash trong WSL thành root.

Khi truy cập file Windows qua một mount, còn có **ACL Windows, ngữ cảnh truy cập và quy tắc ánh xạ quyền của mount**. Đừng kết luận `sudo` sửa được mọi lỗi `Access is denied` trên Windows filesystem.

## 8. Mở distro và gọi một Linux executable từ PowerShell

Từ PowerShell Windows, ví dụ:

```powershell
# Đúng khi distro mặc định đã được cài, không thay đổi file:
wsl.exe --exec uname -s
wsl.exe --exec id -u
```

`--exec` (có thể dùng dạng rút gọn ở những phiên bản hỗ trợ) yêu cầu thực thi command Linux **trực tiếp**, không nhờ shell mặc định phân tích một command string. Điều này đặc biệt quan trọng với pipe, wildcard, biến `$HOME` và redirection.

Nếu muốn chọn distro theo tên đã xem từ `wsl.exe --list --verbose`:

```powershell
# Thay <DistroName> bằng tên distro thực sự đã cài.
# wsl.exe --distribution <DistroName> --exec uname -s
```

Tên distro chỉ là selector; không phải một tài khoản Linux. Tên user Linux có thể được chọn riêng bằng `--user` khi được hỗ trợ và có quyền hợp lệ.

**Không tự khởi chạy distro chưa có:** lệnh cài WSL, import/export distro, xóa hoặc unregister distro có thể thay đổi dữ liệu; không thuộc bài thực hành chỉ đọc này.

## 9. Shell nào xử lý pipeline và wildcard?

Trong PowerShell:

```powershell
wsl.exe --exec printf 'hello\n'
```

PowerShell parse dòng lệnh trước khi gọi `wsl.exe`, rồi WSL khởi chạy `printf` Linux với argv được chuyển tiếp theo cơ chế của launcher. **Bash chưa chắc được gọi**.

Muốn shell Linux mở rộng biến và pipeline, phải **yêu cầu rõ Bash**:

```powershell
# Chuỗi trong dấu nháy đơn được PowerShell giữ không mở rộng biến.
wsl.exe --exec bash -lc 'printf "%s\n" "$HOME"'
```

Trong trường hợp này:

1. PowerShell xử lý quoting của lệnh Windows.
2. `wsl.exe` tạo Linux process `bash`.
3. Bash nhận argument sau `-c` là một **script string** và thực hiện expansion `$HOME` theo Linux environment.

**Hai lớp parser** có thể làm quoting phức tạp. Chỉ dùng script string khi nội dung được tin cậy; đừng nối raw input người dùng vào `bash -lc "...` để tránh shell injection.

## 10. `--exec` không tự xử lý toán tử Bash

Ví dụ không có shell Linux để parse:

```powershell
# Không có nghĩa ls + grep chạy trong một pipeline Linux:
# wsl.exe --exec ls -la '|' grep '.txt'
```

Khi `--exec` chạy trực tiếp, ký hiệu `|` nếu được truyền như một đối số thì chỉ là **dữ liệu** cho chương trình (trừ khi một lớp shell trước đã xử lý pipeline). Muốn pipeline Linux, gọi Bash tường minh:

```powershell
wsl.exe --exec bash -lc 'printf "%s\n" alpha beta | grep beta'
```

Ngược lại, nếu viết pipeline trong PowerShell:

```powershell
wsl.exe --exec printf 'alpha\nbeta\n' | Select-String beta
```

toán tử `|` là pipeline của **PowerShell**, đưa output từ Windows native process `wsl.exe` sang `Select-String` trên Windows. Cú pháp có thể trông giống nhưng **phía sở hữu pipeline khác nhau**.

## 11. Cách gọi Windows executable từ Bash trong WSL

Khi Windows interoperability được bật và chương trình phù hợp, từ WSL:

```bash
# Chỉ đọc phiên bản Windows CMD nếu cmd.exe có thể tìm thấy:
cmd.exe /C ver
```

`cmd.exe` là **Windows executable**; việc gọi từ Bash không khiến CMD hiểu các ký hiệu Bash như `$HOME`, `~` hay đường dẫn `/home/user`. Bash chuẩn bị argv của nó; Windows executable sau đó diễn giải các argument theo quy tắc riêng.

Có thể gọi:

```bash
# Chỉ đọc, phụ thuộc ứng dụng và cấu hình interoperability:
where.exe cmd.exe
```

Nếu `cmd.exe` hoặc `where.exe` không tìm thấy, kiểm `PATH` Linux và cấu hình interop trước khi kết luận Windows không có command. Hãy phân biệt **có executable Windows** với **Linux PATH đã liệt kê thư mục của nó**.

## 12. Gọi ứng dụng Windows không tự tạo Linux process

Một chuỗi xử lý ví dụ:

```text
Bash trong WSL
   |
   +-- cmd.exe /C ver
           |
           +-- Windows command processor
                 |
                 +-- Windows console output
```

Khi chạy Windows CLI từ WSL, ứng dụng vẫn dùng:

- Quy tắc **Windows access token, ACL, UAC** cho Windows resources.
- Quy tắc **Windows process arguments/command interpretation** của executable ấy.
- **Windows environment** đã được chuyển tiếp qua cơ chế interop và phần cấu hình liên quan.
- Các đường dẫn Windows, trừ khi tool có cơ chế hỗ trợ path Linux.

Đừng giả định `sudo cmd.exe ...` là cách có được UAC elevation; `sudo` điều chỉnh Linux user/token, **không cấp Windows administrator token** cho executable Win32.

## 13. Đường dẫn Windows và Linux không có cùng cách viết

| Ý nghĩa | Trong Windows | Trong distro WSL với mount mặc định |
| --- | --- | --- |
| Thư mục C drive | `C:\` | `/mnt/c/` |
| File mã nguồn | `C:\Projects\demo\app.py` | `/mnt/c/Projects/demo/app.py` |
| Thư mục home | `C:\Users\Alice` (Windows profile) | `/home/alice` (Linux home, ví dụ) |
| Dấu phân cách | Backslash `\` là phổ biến | Slash `/` |
| Root | Các volume/drive theo Windows | `/` của Linux filesystem |

`/mnt/c` là cấu hình **mặc định thông dụng**; DrvFs automount có thể bị tắt hoặc thay đổi root mount. `C:\Projects\...` thường **không phải đường dẫn Linux hợp lệ** để đưa thẳng cho `cat` hoặc `gcc`.

Ví dụ Linux:

```bash
# Chỉ kiểm tra mục đã tồn tại; lệnh không sửa file:
ls -ld /mnt/c
```

Trên một máy không mount drive tại vị trí này, lỗi `No such file or directory` có thể là **khác cấu hình mount**, không chứng minh đĩa C: đã mất.

## 14. `wslpath` để chuyển đường dẫn giữa hai dạng

Trong distro WSL có tiện ích `wslpath`, ví dụ:

```bash
# Chuyển Windows path sang Linux path:
wslpath -u 'C:\Windows'

# Chuyển Linux mount path sang Windows path:
wslpath -w /mnt/c/Windows
```

Khi file chứa dấu cách:

```bash
win_path='C:\Program Files'
linux_path=$(wslpath -u "$win_path")
printf '%s\n' "$linux_path"
```

**Luôn quote kết quả path** khi dùng với lệnh Linux. Không chuyển bằng cách đơn giản thay `C:` thành `/mnt/c` cho mọi trường hợp: ổ khác, UNC, case, mount root tùy chỉnh và path trong distro Linux có quy tắc riêng.

`wslpath` phụ thuộc môi trường WSL; không phải tiện ích chuẩn có ở mọi Linux server/container.

## 15. Nên lưu file ở Windows filesystem hay Linux filesystem?

Với WSL 2, những thao tác build/test Linux dùng nhiều file nhỏ thường có kết quả tốt hơn khi source nằm trên **Linux filesystem**, ví dụ `~/projects/my-app`, thay vì trực tiếp dưới `/mnt/c/Projects/my-app`. Ngược lại, nếu chủ yếu sử dụng tool Windows, một thư mục Windows filesystem có thể thuận tiện hơn.

| Workflow chính | Vị trí thường nên cân nhắc | Lý do |
| --- | --- | --- |
| Linux toolchain, npm/pip/cmake/test trong WSL | Dưới Linux home | Giảm hoạt động qua ranh giới filesystem trong nhiều trường hợp |
| Windows IDE/compiler dùng Win32 filesystem APIs | Windows folder | Phù hợp đường dẫn và watcher Windows |
| Chia sẻ một số input/artifact | Có thể qua mount, UNC hoặc copy rõ ràng | Cần đánh giá độ trễ, encoding và permission |
| Secret/config nhạy cảm | Vị trí có permission đúng và vòng đời rõ | Không chọn chỉ vì đường dẫn “dễ thấy” |

Không kết luận `/mnt/c` luôn chậm hoặc Linux filesystem luôn thích hợp mọi use case. Hãy **benchmark workload thực**, xem tool nào đọc/ghi, nơi antivirus/indexer hoạt động, và dung lượng I/O giữa hai bên.

## 16. Truy cập Linux files từ ứng dụng Windows

Một số phiên bản WSL hỗ trợ đường dẫn UNC dạng:

```text
\\wsl$\DistroName\home\user\project
```

hoặc namespace được công cụ Windows/WSL cung cấp phù hợp, chẳng hạn `\\wsl.localhost\...` trong môi trường hỗ trợ.

Điều quan trọng:

- **Không tự đoán tên distro**; kiểm danh sách distro thật.
- Cơ chế truy cập filesystem phải đi qua **giao diện được WSL/Windows hỗ trợ**.
- **Không trực tiếp chỉnh sửa Linux filesystem bên trong đĩa ảo qua đường dẫn vật lý của VHDX** bằng một công cụ không hỗ trợ; có nguy cơ hỏng dữ liệu và metadata.
- Việc một editor Windows mở file Linux được không đồng nghĩa Linux permission, watch event, symlink và xattrs đều hoạt động như file NTFS bình thường.

Nhiều IDE có chế độ **remote WSL** để chạy language server/build tools phía Linux thay vì chỉ mở file bằng thao tác Windows. Khi chọn mode, xác định process nào thực thi toolchain và chỗ chứa code.

## 17. Quyền Linux và quyền Windows cùng tồn tại nhưng không đồng nhất

Trong Linux filesystem:

```bash
id
umask
ls -ld "$HOME"
```

Linux thường dùng UID/GID và mode bits `rwx`, cùng ACL/xattrs khi hỗ trợ. Windows filesystem dùng Windows security descriptor/ACL và access token của Windows account.

Khi WSL truy cập tệp Windows qua DrvFs, cách thể hiện mode/owner trong Linux **phụ thuộc mount options và metadata**. Nếu không bật metadata, `chmod` có thể không có ý nghĩa như chmod trên ext4; nếu có metadata, cũng **không bỏ qua Windows ACL** kiểm soát quyền thật.

Không dùng `sudo chmod -R 777 /mnt/c/...` để giải quyết lỗi chung. Điều đó có thể làm giảm an toàn, không cấp thêm quyền Windows cần thiết và dễ tác động sai đường dẫn.

## 18. Phân biệt `sudo` với `Run as administrator`

| Hành động | Phạm vi chính | Điều không được suy ra |
| --- | --- | --- |
| `sudo command` trong WSL | Yêu cầu thực thi bằng user Linux khác, thường là root | Không tự elevated Windows token |
| Windows **Run as administrator** | Khởi chạy Win32 process qua UAC với token phù hợp | Không tự làm Linux shell thành root |
| `wsl.exe --user root` | Chọn Linux user khi khởi chạy distro theo quyền/chính sách hỗ trợ | Không đồng nghĩa có toàn quyền Windows |
| `chmod` trên Linux filesystem | Chỉnh permission POSIX trên đối tượng được phép | Không thay thế Windows security descriptor |

Một script có thể có quyền ghi trong `/home/user` nhưng không thể ghi vào Windows `C:\Program Files`. Khi gặp lỗi, cần hỏi **filesystem/OS nào quyết định truy cập**, Windows token nào và UID Linux nào tham gia.

**Không chạy công cụ không tin cậy bằng `sudo` chỉ vì file thuộc một repo tải về.** Quyền cao ở cả hai môi trường đều làm tăng rủi ro tác dụng phụ.

## 19. Case sensitivity và tên file trong hai hệ

Trên Linux, `README.md` và `readme.md` thường là **hai tên file khác nhau**. Trên nhiều thư mục Windows NTFS, cơ chế tìm tên thường **không phân biệt hoa/thường**, mặc dù một số directory có thể được cấu hình khác và WSL hỗ trợ những khả năng tương ứng.

Ví dụ:

```text
import "./Config.json"
file on disk: config.json
```

Một build có thể chạy trên Windows nhưng lỗi ở WSL/Linux vì tên viết hoa không khớp. Tương tự, Windows có quy tắc reserved names, ký tự và path parsing khác Linux; một tên hợp lệ trong Linux filesystem không phải luôn là tên file hợp lệ trong thư mục Windows được mount.

Để portable:

- Dùng **đúng chữ hoa/chữ thường** trong import và path.
- Tránh các tên có ngữ nghĩa đặc biệt đối với Windows.
- Không xây tool đoán tên file bằng cách lowercase trên mọi OS.
- Kiểm source tree trên đúng filesystem/nền tảng CI đích.

## 20. Symlink và executable bit cần được kiểm tra đúng nơi

Trong Linux:

```bash
ls -l ./script.sh
file ./script.sh
```

Đây là lệnh **chỉ đọc**, yêu cầu file có thật. Trên Linux filesystem, executable bit có thể quyết định việc chạy `./script.sh`, còn symlink giải quyết đích theo Linux filesystem semantics.

Một file `.sh` tạo trên NTFS rồi xem từ WSL có thể có mode bits và metadata được ánh xạ theo DrvFs, khác hành vi trên ext4. Nếu cần chạy script, phải kiểm **shebang**, interpreter có tồn tại, newline và quyền thực tế.

**Không chỉ nhìn extension**: trên Linux, `script.sh` không trở thành executable đơn thuần nhờ tên `.sh`. Trong Windows, `script.ps1`, `script.cmd` và `.exe` lại có cơ chế invocation khác, chịu execution policy/file association và command processor tương ứng.

## 21. Mỗi môi trường có `PATH` và lookup riêng

Trong PowerShell Windows:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType
```

Trong Bash WSL:

```bash
type -a python3
command -v python3
printf 'PATH entries=%s\n' "${PATH-}" | cut -c 1-120
```

Phần `cut` chỉ cắt **để trình diễn**, không làm sạch secrets; không dump PATH thực vào log công khai nếu có thông tin nhạy cảm. Bash có thể tìm Linux `/usr/bin/python3`, trong khi PowerShell tìm `python.exe` ở thư mục Windows.

Một số cấu hình WSL **tự bổ sung Windows PATH** vào Linux `PATH` cho interoperability; danh sách có thể chứa Windows drive paths đã chuyển đổi, song thứ tự, policy và hiệu lực phụ thuộc distro/config.

**Đừng mặc định thêm một Windows executable vào PATH Linux là nó chạy như Linux executable.** Tool Win32 vẫn có hệ điều hành, quoting, environment và file path semantics riêng.

## 22. `PATH` và tên chương trình trùng nhau có thể làm chạy sai tool

Giả sử trong WSL có Linux `git` và Windows `git.exe`. Tên trần:

```bash
git --version
```

thường tìm executable theo `PATH`/quy tắc shell, còn:

```bash
git.exe --version
```

có thể gọi executable Windows khi interop và lookup cho phép. Chúng **không nhất thiết dùng cùng config, credential store, line endings hoặc file-path rules**.

Để debug:

```bash
type -a git
type -a git.exe
```

Nếu lệnh không có, `type` có thể báo không tìm thấy — đây là kết quả bình thường. Với automation quan trọng, chọn **executable rõ ràng, version được xác minh và file storage phù hợp** thay vì phụ thuộc ngẫu nhiên vào thứ tự PATH.

## 23. Environment variables không tự đồng bộ hai chiều

Trong PowerShell Windows:

```powershell
$env:DEMO_MODE = 'windows'
```

Trong Bash WSL:

```bash
export DEMO_MODE=linux
```

Đây là **hai process environments**. Một biến đặt trong PowerShell không tự được chuyển thành Linux environment trong mọi cách gọi; ngược lại, Bash export không tự sửa environment của PowerShell Windows đang tồn tại.

**Bản sao environment khi spawn** là một quy tắc nền tảng: process được tạo với môi trường cụ thể, sau đó sửa biến ở process A không tự cập nhật biến trong process B đã chạy.

WSL có cơ chế chia sẻ một số biến và chuyển đổi đường dẫn bằng **`WSLENV`**. Cần dùng cơ chế có tài liệu của phiên bản WSL, không dựa vào việc vô tình thấy một biến xuất hiện trong cả hai bên.

## 24. `WSLENV` là danh sách biến cho phép chuyển qua ranh giới

`WSLENV` là biến có cú pháp riêng, chứa **danh sách tên environment variables** kèm tùy chọn chuyển đổi khi process đi từ Windows sang WSL hoặc ngược lại.

Trong PowerShell Windows, một ví dụ chỉ dùng giá trị giả:

```powershell
$env:DEMO_MODE = 'test'
$env:WSLENV = 'DEMO_MODE'

# Trong WSL, gọi command Linux trực tiếp:
wsl.exe --exec printenv DEMO_MODE
```

Nếu WSL version và cấu hình hỗ trợ, child Linux sẽ có `DEMO_MODE=test`. `WSLENV` **không có nghĩa** mọi biến từ Windows đi qua WSL bất kể tên; cần khai báo những biến thực sự muốn chia sẻ.

Đoạn trên chỉ sửa **environment của phiên PowerShell hiện tại**; nó không ghi User/Machine environment bền vững. Trong một interactive shell, nếu trước đó đã có `WSLENV`, hãy **lưu trạng thái cũ và phục hồi** hoặc dùng phiên thử riêng. Đừng ghi đè danh sách WSLENV doanh nghiệp đang dùng mà không hiểu các mục đã có.

## 25. Các flag `/p`, `/l`, `/u` và `/w` trong `WSLENV`

Các flag thường dùng:

| Flag | Ý nghĩa |
| --- | --- |
| `/p` | Diễn giải value như **path** cần chuyển giữa dạng Windows và WSL |
| `/l` | Value là **danh sách path**, cần chuyển thành phần/delimiter theo cơ chế hỗ trợ |
| `/u` | Chỉ chuyển biến khi đi **từ Windows sang WSL** |
| `/w` | Chỉ chuyển biến khi đi **từ WSL sang Windows** |

Cú pháp tên và flags được nối bằng `/`, các entry phân cách bằng dấu `:`:

```text
WSLENV=DEMO_MODE:PROJECT_DIR/p:LIB_DIRS/lp
```

Ở ví dụ này, `DEMO_MODE` là chuỗi đơn giản; `PROJECT_DIR` là một đường dẫn; `LIB_DIRS` là danh sách đường dẫn cần chuyển. **Không dùng `/p` cho mọi chuỗi có dấu `:`**, ví dụ URL hoặc token, vì WSL có thể diễn giải chúng sai thành path.

`WSLENV` là cấu hình **cho các process được tạo về sau**, không cập nhật một process đã chạy. Khi dùng flag, phải kiểm đúng chiều dữ liệu, format đầu vào, separator và phiên bản WSL.

## 26. Demo `WSLENV` chuyển path từ Windows sang WSL

Từ PowerShell Windows trong phiên thử:

```powershell
$oldWslEnv = [Environment]::GetEnvironmentVariable(
    'WSLENV', [EnvironmentVariableTarget]::Process
)
$oldDemoDir = [Environment]::GetEnvironmentVariable(
    'DEMO_DIR', [EnvironmentVariableTarget]::Process
)
try {
    $env:DEMO_DIR = 'C:\Windows'
    $env:WSLENV = 'DEMO_DIR/p'
    wsl.exe --exec printenv DEMO_DIR
}
finally {
    [Environment]::SetEnvironmentVariable(
        'WSLENV', $oldWslEnv, [EnvironmentVariableTarget]::Process
    )
    [Environment]::SetEnvironmentVariable(
        'DEMO_DIR', $oldDemoDir, [EnvironmentVariableTarget]::Process
    )
}
```

Trên WSL có DrvFs mount mặc định, kết quả có thể giống `/mnt/c/Windows`. Cấu hình automount khác có thể cho đường dẫn khác; điều cần kiểm là **đường dẫn thực sau chuyển đổi**, không chép cứng kết quả mẫu.

Mẫu dùng `try/finally` để **khôi phục cả hai biến ở phạm vi process** sau phép thử; giá trị `null` trước đó tương ứng với biến không tồn tại và được khôi phục theo API. Dù vậy, các process con đã được tạo có environment snapshot riêng và không tự thay đổi khi PowerShell phục hồi biến. Không dùng biến bí mật để kiểm cơ chế chuyển path.

## 27. Không phải mọi giá trị environment nên đi qua WSL

Ví dụ những biến **cần cân nhắc kỹ** trước khi chia sẻ:

- `PATH` hoặc đường dẫn tìm executable: dễ đổi thứ tự lookup, tăng nguy cơ chạy nhầm tool.
- Secret credentials: một process bên Linux có thể kế thừa và in ra logs/dumps.
- Runtime preload/module paths: có thể làm load code khác dự kiến.
- Proxy/CA settings: thay endpoint và trust store.
- Home/config directories: một path Windows đưa thẳng cho Linux tool có thể không hợp lệ.

Đối với biến chuỗi như `APP_MODE=test`, truyền qua WSLENV khi cần có thể hợp lý. Với dữ liệu chứa secret, chỉ truyền **tới process thực sự cần**, áp quyền OS và không dump environment.

Không dùng `printenv` không đối số hoặc `env` toàn bộ để debug trên CI có secrets. Kiểm **một key thử** như `printenv DEMO_MODE`, hoặc chỉ kiểm sự tồn tại mà không in giá trị.

## 28. Windows và Linux phân biệt hoa/thường của tên biến khác nhau

Trên Unix/Linux, `CONFIG_PATH` và `config_path` có thể là **hai tên biến khác nhau**:

```bash
CONFIG_PATH=/tmp/a
config_path=/tmp/b
printf '%s | %s\n' "$CONFIG_PATH" "$config_path"
```

Trong Windows, tên environment của process thường được xử lý **không phân biệt hoa/thường**. Nếu ứng dụng muốn portable, tránh định nghĩa hai keys chỉ khác chữ hoa/chữ thường.

Quy ước thực hành: dùng tên cấu hình `UPPER_SNAKE_CASE`, mô tả source và precedence, phân biệt **unset** với chuỗi rỗng, parse kiểu dữ liệu sau khi nhận.

`WSLENV` không biến tên biến hai hệ thành một namespace thống nhất vĩnh viễn; nó chỉ tác động khi môi trường được tạo/chuyển trong những lời gọi phù hợp.

## 29. File cấu hình và profile khởi động của hai shell khác nhau

| Ngữ cảnh | Nơi cấu hình thường liên quan |
| --- | --- |
| Bash login/interactive trong WSL | `/etc/profile`, file profile của user, `~/.bashrc` tùy chế độ |
| PowerShell Windows | PowerShell profile cho host/user tương ứng |
| CMD Windows | Environment của process, AutoRun/launcher nếu có |
| WSL instance / mount behavior | `/etc/wsl.conf` bên trong distro, khi phiên bản hỗ trợ |
| WSL 2 VM-level settings | `.wslconfig` ở Windows user profile, tùy phiên bản |

**Không phải file nào cũng được đọc ở mọi lần mở terminal.** Bash login shell, interactive non-login shell và `bash -c` non-interactive có luồng startup khác nhau; PowerShell `-NoProfile` cũng bỏ qua profile theo thiết kế.

Khi script phụ thuộc một biến `PATH` được gán trong `~/.bashrc`, chạy nó qua `wsl.exe --exec tool` có thể không nhận như khi mở một tab Bash tương tác. Hãy cấu hình **environment chính thức cho job**, hoặc gọi đúng shell và mode một cách có chủ đích.

Thay đổi `wsl.conf` hoặc `.wslconfig` có thể cần restart môi trường/instance và ảnh hưởng các distro/job. Bài này chỉ **giải thích vai trò**, không yêu cầu chỉnh các file hệ thống.

## 30. CWD của Windows và Linux không phải cùng một biến

PowerShell:

```powershell
(Get-Location).Path
```

Bash WSL:

```bash
pwd -P
```

CWD là thuộc tính của **process và filesystem namespace**. Khi PowerShell khởi chạy `wsl.exe`, WSL có thể chọn working directory dựa trên vị trí caller, cấu hình và khả năng ánh xạ, nhưng **không nên dựa vào một giả định ngầm**.

Trong phiên bản WSL hỗ trợ, có thể chọn CWD rõ:

```powershell
# Dùng path Linux có sẵn trong distro:
wsl.exe --cd /tmp --exec pwd
```

Không sử dụng `cd C:\Projects` trong Bash như thể đó là đường dẫn Linux. Nếu code cần CWD của project, truyền **đường dẫn đã chuyển đổi bằng `wslpath`** hoặc chọn CWD từ một tham số cấu hình đáng tin.

## 31. Chạy Linux script từ Windows cần đúng interpreter

Ví dụ **không thực thi file không tồn tại**:

```powershell
# Chỉ minh họa nếu /home/user/project/health.sh đã tồn tại:
# wsl.exe --exec bash /home/user/project/health.sh
```

Cách này yêu cầu `bash` Linux đọc file `.sh`, không yêu cầu PowerShell hiểu Bash syntax. Ngược lại:

```powershell
# Không đúng mục đích:
# & 'C:\somewhere\health.sh'
```

không tự biến Windows PowerShell thành interpreter Bash. Muốn chạy `.ps1` phải chọn PowerShell runtime; muốn chạy `.cmd` phải theo cơ chế CMD; muốn chạy Linux executable phải gọi thông qua distro/WSL tương ứng.

Nếu file `.sh` có executable bit phù hợp và shebang hợp lệ, có thể gọi trực tiếp từ Linux, nhưng **cách gọi `bash script.sh` và `./script.sh` không hoàn toàn giống nhau**: cách thứ hai phụ thuộc shebang và execute permission.

## 32. Khác biệt newline: lỗi `^M` khi chạy shell script

File `.sh` được soạn trong Windows có thể dùng newline CRLF (`0D 0A`), nhưng dòng shebang Linux kỳ vọng `#!` kèm path interpreter kết thúc đúng quy tắc.

Ví dụ:

```text
#!/usr/bin/env bash<CR><LF>
echo hello<CR><LF>
```

Khi thực thi `./script.sh`, kernel hoặc interpreter có thể đọc thêm ký tự CR vào tên interpreter/argument, gây lỗi như `/usr/bin/env: 'bash\r': No such file or directory` hoặc thông báo chứa `^M`.

Kiểm bytes (trong WSL, chỉ đọc):

```bash
file ./script.sh
od -An -tx1 -N 64 ./script.sh
```

Với script Linux, nên lưu **UTF-8 không BOM và LF**, quy định trong editor/repository. Không thay đổi newline bằng lệnh thay chuỗi tùy tiện trên file chứa dữ liệu binary hoặc secret multiline.

## 33. Encoding và locale ở hai phía có thể khác

PowerShell Windows 5.1, PowerShell 7+ và Bash/Unix tools có thể có **encoding mặc định** khác nhau, nhất là khi redirect stdout vào file. Bản thân **terminal hiển thị đúng** không đảm bảo byte output ở file đúng UTF-8.

Trong Bash:

```bash
locale
printf 'Cà phê\n'
```

`locale` báo thiết lập văn hóa/ngôn ngữ trong distro; trong PowerShell, `Get-Culture` và `[Console]::OutputEncoding` cho những khía cạnh Windows/PowerShell. Hai môi trường **không bắt buộc dùng cùng locale, timezone hoặc code page**.

Khi công cụ A phát dữ liệu cho B qua WSL boundary, hãy quy định **encoding, newline, schema và exit status**, không parse output dạng bảng dành cho người xem.

Đối với JSONL/CSV có tiếng Việt, yêu cầu serializer và parser thực sự **dùng cùng codec** và escape đúng; không dựa vào `chcp 65001` như lời giải cho mọi native executable.

## 34. Windows và Linux có khác biệt khi xử lý command arguments

Một câu lệnh trong Bash:

```bash
printf '<%s>\n' "a b" 'c$d'
```

chứa hai arguments: chuỗi `a b` và chuỗi `c$d`. Quoting được **Bash** xử lý trước khi `printf` nhận argv.

Trong PowerShell:

```powershell
@('a b', 'c$d') | ForEach-Object { '<{0}>' -f $_ }
```

đây là một pipeline **PowerShell object**; không có nghĩa nó truyền nguyên cấu trúc array sang Bash qua WSL boundary.

Với các công cụ cần args có dấu cách, dấu dollar hoặc quote, phải kiểm **hai lớp**:

1. Shell Windows hoặc ứng dụng launcher tạo lời gọi `wsl.exe` với những arguments nào?
2. Linux executable hoặc Bash `-c` có thực sự nhận đúng arguments dự kiến không?

Tránh dùng `Invoke-Expression`/`eval` để ghép user input thành lệnh. Nếu cần thực hiện một shell script phức tạp, tạo **file script đáng tin** trong đúng môi trường hoặc dùng argument vector truyền trực tiếp khi có thể.

## 35. Cách đo argv thực sự nhận được ở phía Linux

Ví dụ với Python trong WSL (nếu `python3` đã cài):

```powershell
wsl.exe --exec python3 -c 'import sys; print(repr(sys.argv[1:]))' 'a b' 'c$d'
```

Quan sát output từ `repr` giúp biết chương trình Linux thấy những đối số nào. Dùng dữ liệu giả, **không dùng token thật**: cả argv và output có thể bị terminal/CI ghi lại.

Nếu output khác dự kiến, kiểm quoting của shell Windows trước, sau đó mới đến Bash (nếu có) và parser riêng của chương trình.

Ví dụ này **không dùng `bash -c`**, do đó không có một lớp Bash cần thiết để mở rộng `$HOME` trong command. Đây thường là cách đơn giản và an toàn hơn khi chỉ cần gọi một executable cụ thể.

## 36. stdout, stderr và exit code qua ranh giới WSL

Trong Windows PowerShell:

```powershell
wsl.exe --exec python3 -c 'import sys; print("data"); print("warning", file=sys.stderr); sys.exit(7)'
$rc = $LASTEXITCODE
Write-Output ("Linux command exit code: {0}" -f $rc)
```

Nếu Python 3 có trong distro, child phát `data` ở stdout, `warning` ở stderr và thoát mã `7`. `wsl.exe` thường chuyển tiếp trạng thái hoàn tất của command, nhưng **cần kiểm hành vi của chính phiên bản WSL/launcher** và các lỗi nội bộ của `wsl.exe`.

Trong PowerShell, `$LASTEXITCODE` thường dùng để đọc exit code của **native command vừa chạy**; phải lưu **ngay sau lời gọi**, không xen một native command khác làm thay đổi giá trị.

`$?` của PowerShell **không thay thế nguyên vẹn** mọi giá trị exit code native. Khi cần trạng thái nghiệp vụ, lưu chính xác mã số/exception và phân biệt **WSL launcher failed**, **Linux program exited nonzero**, **timeout** và **cancellation**.

Nếu stdout là JSONL, không nhập stderr vào stdout một cách vô điều kiện: log của Linux process sẽ trở thành input sai cho Windows consumer.

## 37. WSL 2 networking không luôn giống Windows loopback

WSL 2 chạy Linux kernel trong môi trường ảo hóa tối ưu; network interface, IP address, NAT và cách chuyển tiếp localhost phụ thuộc **Windows version, WSL version và networking mode**.

Mô hình khái quát:

```mermaid
flowchart LR
    W["Windows application"] <-->|"localhost forwarding / networking mode"| S["WSL 2 Linux service"]
    W --> N["Windows network stack"]
    S --> V["WSL virtual network"]
    V --> N
    N --> E["LAN / Internet"]
```

Trong nhiều cấu hình WSL 2 truyền thống với NAT, Windows có cơ chế giúp truy cập dịch vụ Linux qua `localhost` khi điều kiện phù hợp, còn **Linux truy cập host Windows theo địa chỉ riêng** có thể cần cách khác. Một số phiên bản WSL hỗ trợ **mirrored networking** với hành vi localhost khác.

**Không hứa hai chiều `localhost` luôn hoạt động như một process duy nhất trên cùng network namespace.** Kiểm đúng WSL/network mode, địa chỉ listen của server, firewall, VPN và port conflict.

## 38. Địa chỉ IP trong WSL có thể thay đổi giữa các lần khởi động

Trong WSL:

```bash
# Chỉ đọc, tool có thể khác theo distro:
hostname -I
ip addr show
```

Nếu `ip` chưa được cài, không nên ngay lập tức thêm package trên máy tổ chức; dùng công cụ mạng sẵn có hoặc xin môi trường thử.

Trong PowerShell Windows:

```powershell
# Chỉ đọc thông tin các địa chỉ local:
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, IPAddress
```

Một địa chỉ trong Linux VM **không phải endpoint bền vững** để hardcode vào tài liệu hoặc application config. Sau restart/update/mode change, địa chỉ có thể khác.

Khi cần phục vụ ứng dụng từ hai môi trường, dùng cơ chế host name/port forwarding đã được hỗ trợ, truyền config đúng và **kiểm lại network access sau khi WSL restart**.

## 39. `127.0.0.1`, `0.0.0.0` và firewall có ý nghĩa khác

Với một server Linux trong WSL:

```text
listen 127.0.0.1:8080 -> chỉ loopback trong context phù hợp
listen 0.0.0.0:8080 -> mọi IPv4 interfaces mà process có thể bind
```

Đây là khác biệt **socket binding**, không phải lệnh mở cổng. Nếu server được bind `0.0.0.0` rồi WSL/Windows forwarding làm nó có thể truy cập từ mạng rộng hơn, rủi ro tăng lên.

Đối với môi trường phát triển, mặc định **chỉ expose mức cần thiết**, có authentication khi phù hợp và hiểu firewall của Windows/WSL. Không đổi server sang `0.0.0.0` chỉ vì gặp lỗi localhost mà chưa đánh giá ai có thể truy cập.

Với VPN, enterprise firewall hoặc DNS policy, một service chạy ở WSL có thể bị ảnh hưởng khác process Windows; đây là vấn đề network architecture, **không phải bằng chứng shell quoting sai**.

## 40. Kiểm tra một port mà không suy đoán network topology

Ví dụ **chỉ đọc** khi bạn có một service thử **được phép** ở cổng 8080:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8080
```

Trong WSL (nếu `curl` đã có):

```bash
curl --max-time 3 -I http://127.0.0.1:8080/
```

Kết quả có thể khác nhau: **hai process đang ở hai network contexts**. Nếu request thất bại, chẩn đoán theo thứ tự:

1. Service thật sự đang chạy và **listen** ở địa chỉ/port nào?
2. Có đang ở WSL 1, WSL 2 NAT hay mirrored mode không?
3. Windows firewall, Linux firewall, proxy hoặc VPN có ảnh hưởng không?
4. Có port conflict hoặc ứng dụng chỉ bind loopback không?
5. Tên host/DNS có được giải giống nhau không?

Đừng tắt firewall, đổi toàn bộ route hoặc mở cổng public chỉ để “thử lại”. Một kết nối port thành công cũng **không chứng nhận** HTTP API có authentication/authorization đúng.

## 41. Process Windows và Linux có không gian PID riêng

Trong WSL:

```bash
ps -o pid,ppid,comm -p 1
ps -o pid,ppid,comm -p "$$"
```

Trong PowerShell Windows:

```powershell
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
```

Các PID ở hai phía là **số thuộc process namespaces và cơ chế quản lý tương ứng**. PID Linux `1234` không có nghĩa là cùng đối tượng với process Windows PID `1234`.

Khi cần dừng child, dùng **handle/PID thuộc đúng OS process** và quyền sở hữu của job. Đừng chạy `taskkill /PID 1234` trên Windows chỉ vì thấy Linux `ps` in `1234`; cũng đừng chạy `kill 1234` trong WSL để dừng PID Windows.

Một process được gọi qua `wsl.exe` có thể tạo descendants. Hủy wrapper Windows không bảo đảm mọi Linux descendant được dừng theo policy bạn mong muốn; cần dùng Linux process group, supervisor hoặc cơ chế WSL/Windows job orchestration phù hợp.

## 42. WSL instance lifecycle và các thao tác có tác dụng phụ

Trong một số phiên bản WSL, các lệnh quản lý có thể **dừng distro hoặc toàn bộ WSL environment**:

```powershell
# CHỈ MINH HỌA, KHÔNG CHẠY trong bài quan sát:
# wsl.exe --terminate <DistroName>
# wsl.exe --shutdown
```

`--terminate` có thể dừng một distro được chỉ định; `--shutdown` có thể dừng môi trường/VM WSL đang chạy rộng hơn. Các thao tác này **có thể chấm dứt process đang làm việc và làm mất dữ liệu chưa lưu**.

Đừng dùng chúng như một lệnh “refresh terminal” mặc định, đặc biệt khi có job CI, database dev hoặc editor remote đang dùng distro. Trước khi thay config đòi restart, cần xác định những process/distro nào bị ảnh hưởng và thông báo cho người sở hữu.

Một số distro/phiên bản hỗ trợ systemd và dịch vụ nền. Việc command `wsl.exe` đã thoát không luôn chứng minh mọi dịch vụ bên WSL cũng dừng.

## 43. WSL không phải máy Linux remote qua SSH theo nghĩa thông thường

WSL nằm trên cùng máy Windows host nhưng có ranh giới OS/filesystem/network. Điều này giống một số bài toán remote (command execution, file paths, authentication), song khác một **server Linux từ xa**:

| Đặc tính | WSL | SSH tới server Linux |
| --- | --- | --- |
| Vị trí | Trên Windows host của người dùng | Trên host khác |
| Cơ chế khởi chạy | `wsl.exe` hoặc terminal integration | SSH client/server, key/authentication |
| File Windows | Có mount/interoperability WSL theo cấu hình | Không mặc định có Windows drive của client |
| Network | Có các chế độ WSL đặc thù | Mạng giữa hai host theo route/firewall |
| Identity | Windows account + Linux user của distro | Local user/identity trên server |
| Vòng đời | Gắn với WSL instance và Windows host | Gắn với remote host/service |

Đừng dùng một hướng dẫn `sudo`/`ssh` cho mọi tình huống WSL mà không xác định **process thực sự chạy ở host nào**. Ngược lại, script viết tốt với argv rõ, path tường minh và môi trường được kiểm soát thường dễ chuyển từ WSL sang remote Linux hơn.

## 44. Case study: Windows Python có sẵn nhưng WSL báo `python: command not found`

**Bối cảnh:** PowerShell tìm thấy `python.exe` và phiên bản Python Windows. Trong WSL, người dùng gõ `python` nhưng command không có, hoặc phiên bản khác.

**Phân tích:**

- Linux package `python3` và Windows `python.exe` là **hai cài đặt** với executable, thư viện và package paths riêng.
- Ngay cả khi `python.exe` của Windows được nhìn thấy từ Bash WSL, nó vẫn là **process Windows**, không đọc `/usr/lib/python3...` như Linux Python.
- `PATH` của hai môi trường khác nhau; khả năng tìm Windows executable từ WSL còn phụ thuộc cấu hình interop.

**Chẩn đoán (chỉ đọc):**

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source
wsl.exe --exec sh -c 'command -v python3; command -v python'
```

Nếu muốn build/test bằng Linux Python, hãy **chọn interpreter Linux và môi trường package Linux**; đừng tạo “hỗn hợp” bằng cách đưa `site-packages` của Windows vào `PYTHONPATH` của Linux.

## 45. Case study: Bash script bị lỗi `^M` sau khi sửa trên Windows

**Bối cảnh:** file `run.sh` có shebang `#!/usr/bin/env bash`, nhưng Linux báo `bad interpreter` hoặc có ký tự `^M`.

**Khả năng cao:** dòng đầu kết thúc CRLF, hoặc file có BOM/encoding không phù hợp. Quy trình:

1. Xem bytes đầu và dấu kết thúc dòng bằng `od`/file viewer.
2. Xác nhận interpreter `/usr/bin/env` và `bash` tồn tại trên distro đích.
3. Chuẩn hóa **file text của script** sang UTF-8 không BOM và LF trong editor/repository.
4. Kiểm executable bit/shebang nếu gọi `./run.sh`.
5. Chạy test trong đúng WSL distro và CI Linux đích.

**Đừng chạy lệnh thay CRLF trên cả repository một cách mù quáng**, đặc biệt với binary files, generated assets và file có cấu trúc newline riêng.

## 46. Case study: `sudo` vẫn không sửa được file Windows

**Bối cảnh:** một người dùng WSL chạy `sudo touch /mnt/c/Program Files/...` và gặp lỗi quyền, hoặc vô tình tạo file với owner/mode không mong muốn.

**Nguyên nhân:** `sudo` đổi user Linux, nhưng đối tượng nằm trên **Windows filesystem** với ACL và chính sách Windows. Ngoài ra đường dẫn có khoảng trắng phải được **quote**:

```bash
# CHỈ MINH HỌA path; KHÔNG chạy ghi file hệ thống.
# ls -ld "/mnt/c/Program Files"
```

Chẩn đoán:

1. Xác định mount/đường dẫn đúng, quoting đúng.
2. Xem permission Linux và **Windows ACL** nếu cần, chỉ đọc.
3. Xác định thao tác này **thật sự cần ghi** vào vị trí hệ thống không.
4. Nếu cần thay đổi Windows system resources, dùng **Windows admin workflow được ủy quyền**, không coi Linux root là thay thế.

Đừng nới ACL thư mục hệ thống cho Everyone hoặc dùng `chmod -R 777` trên mount để “cho nhanh”.

## 47. Case study: Windows Git và Linux Git xử lý một workspace khác nhau

**Bối cảnh:** dự án dưới `C:\Projects\demo` được thao tác bởi Windows Git từ IDE và Linux Git trong WSL. Một số script sau checkout bị thay CRLF, không có executable bit hoặc phát hiện file names khác case.

**Điều cần kiểm:**

- Tool nào thực thi `git` và phiên bản nào?
- Repo nằm trên Linux filesystem hay DrvFs mount?
- Git config/editor có quy tắc line-ending riêng không?
- Filesystem có hỗ trợ case sensitivity/mode bits phù hợp không?
- Script được gọi bằng interpreter nào?

Không ép mọi môi trường dùng chung một bộ config người dùng mà không thử. Với automation, xác định một **toolchain chính cho workspace**, cấu hình line endings bằng quy ước repo, tránh chạy đồng thời các tool xung đột trên cùng file.

## 48. Case study: có biến trong PowerShell nhưng WSL không nhận

**Bối cảnh:** PowerShell có:

```powershell
$env:DEMO_MODE = 'staging'
wsl.exe --exec printenv DEMO_MODE
```

Kết quả có thể rỗng vì `DEMO_MODE` không được chuyển qua ranh giới theo cách kỳ vọng. Cách kiểm:

1. Xác định `wsl.exe` được khởi chạy **từ đúng PowerShell process** đã đặt biến chưa.
2. Xem `WSLENV` có entry cho key không, và flags có đúng chiều không.
3. Kiểm biến bị ghi đè ở Bash startup/config khác không.
4. Kiểm tên key có khác chữ hoa/thường không.
5. Dùng **một biến giả** để test, không đẩy token thật qua WSL.

Không thêm mọi biến của Windows vào WSLENV chỉ để sửa một key; hãy khai báo **tập biến thực sự cần chia sẻ**.

## 49. Case study: Bash chạy lệnh Windows nhưng script CMD nhận sai đường dẫn

**Bối cảnh:** Bash WSL gọi một `.exe` Windows với argument dạng `/home/alice/report.txt`; tool Windows báo không thấy file. Cùng công cụ Windows chạy được khi path là `C:\...` hoặc một đường dẫn UNC được hỗ trợ.

**Nguyên nhân:** Win32 tool có thể không biết **Linux filesystem path syntax**, dù executable được khởi chạy từ WSL.

**Giải pháp:**

1. Xác định công cụ cần **Windows path** hay có hỗ trợ Linux/WSL path.
2. Với file trên Windows volume, chuyển path bằng `wslpath -w` khi phù hợp.
3. Với file trong Linux filesystem, dùng **Windows UNC path hỗ trợ WSL** nếu tool có thể truy cập, hoặc chuyển dữ liệu có kiểm soát sang vị trí chung.
4. Đặt **argument riêng và quote đúng**; không nối raw filename thành chuỗi CMD `/C`.
5. Kiểm quyền access từ **Windows process thực sự**.

Không tự cho rằng mọi path `/mnt/c/...` khi đưa trực tiếp vào Windows exe sẽ được launcher chuyển đúng trong mọi trường hợp.

## 50. Case study: HTTP server trong WSL không được Windows client kết nối

**Bối cảnh:** một server Linux đang listen ở port 8080. `curl localhost:8080` trong WSL thành công, nhưng Windows browser hoặc `Test-NetConnection` thất bại.

Chẩn đoán theo thứ tự:

1. Xác định server bind vào `127.0.0.1`, `0.0.0.0` hay một IP cụ thể.
2. Xác định **WSL 1/2 và NAT/mirrored mode** của hệ thống.
3. Kiểm có port forwarding/localhost integration được hỗ trợ và cấu hình đúng không.
4. Xác định Windows firewall, security software, VPN và proxy có ảnh hưởng không.
5. Kiểm port có bị process khác chiếm hoặc server bị lỗi sau khi khởi chạy không.

**Không mở server ra toàn mạng bằng cách đổi thành `0.0.0.0` rồi tắt firewall ngay**. Với dữ liệu nhạy cảm, nên giữ loopback/tunnel có kiểm soát và xác thực đúng.

## 51. Case study: Windows CI gọi WSL nhưng build khác máy developer

**Bối cảnh:** ở laptop, `wsl.exe --exec bash ...` chạy được; trên Windows CI runner, job báo không tìm thấy distro, thiếu `node` hoặc workspace có CWD khác.

**Nguồn sai khác:**

- Runner có thể **chưa được chuẩn bị WSL** hoặc không có distro cần thiết.
- Distro mặc định, Linux user, package versions khác.
- Job chạy dưới Windows Service account, PATH/profile khác interactive user.
- Workspace nằm ở Windows path, còn script dùng path Linux tương đối.
- `.bashrc` của developer không được nạp trong non-interactive shell.
- Network/DNS/locale/permission của CI khác laptop.

**Hướng xử lý:** pre-provision runner/image hợp lệ, chọn distro/user/CWD cụ thể, dùng executable version được quản lý, truyền environment có chủ đích, log event/exit code và kiểm test matrix.

Không để CI tự động mở UAC prompt, chỉnh WSL features hoặc cài distro tùy ý trên máy dùng chung chỉ vì developer workstation đã có sẵn.

## 52. Mô hình bảo mật WSL: thuận tiện tích hợp không phải sandbox hoàn chỉnh

**WSL là môi trường phát triển và thực thi Linux có khả năng tích hợp với Windows**, không phải ranh giới cách ly dành riêng cho việc chạy mã không tin cậy.

Khi interop và filesystem mounts được bật, code chạy trong WSL có thể:

- Đọc/sửa những file Windows mà **Windows security context và mount** cho phép.
- Truy cập thư mục shared và dữ liệu trong Linux home theo Linux permissions.
- Khởi chạy những executable Windows được phép, chịu Windows token của process tương ứng.
- Nhìn thấy environment/secret được truyền vào Linux process.
- Tạo network connections nếu network policy cho phép.

Do vậy:

1. **Không chạy script từ nguồn chưa tin cậy trong WSL** với giả định nó không thể ảnh hưởng Windows.
2. Không dùng `sudo`, chạy Win32 program elevated hoặc mount toàn bộ ổ hệ thống writable chỉ để giải quyết một lỗi đơn lẻ.
3. Cấp **secret đúng process**, không chia sẻ toàn bộ biến Windows sang distro qua `WSLENV`.
4. Chỉ chuyển đường dẫn và file thực sự cần; kiểm permissions cả Linux và Windows.
5. Khi cần cách ly mã không tin cậy, dùng **sandbox/container/VM có policy riêng được đánh giá**, không coi WSL distro là biện pháp duy nhất.

Nếu máy chịu quản lý doanh nghiệp, cần tuân thủ chính sách về distro, interop, network exposure, editor extensions và nguồn package.

## 53. Checklist chẩn đoán và thiết kế workflow Windows–WSL

Một workflow chạy qua WSL nên trả lời các câu hỏi sau theo thứ tự:

1. **Host:** đây là PowerShell, CMD, Windows Terminal profile hay Bash Linux?
2. **Runtime:** Windows executable, Linux binary hay một shell wrapper?
3. **Distro:** tên distro cụ thể và version WSL 1/2 là gì?
4. **User:** Windows account nào đang chạy launcher; Linux UID/GID nào thực thi?
5. **Privilege:** lỗi phụ thuộc UAC/Windows ACL hay Linux permission/`sudo`?
6. **CWD:** process Windows và Linux bắt đầu ở thư mục nào?
7. **Path:** đối số là Windows path, Linux path hay UNC path? `wslpath` đã dùng đúng chưa?
8. **Filesystem:** dữ liệu nằm trong Linux filesystem hay DrvFs-mounted Windows volume?
9. **Case:** đường dẫn/import có đúng chữ hoa/thường không?
10. **Permission:** file mode/ACL, executable bit, shebang và khả năng đọc/ghi có phù hợp không?
11. **Encoding:** script có UTF-8 không BOM/LF hay chứa CRLF/`^M`?
12. **Command lookup:** `Get-Command`, `type -a` và executable path nào đang được chọn?
13. **Argument parsing:** PowerShell hay Bash hay CMD đang diễn giải `$`, `%`, quote, wildcard và pipe?
14. **No-shell execution:** có thể dùng `wsl.exe --exec` thay vì `bash -c` chứa chuỗi không tin cậy không?
15. **Environment:** biến có thực trong **process đích** không? `WSLENV` có flags/path conversions đúng không?
16. **Startup files:** shell login/interactive/noninteractive có nạp profile theo giả định không?
17. **Package/toolchain:** tool và version nằm ở Windows hay distro nào? Có lẫn thư viện hai OS không?
18. **Process tree:** wrapper Windows và child Linux có được theo dõi, timeout và cleanup đúng không?
19. **Streams:** stdout, stderr, stdin và exit code có hợp đồng rõ? Có nhập log vào JSONL không?
20. **Network:** WSL network mode, loopback, IP, listen address, DNS, VPN và firewall có được kiểm không?
21. **Lifecycle:** thao tác restart/terminate WSL có thể dừng những dịch vụ/job nào?
22. **Security:** interop, mount permissions, secrets và người có thể đọc log/artifact đã được đánh giá chưa?
23. **CI:** runner có WSL/distro/toolchain được chuẩn bị hợp lệ, không cần prompt tương tác không?
24. **Testing:** đã thử trong PowerShell, CMD/terminal, distro WSL, Linux CI/remote nếu liên quan chưa?
25. **Result:** trạng thái thành công, lỗi spawn, lỗi path, lỗi permission, lỗi network và timeout có được phân biệt?

Đừng trả lời “chạy trên cùng một máy nên phải giống nhau”. **Cùng host vật lý không đồng nghĩa cùng namespace, filesystem, security principal, shell parser hoặc environment**. Checklist giúp tìm đúng lớp cần sửa thay vì thay đổi UAC, ACL hay PATH một cách đoán mò.

## 54. Bài tập thực hành

Các bài tập ưu tiên **quan sát chỉ đọc, biến giả và thư mục thử do bạn sở hữu**. Chỉ thực hiện trên máy có WSL được cài và quyền sử dụng phù hợp; nếu chưa có WSL, có thể trình bày dự kiến output và giải thích thay vì tự ý cài hoặc thay đổi tính năng Windows. **Không chạy lệnh dừng toàn WSL**, chỉnh ACL, mở cổng mạng công khai hay xóa distro để làm bài.

**Bài 1 — Xác định nơi chạy.** Phân biệt Windows Terminal, PowerShell process, `wsl.exe` và Bash process. Vì sao đặt tên tab là Ubuntu không đủ để chứng minh lệnh tiếp theo là Linux binary?

**Bài 2 — WSL version.** Từ PowerShell, dùng `wsl.exe --list --verbose` trên máy thử. Phân biệt số version của distro (WSL 1/2) với phiên bản cài đặt WSL runtime/tool.

**Bài 3 — Kiến trúc.** Giải thích sự khác nhau giữa WSL 1 và WSL 2 theo mô hình kernel, filesystem và network. Vì sao WSL 2 không tự bảo đảm mọi truy cập file nhanh hơn?

**Bài 4 — Linux context.** Trong WSL, chạy `uname -s`, `id` và `pwd`. Nêu chúng đo OS/process context, account và path nào.

**Bài 5 — Windows context.** Trong PowerShell, chạy `$PSVersionTable.PSVersion`, `[Environment]::OSVersion.VersionString` và `Get-Location`. So sánh ý nghĩa với `uname`/`pwd` trong WSL.

**Bài 6 — Nhiều distro.** Trình bày lý do cùng `wsl.exe --exec python3` có thể dùng toolchain khác nếu default distro thay đổi. Cách nào chọn distro cụ thể?

**Bài 7 — Linux user.** So sánh `id -u` trong WSL với Windows identity. Linux root có tự trở thành Windows Administrator không? Vì sao?

**Bài 8 — Gọi command trực tiếp.** Dùng `wsl.exe --exec uname -s` trên máy thử. Lệnh nào parse `--exec` và executable nào thực sự chạy trong Linux?

**Bài 9 — Shell parsing.** So sánh `wsl.exe --exec printf ...` và `wsl.exe --exec bash -lc '...'`. Trường hợp nào có Bash expansion `$HOME` và pipeline Linux?

**Bài 10 — Pipeline phía nào?** So sánh `wsl.exe --exec bash -lc 'printf ... | grep ...'` với `wsl.exe --exec ... | Select-String ...`. Xác định shell/process sở hữu toán tử `|`.

**Bài 11 — Windows executable trong WSL.** Giải thích kết quả dự kiến của `cmd.exe /C ver` trong WSL. Vì sao đó vẫn là Windows process chứ không thành lệnh của Linux kernel?

**Bài 12 — Đường dẫn.** Chuyển đường dẫn giả `C:\Projects\demo\app.py` sang dạng Linux với mount mặc định. Khi nào `/mnt/c` không phải vị trí đúng?

**Bài 13 — `wslpath`.** Dùng `wslpath -u 'C:\Windows'` và `wslpath -w /mnt/c/Windows` trong WSL có mount tương ứng. Vì sao không nên tự thay `C:` bằng chuỗi `/mnt/c` cho mọi path?

**Bài 14 — Home directories.** Phân biệt Windows `%USERPROFILE%` với Linux `$HOME`. Dữ liệu ghi dưới `/home/user` có đương nhiên nằm tại `C:\Users\user` không?

**Bài 15 — Vị trí project.** Đề xuất nơi lưu dự án cho một workflow compile/test Linux có hàng chục nghìn file nhỏ và một workflow Windows IDE/toolchain. Những yếu tố nào cần benchmark thay vì đoán?

**Bài 16 — UNC WSL.** Giải thích cú pháp `\\wsl$\DistroName\...` và tại sao không nên chỉnh trực tiếp file trong đĩa ảo Linux bằng một công cụ không hỗ trợ.

**Bài 17 — Quyền file.** So sánh Linux `chmod` trên ext4 với mode bits được trình bày trên `/mnt/c`. Vì sao chmod trên DrvFs không thay thế Windows ACL?

**Bài 18 — `sudo` và UAC.** Một user chạy `sudo` rồi vẫn không ghi được dưới Windows Program Files. Hãy giải thích quyền Linux và Windows được kiểm ở đâu.

**Bài 19 — Case sensitivity.** Một source code import `./Config.json` nhưng file tên `config.json`. Vì sao một máy Windows có thể chạy được còn WSL/Linux báo missing file?

**Bài 20 — Shebang.** Phân biệt `bash script.sh` và `./script.sh` trong Linux. Các điều kiện về executable bit và shebang nào cần đúng?

**Bài 21 — `PATH`.** So sánh kết quả `Get-Command python -All` trong Windows và `type -a python3` trong WSL. Vì sao chúng có thể cho hai interpreter khác nhau?

**Bài 22 — Git khác OS.** Trong một workspace Windows–WSL dùng chung, xác định rủi ro khi Windows Git và Linux Git có cấu hình line endings/file mode/case behavior khác nhau.

**Bài 23 — `WSLENV`.** Tạo biến giả `DEMO_MODE=test` trong PowerShell process và khai báo `WSLENV=DEMO_MODE` trong phiên thử; đọc bằng `wsl.exe --exec printenv DEMO_MODE`. Sau đó khôi phục biến.

**Bài 24 — Flag chuyển path.** Phân biệt `/p`, `/l`, `/u` và `/w` của `WSLENV`. Khi nào `/p` không nên áp dụng cho một URL hoặc secret?

**Bài 25 — Hoa thường.** Trong WSL, tạo hai biến giả `CONFIG_PATH` và `config_path`. Giải thích vì sao không nên coi chúng là hai biến độc lập khi chuyển qua Windows.

**Bài 26 — Startup files.** Một biến PATH có trong tab Bash tương tác nhưng mất khi gọi `wsl.exe --exec tool`. Phân biệt login, interactive, non-interactive shell và cách chỉ định environment cho job.

**Bài 27 — CWD.** So sánh `(Get-Location).Path` trong PowerShell với `pwd -P` trong WSL. Dùng `wsl.exe --cd /tmp --exec pwd` trên máy hỗ trợ; tại sao cần CWD explicit?

**Bài 28 — CRLF.** Một script Bash từ editor Windows bị lỗi `^M`. Dùng byte inspector trên file giả để nhận diện `0D 0A`, sau đó nêu cách lưu UTF-8 không BOM và LF cho script Linux.

**Bài 29 — argv.** Chạy `wsl.exe --exec python3 -c 'import sys; print(repr(sys.argv[1:]))' 'a b' 'c$d'` trong PowerShell. Chương trình Linux nên nhận mấy đối số và có những ký tự nào?

**Bài 30 — Exit code.** Một Linux child thoát `7` khi được gọi từ PowerShell; ghi `$LASTEXITCODE` ngay sau `wsl.exe`. Phân biệt trạng thái của process Linux với lỗi từ WSL launcher.

**Bài 31 — Network.** Service WSL nghe ở port 8080. Windows `Test-NetConnection` thất bại nhưng WSL `curl localhost` thành công. Nêu các khả năng NAT/mirrored mode, listen address, forwarding, VPN và firewall.

**Bài 32 — PID.** Vì sao Linux `ps` hiển thị PID `1234` không cho phép bạn chạy Windows `taskkill /PID 1234`? Đề xuất cách quản lý child/descendants theo đúng OS.

**Bài 33 — WSL lifecycle.** Nêu tác động tiềm ẩn của `wsl.exe --terminate <DistroName>` và `wsl.exe --shutdown` lên editor, service và dữ liệu chưa lưu. Không thực hiện lệnh trên máy thật trong bài.

**Bài 34 — CI.** Một Windows runner gọi WSL nhưng thiếu distro Linux của developer. Đề xuất chiến lược pre-provision distro, chọn đúng user/working directory/toolchain, truyền environment có kiểm soát và kiểm exit status.

**Bài 35 — Thiết kế tổng hợp.** Viết đặc tả một tool Windows gọi Linux process qua `wsl.exe`: chọn distro/user, executable Linux tin cậy, argv không qua shell string nếu có thể, CWD/path conversion, `WSLENV` allowlist, stdin/stdout/stderr, timeout/cancellation, thông báo lỗi, quyền file, không lộ secrets, kiểm case/encoding/line endings và network mode. Xây ma trận test trên Windows PowerShell, WSL 1/2 (nếu có), filesystem Windows/Linux và CI. Không yêu cầu thay đổi hệ thống.

## 55. Ghi nhớ

- **WSL tạo môi trường thực thi Linux trên Windows**, nhưng Bash, PowerShell và CMD vẫn có parser, PATH, argv, môi trường và quy tắc lỗi riêng.
- **WSL 1/WSL 2 khác nhau về kiến trúc kernel/filesystem/network**; luôn kiểm phiên bản và cấu hình của máy đích.
- **Một distro là một môi trường Linux riêng** với users, packages, home, config và file storage; chọn distro tường minh trong automation.
- **`wsl.exe --exec` gọi Linux executable trực tiếp**, còn `bash -lc` yêu cầu shell Linux parse một script string; shell Windows vẫn parse command trước đó.
- **Công cụ Win32 gọi từ Bash vẫn là Windows process**, chịu Windows token, file paths, ACL và command interpretation; Linux `sudo` không phải Windows UAC.
- **`C:\...` và `/mnt/c/...` khác hệ path**. Dùng `wslpath` và đúng đường dẫn theo consumer; không giả định automount root luôn là `/mnt`.
- **Linux filesystem và Windows filesystem có permission, file mode, symlink, case sensitivity và hiệu năng khác nhau**; chọn nơi lưu theo toolchain chủ đạo.
- **`PATH` và executable lookup khác giữa PowerShell và Bash**; Python/Git/Node ở Windows không đồng nghĩa package/tool ở Linux.
- **Biến environment không tự đồng bộ**; dùng `WSLENV` và flags `/p`, `/l`, `/u`, `/w` cho các keys cần thiết, không chia sẻ bừa bãi secrets hoặc PATH.
- **CWD và startup files không giống nhau** giữa terminal tương tác, `wsl.exe --exec` và CI; đặt directory, executable và environment rõ ràng.
- **UTF-8/BOM/CRLF/LF là vấn đề bytes**, không phải lỗi phông chữ; script Linux nên có shebang và line endings phù hợp.
- **stdout/stderr, exit code và PID phải được diễn giải theo đúng process/OS**; không coi wrapper đã thoát là toàn bộ child tree đã dừng.
- **WSL 2 network có NAT/mirrored và forwarding khác theo phiên bản**, nên kiểm service listen address, localhost, IP, firewall và VPN trước khi mở cổng rộng hơn.
- **WSL là tiện ích tích hợp, không phải sandbox hoàn chỉnh** cho code chưa tin cậy; cần đánh giá interop, mounted filesystem, secrets và quyền truy cập.
- **Tự động hóa đáng tin** cần test đúng distro/user, PATH, CWD, path conversion, encoding, security, network, process lifecycle và CI.

Nắm vững **môi trường WSL và môi trường Windows** giúp bạn xác định ba ranh giới trước khi chạy một lệnh: **shell nào đang phân tích cú pháp**, **process nào đang thực thi trên OS nào**, và **đường dẫn/environment/quyền nào được cung cấp cho nó**. Khi những ranh giới này được kiểm tra và biểu diễn thành hợp đồng rõ ràng, script sẽ chạy một cách có thể dự đoán giữa Windows, WSL, IDE và CI, thay vì phụ thuộc những hành vi vô tình trùng nhau.
