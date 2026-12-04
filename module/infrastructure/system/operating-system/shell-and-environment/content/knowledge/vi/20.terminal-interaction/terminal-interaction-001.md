# TTY, PTY và terminal điều khiển

## 1. Vì sao cùng một lệnh lại khác khi chạy ở terminal và trong CI?

Mở Bash trong một cửa sổ terminal và chạy:

~~~bash
tty
test -t 0 && printf 'stdin la terminal\n' || printf 'stdin khong la terminal\n'
~~~

Bạn có thể thấy kết quả dạng:

~~~text
/dev/pts/3
stdin la terminal
~~~

Nhưng nếu chạy một lệnh qua pipeline hoặc trong CI không có terminal:

~~~bash
printf 'hello\n' | tty
~~~

<code>tty</code> có thể báo:

~~~text
not a tty
~~~

Tại sao? **Tiến trình không bắt buộc phải có một thiết bị terminal gắn với mỗi luồng dữ liệu.** Trong terminal tương tác, shell thường sử dụng một **pseudo-terminal (PTY)**. Trong pipeline, stdin của một chặng lại là **pipe**, không phải terminal. Trong CI, có thể hoàn toàn không có terminal điều khiển.

Sự khác biệt ảnh hưởng tới:

- Nhận và chỉnh sửa dòng nhập, dấu nhắc mật khẩu, <code>read</code> và input tương tác.
- Màu sắc, progress bar, bảng có độ rộng tự động, pager như <code>less</code>.
- Hành vi Ctrl+C, Ctrl+Z, job control và nhóm tiến trình foreground.
- Chế độ canonical/raw, echo, tín hiệu và kích thước cửa sổ.
- <code>ssh -t</code>, <code>docker exec -it</code> và một số chương trình tương tác từ xa.
- Việc script bị treo vì đang chờ input không tồn tại, hoặc dùng sai stdin đã dành cho dữ liệu pipeline.

Bài thuộc chương **Tương tác terminal** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, tiến trình và PATH; viết script Bash và PowerShell có thể tự động hóa an toàn, dễ kiểm tra. Bài này giải thích ranh giới giữa **chương trình**, **shell**, **terminal**, **PTY** và **hệ điều hành**, để hiểu đúng điều gì xảy ra khi chuyển từ terminal sang CI, SSH hoặc container.

**Mục tiêu học tập:**

1. Phân biệt terminal vật lý, terminal emulator, TTY và PTY.
2. Mô tả hai đầu **PTY master–slave** và vai trò kernel line discipline.
3. Giải thích **controlling terminal**, session, process group và foreground job.
4. Phân biệt <code>stdin</code>, <code>stdout</code>, <code>stderr</code> với thiết bị terminal.
5. Dùng <code>tty</code>, <code>test -t</code>, <code>stty</code>, <code>ps</code> và <code>/dev/tty</code> để chẩn đoán.
6. Hiểu chế độ canonical, noncanonical/raw, echo, Ctrl+C, Ctrl+Z và Ctrl+D.
7. Lựa chọn PTY phù hợp cho SSH, container, công cụ tương tác và automation.
8. Nhận biết khác biệt giữa Unix TTY/PTY và Windows Console/ConPTY/PowerShell.

## 2. Từ Teletype tới terminal emulator hiện đại

**TTY** ban đầu là viết tắt của *teletypewriter*: thiết bị đầu cuối vật lý nhận và gửi ký tự tới một máy tính. Về sau, Unix giữ trừu tượng thiết bị terminal dù phần cứng thay đổi. Ngày nay, khi nói "TTY", ta thường nói đến **giao diện terminal của hệ điều hành**, không nhất thiết là máy đánh chữ vật lý.

Các thuật ngữ dễ nhầm:

| Thành phần | Bản chất | Ví dụ |
| --- | --- | --- |
| Terminal vật lý lịch sử | Thiết bị nhập/xuất thực | Máy teletype, terminal serial |
| Terminal emulator | Chương trình hiển thị màn hình terminal và gửi phím | GNOME Terminal, xterm, iTerm2, Windows Terminal |
| TTY | Giao diện/thiết bị terminal theo hệ điều hành Unix | <code>/dev/tty1</code>, <code>/dev/pts/3</code> |
| PTY | Cặp thiết bị terminal giả lập master–slave | Slave <code>/dev/pts/N</code> |
| Shell | Chương trình phân tích lệnh, quản lý job và chạy công cụ | Bash, zsh, fish, <code>pwsh</code> |
| Controlling terminal | Terminal được liên kết với một **session** theo quy tắc job control | PTY slave của phiên shell |
| stdin/stdout/stderr | Các file descriptor/luồng tiêu chuẩn của process | FD 0, 1, 2 |
| Session/process group | Nhóm quản lý tiến trình, job control và tín hiệu terminal | SID, PGID, foreground PGID |

**Terminal không phải shell.** Terminal emulator quản lý giao diện hiển thị và truyền input/output tới phần cuối terminal; shell phân tích lệnh, tìm executable, xử lý quoting, redirection, pipeline và job control. Bạn có thể chạy Bash không có terminal, và có thể chạy ứng dụng tương tác không phải shell trên một PTY.

### 2.1. Không đồng nhất cửa sổ terminal với một process

Một ứng dụng terminal emulator có thể mở nhiều tab, mỗi tab có một shell/process riêng và một PTY riêng. Một terminal multiplexer như <code>tmux</code> có thể tạo thêm các lớp PTY giữa terminal bên ngoài và ứng dụng bên trong. Cây process và sơ đồ truyền byte không nhất thiết giống nhau.

Ví dụ người dùng nhấn Ctrl+C trong một tab không có nghĩa hệ điều hành gửi SIGINT tới **mọi process của ứng dụng terminal**, mà thông thường tới **foreground process group của terminal đang tương tác**.

## 3. PTY là gì? Hai đầu master và slave

**Pseudo-terminal (PTY)** mô phỏng chức năng terminal qua một cặp đầu giao tiếp:

- **Master:** đầu mà terminal emulator, SSH server hoặc chương trình điều khiển tương tác sử dụng để trao đổi byte.
- **Slave:** đầu xuất hiện với process tương tác như một terminal. Ở Linux, thường có đường dẫn dạng <code>/dev/pts/N</code> khi <code>devpts</code> được mount.

Sơ đồ khái niệm:

~~~mermaid
flowchart LR
    K["Người dùng / bàn phím"] --> E["Terminal emulator"]
    E <-->|"Đọc / ghi byte"| M["PTY master"]
    M <-->|"Kernel PTY + line discipline"| S["PTY slave"]
    S <-->|"stdin / stdout / stderr"| SH["Shell và foreground job"]
    E --> V["Cửa sổ hiển thị"]
~~~

Diễn giải:

1. Emulator nhận thao tác bàn phím, có thể mã hóa phím thành byte hoặc chuỗi điều khiển.
2. Emulator ghi byte vào **master**.
3. Kernel chuyển/diễn giải dữ liệu qua cơ chế terminal, gồm line discipline và các thiết lập termios.
4. Process đọc **slave** như thiết bị terminal; output từ process ghi vào slave rồi được emulator đọc từ master để hiển thị.
5. Khi app xuất chuỗi điều khiển (như thay màu/di chuyển con trỏ), **emulator** có thể diễn giải chúng để vẽ giao diện.

**Đừng nhầm hướng:** master và slave không phải hai chương trình độc lập, mà là hai đầu của thiết bị PTY do kernel cung cấp. Shell là process sử dụng slave; emulator là process sử dụng master.

### 3.1. PTY có phải một pipe hay socket thông thường?

Không. Một pipe cũng truyền byte nhưng **không có toàn bộ ngữ nghĩa terminal** như canonical input, echo, kích thước cửa sổ, foreground process group và nhiều thao tác <code>ioctl</code> chuyên biệt.

| Tính chất | Pipe | PTY slave |
| --- | --- | --- |
| Dòng byte | Có | Có |
| <code>isatty</code> thường trả true | Không | Có |
| Chế độ canonical/echo qua termios | Không | Có |
| Terminal window size | Không | Có |
| Tín hiệu Ctrl+C sinh từ line discipline | Không | Có trong điều kiện thích hợp |
| Nhóm tiến trình foreground | Không | Có thể liên kết qua controlling terminal |
| Phù hợp công cụ tương tác | Hạn chế, tùy app | Thường phù hợp hơn |

Chính vì vậy chương trình có thể dùng <code>isatty</code> để chọn chế độ hoạt động: vẽ progress bar khi có PTY nhưng in text phẳng khi stdout là pipe.

### 3.2. Các đường dẫn PTY ở Linux chỉ mang tính minh họa

Trên Linux:

- <code>/dev/ptmx</code> thường là giao diện cấp phát PTY master.
- <code>/dev/pts/N</code> thường là slave đã được cấp phát qua hệ thống <code>devpts</code>.
- <code>/dev/tty</code> là cách tham chiếu đến **controlling terminal của process hiện tại**, nếu có; không đồng nhất cố định với một <code>/dev/pts/N</code> cho mọi process.
- <code>/dev/tty0</code> hoặc <code>/dev/tty1</code> có thể nói tới virtual console của Linux, **không phải cùng khái niệm** với PTY của terminal emulator.

Tên device node và cách cấp phát khác nhau theo Linux, macOS, BSD, container và môi trường bảo mật. Không hardcode <code>/dev/pts/3</code> để nhập mật khẩu hoặc gửi tín hiệu: con số đó có thể được dùng lại cho phiên khác.

## 4. Terminal emulator, kernel và chương trình chia việc ra sao?

Khi thấy một ký tự xuất hiện trên màn hình, đó có thể là kết quả của nhiều lớp:

- Emulator biết hiển thị phông chữ, màu sắc, kích thước cửa sổ và giải mã escape sequences.
- Kernel TTY subsystem quản lý một số chế độ nhập và các tín hiệu terminal trên Unix.
- Shell xử lý cú pháp lệnh, lịch sử, tự hoàn thành và job control theo chức năng của shell.
- Ứng dụng như <code>vim</code>, <code>less</code> hoặc một TUI khác có thể thay đổi terminal mode để xử lý từng phím.

**Không phải mọi ký tự hiển thị là chương trình đã tự in ra.** Trong chế độ echo, kernel terminal driver có thể phản hồi ký tự nhập để người dùng thấy chúng; ở ứng dụng full-screen, ứng dụng có thể tự điều khiển màn hình và thường tắt chế độ echo thông thường.

### 4.1. TERM là mô tả khả năng terminal, không phải thiết bị PTY

Trong Bash:

~~~bash
printf 'TERM=%s\n' "${TERM-}"
~~~

Biến môi trường <code>TERM</code> thường giúp ứng dụng xác định loại terminal/khả năng trình bày thông qua terminfo/termcap. Nó **không phải chứng cứ** có PTY hoặc controlling terminal.

Một process có thể có <code>TERM=xterm-256color</code> nhưng stdin/stdout lại bị redirect sang file/pipe. Ngược lại, một PTY có thể tồn tại nhưng <code>TERM</code> bị cấu hình sai và khiến chương trình hiển thị sai màu hay bàn phím.

### 4.2. Màu sắc và tiến trình xử lý tự động

Không tự suy rằng dùng PTY thì mọi output đều là text thuần. Khi stdout là TTY, một số chương trình bật màu, animation hoặc dùng ký tự carriage return để vẽ lại dòng. Nếu ghi trực tiếp vào log máy cần parse, dữ liệu có thể chứa **ANSI escape sequences** và trở nên khó xử lý.

Thiết kế CLI nên có đầu ra máy đọc ổn định, ví dụ chế độ <code>--no-color</code>, <code>--json</code> hoặc tùy chọn tương đương nếu ứng dụng hỗ trợ. Không có một flag chung cho mọi ứng dụng.

## 5. TTY thật, PTY và controlling terminal: phân biệt ba câu hỏi

Khi điều tra một process, hãy hỏi riêng:

1. **FD 0/1/2 đang nối đến đâu?** Pipe, file, socket hay thiết bị terminal?
2. **Process có controlling terminal không?** Session của nó có terminal điều khiển liên kết hay không?
3. **Process có đang nằm trong foreground process group của terminal đó không?** Điều này quyết định nhiều thao tác job control và tín hiệu bàn phím.

Ba câu hỏi này không đồng nhất. Một process có thể **vẫn có controlling terminal** nhưng đã redirect stdin sang file. Một process có thể được cấp một file descriptor trỏ tới PTY slave nhưng không có controlling terminal theo cách bạn nghĩ nếu chưa được gắn vào session tương ứng.

### 5.1. stdin là một file descriptor, không phải “bàn phím” theo định nghĩa

Theo quy ước:

| FD | Tên | Công dụng thông dụng |
| ---: | --- | --- |
| 0 | stdin | Nhận dữ liệu đầu vào |
| 1 | stdout | Ghi dữ liệu kết quả |
| 2 | stderr | Ghi cảnh báo/chẩn đoán |

Một terminal phiên tương tác thường nối cả ba FD tới PTY slave. Nhưng shell có thể thay đổi riêng từng FD:

~~~bash
my_command < './input.txt' > './output.txt' 2> './error.log'
~~~

Ví dụ chỉ minh họa đường truyền dữ liệu; các đường dẫn phải tồn tại/phải được phép ghi. Sau redirect, <code>my_command</code> **không thể mặc định dựa vào stdin để đọc phím từ terminal**, dù nó có thể vẫn thuộc một session có controlling terminal.

### 5.2. Đường dẫn /dev/tty không phải stdin

Trên Unix, <code>/dev/tty</code> tham chiếu đến **controlling terminal của process hiện tại** nếu có. Do đó một script có stdin là pipe **vẫn có thể** chủ động mở <code>/dev/tty</code> để hỏi một câu tương tác.

Tuy nhiên:

- Nếu process không có controlling terminal, mở <code>/dev/tty</code> có thể thất bại.
- Không thể coi <code>/dev/tty</code> là file luôn mở được trong cron/CI/container không PTY.
- Nếu dữ liệu từ stdin là một luồng JSON hay log, cố đọc lời xác nhận từ stdin có thể **làm mất byte dữ liệu** của pipeline.
- Việc đọc/ghi controlling terminal vẫn chịu các quy tắc foreground/background job control và quyền.

Trong automation, nên hỗ trợ **non-interactive mode** và cho phép truyền tham số/cấu hình rõ ràng thay vì bí mật đòi nhập liệu từ terminal.

## 6. Thử nghiệm an toàn: một process có terminal hay không?

Trong Bash:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin la TTY\n'
else
    printf 'stdin khong la TTY\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout la TTY\n'
else
    printf 'stdout khong la TTY\n'
fi

if [[ -t 2 ]]; then
    printf 'stderr la TTY\n'
else
    printf 'stderr khong la TTY\n'
fi
~~~

Bash <code>[[ -t FD ]]</code> kiểm tra file descriptor có mở và trỏ tới terminal không. Trong shell POSIX <code>sh</code>, có thể dùng builtin <code>test -t FD</code> hoặc <code>[ -t FD ]</code> khi hệ hỗ trợ phù hợp.

### 6.1. So sánh trường hợp có redirect

~~~bash
test -t 0 && printf 'stdin: TTY\n' || printf 'stdin: not TTY\n'
test -t 1 && printf 'stdout: TTY\n' || printf 'stdout: not TTY\n'
~~~

Lệnh sau chuyển stdin thành pipe:

~~~bash
printf 'hello\n' | bash -c '
    if test -t 0; then
        printf "stdin is TTY\n"
    else
        printf "stdin is pipe or another non-TTY\n"
    fi
'
~~~

Trong cửa sổ terminal tương tác, lệnh được pipe có thể vẫn **ghi stdout ra terminal**, trong khi FD 0 là pipe. Đây là minh chứng rằng **không có một cờ “process có terminal” duy nhất mô tả mọi FD**.

### 6.2. tty đọc trạng thái terminal trên stdin

~~~bash
tty
~~~

<code>tty</code> thông thường in tên thiết bị terminal nối với **stdin**, hoặc thông báo <code>not a tty</code> khi stdin không phải TTY. Trong một số trường hợp bạn vẫn có controlling terminal nhưng stdin đã bị pipe, nên <code>tty</code> không chứng minh toàn bộ session không có terminal.

Ví dụ:

~~~bash
printf 'data\n' | tty
~~~

có thể in <code>not a tty</code>, dù shell tương tác ban đầu vẫn đang ngồi trong một cửa sổ terminal.

### 6.3. Cùng một thiết bị vẫn có thể có nhiều cách dùng

Để minh họa FD và controlling terminal là hai lớp khác nhau:

~~~bash
bash -c '
    if test -t 0; then
        printf "stdin is TTY\n"
    else
        printf "stdin is not TTY\n"
    fi

    if test -r /dev/tty; then
        printf "Controlling terminal appears accessible\n"
    else
        printf "No readable /dev/tty (or permission denied)\n"
    fi
' < './input.txt'
~~~

Chỉ chạy khi <code>input.txt</code> đã tồn tại. <code>test -r /dev/tty</code> là một dấu hiệu quyền/file tồn tại, **không bảo đảm mở và đọc thật thành công**; để xác nhận chắc chắn cần mở thiết bị ở môi trường thử nghiệm có kiểm soát. Trong script không tương tác, lỗi mở <code>/dev/tty</code> phải được xử lý thay vì gây treo hoặc khiến tool lặng lẽ đọc input sai chỗ.

## 7. Session, controlling terminal và process group

Trên hệ Unix có job control, **session** là một nhóm process liên quan. Một session có thể có **controlling terminal**, và terminal đó có thể chỉ định một **foreground process group** tại một thời điểm. Không phải mọi session đều có terminal: daemon, cron job và script CI thường chạy không có controlling terminal.

~~~mermaid
flowchart TD
    T["Controlling terminal: PTY slave"] --> S["Session SID=S"]
    S --> F["Foreground process group PGID=F"]
    S --> B["Background process group PGID=B"]
    F --> P1["Process A: foreground command"]
    F --> P2["Process B: pipeline stage"]
    B --> P3["Background process"]
    T -.->|"Tín hiệu bàn phím"| F
~~~

Sơ đồ thể hiện **mối quan hệ quản lý terminal**, không phải cây cha–con. Một process trong pipeline có thể là child của shell, nhưng quan hệ dữ liệu pipe khác với quan hệ PID–PPID và khác với PGID.

### 7.1. Session leader và điều kiện thiết lập controlling terminal

Trên những Unix phù hợp, một process có thể tạo session mới qua cơ chế như <code>setsid(2)</code>; session leader có thể nhận controlling terminal theo điều kiện và API của OS. Ứng dụng terminal/SSH/launcher thường chuẩn bị những thứ này thay cho shell.

Các nguyên tắc:

- **Session mới không mặc nhiên có controlling terminal.**
- **Có một FD đang trỏ tới PTY slave** không tự chứng minh terminal đó là controlling terminal của session.
- Process group dùng để quản lý nhóm tiến trình; không đồng nhất với quan hệ parent–child.
- Khi terminal mất kết nối, SIGHUP hoặc những tác động khác có thể xảy ra theo quy tắc OS/shell; không có luật chung rằng mọi descendant đều phải chết ngay.

### 7.2. SID, PGID, PPID và TPGID khác nhau

| Tên | Nghĩa | Dùng để hiểu |
| --- | --- | --- |
| PID | Process ID | Một process cụ thể |
| PPID | Parent PID hiện tại | Cây tiến trình |
| SID | Session ID | Nhóm các process group |
| PGID | Process group ID | Job control, tín hiệu tới group |
| TPGID | Foreground process group ID của controlling TTY (khi có) | Ai đang giữ quyền foreground |
| Job ID <code>%1</code> | ID cục bộ của shell | Quản lý job trong chính shell đó |

Hai process có thể có cùng PGID mà không phải cha–con. Một parent có thể tạo child rồi đặt child vào process group khác. **Không dùng PPID thay PGID để xác định phạm vi signal**.

### 7.3. Tách session không phải giải pháp vận hành đầy đủ

Công cụ <code>setsid</code> trên hệ hỗ trợ có thể khởi chạy process trong session mới. Tuy nhiên, nó không tự cung cấp restart, log, giám sát sức khỏe, timeout hoặc quản lý shutdown.

Nếu cần dịch vụ lâu dài, sử dụng systemd, launchd hoặc supervisor/scheduler được thiết kế phù hợp, thay vì chỉ ghép <code>setsid</code>, <code>nohup</code> và <code>&amp;</code> rồi hy vọng process luôn tồn tại.

## 8. Quan sát PID, PPID, SID, PGID, TPGID và TTY

Trên Linux với <code>ps</code> của procps-ng, dùng Bash:

~~~bash
printf 'Shell BASHPID=%s\n' "$BASHPID"
ps -o pid,ppid,sid,pgid,tpgid,tty,stat,comm -p "$BASHPID"
~~~

Một dòng kết quả **giả định**:

~~~text
  PID  PPID   SID  PGID TPGID TT       STAT COMMAND
 2310  2300  2310  2310  2310 pts/2    Ss+ bash
~~~

| Trường | Ví dụ | Cách đọc |
| --- | --- | --- |
| PID | 2310 | Process đang quan sát |
| PPID | 2300 | Parent hiện tại |
| SID | 2310 | Session |
| PGID | 2310 | Process group |
| TPGID | 2310 | Foreground group của terminal |
| TTY | pts/2 | Thiết bị terminal gắn với process theo báo cáo |
| STAT | Ss+ | Trạng thái ngủ, session leader, foreground theo quy ước procps |
| COMMAND | bash | Tên process, không nhất thiết là toàn argv |

**Đây không phải mẫu kết quả bất biến.** Trên macOS/BSD, <code>ps</code> có tùy chọn và tên cột khác. Trong container có PID namespace, TTY hoặc SID có thể khác khi quan sát từ host.

### 8.1. BASHPID không luôn giống $$ trong subshell

~~~bash
printf 'Outside: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Inside: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
~~~

Trong Bash, <code>$$</code> có thể tiếp tục biểu diễn PID shell gốc ở subshell, trong khi <code>BASHPID</code> phản ánh PID Bash thực thi ngữ cảnh hiện tại. Không dùng <code>$$</code> làm phép đo PID duy nhất trong mọi ngữ cảnh pipeline/subshell.

### 8.2. Child kế thừa terminal nhưng group có thể khác

~~~bash
sleep 4 &
child_pid=$!

ps -o pid,ppid,sid,pgid,tty,stat,comm -p "$child_pid"
wait "$child_pid"
~~~

Backgrounding không mặc nhiên tách process khỏi session hoặc controlling terminal. Bash có thể thiết lập PGID khác khi job control hoạt động. Chụp bằng <code>ps</code> là một phép quan sát có thời điểm; nếu child kết thúc trước, không nhất thiết nhìn thấy dòng của nó.

## 9. Foreground group và job control

Một terminal có thể gắn với một session gồm nhiều process group, nhưng một nhóm được xác định là **foreground** tại thời điểm đó. Shell tương tác dùng điều này để giao terminal cho job đang chạy và lấy lại khi job hoàn tất hoặc bị stop.

~~~mermaid
flowchart TD
    A["Bash tương tác"] --> B["Tạo job / các process"]
    B --> C["Giao foreground TTY cho process group của job"]
    C --> D["Job xử lý input; có thể nhận Ctrl+C/Z"]
    D --> E{"Job hoàn thành hay bị stop?"}
    E -->|Hoàn thành| F["Shell wait, thu status"]
    E -->|Stopped| G["Shell lưu trạng thái job"]
    F --> H["Shell lấy lại foreground TTY"]
    G --> H
~~~

Trong shell script **không tương tác**, job control thường tắt mặc định. Vì vậy không nên dựa vào <code>fg</code>/<code>bg</code> và job ID trong CI giống hệt terminal tương tác.

### 9.1. jobs, fg, bg và job ID

Trong Bash tương tác:

~~~bash
sleep 20 &
jobs -l
~~~

Shell có thể hiển thị job ID như <code>[1]</code> và PID. Job ID <code>%1</code> chỉ có ý nghĩa trong **shell đã tạo job đó**, không phải PID OS toàn cục. Lệnh <code>fg %1</code> đưa một job thuộc shell hiện tại trở lại foreground; <code>bg %1</code> tiếp tục job đang stop ở background nếu job tồn tại và được phép.

Không hardcode <code>%1</code> trong automation. Job khác trong cùng shell có thể chiếm ID đó.

### 9.2. Background process đọc và ghi controlling terminal

Theo job control POSIX, khi background process group **đọc controlling terminal**, terminal driver có thể phát <code>SIGTTIN</code> tới group đó, mặc định thường **stop job**.

Khi background job **ghi terminal**, nhiều hệ cho phép ghi bình thường. Nếu thiết lập terminal <code>TOSTOP</code> bật, việc ghi từ background group có thể phát <code>SIGTTOU</code>, gây stop.

Vì vậy câu “background job không có terminal” là sai. Nó có thể vẫn liên kết session/controlling terminal nhưng có **quyền và hành vi khác foreground job**.

### 9.3. Không tự kill process group để thử job control

Các hệ Unix có thể cho gửi tín hiệu tới một process group, nhưng nhắm nhầm PGID có thể ảnh hưởng nhiều process. Bài thực hành ở đây chỉ quan sát và đợi child do bạn tạo; **không yêu cầu gửi tín hiệu tới group**.

Khi cần quản lý nhóm process thật, phải thiết kế ownership và PGID ngay từ bước tạo job, đồng thời xác minh phạm vi và quy tắc OS.

## 10. Ctrl+C, Ctrl+Z, Ctrl+\ và Ctrl+D không giống nhau

Trên Unix, các phím điều khiển thường được terminal driver diễn giải theo **termios**, không đơn giản là mọi ứng dụng tự đọc ký tự <code>C</code>, <code>Z</code> hoặc <code>D</code>.

| Phím thông thường | Ký tự điều khiển trong termios | Ý nghĩa ở cấu hình phổ biến |
| --- | --- | --- |
| Ctrl+C | VINTR | Gửi **SIGINT** tới foreground process group |
| Ctrl+Z | VSUSP | Gửi **SIGTSTP** tới foreground process group |
| Ctrl+\ | VQUIT | Gửi **SIGQUIT** tới foreground process group |
| Ctrl+D | VEOF | Tác động tới đọc dữ liệu ở canonical mode; **không phải signal** |

Các phím/đặc tính này có thể thay đổi theo cấu hình terminal. Trong raw mode, hoặc khi <code>ISIG</code> tắt, nhiều ký tự điều khiển có thể được chuyển vào ứng dụng để tự xử lý thay vì sinh signal.

### 10.1. Ctrl+C thường tác động tới cả pipeline foreground

~~~bash
grep -F 'ERROR' './app.log' | sort | less
~~~

Nếu chạy ở một terminal với job control, các chặng có thể cùng một foreground group. Nhấn Ctrl+C thường gửi SIGINT cho **cả group**. Nó không có nghĩa terminal luôn chỉ gửi đến <code>less</code>, hay shell đang ở background bắt buộc cũng bị kết thúc.

Mỗi process có thể bắt/ignore signal khác nhau, nên không nhất thiết mọi chặng cùng trả một status. Nếu cần hiểu kết quả, kiểm tra trạng thái job hoặc mã thoát chặng liên quan.

### 10.2. Ctrl+Z dừng công việc, không đồng nghĩa hoàn tất

Khi một foreground job bị SIGTSTP, nó có thể bị **stop**. Process vẫn tồn tại và có thể tiếp tục giữ file, lock hoặc kết nối. Shell tương tác thường theo dõi trạng thái đó để bạn dùng <code>jobs</code> rồi <code>fg</code> hoặc <code>bg</code> đúng job.

Không coi job trạng thái <code>Stopped</code> là thành công, và không dùng Ctrl+Z như cách shutdown sạch một chương trình cần flush dữ liệu.

### 10.3. Ctrl+D là EOF theo ngữ nghĩa line discipline

Trong canonical mode, khi Ctrl+D được nhập ở đầu một dòng rỗng, thao tác đọc có thể nhận **0 byte** để báo EOF. Nếu đã có ký tự đang chờ trong dòng, Ctrl+D thường làm dữ liệu đó được trả về **mà không thêm newline**, thay vì luôn tạo EOF.

Một shell tương tác nhận EOF tại prompt có thể thoát. Đó là **ứng dụng xử lý EOF**, không phải kernel gửi SIGTERM/SIGKILL.

Trong một chương trình raw mode, Ctrl+D có thể chỉ là một byte mà ứng dụng tự quyết định ý nghĩa.

### 10.4. Ctrl+C không phải byte 0x03 ở mọi nơi

Nếu bạn ghi byte 0x03 vào một **pipe** nối tới stdin của chương trình không có TTY, byte đó có thể chỉ là **dữ liệu**. Nó không tự kích hoạt terminal line discipline và SIGINT như khi một người nhấn Ctrl+C tại terminal có <code>ISIG</code> bật.

Muốn hủy process trong automation, hãy dùng API signal/process manager theo quyền và đối tượng đúng thay vì mong dữ liệu stdin tự biến thành tín hiệu.

## 11. termios: canonical, noncanonical và echo

**termios** là giao diện Unix để cấu hình hành vi đầu terminal. Những cờ cốt lõi:

- **ICANON:** terminal line discipline gom và xử lý input theo dòng; hỗ trợ các ký tự chỉnh sửa dòng hoặc EOF theo cấu hình.
- **ECHO:** terminal driver echo ký tự input trở lại phía hiển thị khi phù hợp.
- **ISIG:** các ký tự điều khiển được cấu hình như VINTR/VQUIT/VSUSP có thể sinh signal.
- **I/O transformations:** các cờ khác điều chỉnh CR/LF, luồng output, byte và việc đọc không theo dòng.
- **VMIN/VTIME:** giúp kiểm soát điều kiện trả dữ liệu trong noncanonical mode.

| Chế độ | Hành vi thường gặp | Trường hợp sử dụng |
| --- | --- | --- |
| Canonical + ECHO | Nhận dòng và echo ký tự theo cấu hình | Input terminal thông thường |
| Canonical + noecho | Nhận dòng nhưng không echo ký tự | Một số prompt mật khẩu |
| Noncanonical | Có thể trả input chưa cần newline | TUI, trình đọc phím |
| Raw mode | Hạn chế xử lý đặc biệt/biến đổi input/output | Editor/full-screen app |
| ISIG bật | Ký tự VINTR/VSUSP có thể kích hoạt tín hiệu | Terminal tương tác thông thường |
| ISIG tắt | Ký tự có thể đi tới ứng dụng để tự xử lý | Một số ứng dụng raw |

Không đồng nhất "raw" với việc **chỉ tắt echo**. Một ứng dụng raw có thể thay đổi nhiều cờ termios, nên khôi phục cấu hình đúng là việc quan trọng.

### 11.1. Xem trạng thái terminal bằng stty

Trên hệ Unix có <code>stty</code>:

~~~bash
stty -a
~~~

Nếu stdin không trỏ tới terminal, <code>stty</code> có thể báo lỗi đại loại:

~~~text
stty: 'standard input': Inappropriate ioctl for device
~~~

Điều này chỉ nói rằng **FD mà stty đang dùng không cho thao tác terminal ioctl**; không đủ kết luận toàn bộ session không có controlling terminal.

Khi process có controlling terminal và quyền mở phù hợp:

~~~bash
stty -a < /dev/tty
~~~

Cách này cấp <code>/dev/tty</code> làm stdin riêng cho <code>stty</code>. Nếu session không có controlling terminal, mở file đó vẫn thất bại.

### 11.2. Không thí nghiệm tắt echo rồi bỏ mặc terminal

Lệnh như <code>stty -echo</code> làm các phím nhập không còn hiển thị theo echo của driver. Nếu script chết trước bước khôi phục, người dùng có thể gặp một terminal khó thao tác.

Để học, **ưu tiên lệnh chỉ đọc** <code>stty -a</code>. Khi một chương trình để terminal ở trạng thái bất thường, người dùng có thể thử <code>stty sane</code> hoặc <code>reset</code> trên terminal đang dùng; chúng cố đưa cấu hình về mức sử dụng phổ biến, **không bảo đảm phục hồi từng thiết lập trước đó**.

Ứng dụng thật cần lưu termios gốc và có cơ chế khôi phục khi thoát qua những đường có thể xử lý; một SIGKILL hoặc crash vẫn có thể bỏ qua cleanup.

### 11.3. Cửa sổ terminal, stty size và SIGWINCH

~~~bash
stty size
~~~

Trên hệ hỗ trợ, lệnh có thể in số hàng và cột như <code>24 80</code>. Nếu FD không phải terminal, thao tác có thể thất bại.

Khi kích thước cửa sổ terminal thay đổi, kernel/terminal subsystem có thể cập nhật window size và phát **SIGWINCH** đến nhóm process phù hợp. Ứng dụng full-screen như pager/editor có thể dùng sự kiện đó để vẽ lại giao diện.

Biến <code>COLUMNS</code>, <code>LINES</code> và <code>TERM</code> chỉ là thông tin môi trường ở tầng shell/app, **không thay thế mọi phép hỏi TTY size**.

## 12. Terminal driver và shell cùng tham gia vào việc nhập lệnh

Một lệnh <code>read</code> trong Bash có hai tầng khác nhau:

1. **TTY driver:** cung cấp input theo chế độ canonical/noncanonical/echo và xử lý những ký tự terminal đặc biệt khi được bật.
2. **Bash builtin <code>read</code>:** diễn giải byte/chuỗi nhận được thành biến theo <code>IFS</code>, <code>-r</code>, timeout và tùy chọn của Bash.

~~~bash
IFS= read -r line
printf 'Read: <%s>\n' "$line"
~~~

Đoạn này đọc từ **stdin hiện tại**. Nếu stdin là file/pipe, nó đọc dữ liệu từ đó mà không cần terminal; nếu stdin là TTY ở canonical mode, người dùng thường nhập một dòng rồi Enter.

### 12.1. Readline và ứng dụng TUI không bắt buộc dùng canonical input

Bash tương tác có thể dùng Readline để xử lý chỉnh sửa dòng, lịch sử và phím mũi tên; các ứng dụng như editor/pager thường tự chuyển terminal sang chế độ nhập riêng.

Vì thế không thể nói mọi thao tác chỉnh sửa dòng tại Bash prompt đều do kernel canonical mode làm, hoặc mọi phím Ctrl luôn là signal. Cần xét **termios hiện tại và ứng dụng foreground**.

### 12.2. Tại sao ứng dụng terminal đôi khi “nuốt” phím?

Một TUI đang foreground có thể tự diễn giải các ký tự điều khiển thành lệnh ứng dụng, hoặc được kernel chuyển thành tín hiệu nếu ISIG vẫn bật. Nếu ứng dụng đang full-screen, việc nhấn tổ hợp phím có thể không giống Bash prompt.

Automation không nên điều khiển mọi TUI bằng cách gửi byte vào pipe mà không biết liệu app cần PTY, raw mode, terminal size, hay những phản hồi màn hình riêng.

## 13. stdin/stdout là TTY có ảnh hưởng output không?

Các CLI thường tự kiểm tra <code>isatty</code> hoặc API tương đương để chọn cách hiển thị.

| stdout là terminal | stdout là pipe/file |
| --- | --- |
| Có thể bật màu, animation, progress bar | Có thể tắt màu/progress để dễ parse |
| Có thể dùng bảng canh theo chiều rộng terminal | Có thể xuất text thuần hoặc cấu trúc |
| Có thể mở pager khi tương tác | Có thể không mở pager |
| Ghi kết quả tức thì với kiểu buffering theo terminal | Có thể chuyển sang block buffering |
| Có thể dùng ký tự CR để cập nhật lại một dòng | Nên tránh chuỗi điều khiển làm hỏng log |

Đây là **hành vi ứng dụng thường gặp**, không phải hợp đồng chung cho mọi chương trình. Một số ứng dụng có tùy chọn <code>--color=always</code>, <code>--color=never</code> hoặc flags riêng; nhiều chương trình vẫn in escape codes dù stdout không phải TTY.

### 13.1. Một ví dụ không cần ứng dụng bên ngoài

~~~bash
if [[ -t 1 ]]; then
    printf 'Dang hien thi tren terminal\n'
else
    printf 'Output dang duoc redirect/piped\n'
fi
~~~

Khi chạy trực tiếp ở terminal, điều kiện có thể đúng; khi pipe:

~~~bash
bash -c 'if test -t 1; then echo TTY; else echo NOT_TTY; fi' |
    cat
~~~

stdout của <code>bash -c</code> là pipe, nên thường in <code>NOT_TTY</code> dù <code>cat</code> lại ghi kết quả cuối ra terminal. Kiểm tra TTY **là phép kiểm tra trên FD của process cụ thể**, không phải của toàn pipeline.

### 13.2. Log machine-readable không nên phụ thuộc vào hình thức terminal

Một ứng dụng xuất JSON để tool khác parse nên cung cấp chế độ không màu, không progress và không prompt. Đừng cố chạy mọi thứ với <code>ssh -t</code> chỉ để “giống terminal”, vì PTY có thể làm chương trình đổi buffering, chuyển đổi ký tự đầu ra hoặc thêm escape sequences.

Nếu đầu ra được truyền tới chương trình phân tích tự động, ưu tiên định dạng dữ liệu ổn định và chỉ dùng PTY khi thực sự cần tương tác.

## 14. Pipeline, redirection và controlling TTY

Xét ba trường hợp:

~~~bash
my_tool
my_tool > './output.txt'
printf 'input\n' | my_tool
~~~

- Câu đầu: nếu gọi từ terminal tương tác, FD 0/1/2 của <code>my_tool</code> thường kế thừa PTY slave.
- Câu hai: stdout được redirect sang file; stdin có thể vẫn là terminal.
- Câu ba: stdin của <code>my_tool</code> là pipe; stdout có thể vẫn là terminal.

Đây là những **trường hợp có điều kiện**. Một launcher hoặc script cha có thể đã redirect các FD trước đó, khiến chúng không còn là terminal ngay cả trong một cửa sổ GUI.

### 14.1. Một pipe không tự có line discipline

Nếu ứng dụng chỉ nhận input từ pipe, nó không được kernel tự cấp canonical line editing hay Ctrl+C-to-SIGINT theo cách của TTY. Ứng dụng có thể tự parse byte, nhưng đó là một giao thức khác.

Tương tự, biến <code>TERM</code> không biến một pipe thành PTY; đổi giá trị <code>TERM</code> chỉ thay thông tin môi trường cho ứng dụng biết, không cấp thiết bị terminal mới.

### 14.2. Redirect hoàn toàn nhưng vẫn có controlling terminal

Một tiến trình thuộc session có controlling terminal có thể redirect cả stdin/stdout/stderr sang file. Process vẫn có thể có controlling terminal ở tầng session nếu không tự detach, nhưng <code>test -t 0</code>, <code>test -t 1</code> và <code>test -t 2</code> đều có thể false.

Đây là ví dụ cốt lõi để không nhầm **"FD là terminal"** với **"session có controlling terminal"**.

## 15. SSH: khi nào cấp PTY với -t và khi nào không?

Một phiên SSH có thể được cấp **PTY remote** hoặc chỉ nối stdin/stdout/stderr qua SSH transport. PTY thay đổi cách remote app nhận input, điều khiển terminal và hiển thị output.

~~~bash
ssh user@example-host
~~~

Khi mở shell đăng nhập tương tác và stdin local là terminal, OpenSSH thường yêu cầu PTY remote. Với remote command tường minh:

~~~bash
ssh user@example-host 'uname -a'
~~~

thông thường nó không cần PTY, trừ khi có cấu hình hoặc tùy chọn ép cấp.

### 15.1. -t yêu cầu cấp PTY

~~~bash
ssh -t user@example-host 'bash'
~~~

<code>-t</code> yêu cầu cấp pseudo-terminal, phù hợp với shell tương tác, pager hoặc TUI. Trong CI nơi stdin local không phải terminal, OpenSSH có <code>-tt</code> để **buộc yêu cầu** cấp PTY; thành công vẫn phụ thuộc server/policy.

**Không dùng <code>-tt</code> để sửa mọi lỗi:** PTY có thể thay đổi buffering, line ending, echo hoặc khiến ứng dụng bật màu/escape sequences.

### 15.2. -T không yêu cầu PTY

~~~bash
ssh -T user@example-host 'printf "hello\n"'
~~~

<code>-T</code> tắt cấp PTY. Đây thường là lựa chọn phù hợp với remote command batch và output cần máy phân tích.

| Mục tiêu | Hướng lựa chọn |
| --- | --- |
| Đăng nhập shell tương tác | Có PTY |
| Chạy command batch, lấy stdout | Không PTY nếu không cần |
| TUI đòi terminal | <code>ssh -t</code> khi policy cho phép |
| Truyền binary qua stdout | Tránh PTY |
| CI không prompt | <code>ssh -T</code> khi phù hợp |

### 15.3. Hai máy không dùng chung một session/PID

SSH client local và SSH server/remote shell là process khác nhau, có thể chạy trên các OS khác. Local terminal và remote PTY nối qua SSH, **không có một PGID/PID chung** xuyên hai máy. Hủy remote job bền vững cần cơ chế quản lý process remote, không chỉ dựa vào tín hiệu tới PID local.

## 16. Docker và container: -i khác -t

Docker CLI có hai cờ thường đi cùng nhưng không đồng nghĩa:

- <code>-i</code> giữ stdin attached/mở theo cơ chế của Docker.
- <code>-t</code> cấp pseudo-TTY cho chương trình trong container.

~~~bash
docker exec -it example-container /bin/sh
~~~

Đây là ví dụ shell tương tác; container phải tồn tại/đang chạy, có <code>/bin/sh</code> và caller có quyền Docker. Không chạy trên container thật nếu chưa xác định đúng mục tiêu.

Với batch command, không nhất thiết cần TTY:

~~~bash
docker exec example-container sh -c 'printf "READY\n"'
~~~

Nếu chạy <code>docker exec -it</code> trong CI mà stdin không có terminal, bạn có thể gặp thông báo như:

~~~text
the input device is not a TTY
~~~

Lúc đó kiểm tra nhu cầu: chương trình chỉ xử lý batch thì bỏ yêu cầu cấp PTY; chương trình cần interactive input thì phải tạo đúng môi trường hoặc thiết kế non-interactive mode.

### 16.1. Kubernetes exec cũng có hai chế độ

Với quyền truy cập Kubernetes/pod thích hợp:

~~~bash
kubectl exec -it example-pod -- /bin/sh
~~~

thường dành cho shell tương tác. Lệnh batch:

~~~bash
kubectl exec example-pod -- /bin/sh -c 'printf "READY\n"'
~~~

có thể không cần <code>-it</code>. PTY không tự cấp root, không thay đổi RBAC và không quyết định PID namespace; đó là **giao diện terminal** cho command.
## 17. Terminal multiplexer: khi có nhiều lớp PTY

Các công cụ như <code>tmux</code> hoặc <code>screen</code> có thể tạo thêm một lớp điều khiển terminal giữa cửa sổ terminal bên ngoài và shell bên trong pane:

~~~text
Terminal emulator
  └── PTY bên ngoài
       └── tmux client/server
            └── PTY cho từng pane
                 └── shell hoặc chương trình foreground
~~~

Đây là sơ đồ **luồng terminal**, không bảo đảm thể hiện đúng cây parent–child từng process. Multiplexer có thể quản lý nhiều pane, cấp PTY riêng cho từng pane và giữ phiên làm việc khi người dùng tách client.

### 17.1. Detach không phải kết thúc công việc

Khi detach khỏi tmux, client không còn hiển thị phiên đó nhưng server, PTY và các ứng dụng trong pane có thể tiếp tục chạy. Đây là điểm khác biệt quan trọng với việc một process chỉ phụ thuộc vào cửa sổ terminal bên ngoài.

Không suy rằng mọi job còn chạy sau khi đóng tab terminal đều đã trở thành daemon. Hãy xác định **process nào đang giữ PTY master**, service/session đang quản lý nó và chính sách signal khi kết nối đóng.

### 17.2. TERM và kích thước terminal có thể khác qua từng lớp

Terminal emulator bên ngoài và PTY pane bên trong có thể báo khả năng terminal khác nhau. Multiplexer thường cung cấp giá trị <code>TERM</code> hoặc terminfo dành cho chính nó.

Nếu app bị lỗi phím chức năng/màu sắc, cần kiểm tra cấu hình từng lớp. Đổi <code>TERM</code> tùy ý không tạo thêm năng lực terminal thật; dùng loại terminal được các lớp và ứng dụng hỗ trợ.

## 18. CI, cron, scheduler và chương trình không tương tác

Một script có câu lệnh:

~~~bash
read -r -p 'Continue? [y/N] ' answer
~~~

có thể phù hợp khi người dùng trực tiếp thao tác, nhưng trong CI:

- stdin có thể là <code>/dev/null</code>, pipe hoặc file.
- Đọc dữ liệu có thể trả EOF ngay, **đọc nhầm dữ liệu pipeline**, hoặc đợi một producer không bao giờ gửi gì.
- <code>/dev/tty</code> có thể không mở được vì session không có controlling terminal.
- Công cụ cần password/TUI có thể từ chối chạy và báo “not a tty”.
- In prompt vào stdout có thể làm hỏng output mà chương trình khác định parse.

### 18.1. Thiết kế non-interactive mode rõ ràng

Một CLI để tự động hóa nên:

1. Cho phép cung cấp đầy đủ tham số hoặc cấu hình trước khi chạy.
2. Không bật prompt bất ngờ nếu không có input tương tác.
3. Nếu thiếu thông tin, trả **mã lỗi và thông báo rõ trên stderr**, không treo vô hạn.
4. Có phương thức nhận credentials phù hợp với hệ thống secrets, không in token/mật khẩu vào log.
5. Có chế độ output ổn định (ví dụ JSON/no-color) khi ứng dụng hỗ trợ.
6. Có timeout và trạng thái hủy phù hợp với nghiệp vụ.

Ví dụ minh họa **cho công cụ thật sự yêu cầu nhập từ TTY**:

~~~bash
if [[ ! -t 0 ]]; then
    printf 'stdin is not a TTY: provide explicit options\n' >&2
    exit 2
fi

IFS= read -r -p 'Continue? [y/N] ' answer
if [[ $answer == y || $answer == Y ]]; then
    printf 'Confirmed\n'
else
    printf 'Cancelled\n'
fi
~~~

Không dùng mẫu này cho tool có chức năng chính là **đọc stdin pipe**, vì bạn sẽ vô tình từ chối nguồn dữ liệu hợp lệ. Việc yêu cầu TTY phải đến từ **hợp đồng thao tác**, không chỉ sở thích của người viết script.

### 18.2. Kiểm tra từng FD, không dựa vào TERM

~~~bash
printf 'TERM=<%s>\n' "${TERM-}"

for fd in 0 1 2; do
    if test -t "$fd"; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: non-TTY\n' "$fd"
    fi
done
~~~

Ngay cả khi <code>TERM=xterm</code>, stdin hoặc stdout vẫn có thể là pipe/file. Ngược lại, một PTY có thể có nhưng TERM bị đặt sai. **Đó là hai vấn đề riêng**.

### 18.3. Không cấp PTY để che lỗi về định dạng dữ liệu

Cấp PTY giả lập có thể là giải pháp cho app tương tác, nhưng không phải cách sửa API batch. PTY có thể:

- Làm output chứa escape codes và echo.
- Thay đổi buffering/line ending.
- Khiến chương trình bật prompt hoặc pager ngoài ý định.
- Trong một số công cụ transport, làm khó tách stdout và stderr theo giao thức ban đầu.

Với tác vụ cần parse log/JSON/CSV hoặc chuyển binary, ưu tiên **không PTY** nếu ứng dụng không đòi hỏi terminal.

## 19. Windows Console, ConPTY và PowerShell

Windows có mô hình Console và **ConPTY** (*Windows Pseudo Console*), cung cấp giao diện cho terminal emulator/console applications. Chúng phục vụ nhu cầu tương tác tương tự PTY nhưng **không phải bản sao API POSIX** về controlling terminal, PGID, session hay termios.

| Khái niệm | Unix thông thường | Windows thông thường |
| --- | --- | --- |
| Terminal ảo | PTY master/slave | ConPTY / Windows Console |
| Terminal emulator | xterm, GNOME Terminal, iTerm2... | Windows Terminal hoặc ứng dụng khác |
| Shell | Bash, zsh, <code>pwsh</code> | PowerShell, CMD, <code>pwsh</code> |
| Tín hiệu từ phím | SIGINT/SIGTSTP từ terminal driver theo termios | Console control events và host behavior |
| Kích thước/mode | termios, ioctl, stty | Console APIs/VT mode/ConPTY |
| Quản lý nhóm process | POSIX PGID/SID, job control | Process groups/Job Objects/console semantics riêng |

### 19.1. Kiểm tra redirection ở PowerShell

Trong một host có console API tương ứng:

~~~powershell
[Console]::IsInputRedirected
[Console]::IsOutputRedirected
[Console]::IsErrorRedirected
~~~

Các thuộc tính .NET này giúp biết luồng tiêu chuẩn có bị chuyển hướng theo API console hiện tại không; **không khẳng định chúng hoàn toàn tương đương <code>isatty</code> trong mọi PowerShell host**, nhất là host nhúng hoặc remote.

Thông tin môi trường:

~~~powershell
$PSVersionTable.PSVersion
$Host.Name
~~~

Những giá trị đó không tự chứng minh stdin/stdout là terminal. Windows PowerShell 5.1 thường dùng executable <code>powershell.exe</code>, PowerShell 7+ dùng <code>pwsh</code>; cơ chế nhập/xuất và encoding cũng có khác biệt phiên bản.

### 19.2. Ctrl+C trên Windows không phải POSIX SIGINT nguyên bản

Console trên Windows có **console control events** và API khởi tạo process riêng. Vì vậy:

- Không đồng nhất Ctrl+Z trong Windows PowerShell với Unix SIGTSTP.
- Không coi <code>Stop-Process</code> trên Windows là gửi SIGTERM POSIX cho graceful shutdown.
- Không tự dùng <code>kill -TERM</code> theo đúng ngữ nghĩa Unix trên Windows.
- Với tác vụ dài, dùng supervisor/process manager và cơ chế dừng được host/ứng dụng hỗ trợ.

### 19.3. PowerShell 7 trên Unix vẫn dùng PTY Unix ở tầng OS

Khi <code>pwsh</code> chạy trên Linux hoặc macOS, process của nó có thể sử dụng TTY/PTY Unix nếu được cấp. Tuy vậy, lệnh PowerShell, object pipeline, runspaces và cơ chế xử lý phím không phải Bash job control/Bash <code>trap</code>.

Nếu một PowerShell script cần chạy từ CI, hãy cung cấp giao diện không tương tác rõ ràng thay vì mặc định luôn có một console hoặc PTY.

## 20. Bảo mật và độ tin cậy khi dùng terminal

Terminal có chức năng diễn giải ký tự điều khiển, nên dữ liệu hiển thị **không luôn là text vô hại**.

### 20.1. Chuỗi escape từ nguồn không tin cậy

Ứng dụng terminal thường hiểu ANSI/VT escape sequences, và một số terminal còn hỗ trợ các chuỗi điều khiển nâng cao như OSC. Nếu bạn in nguyên log hoặc output từ nguồn không tin cậy, những byte điều khiển có thể khiến màn hình bị xóa, dòng bị viết lại, màu thay đổi hoặc kích hoạt hành vi tùy ứng dụng terminal.

Khi hiển thị dữ liệu chưa đáng tin, hãy cân nhắc chế độ **escape/sanitize control characters** và công cụ viewer phù hợp, thay vì viết raw bytes trực tiếp tới terminal.

### 20.2. TTY không tự biến chương trình thành an toàn

Việc một ứng dụng từ chối chạy khi không có TTY có thể là một ràng buộc vận hành/bảo mật của chính công cụ đó. Cấp PTY không thay thế xác thực, kiểm soát quyền, ký script hoặc cơ chế xác nhận có chủ đích.

Không dùng PTY để lách policy của một công cụ hoặc hệ thống. Với tự động hóa, cần API/phương thức chạy được nhà cung cấp hỗ trợ.

### 20.3. Prompt mật khẩu và dữ liệu trên stdin

Nếu stdin dành cho pipeline dữ liệu, một chương trình gọi prompt có thể đọc nhầm byte dữ liệu thành phản hồi. Nếu nó cố mở <code>/dev/tty</code>, quá trình đó có thể thất bại trong CI/container.

Một hệ thống secrets đúng cần tách **luồng dữ liệu**, **đầu vào xác thực** và **log chẩn đoán**. Không in secret lên stdout/stderr, không giả định tắt echo là đủ bảo mật, và không đặt token trực tiếp trong command line khi giao diện/cơ chế an toàn hơn sẵn có.
## 21. Bảng chẩn đoán: lỗi nào thực sự liên quan TTY/PTY?

| Triệu chứng | Giả thuyết đáng kiểm tra | Bước xác minh |
| --- | --- | --- |
| <code>not a tty</code> | FD ứng dụng kiểm tra là pipe/file | <code>test -t 0</code>, <code>test -t 1</code>, <code>tty</code> |
| <code>stty: Inappropriate ioctl for device</code> | FD dùng cho <code>stty</code> không phải TTY | <code>test -t 0</code>; khi có controlling TTY, thử chỉ đọc <code>stty -a < /dev/tty</code> |
| TTY có nhưng <code>TERM</code> trống/sai | Cấu hình khả năng hiển thị không khớp | So giá trị TERM, terminal thật và terminfo |
| Đọc stdin bị treo trong CI | Script đang chờ prompt/dữ liệu | Xem stdin được cấp từ đâu, có timeout hay không |
| Đọc từ pipe rồi làm mất dữ liệu | Prompt vô tình tiêu thụ byte của input | Phân biệt stream dữ liệu với prompt/TTY |
| Ctrl+C dừng cả pipeline | Terminal gửi SIGINT tới foreground group | Xem PGID/TPGID và job control |
| Ctrl+C không hoạt động như khi dùng tay | Process không có TTY/ISIG, hoặc host xử lý phím khác | Kiểm tra TTY, termios, API dừng process |
| Background job bị dừng khi đọc phím | SIGTTIN cho background group | <code>jobs</code>, <code>ps</code> trạng thái, PGID/TPGID |
| Background job không được phép ghi terminal | TOSTOP/SIGTTOU hoặc quyền | <code>stty -a</code>, process group |
| Phím nhập không hiện trên màn hình | ECHO bị tắt hoặc app quản lý màn hình | Quan sát <code>stty -a</code>, app foreground |
| Phím mũi tên/màu sắc lỗi trong tmux | TERM/terminfo qua các lớp không tương thích | Kiểm tra TERM bên trong/ngoài tmux |
| SSH remote app báo cần terminal | Remote command không được cấp PTY | Xem <code>ssh -t</code>/<code>-T</code> và policy |
| <code>docker exec -it</code> lỗi trong CI | Local stdin không phải TTY | Chạy command batch không cấp PTY nếu phù hợp |
| Log có escape codes khi cấp PTY | App bật màu/progress/TUI | Tắt màu hoặc dùng output machine-readable |
| Không mở được <code>/dev/tty</code> | Process không có controlling terminal hoặc không có quyền | Xác định session/launcher, không dùng test file thường để suy đoán |
| Process vẫn chạy sau khi đóng tab | Multiplexer/supervisor/daemon hóa hoặc policy HUP | Quan sát session, process tree và process manager |

### 21.1. Một quy trình điều tra theo tầng

1. **Xác định chương trình thực sự chạy:** Bash, PowerShell, CLI native hay ứng dụng terminal?
2. **Xác định ngữ cảnh khởi chạy:** GUI terminal, tmux, SSH, container, CI, scheduler?
3. **Đọc trạng thái FD 0/1/2:** cái nào là TTY, cái nào là pipe/file?
4. **Kiểm tra controlling terminal:** session có terminal không, khác gì stdin?
5. **Quan sát PID, PPID, SID, PGID, TPGID, TTY:** đây là ảnh chụp hiện tại.
6. **Đọc <code>TERM</code> và <code>stty -a</code> nếu có TTY:** canonical, echo, ISIG, kích thước.
7. **Xác định yêu cầu của ứng dụng:** cần line editing/TUI, hay chỉ cần text/JSON từ stdin?
8. **Kiểm tra signal và foreground:** Ctrl+C/Z do terminal driver hay ứng dụng xử lý?
9. **Thử trên dữ liệu nhỏ, không nhạy cảm:** tránh chạy lệnh tương tác phá state ở production.
10. **Giải quyết đúng tầng:** cấp PTY khi cần tương tác; bỏ PTY khi cần dữ liệu máy đọc; sửa script để không prompt trong CI.

Không dùng một triệu chứng như <code>not a tty</code> để suy rằng kernel, Bash hay filesystem bị hỏng. Thường đây là **khác biệt về giao diện I/O**.

## 22. Phòng thực hành an toàn: quan sát TTY mà không phá cấu hình

Bài thực hành chỉ dùng lệnh **đọc trạng thái** hoặc tạo child <code>sleep</code> ngắn. Không gọi <code>stty -echo</code>, không gửi signal tới process không thuộc phiên của bạn và không thay terminal policy.

### 22.1. Thí nghiệm 1: một shell tương tác

~~~bash
printf 'Shell PID=%s\n' "$BASHPID"
tty

for fd in 0 1 2; do
    if test -t "$fd"; then
        printf 'FD %s: tty\n' "$fd"
    else
        printf 'FD %s: non-tty\n' "$fd"
    fi
done
~~~

Ghi lại tên thiết bị từ <code>tty</code> (ví dụ <code>/dev/pts/2</code>). Không hardcode tên đó cho một phiên khác.

### 22.2. Thí nghiệm 2: thay stdin bằng pipe

~~~bash
printf 'hello\n' | bash -c '
    tty
    test -t 0 && printf "Input is TTY\n" || printf "Input is pipe\n"
    test -t 1 && printf "Output is TTY\n" || printf "Output is not TTY\n"
'
~~~

Khi shell gọi lệnh ở cửa sổ terminal bình thường, stdin của Bash con là pipe, còn stdout có thể vẫn là TTY. Điều này giúp tách **nguồn input** khỏi **đích output**.

### 22.3. Thí nghiệm 3: chỉ quan sát termios

~~~bash
if test -t 0; then
    stty -a
else
    printf 'stdin is not a terminal; skip stty -a\n'
fi
~~~

Bạn có thể nhìn các từ như <code>icanon</code>, <code>echo</code>, <code>isig</code>, số hàng/cột hoặc các control characters. Giá trị khác nhau theo terminal và OS.

**Không thay đổi** những cờ này trong bài tập; chỉ mô tả chúng để tránh làm terminal bị “mất echo” sau thí nghiệm.

### 22.4. Thí nghiệm 4: quan sát process group của một child

~~~bash
sleep 3 &
child_pid=$!

ps -o pid,ppid,sid,pgid,tpgid,tty,stat,comm -p "$child_pid"
wait "$child_pid"
~~~

Lệnh <code>ps</code> với những cột trên hướng tới Linux procps-ng. Nếu hệ khác không hỗ trợ, xem manual của <code>ps</code>. So sánh PID, PPID, PGID và TTY với shell hiện tại; đừng mong tất cả luôn bằng nhau vì job control có thể đổi group.

### 22.5. Thí nghiệm 5: tạo PTY bằng tiện ích script (khi có)

Trên Linux có util-linux <code>script</code>, ví dụ:

~~~bash
script -q -c 'tty; test -t 0 && echo INPUT_TTY; test -t 1 && echo OUTPUT_TTY' /dev/null
~~~

Tiện ích <code>script</code> thường tạo một pseudo-terminal để chạy command và ghi lại tương tác; dùng <code>/dev/null</code> làm đích transcript trong ví dụ này. **Chỉ thử khi máy có <code>script</code> phù hợp và bạn biết nó sẽ chạy command nào.**

Trên macOS/BSD, giao diện <code>script</code> có thể **khác** (tùy chọn <code>-c</code> có thể không tồn tại). Không sao chép câu lệnh Linux rồi kết luận PTY lỗi chỉ vì công cụ không nhận option.

So sánh output của lệnh này với một command chạy không cấp PTY trong CI. Tác động chính là **lệnh con nhìn thấy terminal**, không phải stdin/stdout của process gọi ngoài trở thành PTY theo mọi nghĩa.

## 23. Bài tập tự kiểm tra và đáp án định hướng

### Bài 1. Terminal emulator hay shell?

**Câu hỏi:** ứng dụng vẽ màu và nhận phím trong cửa sổ terminal là Bash hay terminal emulator? Ai parse câu lệnh <code>grep file</code>?

**Đáp án:** emulator vẽ giao diện và chuyển input/output qua PTY; Bash hoặc shell tương ứng parse lệnh, tìm executable và tổ chức pipeline. Cả hai có thể tham gia vào input line editing theo cấu hình.

### Bài 2. PTY master và slave

**Câu hỏi:** trong terminal emulator Unix, process shell thường mở đầu nào như terminal: PTY master hay slave?

**Đáp án:** thường là **slave**. Emulator giữ master và đọc/ghi byte qua master; kernel đảm nhiệm ngữ nghĩa terminal ở giữa.

### Bài 3. TERM có phải phép thử TTY?

~~~bash
TERM=xterm-256color
printf 'value\n' | bash -c 'test -t 0 && echo TTY || echo NO_TTY'
~~~

**Đáp án:** thông thường in <code>NO_TTY</code> vì stdin là pipe. Biến TERM không tạo thiết bị TTY mới.

### Bài 4. TTY của stdin khác controlling terminal thế nào?

Một process thuộc session có PTY điều khiển nhưng redirect stdin từ file.

**Câu hỏi:** <code>tty</code> có thể nói “not a tty” không? Process còn controlling terminal không?

**Đáp án:** có thể. <code>tty</code> kiểm tra stdin; việc redirect FD 0 không nhất thiết hủy controlling terminal của session.

### Bài 5. Foreground group và Ctrl+C

Một shell tương tác chạy pipeline ba process trong cùng foreground PGID.

**Câu hỏi:** Ctrl+C thường nhắm vào process nào?

**Đáp án:** terminal driver thường gửi SIGINT tới **foreground process group** (nếu ISIG/setting phù hợp), không chỉ tới chặng cuối.

### Bài 6. Ctrl+D có phải signal?

**Đáp án:** không. Trong canonical mode, VEOF ảnh hưởng tới thao tác đọc. Shell có thể thoát sau khi đọc EOF nhưng đó không phải kernel gửi SIGKILL.

### Bài 7. Background job đọc terminal

Một background process cố đọc controlling terminal, rồi shell thông báo <code>Stopped (tty input)</code>.

**Đáp án:** job có thể nhận SIGTTIN từ terminal driver theo quy tắc job control. Hãy thiết kế không prompt trong background hoặc đưa job về foreground đúng cách, không mặc định backgrounding đã bỏ controlling terminal.

### Bài 8. Vì sao stty thất bại trong CI?

**Đáp án:** <code>stty</code> yêu cầu thao tác terminal ioctl qua một FD thích hợp; nếu stdin là pipe/file hoặc không có controlling terminal, có thể không dùng được. Đó không phải bằng chứng mọi I/O đã hỏng.

### Bài 9. ssh -t hay ssh -T cho báo cáo JSON?

**Đáp án:** nếu lệnh remote hỗ trợ non-interactive output và cần JSON sạch, thường ưu tiên **không PTY**, ví dụ <code>ssh -T</code> khi phù hợp. Cấp PTY chỉ khi ứng dụng bắt buộc dùng terminal.

### Bài 10. Docker exec -it trong CI

**Câu hỏi:** khi Docker báo input device is not a TTY, có nhất thiết phải thay Docker image?

**Đáp án:** không. Trước tiên xác định stdin CI có terminal không và liệu task có cần tương tác. Với batch command, có thể bỏ <code>-t</code> và truyền input/đối số có chủ đích.

### Bài 11. PowerShell 7 -Parallel có nghĩa là PTY mới?

**Đáp án:** không. Runspace song song là một khái niệm thực thi khác, không tự cấp PTY cho mỗi item. PTY là cơ chế terminal ở tầng hệ thống.

### Bài 12. Tại sao không đưa escape codes vào log máy đọc?

**Đáp án:** escape codes được terminal emulator diễn giải và có thể làm dữ liệu text/JSON mất tính ổn định hoặc hiển thị gây hiểu nhầm. Dùng chế độ output cấu trúc, không màu, và escape input chưa đáng tin khi cần.
## 24. Tình huống tổng hợp: từ terminal phát triển sang CI

Một nhóm đang viết công cụ <code>generate-report</code>. Khi chạy trong terminal, công cụ hỏi tên báo cáo, mở progress bar và cuối cùng in JSON. Trong CI, nó có thể bị treo ở prompt hoặc tạo output chứa escape codes khiến bộ parser JSON lỗi.

### 24.1. Phân tích đường đi

~~~mermaid
flowchart TD
    A["Công cụ tạo báo cáo"] --> B{"stdin là TTY?"}
    B -->|Có| C["Có thể hỏi người dùng nếu cho phép tương tác"]
    B -->|Không| D["Yêu cầu tham số/cấu hình không tương tác"]
    C --> E{"stdout là TTY?"}
    D --> E
    E -->|Có| F["Có thể trình bày progress / màu"]
    E -->|Không| G["Xuất dữ liệu ổn định không escape codes"]
    F --> H["Kiểm tra logic, stdout/stderr và exit code"]
    G --> H
~~~

Đây là sơ đồ thiết kế gợi ý, không phải quy tắc rằng mọi tool phải hỏi khi stdin có TTY. Hành vi hỏi hay không phải do **hợp đồng CLI**, không chỉ giá trị <code>isatty</code>.

### 24.2. Một skeleton Bash minh họa giao diện

~~~bash
#!/usr/bin/env bash

report_name=''

if [[ $# -ge 1 && -n $1 ]]; then
    report_name=$1
elif [[ -t 0 ]]; then
    IFS= read -r -p 'Report name: ' report_name
else
    printf 'Usage: %s REPORT_NAME\n' "$0" >&2
    exit 2
fi

if [[ -z $report_name ]]; then
    printf 'Report name must not be empty\n' >&2
    exit 2
fi

if [[ -t 2 ]]; then
    printf 'Generating report...\n' >&2
fi

# Chi minh hoa giao thuc: khong goi cong cu tao report that.
printf 'Report name: %s\n' "$report_name"
exit 0
~~~

Đặc điểm:

- Có tham số thì không cần đọc stdin.
- Không có tham số nhưng stdin là terminal thì có thể hỏi.
- Trong CI không có stdin TTY, thiếu tham số gây **lỗi rõ ràng** thay vì đợi phím.
- Thông báo tiến độ đi ra **stderr** khi stderr là TTY.
- Kết quả nghiệp vụ ở stdout; trong sản phẩm thật nên có cấu trúc machine-readable rõ ràng nếu cần.
- Giá trị được quote khi in để tránh word splitting và globbing không mong muốn.

Skeleton không đảm bảo tên báo cáo luôn an toàn nếu sau này dùng làm **đường dẫn** hoặc gửi tới API; khi đó còn cần xác thực đầu vào và kiểm soát path theo yêu cầu nghiệp vụ.

### 24.3. Vì sao không thêm PTY cho mọi CI job?

Cấp PTY có thể khiến ứng dụng chuyển sang chế độ tương tác thay vì mode dành cho máy. CI sẽ không có người trả lời prompt; hoặc stdout có thể chứa màu/progress bị ghi vào artifact.

Cách ổn định hơn là: **đầu vào được chỉ định đủ, kết quả có schema, lỗi có mã thoát, prompt không xuất hiện khi tự động hóa**. PTY chỉ là phương tiện tương tác khi công việc thật sự yêu cầu.

## 25. Checklist trước khi phát hành công cụ dòng lệnh

- **Tách shell và terminal emulator:** chương trình nào parse lệnh, chương trình nào vẽ màn hình?
- **Xác định cần TTY hay chỉ cần stdin:** không gọi terminal là “bàn phím” trong mọi hoàn cảnh.
- **Hiểu PTY master–slave:** biết bên nào là terminal emulator/launcher, bên nào là shell/app.
- **Kiểm tra FD đúng vai trò:** stdin (0), stdout (1), stderr (2) có thể khác nhau.
- **Phân biệt <code>tty</code> với controlling terminal:** <code>tty</code> thường kiểm tra stdin, không nói hết về session.
- **Phân biệt PID, PPID, PGID, SID, TPGID:** không dùng process tree thay thế foreground group.
- **Hiểu job control:** <code>jobs</code>/<code>fg</code>/<code>bg</code> phụ thuộc shell/session.
- **Biết Ctrl+C/ Ctrl+Z liên quan foreground process group:** không phải luôn nhắm vào một PID.
- **Biết Ctrl+D là EOF chứ không phải signal:** hành vi thay đổi theo canonical/raw mode.
- **Quan sát termios trước khi chỉnh:** ICANON, ECHO, ISIG, window size.
- **Không để terminal mất echo:** ứng dụng đổi mode phải có đường khôi phục khi có thể.
- **Không mặc định <code>TERM</code> chứng minh có PTY:** kiểm tra FD và session.
- **SSH chọn đúng PTY:** <code>-t</code> cho tương tác, <code>-T</code> cho batch khi thích hợp.
- **Container không dùng <code>-it</code> theo thói quen:** tách nhu cầu stdin và pseudo-TTY.
- **CI có non-interactive mode:** không chờ prompt bất ngờ, có status/timeout phù hợp.
- **Giữ output cho máy sạch:** loại escape codes, progress và prompt khỏi dữ liệu có cấu trúc.
- **Không để input untrusted điều khiển màn hình:** cân nhắc escape/sanitize control characters khi hiển thị log.
- **Hiểu platform:** PTY Unix và ConPTY/Windows Console không có API job control giống hệt.
- **Thử trên đúng môi trường:** terminal GUI, SSH, container, tmux, CI, Windows/Unix nếu hỗ trợ.
- **Chẩn đoán đúng tầng:** byte/FD, controlling terminal, process group, termios, ứng dụng hay transport.

---

**Ghi nhớ:** **TTY** là giao diện terminal ở tầng hệ điều hành Unix; **PTY** là cặp thiết bị master–slave để terminal emulator/SSH/container cung cấp một terminal giả lập cho chương trình. **Controlling terminal** là mối liên kết giữa terminal và **session**; nó không đồng nghĩa stdin, stdout hay chỉ một cửa sổ GUI. Terminal có **foreground process group**, nên Ctrl+C/Ctrl+Z thường tác động đến một nhóm tiến trình theo chế độ termios, trong khi Ctrl+D là cơ chế EOF của đầu vào và không phải signal. Khi tự động hóa, hãy xác định mỗi FD có là TTY không, chương trình có cần PTY thật không, và có thể chạy không tương tác không. Chỉ cấp PTY khi cần **tương tác terminal**; với pipeline/CI và dữ liệu máy đọc, ưu tiên giao diện rõ ràng, output ổn định và mã thoát đáng tin cậy.