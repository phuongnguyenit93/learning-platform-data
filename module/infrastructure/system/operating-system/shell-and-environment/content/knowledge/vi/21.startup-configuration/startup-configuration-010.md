# Khởi động với cấu hình tối thiểu để chẩn đoán

Một lệnh chạy tốt trong CI nhưng lỗi ở terminal cá nhân; một script chỉ hỏng khi SSH vào máy chủ; hoặc PowerShell báo tìm thấy một hàm trùng tên chương trình ngoài. Những triệu chứng như vậy không nhất thiết xuất phát từ logic của lệnh. Nguyên nhân có thể nằm ở **cấu hình khởi động của shell**, biến môi trường kế thừa, alias/function, thứ tự `PATH`, module tự nạp, profile hoặc các đặc điểm của terminal.

Một phương pháp chẩn đoán có tính kiểm chứng là mở **một shell mới với cấu hình tối thiểu**, chạy lại phép thử nhỏ, rồi so sánh với phiên thông thường. Đối với Bash, `--noprofile` và `--norc` giúp bỏ qua những nhóm startup files nhất định. Đối với PowerShell, `-NoProfile` bỏ qua profile scripts. Nhưng **bỏ qua startup file không đồng nghĩa môi trường đã sạch**: process mới vẫn có thể kế thừa `PATH`, `HOME`, biến proxy, các tùy chọn đặc biệt hoặc trạng thái của hệ điều hành.

Bài **“Khởi động với cấu hình tối thiểu để chẩn đoán”** thuộc chương **Cấu hình khởi động**, trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Mục tiêu của module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; biết phân biệt Bash với PowerShell để tự động hóa **an toàn, dễ kiểm tra**. Bài này tập trung vào cách **cô lập nguồn gây lỗi** thay vì xóa cấu hình hoặc thử thay đổi ngẫu nhiên.

> **Phạm vi:** Ví dụ Bash ưu tiên Linux/Unix-like và giải thích thêm macOS, WSL, SSH, CI. Ví dụ PowerShell phân biệt `pwsh` và Windows PowerShell. `SPECIAL_NOTE` của bài không đặt thêm ràng buộc. Không chạy lệnh xóa profile, sửa registry, thay `PATH` toàn hệ thống hay tắt các cơ chế bảo vệ để “làm sạch” môi trường. Các phép thử dùng process con, kết quả quan sát và backup an toàn.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt **login shell**, **interactive shell** và **non-interactive shell** của Bash.
- Xác định những startup files Bash có thể đọc theo chế độ chạy: `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc` và `BASH_ENV`.
- Sử dụng `bash --noprofile --norc`, `bash -i`, `bash -c` và `--rcfile` đúng mục đích.
- Giải thích vì sao `--noprofile --norc` không đảm bảo loại bỏ **environment được kế thừa**.
- Tạo một phép thử với `env -i` và tập biến tối thiểu được khai báo rõ.
- Chẩn đoán `PATH`, command lookup, alias, function, shell option, locale và terminal capability.
- Xác định khi nào kết quả “chạy được ở clean shell” giúp khoanh vùng cấu hình nhưng **không chứng minh chương trình hoàn toàn đúng**.
- Dùng phương pháp thay đổi **một yếu tố mỗi lần**, so sánh có kiểm soát và chia đôi cấu hình để tìm dòng gây lỗi.
- Phân biệt `pwsh -NoProfile`, `-NonInteractive`, profile scopes, `Get-Command` và môi trường PowerShell.
- Hiểu giới hạn của clean shell trong SSH, WSL, containers, terminal emulators, zsh/fish và CI.
- Thiết kế quy trình chẩn đoán không làm lộ secret, không thay đổi file cấu hình gốc và có đường quay lại.
- Thực hành tự xác minh mã thoát, stdout/stderr, working directory và phụ thuộc của script.

## 2. “Cấu hình khởi động” gồm nhiều lớp

Một chương trình dòng lệnh thường chạy dưới ảnh hưởng của nhiều tầng:

| Tầng | Ví dụ | Bỏ qua bằng `bash --norc`? |
| --- | --- | --- |
| Chính chương trình | `git`, `python`, `npm` | Không |
| Shell startup files | `~/.bashrc`, `~/.bash_profile` | Chỉ những file thuộc phạm vi option |
| Biến môi trường kế thừa | `PATH`, `HOME`, `LANG`, `HTTP_PROXY` | **Không** |
| Shell lookup state | Alias/function/hash table/option | Tùy tạo mới và environment |
| Terminal/PTY | `TERM`, stdin có TTY, kích thước terminal | Không |
| OS/user session | Quyền, UID, umask, locale, PAM, login policy | Không hoàn toàn |
| Cấu hình tool | `~/.gitconfig`, `.npmrc`, project config | Không |
| Filesystem/network | Quyền file, DNS, proxy, certificate | Không |

~~~mermaid
flowchart TB
    A["Terminal / SSH / CI / parent process"] --> B["Environment, cwd, UID, stdin/stdout/stderr"]
    B --> C["Shell executable + startup mode"]
    C --> D["Startup files / shell options"]
    D --> E["Alias, function, PATH command lookup"]
    E --> F["Ứng dụng ngoài"]
    B --> F
    F --> G["Cấu hình của chính ứng dụng, OS, network"]
~~~

Một lệnh có thể lỗi vì nhiều tầng cùng lúc. Để phân biệt nguyên nhân, phải biết **mình đã loại bỏ yếu tố nào và yếu tố nào vẫn còn** trong phép thử.

## 3. Baseline, clean shell và controlled environment

Nên tách ba mức chẩn đoán:

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Baseline** | Phiên hiện tại, với cấu hình và môi trường thực | Terminal đang gặp lỗi |
| **Clean startup** | Process shell mới, bỏ qua một số startup files | `bash --noprofile --norc -i` |
| **Controlled environment** | Shell mới với tập environment được chọn rõ | `env -i ... /bin/bash --noprofile --norc -c '...'` |

**Clean startup** không phải hệ thống “sạch tuyệt đối”. **Controlled environment** cũng không phải sandbox hoặc container bảo mật; nó chỉ kiểm soát biến môi trường được truyền, trong khi vẫn dùng cùng tài khoản, filesystem, executable, kernel và những nguồn cấu hình ngoài shell.

### Kết luận đúng từ phép thử

Giả sử cùng một phép thử:

- Lỗi trong phiên bình thường.
- Thành công trong một shell `--noprofile --norc` với environment giống caller.

Đây là **bằng chứng gợi ý** lỗi liên quan đến startup files hoặc trạng thái chỉ có trong phiên cũ. Nhưng chưa chứng minh chính xác dòng nào gây lỗi. Tiếp theo cần xác nhận environment, mode, cwd, command path và tái hiện riêng từng thay đổi.

## 4. Ba thuộc tính phải phân biệt: shell nào, login, interactive

Với Bash, hai thuộc tính sau độc lập về mặt khái niệm:

- **Login shell:** được khởi động theo quy tắc login-shell, có nhóm startup files riêng.
- **Interactive shell:** đọc lệnh theo phiên tương tác, có prompt/job control hoặc tính năng tương tác phù hợp.
- **Non-interactive shell:** thực thi script hoặc một command string, thường không có prompt.

Một shell có thể là **interactive login**, **interactive non-login**, **non-interactive login** hoặc **non-interactive non-login**, tùy cách khởi chạy.

### Quan sát Bash hiện tại

~~~bash
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-unknown}"
printf 'Shell flags=%s\n' "$-"

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
  printf 'login_shell=yes\n'
else
  printf 'login_shell=no\n'
fi
~~~

- `$-` chứa các shell option flags; `i` là dấu hiệu interactive trong Bash.
- `shopt -q login_shell` kiểm tra một Bash shopt state.
- `$0` đôi khi thể hiện dấu `-` ở đầu cho login shell, nhưng **không nên chỉ dựa vào `$0`** để xác định mọi mode.
- `$SHELL` thường mô tả login shell theo môi trường tài khoản, **không nhất thiết là executable của process đang chạy**.

Các kiểm tra trên được viết cho **Bash**, không phải cú pháp PowerShell.

## 5. Bash chọn startup files thế nào?

Mô hình thông dụng khi Bash được gọi với tên `bash`:

| Chế độ Bash | Nguồn startup thường đọc |
| --- | --- |
| **Interactive login** | `/etc/profile`, sau đó **file đầu tiên tồn tại và đọc được** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| **Non-interactive login** | Nhóm profile của login shell theo quy tắc Bash; còn chịu ảnh hưởng môi trường |
| **Interactive non-login** | `~/.bashrc`, và trên một số distro có quy ước startup system-wide thêm |
| **Non-interactive non-login** | File được chỉ ra bởi `BASH_ENV` nếu biến này được thiết lập và Bash áp dụng quy tắc tương ứng |

Đây là **mô hình mặc định**, không phải danh sách tất cả hành vi: Bash có cách khởi động đặc biệt khi gọi là `sh`, POSIX mode, kết nối từ daemon từ xa, restricted shell hoặc trong một số cấu hình. Ngoài ra các file profile có thể **tự source những file khác**.

### Chuỗi nguồn thường gặp

~~~text
Login Bash
 ├── /etc/profile
 └── file đầu tiên phù hợp:
     ├── ~/.bash_profile
     ├── ~/.bash_login
     └── ~/.profile

Interactive non-login Bash
 └── ~/.bashrc
~~~

Câu nói “Bash login luôn đọc cả ba file cá nhân” là **sai** theo cách đọc mặc định: Bash thử thứ tự và dùng **file đầu tiên phù hợp**, không tự chạy lần lượt cả ba.

### Profile thường tự đọc bashrc

Một `~/.bash_profile` có thể chứa:

~~~bash
if [[ -r "$HOME/.bashrc" ]]; then
  source "$HOME/.bashrc"
fi
~~~

Bởi vậy khi một **login shell** có hành vi của `~/.bashrc`, chưa chắc Bash tự đọc cả hai; có thể là file profile **tự source bashrc**. Đó là lý do quan trọng phải quan sát đường nạp cấu hình, không đoán.

## 6. `--noprofile`: bỏ qua nhóm login profile

Ví dụ tạo Bash login interactive, bỏ qua profile:

~~~bash
bash --noprofile -l -i
~~~

`--noprofile` yêu cầu Bash không đọc những startup files thuộc nhóm login profile như `/etc/profile` và các profile cá nhân theo quy tắc của Bash.

**Nó không nhất thiết bỏ qua tất cả cấu hình khác.** Nếu Bash được khởi chạy interactive non-login, nhóm `~/.bashrc` là một cơ chế khác. Mục tiêu chẩn đoán không phải học thuộc rằng “một flag làm sạch mọi thứ”.

### Kiểm tra mode sau khi khởi động

Trong shell mới:

~~~bash
shopt -q login_shell && printf 'login=yes\n'
case $- in *i*) printf 'interactive=yes\n' ;; esac
~~~

Thoát khỏi shell thử:

~~~bash
exit
~~~

`exit` chỉ đóng shell thử khi bạn đã tạo **process shell con** theo cách thông thường. Nếu đang SSH hoặc trong tmux, hãy biết mình đang ở lớp shell nào trước khi exit để tránh đóng nhầm phiên quan trọng.

## 7. `--norc`: bỏ qua `~/.bashrc` của Bash interactive

Khi muốn chẩn đoán interactive shell:

~~~bash
bash --norc -i
~~~

`--norc` ngăn Bash tự đọc `~/.bashrc` theo đường startup interactive thường gặp. Nó **không biến một login shell thành non-login**, và không nhất thiết loại bỏ profile nếu shell được khởi chạy với login mode.

Để tránh cả hai nguồn trong một Bash mới:

~~~bash
bash --noprofile --norc -i
~~~

Đây là công thức hữu ích khi một prompt, alias, shell function hoặc cấu hình tương tác gặp lỗi.

### `-i` yêu cầu interactive

`-i` khiến Bash hoạt động ở interactive mode. Nếu chạy trong một pipeline/CI không có terminal, bạn có thể thấy thông báo như không truy cập được job control hoặc không thể thiết lập process group.

**Không sử dụng `-i` để kiểm thử script tự động trong môi trường headless** chỉ vì muốn bỏ qua cấu hình. Với automated test, thường dùng **`-c` không interactive** và truyền input rõ.

## 8. `-c` và shell không tương tác

Chạy một command string:

~~~bash
bash --noprofile --norc -c 'printf "hello\n"'
~~~

Bash sẽ chạy command rồi kết thúc. Cách này thuận tiện cho phép thử lặp lại; không tạo một prompt để người dùng thao tác.

Nhưng có một điểm quan trọng: **đối với Bash non-interactive, `BASH_ENV` có thể được dùng để đọc file startup**. `--noprofile` và `--norc` không phải cam kết vô hiệu hóa `BASH_ENV` trong tất cả những mode đó.

### So sánh hai phép thử

~~~bash
bash --noprofile --norc -i
~~~

và:

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

Chúng khác nhau ít nhất ở **interactive state**, cách xử lý stdin/TTY và cách áp dụng các nguồn startup. Do đó phải so sánh **đúng mode cần tái hiện**; đừng dùng thành công của lệnh `-c` để kết luận prompt tương tác chắc chắn ổn.

## 9. `BASH_ENV`: đường nạp cấu hình mà `--norc` không thay thế

Trong một Bash non-interactive thông thường, nếu `BASH_ENV` được thiết lập, Bash mở rộng giá trị của nó thành đường dẫn file startup rồi đọc theo quy tắc Bash. Nó **không dùng PATH để tìm file** mà `BASH_ENV` chỉ định.

Ví dụ minh họa giá trị được kế thừa:

~~~bash
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"
~~~

Nếu `BASH_ENV` trỏ tới file có mã thiết lập function, shell `bash -c`/script có thể nhìn thấy những thay đổi ấy dù bạn chưa thấy `~/.bashrc` được đọc.

### Phép thử có kiểm soát

~~~bash
env -u BASH_ENV bash --noprofile --norc -c \
  'printf "Non-interactive Bash without BASH_ENV\n"'
~~~

`env -u BASH_ENV` yêu cầu utility `env` loại biến này khỏi environment của **chương trình con**. Nhưng vẫn còn các biến khác được kế thừa; đây chưa phải một môi trường hoàn toàn được kiểm soát.

### Không source đường dẫn `BASH_ENV` tùy ý

`BASH_ENV` có thể chỉ một file chứa **shell code được thực thi**. Nếu môi trường đến từ nguồn không tin cậy, việc tạo Bash mới mà không lọc biến có thể dẫn tới chạy những lệnh không mong muốn theo quyền của user hiện tại.

Đây là một trong các lý do `env -i` có ý nghĩa khi cần kiểm tra hành vi shell tối thiểu.

## 10. `--rcfile`: thay file rc bằng một file thử được chọn

Khi muốn kiểm thử *một file cấu hình tương tác cụ thể*, Bash hỗ trợ `--rcfile` (hoặc `--init-file`) trong ngữ cảnh phù hợp:

~~~bash
bash --noprofile --rcfile '/path/to/test-bashrc' -i
~~~

Mẫu này yêu cầu interactive Bash đọc một file rc chỉ định thay vì mặc định `~/.bashrc`. File `/path/to/test-bashrc` chỉ là placeholder: hãy thay bằng **file thử do bạn tạo và tin cậy**.

### Vì sao nên dùng rc file thử?

- Không cần sửa `~/.bashrc` đang sử dụng.
- Dễ giảm tập cấu hình để tìm dòng gây lỗi.
- Có thể lặp lại cùng một case chẩn đoán.
- Không tác động trực tiếp tới terminal đang làm việc nếu mở child shell.

Nếu mục tiêu **không đọc một rc file nào**, dùng `--norc` thay vì `--rcfile` với một đường dẫn ngẫu nhiên chưa xác minh.

### Không nhầm `--rcfile` với profile

`--rcfile` chủ yếu thay nguồn rc cho interactive Bash theo hợp đồng option; không tự loại bỏ các login profiles. Vì vậy ví dụ kết hợp `--noprofile` khi muốn loại nhóm login profiles.

## 11. `env -i`: kiểm soát biến môi trường kế thừa

Trên những hệ có utility `env` hỗ trợ `-i`, bạn có thể mở process mới với **environment ban đầu rỗng**, rồi đưa vào một tập biến cần thiết.

Một phép thử **non-interactive** tiêu biểu trên Linux/Unix-like:

~~~bash
env -i \
  HOME="$HOME" \
  PATH='/usr/bin:/bin' \
  LANG=C \
  /bin/bash --noprofile --norc -c '
    printf "HOME=%s\n" "$HOME"
    printf "PATH=%s\n" "$PATH"
    printf "LANG=%s\n" "$LANG"
    printf "BASH_ENV=%s\n" "${BASH_ENV-<unset>}"
  '
~~~

Vì `env -i` loại environment từ parent, các biến như `BASH_ENV`, `CDPATH`, `GLOBIGNORE` hoặc những biến có thể ảnh hưởng shell chỉ xuất hiện nếu được thêm lại theo cách khác.

### Vì sao vẫn khai báo `HOME` và `PATH`?

- `HOME` có thể được tool dùng để xác định user config/cache; bỏ trống có thể tạo **một lỗi mới không liên quan**.
- `PATH` cần cho command lookup của các executable không được gọi bằng absolute path.
- `LANG=C` tạo locale đơn giản cho nhiều phép thử text, nhưng cũng **thay hành vi Unicode và sorting** so với baseline.

Do đó chọn environment **đủ nhỏ để cô lập**, nhưng **đủ để bài kiểm tra có ý nghĩa**. Không có một tập biến tối thiểu duy nhất đúng cho mọi chương trình.

### Không biến `env -i` thành sandbox

Process vẫn chạy với quyền user, filesystem, working directory, network và kernel của máy hiện tại. Nó vẫn đọc cấu hình của **ứng dụng** nếu chương trình tự tìm file config. Muốn cô lập tài nguyên/bảo mật cần cơ chế khác như container, permission boundary hoặc VM theo chính sách.

## 12. Interactive clean shell: dùng được nhưng cần PTY

Trong terminal Unix-like có TTY, có thể thử:

~~~bash
env -i \
  HOME="$HOME" \
  PATH='/usr/bin:/bin' \
  TERM="${TERM:-dumb}" \
  LANG=C \
  /bin/bash --noprofile --norc -i
~~~

Sau đó thực hiện một lệnh chẩn đoán rồi `exit` để quay lại shell cũ.

**Tại sao truyền `TERM`?** Interactive tools có thể dựa vào terminal capabilities. Nếu `TERM` bị unset, một số ứng dụng TUI hoặc readline/formatting hoạt động khác. Nhưng `TERM` kế thừa có thể không tương thích với terminfo của host, vì vậy hãy quan sát kết quả.

### Khi nào `-i` không phù hợp?

- CI job không được cấp PTY.
- Script chạy từ task scheduler.
- SSH remote command mặc định không cấp terminal.
- Lệnh chạy trong pipeline với stdin/stdout là file hoặc pipe.

Ở những trường hợp này, ưu tiên **non-interactive** kiểm tra:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'type -a printf'
~~~

### Không gắn cứng `/bin/bash` trong mọi môi trường

Trên một số host Bash có thể nằm ở đường dẫn khác. Mục tiêu kiểm thử phải xác định executable đúng; trên Unix có thể quan sát `command -v bash` trước, và dùng **đường dẫn đã xác minh**. `/bin/bash` ở đây là ví dụ phổ biến, không phải quy tắc portable tuyệt đối.

## 13. Mức độ cô lập nào giúp trả lời câu hỏi nào?

| Phép thử | Startup files | Environment | Câu hỏi kiểm chứng |
| --- | --- | --- | --- |
| Terminal hiện tại | Có thể đã đọc nhiều file | Đã kế thừa và bị sửa | Lỗi có tái hiện trong phiên thường không? |
| `bash --noprofile --norc -i` | Bỏ login/interactive rc theo mode | **Vẫn kế thừa** | Có liên quan tới startup file/state riêng phiên cũ không? |
| `env -u BASH_ENV bash ... -c` | Tránh riêng BASH_ENV | Các biến khác vẫn còn | BASH_ENV có đóng góp vào lỗi non-interactive không? |
| `env -i ... bash --noprofile --norc -c` | Kiểm soát startup và env | Chỉ biến đưa vào | Có liên quan tới environment parent không? |
| `bash --noprofile --rcfile FILE -i` | Một rc file thử | Vẫn kế thừa | Tập dòng cấu hình nào tạo ra khác biệt? |
| Container/VM riêng | Tùy image/config | Tùy cấu hình | Có cần tách cả filesystem/OS/tool versions không? |

**Một phép thử sạch chỉ có giá trị khi bạn giữ lại những điều kiện khác giống nhất có thể**: cùng working directory, cùng interpreter version, cùng input, quyền user và binary nếu mục tiêu là tìm lỗi startup config.

## 14. Command lookup: cùng tên lệnh nhưng chạy khác thứ

Một lỗi rất dễ bỏ sót: trong phiên thông thường, bạn gõ `python` hoặc `git`, nhưng shell **không nhất thiết chạy executable** mà bạn nghĩ.

Bash có nhiều loại command:

- Alias, thường có trong phiên tương tác.
- Function, có thể được định nghĩa ở rc file hoặc nạp từ environment.
- Shell builtin.
- Executable được tìm qua `PATH`.
- Command đã được shell cache pathname trong hash table.

Kiểm tra một tên lệnh:

~~~bash
type -a git
command -v git
type -P git
~~~

| Lệnh | Câu hỏi nó trả lời |
| --- | --- |
| `type -a NAME` | Có những cách resolution nào được Bash tìm thấy? |
| `command -v NAME` | Tên được shell nhận diện qua command lookup ra sao? |
| `type -P NAME` | Có executable file ở PATH theo quy tắc Bash không? |
| `alias NAME` | Có alias cùng tên không? |
| `declare -F NAME` | Có Bash function đã được định nghĩa không? |
| `hash` | Shell đã lưu những vị trí executable nào? |

### So sánh shell thường và clean shell

Trong terminal bình thường:

~~~bash
type -a git
~~~

Sau đó tạo một Bash thử:

~~~bash
bash --noprofile --norc -i
type -a git
exit
~~~

Nếu kết quả khác, hãy xác định **alias/function/PATH** ở hai môi trường trước khi kết luận executable bị lỗi.

### Hash table của Bash

Khi vừa thay đổi PATH hoặc thay executable trong quá trình cài đặt, Bash có thể đang nhớ vị trí cũ. Trong shell thực sự cần làm mới:

~~~bash
hash -r
~~~

`hash -r` xóa vị trí command được Bash cache trong **shell hiện tại**, không thay đổi filesystem hay sửa cấu hình. Nó không phải biện pháp cho mọi lỗi “command not found”: vẫn cần kiểm tra PATH và quyền thực thi thực tế.

## 15. Exported function và các biến shell đặc biệt

Một Bash process mới có thể kế thừa **exported functions** từ parent khi Bash chấp nhận cơ chế nhập function qua environment:

~~~bash
sample_helper() {
  printf 'helper in caller\n'
}

export -f sample_helper

bash --noprofile --norc -c 'type sample_helper'
~~~

Điều này minh họa: **bỏ qua rc files không có nghĩa loại bỏ mọi function được truyền qua environment**. Với nhu cầu môi trường có kiểm soát, `env -i` thường là bước cần thiết.

### Những biến đáng kiểm tra

| Biến/nhóm | Vì sao có thể ảnh hưởng phép thử? |
| --- | --- |
| `PATH` | Quyết định executable được tìm, thứ tự search |
| `HOME` | Vị trí nhiều user config, cache và shell profile |
| `BASH_ENV` | Nạp code cho Bash non-interactive |
| `ENV` | Có thể tham gia startup với những shell/chế độ POSIX nhất định |
| `BASHOPTS` / `SHELLOPTS` | Bash có thể kế thừa những tùy chọn shell theo quy tắc của nó |
| `CDPATH` | Ảnh hưởng `cd` với đường dẫn tương đối theo điều kiện |
| `GLOBIGNORE` | Thay pathname expansion ở những tình huống phù hợp |
| `IFS` | Có liên quan word splitting/read theo quy tắc shell |
| `PROMPT_COMMAND` / `PS1` | Hành vi/prompt của interactive shell |
| `INPUTRC` | Có thể trỏ tới cấu hình GNU Readline |
| `LANG` / `LC_*` | Locale, sort/case/định dạng ký tự |
| `TERM` | Terminal capabilities |
| `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` | Cấu hình proxy cho chương trình |
| `TMPDIR` | Vị trí file tạm, quyền và không gian lưu |

**Không phải tất cả biến đều được Bash chấp nhận/mở rộng y hệt ở mọi phiên bản hay mode.** Một số shell xử lý đặc biệt các biến nhạy cảm để giảm nguy cơ; hãy dựa trên hành vi quan sát được và tài liệu của interpreter thật.

### Tránh in toàn bộ environment vào log

~~~bash
# Chỉ quan sát những biến cần thiết:
printf 'PATH=%s\n' "$PATH"
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"
printf 'TERM=%s\n' "${TERM-<unset>}"
~~~

`env` hoặc `printenv` không lọc có thể làm lộ token, mật khẩu, địa chỉ dịch vụ và secret trong CI. Chỉ ghi phần thông tin cần cho chẩn đoán; khi cần chia sẻ hãy loại bỏ dữ liệu nhạy cảm.

## 16. PATH “sạch” vẫn có thể gọi sai executable

Một ví dụ:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'command -v python3'
~~~

Nếu Python được cài trong `/usr/local/bin`, virtualenv hoặc user directory, lệnh có thể **không tìm thấy `python3`**. Điều đó không chứng minh Python bị lỗi; chính bạn đã **thay đổi PATH** trong phép thử.

### So sánh hai chiến lược

**Giữ PATH của caller nhưng bỏ profile:**

~~~bash
env -u BASH_ENV bash --noprofile --norc -c 'command -v python3'
~~~

**Kiểm soát PATH cố định:**

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c 'command -v python3'
~~~

Câu hỏi của hai phép thử **khác nhau**:

1. Nếu giữ PATH thì công cụ có chạy khi không có startup files không?
2. Nếu PATH bị kiểm soát chặt thì binary nào được chọn?

Để kiểm thử **đúng bản executable**, dùng đường dẫn đã được xác minh:

~~~bash
type -a python3
~~~

Rồi trong bài test thực tế gọi **absolute executable path** phù hợp. Không tự thêm thư mục không tin cậy vào đầu PATH chỉ để làm bài thử qua được.

### Virtual environment và toolchain managers

Python virtualenv, Node version managers, language SDK managers và plugin CLI có thể chủ động sửa PATH trong rc/profile. Clean shell không nạp logic kích hoạt đó, nên executable “mất” là kết quả dự kiến.

**Kết luận đúng:** công cụ có thể phụ thuộc vào cấu hình/activation của shell thường, không nhất thiết lỗi cài đặt hoặc hỏng executable.

## 17. Alias/function: quan sát trước khi tắt

Giả sử `~/.bashrc` có:

~~~bash
alias ll='ls -alF'
~~~

Trong interactive shell, `ll` có thể hoạt động; trong shell non-interactive `bash -c 'll'` thường không có alias đó.

Kiểm tra:

~~~bash
alias ll
type -a ll
~~~

Đừng vội coi một script dùng `ll` là portable. Script tự động nên gọi một command có hợp đồng ổn định, ví dụ:

~~~bash
ls -al
~~~

Alias thường được thiết kế cho **tiện ích tương tác**, không phải API phụ thuộc của production script.

### Function trùng executable

~~~bash
git() {
  printf 'Đang gọi wrapper của user\n' >&2
  command git "$@"
}
~~~

Nếu caller có function này, `git status` có hành vi khác so với clean shell. Chỉ khi đã xác định đúng wrapper mới đánh giá phần mềm thực sự lỗi hay wrapper lỗi.

### Không tự động `unset -f` hàng loạt

Một số function có thể là cơ chế quản trị bắt buộc hoặc cung cấp workflow hữu ích. Trong chẩn đoán, ưu tiên **child shell riêng** để so sánh thay vì sửa trạng thái terminal đang dùng.

## 18. Locale, terminal và I/O cũng là điều kiện thử

Một chương trình có thể hoạt động khác theo locale:

~~~bash
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
printf 'TERM=%s\n' "${TERM-}"
~~~

Với `LANG=C`, thứ tự sort, case mapping hoặc xử lý byte có thể khác so với locale UTF-8 mà người dùng dùng hằng ngày. Đừng kết luận “clean shell sửa được lỗi Unicode” khi bạn vô tình **đổi locale**.

### Có TTY hay không?

~~~bash
if [[ -t 0 ]]; then
  printf 'stdin là terminal\n'
else
  printf 'stdin không gắn terminal\n'
fi

if [[ -t 1 ]]; then
  printf 'stdout là terminal\n'
else
  printf 'stdout không gắn terminal\n'
fi
~~~

Một số CLI tự bật màu, progress bar, password prompt hoặc line buffering khi stdout/stdin gắn TTY.

### So sánh công bằng

Nếu lỗi xảy ra trong terminal interactive với UTF-8, dùng một clean interactive Bash **trên cùng terminal** và giữ locale tương tự cho phép thử đầu. Chỉ sau đó mới đổi `LANG=C` hoặc chuyển sang noninteractive mode để xác định biến nào gây ra khác biệt.

## 19. Working directory, umask và quyền

Shell mới được khởi động từ một process thường **kế thừa current working directory và một số thuộc tính process**, bất kể startup files có bị bỏ qua hay không.

Kiểm tra:

~~~bash
printf 'PWD=%s\n' "$PWD"
pwd -P
umask
id
~~~

- `pwd -P` cung cấp physical directory theo cơ chế shell.
- `PWD` là một shell variable có thể mang logical path.
- `umask` điều khiển permission bits cho file được tạo, không phải “cấu hình của Bashrc” duy nhất.
- `id` giúp quan sát user/group theo OS trong môi trường có utility.

Lưu ý: `umask` và UID/quyền có thể được kế thừa từ parent hoặc thiết lập bởi login/session manager. `--noprofile --norc` **không khôi phục chúng về mặc định toàn hệ thống**.

### `cd` có thể bị ảnh hưởng bởi `CDPATH`

Nếu lỗi chỉ xuất hiện khi dùng:

~~~bash
cd project
~~~

hãy kiểm tra:

~~~bash
printf 'CDPATH=%s\n' "${CDPATH-<unset>}"
~~~

Một `CDPATH` được cấu hình có thể khiến Bash tìm thư mục ở vị trí khác cho những đường dẫn tương đối phù hợp. Trong script cần xác định đường dẫn rõ, quoting và kiểm tra `cd ... || exit`; không mặc định clean shell có cùng PATH/cwd.

## 20. Chụp trạng thái tối thiểu để so sánh có chủ đích

Thay vì lưu toàn bộ environment chứa secret, tạo một bộ lệnh quan sát **chỉ các thuộc tính liên quan**:

~~~bash
printf 'Bash=%s\n' "${BASH_VERSION-<not Bash>}"
printf 'FLAGS=%s\n' "$-"
printf 'PWD=%s\n' "$PWD"
printf 'HOME=%s\n' "${HOME-}"
printf 'PATH=%s\n' "$PATH"
printf 'TERM=%s\n' "${TERM-}"
printf 'LANG=%s\n' "${LANG-}"
printf 'BASH_ENV=%s\n' "${BASH_ENV-<unset>}"

type -a git
~~~

Lặp cùng những lệnh này trong:

1. Terminal thông thường.
2. Child Bash bỏ qua rc/profile.
3. Controlled environment nếu cần.

### Vì sao không so output tùy tiện?

Hai phiên có thể khác về prompt, terminal width và thứ tự các command unrelated. Để tìm nguồn gây lỗi, ưu tiên những thông tin **có tác động trực tiếp tới lệnh bị hỏng**.

Nếu cần diff output, hãy lưu ở thư mục test và **lọc secret** trước. Dữ liệu như absolute user home path, access token trong environment hoặc địa chỉ hạ tầng vẫn có thể nhạy cảm.

## 21. Lưu stdout, stderr và mã thoát riêng

Khi kiểm thử một lệnh, chỉ nhìn “màn hình có in lỗi hay không” thường chưa đủ.

Ví dụ trong thư mục test:

~~~bash
bash --noprofile --norc -c 'printf "value\n"; printf "note\n" >&2' \
  > './clean.stdout' \
  2> './clean.stderr'
rc=$?

printf 'rc=%s\n' "$rc"
~~~

- `stdout` dùng cho dữ liệu thành công.
- `stderr` mang chẩn đoán.
- `rc` là status của **Bash process vừa hoàn thành**.
- Redirection `>` có thể ghi đè tệp cùng tên; chỉ dùng nơi test an toàn.

### So sánh với baseline có cùng phép thử

~~~bash
bash -c 'printf "value\n"; printf "note\n" >&2' \
  > './baseline.stdout' \
  2> './baseline.stderr'
baseline_rc=$?
~~~

Nhưng hãy nhớ: cả hai lệnh `bash -c` đều **noninteractive**. Nếu lỗi thật đến từ `~/.bashrc` trong một terminal interactive, hai lệnh này có thể không tái hiện được. Muốn kiểm tra rc, dùng **interactive child shell** hoặc rcfile thử đúng mode.

### Không lấy status quá muộn

~~~bash
some-command
rc=$?
printf 'rc=%s\n' "$rc"
~~~

Gán `rc=$?` ngay sau lệnh cần kiểm tra. Các lệnh sau có thể cập nhật `$?`; đặc biệt trong pipeline Bash, mã trả mặc định thường từ command cuối trừ khi bật `pipefail`.

## 22. Phương pháp khoanh vùng: thay đổi một biến một lần

Giả sử một CLI bất ngờ gọi sai executable. Thứ tự chẩn đoán an toàn có thể là:

1. Kiểm tra tên shell, mode login/interactive và version.
2. Ghi `type -a cli`, `command -v cli`, `PATH` trong baseline.
3. Mở child Bash `--noprofile --norc` với **PATH giữ nguyên**.
4. Chạy lại đúng input, cwd và interpreter.
5. Nếu lỗi biến mất, so alias/function/options/rc files.
6. Nếu vẫn lỗi, thử environment được kiểm soát với `env -i`.
7. Chỉ sau khi thấy yếu tố khả nghi mới thay đổi đúng **một biến** để xác nhận.
8. Giữ kết quả exit code/stdout/stderr cho phép so sánh.

### Vì sao không đổi nhiều yếu tố cùng lúc?

Nếu bạn đồng thời:

- Xóa `~/.bashrc`.
- Đổi PATH.
- Đổi interpreter từ Bash sang `sh`.
- Chuyển locale thành `C`.
- Chạy bằng `sudo`.

rồi lỗi biến mất, **không biết yếu tố nào đã thay đổi hành vi**. Có thể bạn còn tạo vấn đề bảo mật/quyền mới. Một phép thử tốt là phép thử có **một giả thuyết rõ ràng**.

## 23. Tìm dòng gây lỗi bằng rcfile thử thay vì sửa file gốc

Giả sử nghi ngờ các thiết lập trong `~/.bashrc`. Đừng xóa file gốc hoặc comment hàng loạt ngay trong phiên đang làm việc.

Cách an toàn hơn:

1. Tạo một bản sao **ở thư mục thử riêng có quyền truy cập phù hợp**.
2. Dùng `bash --noprofile --rcfile FILE -i` để thử bản sao.
3. Giảm các dòng cấu hình trong **bản sao**, kiểm tra lại.
4. Tiếp tục chia đôi các nhóm cho tới khi tìm được đoạn tối thiểu tái hiện lỗi.
5. Kiểm tra một lần nữa bằng cách đưa riêng đoạn đó vào file thử nhỏ.
6. Chỉ đề xuất chỉnh file gốc sau khi đã xác định **vì sao** đoạn đó gây lỗi và có backup.

Ví dụ dùng một bản sao file rc **chỉ khi file tồn tại và thuộc quyền kiểm soát**:

~~~bash
test_dir=$(mktemp -d) || exit 1
printf 'Test directory: %s\n' "$test_dir"

# Chỉ sao chép khi ~/.bashrc tồn tại và có quyền đọc.
if [[ -r "$HOME/.bashrc" ]]; then
  cp -- "$HOME/.bashrc" "$test_dir/bashrc.candidate"
fi
~~~

Đây mới là **bước chuẩn bị tệp thử**; các thao tác chỉnh tệp candidate và dọn thư mục cần được thực hiện có chủ đích, không tự `rm -rf` dựa trên đường dẫn chưa xác minh.

### Cảnh báo: nạp file thử vẫn là thực thi code

Bản sao `~/.bashrc` có thể:

- Tự source file khác theo absolute path.
- Đọc hoặc ghi file trong home.
- Gọi network/tool không sẵn.
- Thay đổi permission hoặc environment trong child process.
- Chứa secret hoặc mã không đáng tin.

Do đó **rcfile thử không phải sandbox**. Trước khi chạy phải kiểm tra file nguồn/tác động dự kiến; với mã không đáng tin, chỉ chạy trong môi trường bị giới hạn theo chính sách.

## 24. Chia đôi cấu hình để tìm thủ phạm

Giả sử bản rc thử có 16 nhóm lệnh tương đối độc lập:

~~~text
Nhóm 1–4: aliases
Nhóm 5–8: PATH và version managers
Nhóm 9–12: prompt và completions
Nhóm 13–16: terminal/colors
~~~

Chiến lược chẩn đoán:

1. Tạo candidate chỉ chứa nhóm 1–8, kiểm tra có lỗi không.
2. Nếu có lỗi, tiếp tục thử nhóm 1–4; nếu không, thử nhóm 9–16.
3. Lặp đến khi tìm đoạn nhỏ.
4. Tái hiện lỗi khi **bật riêng** đoạn nhỏ đó.
5. Kiểm tra có **tương tác giữa hai đoạn** hay không.

**Giới hạn:** Chia đôi ngây thơ có thể bỏ sót lỗi phụ thuộc thứ tự hoặc tương tác hai phần: một đoạn định nghĩa biến, đoạn khác mới dùng nó. Phải giữ dependency và **thứ tự cần thiết** để phép thử có ý nghĩa.

### Không sửa file gốc khi chia đôi

Mọi bước nên dùng bản sao hoặc cấu hình thử có tên khác. Khi xác định được lỗi, áp dụng bản sửa có review/backup, không xóa hàng loạt các đoạn cấu hình chưa hiểu.

## 25. Trace khởi động: hữu ích nhưng dễ làm lộ bí mật

Bash có xtrace giúp quan sát lệnh khi thực thi:

~~~bash
set -x
printf 'Diagnostic sample\n'
set +x
~~~

Dùng trong một child shell thử có thể giúp xác định câu lệnh nào thay đổi PATH hoặc gọi một chương trình. Nhưng `set -x` có thể ghi **tham số, biến được mở rộng, URL có token hoặc secret** vào stderr.

### Không bật xtrace toàn bộ profile trên máy dùng chung

Tránh lưu trace của một profile có credential, SSH agent, token manager hoặc key material. Nếu bắt buộc cần trace:

- Sử dụng **file thử đã rà soát**, không in secret.
- Giới hạn đúng đoạn nghi ngờ.
- Chạy trong môi trường có quyền log riêng.
- Dọn trace theo retention policy.
- Tắt `set -x` đúng lúc.
- Không đưa nguyên file trace vào issue/chat khi chưa redaction.

### Trace noninteractive có thể gây nhầm

Một lệnh như:

~~~bash
bash -x -c 'printf "ready\n"'
~~~

chỉ trace đường thực thi **noninteractive command**; nó không tự chứng minh những file rc dành cho interactive shell đã chạy. Chọn mode đúng rồi mới dùng tracing.

## 26. Startup script gây ô nhiễm stdout của automation

Nếu một startup file được đọc trong noninteractive context có:

~~~bash
printf 'Welcome to my shell\n'
~~~

thì một script dự kiến chỉ in JSON:

~~~bash
bash -c 'printf "%s\n" "{\"ok\":true}"'
~~~

có thể có **dòng không phải JSON** ở đầu output khi `BASH_ENV` hoặc đường nạp khác khiến startup code chạy trong command đó.

Đây là lý do:

- Tránh in thông điệp lên **stdout** từ startup file có thể được nạp trong môi trường máy đọc.
- Nếu cần log chẩn đoán, đưa ra stderr và chỉ bật khi thực sự được yêu cầu.
- Chỉ chạy phần prompt/completion ở **interactive shell**.

Ví dụ guard thông dụng trong `~/.bashrc`:

~~~bash
case $- in
  *i*) ;;
  *) return ;;
esac
~~~

Guard này thường được dùng khi file **được source** để dừng sớm trong noninteractive context. Nhưng `return` ở top-level file chỉ hợp lệ khi file đang được **source trong ngữ cảnh phù hợp**; đừng copy nó vào một standalone executable script rồi kỳ vọng giống vậy.

### Một sai lầm khác: gọi chương trình tương tác từ profile

Một lệnh `read -p`, mở GUI hoặc chờ network ngay khi shell startup có thể làm SSH remote command, terminal mới hoặc CI **bị treo**. Không tự bắt input hoặc chạy tác vụ chậm trong startup path nếu không có điều kiện/timeout rõ.

## 27. Cấu hình của ứng dụng ngoài không bị Bash `--norc` vô hiệu hóa

Một clean Bash vẫn có thể gọi Git, npm, Python hoặc các chương trình có cấu hình của riêng chúng:

~~~bash
bash --noprofile --norc -c 'git --version'
~~~

Lệnh này có thể hoạt động, nhưng:

~~~bash
bash --noprofile --norc -c 'git config --list'
~~~

vẫn có thể đọc cấu hình Git từ **system/global/local config** theo quy tắc của Git, vì `--norc` chỉ nói về **Bash startup files**, không phải cấu hình của Git.

Tương tự:

- Node/npm có `.npmrc` và environment riêng.
- Python có virtualenv, site packages, interpreter flags và project config.
- Java có `JAVA_TOOL_OPTIONS`, version/toolchain, build tool config.
- CLI cloud có profile/credential store.
- SSH client có config/known_hosts/agent state.
- Các công cụ khác có cache hoặc registry cấu hình riêng.

**Mục tiêu của phép thử clean shell là khoanh vùng một lớp cấu hình**, không thay thế nghiên cứu toàn bộ startup/runtime path của chương trình.

## 28. PowerShell có profile và startup mode khác Bash

PowerShell có các **profile scripts** để cấu hình phiên theo user và host. Chúng không dùng `~/.bashrc` và không tuân theo cách Bash chọn `~/.bash_profile`/`BASH_ENV`.

Trong PowerShell, quan sát phiên hiện tại:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
$PROFILE
~~~

Những thông tin này giúp xác định:

- Bạn đang dùng **PowerShell 7+ (`pwsh`)** hay Windows PowerShell 5.1.
- Host là console hay host khác như VS Code.
- Những đường dẫn profile PowerShell có thể được sử dụng.

### Shell executable khác nhau

| Tên | Thường là |
| --- | --- |
| `pwsh` / `pwsh.exe` | PowerShell hiện đại, đa nền tảng |
| `powershell.exe` | Windows PowerShell 5.1 trên Windows |
| `bash` | GNU Bash |
| `sh` | POSIX-compatible shell theo hệ thống, không đảm bảo Bash |

**Không trộn option** của các shell: `--noprofile --norc` thuộc Bash; `-NoProfile` thuộc PowerShell. Sự trùng từ “profile” không tạo ra semantics giống nhau.

## 29. `pwsh -NoProfile`: bỏ qua PowerShell profile scripts

Từ một shell đã cài PowerShell:

~~~powershell
pwsh -NoProfile
~~~

Lệnh mở một PowerShell process mới và **không chạy profile scripts** theo hợp đồng startup option. Khi muốn phép thử tự động:

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

- `-NoProfile`: không nạp PowerShell profiles như thông thường.
- `-NonInteractive`: ngăn các thao tác đòi hỏi input tương tác theo hợp đồng PowerShell; không đồng nghĩa xóa hết environment.
- `-Command`: thực thi command rồi thường kết thúc.
- `-NoLogo`, nếu dùng, chỉ kiểm soát hiển thị banner, không cô lập configuration.
- `-NoExit`, nếu dùng, giữ phiên khi phù hợp, có thể hữu ích khi debug nhưng không phải option để “làm sạch”.

### Windows PowerShell 5.1

Trên Windows có executable tương ứng:

~~~powershell
powershell.exe -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

Chọn interpreter đúng với môi trường gây lỗi. Nếu project chạy Windows PowerShell 5.1 trong production, một phép thử bằng `pwsh` 7+ có thể khác về cmdlet, module, .NET runtime, native argument passing hoặc policy.

### `-NoProfile` không phải môi trường sạch hoàn toàn

Ngay cả PowerShell mới với `-NoProfile` vẫn có thể kế thừa:

- `$env:PATH`, `$env:HOME` hoặc biến hệ thống/user.
- Working directory/identity theo cách tạo process.
- Các lệnh builtin/cmdlet và module available.
- Cấu hình của executable bên ngoài.
- Session/container policy, permission và network settings.

**Kết luận đúng:** `-NoProfile` là công cụ kiểm tra ảnh hưởng **PowerShell profile scripts**, không phải nút xóa toàn bộ dấu vết môi trường.

## 30. Bốn vị trí profile trong PowerShell

PowerShell có các scope profile thông dụng:

~~~powershell
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

| Scope | Đối tượng |
| --- | --- |
| AllUsersAllHosts | Áp dụng theo quy tắc PowerShell cho mọi user và host |
| AllUsersCurrentHost | Mọi user, chỉ host hiện tại |
| CurrentUserAllHosts | User hiện tại, mọi host |
| CurrentUserCurrentHost | User hiện tại và host hiện tại |

`$PROFILE` thường tương ứng đường dẫn `CurrentUserCurrentHost` và có các thuộc tính scope trên. Vị trí thực khác giữa **Windows PowerShell, PowerShell 7, Windows/Linux/macOS và host**.

### Quan sát mà không sửa file

~~~powershell
$paths = @(
    $PROFILE.AllUsersAllHosts
    $PROFILE.AllUsersCurrentHost
    $PROFILE.CurrentUserAllHosts
    $PROFILE.CurrentUserCurrentHost
)

$paths | ForEach-Object {
    [pscustomobject]@{
        Path = $_
        Exists = Test-Path -LiteralPath $_
    }
}
~~~

Một file **không tồn tại** là chuyện bình thường. Đừng tự tạo hoặc xóa nó chỉ vì đường dẫn xuất hiện trong `$PROFILE`.

### `$PROFILE` vẫn có thể tồn tại trong phiên `-NoProfile`

Bỏ qua chạy profile không đồng nghĩa mất biến chỉ tới profile path. Vì vậy xem `$PROFILE` để biết **file nào có thể được dùng**, không phải bằng chứng những file đó **đã thực sự được thực thi**.

## 31. Lỗi “PowerShell clean chạy được” nên được hiểu thế nào?

Ví dụ người dùng mở PowerShell thường và lệnh `git` có hành vi kỳ lạ. Trong process mới:

~~~powershell
pwsh -NoProfile -Command 'Get-Command git -All'
~~~

Nếu behavior khác, có thể profile đã:

- Định nghĩa function tên `git`.
- Thêm alias hoặc wrapper.
- Sửa PATH.
- Nạp module với command trùng tên.
- Sửa biến môi trường hoặc option trong phiên.
- Thay đổi working directory, preference variables hoặc format data.

Để tìm nguyên nhân, quan sát từ phiên thường:

~~~powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition

$env:PATH
Get-Location
~~~

### Tìm executable native rõ ràng

~~~powershell
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

`Get-Command` tìm command có thể gồm alias/function/cmdlet/script/native executable. Không phải kết quả đầu tiên luôn là `git.exe`/`git` mà bạn nghĩ.

### Module auto-loading

PowerShell có cơ chế module discovery/auto-loading theo các quy tắc và preference riêng. **`-NoProfile` không có nghĩa tự động vô hiệu hóa toàn bộ module auto-loading**.

Quan sát modules đang được nạp:

~~~powershell
Get-Module
~~~

Và modules có thể tìm thấy:

~~~powershell
Get-Module -ListAvailable
~~~

Không tự kết luận module đã được load chỉ vì `-ListAvailable` liệt kê nó.

## 32. Environment trong PowerShell không bị `-NoProfile` xóa

Trong phiên hiện tại:

~~~powershell
$env:PATH
$env:TEMP
$env:HOME
$env:LANG
~~~

Các biến có thể rỗng/không tồn tại tùy OS. Lấy phần cần kiểm tra một cách an toàn:

~~~powershell
[pscustomobject]@{
    Version = $PSVersionTable.PSVersion.ToString()
    Host = $Host.Name
    Cwd = (Get-Location).Path
    PathEntryCount = @(
        $env:PATH -split [IO.Path]::PathSeparator
    ).Count
}
~~~

Sử dụng `[IO.Path]::PathSeparator` giúp phân cách PATH tương ứng OS thay vì mặc định Windows dùng `;` và Unix dùng `:`.

### Không in cả `Env:` vô hạn định

~~~powershell
# Không tự đưa thẳng kết quả lên log công khai:
# Get-ChildItem Env:
~~~

Environment có thể chứa token, password, connection strings và định danh nội bộ. Chỉ lấy key được phép cần chẩn đoán; che giá trị nhạy cảm.

### Môi trường “trống” cho PowerShell?

Trên Unix có `env -i`, có thể tạo process `pwsh` với environment được chọn, nhưng runtime PowerShell/.NET và các tool con có thể cần `HOME`, locale, certificate configuration hoặc PATH. **Không có một command `env -i ... pwsh` portable tuyệt đối** cho mọi máy.

Trên Windows, cách xây process với environment tùy chọn phụ thuộc API/phiên PowerShell/host. Không dùng `setx`, registry editing hoặc `[Environment]::SetEnvironmentVariable(...,'Machine')` để “reset” biến toàn hệ thống vì mục tiêu chẩn đoán một process con.

## 33. Test PowerShell tối thiểu có đường quay lại

Một phương pháp ít tác dụng phụ:

1. Mở một `pwsh -NoProfile` process mới.
2. Xác định version, host, cwd và PATH.
3. Chạy đúng một phép thử nhỏ.
4. Quan sát `Get-Command` và modules nếu cần.
5. Thoát process thử bằng `exit`.
6. So với phiên thường, không sửa `$PROFILE` gốc.
7. Nếu nghi profile, thử **file candidate đáng tin** trong một process độc lập hoặc đọc logic có ảnh hưởng, tránh dot-source dữ liệu tùy ý.

~~~powershell
pwsh -NoProfile -Command 'Get-Command Get-Item; Get-Location'
~~~

Với native command:

~~~powershell
pwsh -NoProfile -Command '& git --version; $code = $LASTEXITCODE; Write-Output "exit=$code"'
~~~

**Lưu ý:** Đây là cú pháp được trình bày từ PowerShell caller. Khi gọi từ Bash, quoting và `$` của shell ngoài phải được xử lý khác; giữ code PowerShell trong single quotes của Bash khi thích hợp để tránh Bash mở rộng biến.

### Exit status của shell command

Đối với `pwsh -Command`, exit code của PowerShell process phụ thuộc kết quả/`exit` và quy tắc của phiên đó. Không tự suy từ một object `Write-Output` rằng native executable đã thành công; khi cần chính xác, hãy **`exit $LASTEXITCODE` có chủ đích** trong command string sau đúng native command.

~~~powershell
pwsh -NoProfile -Command '& git --version; exit $LASTEXITCODE'
~~~

Khi dùng trong CI, caller kiểm tra exit status của **process `pwsh`**, không chỉ text output.

## 34. `-NoProfile` và `-NonInteractive` giải quyết hai việc khác nhau

Một số chương trình khi bị chạy tự động đòi nhập input:

~~~powershell
Read-Host 'Enter value'
~~~

`-NoProfile` không bảo đảm script không prompt. `-NonInteractive` được dùng khi bạn muốn PowerShell không yêu cầu input tương tác theo hợp đồng của host, thường để lỗi thay vì treo chờ người dùng.

### Kịch bản CI nên xem xét

~~~powershell
pwsh -NoProfile -NonInteractive -File './check.ps1'
~~~

- `-File` chỉ script được chỉ định.
- `-NoProfile` không chạy profile scripts.
- `-NonInteractive` hạn chế prompt không phù hợp CI.
- Script vẫn có thể gọi native executable chờ stdin/network, hoặc chạy vòng lặp không kết thúc.
- Chỉ dùng `-NonInteractive` không thay thế deadline, retry, logging và mã thoát có cấu trúc.

Với Windows PowerShell 5.1, cú pháp tương ứng qua `powershell.exe` có thể dùng trên máy Windows; hãy kiểm tra phiên đích và không assume mọi cmdlet/PowerShell 7 feature có mặt.

## 35. Zsh, POSIX sh và Fish có startup khác Bash

Nếu shell mặc định là **Zsh**, đọc tài liệu Bash rồi sửa `~/.bashrc` có thể không giải quyết lỗi. Zsh thường có các startup files như:

- `~/.zshenv`.
- `~/.zprofile`.
- `~/.zshrc`.
- `~/.zlogin`.
- Các file toàn hệ thống tùy platform/configuration.

`zsh -f` là chế độ fast startup thường dùng để giảm đọc startup configuration theo cơ chế Zsh, nhưng **không mặc định mọi file toàn hệ thống đều bị bỏ qua**, đặc biệt các file bắt buộc theo hệ. `ZDOTDIR` có thể ảnh hưởng vị trí user startup files.

### POSIX sh

POSIX `sh` và các triển khai như `dash` không bắt buộc có:

- `--noprofile` / `--norc`.
- `BASH_ENV`.
- `[[ ... ]]`.
- `BASH_SOURCE`.
- Mảng Bash và một số startup behavior riêng của Bash.

Biến `ENV` có vai trò trong startup **interactive** của POSIX-like shells theo quy tắc môi trường; đừng dùng `BASH_ENV` như giải pháp portable cho mọi `sh`.

### Fish shell

Fish có ngôn ngữ và cấu hình riêng, với câu lệnh/conditionals khác Bash. Các phiên bản Fish hỗ trợ option giảm/bỏ qua config như `--no-config`; kiểm tra `fish --help` ở phiên thật trước khi dùng. Không copy `export PATH=...` hay `[[ ... ]]` vào Fish rồi kỳ vọng chạy được như Bash.

**Bài học:** “Clean shell” phải được thiết kế theo **đúng interpreter**. Một script có shebang `#!/usr/bin/env bash` không tự trở thành Bash khi bạn chạy `sh script.sh`; interpreter được gọi trực tiếp có thể bỏ qua ý nghĩa của shebang.

## 36. SSH, remote command và login shells

Khi gõ:

~~~bash
ssh alice@server.example
~~~

shell phía server có thể được khởi chạy khác cách bạn gọi:

~~~bash
ssh alice@server.example 'some-command'
~~~

Hai trường hợp khác về **login/interactive/PTY/startup policy** và còn chịu ảnh hưởng của server account configuration.

### Bash remote noninteractive có các nhánh đặc biệt

Bash có các quy tắc khởi động riêng khi phát hiện một số ngữ cảnh remote shell daemon; trong những điều kiện nhất định, shell không tương tác có thể đọc `~/.bashrc`. Vì vậy đừng chỉ dựa vào câu “noninteractive chỉ đọc BASH_ENV” mà bỏ qua **những trường hợp đặc biệt khi remote execution**.

### Clean Bash child không vô hiệu hóa shell bên ngoài

Giả sử:

~~~bash
ssh alice@server.example 'bash --noprofile --norc -c "printf ready"'
~~~

Trước khi Bash child chạy, **shell do SSH server chọn để thực thi remote command** đã có thể được khởi động và áp dụng chính sách/startup riêng. Do đó một child clean Bash **không tự xóa tác dụng phụ đã xảy ra trước nó**.

Khi cần môi trường remote có thể tái hiện:

1. Xác định remote account và shell đã cấu hình.
2. Xác định có PTY không.
3. Xác định interpreter thật của script.
4. Ghi nhận environment/cwd/user theo phạm vi an toàn.
5. Dùng script được triển khai rõ ràng hoặc CI runner theo hợp đồng.
6. Không sửa SSH server config chỉ để thử một lỗi shell startup.

## 37. macOS, WSL và terminal emulator có thể thay cách khởi động

### macOS

Terminal emulator trên macOS có thể chọn mở shell dạng **login shell**, tùy app settings. Zsh thường là default login shell trên hệ hiện đại, không phải Bash. Một terminal mới đọc `~/.zprofile`/`~/.zshrc` trong các trường hợp phù hợp, không tự theo bảng Bash.

Nếu đang cần test Bash:

~~~bash
bash --noprofile --norc -i
~~~

hãy xác định Bash version/công cụ thực tế trên máy. macOS có thể cung cấp Bash đời cũ từ hệ thống hoặc một Bash mới ở đường dẫn khác do package manager.

### WSL

PowerShell/Windows Terminal có thể khởi chạy:

~~~text
Windows Terminal → WSL distro → Linux shell → script
~~~

Environment trong WSL chịu ảnh hưởng distro, login/shell startup, các biến liên quan môi trường WSL và đường dẫn liên thông Windows/Linux theo cấu hình. Một `env -i` bên trong WSL không biến Bash thành Windows PowerShell, cũng không tách namespace process của WSL khỏi hệ thống host theo nghĩa VM sandbox độc lập cho phép thử.

Khi WSL distro shutdown, process đang chạy bên trong có thể bị dừng; clean Bash không tự giữ job sống.

### Terminal emulator và IDE

GNOME Terminal, iTerm2, VS Code integrated terminal, Windows Terminal hoặc một terminal remote có thể:

- Chọn login hay non-login shell.
- Đưa thêm environment variables.
- Chạy shell integration scripts.
- Thay working directory lúc mở.
- Cấp PTY/kích thước terminal khác.

Do đó phiên terminal IDE và SSH/CI có thể khác dù cùng user và cùng shell executable.

## 38. CI/CD, containers và noninteractive startup

Trong CI hoặc container, shell thường chạy **noninteractive**, và command có thể được gọi trực tiếp bởi runner:

~~~bash
bash --noprofile --norc -c 'printf "CI-like test\n"'
~~~

Nhưng CI runner có thể:

- Thêm các biến environment và secret.
- Cấp cwd khác.
- Bật shell flags như `-e`, `-u` hoặc `pipefail`.
- Chọn một interpreter khác với terminal của developer.
- Dùng image có tool/version khác.
- Chạy với UID, permission, mount và network khác.

### Kiểm tra option thay vì đoán

Trong Bash:

~~~bash
printf 'flags=%s\n' "$-"
set -o
shopt
~~~

`set -o` và `shopt` có thể in nhiều state; khi so sánh output, chú ý mode interactive và version. Không cần bắt đầu bằng `set -euo pipefail` rồi kết luận đã “sạch”; đó là **thay đổi chính sách lỗi**, có thể tạo hành vi mới.

### `BASH_ENV` trong runner

Một runner tạo Bash noninteractive với environment có `BASH_ENV` có thể khiến code startup nạp vào mỗi child Bash. Nếu đang chẩn đoán độ tái lập, xem xét **lọc BASH_ENV trong process thử** hoặc khởi chạy `env -i` phù hợp. Không xóa biến này ở phạm vi user/system trước khi hiểu tác động tới các workflow khác.

### Container không tự là clean shell

Container image có shell rc, environment, entrypoint, working directory và app configs. Nếu image khác khác kết quả, trước hết cần phân biệt **version/runtime/filesystem** với **startup file**. Đừng gọi “clean shell” là một container mới nếu đồng thời bạn đã thay cả bản OS và dependencies.

## 39. Quy trình điều tra theo cây quyết định

~~~mermaid
flowchart TD
    A["Lỗi ở phiên thường"] --> B["Xác nhận shell/mode/cwd/input/executable"]
    B --> C["Mở shell mới, bỏ qua startup files"]
    C --> D{"Lỗi còn không?"}
    D -->|Không| E["So alias/function/rc/profile và mode"]
    D -->|Có| F["Thử controlled environment"]
    F --> G{"Lỗi còn không?"}
    G -->|Không| H["Khoanh vùng biến môi trường kế thừa"]
    G -->|Có| I["Kiểm tra tool config, binary, OS, quyền, input"]
    E --> J["Thay một yếu tố, xác nhận tái hiện"]
    H --> J
    I --> J
    J --> K["Sửa đúng lớp, có backup và test regression"]
~~~

### Nguyên tắc ghi bằng chứng

Mỗi phép thử nên có một dòng ghi rõ:

- **Đầu vào**: command/argv và dữ liệu.
- **Interpreter**: Bash version, PowerShell version, mode.
- **Phạm vi cấu hình**: baseline, no startup hoặc controlled env.
- **Cwd/identity**: thư mục và quyền thực thi (không lộ dữ liệu nhạy cảm).
- **Kết quả**: exit status, stdout, stderr, điều kiện thành công.
- **Giả thuyết**: yếu tố nào được loại bỏ hoặc bổ sung.
- **Phát hiện**: khớp hay không khớp giả thuyết.

Không nên ghi toàn bộ secret-bearing environment như một “artifact chẩn đoán” mặc định.

## 40. Ví dụ tổng hợp: truy tìm lỗi do alias/function

Giả sử trong terminal thường, `grep` không lọc như mong đợi. Bạn cần phân biệt executable thật với function/alias.

### Bước 1: xác nhận baseline

~~~bash
printf 'Shell=%s\n' "${BASH_VERSION-unknown}"
printf 'Mode=%s\n' "$-"
type -a grep
alias grep 2> /dev/null || :
declare -F grep || :
~~~

### Bước 2: tạo thử clean interactive cùng terminal

~~~bash
bash --noprofile --norc -i
~~~

Trong child:

~~~bash
type -a grep
grep --version
~~~

Với một số hệ như BSD/macOS, `grep --version` có thể không được hỗ trợ; nếu đó là máy đích, chỉ dùng `type -a grep` hoặc tham số được tool thực sự hỗ trợ.

Sau đó:

~~~bash
exit
~~~

### Bước 3: nếu khác biệt nằm ở environment

Tạo phép thử không tương tác với tập biến có chủ đích:

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc -c '
    type -a grep
    printf "a\nb\n" | grep a
  '
~~~

Không chạy `env -i` nếu bài toán phải dùng một executable nằm ngoài PATH kiểm soát mà chưa xác định vị trí.

### Bước 4: kiểm tra giả thuyết

Nếu baseline thấy `grep is a function` còn clean shell thấy file `/usr/bin/grep`, nghi ngờ **wrapper function trong startup/phiên**. Xác định file nào định nghĩa nó, thử trong rcfile candidate, rồi mới quyết định sửa.

Không kết luận việc thêm `command grep` luôn giải quyết mọi trường hợp: alias expansion diễn ra ở giai đoạn parsing và các wrapper có thể thay đổi input/flags. Giải pháp bền vững là **định nghĩa interface và command lookup rõ**, không chỉ thêm một “mẹo vượt alias”.

## 41. Troubleshooting: triệu chứng và phương án chẩn đoán

| Triệu chứng | Lý do có thể | Kiểm tra phù hợp |
| --- | --- | --- |
| Bash terminal mới báo lỗi, child clean không lỗi | `~/.bashrc` hoặc profile/source chain | `--noprofile --norc -i`, candidate rc |
| Bash `-c` vẫn load lệnh startup | `BASH_ENV` | Quan sát `BASH_ENV`, `env -u BASH_ENV` |
| Clean shell không tìm thấy CLI | PATH được shell startup/manager thêm | So PATH, `type -a`, executable path |
| `git` chạy thành function | Wrapper ở startup hoặc environment | `type -a git`, `declare -F git` |
| Bash clean vẫn có function lạ | Exported Bash function qua environment | `env -i`, xem nguồn truyền |
| Alias có ở terminal nhưng không có trong script | Interactive alias không mặc định áp dụng noninteractive | So `$-`, `alias`, tránh phụ thuộc alias |
| `ls`/`sort` khác kết quả | Locale hoặc implementation khác | So `LANG`/`LC_*`, version |
| Một CLI không hiển thị màu trong CI | Không có TTY/TERM khác | `[[ -t 1 ]]`, terminfo, CI mode |
| `cd` đi nhầm thư mục | `CDPATH`/PWD/relative path | Quan sát `CDPATH`, `pwd -P` |
| RC file in dòng thừa vào JSON | Startup code viết stdout | Dùng interactive guard, log stderr |
| RC file làm SSH remote command treo | Startup code prompt/network hoặc remote-specific Bash | Kiểm tra shell SSH/server, giới hạn blocking startup |
| PowerShell clean hết lỗi | PowerShell profile/hàm/module/path | `pwsh -NoProfile`, `$PROFILE` scopes |
| `-NoProfile` vẫn thấy module command | Module discovery/auto-loading | `Get-Command`/`Get-Module` |
| `pwsh` khác `powershell.exe` | Khác phiên, runtime, module, compatibility | `$PSVersionTable`, host, tool |
| PowerShell automation bị prompt | Script/cmdlet yêu cầu interactive input | `-NonInteractive`, loại prompt theo contract |
| IDE terminal khác SSH | Shell mode/cwd/PTY/env injection khác | Quan sát mode và environment chọn lọc |
| WSL clean khác Windows CLI | OS, path/runtime/quy tắc executable khác | Kiểm tra host thực thi và interpreter |
| `bash --norc` vẫn thay PATH | Environment được kế thừa, tool tự sửa, BASH_ENV theo mode | So controlled env và tool config |
| Shell clean chạy được nhưng CI lỗi | UID/mount/network/image/tool versions | Dò đúng tầng CI, không chỉ startup |
| Test thất bại khi `env -i` | Thiếu HOME/PATH/locale hoặc tool runtime env | Thêm biến tối thiểu từng cái một |
| Startup trace lộ token | `set -x` ghi expanded arguments | Thu hẹp trace, redaction, giữ log riêng |
| Sau chỉnh profile không thấy đổi | Phiên cũ chưa nạp lại file / mode không đọc file đó | Tạo shell **mới** đúng mode; không source bừa |

## 42. Bảo mật và an toàn khi điều tra cấu hình

### Không sửa toàn hệ thống chỉ để test

Không dùng các hành động sau như bước đầu:

- Xóa `~/.bashrc`, `~/.profile` hoặc thư mục cấu hình của ứng dụng.
- Chạy `sudo` để “xem có hết lỗi không” mà không biết thay đổi privilege boundary.
- Ghi `PATH` mới vào registry/system settings để sửa một process.
- Dùng lệnh tắt execution policy hoặc security controls ở phạm vi máy.
- Cấp quyền rộng cho rc file, logs hoặc thư mục thử.
- Chạy mã trong `BASH_ENV`/rcfile không tin cậy với quyền cao.

### Không coi shell tối thiểu là security sandbox

`env -i` và `--noprofile --norc` **không** làm giảm UID, quyền file, khả năng network, Linux capabilities hoặc quyền hệ thống. Một executable độc hại vẫn có thể gây hại dù khởi chạy “clean”.

### Quy trình an toàn

1. Ưu tiên **process con** và **file cấu hình thử**.
2. Chỉ chọn các environment variables cần thiết.
3. Không in secret ra stdout/stderr/xtrace.
4. Trước khi thay cấu hình gốc, lưu backup/review bản diff theo quy trình.
5. Không tạo hard-coded path home của người khác.
6. Không tự thay default shell hoặc profile cho tất cả user.
7. Nếu lỗi liên quan xác thực, truy cập tài nguyên nhạy cảm hoặc policy của doanh nghiệp, đưa ra bằng chứng tối thiểu và dùng quy trình hỗ trợ phù hợp.
8. Sau khi test, đóng child shell/PowerShell thử; xác nhận **shell gốc** vẫn nguyên trạng.

**Kết luận của chẩn đoán phải nói chính xác phạm vi được thử**: “bỏ qua bashrc thì lỗi biến mất” là hữu ích; “tất cả cấu hình hệ thống đã sạch và ứng dụng chắc chắn đúng” là kết luận không có cơ sở.

## 43. Bài tập thực hành có đáp án

### Bài 1 — Login shell và interactive shell

**Câu hỏi:** Một Bash login shell có chắc là interactive không?

**Đáp án:** Không. Hai thuộc tính độc lập về mặt khái niệm; tùy cách khởi chạy có thể là login noninteractive hoặc login interactive. Trong Bash, dùng `shopt -q login_shell` để kiểm tra login mode và kiểm tra `i` trong `$-` để xác định interactive.

### Bài 2 — Bash interactive không dùng startup rc/profile

**Yêu cầu:** Mở một Bash child interactive không đọc nhóm profile/rc mặc định.

**Đáp án:**

~~~bash
bash --noprofile --norc -i
~~~

Dùng ở terminal có PTY phù hợp. Vẫn có **environment kế thừa**; thoát child bằng `exit` sau khi kiểm tra.

### Bài 3 — Bash noninteractive

**Yêu cầu:** Chạy một `printf` bằng Bash noninteractive để kiểm tra command mà không mở prompt.

**Đáp án:**

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

Không mặc định `--norc` loại `BASH_ENV` của Bash noninteractive; xem bài 4.

### Bài 4 — Tránh `BASH_ENV` trong phép thử

**Yêu cầu:** Loại riêng `BASH_ENV` khỏi environment của child Bash rồi in kết quả.

**Đáp án:**

~~~bash
env -u BASH_ENV bash --noprofile --norc \
  -c 'printf "hello\n"'
~~~

Lệnh vẫn có thể kế thừa PATH và những biến khác. `env -u` thuộc utility trên hệ hỗ trợ; kiểm tra implementation nếu môi trường khác.

### Bài 5 — Controlled environment

**Yêu cầu:** Tạo một Bash test không tương tác với HOME và PATH do caller chỉ định, không nhận các environment variables khác.

**Đáp án:**

~~~bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  /bin/bash --noprofile --norc \
  -c 'printf "PATH=%s\n" "$PATH"'
~~~

Ví dụ giả định Bash có ở `/bin/bash`. `env -i` không phải sandbox; PATH kiểm soát có thể khiến một số executable biến mất.

### Bài 6 — Vì sao clean shell vẫn có function?

**Tình huống:** Child `bash --noprofile --norc -c 'type helper'` vẫn tìm thấy `helper` dù shell mới không đọc rc file.

**Đáp án:** Có thể function được **export** từ Bash parent và import qua environment, hoặc có một đường khai báo khác. Kiểm tra `export -f` của parent theo phạm vi phù hợp, dùng `env -i` để xác định có liên quan tới environment được kế thừa hay không.

### Bài 7 — PATH sạch làm mất công cụ

**Tình huống:** `python3` chạy được ở terminal bình thường nhưng không có trong `env -i PATH=/usr/bin:/bin ...`.

**Đáp án:** Đây có thể là hành vi dự kiến nếu Python ở virtualenv, `/usr/local/bin` hoặc SDK manager path. Phải so `type -a python3` và PATH, không kết luận binary đã hỏng.

### Bài 8 — Command name trùng function

**Yêu cầu:** Kiểm tra trong Bash xem `git` có là function, alias hay executable file.

**Đáp án:**

~~~bash
type -a git
declare -F git || :
alias git 2> /dev/null || :
type -P git
~~~

`type -P` tìm executable theo PATH; nó không xác thực nguồn gốc binary.

### Bài 9 — Hash table của Bash

**Câu hỏi:** `hash -r` dùng để làm gì và nó có xóa PATH không?

**Đáp án:** Nó xóa cache vị trí lệnh trong **shell Bash hiện tại**, không xóa hay chỉnh PATH và không cài lại binary. Hữu ích khi nghi command location cache đã cũ.

### Bài 10 — Startup file theo login mode

**Câu hỏi:** Bash login shell tự đọc đồng thời `~/.bash_profile`, `~/.bash_login` và `~/.profile` chứ?

**Đáp án:** Không. Theo mô hình startup thông thường, Bash tìm **file đầu tiên phù hợp** trong danh sách theo thứ tự. Một profile có thể tự source `~/.bashrc` hoặc file khác, nên cần phân biệt Bash tự chọn file và script trong profile tự gọi file khác.

### Bài 11 — Tại sao profile nên giữ interactive guard?

**Tình huống:** Một file rc được source trong noninteractive context và gọi chương trình hỏi mật khẩu, khiến CI treo.

**Đáp án:** Startup code đã thực thi thao tác tương tác không phù hợp. Hạn chế lệnh chỉ dành cho prompt/completion ở nhánh interactive, không để noninteractive shell đợi user. Trong file được **source** có thể dùng guard theo `$-`, nhưng không copy `return` top-level vào script executable độc lập.

### Bài 12 — Dùng rcfile thử

**Yêu cầu:** Khởi chạy interactive Bash với một file rc thử thay vì mặc định `~/.bashrc`, đồng thời bỏ qua nhóm login profile.

**Đáp án:**

~~~bash
bash --noprofile --rcfile '/path/to/trusted-test-rc' -i
~~~

File phải tồn tại và được kiểm soát. Nó chứa **shell code được thực thi**, không phải dữ liệu inert.

### Bài 13 — Chia đôi cấu hình

**Câu hỏi:** Lỗi xuất hiện khi bật đồng thời hai nhóm lệnh startup, nhưng không xuất hiện khi bật riêng từng nhóm. Vì sao binary search ngây thơ có thể bỏ sót?

**Đáp án:** Hai nhóm có thể phụ thuộc thứ tự/tương tác: nhóm A đặt biến, nhóm B dùng biến đó. Khi thử phải giữ dependency và tái hiện **tập tối thiểu gây lỗi**, không mặc định chỉ một dòng độc lập là thủ phạm.

### Bài 14 — `BASH_ENV` và security

**Câu hỏi:** Vì sao một `BASH_ENV` đến từ nguồn không tin cậy cần được xem xét trước khi tạo Bash noninteractive?

**Đáp án:** Bash có thể đọc và thực thi code từ file mà biến đó chỉ đến theo quy tắc startup. `--norc` không được coi là hàng rào bảo vệ cho mọi trường hợp; kiểm soát environment hoặc sử dụng `env -i` theo policy là một phần giảm rủi ro.

### Bài 15 — Locale

**Tình huống:** `sort` cho thứ tự khác sau khi dùng `LANG=C` trong clean shell. Điều đó chứng minh startup file gây lỗi không?

**Đáp án:** Không. Chính locale đã thay đổi hành vi sắp xếp/collation. Để khoanh vùng rc, giữ locale giống baseline ở lần thử đầu; kiểm tra tác động của locale riêng sau.

### Bài 16 — TTY trong CI

**Yêu cầu:** Kiểm tra stdout của Bash có là terminal không.

**Đáp án:**

~~~bash
if [[ -t 1 ]]; then
  printf 'stdout is TTY\n'
else
  printf 'stdout is not TTY\n'
fi
~~~

Không coi việc CLI tắt progress/màu trong pipe là bằng chứng logic đã khác; có thể do TTY detection.

### Bài 17 — PowerShell không nạp profile

**Yêu cầu:** Tạo một PowerShell 7+ mới không nạp profile, chạy một câu lệnh và không chờ tương tác.

**Đáp án:**

~~~powershell
pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion'
~~~

Điều này không xóa `$env:PATH` hoặc các cấu hình ứng dụng ngoài.

### Bài 18 — PowerShell profile scopes

**Yêu cầu:** Liệt kê những đường dẫn profile mà PowerShell cung cấp cho current user và all users.

**Đáp án:**

~~~powershell
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Nhìn thấy path không có nghĩa file tồn tại hoặc đã được load trong phiên `-NoProfile`.

### Bài 19 — PowerShell command lookup

**Yêu cầu:** Phân biệt một function tên `git` với native executable trong PowerShell.

**Đáp án:**

~~~powershell
Get-Command git -All
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
~~~

`-NoProfile` có thể loại một function do profile tạo, nhưng module auto-loading hay environment vẫn có thể tác động command resolution.

### Bài 20 — Native exit code từ PowerShell child

**Yêu cầu:** Chạy Git từ một process `pwsh` không nạp profile và để process con trả mã của Git.

**Đáp án:**

~~~powershell
pwsh -NoProfile -Command '& git --version; exit $LASTEXITCODE'
~~~

`$LASTEXITCODE` cần được dùng ngay sau native command phù hợp. Nếu Git không được tìm thấy, lỗi command lookup cần được xem riêng; một script production phải chủ động xử lý tình huống này.

### Bài 21 — SSH remote command

**Câu hỏi:** Vì sao lệnh `ssh host 'bash --noprofile --norc -c ...'` chưa chứng minh toàn bộ startup path phía server không chạy file cấu hình?

**Đáp án:** Trước khi Bash child chạy, shell mà SSH server dùng để thực thi remote command đã có thể khởi động và áp dụng startup policy riêng. Cần phân biệt outer remote shell và child Bash.

### Bài 22 — Zsh và Bash

**Câu hỏi:** Có nên dùng `bash --noprofile --norc` để chẩn đoán trực tiếp lỗi trong `~/.zshrc`?

**Đáp án:** Không đủ. Bash và Zsh có syntax/startup khác nhau; dùng Zsh đúng interpreter và cơ chế clean tương ứng như `zsh -f` khi phù hợp, đồng thời kiểm tra những startup files toàn hệ thống vẫn có thể chạy.

### Bài 23 — Cấu hình của chính ứng dụng

**Tình huống:** `bash --noprofile --norc` vẫn làm Git đọc global config.

**Đáp án:** Đúng dự kiến: Bash startup flags không vô hiệu hóa cấu hình Git. Phải chẩn đoán **theo đúng lớp**: shell startup, environment hoặc Git config, không nhầm chúng.

### Bài 24 — Chọn phép thử đúng

**Tình huống:** Một alias chỉ xuất hiện trong interactive Bash. Nên thử bằng `bash -c` hay `bash --noprofile --norc -i` để so?

**Đáp án:** Dùng interactive clean Bash `-i` cho so sánh liên quan alias/prompt. `bash -c` mặc định noninteractive nên bản thân việc không thấy alias đã có thể là hành vi do mode, không phải do `--norc`.

### Bài 25 — Lộ dữ liệu khi trace

**Câu hỏi:** Có nên bật `set -x` cho toàn bộ `~/.bashrc` và upload log lên một issue công khai?

**Đáp án:** Không. Trace có thể in expanded arguments, token và biến nhạy cảm. Chỉ trace file candidate đã rà soát hoặc đoạn tối thiểu, giới hạn nơi lưu và che thông tin trước khi chia sẻ.

### Bài 26 — Mức độ tin cậy của clean shell

**Câu hỏi:** `env -i ... bash --noprofile --norc` có giảm UID hoặc chặn network không?

**Đáp án:** Không. Nó kiểm soát environment/startup theo quy tắc shell, không tạo security sandbox. OS identity, filesystem, network và executable vẫn là những thành phần riêng cần kiểm soát.

## 44. Checklist chẩn đoán khởi động cấu hình tối thiểu

- [ ] Tôi biết interpreter thực tế là Bash, Zsh, POSIX sh, Fish hay PowerShell.
- [ ] Tôi kiểm tra shell version và mode login/interactive/noninteractive.
- [ ] Tôi xác định **lỗi có xuất hiện trong phiên thường** với input nào.
- [ ] Tôi phân biệt startup files với environment kế thừa và cấu hình ứng dụng.
- [ ] Tôi biết `--noprofile` và `--norc` tác động các nguồn startup khác nhau.
- [ ] Tôi biết `bash -c` khác `bash -i` về chế độ chạy.
- [ ] Tôi không bỏ sót `BASH_ENV` khi kiểm tra Bash noninteractive.
- [ ] Tôi biết `--rcfile` nạp một file thử tin cậy cho interactive Bash.
- [ ] Tôi dùng child shell riêng, không xóa hoặc sửa profile gốc tùy tiện.
- [ ] Tôi biết `env -i` không phải security sandbox.
- [ ] Tôi xác định HOME/PATH/TERM/LANG tối thiểu cần cho phép thử.
- [ ] Tôi không thay đổi nhiều yếu tố cùng lúc rồi kết luận một nguyên nhân.
- [ ] Tôi kiểm tra `PATH`, `type -a`, `command -v` và function/alias phù hợp.
- [ ] Tôi biết exported function có thể được Bash import từ environment.
- [ ] Tôi không coi command name tìm được là đúng executable phiên bản mong muốn.
- [ ] Tôi kiểm tra locale, stdout/stdin TTY, cwd và permission khi cần.
- [ ] Tôi lưu stdout/stderr/exit code riêng để so kết quả có cơ sở.
- [ ] Tôi không bật xtrace rộng khi command/profile có secret.
- [ ] Tôi dùng file rc candidate để chia đôi, không thay file gốc.
- [ ] Tôi xem xét dependency/thứ tự khi chia đôi những phần cấu hình.
- [ ] Tôi nhớ PowerShell `-NoProfile` không xóa `$env:PATH`.
- [ ] Tôi phân biệt `pwsh` với `powershell.exe` và kiểm tra `$PSVersionTable`.
- [ ] Tôi biết bốn scope `$PROFILE` và không coi path tồn tại là profile đã load.
- [ ] Tôi dùng `Get-Command` và `Get-Module` để chẩn đoán command/module PowerShell.
- [ ] Tôi không nhầm `-NonInteractive` là cách tự dừng mọi native process blocking.
- [ ] Tôi kiểm tra đặc điểm SSH remote shell, terminal IDE, macOS và WSL khi liên quan.
- [ ] Tôi không tự sửa policy của CI/container chỉ vì lỗi xuất hiện trong shell.
- [ ] Tôi phân biệt Bash startup với app config (Git/npm/Python/SSH...).
- [ ] Tôi không in toàn bộ secret-bearing environment vào chat hoặc log công khai.
- [ ] Tôi không dùng sudo/registry/system PATH edits như phép thử mặc định.
- [ ] Tôi ghi nhận điều kiện của mọi phép thử và kết luận trong đúng phạm vi.
- [ ] Sau chẩn đoán, tôi đóng child shell và giữ phiên gốc không bị thay đổi.
- [ ] Nếu thay cấu hình thật, có backup/review và regression test.

## 45. Ghi nhớ

**Chẩn đoán cấu hình khởi động phải tách đúng lớp.** Bash có những mode **login**, **interactive** và **noninteractive** với startup files khác nhau; `--noprofile` và `--norc` giúp bỏ qua những nguồn tương ứng, nhưng **không tự làm sạch environment được kế thừa**. Với Bash noninteractive, `BASH_ENV` vẫn là điểm cần xem xét. Dùng `env -i` để tạo environment có kiểm soát khi phù hợp, nhưng giữ đủ `HOME`, `PATH`, locale/terminal variables cho phép thử có ý nghĩa và không coi đó là sandbox.

**PowerShell `-NoProfile` giải quyết một việc tương tự ở lớp profile, không phải bản sao cú pháp hoặc cơ chế của Bash.** Profile scopes, module auto-loading, command lookup và `$env:PATH` vẫn cần được phân biệt. `-NonInteractive` là chính sách không chờ input tương tác, không bảo đảm loại mọi tác vụ blocking hoặc môi trường khác. Khi cần xác nhận exit code native từ PowerShell child, phải truyền trạng thái của command ra ngoài bằng cách có chủ đích.

**Phương pháp đáng tin là so sánh theo giả thuyết**: tái hiện lỗi ở baseline → mở shell mới bỏ startup files → nếu cần tạo controlled environment → so những biến/command/state liên quan → cô lập một yếu tố → xác nhận bằng phép thử có thể lặp lại. Tránh sửa/xóa profile gốc ngay, tránh thay quyền hoặc PATH toàn máy và tránh in secret vào trace/log. Nếu clean shell vẫn lỗi, chuyển sang kiểm tra **runtime, cấu hình riêng ứng dụng, phiên bản, quyền, filesystem và network** thay vì ép mọi nguyên nhân thành “lỗi bashrc”.

**Một kết quả chẩn đoán tốt không chỉ nói “lỗi biến mất khi chạy sạch”.** Nó chỉ rõ: *shell nào, mode nào, environment nào, executable nào, command/input nào, exit status/stdout/stderr ra sao và thay đổi tối thiểu nào tái hiện lỗi*. Nhờ vậy việc sửa cấu hình shell trở nên có bằng chứng, an toàn, dễ review và phù hợp với automation chạy trên terminal, SSH, WSL hoặc CI.
