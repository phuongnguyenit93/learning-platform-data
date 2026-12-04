# Thứ tự cấu hình khi khởi động Bash

Mỗi khi mở terminal, đăng nhập qua SSH, gọi một script hay chạy `bash -c '...'`, nhiều người tưởng rằng Bash luôn đọc cùng một bộ tệp cấu hình. Trên thực tế, **Bash quyết định tệp khởi động dựa trên cách nó được gọi, chế độ login, chế độ interactive và một số tùy chọn/ngoại lệ**. Đọc nhầm quy tắc này dẫn tới các lỗi quen thuộc: terminal thấy lệnh nhưng CI không tìm thấy, alias hoạt động khi gõ tay nhưng thất bại trong script, `PATH` bị thêm nhiều lần, hoặc shell chạy lệnh từ tệp cấu hình mà người vận hành không biết.

Bài học thuộc chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — học cách làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành script, tiến trình, `PATH` và nhận biết điểm khác biệt giữa Bash và PowerShell.

Trọng tâm ở đây là **quy tắc nạp cấu hình của chính Bash**. Những tệp như `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc`, `~/.bash_logout` cùng biến `BASH_ENV` chỉ có tác dụng trong **những tình huống xác định**. Các tệp cấu hình của hệ điều hành, terminal emulator, display manager, PAM, SSH và các shell khác có thể làm môi trường trông giống nhau hoặc khác đi, nhưng không được nhầm chúng với quy tắc nội tại của Bash.

**Mục tiêu học tập**

- Phân biệt rõ *login/non-login* và *interactive/non-interactive* — hai trục **độc lập**.
- Xác định tập tệp Bash tìm/đọc, thứ tự và điều kiện bỏ qua ở những tình huống thường gặp.
- Hiểu vì sao trong ba tệp `~/.bash_profile`, `~/.bash_login`, `~/.profile` chỉ có **tệp đầu tiên tồn tại và đọc được** được Bash chọn trực tiếp.
- Hiểu vị trí của `~/.bashrc` và cách login profile có thể **chủ động nạp** nó.
- Biết vai trò `BASH_ENV` với Bash non-interactive, không coi đó là lối tải cấu hình đáng tin cậy từ mọi nguồn.
- Nhận diện `--login`, `-l`, `-i`, `--noprofile`, `--norc` và `--rcfile`/`--init-file`.
- Phân biệt Bash chạy với tên `sh`, POSIX mode, SSH/remote-shell exception và cơ chế cấu hình tùy distribution.
- Kiểm tra tình huống startup an toàn qua `$-`, `shopt -q login_shell`, `BASH_VERSION` và lab trong thư mục riêng.
- Bố trí `PATH`, alias, function, export và cấu hình terminal sao cho không phá script/CI.
- Chẩn đoán vấn đề startup mà không in secret hoặc sửa file cấu hình của người dùng một cách tùy tiện.

## 1. Trước hết: Bash có hai trục trạng thái khác nhau

Hai câu hỏi cần được trả lời riêng:

1. **Có phải login shell không?** Shell được khởi động dưới chế độ login — thường khi đăng nhập hoặc yêu cầu rõ bằng `--login`/`-l`.
2. **Có phải interactive shell không?** Shell tương tác trực tiếp với người dùng, thường đọc lệnh từ terminal và có prompt/job control theo cấu hình.

Một shell có thể đồng thời **login + interactive**, chỉ **login**, chỉ **interactive**, hoặc **không thuộc cả hai**. Đừng dùng một trong hai để tự suy trục còn lại.

| Login? | Interactive? | Tình huống minh họa | Cơ chế Bash thường gặp |
| --- | --- | --- | --- |
| Có | Có | Đăng nhập vào một Bash login shell tương tác | Đọc login startup files |
| Không | Có | Chạy `bash` từ Bash khác hoặc mở terminal cấu hình non-login | Đọc `~/.bashrc` |
| Không | Không | `bash script.sh`, `bash -c '...'` | Xem `BASH_ENV` |
| Có | Không | `bash --login -c '...'` | Có hành vi startup login; cần xét thêm chế độ non-interactive |

Dòng cuối quan trọng vì **login không có nghĩa interactive**. Nếu code dùng `[[$- == *i*]]` (hoặc mẫu tương đương) để quyết định chạy setup prompt, shell login nhưng non-interactive vẫn cần được xử lý đúng.

### 1.1. Ba nhầm lẫn cần loại bỏ

- **“Mở terminal là login shell.”** Sai: terminal emulator có thể tạo login hoặc non-login shell tùy hệ điều hành và cấu hình.
- **“Bash nào cũng chạy ~/.bashrc.”** Sai: thông thường chỉ Bash interactive non-login tự đọc tệp này; có những đường nạp gián tiếp và ngoại lệ.
- **“Script dùng shebang Bash thì có alias trong ~/.bashrc.”** Sai: script non-interactive không tự nhận mọi alias/function của shell tương tác.

## 2. Bảng quyết định startup theo Bash thông thường

Bảng dưới áp dụng cho **Bash được gọi với tên Bash**, chưa xét ngoại lệ `sh`/POSIX mode/remote shell đặc biệt được giải thích về sau.

| Loại Bash | Tệp Bash tự đọc theo quy tắc chính | Thứ tự |
| --- | --- | --- |
| Interactive login | `/etc/profile`, rồi **tệp đầu tiên đọc được** trong `~/.bash_profile` → `~/.bash_login` → `~/.profile` | Hệ thống trước, người dùng sau |
| Non-interactive login (`--login`) | Startup files cho login shell theo quy tắc `--login` | Như nhánh login; cách môi trường non-interactive tác động cần xét riêng |
| Interactive non-login | `~/.bashrc` | Một tệp user rc (cùng cơ chế hệ thống tùy bản đóng gói) |
| Non-interactive non-login | Tệp có pathname lấy từ biến `BASH_ENV`, nếu được định nghĩa và áp dụng | Không tự đọc `~/.bashrc` hay `~/.bash_profile` |

**Đặc biệt quan trọng:** Bash **không tự đọc lần lượt cả ba** tệp `.bash_profile`, `.bash_login`, `.profile`. Nó tìm theo thứ tự và dừng ở tệp **đầu tiên tồn tại và đọc được**. Nếu muốn login shell cũng nhận thiết lập interactive trong `.bashrc`, người dùng thường viết lệnh `source`/`.` rõ ràng bên trong profile được chọn.

Bảng là **đường cơ bản**, không phải lời hứa về toàn bộ mọi lệnh chạy trước prompt: tệp hệ thống có thể source tệp khác; một distribution có thể vá/cấu hình startup bổ sung; remote-shell exception và `ENV` trong mode khác được giải thích riêng.

## 3. Login shell là gì?

Bash có thể trở thành login shell khi được khởi chạy theo quy ước tên lệnh bắt đầu bằng dấu `-`, hoặc được yêu cầu bằng tùy chọn `--login`/`-l`. Chẳng hạn:

~~~bash
# Yêu cầu Bash login, không tự ép interactive:
bash --login -c 'printf "Hello from login mode\n"'

# Một Bash login interactive, cần môi trường terminal phù hợp:
bash --login -i
~~~

Lệnh thứ nhất thực thi một command string bằng Bash **login nhưng non-interactive**, vì `-c` không tự bật interactive. Lệnh thứ hai ép interactive và có thể thay đổi trạng thái terminal/session.

Bash có builtin `shopt` để kiểm tra shell hiện tại:

~~~bash
if shopt -q login_shell; then
    printf 'This is a login shell\n'
else
    printf 'This is not a login shell\n'
fi
~~~

`shopt -q login_shell` thường đáng tin hơn đoán từ tên cửa sổ terminal hoặc giả sử `$0` luôn có dấu `-`. `$0` có ích để chẩn đoán nhưng phụ thuộc cách command được gọi và có thể bị điều chỉnh ở một số tình huống.

### 3.1. Login shell không buộc phải có prompt

~~~bash
bash --login -c 'printf "non-interactive command\n"'
~~~

Đây vẫn có thể là login shell, nhưng không phải phiên người dùng gõ lệnh trực tiếp. Vì thế, những việc chỉ phục vụ prompt — alias tương tác, theme, completion, `stty` — cần kiểm tra **interactive**, không chỉ **login**.

## 4. Interactive shell là gì?

Bash interactive thường là một Bash nhận lệnh từ người dùng qua terminal, có thể dùng prompt, history, job control và hoàn thiện lệnh. Bash cho phép yêu cầu chế độ interactive bằng `-i`:

~~~bash
# Tại terminal thực hành; Bash mới chạy interactive.
bash -i
~~~

Để kiểm tra từ **bên trong Bash hiện tại**, dùng biến đặc biệt `$-`. Các cờ của shell nằm trong chuỗi này; nếu có ký tự `i` thì shell đang interactive.

~~~bash
case $- in
    *i*) printf 'Interactive Bash\n' ;;
    *)   printf 'Non-interactive Bash\n' ;;
esac
~~~

Hoặc cú pháp Bash-specific:

~~~bash
if [[ $- == *i* ]]; then
    printf 'Interactive\n'
else
    printf 'Non-interactive\n'
fi
~~~

Đừng dùng sự tồn tại của biến `PS1` làm phép kiểm tra duy nhất: PS1 có thể được đặt bằng tay hoặc kế thừa/đổi ở ngữ cảnh không trùng interactive. Tương tự, `test -t 0` kiểm tra stdin có gắn terminal hay không, **khác** với cờ interactive của Bash.

### 4.1. Bash -c thường không interactive

~~~bash
bash -c 'case $- in *i*) echo interactive;; *) echo non-interactive;; esac'
~~~

Bash `-c` đọc command string và thông thường chạy non-interactive. Khi dùng `-ic`, Bash bị ép interactive dù câu lệnh đến từ `-c`; trong môi trường không có TTY, bạn có thể thấy cảnh báo job control hoặc hành vi prompt không như một terminal thông thường.

## 5. Interactive login: /etc/profile được đọc trước

Với Bash login, quy tắc khởi động tiêu biểu là:

~~~text
Bash bắt đầu ở login mode
          |
          v
/etc/profile (nếu có và đọc được)
          |
          v
Tìm các file của người dùng, theo thứ tự:
  ~/.bash_profile
  ~/.bash_login
  ~/.profile
          |
          v
Thực thi FILE ĐẦU TIÊN tồn tại và đọc được
          |
          v
Chạy lệnh hoặc vào vòng interactive
~~~

`/etc/profile` thường dành cho thiết lập cấp hệ thống: môi trường cơ bản, đường dẫn, locale hoặc logic phân phối. Đây là **file của hệ thống**, không nên tự sửa nếu bạn không quản trị môi trường và không hiểu ảnh hưởng tới mọi user.

Cần phân biệt:

- `/etc/profile` là đường nạp theo quy tắc login của Bash.
- `/etc/profile.d/*.sh` là **quy ước thường gặp trên nhiều distribution**, không phải Bash tự quét thư mục đó theo một quy tắc chung.
- Nếu `/etc/profile` source các file trong `/etc/profile.d/`, các file ấy mới thực thi do **code trong `/etc/profile`**, không phải một bước cứng của Bash.
- Từng distribution có thể bổ sung logic riêng, nên cần kiểm tra cài đặt thật khi chẩn đoán.

### 5.1. Vì sao /etc/profile thường phải thận trọng?

Nó có thể chạy trong **nhiều phiên** của nhiều user. In thông điệp ngoài ý muốn ra stdout có thể làm hỏng các công cụ gọi shell để xử lý output. Lệnh tốn thời gian, truy cập network hoặc chờ input trong login startup cũng làm shell chậm hoặc treo, đặc biệt ở môi trường automation.

Các thay đổi `PATH` tại đây cần có chính sách an toàn, tránh thêm thư mục do người khác có quyền ghi lên đầu PATH của user có quyền cao.

## 6. Thứ tự ba profile người dùng

Sau `/etc/profile`, Bash tìm một tệp user profile theo thứ tự:

1. `~/.bash_profile`
2. `~/.bash_login`
3. `~/.profile`

Bash chạy **tệp đầu tiên tồn tại và đọc được**, rồi **không** tự đọc những tệp còn lại.

~~~text
~/.bash_profile đọc được?
   |
  Yes ---> sử dụng .bash_profile, dừng việc tìm
   |
  No
   v
~/.bash_login đọc được?
   |
  Yes ---> sử dụng .bash_login, dừng việc tìm
   |
  No
   v
~/.profile đọc được?
   |
  Yes ---> sử dụng .profile
   |
  No ---> không có user login startup file ở ba vị trí này
~~~

Ví dụ nếu người dùng có cả `~/.bash_profile` và `~/.profile`, việc thêm một dòng export vào `~/.profile` **chưa chắc có tác dụng trong Bash login shell**. Bash đã chọn `~/.bash_profile` trước; trừ khi file đầu tiên chủ động source `~/.profile`, cấu hình trong file sau không chạy.

### 6.1. .profile có thể được shell khác dùng

`~/.profile` thường được viết theo ngữ pháp POSIX `sh` để có thể dùng chung với những login shell phù hợp. Đặt cú pháp Bash-specific như `[[ ... ]]`, mảng Bash hay `shopt` ở đây có thể làm shell khác lỗi nếu nó cũng đọc tệp này.

Nếu phải dùng một cấu hình chỉ Bash, `~/.bash_profile` hoặc `~/.bashrc` thường là nơi rõ ràng hơn; không có nghĩa `.profile` tuyệt đối không bao giờ chứa lệnh dành cho Bash, nhưng phải nêu được yêu cầu portability.

## 7. Interactive non-login: ~/.bashrc

Khi Bash bắt đầu **interactive nhưng non-login**, Bash thông thường đọc và thực thi `~/.bashrc` nếu file tồn tại:

~~~text
bash -i (không --login)
        |
        v
~/.bashrc
        |
        v
Prompt / interactive commands
~~~

Đây là nơi thường phù hợp cho:

- Alias chỉ phục vụ người gõ lệnh trực tiếp.
- Shell functions dùng hằng ngày.
- Prompt (PS1), màu sắc, completion, key bindings.
- Một số tùy chọn `shopt` phục vụ interactive.
- Logic thiết lập công cụ dành cho shell tương tác, sau khi xác định đúng môi trường.

Ví dụ một đoạn `~/.bashrc` (chỉ minh họa, **không tự sửa file thật**):

~~~bash
# Chỉ tiếp tục đối với Bash interactive.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'
export EDITOR=vi
~~~

Ở đây `return` rời **file đang được Bash source** làm startup file; không gọi `exit` để tránh đóng shell đang hoạt động. Cần chắc chắn file này chỉ được load/sourced ở những ngữ cảnh cho phép `return`.

### 7.1. Vì sao các lệnh interactive thường không thuộc script?

Alias không phải interface ổn định cho non-interactive shell, và alias expansion có quy tắc riêng. Thay vì trông chờ `alias ll='ls -l'`, một script nên gọi executable/function rõ ràng theo hợp đồng.

Prompt và completion cũng không cần thiết cho CI. Chèn lệnh `read` chờ người nhập, `stty` đòi terminal hoặc cập nhật prompt ở startup non-interactive có thể làm job bị treo hoặc báo lỗi.

## 8. Có /etc/bash.bashrc hay /etc/bashrc không?

Trên nhiều hệ thống, có tệp như:

~~~text
/etc/bash.bashrc
/etc/bashrc
/etc/profile.d/*.sh
~~~

**Không coi những pathname này là các bước Bash mặc định bắt buộc trên mọi máy.** Một số distribution hoặc bản build Bash có hỗ trợ/patch để đọc system-wide rc; hệ thống khác dùng chính `/etc/profile` hoặc `~/.bashrc` để source tệp hệ thống. Vì thế:

- Có file trên máy **không chứng minh Bash sẽ tự đọc nó**.
- Không có file **không chứng minh Bash không có cấu hình hệ thống**.
- Thứ tự giữa các file do distribution bổ sung phải được xác minh trên máy đích.
- Tài liệu portable nên phân biệt **quy tắc Bash** và **quy ước đóng gói Linux/macOS/distribution**.

Khi điều tra vấn đề “máy A có alias, máy B không”, hãy xác định hệ điều hành, shell version và cấu hình terminal trước khi suy thứ tự source từ một tên file trông quen thuộc.
## 9. Login Bash có tự đọc ~/.bashrc không?

**Không theo quy tắc login startup cơ bản.** Với login shell, Bash đọc `/etc/profile` rồi chọn user profile đầu tiên; nó **không tự thêm `~/.bashrc` vào danh sách đó**.

Nhưng rất nhiều cấu hình user có một đoạn như sau bên trong `~/.bash_profile`:

~~~bash
# Nội dung minh họa của ~/.bash_profile

# Dùng file Bash rc cho những thiết lập interactive.
if [[ -f "$HOME/.bashrc" ]]; then
    source "$HOME/.bashrc"
fi
~~~

Khi đó `~/.bashrc` được thực thi **do code trong `~/.bash_profile` chủ động source**, chứ không phải Bash tự đọc thêm. Kết quả là người dùng có thể quan sát cùng alias ở login shell và non-login shell, dù đường đi thực tế khác nhau.

### 9.1. Giữ rõ ranh giới interactive

Một cách chặt chẽ hơn:

~~~bash
# ~/.bash_profile (minh họa)

# Các giá trị môi trường cần cho login shell được đặt riêng ở đây.
# Chỉ source Bash rc khi shell thực sự interactive.
case $- in
    *i*)
        if [[ -r "$HOME/.bashrc" ]]; then
            . "$HOME/.bashrc"
        fi
        ;;
esac
~~~

Lợi ích: một lời gọi `bash --login -c 'command'` là non-interactive sẽ không vô tình chạy alias, completion hay prompt setup trong `.bashrc`. Tuy nhiên, đừng kết luận mọi login shell non-interactive đều *phải* bỏ qua `.bashrc`: đó là **chính sách do user profile tự đặt**, không phải quy tắc bất biến.

### 9.2. Nếu .bash_profile chỉ source .bashrc mà không đặt environment

Khi cần PATH/locale cho script chạy trong login session, việc chỉ đặt các biến đó dưới guard interactive trong `.bashrc` có thể làm Bash login non-interactive thiếu cấu hình. Hãy phân biệt:

- **Môi trường phiên đăng nhập:** PATH, LANG, biến ứng dụng không chứa secret.
- **Tiện ích tương tác:** PS1, alias, completion, history, key bindings.
- **Cấu hình chỉ cho từng ứng dụng:** nên nằm trong file config hoặc tham số của chính ứng dụng, không phụ thuộc dotfiles để script đoán.

### 9.3. Vì sao không source .bashrc vô điều kiện từ script?

~~~bash
# Không đặt trong mọi script một cách mặc định:
# source "$HOME/.bashrc"
~~~

Nó có thể nhập alias, thay PATH, thiết lập shell options, in stdout, gọi network, hoặc return sớm nếu có interactive guard. Script nên nhận đầu vào rõ ràng, không phụ thuộc tệp cấu hình của terminal để hoạt động.

## 10. Đặt PATH ở đâu?

`PATH` là biến environment được nhiều shell và command dùng để tìm executable. Nơi đặt PATH phụ thuộc **đối tượng cần nhận thay đổi**.

| Mục đích | Nơi thường thích hợp | Lưu ý |
| --- | --- | --- |
| PATH chung cho login session | Login profile hoặc cơ chế môi trường hệ thống được hỗ trợ | Không thêm thư mục không tin cậy lên đầu |
| Tool tương tác trong Bash | `~/.bashrc` nếu thực sự chỉ dành cho interactive | Không bảo đảm script non-interactive thấy |
| Script có dependency xác định | Config/CLI rõ và kiểm tra dependency trong script | Không phụ thuộc alias hay PATH của terminal |
| CI job | Environment do CI job khai báo | Dễ tái hiện và review |
| Service/background process | Environment do service/supervisor quy định | Không mặc định đọc user dotfiles |

Nếu cùng một dòng thêm PATH chạy nhiều lần do profile source rc hoặc người dùng source lại file, PATH có thể bị lặp. Một mẫu Bash kiểm tra thành phần đường dẫn:

~~~bash
# Chỉ minh họa cú pháp; không tự sửa PATH thật trong bài.
add_to_path_once() {
    local directory=$1

    # Bỏ qua đường dẫn rỗng để không vô tình thêm CWD.
    [[ -n "$directory" ]] || return 2

    case ":$PATH:" in
        *":$directory:"*) return 0 ;;
        *)
            PATH="$directory${PATH:+:$PATH}"
            export PATH
            ;;
    esac
}
~~~

Đây là cách xử lý **chuỗi path list theo dấu hai chấm trong môi trường Unix-like**, không phải một giải pháp an toàn hoàn hảo cho mọi pathname kỳ lạ (đặc biệt đường dẫn chứa dấu `:` không thể biểu diễn như một entry độc lập trong PATH kiểu này). Nó cũng không tự đánh giá permission/symlink của directory.

### 10.1. Cẩn thận PATH chứa thư mục rỗng hoặc dấu chấm

Trong nhiều shell trên Unix-like, entry PATH rỗng có thể cho phép tìm command ở **working directory**. Đặt `.` hoặc một entry rỗng ở đầu PATH làm tăng rủi ro chạy nhầm chương trình có tên trùng trong thư mục không đáng tin.

Không viết:

~~~bash
# Dễ tạo entry không mong muốn nếu giá trị biến rỗng:
# PATH="$MY_TOOL_DIR:$PATH"
~~~

mà chưa xác minh `MY_TOOL_DIR` khác rỗng và thuộc directory đáng tin. Điều tương tự áp dụng khi PATH được cấu hình trong startup files của user có quyền quản trị.

### 10.2. PATH không giống bash hash cache

Bash có thể ghi nhớ đường dẫn đã tìm của executable trong hash table. Sau khi thay PATH hoặc cài tool mới, kết quả lookup có thể bị ảnh hưởng bởi cơ chế hash/cache và cách shell cập nhật nó. Để quan sát:

~~~bash
type -a python3
command -v python3

# Dành cho Bash; chỉ làm mới cache lookup, không đổi PATH.
hash -r
~~~

Đừng tự động gọi `hash -r` cho mọi script nếu vấn đề thực sự là PATH không có directory cần thiết. Mục tiêu là **xác minh PATH cuối và tool đang chạy**, không dùng cache reset để che lỗi cấu hình.

## 11. Non-interactive Bash: biến BASH_ENV

Khi Bash được gọi **non-interactively** để chạy script hoặc command, nó không tự đọc `~/.bashrc` theo nhánh thông thường. Thay vào đó, Bash có thể tìm biến environment `BASH_ENV`; nếu biến được định nghĩa và các điều kiện invocation cho phép, nó mở file được chỉ định và thực thi nội dung trước khi chạy command/script.

~~~text
Non-interactive Bash được khởi chạy
             |
             v
Kiểm tra BASH_ENV trong environment
             |
      +------+------+
      |             |
  Không có       Có giá trị
      |             |
      v             v
 Không có      Mở và thực thi
 user rc      file chỉ định
 theo quy      (nếu có/đọc được)
 tắc thường        |
      +------+------+
             |
             v
     Chạy command/script chính
~~~

Minh họa:

~~~bash
# Lệnh này chỉ gọi Bash non-interactive,
# không tự thêm ~/.bashrc.
bash -c 'printf "child shell flags=%s\n" "$-"'
~~~

### 11.1. BASH_ENV không phải một danh sách file

`BASH_ENV` chỉ đến một **pathname** sẽ được Bash mở theo quy tắc. Bash không tra cứu giá trị đó qua `PATH` như khi tìm executable.

~~~bash
# Minh họa: chỉ dùng nếu file được tạo có chủ đích và tin cậy.
BASH_ENV='/safe/path/to/bash-env.sh' \
    bash -c 'printf "worker started\n"'
~~~

Không viết `BASH_ENV=helpers.sh` rồi mong Bash tự tìm file trong PATH như cách tìm command. Dùng pathname tuyệt đối/rõ và bảo đảm file được kiểm soát nội dung.

### 11.2. File BASH_ENV thực thi code, không chỉ nhập biến

Bash không chỉ parse một tập dòng `KEY=value`. Nó **thực thi các lệnh shell** trong file tương tự một file được source.

Vì vậy file có thể:

- Khai báo function được script con sử dụng.
- Thiết lập biến hoặc `PATH`.
- Chỉnh shell options/traps.
- In ra stdout/stderr và làm hỏng output của caller.
- Gọi command có side effect trước khi script chính bắt đầu.

**Chỉ định BASH_ENV cho script không tin cậy hoặc từ thư mục do người khác có quyền ghi là rủi ro thực thi code.**

### 11.3. BASH_ENV không phải cơ chế tự động chung cho mọi shell

- Bash invoked as `sh` có startup rules khác, không áp dụng BASH_ENV theo nhánh Bash thông thường.
- Bash vào POSIX mode có cách tham chiếu biến `ENV` trong ngữ cảnh interactive.
- Các ngoại lệ khi chạy dưới remote shell daemon hoặc môi trường có effective credentials khác real credentials có thể tác động tới startup.
- Chế độ non-interactive login do `--login` yêu cầu có các tệp login startup riêng; không áp dụng bảng rút gọn theo cách phủ nhận nhánh login.

Khi thiết kế automation, hãy nêu rõ **Bash invocation**, chứ không chỉ có chữ “script” hoặc “non-interactive”.

## 12. Thực hành an toàn để quan sát BASH_ENV

Không cần sửa `~/.bashrc` hay `~/.bash_profile` của user thật. Tạo một directory thử nghiệm:

~~~bash
# Chạy trong Bash ở một thư mục thử nghiệm phù hợp.
lab=$(mktemp -d) || exit 1

printf '%s\n' \
    'printf "BASH_ENV loaded\n" >&2' \
    'LAB_COLOR=blue' \
    > "$lab/startup-env.sh"

# Đây là Bash non-interactive mới; BASH_ENV chỉ áp dụng cho lời gọi này.
BASH_ENV="$lab/startup-env.sh" bash -c \
    'printf "LAB_COLOR=%s\n" "$LAB_COLOR"'
~~~

Kỳ vọng: nội dung file BASH_ENV chạy trước command, phát một dòng chẩn đoán vào stderr và đặt `LAB_COLOR=blue` để Bash con sử dụng.

Điều này minh họa **cơ chế code execution**. Chỉ thực hiện với file vừa tạo trong directory do chính mình sở hữu, không sử dụng file tải về từ Internet hoặc file mà người khác có thể thay đổi. Khi kết thúc lab, chỉ dọn directory sau khi xác minh chính xác giá trị `"$lab"` và thành phần thuộc lab.

### 12.1. Nếu BASH_ENV trỏ tới file không có quyền đọc?

Kết quả và mức độ tiếp tục phụ thuộc Bash invocation và lỗi gặp phải. Điều đúng cần kiểm tra là **đã nhận log/error gì, shell có thực thi command chính không, và exit status cuối là bao nhiêu**. Không coi việc không thấy dòng `BASH_ENV loaded` là bằng chứng chắc chắn file không được thử mở.

### 12.2. Tránh để BASH_ENV lan sang tiến trình khác ngoài ý muốn

Nếu bạn chạy:

~~~bash
export BASH_ENV='/safe/path/to/env.sh'
~~~

biến có thể được kế thừa bởi các Bash non-interactive con trong phiên hiện tại. Nếu file đó in thông điệp vào stdout hoặc thay shell options, các script khác có thể đổi hành vi bất ngờ.

Để một nhiệm vụ sử dụng file BASH_ENV chỉ trong lời gọi cần thiết, ưu tiên gán môi trường **theo lệnh** thay vì export toàn session:

~~~bash
BASH_ENV="$lab/startup-env.sh" bash -c 'printf "only this child\n"'
~~~

## 13. Bash non-interactive và shebang script

Một script có đầu tệp:

~~~bash
#!/usr/bin/env bash
printf 'Hello\n'
~~~

thường được interpreter Bash thực thi dưới chế độ **non-interactive**, vì script nhận lệnh từ file thay vì prompt của người dùng. Nó **không tự trở thành login shell** và không tự source `~/.bashrc`.

Tương tự:

~~~bash
bash ./worker.sh
bash -c 'printf "done\n"'
~~~

đều thông thường thuộc nhánh non-interactive non-login. Đừng dựa vào những biến, alias hoặc function **chỉ có trong phiên terminal** trừ khi script được thiết kế nhận chúng qua environment/config rõ.

### 13.1. Environment được kế thừa khác startup file

Khi bạn mở terminal và đã có:

~~~bash
export APP_HOME='/opt/my-app'
~~~

một Bash child có thể **thừa hưởng** `APP_HOME` dù nó không tự đọc profile hay rc nào. Đây là cơ chế **kế thừa environment từ process cha**, không chứng minh startup file được chạy thêm.

Ngược lại:

~~~bash
APP_LOCAL='not-exported'
~~~

biến shell không export thường không được process child tự thừa hưởng. Vì vậy cùng một terminal có thể thấy biến, trong khi script con không thấy biến đó dù startup file đã chạy trước đó trong shell cha.

### 13.2. Hàm và alias không giống environment variables

Bash hỗ trợ export function trong một số ngữ cảnh, nhưng đây là cơ chế riêng với rủi ro tương thích và trust boundary. Alias thông thường không được xuất như environment variables.

Đối với script có dependency, **ưu tiên file thư viện được source bằng đường dẫn tin cậy** hoặc một tool executable được tìm/kiểm chứng rõ; không dựa vào trạng thái interactive shell vô tình tồn tại.
## 14. Bash được gọi với tên sh: thứ tự khác

Bash có thể được gọi bằng tên chương trình `sh` trên một số hệ thống, chẳng hạn khi `/bin/sh` trỏ tới Bash. Nhưng **không phải mọi `/bin/sh` đều là Bash**: nhiều hệ dùng `dash` hoặc shell khác. Chỉ khi thực sự có Bash được gọi dưới tên `sh` thì quy tắc đặc biệt của Bash-in-sh-mode mới áp dụng.

Với Bash invoked as `sh`, startup được thiết kế để gần hành vi shell truyền thống hơn:

| Bash được gọi là `sh` | Quy tắc khởi động chính |
| --- | --- |
| Login shell | Đọc `/etc/profile` và `~/.profile` theo điều kiện tương ứng |
| Interactive shell | Dùng biến `ENV` để chọn tệp startup theo quy tắc tương ứng |
| Non-interactive shell | Không đọc các user startup file theo nhánh Bash thông thường; không dùng `BASH_ENV` như Bash được gọi tên Bash |
| Sau startup | Bash vào chế độ POSIX theo ngữ nghĩa invocation này |

Điểm cần nhớ: **`~/.bash_profile` và `~/.bashrc` không phải đường mặc định của Bash khi được gọi như `sh`.** Do đó một script `#!/bin/sh` không nên sử dụng cú pháp Bash-specific hoặc giả định user Bash rc đã chạy.

### 14.1. Ví dụ không nên giả định Bash đứng sau /bin/sh

~~~sh
#!/bin/sh

# Cú pháp POSIX; không dựa vào BASH_SOURCE, [[ ... ]] hay mảng Bash.
printf 'POSIX-compatible shell script\n'
~~~

Một ví dụ Bash-specific cần shebang tương ứng:

~~~bash
#!/usr/bin/env bash

if [[ -n ${BASH_VERSION-} ]]; then
    printf 'Running in Bash\n'
fi
~~~

Sự tồn tại của file `/bin/sh` không chứng minh shell được gọi là Bash; cần kiểm tra trên máy đích khi tính tương thích là yêu cầu.

### 14.2. ENV và BASH_ENV không hoán đổi

`ENV` có vai trò trong một số chế độ **interactive POSIX/sh**, còn `BASH_ENV` là cơ chế nạp tệp cho Bash **non-interactive trong ngữ cảnh Bash thông thường**. Đổi tên biến từ BASH_ENV thành ENV không tự làm một Bash script non-interactive đọc file cấu hình.

Đặc biệt, `ENV` có thể được mở rộng để tìm tệp shell code trong ngữ cảnh hỗ trợ; vì vậy nó cũng cần đến từ nguồn tin cậy, không phải input tùy ý.

## 15. Bash --posix và ảnh hưởng lên startup

Bash có tùy chọn `--posix` để vận hành theo chế độ tương thích POSIX ở các khía cạnh được Bash định nghĩa. Trong POSIX mode, quy tắc startup có khác biệt: với **interactive shell**, Bash dùng `ENV` theo điều kiện tương ứng thay vì thực hiện toàn bộ nhánh Bash rc truyền thống.

~~~bash
# Chỉ để xem shell mode; không cần sửa dotfiles.
bash --posix -c 'printf "flags=%s\n" "$-"'
~~~

Đây là Bash non-interactive trong POSIX mode, nên không được mặc định nó sẽ nạp `~/.bashrc` hoặc một `BASH_ENV` như Bash thông thường.

### 15.1. POSIX mode không biến script Bash bất kỳ thành portable

Nếu script dùng mảng Bash, `[[...]]`, `BASH_SOURCE` hay process substitution, chạy dưới một số chế độ tương thích **không biến các tính năng đó thành chuẩn POSIX**. Để viết script dùng được với `/bin/sh`, hãy sử dụng ngữ pháp POSIX và kiểm thử bằng những shell mục tiêu.

### 15.2. Không nhầm POSIX mode với một biến môi trường shell tự đặt

Một script có thể đặt:

~~~bash
POSIX_MODE=true
~~~

nhưng đây chỉ là một biến do ứng dụng tạo, **không khiến Bash đổi ngữ nghĩa thành POSIX mode**. Phải phân biệt option/cơ chế của interpreter với tên biến tưởng tượng.

## 16. Ngoại lệ khi được khởi chạy bởi sshd/rshd

Bash có logic đặc biệt khi nhận diện **non-interactive invocation được thực hiện bởi remote shell daemon** trong một số môi trường: nó có thể cố đọc `~/.bashrc` ngay cả khi theo bảng thông thường Bash non-interactive không đọc tệp này.

Điều này giải thích một hiện tượng thực tế: một lệnh chạy qua SSH có thể vô tình nhận output từ `~/.bashrc` hoặc một script khởi tạo môi trường, trong khi cùng command chạy bằng `bash -c` trên máy local lại không có output đó.

Tuy nhiên, **không được khái quát** rằng mọi `ssh host command` sẽ luôn đọc `~/.bashrc`:

- Cách sshd tạo shell phụ thuộc login shell của user và cấu hình server.
- Bash có thể được gọi dưới tên `sh`, lúc đó nhánh ngoại lệ này không áp dụng như Bash thông thường.
- Một server hoặc tool có thể gọi interpreter khác hoặc force command.
- Một số đường chạy liên quan pseudo-terminal, login shell hoặc script wrapper nên thay đổi thứ tự nạp.
- Quy tắc có khác biệt theo version/build/hệ thống; cần kiểm tra thực tế khi dựa vào nó.

### 16.1. Vì sao ~/.bashrc in text có thể phá một remote protocol?

Một `~/.bashrc` chứa:

~~~bash
printf 'Welcome to my shell\n'
~~~

có thể làm kết quả SSH command có thêm dòng chào trước dữ liệu mà tool đang mong đợi. Với giao thức yêu cầu output “sạch”, dòng thừa có thể gây parse error.

Giải pháp thường là:

~~~bash
# Đầu ~/.bashrc (mẫu minh họa)
case $- in
    *i*) ;;
    *) return ;;
esac

# Phía dưới là phần thật sự chỉ cho interactive:
# alias, prompt, completion...
~~~

Khi file được source trong Bash non-interactive, guard `return` thoát khỏi rc trước khi in prompt/giới thiệu. Tuy nhiên, nếu người dùng **cần một số cấu hình môi trường cho remote command**, hãy thiết kế nguồn cấu hình không tương tác riêng và được nạp tường minh, thay vì đặt mọi thứ sau guard rồi thắc mắc vì sao chúng không chạy.

### 16.2. ssh -t không tự quyết định login mode

~~~bash
# Chỉ minh họa kiểu gọi; phải có SSH host thực mới chạy.
# ssh example-host 'printf "hello\n"'
# ssh -t example-host 'bash -i'
~~~

`-t` yêu cầu phân bổ pseudo-terminal ở phía remote, **không phải một tùy chọn Bash login**. Có TTY không chứng minh shell đã đọc `/etc/profile` hay `~/.bash_profile`; đó là hai vấn đề riêng.

## 17. Các tùy chọn thay đổi startup files

Bash cung cấp các tùy chọn phù hợp để thử nghiệm hoặc điều khiển startup:

| Tùy chọn | Tác dụng chính | Giới hạn cần nhớ |
| --- | --- | --- |
| `--login` hoặc `-l` | Yêu cầu login shell | Không tự ép interactive |
| `-i` | Yêu cầu interactive shell | Không tự ép login |
| `--noprofile` | Không đọc `/etc/profile` và các user login profile | Chủ yếu tác động nhánh login, không tự vô hiệu mọi cách nạp code |
| `--norc` | Không tự đọc `~/.bashrc` ở nhánh rc phù hợp | Không giống vô hiệu `BASH_ENV` trong non-interactive Bash |
| `--rcfile FILE` | Interactive Bash dùng file rc chỉ định thay `~/.bashrc` | Tác động nhánh rc tương ứng; không thay login profile |
| `--init-file FILE` | Cách chọn startup file interactive tương tự `--rcfile` | Cần hiểu invocation đang là login hay non-login |

Ví dụ:

~~~bash
# Chạy Bash non-interactive, không có cờ login.
bash -c 'printf "hello\n"'

# Yêu cầu Bash login và chạy command string.
bash --login -c 'printf "hello\n"'

# Yêu cầu interactive Bash; cần TTY phù hợp.
bash --norc -i

# Interactive non-login: dùng file rc được chỉ định.
bash --rcfile '/path/to/trusted-rc.sh' -i
~~~

### 17.1. --noprofile và --norc không là “bảo đảm shell sạch”

Một Bash mới vẫn **kế thừa environment** từ parent. Nếu có `BASH_ENV` và Bash chạy non-interactive, nó có thể thực thi file tương ứng. Nếu các biến như `PATH`, `SHELLOPTS` hoặc `BASHOPTS` được đưa vào môi trường theo cơ chế Bash, chúng cũng có thể tác động hành vi startup/option.

Vì vậy không nói “`bash --noprofile --norc -c ...` chắc chắn không chịu tác động môi trường”. Để tái lập thật sự cần kiểm soát environment đầu vào, Bash executable/version và các file được cho phép nạp.

### 17.2. Kiểm tra $BASH_ENV trong lab không phải sửa hồ sơ user

Để tránh BASH_ENV kế thừa trong một phép thử, có thể chạy shell với môi trường riêng thông qua công cụ được hỗ trợ trên OS, chẳng hạn GNU `env -u BASH_ENV`. Tuy nhiên `env -u` không phải tùy chọn sẵn có ở mọi triển khai env, cần kiểm tra trên hệ thống đích.

~~~bash
# Trên hệ có env hỗ trợ -u; chỉ minh họa làm sạch biến này.
env -u BASH_ENV bash --noprofile --norc -c \
    'printf "BASH_VERSION=%s\n" "$BASH_VERSION"'
~~~

Chỉ bỏ `BASH_ENV` chưa chắc loại bỏ hết cấu hình từ parent. Nếu cần environment hermetic, dùng container/test runner có công bố rõ biến nào được giữ.

### 17.3. --rcfile không tự chuyển interactive thành login

`bash --rcfile ./test.rc -i` và `bash --login -i` có thể đọc các tập startup files khác nhau. Không suy file rc tùy chọn được đọc trong mọi chế độ chỉ vì option có mặt; hãy thử theo đúng invocation thực tế.

## 18. Bash đăng xuất: ~/.bash_logout không phải startup file

Một login Bash có thể đọc `~/.bash_logout` khi **login shell kết thúc** theo ngữ nghĩa tương ứng. Nó không phải một file được đọc khi shell bắt đầu.

~~~text
Login shell khởi động
      |
      v
Đọc startup login files
      |
      v
Chạy công việc/session
      |
      v
Login shell rời phiên
      |
      v
Có thể thực thi ~/.bash_logout
~~~

`~/.bash_logout` không thay thế `trap cleanup EXIT` cho script ngắn, và càng không bảo đảm chạy khi process bị `SIGKILL` hoặc host mất nguồn.

Nếu một người dùng đặt lệnh xóa file tạm quan trọng vào `.bash_logout`, điều đó không bao phủ các non-login shells, những process con có vòng đời riêng hoặc các phiên bị kết thúc cưỡng bức.

## 19. Môi trường từ ngoài Bash: terminal, PAM, systemd và shell cha

Không phải mọi biến/đường dẫn đang có đều do Bash startup files tạo ra. Một số nguồn khác:

| Nguồn | Có thể tác động điều gì? | Vì sao dễ nhầm |
| --- | --- | --- |
| Terminal emulator | Chọn Bash, truyền environment, bật login mode | Hai app terminal tạo shell khác |
| Shell cha | Exported variables, cwd, file descriptors | Child thấy biến mà không đọc rc |
| SSH server | Login shell, remote command, environment/TTY theo policy | SSH interactive và remote command khác nhau |
| Display/login manager/PAM | Environment của session theo hệ | Giá trị có trước khi Bash chạy |
| systemd service | Environment, WorkingDirectory, executable | Không tự chạy user login profile |
| CI runner/container | ENV/secret injection, PATH, shell invocation | Job dùng non-interactive shell mặc định |
| sudo/su | User identity, HOME, PATH, login mode theo flags/policy | Cùng lệnh chạy dưới môi trường khác |

Đừng chỉ thấy một biến `APP_HOME` trong terminal rồi gán cho `~/.bashrc`: có thể nó được export từ shell cha hoặc cài trong environment của session trước khi Bash bắt đầu.

### 19.1. systemd service không mặc định nạp dotfiles

Một systemd unit có `ExecStart=/path/to/script.sh` không có nghĩa nó tạo Bash login interactive trước khi chạy. Nếu service cần PATH hoặc biến cấu hình, dùng cơ chế environment/service configuration được hỗ trợ, hoặc truyền vào process rõ ràng.

Tương tự, cron và các schedulers khác thường dùng môi trường tối giản. Script cần hoạt động dù không có alias/prompt/history của một terminal tương tác.

### 19.2. su, sudo và HOME cần được xác minh

Các lệnh như `su - user` và `sudo -i` có thể tạo môi trường/login shell theo tùy chọn và policy của hệ thống. Nhưng `sudo command` hoặc `su user -c command` không phải lúc nào cũng thực thi đúng quy trình startup giống đăng nhập tương tác.

Không đoán startup chỉ từ việc “đã đổi user”. Xác định command thực sự được chạy, login/interactive flags, HOME và identity mà process nhận.
## 20. Chẩn đoán shell hiện tại trước khi sửa cấu hình

Một lỗi PATH/alias thường khiến người dùng lập tức mở `~/.bashrc` và thêm dòng. Cách đó có thể làm vấn đề phức tạp hơn. Hãy xác minh trước **shell nào**, **mode nào**, **tệp nào có khả năng được đọc**.

Trong Bash hiện tại:

~~~bash
printf 'Bash version: %s\n' "${BASH_VERSION-unavailable}"
printf 'Program name: %s\n' "$0"
printf 'Flags: %s\n' "$-"

if [[ $- == *i* ]]; then
    printf 'Interactive: yes\n'
else
    printf 'Interactive: no\n'
fi

if shopt -q login_shell; then
    printf 'Login shell: yes\n'
else
    printf 'Login shell: no\n'
fi
~~~

Đoạn này **chỉ đọc thông tin**, không thay đổi cấu hình hay khởi chạy login shell mới. Nó giúp phân loại chính xác vào một ô của ma trận login/interactive.

### 20.1. Kiểm tra tệp được kỳ vọng mà không tự source

~~~bash
for candidate in \
    "$HOME/.bash_profile" \
    "$HOME/.bash_login" \
    "$HOME/.profile" \
    "$HOME/.bashrc"; do
    if [[ -r "$candidate" ]]; then
        printf 'Readable candidate: <%s>\n' "$candidate"
    else
        printf 'Absent/not readable: <%s>\n' "$candidate"
    fi
done
~~~

**Tệp tồn tại/đọc được không có nghĩa Bash đã thực thi nó trong session hiện tại.** Danh sách này chỉ hỗ trợ chẩn đoán. Chẳng hạn `~/.profile` đọc được nhưng `~/.bash_profile` cũng đọc được thì Bash login thông thường chọn tệp đầu tiên, không tự đọc cả hai.

Lệnh `[[ -r ... ]]` là kiểm tra sơ bộ quyền; không loại bỏ race, ACL hoặc lỗi I/O xảy ra lúc mở tệp thật.

### 20.2. Kiểm tra PATH và lệnh được tìm ra

~~~bash
printf 'PATH=%s\n' "$PATH"
type -a git
command -v git
~~~

Trong môi trường có PATH chứa vị trí nhạy cảm, chỉ in thông tin này ở log được kiểm soát. `type -a` là Bash builtin cho biết các định nghĩa/lệnh khớp tên, bao gồm alias/function trong ngữ cảnh phù hợp; `command -v` giúp xem Bash giải quyết tên command thế nào.

Không dựa chỉ vào `which`: đó thường là external tool có thể không biết function/alias của chính shell theo cách tương đương.

### 20.3. Không dump mọi biến trong CI

~~~bash
# Không làm trong CI/production chứa secret:
# export -p
# env
# set
~~~

Những lệnh này có thể xuất token, credential và giá trị nội bộ. Chỉ in **những biến được phép công bố** hoặc chỉ báo hiện diện/không hiện diện mà không tiết lộ giá trị.

Ví dụ:

~~~bash
if [[ -n ${APP_HOME-} ]]; then
    printf 'APP_HOME is set and nonempty\n'
else
    printf 'APP_HOME is unset or empty\n'
fi
~~~

Nếu bài toán cần phân biệt biến **unset** và biến **được đặt nhưng rỗng**, dùng phép kiểm tra parameter expansion phù hợp, không dùng giá trị truthiness chung chung.

## 21. Bảng kỳ vọng cho các cách gọi Bash phổ biến

Giả sử đang gọi **Bash bằng tên Bash**, không có remote-shell exception đặc biệt, không có wrapper/source file bổ sung, thì:

| Invocation | Login? | Interactive? | Startup đáng kiểm tra trước |
| --- | --- | --- | --- |
| `bash` từ terminal với stdin/stderr là TTY | Không theo mặc định | Thường có | `~/.bashrc` |
| `bash -i` | Không theo mặc định | Có | `~/.bashrc` |
| `bash --login -i` | Có | Có | `/etc/profile` + user login profile đầu tiên |
| `bash --login -c 'cmd'` | Có | Không | Login startup files |
| `bash -c 'cmd'` | Không | Không | `BASH_ENV` nếu có |
| `bash script.sh` | Không | Không | `BASH_ENV` nếu có |
| `./script.sh` với shebang Bash | Thường không | Không | `BASH_ENV` nếu có trong môi trường |
| `bash --norc -i` | Không theo mặc định | Có | Bỏ user rc ở nhánh rc phù hợp |
| `bash --noprofile --login -i` | Có | Có | Bỏ các login profile chính |
| `bash --rcfile ./test.rc -i` | Không theo mặc định | Có | `./test.rc` thay user rc |
| Bash được gọi dưới tên `sh` | Theo invocation | Theo invocation | Quy tắc `sh`/`ENV` thay vì ma trận Bash thường |

**Dấu *thường* là có chủ đích.** TTY, symlink/executable name, terminal profile, init daemon, distro patch và cách Bash nhận diện remote shell có thể khiến ví dụ thực tế khác. Không dùng bảng này như công cụ suy luận thay cho việc kiểm tra `shopt -q login_shell` và `$-` trong chính process.

### 21.1. Đường nạp trực tiếp khác đường nạp gián tiếp

Một shell login có thể nạp `~/.bashrc` bởi vì `~/.bash_profile` có lệnh `source`, nhưng khi mô tả quy tắc Bash, đường đó phải được vẽ **dưới node profile**:

~~~text
Bash login
  |
  +--> /etc/profile
  |
  +--> ~/.bash_profile
           |
           +--> source ~/.bashrc  (nếu profile tự yêu cầu)
                    |
                    +--> alias, prompt, options ...
~~~

Tương tự, `/etc/profile.d` chỉ tham gia nếu được file hệ thống hoặc cơ chế phân phối liên quan chủ động nạp.

### 21.2. “Thứ tự” không chỉ là thứ tự tên file

Trong một startup file, code chạy **theo thứ tự dòng lệnh shell**, bao gồm những file khác được source, các function được gọi và command substitution. Một file được nạp sớm có thể sửa `PATH`, sau đó file được nạp muộn lại ghi đè `PATH`. Vì thế trạng thái cuối của environment phụ thuộc **cả thứ tự file lẫn nội dung code**.

## 22. Lab: kiểm tra interactive rc mà không sửa ~/.bashrc thật

Trong một thư mục thử nghiệm do chính mình tạo, bạn có thể dùng `--rcfile` để nạp file rc tạm cho một **Bash interactive non-login**:

~~~bash
lab=$(mktemp -d) || exit 1

printf '%s\n' \
    'printf "TEST_RC_LOADED\n" >&2' \
    'LAB_RC=from_test_rc' \
    > "$lab/test.rc"

# Nên chạy trong terminal tương tác riêng.
bash --rcfile "$lab/test.rc" -i
~~~

Trong shell con này, kiểm tra:

~~~bash
printf 'LAB_RC=%s\n' "${LAB_RC-unset}"
shopt -q login_shell
printf 'login check status=%s\n' "$?"
~~~

Khi hoàn tất, dùng `exit` để **rời shell con** và quay về shell cha. Không xóa thư mục lab khi Bash con còn cần dùng file đó.

**Chú ý:** `bash -i` không có terminal thực có thể in cảnh báo job control. Đây không chứng minh rc file sai; lệnh interactive cần một terminal phù hợp. Bài tập nên diễn ra trong session thử riêng, không trong job CI production.

### 22.1. Vì sao không sửa ~/.bashrc để thử?

Một syntax error ở `~/.bashrc` có thể gây lỗi cho **mọi** terminal mới, còn command `exit` hoặc `exec` đặt nhầm có thể làm mất session. Sử dụng `--rcfile` trong lab giảm phạm vi tác động và tránh phá cấu hình người dùng.

### 22.2. Lab không thay thế kiểm tra tệp hệ thống

`--rcfile` kiểm tra đường nạp rc tương tác, **không mô phỏng đầy đủ mọi hành vi `/etc/profile` hoặc SSH login**. Muốn nghiên cứu startup login toàn bộ, dùng user/container/VM thử riêng có quyền cấu hình thích hợp, không sửa `/etc/profile` của máy đang sử dụng chỉ để đo thứ tự.

## 23. Mô hình bố trí file startup để giảm trùng lặp

Một kiến trúc dễ bảo trì có thể có ba lớp:

~~~text
Môi trường cho phiên đăng nhập
  ~/.profile hoặc ~/.bash_profile
       |
       +-- Export các biến chung được cho phép
       |
       +-- Nếu interactive Bash:
              source ~/.bashrc

Cấu hình interactive cho Bash
  ~/.bashrc
       |
       +-- Guard: chỉ chạy nội dung interactive khi có i trong $-
       +-- Alias, prompt, completion, history
       +-- Hàm interactive nhỏ, ít side effect

Cấu hình ứng dụng/script
  ./config/app.conf hoặc biến CLI/CI rõ
       |
       +-- Script parse và validate
       +-- Không cần dotfile riêng của terminal
~~~

### 23.1. Ví dụ login profile Bash

~~~bash
# ~/.bash_profile (mẫu minh họa, không tự ghi lên máy)

# Môi trường login không nhạy cảm:
export LANG='en_US.UTF-8'

# Chỉ cho interactive Bash.
case $- in
    *i*)
        if [[ -r "$HOME/.bashrc" ]]; then
            . "$HOME/.bashrc"
        fi
        ;;
esac
~~~

Trong môi trường thật, đặt `LANG` phải dựa trên locale **đã cài và được phép**, không sao chép giá trị minh họa một cách mù quáng. Nếu OS đã quản lý locale tốt, không cần override ở user profile.

### 23.2. Ví dụ .bashrc

~~~bash
# ~/.bashrc (mẫu minh họa)

# Đừng in hoặc thực hiện tiện ích interactive trong shell non-interactive.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'

# Chỉ cấu hình prompt nếu shell có nhu cầu và hỗ trợ.
PS1='demo:\w\$ '
~~~

Cú pháp `PS1='demo:\w\$ '` là một chuỗi prompt dành cho Bash; nó không phải đường dẫn hay một lệnh cần truyền cho script con.

### 23.3. Đừng source vòng giữa .bashrc và .bash_profile

Nếu `.bash_profile` source `.bashrc`, còn `.bashrc` lại source `.bash_profile`, có thể sinh vòng lặp nạp vô hạn hoặc liên tục thêm PATH. Chọn một hướng phụ thuộc rõ: **profile → rc** khi login + interactive, không để rc quay ngược về profile.

### 23.4. Chỉ sửa dotfiles khi có cách rollback

Trước khi chỉnh startup file thật, nên có bản sao lưu được kiểm soát, công cụ kiểm tra cú pháp và terminal khác vẫn đăng nhập được. Không thêm lệnh thay đổi dữ liệu hệ thống hoặc gọi dịch vụ remote trực tiếp vào startup file nếu không có thời hạn và phương án khi thất bại.
## 24. Bash startup và PowerShell profile không có cùng thứ tự

Module này phân biệt Bash với PowerShell khi tự động hóa, nên cần tránh một phép dịch sai: **PowerShell không dùng `~/.bash_profile`, `~/.bashrc` hay `BASH_ENV` theo quy tắc Bash**.

PowerShell có hệ thống profile riêng, ví dụ biến `$PROFILE` trỏ tới đường dẫn profile của user/current host theo ngữ cảnh, và có các biến thể all-users/current-user/all-hosts/current-host. Cơ chế nạp profile phụ thuộc host và tùy chọn như `-NoProfile`.

~~~powershell
# Chỉ quan sát, không sửa file:
$PSVersionTable.PSVersion
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Bảng so sánh:

| Mục đích | Bash | PowerShell |
| --- | --- | --- |
| Shell interactive user setup | `~/.bashrc` trong nhánh phù hợp | PowerShell profile theo user/host |
| Login setup | `/etc/profile` và user login profile đầu tiên | Không ánh xạ trực tiếp theo thứ tự Bash |
| Non-interactive startup injection | `BASH_ENV` trong nhánh Bash thích hợp | Không dùng `BASH_ENV` như Bash |
| Bỏ profile trong lần chạy | `--noprofile` / `--norc` theo loại startup | `-NoProfile` |
| Chạy script độc lập | `bash script.sh`, shebang Bash | `pwsh -File file.ps1` hoặc `& ./file.ps1` |
| Nạp hàm thư viện | `source ./lib/helpers.sh` | `. ./lib/helpers.ps1` hoặc `Import-Module` |

**Không suy** `pwsh -NoProfile` có cùng tác dụng chính xác với `bash --noprofile --norc`; mỗi shell có engine, nguồn môi trường và phạm vi configuration riêng.

### 24.1. Cùng PATH nhưng ký hiệu/path separator có thể khác

Trên Unix-like, danh sách PATH thường phân tách bằng dấu `:`; trên Windows, environment PATH thường dùng dấu `;`. PowerShell trên cả hai nền tảng có cú pháp `$env:PATH` chứ không dùng `export PATH=...` của Bash.

Điều quan trọng ở bài này không phải học thuộc mọi file PowerShell, mà là **đừng dùng tên profile của Bash để giải thích hành vi startup của một shell khác**.

## 25. Bảo mật: startup file là code được thực thi

Một file startup có thể chứa lệnh shell bất kỳ. Đây là một ranh giới tin cậy, không phải file cấu hình thuần dữ liệu:

~~~bash
# Những thao tác này không nên tự chạy trong startup ngoài ý muốn:
# curl ... | bash
# eval "$UNTRUSTED_TEXT"
# source "$DOWNLOAD_DIR/startup.sh"
~~~

Ngoài việc thay PATH, startup code có thể đọc file cá nhân, in secret, tải chương trình, mở kết nối mạng hoặc chèn output vào stdout của tool khác. Vì vậy:

1. Kiểm tra **ownership và quyền ghi** của file startup lẫn thư mục cha.
2. Không source file do người khác có thể thay đổi mà không có kiểm soát.
3. Không cho biến `BASH_ENV` trỏ tới path lấy trực tiếp từ input người dùng chưa xác thực.
4. Không đặt thư mục writable không tin cậy lên đầu PATH của script privileged.
5. Không tự động chạy code tải về qua network mỗi khi mở shell.
6. Đừng in toàn bộ environment/secret trong startup debug.
7. Xác định rõ file startup nào được phép đặt alias, PATH, trap, shell options.
8. Giảm side effect: tránh tự tạo/xóa file, gửi request, gọi `sudo` hay chờ input.

### 25.1. BASH_ENV đặc biệt nhạy cảm trong automation

Một environment variable được inject vào job/container có thể làm mọi Bash non-interactive phù hợp thực thi một file trước command chính. Điều này có thể được dùng hợp lệ cho test harness, nhưng cũng là **nguy cơ nạp code ngoài chủ đích**.

Đối với job có dữ liệu nhạy cảm, tốt hơn là truyền config ứng dụng qua CLI/biến đã validate hoặc gọi script init rõ ràng, thay vì dựa vào BASH_ENV được kế thừa từ một môi trường rộng không kiểm soát.

### 25.2. BASH_ENV không phải cơ chế an toàn cho .env do người dùng tải lên

Một file dạng:

~~~text
APP_MODE=development
REPORT_DIR=./reports
~~~

có thể trông như data, nhưng nếu ai đó thêm shell command, `source` hay `BASH_ENV` có thể chạy command đó. Khi dữ liệu không tin cậy, dùng parser định dạng cấu hình có schema và validation; không đánh giá file như shell code.

### 25.3. Startup thay shell options có thể gây lỗi khó đoán

Đặt `set -e`, `set -u`, `set -o pipefail` hoặc `shopt` trong startup file có thể thay cách script xử lý lỗi/word splitting/globbing nếu chúng được thực thi trong cùng shell. Một script cần những option này nên **tự khai báo và kiểm soát trong entry-point**, thay vì hy vọng chúng đã được profile thiết lập.

Trong môi trường có `SHELLOPTS`/`BASHOPTS` được kế thừa, còn cần biết điều kiện Bash nhập các thiết lập đó; không mặc định process mới luôn giống process bắt đầu từ môi trường sạch.

## 26. Case study: “Terminal chạy được, CI báo command not found”

Giả sử một developer cài `mytool` ở `$HOME/.local/bin` và thêm PATH vào `~/.bashrc`. Trong terminal interactive, lệnh:

~~~bash
mytool --version
~~~

hoạt động. Nhưng khi CI runner chạy:

~~~bash
bash -c 'mytool --version'
~~~

nó báo “command not found”.

**Phân tích:**

1. Terminal interactive non-login có thể đã đọc `~/.bashrc`, thêm `$HOME/.local/bin` vào PATH.
2. CI Bash non-interactive **không tự đọc `~/.bashrc`** theo nhánh thông thường.
3. CI còn có thể dùng `HOME` khác, container image khác hoặc không cài `mytool`.
4. Nếu tool có trên máy, PATH của CI vẫn có thể không chứa thư mục đó.
5. Dù thêm PATH, phiên bản tool có thể khác; cần kiểm tra executable thực sự được tìm.

### 26.1. Chẩn đoán trước khi sửa

Trong CI job, nếu được phép ghi diagnostic:

~~~bash
printf 'Bash=%s\n' "${BASH_VERSION-unavailable}"
printf 'Flags=%s\n' "$-"

if shopt -q login_shell; then
    printf 'Login=yes\n'
else
    printf 'Login=no\n'
fi

if command -v mytool >/dev/null 2>&1; then
    printf 'mytool was found\n'
else
    printf 'mytool is unavailable\n' >&2
fi
~~~

Đây là kiểm tra nguyên nhân **không tự thao tác sửa PATH**. Nếu cần kiểm tra cụ thể vị trí executable, đọc `command -v mytool` trong log không chứa thông tin nhạy cảm.

### 26.2. Cách sửa có thể kiểm soát được

- Cài đúng phiên bản tool trong CI image/job.
- Khai báo đường dẫn tool qua environment/CI step được review.
- Kiểm tra `command -v mytool` và `mytool --version` trước khi vào nghiệp vụ.
- Nếu script chạy nhiều môi trường, nhận executable path qua CLI/config đã validate.
- Không đơn giản đổi mọi CI command thành `bash -lc` để cố tình chạy user profile; làm vậy có thể đưa side effect không kiểm soát vào CI.

### 26.3. Vì sao bash -lc đôi khi “sửa được” nhưng là cách sửa kém?

`bash -lc` yêu cầu login startup, có thể nạp PATH từ profile. Điều đó khiến tool được tìm, nhưng cũng kéo vào việc chạy code hệ thống/user login file, có thể thay locale, shell options hoặc ghi stdout. Nó còn phụ thuộc account của CI. Chỉ chọn hướng này nếu **hợp đồng môi trường thực sự yêu cầu login shell**, và đã kiểm tra startup contents.

## 27. Các lỗi cấu hình khởi động thường gặp

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/khắc phục |
| --- | --- | --- |
| Bash login không thấy thay đổi trong `~/.profile` | `~/.bash_profile` có trước và được chọn | Xác định user profile đầu tiên đọc được |
| Mở tab terminal mới thấy PATH khác SSH | Terminal tạo non-login, SSH có login/remote behavior khác | Đo login + interactive flags tại hai nơi |
| `~/.bashrc` không chạy với `bash -c` | Bash non-interactive không tự đọc rc | Khai báo môi trường/script dependency rõ |
| `~/.bashrc` chạy khi SSH remote command | Remote-shell exception hoặc file khác source rc | Kiểm tra invocation và guard interactive |
| Command chạy ở terminal nhưng CI không có | PATH/installation/config của CI khác | Kiểm tra PATH, executable, image |
| Alias có ở prompt nhưng không ở shell script | Alias không là interface ổn định của non-interactive Bash | Dùng function/executable rõ |
| PATH thêm cùng directory nhiều lần | Profile source rc hoặc rc được source lặp | Dùng guard/logic không trùng và xem dependency |
| `bash --norc` vẫn bị thay đổi môi trường | Biến export từ parent hoặc `BASH_ENV` | Kiểm soát environment, không chỉ rc option |
| `bash --login -c` in lời chào không mong đợi | Login profile in text bất kể interactive | Tách output chẩn đoán, guard interactive |
| Một script `#!/bin/sh` lỗi `[[` hoặc array | `/bin/sh` không phải Bash hoặc sh mode | Chọn shebang/cú pháp đúng |
| `/etc/bash.bashrc` không có trên máy khác | Path phụ thuộc distro/build | Không giả định system rc giống nhau |
| Login chậm khi startup | Startup gọi network/command nặng | Dời khỏi startup hoặc cache có kiểm soát |
| Shell mới tự đổi directory | Startup chứa `cd` | Bỏ side effect hoặc chỉ chạy khi có chủ đích |
| SSH protocol bị lỗi vì có dòng welcome | Startup ghi stdout vào remote command | Chỉ log interactive hoặc stderr phù hợp |
| `BASH_ENV` được export toàn session | Nhiều child nạp code ngoài ý muốn | Phạm vi gán theo command, bỏ global export |
| Cấu hình chạy được ở Bash nhưng không ở PowerShell | Cơ chế profile và cú pháp khác | Dùng profile/module tương ứng từng shell |

### 27.1. Tránh sửa triệu chứng bằng cách source mọi thứ

Một anti-pattern:

~~~bash
# Không tự thêm vào đầu mọi script:
# source /etc/profile
# source "$HOME/.bash_profile"
# source "$HOME/.bashrc"
~~~

Điều này có thể đọc trùng, làm PATH lặp, chạy alias/prompt code trong non-interactive context và thay shell options. Startup files vốn đã có quy tắc điều kiện; script chỉ nên **nạp tường minh đúng thư viện ứng dụng cần thiết**, không gom mọi profile lại như một workaround.

### 27.2. Vấn đề thuộc đầu vào hay thuộc Bash startup?

Nếu một script không thấy `APP_TOKEN`, hãy hỏi: token dự kiến được cấp bằng CLI/secret manager/CI environment hay trong `~/.bashrc`? Không phải cứ thiếu một biến là cần sửa Bash startup. Với secret, cách phù hợp thường là cơ chế phân phối secret được tổ chức chấp thuận, không thêm password trực tiếp vào dotfile hoặc echo ra log.
## 28. Bài tập thực hành và câu hỏi tình huống

### Bài tập A — Phân loại login và interactive

Cho bốn lời gọi:

~~~bash
bash -i
bash --login -i
bash -c 'printf "hello\n"'
bash --login -c 'printf "hello\n"'
~~~

Hãy xác định **login?** và **interactive?** cho từng lời gọi.

**Đáp án:**

| Lời gọi | Login? | Interactive? |
| --- | --- | --- |
| `bash -i` | Không theo mặc định | Có |
| `bash --login -i` | Có | Có |
| `bash -c '...'` | Không | Không |
| `bash --login -c '...'` | Có | Không |

Lưu ý: các tùy chọn/symlink wrapper bên ngoài có thể bổ sung ngữ cảnh; đây là cách phân loại những lời gọi minh họa.

### Bài tập B — Ba profile người dùng, file nào thắng?

Trong HOME có cả:

~~~text
~/.bash_profile
~/.bash_login
~/.profile
~~~

Cả ba đều đọc được. Bash login tự chọn file nào đầu tiên? Có tự đọc hai file còn lại không?

**Đáp án:** Chọn `~/.bash_profile`. Bash **không tự** lần lượt đọc `~/.bash_login` và `~/.profile` sau đó. Chúng chỉ chạy nếu file đã chọn hoặc cơ chế khác source chúng tường minh.

### Bài tập C — .bashrc có tự chạy trong login shell?

Giả sử `~/.bash_profile` không có dòng source `~/.bashrc`. Khi `bash --login -i` khởi động, Bash có tự động đọc `.bashrc` theo nhánh login mặc định không?

**Đáp án:** Không. Nó đọc login startup files; nếu muốn rc chạy cũng, cần profile tự source hoặc một cơ chế khác có chủ đích.

### Bài tập D — Kiểm tra interactive đúng cách

Tại sao đoạn này thường đáng tin hơn `[[ -n $PS1 ]]`?

~~~bash
case $- in
    *i*) echo interactive ;;
    *)   echo non-interactive ;;
esac
~~~

**Định hướng:** `$-` có cờ interactive `i` theo trạng thái của Bash. `PS1` có thể được đặt dù ngữ cảnh không tương tác; kiểm tra terminal `-t` cũng không đồng nhất với interactive flag.

### Bài tập E — BASH_ENV có nghĩa gì?

~~~bash
BASH_ENV='/tmp/my-test-env.sh' bash -c 'echo hi'
~~~

**Câu hỏi:** Bash tìm file ở đâu? Có tự tìm `my-test-env.sh` qua PATH không? File đó có phải cấu hình data thuần không?

**Đáp án:** Theo pathname được xác định từ `BASH_ENV`, **không tìm qua PATH**. File được thực thi như **shell code**, nên phải tin cậy nguồn. Ví dụ pathname chỉ minh họa; không chạy nếu tệp không phải do mình kiểm soát.

### Bài tập F — Script có nhận alias từ terminal không?

Người dùng tạo `alias ll='ls -l'` trong `~/.bashrc`. Một script chạy bằng `bash ./script.sh` có dùng được `ll` tự động không?

**Đáp án:** Không được giả định. Bash non-interactive thường không đọc rc; alias expansion còn có quy tắc riêng. Script cần gọi command/function rõ, không dựa vào alias tương tác.

### Bài tập G — Export khác source

Nếu terminal có:

~~~bash
export APP_MODE=testing
~~~

rồi gọi `bash -c 'printf "%s\n" "$APP_MODE"'`, Bash con có thể thấy giá trị mà không source `.bashrc` không?

**Đáp án:** Có. Đây là **environment inheritance**, không chứng minh Bash con đã đọc user startup file. Nếu biến không được export, child thường không thấy nó.

### Bài tập H — PATH lặp nhiều lần

Trong `~/.bash_profile`, người dùng source `~/.bashrc`, còn `.bashrc` thêm `"$HOME/.local/bin"` vào đầu PATH mỗi lần được đọc. Sau nhiều lần source, PATH dài dần. Sửa kiến trúc như thế nào?

**Định hướng:** Quy định rõ nơi đặt PATH và tránh lặp qua kiểm tra membership, không source ngược vòng, không thêm directory rỗng. Với CI/service, cấu hình PATH riêng thay vì dựa vào rc.

### Bài tập I — SSH remote command có output bất thường

Một tool gọi SSH để chạy remote script và trông đợi một JSON object. Kết quả nhận được có thêm “Welcome!” ở đầu. Vì sao?

**Định hướng:** Có thể một startup file được nạp do SSH/remote-shell exception hoặc một wrapper/profile chủ động in stdout. Kiểm tra invocation trên remote, guard nội dung interactive và tách diagnostic khỏi stdout.

### Bài tập J — .profile của sh khác .bash_profile

Bash được gọi dưới tên `sh` với login mode. Có nên giả định nó đọc `~/.bash_profile` không?

**Đáp án:** Không. Bash-in-sh-mode có quy tắc login dựa trên `/etc/profile` và `~/.profile`, đồng thời hướng tới POSIX mode. Nhưng trên máy thật `sh` có thể là interpreter không phải Bash; phải xác định trước.

### Bài tập K — --norc có bảo đảm môi trường sạch không?

Một script được chạy bằng:

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

nhưng environment cha có `BASH_ENV` trỏ tới file chứa code. Có thể tuyên bố Bash này chắc chắn không nạp code startup không?

**Đáp án:** Không. `--norc` và `--noprofile` nhắm những nhánh startup khác; Bash non-interactive vẫn có thể chịu tác động của BASH_ENV và môi trường được kế thừa trong ngữ cảnh tương ứng.

### Bài tập L — Phân biệt login shell và terminal

Hai terminal app cùng chạy Bash nhưng một ứng dụng bật “Run as login shell”, ứng dụng còn lại tắt. Tại sao chúng có thể nhận PATH/alias khác nhau?

**Định hướng:** Startup files được chọn khác: login profile so với rc non-login. Nếu login profile source rc, một số cấu hình có thể giống, nhưng không chứng minh Bash tự đọc cả hai ở mọi trường hợp.

### Bài tập M — Bash -c không tự nạp interactive rc

Cho đoạn:

~~~bash
bash -c 'printf "flags=<%s>\n" "$-"'
~~~

Nó có cờ `i` không? File `~/.bashrc` có được đọc mặc định theo đường thông thường không?

**Đáp án:** Thông thường không có `i` và không tự đọc `~/.bashrc`. Nếu môi trường có BASH_ENV hoặc remote-shell exception đặc biệt, cần xét riêng.

### Bài tập N — Chọn đúng chỗ cấu hình ứng dụng

Một service cần biến `APP_DATA_DIR` cố định, người vận hành thêm `export APP_DATA_DIR=...` vào `~/.bashrc` rồi thấy service vẫn không nhận. Nên làm gì?

**Định hướng:** Cấu hình biến trong service manager/unit/runner hoặc truyền cho process theo hợp đồng; không trông chờ service đọc shell rc tương tác.

### Bài tập O — Tại sao startup không nên in stdout?

Một file login profile có:

~~~bash
printf 'Starting application...\n'
~~~

Tại sao dòng này có thể gây lỗi trong công cụ tự động gọi Bash login để lấy dữ liệu?

**Định hướng:** Output không theo schema bị trộn vào stdout của command thật. Cần điều kiện interactive cho thông báo người dùng hoặc chuyển diagnostic sang stream phù hợp, tránh text thừa trong giao thức dữ liệu.

## 29. Tự kiểm tra kiến thức bằng bảng Đúng/Sai

| Phát biểu | Đúng/Sai | Giải thích ngắn |
| --- | --- | --- |
| “Mọi Bash đều tự chạy ~/.bashrc” | Sai | Phụ thuộc interactive/login và ngoại lệ |
| “Login và interactive là một trạng thái” | Sai | Hai trục độc lập |
| “Bash login đọc cả ba user profiles” | Sai | Chỉ file đầu tiên có thể đọc |
| “/etc/profile thường được xét trước user login profile” | Đúng | Theo nhánh login startup |
| “.bash_profile có thể chủ động source .bashrc” | Đúng | Đó là lệnh trong profile, không phải nạp tự động |
| “BASH_ENV là đường dẫn để nạp code trong Bash non-interactive phù hợp” | Đúng | Phụ thuộc điều kiện invocation |
| “BASH_ENV tìm tên file theo PATH” | Sai | Dùng pathname, không PATH lookup |
| “ENV của sh luôn đồng nghĩa BASH_ENV của Bash” | Sai | Chế độ startup khác nhau |
| “bash --login -c có thể không interactive” | Đúng | `-c` không tự bật cờ `i` |
| “--norc bỏ luôn mọi biến environment được export” | Sai | Biến vẫn có thể được thừa hưởng |
| “Bash chạy tên sh đọc .bash_profile theo quy tắc Bash thường” | Sai | Có chế độ startup sh/POSIX riêng |
| “.bash_logout là startup file” | Sai | Liên quan logout theo ngữ cảnh |
| “SSH command luôn đọc ~/.bashrc” | Sai | Có ngoại lệ/điều kiện tùy invocation |
| “Terminal mở shell luôn có login mode” | Sai | Phụ thuộc cấu hình app/OS |
| “Script CI phải source mọi dotfile để lấy PATH” | Sai | Nên cung cấp môi trường/dependency rõ |
| “PowerShell profile có cùng thứ tự với Bash dotfiles” | Sai | Cơ chế/đường dẫn khác nhau |

## 30. Checklist trước khi sửa hoặc dựa vào cấu hình Bash

- [ ] Tôi đã xác định executable thực sự là Bash, không phải `sh`/PowerShell khác?
- [ ] Shell hiện tại có **login mode** hay không (ví dụ `shopt -q login_shell`)?
- [ ] Shell có **interactive flag `i`** trong `$-` hay không?
- [ ] Tôi đã chọn đúng một ô trong ma trận login/interactive?
- [ ] Tôi nhớ Bash login xét `/etc/profile` trước user login profile?
- [ ] Tôi hiểu Bash chọn **file đầu tiên đọc được** trong `.bash_profile` → `.bash_login` → `.profile`?
- [ ] Tôi không mặc định login shell tự đọc `~/.bashrc`?
- [ ] Nếu login profile source rc, hành vi interactive/non-interactive được kiểm soát?
- [ ] Tôi biết `~/.bashrc` thuộc nhánh Bash interactive non-login theo quy tắc chính?
- [ ] Tôi không đặt prompt, alias, completion hoặc lệnh chờ input vào script startup non-interactive không cần thiết?
- [ ] Tôi không dựa vào `~/.bashrc` để cung cấp dependency cho CI/service?
- [ ] Tôi biết `BASH_ENV` có thể nạp code trước Bash non-interactive, và không tìm qua PATH?
- [ ] `BASH_ENV`, `ENV` và startup path đến từ nguồn đáng tin?
- [ ] Tôi phân biệt Bash invoked as `sh` và Bash `--posix` với Bash thông thường?
- [ ] Tôi đã xem xét ngoại lệ remote-shell/SSH thay vì kết luận cứng mọi lệnh SSH đều giống nhau?
- [ ] Tôi hiểu `--login`, `-i`, `--noprofile`, `--norc`, `--rcfile` tác động nhánh nào?
- [ ] Tôi biết `--noprofile --norc` **không** tự xóa environment kế thừa?
- [ ] Tôi không coi `/etc/bash.bashrc` hoặc `/etc/profile.d` là cơ chế Bash portable bắt buộc?
- [ ] Tôi đã kiểm tra PATH cuối và executable thật qua `type -a`/`command -v`?
- [ ] Cấu hình PATH tránh directory rỗng, dấu chấm và mục không tin cậy?
- [ ] Có tránh thêm PATH trùng lặp khi source rc nhiều lần?
- [ ] File startup không phát dòng chào vào stdout của job cần output theo schema?
- [ ] File startup không tự gọi network, `sudo` hoặc thao tác thay đổi dữ liệu không cần thiết?
- [ ] Secret không bị ghi trong dotfile dễ đọc hoặc trong log debug?
- [ ] Tôi phân biệt environment inheritance từ shell cha với việc child nạp startup file?
- [ ] Tôi chưa sửa `/etc/profile`, `~/.bashrc` hoặc profile đang dùng chỉ để thử mà không có rollback?
- [ ] Lab của tôi dùng directory/file riêng và không thay đổi dotfiles production?
- [ ] Đã thử các trường hợp login/non-login và interactive/non-interactive theo đúng mục tiêu?
- [ ] Với PowerShell, tôi dùng cơ chế profile phù hợp chứ không dịch trực tiếp thứ tự Bash?
- [ ] Khi lỗi chỉ xuất hiện ở CI/SSH/service, tôi kiểm tra cách chương trình được khởi chạy trước khi sửa PATH?

**Kết luận:** thứ tự cấu hình khi Bash khởi động không phải một danh sách tệp chạy cho mọi phiên. **Bash login** đọc `/etc/profile` rồi **tệp đầu tiên đọc được** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile`. **Bash interactive non-login** thường đọc `~/.bashrc`. **Bash non-interactive** có thể dùng `BASH_ENV`, còn Bash invoked as `sh`/POSIX mode và một số kết nối remote có quy tắc riêng. Bash không tự nạp `~/.bashrc` trong nhánh login; nếu nó xuất hiện, hãy tìm lời gọi `source` từ profile hoặc cơ chế bổ sung. Chỉ khi phân biệt **login**, **interactive**, **environment kế thừa** và **file được source gián tiếp**, bạn mới có thể đặt PATH/alias/config đúng chỗ, giữ script CI dễ tái hiện và tránh thực thi startup code ngoài ý muốn.
