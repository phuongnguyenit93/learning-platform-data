# Vì sao cùng một tài khoản có thể nhận môi trường khác nhau

Bạn đăng nhập máy chủ qua SSH và chạy `python3 --version` thành công, nhưng cùng tài khoản ấy, một tác vụ `cron` lại báo không tìm thấy `python3`. Trên laptop, lệnh `mytool` hoạt động trong terminal của IDE nhưng thất bại khi bấm nút **Run**. Trong PowerShell, một module được nhận ra ở cửa sổ thường nhưng không xuất hiện trong tiến trình `pwsh -NoProfile`. Những tình huống này không nhất thiết có nghĩa tài khoản hoặc quyền truy cập bị thay đổi: **hai tiến trình của cùng một tài khoản có thể được khởi chạy theo những đường khác nhau, kế thừa và thiết lập những môi trường khác nhau**.

Trong chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này kết nối môi trường shell, `PATH`, quoting, đường dẫn/CWD, biến môi trường, cách chạy script, tiến trình và mã thoát. Mục tiêu là giải thích **môi trường của tiến trình được hình thành từ đâu, tệp cấu hình nào được đọc, khi nào không được đọc và cách chẩn đoán an toàn**. Trọng tâm là Bash trên Unix/Linux, PowerShell trên Windows và đa nền tảng; có đối chiếu POSIX `sh`, Zsh, SSH, `sudo`, CI, container và các bộ chạy tự động.

Sau bài học, bạn có thể:

- Phân biệt **danh tính tài khoản**, **quyền của tiến trình**, **môi trường được kế thừa**, **cấu hình shell** và **thư mục làm việc**.
- Giải thích sự khác nhau giữa **login**, **interactive** và **non-interactive** shell, đặc biệt trong Bash.
- Xác định những tệp khởi động Bash/PowerShell/Zsh có thể được nạp và giới hạn của từng quy tắc.
- Hiểu vì sao terminal IDE, SSH, `sudo`, `su`, `cron`, service manager và CI/CD tạo ra kết quả khác nhau.
- Phân tích nguyên nhân khác biệt của `PATH`, biến môi trường, alias, function, module, locale và phiên bản chương trình.
- Viết script ít phụ thuộc trạng thái terminal cá nhân, không đòi profile tương tác và không in dữ liệu thừa ra stdout.
- Kiểm tra **đúng tiến trình đang gặp lỗi**, xây dựng mẫu chẩn đoán không làm lộ thông tin nhạy cảm.

## 1. Một tài khoản không có một “môi trường duy nhất”

Tài khoản người dùng là danh tính dùng để xác định chủ thể, quyền sở hữu và các chính sách truy cập. **Môi trường của tiến trình** lại là tập biến dạng `KEY=value` được hệ điều hành và chương trình truyền cho tiến trình khi khởi tạo, sau đó tiến trình có thể thay đổi bản sao của mình.

Hãy hình dung:

```text
Cùng tài khoản: alice
      |
      +-- SSH daemon -> login shell -> PATH, locale, profile A
      |
      +-- cron daemon -> /bin/sh -c ... -> PATH và env tối giản
      |
      +-- IDE -> integrated terminal -> shell profile B
      |
      +-- IDE -> task runner -> interpreter/config riêng
      |
      +-- service manager -> ứng dụng trực tiếp -> env từ service unit
```

Tất cả có thể dùng **cùng UID/tài khoản**, nhưng không phải cùng *process tree*, cùng nguồn environment, cùng interpreter hoặc cùng CWD.

Phân biệt năm yếu tố:

| Yếu tố | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Danh tính tài khoản | Process chạy với danh tính nào? | UID, nhóm bổ sung, Windows identity |
| Quyền thực thi | Process được phép làm gì? | sudo/elevated token, ACL, capabilities |
| Environment | Những biến nào đang có giá trị gì? | `PATH`, `HOME`, `LANG`, `MYAPP_MODE` |
| Trạng thái shell | Shell đã định nghĩa gì riêng cho phiên? | Alias, function, option, biến chưa `export` |
| CWD và descriptor | Process làm việc ở đâu, nhận input từ đâu? | `/srv/app`, stdin là TTY hoặc pipe |

**CWD không phải một biến environment**, dù nhiều chương trình dùng biến `PWD` để phản ánh nó. Quyền hạn cũng không đồng nhất với việc `USER` hay `USERNAME` đang chứa chuỗi nào.

## 2. Tiến trình con nhận một bản sao của môi trường cha

Trong mô hình Unix thông dụng, một tiến trình khởi chạy tiến trình con với danh sách biến môi trường cụ thể. Thường đó là bản sao được kế thừa từ tiến trình cha và có thể được thay đổi bằng API khởi tạo process hoặc công cụ gọi lệnh.

Ví dụ Bash:

```bash
MESSAGE='chỉ trong shell'
export SHARED_MESSAGE='truyền cho child'

bash -c 'printf "MESSAGE=<%s>\n" "${MESSAGE-unset}"'
bash -c 'printf "SHARED_MESSAGE=<%s>\n" "${SHARED_MESSAGE-unset}"'
```

Kết quả khi không có nguồn cấu hình khác tác động:

```text
MESSAGE=<unset>
SHARED_MESSAGE=<truyền cho child>
```

`MESSAGE` là **biến shell chưa export**, nên không được đưa vào environment mặc định của tiến trình con. `SHARED_MESSAGE` được đánh dấu `export` nên xuất hiện trong child.

Ngược lại, một child tự gán biến mới không thể tự động sửa environment của shell cha:

```bash
export APP_MODE=dev
bash -c 'APP_MODE=prod; export APP_MODE; printf "Child=%s\n" "$APP_MODE"'
printf 'Parent=%s\n' "$APP_MODE"
```

Thông thường sẽ thấy `Child=prod` và `Parent=dev`. Đây là nguyên nhân cơ bản khiến **mở cửa sổ mới**, **chạy script con** và **source script vào shell hiện tại** tạo kết quả khác nhau.

## 3. Snapshot environment khác dữ liệu cấu hình toàn hệ thống

Một tiến trình thường nhận environment ở **thời điểm được tạo**. Khi bạn sửa cấu hình tài khoản hoặc biến môi trường dùng cho các tiến trình khởi chạy trong tương lai, process **đã chạy** thường không tự cập nhật.

Ví dụ tình huống:

1. Mở IDE hoặc terminal A với `PATH` cũ.
2. Cài một chương trình và thay cấu hình `PATH` của người dùng.
3. Mở terminal B từ một launcher đã nhận môi trường mới.
4. Terminal A và các tiến trình con của IDE cũ có thể vẫn thấy `PATH` cũ.

Điều này không mâu thuẫn: mỗi process có **vòng đời riêng**. Thậm chí một terminal mới mở **bên trong IDE cũ** có thể tiếp tục kế thừa environment cũ của IDE, dù shell khởi động có thể bổ sung các biến bằng startup files.

Những giá trị khác như alias, shell function, option `shopt` hoặc các module PowerShell được nạp trong một phiên cũng không tự lan sang process khác chỉ vì hai process cùng tài khoản.

## 4. Môi trường được hình thành theo nhiều lớp

Một quá trình khởi chạy thực tế có thể bao gồm:

```mermaid
flowchart TD
    A["Hệ điều hành / session / service manager"] --> B["Launcher: SSH, IDE, terminal, CI hoặc cron"]
    B --> C["Chọn interpreter và environment ban đầu"]
    C --> D["Startup files hoặc profile được phép nạp"]
    D --> E["Cấu hình script/ứng dụng"]
    E --> F["Tiến trình con và các biến được export"]
    F --> G["Hành vi lệnh: PATH, locale, tool version"]
```

**Không phải mọi lớp luôn tồn tại.** Ví dụ một service chạy executable trực tiếp có thể **không khởi chạy shell**, nên `.bashrc` hoàn toàn không liên quan. Một CI runner có thể gọi `bash --noprofile --norc`, bỏ qua cấu hình người dùng; một phiên PowerShell có thể sử dụng `-NoProfile`.

Lớp nào ghi đè lớp nào phụ thuộc công cụ và cách gọi cụ thể, không chỉ vào tên tài khoản.

## 5. Ba câu hỏi quan trọng: login, interactive, shell nào?

Trước khi đoán tệp khởi động được nạp, cần xác định **ba thuộc tính độc lập**:

1. **Interpreter:** Bash, POSIX `sh`, Zsh, PowerShell, CMD hay một shell khác?
2. **Login shell:** shell có được yêu cầu khởi chạy theo chế độ đăng nhập không?
3. **Interactive shell:** shell có được khởi chạy để tương tác với người dùng không, hay chỉ để chạy lệnh/script?

Trong Bash, có bốn tổ hợp cần phân biệt:

| Login? | Interactive? | Ví dụ ý định |
| --- | --- | --- |
| Có | Có | Phiên shell đăng nhập tương tác |
| Có | Không | `bash -lc 'command'` |
| Không | Có | `bash -ic 'command'` hoặc một terminal cấu hình non-login |
| Không | Không | `bash -c 'command'`, `bash ./script.sh` theo mặc định |

**Có terminal không tự đồng nghĩa shell là login shell.** Ngược lại, `bash -lc` là login shell theo cách gọi nhưng không nhất thiết nhận input tương tác. Chính hai trục này dẫn tới khác biệt về startup files.

## 6. Cách nhận biết chế độ của Bash đang chạy

Trong một phiên **thực sự là Bash**:

```bash
printf 'Bash version: %s\n' "${BASH_VERSION-unknown}"
printf 'Flags: <%s>\n' "$-"

case $- in
    *i*) printf 'Interactive=yes\n' ;;
    *)   printf 'Interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'Login=yes\n'
else
    printf 'Login=no\n'
fi
```

Trong Bash, ký tự `i` trong `$-` cho biết chế độ **interactive**. `shopt -q login_shell` kiểm tra thuộc tính login shell. `shopt` và `BASH_VERSION` là cơ chế riêng của Bash; không dùng đoạn này làm chương trình POSIX `sh` portable.

Không chỉ dựa vào `$0` có dấu `-` ở đầu để suy ra mọi hoàn cảnh: giá trị `$0` còn phụ thuộc cách shell được gọi và script đang chạy. Cũng không thể dùng `$SHELL` để chứng minh interpreter **hiện tại** là Bash, vì `SHELL` thường mô tả shell đăng nhập được cấu hình cho người dùng và có thể được kế thừa nguyên từ tiến trình cha.

## 7. Bash login shell đọc những startup files nào?

Theo quy tắc thông dụng của Bash trên Unix, khi Bash là **login shell** (trừ khi cấu hình gọi yêu cầu bỏ qua), nó đọc:

1. `/etc/profile`, nếu tệp tồn tại và có thể đọc — cấu hình dùng chung hệ thống.
2. **Tệp đầu tiên tồn tại và đọc được** trong thứ tự `~/.bash_profile`, `~/.bash_login`, `~/.profile`.

Đây là lựa chọn **đầu tiên phù hợp**, không phải tự động chạy cả ba tệp trong thư mục home.

| Tệp | Vai trò thường dùng |
| --- | --- |
| `/etc/profile` | Thiết lập chung cho login shell, có thể gọi thêm script của hệ thống |
| `~/.bash_profile` | Cấu hình login riêng Bash của người dùng |
| `~/.bash_login` | Một phương án dự phòng nếu chưa tìm thấy `.bash_profile` |
| `~/.profile` | Cấu hình login có thể dùng chung cho các shell tương thích |

Khi một **interactive login Bash** được tạo, việc nó có các alias hay hàm trong `~/.bashrc` hay không phụ thuộc **tệp login đã chọn có chủ động nạp `~/.bashrc`**.

Ví dụ mẫu thường gặp bên trong `~/.bash_profile`:

```bash
# Ví dụ nội dung ~/.bash_profile, không chạy trực tiếp để sửa máy.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

Đây là một **quy ước cấu hình**, không phải Bash tự động đọc thêm `.bashrc` trong mọi login shell. Tệp `.profile` có thể cần cú pháp POSIX portable nếu được nhiều shell khác nhau sử dụng.

## 8. Bash interactive non-login shell thường đọc `~/.bashrc`

Một Bash **interactive nhưng không phải login shell** thường đọc `~/.bashrc` khi khởi động, trừ khi có tùy chọn vô hiệu hóa hoặc môi trường đặc biệt.

```bash
# Ví dụ về tác dụng có thể đặt trong ~/.bashrc:
alias ll='ls -l'
export EDITOR='vi'
```

Tình huống thường gặp:

- Một terminal mới mở Bash theo cấu hình **non-login interactive**: thấy alias `ll`.
- Một script gọi `bash ./job.sh`: **không tự đọc `~/.bashrc`** theo quy tắc noninteractive thông thường.
- Người dùng chạy `source ~/.bashrc` trong shell hiện tại: thay đổi xuất hiện ở **phiên đó**, không tự áp dụng cho các shell đang mở khác.

Một số bản phân phối có các tệp rc dùng chung như `/etc/bash.bashrc` hoặc `/etc/bashrc`; đây là **chi tiết phân phối/cấu hình**, không phải danh sách đường dẫn chung được Bash bảo đảm trên mọi hệ.

Với code dùng trong thư viện và CI, tránh dựa vào alias/interactive function nằm trong `~/.bashrc` để cung cấp chương trình thiết yếu.

## 9. Bash non-interactive shell và `BASH_ENV`

Bash chạy script hoặc `bash -c '...'` thường là **non-interactive non-login**. Nó **không tự đọc `~/.bashrc` hoặc `~/.bash_profile`** theo cơ chế thông thường.

Tuy nhiên Bash có cơ chế `BASH_ENV`: khi chạy non-interactive Bash trong ngữ cảnh hỗ trợ, Bash có thể mở và thực thi tệp được chỉ định bởi biến này trước khi thực thi nội dung script.

```bash
# Mô tả một cách gọi, không phải hướng dẫn đặt BASH_ENV tùy tiện:
BASH_ENV='./shell-setup.bash' bash -c 'printf "Starting\n"'
```

Điểm cần chú ý:

- `BASH_ENV` phải trỏ tới tệp đáng tin cậy; nội dung của tệp là **mã shell được thực thi**, không phải dữ liệu thụ động.
- Bash không tìm giá trị đường dẫn `BASH_ENV` thông qua `PATH` theo cách tìm chương trình.
- `BASH_ENV` có thể làm cho **script non-interactive nhận thêm function, biến hoặc hành vi** mà bạn không dự đoán nếu environment bị kiểm soát từ bên ngoài.
- Khi Bash được gọi theo chế độ `sh` hoặc các cơ chế đặc biệt khác, quy tắc startup có thể khác.

**Không sử dụng `BASH_ENV` như cách vá môi trường toàn bộ CI mà không ghi rõ nguồn, nội dung, quyền truy cập và phạm vi ảnh hưởng.** Một tệp được đọc tự động trước khi chạy script là bề mặt rủi ro bảo mật.

## 10. Ma trận startup của Bash (chế độ thông thường)

| Cách khởi chạy/thuộc tính | Startup files thường liên quan | Ghi chú |
| --- | --- | --- |
| Interactive login Bash | `/etc/profile` + tệp login người dùng đầu tiên phù hợp | `.bashrc` chỉ được nạp nếu cấu hình gọi thêm |
| Interactive non-login Bash | `~/.bashrc` | Hệ thống có thể bổ sung tệp rc riêng |
| Non-interactive non-login Bash | Tệp được chỉ định qua `BASH_ENV`, nếu có | Không tự đọc `.bashrc` theo quy tắc chính |
| Non-interactive login Bash | Login startup files, có thể thêm tác động từ cơ chế startup liên quan | `bash -lc 'command'` không phải phiên tương tác |
| Bash có `--noprofile` | Bỏ qua login startup files theo tùy chọn | Không đồng nghĩa tự tắt `.bashrc` của interactive non-login |
| Bash có `--norc` | Bỏ qua `~/.bashrc` theo tùy chọn | Không đồng nghĩa tự tắt login profile |

Đây là ma trận **định hướng**, không phải mô tả mọi cách gọi Bash. Cơ chế đặc biệt khi Bash xác định mình được shell daemon mạng gọi, Bash chạy với định danh khác nhau hoặc Bash được gọi tên `sh` có các ngoại lệ và quy tắc khác. Khi cần độ chính xác ở môi trường sản xuất, kiểm tra **tùy chọn tiến trình, phiên bản và hành vi thực tế**, thay vì chỉ suy ra từ tên terminal.

## 11. Bash được gọi tên `sh` không đồng nghĩa Bash startup mode

`/bin/sh` trên một máy có thể là Dash, BusyBox `ash`, Bash chạy dưới tên `sh` hoặc một shell khác. Không thể suy ra chỉ từ tên đường dẫn:

```sh
/bin/sh -c 'printf "Hello from sh\n"'
```

Khi **Bash được gọi với tên `sh`**, nó có các quy tắc tương thích với lịch sử `sh` và POSIX mode. Ví dụ, đường startup cho login Bash-as-sh thường liên quan `/etc/profile` và `~/.profile`, thay vì toàn bộ chuỗi `.bash_profile`/`.bash_login`.

Với **interactive Bash-as-sh**, biến `ENV` có thể được sử dụng theo ngữ nghĩa thích hợp; non-interactive Bash-as-sh thông thường không xử lý startup như noninteractive Bash dùng `BASH_ENV`.

Do đó:

- Không viết Bashism `[[ ... ]]` hoặc mảng vào script `#!/bin/sh` chỉ vì máy cá nhân tình cờ dùng Bash cho `sh`.
- Không giả định biến `BASH_ENV` sẽ áp dụng cho mọi shell thực thi script.
- Nếu cần Bash thực sự, ghi `#!/usr/bin/env bash` hoặc gọi `bash ...` theo hợp đồng dự án và xác minh interpreter sẵn có.

## 12. `source` và `.` thay đổi shell hiện tại, không phải child mới

Trong Bash:

```bash
. ./setup.sh
# Hoặc:
source ./setup.sh
```

Hai cách này đọc và **thực thi** nội dung tệp trong bối cảnh shell hiện tại. Nếu tệp gán `export APP_MODE=dev` hoặc định nghĩa hàm, chúng có thể tồn tại trong shell gọi sau khi lệnh source kết thúc.

Ngược lại:

```bash
bash ./setup.sh
```

tạo một phiên Bash con; thay đổi biến bên trong child không tự trở lại shell cha.

| Hành động | Shell hiện tại nhận thay đổi? | Rủi ro chính |
| --- | --- | --- |
| `source ./setup.sh` | Có, theo phạm vi biến/cài đặt của shell | Chạy mã và tác dụng phụ trong phiên gọi |
| `bash ./setup.sh` | Không, trừ tác động bên ngoài như tệp/network | Có thể không dùng shell config như mong đợi |
| `export NAME=value` trong shell hiện tại | Child tạo sau có thể kế thừa | Không hồi tố sang child đã chạy |
| Sửa tệp `~/.bashrc` | Chưa áp dụng ngay cho shell cũ | Chỉ ảnh hưởng lần nạp tiếp theo hoặc khi source thủ công |

**Không source một tệp cấu hình nhận từ nguồn không tin cậy.** Đây là chạy mã tùy ý với quyền của shell gọi, không phải parse cấu hình an toàn.

## 13. Alias và shell function thường không phải environment của process

Bạn có thể gõ `ll` trong terminal nhưng nhận `command not found` ở CI vì `ll` chỉ là alias trong shell tương tác:

```bash
alias ll='ls -l'
ll
```

Alias là cơ chế **cú pháp của shell**, không phải executable trong `PATH` hay biến environment `KEY=value`. Bash không mở rộng alias theo cùng cách trong noninteractive script nếu không có cấu hình đặc biệt như `expand_aliases`.

Shell function cũng là trạng thái của shell. Bash có cơ chế riêng cho việc export một số function, nhưng không nên coi đó là API truyền logic giữa các shell hoặc chương trình độc lập; nội dung function được đưa qua environment có các rủi ro và tính di động riêng.

Một script dùng trong CI nên gọi công cụ thật, hoặc định nghĩa/import function **tường minh và có kiểm soát**:

```bash
#!/usr/bin/env bash

require_program() {
    command -v "$1" >/dev/null 2>&1
}

if ! require_program git; then
    printf 'ERROR: git không có trong PATH hiện tại\n' >&2
    exit 127
fi

git --version
```

`command -v` kiểm tra cách shell phân giải **tên lệnh**, không chứng thực phiên bản, nguồn gốc hay mức tin cậy của executable. Nếu script yêu cầu đúng phiên bản, cần kiểm tra thêm.

## 14. Zsh trên macOS có bộ tệp khởi động khác Bash

Trên nhiều phiên bản macOS hiện đại, shell mặc định của tài khoản mới thường là **Zsh**, không phải Bash. Vì vậy cấu hình `~/.bashrc` không tự xuất hiện trong một phiên Zsh.

Một số tệp khởi động Zsh:

| Tệp người dùng | Thời điểm điển hình |
| --- | --- |
| `~/.zshenv` | Zsh có thể đọc ở hầu hết các kiểu khởi chạy, kể cả non-interactive |
| `~/.zprofile` | Login shell |
| `~/.zshrc` | Interactive shell |
| `~/.zlogin` | Login shell, ở giai đoạn sau những cấu hình login/interactive tương ứng |
| `~/.zlogout` | Khi login shell thoát trong hoàn cảnh áp dụng |

Zsh cũng có các tệp cấu hình hệ thống; thứ tự và hành vi chịu ảnh hưởng bởi tùy chọn khởi chạy và cấu hình Zsh. Điểm thực hành quan trọng: **không mặc định đổi tên `.bashrc` thành `.zshrc` rồi dùng nguyên mọi cú pháp**, vì mỗi shell có những tính năng và cơ chế khác nhau.

Đặc biệt, `~/.zshenv` có phạm vi ảnh hưởng rộng. Không nên đưa tác vụ in banner, yêu cầu nhập mật khẩu, gọi mạng hoặc chương trình tốn thời gian vào tệp được đọc trong nhiều lần Zsh chạy non-interactive. Nếu một tool cần một biến môi trường, thiết kế nơi thiết lập phù hợp với cả ứng dụng cần dùng và cách khởi chạy thật, thay vì đoán Zsh luôn đọc `.zprofile`.

## 15. `/etc/environment`, PAM và cấu hình phiên không phải shell script

Một số bản phân phối Linux có thể thiết lập environment qua **PAM**, session manager, display manager hoặc các cơ chế đăng nhập hệ thống trước khi shell bắt đầu. Tệp `/etc/environment` thường được một thành phần như `pam_env` sử dụng theo định dạng cấu hình riêng; **không nên coi nó là script Bash để `source` trực tiếp**.

Ví dụ phân biệt:

```text
USER_CONFIG_DIR=/srv/config
APP_MODE=production
```

Đó là dạng dữ liệu cấu hình, không chứng minh hệ thống thực tế sẽ nạp tệp đó trong mọi loại session. Phiên SSH, phiên desktop, cron và service có thể đi qua các chuỗi PAM/session management khác nhau, hoặc hoàn toàn không dùng cùng nguồn environment.

Các biến hệ thống còn có thể đến từ service unit, launcher desktop, công cụ quản lý phiên, chính sách Windows, MDM hoặc trình cài đặt phần mềm. **Không có một tệp duy nhất điều khiển environment cho tất cả process của một tài khoản**.

## 16. SSH tương tác khác SSH chạy một lệnh từ xa

Hai lời gọi có thể dùng cùng tài khoản và máy chủ nhưng không mở cùng kiểu shell:

```bash
ssh user@example-host

ssh user@example-host 'printf "Remote command\n"'
```

Lời gọi thứ nhất thường thiết lập **phiên tương tác/đăng nhập** khi remote shell và tùy chọn TTY cho phép. Lời gọi thứ hai yêu cầu **thực thi một lệnh từ xa**, thường không tương tác, và cách daemon remote gọi shell có thể khác.

Những điểm cần kiểm tra:

- Có cấp **PTY** không? Lệnh có `ssh -t` hay `ssh -T` không?
- Remote dùng shell đăng nhập nào theo thông tin tài khoản?
- Shell được gọi với chế độ login/interactive nào?
- Server cho phép truyền environment nào từ client (ví dụ `SendEnv`/`AcceptEnv`)?
- Remote command có gọi `bash -lc` hoặc một script riêng không?
- Startup file có kiểm tra `$-` rồi bỏ qua phần dành riêng cho interactive không?

**Ngoại lệ đáng chú ý:** Bash có hành vi đặc biệt khi phát hiện cách khởi chạy non-interactive qua một số shell daemon mạng, có thể đọc `~/.bashrc` trong hoàn cảnh liên quan. Vì vậy không nên tuyên bố tuyệt đối rằng “SSH remote command sẽ không bao giờ đọc `.bashrc`” hay “lúc nào cũng đọc”. Hãy kiểm tra **server, shell, version và lệnh thực tế**.

Không trộn quyền truy cập SSH với quy tắc thiết lập `PATH`. Cùng user có thể nhận bộ biến khác vì SSH daemon và login/session configuration.

## 17. `sudo` và `su` có thể thay environment dù tên user trông giống nhau

Trên Unix/Linux, các lệnh sau có mục đích khác nhau:

```bash
sudo -u someuser some-command
sudo -iu someuser
sudo -s
su - someuser
```

Đây là ví dụ **ngữ nghĩa lời gọi**, không yêu cầu thực thi hoặc thay đổi quyền hệ thống. Lệnh `sudo`/`su` có thể yêu cầu xác thực, cần chính sách quản trị phù hợp và được cấu hình khác nhau giữa các máy.

Những khác biệt thường liên quan:

| Tình huống | Điều có thể thay đổi |
| --- | --- |
| `sudo command` | Định danh/quyền đích; environment thường bị lọc theo `sudoers` |
| `sudo -i` | Mô phỏng môi trường login của user đích, phụ thuộc chính sách |
| `sudo -s` | Chạy shell theo quy tắc của `sudo`, không đồng nhất với `-i` |
| `su - user` | Yêu cầu login shell của user đích |
| `su user` | Chuyển user nhưng không áp chính xác cùng startup như login shell |

Ví dụ, chính sách `env_reset` và `secure_path` của `sudoers` có thể làm `PATH` khác terminal của người gọi. Tùy chọn như `sudo -E` không phải cách phổ quát giữ nguyên tất cả biến, vì còn phụ thuộc chính sách cho phép.

**Không dùng `sudo -E` chỉ để “cho script tìm được lệnh”** nếu điều đó kéo môi trường không tin cậy, thư viện hoặc executable ngoài ý định vào process có quyền cao. Cần thiết lập đường dẫn và công cụ đáng tin cậy một cách tường minh.

## 18. `cron` và `at` không mặc nhiên dùng profile tương tác

Tác vụ định kỳ thường được service/scheduler tạo trực tiếp, không phải quá trình người dùng mở terminal và thực hiện login shell.

Một crontab có thể quy định một số biến:

```text
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin

15 2 * * * /opt/app/bin/report-job
```

Đây là mẫu minh họa, không phải cấu hình phải cài vào crontab của máy. Với những triển khai `cron` thường gặp, các biến như `HOME`, `LOGNAME` và `SHELL` có thể được thiết lập theo thông tin user/crontab, nhưng giá trị cụ thể và môi trường kế thừa **khác theo implementation**.

Sự khác biệt thường thấy:

- Terminal người dùng có `~/.local/bin` trong `PATH`; cron thì không.
- Terminal có alias/function `myreport`; cron không biết alias/function đó.
- CWD khi chạy cron khác thư mục script hoặc thư mục dự án.
- Output của cron không có terminal tương tác; lệnh `read` có thể gặp EOF hoặc treo theo cấu hình stdin.
- Locale và timezone của scheduler có thể khác phiên desktop.

Giải pháp bền vững: **dùng đường dẫn executable rõ, khai báo environment cần thiết, định nghĩa CWD/tệp config và kiểm tra mã thoát**. Không bắt cron phải source `~/.bashrc` chỉ để một dòng lệnh chạy được.

## 19. `systemd` service và user service có environment riêng

Trên Linux dùng `systemd`, một service có thể chạy với tài khoản đích nhưng **không khởi tạo login/interactive shell của user đó**.

Ví dụ các dòng mô tả một service unit:

```ini
[Service]
User=appuser
WorkingDirectory=/srv/app
Environment=APP_MODE=production
ExecStart=/usr/bin/python3 /srv/app/worker.py
```

Đây là **đoạn minh họa** một số thuộc tính service, không phải tệp unit đầy đủ có thể triển khai nguyên xi. Trong ngữ cảnh này:

- `User=` xác định danh tính process theo chính sách unit.
- `WorkingDirectory=` xác định CWD.
- `Environment=` đặt một số biến.
- `ExecStart=` trực tiếp chỉ định executable và đối số theo cú pháp unit — **không tự là một lệnh Bash có pipeline, globbing hay alias**.

Một user service chạy qua `systemd --user` cũng có thể nhận environment từ **user manager**, không tự nạp `~/.bashrc` của terminal bạn đang mở. Nếu cần biến, sử dụng cơ chế cấu hình được service manager hỗ trợ và cân nhắc cách cập nhật user manager theo thiết kế triển khai.

Không đưa mật khẩu vào `Environment=` rồi xem đó là cơ chế lưu secret an toàn. Dùng cơ chế secrets/credentials thích hợp với service và hệ thống.

## 20. CI/CD không kế thừa tất cả thiết lập của terminal cá nhân

Một runner CI có thể:

1. Đặt environment từ cấu hình pipeline, secret store và variables của job.
2. Chọn `/bin/sh`, Bash, PowerShell hoặc một shell khác.
3. Chạy script trong chế độ noninteractive, thậm chí với các cờ bỏ startup profile.
4. Đặt CWD là workspace/check-out hoặc một thư mục do runner chọn.
5. Khởi tạo mỗi step theo process/shell riêng, tùy hệ thống.

Vì vậy:

```bash
export REPORT_MODE=debug
```

trong **một step** không phải lúc nào cũng làm step sau nhận `REPORT_MODE`. Một số hệ CI cung cấp cơ chế xuất variables giữa steps hoặc jobs qua file/cấu hình riêng; cần dùng đúng API của runner thay vì giả định state shell được bảo toàn.

**Đừng chữa lỗi CI bằng cách copy nguyên `~/.bashrc` hoặc profile cá nhân vào runner.** Cách này làm tăng phụ thuộc ẩn, khó kiểm thử và có thể vô tình nạp token hoặc lệnh tương tác. Nên khai báo dependency và environment ngay trong job/task.

## 21. Container và image tạo “môi trường mặc định” mới

Container có thể chạy với **cùng tên user hoặc cùng UID** như host, nhưng environment của process vẫn có thể khác:

- Image khai báo `ENV`, `WORKDIR` và `USER`.
- Container runtime truyền thêm environment hoặc secrets.
- `ENTRYPOINT`/`CMD` có thể gọi executable trực tiếp hoặc thông qua shell.
- Image tối giản có thể không có Bash, Python hay đầy đủ thư mục trong `PATH`.
- Một file `~/.bashrc` bên host không tự tồn tại trong filesystem container.

Hai ý niệm cần phân biệt:

**Shell form** của một số lệnh image có thể dùng một shell theo quy tắc của container runtime; **exec form** truyền executable/đối số rõ ràng. Không giả định cả hai đều có mở login shell và đọc startup files.

Ví dụ ý tưởng trong Dockerfile:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=production
WORKDIR /app
CMD ["sh", "-c", "echo \"$APP_MODE\""]
```

Đoạn Dockerfile chỉ minh họa nguồn environment và CWD; tính chính xác của image tag/cú pháp string phải được xác minh trước khi dùng để build. Điểm quan trọng là **`ENV` của image và environment runtime** là những nguồn riêng so với `.bashrc`/`.profile` trên host. Khi cần truyền logic phức tạp, ưu tiên entrypoint script rõ ràng, kiểm soát shell thực sự chạy và xử lý mã thoát/tín hiệu đúng.

## 22. IDE: terminal tích hợp và nút Run không nhất thiết cùng process tree

Trong một IDE, có thể tồn tại ít nhất ba luồng khởi chạy khác nhau:

1. **Integrated terminal:** IDE tạo shell tương tác, có thể nạp `.bashrc`, `.zshrc` hoặc PowerShell profile.
2. **Run/Debug configuration:** IDE khởi chạy interpreter và executable dựa trên cấu hình dự án, có thể không đi qua shell tương tác.
3. **Task/build runner:** IDE chạy lệnh theo shell, CWD và tập biến được khai báo cho tác vụ.

Do đó:

```text
Integrated terminal:
  PATH=/home/alice/.local/bin:/usr/bin:/bin

Run configuration:
  PATH=/usr/bin:/bin
```

Chỉ là ví dụ minh họa, nhưng đủ cho thấy vì sao `mytool` chạy được ở terminal mà nút Run không tìm thấy. Ngược lại, IDE có thể chỉ định một interpreter Python trong virtual environment, trong khi terminal đang dùng Python hệ thống.

**Cách sửa đúng:** chọn/khai báo interpreter, CWD, `PATH` và environment trong **cấu hình thực thi của tác vụ cần chạy**. Đừng mặc định rằng sửa `~/.bashrc` rồi mở tab terminal mới là đủ để thay environment của tiến trình IDE đã chạy từ trước.

## 23. PowerShell có profile ở nhiều phạm vi

PowerShell có hệ thống **profile scripts** khác Bash. Một số phạm vi phổ biến:

| Thuộc tính của `$PROFILE` | Phạm vi |
| --- | --- |
| `AllUsersAllHosts` | Mọi user, mọi host phù hợp |
| `AllUsersCurrentHost` | Mọi user, host hiện tại |
| `CurrentUserAllHosts` | User hiện tại, mọi host phù hợp |
| `CurrentUserCurrentHost` | User hiện tại, host hiện tại |

Các profile tồn tại sẽ được PowerShell xem xét theo thứ tự từ phạm vi chung tới phạm vi riêng tương ứng. **Không phải tất cả tệp đều có sẵn**, và đường dẫn thực tế khác theo Windows PowerShell, PowerShell 7+, OS và host.

Quan sát **trong đúng PowerShell đang gặp vấn đề**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PROFILE | Format-List *

$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
```

`$PROFILE` khi dùng như chuỗi thường trỏ tới **CurrentUserCurrentHost**, không phải mọi profile. Các thuộc tính khác giúp biết vị trí những phạm vi còn lại.

**Profile PowerShell chứa mã thực thi**, không phải file text chỉ khai báo biến. Nếu profile do nguồn ngoài thay đổi, nó có thể chạy lệnh, sửa `PATH`, nạp module và ảnh hưởng đến phiên của user.

## 24. `pwsh -NoProfile` giải thích nhiều khác biệt trong PowerShell

Một terminal tương tác có profile có thể tự nạp module, function, prompt tùy biến và biến môi trường. Nhưng:

```powershell
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
```

yêu cầu **PowerShell 7+ không tải profile scripts** trong phiên mới này. Trên máy chỉ có Windows PowerShell, một executable khác là `powershell.exe` với tùy chọn `-NoProfile` của nó.

Vì vậy:

```powershell
Get-Command my-helper

pwsh -NoProfile -Command 'Get-Command my-helper'
```

có thể cho kết quả khác nhau nếu `my-helper` là function/alias do profile của phiên tương tác định nghĩa, hoặc nếu hai phiên có các môi trường khác.

Nhưng `-NoProfile` **không xóa toàn bộ environment được kế thừa từ process cha**. Nếu launcher đã truyền `PATH` hoặc `MYAPP_MODE`, các biến đó có thể vẫn tồn tại trong process `pwsh -NoProfile`. Đừng nhầm “không đọc profile” với “môi trường hoàn toàn trống”.

**Windows PowerShell 5.1 và PowerShell 7+ là các runtime khác nhau**: phiên bản engine, đường dẫn profile, cơ chế module, hành vi native arguments và hỗ trợ OS có thể khác. Việc cả hai được gọi bằng từ “PowerShell” không làm chúng đồng nhất.

## 25. PowerShell: biến process, user và machine khác nhau

Trong PowerShell, environment của **tiến trình hiện tại** có thể xem/đặt qua `Env:`:

```powershell
$env:DEMO_MODE = 'from-current-process'
Write-Output $env:DEMO_MODE
```

Khi tiến trình PowerShell con được tạo và kế thừa environment từ parent:

```powershell
pwsh -NoProfile -Command '$env:DEMO_MODE'
```

nó thường nhận `DEMO_MODE` đã đặt ở process cha, nếu launcher không cố ý thay đổi.

Trên Windows, hệ thống còn có khái niệm biến môi trường được cấu hình ở phạm vi **User** và **Machine**, dùng làm nguồn cho những process mới theo quy tắc tạo phiên/launcher. Ví dụ API .NET:

```powershell
# Chỉ minh họa API, KHÔNG chạy để sửa thiết lập bền vững:
# [Environment]::SetEnvironmentVariable('DEMO_MODE', 'value', 'User')

# Đọc theo target:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
```

Thay giá trị ở phạm vi User/Machine không tự cập nhật mọi process đang mở. Cửa sổ terminal và IDE hiện tại có thể cần được **khởi chạy lại từ nguồn environment đã cập nhật**, không chỉ mở tab mới bên trong tiến trình launcher cũ.

Đồng thời, việc đặt biến cho process hiện tại **không tự lưu bền vững** trong Windows Registry hay cơ chế cấu hình user/machine; cần phân biệt rõ hai mục tiêu.

Trên Linux/macOS, cơ chế user/machine môi trường không tương đương hoàn toàn các scope trên Windows. Đừng sao chép cách chỉnh registry/Windows environment sang Unix và nghĩ rằng cùng hiệu lực.

## 26. `PSModulePath`, module autoload và `Get-Command`

Cùng tài khoản nhưng một PowerShell tìm thấy lệnh, phiên khác không, có thể do:

- `PSModulePath` khác — những thư mục chứa module được dò tìm khác nhau.
- Phiên này nạp module trong profile, phiên kia dùng `-NoProfile`.
- Windows PowerShell 5.1 và PowerShell 7+ có các module/runtime tương thích khác nhau.
- Lệnh là **function/alias trong phiên**, không phải chương trình native.
- Thư mục chương trình native nằm trong `PATH` của một process nhưng không có trong process kia.

Kiểm tra:

```powershell
$PSVersionTable.PSVersion
Get-Command -Name git -All -ErrorAction SilentlyContinue
Get-Module
Get-Module -ListAvailable
```

`Get-Command` có thể trả các command type khác nhau như function, alias, cmdlet hoặc application. `Get-Module` liệt kê module đã nạp, còn `-ListAvailable` tập trung vào module có thể tìm thấy trong các đường module search.

Không dùng `where` với giả định nó luôn là executable `where.exe` trong PowerShell: `where` còn là alias của `Where-Object`. Khi cần công cụ Windows `where.exe`, gọi tên đầy đủ, nhưng lưu ý đó cũng chỉ giải quyết **một cách tìm lệnh** chứ không thay thế `Get-Command`.

## 27. Windows Terminal, VS Code và UAC tạo các phiên có quyền khác nhau

Trên Windows, hai cửa sổ của **cùng tài khoản** có thể khác:

- Process này chạy **elevated** qua UAC, process kia không.
- Parent launcher cung cấp các biến môi trường khác nhau.
- Windows Terminal tạo tab từ một profile khởi chạy `pwsh`, `powershell.exe`, `cmd.exe` hoặc WSL.
- IDE chọn một host, workspace, interpreter và working directory riêng.
- Kiến trúc process (32-bit/64-bit) có thể ảnh hưởng đường dẫn module, vị trí chương trình và cơ chế chuyển hướng filesystem/registry.

Quyền quản trị **không chỉ là một biến environment**. Process có cùng tên đăng nhập nhưng access token/quyền thực tế có thể khác; ngược lại, biến `USERNAME` trùng nhau không chứng minh hai process có cùng đặc quyền.

Không giải quyết lỗi tìm module hoặc thiếu `PATH` bằng cách “chạy tất cả dưới quyền Administrator”. Trước hết cần biết lỗi do **không tìm thấy command**, **thiếu module**, **CWD sai**, hay **permission denied**.

## 28. WSL là một môi trường Linux, không phải một phiên PowerShell khác

WSL chạy các tiến trình Linux trong môi trường có cơ chế filesystem, `PATH`, user, shell và startup khác Windows host. Một tab Windows Terminal mở `pwsh` và một tab khác mở Ubuntu WSL **không chia sẻ mọi biến và đường dẫn**, ngay cả khi bạn là cùng người vận hành.

Ví dụ minh họa:

```text
PowerShell Windows: C:\Users\alice\project
WSL Bash:           /home/alice/project
```

Trong WSL, một số đường dẫn Windows có thể được mount dưới `/mnt/c/...`, nhưng cấu hình cụ thể phụ thuộc bản phân phối và thiết lập tích hợp WSL. Khi gọi công cụ Windows từ WSL hoặc ngược lại, còn có lớp chuyển đổi đường dẫn và encoding.

Nếu chạy script bằng `bash` trong WSL, cần xét **startup Bash của Linux**. Nếu chạy bằng `pwsh` phía Windows, cần xét **PowerShell host/profile và environment Windows**. Tên tài khoản hiển thị có thể giống nhau, nhưng quá trình khởi tạo hoàn toàn khác.

## 29. `PATH`: cùng tên lệnh có thể chọn hai chương trình khác nhau

`PATH` là danh sách những thư mục được shell/runtime dùng khi tìm executable theo tên. Nó không phải danh sách bảo đảm rằng mọi process có cùng thứ tự.

Ví dụ Bash:

```bash
export PATH="$HOME/.local/bin:/usr/bin:/bin"
command -v python3
type -a python3
```

Nếu `~/.local/bin` có `python3` thì công cụ có thể chọn executable khác với `/usr/bin/python3`. Điều này giải thích tình huống một tài khoản thấy phiên bản Python A trong terminal nhưng phiên bản Python B trong CI.

**Thứ tự thư mục rất quan trọng.** Một tên lệnh không chứng thực vị trí hoặc nguồn gốc chương trình. Với những lệnh quản trị hay thao tác dữ liệu nhạy cảm, `PATH` chứa thư mục không tin cậy phía trước có thể tạo rủi ro **command hijacking**.

Trong Bash:

```bash
command -v git
type -a git
git --version
```

`type -a` là builtin Bash; có thể hiển thị alias, function, builtin hoặc những vị trí executable khả dụng. Một shell có thể ghi nhớ kết quả tìm lệnh bằng bảng hash; `hash -r` trong Bash có thể làm mới cache khi bạn có lý do kiểm tra lookup sau khi `PATH` thay đổi. Nhưng **không dùng việc làm mới cache để che một `PATH` sai hoặc không đáng tin cậy**.

## 30. `PATH` của Bash và đường tìm lệnh của PowerShell không hoàn toàn giống nhau

Trong PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

PowerShell có thể tìm alias, function, cmdlet, script hoặc ứng dụng ngoài theo quy tắc **command precedence** của engine; không phải mọi kết quả đều đến từ một thư mục trong `PATH`.

So sánh:

| Mục tiêu | Bash | PowerShell |
| --- | --- | --- |
| Tìm lệnh được chọn | `command -v tool` | `Get-Command tool` |
| Xem nhiều ứng viên | `type -a tool` | `Get-Command tool -All` |
| Xem environment `PATH` | `printf '%s\n' "$PATH"` | `$env:PATH` |
| Kiểm tra phiên bản | `tool --version` nếu tool hỗ trợ | `tool --version` hoặc thông tin module/cmdlet |
| Gọi tệp trong CWD | `./tool` | `.\tool.exe` hoặc đường dẫn thích hợp |

Trong cả hai shell, thư mục làm việc hiện tại **không nên được coi là tự động nằm trong `PATH`**. Cách gọi `./script.sh` hoặc `.\script.ps1` có ý nghĩa riêng, khác việc gõ tên trần.

Không mặc định một function PowerShell là executable được hệ điều hành tìm bằng `PATH`; khi code chuyển sang một process khác, function có thể không tồn tại.

## 31. `LANG`, `LC_*`, timezone và encoding cũng là một phần môi trường

Cùng user nhưng process khác nhau có thể có locale khác nhau:

```bash
printf 'LANG=<%s>\n' "${LANG-unset}"
printf 'LC_ALL=<%s>\n' "${LC_ALL-unset}"
printf 'TZ=<%s>\n' "${TZ-unset}"
```

Các biến như `LANG`, `LC_CTYPE`, `LC_COLLATE`, `LC_ALL` và `TZ` có thể ảnh hưởng:

- Cách công cụ phân loại chữ cái, số và khoảng trắng.
- Thứ tự sắp xếp chuỗi hoặc tên tệp.
- Chuyển đổi ký tự và thông báo lỗi có bản địa hóa.
- Định dạng ngày giờ và cách tính lịch theo timezone.
- Việc một script dùng regex, glob hay xử lý Unicode cho kết quả khác.

`LC_ALL` trên nhiều hệ Unix có độ ưu tiên cao đối với các danh mục locale; giá trị khả dụng còn phụ thuộc locale thực sự được cài trên máy.

Một công cụ xử lý dữ liệu máy đọc được nên định nghĩa **encoding/schema cụ thể** thay vì mặc định locale terminal của người gọi. Không thay `LC_ALL=C` toàn bộ hệ thống chỉ để sửa một lệnh sắp xếp; nếu cần, đặt locale cho **chính lời gọi** và kiểm tra tương thích Unicode.

PowerShell trên Windows/Linux/macOS có các cơ chế encoding, culture và console host riêng. Khác biệt output UTF-8 không tự chứng minh tài khoản đã đổi quyền.

## 32. CWD và đường dẫn tương đối thường bị nhầm với startup configuration

Giả sử script đọc:

```bash
config='./config/report.json'
```

Nó thường tính `./config/report.json` từ **current working directory** của process, không mặc định từ thư mục chứa script.

Ví dụ:

```bash
cd /tmp
bash /opt/app/report.sh
```

Nếu trong `report.sh` có đường dẫn `./config/report.json` mà code không đổi CWD, chương trình tìm ở `/tmp/config/report.json`.

Trong Bash:

```bash
printf 'CWD: %s\n' "$PWD"
pwd -P
printf 'Script path: %s\n' "${BASH_SOURCE[0]}"
```

Trong PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` thường có ý nghĩa khi chạy từ một file script/module; trong console tương tác nó có thể rỗng. `BASH_SOURCE` là tính năng Bash, không portable sang mọi `/bin/sh`.

CWD là trạng thái process riêng, dù thường được phản ánh bởi `PWD`; nó có thể khác giữa IDE Run, cron, SSH, terminal và service mà không liên quan đến shell profile.

## 33. Cùng tài khoản nhưng quyền, ulimit và terminal cũng khác nhau

Đừng thu hẹp mọi khác biệt thành environment variable. Process có cùng danh tính đăng nhập còn có thể khác:

- **UID hiệu lực, nhóm, capabilities hoặc Windows access token**.
- **Resource limits** như số file descriptor tối đa, số process, giới hạn bộ nhớ.
- **Umask** ảnh hưởng quyền mặc định cho tệp/thư mục mới tạo trên Unix.
- **Controlling terminal** hoặc stdin/out/err là TTY, pipe hay tệp.
- **Namespace/container**, mount, chroot, working directory và môi trường mạng.

Ví dụ Bash:

```bash
id
umask
ulimit -n
if [[ -t 0 ]]; then
    printf 'stdin là TTY\n'
else
    printf 'stdin không phải TTY\n'
fi
```

Các phép kiểm tra này nên chạy **bên trong tác vụ thực đang lỗi**. Kết quả trong terminal cá nhân không tự đại diện cho process của cron hay service.

Nếu một script cần quyền truy cập tệp hoặc cổng mạng, đừng chỉ nhìn biến `USER`. Hãy kiểm tra **kết quả thao tác thật**, vì một process có thể có hạn chế từ ACL, SELinux/AppArmor, container, service sandbox hoặc chính sách hệ thống.

## 34. Startup script không nên gây tác dụng phụ với shell không tương tác

Một `.bashrc`/profile được dùng rộng rãi không nên tự:

- Hỏi mật khẩu, nhập xác nhận hoặc chờ `read` khi không có terminal.
- In banner, bảng màu, lời chào vào **stdout** của lệnh máy đọc được.
- Gọi mạng, cập nhật package hoặc cài phần mềm ở mỗi lần shell khởi động.
- Tự động `cd` sang một thư mục mà không xét runner/ứng dụng gọi.
- Tự sửa `PATH` bằng thư mục không tin cậy hoặc vô tình thêm nhiều lần cùng thư mục.
- Bật các shell options/traps làm hỏng hành vi của script nhận cấu hình.

Trong một tệp `~/.bashrc` của Bash, nếu muốn phần **tương tác** chỉ chạy khi shell thực sự interactive, một mẫu thông dụng là:

```bash
# Ví dụ một đoạn trong ~/.bashrc; đừng tự thêm vào máy nếu chưa xét thiết kế:
case $- in
    *i*) ;;
    *) return ;;
esac

# Các thao tác chỉ dành cho terminal tương tác:
alias ll='ls -l'
```

`return` ở đây hợp lý vì `.bashrc` là tệp được **source** theo cơ chế startup Bash. Không chép nguyên `return` lên mức cao nhất của một script được thực thi trực tiếp rồi mong nó luôn hoạt động.

Đặt biến cần cho **script không tương tác** phía sau guard interactive sẽ khiến script không nhận biến. Vì vậy nên tách cấu hình dùng cho ứng dụng/runner khỏi cấu hình prompt, alias và giao diện người dùng.

## 35. Chẩn đoán bên trong chính tiến trình gặp lỗi

Khi một tác vụ cron hoặc CI không tìm thấy `git`, việc mở terminal cá nhân và gõ `git --version` **không giải quyết câu hỏi về environment của tác vụ**.

Một hàm chẩn đoán nhỏ dành cho Bash:

```bash
#!/usr/bin/env bash

report_context() {
    printf 'Bash version: <%s>\n' "${BASH_VERSION-unknown}" >&2
    printf 'Interactive: ' >&2
    case $- in
        *i*) printf 'yes\n' >&2 ;;
        *)   printf 'no\n' >&2 ;;
    esac

    if shopt -q login_shell; then
        printf 'Login shell: yes\n' >&2
    else
        printf 'Login shell: no\n' >&2
    fi

    printf 'CWD: <%s>\n' "$PWD" >&2
    printf 'HOME set: <%s>\n' "${HOME+yes}" >&2

    if command -v git >/dev/null 2>&1; then
        printf 'Git resolved: <%s>\n' "$(command -v git)" >&2
    else
        printf 'Git resolved: <not found>\n' >&2
    fi
}

report_context
```

Đây là chẩn đoán **không yêu cầu quyền cao** và tập trung vào nguyên nhân cụ thể. Vì output được gửi lên stderr, nó không phá dữ liệu CSV/JSON dự kiến đi qua stdout.

Trong môi trường sản xuất, **không in toàn bộ environment bằng `env`/`printenv` vào log**: có thể làm lộ token, khóa truy cập, địa chỉ nội bộ hoặc dữ liệu nhạy cảm. Ngay cả CWD và đường dẫn executable cũng có thể chứa thông tin nội bộ; hãy giảm mức chi tiết hoặc che bớt trước khi xuất log.

## 36. Thử nghiệm Bash có kiểm soát để tách ảnh hưởng startup

Khi cần phân biệt một lỗi do **kế thừa environment** hay **startup files**, bạn có thể tạo một phiên thử với environment tối thiểu:

```bash
env -i HOME="$HOME" PATH=/usr/bin:/bin \
    bash --noprofile --norc -c \
    'printf "PATH=<%s>\n" "$PATH"; command -v bash'
```

Ý nghĩa:

- `env -i` khởi chạy một lệnh với environment được dọn trống trước khi thêm những biến được liệt kê.
- `HOME` được truyền tường minh cho mục đích thử.
- `PATH` được đặt thành danh sách thư mục dự kiến tồn tại trên nhiều Unix; **không bảo đảm đúng trên mọi hệ**.
- `bash --noprofile --norc -c` chạy lệnh Bash không tương tác và không nạp các tệp profile/rc theo hai tùy chọn ấy.
- Vì environment ban đầu được làm sạch, `BASH_ENV` không được kế thừa trong ví dụ này.

**Không dùng `env -i` vô điều kiện cho công việc production.** Nhiều ứng dụng cần locale, certificate paths, proxy settings, credentials, các biến do scheduler cung cấp hoặc những giá trị runtime khác.

Trong một terminal thử nghiệm có kiểm soát, có thể so sánh:

```bash
bash -c 'printf "noninteractive flags=%s\n" "$-"'
bash -lc 'printf "login flags=%s\n" "$-"'
```

`bash -lc` có thể thực thi profile do tài khoản cấu hình và sinh tác dụng phụ, nên chỉ thử khi bạn biết các startup files đáng tin cậy. Không thử bằng cách chỉnh tệp khởi động toàn hệ thống hoặc xóa environment của phiên đang làm việc.

## 37. Bộ kiểm tra tương ứng trong PowerShell

Trong đúng PowerShell host hoặc tác vụ bị lỗi:

```powershell
Write-Output "PSVersion: $($PSVersionTable.PSVersion)"
Write-Output "PSEdition: $($PSVersionTable.PSEdition)"
Write-Output "Host: $($Host.Name)"
Write-Output "CWD: $(Get-Location)"

Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

Write-Output "CurrentHostProfile: $PROFILE"
Write-Output "ProfileExists: $(Test-Path -LiteralPath $PROFILE)"
```

Nếu module không tìm thấy, kiểm tra thêm:

```powershell
Get-Module -Name MyModule
Get-Module -ListAvailable -Name MyModule
Get-Command -Name My-Command -ErrorAction SilentlyContinue
```

`MyModule` và `My-Command` là tên minh họa; thay bằng tên module/cmdlet thật. Nếu profile đã nạp module trong phiên tương tác nhưng tác vụ dùng `pwsh -NoProfile`, chênh lệch có thể được giải thích mà không cần đổi tài khoản.

Không log mọi biến `Env:` hoặc toàn bộ profile khi không cần; profile có thể chứa đường dẫn riêng, cấu hình nội bộ hoặc thậm chí bí mật được lưu sai cách.

## 38. Case study: Python chạy qua SSH nhưng cron báo thiếu module

**Bối cảnh:** trong terminal SSH, người dùng kích hoạt virtual environment và chạy:

```bash
python3 /srv/reporting/run.py
```

thành công. Nhưng cron cùng tài khoản báo `ModuleNotFoundError` hoặc không tìm thấy interpreter. Nguyên nhân có thể:

- Terminal SSH đã kích hoạt virtual environment; cron chưa.
- `PATH` khác nên `python3` trỏ tới executable khác.
- CWD khác khiến ứng dụng không tìm thấy `./config.json`.
- Cron không nhận các biến môi trường do profile đăng nhập thiết lập.

**Giải pháp giảm phụ thuộc profile:** chỉ định interpreter và đường dẫn rõ trong một wrapper POSIX nhỏ:

```sh
#!/bin/sh
set -eu

cd /srv/reporting
exec /srv/reporting/.venv/bin/python /srv/reporting/run.py
```

Đây là **mẫu để điều chỉnh theo đường dẫn thật**, không phải lời khuyên chạy trên máy không có thư mục ấy. Nếu ứng dụng cần biến như `REPORT_MODE`, hãy khai báo/chuyển vào trong chính tác vụ hoặc qua tệp config đã được quản lý.

Wrapper này giải quyết **việc chọn đúng interpreter và CWD**, nhưng không tự đảm bảo dependency đã được cài, quyền file hợp lệ hay secret có mặt. Vẫn phải kiểm tra mã thoát và log trong môi trường cron.

## 39. Case study: IDE terminal thấy lệnh nhưng nút Run không thấy

**Bối cảnh:** mở terminal tích hợp IDE:

```bash
command -v mytool
```

trả đường dẫn `/home/alice/.local/bin/mytool`. Nhưng khi bấm nút Run, IDE báo không tìm thấy `mytool`.

Phân tích:

1. Terminal tích hợp có thể chạy Bash tương tác đã nạp `~/.bashrc`.
2. Run configuration có thể gọi executable trực tiếp với environment do **process IDE** cung cấp.
3. Process IDE có thể được mở trước khi bạn chỉnh `PATH`.
4. CWD của Run configuration có thể khác CWD terminal.

Hướng sửa:

- Xác minh executable và phiên bản thật của `mytool`.
- Cấu hình đúng **interpreter/command path** trong Run/Debug hoặc task config.
- Khai báo `PATH`/environment ở đúng nơi runner hỗ trợ, không chỉ sửa alias Bash.
- Chạy lại bằng cùng cấu hình để xác nhận **CWD, stdin/stdout/stderr và mã thoát**.

Nếu terminal PowerShell nhận `mytool` vì một function được định nghĩa trong `$PROFILE`, nút Run gọi executable ngoài sẽ **không thấy function đó**. Lúc này cần chuyển logic vào script/module rõ ràng, không tìm cách nhét function vào `PATH`.

## 40. Case study: PowerShell profile và `-NoProfile`

**Bối cảnh:** trong terminal thường, bạn dùng một command được định nghĩa trong profile:

```powershell
function Show-ProjectStatus {
    Write-Output 'Project status: ready'
}

Show-ProjectStatus
```

Function này tồn tại **trong phiên hiện tại**. Nếu phiên `pwsh -NoProfile` mới không nạp profile định nghĩa function, lời gọi `Show-ProjectStatus` ở phiên ấy sẽ không tồn tại.

Thiết kế ổn định hơn là lưu logic trong **module hoặc script riêng** do tác vụ nhập tường minh:

```powershell
# Ví dụ khi đã có module được triển khai đáng tin cậy:
Import-Module -Name MyProject.Tools -ErrorAction Stop
Show-ProjectStatus
```

`MyProject.Tools` là tên giả định để trình bày cách tách logic; ứng dụng thật cần cung cấp module, kiểm tra nguồn gốc, phiên bản và `PSModulePath`. Không nên giải quyết bằng cách yêu cầu **mọi bước CI tự chạy profile người dùng**.

`-NoProfile` không phải một công cụ bảo vệ tuyệt đối: việc import module không tin cậy vẫn có thể thực thi code. Nó chỉ giảm một nguồn phụ thuộc ẩn, không thay thế kiểm soát code được chạy.

## 41. Case study: SSH remote command làm hỏng stdout của công cụ

Giả sử một công cụ từ xa dự kiến xuất đúng JSON:

```bash
ssh user@example-host '/opt/app/bin/status'
```

Nếu một startup file được nạp trong hoàn cảnh này và **in banner vào stdout**, kết quả có thể thành:

```text
Welcome back!
{"ok":true}
```

Đây **không còn là một tài liệu JSON hợp lệ** nếu bên nhận mong đúng một JSON object. Những công cụ dùng giao thức qua stdout hoặc binary stream như công cụ truyền tệp cũng có thể bị ảnh hưởng bởi output startup không mong muốn.

Quy tắc thiết kế:

- Chỉ in lời chào/prompt trong **phiên thật sự tương tác**, tốt nhất qua cơ chế UI phù hợp.
- Tránh output không cần thiết trong các startup scripts có thể được dùng khi chạy từ xa.
- Giữ stdout của lệnh được gọi **theo hợp đồng dữ liệu**, stderr cho lỗi/chẩn đoán.
- Trong script gọi từ xa, kiểm tra **exit status và tính hợp lệ của dữ liệu**, không chỉ xem có xuất hiện chuỗi `ok`.

Không nên tùy tiện thêm `bash -lc` để “bật profile” cho mọi SSH command. Cách này có thể làm tăng output thừa và phụ thuộc môi trường; ưu tiên cấu hình rõ ở chính script/ứng dụng được gọi.

## 42. Bảo mật startup configuration và environment

Startup file có thể là một nguồn **thực thi mã trước lệnh chính**. Môi trường có thể chọn **chương trình nào sẽ được chạy**. Vì vậy khác biệt môi trường không chỉ gây lỗi tiện ích mà còn liên quan trực tiếp đến an toàn:

| Nguồn rủi ro | Điều có thể xảy ra | Nguyên tắc kiểm soát |
| --- | --- | --- |
| `PATH` chứa thư mục ghi được bởi bên không tin cậy | Chọn nhầm executable trùng tên | Chọn đường dẫn kiểm chứng, giới hạn `PATH`, quyền thư mục |
| `BASH_ENV` trỏ tới tệp do người khác thay đổi | Code chạy trước script non-interactive | Không kế thừa bừa bãi, kiểm soát file và nguồn environment |
| `.bashrc`/PowerShell profile bị chỉnh sửa | Alias/function/module hoặc lệnh ngoài chạy khi khởi động | Bảo vệ quyền file, review thay đổi |
| Biến điều khiển thư viện/tool | Có thể nạp mã hoặc config không dự kiến | Chỉ chấp nhận biến được cho phép, dùng môi trường sạch theo nhu cầu |
| Script source tệp cấu hình không tin cậy | Dữ liệu trở thành mã thực thi | Parse bằng định dạng dữ liệu/schema, không `source` tùy ý |
| Dump environment ra log CI | Lộ token, khóa, thông tin nội bộ | Log theo danh sách khóa cho phép, che bí mật |
| Startup file tự đổi CWD hoặc shell options | Script hành xử khác ngoài ý định | Tách cấu hình tương tác khỏi yêu cầu ứng dụng |
| Chạy tool dưới quyền cao với environment người dùng | Rủi ro chọn mã ngoài ý định hoặc hành vi sai | Cấu hình `sudo`/service theo nguyên tắc đặc quyền tối thiểu |

Một số biến như `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS` hoặc `PSModulePath` (tùy runtime) có thể thay đổi đường nạp thư viện/module. **Đừng chỉ kiểm tra `PATH` rồi kết luận môi trường đã an toàn**.

Không đưa bí mật trực tiếp vào đoạn `printf '%s\n' "$API_TOKEN"` để “xem thử đã có biến chưa”. Khi cần kiểm tra sự hiện diện, có thể chỉ hiển thị một nhãn **present/missing**, không hiển thị giá trị:

```bash
if [[ -n ${API_TOKEN-} ]]; then
    printf 'API_TOKEN=present\n' >&2
else
    printf 'API_TOKEN=missing-or-empty\n' >&2
fi
```

Điều kiện này cố ý gộp **unset** và **empty**; nếu cần phân biệt, dùng `${API_TOKEN+x}` và kiểm tra độ dài riêng nhưng vẫn **không in nội dung secret**.

## 43. Thiết kế script có môi trường xác định được

Một script đáng tin cậy **không cần giả định người dùng đã tùy chỉnh terminal giống tác giả**.

Quy trình gợi ý:

1. **Nêu interpreter bắt buộc:** POSIX `sh`, Bash phiên bản tối thiểu, PowerShell 7+ hay Python cụ thể.
2. **Chọn đường dẫn executable đáng tin cậy:** đặc biệt trong thao tác có quyền cao hoặc chịu ảnh hưởng `PATH` không tin cậy.
3. **Công bố biến environment được hỗ trợ:** tên, kiểu, mặc định, ý nghĩa chuỗi rỗng và nguồn ghi đè.
4. **Tách cấu hình dữ liệu khỏi startup shell:** nạp JSON/TOML/INI bằng parser thích hợp, không source file chỉ để đọc dữ liệu.
5. **Thiết lập CWD/đường dẫn rõ:** đừng lệ thuộc vào nơi terminal tình cờ mở.
6. **Không yêu cầu alias/function trong `.bashrc`:** chuyển logic sang script/module được import có chủ đích.
7. **Dùng quote và danh sách đối số:** không ghép chuỗi lệnh rồi `eval` hoặc `Invoke-Expression` với dữ liệu đầu vào.
8. **Giữ stdout/stderr và mã thoát nhất quán:** stdout là dữ liệu, stderr là chẩn đoán, lỗi phải có mã khác `0` khi hợp đồng quy định.
9. **Kiểm tra cả runtime tương tác và không tương tác:** đặc biệt trong CI, cron, service và SSH.
10. **Đặt quyền tối thiểu, bảo vệ secret và xác minh file cấu hình** trước khi chạy thay đổi thực tế.

Ví dụ Bash dùng interpreter và CWD cụ thể:

```bash
#!/usr/bin/env bash
set -u

config_dir=${CONFIG_DIR:-/etc/myapp}

if [[ ! -d $config_dir ]]; then
    printf 'ERROR: thiếu thư mục config: %s\n' "$config_dir" >&2
    exit 2
fi

printf 'Config directory: <%s>\n' "$config_dir"
```

Đây là ví dụ **kiểm tra thư mục**, không phải mẫu nạp config đầy đủ. Nó đã xác định rõ biến đầu vào và mặc định thay vì giả định shell login đã thiết lập `CONFIG_DIR`.

Trong ứng dụng thực, nếu chuỗi rỗng là lỗi, nên dùng `${CONFIG_DIR-/etc/myapp}` thay `:-` và xử lý rỗng riêng, không để mặc định che sai cấu hình.

## 44. Bảng phân biệt triệu chứng và nguyên nhân

| Triệu chứng | Điều nên kiểm tra đầu tiên | Tránh kết luận vội |
| --- | --- | --- |
| Lệnh có trong terminal, thiếu trong cron | `PATH` và interpreter của cron | “Cron đang dùng tài khoản khác” |
| Function có ở shell, script không thấy | Alias/function nằm trong interactive rc hay không | “Cứ source `.bashrc` là đúng” |
| SSH tương tác đúng, remote command sai | Login/interactive flags, PTY, remote shell, biến được truyền | “SSH luôn đọc profile giống nhau” |
| `sudo` không tìm thấy tool | `secure_path`, `env_reset`, quyền và user đích | “Phải giữ toàn bộ environment với `-E`” |
| Service không nhận biến mới | Service unit/manager environment, thời điểm restart | “Sửa `.profile` sẽ cập nhật service” |
| PowerShell profile có hàm, CI thiếu | `-NoProfile`, host và module import | “PowerShell trên mọi máy là cùng runtime” |
| Đã sửa `PATH` nhưng IDE vẫn dùng bản cũ | Parent IDE có environment snapshot cũ | “Mở tab terminal mới là đủ” |
| Script đọc nhầm config | CWD và cách hiểu đường dẫn tương đối | “File config đã bị xóa” |
| Kết quả sort/regex khác máy | Locale, encoding, phiên bản công cụ | “Tài khoản bị đổi quyền” |
| Lệnh chạy ra sai executable | Alias/function, `PATH` thứ tự, cache tìm lệnh | “Tên chương trình là đủ để xác định binary” |
| Script in banner làm lỗi JSON | Startup file ghi stdout trong noninteractive context | “Ứng dụng đã xuất sai JSON” |
| Chỉ lỗi khi chạy trong container | Image, runtime, UID, `WORKDIR`, `ENV`, shell sẵn có | “Container dùng tất cả cấu hình host” |

Đây là **bảng giả thuyết ưu tiên kiểm tra**, không phải bảng chẩn đoán tuyệt đối. Một triệu chứng có thể do nhiều nguyên nhân cùng lúc; cần đối chiếu **thông tin từ đúng tiến trình lỗi**.

## 45. Bài thực hành tổng hợp có kiểm soát

### Thử khác biệt giữa biến shell và environment

Trong một terminal Bash:

```bash
LOCAL_ONLY='alpha'
export EXPORTED='beta'

bash --noprofile --norc -c \
    'printf "LOCAL_ONLY=<%s>, EXPORTED=<%s>\n" "${LOCAL_ONLY-unset}" "${EXPORTED-unset}"'
```

Giải thích vì sao process con thường thấy `EXPORTED` nhưng không thấy `LOCAL_ONLY`. Sau đó đổi `EXPORTED` trong child và chứng minh shell cha vẫn giữ giá trị cũ.

### Thử shell không đọc profile

So sánh thông tin phiên Bash:

```bash
bash --noprofile --norc -c 'printf "flags=%s\n" "$-"'
bash -lc 'printf "flags=%s\n" "$-"'
```

Chỉ thử `bash -lc` trên **tài khoản và startup files đáng tin cậy**, vì login profile có thể thực thi mã. Quan sát sự khác biệt, nhưng đừng chỉnh sửa cấu hình hệ thống để ép ra một kết quả đã dự đoán.

### Thử PowerShell có/không có profile

Trong PowerShell đã cài `pwsh`:

```powershell
$PROFILE
Get-Command -Name git -ErrorAction SilentlyContinue

pwsh -NoProfile -Command '$PROFILE; Get-Command git -ErrorAction SilentlyContinue'
```

Nếu hai kết quả giống nhau, điều đó cũng hợp lý: có thể profile không thay đổi cách tìm `git`, hoặc cả hai kế thừa `PATH` phù hợp. Bài tập nhằm **giải thích quan sát**, không phải bảo đảm luôn có khác biệt.

## 46. Bài tập và câu hỏi thực hành

**Bài 1 — Phân biệt tài khoản và environment.** Một process chạy cùng UID với process khác nhưng có `PATH` khác. Điều này có mâu thuẫn với mô hình Unix không? Hãy giải thích cơ chế kế thừa environment.

**Bài 2 — Thứ gì không phải environment?** Phân loại `PATH`, `HOME`, alias `ll`, Bash function `build`, CWD, UID hiệu lực và umask. Mục nào là environment variable, mục nào là trạng thái shell hoặc process?

**Bài 3 — Shell variable và export.** Đặt `LOCAL_ONLY=one` và `export SHARED=two`. Chạy `bash -c` in hai biến bằng `${var-unset}`. Giải thích kết quả.

**Bài 4 — Process đã chạy không tự cập nhật.** Đặt một biến ở process cha, mở process con rồi thay biến ở cha. Vì sao child đang chạy không nhất thiết thấy giá trị mới? Tạo một lời gọi con **mới** và so sánh.

**Bài 5 — Hai trục Bash.** Giải thích sự khác biệt giữa login và interactive. Phân loại `bash -c '...'`, `bash -lc '...'` và `bash -ic '...'` theo hai thuộc tính.

**Bài 6 — Phân biệt mode bằng chứng.** Dùng `case $-` và `shopt -q login_shell` trong Bash để in hai trạng thái. Tại sao `$SHELL` không chứng minh interpreter đang thực thi?

**Bài 7 — Tệp Bash login.** Nếu có cả `~/.bash_profile` và `~/.profile`, Bash login thường chọn tệp nào của người dùng? Có tự đọc cả hai không?

**Bài 8 — `.bashrc` trong login shell.** Một interactive login Bash không có alias `ll` dù interactive non-login Bash có. Nêu một cấu hình hợp lý có thể giải thích. Tại sao không nên kết luận Bash luôn đọc `.bashrc` khi login?

**Bài 9 — Noninteractive Bash.** Vì sao `bash ./job.sh` thường không tự có các alias chỉ khai báo trong `~/.bashrc`? `BASH_ENV` có thể thay đổi tình hình trong trường hợp nào và tạo rủi ro gì?

**Bài 10 — Bash-as-sh.** Một script `#!/bin/sh` có `[[ -f "$file" ]]` chạy được trên một máy nhưng lỗi trên máy dùng Dash. Chọn hai hướng sửa khác nhau và giải thích tính di động.

**Bài 11 — Source vs execute.** Dùng một tệp thử đặt biến `APP_MODE`, so sánh `source ./setup.sh` và `bash ./setup.sh`. Trường hợp nào sửa được biến của shell gọi?

**Bài 12 — Zsh và macOS.** Phân biệt mục đích `.zshenv`, `.zprofile` và `.zshrc`. Vì sao không nên đặt lời nhắc tương tác hoặc gọi mạng tốn thời gian trong `.zshenv`?

**Bài 13 — PAM và tệp dữ liệu.** Vì sao không được coi `/etc/environment` trên mọi Linux như tệp Bash thông thường rồi source vào shell? Nêu những thành phần khác có thể tạo environment của phiên.

**Bài 14 — SSH.** So sánh `ssh user@host` và `ssh user@host 'command'`. Liệt kê những gì cần xác minh trước khi kết luận cùng login profile đã được nạp.

**Bài 15 — SSH và stdout.** Một lệnh remote cần trả đúng một JSON object nhưng startup script in `Welcome` ra stdout. Hãy đề xuất điều kiện ngăn output tương tác và cách kiểm tra kết quả máy đọc được.

**Bài 16 — sudo/su.** Tại sao `sudo -i` có thể cho `PATH` khác `sudo command` và terminal user? Nêu vai trò có thể có của `env_reset`/`secure_path` mà không dùng quyền cao để thử trên máy không thuộc quyền quản lý.

**Bài 17 — Cron.** Viết một wrapper gọi đúng interpreter Python trong virtual environment, chủ động chọn CWD và trả mã thoát cho scheduler. Giải thích vì sao không nên phụ thuộc `source ~/.bashrc`.

**Bài 18 — systemd.** So sánh `User=`, `WorkingDirectory=`, `Environment=` và `ExecStart=`. Vì sao một service có `User=appuser` không có nghĩa đã nạp profile của appuser?

**Bài 19 — CI variables.** Một job export `MY_MODE=debug` trong một step nhưng step sau không thấy biến. Đưa ra hai khả năng: process state không được giữ và runner dùng cơ chế truyền biến riêng giữa steps.

**Bài 20 — Container.** Một image có `WORKDIR=/app` và `ENV APP_MODE=production`. Vì sao container không tự nhận alias hoặc biến của Bash profile trên host, dù UID bên trong trùng UID chủ máy?

**Bài 21 — Terminal IDE vs Run.** Terminal IDE tìm thấy `mytool` nhưng nút Run báo thiếu. Viết danh sách thông tin cần đo **ngay trong Run configuration** thay vì terminal.

**Bài 22 — PowerShell profile.** Liệt kê bốn phạm vi `$PROFILE` và ý nghĩa. `-NoProfile` tác động vào startup files hay xóa sạch environment đã kế thừa?

**Bài 23 — Windows environment.** Phân biệt thay `$env:DEMO_MODE` trong process hiện tại với đặt biến ở target `User`/`Machine` trên Windows. Vì sao IDE đang mở có thể tiếp tục sử dụng giá trị cũ?

**Bài 24 — PowerShell module.** Trong phiên thường, `Get-Command My-Command` thành công nhưng `pwsh -NoProfile` không thấy. Phân biệt function trong profile, module autoload và `PSModulePath`.

**Bài 25 — `PATH` và bảo mật.** Nếu thư mục ghi được của người dùng khác nằm đầu `PATH` của process có quyền cao, nguy cơ là gì? Đề xuất cách xác minh executable thay vì chỉ tin tên lệnh.

**Bài 26 — Locale.** Hai tiến trình cùng account có `LANG` hoặc `LC_ALL` khác nhau. Nêu ba hành vi có thể bị ảnh hưởng liên quan sắp xếp, ký tự và dữ liệu văn bản.

**Bài 27 — CWD.** Vì sao script ở `/opt/app/script.sh` đọc `./config.json` có thể tìm sai khi được gọi từ `/tmp`? Đưa ra hai chính sách đường dẫn thay thế rõ ràng.

**Bài 28 — Quyền không phải biến môi trường.** Hai process Windows cùng `USERNAME` nhưng một process được UAC nâng quyền. Vì sao không suy luận chúng có quyền giống nhau?

**Bài 29 — Chẩn đoán an toàn.** Viết một `report_context` chỉ hiển thị shell mode, CWD và vị trí `git`, không in token hoặc toàn bộ `env`. Thử từ hai cách khởi chạy và giải thích mọi khác biệt quan sát được.

**Bài 30 — Kịch bản tổng hợp.** Thiết kế một ứng dụng dòng lệnh chạy được trong terminal, SSH remote command, cron và CI: nêu interpreter, tệp config, CWD, environment được hỗ trợ, cách chọn executable, stdout/stderr, exit status và ma trận thử nghiệm. Yêu cầu ứng dụng **không phụ thuộc alias/profile cá nhân**.

## 47. Ghi nhớ

- **Cùng tài khoản không đồng nghĩa cùng environment.** Mỗi process nhận môi trường qua chuỗi khởi chạy cụ thể và có thể chỉnh bản sao riêng.
- **Danh tính, quyền, biến môi trường, shell state và CWD là những khái niệm khác nhau**. Một triệu chứng “không tìm thấy lệnh” không tự chứng minh tài khoản đã đổi.
- **Bash login và interactive là hai thuộc tính độc lập**. Login startup và `.bashrc` có quy tắc riêng; noninteractive Bash có thể chịu tác động của `BASH_ENV`.
- **`~/.bash_profile`, `~/.bash_login` và `~/.profile` không tự được đọc cả ba**; Bash login chọn tệp người dùng đầu tiên phù hợp trong thứ tự ưu tiên.
- **`source` thực thi mã trong shell hiện tại**, còn chạy `bash script.sh` tạo process con; `export` ảnh hưởng environment của các child sau đó, không cập nhật process đã chạy.
- **Bash, POSIX `sh` và Zsh có startup files và ngữ nghĩa khác nhau**. Đừng giả định `.bashrc` dùng được cho mọi shell trên macOS/Unix.
- **SSH, sudo, cron, systemd, CI, container, IDE và WSL là những nguồn khởi chạy khác nhau**, có thể chọn interpreter, environment, CWD và quyền độc lập với terminal cá nhân.
- **PowerShell có profile theo user/host**; `pwsh -NoProfile` bỏ profile nhưng không tự xóa mọi biến được kế thừa. Windows PowerShell 5.1 và PowerShell 7+ không phải cùng runtime.
- **`PATH`, `PSModulePath`, locale và đường dẫn tương đối** là nguyên nhân thường gặp khiến cùng tên lệnh và cùng source code cho kết quả khác.
- **Profile và `BASH_ENV` là mã có thể thực thi**. Không nạp tệp không tin cậy, không đưa thư mục ngoài ý muốn lên đầu `PATH`, không in bí mật vào log.
- **Đo trong process thật đang lỗi**, không suy ra từ một terminal khác. Dùng chẩn đoán có chọn lọc để giữ an toàn dữ liệu.
- **Script tự động hóa nên khai báo dependency, interpreter, CWD, environment và mã thoát rõ ràng**; không phụ thuộc alias, prompt hoặc tệp startup dành cho người dùng tương tác.

Hiểu **vì sao cùng một tài khoản có thể nhận môi trường khác nhau** giúp bạn phân biệt lỗi môi trường với lỗi quyền, chọn đúng tệp cấu hình cần kiểm tra và làm cho workflow Bash–PowerShell hoạt động có thể dự đoán giữa terminal, SSH, IDE, cron, service, CI và container. Mục tiêu cuối cùng không phải làm mọi phiên của một tài khoản giống hệt nhau, mà là **biết mỗi tiến trình cần gì và cung cấp chính xác, an toàn những gì nó cần**.
