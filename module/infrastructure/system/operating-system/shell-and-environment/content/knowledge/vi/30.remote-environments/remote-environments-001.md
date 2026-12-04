# Shell cục bộ và shell phía máy từ xa

Bạn đang mở terminal trên laptop và chạy `ssh build-server`. Sau khi đăng nhập, lời nhắc lệnh nhìn gần giống trước đây; bạn gõ `pwd`, `echo "$HOME"` và `command -v python`, nhưng kết quả khác hoàn toàn. Bạn thoát phiên SSH, chạy một lệnh có dấu nháy và ký tự `$`, rồi nhận được một đường dẫn **của laptop** ở nơi đáng lẽ là đường dẫn **trên server**. Tại sao?

Vì kết nối từ xa không “mở rộng” một shell duy nhất ra hai máy. Nó nối **hai môi trường thực thi khác nhau**: chương trình SSH client chạy ở máy cục bộ, còn một shell hoặc chương trình được SSH server khởi chạy ở phía máy từ xa. Mỗi phía có tiến trình, biến môi trường, `PATH`, thư mục làm việc, file, quyền và quy tắc quoting riêng.

Trong chương **Môi trường từ xa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giúp bạn phân biệt các ranh giới đó, hiểu thời điểm shell cục bộ hay shell phía máy từ xa xử lý câu lệnh, truyền dữ liệu qua stdin/stdout, quản lý mã thoát và viết script vận hành an toàn. Nội dung tập trung vào shell/runtime của hệ thống, không giới hạn ở một ngôn ngữ lập trình.

> **Nguyên tắc thực hành:** Tên host `build.example.org`, `remote.example.org`, `internal.example.org`, tài khoản `demo` và đường dẫn trong bài đều là **giả định**. Các lệnh SSH, chuyển file hoặc remoting có thể kết nối thật nếu được chạy. Chỉ dùng với host mà bạn **được cấp quyền**, không tắt kiểm tra host key/TLS hoặc chạy lệnh thay đổi dữ liệu trên máy xa chỉ để thử. Phần lớn ví dụ chẩn đoán đều chỉ đọc hoặc được đánh dấu minh họa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chỉ ra **shell cục bộ, SSH client, SSH server và shell/chương trình từ xa** trong một sơ đồ.
- Hiểu `localhost`, `pwd`, `HOME`, `PATH`, `USER`, biến môi trường và filesystem thuộc **máy nào** tại từng bước.
- Phân biệt **SSH interactive shell** với **remote command**, **login/non-login** và **interactive/non-interactive**, đồng thời hiểu hành vi startup tùy shell.
- Giải thích **hai hoặc nhiều lớp parsing/quoting** khi viết `ssh host command`, tránh mở rộng `$VAR`, wildcard hay redirection ở sai phía.
- Biết cách `ssh` chuyển stdin, stdout, stderr, exit status và cách pseudo-terminal (PTY) làm thay đổi hành vi.
- Hiểu cách `SendEnv`/`AcceptEnv` và chính sách SSH kiểm soát việc truyền một số biến; không coi `export` ở local là lệnh sửa environment remote.
- Phân biệt **OpenSSH SSH config** với startup files/shell environment của server và các biến được tool lựa chọn.
- Biết kiểm tra danh tính, current directory, command lookup và quyền trên đúng host, cũng như cách `sudo`, systemd, container/CI thay đổi bối cảnh.
- So sánh SSH shell với **PowerShell remoting** qua WS-Man/WinRM hoặc SSH, `Invoke-Command` và session scope.
- Phân biệt local/remote redirection, pipeline, file transfer, `scp`/`sftp`, port forwarding và security boundary.
- Thiết kế quy trình kiểm tra an toàn, nhận diện lỗi cấu hình, host key, shell khác loại, encoding và script bị chạy sai host.
- Viết lời gọi từ xa có thể tái hiện, chỉ định rõ interpreter, arguments, environment, working directory và mã lỗi.

## 2. Sơ đồ căn bản: một kết nối, hai nơi thực thi

```text
 MÁY CỤC BỘ (client)                      MÁY TỪ XA (server)
┌─────────────────────────────┐           ┌─────────────────────────────┐
│ Terminal emulator           │           │ SSH server / sshd           │
│   └─ Local shell            │           │   └─ Session / launcher     │
│        └─ ssh client        │ ←--SSH--→ │        └─ Remote shell      │
│                             │  tunnel   │             └─ commands     │
│ HOME=/home/local            │           │ HOME=/home/remote          │
│ PATH=client tool paths      │           │ PATH=server tool paths     │
│ CWD=/work/project           │           │ CWD=/home/demo             │
│ Filesystem: local disk      │           │ Filesystem: remote disks   │
└─────────────────────────────┘           └─────────────────────────────┘
```

**Lưu ý:** Mỗi máy có thể là Windows, Linux, macOS, VM hoặc container. SSH server có thể được cấu hình chỉ cho chạy một command, một subsystem hoặc shell khác với Bash; **không mặc định** mọi máy SSH dùng `/bin/bash`.

### 2.1. Ba thành phần thường bị gọi chung là “terminal”

1. **Terminal emulator:** ứng dụng vẽ chữ, nhận bàn phím và chuyển tín hiệu/các chuỗi điều khiển.
2. **Local shell:** Bash, Zsh, CMD hoặc PowerShell đang chạy trên laptop và phân tích câu lệnh mà bạn gõ lúc chưa vào phiên SSH.
3. **Remote shell/command:** tiến trình được SSH server tạo ra, chạy trên **máy xa** sau khi xác thực và được cấp quyền.

Terminal emulator vẫn là **ứng dụng cục bộ**, kể cả khi nó đang hiển thị prompt từ Bash phía server. Mọi keystroke không “chạy lệnh trực tiếp trên máy tính của bạn” trong lúc remote shell đang nhận input; chúng được đưa qua SSH channel đến chương trình phía xa, trừ thao tác/hotkey do local terminal/client xử lý.

### 2.2. Mỗi phía có process tree và security identity riêng

```text
LOCAL:
Desktop session
    └─ Terminal
         └─ bash
              └─ ssh build.example.org

REMOTE:
sshd
    └─ Session dưới tài khoản remote được xác thực
         └─ shell hoặc chương trình được yêu cầu
              └─ các child processes khác
```

Khi gọi `ssh`, local shell sinh **một SSH client process**; phía xa có SSH server tạo session/command trong ngữ cảnh remote identity phù hợp. Cùng tên người dùng `demo` ở hai máy **không có nghĩa là cùng UID, quyền ACL, home directory hay credential store**.

### 2.3. Kết nối SSH không “mount” toàn bộ ổ đĩa cục bộ

Sau khi vào remote shell:

```bash
pwd
ls -l
```

những lệnh đó thường đọc **working directory và filesystem của server**, không phải thư mục đang mở trên laptop. Nếu một ứng dụng cố truy cập `/home/local/project.txt` trên server nhưng đường dẫn chỉ tồn tại trên laptop, nó sẽ thất bại, trừ khi có mount/file transfer/remote filesystem mapping được cấu hình riêng.

## 3. Trình tự thực thi khi gõ `ssh`

Giả sử terminal local đang dùng Bash và bạn nhập:

```bash
ssh demo@build.example.org
```

Chuỗi bước đơn giản:

1. **Local Bash** phân tích dòng lệnh, tìm executable `ssh` qua `PATH` hoặc command lookup của local.
2. **Local SSH client** đọc cấu hình SSH phù hợp, tìm địa chỉ server, xác minh host key và chọn phương thức xác thực được phép.
3. **Remote SSH server** xác thực user, áp dụng chính sách session và khởi chạy shell/chương trình ở phía xa.
4. **Remote shell** đọc môi trường được cấp cho process của nó và startup files tương ứng với cách được khởi chạy.
5. Terminal local gửi input/nhận output qua encrypted connection; local terminal emulator vẽ nội dung.

Không có bước nào tự biến laptop và server thành một environment duy nhất.

### 3.1. `ssh host` thường yêu cầu interactive session

Ví dụ minh họa:

```bash
# Kết nối thật nếu chạy; chỉ thực hiện với host được phép.
ssh demo@build.example.org
```

Nếu server hỗ trợ và cấu hình cho phép, người dùng nhận được **shell từ xa**. Khi đó những dòng gõ tiếp theo thường được remote shell phân tích. Nhưng remote login có thể bị hạn chế bởi account shell, `ForceCommand`, chroot, subsystem, RBAC hoặc policy tương ứng.

### 3.2. `ssh host command` yêu cầu chạy một command ở xa

```bash
# Minh họa: chạy lệnh chỉ đọc ở phía máy xa.
ssh demo@build.example.org 'pwd'
```

Ở đây **local Bash** phân tích chuỗi `'pwd'` để tạo argument cho ssh client. Client gửi remote command request tới server; server quyết định cách thực thi remote command, thường thông qua shell của account. Lệnh `pwd` chạy **ở máy xa**.

Không nên tự gọi dạng này là “remote Bash” nếu chưa biết remote login shell thực sự là Bash, `sh`, Zsh, PowerShell hoặc shell đặc biệt.

### 3.3. Cùng hostname, có thể có nhiều endpoint và context

`build.example.org` có thể trỏ tới bastion, load balancer, jump host hoặc máy thật khác theo DNS/vpn/network. User remote, `HOME`, `PATH` và working directory còn phụ thuộc SSH server/account config. Khi triển khai tự động hóa, cần xác minh đúng **remote host identity và security context**, không chỉ tin vào prompt hoặc hostname gợi ý.

## 4. `localhost` thuộc về bên nào?

`localhost`, `127.0.0.1` và `::1` thường biểu thị **loopback network interface của host mà chương trình đang chạy**.

| Lệnh/bối cảnh | `localhost` thường là |
| --- | --- |
| Local browser gửi `http://localhost:8080` | Máy cục bộ |
| Local shell chạy `curl localhost` | Máy cục bộ |
| SSH remote shell chạy `curl localhost` | **Máy server từ xa** |
| Process trong container chạy `curl localhost` | **Network namespace của container**, tùy mô hình networking |
| SSH tunnel/forward cổng từ local | Có thể chuyển kết nối qua SSH tới endpoint khác theo cấu hình |

Nếu bạn chạy một web server trên laptop ở `localhost:8000`, remote shell **không tự** kết nối được đến laptop bằng `localhost:8000`. Ngược lại, một dịch vụ mở trên server ở `127.0.0.1:8000` không tự hiển thị như local `127.0.0.1:8000`.

### 4.1. SSH port forwarding làm thay đổi đường network, không chuyển nơi thực thi

Một local port forward có thể tạo đường:

```text
Local client connects to 127.0.0.1:9000
             |
             v
SSH tunnel tới server
             |
             v
Remote side kết nối tới 127.0.0.1:8000
```

Thao tác forwarding phải được cấu hình rõ và được phép. Nó không làm **local Bash** trở thành remote shell hay đồng bộ biến `PATH`; chỉ đổi **đường mạng** của kết nối ứng dụng qua tunnel.

## 5. `pwd`, `HOME`, `PATH`, `USER` và current directory không tự chuyển theo SSH

Ngay cả khi local và remote cùng sử dụng Bash:

```text
Local Bash:
  USER=devuser
  HOME=/home/devuser
  PATH=/home/devuser/.local/bin:/usr/bin:/bin
  pwd=/home/devuser/work

Remote Bash:
  USER=builder
  HOME=/home/builder
  PATH=/usr/local/bin:/usr/bin:/bin
  pwd=/home/builder
```

Đây chỉ là **giá trị minh họa**. Trên hệ khác, tên biến và đường dẫn có thể khác; `USER` là thông tin environment, không thay thế kiểm tra **UID/security token thực tế**.

### 5.1. Kiểm tra đúng phía máy

Trước khi gửi công việc:

```bash
# Ở local Bash:
printf 'LOCAL shell pid=%s\n' "$$"
pwd
command -v python || :

# Ở remote (cần quyền SSH; chỉ đọc):
ssh demo@build.example.org 'pwd; command -v python || :'
```

`pwd` và `command -v python` trong phần remote command được chạy **ở server** theo shell được server cấp. Điều đó giải thích vì sao `python` có ở laptop nhưng remote command báo không tìm thấy, hoặc ngược lại.

### 5.2. Working directory của local SSH client không trở thành remote cwd

Nếu local đang ở `/home/devuser/project` rồi gọi:

```bash
ssh demo@build.example.org 'pwd'
```

thì remote session **không mặc định** bắt đầu ở `/home/devuser/project`. Nó thường bắt đầu theo môi trường session của remote account (ví dụ home directory), hoặc bị server/launcher chọn cwd riêng. Muốn chạy tại directory remote cụ thể, phải đổi cwd **ở phía remote** theo cách được phép:

```bash
# Chỉ đọc, thư mục /srv/project là ví dụ remote.
ssh demo@build.example.org 'cd /srv/project && pwd'
```

`cd` của remote shell không thay cwd của local Bash. Nếu directory không tồn tại hoặc không đủ quyền, `cd` sẽ thất bại; `&&` ngăn `pwd` chạy khi `cd` không thành công trong các shell POSIX.

### 5.3. `PATH` cục bộ không tự mang sang remote

Khi local Bash tìm `ssh`, nó dùng `PATH` **cục bộ**. Nhưng sau đó remote shell tìm `python`/`git` dùng `PATH` **ở remote**. Nếu remote PATH thiếu công cụ, tăng local `PATH` không giải quyết được.

Bạn có thể dùng executable path tuyệt đối (sau khi xác minh tại server) hoặc cấu hình **remote launcher/session** cho đúng workload. Không tự chuyển toàn bộ local PATH sang server: các đường dẫn có thể không tồn tại, sai OS hoặc chứa thư mục thiếu tin cậy.

## 6. Hai lớp quoting: local shell phân tích trước, remote shell phân tích sau

Đây là lỗi phổ biến nhất khi viết lời gọi SSH có command:

```bash
ssh demo@build.example.org echo "$HOME"
```

Nếu dòng trên được nhập trong **Bash cục bộ**, `"$HOME"` được **local Bash mở rộng trước khi khởi chạy ssh**. Vì vậy remote command có thể nhận `/home/localuser`, dù bạn tưởng nó sẽ lấy `HOME` trên server.

### 6.1. Mô hình hai lần diễn giải

```text
Lời gọi được gõ trong local Bash
          |
          v
[Local parse/quote/expand]
  - biến $HOME, $VAR
  - command substitution $(...)
  - glob *.txt khi không quote
  - redirection >, <, |
          |
          v
argv gửi vào chương trình ssh
          |
          v
SSH client gửi remote command string
          |
          v
[Remote launcher/shell parse]
  - biến và cú pháp remote shell
  - expansion/redirection/pipeline ở phía remote
          |
          v
Chương trình thực thi ở server
```

**Quoting ở local chỉ điều khiển local shell.** Cấu trúc command string nhận bởi remote shell có thể phải được escape/quote **một lần nữa**. Nếu bạn ghép input không tin cậy vào chuỗi command qua SSH, nguy cơ injection có thể xuất hiện ở **cả hai lớp**.

### 6.2. Để `$HOME` được mở rộng ở remote

Trong local Bash:

```bash
# $HOME không được local Bash mở rộng trong dấu nháy đơn:
ssh demo@build.example.org 'printf "%s\n" "$HOME"'
```

Local Bash chuyển một argument chứa literal `$HOME` cho `ssh`. Nếu server chạy shell tương thích với cú pháp POSIX này, **remote shell** sẽ mở rộng `$HOME` theo environment **của nó**.

Không chuyển nguyên ví dụ này vào PowerShell/CMD trên Windows rồi suy quoting giống Bash. Trong PowerShell, dấu nháy đơn cũng ngăn PowerShell variable expansion, nhưng cách truyền quotes tới native `ssh.exe` và phiên bản PowerShell có thể ảnh hưởng string remote command; CMD có quy tắc `%VAR%`, dấu nháy và metacharacters riêng.

### 6.3. Chứng minh local và remote expansion khác nhau

```bash
# Khi chạy từ Bash cục bộ:
ssh demo@build.example.org 'printf "Remote HOME=%s\n" "$HOME"'

# Đây là expansion của local Bash trước khi ssh nhận argument:
ssh demo@build.example.org "printf 'Local HOME=%s\n' '$HOME'"
```

Ở lệnh thứ hai, local Bash thay `$HOME` trước khi gửi; remote command vẫn có thể thực thi `printf`, nhưng giá trị đã bị nhúng từ local. **Không gửi path, credential hay input được ghép từ nguồn không tin cậy** theo cách này.

### 6.4. Redirection ở máy nào?

So sánh:

```bash
# Redirect stdout CỦA ssh client vào file cục bộ:
ssh demo@build.example.org 'printf "report\n"' > report-local.txt

# Redirect stdout của remote command vào file PHÍA SERVER:
ssh demo@build.example.org 'printf "report\n" > report-remote.txt'
```

Dòng đầu tạo/truncate file `report-local.txt` **trên laptop** bởi local shell. Dòng thứ hai tạo/truncate `report-remote.txt` **trên server** bởi remote shell (khi server dùng shell phù hợp). Cả hai lệnh đều **có tác dụng ghi file**, chỉ thử trên đường dẫn được phép.

Đây là lý do đặt dấu `>` **bên ngoài hay bên trong** phần remote command được quote làm thay đổi máy sở hữu file.

### 6.5. Pipe ở local hay remote?

```bash
# Dữ liệu từ xa được chuyển tới lệnh LOCAL:
ssh demo@build.example.org 'printf "alpha\nbeta\n"' | grep alpha

# Cả producer và consumer được chạy trên SERVER:
ssh demo@build.example.org 'printf "alpha\nbeta\n" | grep alpha'
```

Trong dòng đầu, `grep` chạy cục bộ; trong dòng sau, `grep` chạy phía server khi remote shell có cú pháp POSIX. Hai công cụ `grep` có thể khác phiên bản, locale, regex behavior và encoding.

### 6.6. Wildcard `*` và command substitution

```bash
# Chọn file theo glob ở REMOTE (nếu shell remote hỗ trợ):
ssh demo@build.example.org 'printf "%s\n" *.log'

# Glob tại LOCAL trước khi gọi ssh khi không được quote:
ssh demo@build.example.org printf '%s\n' *.log
```

Ví dụ thứ hai **không nên dùng như một cách in file remote**: `*.log` có thể được local shell mở rộng thành danh sách file **cục bộ**; sau đó SSH client còn ghép arguments thành command string theo quy tắc của nó. Nhiều lớp parsing làm kết quả khó dự đoán và không phù hợp để truyền danh sách đường dẫn không tin cậy.

Tương tự, `$(command)` bên ngoài single quotes được **local Bash thực thi trước** khi SSH gửi lệnh. Nếu muốn tính toán tại remote, giữ đoạn đó khỏi local expansion và xác minh cú pháp remote shell.

### 6.7. Remote SSH command thường là một chuỗi, không phải mảng argv tùy ý

Trong một lời gọi kiểu:

```bash
ssh host some-command arg1 arg2
```

OpenSSH client thường ghép phần command/arguments thành một **remote command string** được phía server xử lý qua shell/launcher. Không giả định đây là một lời gọi `execve` với **mảng arguments giữ nguyên ranh giới** trên remote. Đặc biệt với spaces, quotes, dấu `;`, `$`, newline và input do user cung cấp, việc ghép string có thể làm sai arguments hoặc mở lỗ hổng injection.

Giải pháp production có thể là dùng **giao thức có cấu trúc**, script cố định đã được triển khai phía server với input qua stdin, hoặc API remote execution có hỗ trợ argv rõ ràng. Nếu bắt buộc dùng remote shell string, cần quoting cho **đúng shell cục bộ và shell remote**, giới hạn input và kiểm thử riêng.

## 7. Interactive, login, non-interactive và startup files

“Đã SSH vào server” không đồng nghĩa mọi loại phiên SSH đọc cùng file startup. Phải phân biệt:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Interactive | Có tương tác với người dùng/prompt không? | `ssh host` thường tương tác |
| Non-interactive | Shell chỉ chạy script/command? | `ssh host 'command'` |
| Login | Shell có được khởi động ở **login mode** không? | Do SSH server và shell quyết định |
| Non-login | Shell không ở login mode | Nhiều command invocations |
| PTY | Có pseudo-terminal ở remote không? | `ssh -t host ...` |
| No PTY | Kênh I/O không gắn terminal | `ssh -T host ...` |

**Interactive, login và PTY là những trục khác nhau.** Một phiên có PTY không nhất thiết đọc đủ startup files của Bash login shell; một shell có thể non-interactive dù có terminal descriptor được cấp tùy cách gọi.

### 7.1. Bash: các file startup khác nhau theo mode

Đối với Bash, một vài trường hợp phổ biến:

- **Interactive login Bash:** có thể đọc `/etc/profile` và một trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` theo quy tắc Bash.
- **Interactive non-login Bash:** thường đọc `~/.bashrc` (và system Bash rc theo cấu hình/distribution).
- **Non-interactive Bash:** thường không đọc những file như interactive shell; có thể dùng `BASH_ENV`, và Bash có một số xử lý đặc biệt cho môi trường nhận biết remote shell daemon.
- **Bash được gọi dưới tên `sh` hoặc các shell khác:** có quy tắc startup khác, không được suy từ Bash.

Do đó `PATH` bạn thấy sau `ssh host` có thể khác `PATH` khi chạy `ssh host 'command -v tool'`. Không vội sửa `~/.bashrc` và giả định mọi lệnh SSH sẽ tự dùng nó.

### 7.2. Kiểm tra một số dấu hiệu session

Với Bash **ở phía bạn đang đứng**, các lệnh chỉ đọc:

```bash
printf 'SHELL=%s\n' "${SHELL-UNSET}"
printf 'FLAGS=%s\n' "$-"
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-UNSET}"
test -t 0 && printf 'stdin is TTY\n' || printf 'stdin is not TTY\n'
```

Trong Bash, `$-` chứa các cờ shell; ký tự `i` thường biểu thị interactive shell. `test -t 0` kiểm tra **stdin** là terminal hay không, không đủ chứng minh shell là login hoặc mọi startup file đã được tải.

Biến `$SHELL` thường mô tả login shell được cấu hình cho user, **không phải bằng chứng chắc chắn** interpreter đang thực thi câu lệnh hiện tại. Bash version chỉ có ý nghĩa nếu Bash thực sự chạy.

### 7.3. Không phụ thuộc prompt và aliases trong automation

`alias ll`, custom functions, màu prompt, completion và profile của user có thể chỉ tồn tại trong **interactive shell**. Script qua SSH không nên phụ thuộc vào alias do `.bashrc` khai báo hay chức năng phụ trợ của người dùng, trừ khi launcher được thiết kế để tải chúng một cách rõ ràng.

Thay vì:

```bash
# Dễ sai trong remote non-interactive shell:
ssh demo@build.example.org 'll /srv/project'
```

hãy dùng một lệnh/tool thực được xác minh:

```bash
ssh demo@build.example.org 'ls -ld /srv/project'
```

### 7.4. Không tự source profile của user khi remote command lỗi PATH

Một giải pháp nhìn có vẻ tiện:

```bash
# Chỉ minh họa; không tự áp vào production:
ssh demo@build.example.org 'source ~/.bashrc; tool --version'
```

Nhưng `.bashrc` có thể chứa lệnh dành cho interactive terminal, in output, thay cwd/PATH, gọi external process hoặc `return` sớm khi non-interactive; và `source` không tồn tại trong mọi remote shell. Đúng cách hơn là **xác định interpreter, PATH, config/launcher cần thiết cho job**, không dựa vào một profile không được thiết kế cho automation.

### 7.5. Zsh, Fish, PowerShell không đọc startup Bash

Nếu remote login shell là Zsh, Fish, PowerShell hoặc cmd.exe, các file như `.bash_profile` hay `.bashrc` **không nhất thiết được dùng**. Cú pháp `$VAR`, `export`, `source`, `&&`, `test -t` cũng có thể khác hoặc không hợp lệ. Hãy xác định **shell thực tế và version**, rồi viết command phù hợp.

## 8. Pseudo-terminal (PTY) thay đổi cách chương trình tương tác

SSH có thể cung cấp một **pseudo-terminal** ở phía server. PTY ảnh hưởng đến các chương trình kiểm tra `isatty`, cách xuống dòng, echo ký tự, line editing, màu, progress, signal và tương tác nhập mật khẩu.

```text
Local terminal
    |
    +--> SSH client
             |
             +-- Không PTY: remote stdin/stdout/stderr channels
             |
             +-- Có PTY: remote program nói chuyện với terminal device
```

### 8.1. `ssh -t` và `ssh -T`

```bash
# Minh họa: yêu cầu cấp PTY cho remote command.
ssh -t demo@build.example.org 'tty'

# Minh họa: không yêu cầu PTY.
ssh -T demo@build.example.org 'tty'
```

`-t` **yêu cầu** PTY; `-tt` có thể buộc yêu cầu kể cả khi stdin local không phải TTY. `-T` **tắt yêu cầu** PTY. Việc remote server có cho cấp PTY hay không phụ thuộc cấu hình và quyền; `tty` có thể in thông báo không có TTY hoặc trả mã lỗi tương ứng.

Với SSH không truyền command và local stdin là terminal, client thường yêu cầu PTY theo mặc định. Với `ssh host 'command'`, nhiều cấu hình mặc định **không yêu cầu PTY**, vì thuận tiện cho pipeline.

### 8.2. PTY không phải shell login và không cấp quyền

`ssh -t host command` có thể khiến chương trình nhận input như một terminal, nhưng **không bảo đảm** remote shell được gọi ở login mode, các aliases được tải hoặc user được quyền `sudo`. TTY là một thiết bị/kênh I/O, không phải chứng thư xác thực hay quyền quản trị.

### 8.3. Vì sao automation thường tránh PTY nếu không cần?

PTY có thể:

- Chuyển đổi newline/echo theo terminal mode.
- Gộp hoặc thay đổi cách biểu diễn stdout/stderr trong kênh terminal.
- Đưa ANSI color/terminal control sequences vào output.
- Thay buffering và hành vi xử lý khi chương trình thấy terminal.

Nếu cần **bytes dễ parse, stderr tách biệt và output machine-readable**, nên xem xét `ssh -T` và command không yêu cầu terminal. Nếu chương trình thực sự cần TTY, cấp PTY **có chủ đích** và không giả định output là byte-exact.

### 8.4. `sudo` và các lệnh đòi terminal

Trên một số server, policy `sudo`/authentication có thể yêu cầu TTY. Cấp PTY đôi khi giải quyết **điều kiện tương tác**, nhưng không tự cấp thêm permission. Không cài workaround `ssh -tt` bừa bãi vào CI và không đưa password trên command line hay stdin trong một kênh được log thiếu kiểm soát.

## 9. stdin, stdout, stderr và mã thoát qua SSH

SSH remote command nối những luồng dữ liệu của quá trình từ xa với client:

```text
LOCAL stdin  ---> SSH client === encrypted channel ===> REMOTE stdin
LOCAL stdout <--- SSH client <== remote stdout ========= REMOTE stdout
LOCAL stderr <--- SSH client <== remote stderr ========= REMOTE stderr
                                      (khi không PTY)
```

Khi không PTY và chương trình/SSH server hỗ trợ, stdout và stderr là **hai luồng logic khác nhau**. Khi có PTY, terminal có thể làm phân tách này **không còn giống** non-PTY session.

### 9.1. Local file đưa dữ liệu cho remote stdin

```bash
# Chỉ minh họa: đọc file local và gửi qua SSH tới lệnh chỉ đọc.
ssh -T demo@build.example.org 'wc -c' < sample-local.txt
```

Dấu `<` nằm **ngoài** remote command string, nên **local Bash** mở `sample-local.txt`. Bytes được đưa vào stdin của SSH client, chuyển đến stdin của lệnh `wc -c` ở server. Remote không cần có file cùng tên.

`wc -c` đếm **bytes**, không tự giải mã UTF-8. Nếu local shell mở file lỗi, remote command có thể không được chạy.

### 9.1a. Gửi nội dung script qua stdin mà không giả định file đã có trên server

Nếu cần chạy **một script đã kiểm tra** trong môi trường từ xa có Bash, một mẫu có chủ đích là:

```bash
# MINH HỌA CÓ THỂ THỰC THI CODE Ở REMOTE nếu chạy:
ssh -T demo@build.example.org 'bash -s' < ./approved-remote-script.sh
```

Trong ví dụ này, `./approved-remote-script.sh` là file **local** được mở bởi local shell; SSH chuyển bytes từ stdin; phía server chạy **Bash** đọc script qua stdin. Mẫu không yêu cầu file script đó đã tồn tại trên filesystem server, nhưng **phải biết Bash thực sự có ở server, nội dung script tin cậy và quyền chạy phù hợp**.

Không dùng `ssh -n` cùng mẫu này: `-n` làm SSH **không nhận stdin từ file local**. Và đừng giả định kiểu chạy qua stdin có cùng `$0`, đường dẫn script, `BASH_SOURCE`, working directory hay file-relative imports như chạy một script **đã lưu trên server**.

### 9.2. Local stdout redirection nhận dữ liệu từ remote

```bash
# Nếu chạy sẽ ghi đè file Ở LOCAL.
ssh -T demo@build.example.org 'uname -a' > host-info-local.txt
```

`uname` và dạng output trên tùy remote OS; Windows host có thể không có `uname`. Đường `host-info-local.txt` thuộc **local current directory**, không phải `HOME` remote.

### 9.3. Kết hợp pipe và error handling

```bash
# Lệnh remote chạy trước; lọc ở local:
ssh -T demo@build.example.org 'printf "one\ntwo\n"' |
    grep two
```

Trong Bash, mã thoát của pipeline **mặc định** thường là mã của lệnh cuối (`grep`). Vì vậy lệnh remote có thể thất bại trong khi `grep` vẫn trả `0` nếu nó xử lý được output nào đó.

Khi cần kiểm tra cả hai, trong **Bash** có thể dùng `set -o pipefail` trong script được kiểm soát, hoặc bắt mã thoát các stage bằng `PIPESTATUS` **ngay sau pipeline**, trước khi lệnh khác ghi đè:

```bash
# MINH HỌA, không kết nối thật nếu không thực thi.
ssh -T demo@build.example.org 'printf "ok\n"' | grep ok
rc=( "${PIPESTATUS[@]}" )
printf 'ssh status=%s, grep status=%s\n' "${rc[0]}" "${rc[1]}"
```

`PIPESTATUS` là **biến đặc thù Bash**, không áp cho `/bin/sh`, CMD hoặc PowerShell. Nếu dùng nó trong script, ghi rõ interpreter và không chạy thêm câu lệnh trước khi lưu mảng.

### 9.4. Mã thoát từ xa được ssh chuyển về như thế nào?

Trong trường hợp session command thành công về mặt kết nối, SSH client OpenSSH thường trả **exit status của remote command**. Nếu lỗi SSH/network/authentication/host key, client thường trả `255` theo tài liệu OpenSSH.

```bash
# Minh họa lỗi remote command POSIX:
ssh demo@build.example.org 'exit 7'
rc=$?
printf 'ssh/remote exit=%s\n' "$rc"
```

Với remote POSIX shell được phép chạy `exit 7` và kết nối thành công, kết quả mong đợi là `7`. Nhưng **`255` không tự chứng minh** lỗi network: remote program cũng có thể trả giá trị được client biểu diễn là `255`; chẩn đoán cần đọc stderr và bối cảnh.

### 9.5. Phân biệt lỗi local và remote

| Hiện tượng | Có thể lỗi tại đâu? |
| --- | --- |
| Local shell báo `ssh: command not found` | Local PATH/command lookup |
| `Could not resolve hostname` | Local resolver/DNS cho SSH endpoint |
| `Host key verification failed` | Local host trust/known_hosts |
| `Permission denied (publickey,...)` | SSH authentication/policy |
| `Connection refused` / timeout | Network, firewall, sshd/listener |
| `remote-tool: command not found` | Remote PATH/shell/runtime |
| `remote-tool: Permission denied` | Remote filesystem/account/ACL |
| `remote-tool` chạy nhưng pipeline local lỗi | Local consumer/locale hoặc exit handling |
| Output có ký tự lỗi chỉ khi bật PTY | Terminal modes/encoding/control chars |

Lỗi `ssh` hoặc chương trình từ xa có thể xuất hiện ở stderr **cục bộ**, nhưng điều đó không đồng nghĩa nơi gây lỗi là local. Nguồn thông báo có thể đến từ SSH client hoặc từ stderr của remote program.

### 9.6. `-n` khi không muốn child đọc stdin local

```bash
# Minh họa: ssh client không đọc stdin local.
ssh -n demo@build.example.org 'printf "done\n"'
```

`ssh -n` khiến stdin của ssh đọc từ `/dev/null` theo mô hình OpenSSH; hữu ích trong vòng lặp khi không muốn remote command tiêu thụ đầu vào của **local shell**. Nhưng **đừng dùng `-n`** cho workflow cần chuyển file/JSON/script qua stdin.

## 10. SSH environment forwarding không phải đồng bộ toàn bộ environment

SSH protocol và OpenSSH có cơ chế gửi **một số biến môi trường** từ client sang server, nhưng việc biến đó có được chấp nhận phụ thuộc **cả client lẫn server**.

### 10.1. `SendEnv` ở client và `AcceptEnv` ở server

Ví dụ ý tưởng:

```text
LOCAL environment:
   LANG=vi_VN.UTF-8

OpenSSH client:
   SendEnv LANG LC_*

OpenSSH server:
   AcceptEnv LANG LC_*

REMOTE session:
   LANG hoặc LC_* có thể được nhận nếu hai bên cho phép
```

`SendEnv` thuộc cấu hình **client**; `AcceptEnv` thuộc cấu hình **server**. Chỉ đặt `SendEnv` không buộc server chấp nhận biến, và server có thể áp policy hoặc environment initialization khác.

Không tự mở rộng `AcceptEnv *` hay truyền toàn bộ environment chỉ để “remote giống local”. Mỗi biến được chuyển có thể ảnh hưởng locale, loader, chương trình hoặc **làm lộ dữ liệu nhạy cảm**.

### 10.2. `SetEnv` và `PermitUserEnvironment` là các cơ chế khác

OpenSSH client có thể hỗ trợ tùy chọn **`SetEnv`** trong cấu hình SSH để gửi giá trị tường minh (theo version). Server còn có policy như **`PermitUserEnvironment`** để kiểm soát đọc các nguồn môi trường do user cung cấp trong những điều kiện nhất định.

Đây không phải các cơ chế có thể tùy tiện bật ở máy production. `PermitUserEnvironment` có cảnh báo bảo mật vì environment có thể chứa những biến thay đổi hành vi thực thi; chỉ quản trị viên có thẩm quyền mới nên điều chỉnh.

### 10.3. `export` trước `ssh` không bảo đảm remote nhận biến

```bash
export APP_MODE=development
ssh demo@build.example.org 'printf "%s\n" "${APP_MODE-UNSET}"'
```

Remote thường in `UNSET` nếu server không nhận biến `APP_MODE` qua cơ chế môi trường và không tự đặt nó. `export` giúp **SSH client local** nhận biến; muốn môi trường remote có biến tương ứng phải có **chính sách truyền biến hoặc remote launcher/config được phép**.

Ngay cả khi một biến được truyền, remote startup files, forced command hoặc chương trình có thể tự thay đổi/ghi đè nó.

### 10.4. `LC_*` chuyển được nhưng locale remote chưa chắc tồn tại

Giả sử laptop có locale `vi_VN.UTF-8` nhưng server chỉ cài locale `C` và `C.UTF-8`. Nếu client gửi `LANG=vi_VN.UTF-8` và server chấp nhận, chương trình ở server có thể báo **locale không có**.

Chẩn đoán bằng `locale`/`locale -a` ở **remote** khi công cụ được cài. Không tự kết luận một thông báo warning locale là lỗi xác thực SSH. Đừng gửi toàn bộ `LC_*` nếu remote không hỗ trợ và workflow yêu cầu behavior ổn định.

### 10.5. Không chuyển secrets qua lời gọi `ssh` như biến tùy ý

Ví dụ nguy hiểm:

```bash
# PHẢN DIỆN: không đưa mật khẩu/token thật vào remote command:
ssh host "SECRET_TOKEN=$SECRET_TOKEN some-command"
```

Đoạn trên có thể khiến local shell nhúng secret vào **argument/remote command string** của SSH process, xuất hiện trong logging, process inspection, audit hoặc diagnostics. Hãy dùng **cơ chế secret distribution/remoting chính thức** hoặc cấp credential riêng cho remote identity; không coi SSH encryption đủ để bảo đảm bí mật không lộ ở endpoints.

## 11. SSH config, hostname và remote shell configuration là những thứ khác nhau

Một lời gọi `ssh build` có thể được local SSH client ánh xạ sang hostname, user, port, key và jump host khác dựa trên **SSH client configuration**.

### 11.1. SSH client config chỉ quyết định cách kết nối

Ví dụ cú pháp cấu hình OpenSSH client, **không phải file cần tạo thật**:

```sshconfig
Host build
    HostName build.example.org
    User demo
    Port 22
    IdentityFile ~/.ssh/id_build_example
```

Nếu người dùng sau đó gọi:

```bash
# Kết nối thật nếu thực thi.
ssh build
```

OpenSSH client có thể dùng các thiết lập đã cấu hình. Nhưng điều này **không tự đổi** `PATH`, `HOME`, shell startup files hoặc quyền filesystem của account `demo` trên server.

Một `Host` pattern trong SSH config là **quy tắc phía client**, không phải user account hay biến môi trường OS. Server vẫn xác thực và áp policy riêng.

### 11.2. `~/.ssh/config` và `~/.bashrc` thuộc hai cơ chế

| File/cơ chế | Thường ở đâu | Điều khiển |
| --- | --- | --- |
| OpenSSH client config (`~/.ssh/config`) | Client user | Chọn SSH host, port, user, key, forwarding, SendEnv |
| OpenSSH server config (`sshd_config`) | Server/admin | Policy xác thực, session, AcceptEnv, PTY, forwarding |
| Bash `~/.bashrc` | Máy chạy Bash tương ứng | Interactive shell state theo quy tắc Bash |
| Bash `~/.bash_profile`/`~/.profile` | Máy chạy shell tương ứng | Login shell initialization theo ngữ nghĩa shell |
| App/tool config | Mỗi máy hoặc user/service | PATH, runtime, locale, proxy hoặc option của tool |

Có thể có **một file `.ssh/config` ở local và một file khác trên remote**; khi chạy `ssh` trong remote shell đến một host thứ ba, chính SSH client **ở remote** mới dùng config tương ứng của nó.

### 11.3. `ssh -G` giúp xem config client hợp nhất

```bash
# Chỉ in cấu hình client sau khi xử lý; không kết nối server.
ssh -G build.example.org
```

OpenSSH `ssh -G` thường hiển thị các giá trị effective client configuration và thoát mà **không mở phiên SSH đến server**. Tuy nhiên, một client config có thể chứa cơ chế như `Match exec` khiến **chương trình local được thực thi khi đánh giá config**; chỉ dùng cấu hình đáng tin. Đầu ra có thể chứa **đường dẫn, username, hostname nội bộ, proxy command hoặc cấu hình nhạy cảm**; không dán nguyên log lên ticket công khai.

`ssh -G` chỉ cho biết **client có ý định kết nối như thế nào**, không chứng minh server chấp nhận user, host key hay command. Kiểm tra option nào có sẵn theo phiên bản SSH client thực tế.

### 11.4. SSH `-F` chọn config file khác nhưng không chỉnh server

```bash
# Chỉ minh họa; file được chọn phải là cấu hình tin cậy.
ssh -F ./approved-ssh-config build
```

Option `-F` chọn nguồn client config theo quy tắc OpenSSH; file config có thể chứa `ProxyCommand`/`Match exec` hoặc cơ chế khác kích hoạt chương trình local, nên **không load config từ nguồn không tin cậy**.

Không coi việc sửa file SSH client config là biện pháp “kích hoạt environment remote”; đây chủ yếu là **cấu hình kết nối**.

### 11.5. Jump host và ProxyJump vẫn có nhiều machine boundaries

Mô hình:

```text
Laptop --ssh--> Bastion/jump host --transport--> Target SSH server
                  (trung gian mạng)               (thực thi command)
```

Với `ProxyJump` được cấu hình, client có thể chuyển SSH stream qua bastion để đến target. Lệnh user yêu cầu thường được chạy **ở target**, không phải trên bastion (trừ khi bạn chủ động kết nối/login vào bastion). Biến local, quyền trên bastion và môi trường target vẫn là **các phạm vi khác nhau**.

## 12. Danh tính và quyền: SSH không có nghĩa remote là root

Một SSH session có thể được xác thực bằng key, password, certificate hoặc cơ chế được tổ chức hỗ trợ, nhưng **lệnh từ xa** chạy với quyền của **remote identity được cấp**, trừ khi có bước chuyển quyền được phép.

### 12.1. `whoami`, `id` và `hostname` kiểm tra đúng remote context

Trên remote **Unix-like** có các công cụ phù hợp:

```bash
# Chỉ đọc; chỉ chạy trên host đã được cấp quyền.
ssh demo@build.example.org 'whoami; id; hostname; pwd'
```

- `whoami` cho biết tên identity tương ứng theo OS.
- `id` có thể hiện UID, GID và supplementary groups trên Unix.
- `hostname` mô tả tên hệ thống theo kernel/config; không thay việc xác minh SSH host key.
- `pwd` cho biết working directory của remote command.

Đầu ra là **thông tin từ host**, không phải chứng cứ cryptographic rằng bạn đã xác thực đúng server. Host key/certificate được quản lý đúng mới là một phần quan trọng của xác thực endpoint.

### 12.2. User local khác user remote

```text
Local:
  account: devuser
  uid: 1000
  groups: developers

Remote:
  account: demo
  uid: 2003
  groups: builders
```

Đây chỉ là ví dụ. Hai tên user giống nhau ở hai host vẫn có thể khác identity/permissions; ngược lại, các cơ chế identity federation/enterprise có thể ánh xạ tài khoản theo cách riêng.

Không suy **quyền truy cập file server** từ `id` của laptop. Hãy kiểm tra quyền thư mục, ACL và identity **ở máy xử lý file**.

### 12.3. `sudo`, `su`, `runuser` tạo thêm lớp bối cảnh

Ví dụ:

```bash
# Chỉ minh họa; không yêu cầu thực thi với quyền cao:
ssh demo@build.example.org 'sudo systemctl status example-service'
```

Ngay cả khi `demo` đăng nhập thành công, lệnh `sudo` có thể yêu cầu password, PTY hoặc quyền sudoers phù hợp, và có thể thay `HOME`, `PATH`, environment theo policy. **Không dùng SSH để mặc định nâng quyền** hoặc truyền password qua command string.

Service manager như systemd cũng có thể chạy service với user/namespace/env khác **remote shell login**. Khi chương trình service không tìm thấy executable, sửa PATH trong shell của user không tự sửa environment service.

### 12.4. Container chạy trên remote vẫn có môi trường thứ ba

```text
Laptop shell
   |
   +--> SSH session tới server
           |
           +--> docker/container tool
                   |
                   +--> Process trong container
```

`HOME`, `PATH`, `localhost`, filesystem và UID mapping của process trong container có thể **khác cả local lẫn remote host**. Ví dụ `ssh server 'docker exec app env'` không đọc environment của laptop và cũng không nhất thiết mô tả environment của remote login shell.

### 12.5. Đừng suy `SHELL=/bin/bash` nghĩa current shell là Bash

Biến `$SHELL` có thể được giữ từ login account, trong khi command thực sự chạy dưới `/bin/sh`, dash, Zsh hoặc PowerShell. Để xác nhận, kết hợp **hành vi shell, process/launcher và version**; đừng phụ thuộc vào tên biến có thể được đặt tùy ý.

## 13. PowerShell remoting: một mô hình session từ xa khác

PowerShell có các cơ chế remoting như `Invoke-Command`, `Enter-PSSession` và `New-PSSession`, có thể dùng **WS-Man/WinRM** hoặc **SSH transport** theo phiên bản/nền tảng và cấu hình.

Không phải mọi PowerShell remoting session đều là “chạy một dòng text qua SSH như Bash”. PowerShell remoting có **remote runspace**, pipeline và protocol serialization riêng.

### 13.1. `Invoke-Command` trên remote computer

Ví dụ cấu trúc:

```powershell
# Nếu chạy sẽ yêu cầu kết nối remoting tới remote host:
Invoke-Command -ComputerName 'server.example.org' -ScriptBlock {
    $env:COMPUTERNAME
    Get-Location
}
```

`-ComputerName` thường dùng đường remoting phù hợp Windows/WS-Man khi được cấu hình. Remote code trong script block chạy **ở remote runspace**, không phải trong PowerShell local; nó chỉ có quyền và biến của **remote session identity**.

Đoạn này không tự chạy được nếu WinRM/endpoint/firewall/authentication chưa được cấu hình hợp lệ. Không bật remoting server hoặc mở firewall trái policy chỉ để thử ví dụ.

### 13.2. PowerShell remoting qua SSH

Trong PowerShell có hỗ trợ remoting over SSH, có thể dùng:

```powershell
# Minh họa; yêu cầu server SSH đã cấu hình PowerShell subsystem.
Invoke-Command -HostName 'server.example.org' -UserName 'demo' -ScriptBlock {
    $PSVersionTable.PSVersion
    $HOME
}
```

`-HostName` khác `-ComputerName`: đường SSH transport cần SSH server và PowerShell remoting endpoint/subsystem tương ứng. Không đồng nghĩa mọi SSH host với một shell POSIX đều hỗ trợ PowerShell remoting.

### 13.3. PowerShell object serialization khác text SSH command

Qua PowerShell remoting, nhiều objects được **serialize/deserialized** khi qua network. Kết quả nhận ở client có thể là **deserialized objects**, không phải cùng object sống với methods và handles nguyên bản ở server.

Ví dụ một `Get-Process` từ remote có thể mang **các property đã được serialize**, không cho client điều khiển process handle như thể nó là local live object. Chọn những thao tác phải chạy ở **remote** thay vì cố thao tác trên object đã chuyển về.

### 13.4. `Enter-PSSession` cho cảm giác interactive nhưng vẫn remote

```powershell
# Minh họa: có thể mở session từ xa nếu kết nối được cấp quyền.
Enter-PSSession -HostName 'server.example.org' -UserName 'demo'
```

Trong interactive PSSession, prompt được hiển thị ở terminal local nhưng lệnh PowerShell thường chạy trong **remote runspace**. `$HOME`, `$PWD`, `$env:PATH` bên trong session là của **bối cảnh remote**, theo cấu hình runspace.

`Exit-PSSession` kết thúc interactive remote context, trở về local PowerShell. Tên lệnh/API và transport có thể khác theo PowerShell version; xác nhận trên runtime đang sử dụng.

### 13.5. Session state và biến không đồng bộ về caller

```text
LOCAL PowerShell
  $env:APP_MODE = "local"
          |
          | Invoke-Command
          v
REMOTE runspace
  $env:APP_MODE = "remote"
          |
          X Không tự ghi lại biến local
```

Một remote `Invoke-Command` có thể sửa `$env:*` bên trong process/runspace **ở server**. Điều đó không làm local PowerShell process được cập nhật. Trong persistent `PSSession`, một số state có thể còn cho các lần `Invoke-Command -Session` tiếp theo, nhưng **không nên giả định mọi loại session/transport có cùng lifetime**.

### 13.6. `$using:` chuyển giá trị, không chuyển quyền sở hữu biến

PowerShell remoting cho phép truyền một số giá trị local vào remote script block theo cú pháp `$using:`:

```powershell
# Minh họa; remote host và session phải được cấp phép.
$targetPath = '/srv/app'

Invoke-Command -HostName 'server.example.org' -UserName 'demo' -ScriptBlock {
    "Remote received path: $using:targetPath"
}
```

`$using:targetPath` chuyển **giá trị/serialized representation** theo cơ chế PowerShell remoting, không có nghĩa remote có thể đổi **biến local trong process caller** bằng cách gán ngược. Với object phức tạp, version và serialization rules, khả năng truyền/đọc ghi có những giới hạn cần kiểm chứng.

### 13.7. Không lẫn PowerShell remoting với `ssh.exe host command`

Từ PowerShell local, bạn có thể gọi native `ssh.exe`:

```powershell
# Đây là native SSH command, không phải Invoke-Command remoting:
& ssh.exe demo@build.example.org 'whoami'
```

Phần remote command vẫn do SSH server và remote shell/launcher quyết định. Việc local caller là PowerShell không tự biến remote script thành PowerShell syntax. Nếu muốn PowerShell remote, server phải có endpoint được cấu hình hoặc bạn phải chủ động gọi một PowerShell executable remote phù hợp, xét quoting và quyền.

## 14. File transfer: `ssh`, `scp`, `sftp` không phải cùng thao tác

Remote shell có thể đọc/ghi filesystem **ở server**, nhưng file đang có **ở laptop** không tự xuất hiện trên server. Để chuyển file, dùng một kênh và một công cụ được hỗ trợ.

### 14.1. `scp` có cú pháp nguồn/đích remote

Ví dụ **có tác dụng ghi file nếu thực thi**:

```bash
# Copy file local lên server:
scp ./report.txt demo@build.example.org:/srv/reports/report.txt

# Copy file server về local:
scp demo@build.example.org:/srv/reports/report.txt ./downloaded-report.txt
```

Trong những đường dẫn trên:

- `./report.txt` là **file trên local** trong lời gọi đầu.
- `/srv/reports/report.txt` là **file trên server**.
- `./downloaded-report.txt` là **file trên local** khi tải về.

`scp` và `sftp` thường dùng SSH authentication/transport, nhưng quyền ghi file vẫn được kiểm tra **ở filesystem đích**. Không tự ghi đè file production hoặc lấy secret từ host xa mà không có authorization.

### 14.2. `scp` hiện đại có thể dùng SFTP protocol

Từ OpenSSH **9.0**, `scp` sử dụng **SFTP protocol theo mặc định** trong các phiên bản/bản build tương ứng; trước đó nhiều luồng sử dụng **legacy SCP protocol**. Điều này ảnh hưởng cách remote wildcard, path expansion và remote shell quoting được xử lý.

Không tự giả định mọi `scp remote:*.log ...` đều được remote shell mở rộng giống `ssh host 'ls *.log'`. Kiểm tra OpenSSH version, SFTP subsystem và quy tắc path/quoting của công cụ thực tế.

### 14.3. SFTP là file operation protocol, không phải shell login

`sftp` cung cấp thao tác chuyển file/danh sách remote directory theo protocol tương ứng. Một SSH account có thể được cấu hình **chỉ cho SFTP**, không có interactive login shell. Việc `sftp` thành công **không chứng minh** `ssh host 'bash -c ...'` được phép.

Ngược lại, một account có shell SSH nhưng không có SFTP subsystem phù hợp có thể không dùng được `sftp`.

### 14.4. `scp` có thể hiểu dấu `:` như remote path

Một số cú pháp `scp` phân biệt local/remote dựa trên dấu `host:path`. Một local filename có dấu `:` hoặc đường dẫn kiểu Windows có thể cần cách chỉ rõ **local path** hoặc escape phù hợp để tránh bị hiểu thành remote spec.

Trong script đa nền tảng, **không xây command string bằng nối path chưa kiểm tra**. Dùng đường dẫn tuyệt đối, kiểm tra OS và lựa chọn parser/option của phiên bản `scp` đích.

### 14.5. Checksum và metadata sau transfer

File transfer thành công không tự chứng minh:

- File đến đúng **đường dẫn và server identity**.
- Content đã được consumer đọc đúng encoding.
- Ownership/permission/ACL đúng yêu cầu.
- File không bị thay thế/ghi đè bởi process khác.
- Timestamp hoặc executable bit đã được giữ hoặc cần được giữ.

Khi chuyển artifact quan trọng, kiểm tra kích thước/hash và metadata ở hai phía bằng công cụ phù hợp, bảo vệ secret/ticket logs và tránh output path do người không tin cậy kiểm soát.

## 15. Encoding, locale, terminal và đường truyền SSH

SSH channel truyền **data bytes/requests**; nó không tự “dịch toàn bộ” nội dung file tiếng Việt theo encoding của terminal local. Người đọc trên mỗi phía vẫn cần decoder và font phù hợp.

### 15.1. Cùng lệnh, hai locale khác nhau

```text
Local:
  LANG=vi_VN.UTF-8
  terminal kỳ vọng UTF-8

Remote:
  LANG=C
  chương trình chọn charset theo locale hoặc option riêng
```

Nếu remote program xuất dữ liệu theo một encoding mà terminal local không giải mã đúng, màn hình có thể có mojibake. Ngược lại, output hiển thị đúng vẫn có thể bị thay bytes khi được một shell/cmdlet **decode rồi re-encode** ở giữa pipeline.

### 15.2. SSH không tự cấp locale còn thiếu ở server

Ngay cả khi `SendEnv LANG` và `AcceptEnv LANG` đều cho phép, remote host có thể không cài locale được gửi. Khi script yêu cầu behavior cố định, kiểm tra công cụ `locale` tại server và chọn một locale **thật sự hỗ trợ**:

```bash
# Ví dụ chỉ đọc trên remote Unix khi có locale utility:
ssh demo@build.example.org 'locale; locale charmap'
```

Không hardcode `C.UTF-8` như một tên locale bắt buộc có trên mọi Unix. Locale có thể ảnh hưởng **collation, regex, messages và charset**; app có thể tự chọn encoding bất chấp locale.

### 15.3. Truyền bytes qua SSH và giữ nguyên bằng API phù hợp

Một đường:

```bash
# Nếu chạy sẽ ghi file LOCAL, chỉ sử dụng host/đích đã được phép.
ssh -T demo@build.example.org 'cat /srv/data/report.txt' > report-local.txt
```

có thể chuyển raw stdout bytes qua SSH client để local Bash redirect vào file. Nhưng **nếu remote command tự chuyển đổi text**, dùng PTY, hoặc caller chạy trong PowerShell version với native stdout redirection khác, không còn cơ sở để khẳng định byte-exact.

Đối với binary/file nhạy cảm cần bảo toàn, ưu tiên **SFTP/SCP hoặc một byte-preserving channel rõ ràng** và so hash; không đọc binary bằng các PowerShell text cmdlets rồi ghi lại như text.

### 15.4. CRLF/LF và ANSI escape không nhất thiết là sai encoding

Remote command có PTY có thể in màu, progress/spinner và terminal control sequences; còn file từ Windows thường có CRLF. Khi mở output trong editor, những bytes này có thể nhìn như ký tự lạ, nhưng **khác vấn đề decoder chọn UTF-8/UTF-16**.

Nếu xây automation, ưu tiên **non-PTY, chế độ output machine-readable/no-color** và parser kiểm tra được, thay vì dùng bản sao output của terminal tương tác làm input sản xuất.

### 15.5. Windows local PowerShell và native SSH output

PowerShell 5.1, 7.3 và 7.4+ không luôn xử lý native stdout redirection giống nhau. Từ PowerShell 7.4, một số đường redirect stdout **của native command** hỗ trợ giữ byte stream; các bản cũ có thể decode thành strings rồi encode lại.

Không tự kết luận:

```powershell
# MẪU, sẽ ghi file LOCAL nếu chạy.
& ssh.exe demo@build.example.org 'cat /srv/data/report.bin' > report.bin
```

sẽ **luôn** tạo binary byte-exact trên mọi PowerShell. Nếu dùng Windows PowerShell 5.1 hoặc qua cmdlet xử lý text, cần đường truyền byte-preserving khác và kiểm tra hash.

## 16. An toàn: xác thực host, keys, forwarding và phạm vi quyền

SSH mã hóa đường truyền, nhưng **mã hóa không tự chứng minh bạn đang nói chuyện với đúng máy**. Xác minh host key/certificate và nguồn cấu hình mới là một lớp bắt buộc.

### 16.1. Host key là danh tính máy chủ, khác user key

- **Server host key:** giúp client xác thực endpoint SSH server; thay đổi bất ngờ phải được xác minh qua kênh tin cậy.
- **Client private key/user credential:** giúp client chứng minh danh tính tài khoản để server xác thực.
- **Authorized keys/certificate policy:** phía server quyết định key/identity nào được phép và giới hạn quyền như thế nào.

Không dùng `StrictHostKeyChecking=no` hoặc `UserKnownHostsFile=/dev/null` làm workaround mặc định cho automation. Nó làm yếu xác thực server và có thể che lỗi cấu hình hoặc man-in-the-middle.

### 16.2. Một lệnh lỗi host key cần được điều tra, không “xóa hết known_hosts”

Khi SSH báo host key changed/verification failed:

1. Xác định hostname/IP và SSH config đang được dùng.
2. Kiểm tra thay đổi có hợp lệ theo kênh out-of-band được quản trị phê duyệt.
3. Chỉ sửa entry liên quan khi đã xác minh, theo runbook.
4. Không gửi private key hoặc nội dung `known_hosts` nhạy cảm lên chat/ticket công khai.

Một host key thay đổi có thể do rebuild/rotation hợp lệ, nhưng cũng có thể là tín hiệu đường kết nối sai hoặc tấn công. Không suy đoán rồi tự tắt kiểm tra.

### 16.3. SSH agent forwarding mở thêm ranh giới tin cậy

Nếu bật SSH agent forwarding, môi trường/agent socket trên server có thể cho chương trình phía remote yêu cầu agent thực hiện một số thao tác ký thay user trong giới hạn agent. Server hoặc user có quyền truy cập socket có thể gây rủi ro.

Không mặc định dùng `ForwardAgent yes` khi kết nối đến host chưa được kiểm soát. Nếu cần jump host, cân nhắc cơ chế `ProxyJump`/routing được tổ chức hỗ trợ thay vì lan agent keys qua nhiều máy không cần thiết.

### 16.4. SSH command injection có thể diễn ra ở cả local và remote

Ví dụ chống chỉ định:

```bash
# PHẢN DIỆN: input chưa kiểm tra được nhúng vào remote shell command.
ssh demo@build.example.org "grep $user_text /srv/data/report.txt"
```

Trong local Bash, `$user_text` được mở rộng; remote launcher nhận command string có thể diễn giải thêm dấu `;`, quotes, command substitution hoặc redirection có trong text. **Quoting một biến ở local chưa đảm bảo an toàn sau khi SSH ghép command ở remote**.

Sử dụng **fixed remote commands**, dữ liệu qua stdin/format có schema và validate allowlist. Không thiết kế API remote execution chấp nhận text tùy ý như shell program.

### 16.5. Credential và dữ liệu nội bộ không nên xuất hiện trong logs

Những lệnh như `env`, `set`, `$env:*`, `ssh -v`, `ssh -G` và debug tracing có thể hiển thị hostnames, usernames, paths, proxy settings, token hoặc chi tiết authentication. Đừng bật logging thô trên job có secrets hoặc dán output đầy đủ lên hệ thống công khai.

Khi cần điều tra, giới hạn **tên biến và trường cần thiết**, redact đúng định dạng và tuân thủ policy của máy/organization.

### 16.6. Least privilege trên cả hai phía

Một công việc remote nên:

- Dùng đúng remote account, group và quyền filesystem cần thiết.
- Tránh chạy root/sudo không cần.
- Không dùng untrusted shell profile/config.
- Không cấp PTY, agent forwarding hoặc port forwarding khi không cần.
- Kiểm tra path nguồn/đích và xác minh chống ghi nhầm host.
- Không để credentials tồn tại lâu trong environment của process con.

## 17. Automation, cron, CI và container không giống interactive SSH login

Ví dụ người dùng đăng nhập bằng SSH thấy `python`, nhưng CI chạy:

```bash
# MẪU từ môi trường CI, không chạy tới host thật khi học.
ssh demo@build.example.org 'python --version'
```

thì báo `python: command not found`.

Đó có thể là do **non-interactive shell PATH** khác interactive login PATH, không phải Python đã bị xóa khỏi server.

### 17.1. Một CI step có environment riêng

Runner local có thể tạo shell với env riêng (secrets, proxy, working directory). Khi nó spawn `ssh`, SSH client nhận env của **runner shell**; nhưng remote SSH server sẽ cấp env **theo remote policy**. Không suy local CI env tự được copy sang remote.

Nếu nhiều CI steps tách process, `export` ở step trước cũng **không tự lan** sang step sau nếu CI không có cơ chế truyền biến tương ứng.

### 17.2. Interactive startup có thể thiếu trong remote command

Không dựa vào:

```bash
# Phản ví dụ về assumption:
ssh host 'my-alias-built-only-in-interactive-rc'
```

Nếu CLI cần setup, chọn **đường dẫn executable remote đã xác minh**, một launcher cố định hoặc tập environment cụ thể theo chính sách server. Không cần ép remote command thành interactive session với `-tt` chỉ để nhận aliases.

### 17.3. Cron/service trên remote là bối cảnh thứ ba

Bạn SSH vào server và thử lệnh thành công, nhưng daemon/cron job trên server vẫn lỗi. Vì daemon không nhất thiết là child của shell SSH đang mở: nó có **user, cwd, PATH, umask, locale, env và filesystem/mount namespace riêng**.

Chẩn đoán tại **service/runner context** (ví dụ systemd unit `Environment=` hoặc service config được phép), không chỉnh `~/.bashrc` rồi giả định mọi daemon sẽ cập nhật.

### 17.4. SSH khởi chạy container command tạo thêm lớp

```text
Local shell
   → SSH client/server
       → Remote shell
           → Container launcher
               → Container process
```

Nếu `docker exec`, Kubernetes `exec`, `kubectl` hoặc container runtime xuất hiện, mỗi tầng có thể có **argument parsing, user, PATH, cwd, locale và filesystem riêng**. Đặc biệt `localhost` trong container có thể chỉ **container network namespace**, không phải laptop hay remote host.

### 17.5. Script nhiều host cần phân tách cấu hình

Nên định nghĩa rõ:

| Thuộc tính | Local host | SSH remote host | Container/child khi có |
| --- | --- | --- | --- |
| Executable | Đường dẫn ssh client | Đường dẫn tool trên server | Đường dẫn tool trong image |
| Identity | Local user/runner | Remote SSH account | Container UID/service account |
| CWD | Workspace local | Remote cwd | Container working directory |
| Environment | Local runner env | Server session env | Runtime env riêng |
| PATH/locale | Local settings | Remote settings | Container settings |
| File paths | Local disk | Remote filesystem | Mount/image volume |
| Permissions | Local ACL/mode | Remote ACL/mode | UID map/mount policy |

Nếu pipeline gộp cả ba bối cảnh vào một biến tên `PATH` hoặc một chuỗi shell command, rất khó tái hiện và dễ chạy nhầm host.

## 18. Quy trình chẩn đoán: lệnh chạy ở máy nào và dùng shell gì?

Khi remote command không cho kết quả giống phiên SSH interactive, hãy dùng quy trình theo **ranh giới**, không thử sửa file startup hoặc `PATH` toàn server ngay lập tức:

```text
               Một lệnh remote thất bại
                          |
                  Xác nhận local shell
                  và SSH client thật
                          |
            Kiểm tra host config/host key
                          |
             Xác minh SSH transport/auth
                          |
              Remote identity và shell?
                          |
            Remote interactive / login / PTY?
                          |
               PATH, HOME, cwd, locale
                          |
            Quote/expand ở local hay remote?
                          |
            I/O/exit code/error source đúng?
                          |
             Sửa đúng nơi, thử lệnh chỉ đọc
```

### 18.1. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra ít tác động |
| --- | --- | --- |
| `ssh` không tìm thấy | Local shell/PATH thiếu SSH client | `command -v ssh` ở local Bash, `Get-Command ssh.exe` ở PowerShell |
| Remote hostname không phân giải | Local DNS/VPN/proxy/jump host | Xác minh client config và DNS theo policy |
| Host key changed | SSH endpoint identity hoặc rotation | Xác minh fingerprint **qua kênh tin cậy** |
| `Permission denied (publickey)` | Remote authentication/authorized keys | Đối chiếu user/key được phép, không in private key |
| Remote `pwd` khác local | Remote cwd độc lập | So `pwd` ở cả hai phía |
| `echo "$HOME"` trả local HOME | Local shell mở rộng trước khi gửi | Dùng quote để remote mở rộng `$HOME` |
| `>` tạo file trên laptop thay vì server | Redirection thuộc local shell | Xác định `>` ngoài hay trong remote command string |
| `grep` thiếu ở local nhưng remote có | Consumer của pipe chạy local | Đưa `| grep` vào remote command khi phù hợp |
| Remote `tool: command not found` | Remote PATH hoặc shell khác | `command -v tool`, xác định remote shell/launcher |
| Interactive SSH chạy được, `ssh host tool` lỗi | Startup files/interactive/non-login khác nhau | Kiểm tra `PATH`, shell, flags/cwd của remote command |
| `ssh -t` thay format output | PTY/terminal behavior | Thử không PTY khi cần parse stream |
| Remote script bị treo chờ input | Stdin của SSH/TTY/authentication | Xác định input protocol, đừng truyền password thô |
| Vòng lặp local bị ăn mất input | SSH client đọc stdin từ vòng lặp | Dùng `ssh -n` nếu remote không cần stdin |
| `LANG` ở server khác local | SSH env forwarding bị từ chối hoặc chưa cấu hình | Xem chính sách `SendEnv`/`AcceptEnv`, locale server |
| Remote terminal có mojibake | Locale/encoding/font/PTY | So raw bytes, `locale charmap`, terminal decoder |
| SSH thành công nhưng CI thất bại | Runner env/identity và non-interactive shell khác | Test đúng CI context, không dựa profile cá nhân |
| `scp` thành công, SSH command thất bại | SFTP-only account/forced command/shell policy | Xác định subsystem/policy; không tự bypass |
| `ssh host exit 7` nhưng pipeline trả `0` | Local pipeline status che ssh failure | Bash `PIPESTATUS` hoặc `pipefail` đúng chỗ |
| Command trả `255` | SSH client error **hoặc** remote exit 255 | Đọc lỗi đi kèm, không kết luận chỉ từ số |
| PowerShell `Invoke-Command` trả object khác local | Remote runspace serialization | Phân biệt deserialized object và live remote object |
| PowerShell `$using:` không sửa biến local | Truyền **giá trị** tới remote, không callback env | Parent nhận output/IPC rồi tự update |
| Một chương trình trong container thiếu file | Container filesystem/mount độc lập | Kiểm tra nơi file có mặt, không chỉ SSH host |
| Remote `localhost` trỏ sai service | Loopback của remote/container | Xem network namespace và forwarding được cấu hình |
| `sudo` không có PATH giống remote shell | Sudoers env reset/secure_path/identity | Kiểm tra đúng privileged context qua quy trình |

### 18.2. Bộ lệnh chẩn đoán chỉ đọc cho server Unix

Các lệnh sau minh họa một **remote command string POSIX-compatible** và yêu cầu host được cấp quyền. Không coi chúng là lệnh portable cho remote Windows PowerShell hoặc shell đặc thù:

```bash
ssh -T demo@build.example.org '
    printf "Remote identity: "
    whoami
    printf "Remote cwd: "
    pwd
    printf "Remote HOME: %s\n" "$HOME"
    printf "Remote PATH: %s\n" "$PATH"
    printf "Remote shell setting: %s\n" "${SHELL-UNSET}"
    command -v sh || :
'
```

Đoạn này không ghi file, nhưng **in PATH, HOME, identity và host context** có thể được xem là thông tin nội bộ. Không dán toàn bộ vào nơi công khai; khi cần chỉ kiểm tra **sự tồn tại của biến** thay vì in giá trị.

### 18.3. Không tin tuyệt đối vào `$SHELL`, `$0`, `whoami`

`$SHELL` có thể là login shell được cấu hình, `$0` phụ thuộc cách shell được gọi, và `whoami` là tên account theo OS. Kết hợp những dấu hiệu này với **SSH server setup/launcher policy, process info và behavior thực**, thay vì suy từ một chuỗi môi trường có thể bị thay.

### 18.4. Kiểm tra local command resolution trước

Trong Bash local:

```bash
command -v ssh || :
ssh -V
```

Trong PowerShell local:

```powershell
Get-Command -Name ssh.exe -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Các lệnh thông thường chỉ kiểm tra executable/version, không SSH tới host. `ssh -V` của OpenSSH thường in thông tin version lên **stderr**; script không nên coi chỉ stdout rỗng là lỗi.

### 18.5. Checklist trước khi vận hành

1. **Đúng endpoint:** hostname và host key đã được xác minh bằng nguồn tin cậy?
2. **Đúng identity:** account/role có tối thiểu quyền cần thiết, không sudo mặc định?
3. **Đúng launcher:** local Bash/PowerShell/CMD, SSH client version, remote shell/subsystem nào?
4. **Đúng thời điểm mở rộng:** `$VAR`, quotes, wildcard, `$(...)`, `>`, `<`, `|` thuộc local hay remote?
5. **Đúng môi trường:** remote `PATH`, `HOME`, locale, cwd, SSH env forwarding, tool config?
6. **Đúng I/O:** stdin có cần truyền không, PTY có cần không, stderr có tách biệt không?
7. **Đúng mã thoát:** check remote exit code, SSH client error và pipeline status?
8. **Đúng dữ liệu:** path local/remote, encoding/bytes, ownership/ACL và checksum?
9. **Đúng bảo mật:** không chuyển credentials qua command line, không bỏ host key/TLS validation, không bật agent forwarding bừa bãi?
10. **Đúng scope thay đổi:** cấu hình được đặt ở local client, remote account, remote service hay container theo nhu cầu thật?

### 18.6. Những thao tác không giải quyết bản chất vấn đề

- **Tắt SSH host key checking** vì remote command lỗi quoting.
- **Thêm PATH vào laptop** trong khi executable thiếu ở remote server.
- **`source ~/.bashrc` ở server** mà chưa biết shell, mode và behavior của file.
- **Dùng `ssh -tt` cho mọi CI command** khi mục tiêu là xử lý raw text/binary.
- **`sudo` cho toàn bộ remote script** để che lỗi ownership/path.
- **Đặt `NO_PROXY=*` hoặc bỏ kiểm tra TLS** khi mạng không đi được qua jump/proxy.
- **`eval` output từ server/CLI chưa tin cậy** để “đồng bộ environment”.

Các cách đó có thể làm vấn đề khó quan sát hơn và mở rộng ảnh hưởng bảo mật. Chỉ thay đúng ranh giới đã được xác minh.

## 19. Bài tập thực hành có lời giải

Các bài dưới đây dùng **host và path giả định**. Trừ khi được cấp quyền truy cập máy xa, hãy **phân tích câu lệnh trên giấy** thay vì chạy SSH, ghi file, đổi config hoặc chuyển dữ liệu thật.

### Bài 1 — Máy nào chạy `pwd`?

Trong local Bash:

```bash
pwd
ssh demo@build.example.org 'pwd'
```

**Đáp án:** `pwd` đầu chạy **ở local**. `pwd` trong remote command chạy **ở server** khi server hỗ trợ command đó. Hai kết quả không cần giống nhau và việc local đang ở thư mục dự án không tự đổi remote cwd.

### Bài 2 — Biến `$HOME` được mở rộng ở đâu?

```bash
# Nhập từ local Bash:
ssh demo@build.example.org echo "$HOME"
```

**Đáp án:** Dấu nháy kép **không chặn** Bash local mở rộng `$HOME`. SSH nhận argument đã có **giá trị HOME local**. Muốn remote shell mở rộng `$HOME`, đặt command string trong single quotes theo cú pháp Bash local:

```bash
ssh demo@build.example.org 'printf "%s\n" "$HOME"'
```

Ví dụ giả định remote shell hỗ trợ cú pháp POSIX.

### Bài 3 — `>` tạo file ở máy nào?

```bash
ssh demo@build.example.org 'printf "OK\n"' > local-output.txt
```

**Đáp án:** Dấu `>` nằm ngoài remote command string nên **local shell** mở/ghi `local-output.txt` tại local cwd. Đây là lệnh **có thể tạo hoặc ghi đè file cục bộ** nếu thực thi.

### Bài 4 — Làm thế nào để redirect trên server?

**Đáp án:** Trong local Bash, khi remote shell là POSIX-compatible:

```bash
# MINH HỌA: có tác dụng ghi file từ xa.
ssh demo@build.example.org 'printf "OK\n" > remote-output.txt'
```

Dấu `>` nằm **trong** phần remote command, nên remote shell xử lý. Tránh ghi vào file thật khi chưa biết remote cwd, quyền và khả năng file đã tồn tại.

### Bài 5 — `grep` nằm ở đâu?

```bash
ssh demo@build.example.org 'printf "alpha\nbeta\n"' | grep beta
```

**Đáp án:** `printf` chạy ở server, còn `grep` chạy ở **local**. Nếu máy local thiếu `grep` nhưng server có, lệnh vẫn có thể thất bại. Với:

```bash
ssh demo@build.example.org 'printf "alpha\nbeta\n" | grep beta'
```

thì cả hai lệnh dự kiến chạy **ở server**.

### Bài 6 — Tại sao `ssh host 'python --version'` không tìm thấy Python?

**Đáp án:** Có thể Python chỉ nằm trong **local PATH**, remote PATH thiếu executable hoặc remote command không chạy startup files như phiên interactive. Kiểm tra remote `command -v python`/đường tuyệt đối, remote shell và launcher; không chỉ sửa PATH của laptop.

### Bài 7 — Interactive SSH chạy được, remote command lỗi

**Câu hỏi:** Người dùng mở `ssh host`, rồi gõ `mytool` chạy được; nhưng `ssh host 'mytool'` báo `command not found`. Vì sao?

**Đáp án:** Hai phiên có thể khác **interactive/non-interactive, login mode, shell startup files và PATH**. `mytool` có thể là alias/function chỉ được định nghĩa trong interactive profile. Đối với automation, dùng executable path/launcher remote đã được xác minh thay vì ép load profile chưa được kiểm tra.

### Bài 8 — `ssh -t` có cấp quyền root không?

**Đáp án:** Không. `-t` chỉ **yêu cầu PTY**; nó có thể thay cách nhập/xuất và giúp tương tác với chương trình cần TTY nhưng không thay UID, sudoers, ACL hay quyền quản trị. Server cũng có thể từ chối PTY.

### Bài 9 — Khi nào nên dùng `ssh -T`?

**Đáp án:** Khi chạy remote command phục vụ automation **không cần terminal**, muốn tránh echo/format terminal và giữ stdout/stderr dễ xử lý. `-T` không tự bảo đảm output byte-exact: chương trình nguồn, encoding và đường xử lý local vẫn quan trọng.

### Bài 10 — Dữ liệu từ một local file vào remote stdin

```bash
ssh -T demo@build.example.org 'wc -c' < data-local.txt
```

**Đáp án:** Local shell đọc `data-local.txt` rồi đưa bytes vào stdin của SSH client; remote `wc -c` đếm bytes từ stdin. **Không cần** một file `data-local.txt` cùng tên trên server. Không dùng `-n` nếu mục tiêu là truyền stdin.

### Bài 11 — Vì sao `$?` trong pipeline có thể che lỗi SSH?

```bash
ssh demo@build.example.org 'some-command' | grep ok
echo "$?"
```

**Đáp án:** Trong Bash, `$?` ngay sau pipeline thường phản ánh **exit status của lệnh cuối `grep`** nếu không bật `pipefail`, không tự là remote exit status. Cần `PIPESTATUS` **ngay lập tức** hoặc `pipefail` trong shell/script phù hợp để quản lý lỗi của nhiều stage.

### Bài 12 — `ssh` trả code `255` chứng minh điều gì?

**Đáp án:** OpenSSH thường dùng `255` cho lỗi client/SSH (host key, network, auth), nhưng chỉ một số `255` **không chứng minh duy nhất** nguyên nhân vì remote command có thể cũng thoát với `255`. Phải xét stderr/diagnostics và ngữ cảnh.

### Bài 13 — `SendEnv` có bảo đảm biến xuất hiện trên server không?

**Đáp án:** Không. Client phải cho **gửi** (`SendEnv`/cơ chế phù hợp), SSH server phải **chấp nhận** (`AcceptEnv`), và remote launcher/policy có thể tiếp tục chỉnh environment. `export APP_MODE=dev` ở local không tự buộc remote nhận `APP_MODE`.

### Bài 14 — Tại sao `LANG` truyền từ laptop làm server báo warning?

**Đáp án:** Local có thể có locale `vi_VN.UTF-8`, nhưng server không cài locale đó. Khi SSH forwarding đưa tên locale tới server, tool phía server có thể báo warning hoặc dùng fallback. Kiểm tra `locale -a`/**runtime của server**; không khắc phục bằng cách đổi toàn bộ locale laptop.

### Bài 15 — `localhost` ở remote shell là đâu?

**Đáp án:** Thường là loopback của **server**, không phải laptop. Nếu lệnh chạy trong container phía server, nó có thể là loopback **của container network namespace**. Port forwarding được cấu hình rõ có thể thay đường network nhưng không đồng bộ filesystem/environment.

### Bài 16 — Vì sao `scp` thành công nhưng interactive `ssh` bị từ chối?

**Đáp án:** Account có thể được cấu hình **chỉ cho SFTP/subsystem** hoặc forced command, không được quyền shell login. Thành công của một protocol không cấp tự động quyền thực hiện protocol khác.

### Bài 17 — PowerShell `Invoke-Command` sửa biến ở đâu?

```powershell
# Ví dụ minh họa; yêu cầu session từ xa được cấu hình.
Invoke-Command -ComputerName 'server.example.org' -ScriptBlock {
    $env:APP_MODE = 'development'
}
```

**Đáp án:** Biến được sửa trong **remote process/runspace context** tương ứng, không tự ghi vào `$env:APP_MODE` của local PowerShell. Ngay cả với persistent PSSession, lifetime/scope còn phụ thuộc session và remote process.

### Bài 18 — `$using:` có đưa về quyền thay biến local?

**Đáp án:** Không. `$using:variable` thường đưa **giá trị local** vào remote script block theo cơ chế serialization/transport, không phải cấp remote quyền ghi biến local caller. Nếu parent cần cấu hình do remote tính toán, remote **trả dữ liệu**, parent validate và tự cập nhật.

### Bài 19 — Vì sao không tắt `StrictHostKeyChecking`?

**Đáp án:** SSH transport encryption vẫn cần xác minh **danh tính endpoint**. Tắt host key checking khiến client khó phát hiện kết nối tới server giả/khác, có thể che MITM hoặc DNS/jump-host sai. Nếu host key đổi, xác minh fingerprint qua kênh tin cậy rồi cập nhật đúng entry theo runbook.

### Bài 20 — Thiết kế một bước CI triển khai chỉ đọc trước khi chạy thật

**Tình huống:** CI ở máy Linux cần kiểm tra executable `appctl` trên server trước triển khai. Pipeline yêu cầu không in secrets, không dùng root và không phụ thuộc interactive `.bashrc`.

**Đáp án đề xuất:**

1. Xác minh SSH endpoint/host key, dùng remote service account có **quyền tối thiểu** và key/credential được runner cấp theo chính sách.
2. Xác định interpreter remote thực tế hoặc dùng launcher cố định; không assume Bash từ prompt.
3. Dùng remote command **chỉ đọc** và không phụ thuộc aliases:

   ```bash
   # Minh họa; host chỉ là ví dụ, cần approval trước kết nối.
   ssh -T -o BatchMode=yes demo@build.example.org \
       'command -v appctl && appctl --version'
   ```

   `BatchMode=yes` tránh SSH client yêu cầu tương tác xác thực thường gặp, nhưng không bảo đảm command ở server không tự chờ input.

4. Kiểm tra SSH **exit status** ngay sau lời gọi, không để pipeline local che status. Capture stderr ở kênh an toàn và redact thông tin nội bộ.
5. Nếu `appctl` chỉ có trong interactive `PATH`, cấu hình **đúng remote launcher/path** thay vì `source ~/.bashrc` hoặc `ssh -tt` một cách mù quáng.
6. Nếu cần biến môi trường, cấp theo **remote service/job policy**, không nhúng token vào remote command string.
7. Đối chiếu user/host/cwd bằng lệnh chỉ đọc và xác minh có quyền triển khai trước khi bước ghi dữ liệu được cho phép.
8. Khi chuyển artifact, dùng kênh phù hợp (`scp`/`sftp`) và xác minh checksum/path/permission trước khi kích hoạt workload.

**Tiêu chí đạt:** CI biết chính xác **client local nào, remote identity nào, remote shell nào**, lệnh chạy ở đâu, output/exit status được xử lý ra sao và credentials được bảo vệ.

## 20. Ghi nhớ

- **Shell cục bộ và shell máy từ xa không phải một process/environment dùng chung.** SSH client chạy ở local, SSH server khởi chạy command/session phía server. Mỗi bên có filesystem, cwd, quyền, `HOME`, `PATH`, locale và danh tính riêng.
- **Local shell phân tích command trước khi SSH gửi.** Biến `$VAR`, wildcard, command substitution, quotes và redirect/pipeline có thể được xử lý ở **local**, rồi remote shell/launcher diễn giải lần nữa. Viết rõ ranh giới để tránh chạy nhầm host và injection.
- **`ssh host` khác `ssh host 'command'`.** Interactive/login/non-interactive là những trạng thái khác nhau; shell startup files và `PATH` có thể khác. Không tự coi remote shell luôn là Bash.
- **`localhost` của remote shell là loopback của server.** Container và port forwarding có ranh giới network riêng; không tự đồng bộ dịch vụ local và remote.
- **PTY không phải quyền hoặc login shell.** `ssh -t` yêu cầu terminal ở server; `ssh -T` tắt PTY. PTY có thể ảnh hưởng echo, encoding, control sequences và stream separation, nên automation cần quyết định rõ.
- **SSH chuyển stdin/stdout/stderr và mã thoát, không tự chuyển toàn bộ environment.** `SendEnv` cần server `AcceptEnv` tương ứng; `export` ở local không tự làm server nhận biến. `255` thường là SSH client error nhưng phải kết hợp logs.
- **Local redirection khác remote redirection.** `ssh host 'cmd' > output` ghi file local; `ssh host 'cmd > output'` ghi file remote nếu shell hỗ trợ. Tương tự, pipe ngoài remote command chạy consumer ở local.
- **Không mặc định mọi SSH session đọc profile giống nhau.** Non-interactive command có thể thiếu aliases, PATH của shell tương tác hoặc locale yêu cầu. Cấu hình launcher/job chính xác, không tự source profile chưa kiểm tra.
- **SFTP/SCP chuyển file, SSH command chạy code.** Chúng có thể dùng cùng transport/identity nhưng được phép khác nhau; `scp` hiện đại có thể dùng SFTP mặc định. Xác minh file content, owner, ACL và destination.
- **PowerShell remoting có remote runspace/serialization.** `Invoke-Command`, `Enter-PSSession`, `$using:` và native `ssh.exe` không có cùng quy tắc process/scope. Remote không thể tự sửa biến environment trong local PowerShell caller.
- **SSH host key và account permissions là các lớp bắt buộc.** Không tắt xác minh host key/TLS để che lỗi và không dùng root/sudo, agent forwarding hoặc PTY quá mức cần thiết.
- **Trong CI/service/container có thể có ba hoặc nhiều môi trường độc lập.** Kiểm tra đúng launcher, identity, remote shell, stdout/stderr và path ở mỗi lớp thay vì dựa kết quả từ terminal cá nhân.
- **Chẩn đoán bằng những bước chỉ đọc trước.** Xác minh local executable, SSH config/host identity, remote identity/cwd/PATH/locale, vị trí expansion và exit status; chỉ sau đó mới sửa đúng scope.

## Tài liệu tham khảo

Các tài liệu sau là nguồn tham chiếu về **semantics của công cụ**; các option có thể thay đổi theo phiên bản OpenSSH, PowerShell và shell thực tế:

- [OpenSSH ssh(1)](https://man.openbsd.org/ssh.1): remote command, stdin, PTY (`-t`/`-T`), `-n`, `-G`, exit status.
- [OpenSSH ssh_config(5)](https://man.openbsd.org/ssh_config.5): `Host`, `HostName`, `SendEnv`, `SetEnv`, `ProxyJump`, identity/forwarding.
- [OpenSSH sshd_config(5)](https://man.openbsd.org/sshd_config.5): `AcceptEnv`, `ForceCommand`, PTY policy, `PermitUserEnvironment`.
- [OpenSSH scp(1)](https://man.openbsd.org/scp.1): truyền file, local/remote path và khác biệt SFTP/legacy SCP.
- [OpenSSH sftp(1)](https://man.openbsd.org/sftp.1): SFTP subsystem và thao tác trên remote filesystem.
- [GNU Bash Manual — Shell Command Language](https://www.gnu.org/software/bash/manual/bash.html): quoting, parameter expansion, pipelines, shell execution environment và startup files.
- [Microsoft Learn — about_Remote](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_remote): PowerShell remoting và các cơ chế session.
- [Microsoft Learn — about_Remote_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_remote_variables): `$using:` và xử lý giá trị ở remote session.
- [Microsoft Learn — Invoke-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/invoke-command): thực thi script block từ xa qua các parameter sets/transport hỗ trợ.
- [Microsoft Learn — Enter-PSSession](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/enter-pssession): interactive remote PowerShell session.
- [Microsoft Learn — PowerShell remoting over SSH](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/ssh-remoting-in-powershell): yêu cầu SSH server/subsystem và cơ chế remoting.

**Kết luận:** Hãy đặt câu hỏi **“ai parse dòng lệnh, process nào chạy, trên host nào, với environment và identity nào?”** trước khi viết SSH command hoặc PowerShell remoting. Khi xác định được ranh giới đó, các vấn đề `PATH`, quoting, redirect, locale, stdin/stdout và mã thoát sẽ dễ chẩn đoán hơn, đồng thời giảm nguy cơ ghi nhầm file hoặc lộ credentials.
