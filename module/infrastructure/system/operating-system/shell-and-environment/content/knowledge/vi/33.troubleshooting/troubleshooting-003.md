# So sánh thư mục làm việc và danh tính tiến trình

> **Chương:** Chẩn đoán  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Xác định **current working directory (CWD)** của tiến trình và phân biệt nó với thư mục chứa script, thư mục chứa executable, `HOME` hoặc thư mục mặc định trong IDE.
2. Giải thích vì sao lệnh dùng đường dẫn tương đối có thể chạy trong terminal nhưng lỗi khi gọi từ cron, CI, service, container hoặc ứng dụng khác.
3. Phân biệt `pwd`, `$PWD`, `pwd -L`, `pwd -P` khi đường dẫn có symbolic links.
4. Phân biệt **PID, PPID, process group, session ID**, executable path và tên tiến trình; không đánh đồng PID với danh tính người dùng.
5. Xác minh **UID/EUID/GID/nhóm bổ sung** ở Unix; hiểu giới hạn của `whoami`, `id` và permission checks.
6. Biết Windows/PowerShell dùng **process token**, user identity, working directory và provider location, với quy tắc khác Unix.
7. So sánh môi trường của process cha/con và giải thích inheritance của CWD, environment, file descriptors, quyền và cách launcher quyết định executable.
8. Dùng các công cụ quan sát như `pwd`, `ps`, `id`, `/proc/PID/cwd` (Linux), PowerShell/.NET/Python đúng phạm vi và quyền cho phép.
9. Thiết kế một **bản ghi chẩn đoán tối thiểu, không lộ secrets**, tái hiện được lỗi đường dẫn, quyền và thực thi sai phiên bản.
10. Thực hành các lab **chỉ tạo tiến trình/thư mục tạm thuộc sở hữu của mình**, không can thiệp tiến trình hoặc file nhạy cảm của người khác.

**Bối cảnh:** Một chương trình có thể chạy đúng executable và nhận đúng arguments nhưng vẫn đọc sai file vì CWD khác, hoặc đọc đúng file nhưng thất bại vì **quyền hiệu lực của tiến trình** khác tài khoản trong terminal. Đừng kết luận nguyên nhân từ một dòng lỗi “No such file” hay “Permission denied” nếu chưa kiểm tra **CWD + executable + identity + permission + environment**.

## 2. Năm khái niệm phải tách khi điều tra

~~~text
                   Lệnh được nhập hoặc job được kích hoạt
                                  |
                                  v
                          Launcher / process cha
                                  |
             +--------------------+---------------------+
             |                    |                     |
             v                    v                     v
       CWD được cấp        Process credentials    Environment + argv
             |                    |                     |
             +--------------------+---------------------+
                                  |
                                  v
                         Process con đang chạy
                                  |
                +-----------------+-----------------+
                |                 |                 |
                v                 v                 v
          Relative paths      File permissions    Command lookup
          tính từ CWD          theo effective ID   PATH/executable
~~~

| Thứ cần xác minh | Câu hỏi | Không nên nhầm với |
|---|---|---|
| **CWD** | Process đang lấy đường dẫn tương đối từ đâu? | Vị trí chứa file script, `HOME`, executable location. |
| **Script path** | File nội dung script được loader/shell đọc từ đâu? | CWD; `$0` chưa chắc canonical path. |
| **Executable identity** | Chính xác chương trình/bản phát hành nào được chạy? | Chỉ basename như `python` hay `node`. |
| **Process identity** | PID/PPID và lineage của tiến trình là gì? | Tên user, group, owner của file. |
| **Security identity** | Process chạy với những user/group/token/permissions nào? | Tài khoản đăng nhập hiển thị trong một terminal khác. |

Lỗi chỉ có thể được giải thích khi biết **đối tượng cụ thể**: process nào, trên máy/container nào, tại thời điểm nào và file/path nào đang được truy cập.

### 2.1. Một đường dẫn tương đối phụ thuộc vào CWD

Giả sử chương trình mở `./config/app.yml`:

~~~text
CWD = /srv/project
    ./config/app.yml -> /srv/project/config/app.yml

CWD = /tmp/job-run
    ./config/app.yml -> /tmp/job-run/config/app.yml
~~~

Đây là minh họa đường dẫn, **không phải hai file được xác minh tồn tại**. Cùng một string path có thể trỏ tới những đối tượng khác nhau, hoặc không tồn tại, khi CWD thay đổi.

### 2.2. Một user không đồng nghĩa một PID

Một tài khoản có thể có hàng trăm process, và một process có thể tạo các children. PID chỉ là **định danh của process trong một PID namespace tại một thời điểm**, không phải ID bất biến trên mọi máy hoặc mọi namespace. Sau khi process kết thúc, PID có thể được tái sử dụng.

### 2.3. Một PID không chứng minh quyền mở một file

Khả năng mở file còn phụ thuộc effective credentials, group memberships, ACL, execute/search permission trên những thư mục cha, mount options, sandbox/mandatory access controls và thời điểm kiểm tra. **Đừng suy quyền chỉ từ PID hoặc tên user.**

## 3. CWD được kế thừa và thay đổi thế nào?

### 3.1. Khái niệm CWD theo process

Trên Unix-like, mỗi tiến trình có một **current working directory** được hệ điều hành theo dõi. Khi process thực hiện `open("relative/path", ...)` hoặc shell xử lý `./script.sh`, đường dẫn tương đối thường được giải quyết từ CWD của process ấy; một số API có thể dùng directory descriptor/path base tường minh.

Một process được tạo từ parent thường bắt đầu với CWD **kế thừa từ parent**, trừ khi launcher/parent cố ý đặt thư mục khác. CWD là **process state**, không phải chỉ là biến `PWD`.

### 3.2. cd chỉ thay đổi CWD của shell đang chạy

~~~sh
pwd
cd /tmp || exit 1
pwd
~~~

Lệnh `cd` thay đổi CWD của **shell thực thi nó**. Nếu làm điều đó trong terminal tương tác, mọi lệnh tiếp theo trong cùng shell chịu ảnh hưởng. Nếu chạy trong child script/subshell, thông thường CWD của shell cha không tự thay đổi.

### 3.3. cd trong subshell để tránh ảnh hưởng caller

~~~sh
printf 'parent-before=[%s]\n' "$(pwd)"
(
    cd /tmp || exit 1
    printf 'child=[%s]\n' "$(pwd)"
)
printf 'parent-after=[%s]\n' "$(pwd)"
~~~

**Dự kiến:** `parent-before` và `parent-after` cùng đường dẫn; `child` cho thấy `/tmp`. Lab chỉ thay CWD trong subshell, không sửa dữ liệu dưới `/tmp`. Nếu hệ không có `/tmp`, thay bằng một thư mục tạm bạn sở hữu.

### 3.4. Environment PWD và OS CWD không phải cùng một thứ

Trên nhiều Unix shell, `PWD` được duy trì như biến diễn tả thư mục hiện tại, thường theo đường **logical** (có thể giữ symlink). Nhưng process vẫn có CWD dù `PWD` bị bỏ khỏi environment, và code có thể tự đặt một biến `PWD` không đúng:

~~~sh
(
    PWD='/not/the/actual/cwd'
    printf 'variable=%s\n' "$PWD"
    printf 'os-derived physical pwd='
    pwd -P
)
~~~

**Không dùng `$PWD` như bằng chứng duy nhất** về CWD thực nếu nghi biến đã bị chỉnh hoặc process được tạo qua launcher khác. Dùng API `getcwd` hoặc shell `pwd -P` để đối chiếu khi có nghi vấn.

### 3.5. HOME không tự bằng CWD

`HOME` là đường dẫn thư mục nhà theo environment hoặc cơ chế user account; một shell mới có thể khởi động ở HOME, nhưng không phải mọi process đều làm vậy. Cron, service manager, IDE, container và `subprocess.run(cwd=...)` có thể bắt đầu ở thư mục khác. **Không sửa lỗi CWD bằng cách gán HOME tùy tiện.**

## 4. Logical path, physical path và symbolic links

### 4.1. Vì sao một thư mục có thể có hai tên?

Giả sử `/home/team/current` là symlink tới `/srv/app/releases/v42`. Một người có thể chạy:

~~~sh
cd /home/team/current
pwd -L
pwd -P
~~~

Kết quả minh họa:

~~~text
/home/team/current
/srv/app/releases/v42
~~~

`pwd -L` mô tả **logical working directory**, còn `pwd -P` cố gắng diễn tả **physical directory** sau khi xử lý symlinks. Kết quả phụ thuộc trạng thái filesystem và đường dẫn của host. Không suy từ ví dụ rằng những thư mục này tồn tại trên máy bạn.

### 4.2. PWD và pwd có thể khác

`$PWD` thường được shell duy trì theo đường logical. POSIX `pwd` có các options `-L` và `-P`, nhưng hành vi mặc định và cách shell/utility diễn giải PWD cần xét implementation. Khi cần test, ghi **cả hai**:

~~~sh
printf 'PWD-variable=[%s]\n' "${PWD-unset}"
printf 'logical='
pwd -L
printf 'physical='
pwd -P
~~~

Output có newline nằm trong path có thể làm log text theo dòng khó parse; dùng structured logging/escaping phù hợp khi cần xuất dữ liệu machine-readable.

### 4.3. Dấu . và .. không luôn cho cùng đường vật lý

Khi logical path đi qua symlink, `cd ..` trong shell có thể tuân theo quy tắc logical khác với cách OS resolve `..` trên physical path. POSIX `cd -L` và `cd -P` cung cấp cách xử lý tương ứng. Đừng xây logic security bằng cách ghép `/../` rồi coi đó là canonicalization an toàn.

### 4.4. Directory được đổi tên hoặc xóa trong khi đang dùng

Một process có thể tiếp tục giữ directory handle/CWD trỏ tới directory đã bị đổi tên hoặc unlink (tùy OS/filesystem). `pwd` hoặc `getcwd()` có thể báo lỗi; Linux `/proc/PID/cwd` có thể hiển thị hậu tố `(deleted)`. Điều này **khác** trường hợp process thực sự chạy ở `/`. Không chạy cleanup vội trước khi thu thập bằng chứng.

### 4.5. Không chỉ resolve symlink là đã bảo mật

Symlink/path có thể bị thay giữa lúc kiểm tra và mở file. Nếu thao tác nhạy cảm, chỉ `pwd -P` rồi ghép path không loại bỏ race conditions. Cần API file dựa trên directory descriptor hoặc sandbox/permission phù hợp với threat model.

## 5. Thư mục chứa script không phải working directory

### 5.1. Ba đường dẫn có vai trò khác

~~~text
Script file:         /opt/app/bin/report.sh
Current directory:  /srv/workspace
Executable for sh:  /bin/sh

Command executed:   sh /opt/app/bin/report.sh
Relative read:      ./input.csv
Resolved read:      /srv/workspace/input.csv
~~~

Shell đọc script ở `/opt/app/bin` nhưng lệnh bên trong dùng `./input.csv` tương đối với **CWD**, không phải thư mục chứa script.

### 5.2. $0 không tự là absolute/canonical path

~~~sh
#!/bin/sh
printf 'argv0=[%s]\n' "$0"
printf 'cwd=[%s]\n' "$(pwd)"
~~~

Nếu gọi `sh ./report.sh`, `$0` có thể là `./report.sh`; qua symlink/wrapper có thể khác. `$0` **không bảo đảm** physical script directory trong mọi kiểu invocation.

### 5.3. Chọn chính sách đường dẫn tường minh

| Thiết kế | Cách dùng | Trường hợp |
|---|---|---|
| **CWD-based** | `./input.csv` từ CWD caller cấp | CLI thao tác trên project directory hiện tại. |
| **Explicit path** | `--config /abs/config.yml` | CI/service cần deterministic config. |
| **Script-relative asset** | Xác định resource đi kèm source | Bundle có assets cạnh script, cần xử lý symlink/loader. |

Không ép mọi script tự `cd` tới script directory: điều đó có thể phá hợp đồng CLI vốn chủ ý đọc input theo CWD.

### 5.4. Khi cần path của script

Bash có `BASH_SOURCE` hữu ích khi file đang được chạy hoặc source, nhưng đó là **Bash-specific** và cần xem symlink. POSIX sh không có một expression tổng quát để tìm physical script path trong mọi kiểu invocation. Nếu muốn portable, ưu tiên **truyền resource path cụ thể** cho tool.

### 5.5. Output tương đối cũng phụ thuộc CWD

`>run.log` và `mkdir output` ghi dưới thư mục tùy nơi launcher khởi tạo. Trước automation có write operations, kiểm tra **resolved destination** và quyền; không “debug thử” bằng cách ghi trực tiếp vào filesystem production.

## 6. PID, PPID, process group và session

### 6.1. Các trường không có cùng ý nghĩa

| Thuật ngữ | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| **PID** | Process identifier trong một PID namespace | Process nào đang được quan sát? |
| **PPID** | Parent process identifier tại thời điểm quan sát | Parent hiện tại là ai? |
| **PGID** | Process group identifier trên Unix | Process thuộc nhóm job/process nào? |
| **SID** | Session identifier trên Unix | Process thuộc session nào? |
| **UID/EUID** | Real/effective user IDs | Quyền Unix được đánh giá theo danh tính nào? |
| **GID/EGID** | Real/effective group IDs | Quyền group liên quan? |

Một process có **PID 1234** không có nghĩa user ID của nó là **1234**. `ps` thường hiển thị một phần các trường này, phụ thuộc options và implementation.

### 6.2. $$ và $PPID có giới hạn theo shell

Trong POSIX sh, `$$` biểu thị PID shell theo special parameter semantics; trong một số subshell contexts, `$$` vẫn phản ánh giá trị shell gốc thay vì kernel PID của process con mới. `PPID` là biến phổ biến trong Bash nhưng **không phải POSIX shell special parameter**.

~~~sh
printf 'shell-dollar-dollar=%s\n' "$$"
~~~

Để xác định PID child cụ thể, dùng API launcher như `subprocess.Popen.pid`, `Process.pid()`, `child.pid` hoặc công cụ OS có kiểm chứng; không suy từ `$$` trong một pipeline/subshell phức tạp.

### 6.3. PID có thể được tái sử dụng

Sau khi process kết thúc, OS có thể cấp lại PID cho process khác. Log cần thêm **host/namespace, timestamp và start time** nếu muốn đối chiếu một process ở quá khứ. Trên Linux có thể dùng start time trong `/proc/PID/stat` nhưng format đòi parser cẩn thận. **Không kill hoặc chỉnh process chỉ dựa vào PID cũ**.

### 6.4. Parent có thể đã thay đổi

Khi parent kết thúc trước child, OS có thể reparent orphan tới init hoặc một subreaper, tùy platform/namespace. Vì vậy PPID ở snapshot hiện tại không nhất thiết là creator ban đầu; muốn điều tra, chụp process tree ngay khi lỗi diễn ra.

### 6.5. Tên process không đồng nghĩa executable identity

Tên hiển thị trong `ps` có thể bị cắt, là basename chung như `python` hoặc bị wrapper thay. Command line cũng có thể được sửa/ẩn theo OS. Cần đối chiếu **executable path, PID, launch time và owner** theo quyền cho phép.

## 7. User và group identity trên Unix

### 7.1. Real/effective/saved identity

Một Unix process có thể có real UID, effective UID, saved set-user-ID và nhóm tương ứng. Trong kiểm tra permission thông thường, **effective credentials** có vai trò quan trọng, nhưng Linux còn có filesystem UID/GID và capabilities, ACL, namespaces, mandatory access control. Không mô hình hóa toàn bộ permission bằng một cột `USER`.

### 7.2. id và whoami cho biết điều gì?

~~~sh
id
id -u
id -g
id -G
whoami
~~~

Thông thường `id -u` trả effective UID; `id -g` trả effective GID; `id -G` liệt kê group IDs. `whoami` cho tên của effective user theo user database; nếu mapping name/identity service gặp lỗi, một lệnh có thể in số còn lệnh khác lỗi. Không có lệnh nào ở đây thay quyền process.

### 7.3. Không nhầm username với home directory

`$USER`, `$LOGNAME` hoặc `$HOME` có thể được launcher set và không phải bằng chứng authoritative cho **effective UID**. Process dưới `sudo`, service identity, container hoặc process đổi UID có thể có biến môi trường khác identity thực. Khi cần, so `id` với biến chỉ để **phát hiện mâu thuẫn**, không coi biến đó là quyền thực.

### 7.4. Quyền truy cập file là phép kiểm tra theo toàn bộ đường dẫn

Để mở `/srv/data/input.txt`, ngoài permission file, process cần quyền **search/traverse** trên thư mục cha. Có thể đọc một file có mode `r--` nhưng vẫn không truy cập được vì thư mục cha thiếu execute/search permission. POSIX ACL, mount policy và namespaces còn ảnh hưởng.

### 7.5. File owner không phải process owner

`ls -l` hoặc `stat` cho owner của **file**, không phải security identity của process đang mở nó. `ps` hoặc `id` cho identity/process data nhưng không phải chính sách ACL của file. Cần cả hai phía để giải thích `EACCES`.

### 7.6. Thận trọng với setuid và quyền tăng cao

Set-user-ID executables có thể chạy với effective UID khác real UID. Một số OS/filesystems, mount flags hoặc interpreter scripts có quy tắc riêng. **Không dùng setuid, sudo, su hoặc chmod để sửa lỗi chẩn đoán một cách mù quáng**; trước tiên xác định chính xác identity và yêu cầu quyền tối thiểu.

## 8. Unix: một bộ lệnh chẩn đoán không phá dữ liệu

### 8.1. Đo thông tin bên trong shell hiện tại

~~~sh
printf 'cwd-logical='; pwd -L
printf 'cwd-physical='; pwd -P
printf 'shell-pid=%s\n' "$$"
printf 'user-identity='; id
printf 'home-configured=%s\n' "${HOME-unset}"
printf 'pwd-env=%s\n' "${PWD-unset}"
~~~

Các lệnh không sửa file. Chúng hữu ích cho snapshot nhỏ. Tuy nhiên `HOME`/`PWD` có thể tiết lộ đường dẫn nội bộ; tránh đăng log lên nơi công khai nếu không cần.

### 8.2. Quan sát PID bằng ps theo target

Trên nhiều Unix:
~~~sh
ps -p "$$" -o pid,ppid,user,comm
~~~

Tập field và cú pháp `ps -o` không đồng nhất trên mọi Unix, nên **kiểm tra help/man của host**. Trên Linux, trường `comm` có thể khác tên file executable hoặc full command. Khi không có `ps` trong image tối giản, dùng API của ứng dụng hoặc công cụ có sẵn, không tự cài gói trên máy production để chạy lab.

### 8.3. So sánh cwd giữa parent và child

~~~sh
printf 'parent-cwd='; pwd -P
(
    printf 'subshell-cwd='; pwd -P
    printf 'subshell-id='; id -u
)
printf 'parent-after-cwd='; pwd -P
~~~

Kết quả CWD thường giống nhau khi không `cd` ở child. `$$` in trong subshell **không bảo đảm** là OS PID riêng của subshell; bài lab không dùng nó để khẳng định PID.

### 8.4. Đọc mã thoát ngay sau command cần điều tra

~~~sh
if command -v pwd >/dev/null 2>&1; then
    printf 'pwd command available\n'
else
    printf 'pwd missing\n' >&2
fi
~~~

Nếu cần giữ exact status, tránh in `printf` hoặc chạy command khác trước khi lấy `$?` vì special parameter này sẽ bị cập nhật. Khi có `set -e`, đặt các phép kiểm tra có thể fail trong `if` hoặc quy trình bắt lỗi được thiết kế rõ.

### 8.5. Đừng dump toàn bộ environment và process command line

`env`, `set`, `ps -ef` hoặc `/proc/PID/environ` có thể chứa tokens, mật khẩu hoặc command arguments nhạy cảm. Chỉ thu **các trường cần thiết**, có lọc/redact và quyền truy cập log phù hợp. Đừng publish raw snapshot của process khác.

## 9. Linux /proc: quan sát đúng process, đúng namespace

### 9.1. /proc không phải giao diện POSIX

Trên Linux có mounted procfs, `/proc/PID` cung cấp thông tin một process. Các đường này **không có trên mọi Unix/macOS/Windows**, và trong container/host bị hạn chế có thể không được mount hoặc bị chính sách `hidepid`, permission, ptrace access kiểm soát.

| Đường dẫn Linux | Ý nghĩa thường gặp | Lưu ý |
|---|---|---|
| `/proc/self/cwd` | Symlink tới CWD của process **đang đọc** | `self` đổi theo process gọi `readlink`. |
| `/proc/PID/cwd` | Symlink tới CWD của PID chỉ định | Có thể bị deny khi khác user/namespace. |
| `/proc/PID/exe` | Symlink tới executable của PID | Có thể hiện `(deleted)` hoặc không đọc được. |
| `/proc/PID/status` | Tên, PID, PPID, UID/GID, namespaces/capabilities một phần | Text format Linux-specific, không phải process credential API tổng quát. |
| `/proc/PID/cmdline` | argv dưới dạng bytes phân cách NUL | Có thể trống/được process thay đổi, chứa secret; không in bừa. |
| `/proc/PID/environ` | Environment bytes của process | Nhạy cảm, permission hạn chế, có thể không phản ánh mọi thay đổi runtime. |
| `/proc/PID/stat` | Nhiều trường thống kê, gồm process start time | Field parsing khó vì `comm` trong dấu ngoặc có ký tự đặc biệt. |

### 9.2. Lệnh minh họa để xem CWD của chính shell

~~~sh
# Linux có /proc và readlink:
printf 'target-pid=%s\n' "$$"
readlink "/proc/$$/cwd"
~~~

Đây chỉ là một phép quan sát. Nếu shell chạy trong subshell/function hoặc `readlink` process khác, lưu ý `$$` có thể không là OS PID của process đang quan sát theo ý định. Trong lab đơn giản, `$$` thường chỉ shell hiện tại.

### 9.3. readlink /proc/self/cwd có điểm tinh tế

Nếu chạy:
~~~sh
readlink /proc/self/cwd
~~~
thì `/proc/self` được Linux giải quyết theo **PID của chính process readlink**, không phải PID shell cha; CWD thường giống shell nếu readlink kế thừa cwd. Nếu parent/child đã thay đổi cwd, phải chỉ rõ PID cần quan sát. Điều này đặc biệt quan trọng khi debug ứng dụng spawn child với working directory riêng.

### 9.4. Quyền đọc /proc không đồng nghĩa quyền sửa process

Một người có thể thấy một số metadata process nhưng không có quyền đọc environment, executable symlink hoặc CWD của process khác. Truy vấn thất bại có thể do permission, `hidepid`, namespace hoặc process đã thoát. Không dùng sudo để bỏ qua permission nếu không có yêu cầu/chính sách được phép.

### 9.5. Process biến mất giữa hai lệnh quan sát

~~~text
T0: ps tìm thấy PID 4201
T1: process 4201 kết thúc
T2: readlink /proc/4201/cwd báo không có file
~~~

Đây là race bình thường, không chứng minh CWD rỗng. Với process sống ngắn, instrument ngay trong chương trình hoặc sử dụng process handles/events thay vì dựa vào manual polling.

### 9.6. Linux namespace làm cùng một PID mang ý nghĩa khác

Trong container, PID được báo bên trong có thể khác PID trên host, tùy cấu hình PID namespace. Chỉ so PID khi biết **đang ở namespace nào**. Tương tự, mount namespace có thể khiến `/srv/app` bên trong container trỏ tới một cây filesystem khác host; cùng chuỗi path không chứng minh cùng file.

## 10. macOS, BSD và hệ không có /proc

### 10.1. Không mặc định có Linux procfs

Trên macOS, nhiều cách quan sát dựa `ps`, `lsof` (nếu cài/được phép), `launchctl`, Activity Monitor hoặc system APIs. BSD variants có công cụ và flags riêng. Một recipe dùng `readlink /proc/PID/cwd` trên Linux **không phải recipe di động POSIX**.

### 10.2. Trước khi dùng một cờ ps, đọc tài liệu host

`ps -o pid,ppid,uid,euid,comm` tương đối phổ biến nhưng field names/output width và lệnh lấy CWD process **khác implementation**. Chọn các options đã xác minh; đừng nhầm cột tên command với absolute executable.

### 10.3. lsof -a -p PID -d cwd có thể hữu ích

Trên các hệ có `lsof`:
~~~sh
# Chỉ dùng cho PID của process bạn sở hữu và được phép quan sát:
# lsof -a -p <PID> -d cwd
~~~

Kết quả có thể cho biết CWD hoặc thông tin file descriptor, nhưng `lsof` không thuộc POSIX shell toolchain tối thiểu. Lệnh có thể thiếu, bị permission chặn hoặc hiển thị path khác kỳ vọng do symlink/mount. Hãy xem đây là **công cụ hỗ trợ**, không phải phép kiểm tra duy nhất.

### 10.4. Một snapshot từ ps không cho biết lịch sử cwd

Một process có thể `chdir` nhiều lần trong đời. Các lệnh theo dõi một thời điểm chỉ nói CWD **hiện tại**; nếu lỗi xảy ra trước đó, cần log tại đúng đoạn code mở file hoặc tracing được cấp phép, không suy diễn lịch sử từ snapshot sau lỗi.

### 10.5. BSD/GNU utility flags cũng ảnh hưởng chẩn đoán

`stat`/`readlink`/`ps` có khác biệt flags trên GNU/BSD. Một script chẩn đoán portable cần giới hạn vào flags đã được kiểm tra hoặc có nhánh platform-specific. Không sửa PATH của server chỉ để dùng một version tiện ích khác.

## 11. Shell, functions, source, subshell và pipeline

### 11.1. Cùng mã shell, CWD và danh tính có thể khác

| Cách chạy | CWD của code bắt đầu từ đâu? | Ai có thể bị thay CWD? |
|---|---|---|
| `. ./config.sh` / `source` trong Bash | CWD shell gọi | Shell **hiện tại**; source có thể gọi `cd`. |
| `./script.sh` theo shebang | CWD parent truyền cho child | Process script, không tự đổi CWD parent. |
| `sh script.sh` | CWD của shell parent | Child shell, shebang không quyết định parser. |
| `( cd dir; cmd )` | Bắt đầu từ CWD shell gọi | Subshell/chính child, không shell gọi. |
| `cmd1 | cmd2` | Tùy cách shell tạo pipeline | Các process pipeline; không nên dựa biến/cwd thay đổi truyền về parent. |
| `cmd &` | Kế thừa CWD khi khởi tạo child | Child background, không shell parent. |

### 11.2. Vì sao source có thể thay đổi phiên chẩn đoán?

~~~sh
# File được source chứa 'cd /somewhere' sẽ làm CWD shell hiện tại thay đổi.
# KHÔNG source một file từ nguồn không tin cậy.
~~~

Source file còn có thể sửa `PATH`, options, traps và variables. Trước khi chẩn đoán, đừng “thử sửa” bằng cách source toàn bộ profile user: bạn sẽ làm thay chính điều kiện đang điều tra.

### 11.3. Bash function và local scope không đổi nguyên tắc CWD

Trong Bash, `local` giúp cô lập biến theo function scope, nhưng `cd` bên trong function vẫn thay CWD của shell đang chạy. POSIX không bảo đảm có keyword `local`. Nếu function cần làm việc tạm ở folder khác, dùng subshell body hoặc `pushd/popd` **nếu đã chọn shell hỗ trợ**, với error handling.

### 11.4. Pipeline subshell khiến trạng thái không truyền về

~~~sh
count=0
printf '%s\n' a b | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count-after=%s\n' "$count"
~~~

Theo POSIX, pipeline execution có subshell environment; một số shell có extensions thực thi đoạn cuối trong shell hiện tại. Đừng dựa vào `count` thay đổi ở parent. Tương tự, `cd` trong loop qua pipe thường không thể dùng để đổi CWD parent một cách portable.

### 11.5. $$ trong shell được source khác child shell thực

Khi source một file, `$$` vẫn mô tả shell đang source; khi chạy script qua `sh file`, child shell có PID riêng. Tuy nhiên `$$` trong subshell contexts có quy tắc shell-specific, nên phải xem parent/child API nếu cần chính xác.

## 12. PATH, executable path và user context

### 12.1. Command name được giải quyết trong environment của process gọi

~~~sh
command -v sh
command -v python3
command -v node
~~~

Kết quả phản ánh PATH và shell lookup ở **lúc quan sát**, không chắc là executable đã được CI/service/Java wrapper dùng trước đó. Alias, shell functions và command caching còn làm kết quả khác giữa interactive và non-interactive shell.

### 12.2. Chạy nhầm tool có thể trông giống lỗi cwd/permission

Một `python` ở `/home/dev/venv/bin` có thể dùng package/config khác với `/usr/bin/python3`. Một wrapper `node` hoặc `java` có thể đổi CWD hay environment trước khi gọi chương trình. Xác minh:

1. Executable path thực.
2. Version/capabilities.
3. Working directory tại thời điểm xử lý input.
4. UID/EUID hoặc process token của child.
5. Environment keys cần thiết (chỉ ghi tên được duyệt, không log raw secret).

### 12.3. Shell startup files làm trạng thái khác nhau

Interactive login shell có thể đọc `.profile`/`.bashrc` theo shell/mode; cron/service/CI thường không giống. Với Bash, `BASH_ENV` có thể ảnh hưởng Bash non-interactive. Đừng nói “cùng user nên cùng PATH/CWD”: launcher có thể thay cả hai.

### 12.4. Shebang không bảo đảm script chạy đúng shell

Nếu gọi `sh script.sh`, shell caller chỉ định có thể bỏ qua shebang. Nếu thực thi trực tiếp `./script.sh` trên Unix, OS thường dùng interpreter theo shebang (với executable bit và line endings đúng). Điều tra parser mismatch cùng CWD/identity, không chỉ dựa extension `.sh`.

### 12.5. "Permission denied" có nhiều nguồn

Không có quyền execute trên executable, thiếu search permission trên thư mục cha, mount `noexec`, ACL/SELinux/AppArmor, thiếu quyền đối với file input, hoặc interpreter trong shebang không accessible đều có thể gây lỗi tương tự. Phân biệt **điểm lỗi cụ thể** thay vì tự chạy `chmod 777`.

## 13. Launchers: terminal, cron, service, CI, container

### 13.1. Mỗi launcher có thể chọn CWD/identity khác

| Launcher | CWD có thể đến từ | Identity có thể đến từ |
|---|---|---|
| Terminal shell | Directory hiện tại khi gọi | User/session/privilege của terminal. |
| Cron | Scheduler defaults hoặc command tự `cd` | Account sở hữu crontab, hoặc config hệ thống. |
| systemd service | `WorkingDirectory=` hoặc mặc định của service manager | `User=`, `Group=` và security policy. |
| CI job | Checkout/workspace và cấu hình working directory step | Runner account/container identity. |
| Docker/container | Image `WORKDIR` + override runtime | Image `USER` + override runtime, user namespace/rootless. |
| Kubernetes workload | Container `workingDir` / image defaults | `securityContext.runAsUser`, `runAsGroup`, groups và policy. |
| Windows service | Service process startup/host | Service account/token, không tương đương user trong console. |
| IDE/debugger | Project/run configuration | Account IDE và cấu hình elevated/non-elevated. |

Mỗi dòng là **khả năng thường gặp**, không phải mặc định bất biến. Cần kiểm tra cấu hình thực tế hoặc log an toàn ngay **trong process đích**.

### 13.2. Cron không nhất thiết source .bashrc

Một script chạy được trong interactive terminal vì alias, PATH, HOME hoặc CWD khác có thể fail dưới cron. Nên khai báo executable tuyệt đối, `cd` đến workspace hợp lệ nếu workflow cần, PATH tối thiểu và log exit/error vừa đủ.

### 13.3. systemd WorkingDirectory và User giải quyết hai vấn đề khác nhau

Một service có `WorkingDirectory=/srv/app` vẫn có thể không đọc được file dưới đó nếu `User=appuser` thiếu quyền. Ngược lại, quyền đúng nhưng `WorkingDirectory=` sai sẽ làm relative paths trỏ nhầm. Cần xem cả hai, cùng `ExecStart=`, `Environment=` và security hardening (ví dụ read-only mounts).

### 13.4. CI checkout path không cố định giữa runners

Đường dẫn workspace của CI có thể thay với runner OS, container mount, project name, concurrency và retries. Dùng workspace APIs/variables **đã được provider công bố**, không hardcode path của máy dev. Không in mọi biến môi trường CI vì có thể chứa secrets.

### 13.5. Khởi chạy trên một máy khác là ngữ cảnh khác

SSH remote command, container exec, cloud jobs và task queues có CWD/identity tại **đầu nhận**, không phải local terminal. `pwd` in trước lệnh SSH chỉ nói về local side; cần instrument remote side ở nơi có quyền và tránh nhúng dữ liệu ngoài thành shell code qua `ssh host "..."`.

## 14. Container, namespaces và rootless execution

### 14.1. Cùng chuỗi đường dẫn không bảo đảm cùng filesystem object

~~~text
Host:       /srv/app/config.yml   -> file A
Container:  /srv/app/config.yml   -> file B hoặc mount tới file A
~~~

Container có mount namespace/root filesystem riêng; mapping phụ thuộc bind mounts, volumes và image layers. Đừng suy từ `pwd` bên trong container rằng đang đứng trong cùng thư mục host.

### 14.2. Dockerfile WORKDIR là cấu hình cho image/runtime

`WORKDIR /app` trong Dockerfile thiết lập working directory cho các instructions tiếp theo và mặc định runtime tương ứng nếu không override. `docker run -w` hoặc cấu hình orchestrator có thể đổi nó. Không sửa Dockerfile hay volume chỉ để chạy lab chẩn đoán.

### 14.3. Container root không luôn là host root

Container có thể hiển thị `uid=0(root)` nhưng đang chạy trong user namespace, rootless mode hoặc bị giới hạn capabilities/mount permissions. Danh tính số bên trong không đủ suy quyền trên host; cần biết user namespace mapping và security policy.

### 14.4. PID 1 bên trong container khác PID host

Khi PID namespace được tách, process có thể là PID 1 trong container nhưng có PID khác trên host. PPID cũng không nhất thiết phản ánh cây process host. Log cần ghi host/container/namespace identifier **khi được phép** để đối chiếu process.

### 14.5. Shell debug bằng exec không phải process chính

`docker exec` hoặc `kubectl exec` khởi chạy **một process mới**. Nó không nhất thiết có CWD hiện tại của ứng dụng đã `chdir` từ trước. `pwd` trong debug shell đo shell debug; muốn quan sát application, instrument ngay trong application hoặc dùng OS process-observation APIs theo quyền cho phép.

### 14.6. Chroot và restricted filesystem view

`chroot` thay filesystem root view theo privilege/policy; không tự là security sandbox hoàn chỉnh. CWD/path bên trong có thể khác cách host trình bày. Muốn so sánh hai file, cần xét mounts, namespace và những metadata được phép truy cập.

## 15. Windows và PowerShell: location khác process identity

### 15.1. PowerShell provider location so với OS CWD

Trong PowerShell, `Get-Location` / `$PWD` trả `PathInfo` của location thuộc provider hiện tại. Nếu đang trong `HKCU:` (Registry), đó không phải filesystem CWD hợp lệ cho native executables. .NET `[Environment]::CurrentDirectory` thể hiện **filesystem working directory của process**.

~~~powershell
Write-Output ('PowerShell location: ' + (Get-Location).Path)
Write-Output ('Process filesystem CWD: ' + [Environment]::CurrentDirectory)
Write-Output ('PowerShell PID: ' + $PID)
~~~

Nếu location là filesystem folder, hai đường dẫn có thể giống nhau; không mặc định chúng luôn giống nhau, nhất là khi sử dụng nhiều providers/hosts.

### 15.2. $PWD trong PowerShell không giống $PWD trong Bash

- POSIX shell/Bash: `PWD` là biến diễn tả directory path, thường logical.
- PowerShell: `$PWD` là automatic variable chứa `PathInfo`.
- PowerShell environment key: `$env:PWD` là entry environment nếu có, không phải automatic variable tương đương.

Không copy đoạn `printf '%s\n' "$PWD"` từ POSIX sang PowerShell mà kỳ vọng grammar/kiểu dữ liệu giống nhau.

### 15.3. $PID và Get-Process

`$PID` là automatic variable chứa PID của PowerShell process. `Get-Process -Id $PID` cho process object, nhưng không tự chứng minh access token hoặc quyền mở một file. Một phiên PowerShell elevated và unelevated có thể khác quyền dù cùng username.

### 15.4. User identity hiện tại qua .NET trên Windows

~~~powershell
if ($PSVersionTable.PSEdition -eq 'Desktop' -or $IsWindows) {
    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    Write-Output ('Windows identity: ' + $identity.Name)
    Write-Output ('SID: ' + $identity.User.Value)
}
~~~

Windows PowerShell 5.1 thường có `PSEdition=Desktop`; PowerShell 7 trên Windows có `$IsWindows` true. Trên Unix, không gọi WindowsIdentity. Một tên Windows user không đủ cho kết luận token đang elevated; phải xem groups/privileges và chính sách cần thiết.

### 15.5. Get-Process Path không phải CWD của process

~~~powershell
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
~~~

`Path` khi lấy được mô tả executable location, **không phải process CWD**. PowerShell/.NET không có một property cross-platform đơn giản luôn đọc được CWD của **process khác**; quyền/host còn giới hạn truy vấn `Path`.

### 15.6. Start-Process -WorkingDirectory

~~~powershell
# MÔ TẢ, chỉ chạy nếu tool và directory test đã được xác minh.
# Start-Process -FilePath $trustedExecutable -ArgumentList $args -WorkingDirectory $approvedDirectory -Wait
~~~

`-WorkingDirectory` chọn CWD ban đầu của child. Tùy PowerShell version/OS và `-UseNewEnvironment`/`UseShellExecute`, behavior có khác; kiểm tra `Get-Help Start-Process -Full`. Không kết luận child đang ở đâu chỉ từ location của parent sau khi nó đã đổi.

### 15.7. Windows Access Denied có nhiều nguyên nhân

Windows ACLs, UAC elevation, integrity levels, file locks/sharing modes, access token, drive mappings theo session và virtualization đều có thể ảnh hưởng. `Access is denied` không phải lúc nào là tên user sai. UNC path có thể truy cập được trong console nhưng lỗi khi service account thiếu network credentials.

### 15.8. .NET ProcessStartInfo định nghĩa explicit child context

Có thể tạo child bằng `System.Diagnostics.ProcessStartInfo` với `FileName`, `WorkingDirectory`, environment mapping, `UseShellExecute` và `ArgumentList` (khi runtime hỗ trợ). Tránh ghép dữ liệu người dùng vào `powershell -Command` hoặc `cmd /c` nếu chỉ cần một executable và arguments tách biệt.

## 16. Python: đo child.cwd, PID và identity bằng API

### 16.1. os.getcwd() và Path.cwd()

~~~python
import os
from pathlib import Path

print("cwd:", os.getcwd())
print("pathlib-cwd:", Path.cwd())
print("pid:", os.getpid())
print("ppid:", os.getppid())
~~~

`os.getcwd()` truy vấn CWD của process Python hiện tại. `Path.cwd()` là interface pathlib; hai cách cùng mô tả CWD, không phải thư mục chứa Python script. `os.getppid()` phụ thuộc OS và PPID có thể thay do reparenting; không dùng nó làm ID bất biến.

### 16.2. __file__ và sys.executable là hai đường dẫn khác

~~~python
import os
import sys
from pathlib import Path

print("cwd:", os.getcwd())
print("python-executable:", sys.executable)
if "__file__" in globals():
    print("source-file:", Path(__file__).resolve())
~~~

`sys.executable` thường chỉ interpreter đang chạy, còn `__file__` (khi có) là đường dẫn source module/file. Với `python -c`, notebook hoặc embedded interpreter, `__file__` có thể không tồn tại. `Path(__file__).resolve()` còn theo quy tắc symlink/filesystem; không tự đảm bảo cùng path mà launcher đã sử dụng.

### 16.3. subprocess.run(cwd=...) chọn CWD child

~~~python
import os
import subprocess
import sys
import tempfile

source = "import os,sys; print('cwd=' + os.getcwd()); print('pid=' + str(os.getpid()))"

with tempfile.TemporaryDirectory(prefix="cwd-study-") as scratch:
    result = subprocess.run(
        [sys.executable, "-c", source],
        cwd=scratch,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("parent-cwd:", os.getcwd())
    print("child-output:", result.stdout.strip())
    print("child-exit:", result.returncode)
~~~

Child in `cwd=...cwd-study-...`, parent vẫn có CWD cũ. `TemporaryDirectory` chỉ tạo/xóa thư mục tạm do lab sở hữu; không can thiệp file người khác. Trên các OS, cách format absolute path khác nhau.

### 16.4. Unix credentials và Windows token không cùng API

Trên Unix:
~~~python
import os
if hasattr(os, "getuid"):
    print("uid:", os.getuid())
    print("euid:", os.geteuid())
    print("gid:", os.getgid())
    print("egid:", os.getegid())
~~~

Trên Windows, `os.getuid()` thường không có; dùng security APIs/token của Windows hoặc PowerShell/.NET. Đừng gắn thêm một property giả `user` vào PID và xem đó là danh tính bảo mật.

### 16.5. Popen.pid và vòng đời

`Popen.pid` là PID child theo OS view của parent. Không giữ PID cũ rồi kiểm tra sau hàng giờ để quyết định kill process. Quản lý `Popen` handle, deadline, `communicate()` và reap child theo API; child ngắn hạn có thể kết thúc trước lệnh `ps` quan sát.

### 16.6. cwd trong API có thể khác cwd của shell bên trong

Nếu Python tạo `subprocess.run(["/bin/sh","-c","cd /tmp; ..."], cwd=base)`, child ban đầu ở `base` rồi shell **tự đổi** sang `/tmp`. Chỉ quan sát input `cwd=base` của launcher không đủ chứng minh CWD ở thời điểm mở file; cần instrument trong process đích ngay trước thao tác.

## 17. Node.js: process.cwd(), process.execPath và spawn

### 17.1. Ba câu hỏi khác nhau

~~~javascript
console.log("cwd:", process.cwd());
console.log("pid:", process.pid);
console.log("ppid:", process.ppid);
console.log("node-executable:", process.execPath);
console.log("script-argv1:", process.argv[1]);
~~~

`process.cwd()` nói CWD của Node process, `process.execPath` nói đường dẫn executable Node, `process.argv[1]` thường chỉ script được chạy (hoặc giá trị khác theo mode/invocation). Không đồng nhất ba chuỗi đó.

### 17.2. __dirname và import.meta.url khác CWD

Trong CommonJS, `__dirname` là thư mục module, không phải process CWD. Trong ECMAScript modules, `import.meta.url` cung cấp module URL có thể chuyển thành path bằng `fileURLToPath` khi là file URL; đừng dùng path decoding thủ công. Modules được import từ nơi khác vẫn có module location riêng, trong khi process chỉ có một CWD tại một thời điểm.

### 17.3. Spawn child với cwd cố định

~~~javascript
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const temp = fs.mkdtempSync(path.join(os.tmpdir(), "cwd-demo-"));
try {
  const child = spawnSync(
    process.execPath,
    ["-e", "console.log(process.cwd()); console.log(process.pid)"],
    { cwd: temp, encoding: "utf8", timeout: 5000, shell: false }
  );
  console.log("parent-cwd:", process.cwd());
  console.log("child-cwd-and-pid:", child.stdout.trim());
  console.log("exit:", child.status);
} finally {
  fs.rmdirSync(temp);
}
~~~

Lab chỉ tạo một **thư mục rỗng** và xóa nó. `spawnSync` có thể block Node event loop trong thời gian chạy, vì vậy không dùng phương thức synchronous trong request handler production; chuyển sang async `spawn` với listeners, output cap và deadline.

### 17.4. process.chdir() thay CWD toàn Node process

`process.chdir(dir)` đổi process CWD, không đổi cwd riêng cho một async function. Trong server xử lý nhiều requests, thay CWD toàn cục có thể khiến các requests khác đọc nhầm relative paths. Ưu tiên resolve path bằng base tường minh hoặc cấp `cwd` cho child process.

### 17.5. Environment và OS identity

Trên Unix, `process.getuid()`/`geteuid()` có thể dùng khi API hỗ trợ; trên Windows không mặc định tồn tại. `process.env.USER` hoặc `USERNAME` là environment, không đủ xác minh access token/permissions. Tách log OS/user identity khỏi env config.

## 18. Java: user.dir, ProcessHandle và ProcessBuilder.directory

### 18.1. user.dir không phải path của JAR/executable

~~~java
import java.nio.file.Path;

public class WhereAmI {
    public static void main(String[] args) {
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("relative-base=" + Path.of("").toAbsolutePath());
        System.out.println("pid=" + ProcessHandle.current().pid());
    }
}
~~~

`user.dir` là JVM system property về user working directory theo runtime; không phải thư mục chứa `.jar` hoặc `java` executable. Nếu native code hoặc process state thay đổi CWD không thông qua API Java, `user.dir` có thể không phản ánh trạng thái OS tức thời như một authoritative process query. Tránh tự sửa `System.setProperty("user.dir", ...)` để “di chuyển” process; dùng explicit paths hoặc child working directory.

### 18.2. ProcessHandle.current().parent()

Trong Java 9+:
~~~java
ProcessHandle self = ProcessHandle.current();
System.out.println("pid=" + self.pid());
self.parent().ifPresent(parent ->
    System.out.println("ppid=" + parent.pid()));
~~~

`parent()` trả optional vì parent có thể không còn hoặc OS không cung cấp thông tin. ProcessHandle không phải quyền bất kỳ để điều khiển process khác.

### 18.3. ProcessBuilder.directory() cấp working directory child

~~~java
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class ChildWorkingDir {
    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempDirectory("java-cwd-demo-");
        try {
            String javaExe = Path.of(
                System.getProperty("java.home"), "bin",
                System.getProperty("os.name", "").startsWith("Windows")
                    ? "java.exe" : "java"
            ).toString();

            ProcessBuilder builder = new ProcessBuilder(javaExe, "-version");
            builder.directory(temp.toFile());
            builder.inheritIO();
            Process child = builder.start();

            if (!child.waitFor(10, TimeUnit.SECONDS)) {
                child.destroyForcibly();
                child.waitFor();
                throw new IllegalStateException("child timeout");
            }
            System.out.println("parent-user.dir=" + System.getProperty("user.dir"));
            System.out.println("child-start-cwd-set=" + temp);
            System.out.println("child-exit=" + child.exitValue());
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Lab dùng Java 11+ và tạo **một thư mục tạm rỗng**; ví dụ `java -version` không in chính CWD nên `child-start-cwd-set` là giá trị **launcher đã đặt**, không phải phép đo thực tế từ child. Nếu cần chứng minh CWD được áp dụng, hãy chạy một child program **in `os.getcwd()`/`process.cwd()`** hoặc ghi log bên trong child. `Files.deleteIfExists(temp)` chỉ thành công khi thư mục lab vẫn rỗng.

### 18.4. Java user.name không phải effective process token

`System.getProperty("user.name")` thường là tên user theo JVM/OS properties, không đại diện đầy đủ cho quyền hiệu lực, supplementary groups, Linux capabilities hoặc Windows access token. Khi lỗi authorization/permission, dùng các OS/security APIs đúng target và chạy dưới identity đã thiết kế.

### 18.5. Đừng quên stdout/stderr và lifecycle

Nếu Java `ProcessBuilder` tạo pipes cho stdout/stderr, process cha cần đọc/redirect cả hai khi child còn chạy; `waitFor()` trước khi drain có thể deadlock. Ví dụ dùng `inheritIO()` vì không cần capture. Hạn chế này **độc lập** với việc đã chọn đúng CWD và identity.

## 19. So sánh bằng chứng: quy trình chẩn đoán có thứ tự

### 19.1. Thu thập ở đúng thời điểm

Trước thao tác thất bại (ví dụ mở file), instrument **chính process thực thi** để ghi:

1. Timestamp và host/workload ID nếu được phép.
2. PID và PPID (hoặc parent handle, khi có).
3. CWD logical/physical hoặc OS-derived CWD.
4. Resolved absolute path của file mục tiêu (ẩn path nhạy cảm khi log).
5. Executable/interpreter path và version.
6. Effective user/group/token identity theo OS.
7. Kết quả kiểm tra file exists/permissions trên **cùng identity**.
8. Exit code/error code từ thao tác thật.

+Đối với dữ liệu nhạy cảm, ghi field/boolean/abstract path root thay vì in raw secrets/arguments.

### 19.2. Decision tree để phân loại lỗi

~~~text
                 Automation báo lỗi mở file / gọi lệnh
                                   |
                                   v
                       Process nào thật sự lỗi?
                                   |
             +---------------------+----------------------+
             |                                            |
         Child không khởi chạy                        Child đã chạy
             |                                            |
             v                                            v
   Executable path, shebang,                         Đo CWD ngay trong child
   PATH, permission, loader                           + resolve relative path
             |                                            |
             v                                    +-------+--------+
       Nếu spawn thành công                       |                |
              ...                           File không có     File có
                                                  |                |
                                                  v                v
                                         CWD, mount, path    Effective UID/token,
                                         case, symlink      ACL, directory search,
                                                            file lock, policy
                                                                   |
                                                                   v
                                                      App-specific validation
                                                      + I/O/exit details
~~~

### 19.3. Một thay đổi mỗi lượt

Nếu script fail trong CI nhưng pass ở terminal, đừng đồng thời `cd`, đổi user, thay PATH, cài tool và cấp quyền 777. Chọn A/B:

+- Baseline ghi CWD, PID, executable, identity.
+- Cố định CWD, giữ identity/executable.
+- Cố định executable, giữ CWD/identity.
+- Cố định identity được phép, giữ CWD/executable.
+- Kiểm tra output/hậu điều kiện và chỉ ra sự khác biệt gây lỗi.

+Khi một thay đổi giải quyết lỗi, xác minh **đó là nguyên nhân** chứ không phải workaround làm process truy cập nhầm tài nguyên khác.

### 19.4. Tách sự thật quan sát được khỏi giả thuyết

| Phát biểu | Loại | Ý nghĩa |
|---|---|---|
| “Process báo cwd là /srv/work” | Observation | Có thể kiểm tra tại thời điểm log. |
| “Script nằm ở /opt/bin” | Observation | Không suy ra CWD. |
| “Do cwd sai nên config missing” | Hypothesis | Cần kiểm tra resolved target và tồn tại. |
| “PID 1 chứng minh đang là host init” | Sai khi có namespace | Phải có namespace context. |
| “USER=root nên có quyền mọi nơi” | Không đáng tin | Biến environment và quyền OS khác nhau. |

### 19.5. Chú ý lỗi TOCTOU

Một file `-e` ở lần kiểm tra chưa chắc còn tồn tại khi lệnh thật mở nó. Khi filesystem có concurrent writers/symlinks, dùng file descriptors và API với access policy phù hợp; chỉ chụp `ls -l` rồi kết luận vĩnh viễn là không đủ.

## 20. Ma trận chẩn đoán: triệu chứng và bằng chứng cần có

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng tối thiểu | Không nên làm |
|---|---|---|---|
| `No such file or directory` khi mở relative path | CWD khác, file không có, case khác | CWD của child, resolved target, filesystem view | Gán HOME ngẫu nhiên. |
| `Permission denied` khi đọc file | Effective UID/GID, ACL hoặc directory traverse | Effective creds, file & parent dir permissions, policy | `chmod 777`. |
| `Permission denied` khi chạy script | Executable bit, interpreter, mount policy | Exact executable, shebang bytes, file mode, mount | Chạy sudo ngay. |
| `command not found` | PATH/tool không cài | Exact PATH allowlist, command resolution, executable | Source toàn bộ shell profile. |
| `Wrong config loaded` | CWD, HOME, env config precedence | Source file thực, cwd, app config priority | Copy config/secret thật vào lab. |
| Python import fail trong cron | Interpreter/venv khác | `sys.executable`, runtime, module paths | Thêm mọi PYTHONPATH của dev. |
| Node đọc nhầm `./data.json` | `process.cwd()` khác module dir | `process.cwd()`, `__dirname`/module URL | Đổi cwd global giữa requests. |
| Java service đọc nhầm file | `user.dir` và app working directory | Launcher cwd, `ProcessBuilder.directory`, explicit paths | Sửa `user.dir` giả định OS sẽ chdir. |
| Windows service lỗi UNC | Token/session/network auth | Service identity, mapped drives, UNC permissions | Dựa drive mapping của interactive user. |
| Docker exec thấy cwd khác app | Shell debug là process mới | App-internal cwd log, container process context | Tin `pwd` shell debug là app cwd. |
| PID trùng trong hai logs | PID namespaces/host/time khác | Namespace, host, start timestamp | Kill theo PID từ log cũ. |
| `ps` không tìm thấy PID | Process thoát nhanh, race, permission | Process handle/timeline, namespace | Kết luận process chưa bao giờ tồn tại. |
| `/proc/PID/cwd` không đọc được | Access policy/hidepid/namespace | Read error, uid, namespace/mount | Nâng quyền tùy tiện. |
| Tool ghi output sai thư mục | Relative output path | cwd tại lúc mở file, destination resolution | Di chuyển file đoán mò. |
| File có nhưng access fail | ACL/mount/lock/capabilities | Error code, security identity, access mode | Kết luận file không tồn tại. |

### 20.1. Chuẩn hóa phân loại lỗi trước khi sửa

Bốn nhóm thường độc lập:

1. **Launch failure:** Không tạo được process hoặc không tìm được interpreter.
2. **Path resolution failure:** Process chạy nhưng relative/absolute path không trỏ tới object mong đợi.
3. **Authorization/permissions failure:** Object tồn tại nhưng credentials/policy không cho access.
4. **Application-level failure:** Process mở đúng file nhưng parser/schema/encoding/cấu hình sai.

Cùng một message ở UI có thể được wrapper sinh ra cho nhiều nhóm; cần **error code gốc** của OS/runtime và stack context.

### 20.2. Quan sát trong process đích đáng tin hơn parent snapshot

Nếu launcher đã đưa `cwd=/srv/app` nhưng child startup code tự `chdir('/tmp')`, chỉ ghi cấu hình parent sẽ bỏ sót lỗi. Instrument ngay trước `open`/`readFile`/`FileInputStream` hoặc thao tác tương ứng; đừng log data/credentials không cần thiết.

### 20.3. Một bản ghi tối thiểu để báo cáo

~~~text
timestamp: 2026-12-04T00:00:00Z (minh họa)
scope: test-runner / approved namespace
process: id=observed-pid, parent-id=observed-ppid
executable: verified absolute path and version
cwd: normalized path / approved path root (redacted if sensitive)
file requested: relative name; resolved target (redacted)
security: effective uid/gid or Windows identity category
operation: open-read
result: EACCES / ENOENT / exit-code (actual observed value)
cleanup: owned temporary resources only
~~~

**Không phát minh giá trị đo** để lấp khoảng trống: nếu không đọc được process CWD hay identity, ghi `unavailable` với nguyên nhân/permission thay vì suy đoán.

## 21. Lab 1 — CWD khác thư mục chứa script như thế nào?

**Mục tiêu:** Tạo đúng một directory thử nghiệm và một file marker giả; đọc nó từ child có CWD được chọn, rồi xác minh parent không thay CWD. Chỉ dùng file lab do chính đoạn script tạo.

### 21.1. Script POSIX sh với mktemp phổ biến

Lưu dưới một tên mới trong thư mục bạn sở hữu, chẳng hạn `cwd-lab.sh`, rồi gọi qua `sh cwd-lab.sh`:

~~~sh
#!/bin/sh
(
    set -eu
    scratch=$(mktemp -d) || exit 1

    cleanup() {
        # Chỉ xóa đúng marker và directory mới tạo.
        rm -f "$scratch/marker.txt"
        rmdir "$scratch"
    }
    trap cleanup 0

    printf 'hello-from-fixture\n' > "$scratch/marker.txt"

    printf 'parent-cwd='; pwd -P
    printf 'script-arg0=[%s]\n' "$0"

    (
        cd "$scratch" || exit 1
        printf 'child-cwd='; pwd -P
        printf 'child-reads='
        cat './marker.txt'
    )

    printf 'parent-cwd-after='; pwd -P
)
~~~

`mktemp -d` được GNU/BSD/BusyBox hỗ trợ rộng rãi nhưng không thuộc mọi POSIX base installations; nếu thiếu, dùng API tạo thư mục tạm an toàn của nền tảng. `scratch` được tạo mới; `cleanup` chỉ xóa `marker.txt` trong directory do lab sở hữu rồi `rmdir` chính directory đó. Không dùng `rm -rf "$HOME"` hoặc glob xóa rộng.

### 21.2. Kết quả kỳ vọng

~~~text
parent-cwd=<thư mục bạn đang chạy>
script-arg0=[cwd-lab.sh hoặc path đã dùng]
child-cwd=<thư mục tạm ngẫu nhiên>
child-reads=hello-from-fixture
parent-cwd-after=<thư mục bạn đang chạy>
~~~

Mỗi máy có path và cách gọi `$0` khác nhau. Cần kiểm tra **hai dòng parent-cwd trùng nhau**, còn child-cwd khác và child đọc đúng marker.

### 21.3. Phân tích

- Nội dung script được shell đọc từ path của script, nhưng CWD ban đầu đến từ caller.
- `cd` trong subshell thay CWD của subshell, không phải caller.
- `./marker.txt` bên trong subshell trỏ về directory tạm nhờ CWD mới.
- File marker không tự được tìm theo path của script hay theo HOME.
- `trap cleanup 0` được đăng ký trong subshell sở hữu dữ liệu, tránh để file rác sau khi kết thúc bình thường.
- Nếu process bị SIGKILL/OS crash, trap không chạy; cleanup thủ công chỉ được thực hiện sau khi xác minh đúng directory của lab.

### 21.4. Câu hỏi mở rộng

1. Nếu bỏ `cd "$scratch"`, child đọc `./marker.txt` ở đâu? **Tại CWD kế thừa từ parent**, không phải scratch.
2. Nếu đổi `cat ./marker.txt` thành `cat "$scratch/marker.txt"`, có còn phụ thuộc CWD không? **Không đối với path marker này**, vì được cấp absolute path.
3. Nếu hai lần chạy đồng thời, tên marker có đụng nhau không? **Không thông thường**, vì mỗi `mktemp -d` tạo directory riêng.
4. Tại sao không dùng directory cố định `/tmp/cwd-lab`? Dễ va chạm, nhầm quyền hoặc xóa nhầm dữ liệu người khác.

## 22. Lab 2 — So PID, effective user và CWD của shell cha/con

**Mục tiêu:** Quan sát rằng child shell có PID riêng, kế thừa CWD ban đầu và thông thường chạy cùng UID/EUID, nhưng CWD có thể tự đổi. Không sửa file và không cần quyền admin.

### 22.1. Chạy trong Unix shell có /bin/sh

~~~sh
printf 'parent-pid=%s\n' "$$"
printf 'parent-cwd='; pwd -P
printf 'parent-effective-uid='; id -u

/bin/sh -c '
    printf "child-shell-pid=%s\n" "$$"
    printf "child-before-cwd="; pwd -P
    printf "child-effective-uid="; id -u
    cd / || exit 1
    printf "child-after-cwd="; pwd -P
'

printf 'parent-after-cwd='; pwd -P
~~~

Trên Unix thông thường, root directory `/` tồn tại. Trên Windows native CMD/PowerShell lệnh này không áp dụng nếu không có Unix shell environment.

### 22.2. Những kết quả cần xác minh

- `parent-pid` và `child-shell-pid` là hai số khác nếu child shell được tạo đúng.
- `child-before-cwd` thường trùng `parent-cwd` do inheritance.
- `child-after-cwd` là `/` vì child đã `cd /`.
- `parent-after-cwd` vẫn bằng `parent-cwd`.
- `parent-effective-uid` và `child-effective-uid` thường bằng nhau khi không dùng privilege-changing launcher.
- Nếu PID namespace, account map hoặc shell implementation khác, cần ghi lại bối cảnh thay vì ép kết quả đúng với một giá trị số nhất định.

### 22.3. Thử nhận diện lệnh dùng shell con

Đối chiếu `/bin/sh -c` với `. ./file` (source) ở mức mô hình: cái đầu chạy child interpreter, cái sau thực thi code trong caller. Không tự source một file không tin cậy để đo; chỉ sử dụng file lab bạn tự viết nếu muốn thử thêm.

## 23. Lab 3 — Python tách rõ executable, source path, CWD và PID

**Mục tiêu:** Tạo một Python child trong directory tạm để tự in CWD và PID rồi đọc marker. So sánh với Python parent mà không dùng `shell=True` hoặc sửa `os.chdir()` của parent.

### 23.1. Script Python 3

~~~python
import os
import pathlib
import subprocess
import sys
import tempfile

child_code = """
import os
import pathlib
import sys
print("child-pid=" + str(os.getpid()))
print("child-ppid=" + str(os.getppid()))
print("child-cwd=" + os.getcwd())
print("child-interpreter=" + sys.executable)
print("marker=" + pathlib.Path("./marker.txt").read_text(
    encoding="utf-8"
).strip())
"""

with tempfile.TemporaryDirectory(prefix="diagnose-cwd-") as work:
    marker = pathlib.Path(work) / "marker.txt"
    marker.write_text("fixture-only", encoding="utf-8")

    parent_cwd = os.getcwd()
    parent_pid = os.getpid()

    result = subprocess.run(
        [sys.executable, "-c", child_code],
        cwd=work,
        env=os.environ.copy(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("parent-pid:", parent_pid)
    print("parent-cwd:", parent_cwd)
    print(result.stdout, end="")
    print("child-exit:", result.returncode)

    assert result.returncode == 0, result.stderr
    assert "marker=fixture-only" in result.stdout
    assert os.getcwd() == parent_cwd
~~~

`tempfile.TemporaryDirectory` quản lý thư mục mới và cleanup; script chỉ ghi marker của chính lab. `sys.executable` tránh việc tìm một interpreter khác qua PATH. `env=os.environ.copy()` chủ ý giữ environment của parent để **chỉ cô lập thay đổi CWD**, không phải bài test minimal environment. Không in raw environment.

### 23.2. Kết quả và bẫy thường gặp

Kỳ vọng `child-cwd` bằng path của directory tạm, `child-interpreter` là Python executable; PID child khác parent. `child-ppid` thường là PID parent nhưng có thể khác trong hoàn cảnh reparenting/launcher đặc biệt. Nếu `marker.txt` bị mở theo directory chứa source hoặc Python binary, lab sẽ thất bại — đó chính là điều cần phân biệt.

### 23.3. Thử thay đổi một yếu tố

Chỉ trong bản sao lab:

1. Bỏ `cwd=work` khỏi `subprocess.run`. Child sẽ kế thừa CWD của parent và thường không đọc thấy `./marker.txt` — trừ khi parent trùng directory fixture một cách tình cờ.
2. Khôi phục `cwd=work` nhưng đổi input thành absolute path `str(marker)`. Child có thể đọc marker độc lập với CWD.
3. Giữ `cwd=work` và in `__file__` trong child `-c`. Vì code đến từ `-c`, `__file__` thường không có, chứng minh script-file path không phải điều kiện của process.

Khi thay đổi lab, không dùng đường dẫn data thật hoặc child có quyền đặc biệt.

## 24. Lab 4 — PowerShell khởi chạy child với WorkingDirectory riêng

**Mục tiêu:** Quan sát `Get-Location`, CWD filesystem của PowerShell parent, PID parent, và child PowerShell có WorkingDirectory đã cấp. Lab Windows/PowerShell 5.1 hoặc 7, đồng thời có thể áp dụng ở PowerShell 7 Unix nếu process path truy vấn được.

### 24.1. Đọc trạng thái parent trước

~~~powershell
Write-Output ('provider-location=' + (Get-Location).Path)
Write-Output ('filesystem-cwd=' + [Environment]::CurrentDirectory)
Write-Output ('parent-pid=' + $PID)
~~~

### 24.2. Dùng .NET ProcessStartInfo, không thay environment/cwd parent

~~~powershell
$exe = (Get-Process -Id $PID).Path
if (-not $exe -or -not (Test-Path -LiteralPath $exe)) {
    throw 'Cannot locate current PowerShell executable'
}

$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'cwd-child-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($dir) | Out-Null

try {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = '-NoProfile -Command "[Console]::WriteLine([Environment]::CurrentDirectory)"'
    $psi.WorkingDirectory = $dir
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $false

    $child = [System.Diagnostics.Process]::Start($psi)
    try {
        $out = $child.StandardOutput.ReadToEnd().Trim()
        $child.WaitForExit()
        Write-Output ('child-cwd=' + $out)
        Write-Output ('child-exit=' + $child.ExitCode)
    }
    finally {
        $child.Dispose()
    }
}
finally {
    [IO.Directory]::Delete($dir)
}
~~~

Lab chỉ tạo/xóa một directory tạm mới; `-NoProfile` tránh nạp PowerShell profile. Process child chỉ in một dòng ngắn nên đọc stdout đồng bộ là đủ trong lab; chương trình thật có output lớn hoặc cả stdout/stderr redirect cần readers song song, timeout và lifecycle phù hợp.

### 24.3. Những điều cần hiểu nếu kết quả khác kỳ vọng

- `$exe` có thể không đọc được do host/permission; lab báo rõ thay vì đoán.
- Process khởi tạo có thể làm thay đổi CWD trong startup scripts/runtime; giá trị **đo trong child** mới là bằng chứng tại thời điểm lệnh thực thi.
- `UseShellExecute=false` yêu cầu process creation trực tiếp; không tạo thêm cmd/PowerShell parsing layer chỉ để chạy command.
- `-NoProfile` không phải sandbox và không thay đổi effective token/OS permission.
- Trên Windows, identity của child thường kế thừa process token theo API và policy; nếu dùng credentials/elevation đặc biệt phải ghi bối cảnh riêng.
- Cleanup có thể fail nếu directory còn đang được process sử dụng; điều tra trước khi tự xóa bằng lệnh recursive.

## 25. Case study — Terminal chạy được nhưng CI báo thiếu file

### 25.1. Hiện tượng

Script giả `scripts/report.sh` đọc `./config/report.yml`. Trên máy phát triển job PASS, trong CI job báo `ENOENT`. Có người đề xuất `chmod -R 777` workspace.

**Chưa có bằng chứng lỗi quyền.** `ENOENT` thường nói path không giải quyết tới object tồn tại, còn `EACCES` phản ánh permission ở một tầng khác; wrapper có thể che mã lỗi gốc.

### 25.2. Bảng đối chứng minh họa

| Trường | Terminal | CI runner |
|---|---|---|
| Executable | `/usr/bin/sh` | `/bin/sh` |
| CWD lúc mở file | `/work/project` | `/work/project/build` |
| Script path | `/work/project/scripts/report.sh` | Cùng script path |
| File config | `/work/project/config/report.yml` | Cùng file config |
| Relative read | `./config/report.yml` | `./config/report.yml` |
| Process user | Developer | CI runner |
| Kết quả | PASS | `ENOENT` |

Các đường dẫn và kết quả là **dữ liệu tình huống giả định**, không phải phép đo ở một hệ thống cụ thể.

### 25.3. Nguyên nhân đã có bằng chứng

~~~text
Terminal:
  /work/project + ./config/report.yml
  -> /work/project/config/report.yml        (có file)

CI:
  /work/project/build + ./config/report.yml
  -> /work/project/build/config/report.yml  (không có file)
~~~

Trong case này, khác biệt quyết định là **CWD của process mở file**, không phải thư mục chứa script hoặc quyền người chạy. `chmod` không làm path trỏ đúng.

### 25.4. Hai phương án sửa hợp đồng

**A — CWD là input được công bố:** Cấu hình CI step chạy ở project root đúng thông qua API runner; phù hợp CLI có hợp đồng “mọi path tương đối dựa trên workspace”.

**B — Config path được truyền tường minh:** Caller truyền `--config /approved/project/config/report.yml` hoặc đường lấy từ workspace variable được CI hỗ trợ; phù hợp service và scripts có thể gọi từ nhiều CWD.

### 25.5. Xác minh sau khi sửa

1. Interpreter/executable/version có đúng không?
2. Effective UID/GID/token của CI có quyền đọc file và traverse parent directories không?
3. Config file có cùng filesystem view/mount không?
4. Exit code, output schema và output destination có đúng không?
5. Có đọc nhầm file khác cùng tên ở directory khác không?

Nếu sau khi sửa CWD xuất hiện `EACCES`, đó là **nhóm lỗi mới** cần xử lý quyền tối thiểu, không phải lý do nới quyền từ đầu.

### 25.6. Smoke test read-only

~~~sh
#!/bin/sh
set -u
printf 'cwd='; pwd -P
printf 'pid=%s\n' "$$"
printf 'euid='; id -u
if [ -r './config/report.yml' ]; then
    printf 'config-readable=yes\n'
else
    printf 'config-readable=no-or-missing\n'
fi
~~~

`[ -r ... ]` là phép kiểm tra ở một thời điểm, không bảo đảm việc mở file sau đó thành công nếu có race/ACL hoặc context khác. Script không in nội dung config. Log path/identity trong CI chỉ lưu ở nơi được phép.

### 25.7. Bài học từ sự cố

Ghi lại giả thuyết đã loại trừ, thay đổi cấu hình tối thiểu và tạo regression test. Đừng sửa đồng thời CWD, PATH, user và permissions: job có thể xanh nhưng không biết nguyên nhân và dễ tái phát.

## 26. Những tình huống chẩn đoán nhanh thường gặp

### 26.1. “pwd trong terminal đúng mà app báo sai thư mục”

Đã đo CWD của terminal, không phải application. Instrument `os.getcwd()`/`process.cwd()` hoặc API phù hợp **ngay trong process đích** trước thao tác mở file.

### 26.2. “Script nằm cạnh config nhưng ./config không tìm thấy”

Thư mục chứa script khác CWD. Chọn config path explicit hoặc xác định CWD-based contract rõ ràng.

### 26.3. “PWD=/srv/app nhưng pwd -P là /mnt/releases/42”

Logical path có symlink. Ghi cả logical và physical path; chưa chắc là hai thư mục khác nhau.

### 26.4. “PWD environment đúng nhưng OS-derived cwd khác”

Environment key có thể stale/override. Ưu tiên OS CWD API và xem process đã đổi cwd khi nào.

### 26.5. “Sau khi source file, pwd thay đổi”

Source chạy ngay trong shell hiện tại; nội dung có thể `cd`. Không source file không tin cậy; tách data khỏi shell code.

### 26.6. “cd trong script không đổi directory terminal”

Script chạy trong child shell, không đổi CWD parent. Đây thường là **hành vi đúng**, không phải lỗi.

### 26.7. “$$ trong subshell bằng PID parent”

Special parameter `$$` có semantics riêng trong subshell. Dùng process handle/OS API nếu cần PID child thực.

### 26.8. “PPID khác process đã launch ban đầu”

Parent đã thoát/reparent hoặc quan sát nhầm PID namespace. Thu thập process tree đúng thời điểm.

### 26.9. “PID trùng nhau ở hai containers”

PID namespace có thể khác. Đối chiếu host, container namespace và start timestamp.

### 26.10. “ps -p PID không thấy process vừa log”

Process có thể kết thúc rất nhanh hoặc namespace/permission khác. Không kết luận process chưa bao giờ chạy.

### 26.11. “/proc/PID/cwd báo permission denied”

Nguyên nhân có thể là UID, ptrace policy, proc mount `hidepid` hoặc namespace. Ghi rõ access bị hạn chế; không tự nâng quyền.

### 26.12. “readlink /proc/self/cwd không cho cwd app”

`self` là process đang đọc symlink. Truy vấn PID ứng dụng hoặc instrument chính app, không suy từ shell debug.

### 26.13. “/proc/PID/exe hiện (deleted)”

Executable file có thể đã bị thay/xóa sau launch trong khi process còn chạy. Cần xét deployment/version, không kết luận process biến mất.

### 26.14. “Cùng username nhưng permissions khác”

Effective IDs, supplementary groups, ACL, capabilities, mount/sandbox policy có thể khác. So security context trong process đích.

### 26.15. “id -u khác biến USER”

`$USER` chỉ là environment. Dùng identity API, không tin environment là nguồn xác thực quyền.

### 26.16. “File có mode r-- nhưng không đọc được”

Thiếu search permission trên thư mục cha, ACL, mount policy hoặc file lock. Kiểm tra toàn đường đi và error code thật.

### 26.17. “sudo làm lệnh chạy được nên fix bằng sudo”

Nâng quyền che nguyên nhân và tạo rủi ro. Tìm quyền tối thiểu cần thiết; không đổi privilege policy chỉ để làm lab xanh.

### 26.18. “Get-Location khác Environment.CurrentDirectory”

PowerShell provider location không nhất thiết là filesystem CWD của process. Xác định native program hay cmdlet đang dùng giá trị nào.

## 27. Câu hỏi tự kiểm tra

1. CWD của process là gì và có phải biến `PWD` không?
2. Vì sao cùng `./config.yml` trỏ tới file khác khi CWD khác?
3. CWD có tự bằng thư mục chứa script không?
4. `$0` trong shell có bảo đảm là absolute/canonical script path không?
5. `pwd -L` và `pwd -P` khác nhau thế nào?
6. Vì sao `PWD` có thể khác CWD thật theo OS?
7. `cd` trong subshell có thay CWD terminal cha không?
8. Khi source file với `. file`, một lệnh `cd` trong file ảnh hưởng đến ai?
9. PID và effective UID có thể cùng một con số nhưng có cùng ý nghĩa không?
10. PPID có chứng minh lịch sử tạo process sau khi parent đã thoát không?
11. Vì sao `$$` không bảo đảm luôn là OS PID riêng của một subshell?
12. PID trong hai containers khác nhau có thể trùng không?
13. Tại sao cần start time/namespace khi đối chiếu PID cũ?
14. `id -u` và `whoami` cung cấp thông tin gì?
15. `$USER` có phải authoritative effective UID không?
16. Một file có read permission nhưng process vẫn báo permission denied vì sao?
17. `ls -l` có cho biết đầy đủ access token/credentials của process không?
18. User root trong container có luôn là root trên host không?
19. `/proc/PID/cwd` thuộc OS nào và có trên mọi Unix không?
20. `readlink /proc/self/cwd` quan sát CWD của process nào?
21. `/proc/PID/exe` có phải đường working directory không?
22. Vì sao `/proc/PID/cwd` có thể biến mất hoặc không đọc được?
23. Tại sao `ps` output không luôn đủ nhận diện executable thật?
24. Trên macOS, có nên bắt buộc dùng Linux `/proc` không?
25. `Get-Location` của PowerShell khác `[Environment]::CurrentDirectory` thế nào?
26. `$PWD` PowerShell có kiểu giống `$PWD` POSIX shell không?
27. `$PID` PowerShell cho bạn thông tin nào?
28. `Get-Process.Path` có phải CWD không?
29. Vì sao Windows service có thể không dùng được mapped drive của user tương tác?
30. `subprocess.run(cwd=...)` trong Python thay CWD của parent không?
31. `os.getcwd()` và `sys.executable` trong Python mô tả cùng thứ không?
32. Vì sao `__file__` có thể không có trong Python `-c`?
33. `process.cwd()` và `__dirname` của Node.js có giống nhau không?
34. Vì sao `process.chdir()` không thích hợp nếu một web server nhận nhiều requests đồng thời?
35. Java `System.getProperty("user.dir")` có phải thư mục chứa JAR không?
36. `ProcessBuilder.directory()` chỉ định CWD của process nào?
37. Cùng path string trên host và container có chắc cùng file không?
38. Vì sao debug bằng `docker exec pwd` có thể gây kết luận sai về CWD ứng dụng?
39. Với lỗi `ENOENT`, cần ưu tiên đo những gì trước khi sửa permission?
40. Với lỗi `EACCES`, cần phân biệt những tầng permission nào?
41. Khi output path tương đối bị ghi nhầm, cần chụp CWD vào thời điểm nào?
42. `chmod 777` có phải bước chẩn đoán được khuyến nghị không?
43. Khi CI khác terminal, vì sao cần so cả executable identity và user identity?
44. Một lệnh `ps -ef` hay `env` có thể lộ gì?
45. Tại sao một lời gọi `pwd` sau khi job kết thúc không chứng minh CWD lúc lỗi?
46. File bị rename/unlink khi đang có process dùng có thể ảnh hưởng kết quả `getcwd` ra sao?
47. Nếu test sửa CWD, PATH và account cùng lượt thì thiếu bằng chứng gì?
48. Nhóm lỗi cần tách thành những lớp nào?
49. Một test PASS trên child có CWD đúng có chứng minh child đã đọc đúng file không?
50. Những trường tối thiểu nào nên nằm trong một record chẩn đoán không lộ secrets?


### 26.19. “Get-Process Path được xem là process CWD”

`Path` là executable path khi có, không phải working directory. Instrument bên trong process hoặc dùng OS-specific API phù hợp.

### 26.20. “Service account không đọc được mapped drive”

Mapped drive/credentials có thể thuộc logon session khác. Dùng UNC paths và cấu hình network access cho service identity theo chính sách.

### 26.21. “PowerShell $PID trùng một user ID”

Trùng số chỉ là tình cờ; PID và security identity có kiểu và namespace khác nhau.

### 26.22. “docker exec pwd khác application”

`exec` tạo process debug mới; application có thể đã đổi cwd. Đo trực tiếp trong app thay vì tin shell debug.

### 26.23. “Container root nhưng bind mount vẫn deny”

Rootless mode, user namespace mapping, ACL host, capabilities hoặc mount flags giới hạn quyền; UID 0 trong container không luôn là host root.

### 26.24. “Java user.dir đúng nhưng native library mở file sai”

Runtime có thể dùng cached property, OS cwd hoặc explicit base path. Instrument đúng API ở thời điểm mở file; truyền path tuyệt đối nếu cần.

### 26.25. “Node import và fs.readFile('./x') tìm ở hai nơi”

Module `__dirname` hoặc `import.meta.url` khác `process.cwd()`. Chọn module-relative hay CWD-relative rõ ràng.

### 26.26. “Python __file__ không tồn tại khi python -c”

`__file__` không có trong mọi execution modes; dùng `os.getcwd()` cho CWD, `sys.executable` cho interpreter.

### 26.27. “PATH trong shell debug khác binary application dùng”

Service/CI có PATH riêng, alias/functions khác. Xác minh executable thực từ application và launcher config.

### 26.28. “ENOENT dù script executable file tồn tại”

Interpreter trong shebang, dynamic loader hoặc shared library có thể thiếu. Kiểm tra launch error chain, không chỉ đường script.

### 26.29. “File lúc có lúc mất khi retry”

Có thể race, async setup, mount readiness hoặc working directory thay đổi. Ghi timeline/error code thay vì chỉ tăng `sleep` tùy tiện.

### 26.30. “Đã sửa cwd nhưng output ghi sai nơi”

App có output config, environment override hoặc tự đổi cwd. Đo resolved output destination **ngay lúc tạo file**.

### 26.31. “Log username và path gây lộ metadata”

Usernames, đường dẫn nội bộ hoặc process command line có thể nhạy cảm. Chỉ log fields cần thiết, redact và giới hạn quyền xem.

### 26.32. “Dùng chmod 777 để sửa permission denied”

Mở quyền quá rộng, có thể vi phạm policy. Cấp quyền tối thiểu vào đúng object/account sau khi xác định nguyên nhân.

### 26.33. “Lấy PID log hôm qua rồi kill”

PID có thể đã tái sử dụng. Không điều khiển process từ ID cũ; dùng handle/current process identity và authorization.

### 26.34. “Thay cwd global trong server để xử lý một request”

Trong server multi-request/multithread, đổi CWD toàn process có thể làm request khác đọc nhầm file. Dùng absolute paths hoặc `cwd` cho child cụ thể.

### 26.35. “macOS không có Linux /proc”

Procfs Linux không thuộc POSIX. Dùng tools/API theo macOS/BSD và ghi platform support.

### 26.36. “Sửa CWD, PATH và user cùng lúc thì job xanh”

Không xác định được nguyên nhân; cần test từng yếu tố, so bằng chứng và thêm regression test.

### 26.37. “Cùng file path string nhưng container đọc nội dung khác”

Hai mount namespaces hoặc volume mappings khác nhau có thể khiến cùng string trỏ file khác. Kiểm tra container mount/volume context, không suy từ text path.

### 26.38. “Process có UID đúng nhưng vẫn bị AppArmor/SELinux deny”

Mandatory access controls hoặc security policy có thể cấm thao tác dù Unix permission bits cho phép. Dùng audit/error records được quyền xem và điều chỉnh policy theo quy trình, không tắt toàn bộ bảo vệ.

### 26.39. “Không thấy chmod error thì file chắc chắn đọc được”

Mode bits không là tất cả: ACL, directory traversals, mount options và race còn ảnh hưởng. Thử actual operation trong đúng process identity bằng dữ liệu test, không nới quyền sản xuất.

### 26.40. “Người dùng yêu cầu ảnh chụp mọi process/env để debug”

Có thể lộ command-line tokens hoặc credentials của người khác. Chỉ lấy process của workflow được phép, metadata đã redact và thời điểm cần thiết; không dump toàn hệ thống.

## 28. Đáp án gợi ý

1. CWD là trạng thái working directory của process do OS quản lý; `PWD` chỉ là biến shell/environment có thể không khớp.
2. Relative paths được resolve từ CWD, nên cùng chuỗi tạo absolute path khác.
3. Không; CWD do launcher/parent cấp hoặc process thay đổi, còn script path là vị trí file source.
4. Không; `$0` thường phản ánh cách gọi script, có thể tương đối/symlink/khác trong source.
5. `-L` ưu tiên logical path còn `-P` xử lý physical directory qua symlinks.
6. Biến có thể stale, bị override hoặc giữ logical alias của symlink.
7. Không; `cd` thay CWD của subshell/process con.
8. Shell hiện tại đang source file, có thể đổi CWD của caller.
9. Không; PID định danh process, effective UID biểu thị user credentials.
10. Không; orphan reparenting hoặc namespace làm PPID hiện tại khác creator cũ.
11. Vì POSIX shell có semantics cho special parameter trong subshell, không nhất thiết phản ánh OS child PID.
12. Có; PID scoped theo namespace/host/thời điểm.
13. Tránh nhầm process khác do PID reuse/namespace và bảo đảm đúng thời điểm.
14. `id -u` cho effective UID; `whoami` thường ánh xạ effective user tới name.
15. Không; biến environment không phải API chứng minh OS credentials.
16. Thiếu directory search permission, ACL/mount policy/capabilities hoặc access mode khác.
17. Không; đó là metadata file, không phản ánh đủ process identity/token hay mọi policy.
18. Không; user namespace/rootless policies có thể giới hạn root bên trong.
19. Linux procfs; không portable POSIX và không có mặc định trên macOS.
20. CWD của chính process `readlink` đang đọc `self`, thường kế thừa CWD parent.
21. Không; `exe` thường chỉ executable file, còn `cwd` là working directory.
22. Process có thể thoát, permissions/proc policy chặn, hoặc khác namespace.
23. Có thể bị truncate/đổi name, không thể hiện full executable path và launcher chain.
24. Không; dùng APIs/công cụ macOS/BSD phù hợp và được cấp quyền.
25. `Get-Location` theo PowerShell provider; `Environment.CurrentDirectory` theo OS filesystem CWD.
26. Không; PowerShell `$PWD` là `PathInfo`, shell POSIX `PWD` thường là string variable.
27. PID của chính PowerShell process, không phải UID/token.
28. Không; khi có, `Path` là executable path.
29. Mapped drive/credentials có thể thuộc logon session khác; service identity không có mapping/quyền tương ứng.
30. Không; `cwd=` cấp CWD ban đầu cho child.
31. Không; `getcwd()` là working directory, `sys.executable` là Python interpreter executable.
32. `-c` thực thi source string chứ không có một script file được loader mở theo cách thông thường.
33. Không; `__dirname` là module directory trong CommonJS, `process.cwd()` là CWD toàn process.
34. Nó thay process-global cwd, có thể ảnh hưởng các requests chạy đồng thời.
35. Không; `user.dir` là JVM working-directory property theo startup/runtime.
36. Process con do `ProcessBuilder` tạo, không phải JVM parent.
37. Không; mount namespace/volumes/image filesystem mapping có thể khác.
38. Debug shell là process mới, không nhất thiết có CWD sau khi application đã `chdir`.
39. Đo CWD của process lỗi, path đã resolve, filesystem view/mount và liệu file tồn tại tại thời điểm đó.
40. Effective credentials, supplementary groups, ACL, directory traversal, mount/sandbox/mandatory policy, access mode.
41. Ngay trước thao tác tạo/mở output của **process thực thi**, không chỉ khi launcher startup.
42. Không; mở quyền quá rộng và có thể che nguyên nhân, vi phạm chính sách.
43. PATH/interpreter/venv có thể khác; quyền user/service account cũng khác độc lập với CWD.
44. Raw environment/argv có thể chứa tokens, secrets, đường dẫn/username nhạy cảm.
45. Process có thể đã `cd`, thoát hoặc được thay bằng process mới; snapshot sau lỗi không phản ánh quá khứ.
46. `getcwd`/`pwd` có thể lỗi hoặc OS diagnostic hiển thị path đã deleted; cần xét filesystem state và handles.
47. Không biết thay đổi nào đã chữa lỗi, không có quan hệ nhân–quả độc lập cho từng yếu tố.
48. Launch, path resolution, authorization/permission và lỗi nghiệp vụ/parse/I/O của ứng dụng.
49. Không; app có thể dùng absolute path/config khác hoặc tự đổi CWD sau đó; kiểm tra file thực được mở và output.
50. Timestamp/context, process/parent identity, effective user/token, CWD, executable/version, intended path, actual error code, kết quả validation — có redact dữ liệu nhạy cảm.

**Tự chấm:** Nếu trả lời chỉ dựa trên `$PWD`, `$USER`, `$SHELL` hoặc một lệnh `ps` của terminal khác, hãy xem lại khái niệm **process đích và thời điểm quan sát**. Đáp án tốt phải chỉ ra **đối tượng đang được đo**, nguồn metadata và giới hạn của phép đo.

## 29. Checklist trước khi kết luận nguyên nhân

| Câu hỏi chẩn đoán | Kiểm tra cần làm |
|---|---|
| **Tôi đang đo đúng process chưa?** | Xác định PID/handle, host/container/namespace và start time. |
| **Quan sát đúng thời điểm chưa?** | Log ngay trước thao tác file/command lỗi; tránh snapshot sau khi đã đổi CWD. |
| **Ai đã tạo process?** | Xem parent/launcher, CI runner, service hoặc container config. |
| **CWD ở thời điểm cần biết?** | Dùng OS CWD API hoặc `pwd -P` trong đúng process; ghi logical nếu cần. |
| **PWD có đáng tin không?** | Đối chiếu `$PWD` với OS-derived CWD; xét symlink/stale variable. |
| **Đường dẫn là relative hay absolute?** | Resolve dưới base path rõ và không tự đổi semantics. |
| **Script path có bị nhầm CWD không?** | Phân biệt `$0`, `__file__`, `__dirname`, module URL và CWD. |
| **Process đã tự chdir sau startup?** | Instrument tại điểm mở file, không chỉ cấu hình của launcher. |
| **Có symlink/mount không?** | Ghi logical/physical path, container mounts và filesystem view. |
| **File có thực sự tồn tại đúng path?** | Kiểm tra trong cùng namespace, user và thời điểm; hiểu race conditions. |
| **Đã đo effective credentials chưa?** | Unix `id`/`geteuid`; Windows token/identity đúng host. |
| **Directory cha có quyền traverse?** | Kiểm tra search/execute permissions, ACL, mount và policy. |
| **Lỗi có mã OS cụ thể không?** | Phân biệt `ENOENT`, `EACCES`, loader/launch error và app error. |
| **Tên process có đủ không?** | Kiểm tra executable thực, version và interpreter path. |
| **PATH của process đích có đúng?** | Không suy từ interactive terminal; kiểm tra runner/service environment. |
| **Có nhầm UID với PID không?** | Ghi rõ field names; không chỉ in số. |
| **PPID còn là parent ban đầu không?** | Xem reparenting/namespace/timeline. |
| **PID có thể bị tái sử dụng không?** | Gắn start time/handle, không dùng PID từ log cũ để can thiệp. |
| **/proc có được hỗ trợ không?** | Linux-only, mount/policy có thể chặn; có fallback đúng OS. |
| **PowerShell location có là filesystem CWD không?** | So `Get-Location` với `Environment.CurrentDirectory`. |
| **Service identity có drive mapping/network access không?** | Xác minh UNC/credentials/session policy; không dựa user console. |
| **Container root có mapping ra host root không?** | Xem user namespace, capabilities, mount ACL. |
| **Child nhận CWD do parent cấp hay khác?** | Kiểm tra `cwd=`, `WorkingDirectory`, `ProcessBuilder.directory()`. |
| **Có đang đổi CWD toàn process trong server không?** | Ưu tiên absolute path/child cwd riêng. |
| **Có external tools cần quyền hoặc PATH riêng?** | Xác minh từng child trong process chain. |
| **Có files/commands chỉ được đọc?** | Dùng test read-only hoặc fixtures; không thử ghi/xóa production để đo. |
| **Có log dữ liệu nhạy cảm không?** | Redact paths, names và tránh raw argv/environment. |
| **Đã đổi nhiều biến cùng lúc chưa?** | Nếu có, khôi phục và thử A/B từng yếu tố an toàn. |
| **Có regression test tái hiện?** | Chạy cùng CWD, identity, executable và fixture đã công bố. |
| **Đã ghi lại những điều chưa biết?** | Ghi `unavailable`, permission hạn chế và giả thuyết còn mở. |

### 29.1. Mẫu kiểm tra Unix read-only, không dump secrets

~~~sh
#!/bin/sh
printf 'cwd-physical='; pwd -P
printf 'pid=%s\n' "$$"
printf 'uid='; id -u
printf 'gid='; id -g
printf 'shell-executable-lookup='; command -v sh
~~~

Đây là **mẫu đo trong shell mà nó chạy**, không phải phép quan sát mọi child của ứng dụng. Trên hệ không có `id` hay `ps`, chọn API target. Nếu dùng trong CI, giới hạn quyền xem log vì path/user metadata có thể nhạy cảm.

### 29.2. Mẫu thông tin để gửi người phụ trách vận hành

~~~text
Incident: <identifier đã duyệt>
Time and timezone: <observed>
Execution context: <host/container/namespace, redacted>
Launch mechanism: <interactive/cron/service/CI/application>
Actual executable: <verified path and version, sanitized>
Actual process identity: <pid/starttime, effective user/group/token>
Working directory: <logical and physical if available>
Requested file: <relative path and sanitized resolved target>
OS error: <actual code/message>
Safe comparison: <baseline and one changed variable>
Hypothesis: <not yet proven / supported by tests>
Remediation: <smallest change with owner>
Regression check: <inputs, expected exit/output>
~~~

**Không gửi raw environment, full command line chứa token hoặc snapshot filesystem của người khác**. Nếu không thể đo một field vì permission/chính sách, ghi giới hạn đó.

### 29.3. Nguyên tắc remediation

1. **Sửa CWD** chỉ khi hợp đồng yêu cầu relative paths dựa vào đúng workspace.
2. **Sửa path** khi ứng dụng nên nhận config/output path explicit.
3. **Sửa user/ACL** chỉ khi đã xác minh object đúng và quyền tối thiểu cần thiết.
4. **Sửa executable/PATH** khi chứng minh đang chạy nhầm tool/interpreter.
5. **Sửa container mount/namespace** khi file nhìn thấy khác host.
6. **Sửa application code** khi nó tự đổi global CWD hoặc dùng một base path sai.
7. **Không dùng** `chmod 777`, `sudo` tràn lan, source profile không tin cậy hoặc in secrets để “debug nhanh”.

## 30. Tài liệu tham khảo và giới hạn nền tảng

Các tài liệu chính thức dưới đây giúp xác minh API trên đúng hệ điều hành/runtime; chúng không chứng minh môi trường thực tế có cùng flags/version:

- [POSIX — pwd utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/pwd.html): `pwd -L`/`pwd -P` và logical/physical path.
- [POSIX — cd utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/cd.html): change directory và shell working directory behavior.
- [POSIX — getcwd()](https://pubs.opengroup.org/onlinepubs/9699919799/functions/getcwd.html): API lấy pathname current working directory.
- [POSIX — id utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/id.html): UID/GID và groups.
- [Linux man-pages — proc_pid_cwd(5)](https://man7.org/linux/man-pages/man5/proc_pid_cwd.5.html): Linux procfs cwd symlink và quyền truy cập.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html): Linux process metadata về UID/GID, PID/PPID.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespaces, PID và mount contexts.
- [Python Standard Library — os](https://docs.python.org/3/library/os.html): `getcwd`, `getpid`, `getppid`, UID/GID trên Unix.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `run(cwd=...)`, `Popen.pid`, `env` và lifecycle.
- [Node.js — process](https://nodejs.org/api/process.html): `process.cwd()`, `process.chdir()`, `pid`, `ppid`, `execPath`.
- [Node.js — child_process](https://nodejs.org/api/child_process.html): `spawn`/`spawnSync` với `cwd` và `env`.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `directory`, `environment` và child process.
- [Java SE — ProcessHandle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessHandle.html): PID, parent và lifecycle.
- [Microsoft Learn — Get-Location](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-location): PowerShell provider location.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): `-WorkingDirectory` và platform/version constraints.
- [Microsoft Learn — Environment.CurrentDirectory](https://learn.microsoft.com/en-us/dotnet/api/system.environment.currentdirectory): .NET process filesystem current directory.
- [Microsoft Learn — WindowsIdentity.GetCurrent](https://learn.microsoft.com/en-us/dotnet/api/system.security.principal.windowsidentity.getcurrent): Windows identity API.
- [Dockerfile reference — WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): image working directory.
- [Kubernetes documentation — securityContext](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): runtime user/group và security settings.

**Lưu ý:** Linux procfs, macOS/BSD tools, PowerShell 5.1/7, Node/Python/Java versions có API/options khác nhau. Nếu bài lab dùng `mktemp -d`, `ps -o` hoặc `Get-Process.Path`, cần xác minh khả năng của target; không khẳng định mọi Unix hoặc Windows đều hỗ trợ cùng cách đo.

## 31. Tổng kết

**So sánh thư mục làm việc và danh tính tiến trình** là một bước cốt lõi để phân biệt lỗi **đường dẫn, launcher, executable và quyền truy cập**. Cùng một script có thể cho hai kết quả khác nhau mà nội dung file không thay đổi, đơn giản vì process được tạo từ **CWD khác** hoặc chạy với **security identity khác**.

~~~text
           Có lỗi khi gọi command / đọc file
                         |
                         v
              Xác minh process đích
              PID + host/namespace/time
                         |
                         v
           Thu CWD ở đúng thời điểm mở file
                         |
             +-----------+-----------+
             |                       |
        Path không đúng          Path đúng
             |                       |
             v                       v
     Xem cwd, script path,   So credentials,
     symlink/mount/runner,   ACL, traverse, mount,
     relative vs absolute   access mode và policy
             |                       |
             +-----------+-----------+
                         |
                         v
          So executable + PATH + version
                         |
                         v
          Thử một thay đổi có kiểm soát
                         |
                         v
        Validate exit/output/hậu điều kiện
                         |
                         v
          Ghi regression test và kết luận
~~~

Hãy ghi nhớ các phân biệt chính:

- **CWD** là process state; `PWD` có thể stale hoặc logical, `HOME` là một nguồn cấu hình khác, còn thư mục chứa script/executable có thể nằm ở nơi hoàn toàn khác.
- **PID/PPID** diễn tả process và quan hệ parent ở một thời điểm/namespace; không phải danh tính người dùng, không là định danh toàn cục vĩnh viễn.
- **UID/EUID/GID hoặc Windows token** liên quan quyền thực thi; tên user trong environment hoặc owner của file chỉ là một phần thông tin.
- **Process cha và con** thường chia sẻ trạng thái ban đầu như CWD khi khởi chạy, nhưng mỗi process có thể đổi CWD riêng, nhận environment riêng hoặc được launcher cấp quyền khác.
- **PowerShell `Get-Location`**, .NET `CurrentDirectory`, Linux `/proc/PID/cwd`, Python `os.getcwd()`, Node `process.cwd()` và Java `user.dir` không phải những API thay thế hoàn toàn cho nhau; phải hiểu đối tượng và giới hạn của mỗi phép đo.
- **Container/service/CI** là context khác terminal: có thể khác mount namespace, working directory, PATH, account và chính sách bảo mật.
- **Lỗi `ENOENT` không tự là lỗi permission**, và `EACCES` không tự chứng minh chỉ cần `chmod`. Đo đúng path và effective credentials trước.

**Ghi nhớ cuối bài:** **Đừng chẩn đoán process con từ `pwd` hoặc `whoami` của một terminal khác. Hãy đo CWD, executable, PID và security identity trong đúng tiến trình, đúng thời điểm, dưới đúng namespace; rồi thay từng điều kiện một để xác định nguyên nhân.**
