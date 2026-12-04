# Chọn hợp đồng POSIX hay chỉ rõ một shell cụ thể

> **Chương:** Tính di động  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **hợp đồng thực thi** của một script là gì và vì sao “máy tôi chạy được” chưa phải tính di động.
2. Quyết định khi nào nên chọn **POSIX `sh`** để giảm phụ thuộc, khi nào cần **Bash**, một shell Unix khác hoặc **PowerShell**.
3. Phân biệt **chuẩn POSIX Shell Command Language**, tên executable `sh`, implementation thực tế và phiên bản của chúng.
4. Viết shebang và chọn launcher phù hợp; hiểu sự khác nhau giữa `./script.sh`, `sh script.sh`, `bash script.sh` và `pwsh -File script.ps1`.
5. Nhận biết các Bash extensions như `[[ ... ]]`, `(( ... ))`, `declare -a`, `source`, `<<<`, `<(...)`, `pipefail` để tránh nhầm với POSIX.
6. Dùng các cấu trúc POSIX như `case`, `test`/`[`, `printf`, `. file`, `read -r` và `"$@"` đúng cách.
7. Phân biệt **shell language portability** với **utility portability**: cùng script `/bin/sh` vẫn có thể phụ thuộc GNU-only flags của `sed`, `find`, `xargs` hay `date`.
8. Xem xét working directory, PATH, locale, newline, file encoding, quyền executable và môi trường launcher trong CI/container/service.
9. Xây dựng **ma trận kiểm thử** phù hợp để xác minh contract đã chọn thay vì thử mỗi Bash tương tác.
10. Viết lời cam kết phụ thuộc rõ ràng trong tài liệu và lựa chọn có chủ đích giữa **giữ POSIX**, **nâng lên Bash** hay **viết script PowerShell riêng**.

**Phạm vi:** “POSIX” trong bài nói về các yêu cầu chuẩn cho **shell và utilities liên quan**, không khẳng định mọi Unix hoặc mọi Windows đều cài cùng implementation. “Bash script” nghĩa là chủ động **yêu cầu Bash** cùng những version/features cần thiết. PowerShell là một môi trường scripting riêng với pipeline đối tượng, không phải một implementation của POSIX `sh`.

## 2. Tính di động là một hợp đồng, không phải một tính từ tuyệt đối

Một script có thể chạy trên:

- Máy Linux đang dùng `bash` làm shell tương tác.
- Debian/Ubuntu mà `/bin/sh` thường trỏ tới `dash`.
- Một container Alpine có `/bin/sh` do BusyBox `ash` cung cấp.
- macOS có `/bin/sh` và một `bash` version khác bản Linux của bạn.
- Một host Windows chạy PowerShell 7 hoặc Windows PowerShell 5.1.

Không thể suy rằng **cùng file script** sẽ có cùng ngữ nghĩa ở tất cả môi trường ấy chỉ vì phần mở rộng là `.sh` hay vì tác giả đã chạy thành công một lần.

### 2.1. Năm lớp hợp đồng phải phân biệt

| Lớp | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| **Ngôn ngữ shell** | Parser và builtins nào hiểu script? | POSIX `sh`, Bash, zsh, PowerShell. |
| **Launcher** | Ai thực sự chọn interpreter? | Shebang, `sh file`, cron, Docker `SHELL`, CI runner. |
| **Tiện ích bên ngoài** | Những command/flags nào tồn tại? | POSIX `grep` vs GNU `grep -P`. |
| **Môi trường thực thi** | PATH, locale, cwd, permissions, encoding, filesystem? | `LC_ALL=C`, Windows CRLF, thiếu `awk`. |
| **Ứng dụng được gọi** | CLI, API và protocol có giống nhau? | `curl` version, Java/Python executable, cloud CLI. |

Một script có cú pháp POSIX nhưng yêu cầu `find -maxdepth`, `sed -i` hoặc `date -d` chưa chắc “portable POSIX”: các tiện ích ấy có extensions khác giữa hệ.

### 2.2. Mô hình ba lựa chọn chính

~~~text
                    Bạn muốn script chạy ở đâu?
                              |
                 +------------+-------------+
                 |                          |
          Nhiều Unix-like              Chỉ host có runtime
                 |                     đã quy định sẵn
                 v                          |
       Cần Bash-only feature?              v
           /          \               Chọn runtime cụ thể
         Không         Có              và pin version
          |             |              (Bash/pwsh/...)
          v             v
     POSIX sh       Chỉ rõ Bash
     + POSIX        + version
     utilities      + feature tests
~~~

Khi cần Windows native và pipeline PowerShell, hướng thích hợp thường là **viết script PowerShell với yêu cầu version cụ thể**; việc chuyển trực tiếp cú pháp Bash sang PowerShell không phải “chạy POSIX script trên Windows”.

### 2.3. Nguyên tắc ra quyết định

Chọn POSIX `sh` khi script chủ yếu làm **glue**: gọi lệnh, chuyển tham số, kiểm tra file, tạo pipeline text, xử lý chuỗi cơ bản, cần chạy trên các Unix khác nhau và không cần những Bash extensions.

Chọn Bash khi script thực sự cần **indexed/associative arrays**, `[[ ... ]]`, `=~`, `readarray`, process substitution, `pipefail` hoặc một API Bash cụ thể — và bạn **kiểm soát được việc cài Bash**.

Chọn PowerShell khi đối tượng chạy là **Windows/PowerShell automation**, cần .NET APIs, pipeline đối tượng, CIM/registry/provider hoặc workflow được thiết kế theo `pwsh`. Nếu muốn đa nền tảng qua PowerShell 7, phải ghi **yêu cầu PowerShell 7+** và kiểm thử trên các OS dự kiến.

## 3. POSIX sh thực sự bảo đảm điều gì?

### 3.1. Chuẩn khác implementation

**POSIX Shell Command Language** quy định nhiều thành phần cú pháp, expansions, redirections, builtins và hành vi của shell. POSIX không yêu cầu mọi implementation có tính năng bổ sung giống Bash, và không chuẩn hóa mọi chi tiết hệ điều hành bên ngoài shell.

Các implementation có thể được gọi là `sh`:

| Shell | Mối quan hệ với POSIX | Lưu ý |
|---|---|---|
| `dash` | Thiết kế nhỏ, tập trung chạy POSIX shell scripts | Không hỗ trợ arrays, `[[` và nhiều Bashisms. |
| BusyBox `ash` | Shell nhỏ cho hệ thống tối giản | Feature set phụ thuộc BusyBox version/build. |
| `bash` | Có thể thực thi cú pháp POSIX cùng nhiều extensions | Khi được gọi dưới tên `sh`, một số chế độ khởi tạo khác; vẫn không dùng để biện minh cho Bashisms. |
| `ksh` và biến thể | Hỗ trợ phần lớn POSIX cùng extensions riêng | Không suy toàn bộ Bash extensions hoạt động. |
| `zsh` | Shell phong phú với nhiều chế độ tùy chọn | Bash grammar/expansion không tương đương trực tiếp. |
| PowerShell | Không phải POSIX shell | Dùng parser, cmdlets, pipeline objects và variable syntax riêng. |

**Không kiểm tra khả năng POSIX bằng cách chỉ chạy `bash script.sh`.** Bash chấp nhận nhiều cú pháp không thuộc POSIX, khiến test dễ cho kết quả dương tính giả.

### 3.2. POSIX là hợp đồng của code, không phải tên file

~~~sh
#!/bin/sh
printf '%s\n' 'hello'
~~~

Đoạn này dùng cú pháp thông dụng trong POSIX sh. Nhưng chỉ cần thêm:

~~~bash
#!/bin/sh
values=(one two three)   # Bash array syntax: không thuộc POSIX sh.
printf '%s\n' "${values[0]}"
~~~

thì nội dung đã tự mâu thuẫn: shebang khai báo POSIX-style `sh`, trong khi script lại đòi Bash arrays. Một số máy vẫn chạy được nếu `/bin/sh` là Bash, nhưng qua `dash` sẽ lỗi.

### 3.3. Chuẩn không bảo đảm toàn bộ các utilities được cài

Ngay cả khi `printf`, `test` và `case` viết đúng POSIX, script vẫn có thể thất bại vì host không cung cấp `curl`, `git` hoặc `python3`. Những công cụ ngoài POSIX shell contract phải được **liệt kê như dependencies riêng**, có minimum version hoặc capability test.

### 3.4. “Portable” phải có tập nền tảng được tuyên bố

Một README tốt nói:

~~~text
Interpreter: POSIX-compatible /bin/sh
External tools: POSIX awk, sed, grep, sort, printf
Data: UTF-8 input; filenames without newline for this particular workflow
Validated hosts: selected Linux distro images + macOS version in CI
No GNU-only utility flags
~~~

Nó tốt hơn phát biểu không kiểm chứng kiểu “portable trên mọi máy có terminal”.

## 4. Ai thực sự chọn shell? Shebang và lệnh gọi

### 4.1. Shebang là quy ước thực thi file trên hệ có hỗ trợ

Trên nhiều Unix-like, hai byte đầu file `#!` cho hệ điều hành biết interpreter khi **thực thi file như chương trình**:

~~~sh
#!/bin/sh
printf '%s\n' 'POSIX script'
~~~

Hoặc chọn Bash:

~~~bash
#!/usr/bin/env bash
printf '%s\n' 'Bash script'
~~~

Cơ chế `#!` được Unix-like hỗ trợ rộng rãi, nhưng chi tiết **shebang parsing/đường dẫn interpreter** không phải do POSIX Shell Command Language quy định toàn bộ. Tránh shebang có nhiều arguments mà kỳ vọng mọi OS xử lý giống nhau.

### 4.2. Bốn cách gọi script không giống nhau

| Cách gọi | Ai diễn giải script? | Hệ quả |
|---|---|---|
| `./task.sh` | OS launcher theo shebang nếu executable và hệ hỗ trợ | Tôn trọng interpreter path trong shebang. |
| `sh task.sh` | Executable `sh` caller chỉ định | Shebang không chọn parser; Bashisms có thể hỏng. |
| `bash task.sh` | Bash caller chỉ định | Có thể chạy Bashisms dù shebang ghi `#!/bin/sh`. |
| `. ./task.sh` | Source trong shell hiện tại | Có thể sửa biến, thư mục hiện tại của caller. |

Một file có `#!/usr/bin/env bash` vẫn có thể lỗi nếu được gọi bằng `sh task.sh`. **Caller quyết định** nếu nó chỉ rõ một interpreter.

### 4.3. Extension không chọn parser

`.sh` là quy ước tên file, không phải một parser bắt buộc. File `task` không có extension vẫn có thể có shebang. Trên Windows, `.ps1` thuộc PowerShell, không được diễn giải như POSIX sh.

### 4.4. /bin/sh so với /usr/bin/env bash

`#!/bin/sh` nhắm tới POSIX-like shell tại đường dẫn truyền thống trên nhiều Unix. Nó không hàm ý Windows native có `/bin/sh`.

`#!/usr/bin/env bash` nhờ `env` tìm Bash qua `PATH`, hữu ích khi Bash cài ở vị trí khác. Đổi lại nó phụ thuộc `/usr/bin/env`, PATH, executable tên Bash và **version thực sự được tìm thấy**. Nếu deployment kiểm soát `/bin/bash`, có thể dùng interpreter path tuyệt đối và tài liệu hóa.

### 4.5. Quyền execute và lệnh gọi qua interpreter

`./task.sh` trên Unix thường cần executable permission; `sh task.sh` chỉ cần interpreter đọc được file nên không nhất thiết cần executable bit. Chỉ `chmod +x` đúng file được phép sửa, không làm hàng loạt trên workspace.

### 4.6. CRLF, BOM và shebang

Shebang với CRLF có thể khiến loader tìm interpreter có ký tự carriage return trong path; UTF-8 BOM trước `#!` có thể ngăn nhận shebang. Khi thấy `bad interpreter`, xem raw bytes bằng `od -An -tx1`, rồi chỉ chuyển line endings của file được phép sửa sang LF/UTF-8 không BOM nếu toolchain yêu cầu.

### 4.7. CI, Docker và cron có thể bỏ qua shebang

CI runner có thể wrap script trong Bash/sh/PowerShell; Docker shell form `RUN command` / `CMD command` dùng shell mặc định của image/cấu hình, còn exec form gọi executable trực tiếp. Cron có thể chọn shell theo cấu hình và `SHELL=...`. Hãy kiểm tra **launcher thật sự** thay vì chỉ đọc shebang.

## 5. Tập cú pháp POSIX sh nên ưu tiên

### 5.1. Gán biến, quoting và printf

~~~sh
#!/bin/sh
name='Minh An'
printf 'Xin chao %s\n' "$name"
~~~

Gán biến không có dấu cách quanh `=`. Nên quote expansions có thể chứa khoảng trắng, glob hoặc chuỗi rỗng. `printf` thích hợp hơn `echo` nếu input có `-n` hoặc backslash, hoặc output phải ổn định.

### 5.2. if/test/case

~~~sh
if [ -f "$path" ]; then
    printf '%s\n' 'regular file'
elif [ -d "$path" ]; then
    printf '%s\n' 'directory'
else
    printf '%s\n' 'other or missing'
fi

case "$mode" in
    dev|test|prod) : ;;
    *) printf '%s\n' 'invalid mode' >&2; exit 2 ;;
esac
~~~

`[ ... ]` là dạng của `test` với argument parsing riêng; cần khoảng trắng giữa `[`, operands và `]`. `case` hỗ trợ shell-pattern matching mà không cần `[[...]]`.

### 5.3. for/while và arithmetic expansion

~~~sh
for item in first second third; do
    printf 'item=%s\n' "$item"
done

count=0
while [ "$count" -lt 3 ]; do
    printf 'count=%s\n' "$count"
    count=$((count + 1))
done
~~~

`$((...))` là **POSIX arithmetic expansion**. Đừng nhầm với Bash arithmetic **command** `((...))` dùng như một lệnh riêng.

### 5.4. Functions và scope

~~~sh
print_stage() {
    stage=$1
    printf 'stage=%s\n' "$stage"
}
print_stage 'test'
~~~

Trong ví dụ, `stage` là shell variable thường, có thể ảnh hưởng biến cùng tên ngoài function. POSIX **không bảo đảm keyword `local`**. Khi cần cô lập assignment/cwd, cân nhắc một function có body là subshell:

~~~sh
show_stage() (
    stage=$1
    printf 'stage=%s\n' "$stage"
)
~~~

Subshell không truyền ngược thay đổi cho caller; xem xét chi phí và cách xử lý exit status.

### 5.5. Source file bằng dấu chấm

~~~sh
. ./trusted-config.sh
~~~

POSIX có special builtin `.`. Bash cũng có `source` nhưng `source` **không thuộc POSIX sh**. Chỉ dot-source file đã tin cậy vì thao tác này **thực thi shell code trong process hiện tại**, không phải parse dữ liệu config vô hại.

### 5.6. Truyền positional parameters nguyên vẹn

~~~sh
for arg do
    printf 'arg=<%s>\n' "$arg"
done

some_tool "$@"
~~~

Dạng `for arg do ... done` lặp positional parameters. `"$@"` giữ đúng mỗi argument riêng, kể cả spaces/empty strings; còn `$*` và unquoted `$` expansions dễ bị word splitting hoặc pathname expansion. `some_tool` trong code trên chỉ minh họa cú pháp; cần executable tồn tại trước khi chạy.

### 5.7. Standard redirections

~~~sh
printf '%s\n' 'message' >&2
# Ví dụ cú pháp, không chạy trên file có dữ liệu quan trọng:
# some_command >stdout.log 2>stderr.log
~~~

POSIX hỗ trợ `>`, `>>`, `<`, `2>`, `2>&1` và here-documents. Thứ tự redirections có ý nghĩa. Không tự cho mọi shell hỗ trợ `&>` (Bash extension).

## 6. Khi chọn Bash: dùng được nhiều hơn, phải nói rõ phụ thuộc

### 6.1. Những Bash extensions dễ bị vô tình dùng trong script POSIX

| Bash feature | Ví dụ Bash | Thay thế hoặc hướng POSIX |
|---|---|---|
| Conditional `[[ ... ]]` | `[[ $x == a* ]]` | `case "$x" in a*) ... ;; esac`. |
| Regex `=~` | `[[ $x =~ ^[a-z]+$ ]]` | Dùng `case` nếu pattern đơn giản; công cụ regex được tài liệu hóa nếu phức tạp. |
| Indexed arrays | `a=(one two)` và `${a[0]}` | Positional parameters `set --` nếu chỉ cần một danh sách; hoặc cấu trúc dữ liệu khác. |
| Associative arrays | `declare -A map` | Text/map utility hoặc chọn rõ Bash 4+. |
| Arithmetic command | `(( count++ ))` | `count=$((count + 1))`. |
| Here-string | `cmd <<< "$data"` | `printf '%s\n' "$data" | cmd`, xem newline/protocol. |
| Process substitution | `diff <(cmd1) <(cmd2)` | File tạm có kiểm soát hoặc thiết kế pipeline khác. |
| Source alias | `source ./config.sh` | `. ./config.sh`. |
| Local variables | `local x=1` | Không được POSIX bảo đảm; cô lập bằng subshell/đổi thiết kế. |
| Read arrays | `mapfile -t rows` | POSIX `while IFS= read -r line` streaming. |
| Pipefail | `set -o pipefail` | POSIX không bắt buộc; tách bước/ghi nhận statuses hoặc chọn Bash. |
| Extended globs | `shopt -s extglob` | Không chuẩn POSIX; thay pattern/logic. |
| Bash-specific substitution | `${str//old/new}` | POSIX có `${var#pattern}`, `${var%pattern}`, `${var:-default}`, nhưng không có thay toàn bộ theo cú pháp này. |

**Lưu ý:** Cùng một dấu `[[` có thể được ksh/zsh hỗ trợ theo cách riêng, nhưng điều đó **không biến nó thành POSIX** hoặc thành bằng chứng mọi shell cho kết quả giống nhau.

### 6.2. Kiểm tra Bash version bằng hợp đồng rõ

Nếu ứng dụng thật sự cần associative arrays:

~~~bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

declare -A colors=([ok]=green [bad]=red)
printf '%s\n' "${colors[ok]}"
~~~

Đoạn này **cố ý không portable POSIX**. Nó portable **trong phạm vi những host có Bash 4+ và tính năng cần dùng**. Không kết luận macOS mặc định có Bash 4+ hoặc mọi container đều cài Bash; kiểm tra deployment thật.

### 6.3. Dùng Bash nhưng vẫn cần pin các công cụ khác

Chọn `#!/usr/bin/env bash` không làm `sed -i`, `date -d` hoặc GNU `find -printf` tự xuất hiện trên macOS/BSD. Hợp đồng **Bash parser** và hợp đồng **external utilities** là hai lớp tách biệt.

### 6.4. Bash invoked as sh không làm script thành POSIX

Bash có các chế độ tương thích POSIX khi được gọi dưới tên `sh` hoặc bật POSIX mode, song vẫn có extensions/các hành vi không phải contract portable chung. Chạy một script bằng Bash ở POSIX mode chỉ là **một phép thử**, không thay thế test dưới dash/ash và rà soát POSIX spec.

### 6.5. Không sử dụng phát hiện shell thiếu căn cứ

Không dựa trên `$SHELL` để quyết định cú pháp hiện tại: biến này thường mô tả **login shell đã cấu hình**, không nhất thiết là interpreter đang thực thi script. Với Bash có `BASH_VERSION` và `BASH_VERSINFO` nhưng chúng là **biến đặc thù của Bash**, nên chỉ truy cập trong script đã yêu cầu Bash, hoặc dùng feature detection cực kỳ thận trọng.

## 7. Quoting và expansions: lỗi di động thường ẩn ở dữ liệu

### 7.1. Word splitting và glob expansion

~~~sh
#!/bin/sh
name='Bao cao 2026.txt'
printf 'name=<%s>\n' "$name"
# Gọi tool thật cần quote:
# some_tool -- "$name"
~~~

`"$name"` biểu diễn một argument duy nhất. `$name` không quote có thể chia thành nhiều từ dựa theo `IFS` rồi pathname expansion; lỗi có thể không xuất hiện với input mẫu không có spaces.

### 7.2. Positional arguments giữ nguyên với "$@"

~~~sh
#!/bin/sh
printf 'argc=%s\n' "$#"
for arg do
    printf 'argument=[%s]\n' "$arg"
done
~~~

Dùng `"$@"` khi forward argv: `target "$@"`. Dùng `"$*"` gộp tất cả đối số thành một string (phân cách theo `IFS`), nên không thể coi tương đương khi có nhiều arguments/empty strings.

### 7.3. Parameter expansion POSIX

~~~sh
mode='test'
printf 'mode=%s\n' "${mode:-dev}"
printf 'length=%s\n' "${#mode}"
file='/tmp/report.log'
printf 'basename=%s\n' "${file##*/}"
printf 'extension=%s\n' "${file##*.}"
~~~

`${var:-word}`, `${var:=word}`, `${var:+word}`, `${var:?message}`, `${var#pattern}`, `${var##pattern}`, `${var%pattern}` và `${var%%pattern}` thuộc POSIX. Nhưng cách tính `${#var}` phụ thuộc locale và cách shell xử lý characters, không nhất thiết là số byte UTF-8.

### 7.4. Dùng command substitution đúng giới hạn

~~~sh
value=$(printf '%s\n' 'hello')
printf 'value=%s\n' "$value"
~~~

`$(...)` là POSIX; dạng dùng backticks cũ khó quote/nest nên nên tránh. Command substitution loại bỏ **các newline cuối** của output; shell variables không phải container dữ liệu binary/NUL đáng tin. Muốn byte-exact streaming thì dùng pipe/file/process API phù hợp, không đưa binary vào shell variable.

### 7.5. Here-document có quoting delimiter

~~~sh
name='Lan'
cat <<'END_TEXT'
Variable name stays literal: $name
END_TEXT
~~~

Nếu delimiter được quote, nội dung không được parameter/command/arithmetic expansion theo những quy tắc tương ứng; khi không quote, các expansions có thể chạy. Đừng viết here-doc chứa string không tin cậy rồi tùy tiện bỏ quote delimiter.

### 7.6. Path có dấu gạch ngang và "--"

~~~sh
# Tên file bắt đầu dấu '-' cần xử lý như dữ liệu, không phải option:
# tool -- "$filename"
~~~

`--` phổ biến và được nhiều utilities hỗ trợ làm dấu kết thúc options, nhưng **không phải mọi command/implementation đều chấp nhận nó**. Trong shell POSIX, cách chắc chắn với file tương đối đầu dấu `-` thường là dùng path dạng `./-name` hoặc được cung cấp bằng đường dẫn đầy đủ; cần kiểm tra command cụ thể.

## 8. Biến, phạm vi và process environment

### 8.1. Shell variable khác exported environment

~~~sh
(
    DEMO_PORTABILITY_VAR='from-shell'
    /bin/sh -c 'printf "child-before=<%s>\n" "${DEMO_PORTABILITY_VAR-unset}"'
    export DEMO_PORTABILITY_VAR
    /bin/sh -c 'printf "child-after=<%s>\n" "${DEMO_PORTABILITY_VAR-unset}"'
)
~~~

Nếu tên biến không tồn tại/export sẵn ngoài lab, child trước `export` thường thấy missing, sau `export` thấy value. Các thay đổi nằm trong subshell và không tự truyền ngược tới shell cha.

### 8.2. local không phải portable POSIX

Trong Bash:
~~~bash
show() {
    local scratch=one
    printf '%s\n' "$scratch"
}
~~~

Nhưng POSIX không bắt buộc có keyword `local`. Nếu bắt buộc giữ biến local trong mỗi function, **chọn Bash và ghi yêu cầu**; đừng chỉ thay shebang thành `#!/bin/sh` rồi hy vọng implementation hỗ trợ.

### 8.3. Subshell để cô lập cwd/environment changes

~~~sh
(
    cd /tmp || exit 1
    printf 'subshell-cwd=%s\n' "$(pwd)"
)
printf 'parent-cwd=%s\n' "$(pwd)"
~~~

Đây là ví dụ đọc/di chuyển thư mục trong subshell, không tạo hoặc xóa file. Trong môi trường không có `/tmp`, thay bằng thư mục demo có thật. Parent không bị thay cwd bởi `cd` trong subshell.

### 8.4. unset, readonly, export

`export`, `readonly` và `unset` là POSIX shell builtins. Nhưng `readonly` làm tên biến không thể sửa/unset trong shell; không dùng để minh họa lên các biến hệ thống quan trọng như `PATH` hoặc `HOME` trong phiên thực. Nếu cần kiểm thử, làm trong child/subshell riêng.

### 8.5. PATH và shell startup khác nhau giữa contexts

`PATH` quyết định external command lookup theo environment của **process đích**. Interactive profile có thể đặt aliases/functions, còn CI, cron hoặc service có thể không đọc các file đó. `BASH_ENV` có thể ảnh hưởng Bash non-interactive; một shell POSIX khác có startup rules khác. Đừng “sửa” portable script bằng cách source toàn bộ user profile.

## 9. Điều kiện và so sánh: [ ] khác [[ ]]

### 9.1. test/[ theo POSIX, [[ theo Bash/ksh/zsh

~~~sh
#!/bin/sh
if [ "$mode" = "prod" ]; then
    printf '%s\n' 'production mode'
fi
~~~

Đây là cú pháp POSIX; dấu `=` là so sánh chuỗi với `test`. Hình thức:
~~~bash
if [[ $mode == prod ]]; then
    printf '%s\n' 'production mode'
fi
~~~
là Bash/ksh-style, **không hợp đồng POSIX sh**. Trong `[[...]]` Bash có quy tắc parsing, quoting và pattern matching khác `[... ]`; thay dấu ngoặc không nhất thiết bảo toàn ngữ nghĩa.

### 9.2. Tránh test biểu thức ghép phức tạp bằng -a/-o

~~~sh
# Không nên phụ thuộc vào độ ưu tiên khó đọc:
# [ "$a" = x -a "$b" = y ]
# Dùng các phép thử tách biệt:
if [ "$a" = x ] && [ "$b" = y ]; then
    printf 'both matched\n'
fi
~~~

POSIX khuyến nghị cách rõ ràng bằng `&&`, `||`, các `test` riêng khi cần tránh sự mơ hồ của số lượng arguments và operators. Dùng quote variables để giảm lỗi khi giá trị empty hoặc trông giống operator.

### 9.3. Pattern matching với case không phải regex

~~~sh
case "$file" in
    *.txt) printf 'text file\n' ;;
    *.csv) printf 'csv file\n' ;;
    *) printf 'other file\n' ;;
esac
~~~

`case` dùng **shell patterns**, không phải regular expressions. Dấu `*` phù hợp nhiều ký tự, nhưng `+` và `?` trong regex không mang nghĩa y hệt mọi nơi. Nếu cần regex phức tạp, khai báo dependency `grep`/`awk` và kiểm tra tính tương thích regex engine.

### 9.4. So sánh số nguyên

~~~sh
n=12
if [ "$n" -ge 10 ]; then
    printf 'at least ten\n'
fi
~~~

Đảm bảo input thực sự là integer hợp lệ. Nếu `n=abc`, kết quả có thể là lỗi của `test` (exit nonzero) chứ không phải false theo nghiệp vụ. Nên validate trước khi so sánh số và phân biệt **invalid input** với một điều kiện bình thường không thỏa.

## 10. Vòng lặp đọc file: IFS, read -r và pipeline subshell

### 10.1. Không viết for item in $(cat file)

~~~sh
# Mẫu NGUY HIỂM khi dữ liệu có whitespace/glob:
# for item in $(cat input.txt); do ...; done
~~~

Kết quả command substitution bị loại trailing newlines, sau đó word splitting và pathname expansion có thể phá input. Shell không phù hợp để giữ binary/NUL; khi cần xử lý file theo dòng, ưu tiên `read` có kiểm soát hoặc utilities chuyên dụng.

### 10.2. Mẫu POSIX để đọc từng dòng

~~~sh
#!/bin/sh
# Ví dụ này chỉ đọc file input bạn chỉ rõ, không tạo output file.
input_file=$1
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=<%s>\n' "$line"
done < "$input_file"
~~~

`IFS=` ngăn `read` trim leading/trailing IFS whitespace; `-r` giữ backslash literal; nhánh `|| [ -n "$line" ]` xử lý dòng cuối không kết thúc bằng newline. Cần chọn encoding phù hợp và không dùng script này cho binary data hoặc file có NUL.

### 10.3. Pipeline làm subshell có thể mất biến

~~~sh
count=0
printf '%s\n' a b | while IFS= read -r item; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
~~~

Theo POSIX, các command trong multi-command pipeline có subshell environment; một số implementation mở rộng có thể thực thi phần tử cuối trong current shell. **Không dựa vào việc `count` được cập nhật ở shell cha**; kết quả có thể khác giữa các shell/modes.

Nếu cần `count` ngoài loop, đọc bằng redirection từ file, hoặc thiết kế để loop tự in kết quả qua stdout:
~~~sh
# POSIX với một file đầu vào được cho:
count=0
while IFS= read -r item || [ -n "$item" ]; do
    count=$((count + 1))
done < "$input_file"
printf 'count=%s\n' "$count"
~~~

Lưu ý: `input_file` phải là đường dẫn hợp lệ được kiểm soát; không dùng redirection `<` lên file quan trọng nếu command của loop có side effects không được phép.

### 10.4. Phân biệt while-read với readarray

`readarray`/`mapfile` là Bash builtins; khi cần giữ danh sách lớn trong RAM có thể chọn Bash có chủ đích, còn POSIX sh thường thuận lợi hơn khi xử lý dòng **streaming** không cần arrays.

### 10.5. NUL-separated file names không phải POSIX sh portable tổng quát

File names Unix có thể chứa newline, và tên file bất kỳ không nên được parse an toàn bằng dòng text. Nhiều hệ GNU/BSD có `find -print0` và `xargs -0`, nhưng cặp options không nằm trong mọi phiên bản POSIX cơ sở. Shell variables POSIX không lưu NUL; nếu muốn xử lý **mọi tên file có thể có**, hãy chọn tool/language/feature set được tài liệu và test riêng trên các hệ mục tiêu.

## 11. Pipeline, redirection và exit status

### 11.1. POSIX pipeline status thường là phần tử cuối

~~~sh
# Ví dụ shell bất kỳ:
false | true
printf 'pipeline-exit=%s\n' "$?"
~~~

Theo POSIX, khi không có `!` đảo logic, exit status pipeline tương ứng **command cuối cùng**. Vì `true` là command cuối, dòng in thường là `0` dù `false` thất bại.

### 11.2. pipefail là extension cần chỉ rõ

Bash hỗ trợ:
~~~bash
set -o pipefail
false | true
printf 'pipeline-exit=%s\n' "$?"
~~~

Với Bash `pipefail` bật, status pipeline phụ thuộc vào command bên phải nhất thất bại hoặc 0 nếu tất cả thành công. **Không đặt `set -o pipefail` vào script khai báo POSIX sh** nếu bạn đòi khả năng tương thích shell POSIX cũ; shell có thể báo option không hợp lệ và ngừng chạy. Một số shell khác hỗ trợ extension tương tự nhưng đó không phải lời bảo đảm portable giữa implementations/versions.

### 11.3. Nếu cần status từng bước, tách steps

~~~sh
#!/bin/sh
if ! first_step >first_output.txt; then
    printf 'first_step failed\n' >&2
    exit 1
fi

if ! second_step <first_output.txt; then
    printf 'second_step failed\n' >&2
    exit 1
fi
~~~

Đây là **ví dụ logic**, không tự chạy vì nó tạo file `first_output.txt`; trong chương trình thật hãy dùng path tạm duy nhất với cleanup và quản lý overwrite. Tách steps giúp kiểm tra từng status nhưng đổi đặc tính streaming và có thể tăng disk usage; nếu cần giữ pipeline hiệu năng cao và strict failure semantics, **chọn Bash rõ ràng**.

### 11.4. Pipe stdout và stderr không tự trộn

~~~sh
# Thứ tự redirect khác nhau:
# command >out.log 2>&1  # stdout và stderr vào out.log
# command 2>&1 >out.log  # stderr giữ đích stdout trước đó
~~~

Đây là POSIX redirection semantics, phụ thuộc thứ tự từ trái sang phải. Đừng dùng `&>` trừ khi chọn Bash/ksh/implementation hỗ trợ riêng. Ghi file logs cần kiểm tra quyền và tránh ghi đè path nhạy cảm.

### 11.5. Quên drain pipe có thể gây treo

Khi một ứng dụng Java/Python/Node/.NET gọi shell command và redirect stdout/stderr thành pipes, pipe buffer có giới hạn; nếu parent chờ child exit mà không đọc, child có thể block khi write. Đây là vấn đề OS/runtime I/O, **không tự biến mất** vì script tuân thủ POSIX. Thiết kế parent phải drain/redirect streams và đặt timeout phù hợp.

## 12. Lỗi, set -e, trap và cleanup: không đánh đồng các shell

### 12.1. set -e không phải exception handler toàn diện

~~~sh
#!/bin/sh
set -eu
run_step
printf 'finished\n'
~~~

`set -e` khiến shell thoát trong nhiều trường hợp command thất bại, nhưng có **ngoại lệ** đối với conditional contexts, AND/OR lists, pipelines, negation, functions và command substitutions. Các shell có lịch sử và chi tiết khác nhau; không dùng `set -e` như bảo chứng rằng mọi failure đều được bắt.

Tốt hơn, tại ranh giới nghiệp vụ:
~~~sh
if ! run_step; then
    printf 'run_step failed\n' >&2
    exit 1
fi
~~~

Trong code thật nên giữ exit status gốc hoặc log lỗi đã lọc nếu cần chẩn đoán. Đặc biệt, `! command` đảo exit status nên cần hiểu cách nó tương tác với `$?`.

### 12.2. set -u và biến rỗng

`set -u` có thể làm script lỗi khi expansion của biến chưa được đặt; nhưng một số expansions có fallback `${var:-default}` hoặc kiểm tra presence `${var+x}` được thiết kế để dùng khi biến thiếu. Đừng chỉ thêm `set -eu` rồi bỏ qua kiểm thử missing/empty argument.

### 12.3. trap và signal handling không hoàn toàn giống nhau

~~~sh
cleanup() {
    printf 'cleanup requested\n' >&2
}
trap cleanup 0
~~~

POSIX cho phép traps và tên signal theo quy tắc, nhưng behavior với subshell, inherited traps, job control và platform signals có khác biệt. `trap ... 0` thực hiện action khi shell exit bình thường (và trong một số đường kết thúc); nó không chạy sau các sự kiện không thể trap như SIGKILL.

### 12.4. Không gán cleanup nguy hiểm cho trap

Nếu script tạo file tạm, đặt cleanup rõ với **đường dẫn duy nhất do script sở hữu**. Không sử dụng:
~~~sh
# KHÔNG chạy ví dụ xấu:
# trap 'rm -rf "$HOME"' EXIT
~~~

Ngay cả `trap ... EXIT` cũng không phải cấu trúc portable theo mọi shell giống nhau về syntax/timing; hình thức số `0` là cách biểu diễn phổ biến theo POSIX. Trong Bash, `EXIT` được hỗ trợ; kiểm tra requirement của script.

### 12.5. Tín hiệu là OS interface, không phải “Bash feature”

Trên Unix, `SIGTERM`, `SIGINT`, `SIGKILL` thuộc tín hiệu hệ điều hành, nhưng script không nên dựa vào số signal thô hay exit status dạng `128+n` như một contract portable tuyệt đối giữa mọi shell. Theo POSIX, ứng dụng kết thúc do signal có status lớn hơn 128; công thức cụ thể và mã exit đầy đủ có khác biệt.

## 13. Shell POSIX không bảo đảm flags của external utilities

### 13.1. Phân biệt ngữ pháp shell với lệnh tiện ích

Ví dụ:
~~~sh
#!/bin/sh
find . -maxdepth 1 -type f -print
~~~

Shell syntax này không có Bashism, nhưng `-maxdepth` không phải lựa chọn có ở mọi implementation `find` POSIX truyền thống. Do đó viết `#!/bin/sh` **không làm toàn lệnh portable**.

### 13.2. Bảng các extensions dễ bắt gặp

| Tool | Cú pháp thường thấy trên Linux/GNU | Vấn đề khi chuyển môi trường | Hướng xử lý |
|---|---|---|---|
| `sed` | `sed -i 's/a/b/' file` | GNU/BSD `-i` khác cách nhận backup suffix; không thuộc contract POSIX cơ sở | Xuất sang file tạm an toàn rồi thay theo quy trình, hoặc pin GNU sed. |
| `grep` | `grep -P 'regex'` | PCRE flag không có ở mọi grep | Chọn BRE/ERE chuẩn nếu đủ, hoặc dependency hỗ trợ PCRE. |
| `find` | `-maxdepth`, `-printf` | Không portable trên mọi POSIX find | Điều chỉnh logic hoặc công bố GNU/BusyBox variant. |
| `xargs` | `-0`, `-r` | Mức hỗ trợ phụ thuộc phiên bản/hệ | Pin version hoặc chọn API xử lý filename thay thế. |
| `date` | `date -d 'yesterday'` | GNU date khác BSD/macOS | Dùng runtime xử lý thời gian có contract rõ. |
| `readlink` | `readlink -f` | Không thống nhất trên mọi Unix | Giải quyết paths bằng API phù hợp hoặc pin variant. |
| `stat` | `stat -c '%s' file` | GNU stat khác BSD stat `-f` | Dùng CLI flags theo nền tảng đã nhận diện. |
| `sort` | `sort -V` | Version sort có thể là extension | Chọn normalized data representation hoặc pin coreutils. |
| `head` | `head -c N` | Byte-count option không bảo đảm mọi POSIX utility version | Xác minh POSIX edition và target utilities. |
| `mktemp` | `mktemp -d` | Rất phổ biến nhưng không nên suy mọi OS POSIX cơ sở có | Kiểm tra hiện diện và tính năng, hoặc dùng API tạo tempfile. |

Đừng tự kết luận tất cả các GNU options trong bảng “không hỗ trợ trên BSD”: nhiều hệ hỗ trợ **một số** nhưng không hỗ trợ những option khác. Hợp đồng phải mô tả **tập flags cụ thể bạn dùng**, không gom mọi utility của một OS vào một nhãn.

### 13.3. GNU grep -E khác với lựa chọn regex engine

~~~sh
printf '%s\n' 'abc123' | grep -E '^[[:alpha:]]+[[:digit:]]+$'
~~~

`grep -E` và POSIX ERE phù hợp cho nhiều regex cơ bản, trong khi `grep -P` yêu cầu PCRE semantics của một implementation hỗ trợ. Các character classes như `[[:alpha:]]` có thể phụ thuộc locale; đặt `LC_ALL=C` khi cần test byte/ASCII deterministic.

### 13.4. sed -i và nguy cơ ghi đè file

Thay nội dung **in-place** làm thay đổi file ngay; ngoài tính di động của flags còn có rủi ro mất dữ liệu. Một workflow có thể thiết kế đọc file nguồn, ghi file tạm riêng trong cùng filesystem (tạo path an toàn), validate rồi đổi tên bằng API/command phù hợp. Nhưng không tự cho mọi thao tác rename là atomic trên mọi filesystem, và cần xử lý ownership/permissions/ACL/metadata.

### 13.5. Độ dài công cụ không chỉ có version string

Một executable tên `awk` có thể là `mawk`, `nawk`, `gawk`, BusyBox awk hoặc variant khác. Trong nhiều trường hợp nên viết theo **POSIX awk** khi cần di động, thay vì dựa GNU awk extensions như `gensub()`. Nếu cần extension, ghi `gawk` như dependency và kiểm thử version.

### 13.6. "--" và option parsing không nhất quán

Nhiều utilities hiểu `--` để kết thúc option parsing, nhưng phải đọc contract của **command cụ thể**. Đừng dùng `--` như phép biến đổi thần kỳ cho mọi chương trình. Với filename bắt đầu `-`, có thể chọn path prefix `./` nếu command nhận pathname theo cách thông thường.

### 13.7. Khi nào cần pin GNU coreutils?

Khi code thật sự dựa vào hàng loạt extensions GNU và target OS có thể cài GNU toolchain, có thể **công bố yêu cầu GNU coreutils/findutils/grep/sed version cụ thể** thay vì viết workaround dài, khó kiểm tra. Đây vẫn là lựa chọn hợp đồng rõ ràng, dù phạm vi di động hẹp hơn.

## 14. Locale, encoding và text processing

### 14.1. LC_ALL có thể thay đổi cùng một lệnh

~~~sh
LC_ALL=C sort <<'DATA'
B
a
A
DATA
~~~

Đây là thao tác không ghi file; kết quả sắp xếp theo `C` locale thường khác collation của một UTF-8 locale theo ngôn ngữ tự nhiên. `LANG`, `LC_COLLATE`, `LC_CTYPE` và `LC_ALL` điều chỉnh các nhóm hành vi khác nhau; đừng giả định mọi host có `C.UTF-8`.

### 14.2. POSIX contract không chỉ định Unicode grapheme counting

`wc -c` đếm byte; `wc -m` trên utilities hỗ trợ theo chuẩn là characters theo locale, **không phải grapheme clusters**. Một tên file “nhìn như một ký tự” có thể gồm nhiều Unicode code points; shell string length không phải display width của terminal.

### 14.3. UTF-8 và terminal rendering là hai lớp

Một script có thể tạo byte UTF-8 hợp lệ nhưng console/terminal hiển thị sai do encoding/locale/font ở đầu nhận. Chỉ định encoding tường minh nếu CLI/API cho phép; không dùng `LC_ALL=C` cho pipeline cần xử lý tiếng Việt theo Unicode mà không kiểm chứng.

### 14.4. Chuỗi newline Windows/Unix

Script `.sh` lưu CRLF có thể làm shebang hoặc parser khác đi; PowerShell và nhiều text editors hỗ trợ CRLF nhưng đó không phải chứng cứ POSIX shell sẽ bỏ qua CR trong mọi nơi. Trong repository, chọn line ending cho shell scripts, kiểm thử trên image/runner đích và review byte-level khi có `^M` hay `bad interpreter`.

### 14.5. Tên file và chuỗi cần xem là dữ liệu

Không dùng `for f in $(ls)`; nó chia word dựa whitespace, nhầm filenames có spaces/newlines, và output `ls` dành cho con người. Với POSIX shell, dùng pathname expansion `for f in ./*; do ...` nếu glob phù hợp, nhưng nhớ trường hợp **không có match**: pattern có thể giữ nguyên literal tùy shell; cần kiểm tra:
~~~sh
for file in ./*; do
    [ -e "$file" ] || [ -L "$file" ] || continue
    printf 'found path=<%s>\n' "$file"
done
~~~

Việc `[ -L ... ]` được các POSIX editions hiện đại mô tả cho symbolic links; nếu target spec rất cũ, xác minh khả năng test. **Không** xem cách in path theo dòng này là encoding an toàn để trao đổi mọi tên file có newline giữa processes.

## 15. Filesystem, đường dẫn và quyền

### 15.1. Slash/backslash là cú pháp platform

Unix-like thông thường dùng `/` làm separator; Windows native paths có `C:\...` và `\\server\share`. PowerShell chấp nhận nhiều biểu thức path qua provider APIs, nhưng Windows commands không có nghĩa là Bash sẽ hiểu đường dẫn Windows, hoặc ngược lại.

### 15.2. Case sensitivity và filesystem không đồng nhất

Một số filesystem phân biệt `Readme` và `README`, một số không. Trên macOS và Windows tình trạng còn phụ thuộc volume/config; không hard-code quy tắc “Linux luôn case-sensitive, Windows luôn case-insensitive” khi yêu cầu độ chính xác cao. Test với filesystem đích.

### 15.3. Symlink, physical và logical PWD

`pwd`, `pwd -P` và biến `PWD` có thể mô tả đường dẫn logical/symlink khác đường physical. Khi script dùng relative paths, cần xác định **working directory**; đừng giả định script tự đổi về thư mục chứa nó.

### 15.4. Shell script path không tự bằng cwd

~~~sh
#!/bin/sh
printf 'cwd=%s\n' "$(pwd)"
printf 'argv0=%s\n' "$0"
~~~

`$0` có thể là cách script được gọi, không nhất thiết là absolute/canonical path, có thể chứa symlink. Việc suy thư mục chứa script từ `$0` cần xác định caller/loader, permissions và symlink behavior; không một expression `dirname "$0"` đơn giản nào xử lý mọi launch context.

### 15.5. Permissions, owner, ACL và umask

POSIX permission bits, umask, symlinks và file descriptors tạo tác động thực tế tới script. `chmod +x` trong Unix không tương đương PowerShell execution policy trên Windows; hai cơ chế có mục tiêu khác nhau. Không đưa các lệnh thay quyền vào lab nếu không cần và không thao tác file thật.

### 15.6. Temporary files và race conditions

Không đặt tên file tạm cố định như `/tmp/output.txt` trong workflow có thể chạy song song. Trên những hệ có `mktemp` hãy tạo path an toàn, xác minh command thành công và cleanup **chỉ path do script tạo**. `mktemp` phổ biến nhưng bản thân không là điều kiện POSIX trên mọi edition, nên có thể chọn toolchain đã pin hoặc sử dụng API của ngôn ngữ khác nếu cần portable security.

## 16. PowerShell không phải POSIX sh trên Windows

### 16.1. Khác parser, quoting và variable syntax

| Tác vụ | POSIX sh | PowerShell |
|---|---|---|
| Gán biến | `mode=test` | `$mode = 'test'` |
| Environment variable | `export MODE=test` | `$env:MODE = 'test'` |
| In text | `printf '%s\n' "$mode"` | `Write-Output $mode` |
| If | `if [ "$mode" = test ]; then ... fi` | `if ($mode -eq 'test') { ... }` |
| Loop | `for item in a b; do ...; done` | `foreach ($item in @('a','b')) { ... }` |
| Native exit status | `$?` sau command | `$LASTEXITCODE` cho native process; `$?` là success boolean theo PowerShell context. |
| Pipeline | Chủ yếu byte/text streams | Cmdlet pipeline truyền **objects**; native commands có xử lý stream riêng. |
| Script | `./task.sh` với shebang Unix-like | `pwsh -File ./task.ps1` (PowerShell 7+) hoặc `powershell.exe` trên Windows PowerShell. |

Đừng chuyển Bash script sang PowerShell bằng cách chỉ đổi extension. Quoting, parsing, đường dẫn và error handling phải được thiết kế lại.

### 16.2. PowerShell có hai họ phiên bản quan trọng

**Windows PowerShell 5.1** và **PowerShell 7+** không đồng nhất về runtime .NET, mặc định encoding, native command processing và khả năng đa nền tảng. Nếu cần chạy Linux/macOS/Windows bằng PowerShell, thường chọn `pwsh` 7+ và kiểm thử theo minimum version. `powershell.exe` trên Windows không phải tên chung cho PowerShell 7 ở mọi OS.

### 16.3. Pipeline đối tượng khác pipeline byte

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 0 } |
    Select-Object -First 3 Name, Id
~~~

Các cmdlets xử lý đối tượng với properties. Trên POSIX sh, `ps | grep` là xử lý **text**, khác nguyên lý và có cạm bẫy parsing. Không giả định một command có tên giống nhau ở hai shell trả cùng kiểu dữ liệu.

### 16.4. Native command invocation và quoting

Trong PowerShell:
~~~powershell
$tool = 'git'
$args = @('--version')
& $tool @args
$code = $LASTEXITCODE
Write-Output "exit=$code"
~~~

`&` là invocation operator, `@args` thực hiện splatting; không tương đương unquoted `$args` của POSIX. Khi gọi CLI từ ứng dụng, ưu tiên **argv array** và host API thay vì xây command string cho một shell khác parse lại.

### 16.5. Không đồng nhất exit status

POSIX sh `$?` là numeric exit status của lệnh/pipeline vừa chạy. Trong PowerShell, `$?` là boolean thành công của statement, còn `$LASTEXITCODE` thường chứa numeric exit code của native application cuối cùng; nó có thể không được cập nhật bởi cmdlets. Khi automation gọi native tool, hãy kiểm tra đúng biến **ngay sau lời gọi** và lựa chọn error policy phù hợp phiên bản PowerShell.

### 16.6. PowerShell execution policy không phải sandbox

Execution policy trên Windows/PowerShell giúp điều khiển điều kiện chạy script trong một số trường hợp, nhưng không thay thế quyền OS, chữ ký, sandbox hay kiểm soát source. Không bật chính sách “bypass” toàn hệ thống chỉ để giải quyết một lỗi launch mà chưa xác minh nguồn script và quyền quản trị.


## 17. Windows, WSL, Git Bash và MSYS2: tên shell giống chưa đủ

### 17.1. WSL là môi trường Linux chạy trên Windows

Trong WSL, `/bin/sh` và `bash` tuân theo distro Linux đang dùng, không trở thành Windows PowerShell. Filesystem, mount paths `/mnt/c/...`, permissions và cách chuyển paths khi gọi Windows executables có quy tắc riêng. Việc một script POSIX chạy trong WSL **không** chứng minh nó có thể chạy bằng CMD hoặc PowerShell native.

### 17.2. Git Bash cung cấp môi trường tương thích một phần

Git for Windows thường cung cấp Bash và nhiều utilities kiểu Unix qua môi trường MSYS. Điều đó không có nghĩa tất cả behavior giống GNU/Linux hoặc macOS:
- Path conversion và arguments khi gọi Windows native executables có thể khác.
- Symlink, file permissions, CRLF và executable resolution phụ thuộc filesystem/environment.
- Version của Bash và utilities phụ thuộc bộ phân phối.
- Windows native programs vẫn có conventions về path, encoding và process I/O riêng.

Nếu yêu cầu Git Bash, hãy ghi **Git for Windows version/toolchain** và kiểm tra trên đúng target, không chỉ nói “Bash có trên Windows”.

### 17.3. MSYS2/Cygwin là platforms có hợp đồng riêng

MSYS2, Cygwin và WSL không phải ba tên gọi của cùng một thứ. Chúng cung cấp lớp môi trường/cách tương tác với Windows khác nhau; một binary/script chạy ở một môi trường không chắc tương đương ở hai môi trường kia. Chọn một target và tài liệu hóa runtime, paths, native process behavior.

### 17.4. Dấu phân cách classpath/PATH thay đổi theo OS

Unix thường dùng dấu `:` trong PATH, Windows thường `;`. Không ghép PATH theo một công thức không phụ thuộc platform. Trên Unix, tên directory có dấu `:` cũng làm câu chuyện phức tạp; trên Windows path chứa dấu `;` có thể cần API/quoting đặc biệt. Dùng environment APIs của platform khi build launcher thay vì tự dựng chuỗi thiếu kiểm chứng.

## 18. Quy định interpreter trong CI, container, cron và ứng dụng

### 18.1. Shebang chỉ có hiệu lực nếu runner thật sự thực thi file

~~~text
script.sh --exec--> OS loader -> interpreter from shebang
script.sh --sh----> sh             (shebang không chọn parser)
CI run block ----> CI-selected shell
Docker CMD shell -> image-selected shell
Application API -> executable do code chỉ định
~~~

Vì vậy một task CI báo `shell: bash` sẽ chạy Bash dù nội dung script vốn có thể là POSIX, và `shell: sh` có thể phá Bashisms. Không dựa vào việc mở shell tương tác của developer để suy cấu hình runner.

### 18.2. Ví dụ hợp đồng trong CI không phụ thuộc một nhà cung cấp

~~~yaml
# MINH HỌA, không phải syntax của mọi CI provider:
job:
  interpreter: /bin/sh
  command: ./scripts/check.sh
  environment:
    LC_ALL: C
    PATH: /usr/bin:/bin
~~~

Đây là **pseudoconfiguration** để biểu diễn contract, không nên paste nguyên vào một CI vendor cụ thể. Trong YAML thực, chọn thuộc tính runner hỗ trợ, có thể là `shell` hoặc `run` cùng đường interpreter; kiểm chứng cách runner truyền script/argv và trap errors.

### 18.3. Docker image tối giản thường không cài Bash

Một image BusyBox/Alpine có thể cung cấp `/bin/sh` nhưng không có `/bin/bash`. Nếu script cần Bash, bạn có hai lựa chọn rõ:
1. **Cài và pin Bash** trong image rồi dùng Bash làm interpreter.
2. **Viết lại theo POSIX sh** nếu features có thể thay bằng cấu trúc đơn giản.

Không đổi `#!/usr/bin/env bash` thành `#!/bin/sh` mà giữ `[[...]]` hoặc arrays.

### 18.4. Không dựa shell profile trong cron/service

Cron thường dùng non-interactive shell và tập environment khác terminal login; service manager có thể chạy process với cwd/PATH/permissions riêng. Cần cấu hình:
- Executable/interpreter/version.
- Working directory.
- Environment tối thiểu và toolchain path.
- Input/output streams, log policy.
- Exit-code contract, timeout và cleanup.

### 18.5. Ứng dụng gọi script: truyền argv có chủ đích

Trong Python:
~~~python
import subprocess

result = subprocess.run(
    ["/bin/sh", "./scripts/check.sh", "argument with spaces"],
    check=False,
    capture_output=True,
    text=True,
    timeout=10,
)
~~~

Đoạn này **cố tình chọn `/bin/sh`**, bỏ qua shebang. Nếu script yêu cầu Bash, thay executable thành một Bash được cài/đã xác minh. Với output lớn, `capture_output=True` có nguy cơ dùng RAM nhiều; dùng file/streaming readers và deadline.

### 18.6. Node.js, Java và PowerShell cũng phải chọn rõ executable

Node:
~~~javascript
const { spawn } = require("node:child_process");
const child = spawn("/bin/sh", ["./scripts/check.sh", "argument with spaces"], {
  shell: false,
  stdio: "inherit"
});
~~~

Java:
~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/bin/sh", "./scripts/check.sh", "argument with spaces"
);
pb.inheritIO();
Process child = pb.start();
int exit = child.waitFor();
~~~

PowerShell 7 (khi chọn chạy PowerShell script):
~~~powershell
& pwsh -NoProfile -File ./scripts/check.ps1 'argument with spaces'
$code = $LASTEXITCODE
~~~

Các ví dụ giả định executable/file tồn tại và chạy trên OS phù hợp; dùng `/bin/sh` chỉ cho Unix-like target. Production cần timeout, xử lý stdout/stderr, validate exit code và không gọi child thiếu kiểm soát.

### 18.7. exec form và shell form của container khác nhau

Ví dụ Dockerfile về mặt cú pháp:
~~~dockerfile
# Shell form:
RUN echo hello
# Exec form (không tự chạy qua shell):
CMD ["./app", "--mode", "test"]
~~~

`RUN echo hello` do shell của image thực thi; `CMD ["./app", ...]` truyền argv trực tiếp. Không dựa vào variable expansion, pipe hoặc glob trong exec form nếu không tự gọi shell. Image base có thể cấu hình `SHELL`; cần xem effective shell của build/runtime.

## 19. Chọn POSIX hay Bash: quy trình chuyển đổi script

### 19.1. Bước 1 — liệt kê platform đích

Ví dụ:
~~~text
Targets: Debian dash, Alpine BusyBox ash, macOS /bin/sh
Not targeted: Windows-native CMD/PowerShell
External utilities: POSIX grep, sed, awk, sort, date
Inputs: UTF-8 text, filenames may contain spaces
~~~

Bộ target được công bố rõ giúp kiểm thử cụ thể, thay vì mục tiêu mơ hồ “mọi hệ điều hành”.

### 19.2. Bước 2 — rà cú pháp Bash-specific

Kiểm tra có dùng:
- `[[...]]`, `((...))` như command, `=~`.
- Arrays `a=(...)`, `declare`, `local`.
- `source`, `<<<`, `<(...)`, `>(...)`.
- `shopt`, `mapfile`, `readarray`, `BASH_REMATCH`.
- `set -o pipefail`, `&>`, `&>>`.
- Bash-specific substitutions `${var//pattern/replacement}`.
- Bash-specific `read -a`, `read -d`, `read -p`.

Không chỉ dùng `grep` tìm những ký tự này rồi máy móc thay: chúng có thể xuất hiện trong comments, text literals hoặc code blocks. Đọc **ngữ nghĩa** trước khi sửa.

### 19.3. Bước 3 — định phương án cho từng feature

| Nếu script dùng... | Nếu chọn POSIX |
|---|---|
| `[[ "$x" == foo* ]]` | Dùng `case "$x" in foo*) ... ;; esac`. |
| `source file` | Dùng `. file`, xác minh cách lookup path và trust. |
| `array=(...)` | Nếu chỉ cần danh sách args, dùng `set -- ...`; nếu cần map/index ngẫu nhiên, cân nhắc ngôn ngữ khác hoặc giữ Bash. |
| `here-string` | Dùng `printf '%s\n' "$input" | consumer` (xem newline). |
| `local var` | Thiết kế function/subshell hoặc tên biến riêng; không giả POSIX có `local`. |
| `pipefail` | Tách bước để xem exit status, hoặc giữ yêu cầu Bash nếu semantic bắt buộc. |
| `sed -i` | Dùng file tạm an toàn hoặc pin sed variant; không chỉ sửa shell syntax. |

### 19.4. Bước 4 — cố định cách gọi

Nếu chọn POSIX:
~~~sh
#!/bin/sh
~~~
và test cả `sh script.sh` lẫn thực thi shebang trên các host đích.

Nếu chọn Bash:
~~~bash
#!/usr/bin/env bash
~~~
và kiểm tra Bash version/capabilities. Không cho CI gọi Bash-only script qua `sh`.

### 19.5. Bước 5 — kiểm thử, không chỉ lint

Syntax check có ích:
~~~sh
sh -n ./scripts/check.sh
~~~
nhưng **chỉ chứng minh parser `sh` hiện tại có thể phân tích file**, không chứng minh đúng logic, flags, quoting hay tính di động. Bash-only script có thể được kiểm tra bằng:
~~~bash
bash -n ./scripts/check.sh
~~~
Điều này không thay thế shell matrix hay runtime tests.

### 19.6. Khi nào không nên ép về POSIX?

Nếu script xử lý arrays/maps, hàng trăm options, JSON phức tạp, Unicode text normalization, file names bất kỳ hoặc concurrency, việc cố viết mọi thứ bằng POSIX shell có thể khiến code khó kiểm thử và nguy hiểm hơn. Cân nhắc Bash có hợp đồng rõ hoặc chuyển phần xử lý phức tạp sang Python/Node/PowerShell/compiled utility, còn POSIX sh chỉ làm launcher.

## 20. Security và trách nhiệm khi thu hẹp/định nghĩa contract

### 20.1. Không dùng eval trên input không tin cậy

`eval` có trong POSIX shell, nhưng nó **diễn giải lại dữ liệu như shell code**. Việc “cố chạy portable” không biện minh biến user input thành lệnh thực thi. Giữ dữ liệu tách khỏi code và quote đúng argv.

### 20.2. PATH injection và executable shadowing

Nếu `PATH` ưu tiên current directory hoặc thư mục không tin cậy, `tool` có thể trỏ tới executable giả mạo. Một script có shebang Bash đúng vẫn có thể chạy nhầm command bên trong. Đối với automation quan trọng, cấu hình PATH đã duyệt hoặc dùng absolute executable.

### 20.3. Shell-specific startup hooks

`BASH_ENV`, `ENV` và profile files có thể nạp code tùy shell/context. Không source profile tùy tiện hoặc forward mọi environment variable vào child khi chạy tool không đáng tin. Khi cần chạy với environment tối thiểu, dùng cơ chế tạo **child environment riêng**, không xóa PATH/HOME của terminal làm việc.

### 20.4. Không log secrets khi debug khác biệt shell

Lệnh `set -x` có thể in expanded commands chứa credentials. Khi xử lý sự cố, log **command names, option types, exit codes** và các giá trị đã redact; không dump nguyên environment/argv có secret. Ngay cả khi shell portable, logging policy vẫn có thể vi phạm bảo mật.

### 20.5. Khi script thiếu quyền, không tự nâng quyền

Không đổi `sudo`/`runas`/quyền OS chỉ để một lab vượt qua lỗi permission. Phân biệt failure do interpreter, filesystem ACL, executable bit, app policy và security controls. Hợp đồng triển khai phải quy định user/service account phù hợp.

## 21. Lab 1 — Một script POSIX sh có thể kiểm thử

**Mục tiêu:** Dùng cú pháp POSIX để xử lý positional parameters, validation, quoting và exit codes. Không dùng Bash-only features, không đọc/ghi dữ liệu thật.

### 21.1. Chuẩn bị file trong thư mục lab riêng

Tạo file mới `portable-check.sh`, không ghi đè file cũ:

~~~sh
#!/bin/sh

usage() {
    printf 'usage: %s MODE [LABEL]\n' "$0" >&2
    exit 2
}

[ "$#" -ge 1 ] || usage
[ "$#" -le 2 ] || usage

mode=$1
label=${2-}

case "$mode" in
    dev|test|prod) ;;
    *) printf 'invalid mode\n' >&2; exit 2 ;;
esac

printf 'mode=%s\n' "$mode"
printf 'label=[%s]\n' "$label"

case "$label" in
    *' '*) printf 'label contains a space\n' ;;
esac
~~~

Dòng `label=` dùng **POSIX parameter expansion** với default empty cho tham số thứ hai. Bạn không cần GNU utilities, Bash arrays hoặc một chương trình bên ngoài để chạy script.

### 21.2. Chạy test

~~~sh
sh -n ./portable-check.sh
sh ./portable-check.sh test 'nhan co khoang trang'
sh ./portable-check.sh prod
sh ./portable-check.sh invalid
~~~

Output của hai lần hợp lệ và một lần không hợp lệ:
~~~text
mode=test
label=[nhan co khoang trang]
label contains a space
mode=prod
label=[]
invalid mode
~~~

Lần invalid in lỗi lên stderr và trả exit 2; các lệnh khác mong đợi exit 0. `sh -n` chỉ parse syntax, không bảo đảm runtime logic đúng.

### 21.3. Vì sao đây là POSIX-oriented?

- `case` thay `[[...]]`.
- `printf` tránh khác biệt `echo -e`.
- Các expansions được quote giữ đúng argument boundaries.
- Không sử dụng arrays, here-strings hoặc process substitution.
- Không phụ thuộc các GNU-only external flags.
- Input invalid được phát hiện tường minh trước khi thực hiện tác vụ.

**Bài tập:** Thêm test thiếu MODE, dư ba arguments và label rỗng. Kiểm tra cả stderr và exit code. Khi caller truyền một label có spaces, phải quote nó để giữ thành một argument.

## 22. Lab 2 — Chọn Bash rõ ràng khi dùng arrays

**Mục tiêu:** Minh họa một script **cố ý không phải POSIX**, cần Bash 4+.

### 22.1. Tạo file Bash riêng

Trong thư mục lab, tạo `bash-array-demo.sh`:

~~~bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

declare -a names=('Lan Anh' 'Minh' 'Hai')
for name in "${names[@]}"; do
    printf 'name=[%s]\n' "$name"
done

declare -A role=([reader]=read [writer]=write)
printf 'writer-role=%s\n' "${role[writer]}"
~~~

### 22.2. Kiểm tra đúng interpreter

~~~sh
bash --version
bash -n ./bash-array-demo.sh
bash ./bash-array-demo.sh
~~~

Output dự kiến với Bash 4+:
~~~text
name=[Lan Anh]
name=[Minh]
name=[Hai]
writer-role=write
~~~

Không “sửa lỗi portable” bằng cách thay `#!/usr/bin/env bash` thành `#!/bin/sh` rồi giữ nguyên arrays. Một máy có `/bin/sh` trỏ đến Bash có thể chạy tình cờ, nhưng không bảo đảm trên dash/ash.

### 22.3. Câu hỏi

1. Vì sao version check cần có? Bash 3 không có associative arrays `declare -A`.
2. Vì sao `Lan Anh` là một phần tử array? Quoting và expansion Bash giữ boundaries.
3. Mac có cài Bash mới qua package manager thì làm gì? Xác minh `bash` thực sự được PATH/shebang chọn và version >= 4.
4. Khi nào giữ Bash thay vì viết lại? Khi target có Bash version rõ ràng và features giúp code dễ kiểm tra hơn.

## 23. Lab 3 — Ma trận POSIX sh, Bash và runtime checks

**Mục tiêu:** Phân biệt **cú pháp chạy được** với **hành vi đúng và di động**.

### 23.1. Chọn những target có thật

Ví dụ:
~~~text
Target A: Debian /bin/sh = dash
Target B: Alpine /bin/sh = BusyBox ash
Target C: Bash 5.x
Target D: macOS /bin/sh
Windows native: out of POSIX shell scope unless a compatibility environment is declared
~~~

Không cần cài thêm một shell trên máy production chỉ để thử. CI/container matrix có thể dùng images test đã duyệt.

### 23.2. Syntax checks

~~~sh
sh -n ./portable-check.sh
# Chỉ nếu command tồn tại:
bash -n ./portable-check.sh
# Chỉ nếu dash đã cài:
dash -n ./portable-check.sh
~~~

Cả ba chỉ là **parse checks**. Không chứng minh `sort`/`find` có flags cần dùng, không xác minh quoting runtime hay filenames có spaces.

### 23.3. Runtime test các cạnh dữ liệu

~~~sh
sh ./portable-check.sh test 'nhan co khoang trang'
sh ./portable-check.sh prod ''
sh ./portable-check.sh invalid
~~~

Đo cả exit status và output; thêm test label chứa tab, input missing/extra arguments, cwd khác nếu script truy cập file. Không tự điền PASS khi chưa chạy trên host đích.

### 23.4. Một Bashism để so sánh

~~~bash
# Chỉ Bash/ksh-like, không phải POSIX sh:
[[ "abc" == a* ]] && printf 'match\n'
~~~

POSIX rewrite:
~~~sh
case "abc" in
    a*) printf 'match\n' ;;
esac
~~~

Đừng coi Bash parse được một script là bằng chứng mọi POSIX sh parse được.

### 23.5. Lập ma trận

| Phép thử | POSIX target A | POSIX target B | Bash target C | Windows native |
|---|---|---|---|---|
| Syntax of POSIX script | Đo thực tế | Đo thực tế | Đo thực tế | Không mặc định hỗ trợ |
| Arguments with spaces | Đo thực tế | Đo thực tế | Đo thực tế | Không mặc định hỗ trợ |
| Bash arrays | Không yêu cầu | Không yêu cầu | Bash 4+ | Cần môi trường Bash riêng |
| GNU-only flags | Không bảo đảm | Không bảo đảm | Không do parser quyết định | Không mặc định hỗ trợ |

`ShellCheck` có thể giúp phân tích Bashisms khi đặt đúng target shell, nhưng linter không thay chạy thực tế và phải được công bố như một dev dependency có version phù hợp.

## 24. Các lỗi tính di động thường gặp

### 24.1. “#!/bin/sh nhưng dùng [[ ]] vẫn chạy trên máy tôi”

**Nguyên nhân:** `/bin/sh` trên máy có thể là Bash/ksh hoặc shell có extension. **Cách sửa:** Dùng `[ ... ]` hoặc `case` theo POSIX; nếu cần `[[ ]]` thì công bố Bash và kiểm tra Bash version.

### 24.2. “Script chạy với bash script.sh nhưng ./script.sh báo lỗi”

**Nguyên nhân:** Khi gọi trực tiếp, OS/shebang chọn interpreter khác, file thiếu executable permission hoặc line endings sai. **Cách sửa:** Xác định launcher, kiểm tra shebang/permissions/raw bytes.

### 24.3. “sh script.sh bỏ qua shebang Bash”

**Nguyên nhân:** Caller đã chọn `sh`. **Cách sửa:** Gọi `bash script.sh` cho Bash-only script, hoặc dùng shebang bằng cách thực thi file đúng mode.

### 24.4. “bash không được tìm thấy trong container”

**Nguyên nhân:** Image chỉ có `/bin/sh` (ví dụ BusyBox). **Cách sửa:** Cài/pin Bash theo image hoặc viết lại code theo POSIX sh.

### 24.5. “macOS báo declare -A không hợp lệ”

**Nguyên nhân:** Bash đang chạy có thể là phiên bản cũ không hỗ trợ associative arrays. **Cách sửa:** Yêu cầu Bash 4+ và xác minh executable/version thực được dùng.

### 24.6. “source: not found dưới dash”

**Nguyên nhân:** `source` là Bash extension. **Cách sửa:** Dùng POSIX `. ./trusted-file`; chỉ source trusted code.

### 24.7. “set -o pipefail báo Illegal option”

**Nguyên nhân:** Shell POSIX target không hỗ trợ extension. **Cách sửa:** Tách steps để kiểm tra statuses hoặc chọn Bash/ksh có `pipefail`.

### 24.8. “Pipeline trả 0 dù command đầu lỗi”

**Nguyên nhân:** POSIX pipeline status thường là command cuối. **Cách sửa:** Xử lý status từng command, hoặc dùng Bash pipefail khi là hợp đồng đã chọn.

### 24.9. “set -e đã bật nhưng lệnh lỗi không làm script thoát”

**Nguyên nhân:** Conditional, pipeline, functions hoặc các exception semantics của `-e`. **Cách sửa:** Dùng `if ! cmd; then ...` để kiểm tra explicit ở những bước quan trọng.

### 24.10. “source config file làm environment của caller thay đổi”

**Nguyên nhân:** Dot-source chạy ngay trong shell hiện tại. **Cách sửa:** Tách config dữ liệu khỏi shell code hoặc chạy trong subshell nếu muốn cô lập state.

### 24.11. “Biến local biến mất hoặc bị ghi đè”

**Nguyên nhân:** POSIX không chuẩn hóa `local`; shell function có shared variables. **Cách sửa:** Chọn Bash hoặc dùng subshell/thiết kế tránh global names.

### 24.12. “count=... trong while read không giữ sau pipeline”

**Nguyên nhân:** Pipeline components có thể chạy trong subshell. **Cách sửa:** Redirect input vào loop từ file, hoặc xuất kết quả qua stdout; không dựa vào implementation-specific `lastpipe`.

### 24.13. “for file in $(ls) làm tách filenames”

**Nguyên nhân:** Word splitting, globbing, newline, dữ liệu không có delimiter an toàn. **Cách sửa:** Dùng pathname expansion hoặc API file enumeration phù hợp, không parse output `ls`.

### 24.14. “read làm mất backslash hoặc khoảng trắng đầu dòng”

**Nguyên nhân:** Thiếu `IFS=` hay `-r`. **Cách sửa:** `while IFS= read -r line ...`.

### 24.15. “Dòng cuối không có newline bị bỏ”

**Nguyên nhân:** `read` trả nonzero khi gặp EOF sau khi nhận một dòng chưa kết thúc newline. **Cách sửa:** Điều kiện `read -r line || [ -n "$line" ]` trong loop, với `IFS=` phù hợp.

### 24.16. “grep -P chạy trên Linux nhưng không trên macOS”

**Nguyên nhân:** GNU/PCRE-specific flag không ở mọi grep. **Cách sửa:** POSIX ERE/BRE khi đủ hoặc yêu cầu grep implementation hỗ trợ PCRE.

### 24.17. “sed -i chạy khác giữa GNU và BSD”

**Nguyên nhân:** Khác parsing/backup suffix; không phải cú pháp POSIX cơ sở. **Cách sửa:** Thiết kế update file an toàn hoặc pin sed toolchain.

### 24.18. “date -d yesterday không tồn tại”

**Nguyên nhân:** GNU-only date flag. **Cách sửa:** Dùng runtime API xử lý thời gian hoặc utility/date implementation được công bố.

### 24.19. “find -maxdepth bị báo unknown predicate”

**Nguyên nhân:** Implementation của `find` không hỗ trợ extension. **Cách sửa:** Điều chỉnh thuật toán hoặc pin GNU/BusyBox feature set.

### 24.20. “xargs -r chạy khác nhau”

**Nguyên nhân:** Cờ/behavior khác giữa implementations. **Cách sửa:** Kiểm tra input empty và contract của xargs target; đừng mặc định hành vi vắng input giống nhau.

### 24.21. “PATH cho Bash tìm nhầm version”

**Nguyên nhân:** `/usr/bin/env bash` chọn executable đầu tiên trong PATH. **Cách sửa:** Pin PATH, interpreter path hoặc verify version lúc startup.

### 24.22. “$SHELL là bash nhưng script vẫn chạy dưới sh”

**Nguyên nhân:** `$SHELL` thường chỉ login shell preference, không nói parser thực thi script. **Cách sửa:** Kiểm tra cách launch, interpreter executable và shebang.

### 24.23. “CRLF khiến bad interpreter”

**Nguyên nhân:** Shebang có CR; loader có thể hiểu path sai. **Cách sửa:** Giữ LF và UTF-8 không BOM cho Unix scripts, kiểm tra raw bytes.

### 24.24. “Script dùng relative path và thất bại trong CI”

**Nguyên nhân:** CWD của runner khác terminal, không phải shell parser. **Cách sửa:** Cấu hình working directory rõ, kiểm soát file paths theo contract.

### 24.25. “printf và echo tạo output khác nhau”

**Nguyên nhân:** `echo` có khác biệt với `-n` và backslash escapes. **Cách sửa:** Dùng `printf '%s\n' "$data"`.

### 24.26. “PowerShell script lỗi khi copy cú pháp $VAR từ Bash”

**Nguyên nhân:** PowerShell khác ngữ pháp, cách truyền environment và object pipeline. **Cách sửa:** Viết cú pháp PowerShell tương ứng, không đổi mỗi extension.

### 24.27. “PowerShell báo $? true nhưng tool thật có exit nonzero”

**Nguyên nhân:** `$?` và `$LASTEXITCODE` không giống trạng thái numeric của POSIX. **Cách sửa:** Kiểm tra native exit code theo PowerShell version và error policy, ngay sau lệnh native.

### 24.28. “Script dùng POSIX nhưng container vẫn lỗi do thiếu awk”

**Nguyên nhân:** Portable shell grammar không bảo đảm tool ngoài tồn tại. **Cách sửa:** Công bố dependencies/versions của command ngoài và test trong image đích.

### 24.29. “Tôi đổi shebang sang Bash nhưng unit tests vẫn sai”

**Nguyên nhân:** Vấn đề có thể nằm ở locale, encoding, filesystem, tool flags, network hoặc source code logic, không chỉ parser. **Cách sửa:** Phân lớp chẩn đoán; đổi interpreter không tự sửa mọi dependency.

### 24.30. “set -x làm lộ token trong CI”

**Nguyên nhân:** Trace in expanded command line/arguments. **Cách sửa:** Không trace command có secret; redact/log status và kiểm soát quyền xem log.

### 24.31. “Tôi source profile để lệnh chạy được trên CI”

**Nguyên nhân:** Dựa vào hidden shell state và credentials của user. **Cách sửa:** Đặt PATH, HOME, locale, working directory và config tường minh tại launcher; test minimal environment.

### 24.32. “Một script có shebang Bash chạy trong WSL nhưng không trong CMD”

**Nguyên nhân:** WSL có Linux userland/Bash, CMD native Windows không có parser đó. **Cách sửa:** Chỉ rõ WSL/Git Bash/MSYS2 là dependency hoặc viết PowerShell script riêng.

### 24.33. “chmod +x không giúp chạy file PowerShell”

**Nguyên nhân:** Windows native execution policy, file association và Unix execute permission là những cơ chế khác nhau. **Cách sửa:** Chạy bằng host PowerShell và tuân thủ chính sách của tổ chức.

### 24.34. “ShellCheck báo sạch nhưng job vẫn fail”

**Nguyên nhân:** Lint không xác minh runtime deps, data edge cases, OS utilities hoặc external API. **Cách sửa:** Chạy CI matrix với input/outputs và dependency checks; không thay runtime test bằng lint.

### 24.35. “Mọi script đều nên đổi về sh để di động”

**Nguyên nhân:** Nhầm cú pháp ít tính năng với chất lượng/khả năng bảo trì. **Cách sửa:** Nếu cần complex arrays/JSON/concurrency, chọn Bash hoặc ngôn ngữ khác có hợp đồng cụ thể và test đầy đủ, thay vì ép POSIX bằng code khó kiểm chứng.

## 25. Câu hỏi tự kiểm tra

1. “Script portable” có nghĩa script tự chạy trên mọi hệ điều hành không?
2. Năm lớp phụ thuộc cần phân biệt ngoài cú pháp shell là gì?
3. POSIX sh và executable `bash` có phải một khái niệm không?
4. Vì sao chỉ chạy `bash script.sh` không đủ chứng minh tính di động POSIX?
5. `#!/bin/sh` hứa hẹn điều gì về parser?
6. Khi chạy `sh task.sh`, shebang có chọn interpreter không?
7. `./task.sh` khác `. ./task.sh` về scope thế nào?
8. `#!/usr/bin/env bash` phụ thuộc yếu tố nào?
9. Vì sao không nên coi `.sh` extension là interpreter selection?
10. Bash arrays có thuộc POSIX sh không?
11. Tính năng `declare -A` yêu cầu phiên bản Bash nào trở lên?
12. `source config.sh` có cú pháp POSIX tương đương không?
13. `[ ... ]` và `[[ ... ]]` giống nhau hoàn toàn không?
14. Với POSIX, nên dùng gì thay `[[ "$x" == foo* ]]`?
15. `$((...))` có phải POSIX không?
16. `((count++))` như một command có phải POSIX sh không?
17. `local` có được POSIX bảo đảm trong shell functions không?
18. Vì sao cần `"$@"` khi forward arguments?
19. Vì sao `for f in $(ls)` không an toàn với filenames?
20. Lợi ích của `IFS= read -r` là gì?
21. Vì sao biến gán trong `while read` sau pipe có thể không còn ở shell cha?
22. Nếu command đầu pipeline fail còn command cuối success, status POSIX thường là gì?
23. `set -o pipefail` có ở mọi POSIX sh không?
24. Vì sao `set -e` không phải exception handler hoàn chỉnh?
25. Vì sao `sed -i` và `grep -P` chưa chắc portable dù script dùng POSIX syntax?
26. Có nên dùng `echo -e` khi muốn output byte ổn định không?
27. `LC_ALL=C` có luôn phù hợp với Unicode tiếng Việt không?
28. Vì sao shebang có CRLF/BOM có thể thất bại?
29. POSIX syntax có bảo đảm executable `python3` hoặc `git` tồn tại không?
30. PowerShell có dùng cùng ngữ nghĩa `$?` với POSIX sh không?
31. WSL chứng minh script Bash chạy native trong CMD không?
32. Vì sao script dùng PATH khác có thể chọn tool version khác?
33. `sh -n` kiểm tra những gì, không kiểm tra những gì?
34. Vì sao cần matrix test với input có spaces, empty và invalid?
35. Khi nào nên giữ Bash thay vì ép POSIX?
36. Để tuyên bố portability có bằng chứng, cần ghi những thông tin nào?

## 26. Đáp án gợi ý

1. Không. Portability phải nêu target platforms, interpreters, utilities, runtime environment, dữ liệu và cách kiểm thử cụ thể.
2. Shell language, launcher, external utilities, runtime environment và application/tool contract.
3. Không. POSIX là bộ quy tắc; Bash là implementation có nhiều extensions.
4. Vì Bash chấp nhận Bashisms mà dash/ash POSIX shells có thể từ chối.
5. Nội dung cần chạy được dưới shell POSIX-like được gọi qua đường `/bin/sh` trên các Unix target; nó không bảo đảm GNU utilities hoặc Windows native.
6. Không. Caller đã chỉ định executable `sh`.
7. `./task.sh` thường tạo process script theo shebang; `. ./task.sh` thực thi trong shell hiện tại, có thể đổi biến/cwd của caller.
8. `/usr/bin/env`, PATH, Bash được tìm thấy và version/feature set.
9. Extension chỉ là convention; interpreter do launcher/shebang/caller quyết định.
10. Không. Array grammar/expansion là Bash/ksh-style extension.
11. Bash 4+.
12. Có: dot builtin `. ./config.sh`, nhưng phải source file tin cậy.
13. Không; `[[...]]` có grammar/quoting/pattern semantics riêng của shells hỗ trợ, không phải POSIX `test`.
14. `case "$x" in foo*) ... ;; esac`.
15. Có, `$((...))` là POSIX arithmetic expansion.
16. Không phải POSIX; `((...))` là Bash/ksh arithmetic command syntax.
17. Không. Dùng subshell hoặc chọn shell cụ thể có `local`.
18. Vì mỗi positional parameter vẫn là một argument riêng kể cả spaces/empty.
19. Vì output của `ls`/command substitution có splitting, globbing, newline, không bảo toàn filenames.
20. `IFS=` giữ whitespace; `-r` giữ backslashes; hỗ trợ xử lý từng dòng an toàn hơn.
21. Pipeline component có thể chạy trong subshell; assignments không truyền ngược shell cha.
22. Theo POSIX, thường status command cuối; nếu command cuối thành công thì 0 (trừ `!` và ngữ cảnh khác).
23. Không. `pipefail` là extension của Bash/vài shell khác.
24. Vì exceptions trong conditional contexts, AND/OR lists, pipelines, functions, substitutions và implementation details.
25. Chúng là extension/flags phụ thuộc utility implementation, không phải bảo đảm của POSIX shell parser.
26. Không; `echo` có khác biệt handling của `-n`/backslash. Dùng `printf`.
27. Không; `C` locale thường không phải UTF-8 và không xử lý mọi vấn đề Unicode.
28. Vì loader/parser thấy CR cuối shebang hoặc BOM trước `#!`, khiến interpreter path bị nhận sai.
29. Không; đó là external dependencies phải được cài/công bố.
30. Không; PowerShell `$?` là success boolean, numeric native code thường ở `$LASTEXITCODE`.
31. Không. WSL là Linux compatibility/userland trên Windows, khác CMD native.
32. PATH ảnh hưởng command resolution; cùng tên có thể trỏ tới executable/version khác.
33. Parse syntax theo interpreter hiện tại, không chạy ứng dụng hoặc chứng minh utilities, platform, input cases.
34. Vì lỗi splitting, empty/missing values và input validation thường không lộ trên happy path.
35. Khi feature Bash thực sự có giá trị và các target được phép/pin Bash version, hoặc khi POSIX rewrite trở nên khó bảo trì.
36. Ghi interpreter/path/version, launcher, target OS/implementations, external utilities/flags, environment/locale/encoding/cwd, input assumptions, validation cases và kết quả CI matrix.

## 27. Checklist chọn hợp đồng và nguồn tham khảo

### 27.1. Checklist ra quyết định

| Câu hỏi | Cách kiểm tra và hành động |
|---|---|
| **Script phải chạy trên những OS nào?** | Nêu distro/host/version rõ; Windows native khác WSL/Git Bash. |
| **Có thật sự cần Bash features?** | Liệt kê arrays, `[[...]]`, `pipefail`, process substitution; nếu không cần, cân nhắc POSIX. |
| **Shebang có khớp grammar không?** | `#!/bin/sh` cho POSIX; `#!/usr/bin/env bash` cho Bash đã công bố. |
| **Caller có override shebang không?** | Kiểm tra CI runner, `sh script`, Docker shell form, service manager. |
| **Bash version phù hợp chưa?** | Kiểm tra `BASH_VERSINFO`/`bash --version`, nhất là arrays Bash 4+. |
| **PATH có chọn đúng shell và utilities?** | Kiểm tra executable thực trong process đích, không chỉ developer shell. |
| **Có Bashisms bị giấu trong POSIX script?** | Rà `[[...]]`, arrays, `local`, `source`, `<<<`, `<(...)`, `pipefail`. |
| **Có GNU-only flags?** | Xem `sed -i`, `grep -P`, `find -maxdepth/-printf`, `date -d`. |
| **Đã quote mọi dữ liệu mở rộng?** | Dùng `"$var"`, `"$@"`, phân biệt splitting/globbing. |
| **Đã giữ nguyên thông tin lỗi pipeline?** | Chọn status policy cụ thể, không mặc định `pipefail` ở POSIX. |
| **Có dựa vào set -e để kiểm soát mọi lỗi?** | Viết explicit guards cho bước quan trọng. |
| **Có xử lý dữ liệu chứa spaces, empty, newline?** | Test input edges, chọn parser/utility phù hợp với filenames và encoding. |
| **Có đọc file bằng while-read?** | Dùng `IFS= read -r`, xử lý final line; không dựa subshell side effect. |
| **Có cần Unicode hoặc locale cụ thể?** | Kiểm tra `locale -a`, charmap, encoding/normalization theo contract. |
| **Có yêu cầu temp-file safety?** | Tạo path riêng an toàn, cleanup đúng phạm vi; pin `mktemp` nếu dùng. |
| **Script có chạy trong container tối giản?** | Kiểm tra Bash và external utilities được cài, image version, shell path. |
| **Có gọi từ ứng dụng khác?** | Truyền interpreter + argv rõ; timeout, stdout/stderr, exit status. |
| **Đã kiểm tra permission/shebang raw bytes?** | Execute bit, LF và BOM, interpreter path. |
| **PowerShell có phải target không?** | Nếu có, viết/test script PowerShell với version phù hợp, không copy Bash syntax. |
| **Đã có test matrix ngoài Bash chưa?** | Dash/ash/macOS sh theo target, behavior tests với input edges. |
| **Có lint đúng target shell?** | ShellCheck hữu ích, nhưng không thay runtime tests. |
| **Có secret hoặc quyền đặc biệt không?** | Không trace nguyên argv/env, không nâng quyền để “sửa” portable lỗi. |
| **README có mô tả contract?** | Ghi OS, interpreter version, utility dependencies, env, inputs và test results. |

### 27.2. Contract mẫu: POSIX sh

~~~text
Script: scripts/portable-check.sh
Interpreter: POSIX-compatible /bin/sh on supported Unix-like targets
Excluded: native Windows CMD/PowerShell
External commands: none beyond shell builtins for this demo
Input: MODE required, LABEL optional; strings may contain spaces
Output: UTF-8 text if terminal supports it
Exit: 0 on valid input; 2 for invalid arguments
Validation: parse and runtime tests on target shells/OS
~~~

### 27.3. Contract mẫu: Bash 4+

~~~text
Script: scripts/bash-array-demo.sh
Interpreter: Bash >= 4, located by controlled PATH or explicit path
Requires: indexed and associative arrays
Excluded: POSIX sh/dash/ash alone; Bash 3
Data: strings with spaces preserved as array elements
Validation: bash -n, runtime assertions on supported target images
~~~

### 27.4. Tài liệu chuẩn và hướng dẫn chính thức

- [POSIX Shell Command Language, The Open Group](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): syntax shell, expansions, pipelines, redirections, functions và command execution.
- [POSIX sh utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): hành vi shell utility và invocation.
- [POSIX test utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test`/`[ ... ]` và cú pháp kiểm tra.
- [POSIX printf utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): định dạng và backslash escapes.
- [GNU Bash Manual — Bash POSIX Mode](https://www.gnu.org/software/bash/manual/html_node/Bash-POSIX-Mode.html): Bash POSIX compatibility mode và sự khác biệt.
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): parameter expansion, word splitting, command substitution, pathname expansion.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): invocation/login/interactive/BASH_ENV.
- [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): GNU-specific utility options như `sort`, `date` và sự khác biệt với POSIX utilities.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): tokenization, argument mode và quoting của PowerShell.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE` và các automatic variables.
- [ShellCheck Wiki](https://www.shellcheck.net/wiki/): giới hạn lint, chẩn đoán Bashisms và những lỗi quoting thường gặp.

**Lưu ý về version:** Cần xem POSIX edition và tài liệu runtime/utility đúng version đang hỗ trợ. Một feature xuất hiện trong bản POSIX mới hơn chưa chắc có trong shell hoặc image cũ. Kết quả từ một phiên bản chỉ là bằng chứng cho chính target được kiểm thử.

## 28. Tổng kết

**Tính di động không phải là ép mọi script chạy bằng `/bin/sh`.** Đó là lựa chọn công khai giữa hai hợp đồng hợp lý:

1. **POSIX shell + POSIX utilities** khi logic đơn giản, nhiều Unix-like targets cần hỗ trợ và việc tránh extensions mang lại lợi ích.
2. **Một shell cụ thể + version/features được ghi rõ**, như Bash 4+ hoặc PowerShell 7+, khi ứng dụng thực sự cần khả năng ấy và môi trường triển khai có thể cung cấp.

Dù chọn hướng nào, vẫn phải xác minh:
- Launcher thực tế: shebang, `sh file`, CI shell, Docker shell form, cron/service.
- Executable thật: PATH, version, permissions và line endings.
- Grammar: `[[`/arrays/`pipefail`/`source` không tự trở thành POSIX.
- Utilities: GNU/BSD/BusyBox có thể khác flags, regex, sort/date semantics.
- Dữ liệu và I/O: quoting, empty args, filenames, locale, encoding, stdout/stderr và exit status.
- Runtime: working directory, environment, security boundary, resource quotas và CI matrix.

~~~text
        Chọn hợp đồng
              |
       +------+------+
       |             |
    POSIX sh       Bash / pwsh / shell cụ thể
       |             |
    Tránh        Pin interpreter + version
    extensions      |
       +------+------+
              |
       Kiểm tra utilities/flags
              |
       Kiểm thử OS + input edges
              |
       Ghi rõ contract trong repo
~~~

**Ghi nhớ cuối bài:** **Nếu muốn POSIX, hãy viết đúng POSIX và kiểm thử trên nhiều POSIX shell; nếu muốn Bash hoặc PowerShell, hãy chỉ rõ interpreter và version.** Khi lỗi xuất hiện, tách vấn đề parser, launcher, external tool, environment và dữ liệu trước khi sửa — đó là nền tảng tự động hóa di động, an toàn và có thể tái hiện.
