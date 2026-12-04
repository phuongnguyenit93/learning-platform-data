# Phiên đăng nhập và phiên không đăng nhập

Khi mở một cửa sổ terminal, chạy `bash -c '...'`, kết nối vào máy chủ qua SSH hoặc thực thi script trong CI, bạn có thể đang dùng **cùng chương trình Bash** nhưng nhận được các giá trị `PATH`, alias, biến môi trường và thông báo khởi động khác nhau. Một nguyên nhân thường gặp là **shell đăng nhập (login shell)** và **shell không đăng nhập (non-login shell)** đọc các tệp cấu hình khác nhau.

Đây là kiến thức nền tảng của phần **Phiên làm việc** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nó giúp bạn thiết lập môi trường dòng lệnh, giải thích những lỗi “chạy trong terminal được nhưng chạy qua script/CI lại lỗi”, kiểm soát cách shell khởi động, và viết chương trình tự động hóa có kết quả nhất quán.

> **Phạm vi:** Các quy tắc về tệp khởi động trong bài được mô tả cụ thể cho **Bash**. Zsh, POSIX `sh`, PowerShell và các shell khác có cơ chế riêng; không nên áp dụng nguyên bảng cấu hình Bash cho mọi shell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **login shell** và **non-login shell**, đồng thời phân biệt với **interactive** và **non-interactive**.
- Nhận biết cách Bash chọn các tệp `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc` và biến `BASH_ENV`.
- Xác định loại shell đang sử dụng bằng `$-` và `shopt -q login_shell`.
- Giải thích vì sao môi trường của lệnh chạy từ terminal, SSH, cron, CI hoặc dịch vụ có thể khác nhau.
- Đặt cấu hình `PATH`, alias và các tác vụ thiết lập phiên vào vị trí phù hợp; viết script không phụ thuộc mù quáng vào dotfile của người dùng.
- Phân biệt cơ chế login shell của Bash với **profile** và `-NoProfile` trong PowerShell.

## 2. Login shell là gì?

**Login shell** là một phiên shell được khởi chạy ở **chế độ đăng nhập**. Trong chế độ này, Bash thực hiện quá trình khởi tạo đặc thù cho login shell, trong đó có việc đọc các tệp profile tương ứng (trừ khi được cấu hình bỏ qua).

Ví dụ thường gặp:

- Một lần đăng nhập vào máy Unix/Linux qua màn hình dòng lệnh có thể khởi chạy login shell của người dùng.
- Lệnh `ssh user@server`, khi mở phiên tương tác bình thường, thường đưa người dùng vào login shell của tài khoản ở máy chủ; kết quả thực tế phụ thuộc cấu hình SSH và shell.
- Lệnh `bash --login` hoặc `bash -l` **yêu cầu** Bash khởi chạy theo chế độ login.
- Lệnh `su - user` hoặc `sudo -i` thông thường tạo môi trường đăng nhập và khởi chạy shell theo cơ chế của công cụ tương ứng.

**Non-login shell** là shell khởi chạy **không ở chế độ login**. Nó không đọc bộ tệp profile dành riêng cho login shell theo quy tắc mặc định của Bash.

Ví dụ:

- Gọi `bash` trong một Bash khác, khi không thêm `-l` hoặc `--login`, thường tạo **non-login shell**.
- Gọi `bash -c 'printf "hello\n"'` tạo một Bash **non-login, non-interactive** trong trường hợp thông thường.
- Chạy `bash task.sh` hoặc script có shebang `#!/usr/bin/env bash` thường tạo một Bash **non-login, non-interactive**.
- Nhiều terminal emulator khởi chạy Bash dưới dạng interactive non-login shell, nhưng có thể cấu hình để khởi chạy login shell. Không suy loại shell chỉ dựa vào việc đã mở cửa sổ terminal.

### “Login” ở đây không phải “đã xác thực người dùng”

Một shell có thể được tạo bằng `bash -l` **bên trong phiên terminal đã đăng nhập sẵn**: không có bước nhập lại mật khẩu nhưng Bash vẫn ở chế độ login. Ngược lại, một lệnh được thực thi sau khi người dùng xác thực SSH có thể chạy trong **non-login shell**.

Hãy phân biệt:

| Khái niệm | Đề cập đến | Minh họa |
| --- | --- | --- |
| **Xác thực / phiên đăng nhập hệ điều hành** | Người dùng đã được hệ thống chấp nhận truy cập hay chưa | Đăng nhập SSH bằng khóa/mật khẩu |
| **Login shell** | Chế độ khởi động của tiến trình shell và quy tắc đọc profile | `bash --login` |
| **Non-login shell** | Shell không được yêu cầu khởi động ở chế độ login | `bash -c 'echo ok'` |

Không dùng “đang kết nối SSH”, “có terminal” hoặc “đang là người dùng đã đăng nhập” làm tiêu chí duy nhất để nhận biết một Bash login shell.

## 3. Hai trục độc lập: login và interactive

Ngoài login/non-login, shell còn có thuộc tính **interactive (tương tác)** hoặc **non-interactive (không tương tác)**.

- **Interactive shell** được thiết kế để người dùng nhập từng lệnh, xem prompt, sử dụng lịch sử lệnh và những tính năng tương tác thích hợp. Bash thường tự xác định trạng thái interactive khi chạy từ terminal, hoặc nhận cờ `-i`.
- **Non-interactive shell** thường chạy script hoặc chuỗi lệnh đã truyền sẵn, chẳng hạn `bash script.sh` hay `bash -c '...'`.

Hai thuộc tính này **độc lập**:

| | Interactive | Non-interactive |
| --- | --- | --- |
| **Login** | Ví dụ: `bash -l` từ terminal | Ví dụ: `bash -lc 'echo hi'` |
| **Non-login** | Ví dụ: `bash -i` từ terminal | Ví dụ: `bash -c 'echo hi'`; `bash script.sh` |

Vì vậy:

- “**Login**” không có nghĩa “**interactive**”.
- “**Non-login**” không đồng nghĩa “**non-interactive**”.
- “**Đang ở terminal**” không tự động có nghĩa là login shell.

Một lỗi cấu hình phổ biến là chỉ nghĩ đến hai trường hợp “terminal = login” và “script = non-login”, rồi đặt alias, lệnh in thông báo hoặc thay đổi `PATH` sai chỗ.

## 4. Bash thực sự đọc những tệp cấu hình nào?

Để hiểu sự khác biệt, hãy bắt đầu với quy tắc mặc định khi Bash chạy dưới tên `bash`, không bị yêu cầu tắt đọc tệp khởi động.

| Kiểu Bash | Tệp khởi động chính | Ghi chú |
| --- | --- | --- |
| **Interactive login** | `/etc/profile`, rồi **tệp đầu tiên tồn tại và đọc được** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` | `~/.bashrc` chỉ được đọc nếu một tệp profile chủ động nạp nó hoặc có cơ chế khác tác động |
| **Interactive non-login** | `~/.bashrc` | Một số bản phân phối còn có cấu hình Bash chung; đường dẫn và cơ chế tùy hệ thống |
| **Non-interactive non-login** | Thông thường không tự đọc profile hoặc `~/.bashrc`; có thể đọc tệp mà `BASH_ENV` chỉ định | Bash có một số ngoại lệ khi được khởi động bởi dịch vụ shell từ xa, xem phần SSH |
| **Non-interactive login** | `/etc/profile`, rồi tệp profile người dùng đầu tiên hợp lệ | Có thể tạo bằng `bash -lc 'command'`; không mặc nhiên đọc `~/.bashrc` |

**Thứ tự lựa chọn profile người dùng của login Bash** là:

1. `~/.bash_profile`.
2. Nếu không có tệp thứ nhất đọc được, thử `~/.bash_login`.
3. Nếu hai tệp trước không đọc được, thử `~/.profile`.

Bash đọc **tệp đầu tiên** phù hợp, không nối cả ba tệp theo mặc định. Ví dụ, nếu `~/.bash_profile` tồn tại và đọc được, Bash sẽ **không tự động** đọc thêm `~/.profile`. Nếu bạn muốn nội dung `~/.profile` được áp dụng, có thể cho `~/.bash_profile` gọi nó một cách có chủ đích.

`/etc/profile` thường quản lý thiết lập chung cho các login shell của hệ thống. Trên một số bản phân phối, `/etc/profile` nạp thêm các script trong `/etc/profile.d/`. Đây là quy ước của hệ thống, không phải một đường dẫn bổ sung bắt buộc trong mọi cài đặt Bash.

Với interactive non-login Bash, `~/.bashrc` thường là nơi khai báo alias, hàm hỗ trợ thao tác, prompt và tùy chỉnh trải nghiệm tương tác.

### Sơ đồ chọn tệp cấu hình của Bash

~~~mermaid
flowchart TD
    A["Khởi chạy Bash"] --> B{"Có chế độ login?"}
    B -->|Có| C["Đọc /etc/profile và profile người dùng đầu tiên phù hợp"]
    B -->|Không| D{"Có interactive?"}
    D -->|Có| E["Đọc ~/.bashrc"]
    D -->|Không| F{"BASH_ENV được đặt?"}
    F -->|Có| G["Mở và đọc tệp mà BASH_ENV chỉ định"]
    F -->|Không| H["Thông thường không đọc tệp khởi động"]
    C --> I["Thực thi lệnh hoặc nhận lệnh tương tác"]
    E --> I
    G --> I
    H --> I
~~~

Sơ đồ tập trung vào đường đi phổ biến. Nó chưa thể hiện mọi trường hợp đặc biệt như Bash chạy dưới tên `sh`, chế độ POSIX, các tùy chọn vô hiệu hóa tệp cấu hình hay hành vi nhận diện phiên shell từ xa.

### `BASH_ENV` là gì?

Khi Bash chạy **không tương tác**, Bash có thể kiểm tra biến môi trường `BASH_ENV`, mở và thực thi nội dung tệp mà giá trị biến chỉ định. Cơ chế này khác với việc tự động đọc `~/.bashrc`.

Ví dụ mang tính minh họa:

~~~bash
BASH_ENV="/path/to/bash-env.sh" bash -c 'echo "hello"'
~~~

Trong ngữ cảnh thông thường, nếu `BASH_ENV` đã được đặt thì Bash non-interactive có thể đọc `/path/to/bash-env.sh` trước khi chạy `echo`. Tệp này cần thực sự tồn tại nếu bạn muốn nội dung của nó có hiệu lực; Bash không tự tạo tệp. Khi tìm tệp được chỉ định qua `BASH_ENV`, Bash không tra `PATH` như cách tìm chương trình thực thi.

**Lưu ý:** `BASH_ENV` là thiết lập có tác động lớn lên script tự động. Nếu nó trỏ đến mã cấu hình không được kiểm soát, script có thể mang theo hành vi không mong muốn. Với CI và production, ưu tiên khai báo môi trường và phụ thuộc rõ ràng.

## 5. Xác định phiên Bash bạn đang chạy

Không cần đoán dựa vào tên terminal hay loại máy. Trong **chính phiên Bash muốn khảo sát**, chạy:

~~~bash
# Kiểm tra shell có interactive hay không.
printf 'Bash flags: %s\n' "$-"
case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

# Kiểm tra Bash có ở chế độ login hay không.
if shopt -q login_shell; then
  printf 'login=yes\n'
else
  printf 'login=no\n'
fi
~~~

Giải thích:

- `$-` là tập các cờ hiện hành của Bash; nếu có chữ `i` thì đây là **interactive shell**.
- `shopt -q login_shell` trả về thành công nếu Bash hiện tại là **login shell**. Dùng trong `if` để diễn giải mã trạng thái.
- `$0` đôi khi bắt đầu bằng dấu `-` trong login shell, nhưng cách biểu diễn tên tiến trình không phải phép kiểm tra chắc chắn bằng `shopt -q login_shell`.
- `tty` hay `test -t 0` chỉ giúp kiểm tra luồng có nối với terminal hay không; chúng không trực tiếp cho biết Bash là login shell.
- Biến `SSH_CONNECTION`, nếu có, cho biết ngữ cảnh kết nối SSH, **không** thay thế phép kiểm tra chế độ login.

### Chủ động tạo các trường hợp để so sánh

Thử từ một terminal có Bash:

~~~bash
# Bash non-login, non-interactive:
bash -c 'printf "flags=%s\n" "$-"; shopt -q login_shell && echo login || echo non-login'

# Bash login, non-interactive:
bash -lc 'printf "flags=%s\n" "$-"; shopt -q login_shell && echo login || echo non-login'

# Mở Bash tương tác non-login từ terminal:
bash -i

# Mở Bash tương tác login từ terminal:
bash -l
~~~

Hai lệnh đầu thường in trạng thái **non-interactive** (không có `i` trong `$-`). Lệnh `bash -lc` in `login`; lệnh `bash -c` in `non-login`. Với hai lệnh cuối, kiểm tra `$-` và `shopt -q login_shell` **bên trong shell mới**, rồi dùng `exit` để trở về shell cha.

Khi mở chế độ interactive bằng `-i` trong môi trường không có TTY phù hợp, Bash có thể cảnh báo về job control. Đây là vấn đề của môi trường tương tác, không phải bằng chứng Bash không hỗ trợ chế độ interactive.

Để quan sát **tệp cấu hình thực tế có in thông báo hay không**, đừng tự động thêm lệnh `echo` vào mọi dotfile của máy hoặc máy chủ dùng chung. Hãy thực hiện kiểm tra trong môi trường thử nghiệm được phép quản lý, bởi các lệnh in ra stdout trong tệp khởi động có thể làm hỏng những công cụ dựa vào giao thức dữ liệu chuẩn.

## 6. Đặt cấu hình đúng chỗ

Vị trí cấu hình tùy mục tiêu: áp dụng cho **mỗi phiên đăng nhập**, chỉ cho **shell tương tác**, hay cho **mọi công việc tự động**.

| Cấu hình | Vị trí thường phù hợp | Lý do |
| --- | --- | --- |
| Biến môi trường xuất ra cho các tiến trình con khi đăng nhập Bash | `~/.bash_profile` hoặc profile được login shell đọc | Thiết lập môi trường của phiên login |
| Thư mục `PATH` bổ sung cho phiên login | Một profile đăng nhập thích hợp | Các tiến trình con kế thừa PATH đã export |
| Alias, prompt, lịch sử lệnh, tùy chỉnh hoàn thành lệnh | `~/.bashrc` | Chủ yếu phục vụ interactive shell |
| Dữ liệu bắt buộc cho script CI/cron | Cấu hình job, biến môi trường của runner/dịch vụ hoặc khởi tạo rõ trong script | Không phụ thuộc dotfile của tài khoản tương tác |
| Giá trị dùng cho một lần chạy CLI | Cấp trực tiếp cho lệnh hoặc môi trường được quản lý | Dễ kiểm soát phạm vi và tái lập |

### Ví dụ `~/.bash_profile`

Dưới đây là **đoạn cấu hình mẫu**, chỉ đưa vào tệp thật nếu phù hợp hệ thống của bạn:

~~~bash
# ~/.bash_profile — được login Bash đọc.
# Thêm thư mục chương trình vào PATH nếu chưa có.
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) PATH="$HOME/.local/bin:$PATH" ;;
esac
export PATH

# Nạp cấu hình tương tác chỉ khi đây là interactive login shell.
case $- in
  *i*)
    if [[ -r "$HOME/.bashrc" ]]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
~~~

Mẫu `case ":$PATH:"` giúp kiểm tra một **mục PATH hoàn chỉnh** có tồn tại hay chưa, tránh thêm trùng mỗi lần mở shell mới. Đây là ví dụ cho Bash; cấu hình thực tế có thể đã đặt PATH trong `~/.profile` hoặc nơi khác. Không sao chép thêm lần nữa nếu profile hiện tại đã xử lý.

Nếu muốn dùng chung nội dung `~/.profile`, cần **chủ động** nạp nó trong `~/.bash_profile` và kiểm tra xem `~/.profile` đã nạp `~/.bashrc` hay chưa để tránh chạy cấu hình hai lần.

### Ví dụ `~/.bashrc`

~~~bash
# ~/.bashrc — dành cho cấu hình tương tác.
case $- in
  *i*) ;;
  *) return ;;
esac

alias ll='ls -lah'
export HISTSIZE=3000

# Chỉ đặt prompt khi có shell tương tác.
PS1='\u@\h:\w\$ '
~~~

Lệnh `return` chỉ phù hợp khi đoạn này được **source** từ tệp cấu hình (như `~/.bashrc`); không sao chép nguyên vào chương trình chạy trực tiếp nếu chưa xét ngữ cảnh. Khi Bash không tương tác vô tình đọc `~/.bashrc` qua một cơ chế đặc biệt, guard theo `$-` giúp bỏ qua alias, prompt và thao tác tương tác.

Điểm cần nhớ: **các biến đã `export` thường được tiến trình con kế thừa**. Nếu một login shell thiết lập `PATH` rồi gọi `bash -c '...'`, Bash con có thể nhận `PATH` đó dù nó là non-login. Việc Bash con không đọc `~/.bash_profile` **không có nghĩa** biến PATH của nó bị xóa. Ngược lại, một job CI chạy từ môi trường cha khác có thể bắt đầu với một PATH khác hoàn toàn.

### Cẩn thận với các lệnh có tác dụng phụ

Không nên đặt các thao tác sau vào dotfile chung một cách tùy tiện:

- `cd` đổi thư mục đang làm việc, khiến chương trình gọi shell bị lệch đường dẫn tương đối.
- `echo`, `printf` hay lệnh in banner không kiểm soát, gây nhiễu stdout của công cụ chạy từ xa.
- Lệnh yêu cầu nhập mật khẩu, `read`, hoặc lệnh mở UI khi phiên không có terminal.
- Lệnh tải gói, cài phần mềm hay khởi chạy công việc nền mỗi lần mở shell.
- Ghi đè `PATH` thành giá trị cố định và làm mất những thư mục hệ thống cần thiết.

Các thao tác này có thể biến một lần mở shell bình thường thành hoạt động chậm, khó lặp lại hoặc khiến automation thất bại.

## 7. Tình huống thực tế: terminal chạy được nhưng cron/CI không chạy được

Giả sử sau khi cài một công cụ tên `mytool` vào `$HOME/.local/bin`, bạn chạy trong terminal:

~~~bash
mytool --version
~~~

và thấy kết quả thành công. Nhưng script chạy bằng CI hoặc cron báo:

~~~text
mytool: command not found
~~~

**Không nên kết luận vội rằng non-login shell không thể tìm chương trình.** Cần xem môi trường mà job kế thừa:

1. Terminal hiện tại có thể đã nạp một file profile hoặc `~/.bashrc`, thêm thư mục chứa `mytool` vào `PATH`.
2. Job cron/CI có thể được hệ thống khởi chạy với môi trường độc lập, người dùng khác hoặc `PATH` tối giản.
3. Script được khởi chạy bằng non-interactive shell thường không tự nạp các dotfile tương tác, nên không bổ sung PATH theo cách bạn chờ đợi.
4. `mytool` có thể tồn tại nhưng không có quyền thực thi, hoặc chạy trong thư mục khác với giả định.

### Cách kiểm tra

Trong **hai môi trường đang so sánh**, thu thập những thông tin tối thiểu:

~~~bash
printf 'user=%s\n' "$(id -un)"
printf 'HOME=%s\n' "$HOME"
printf 'PWD=%s\n' "$PWD"
printf 'PATH=%s\n' "$PATH"
command -v mytool || true
~~~

So sánh **người dùng**, `HOME`, `PATH`, thư mục làm việc và đường dẫn đến chương trình. Nếu script cần thư mục cài đặt cụ thể, thiết lập môi trường rõ ràng:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

if ! command -v mytool >/dev/null 2>&1; then
  printf 'Khong tim thay mytool trong PATH\n' >&2
  exit 127
fi

mytool --version
~~~

Ví dụ dùng `$HOME` với giả định công cụ thật sự được cài theo home của **tài khoản chạy job**. Nếu ứng dụng triển khai ở đường dẫn cố định, có thể gọi trực tiếp bằng đường dẫn tuyệt đối để tránh phụ thuộc PATH.

Cũng cần xem trình thông dịch: cron thường thực thi lệnh bằng shell được nó cấu hình, có thể là `/bin/sh` thay vì Bash. Cú pháp `[[ ... ]]`, `source` hay `set -o pipefail` không nhất thiết hoạt động trong `sh`. Nếu cần Bash, hãy chọn Bash một cách rõ ràng và kiểm tra đường dẫn trình thông dịch trên hệ thống triển khai.

## 8. Những điểm đặc biệt của SSH và tiến trình từ xa

SSH làm nhiều người nhầm lẫn bởi “đăng nhập SSH” và “Bash login shell” là hai lớp khái niệm khác nhau.

| Lệnh/tình huống | Hành vi thường gặp | Điều cần kiểm chứng |
| --- | --- | --- |
| `ssh user@host` | Mở phiên từ xa tương tác; thường khởi động login shell | Cấu hình sshd, shell mặc định của tài khoản, cách chương trình terminal khởi chạy |
| `ssh user@host 'command'` | Thực thi lệnh từ xa theo cách không tương tác; thường non-login | Shell nào xử lý chuỗi lệnh, các ngoại lệ đọc cấu hình |
| `ssh user@host 'bash -lc "command"'` | Chủ động khởi chạy Bash login non-interactive cho lệnh bên trong | Các profile có side effect không phù hợp automation |
| Tác vụ từ `scp`/`sftp` hoặc công cụ điều khiển từ xa | Có thể dùng phiên/kênh không tương tác | Đừng in dữ liệu ngoài dự kiến từ dotfile |

Bash có **hành vi đặc biệt** trong một số cách khởi chạy non-interactive bởi dịch vụ shell từ xa: nó có thể đọc `~/.bashrc` khi nhận diện kiểu kết nối này. Điều đó không biến mọi lệnh SSH thành interactive shell và cũng không đảm bảo mọi máy chủ, bản Bash hay cách chạy remote sẽ nạp `~/.bashrc` giống nhau.

Cần kiểm tra **chính tiến trình Bash** thay vì suy luận từ lệnh `ssh` ở máy khách. Nếu cần môi trường cố định để chạy remote command, hãy khai báo các phụ thuộc cụ thể hoặc dùng một script triển khai rõ ràng. `bash -lc` chỉ hữu ích khi thực sự muốn dùng login profile; nó không phải phương pháp xử lý mọi lỗi PATH một cách mặc định.

## 9. Phân biệt với PowerShell

PowerShell cũng có **hồ sơ cấu hình (profiles)**, nhưng **không dùng bộ quy tắc `~/.bash_profile` / `~/.bashrc` của Bash**.

Trong PowerShell:

~~~powershell
# Xem đường dẫn profile của người dùng đối với host hiện hành.
$PROFILE

# Xem profile áp dụng cho người dùng này trên mọi host.
$PROFILE.CurrentUserAllHosts

# Kiểm tra xem file profile hiện hành đã tồn tại hay chưa.
Test-Path -LiteralPath $PROFILE

# Xác định tiến trình đang chạy.
$PSVersionTable.PSVersion
~~~

Profile PowerShell có nhiều phạm vi theo **người dùng/mọi người dùng** và **host hiện hành/mọi host**. Phần nội dung trong profile có thể định nghĩa hàm, alias, prompt và thiết lập cá nhân. Đường dẫn cụ thể khác nhau theo hệ điều hành, phiên bản Windows PowerShell/PowerShell và host.

Khi muốn thực thi PowerShell bằng môi trường hạn chế tác động của profile, sử dụng:

~~~powershell
pwsh -NoProfile -Command 'Get-Date'
~~~

`-NoProfile` yêu cầu **không nạp profile PowerShell** khi khởi động tiến trình đó. Nó không có nghĩa “non-login Bash”, và cũng không tự xóa mọi biến môi trường tiến trình cha truyền xuống. Một tiến trình PowerShell non-interactive có thể vẫn kế thừa `PATH` và những biến môi trường khác như chương trình bình thường.

Trên các hệ điều hành Unix-like, PowerShell có thêm những tùy chọn khởi chạy riêng (chẳng hạn `-Login` ở những bản hỗ trợ). Tuy nhiên, cách PowerShell tổ chức profile vẫn không đồng nhất với ma trận dotfile của Bash. Khi làm việc xen kẽ Bash và PowerShell, cần kiểm tra chính shell đang chạy và hướng dẫn của phiên bản đó.

## 10. Chẩn đoán lỗi theo quy trình

Khi môi trường hoạt động khác nhau giữa terminal, script và job, hãy kiểm tra lần lượt:

1. **Xác định chương trình shell.** `bash`, `sh`, `zsh` hay `pwsh`? Nếu script có shebang, kiểm tra nó chỉ đến trình thông dịch nào.
2. **Xác định login hay non-login.** Với Bash, chạy `shopt -q login_shell` ngay trong tiến trình cần khảo sát.
3. **Xác định interactive hay non-interactive.** Kiểm tra ký tự `i` trong `$-`; không suy ra chỉ từ việc có TTY.
4. **Xác định tệp cấu hình có thể được đọc.** Dựa vào đúng ma trận khởi động, đồng thời kiểm tra profile có tự `source` các tệp khác không.
5. **So sánh môi trường của hai tiến trình.** Người dùng chạy, `HOME`, `PATH`, thư mục làm việc và những biến mà chương trình cần.
6. **Kiểm tra tệp thực thi và đối số.** `command -v` chỉ giải quyết việc tìm chương trình; lỗi quyền thực thi, quoting hoặc các tùy chọn CLI vẫn có thể xảy ra.
7. **Sửa ở đúng lớp.** Với alias/prompt, chỉnh cấu hình tương tác; với CI/script, cấu hình rõ trong job hoặc script; với phiên login, chỉnh profile thích hợp.

Không dùng `source ~/.bashrc` như một “cách sửa chung” cho mọi script: tệp này thường chứa logic dành riêng cho terminal và có thể phụ thuộc lệnh/biến chỉ tồn tại ở chế độ tương tác.

### Bảng đối chiếu triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Alias dùng được trong terminal nhưng không có trong script | Alias nằm trong `~/.bashrc` của interactive shell | Dùng chương trình/hàm/script rõ ràng cho automation |
| `PATH` khác khi chạy cron | Cron có môi trường và shell khác terminal | In `PATH` của chính job, thiết lập PATH trong job |
| `bash -lc` in banner rồi command parser lỗi | Login profile in ra stdout | Tách nội dung tương tác, tránh output trong profile dùng cho automation |
| Lệnh từ SSH bị lỗi nhưng đăng nhập tương tác bình thường | Shell từ xa và cách đọc cấu hình khác | Kiểm tra loại shell tại máy chủ, ghi rõ môi trường |
| `pwsh -NoProfile` thiếu alias quen dùng | Alias được định nghĩa trong PowerShell profile | Đặt câu lệnh triển khai độc lập với alias |
| Mở terminal lặp lại làm `PATH` dài ra | Dotfile liên tục thêm cùng thư mục vào PATH | Thêm điều kiện tránh trùng, kiểm tra chuỗi nạp profile |

## 11. Bài tập thực hành

### Bài 1 — Phân loại bốn phiên Bash

Giả sử thực thi các lệnh dưới đây từ terminal có Bash. Hãy phân loại login/non-login và interactive/non-interactive:

~~~bash
bash -c 'echo hello'
bash -lc 'echo hello'
bash -i
bash -l
~~~

**Đáp án tham khảo:**

- `bash -c`: **non-login, non-interactive** (nếu không có cờ điều chỉnh khác).
- `bash -lc`: **login, non-interactive**.
- `bash -i`: **non-login, interactive**.
- `bash -l` từ terminal phù hợp: **login, interactive**.

### Bài 2 — Tệp nào được đọc?

Người dùng có cả `~/.bash_profile` và `~/.profile`, nhưng `~/.bash_profile` **không** nạp thêm tệp nào. Khi chạy `bash -l`, Bash có tự đọc cả hai tệp không? Khi chạy `bash -i`, Bash có tự đọc `~/.bash_profile` không?

**Đáp án:** Bash login thông thường chỉ lấy **tệp đầu tiên** hợp lệ trong ba profile người dùng, nên không tự đọc thêm `~/.profile` nếu đã đọc `~/.bash_profile`. Bash interactive non-login mặc định đọc `~/.bashrc`, không tự đọc `~/.bash_profile`.

### Bài 3 — Vì sao PATH có thể giống nhau dù khác kiểu shell?

Bạn chạy `bash -c 'echo "$PATH"'` từ một login Bash đã `export PATH`. Tại sao `PATH` của Bash con có thể giống shell cha dù Bash con không đọc `~/.bash_profile`?

**Đáp án:** **Kế thừa biến môi trường** từ tiến trình cha. Đọc tệp cấu hình lúc khởi động và thừa hưởng môi trường là **hai cơ chế khác nhau**. Hãy đối chiếu bằng một job được khởi chạy độc lập, chẳng hạn CI/cron, để thấy môi trường cha khác có thể cho giá trị khác.

### Bài 4 — Chọn vị trí cấu hình

Hãy chọn nơi phù hợp:

- Muốn phím tắt alias `ll` cho terminal tương tác Bash.
- Muốn bảo đảm binary `mytool` chạy được trong một CI job.
- Muốn cấu hình môi trường cho Bash login và các tiến trình con của nó.

**Đáp án:** Alias thường đặt ở `~/.bashrc`; môi trường CI khai báo tại CI job hoặc script triển khai; thiết lập môi trường cho login Bash đặt trong profile đăng nhập phù hợp và `export` biến cần truyền cho tiến trình con.

## 12. Ghi nhớ

**Login/non-login** mô tả **chế độ khởi động** và các **profile** Bash đọc. **Interactive/non-interactive** mô tả **cách shell nhận và xử lý tương tác**. Chúng là hai trục độc lập, tạo bốn dạng phiên. Việc một chương trình thấy biến môi trường nào còn phụ thuộc **môi trường được kế thừa từ tiến trình cha**, người dùng, PATH và cách job được khởi chạy.

Khi viết script tự động hóa, hãy chọn trình thông dịch rõ ràng, xác định môi trường đầu vào, kiểm tra mã thoát, tránh phụ thuộc alias hay lệnh tương tác trong dotfile. Khi chẩn đoán sự khác biệt giữa Bash và PowerShell, dùng cơ chế cấu hình của **đúng shell** đang thực thi thay vì áp dụng máy móc quy tắc của shell khác.
