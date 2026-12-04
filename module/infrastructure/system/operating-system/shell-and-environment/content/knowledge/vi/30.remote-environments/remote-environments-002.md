# SSH tương tác và chạy một lệnh không tương tác

## 1. Cùng một máy chủ, vì sao gõ lệnh sau khi SSH lại khác chạy lệnh trực tiếp?

Một người dùng đăng nhập vào một máy Linux được cấp quyền bằng SSH:

~~~bash
# Minh họa. Thay example-host bằng host đã được cấp phép.
ssh student@example-host
~~~

Sau khi xác thực thành công, họ có shell tương tác trên máy từ xa, có thể kiểm tra <code>pwd</code>, <code>PATH</code>, gọi chương trình và thoát bằng <code>exit</code>. Nhưng khi tự động hóa, người đó thử:

~~~bash
# Minh họa cách gọi một command không tương tác.
ssh student@example-host 'command -v example-tool'
~~~

Lệnh có thể không tìm thấy <code>example-tool</code>, dù vừa dùng được trong phiên tương tác. Hoặc một lệnh từ xa chờ nhập dữ liệu, cho output lẫn ký tự màu, trả mã lỗi khác mong đợi, hay đọc biến môi trường mà máy gọi SSH không truyền sang.

**Đây không phải là một mâu thuẫn:** hai cách gọi SSH có thể khởi tạo **shell, terminal, stdin/stdout/stderr, startup files, environment và vòng đời process khác nhau**.

Bài **“SSH tương tác và chạy một lệnh không tương tác”** thuộc chương **Môi trường từ xa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, mã thoát, script và tiến trình; đồng thời phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra. Bài này liên kết các kiến thức ấy với **SSH client, remote shell, PTY và cách thực thi command qua mạng**.

**Mục tiêu học tập:**

1. Giải thích sự khác nhau giữa <code>ssh user@host</code> và <code>ssh user@host 'command'</code>.
2. Phân biệt **SSH session**, **interactive shell**, **login shell** và **pseudo-terminal (PTY)**.
3. Biết khi nào dùng <code>-t</code>, <code>-T</code>, <code>-n</code>, <code>BatchMode</code> và các tùy chọn liên quan.
4. Hiểu rõ **hai tầng parsing**: local shell trước, remote shell sau; không làm lộ bí mật hoặc tạo command injection.
5. Chẩn đoán <code>PATH</code>, cwd, <code>HOME</code>, startup files, locale và biến môi trường trong remote execution.
6. Giữ riêng stdin, stdout, stderr; hiểu exit code từ SSH khác với kết quả nghiệp vụ như thế nào.
7. Thiết kế remote job có input tường minh, không cần người trả lời prompt, có timeout/cleanup và không lặp gây hại.
8. Dùng xác thực khóa và **host-key verification** đúng chuẩn an toàn, không vô hiệu hóa kiểm tra host để “sửa” automation.
9. Biết những khác biệt khi gọi SSH từ Bash, PowerShell, CMD/Windows và qua CI.

**Phạm vi an toàn:** các ví dụ <code>ssh ...</code> chỉ là mẫu hướng dẫn trừ khi có máy chủ thử nghiệm được cấp phép. Không tự kết nối host thật, sửa <code>sshd_config</code>, cấp quyền sudo, bật forwarding hoặc thay host keys trong bài thực hành. Phân tích kỹ thuật không đồng nghĩa quyền truy cập được cấp.

## 2. Kiến trúc: SSH client không phải remote shell

SSH là giao thức để thiết lập kết nối được xác thực và mã hóa giữa **client** và **server**, sau đó có thể yêu cầu mở các channel để chạy shell, chạy command, truyền dữ liệu hoặc những tác vụ SSH khác được server cho phép.

~~~mermaid
flowchart LR
    U["Người dùng hoặc CI job"] --> L["Local shell: Bash/PowerShell/CMD"]
    L --> C["SSH client trên máy local"]
    C -->|"Kết nối SSH đã xác thực và kiểm tra host key"| S["SSH server (sshd)"]
    S --> P{"Request: shell hay exec?"}
    P -->|"shell"| I["Shell từ xa, thường dùng tương tác"]
    P -->|"exec"| E["Command qua shell/program từ xa"]
    I --> O["stdout/stderr, stdin, exit status"]
    E --> O
    O --> C
~~~

**Những điểm không nên đánh đồng:**

- **Local shell** giải thích lệnh mà bạn nhập, mở rộng biến, quote và redirection **trước khi gọi ssh client**.
- **SSH client** giao tiếp với SSH server; nó không tự biết cách diễn giải mọi cú pháp Bash của hệ từ xa.
- **SSH server** xác thực và ủy quyền phiên, quyết định shell/command/request có được phép hay không.
- **Remote shell/program** thực hiện những phép mở rộng biến, tìm executable, đọc config và xử lý pipeline **trong ngữ cảnh remote**.
- **Đường truyền SSH** mang dữ liệu/exit status theo channel; nó không tự đảm bảo command phù hợp để chạy không tương tác.

### 2.1. Một kết nối có thể mở nhiều loại channel

Trong SSH, shell interactive và exec request là hai cách sử dụng **session channel**. Các chức năng như SFTP, forwarding và port tunnels có cách dùng SSH khác, không nên xem một port-forwarding channel là một phiên shell. Một số server có thể giới hạn lệnh qua <code>ForceCommand</code> hoặc authorized-keys restrictions.

### 2.2. Remote identity là identity phía server

Khi dùng <code>ssh student@example-host</code>, user account và permissions của remote process được quyết định ở **máy chủ** và cơ chế xác thực/ủy quyền của nó, không phải do local <code>$USER</code> hay <code>HOME</code> quyết định. Cùng tên user trên local và remote cũng không đảm bảo cùng UID/GID hoặc filesystem.

## 3. ssh user@host: đăng nhập vào shell

Một cách gọi SSH không chỉ định command:

~~~bash
ssh student@example-host
~~~

trên OpenSSH thường yêu cầu **shell session** trên host đích. Nếu local stdin là terminal và cấu hình cho phép, client thường yêu cầu cấp **pseudo-terminal** để làm việc tương tác: gõ lệnh, xem prompt, sử dụng editor CLI, job control và nhận tín hiệu bàn phím.

~~~text
Local terminal
  user gõ: ssh student@example-host
      |
      v
SSH client <--- SSH connection ---> SSH server
                                      |
                                      v
                                Remote shell + PTY
                                      |
                                      v
                                prompt / commands
~~~

**Cần nhớ:**

- Shell được chọn dựa trên tài khoản/thiết lập phía remote, không nhất thiết là Bash.
- Khi client yêu cầu shell không kèm remote command, OpenSSH server thường chạy login shell; startup behavior còn tùy shell/sshd/PAM/config.
- Có thể không có PTY nếu local không có terminal, server không cho phép hoặc client chọn khác.
- Một prompt đẹp không chứng minh được user có quyền cao hay các biến environment giống local.
- <code>exit</code> kết thúc remote shell; local shell vẫn còn và không nhận trực tiếp các biến vừa <code>export</code> ở remote.

### 3.1. Một phiên shell có trạng thái thay đổi theo thời gian

Nếu trong remote shell bạn chạy:

~~~bash
export LESSON_MODE=manual
cd /tmp
~~~

những thay đổi đó thuộc **remote shell process** và có thể được những remote child processes kế thừa. Khi thoát SSH, chúng không tự quay về local shell. Một lần SSH tiếp theo thường tạo session/process mới, không tự kế thừa mọi trạng thái bạn vừa sửa trong shell trước.

**Ngoại lệ thực tế:** lệnh trong session có thể sửa file cấu hình, tạo service hoặc process nền, và những tác động bên ngoài đó có thể tồn tại. SSH logout không phải filesystem transaction hay thao tác rollback.

## 4. ssh user@host 'command': một exec request không tương tác

Khi có remote command, ví dụ:

~~~bash
ssh student@example-host 'id -un'
~~~

SSH client yêu cầu server chạy **command**, thay vì yêu cầu một interactive shell prompt. Trong OpenSSH thông dụng, server thường dùng **shell đăng ký của tài khoản đích với tùy chọn <code>-c</code>** để diễn giải command string. Mặc định, không cấp PTY cho remote command trừ khi option/config yêu cầu.

### 4.1. Khác biệt cốt lõi

| Thuộc tính | <code>ssh student@host</code> | <code>ssh student@host 'command'</code> |
| --- | --- | --- |
| Ý định | Phiên làm việc có thể nhập tiếp lệnh | Thực hiện một command/request đã cung cấp |
| Remote request | Shell | Exec |
| Remote shell mode điển hình | Login/interactive khi có PTY | Noninteractive, thường non-login |
| PTY mặc định | Thường được yêu cầu khi local có TTY | Thường không được yêu cầu |
| stdin | Người dùng gõ trên terminal hoặc nguồn được nối | Local stdin/pipe/file nếu chưa redirect |
| stdout/stderr | Dành cho tương tác/PTY có thể gộp đặc tính streams | Thường là streams qua SSH, thuận tiện cho log/data |
| Startup/profile | Theo shell/login/session | Theo shell exec/noninteractive và cấu hình |
| Vòng đời | Đến khi shell kết thúc | Đến khi remote command/session kết thúc |
| Dùng trong CI | Không phải lựa chọn mặc định | Thường phù hợp hơn nếu command không hỏi |

**“Remote command” không có nghĩa SSH không cần xác thực**. SSH client có thể cần passphrase, password, host-key confirmation, keyboard-interactive authentication hoặc agent. Cần thiết kế riêng những bước này cho job unattended.

### 4.2. Không có một “môi trường chuẩn duy nhất của SSH”

Shell được cấu hình trên remote có thể là <code>bash</code>, <code>zsh</code>, <code>dash</code>, <code>fish</code>, <code>PowerShell</code> hoặc một chương trình khác. OpenSSH là phổ biến, nhưng server có thể áp command restrictions, chroot, PAM, ForceCommand hoặc container entrypoint. Không dùng bảng trên như hợp đồng tuyệt đối cho mọi triển khai SSH.

## 5. Bốn yếu tố tách biệt: login, interactive, PTY và command

Hãy xem bốn biến độc lập về mặt khái niệm:

1. **Login shell:** shell startup theo chế độ login; có thể đọc login profile.
2. **Interactive shell:** shell đang chấp nhận tương tác người dùng theo quy tắc riêng.
3. **PTY:** thiết bị terminal giả được cấp cho remote session; ảnh hưởng line discipline và chương trình xử lý TTY.
4. **Remote exec command:** request chạy một command string thay vì một shell session không có command.

Một trường hợp có thể **noninteractive nhưng vẫn có PTY** khi bạn ép dùng <code>ssh -t host 'command'</code>. Một chương trình vẫn có thể được chạy trong **interactive shell nhưng stdout không phải TTY** nếu redirect output.

### 5.1. Dấu hiệu ở Bash remote

Trong Bash, nếu muốn **quan sát** mode, có thể dùng:

~~~bash
case $- in
    *i*) printf 'interactive Bash\n' ;;
    *)   printf 'noninteractive Bash\n' ;;
esac

if [[ -t 0 ]]; then
    printf 'stdin is a TTY\n'
else
    printf 'stdin is not a TTY\n'
fi
~~~

Cờ <code>i</code> thuộc **Bash**, không phải dấu hiệu của mọi shell. <code>[[ -t 0 ]]</code> hỏi về file descriptor stdin, không hỏi “có người đang rảnh gõ phím hay không”.

### 5.2. Vì sao cùng user nhưng PATH khác?

Một interactive login shell có thể đọc profile và thiết lập version manager/SDK trong PATH. Một remote exec request có thể dùng shell non-login/noninteractive với **quy tắc startup khác**. Ngoài ra <code>sshd</code>, PAM, account shell, system configs và command launcher có thể đặt PATH/HOME/locale.

Không khẳng định remote exec **luôn** bỏ <code>~/.bashrc</code>: Bash có hành vi đặc thù khi nhận biết được chạy noninteractive qua remote shell daemon, và một số triển khai/config cũng có cơ chế riêng. Cách đúng là **đo chính process đích và tránh phụ thuộc profile interactive trong automation**.

## 6. PTY: có ích cho thao tác người dùng, có thể gây hại với dữ liệu máy đọc

Khi request PTY, phía remote thường nhìn thấy một **terminal device**, và remote line discipline có thể biến đổi một số ký tự/luồng theo terminal settings. Điều này phù hợp cho shell tương tác, các tiện ích cần terminal hoặc giao diện toàn màn hình, nhưng không phải mặc định lý tưởng cho truyền dữ liệu.

### 6.1. PTY làm đổi output như thế nào?

Một số ứng dụng phát:

- ANSI escape sequences/màu sắc hoặc progress bar.
- Ký tự CR để ghi đè dòng.
- Output theo số cột terminal hoặc chế độ pager.
- Echo input/tín hiệu từ terminal line discipline.
- Trộn đặc tính stdout/stderr qua PTY thay vì giữ hai kênh rõ.

Vì vậy, khi truyền JSON/CSV, binary hoặc output cần so byte, **không cấp PTY nếu không cần**.

### 6.2. TTY không phải chứng cứ authorization

Có PTY không làm user trở thành root, không thay sudoers hay cấp file permissions. Một chương trình yêu cầu terminal để hỏi password có thể vẫn thất bại nếu credentials/policy không cho phép. Ép PTY chỉ để tránh một lỗi login/prompt trong CI thường che vấn đề thiết kế, thay vì giải quyết nó.

## 7. -t, -tt và -T: yêu cầu hoặc tắt pseudo-terminal

OpenSSH client có những tùy chọn thường gặp:

~~~bash
# Mặc định với remote command: thường không yêu cầu PTY.
ssh student@example-host 'id -un'

# Yêu cầu PTY cho remote session/command.
ssh -t student@example-host 'tty'

# Cưỡng chế yêu cầu PTY hơn một lần, tùy client/server.
ssh -tt student@example-host 'tty'

# Tắt PTY allocation kể cả khi cấu hình khác yêu cầu.
ssh -T student@example-host 'id -un'
~~~

Các lệnh chỉ mang tính minh họa và cần host được cấp quyền.

| Flag | Ý nghĩa trong OpenSSH | Nên dùng khi |
| --- | --- | --- |
| Không có flag | PTY tự động thường dựa vào shell/command và local terminal | Mặc định cơ bản |
| <code>-t</code> | Yêu cầu cấp pseudo-terminal | Remote command thực sự cần giao diện terminal |
| <code>-tt</code> | Force TTY allocation ở mức cao hơn | Đã hiểu chính xác yêu cầu terminal và hệ quả |
| <code>-T</code> | Không yêu cầu pseudo-terminal | Remote automation/logs/stream data |

### 7.1. Vì sao -t đôi khi vẫn báo không cấp PTY?

Một số phiên SSH được gọi từ job không có local stdin TTY, nên <code>ssh -t</code> có thể cảnh báo về không thể cấp pseudo-terminal tự động từ ngữ cảnh hiện có. <code>-tt</code> ép request trong các tình huống mà client vẫn cho phép, nhưng **không bảo đảm server đồng ý** hoặc ứng dụng đích hoạt động đúng.

Server có thể đặt <code>PermitTTY no</code>, authorized-key restrictions hoặc ForceCommand. Không nên cố vượt qua hạn chế PTY của tổ chức.

### 7.2. Đừng ép PTY chỉ để giải quyết sudo prompt

Một lỗi quen thuộc:

~~~text
sudo: a terminal is required to read the password
~~~

Tùy sudo policy, một chương trình có thể yêu cầu TTY/đầu vào xác thực. <code>ssh -t host 'sudo ...'</code> đôi khi thay được triệu chứng, nhưng không khiến command trở thành **noninteractive đúng nghĩa**. CI không có người nhập password vẫn có thể treo.

Thiết kế đúng là xác định privilege cần thiết, dùng credential/policy được cấp và một giao diện không cần prompt. Sẽ phân tích với <code>sudo -n</code> ở phần sau.

### 7.3. Tắt PTY để bảo toàn output có cấu trúc

~~~bash
# Minh họa remote script/command chỉ đọc với output dạng text.
ssh -T student@example-host '/usr/bin/id -un'
~~~

Nếu lệnh đích trả JSON, hãy để stdout là JSON sạch, gửi chẩn đoán vào stderr và không thêm shell startup output. Với binary stream cần kiểm tra cả đường client/server và command thật sự phát bytes, không dùng PTY hoặc line-oriented text filters.

## 8. -n, StdinNull và câu chuyện stdin của ssh client

Mặc định, <code>ssh</code> có thể đọc **stdin từ process local** rồi truyền qua remote session/channel. Điều này hữu ích khi gửi file hoặc script, nhưng nguy hiểm nếu remote command không cần input.

~~~bash
# -n làm ssh nhận EOF thay vì đọc stdin của caller.
ssh -n student@example-host '/usr/bin/id -un'

# Một cách viết khác theo shell Unix:
ssh -T student@example-host '/usr/bin/id -un' </dev/null
~~~

Trong OpenSSH, <code>-n</code> thường chuyển stdin sang <code>/dev/null</code>. Một số cấu hình dùng tùy chọn <code>StdinNull yes</code> với ý nghĩa liên quan.

### 8.1. Vì sao ssh trong vòng while read có thể “nuốt” các dòng sau?

Đây là một lỗi Bash kinh điển:

~~~bash
while IFS= read -r host; do
    # Không khuyến nghị: ssh có thể đọc từ cùng stdin.
    ssh "$host" 'hostname'
done < hosts.txt
~~~

<code>read</code> và <code>ssh</code> đang **dùng chung file descriptor stdin**. Khi <code>ssh</code> đọc từ đó, nó có thể tiêu thụ những dòng lẽ ra dành cho vòng lặp, khiến các hosts sau bị bỏ qua.

Nếu remote command **không cần stdin**:

~~~bash
while IFS= read -r host || [[ -n $host ]]; do
    [[ -n $host ]] || continue

    # Chỉ chạy với hostnames đã được xác thực/allowlist.
    ssh -n -T "$host" '/usr/bin/hostname'
done < hosts.txt
~~~

Lệnh <code>-n</code> giúp SSH không đọc dữ liệu đầu vào của vòng lặp. Tuy nhiên, ví dụ này không tự an toàn với danh sách host chưa tin: cần validate hostnames/SSH config, tránh argument injection, kiểm soát timeout và xác định có được phép kết nối đến các hosts đó không. Trong workflow thật, cần capture exit status của **từng** host; nếu không, lỗi của những iteration trước có thể bị che bởi iteration cuối.

### 8.2. Không dùng -n khi bạn định truyền dữ liệu qua stdin

~~~bash
# Mẫu truyền text vào remote stdin, không dùng -n.
printf 'sample\n' | ssh -T student@example-host 'wc -l'
~~~

Local <code>printf</code> phát text; SSH chuyển stdin tới chương trình <code>wc</code> ở remote. Nếu thêm <code>-n</code>, input của remote có thể bị cắt thành EOF và số đếm sai.

**Quy tắc:** chọn rõ một trong hai hợp đồng: *remote command không cần stdin* thì ngắt stdin; *remote command xử lý stream* thì chủ động nối đúng producer và bảo toàn bytes/EOF.

### 8.3. -N khác hoàn toàn -n

OpenSSH phân biệt **chữ hoa/chữ thường**:

- <code>-n</code>: chuyển stdin để client không đọc input local.
- <code>-N</code>: không yêu cầu thực thi remote command; thường dùng khi thiết lập forwarding/tunnel.

Không dùng <code>-N</code> để “chạy một lệnh không tương tác”: nó được thiết kế cho một mục đích SSH khác.

## 9. SSH forwarding dữ liệu: điều gì xảy ra với stdout và stderr?

Nếu remote command không dùng PTY, OpenSSH có thể chuyển remote stdout và stderr về **những streams tương ứng** của ssh client. Đây là cơ sở để dùng SSH trong pipelines hoặc capture kết quả vào file.

~~~bash
# Tên lệnh chỉ minh họa, command đã được cấp quyền.
ssh -T student@example-host 'some-command' > result.txt 2> diagnostics.log
~~~

Ở đây:

- Redirection <code>></code> và <code>2></code> được **local shell** thực hiện.
- File <code>result.txt</code> và <code>diagnostics.log</code> được tạo ở **máy local**.
- Remote command nhận environment/cwd của remote, không tự chuyển cwd của local.
- Lệnh có thể thất bại trước khi chạy remote, ví dụ xác thực/transport lỗi, nhưng stderr local vẫn có thể chứa chẩn đoán của SSH.

**Cảnh giác:** dấu <code>></code> thường ghi đè file. Không chạy mẫu trên vào file đang chứa dữ liệu quan trọng; dùng workspace thử nghiệm, path được kiểm soát và chính sách lưu log phù hợp.

### 9.1. Nếu cấp PTY, stderr có thể không tách riêng như kỳ vọng

Với PTY, nhiều chương trình remote ghi vào thiết bị terminal; remote line discipline và cách gắn streams có thể khiến stdout/stderr **không còn được giữ như hai stream độc lập theo ý nghĩa app**. Đặc biệt không nên xem <code>ssh -tt ... >data 2>errors</code> là bảo đảm data hoàn toàn sạch.

### 9.2. Redirection local khác redirection remote

So sánh hai trường hợp:

~~~bash
# Redirect ở LOCAL shell:
ssh -T student@example-host 'printf "ok\n"' > local-result.txt

# Redirect nằm trong remote command string:
ssh -T student@example-host 'printf "ok\n" > remote-result.txt'
~~~

Ở lệnh thứ nhất, local shell tạo <code>local-result.txt</code>. Ở lệnh thứ hai, **remote shell** xử lý dấu <code>></code> và tạo <code>remote-result.txt</code> tương đối với remote cwd.

Đây là khác biệt quan trọng khi job “thành công” nhưng bạn tìm mãi không thấy artifact trong workspace của CI.

### 9.3. Dòng stderr không thay thế exit status

SSH có thể in cảnh báo host key, timeout hoặc diagnostics trên stderr. Remote command cũng có thể ghi warning ra stderr nhưng vẫn trả 0. Vì vậy:

- Kiểm tra exit status.
- Phân biệt SSH transport/authentication với lỗi app từ xa.
- Nếu cần structured data, áp dụng schema và validation cho stdout.
- Không parse một dòng thông báo SSH bằng ngôn ngữ người dùng làm API duy nhất.

## 10. Exit code: ssh trả về kết quả của tầng nào?

Khi remote command chạy thành công ở mức giao thức, OpenSSH client thường trả lại **exit status của remote command/session**.

~~~bash
# Giả sử host được cấp quyền, remote shell hiểu cú pháp exit:
ssh -T student@example-host 'exit 7'
rc=$?
printf 'ssh command exit: %s\n' "$rc"
~~~

Nếu remote command kết thúc bằng status 7 và transport/channel hoạt động bình thường, local <code>ssh</code> thường trả 7.

### 10.1. Mã 255 có thể gây nhập nhằng

OpenSSH client thường trả <code>255</code> khi có lỗi ở **client, kết nối, xác thực, giao thức hoặc SSH session**. Nhưng remote program cũng có thể trả 255. Chỉ nhìn exit status 255 **không đủ** để khẳng định đó là transport failure thay vì exit 255 của remote application.

Chẩn đoán nên kết hợp:

1. Exit status của SSH client.
2. Log/diagnostics ở tầng SSH (giới hạn thông tin nhạy cảm).
3. Kết quả và error schema ở remote.
4. Xác nhận command đã thực sự bắt đầu hay chưa khi việc phân biệt quan trọng.

### 10.2. Không để logging che status

~~~bash
if ssh -n -T student@example-host '/usr/bin/true'; then
    printf 'Remote command succeeded\n'
else
    rc=$?
    printf 'Remote command or SSH failed: %s\n' "$rc" >&2
fi
~~~

Đoạn này capture status ở nhánh <code>else</code> khi command thất bại, không đặt một lệnh <code>printf</code> giữa SSH và lúc đọc <code>$?</code>. Nhưng ví dụ chỉ log status, chưa tự phân loại nguyên nhân chi tiết.

### 10.3. Nếu có local pipe, còn một lớp status

~~~bash
ssh -n -T student@example-host 'some-command' | grep 'READY'
~~~

Nếu dùng Bash, exit status mặc định của pipeline thường lấy từ **stage cuối** (<code>grep</code>) và có thể che lỗi <code>ssh</code>. <code>set -o pipefail</code> thay semantics này; nếu cần code của từng chặng thì phải lấy <code>PIPESTATUS</code> ngay sau pipeline.

**Không bật <code>pipefail</code> rồi coi mọi nonzero là một loại lỗi:** <code>grep</code> có thể trả 1 khi không có match, còn SSH có lỗi auth/transport hoặc remote exit code. Job cần hiểu những contract này.

### 10.4. SSH không chứng minh tác vụ nền đã hoàn tất

~~~bash
# Minh họa lỗi thiết kế: remote shell có thể chỉ start child rồi kết thúc.
# ssh host 'start-background-task &'
~~~

Một SSH client trả 0 khi remote shell đã thoát **không phải bằng chứng** remote job nền được quản lý và đã hoàn thành thành công. Child có thể còn chạy, dừng khi session đóng hoặc mất stdout/stderr tùy cách khởi động.

Với remote automation cần chờ completion, dùng job manager/service và giao thức kiểm tra kết quả rõ thay vì dựa vào dấu <code>&</code> hoặc thông báo “Started”.

## 11. Local shell và remote shell: hai lần parse khác nhau

Hãy nhìn lệnh này từ một Bash local:

~~~bash
ssh student@example-host 'printf "%s\n" "$HOME"'
~~~

**Lớp 1 — local Bash:** dấu nháy đơn bảo vệ toàn bộ remote command string, nên local <code>$HOME</code> không được mở rộng. Local shell truyền command string vào <code>ssh</code>.

**Lớp 2 — SSH/remote shell:** phía server nhận string và chạy nó theo shell/command policy. Nếu remote shell tương thích POSIX với cú pháp ví dụ, <code>$HOME</code> được mở rộng từ **môi trường remote**.

Nếu bạn dùng double quotes ở local:

~~~bash
# Local Bash mở rộng $HOME trước khi gửi SSH:
ssh student@example-host "printf '%s\n' \"$HOME\""
~~~

khi đó remote command string có thể chứa **đường dẫn HOME của máy local**, không phải HOME remote. Đây là lỗi logic tiềm ẩn, đôi khi trở thành vấn đề bảo mật nếu text đầu vào chưa tin cậy được chèn vào command.

### 11.1. Một bảng phân biệt chỗ diễn giải

| Thành phần | Được xử lý ở đâu nếu viết ở ngoài dấu nháy remote? | Nếu nằm bên trong remote command string? |
| --- | --- | --- |
| <code>$HOME</code> trong Bash local | Local Bash có thể expand | Remote shell có thể expand |
| <code>$(pwd)</code> | Local Bash nếu không được quote | Remote shell nếu text đến nguyên vẹn |
| <code>*</code> glob | Local shell theo ngữ cảnh | Remote shell hoặc tool nếu còn glob |
| <code>></code> redirection | Local shell nếu nằm ngoài command argument | Remote shell nếu nằm trong string |
| <code>|</code> pipeline | Local shell nếu ngoài quotes | Remote shell nếu nằm trong string |
| <code>PATH</code> lookup | Tìm local <code>ssh</code> | Tìm remote executable |
| <code>~</code> | Local tilde expansion khi hợp lệ | Remote shell có thể mở rộng nếu syntax phù hợp |

**Chỉ dẫn:** chỗ nào parse text quyết định **máy nào đọc file, máy nào chạy command và quyền của process nào được áp dụng**.

### 11.2. SSH nhận command string, không phải remote argv chuẩn hóa

Một ngộ nhận nguy hiểm là:

~~~bash
ssh student@example-host some-tool "$argument"
~~~

sẽ đảm bảo <code>$argument</code> là **một argument nguyên vẹn khi tới remote tool**. Với OpenSSH, những arguments sau hostname có thể được **ghép thành một remote command string** để server/remote shell diễn giải lại. Local quoting giữ argument khỏi local shell, nhưng không tự bảo vệ nó khỏi **remote parsing**.

Nếu <code>$argument</code> chứa whitespace, quote, dấu chấm phẩy, dollar sign, backtick, command substitution syntax hoặc newline, hành vi remote có thể đổi ngoài ý muốn.

**Không truyền dữ liệu chưa tin cậy bằng cách nối thẳng vào remote command string.** Dùng interface an toàn hơn: remote script cố định, data qua stdin/SFTP/file có schema, hoặc một giao thức API phù hợp có phân biệt rõ code với data.
## 12. Quoting qua SSH: tách code khỏi data

Trong một máy, quoting đã cần phân biệt single quotes, double quotes, escaping, expansion, word splitting và globbing. Qua SSH có thể xuất hiện **ít nhất hai shell parsers** và các quy tắc khác nhau giữa Bash, PowerShell, CMD, remote POSIX shell hoặc custom login shell.

### 12.1. Ví dụ local-vs-remote expansion

~~~bash
# Giữ literal $HOME để remote shell mở rộng:
ssh student@example-host 'printf "Remote home: %s\n" "$HOME"'

# Đặt dấu double quotes ở local, khiến $HOME mở rộng tại local:
ssh student@example-host "printf 'Sent home: %s\n' \"$HOME\""
~~~

Hai output có thể khác nhau trên host khác với máy caller. Không có câu trả lời “dùng single quote mọi chỗ là an toàn”: single quotes ở local chỉ đảm bảo một tầng; remote command string vẫn được diễn giải.

### 12.2. Input chưa tin cậy không được nối vào shell code

Mẫu sau **không nên dùng**:

~~~bash
# KHONG LAM: dữ liệu trở thành remote shell code.
# ssh student@example-host "grep $untrusted_pattern /path/to/file"
~~~

Nếu <code>untrusted_pattern</code> chứa ký tự có nghĩa với shell, remote shell có thể xử lý nó như cú pháp command, redirection hoặc substitution. Dùng quote cho local variable không đủ ngăn remote parsing.

Một số hệ sử dụng shell-specific quoting functions (ví dụ <code>printf '%q'</code> trong Bash) để biểu diễn dữ liệu; cách này chỉ phù hợp với **đúng remote shell dialect và encoding được kiểm soát**. Không coi nó là phương pháp tổng quát để biến dữ liệu bất kỳ thành shell arguments qua SSH.

### 12.3. Hướng tốt hơn: gọi một remote script tin cậy có giao thức input

Giả sử máy chủ có chương trình được quản trị:

~~~text
/opt/approved/bin/process-records
~~~

Thiết kế chương trình đó nhận data qua stdin với schema rõ:

~~~bash
# Minh họa, chỉ khi remote tool và account được cấp phép.
# cat ./records.jsonl | ssh -T student@example-host \
#     '/opt/approved/bin/process-records --format jsonl'
~~~

Khi chương trình đích tự parse JSONL/CSV/binary bằng parser đúng chuẩn, **dữ liệu không cần trở thành shell source code**. Vẫn phải kiểm soát schema, size limits, credentials, EOF và exit status. Đừng tự giả định chương trình đã đủ an toàn chỉ vì nó đọc stdin.

### 12.4. SFTP/SCP để chuyển file, SSH exec để xử lý

Với dữ liệu cần chuyển thành file ở remote, có thể dùng một giao thức truyền file như SFTP hoặc SCP theo chính sách tổ chức. Sau đó chạy một remote command có **path và interface đã định nghĩa**.

Không tự trộn dữ liệu vào remote command string hoặc giả định SCP luôn dùng cùng phương pháp parse path qua mọi OpenSSH version. Những phiên bản OpenSSH mới có thể dùng SFTP làm default backend của <code>scp</code>, nhưng path expansion/remote shell quoting và escaping có khác biệt theo mode/version.

**Hợp đồng an toàn:** xác minh host key và user, xác định địa chỉ file đích được phép ghi, tránh ghi đè bất ngờ, validate bytes/hash nếu quan trọng, không lấy path chưa tin cậy làm code.

## 13. Gửi script tới remote qua stdin bằng sh -s

Khi cần một vài lệnh cố định mà không muốn đặt script file trước ở remote, SSH có thể chuyển **script text** qua stdin cho shell từ xa.

~~~bash
# Minh họa cú pháp; chỉ chạy tới host được cấp quyền.
ssh -T student@example-host '/bin/sh -s' <<'REMOTE_SCRIPT'
printf 'Remote shell started\n'
printf 'Remote user: '
id -un
printf 'Remote cwd: '
pwd -P
REMOTE_SCRIPT
~~~

Với **quoted here-document delimiter** <code>&lt;&lt; 'REMOTE_SCRIPT'</code> trong local Bash, phần script không bị local shell mở rộng biến theo quy tắc here-doc quoted. Remote <code>/bin/sh</code> đọc nội dung stdin và thực thi theo cú pháp shell nó hỗ trợ.

### 13.1. Hai tình huống dễ nhầm

- **Script được đọc từ stdin.** Nếu bản thân script lại cần xử lý data từ stdin, hai vai trò **script transport** và **data input** có thể xung đột. Dùng file riêng, descriptor/protocol được thiết kế rõ hoặc một remote executable đã được triển khai.
- **Shell dialect có ý nghĩa.** <code>/bin/sh</code> không đồng nghĩa Bash trên mọi Linux/Unix; những cú pháp như <code>[[ ... ]]</code>, arrays hay process substitution có thể không hoạt động trong POSIX sh. Nếu cần Bash, chỉ dùng <code>bash -s</code> khi đã xác minh Bash tồn tại và version phù hợp.

### 13.2. Không dùng here-doc như một nơi chèn tùy ý dữ liệu chưa tin cậy

~~~bash
# Không nên dựng một script từ text chưa kiểm chứng rồi gửi chạy.
# Những dòng trong here-doc được remote shell xem là CODE.
~~~

Quoted delimiter chỉ ngăn **local expansion của phần body**, không làm script được gửi trở thành dữ liệu vô hại. Script đó vẫn thực thi code với quyền của remote account.

### 13.3. Một script file tin cậy từ local

~~~bash
# Cấu trúc khi có một script POSIX sh đã review:
# ssh -T student@example-host '/bin/sh -s' < ./trusted-check.sh
~~~

Không gắn <code>-n</code> vào ví dụ này: <code>-n</code> chặn stdin nên remote shell không nhận script. Cần biết script có lệnh làm đổi tài nguyên gì; quyền hạn của remote account và policy phải cho phép trước khi chạy.

### 13.4. Cách truyền script arguments cần thiết kế riêng

Đừng mặc định:

~~~bash
# KHONG MẶC ĐỊNH các tham số giữ nguyên remote argv:
# ssh host '/bin/sh -s' "$untrusted_argument" < ./script.sh
~~~

đã an toàn cho argument có whitespace/metacharacters. Remote command vẫn có lớp parsing. Với input tùy ý, truyền data qua **file/stream có schema**, hoặc dùng remote API/tool có interface bảo toàn argument boundaries thực sự, thay vì nối string theo suy đoán.

## 14. stdin của remote command: file, pipe và tương tác không giống nhau

Một remote command có thể nhận stdin theo các cách:

| Local invocation | Remote stdin điển hình | Điều cần kiểm tra |
| --- | --- | --- |
| <code>ssh host 'tool'</code> | Local stdin nếu client chưa chặn | Có thể chờ user/đọc mất vòng lặp |
| <code>ssh -n host 'tool'</code> | EOF/null input | Chỉ phù hợp nếu tool không cần input |
| <code>data | ssh -T host 'tool'</code> | Data stream từ local producer | Tool phải biết schema/EOF |
| <code>ssh -T host 'tool' &lt; input.txt</code> | Bytes từ local file | File nằm local; tool đọc stdin remote |
| <code>ssh host 'tool &lt; remote.txt'</code> | Input file do remote shell mở | File nằm remote, path theo remote cwd |
| <code>ssh -t host 'tool'</code> | PTY/terminal behavior | Không phù hợp mặc định cho raw bytes |

### 14.1. Khi cần chuyển dữ liệu byte-for-byte

Một ví dụ ý tưởng:

~~~bash
# Chỉ khi remote có tiện ích wc, được cấp quyền:
# ssh -T student@example-host 'wc -c' < ./input.dat
~~~

Local shell mở file ở **máy local**, SSH truyền bytes qua channel, chương trình remote đếm số bytes nhận được. Nếu không dùng PTY và không có text transform ở giữa, đây là một đường phù hợp để truyền binary bytes. Nhưng việc đối chiếu **nội dung chính xác** cần hash/checksums ở hai đầu, vì đếm bytes không phát hiện thay đổi có cùng độ dài.

### 14.2. Dữ liệu thiếu newline cuối file

SSH không tự bổ sung newline cho dữ liệu được chuyển qua stdin. Nhưng nếu bạn đi qua những lệnh line-oriented như <code>read</code>/<code>echo</code>/text filters, chúng có thể đổi newline, BOM, encoding hoặc record boundaries.

Với một format có byte-level contract, tránh PTY và chuyển đổi text không cần thiết. Đừng coi file text giống nhau trên màn hình là byte-identical.

### 14.3. EOF là một sự kiện của luồng, không phải nút Enter

Remote command đọc tới EOF để biết data kết thúc. Nếu local producer không đóng pipe hoặc một process khác còn giữ descriptor ghi mở, remote reader có thể chờ mãi dù không ai được yêu cầu nhập gì.

Khi debug “SSH treo”, phân biệt: SSH đang chờ xác thực, remote tool đang đợi stdin, một background descendant giữ streams hay network connection chưa được đóng.

## 15. Môi trường phía remote: PATH, HOME, cwd và startup files

Một lỗi phổ biến:

~~~text
Terminal SSH interactive: example-tool chạy được
SSH exec command: example-tool: command not found
~~~

Nguyên nhân có thể là **PATH khác**, executable khác, application cần terminal hoặc remote shell thực hiện startup khác.

### 15.1. Đo context thật ở remote process

Trong một host thử nghiệm cho phép lệnh chỉ đọc:

~~~bash
ssh -n -T student@example-host '
    printf "User: "
    id -un
    printf "Cwd: "
    pwd -P
    printf "Shell PATH has /usr/bin: "
    case ":$PATH:" in
        *:/usr/bin:*) printf "yes\n" ;;
        *) printf "no\n" ;;
    esac
    printf "Tool found: "
    command -v example-tool || printf "not found\n"
'
~~~

Ví dụ giả định remote shell hiểu cú pháp POSIX. Nó không dump toàn bộ environment hoặc secret values. Nếu version <code>id</code>, <code>pwd</code> hoặc cú pháp shell ở remote khác, phải dùng phương pháp tương đương theo platform.

### 15.2. Không phụ thuộc .bashrc/.profile cho job từ xa

Một Bash login interactive shell có thể đọc các profile/rc khác với remote exec shell. Ngoài ra Bash có quy tắc đặc biệt khi xác định được noninteractive shell được khởi chạy bởi remote shell daemon; cấu hình do người dùng viết có thể chủ động <code>return</code> khi không interactive.

Vì thế, không đưa ra câu “ssh remote command không bao giờ nạp .bashrc” hoặc “remote command luôn nạp .bashrc”. Hãy:

1. Xác định remote login shell và version.
2. Xác định shell của exec request nếu SSH server dùng <code>-c</code>.
3. Kiểm tra biến/tên executable **ở đúng command mode**.
4. Cung cấp PATH/config một cách rõ ràng cho job, không trông đợi profile chạy ngẫu nhiên.

### 15.3. Cưỡng chế login shell là lựa chọn có điều kiện

~~~bash
# Chỉ minh họa khi remote có Bash:
# ssh -T student@example-host 'bash -lc "command -v example-tool"'
~~~

Một số người dùng <code>bash -lc</code> để đưa logic login startup vào remote command. Điều này có thể giúp mô phỏng một phần môi trường tương tác, nhưng cũng mang side effects:

- Profile có thể in text vào stdout, làm hỏng JSON/data.
- Shell startup có thể phụ thuộc terminal và thất bại khi không có TTY.
- PATH có thể chọn nhầm version khác theo profile.
- Quoting thêm nhiều tầng dễ gây lỗi hoặc command injection.

Đối với CI, thường nên **pin toolchain, absolute paths và environment contract** thay vì biến mọi remote command thành login shell.

### 15.4. Cwd từ xa không tự bằng cwd máy gọi

~~~bash
# In cwd remote, không đổi cwd local:
ssh -n -T student@example-host 'pwd -P'
~~~

Nếu bạn đã <code>cd</code> vào project ở local, remote cwd vẫn do SSH server/session setup quyết định. Muốn job thực hiện trong remote project, đưa working directory vào **remote script được kiểm soát**:

~~~bash
# Minh họa nếu remote project được cấp quyền và tồn tại:
# ssh -n -T student@example-host \
#    'cd /opt/approved/project && /opt/approved/bin/check --mode verify'
~~~

Dùng <code>&&</code> để command chính không chạy nếu đổi cwd thất bại. Tránh dựng <code>cd "$untrusted_path"</code> bằng cách nối dữ liệu vào remote shell code.

## 16. Biến môi trường từ local không tự sang remote

Một biến được <code>export</code> trên máy local:

~~~bash
export LESSON_MARKER=local-only
~~~

không có nghĩa remote command tự thấy <code>LESSON_MARKER</code>. SSH không tự copy toàn bộ environment giữa hai host.

Trong OpenSSH, biến được gửi qua SSH có thể liên quan:

- Cấu hình client <code>SendEnv</code> hoặc <code>SetEnv</code>.
- Chính sách server <code>AcceptEnv</code>.
- Session setup qua SSH daemon, PAM hoặc account shell.
- Biến môi trường được shell/program từ xa tự đặt.

### 16.1. SendEnv cần AcceptEnv tương ứng

Về ý tưởng, **client yêu cầu gửi một số biến**, nhưng server phải **chấp nhận**. Một tên không được server AcceptEnv không nên được xem là tồn tại trong remote process. Ngoài ra, client có thể không có biến đó, hoặc remote shell/profile thay giá trị sau khi SSH request được xử lý.

Không nên sửa <code>AcceptEnv</code> của SSH server chỉ để làm một script hoạt động nếu không có quyền quản trị và đánh giá rủi ro.

### 16.2. TERM có ngữ cảnh riêng khi cấp PTY

Khi cấp PTY, client/server thường trao đổi terminal type phục vụ remote terminal. Điều đó không có nghĩa mọi biến như <code>EDITOR</code>, <code>LANG</code>, <code>VIRTUAL_ENV</code>, <code>PATH</code> cũng được truyền nguyên vẹn.

### 16.3. Secrets không nên phụ thuộc SendEnv

Nếu một job cần token cho remote application, không tự biến <code>SendEnv</code> thành kênh phân phối secrets chung. Truyền secrets qua environment làm tăng bề mặt rủi ro: process child, dumps, logs và ứng dụng remote có thể thấy giá trị.

Ưu tiên credential/secret-provider được tổ chức hỗ trợ trên host đích, remote service identity và giao thức cấp quyền có kiểm soát. Đừng echo token trong remote command strings, command-line arguments hoặc debug output.

### 16.4. Các biến không thể dùng để xác thực danh tính OS

<code>USER</code>, <code>LOGNAME</code>, <code>HOME</code> hay tên tùy ý do user gửi lên là dữ liệu. Chúng không thay kernel credentials, SSH authorization hoặc quyền filesystem. Một remote service không được tự cấp quyền vì nhận một chuỗi <code>USER=admin</code>.
## 17. Hai việc xác thực khác nhau: server identity và user identity

Khi kết nối SSH, có ít nhất hai câu hỏi khác nhau:

1. **Bạn đang kết nối đến đúng máy chủ dự định không?** Đây là kiểm tra **SSH server host key**.
2. **Máy chủ có chấp nhận danh tính người dùng của bạn không?** Đây là **user authentication**: public key, certificate, password, keyboard-interactive hoặc cơ chế được server cho phép.

Hai cơ chế bảo vệ những ranh giới khác nhau. Việc client có một private key hợp lệ để đăng nhập **không thay thế việc kiểm tra host key**. Nếu kết nối đến một máy chủ giả mạo, bạn có thể tiết lộ dữ liệu, thao tác sai tài nguyên hoặc chịu các rủi ro khác ngay cả khi phiên có encryption.

### 17.1. known_hosts và host-key verification

Với OpenSSH, những host keys đã tin cậy thường được lưu trong known_hosts ở client theo cấu hình. Khi host key mới xuất hiện hoặc thay đổi, client có chính sách hỏi/từ chối/tùy chọn xử lý dựa trên <code>StrictHostKeyChecking</code>.

Đối với automation, thường nên:

- Xác định rõ hostname/đích được cấp phép.
- **Xác minh fingerprint hoặc host certificate bằng một nguồn tin cậy ngoài kênh đang được kiểm chứng**.
- Provision known_hosts/CA trust cho CI runner hoặc machine từ nguồn quản trị.
- Yêu cầu kiểm tra host key khi kết nối; nếu host chưa được tin cậy hoặc key thay đổi bất thường thì **fail closed**.
- Có quy trình rotation host keys, không tự bỏ kiểm tra chỉ vì key thay đổi sau một lần rebuild server.

### 17.2. StrictHostKeyChecking=yes cho job

~~~bash
# Chỉ minh họa khi host đã được tin cậy, provisioned known_hosts.
ssh -o StrictHostKeyChecking=yes \
    -o BatchMode=yes \
    -n -T student@example-host '/usr/bin/id -un'
~~~

Với <code>StrictHostKeyChecking=yes</code>, client sẽ không tự tin host mới chưa biết trong tình huống cần xác nhận. Khi host key không đúng, job phải thất bại để người vận hành xác minh nguyên nhân.

**Không** dùng các mẹo kiểu <code>StrictHostKeyChecking=no</code> hoặc chỉ vào known_hosts rỗng để “làm CI chạy được”. Điều đó làm suy yếu thuộc tính quan trọng nhất của SSH: biết mình đang nói chuyện với đúng máy chủ.

### 17.3. ssh-keyscan không tự chứng minh host key là đúng

<code>ssh-keyscan</code> có thể thu thập host public keys được máy chủ trên network công bố, nhưng tự chạy <code>ssh-keyscan</code> đến một hostname rồi tin ngay kết quả **không xác thực độc lập** rằng hostname đó là máy bạn muốn kết nối.

Cần so fingerprint với thông tin đã được quản trị xác thực qua kênh độc lập hoặc dùng hạ tầng SSH host certificates tin cậy. Không tự đưa output keyscan chưa xác minh vào known_hosts trong pipeline và gọi đó là bảo mật.

## 18. User authentication: keys, agent, BatchMode và prompts

Dù remote command không cần nhập stdin, SSH client vẫn có thể cần xác thực user. Chẳng hạn:

- Password.
- Passphrase để mở private key.
- Keyboard-interactive challenge/MFA.
- SSH agent đã có credentials hợp lệ.
- Certificate/token được cấp bởi cơ chế của tổ chức.

Một job thực sự unattended phải có **một cách xác thực được cấp phép phù hợp với automation**, không phụ thuộc việc con người nhập thông tin mỗi lần.

### 18.1. BatchMode=yes

OpenSSH hỗ trợ <code>BatchMode=yes</code> để giảm/chặn những tương tác SSH authentication hướng tới người dùng. Khi credentials không có hoặc host-key policy không đạt, job nên **thất bại** thay vì chờ nhập password.

~~~bash
# Minh họa cho tài khoản/host có chính sách key/cert hợp lệ.
ssh -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -n -T student@example-host '/usr/bin/true'
~~~

<code>BatchMode</code> không giải quyết việc **remote tool tự hỏi câu hỏi** sau khi SSH authentication hoàn tất. Nếu remote command gọi <code>read</code>, <code>sudo</code>, editor hoặc một ứng dụng tương tác, nó vẫn có thể thất bại hoặc chờ theo stdin/PTY của command đó.

### 18.2. -i, IdentitiesOnly và private key

<code>ssh -i path/to/key</code> chọn một identity file trong cách gọi OpenSSH. Có thể dùng <code>IdentitiesOnly=yes</code> khi cần hạn chế những identities được client đề xuất theo cách cấu hình, đặc biệt khi agent có nhiều keys.

~~~bash
# Minh họa, chỉ dùng key do bạn được phép quản lý.
# ssh -i /secure/path/id_key -o IdentitiesOnly=yes \
#     -o BatchMode=yes -T -n student@example-host 'id -un'
~~~

**Không** commit private key vào repository/CI artifact, không in key vào logs, không đặt permissions rộng chỉ để job đọc được. Key management có thể dùng SSH agent, certificate issuance, hardware-backed keys hoặc provider-specific credential integration tùy tổ chức.

### 18.3. BatchMode không thay thế MFA policy

Nếu hệ yêu cầu MFA/interactive authentication mỗi lần và không có phương án machine identity được cấp, job không thể tự “bỏ qua MFA” một cách hợp lệ. Cần thiết kế một service account/credential flow riêng với scope, expiration, audit và approval phù hợp.

### 18.4. Agent forwarding -A: sự tiện lợi đi cùng trust boundary

SSH agent forwarding cho phép remote session dùng agent socket/protocol của local client trong một số tình huống. Nó **không đồng nghĩa copy private key**, nhưng máy remote bị xâm nhập có thể lợi dụng khả năng agent cho phép trong thời gian forwarding đang hoạt động.

Không bật <code>ssh -A</code> mặc định cho mọi host hoặc CI runner. Ưu tiên không forwarding, hoặc thiết kế workflow có jump/proxy/credential riêng và kiểm soát chặt khi thực sự cần.

## 19. ~/.ssh/config và chính sách kết nối cho automation

Với OpenSSH client, cấu hình có thể đến từ command-line options, user config, system config và những quy tắc <code>Host</code>, <code>Match</code>. Điều này ảnh hưởng hostname alias, port, username, identity, proxy/jump host, timeout, PTY request và môi trường.

Ví dụ chỉ để **đọc/hiểu** một cấu hình dành cho host đã được cấp phép:

~~~sshconfig
# MINH HOA. Không ghi vào ~/.ssh/config khi chưa có yêu cầu.
Host course-remote
    HostName approved.example.org
    User student
    Port 22
    BatchMode yes
    StrictHostKeyChecking yes
    RequestTTY no
    ForwardAgent no
    ConnectTimeout 10
~~~

Nếu cấu hình này tồn tại và được quản trị đúng, một invocation có thể là:

~~~bash
# Minh họa; alias phải thực sự được provisioned.
ssh -n -T course-remote '/usr/bin/id -un'
~~~

Tuy nhiên, config file không chứng minh host đúng nếu known_hosts/CA chưa được provisioned và kiểm chứng. Giá trị <code>approved.example.org</code> chỉ là tên minh họa, không phải host được phép truy cập.

### 19.1. Kiểm tra cấu hình client hiệu lực mà không kết nối

Với một OpenSSH client hỗ trợ:

~~~bash
ssh -G course-remote
~~~

<code>-G</code> in cấu hình đã được tính toán và thoát, thường **không thực hiện SSH connection**. Output có thể chứa hostname, user, key paths, proxy và thông tin cấu trúc hệ thống; không đăng toàn bộ vào log chia sẻ nếu có dữ liệu nội bộ.

### 19.2. Port, ProxyJump và bastion

Một số mạng chỉ cho phép SSH tới máy nội bộ qua **bastion/jump host** đã được cấp phép. OpenSSH có <code>ProxyJump</code> hoặc <code>-J</code> để định tuyến kết nối qua jump host trong các trường hợp hỗ trợ.

Điều này không loại bỏ nhu cầu kiểm tra host identity. Cần quản lý trust đối với cả bastion và máy đích, xác định keys, proxy policy và network access. Không tự bypass segmentation bằng tunnel/forwarding khi tổ chức chưa cho phép.

### 19.3. Multiplexing và ControlMaster

OpenSSH có thể tái sử dụng kết nối qua <code>ControlMaster</code>/<code>ControlPath</code>/<code>ControlPersist</code> để giảm overhead với nhiều commands. Đây là tối ưu hóa **vòng đời connection**, không biến các remote exec requests độc lập thành một interactive shell chia sẻ mọi state.

Một remote command sau không tự nhận biến <code>export</code> mà command trước đặt trong shell đã thoát. Khi dùng multiplexing, cần bảo vệ quyền truy cập đường socket/control path và hiểu timeout/cleanup; không bật global multiplexing chỉ để giải quyết lỗi env.

## 20. Remote sudo: privilege policy khác SSH authentication

Đăng nhập SSH thành công là **authentication tới user account remote**, không phải quyền tự động chạy lệnh root. Một remote command có thể yêu cầu <code>sudo</code>, nhưng sudo có policy và prompt riêng.

~~~bash
# Minh họa chỉ đọc khi user remote ĐÃ được cấp sudo cho command.
# ssh -n -T student@example-host 'sudo -n /usr/bin/id -u'
~~~

### 20.1. sudo -n và mode không tương tác

Với sudo thông dụng, <code>-n</code> yêu cầu noninteractive: nếu command cần hỏi password hoặc không được phép, nó thất bại thay vì prompt. Nhưng nó **không cấp quyền mới** và không làm mọi command hợp lệ.

Các tình huống phải phân biệt:

- SSH authentication thất bại trước remote command.
- SSH authentication thành công nhưng sudoers **không cho phép** command.
- Sudoers cho phép nhưng cần xác thực mà <code>-n</code> không thể hỏi.
- Sudo chạy được command nhưng application của command thất bại.
- Sudo policy yêu cầu terminal cho command, bất kể remote SSH mode.

Đừng sửa lỗi bằng cách bật <code>NOPASSWD: ALL</code>, cho phép mọi command hoặc ép PTY toàn thời gian. Với automation, cần **một quyền tối thiểu được cấp chính thức** cho executable/arguments và service identity đúng.

### 20.2. sudo có thể thay environment một lần nữa

SSH remote session có một environment; khi chạy <code>sudo</code>, sudoers có thể dùng <code>env_reset</code>, <code>secure_path</code> hoặc những quy tắc khác khiến <code>PATH</code>, <code>HOME</code>, locale và custom variables bị đổi tiếp.

~~~text
Local shell environment
  -> SSH authentication/session setup
  -> Remote shell/program environment
  -> sudoers/PAM filtering
  -> Privileged command environment
~~~

Do vậy việc remote command tìm được tool bằng tên thường không chứng minh cùng tên đó được tìm thấy **sau sudo**. Chỉ định path tin cậy và kiểm tra rule được cấp.

### 20.3. Không dùng SSH như công cụ lách kiểm soát privilege

Các tùy chọn SSH chỉ thay **cách vận chuyển/khởi chạy phiên**, không cấp OS privileges cao hơn. Nếu command bị từ chối theo policy, đường đúng là yêu cầu cấp quyền/thiết kế lại workflow theo quy trình quản trị, không chèn thêm shell hay môi trường để vượt kiểm soát.
## 21. Timeout và keepalive: kết nối sống không có nghĩa job xong

Một SSH command có thể chờ lâu ở nhiều tầng:

1. Resolve tên máy hoặc kết nối TCP.
2. Handshake SSH, host-key verification và authentication.
3. Khởi tạo remote session.
4. Remote command đang chạy hoặc đợi stdin.
5. Remote command trả output rất chậm hoặc có descendant giữ stream mở.
6. Network bị ngắt trong khi server có thể vẫn đang chạy task.

**Một loại timeout không bao phủ mọi trường hợp.**

### 21.1. ConnectTimeout giới hạn việc kết nối

~~~bash
# Minh họa, không tự kết nối host chưa được cấp phép.
ssh -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=10 \
    -n -T student@example-host '/usr/bin/true'
~~~

<code>ConnectTimeout</code> ảnh hưởng các giai đoạn thiết lập kết nối theo OpenSSH, nhưng không tạo một **deadline tổng thể** cho remote command đã khởi chạy và còn hoạt động.

### 21.2. ServerAliveInterval không phải thời hạn hoàn tất command

OpenSSH hỗ trợ <code>ServerAliveInterval</code> và <code>ServerAliveCountMax</code> để phát hiện kết nối/server không phản hồi ở tầng SSH. Nếu remote task đang chạy vô hạn nhưng server vẫn đáp ứng keepalive, connection có thể vẫn được xem là sống.

**Không gọi keepalive là job timeout**. Để chặn một tác vụ nghiệp vụ chạy mãi, đặt operation deadline hoặc overall timeout tại job orchestrator; nếu cần, có remote-side resource limits/timeouts theo chính sách.

### 21.3. Overall timeout trên GNU/Linux

~~~bash
# Minh họa một deadline tổng, chỉ khi có GNU timeout:
# timeout 60s ssh -o BatchMode=yes -T -n \
#   student@example-host '/usr/bin/id -un'
~~~

Với GNU coreutils <code>timeout</code>, việc hết thời gian có mã thoát theo contract riêng (thường 124 theo default), **không phải chắc chắn là exit code của remote application**. macOS, BSD và Windows không mặc nhiên có cùng utility/behavior.

Nếu local timeout dừng SSH client, **remote process không chắc đã bị hủy hoàn toàn**, đặc biệt khi nó đã tách session, tạo descendants hoặc có cách xử lý signal khác nhau theo PTY/no-PTY. Workflow quan trọng cần remote-side cancellation, job ID và reconciliation nếu có side effects.

### 21.4. Retry kết nối phải tính tới kết quả remote chưa chắc chắn

Nếu SSH disconnect ngay sau khi remote command gửi giao dịch hoặc cập nhật một tài nguyên, client có thể không biết command đã commit hay chưa. Retry mù quáng có thể làm tác vụ chạy **hai lần**.

Thiết kế đúng cho task có side effects gồm job ID/idempotency key, kiểm tra trạng thái remote, phân loại lỗi nào retry được, backoff có giới hạn và deadline toàn job.

## 22. Nhiều máy chủ: SSH là một dependency, không phải vòng lặp vô hại

Một script chạy remote command trên danh sách host có thể gặp:

- Một host unreachable hoặc cần xác minh host key mới.
- Một host không có executable hoặc user account được cấp quyền.
- Một host chạy lâu hoặc gửi output rất lớn.
- Hai hosts cùng cập nhật một storage/resource chung.
- Một host đã commit dữ liệu nhưng client mất kết nối lúc lấy status.

### 22.1. Vòng lặp Bash tuần tự, có status từng host

~~~bash
#!/usr/bin/env bash

# Dữ liệu phải được kiểm tra/allowlist trước; chỉ host được cấp quyền.
failed=0

while IFS= read -r host || [[ -n $host ]]; do
    [[ -n $host ]] || continue

    if ssh -n -T \
        -o BatchMode=yes \
        -o StrictHostKeyChecking=yes \
        -o ConnectTimeout=10 \
        "$host" '/usr/bin/true'
    then
        printf 'Remote command succeeded\n'
    else
        rc=$?
        printf 'Remote command failed: %s\n' "$rc" >&2
        failed=1
    fi
done < hosts.txt

exit "$failed"
~~~

Đây là **mẫu logic**, không phải một fleet-management tool hoàn chỉnh. Nó chưa validate hostname, chưa phân loại lỗi, chưa đặt overall timeout, chưa ghi correlation ID cho từng host và chưa xử lý input CRLF. Chỉ sử dụng với danh sách hosts đáng tin/được cấp quyền.

### 22.2. Vì sao -n quan trọng ở kiểu vòng lặp này?

Bash <code>read</code> lấy dữ liệu từ <code>hosts.txt</code> qua stdin. Nếu <code>ssh</code> cũng đọc stdin, nó có thể tiêu thụ những hosts tiếp theo. Với remote command không cần input, <code>-n</code> tách SSH khỏi stdin của loop.

### 22.3. CRLF và hostname có trailing CR

Nếu <code>hosts.txt</code> do Windows tạo với CRLF, <code>read</code> ngăn theo LF nhưng biến có thể còn **CR cuối**. Trước khi gọi SSH cần xác định encoding/line format, rồi normalize theo hợp đồng. Không đưa host string thô chưa được validation vào network tool.

### 22.4. Chạy song song cần giới hạn concurrency

Nếu tạo hàng trăm SSH sessions cùng lúc, bạn có thể quá tải server, SSH daemon limits, agent, network hoặc log collector. Muốn parallelize, giới hạn concurrency, đặt per-host timeout, quản lý output và retry/idempotency policy.

Không dùng <code>ssh "$host" ... &</code> rồi bỏ mặc PIDs; cần <code>wait</code>/job handles và accounting phù hợp. Với nhiều machines, một orchestrator có audit và inventory có thể thích hợp hơn shell loop.

## 23. Vòng đời remote process: đóng terminal chưa chắc xóa tài nguyên

Remote process có PID/PPID, process group/session, stdin/stdout/stderr và resource ownership. Khi SSH session kết thúc, **một số child có thể nhận HUP/TERM, một số có thể còn sống**, tùy PTY, shell, signal handling, daemonization và server policy.

### 23.1. Interactive session với foreground job

Khi có controlling PTY, người dùng có thể gửi Ctrl+C đến foreground process group theo terminal semantics, dùng job control và nhận HUP khi session đóng. Điều này không giống việc SSH client kill mọi descendants bằng một quy tắc toàn cầu.

### 23.2. Remote command không PTY

Với no-PTY exec, stdin/stdout/stderr thường là streams qua SSH channels. Nếu remote child giữ descriptor stdout/stderr mở sau khi parent shell thoát, SSH client có thể **vẫn chờ EOF** hoặc output. Nếu connection đóng, child có thể nhận lỗi khi ghi hoặc bị xử lý theo policy server/shell.

Không có kết luận tuyệt đối “remote command không PTY sẽ chết khi SSH disconnect” hay “<code>nohup</code> bảo đảm job tiếp tục”. <code>nohup</code>, <code>setsid</code> và shell job control chỉ giải quyết **một phần** signals/lifecycle, không cung cấp quản lý job, idempotency hay audit.

### 23.3. Tác vụ dài hạn nên dùng job manager

Các lựa chọn tùy hạ tầng:

- systemd service/scope/timer được cấp quyền.
- Batch scheduler của cluster.
- Queue worker có job ID/trạng thái.
- Container orchestrator có deadline/cancellation.
- Remote application cung cấp API submit/status/cancel.

Workflow nên gửi **submit request rõ**, nhận job ID, theo dõi trạng thái và có cách cancel/reconcile. Một dòng SSH thành công khi “start” không đồng nghĩa job đã hoàn tất.

### 23.4. Không dọn process chỉ theo tên

Hai users có thể cùng chạy <code>python</code> hoặc <code>worker</code>. Dùng <code>pkill -f name</code> trên remote có thể dừng nhầm process của người khác. Khi cleanup, dùng ID/handle/owner và policy quyền; không chạy lệnh kill chung chung để “dọn SSH”.
## 24. Windows, PowerShell và CMD: cả local và remote shell đều quan trọng

OpenSSH client có trên nhiều môi trường Windows, bao gồm Windows với <code>ssh.exe</code> phù hợp, WSL hoặc Git Bash tùy cài đặt. Nhưng **shell gọi SSH** có thể là PowerShell hoặc CMD; cú pháp quote/variable expansion không phải Bash.

### 24.1. PowerShell gọi SSH như native executable

~~~powershell
# Minh họa với host được cấp quyền và ssh.exe có sẵn.
$sshArgs = @(
    '-T'
    '-n'
    '-o'
    'BatchMode=yes'
    '-o'
    'StrictHostKeyChecking=yes'
    'student@example-host'
    'id -un'
)

& ssh.exe @sshArgs
$rc = $LASTEXITCODE
Write-Output "SSH exit code: $rc"
~~~

Dùng argument array/splatting giúp local PowerShell truyền các items có chủ đích tới native executable, tránh nhiều lỗi line continuation. Nhưng phần **remote command string** <code>'id -un'</code> vẫn được SSH server/remote shell diễn giải.

<code>$LASTEXITCODE</code> thường là **numeric exit code của native executable gần nhất liên quan**; capture ngay sau <code>ssh.exe</code>. <code>$?</code> là Boolean thành công của statement/pipeline trong PowerShell, không phải cùng kiểu dữ liệu.

### 24.2. Windows PowerShell 5.1 và PowerShell 7+ có native-argv behavior khác

Quoting/argument passing tới native executables có khác biệt theo version PowerShell, đặc biệt Windows PowerShell 5.1 so với PowerShell 7+. Một remote command chứa quotes, backslashes, spaces hoặc non-ASCII cần kiểm thử trên **đúng local PowerShell version và remote shell**.

Tránh dựng command từ input tùy ý bằng string concatenation rồi mong mọi tầng parser tự giữ argument boundaries. Trong một integration phức tạp, dùng remote script cố định + structured data/file transfer hoặc API client có data/code separation.

### 24.3. Remote Windows có thể dùng PowerShell hoặc CMD

Một Windows OpenSSH server có thể cấu hình default shell là PowerShell, CMD hoặc lựa chọn khác. Khi đó dấu quote, path separators, <code>$HOME</code>, <code>%USERPROFILE%</code> và expansion **không giống POSIX sh**.

Ví dụ:

~~~bash
ssh student@example-host 'printf "%s\n" "$HOME"'
~~~

chỉ được giải thích theo ví dụ trước nếu remote shell **tương thích cú pháp POSIX**. Nếu remote shell là PowerShell, cần syntax khác và kiểm thử escape qua local shell. Không đoán shell chỉ từ việc SSH authentication đã thành công.

### 24.4. PowerShell native pipeline không phải Bash pipefail

Trong PowerShell, lỗi cmdlet, error records và exit status của native tools có logic riêng. Nếu gọi SSH rồi parse kết quả, cần kiểm tra <code>$LASTEXITCODE</code> và xử lý failures tường minh; không copy <code>set -o pipefail</code> từ Bash như một lệnh PowerShell tương đương.

### 24.5. CMD tạo thêm một tầng parsing

Trong CMD, <code>%VAR%</code>, caret <code>^</code>, delayed expansion <code>!VAR!</code>, <code>&</code>, <code>|</code> và <code>></code> có quy tắc parser riêng:

~~~text
CMD parse -> ssh.exe argv -> SSH exec -> remote shell parse
~~~

Một command được quote đúng trong Bash **không tự đúng trong CMD**. Nếu remote tool cần input phức tạp, chọn giao diện file/stdin có schema và remote executable đã được quản lý, thay vì lắp command string nhiều lần.

## 25. Chẩn đoán SSH: tách network, authentication và remote application

Một dòng “SSH failed” không đủ để quyết định sửa gì.

| Triệu chứng | Tầng cần xem | Bước chẩn đoán |
| --- | --- | --- |
| Hostname không resolve | DNS/alias config | Kiểm tra tên đích từ nguồn được cấp |
| Connection refused | TCP/network/sshd | Port, service, firewall theo quyền |
| Connection timed out | Network/route | ConnectTimeout và trạng thái mạng |
| Host key mismatch | Server identity/trust | Xác minh fingerprint/rotation độc lập |
| Permission denied (publickey) | User authentication | Account, keys, certs, agent, authorization |
| Client hỏi password trong CI | Auth flow chưa unattended | BatchMode và machine identity hợp lệ |
| SSH login được nhưng command không | Remote shell/exec restrictions | ForceCommand, command policy, PATH |
| Command not found | Remote PATH/tool installation | Resolution trong remote exec context |
| Startup in text lạ | Remote profile/hooks | Noninteractive startup/rc files |
| Remote command chờ | stdin, TTY, sudo, pager, child | -n/-T/-t và deadline |
| SSH trả 255 | Transport hoặc remote exit 255 | Kết hợp logs và remote app status |
| JSON chứa màu/CR | PTY/progress output | Tắt PTY, structured format |
| File ở local thay vì remote | Dấu > do local shell xử lý | Kiểm tra tầng redirection |
| File ở remote thay vì local | Dấu > nằm trong remote string | Kiểm tra tầng redirection |
| Path có space bị chia | Local/remote quoting | Code/data separation |
| HOME là của local | Local expansion trước SSH | Phân biệt single/double quotes |
| Semicolon/quotes làm lệnh sai | Remote reparsing | Không ghép input vào shell command |
| while read bỏ qua hosts | SSH đọc stdin của loop | Dùng -n khi remote không cần stdin |
| -n làm remote nhận EOF | SSH chặn stdin | Bỏ -n nếu truyền data |
| PTY không cấp được | -T, server policy, không có local TTY | Chỉ xin PTY khi thực sự cần |
| PTY làm output khác bytes | Line discipline | -T cho structured/binary |
| Session đóng nhưng task còn | Process detach/job lifecycle | Job manager và resource ID |
| Session không kết thúc | Descendant giữ streams mở | Process tree/FDs và cleanup |
| Remote sudo thất bại | sudoers/PAM/prompt | Tách SSH auth khỏi sudo auth |
| SendEnv không thấy trên remote | Server AcceptEnv/startup | Quan sát target process |
| Cùng host lúc được lúc không | Server load/multiplex/limits | Timeout, logs và concurrency |
| Retry tạo duplicate | Side effects không idempotent | Job ID/check remote state |

### 25.1. Trình tự chẩn đoán ít tác động

1. **Host identity:** host key có được xác minh qua nguồn đáng tin không?
2. **Transport:** DNS, port, network, connection timeout?
3. **Authentication:** đúng user, key/certificate/agent?
4. **Request:** shell hay exec, PTY hay no-PTY?
5. **Remote shell:** version, startup, login/interactive mode?
6. **Remote context:** cwd, PATH, executable, permissions, locale?
7. **Parsing:** local shell đã expand gì, remote shell hiểu code nào?
8. **stdin:** data, EOF, TTY hay pipe đang chờ?
9. **Streams:** stdout/stderr có bị trộn vào nhau không?
10. **Exit status:** SSH connection failure, remote app code, pipeline status?
11. **Lifecycle:** background children, timeout, cleanup?
12. **Job contract:** nếu retry/lặp, có idempotency, lock và output schema?

Không tự chạy command đặc quyền hay đọc secrets chỉ để debug. Trong môi trường quản trị, dùng SSH debug logs ở mức phù hợp và bảo vệ chúng như dữ liệu nội bộ.

### 25.2. Đọc cấu hình client trước khi đổ lỗi server

~~~bash
# ssh -G đọc cấu hình hiệu lực; không thực thi remote command.
ssh -G course-remote
~~~

Nếu cấu hình có alias/port/proxy/identity không như bạn tưởng, nhiều lỗi xảy ra trước khi remote shell bắt đầu. Output có thể tiết lộ cấu trúc host/key paths; không in lên CI logs công khai.

### 25.3. Debug output có thể tiết lộ metadata

OpenSSH có <code>-v</code>, <code>-vv</code>, <code>-vvv</code> để thêm chẩn đoán. Chúng hữu ích khi được phép sử dụng, nhưng có thể đưa hostname, username, identity paths, network topology và policy details vào logs.

Tránh bật debug toàn phần liên tục trong public CI logs. Khi chia sẻ incident reports, chỉ dùng các đoạn đã được sanitize và đúng mức quyền xem.

## 26. Tình huống tổng hợp: CI cần chạy kiểm tra read-only qua SSH

Một đội muốn dùng CI runner để chạy kiểm tra chỉ đọc trên một máy Linux được quản lý. Họ có những yêu cầu:

- Không có ai nhập password/confirmation.
- Không dùng root hoặc mở rộng sudoers.
- Không bỏ host-key verification.
- Không dựa vào PATH/profile interactive.
- Có mã lỗi đúng khi command không chạy hoặc SSH thất bại.
- Không để SSH đọc dữ liệu input của job khác.
- Không in secrets vào logs.
- Có deadline tổng và không retry mù quáng nếu sau này chuyển thành tác vụ có side effects.

### 26.1. Kiến trúc lựa chọn

~~~mermaid
flowchart TD
    A["CI runner identity và approved host alias"] --> B["SSH client: BatchMode + known_hosts + no PTY"]
    B --> C{"Host key và authentication hợp lệ?"}
    C -->|Không| D["Fail closed; báo SSH failure"]
    C -->|Có| E["Remote exec: approved absolute command"]
    E --> F{"Remote command exit status?"}
    F -->|Zero| G["Validate output schema/expected content"]
    F -->|Nonzero| H["Record failure; không tự nâng quyền"]
    G --> I["Artifact + job report"]
~~~

### 26.2. Một mẫu Bash phân biệt SSH status và dữ liệu

~~~bash
#!/usr/bin/env bash

# Chỉ thực hiện khi host, SSH keys và known_hosts đã được cấp phép.
remote_host='course-remote'

# Command bên dưới phải là một executable đã được quản trị xác minh.
remote_command='/usr/bin/id -un'

if output=$(ssh -n -T \
    -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=10 \
    "$remote_host" "$remote_command"
); then
    if [[ -z $output ]]; then
        printf 'Remote output unexpectedly empty\n' >&2
        exit 1
    fi

    printf 'Remote check returned one identity value\n'
    # Chỉ ghi đúng dữ liệu không nhạy cảm theo policy của job.
else
    rc=$?
    printf 'Remote check failed (ssh exit=%s)\n' "$rc" >&2
    exit 1
fi
~~~

**Giới hạn mẫu:** <code>output=$(...)</code> thu stdout dưới dạng Bash string (bỏ newline cuối), không phù hợp cho binary payload hay dữ liệu lớn; remote command path/usernames có thể khác trên OS. Trong production, kiểm tra **schema của output**, expected identity và size limits thay vì chỉ kiểm tra nonempty. Mẫu chưa có overall timeout, nên launcher/CI phải đặt job deadline riêng.

### 26.3. Tại sao chỉ dùng BatchMode vẫn chưa đủ?

<code>BatchMode=yes</code> xử lý interaction của **SSH client**. Nếu remote command có prompt, sudo, pager hoặc cần stdin, nó vẫn có thể thất bại/hang. <code>-n</code> cho EOF vào stdin, nhưng không ngăn một remote chương trình tự mở TTY/GUI; <code>-T</code> tắt cấp PTY, giúp lộ những phụ thuộc tương tác thay vì vô tình mô phỏng terminal.

### 26.4. Nếu sau này cần truyền dữ liệu

Không sửa cách gọi remote command bằng cách chèn trực tiếp <code>$untrusted_data</code> vào command string. Thay bằng giao thức có schema:

~~~text
Local CI: validate input, cap size, encode data
  -> SSH no-PTY channel / trusted file transfer
  -> Remote trusted program: parse input, validate schema
  -> Output/status: explicit machine-readable contract
~~~

Khi dùng stdin để truyền data, bỏ <code>-n</code>, và bảo đảm không có process khác chiếm stdin. Khi dùng SFTP/file, xác minh path/ownership và tránh overwrite ngoài job scope.

### 26.5. Tiêu chí nghiệm thu

1. Host-key trust được cấp từ nguồn xác thực, connection fail nếu host identity không khớp.
2. Client user authentication hoạt động không prompt theo policy.
3. Remote command chạy với user/quyền tối thiểu; không cần sudo tùy tiện.
4. Remote executable/version/path được xác định, không phụ thuộc interactive profile.
5. SSH dùng no-PTY cho data/output máy đọc; stdin có hợp đồng rõ.
6. Exit code khi remote command lỗi không bị logging hoặc pipeline che.
7. Tất cả kết quả được xác minh theo schema/expected state.
8. Có per-connect timeout, overall job deadline và quy trình cancellation.
9. Không in credentials, environment dump hay host details nhạy cảm.
10. Khi job bị retry hoặc chạy chồng, có chính sách tránh duplicate/side effects.

**Kết luận tình huống:** CI không cần “giả làm một terminal của người dùng”. Nó cần **một kết nối SSH được tin cậy, một identity được cấp phép, một remote command không tương tác có interface rõ và một hợp đồng xử lý lỗi/đầu ra đầy đủ**.
## 27. Thí nghiệm an toàn: nhận diện hành vi SSH mà không cần server thật

Các thí nghiệm sau tách **bài tập local không kết nối** và **bài tập chỉ đọc qua host thử nghiệm đã được cấp phép**. Không thay khóa SSH, known_hosts, sudoers, shell profiles hay SSH server config trong bài này.

### 27.1. Thí nghiệm A — local shell mở rộng biến khi nào?

Trong Bash local, không cần SSH:

~~~bash
printf 'Local expansion now: %s\n' "$HOME"
printf 'Literal text to be expanded later: %s\n' '$HOME'
~~~

**Kỳ vọng:** dòng đầu in giá trị <code>HOME</code> của shell local; dòng thứ hai in đúng chuỗi ký tự <code>$HOME</code>. Điều này minh họa lý do single quotes quanh remote command có thể hoãn expansion đến tầng remote.

### 27.2. Thí nghiệm B — mô phỏng một lần parse command string

~~~bash
# Chỉ dùng code hằng đã kiểm soát trong lab, KHÔNG từ input lạ.
command_text='printf "Value seen by this shell: %s\n" "$HOME"'
/bin/sh -c "$command_text"
~~~

**Kỳ vọng:** một shell process mới parse nội dung <code>command_text</code>. Đây là mô phỏng **một tầng shell parser**, không mô phỏng host-key verification, authentication, network, PTY hoặc remote environment. Không dùng <code>sh -c</code> với dữ liệu chưa tin cậy.

### 27.3. Thí nghiệm C — local redirection và input/output file

~~~bash
# Trong thư mục bài tập có quyền ghi:
printf 'sample\n' > local-demo.txt
wc -c < local-demo.txt
~~~

**Kỳ vọng:** local shell mở file cho redirection, command <code>wc</code> chỉ nhận stream. Qua SSH, vị trí dấu <code>&lt;</code> hoặc <code>></code> ngoài hay trong remote command quotes sẽ quyết định **máy nào** mở file.

Đừng chạy thử trên file có dữ liệu quan trọng vì <code>></code> có thể ghi đè.

### 27.4. Thí nghiệm D — một producer/consumer stdin không cần terminal

~~~bash
printf 'sample\n' | wc -c
~~~

**Kỳ vọng:** thường đếm 7 bytes trong ASCII/UTF-8, gồm 6 ký tự <code>sample</code> và một byte LF. Với no-PTY remote SSH, đường dữ liệu có thể theo mô hình tương tự; còn nếu cấp PTY, terminal transformations có thể làm bytes khác.

### 27.5. Thí nghiệm E — stdin của vòng lặp bị dùng chung

Trong Bash, nếu bạn có một **file fixture giả** gồm hai dòng hostnames, mô hình tiêu thụ stdin có thể thử mà không dùng SSH:

~~~bash
# Chỉ dùng fixture không nhạy cảm do bạn tạo.
# while IFS= read -r item; do
#     cat >/dev/null
# done < hosts-fixture.txt
~~~

**Câu hỏi:** vì sao vòng lặp có thể không đọc hết các dòng?

**Đáp án:** <code>cat</code> đọc tiếp từ cùng stdin của vòng lặp, tương tự một SSH client không dùng <code>-n</code>. Khi remote command không cần input, dùng <code>-n</code>; còn khi cần truyền stream, phải thiết kế nguồn input rõ.

### 27.6. Thí nghiệm F — stdout/stderr độc lập

~~~bash
(
    printf 'DATA\n'
    printf 'DIAGNOSTIC\n' >&2
) > /dev/null
~~~

**Kỳ vọng:** stdout bị bỏ, còn stderr vẫn có thể in trên terminal. Khi dùng <code>ssh -T</code> không PTY, thiết kế result/diagnostics riêng tương tự; với PTY, hành vi stream có thể đổi.

### 27.7. Thí nghiệm G — exit code thật sau lệnh

~~~bash
(
    exit 7
)
rc=$?
printf 'Status=%s\n' "$rc"
~~~

**Kỳ vọng:** <code>rc=7</code>. Nếu đặt <code>printf</code> trước khi lấy <code>$?</code>, status có thể là của <code>printf</code>. Khi chạy SSH, đây vẫn là nguyên tắc quan trọng để không che remote errors.

### 27.8. Thí nghiệm H — SSH client version chỉ đọc

Nếu máy có OpenSSH client và bạn được phép kiểm tra thông tin cấu hình:

~~~bash
ssh -V
~~~

**Kỳ vọng:** client in version/implementation, có thể ra stderr tùy version. Command này **không cần kết nối** server hay thay file. Không coi version client là bằng chứng remote server hỗ trợ mọi features.

### 27.9. Thí nghiệm I — cấu hình host alias không kết nối

Với một alias đã được tổ chức cấp:

~~~bash
# Không mở session; có thể in metadata cấu hình nên tránh log public.
ssh -G course-remote
~~~

**Câu hỏi:** từ output hiệu lực, client định dùng username, port, proxy và identity nào? Hành vi <code>-G</code> có nghĩa gì nếu alias trỏ vào host không được cấp quyền?

**Đáp án:** <code>-G</code> thường in config và thoát chứ không kết nối. Nhưng không vì xem được config mà bạn được phép mở SSH session đến host đó.

### 27.10. Thí nghiệm J — phân biệt ý nghĩa -t, -T, -n và -N

Điền vào chỗ trống:

| Mục tiêu | Flag phù hợp |
| --- | --- |
| Chạy command trả JSON không cần terminal | <code>___</code> |
| Remote command không cần stdin, tránh tiêu thụ file hosts | <code>___</code> |
| Thực hiện command cần giao diện terminal, có chính sách cho phép | <code>___</code> |
| Thiết lập một kết nối không thực thi remote command phục vụ forwarding được cấp phép | <code>___</code> |

**Đáp án:** <code>-T</code>, <code>-n</code>, <code>-t</code>, <code>-N</code>. Đừng nhầm <code>-N</code> với <code>-n</code> vì chữ hoa/thường thay chức năng hoàn toàn.

### 27.11. Thí nghiệm K — remote command exit code (chỉ với host đã cấp phép)

~~~bash
# Không chạy nếu chưa có account/host thử nghiệm hợp lệ.
# ssh -n -T -o BatchMode=yes student@example-host 'exit 7'
# rc=$?
# printf 'Remote status: %s\n' "$rc"
~~~

**Kỳ vọng:** nếu SSH authentication/transport thành công và remote shell hiểu <code>exit</code>, client thường trả 7. Nếu SSH thất bại trước khi chạy command, status có thể là code lỗi client (ví dụ 255), không phải remote app code.

### 27.12. Thí nghiệm L — remote command với stdin được cung cấp (chỉ host thử nghiệm)

~~~bash
# Không dùng -n vì command cần local data.
# printf 'row\n' | ssh -T student@example-host 'wc -c'
~~~

**Kỳ vọng:** với remote <code>wc</code> tương ứng, sẽ đếm bytes nhận được. Với chuỗi ASCII <code>row\n</code>, thường là 4 bytes. Không cấp PTY khi muốn bảo toàn bytes.

### 27.13. Thí nghiệm M — command mode và shell mode (chỉ host thử nghiệm)

So sánh:

~~~bash
# Mẫu interactive shell:
# ssh student@example-host

# Mẫu exec chỉ đọc:
# ssh -n -T student@example-host 'pwd -P'
~~~

**Câu hỏi:** ở đâu có khả năng nhận prompt; nơi nào dùng cwd/path của remote; nơi nào có thể đọc profile khác?

**Đáp án:** shell interactive thường cho prompt, command mode có một command; cả hai dùng remote cwd theo session setup của server, không tự dùng cwd của local. Startup/profile tùy shell mode/account config, không nên khẳng định cùng môi trường.

### 27.14. Thí nghiệm N — an toàn khi host key thay đổi

**Tình huống:** runner nhận <code>REMOTE HOST IDENTIFICATION HAS CHANGED</code> hoặc cảnh báo tương đương.

**Đáp án mong đợi:** dừng công việc, không tự xóa known_hosts/disable checking, xác minh host-key rotation hoặc sự cố mạng/security qua kênh tin cậy. Chỉ sau khi xác định đúng host identity mới cập nhật trust record theo quy trình.

### 27.15. Thí nghiệm O — mô phỏng retry bất định

**Tình huống:** remote script tạo resource rồi connection bị ngắt trước khi SSH nhận exit status. Retry ngay có an toàn không?

**Đáp án:** không có bảo đảm. Remote side effect có thể đã hoàn tất; phải kiểm tra job ID/resource state hoặc dùng idempotency key, không retry mù quáng.

### 27.16. Thí nghiệm P — đọc log không lộ secrets

**Câu hỏi:** làm sao biết remote command cần một biến <code>APP_MODE</code> mà không in mọi environment?

**Đáp án:** dùng command kiểm tra **tên cụ thể và trạng thái set/unset**, không dump toàn env. Nếu cần giá trị, kiểm soát quyền xem và sanitize; token hoặc secret values không nên xuất hiện trong logs. Việc user local export biến không chứng minh remote nhận nó.

## 28. Hai mươi câu hỏi tự kiểm tra có đáp án

### Câu 1. ssh user@host và ssh user@host 'command' có giống nhau?

**Đáp án:** không. Lệnh đầu thường yêu cầu shell session có thể dùng tương tác, lệnh thứ hai yêu cầu exec một command và mặc định thường không cấp PTY. Cả hai phải tuân theo authentication, authorization và server policy.

### Câu 2. Remote command không PTY có nghĩa không có remote shell parser?

**Đáp án:** không. Trong OpenSSH thông dụng, remote command string thường được chạy thông qua shell của user với cơ chế <code>-c</code>; vẫn có expansion, quoting và executable lookup.

### Câu 3. Có PTY có chắc shell interactive?

**Đáp án:** không. PTY là terminal device, interactive là mode của shell. Một command có thể chạy với PTY nhưng noninteractive.

### Câu 4. Khi nào nên dùng ssh -T?

**Đáp án:** khi không cần terminal, đặc biệt với structured output, script/data streams và jobs cần log ổn định. Nhưng vẫn cần xem yêu cầu của remote program và server policy.

### Câu 5. ssh -n và ssh -N khác nhau ở đâu?

**Đáp án:** <code>-n</code> chặn đọc local stdin (null input); <code>-N</code> không thực hiện remote command, dùng cho những workflow như forwarding được cấp phép.

### Câu 6. Tại sao ssh trong while read có thể bỏ hosts?

**Đáp án:** SSH client có thể đọc stdin của vòng lặp. Dùng <code>-n</code> khi remote command không cần stdin; nếu cần data stream thì thiết kế descriptor/input khác.

### Câu 7. Dùng ssh -t có sửa được mọi lỗi sudo prompt trong CI?

**Đáp án:** không. PTY không cấp sudo permissions hay credentials. Một job không tương tác vẫn có thể đợi xác thực; cần policy/service identity được cấp và xử lý <code>sudo -n</code> phù hợp.

### Câu 8. Vì sao PATH remote exec khác phiên interactive?

**Đáp án:** login/interactive startup, rc/profile, PAM, account shell, server config và toolchain setup có thể khác. Không dựa vào profile interactive; kiểm tra remote exec thật và chỉ định executable/config rõ.

### Câu 9. Export biến local có tự tạo biến tương ứng ở remote?

**Đáp án:** không. OpenSSH có thể dùng SendEnv/SetEnv phía client và AcceptEnv phía server, nhưng phải được cấu hình/cho phép. Không tự truyền toàn bộ environment.

### Câu 10. Local single quote quanh remote command giải quyết toàn bộ shell injection?

**Đáp án:** không. Nó ngăn local expansion của text được quote, nhưng remote command vẫn bị remote shell parse. Không đưa dữ liệu chưa tin cậy vào command string.

### Câu 11. ssh host command "$arg" có bảo toàn nguyên một argument ở remote?

**Đáp án:** không được mặc định. Với OpenSSH, arguments có thể được ghép thành remote command string; remote shell phân tách lại. Dùng remote program/API có data interface rõ và tránh ghép string từ input chưa tin cậy.

### Câu 12. Redirection ngoài remote quotes tạo file ở đâu?

**Đáp án:** tại local shell. Redirection nằm trong remote command string được remote shell thực hiện và tạo file ở remote (theo cwd, permissions và policy remote).

### Câu 13. Vì sao stream qua SSH -T thường phù hợp hơn khi chuyển binary?

**Đáp án:** không có terminal line discipline gây các biến đổi phục vụ giao diện. Tuy vậy, producer/consumer còn có thể tự biến đổi bytes; cần checksum/hash nếu byte identity quan trọng.

### Câu 14. Mã SSH exit 255 luôn có nghĩa network failure?

**Đáp án:** không. OpenSSH dùng 255 cho nhiều lỗi client/transport/authentication, nhưng remote app cũng có thể trả 255. Cần kết hợp logs và trạng thái remote để phân loại.

### Câu 15. BatchMode=yes có tự giải quyết host key chưa được trust?

**Đáp án:** không. Cần provision và xác minh host key/certificate. Với StrictHostKeyChecking=yes, unknown/mismatch phải fail thay vì tự chấp thuận.

### Câu 16. ssh-keyscan đủ để biết host key thật chưa?

**Đáp án:** không. Nó thu thập key đang được công bố trên network; nếu không xác minh fingerprint từ nguồn độc lập, vẫn có nguy cơ tin nhầm host.

### Câu 17. ssh -i keyfile có đồng nghĩa remote chắc chấp nhận key?

**Đáp án:** không. Remote server có authorized keys/cert policy riêng, user account, key validity, permissions và restrictions. Authentication chỉ thành công khi toàn bộ điều kiện liên quan được thỏa mãn.

### Câu 18. Local timeout đóng ssh có chắc remote task đã bị hủy?

**Đáp án:** không. Remote child có thể còn sống hoặc có side effects đã commit. Cần remote cancellation/job manager và reconciliation nếu công việc quan trọng.

### Câu 19. Remote exec qua cùng ControlMaster có chia sẻ environment như một interactive shell?

**Đáp án:** không. Multiplexing có thể tái sử dụng SSH connection, không tự biến các remote exec processes thành một shell dùng chung biến/cwd của lệnh trước.

### Câu 20. Remote command in “Started” và SSH trả 0 có nghĩa background job đã hoàn thành?

**Đáp án:** không. Nó có thể chỉ xác nhận khởi chạy. Cần job ID, trạng thái completion và output verification riêng.
## 29. Ma trận lựa chọn cách chạy SSH theo mục tiêu

| Mục tiêu | Cách tiếp cận thường phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| Vào remote shell để làm việc trực tiếp | <code>ssh user@host</code> khi được cấp quyền | Nhầm interactive shell với quyền cao |
| Thực hiện một command chỉ đọc trong automation | <code>ssh -n -T</code> với remote executable đã kiểm chứng | Chờ stdin hoặc PTY không cần thiết |
| Tool cần terminal thực sự | <code>ssh -t</code> nếu server policy cho phép | Ép PTY cho raw data/JSON |
| Structured stdout/CSV/JSON | No PTY, output schema rõ | Progress bar, ANSI, stderr trộn vào data |
| Remote command cần nhận file từ local stdin | <code>ssh -T host 'tool'</code> với redirection/pipe phù hợp | Dùng <code>-n</code> khiến remote thấy EOF |
| Remote command không cần stdin trong loop | <code>-n</code>/<code>StdinNull</code> | SSH ăn mất danh sách hosts |
| Gửi script shell cố định qua stdin | <code>ssh -T host 'sh -s'</code> với code đã review | Ghép input tùy ý vào script source |
| Chuyển file có byte-level contract | SFTP/SCP hoặc SSH no-PTY stream + hash verification | Dùng PTY hoặc text normalize vô ý |
| Remote command có paths/arguments phức tạp | Remote script/API với data format rõ | Nối input chưa tin cậy thành command string |
| CI không có người nhập password | Machine identity được cấp + <code>BatchMode=yes</code> | Bypass MFA, lưu key thô trong repo |
| CI cần xác minh server identity | Known_hosts/host cert từ nguồn tin cậy + strict checking | Tự chấp nhận host key chưa xác minh |
| Một command cần quyền khác trên remote | Rule sudo/service identity tối thiểu | Ép PTY hoặc mở quyền toàn bộ |
| Remote command chạy chậm | Per-connect timeout + overall deadline | Nhầm ServerAliveInterval với job timeout |
| Remote có background task dài hạn | Job manager/API submit-status-cancel | Chỉ dùng <code>&</code> rồi coi là xong |
| Gọi nhiều hosts tuần tự | Inventory tin cậy, <code>-n</code>, per-host status | Chạy với host string chưa được validate |
| Gọi nhiều hosts song song | Bounded concurrency và audit | Spawn vô hạn, mất status từng host |
| Kết nối qua bastion hợp lệ | <code>ProxyJump</code> theo policy | Bật forwarding tùy tiện |
| Cần dùng SSH agent | Agent theo policy, ít quyền | Bật <code>-A</code> mặc định tới host không tin |
| Gọi từ PowerShell/Windows | Native argv rõ, capture <code>$LASTEXITCODE</code> | Copy nguyên quote rules của Bash sang CMD |
| Host key mismatch | Dừng và xác minh rotation/incident | Xóa known_hosts hoặc tắt kiểm tra |
| SSH trả 255 | Điều tra cả SSH và remote app | Gọi mọi 255 là network timeout |
| Kết nối được nhưng tool không tìm thấy | Kiểm tra PATH/profile của remote exec | Dựa vào login shell của phiên interactive |
| Local output file không xuất hiện | Kiểm tra redirection ở phía nào | Nhầm remote path với local path |
| Retry sau disconnect | Xác minh trạng thái remote/idempotency | Tạo duplicate side effects |

### 29.1. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A["Mục tiêu SSH là gì?"] --> B{"Cần nhập lệnh thủ công?"}
    B -->|Có| C["Shell session, cân nhắc PTY và authorization"]
    B -->|Không| D{"Cần nhận input từ local?"}
    D -->|Không| E["Exec + -n + -T, BatchMode và host trust"]
    D -->|Có| F["Exec + -T, nối stdin/file có schema"]
    E --> G{"Remote task hoàn tất nhanh?"}
    F --> G
    G -->|Có| H["Thu exit status + validate stdout"]
    G -->|Không| I["Deadline, job ID, cancel/status và reconciliation"]
    C --> J["Quản lý interactive session lifecycle"]
    H --> K["Log sạch, không lộ secret và cleanup"]
    I --> K
~~~

Cây quyết định giúp chọn interface, không thay thế chính sách quyền trên máy chủ. Bất cứ khi nào host identity, user identity hoặc remote command chưa được cấp phép, **không kết nối hoặc thực hiện command** chỉ để thử cho đến khi điều kiện được xác nhận.

## 30. Checklist trước khi chạy SSH trong tự động hóa

### 30.1. Host và quyền

- **Đích là host được cấp phép**, được định danh bằng hostname/alias đáng tin.
- **Host public key/certificate đã được xác minh độc lập** và provisioned.
- **Không tắt StrictHostKeyChecking** để chữa lỗi unknown/mismatch host.
- **User account có đúng quyền tối thiểu** cho command.
- **Key/certificate được bảo vệ**, không commit private key hay in credentials vào logs.
- **BatchMode phù hợp** với luồng xác thực đã được cấp.
- **Không bật agent forwarding mặc định**; xem trust boundary của remote.
- **Nếu đi qua bastion**, xác minh policy và host trust ở từng chặng cần thiết.

### 30.2. Remote request và shell

- **Biết mình cần shell session hay exec request.**
- **Biết remote default shell là loại nào**, không mặc định Bash nếu là Windows/Unix khác.
- **Phân biệt PTY với interactive shell**, không gọi hai khái niệm là một.
- **Dùng -T khi cần data streams không qua terminal.**
- **Chỉ dùng -t/-tt nếu tool thực sự cần terminal và policy cho phép.**
- **Không coi PTY là cách lách sudo/authentication prompt**.
- **Không giả định login/non-login shells có cùng PATH/profile**.
- **Không đưa data chưa tin cậy vào remote command string**.
- **Biết SSH command arguments có thể bị remote shell parse lại**.

### 30.3. Stdin/stdout/stderr và paths

- **Xác định remote command có cần stdin không** trước khi bật <code>-n</code>.
- **Trong while read, tránh SSH tiêu thụ stdin của loop** khi remote không cần input.
- **Không dùng PTY cho binary hoặc structured output** nếu cần giữ bytes.
- **Giữ stdout có schema** và stderr cho diagnostics khi interface yêu cầu.
- **Không parse progress text hoặc ANSI output** như protocol dữ liệu ổn định.
- **Phân biệt dấu >, <, | ở local với dấu nằm trong remote quotes**.
- **Biết cwd/path ở local và remote là hai context riêng**.
- **Nếu artifact quan trọng, kiểm tra path, size, schema và hash** ở nơi phù hợp.
- **Không dựa vào một config/variable chỉ tồn tại trên laptop**.

### 30.4. Môi trường và privilege

- **Kiểm tra PATH, HOME, executable version ở remote exec context**.
- **Không mặc định SendEnv/AcceptEnv truyền mọi biến**.
- **Không truyền secrets qua env/logs/argv không được quản lý**.
- **Không dùng USER/HOME strings làm OS authorization**.
- **Phân biệt SSH authentication với remote sudo policy**.
- **Nếu dùng sudo, cần rule tối thiểu được cấp**, không tự nâng hoặc mở rộng.
- **Không dùng bash -lc chỉ để giấu lỗi PATH**, vì login startup có side effects.

### 30.5. Reliability và vòng đời

- **Có ConnectTimeout** cho bước kết nối.
- **Có overall deadline** cho remote operation, không chỉ keepalive.
- **Thu đúng SSH exit status** và phân loại 255 một cách thận trọng.
- **Không để logging hoặc local pipeline che lỗi remote**.
- **Không coi SSH trả 0 khi start background job là completion**.
- **Có job ID/cancel/status cho remote task dài hạn**.
- **Retry hữu hạn và idempotent**, tránh duplicate khi status không chắc chắn.
- **Quản lý concurrency khi gọi nhiều hosts**.
- **Cleanup resource theo ownership**, không kill theo tên process chung.
- **Có reconciliation khi local timeout nhưng remote side effect có thể vẫn tồn tại**.

### 30.6. Kiểm tra trước khi triển khai CI

- **Kiểm tra cả shell session và command mode** trên host thử nghiệm được phép.
- **Thử no-PTY, stdin EOF và stdin có dữ liệu** tùy contract.
- **Thử PATH/cwd khác**, login/non-login shell và tool not found.
- **Thử host key unknown/mismatch bằng mô hình kiểm thử an toàn**, không vô hiệu hóa trust.
- **Thử thiếu credentials trong BatchMode**, job phải fail không prompt.
- **Thử remote exit code nonzero** và pipeline che status.
- **Thử stdout là JSON/data sạch**, stderr riêng và không in secrets.
- **Thử timeout/connection loss**, kiểm tra job status và resource ownership.
- **Thử argument có whitespace/quasi-metacharacters** qua giao thức input được thiết kế an toàn.
- **Thử trên đúng client shell/version và remote OS/version**.
- **Ghi rõ success criteria và rollback** trước khi tự động chạy hàng loạt.

### 30.7. Sáu câu hỏi cuối cùng

1. **Kết nối đến ai?** Host key và user identity có được kiểm tra/cấp phép không?
2. **Yêu cầu gì?** Shell tương tác, remote exec, truyền file hay job lâu dài?
3. **Shell nào parse?** Biến, quote, path, redirection được diễn giải ở local hay remote?
4. **Dữ liệu đi đâu?** stdin có bị chặn, stdout/stderr có sạch và file ghi ở máy nào?
5. **Khi lỗi sẽ ra sao?** Có timeout, mã thoát, log, retry policy và phân loại lỗi SSH/remote app không?
6. **Làm sao biết đã xong?** Remote process đã hoàn thành, artifact được kiểm tra và tài nguyên được cleanup đúng owner chưa?

---

**Ghi nhớ:** <code>ssh user@host</code> thường mở **shell session** để làm việc tương tác; <code>ssh user@host 'command'</code> yêu cầu **exec một command** với shell/startup/environment có thể khác và thường **không cấp PTY**. <code>-t</code> yêu cầu terminal, <code>-T</code> tắt terminal, <code>-n</code> không đọc local stdin, còn <code>-N</code> không chạy remote command. Local shell và remote shell có thể **parse cùng một command qua nhiều tầng**, nên quote ở local không tự làm input an toàn ở remote. SSH không mặc định copy toàn bộ environment, và sudo trên remote còn có policy riêng. Trong automation, cần **host-key trust được xác minh, authentication không prompt, command path và dữ liệu rõ, stdout/stderr/exit status được kiểm tra, timeout/cancellation và idempotency cho side effects**. Chạy được trong một terminal SSH interactive chưa chứng minh cùng logic sẽ đúng khi SSH exec không tương tác; hãy kiểm thử **đúng request, đúng user, đúng shell, đúng streams và đúng vòng đời thực tế**.