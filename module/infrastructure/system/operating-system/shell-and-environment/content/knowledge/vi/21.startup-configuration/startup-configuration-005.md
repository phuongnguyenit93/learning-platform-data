# Khác biệt khi gọi Bash bằng tên sh hoặc ở chế độ POSIX

> **Chương:** Cấu hình khởi động  
> **Phạm vi:** Tìm hiểu Bash chọn chế độ tương thích POSIX như thế nào khi được gọi bằng tên `sh`, bằng `bash --posix` hoặc khi bật `set -o posix`; đối chiếu thứ tự đọc file khởi động trong các shell **login**, **interactive**, **non-interactive**. Bài tập trung vào Unix/Linux và môi trường tương thích; đồng thời nêu khác biệt với PowerShell để tránh mang nhầm cấu hình từ hệ này sang hệ kia.

## 1. Vì sao cùng một Bash lại khởi động khác nhau?

Một shell có thể cùng là chương trình Bash nhưng được gọi theo nhiều cách:

~~~text
                  Tệp chương trình Bash
                           |
              +------------+-------------+
              |            |             |
             bash          sh        bash --posix
              |            |             |
      Chế độ Bash       Hành vi sh     POSIX mode
      thông thường     + POSIX mode   từ lúc khởi động
              |            |             |
      .bash_profile?     .profile?      ENV?
      .bashrc?           ENV?          (interactive)
      BASH_ENV?          (interactive)
~~~

**Ba lớp quyết định** cùng lúc:

1. **Đúng executable nào được chạy?** Tên `sh` có thể trỏ tới Bash, dash, ash hoặc shell khác.
2. **Bash nhận diện tên gọi và tùy chọn ra sao?** Tên gọi dạng `sh` khác cách gọi `bash`; `--posix` yêu cầu POSIX mode.
3. **Process thuộc kiểu shell nào?** *Login* hay *non-login*, *interactive* hay *non-interactive* làm thay đổi file khởi động được đọc.

Nếu không phân biệt ba lớp trên, người học dễ gặp hiện tượng: alias hoạt động trong terminal nhưng script không thấy; `PATH` trong terminal khác CI; hoặc một file `.bashrc` được đọc khi đăng nhập qua Bash nhưng không được đọc khi Bash chạy dưới tên `sh`.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện trường hợp `/bin/sh` **không** phải Bash và không suy từ tên `sh` rằng shell có tính năng Bash.
- Phân biệt **chế độ POSIX của Bash** với một shell chỉ hỗ trợ đúng tập POSIX.
- Lập bảng startup file cho Bash thông thường, Bash gọi bằng tên `sh` và Bash khởi động với `--posix`.
- Dùng `$-`, `$0`, `BASH_VERSION`, `shopt -oq posix` và `shopt -q login_shell` đúng ngữ cảnh.
- Chọn đúng vị trí cấu hình `PATH`, aliases, prompt và biến môi trường thay vì source mọi file khởi động.
- Viết script không phụ thuộc startup file bất ngờ, không chạy cú pháp Bash bên dưới shebang `#!/bin/sh`.
- Thử nghiệm bằng process con và thư mục tạm riêng, không sửa `~/.bashrc` hoặc `~/.profile` thật.

**Kiến thức đầu vào:** Có hiểu biết cơ bản về shell, `PATH`, biến môi trường, `export`, quoting, terminal và shebang. Các ví dụ dưới đây không yêu cầu quyền quản trị.

## 2. Trước hết: tên sh không bảo đảm executable là Bash

### 2.1. `/bin/sh` là một giao diện, không phải một sản phẩm cố định

Trong hệ Unix, `sh` thường là tên shell hướng tới tương thích POSIX. Nó có thể là:

| Môi trường minh họa | `sh` có thể trỏ tới | Hệ quả |
|---|---|---|
| Một số bản phân phối Linux | dash | Không có Bash arrays, `[[ ... ]]` hay `source` như Bash. |
| Linux khác | Bash, BusyBox ash hoặc shell khác | Tập mở rộng phụ thuộc executable thực tế. |
| macOS và họ Unix | Một triển khai shell do hệ thống chọn | Không suy cùng phiên bản/chế độ với Bash tương tác. |
| WSL | Shell của bản phân phối Linux bên trong WSL | Không phải Windows PowerShell hay `cmd.exe`. |
| Git Bash/MSYS2/Cygwin | Shell thuộc runtime tương ứng | Đường dẫn, executable và startup phụ thuộc môi trường cụ thể. |

Các ví dụ trên chỉ là **khả năng**, không phải cam kết cho từng hệ điều hành/phiên bản. Khi cần biết chính xác trên máy hiện tại, phải kiểm tra executable và hành vi thực.

### 2.2. Quan sát mà không thay đổi cấu hình

~~~sh
command -v sh
command -v bash
~~~

`command -v` cho biết shell **hiện tại** sẽ tìm lệnh theo cách nào; nó không đủ xác nhận nội dung file thực thi hay chuỗi symlink cuối cùng. Trên hệ có `ls`, có thể xem thêm:

~~~sh
ls -l /bin/sh
~~~

Kết quả khác nhau tùy hệ thống. Có nơi `/bin/sh` là symlink tới `dash`; có nơi trỏ tới Bash; có nơi lệnh tìm qua `PATH` lại là vị trí khác. Không nên tự động thay symlink `/bin/sh` trên máy để “làm cho bài học chạy đúng”: thay đổi này có thể làm hỏng script của hệ thống.

### 2.3. Biến `BASH_VERSION` là bằng chứng về Bash, không phải về POSIX mode

~~~sh
sh -c 'printf "BASH_VERSION=<%s>\n" "${BASH_VERSION-}"'
~~~

Nếu executable thực sự là Bash, `BASH_VERSION` thường có giá trị. Nếu `sh` là dash/ash, biến có thể trống. Nhưng **Bash có `BASH_VERSION` trong cả chế độ POSIX**: thấy biến này không chứng minh đang ở chế độ Bash thông thường.

Để nhận diện **POSIX mode**, cần kiểm tra bằng cơ chế của chính Bash; không suy từ `$0` hay `BASH_VERSION` đơn lẻ.

## 3. Phân biệt login, interactive và non-interactive

Ba kiểu shell không cùng một trục.

### 3.1. Login shell

Một shell được khởi chạy như **login shell** theo cơ chế ứng dụng/OS hoặc tùy chọn của shell. Ví dụ trong Bash:

~~~bash
bash --login
~~~

Một login shell có thể **interactive** (terminal đăng nhập) hoặc **non-interactive** (được gọi bởi công cụ/tùy chọn với command). Login **không** đồng nghĩa “người dùng đang gõ tại terminal”.

### 3.2. Interactive shell

Shell interactive thường đọc lệnh từ người dùng, có prompt và các hành vi như job control, history khi được bật.

Trong Bash:

~~~bash
case $- in
    *i*) printf '%s\n' 'interactive' ;;
    *)   printf '%s\n' 'non-interactive' ;;
esac
~~~

`$-` chứa các flag hiện hành của shell, ký tự `i` là dấu hiệu interactive ở Bash và nhiều shell tương thích. Nó **không** cho biết shell có login hay không.

### 3.3. Non-interactive shell

Shell chạy script hoặc một lệnh bằng `-c` thường không interactive:

~~~sh
sh -c 'printf "flags=<%s>\n" "$-"'
bash -c 'printf "flags=<%s>\n" "$-"'
~~~

Hai output có thể khác nhau nhưng thường **không có ký tự `i`**. Không tự mặc định script được chạy qua CI, cron, container hay `ssh remote-command` sẽ đọc `~/.bashrc` như terminal cá nhân.

### 3.4. Bốn tổ hợp cần nhớ

| Loại | Ví dụ khái niệm | Có prompt? | Có tự đọc file startup? |
|---|---|---|---|
| Login + interactive | Terminal đăng nhập dùng login shell | Thường có | Phụ thuộc loại shell và mode. |
| Login + non-interactive | Bash được gọi với `--login -c` | Không | Có quy tắc login riêng. |
| Non-login + interactive | Mở Bash trong terminal đang có shell | Có | Thường khác login shell. |
| Non-login + non-interactive | `bash -c`, script `#!/bin/bash` | Không | Có thể dùng `BASH_ENV` trong Bash thường. |

**Không nên nói “login shell đọc `.bashrc`” như quy tắc tổng quát.** Bash login đọc profile files; nhiều hệ thống **tự chọn** source `.bashrc` trong `.bash_profile`, nhưng đó là nội dung cấu hình do người dùng/distribution tạo, không phải hành vi bắt buộc của Bash.

## 4. Ba con đường bật POSIX mode và mốc thời gian

| Cách gọi | Shell bắt đầu ở POSIX mode? | Startup files lựa chọn theo |
|---|---|---|
| `bash --posix` | Có, ngay từ lúc Bash khởi động. | Quy tắc POSIX mode của Bash. |
| `POSIXLY_CORRECT=1 bash` | Có khi biến hiện diện trong environment lúc Bash khởi động. | Quy tắc Bash khởi động trong POSIX mode. |
| `bash -c 'set -o posix; ...'` | Không ở thời điểm startup; chuyển mode **sau** khi lệnh `set` chạy. | Startup đã được quyết định trước lúc `set`. |
| Bash được gọi bằng basename `sh` | Bash mô phỏng lịch sử startup của `sh` rồi chuyển vào POSIX mode sau giai đoạn startup. | Quy tắc Bash **invoked as sh**. |

Hai điều khác nhau cần luôn tách:

1. **Chọn file startup nào được đọc.**
2. **Trong lúc chạy lệnh, có bật POSIX mode hay không.**

`set -o posix` thay đổi hành vi **kể từ thời điểm gọi**, không quay ngược thời gian để thay `.bashrc` đã đọc hoặc đọc lại `ENV` một cách tự động.

### 4.1. POSIX mode không biến Bash thành dash

Bash ở POSIX mode vẫn là Bash. Nhiều cú pháp mở rộng của Bash vẫn có thể phân tích và chạy; POSIX mode chủ yếu thay đổi các hành vi đã được Bash xác định để gần POSIX hơn, chứ **không xóa toàn bộ Bash extensions**.

Vì vậy:

~~~bash
bash --posix -c 'printf "version=%s\n" "$BASH_VERSION"'
~~~

vẫn có thể in phiên bản Bash. Tuy nhiên, một script dùng `[[ ... ]]`, arrays hoặc `source` **không trở thành POSIX-portable** chỉ vì nó chạy được với `bash --posix`. Nếu yêu cầu portability, kiểm thử bằng shell đích như `dash`/`ash`/POSIX `sh` chứ không chỉ bằng Bash POSIX mode.

## 5. Bash gọi bằng tên bash: file startup mặc định

Tập tin được đọc là một **quy tắc của Bash**, còn nội dung bên trong file do người dùng/distribution quản lý. Bash không tự “bắt buộc” `.bash_profile` phải source `.bashrc`.

### 5.1. Bảng quyết định cho Bash thông thường

| Cách khởi động Bash | Startup files Bash thường xem xét | Ghi chú |
|---|---|---|
| Login shell | `/etc/profile`, rồi **file đầu tiên tồn tại và đọc được** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile`. | Không đọc cả ba file trong HOME theo mặc định. |
| Interactive, không phải login | `~/.bashrc`. | Thường chứa aliases, prompt, tùy chỉnh tương tác. |
| Non-interactive, không phải login | File được chỉ bởi `BASH_ENV` nếu biến này có giá trị phù hợp. | Không mặc định đọc `~/.bashrc`. |
| Non-interactive với `--login` | Startup files kiểu login kể trên. | Login và interactive là hai khái niệm độc lập. |

**Ngoại lệ quan trọng:** Bash có logic riêng khi xác định nó được daemon đăng nhập/remote shell khởi chạy không tương tác (ví dụ một số ngữ cảnh `sshd`), có thể đọc `~/.bashrc`. Không coi trường hợp này là cam kết cho mọi SSH, container hoặc CI; nó còn phụ thuộc cách tiến trình được tạo và cách Bash được gọi.

### 5.2. Vì sao login có thể thấy alias từ bashrc?

Giả sử một người tự chọn đặt trong `~/.bash_profile`:

~~~bash
# Ví dụ nội dung profile, KHÔNG yêu cầu chép đè file thật.
if [ -r "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
~~~

Khi đó login Bash đọc profile và **chính profile** đọc tiếp `.bashrc`. Nếu không có dòng tương đương, Bash login không tự đọc `.bashrc` chỉ vì tên file này có mặt.

Nội dung `.bashrc` thường nên có guard để tránh lệnh tương tác chạy trong non-interactive shell nếu được source từ nơi khác:

~~~bash
case $- in
    *i*) : ;;         # Interactive shell.
    *) return ;;      # Chỉ hợp lệ khi file đang được source.
esac
~~~

`return` trong ví dụ áp dụng vì đây là đoạn nội dung **file được source**. Đừng chép đoạn này vào một script thực thi độc lập với ý định dùng nó như `exit`; cách xử lý cần khớp mục đích file.

### 5.3. `--noprofile` và `--norc`

Bash có những tùy chọn giúp bỏ qua tập startup files tương ứng:

~~~bash
# Không đọc startup files dạng login:
bash --noprofile --login -c 'printf "login command ran\n"'

# Không đọc ~/.bashrc khi interactive Bash non-login:
# bash --norc -i
~~~

Các lệnh ví dụ nên chạy trong process con; dòng `bash --norc -i` được comment vì nếu bật sẽ mở shell interactive mới. `--noprofile` và `--norc` không đồng nghĩa “vô hiệu hóa mọi nguồn cấu hình”: environment, shell options, command-line arguments và hành vi ứng dụng vẫn tồn tại.

### 5.4. `BASH_ENV` trong non-interactive Bash

Khi Bash thông thường chạy không tương tác, nó có thể đọc file được `BASH_ENV` chỉ định:

~~~bash
# Mẫu lý thuyết: test.sh phải là file do bạn tự tạo và kiểm soát.
# BASH_ENV=/absolute/path/to/noninteractive-init.sh bash ./test.sh
~~~

Bash thực hiện mở rộng giá trị `BASH_ENV` để lấy tên file; **không tra PATH để tìm file này**. Đây là hành vi đặc thù của Bash, không phải POSIX quy định mọi script `sh` đều đọc `BASH_ENV`.

Đừng đặt lệnh yêu cầu terminal/TTY, chạy trình quản lý phiên hoặc in nhiều thông báo vào file được `BASH_ENV` trỏ đến: những lệnh ấy có thể phá output JSON/CSV của chương trình không tương tác.

## 6. Bash được gọi bằng tên sh: startup theo quy ước sh

Nếu **executable thực sự là Bash** nhưng Bash được khởi động dưới tên cơ sở `sh`, nó cố gắng bắt chước startup của một shell `sh` lịch sử, đồng thời đáp ứng POSIX.

### 6.1. Bảng chính cho Bash invoked as sh

| Loại shell | File Bash gọi dưới tên sh đọc | Không đọc mặc định |
|---|---|---|
| Login (interactive hoặc non-interactive với `--login`) | `/etc/profile` và `~/.profile`. | `~/.bash_profile`, `~/.bash_login`. |
| Interactive non-login | File có tên được mở rộng từ biến `ENV`, nếu được cấu hình. | `~/.bashrc` và `BASH_ENV` theo quy tắc startup này. |
| Non-interactive non-login | Không đọc file startup của người dùng theo cơ chế này. | `~/.bashrc`, `BASH_ENV`, và `ENV`. |

**Thứ tự khi là login + interactive:** các file profile được xét theo quy tắc login, và cấu hình `ENV` cũng có thể tham gia giai đoạn khởi tạo interactive shell. Đừng dùng một bảng “chỉ đọc đúng một file” để kết luận nếu shell đồng thời có cả hai thuộc tính.

### 6.2. Mốc đặc biệt: POSIX mode được bật sau startup

Khi Bash được gọi bằng tên `sh`, nó áp dụng quy tắc startup phù hợp với `sh` **trước**, sau đó chuyển sang POSIX mode. Hệ quả:

- Đoạn code trong startup file được đọc **trước mốc chuyển POSIX mode** có thể thấy hành vi Bash trước POSIX mode trong bối cảnh cụ thể.
- Những lệnh người dùng gõ/chạy **sau khi khởi tạo** thông thường thực thi dưới POSIX mode.
- Nếu file profile tự chạy `set -o posix` thì đó là quyết định riêng của file; không làm thay đổi nguyên tắc nhận diện shell ban đầu.

Vì vậy cùng một executable Bash nhưng `bash --posix` và Bash dưới tên `sh` không nhất thiết đọc cùng file khởi động, cũng không nhất thiết có cùng **thời điểm** bật POSIX mode.

### 6.3. File `ENV` không phải `BASH_ENV`

Tên hai biến rất giống nhau nhưng tác dụng khác:

| Biến | Bash thông thường | Bash gọi tên sh | Bash khởi động sẵn trong POSIX mode |
|---|---|---|---|
| `BASH_ENV` | Được xem xét cho non-interactive Bash theo quy tắc Bash. | Không được dùng như cơ chế startup non-interactive `sh`. | Không thay thế cơ chế `ENV` của POSIX mode. |
| `ENV` | Không phải cơ chế mặc định cho Bash interactive thông thường. | Interactive shell dùng `ENV`. | Interactive shell dùng `ENV`. |

Đặt `BASH_ENV=$HOME/.bashrc` **không** làm `sh -c '...'` bất kỳ đọc `.bashrc` theo POSIX; ở nhiều hệ `sh` còn chẳng phải Bash.

### 6.4. `--rcfile` và tùy chỉnh đường dẫn

Trong Bash interactive thông thường, tùy chọn `--rcfile FILE` hoặc `--init-file FILE` có thể chọn file thay cho `~/.bashrc`. Khi Bash được gọi dưới tên `sh`, `--rcfile` **không có tác dụng** với quy tắc startup theo `sh`. Đừng dùng `sh --rcfile ...` để cấu hình một script portable.

## 7. Bash chạy với --posix: startup theo POSIX mode

Khi Bash được bắt đầu bằng `--posix`, nó bắt đầu trong POSIX mode, thay vì chọn startup theo Bash thông thường rồi chuyển sau.

### 7.1. Interactive POSIX Bash

Trong chế độ này, Bash interactive dùng giá trị `ENV` để xác định file startup; không tự đọc `~/.bashrc` hoặc chuỗi profile Bash thông thường chỉ vì các file đó tồn tại.

~~~bash
# Ví dụ cú pháp, có thể mở shell interactive mới:
# ENV=/absolute/path/to/posix-init.sh bash --posix -i
~~~

Nếu dùng dạng `bash --posix -c '...'` không tương tác, **không** kết luận nó đã source `ENV` chỉ vì biến được đặt. Bảng cần đọc theo cả POSIX mode lẫn thuộc tính interactive.

### 7.2. Khác với `set -o posix` sau khi vào shell

~~~bash
bash -c '
    printf "before: "
    if shopt -oq posix; then printf "posix\n"; else printf "bash-default\n"; fi

    set -o posix

    printf "after: "
    if shopt -oq posix; then printf "posix\n"; else printf "bash-default\n"; fi
'
~~~

Kết quả thông thường nếu không có `POSIXLY_CORRECT` và startup file thay đổi mode:

~~~text
before: bash-default
after: posix
~~~

Nếu process **đã** được bật POSIX mode từ environment, cả hai có thể in `posix`. Ví dụ này kiểm tra **mode hiện hành**, không xác nhận startup file nào đã được đọc.

### 7.3. POSIXLY_CORRECT là biến có tác dụng lúc khởi động

~~~bash
# Khởi chạy một process con trong môi trường có POSIXLY_CORRECT:
POSIXLY_CORRECT=1 bash -c '
    if shopt -oq posix; then
        printf "%s\n" "POSIX mode is enabled"
    fi
'
~~~

Vì cách gán `NAME=value command` đưa biến vào environment của command được gọi, Bash con bắt đầu với `POSIXLY_CORRECT`. Trong hệ thống CI, hãy kiểm tra environment **thực tế** thay vì suy từ terminal của người phát triển.

**Lưu ý:** `POSIXLY_CORRECT` có thể ảnh hưởng một số tiện ích Unix khác nếu được export ra môi trường. Đừng đặt nó toàn cục để giải quyết một lỗi shell cục bộ mà chưa đánh giá các command khác.

## 8. POSIX mode thay đổi gì, và không thay đổi gì?

POSIX mode của Bash không phải công tắc “chỉ cho phép cú pháp POSIX”. Nó thay đổi **một tập quy tắc ngữ nghĩa** để phù hợp hơn với POSIX, nhất là command lookup, special builtins, command substitutions và xử lý lỗi.

### 8.1. POSIX special builtins có vai trò đặc biệt

POSIX định nghĩa một nhóm *special built-in utilities*, điển hình là:

~~~text
:  .  break  continue  eval  exec  exit  export
readonly  return  set  shift  times  trap  unset
~~~

Khi Bash hoạt động trong POSIX mode, special builtins khác command thường ở những điểm quan trọng:

1. Chúng được tìm **trước shell functions** trong quá trình nhận diện command.
2. Một số lỗi của special builtin có thể làm **non-interactive shell thoát** theo quy tắc POSIX, thay vì chỉ trả status.
3. Assignment đứng trước special builtin có thể **tiếp tục có hiệu lực** trong shell sau khi builtin kết thúc.

Chính vì vậy một script dựa vào side effects của command trong Bash thường có thể có hành vi khác khi gọi Bash bằng tên `sh` hoặc bật POSIX mode.

### 8.2. Ví dụ minh họa assignment với special builtin

Chạy trong hai Bash **con**:

~~~bash
bash -c '
    unset LESSON_VALUE
    LESSON_VALUE=alpha :
    printf "default=<%s>\n" "${LESSON_VALUE-}"
'

bash --posix -c '
    unset LESSON_VALUE
    LESSON_VALUE=alpha :
    printf "posix=<%s>\n" "${LESSON_VALUE-}"
'
~~~

Trong môi trường Bash chưa bị startup/environment thay đổi tùy chọn, hành vi tiêu biểu:

~~~text
default=<>
posix=<alpha>
~~~

`:` là special builtin, `LESSON_VALUE=alpha` là assignment đứng trước nó. POSIX mode khiến assignment **tồn tại trong shell** sau builtin, trong khi Bash thông thường có thể chỉ áp assignment cho lần gọi command.

Nếu cần biến có giá trị bền vững trong script, cách rõ nhất là **gán thành một lệnh riêng**:

~~~sh
LESSON_VALUE=alpha
:
printf 'value=%s\n' "$LESSON_VALUE"
~~~

Không cố tạo “mẹo” phụ thuộc sự khác nhau của special builtins nếu không thật sự cần.

### 8.3. Command lookup có thể khác

Trong POSIX mode, special builtins được ưu tiên theo quy tắc POSIX so với shell functions. Ví dụ nếu script cố định nghĩa một function trùng tên `export`, `set` hoặc `trap` để thay đổi hoạt động, hành vi lookup có thể không giống Bash thông thường.

**Thực hành tốt:** Không đặt tên function trùng special builtins; dùng tên thể hiện nghiệp vụ như `configure_env`, `install_trap`. Điều này giúp script đọc được cả khi người khác bật POSIX mode.

### 8.4. Truyền trạng thái errexit qua command substitution

Khi dùng `set -e`, Bash thông thường có những ngữ cảnh **không kế thừa errexit vào subshell của command substitution**; Bash POSIX mode có quy tắc kế thừa khác, tương ứng với tùy chọn Bash `inherit_errexit`.

Mẫu dễ gây hiểu nhầm:

~~~bash
# Minh họa hành vi; không dùng làm cách xử lý lỗi production.
# value=$(false; printf 'fallback')
~~~

Trong một số ngữ cảnh, `false` thất bại nhưng `printf` phía sau khiến substitution trả thành công; khi errexit được kế thừa, substitution có thể kết thúc sớm. **Không dựa vào `set -e` để thay thế xử lý lỗi tường minh**:

~~~sh
if value=$(some_command); then
    printf 'received=<%s>\n' "$value"
else
    printf '%s\n' 'command failed' >&2
    exit 1
fi
~~~

`some_command` ở đây là tên lệnh minh họa cần thay bằng command có thật. Cách kiểm tra status qua `if` nói rõ điều kiện hơn việc suy từ lỗi ngầm của `set -e`.

### 8.5. Hành vi `. filename` và tìm file

Trong POSIX mode, Bash áp dụng quy tắc tìm file cho dot builtin theo POSIX thay vì những tiện ích mở rộng của Bash thông thường. Không nên dựa vào việc Bash tự tìm `./helpers.sh` khi bạn chỉ viết `. helpers.sh` và thư mục hiện tại không nằm trong `PATH`.

~~~sh
# Rõ nghĩa, kiểm soát đường dẫn:
. "./helpers.sh"
~~~

Việc `.` / `source` nạp code **vào chính shell hiện tại**, có thể sửa biến, `PATH` và traps; chỉ source file đáng tin.

### 8.6. Những gì vẫn là Bash-specific

Chạy với `bash --posix` không tự bỏ mọi tính năng Bash như:

- Indexed/associative arrays.
- `[[ ... ]]` và pattern/regex riêng của Bash.
- `shopt` và nhiều shell options mở rộng.
- Process substitution và các hình thức expansion đặc thù.
- Các builtin/tiện ích không nằm trong tập POSIX nhưng Bash vẫn hỗ trợ.

**Kết luận:** POSIX mode có nghĩa **Bash hành xử phù hợp POSIX hơn**, chứ không có nghĩa **mã nguồn chỉ dùng cú pháp POSIX**. Sự khác biệt này cực kỳ quan trọng khi học khả năng chạy script bằng `/bin/sh`.

## 9. Bảng tổng hợp startup: đọc từ trên xuống

Bảng dưới áp dụng cho **Bash phiên bản thông dụng trên Unix khi không có cấu hình cá nhân tự source chéo thêm file**, không bao gồm ngoại lệ đặc thù `sshd` hoặc runtime bên ngoài.

| Cách Bash được khởi chạy | Login? | Interactive? | Quy tắc file startup |
|---|---|---|---|
| `bash` trong terminal | Tùy cách tạo shell | Thường có | Login: profile; non-login: `~/.bashrc`. |
| `bash -c '...'` | Không | Không | `BASH_ENV` nếu được đặt. |
| `bash --login -c '...'` | Có | Không | `/etc/profile` và file profile đầu tiên trong HOME. |
| Bash dưới tên `sh` (login) | Có | Tùy | `/etc/profile`, `~/.profile`; interactive còn có thể dùng `ENV`. |
| Bash dưới tên `sh` (interactive non-login) | Không | Có | `ENV`. |
| Bash dưới tên `sh -c '...'` (non-login) | Không | Không | Không đọc startup file người dùng theo quy tắc này. |
| `bash --posix -i` | Không | Có | `ENV`. |
| `bash --posix -c '...'` | Không | Không | Không đọc `ENV` vì không interactive. |
| `bash -c 'set -o posix; ...'` | Không | Không | Quy tắc startup của Bash thường **trước** khi bật POSIX mode; `BASH_ENV` vẫn có thể đã được đọc. |

Để suy đúng, hãy hỏi tuần tự:

1. **Tên thực tế để gọi Bash là gì?** (Nếu gọi `sh`, đã xác nhận nó là Bash chưa?)
2. **Có `--posix` hoặc `POSIXLY_CORRECT` ngay lúc start không?**
3. **Shell có login không?**
4. **Shell có interactive không?**
5. **Biến `ENV` / `BASH_ENV` hiện diện và trỏ đúng file không?**
6. **Startup files có tự source file khác không?**

Chỉ cần bỏ sót một câu, giả thuyết “Bash đã đọc file X” có thể sai.

## 10. Những điểm đặc biệt khi gọi shell bằng shebang và từ chương trình khác

### 10.1. `#!/bin/sh` không có nghĩa “Bash ở chế độ sh”

~~~sh
#!/bin/sh
printf '%s\n' 'portable shell script'
~~~

Hệ điều hành chọn executable ở `/bin/sh` theo cấu hình máy. Nếu nó là dash, script chạy bằng dash; nếu là Bash, Bash có thể nhận basename `sh` và dùng quy tắc Bash invoked as sh.

Vì vậy **không dùng syntax Bash-only** khi shebang là `#!/bin/sh`:

~~~sh
# Bash-only, không phù hợp với script #!/bin/sh:
# names=(alpha beta)
# [[ $value == a* ]]
# source ./helpers.sh
~~~

Ưu tiên cú pháp POSIX tương ứng:

~~~sh
case $value in
    a*) printf '%s\n' 'starts with a' ;;
esac

. "./helpers.sh"
~~~

### 10.2. `#!/usr/bin/env bash` yêu cầu Bash, không yêu cầu POSIX mode

~~~bash
#!/usr/bin/env bash
names=(alpha beta)
printf '%s\n' "${names[0]}"
~~~

Đây là cú pháp Bash, không portable POSIX. `/usr/bin/env` tìm `bash` theo môi trường/`PATH` và có thể không ở vị trí trên mọi hệ; script có thể bị ảnh hưởng bởi môi trường được cung cấp bởi service, CI hoặc container. Nếu dùng tính năng Bash, hãy yêu cầu Bash có chủ đích và ghi rõ dependency.

### 10.3. Chạy `sh script.sh` có thể bỏ qua shebang của file

Giả sử một file có `#!/usr/bin/env bash` nhưng chứa Bash arrays. Lời gọi:

~~~sh
# Ví dụ diễn giải:
# sh ./script.sh
~~~

đã chọn **interpreter từ command line**; shebang trong nội dung script chỉ còn là dòng comment đối với shell đó. Trên hệ `sh` là dash, script có thể lỗi ngay.

Muốn theo shebang (và file được phép thực thi), dùng `./script.sh`; hoặc chạy rõ `bash ./script.sh` nếu bạn thực sự muốn Bash. Tránh sửa quyền file bài học thật chỉ để thử.

### 10.4. `bash script.sh` cũng không giống `source script.sh`

| Cách dùng | Process / môi trường | Hệ quả |
|---|---|---|
| `bash ./script.sh` | Bash mới chạy nội dung file. | Biến nội bộ không truyền ngược shell cha. |
| `sh ./script.sh` | Shell do tên `sh` trỏ đến. | Có thể không phải Bash; startup rules khác. |
| `. ./script.sh` | Chạy code ngay trong shell hiện tại. | Có thể sửa `PATH`, aliases/functions, CWD và traps của shell đang dùng. |
| `exec bash ./script.sh` | Thay process shell đang gọi bằng Bash mới. | Shell cũ không quay lại nếu exec thành công. |

Đừng source một script chỉ để “nó có thể thấy biến”. Nếu cần truyền cấu hình, thường nên dùng `export` hoặc đối số thay vì nhập toàn bộ code vào shell cha.

## 11. Cấu hình PATH, alias, function và prompt nên đặt ở đâu?

Không có **một file startup duy nhất** luôn phù hợp mọi trường hợp. Hãy xác định **mục đích cấu hình** trước:

| Loại cấu hình | Nơi thường hợp lý với Bash thông thường | Rủi ro nếu đặt sai |
|---|---|---|
| `PATH` cần dùng trong phiên đăng nhập | Profile file phù hợp với login Bash, ví dụ `~/.profile` hoặc `~/.bash_profile`. | Script chạy `sh -c` hoặc service có thể không đọc file này. |
| Alias như `ll` | `~/.bashrc` dành cho interactive Bash. | Alias không được kỳ vọng trong CI/non-interactive scripts. |
| Prompt `PS1`, màu sắc, completions | Cấu hình interactive có guard. | Lệnh in output/đòi TTY làm hỏng pipeline hoặc script không tương tác. |
| Function helper chỉ dùng cá nhân | File interactive hoặc library được source tường minh. | Không tự truyền function vào child; syntax Bash có thể không portable. |
| Cấu hình bắt buộc cho một script | Trong script, tham số, file config riêng hoặc environment **được cung cấp tường minh**. | Phụ thuộc profile cá nhân làm kết quả khó tái hiện. |
| Cấu hình service/CI | Environment do service manager/CI cung cấp hoặc file cấu hình riêng của ứng dụng. | Service không bắt buộc đọc startup files của user. |

### 11.1. Đặt cấu hình tương tác sau guard

Một phần cấu hình *mẫu* cho `~/.bashrc`:

~~~bash
# Chỉ chạy phần bên dưới trong Bash interactive.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'
# Các cấu hình completion/prompt ở đây (nếu cần).
~~~

**Không chép đè nguyên file `~/.bashrc` hiện có.** Cấu hình máy thật có thể chứa thiết lập môi trường công việc; thay file này có thể làm hỏng phiên mới. Mục tiêu ví dụ là đọc hiểu guard, không yêu cầu thay đổi máy.

### 11.2. Cấu hình PATH và thứ tự tra cứu

~~~sh
# Mẫu cấu hình, chỉ thực hiện sau khi xác minh thư mục thực.
# PATH="$HOME/.local/bin:$PATH"
# export PATH
~~~

Thư mục nằm **trước** trong `PATH` có thể được ưu tiên khi shell tìm executable. Đừng tự thêm `.` hoặc thư mục writable bởi người không đáng tin vào đầu PATH của script có quyền cao. Kiểm tra lại đường dẫn executable khi hệ thống có nhiều phiên bản công cụ.

Nếu chương trình buộc phải dùng phiên bản cụ thể, ưu tiên **đường dẫn được xác định hoặc cơ chế chọn toolchain có kiểm soát** thay vì hy vọng startup file nào đó đã sửa PATH đúng.

### 11.3. Alias không phải contract của shell script

Alias là phép thay thế ở thời điểm shell phân tích cú pháp theo quy tắc của từng shell. Nó không phải executable và không được export như environment variable thông thường.

~~~bash
# Mẫu cấu hình interactive:
alias croot='cd /'
~~~

Không viết một script CI mà nội dung phụ thuộc alias `croot` phải tự có sẵn. Thay bằng lệnh gốc như `cd /` nếu thật sự phù hợp, hoặc dùng function/script độc lập được cung cấp rõ.

### 11.4. Function Bash và tính portable

~~~bash
# Hàm này dùng syntax POSIX function dạng name() { ...; }.
say_message() {
    printf '%s\n' "$1"
}
~~~

Syntax function bên trên có thể dùng trong POSIX sh, nhưng không tự mang theo function khi tạo process con. Nếu Bash có cơ chế export function riêng, đó **không** phải contract portable cho dash/ash và có hệ quả bảo mật khi import code từ environment.

### 11.5. Không dùng `.bashrc` làm database cấu hình chung

Nếu ứng dụng chỉ cần `APP_MODE`, `LOG_LEVEL` hoặc đường dẫn dữ liệu, tốt hơn là có:

~~~sh
APP_MODE=staging
export APP_MODE
exec /path/to/your-application
~~~

Đây là mẫu launcher lý thuyết; `/path/to/your-application` không phải executable thật. Nguồn giá trị có thể là biến CI, file config hoặc secret manager được quản lý. Không nên source toàn bộ file tương tác để lấy một biến, vì file đó có thể chạy lệnh và tạo side effects.

## 12. SSH, cron, systemd, container và CI: startup dễ khác terminal

### 12.1. Môi trường terminal và môi trường automation khác nhau

~~~text
Terminal cá nhân
  -> login Bash đọc profile?
  -> profile tự source ~/.bashrc?
  -> PATH, alias, function, prompt

CI hoặc service manager
  -> process với environment được chuẩn bị riêng
  -> shell -c hoặc executable trực tiếp
  -> thường KHÔNG đọc startup files của terminal
  -> PATH và biến phải được cung cấp riêng
~~~

Không suy rằng vì `node`, `python` hoặc `java` chạy được trong terminal, chúng sẽ có cùng version khi chạy trong một job không tương tác.

### 12.2. SSH không có một quy tắc startup duy nhất

Lệnh:

~~~sh
# Chỉ là dạng sử dụng; không yêu cầu thực sự kết nối:
# ssh host.example 'command -v bash; command -v sh'
~~~

có thể chạy qua shell của tài khoản từ xa và cơ chế remote command do SSH server lựa chọn. Bash có ngoại lệ riêng khi phát hiện một số phiên non-interactive từ network daemon, nhưng ngoại lệ đó không áp dụng cho mọi shell/server và **không được bảo đảm nếu Bash được gọi tên sh**.

Khi cần kết quả tái hiện, sử dụng shebang/interpreter rõ, cấu hình environment ngay trong job hoặc gọi executable qua đường dẫn chính xác.

### 12.3. Cron và systemd

Một cron job thường có environment khác terminal; cú pháp lệnh được chạy bằng shell do cron chọn/cấu hình, không mặc định đọc `~/.bashrc` của người dùng. Một systemd service có `ExecStart=` là cơ chế khởi tạo process riêng; nó cũng không mặc định khởi chạy “login Bash” để đọc profile cá nhân.

Hãy cung cấp `PATH` và biến cấu hình bằng phương thức chính thức của scheduler/service manager hoặc script launcher đã kiểm tra. Nếu lệnh Bash-specific, xác định rõ Bash thực sự được dùng.

### 12.4. Dockerfile shell form và exec form

~~~dockerfile
# Shell form: thường được thực hiện qua shell mặc định của image.
RUN printf '%s\n' hello

# Exec form: tránh bước shell phân tích cú pháp của dòng tương ứng.
CMD ["/opt/app/bin/server", "--foreground"]
~~~

Trên các Linux image thông dụng, shell form thường liên quan `/bin/sh -c`, **không bảo đảm Bash**. Hình thức exec form chạy command trực tiếp, nên **không có file Bash startup nào được đọc chỉ vì Dockerfile dùng exec form**.

Muốn tính năng Bash trong Dockerfile shell form, có thể cấu hình interpreter rõ theo công cụ/build system, nhưng đừng tự giả định mọi image có `/bin/bash`.

### 12.5. Tiến trình con không tự thừa hưởng alias hoặc shell option

Một process con thừa hưởng **environment variables** và một số trạng thái OS theo quy tắc tạo process; nó không tự thừa hưởng toàn bộ alias, non-exported shell variables, functions hoặc cấu hình mà terminal Bash đang giữ.

Một số cơ chế riêng của Bash có thể truyền options/functions theo environment, nhưng **không portable và không nên trở thành dependency vô hình** của script thực tế.

## 13. Bảo mật và độ tin cậy của startup files

### 13.1. `BASH_ENV` và `ENV` là đường dẫn tới code thực thi

Hai biến này không phải config data thuần túy. File được chúng chỉ tới có thể chứa **lệnh shell thực thi với quyền của process** đang khởi động:

~~~text
BASH_ENV=/some/file bash -c 'do_work'
                     |
                     +-- Bash đọc /some/file khi đủ điều kiện
                     |      |
                     |      +-- mọi lệnh trong file có thể chạy
                     |
                     +-- sau đó mới chạy do_work
~~~

Vì vậy **không tin** biến `BASH_ENV` / `ENV` hoặc đường dẫn startup được lấy từ nguồn không đáng tin khi khởi chạy script có quyền cao. Ngay cả output phụ ở startup file cũng có thể phá parser đọc stdout.

### 13.2. Quyền file và đường dẫn

Nếu startup file hoặc thư mục chứa nó writable bởi người khác, nội dung có thể bị sửa trước khi shell mở. Đặc biệt nguy hiểm khi launcher chạy với quyền cao hơn shell tạo biến môi trường.

Trong vận hành, hãy kiểm tra quyền sở hữu, ACL, thư mục cha, PATH và cơ chế isolation. Không dùng script giảng dạy để thay ownership/permission của profile thật; thao tác đó cần chính sách quản trị riêng.

### 13.3. Tránh output không mong muốn trong startup

Một file startup có:

~~~sh
printf '%s\n' 'Welcome!'
~~~

có thể khiến một script mong đợi **stdout chỉ là JSON** gặp lỗi parse nếu startup được thực thi trong quá trình chạy. Những lệnh in chào mừng, thông báo cập nhật hoặc khởi tạo prompt chỉ nên ở nhánh interactive thích hợp.

### 13.4. Tính tái lập quan trọng hơn tiện nghi

Một script chạy tốt khi được cung cấp environment rõ ràng, phiên bản executable đã chọn và lỗi được kiểm tra thì dễ debug hơn script yêu cầu người dùng đăng nhập mở terminal “cho PATH có đủ” trước khi chạy.

Hãy ghi rõ dependency:

~~~text
Interpreter: /bin/sh (POSIX) hoặc Bash với phiên bản cụ thể
Mode: ordinary Bash / invoked as sh / POSIX mode
Inputs: arguments, environment variables, config file
Executable lookup: absolute paths hoặc PATH được kiểm soát
Startup reliance: none / explicitly documented
~~~

Không lưu password/token trong file profile chỉ vì nó có thể được source. Dùng phương thức lưu trữ/bàn giao secret phù hợp với môi trường.

## 14. Đối chiếu nhanh với PowerShell

PowerShell có **cơ chế profile riêng**; không đọc `~/.bashrc` hoặc `~/.profile` để khởi tạo như Bash. Thêm nữa, PowerShell không có POSIX mode tương đương Bash `--posix`.

| Nhu cầu | Bash | PowerShell |
|---|---|---|
| Cấu hình người dùng cho phiên shell | `~/.bashrc` hoặc profile files tùy login/interactive. | Profile script được tham chiếu qua `$PROFILE`; có các phạm vi user/host. |
| Bỏ qua profile khi gọi shell mới | `--noprofile` / `--norc` theo loại startup. | `pwsh -NoProfile` hoặc `powershell.exe -NoProfile`. |
| Chạy một command không tương tác | `bash -c '...'` | `pwsh -NoProfile -Command '...'` (ở nơi có pwsh). |
| POSIX compatibility mode | `--posix` / `set -o posix`. | Không có cơ chế tương đương trực tiếp. |
| Đọc biến environment | `$PATH`, `$HOME`. | `$env:PATH`, `$env:HOME` theo nền tảng. |
| Kiểm tra shell đang chạy | `BASH_VERSION`, `shopt` và startup context. | `$PSVersionTable` và host/session context. |

### 14.1. Kiểm tra PowerShell mà không sửa profile

~~~powershell
$PSVersionTable.PSVersion
$PROFILE
$env:PATH
~~~

`$PROFILE` thường mô tả vị trí profile script ứng với host/session, nhưng **có đường dẫn không có nghĩa file tồn tại hoặc đã được nạp**. Đừng sửa profile chỉ để thực hiện bài học này.

### 14.2. Không đánh đồng -NoProfile với -NonInteractive

`-NoProfile` có mục tiêu **không nạp profile**. `-NonInteractive` điều chỉnh hành vi không tương tác của process PowerShell. Đây không phải cùng một khái niệm; khi cần process CI không phụ thuộc profile cá nhân, hãy ghi rõ tùy chọn và environment/command thay vì chỉ đoán từ terminal host.

### 14.3. Tên sh.exe trên Windows vẫn cần xác minh

Một người dùng Windows có thể có `sh.exe` do Git for Windows, MSYS2 hoặc Cygwin cài đặt; một lệnh `sh` trong `PATH` có thể là một công cụ khác hoàn toàn `powershell.exe` hoặc `pwsh.exe`. Không chạy lệnh Bash-only trong PowerShell và cho rằng startup file Bash sẽ được đọc chỉ vì cùng mở từ một terminal.

## 15. Chẩn đoán Bash đang chạy dưới mode nào

### 15.1. Một đoạn quan sát chỉ đọc

Đoạn sau chỉ dùng Bash builtins và không sửa startup files:

~~~bash
printf 'argv0=%s\n' "$0"
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"

case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi

if shopt -oq posix; then
    printf '%s\n' 'posix-mode=yes'
else
    printf '%s\n' 'posix-mode=no'
fi
~~~

Đoạn này phải chạy **bên trong Bash**, vì `BASH_VERSION` và `shopt` không portable POSIX. Nếu bạn chưa biết `sh` có phải Bash hay không, hãy bắt đầu bằng đoạn portable:

~~~sh
printf 'argv0=<%s> flags=<%s>\n' "$0" "$-"
printf 'bash-version=<%s>\n' "${BASH_VERSION-}"
~~~

`$0` là tên mà shell/script biết về lần gọi, không phải công cụ xác thực tệp executable tuyệt đối. Trong script, `$0` có thể là đường dẫn script thay vì tên interpreter.

### 15.2. Một quy trình điều tra từng bước

Khi script chạy khác terminal, có thể kiểm tra theo thứ tự:

1. **Interpreter:** Shebang và command gọi thực tế là gì? `sh` có phải Bash không?
2. **Tên gọi:** Bash được gọi qua basename `bash` hay `sh`?
3. **Kiểu phiên:** Login? Interactive? Kiểm tra `$-` và `shopt -q login_shell` nếu là Bash.
4. **POSIX mode:** `shopt -oq posix` cho biết trạng thái hiện hành.
5. **Environment:** Kiểm tra **sự hiện diện và đường dẫn** của `BASH_ENV`/`ENV` mà không tự in nội dung bí mật.
6. **Startup files:** File phù hợp có tồn tại/đọc được không, nó có source file khác không?
7. **Executable resolution:** `command -v TOOL` tìm bản nào trong PATH của chính process đó?
8. **Status:** Nếu thất bại, đọc `$?` ngay sau lệnh liên quan, phân biệt lỗi command và lỗi startup.

### 15.3. Kiểm tra presence mà không dump toàn bộ biến

~~~sh
if [ "${BASH_ENV+x}" = x ]; then
    printf '%s\n' 'BASH_ENV is set'
else
    printf '%s\n' 'BASH_ENV is not set'
fi

if [ "${ENV+x}" = x ]; then
    printf '%s\n' 'ENV is set'
else
    printf '%s\n' 'ENV is not set'
fi
~~~

Mẫu `[ "${VARIABLE+x}" = x ]` dùng parameter expansion POSIX để kiểm tra biến **đã được đặt hay chưa**, khác với kiểm tra **giá trị có rỗng không**. Nó cũng tránh phụ thuộc toán tử `[[ -v NAME ]]` chỉ có ở các phiên bản Bash mới.

Tránh in nguyên nội dung các biến environment có thể chứa thông tin nhạy cảm. Chỉ xem đường dẫn khi thực sự cần, và bảo đảm log được kiểm soát.

### 15.4. Không dùng set -x bừa bãi để tìm lỗi startup

`set -x` có thể in các command và đối số sau expansion ra stderr, bao gồm token hoặc đường dẫn cá nhân. Trong CI/log chia sẻ, hãy dùng ví dụ tối thiểu với dữ liệu giả để đối chiếu mode và file startup trước; nếu bật tracing, phải có phạm vi hẹp và che secret.

### 15.5. Vì sao chỉ nhìn `ps` đôi khi chưa đủ?

Process title và argv có thể cho biết chương trình đang chạy, nhưng không bảo đảm bạn nhìn ra mọi startup file đã được source hay trạng thái `set -o posix` hiện hành. Một process có thể thay shell mode **sau lúc khởi động**; cách quan sát tin cậy hơn là chạy phép kiểm tra trong đúng process/shell cần chẩn đoán.

## 16. Lỗi thường gặp và cách sửa

### 16.1. “`~/.bashrc` có PATH mới, nhưng script `sh` không thấy”

**Nguyên nhân:** `sh` có thể là dash hoặc Bash invoked as sh; non-interactive sh không tự đọc `.bashrc`. **Cách sửa:** Truyền PATH tường minh vào job/script hoặc chọn Bash đúng nếu thật sự cần.

### 16.2. “`BASH_ENV` được đặt nhưng `sh -c` bỏ qua”

**Nguyên nhân:** Tên `sh` dùng quy tắc startup riêng; nhiều hệ `sh` không phải Bash. **Cách sửa:** Không dựa vào BASH_ENV cho script POSIX; nếu dùng Bash thì gọi `bash` rõ.

### 16.3. “Đặt ENV nhưng `bash --posix -c` không đọc”

**Nguyên nhân:** Đây là shell **non-interactive**. Quy tắc `ENV` của Bash POSIX mode áp dụng cho interactive shell. **Cách sửa:** Cung cấp config rõ trong command/job; không ép nó đọc startup interactive.

### 16.4. “Bash login không đọc `~/.bashrc`”

**Nguyên nhân:** Login Bash đọc profile files. **Cách sửa:** Nếu cần, file profile của bạn có thể chủ động source `.bashrc` với guard an toàn; không giả định Bash tự làm điều đó.

### 16.5. “Sửa `~/.bash_profile` mà Bash invoked as sh không thay đổi”

**Nguyên nhân:** Bash với tên `sh` theo login rules thường dùng `~/.profile`, không dùng danh sách Bash profile. **Cách sửa:** Kiểm tra shell thực và startup mapping, không sửa hàng loạt dotfiles để thử.

### 16.6. “Cùng Bash binary nhưng `bash` và symlink `sh` khác nhau”

**Nguyên nhân:** Bash nhận diện **tên gọi** để chọn startup behavior, sau đó vào POSIX mode khi invoked as sh. **Cách sửa:** Đừng coi symlink đổi tên executable là một chi tiết vô nghĩa.

### 16.7. “`bash --posix` vẫn chạy được `[[ ... ]]`”

**Nguyên nhân:** POSIX mode không loại bỏ toàn bộ Bash extensions. **Cách sửa:** Đánh giá portability bằng shell thực cần hỗ trợ, không dùng việc chạy được trong Bash POSIX mode làm chứng cứ.

### 16.8. “Script chạy được bằng `bash script` nhưng lỗi với `sh script`”

**Nguyên nhân:** Script chứa syntax Bash-only hoặc phụ thuộc startup Bash; `sh` chọn interpreter khác. **Cách sửa:** Chọn đúng shebang và interpreter hoặc viết lại thành POSIX syntax.

### 16.9. “`bash --posix` khác `bash -c 'set -o posix'`”

**Nguyên nhân:** `--posix` có hiệu lực **khi startup**, còn `set -o posix` chạy sau giai đoạn chọn file khởi động. **Cách sửa:** Kiểm tra mode tại thời điểm cần chạy và ghi rõ mục đích thay đổi.

### 16.10. “Assignment trước `:` có lúc còn, có lúc mất”

**Nguyên nhân:** POSIX special builtin semantics khác Bash thông thường. **Cách sửa:** Nếu cần giá trị tồn tại, gán bằng một lệnh riêng thay vì phụ thuộc hiệu ứng của assignment prefix.

### 16.11. “`set -e` trong command substitution xử lý khác”

**Nguyên nhân:** Bash POSIX mode có khác biệt về kế thừa `errexit`. **Cách sửa:** Kiểm tra status bằng `if command; then...else...fi` khi xử lý lỗi bắt buộc.

### 16.12. “Script chạy trong SSH nhưng không chạy ở cron”

**Nguyên nhân:** Interpreter, interactive status, environment và startup logic khác nhau; SSH còn có trường hợp riêng. **Cách sửa:** Log ngắn mode/PATH trên dữ liệu không nhạy cảm và thiết lập rõ trong job.

### 16.13. “Dockerfile RUN dùng `[[ ... ]]` bị syntax error”

**Nguyên nhân:** Shell form thường dùng `/bin/sh -c`; shell đó có thể không phải Bash. **Cách sửa:** Dùng cú pháp POSIX trong RUN hoặc chỉ định interpreter rõ khi yêu cầu Bash.

### 16.14. “Alias chạy được ở terminal nhưng không chạy trong script”

**Nguyên nhân:** Alias không được export và non-interactive Bash không mặc định hoạt động như interactive shell. **Cách sửa:** Dùng command/function được cung cấp minh bạch, không coi alias là API.

### 16.15. “Startup file in lời chào làm hỏng output của chương trình”

**Nguyên nhân:** File được source lúc shell non-interactive khởi động và in ra stdout. **Cách sửa:** Chuyển output/prompt sang nhánh interactive, kiểm tra lại đường đi `BASH_ENV`.

### 16.16. “`source helpers.sh` chạy trong Bash nhưng `sh` báo không có lệnh”

**Nguyên nhân:** `source` là tên builtin phổ biến ở Bash, không phải syntax POSIX `sh`. **Cách sửa:** Nếu cần portable, dùng `. ./helpers.sh` và kiểm soát path.

### 16.17. “File helpers được source ở Bash, nhưng không tìm thấy trong POSIX mode”

**Nguyên nhân:** Quy tắc tìm file của `.` có thể thay đổi. **Cách sửa:** Nêu đường dẫn rõ `. "./helpers.sh"` thay vì hy vọng shell tự tìm thư mục hiện tại.

### 16.18. “Sửa profile thật để thử rồi không vào được phiên Bash mới”

**Nguyên nhân:** File startup có lệnh sai, `exit`/`exec` không phù hợp, hoặc gán PATH phá command lookup. **Cách sửa:** Thử bằng HOME/workspace riêng, giữ backup theo quy trình quản trị trước khi sửa file thật, và chỉ thay đổi từng đoạn đã kiểm chứng.

### 16.19. “Đặt POSIXLY_CORRECT toàn cục rồi công cụ khác thay đổi hành vi”

**Nguyên nhân:** Đây là environment variable có thể được nhiều tiện ích hiểu. **Cách sửa:** Đặt phạm vi một command hoặc process cụ thể, không áp toàn bộ máy nếu không có chủ đích.

### 16.20. “Sửa ~/.bashrc rồi current shell không thay đổi”

**Nguyên nhân:** Sửa file trên đĩa không tự thay nội dung **shell đã khởi động**. **Cách sửa:** Mở một shell phù hợp để kiểm tra; nếu thật sự cần source lại, chỉ source nội dung đáng tin và hiểu side effects. Tránh source lại cả file trong script production.

## 17. Lab 1: BASH_ENV trong Bash thường và Bash --posix

**Mục tiêu:** Quan sát khác biệt startup file của **hai Bash non-interactive** bằng một script không truy cập mạng, không sửa file profile thật và không thay đổi shell cha.

**Điều kiện:** Một hệ Unix có Bash, POSIX sh, `mkdir` và `cat`. Chạy tại thư mục mà bạn có quyền tạo file. Thư mục `bash-startup-lab` phải **chưa tồn tại**; nếu đã có, chọn workspace khác, không xóa nội dung cũ.

### 17.1. Tạo dữ liệu và chạy hai process con

~~~sh
(
    if [ -e './bash-startup-lab' ] || [ -L './bash-startup-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './bash-startup-lab' || exit 1
    cd './bash-startup-lab' || exit 1

    cat > './bash-env.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-BASH_ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'startup-file=BASH_ENV'
STARTUP

    cat > './posix-env.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'startup-file=ENV'
STARTUP

    # Chỉ tác động subshell của lab, không sửa environment shell cha.
    unset POSIXLY_CORRECT LAB_STARTUP_MARKER

    printf '%s\n' '--- ordinary bash -c ---'
    BASH_ENV="$PWD/bash-env.sh" bash -c '
        if shopt -oq posix; then mode=posix; else mode=default; fi
        printf "mode=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '

    printf '%s\n' '--- bash --posix -c ---'
    BASH_ENV="$PWD/bash-env.sh" ENV="$PWD/posix-env.sh" bash --posix -c '
        if shopt -oq posix; then mode=posix; else mode=default; fi
        printf "mode=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '
)
~~~

### 17.2. Kết quả dự kiến

~~~text
--- ordinary bash -c ---
startup-file=BASH_ENV
mode=default marker=<from-BASH_ENV>
--- bash --posix -c ---
mode=posix marker=<>
~~~

Trong trường hợp Bash đúng hành vi mô tả và không có yếu tố môi trường đặc biệt ngoài lab, Bash thông thường đọc `BASH_ENV`, còn non-interactive Bash khởi động trong POSIX mode không đọc `BASH_ENV` hoặc `ENV`.

### 17.3. Tại sao kết quả lại khác?

1. Cả hai là **Bash executable**, không phải dash/ash.
2. Lệnh đầu khởi động Bash trong **mode thường**, non-interactive; nó thấy `BASH_ENV` và source file mẫu.
3. Lệnh thứ hai có `--posix` từ lúc startup; `ENV` chỉ là startup source cho **interactive POSIX Bash**, nên không được đọc ở đây.
4. Các biến `LAB_STARTUP_MARKER` không tự tồn tại trong shell cha sau khi Bash con thoát.
5. Lab không sửa `~/.bashrc`, `~/.profile` hoặc `PATH` của user.

### 17.4. Bài tập mở rộng có đáp án

1. **Đổi `BASH_ENV` thành một đường dẫn không tồn tại.** Có còn dòng `startup-file=BASH_ENV` không? Không; Bash không thể đọc file mẫu đó.
2. **Bỏ `--posix` ở lệnh thứ hai.** Nếu `BASH_ENV` vẫn có giá trị, kết quả có thể đọc file nào? File `bash-env.sh` theo quy tắc Bash thường.
3. **Thêm `set -o posix` vào đầu command của Bash thường.** Có làm Bash không còn đọc `BASH_ENV` trước đó không? Không; giai đoạn startup đã diễn ra.
4. **Bỏ `unset POSIXLY_CORRECT` ở đầu lab.** Nếu môi trường cha đang export biến này thì điều gì thay đổi? Bash tưởng là “thường” có thể bắt đầu trong POSIX mode, nên kết quả không còn như bảng dự kiến.
5. **Vì sao file startup được in lên stdout?** Vì nội dung file mẫu có lệnh `printf`; đây là minh họa chủ ý, không phải lời khuyên in thông báo trong BASH_ENV thật.

**Tiêu chí đạt:** Giải thích được vì sao cùng `bash -c` nhưng thêm `--posix` làm thay đổi startup file, và vì sao thêm `set -o posix` sau startup không có tác dụng hồi tố.

## 18. Lab 2: Gọi cùng Bash bằng tên sh thông qua symlink riêng

**Mục tiêu:** Tạo một symlink tên `sh` tới Bash ngay trong workspace lab, rồi xác nhận **Bash invoked as sh** bật POSIX mode và bỏ qua `BASH_ENV` khi chạy non-interactive. Bài không thay `/bin/sh` của hệ điều hành.

### 18.1. Trước khi chạy

Lab yêu cầu Unix có `ln -s` và Bash được tìm qua `PATH`. Không áp dụng nguyên xi trên Windows native nếu môi trường không hỗ trợ symlink Unix. Chạy tại workspace có quyền ghi và không có thư mục `bash-sh-name-lab`.

### 18.2. Thực hành

~~~sh
(
    if [ -e './bash-sh-name-lab' ] || [ -L './bash-sh-name-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    bash_path=$(command -v bash) || exit 1
    case $bash_path in
        /*) : ;;
        *)
            printf '%s\n' 'ERROR: bash path is not absolute' >&2
            exit 1
            ;;
    esac

    mkdir './bash-sh-name-lab' || exit 1
    cd './bash-sh-name-lab' || exit 1

    ln -s "$bash_path" './sh' || exit 1

    cat > './startup-test.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-BASH_ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'unexpected BASH_ENV startup was read'
STARTUP

    unset POSIXLY_CORRECT LAB_STARTUP_MARKER

    printf '%s\n' '--- called as bash ---'
    BASH_ENV="$PWD/startup-test.sh" bash -c '
        if shopt -oq posix; then mode=on; else mode=off; fi
        printf "posix=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '

    printf '%s\n' '--- same binary called with basename sh ---'
    BASH_ENV="$PWD/startup-test.sh" "$PWD/sh" -c '
        if shopt -oq posix; then mode=on; else mode=off; fi
        printf "posix=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '
)
~~~

### 18.3. Kết quả dự kiến

~~~text
--- called as bash ---
unexpected BASH_ENV startup was read
posix=off marker=<from-BASH_ENV>
--- same binary called with basename sh ---
posix=on marker=<>
~~~

Nếu `bash` trên hệ thống thực là một wrapper thay vì executable Bash trực tiếp, hoặc build Bash có hành vi đặc thù, cần kiểm tra lại giả thiết về symlink trước khi dựa vào output. Lab hướng tới trường hợp thông thường: **symlink `./sh` được thực thi như Bash dưới basename `sh`**.

### 18.4. Tại sao lab này không thử thay /bin/sh?

Đổi symlink hệ thống `/bin/sh` có thể thay interpreter của nhiều script quản trị, package manager hoặc boot scripts. Chỉ cần **đổi tên được dùng lúc gọi executable** ở phạm vi thư mục lab đã đủ quan sát hành vi, không có lý do sửa cấu hình OS.

### 18.5. Câu hỏi thực hành

1. **Hai lệnh đều có cùng `BASH_ENV`. Vì sao chỉ lần gọi đầu đọc nó?** Vì quy tắc startup phụ thuộc tên gọi `bash`/`sh`, không chỉ binary.
2. **Vì sao có `BASH_VERSION` trong `./sh` dù đang POSIX mode?** Vì POSIX mode không đổi danh tính executable Bash.
3. **Nếu thực thi `/bin/sh` thay vì `./sh` thì sao?** Kết quả phụ thuộc executable/symlink của hệ thống, có thể hoàn toàn không phải Bash.
4. **Nếu dùng `bash --posix -c` thay vì symlink?** Cùng có POSIX mode lúc command chạy, nhưng startup path/mốc bật mode có khác biệt với Bash invoked as sh.
5. **Vì sao không dùng test này để xác minh mã nguồn POSIX-portable?** Vì Bash trong POSIX mode vẫn có thể chấp nhận Bash-only syntax.

## 19. Lab 3 tùy chọn: ENV với Bash interactive POSIX

Đây là lab **tùy chọn** cho người đang dùng terminal Unix thực. `-i` khởi chạy Bash interactive; khi môi trường không có TTY, Bash có thể in cảnh báo job control. Điều này không làm thay đổi nguyên tắc `ENV`, nhưng có thể khiến output khác mẫu.

### 19.1. Chuẩn bị một file trong thư mục riêng

Chỉ thực hiện nếu chưa có thư mục `bash-interactive-env-lab`:

~~~sh
(
    if [ -e './bash-interactive-env-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './bash-interactive-env-lab' || exit 1
    cd './bash-interactive-env-lab' || exit 1

    cat > './env-init.sh' <<'STARTUP'
LAB_INTERACTIVE_MARKER='from-ENV'
export LAB_INTERACTIVE_MARKER
printf '%s\n' 'interactive startup-file=ENV'
STARTUP

    ENV="$PWD/env-init.sh" bash --posix -i -c '
        printf "marker=<%s>\n" "${LAB_INTERACTIVE_MARKER-}"
    '
)
~~~

### 19.2. Output điển hình

~~~text
interactive startup-file=ENV
marker=<from-ENV>
~~~

Nếu không có TTY, shell có thể in thêm warning về terminal/job control lên stderr. **Không** chỉnh sửa `/etc/profile`, `~/.bashrc` hay đặt `ENV` toàn cục để hoàn thành lab.

### 19.3. Biến thể để tự suy luận

- Giữ `ENV` nhưng bỏ `-i`. Khi non-interactive, file mẫu còn được đọc không? Theo quy tắc này: **không**.
- Thử Bash thông thường interactive non-login có `ENV` nhưng không `--posix`. Nó dùng `ENV` như POSIX mode không? **Không**, nó thường xét `~/.bashrc`.
- Chạy Bash với `--posix` rồi sau đó `set +o posix`. Điều này có khiến nó đọc lại `~/.bashrc` không? **Không**; startup đã hoàn tất.

**Tiêu chí đạt:** Phân biệt biến `ENV` dành cho interactive POSIX startup với `BASH_ENV` dành cho Bash thường non-interactive, không làm thay đổi dotfiles thật.

## 20. Câu hỏi tự kiểm tra

1. Vì sao `/bin/sh` không mặc nhiên là Bash trên mọi Unix/Linux?
2. Nếu `sh` thực sự là dash, `BASH_VERSION` có cho biết Bash hay không?
3. Bash được gọi bằng basename `sh` có thực sự là cùng binary Bash không?
4. Khi Bash được gọi tên `sh`, POSIX mode được bật trước hay sau quy tắc startup riêng của sh?
5. `bash --posix` và `bash -c 'set -o posix'` khác nhau ở thời điểm nào?
6. `POSIXLY_CORRECT` có vai trò gì khi Bash khởi động?
7. `--posix` có loại bỏ toàn bộ Bash extensions như arrays và `[[ ... ]]` không?
8. Vì sao test chạy thành công với `bash --posix` chưa chứng minh script portable với dash?
9. Login shell có bắt buộc là interactive shell không?
10. `$-` chứa ký tự nào thường cho biết Bash interactive?
11. Làm sao kiểm tra một process Bash hiện tại là login shell?
12. Bash login thường chọn bao nhiêu file trong nhóm `~/.bash_profile`, `~/.bash_login`, `~/.profile`?
13. Bash interactive non-login thường đọc file nào?
14. Bash non-interactive thông thường có thể đọc file nào qua environment?
15. `BASH_ENV` có được tìm qua các thư mục `PATH` không?
16. Vì sao Bash login đôi khi có alias được đặt trong `.bashrc` dù Bash không tự đọc file đó?
17. Bash được gọi tên `sh` trong login shell thường xét profile nào?
18. Bash invoked as sh interactive non-login sử dụng biến nào để chọn startup file?
19. Bash invoked as sh non-interactive non-login có tự đọc `ENV` không?
20. Bash bắt đầu bằng `--posix -c` có đọc `ENV` chỉ vì biến được đặt không?
21. Khi nào `ENV` được dùng trong Bash POSIX mode?
22. Vì sao `set -o posix` sau startup không khiến Bash tự đọc lại startup file?
23. POSIX special builtins khác command thường ở những điểm nào?
24. Vì sao `LESSON_VALUE=alpha :` có thể để lại biến ở POSIX mode nhưng khác trong Bash thường?
25. Tại sao không nên phụ thuộc vào `set -e` trong command substitution để xử lý lỗi bắt buộc?
26. `. ./helpers.sh` khác `. helpers.sh` về độ rõ của đường dẫn như thế nào?
27. `#!/bin/sh` và `#!/usr/bin/env bash` đặt yêu cầu khác gì lên môi trường chạy?
28. Vì sao `sh ./script.sh` có thể bỏ qua ý định của shebang trong script?
29. `source` có phải tên builtin portable POSIX không?
30. Alias và function Bash có tự truyền vào child process giống exported environment variables không?
31. Vì sao CI/cron/systemd thường không có cùng PATH với terminal cá nhân?
32. Dạng Dockerfile shell form có mặc định chạy Bash không?
33. Trường hợp SSH có thể đọc `~/.bashrc` khác Bash non-interactive bình thường như thế nào?
34. Vì sao source toàn bộ `~/.bashrc` trong script backend có thể gây lỗi?
35. Rủi ro bảo mật của `BASH_ENV` hoặc `ENV` trỏ đến file không đáng tin là gì?
36. Vì sao không nên thay symlink `/bin/sh` để thử bài học?
37. Tại sao lab dùng symlink tên `sh` trong workspace thay vì đổi hệ thống?
38. Bash `--noprofile` và `--norc` có cùng tác dụng không?
39. Trong PowerShell, `-NoProfile` có tương đương với POSIX mode không?
40. Khi Bash đã khởi động, cách nào an toàn để kiểm tra POSIX mode hiện tại?

## 21. Đáp án gợi ý

1. `/bin/sh` là executable/symlink do hệ thống chọn; có thể là dash, ash, Bash hoặc shell khác.
2. Không; nếu thực sự là dash, không có `BASH_VERSION` do Bash cung cấp. Có thể kiểm tra `${BASH_VERSION-}` trong cú pháp POSIX.
3. Khi symlink/launcher thực sự trỏ tới Bash, có. Nhưng phải xác minh; chỉ tên `sh` không đủ.
4. Bash mô phỏng startup theo tên `sh` trước, rồi chuyển sang POSIX mode.
5. `--posix` có hiệu lực từ lúc khởi động; `set -o posix` chỉ chạy sau khi command trong shell đã bắt đầu.
6. Nếu có trong environment lúc Bash start, nó yêu cầu POSIX mode và có thể ảnh hưởng công cụ khác khi truyền tiếp.
7. Không. Bash vẫn có thể hỗ trợ nhiều extension dù đang POSIX mode.
8. Vì dash/ash không nhất thiết hiểu Bash-only syntax; chỉ kiểm thử trên shell đích mới chứng minh tính portable tương ứng.
9. Không. Login và interactive là hai thuộc tính độc lập.
10. Ký tự `i` trong `$-` ở Bash.
11. Trong Bash, dùng `shopt -q login_shell` và xem exit status.
12. Chỉ **file đầu tiên phù hợp** theo thứ tự ưu tiên, sau khi xét `/etc/profile`.
13. `~/.bashrc` theo quy tắc Bash thông thường.
14. `BASH_ENV` nếu được đặt và điều kiện startup tương ứng.
15. Không; Bash mở tên file được suy ra từ `BASH_ENV`, không tra PATH.
16. Vì file profile có thể **tự source** `.bashrc`.
17. `/etc/profile` và `~/.profile`.
18. `ENV`.
19. Không.
20. Không; startup `ENV` được dùng cho interactive Bash trong POSIX mode.
21. Khi Bash bắt đầu interactive dưới quy tắc POSIX startup thích hợp.
22. Chọn file startup chỉ diễn ra khi khởi tạo; đổi option sau đó không hồi tố.
23. Ưu tiên command lookup, cách xử lý một số lỗi và hiệu lực của assignment đứng trước special builtin.
24. POSIX mode áp dụng quy tắc assignment trước special builtin có thể tồn tại trong shell sau lệnh.
25. Vì POSIX mode và Bash thường có khác biệt về kế thừa errexit; điều kiện `if` kiểm tra status tường minh hơn.
26. Dạng có `./` xác định path tương đối rõ, tránh lệ thuộc quy tắc lookup của dot builtin.
27. Shebang `/bin/sh` yêu cầu shell của hệ thống, còn `/usr/bin/env bash` cần `env` và Bash tìm được qua PATH.
28. Vì command line đã chọn interpreter `sh`; shebang trong file lúc đó là comment đối với interpreter.
29. Không; dùng `. ./file` để tương thích POSIX.
30. Không tự động; alias không export bình thường, function Bash có cơ chế riêng không portable.
31. Chúng có entrypoint và environment do scheduler/service manager cung cấp, không bắt buộc đọc profile terminal.
32. Không; trên image Linux thường dùng `/bin/sh -c` trừ khi cấu hình khác.
33. Bash có ngoại lệ phát hiện một số network daemon/remote non-interactive invocations, nhưng không phải mọi môi trường SSH đều như nhau.
34. File có lệnh tương tác, output, `exit`, `exec`, thay đổi CWD hoặc PATH, gây side effects ngoài ý muốn.
35. Startup file có thể thực thi code với quyền của process khởi chạy, không chỉ cung cấp dữ liệu.
36. Vì có thể làm thay interpreter của script hệ thống và ảnh hưởng cả máy.
37. Đủ mô phỏng basename `sh` của Bash nhưng chỉ trong phạm vi thư mục lab.
38. Không; chúng nhắm các nhóm startup file khác nhau của Bash tùy kiểu shell.
39. Không; `-NoProfile` chỉ điều khiển việc tải profile PowerShell, không bật POSIX syntax/semantics.
40. Dùng `shopt -oq posix` ngay trong process Bash cần kiểm tra.

## 22. Checklist trước khi viết cấu hình khởi động hoặc script

| Câu hỏi | Cách hành động |
|---|---|
| **Tôi đã xác minh executable sh?** | Kiểm tra `command -v sh`, symlink và hành vi; đừng coi `/bin/sh` luôn là Bash. |
| **Có thật sự cần Bash?** | Nếu dùng arrays, `[[ ]]` hoặc tính năng Bash-only, dùng shebang/interpreter Bash rõ ràng. |
| **Script có phải POSIX-portable?** | Dùng `#!/bin/sh` và chỉ cú pháp POSIX; thử trên shell đích, không chỉ Bash POSIX mode. |
| **Bash đang được gọi tên sh?** | Áp dụng bảng startup invoked as sh và thời điểm bật POSIX mode riêng. |
| **Có bật --posix từ đầu?** | Interactive dùng `ENV`; non-interactive không tự đọc ENV. |
| **Chỉ dùng set -o posix sau startup?** | Nhớ rằng file startup đã được chọn và đọc trước khi chạy `set`. |
| **POSIXLY_CORRECT có tồn tại?** | Kiểm tra presence/nguồn và phạm vi, tránh đặt toàn cục tùy tiện. |
| **Shell là login hay interactive?** | Dùng `$-` và `shopt -q login_shell` (nếu chắc là Bash); đừng đồng nhất hai khái niệm. |
| **Tôi đặt config vào đúng file?** | Login Bash xét profile; interactive non-login Bash xét `.bashrc`; invoked as sh dùng rules khác. |
| **Một file có source file khác?** | Kiểm tra nội dung rõ ràng; đừng quy kết mọi source là hành vi mặc định của Bash. |
| **Có BASH_ENV?** | Dùng cho non-interactive Bash thường; coi đường dẫn là nguồn code đáng tin. |
| **Có ENV?** | Chỉ giả định startup ở ngữ cảnh interactive POSIX/sh phù hợp. |
| **Có command in output trong startup?** | Chuyển lời chào/prompt/completions vào nhánh interactive, tránh làm bẩn stdout script. |
| **PATH có an toàn và tái lập?** | Đặt cho đúng job/process, ưu tiên executable đã xác minh, không thêm thư mục không tin cậy ở đầu. |
| **Alias/function có thành dependency?** | Đưa logic vào script/function nguồn được load rõ ràng, không dựa alias từ terminal. |
| **Có dùng source/dot?** | Chỉ source file đáng tin; dùng đường dẫn rõ, hiểu tác động lên CWD/PATH/traps. |
| **Chạy trong cron/SSH/systemd/Docker?** | Xác định chính xác interpreter, command line, environment và cơ chế launcher. |
| **Có secret trong log hoặc startup?** | Không dump toàn bộ env hoặc bật `set -x` không kiểm soát. |
| **Có đang làm thay /bin/sh hoặc profile thật?** | Không. Thực hành bằng subshell và thư mục riêng. |
| **Đã kiểm tra ba lab?** | So sánh `bash -c` / `bash --posix -c` / Bash được gọi basename `sh`; kiểm tra ENV interactive nếu có TTY. |

### 22.1. Bảng lựa chọn cực nhanh

| Tình huống | Không nên kỳ vọng | Lựa chọn tốt hơn |
|---|---|---|
| Script `#!/bin/sh` | Bash arrays/`[[ ]]` luôn chạy. | Cú pháp POSIX và shell đích được thử nghiệm. |
| Bash interactive non-login | `~/.profile` luôn được đọc. | `~/.bashrc` cho config tương tác. |
| Bash login | `~/.bashrc` luôn tự được đọc. | Dùng profile rõ, có thể source `.bashrc` theo chủ đích. |
| Bash non-interactive thường | Alias từ terminal tự có. | Code độc lập, environment được cung cấp tường minh; `BASH_ENV` chỉ khi thực sự cần. |
| Bash invoked as sh non-interactive | `BASH_ENV` và `ENV` tự được đọc. | Config thông qua argv/env/file app riêng. |
| Bash --posix interactive | `~/.bashrc` được đọc theo mặc định. | Dùng `ENV` trong môi trường tin cậy. |
| Bash --posix -c | `ENV` được đọc vì có biến. | Truyền cấu hình rõ trong command/job. |
| Bash -c chạy rồi set -o posix | Startup file sẽ được chọn lại. | Chọn mode **trước lúc start** nếu cần ảnh hưởng startup. |
| App trong CI/container | PATH giống terminal dev. | Explicit executable/environment/dependencies. |
| PowerShell script | Đọc Bash dotfiles, hiểu POSIX mode. | Dùng profile/options PowerShell và config riêng. |

## 23. Tổng kết

**Tên dùng để gọi Bash, POSIX mode và kiểu shell là ba yếu tố riêng biệt.** Bash chạy dưới tên `bash` thường chọn `.bash_profile`/`~/.bashrc`/`BASH_ENV` tùy login/interactive; Bash được gọi tên `sh` dùng quy tắc `.profile`/`ENV` và sau startup chuyển sang POSIX mode; Bash được khởi động với `--posix` vào POSIX mode ngay từ đầu và trong ngữ cảnh interactive dùng `ENV`.

Điều quan trọng không chỉ là “file nào được đọc” mà còn là **khi nào** mode được bật. `set -o posix` không tự quay lại đọc file startup, và `bash --posix` vẫn là Bash chứ không phải một bộ kiểm tra tính portable tuyệt đối. `/bin/sh` có thể không phải Bash; shebang và cách gọi interpreter phải được chọn rõ ràng.

**Ghi nhớ cuối bài:** Đối với terminal, cấu hình tương tác ở nơi dành cho interactive shell. Đối với script, CI, service và container, hãy ưu tiên **interpreter rõ ràng, environment được kiểm soát và cấu hình độc lập khỏi dotfiles cá nhân**. Khi debug, xác minh executable → tên gọi → login/interactive → POSIX mode → startup source → PATH, theo đúng thứ tự thay vì sửa hàng loạt profile để thử.
