# Đối chiếu tệp cấu hình của Zsh hoặc Fish

## 1. Vì sao cấu hình khởi động khác nhau giữa các shell?

Một người mở terminal và thấy `PATH` chứa các thư mục quen thuộc, `EDITOR` được đặt, prompt có màu và lệnh viết tắt hoạt động. Nhưng khi chạy script trong CI, gọi lệnh qua SSH, mở subshell hoặc chuyển từ Bash sang Zsh/Fish, những thiết lập ấy có thể biến mất, bị đặt lại hoặc gây lỗi cú pháp.

Nguyên nhân thường không phải “shell quên cấu hình”, mà là **các shell chọn tệp khởi động khác nhau tùy chế độ chạy**, đồng thời cú pháp và phạm vi biến của Zsh, Fish, Bash không hoàn toàn tương thích.

Bài thuộc chương **Cấu hình khởi động** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline và mã thoát; thực hành tổ chức cấu hình PATH, hàm, alias và prompt để môi trường dòng lệnh an toàn, dễ kiểm tra, đồng thời phân biệt Bash, Zsh, Fish và PowerShell khi tự động hóa.

### 1.1. Những câu hỏi cần trả lời

Trước khi sửa một dotfile, hãy xác định:

1. Shell thực tế đang chạy là **Bash, Zsh, Fish hay PowerShell**?
2. Nó là **interactive** (có người nhập lệnh) hay **non-interactive** (chạy script hoặc `-c`)?
3. Nó là **login shell** hay **non-login shell**?
4. Nó có đọc đúng tệp cấu hình bạn nghĩ hay không?
5. Cấu hình chỉ tác động đến shell hiện tại hay đã được **export** cho chương trình con?
6. Nếu cấu hình lỗi, bạn có đường khôi phục không cần chạy lại chính tệp bị lỗi không?

Không nên suy loại shell từ tên terminal emulator. Một cửa sổ terminal có thể chạy Bash, Zsh, Fish, `pwsh`, SSH vào máy khác, hoặc shell bên trong container. Một phiên **đăng nhập SSH** cũng không bảo đảm mọi lệnh remote đều là interactive shell.

### 1.2. Bản đồ nhanh

```mermaid
flowchart TD
    A["Một shell được khởi động"] --> B{"Shell nào?"}
    B --> Z["Zsh"]
    B --> F["Fish"]
    B --> BASH["Bash để đối chiếu"]
    Z --> Z1[".zshenv: phạm vi rộng nhất"]
    Z --> Z2[".zprofile / .zlogin: login"]
    Z --> Z3[".zshrc: interactive"]
    F --> F1["config.fish và conf.d"]
    F --> F2["status is-interactive để chặn UI"]
    F --> F3["functions / completions tự nạp"]
    BASH --> BA[".bash_profile / .bashrc theo chế độ"]
```

Sơ đồ chỉ phản ánh **định hướng chọn nơi đặt cấu hình**. Đường dẫn toàn hệ thống, trình tự chi tiết và một số chế độ đặc biệt phụ thuộc phiên bản, hệ điều hành, cách cài đặt và tùy chọn khởi động.

## 2. Phân biệt interactive với login trước khi xem tệp

Hai thuộc tính này **độc lập về khái niệm**. Có thể có một shell interactive-login, interactive-non-login, non-interactive-login hoặc non-interactive-non-login.

| Kiểu shell | Ví dụ thường gặp | Nhu cầu cấu hình điển hình |
| --- | --- | --- |
| Interactive login | Shell được terminal/SSH khởi tạo như phiên đăng nhập | Môi trường login và prompt/hoàn thành lệnh |
| Interactive non-login | Gõ `zsh` hay `fish` từ một prompt hiện có | Prompt, key bindings, aliases, completion |
| Non-interactive login | Khởi chạy với chế độ login nhưng thực thi lệnh/script | Môi trường login nhưng **không nên in giao diện** |
| Non-interactive non-login | `zsh -c '...'` hoặc `fish -c '...'` thông thường | Chạy lệnh có stdout/stderr và mã thoát xác định |

**Login** không đồng nghĩa **interactive**. Ví dụ một terminal emulator có thể được cấu hình chạy login shell, trong khi một script chạy từ chính phiên ấy lại khởi tạo một shell non-interactive riêng.

### 2.1. Shell khởi động khác shell đang xử lý script

```sh
# Được chạy từ một POSIX shell để minh họa:
zsh -c 'print -r -- "Zsh command started"'
fish -c 'printf "%s\n" "Fish command started"'
```

Hai lệnh chỉ chạy khi các chương trình `zsh` và `fish` đã được cài. Cả hai ví dụ dùng kiểu gọi `-c` nên thông thường **không interactive**. Chúng có thể vẫn đọc một số cấu hình khởi động theo quy tắc từng shell. Không được giả định vì lệnh không hiển thị prompt nên **không có file startup nào** được chạy.

### 2.2. Xem shell thực tế thay vì tin tuyệt đối vào `$SHELL`

Biến môi trường `SHELL` thường chỉ **login shell được ghi trong thông tin tài khoản** hoặc giá trị được truyền qua môi trường. Khi bạn gọi `zsh` từ Bash, `$SHELL` không nhất thiết đổi theo chương trình đang chạy.

Trong Zsh:

```zsh
print -r -- "ZSH_VERSION=$ZSH_VERSION"
if [[ -o interactive ]]; then
    print -r -- 'interactive=yes'
else
    print -r -- 'interactive=no'
fi

if [[ -o login ]]; then
    print -r -- 'login=yes'
else
    print -r -- 'login=no'
fi
```

Trong Fish:

```fish
echo "fish version: $version"

if status is-interactive
    echo 'interactive=yes'
else
    echo 'interactive=no'
end

if status is-login
    echo 'login=yes'
else
    echo 'login=no'
end
```

Đây là **hai đoạn thuộc hai ngôn ngữ khác nhau**. Đừng chép từ khóa `then`/`fi` của Zsh vào Fish; Fish dùng `if ...; ...; end` hoặc các dòng phân tách theo cú pháp của nó.

## 3. Zsh: một chuỗi tệp khởi động theo chế độ shell

Trong cách khởi động Zsh thông thường, thứ tự tương đối của các tệp **theo người dùng** là:

1. `.zshenv` — dùng cho phần lớn các lần chạy Zsh, kể cả non-interactive (có ngoại lệ theo tùy chọn/chế độ).
2. `.zprofile` — khi là **login shell**, trước `.zshrc`.
3. `.zshrc` — khi là **interactive shell**.
4. `.zlogin` — khi là **login shell**, sau giai đoạn cấu hình interactive.
5. `.zlogout` — khi login shell kết thúc bình thường theo ngữ nghĩa Zsh.

Các file hệ thống như `/etc/zshenv`, `/etc/zprofile`, `/etc/zshrc`, `/etc/zlogin` và `/etc/zlogout` có thể được đọc ở các điểm tương ứng, nhưng **đường dẫn thực tế có thể do bản phân phối hoặc cách build Zsh quyết định** (ví dụ thư mục cấu hình dưới `/etc/zsh/`). Không tự suy tên path toàn hệ thống nếu đang sửa cấu hình một máy cụ thể.

### 3.1. Bảng chọn tệp Zsh theo loại phiên

| Tệp người dùng | Interactive login | Interactive non-login | Non-interactive login | Non-interactive non-login |
| --- | --- | --- | --- | --- |
| `.zshenv` | Thường đọc | Thường đọc | Thường đọc | Thường đọc |
| `.zprofile` | Đọc | Không | Đọc | Không |
| `.zshrc` | Đọc | Đọc | Không | Không |
| `.zlogin` | Đọc | Không | Đọc | Không |
| `.zlogout` | Khi login shell thoát theo quy tắc phù hợp | Không | Theo quy tắc logout của login shell | Không |

Bảng là quy tắc **mặc định thông dụng**, không áp dụng máy móc khi có `-f`, `RCS/GLOBAL_RCS`, `ZDOTDIR`, tệp không tồn tại, tệp hệ thống tùy biến hoặc chế độ tương thích đặc biệt. Tệp có thể cũng bị một tệp khác chủ động `source` lại, gây chạy lặp.

### 3.2. `ZDOTDIR` thay đổi nơi tìm dotfile Zsh

Zsh dùng biến `ZDOTDIR` làm cơ sở tìm một số tệp startup của người dùng; khi biến không được đặt, vị trí thường là home directory. Ví dụ:

```zsh
print -r -- "HOME=$HOME"
print -r -- "ZDOTDIR=${ZDOTDIR:-<unset>}"
```

Nếu cấu hình đặt `ZDOTDIR` trỏ tới một thư mục riêng cho dotfiles, việc chỉ kiểm tra `~/.zshrc` có thể bỏ qua **tệp đang thực sự được nạp**. Trước khi di chuyển file, cần hiểu **ZDOTDIR đã được thiết lập từ đâu và vào thời điểm nào**; chính tệp được tìm sớm cũng phụ thuộc giá trị ấy.

Không tự ý đặt `ZDOTDIR` thành thư mục không tồn tại hoặc thư mục bên ngoài quyền kiểm soát, bởi shell có thể không tìm đúng cấu hình cần thiết.

### 3.3. Zsh có thể đọc tệp khởi động ngay cả với `zsh -c`

```sh
zsh -c 'print -r -- "non-interactive command"'
```

Đối với Zsh thông thường, giai đoạn `.zshenv` vẫn có liên quan ngay cả khi shell không interactive. Nếu tệp này in lời chào ra stdout, xuất dữ liệu JSON, đổi mã thoát bằng lệnh phụ hoặc gọi chương trình cần TTY, nó có thể **làm hỏng lệnh do máy gọi**.

**Nguyên tắc quan trọng:** đặt trong `.zshenv` **chỉ những thiết lập rất sớm, rất nhỏ, không in output và hợp lệ cho cả non-interactive shell**. Các hoạt động chỉ dành cho người tương tác phải ở `.zshrc`.

## 4. Đặt đúng trách nhiệm vào đúng tệp Zsh

Không có quy tắc mọi người đều dùng cùng một tập dotfiles. Tuy nhiên, cách phân tách sau giúp tránh việc prompt và công cụ tương tác chạy trong shell script:

| Loại cấu hình | Vị trí Zsh thường phù hợp | Lý do |
| --- | --- | --- |
| Biến bắt buộc cực sớm, tối giản | `.zshenv` nếu thực sự cần | Phạm vi rộng, ảnh hưởng cả gọi lệnh non-interactive |
| Môi trường dành cho phiên login | `.zprofile` | Được đọc khi shell login |
| Prompt, completion, alias, history, key binding | `.zshrc` | Chỉ phục vụ phiên interactive |
| Công việc cuối giai đoạn login nếu có lý do đặc biệt | `.zlogin` | Chạy sau cấu hình interactive ở login shell |
| Thao tác dành cho logout của login shell | `.zlogout` | Không thay thế cleanup cho mọi script |

### 4.1. Ví dụ `.zshenv` tối giản

```zsh
# ~/.zshenv -- vi du nho, khong in output.
export LANG=vi_VN.UTF-8
```

Đây là ví dụ về cú pháp, **không phải khuyến nghị bắt buộc đặt LANG bằng giá trị đó**. Locale `vi_VN.UTF-8` có thể không được cài trên máy, và việc áp đặt `LANG` ở mọi Zsh con có thể gây bất ngờ cho công cụ đang cần locale khác. Trong nhiều hệ thống, cấu hình locale đã được đăng nhập/OS đặt đúng thì **không cần thêm dòng này**.

Một cách thực tế là để `.zshenv` gần như trống. Nếu cần biến được truyền vào **mọi chương trình, kể cả chương trình không chạy từ Zsh**, cấu hình môi trường ở cấp OS/session/service manager có thể phù hợp hơn startup file của riêng Zsh.

### 4.2. Ví dụ `.zprofile` cho thiết lập môi trường login

```zsh
# ~/.zprofile -- chi minh hoa.
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

Trong Zsh, mảng đặc biệt `path` gắn với biến `PATH`; gán các phần tử cho mảng có thể tác động `PATH`. `typeset -U path` yêu cầu giữ các phần tử duy nhất theo cơ chế của Zsh, hữu ích khi cấu hình bị nạp lại.

Tuy nhiên, thay PATH trong `.zprofile` chỉ tác động tới **login Zsh**. Nếu một lệnh `zsh -c` được chạy trong môi trường không kế thừa PATH ấy, nó sẽ không tự đọc `.zprofile` để thêm thư mục. Khi yêu cầu PATH cho tác vụ không tương tác, phải chọn **nơi khởi tạo môi trường thực sự dùng cho tác vụ**, không chỉ dựa vào dotfile dành cho login.

### 4.3. Ví dụ `.zshrc` cho tương tác

```zsh
# ~/.zshrc -- chi su dung cho interactive Zsh.
HISTSIZE=5000
SAVEHIST=5000
setopt HIST_IGNORE_DUPS

alias ll='ls -l'
PROMPT='%n@%m:%~%# '

autoload -Uz compinit
compinit
```

Các ví dụ `PROMPT`, `setopt`, `autoload` và `compinit` là **cú pháp Zsh**, không phải cú pháp Fish hoặc POSIX sh. `compinit` có thể kiểm tra độ an toàn của các thư mục completion và đưa ra cảnh báo; không nên tắt các kiểm tra bảo mật chỉ để tránh thông báo lỗi.

Tệp `.zshrc` được đọc ở mỗi lần mở interactive Zsh phù hợp, nên cấu hình cần **hạn chế chạy chương trình chậm**, truy cập mạng hoặc thêm PATH trùng lặp. Không nên yêu cầu người dùng nhập mật khẩu ở mỗi lần shell khởi động.

### 4.4. `.zlogin` không phải bản sao của `.zprofile`

Hai tệp đều liên quan login shell nhưng ở **thời điểm khác nhau**. `.zprofile` được xử lý trước cấu hình interactive `.zshrc`, còn `.zlogin` thường chạy **sau**. Đừng đặt hai lần cùng một lệnh thay PATH hoặc chạy daemon ở cả hai tệp.

Nếu không có nhu cầu riêng, bạn **không bắt buộc tạo `.zlogin`**. Phần lớn người dùng chỉ cần một số tệp thực sự phục vụ nhu cầu của mình.

### 4.5. `.zlogout` không phải handler hủy đáng tin cậy

`.zlogout` liên quan **kết thúc login shell**; nó không chạy trong mọi lần Zsh script kết thúc, không phải cơ chế rollback một giao dịch, và không bảo đảm chạy khi tiến trình nhận SIGKILL hoặc máy mất điện. Để giải phóng tài nguyên do một script cụ thể tạo, dùng **trap/cleanup bên trong script** với vòng đời rõ ràng, không phụ thuộc dotfile logout của người dùng.

## 5. Fish: một cách tổ chức cấu hình khác Zsh

Fish (*friendly interactive shell*) chú trọng trải nghiệm dòng lệnh, nhưng **không phải trình thông dịch cú pháp POSIX sh**. Tệp cấu hình phổ biến của người dùng là:

```text
~/.config/fish/
├── config.fish
├── conf.d/
│   ├── 10-environment.fish
│   └── 40-interactive.fish
├── functions/
│   └── croot.fish
└── completions/
    └── mytool.fish
```

Cây trên minh họa cách bố trí; tên tệp dưới `conf.d`, `functions`, `completions` chỉ là ví dụ, không phải file mặc định luôn tồn tại.

Fish thường dùng vị trí **`$XDG_CONFIG_HOME/fish`** nếu `XDG_CONFIG_HOME` được thiết lập phù hợp, còn mặc định thông dụng là **`$HOME/.config/fish`**. Cấu hình toàn hệ thống và cấu hình do gói phần mềm cung cấp có thể nằm ở thư mục khác như `/etc/fish/` hoặc thư mục vendor tùy bản cài. Vì vậy, đường dẫn người dùng nhìn thấy có thể không khớp tuyệt đối với một ví dụ từ distro khác.

### 5.1. `config.fish` và startup non-interactive

Fish thường đọc cấu hình khởi động và các snippet tương ứng **không chỉ khi interactive**. Đừng đặt code in lời chào, hỏi mật khẩu hoặc gọi chương trình cần TTY ở cấp cao nhất trong `config.fish` mà không kiểm tra điều kiện.

Ví dụ lỗi ý tưởng:

```fish
# KHONG NEN dat truc tiep o dau config.fish:
echo 'Welcome to my terminal'
read -P 'Nhap ten cua ban: ' username
```

Nếu một công cụ gọi `fish -c '...'` và cần stdout chỉ chứa dữ liệu máy đọc, dòng `Welcome` có thể làm hỏng output. Nếu không có stdin dạng TTY, câu `read` cũng có thể chờ, thất bại hoặc đọc nhầm nội dung dành cho chương trình con.

### 5.2. Dùng `status is-interactive`

Fish có cách kiểm tra chế độ shell thông qua builtin `status`:

```fish
# ~/.config/fish/config.fish -- minh hoa.

set -gx EDITOR vim

if status is-interactive
    set -g fish_greeting ''
    alias ll 'ls -l'
end
```

Ý nghĩa:

- `set -gx EDITOR vim` đặt biến `EDITOR` trong phạm vi global của Fish và **export** cho chương trình con.
- `status is-interactive` chỉ đúng khi Fish đang chạy interactive.
- `fish_greeting` là biến mà Fish có thể dùng để điều khiển greeting theo hành vi phiên bản tương ứng.
- `alias` trong Fish cung cấp cách viết lệnh ngắn gọn cho phiên tương tác; nó không phải macro shell POSIX với cùng mọi quy tắc.

Đừng mặc định `vim` luôn được cài; hãy chọn trình soạn thảo thực sự có trong môi trường. Cấu hình mẫu không yêu cầu chạy network hay ghi file lúc startup.

### 5.3. Dùng `status is-login` khi thiết lập riêng cho login

```fish
if status is-login
    # Mot so thiet lap rieng cho login session, neu can.
end

if status is-interactive
    # Prompt, key bindings, alias va UI.
end
```

Khác với Zsh, Fish **không có chuỗi tệp `.zprofile`, `.zshrc`, `.zlogin` theo vai trò tương ứng**. Bạn có thể tổ chức logic trong `config.fish` hoặc các snippet và dùng `status is-login`/`status is-interactive` để hạn chế những phần chỉ thuộc một loại phiên.

Nếu một thiết lập cần có cho **tiến trình không chạy qua Fish**, cấu hình trong `config.fish` cũng không giải quyết được tất cả trường hợp. Hãy cân nhắc nơi khởi tạo môi trường ở cấp phiên người dùng, hệ điều hành hoặc service manager.

## 6. Fish `conf.d`: chia cấu hình thành snippet

Thư mục `conf.d` chứa các tệp **`*.fish`** được Fish tự nạp trong quá trình khởi động theo cơ chế của nó. Tính năng này giúp tách môi trường, plugin và phần tương tác thay vì để một `config.fish` dài khó kiểm soát.

Ví dụ:

```text
~/.config/fish/conf.d/
  10-editor.fish
  20-path.fish
  60-ui.fish
```

Mỗi snippet có thể chứa cú pháp Fish hợp lệ:

```fish
# ~/.config/fish/conf.d/10-editor.fish
set -gx EDITOR vim
```

Và:

```fish
# ~/.config/fish/conf.d/60-ui.fish
if status is-interactive
    alias ll 'ls -l'
end
```

### 6.1. Thứ tự nguồn nạp không giống cách source thủ công trong Bash

Theo cơ chế khởi tạo Fish hiện đại, các snippet cấu hình thường được nạp trong pha khởi tạo **trước khi nạp `config.fish` của người dùng**, với quy tắc thứ tự và ưu tiên các thư mục cấu hình người dùng, hệ thống, vendor.

Các snippet cùng tên từ nhiều vị trí có thể chịu quy tắc **ưu tiên/che khuất theo tên tệp**; không nên tự giả định “mọi file cùng tên đều chạy lần lượt” hay “mọi thư mục được nối lại rồi sắp toàn cục theo tên”. Chi tiết có thể thay đổi giữa phiên bản và cách đóng gói; khi xây thư viện phát hành rộng rãi, cần tra tài liệu startup của **đúng Fish đang triển khai**.

**Hệ quả thực tiễn:** đặt `30-path.fish` và `40-ui.fish` nhằm thể hiện thứ tự có chủ đích **trong bộ snippet mình quản lý**, nhưng đừng dùng tên số như hợp đồng thời gian thực giữa mọi snippet của các bên cài thêm.

### 6.2. Snippet cũng phải tránh tác dụng phụ

Ngay cả khi chia nhỏ file, Fish vẫn có thể chạy chúng khi gọi:

```sh
fish -c 'printf "%s\n" "OK"'
```

Nếu một snippet in dữ liệu ra stdout, lệnh chỉ định bởi `-c` có thể nhận output ngoài mong muốn. Nếu một snippet thay `PATH` theo kiểu tăng dần mỗi lần chạy, môi trường con có thể bị bùng nổ đường dẫn trùng nhau.

Một snippet startup tốt nên:

- Có nhiệm vụ đơn nhất và tên rõ ràng.
- Không hỏi người dùng trong pha non-interactive.
- Không tự chạy tải/cài phần mềm qua mạng.
- Không chạy lệnh có tác dụng phá hủy hoặc thay đổi tài nguyên lúc chỉ mở shell.
- Kiểm tra `status is-interactive` khi thiết lập prompt, alias/keybinding hoặc tính năng UI.
- Hạn chế biến global/universal không cần thiết.

### 6.3. `config.fish` không phải “file cần source tất cả snippet”

Vì Fish tự nạp `conf.d/*.fish`, không nên viết thêm một vòng lặp trong `config.fish` để `source` tất cả file đó lần nữa. Việc nạp lặp có thể làm tạo alias/function trùng, thêm PATH nhiều lần, đăng ký handler nhiều lần hoặc chạy plugin twice.

Nếu đang di chuyển cấu hình từ một tệp monolithic sang `conf.d`, nên xác định **một nguồn sở hữu** cho từng nhóm thiết lập, rồi xóa lời gọi trùng chứ không giữ cả hai “cho chắc”.

## 7. Fish `functions` và `completions`: tự nạp theo nhu cầu

Một điểm khác biệt đáng chú ý: Fish có cơ chế **tự tìm và nạp định nghĩa hàm** từ các thư mục trong biến `fish_function_path`, cùng cơ chế tự nạp completion từ `fish_complete_path`.

### 7.1. Một hàm trong tệp riêng

Ví dụ tạo tệp `~/.config/fish/functions/croot.fish`:

```fish
function croot --description 'Go to workspace'
    cd "$HOME/workspace"
end
```

Khi Fish cần hàm `croot`, nó có thể tự tìm `croot.fish` theo đường dẫn tìm hàm. Người dùng không nhất thiết phải thêm `source ~/.config/fish/functions/croot.fish` vào `config.fish`.

Ví dụ này chỉ có tác dụng khi thư mục `$HOME/workspace` tồn tại. Nếu không, `cd` báo lỗi; đó là hành vi dễ quan sát hơn so với âm thầm đổi sang một thư mục khác.

**Quy tắc tên:** tệp cho một hàm thường có tên phù hợp với hàm, ví dụ `croot.fish` định nghĩa `function croot ... end`. Đặt tệp sai tên có thể làm tính năng autoload không được kích hoạt lúc mong muốn.

### 7.2. Một định nghĩa completion

Ví dụ trong `~/.config/fish/completions/mytool.fish`:

```fish
complete -c mytool -l verbose -d 'Enable verbose output'
complete -c mytool -l dry-run -d 'Preview without changes'
```

Fish có thể tự nạp các lệnh `complete` tương ứng khi người dùng yêu cầu gợi ý cho lệnh `mytool`. Không nhất thiết chạy toàn bộ completion definitions lúc mở mọi shell.

**Cảnh báo bảo mật:** completion scripts và functions là **mã shell có thể được thực thi trong phiên người dùng**. Không lấy file completion từ nguồn không đáng tin hoặc thêm thư mục mà người khác có thể ghi vào đầu đường tìm kiếm.

### 7.3. Vì sao hàm có thể không xuất hiện khi chỉ xem `config.fish`?

Một hàm Fish có thể được tìm từ:

- File autoload dưới `functions/` của người dùng.
- Thư mục functions do hệ thống/vendor cung cấp.
- Định nghĩa trực tiếp trong `config.fish` hoặc một snippet.
- Hàm được một plugin hoặc lệnh trong phiên định nghĩa thêm.

Khi debug, xem cơ chế tìm hàm và vị trí định nghĩa thay vì kết luận “không có trong `config.fish` thì Fish không đọc hàm ấy”.

### 7.4. `funcsave` và tính bền vững của function

Trong Fish, một hàm bạn định nghĩa **tạm trong phiên hiện tại** có thể được lưu thành tệp autoload thông qua công cụ như `funcsave` khi chủ động yêu cầu. Đây là thao tác ghi cấu hình bền vững; nó không phải bước bắt buộc sau mỗi định nghĩa hàm.

Trước khi lưu, cần xem tên hàm có trùng hàm hệ thống/plugin hay không. Nếu trùng, file người dùng có thể **che khuất** hàm được cung cấp bởi nguồn khác.

## 8. Fish: biến global, local và universal khác với Zsh/Bash

Fish dùng builtin `set` để quản lý biến, với các scope và thuộc tính export. Trong Fish, các biến thường có thể là:

| Cú pháp Fish | Ý nghĩa khái quát |
| --- | --- |
| `set -l name value` | Biến **local** trong phạm vi phù hợp |
| `set -g name value` | Biến **global** của phiên Fish |
| `set -U name value` | Biến **universal** có thể được lưu và chia sẻ giữa các phiên Fish |
| `set -gx name value` | Biến global **exported** cho tiến trình con |
| `set -Ux name value` | Biến universal **exported**, cần thận trọng về tính bền vững |
| `set -e name` | Xóa một biến theo ngữ nghĩa scope/đối số được dùng |

Trong Bash/Zsh, biến môi trường được truyền cho tiến trình con khi `export`. Trong Fish, thuộc tính export được quản lý bằng `set -x`/`set -gx`/... thay vì cú pháp `export NAME=value` của POSIX shell.

### 8.1. Universal variable không chỉ tồn tại trong một terminal

```fish
# Minh hoa: set -U co the ton tai qua cac session Fish.
set -U MY_SHELL_PREFERENCE 'compact'
```

Khi dùng `-U`, giá trị có thể tồn tại sau khi shell hiện tại kết thúc và được các phiên Fish khác quan sát. Đây là tính năng hữu ích cho lựa chọn người dùng, nhưng **không nên dùng tùy tiện cho trạng thái tạm của một script**.

Nếu lệnh `set -U` nằm trong `config.fish` và được chạy lại ở mỗi lần mở Fish, nó có thể **ghi đè thay đổi người dùng đã thực hiện ở phiên trước**, khiến tùy chọn lưu bền vững trở nên vô nghĩa.

Tránh sửa thủ công file lưu universal variables. Dùng lệnh quản lý biến của Fish và kiểm tra scope trước khi thay đổi.

### 8.2. Kiểm tra biến thuộc scope nào

Trong Fish:

```fish
set -S PATH
set -S fish_user_paths
set -S EDITOR
```

Tùy phiên bản, `set -S` hiển thị thông tin về scope, trạng thái export và giá trị của biến. Đây là cách an toàn hơn để biết **biến đến từ đâu** so với việc chỉ chạy `echo $PATH` rồi phỏng đoán.

Nếu có biến nhạy cảm, **đừng in nguyên giá trị ra log hoặc chia sẻ ảnh màn hình**. Hãy kiểm tra thông tin không nhạy cảm hoặc che dữ liệu bí mật trước khi báo lỗi.

### 8.3. Fish là shell có list semantics

Trong Fish, một biến có thể chứa nhiều phần tử:

```fish
set -l items 'one item' 'second item' ''
for item in $items
    printf 'ITEM=<%s>\n' "$item"
end
```

Ở đây `$items` mở rộng thành các phần tử, và Fish **không tự tách chuỗi tại dấu cách theo kiểu POSIX shell**. Khác biệt này liên quan trực tiếp đến cách bạn cấu hình `PATH` và truyền danh sách đường dẫn.

Đừng sao chép nguyên `for x in "$@"` từ Bash sang Fish: Fish dùng `$argv` cho đối số hàm và có quy tắc quoting/mảng khác.

## 9. Cấu hình PATH đúng cách: Zsh khác Fish như thế nào?

**PATH** quyết định những thư mục được tìm kiếm khi shell cần chạy một lệnh không ghi đường dẫn tuyệt đối. Đây là biến vừa quan trọng cho tiện dụng, vừa liên quan bảo mật: **thêm một thư mục không đáng tin vào đầu PATH có thể khiến chương trình giả mạo được chạy trước chương trình thật**.

### 9.1. Trong Zsh, `PATH` và mảng `path` có liên hệ

```zsh
# Chi doc danh sach duong dan trong Zsh:
print -rl -- $path
```

Zsh hỗ trợ mảng `path` liên kết với chuỗi `PATH`. Một ví dụ chỉ thêm thư mục tồn tại:

```zsh
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

Điểm chính:

- `[[ -d ... ]]` là cú pháp điều kiện Zsh/Bash phù hợp, không phải `test` của Fish.
- `"$HOME/.local/bin"` giữ một đường dẫn có khoảng trắng làm **một phần tử mảng**.
- `typeset -U path` giúp tránh phần tử trùng, theo cơ chế và thứ tự của Zsh.
- Nếu thư mục được đưa lên đầu PATH, chương trình trong thư mục đó có **ưu tiên phân giải cao hơn** những nơi sau.

Đừng thêm `.` hoặc một thư mục chung cho nhiều người ghi vào **đầu PATH** chỉ để tiện chạy lệnh. Với script quan trọng, cân nhắc đường dẫn tuyệt đối tới chương trình đã được xác minh.

### 9.2. Trong Fish, ưu tiên `fish_add_path` nếu có

Trong các bản Fish hiện đại có `fish_add_path`:

```fish
if test -d "$HOME/.local/bin"
    fish_add_path "$HOME/.local/bin"
end
```

Lệnh này quản lý việc thêm đường dẫn theo quy tắc Fish và thường giúp tránh lặp phần tử. Tuy nhiên, **tùy tùy chọn và phiên bản, nó có thể cập nhật `fish_user_paths` theo cách tồn tại qua phiên Fish**; vì vậy không nên coi nó chỉ là phép thay đổi tạm của một lệnh con.

Khi muốn xem trạng thái:

```fish
for directory in $PATH
    printf '%s\n' "$directory"
end

set -S fish_user_paths
```

Nếu đã thêm thư mục qua cấu hình và muốn chuyển nơi quản lý, kiểm tra **cả cấu hình và universal variables**; xóa dòng trong `config.fish` chưa chắc xóa ngay giá trị từng được lưu vào `fish_user_paths`.

### 9.3. Vì sao không viết nguyên lệnh `export PATH=...` của Zsh vào Fish?

Ví dụ POSIX/Zsh:

```zsh
export PATH="$HOME/.local/bin:$PATH"
```

Fish không lấy dòng này làm cú pháp gán biến thông thường tương đương. Cú pháp Fish điển hình là:

```fish
set -gx PATH "$HOME/.local/bin" $PATH
```

Trong Fish, `PATH` được xử lý theo quy tắc biến đường dẫn có nhiều phần tử; khi xuất sang chương trình ngoài, nó tương ứng dạng môi trường mà chương trình chờ. **Không** lấy chuỗi colon-separated đã ghép của POSIX shell rồi ép vào một phần tử list mà không hiểu cách Fish xử lý biến path.

Đối với Fish có `fish_add_path`, giải pháp ấy thường dễ bảo trì hơn việc tái tạo toàn bộ PATH theo chuỗi thủ công.

### 9.4. PATH thay đổi do startup có thể không được script khác nhìn thấy

Giả sử bạn thêm `$HOME/.local/bin` trong `.zshrc`. Một script khởi chạy bằng `sh script.sh` từ terminal Zsh đã mở **có thể kế thừa PATH ấy**, bởi Zsh xuất PATH cho tiến trình con. Nhưng cùng script chạy từ cron hoặc service manager **không đi qua terminal Zsh đó** nên có thể nhận PATH khác.

Tương tự, Fish có thể đưa đường dẫn vào PATH của shell mà nó khởi chạy, nhưng không tự thay đổi môi trường của một chương trình được khởi chạy **ngoài cây tiến trình của Fish**.

**Nguyên tắc:** chương trình con kế thừa môi trường của **tiến trình cha trực tiếp trong luồng khởi chạy**, không truy tìm một dotfile của người dùng chỉ vì file ấy tồn tại trên đĩa.

## 10. Bash để đối chiếu: đừng sao chép chiến lược nạp tệp của Bash sang Zsh

Trong Bash chạy theo chế độ thông dụng:

- **Interactive login Bash** thường đọc `/etc/profile` rồi **tệp đầu tiên tồn tại** trong `~/.bash_profile`, `~/.bash_login`, `~/.profile`.
- **Interactive non-login Bash** thường đọc `~/.bashrc`, ngoài các cấu hình hệ thống nếu bản phân phối thiết lập thêm.
- **Non-interactive Bash** có thể đọc tệp từ biến **`BASH_ENV`** theo quy tắc Bash, chứ không mặc định nạp `~/.bashrc`.
- Khi Bash được gọi dưới tên `sh` hoặc với tùy chọn đặc biệt, quy tắc có thể khác; không suy các quy tắc trên cho mọi chế độ.

Bảng tóm tắt:

| Ý định | Bash thường dùng | Zsh thường dùng | Fish thường dùng |
| --- | --- | --- | --- |
| Cấu hình interactive | `~/.bashrc` | `~/.zshrc` | `config.fish`/`conf.d` có guard `status is-interactive` |
| Môi trường login | `~/.bash_profile`, `~/.bash_login` hoặc `~/.profile` | `~/.zprofile` và đôi khi `~/.zlogin` | Logic `status is-login` trong file Fish |
| Cấu hình rất sớm/non-interactive | `BASH_ENV` tùy trường hợp | `.zshenv` có phạm vi rộng | `config.fish`/`conf.d` theo startup, cần chặn UI |
| Completion/hàm tự nạp | Thường phải cấu hình rõ bằng builtin/script | Tính năng autoload và `compinit` | `functions/` và `completions/` |
| Ngôn ngữ script | Bash có phần mở rộng của POSIX | Zsh có cú pháp/option riêng | Fish không tương thích POSIX sh |

**Lưu ý:** trong Bash, một cấu hình `.bash_profile` thường chủ động source `.bashrc` nếu muốn dùng chung cấu hình interactive, nhưng điều đó là **do người dùng/đơn vị cài đặt quyết định**, không nên suy mỗi login Bash tự đọc cả hai tệp theo cùng cách.

Tương tự, việc đặt `source ~/.zshrc` vào `.zprofile` để “chắc chắn đọc” thường làm **chạy trùng** phần interactive, vì interactive login Zsh vốn có thể đọc `.zshrc` theo quy trình bình thường.

### 10.1. `BASH_ENV` không phải `.zshenv`

Tên giống nhau dễ gây nhầm. `BASH_ENV` là **tên biến môi trường** có thể chỉ một tệp startup được non-interactive Bash đọc trong các điều kiện thích hợp. `.zshenv` là **tên dotfile** của Zsh có quy tắc tìm/nạp riêng.

Đừng đặt `BASH_ENV=$HOME/.zshenv` chỉ vì muốn “dùng chung environment”: hai ngôn ngữ có thể có cú pháp khác và cấu hình an toàn cho một shell không tự an toàn cho shell kia.

### 10.2. Chạy script bằng interpreter được chọn, không dựa vào shell mặc định

Một script mở đầu bằng:

```sh
#!/bin/sh
printf 'Portable shell script\n'
```

nên dùng cú pháp POSIX sh nếu muốn chạy di động. Nếu script cần mảng Bash, biểu thức `[[ ... ]]` hoặc `mapfile`, cần chọn **Bash** rõ ràng; nếu script dùng `set -gx` hoặc `function name ... end`, đó là cú pháp **Fish**.

Việc bạn đang gõ trong terminal Zsh không có nghĩa `#!/bin/sh` sẽ được Zsh thực thi. Khi gọi `sh script.sh`, interpreter thực sự là chương trình `sh` được gọi.

## 11. PowerShell profile là một cơ chế khác nữa

Trong PowerShell, biến tự động **`$PROFILE`** cung cấp đường dẫn đến profile script tương ứng với người dùng/host, đồng thời có các thuộc tính cho profile dùng chung giữa các host hoặc riêng từng host.

Ví dụ **chỉ quan sát**:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost

Test-Path -LiteralPath $PROFILE
```

PowerShell có nhiều phạm vi profile (AllUsers/CurrentUser, AllHosts/CurrentHost). Thứ tự đọc và đường dẫn cụ thể phụ thuộc host, nền tảng và phiên bản; khi debug cần kiểm tra đúng giá trị `$PROFILE` **trong chính phiên PowerShell đang có vấn đề**.

### 11.1. PowerShell không đọc `.zshrc` hoặc `config.fish` như profile của nó

Một terminal emulator khởi chạy `pwsh` sẽ theo cơ chế profile của PowerShell, không tự đọc `~/.zshrc` chỉ vì người dùng từng dùng Zsh trên cùng máy.

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

Không dán nguyên lệnh `export PATH=...` của Zsh vào PowerShell profile; PowerShell dùng cú pháp như `$env:PATH` và xử lý đường dẫn theo OS/host khác nhau.

### 11.2. Khởi chạy không profile để chẩn đoán

PowerShell có tùy chọn:

```text
pwsh -NoProfile
```

Nó giúp mở một phiên không nạp profile PowerShell theo chế độ ấy. Đây là cách **tách lỗi profile khỏi lỗi PowerShell core**; không có nghĩa chương trình không còn kế thừa biến môi trường từ tiến trình cha hoặc không bị chính host/OS áp chính sách khác.

Tương tự, Zsh và Fish có những tùy chọn khởi chạy giảm/bỏ qua cấu hình theo phiên bản, nhưng quy tắc chính xác khác nhau. Không dùng `-NoProfile` cho Fish hoặc Zsh và mong nó hiểu như PowerShell.

## 12. Môi trường được kế thừa: điểm chung của cả ba shell

Khi một process tạo child process, môi trường đã được **export** là một phần dữ liệu mà child thường nhận theo API hệ điều hành. Điều này giải thích tại sao:

- Cấu hình `PATH` trong interactive Zsh có thể ảnh hưởng một chương trình được Zsh khởi chạy sau đó.
- Một `fish -c` được khởi chạy bởi Bash có thể kế thừa biến do Bash export, ngay cả khi không có file Fish nào đặt biến ấy.
- Một lệnh chạy từ service manager không mặc nhiên nhận biến mà người dùng đã đặt trong `.zshrc` hoặc `config.fish` của một cửa sổ terminal khác.
- Thay đổi biến trong child không tự cập nhật ngược lại môi trường của parent.

### 12.1. Ví dụ quan sát trong Zsh

```zsh
export DEMO_ENV='from-parent-zsh'

zsh -c 'print -r -- "Zsh child: $DEMO_ENV"'
fish -c 'printf "Fish child: %s\n" "$DEMO_ENV"'
```

Nếu `fish` đã được cài và các tệp startup không ghi đè `DEMO_ENV`, cả hai child đều có thể đọc biến đã export. Không cần đặt biến ấy vào cả hai dotfile để child kế thừa.

### 12.2. Ví dụ quan sát trong Fish

```fish
set -gx DEMO_ENV 'from-parent-fish'

fish -c 'printf "Fish child: %s\n" "$DEMO_ENV"'
zsh -c 'print -r -- "Zsh child: $DEMO_ENV"'
```

Một lần nữa, các lệnh chỉ hoạt động khi chương trình đích được cài. Với biến quan trọng, kiểm tra **cả xuất biến lẫn script startup có ghi đè nó hay không**.

### 12.3. Không dùng environment cho mọi loại dữ liệu

Biến môi trường thường là dữ liệu **dạng chuỗi được truyền cho tiến trình con** và có phạm vi rộng hơn một biến shell cục bộ. Chúng có thể bị quan sát qua công cụ hệ thống, log hoặc tiến trình được cấp quyền.

Không export mật khẩu, token và bí mật không cần thiết vào toàn bộ cây tiến trình chỉ để dùng một alias. Nếu công cụ cần secret, chọn cơ chế quản lý secret và quyền phù hợp, hạn chế bên nhận và vòng đời.

### 12.4. Session mới không làm các shell khác tự đọc dotfile

Khi mở một terminal mới, shell mới có thể đọc tệp startup của chính nó. Nhưng **một tiến trình đang chạy** thường không tự đọc lại dotfile khi file thay đổi. Việc sửa file cấu hình không đồng nghĩa mọi shell hiện có đều nhận cấu hình mới.

Nếu bạn muốn áp dụng ngay trong shell hiện tại, có thể source đúng file theo cú pháp của shell, nhưng điều đó **thực thi mã trong phiên hiện tại**, có thể thay PATH, alias, trap, working directory hoặc các biến đang dùng. An toàn nhất là thử trong **một shell mới** trước, rồi quyết định có cần reload ở phiên làm việc quan trọng hay không.

## 13. Kiểm tra loại phiên và nguồn cấu hình thay vì đoán

Cách chẩn đoán tốt nhất là làm một thí nghiệm **có kiểm soát**, không sửa trực tiếp dotfile chính rồi đóng mọi terminal. Mục tiêu là phân biệt “file không được đọc”, “file đã đọc nhưng nhánh `if` không chạy” và “file chạy nhưng biến không được export”.

### 13.1. Thử các chế độ Zsh

Khi Zsh đã được cài, thử trong một terminal dùng cho bài tập:

```sh
zsh -c 'print -r -- "plain -c; interactive=$options[interactive]"'
zsh -l -c 'print -r -- "login -c; login=$options[login]"'
zsh -i -c 'print -r -- "interactive -c; interactive=$options[interactive]"'
```

Hai lệnh có `-c` đều yêu cầu thực thi lệnh được truyền. Tùy chọn `-l` yêu cầu chế độ login, còn `-i` yêu cầu interactive.

**Chú ý:** dùng `-i` khi không có TTY có thể dẫn đến thông báo job control/terminal khác thường. Mẫu trên chỉ để quan sát sự khác biệt, không phải hợp đồng rằng mọi cấu hình startup sẽ in ra giống nhau.

### 13.2. Thử các chế độ Fish

```sh
fish -c 'status is-interactive; and echo interactive; or echo noninteractive'
fish -l -c 'status is-login; and echo login; or echo nonlogin'
fish -i -c 'status is-interactive; and echo interactive; or echo noninteractive'
```

Đây là các lệnh **Fish nằm trong chuỗi `-c`**. `and`/`or` là cú pháp điều kiện Fish; shell bao ngoài chỉ truyền chuỗi lệnh có nháy đơn như dữ liệu. Nếu có cấu hình chặn tương tác hoặc startup error, một số lời gọi có thể cho log không mong muốn — đó chính là tín hiệu cần điều tra.

Tương tự Zsh, việc ép `-i` trong một môi trường không có terminal có thể gây khác biệt do ứng dụng hoặc cấu hình hiện tại.

### 13.3. Đối chiếu khi shell được gọi bởi trình quản lý khác

Các ngữ cảnh cần thử riêng:

| Cách khởi chạy | Câu hỏi cần xác minh |
| --- | --- |
| Terminal mở trực tiếp Zsh | Terminal có yêu cầu login shell không? `ZDOTDIR` là gì? |
| Từ Zsh gõ `fish` | Fish có nhận PATH/EDITOR đã export từ Zsh không? |
| Từ Fish gõ `zsh` | Zsh non-login mới có đọc `.zprofile` không? |
| `zsh -c '...'` | `.zshenv` có tạo output/đổi PATH gây bất ngờ không? |
| `fish -c '...'` | Fish config/snippets có logic interactive không được guard không? |
| SSH remote command | Có pty hay không; login/interactive thực tế của remote shell? |
| CI hoặc service manager | Ai thiết lập PATH và environment trước khi shell được gọi? |
| PowerShell `pwsh -NoProfile` | Vấn đề còn xuất hiện khi không load PowerShell profile không? |

Không giả định rằng gọi `ssh host command` và mở `ssh host` sẽ đọc **cùng các startup files**. Shell được sshd gọi, có hay không pty, tham số `-c` và cấu hình máy đích đều quan trọng.

### 13.4. Kiểm tra file hiện hữu mà không tự tạo thêm

Trong Zsh:

```zsh
for file in "${ZDOTDIR:-$HOME}"/.zshenv \
            "${ZDOTDIR:-$HOME}"/.zprofile \
            "${ZDOTDIR:-$HOME}"/.zshrc \
            "${ZDOTDIR:-$HOME}"/.zlogin
do
    if [[ -f "$file" ]]; then
        print -r -- "exists: $file"
    fi
done
```

Trong Fish:

```fish
if test -f "$HOME/.config/fish/config.fish"
    printf 'Found default-location config.fish\n'
end
```

Hai ví dụ **chỉ kiểm tra tồn tại**; chúng không chứng minh shell đã source file nào. Với Fish, nếu `XDG_CONFIG_HOME` không ở mặc định, cần kiểm tra đường dẫn cấu hình thực; lệnh ví dụ cố ý ghi rõ “default-location”.

## 14. Bắt bệnh lỗi startup theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Mở terminal Zsh có alias nhưng `zsh -c` không có | Alias đặt trong `.zshrc` chỉ dùng interactive | Không phụ thuộc alias khi viết script; gọi chương trình thật |
| `zsh -c` xuất thêm lời chào trước JSON | `.zshenv` hoặc file được source từ đó in stdout | Chuyển greeting vào `.zshrc` hoặc guard interactive |
| Login Zsh thêm PATH hai lần | `.zprofile` và `.zshrc` đều sửa PATH hoặc source chéo | Đặt một chủ sở hữu; dùng danh sách không trùng |
| Fish `fish -c` bị hỏi nhập liệu | `config.fish`/snippet chạy `read` không guard | Dùng `status is-interactive` trước UI |
| File Fish function không tự hoạt động | Sai tên file, sai `fish_function_path` hoặc hàm bị che khuất | Kiểm tra chức năng autoload và vị trí hàm |
| Completion Fish không xuất hiện | Sai tên file/đường tìm completion hoặc command không đúng | Xem `fish_complete_path` và file `*.fish` tương ứng |
| Xóa `fish_add_path` nhưng PATH vẫn có thư mục cũ | `fish_user_paths` được lưu bền vững | Kiểm tra `set -S fish_user_paths` trước khi xóa giá trị |
| Zsh vẫn dùng file `.zshrc` không đúng chỗ | `ZDOTDIR` trỏ tới thư mục khác | Quan sát `ZDOTDIR` và file startup đã dùng |
| CI không tìm thấy lệnh trong `~/.local/bin` | PATH được đặt chỉ trong interactive/login shell | Đặt PATH rõ trong CI/job hoặc môi trường tạo tiến trình |
| SSH remote command có output thừa | Startup file in prompt/greeting hoặc plugin log ra stdout | Bỏ output không cần thiết trong startup non-interactive |
| `source` file báo lỗi cú pháp | Nạp file của shell khác, ví dụ Fish trong Zsh | Chọn đúng interpreter và cú pháp tương thích |
| PowerShell mở nhanh với `-NoProfile` nhưng bình thường chậm | Profile/script được import chạy nhiều tác vụ | Kiểm tra profile, module và lệnh khởi tạo |
| `PATH` đổi sau khi login trên macOS | Cấu hình hệ thống hoặc công cụ đường dẫn chạy ở pha login | Xem thứ tự file hệ thống/user và chính sách PATH thực |
| Shell mở chậm sau khi cài plugin | Plugin manager, completion hoặc network chạy lúc startup | Chỉ khởi tạo khi interactive; đánh giá số lần source |
| Một hàm trùng tên với lệnh thật | User function/alias che command hoặc PATH ưu tiên đường dẫn khác | Dùng lệnh kiểm tra kiểu như `type`, `whence` hoặc công cụ Fish |

### 14.1. Chẩn đoán cú pháp trước khi chạy lại cấu hình

Với Zsh có thể kiểm tra **cú pháp của một file**, không tự chạy phần thân:

```sh
zsh -n "$HOME/.zshrc"
```

Nếu dùng `ZDOTDIR`, thay đường dẫn bằng **tệp thực tế**. `zsh -n` giúp tìm lỗi parse, nhưng **không chứng minh mọi lệnh bên trong chạy thành công** hoặc an toàn.

Fish có công cụ kiểm tra cú pháp:

```sh
fish -n "$HOME/.config/fish/config.fish"
```

Đường dẫn Fish trên áp dụng cho vị trí mặc định; khi `XDG_CONFIG_HOME` đã thay đổi, dùng đúng path. Việc không có lỗi cú pháp **không** đảm bảo plugin, PATH, mạng hay command mà file gọi sẽ thành công lúc runtime.

### 14.2. Khi cần biết một tên lệnh đang trỏ đến đâu

Trong Zsh:

```zsh
whence -va python
whence -va git
```

Trong Fish:

```fish
type -a python
type -a git
```

Đây là ví dụ **quan sát** phân giải lệnh. Thay `python`/`git` bằng chương trình đang gặp vấn đề. Nếu chương trình không cài, công cụ sẽ báo không tìm thấy; đó không phải lỗi startup bắt buộc.

Hãy phân biệt tên có thể trỏ tới **alias, function, builtin hoặc executable**. Việc một lệnh chạy được ở prompt không chứng minh chương trình ngoài tương ứng có trong PATH mà script non-interactive sẽ sử dụng.

### 14.3. Đo thời gian nhưng đừng tối ưu bằng cách bỏ kiểm tra bảo mật

Một số cấu hình Zsh mất thời gian khởi động vì chạy plugin manager, `compinit` nhiều lần hoặc kiểm tra mạng. Có thể đo thời gian startup một phiên thử nghiệm:

```sh
# Neu moi truong co tien ich time:
time zsh -i -c 'exit'
time fish -i -c 'exit'
```

Kết quả có thể bị ảnh hưởng bởi hệ thống đang tải, cache, terminal không gắn TTY và việc bật chế độ interactive cưỡng bức. Đừng tối ưu chỉ từ một lần đo. **Không tắt kiểm tra an toàn của completion hay source script ở thư mục không đáng tin chỉ để tiết kiệm vài mili giây**.

## 15. Chuyển từ Zsh sang Fish hoặc ngược lại mà không phá cấu hình

Không có một lệnh chuyển đổi dotfile tự động đáng tin để biến toàn bộ cú pháp Zsh thành Fish. Hãy chuyển **ý định cấu hình**, không chỉ thay đuôi file.

### 15.1. Lập bảng kiểm kê trước khi chuyển

| Nội dung hiện có | Zsh | Fish | Cách chuyển an toàn |
| --- | --- | --- | --- |
| Biến môi trường | `export NAME=value` | `set -gx NAME value` | Xác định scope và có cần export không |
| PATH | `path=(...)`, `export PATH=...` | `fish_add_path`, `set -gx PATH ...` | Kiểm tra thứ tự, độ tin cậy, duplicate |
| Alias | `alias ll='ls -l'` | `alias ll 'ls -l'` hoặc function | Thử tham số và quoting |
| Function | `name() { ... }` | `function name ... end` | Viết lại logic điều kiện, đối số |
| Đối số hàm | `"$@"`, `$1` | `$argv`, `$argv[1]` | Bảo toàn từng đối số; tránh tự tách chuỗi |
| Điều kiện | `if [[ ... ]]; then ... fi` | `if test ...; ...; end` | Chuyển cú pháp chứ không sao chép nguyên |
| Vòng lặp | `for x in ...; do ...; done` | `for x in ...; ...; end` | Xác nhận xử lý list và glob |
| Prompt | `PROMPT=...` | Hàm `fish_prompt` | Không dùng chuỗi prompt Zsh làm lệnh Fish |
| Completion | `compinit`, `fpath`, script completions | `completions/*.fish`, `complete` | Dùng đúng định dạng của từng shell |
| Login-only | `.zprofile` hoặc `.zlogin` | `status is-login` | Chỉ đặt thiết lập cần cho login |
| Interactive-only | `.zshrc` | `status is-interactive` | Giữ startup non-interactive sạch |

### 15.2. Thực hiện theo từng nhóm nhỏ

1. **Sao lưu** tệp cấu hình thật trước khi sửa, theo cơ chế lưu trữ tin cậy và quyền phù hợp.
2. Bắt đầu với cấu hình **tối giản**, có thể mở shell mới thành công.
3. Di chuyển biến môi trường không nhạy cảm, rồi kiểm tra PATH.
4. Di chuyển các function/alias có ít phụ thuộc, sau đó mới tới completion và prompt.
5. Thử cả `-c` non-interactive và phiên interactive, login và non-login nếu công việc cần.
6. Chỉ khi đã kiểm tra, mới cân nhắc thay **login shell mặc định** trong cấu hình tài khoản.

Không thay `/etc/passwd` hoặc lệnh đổi login shell bằng cách đoán; thay đổi login shell nên dùng công cụ được hệ thống cho phép và hiểu ảnh hưởng tới SSH, recovery và môi trường làm việc.

### 15.3. Đừng đặt Fish làm interpreter cho script POSIX

Nếu có một script:

```sh
#!/bin/sh
if [ "$#" -ne 1 ]; then
    printf 'Need one argument\n' >&2
    exit 2
fi
printf 'Argument=<%s>\n' "$1"
```

thì script ấy nên tiếp tục chạy bằng `sh` theo hợp đồng. Việc đổi shell tương tác sang Fish **không đòi** bạn chuyển mọi script POSIX sang Fish.

Nếu muốn viết **một script Fish mới**, dùng shebang phù hợp với nơi chương trình Fish được cài và viết lại cú pháp; hãy kiểm tra interpreter thật trên máy đích, không suy vị trí từ hình thức prompt.

### 15.4. Chuyển prompt và completion thường khó hơn biến môi trường

Zsh có mô hình prompt expansion qua `PROMPT`, completion system và plugin riêng. Fish dùng các function như `fish_prompt` và cú pháp `complete`. Không nên gán nguyên một chuỗi prompt Zsh với mã `%n`/`%m` vào Fish rồi hy vọng nó tự render.

Với plugins, ưu tiên tài liệu **đúng phiên bản** và chỉ nạp thư viện từ nguồn đáng tin. Plugin có thể chạy mã ngay khi startup, thay PATH hoặc đăng ký handler; đây là một phần của **chuỗi tin cậy khi khởi chạy shell**.

## 16. Bảo mật và độ tin cậy của startup files

Một dotfile không chỉ là dữ liệu cấu hình. Khi shell **source** hoặc nạp file startup, nó **thực thi mã với quyền của chính shell ấy**. Một dòng vô hại như đặt prompt khác hoàn toàn với việc chạy chương trình tải code từ mạng, thay biến môi trường hoặc sửa quyền thư mục.

### 16.1. Tránh source từ đường dẫn không đáng tin

Ví dụ cấu trúc cần thẩm định:

```zsh
# Khong tu dong nap neu duong dan co the bi ben khac ghi:
# source "$some_shared_dir/zsh/plugin.zsh"
```

Nguy cơ không nằm ở lệnh `source` tự nó, mà ở **đường dẫn, quyền ghi và nội dung file được thực thi**. Nếu một thư mục trong danh sách plugin hoặc autoload function có quyền ghi cho người khác, một file giả mạo có thể được chạy trong phiên người dùng.

Các lưu ý:

- Kiểm tra quyền và chủ sở hữu dotfile, thư mục cha và plugin trước khi nạp.
- Không coi URL, tệp tải xuống hoặc file nằm trong thư mục tạm công cộng là đáng tin chỉ vì tên giống plugin.
- Không tắt cảnh báo permission của Zsh completion chỉ để tránh bước kiểm tra.
- Tránh đưa thư mục mà người khác có thể ghi vào **đầu PATH**, `fpath` của Zsh hoặc `fish_function_path` của Fish.
- Không chạy shell cấu hình chưa được kiểm tra dưới quyền quản trị để “chắc chắn hoạt động”.

### 16.2. Hạn chế `eval` với dữ liệu không tin cậy

Một số trình quản lý phiên bản công cụ yêu cầu cấu hình động bằng đoạn lệnh mà chương trình của nó in ra. Trước khi dùng cấu trúc như:

```zsh
# Chi minh hoa, KHONG chay khi chua xac minh tool:
# eval "$(trusted_tool init zsh)"
```

cần biết chương trình `trusted_tool` nào đang được PATH phân giải, nó có thật sự đến từ nguồn tin cậy không và output có phù hợp với shell hiện tại không.

Một lời gọi `eval` biến **chuỗi đầu ra** thành mã shell. Nếu chương trình hoặc PATH bị kiểm soát bởi bên khác, đây là rủi ro thực thi mã ngay lúc mở terminal. Với Fish cũng phải thẩm định tương tự các cách nạp mã động dù cú pháp khác.

### 16.3. Startup không nên có tác dụng phụ lớn

Hành động trong startup file được thực hiện **mỗi khi shell thuộc chế độ phù hợp khởi chạy**. Một thao tác “chỉ chạy một lần” đặt sai chỗ có thể chạy hàng chục lần khi IDE tạo terminal, tool khởi chạy subshell hoặc script dùng shell lồng nhau.

Tránh:

- Tải/cài gói hoặc cập nhật hệ thống tự động.
- Tạo hoặc xóa tệp theo đường dẫn không xác thực.
- Khởi chạy service/daemon mới mỗi lần mở terminal.
- Hỏi mật khẩu hay đọc stdin trong đường khởi động non-interactive.
- In banner vào stdout của lệnh dành cho máy đọc.
- Ghi đè biến như `PATH`, `HOME`, `XDG_CONFIG_HOME` theo giá trị tùy tiện.

Nếu có nhiệm vụ định kỳ hoặc quản lý service, sử dụng **scheduler/service manager** thay cho logic chạy lúc mở shell.

### 16.4. PATH có thể bị các công cụ khác sửa sau đó

Trên một số hệ thống, cấu hình login toàn hệ thống hoặc trình quản lý phiên bản có thể **thiết lập lại hoặc thêm đường dẫn** sau giai đoạn user file đã chạy. Việc nhìn thấy PATH khác dự kiến không nhất thiết nghĩa file của bạn chưa được đọc.

Khi debug, hãy quan sát **giá trị PATH sau từng lớp** theo chế độ login/interactive, rồi tìm nơi sở hữu thiết lập; không thêm cùng một thư mục vào tất cả dotfiles để “thắng” lần ghi cuối.

### 16.5. Tránh lưu secrets trong dotfile

Ví dụ không nên áp dụng:

```zsh
# KHONG NEN:
# export API_TOKEN='secret-value'
```

File trong home directory có thể xuất hiện trong bản sao lưu, kho dotfiles, ảnh màn hình hoặc công cụ đồng bộ. Biến được export còn đi tới các tiến trình con. Cần dùng cơ chế quản lý bí mật thích hợp, ít quyền nhất và chỉ cấp dữ liệu khi ứng dụng thật sự cần.

## 17. Thử startup file trong vùng riêng thay vì sửa profile thật

Một cách an toàn để học là tạo **thư mục cấu hình dùng riêng cho thí nghiệm**, viết file mẫu vào đó, khởi chạy shell con rồi dọn tài nguyên tạm.

### 17.1. Thử một `.zshrc` cô lập ở mức người dùng

Ví dụ chạy trong POSIX shell/Bash trên máy có `zsh` và tiện ích `mktemp -d` phù hợp:

```sh
#!/bin/sh

umask 077
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/zsh-lab.XXXXXXXX") || exit 3

cleanup() {
    rm -f "$tmp_dir/.zshrc"
    rmdir "$tmp_dir"
}
trap 'cleanup' 0

printf "print -r -- 'LAB: zshrc loaded'\n" > "$tmp_dir/.zshrc" || exit 3

ZDOTDIR="$tmp_dir" zsh -i -c 'print -r -- "LAB: command executed"'
status=$?
printf 'Child status=%s\n' "$status"
exit "$status"
```

Lưu đoạn này thành một **script thử nghiệm riêng** trước khi chạy; không dán các câu `exit` vào terminal tương tác chính. Script chỉ xóa tệp `.zshrc` do chính nó tạo và xóa thư mục bằng `rmdir`, **không xóa đệ quy bất kỳ thư mục người dùng nào**.

Vì ví dụ ép `-i` trong một tiến trình chạy từ script, nếu môi trường không có TTY, Zsh có thể in thông báo liên quan job control. Điều đó không tự chứng minh `.zshrc` lỗi.

**Giới hạn:** `ZDOTDIR` tách phần lớn dotfile **của người dùng** được Zsh tìm theo biến đó, nhưng không cô lập hoàn toàn cấu hình toàn hệ thống, biến môi trường kế thừa hoặc chương trình plugin khác. `mktemp` cũng có khác biệt cú pháp giữa các hệ; chỉ dùng mẫu trên khi tiện ích hỗ trợ.

### 17.2. Thử một `config.fish` trong XDG config riêng

Ví dụ POSIX shell tạo thư mục tạm và chạy Fish con:

```sh
#!/bin/sh

umask 077
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/fish-lab.XXXXXXXX") || exit 3

cleanup() {
    rm -f "$tmp_dir/fish/config.fish"
    rmdir "$tmp_dir/fish" 2>/dev/null || :
    rmdir "$tmp_dir" 2>/dev/null || :
}
trap 'cleanup' 0

mkdir "$tmp_dir/fish" || exit 3
printf "if status is-interactive\n    echo 'LAB: interactive Fish'\nend\n" \
    > "$tmp_dir/fish/config.fish" || exit 3

XDG_CONFIG_HOME="$tmp_dir" fish -c \
    'printf "%s\n" "LAB: noninteractive Fish command"'
status=$?
printf 'Child status=%s\n' "$status"
exit "$status"
```

Với Fish non-interactive thông thường, nhánh **`status is-interactive`** của config mẫu không chạy, nên stdout chỉ chứa dữ liệu mà lệnh `-c` in ra nếu không có cấu hình ngoài khác xen vào.

Vùng XDG này là riêng cho bài thực hành; tuy nhiên Fish vẫn có thể nhận biến môi trường từ shell cha và chạy một số cấu hình hệ thống/vendor được cài. Vì vậy đây là **thử nghiệm giới hạn phạm vi user config**, không phải sandbox bảo mật hoặc môi trường tách biệt tuyệt đối.

### 17.3. Không dùng lệnh thử nghiệm có tác dụng ngoài phạm vi

Không dùng hai mẫu trên với `sudo`, không đặt `TMPDIR` thành thư mục của người khác và không sửa script để xóa tùy ý nhiều file. Nếu chương trình con không có sẵn, script phải báo lỗi và cleanup tài nguyên nó đã tạo; đừng tự tải/cài Zsh/Fish ngay trong startup để “sửa” thiếu dependency.

### 17.4. Cách thử stdout sạch

Một cách kiểm tra nhanh xem startup file có vô tình in dữ liệu ngoài mong muốn không là chạy một lệnh `-c` có output kỳ vọng cố định:

```sh
zsh -c 'print -r -- "PAYLOAD"'
fish -c 'printf "%s\n" "PAYLOAD"'
```

Kỳ vọng về **stdout** của mỗi lần gọi là `PAYLOAD` và một newline. Nếu có greeting/plugin log chen trước, hãy tìm file startup hoặc snippet đã in output ấy. Cần nhớ stderr vẫn có thể chứa cảnh báo hợp lệ; khi ứng dụng dùng một giao thức máy đọc, cần thiết kế hợp đồng riêng cho cả stdout, stderr và exit status.

Không dùng output sạch như bằng chứng duy nhất rằng mọi plugin an toàn: mã startup có thể tác động biến môi trường hoặc hệ thống mà không in gì.

## 18. Hai cấu hình mẫu có thể bảo trì: Zsh và Fish

Phần này tổng hợp các nguyên tắc thành **hai bộ ví dụ độc lập**. Mục đích là minh họa vị trí đúng, không yêu cầu người học thay ngay cấu hình hiện có.

### 18.1. Bộ Zsh: tệp sớm tối giản, môi trường login và giao diện interactive

**Tệp `.zshenv`:** trong một cấu hình không cần biến rất sớm, có thể để trống hoặc chỉ ghi chú:

```zsh
# ~/.zshenv
# Giu toi gian. Khong echo, khong prompt, khong doc stdin.
```

**Tệp `.zprofile`:**

```zsh
# ~/.zprofile -- thiet lap rieng cho login shell.
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

**Tệp `.zshrc`:**

```zsh
# ~/.zshrc -- giao dien tuong tac Zsh.
HISTSIZE=5000
SAVEHIST=5000
setopt HIST_IGNORE_DUPS

alias ll='ls -l'
PROMPT='%n:%~%# '

autoload -Uz compinit
compinit
```

**Ý nghĩa tổng thể:** `.zshenv` không phá lời gọi non-interactive; `.zprofile` đặt PATH cho phiên login; `.zshrc` chỉ chứa tùy chỉnh tương tác.

Nhưng **đây không phải cấu hình PATH cho mọi tiến trình trên máy**: một `zsh -c` từ môi trường khác có thể không đọc `.zprofile`. Nếu ứng dụng hoặc CI cần executable, hãy đặt đường dẫn ở **môi trường khởi chạy tác vụ**.

### 18.2. Bộ Fish: `conf.d` cho biến môi trường, `config.fish` cho UI

**File `~/.config/fish/conf.d/10-editor.fish`:**

```fish
set -gx EDITOR vim
```

**File `~/.config/fish/conf.d/20-path.fish`:**

```fish
if test -d "$HOME/.local/bin"
    fish_add_path "$HOME/.local/bin"
end
```

**File `~/.config/fish/config.fish`:**

```fish
if status is-interactive
    set -g fish_greeting ''
    alias ll 'ls -l'
end
```

**File hàm tùy chọn `~/.config/fish/functions/croot.fish`:**

```fish
function croot --description 'Go to workspace'
    if test -d "$HOME/workspace"
        cd "$HOME/workspace"
    else
        printf 'Workspace directory is missing\n' >&2
        return 2
    end
end
```

Đoạn Fish dùng `return 2` để báo lỗi cho caller của hàm. Đó là mã trạng thái shell, **không** phải cú pháp `return value` của PowerShell.

**Đặc điểm quan trọng:** Fish có thể tự nạp hàm từ `functions/`, vì thế không cần `source croot.fish` trong `config.fish`. Cấu hình PATH qua `fish_add_path` có thể ảnh hưởng đến biến `fish_user_paths` được lưu bền vững; kiểm tra trạng thái trước khi thêm cùng một thư mục từ plugin khác.

### 18.3. Không dùng cả hai bộ để thiết lập cùng một nơi cho mọi tác vụ

Khi Zsh khởi chạy Fish con, Fish có thể kế thừa PATH do Zsh export. Sau đó Fish startup có thể thêm hoặc sắp xếp PATH lần nữa. Điều này không nhất thiết là lỗi, nhưng nếu nhiều nơi cùng có quyền chỉnh danh sách, **thứ tự phân giải chương trình sẽ khó dự đoán**.

Cách tiếp cận tốt:

1. Xác định một **nguồn quản lý chính** cho từng thiết lập.
2. Tránh source file Bash/Zsh từ Fish hoặc ngược lại.
3. Ghi rõ thiết lập nào là **giao diện interactive**, thiết lập nào là **môi trường cho lệnh không tương tác**.
4. Chạy thử bằng `-c` và một shell mới trước khi dùng lại trong terminal hiện tại.
5. Kiểm tra `PATH` có còn các chương trình thiết yếu như `sh`, `git` hay công cụ vận hành theo hệ đích không.

## 19. Câu hỏi thực hành có đáp án

### Bài tập A — Shell Zsh non-interactive đọc file nào?

Giả sử Zsh dùng cấu hình mặc định, không bật các tùy chọn bỏ startup file. Bạn gọi `zsh -c 'print hello'`. `.zshrc` có tự được đọc không, còn `.zshenv`?

**Đáp án:** `.zshrc` thường **không** được đọc vì shell không interactive. `.zshenv` thường nằm trong đường khởi động Zsh rộng nhất, nên có thể được đọc. Do đó không nên in banner hoặc gọi UI trong `.zshenv`.

### Bài tập B — Zsh interactive login có cùng thứ tự với login non-interactive?

**Câu hỏi:** `.zprofile` và `.zshrc` được đọc theo thứ tự nào khi shell là interactive-login?

**Đáp án:** thứ tự thông thường là `.zshenv`, rồi `.zprofile`, tiếp theo `.zshrc`, sau đó `.zlogin` (xen các tệp hệ thống tương ứng). Login non-interactive không mặc nhiên đọc `.zshrc`. Vì vậy không cần cố source `.zshrc` hai lần.

### Bài tập C — Vì sao file `~/.zshrc` không được đọc?

Người dùng đã viết `~/.zshrc` nhưng Zsh vẫn nạp một `.zshrc` trong thư mục dotfiles khác.

**Đáp án:** hãy kiểm tra **`ZDOTDIR`**. Zsh có thể lấy đường dẫn startup của người dùng từ `ZDOTDIR` thay vì luôn dùng `$HOME`. Không tự di chuyển/xóa file cho tới khi xác định biến đã được đặt ở đâu.

### Bài tập D — Fish `config.fish` có thể làm hỏng kết quả của `fish -c` không?

```fish
# Vi du can tranh khi khong co guard:
echo 'Welcome'
```

**Đáp án:** có. Nếu cấu hình này chạy trong lệnh Fish non-interactive, stdout có thể xuất thêm `Welcome` trước payload do chương trình yêu cầu. Đặt code UI sau `if status is-interactive ... end` hoặc bỏ output không cần thiết.

### Bài tập E — Chuyển alias từ Zsh sang Fish

Zsh:

```zsh
alias ll='ls -l'
```

Hãy viết ý tưởng tương đương trong Fish.

**Đáp án mẫu:**

```fish
alias ll 'ls -l'
```

Không sao chép bừa `alias ll='ls -l'` theo cú pháp Zsh rồi giả định Fish xử lý mọi trường hợp như nhau. Với wrapper có tham số phức tạp, có thể cần một function Fish thay vì alias.

### Bài tập F — Chuyển biến môi trường

Một script Zsh dùng `export EDITOR=vim`. Hãy viết cách đặt biến exported trong Fish.

**Đáp án:**

```fish
set -gx EDITOR vim
```

Trong Fish, `-g` là global scope và `-x` biểu thị export. Nếu chỉ cần biến cục bộ của một hàm Fish, không nên dùng global exported theo thói quen.

### Bài tập G — Phân biệt `fish_user_paths` với PATH

Người dùng đã xóa `fish_add_path "$HOME/.local/bin"` khỏi `config.fish` nhưng khi mở Fish mới, PATH vẫn chứa thư mục đó.

**Đáp án:** kiểm tra `set -S fish_user_paths` và các file `conf.d`/plugin khác. Đường dẫn có thể từng được lưu ở biến universal hoặc được nạp từ nơi khác. Xóa một dòng startup **không tự xóa mọi giá trị bền vững** mà nó đã thiết lập trước đây.

### Bài tập H — Khi nào completion Fish được nạp?

Một file `~/.config/fish/completions/mytool.fish` chứa các lệnh `complete -c mytool ...`. Có nhất thiết phải `source` nó từ `config.fish` không?

**Đáp án:** thường không. Fish hỗ trợ **autoload completion** theo tên lệnh/đường tìm kiếm, nên có thể nạp khi cần completion cho `mytool`. Tuy nhiên phải đặt đúng tên file và trong thư mục Fish thực sự tìm kiếm.

### Bài tập I — Fish universal variable có tự mất khi đóng terminal?

Một người chạy:

```fish
set -U MY_PREF 'dark'
```

Sau đó đóng và mở lại Fish. Có thể kỳ vọng biến vẫn tồn tại không?

**Đáp án:** có. Universal variables là tính năng **lưu bền vững và dùng giữa các phiên Fish** theo cơ chế của Fish. Vì vậy không nên dùng `set -U` cho biến trạng thái chỉ cần trong một lần chạy script, và không nên thiết lập lại universal variable trong startup khi không có chủ đích.

### Bài tập J — Vì sao script trong CI không tìm thấy `mytool`?

Người dùng chạy `mytool` thành công tại prompt Zsh; CI báo `command not found`. Thư mục `mytool` nằm trong PATH nhờ `.zshrc`.

**Đáp án:** CI thường không chạy interactive Zsh hoặc không kế thừa môi trường của terminal đang mở. Cần đặt PATH đúng ở **môi trường job của CI** hoặc gọi executable qua đường dẫn đã xác minh; không nên source toàn bộ `.zshrc` (với prompt, plugin và cấu hình UI) trong script CI chỉ để nhận một đường dẫn.

### Bài tập K — Vì sao `fish -c` vẫn thấy một biến từ Zsh?

Trong Zsh:

```zsh
export DEMO_ENV='hello'
fish -c 'printf "%s\n" "$DEMO_ENV"'
```

**Đáp án:** Fish con có thể kế thừa biến đã được Zsh **export** qua môi trường tiến trình. Nó không cần có cùng một dòng thiết lập trong `config.fish`. Nếu Fish startup thay giá trị hoặc ứng dụng chặn export theo chính sách khác, kết quả có thể khác.

### Bài tập L — Thứ tự `conf.d` có giống source toàn bộ từ `config.fish`?

Một người viết sẵn snippet Fish dưới `conf.d`, rồi thêm một vòng `source` tất cả snippet vào `config.fish`.

**Đáp án:** không nên. Fish có cơ chế tự nạp snippet `conf.d`. Source lại bằng tay có thể khiến mã chạy **hai lần**, làm thêm PATH lặp, alias/handler trùng hoặc plugin tốn thời gian. Cần xác định một nơi nạp duy nhất.

### Bài tập M — Profile PowerShell có làm đổi `.zshrc` không?

Người dùng chỉnh `$PROFILE.CurrentUserCurrentHost` trong PowerShell rồi mở terminal Zsh mới, mong Zsh đọc thay đổi.

**Đáp án:** không có cơ chế mặc định như vậy. PowerShell profile thuộc cơ chế startup PowerShell, còn Zsh tìm các dotfile Zsh; chúng chỉ có thể gián tiếp chia sẻ môi trường nếu một tiến trình thực sự khởi chạy tiến trình kia và export các biến liên quan.

### Bài tập N — `.zlogout` có phải cleanup của mọi script không?

Một script Zsh non-interactive tạo tệp tạm. Người dùng đặt lệnh xóa file trong `.zlogout` để dọn khi script kết thúc.

**Đáp án:** không đáng tin. `.zlogout` liên quan vòng đời **login Zsh** theo quy tắc riêng, không được bảo đảm chạy ở mọi kết thúc script. Script sở hữu tài nguyên cần **cleanup ở chính script**, có handler và mã thoát rõ ràng.

### Bài tập O — Vì sao `fish -n` đạt nhưng shell vẫn lỗi?

Lệnh:

```sh
fish -n "$HOME/.config/fish/config.fish"
```

không báo lỗi cú pháp. Nhưng mở Fish mới vẫn gặp lỗi thiếu `mytool`.

**Đáp án:** `-n` giúp kiểm tra **cú pháp**, không bảo đảm các chương trình bên ngoài đã cài, PATH đúng hoặc quyền đọc file/plugin hợp lệ khi thực thi. Cần kiểm tra đường phân giải `type -a mytool`, các file `conf.d` và môi trường phiên hiện tại.

### Bài tập P — Có nên tắt kiểm tra quyền của Zsh completion để shell mở nhanh hơn?

Một plugin gợi ý bỏ kiểm tra các thư mục không an toàn và source một directory mọi người có thể ghi để giảm thời gian khởi động.

**Đáp án:** không nên chấp nhận giải pháp đó một cách máy móc. Completion/function files có thể **thực thi mã**; thư mục mà bên khác ghi được có nguy cơ bị thay nội dung. Trước tiên kiểm tra chủ sở hữu/quyền, sửa nguyên nhân cảnh báo và tối ưu việc nạp lặp hoặc plugin chậm. Không đánh đổi ranh giới tin cậy lấy một cải thiện thời gian nhỏ chưa được đo đúng.

### Bài tập Q — Dùng `status is-interactive` trong Fish có giải quyết mọi khác biệt login không?

Một đoạn trong `config.fish` chỉ chạy khi `status is-interactive`, nhưng người dùng muốn nó chạy trong **mọi login shell**, kể cả non-interactive.

**Đáp án:** không. Interactive và login là hai khái niệm khác nhau. Với Fish có thể dùng `status is-login` để chọn logic dành cho login; cần hiểu có trường hợp login nhưng không interactive. Chỉ đặt code UI trong nhánh interactive, còn môi trường login phải tránh phụ thuộc prompt hay stdin.

### Bài tập R — Làm sao kiểm tra đúng tệp mà không sửa file thật?

Bạn muốn chứng minh một `.zshrc` có được đọc bởi interactive Zsh nhưng không muốn thêm `echo` vào file đang dùng hằng ngày.

**Đáp án:** tạo một **thư mục ZDOTDIR thử nghiệm**, đặt `.zshrc` nhỏ có output nhận diện rồi khởi chạy Zsh con với `ZDOTDIR` trỏ tới đó, như mẫu ở phần 17.1. Bảo đảm file tạm do chính bài tập tạo được dọn đúng phạm vi. Đây là thử nghiệm **không chỉnh dotfiles người dùng**, dù cấu hình toàn hệ thống vẫn có thể ảnh hưởng shell con.

## 20. Checklist cấu hình khởi động Zsh/Fish an toàn

- **Shell thật:** đã xác nhận chương trình hiện tại là Zsh/Fish/Bash/PowerShell, không chỉ dựa vào `$SHELL`?
- **Chế độ:** đã phân biệt interactive với login và thử cả `-c` khi cần tự động hóa?
- **Tệp Zsh:** `.zshenv` có tối giản, `.zprofile` dành cho login, `.zshrc` dành cho UI và `.zlogin`/`.zlogout` chỉ dùng khi thật sự cần?
- **Vị trí Zsh:** đã kiểm tra `ZDOTDIR` trước khi chỉnh `~/.zshrc`?
- **Tệp Fish:** đã kiểm tra `XDG_CONFIG_HOME`, `config.fish`, `conf.d`, `functions` và `completions`?
- **Guard Fish:** code in prompt, alias, greeting, nhập phím hoặc gọi chương trình cần TTY có nằm sau `status is-interactive`?
- **Biến:** đã phân biệt biến local/global/universal/exported trong Fish và quy tắc export ở Zsh?
- **PATH:** đã tránh thêm thư mục không đáng tin, phần tử trùng và thiết lập PATH ở quá nhiều nơi?
- **Lệnh tự động:** đã đặt môi trường cần thiết ở đúng điểm khởi chạy CI/SSH/service, thay vì phụ thuộc interactive dotfile?
- **Hàm/completion:** không tự source lại file Fish đã được autoload, không che hàm quan trọng bằng tên trùng?
- **Cú pháp:** đã kiểm tra bằng `zsh -n`/`fish -n` trên đúng file và hiểu rằng parse PASS không đồng nghĩa runtime PASS?
- **Tài nguyên:** startup không tự xóa file, khởi chạy daemon trùng, tự động cài phần mềm hoặc hỏi mật khẩu khi non-interactive?
- **Bảo mật:** đã xác minh plugin/function paths, quyền ghi thư mục và tránh `eval`/source với mã chưa tin cậy?
- **Secrets:** không hard-code/token export không cần thiết vào dotfiles có thể đồng bộ hoặc chia sẻ?
- **Thử nghiệm:** có bản sao lưu và thử trong shell/thư mục cấu hình riêng trước khi thay login shell mặc định?
- **Quan sát:** output, stderr, PATH, lệnh thực được phân giải và exit status đã được kiểm tra trên **môi trường triển khai đích**?

**Kết luận:** Zsh tổ chức startup theo nhiều tệp có vai trò và thứ tự tương đối khác nhau — đặc biệt **`.zshenv` rộng**, **`.zprofile`/`.zlogin` cho login** và **`.zshrc` cho interactive**. Fish lại tập trung vào **`config.fish` và các snippet `conf.d`**, dùng `status is-interactive`/`status is-login` để tách hành vi, đồng thời hỗ trợ **autoload functions/completions** và **universal variables**. Cấu hình đúng không chỉ là chọn đúng tên file: còn phải tránh tác dụng phụ startup, quản lý PATH đáng tin, giữ stdout sạch cho lệnh không tương tác và truyền môi trường đúng nơi phát sinh tiến trình. Khi xác minh shell, loại phiên, file được nạp và vòng đời biến trước khi thay đổi, môi trường dòng lệnh sẽ nhất quán và tự động hóa dễ kiểm tra hơn.
