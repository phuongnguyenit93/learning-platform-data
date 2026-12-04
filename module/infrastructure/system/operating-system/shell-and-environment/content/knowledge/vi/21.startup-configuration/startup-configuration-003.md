# Vai trò profile, bash_profile, bash_login và bashrc

Bạn thêm một thư mục vào `PATH`, mở terminal và chạy công cụ thành công. Nhưng khi dùng cùng lệnh trong CI, qua SSH, trong một script `#!/usr/bin/env bash` hoặc qua `bash -c`, shell lại báo **`command not found`**. Một tình huống khác: alias và màu prompt hoạt động ở terminal mới nhưng không có trong login shell; hoặc cấu hình được chạy **hai lần**, làm `PATH` dài thêm mỗi khi mở phiên.

Nguyên nhân thường không nằm ở executable, mà ở **quy tắc Bash đọc các file khởi động**. Các tên `~/.profile`, `~/.bash_profile`, `~/.bash_login` và `~/.bashrc` rất giống nhau nhưng **không có cùng điều kiện được đọc**. Bash còn chịu ảnh hưởng của `/etc/profile`, biến `BASH_ENV`, cách shell được khởi chạy, shell được gọi với tên `sh`, và một số quy tắc đặc biệt ở môi trường remote.

Bài thuộc chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Người học sẽ xác định đúng file cấu hình theo loại phiên, hiểu **thứ tự ưu tiên** của các profile, đặt biến môi trường, alias, function và thiết lập tương tác vào đúng chỗ, tránh xung đột `PATH`, `source` nhầm mã, và chẩn đoán an toàn sự khác nhau giữa Bash, PowerShell và CMD.

## 1. Câu hỏi đầu tiên: shell nào, login hay không, interactive hay không?

Bash chọn file khởi động theo **chế độ gọi shell**, không đơn giản theo “đang dùng terminal” hay “đang đăng nhập máy”.

Có ba câu hỏi nền tảng:

1. **Chương trình chạy có thật là Bash không?** Lệnh `bash` khác `sh`, PowerShell, `zsh` và CMD. Shebang của script cũng rất quan trọng.
2. **Bash đó là login shell không?** *Login* là một trạng thái của shell, thường liên quan cách đăng nhập hoặc tùy chọn `--login`/`-l`; nó **không đồng nghĩa** bạn đã đăng nhập hệ điều hành.
3. **Bash đó có tương tác không?** *Interactive* thường có prompt, xử lý dòng lệnh và job control; nó khác một shell chạy script hoặc `-c` không có `-i`.

Hai thuộc tính login và interactive **độc lập về mặt khái niệm**:

| Kiểu Bash | Ví dụ điển hình | Người dùng thường kỳ vọng |
| --- | --- | --- |
| Interactive login | Một phiên terminal được cấu hình mở login shell; `bash -l` có TTY. | Thiết lập phiên đăng nhập và môi trường làm việc. |
| Interactive non-login | `bash` được gọi từ terminal Bash đang hoạt động; nhiều terminal Linux được cấu hình như vậy. | Alias, prompt, completion, hàm tương tác. |
| Non-interactive non-login | `bash ./build.sh`, `bash -c '...'`. | Chạy script có kiểm soát, không cần prompt. |
| Non-interactive login | `bash -lc '...'` hoặc `bash --login -c '...'`. | Dù không có prompt, Bash vẫn xử lý các file **login** theo quy tắc. |

**Không đoán loại shell chỉ từ giao diện.** VS Code, WSL, SSH, Docker, CI runner, terminal trên macOS/Linux và cấu hình người dùng có thể khởi chạy shell theo những chế độ khác nhau.

### 1.1. Tự kiểm tra Bash hiện tại

Trong **Bash**:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell flags: %s\n' "$-"

case $- in
  *i*) printf 'Interactive: yes\n' ;;
  *)   printf 'Interactive: no\n' ;;
esac

if shopt -q login_shell; then
  printf 'Login shell: yes\n'
else
  printf 'Login shell: no\n'
fi
```

- `$BASH_VERSION`: xác nhận phiên bản Bash ở môi trường hiện tại.
- `$-`: chứa các cờ chế độ shell; chữ `i` cho biết Bash interactive.
- `shopt -q login_shell`: kiểm tra trạng thái login shell mà **không** phải parse prompt.
- Mã thoát của `shopt -q` được xử lý bằng `if`; nonzero khi tùy chọn không bật là một kết quả bình thường.

`$SHELL` thường phản ánh **login shell được cấu hình cho tài khoản** và có thể được kế thừa từ môi trường; nó **không đảm bảo** phản ánh executable đang chạy. `$0` cũng có những quy tắc riêng khi script, source hoặc `bash -c` được gọi; dùng những phép kiểm tra trạng thái trên khi mục tiêu là Bash hiện tại.

## 2. Bảng quyết định: Bash đọc file nào?

Đây là bảng quan trọng nhất của bài. Mô tả **Bash được gọi dưới tên `bash`** trên Unix-like, không tính những tùy chỉnh của bản phân phối và quy tắc đặc biệt sẽ nói sau.

| Trường hợp | File Bash thường tìm và thực thi | Điều dễ nhầm |
| --- | --- | --- |
| **Login shell**, interactive hoặc dùng `--login` | `/etc/profile` (nếu có thể đọc), rồi **file đầu tiên đọc được** trong `~/.bash_profile` → `~/.bash_login` → `~/.profile`. | Ba file ở home **không được Bash tự chạy lần lượt cả ba**. |
| **Interactive non-login** | `~/.bashrc` nếu có thể đọc; có thể có cấu hình hệ thống bổ sung do nền tảng tích hợp. | Không tự đọc `~/.bash_profile` chỉ vì shell có prompt. |
| **Non-interactive non-login thông thường** | Nếu `BASH_ENV` có giá trị, Bash có thể mở file được chỉ ra sau khi mở rộng biến theo quy tắc Bash. | Không tự đọc `~/.bashrc` hay `~/.profile` cho mọi script. |
| **Bash được gọi như `sh`** | Dùng quy tắc tương thích `sh`/POSIX, có khác biệt về login và `ENV`. | Không giả định Bash khởi động dưới tên `sh` vẫn dùng `.bashrc` như Bash thường. |

Với login shell, **`~/.bashrc` không nằm trong chuỗi ba file home được Bash tự chọn**. Nếu người dùng muốn nó được áp dụng cả cho login Bash, file login đã được chọn phải **chủ động source** nó, hoặc phải có cơ chế phân phối khác được cấu hình riêng.

```mermaid
flowchart TD
    A["Khởi chạy Bash dưới tên bash"] --> B{"Login shell?"}
    B -->|"Có"| C["Đọc /etc/profile nếu phù hợp"]
    C --> D["Chọn file home đọc được đầu tiên"]
    D --> E["~/.bash_profile"]
    E -->|"Không có/không đọc được"| F["~/.bash_login"]
    F -->|"Không có/không đọc được"| G["~/.profile"]
    B -->|"Không"| H{"Interactive?"}
    H -->|"Có"| I["~/.bashrc"]
    H -->|"Không"| J["BASH_ENV nếu được thiết lập"]
    E --> K["Các file khác chỉ khi được source tường minh"]
    F --> K
    G --> K
```

Sơ đồ là **mô hình quyết định nền tảng**; nhánh login tìm *một file home* đầu tiên (không phải chạy cả ba), và không mô tả tất cả ngoại lệ remote, chế độ POSIX hoặc chính sách của hệ điều hành.

### 2.1. Ý nghĩa của “file đầu tiên đọc được”

Nếu home có cả ba file:

```text
~/.bash_profile
~/.bash_login
~/.profile
```

Bash login chọn **`~/.bash_profile`** nếu nó tồn tại và đọc được. Khi đó, theo quy tắc tự động, Bash **không tiếp tục tìm** `~/.bash_login` và `~/.profile`. Điều này đúng cả khi `.bash_profile` chỉ chứa comment hoặc rỗng.

Nếu `.bash_profile` không tồn tại/không đọc được, Bash xem tiếp `.bash_login`; nếu file ấy cũng không khả dụng thì mới tới `.profile`.

**Thứ tự là ưu tiên, không phải chuỗi thực thi tất cả.** Nếu `.bash_profile` chủ động nạp `.profile`, việc `.profile` chạy là do mã do người dùng viết, **không phải** do Bash tự chạy tiếp sau khi chọn `.bash_profile`.

### 2.2. Cấu hình hệ thống và cấu hình người dùng

`/etc/profile` thường dùng cho các thiết lập login ở phạm vi hệ thống. Nó có thể source các file như `/etc/profile.d/*.sh`, nhưng **đó là quyết định của nội dung `/etc/profile` và bản phân phối**, không phải luật chung Bash luôn quét `profile.d`.

Tương tự, một số hệ Linux có `/etc/bash.bashrc` hoặc `/etc/bashrc`. File nào được nạp và vào lúc nào phụ thuộc bản Bash, bản phân phối, gói cài đặt và những file khác có chủ động source nó hay không.

Không sửa file dưới `/etc` nếu không có yêu cầu quản trị và quyền thay đổi cấu hình hệ thống. Với cấu hình cá nhân, thường làm việc với file trong **home của chính tài khoản**.

## 3. `/etc/profile`: điểm khởi tạo cho login shell

Khi Bash khởi chạy ở **login mode** theo quy tắc thông thường, nó thử đọc `/etc/profile` trước các file login trong home.

Vai trò thường gặp của cấu hình hệ thống:

- Cài đặt hoặc bổ sung biến môi trường chung như `PATH` khi phù hợp.
- Thiết lập locale hoặc môi trường theo chính sách hệ thống.
- Gọi các đoạn cấu hình khác được quản trị trong `profile.d`.
- Chuẩn bị toolchain hoặc môi trường người dùng theo chính sách tổ chức.

Nhưng **nội dung cụ thể không được Bash chuẩn hóa**. Một hệ có thể không có `/etc/profile`, hoặc cấu hình có thể rất khác nhau.

### 3.1. `profile.d` không phải cơ chế Bash tự động bắt buộc

Trên nhiều bản phân phối, file `/etc/profile` có thể chứa logic tương đương:

```sh
# Vi du minh hoa, khong phai noi dung mac dinh cua moi he.
for script in /etc/profile.d/*.sh; do
  if [ -r "$script" ]; then
    . "$script"
  fi
done
```

Đoạn này được thực thi **nếu và chỉ nếu** một file startup thực sự chứa logic tương tự trong ngữ cảnh phù hợp. Không tự chạy hay sửa nó khi chưa xác minh: nếu không có file khớp, POSIX shell có thể giữ nguyên pattern literal và cần nhánh `-r` để tránh lỗi.

Hệ thống có thể quản lý PATH từ PAM, display manager, environment của service manager hoặc các cơ chế ngoài Bash. Do đó một biến xuất hiện trong terminal **không chứng minh** nó được đặt trong `/etc/profile`.

### 3.2. Khi nào nên để cấu hình vào phạm vi hệ thống?

Đặt ở cấu hình hệ thống khi chính sách áp dụng cho **nhiều tài khoản**, có quản trị thay đổi, kiểm thử tương thích và rollback. Tránh thay đổi `/etc/profile` chỉ để sửa một công cụ của riêng một người dùng: một lỗi cú pháp có thể ảnh hưởng hàng loạt phiên đăng nhập.

## 4. `~/.bash_profile`: lựa chọn ưu tiên của login Bash

`~/.bash_profile` thường dành cho thiết lập **login Bash** riêng của tài khoản.

Nó được Bash chọn **trước** `~/.bash_login` và `~/.profile` nếu có thể đọc. Một lựa chọn thiết kế thường gặp là dùng `.bash_profile` để kết nối cấu hình môi trường portable và cấu hình tương tác Bash:

```bash
# Vi du ~/.bash_profile: chi ap dung sau khi da xem cau hinh hien co.

if [ -r "$HOME/.profile" ]; then
  . "$HOME/.profile"
fi

if [ -r "$HOME/.bashrc" ]; then
  . "$HOME/.bashrc"
fi
```

`source` hay `.` **đọc và thực thi** file trong chính Bash hiện tại; nó không tạo process mới. Vì vậy biến, alias, function hoặc shell option do file được nạp thiết lập có thể ảnh hưởng phần còn lại của phiên.

**Đây chỉ là một mẫu tích hợp, không phải cấu hình buộc phải thêm.** Trước khi dùng cần kiểm tra nội dung những file hiện hữu. Trên một số máy, `.profile` đã tự source `.bashrc`; nếu `.bash_profile` lại source thêm, code trong `.bashrc` có thể chạy **hai lần**.

### 4.1. Không đặt mọi thứ vào `.bash_profile`

Một số người thêm alias hay completion chỉ vào `.bash_profile`, rồi thấy chúng không xuất hiện khi mở Bash non-login. Đó không phải lỗi alias: **Bash non-login không tự đọc `.bash_profile`**.

Nên cân nhắc:

- Thiết lập môi trường cho **login**: đặt trong `.profile` portable hoặc `.bash_profile`, theo nhu cầu thực tế.
- Thiết lập chỉ dành cho **Bash interactive**: đặt trong `.bashrc`.
- Nếu cần interactive login cũng có thiết lập `.bashrc`, tổ chức source một lần từ file login được chọn.
- Nếu cần biến trong CI hoặc service, **định nghĩa trong môi trường job/service** hoặc nạp cấu hình được thiết kế riêng; không phụ thuộc gián tiếp vào profile của terminal.

## 5. `~/.bash_login`: phương án dự phòng cho login shell

`~/.bash_login` là **tên file login user thứ hai** trong thứ tự ưu tiên Bash, sau `.bash_profile` và trước `.profile`.

Nếu hai file sau đây cùng tồn tại:

```text
~/.bash_profile
~/.bash_login
```

và `.bash_profile` đọc được, Bash login **không tự đọc `.bash_login`**. Ngược lại, nếu không có `.bash_profile` nhưng `.bash_login` có thể đọc, Bash chọn `.bash_login` trước `.profile`.

Điểm chính:

- Đây không phải file tự chạy ở mọi phiên đăng nhập hệ điều hành.
- Đây không phải nơi “đăng nhập Bash lần thứ hai”.
- Việc file có được đọc phụ thuộc **thứ tự tìm kiếm** và chế độ login.
- Nó thường ít gặp hơn `.bash_profile` trong hướng dẫn hiện đại, nhưng phải hiểu nếu gặp hệ thống có cấu hình lịch sử.

### 5.1. Không tạo thêm nhiều profile chỉ để chắc chắn được chạy

Một cách tổ chức thiếu rõ ràng là sao chép cùng các dòng `export PATH=...` vào cả `.bash_profile`, `.bash_login` và `.profile`. Bash chỉ chọn một file trong ba, nên việc sao chép không giải quyết khác biệt giữa **login** và **non-login**. Nó còn tạo nội dung trùng lặp, khó sửa và dễ lệch theo thời gian.

Tốt hơn, xác định **một nguồn sự thật** rồi source có chủ đích khi môi trường cần. Nếu `.profile` phải chạy trong POSIX `sh`, giữ nội dung tương thích `sh` thay vì thêm các cấu trúc chỉ có trong Bash.

## 6. `~/.profile`: cấu hình login có tính tương thích rộng

`~/.profile` là tên file startup quen thuộc của nhiều shell kiểu POSIX khi đăng nhập. Bash dùng nó như **phương án cuối** trong ba file home của login Bash.

Một số hệ cấu hình môi trường bằng `.profile` để có khả năng dùng chung với `sh`, rồi `.bash_profile` source `.profile` để tránh lặp.

Ví dụ cấu hình `PATH` **theo cú pháp POSIX shell**:

```sh
# Vi du trong ~/.profile sau khi da xac nhan duong dan la dang tin.

if [ -d "$HOME/.local/bin" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*)
      ;;
    *)
      PATH="$HOME/.local/bin:$PATH"
      ;;
  esac
  export PATH
fi
```

Đoạn này:

1. Kiểm tra thư mục `$HOME/.local/bin` tồn tại.
2. Xem `PATH` như danh sách mục phân cách bằng `:` để tránh thêm trùng đường dẫn trong trường hợp thông thường.
3. Thêm thư mục vào đầu `PATH` **chỉ khi chưa có**.
4. Export `PATH` để chương trình con nhận giá trị môi trường.

**Giới hạn:** kiểm tra này giả định đường dẫn không chứa dấu `:` (không hợp lệ như dấu phân cách bên trong một mục `PATH` trên Unix theo cách thông thường). Việc có thư mục không chứng minh nội dung đáng tin. Chỉ thêm thư mục bạn kiểm soát và hiểu thứ tự ưu tiên executable.

### 6.1. Đừng thêm cú pháp Bash vào `.profile` nếu cần POSIX

Các cấu trúc sau là Bash-specific hoặc không được POSIX `sh` chuẩn hóa:

```bash
[[ -f "$HOME/config" ]]
items=(one two)
shopt -s nullglob
source ./helpers.sh
```

Nếu `.profile` có thể được một POSIX shell như `dash` xử lý, các cấu trúc này có thể lỗi. Khi muốn tính tương thích, sử dụng:

```sh
[ -f "$HOME/config" ]
. ./helpers.sh
```

Lưu ý `.` cũng **thực thi mã trong shell hiện tại**. Đường dẫn source phải trỏ đến file đáng tin và cú pháp file phải phù hợp interpreter.

### 6.2. `.profile` không tự được Bash interactive non-login đọc

Nếu bạn đặt `export TOOL_HOME=...` chỉ trong `.profile`, một Bash non-login mới **không tự đọc `.profile`**. Tuy nhiên, nó có thể **kế thừa** `TOOL_HOME` từ parent nếu parent đã export. Đây là khác biệt giữa:

- **File startup được chính shell đọc**.
- **Biến môi trường được shell kế thừa** từ tiến trình khởi chạy.

Vì vậy, một biến có mặt trong non-login Bash không chứng minh non-login Bash vừa đọc `.profile`.

## 7. `~/.bashrc`: cấu hình cho Bash tương tác non-login

Trong Bash thông thường, `~/.bashrc` được đọc khi Bash là **interactive non-login shell**.

Nội dung phù hợp thường gồm:

- Alias dùng khi gõ lệnh thủ công.
- Hàm Bash tiện ích cho terminal tương tác.
- Thiết lập prompt như `PS1`.
- Readline key bindings, `bind`.
- Completion (`complete`, `compopt`, mã nạp bash-completion).
- `shopt` hoặc shell options dành riêng cho trải nghiệm tương tác.

Ví dụ phần dành cho phiên tương tác:

```bash
# Vi du ~/.bashrc: chi thuc thi khi shell la interactive.

case $- in
  *i*) ;;
  *)   return ;;
esac

alias ll='ls -la'

cproj() {
  cd -- "$HOME/projects" || return 1
}
```

`return` ở đây dùng vì **`.bashrc` được shell đọc như một file cấu hình**, không phải một script CLI cần thực thi riêng. Nếu người dùng chạy `bash ~/.bashrc` như một script top-level, `return` ngoài hàm có thể không hợp lệ; đó không phải cách kiểm tra rc file nên dùng.

Alias `ll` chỉ là minh họa; nó không bảo đảm `ls` được cài trong mọi môi trường, không áp dụng cho mọi shell khác và không tự có ở các chương trình con.

### 7.1. Không đặt `echo`, `read`, `stty` vào mọi lần khởi chạy

Một `.bashrc` có thể bị source từ **login profile**, hoặc được Bash đọc trong một số trường hợp remote đặc biệt. Nếu nó in text hoặc yêu cầu bàn phím không điều kiện, script/SSH/CI có thể nhận output ngoài dự kiến hoặc bị treo.

Ví dụ không nên đặt ở top-level cho mọi chế độ:

```bash
# CAC LENH DUOI DAY CHI MINH HOA CAM BAY.
printf 'Welcome to my shell!\n'
read -r -p 'Press Enter: ' answer
stty sane
```

Một số câu lệnh cần terminal thật; `stty` có thể thất bại khi stdin không phải TTY, `read` có thể gặp EOF hoặc chờ sai kênh, còn `printf` làm hỏng giao thức trao đổi dữ liệu của công cụ từ xa.

Đặt các thiết lập **interactive-only** sau một guard kiểm tra `$-`, hoặc trong nhánh `case`:

```bash
case $- in
  *i*)
    # Alias/prompt/completion trong phien tuong tac.
    ;;
  *)
    # Khong in, khong doc ban phim, khong chay ham nang.
    ;;
esac
```

### 7.2. Khi login Bash cũng cần `.bashrc`

Login Bash không tự đọc `.bashrc` chỉ vì login tương tác. Cấu hình thường dùng là `.bash_profile` có đoạn:

```bash
if [ -r "$HOME/.bashrc" ]; then
  . "$HOME/.bashrc"
fi
```

Khi login Bash interactive, guard ở `.bashrc` cho phép alias và prompt được thiết lập. Khi chạy một non-interactive login Bash (`bash -lc`), guard sẽ bỏ qua phần interactive-only.

**Kiểm tra cấu hình có sẵn trước khi thêm:** có hệ đã source `.bashrc` qua `.profile` hoặc logic khác; source lại có thể tạo alias/function/trap nhiều lần hoặc làm PATH dài thêm.

### 7.3. `.bashrc` không tự động được mọi shell mới đọc

Các ví dụ sau thường **không** tự đọc `.bashrc`:

```bash
bash ./build.sh
bash -c 'printf "script\n"'
```

Vì đây là các Bash **non-interactive** trong tình huống thông thường. Chúng có thể kế thừa biến **đã export** từ parent và có thể dùng `BASH_ENV` nếu được cấu hình, nhưng không nên trông chờ alias/interactive function trong `.bashrc`.

**Có ngoại lệ remote** sẽ nói riêng: không biến câu trên thành quy tắc tuyệt đối “non-interactive Bash không bao giờ đọc `.bashrc`”.

## 8. Nhận biết và xử lý login/non-login

Một shell do terminal mở thường chịu cấu hình của terminal emulator hoặc IDE:

| Cách khởi chạy | Login? | Interactive? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| `bash` từ một terminal có TTY | Thường không. | Thường có. | Đọc `.bashrc`; có thể kế thừa biến từ shell trước. |
| `bash -l` từ một terminal có TTY | Có. | Thường có. | Đọc login profile; `.bashrc` tùy source. |
| `bash -i` | Không tự bật login. | Có. | Cần terminal phù hợp để tương tác. |
| `bash -c '...'` | Không tự bật login. | Thường không. | Thường thuộc nhánh `BASH_ENV`. |
| `bash -lc '...'` | Có. | Không nếu không thêm `-i`. | Login file được xử lý dù không có prompt. |
| `bash ./script.sh` | Không tự bật login. | Không theo mặc định. | Không mặc định đọc `.bashrc`. |
| `./script.sh` có shebang Bash | Tùy shebang/argument được truyền. | Thường không. | Shell script khác shell tương tác. |

Một terminal có thể cấu hình **login shell mặc định**, trong khi terminal khác mở **non-login shell**. Không thể suy ra chính xác từ tên ứng dụng terminal.

### 8.1. `bash -lc` không phải “Bash tương tác”

```bash
bash -lc 'printf "flags=%s\n" "$-"'
```

`-l`/`--login` yêu cầu login behavior; `-c` yêu cầu thực thi chuỗi command. Một lệnh `bash -lc` **có thể đọc profile login mà không có chữ `i` trong `$-`**.

Điều này giải thích vì sao một biến đặt trong login file có thể có trong một lệnh SSH/CI **nếu người gọi chủ động dùng login Bash**, nhưng alias/prompt sau guard tương tác không được bật.

Dòng ví dụ trên **sẽ thực sự khởi động Bash con và đọc startup files** của tài khoản trong chế độ login. Chỉ dùng trên môi trường bạn tin cậy, nơi việc đọc profile không gây tác dụng phụ ngoài dự kiến.

### 8.2. `bash --noprofile` và `bash --norc`

Bash hỗ trợ các tùy chọn khởi động quan trọng:

| Tùy chọn | Ý nghĩa chủ yếu |
| --- | --- |
| `--noprofile` | Không đọc các file **login startup** thông thường như `/etc/profile`/các profile home. |
| `--norc` | Không đọc `~/.bashrc` trong trường hợp tương ứng. |
| `--rcfile FILE` | Dùng `FILE` thay cho `~/.bashrc` ở nhánh **interactive non-login** thích hợp. |
| `--login` hoặc `-l` | Đặt chế độ login shell. |
| `-i` | Yêu cầu chế độ interactive. |
| `-c STRING` | Thực thi lệnh từ một chuỗi, thường non-interactive. |

**Lưu ý:** `--noprofile` và `--norc` không phải cơ chế tắt mọi loại startup code trong mọi chế độ. Ví dụ, non-interactive Bash có thể sử dụng `BASH_ENV`; muốn một môi trường thử có thể dự đoán, phải kiểm soát biến này nữa.

### 8.3. Thử một Bash con không dùng file cấu hình cá nhân

Bash non-interactive gọn để xem thông tin shell:

```bash
BASH_ENV= bash --noprofile --norc -c '
  printf "Bash version: %s\n" "$BASH_VERSION"
  printf "Flags: %s\n" "$-"
'
```

Ở đây `BASH_ENV=` đặt rỗng **chỉ cho lời gọi Bash con**. `--noprofile --norc` vô hiệu các đường file startup tương ứng. Ví dụ **không sửa file cá nhân**; nhưng các biến khác đã export từ parent vẫn có thể được kế thừa. Đây không phải môi trường hoàn toàn sạch hoặc sandbox.

Muốn tạo Bash tương tác để kiểm tra **không có rc file**:

```bash
bash --noprofile --norc -i
```

Lệnh này mở một phiên Bash tương tác lồng bên trong; dùng `exit` để quay lại shell trước. Chỉ chạy trong terminal thực sự tương tác. Nó **không ghi/xóa** startup files, nhưng shell mới vẫn có quyền của người dùng và có thể kế thừa environment.

## 9. `BASH_ENV`: startup file của Bash non-interactive

Khi Bash được gọi **non-interactively** theo quy tắc thông thường và biến môi trường `BASH_ENV` được đặt phù hợp, Bash có thể mở file được chỉ ra bởi giá trị của biến và **thực thi file đó** trước khi chạy script/chuỗi lệnh.

Về mặt ý tưởng:

```bash
BASH_ENV='/trusted/path/bash-env.sh' bash ./build.sh
```

Chỉ dùng khi đường dẫn thực sự tồn tại, được quản lý đáng tin và cần thiết cho job. **Không chạy nguyên ví dụ với `/trusted/path/...` giả định.**

### 9.1. Tại sao `BASH_ENV` nguy hiểm nếu lấy từ môi trường không tin cậy?

`BASH_ENV` không phải chỉ là “một file config dữ liệu”. Đây là cơ chế yêu cầu Bash **đọc và thực thi mã**. Một tiến trình non-interactive có thể bị ảnh hưởng bởi `BASH_ENV` đã export từ môi trường cha.

Rủi ro bao gồm:

- Chạy mã không mong muốn trước script.
- Thay `PATH` để chọn executable khác.
- Đổi shell options, functions hoặc traps.
- Ghi thêm output vào stdout làm hỏng protocol của script.
- Truy cập file và network theo quyền hiện hành.

Trong automation cần kiểm soát, **chỉ sử dụng file startup đáng tin**, hạn chế environment injection và ghi rõ dependency. Với ứng dụng có yêu cầu an ninh, không coi việc `--norc` đã giải quyết rủi ro `BASH_ENV`.

### 9.2. Bài thử cô lập với `BASH_ENV` trong thư mục tạm

Ví dụ này dành cho Bash Unix-like có `mktemp`, `cat`, `rm`, `rmdir`. Mọi file tạo ra nằm trong **thư mục tạm do chính ví dụ sở hữu** và được dọn lúc kết thúc thông thường:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/env.sh"; rmdir -- "$demo_dir"' EXIT

  cat > "$demo_dir/env.sh" <<'CONFIG'
export STARTUP_DEMO='loaded-from-BASH_ENV'
CONFIG

  BASH_ENV="$demo_dir/env.sh" \
    bash --noprofile --norc -c \
    'printf "Value in child: %s\n" "${STARTUP_DEMO-}"'

  printf 'Value in caller: [%s]\n' "${STARTUP_DEMO-}"
)
```

Kỳ vọng:

1. Bash con đọc file do `BASH_ENV` chỉ ra, dù `--noprofile --norc` được dùng trong ví dụ.
2. Trong Bash con, `STARTUP_DEMO` nhận giá trị đã export từ file.
3. Trong caller, biến không tự xuất hiện nếu trước đó chưa có, vì child không sửa environment của parent.
4. Khi thoát khối `( ... )`, cleanup xóa đúng file do bài thử tạo và thư mục tạm.

Nếu caller đã có `STARTUP_DEMO`, dòng cuối có thể hiển thị giá trị ấy; bài thử không xóa hoặc sửa biến có sẵn trong shell cha. `trap EXIT` không bảo đảm chạy khi bị `SIGKILL` hoặc mất điện; với hệ thật cần quản lý file tạm theo chính sách.

### 9.3. Không dùng `BASH_ENV` để ép mọi script thành interactive

Một file được nạp qua `BASH_ENV` vẫn chạy trong ngữ cảnh **non-interactive**. Alias, prompt, readline và job control không tự biến thành công cụ tương tác vì bạn nạp `.bashrc`.

Đừng trỏ `BASH_ENV` mù quáng tới `.bashrc` vốn chứa `stty`, `read`, `bind` hoặc log ra stdout. Nếu job non-interactive cần môi trường, tạo **file chuyên dụng cho job** hoặc khai báo biến qua CI/service config.

## 10. Trường hợp đặc biệt: SSH và Bash non-interactive

Quy tắc cơ bản là **non-interactive Bash không đọc `.bashrc` như interactive non-login**. Tuy nhiên, Bash có nhánh xử lý lịch sử khi nó phát hiện được chạy non-interactively trong một số trường hợp qua **remote shell daemon** (ví dụ kết nối tương ứng với `sshd`/`rshd`), và khi đó có thể đọc `~/.bashrc`.

Vì vậy, hai phát biểu sau đều quá mức:

- “Bất cứ SSH command nào cũng đọc `.bashrc`.”
- “Non-interactive Bash không bao giờ đọc `.bashrc`.”

Hành vi thực tế còn phụ thuộc:

- Chương trình remote gọi shell nào, dưới tên gì.
- Shell đó có phải Bash, có bị gọi dưới tên `sh` không.
- Cách SSH server và client thiết lập command, stdin và TTY.
- Tùy chọn Bash, file config và chính sách hệ thống.

**Không thiết kế job SSH dựa vào chuyện `.bashrc` chắc chắn được đọc.** Với câu lệnh remote quan trọng, khai báo PATH/environment hoặc source một file môi trường **đáng tin và phù hợp non-interactive** một cách rõ ràng.

### 10.1. Vì sao output từ `.bashrc` có thể làm hỏng công cụ từ xa?

Một số giao thức truyền file hoặc lệnh từ xa dự kiến stdout là **dữ liệu đúng định dạng**. Nếu `.bashrc` tự in banner hoặc thông báo debug, chương trình nhận có thể parse sai.

Quy tắc an toàn:

1. Không in text ở mức top-level cho mọi shell mode.
2. Đặt alias, prompt, completion và thông báo chào **chỉ trong nhánh interactive**.
3. Không dùng `read -p` ở noninteractive shell.
4. Không tạo network request chậm/hang mỗi lần Bash startup.
5. Dùng stderr và log có chủ đích nếu thật sự cần chẩn đoán, nhưng ngay cả stderr cũng có thể gây nhiễu hệ thống gọi.

## 11. Phân biệt Bash với `sh`, POSIX mode và shell khác

Đường dẫn tên shell và chế độ POSIX có thể làm quy tắc startup khác:

| Trường hợp | Lưu ý |
| --- | --- |
| Bash gọi dưới tên `bash` | Áp dụng các nhánh login/interactive/BASH_ENV thông thường đã nêu. |
| Bash gọi dưới tên `sh` | Cố hành xử gần với shell `sh` truyền thống; login đọc `/etc/profile` và `~/.profile` theo nhánh tương thích, không dùng chuỗi `.bash_profile` như Bash login thông thường. |
| `sh` là `dash` hoặc shell khác | Không phải Bash, không dùng `.bashrc`/Bash builtins theo cách Bash. |
| Bash ở POSIX mode | Một số quy tắc startup tương tác liên quan biến `ENV`, không giống mọi trường hợp Bash thông thường. |
| `zsh`, `fish`, PowerShell | Có file/cơ chế khởi động riêng; không tự đọc `.bash_profile`/`.bashrc` của Bash. |

Trong chế độ tương thích `sh`, việc dùng biến `ENV` đối với **interactive shell** có những quy tắc khác `BASH_ENV`; các trường hợp non-interactive `sh` thường không đọc profile tương tác. **Không dùng `ENV`/`BASH_ENV` như từ đồng nghĩa** và không suy từ một test Bash sang mọi `/bin/sh`.

### 11.1. Shebang chọn interpreter, không chọn login shell

Nếu script bắt đầu:

```bash
#!/usr/bin/env bash
```

rồi được gọi:

```bash
./run.sh
```

hệ điều hành và cơ chế khởi chạy thường chọn một Bash để chạy script **non-interactive non-login**. Nó không tự đọc login profile chỉ vì người dùng đã đăng nhập từ terminal.

Nếu gọi:

```bash
sh ./run.sh
```

file được xử lý bằng `sh` được chỉ định, **không tự chuyển sang Bash theo shebang**. Một script dùng `[[ ... ]]`, mảng Bash, `shopt` hoặc `source` có thể thất bại dưới `sh`.

### 11.2. Source script và chạy script khác nhau

```bash
source ./trusted-env.sh
bash ./trusted-env.sh
```

Lệnh thứ nhất thực thi file **trong Bash hiện tại**, có thể đổi `PATH`/biến/hàm của shell đang dùng. Lệnh thứ hai thực thi bằng **Bash con**, nên những thay đổi biến shell không quay ngược về caller.

**Không source một file chưa được kiểm tra** chỉ để “load biến”. Một file có thể chứa lệnh ghi đè, xóa dữ liệu, gọi mạng, `exit` hoặc thay trap. Với dữ liệu cấu hình không tin cậy, dùng parser dữ liệu thay vì `source`.

## 12. Biến môi trường và shell startup: điều gì được thừa hưởng?

Đây là nguyên nhân thứ hai khiến việc chẩn đoán startup khó:

- Shell có **biến shell** riêng.
- Lệnh `export` đưa biến thành một phần của **environment** được truyền cho process con.
- Process con **không** gửi ngược phép gán environment về process cha.
- File startup có thể sửa biến, nhưng nếu chỉ xem giá trị cuối, không biết nó đến từ file nào hay được kế thừa.

Ví dụ Bash:

```bash
(
  local_only='inside-parent'
  export SHARED_VALUE='exported-from-parent'

  BASH_ENV= bash --noprofile --norc -c '
    printf "local_only=[%s]\n" "${local_only-}"
    printf "SHARED_VALUE=[%s]\n" "${SHARED_VALUE-}"
    SHARED_VALUE="changed-in-child"
  '

  printf 'Parent still has: %s\n' "$SHARED_VALUE"
)
```

Trong điều kiện ví dụ, child không nhận `local_only` vì chưa export, nhận `SHARED_VALUE` ban đầu, rồi đổi giá trị **của child**. Parent vẫn giữ `exported-from-parent`.

### 12.1. Vì sao alias và function không tự xuất hiện trong script con?

Alias Bash thường dùng ở shell tương tác và là trạng thái **của shell**, không phải biến môi trường kiểu chuỗi được chương trình ngoài tự nhận. Một hàm Bash cũng không tự được lệnh Bash con nhìn thấy chỉ vì đã khai báo trong parent.

Bash có cơ chế export function riêng, nhưng không portable giữa các shell, có hệ quả bảo mật và không phải API chung cho CI. Nếu script cần hàm, hãy **source thư viện tin cậy có hợp đồng rõ**, hoặc tổ chức thành executable riêng.

### 12.2. Cấu hình môi trường của service/CI không nên dựa vào dotfiles cá nhân

Một job CI thường chạy dưới tài khoản, container, shell và HOME khác terminal cá nhân. Ngay cả khi CI gọi Bash, nó thường là **noninteractive** và không dùng các profile login như terminal của bạn.

Thiết kế tốt hơn:

- Khai báo PATH và biến cấu hình được phép trong job definition.
- Kiểm tra executable bằng `command -v`, `type -a` hoặc đường dẫn đã xác minh.
- Dùng file môi trường chuyên dụng được job chủ động nạp.
- Gắn version toolchain rõ ràng.
- Không phụ thuộc alias, prompt, key binding hay `.bashrc` của máy người phát triển.

## 13. Thiết kế phân chia nhiệm vụ giữa các file khởi động

Một sơ đồ tổ chức thường dễ bảo trì:

| Vị trí | Trách nhiệm nên cân nhắc | Tránh |
| --- | --- | --- |
| `/etc/profile` | Cấu hình login chung do quản trị viên kiểm soát. | Mã tùy tiện của từng dự án, thay đổi không kiểm chứng. |
| `~/.profile` | Môi trường **portable cho login**, như PATH nếu có chính sách phù hợp. | Bash-only syntax khi cần dùng với POSIX `sh`. |
| `~/.bash_profile` | Điều phối login Bash, source `.profile`/`.bashrc` **có chủ đích**. | Nhân bản tất cả cấu hình, source vòng lặp. |
| `~/.bash_login` | Login Bash khi `.bash_profile` không được chọn; tương thích cấu hình cũ. | Nghĩ nó được chạy thêm sau `.bash_profile`. |
| `~/.bashrc` | Alias, prompt, completion, function cho Bash interactive. | Banner, network, `stty`, `read` không điều kiện trong noninteractive. |
| `BASH_ENV` file | Thiết lập được kiểm soát rõ cho Bash noninteractive khi thật sự cần. | Trỏ file không tin cậy hoặc ép dùng `.bashrc` tương tác. |
| CI/service environment | Biến và đường dẫn mà job cần một cách tái lập. | Phụ thuộc file cá nhân ngoài kiểm soát của runner. |

**Đây là phương án tổ chức, không phải “layout chuẩn duy nhất”.** Nhiều hệ đã có quy ước khác; cần đọc cấu hình hiện hữu trước khi điều chỉnh và giữ tương thích với chính sách tổ chức.

### 13.1. Một cách tổ chức tối giản có guard

Ví dụ ý tưởng:

```text
~/.profile
  -> thiết lập PATH/login environment theo cú pháp sh

~/.bash_profile
  -> nếu phù hợp, source ~/.profile
  -> nếu phù hợp, source ~/.bashrc

~/.bashrc
  -> nếu noninteractive, return
  -> alias, completion, prompt, function tương tác
```

**Không sao chép sơ đồ vào file**; đây là mô tả. Nếu `.profile` hiện đã nạp `.bashrc`, bỏ nhánh trùng trong `.bash_profile`. Nếu `.profile` đặt các biến mà môi trường CI cần nhưng CI không chạy login shell, cấu hình CI phải tự cung cấp biến đó.

### 13.2. Tránh vòng source lẫn nhau

Ví dụ nguy hiểm về logic:

```text
~/.bash_profile sources ~/.bashrc
~/.bashrc sources ~/.bash_profile
```

Nếu không có guard, hai file có thể nạp qua lại không ngừng hoặc lặp side effects. Một cấu trúc tốt là **một chiều**, tách trách nhiệm và không cần file tương tác source ngược lại file login.

## 14. Kiểm soát `PATH`: tránh thêm trùng và thực thi nhầm

`PATH` là danh sách thư mục để shell tìm executable khi một tên lệnh không chứa `/`. Đặt một thư mục ở đầu `PATH` có thể **thay đổi chương trình thật được chạy**.

### 14.1. Lỗi phổ biến: nối PATH nhiều lần

Trong `.bashrc`:

```bash
# Mau de mac loi lap lai, chi minh hoa.
export PATH="$HOME/.local/bin:$PATH"
```

Nếu `.bashrc` bị source nhiều lần hoặc Bash con kế thừa PATH đã bổ sung rồi lại chạy `.bashrc`, đường dẫn `$HOME/.local/bin` có thể xuất hiện lặp.

Hậu quả thường là khó đọc PATH, khó chẩn đoán ưu tiên executable, và có thể tích lũy theo các phiên lồng nhau. Trong trường hợp nghiêm trọng còn ảnh hưởng hiệu năng lookup.

### 14.2. Mẫu thêm PATH có kiểm tra trùng

Cú pháp tương thích POSIX shell:

```sh
add_local_bin_once() {
  if [ ! -d "$HOME/.local/bin" ]; then
    return 0
  fi

  case ":$PATH:" in
    *":$HOME/.local/bin:"*)
      ;;
    *)
      PATH="$HOME/.local/bin:$PATH"
      ;;
  esac

  export PATH
}
```

Lời gọi:

```sh
add_local_bin_once
```

Đặt logic này tại **một chỗ chủ sở hữu rõ ràng**, thay vì copy vào ba file login khác nhau. Nếu đặt function trong `.profile`, hãy bảo đảm nó có cú pháp portable; nếu chỉ gọi một lần, có thể không cần giữ lại function sau khi cấu hình xong.

### 14.3. PATH không phải danh sách nguồn đáng tin

Tấn công command shadowing có thể xảy ra khi một thư mục có thể bị người khác ghi được đặt trước các thư mục chứa executable thật. Trước khi thay PATH:

- Xác minh thư mục, quyền, chủ sở hữu và nguồn công cụ.
- Không thêm `.`/CWD tùy tiện vào đầu PATH.
- Kiểm tra `type -a <command>` trước khi gọi lệnh nhạy cảm.
- Tránh mở rộng PATH dựa vào input người dùng chưa xác minh.
- Trong automation quan trọng, cân nhắc executable path cụ thể, version pinning và môi trường kiểm soát.

Bash có thể cache đường dẫn command bằng hash table trong một số ngữ cảnh; khi đổi môi trường lookup và thấy kết quả cũ, có thể tra `hash`/`help hash` hoặc chủ động làm sạch cache theo quy tắc Bash phù hợp. Không nhầm lỗi `PATH` với lỗi executable không tồn tại.

## 15. Cấu hình phải chạy được nhiều lần: idempotence

Một file startup có thể được nạp nhiều lần vì:

- Login profile chủ động source `.bashrc`.
- Người dùng thử `source ~/.bashrc` sau khi chỉnh.
- Mở nhiều shell lồng nhau.
- Terminal/IDE khởi tạo phiên mới.
- Một script tự source file cấu hình chung.

**Idempotence** nghĩa là chạy lại không gây thay đổi không mong muốn thêm. Ví dụ:

| Mục cấu hình | Hành vi chạy lại tốt | Hành vi dễ gây lỗi |
| --- | --- | --- |
| PATH | Không thêm trùng thư mục. | Gắn thêm cùng một đường dẫn mỗi lần. |
| Alias | Khai báo lại có chủ đích, không ghi log. | In hàng loạt banner mỗi lần source. |
| Hàm shell | Định nghĩa ổn định, không tự thực thi công việc nguy hiểm. | Tự triển khai/tải package ngay lúc source. |
| `trap` | Không ghi đè trap caller ngoài hợp đồng. | Mỗi lần source lại thay EXIT/INT handler. |
| Prompt | Không nối thêm escape sequence lặp vô hạn. | `PS1="prefix $PS1"` mỗi lần source. |
| Completion | Chỉ đăng ký đúng tập cần thiết; nạp từ file đáng tin. | Nạp plugin nặng hoặc không tin cậy nhiều lần. |

### 15.1. Đừng dùng startup file làm hệ thống triển khai

Những việc như cài package, gọi API triển khai, ghi tệp dữ liệu, khởi chạy server hoặc cập nhật database thường **không thuộc trách nhiệm của `.bashrc` hay `.profile`**. Startup file có thể được chạy nhiều lần ở những thời điểm khó dự đoán. Hãy đưa workflow có side effect sang **script CLI riêng**, với tham số, log, mã thoát và xác nhận rõ.

## 16. Sự khác nhau giữa `source` và mở shell mới khi sửa cấu hình

Sau khi chỉnh một file cấu hình, có hai cách để quan sát kết quả:

- **Mở một shell mới** thuộc đúng loại (login/non-login, interactive/noninteractive).
- **Source lại file đáng tin trong shell hiện tại**, chấp nhận side effect của các lệnh bên trong.

Ví dụ:

```bash
source "$HOME/.bashrc"
```

Lệnh này nạp **mã Bash** trong shell hiện tại, không tạo một login shell và không làm Bash tự đánh giá lại toàn bộ thứ tự file startup. Nó có thể thay PATH, alias, functions, options, CWD và traps.

Mở terminal mới thường **ít rủi ro hơn** nếu file có side effect; tuy vậy terminal mới có thể tạo chế độ Bash khác với phiên cũ, nên cần kiểm tra mode.

### 16.1. Không dùng `exec bash -l` khi đang có job không thể mất

```bash
exec bash -l
```

Lệnh này có thể **thay thế shell hiện tại** bằng một Bash mới ở login mode, thay vì chỉ “làm mới PATH”. Job table, trạng thái của shell cũ và các tiến trình liên quan có thể bị ảnh hưởng. Không chạy nó trong một phiên đang quản lý job nền, transaction chưa hoàn tất hoặc dữ liệu cần giữ.

Nếu cần thử thay đổi, mở một **terminal riêng** hoặc Bash con có kiểm soát và thoát khi hoàn tất.

### 16.2. Cẩn thận với `return` và `exit` trong file startup

- `return` là cách hợp lý để **dừng phần còn lại của một file được source** (như guard `.bashrc`).
- `exit` trong file được source có thể **kết thúc chính shell đang đọc file**, bao gồm terminal người dùng.
- Một script CLI chạy độc lập mới là nơi thường quyết định `exit` theo chính sách của chương trình.
- Không chạy một rc file bằng `bash rcfile` rồi kỳ vọng kết quả giống khi nó được source.

Nếu terminal đóng ngay sau khi mở, hãy kiểm tra lại file startup đã sửa bằng một phiên Bash **không đọc cấu hình cá nhân**, hoặc một terminal/console quản trị thích hợp, thay vì liên tục khởi chạy đúng profile bị lỗi.

## 17. Quy trình chẩn đoán “terminal được, script không được”

Giả sử trong terminal:

```bash
mytool --version
```

chạy được, nhưng trong `bash ./job.sh` lại báo không tìm thấy. **`mytool` là tên giả định**, không phải lệnh có sẵn.

Chẩn đoán theo thứ tự:

1. **Xác định shell thật** ở cả hai môi trường. Script có shebang Bash hay bị gọi bằng `sh`?
2. **Kiểm tra interactive/login mode** bằng `$-` và `shopt -q login_shell` khi đang ở Bash.
3. **Quan sát PATH** cả trong terminal và trong script, nhưng không chia sẻ đường dẫn nhạy cảm ra ngoài.
4. **Kiểm tra command resolution** bằng `type -a mytool` hoặc `command -v mytool`.
5. **Xác định file startup nào *có lý do* được đọc** theo bảng ở phần 2.
6. **Phân biệt biến kế thừa với file đã chạy:** một PATH có sẵn không chứng minh shell con đọc `.profile`.
7. **Kiểm tra file login được chọn:** `.bash_profile` có thể đã làm `.profile` bị bỏ qua.
8. **Kiểm tra guard `.bashrc`:** alias/prompt sau `return` sẽ không chạy ở noninteractive.
9. **Kiểm tra BASH_ENV** nếu job noninteractive và môi trường cho phép; đừng source file chưa tin cậy.
10. **Kiểm tra PATH trong chính job definition** nếu đang ở CI/service, không đòi CI đọc dotfiles cá nhân.
11. **Kiểm tra quyền executable/shebang** và directory permissions, không chỉ PATH.
12. **Thử lại trong môi trường an toàn** và lưu trạng thái đúng, không sửa hàng loạt profile để “thử”.

### 17.1. Một đoạn chẩn đoán Bash không ghi file

Đưa đoạn này vào một Bash shell hoặc một script nhỏ do bạn kiểm soát:

```bash
printf 'BASH_VERSION=%s\n' "${BASH_VERSION-}"
printf 'flags=%s\n' "$-"

if shopt -q login_shell; then
  printf 'login=yes\n'
else
  printf 'login=no\n'
fi

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

printf 'PATH=%s\n' "$PATH"
command -v bash || :
```

Đoạn này không viết file và không gọi mạng. **Đừng gửi nguyên PATH lên kênh công khai** nếu nó chứa thư mục riêng tư hoặc thông tin nội bộ. Dòng `|| :` chỉ cho phép bài chẩn đoán tiếp tục nếu `command -v` không tìm được; trong workflow thật phải phân loại lỗi có chủ đích.

## 18. Debug file startup bị lỗi mà không làm hỏng phiên đang dùng

Startup file hỏng có thể khiến mỗi terminal mới đóng ngay hoặc mất PATH. Đừng sửa trực tiếp các file quan trọng bằng một câu lệnh thay thế không kiểm chứng.

### 18.1. Bắt đầu từ Bash không nạp profile/rc

Trong một terminal còn hoạt động:

```bash
bash --noprofile --norc -i
```

Đây là một **Bash tương tác lồng**, bỏ qua các file login/rc tương ứng. Nếu phím `exit` đưa về shell cha, bạn có thể dùng nó để kiểm tra các lệnh cơ bản trước khi sửa cấu hình.

Tùy environment, một số biến vẫn được kế thừa; đây **không phải sandbox** và không loại bỏ mọi nguồn thực thi. Nó chỉ giúp tránh những startup paths thường gặp.

### 18.2. Kiểm tra cú pháp trước khi nạp lại

Bash có chế độ kiểm tra cú pháp mà **không thực thi nội dung file**:

```bash
bash -n "$HOME/.bashrc"
bash -n "$HOME/.bash_profile"
```

Lệnh `bash -n` kiểm tra khả năng parse file theo cú pháp Bash, **không khẳng định hành vi runtime an toàn**. Một file có cú pháp hợp lệ vẫn có thể `exit`, sửa PATH sai, ghi đè file, gọi mạng hoặc source mã không tin cậy khi chạy thật.

Nếu file không tồn tại, không đọc được hoặc viết cho shell khác, lệnh có thể báo lỗi. Trong môi trường nhạy cảm, kiểm tra **đúng file đáng tin, đúng quyền** trước.

### 18.3. Không chạy `bash -x` với profile chứa secret một cách vô ý

`bash -x` có thể in command và giá trị đã mở rộng lên stderr, gồm token/credential nếu startup file xử lý chúng. Trước khi debug bằng trace:

- Xem phạm vi dữ liệu mà script có thể in.
- Dùng môi trường test, giả lập secret hoặc xóa/ẩn thông tin nhạy cảm.
- Đặt log trace ở nơi có quyền truy cập hạn chế.
- Tránh paste trace thô lên issue công khai.

**Không bật trace toàn cục trong startup file cá nhân** nếu không có chiến lược tắt và bảo vệ log.

### 18.4. Sửa từng chỗ và giữ khả năng rollback

Quy trình hợp lý khi thay đổi config thật:

1. Xác định file được đọc bằng bảng startup.
2. Đọc file hiện tại và hiểu những đoạn source đến file khác.
3. Lưu bản dự phòng theo chính sách của môi trường và bảo vệ quyền file.
4. Chỉ chỉnh một nhóm chức năng nhỏ.
5. Kiểm tra cú pháp nếu file là Bash code.
6. Mở shell test đúng loại, không thay thế shell đang làm việc.
7. Xác minh PATH, alias, completion và các command quan trọng.
8. Nếu có lỗi, rollback bằng bản đã kiểm tra thay vì chồng thêm workaround.

## 19. Những lỗi thường gặp và nguyên nhân gốc

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Login Bash không có alias | `.bashrc` chưa được login file source. | Kiểm tra `.bash_profile`/`.bash_login`/`.profile` nào được chọn. |
| `.profile` không chạy sau khi tạo `.bash_profile` | Bash chọn **file đầu tiên** trong thứ tự ưu tiên. | Chủ động source `.profile` nếu có hợp đồng phù hợp. |
| Mở terminal mới PATH nhân đôi | Nhiều file cùng thêm PATH hoặc source lặp. | Chỉ định một owner, dùng phép thêm có kiểm tra. |
| `bash script.sh` không thấy alias | Script noninteractive không tự đọc `.bashrc`; alias không được export. | Dùng executable/hàm thư viện rõ ràng. |
| `bash -lc` đọc PATH khác `bash -c` | Login startup khác non-login startup. | Kiểm tra `$-`, `shopt login_shell` và chuỗi profile. |
| Lệnh qua SSH bị hỏng dữ liệu | `.bashrc` có thể in banner ở nhánh remote đặc biệt. | Guard noninteractive và không in stdout ngoài giao thức. |
| `source ~/.bashrc` làm shell đổi CWD | File chứa `cd` hoặc hàm có side effect. | Tách thao tác ra CLI hoặc subshell phù hợp. |
| Terminal đóng ngay | File startup chứa `exit` hoặc lỗi cấu hình. | Vào Bash `--noprofile --norc`, kiểm tra syntax an toàn. |
| PATH đúng nhưng command lạ được chạy | Alias/function/PATH shadowing. | `type -a` và kiểm tra nguồn executable. |
| Script chạy sai dưới `sh` | File dùng Bash-only syntax, hoặc startup/ENV khác. | Kiểm tra shebang và interpreter thật. |
| CI thấy giá trị khác terminal | Environment runner và startup mode khác. | Thiết lập biến trong job/service config. |
| `bash --norc -c` vẫn nạp mã | Có thể còn `BASH_ENV`. | Kiểm soát biến môi trường noninteractive. |
| `.bashrc` làm shell khởi động chậm | Chạy network/toolchain scan trên mọi lần startup. | Giới hạn công việc nặng, dùng lazy setup/cache. |
| `PROMPT_COMMAND` chạy điều không mong muốn | Prompt hook có side effect hoặc nguồn không tin cậy. | Review config, không đánh giá dữ liệu chưa tin cậy thành mã. |

## 20. So sánh PowerShell: `$PROFILE` khác hoàn toàn Bash profile

PowerShell có cơ chế **profile scripts** riêng, không tự đọc `~/.bash_profile` hoặc `~/.bashrc`.

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PROFILE
$PROFILE | Get-Member
```

`$PROFILE` là một biến tự động liên quan đến các đường dẫn profile của **user và host** hiện tại. Các thuộc tính liên quan thường gồm:

- `$PROFILE.AllUsersAllHosts`
- `$PROFILE.AllUsersCurrentHost`
- `$PROFILE.CurrentUserAllHosts`
- `$PROFILE.CurrentUserCurrentHost`

Có nhiều profile cấp phạm vi; profile dành cho tất cả user/host và profile của user/host hiện tại có **thứ tự xử lý riêng**. Đường dẫn thực tùy **Windows PowerShell 5.1**, **PowerShell 7+**, host đang sử dụng và hệ điều hành. Đừng giả định mọi máy có cùng một file `profile.ps1`.

### 20.1. Kiểm tra mà không chạy profile

```powershell
Test-Path -LiteralPath $PROFILE
Get-Help about_Profiles
```

- `Test-Path` kiểm tra file profile tương ứng có tồn tại không.
- `Get-Help about_Profiles` giúp xem quy tắc profile của PowerShell khi topic help có sẵn.

Nếu muốn xem nội dung:

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

**Lưu ý:** file profile có thể chứa đường dẫn riêng tư, môi trường doanh nghiệp hoặc bí mật bị cấu hình sai; không chia sẻ nguyên nội dung lên nơi công khai.

### 20.2. Khởi động PowerShell không đọc profile

```powershell
pwsh -NoProfile
```

khi PowerShell 7+ (`pwsh`) được cài, hoặc dùng executable tương ứng trên môi trường Windows PowerShell:

```powershell
powershell.exe -NoProfile
```

`-NoProfile` giúp chẩn đoán các lỗi khởi động do profile. Nhưng **không** tự tạo một môi trường độc lập hoàn toàn: process mới vẫn có thể kế thừa environment, quyền và các tài nguyên khác.

### 20.3. Biến môi trường và scope trong PowerShell

PowerShell có `$env:PATH` cho biến môi trường process, cùng các scope cho biến/function. Việc chạy file `.ps1` bằng `&` **không mặc định tạo process mới**; muốn process tách riêng dùng `pwsh -File ...` theo yêu cầu.

Không đồng nhất:

- Bash `source ~/.bashrc` với PowerShell `. $PROFILE` trong mọi chi tiết.
- `return` của Bash với `return` của PowerShell.
- `$?` của Bash với `$LASTEXITCODE` của PowerShell.
- Bash alias với cơ chế alias/cmdlet của PowerShell.

Hai hệ đều cho phép cấu hình startup, nhưng có quy tắc load và ngữ nghĩa dữ liệu khác.

## 21. So sánh CMD: AutoRun và biến môi trường Windows

Windows CMD (`cmd.exe`) **không tự đọc** `.bash_profile`, `.bash_login`, `.profile`, `.bashrc` của Bash.

Một số cấu hình Windows có thể dùng **AutoRun** của Command Processor trong registry để chạy command lúc khởi động `cmd.exe`; hành vi này khác hoàn toàn cơ chế dotfiles Bash.

### 21.1. `cmd /d` bỏ qua AutoRun theo cơ chế CMD

Trong CMD:

```bat
cmd /?
```

Tra tài liệu của phiên bản đang dùng để tìm tùy chọn `/D`. Một ví dụ khởi chạy CMD con bỏ qua AutoRun:

```bat
cmd /d /c "echo CMD child started"
```

`/d` vô hiệu thực thi AutoRun trong lời gọi CMD con theo quy tắc của nó, `/c` chạy command rồi thoát. **Không cần chỉnh registry** để làm bài học này.

Trong CMD, `PATH`/`PATHEXT` và command lookup có vai trò quan trọng:

```bat
echo %PATH%
echo %PATHEXT%
where cmd
```

`where` là công cụ tìm executable theo các vị trí phù hợp. Kết quả không chứng minh executable đáng tin hoặc CMD đang dùng đúng version trong mọi trường hợp.

### 21.2. Windows Terminal không phải CMD profile

Windows Terminal hoặc IDE có thể lưu **cấu hình khởi chạy terminal**: chọn `cmd.exe`, `pwsh`, Bash trong WSL, working directory, arguments. Điều này không có nghĩa CMD có một file `.bashrc`.

Nếu Windows Terminal mở WSL Bash với `-l`/`-i`, **Bash bên trong WSL** dùng quy tắc Bash theo mode được khởi chạy. Nếu Windows Terminal mở PowerShell, profile PowerShell được xét theo quy tắc của PowerShell. Phải xác định **chương trình shell thực** thay vì nhìn tên ứng dụng terminal.

## 22. Checklist trước khi thay file startup

1. **Đúng shell?** `bash`, `sh`, zsh, PowerShell hay CMD?
2. **Đúng mode?** Interactive hay noninteractive; login hay non-login?
3. **Đúng file ưu tiên?** `.bash_profile` có che `.bash_login`/`.profile` không?
4. **File có được source ở nơi khác không?** Tránh `.bashrc` chạy hai lần.
5. **Mã có portable khi cần không?** `.profile` có thể chạy bằng POSIX `sh`.
6. **Thiết lập chỉ dành cho terminal đã được guard chưa?** Prompt, alias, completion, `stty`, `read`.
7. **BASH_ENV có được kiểm soát không?** Không trỏ đến script không tin cậy.
8. **PATH có được thêm idempotently không?** Không nhân đôi hoặc ưu tiên thư mục nguy hiểm.
9. **Có ghi ra stdout khi noninteractive không?** Không phá SSH/pipe protocol.
10. **Có tác dụng phụ ngay lúc source không?** Không deploy, xóa file hoặc gọi mạng không chủ đích.
11. **Có `exit`, `exec`, `trap` hoặc `set -e` toàn cục không?** Có thể làm shell bất ngờ đóng/đổi trạng thái.
12. **Có phụ thuộc cấu hình của một máy không?** CI/service có thể không đọc user dotfiles.
13. **Có kiểm tra cú pháp không?** `bash -n` chỉ kiểm tra parse, không xác nhận runtime.
14. **Có đường rollback không?** Giữ shell hoạt động và bản backup có quyền phù hợp.
15. **Có nguồn tài liệu đúng phiên bản không?** Dùng `help`, `man bash`/tài liệu tích hợp theo môi trường.
16. **Có thực sự cần thay file startup?** Đôi khi sửa job environment hoặc wrapper script là đúng hơn.

## 23. Bài thực hành

### Bài A — Xác định profile nào được ưu tiên

Trong home có đủ ba file `.bash_profile`, `.bash_login`, `.profile` và đều đọc được. Khi mở một **login Bash**, file nào Bash tự chọn? `.bash_login` và `.profile` có tự chạy sau không?

Nếu xóa `.bash_profile` trong một **môi trường giả định**, file nào tiếp theo được chọn? Không cần xóa file thật để làm bài.

### Bài B — Interactive non-login so với login

Với:

```bash
bash
bash -l
bash -c 'printf "child\n"'
bash -lc 'printf "login child\n"'
```

Hãy xác định những nhánh startup có thể được đọc, và trường hợp nào interactive theo ngữ cảnh terminal thông thường. Vì sao `bash -lc` có thể đọc login profile dù không có prompt?

### Bài C — Vì sao `.bashrc` không tự có trong login shell?

Giả sử alias `ll` nằm trong `.bashrc`. Trong interactive non-login Bash, alias hoạt động; trong login Bash, alias không có. Hãy chỉ ra **file login được ưu tiên**, rồi thiết kế một lời gọi source `.bashrc` có guard phù hợp mà **không tạo vòng source**.

### Bài D — Profile POSIX và Bash-only syntax

Một người đặt trong `.profile`:

```bash
shopt -s nullglob
items=(a b)
```

Vì sao file có thể lỗi nếu được POSIX `sh` xử lý? Viết một đoạn portable để thêm `$HOME/.local/bin` vào PATH một lần khi thư mục tồn tại.

### Bài E — Đánh dấu shell mode

Dùng snippet `$-`/`shopt -q login_shell` ở phần 1.1 trong hai phiên Bash khác nhau. Viết bảng gồm `interactive`, `login`, `BASH_VERSION`, rồi giải thích vì sao hai terminal có giao diện giống nhau vẫn nạp startup file khác nhau.

### Bài F — `BASH_ENV` trong môi trường cô lập

Chạy ví dụ thư mục tạm ở phần 9.2 khi có Bash/`mktemp` trên hệ thử nghiệm. Giải thích vì sao Bash con nhìn thấy `STARTUP_DEMO` nhưng Bash cha không tự nhận giá trị đó. Vì sao đặt `--norc` **không** ngăn `BASH_ENV` theo đường noninteractive thông thường?

### Bài G — PATH bị thêm trùng

Giả sử `.profile` có:

```sh
PATH="$HOME/.local/bin:$PATH"
export PATH
```

và `.bash_profile` source `.profile` hai lần. Viết cách bổ sung kiểm tra `case ":$PATH:"` để không thêm trùng. Vì sao một PATH không trùng vẫn cần kiểm tra **quyền ghi thư mục** và nguồn executable?

### Bài H — SSH trả về output sai

Một lệnh từ xa dự kiến in dữ liệu một dòng, nhưng `.bashrc` luôn chạy:

```bash
printf 'Welcome!\n'
```

Giải thích vì sao dữ liệu phía client có thể bị hỏng trong những đường Bash/SSH có đọc rc file. Đặt guard interactive ở đâu và vì sao không nên dùng stdout để debug startup không tương tác?

### Bài I — CI không thấy command

Một job CI báo `toolx: command not found`, nhưng interactive terminal chạy được. Hãy đề xuất quy trình chẩn đoán gồm: shell, mode, `PATH`, `type -a`, file startup nào có lý do được đọc, biến đã export và cấu hình PATH của job.

Giải thích vì sao ép CI chạy `source ~/.bashrc` không phải biện pháp đúng mặc định.

### Bài J — `source` khác `bash file`

Một file `env.sh` được kiểm soát chứa:

```bash
export DEMO_MODE='test'
```

So sánh `source ./env.sh` và `bash ./env.sh` về môi trường của **shell gọi**. Nếu `env.sh` có `exit 7`, cách nào có nguy cơ đóng chính terminal đang làm việc?

### Bài K — PowerShell profile

Trong PowerShell, dùng `$PROFILE`, `Test-Path`, `Get-Help about_Profiles` để tìm profile hiện hành. So sánh `pwsh -NoProfile` với Bash `bash --noprofile --norc -i`. Vì sao không thể giả định hai công cụ chặn cùng một tập startup sources?

### Bài L — CMD và Windows Terminal

Trong CMD, đọc `cmd /?` để xác định ý nghĩa `/d`, `/c` và AutoRun. Nếu Windows Terminal được cấu hình mở **WSL Bash** thay vì CMD, startup files nào được quyết định bởi **Bash mode**, và file nào không liên quan?

### Bài M — Sửa cấu hình mà không đánh mất phiên

Một người thêm `exit 1` vào `.bashrc`, rồi terminal mới đóng ngay. Hãy lập kế hoạch phục hồi: mở Bash không đọc rc/profile trong một terminal đang hoạt động, kiểm tra syntax bằng `bash -n`, xem file được source ở đâu, sửa nhỏ, thử một shell mới và rollback khi cần.

Vì sao `bash -n` không chứng minh file an toàn khi thực thi?

### Bài N — Thiết kế cấu hình cho nhóm phát triển

Một nhóm có yêu cầu:

- PATH đến toolchain chỉ được thêm **một lần**.
- Alias và completion chỉ áp dụng ở Bash interactive.
- CI sử dụng phiên bản công cụ ổn định, không phụ thuộc home của developer.
- SSH không bị banner làm hỏng dữ liệu.
- Có thể mở login và non-login Bash mà môi trường được xác định.

Hãy phân chia trách nhiệm giữa `.profile`, `.bash_profile`, `.bashrc` và job environment; xác định file nào source file nào, các guard cần thiết và cách kiểm thử từng mode mà không ghi đè cấu hình đang dùng.

**Kết quả cần đạt:** người học giải thích được **Bash login và non-login đọc những file nào**, nhớ thứ tự `~/.bash_profile` → `~/.bash_login` → `~/.profile`, hiểu vai trò riêng của `~/.bashrc` và `BASH_ENV`, biết phân biệt biến kế thừa với mã startup được chạy, tổ chức `PATH`/alias/completion đúng scope và an toàn, chẩn đoán khác biệt terminal–SSH–CI, đồng thời không nhầm file khởi động Bash với `$PROFILE` của PowerShell hoặc AutoRun của CMD.
