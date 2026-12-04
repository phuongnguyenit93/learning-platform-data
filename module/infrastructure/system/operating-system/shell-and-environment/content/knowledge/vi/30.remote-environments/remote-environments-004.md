# Truyền biến môi trường theo chính sách máy khách và máy chủ

Một chương trình chạy trong terminal cá nhân hiển thị tiếng Việt đúng, nhưng khi gọi qua SSH lại báo locale không tồn tại. Trên máy local, biến `APP_MODE` đã được export, nhưng lệnh chạy trên máy remote không nhìn thấy nó. Một pipeline triển khai thay `PATH` thành công ở máy CI, song SSH command ở server vẫn tìm nhầm phiên bản Python. Những vấn đề này có cùng cốt lõi: **environment của process từ xa không phải bản sao tự động của environment máy khách**.

Bài thuộc chương **Môi trường từ xa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi người học làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline và mã thoát; thực hành tự động hóa giữa Bash và PowerShell một cách an toàn và có thể kiểm tra. Chủ đề trực tiếp là **truyền biến môi trường theo chính sách máy khách và máy chủ**, lấy SSH/OpenSSH làm trường hợp nghiên cứu chính, đồng thời phân biệt với việc chạy lệnh remote, môi trường container/CI, Windows OpenSSH và các lớp chính sách sau khi đăng nhập.

> **Nguyên tắc:** SSH có thể mang *yêu cầu* thiết lập một số biến môi trường trên phiên remote. Máy khách quyết định **đề nghị gửi những tên/giá trị nào**; máy chủ quyết định **chấp nhận tên nào**. Giá trị cuối cùng mà chương trình remote nhìn thấy còn có thể bị thay bởi PAM, startup files, shell, `sudo`, service manager và ứng dụng. Đừng xem việc `export` biến ở local là bảo đảm remote process sẽ nhận nó.

## 1. Ba môi trường cần phân biệt

Trong một kết nối SSH, ít nhất có ba chỗ có thể chứa biến tên giống nhau:

1. **Environment của máy khách**: environment của terminal, CI runner hoặc process `ssh` trên máy local.
2. **Environment của phiên SSH ở máy chủ**: tập biến được server tạo cho session sau xác thực, áp các request và policy.
3. **Environment của process ứng dụng trên remote**: environment cuối cùng được shell, `sudo`, command wrapper hoặc application kế thừa và chỉnh sửa.

```text
Máy local                                      Máy remote
+---------------------------+                  +-------------------------+
| Shell / CI runner         |                  | SSH server              |
| LANG=vi_VN.UTF-8          |                  | sshd policy             |
| APP_MODE=report           |                  | AcceptEnv ...           |
| PATH=/local/bin:...       |                  +-----------+-------------+
+--------------+------------+                              |
               |                                           v
               v                               +-------------------------+
+---------------------------+   SSH protocol  | Remote session env      |
| SSH client                |----------------->| Accepted names/values   |
| SendEnv / SetEnv policy   |  env requests   | + server-defined values |
+---------------------------+                  +-----------+-------------+
                                                          |
                                                          v
                                               +-------------------------+
                                               | Remote shell / wrapper  |
                                               | rc/profile, sudo, PAM...|
                                               +-----------+-------------+
                                                           |
                                                           v
                                               +-------------------------+
                                               | Application process     |
                                               | Effective environment   |
                                               +-------------------------+
```

Mũi tên trong sơ đồ chỉ **đường đi có kiểm soát**, không phải copy toàn bộ biến. Một tên có thể xuất hiện ở local nhưng không được yêu cầu gửi, được yêu cầu nhưng bị server từ chối, hoặc được chấp nhận rồi bị một lớp remote thay đổi.

### 1.1. Phân biệt giá trị biến và cơ chế chọn executable

`PATH` là một biến môi trường, nhưng tác động của nó đến command lookup xảy ra **trong process remote**. Nếu local `PATH` chứa `C:\Tools`, giá trị đó có thể vô nghĩa trên remote Linux. Kể cả server chấp nhận `PATH`, điều đó không bảo đảm remote command dùng đúng binary hoặc được phép truy cập directory trong PATH.

### 1.2. Không phải mọi thông tin kết nối đều là environment

SSH còn có xác thực, cổng chuyển tiếp, pseudo-terminal, stdin/stdout/stderr, agent forwarding và các channel khác. Một request thiết lập biến môi trường **không đồng nghĩa** chuyển file, chuyển credential agent hoặc mở remote desktop.

## 2. Environment variables thực chất là dữ liệu cho process

Trên hệ POSIX, process mới thường nhận tập biến dạng `NAME=value` từ parent/launcher tại thời điểm tạo. Trong Bash:

```bash
APP_MODE=report
export APP_MODE
printf 'local APP_MODE=%s\n' "$APP_MODE"
```

Điều này làm biến xuất hiện trong environment của **những child processes được tạo sau đó**, tùy cách launcher hoạt động. Nó **không** tự gửi biến qua kết nối mạng và không sửa environment của daemon đang chạy ở máy khác.

### 2.1. Lệnh local và remote khác nơi đánh giá biến

```bash
# Chỉ đọc biến tại local:
printf 'local=%s\n' "${APP_MODE-<unset>}"

# Ví dụ cấu trúc SSH (chỉ dùng host được phép):
# ssh user@trusted-host 'printf "remote=%s\n" "${APP_MODE-<unset>}"'
```

Trong mẫu SSH, dấu nháy đơn ngoài cùng thuộc **shell local kiểu POSIX**, nên `$APP_MODE` bên trong được giữ để remote shell đánh giá. Nếu local dùng PowerShell/CMD hoặc remote default shell không phải shell POSIX, cách quote có thể khác. Không copy câu lệnh nhiều lớp quote mà chưa xác định hai shell.

### 2.2. Trạng thái environment thường gắn với từng session

Hai lần `ssh user@host command` có thể tạo hai remote session có environment khác nhau khi client config, user account, PAM, connection options hoặc server policy khác nhau. Không coi thay đổi ở một remote shell tương tác là thay đổi lâu dài cho mọi kết nối khác.

### 2.3. Environment không phải kênh bí mật

Dữ liệu environment có thể quan sát bởi một số process/công cụ debug theo quyền hệ điều hành, log, crash dumps hoặc cơ chế quản lý service. Vì vậy **không mặc định truyền password, bearer token hoặc private key qua biến môi trường** chỉ vì kết nối SSH được mã hóa.

## 3. Luồng truyền biến của OpenSSH

Trong một SSH session, client có thể gửi **environment requests** cho session channel. Server xử lý request theo policy. Với OpenSSH, hai phía thường được cấu hình bằng các chỉ thị:

| Phía | Chỉ thị | Mục đích |
| --- | --- | --- |
| Client `ssh_config` | `SendEnv` | Chọn tên biến đang có trong environment client để gửi |
| Client `ssh_config` | `SetEnv` | Chỉ định trực tiếp cặp tên/giá trị gửi từ client |
| Server `sshd_config` | `AcceptEnv` | Chọn những tên biến từ client được server cho phép |
| Server `sshd_config` | `PermitUserEnvironment` | Cơ chế nạp một số environment từ nguồn phía user/server; **khác** `AcceptEnv` |
| Server/PAM/login shell | Các thiết lập riêng | Có thể cung cấp/thay đổi environment sau đó |

### 3.1. Hai chính sách là hai cổng kiểm tra

Đối với một biến đi theo cơ chế SSH env request, thông thường cần:

1. Client có **giá trị** và quyết định yêu cầu gửi tên đó, hoặc dùng `SetEnv`.
2. Server có policy **chấp nhận tên biến**.
3. Session được tạo và request được xử lý phù hợp.
4. Những lớp sau không đổi hoặc xóa giá trị trước khi chương trình dùng nó.

Điều kiện 1 và 2 là **cần thiết nhưng chưa đủ** để khẳng định application nhận giá trị cuối cùng.

### 3.2. Server không phải chỉ “nhận mọi thứ client gửi”

Một client có thể thử gửi `APP_MODE`, nhưng nếu server không `AcceptEnv APP_MODE` thì biến đó có thể không được đưa vào session environment. Đây là hành vi được thiết kế để máy chủ không dễ bị client thao túng môi trường process theo mọi ý muốn.

### 3.3. Không đánh đồng SSH implementation

Các khái niệm `SendEnv`, `SetEnv` và `AcceptEnv` dưới đây mô tả OpenSSH. Một SSH server khác hoặc bản build theo hệ điều hành có thể hỗ trợ tập tùy chọn khác, có thêm PAM/Windows policy hoặc xử lý biến đặc biệt khác. Phải kiểm tra version/implementation thực tế khi cấu hình production.

## 4. Client `SendEnv`: chọn những biến sẵn có để đề nghị gửi

Trong file cấu hình client OpenSSH thường là `~/.ssh/config` trên Unix-like và đường dẫn cấu hình user OpenSSH tương ứng trên Windows, có thể gặp:

```sshconfig
# Ví dụ cấu hình client, chưa phải đề nghị áp lên toàn máy:
Host report-host
    HostName report.internal.example
    User reporter
    SendEnv LANG LC_*
```

Ý nghĩa:

- `Host report-host` giới hạn phần cấu hình cho host alias khớp.
- `SendEnv LANG LC_*` cho phép client xem những tên environment phù hợp.
- `LC_*` là mẫu tên biến theo cú pháp hỗ trợ của OpenSSH client, **không có nghĩa mọi biến LC_* đều tồn tại**.
- Đây là **ý định gửi**, không phải lệnh tạo `LANG`/`LC_*` và không buộc server chấp nhận.

### 4.1. Biến không tồn tại thì không tự được tạo

Giả sử local không có `LC_TIME`. `SendEnv LC_TIME` không tự sinh `LC_TIME=...` cho remote; nó yêu cầu gửi tên biến nếu biến tương ứng hiện diện theo quy tắc client.

Trong Bash:

```bash
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_TIME=%s\n' "${LC_TIME-<unset>}"
```

Lệnh chỉ quan sát. Một biến tồn tại với chuỗi rỗng cũng cần được phân biệt với biến không tồn tại tùy consumer; không dựa vào mỗi một mẫu `echo` để kết luận mọi trường hợp.

### 4.2. Cấu hình mặc định có thể khác nhau giữa các máy

Một số bản phân phối cài mặc định `SendEnv LANG LC_*`, số khác không. File config user, config hệ thống và command-line options có thể cùng tham gia chọn option hiệu lực. Không nói “OpenSSH luôn tự chuyển locale” nếu chưa kiểm tra client configuration **và** server `AcceptEnv`.

### 4.3. Đừng gửi toàn bộ môi trường chỉ để tiện

Mẫu gửi rất rộng có thể bao gồm tên không mong muốn. Biến `PATH`, `PYTHONPATH`, `LD_*`, `BASH_ENV` hoặc các biến có thể điều khiển runtime/linker/parser đặc biệt nhạy cảm khi chạy lệnh từ xa. Dùng **danh sách tên tối thiểu** được phê duyệt cho mục đích cụ thể.

## 5. Server `AcceptEnv`: danh sách tên được phép nhận

Trong `sshd_config` của OpenSSH server, quản trị viên có thể cấu hình:

```sshdconfig
# Ví dụ chính sách server để minh họa, không áp dụng tự động:
AcceptEnv LANG LC_*
```

Điều này cho phép server xét chấp nhận environment requests có **tên khớp**, chứ không bảo đảm:

- Client đã gửi biến đó.
- Giá trị là locale có trên server.
- Giá trị đã được validate theo schema nghiệp vụ.
- Chương trình remote không đổi giá trị sau khi session bắt đầu.
- Biến nào khác client gửi cũng sẽ được chấp nhận.

### 5.1. Server giữ quyền quyết định

Nếu client đề nghị `APP_MODE=report` nhưng server chỉ chấp nhận `LANG` và `LC_*`, `APP_MODE` sẽ không đi qua cơ chế `AcceptEnv`. Quản trị viên có thể mở rộng whitelist sau khi xem xét mục tiêu, rủi ro và danh tính client/session.

### 5.2. `AcceptEnv *` là lựa chọn có rủi ro

Chấp nhận mọi tên biến do client đề nghị có thể ảnh hưởng đường dẫn executable, dynamic loader, language runtimes, shell init và behavior của command từ xa. Tên môi trường **không phải dữ liệu vô hại mặc định**. Không đặt `AcceptEnv *` chỉ để sửa một lỗi `LANG` hoặc `APP_MODE`.

### 5.3. `AcceptEnv` không phải validation giá trị

Ví dụ server cho phép `LC_TIME`. Client có thể gửi tên locale `xx_YY.UTF-8` mà server không cài, hoặc gửi chuỗi không hợp lệ. `AcceptEnv` lọc theo **tên**, không phải validator đầy đủ cho **giá trị**, source hoặc encoding. Ứng dụng cần kiểm tra giá trị theo hợp đồng riêng.

### 5.4. Điều kiện quyền và thay đổi config

`sshd_config` là cấu hình hệ thống, thường cần quyền admin để sửa/reload. Không tự chỉnh, reload hay restart SSH server trên máy remote chỉ để thử bài học: thao tác sai có thể cắt kết nối quản trị hoặc làm thay đổi chính sách bảo mật cho tất cả users. Các ví dụ server bên trên chỉ dùng để hiểu policy.

## 6. Kết quả của `SendEnv` và `AcceptEnv`: phải xét cả hai phía

Một bảng suy luận hữu ích:

| Client | Server | Giá trị local | Kết quả qua SSH env request |
| --- | --- | --- | --- |
| Có `SendEnv APP_MODE` | Có `AcceptEnv APP_MODE` | `APP_MODE=report` được export | Có thể được đưa vào remote session |
| Có `SendEnv APP_MODE` | Không chấp nhận tên này | Có giá trị | Không được chuyển bằng cơ chế đó |
| Không yêu cầu gửi `APP_MODE` | Có `AcceptEnv APP_MODE` | Có giá trị | Không có request tương ứng từ client |
| Có `SendEnv APP_MODE` | Có `AcceptEnv APP_MODE` | Không có biến trong client environment | Thường không có giá trị nào để gửi |
| Có `SetEnv APP_MODE=report` | Có `AcceptEnv APP_MODE` | Không cần biến local | Client có thể gửi giá trị khai báo trực tiếp |
| Có `SetEnv APP_MODE=report` | Không `AcceptEnv APP_MODE` | Không liên quan | Server có thể từ chối request |
| Có `SendEnv LANG` | Có `AcceptEnv LANG` | Locale local không có trên remote | Request có thể được chấp nhận, nhưng application báo locale không khả dụng |

Bảng chỉ mô tả **nhánh chuyển từ client qua SSH**. Nếu remote shell/PAM/app tự đặt `APP_MODE`, application vẫn có thể nhìn thấy tên biến ngay cả khi không có request SSH được chấp nhận.

### 6.1. Không suy chính sách từ một lần quan sát biến

Thấy `LANG=en_US.UTF-8` trong remote shell **không chứng minh** client vừa chuyển `LANG`. Server có thể thiết lập từ PAM, account configuration, default locale hoặc startup script. Muốn phân biệt, cần phép thử có kiểm soát với một giá trị không bí mật và xem cấu hình hai phía.

### 6.2. Server whitelist chỉ là một vòng kiểm soát

Khi user đã đăng nhập và có quyền chạy shell, user có thể tự gán biến cho command theo cách shell cho phép. `AcceptEnv` kiểm soát **giá trị qua SSH env request lúc mở session**; nó không được thiết kế để cấm một user đã xác thực chạy mọi command có environment tùy chọn.

## 7. Client `SetEnv`: gửi giá trị chỉ định trực tiếp

Khác `SendEnv` chọn biến từ environment local, `SetEnv` trong OpenSSH client cho phép nêu cặp tên/giá trị gửi cùng SSH session.

```sshconfig
# Ví dụ cấu hình client, không chứa secret:
Host report-host
    HostName report.internal.example
    User reporter
    SetEnv APP_MODE=readonly
```

Khi server có `AcceptEnv APP_MODE` và không có lớp sau override, chương trình remote có thể nhận `APP_MODE=readonly`.

### 7.1. `SetEnv` không vượt qua `AcceptEnv`

Cài giá trị trực tiếp ở client không làm tên biến đó được server chấp nhận mặc định. Đây vẫn là SSH env request và phải tuân theo policy server.

### 7.2. Dùng command-line option để thử trên đúng kết nối

Trong môi trường có OpenSSH client tương ứng:

```sh
# Chỉ minh họa; không tự kết nối tới host chưa được phép:
# ssh -o SetEnv=APP_MODE=readonly reporter@trusted-host 'printenv APP_MODE'
```

Đây là cách mô tả một **đề nghị** giá trị. Kết quả còn phụ thuộc server config, login startup và shell/OS ở remote. Không dùng `SetEnv=TOKEN=...` để truyền bí mật: giá trị có thể lộ qua process command line, config/log hoặc debug.

### 7.3. Giá trị trực tiếp không phải shell command

`SetEnv APP_MODE=readonly` mô tả một cặp tên/giá trị cho SSH client; nó không tương đương chạy `APP_MODE=readonly some-command` trong remote shell. Hai con đường có thời điểm, quyền kiểm soát, quoting và trust boundary khác nhau.

### 7.4. Khi có cả `SendEnv` và `SetEnv`

Không thiết kế workflow phụ thuộc vào việc “giá trị từ directive nào thắng” nếu cùng tên biến được gửi nhiều lần hoặc còn bị override ở remote. Hãy chọn **một nguồn giá trị rõ ràng** cho từng tên và kiểm tra behavior của OpenSSH version thực, thay vì khai báo xung đột.

## 8. `TERM` và pseudo-terminal là một trường hợp đặc biệt

Với OpenSSH, biến `TERM` thường được gửi/thiết lập khi **SSH session yêu cầu pseudo-terminal (PTY)**. Theo cơ chế OpenSSH phổ biến, `TERM` cho PTY được xử lý đặc biệt và không cần whitelist `AcceptEnv` giống các biến tùy ý khác.

### 8.1. Interactive session và remote command

```sh
# Minh họa cú pháp, host/user phải được phép:
# ssh reporter@trusted-host
# ssh -t reporter@trusted-host 'printf "%s\n" "$TERM"'
# ssh -T reporter@trusted-host 'printf "%s\n" "${TERM-<unset>}"'
```

- `-t` yêu cầu pseudo-terminal; phù hợp command thực sự cần TTY.
- `-T` tắt yêu cầu PTY; thường phù hợp automation chỉ cần streams.
- Không mặc định `TERM` sẽ có giá trị mong muốn nếu không có PTY.
- Một client/server/remote shell có thể đặt `TERM` qua nguồn khác, nên `-T` cũng không chứng minh tên này **luôn** vắng mặt.

### 8.2. `TERM` không phải quyền hay mật khẩu

`TERM` thường mô tả kiểu terminal cho curses/terminal-aware applications, ví dụ `xterm-256color`. Giá trị không phù hợp có thể gây màu, phím hoặc điều khiển màn hình sai. Nó **không cấp TTY** nếu không có pseudo-terminal, và không bảo đảm remote host có terminfo tương ứng.

### 8.3. Không bật `-t` chỉ để biến `TERM` xuất hiện

PTY có thể đổi xử lý newline, signals, job control, stdout/stderr và buffering. Với công cụ đọc output bằng máy, PTY có thể làm luồng dữ liệu khó parse hơn. Chỉ yêu cầu PTY khi command thật sự cần terminal (và được phép), không như giải pháp chung cho SSH environment.

### 8.4. `TERM` không cần phải đến từ `SendEnv TERM`

Phân biệt **PTY request** và **env request**: hai message/đường xử lý khác nhau. Một server chấp nhận `TERM` khi tạo PTY không có nghĩa server cũng chấp nhận `PYTHONPATH` hay `APP_MODE`.

## 9. Những lớp khác có thể tạo/ghi đè environment ở remote

Sau bước OpenSSH env policy, application có thể nhận giá trị từ nhiều nguồn:

| Nguồn | Ví dụ | Tác động |
| --- | --- | --- |
| Account/sshd defaults | `HOME`, `USER`, `LOGNAME`, `SHELL` theo platform | Giá trị nền của session |
| PAM và cấu hình hệ thống | Locale hoặc môi trường theo policy | Bổ sung/chỉnh biến trước shell |
| `sshd_config SetEnv` (nếu triển khai hỗ trợ) | Cặp tên/giá trị đặt phía server | Khác `SetEnv` của client |
| User environment theo policy | `~/.ssh/environment` / key options | Cần cơ chế như `PermitUserEnvironment` |
| Shell startup files | `.profile`, `.bashrc`, profile PowerShell | Phụ thuộc mode và interpreter |
| Command prefix | `LANG=C command` trong shell POSIX | Chỉ tác động command đó theo shell semantics |
| `sudo`, `su`, service manager | Lọc/thay environment khi chuyển identity | Tạo boundary mới |
| Container runtime | `ENV`, Kubernetes env, entrypoint | Process bên trong container có môi trường riêng |
| Application | App config/default/CLI options | Quyết định giá trị nghiệp vụ cuối cùng |

### 9.1. `PermitUserEnvironment` không giống `AcceptEnv`

OpenSSH server có những cơ chế cho phép environment được nạp từ nguồn trên **máy chủ** như file theo user hoặc option ở authorized keys trong những cấu hình được phép. Điều này khác hoàn toàn request `SendEnv` từ local.

Cho phép user điều khiển môi trường của account khi có forced-command/restricted workflows có thể tạo rủi ro và phá giới hạn, nên máy chủ phải theo chính sách quản trị. Không bật `PermitUserEnvironment yes` như cách “sửa lỗi SendEnv” chung.

### 9.2. `sshd_config SetEnv` là cấu hình server riêng

Một số phiên bản OpenSSH có `SetEnv` bên **server configuration** để chỉ định environment. Đừng nhầm với `SetEnv` của **ssh client config**: tên trùng, nhưng vai trò khác. Chỉ thị khả dụng và thứ tự xử lý cần kiểm tra theo bản build/sshd manual của server.

### 9.3. PAM và locale

Một máy Linux có PAM có thể áp dụng `pam_env` hoặc cấu hình locale mặc định trước lúc chạy shell. Tùy hệ và thứ tự áp dụng, environment được gửi bởi SSH có thể bị ghi đè. Không tự thay file PAM/global locale trên production khi chưa xác định nguồn giá trị thực tế.

### 9.4. Thay đổi user/account có thể làm môi trường khác hẳn

Nếu remote command chuyển sang user khác bằng `sudo`, `su` hoặc công cụ quản lý service, environment có thể bị lọc theo policy. Một biến đã vượt qua SSH `AcceptEnv` **không được bảo đảm** sẽ vượt tiếp qua privilege boundary đó.

## 10. Remote interactive shell và remote command có startup khác nhau

Hai lời gọi sau không hoàn toàn tương đương:

```sh
# Minh họa chỉ với host được phép:
# ssh reporter@trusted-host
# ssh reporter@trusted-host 'command -v python3'
```

Ở lời gọi thứ nhất, SSH có thể cấp PTY và khởi tạo phiên shell tương tác; ở lời gọi thứ hai, server thường chạy remote command bằng shell của account theo cách non-interactive. Startup files, PATH, prompt, functions và aliases có thể khác nhau.

### 10.1. Bash login/non-login, interactive/non-interactive

Bash có các quy tắc startup files tùy invocation mode; không chỉ dựa vào tên `.bashrc` là đủ:

- **Interactive login shell:** có các startup files dành cho login theo Bash conventions.
- **Interactive non-login shell:** thường đọc `~/.bashrc`.
- **Non-interactive Bash:** không tự đọc mọi interactive startup files; có thể xem các cơ chế như `BASH_ENV` trong những trường hợp hỗ trợ.
- **Remote non-interactive Bash:** có các chi tiết đặc thù khi được khởi chạy bởi sshd/rshd trong một số điều kiện, nên không suy một quy tắc duy nhất cho mọi bản Bash.

Để kiểm chứng, xem lệnh thật, interpreter và process mode. Không xây hệ thống production dựa trên assumption “mọi `ssh host command` đều đọc `~/.bashrc`”.

### 10.2. Remote shell có thể không phải Bash

User login shell ở remote có thể là `sh`, `zsh`, `fish`, một restricted shell hoặc trên Windows OpenSSH là PowerShell/CMD theo cấu hình. Vì vậy, chuỗi remote command `export NAME=value; ...` không portable giữa mọi host.

### 10.3. Shell functions và aliases khác exported environment

Một alias `alias python=python3.12` trên máy khách không được truyền qua `SendEnv` như environment variable. Remote shell cũng không tự có cùng functions, history, prompt hoặc shell options. Chọn explicit executable path và toolchain trong remote job.

### 10.4. Startup output có thể phá protocol

Nếu `.bashrc` hoặc remote profile in banner, `echo` debug hoặc màu terminal lên stdout trong SSH non-interactive command, một client đang parse JSON/CSV hoặc dùng `scp`/`sftp` có thể bị nhiễu. Giao thức machine-readable nên có output contract rõ, tránh startup code in tùy ý khi không có interactive TTY.

## 11. Hai đường truyền khác nhau: SSH environment request và lệnh remote

Đây là phân biệt quan trọng nhất để tránh cấu hình sai phía.

### 11.1. Đường A — Client đề nghị chuyển biến qua SSH protocol

Một ví dụ Bash local:

```bash
APP_MODE=readonly
export APP_MODE

# Không chạy nếu chưa có host được phép:
# ssh -o SendEnv=APP_MODE reporter@trusted-host 'printf "%s\n" "${APP_MODE-<unset>}"'
```

Ở đây `APP_MODE` tồn tại trong environment của client `ssh`; `SendEnv` yêu cầu gửi nó, còn server cần chấp nhận tên `APP_MODE`. Kết quả trên remote vẫn có thể chịu tác động của startup/policy.

### 11.2. Đường B — Remote shell tự đặt biến cho một command

```sh
# Ví dụ cấu trúc, chỉ dùng host đã được phép:
# ssh reporter@trusted-host 'APP_MODE=readonly /usr/bin/printenv APP_MODE'
```

Trong mẫu B, chuỗi `APP_MODE=readonly` được **shell phía remote** phân tích như assignment đứng trước executable. Đây không phải request `SendEnv`; nó xảy ra **sau khi** command đã được chuyển tới remote. User phải có quyền chạy command, và server có thể áp forced command/restricted shell.

### 11.3. So sánh hai cách

| Tiêu chí | SSH env request | Gán biến trong remote command |
| --- | --- | --- |
| Nơi giá trị được chọn | Client `SendEnv`/`SetEnv` | Remote command string |
| Có cần server `AcceptEnv`? | Có, theo OpenSSH policy cho tên đó | Không cho chính phép gán của shell |
| Bị parser của remote shell? | Thông thường không theo cách command string | Có, nếu dùng shell assignment syntax |
| Có thể dùng với remote command cố định? | Có, nếu policy cho phép | Phải thiết kế wrapper/command phù hợp |
| Mức dễ bị lỗi quoting | Ít ở giá trị request; vẫn có validation | Cao nếu ghép dữ liệu vào chuỗi command |
| Phù hợp với dữ liệu bí mật? | Không mặc định | Không mặc định; command line còn dễ lộ |
| Có thể bị override ở server? | Có | Có, bởi wrapper/child/app sau đó |

### 11.4. `APP_MODE=value ssh ...` không có nghĩa remote nhận biến

```bash
APP_MODE=readonly ssh reporter@trusted-host 'printenv APP_MODE'
```

Assignment trước `ssh` chỉ cung cấp `APP_MODE` cho **local SSH client process**. Nếu client không yêu cầu `SendEnv APP_MODE`, hoặc server từ chối `APP_MODE`, việc này **không tự làm** remote process có biến. Để kiểm tra propagation, xem đồng thời client option và server policy.

### 11.5. Không vượt policy chỉ vì user tự gán được biến

Nếu một user có shell hợp lệ trên remote, họ có thể đặt `APP_MODE` trong chính command. Điều đó không chứng minh `AcceptEnv` vô nghĩa: policy này kiểm soát *đầu vào môi trường tại bước tạo SSH session*, đặc biệt quan trọng với restricted commands, wrappers và môi trường không cho phép shell tùy ý.

## 12. Quoting: local shell và remote shell phân tích ở những thời điểm khác nhau

Một lệnh SSH thường đi qua ít nhất hai lớp phân tích:

```text
Người dùng gõ lệnh
    |
    v
Local shell parser (Bash / PowerShell / CMD)
    |
    v
SSH client tạo remote command string
    |
    v
SSH server chuyển command tới remote shell/command handler
    |
    v
Remote interpreter parser + application arguments
```

Một câu lệnh đúng trong Bash local **không bảo đảm** đúng khi remote shell là PowerShell hoặc CMD.

### 12.1. Để biến được expand ở remote trong Bash local

```bash
# Cú pháp minh họa, chỉ chạy trên host được cấp quyền:
# ssh reporter@trusted-host 'printf "remote LANG=%s\n" "${LANG-<unset>}"'
```

Dấu nháy đơn bên ngoài làm Bash local không expand `$LANG`. SSH gửi command string có chứa dấu `$`, và remote POSIX shell mới đánh giá nó.

### 12.2. Dùng nháy kép ở local có thể expand sớm

```bash
# Chỉ minh họa, không khuyến nghị để truyền dữ liệu động:
# ssh reporter@trusted-host "printf '%s\n' '$LANG'"
```

Ở đây Bash local sẽ thay `$LANG` trước khi khởi tạo SSH. Nếu giá trị chứa dấu quote hoặc control characters, nó có thể làm remote command parse khác ý muốn. **Đừng xây remote code bằng cách nhúng giá trị chưa tin cậy vào shell command string**.

### 12.3. Một dấu nháy có thể cần được giữ qua nhiều lớp

Trong `ssh host 'printf "%s\n" "$VAR"'`, dấu nháy đơn của **local shell** được loại bỏ ở local, nhưng nháy kép quanh `"$VAR"` được giữ trong command string và được **remote shell** hiểu. Khi remote shell không phải POSIX-compatible, ý nghĩa ký hiệu này có thể khác.

### 12.4. Không nhầm environment forwarding với argument passing

Một ứng dụng có thể nhận giá trị qua một tham số `--mode=report` hoặc stdin. Đó là **truyền data cho application**, không phải đặt environment request. Với những dữ liệu cần kiểm soát type/encoding và không phải cấu hình process toàn cục, CLI args hoặc structured stdin có thể thích hợp hơn.

### 12.5. Dữ liệu động nên đi qua kênh data, không trở thành code

Ví dụ từ local Bash gửi **dữ liệu không bí mật** qua stdin để remote command cố định đọc:

```bash
# Minh họa; remote có POSIX-compatible shell và host được phép:
# printf '%s\n' 'data text' | ssh -T reporter@trusted-host 'cat'
```

Trong cách này, nội dung `data text` đi qua stdin, không trở thành câu lệnh để remote shell parse. Tuy nhiên, remote process vẫn có thể log/ghi dữ liệu; **đừng dùng cách này như secret channel mặc định**.

### 12.6. Shell injection không biến mất khi dùng SSH mã hóa

SSH bảo vệ transport nhưng không sửa lỗi `sh -c "$untrusted"`, `eval`, `Invoke-Expression` hoặc command strings ghép từ user input. Đặt biến qua SSH env request cũng không bảo đảm ứng dụng dùng giá trị an toàn; vẫn phải validate path, mode, URL hoặc parser input của ứng dụng.

## 13. Locale là tình huống env forwarding thường gặp nhất

Nhiều cấu hình OpenSSH dùng `SendEnv LANG LC_*` ở client và `AcceptEnv LANG LC_*` ở server. Điều này giúp chương trình tương tác hiển thị thông báo, ngày giờ và xử lý ký tự theo sở thích local **khi server có locale tương ứng**.

### 13.1. Các biến locale có mức ưu tiên riêng

Trên hệ POSIX tương ứng, khi lựa chọn locale cho một category thường xét:

```text
LC_ALL (nếu không rỗng)
  > LC_<category> (nếu không rỗng)
  > LANG (nếu không rỗng)
  > C/POSIX
```

Ví dụ `LC_ALL=C` trên remote có thể thắng `LANG=vi_VN.UTF-8` được SSH client gửi, ngay cả khi server chấp nhận `LANG`.

### 13.2. Tên locale phải khả dụng trên **server**

```sh
# Các lệnh chỉ quan sát khi chạy trong remote Unix process:
locale -a
locale charmap
```

`locale -a` liệt kê các locale hệ nhận biết; `locale charmap` thể hiện charmap hiệu lực của process gọi utility. Một client gửi `en_US.UTF-8` không buộc container/remote host tự cài locale đó.

### 13.3. `C` và `C.UTF-8` khác nhau

Locale `C`/`POSIX` là nền tảng portable hơn theo chuẩn POSIX; `C.UTF-8` phổ biến trên nhiều hệ nhưng **không bắt buộc hiện diện ở mọi Unix**. Nếu một ứng dụng cần UTF-8, kiểm tra `locale -a` hoặc runtime encoding thay vì mặc định `C.UTF-8` luôn tồn tại.

### 13.4. Locale có thể ảnh hưởng parser người viết thiếu ổn định

Các công cụ như `sort`, `date`, `grep`, formatter số hoặc message translation có thể thay output theo `LC_COLLATE`, `LC_TIME`, `LC_CTYPE`, `LC_NUMERIC`, `LC_MESSAGES` khi implementation hỗ trợ.

Đối với script tạo dữ liệu máy đọc, đừng parse một thông báo tiếng người có thể được dịch. Dùng structured output, exit codes hoặc cố định locale **cho bước cần thiết**.

### 13.5. Locale không phải chuyển mã file

`LANG=vi_VN.UTF-8` không tự chuyển byte của CSV/JSON từ một encoding khác sang UTF-8. Encoding của stdin/stdout, file và terminal là những lớp riêng. Nếu chữ tiếng Việt sai, điều tra writer/reader/byte data trước khi chỉ đổi `LANG`.

## 14. `TERM`, `LANG`, timezone và PATH có tác động khác nhau

| Biến | Vai trò khái quát | Rủi ro khi truyền tùy tiện |
| --- | --- | --- |
| `LANG` | Locale fallback cho các category | Server thiếu locale, thông báo khác |
| `LC_CTYPE` | Charmap/phân loại ký tự | Regex/multibyte behavior khác |
| `LC_COLLATE` | Quy tắc sắp xếp/so khớp | Output sort không ổn định |
| `LC_TIME` | Định dạng ngày/giờ | Script parse tên ngày/tháng sai |
| `LC_NUMERIC` | Định dạng số | Dấu thập phân khác |
| `TERM` | Loại terminal khi có PTY | Terminfo/display/control codes khác |
| `TZ` | Timezone process trong các ứng dụng hỗ trợ | Timestamp/logic ngày sai |
| `PATH` | Command lookup | Chạy nhầm binary, format path không phù hợp |
| `PYTHONPATH` | Python import search path | Load module ngoài dự kiến |
| `LD_LIBRARY_PATH` | Dynamic loader trên một số Unix | Nạp thư viện không đáng tin hoặc lỗi |
| `BASH_ENV` | Startup file của non-interactive Bash trong các điều kiện thích hợp | Chạy startup code chưa được duyệt |
| `NODE_OPTIONS` | Tùy chọn runtime Node | Đổi behavior/process startup |

### 14.1. “Truyền tất cả cho đồng bộ” là mục tiêu sai

Local có thể chạy Windows/PowerShell, remote chạy Linux/Bash; đường dẫn và runtime conventions không cùng ý nghĩa. Truyền một `PATH` địa phương hay loader path vào server có thể làm command lookup **kém tin cậy hơn**.

### 14.2. Giữ machine output ổn định theo ứng dụng

Đối với timestamp, ưu tiên format chuẩn cùng timezone/offset rõ; đối với sort theo byte trong POSIX có thể dùng `LC_COLLATE=C` cho riêng lệnh sort (nếu `LC_ALL` không override); đối với JSON, dùng encoder chuẩn. Không ép locale C cho **toàn session** nếu ứng dụng cần Unicode.

## 15. Chính sách whitelist: ít tên, giá trị được validate, không secret

Một policy an toàn thường gồm nhiều lớp:

1. **Client chọn tên tối thiểu** cần gửi.
2. **Server whitelist đúng tên** phục vụ use case.
3. **Ứng dụng validate giá trị** theo schema/range.
4. **Process chạy dưới quyền tối thiểu**.
5. **Log không để lộ giá trị nhạy cảm**.
6. **Monitoring có kiểm tra kết quả thực**, không chỉ có tên biến.

### 15.1. Chọn tên tường minh thay vì wildcard rộng

Thay vì `SendEnv *` / `AcceptEnv *`, nếu thực sự cần locale, chỉ xem xét `LANG LC_*` trên phạm vi đã chấp thuận. Nếu app cần `APP_MODE`, chấp nhận đúng `APP_MODE` và kiểm tra giá trị được phép (ví dụ `readonly`, `report`), không biến đó thành quyền tùy ý chọn command/đường dẫn bí mật.

### 15.2. Cẩn thận với môi trường ảnh hưởng quá trình load code

Tên như `PYTHONPATH`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `BASH_ENV`, `ENV` hoặc `NODE_OPTIONS` có thể làm runtime chọn module, library hoặc startup code. Chấp nhận các biến này từ một client có thể làm suy yếu forced-command/restricted workflows.

### 15.3. Biến locale cũng nên được coi là input chưa tin cậy

Ngay cả `LANG` hoặc `LC_ALL` cũng có thể ảnh hưởng parser, regex và thư viện. Đừng dựa vào tên “locale” để bỏ validation với dữ liệu máy đọc, nhất là tool xử lý file, record separator hoặc date string từ đầu vào client.

### 15.4. Ngay cả SSH trusted connection cũng không đồng nghĩa trusted app config

Một user được phép SSH không nhất thiết được phép chọn bất kỳ ứng dụng nào hay đổi mọi runtime variable. Nên áp dụng nguyên tắc **least privilege** theo user/host/command và không nhầm authentication với authorization cho từng biến/config.

## 16. Quan sát chính sách máy khách mà không kết nối remote

Với OpenSSH client hỗ trợ `-G`, bạn có thể yêu cầu in cấu hình **sau khi áp các quy tắc matching phía client**:

```sh
# Chỉ đọc local SSH configuration, không mở SSH session:
ssh -G report-host
```

Output có thể dài, chứa tên user, proxy command, identity file paths hoặc host aliases; không dán nguyên văn vào log/ticket công khai.

### 16.1. Những dòng cần tìm trong output

```text
sendenv ...
setenv ...
user ...
hostname ...
port ...
proxyjump ...
requesttty ...
```

Tên field/format output tùy OpenSSH version. `ssh -G` cho bạn biết **client dự định cấu hình thế nào**, không chứng minh server chấp nhận `APP_MODE` hoặc app thấy biến cuối cùng.

### 16.2. Chỉ xem `SendEnv` không đủ

Nếu local config match nhiều khối `Host`/`Match`, thứ tự và semantics chọn option có thể tác động cấu hình hiệu lực. OpenSSH áp các quy tắc riêng cho từng option; không tự suy rằng một dòng trong `~/.ssh/config` cuối file chắc chắn thắng mọi khai báo phía trước.

### 16.3. Host alias không phải hostname thật

Một alias `report-host` có thể trỏ tới `report.internal.example` qua `HostName`, `ProxyJump` hoặc bastion. Khi debug, hãy xác định host/config entry thật được chọn, đồng thời tránh để lộ private DNS, tên tài khoản hoặc file key path trong báo cáo công khai.

### 16.4. `ssh -G` không thay access check

Lệnh không xác minh network, host key, authentication, server policy hoặc ability to execute remote command. Nó chỉ cung cấp bằng chứng về **cấu hình local** của SSH client cho host target.

## 17. Quan sát server policy: phân biệt thứ bạn được xem và thứ bạn cần quyền admin

Server OpenSSH phổ biến đọc cấu hình `sshd_config` và có thể chịu tác động của các `Include` hoặc `Match` blocks.

### 17.1. Không tự sửa server chỉ để kiểm thử một biến

Trước khi thay `AcceptEnv`, cần biết policy tổ chức, user/host match, các include files và tác động với hàng loạt phiên SSH. Một chỉnh sửa sai có thể làm ngừng truy cập remote hoặc mở rộng environment injection cho account bị hạn chế.

### 17.2. `sshd -T` đọc effective configuration khi được phép

Trên nhiều OpenSSH server, quản trị viên có thể dùng:

```sh
# Minh họa, chỉ chạy nếu được quyền quản trị/quan sát server:
# sshd -T
```

Lệnh có thể in cấu hình effective theo cú pháp server và tùy implementation; môi trường có `Match` còn có thể cần tham số `-C` để xét thông tin user/host/address phù hợp.

**Cẩn trọng:** `sshd -T` không chạy remote app, không chứng minh một session đã nhận biến nào; trên một số host cần đường dẫn executable/privileges cụ thể. Không xem output không có lỗi là giấy phép chỉnh `AcceptEnv`.

### 17.3. Match blocks làm policy khác nhau theo kết nối

Server có thể đặt chính sách theo account, nguồn kết nối, group hoặc điều kiện được hỗ trợ. Vì thế, user A có thể nhận `APP_MODE` trong khi user B không, ngay trên cùng host. Khi chẩn đoán, ghi rõ **remote account và connection context** thay vì nói chung “server accept biến”.

### 17.4. Windows OpenSSH server có nơi cấu hình khác

Trên Windows, OpenSSH Server do Windows cung cấp thường dùng file cấu hình máy chủ kiểu `C:\ProgramData\ssh\sshd_config`, không phải `/etc/ssh/sshd_config`. Dù file dùng cú pháp OpenSSH, default shell, profile, service identity và Windows environment semantics có thể khác Linux. Thao tác quản trị vẫn yêu cầu quyền thích hợp.

## 18. Kiểm tra một biến trong remote process với mức lộ dữ liệu tối thiểu

Khi có quyền chạy remote command trên máy đích, hãy dùng **giá trị không nhạy cảm** và kiểm tra đúng biến, thay vì in toàn bộ environment.

### 18.1. Với remote POSIX shell

```sh
# Chỉ là mẫu; thay host/user bằng nơi đã được phép:
# ssh -T reporter@trusted-host 'printf "APP_MODE=%s\n" "${APP_MODE-<unset>}"'
```

Kết quả `<unset>` nói rằng **process đang chạy câu lệnh** không thấy biến, nhưng chưa nói biến mất ở chặng nào.

### 18.2. Kiểm tra local trước khi so remote

```bash
printf 'local APP_MODE=%s\n' "${APP_MODE-<unset>}"
printenv APP_MODE
```

`printenv` là utility có mặt trên nhiều Unix-like OS nhưng không phải mọi shell/platform; lệnh thường trả nonzero nếu tên không tồn tại. Với CI, **không in giá trị secret**; chỉ xem tên/giá trị test được phép.

### 18.3. Một giá trị sentinel giúp phân biệt nguồn

Trong môi trường thử, chọn giá trị **không bí mật** và dễ nhận ra:

```bash
APP_MODE=env-probe-42
export APP_MODE

# Client còn cần SendEnv/SetEnv và server AcceptEnv đúng tên:
# ssh -o SendEnv=APP_MODE -T reporter@trusted-host \
#   'printf "remote APP_MODE=%s\n" "${APP_MODE-<unset>}"'
```

Nếu remote thấy `env-probe-42`, đó là bằng chứng tốt hơn so với nhìn một giá trị mặc định như `production`. Nhưng cần lưu ý app/shell trên server có thể cố ý đặt đúng giá trị trong test setup; kết luận cuối vẫn dựa trên kiểm chứng chính sách và luồng thực.

### 18.4. So phiên SSH không gửi biến và phiên có yêu cầu gửi

Một phép thử A/B hợp lý là dùng cùng account/host/command nhưng thay một option `SendEnv` hoặc `SetEnv` trong phạm vi connection. Tuy nhiên, cấu hình `SendEnv` có thể đã được cài ở file hệ thống; một phép thử “không ghi option” không chắc đồng nghĩa **tắt toàn bộ forwarding**. Kiểm tra bằng `ssh -G` và client options của bản OpenSSH đó.

### 18.5. Không in nguyên `env` để làm bằng chứng

`env` hoặc `printenv` không đối số có thể lộ secret hoặc proxy/password variables. Hãy log **tên biến và giá trị giả lập**, hoặc một Boolean “đã nhận/không nhận” trong test; tránh ghi giá trị thực vào CI logs hay ticket.

## 19. Khi remote application thấy giá trị khác với SSH session ban đầu

Giả sử request `APP_MODE=env-probe-42` đã được server chấp nhận nhưng app sau đó đọc `APP_MODE=readonly`. Một số nguyên nhân:

- Shell startup file export lại `APP_MODE`.
- Wrapper script chủ động đặt default.
- `sudo` lọc biến và app lấy default riêng.
- Service manager được gọi từ shell tạo process với environment khác.
- Container entrypoint hoặc runtime override.
- App nạp config file với precedence cao hơn environment.
- Tên biến trùng với một biến có chức năng riêng của framework.

### 19.1. Vị trí đo quan trọng hơn số lượng lệnh đo

`ssh host 'printenv APP_MODE'` đo environment ở **remote shell/process của lệnh đó**. Nếu ứng dụng thật được chạy qua `sudo -u appuser systemctl start ...`, giá trị app nhận có thể khác. Cần chẩn đoán trong **process thực thi nghiệp vụ**, không chỉ một SSH command gần giống.

### 19.2. Child process có thể thay environment cho cháu

Một wrapper có thể làm:

```sh
APP_MODE=readonly
export APP_MODE
exec /opt/example/bin/report
```

Khi đó giá trị đến từ wrapper, dù SSH env request ban đầu chứa giá trị khác. Không cố mở rộng `AcceptEnv` để chữa lỗi do wrapper của chính ứng dụng.

### 19.3. Cấu hình áp dụng theo thứ tự và thời điểm

Một shell/profile có thể đọc biến trước khi một startup hook cập nhật; một service đã khởi chạy trước khi thay config cũng có thể không nhận thay đổi. Environment là trạng thái theo **process lifecycle**, không phải biến chia sẻ toàn hệ thống được đồng bộ tức thời.

## 20. `sudo` và môi trường từ xa: hai lớp policy độc lập

Sau khi SSH server chấp nhận environment, command có thể chuyển identity qua `sudo`. Nhiều cấu hình `sudoers` có chính sách như `env_reset` hoặc danh sách giữ/loại biến.

```sh
# Minh họa chẩn đoán, không tự chạy sudo trên host không có quyền:
# ssh reporter@trusted-host 'id -u; sudo -n -u appuser id -u'
```

`sudo -n` chỉ định non-interactive: nếu cần password/prompt, nó thường **thất bại thay vì chờ input**. Lệnh vẫn thực hiện hành động có quyền nên chỉ chạy theo ủy quyền.

### 20.1. Vì sao `sudo -E` không phải giải pháp mặc định?

`sudo -E` cố giữ environment hiện tại khi policy cho phép, nhưng có rủi ro chuyển `PATH`/loader/runtime variables qua ranh giới đặc quyền. Chính sách sudo có thể từ chối. Không dùng nó để vượt security controls hoặc truyền toàn bộ local environment vào root process.

### 20.2. Tách quyền SSH khỏi quyền ứng dụng

User có quyền SSH vào host không mặc nhiên được phép khởi chạy app bằng root hoặc đọc secret. Server `AcceptEnv` không cấp thêm filesystem permissions. Khi app bị `Permission denied`, kiểm tra UID/GID/ACL/mount/service policy thay vì mở `AcceptEnv *`.

### 20.3. Từ SSH đến systemd service là một bước nữa

`ssh host 'systemctl start job.service'` chỉ yêu cầu service manager khởi động service; service đó thường nhận environment từ **unit/manager**, không phải toàn bộ environment của SSH shell. Muốn cấu hình service, dùng `Environment=`, `EnvironmentFile=`, credentials hoặc cơ chế deployment được quản trị, không mong `SendEnv` đi xuyên mọi lớp.

### 20.4. Từ SSH đến container cũng không có tự động forwarding

`ssh host 'docker exec ...'` hoặc một container orchestration action chạy trong environment do container runtime/launcher xác định. Biến client SSH nhận bởi remote shell không tự xuyên vào container trừ khi bạn truyền tường minh qua API/options và quyền của runtime.

## 21. Local PowerShell hoặc CMD: biến và quoting khác Bash

OpenSSH client `ssh.exe` có thể chạy từ Windows Terminal, PowerShell hoặc CMD. Nhưng **lệnh được shell local phân tích trước** khi được gửi tới SSH client.

### 21.1. PowerShell set environment cho process con

```powershell
$env:APP_MODE = 'readonly'

# Kiểm tra local process:
$env:APP_MODE

# Minh họa, không kết nối nếu host chưa được phép:
# ssh.exe -o SendEnv=APP_MODE reporter@trusted-host 'printenv APP_MODE'
```

`$env:APP_MODE` là biến environment của process PowerShell; một child `ssh.exe` mới tạo có thể kế thừa giá trị. Nhưng server vẫn phải cho phép `APP_MODE` qua `AcceptEnv`; remote command `printenv` chỉ phù hợp khi remote là Unix-like có utility ấy.

### 21.2. CMD có cú pháp riêng

```bat
set "APP_MODE=readonly"
echo %APP_MODE%

rem Chỉ minh họa, server cần AcceptEnv:
rem ssh.exe -o SendEnv=APP_MODE reporter@trusted-host "printenv APP_MODE"
```

CMD expansion như `%APP_MODE%` không phải syntax trong Bash; PowerShell dùng `$env:APP_MODE`. Nếu chuỗi remote command được xử lý bởi shell khác, phải xây lại quoting theo **local + remote parser**.

### 21.3. Environment dạng User/Machine trên Windows

Windows có các nơi lưu giá trị environment theo user và machine cho những process được tạo về sau theo cơ chế OS. Chúng **không tự đồng bộ** với mọi terminal/process đã chạy và không biến biến local thành remote. Một Windows SSH server service có thể có startup environment khác PowerShell terminal của user.

### 21.4. PowerShell local gửi command tới Windows PowerShell remote

Nếu server SSH trên Windows được cấu hình dùng PowerShell làm default shell, command:

```powershell
# Chỉ mẫu khái niệm; quote tùy default shell thực tế:
# ssh.exe account@windows-host '$env:APP_MODE'
```

được hiểu theo remote PowerShell syntax khi default-shell configuration thực sự như vậy. Câu lệnh POSIX `printenv APP_MODE` hoặc `printf "%s\n" "$APP_MODE"` **không tương đương** trong PowerShell. Không khẳng định server là Windows thì default shell chắc chắn là PowerShell: nó có thể là CMD hoặc executable khác theo cấu hình.

### 21.5. Trong PowerShell, `&` khác trong CMD

```powershell
& 'C:\Tools\report.exe' '--mode' 'readonly'
```

Dấu `&` trong PowerShell là call operator; CMD dùng `&` để nối command. Khi viết remote command string nhiều lớp, đừng dịch cú pháp theo hình thức ký tự.

## 22. Windows OpenSSH server: policy SSH và môi trường Windows đều phải được xét

Trên một Windows host có OpenSSH Server:

- File server configuration thường được quản trị dưới `C:\ProgramData\ssh\sshd_config`.
- SSH service có lifecycle và access token của Windows service.
- Remote user có thể có user profile và environment variables theo account/logon.
- Default shell của SSH có thể được cấu hình, không nhất thiết giống shell mở trong Windows Terminal.
- NTFS ACL và Windows filesystem paths là nguồn quyền/path thực tế.
- Locale/culture và code page không cùng semantics POSIX `LANG`/`LC_*`.

### 22.1. `LANG` không buộc .NET culture đổi theo

`LANG=vi_VN.UTF-8` truyền qua SSH đến Windows process không có nghĩa `Get-Culture` của PowerShell tự đổi hoặc file I/O tự là UTF-8. Một ứng dụng native POSIX-like có thể hiểu `LANG`, trong khi một .NET application dùng culture settings riêng.

### 22.2. PowerShell dùng `Get-Culture` để xem culture

```powershell
Get-Culture
Get-UICulture
$env:LANG
$env:LC_ALL
```

Các phép đọc trên không đòi sửa environment, nhưng không nên dump toàn bộ environment khi có secret. `Get-Culture` phản ánh culture của runtime PowerShell theo cơ chế của nó, không phải chứng cứ `AcceptEnv LANG` đã hoạt động.

### 22.3. Environment path trên Windows cần quyền tệp đúng

Một job chạy dưới Windows SSH account có thể đọc `C:\Users\Account\...` nhưng không đọc được `C:\ProgramData\App\Secrets` theo NTFS ACL. `AcceptEnv` không thể tự cấp quyền đọc file. Cần kiểm tra account/token, thư mục cha, DACL, share permissions và service policy.

### 22.4. Không áp lệnh Linux nguyên văn trên Windows

`locale -a`, `printenv`, `id -u`, `/bin/sh` hoặc `sudo -u` không mặc định có trên Windows OpenSSH server. Hãy chọn công cụ theo OS/runtime đích và thử bằng process thực.

## 23. Agent forwarding, X11 forwarding, port forwarding không phải `SendEnv`

Có nhiều tính năng tên “forwarding” trong SSH; cần giữ rõ trust boundary:

| Tính năng | Mục đích | Có phải `SendEnv`/`AcceptEnv`? |
| --- | --- | --- |
| Environment forwarding | Đề nghị tên/giá trị cho remote session | **Có** |
| SSH agent forwarding (`-A`) | Cho remote truy cập chức năng agent qua channel phù hợp | Không |
| X11 forwarding (`-X`/`-Y`) | Chuyển X11 traffic và môi trường liên quan | Không |
| Local/remote port forwarding (`-L`/`-R`) | Chuyển TCP/Unix-socket connections | Không |
| ProxyJump (`-J`) | Đi tới target qua jump host | Không phải cơ chế copy environment |
| `scp` / `sftp` | Truyền file qua protocol tương ứng | Không phải biến môi trường theo mặc định |
| stdin/stdout của `ssh` | Luồng data của remote command | Không tự thành environment |

### 23.1. `SSH_AUTH_SOCK` không chỉ là tên cần `AcceptEnv`

Khi SSH agent forwarding được bật và phía server hỗ trợ, remote session có thể nhận biến socket path `SSH_AUTH_SOCK` để sử dụng channel tới agent. Đó là cơ chế agent forwarding riêng, không phải bằng chứng server chấp nhận mọi biến qua `AcceptEnv`.

**An toàn:** Chỉ bật agent forwarding khi thực sự cần và tin tưởng remote host, vì remote bên bị chiếm quyền có thể sử dụng agent channel trong phạm vi session theo khả năng được cấp. Đừng bật `-A` chỉ để làm `APP_MODE` xuất hiện.

### 23.2. `DISPLAY` liên quan X11 không chứng minh `SendEnv`

Biến `DISPLAY` có thể được thiết lập theo X11 forwarding/remote display setup. Nó không có nghĩa biến `LANG` hay `APP_MODE` cũng được phép truyền. Đừng gộp mọi biến “nhìn thấy ở remote” thành cùng một nguồn SSH env request.

### 23.3. Jump host không tự copy các biến như một shell

Với `ssh -J jump target`, jump host có thể chỉ đóng vai trò transport/proxy tới target, không phải một session shell mà bạn có thể kỳ vọng đọc environment. Chính sách `SendEnv` client và `AcceptEnv` **server đích** vẫn cần được xét theo kết nối/session thực tế.

### 23.4. File transfer không phải env config

`scp` và `sftp` chuyển nội dung file theo cơ chế riêng; không xem chúng là cách “export biến từ local sang remote”. Ngược lại, gửi một file `.env` chưa tin cậy rồi `source` trên server là rủi ro thực thi code, không phải cấu hình an toàn.

## 24. Luồng I/O và mã thoát khi chạy command từ xa

SSH remote command vừa liên quan environment vừa liên quan **stream semantics**.

### 24.1. Đầu ra ở remote có thể đến local stdout/stderr

```sh
# Chỉ minh họa syntax:
# ssh -T reporter@trusted-host 'printf "status=ok\n"'
```

Khi remote command chạy, output có thể được chuyển về local qua SSH channel. Nếu startup script in banner, các dòng phụ có thể làm parser local hiểu sai dữ liệu máy đọc.

### 24.2. `-T` và `-n` xử lý hai thứ khác nhau

- `ssh -T`: không yêu cầu pseudo-terminal.
- `ssh -n`: redirect stdin từ `/dev/null` theo cơ chế OpenSSH client, hữu ích khi không muốn SSH đọc stdin của một vòng lặp.
- `ssh -t`: yêu cầu pseudo-terminal.

`-n` không phải cách “cấm biến môi trường” và `-T` không phải cách “tắt stdout”. Chọn option theo yêu cầu input/terminal thực.

### 24.3. SSH có thể đọc mất input của vòng lặp

Với Bash local:

```bash
# Minh họa, không chạy từ danh sách host chưa xác minh:
# while IFS= read -r host; do
#   ssh -n -T "$host" 'printf "reachable\n"'
# done < hosts.txt
```

Nếu không tách stdin, một `ssh` child có thể đọc dữ liệu từ `hosts.txt` mà parent loop còn cần. `-n` giảm vấn đề đó. Trong automation thật, cần validate host list/known-host trust và xử lý status/timeout, không chạy tùy ý host do user nhập.

### 24.4. Exit status của SSH không luôn là status của ứng dụng

OpenSSH `ssh` thường trả exit status của remote command nếu thực thi được, hoặc giá trị **255** khi có lỗi kết nối/SSH. Remote application cũng có thể chủ động trả 255, nên **không thể phân biệt mọi trường hợp chỉ từ con số 255**.

Các nguyên nhân lỗi transport gồm network timeout, host key verification failure, authentication, channel request failure hoặc server disconnect. Không đổ tất cả thành “script remote exit 255”.

### 24.5. Kiểm tra status ngay trong Bash

```bash
# Chỉ mẫu kiểm tra, không tự kết nối host:
# ssh -T reporter@trusted-host 'exit 7'
# status=$?
# printf 'ssh status=%s\n' "$status"
```

`$?` là exit status của command ngay trước trong shell. Nếu bạn chen `echo`, `grep` hoặc pipeline trước lúc lưu status, giá trị có thể bị thay.

### 24.6. Kiểm tra status trong PowerShell

```powershell
# Mẫu với host được phép:
# ssh.exe -T reporter@trusted-host 'exit 7'
# $code = $LASTEXITCODE
# Write-Output "ssh status=$code"
```

`$LASTEXITCODE` của PowerShell phản ánh native executable gần nhất; không nhầm với Boolean `$?`. Trong CMD, ứng dụng có thể đọc `%ERRORLEVEL%` với ngữ cảnh expansion riêng. Mọi automation cần propagating status đúng shell.

### 24.7. Pipeline có thể che lỗi của SSH

```bash
# Không kiểm tra chỉ status của grep rồi suy SSH đã thành công:
# ssh reporter@trusted-host 'some-command' | grep 'ok'
```

Trong nhiều shell, pipeline status mặc định dựa trên command cuối. Với Bash, `pipefail` có thể giúp phát hiện stage lỗi, nhưng vẫn cần phân biệt network, authentication và application exit. Không coi một mẫu `grep` trên message text là machine-readable API.

## 25. Độ tin cậy: timeout, retry và tính lặp lại

Truyền environment thành công không bảo đảm command thành công; network có thể ngắt, app có thể chạy dở hoặc remote host có thể restart.

### 25.1. Timeout cần có ở nhiều lớp

- SSH connect timeout khi không thể thiết lập kết nối.
- Timeout giữ session/network ở client hoặc hệ thống phù hợp.
- Application timeout cho API/database trong remote.
- Job deadline/kill policy ở CI/scheduler.
- Thời gian xử lý cleanup và cách ghi nhận partial outputs.

Một option SSH `ConnectTimeout` thường liên quan giai đoạn kết nối, không tự là giới hạn cho toàn bộ thời gian thực thi remote command.

### 25.2. Retry có thể làm tác vụ chạy hai lần

Nếu SSH channel mất trước khi client nhận response, remote app có thể đã commit dữ liệu. Chạy lại theo retry mù quáng có thể gây xử lý trùng. Với operation có side effect, dùng **idempotency key**, transaction/checkpoint và kiểm tra trạng thái nghiệp vụ.

### 25.3. Không tin SSH success chỉ vì có output

Một remote script có thể in `success` rồi sau đó lỗi và exit nonzero; hoặc wrapper nuốt exit code của child. Cần kết hợp status, structured output và hậu điều kiện từ phía đích.

### 25.4. Logging nên tách transport errors và application errors

Ghi gọn ba lớp: connection/authentication, remote command launch, remote application result. Không log private key, secret environment, authentication token, full verbose trace của host không được phép.

## 26. Playbook chẩn đoán biến không xuất hiện trên remote

Khi thấy `APP_MODE` ở local nhưng không có ở remote, hãy đi theo chuỗi bằng chứng:

### Bước 1 — Xác định nơi đang chạy lệnh

Ghi rõ local OS/shell, OpenSSH client version, remote OS/default shell và command thực. Một mẫu Bash remote không phù hợp nếu remote default shell là PowerShell.

### Bước 2 — Biến có tồn tại trong local SSH client environment không?

Trong Bash, xem tên không bí mật:

```bash
printf 'APP_MODE=%s\n' "${APP_MODE-<unset>}"
```

Trong PowerShell:

```powershell
$env:APP_MODE
```

Nếu chưa có biến, `SendEnv` không tự tạo giá trị. Kiểm tra export/inheritance khi SSH được launch từ CI, IDE hoặc script khác.

### Bước 3 — Client có thực sự yêu cầu gửi tên đó không?

Xem `SendEnv` hoặc `SetEnv` hiệu lực cho host alias. Có thể dùng `ssh -G host` theo quyền và tránh chia sẻ output nhạy cảm. Đừng chỉ đọc một khối `Host` trong file nếu nhiều file/Match rules tham gia.

### Bước 4 — Server có chấp nhận tên đó không?

Xem policy `AcceptEnv` của **sshd server đích**, kể cả `Include`/`Match` áp dụng theo user/connection. Bước này có thể cần quản trị viên; không sửa hoặc reload server khi chưa được phép.

### Bước 5 — Kiểm tra giá trị trong một remote process tối giản

Chạy một command đọc biến không bí mật trong shell tương thích, ví dụ `printf`/`printenv` ở POSIX hoặc `$env:APP_MODE` trong PowerShell remote. Phân biệt *unset* với *empty value* nếu nghiệp vụ quan trọng.

### Bước 6 — Xác minh lớp shell/PAM/wrapper

Nếu server accept nhưng remote value khác, đo trong context trước/sau startup hoặc wrapper **khi được phép**. Kiểm tra login shell, non-interactive mode, `sudo` và app config precedence.

### Bước 7 — Kiểm tra process ứng dụng thật

Một process qua systemd, container, task scheduler hoặc `sudo` có thể nhận environment khác SSH shell. Xác minh trong process nghiệp vụ, không chỉ `ssh host 'printenv'`.

### Bước 8 — Kiểm tra hậu điều kiện

Sau sửa, application có dùng đúng config không, đúng executable path không, mã thoát thế nào, output hợp lệ không? Không dừng ở kết luận “remote đã thấy APP_MODE”.

## 27. Ma trận lỗi phổ biến và tầng nguyên nhân

| Quan sát | Lớp nghi ngờ | Bằng chứng tiếp theo |
| --- | --- | --- |
| Local `APP_MODE` có, remote unset | SendEnv/AcceptEnv/inheritance | `ssh -G` và policy server |
| Client có `SendEnv`, server không có `AcceptEnv` | Chính sách máy chủ | Hỏi quản trị viên xem whitelist |
| Client không export biến trong shell | Process environment local | Kiểm tra export/child process |
| Remote `LANG` khác local | PAM/server/default/override | Xem nguồn trên remote |
| Remote báo locale không được hỗ trợ | Locale không cài trên host | `locale -a` tại remote |
| `LC_ALL=C` khiến `LANG` không tác dụng | Locale precedence | Xem category và override |
| Có `APP_MODE` trong SSH shell, app không thấy | `sudo`/systemd/container/app | Đo trong app process |
| Remote command qua SSH khác interactive login | Startup modes/shell | Xem shell và startup |
| `python` khác máy local | PATH/OS/runtime | Interpreter absolute path |
| Windows remote không hiểu `printenv` | Default shell Windows | PowerShell `$env:NAME` hoặc CMD syntax |
| SSH không có `TERM` khi `-T` | Không PTY hoặc nguồn khác | Xem request TTY/TERM |
| `AcceptEnv` cho phép nhưng stdout lỗi JSON | Startup banner/profile | Tách machine output khỏi banner |
| `ssh -vvv` thấy key/auth thất bại | SSH transport/auth | Không đổ lỗi environment |
| Client dùng ProxyJump, giá trị remote khác | Session đích/policy | Kiểm tra target host, không chỉ bastion |
| SSH exit 255 | Transport hoặc remote exit 255 | Xem stderr/connection logs |
| SSH loop bỏ qua nhiều host | Child SSH đọc stdin | Dùng `-n` khi phù hợp |
| Script remote ghi nhầm file | CWD/config path/permissions | Đọc working dir và path tuyệt đối |
| Job chạy hai lần sau retry | Side effect/idempotency | Business key, checkpoint |
| Credential lộ trong debug | Verbose logs/env dump | Redact, rotate theo policy |

### 27.1. Không sửa đúng một biến bằng mở toàn bộ whitelist

Một nhu cầu `LANG` không biện minh `AcceptEnv *`; một nhu cầu `APP_MODE` không biện minh chuyển `PATH`, `LD_PRELOAD` hoặc `BASH_ENV`. Thay đổi policy ở server có phạm vi rộng, nên nên có review và kế hoạch rollback.

### 27.2. “Permission denied” không tự là lỗi `AcceptEnv`

SSH authentication thành công nhưng remote process bị `Permission denied` khi mở file? Khả năng là UID/GID/ACL/mount. `AcceptEnv` chọn biến, không cấp filesystem rights.

### 27.3. Một phép thử remote tốt có status rõ

Với phép thử giá trị, hãy dùng sentinel không bí mật, xác minh cả stdout và status, và chỉ test trên host/account được phép. Không tạo biến mang tên credential thật chỉ để chứng minh forwarding.

## 28. CI/CD và automation: truyền cấu hình thế nào cho dễ tái hiện?

Một pipeline local có thể chạy:

```text
CI runner
  ├─ chọn SSH client, host key, remote account
  ├─ lấy config không bí mật từ job configuration
  ├─ yêu cầu env forwarding nếu policy cho phép
  └─ chạy remote command hoặc deploy action
                  |
                  v
        Remote sshd + policy
                  |
                  v
        Remote shell / service / container
                  |
                  v
          Application runtime
```

### 28.1. Phải chọn **đích nhận cấu hình**

Nếu application chạy trực tiếp trong SSH session, việc chuyển một biến không bí mật có thể hợp lý. Nếu application chạy qua systemd service, Kubernetes workload hoặc Windows Service, hãy đưa cấu hình qua **cơ chế của chính runtime đích** — không trông chờ SSH session environment được kế thừa.

### 28.2. Đảm bảo client có config được cấp cho job

CI runner có thể không có `~/.ssh/config` của developer, không đọc `~/.bashrc` và không export các biến được set trong shell step trước nếu pipeline tách process/session. Dùng job configuration rõ và xác minh environment của **process ssh thật**.

### 28.3. Dùng absolute executable path cho bước quan trọng

Thay vì để remote `PATH` quyết định một binary có quyền ghi dữ liệu quan trọng, chọn tool version/path theo deployment contract. Trong shell POSIX:

```sh
# Ví dụ không thực thi, remote path phải thuộc môi trường được quản lý:
# ssh -T reporter@trusted-host '/opt/example-app/.venv/bin/python -m app.report'
```

Path trên chỉ minh họa; app thực có thể cần working directory, config, credential, network và permission.

### 28.4. Định dạng output máy đọc phải ổn định

Đối với status hay kết quả truyền về CI, ưu tiên JSON/structured format, status code và thời gian UTC/offset. Locale/encoding được truyền từ developer có thể thay thứ tự sort, số thập phân và messages; không dựa vào parser đọc thông điệp `Success` đã được bản địa hóa.

### 28.5. CI secrets không nên truyền bằng `SetEnv` command line

Command-line arguments, shell history, job logs, debug output và process inspection có thể làm lộ secret. Nếu phải chuyển secret, dùng cơ chế được phê duyệt: secret manager, host credentials service, short-lived token với scopes giới hạn, hoặc kênh protocol/app được thiết kế bảo vệ dữ liệu theo threat model. SSH encryption không loại trừ việc secret xuất hiện trong logs/process.

### 28.6. Không vô hiệu kiểm tra host key cho tiện

Trước khi gửi command hoặc data, SSH client cần xác thực **đúng máy chủ** theo host-key trust policy. Bỏ kiểm tra host key bằng các option không an toàn có thể làm session nói chuyện với máy không mong muốn, kéo theo lộ environment/data và thực thi command ở nhầm host.

## 29. Hợp đồng truyền biến nên viết thành bảng, không thành giả định ngầm

Một deployment contract có thể định nghĩa:

| Tên | Ai sở hữu? | Được chuyển qua SSH? | Ai validate? | Dùng bởi |
| --- | --- | --- | --- | --- |
| `LANG` | User/session preference | Có thể, khi server cho phép | OS/app đối với locale name | Output human-readable |
| `LC_TIME` | User/session preference | Có thể, có điều kiện | Locale subsystem/app | Date presentation |
| `APP_MODE` | Deployment configuration | Theo whitelist tường minh hoặc config remote | App schema | App runtime |
| `APP_CONFIG` | Deployment/application | Ưu tiên config cố định phía server | Path validator/permissions | App runtime |
| `PATH` | Remote runtime administrator | Không gửi tùy tiện từ local | Launcher/toolchain policy | Command lookup |
| `PYTHONPATH` | Runtime/application owner | Không gửi từ untrusted client | Runtime/module policy | Import lookup |
| `TOKEN` | Secret manager | Không gửi qua ví dụ env debug | Secret delivery policy | Protected app |

### 29.1. Phân loại theo ownership

- **User preference:** locale/display, có thể truyền khi an toàn và mong muốn.
- **Deployment config:** nên được quản lý theo version và permission của target.
- **Runtime internals:** PATH, loader, startup hooks nên do server/runtime quản lý.
- **Secret:** dùng credential delivery riêng, không chụp vào environment log.
- **Protocol data:** truyền qua structured request/arguments/stdin/API, không lạm dụng environment cho payload lớn.

### 29.2. Quy tắc dễ kiểm tra nhất: một biến, một nguồn

Nếu `APP_MODE` có thể được đặt đồng thời bởi client `SetEnv`, server `SetEnv`, shell profile, container `ENV` và app config, việc debug precedence sẽ khó. Chọn một nguồn sở hữu và **tài liệu hóa những override cho phép**.

### 29.3. Không thiết kế giao thức dựa trên thông báo SSH debug

Output `ssh -v`/`-vvv` phục vụ debugging và thay đổi theo version. Không parse các dòng debug để xác định “biến đã được chấp nhận” như giao thức bền vững. Dùng test application/sentinel, SSH policy và application output có schema rõ.

## 30. Bảo mật và khả năng kiểm tra theo từng ranh giới

Một review nhanh cho hệ thống gồm remote SSH:

1. **Client trust:** executable `ssh` và config client có nguồn tin cậy không?
2. **Host identity:** host key được xác minh đúng server chưa?
3. **User authentication:** account/key có quyền phù hợp và không dùng quá đặc quyền?
4. **Forwarded names:** SendEnv/SetEnv có tối thiểu không?
5. **Server authorization:** AcceptEnv theo whitelist, Match blocks phù hợp không?
6. **Value validation:** ứng dụng có kiểm tra format/path/range không?
7. **Remote startup:** shell/PAM/service/container có override rõ ràng không?
8. **Filesystem/OS rights:** process có quyền đúng, không phải mở tất cả?
9. **Output/status:** remote stderr/exit được ghi lại mà không lộ secret không?
10. **Replay/idempotency:** job bị network disconnect có cơ chế xác nhận kết quả trước retry không?

### 30.1. Tách transport security và process security

SSH xác thực và mã hóa kết nối theo thiết lập. Nhưng nếu user có quyền gửi command tùy ý và app dùng environment làm source code path, một biến được truyền vẫn có thể dẫn đến behavior không mong muốn. Cần permission boundaries và validation **trên máy chủ**.

### 30.2. Chọn nơi lưu giá trị không bí mật hợp lý

Locale preference phù hợp khi truyền theo session. Cấu hình ứng dụng mang tính bền vững thường phù hợp hơn với config file/service manager trên server. Secret có lifetime ngắn cần cơ chế riêng theo policy; đừng biến tất cả thành `AcceptEnv` rộng để “đồng bộ môi trường”.

### 30.3. Khả năng kiểm tra không có nghĩa ghi lại mọi giá trị

Một log tốt có thể ghi: “client yêu cầu `APP_MODE`, server whitelist tên đó, app chọn mode `readonly`, job exit 0” khi các giá trị được phép. Không cần in raw environment, key material, tokens hoặc config nhạy cảm để đạt khả năng audit.

## 31. Bài thực hành có đáp án

Các bài tập sau chủ yếu là **phân tích tình huống**. Không yêu cầu người học đăng nhập máy chưa được phép, thay `sshd_config`, reload SSH server hoặc truyền credential thật. Các hostnames như `trusted-host` và `report-host` là placeholders; các command có kết nối chỉ được chạy trong sandbox/host được quản trị cho phép.

### Bài A — Local export là đủ để remote thấy biến?

```bash
APP_MODE=report
export APP_MODE
# ssh reporter@trusted-host 'printenv APP_MODE'
```

**Đáp án:** Không. `export` chỉ cấp biến cho child process local như `ssh`. Cần client yêu cầu gửi (`SendEnv` hoặc `SetEnv`) và server `AcceptEnv` đúng tên, rồi kiểm tra các lớp override.

### Bài B — Client `SendEnv` nhưng server không `AcceptEnv`

Client có `SendEnv APP_MODE`, server chỉ có `AcceptEnv LANG LC_*`.

**Đáp án:** `APP_MODE` thường bị từ chối qua SSH env request vì không nằm trong whitelist server. Không nên mở `AcceptEnv *` chỉ để sửa nó; cần review có cho phép `APP_MODE` hay không.

### Bài C — Server cho phép nhưng client không yêu cầu gửi

Server có `AcceptEnv APP_MODE`; local có `APP_MODE=report` nhưng client không `SendEnv APP_MODE` và không `SetEnv`.

**Đáp án:** Không có request SSH tương ứng từ client; server whitelist không tự copy giá trị. Remote app vẫn có thể có `APP_MODE` từ nguồn khác, cần phân biệt.

### Bài D — `SendEnv LC_TIME` nhưng local unset

```bash
unset LC_TIME
# Client config: SendEnv LC_TIME
```

**Đáp án:** Client không tự sinh giá trị locale vì có `SendEnv`. Nếu biến không hiện diện trong environment client, không có giá trị ấy để yêu cầu gửi.

### Bài E — `SetEnv` có bỏ qua server policy không?

```sshconfig
Host report-host
    SetEnv APP_MODE=readonly
```

**Đáp án:** Không. `SetEnv` cũng tạo environment request; server vẫn quyết định chấp nhận `APP_MODE` theo `AcceptEnv`.

### Bài F — `LANG` xuất hiện ở remote chứng minh chuyển từ local?

**Đáp án:** Không. Locale có thể đến từ server, PAM, account profile hoặc startup file. Cần test sentinel và chính sách thực, không suy từ một giá trị mặc định.

### Bài G — `AcceptEnv` có validate giá trị không?

Server `AcceptEnv LC_TIME`; client gửi `LC_TIME=not-a-real-locale`.

**Đáp án:** Whitelist này lọc **tên biến**, không chứng minh giá trị là locale hợp lệ. Remote `locale -a` hoặc app validation mới giúp xác định khả dụng.

### Bài H — `LC_ALL=C` và `LANG=vi_VN.UTF-8`

Remote shell có `LC_ALL=C` và nhận `LANG=vi_VN.UTF-8`.

**Đáp án:** Trên POSIX locale, `LC_ALL` không rỗng thường override `LANG` và category riêng. App có thể tiếp tục dùng locale `C` dù đã nhận `LANG`.

### Bài I — Server không có locale local

Client `LANG=en_US.UTF-8`; remote image chỉ có `C`/`POSIX`.

**Đáp án:** AcceptEnv không tự cài locale. App có thể báo unsupported locale/fallback. Cấu hình locale được hỗ trợ trên image hoặc dùng giá trị tương thích theo requirement; không sửa global locale mù quáng.

### Bài J — `TERM` không được liệt kê trong `AcceptEnv` nhưng vẫn xuất hiện

SSH session có PTY và remote nhận `TERM=xterm-256color`.

**Đáp án:** OpenSSH xử lý `TERM` theo yêu cầu PTY riêng trong những trường hợp phổ biến. Không suy server `AcceptEnv *` hoặc mọi biến khác đều được nhận.

### Bài K — `ssh -T` có xóa `TERM` trong mọi trường hợp?

**Đáp án:** Không. `-T` vô hiệu yêu cầu PTY, nên cơ chế TERM gắn PTY có thể không hoạt động; nhưng remote shell/profile có thể set `TERM` từ nguồn khác.

### Bài L — `ssh -t` có làm output machine-readable đáng tin hơn?

**Đáp án:** Không. PTY có thể đổi newline, buffering, signals và stream behavior. Với stdout JSON/CSV, thường không cần TTY nếu app hỗ trợ non-interactive mode.

### Bài M — `APP_MODE=readonly ssh host command` đang set biến ở đâu?

**Đáp án:** Ở environment của **local ssh process**. Biến chưa chắc qua server; cần forwarding policy hoặc một cách cung cấp config remote riêng.

### Bài N — Remote command tự đặt biến

```sh
# ssh reporter@trusted-host 'APP_MODE=readonly /usr/bin/printenv APP_MODE'
```

**Đáp án:** Đây là assignment do **remote POSIX shell** xử lý, khác request SSH `SendEnv`. Nó không chứng minh `AcceptEnv APP_MODE` đã cho phép gì.

### Bài O — Local nháy kép và biến chứa dấu nháy

Người viết ghép `"$APP_MODE"` local vào chuỗi remote shell command.

**Đáp án:** Giá trị có thể bị local expand rồi thành code/quote ở remote, gây lỗi parsing hoặc injection. Không ghép input chưa tin cậy vào shell command string; dùng argv/data channel/schema phù hợp.

### Bài P — SSH local chạy bằng PowerShell, remote Linux

```powershell
$env:APP_MODE = 'readonly'
# ssh.exe -o SendEnv=APP_MODE reporter@trusted-host 'printenv APP_MODE'
```

**Đáp án:** PowerShell set env cho child `ssh.exe` theo cơ chế Windows; server vẫn cần `AcceptEnv`. Remote `printenv` là utility Unix-like, không phải PowerShell cmdlet.

### Bài Q — Remote Windows không hiểu `printenv`

**Đáp án:** Default shell có thể là Windows PowerShell/CMD. Dùng cú pháp phù hợp như `$env:APP_MODE` trong PowerShell, hoặc `%APP_MODE%` trong CMD; xác định server shell trước khi viết câu lệnh.

### Bài R — `ssh -G report-host` có kiểm tra server `AcceptEnv` không?

**Đáp án:** Không. Nó chủ yếu in cấu hình effective **phía client** mà không lập session; server policy/acceptance cần bằng chứng riêng.

### Bài S — `sshd -T` cho biết application đã nhận biến nào?

**Đáp án:** Không. Lệnh hỗ trợ quan sát server configuration theo implementation, không phải bản ghi environment cuối của một application process. Cần kiểm tra context/`Match` và process thật.

### Bài T — `AcceptEnv *` có an toàn vì SSH đã mã hóa?

**Đáp án:** Không. Transport encryption không làm các biến PATH/loader/startup code trở thành input an toàn; server vẫn cần whitelist theo quyền và application validation.

### Bài U — `PermitUserEnvironment` giống `AcceptEnv`?

**Đáp án:** Không. Một bên cho phép nguồn user environment tại máy chủ theo policy, bên kia nhận một số tên từ SSH client request. Cả hai cần đánh giá threat model riêng.

### Bài V — Remote script thấy `APP_MODE`, nhưng `sudo` app không thấy

**Đáp án:** `sudo` có policy lọc biến như `env_reset`. Biến được chấp nhận bởi SSH không tự vượt ranh giới đặc quyền. Không sử dụng `sudo -E` để lách policy; cung cấp config cho service qua phương thức được quản trị.

### Bài W — SSH shell thấy biến, systemd service không thấy

**Đáp án:** Service manager tạo process với unit/manager environment riêng. `ssh host 'systemctl start service'` không tự chuyển mọi biến của SSH shell vào service.

### Bài X — SSH tới container host, app container không có `LANG`

**Đáp án:** Container process được launcher/runtime tạo environment riêng. Biến trong SSH session của host không tự trở thành biến trong container; cấu hình container theo policy, kiểm tra locale có sẵn trong image.

### Bài Y — Local `PATH` được chuyển vào remote Linux

Local Windows `PATH=C:\Tools;...`, remote POSIX parser cần dấu `:`.

**Đáp án:** Không nên forward PATH tùy ý. Hai OS có conventions khác; PATH local có thể làm remote command lookup sai hoặc tạo rủi ro executable hijacking.

### Bài Z — `PYTHONPATH` được chuyển vì server cho phép wildcard

**Đáp án:** Python có thể import module từ path không mong muốn. Một policy `AcceptEnv *` hoặc wildcard quá rộng gây nguy cơ về code-loading. Dùng runtime/env được server quản lý.

### Bài AA — `SSH_AUTH_SOCK` xuất hiện nghĩa là server `AcceptEnv SSH_AUTH_SOCK`?

**Đáp án:** Không. Agent forwarding có channel/cơ chế riêng; socket path có thể được set khi agent forwarding. Đây không phải bằng chứng SSH env request được chấp nhận.

### Bài AB — ProxyJump đã chuyển environment của bastion chưa?

**Đáp án:** Không suy như vậy. Bastion có thể chỉ vận chuyển kết nối tới target; policy của SSH session cuối cần xét theo client và SSH server đích. Không coi bastion shell là một bước auto-export.

### Bài AC — `ssh -n` dùng trong vòng lặp để làm gì?

**Đáp án:** Nó giúp tránh SSH child đọc stdin mà parent loop cần dùng, theo cơ chế OpenSSH client. Nó không ngăn SSH gửi env requests và không đồng nghĩa `-T`.

### Bài AD — SSH exit status 255 là gì?

**Đáp án:** Thường là lỗi SSH/transport/authentication theo OpenSSH, nhưng remote program cũng có thể chủ động exit 255. Cần đối chiếu stderr, logs và connection state, không dựa con số duy nhất.

### Bài AE — Một SSH command có output `Success` nhưng status khác 0

**Đáp án:** Text không thay exit contract. Có thể command in thành công rồi lỗi bước sau; ứng dụng hoặc wrapper phải propagating status đúng, client kiểm tra hậu điều kiện nghiệp vụ.

### Bài AF — SSH command gõ trực tiếp làm việc, CI job lại không

**Đáp án:** CI runner có local environment, config, HOME, PATH, SSH identity, host-key policy và shell khác; đo ở process SSH của CI, không đo ở terminal developer.

### Bài AG — Local `.bashrc` có `export APP_MODE=readonly`, remote command không thấy

**Đáp án:** `.bashrc` của local có thể không được nạp bởi CI shell; remote shell cũng không tự nhận local variables. Kiểm tra local export, client SendEnv và server AcceptEnv, cùng startup của remote command.

### Bài AH — Vì sao không `env` toàn bộ trên remote khi debug?

**Đáp án:** Có thể lộ tokens, proxy passwords, account paths và secret parameters vào logs. Hãy dùng sentinel hoặc chỉ quan sát biến không nhạy cảm.

### Bài AI — Có thể truyền token bằng `SetEnv TOKEN=...` không?

**Đáp án:** Không chọn làm phương án mặc định. Argument/config/log/process inspection có thể làm lộ token, và SSH env policy không phải secret manager. Dùng cơ chế credential delivery được tổ chức phê duyệt.

### Bài AJ — Cách chứng minh đã khắc phục đúng nguyên nhân

**Đáp án:** Xác minh client có biến và request; server whitelist đúng tên; remote session thực nhận giá trị test; lớp shell/`sudo`/service không override ngoài ý muốn; app chạy đúng executable, trả status hợp lệ và đạt hậu điều kiện. Không chỉ nhìn một dòng `printenv`.

## 32. Câu hỏi tự kiểm tra

1. **Truyền biến qua SSH có tự động khi local `export` không?** Không; còn client request và server policy.
2. **Môi trường nào là nguồn biến của `SendEnv`?** Environment của process SSH client.
3. **`SendEnv` làm gì?** Chọn tên biến local để đề nghị gửi tới SSH session.
4. **`SetEnv` phía client làm gì?** Đặt trực tiếp cặp tên/giá trị để đề nghị gửi.
5. **`AcceptEnv` nằm ở phía nào?** Phía SSH server/sshd.
6. **`AcceptEnv` có kiểm tra giá trị theo schema không?** Không; chủ yếu cho phép theo tên.
7. **Client `SendEnv` mà server không `AcceptEnv` thì sao?** Request có thể bị từ chối.
8. **Server `AcceptEnv APP_MODE` có tự tạo biến local không?** Không.
9. **`SendEnv LC_*` có gửi các biến chưa tồn tại không?** Không tự tạo các tên biến ấy.
10. **Một biến remote có thể đến từ đâu ngoài SSH?** PAM, server defaults, shell, service manager, wrapper hoặc app.
11. **Vì sao `LANG` remote khác client?** Có thể không forward hoặc bị server/startup override.
12. **`LC_ALL` có ưu tiên thế nào trong POSIX locale?** Thắng category-specific và `LANG` khi không rỗng.
13. **`AcceptEnv LANG` có cài locale trên server không?** Không.
14. **`locale -a` kiểm tra gì?** Các locale hệ/utility nhận biết tại host ấy.
15. **`LANG` có chuyển byte file sang UTF-8 không?** Không.
16. **`C.UTF-8` có sẵn trên mọi Unix không?** Không bắt buộc.
17. **`TERM` có gì đặc biệt trong OpenSSH?** Thường được xử lý khi yêu cầu PTY, khác env request thông thường.
18. **`ssh -t` làm gì?** Yêu cầu pseudo-terminal.
19. **`ssh -T` làm gì?** Không yêu cầu pseudo-terminal.
20. **`ssh -n` làm gì?** Không đọc stdin local theo cách thông thường, hữu ích trong vòng lặp.
21. **`ssh -G` có kết nối server để hỏi AcceptEnv không?** Không; nó xem client configuration.
22. **`sshd -T` có in environment của ứng dụng không?** Không; nó xem server configuration theo implementation.
23. **`Match` trong sshd config có thể làm gì?** Chọn policy theo connection/user/group conditions được hỗ trợ.
24. **`PermitUserEnvironment` giống `AcceptEnv` không?** Không, nguồn và policy khác.
25. **Client `SetEnv` và server `SetEnv` có cùng vai trò?** Không; hai phía và nguồn cấu hình khác.
26. **`APP_MODE=readonly ssh host` đặt biến ở đâu?** Trong environment của local SSH process.
27. **`ssh host 'APP_MODE=readonly command'` có phải `SendEnv` không?** Không; remote shell assignment.
28. **Local quote có thể quyết định nơi `$VAR` được expand không?** Có.
29. **Remote default shell luôn là Bash không?** Không.
30. **Remote command có luôn chạy login interactive shell không?** Không.
31. **`source .bashrc` chưa tin cậy có an toàn không?** Không; nó chạy code shell.
32. **SSH encryption có chống shell injection trong command string không?** Không.
33. **Biến `PATH` local có nên forward rộng sang remote không?** Không; dễ gây khác OS và executable hijacking.
34. **`LD_PRELOAD`/`PYTHONPATH` có rủi ro gì?** Có thể thay code/library được load.
35. **`AcceptEnv *` có phải lựa chọn an toàn mặc định không?** Không.
36. **`sudo -E` có mặc nhiên được phép và an toàn không?** Không; phụ thuộc policy và security impact.
37. **Systemd service có tự nhận SSH shell environment không?** Không tự động.
38. **Container chạy trên host SSH có tự nhận các biến đã forward không?** Không tự động.
39. **OpenSSH trên Windows có cùng default shell mọi máy không?** Không.
40. **`$env:NAME` thuộc shell nào?** PowerShell.
41. **`%NAME%` thuộc shell nào?** CMD.
42. **`SSH_AUTH_SOCK` xuất hiện có chứng minh `AcceptEnv` không?** Không; agent forwarding là cơ chế khác.
43. **`ProxyJump` tự biến bastion thành shell export môi trường không?** Không.
44. **SSH exit 255 có thể là gì?** Lỗi kết nối/SSH hoặc remote application exit 255.
45. **Vì sao không parse message SSH debug để quyết định business success?** Debug text không là stable API.
46. **Vì sao không in toàn `env` vào CI logs?** Có nguy cơ tiết lộ credential và internal configuration.
47. **Muốn script machine-readable cần chú ý gì?** Không in banner, format/encoding và exit code ổn định.
48. **Host-key verification liên quan gì tới env forwarding?** Xác minh đúng server trước khi gửi dữ liệu hoặc command.
49. **Retry SSH command có thể tạo lỗi gì?** Trùng side effect khi remote đã xử lý trước khi mất kết nối.
50. **Khi nào coi env forwarding đã kiểm chứng?** Khi client request, server policy, process cuối và hậu điều kiện đều được quan sát đúng.

## 33. Checklist cấu hình và kiểm tra môi trường từ xa

### 33.1. Phía SSH client

- [ ] Đã xác định SSH client implementation/version thực?
- [ ] Đã biết process nào tạo SSH client: Bash, PowerShell, CMD, CI hay IDE?
- [ ] Đã xem local biến có hiện diện và export/inherit đúng không?
- [ ] Đã phân biệt `SendEnv` từ local env với `SetEnv` giá trị trực tiếp?
- [ ] Đã xem effective client config bằng cách phù hợp như `ssh -G`?
- [ ] Đã xác định `Host`/`Match`/system config có ảnh hưởng tới option không?
- [ ] Đã không giả định cấu hình mặc định của mọi máy đều giống nhau?
- [ ] Đã tránh gửi tên biến không cần thiết hoặc wildcard quá rộng?
- [ ] Đã không đặt secret trong `SetEnv` command-line/debug logs?
- [ ] Đã biết local `VAR=value ssh ...` chỉ sửa local SSH process trước?
- [ ] Đã xác minh host key và hostname của server đích?
- [ ] Đã phân biệt ProxyJump/bastion với SSH session environment của đích?

### 33.2. Phía server và policy

- [ ] Đã xác định SSH server implementation, OS và account đích?
- [ ] Đã biết `AcceptEnv` là whitelist tên, không phải schema validation?
- [ ] Đã xác định server có chấp nhận chính xác tên cần gửi?
- [ ] Đã kiểm tra `Include`/`Match` rules theo connection context?
- [ ] Đã tránh `AcceptEnv *` để sửa một lỗi biến đơn lẻ?
- [ ] Đã phân biệt `PermitUserEnvironment` với `AcceptEnv`?
- [ ] Đã phân biệt `SetEnv` server và `SetEnv` client nếu được hỗ trợ?
- [ ] Đã xem PAM/account defaults có thể thay môi trường?
- [ ] Đã kiểm tra locale name của client có được cài trên server?
- [ ] Không sửa/reload `sshd_config` khi chưa có phê duyệt/rollback plan?
- [ ] Đã kiểm tra quyền đọc config, secret, binary trên server riêng biệt?
- [ ] Đã biết PTY và `TERM` dùng cơ chế khác tên biến tùy ý?

### 33.3. Remote shell và ứng dụng

- [ ] Đã xác định remote default shell và nó có POSIX syntax không?
- [ ] Đã phân biệt interactive/login shell và remote command mode?
- [ ] Không giả định mọi SSH session nạp `~/.bashrc` hoặc profile cá nhân?
- [ ] Đã biết shell aliases/functions không được gửi như env variables?
- [ ] Đã kiểm tra biến thực bên trong application process cuối?
- [ ] Đã kiểm tra `sudo`/`su` có lọc environment không?
- [ ] Đã kiểm tra service/container runtime có environment riêng không?
- [ ] Đã xác định app có override config qua file/CLI defaults không?
- [ ] Đã chọn interpreter/executable remote bằng path/version phù hợp?
- [ ] Đã tránh forward `PATH`/loader/code-loading variables thiếu kiểm soát?
- [ ] Đã tách timezone, locale và file encoding thành những yêu cầu khác nhau?
- [ ] Đã giữ stdout của machine-readable command sạch khỏi startup banner?

### 33.4. Dữ liệu, quyền và an toàn

- [ ] Đã tách dữ liệu động khỏi remote shell command string?
- [ ] Đã xác định shell local và remote đều parse quote thế nào?
- [ ] Không sử dụng `eval` hoặc nối untrusted input thành `sh -c`/`-Command`?
- [ ] Đã hiểu SSH transport encryption không làm environment bí mật tuyệt đối?
- [ ] Đã không dùng agent forwarding chỉ để chuyển environment?
- [ ] Đã không bật `-t` nếu job không cần TTY?
- [ ] Đã bảo vệ private keys, token và command-line arguments nhạy cảm?
- [ ] Đã thiết kế whitelist theo nguyên tắc quyền tối thiểu?
- [ ] Đã kiểm tra các giá trị app config theo schema và path permissions?
- [ ] Đã không in toàn bộ environment hoặc verbose logs vào ticket công khai?
- [ ] Đã có chính sách credentials/secret delivery thay vì forwarding tùy tiện?
- [ ] Đã kiểm tra process/job không có quyền rộng hơn yêu cầu?

### 33.5. Quan sát và độ tin cậy

- [ ] Đã dùng sentinel không bí mật để thử một tên biến?
- [ ] Đã phân biệt unset, empty và giá trị từ nguồn server khác?
- [ ] Đã quan sát client request và server policy riêng?
- [ ] Đã đọc effective value ở remote application, không chỉ SSH shell?
- [ ] Đã phân biệt SSH transport failure với remote command failure?
- [ ] Đã kiểm tra exit status ngay trong Bash/PowerShell/CMD đúng ngữ cảnh?
- [ ] Đã chú ý SSH exit 255 có thể mơ hồ nếu remote app cũng trả 255?
- [ ] Đã xử lý `ssh -n` khi SSH child không được ăn stdin của loop?
- [ ] Đã có timeout, retry, backoff có giới hạn và tránh job treo?
- [ ] Đã xem xét idempotency/checkpoint trước khi retry operation có side effect?
- [ ] Đã xác minh stdout/stderr không lộ secret hoặc phá structured output?
- [ ] Đã xác nhận hậu điều kiện nghiệp vụ thay vì chỉ tin `printenv`?

**Ghi nhớ:** Trong OpenSSH, `SendEnv` hoặc `SetEnv` ở **máy khách** quyết định biến nào được **đề nghị gửi**, `AcceptEnv` ở **máy chủ** quyết định tên nào được **chấp nhận**, còn PAM, shell, `sudo`, service manager, container và ứng dụng có thể tiếp tục thay environment. `TERM` khi yêu cầu PTY có cơ chế riêng. Không nhầm gán biến trong remote command với SSH env request; không chuyển PATH/loader variables hoặc secret tùy tiện; luôn xác minh đúng host, đúng process, đúng shell, đúng quyền và kết quả thật. **Môi trường từ xa đáng tin không phải bản sao của local environment, mà là một hợp đồng nhỏ, tường minh, được xác thực và kiểm tra trên cả hai phía.**
