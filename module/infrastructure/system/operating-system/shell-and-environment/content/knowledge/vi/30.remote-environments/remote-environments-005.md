# Terminal ảo và ảnh hưởng tới đầu vào hoặc tín hiệu

Bạn đăng nhập một máy Linux qua SSH và chạy một chương trình tương tác. Khi nhấn **Ctrl+C**, chương trình dừng. Nhưng nếu gọi cùng chương trình bằng lệnh SSH từ script CI không cấp terminal, Ctrl+C ở máy đang chạy script đôi khi chỉ dừng client SSH; tiến trình ở máy từ xa không nhất thiết nhận tín hiệu tương tự. Một số công cụ in dấu nhắc mật khẩu khi bạn mở terminal bình thường, nhưng báo `stdin is not a tty` khi chạy qua pipe. Một công cụ khác vốn ghi lỗi ở stderr lại xuất hiện trong luồng đầu ra stdout nếu được chạy qua pseudo-terminal.

Những hiện tượng trên thường không phải lỗi chương trình. Chúng xuất phát từ cách **terminal, pseudo-terminal (PTY), luồng byte và tín hiệu** kết nối với process.

Bài **“Terminal ảo và ảnh hưởng tới đầu vào hoặc tín hiệu”** thuộc chương **Môi trường từ xa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module hướng tới việc làm chủ shell, đường dẫn, quoting, biến môi trường, luồng I/O, pipeline, mã thoát, script, PATH, tiến trình và sự khác nhau giữa Bash với PowerShell. Trong bài này, các kiến thức đó được đặt vào bối cảnh SSH, container, phiên terminal từ xa, CI và chương trình cần tương tác.

> **Nguyên tắc:** Có PTY hay không làm thay đổi **đường đi của input/output và cách terminal driver xử lý control characters**. Đừng coi việc bật `-t`, gõ `Ctrl+C` hoặc đặt `TERM=xterm` là ba cách tương đương để “sửa terminal”. Phải xác định chương trình cần **dữ liệu qua stdin**, **một terminal thực sự để hỏi người dùng**, hay **tín hiệu quản lý tiến trình**.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt terminal emulator, terminal device, TTY, PTY, shell và process.
- Giải thích cặp PTY master/slave và vai trò terminal driver trong hệ Unix-like.
- Phân biệt stdin/stdout/stderr dưới dạng pipe, file, socket và PTY.
- Hiểu `isatty`, `test -t`, `tty` và kết quả của chúng khi không có terminal.
- Giải thích sự khác nhau giữa **dữ liệu byte** `0x03` và **tín hiệu SIGINT**.
- Mô tả cách Ctrl+C, Ctrl+Z, Ctrl+\ và Ctrl+D hoạt động theo terminal mode.
- Hiểu canonical/cooked mode, raw mode, echo, line editing và terminal size.
- Nắm process group, foreground job, controlling terminal và job control.
- Phân biệt SIGINT, SIGTSTP, SIGTERM, SIGHUP và SIGWINCH.
- Biết khi nào SSH tự cấp PTY và cách dùng `-t`, `-tt`, `-T`.
- Phân tích vì sao có PTY thường gộp output và error streams ở phía hiển thị.
- Hiểu tác động của PTY đến input, buffering, prompts, text encoding và newline.
- Không nhầm “thiếu PTY” với “stdin bị đóng” hoặc “terminal không hỗ trợ màu”.
- Giải thích vòng đời process khi kết nối SSH/PTY bị đóng, và giới hạn của SIGHUP.
- Hiểu `tmux`/`screen` giữ phiên terminal như thế nào, và khác `nohup` ra sao.
- Phân biệt `docker exec -i`, `docker exec -t`, `kubectl exec -i -t` và trường hợp CI không có TTY.
- Nhận biết các điểm khác giữa POSIX PTY với Windows Console/ConPTY/PowerShell.
- Chọn cách chạy phù hợp cho automation, password prompts và các công cụ interactive.
- Chẩn đoán các lỗi “not a tty”, “input device is not a TTY”, “inappropriate ioctl for device”, mất màu, mất tín hiệu và command bị treo.
- Thiết kế scripts có xử lý exit codes, tín hiệu và cleanup mà không bắt buộc có terminal.
- Nhận biết rủi ro terminal escape sequences, injection qua output và log secrets.
- Thực hành các tình huống có đáp án mà không cần quyền quản trị.

## 2. Terminal không phải shell

Một phiên làm việc thông thường có các lớp:

~~~mermaid
flowchart LR
    A["Bàn phím / cửa sổ terminal"] --> B["Terminal emulator"]
    B <-->|"Byte stream / terminal protocol"| C["Terminal device / PTY"]
    C <-->|"stdin, stdout, stderr"| D["Shell"]
    D --> E["Foreground application"]
    D --> F["Background jobs"]
~~~

**Terminal emulator** là giao diện hiển thị và thu input (ví dụ một cửa sổ terminal trên desktop). **Shell** là chương trình phân tích lệnh như Bash, zsh hoặc PowerShell. **Terminal device** là giao diện I/O mà các process có thể tương tác; trên Unix-like, một PTY thường cung cấp đầu cuối giống terminal cho process.

Các tên gọi dễ bị trộn lẫn:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Terminal emulator | Giao diện hiện ký tự, màu, vị trí con trỏ và gửi phím |
| TTY | Giao diện terminal theo mô hình hệ điều hành, có line discipline/termios trên Unix-like |
| PTY | Pseudo-terminal: cặp endpoint mô phỏng terminal |
| Shell | Interpreter chạy commands/scripts, không phải terminal |
| Controlling terminal | Terminal gắn với session/process theo cơ chế job control |
| Foreground process group | Nhóm process nhận một số terminal-generated signals |
| stdin/stdout/stderr | File descriptors/streams 0, 1, 2; chúng có thể trỏ tới nhiều loại đối tượng |
| SSH connection | Kênh truyền dữ liệu, có thể có hoặc không yêu cầu PTY từ host xa |

### Tên “terminal ảo” có thể gây mơ hồ

Trong Linux, khái niệm **virtual console** như `/dev/tty1` không đồng nghĩa **pseudo-terminal** như `/dev/pts/3`, và cũng không đồng nghĩa với một terminal emulator có giao diện đồ họa. Trong bài này, **PTY** là trung tâm, đặc biệt khi truy cập từ xa.

## 3. Cặp PTY master/slave hoạt động ra sao?

Trên Unix-like, PTY có hai đầu:

~~~mermaid
flowchart LR
    A["SSH client / terminal emulator"] <-->|"network / terminal bytes"| B["SSH server / PTY master"]
    B <-->|"PTY driver"| C["PTY slave /dev/pts/N"]
    C <-->|"terminal I/O"| D["Remote shell và foreground job"]
~~~

- **Master**: đầu được terminal emulator, SSH server hoặc chương trình quản lý PTY điều khiển.
- **Slave**: đầu được đưa vào process như một thiết bị terminal cho stdin/stdout/stderr.
- **Kernel terminal driver/line discipline**: có thể xử lý echo, canonical input, special characters và terminal-generated signals.
- **Process/session**: shell và những chương trình do nó chạy tương tác qua phía slave.

Một process nhìn `/dev/pts/N` như terminal; nó không cần biết phía master đang được điều khiển bởi terminal emulator cục bộ, SSH server hay một công cụ multiplexing.

### Hai nhận định phải giữ tách biệt

1. Có một **kênh truyền bytes** giữa terminal và process.
2. Có **terminal semantics**: xử lý phím điều khiển, mode, window size, foreground process group, interactive prompt và một số signals.

Pipe có chức năng truyền byte tốt, nhưng **không tự có mọi terminal semantics**.

## 4. Pipe, file và PTY đều có thể nối với file descriptor 0

Một chương trình Unix-like thường nhận:

~~~text
fd 0 = stdin
fd 1 = stdout
fd 2 = stderr
~~~

Nhưng chúng không bắt buộc là terminal.

~~~text
interactive command:
  stdin  -> PTY
  stdout -> PTY
  stderr -> PTY

non-interactive pipeline:
  stdin  -> pipe/file
  stdout -> pipe/file
  stderr -> pipe/file khác hoặc stderr của caller
~~~

### Ví dụ với pipeline

~~~bash
printf 'one\ntwo\n' | cat
~~~

Stdin của `cat` là **pipe**, không phải terminal, dù lệnh được gõ trong cửa sổ terminal. `cat` vẫn nhận đầy đủ input.

### Ví dụ redirect

~~~bash
cat < input.txt > output.txt 2> error.txt
~~~

Các descriptors bị redirect đến files. Chương trình vẫn là process bình thường; việc có hay không có terminal phụ thuộc các fd và controlling terminal khác.

### Không suy “có terminal” chỉ từ việc nhìn thấy stdout

Một chương trình có thể in text ra CI log trong khi `stdin` không có TTY. Cửa sổ hiển thị log không biến stdin của chương trình trở thành terminal.

## 5. Cách kiểm tra TTY trong shell

Bash có thể kiểm tra từng file descriptor:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin is a TTY\n'
else
    printf 'stdin is not a TTY\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout is a TTY\n'
else
    printf 'stdout is not a TTY\n'
fi

if [[ -t 2 ]]; then
    printf 'stderr is a TTY\n' >&2
else
    printf 'stderr is not a TTY\n' >&2
fi
~~~

`[[ -t N ]]` là cú pháp Bash. Với POSIX-compatible `test`, nhiều shell hỗ trợ:

~~~bash
test -t 0
printf 'status=%s\n' "$?"
~~~

Đừng dùng mỗi `test -t 0` để kết luận stdout/stderr cũng là TTY: descriptors có thể được redirect độc lập.

### Lệnh `tty`

~~~bash
tty
~~~

Khi stdin là terminal, `tty` thường in tên terminal device, ví dụ `/dev/pts/2`. Nếu stdin không phải terminal, thường in `not a tty` và trả nonzero status.

**Lưu ý:** `tty` kiểm tra kết nối theo stdin của chính lệnh. Khi stdin được redirect, kết quả có thể khác dù process có **controlling terminal** được truy cập bằng `/dev/tty`.

## 6. Ba phép thử khác nhau với cùng một session

Tại một terminal tương tác, thử:

~~~bash
tty
tty < /dev/null
printf 'hello\n' | tty
~~~

- `tty` đầu có thể in `/dev/pts/N` nếu stdin của nó là PTY.
- `tty < /dev/null` có stdin là null device, nên có thể in `not a tty`.
- `printf ... | tty` có stdin là pipe, nên cũng có thể in `not a tty`.

Bản thân cửa sổ terminal vẫn tồn tại. Sự khác biệt là **fd 0 của process `tty`**.

### Khi dùng `/dev/tty`

Trên nhiều Unix-like systems, `/dev/tty` biểu diễn controlling terminal của process nếu có. Ví dụ:

~~~bash
if [[ -r /dev/tty ]]; then
    printf 'This process may have a controlling TTY\n'
fi
~~~

Đây chỉ là một check thô. Quyền mode, controlling-terminal state và thời điểm mở đều ảnh hưởng; `[[ -r ]]` không bảo đảm thao tác open sau đó thành công. Một CI process có thể không có controlling TTY và `/dev/tty` không dùng được.

## 7. `isatty` trong Python và Node.js

Trong Python:

~~~python
import sys

print("stdin:", sys.stdin.isatty())
print("stdout:", sys.stdout.isatty())
print("stderr:", sys.stderr.isatty())
~~~

Trong Node.js:

~~~javascript
console.log("stdin:", Boolean(process.stdin.isTTY));
console.log("stdout:", Boolean(process.stdout.isTTY));
console.log("stderr:", Boolean(process.stderr.isTTY));
~~~

Các giá trị có thể khác nhau theo stream và cách runner/launcher kết nối process.

### Vì sao quan trọng?

Nhiều thư viện dùng TTY detection để quyết định:

- In progress bar hay log dạng từng dòng.
- Bật màu ANSI hay không.
- Hiển thị interactive menu.
- Đọc password bằng prompt.
- Vào “watch mode” hoặc hiển thị cursor controls.
- Bật line editing/history.
- Yêu cầu kích thước terminal.

**TTY detection là dữ kiện**, không phải yêu cầu mọi tool phải bắt buộc có TTY. Nhiều chương trình có CLI flags như `--no-color`, `--no-progress`, `--yes` hay `--non-interactive` tùy từng tool, phù hợp hơn khi tự động hóa.

## 8. Input và output khi không cấp PTY

Ví dụ một lệnh SSH chạy từ script:

~~~bash
ssh -T remote.example.invalid 'printf "hello from remote\n"'
~~~

`-T` yêu cầu **không cấp pseudo-terminal**. Nếu SSH được cấu hình cho phép lệnh và đăng nhập, chương trình remote có thể nhận stdin/stdout/stderr qua SSH channels mà **không có controlling PTY** từ kết nối này.

### Không PTY không có nghĩa stdin chắc chắn đóng

Nếu local SSH client nhận stdin từ một pipe:

~~~bash
printf 'first\nsecond\n' |
    ssh -T remote.example.invalid 'cat'
~~~

Dữ liệu có thể được chuyển tới `cat` remote qua SSH channel rồi in lại. Không có PTY nhưng vẫn có **stdin bytes**.

### Và có PTY không đồng nghĩa stdin được cấp dữ liệu vô hạn

Nếu stdin local là EOF hoặc bị đóng, một chương trình remote vẫn có thể nhận EOF, báo input unavailable hoặc ở trạng thái chờ theo thiết kế. Việc “có PTY” không tự tạo ra người dùng đang gõ.

## 9. Khi cấp PTY, dữ liệu đi qua terminal driver

Với remote PTY, chuỗi input có thể được xử lý trước khi application nhận:

- Echo input trở lại output.
- Gom input thành line (canonical mode).
- Xử lý erase/kill characters.
- Chuyển Ctrl+C thành SIGINT khi `ISIG` bật.
- Chuyển Ctrl+Z thành SIGTSTP khi job control/terminal semantics cho phép.
- Chuyển Ctrl+D thành EOF indication trong canonical mode theo điều kiện cụ thể.
- Áp dụng các phép đổi newline/output tùy termios flags.

Vì thế, gửi cùng một chuỗi bytes vào **pipe** và **PTY** có thể cho kết quả khác nhau.

### Không tự diễn giải raw input bytes là ký tự Unicode hiển thị

Một terminal emulator có thể gửi UTF-8 bytes cho chữ tiếng Việt; terminal driver và ứng dụng có thể dùng locale/encoding riêng để diễn giải. TTY/PTY xác định cách đưa dữ liệu đến process, **không tự giải quyết mismatch UTF-8 hoặc font**.

## 10. Canonical (cooked) mode và line editing

Trong canonical mode, terminal driver thường cung cấp line-oriented input. Người dùng gõ, sửa bằng Backspace và nhấn Enter; chương trình đang chờ `read` có thể chỉ nhận dữ liệu sau khi một dòng được hoàn tất.

Ví dụ:

~~~bash
IFS= read -r answer
printf 'received %s characters\n' "${#answer}"
~~~

Khi stdin là PTY trong canonical mode, user thường cần nhấn Enter. Khi stdin là pipe, chương trình đọc bytes từ pipe và hành vi phụ thuộc dữ liệu người gửi; không có line editing do terminal driver trên đầu pipe.

### Echo không phải output của ứng dụng

Nếu bạn gõ chữ và thấy nó xuất hiện ngay trên terminal, ký tự ấy có thể được **terminal echo**, không phải ứng dụng đã in lại. Vì vậy transcript log qua PTY có thể chứa ký tự input echo ngay cả khi chương trình không chủ động log.

### Cẩn thận password input

Program nhận password thường cố **tắt echo** trong lúc đọc. Nếu terminal không tồn tại hoặc không cho phép thay mode, chương trình có thể từ chối, dùng API khác hoặc lỗi. Không tự chuyển secret sang command-line arguments chỉ để tránh yêu cầu TTY.

## 11. Raw/noncanonical mode thay đổi ngữ nghĩa Ctrl+C

Trong raw hoặc noncanonical mode, input có thể được giao cho ứng dụng gần như từng byte thay vì theo dòng. Khi `ISIG` bị tắt, các ký tự control như Ctrl+C **có thể được chuyển thành bytes** thay vì làm terminal driver phát SIGINT.

Đó là lý do những công cụ như editor toàn màn hình, terminal UI hoặc terminal multiplexer có thể nhận phím Ctrl+C/Ctrl+Z theo cách riêng, thay vì luôn để shell xử lý.

### Không coi mọi “raw mode” là một cấu hình duy nhất

Terminal settings có nhiều flags độc lập:

- `ICANON`: canonical vs noncanonical input.
- `ECHO`: terminal có echo input hay không.
- `ISIG`: có diễn giải special characters tạo terminal-generated signals hay không.
- `IXON`: phần mềm flow control liên quan Ctrl+S/Ctrl+Q trong một số cấu hình.
- `VMIN`/`VTIME`: điều kiện read trong noncanonical mode.

`stty raw` là một preset theo implementation; không nên suy mọi ứng dụng có “raw mode” cùng thiết lập cờ và hành vi giống nhau.

## 12. `stty` quan sát terminal mode và giới hạn của nó

Trên Unix-like, khi process có một controlling terminal và được phép mở nó:

~~~bash
stty -a < /dev/tty
~~~

Lệnh trên hỏi terminal settings qua terminal device. Bạn có thể gặp tên flags như `icanon`, `echo`, `isig`, `ixon`, `intr`, `susp`, `eof`. Các giá trị thực tế khác theo OS và cấu hình.

### Phân biệt ba cách gọi

~~~bash
stty -a
stty -a < /dev/tty
stty -a < /dev/null
~~~

- Dạng đầu dùng stdin của chính `stty`: nếu là TTY, có thể thành công.
- Dạng thứ hai yêu cầu mở controlling terminal rõ ràng; thất bại nếu process không có terminal hoặc thiếu quyền.
- Dạng thứ ba thường báo lỗi kiểu `Inappropriate ioctl for device` vì `/dev/null` không phải TTY.

Một lệnh `stty` có thể **thất bại có chủ đích trong CI không PTY**; không mặc định đó là thiếu quyền user.

### Không tự dùng `stty raw`/`stty -echo` trong CI

Những lệnh ấy thay đổi trạng thái terminal và có thể khiến cửa sổ không hiện chữ gõ, không xuống dòng đúng hoặc Ctrl+C không còn hoạt động như mong muốn. Khi đang học, chỉ dùng `stty -a` để quan sát. Nếu một chương trình tự thay terminal mode, nó phải **restore state trong cleanup**, kể cả khi gặp error/signal.

## 13. Ctrl+C tạo tín hiệu gì, và do ai tạo?

Trong một terminal Unix-like thông thường:

1. User nhấn **Ctrl+C**.
2. Terminal emulator/SSH client chuyển thông tin phím thành control character tương ứng tới phía PTY.
3. Nếu terminal driver được cấu hình `ISIG` và ký tự interrupt phù hợp (thường `^C`), driver phát **SIGINT** đến **foreground process group** của controlling terminal.
4. Process nhận signal có thể thực hiện default action, ignore, block hoặc xử lý bằng signal handler tùy chương trình.

~~~mermaid
flowchart LR
    A["Ctrl+C từ bàn phím"] --> B["PTY input stream"]
    B --> C{"ISIG và VINTR enabled?"}
    C -->|Có| D["SIGINT tới foreground process group"]
    C -->|Không| E["Input bytes tới ứng dụng theo mode"]
    D --> F["Application handler/default action"]
~~~

### Không phải shell luôn là process bị ngắt

Khi shell đang chạy một foreground job, shell thường trao foreground terminal control cho **process group của job đó**. Vì vậy Ctrl+C thường ngắt job đang chạy thay vì giết shell tương tác.

### `Ctrl+C` không đồng nghĩa `kill -TERM`

- Ctrl+C thông thường dẫn đến **SIGINT** theo terminal semantics.
- `kill -TERM PID` gửi **SIGTERM** đến process cụ thể.
- `kill -INT PID` gửi SIGINT rõ ràng đến PID chỉ định.
- `kill -INT -PGID` (với cú pháp và quyền phù hợp) có thể nhắm process group; phải hiểu chính xác PGID/các process thuộc group trước khi thực hiện.

Không dùng kill theo process group trong môi trường thật nếu chưa xác định đúng đối tượng, tránh ngắt những process không liên quan.

## 14. Process group và foreground job

Một pipeline:

~~~bash
producer | consumer
~~~

thường chứa hai process có thể thuộc **cùng foreground process group** khi Bash thực hiện job control. Vì vậy Ctrl+C có thể tác động **cả pipeline**, không chỉ process cuối.

### Các định danh không giống nhau

| Định danh | Ý nghĩa |
| --- | --- |
| PID | Process ID |
| PPID | Parent process ID |
| PGID | Process group ID |
| SID | Session ID |
| TTY | Terminal device gắn với process theo cách công cụ báo |
| Foreground PGID | Nhóm được controlling terminal xem là foreground |

Trên Linux, một phép quan sát thường dùng:

~~~bash
ps -o pid,ppid,pgid,sid,tty,stat,command -p "$$"
~~~

`ps` flags/format có khác giữa Linux/BSD/macOS; ví dụ này không phải API POSIX hoàn toàn portable. `$$` là PID shell theo Bash semantics, nhưng trong subshell `$$` có thể vẫn phản ánh giá trị shell gốc; `BASHPID` phù hợp hơn khi cần PID process Bash thực tế ở một số tình huống.

### Không suy từ cây parent–child là ai nhận Ctrl+C

Terminal-generated signals được phát đến **foreground process group**, không phải đơn giản “tất cả con của shell” hay “mọi process đang dùng cùng user”. Background process groups có rules truy cập terminal khác.

## 15. Ctrl+Z và SIGTSTP: tạm dừng foreground job

Trong shell tương tác có job control, **Ctrl+Z** thường gửi **SIGTSTP** tới foreground process group; chương trình có thể bị suspend theo default action.

Một shell tương tác có thể hiện:

~~~text
[1]+  Stopped  some-command
~~~

Sau đó Bash có:

~~~bash
jobs
fg
bg
~~~

- `jobs`: xem jobs do **shell hiện tại** theo dõi.
- `fg`: đưa job vào foreground.
- `bg`: tiếp tục job ở background nếu có job phù hợp.

### Không áp dụng trực tiếp cho non-interactive CI shell

CI shell thường **không bật job control** giống shell tương tác và không có controlling TTY. Những lệnh `fg`/`bg` có thể báo `no job control` hoặc không có jobs phù hợp. Một process đang chạy background bằng `&` trong script không tự có cùng giao diện điều khiển như user nhấn Ctrl+Z ở PTY.

### Không nhầm SIGSTOP và SIGTSTP

SIGTSTP có thể được application xử lý hoặc ignore; **SIGSTOP** là tín hiệu dừng không thể catch/ignore theo POSIX semantics. Hai signals không đồng nghĩa trong thiết kế cleanup.

## 16. Ctrl+\ và SIGQUIT

Trong terminal settings mặc định của nhiều hệ Unix-like, **Ctrl+\\** được map thành `VQUIT` và tạo **SIGQUIT** khi `ISIG` đang bật.

SIGQUIT thường có default action kết thúc process và có thể sinh core dump theo OS/core policy. Điều đó khác Ctrl+C/SIGINT.

### Lưu ý thực hành

Không dùng Ctrl+\ tùy tiện để “thoát chương trình treo” trên hệ thống chứa dữ liệu nhạy cảm: core dumps có thể chứa memory data, bao gồm credentials. Dùng giao diện quit sạch của ứng dụng hoặc quy trình kết thúc được quản lý.

### Mapping có thể thay đổi

Trong `stty -a`, ký tự `quit` có thể bị đổi hoặc disable. Không coi Ctrl+\ luôn tạo SIGQUIT trên mọi terminal, mọi OS hoặc trong raw mode.

## 17. Ctrl+D thường là EOF indication, không phải tín hiệu

Trong canonical mode, Ctrl+D thường là ký tự `VEOF`:

- Nếu buffer line chưa có ký tự, một lần `read` có thể trả **0 bytes** (EOF condition cho lần đọc).
- Nếu đã có ký tự đang chờ, terminal có thể giao chúng cho application **không cần newline**.
- Ctrl+D không phải một POSIX signal tương đương SIGINT hay SIGTERM.
- Khi stdin là pipe hoặc file, EOF đến từ **đầu đọc hết dữ liệu/đầu ghi đóng**, không phải “phím Ctrl+D gửi signal”.

Ví dụ:

~~~bash
IFS= read -r line
status=$?
printf 'read status=%s\n' "$status"
~~~

Trong một Bash terminal interactive với stdin theo canonical mode, Ctrl+D ở đầu dòng có thể làm `read` báo EOF/nonzero. Nhưng khi stdin là pipe, behavior phụ thuộc bytes và closure của pipe.

### Chẩn đoán công cụ “đợi mãi”

Nếu process đang chờ stdin mà CI giữ pipe mở nhưng không gửi dữ liệu, nó có thể **đợi** thay vì nhận EOF. Để không cấp input:

~~~bash
mytool < /dev/null
~~~

Hãy dùng flag non-interactive của `mytool` nếu có; `/dev/null` chỉ giúp gửi EOF, không tự trả lời các câu hỏi của chương trình.

## 18. Ctrl+S và Ctrl+Q: software flow control

Trong một số terminal modes với `IXON`, Ctrl+S/Ctrl+Q có thể điều khiển flow control: dừng/tiếp tục output của terminal thay vì trở thành text input bình thường. Kết quả là người dùng thấy màn hình có vẻ “đóng băng”, dù process vẫn chạy.

### Triệu chứng

- Có input hoặc process vẫn làm việc nhưng màn hình ngừng cập nhật.
- Ctrl+Q có thể khôi phục hiển thị nếu đó đúng là flow control.
- Nếu `IXON` không bật hoặc terminal emulator/ứng dụng xử lý riêng, behavior khác.

### Không suy đoán khi SSH không phản hồi

Một kết nối có thể thực sự bị mất mạng, process bị block, pager chờ input hoặc flow control đang giữ output. Xác định tình huống thay vì gửi hàng loạt control keys làm trạng thái khó theo dõi.

## 19. Terminal size, `SIGWINCH` và giao diện toàn màn hình

PTY có thể mang thông tin kích thước hàng/cột. Khi người dùng resize cửa sổ, terminal client/SSH có thể cập nhật window size của remote PTY và hệ thống có thể gửi **SIGWINCH** đến foreground process group theo quy tắc OS.

Các tools như `vim`, `less`, `top`, `htop` hoặc terminal UIs có thể cần thông tin này để vẽ đúng giao diện.

### Quan sát kích thước

Trong terminal hỗ trợ:

~~~bash
stty size < /dev/tty
~~~

Kết quả thường gồm `rows columns`, ví dụ `24 80`. Nếu không có controlling TTY, lệnh có thể thất bại.

### `COLUMNS` không thay PTY

Đặt:

~~~bash
COLUMNS=120
~~~

chỉ đặt một shell variable (nếu không export); ngay cả `export COLUMNS=120` cũng **không tạo ra PTY** hoặc thay kích thước kernel winsize theo mọi ứng dụng. Một số tools đọc `COLUMNS`, các tools khác gọi ioctl hoặc dùng terminal API.

### SSH có thể gửi resize events

Trong kết nối interactive PTY, SSH client/server thường chuyển thông tin thay đổi kích thước terminal. Khi chạy SSH không PTY, không có cơ chế PTY resize tương đương cho remote process.

## 20. Buffering thay đổi khi stdout là PTY

Nhiều ứng dụng và runtime quyết định buffering theo loại stream:

- stdout gắn TTY có thể được **line-buffered** ở một số thư viện C.
- stdout gắn pipe/file có thể **block-buffered**.
- stderr thường có cơ chế buffering riêng.
- Python, Node và ứng dụng tự quản I/O có behavior khác, không bắt buộc theo quy tắc C stdio.

### Hiện tượng thực tế

Một chương trình cứ in progress nhưng qua SSH `-T` và pipe người xem không thấy dữ liệu ngay; trong phiên PTY output lại đến theo từng dòng.

### Cách sửa cho automation

- Nếu chương trình cung cấp flag flush/line-buffering, dùng flag chính thức.
- Với Python, có thể dùng `python -u` hoặc environment `PYTHONUNBUFFERED=1` trong trường hợp phù hợp.
- Với công cụ có `--no-progress`/`--plain`, chọn output theo từng dòng.
- Tránh tự buộc PTY chỉ để “làm output xuất hiện sớm” khi pipeline cần stdout/stderr sạch và byte-exact.

### Không kết luận “mất output”

Dữ liệu có thể đang nằm trong application buffer, SSH/channel buffer hoặc pipeline processor. Kiểm tra process state, flush policy và thời điểm stream đóng trước khi nghi thất lạc.

## 21. Newline và echo qua PTY không giống pipe byte-for-byte

Trên Unix-like PTY, các termios output flags (ví dụ `ONLCR` trong cấu hình phổ biến) có thể chuyển newline `\n` thành `\r\n` ở output. Input có thể được chuyển `\r`/`\n` theo flags khác.

### Hệ quả

- Log ghi từ một phiên PTY có thể chứa carriage return và ANSI escape sequences.
- Output từ progress bar có thể dùng `\r` để viết đè một dòng.
- Chương trình có echo có thể khiến input xuất hiện trong transcript dù app không in.
- Dữ liệu binary hoặc giao thức line-delimited rất dễ bị thay đổi nếu đi qua terminal processing.

### Quy tắc

**Khi cần bytes chính xác**, ưu tiên stream/pipe/file hoặc cơ chế chuyển dữ liệu như SCP/SFTP/rsync phù hợp. Đừng chạy transfer binary qua một PTY chỉ vì nó có vẻ giống terminal thật.
## 22. SSH mặc định cấp PTY khi nào?

Trong cách sử dụng OpenSSH thông thường:

~~~bash
ssh user@remote.example.invalid
~~~

nếu bạn mở một **phiên đăng nhập tương tác** từ local terminal và điều kiện server/config cho phép, SSH thường yêu cầu remote PTY để bạn sử dụng shell như trên màn hình terminal.

Nhưng:

~~~bash
ssh user@remote.example.invalid 'uname -a'
~~~

khi chỉ định **remote command**, SSH thường **không tự cấp PTY** nếu không có cấu hình yêu cầu. Lệnh được chạy theo remote execution context; stdin/out/err có thể đi qua các SSH channels.

### Không suy từ tên “SSH session” rằng PTY chắc chắn tồn tại

Hành vi chịu ảnh hưởng bởi:

- Có remote command được chỉ định hay không.
- Local stdin có phải TTY không.
- `-t`, `-tt`, `-T` và `RequestTTY` trong SSH config.
- Server policy như `PermitTTY` hoặc account restrictions.
- Remote launcher/shell/forced commands.
- Runner/CI/container có cấp local terminal hay không.

Để kiểm tra **ở host xa**, dùng một lệnh read-only:

~~~bash
ssh user@remote.example.invalid 'tty; test -t 0 && echo stdin-tty || echo stdin-not-tty'
~~~

`tty` có thể trả nonzero; đoạn trên chỉ minh họa và không chỉnh tài nguyên remote.

## 23. `ssh -t`, `ssh -tt` và `ssh -T`

| Option OpenSSH | Ý nghĩa cơ bản | Khi nào cân nhắc |
| --- | --- | --- |
| `-t` | Yêu cầu cấp pseudo-terminal phía remote | Chương trình tương tác cần TTY |
| `-tt` | Buộc yêu cầu TTY ngay cả trong một số trường hợp local input không là TTY | Trường hợp đặc biệt, sau khi hiểu giới hạn |
| `-T` | Tắt yêu cầu pseudo-terminal | Commands/batch processing/streams |
| `-n` | Chuyển stdin local của SSH tới `/dev/null` theo client semantics | Không muốn SSH đọc stdin của script |
| `-o BatchMode=yes` | Ngăn một số tương tác hỏi password/passphrase trong SSH client | Automation fail-fast không có người nhập |

### So sánh cách gọi

~~~bash
# Không yêu cầu PTY.
ssh -T user@remote.example.invalid 'printf "hello\n"'

# Yêu cầu PTY nếu điều kiện cho phép.
ssh -t user@remote.example.invalid 'tty'

# Buộc yêu cầu PTY dù local input không phải terminal theo một số trường hợp.
ssh -tt user@remote.example.invalid 'tty'
~~~

Không có điều gì bảo đảm `-tt` thắng server-side policy: nếu server không cho cấp PTY, yêu cầu vẫn có thể bị từ chối.

### Dùng `-tt` có thể tạo tác dụng phụ

- Echo input không mong muốn.
- CRLF/line discipline transformation.
- Output của program bị trộn stdout/stderr.
- Interactive programs chờ input và làm CI treo.
- Control characters bị terminal driver diễn giải.
- Kết quả khó parse như dữ liệu máy.

**Không ép `-tt` mặc định cho mọi remote command.** Hãy hỏi chương trình thực sự cần TTY hay chỉ cần stdin data.

## 24. SSH không PTY và việc giữ stdout/stderr tách biệt

Với non-PTY execution, SSH có thể chuyển **stdout** và **stderr** của remote process qua các stream/channel thích hợp, để local shell redirect riêng:

~~~bash
ssh -T user@remote.example.invalid \
    'printf "result\n"; printf "diagnostic\n" >&2' \
    >stdout.txt 2>stderr.txt
~~~

Nếu remote execution thành công, output `result` có thể vào `stdout.txt`, còn `diagnostic` vào `stderr.txt`. Stderr file cũng có thể chứa **diagnostics của SSH client**; do vậy nó không nhất thiết chỉ chứa stderr của remote application.

### Vì sao hữu ích cho automation?

- Dữ liệu máy đọc cần stdout sạch.
- Error messages cần stderr riêng.
- JSON/CSV output không bị lẫn terminal echo, ANSI progress hoặc prompts.
- Exit status và retry có thể dựa vào application contract.

### `ssh -T` không “tắt” stderr hoặc stdin

Nó tắt PTY allocation, **không tự đóng file descriptors**. Nếu bạn muốn không cấp input, dùng thêm `-n` hoặc `< /dev/null`; nếu muốn cấp input bytes, redirect file/pipe như một chương trình bình thường.

## 25. SSH cấp PTY thường gộp output và error vào luồng terminal

Khi remote process có stdin/stdout/stderr nối vào **cùng PTY slave**, các bytes do nó ghi tới fd 1 và 2 đều có thể đi vào **cùng PTY master stream** để hiển thị qua SSH.

~~~bash
ssh -tt user@remote.example.invalid \
    'printf "result\n"; printf "warning\n" >&2' \
    >combined.txt 2>ssh-client-errors.txt
~~~

Trong tình huống PTY được cấp thành công:

- `combined.txt` có thể chứa **cả** `result` và `warning` của remote command.
- `ssh-client-errors.txt` thu stderr của **local SSH client** và có thể không chứa `warning` từ remote process.
- PTY output có thể chứa CRLF, ANSI escapes và echo.

### Tại sao việc này quan trọng?

Một script parser lấy stdout rồi cho vào `jq` có thể bị hỏng do warnings hoặc prompts trộn lẫn. Nếu bạn cần output byte-exact, **chọn non-PTY mode** hoặc thiết kế remote application ghi output vào file/cơ chế truyền riêng; không chỉ redirect fd 2 của SSH client rồi nghĩ đã tách remote stderr.

### Có thể remote process redirect stderr riêng trước PTY không?

Có, remote shell có thể redirect output của một program vào **remote file** hoặc pipeline riêng trước khi đến PTY, tùy cách gọi. Nhưng khi stdout/stderr đã nhập vào cùng PTY stream, local SSH client không thể tự khôi phục nguồn gốc từng byte.

## 26. SSH stdin có thể bị tiêu thụ ngoài ý muốn

Một tình huống khi đọc file theo vòng lặp:

~~~bash
while IFS= read -r host; do
    ssh "$host" 'printf "checked\n"'
done < hosts.txt
~~~

Nếu `ssh` **đọc từ stdin** của vòng lặp, nó có thể tiêu thụ các dòng tiếp theo trong `hosts.txt`, khiến vòng lặp kết thúc sớm. Điều này xảy ra **ngay cả khi không cấp PTY**.

### Khi remote command không cần stdin

~~~bash
while IFS= read -r host; do
    ssh -n -T "$host" 'printf "checked\n"'
done < hosts.txt
~~~

`-n` làm SSH không đọc stdin của vòng lặp; `-T` tránh PTY không cần thiết. Trong thực tế phải xác thực `host` theo allowed targets/config, kiểm soát SSH trust/credentials và xử lý exit status; không lấy hostnames tùy ý từ file không tin cậy mà tự mở kết nối có quyền cao.

### Khi remote command thực sự cần stdin

Không dùng `-n` nếu bạn muốn gửi data. Ví dụ:

~~~bash
printf 'one\ntwo\n' | ssh -T user@remote.example.invalid 'cat'
~~~

Đây là một **stream protocol đơn giản** qua stdin/stdout, không cần PTY. Các tool nhận stdin structured/binary thường phù hợp với non-PTY hơn.

## 27. SSH và program hỏi password hoặc passphrase

Một số tools như `sudo`, `su`, `passwd` hoặc interactive SSH authentication có thể yêu cầu **terminal** theo security design/policy. Trong CI không PTY, bạn có thể gặp:

~~~text
a terminal is required to read the password
stdin is not a tty
the input device is not a TTY
~~~

### Ba câu hỏi khác nhau

1. **SSH client** cần nhập password/passphrase để xác thực tới server?
2. **Remote shell/program** cần TTY để đọc password hoặc điều khiển job?
3. **Automation** có cơ chế credential không tương tác được cấp phép hay không?

Đừng vội dùng `ssh -tt` để chữa cả ba. `ssh -tt` yêu cầu PTY **phía remote**, không tự cấp một bàn phím/người dùng tương tác cho local SSH client đang chạy trong CI.

### Cách thiết kế cho automation

- Với SSH client: cấu hình credential và host-key verification được tổ chức quản lý; dùng `BatchMode=yes` để fail nhanh thay vì treo chờ user.
- Với `sudo` remote: dùng quyền chính xác qua policy quản trị; có thể dùng chế độ noninteractive `sudo -n` để báo rõ nếu cần mật khẩu, khi policy cho phép.
- Với tác vụ tương tác thật: yêu cầu người thao tác mở phiên SSH có TTY được cấp hợp lệ.
- Không truyền password như command-line argument hoặc hard-code secret vào `printf | sudo -S` để vượt một yêu cầu TTY mà chưa đánh giá bảo mật.

**Thiếu TTY** và **thiếu quyền** là hai lỗi độc lập. Có PTY vẫn không cấp privilege.

## 28. Ctrl+C qua SSH có PTY và không PTY

Với remote PTY:

~~~text
local terminal -> SSH client -> network -> remote PTY master
    -> remote PTY line discipline -> SIGINT to foreground group
~~~

Trong cấu hình thông thường, khi người dùng bấm Ctrl+C ở phiên SSH tương tác, remote foreground job có thể nhận SIGINT nhờ remote terminal driver. Nhưng điều đó vẫn tùy terminal modes, foreground group, ứng dụng và cách SSH client xử lý input.

### Với SSH không PTY

Remote stdin có thể là stream. Một byte `0x03` truyền qua stream **không tự trở thành SIGINT** bởi remote PTY driver, vì có thể không có PTY. Nếu Ctrl+C ở local terminal khiến local SSH client bị interrupt, remote process có thể bị ảnh hưởng **gián tiếp** khi channel đóng, gặp EOF/SIGPIPE hoặc bị remote session manager cleanup — không có bảo đảm “remote nhận SIGINT”.

### Kết luận đúng

- **Ctrl+C** là hành động tại terminal/client.
- **SIGINT remote** là một kết quả có điều kiện của terminal/job-control path.
- **SSH channel close** là một sự kiện khác.
- **Remote process termination** là hành vi phụ thuộc process, shell, handlers và session cleanup.

Nếu automation cần kết thúc remote job chắc chắn, thiết kế quản lý **remote PID/process group/service** theo cách an toàn và có xác nhận, thay vì chỉ mô phỏng tổ hợp phím Ctrl+C.

## 29. Đóng cửa sổ SSH và SIGHUP: không luôn kết thúc mọi tiến trình

Trên Unix-like, khi controlling terminal bị hang up, các quy tắc hệ thống có thể dẫn tới **SIGHUP** (hangup signal) gửi tới session leader/foreground process groups hoặc các jobs qua shell tùy cấu hình.

Một số chương trình khi nhận SIGHUP sẽ thoát; một số có handler; một số đã detach và tiếp tục. Shell có thể còn chuyển tiếp SIGHUP cho jobs mà nó quản lý. Điều này phụ thuộc OS, shell và job-control settings.

### Những nhận định quá mạnh cần tránh

- “Đóng SSH là remote process chắc chắn chết.” — Không đúng trong mọi trường hợp.
- “Chạy với `&` thì process chắc chắn sống sau disconnect.” — Không bảo đảm.
- “`nohup` bảo đảm job tồn tại qua reboot.” — Sai.
- “Nếu không có PTY thì không có signal nào.” — Sai; process vẫn nhận signals qua OS APIs hoặc từ process khác.

### Khác biệt giữa session termination và signal

SSH TCP connection bị mất, PTY master bị đóng, shell kết thúc hoặc process parent exit là các sự kiện có liên hệ nhưng **không hoàn toàn đồng nghĩa**. Phải quan sát process thực tế và thiết kế lifecycle thay vì dự đoán từ trạng thái cửa sổ.

## 30. `nohup`, `disown`, `setsid`, service manager và `tmux`

Các công cụ này giải quyết những vấn đề khác nhau:

| Cơ chế | Mục tiêu thường gặp | Không bảo đảm |
| --- | --- | --- |
| `nohup` | Chạy command với disposition bỏ qua SIGHUP, có xử lý output mặc định | Không bảo đảm survive reboot, không quản lý restart |
| Bash `disown` | Thay cách shell theo dõi/notify job, có thể tránh shell gửi HUP theo tùy chọn | Không chặn mọi nguồn signals/EOF/SIGPIPE |
| `setsid` | Khởi tạo session mới theo công cụ/API hỗ trợ | Không tự cho process daemonization hoàn chỉnh |
| `tmux`/`screen` | Duy trì terminal session thông qua server/multiplexer | Không bảo đảm chống reboot/server crash |
| `systemd`/service manager | Quản lý service lifecycle, restart, logs, dependencies | Cần cấu hình/permission và policy đúng |

### Vì sao `nohup command &` vẫn có thể thất bại?

Nếu program tiếp tục cần stdin, tài nguyên network session hoặc file descriptors đã đóng, nó vẫn có thể lỗi. `nohup` chủ yếu làm thay đổi phản ứng với **SIGHUP**, không sửa logic ứng dụng.

### Khi nào chọn service manager?

Nếu một job cần chạy lâu dài, tự khởi động lại, có health checks, logs và quản trị vòng đời, đừng giữ nó trong một SSH terminal tùy hứng. Dùng service/job scheduler phù hợp với quyền được cấp.

## 31. `tmux`/`screen` tạo terminal bền qua phiên client

Một terminal multiplexer như `tmux` thường có server process quản lý các pseudo-terminals và sessions. Client kết nối để hiển thị/nhận input; khi client detach, server có thể giữ session và programs bên trong tiếp tục chạy.

~~~text
SSH client A
    |
    v
tmux client  ---> tmux server ---> PTY ---> shell/program
                                      ^
SSH client B ---> tmux client ---------|
~~~

### Điều gì vẫn thay đổi?

- Terminal size có thể đổi theo client khi attach.
- `TERM`/terminfo và chương trình rendering cần tương thích.
- Một session có thể tồn tại nhưng không có client attached.
- Nếu server process/host bị dừng, không có bảo đảm dữ liệu trong terminal được giữ.
- Nhiều clients attach cùng session có thể ảnh hưởng input/size.

### Một số commands mang tính minh họa

~~~bash
tmux list-sessions
tmux attach-session -t mysession
~~~

Các lệnh chỉ phù hợp khi `tmux` đã cài và session thật tồn tại. Không tự tạo session hoặc kết nối tới session của người khác trên remote host khi chưa được phép. Với automation cần output chuẩn, không dùng tmux như một phương án thay thế job outputs/logging chính thức.

## 32. `ssh -n` và `ssh -T` giải quyết hai vấn đề khác nhau

Đây là một phân biệt đặc biệt quan trọng:

~~~bash
ssh -n -T user@remote.example.invalid 'some-command'
~~~

- `-n`: SSH client không đọc dữ liệu từ **local stdin** (trong OpenSSH, chuyển stdin từ `/dev/null`).
- `-T`: yêu cầu **không allocate remote PTY**.

Bạn có thể dùng `-T` **mà vẫn gửi stdin**; và có thể dùng `-n` để bảo vệ stdin vòng lặp ngay cả khi các điều kiện PTY là vấn đề khác.

### Đừng coi `-n` là “no interactive output”

`-n` không tắt remote stdout/stderr và không mặc định biến program remote thành noninteractive. Nếu program remote vẫn cố mở `/dev/tty` hoặc chờ một tài nguyên khác, nó có thể báo lỗi hoặc chờ theo logic riêng.

### Khi automation cần không tương tác thật

Có thể dùng:

~~~bash
ssh -n -T -o BatchMode=yes user@remote.example.invalid 'some-command'
~~~

Nhưng chỉ chọn cách này sau khi có SSH authentication và trust policy hợp lệ. Nó không thay remote program flags/timeout/exit status handling; công cụ bên trong vẫn phải được thiết kế cho batch mode.
## 33. Docker `run/exec -i` và `-t` không đồng nghĩa

Docker có hai lựa chọn độc lập khi chạy hoặc vào process của container:

| Flag | Ý nghĩa chính |
| --- | --- |
| `-i` / `--interactive` | Giữ stdin mở/attach theo cơ chế Docker |
| `-t` / `--tty` | Cấp pseudo-terminal cho process trong container |
| `-it` | Kết hợp stdin tương tác và PTY |
| Không `-i` | Có thể không có stdin stream được mở/attach |
| Không `-t` | Không cấp PTY, stdout/stderr thường thích hợp để tách logs |

### Khi muốn mở shell tương tác

~~~bash
docker exec -it demo-container sh
~~~

Ví dụ chỉ hợp lệ khi container `demo-container` đã chạy, image có `sh` và user được phép thao tác. Container sẽ có PTY để shell hiển thị prompt và nhận control keys.

### Khi muốn chạy lệnh tự động

~~~bash
docker exec demo-container sh -c 'printf "ready\n"'
~~~

Không cần PTY cho một lệnh in output. Trong CI, việc dùng `-t` khi **local stdin không có TTY** có thể báo lỗi kiểu:

~~~text
the input device is not a TTY
~~~

### Khi cần truyền data vào stdin

~~~bash
printf 'one\ntwo\n' | docker exec -i demo-container cat
~~~

Dùng `-i` mà **không buộc `-t`** giúp tránh các phép biến đổi byte do PTY. Container phải có `cat` và được phép chạy; ví dụ chỉ minh họa.

## 34. Vì sao `docker exec -it` có thể thất bại trong CI?

Một developer chạy:

~~~bash
docker exec -it demo-container sh
~~~

trong terminal interactive nên thấy prompt. Cùng lệnh trong CI có thể lỗi vì job stdout/stderr được thu log, stdin không phải TTY hoặc không có người dùng tương tác.

### Sửa đúng theo mục tiêu

- **Chạy lệnh kiểm tra**: bỏ `-it` nếu command không cần input.
- **Gửi dữ liệu vào stdin**: giữ `-i`, bỏ `-t` trừ khi terminal semantics thật sự cần.
- **Điều khiển một shell bằng tay**: dùng console interactive/exec session có PTY được cấp phép.
- **Công cụ hỏi password**: chọn cơ chế auth noninteractive an toàn thay vì ép PTY mù quáng.

### `docker attach` là chuyện khác

`docker attach` nối vào streams của process container đang chạy, còn `docker exec` tạo process mới trong container. Chúng có lifecycle và tín hiệu khác nhau; không coi attach/exec như cùng một “terminal”.

### PTY trong container không cấp quyền host

Bật `-t` không biến user trong container thành root hay cấp thêm Linux capabilities. Quyền thực tế phụ thuộc user, image, container security config và host/orchestration policy.

## 35. Kubernetes `kubectl exec -i -t` và CI

Kubernetes CLI thường có cú pháp:

~~~bash
kubectl exec -it demo-pod -- sh
~~~

Nếu pod/container đang chạy, có `sh` và người dùng có RBAC quyền exec, lệnh có thể mở shell interactive với PTY.

### Khi CI không có terminal

~~~bash
kubectl exec demo-pod -- sh -c 'printf "ready\n"'
~~~

không cần `-it` cho một command một lần. Nếu command cần stdin:

~~~bash
printf 'hello\n' | kubectl exec -i demo-pod -- cat
~~~

không yêu cầu `-t` khi chỉ muốn gửi bytes.

### Những lỗi khác TTY

- `Forbidden`: Kubernetes RBAC không cho exec.
- `NotFound`: pod/container/path không tồn tại.
- `container not found`: sai tên container.
- `command not found`: image không chứa `sh`/`bash`/tool.
- `input is not a terminal`: thiếu local TTY hoặc cách attach không phù hợp.
- `deadline exceeded`/connection errors: control-plane/network/lifecycle.

Không dùng `-it` để “sửa” RBAC, không thêm shell vào image production chỉ để gỡ một lỗi stdin. Dùng công cụ quan sát và chính sách vận hành phù hợp.

## 36. PTY trong môi trường CI không phải mặc định

CI runners thường thiết kế cho **batch execution**:

- Stdin có thể là EOF, pipe hoặc đóng.
- Stdout/stderr được thu vào log collector.
- Không có foreground terminal process group như terminal người dùng.
- Không có terminal window để hiển thị progress bar, pager hoặc TUI.
- Shell có thể là noninteractive và không bật job control.
- Timeout/cancellation do runner điều phối chứ không nhất thiết gửi Ctrl+C.

### Kiểm tra có chủ đích

~~~bash
if [[ -t 0 && -t 1 ]]; then
    printf 'interactive TTY-like input/output\n'
else
    printf 'no interactive TTY on stdin/stdout\n'
fi
~~~

Nếu chương trình có `--non-interactive`, `--no-progress` hoặc `--no-color`, chọn các options đó theo tài liệu của tool. **Không tạo PTY chỉ để CI “có vẻ giống laptop”** nếu đầu ra cần parse chính xác và bước không có người điều khiển.

## 37. `TERM`, terminfo và ANSI color không tạo PTY

Biến `TERM` thường mô tả một terminal type/capability profile, ví dụ:

~~~bash
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

Nhưng:

~~~bash
TERM=xterm-256color mytool
~~~

**không cấp PTY**. Nó chỉ đặt environment variable cho `mytool` (nếu dùng shell hỗ trợ assignment trước command). Tool có thể nhìn `TERM` rồi chọn escape sequences; nếu stdout thực ra là pipe/log, log có thể chứa ANSI control codes.

### Một số dấu hiệu phân biệt

- `TERM` có value nhưng `test -t 1` false: stream vẫn không phải TTY.
- `TERM=dumb` nhưng stdout là PTY: terminal device vẫn tồn tại, app chỉ có capability hint hạn chế.
- Màu được bật bởi flag `--color=always` dù stdout không có TTY.
- `NO_COLOR` là một convention mà nhiều tools tôn trọng, nhưng không phải tất cả.
- SSH có thể chuyển `TERM` sang remote khi cấp PTY theo protocol/config; đừng suy exact behavior cho mọi tool.

### `tput` và terminal capabilities

`tput` dùng terminfo/terminal descriptions nếu được cài. Nó không phải công cụ cấp PTY và có thể thất bại trong môi trường thiếu `TERM` hoặc database. Không dùng `tput` thành công làm bằng chứng job control hoạt động.

## 38. Pager như `less` và chương trình toàn màn hình

Một số CLI tự bật pager hoặc TUI khi stdout là TTY:

~~~bash
git log
less some-file.txt
top
~~~

Trong SSH có PTY, chương trình có thể chờ user nhấn `q` hoặc phím khác. Trong CI không PTY, tool có thể tự tắt pager, in plain output hoặc báo không hỗ trợ terminal.

### Thiết kế automation

- Với Git, có thể dùng `git --no-pager log ...` theo nhu cầu.
- Với tool có chế độ batch, dùng batch mode.
- Với `top` trên Linux, chế độ batch của implementation như `-b` có thể phù hợp (cần xác minh OS/version).
- Với công cụ dùng editor/interactive menu, dùng API/flags rõ hoặc chuyển thao tác sang phiên interactive.

### Đừng gửi chuỗi phím để “thoát pager” trong CI

Một script gửi `q\n` hoặc `Ctrl+C` vào stdin có thể làm hỏng protocol của tool khác, và không bảo đảm program đang chờ pager. Cấu hình tool ở **chế độ noninteractive** rõ ràng hơn.

## 39. `read -p`/terminal prompt khi stdin được redirect

Trong Bash:

~~~bash
read -r -p 'Continue? ' answer
~~~

Khi đọc từ terminal, chương trình có thể hiển thị prompt rồi chờ user. Nhưng nếu stdin đã redirect từ pipe/file, `read` đọc dữ liệu tại stdin; prompt behavior và source data có thể khác. Nếu stdin là EOF, `read` có thể trả nonzero và không có người trả lời.

### Đừng tự đặt default “yes” cho thao tác nguy hiểm

Khi viết script cần hỏi xác nhận trước xóa dữ liệu hoặc deploy, **CI không có người tương tác** không có nghĩa tự động chấp nhận. Thiết kế flag explicit, approvals và permission gates.

### Ví dụ yêu cầu interactive terminal

~~~bash
if [[ ! -t 0 ]]; then
    printf 'This operation requires interactive stdin\n' >&2
    exit 2
fi
~~~

Mẫu này phù hợp với command **thực sự yêu cầu** terminal. Nếu command có thể chạy noninteractive an toàn, tốt hơn là nhận explicit arguments/configuration thay vì bắt mọi job phải có TTY.

## 40. Remote shell startup và login/non-login khác với PTY

Một SSH interactive login thường khởi chạy shell trong bối cảnh khác với:

~~~bash
ssh -T user@remote.example.invalid 'mytool --version'
~~~

Kết quả có thể khác vì:

- Interactive/login shell startup files không giống noninteractive command shell.
- `PATH` được cấu hình trong `.bashrc`/`.profile` theo rule cụ thể.
- Virtual environment, language toolchains hoặc aliases chỉ tồn tại trong phiên interactive.
- Working directory, environment variables, locale hoặc shell implementation khác.
- Remote command không có PTY, nên một số startup scripts có thể tự bỏ qua phần interactive.

### Trường hợp “chỉ chạy khi SSH vào gõ tay”

Đừng mặc định nguyên nhân là thiếu PTY. Có thể `mytool` không nằm trong **PATH của remote noninteractive shell**. Kiểm tra exact command resolution và shell context với dữ liệu không nhạy cảm.

### Cách sửa

- Dùng absolute executable path hoặc thiết lập PATH trong chính remote command/session.
- Dùng đúng shell/interpreter và options được tài liệu hóa.
- Nếu cần env file, nạp qua cơ chế được thiết kế cho automation, không chỉ dựa interactive profile.
- Chỉ cấp PTY khi chương trình cần terminal semantics, không khi lỗi đơn thuần là tool lookup.

## 41. `/dev/tty` và input khác stdin

Một chương trình có thể đọc dữ liệu từ **stdin** hoặc cố mở **controlling terminal** qua `/dev/tty`. Đây là hai nguồn khác nhau.

### Tình huống

~~~bash
printf 'auto-answer\n' | some-interactive-tool
~~~

Nếu tool đọc stdin, nó có thể nhận `auto-answer`. Nếu tool mở `/dev/tty` để hỏi trực tiếp người dùng, pipe data chưa chắc được sử dụng, và khi không có controlling TTY có thể lỗi.

### Vì sao một số tools cố đọc /dev/tty?

- Tránh việc mật khẩu xuất hiện trong data stream thông thường.
- Cho phép hỏi tương tác ngay cả khi stdin được dùng cho file input.
- Thiết kế terminal UI/input riêng.
- Quy định an toàn của tool.

### Không dùng /dev/tty nếu không có controlling terminal

~~~bash
cat </dev/tty
~~~

có thể thất bại trong CI/container detached vì process không có controlling TTY; ví dụ chỉ dùng để hiểu nguyên lý và có thể chờ input vô hạn trong terminal interactive. Không dùng lệnh này làm “health check” mặc định của pipeline.

## 42. Tín hiệu SIGPIPE và stream đóng

Khi một process ghi vào pipe mà không còn reader, Unix-like kernel có thể gửi **SIGPIPE** hoặc write trả lỗi `EPIPE` tùy signal handling/OS. Ví dụ một pipeline bị consumer đóng sớm:

~~~bash
producer | head -n 1
~~~

Producer có thể nhận SIGPIPE khi tiếp tục ghi sau khi `head` đã lấy đủ dòng và thoát.

### Vì sao có liên quan terminal/SSH?

- SSH client/capture tool đóng channel có thể khiến writer gặp closed pipe/socket.
- Output được đưa qua PTY có thể gặp hangup/`EIO` hoặc cơ chế lỗi khác khi master đóng.
- SIGPIPE không phải Ctrl+C/SIGINT.
- Process có thể tiếp tục chạy nhưng báo lỗi write, hoặc dừng theo default action.

### Mã thoát

Trong nhiều shell, một process chết vì signal `N` có thể dẫn đến status dạng `128+N`; ví dụ SIGPIPE thường có số 13 trên Linux. **Đây không phải quy tắc số portable để kết luận từ một exit code duy nhất**: chương trình có thể chủ động trả cùng số đó và signal numbering khác theo OS.

## 43. Signal handlers và `trap` khi không có terminal

Một Bash script có thể chủ động xử lý một số tín hiệu dù **không có PTY**, nếu signal được gửi qua OS hoặc runner:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'received termination request\n' >&2
    exit 143
}

trap on_term TERM

printf 'running process PID=%s\n' "$$"
# Main work would run here.
~~~

Đây là mẫu minh họa semantics, không phải khuyến nghị hard-code exit code 143 cho mọi platform hay signal. Chương trình thường cần cleanup resources cụ thể và bảo toàn exit reason phù hợp.

### Tín hiệu có thể đến từ đâu?

- `kill`/process API được user/process có quyền gọi.
- CI runner cancellation/timeout.
- Service manager.
- Parent supervisor hoặc container runtime.
- Terminal driver khi có controlling PTY phù hợp.

### Không có bảo đảm mọi signal đều xử lý được

`SIGKILL`/`SIGSTOP` không thể catch/ignore. Process có thể bị power loss, kernel panic, network partition, container kill hoặc job cancellation theo cơ chế khác. Cleanup hooks/traps là best-effort; với resource quan trọng cần idempotency, timeouts và external recovery.

## 44. Cleanup khi terminal bị đóng và khi process bị kết thúc

Một script có thể nhận `HUP`, `INT` hoặc `TERM` theo hoàn cảnh, nhưng các signals không phải lúc nào cũng đến qua cùng đường:

| Tình huống | Có thể xảy ra | Không được giả định |
| --- | --- | --- |
| Ctrl+C trong remote PTY | SIGINT tới foreground process group | Mọi remote child đều nhận cùng SIGINT |
| Disconnect SSH PTY | Hangup, SIGHUP, EOF, channel closure | Tất cả processes luôn chết |
| CI cancel | Runner gửi signal/kill theo policy | Luôn tương đương user nhấn Ctrl+C |
| `docker stop` | Runtime có tín hiệu stop/timeout policy | Luôn đúng SIGINT |
| `kill -TERM PID` | SIGTERM gửi đến process nếu được phép | Sẽ clean up nếu process ignore/block |
| Broken stdout pipe | SIGPIPE/EPIPE khi write | Là lỗi stdin hoặc do thiếu TTY |

### Thiết kế cleanup

- Dùng signal handlers phù hợp với runtime.
- Đặt timeout và recovery actions được quản lý.
- Không giữ kết nối DB/file lock bằng terminal foreground session tùy ý.
- Với job chạy lâu, dùng supervisor/service manager hoặc scheduler.
- Không chỉ dựa vào `trap EXIT` để bảo đảm cleanup khi process bị kill cưỡng bức.
## 45. Windows ConPTY khác POSIX PTY ở những điểm nào?

Windows có Windows Console APIs và **ConPTY (Windows Pseudo Console)**, cho phép terminal emulator trao đổi input/output với các console applications. ConPTY hỗ trợ trải nghiệm terminal hiện đại nhưng **không đồng nghĩa hoàn toàn** với thiết bị PTY và line discipline của POSIX.

| Vấn đề | Unix/Linux PTY | Windows Console/ConPTY |
| --- | --- | --- |
| Kết nối process | PTY slave, terminal driver/termios | Console/ConPTY và Windows handles |
| Ctrl+C | Có thể tạo SIGINT tới foreground process group qua `ISIG` | Có thể tạo console control event như CTRL_C_EVENT tùy console host/mode |
| Ctrl+Z | Thường SIGTSTP với job control | Không có cơ chế POSIX SIGTSTP/job control tương đương đầy đủ |
| Input mode | Canonical/raw, echo, termios flags | Console input modes và ứng dụng |
| Điều khiển process | POSIX signals/process groups | Console control events, Win32 process APIs |
| stdout/stderr | Unix file descriptors/PTY | Windows console handles/redirected streams |

### Hệ quả

Không dùng `stty` và Unix `kill -INT` như công cụ áp dụng chung cho mọi Windows process. Ngược lại, một Linux process bên trong WSL vẫn có thể nhận POSIX signals/TTY semantics dù cửa sổ hiển thị là Windows Terminal.

## 46. Ctrl+C trong PowerShell và Windows

Ctrl+C trong một PowerShell host thường yêu cầu dừng pipeline/command hiện tại. Native Windows console programs có thể nhận **console control events**, không đơn thuần là POSIX SIGINT.

Những yếu tố quyết định:

- PowerShell host/phiên bản.
- Native program hay cmdlet.
- Process có gắn console/ConPTY hay chỉ redirected pipes.
- Console mode và cách terminal client truyền input.
- Process đã tách session/console hoặc có handler riêng hay chưa.

**Không bảo đảm** Ctrl+C dừng toàn bộ cây child processes. Với automation nên dùng process supervision, cancellation API, timeouts và xác minh trạng thái thực tế.

### PowerShell remoting là mô hình khác

`Enter-PSSession` và `Invoke-Command` dùng PowerShell remoting semantics/serialized streams trên transport được cấu hình (như PSRP/WSMan), không tự đồng nghĩa với Unix SSH PTY. Các khái niệm Bash `stty`/controlling TTY không mô tả trọn vẹn PowerShell remote session.

## 47. Quan sát redirect streams trên PowerShell

Với .NET console host phù hợp:

~~~powershell
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
[Console]::IsErrorRedirected
~~~

Các giá trị hỗ trợ chẩn đoán **console stream redirection** trên host/runtime đó, không thay hoàn toàn POSIX `isatty` cho mọi ConPTY/IDE/remoting context.

### Đừng nhầm host UI với interactive terminal

`$Host.UI.RawUI` có thể tồn tại trong host nhưng một số methods bị giới hạn hoặc UI không có người nhập. Do đó, không dùng sự tồn tại của `$Host.UI` làm bằng chứng một lệnh remote an toàn để prompt password.

### Windows SSH server

Một OpenSSH server chạy trên Windows có thể gọi PowerShell/CMD/Windows executable. Command:

~~~bash
ssh user@windows-host.example.invalid 'echo hello'
~~~

không bảo đảm remote shell là Bash; nên xác định OS, shell, quoting và process hosting trước khi chẩn đoán. Trên Windows, PATH separator và command lookup cũng khác Linux.

## 48. `TERM` không phải chứng cứ có PTY

Một số shell/terminal clients đặt biến:

~~~bash
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

Giá trị `TERM=xterm-256color` mô tả terminal capability convention, **không tự cấp terminal device**. Nếu stdout là file/pipe, ứng dụng bật màu theo `TERM` có thể in ANSI escapes vào CI logs.

Dùng **hai câu hỏi riêng**: stream có là TTY (`test -t 1`) và app có nhận terminal capability/`TERM` phù hợp không? Khi cần output machine-readable, ưu tiên `--no-color`/`--no-progress` của chính tool hơn là ép `-tt`.

## 49. Terminal escape sequences có rủi ro bảo mật

Remote process có thể in ANSI/VT escape sequences điều khiển cursor, màu, xóa màn hình, title, hyperlink và một số tính năng OSC khác. Output từ host/container hay file log không tin cậy có thể khiến terminal **hiển thị khác raw bytes**.

- Một đoạn control sequence có thể ghi đè/ẩn text hiển thị.
- Hyperlink có thể mang URL đích khác chữ nhìn thấy.
- Một số terminal hỗ trợ control sequences tác động clipboard tùy policy.
- Log từ PTY có thể chứa ANSI escapes, carriage returns, echoed input.
- Transcript terminal có thể làm lộ nội dung prompt, tên host và thông tin nhạy cảm.

**Thực hành an toàn:** Với data chưa tin cậy, chọn plain-output/sanitizing viewer, hạn chế escape rendering; không mặc định `cat` một blob bất kỳ ra terminal có quyền cao là vô hại. Bảo vệ terminal session recording và không upload transcript có credentials vào log/support ticket công khai.

### Không dựa vào password echo-off làm bảo vệ recorder

`stty -echo` chỉ ảnh hưởng terminal echo trong mode phù hợp; những recorder ở tầng input/client có thể vẫn thu ký tự gõ. Không coi nó là giải pháp redaction phổ quát.

## 50. Cây quyết định: thiếu TTY, thiếu stdin hay thiếu tín hiệu?

~~~mermaid
flowchart TD
    A["Remote command behaves differently"] --> B{"Needs interactive terminal?"}
    B -->|No, needs data| C["No PTY; use pipe/file stdin"]
    B -->|Yes| D{"Remote PTY allocated?"}
    D -->|No| E["SSH -t/-tt, server policy, local tty, CI"]
    D -->|Yes| F["Terminal mode / size / prompt / foreground group"]
    C --> G{"Output parses correctly?"}
    G -->|No| H["Buffering, stderr, CRLF, ANSI/echo"]
    G -->|Yes| I["Exit status and data contract"]
    F --> J{"Ctrl+C or disconnect issue?"}
    J -->|Yes| K["SIGINT/HUP/TERM vs channel closure"]
    J -->|No| I
~~~

Đặt năm câu hỏi: **ai tạo process; fd 0/1/2 là gì; controlling terminal có hay không; dữ liệu byte hay tín hiệu được mong đợi; output là terminal UI hay machine-readable data?**

## 51. Bash script chẩn đoán chỉ đọc

Script quan sát chính process hiện tại, không đổi terminal settings, không kill process và không in secrets:

~~~bash
#!/usr/bin/env bash
set -u

printf 'Bash PID=%s\n' "$BASHPID"

for fd in 0 1 2; do
    if [[ -t $fd ]]; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: non-TTY\n' "$fd"
    fi
done

if [[ -t 0 ]]; then
    printf 'stdin tty: '
    tty
fi

if [[ -v TERM ]]; then
    printf 'TERM is set\n'
else
    printf 'TERM is not set\n'
fi

if [[ -r /dev/tty ]]; then
    printf '/dev/tty appears readable\n'
else
    printf '/dev/tty not readable by this check\n'
fi
~~~

### Giới hạn

`BASHPID`/`[[ -v TERM ]]` là Bash-specific. `-r /dev/tty` chỉ là pre-check, không bảo đảm open sau đó thành công. `TERM` set không chứng minh có PTY. Không dùng script này để xác nhận quyền hay controlling terminal của một **process khác**.

### Chạy trong những bối cảnh khác nhau

Có thể so sánh output khi chạy từ Bash terminal, từ stdin `/dev/null`, trong CI không có TTY hoặc trong một SSH remote session được cấp PTY. Không cần root/sudo để quan sát.

## 52. Remote SSH kiểm tra TTY với dummy host

Nếu đã được cấp quyền truy cập host test:

~~~bash
ssh -T user@remote.example.invalid '
  for fd in 0 1 2; do
    if test -t "$fd"; then
      printf "fd %s: TTY\n" "$fd"
    else
      printf "fd %s: non-TTY\n" "$fd"
    fi
  done
'
~~~

So sánh với request PTY (khi có local TTY/server cho phép):

~~~bash
ssh -t user@remote.example.invalid '
  tty
  for fd in 0 1 2; do
    if test -t "$fd"; then
      printf "fd %s: TTY\n" "$fd"
    else
      printf "fd %s: non-TTY\n" "$fd"
    fi
  done
'
~~~

### Giới hạn của phép thử

- Remote shell phải hỗ trợ `test`, `printf`, `tty` như ví dụ.
- `-t` không bảo đảm server cấp PTY.
- Đường truyền/authentication có thể lỗi trước khi chạy remote shell.
- Kết quả PTY không chứng minh Ctrl+C sẽ được app xử lý một cách nhất định.
- Không tắt SSH host-key verification để làm bài tập.

## 53. Tình huống A: SSH vào gõ tay chạy được, CI lại command not found

Developer mở SSH interactive và chạy `mytool` thành công, nhưng:

~~~bash
ssh -T user@remote.example.invalid 'mytool'
~~~

báo không tìm thấy.

**Giả thuyết:** Interactive/login shell có PATH/profile/virtual environment khác noninteractive remote command; có thể cwd khác. Không nhất thiết thiếu PTY.

**Chẩn đoán:** Xác định executable path, remote shell, startup files, cwd và PATH của **đúng execution context**. Dùng absolute path/explicit environment setup trong automation. Chỉ cấp PTY khi tool thật sự yêu cầu interactive terminal.

## 54. Tình huống B: ứng dụng remote hỏi mật khẩu nhưng CI không có TTY

Bước CI gọi:

~~~bash
ssh -t user@remote.example.invalid 'some-interactive-tool'
~~~

và nhận lỗi “not a tty” hoặc không thể nhập.

**Các khả năng:** Local stdin không có TTY; `-t` không cấp được PTY; server không cho PTY; remote tool cố mở `/dev/tty`; CI không có người trả lời prompt.

**Khắc phục:** Ưu tiên flags/API noninteractive và credentials được quản lý; dùng `BatchMode=yes` cho SSH automation; nếu thật sự cần người thao tác thì mở terminal được cấp phép. `-tt` không thay user/password, không cấp quyền mới và có thể làm thay đổi data stream.

## 55. Tình huống C: JSON output bị hỏng khi thêm `ssh -tt`

Một CI script kỳ vọng:

~~~bash
ssh -T user@remote.example.invalid 'app --json' | jq .
~~~

Nhưng khi đổi thành `ssh -tt`, parser `jq` gặp lỗi.

**Nguyên nhân có thể:** Remote stderr/prompts trộn vào PTY stdout, echo input, ANSI progress, CRLF transformations hoặc app chọn interactive display mode.

**Sửa đúng:** Với data JSON dùng **non-PTY**, tắt progress/color và tách errors. Nếu app cần TTY để khởi động nhưng vẫn phải tạo machine-readable output, thiết kế tách kênh dữ liệu/file output chính thức; không “lọc một vài dòng” một cách mong manh.

## 56. Tình huống D: `docker exec -it` lỗi trong CI

Trong terminal developer, `docker exec -it demo-container sh` hoạt động. CI không có local TTY nên option `-t` có thể thất bại.

**Khắc phục theo mục tiêu:** Đối với lệnh không tương tác, dùng `docker exec demo-container command`; nếu muốn gửi stdin bytes dùng `docker exec -i ...`; chỉ `-it` khi thật sự có terminal interactive được cấp. Cấp PTY không cấp quyền vào container hoặc sửa lỗi missing executable.

## 57. Tình huống E: đóng SSH rồi process vẫn chạy (hoặc bị dừng)

Một job chạy từ SSH, sau khi mất kết nối có thể còn hoặc không. Phụ thuộc session leader/shell/job control/SIGHUP, stdin/out, `nohup`, tmux, service manager, ứng dụng và disconnect behavior.

**Không dựa vào việc đóng cửa sổ như một stop command có xác nhận.** Với job cần chạy lâu, dùng service manager/scheduler, logs, health checks và lifecycle controls được cấp phép. Với job cần cancel, dùng API/remote process supervision có xác minh; không gửi Ctrl+C mù quáng rồi coi đã dừng.

## 58. Tình huống F: Ctrl+C không có tác dụng trên remote command

Trong SSH không PTY, local Ctrl+C không tự tạo SIGINT từ terminal driver phía remote. Local SSH client có thể bị ngắt và remote process có thể gặp EOF/channel close hoặc tiếp tục tùy thiết kế.

**Phân biệt rõ:** Ctrl+C (phím), byte 0x03 (dữ liệu), SIGINT (OS signal), channel closure (transport) và process shutdown (kết quả). Nếu cần cancellation trong automation, dùng remote job/process API được hỗ trợ cùng timeout/cleanup policy, tránh giả lập phím.

## 59. Bài tập thực hành có đáp án

Các bài tập sau dùng host giả lập, dummy inputs và những lệnh quan sát. Không chạy remote commands trên host không được cấp phép, không gửi signals tới tiến trình người khác, không đổi terminal settings khi không có cách khôi phục và không sử dụng credentials thật để thử lỗi TTY. Một số lệnh cần Bash/Unix-like utilities; phần Windows có semantics riêng.
### Bài 1 — TTY, PTY và shell

**Câu hỏi:** Terminal emulator, PTY và Bash có phải là cùng một process/khái niệm không?

**Đáp án:** Không. Terminal emulator là giao diện hiển thị/nhận phím; PTY là giao diện terminal giả lập có master/slave và terminal driver; Bash là command interpreter có thể chạy với hoặc không với TTY.

### Bài 2 — PTY master/slave

**Câu hỏi:** Trong SSH interactive tới Linux, process remote thường đọc đầu nào của cặp PTY?

**Đáp án:** Phía **slave** thường được gắn vào process, còn SSH server quản lý master. Terminal driver xử lý terminal modes/tín hiệu theo cấu hình.

### Bài 3 — Kiểm tra stdin

**Yêu cầu:** Trong Bash, kiểm tra stdin của shell hiện tại là TTY hay không.

**Đáp án:**

~~~bash
if [[ -t 0 ]]; then
    echo "stdin is TTY"
else
    echo "stdin is not TTY"
fi
~~~

`[[ -t ]]` là Bash-specific; không suy đồng thời stdout/stderr là TTY.

### Bài 4 — `tty` nhận pipe

**Tình huống:** Trong terminal interactive, chạy `printf 'x\n' | tty`. Vì sao có thể in `not a tty`?

**Đáp án:** stdin của **process `tty`** là pipe; việc shell được gõ trong một terminal không làm mọi child fd 0 là terminal.

### Bài 5 — stdin redirected nhưng có controlling TTY

**Câu hỏi:** Nếu `tty < /dev/null` báo `not a tty`, có thể process vẫn có controlling terminal không?

**Đáp án:** Có. `tty` kiểm tra stdin của nó; `/dev/tty` có thể đại diện controlling terminal nếu tồn tại và được mở. Hai kiểm tra không giống nhau.

### Bài 6 — Python `isatty`

**Yêu cầu:** Xem stdin và stdout của Python là TTY.

**Đáp án:**

~~~python
import sys
print(sys.stdin.isatty(), sys.stdout.isatty())
~~~

Kết quả phụ thuộc từng stream của Python process.

### Bài 7 — Node.js TTY detection

**Yêu cầu:** Trong Node.js, xác định stdout có TTY.

**Đáp án:**

~~~javascript
console.log(Boolean(process.stdout.isTTY));
~~~

`process.stdout.isTTY` không được bảo đảm là Boolean true/false trong mọi stream; ép Boolean ở đây chỉ dùng làm tín hiệu kiểm tra.

### Bài 8 — Ctrl+C gửi gì?

**Câu hỏi:** Trong remote PTY Linux với `ISIG` bật và foreground job, Ctrl+C thường tạo tín hiệu nào?

**Đáp án:** **SIGINT** tới foreground process group. Nó không phải tín hiệu SIGTERM và không luôn chỉ gửi cho một PID.

### Bài 9 — Byte 0x03 có phải SIGINT?

**Câu hỏi:** Gửi byte `0x03` qua SSH `-T` stdin pipe có tự biến thành SIGINT cho remote program không?

**Đáp án:** Không. Nếu không đi qua terminal line discipline thích hợp, nó là input data; app có thể tự diễn giải, nhưng không có terminal-generated SIGINT mặc định.

### Bài 10 — Ctrl+Z

**Câu hỏi:** Ctrl+Z trong terminal Bash interactive thường tạo gì?

**Đáp án:** SIGTSTP tới foreground process group theo terminal configuration; shell có thể quản lý job bằng `jobs`/`fg`/`bg`. Trong CI không PTY/job control, giả định này không còn đúng.

### Bài 11 — Ctrl+D

**Câu hỏi:** Ctrl+D có phải tín hiệu kết thúc process giống SIGTERM không?

**Đáp án:** Không. Trong canonical mode, nó thường là EOF indication theo line buffer state; với pipe/file, EOF là sự kiện hết dữ liệu hoặc không còn writer.

### Bài 12 — Ctrl+\\

**Câu hỏi:** Khi `ISIG` bật với mapping mặc định phổ biến, Ctrl+\\ gửi gì?

**Đáp án:** SIGQUIT, có default action khác SIGINT và có thể tạo core dump tùy policy. Không dùng bừa để dừng chương trình nhạy cảm.

### Bài 13 — Terminal mode

**Yêu cầu:** Xem terminal settings qua controlling TTY nếu có, không thay mode.

**Đáp án:**

~~~bash
stty -a < /dev/tty
~~~

Nếu không có controlling terminal, lệnh có thể thất bại. Không chạy `stty raw`/`stty -echo` khi chưa có kế hoạch restore.

### Bài 14 — Raw mode

**Câu hỏi:** Vì sao Ctrl+C không luôn tạo SIGINT khi ứng dụng như editor điều khiển terminal?

**Đáp án:** Ứng dụng có thể thay `ISIG`/terminal mode; Ctrl+C có thể được đưa vào application dưới dạng bytes để ứng dụng tự xử lý.
### Bài 15 — Foreground process group

**Câu hỏi:** Trong Bash interactive, Ctrl+C tác động tới mọi process con của shell hay một nhóm cụ thể?

**Đáp án:** Terminal driver thường gửi SIGINT tới **foreground process group** của controlling terminal, không phải tự động toàn cây process con của shell.

### Bài 16 — `SIGWINCH`

**Câu hỏi:** Khi resize terminal SSH có PTY, ứng dụng fullscreen có thể nhận tín hiệu nào?

**Đáp án:** SIGWINCH theo terminal/window-size rules. Không có PTY thì không mặc định có cùng đường chuyển resize events.

### Bài 17 — Buffering

**Tình huống:** Program in log ngay trong terminal nhưng output trễ khi chạy qua SSH `-T` và pipe.

**Đáp án:** Có thể do buffering khác nhau giữa TTY và pipe. Dùng chế độ flush/line buffering của app thay vì ép PTY nếu cần output machine-readable.

### Bài 18 — Newline conversion

**Câu hỏi:** Vì sao ghi transcript từ PTY có thể thấy CRLF/`\r` dù app vốn chỉ in `\n`?

**Đáp án:** Terminal output processing như `ONLCR`, progress rendering và echo có thể biến đổi bytes. PTY không phù hợp cho binary/data byte-exact transfer.

### Bài 19 — SSH mặc định remote command

**Câu hỏi:** Khi chạy `ssh host 'uname -a'`, OpenSSH có luôn cấp remote PTY không?

**Đáp án:** Không. Với remote command, thường không cấp PTY theo mặc định, trừ khi flags/config yêu cầu và server cho phép.

### Bài 20 — `ssh -t` so với `ssh -T`

**Yêu cầu:** Chọn option OpenSSH khi tool remote cần terminal interactive; khi chỉ lấy JSON machine-readable.

**Đáp án:** Cân nhắc `-t` cho chương trình tương tác cần TTY; dùng `-T` cho output dữ liệu/automation khi không cần terminal. Quyết định vẫn phải xét stdin/auth/server policy.

### Bài 21 — `ssh -tt`

**Câu hỏi:** `-tt` có bảo đảm server cho cấp PTY hay tự tạo bàn phím tương tác trong CI không?

**Đáp án:** Không. Nó buộc request PTY qua client policy, không vượt server policy và không tạo một người nhập input trong CI.

### Bài 22 — PTY và stderr

**Tình huống:** `ssh -tt host 'cmd' >out 2>err` nhưng output của remote stderr xuất hiện trong `out`.

**Đáp án:** Khi remote stdout/stderr đều gắn vào PTY slave, bytes có thể hợp vào cùng PTY master stream. Local `2>err` chủ yếu capture local SSH client stderr. Dùng non-PTY khi cần tách data/errors.

### Bài 23 — SSH stdin pipe

**Yêu cầu:** Gửi hai dòng tới `cat` remote mà không tạo PTY.

**Đáp án:**

~~~bash
printf 'a\nb\n' | ssh -T user@remote.example.invalid 'cat'
~~~

Chỉ phù hợp với host đã được cấp phép. Không cần `-t` để chuyển stdin data.

### Bài 24 — `ssh -n`

**Câu hỏi:** Tại sao SSH bên trong vòng lặp đọc `hosts.txt` có thể làm mất những dòng còn lại?

**Đáp án:** SSH client có thể đọc cùng stdin của vòng lặp. Nếu remote command không cần input, dùng `ssh -n -T ...` hoặc stdin `/dev/null` theo context.

### Bài 25 — BatchMode

**Yêu cầu:** Trong SSH automation, tránh client tương tác hỏi password nếu credential chưa sẵn.

**Đáp án:**

~~~bash
ssh -n -T -o BatchMode=yes user@remote.example.invalid 'true'
~~~

Dùng khi được cấp quyền host và có cấu hình auth/trust hợp lệ. Nó không làm remote program tự thành noninteractive.

### Bài 26 — App đọc `/dev/tty`

**Câu hỏi:** Vì sao `printf 'answer\n' | program` không đủ để trả lời prompt nếu program cố mở `/dev/tty`?

**Đáp án:** Program không đọc stdin pipe cho prompt ấy; nó mở controlling TTY. Khi không có TTY, có thể lỗi. Dùng API/flag noninteractive của tool thay vì cố đoán giao thức phím.

### Bài 27 — SIGHUP

**Tình huống:** Đóng SSH, process remote có lúc dừng, có lúc vẫn chạy. Có mâu thuẫn không?

**Đáp án:** Không. PTY hangup/SIGHUP, shell job handling, child process session/IO và handlers khác nhau. Không có bảo đảm mọi job chết hoặc sống sau disconnect.

### Bài 28 — tmux so với nohup

**Câu hỏi:** `tmux` và `nohup` có chức năng đồng nhất không?

**Đáp án:** Không. `tmux` quản lý terminal sessions/PTYs thông qua server; `nohup` thay disposition xử lý SIGHUP cho command. Cả hai không thay service manager cho lifecycle production.
### Bài 29 — Docker exec

**Yêu cầu:** Chọn đúng flag Docker exec khi muốn (a) mở shell tương tác; (b) chỉ chạy lệnh; (c) đưa text qua stdin.

**Đáp án:** (a) `docker exec -it container sh`; (b) `docker exec container command`; (c) `producer | docker exec -i container consumer`. Các lệnh đòi container/tool có thật và quyền phù hợp.

### Bài 30 — Docker exec -it trong CI

**Tình huống:** Job không có local TTY, `docker exec -it` báo `the input device is not a TTY`.

**Đáp án:** Đừng ép PTY nếu không cần interactive UI. Bỏ `-t`; giữ `-i` nếu muốn chuyển stdin data. Chỉ dùng TTY khi môi trường thật hỗ trợ và tool cần.

### Bài 31 — Kubernetes exec

**Yêu cầu:** Chạy một command không tương tác trong một pod đã được cấp phép, không yêu cầu PTY.

**Đáp án:**

~~~bash
kubectl exec demo-pod -- sh -c 'printf "ready\n"'
~~~

Lệnh phụ thuộc RBAC, trạng thái pod, image có `sh`. Khi cần pipe input, dùng `kubectl exec -i ...`.

### Bài 32 — `TERM` và PTY

**Câu hỏi:** `TERM=xterm-256color mytool` có tạo PTY không?

**Đáp án:** Không. Nó đặt environment variable mô tả terminal capabilities; `isatty` vẫn phản ánh thực trạng stream.

### Bài 33 — Windows ConPTY

**Câu hỏi:** ConPTY trên Windows có chính là Unix termios/PTy và job-control signals không?

**Đáp án:** Không. ConPTY/Windows Console có interfaces và control events riêng, dù hỗ trợ terminal emulation. Không đồng nhất Ctrl+C Windows với terminal-generated POSIX SIGINT cho foreground process group.

### Bài 34 — PowerShell remoting

**Câu hỏi:** `Invoke-Command` qua PS remoting có nghĩa luôn có Linux-style PTY không?

**Đáp án:** Không. PS remoting sử dụng serialization/stream/rpc semantics riêng; tùy transport/host. `stty` không phải công cụ mặc định cho Windows PowerShell remoting.

### Bài 35 — Terminal escape injection

**Tình huống:** Một remote log do đối tượng không tin cậy kiểm soát làm terminal xóa nội dung hiển thị khi `cat`.

**Đáp án:** File có thể chứa ANSI/OSC control sequences. Dùng safe viewer/plain output/sanitizer và bảo vệ log; không coi terminal rendering là raw record.

### Bài 36 — SIGPIPE

**Câu hỏi:** Một producer bị đóng output reader có thể nhận tín hiệu gì?

**Đáp án:** SIGPIPE hoặc error EPIPE tùy signal disposition/OS. Đây không phải Ctrl+C, và không chứng minh producer thiếu TTY.

### Bài 37 — Signal từ CI runner

**Câu hỏi:** Khi job CI bị cancel, có bảo đảm giống user nhấn Ctrl+C vào PTY không?

**Đáp án:** Không. Runner có thể gửi TERM/KILL hoặc cơ chế supervisor/container policy riêng. App phải hỗ trợ cancellation/cleanup theo runtime và có recovery cho forced termination.

### Bài 38 — Stderr gộp PTY làm hỏng JSON

**Tình huống:** `ssh -tt host 'tool --json' | jq .` lỗi parse, bản `ssh -T` lại đúng.

**Đáp án:** Có thể output PTY chứa stderr, prompt, ANSI escapes hoặc CRLF. Với dữ liệu máy đọc, chọn non-PTY và dùng plain-output flags của tool.

### Bài 39 — Buffered stdout

**Tình huống:** Log remote chỉ xuất hiện khi app thoát trong non-PTY mode.

**Đáp án:** Có thể do buffering của runtime/application khi stdout là pipe. Dùng flush/line-buffering options của program; PTY không phải cách sửa mặc định.

### Bài 40 — Phân biệt bốn sự kiện

**Yêu cầu:** Phân biệt phím Ctrl+C, byte 0x03, SIGINT và SSH disconnect.

**Đáp án:** Ctrl+C là thao tác input; byte 0x03 là dữ liệu có thể được terminal driver diễn giải; SIGINT là OS signal; disconnect là transport/session event có thể dẫn tới các signals/EOF khác tùy môi trường. Chúng liên quan nhưng không đồng nhất.

## 60. Checklist thiết kế terminal và remote command an toàn

- [ ] Tôi phân biệt terminal emulator, TTY, PTY, shell và process.
- [ ] Tôi biết virtual console khác pseudo-terminal.
- [ ] Tôi hiểu PTY master/slave và terminal driver.
- [ ] Tôi biết stdin/stdout/stderr có thể trỏ đến những đối tượng khác nhau.
- [ ] Tôi không suy stdin là TTY chỉ vì màn hình đang hiển thị output.
- [ ] Tôi biết `test -t 0`, `test -t 1` và `test -t 2` kiểm tra riêng từng descriptor.
- [ ] Tôi hiểu `/dev/tty` liên quan controlling terminal, không nhất thiết là stdin.
- [ ] Tôi biết `isatty`/`isTTY` là dữ kiện để chọn chế độ chạy, không phải đặc quyền.
- [ ] Tôi phân biệt canonical/cooked mode với raw/noncanonical mode.
- [ ] Tôi hiểu `ECHO`, `ICANON`, `ISIG` và tác động tới input.
- [ ] Tôi không coi byte 0x03 trong pipe là một tín hiệu SIGINT.
- [ ] Tôi biết Ctrl+C thường tạo SIGINT tới foreground process group khi terminal mode phù hợp.
- [ ] Tôi phân biệt foreground process group và cây parent/child processes.
- [ ] Tôi biết Ctrl+Z thường liên quan SIGTSTP, Ctrl+\\ liên quan SIGQUIT.
- [ ] Tôi biết Ctrl+D là EOF indication chứ không phải SIGTERM.
- [ ] Tôi không mặc định job control `fg`/`bg` có trong noninteractive CI shell.
- [ ] Tôi hiểu `SIGWINCH` và terminal/window resize.
- [ ] Tôi không tự sửa `stty raw`/`stty -echo` nếu chưa có cách khôi phục.
- [ ] Tôi biết `TERM` và `COLUMNS` không tạo PTY hay tự đổi kernel terminal size.
- [ ] Tôi hiểu buffering có thể khác giữa TTY, pipe và file.
- [ ] Tôi tránh PTY cho byte-exact data/binary transfer.
- [ ] Tôi nhận biết CRLF, carriage return, echo và ANSI escapes trong PTY transcript.
- [ ] Tôi biết SSH remote command thường không tự cấp PTY.
- [ ] Tôi phân biệt `ssh -t`, `ssh -tt`, `ssh -T` và `ssh -n`.
- [ ] Tôi hiểu `-tt` không vượt server policy hay tạo người dùng tương tác trong CI.
- [ ] Tôi không ép PTY cho JSON/CSV hoặc logs cần tách stdout và stderr.
- [ ] Tôi biết remote stderr có thể bị gộp vào PTY stdout.
- [ ] Tôi dùng `ssh -n` để tránh tiêu thụ stdin vòng lặp khi remote command không cần input.
- [ ] Tôi chọn `BatchMode=yes` khi SSH automation phải fail thay vì hỏi credentials.
- [ ] Tôi phân biệt SSH client prompt với remote program prompt.
- [ ] Tôi không truyền password qua command-line arguments để vượt yêu cầu TTY.
- [ ] Tôi hiểu remote `sudo` có thể cần TTY mà vẫn không cấp quyền mới.
- [ ] Tôi không mặc định Ctrl+C ở local không-PTY thành SIGINT remote.
- [ ] Tôi phân biệt SIGHUP, SIGINT, SIGTERM và SIGPIPE/EPIPE.
- [ ] Tôi không dùng disconnect SSH như stop command có xác nhận.
- [ ] Tôi phân biệt `nohup`, `tmux`/`screen` và service manager.
- [ ] Tôi dùng lifecycle controls và timeouts cho long-running jobs.
- [ ] Tôi hiểu `docker exec -i` giữ stdin, `-t` cấp PTY; không cần `-it` cho batch.
- [ ] Tôi không dùng `kubectl exec -it` khi CI chỉ cần command/stream.
- [ ] Tôi không dùng TTY để chữa RBAC, thiếu binary hoặc sai PATH.
- [ ] Tôi phân biệt Windows ConPTY/console events với POSIX termios/signals.
- [ ] Tôi không coi PowerShell remoting luôn là Unix-style PTY.
- [ ] Tôi xác định remote OS, shell và launcher trước khi chọn quoting/commands.
- [ ] Tôi không coi terminal rendering là log raw bytes đáng tin.
- [ ] Tôi xử lý escape sequences từ remote output không tin cậy.
- [ ] Tôi bảo vệ terminal/session recordings và không đưa secrets vào transcripts.
- [ ] Tôi dùng plain/no-progress output cho automation khi tool hỗ trợ.
- [ ] Tôi quan sát actual exit status và phân biệt tín hiệu với stream closure.
- [ ] Tôi có cleanup, timeout và recovery khi chương trình bị hủy cưỡng bức.
- [ ] Tôi chỉ gọi remote commands/container exec trong phạm vi được cấp phép.

## 61. Ghi nhớ

**TTY/PTy là một lớp I/O có hành vi, không chỉ là cửa sổ terminal.** Trên Unix-like, PTY master/slave và terminal driver xử lý canonical input, echo, resize và một số ký tự đặc biệt thành signals cho foreground process group. Ctrl+C trong phiên SSH có PTY thường liên quan SIGINT remote; cùng byte 0x03 gửi qua stdin pipe không PTY vẫn chỉ là dữ liệu trừ khi ứng dụng tự diễn giải. Ctrl+D là EOF indication, Ctrl+Z thường liên quan SIGTSTP và SIGWINCH xuất hiện khi terminal resize. Các hành vi phụ thuộc terminal mode và runtime.

**Chọn PTY theo nhu cầu thật của remote command.** SSH `-t` yêu cầu PTY, `-tt` buộc yêu cầu nhưng không vượt server policy, `-T` không cấp PTY, còn `-n` không đọc local stdin. TUI/pager/password prompt có thể cần terminal; JSON, CSV, binary và batch output thường phù hợp với non-PTY hơn. PTY có thể echo input, đổi newline, đưa ANSI escapes vào log và trộn remote stderr với stdout. `TERM` chỉ mô tả capabilities, không cấp terminal device.

**Tín hiệu và vòng đời process không đồng nhất.** Ctrl+C, SIGINT, SIGHUP, SIGTERM, SIGPIPE, việc đóng SSH channel và việc remote process thật sự dừng có những điều kiện khác nhau. `nohup`, `tmux` và service manager giải quyết các lớp vấn đề riêng, không thay thế hoàn toàn cho nhau. Trong CI/container thiếu TTY, dùng input rõ ràng, noninteractive flags và cancellation/timeout/cleanup APIs thay vì gửi phím điều khiển vào một stream không chắc là terminal.

**Windows có mô hình terminal khác POSIX.** ConPTY/Windows Console hỗ trợ trải nghiệm terminal nhưng console control events và PowerShell remoting không đồng nghĩa POSIX job control/termios. Khi chuyển giữa Bash, PowerShell, WSL, Docker, Kubernetes và SSH, xác định OS, shell, launcher và các stream connections trước khi suy ra hành vi từ thông báo `not a tty`.

**Quy trình chẩn đoán tốt** bắt đầu bằng việc xác định: chương trình đang đọc stdin từ đâu; có controlling TTY không; process group nào ở foreground; stdout/stderr qua pipe hay PTY; và điều gì phải xảy ra khi kết nối bị đóng. Thu thập bằng chứng chỉ đọc, chọn output mode phù hợp, tránh lộ secrets trong terminal transcripts và quản lý remote jobs qua cơ chế có xác nhận. Khi trả lời được những câu hỏi ấy, terminal từ xa trở nên dễ dự đoán, dễ tự động hóa và an toàn hơn.









