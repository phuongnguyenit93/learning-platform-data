# Khác biệt giữa Bash, Zsh và Fish

Bạn sao chép một dòng Bash vào terminal Fish và thấy lỗi cú pháp; một script hoạt động trong Bash nhưng sang Zsh lại chọn phần tử mảng khác; hoặc terminal trên máy cá nhân dùng Zsh nên bạn tưởng rằng script có `#!/bin/sh` cũng đang chạy bằng Zsh. Các vấn đề này không đơn thuần là “thiếu lệnh”: **Bash, Zsh và Fish là ba ngôn ngữ shell có đặc điểm khác nhau**, dù cùng có thể mở chương trình, điều hướng đường dẫn và làm việc với biến môi trường.

Trong chương **Tính di động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giúp bạn chọn đúng shell, hiểu quy tắc quoting/expansion, `PATH`, luồng vào ra, pipeline và mã thoát, rồi viết script có thể kiểm chứng ở nhiều môi trường. Ví dụ được phân tách theo interpreter để bạn không phải đoán một cú pháp có thể chạy ở đâu.

**Quy tắc an toàn:** những đoạn lệnh tạo/chỉnh file, sửa `PATH`, đặt biến bền vững hay xóa dữ liệu chỉ là ví dụ có chú thích. Hãy thử trong một phiên hoặc thư mục riêng được phép, không thay shell đăng nhập của máy đang sử dụng và không source/eval script không tin cậy. Không dùng các lệnh sau để sửa profile hoặc cấu hình production khi chưa có quyền và kế hoạch hoàn nguyên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **Bash**, **Zsh**, **Fish** và **POSIX `sh`**, không nhầm giao diện terminal với ngôn ngữ chạy script.
- Đọc đúng shebang, cách gọi interpreter và shell startup; nhận ra `#!/bin/sh` **không đồng nghĩa Bash**.
- So sánh cú pháp khai báo/export biến, `PATH`, command substitution, quoting, splitting, globbing và expansion.
- Hiểu điểm khác nhau quan trọng của **mảng**: Bash thường đánh chỉ số từ `0`, Zsh mặc định từ `1`, Fish từ `1`.
- Viết điều kiện, vòng lặp, `switch`/`case`, hàm và truyền tham số theo cú pháp của từng shell.
- Đọc đúng mã thoát `$?`/`$status`, trạng thái pipeline, `&&`/`||`, `and`/`or`, redirection và việc chạy chương trình con.
- Biết chỗ nào Fish hỗ trợ lệnh quen thuộc nhưng **không hiểu cú pháp POSIX** như `VAR=value command`, `${VAR:-default}`, `$(...)` trong các phiên bản Fish thông dụng.
- Lựa chọn script **POSIX `sh`**, Bash chuyên dụng, Zsh chuyên dụng hoặc Fish chuyên dụng tùy yêu cầu và runtime có sẵn.
- Hiểu ranh giới cấu hình tương tác: `.bashrc`, `.zshrc`, `config.fish`, shell functions, completions và `PATH`.
- Xây bộ kiểm thử portability nhỏ, tránh suy tính di động chỉ từ việc “chạy được trên máy mình”.

## 2. Bốn khái niệm cần tách ra

Để hiểu các lỗi portability, hãy phân biệt:

| Khái niệm | Định nghĩa ngắn | Ví dụ |
| --- | --- | --- |
| **Terminal emulator** | Chương trình hiển thị chữ/nhận input | GNOME Terminal, iTerm2, Windows Terminal |
| **Interactive shell** | Interpreter đang chờ lệnh ở prompt | Bash, Zsh, Fish, PowerShell |
| **Script interpreter** | Chương trình thực sự phân tích nội dung file script | `/bin/sh`, `/usr/bin/env bash`, `zsh`, `fish` |
| **Chương trình ngoài** | Executable được shell khởi chạy | `git`, `ssh`, `python`, `find` |

Một terminal có thể chạy Fish, rồi từ Fish gọi `bash ./build.sh`; dòng trong `build.sh` được **Bash** phân tích, không phải Fish. Tương tự, một terminal Bash gọi `fish -c '...'` sẽ khởi chạy Fish mới. **Shell hiện tại quyết định cú pháp dòng gọi; shell đích quyết định cú pháp script/lệnh con**.

### 2.1. Sơ đồ ba shell

```text
Terminal emulator
        |
        +--> Fish interactive shell
                |
                +--> bash ./deploy.sh   ---> Bash process phân tích deploy.sh
                |
                +--> zsh -c '...'      ---> Zsh process phân tích command string
                |
                +--> git --version      ---> Native program, không cần ngữ pháp Bash
```

Một file script có thể gọi tool hệ thống trùng tên trên nhiều OS, nhưng `PATH`, version, các tùy chọn lệnh và locale vẫn có thể khác. Tính di động gồm **ngữ pháp shell**, **công cụ được gọi**, **môi trường** và **filesystem**.

### 2.2. Shell cài trên hệ thống không phải shell đang chạy

Máy có thể cài cả Bash, Zsh và Fish. Lệnh `command -v zsh` cho biết có chương trình `zsh` được tìm thấy theo cơ chế lookup; **không chứng minh shell hiện tại là Zsh**. Ngược lại, `$SHELL` trên Unix thường là thông tin **login shell được cấu hình**, không chắc là interpreter của phiên hiện tại.

### 2.3. Cấu trúc lệnh từ shell đến chương trình ngoài

```text
Văn bản lệnh
   |
   +--> parser của shell đang chạy
   |      quoting / biến / glob / pipeline / redirect
   |
   +--> executable + argv + environment + stdin/stdout/stderr
          |
          +--> chương trình ngoài, không nhìn thấy quote syntax ban đầu
```

Chương trình ngoài nhận các đối số đã được phân tách và môi trường được cấp. Ví dụ `python` không biết người dùng đã dùng dấu nháy đơn Bash hay dấu nháy kép Fish, trừ khi ký tự quote thực sự được truyền như một phần của giá trị.

## 3. Bash, Zsh, Fish: mục tiêu thiết kế và mức độ tương thích

| Đặc điểm | Bash | Zsh | Fish |
| --- | --- | --- | --- |
| Tên | Bourne Again SHell | Z Shell | Friendly Interactive SHell |
| Mục tiêu nổi bật | Shell tương tác và scripting, phổ biến trên Linux | Tương tác linh hoạt, glob/completion mạnh | Trải nghiệm tương tác thân thiện, syntax thiết kế riêng |
| Cú pháp kiểu Bourne/POSIX | Rất nhiều; có các extension riêng | Nhiều tương đồng nhưng hành vi mặc định khác | **Không tương thích cú pháp POSIX shell** |
| Khả năng chạy script `sh` | Bash có chế độ tương thích POSIX trong ngữ cảnh thích hợp | Zsh có các chế độ emulation, không nên coi mặc định là `sh` | Không thể coi Fish là interpreter của script `sh` |
| Arrays | Có, chỉ số thường `0` | Có, chỉ số mặc định `1` | List/array dùng `set`, chỉ số `1` |
| `$var` khi không quote | Có thể tách từ và glob, tùy ngữ cảnh | Mặc định không tách theo `SH_WORD_SPLIT` như Bash | Không tách từ theo khoảng trắng như Bash; list có semantics riêng |
| Command substitution | `$(command)` | `$(command)` | `(command)` |
| Gán env đi kèm command | `NAME=value command` | `NAME=value command` | `env NAME=value command` hoặc `set -lx` trong block |
| Startup file tương tác thường gặp | `~/.bashrc` | `~/.zshrc` | `~/.config/fish/config.fish` |
| Kiểm tra exit status | `$?` | `$?` | `$status` |

Đây là so sánh **hành vi mặc định thường gặp**, không thay thế việc kiểm tra phiên bản, options và mode shell. Zsh có nhiều options làm thay đổi ngữ nghĩa (`SH_WORD_SPLIT`, `KSH_ARRAYS`, `NOMATCH`...), Fish cũng phát triển qua từng phiên bản; **không viết tài liệu khẳng định các tính năng mới luôn có ở mọi bản cũ**.

### 3.1. Bash không đồng nghĩa POSIX `sh`

Bash có nhiều tính năng **ngoài POSIX `sh`** như arrays kiểu Bash, `[[ ... ]]`, arithmetic extensions, process substitution, `local`, `source`, `shopt` và `pipefail`. Một script chạy bằng Bash chưa chắc chạy trên `/bin/sh` của Ubuntu (thường liên kết tới dash) hoặc một POSIX shell khác.

### 3.2. Zsh không phải Bash đổi prompt

Zsh hỗ trợ nhiều cú pháp quen thuộc như `if ...; then ...; fi` và `$(...)`, nhưng sự khác nhau về **array indexing, word splitting, glob unmatched, expansion flags** có thể làm script Bash chạy sai **mà không có syntax error**. Đừng đổi shebang `#!/usr/bin/env bash` thành `#!/usr/bin/env zsh` và cho rằng mọi hành vi giữ nguyên.

### 3.3. Fish không phải `sh` có giao diện đẹp

Fish dùng câu lệnh `set`, kết thúc block bằng `end`, hỗ trợ `begin`, `function`, `switch`, và cú pháp command substitution bằng ngoặc tròn. Đưa script Bash có `${VAR:-x}` hay `if ...; then ...; fi` trực tiếp cho `fish` thường gây lỗi cú pháp. Fish phù hợp interactive workflows và scripts **được viết riêng cho Fish**, không phải target chung cho shell scripts POSIX.

## 4. Xác định đúng interpreter và phiên bản

Để không nhầm shell, **chọn câu lệnh đúng shell đang chạy**:

```bash
# Bash: đây là biến riêng của Bash.
printf 'Bash version: %s\n' "$BASH_VERSION"

# Chỉ đọc executable nếu có trong PATH:
command -v bash
bash --version
```

```zsh
# Zsh: biến đặc trưng của Zsh.
print -r -- "Zsh version: $ZSH_VERSION"
whence -p zsh
zsh --version
```

```fish
# Fish: cú pháp của Fish.
echo "Fish version: $FISH_VERSION"
type -q fish; and fish --version
```

Có thể kiểm tra **một chương trình được cài** từ một shell khác bằng cách gọi `bash --version` hoặc `fish --version`, nhưng điều đó chỉ cho biết phiên bản executable được chạy, **không khẳng định shell hiện tại chính là executable đó**.

### 4.1. PID và process không nói hết mode

Trong Bash/Zsh, `$$` thường cung cấp PID shell theo quy tắc riêng; Fish có biến `$fish_pid` cho process Fish. Tuy nhiên script, subshell, pipeline, terminal multiplexer hoặc remote session có thể làm process tree phức tạp hơn. Nếu cần xác minh, kết hợp version/shell flags, process info và **cách launcher gọi script**.

### 4.2. Đừng suy từ `$SHELL`

```bash
# Trong Bash, thường chỉ đọc login shell được cấu hình.
printf 'Configured login shell: %s\n' "${SHELL-UNSET}"
```

Ví dụ: `SHELL=/usr/bin/fish` vẫn có thể xuất hiện **trong một Bash process** nếu được kế thừa từ phiên đăng nhập. Chính **interpreter thực thi** và options của nó mới quyết định parsing.

### 4.3. `--version` chỉ là bước đầu

Một version output không trả lời hết:

- Shell được gọi dưới tên `sh` hoặc dùng POSIX/emulation mode?
- Có tùy chọn Zsh làm thay đổi splitting/globbing?
- Script chạy interactive hay non-interactive?
- External commands là bản GNU/BSD/BusyBox nào?
- Startup files có sửa `PATH`, aliases, functions hoặc environment không?

Tài liệu vận hành tốt cần ghi **interpreter, version range, mode/flags và external tools**.

## 5. Shebang và cách gọi script quyết định ngôn ngữ

Shebang ở đầu file là cơ chế thông dụng trên Unix-like OS để kernel/launcher chọn interpreter khi file được chạy trực tiếp:

```bash
#!/usr/bin/env bash
printf 'Bash selected\n'
```

```zsh
#!/usr/bin/env zsh
print -r -- 'Zsh selected'
```

```fish
#!/usr/bin/env fish
echo 'Fish selected'
```

Đây là **ba tệp độc lập được minh họa**, không đặt cả ba shebang vào cùng một script thực. `/usr/bin/env` dựa vào `PATH` của process để tìm interpreter; nếu máy không có `zsh`/`fish`, hoặc `PATH` bị cấu hình sai, lời gọi sẽ thất bại.

### 5.1. `./script` khác `bash script`

| Cách gọi | Interpreter thực tế |
| --- | --- |
| `./script.sh` trên Unix | Thường theo shebang, nếu có quyền execute và OS hỗ trợ |
| `bash ./script.sh` | **Bash**, bất kể shebang trong file |
| `zsh ./script.sh` | **Zsh**, bất kể shebang |
| `fish ./script.sh` | **Fish**, bất kể shebang |
| `sh ./script.sh` | Interpreter được gọi là `sh`; không tự là Bash |
| `. ./script.sh` trong Bash/Zsh | Đọc script vào **shell hiện tại**, cú pháp theo shell caller |
| `source ./script.fish` trong Fish | Chạy nội dung theo **Fish**, trong Fish environment |

Lưu ý: `./script` không có shebang có thể được **một số shell gọi lại để xử lý** khi OS trả về lỗi `ENOEXEC`; không dùng fallback này làm hợp đồng portable. Trên Windows `.sh` không được kernel xử lý shebang giống Unix trong mọi môi trường; cần Git Bash, WSL hoặc runtime phù hợp.

### 5.2. `#!/bin/sh` không đảm bảo `/bin/sh` là Bash

```sh
#!/bin/sh
printf '%s\n' 'Hello from a POSIX-style shell'
```

Nếu cần tính di động POSIX, chỉ dùng **cú pháp POSIX sh và tiện ích được yêu cầu**, sau đó kiểm thử trên nhiều implementations. Trên một hệ, `/bin/sh` có thể trỏ tới dash; trên hệ khác có thể là Bash ở chế độ tương thích, BusyBox ash hoặc implementation khác.

### 5.3. Chọn Bash khi cần extension Bash

```bash
#!/usr/bin/env bash
set -eu

items=(alpha beta)
printf '%s\n' "${items[@]}"
```

Đây là Bash script, **không phải POSIX sh** do có Bash array syntax. Nếu cần arrays và `[[ ]]` theo Bash, ghi rõ dependency Bash thay vì giữ `#!/bin/sh` rồi chỉ test trên máy đang map `sh` tới Bash.

### 5.4. Chọn Fish khi script thực sự dùng Fish

```fish
#!/usr/bin/env fish
set -l items alpha beta
for item in $items
    echo $item
end
```

Fish script phải được gọi bằng `fish` hoặc qua shebang có Fish, không dùng `sh`/`bash` để parse. Ngược lại, `fish` có thể gọi **một Bash script như executable riêng**; không nhất thiết phải chuyển toàn bộ workflow thành Fish syntax.

## 6. Biến shell: cú pháp gán và `export`

Một mục đích đơn giản—lưu chuỗi `development` vào tên biến `APP_MODE`—đã có cách viết khác nhau:

```bash
# Bash
APP_MODE='development'
export APP_MODE
printf '%s\n' "$APP_MODE"
```

```zsh
# Zsh
APP_MODE='development'
export APP_MODE
print -r -- "$APP_MODE"
```

```fish
# Fish: set -g = global scope trong Fish, -x = exported.
set -gx APP_MODE development
echo $APP_MODE
```

Trong Bash/Zsh, `NAME=value` là một phép gán biến shell; `export` đánh dấu biến để chương trình con nhận qua process environment. Fish dùng `set` với flags về **scope** và **export**, và quản lý biến dạng list một cách tự nhiên.

### 6.1. Biến local theo shell

```bash
# Bash: local chỉ hợp lệ trong một hàm (và các phạm vi được hỗ trợ).
demo() {
    local name='alpha'
    printf '%s\n' "$name"
}
demo
```

```zsh
# Zsh: local trong hàm theo mô hình scope Zsh.
demo() {
    local name='alpha'
    print -r -- "$name"
}
demo
```

```fish
# Fish: -l đặt biến local trong block.
function demo
    set -l name alpha
    echo $name
end
demo
```

Fish còn có scope **global** (`-g`) và **universal** (`-U`) ngoài local (`-l`) và function scope theo các lựa chọn của `set`. *Universal variables* có cơ chế lưu/chia sẻ qua nhiều phiên Fish theo quy tắc Fish, không phải process environment truyền ngược qua OS. Đừng dùng `set -U` để lưu token hoặc “sửa” biến cho một script CI.

### 6.2. Chỉ cấp biến cho một lệnh

Bash và Zsh thường hỗ trợ cú pháp Bourne:

```bash
# Bash/Zsh: biến chỉ được đưa tới môi trường command tương ứng.
APP_MODE=development command env
```

Trong Fish, sử dụng cách rõ ràng và phổ biến:

```fish
# Fish: env là chương trình ngoài hỗ trợ NAME=value.
env APP_MODE=development printenv APP_MODE
```

Hoặc cô lập trong block với exported local variable:

```fish
begin
    set -lx APP_MODE development
    printenv APP_MODE
end
```

Không chuyển nguyên `APP_MODE=value command` từ một shell POSIX sang Fish **mà chưa kiểm tra phiên bản/tính năng**: cách được khuyến nghị nhất quán cho Fish truyền thống là `env` hoặc `set -lx`.

### 6.3. Xóa biến: dấu `-e` gây hiểu lầm đặc biệt nguy hiểm

```bash
# Bash/Zsh: unset biến.
unset APP_MODE
```

```fish
# Fish: set -e ERASE biến APP_MODE.
set -e APP_MODE
```

**Đừng nhầm:** Trong Bash, `set -e` nghĩa là bật **errexit** theo các quy tắc phức tạp; trong Fish, `set -e VARIABLE` là tùy chọn **erase** của lệnh `set`. Một cùng cụm ký tự có thể làm những việc hoàn toàn khác.

### 6.4. Quoting khi gán chuỗi có khoảng trắng

```bash
# Bash/Zsh
APP_LABEL='development build'
printf '<%s>\n' "$APP_LABEL"
```

```fish
# Fish
set -l APP_LABEL 'development build'
printf '<%s>\n' $APP_LABEL
```

Fish không tách một giá trị list item theo khoảng trắng giống expansion `$var` không quote trong Bash, nhưng **quy tắc list expansion** của Fish vẫn cần được hiểu khi biến chứa nhiều phần tử. Khi muốn **một chuỗi duy nhất**, chọn quoting và cấu trúc dữ liệu rõ ràng.

## 7. `PATH` và tìm chương trình: chức năng giống, trạng thái khác

`PATH` ảnh hưởng cách shell tìm executable theo thứ tự directories. Nhưng mỗi shell có startup config và cách quản lý list khác nhau.

### 7.1. Thêm PATH tạm trong Bash/Zsh

```bash
# Bash hoặc Zsh; chỉ áp dụng trong shell hiện tại và child về sau.
export PATH="/opt/demo-tool/bin:$PATH"
```

Đây là một **chuỗi ngăn cách bằng `:`** trên môi trường Unix-like. Đường dẫn ở ví dụ là placeholder; không thêm đường dẫn chưa xác minh vào PATH trên máy production hoặc phiên chạy lệnh quyền cao.

### 7.2. Fish có biến `PATH` dạng danh sách path

```fish
# Fish: mỗi phần tử PATH là một directory.
set -gx PATH /opt/demo-tool/bin $PATH
```

Fish nhận diện các biến **path variables** như `PATH` và xử lý dạng list khi mở rộng. Khi truyền xuống external program, Fish có thể join thành chuỗi phù hợp hệ điều hành. Nhìn `$PATH` trong Fish có thể thấy **nhiều list items** thay vì một chuỗi colon cần tự split.

Nhiều phiên bản Fish có command hỗ trợ:

```fish
# Nếu phiên bản Fish có fish_add_path:
fish_add_path /opt/demo-tool/bin
```

`fish_add_path` được thiết kế để chỉnh PATH theo quy tắc của Fish, nhưng **scope và khả năng persistence** phụ thuộc options/current state; đọc help và chỉ sử dụng khi bạn muốn thay PATH ở phạm vi tương ứng. Đừng dùng nó như lệnh portable cho Bash/Zsh.

### 7.3. Fish `fish_user_paths` không phải Bash PATH

Trong Fish, `fish_user_paths` có thể là nguồn cấu hình các entries được chèn vào PATH theo cơ chế Fish. Một thiết lập universal có thể ảnh hưởng những Fish sessions về sau nhưng **không tự đổi PATH của một Bash/Zsh process đang chạy**, và không tự áp dụng vào service/cron.

Không copy các dòng `set -U fish_user_paths ...` vào `.bashrc`; cũng không lấy `export PATH=...` của Bash rồi dán vào `config.fish` như thể `export` là cú pháp Fish chuẩn.

### 7.4. Kiểm tra executable và phân biệt alias/function

```bash
# Bash
type -a git
command -v git
```

```zsh
# Zsh
whence -a git
command -v git
```

```fish
# Fish
type -a git
type -q git; and echo 'git is available'
```

`command -v` và `type`/`whence` có thể cho biết command là builtin, function, alias hoặc path thực tùy shell. Không đồng nhất “cùng tên `git`” với “cùng binary/version” trên các shell/OS.

### 7.5. Cache command lookup và thay PATH

Shell có thể giữ cache/hash table về executable hoặc có logic rehash khác nhau. Nếu bạn thay PATH nhưng lệnh vẫn trỏ tới nơi cũ, kiểm tra `type`/`whence`, aliases/functions và khả năng cache theo **shell đang dùng**. Không chạy lệnh xóa cache hoặc sửa PATH system-wide dựa trên một giả định của Bash.

## 8. Dấu nháy và word splitting khác nhau rất mạnh

Trong Bash, một **unquoted scalar parameter expansion** thường chịu *word splitting* theo `IFS`, rồi pathname expansion. Trong Zsh mặc định, parameter expansion **không tự tách từ theo khoảng trắng** như Bash khi `SH_WORD_SPLIT` không bật. Fish cũng không dùng kiểu shell word splitting truyền thống cho `$var`, nhưng **list values** khi mở rộng có thể trở thành nhiều arguments.

### 8.1. Ví dụ với chuỗi chứa khoảng trắng

```bash
# Bash: cùng một biến có thể thành HAI đối số nếu unquoted.
value='alpha beta'
printf '<%s>\n' $value
printf '<%s>\n' "$value"
```

Kết quả Bash trong tình huống mặc định:

```text
<alpha>
<beta>
<alpha beta>
```

```zsh
# Zsh mặc định: $value thường vẫn là MỘT argument.
value='alpha beta'
printf '<%s>\n' $value
```

Zsh thường in:

```text
<alpha beta>
```

```fish
# Fish: một biến chứa một list item có khoảng trắng vẫn là một argument.
set -l value 'alpha beta'
printf '<%s>\n' $value
```

Fish thường in:

```text
<alpha beta>
```

**Kết luận quan trọng:** cùng dòng `printf '<%s>\n' $value` có thể cho ra **số lượng arguments khác nhau**. Vì vậy, dù Zsh/Fish ít lỗi tách khoảng trắng trong trường hợp này, vẫn phải hiểu quoting/list expansion và **đừng sao chép nguyên logic Bash dựa trên unquoted splitting**.

### 8.2. Quoting là hợp đồng arguments, không chỉ để tránh lỗi

Với Bash và Zsh, khi ý định là **một path/chuỗi duy nhất**, nên quote:

```bash
file='report final.txt'
printf 'File: %s\n' "$file"
```

Trong Fish:

```fish
set -l file 'report final.txt'
printf 'File: %s\n' "$file"
```

Với Fish một scalar, `$file` cũng thường tạo đúng một argument, nhưng việc quote vẫn hữu ích để biểu diễn ý định và cần xét kỹ trường hợp list rỗng/nhiều phần tử, command substitution và concatenation.

### 8.3. Chuỗi rỗng, biến không tồn tại và nhiều phần tử

Bash có cú pháp rõ ràng:

```bash
unset value
printf 'Literal empty argument: <%s>\n' ""
printf 'Default for unset: <%s>\n' "${value-DEFAULT}"
```

Zsh hỗ trợ nhiều phép expansion gần giống nhưng có thể có khác biệt flags/options; Fish **không có cùng grammar `${value-DEFAULT}`**. Trong Fish:

```fish
set -e value
if not set -q value
    set value DEFAULT
end
printf 'Value: <%s>\n' $value
```

`set -q` kiểm tra sự tồn tại của biến theo Fish; `set -e` xóa biến trong scope được chọn theo quy tắc Fish. **Không tự suy một biến chưa có, biến có list rỗng và biến có một chuỗi rỗng có cùng số arguments** trên mọi shell.

### 8.4. Rủi ro unquoted expansion trong Bash

```bash
# PHẢN DIỆN: file_path có spaces hoặc wildcard.
file_path='report final.txt'
# cat $file_path
```

Nếu bỏ quote, Bash có thể chia thành hai arguments, hoặc glob `*` nếu giá trị chứa ký tự wildcard. Điều này dễ dẫn tới đọc nhầm file, ghi nhầm path hay rủi ro command arguments. Đừng nghĩ “Zsh không tự split” sẽ sửa được **mọi vấn đề injection**: remote shell, `eval`, command string hoặc external utility vẫn có thể xử lý dữ liệu không tin cậy.

## 9. Command substitution, process substitution và giá trị trả về

### 9.1. Bash/Zsh dùng `$(...)`

```bash
# Bash, Zsh: bắt stdout của command thành giá trị.
result=$(printf 'hello')
printf '%s\n' "$result"
```

Thông thường, command substitution loại các newline kết thúc trong output theo quy tắc từng shell. Trong Bash/Zsh, `${...}` là parameter expansion theo grammar riêng, **khác** command substitution `$(...)`.

### 9.2. Fish dùng `(command)`

```fish
# Fish: ngoặc tròn thay thế command substitution.
set -l result (printf 'hello')
printf '%s\n' $result
```

Không chuyển nguyên `result=$(printf hello)` vào Fish. Trong Fish, command substitution thường chia output theo **newline** thành các phần tử list theo ngữ nghĩa Fish; nếu output có nhiều dòng, một biến Fish có thể chứa nhiều items.

### 9.3. Chuỗi nhiều dòng có thể tạo nhiều arguments

```fish
# Fish: đầu ra gồm hai dòng có thể thành hai list items.
set -l values (printf 'alpha\nbeta\n')
printf '<%s>\n' $values
```

Fish có thể in:

```text
<alpha>
<beta>
```

Trong Bash:

```bash
# Bash: quote lại command substitution để giữ một argument.
value=$(printf 'alpha\nbeta\n')
printf '<%s>\n' "$value"
```

Output thường là **một argument chứa newline bên trong** sau khi loại newline cuối. Đây là khác biệt dữ liệu, không chỉ khác cách đặt dấu ngoặc.

### 9.4. Đường dẫn chứa newline và NUL separator

Nếu cần liệt kê file với tên có spaces/newlines, không parse `find` theo dòng trong Bash/Zsh/Fish một cách tùy tiện. Ví dụ lệnh:

```text
find . -type f -print0
```

có thể phát tên file phân tách bởi **NUL byte**, nhưng cách consumer đọc NUL khác theo shell và công cụ. Trên Fish có `string split0` ở các phiên bản hỗ trợ; Bash có `read -r -d ''` theo Bash-specific semantics. Với dữ liệu nghiêm ngặt, ưu tiên API filesystem của ngôn ngữ lập trình thay vì dựa vào newline-delimited shell output.

### 9.5. Process substitution không phải POSIX sh

Bash/Zsh hỗ trợ các cấu trúc như:

```bash
# Bash/Zsh: process substitution (ngoài POSIX sh).
diff <(printf 'a\n') <(printf 'b\n')
```

Nhưng Fish có syntax/khả năng xử lý tương ứng khác và không thể **được kỳ vọng** parse nguyên cú pháp `<(...)` như Bash. Trên hệ không có `/dev/fd` hoặc yêu cầu đặc thù, process substitution Bash/Zsh cũng có điều kiện triển khai. Đừng chọn nó cho script `#!/bin/sh` yêu cầu tính di động tối đa.



## 10. Globbing: wildcard không khớp file có thể cho ba kết quả

Các shell hỗ trợ wildcard như `*`, `?`, `[...]` để **mở rộng đường dẫn** trước khi gọi chương trình. Điểm khác không chỉ là loại pattern mà còn là **khi không tìm thấy mục nào**.

### 10.1. Pattern `*.log` khi không có file phù hợp

Giả sử current directory **không có** file kết thúc `.log`:

```bash
# Bash mặc định (không bật failglob/nullglob):
printf '<%s>\n' *.log
```

Bash thường giữ literal pattern:

```text
<*.log>
```

Zsh mặc định thường báo:

```text
zsh: no matches found: *.log
```

Fish cũng thường báo **wildcard không match** và không thực hiện command theo cách có thể giống các shell khác; có những ngoại lệ với builtins/contexts như `set`, `count`, `for` tùy phiên bản. Vì thế không dùng `echo *.log` làm một giao thức “danh sách file hoặc rỗng” portable.

### 10.2. Zsh `NOMATCH`, Bash `nullglob`/`failglob`

Bash có các options:

```bash
# Chỉ thay option trong Bash thử; ảnh hưởng expansion ở shell đó.
shopt -s nullglob
```

`nullglob` cho unmatched pattern **biến mất khỏi arguments**. `failglob` làm unmatched pattern thành lỗi. Zsh có option `NOMATCH` và các lựa chọn glob behavior khác. **Không bật các options này trong profile toàn máy chỉ để sửa một lệnh**; nếu script phụ thuộc, bật có chủ đích trong chính interpreter và test edge cases.

### 10.3. File ẩn và recursive `**`

Các pattern thông thường có quy tắc riêng với hidden files bắt đầu bằng `.`, và recursive glob không đồng nhất:

- **Bash:** recursive glob `**` thường cần option `globstar`; `dotglob` ảnh hưởng tên ẩn.
- **Zsh:** có glob qualifiers/patterns và recursive expansion phong phú, với semantics riêng.
- **Fish:** có wildcard grammar Fish; không suy glob qualifiers Zsh hay `shopt` Bash hoạt động.

Đừng viết script `#!/bin/sh` rồi trông chờ `**/*.log` duyệt toàn cây ở mọi shell.

### 10.4. Nếu muốn literal `*`, hãy quote

```bash
# Bash hoặc Zsh: truyền dấu sao literal.
printf '%s\n' '*.log'
```

```fish
# Fish: quote để truyền chuỗi literal.
printf '%s\n' '*.log'
```

Nguyên tắc quote dữ liệu là chung, nhưng cách expansion khác nhau. Tránh đưa file path không tin cậy qua `eval` hoặc ghép thành wildcard pattern mà không kiểm tra.

### 10.5. Không parse danh sách file qua `ls`

Một pattern có thể match tên chứa space, tab, newline. Output `ls` dành cho hiển thị, không phải serialization format an toàn cho script. Khi xử lý tên file thực, dùng **array/list của shell**, công cụ hỗ trợ NUL separators hoặc API filesystem.
## 11. Arrays và chỉ số: lỗi âm thầm rất dễ gặp

Một khác biệt quan trọng nhất là **chỉ số phần tử đầu tiên**:

| Shell | Kiểu thường dùng | Chỉ số đầu mặc định |
| --- | --- | --- |
| Bash | Indexed array `items=(...)` | `0` |
| Zsh | Array `items=(...)` | `1` |
| Fish | List variables `set items ...` | `1` |

Zsh có option như `KSH_ARRAYS` thay cách index/expansion; bài này nói về **mặc định của Zsh**, không áp cho mọi emulation mode.

### 11.1. Bash array

```bash
items=('alpha' 'beta' 'gamma')
printf 'First: %s\n' "${items[0]}"
printf 'Second: %s\n' "${items[1]}"
printf 'All items:\n'
printf '<%s>\n' "${items[@]}"
```

`"${items[@]}"` trong Bash thường giữ **mỗi phần tử thành một argument riêng**, kể cả phần tử chứa space. `"${items[*]}"` có quy tắc nối các phần tử khác; không thay `@` bằng `*` tùy tiện khi cần bảo toàn ranh giới arguments.

### 11.2. Zsh array

```zsh
items=(alpha beta gamma)
print -r -- "First: $items[1]"
print -r -- "Second: $items[2]"
print -l -- $items
```

Zsh mặc định `items[1]` là **`alpha`**, trong khi Bash `items[1]` là **`beta`**. Nếu copy script có `${items[1]}` từ Bash sang Zsh, code có thể vẫn parse nhưng chọn **phần tử sai**—một lỗi logic nguy hiểm hơn syntax error.

### 11.3. Fish list

```fish
set -l items alpha beta gamma
echo "First: $items[1]"
echo "Second: $items[2]"
printf '<%s>\n' $items
```

Fish dùng list và indexing/slicing theo grammar của nó, không dùng Bash array declaration. Fish không có **associative array native** cùng cú pháp `declare -A` Bash hoặc `typeset -A` Zsh; nếu cần key/value lớn, cân nhắc JSON và ngôn ngữ lập trình chuyên dụng.

### 11.4. Mảng có phần tử chứa khoảng trắng

```bash
# Bash
items=('alpha beta' 'gamma')
printf '<%s>\n' "${items[@]}"
```

```zsh
# Zsh
items=('alpha beta' 'gamma')
print -l -- $items
```

```fish
# Fish
set -l items 'alpha beta' gamma
printf '<%s>\n' $items
```

Trong cả ba ví dụ, ý định là **hai phần tử**, không phải ba words `alpha`, `beta`, `gamma`. Tuy output giống nhau, cách expansion vẫn khác. Đừng thay list bằng chuỗi phân tách bởi space nếu tên file/path có thể chứa spaces.

### 11.5. Đối số script: `"$@"` và `$argv`

Bash:

```bash
#!/usr/bin/env bash
for argument in "$@"; do
    printf 'Arg: <%s>\n' "$argument"
done
```

Zsh:

```zsh
#!/usr/bin/env zsh
for argument in "$@"; do
    print -r -- "Arg: <$argument>"
done
```

Fish:

```fish
#!/usr/bin/env fish
for argument in $argv
    printf 'Arg: <%s>\n' $argument
end
```

Trong Bash/Zsh, `$1`, `$2`, `"$@"` và `$#` có ý nghĩa positional parameters. Trong Fish, arguments của function/script thường được cung cấp qua **`$argv`** (list), ví dụ phần tử đầu là `$argv[1]`; `count $argv` đếm số phần tử.

### 11.6. Không dựa vào Bash associative arrays trên POSIX `sh`

```bash
# Bash-specific:
declare -A config
config[mode]=development
printf '%s\n' "${config[mode]}"
```

```zsh
# Zsh-specific:
typeset -A config
config[mode]=development
print -r -- "$config[mode]"
```

Hai cú pháp mang ý tưởng gần nhau nhưng không phải một hợp đồng portable. Cả hai **không phải POSIX sh**, và Fish không hiểu các khai báo này theo cùng grammar.

## 12. Điều kiện: `if`, `test`, `[[ ]]` và `switch`

Bash/Zsh dùng cú pháp kiểu Bourne, còn Fish dùng `end` và không dùng `then`/`fi`.

### 12.1. Bash/Zsh

```bash
# Bash hoặc Zsh, với các công cụ cần thiết:
file='report.txt'
if [ -f "$file" ]; then
    printf 'Regular file exists\n'
else
    printf 'Missing or not a regular file\n'
fi
```

### 12.2. Fish

```fish
set -l file report.txt
if test -f "$file"
    echo 'Regular file exists'
else
    echo 'Missing or not a regular file'
end
```

Fish không dùng `then` và `fi`. `test` và `[` có thể được dùng theo các semantics được Fish hỗ trợ, nhưng **grammar của block là Fish**.

### 12.3. `[[ ... ]]` không phải cú pháp chung

```bash
# Bash và Zsh có [[ ]], với khác biệt về chi tiết:
if [[ -n $value ]]; then
    printf 'Nonempty\n'
fi
```

Trong Fish, dùng `test`/`string` và `if ...; end` theo Fish. POSIX `sh` không yêu cầu cú pháp `[[ ... ]]`; chọn `[ ... ]`, `test` hoặc `case` khi cần portability.

### 12.4. Pattern matching phụ thuộc shell

Trong Bash, `[[ $value == pattern* ]]` với vế phải không quote có thể match pattern theo rules của `[[ ]]`; trong `[ "$value" = "$expected" ]` là so sánh chuỗi. Zsh có pattern/options riêng; Fish có `string match` và các lệnh khác. Không thể chỉ đổi `fi` thành `end` rồi giả định **toàn bộ điều kiện** có cùng semantics.

### 12.5. `case`/`switch`

Bash/Zsh:

```bash
case "$mode" in
    development) printf 'dev\n' ;;
    production)  printf 'prod\n' ;;
    *)           printf 'unknown\n' ;;
esac
```

Fish:

```fish
switch $mode
    case development
        echo dev
    case production
        echo prod
    case '*'
        echo unknown
end
```

Fish `case` dùng glob-style matching theo grammar Fish, không có `esac` hoặc `;;`. `case '*'` là nhánh wildcard. Không copy Bash `case ... in` sang Fish rồi trông chờ nó parse được.

### 12.6. Status khác stdout

Trong mọi shell, không suy chương trình thành công chỉ vì nó in `OK`. Kiểm tra **exit status** theo shell và hợp đồng tool. Nếu stdout là machine-readable, phải kiểm tra status **lẫn schema output**.
## 13. Vòng lặp, hàm và nhận arguments

Khác biệt cú pháp xuất hiện ngay cả trong một công việc nhỏ: duyệt từng filename và gọi hàm.

### 13.1. `for` và `while`

Bash/Zsh:

```bash
for item in alpha beta gamma; do
    printf 'Item: %s\n' "$item"
done

count=0
while [ "$count" -lt 2 ]; do
    printf 'Count: %s\n' "$count"
    count=$((count + 1))
done
```

Fish:

```fish
for item in alpha beta gamma
    printf 'Item: %s\n' $item
end

set -l count 0
while test $count -lt 2
    printf 'Count: %s\n' $count
    set count (math $count + 1)
end
```

Fish sử dụng `end` cho `for`, `while`, `if`, `switch`, `function`, `begin` theo ngữ nghĩa tương ứng, không dùng `do`/`done`, `then`/`fi`, `esac` như shell kiểu Bourne. Các trường hợp dùng `math` của Fish có thể phụ thuộc phiên bản, nhất là syntax biểu thức phức tạp.

### 13.2. Hàm có arguments

Bash:

```bash
greet() {
    local name=$1
    printf 'Hello, %s\n' "$name"
}
greet 'alpha beta'
```

Zsh:

```zsh
greet() {
    local name=$1
    print -r -- "Hello, $name"
}
greet 'alpha beta'
```

Fish:

```fish
function greet --argument-names name
    printf 'Hello, %s\n' $name
end
greet 'alpha beta'
```

Trong Bash/Zsh, đối số của hàm thường là `$1`, `$2`, `"$@"`. Fish dùng `$argv` hoặc `--argument-names` để gán tên theo ngữ nghĩa Fish. Cùng tên hàm `greet` có thể tồn tại độc lập ở nhiều shells; **chúng không tự đồng bộ function definitions cho nhau qua process environment**.

### 13.3. Biến local và side effects

Hàm Bash/Zsh có thể sửa biến trong caller shell nếu không tạo scope riêng. Fish có quy tắc scope lexical/local/global theo `set`. Không dựa vào một **biến global ngầm** khi port function giữa các shell: truyền input qua arguments và trả output/exit status theo contract rõ ràng.

Một lệnh con được gọi bằng `bash -c`, `zsh -c` hoặc `fish -c` có environment riêng. Nó không thể tự thay biến shell của chương trình cha. Nếu function cần báo path hoặc mode mới, hãy **in giá trị đã được kiểm tra**, rồi để shell gọi **chủ động** cập nhật.

### 13.4. Script dùng argument không nên parse string bằng space

Bash/Zsh:

```bash
# Giữ từng argument riêng kể cả có spaces.
for arg in "$@"; do
    printf 'ARG=<%s>\n' "$arg"
done
```

Fish:

```fish
for arg in $argv
    printf 'ARG=<%s>\n' $arg
end
```

Không tự ghép các arguments thành một chuỗi bằng `"$*"` hoặc `"${argv}"` rồi tách lại ở đầu bên kia nếu cần giữ file paths. Với lời gọi SSH/remote command, còn có **lớp parsing của remote shell** nên phải xử lý riêng.

### 13.5. Định nghĩa hàm cho interactive shell không làm script khác tự có hàm

Nếu `greet` được khai báo trong `~/.zshrc`, một chương trình chạy `bash ./script.sh` không tự có hàm Zsh ấy. Bash có cơ chế export functions riêng nhưng **không portable và có rủi ro bảo mật** nếu dùng sai; Fish dùng cơ chế functions và autoload riêng. Với automation, ưu tiên executable/script độc lập được gọi bằng path rõ ràng.

## 14. Mã thoát, `&&`, `||`, `and`/`or` và pipeline

Exit code của chương trình ngoài thường mang ý nghĩa **0 là thành công**, khác 0 là lỗi/trạng thái không thành công theo contract chương trình. Tuy nhiên cách shell **đọc và kết hợp trạng thái** khác nhau.

### 14.1. Bash và Zsh: `$?`

```bash
# Bash hoặc Zsh.
false
code=$?
printf 'false returned %s\n' "$code"
```

`$?` phản ánh trạng thái command gần nhất theo shell. Phải lưu ngay; một lệnh `printf` hoặc phép gán khác có thể ghi đè status cần quan sát.

### 14.2. Fish: `$status`

```fish
false
set -l code $status
printf 'false returned %s\n' $code
```

Fish dùng **`$status`** để đọc trạng thái gần nhất, không phải `$?` như Bash/Zsh. Trong Fish, `status` không có `$` là một **builtin command** cho nhiều thông tin/trạng thái shell theo tham số, khác biến `$status`.

### 14.3. Kết hợp điều kiện lệnh

Bash/Zsh:

```bash
command -v git >/dev/null 2>&1 && printf 'git exists\n'
command -v missing-demo-tool >/dev/null 2>&1 || printf 'not found\n'
```

Fish:

```fish
type -q git; and echo 'git exists'
type -q missing-demo-tool; or echo 'not found'
```

Các phiên bản Fish hiện đại hỗ trợ thêm một số cú pháp `&&`/`||`; tuy nhiên **`and`/`or` là cách Fish lâu đời** và không có nghĩa bạn có thể sao chép toàn bộ câu lệnh Bourne với `if ...; then`, `VAR=value` và `${...}` sang Fish.

Trong Fish, `not` đảo trạng thái của một pipeline/command phù hợp:

```fish
if not type -q missing-demo-tool
    echo 'Tool is not available'
end
```

### 14.4. `set -e` không phải cơ chế failure handling chung

```bash
# Bash: errexit theo nhiều ngoại lệ của ngữ cảnh.
set -e
```

```fish
# Fish: -e nghĩa là ERASE một biến được chỉ định.
set -e SOME_VARIABLE
```

Đây là khác biệt nghiêm trọng. Bash/Zsh `errexit`/`ERR_EXIT` có những quy tắc khi lệnh nằm trong `if`, `&&`, pipeline, function và command substitution; nó **không thay thế việc kiểm tra exit status trong những đường thực sự quan trọng**. Fish thường dùng điều kiện `or`, `if` hoặc kiểm tra `$status` theo ngữ nghĩa riêng.

### 14.5. Mã thoát các phần tử pipeline

Một pipeline có thể có nhiều trạng thái:

```text
producer --stdout--> filter --stdout--> consumer
   rc A                 rc B                 rc C
```

Bash có `PIPESTATUS` array, bắt đầu index `0`:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
```

Zsh có **`pipestatus`** (tên lowercase) với indexing mặc định từ `1`:

```zsh
false | true
codes=("${pipestatus[@]}")
print -r -- "First=$codes[1] Last=$codes[2]"
```

Fish có **`$pipestatus`** list, cũng dùng index từ `1`:

```fish
false | true
set -l codes $pipestatus
printf 'First=%s Last=%s\n' $codes[1] $codes[2]
```

Ở đây `false` thường trả `1` và `true` trả `0`; nhưng mã pipeline tổng thể **mặc định** thường theo lệnh cuối khi không bật các tùy chọn đặc biệt. Bash có `set -o pipefail`, Zsh có lựa chọn liên quan; **không coi Bash `PIPESTATUS` hoặc Fish `$pipestatus` là một biến POSIX sh chung**.

### 14.6. Khi nào pipeline che lỗi nghiêm trọng?

```bash
# Bash/Zsh, minh họa:
some-producer | grep ok
```

Nếu producer lỗi nhưng consumer vẫn trả thành công, chỉ đọc `$?` của pipeline có thể bỏ sót producer failure. Tùy mục đích, dùng pipefail trong shell được hỗ trợ, lưu trạng thái từng stage ngay lập tức, hoặc tách producer thành một bước có mã lỗi độc lập. **Đừng đổi shell chỉ để có một biến status mà chưa kiểm tra sản phẩm dùng `sh` nào**.

## 15. Redirection, pipeline dữ liệu và khác biệt công cụ ngoài

Bash, Zsh và Fish đều có các dạng redirection và pipeline, nhưng **không nên giả định mọi biến thể đều giống nhau**.

### 15.1. `>`, `>>`, `<` và `2>&1`

Các ví dụ cơ bản thường hoạt động trong các shell này theo ý định tương tự:

```bash
# Bash/Zsh: các lệnh dưới đây sẽ tạo/ghi file nếu chạy.
printf 'line\n' > output.txt
printf 'next\n' >> output.txt
cat < output.txt
some-command > stdout.txt 2>&1
```

Fish cũng hỗ trợ chuyển hướng stdout, stdin và stderr, nhưng một số cú pháp nâng cao (here-doc, here-string, descriptor duplication, lệnh kết hợp redirection) có thể khác. **Không dùng file thật để test**, vì `>` thường truncate target trước khi thực thi command.

### 15.2. Here-document và here-string

Bash/Zsh có những tiện ích như:

```bash
# Bash/Zsh, here-document:
cat <<'END_TEXT'
literal $HOME
END_TEXT
```

```bash
# Bash/Zsh, here-string:
wc -c <<< 'abc'
```

Fish **không nên được coi là interpreter** cho hai cấu trúc này theo grammar Bash. Với Fish, dùng `printf`/pipe hoặc cơ chế đọc dữ liệu được Fish hỗ trợ. Nếu muốn script chạy trong `/bin/sh`, `<<<` **không phải một yêu cầu POSIX**, còn here-document có grammar riêng.

### 15.3. Đừng dựa vào `echo -e`

`echo` có thể xử lý `-n`, `-e` và backslash escapes **khác nhau** theo shell và executable. Dùng `printf` với format rõ:

```bash
# Bash/Zsh và nhiều POSIX shells:
printf '%s\n' 'hello world'
printf 'name=%s\n' "$name"
```

```fish
# Fish:
printf '%s\n' 'hello world'
printf 'name=%s\n' $name
```

Các examples Fish dùng một scalar `$name`; nếu đó là list nhiều phần tử, `printf` nhận nhiều arguments và format có thể lặp lại. Điều này cần được xét như một **output contract**.

### 15.4. `sed -i`, `readlink -f`, `date` và GNU/BSD differences

Ngay cả khi script dùng cú pháp POSIX, **chương trình ngoài** có thể khác trên Linux/macOS/BSD/BusyBox. Ví dụ:

- `sed -i` có syntax khác giữa GNU sed và BSD sed.
- `readlink -f` không được hỗ trợ đồng nhất trong mọi môi trường.
- `stat -c` (GNU) và `stat -f` (BSD/macOS) không phải cùng interface.
- `date` formatting, `find` regex, `xargs` flags cũng có thể khác.
- Locale có thể thay thứ tự sort, regex character classes và message output.

Chọn một **tập công cụ mục tiêu** rõ ràng; dùng `--version`/help theo OS khi cần, hoặc tránh flag không portable. Không sửa một script chỉ bằng cách đổi shebang nếu thực tế lỗi do **external utility**.

### 15.5. Windows, Git Bash, WSL và newline

Bash/Zsh/Fish thường xuất hiện trên Unix-like OS; khi chạy trong Git Bash/MSYS2/WSL, ranh giới Windows có thể ảnh hưởng:

- Đường dẫn `C:\...` so với `/mnt/c/...` hoặc dạng MSYS.
- `PATH` separator và executable extensions.
- CRLF làm shebang có ký tự `\r` dẫn đến lỗi interpreter.
- File permission/ACL, case-sensitivity và executable bit.
- Console encoding, pipes sang native Windows programs.

**Cùng tên shell không bảo đảm cùng OS semantics**. Đừng assume một Bash script tested trong WSL sẽ xử lý file paths và quyền giống y hệt macOS hoặc Linux server.
## 16. Startup files và interactive shell: mỗi shell một hệ sinh thái

Một shell ở terminal tương tác có thể được cấu hình khác với shell chạy script, CI hoặc remote command. Vì vậy **đừng đưa mọi cấu hình vào một file rồi mặc định tất cả các shell cùng đọc**.

### 16.1. Bảng startup thường gặp

| Shell | Login shell | Interactive non-login | Non-interactive scripting |
| --- | --- | --- | --- |
| Bash | Thường đọc `/etc/profile` và một user login profile như `~/.bash_profile` | Thường đọc `~/.bashrc` | Thường không đọc `.bashrc`; có `BASH_ENV` và các ngoại lệ phù hợp |
| Zsh | Có thể đọc `~/.zprofile`, `~/.zlogin`, bên cạnh `.zshenv` | Thường đọc `~/.zshrc`, bên cạnh `.zshenv` | `~/.zshenv` thường được đọc trừ trường hợp options/mode ngoại lệ |
| Fish | Có cấu hình Fish theo startup/session | `~/.config/fish/config.fish` cùng những nguồn cấu hình Fish khác | `config.fish` cũng có thể chạy cho non-interactive startup; nên guard interactive-only tasks |

Đây là bảng **tóm tắt**, không bao quát system-wide files, đường dẫn do distribution thay đổi, `$ZDOTDIR`, shell invocation flags, SSH-specific behavior hay toàn bộ version differences. Không chỉnh startup của máy thật khi chưa xác định đúng **process và loại phiên**.

### 16.2. Bash: `~/.bashrc` không phải file chung cho mọi job

```bash
# Cấu hình ví dụ cho interactive Bash trong ~/.bashrc:
# Chỉ minh họa, KHÔNG tự ghi vào file thật.
export EDITOR=vi
```

Nếu một CI script được chạy bằng `bash ./task.sh`, nó có thể **không tải `.bashrc`**, tùy cách gọi và policy. Nếu task cần một biến quan trọng, đặt biến trong **runner/job/launcher** hoặc chính script một cách rõ ràng, không phụ thuộc profile developer.

### 16.3. Zsh: `~/.zshenv` có phạm vi rất rộng

`~/.zshenv` có thể được đọc trong cả **non-interactive Zsh**. Vì vậy, đặt những lệnh in prompt, mở trình duyệt, hỏi tương tác hoặc chạy chương trình dài trong `.zshenv` có thể **làm hỏng scripts và automation**.

Thông thường, interactive customizations như aliases, completion và theme phù hợp hơn với `.zshrc` hoặc cơ chế tương ứng. Không tự copy `.bashrc` sang `.zshenv` vì hai file có phạm vi và cú pháp khác nhau.

### 16.4. Fish: guard phần cấu hình chỉ dành cho tương tác

```fish
# Ví dụ bên trong config.fish, không phải lệnh cần chạy thật:
if status is-interactive
    # Prompt/theme/aliases tương tác ở đây.
    # Không in output trong scripts nếu không cần.
end
```

`status is-interactive` là câu lệnh Fish giúp kiểm tra môi trường tương tác. Các thay đổi universal variables như `set -U` có thể duy trì qua những phiên Fish khác, nên không dùng trong mọi bước CI hoặc script ngắn nếu chỉ cần scoped env.

### 16.5. Prompt và completions là shell-specific

| Shell | Ví dụ cách tùy biến prompt |
| --- | --- |
| Bash | `PS1`, `PROMPT_COMMAND` và startup hook phù hợp |
| Zsh | `PROMPT`, `precmd`, theme/plugin của Zsh |
| Fish | Function `fish_prompt`, Fish events và completions |

Copy thẳng theme Bash vào Fish hoặc plugin Zsh vào `.bashrc` không phải phương án portable. **Tách logic business** khỏi prompt, alias, completion và những tiện ích chỉ cho người dùng tương tác.

### 16.6. Shell được gọi trong terminal khác shell chạy script

```text
Terminal mở Zsh
    |
    +--> zsh interactive startup
    |
    +--> bash ./job.bash
            |
            +--> Bash non-interactive startup
            +--> Bash phân tích job.bash
```

Job không tự có aliases/functions của Zsh caller, dù nó kế thừa những **environment variables đã được export**. Shell hiện tại có thể gọi một script độc lập của shell khác, nhưng không tự chuyển grammar của script.

## 17. Thiết kế script portable: chọn mục tiêu trước khi chọn cú pháp

Có hai mục tiêu khác nhau:

1. **Tính di động ngôn ngữ:** một script chạy trên nhiều POSIX shell implementations.
2. **Tính di động workflow:** cùng công việc chạy được trên máy dùng Bash/Zsh/Fish, nhưng có thể qua **một executable/script rõ interpreter**.

Mục tiêu thứ hai thường dễ đạt hơn bằng cách **không phụ thuộc interactive shell của người dùng**.

### 17.1. Khi nào chọn POSIX `sh`?

Chọn POSIX `sh` khi:

- Script đơn giản, chủ yếu điều phối các POSIX utilities.
- Bạn kiểm soát được tập công cụ có sẵn.
- Không cần indexed Bash arrays, Zsh glob qualifiers hoặc Fish list syntax.
- Yêu cầu chạy trên Linux, nhiều BSD/Unix hoặc hệ tối giản có `/bin/sh`.

Ví dụ một script POSIX-style:

```sh
#!/bin/sh

# Chỉ in dữ liệu, không ghi file.
name=${1:-world}
printf 'Hello, %s\n' "$name"

for item do
    printf 'Argument: <%s>\n' "$item"
done
```

`for item do ... done` là một dạng lặp positional parameters hợp lệ theo ngữ pháp POSIX shell. Để người đọc dễ hiểu, cũng có thể dùng `for item in "$@"; do ...; done`. Dùng `printf` giúp tránh `echo -e` khác nhau.

Đừng dùng `.bashrc`, `[[ ... ]]`, arrays, `${BASH_SOURCE[0]}`, `shopt`, process substitution hoặc `source` nếu **shebang thật là `#!/bin/sh`**.

### 17.2. Khi nào chọn Bash?

Nếu workload cần arrays đáng tin, `[[ ]]`, `mapfile`, process substitution hoặc các tính năng Bash hữu ích khác, chọn **Bash rõ ràng**:

```bash
#!/usr/bin/env bash
set -u

targets=('development' 'production')
for target in "${targets[@]}"; do
    printf 'Target: %s\n' "$target"
done
```

Cần xác minh **minimum Bash version**. Ví dụ bản Bash cũ có thể không hỗ trợ associative arrays hoặc `mapfile` như dự định; macOS và Linux thường cung cấp Bash versions khác nhau. Không tuyên bố “Bash có mặt” đồng nghĩa “mọi extension cần dùng đều có mặt”.

### 17.3. Khi nào chọn Zsh?

Nếu script được thiết kế cho ecosystem Zsh—tương tác nâng cao, glob qualifiers, shell integration hoặc một số expansion features—hãy ghi rõ `zsh` và **test dưới Zsh**, thay vì cố dùng chung shebang Bash.

```zsh
#!/usr/bin/env zsh
items=(alpha beta)
print -r -- "First item: $items[1]"
```

Không đặt `emulate sh` vào đầu mọi Zsh script rồi coi nó thành POSIX shell tuyệt đối: các tương thích/options cần được xác minh bằng phiên bản Zsh và bài test thực tế.

### 17.4. Khi nào chọn Fish?

Fish phù hợp interactive ergonomics và scripts/hook được viết **riêng cho Fish**:

```fish
#!/usr/bin/env fish
set -l tools git ssh
for tool in $tools
    if type -q $tool
        echo "$tool is available"
    else
        echo "$tool is missing"
    end
end
```

Nếu một script chỉ phục vụ hành vi chung của môi trường phát triển, cân nhắc đặt business logic trong chương trình ngoài hoặc POSIX/Bash script rõ interpreter, rồi tạo **wrapper Fish mỏng** để gọi. Không cần port toàn bộ code chỉ vì login shell của một developer là Fish.

### 17.5. Khi nào dùng ngôn ngữ lập trình thay shell?

Nếu dữ liệu nhiều trường, JSON phức tạp, filenames có newline, cần HTTP/API, logic race/concurrency, binary streams hoặc error recovery chặt, một chương trình Python/Node.js/Go/Rust với API thích hợp có thể **dễ kiểm thử hơn**. Shell vẫn hữu ích như launcher:

```sh
#!/bin/sh
# Mẫu launcher; không tự có tool nếu chưa cài.
exec /usr/bin/env python3 -m example_tool
```

Ví dụ là cấu trúc, không yêu cầu chạy một module giả. `exec` làm process shell được thay bằng chương trình đích khi thành công, **không thay environment của parent launcher**.

### 17.6. Tách core logic khỏi shell integration

Một kiến trúc bền:

```text
           Core executable / POSIX script
                        |
            +-----------+-----------+
            |           |           |
      Bash wrapper  Zsh wrapper  Fish wrapper
          |             |           |
       PROMPT/PATH    PROMPT/PATH  PATH/list
```

Các wrapper chỉ thay **state thuộc shell đó** hoặc gọi core tool; core logic giữ contract qua arguments, stdin/stdout và mã thoát. Đây thường là thiết kế tốt hơn việc viết một file “magic script” rồi `source` vào bất kỳ shell nào.

### 17.7. Đừng nhầm portability và privilege

Một script có thể parse đúng trên Bash/Zsh/Fish nhưng bị `Permission denied` vì filesystem ACL, Unix mode, `umask`, `sudo`/user context hoặc mount options. Portability testing phải bao gồm quyền cần thiết; **đổi shell không cấp quyền** cho process.

## 18. Quy trình kiểm thử và chẩn đoán tính di động

### 18.1. Xác định rõ ngôn ngữ trước khi sửa lỗi

Khi một script thất bại, kiểm tra theo thứ tự:

1. **Shebang/lời gọi thật:** `sh file`, `bash file`, `zsh file`, `fish file`, `./file`?
2. **Interpreter và version:** binary cụ thể, flags/options, POSIX/emulation mode?
3. **Interactive hay non-interactive:** startup files có được đọc không, aliases có tồn tại không?
4. **Parsing:** cú pháp `set`/`export`, `then`/`fi`/`end`, `$(...)`/`(command)`?
5. **Expansions:** quoting, word splitting, glob unmatched và command substitution?
6. **List/array:** index bắt đầu 0 hay 1, có làm mất ranh giới arguments không?
7. **Status/redirect:** `$?` hay `$status`, pipeline statuses, stdout/stderr đúng không?
8. **External tools:** GNU/BSD/BusyBox flags, locale, encoding, path semantics?
9. **Security:** dữ liệu không tin cậy có đi vào `eval`, PATH, script source hoặc shell string không?
10. **Regression test:** thử interpreter thật trên môi trường hỗ trợ; chỉ sửa đúng scope và kiểm tra lại.

### 18.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Fish báo `Unexpected end of string`/syntax khi chạy script Bash | Dùng Fish parse grammar Bash | Giữ Bash shebang hoặc viết Fish riêng |
| Fish báo lỗi với `${VAR:-default}` | Fish không dùng Bash parameter expansion grammar | Dùng `set -q`/`if ...; end` hoặc `string` theo mục tiêu |
| Fish báo lỗi với `$(...)` | Fish command substitution thường dùng `(command)` | Dùng Fish syntax hoặc gọi Bash script riêng |
| Zsh thấy `items[1]` khác Bash | Array indexing 1 vs 0 | Test element boundaries, tránh copy index |
| Bash tách `"alpha beta"` thành hai arguments | Dùng unquoted `$value` | Quote scalar và dùng arrays |
| Zsh `no matches found` nhưng Bash in literal `*.log` | Zsh `NOMATCH` default, Bash khác | Chọn glob policy rõ, đừng parse output `ls` |
| Fish `set -e` không thoát script | Fish `-e` là erase | Dùng status handling Fish đúng |
| `command -v` khác giữa terminal và CI | PATH/aliases/startup khác | Chỉ định executable/path/interpreter, job env |
| Script `#!/bin/sh` lỗi `[[` hoặc array | Bash/Zsh extension ngoài POSIX | Dùng cú pháp POSIX hoặc chọn Bash rõ |
| Lệnh `echo -e` in khác | Echo implementation khác | Dùng `printf` |
| `sed -i` hoạt động Linux nhưng lỗi macOS | GNU/BSD syntax khác | Chọn portable approach hoặc tool-specific flags |
| Fish có list rỗng làm thiếu argument | Fish list expansion semantics | Kiểm tra `count`, quote/sentinel thích hợp |
| Bash `PIPESTATUS` không tồn tại trong Fish/Zsh | Shell variables khác nhau | Dùng `$pipestatus`/`pipestatus` theo shell |
| `PATH` đổi trong Fish nhưng Bash cũ không đổi | Environment của process, không đồng bộ ngược | Thay đúng launcher/session cần dùng |
| `.zshenv` in banner làm vỡ automation | Startup file chạy cả non-interactive | Chuyển interactive-only code vào `.zshrc` |
| `config.fish` in output trong Fish script | Chưa guard interactive | Dùng `status is-interactive` |
| File chạy trên Linux, lỗi shebang trên Windows | CRLF, PATH, WSL/MSYS boundary | Chọn đúng interpreter và line endings |
| Lệnh `git` chạy khác nhau | Alias/function, executable version hoặc PATH | Dùng `type`/`whence`/version |
| Script chứa spaces trong file paths lỗi | Quoting/list split/IFS | Giữ arguments và dùng API phù hợp |
| Bash `set -e` không abort ở một ngữ cảnh | Errexit exceptions | Xử lý mã thoát tường minh ở bước quan trọng |

### 18.3. Lệnh kiểm tra cú pháp, không chạy business logic

Nếu đã có interpreter đáng tin và file script được phép đọc:

```text
sh -n script.sh
bash -n script.bash
zsh -n script.zsh
fish -n script.fish
```

`-n` thường dùng để **kiểm tra cú pháp** trong các shell trên theo cách được phiên bản hỗ trợ; tuy nhiên nó không chứng minh runtime behavior, tool availability, argument expansion, quyền file hoặc logic đúng. Không chạy tất cả bốn lệnh trên **một Bash script** rồi đòi Fish parse Bash syntax.

### 18.4. Test matrix đề xuất

| Kiểm tra | POSIX sh | Bash | Zsh | Fish |
| --- | --- | --- | --- | --- |
| Script dành riêng interpreter | Theo shebang sh | Theo shebang Bash | Theo shebang Zsh | Theo shebang Fish |
| Syntax check | `sh -n` | `bash -n` | `zsh -n` | `fish -n` |
| Chạy không biến lạ | Test allowlist env | Test Bash startup tối thiểu | Test Zsh options/default | Test Fish config và scopes |
| Arguments với spaces | Có | Có | Có | Có |
| Path không match glob | Có | Có | Có | Có |
| Mảng/list empty, 1, nhiều items | Không có Bash arrays | 0-based | 1-based mặc định | 1-based |
| Mã lỗi consumer/pipeline | Có | `PIPESTATUS` | `pipestatus` | `$pipestatus` |
| GNU/BSD utilities | Theo OS | Theo OS | Theo OS | Theo OS |
| CI non-interactive | Cần test | Cần test | Cần test | Cần test |

Chỉ đánh dấu “portable” sau khi chạy tests trên **những interpreter/OS cần hỗ trợ**, không chỉ khi chạy thử một Bash executable.
## 19. Bài tập thực hành có lời giải

Các bài tập sử dụng biến/tên file giả. Trừ những đoạn chỉ in chuỗi, không chạy code có thể chỉnh profile, đổi `PATH` dài hạn, ghi file hoặc chạm vào dữ liệu thật. Với Fish/Zsh chưa được cài, hãy giải thích **theo ngữ nghĩa** thay vì chạy script bằng một shell khác.

### Bài 1 — Shell của terminal có quyết định shell của script không?

**Đề:** Người dùng đang ở Fish interactive shell và gõ `bash ./build.sh`. `build.sh` chứa cú pháp arrays Bash. Shell nào phân tích `build.sh`?

**Đáp án:** **Bash process con** do Fish khởi chạy. Fish chỉ phân tích lời gọi `bash ./build.sh`. Vì vậy Bash arrays có thể chạy khi Bash interpreter thực sự có trên máy; việc người dùng đăng nhập bằng Fish không làm file script được Fish parse.

### Bài 2 — POSIX `sh` có phải Bash không?

**Đề:** File có shebang `#!/bin/sh`, bên trong dùng `items=(alpha beta)`. Có portable không?

**Đáp án:** **Không.** `items=(...)` là Bash/Zsh-style array declaration, không phải POSIX `sh`. Hệ thống có thể dùng dash/ash cho `/bin/sh`. Chọn `#!/usr/bin/env bash` nếu Bash là dependency thật, hoặc viết lại theo POSIX `sh` không sử dụng indexed arrays và kiểm thử nhiều `sh`.

### Bài 3 — Index `[1]` có giống nhau không?

**Đề:** Mảng `items` gồm `alpha`, `beta`; trong Bash, Zsh mặc định, Fish, truy cập `[1]` cho kết quả gì?

**Đáp án:**

| Shell | Phần tử chỉ số `1` |
| --- | --- |
| Bash | `beta` |
| Zsh mặc định | `alpha` |
| Fish | `alpha` |

Trong Bash phần tử đầu là index `0`; Zsh/Fish thường bắt đầu từ `1`. Zsh options như `KSH_ARRAYS` có thể đổi hành vi, nên phải ghi rõ mode.

### Bài 4 — Mở rộng biến chứa space

**Đề:** Bash:

```bash
value='alpha beta'
printf '<%s>\n' $value
```

có thể cho bao nhiêu arguments khi shell dùng mặc định?

**Đáp án:** **Hai**, `alpha` và `beta`, vì unquoted Bash parameter expansion có word splitting. Dùng `"$value"` để giữ một argument. Trong Zsh mặc định/Fish một scalar có khoảng trắng không tự bị split theo quy tắc Bash, nhưng vẫn phải hiểu list semantics và quoting.

### Bài 5 — Không có `*.log` thì sao?

**Đề:** Chạy `printf '%s\n' *.log` khi current directory không có file phù hợp. Có kết quả giống nhau trên cả ba shell?

**Đáp án:** Không. Bash mặc định thường truyền literal `*.log`; Zsh với `NOMATCH` mặc định báo error; Fish thường báo lỗi wildcard unmatched với những khác biệt theo context/builtin. Không dùng một behavior làm tiêu chuẩn chung; chọn cách liệt kê file an toàn và test trường hợp rỗng.

### Bài 6 — Vì sao `set -e` Fish khác Bash?

**Đáp án:** Trong **Bash**, `set -e` bật errexit theo điều kiện/exceptions. Trong **Fish**, option `-e` của `set` có nghĩa **erase** biến được chỉ định. Không port script từ Bash sang Fish bằng cách chỉ đổi shebang rồi giữ `set -e`.

### Bài 7 — Chuyển gán env sang Fish

**Đề:** Một dòng Bash:

```bash
APP_MODE=development some-command
```

Hãy thể hiện ý tưởng môi trường riêng cho một command bằng Fish.

**Đáp án đề xuất:**

```fish
env APP_MODE=development some-command
```

Hoặc:

```fish
begin
    set -lx APP_MODE development
    some-command
end
```

`some-command` là placeholder. Không coi `env` là shell builtin của Fish: đó là chương trình ngoài theo môi trường Unix-like, cần kiểm tra nó có sẵn.

### Bài 8 — Gán biến và export

**Đề:** Viết cách đặt `APP_MODE=development` để những child processes mới nhìn thấy.

**Đáp án:**

```bash
# Bash/Zsh
export APP_MODE=development
```

```fish
# Fish
set -gx APP_MODE development
```

Các lệnh trên chỉ thay environment của shell hiện tại/child về sau. Chúng không sửa process cha, terminal khác, CI runner đã chạy hoặc persistent system settings.

### Bài 9 — Command substitution khác nhau

**Đề:** Cú pháp lấy output của `printf hello` bằng Bash và Fish?

**Đáp án:**

```bash
# Bash/Zsh
result=$(printf hello)
```

```fish
# Fish
set -l result (printf hello)
```

Fish có list/newline splitting rules riêng. Không thể dùng `$(...)` của Bash làm ngữ pháp chung cho cả Fish.

### Bài 10 — Function trong Fish

**Đề:** Thay một hàm Bash `greet() { printf 'Hello\n'; }` bằng Fish.

**Đáp án:**

```fish
function greet
    printf 'Hello\n'
end
greet
```

Fish dùng `function ...; end`; Bash/Zsh có syntax `name() { ...; }`. Nếu hàm cần arguments, Fish thường dùng `$argv` hoặc `--argument-names`, không mặc định `$1` theo Bash.
### Bài 11 — `if`/`fi` trong Fish

**Đề:** Vì sao đoạn Bash này không chạy nguyên trong Fish?

```bash
if [ -f "$file" ]; then
    printf 'exists\n'
fi
```

**Đáp án:** Fish không dùng `then`/`fi` làm block delimiters. Viết theo Fish:

```fish
if test -f "$file"
    printf 'exists\n'
end
```

Mỗi shell có parser/grammar riêng; không thể chỉ thay một từ mà chắc chắn cả điều kiện đều mang cùng semantics.

### Bài 12 — Fish `$status` và Bash `$?`

**Đề:** Sau một external command thất bại, lấy mã thoát gần nhất thế nào?

**Đáp án:**

```bash
# Bash hoặc Zsh
some-command
code=$?
```

```fish
# Fish
some-command
set -l code $status
```

`some-command` chỉ là placeholder. Phải lưu trạng thái **ngay sau lệnh cần kiểm tra** để một lệnh khác không ghi đè nó.

### Bài 13 — Mã thoát của từng stage pipeline

**Đề:** Trong Bash `false | true`, vì sao chỉ kiểm tra `$?` có thể chưa đủ? Zsh/Fish có cách nào?

**Đáp án:** Nếu không có chính sách pipefail thích hợp, `$?` của pipeline thường dựa vào **stage cuối** (`true`, status `0`), che việc `false` trả `1`. Trong Bash đọc/snapshot `${PIPESTATUS[@]}`; Zsh có `pipestatus`; Fish có `$pipestatus`. Đừng quên **index đầu 0/1** khi truy cập các arrays/lists.

### Bài 14 — `[[ ... ]]` có phải POSIX?

**Đáp án:** Không. Bash và Zsh có `[[ ... ]]` với các semantics/pattern rules riêng; POSIX `sh` không yêu cầu. Fish dùng `test` hoặc lệnh string/condition của Fish, và block `if ...; end`. Khi cần `#!/bin/sh`, dùng `[ ... ]`/`test`/`case` theo grammar chuẩn.

### Bài 15 — Vì sao recursive wildcard không portable?

**Đề:** Một script dựa vào recursive `**` và glob qualifiers Zsh nhưng được chạy với Bash. Điều gì có thể sai?

**Đáp án:** Bash thường cần `shopt -s globstar` cho recursive `**`; Zsh có globbing/qualifiers riêng; Fish dùng grammar khác. Không coi cùng ký tự `**` là cùng logic trên mọi interpreter. Nếu cần duyệt cây portable, cân nhắc `find` với giao diện được kiểm tra hoặc API filesystem.

### Bài 16 — Startup files và CI

**Đề:** Trên terminal Zsh, `mytool` chạy được vì alias ở `~/.zshrc`. Trong `bash ./job.sh`, `mytool` không có. Vì sao?

**Đáp án:** Script `job.sh` chạy bằng **Bash process** và không tự tải aliases/functions của Zsh interactive profile. Kiểm tra path executable thật, cấu hình `PATH` trong launcher/CI job và dùng executable rõ ràng. Không source ngẫu nhiên `.zshrc` để “cho đủ biến”.

### Bài 17 — Fish `config.fish` làm hỏng output của automation

**Đề:** Một script chạy `fish -c 'printf data'` nhưng nhận thêm banner/greeting từ `config.fish`. Cần sửa thế nào?

**Đáp án:** Chuyển các thao tác **chỉ dành cho phiên tương tác** vào kiểm tra:

```fish
if status is-interactive
    # Chỉ ở đây mới in banner hoặc cấu hình prompt tương tác.
end
```

Nếu còn side effects ở plugins/conf.d khác, cần rà đúng Fish startup paths/version. Không tự sửa một profile thực nếu không có quyền và rollback.

### Bài 18 — POSIX `sh` và arrays

**Đề:** Cần một script chỉ nhận arguments rồi in mỗi argument, chạy trên nhiều POSIX sh implementations.

**Đáp án gợi ý:**

```sh
#!/bin/sh
for item in "$@"; do
    printf '<%s>\n' "$item"
done
```

Đoạn dùng **positional parameters** thay vì arrays Bash, quote để giữ boundaries. Vẫn cần kiểm thử external tools, locale và filesystem ở nền tảng mục tiêu.

### Bài 19 — `sh -n`, `bash -n`, `zsh -n`, `fish -n` đã đủ chưa?

**Đáp án:** Không. Syntax check chỉ phát hiện một số lỗi parse. Nó **không xác minh** array index, glob unmatched behavior, command substitution output, tool versions, permissions, file encoding, race conditions hay script chạy đúng runtime. Cần **runtime tests** với edge cases trong đúng shell/OS.

### Bài 20 — Thiết kế workflow hỗ trợ Bash/Zsh/Fish trên CI

**Tình huống:** Một đội muốn developer dùng Bash/Zsh/Fish tùy thích, nhưng pipeline cần reproducibility và không được chạy mã từ plugin/profile lạ.

**Đáp án đề xuất:**

1. Đặt business logic trong **một executable/script có interpreter tường minh** (`#!/bin/sh`, `#!/usr/bin/env bash` hoặc chương trình ngoài) và ghi rõ minimum runtime version.
2. Tránh phụ thuộc aliases, prompt, functions và biến chỉ do interactive startup files đặt.
3. Cấp `PATH`, environment và working directory **trong launcher/job** theo allowlist; không import toàn bộ secrets/profile của developer.
4. Tạo wrappers nhỏ cho Bash, Zsh và Fish chỉ khi cần **thay trạng thái của interactive shell**.
5. Viết test riêng cho quoting, arguments có spaces/empty, wildcard không match và filenames đặc biệt.
6. Kiểm tra status của producer/consumer, không chỉ output thành công.
7. Chạy syntax check đúng interpreter, sau đó **runtime tests** cho phiên bản/OS nằm trong support matrix.
8. Tách khác biệt GNU/BSD/BusyBox command flags khỏi khác biệt shell grammar.
9. Không `eval`/`source` output không tin cậy, không dùng `set -U`/profile edits để sửa một CI step.
10. Ghi khả năng rollback và kết quả test; thay đổi shebang hoặc dependency version phải được kiểm tra như thay đổi behavior.

**Tiêu chí đạt:** developer có thể chọn shell tương tác tự do, trong khi CI chạy **một runtime được chỉ định rõ** với đầu vào, đầu ra, mã thoát và môi trường xác định.

## 20. Ghi nhớ

- **Bash, Zsh, Fish không phải ba tên gọi cho cùng một ngôn ngữ.** Chúng có grammar, expansions, arrays và startup behavior khác nhau. Fish không tương thích trực tiếp POSIX/Bourne shell syntax.
- **Shebang và cách gọi interpreter quyết định ai parse script.** `bash file`, `zsh file`, `fish file`, `sh file`, `./file` không tương đương. Interactive shell của người dùng không tự quyết định cú pháp script có interpreter riêng.
- **POSIX `sh` là mục tiêu portability hẹp hơn Bash.** Dùng `#!/bin/sh` chỉ khi code thực sự POSIX và đã được test trên các `sh` implementations quan trọng.
- **Biến và environment khác cú pháp:** Bash/Zsh dùng `NAME=value`, `export`; Fish dùng `set`, ví dụ `set -gx`. `set -e` Bash (errexit) **khác** `set -e NAME` Fish (erase variable).
- **Fish quản lý PATH/list khác chuỗi scalar trong Bash.** Fish có `fish_add_path`/`fish_user_paths` theo version và scope; không đưa cú pháp Fish vào `.bashrc`.
- **Quoting và unquoted expansion có thể thay số arguments.** Bash unquoted scalar chịu splitting/globbing; Zsh mặc định không bật `SH_WORD_SPLIT`; Fish truyền list elements theo rules của Fish.
- **Command substitution:** Bash/Zsh `$(...)`; Fish `(command)`. Cách xử lý newline/list trong output khác nhau; đừng dùng chuỗi newline-delimited cho filenames tùy ý.
- **Unmatched glob:** Bash mặc định thường giữ literal, Zsh `NOMATCH` mặc định báo lỗi, Fish thường báo lỗi với những ngoại lệ context. Recursive glob/hidden files cũng khác.
- **Array index:** Bash bắt đầu `0`, Zsh mặc định `1`, Fish `1`. Đừng port một công thức index mà không test dữ liệu thực.
- **Control flow:** Bash/Zsh `if ...; then ...; fi`, `for ...; do ...; done`, `case ... esac`; Fish `if`/`for`/`switch` kết thúc bằng `end`.
- **Exit status/pipeline:** Bash/Zsh `$?`, Fish `$status`; Bash `PIPESTATUS`, Zsh `pipestatus`, Fish `$pipestatus`. Lưu status ngay trước khi command khác ghi đè.
- **Bash/Zsh process substitution, `[[ ]]`, mảng và `shopt` không phải POSIX sh.** Fish không phải nơi chạy trực tiếp Bash script chỉ vì executable `fish` có trên máy.
- **Startup files có phạm vi khác:** `.bashrc`, `.zshenv`/`.zshrc`, `config.fish`. CI và remote non-interactive sessions không nên phụ thuộc interactive profiles.
- **External tools và hệ điều hành cũng quyết định portability.** GNU/BSD `sed`, `stat`, `find`, filesystem/CRLF/ACL và locale có thể tạo lỗi dù ngữ pháp shell hợp lệ.
- **Thiết kế tốt nhất là core logic có interpreter rõ + wrappers mỏng theo shell khi cần.** Kiểm thử parser, behavior, security và deployment environment thay vì chỉ sửa dấu nháy.

## Tài liệu tham khảo

Các nguồn chính thức cần tra theo **phiên bản được sử dụng**, nhất là khi dùng tính năng tương tác hoặc extensions:

- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.html): quoting, expansions, arrays, redirection, `[[ ]]`, shell environment và startup.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): login/interactive/noninteractive Bash.
- [Zsh Manual — Introduction](https://zsh.sourceforge.io/Doc/Release/Introduction.html): shell Zsh và tài liệu ngôn ngữ.
- [Zsh Manual — Expansion](https://zsh.sourceforge.io/Doc/Release/Expansion.html): parameter/glob expansion, array indexing và options.
- [Zsh Manual — Files](https://zsh.sourceforge.io/Doc/Release/Files.html): `.zshenv`, `.zprofile`, `.zshrc`, `.zlogin` và startup modes.
- [Fish Documentation — Fish for Bash Users](https://fishshell.com/docs/current/fish_for_bash_users.html): mapping grammar, variables, `$status`, command substitution và các khác biệt phổ biến.
- [Fish Documentation — The Fish Language](https://fishshell.com/docs/current/language.html): lists, variables, expansions, control flow, redirections.
- [Fish Documentation — `set`](https://fishshell.com/docs/current/cmds/set.html): local/global/universal/export/erase variable semantics.
- [Fish Documentation — `fish_add_path`](https://fishshell.com/docs/current/cmds/fish_add_path.html): quản lý Fish PATH theo scope/options.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): grammar và behaviors được POSIX yêu cầu cho `sh`.
- [The Open Group — POSIX `sh` Utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/sh.html): chức năng của shell POSIX.

**Kết luận:** Để đạt tính di động, trước tiên hãy chọn **một ngôn ngữ và một hợp đồng môi trường rõ ràng**. Shell tương tác có thể là Bash, Zsh hoặc Fish tùy người dùng; script automation nên chủ động chọn interpreter, giữ ranh giới arguments và xử lý exit status an toàn, rồi kiểm thử trên đúng support matrix thay vì dựa vào sự giống nhau bề ngoài của prompt.
