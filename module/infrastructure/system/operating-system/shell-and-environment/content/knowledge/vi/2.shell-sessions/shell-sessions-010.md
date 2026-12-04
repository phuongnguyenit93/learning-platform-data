# Phân biệt phiên mới và tab mới trong cùng ứng dụng terminal

Một ứng dụng terminal có thể mở nhiều tab, nhiều cửa sổ hoặc nhiều vùng chia đôi (*pane*). Khi bấm **New Tab**, ta thường nhìn thấy một dấu nhắc lệnh mới và có cảm giác đã bắt đầu “phiên mới”. Nhưng **tab** là thành phần giao diện, còn **phiên** (*session*) là khái niệm phụ thuộc ngữ cảnh: có thể là một lần chạy shell, một phiên đăng nhập, một kết nối SSH hoặc một phiên do `tmux` quản lý. Hai từ này không thể dùng thay thế cho nhau trong mọi trường hợp.

Trong chủ đề **Phiên làm việc**, việc hiểu ranh giới này giúp bạn biết trạng thái nào còn giữ nguyên, trạng thái nào tách biệt khi làm việc với **Bash, zsh, PowerShell, Windows Terminal, terminal của IDE, SSH và tmux**. Đó cũng là nền tảng để sử dụng đường dẫn, quoting, biến môi trường, `PATH`, luồng vào/ra, pipeline, mã thoát và quản lý tiến trình chính xác.

## 1. Các lớp khác nhau nằm sau giao diện terminal

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Ứng dụng terminal** (*terminal emulator*) | Chương trình hiển thị và chuyển tiếp đầu vào/đầu ra cho chương trình dòng lệnh | Windows Terminal, GNOME Terminal, Terminal.app, iTerm2, terminal tích hợp VS Code |
| **Window** | Một cửa sổ giao diện chứa các tab hoặc pane | Một cửa sổ Windows Terminal |
| **Tab** | Đơn vị giao diện để chuyển giữa các terminal đang mở | Tab Bash, tab PowerShell, tab SSH |
| **Pane** | Một vùng terminal trong bố cục chia đôi/chia nhiều | Split Pane trong terminal |
| **Shell process** | Tiến trình diễn giải câu lệnh | Một tiến trình `bash`, `zsh` hoặc `pwsh` |
| **Interactive shell** | Shell nhận lệnh từ người dùng và thường hiện prompt | Bash chờ nhập lệnh |
| **Login shell** | Shell khởi chạy ở chế độ đăng nhập; ảnh hưởng đến startup file | Bash được gọi với tùy chọn login |
| **OS login session** | Ngữ cảnh đăng nhập/xác thực người dùng do hệ điều hành quản lý | Phiên đăng nhập desktop |
| **SSH session** | Ngữ cảnh giao tiếp qua SSH, có thể mở shell từ xa hoặc chạy một lệnh | `ssh user@server` |
| **tmux session** | Nhóm window/pane được bộ ghép terminal quản lý | `tmux new-session -s work` |
| **POSIX process session** | Khái niệm cấp kernel để quản lý nhóm tiến trình và terminal điều khiển | Session ID trong mô hình tiến trình Unix |

Không nên dùng “session” mà không nói rõ loại phiên. **Một tab GUI thường gắn với một shell process**, nhưng một tab cũng có thể đang chạy Python REPL, SSH, trình soạn thảo hoặc một client kết nối đến phiên tmux tồn tại từ trước.

Một ứng dụng terminal có thể chứa nhiều cửa sổ và tab trong cùng một tiến trình ứng dụng, nhưng mỗi tab mặc định lại chạy một shell process riêng. Ngược lại, một phiên tmux có thể hiển thị qua nhiều tab của terminal đồ họa.

## 2. Mở tab mới có phải tạo phiên mới không?

**Thông thường, New Tab tạo một shell process mới.** Terminal emulator tạo điểm kết nối terminal và chạy chương trình trong profile đã cấu hình: Bash, zsh, PowerShell, WSL hoặc một lệnh khác. Tuy vậy, từ việc tab mới xuất hiện **không thể kết luận có OS login session, SSH session hay tmux session mới**.

Ví dụ:

~~~text
Ứng dụng terminal
└── Cửa sổ 1
    ├── Tab A ── PTY A ── Bash process A
    ├── Tab B ── PTY B ── Bash process B
    └── Tab C ── terminal backend ── PowerShell process C

Ba tab nằm cùng ứng dụng.
Bash A và Bash B thường là hai process riêng.
Chúng không mặc nhiên chia sẻ biến, thư mục làm việc hoặc job table.
~~~

Trên Unix-like, terminal thường dùng **PTY** (*pseudo-terminal*) cho kết nối giữa ứng dụng terminal và shell. Tên thiết bị thường có dạng `/dev/pts/N`, tùy hệ điều hành. Trên Windows, terminal hiện đại có thể dùng **ConPTY** hoặc cơ chế tương đương; không có lý do để mong nhìn thấy đường dẫn `/dev/pts/...` trên PowerShell Windows.

Các thao tác giao diện cũng cần phân biệt:

- **New Tab:** thêm một tab; đa số cấu hình khởi chạy shell mới.
- **New Window:** thêm cửa sổ; thường có terminal/shell mới, nhưng vẫn có thể thuộc cùng tiến trình ứng dụng terminal.
- **Split Pane:** thêm vùng hiển thị; thường có shell mới nếu dùng profile mặc định.
- **Duplicate Tab:** có thể sao chép một số thiết lập như profile hoặc thư mục bắt đầu; cách sao chép tùy terminal, không bảo đảm chia sẻ trạng thái shell.
- **Attach/Reconnect:** nối giao diện vào phiên còn tồn tại, nếu công cụ hỗ trợ; có thể không khởi chạy lại shell bên trong.

Vì vậy, “tab mới” là **hành động trên giao diện**. “Phiên mới” phải được xác định thêm qua loại phiên và vòng đời của tiến trình hoặc kết nối.

## 3. Thử nghiệm Bash: tab A và tab B có độc lập không?

Thực hiện trong Bash trên Linux, macOS (nếu Bash có sẵn) hoặc WSL. Mở một tab và gọi là **A**.

### 3.1. Kiểm tra tiến trình và terminal trong A

~~~bash
printf 'Bash PID: %s\n' "$BASHPID"
printf 'TTY: '; tty
printf 'Current directory: %s\n' "$PWD"
printf 'Shell flags: %s\n' "$-"
~~~

Kết quả minh họa:

~~~text
Bash PID: 1842
TTY: /dev/pts/2
Current directory: /home/learner
Shell flags: himBHs
~~~

Trong Bash, `BASHPID` biểu thị PID của tiến trình Bash đang thực thi. `$$` thường là PID của shell chính nhưng có thể giữ giá trị của shell ban đầu trong một số ngữ cảnh subshell; `BASHPID` hữu ích hơn khi khảo sát Bash. `tty` in terminal điều khiển, hoặc báo `not a tty` nếu không có TTY. PID, đường dẫn và cờ thực tế có thể khác ví dụ.

Tạo dấu đánh dấu và đổi thư mục trong tab A:

~~~bash
session_mark='created-in-tab-A'
cd /tmp
printf 'A: pid=%s, cwd=%s, mark=%s\n' "$BASHPID" "$PWD" "$session_mark"
~~~

Ở đây `session_mark` **chỉ là biến shell**, chưa được `export`.

### 3.2. Mở New Tab và kiểm tra tab B

Trong tab B mới:

~~~bash
printf 'B: pid=%s, cwd=%s\n' "$BASHPID" "$PWD"
if declare -p session_mark >/dev/null 2>&1; then
    printf 'B has mark: %s\n' "$session_mark"
else
    printf 'B has no session_mark\n'
fi
printf 'B TTY: '; tty
~~~

Với hai Bash process mới độc lập theo cấu hình thông thường:

- PID của B khác PID của A.
- B không thấy biến `session_mark` do A tạo, trừ khi cấu hình khởi động của B tự tạo biến cùng tên.
- `PWD` của B có thể khác hoặc **trùng** với A. Một số terminal có tùy chọn mở tab tại thư mục hiện tại của tab đã chọn; thư mục trùng **không phải bằng chứng cùng process**.
- TTY thường khác khi mỗi tab sở hữu một PTY riêng.

Quay lại tab A:

~~~bash
printf 'A: pid=%s, cwd=%s, mark=%s\n' "$BASHPID" "$PWD" "$session_mark"
~~~

Nếu A chưa kết thúc, các giá trị của A vẫn giữ nguyên. Mở tab B không tự xóa các biến ở A.

**Cách đọc kết quả:** PID khác và biến riêng không được chia sẻ giúp chứng minh hai shell process tách biệt; các quan sát đó **không chứng minh** hệ điều hành đã tạo OS login session mới.

## 4. Thử nghiệm PowerShell: cùng Windows Terminal, khác process

Trong Windows Terminal, mở hai tab sử dụng profile PowerShell. Chạy trong tab A:

~~~powershell
"PID: $PID"
"Location: $(Get-Location)"
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime

$sessionMark = 'created-in-tab-A'
Set-Location $HOME
~~~

Trong tab B mới:

~~~powershell
"PID: $PID"
"Location: $(Get-Location)"
"Session mark exists: $(Test-Path Variable:sessionMark)"
~~~

Khi mỗi tab khởi chạy một PowerShell process mới, PID khác nhau. Nếu B không nạp cấu hình tự tạo `sessionMark`, `Test-Path Variable:sessionMark` trả `False`. Thư mục khởi đầu của B tùy profile, giá trị `startingDirectory` và cách tab được tạo.

Lưu ý:

- **Windows Terminal** là ứng dụng terminal; **PowerShell** là shell đang chạy trong tab.
- `$PID` là biến tự động chứa PID của process PowerShell.
- `Get-Location` cho biết vị trí hiện tại của PowerShell; PowerShell provider không nhất thiết luôn là filesystem.
- `$PROFILE` dẫn đến cấu hình profile; khi khởi chạy với `-NoProfile`, các profile thông thường không được nạp.
- PowerShell 7 (`pwsh`) và Windows PowerShell (`powershell.exe`) không hoàn toàn giống nhau về phiên bản và profile.

Có hai tab PowerShell hiển thị cùng prompt không có nghĩa chúng dùng chung biến PowerShell hoặc cùng process.

## 5. Cái gì chia sẻ, cái gì tách biệt?

Bảng sau giả định **hai tab GUI tạo hai shell process độc lập** trên cùng máy/người dùng:

| Dữ liệu/trạng thái | Tình trạng giữa A và B | Lý do |
| --- | --- | --- |
| Thư mục hiện tại `pwd` / `Get-Location` | Độc lập | Mỗi process quản lý working directory riêng; có thể trùng giá trị ban đầu |
| Biến shell chưa export | Không tự chia sẻ | Chỉ tồn tại trong shell sở hữu, theo luật scope của shell |
| Biến môi trường đã export | Không tự đồng bộ | Môi trường được thừa kế khi process con được tạo |
| `PATH` thay đổi trong A | Không tự cập nhật B | Mỗi process có bản môi trường riêng |
| Alias/function gõ tại prompt | Không tự chia sẻ | Có thể xuất hiện giống nhau nếu startup file định nghĩa giống nhau |
| Bash `jobs` | Không chia sẻ job table | Job control là trạng thái của shell tương ứng |
| Mã thoát lệnh gần nhất `$?` | Không chia sẻ | Mỗi shell theo dõi kết quả riêng |
| PowerShell `$LASTEXITCODE` | Không chia sẻ | Biến thuộc ngữ cảnh PowerShell |
| File và thư mục trên đĩa | Thường dùng chung | Cùng filesystem và quyền truy cập |
| Dịch vụ/tiến trình cấp OS | Có thể nhìn thấy từ cả hai | Không bị giới hạn bởi tab tạo ra chúng, dù lifecycle có thể phụ thuộc terminal |
| Lịch sử lệnh trong bộ nhớ | Thường độc lập | Lịch sử có thể được nạp từ file chung |
| File lịch sử trên đĩa | Có thể chung | Phụ thuộc Bash, zsh, PSReadLine và cấu hình lưu/đồng bộ |
| Tài khoản và quyền OS | Thường giống nhau | Hai tab mở dưới cùng user không mặc nhiên tạo danh tính bảo mật mới |

Hai tab có thể trông giống hệt nhau vì cùng nạp `~/.bashrc`, `~/.zshrc` hoặc PowerShell profile; lấy biến từ môi trường cha giống nhau; hoặc được terminal khởi tạo cùng thư mục. **Giá trị giống nhau không đồng nghĩa chung process.**

## 6. Export biến môi trường không đồng nghĩa truyền sang New Tab

Trong Bash A:

~~~bash
export DEMO_ENV='from-tab-A'
printf 'A sees: %s\n' "$DEMO_ENV"
bash -c 'printf "Child Bash sees: %s\n" "$DEMO_ENV"'
~~~

Lệnh `bash -c ...` tạo **process con trực tiếp của Bash A**, nên nhận được `DEMO_ENV` đã export. Khi bấm **New Tab**, shell trong tab B thường được tạo bởi ứng dụng terminal hoặc bộ quản lý profile, **không phải child process trực tiếp của Bash A**. Do đó, B không mặc nhiên nhận giá trị mới từ A.

Trong PowerShell:

~~~powershell
# Biến PowerShell nội bộ.
$localValue = 'A only'

# Biến môi trường của process, truyền được cho process con.
$env:DEMO_ENV = 'from-tab-A'
pwsh -NoProfile -Command '$env:DEMO_ENV'
~~~

Ví dụ cuối yêu cầu PowerShell 7 trong `PATH`. Nếu dùng Windows PowerShell, thay bằng trình thực thi thích hợp. Kết quả minh họa **con của process A** thừa kế môi trường; nó không chứng minh tab B sẽ có cùng giá trị.

Nếu cần cấu hình mặc định lâu dài, hãy sửa đúng startup/profile hoặc cơ chế cấu hình môi trường:

- `~/.bashrc` thường dùng cho Bash tương tác non-login; sửa file không tự cập nhật shell đang chạy.
- Bash login shell có quy tắc đọc profile khác Bash non-login shell.
- PowerShell có nhiều phạm vi profile và tùy chọn `-NoProfile`.
- Cấu hình môi trường OS hoặc của ứng dụng terminal có thể chỉ được đọc tại thời điểm khởi tạo process.

Đối với `PATH`, **hãy quan sát giá trị thực tại từng tab**:

~~~bash
# Bash
printf '%s\n' "$PATH"
command -v python3
~~~

~~~powershell
# PowerShell
$env:PATH
Get-Command python -ErrorAction SilentlyContinue
~~~

Khi một lệnh tìm thấy ở A mà không tìm thấy ở B, khả năng cao là hai process có môi trường, profile hoặc thư mục thực thi khác nhau.

## 7. Có thể tạo shell mới mà không mở tab mới

Ngay trong tab Bash A:

~~~bash
printf 'Parent PID: %s\n' "$BASHPID"
bash
printf 'Nested Bash PID: %s\n' "$BASHPID"
exit
printf 'Back to parent PID: %s\n' "$BASHPID"
~~~

Lệnh `bash` tạo **shell con**, thường có PID khác nhưng **vẫn dùng terminal điều khiển hiện tại**. `exit` đưa bạn trở lại shell cha. Không có tab GUI mới nào được tạo.

Với `exec bash`, shell hiện tại được **thay thế** bởi chương trình Bash mới thay vì khởi chạy con; trên hệ hỗ trợ, PID có thể giữ nguyên. Vì vậy, chỉ nhìn số tab hoặc chỉ nhìn PID đều chưa đủ để nói về mọi loại “session”.

Bạn cũng có thể chạy một kết nối SSH trong **chính tab hiện tại**:

~~~bash
# Cú pháp minh họa; yêu cầu có máy chủ và tài khoản hợp lệ.
ssh learner@server.example.com
~~~

Giao diện tab không đổi nhưng bạn chuyển sang tương tác với shell **trên máy từ xa**. Khi thoát SSH, terminal cục bộ vẫn có thể quay lại shell cũ.

## 8. Shell tương tác, login shell và OS login session

**Interactive shell** là shell đang nhận lệnh người dùng; **login shell** là cách khởi chạy shell có ảnh hưởng đến việc đọc file cấu hình; **OS login session** là ngữ cảnh hệ điều hành xác thực người dùng. Chúng có liên hệ nhưng không đồng nghĩa.

Trong Bash, kiểm tra:

~~~bash
case $- in
  *i*) printf 'Interactive Bash\n' ;;
  *)   printf 'Non-interactive Bash\n' ;;
esac

if shopt -q login_shell; then
  printf 'Bash login shell\n'
else
  printf 'Bash non-login shell\n'
fi
~~~

Đây là cú pháp Bash; không áp dụng nguyên dạng cho zsh, POSIX `sh` hoặc PowerShell.

| Kiểu Bash | Startup file thường được xét |
| --- | --- |
| Interactive **login** | `/etc/profile` và file profile người dùng đầu tiên phù hợp trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| Interactive **non-login** | `~/.bashrc`, cùng các cấu hình hệ thống tùy bản phân phối |
| Non-interactive script | Không tự đọc `~/.bashrc` như interactive shell; có cơ chế `BASH_ENV` khi áp dụng |

Cách một bản phân phối hoặc người dùng thiết lập các file này có thể làm kết quả khác nhau. Chẳng hạn, `~/.bash_profile` thường được cấu hình để nạp `~/.bashrc`, nhưng không bắt buộc. Do đó **hai tab cùng là Bash có thể có `PATH` khác nhau** nếu một tab dùng login shell và tab còn lại là non-login shell.

Trong cùng một phiên đăng nhập desktop, bạn có thể khởi chạy hàng chục shell process. Mỗi tab không bắt buộc khởi tạo phiên đăng nhập OS mới.

## 9. SSH: cùng tab vẫn có phiên từ xa mới

Với SSH, cần phân biệt terminal cục bộ, kết nối truyền tải SSH và shell/lệnh do máy chủ chạy.

~~~bash
# Mở shell tương tác trên máy từ xa.
ssh learner@server.example.com

# Chạy một lệnh từ xa rồi trở về shell cục bộ.
ssh learner@server.example.com 'pwd'
~~~

Hai tab cùng SSH vào một host thường có shell từ xa riêng, nhưng cùng nhìn thấy filesystem/tài nguyên server trong phạm vi quyền của người dùng. Một số cấu hình SSH hỗ trợ **connection multiplexing** (như `ControlMaster`), cho phép nhiều channel dùng chung một kết nối truyền tải; vì vậy số kết nối TCP không phải số shell từ xa.

`cd` trong shell của máy chủ không đổi thư mục làm việc của shell cục bộ. Ngược lại, việc đóng kết nối SSH không nhất thiết làm mọi công việc trên server dừng lại nếu tiến trình đã được quản lý độc lập (ví dụ bên trong tmux hoặc service).

## 10. tmux: cùng một phiên qua nhiều tab GUI

`tmux` là *terminal multiplexer*, quản lý **session → window → pane** riêng với tab/window của giao diện terminal.

~~~text
GUI tab A ── tmux client ─┐
                         ├── tmux server
GUI tab B ── tmux client ─┘   └── session "work"
                                   ├── window 1 ── pane ── shell X
                                   └── window 2 ── pane ── shell Y
~~~

Nếu đã cài `tmux`, thực hiện:

~~~bash
# Trong GUI tab A: tạo tmux session tên work.
tmux new-session -s work

# Trong tmux: nhấn Ctrl+b rồi nhấn d để detach.
# Trong GUI tab B: kết nối lại vào session đã có.
tmux attach-session -t work
~~~

Tab B có thể hiển thị **cùng shell process X** vốn đang chạy trong pane của session `work`. Bạn đã mở tab GUI mới nhưng **không tạo tmux session mới**.

Trong tmux:

~~~bash
# Tạo thêm tmux window trong session hiện tại.
tmux new-window
~~~

Lệnh này thường tạo shell trong pane mới, nhưng vẫn thuộc **tmux session hiện tại**. Nếu nhiều client attach vào cùng pane, chúng có thể cùng xem kết quả và cùng gõ vào shell; nên tránh nhập lệnh đồng thời gây xung đột.

Để giữ công việc chạy khi tạm rời terminal, **detach** khỏi tmux thay vì kết thúc chương trình trong pane. Vòng đời tmux server và session phụ thuộc trạng thái và cấu hình; không nên tự giả định session sẽ tồn tại vĩnh viễn.

## 11. Lịch sử lệnh, file và tiến trình vì sao trông như cùng phiên?

### 11.1. History có thể được chia sẻ qua file

Bash thường lưu lịch sử vào `~/.bash_history`; zsh có các cơ chế ghi/đồng bộ lịch sử; PSReadLine trong PowerShell có thể dùng file history. Thời điểm dữ liệu được nạp, thêm hoặc lưu **phụ thuộc cấu hình**. Tab B có thể thấy lệnh từng gõ ở A dù hai tab là hai shell process riêng.

Do đó, việc ấn phím mũi tên lên và thấy cùng lệnh **không chứng minh chung shell session**.

### 11.2. File là tài nguyên chia sẻ

Trong Bash A:

~~~bash
printf 'written by tab A\n' > /tmp/tabs-demo.txt
~~~

Trong Bash B trên cùng filesystem:

~~~bash
cat /tmp/tabs-demo.txt
~~~

B đọc được file do A tạo vì **filesystem dùng chung**, không phải vì hai tab chia sẻ biến shell. Trên Windows PowerShell, cần dùng đường dẫn phù hợp hệ điều hành và có thể dùng `Set-Content` / `Get-Content`.

Nếu hai tab cùng ghi file mà không có đồng bộ, vẫn có thể xảy ra race condition hoặc ghi đè. Việc cần khóa tài nguyên phụ thuộc thao tác lên file, không phụ thuộc số tab.

### 11.3. Job table khác danh sách process của OS

Trong Bash, `jobs` chỉ liệt kê những job mà **shell hiện tại** quản lý:

~~~bash
jobs
~~~

Trong tab khác, `ps` hoặc công cụ quản lý process có thể thấy tiến trình thuộc cùng người dùng/hệ thống nếu quyền cho phép. Việc đóng tab có thể khiến terminal và shell kết thúc, gửi tín hiệu tới tiến trình liên quan hoặc ảnh hưởng tới kết nối I/O; **không thể khẳng định mọi background job đều kết thúc hay đều tiếp tục**. Tác vụ cần tồn tại bền vững nên được quản lý bằng tmux, system service, scheduler hoặc công cụ tương ứng.

## 12. Bảng phân biệt theo hành động

| Thao tác | Tab GUI mới? | Shell process mới? | Tạo session SSH/tmux/login mới? |
| --- | --- | --- | --- |
| New Tab với profile Bash/PowerShell | **Có** | **Thường có** | Không mặc nhiên |
| New Window với profile shell | Cửa sổ mới | **Thường có** | Không mặc nhiên |
| Split Pane với profile shell | Pane mới | **Thường có** | Không mặc nhiên |
| Gõ `bash` ở prompt Bash | Không | **Có**, shell con | Không mặc nhiên |
| Gõ `exec bash` trong Bash | Không | **Thay thế** shell hiện tại | Không mặc nhiên |
| Gõ `ssh user@host` | Không | Thường có shell/lệnh từ xa | Có ngữ cảnh SSH; cách kết nối tùy cấu hình |
| `tmux new-session -s work` | Không bắt buộc | Thường có shell pane ban đầu | **Có tmux session mới** |
| `tmux new-window` trong session hiện tại | Không bắt buộc | Thường có shell pane mới | **Không có tmux session mới** |
| Tab mới rồi `tmux attach -t work` | Có | **Không bắt buộc** có shell pane mới | **Gắn vào tmux session cũ** |

Các ô “thường có” nói đến cách cấu hình phổ biến. Ứng dụng terminal có thể cung cấp cơ chế reattach, restore hoặc một chương trình khởi động khác khiến kết quả thay đổi.

## 13. Quy trình xử lý khi A chạy được nhưng B không chạy được

Khi lệnh hoạt động trong tab A nhưng thất bại ở tab B, hãy tự kiểm tra:

**Bước 1 — Shell process và phiên bản:**

~~~bash
# Bash
printf 'PID=%s flags=%s\n' "$BASHPID" "$-"
~~~

~~~powershell
# PowerShell
$PID
$PSVersionTable.PSVersion
~~~

**Bước 2 — Working directory:**

~~~bash
pwd
~~~

~~~powershell
Get-Location
~~~

Đường dẫn tương đối như `./build.sh` được diễn giải theo **working directory của từng shell**. Đừng đoán rằng tab mới sẽ tự thừa kế `cd` từ tab cũ.

**Bước 3 — Môi trường và command lookup:**

~~~bash
printf '%s\n' "$PATH"
command -v git
command -v python3
~~~

~~~powershell
$env:PATH
Get-Command git -ErrorAction SilentlyContinue
Get-Command python -ErrorAction SilentlyContinue
~~~

Nếu khác, xem lại cách khởi động Bash login/non-login, zsh profile, PowerShell profile, cấu hình terminal và biến môi trường.

**Bước 4 — Môi trường thực thi cục bộ hay từ xa:** một tab có thể là Bash local, tab kia dùng WSL, container hoặc SSH. Kiểm tra host, nền tảng và filesystem bằng công cụ phù hợp. Cùng tên user hoặc cùng đường dẫn hiển thị không chứng minh cùng máy.

**Bước 5 — Chọn cơ chế lưu trạng thái hợp lý:** nếu cần giữ biến/cwd thì tiếp tục trong shell cũ hoặc truyền dữ liệu rõ ràng; nếu cần thiết lập mặc định cho shell mới thì sửa startup profile; nếu cần giữ tiến trình lâu dài thì dùng trình quản lý phù hợp; nếu cần dữ liệu dùng chung giữa các tab thì dùng file, database hoặc IPC.

## 14. Bài tập tự luyện và lời giải định hướng

**Bài 1.** Mở hai tab Bash, ở A tạo `mark='A'` và chạy `cd /tmp`. Sang B kiểm tra `pwd`, `BASHPID` và `declare -p mark`. Vì sao B có thể ở cùng thư mục nhưng không có biến `mark`?

*Định hướng:* tab có thể được khởi tạo tại thư mục của A, nhưng mỗi shell giữ biến riêng.

**Bài 2.** Trong A, chạy:

~~~bash
export COURSE_MARK='A'
bash -c 'printf "Child sees: %s\n" "$COURSE_MARK"'
~~~

Mở B bằng New Tab rồi chạy `printenv COURSE_MARK`. Nếu B không thấy biến, có mâu thuẫn với quy tắc `export` không?

*Định hướng:* `export` có tác dụng với process con được tạo từ A; shell B thường được tạo bởi terminal emulator thay vì bởi Bash A.

**Bài 3.** Trong một tab, chạy `bash` rồi kiểm tra `BASHPID` và `tty`. Vì sao PID có thể đổi nhưng thiết bị TTY không đổi?

*Định hướng:* process shell con mới có thể dùng chung terminal điều khiển với shell cha; không cần thêm tab GUI.

**Bài 4.** Nếu có `tmux`, tạo session `study`, detach, mở tab GUI mới rồi attach vào session đó. Bạn đã tạo mới những gì, và đang tái sử dụng những gì?

*Định hướng:* có tab GUI mới và một tmux client mới, nhưng attach vào tmux session và shell trong pane đã tồn tại.

**Bài 5.** Hai tab PowerShell cho cùng kết quả `Get-Location` nhưng PID khác nhau. Có thể kết luận chúng thuộc cùng shell session không?

*Định hướng:* không; working directory giống nhau chỉ phản ánh giá trị hiện tại, không phản ánh cùng process.

## 15. Ghi nhớ

**Tab mới** là cách tổ chức giao diện. Trong cấu hình thông thường, tab mới khởi chạy **shell process mới** với trạng thái độc lập, nhưng **không tự đồng nghĩa với phiên đăng nhập OS, SSH session hay tmux session mới**. Ngược lại, ta có thể khởi chạy shell con hoặc SSH mới trong chính tab hiện có, hoặc mở tab mới để attach vào phiên tmux cũ.

Khi cần xác định ranh giới thực tế, hãy nêu chính xác loại phiên rồi kiểm tra **PID, terminal/TTY, working directory, biến môi trường, startup profile và quan hệ process**. Đây là cách tránh nhầm lẫn khi cấu hình `PATH`, gọi script, theo dõi mã thoát, quản lý tiến trình và tự động hóa công việc an toàn trong Bash hoặc PowerShell.
