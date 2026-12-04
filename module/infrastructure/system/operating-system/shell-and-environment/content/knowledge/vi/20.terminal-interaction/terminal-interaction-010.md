# Multiplexer và duy trì phiên làm việc

Bạn kết nối SSH vào một máy Linux, chạy một lệnh kiểm tra log dài, mở một trình soạn thảo trong terminal và chuyển qua vài shell để theo dõi tài nguyên. Nếu mạng chập chờn, laptop chuyển Wi-Fi hoặc cửa sổ terminal bị đóng, điều gì sẽ xảy ra? **Giữ được phiên tương tác** không giống **giữ được một tiến trình nền**, và càng không giống một **dịch vụ được quản lý để khởi động lại sau reboot**.

Một **terminal multiplexer** như `tmux` hoặc GNU `screen` giúp tạo nhiều cửa sổ và ô terminal bên trong **một phiên được quản lý ở máy chủ**. Người dùng có thể *detach* khỏi giao diện hiện tại rồi *attach* lại từ một SSH connection khác mà không phải bắt đầu toàn bộ bố cục terminal từ đầu.

Bài **“Multiplexer và duy trì phiên làm việc”** thuộc chương **Tương tác terminal** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu là sử dụng thành thạo shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tiến trình trong những buổi làm việc từ xa hoặc dài ngày; đồng thời phân biệt mô hình Bash trên Unix-like với PowerShell và Windows Terminal để tự động hóa **an toàn, dễ kiểm tra**.

> **Phạm vi:** Ví dụ chính dùng Bash và `tmux` trên Linux, macOS hoặc môi trường Unix-like phù hợp; các tùy chọn của GNU Screen, WSL và PowerShell được giải thích riêng. Tên phiên, đường dẫn và host trong ví dụ là dữ liệu minh họa. Multiplexer không bảo đảm công việc sống qua **reboot, process bị kill, hết tài nguyên, logout policy của host**, và không tự xác nhận exit status của chương trình chạy bên trong.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **terminal emulator**, **shell**, **pseudo-terminal (PTY)**, **terminal multiplexer**, SSH client và server.
- Giải thích vì sao `tmux` có thể duy trì các pane khi client SSH mất kết nối, và những giới hạn của cơ chế này.
- Tạo, đặt tên, liệt kê, chuyển đổi, tách và gắn lại session bằng lệnh an toàn.
- Dùng **window** và **pane** để bố trí editor, log, command và quan sát tài nguyên.
- Hiểu prefix key, thao tác copy mode, scrollback, resize và mouse.
- Dùng cấu hình `~/.tmux.conf` tối giản; đọc lỗi khi `TERM` hoặc terminal capability không khớp.
- Hiểu mối quan hệ giữa session, window, pane và shell process, cùng cách kiểm tra lệnh thực sự còn chạy.
- Phân biệt **detach** với **exit**, **kill-session**, đóng pane và đóng SSH terminal.
- Tổ chức quy trình reconnect sau rớt mạng và không nhầm “session còn” với “job thành công”.
- Bảo vệ tmux socket/session và không chia sẻ thông tin nhạy cảm qua scrollback/log một cách vô ý.
- So sánh `tmux` với GNU Screen, `nohup`, `disown`, `systemd`, `mosh` và SSH keepalive.
- Phân biệt PowerShell jobs/runspaces, Windows Terminal tabs/panes và `tmux` trong WSL/SSH.
- Thực hành làm việc nhiều phiên, xử lý lỗi và lựa chọn cơ chế duy trì công việc phù hợp.

## 2. Bốn lớp thường bị gọi chung là “terminal”

Một cửa sổ dòng lệnh trên máy cá nhân có thể gồm nhiều lớp:

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| **Terminal emulator** | Vẽ ký tự, nhận bàn phím/chuột, hiển thị ô terminal | GNOME Terminal, iTerm2, Windows Terminal |
| **Shell** | Parse câu lệnh, mở rộng biến, tìm command, tạo process | Bash, Zsh, PowerShell |
| **PTY (pseudo-terminal)** | Cặp thiết bị/luồng mô phỏng terminal cho process tương tác | PTY do SSH hoặc tmux cấp |
| **Multiplexer** | Quản lý nhiều PTY và phiên lâu dài, cho client attach/detach | tmux, GNU Screen |

Ngoài ra, **SSH** kết nối client và máy từ xa, có thể cấp một PTY cho chương trình phía server. Cửa sổ terminal trên laptop không nhất thiết là process đang chạy trong remote host.

~~~mermaid
flowchart TD
    L["Terminal emulator trên laptop"] --> S["SSH client"]
    S --> N["SSH server trên host"]
    N --> T["tmux client kết nối tới tmux server"]
    T --> V["tmux server quản lý session"]
    V --> P1["Pane A: PTY + shell/editor"]
    V --> P2["Pane B: PTY + log viewer"]
    V --> P3["Pane C: PTY + shell khác"]
~~~

Khi SSH đứt, đoạn kết nối laptop → SSH có thể mất, trong khi **tmux server** và các PTY của pane vẫn tồn tại trên host nếu host/process không bị kết thúc.

**Điểm cốt lõi:** tmux **không chuyển process đang chạy về máy tính cá nhân**. Nó giữ chúng ở phía host và cho client mới xem lại giao diện.

## 3. Vì sao một phiên shell thường có thể mất khi SSH ngắt?

Một shell tương tác trực tiếp qua SSH thường phụ thuộc vào PTY do SSH session cung cấp. Khi kết nối mất, hệ điều hành và các chương trình có thể xử lý **hangup/SIGHUP**, stdin/stdout đóng hoặc lỗi I/O theo những cách khác nhau.

Những kết quả có thể xảy ra:

- Shell login kết thúc; những chương trình con liên quan cũng có thể bị tác động.
- Một chương trình nhận `SIGHUP` rồi thoát.
- Chương trình tiếp tục chạy nhưng không còn terminal để nhập hoặc xem output.
- Tiến trình được quản lý bởi một cơ chế khác vẫn chạy nhưng không thể reconnect vào màn hình tương tác cũ.

Do đó không nên khẳng định **mọi process SSH đều chết khi ngắt mạng** hoặc **mọi process đều sống**. Kết quả phụ thuộc process group, session, tín hiệu, cách chương trình mở input/output và chính sách quản lý phiên của hệ thống.

Multiplexer giải quyết bài toán đặc thù: **tách vòng đời giao diện hiển thị khỏi vòng đời session terminal trên host**.

## 4. Server, session, window và pane trong tmux

Một mô hình tổ chức phổ biến:

~~~text
tmux server
│
├── session: dev
│   ├── window 0: editor
│   │   ├── pane 0: shell + vim
│   │   └── pane 1: shell + git status
│   └── window 1: logs
│       └── pane 0: tail -f
│
└── session: ops
    ├── window 0: monitor
    │   ├── pane 0: shell
    │   └── pane 1: shell
    └── window 1: notes
        └── pane 0: shell
~~~

| Khái niệm | Giải thích |
| --- | --- |
| **tmux server** | Process phía host quản lý các session và PTY |
| **Session** | Nhóm window gắn với một ngữ cảnh làm việc; có tên |
| **Window** | Màn hình chứa một hoặc nhiều pane; thường hiển thị trong status line |
| **Pane** | Một vùng terminal có PTY và chương trình/shell của nó |
| **Client** | Một terminal đang kết nối tới tmux server để xem/điều khiển session |

Một session có thể được gắn với nhiều client; tmux có cơ chế điều chỉnh kích thước hiển thị và attach/detach theo client. **Client biến mất không đồng nghĩa server phải biến mất**.

Lưu ý: mỗi pane có thể có **một shell/process foreground khác nhau**; một session không phải “một lệnh Bash duy nhất”.

## 5. Kiểm tra tmux đã có trong môi trường

Trên shell Unix-like:

~~~bash
command -v tmux
tmux -V
printf 'TERM=%s\n' "$TERM"
~~~

- `command -v tmux` kiểm tra tên command có thể được shell tìm thấy.
- `tmux -V` thường in phiên bản tmux.
- `TERM` chỉ kiểu terminal mà chương trình đang sử dụng để tra cứu capability; nó **không phải tên shell**.

Nếu thiếu tmux, việc cài đặt phụ thuộc distro và quyền: package manager, image/container hoặc chính sách quản trị. Không tự ý cài vào máy dùng chung.

### Kiểm tra bạn có terminal tương tác hay không

~~~bash
if [[ -t 0 && -t 1 ]]; then
  printf 'stdin/stdout gắn terminal\n'
else
  printf 'Không có terminal tương tác đầy đủ\n' >&2
fi
~~~

`-t FD` là kiểm tra file descriptor có gắn terminal. Khi chạy trong CI không có PTY, việc mở giao diện tmux tương tác có thể lỗi; script nên phân biệt **chạy lệnh nền** và **mở giao diện**.

### Khi shell không phải Bash

Các lệnh `tmux` thường là executable ngoài, nhưng ví dụ `[[ ... ]]`, `$!` và một số phần sau là Bash-specific. Trên POSIX `sh`, chọn cú pháp tương ứng.

## 6. Tạo session có tên và attach lần đầu

Chạy ở terminal Unix-like:

~~~bash
tmux new-session -s study
~~~

Lệnh tạo session tên `study` và attach giao diện hiện tại vào đó. Trong pane, bạn sẽ thấy shell thông thường:

~~~bash
pwd
printf 'Xin chào từ tmux\n'
~~~

Tên phiên mô tả **mục tiêu công việc** giúp tránh nhầm khi có nhiều session: `study`, `ops-readonly`, `feature-auth`.

### Khi tên đã tồn tại

Một session không được tạo mới lần thứ hai với cùng tên trong cùng tmux server. Kiểm tra trước:

~~~bash
tmux list-sessions
~~~

Nếu đã có `study`, hãy attach thay vì tự tạo một session mới hoặc đổi tên tùy tiện.

Trên các phiên bản tmux hỗ trợ tùy chọn `-A`:

~~~bash
tmux new-session -A -s study
~~~

nếu tên session đã tồn tại, `-A` khiến lệnh hành xử như attach; nếu chưa có, tạo session. Đây là cách thuận tiện cho reconnect có chủ đích.

## 7. Prefix key: phân biệt lệnh tmux với phím gửi vào shell

Theo cấu hình mặc định của tmux, tổ hợp **Ctrl+b** là *prefix*.

Cách đọc **Ctrl+b rồi d**:

1. Giữ Ctrl, nhấn b.
2. Thả tổ hợp.
3. Nhấn d.

Đây **không** phải nhấn đồng thời Ctrl, b và d.

| Phím sau prefix | Tác dụng mặc định |
| --- | --- |
| `d` | Detach client khỏi session |
| `c` | Tạo window mới |
| `n` / `p` | Chuyển window kế tiếp/trước |
| `w` | Danh sách window để chọn |
| `,` | Đổi tên window |
| `$` | Đổi tên session |
| `%` | Chia pane trái/phải |
| `"` | Chia pane trên/dưới |
| `o` | Chuyển pane |
| `x` | Yêu cầu xác nhận đóng pane |
| `&` | Yêu cầu xác nhận đóng window |
| `[` | Vào copy mode |
| `?` | Hiển thị danh sách key binding |

Key binding **có thể được tùy chỉnh**. Khi một hướng dẫn “Ctrl+b d” không hoạt động, kiểm tra file cấu hình và `tmux list-keys` thay vì nghĩ rằng mọi tmux đều có cấu hình giống hệt.

## 8. Detach khác exit: thao tác an toàn nhất cần nhớ

Trong session `study`, nhấn:

~~~text
Ctrl+b d
~~~

Bạn quay về terminal gọi bên ngoài tmux. Session và những pane của nó **tiếp tục tồn tại** nếu tmux server vẫn chạy.

Kiểm tra:

~~~bash
tmux list-sessions
~~~

Attach lại:

~~~bash
tmux attach-session -t study
~~~

### So sánh ba thao tác

| Thao tác | Điều gì xảy ra? |
| --- | --- |
| **Detach** `Ctrl+b d` | Ngắt một client khỏi tmux; session còn |
| **Exit** trong pane shell | Shell/process của pane kết thúc; pane có thể đóng |
| **Kill session** | Đóng session và làm gián đoạn các pane/process liên quan |

**Không nhập `exit` vào tất cả pane khi mục tiêu là giữ phiên.** `exit` có thể khiến window/pane bị đóng; nếu hết window, session có thể kết thúc. Với việc tạm rời máy, **detach** phù hợp hơn.

## 9. Tạo session không attach ngay

Để tạo session nhưng vẫn ở shell hiện tại:

~~~bash
tmux new-session -d -s work
~~~

`-d` tạo session trong trạng thái detached. Sau đó:

~~~bash
tmux list-sessions
tmux attach-session -t work
~~~

Mẫu này hữu ích khi chuẩn bị một session từ script mà chưa cần tương tác ngay. Nhưng tạo session **không đồng nghĩa chạy công việc nghiệp vụ**; session mới có thể chỉ có một shell đang đợi lệnh.

### Thêm window bằng lệnh ngoài tmux

~~~bash
tmux new-window -t work -n logs
~~~

Lệnh yêu cầu tạo window tên `logs` trong session `work`. Nếu session không tồn tại, lệnh không nên được coi là thành công; trong script cần kiểm tra status:

~~~bash
if tmux new-window -t work -n logs; then
  printf 'Đã tạo window logs\n'
else
  rc=$?
  printf 'Không tạo được window: %s\n' "$rc" >&2
fi
~~~

## 10. Liệt kê và nhận diện đúng session

~~~bash
tmux list-sessions
tmux ls
~~~

Hai lệnh trên thường tương đương về mục đích liệt kê session ở **tmux server được chọn**.

Chọn session:

~~~bash
tmux attach -t work
~~~

Khi có nhiều session, đừng đoán tên hoặc chỉ dựa vào vị trí trong danh sách. Dùng tên nhất quán và kiểm tra người dùng/host trước khi thao tác.

### Liệt kê window và pane

~~~bash
tmux list-windows -t work
tmux list-panes -t work -F '#{pane_id} #{pane_current_command}'
~~~

`-F` định dạng đầu ra bằng tmux format variables; `pane_current_command` có thể là tên command của pane, **không phải bằng chứng kết quả nghiệp vụ** của một chương trình đã chạy trước đó.

Hiển thị tên session ngay trong tmux:

~~~bash
tmux display-message -p '#{session_name}'
~~~

### Đặt tên rõ để tránh thao tác nhầm

Thay vì `test` hoặc `1` dùng chung, đặt tên thể hiện công việc, ví dụ `deploy-review`, `log-investigation`; không đưa password/token vào tên session vì tên có thể hiện trong lệnh/liệt kê/log.

## 11. Attach từ client khác và tính năng detach client cũ

Nếu một tmux session đang được attach từ terminal cũ, một client khác có thể kết nối tới **cùng session** theo policy tmux. Mặc định có thể có nhiều client cùng xem/điều khiển.

Khi muốn **chuyển quyền giao diện** từ terminal cũ sang terminal mới:

~~~bash
tmux attach-session -d -t work
~~~

Tùy chọn `-d` yêu cầu detach các client khác khỏi session đích, sau đó attach client hiện tại. Nó **không giết session** và không đồng nghĩa dừng process trong pane.

### Vì sao không lạm dụng `-d`?

Nếu hai người hợp tác theo một session hoặc bạn đang dùng hai terminal song song, `-d` sẽ ngắt giao diện của client còn lại. Trên máy dùng chung, hãy xác định đó là session của mình và có quyền thao tác trước khi chuyển client.

### Một session nhiều client có nghĩa gì?

Nhiều client có thể cùng nhìn thấy shell/input của pane; **việc nhập lệnh từ client này cũng ảnh hưởng client khác**. Đừng dùng một session chung để người ít tin cậy vừa quan sát vừa có khả năng nhập lệnh vào shell có quyền cao.

## 12. Window: tách ngữ cảnh mà không mở thêm SSH

Trong một session, nhấn:

~~~text
Ctrl+b c
~~~

để tạo window mới. Mỗi window có thể chứa shell/công việc riêng:

~~~text
window 0: editor
window 1: logs
window 2: git
window 3: monitor
~~~

Chuyển window:

~~~text
Ctrl+b n       window kế tiếp
Ctrl+b p       window trước
Ctrl+b w       chọn trong danh sách
Ctrl+b ,       đổi tên window
~~~

Từ shell ngoài tmux cũng có thể:

~~~bash
tmux new-window -t work -n review
tmux list-windows -t work
~~~

### Window khác workspace của terminal emulator

Tab của Windows Terminal/iTerm2 thường do **máy client** quản lý. Window của tmux thuộc **server-side session**, vì vậy khi bạn attach từ client khác vẫn có thể thấy lại bố cục window của tmux.

## 13. Pane: chia một window thành nhiều vùng terminal

Trong tmux mặc định:

~~~text
Ctrl+b %       Chia trái/phải
Ctrl+b "       Chia trên/dưới
Ctrl+b o       Chuyển pane
Ctrl+b x       Đóng pane (cần xác nhận)
~~~

Một bố cục hữu ích:

~~~text
┌─────────────────────┬─────────────────────┐
│ editor / config     │ tail -f app.log     │
│                     │                     │
├─────────────────────┴─────────────────────┤
│ shell: grep, git, build log               │
└───────────────────────────────────────────┘
~~~

Để chia theo command:

~~~bash
tmux split-window -h -t work
tmux split-window -v -t work
~~~

`-h` và `-v` điều khiển hướng chia theo cú pháp tmux. Khi script tạo nhiều pane, cần xác định rõ **target window/pane**; nếu không, có thể chia nhầm pane đang được chọn.

### Pane không tự là sandbox

Một pane có PTY và shell/process riêng nhưng thường chạy dưới **cùng tài khoản user của host**. Đừng coi pane khác như ranh giới bảo mật: lệnh ở pane A và pane B có thể đọc/sửa cùng file và dùng chung quyền.

## 14. Đóng pane/window/session một cách có chủ đích

Những mức độ khác nhau:

| Mục đích | Thao tác |
| --- | --- |
| Rời giao diện, giữ tất cả pane | `Ctrl+b d` |
| Kết thúc một shell trong pane | `exit` trong chính pane |
| Đóng pane sau xác nhận | `Ctrl+b x` |
| Đóng window sau xác nhận | `Ctrl+b &` |
| Dừng một session có tên | `tmux kill-session -t study` |
| Dừng toàn bộ tmux server được chọn | `tmux kill-server` — **rủi ro cao** |

**`tmux kill-server` có thể ảnh hưởng mọi session của server đó**. Không sử dụng để “thoát khỏi tmux” khi chỉ muốn detach. Trong script quản trị, không chạy kill-session nếu chưa biết rõ session/pane nào đang giữ công việc cần bảo toàn.

### Quan sát trước khi xóa session

~~~bash
tmux list-sessions
tmux list-windows -t study
~~~

Nếu session thuộc tác vụ quan trọng, kiểm tra từng pane và kết quả trước khi đóng. Việc xóa session có thể khiến PTY bị ngắt và process đang chạy bị tác động theo cách khác nhau.

## 15. Một workflow pane hữu ích cho công việc dài

Một cách tổ chức session `investigate`:

~~~text
session: investigate
├── window 0 "triage"
│   ├── pane 0: shell kiểm tra thông tin
│   └── pane 1: theo dõi log
├── window 1 "code"
│   └── pane 0: editor
└── window 2 "tests"
    └── pane 0: chạy kiểm thử
~~~

Bạn có thể tạo session và các window trước:

~~~bash
tmux new-session -d -s investigate -n triage
tmux new-window -t investigate -n code
tmux new-window -t investigate -n tests
tmux attach-session -t investigate
~~~

Sau đó dùng key binding để chia pane theo nhu cầu. Cách này tránh tạo một SSH connection mới cho mỗi terminal; nhưng **mọi shell trong session vẫn cùng host/user** và có thể dùng chung filesystem.

### Quy ước đặt tên

- Session theo **mục tiêu công việc**: `investigate`, `training`.
- Window theo **loại tác vụ**: `logs`, `editor`, `tests`.
- Pane theo **một luồng làm việc đang thực hiện**.
- Tạo session mới khi cần tách quyền thao tác/bối cảnh cho công việc khác; tuy nhiên tên mới **không cấp isolation bảo mật**.

Đừng tạo thêm hàng chục pane rồi bỏ quên chúng: các shell/process vẫn tiêu thụ tài nguyên và có thể giữ file handle hoặc kết nối.

## 16. Kết nối lại sau khi SSH mất: quy trình từng bước

Giả sử tmux server đang ở máy `server.example` dưới tài khoản `alice`.

Lần đầu:

~~~bash
ssh alice@server.example
tmux new-session -s work
~~~

Làm việc trong tmux, sau đó ngắt mạng hoặc đóng máy. Khi quay lại:

~~~bash
ssh alice@server.example
tmux list-sessions
tmux attach-session -t work
~~~

Nếu chưa chắc session đã có và tmux version hỗ trợ:

~~~bash
tmux new-session -A -s work
~~~

### Điều gì được giữ lại?

Nếu **host và tmux server vẫn sống**:

- Các window và pane đã tạo.
- Shell/process còn hoạt động trong mỗi pane.
- Nội dung terminal/scrollback còn trong giới hạn history.
- Layout và tên session.

Những thứ **không tự được bảo đảm**:

- Mọi command đang chạy còn sống sau reboot.
- Dữ liệu chưa ghi trên đĩa được khôi phục.
- Các kết nối mạng do một chương trình bên trong pane sử dụng vẫn hợp lệ.
- Chương trình đã hoàn tất sẽ để lại mã thoát có thể truy xuất tự động.
- Tài khoản còn quyền truy cập host hoặc tmux server sau khi policy thay đổi.

### Không attach được?

Kiểm tra **đúng host, user, socket/server và session** trước khi kết luận dữ liệu mất. Một phiên được tạo ở máy A hoặc tài khoản root không xuất hiện khi bạn chạy `tmux ls` ở máy B bằng tài khoản khác.

## 17. Attach trực tiếp trong một lệnh SSH

Bạn có thể yêu cầu SSH cấp terminal và chạy tmux ngay sau kết nối:

~~~bash
ssh -t alice@server.example 'tmux new-session -A -s work'
~~~

`-t` yêu cầu pseudo-terminal cho command remote. Nếu không cấp PTY, tmux interactive attach có thể báo lỗi vì **không có terminal** để hiển thị.

Đây là một ví dụ cho host/user giả định; SSH public key, host fingerprint và network policy vẫn cần được cấu hình an toàn.

### Cẩn thận với quoting

Có **hai shell** có thể tham gia parse:

1. Shell cục bộ đọc câu lệnh `ssh ...`.
2. Shell phía remote nhận chuỗi command và khởi chạy `tmux`.

Trong ví dụ, nháy đơn bảo vệ chuỗi remote khỏi việc shell cục bộ mở rộng biến. Với command phức tạp, đừng ghép dữ liệu không tin cậy thành một remote command string; ưu tiên script trên host, tham số có hợp đồng rõ và cơ chế truyền dữ liệu an toàn.

### Reconnect không thay thế authentication

Một session tmux vẫn có thể tồn tại khi SSH certificate/key hoặc tài khoản không còn được phép đăng nhập. **Duy trì phiên terminal và cấp quyền truy cập là hai bài toán khác nhau**.

## 18. SSH keepalive, reconnect và multiplexer

Một cấu hình SSH client có thể dùng:

~~~bash
ssh -o ServerAliveInterval=30 -o ServerAliveCountMax=3 alice@server.example
~~~

Ý tưởng:

- Client gửi các kiểm tra giữ/giám sát kết nối theo cơ chế SSH.
- Sau một số lần server không phản hồi, client có thể **phát hiện kết nối chết** nhanh hơn.
- Cấu hình không biến một SSH connection bị đứt thành kết nối không bao giờ mất.

| Cơ chế | Điều nó giải quyết | Điều nó không giải quyết |
| --- | --- | --- |
| SSH keepalive | Phát hiện/giữ kết nối khi phù hợp | Không khôi phục PTY đã mất một cách tự động |
| tmux | Giữ phiên terminal trên remote host, attach lại | Không cứu process sau reboot |
| mosh | Tăng khả năng roaming của phiên tương tác trên môi trường hỗ trợ | Không thay scheduler và không thay tmux session management |
| Scheduler/service | Quản lý công việc lâu dài, restart/log | Không cung cấp toàn bộ UI editor/terminal như tmux |

**Kết hợp hay gặp:** SSH vào host → attach tmux. SSH/mosh xử lý transport, tmux xử lý **session terminal**.

## 19. Scrollback và copy mode

Màn hình terminal emulator trên laptop có scrollback riêng, còn tmux lưu **pane history** trên server theo giới hạn đã cấu hình.

Trong tmux:

~~~text
Ctrl+b [
~~~

vào **copy mode**. Bạn có thể dùng phím di chuyển/PageUp theo key mode, chọn và sao chép text trong bộ đệm tmux nếu binding hỗ trợ. Thường nhấn `q` để thoát copy mode.

### Bật history có giới hạn

Trong `~/.tmux.conf`:

~~~tmux
set -g history-limit 10000
~~~

Nội dung này yêu cầu giới hạn history theo dòng cho các pane áp dụng theo cơ chế tmux, nhưng **không có nghĩa luôn giữ được mọi byte của output**. Các chương trình full-screen, alternate screen, escape/control sequences và giới hạn memory có thể ảnh hưởng khả năng xem lại.

### Điều gì xảy ra khi output rất lớn?

- Bộ đệm có giới hạn; dữ liệu cũ có thể bị đẩy ra.
- Một số chương trình TUI vẽ lại màn hình thay vì in một log tuyến tính.
- Tăng history-limit tiêu tốn nhiều tài nguyên hơn.
- Không nên dùng scrollback như kho lưu audit lâu dài.

Nếu cần chứng cứ lâu dài, hãy **ghi log có kiểm soát từ ứng dụng/command**, thay vì chỉ dựa vào copy mode.

## 20. Lưu một phần nội dung pane để chẩn đoán

Từ shell có tmux client/server phù hợp, có thể yêu cầu:

~~~bash
tmux capture-pane -p -S -100 -t work > './work-pane-capture.txt'
~~~

Ý tưởng:

- `capture-pane` lấy nội dung hiện tại/history của pane được chọn.
- `-S -100` chọn vùng bắt đầu tương đối trong lịch sử theo cú pháp tmux.
- `-p` in nội dung được capture ra stdout.
- Redirection `>` ghi vào tệp trong working directory của shell đang chạy lệnh.

Lệnh này có thể **ghi đè file có sẵn**. Chỉ dùng tệp kiểm thử/đường dẫn đã chọn; nội dung capture có thể chứa command, token, đường dẫn nội bộ, thông tin riêng tư và text escape.

### Hạn chế của capture

- Không đảm bảo lấy mọi dòng từng in kể từ khi session bắt đầu.
- Không tự có exit status của các command trước đó.
- Có thể chứa nội dung màn hình đang được TUI vẽ, không phải dữ liệu log gốc.
- Nếu cần dữ liệu máy đọc, tốt hơn ghi output của **ứng dụng thật** ra file/log định dạng có cấu trúc.

### Không capture vào thư mục công khai

Đặt quyền phù hợp; tránh đưa capture lên public paste/chat hoặc CI artifacts khi chưa rà soát thông tin nhạy cảm.

## 21. Scrollback khác dữ liệu stdout và log ứng dụng

Một ví dụ:

~~~bash
my-command > './out.log' 2> './err.log'
rc=$?
printf 'command rc=%s\n' "$rc"
~~~

Dù câu lệnh này được chạy trong pane tmux, các nguyên tắc shell vẫn giữ nguyên:

- `stdout` và `stderr` là luồng của **command**.
- Redirection quyết định nơi chúng được ghi.
- `$?` sau command phản ánh status của command/pipeline theo ngữ nghĩa Bash.
- tmux chỉ cung cấp PTY/giao diện, **không tự biến output thành log file**.
- Session còn tồn tại không chứng minh `my-command` đã thành công.

### Không biến tmux thành “giải pháp lưu log”

Nếu cần audit, timestamp, retention, rotation hoặc parse JSON, dùng hệ logging/job phù hợp. Pane history chỉ là **một góc nhìn tương tác**.

### Luồng output qua PTY có thể khác pipe

Một số chương trình phát hiện stdout gắn TTY và tự đổi hành vi:

- Bật màu/escape codes.
- Hiển thị progress bar hoặc cursor control.
- Buffer output khác.
- Mở giao diện full-screen.
- Yêu cầu người dùng nhập.

Vì vậy câu lệnh chạy trong tmux pane có thể có output khác khi chạy trong CI với stdout được redirect sang file. Đừng dùng snapshot terminal làm nguồn sự thật cho automation.

## 22. Cấu hình `~/.tmux.conf` tối giản

Tệp cấu hình thường dùng cho user hiện tại:

~~~tmux
# ~/.tmux.conf — ví dụ tối thiểu
set -g mouse on
set -g history-limit 10000
setw -g mode-keys vi
~~~

Ý nghĩa:

- `mouse on` bật các tương tác chuột được tmux hỗ trợ nếu terminal phía client tương thích.
- `history-limit` đặt giới hạn scrollback theo dòng.
- `mode-keys vi` sử dụng bộ key binding kiểu vi trong các mode phù hợp.

Không cần chỉnh hàng chục option mới dùng được tmux. Cấu hình tối giản giúp giảm xung đột key, đặc biệt khi dùng SSH hoặc nhiều terminal emulator khác nhau.

### Nạp lại cấu hình

Trong một shell có thể truy cập tmux server:

~~~bash
tmux source-file "$HOME/.tmux.conf"
~~~

Cần lưu ý:

- Một số option áp dụng ngay, một số ảnh hưởng pane/window tạo sau.
- `source-file` **thực thi các lệnh cấu hình tmux**, vì vậy chỉ đọc/nạp file tin cậy.
- Nếu option không được version tmux hỗ trợ, lệnh có thể báo lỗi.
- Mọi thay đổi nên có đường hoàn tác; đừng sửa cấu hình user của người khác.

## 23. `TERM`, terminal capabilities và Unicode

Trong pane tmux:

~~~bash
printf 'TERM=%s\n' "$TERM"
printf 'LANG=%s\n' "${LANG-}"
~~~

`TERM` thường biểu thị khả năng terminal mà ứng dụng cần dựa vào. Khi vào tmux, giá trị có thể chuyển sang kiểu như `screen`, `screen-256color` hoặc `tmux-256color` theo cấu hình/phiên bản.

### Lỗi thường gặp

- Trình soạn thảo mất màu hoặc hiển thị màu sai.
- Phím Home/End/arrow không được nhận như dự kiến.
- Ký tự Unicode bị lỗi/ô vuông.
- Full-screen TUI có layout không khớp.
- `'unknown terminal type'` do terminfo chưa có.

### Cách tiếp cận đúng

1. Xác định terminal emulator và phiên tmux thực tế.
2. Kiểm tra `TERM` **bên ngoài** và **bên trong** tmux.
3. Kiểm tra entry terminfo (nếu có `infocmp` hoặc `tput`).
4. Dùng một giá trị TERM mà **các chương trình ở phía host thực sự biết**.
5. Không tự đặt `TERM=xterm-256color` bên trong tmux một cách mù quáng để “sửa màu”.
6. Cân nhắc UTF-8 locale, font và khả năng emoji/cell width của cả client lẫn ứng dụng.

`tmux-256color` có ích khi terminfo tương ứng được cài đúng. Nếu môi trường remote cũ không biết tên này, chương trình có thể báo lỗi; cần chọn cấu hình tương thích thay vì thay TERM tùy tiện.

## 24. Resize terminal và chia màn hình

Khi kéo thay đổi kích thước cửa sổ terminal emulator, client báo thông tin kích thước; tmux điều chỉnh vùng hiển thị/pane theo cơ chế của nó. Các ứng dụng trong PTY có thể nhận thay đổi kích thước terminal, thường liên quan `SIGWINCH` trên Unix.

Trong một pane:

~~~bash
stty size
~~~

thường hiển thị số hàng và cột của terminal khi stdin gắn TTY. Nếu không có terminal phù hợp, lệnh có thể báo lỗi.

### Nhiều client với kích thước khác nhau

Khi nhiều client attach cùng session, layout/size hiển thị có thể phụ thuộc cơ chế tmux và các option window-size/client-size của phiên bản đang chạy.

Không giả định một session attach từ màn hình laptop 80 cột sẽ hiển thị giống hệt khi attach từ màn hình ultrawide. Các TUI/full-screen chương trình cần phản ứng với resize hoặc được kiểm thử trong giới hạn kích thước cần hỗ trợ.

## 25. Chuột, copy/paste và clipboard hệ điều hành

Khi bật:

~~~tmux
set -g mouse on
~~~

tmux có thể xử lý click chọn pane, resize và cuộn theo terminal client. Tuy nhiên:

- Terminal emulator, tmux, Vim và ứng dụng khác có thể **cùng muốn nhận sự kiện chuột**.
- Copy bằng chuột của terminal emulator khác copy mode/buffer của tmux.
- Clipboard trên remote host khác clipboard trên laptop client.
- OSC 52 và các cơ chế đồng bộ clipboard có **giới hạn hỗ trợ và tác động bảo mật**.

Nếu việc chọn text bị sai, kiểm tra **mouse mode** ở từng lớp; không thay đổi biến/cấu hình ngẫu nhiên.

### Dữ liệu nhạy cảm trong clipboard

Đừng tự động đồng bộ password, private key hoặc token từ remote session vào clipboard client khi chưa biết chính sách bảo mật. Các đoạn scrollback và tmux buffer có thể còn tồn tại sau khi bạn rời màn hình.

## 26. Phím tắt xung đột và tmux lồng nhau

Một người dùng có thể SSH từ máy A vào máy B rồi vào tmux của B, hoặc bắt đầu tmux trong một pane đã có tmux.

### Dấu hiệu đang ở trong tmux

~~~bash
printf 'TMUX=%s\n' "${TMUX-}"
~~~

`TMUX` thường được tmux đặt trong environment của pane. Nhưng nó **không phải chứng cứ xác thực tuyệt đối**: biến môi trường có thể bị kế thừa hoặc sửa thủ công.

### Nested tmux

Khi có hai multiplexer dùng cùng prefix, tổ hợp có thể đến lớp ngoài thay vì lớp trong. Với cấu hình tmux mặc định, prefix được gửi qua một cấp bằng binding **Ctrl+b rồi Ctrl+b**; lớp trong sau đó có thể nhận prefix và phím tác vụ kế tiếp.

Tuy nhiên hành vi phụ thuộc key binding đã tùy chỉnh. Cách đơn giản thường là **không tạo tmux lồng nhau nếu không có nhu cầu rõ**: attach session có sẵn, đổi window/pane hoặc đặt prefix khác nếu thực sự cần.

### Xung đột với ứng dụng

Nhiều terminal app có tổ hợp Ctrl+b riêng. Nếu tmux giữ phím làm prefix, ứng dụng không nhận cùng tổ hợp theo cách trực tiếp. Chọn key binding có chủ đích và ghi tài liệu cho nhóm, không chỉ đổi prefix rồi để những lệnh khác trở nên khó thao tác.

## 27. Môi trường và `PATH` của tmux server

Một chi tiết dễ gây nhầm: **tmux server có vòng đời lâu hơn shell SSH vừa attach**. Nó có thể giữ environment từ thời điểm server/session được tạo, trong khi SSH login mới có `PATH`, `LANG` hoặc biến khác đã thay đổi.

Vì vậy, sau reconnect bạn có thể thấy:

~~~bash
printf 'PATH=%s\n' "$PATH"
printf 'LANG=%s\n' "${LANG-}"
~~~

khác giữa một pane cũ và shell mới ngoài tmux.

### Kiểm tra environment phía tmux

~~~bash
tmux show-environment -g
~~~

Lệnh liệt kê **global environment của tmux server** theo cơ chế tmux; không nhất thiết giống toàn bộ environment hiện thời của một tiến trình đã chạy lâu trong pane.

Cần phân biệt ba lớp:

1. Environment của SSH/login shell hiện tại.
2. Environment mà tmux server/session dùng khi tạo pane/window mới.
3. Environment thực tế của **process đã tồn tại trong pane cũ**.

### Đừng sửa PATH để “chữa” mọi lỗi

Nếu lệnh mới không tìm thấy binary, kiểm tra `command -v`, `type -a`, file startup, interpreter và nơi process được tạo. Không âm thầm thêm thư mục không tin cậy vào đầu PATH hoặc mở session mới với quyền cao hơn.

## 28. Đang ở tmux không có nghĩa công việc còn chạy

Một session tmux có thể còn nguyên trong khi chương trình kiểm thử đã kết thúc hàng giờ trước.

Ví dụ, trong pane:

~~~bash
./run-checks.sh
rc=$?
printf 'checks exit=%s\n' "$rc"
~~~

Sau khi command xong, pane trở lại shell prompt. Session vẫn tồn tại, nhưng status **không được tmux tự lưu thành “job đã thành công”** để script khác truy vấn.

### Vì sao `tmux list-sessions` không đủ cho CI?

Nó chỉ cho biết thông tin session. Nó không chứng minh:

- `run-checks.sh` từng được chạy.
- Test đã xong.
- Exit status bằng 0.
- Dữ liệu đã được ghi/commit đầy đủ.
- Có bản ghi kết quả bền vững.

Khi dùng tmux để quan sát một job dài, vẫn nên có **log, file trạng thái và kiểm tra lỗi** của chính job. Nếu job là thành phần CI tự động, cân nhắc runner hoặc service manager thay tmux.

## 29. Giữ phiên qua rớt SSH không đồng nghĩa qua reboot

Nếu host restart:

- Process tmux server trên host thường bị kết thúc.
- Pane PTY và shell/process tương ứng không tự sống qua reboot.
- Các kết nối client cũ mất.
- Tên session cũ không chắc có trong một server mới.

Một số công cụ cấu hình có thể **khôi phục layout hoặc lịch sử command** từ tệp sau khi reboot, nhưng đó là **tái tạo phiên**, không phải giữ nguyên tiến trình/memory/TTY sống qua reboot.

### Khi cần công việc chạy bền vững

Dùng hệ có lifecycle/persistent state phù hợp:

- Windows Task Scheduler cho các tác vụ Windows.
- `systemd` service/user service, cron hoặc scheduler được quản trị trên Unix-like.
- CI runner/job orchestrator cho pipeline build/test.
- Queue worker/service cho công việc có retry, idempotency, logging và restart.
- Database/checkpoint cho dữ liệu phải khôi phục được.

Multiplexer được thiết kế chủ yếu cho **trải nghiệm phiên terminal tương tác**.

## 30. GNU Screen: một lựa chọn multiplexer lâu đời

**GNU Screen** cũng quản lý nhiều phiên terminal trên máy chủ và cho phép detach/reattach. Nó hữu ích khi đã được cài trên một hệ thống hoặc môi trường vận hành quy định dùng Screen thay vì tmux.

Kiểm tra:

~~~bash
command -v screen
screen --version
~~~

Tạo session tên `work`:

~~~bash
screen -S work
~~~

Các thao tác cơ bản:

| Nhu cầu | GNU Screen mặc định |
| --- | --- |
| Prefix | **Ctrl+a** |
| Detach | **Ctrl+a rồi d** |
| Tạo window | **Ctrl+a rồi c** |
| Chuyển window | **Ctrl+a rồi n** hoặc **Ctrl+a rồi p** |
| Liệt kê session | `screen -ls` |
| Reattach | `screen -r work` |
| Detach client ở nơi khác và reattach | `screen -D -r work` |

### Đọc đúng phím

**Ctrl+a rồi d**: nhấn Ctrl+a, thả ra, nhấn d. Nó không phải lệnh `Ctrl+d`; `Ctrl+d` thường là EOF cho shell đang đọc input và có thể khiến shell kết thúc nếu đang ở prompt.

### Screen khác tmux thế nào?

Cả hai đều duy trì server-side interactive sessions. Nhưng:

- Keybindings mặc định khác.
- Cú pháp, cấu hình, cách quản lý window/pane và scripting API khác.
- Khả năng điều khiển layout, status line, clipboard và terminal integration tùy phiên bản.
- Một hướng dẫn `Ctrl+b d` dành cho tmux **không chạy tương tự** trong GNU Screen.

Nếu host đã có Screen hoạt động ổn định, không nhất thiết phải thay bằng tmux; hãy ưu tiên công cụ mà nhóm có thể quản trị và kiểm tra.

## 31. Byobu: lớp giao diện tiện lợi trên multiplexer

**Byobu** thường đóng vai trò **frontend/configuration tiện dụng** xây trên tmux hoặc GNU Screen, với status, keybindings và lối tổ chức phiên dễ dùng theo cấu hình.

Những điều cần phân biệt:

- Byobu **không tự là một OS process supervisor bảo đảm sống qua reboot**.
- Nó phụ thuộc backend tmux/Screen và cấu hình hệ thống.
- Phím thao tác có thể khác cấu hình mặc định của tmux do Byobu định nghĩa.
- Chuyển từ tmux sang Byobu không giải quyết các vấn đề mã thoát, permission hay cleanup của chương trình bên trong.

Nếu bạn đang dùng Byobu, hãy xác định backend và keybindings thực tế trước khi làm theo một bảng phím của tmux thuần.

## 32. Mosh: kết nối roaming khác multiplexer

**Mosh (Mobile Shell)** hướng tới các kết nối terminal qua mạng không ổn định, có khả năng hỗ trợ đổi IP/roaming theo mô hình transport riêng. Nó có thể cải thiện trải nghiệm khi di chuyển giữa Wi-Fi và mạng di động, nhưng cần server/client phù hợp và **network policy cho traffic của Mosh**, không chỉ SSH thông thường.

### Ghép Mosh và tmux

Một mô hình có thể là:

~~~text
Laptop terminal emulator
      │
      ▼
Mosh transport session
      │
      ▼
Remote shell → tmux client → tmux server → panes
~~~

Mosh và tmux giải quyết **hai lớp khác nhau**:

- Mosh: duy trì trải nghiệm transport khi đường mạng thay đổi theo cơ chế của nó.
- tmux: duy trì **session/window/pane** trên remote host, cho client khác attach.

**Không mặc định Mosh đã được cài hoặc cổng mạng được mở**, và không coi nó là hệ thống scheduling/job persistence. Khi host reboot, mosh/tmux process vẫn có thể mất như bình thường.

## 33. `nohup`, `disown` và background jobs không phải multiplexer

Trong Bash:

~~~bash
./long-task.sh &
pid=$!
~~~

Dấu `&` chạy command ở background theo cơ chế job control/shell. Nó **không** tạo một giao diện terminal có thể attach lại như tmux.

### `nohup`

~~~bash
nohup ./long-task.sh > './long-task.log' 2>&1 < /dev/null &
pid=$!
printf 'Started PID=%s\n' "$pid"
~~~

Ý nghĩa:

- `nohup` yêu cầu lệnh chạy với `SIGHUP` bị bỏ qua theo cơ chế utility.
- Stdout/stderr được chuyển vào log đã chỉ định.
- Stdin được chuyển khỏi terminal để lệnh không chờ input từ terminal bị đóng.
- `$!` lưu PID của background command theo quy tắc shell trong trường hợp đơn giản.

**Giới hạn:** `nohup` không cung cấp terminal UI để reconnect, không bảo đảm thoát khỏi mọi chính sách kill user session, không tự restart sau reboot và không quản lý retry/child tree.

### `disown` trong Bash

~~~bash
sleep 30 &
pid=$!

disown "$pid"
~~~

Trong Bash, `disown` thay đổi cách shell quản lý job trong job table theo cú pháp của Bash. Những option như `-h` có ngữ nghĩa liên quan SIGHUP; hành vi cần xét đúng phiên và shell.

**Không coi `disown` là một service manager**: không có health check, restart, output capture và persistent scheduling tự động.

### `setsid`

Một số Linux cung cấp utility `setsid` để chạy command trong session hệ điều hành mới. Đây không phải cơ chế UI attach/detach, và nó không giải quyết output, logging, reboot persistence hay process supervision. Không mặc định tiện ích này có trên mọi Unix/macOS.

## 34. Bảng quyết định: tmux, nohup, service hay scheduler?

| Nhu cầu thực tế | Lựa chọn nên xét | Lý do |
| --- | --- | --- |
| SSH vào host và tiếp tục editor sau mất mạng | `tmux`/GNU Screen | Có giao diện terminal attach lại |
| Quan sát nhiều shell/log trong một phiên | `tmux` pane/window | Layout và copy mode |
| Một lệnh nền đơn giản, không cần tương tác | `nohup` + redirect, khi policy cho phép | Không cần PTY |
| Script shell đang chạy cần chờ/thu status child | Bash `&` + `wait` | Quản lý vòng đời child |
| Công việc phải chạy lại sau reboot | Service/scheduler | Có restart, lifecycle |
| Việc định kỳ hàng đêm | Cron/systemd timer/Task Scheduler | Lịch và giám sát |
| Nhiều task có retry/queue | Worker service/job orchestrator | Persistent state và điều phối |
| Kết nối đổi mạng liên tục | Mosh (nếu hạ tầng hỗ trợ) | Tăng tính chịu đựng transport |
| Chạy PowerShell nền và nhận output object | PowerShell Job | Quản lý job/output theo PowerShell |
| Mở nhiều tab trên máy Windows | Windows Terminal | Giao diện terminal local |

Điểm cần hỏi: **Bạn cần giữ lại màn hình tương tác hay giữ lại kết quả công việc?** Nếu chỉ cần kết quả tin cậy của một lệnh chạy theo lịch, multiplexer không phải lựa chọn chính.

## 35. PowerShell Job và runspace khác tmux

PowerShell có những lệnh như:

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    [pscustomobject]@{ Ok = $true; Value = 42 }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job
Remove-Job -Job $job
~~~

**PowerShell Job** là abstraction quản lý công việc bất đồng bộ cùng output/error, không phải một multiplexer cho nhiều terminal interactive panes.

| Cơ chế | Lợi ích | Không có mặc định |
| --- | --- | --- |
| tmux | Giữ session/panes của terminal Unix-like | Kết quả typed PowerShell job/object |
| `Start-Job` | Background PowerShell, nhận output qua `Receive-Job` | Giao diện TUI/PTY attach lại |
| `Start-ThreadJob` | Tác vụ trong runspace/thread cùng process | Multiplexer GUI và cách ly process đầy đủ |
| `ForEach-Object -Parallel` | Concurrency cho nhiều phần tử trong PowerShell 7+ | Persistent interactive session |
| `Start-Process` | Tạo OS process, có process handle | Job buffer/cửa sổ terminal attach lại |

**Cả PowerShell Job lẫn tmux không tự bảo đảm sống qua reboot.** Nếu script PowerShell cần chạy lâu hơn login/session, dùng một scheduler/service phù hợp trên host thay vì giữ một cửa sổ terminal mở.

### Mã thoát và trạng thái

Trong tmux, lệnh Bash trong pane vẫn dùng `$?`/`wait`. Trong PowerShell job, caller dùng `Receive-Job` và cần kiểm tra object/status, đặc biệt native executable `$LASTEXITCODE` **ở trong ngữ cảnh job**. Đừng coi session/job còn tồn tại là bằng chứng nghiệp vụ đã thành công.

## 36. Windows Terminal có tabs/panes, nhưng không phải tmux server

**Windows Terminal** là một **terminal emulator** có tab, pane và hỗ trợ nhiều profile như PowerShell, Command Prompt, WSL. Nó giúp tổ chức UI cục bộ, nhưng **không phải tmux session daemon trên máy Linux từ xa**.

Ví dụ:

~~~text
Windows Terminal trên laptop
├── Tab PowerShell 7
├── Tab WSL Bash
└── Tab SSH remote
    └── tmux client kết nối tmux server trên remote host
~~~

Nếu đóng Windows Terminal:

- Tab và pane UI local biến mất theo cơ chế ứng dụng/OS.
- Process local gắn terminal có thể bị ảnh hưởng.
- tmux server **trên remote host** có thể vẫn sống và cho reconnect.
- Windows Terminal không tự tái tạo phiên interactive PTY phía remote nếu không có một multiplexer/service bên đó.

Các terminal emulator khác như iTerm2, GNOME Terminal hay VS Code integrated terminal cũng không nên được coi là thay thế đầy đủ cho tmux server.

## 37. WSL, PowerShell và SSH: chọn nơi đặt tmux

Trong Windows Subsystem for Linux (WSL), bạn có môi trường Linux userland nơi tmux có thể được cài và chạy theo khả năng distro/WSL.

Ví dụ ý tưởng:

~~~text
Windows Terminal
    │
    └── WSL Bash
         └── tmux server trong WSL
              ├── pane: Bash
              └── pane: editor
~~~

**tmux trong WSL sống trong môi trường WSL**, không tự là một Windows service bền vững. Nếu WSL instance bị shutdown, restart hoặc Windows reboot, tmux process có thể mất.

### Khi SSH tới một Linux server khác

Nếu mục tiêu giữ phiên **trên remote server**, nên chạy tmux **ở chính remote server**:

~~~text
Windows Terminal → WSL/PowerShell SSH client → remote Linux tmux
~~~

Nếu chỉ chạy tmux local trong WSL rồi SSH từ một pane tới remote host, việc giữ phiên tmux local **không tự giữ được SSH PTY remote** sau một network disconnect. Khi remote side cần session persistence, phải có multiplexer/supervisor phía remote phù hợp.

### PowerShell không chạy `tmux` kiểu module

Trên Windows native, `tmux` không phải cmdlet PowerShell tiêu chuẩn. Nếu có tool tmux qua WSL/SSH hoặc port được cài, hãy xác định **host nào thật sự chạy tmux server** và terminal phía nào đang attach. Không ghép cú pháp Bash và PowerShell vào cùng script mà không xác định interpreter.

## 38. Bảo mật tmux socket và quyền điều khiển session

tmux client giao tiếp với tmux server qua **socket** (thường Unix-domain socket trên hệ Unix-like). Đường dẫn mặc định thường thuộc một vùng tạm riêng theo user, ví dụ có cấu trúc liên quan UID; nhưng không nên mặc định một path cố định trên mọi hệ điều hành/version.

### Vì sao socket nhạy cảm?

Ai có thể kết nối và được tmux chấp nhận điều khiển session có thể:

- Quan sát nội dung terminal/scrollback.
- Gửi phím và command vào shell đang mở.
- Tác động lên process/job đang chạy.
- Tạo window/pane hoặc thay đổi session.
- Thu được dữ liệu nhạy cảm đã in trên màn hình.

**Socket của multiplexer không chỉ chứa “trạng thái hiển thị”**; nó có thể trở thành đường điều khiển shell có quyền của user đó.

### Sử dụng tên socket/server riêng khi cần

tmux hỗ trợ chọn socket name label qua `-L`:

~~~bash
tmux -L training new-session -d -s demo
tmux -L training list-sessions
~~~

Lệnh này dùng **server/socket name label** `training` theo cơ chế tmux. Nó giúp tách nhóm session theo socket label, nhưng **không phải security boundary giữa hai workflow cùng user**.

Với `-S` có thể chỉ định một socket pathname rõ; chỉ làm khi hiểu quyền thư mục, owner và rủi ro access. Không đặt socket điều khiển trong thư mục world-writable mà thiếu các ràng buộc bảo mật cần thiết.

### Không tạo tmux server bằng root một cách không cần thiết

~~~bash
# Không khuyến nghị chỉ để dễ dùng:
# sudo tmux
~~~

Một tmux server root chứa các pane shell có thể có quyền root. Người có khả năng điều khiển socket/session đó có thể thực thi lệnh với quyền cao tương ứng.

Ưu tiên chạy tmux với **least privilege**, chỉ dùng sudo cho thao tác cần quyền và theo quy trình của tổ chức.

## 39. Dùng chung một session có rủi ro gì?

Khi nhiều client attach vào cùng session:

- Họ có thể nhìn thấy cùng terminal content.
- Thao tác chọn window/pane, nhập lệnh có thể ảnh hưởng công việc người khác.
- Scrollback, output và buffer có thể làm lộ lịch sử lệnh hoặc secret.
- Một người kill-pane/kill-session có thể gián đoạn công việc đang chạy của người khác.

### Khác “cùng user” và “multiuser sharing”

Hai kết nối SSH dùng **cùng Unix account** thường có cùng mức quyền filesystem/process của account đó; tmux không cấp isolation riêng theo danh tính người thật.

tmux có các cơ chế socket/client permission theo phiên bản và cấu hình, nhưng **không nên mở socket rộng để chia sẻ shell có quyền cao**. Nếu cần cộng tác, dùng cách được quản trị phê duyệt, giới hạn quyền và ghi nhận ai có khả năng điều khiển.

### Chia sẻ để quan sát khác chia sẻ để nhập lệnh

Một workflow chỉ muốn người khác **xem log** nên cung cấp log/viewer read-only phù hợp, thay vì mặc định cho họ attach với khả năng nhập lệnh trong shell chứa credential.

## 40. Những dữ liệu không nên để trong scrollback

Multiplexer có thể giữ lịch sử màn hình ngay cả sau khi terminal client đã detach. Vì vậy nên tránh:

- In access token, private key, password hoặc cookie vào stdout.
- Dùng `set -x`/PowerShell tracing khi command line chứa secret.
- Copy/paste credential vào một pane được nhiều client truy cập.
- Capture pane ra file rồi upload mà không rà soát.
- Dùng session name/window name chứa thông tin bí mật.
- Giữ terminal có kết nối quản trị cao khi không giám sát.

**Đóng cửa sổ terminal client không đồng nghĩa xóa scrollback phía tmux server.** Dọn session sau khi công việc hoàn thành phải có chủ đích, nhưng không nên kill session khi còn process chưa hoàn tất.

## 41. Workflow thực hành: phiên kiểm tra dài nhưng kết quả có trạng thái riêng

Giả sử bạn cần giữ một terminal để theo dõi **script kiểm thử** trên remote host. Tạo session:

~~~bash
tmux new-session -d -s qa-review -n checks
tmux attach-session -t qa-review
~~~

Trong pane tmux, chạy từ **thư mục thực hành có quyền ghi**:

~~~bash
mkdir -p -- './qa-run'
cd -- './qa-run' || exit 1

# Mã thoát của tác vụ được lưu riêng, không suy từ tmux session.
bash -c 'printf "Start tests\n"; sleep 2; printf "Checks done\n"' \
  > './run.log' 2>&1
rc=$?

printf '%s\n' "$rc" > './run.status'
printf 'Task ended, rc=%s\n' "$rc"
~~~

Lưu ý: đây là lệnh thử **không thực hiện kiểm thử project thật**; bạn có thể thay body bằng lệnh được phê duyệt trong môi trường của mình.

### Tại sao cần `run.status`?

Nếu command kết thúc nhưng pane vẫn còn, tmux chỉ cho biết session/terminal còn đó. File trạng thái giúp bạn:

- Kiểm tra exit code sau khi attach lại.
- Phân biệt task kết thúc với pane còn sống.
- Kết nối kết quả với log.
- Không phụ thuộc vào việc còn nhớ output trong scrollback.

### Hạn chế cần giải quyết khi đưa vào production

- `run.status` của lần trước có thể **còn cũ**. Dùng run ID/filename riêng hoặc reset trạng thái trước khi bắt đầu.
- Nếu process bị kill trước khi ghi status, file có thể thiếu; thiếu status **không phải thành công**.
- Đầu ra có thể bị ghi đè nếu nhiều run dùng chung path; nên dùng thư mục/run ID riêng.
- Log và status không tự là transaction; cần cơ chế commit/atomicity nếu nghiệp vụ yêu cầu.
- Script có thể cần timeout và cleanup để không chạy vô hạn.
- Với CI, job runner/scheduler phù hợp thường đáng tin hơn chạy test trong pane tương tác.

### Tạm ngắt và kết nối lại

Nhấn `Ctrl+b d` hoặc ngắt SSH; sau đó reconnect và:

~~~bash
tmux attach-session -t qa-review
~~~

Trong pane:

~~~bash
cat './run.status'
tail -n 20 './run.log'
~~~

Đường dẫn tương đối chỉ đúng nếu bạn đang ở thư mục đã dùng khi chạy; kiểm tra `pwd` hoặc dùng đường dẫn tuyệt đối nếu cấu hình làm việc phức tạp.

## 42. Chẩn đoán khi tmux hoặc phiên làm việc không như mong đợi

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `tmux: command not found` | tmux chưa cài hoặc không trong PATH | Kiểm tra `command -v tmux`, chính sách cài đặt |
| `no server running` | Không có tmux server ở socket đang chọn | Kiểm tra đúng user, host và `-L/-S` |
| `can't find session` | Sai tên/session đã kết thúc | `tmux list-sessions`, kiểm tra account/host |
| `open terminal failed: not a terminal` | Không có TTY/PTY | Dùng interactive terminal, SSH `-t` khi cần |
| SSH đã reconnect nhưng không thấy phiên | Sai host/user/socket | Xác nhận cả ba, không tự tạo session khác rồi kết luận mất |
| Một client bị detach bất ngờ | Client khác dùng attach `-d` | Xác nhận ai đang điều khiển session |
| `Ctrl+b d` không hoạt động | Prefix đã đổi hoặc đang ở Screen/Byobu | `tmux list-keys`, xác định backend |
| Cuộn lên bằng chuột không xem được lịch sử | Mouse mode/copy mode/terminal tương tác khác | Kiểm tra mode và history-limit |
| Màu sắc sai hoặc TUI lỗi | `TERM`/terminfo hoặc UTF-8 mismatch | Kiểm tra TERM trong/ngoài tmux và terminfo |
| Pane vừa mở tự biến mất | Shell/command trong pane đã exit | Xem log, mã thoát; đừng suy đoán từ layout |
| Session vẫn có nhưng tác vụ không còn | Command hoàn thành hoặc đã lỗi | Đọc log/status của chính tác vụ |
| Shell mới có PATH khác pane cũ | tmux server/session environment và shell startup khác | Kiểm tra `PATH`, file cấu hình shell, server environment |
| `tmux-256color` không được biết | Host thiếu entry terminfo | Dùng TERM phù hợp với capabilities thực tế |
| Sau reboot không còn session | tmux không phải persistent scheduler | Khôi phục layout hoặc dùng service/job runner |
| `tmux kill-server` làm mất nhiều pane | Lệnh đã dừng cả server | Dùng detach/kill-session đúng target; xác nhận trước |
| Capture pane làm lộ thông tin | Scrollback chứa credential/command | Xử lý quyền, retention, redaction của log |
| Tác vụ rớt sau logout dù có tmux | Chính sách logind/host kill user processes hoặc server chết | Kiểm tra policy với quản trị viên; dùng service manager khi cần |
| Mosh không kết nối | Server/client/UDP policy chưa hỗ trợ | Xác minh môi trường, không coi Mosh là SSH thuần |
| WSL session mất sau shutdown | tmux server thuộc WSL instance | Dùng service/scheduler nếu cần sống qua WSL shutdown |

## 43. Bài tập thực hành có đáp án

### Bài 1 — Xác định các lớp terminal

**Câu hỏi:** Khi dùng Windows Terminal mở WSL Bash rồi chạy tmux, đâu là terminal emulator, shell và multiplexer?

**Đáp án:** Windows Terminal là terminal emulator; Bash là shell trong WSL; tmux là multiplexer quản lý session/window/pane và PTY bên trong WSL. Khi WSL shutdown, tmux process trong WSL thường không còn.

### Bài 2 — Tạo session và rời phiên an toàn

**Yêu cầu:** Tạo session `study` và rời giao diện mà không đóng pane.

**Đáp án:**

~~~bash
tmux new-session -s study
~~~

Bên trong tmux nhấn **Ctrl+b rồi d** để detach. Ở shell ngoài, dùng `tmux ls` để xác nhận session còn.

### Bài 3 — Reconnect sau khi SSH ngắt

**Yêu cầu:** Khi đã đăng nhập lại đúng host và user, làm thế nào tiếp tục `study`?

**Đáp án:**

~~~bash
tmux list-sessions
tmux attach-session -t study
~~~

Nếu không thấy session, kiểm tra host, user, socket và chính sách server trước khi kết luận đã mất.

### Bài 4 — Tạo session detached

**Yêu cầu:** Tạo `work` nhưng chưa attach giao diện vào đó.

**Đáp án:**

~~~bash
tmux new-session -d -s work
~~~

`-d` nghĩa là detached; một session mới không tự có nhiệm vụ nghiệp vụ đang chạy.

### Bài 5 — Attach hoặc tạo theo tên

**Yêu cầu:** Dùng cú pháp tmux phù hợp để attach session `work` nếu đã có hoặc tạo nếu chưa có.

**Đáp án:**

~~~bash
tmux new-session -A -s work
~~~

Cần phiên tmux hỗ trợ `-A`; không coi mọi lỗi là “chưa có session”.

### Bài 6 — Detach khác exit

**Đáp án:** `exit` trong một shell pane có thể kết thúc pane/window. `Ctrl+b d` detach client, giữ session và các pane cho reconnect nếu server vẫn sống.

### Bài 7 — Tạo window, chia pane và đổi pane

**Đáp án:** Với cấu hình mặc định nhấn **Ctrl+b rồi c** để tạo window, **Ctrl+b rồi %** để chia trái/phải, **Ctrl+b rồi o** để chuyển pane. Keybindings có thể bị tùy chỉnh.

### Bài 8 — Đổi tên session

**Yêu cầu:** Đổi `old` thành `new`.

**Đáp án:**

~~~bash
tmux rename-session -t old new
~~~

Nhớ xác định đúng session owner. Bên trong tmux mặc định, **Ctrl+b rồi $** hỗ trợ đổi tên session hiện tại.

### Bài 9 — Hai client cùng session

**Câu hỏi:** `tmux attach -d -t work` ảnh hưởng client đang attach như thế nào?

**Đáp án:** Nó có thể detach client khác khỏi session `work` rồi attach client hiện tại. Không tự kill session nhưng có thể làm gián đoạn người khác.

### Bài 10 — Copy mode có phải log bền vững?

**Đáp án:** Không. **Ctrl+b rồi [** mở copy mode của tmux, chỉ duyệt history trong giới hạn lưu trữ và đặc điểm màn hình; nó không lưu đầy đủ stdout/stderr hoặc exit code của task.

### Bài 11 — Capture pane

**Yêu cầu:** Lưu một phần pane history để chẩn đoán.

**Đáp án:**

~~~bash
tmux capture-pane -p -S -100 -t work > './capture.txt'
~~~

Redirection có thể ghi đè file. Nội dung capture có thể chứa token, thông tin nội bộ và escape sequences; cần kiểm soát quyền, nơi lưu và retention.

### Bài 12 — PATH trong pane cũ

**Tình huống:** SSH mới chạy được `mytool`, nhưng pane tmux cũ không tìm thấy.

**Đáp án:** Environment/PATH của pane cũ có thể khác login shell mới; tmux server có tuổi thọ riêng. Kiểm tra `PATH`, `command -v mytool`, shell startup files và server environment, không sửa PATH toàn hệ thống bừa bãi.

### Bài 13 — tmux cục bộ có giữ remote shell không?

**Tình huống:** Bạn chạy tmux trong WSL và SSH tới server A từ một pane. Nếu SSH tới A mất, remote shell có chắc tồn tại?

**Đáp án:** Không. tmux ở WSL chỉ giữ pane phía WSL; để giữ terminal interactive phía A, cần multiplexer/supervisor phù hợp **trên A**.

### Bài 14 — SSH cấp PTY cho tmux

**Yêu cầu:** Attach hoặc tạo session `work` qua một SSH command.

**Đáp án:**

~~~bash
ssh -t alice@server.example 'tmux new-session -A -s work'
~~~

Tên user/host là ví dụ; SSH key/host fingerprint và tmux version phải đáp ứng.

### Bài 15 — Qua reboot thì sao?

**Đáp án:** Reboot thường kết thúc tmux server và process bên trong. Một công cụ khôi phục layout không làm cùng process/memory sống lại. Muốn task sống qua reboot cần service/scheduler/orchestrator.

### Bài 16 — `nohup` và tmux khác nhau

~~~bash
nohup ./job.sh > './job.log' 2>&1 < /dev/null &
tmux new-session -s work
~~~

**Đáp án:** `nohup` hỗ trợ command không tương tác chạy với SIGHUP bị bỏ qua theo hợp đồng và chuyển output sang log; nó không cung cấp UI attach. tmux có session tương tác nhưng không tự retry/restart hoặc xác nhận thành công của job.

### Bài 17 — GNU Screen

**Yêu cầu:** Tạo một Screen session, detach và reattach.

**Đáp án:**

~~~bash
screen -S work
~~~

Trong Screen nhấn **Ctrl+a rồi d**, sau đó:

~~~bash
screen -ls
screen -r work
~~~

Prefix của Screen mặc định khác tmux.

### Bài 18 — PowerShell Job có phải multiplexer không?

**Đáp án:** Không. `Start-Job` tạo PowerShell background job, output qua `Receive-Job`; nó không cung cấp layout pane PTY attach lại. `Start-Process` là cơ chế OS process, không phải tmux.

### Bài 19 — Session còn sống có nghĩa test thành công?

**Đáp án:** Không. Cần thu **exit status và log/checkpoint** của chính lệnh kiểm thử. Session có thể còn dù command lỗi hoặc chưa từng được chạy.

### Bài 20 — Bảo mật socket

**Câu hỏi:** Vì sao không nên cho nhiều người không tin cậy điều khiển socket tmux của shell đặc quyền?

**Đáp án:** Họ có thể đọc màn hình, gửi phím và thực thi lệnh trong pane theo quyền của account. Dùng least privilege, hạn chế socket access và tách vai trò quan sát với quyền nhập lệnh.

### Bài 21 — Lỗi `TERM`

**Tình huống:** Editor báo `unknown terminal type: tmux-256color`. Có nên đặt `TERM=xterm-256color` trong mọi pane?

**Đáp án:** Không sửa mù quáng. Kiểm tra terminfo, cấu hình tmux và terminal capabilities; chọn TERM thực sự hỗ trợ. TERM sai có thể làm hỏng phím, TUI hoặc màu.

### Bài 22 — Tác vụ chạy mỗi đêm

**Tình huống:** Một tác vụ cần lịch hằng đêm, retry, log và khởi động lại sau reboot.

**Đáp án:** Dùng scheduler/service/orchestrator. tmux phù hợp để quan sát hoặc điều khiển tương tác, không đáp ứng hợp đồng bền vững đó.

### Bài 23 — Dừng server so với detach

**Đáp án:** `tmux kill-server` có thể ảnh hưởng **mọi session** thuộc tmux server được chọn, trong khi `Ctrl+b d` chỉ detach client. Không dùng kill-server khi chỉ muốn rời màn hình.

## 44. Checklist vận hành multiplexer an toàn

- [ ] Tôi phân biệt terminal emulator, SSH, PTY, shell và multiplexer.
- [ ] Tôi biết tmux server đang chạy **trên host và tài khoản nào**.
- [ ] Tôi hiểu mô hình **server → session → window → pane**.
- [ ] Tôi đặt tên session dễ nhận diện, không chứa secret.
- [ ] Tôi biết detach mà không làm ngừng process trong pane.
- [ ] Tôi kiểm tra session trước khi attach, tạo, đổi tên hoặc kill.
- [ ] Tôi biết `new-session -A` phụ thuộc phiên tmux hỗ trợ.
- [ ] Tôi không dùng `kill-server` thay cho detach.
- [ ] Tôi không kill-pane/kill-session khi chưa xác nhận công việc bên trong.
- [ ] Tôi hiểu `Ctrl+b` là prefix mặc định có thể được thay đổi.
- [ ] Tôi có thể tạo/chuyển window và split/chuyển pane.
- [ ] Tôi dùng copy mode nhưng không coi history là log bền vững.
- [ ] Tôi kiểm soát quyền file capture và clipboard.
- [ ] Tôi phân biệt SSH keepalive, tmux và Mosh theo chức năng.
- [ ] Khi reconnect tôi kiểm tra host, user, socket, session.
- [ ] Tôi không coi tmux session tồn tại là bằng chứng job thành công.
- [ ] Tôi có log/status/checkpoint riêng cho công việc quan trọng.
- [ ] Tôi không dùng tmux thay service/scheduler cho yêu cầu sống qua reboot.
- [ ] Tôi phân biệt `nohup`/`disown` và terminal interactive reattach.
- [ ] Tôi kiểm tra `TERM`, terminfo, UTF-8 và font khi TUI hiển thị sai.
- [ ] Tôi biết shell pane cũ có thể có PATH khác SSH login mới.
- [ ] Tôi hiểu mouse mode và clipboard liên quan nhiều lớp ứng dụng.
- [ ] Tôi không để token/password/private key trong scrollback, tên session hay log.
- [ ] Tôi không mở socket tmux cho người không có quyền điều khiển shell.
- [ ] Tôi không chạy tmux bằng root khi không cần.
- [ ] Tôi phân biệt Screen prefix `Ctrl+a` với tmux prefix `Ctrl+b`.
- [ ] Tôi biết Byobu là frontend, Mosh là lớp transport khác.
- [ ] Tôi hiểu Windows Terminal là UI client, không tự là tmux server.
- [ ] Với WSL, tôi hiểu tmux có thể mất khi instance shutdown.
- [ ] Với PowerShell, tôi phân biệt Job, runspace, process và multiplexer.
- [ ] Tôi chỉ dừng/xóa session thuộc đúng workflow.
- [ ] Tôi xem xét chính sách host về process tồn tại sau logout.
- [ ] Tôi dùng service/scheduler nếu cần retry, restart, health check.

## 45. Ghi nhớ

**Terminal multiplexer duy trì phiên terminal tương tác ở host**, không phải giữ kết nối SSH mãi không mất. `tmux` tổ chức **server → session → window → pane**; client có thể **detach** và **attach** lại để tiếp tục shell/TUI đang còn chạy. Theo mặc định, **Ctrl+b rồi d** rời phiên mà không đóng nó; `tmux attach -t work` kết nối lại. GNU Screen cũng cung cấp cơ chế tương tự, với prefix mặc định **Ctrl+a**.

**Duy trì giao diện khác duy trì kết quả nghiệp vụ.** Một tmux session còn sống không chứng minh test, backup hay deploy thành công: workflow phải có **exit status, log và trạng thái commit** riêng. tmux không bảo đảm sống qua reboot, SIGKILL, WSL shutdown hoặc chính sách host dừng process. Khi cần công việc theo lịch, retry hay tự phục hồi, dùng **scheduler/service/job orchestrator**; `nohup`/background jobs có công dụng riêng nhưng không cung cấp UI attach.

**Bảo mật là một phần của việc duy trì phiên.** Socket tmux có thể là đường điều khiển shell, scrollback/capture có thể chứa dữ liệu nhạy cảm, và các pane thường dùng quyền của cùng tài khoản. Không mở quyền tùy tiện, không kill-server chỉ để rời màn hình và không lưu secret trong tên session/log. Sau SSH reconnect, xác nhận đúng **host, user, socket, session, PATH và terminal capabilities** trước khi chẩn đoán lỗi.

Một workflow terminal đáng tin phải trả lời được ba câu hỏi: **Tôi đang kết nối tới phiên nào? Công việc trong phiên đang ở trạng thái thật nào? Nếu terminal hoặc host biến mất, ai chịu trách nhiệm khôi phục và xác nhận kết quả?** Khi những câu hỏi này rõ, multiplexer là công cụ hiệu quả để học shell, làm việc từ xa, theo dõi log và tự động hóa có thể quan sát.
