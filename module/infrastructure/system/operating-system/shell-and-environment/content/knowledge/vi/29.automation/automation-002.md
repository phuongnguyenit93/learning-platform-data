# Môi trường của cron, dịch vụ và trình lập lịch

Một script chạy đúng khi người dùng gõ trong terminal nhưng lại báo `command not found` khi được cron gọi. Một service mở được tệp cấu hình khi khởi chạy thủ công nhưng không đọc được nó dưới systemd. Một tác vụ Windows chạy thành công bằng nút **Run** của Task Scheduler nhưng lại thất bại vào ban đêm vì thiếu ổ mạng, sai thư mục làm việc hoặc khác tài khoản. Các triệu chứng này thường liên quan đến **môi trường thực thi không tương tác**, chứ không đơn giản là cú pháp lệnh sai.

Bài học thuộc chương **Tự động hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, luồng I/O, pipeline, mã thoát và khác biệt Bash–PowerShell để tự động hóa an toàn, dễ kiểm tra. Trọng tâm ở đây là **môi trường của cron, dịch vụ và trình lập lịch**: ai khởi chạy process, biến môi trường nào được truyền vào, command được phân tích bởi interpreter nào, process có thể truy cập những file nào, output đi đâu và làm thế nào xác nhận job thật sự hoàn thành.

> **Thông điệp cốt lõi:** Một scheduler không phải terminal cá nhân của bạn. Mỗi job là một lần khởi chạy process trong **ngữ cảnh do scheduler/service manager quy định**. Đừng mặc định nó kế thừa `PATH`, aliases, shell profile, current directory, quyền, network mounts hoặc credential từ phiên tương tác đang mở.

## 1. Một command có ít nhất hai lớp ngữ cảnh

Hãy phân biệt:

1. **Bên tổ chức thực thi (launcher):** cron daemon, systemd service manager, Windows Task Scheduler, CI runner hoặc một ứng dụng khác.
2. **Process thực thi:** shell, interpreter hoặc executable được launcher khởi tạo để làm việc thật.

Giữa hai lớp đó có một **hợp đồng môi trường**: executable path, arguments, environment variables, working directory, user/token, quyền file, stdin/stdout/stderr và điều kiện kết thúc.

```text
Lịch / trigger / trạng thái hệ thống
               |
               v
Scheduler hoặc service manager
    |-- danh tính và quyền
    |-- environment variables
    |-- working directory
    |-- executable + arguments
    |-- stdin/stdout/stderr, log
    |-- thời gian chạy, restart policy
               |
               v
Process: shell / Python / PowerShell / binary
    |-- tìm công cụ qua PATH hoặc path cố định
    |-- đọc config, tệp đầu vào
    |-- chạy tác vụ và tạo output
    |-- trả exit status
               |
               v
Scheduler nhận kết quả theo cơ chế riêng
```

### 1.1. Vì sao “chạy bằng cùng user” vẫn có thể khác?

Cùng UID/Windows account **không** đồng nghĩa hai process có cùng:

- Environment block lúc khởi chạy.
- Current working directory.
- Login shell, profile hoặc interactive shell hooks.
- Supplementary groups, Windows access token/UAC elevation.
- Mount namespace, network drives hoặc container volume.
- Standard streams và terminal/console.
- Timezone, locale hoặc code page.
- Security restrictions của service/runner.

Chạy bằng account đúng chỉ giải quyết **một yếu tố** trong môi trường job.

### 1.2. Thế nào là non-interactive?

Một process *non-interactive* thường không nhận input từ người dùng qua terminal trực tiếp. Nó có thể không có TTY/console, hoặc stdin đã được redirect. Chương trình vẫn có thể **cố đọc stdin và chờ**, nhưng không ai nhập dữ liệu theo cách nó mong đợi.

Một job có `read -p`, `sudo` yêu cầu mật khẩu, prompt xác nhận ghi đè hoặc GUI dialog có thể treo hoặc thất bại dù chạy được khi người dùng tương tác.

### 1.3. Terminal emulator, shell và scheduler không giống nhau

| Thành phần | Trách nhiệm chủ yếu | Ví dụ |
| --- | --- | --- |
| Terminal emulator | Hiển thị I/O và chuyển tương tác với shell/process | Windows Terminal, GNOME Terminal |
| Shell | Phân tích cú pháp lệnh, expansion, redirection, pipeline | Bash, POSIX `sh`, PowerShell, CMD |
| Scheduler | Chọn thời điểm/trigger chạy job | cron, systemd timer, Task Scheduler |
| Service manager | Quản lý vòng đời/service process | systemd, Windows SCM, launchd |
| Runtime process | Thực thi nghiệp vụ | Python, Java, Node, executable tự viết |

Một systemd service **không tự được chạy bên trong Bash**. Một Windows scheduled task **không tự được chạy trong PowerShell**. Hãy chỉ định interpreter khi script thực sự cần nó.

## 2. Môi trường process và cơ chế kế thừa

Một process thường nhận environment khi được tạo. Những thay đổi sau đó ở terminal cá nhân **không tự cập nhật** process đã chạy, bao gồm cron daemon, Windows Service hoặc CI agent.

### 2.1. Biến shell không export khác environment của child

Trong Bash/POSIX shell:

```sh
DEMO_SCOPE=local-only

# Process bên ngoài chưa chắc nhận được biến chưa export:
sh -c 'printf "child=%s\n" "${DEMO_SCOPE-<unset>}"'

export DEMO_SCOPE
sh -c 'printf "child=%s\n" "${DEMO_SCOPE-<unset>}"'
```

Lưu ý: nếu biến đã được export từ trước, việc gán lại giá trị có thể vẫn giữ thuộc tính export. Để có ví dụ độc lập môi trường cha, dùng assignment **ngay trước command**:

```sh
DEMO_SCOPE=explicit sh -c 'printf "child=%s\n" "$DEMO_SCOPE"'
```

### 2.2. Đổi `.bashrc` không sửa environment của cron

Một người thêm:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

vào `~/.bashrc` rồi mở terminal mới có thể thấy công cụ đã có trên PATH. Nhưng cron chạy command qua shell non-interactive theo cấu hình của cron implementation, và **không được bảo đảm tự đọc `~/.bashrc`**. Nhiều service manager cũng không tự nạp shell profile cá nhân.

### 2.3. Phân biệt biến môi trường và dữ liệu cấu hình

- `PATH` quyết định nơi tìm executable khi gọi bằng tên, nếu có command lookup.
- `HOME` thường được một số chương trình dùng để tìm config/user files.
- `LANG`/`LC_*` có thể tác động locale của công cụ.
- `TZ` có thể tác động timezone process trong ứng dụng hỗ trợ.
- `APP_CONFIG` là ví dụ biến do ứng dụng tự định nghĩa; không có ý nghĩa OS chuẩn.
- File `.env` **không tự được shell/scheduler nạp** chỉ vì file tồn tại.

Ứng dụng có thể có precedence giữa CLI flags, environment, config file và defaults theo **hợp đồng riêng**.

## 3. Một “environment contract” tối thiểu cho job

Trước khi lên lịch, nên ghi rõ:

| Thuộc tính | Câu hỏi cần trả lời | Bằng chứng cần xác minh |
| --- | --- | --- |
| Người chạy | UID/GID hoặc Windows account/token nào? | `id`, `whoami /all`, task/service config |
| Executable | Dùng đúng interpreter/binary nào? | Absolute path, version |
| Arguments | Ai phân tích quote và dấu đặc biệt? | Shell grammar hay direct argv |
| PATH | Công cụ con được tìm theo directory nào? | Đo tại process của job |
| CWD | Relative paths dựa vào thư mục nào? | `pwd`, `Get-Location` |
| HOME/profile | Config/credential được lấy ở đâu? | Xác minh đường dẫn, không in secret |
| Locale/timezone | Ngày giờ/output có ổn định không? | Locale, TZ, timezone system |
| I/O | Stdout/stderr/stdin đi đâu? | Log hoặc structured status |
| Deadline | Có timeout, overlap, retry/restart không? | Scheduler policy |
| Privileges | Quyền đọc/ghi, mount và network phù hợp? | ACL, security policy |
| Completion | Exit code nào biểu diễn thành công? | Job result và hậu điều kiện nghiệp vụ |

**Ưu tiên quan sát trong đúng job/process.** Không dùng kết quả `echo $PATH` từ terminal local để kết luận process đang chạy trong service.

## 4. Cron là gì? Phân biệt crontab và scheduler

**cron** là nhóm cơ chế lên lịch lệnh theo thời gian trên Unix-like systems. **crontab** có thể chỉ file cấu hình lịch, utility dùng xem/sửa file ấy, hoặc định dạng cron entry. Chi tiết implementation khác giữa Vixie cron/Cronie, Debian cron, BusyBox cron, dcron và các hệ khác.

Một dòng crontab **dành cho user** thường có dạng:

```text
minute hour day-of-month month day-of-week command
```

Ví dụ giả định:

```cron
15 2 * * * /usr/bin/env
```

Dòng trên **chỉ minh họa cú pháp**. Nếu thật sự thêm vào crontab, nó có thể chạy hằng ngày vào 02:15 theo timezone/cơ chế scheduler; `env` có thể tiết lộ secret trong output/mail, nên **không dùng** entry này trong môi trường thật. Dùng phần đọc-only để học cú pháp trước.

### 4.1. Cron không phải một shell

Cron chọn **khi nào** và **theo identity nào** chạy command; shell được dùng để phân tích command là chuyện riêng. Nhiều triển khai cron dùng `/bin/sh` mặc định cho phần command trong user crontab, nhưng không nên suy chắc trên mọi scheduler hoặc dịch vụ.

### 4.2. Crontab user và system crontab khác nhau

| Loại | Thường có gì? | Điều dễ nhầm |
| --- | --- | --- |
| User crontab | 5 trường thời gian + command | Không có trường username |
| Một số file `/etc/crontab` / `/etc/cron.d/*` | 5 trường + username + command | Có thêm trường user |
| `/etc/cron.daily` và tương tự | Script do cơ chế run-parts hoặc distro chạy | Không phải mọi hệ/định dạng giống nhau |
| Container dùng BusyBox cron | Cú pháp và paths có thể khác distro đầy đủ | Không áp dụng mọi extension Cronie |

**Không chép một dòng của system crontab vào user crontab nguyên vẹn**: trường username có thể bị hiểu thành một phần command.

### 4.3. Đọc crontab không chỉnh lịch

Trên hệ có utility tương ứng:

```sh
crontab -l
```

Nếu user chưa có crontab, lệnh có thể báo không có file hoặc trả trạng thái khác 0. **Không tự chạy `crontab -e`** trong bài chẩn đoán nếu bạn chưa có ý định thay lịch của tài khoản.

## 5. Những biến cron thường cấp và những gì không nên giả định

Nhiều implementation của cron thiết lập một tập môi trường tối thiểu cho job, nhưng chi tiết khác theo OS, PAM, cấu hình daemon và loại crontab.

| Tên biến | Vai trò thường gặp | Điều cần kiểm chứng |
| --- | --- | --- |
| `SHELL` | Shell dùng xử lý command theo cron implementation | Có phải `/bin/sh` hay được chỉ rõ? |
| `HOME` | Home directory của account job hoặc cấu hình override | Có tồn tại, có writable, có chứa config đúng? |
| `LOGNAME`/`USER` | Danh tính account theo cơ chế daemon | Có thể không cùng hiện diện; không thay `id` |
| `PATH` | Lookup external commands | Có thể rất ngắn, không như interactive PATH |
| `MAILTO` | Đích email nhận output trong những implementation | Có MTA/policy cho mail không? |
| `LANG`/`LC_*` | Locale của process nếu được cấp | Không giả định shell profile tự đặt |
| `TZ`/`CRON_TZ` | Timezone theo tool và extension | Không nhầm timezone scheduler với process |

Cron không nhất thiết có `XDG_RUNTIME_DIR`, GUI display, SSH agent socket, desktop session bus, network-mounted home hoặc toolchain version manager của developer.

### 5.1. Vì sao `python`/`node` chạy thủ công nhưng cron báo không tìm thấy?

Ví dụ developer có `$HOME/.local/bin` hoặc runtime shim trên PATH nhờ `.bashrc`. Cron có thể dùng một PATH tối giản chỉ chứa các thư mục hệ thống.

Giải pháp có kiểm soát:

- Chỉ định executable bằng **absolute path** đã kiểm chứng.
- Hoặc khai báo PATH cần thiết **trong môi trường job** theo format scheduler.
- Không thêm thư mục writable bởi user không tin cậy lên đầu PATH.
- Không phụ thuộc vào PATH của terminal hoặc current directory tình cờ.

### 5.2. Đừng dùng `env` để dump toàn bộ môi trường vào log

Một job có thể nhận token/secret từ runner hoặc service manager. `env`, `printenv`, `set` không đối số có thể in hết chúng. Khi chẩn đoán, chỉ log các biến không nhạy cảm được phép, ví dụ một bản PATH đã mask hoặc đường dẫn interpreter đã xác minh.

## 6. Khai báo môi trường trong crontab: đúng cú pháp, đúng phạm vi

Nhiều implementation của cron cho phép các dòng gán biến dạng `NAME=value` trong crontab. Chúng không được hiểu hoàn toàn như một script Bash.

Một ví dụ **chỉ để đọc**, không tự thêm vào lịch thật:

```cron
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin
HOME=/home/demo

# Nếu có script thật được phép chạy ở path đó:
# 30 1 * * * /usr/bin/env sh /home/demo/jobs/report.sh
```

Các giá trị, path và công cụ trong ví dụ phụ thuộc host. `HOME=/home/demo` không tạo directory, không cấp quyền và không làm job đổi UID sang user `demo`.

### 6.1. Đừng nhầm dòng gán của crontab với Bash expansion

Viết:

```cron
PATH=$HOME/bin:$PATH
```

**không được bảo đảm** mở rộng `$HOME` và `$PATH` như câu lệnh Bash; nhiều cron implementation dùng cách parse environment assignments riêng. Hãy dùng **đường dẫn đầy đủ** hoặc chỉ định PATH bằng cú pháp mà cron triển khai thật sự hỗ trợ.

Tương tự, một giá trị có dấu cách/quote trong crontab có thể có quy tắc loại quote khác shell, nên không sao chép tùy tiện:

```bash
export APP_FLAGS="a b c"
```

sang crontab rồi giả định cùng parser.

### 6.2. Biến dùng trong command được shell xử lý theo cách khác

Khi command field của cron được shell diễn giải, syntax như `"$HOME"` hoặc `;` thuộc shell đó. Nhưng **trước khi command đến shell**, cron có thể áp xử lý đặc biệt vào chính trường command.

Điều này quan trọng nhất với ký tự `%`.

### 6.3. Dấu `%` trong crontab không giống dấu `%` khi gõ Bash

Trong những crontab phổ biến như Vixie cron/Cronie, một dấu `%` **không được escape** trong command portion có thể được cron đổi thành newline; phần sau dấu `%` đầu tiên còn có thể được truyền vào stdin của command, thay vì đến shell dưới dạng argument.

Ví dụ không nên đặt trực tiếp trong crontab mà không hiểu rule của scheduler:

```cron
# Ví dụ DỄ SAI nếu bỏ dấu #:
# 0 2 * * * /bin/date +%Y-%m-%d
```

Trong crontab sử dụng quy tắc này, cần escape percent theo **cú pháp crontab** hoặc tốt hơn: đặt logic `date '+%Y-%m-%d'` vào script rồi để cron gọi script. Cách sau giảm việc lồng parser, dễ test và đọc hơn.

### 6.4. Vì sao thường nên chỉ để một lệnh ngắn trong crontab?

Một command dài chứa `$(...)`, pipe, heredoc, quote lồng nhau, dấu `%` và redirection phải đi qua nhiều parser. Việc di chuyển logic sang một script version-controlled giúp:

- Có shebang xác định interpreter.
- Có kiểm soát mã thoát và log tập trung.
- Dễ thử bằng cùng identity và environment.
- Có code review, lint/test và rollback.
- Giảm độ phức tạp escape trong file lịch.

**Không** vì vậy mà `source` script từ repo chưa tin cậy trong process có secret; bản thân script được scheduler chạy cũng là code có quyền của job.

## 7. Chọn đúng interpreter: `SHELL`, shebang và `sh`/`bash`

Ví dụ cron gọi:

```cron
# 0 * * * * /opt/app/scripts/report.sh
```

Nếu script là executable và có shebang hợp lệ, OS có thể dựa vào shebang để chọn interpreter. Nếu cron được cấu hình gọi command bằng `/bin/sh -c`, interpreter của command field và interpreter mà shebang chỉ định cho file script là **hai lớp khác nhau**.

### 7.1. Shebang Bash khác POSIX sh

```bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Hello from Bash\n'
```

Script này cần **Bash**, vì `pipefail` và một số option Bash không portable sang mọi `/bin/sh`. Nếu cron gọi:

```cron
# 0 2 * * * /bin/sh /opt/app/scripts/report.sh
```

thì `/bin/sh` được chỉ định trực tiếp, có thể **bỏ qua shebang** và chạy script theo POSIX shell. Nếu cần Bash, dùng executable Bash phù hợp hoặc chạy script trực tiếp có shebang đúng cùng quyền execute.

### 7.2. Đường dẫn interpreter phải có thật trong runtime

`#!/usr/bin/env bash` phụ thuộc `/usr/bin/env` và `bash` được tìm qua PATH của process, không phải lựa chọn đúng trên mọi image tối giản. `#!/bin/bash` chỉ đúng nơi path đó tồn tại. Trong container Linux tối giản, có thể chỉ có `/bin/sh`; trên Windows CMD không dùng shebang Unix theo cùng cách.

### 7.3. Các lệnh Bash khác có thể biến mất

Alias, shell functions, history, interactive shell options và shell hooks của developer không tự được nạp vào cron job. `[[ ... ]]`, arrays, process substitution và `source` là các đặc tính cần shell hỗ trợ; dùng `sh` cho script viết bằng Bash có thể thất bại theo cách không hiển nhiên.

### 7.4. Không dùng interactive startup như dependency ẩn

Một script tự động hóa tốt nên khai báo interpreter và những binary/config cần thiết, không yêu cầu startup file `~/.bashrc` của developer đã được nạp. Nếu thật sự phải thiết lập toolchain, dùng setup được review trong **chính job process** hoặc gọi executable qua absolute path.

## 8. Working directory: lỗi phổ biến hơn tưởng tượng

Câu lệnh:

```sh
python3 report.py
```

ngầm phụ thuộc cả việc chọn đúng `python3` lẫn `report.py` được tìm ở **current working directory**. Scheduler có thể bắt đầu ở HOME, root directory hoặc một directory khác; điều đó tùy platform/launcher.

### 8.1. Relative path là một hợp đồng, không phải “folder chứa script”

Trong Bash:

```sh
pwd
printf 'PWD=%s\n' "$PWD"
```

`pwd` giúp quan sát directory đang dùng; `PWD` có thể là biến shell và trong một số trường hợp phản ánh logical path. Một script ở `/opt/app/jobs/report.sh` **không tự có cwd** là `/opt/app/jobs`.

### 8.2. Chọn working directory rõ ràng

Trong script Bash đáng tin:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd /opt/example-app
# Chỉ chạy logic thật khi directory tồn tại và được phép:
# /opt/example-app/.venv/bin/python -m app.report
```

Đây là script minh họa và `cd` có side effect lên cwd của **script process**, không làm terminal/scheduler parent đổi directory. `set -e` có thể khiến script dừng nếu `cd` thất bại, nhưng production code cần log/lỗi rõ và không dựa vào `set -e` như error handler đầy đủ.

### 8.3. Absolute path thường giúp giảm phụ thuộc

```sh
# Mẫu gọi một script có path xác định:
# /usr/bin/env sh /opt/example-app/jobs/run-report.sh
```

Đường dẫn tường minh cũng cần kiểm tra file và interpreter có tồn tại, quyền đọc/execute và có thể bị symlink thay thế hay không. Absolute path giảm ambiguity, **không tự biến target thành đáng tin**.

### 8.4. Thư mục script và thư mục dữ liệu có thể khác nhau

Một script có thể được đặt ở `/usr/local/libexec` nhưng cần đọc dữ liệu từ `/srv/data`. Đừng `cd` vào folder script chỉ theo phản xạ; hãy xác định rõ `WORKDIR`, `CONFIG_PATH` và `OUTPUT_PATH` theo ứng dụng.

## 9. Quyền và danh tính của cron job

Cron theo user crontab thường chạy command dưới account tương ứng, nhưng còn phụ thuộc daemon và cấu hình. System crontab một số hệ có trường chỉ định user; không có nghĩa mọi lệnh cron được chạy bằng root.

### 9.1. Xác minh runtime identity

Trong script debug **không in dữ liệu nhạy cảm**:

```sh
id
id -u
id -Gn
```

Lệnh `whoami` cũng hữu ích, nhưng tên user không mô tả toàn bộ supplementary groups, capabilities hoặc filesystem policy.

### 9.2. Đọc config và ghi output là hai quyền khác nhau

Job có thể đọc file `config.yml` nhưng không ghi được vào directory `/var/log`; hoặc ngược lại. Với Unix, phải xét quyền trên **từng thư mục cha**, mode/ACL của file, owner/group, SELinux/AppArmor, mount read-only và storage quota.

### 9.3. Umask ảnh hưởng file job tạo

```sh
umask
```

Một cron job tạo file bằng mode mặc định của ứng dụng có thể cho ra quyền khác khi umask khác terminal. Nếu sinh file chứa thông tin nhạy cảm, nên yêu cầu quyền hạn chế **ngay lúc tạo** và xác minh ACL/default ACL/filesystem policy, không đợi `chmod` sau khi đã ghi secret.

### 9.4. Chạy bằng root có thể làm mất tính đúng đắn

Một file tạo bởi root trong workspace dev có thể khiến user thường không sửa/xóa được lần sau. Tránh chuyển cron job sang root chỉ vì gặp `Permission denied`; thay vào đó chọn owner/group hoặc directory được tạo cho đúng service identity.

## 10. Stdout, stderr và stdin: “không thấy output” không có nghĩa job không chạy

Trong terminal, stdout/stderr thường hiển thị trên màn hình. Trong cron, service hoặc task, chúng có thể được đưa vào mail, journal, file, pipe hoặc bị bỏ đi tùy cấu hình.

### 10.1. Cron và mail output

Một số cron implementation gửi output của job qua local mail system đến người nhận được xác định, thường có liên quan `MAILTO`. Nhưng trên máy tối giản không có MTA hoặc trong container, **không nên giả định mail được gửi và người vận hành đọc được**.

### 10.2. Tách stdout và stderr

```sh
# Chỉ minh họa: redirection có thể tạo/ghi đè file.
# /opt/app/jobs/report.sh > /var/log/example/report.out 2> /var/log/example/report.err
```

`>` thường ghi đè stdout file, `2>` chuyển stderr. Với log quan trọng, phải bảo đảm directory tồn tại, quyền ghi và cơ chế rotation/retention phù hợp.

### 10.3. Thứ tự redirection có ý nghĩa

```sh
# Chỉ minh họa:
# command > output.log 2>&1
# command 2>&1 > output.log
```

Ở mẫu đầu, stderr đi đến đích stdout sau khi stdout đã trỏ vào file. Ở mẫu sau, stderr có thể vẫn trỏ tới luồng cũ. Hai mẫu không tương đương.

### 10.4. Không để job phụ thuộc input tương tác

Một script dùng:

```sh
read -r answer
```

có thể nhận EOF ngay hoặc chờ, tùy stdin scheduler cung cấp. Với automation, dùng tham số/config rõ ràng, kiểm tra thiếu input và trả error status; không dựa vào người dùng bấm Enter.

### 10.5. Không vội redirect mọi thứ sang `/dev/null`

```sh
# Không nên dùng làm mặc định khi chưa có monitoring:
# /opt/app/jobs/report.sh > /dev/null 2>&1
```

Điều này làm output biến mất và dễ che lỗi. Khi không cần stdout trong success case, vẫn cần một kênh quan sát failure: stderr log, journal, alert, exit status hoặc structured telemetry.

## 11. Mã thoát: scheduler cần biết job thành công hay thất bại

Một script có thể in dòng `SUCCESS` nhưng vẫn trả mã lỗi khác 0; ngược lại, nó có thể nuốt lỗi rồi trả 0. Automation nên định nghĩa **exit contract**.

| Trạng thái process | Ý nghĩa thông dụng | Điều cần lưu ý |
| --- | --- | --- |
| Exit `0` | Hoàn thành thành công theo hợp đồng command | Không tự chứng minh nghiệp vụ đã đạt |
| Exit khác `0` | Lỗi hoặc điều kiện đặc biệt do chương trình định nghĩa | Không phải mọi nonzero đều là hỏng hạ tầng |
| Bị signal/terminate | Job có thể bị hủy, timeout hoặc crash | Mã báo về tùy runtime/manager |
| Không thoát | Job chờ input, lock, network hoặc lặp vô hạn | Scheduler có thể vẫn xem là đang chạy |

### 11.1. Dùng lỗi có thể quan sát

Ví dụ Bash:

```bash
#!/usr/bin/env bash

if ! cd /opt/example-app; then
  printf 'ERROR: cannot enter workdir\n' >&2
  exit 2
fi

# Phần dưới minh họa, chỉ chạy trong project test có thật:
# /opt/example-app/.venv/bin/python -m app.report
# status=$?
# exit "$status"
```

Trong production, đừng dùng dòng `exit 0` vô điều kiện ở cuối nếu bước nghiệp vụ trước đó có thể thất bại. Xác nhận `stdout`, `stderr`, status và **hậu điều kiện thực** (file được tạo hợp lệ, DB update, API response...) theo nhu cầu.

### 11.2. Pipeline có thể che status của bước đầu

Trong POSIX-like shells, pipeline `producer | consumer` thường có quy tắc exit status dựa trên command cuối, trừ các extension như Bash `pipefail`. Không dùng pipeline vào log hoặc `tee` rồi tin mọi stage đều thành công nếu thiếu kiểm tra.

### 11.3. `set -e` không thay error handling chủ động

Bash `set -e` có các ngoại lệ khi command nằm trong `if`, `while`, `&&`, `||`, pipeline hoặc command substitution. Không xem nó là bảo đảm mọi lỗi đều được phát hiện. Với bước quan trọng, xử lý status và thông báo rõ theo ngữ cảnh.

### 11.4. Cron không tự bảo đảm alert khi job trả lỗi

Cron chịu trách nhiệm kích hoạt command. Việc job trả nonzero **không tự đồng nghĩa** có email, ticket hay incident alert. Cần log/monitoring hoặc wrapper có hợp đồng báo lỗi.

## 12. Thời gian chạy: cron không phải đồng hồ bảo đảm đúng tuyệt đối

Cron theo minute-level schedule phổ biến, nhưng việc kích hoạt thực tế phụ thuộc daemon chạy, machine có đang bật, CPU/load, timezone, thay đổi giờ và sự sẵn sàng của các tài nguyên.

### 12.1. Năm trường thời gian trong user crontab

```text
*  *  *  *  *
|  |  |  |  |
|  |  |  |  +-- ngày trong tuần
|  |  |  +----- tháng
|  |  +-------- ngày trong tháng
|  +----------- giờ
+-------------- phút
```

Ví dụ đọc-only:

```cron
# Mỗi ngày lúc 02:30 theo timezone scheduler:
# 30 2 * * * /opt/app/jobs/daily.sh

# Mỗi giờ vào phút 0:
# 0 * * * * /opt/app/jobs/hourly.sh
```

Cron expression có thể có các extension (tên ngày, khoảng, bước, macro `@daily`, `@reboot`) tùy implementation. Không suy một cú pháp Cronie luôn áp dụng cho BusyBox, Quartz hoặc scheduler của cloud provider.

### 12.2. Ngày trong tháng và ngày trong tuần có quy tắc đặc biệt

Trong những cron triển khai kiểu Vixie/Cronie, khi **cả day-of-month lẫn day-of-week đều bị giới hạn**, việc khớp có thể theo quan hệ **OR** chứ không phải AND. Trình lập lịch khác có thể dùng semantics khác.

Nếu nghiệp vụ yêu cầu “ngày đầu tháng mà cũng là thứ Hai”, hãy kiểm tra công cụ đích và viết điều kiện nghiệp vụ rõ trong command/app, không đoán từ một cron expression chưa được xác minh.

### 12.3. DST có thể làm thiếu hoặc lặp lịch

Khi đồng hồ địa phương **nhảy tới** do daylight saving time, một thời điểm có thể không tồn tại. Khi đồng hồ **lùi**, một khoảng giờ có thể xuất hiện hai lần. Cách daemon xử lý lịch bị thiếu hoặc trùng khác theo implementation và kiểu schedule.

Đối với job yêu cầu chính xác một lần theo ngày nghiệp vụ:

- Xác định timezone **của scheduler** lẫn timezone dùng trong ứng dụng.
- Có idempotency key theo **ngày nghiệp vụ**, không chỉ timestamp lúc chạy.
- Có cơ chế catch-up khi host tắt hoặc missed-run.
- Kiểm tra DST trên timezone áp dụng; không phải vùng nào cũng có DST.
- Không để một lần lặp/skip tạo tác động nghiệp vụ không thể sửa.

### 12.4. `TZ` trong process và `CRON_TZ` của scheduler không đồng nhất

`TZ` có thể điều chỉnh cách application hiển thị/diễn giải thời gian. `CRON_TZ` là extension được một số cron implementation hỗ trợ để định nghĩa timezone của schedule. Không mặc định thay `TZ` trong crontab sẽ luôn đổi **giờ kích hoạt**. Ngược lại, log của cron daemon có thể được ghi theo timezone của daemon.

### 12.5. Máy tắt lúc đến giờ có tự chạy bù không?

Cron truyền thống thường không tự backfill mọi lần chạy đã lỡ khi host tắt; còn một số scheduler như systemd timer có tùy chọn **Persistent** cho một số trường hợp. Không xem cron là một hàng đợi bền vững có exactly-once delivery.

## 13. Job chạy chồng nhau và tính idempotent

Giả sử lịch mỗi 5 phút, nhưng một lần job mất 8 phút. Hai instance có thể cùng chạy, cùng ghi file, lấy lock hoặc sửa dữ liệu.

```text
00:00  job A bắt đầu ----------------- kết thúc 00:08
00:05       job B bắt đầu ---------------- kết thúc 00:13
                 ^ chồng thời gian
```

### 13.1. Vì sao không giải bằng cách “đổi lịch thưa hơn” đơn thuần?

Latency và phụ thuộc mạng có thể tăng bất ngờ. Mọi schedule vẫn nên có chính sách **concurrency**: cho phép chạy song song, hàng đợi, bỏ qua lần mới hoặc dừng lần cũ theo yêu cầu nghiệp vụ.

### 13.2. Khóa cần có tính nguyên tử

Ví dụ trên Linux có `flock`:

```sh
# Minh họa; không chạy nếu job và lock path chưa được thiết kế:
# /usr/bin/flock -n /run/lock/example-report.lock /opt/app/jobs/report.sh
```

`flock` không phải POSIX utility bắt buộc; option/lock behavior phụ thuộc implementation. Lock path cần nằm ở directory có owner/quyền thích hợp, và phải hiểu process nào giữ descriptor/lock, thời điểm release và behavior trên network filesystem.

Cách không bền vững là chỉ tạo `/tmp/job.lock` bằng `touch` rồi kiểm tra file tồn tại; nó có thể gặp race, stale lock hoặc bị user khác kiểm soát.

### 13.3. Lock không thay idempotency

Một lock ngăn hai process chạy đồng thời theo phạm vi nhất định. Nhưng nếu một job đã thực hiện nửa thao tác rồi crash, scheduler retry có thể chạy lại. Ứng dụng cần khả năng nhận diện “đã xử lý” bằng idempotency key, transaction hoặc checkpoint phù hợp.

### 13.4. Không hứa exactly-once từ cron/systemd timer

Scheduler có thể kích hoạt **at least once, at most once hoặc best effort** tùy thiết kế riêng và tình huống. Đối với tác vụ có tác động không thể đảo ngược, cần control ở **lớp nghiệp vụ** và giám sát, không suy “có một dòng crontab” nghĩa là chắc chắn chạy đúng một lần.

## 14. systemd service là gì và khác cron ở đâu?

Trên nhiều hệ Linux, **systemd** quản lý các units như services, timers, sockets và mounts. Một service unit mô tả process; timer unit mô tả **khi nào kích hoạt unit**. Đây là cơ chế khác cron, không phải alias cho `crontab`.

### 14.1. systemd không chạy command trong shell theo mặc định

Một dòng service:

```ini
ExecStart=/usr/bin/python3 -m myapp.worker
```

được systemd phân tích theo **unit-file syntax**, không tự đi qua `/bin/sh -c`. Các operator `|`, `>`, `&&`, expansion kiểu `$(...)` hoặc variable assignment shell không hoạt động như khi gõ trong Bash.

Nếu cần pipeline, dùng script wrapper có shebang đúng hoặc chỉ rõ shell theo hợp đồng systemd và quoting cẩn thận. Với một executable cùng arguments đơn giản, **không mở shell thừa** sẽ giảm rủi ro parser và injection.

### 14.2. Unit service có vòng đời và trạng thái quản lý

Các thuộc tính điển hình:

- `ExecStart=`: command khởi chạy.
- `Type=`: cách systemd xác định service startup/đời process.
- `User=`/`Group=`: identity runtime cho system service.
- `WorkingDirectory=`: cwd.
- `Environment=`/`EnvironmentFile=`: một số biến môi trường.
- `StandardOutput=`/`StandardError=`: định tuyến output.
- `Restart=` và policies liên quan: khi nào restart service.
- `TimeoutStartSec=` và timeout options: giới hạn thời gian theo service type/operation.

Tên property/semantics có thể khác theo phiên bản systemd. Đây là minh họa khái niệm, không phải yêu cầu tự sửa unit production.

### 14.3. `Type=oneshot` cho tác vụ kết thúc

Một job một lần kiểu report/backup có thể phù hợp với `Type=oneshot`, khác với service daemon chạy liên tục. Khi được timer kích hoạt nhiều lần, cần hiểu unit phải quay về trạng thái thích hợp để được kích hoạt tiếp.

Nếu cấu hình `RemainAfterExit=yes` cho oneshot, service có thể vẫn được coi là **active** sau khi command thoát, ảnh hưởng các lần trigger tiếp theo. Không copy một template service dài hạn để chạy định kỳ mà chưa hiểu vòng đời.

### 14.4. systemd timer không đồng nghĩa một dòng cron

Một timer thường kích hoạt một service unit đã cấu hình. Ví dụ `example-report.timer` có thể kích hoạt `example-report.service` theo tên tương ứng. Timer chỉ quyết định trigger; **service mới quyết định executable, identity, environment, cwd và I/O**.

## 15. Mẫu systemd oneshot service có môi trường tường minh

Ví dụ **chỉ đọc để hiểu cấu trúc**, không tự tạo unit hay `systemctl enable` trong quá trình học:

```ini
# /etc/systemd/system/example-report.service (minh họa)
[Unit]
Description=Generate an example report

[Service]
Type=oneshot
User=reporter
Group=reporter
WorkingDirectory=/opt/example-app
Environment="APP_ENV=production"
Environment="PATH=/opt/example-app/.venv/bin:/usr/local/bin:/usr/bin"
UMask=0077
ExecStart=/opt/example-app/.venv/bin/python -m app.report
StandardOutput=journal
StandardError=journal
```

### 15.1. Điều gì được chọn rõ ở đây?

- `User`/`Group` đặt identity theo user/group phải tồn tại.
- `WorkingDirectory` xác định nơi relative path được giải quyết.
- `Environment` cung cấp biến theo unit syntax.
- `ExecStart` dùng **absolute interpreter path** nên không cần `source activate`.
- `UMask` ảnh hưởng mode của file mới tạo theo logic UNIX và policy khác.
- `StandardOutput=journal` và `StandardError=journal` gửi output đến journal theo cơ chế systemd hỗ trợ.

### 15.2. Những gì unit mẫu không bảo đảm

- Account `reporter` đã được tạo.
- Directory và Python environment hiện diện, thuộc owner phù hợp.
- Module `app.report` tồn tại và chạy thành công.
- Service có quyền đọc config, ghi output và truy cập network.
- Journal được cấu hình lưu giữ log đủ lâu hoặc đã có alert.
- Thông tin nhạy cảm trong output không bị lộ.
- Có timer kích hoạt định kỳ.
- Job có logic chống overlap/retry và idempotency.

**Không chạy unit mẫu trên máy thật nếu chưa hoàn thiện các điều kiện đó.**

### 15.3. `EnvironmentFile=` không phải script Bash

Một số service dùng:

```ini
EnvironmentFile=/etc/example-app/worker.env
```

Systemd đọc file theo cú pháp environment file riêng của nó; **không đồng nghĩa `source`/`eval` file đó bằng shell**. Các quy tắc quote/escape khác shell. Không sao chép một `.bashrc` hoặc file `.env` của framework vào `EnvironmentFile` rồi nghĩ mọi biểu thức `$VAR` và command substitution đều được tính như trong Bash.

### 15.4. Không đặt secret trực tiếp vào `Environment=` khi có lựa chọn tốt hơn

Environment có thể bị lộ qua công cụ xem process/unit và log theo quyền/platform. Với secret, cân nhắc systemd credentials/secret manager hoặc cơ chế đọc file/handle được bảo vệ phù hợp với hệ đích. Không xem `EnvironmentFile` mode `0600` là lời giải trọn vẹn cho mọi threat model.

### 15.5. `User=` và `Group=` không thay thế ACL/permission

Một service chạy bằng `reporter` có thể không mở được `/opt/example-app/config/secrets.json` nếu các directory cha thiếu traverse/search hoặc ACL từ chối. Không chạy root chỉ để tránh thiết kế permission.

## 16. systemd timer: kích hoạt service theo lịch

Ví dụ timer tương ứng, **chỉ minh họa**:

```ini
# /etc/systemd/system/example-report.timer (minh họa)
[Unit]
Description=Schedule the example report

[Timer]
OnCalendar=*-*-* 02:30:00
Persistent=true
Unit=example-report.service

[Install]
WantedBy=timers.target
```

Timer trên mô tả một lịch theo calendar, và chỉ hoạt động khi unit được cài/khởi chạy theo cơ chế systemd tương ứng. `Persistent=true` có thể khiến timer calendar-triggered thực hiện catch-up sau thời gian không active theo logic systemd, **không hứa tái tạo mọi lần chạy đã lỡ hoặc đảm bảo exactly once**.

### 16.1. Khác `OnCalendar` và monotonic timers

| Loại trigger | Tính chất | Ví dụ |
| --- | --- | --- |
| `OnCalendar=` | Dựa trên lịch/ngày giờ thực | Hằng ngày lúc 02:30 |
| `OnBootSec=` | Tương đối với thời điểm boot | Sau khi boot một khoảng |
| `OnUnitActiveSec=` | Tương đối với lần unit được active gần nhất theo logic timer | Kích hoạt lại theo chu kỳ |
| `OnUnitInactiveSec=` | Tương đối với lần unit trở nên inactive | Chờ sau khi job kết thúc |
| `Persistent=` | Bù một số lần bỏ lỡ với calendar timers | Phụ thuộc state/implementation |

Không nên cộng nhầm các kiểu trigger với lịch cron hoặc coi chúng tương đương về thời điểm chạy, wake-up behavior và missed runs.

### 16.2. `AccuracySec` và `RandomizedDelaySec`

Systemd timers có những cơ chế điều chỉnh mức chính xác/khoảng trễ để tối ưu load, tránh hàng nghìn máy chạy công việc cùng một thời điểm. Vì vậy, ngay cả với `OnCalendar` ở một giây cụ thể, thực tế kích hoạt có thể bị **coalescing hoặc delay** theo timer settings và trạng thái hệ thống.

Với nghiệp vụ nhạy về deadline, phải tính đến scheduling latency, đồng bộ thời gian, load, retry và validation của trạng thái nghiệp vụ.

### 16.3. Timer kích hoạt service đang chạy thì sao?

Một timer thường không tự khởi tạo **một bản sao độc lập** của cùng service unit khi unit ấy còn đang active. Behavior cụ thể phụ thuộc unit state/type. Nó không thay một khóa phân tán khi bạn có **nhiều host**, nhiều timer khác nhau hoặc nhiều instance/template units cùng ghi vào một nguồn dữ liệu.

### 16.4. `Persistent` cần được hiểu đúng

`Persistent=true` ghi nhớ trạng thái calendar timer theo cơ chế systemd và có thể chạy ngay khi timer active lại nếu đã bỏ lỡ lần kích hoạt phù hợp. Nó không đảm bảo lịch sử tất cả các mốc đã bỏ lỡ sẽ được chạy lần lượt, không thay queue và không bảo đảm action đã commit nếu service thất bại.

### 16.5. Chỉ quan sát timer

Trên host có systemd và quyền thích hợp:

```sh
systemctl list-timers --all
```

Lệnh đọc danh sách timer và lịch theo khả năng systemd. Không cần tạo timer mới để học cách quan sát. Lệnh có thể vắng mặt hoặc không hoạt động trong container/WSL/image không dùng systemd làm manager.

## 17. Đọc trạng thái và journal của systemd

Các lệnh thường dùng, **chỉ đọc**:

```sh
systemctl status example-report.service
systemctl status example-report.timer
systemctl list-timers --all
journalctl -u example-report.service --no-pager
```

`example-report.*` là tên minh họa; trên host thật, hãy dùng unit được phép kiểm tra. `journalctl` có thể yêu cầu quyền xem log và journal retention khác nhau giữa hosts.

### 17.1. Status của service không đồng nghĩa nghiệp vụ thành công

Một oneshot service đã exit code 0 có thể vẫn tạo file sai nội dung hoặc bỏ qua transaction cần thiết. Ngược lại, service có `ExecStart` trả nonzero nhưng wrapper swallow lỗi có thể báo success. Hãy kết hợp:

- Exit status và result của unit.
- Output/stderr có cấu trúc.
- Thời điểm thực sự chạy.
- Hậu điều kiện nghiệp vụ.
- Chỉ số/alert cho những lần trigger không xảy ra.

### 17.2. `systemctl status` không thay log có retention

Lệnh có thể chỉ hiển thị một phần log gần đây; journal có thể volatile, bị rotate hoặc bị giới hạn. Với job cần audit, thiết kế logging/retention theo policy thay vì cho rằng một lần `systemctl status` đủ truy xuất mọi lần chạy.

### 17.3. `systemctl show` giúp đọc property

```sh
# Ví dụ đọc properties của unit đã tồn tại:
systemctl show example-report.service -p User -p Group -p WorkingDirectory -p ExecStart
```

Cú pháp và output systemd-specific. Đừng suy rằng mọi thuộc tính được hiển thị đều là kết quả **đã effective** khi runtime bị áp namespace, credential hoặc policy bổ sung.

### 17.4. User services khác system services

Có `systemctl --user` để làm việc với **user service manager**, khác system instance. Một user service có environment của **user manager**, không tự kế thừa mọi thay đổi mới của một tab terminal. Login session, linger và user manager lifetime có thể quyết định liệu service tiếp tục chạy sau logout.

Không đổi từ `systemctl` sang `systemctl --user` mà mặc định mọi property `User=`/`Group=` hoặc quyền hệ thống đều hoạt động giống nhau.

## 18. systemd: environment truyền vào process từ đâu?

Environment của service chịu ảnh hưởng từ **manager environment**, unit configuration và các cơ chế service manager theo quy tắc systemd. Các nguồn thường xét gồm:

- `Environment=` trong unit và drop-ins.
- `EnvironmentFile=` trong unit.
- Environment do manager/service settings cấp.
- `PassEnvironment=`, `UnsetEnvironment=` và tùy chọn liên quan.
- Cấu hình account như `User=`, PAM hoặc môi trường khởi chạy theo deployment.
- Đường dẫn executable/arguments, nhưng **không tự nạp shell profile**.

### 18.1. `Environment=` không phải `export` trong Bash

```ini
[Service]
Environment="APP_MODE=scheduled"
Environment="LANG=C.UTF-8"
```

Từng dòng tuân cú pháp parsing của unit files, không có command substitution Bash. `C.UTF-8` phải được OS/runtime hỗ trợ nếu ứng dụng cần locale ấy; không đặt tùy tiện cho mọi image.

### 18.2. `EnvironmentFile` có quyền file và thời điểm đọc riêng

```ini
[Service]
EnvironmentFile=/etc/example-app/job.env
```

File path phải tồn tại và đọc được trong ngữ cảnh manager theo cơ chế systemd. Không xem nó là `.env` của framework, không source nó bằng Bash để “bắt chước” systemd. Quyền file/parent directory và trust boundary quan trọng vì giá trị được truyền vào process của service.

### 18.3. Vì sao đổi `~/.bashrc` không sửa service?

System service thường không được tạo từ Bash tương tác của user. User service cũng có thể được launch từ user manager đã tồn tại trước khi terminal thay PATH. Khi environment của launcher thay đổi, process/service cũ không tự nhận cập nhật.

Hãy thay ở **configuration source đúng**, dùng quy trình reload/restart được ủy quyền nếu cần, và xác minh environment trong process thực tế. Không restart production service chỉ để thử giả thuyết.

### 18.4. `ExecStart` với arguments khác câu command Bash

```ini
[Service]
ExecStart=/usr/bin/printf hello
```

Ở đây systemd tự parse executable và arguments theo quy tắc unit, **không phải** chuỗi `sh -c '...'`. Một câu như:

```ini
# SAI nếu kỳ vọng redirection shell (minh họa):
# ExecStart=/usr/bin/printf hello > /tmp/example.out
```

không khiến `>` được shell tự redirect như trong Bash. Dùng `StandardOutput=` khi phù hợp với requirement, hoặc wrapper script đã review nếu thật sự cần shell grammar.

### 18.5. Không “kích hoạt venv” trong systemd nếu đã có absolute Python

```ini
ExecStart=/opt/example-app/.venv/bin/python -m app.report
```

Interpreter path đã chọn môi trường Python venv. Không cần `source /opt/example-app/.venv/bin/activate` trước để hệ Python tìm đúng site-packages. Tuy nhiên, những subprocess do Python gọi bằng **tên trần** vẫn có thể cần PATH được khai báo phù hợp.

## 19. systemd và quyền truy cập filesystem, network

Systemd service có thể chạy trong phạm vi hạn chế bởi options sandboxing và mount namespaces. Quyền của user không phải yếu tố duy nhất.

Các directive thường gặp để thiết kế theo nhu cầu:

| Directive/nhóm | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `User=`/`Group=` | Identity của service process | Account và group phải phù hợp |
| `UMask=` | Giới hạn permission bits của file mới | ACL/mount policy vẫn tác động |
| `WorkingDirectory=` | CWD process | Không tự tạo directory |
| `RuntimeDirectory=` | Directory runtime do manager quản lý | Có lifecycle/ownership theo systemd |
| `StateDirectory=` | Persistent state directory theo policy | Khác directory tạm |
| `CacheDirectory=` | Cache path theo service | Không phải secret store |
| `LogsDirectory=` | Log directory theo policy | Có quyền và retention cần xác định |
| `ProtectSystem=` | Hạn chế ghi vào các phần filesystem | Có thể gây lỗi ghi nếu chưa cấp writable paths |
| `ReadWritePaths=` | Chọn paths writable trong một số sandbox modes | Không override ACL/mount read-only tuyệt đối |
| `PrivateTmp=` | Cung cấp phạm vi temp riêng cho service | Không giả định cùng `/tmp` host |
| `NoNewPrivileges=` | Hạn chế tăng đặc quyền theo policy | Không thay logic quyền ứng dụng |

### 19.1. Lỗi “đường dẫn tồn tại nhưng service không thấy”

Nếu service bật `PrivateTmp=` hoặc mount namespace khác, `/tmp/report.dat` mà terminal host nhìn thấy có thể **khác** `/tmp/report.dat` trong service. Tương tự, container path mapping và permissions có thể khác môi trường phát triển.

### 19.2. Cấp writable directory đúng chỗ

Một service cần ghi output có thể dùng directory được quản lý theo `StateDirectory`/`RuntimeDirectory` hoặc writable path phù hợp, thay vì mở toàn bộ root filesystem để ghi. Cần phân biệt data cần bền vững sau reboot với data tạm được cleanup.

### 19.3. Mạng của service có thể khác terminal

Service có thể start trước khi network sẵn sàng, bị firewall/proxy/namespace restriction hoặc phụ thuộc DNS/mount chưa hoàn tất. `After=network.target` không tự đảm bảo mọi external endpoint đã sẵn sàng; dependency ordering khác readiness check. Job nên có timeout/retry có giới hạn và quan sát lỗi thật.

### 19.4. Cấu hình sandboxing là công việc có kiểm chứng

Không tự tắt `ProtectSystem` hoặc thêm toàn bộ filesystem vào `ReadWritePaths` chỉ để service “chạy được”. Hãy xác định operation nào bị chặn, quyền nào thực sự cần và xác minh theo security policy của hệ thống.

## 20. Chẩn đoán service theo tầng, không chỉ theo dòng log

Một ví dụ: systemd báo service thất bại khi gọi script Python. Kiểm tra:

1. Timer/service có **được kích hoạt** hay không?
2. `ExecStart` có trỏ executable thực? File có tồn tại không?
3. `WorkingDirectory` có hợp lệ và accessible?
4. `User`/`Group` có chạy dưới account đúng?
5. `PATH`/`Environment`/`EnvironmentFile` có giá trị hợp lệ?
6. Python environment có module/package cần dùng?
7. Input/config/secret paths có thể đọc bởi service?
8. Output/temp/cache directories có writable đúng policy?
9. Có network/mount readiness và timeout không?
10. Exit code, journal và hậu điều kiện nghiệp vụ nói gì?

### 20.1. Đo trong process bị lỗi thay vì đo ở terminal

Nếu service chạy dưới UID `reporter` và một Bash login shell khác được mở dưới UID `developer`, `which python` trong terminal developer chỉ là **bằng chứng ở môi trường khác**. Dùng cấu hình unit và logging có kiểm soát hoặc một diagnostic command được phép trong chính service context.

### 20.2. Tách lỗi khởi động và lỗi nghiệp vụ

- `ExecStart` sai path: manager có thể không launch được.
- CWD không accessible: process có thể chưa bắt đầu.
- Interpreter chạy nhưng không import được module: lỗi dependency.
- App gọi network và timeout: lỗi runtime/dependency.
- App chạy xong 0 nhưng output sai: lỗi nghiệp vụ/validation.

Mỗi tầng yêu cầu cách sửa khác; đừng áp một thay đổi PATH cho mọi lỗi.

### 20.3. `daemon-reload` và restart có phạm vi khác

Trên systemd, cập nhật unit file và cập nhật process đang chạy là hai việc khác; thao tác reload unit definitions khác thao tác restart service. Chúng có thể ảnh hưởng production. Trong bài này chỉ đọc cấu hình và trạng thái, **không thực hiện** các lệnh sửa lịch/enable/restart.

## 21. Windows Task Scheduler: trigger, action và môi trường process

**Task Scheduler** trên Windows có thể kích hoạt tác vụ theo thời gian, lúc boot, logon, sự kiện hoặc điều kiện khác. Một task có thể gồm nhiều **triggers**, **actions**, **conditions**, **settings** và **security options**. Action mới quyết định executable được khởi chạy; task không tự là PowerShell hay CMD.

### 21.1. Cấu hình action minh họa

```text
Program/script:
  C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe

Add arguments:
  -NoProfile -NonInteractive -File "C:\Ops\Jobs\daily-report.ps1"

Start in:
  C:\Ops\Jobs
```

Đây là **ví dụ cấu hình**, đường dẫn script có thể chưa tồn tại. `powershell.exe` là Windows PowerShell, còn `pwsh.exe` là PowerShell 7+ khi đã cài. Chúng không mặc nhiên cùng modules, encoding, phiên bản hoặc default behavior.

### 21.2. Ba trường action có nhiệm vụ khác nhau

| Trường | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| Program/script | Executable cần chạy | Gõ cả command string vào một ô |
| Add arguments | Các tham số của executable | Quote sai đường dẫn có khoảng trắng |
| Start in | Working directory của process | Để trống rồi script tìm nhầm relative files |
| Security options | Tài khoản và token | Nhầm với user đang mở desktop |
| Conditions/Settings | Điều kiện, timeout, retry và concurrency | Nghĩ đúng giờ trigger chắc chắn job chạy |

“Start in” chỉ directory, không phải path của script. Trong một số UI/cơ chế Task Scheduler, bao dấu quote quanh giá trị Start in có thể làm đường dẫn không được xử lý như mong đợi; thử trong đúng task configuration.

### 21.3. Vì sao dùng `-NoProfile` và `-NonInteractive`?

`-NoProfile` giúp tránh phụ thuộc vào PowerShell profile cá nhân. `-NonInteractive` giúp thể hiện rằng command không thể yêu cầu input tương tác theo cách bình thường; nó **không** biến một script có `Read-Host`/GUI prompt thành job hoàn tất tự động.

Các option của `powershell.exe` và `pwsh.exe` cần được kiểm tra trên phiên bản chạy thực. Không tự vượt PowerShell Execution Policy của tổ chức chỉ để làm script chạy được.

### 21.4. Script PowerShell có thể tự xác định directory chứa nó

Trong file PowerShell script:

```powershell
$configPath = Join-Path $PSScriptRoot 'config.json'
```

`$PSScriptRoot` thường chứa directory của script file đang chạy. Nó khác `Get-Location` là current working directory. Nếu command chạy tương tác hoặc từ `-Command` thay vì file, giá trị/ngữ cảnh có thể khác.

### 21.5. Không coi action như một shell tương tác

Một Task Scheduler action gọi executable với arguments; redirection, pipe và command chaining chỉ tồn tại **nếu có một shell cụ thể phân tích chúng**. Trong PowerShell, `&` là call operator; trong CMD, `&` nối command. Cần chọn interpreter đúng và quote theo parser thực.

## 22. Account, quyền và ổ mạng trong scheduled tasks

Một task có thể chạy với local/domain/service account và logon mode khác terminal. **Cùng username** không bảo đảm cùng access token, UAC privileges, network credentials hoặc mapped drives.

### 22.1. Đo identity từ chính job

Trong Windows PowerShell:

```powershell
whoami
whoami /groups
Get-Location
[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
```

Đây là các lệnh **chỉ quan sát** process hiện tại. Khi người dùng chạy chúng trong terminal cá nhân, kết quả chưa nói gì về job thực sự được Task Scheduler launch.

### 22.2. Ổ đĩa mapped như `Z:` có thể không tồn tại

Mapped drives thường phụ thuộc logon session và account. Job chạy non-interactive có thể không thấy `Z:\Reports` dù người dùng thấy nó trong Explorer.

Đối với network shares, UNC path dạng:

```text
\\fileserver\team-share\reports
```

thường dễ định nghĩa hơn khi ứng dụng hỗ trợ. Nhưng UNC vẫn cần network connectivity, share permissions, NTFS ACL và credential của **task account**; không nên lưu password plaintext trong command line.

### 22.3. UAC elevation không sửa mọi lỗi

**Run with highest privileges** có thể đổi token của task nếu account/policy cho phép. Nó không bổ sung Python dependencies, không tự gắn network drives, không sửa working directory, và tăng rủi ro nếu script chưa tin cậy. Chỉ dùng khi nhiệm vụ có quyền yêu cầu và đã được phê duyệt.

### 22.4. Môi trường user đã đổi nhưng task vẫn dùng PATH cũ

Task Scheduler service, IDE hoặc process launcher lâu dài có thể được tạo trước khi User PATH thay đổi. Một task mới launch theo cơ chế đó có thể có effective environment khác terminal vừa mở. Hãy đo trong job và cấu hình đúng launcher/task, không liên tục sửa Machine PATH.

### 22.5. “Run whether user is logged on or not” không cung cấp desktop

Mode này có thể dùng non-interactive logon session. Job không nên cần browser click, message box, RDP desktop hoặc terminal input. Nếu script cố prompt, hãy thay bằng CLI parameters/config và cơ chế error handling.

## 23. PowerShell, CMD và mã kết thúc trong Task Scheduler

### 23.1. Quan sát task bằng công cụ chỉ đọc

Trên Windows PowerShell có ScheduledTasks module và quyền phù hợp:

```powershell
Get-ScheduledTask -TaskName 'ExampleReport'
Get-ScheduledTaskInfo -TaskName 'ExampleReport'
```

Trong CMD/PowerShell:

```bat
schtasks /query /fo LIST /v
```

Các command có thể trả lỗi nếu task chưa tồn tại hoặc user không có quyền xem. Output verbose có thể chứa đường dẫn, command arguments và account nhạy cảm: **không dán toàn bộ log vào nơi công khai**.

### 23.2. Last Run Result `0x0` không bảo đảm nghiệp vụ thành công

Một action có thể trả success dù đã bỏ qua lỗi của child process. Cần đối chiếu **Last Run Time**, lịch trigger, action status, log ứng dụng, output file và hậu điều kiện thực.

### 23.3. CMD dùng `/C` cho one-shot task

```bat
rem Cú pháp minh họa, không có script thật:
rem cmd.exe /D /C "call C:\Ops\Jobs\report.cmd"
```

`/C` chạy command rồi kết thúc CMD con. `/D` vô hiệu AutoRun của Command Processor cho child, giảm side effect startup; `/K` giữ CMD sống và có thể khiến task không kết thúc. Trong batch gọi batch, `CALL` giúp dòng sau trong batch cha được thực thi.

### 23.4. PowerShell cần truyền exit code đúng lúc

```powershell
# Mẫu script cho một executable native đã kiểm chứng:
& 'C:\Ops\Tools\report.exe' '--daily'
$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Report command failed with code $code"
    exit $code
}
exit 0
```

`$LASTEXITCODE` chứa status của native executable gần nhất theo semantics PowerShell. Nó không tương đương `$?` Boolean và không thay xử lý terminating/non-terminating errors của PowerShell cmdlets. Script phải xử lý riêng từng loại lỗi và tránh `exit 0` vô điều kiện che thất bại.

### 23.5. Đừng launch job con rồi thoát ngay nếu cần đợi

Một script gọi `Start-Process` hoặc background job rồi return có thể khiến Task Scheduler thấy action kết thúc trước khi công việc thật xong. Chọn cách tạo process có **wait, timeout và status propagation** theo runner được hỗ trợ.

## 24. Task Scheduler: missed runs, điều kiện và overlap

Ngoài trigger theo giờ, task có thể chịu ảnh hưởng từ các tùy chọn:

- Chỉ chạy khi máy idle.
- Chỉ chạy nếu có nguồn AC hoặc network theo policy.
- Wake machine nếu hardware/policy hỗ trợ.
- Chạy sau khi bỏ lỡ schedule trong điều kiện phù hợp.
- Dừng nếu chạy quá lâu.
- Retry khi thất bại theo cấu hình.
- Khi instance trước còn chạy: không mở mới, queue, parallel hoặc dừng instance cũ theo lựa chọn.

### 24.1. Trigger đến giờ không chứng minh process đã được launch

Máy sleep/offline, điều kiện pin/network, task disabled, account login restrictions hoặc permissions có thể ngăn action bắt đầu. Phải phân biệt **đến mốc lịch**, **scheduler quyết định run** và **process thực sự chạy**.

### 24.2. “Run as soon as possible after missed start” không phải queue exactly-once

Đừng suy scheduler lưu và chạy lại **mọi lần missed** theo thứ tự. Với yêu cầu dữ liệu ngày, ứng dụng cần checkpoint theo business date và idempotency.

### 24.3. Concurrency policy chỉ áp trong phạm vi task

Nếu cùng report còn được kích hoạt từ CI hoặc host khác, policy “không chạy task mới khi task đang chạy” của một task registration không giải quyết overlap ở toàn hệ thống. Cần lock/dedup theo phạm vi dữ liệu.

### 24.4. Terminate không luôn cho cleanup chạy

Nếu Task Scheduler dừng process do timeout hoặc máy mất điện, `finally`/trap hoặc cleanup handler có thể không thực thi. Thiết kế temp artifacts, partial outputs và stale locks có cơ chế phục hồi.

## 25. Windows Service không đồng nghĩa Scheduled Task

**Service Control Manager** quản lý Windows Services với lifecycle, account, restart/recovery và service control protocol. **Task Scheduler** chủ yếu kích hoạt job theo trigger/action.

| Tiêu chí | Windows Service | Task Scheduler |
| --- | --- | --- |
| Mục tiêu | Background process lâu dài | Job theo lịch/trigger |
| Identity | Service account/Service SID và token | Task principal/logon mode |
| Vòng đời | Start/stop/control/recovery | Run/finish/retry/timeout theo task |
| Interaction | Thường non-interactive | Không nên dựa GUI, tùy task mode |
| Logging | Event Log/app telemetry/files | Task History và action logs |

### 25.1. PowerShell script không tự là Service binary hợp lệ

Chỉ đăng ký `powershell.exe -File script.ps1` như một Windows Service thô **không bảo đảm** process đáp ứng Service Control Manager protocol. Để có service đúng cần executable tích hợp SCM hoặc service host/wrapper phù hợp; với job one-shot, Task Scheduler thường rõ ràng hơn.

### 25.2. Service account khác desktop user

LocalSystem, NetworkService, virtual accounts, domain service account hoặc gMSA có tokens, profile và network permissions khác nhau. `whoami` trong desktop terminal không phải chứng cứ cho service.

### 25.3. Recovery policy không thay transaction/idempotency

Service tự restart sau failure có thể lặp lại bước đã làm một nửa. Với thao tác quan trọng, ứng dụng phải định nghĩa checkpoint/retry và chống xử lý trùng, không chỉ bật restart.

### 25.4. Không nhúng secret vào arguments

Command line, task metadata, unit files và log có thể lộ dữ liệu theo quyền/platform. Dùng secret delivery/credential store phù hợp, không đưa password plaintext vào script hoặc arguments chỉ để không phải nhập tương tác.

## 26. macOS: `launchd` là cơ chế quan trọng, không phải “cron trên Mac”

Trên macOS, **launchd** quản lý nhiều công việc nền, agents và daemons. Cron có thể hiện diện ở một số hệ, nhưng các job tích hợp với startup/session macOS thường dùng launchd. Không lấy file crontab Linux làm cấu hình tự động chạy chuẩn cho mọi bản macOS.

### 26.1. LaunchAgents và LaunchDaemons

| Loại | Ngữ cảnh chung | Khi nào cân nhắc |
| --- | --- | --- |
| LaunchAgent | User/session domain | Công việc liên quan user context |
| LaunchDaemon | System domain, không dành cho GUI tương tác của user | Background service/system job |
| User LaunchAgent folder | Thường có `~/Library/LaunchAgents` | User quản lý agents của mình |
| System-level folders | Thường có `/Library/LaunchAgents`, `/Library/LaunchDaemons` | Cần quyền và quy trình quản trị |

Giá trị effective environment còn phụ thuộc bootstrap domain, identity, system policy và platform version; không chỉ nơi đặt file plist.

### 26.2. Ví dụ property list theo cấu trúc launchd

Ví dụ **chỉ đọc** để hiểu:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>org.example.report</string>

  <key>ProgramArguments</key>
  <array>
    <string>/opt/example-app/.venv/bin/python</string>
    <string>-m</string>
    <string>app.report</string>
  </array>

  <key>WorkingDirectory</key>
  <string>/opt/example-app</string>

  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>2</integer>
    <key>Minute</key><integer>30</integer>
  </dict>

  <key>StandardOutPath</key>
  <string>/var/tmp/example-report.out</string>
  <key>StandardErrorPath</key>
  <string>/var/tmp/example-report.err</string>
</dict>
</plist>
```

Các path và label chỉ là minh họa. File logs có thể ghi dữ liệu thật và directory phải writable bởi **identity của job**; không sử dụng path ví dụ trong production.

### 26.3. `ProgramArguments` khác command string shell

Mảng `ProgramArguments` chỉ định executable cùng arguments; launchd **không tự thêm `/bin/sh -c`** để mở rộng pipe, glob, redirection hoặc biến Bash. Nếu thật sự cần shell grammar, dùng wrapper script đáng tin với interpreter phù hợp và đối số được kiểm soát.

### 26.4. Không giả định `PATH` và profile từ Terminal.app

Một LaunchAgent không tự đọc `~/.zshrc` hoặc `~/.bash_profile` như một shell tương tác. Tương tự, thay environment của Terminal.app không làm launchd manager đã chạy tự kế thừa biến mới. Chỉ định executable, working directory và environment cần thiết trong cơ chế cấu hình của job.

### 26.5. Timing trên máy sleep có đặc điểm riêng

`StartCalendarInterval`, `StartInterval`, `RunAtLoad` và `KeepAlive` điều khiển các kiểu trigger/lifecycle khác nhau, nhưng hành vi khi Mac ngủ, wake hoặc bỏ lỡ lịch cần kiểm tra theo phiên bản macOS và chính sách năng lượng. Không coi chúng là cùng semantics với cron `@reboot` hay systemd `Persistent=true`.

### 26.6. Quan sát launchd mà không đăng ký job

Trong ngữ cảnh phù hợp:

```sh
launchctl list
```

Lệnh có thể liệt kê jobs trong domain hiện tại và còn phụ thuộc quyền. Các lệnh `launchctl bootstrap`/`bootout`/`kickstart` có thể thay trạng thái service; **không tự chạy** chỉ để xem một bài về environment.

## 27. Bảng so sánh cron, systemd timer, Task Scheduler và launchd

| Đặc điểm | cron | systemd timer + service | Windows Task Scheduler | macOS launchd |
| --- | --- | --- | --- | --- |
| Môi trường đích phổ biến | Unix/Linux | Linux có systemd | Windows | macOS |
| Định nghĩa lịch | Crontab | Timer unit | Trigger definitions | plist keys |
| Command process | Thường qua shell theo cron | `ExecStart` theo unit parser | Action executable/arguments | `ProgramArguments` |
| CWD | Phụ thuộc cron/shell/job | `WorkingDirectory=` | Start in | `WorkingDirectory` |
| Identity | User/system crontab | `User=`/user manager | Task principal/token | Agent/daemon domain/account |
| Variables | Crontab env và daemon | Unit/manager environment | Task/process context | plist/manager context |
| Stdout/stderr | Mail/file theo cấu hình | Journal/StandardOutput | Action/process logs | StandardOutPath/ErrorPath |
| Missed-run policy | Tùy implementation, thường giới hạn | `Persistent` cho calendar timer | Task settings | launchd semantics theo platform |
| Concurrency | Có thể overlap | Unit state ảnh hưởng overlap | Multiple instances policy | Job/lifecycle theo launchd |
| Monitoring | Cron logs + app telemetry | systemctl/journalctl | Task history + Event Logs | launchctl/logs/app telemetry |

Bảng là **so sánh khái niệm**, không bảo đảm các công cụ có sự tương đương 1:1. Ví dụ “restart” của systemd service không đồng nghĩa “retry” một scheduled task, và “missed-run” khác nhau đáng kể.

### 27.1. Đừng chuyển đổi cấu hình giữa hệ thống bằng find/replace

Một dòng:

```cron
30 2 * * * ...
```

không được dịch tự động thành một plist/Task Scheduler trigger và cho rằng UTC/DST, missed starts, overlap và error handling giữ nguyên. Phải xác định timezone, deadline, idempotency và runtime account của job trên **từng nền tảng**.

### 27.2. Khi nào nên chọn scheduler riêng của ứng dụng?

Nếu business workflow cần queue bền vững, transaction, retry với exponential backoff, dependency DAG, concurrency distributed hoặc theo dõi từng business event, một scheduler hệ điều hành đơn giản có thể không đủ. Có thể dùng orchestration/job queue được quản lý, nhưng vẫn phải hiểu **môi trường của worker process** như trong bài này.

## 28. Tái tạo môi trường job bằng cách không tự tạo lịch mới

Để chẩn đoán, không nhất thiết phải cài cron entry hoặc bật service thật ngay. Bạn có thể tách một **script có thể gọi thủ công** và một lớp scheduler mỏng.

### 28.1. Mẫu script Bash chẩn đoán chỉ đọc

```bash
#!/usr/bin/env bash
set -u

printf 'diagnostic-start\n'
printf 'uid=%s\n' "$(id -u)"
printf 'cwd=%s\n' "$PWD"
printf 'shell-path=%s\n' "${SHELL-<unset>}"
printf 'home-set=%s\n' "$([ -n "${HOME-}" ] && printf yes || printf no)"
printf 'python-command=%s\n' "$(command -v python3 || printf '<not-found>')"
printf 'utc-time=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
```

Đoạn này đọc identity, cwd, một số dấu hiệu environment và command lookup; nó **không in toàn bộ environment**. Tuy nhiên, một absolute path hoặc user ID vẫn có thể nhạy cảm trong môi trường đặc biệt: chỉ log nội dung được phép.

### 28.2. Mẫu PowerShell chẩn đoán tương ứng

```powershell
Write-Output 'diagnostic-start'
Write-Output "user=$([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)"
Write-Output "cwd=$(Get-Location)"
Write-Output "temp=$([System.IO.Path]::GetTempPath())"
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Source
Get-Date -AsUTC -Format 'yyyy-MM-ddTHH:mm:ssZ'
```

**Lưu ý:** `Get-Date -AsUTC` có trong các phiên PowerShell mới hơn, không phải cú pháp chắc chắn của Windows PowerShell 5.1. Với Windows PowerShell 5.1 có thể dùng `[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')` và kiểm tra format theo culture nếu cần dữ liệu máy. Trên non-Windows, `WindowsIdentity` không áp dụng cùng cách. Mẫu này hướng đến PowerShell Windows có API tương ứng.

### 28.3. So sánh kết quả từ hai ngữ cảnh

Dùng cùng script trong terminal dev và trong job test có quyền phù hợp, rồi so:

- Danh tính/account thực.
- CWD, HOME, TEMP/TMPDIR.
- Interpreter path/version.
- Các đường dẫn executable không nhạy cảm.
- Locale/timezone.
- Quyền đọc/ghi trên một **test directory** được phép.
- stdout/stderr/exit code.

Chỉ thay **một yếu tố mỗi lượt** để biết liệu PATH, cwd, identity hay dependency là nguyên nhân.

### 28.4. “Thử dưới user service” cũng cần quyền

Dùng `sudo -u` hoặc `runas` có thể thay environment theo policy và không tái hiện đầy đủ service manager restrictions/mount namespace. Không dùng elevated account hoặc override security policy để cố giả lập service. Một job test chạy qua **cùng manager và unit config** thường mới là chứng cứ mạnh nhất, nhưng phải được phép cấu hình nó.

## 29. Những yếu tố bảo mật riêng của tác vụ không giám sát

Job chạy tự động có thể xử lý bí mật khi không có người theo dõi. Vì vậy, rủi ro không chỉ là “không chạy được” mà còn “chạy sai quyền, sai binary, sai output location”.

### 29.1. Quyền tối thiểu

- Chọn account service riêng khi phù hợp.
- Chỉ cấp read cho config, write cho output/temp directory cần thiết.
- Không đặt workspace do user không tin cậy ghi được lên đầu PATH.
- Giới hạn network/registry/secret access theo job.
- Không yêu cầu Administrator/root cho mọi automation mặc định.
- Với job có destructive actions, xác thực target path và ownership trước khi chạy.

### 29.2. Không đặt secret trong command line hoặc file lịch

Một số lịch/task/unit cho phép người có quyền đọc configuration thấy arguments và environment. Token trong `--password=...`, crontab, unit `Environment=` hoặc task action có thể bị lộ theo quyền đọc metadata/log. Dùng cơ chế secret delivery được hệ hỗ trợ và policy tổ chức phê duyệt.

### 29.3. Log có thể thành kênh rò rỉ

Bash `set -x`, PowerShell transcript/verbose, command echo của CMD hoặc installer logs có thể in variables, request headers hoặc path chứa credential. Thêm `chmod 600` cho file secret không ngăn nó bị in ra log. Thiết kế log tối thiểu, masking và retention phù hợp.

### 29.4. Input chưa tin cậy và shell injection

Đừng nối tùy ý tên branch, filename, user ID hoặc URL do người dùng nhập thành:

```text
sh -c "<user input>"
cmd /C "<user input>"
powershell -Command "<user input>"
```

Dữ liệu có thể chứa dấu `;`, `&`, `|`, `>`, `$()`, `%VAR%` hoặc quote được shell xử lý thành cú pháp. Ưu tiên executable cụ thể và arguments theo API process; khi buộc dùng shell, validate input theo ngữ cảnh và chạy với quyền tối thiểu.

### 29.5. Chương trình được chọn qua PATH là trust boundary

`PATH=/tmp/project-bin:$PATH` có thể khiến job chạy executable do user khác tạo. Môi trường không tương tác khó quan sát hơn, nên ưu tiên absolute paths hoặc directories do deploy/toolchain đáng tin kiểm soát. Đừng tin “chạy lúc nửa đêm” làm command trở nên an toàn.

## 30. Playbook khi job không chạy hoặc chạy khác terminal

Hãy kiểm tra **đúng tầng**, không sửa cron/PATH/quyền đồng thời khi chưa có bằng chứng.

### 30.1. Scheduler có nhận trigger?

- Cron daemon chạy không, đúng loại crontab/user chưa?
- systemd timer active không, next trigger thế nào?
- Task Scheduler enabled không, có conditions về pin/network/idle không?
- launchd job đã được nạp đúng domain chưa?
- Host có bật, đồng hồ/timezone đúng và không có missed-run case không?

Một script sửa đúng vẫn không chạy nếu trigger không xuất hiện.

### 30.2. Có khởi tạo được process?

Nếu executable path, working directory, account hoặc quyền logon không phù hợp, action có thể fail **trước khi** application code chạy. Đọc log/scheduler result để phân biệt launch failure với lỗi chương trình.

### 30.3. Environment process khác terminal chỗ nào?

```text
identity  -> UID/GID hoặc Windows token
PATH      -> công cụ nào được tìm thấy
cwd       -> relative paths trỏ tới đâu
HOME      -> config/credential path
LANG/TZ   -> format ngày giờ và timezone
temp      -> TMPDIR/TEMP và permission
runtime   -> Python/Node/Java executable thực
```

Chỉ log các biến không nhạy cảm cần điều tra; không in toàn environment chứa token.

### 30.4. Process có hoàn thành không?

Xác minh timeout, exit status, stderr, file output và trạng thái process phụ trợ. Job có thể chạy thật nhưng chờ input, network, lock hoặc bị terminate.

### 30.5. Nghiệp vụ đã hoàn tất chưa?

Một log `completed` hoặc exit `0` chưa chứng minh đã commit giao dịch hoặc tạo report hợp lệ. Cần hậu điều kiện: file checksum/schema, DB update, API result, checkpoint theo kỳ xử lý.

### 30.6. Mẫu ghi bằng chứng

```text
Observed:
  Trigger reached scheduler.
  Action launched under service account.
  Relative config path resolved outside project root.
  Application exited with a file-open error.

Hypothesis:
  Working directory differs from interactive terminal.

Candidate:
  Declare WorkingDirectory/Start in or an absolute config path.

Validation:
  Run in the real job context; compare logs, exit and output.
```

## 31. Bảng lỗi thường gặp và lớp cần xem trước

| Triệu chứng | Lớp cần kiểm tra |
| --- | --- |
| Cron không tìm thấy `python` | PATH/interpreter trong cron job |
| Bash script gặp syntax error trong cron | `/bin/sh` khác Bash, shebang/cách gọi |
| `date +%F` dùng trực tiếp trong crontab sai | Quy tắc `%` của cron implementation |
| Cron output ngôn ngữ khác | Locale/`LANG`/`LC_*` trong job |
| Job tạo file có mode khác | Umask, ACL/default ACL, identity |
| Job chồng nhau | Interval, lock, concurrency và idempotency |
| Job không được bù khi host tắt | Missed-run policy |
| systemd `ExecStart` có `>` nhưng không redirect | Không đi qua shell mặc định |
| systemd lỗi khi đổi CWD | `WorkingDirectory`, quyền directory |
| service không ghi được dù file mode cho phép | Systemd sandbox/mount policy |
| timer calendar chạy muộn | Timer accuracy/delay/load |
| oneshot timer không trigger lại | Unit vẫn active, `RemainAfterExit` |
| Task Scheduler chạy trong directory lạ | Start in và script-relative path |
| Task không nhìn thấy `Z:` | Mapped drives khác logon session |
| Task không chạy khi máy dùng pin | Conditions/trigger policy |
| Task `Last Run Result` thành công nhưng thiếu report | Exit propagation và hậu điều kiện |
| `Activate.ps1` bị chặn | Execution Policy/trust, interpreter trực tiếp |
| CMD task chạy mãi | `/K`, input prompt, child process |
| Windows Service đọc config lỗi | Service account/token, NTFS ACL |
| launchd không thấy executable | `ProgramArguments` path, không nạp shell profile |
| Container path khác host | Mount, namespace, UID/GID |
| Temp còn lại sau timeout | Cleanup không chạy, orphan policy |
| Job có lỗi nhưng không có alert | Monitoring/logging chưa được thiết kế |
| Job ghi dữ liệu sai ngày | Scheduler timezone, app timezone, DST |

### 31.1. Sửa ít nhất có thể

Đổi một biến, path, account hoặc option được chứng minh gây lỗi rồi thử trên **chính job context**. Không mở `chmod -R 777`, bật admin/root hay tắt security policy chỉ để job tạm báo xanh.

### 31.2. Khi cần tạo test job

Một test task/service có thể tái hiện đúng environment manager hơn chạy trong terminal, nhưng phải được cấp phép, dùng dữ liệu thử, không làm hỏng production và có kế hoạch cleanup. Bài này không tự đăng ký hay kích hoạt lịch mới.

## 32. Bài thực hành kèm đáp án

**Quy tắc:** Các bài tập chủ yếu là **dự đoán và giải thích**. Không yêu cầu tự chỉnh crontab thật, enable systemd service, tạo Windows scheduled task hoặc nạp launchd job. Nếu thực hành, chỉ dùng sandbox và dữ liệu thử không chứa secret.

### Bài A — Cron có alias Python của người dùng?

User đặt alias `python=python3.12` trong `~/.bashrc`; cron dùng tên `python` và báo không tìm thấy.

**Đáp án:** Cron không tự bảo đảm đọc interactive Bash startup; alias có thể không tồn tại. Chọn interpreter path tường minh và kiểm tra trong job.

### Bài B — PATH khác nhau giữa terminal và cron

```text
Terminal: /home/demo/.local/bin:/usr/local/bin:/usr/bin
Cron:     /usr/bin:/bin
```

**Đáp án:** Bình thường. Cron có environment tối giản; khai báo đường dẫn cần thiết cho job thay vì copy bừa PATH cá nhân.

### Bài C — Script Bash nhưng chạy bằng `sh`

```cron
# Minh họa chưa kích hoạt:
# 0 1 * * * /bin/sh /opt/app/report.sh
```

Script có `#!/usr/bin/env bash` và `set -o pipefail`.

**Đáp án:** `/bin/sh` được chỉ định trực tiếp có thể bỏ qua shebang Bash. Dùng đúng interpreter Bash tồn tại trên host hoặc viết script POSIX sh.

### Bài D — Copy dòng system crontab sang user crontab

Dòng chứa năm trường thời gian, tên account và command.

**Đáp án:** Nhiều system crontab có thêm trường username, user crontab thường không. Copy nguyên dòng làm command bị parse sai.

### Bài E — Dấu `%` trong crontab

```cron
# Dòng minh họa dễ lỗi nếu bỏ comment:
# 0 2 * * * /bin/date +%Y-%m-%d
```

**Đáp án:** Cron kiểu Vixie/Cronie xử lý `%` không escape trong command field đặc biệt. Đưa lệnh `date` vào script hoặc escape đúng cú pháp implementation.

### Bài F — `PATH=$HOME/bin:$PATH` trong crontab có mở rộng không?

**Đáp án:** Không nên giả định như Bash. Cron environment assignments có parser riêng; ưu tiên đường dẫn tuyệt đối.

### Bài G — Script nằm ở `/opt/app/jobs` nhưng đọc `./config.json`

**Đáp án:** CWD của job không tự là thư mục script. Dùng `WorkingDirectory`/Start in hoặc đường dẫn config được resolve rõ.

### Bài H — Job không thấy cấu hình `~/.config` dù cùng máy

**Đáp án:** Account/`HOME`/profile của process có thể khác. Đo identity và config path của chính job, không chỉ trên desktop.

### Bài I — Cron tạo file với quyền khác terminal

**Đáp án:** Umask, ACL, default ACL, group và filesystem policy có thể khác. Kiểm tra quyền file tại thời điểm tạo bởi job.

### Bài J — Cron thất bại có tự gửi email không?

**Đáp án:** Một số implementation gửi output khi có mail transport/MAILTO; không bảo đảm nonzero exit luôn sinh alert. Thiết kế monitoring riêng.

### Bài K — Job có lịch 5 phút nhưng chạy 8 phút

**Đáp án:** Các instance có thể overlap tùy manager. Dùng concurrency/locking đúng phạm vi, timeout và idempotency ở ứng dụng.

### Bài L — Lock bằng `touch /tmp/job.lock` có an toàn?

**Đáp án:** Không đủ vì race, stale file và path hijacking. Dùng locking primitive được hỗ trợ và trust boundary rõ.

### Bài M — Cron bỏ qua lần chạy khi host tắt

**Đáp án:** Cron truyền thống không phải hàng đợi persistent; dùng reconciliation/catch-up hoặc scheduler có missed-run semantics phù hợp.

### Bài N — `LC_TIME` đổi nhưng giờ trigger không đổi

**Đáp án:** `LC_TIME` chủ yếu định dạng ngày/giờ ứng dụng, không đổi schedule timezone. Xem timezone daemon, `CRON_TZ` nếu hỗ trợ, và app `TZ` riêng.

### Bài O — DST khiến một mốc bị lặp

**Đáp án:** Đây là clock/calendar semantics. Sử dụng business-date idempotency key và kiểm tra chính sách missed/duplicate scheduling.

### Bài P — `ExecStart` chứa `>` nhưng không ghi file

```ini
# Minh họa không có shell redirection:
# ExecStart=/usr/bin/printf hello > /tmp/out.txt
```

**Đáp án:** Systemd không tự parse `>` như Bash. Dùng `StandardOutput` hoặc wrapper script nếu cần shell grammar.

### Bài Q — systemd `WorkingDirectory` không tồn tại

**Đáp án:** Service có thể không launch được. Directory phải tồn tại/accessible dưới service policy; không phải việc activation Python giải quyết.

### Bài R — systemd `EnvironmentFile` có dùng `source` không?

**Đáp án:** Không. Đây là format do systemd parse theo rules riêng, không chạy shell script như Bash.

### Bài S — Oneshot service có `RemainAfterExit=yes`

Một timer được kỳ vọng chạy lặp nhưng oneshot unit vẫn active.

**Đáp án:** Unit active state có thể ngăn repeated timer starts; xem `RemainAfterExit` và service lifecycle. Không dùng template copied mà không kiểm tra.

### Bài T — systemd `Persistent=true` có replay toàn bộ missed runs không?

**Đáp án:** Không bảo đảm. Nó có thể catch-up các calendar events bị lỡ theo logic systemd, không thay queue nghiệp vụ hoặc exactly-once processing.

### Bài U — `AccuracySec` là thời điểm chạy chính xác tuyệt đối?

**Đáp án:** Không. Systemd có cơ chế coalescing/delay theo cấu hình; còn phụ thuộc load và trạng thái hệ thống. Job cần hạn chót phải có kiểm chứng trễ.

### Bài V — systemd service không thấy `/tmp/report.dat` của host

**Đáp án:** `PrivateTmp` hoặc mount namespace có thể khiến service nhìn thấy một phạm vi `/tmp` khác. Kiểm tra sandbox settings trước khi sửa chmod.

### Bài W — User service không nhận PATH mới từ terminal

**Đáp án:** User manager có environment riêng và có thể tồn tại từ trước. Đo effective environment trong service, không suy từ shell hiện tại.

### Bài X — Task Scheduler dùng PowerShell nào?

Action có executable `powershell.exe`, user kỳ vọng PowerShell 7.

**Đáp án:** `powershell.exe` thường là Windows PowerShell, không phải `pwsh.exe`. Modules, argument handling và encoding có thể khác; chọn đúng executable.

### Bài Y — Task không tìm thấy `config.json`

Action dùng `-File "C:\Ops\Jobs\report.ps1"`, script đọc `.\config.json`.

**Đáp án:** Working directory của task có thể không là folder script. Khai báo Start in hoặc dùng `$PSScriptRoot` theo script context.

### Bài Z — Task Scheduler không thấy ổ `Z:`

**Đáp án:** Mapped drive có thể chỉ tồn tại trong một logon session. Dùng UNC khi phù hợp và xác minh network permissions/credential của task account.

### Bài AA — Vì sao task chạy khi bấm Run nhưng không chạy theo lịch?

**Đáp án:** Triggers/conditions, máy sleep, battery/network policy, account permissions hoặc missed-run settings khác manual Run. Đọc Task History và điều kiện thực.

### Bài AB — `Run with highest privileges` có nên bật luôn?

**Đáp án:** Không. Nó tăng privilege/token khi được phép, không sửa dependency/path và tăng hậu quả nếu script sai hoặc bị thay thế.

### Bài AC — `cmd /K` phù hợp scheduled one-shot?

**Đáp án:** Không thường phù hợp; nó giữ CMD con sống. Dùng `/C` hoặc gọi executable trực tiếp và truyền exit code.

### Bài AD — `$LASTEXITCODE` đọc lúc nào?

**Đáp án:** Ngay sau native executable cần kiểm tra. Các lệnh tiếp theo có thể làm kết quả điều tra thay đổi; `$?` có semantics Boolean khác.

### Bài AE — Task Last Run Result bằng `0x0` nhưng không có output

**Đáp án:** Action có thể đã trả 0 nhưng logic nghiệp vụ bỏ qua lỗi hoặc ghi sang path khác. Kiểm tra app log, output paths và hậu điều kiện.

### Bài AF — Windows Service có phải là Task Scheduler?

**Đáp án:** Không. SCM quản lý service process và recovery, còn Task Scheduler dùng trigger/action/settings. Cả hai có account/environment riêng.

### Bài AG — Chỉ đăng ký `powershell.exe -File script.ps1` thành service có đủ?

**Đáp án:** Không bảo đảm tương thích Service Control Manager protocol. Cần service host/wrapper hợp lệ hoặc dùng Task Scheduler cho job định kỳ.

### Bài AH — `launchd ProgramArguments` có tự hiểu pipe?

**Đáp án:** Không. Nó truyền executable cùng argv theo cơ chế launchd; chỉ có pipe khi bạn cố ý gọi shell phù hợp hoặc ứng dụng tự xử lý luồng.

### Bài AI — LaunchAgent có nhận `~/.zshrc` không?

**Đáp án:** Không được giả định. Launchd agent không phải terminal interactive shell; phải khai báo environment/paths phù hợp với bootstrap domain.

### Bài AJ — Vì sao job trả exit 0 vẫn cần giám sát nghiệp vụ?

**Đáp án:** Exit 0 chỉ phản ánh hợp đồng process, không chứng minh file hợp lệ, transaction đã commit hoặc dữ liệu đúng kỳ. Cần đo kết quả thực và có reconciliation.

## 33. Câu hỏi tự kiểm tra

1. **Scheduler khác shell ở đâu?** Scheduler quyết định trigger và process context; shell phân tích cú pháp command khi được dùng.
2. **Process non-interactive có luôn có TTY không?** Không.
3. **Cron có tự đọc `~/.bashrc` không?** Không được giả định.
4. **Đổi User PATH trong terminal có sửa service đang chạy không?** Không tự động.
5. **Môi trường job cần được xác minh ở đâu?** Trong process thực thi của job.
6. **User crontab thường có mấy trường thời gian?** Năm trước command.
7. **System crontab có thể có trường nào thêm?** Username.
8. **`SHELL` trong cron dùng làm gì?** Chọn shell xử lý command theo implementation.
9. **`PATH` trong cron có thể khác terminal không?** Có.
10. **Dòng `PATH=$HOME/bin:$PATH` trong crontab có luôn expand như Bash không?** Không.
11. **Dấu `%` trong một số crontab đặc biệt ra sao?** Có thể chuyển thành newline và ảnh hưởng stdin.
12. **Vì sao đặt logic phức tạp vào script?** Giảm parser layers, dễ test và kiểm soát status.
13. **`/bin/sh script.sh` có chắc tuân shebang Bash của file không?** Không.
14. **Script path có tự là current working directory không?** Không.
15. **Tệp có `r` nhưng job không mở được vì sao?** Thiếu quyền traverse/ACL/mount/policy hoặc path sai.
16. **Umask có ảnh hưởng file job tạo không?** Có.
17. **Stdout/stderr cron có chắc xuất hiện trong terminal user không?** Không.
18. **Cron có tự báo động khi process exit nonzero không?** Không bảo đảm.
19. **Mã thoát 0 có chứng minh nghiệp vụ đúng không?** Không.
20. **Cron có tự backfill mọi schedule đã bỏ lỡ không?** Không nên giả định.
21. **DST có thể làm lịch hằng ngày bị thiếu/trùng không?** Có, tùy timezone/implementation.
22. **`TZ` application và timezone scheduler có cùng trách nhiệm không?** Không.
23. **Lock có giải quyết idempotency hoàn toàn không?** Không.
24. **`ExecStart` của systemd có tự chạy dưới Bash không?** Không.
25. **`Type=oneshot` phù hợp loại job nào?** Job chạy rồi thoát.
26. **`RemainAfterExit=yes` có thể ảnh hưởng timer lặp không?** Có; service vẫn active.
27. **Systemd timer kích hoạt process trực tiếp hay qua service unit?** Thông thường kích hoạt unit/service được định nghĩa.
28. **`OnCalendar` khác `OnBootSec` thế nào?** Calendar wall-clock vs mốc tương đối boot.
29. **`Persistent=true` có bảo đảm exactly-once không?** Không.
30. **`AccuracySec` ảnh hưởng gì?** Scheduling coalescing/độ chính xác theo systemd.
31. **`EnvironmentFile` có phải source Bash script không?** Không.
32. **`PrivateTmp` có thể làm service thấy `/tmp` khác host không?** Có.
33. **`User=` có tự cấp quyền đọc mọi file không?** Không.
34. **systemd user manager có tự nhận PATH mới từ terminal không?** Không tự động.
35. **Task Scheduler field Start in dùng cho gì?** Working directory.
36. **`powershell.exe` và `pwsh.exe` có đồng nhất không?** Không.
37. **Task không có desktop có nên dùng `Read-Host` không?** Không.
38. **Mapped drive `Z:` có chắc tồn tại trong task không?** Không.
39. **`cmd /C` khác `cmd /K` thế nào?** `/C` thoát, `/K` giữ process CMD.
40. **`$LASTEXITCODE` PowerShell dùng cho gì?** Exit status native executable.
41. **Windows Service và Scheduled Task có giống lifecycle không?** Không.
42. **launchd có chạy ProgramArguments qua shell mặc định không?** Không.
43. **Auto restart/retry có bảo đảm không xử lý trùng không?** Không.
44. **In `env` toàn bộ khi debug có rủi ro gì?** Có thể lộ secret.
45. **Khi nào coi job được xác minh?** Khi trigger, process, environment, exit, logging và hậu điều kiện đều đúng ở runtime thật.

## 34. Checklist triển khai một tác vụ tự động hóa có thể kiểm tra

### 34.1. Chọn đúng scheduler và trigger

- [ ] Đã xác định dùng cron, systemd timer, Task Scheduler, launchd hay scheduler ứng dụng?
- [ ] Đã kiểm tra syntax của **đúng implementation/version** thay vì dùng biểu thức từ hệ khác?
- [ ] Đã phân biệt user crontab với system crontab có username?
- [ ] Đã kiểm tra quy tắc `%` trong cron command, nếu implementation sử dụng?
- [ ] Đã biết trigger theo wall-clock hay khoảng thời gian monotonic?
- [ ] Đã xác định timezone của scheduler và timezone của dữ liệu nghiệp vụ?
- [ ] Đã kiểm tra DST khi nơi vận hành có thay đổi giờ theo mùa?
- [ ] Đã xác định điều gì xảy ra khi host tắt, ngủ hoặc bỏ lỡ lần chạy?
- [ ] Đã xác định scheduler sẽ làm gì nếu lần chạy trước chưa hoàn thành?
- [ ] Đã biết job có cần catch-up/reconciliation khi missed-run?

### 34.2. Xác định executable và shell

- [ ] Đã dùng executable/interpreter đúng version và path?
- [ ] Đã phân biệt launcher với shell thực sự xử lý command?
- [ ] Đã kiểm tra Bash vs `/bin/sh`, PowerShell vs CMD?
- [ ] Đã hiểu systemd `ExecStart`/launchd `ProgramArguments` không tự chạy qua shell?
- [ ] Đã giảm nested quoting và lệnh `sh -c`/`cmd /C` khi không thật sự cần?
- [ ] Đã tránh aliases/functions/profile cá nhân làm dependency ngầm?
- [ ] Đã kiểm tra PATH và command lookup **trong job process**?
- [ ] Đã đặt đúng cwd qua WorkingDirectory/Start in hoặc path tuyệt đối?
- [ ] Đã xác minh script file, interpreter, modules và toolchain đều tồn tại?
- [ ] Không đưa đường dẫn writable bởi user chưa tin cậy lên đầu PATH?

### 34.3. Process environment, identity và permissions

- [ ] Đã xác định UID/GID/group hoặc Windows account/access token của job?
- [ ] Đã kiểm tra `HOME`, `TMPDIR`/`TEMP`/`TMP`, locale và timezone khi liên quan?
- [ ] Đã biết các biến phải được cấp cho **process của job**, không phải terminal khác?
- [ ] Đã tách file `.env` của ứng dụng khỏi environment settings của scheduler?
- [ ] Đã không source config chưa tin cậy chỉ để load environment?
- [ ] Đã xác minh service account đọc được config và secret bằng policy được duyệt?
- [ ] Đã xác minh output/temp/cache directories writable đúng phạm vi?
- [ ] Đã kiểm tra mọi ancestor directory, ACL, mount, container UID/GID mapping?
- [ ] Đã kiểm tra service sandbox settings như PrivateTmp/ProtectSystem nếu dùng?
- [ ] Đã tránh chạy root/Administrator hoặc cấp Everyone Full Control theo phản xạ?
- [ ] Đã kiểm tra network/share credentials dưới identity của job?
- [ ] Đã tránh giả định mapped network drives của desktop tồn tại trong task?

### 34.4. Luồng I/O và hợp đồng kết thúc

- [ ] Job không cần prompt tương tác, GUI hoặc user nhập password?
- [ ] Đã xác định stdin behavior nếu chương trình có thể đọc từ stdin?
- [ ] Đã định tuyến stdout/stderr đến kênh log được phép với retention phù hợp?
- [ ] Đã kiểm tra thứ tự redirect và không giấu lỗi bằng `2>&1 >/dev/null` nhầm?
- [ ] Đã tránh dump environment/credential vào log chẩn đoán?
- [ ] Đã xử lý exit status của native executables và pipeline chính xác?
- [ ] Đã tránh `exit 0` vô điều kiện khi bước nghiệp vụ thất bại?
- [ ] Đã có timeout/retry/backoff có giới hạn cho network và process treo?
- [ ] Đã xác định cleanup có thể không chạy nếu process bị kill/crash?
- [ ] Đã xác định một hậu điều kiện nghiệp vụ có thể kiểm tra được?
- [ ] Đã có alert khi job không được trigger, khi launch failure và khi job trả lỗi?

### 34.5. Concurrency, độ tin cậy và an toàn

- [ ] Đã xác định job có được chạy song song không?
- [ ] Nếu cần lock, đã chọn primitive nguyên tử và path/permission thích hợp?
- [ ] Đã xem phạm vi lock gồm một host hay nhiều host?
- [ ] Đã có idempotency/deduplication khi scheduler retry hoặc trigger trùng?
- [ ] Đã định nghĩa chính sách khi missed-run, partial completion và stale files?
- [ ] Đã dùng secret manager/credential delivery thay vì password trong command line?
- [ ] Đã xem xét script/dependency là code có thể thực thi với quyền job?
- [ ] Không tự source/eval code từ repository chưa review với credential production?
- [ ] Đã kiểm tra backup/rollback khi job ghi đè dữ liệu quan trọng?
- [ ] Đã xác định dữ liệu test riêng và không ghi vào production trong lượt thử?

### 34.6. Kiểm chứng sau triển khai

- [ ] Scheduler báo trigger đúng thời điểm/điều kiện?
- [ ] Process thực sự được tạo dưới account và cwd dự kiến?
- [ ] Executable path/version được xác minh từ runtime thật?
- [ ] App đọc đúng config và trả status hữu ích?
- [ ] Output được tạo đúng nơi, đúng schema/encoding và đúng thời điểm?
- [ ] Không có secret leak trong stdout/stderr/log/task metadata?
- [ ] Log retention và alert hoạt động trong tình huống thất bại thử nghiệm?
- [ ] Đã thử tình huống job chạy lâu, timeout, overlap hoặc missed-run nếu phù hợp?
- [ ] Đã xác minh restart/retry không xử lý trùng nghiệp vụ?
- [ ] Đã ghi tài liệu cách quan sát, dừng, sửa và khôi phục job theo quyền được cấp?

**Ghi nhớ:** Cron, systemd timer, Windows Task Scheduler và launchd khác nhau về **cách kích hoạt**, nhưng cùng nguyên tắc nền tảng: process phải nhận **đúng identity, environment, executable, arguments, working directory, I/O và chính sách vòng đời**. Không lấy phiên terminal tương tác làm bằng chứng cho automation. Hãy giữ lịch mỏng, script có hợp đồng rõ, đường dẫn/biến cấu hình tường minh, xử lý lỗi và timeout, kiểm soát overlap bằng lock/idempotency và xác minh hậu điều kiện nghiệp vụ. Một job tự động hóa chỉ đáng tin khi **đã được quan sát và kiểm tra trong đúng môi trường thực thi của nó**, không chỉ khi lệnh chạy thành công bằng tay.
