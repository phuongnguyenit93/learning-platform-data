# Quan sát đối số sau quá trình phân tích

Bạn gõ `tool "report final.txt"` nhưng chương trình báo nhận **hai** tệp; hoặc một lệnh nhìn như có `--output ""` lại không nhận được tham số rỗng; hoặc dấu `*` bất ngờ trở thành danh sách hàng trăm đường dẫn. Để chẩn đoán đúng, đừng chỉ nhìn lại dòng lệnh đã gõ: hãy xác định **chương trình thực sự nhận bao nhiêu đối số, mỗi đối số chứa gì, và chúng được tạo ra ở bước nào**.

Trong chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào việc quan sát đối số **sau khi shell phân tích, mở rộng và chuẩn bị lời gọi**. Đây là kỹ thuật nền tảng khi xử lý quoting, đường dẫn có khoảng trắng, biến môi trường, pipeline, script, PATH và mã thoát; đồng thời giúp phân biệt Bash, PowerShell và các môi trường Windows. Bạn sẽ xây dựng phép thử không phá dữ liệu, biết giới hạn của các cách quan sát, rồi đưa ra cách sửa **tại đúng lớp**.

> **An toàn:** Các ví dụ ưu tiên `printf`, shell functions và biến thử; không cần đọc tệp bí mật, tắt cơ chế bảo mật hay chạy chương trình ghi/xóa dữ liệu. Công cụ quan sát đối số có thể **in password, token hoặc thông tin nội bộ** nếu được cho chạy với giá trị thật. Chỉ dùng **đối số giả**; trong production không bật dump argv hoặc tracing trên lời gọi chứa secrets.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích đường đi **source text → parser → expansion → các đối số/argv → option parser của chương trình**.
- Phân biệt một đối số có khoảng trắng, nhiều đối số, **đối số rỗng `""`** và **không có đối số**.
- Dùng Bash/POSIX shell để đo `$#`, duyệt `"$@"`, in từng đối số với số thứ tự và đối chiếu số lượng.
- Phân biệt việc shell bỏ dấu nháy cú pháp với trường hợp **ký tự dấu nháy thực sự nằm trong đối số**.
- Nhận ra word splitting, pathname expansion/globbing, command substitution, tilde, brace expansion và IFS ảnh hưởng kết quả thế nào.
- Dùng `set --`/function làm “trạm quan sát” an toàn mà không cần viết tệp hoặc biết `ps` có hiển thị gì.
- Hiểu `argv[0]`, đối số script, `$0`, `$1`, `"$@"`, trạng thái và tên chương trình là những khái niệm có quan hệ nhưng không đồng nhất.
- Phân biệt argv được chương trình nhận và **options mà chương trình tự phân tích** (`--`, `-x`, `-abc`, positional arguments).
- Chỉ ra khác biệt giữa Bash, Zsh, Fish, PowerShell và CMD; biết giới hạn của PowerShell khi gọi native executables trên Windows.
- Biết lý do `ps`/Task Manager, `set -x` hoặc `echo "$*"` **không đủ để xác nhận chính xác ranh giới đối số**.
- Chẩn đoán các chuỗi gọi nhiều lớp: script, `bash -c`, PowerShell, `cmd /c`, SSH, `xargs` và CI.
- Thiết kế logging **redacted**, tối thiểu hóa dữ liệu nhạy cảm và kiểm thử hồi quy cho các edge cases.

## 2. Mô hình chính xác: văn bản lệnh không phải `argv`

Giả sử đang ở **Bash** và gõ:

```bash
example-tool --output "build report.txt" --mode=fast
```

Bash **không** gửi nguyên dòng text này làm một “tham số duy nhất”. Nó phân tích cú pháp, thực hiện các bước expansion phù hợp, bỏ dấu nháy dùng để bảo vệ cú pháp, rồi chuẩn bị thực thi chương trình.

```text
Người dùng / script:  example-tool --output "build report.txt" --mode=fast
                                  |
                                  v
                         Shell parsing / expansions
                                  |
                                  v
                       command + argument boundaries
                                  |
                     +------------+------------+
                     |            |            |
                  --output   build report.txt  --mode=fast
                     |            |            |
                     +------------+------------+
                                  |
                                  v
                       Process execution / argv
                                  |
                                  v
                     Application's option parser
                                  |
                                  v
                   output="build report.txt"; mode="fast"
```

Trong mô hình POSIX, chương trình nhận một dãy chuỗi ký tự kết thúc bằng NUL; với một native executable thông thường, `argv[0]` gắn với tên/path lời gọi do launcher cung cấp, còn các phần tử tiếp theo là arguments. **Ý nghĩa `--output`/`--mode` là do chương trình đích quyết định**, không phải do Bash.

### 2.1. Bốn tầng rất dễ trộn lẫn

| Tầng | Ai xử lý? | Những gì có thể thay đổi |
| --- | --- | --- |
| Văn bản source | Người dùng, script, template | Quotes, backslash, `$VAR`, `*`, `;`, `|` |
| Shell parsing/expansion | Bash/Zsh/Fish/CMD/PowerShell | Số đối số, giá trị, glob, redirection, pipeline |
| Process invocation | OS + runtime/launcher | Executable, argv/command line, cwd, environment, stdin/stdout/stderr |
| Application option parsing | `tool`/library CLI | Flags, option values, positional arguments, errors |

Quan sát `argv` chỉ cho biết **sản phẩm sau khi shell chuẩn bị lời gọi**. Nó không tự cho biết chương trình đã hiểu `--foo` là option gì, cũng không khôi phục chắc chắn cách người dùng đặt quotes ban đầu.

### 2.2. Dấu nháy cú pháp thường không nằm trong đối số

Trong Bash:

```bash
printf '<%s>\n' "alpha beta"
```

`printf` nhận **một chuỗi** `alpha beta` chứa một dấu cách, không nhận các ký tự `"` bao quanh. Để dấu nháy trở thành **dữ liệu**, cần tạo chuỗi thực sự chứa nó:

```bash
printf '<%s>\n' '"alpha beta"'
```

Kết quả minh họa:

```text
<alpha beta>
<"alpha beta">
```

Đừng suy từ việc output có/không có dấu nháy rằng chương trình đã “đọc đúng” toàn bộ arguments; cần in số lượng và ranh giới từng phần tử.

### 2.3. Điều gì không thuộc `argv`?

`> result.txt`, `< input.txt`, `| filter`, `2>&1` trong một Bash command line thường là **cú pháp redirection/pipeline của shell**, không phải các phần tử argv của lệnh cạnh chúng. `APP_MODE=test tool` trong shell kiểu Bourne thường đặt environment cho `tool`, không trao `APP_MODE=test` thành một argument của `tool`.

Ngược lại, khi quote hoặc escape để trở thành **ký tự dữ liệu**, những chuỗi như `>` hay `*` có thể là argument bình thường. Sự khác biệt nằm ở **parser xử lý ký tự trong ngữ cảnh nào**.

## 3. Ba câu hỏi cần trả lời trước khi tìm lỗi

Khi một command có hành vi bất ngờ, hãy hỏi:

1. **Ai là parser đầu tiên?** Terminal local dùng Bash, Zsh, Fish, PowerShell hay CMD? Lệnh nằm trong file/script hay được nhập trực tiếp?
2. **Lời gọi thực sự tới chương trình nào?** Alias, shell function, builtin, executable trên PATH, wrapper script hay launcher từ IDE/CI?
3. **Chương trình đích nhận ranh giới đối số nào?** Số phần tử, chuỗi rỗng, whitespace, wildcard, dấu nháy literal, bytes/encoding và thứ tự?

Sau đó mới xem option parser của chương trình có cần `--`, tham số dạng `--name=value`, đường dẫn tuyệt đối hay kiểu dữ liệu khác.

### 3.1. Đừng vội sửa `PATH` khi lỗi nằm ở quoting

Nếu shell tìm đúng `python`, nhưng truyền một path có khoảng trắng thành hai arguments, cài lại Python hoặc sửa PATH không thay đổi cách Bash thực hiện word splitting. Ngược lại, nếu **không có executable** trong command lookup, in argv của một tool khác không tự giải quyết được đường dẫn.

### 3.2. “Một dấu cách” không đồng nghĩa “một dấu phân cách đối số”

Trong Bash, các ký tự space và tab tách **các từ cú pháp** khi không được quote, nhưng space nằm bên trong `"..."` thường vẫn thuộc **cùng một đối số**. Hơn nữa, kết quả expansion không quote có thể bị tách **sau khi biến được mở rộng**. Vì vậy:

```bash
value='alpha beta'
printf '<%s>\n' "$value"  # một đối số alpha beta
printf '<%s>\n' $value    # thường thành hai đối số alpha và beta
```

Cùng một chuỗi nguồn trong biến có thể tạo ra những ranh giới khác nhau, tùy context.

## 4. Phép đo căn bản trong Bash: `"$@"` và `$#`

Trong một Bash function, `$#` là số positional arguments; `"$@"` thường mở rộng thành **mỗi phần tử giữ nguyên một đối số**, kể cả phần tử có space hoặc là chuỗi rỗng.

```bash
inspect_args() {
    printf 'argc=%s\n' "$#"
    local index=0
    local argument
    for argument in "$@"; do
        printf 'arg[%s]=<%s>\n' "$index" "$argument"
        ((index += 1))
    done
}

inspect_args 'alpha beta' "" gamma
```

Kết quả:

```text
argc=3
arg[0]=<alpha beta>
arg[1]=<>
arg[2]=<gamma>
```

**Chi tiết quan trọng:** Dấu `<` và `>` ở đây là **ký tự được `printf` cố ý in ra** để làm ranh giới trực quan; chúng không phải một phần của argument nếu người gọi không truyền chúng. `arg[1]=<>` biểu diễn **một argument có độ dài bằng 0**, không phải không có argument.

### 4.1. Vì sao dùng `((index += 1))`?

Trong Bash, biểu thức số học `((index++))` có thể trả exit status `1` khi giá trị biểu thức cũ bằng `0`, dẫn tới kết thúc sớm nếu script đang dùng `set -e` trong một số ngữ cảnh. Dùng `((index += 1))` trong ví dụ này để vòng lặp bắt đầu từ `0` mà vẫn không vô tình báo lỗi tại lần tăng đầu.

### 4.2. Có thể in số thứ tự bắt đầu từ 1

```bash
inspect_args_one_based() {
    local n=1
    local arg
    printf 'received %s arguments\n' "$#"
    for arg in "$@"; do
        printf 'argument %s: <%s>\n' "$n" "$arg"
        ((n += 1))
    done
}
```

Chọn cách đánh số theo mục tiêu: `argv` trong C thường bắt đầu tại index `0` gồm tên chương trình, còn **các positional arguments** của Bash script dùng `$1`, `$2` bắt đầu tại `1`. Đừng gộp hai hệ chỉ số thành một.

### 4.3. Phép thử không cần tạo tệp

Bạn có thể gọi function với dữ liệu giả:

```bash
inspect_args
inspect_args ""
inspect_args "x y"
inspect_args x y
inspect_args '--flag' '-n' 'file name.txt'
```

Những lời gọi này không chạm dữ liệu thật. Quan sát `argc` trước rồi đối chiếu từng `arg[n]`; không chỉ nhìn nội dung được in.

## 5. Một phép đo tương tự cho POSIX `sh`

Không phải môi trường nào cũng cài Bash. Nếu chỉ cần đếm và liệt kê các positional arguments, **POSIX shell** có cú pháp phù hợp mà không cần `local`, arrays hay `[[ ... ]]`:

```sh
inspect_posix() {
    printf 'argc=%s\n' "$#"
    index=1
    for argument do
        printf 'arg %s=<%s>\n' "$index" "$argument"
        index=$((index + 1))
    done
}

inspect_posix 'a b' '' c
```

`for argument do ... done` là một dạng hợp lệ của POSIX shell để duyệt positional parameters, tương đương về ý định với `for argument in "$@"; do ...; done`. Trong ví dụ, `index` là **biến shell bình thường**, có thể tác động scope caller nếu function được chạy trong cùng shell. Để tránh side effects khi viết script thực tế, dùng một biến có tên riêng phù hợp hoặc bao chức năng trong một **subshell** nếu không cần trả lại trạng thái.

### 5.1. POSIX `sh` không có Bash `${array[@]}`

Một file bắt đầu `#!/bin/sh` **không thể phụ thuộc** vào:

```bash
# Bash-specific, không phải POSIX sh:
declare -a args=(alpha beta)
printf '%s\n' "${args[@]}"
```

Tuy nhiên POSIX `sh` vẫn có **positional parameters**, `set --`, `$#`, `"$@"` và cú pháp `case` đủ để dựng phần lớn bài kiểm thử ranh giới arguments.

### 5.2. Chú ý `"$@"` khi không có argument

Trong các shell POSIX-like đúng ngữ nghĩa, `"$@"` khi `$#` bằng `0` tạo **không phần tử nào**, không tự tạo một empty string. Đó là khác biệt với `"$*"`, vốn có cách nối arguments thành chuỗi.

## 6. Chuỗi rỗng và đối số không tồn tại: hai trường hợp khác nhau

Thử trong Bash với hàm đã định nghĩa:

```bash
inspect_args             # 0 arguments
inspect_args ""          # 1 empty argument
inspect_args '' ''       # 2 empty arguments
inspect_args " "         # 1 argument chứa đúng một dấu cách
```

Bảng tương ứng:

| Lời gọi | Số arguments | Đặc điểm |
| --- | ---: | --- |
| `inspect_args` | 0 | Không có positional arguments |
| `inspect_args ""` | 1 | Một argument `length=0` |
| `inspect_args '' ''` | 2 | Hai arguments, mỗi cái rỗng |
| `inspect_args " "` | 1 | Một argument chứa một space |
| `inspect_args "" x` | 2 | Empty argument rồi `x` |
| `inspect_args x ""` | 2 | `x` rồi empty argument |

Một ứng dụng có thể phân biệt “option chưa được truyền” với “option được truyền cùng giá trị rỗng”; ví dụ `--config ""` có thể được coi là config path rỗng, còn không có `--config` thì dùng giá trị mặc định. Ý nghĩa cuối cùng tùy **option parser của chương trình đích**.

### 6.1. Bash `"$var"` với biến unset và chuỗi rỗng

```bash
(
    unset demo_value
    inspect_args "$demo_value"
    demo_value=""
    inspect_args "$demo_value"
    inspect_args "${demo_value-DEFAULT}"
)
```

Nếu shell không bật `set -u`, hai lời gọi đầu truyền **một argument rỗng**. `-DEFAULT` chỉ dùng khi biến **unset**, nên sau khi đặt biến bằng chuỗi rỗng, expression `"${demo_value-DEFAULT}"` cũng rỗng. Trong Bash bật `set -u`, đọc trực tiếp biến unset có thể lỗi; hãy dùng `${demo_value-}` khi muốn bảo toàn một empty argument.

### 6.2. `${var-}` và `${var:-}` không giống nhau

```bash
(
    demo_value=''
    inspect_args "${demo_value-FALLBACK}"
    inspect_args "${demo_value:-FALLBACK}"
)
```

Kết quả:

```text
argc=1
arg[0]=<>
argc=1
arg[0]=<FALLBACK>
```

Trong Bash/POSIX parameter expansion, `-` xử lý biến unset, còn `:-` xử lý cả unset **và null**. Khi mục tiêu là quan sát đối số có rỗng hay không, đây là khác biệt không thể bỏ qua.

### 6.3. `"$@"` giữ ranh giới, `"$*"` nối chúng

```bash
show_forwarding() {
    inspect_args "$@"
    inspect_args "$*"
}

show_forwarding 'alpha beta' '' gamma
```

Lời gọi với `"$@"` thường giữ 3 arguments; lời gọi với `"$*"` tạo **một argument** sau khi nối các positional parameters bằng ký tự phân cách theo `IFS` (thường là space). Kết quả nối không bảo toàn thông tin rằng argument thứ hai vốn rỗng.

**Nguyên tắc:** Trong Bash/POSIX shell, khi cần **chuyển tiếp nguyên tập arguments** cho một lệnh khác, dùng `"$@"`, không dùng `$*`, `"$*"` hoặc chuỗi ghép tùy ý.

## 7. Tác động của word splitting, `IFS` và pathname expansion

Trong Bash, shell thường thực hiện các expansion theo thứ tự được quy định: brace, tilde, parameter/variable, arithmetic, command substitution, word splitting, filename expansion và quote removal ở những ngữ cảnh thích hợp. **Không phải mọi expansion được thực hiện ở mọi vị trí cú pháp**.

### 7.1. Unquoted `$var` có thể sinh nhiều arguments

```bash
(
    value='one two'
    inspect_args "$value"
    inspect_args $value
)
```

Kỳ vọng với IFS mặc định:

```text
argc=1
arg[0]=<one two>
argc=2
arg[0]=<one>
arg[1]=<two>
```

Đây không phải ứng dụng tự tách chuỗi. **Bash** đã biến một expansion không quote thành nhiều words **trước khi gọi function**.

### 7.2. `IFS` tùy chỉnh thay cách tách trong Bash

```bash
(
    value='red:green:blue'
    IFS=:
    inspect_args $value
    inspect_args "$value"
)
```

Với ví dụ trên, unquoted expansion có thể cho **3 arguments** `red`, `green`, `blue`, trong khi quoted expansion giữ **một** `red:green:blue`. `IFS` không có cùng ý nghĩa cho mọi loại expansion, và còn có quy tắc phức tạp với leading/trailing whitespace, empty fields và ký tự phân cách không thuộc IFS whitespace. Đừng tự viết CSV/TSV parser bằng cách thay `IFS` rồi giả định mọi ô rỗng và quote đều đúng.

### 7.3. Globbing có thể làm số arguments tăng bất ngờ

```bash
# Không cần tạo file: tên thật phụ thuộc current directory.
inspect_args *
inspect_args '*'
```

Trong Bash khi có file phù hợp, `*` không quote có thể trở thành **danh sách nhiều đường dẫn**. Literal `'*'` được quote là **một đối số chứa ký tự sao**. Nếu không có match, Bash mặc định thường giữ literal glob, nhưng `nullglob` và `failglob` thay behavior; Zsh/Fish có quy tắc khác.

### 7.4. Không dùng tên file thật để chứng minh giả định

Nếu current directory chứa dữ liệu nhạy cảm, `inspect_args *` có thể **in tên file nội bộ**. Dùng một thư mục thử riêng đã được cho phép hoặc thay bằng **mẫu giả lập** không đụng file để kiểm tra word splitting. Bản thân globbing cần filesystem state thật, nên không nên cố tái hiện bằng một directory production.

### 7.5. Command substitution có thể mất newline cuối

```bash
(
    value=$(printf 'alpha\n\n')
    inspect_args "$value"
)
```

Trong Bash, command substitution thường bỏ newline cuối của stdout, nên `value` có thể chỉ là `alpha`. Nếu giá trị chứa newlines **ở giữa**, quoted expansion vẫn có thể giữ chúng trong cùng một argument; unquoted expansion có thể tách theo `IFS`. Dùng định dạng có cấu trúc/NUL framing khi cần xử lý dữ liệu có newlines, thay vì suy ranh giới từ output đã mất thông tin.

## 8. Phân biệt shell metacharacters với argument literal

Trong Bash:

```bash
# Dấu > bên trong quotes là dữ liệu.
inspect_args '>'
```

So với:

```bash
# PHẢN DIỆN: > nằm ngoài quotes là REDIRECTION,
# không phải argument. Lệnh này sẽ tạo/truncate file nếu thực thi.
# inspect_args > output.txt
```

Tương tự, `;` có thể kết thúc một command, `|` nối pipeline, `&` có thể yêu cầu chạy background, `$(...)` thực thi command substitution và backslash có thể làm mất ý nghĩa đặc biệt của ký tự theo ngữ cảnh.

### 8.1. Một ký tự `$` literal

```bash
inspect_args '$HOME'
inspect_args "$HOME"
```

Lệnh đầu truyền đúng chuỗi literal `$HOME`. Lệnh sau truyền **giá trị biến `HOME` của shell**. Không phải chương trình đích tự mở rộng `$HOME` trong argument nếu không được thiết kế riêng để làm điều đó.

### 8.2. Dấu nháy literal trong argument

```bash
inspect_args '"quoted text"'
inspect_args \"quoted\ text\"
```

Trong Bash, hai cách trên tạo dữ liệu chứa **ký tự dấu nháy thật**; ví dụ output có thể là `arg[0]=<"quoted text">`. Khác với `inspect_args "quoted text"`, vốn tạo một argument `quoted text` **không chứa dấu nháy**.

### 8.3. Tilde và brace expansion

```bash
(
    inspect_args ~
    inspect_args '~'
    inspect_args file-{a,b}.txt
    inspect_args 'file-{a,b}.txt'
)
```

Trong Bash, `~` không quote ở vị trí phù hợp có thể mở rộng thành home path, `file-{a,b}.txt` có thể thành **hai arguments** ngay cả khi không có file nào tồn tại, còn các chuỗi đã quote giữ literal. Brace expansion là **tính năng Bash/Zsh**, không phải một yêu cầu POSIX `sh`.

## 9. Quan sát chính xác hơn: độ dài, escape và bytes

Các dấu `<...>` giúp nhìn thấy khoảng trắng và chuỗi rỗng, nhưng chưa đủ để phân biệt tab với spaces, newline nằm bên trong một argument hay ký tự Unicode không hiển thị. Một “trạm quan sát” tốt nên có **số lượng, thứ tự, độ dài và biểu diễn không nhập nhằng**.

### 9.1. Bash `%q`: biểu diễn một cách có thể quote lại cho Bash

```bash
inspect_bash_escaped() {
    local n=0 arg
    printf 'argc=%s\n' "$#"
    for arg in "$@"; do
        printf 'arg[%d]: length=%d, bash-escaped=%q\n' \
            "$n" "${#arg}" "$arg"
        ((n += 1))
    done
}

inspect_bash_escaped '' 'a b' $'line1\nline2' '*' 'a"b'
```

Kết quả phụ thuộc chi tiết phiên bản/locale Bash, nhưng sẽ cho thấy **5 arguments** và phân biệt empty string, spaces, newline, glob literal và quote literal. `%q` là **Bash `printf` format extension**; không giả định có cùng behavior trong POSIX `sh`, CMD hay PowerShell.

**Quan trọng:** Kết quả `bash-escaped` là một *biểu diễn* do Bash tạo ra, không phải chuỗi bytes gốc chứa các ký tự backslash/quote được in. Đừng đưa output `%q` vào `eval` hoặc gửi sang shell khác. Việc một string có thể được quote lại **không khiến nó an toàn để thực thi**.

### 9.2. `${#arg}` là độ dài theo shell, không nhất thiết số bytes

```bash
inspect_bash_escaped 'café'
```

Trong một locale UTF-8 phù hợp, Bash có thể đếm **ký tự** khác với số **bytes** của chuỗi UTF-8. Với một số biểu tượng kết hợp nhiều code points, số ký tự cũng không đồng nhất với số grapheme người dùng nhìn thấy. Vì vậy khi so khớp protocol byte-level, không dùng `${#arg}` làm checksum.

### 9.3. Đo bytes bằng dữ liệu giả qua pipe

```bash
(
    arg='a b'
    printf '%s' "$arg" | od -An -tx1
)
```

Trên hệ có `od`, đầu ra thường chứa các bytes hex `61 20 62` cho `a`, space, `b`. Không có newline vì `printf '%s'` không thêm newline. `od` là một **external utility** có thể khác tùy nền tảng; trong ví dụ không gửi secret thật vào stdout hoặc hex dump.

Khi cần kiểm tra một argument có newline ở cuối, đừng dùng `echo` vì nó tự thêm newline. Dùng `printf '%s' "$arg"` để giữ output do đối số cung cấp, xét đúng encoding.

### 9.4. Giới hạn căn bản: argv không chứa NUL bên trong argument

Trên POSIX, mỗi phần tử `argv` là một chuỗi kết thúc bằng **NUL** (`\0`), nên không thể chứa một byte NUL ở giữa một argument. Nếu dữ liệu nguồn có NUL, một số API/shell sẽ không cho truyền, cắt hoặc báo lỗi tùy runtime. Nếu cần truyền binary có NUL, hãy dùng **stdin/pipe, file descriptor hoặc file/API thích hợp**, không cố ép vào text argument.

### 9.5. Quan sát bytes khác với quan sát nghĩa

Hai chuỗi Unicode có thể **hiển thị giống nhau** nhưng dùng các chuỗi code points khác (ví dụ ký tự dấu có thể composed/decomposed). Ngoài ra terminal và font có thể không hiển thị control characters. Khi debug tên file hoặc API protocol, so sánh **độ dài, escaped representation và bytes/normalization** ở đúng layer; đừng chỉ dựa vào mắt nhìn ảnh chụp terminal.

## 10. `argv` đã đúng nhưng option parser của chương trình vẫn có thể sai

Shell thường **không diễn giải** `-n`, `--output`, `--foo=bar` theo ý nghĩa ứng dụng. Sau khi nhận các arguments, chính ứng dụng hoặc CLI library quyết định chúng là options, positional operands hay lỗi.

### 10.1. Dấu `--` kết thúc options khi tool hỗ trợ

Với nhiều CLI theo quy ước POSIX/GNU:

```text
some-tool -- -strange-filename
```

`--` yêu cầu chương trình coi những arguments tiếp theo là operands/positional values thay vì option flags. Nhưng **không phải mọi executable đều hỗ trợ `--`**; phải đọc help/spec của chương trình thực tế.

Tương tự, dùng `./-strange-filename` khi path đó thực sự là một file trong thư mục hiện tại có thể tránh đối số bắt đầu bằng `-` mà **không phụ thuộc** mọi công cụ đều hiểu `--`. Ví dụ này là **đường dẫn minh họa**, không phải yêu cầu tạo file.

### 10.2. Option và value có thể là hai arguments hoặc một

```text
some-tool --output report.txt
some-tool --output=report.txt
```

Lời gọi thứ nhất thường có **hai** arguments sau command, thứ hai **một** argument sau command. Cả hai có thể mang cùng ý nghĩa nếu tool hỗ trợ. Khi ứng dụng báo “missing value”, kiểm tra nó yêu cầu `--name=value` hay `--name value`, liệu argument rỗng đã biến mất hay bị globbing không.

### 10.3. `-abc` không chắc là ba flags

Một số tools gom short options `-a -b -c` thành `-abc`; một số khác hiểu nguyên `-abc` như một value hoặc tên option riêng, và có tools chỉ dùng long options. **Bash không quyết định cách gom**. Cần đối chiếu tài liệu của chương trình nhận.

### 10.4. Exit status của parser có thể giúp phân biệt lỗi

Tool có thể trả exit code khác 0 khi syntax flags sai, khi file không tồn tại, khi permissions thiếu hoặc khi command không chạy. Không giả định mọi CLI dùng cùng status convention. Chụp riêng **stderr + mã thoát**, nhưng không in secrets/arguments thật.

### 10.5. `printf` cũng có grammar riêng

Trong Bash, `printf` là builtin và chuỗi đầu tiên là **format**. Nếu bạn làm:

```bash
printf "$untrusted_value"
```

thì `%` và escape có thể được `printf` **diễn giải trong format**; đây không phải một phép in an toàn cho dữ liệu tùy ý. Chọn:

```bash
printf '%s\n' "$untrusted_value"
```

Ở đây format cố định, input là một **data argument**. Cả hai đều không được dùng để in secret thật lên logs.

## 11. Nhiều parser liên tiếp: `bash -c`, wrappers và SSH

Một nguyên nhân lớn của lỗi “mất một dấu nháy” là có **hai hoặc nhiều interpreter** phân tích command trong các tầng khác nhau.

### 11.1. Bash `-c`: đối số đầu sau code là `$0`

```bash
bash -c '
    printf "inner arg0=<%s>\n" "$0"
    printf "inner argc=%s\n" "$#"
    printf "inner arg1=<%s>\n" "${1-UNSET}"
' label 'alpha beta'
```

Kỳ vọng:

```text
inner arg0=<label>
inner argc=1
inner arg1=<alpha beta>
```

Với `bash -c 'CODE' NAME ARG1 ARG2 ...`, `NAME` trở thành `$0` bên trong inner Bash; `ARG1` là `$1`. Một lỗi phổ biến là tưởng `NAME` luôn là argument thứ nhất và vô tình bỏ mất một value.

### 11.2. Cách chuyển tiếp dữ liệu an toàn hơn khi dùng Bash `-c`

```bash
(
    first='alpha beta'
    second=''
    bash -c '
        printf "inner argc=%s\n" "$#"
        n=1
        for arg in "$@"; do
            printf "arg%s=<%s>\n" "$n" "$arg"
            n=$((n + 1))
        done
    ' inner-label "$first" "$second"
)
```

Shell **ngoài** bảo toàn argument boundaries bằng `"$first"` và `"$second"`; shell **trong** duyệt `"$@"`. Đây tốt hơn việc ghép tất cả giá trị không tin cậy trực tiếp vào text code của `bash -c`.

### 11.3. Lỗi ghép dữ liệu thành code

Phản ví dụ:

```bash
# PHẢN DIỆN: không thực thi với input không tin cậy.
# bash -c "some-command $user_input"
```

Chuỗi `$user_input` có thể chứa ký tự có ý nghĩa khi **inner Bash** parse code. Quoting ở outer shell không tự đảm bảo dữ liệu an toàn ở inner shell. Hãy truyền input thành **positional arguments** tới inner script hoặc dùng API `exec`/spawn trực tiếp với mảng argv.

### 11.4. SSH thường thêm một lớp shell ở máy từ xa

```bash
# Minh họa; đừng chạy khi không có quyền truy cập remote host.
ssh demo@host.example 'printf "%s\n" "$HOME"'
```

Nếu local Bash phân tích dòng này, single quotes giữ nguyên `$HOME` trong dữ liệu gửi tới SSH. Remote launcher/shell phù hợp sẽ mở rộng `$HOME` **ở server**. Ngược lại:

```bash
# $HOME được LOCAL Bash mở rộng trước khi ssh nhận command string.
ssh demo@host.example "printf '%s\n' '$HOME'"
```

`ssh` thường chuyển một **remote command string**, không phải đảm bảo giữ mọi argv boundaries của local shell khi tới executable đích. Do đó test “lệnh đã quote trên laptop” **chưa đủ**; cần xác minh parser của remote shell và tránh nhúng input chưa tin cậy vào command string.

### 11.5. `xargs` tạo lời gọi mới

```bash
# Minh họa với dữ liệu giả; xargs/printf là external tools tùy nền tảng.
printf '%s\n' alpha beta | xargs -n 1 printf 'item=<%s>\n'
```

`xargs` phân tích input, gom thành các invocations rồi gọi chương trình. Đây là **một lớp phân tách/gom lại arguments**, không phải chỉ “truyền stdout thẳng thành argv”. Những tên file có spaces/newlines/quotes có thể bị hỏng khi dùng whitespace-delimited input.

Với dữ liệu file name đúng nghĩa, ưu tiên producer/consumer hỗ trợ **NUL separators**, ví dụ `find -print0` và `xargs -0` trên hệ hỗ trợ, hoặc dùng API filesystem. Không cho rằng NUL-delimited protocol tự xuất hiện chỉ vì shell đang dùng UTF-8.

### 11.6. Khi nào cần script cố định thay vì một chuỗi lệnh?

Nếu command đi qua CI YAML, Makefile, container exec, SSH, `cmd /c` hoặc `bash -c`, mỗi tầng có thể có escaping rules riêng. Với dữ liệu phức tạp, hãy đặt business logic trong **một script riêng, interpreter rõ**, truyền dữ liệu qua **arguments đã tách, stdin/JSON có schema hoặc file được phép**. Đừng cố sửa bằng cách thêm dấu `\` liên tục mà không biết layer nào xử lý nó.

## 12. PowerShell: mảng arguments, functions và native executable không giống nhau

PowerShell có parser và pipeline object-oriented riêng. Một lời gọi function/cmdlet PowerShell **không hoàn toàn tương đương** với việc PowerShell xây command line cho một native Windows executable.

### 12.1. Phép đo bên trong một PowerShell function

```powershell
function Show-DemoArguments {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [object[]] $Remaining
    )

    $items = @($Remaining)
    'argc={0}' -f $items.Count

    for ($i = 0; $i -lt $items.Count; $i++) {
        $value = $items[$i]
        if ($null -eq $value) {
            'arg[{0}]=<NULL>' -f $i
        }
        else {
            'arg[{0}]=<{1}>' -f $i, [string]$value
        }
    }
}

Show-DemoArguments 'alpha beta' '' gamma
```

Đây là **phép thử binding arguments của PowerShell function**, không phải bằng chứng byte-for-byte về `argv` của một native process. `ValueFromRemainingArguments`, parameter binding, array enumeration và chuyển type có quy tắc riêng; đối với edge cases của `-Parameter`, empty arguments hoặc mảng lồng, kiểm tra trên phiên bản PowerShell mục tiêu.

### 12.2. PowerShell call operator `&` có hai tình huống

```powershell
# Gọi PowerShell script block trong CÙNG process:
& { param($value) 'value=<{0}>' -f $value } 'alpha beta'
```

```powershell
# Gọi native executable nếu đã cài; là process mới:
& git.exe --version
```

`&` là **call operator**; nó **không tự nói rằng có OS child process**. Với script block/`.ps1`, code thường chạy trong cùng PowerShell process nhưng scope ngôn ngữ riêng; với native `.exe`, PowerShell yêu cầu OS khởi chạy chương trình mới. Nếu bạn đang quan sát argv, trước tiên phải xác định receiver thuộc loại nào.

### 12.3. Truyền mảng arguments cho native command

```powershell
# Chỉ minh họa, không thực thi khi chưa xác nhận chương trình.
$arguments = @('--mode', 'test', '--output', 'report final.txt')
& some-tool.exe @arguments
```

Splatting một array giúp mô tả **danh sách arguments có chủ ý** ở lớp PowerShell, thay vì tự ghép thành một chuỗi có spaces. Tuy vậy, Windows native process invocation và version PowerShell có thể thay đổi cách serializing quotes/empty arguments; **phải kiểm chứng bằng chương trình nhận** trên runtime thật.

Không dùng:

```powershell
# PHẢN DIỆN: một string nối các arguments, không giữ ranh giới rõ.
$all = '--mode test --output "report final.txt"'
# & some-tool.exe $all
```

Một argument chứa dấu nháy literal không tự thành bốn arguments chỉ vì con người nhìn thấy spaces trong nó.

### 12.4. Windows PowerShell 5.1 và PowerShell 7.3+ có khác biệt

Trên Windows, OS API như `CreateProcessW` nhận một **command-line string** chứ không phải mảng argv POSIX nguyên bản; chương trình đích/runtime có thể tự parse string này. Windows PowerShell 5.1 và PowerShell 7 có những cơ chế chuyển đối số native khác nhau, đặc biệt với embedded quotes và empty arguments.

PowerShell 7.3+ có biến preference **`$PSNativeCommandArgumentPassing`** và các modes như `Legacy`, `Standard`, `Windows` trong các phiên bản hỗ trợ. Nó có thể ảnh hưởng cách arguments được truyền; trên Windows mode lựa chọn cho một số executable như `.bat`/`.cmd` có thể khác với `.exe`. Đừng giả định cùng một dòng lệnh PowerShell cho cùng ranh giới arguments trên mọi phiên bản.

### 12.5. `--%` là stop-parsing token đặc thù, không phải giải pháp chung

Một số phiên bản PowerShell trên Windows hỗ trợ token `--%` để dừng việc diễn giải một phần command text khi gọi native application. Nó có hạn chế về platform, expansion, redirection và cách truyền dynamic values; **không dùng làm phương án mặc định để truyền dữ liệu tùy ý hoặc secrets**.

Khi chẩn đoán native argument parsing, ưu tiên kiểm tra **PowerShell version + native-argument-passing mode + receiver executable/runtime** thay vì chỉ thêm `--%`.

### 12.6. Đừng dùng `Start-Process -ArgumentList` để kết luận đã giữ argv boundaries

`Start-Process -ArgumentList` có cách xây command line riêng; trong những phiên bản PowerShell, array truyền vào có thể được nối và người dùng vẫn cần quoting thích hợp. Khi cần một API có cấu trúc để truyền arguments, xem `.NET ProcessStartInfo.ArgumentList` trên runtime hỗ trợ hoặc thư viện process-spawn với semantic contract rõ; không giả định API đó có mặt trong Windows PowerShell 5.1 dùng .NET Framework.

### 12.7. Ghi chú về object pipeline

PowerShell pipeline có thể truyền **objects**, không chỉ strings; nhận một `string[]` qua function parameter khác với một native program chỉ đọc text argv. Nếu command trả về nhiều output objects, `@(...)` có thể tạo array tương ứng nhưng đó là **pipeline output**, không phải danh sách argv của chương trình đã chạy.

## 13. CMD và batch: `%1`, `%*`, `%~1`, quoting và `cmd /c`

Trong Windows CMD, không áp các quy tắc Bash `$@`/`IFS` để giải thích `%VAR%`, `%1` hay dấu `^`. CMD có parser riêng; script `.bat`/`.cmd` được diễn giải bởi `cmd.exe` với expansions theo thời điểm parse.

### 13.1. Positional parameters trong batch

Một batch file (minh họa, **không cần tạo file** để hiểu) có thể chứa:

```bat
@echo off
echo First as passed: [%1]
echo First with outer quotes removed: [%~1]
echo All batch parameters: [%*]
```

`%1` thường đại diện argument thứ nhất **theo cách CMD/batch parser cung cấp** và có thể bao gồm dấu nháy. `%~1` có thể bỏ một lớp dấu nháy bao quanh argument. `%*` hiển thị chuỗi arguments gộp lại, **không phải một cấu trúc mảng có boundary metadata** đáng tin cậy để debug mọi trường hợp.

**Cảnh báo:** `echo` trong batch là quan sát dạng **text sau expansions**, không tự bảo đảm phân biệt đúng empty arguments, escapes, dấu `&`, `|`, `<`, `>` hoặc các ký tự được CMD parser xử lý. Không chạy các ví dụ thử với input không tin cậy ghép vào batch code.

### 13.2. `cmd /c` thêm một lớp phân tích

```bat
rem Minh họa; cmd.exe child phân tích command string.
cmd /d /c "echo hello"
```

Nếu local caller là PowerShell, PowerShell chuẩn bị argument cho `cmd.exe`, rồi `cmd.exe` **phân tích lại** string do nó nhận. Nếu local caller là CMD, CMD parent cũng có thể mở rộng `%VAR%` theo timing của mình trước khi child parse phần còn lại. Vì vậy không thể suy argv của executable cuối chỉ từ cách bạn nhìn text bên ngoài.

### 13.3. `%VAR%` trong dấu ngoặc có thể được mở rộng sớm

Trong CMD batch, `%VAR%` trong một parenthesized block có thể được mở rộng khi **toàn block được parse**, trước khi chạy lệnh `set` ở bên trong. Khi dùng delayed expansion, `!VAR!` có semantics khác và còn gây vấn đề nếu dữ liệu thật chứa `!`.

Không bật delayed expansion mù quáng để xử lý đường dẫn/secret do người dùng nhập; trước tiên thử **dữ liệu giả có dấu `!`, `%`, `^`, `&` và spaces** trong môi trường phù hợp.

### 13.4. `call` và shell process

Trong batch, `call other.cmd` cho phép chạy batch khác rồi trở về caller; `cmd /c other.cmd` mở một CMD process mới. Việc process env có được giữ lại khác nhau; **đó là process/scope behavior**, không chỉ là quoting của argument. `setlocal`/`endlocal` cũng có thể khôi phục biến của batch.

### 13.5. Windows executable có thể tự parse command line khác nhau

Không phải mọi Windows executable đều dùng cùng C runtime và cùng parser command-line. Một chương trình dùng CRT, một chương trình dùng `CommandLineToArgvW`, một chương trình tự đọc `GetCommandLineW` có thể diễn giải quotes/backslashes theo những quy tắc khác nhau. Một wrapper thử dùng ngôn ngữ khác có thể **không tái hiện 100%** parser của executable đang lỗi.

Khi cần độ chính xác tuyệt đối, **receiver thật** phải cung cấp chế độ debug argv an toàn hoặc bạn cần một instrumented build/harness có đúng parser của receiver; không coi Task Manager command-line field là một mảng argv đã phân tích.

## 14. Zsh và Fish: cùng ý tưởng, cú pháp/expansion khác Bash

Một lời gọi hoạt động trong Bash không tự có cùng arguments khi được nhập vào Zsh hoặc Fish.

### 14.1. Zsh không tách scalar như Bash theo mặc định

```zsh
# Zsh mặc định khi không bật SH_WORD_SPLIT:
value='alpha beta'
print -l -- $value
```

Zsh thường giữ `alpha beta` thành **một argument** khi parameter expansion không quote, trái với Bash có thể tách thành hai theo IFS. Zsh có options như `SH_WORD_SPLIT`, `KSH_ARRAYS`, `NOMATCH` làm đổi semantics; không giả định một mode duy nhất cho mọi Zsh session.

### 14.2. Zsh arrays thường bắt đầu index 1

```zsh
items=(alpha beta)
print -r -- "first=$items[1]"
```

Mặc định Zsh `items[1]` là `alpha`; Bash indexed array thường bắt đầu tại `0`. Vì thế phép đo bằng `${items[1]}` có thể cho kết quả khác ngay cả khi cú pháp gần giống.

### 14.3. Fish dùng `$argv` và list semantics

Trong một **Fish function**:

```fish
function inspect_fish
    printf 'argc=%s\n' (count $argv)
    set -l n 1
    for argument in $argv
        printf 'arg[%s]=<%s>\n' $n "$argument"
        set n (math $n + 1)
    end
end

inspect_fish 'alpha beta' '' gamma
```

Fish có list variables với indexing từ `1`; `count $argv` đếm các phần tử, còn `for argument in $argv` duyệt items. Fish thường dùng command substitution `(command)` thay vì Bash `$(command)`, và không có cùng word splitting cho một scalar unquoted. Phép thử với **empty item** và version cụ thể vẫn cần chạy trên Fish runtime mục tiêu.

### 14.4. Unmatched wildcard không giống nhau

Giả sử không có file phù hợp:

- Bash mặc định thường giữ literal wildcard `*.nonexistent`.
- Zsh mặc định với `NOMATCH` có thể báo `no matches found`.
- Fish thường báo lỗi unmatched wildcard trong nhiều command contexts, với một số ngoại lệ.

Vì vậy nếu glob tạo **0 đối số, 1 literal đối số hoặc lỗi**, vấn đề có thể nằm trong shell expansion trước cả khi executable được gọi. Chẩn đoán phải ghi rõ shell, version, glob options và current directory.

### 14.5. Không thể thay cả bài bằng một lệnh `echo "$@"`

Fish dùng `$argv`; Zsh có những khác biệt expansion arrays; PowerShell có pipeline objects, CMD có `%*`. Hãy chọn **probe đúng interpreter**, chụp số lượng/từng phần tử thay vì copy nguyên Bash snippet sang các shell khác.

## 15. Quan sát từ bên trong chương trình nhận: đáng tin hơn nhìn process list

Nếu cần biết **receiver thực sự nhận gì**, một chương trình test có khả năng in danh sách arguments sau runtime parsing sẽ gần với vấn đề hơn so với đọc lại command text. Chỉ làm trên dữ liệu giả. Những ví dụ dưới đây nhằm minh họa cách tạo **receiver probe**; không tự chứng minh mọi chương trình khác sẽ parse theo quy tắc giống chúng.

### 15.1. Python: `sys.argv` sau runtime processing

Ví dụ **một dòng có thể chạy khi Python đã cài**:

```bash
# Bash local; phần code là argument cho Python -c.
python3 -c 'import sys; print(repr(sys.argv))' 'alpha beta' '' gamma
```

`sys.argv` là danh sách arguments Python nhận sau khi runtime/OS/launcher chuẩn bị. Trong kiểu gọi `python3 -c 'CODE' ARG...`, `sys.argv[0]` thường là `'-c'` và các arguments thực ở những phần tử tiếp theo. Nếu thêm dấu `--` **sau** phần `CODE`, đừng mặc định nó bị interpreter loại bỏ: hãy kiểm tra `sys.argv` theo đúng cú pháp gọi.

Để tập trung chính xác vào user arguments, có thể dùng:

```bash
python3 -c 'import sys; print("argc=",len(sys.argv[1:])); print(repr(sys.argv[1:]))' \
    'alpha beta' '' gamma
```

Ví dụ thứ hai mong thấy **3 user arguments**: `'alpha beta'`, `''`, `'gamma'`. `repr` giúp phân biệt empty strings và escape sequences, nhưng vẫn hiển thị giá trị. **Không chạy với password/token thật**. Python `sys.argv[0]` khi dùng `-c` thường là `'-c'`; không phải tên script file hay tên application thực được OS gọi.

### 15.2. Node.js: `process.argv`

```bash
# Bash local với Node.js đã cài:
node -e 'console.log(JSON.stringify(process.argv))' \
    'alpha beta' '' gamma
```

`process.argv` phản ánh argv mà Node.js runtime trình bày sau khi xử lý options như `-e`. Cách phần tử bắt đầu của `process.argv` được dùng khi `-e` khác khi chạy một file `.js`; **đừng mặc định index `2` luôn là first user argument** cho mọi Node invocation. JSON representation giúp phân biệt `""`, nhưng printing vẫn làm lộ secret nếu input nhạy cảm.

### 15.3. PowerShell làm receiver của local call

```powershell
# Một scriptblock có arguments, chỉ để thử parameter binding.
& {
    param([string]$First, [string]$Second, [string]$Third)
    'First=<{0}>' -f $First
    'Second=<{0}>' -f $Second
    'Third=<{0}>' -f $Third
} 'alpha beta' '' gamma
```

Đây là **PowerShell scriptblock** trong cùng process; tham số được binding theo PowerShell semantics. Nó là phép đo tốt để chẩn đoán **PowerShell function invocation**, nhưng **không thay thế** một native executable probe nếu lỗi nằm ở cách PowerShell serializes native arguments.

### 15.4. Cần đo đúng phiên bản của executable

Nếu ứng dụng thật là một chương trình Windows viết bằng C/C++, một Python probe trên cùng máy không chắc dùng cùng command-line parser. Tương tự một Java, Go hoặc Rust program có thể dùng runtime/launcher khác. Khi có thể, thêm một **diagnostic mode an toàn** vào chính receiver (hoặc build thử) để ghi `argc`, độ dài, positional indexes và **redacted representations**.

Không triển khai public endpoint/flag in full argv trong production. Giới hạn quyền, bật chỉ trong môi trường thử và xóa mọi log test có dữ liệu nội bộ.

## 16. Vì sao `ps`, history, `set -x` và log không chứng minh ranh giới argv?

Nhiều công cụ chẩn đoán hiển thị **một command line string đã được format**, không phải một mảng arguments đầy đủ.

### 16.1. `ps` thường là bản trình bày để con người đọc

```bash
# Chỉ minh họa phép quan sát command list:
ps -ef
```

Tùy OS/tool/options, process display có thể ghép arguments bằng spaces, truncate output, làm mất quotes gốc, hiển thị command-line data theo API OS hoặc bị hạn chế theo quyền. Một dòng:

```text
tool alpha beta
```

không phân biệt chắc chắn `tool` nhận **hai** arguments `alpha` và `beta` hay **một** argument `alpha beta`.

### 16.2. `/proc/.../cmdline` trên Linux có thể chứa NUL-separated data

Trong Linux, `/proc/<pid>/cmdline` thường trình bày các argument strings phân tách bằng NUL; tuy nhiên dữ liệu có thể bị tiến trình thay đổi vùng argv memory, bị giới hạn bởi quyền, namespace, container hoặc khi process zombie. Đây là **cơ chế Linux-specific**, không áp cho mọi Unix/Windows; các giá trị có thể chứa secrets. Không dump `cmdline` của production process lên ticket.

### 16.3. Shell history là source text, không phải argv thật

Bash/Zsh/Fish history lưu những dòng lệnh đã nhập theo chính sách tương ứng. Dữ liệu history có thể cho thấy:

```text
tool "$PATH"
```

nhưng không cho biết `$PATH` tại thời điểm đó chính xác là gì, output command substitution là gì, glob match những file nào hoặc shell options ra sao. History có thể thiếu commands từ script/CI và có thể chứa secrets. Dùng history để tái hiện **nguồn gốc lệnh**, không coi là bằng chứng cuối về argv.

### 16.4. Bash `set -x` gần với bước expansion hơn nhưng không đầy đủ

```bash
# Ví dụ không chứa secrets:
(
    set -x
    printf '<%s>\n' 'alpha beta' ''
    set +x
)
```

Xtrace cho thấy một biểu diễn command sau expansion; format `PS4`, Bash version, locale, shell output và stderr redirection có thể ảnh hưởng cách hiển thị. Nó **không phải một ABI-level argv serialization contract**. Hơn nữa, xtrace có thể in token/password sau expansion, nên **không sử dụng với credentials thật**.

### 16.5. `echo "$*"` làm mất ranh giới ngay khi đo

```bash
show_bad_probe() {
    printf 'joined=<%s>\n' "$*"
}
show_bad_probe 'a b' '' c
```

Chuỗi nối `a b  c` không giúp khôi phục chính xác danh sách gốc nếu items có spaces. Probe tốt phải báo **argc**, in **từng argument riêng** và nếu cần dùng escaped/byte format. Không parse lại output `echo` thành arguments để “xác minh”.

### 16.6. Audit và security logging có thể giữ command line nhạy cảm

Một số EDR, audit daemon hoặc process monitoring agents có quyền lấy command line/metadata khi process bắt đầu. Không có cách nào bảo đảm secret truyền qua argv sẽ vô hình chỉ vì process chạy rất nhanh, bị ẩn trong terminal hay được quote. **Hãy không truyền secrets qua argv** nếu tool có giao thức cấp secret phù hợp.

## 17. Quy trình chẩn đoán có thể lặp lại và không phá dữ liệu

### 17.1. Thứ tự khuyến nghị

```text
Tác vụ nhận sai tham số
           |
           v
Chỉ ra shell/launcher đang parse
           |
           v
Chạy probe với DỮ LIỆU GIẢ
           |
           v
Đếm argc, in từng arg + escaped form
           |
           v
Xác định expansion gây đổi boundaries
           |
           v
Phân biệt lỗi shell và lỗi option parser
           |
           v
Chỉnh quote/array/argv API/launcher
           |
           v
Kiểm thử rỗng, spaces, tabs, newline, glob
           |
           v
Ghi regression test không chứa secrets
```

Nếu lỗi chỉ xuất hiện trong CI/IDE/SSH, lặp phép đo **trong chính bối cảnh đó** với dummy data, không chỉ trên terminal của developer.

### 17.2. Một test matrix tối thiểu

| Ca thử | Lời gọi Bash mẫu | Ranh giới mong muốn |
| --- | --- | --- |
| Không argument | `inspect_args` | `0` |
| Một empty | `inspect_args ''` | `1`, length `0` |
| Hai empty | `inspect_args '' ""` | `2`, mỗi cái rỗng |
| Space trong path | `inspect_args 'a b.txt'` | `1` |
| Dấu tab | `inspect_args $'a\tb'` | `1`, có tab |
| Newline nội bộ | `inspect_args $'a\nb'` | `1`, có newline |
| Wildcard literal | `inspect_args '*'` | `1`, literal `*` |
| Dấu `$` literal | `inspect_args '$HOME'` | `1`, literal `$HOME` |
| Dấu `-` đầu | `inspect_args '-n'` | `1`, literal `-n` |
| Dấu nháy literal | `inspect_args '"a b"'` | `1`, có `"` |
| Giá trị từ biến | `inspect_args "$value"` | `1`, giá trị còn nguyên |
| Nhiều values | `inspect_args 'a b' '' c` | `3`, đúng thứ tự |

Các mẫu dùng Bash-specific `$'...'` khi cần tab/newline. Không mang chúng sang POSIX `sh`, Fish, PowerShell hoặc CMD nếu interpreter đó không hỗ trợ tương tự.

### 17.3. Tiêu chí hoàn thành một bản sửa

Một lỗi “truyền sai argument” chỉ nên coi là đã xử lý khi:

- Xác minh được **đúng executable/script** đang được gọi.
- Đo được **số lượng và nội dung có kiểm soát** của từng argument ở receiver/probe.
- Xác định được **lớp** đã thay đổi ranh giới (local shell, wrapper, remote shell hay option parser).
- Cách sửa không cần `eval`/string concatenation không kiểm soát.
- Chạy được test edge cases trên **shell/runtime/OS cần hỗ trợ**.
- Không lộ secrets hoặc thay đổi file/environment thật để lấy bằng chứng.

## 18. Bảng chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Quan sát hoặc sửa đúng lớp |
| --- | --- | --- |
| Tool nhận 2 paths thay vì 1 | Bash unquoted variable expansion bị splitting | So `inspect_args $path` với `inspect_args "$path"` |
| `--name ""` bị hiểu là thiếu value | Empty argument bị wrapper bỏ, hoặc app tự từ chối rỗng | Đo argc của receiver rồi xem CLI parser |
| Không phân biệt empty và missing | Probe chỉ in `"$*"` hoặc `echo` | Dùng `$#` và duyệt `"$@"` |
| Tool thấy dấu nháy `"` literal | Quotes được escape như dữ liệu | So `'a b'` với `'"a b"'` |
| Dấu `>` không xuất hiện trong argv | Shell đã tạo output redirection | Quote literal hoặc di chuyển redirect theo ý định |
| `*` biến thành nhiều filenames | Unquoted glob expansion | Quote `'*'`; kiểm tra cwd/shell options |
| Bash truyền literal `*.log` khi không match | Glob Bash mặc định | Kiểm tra `nullglob`/`failglob`; không suy từ Zsh |
| Zsh báo `no matches found` | `NOMATCH` mặc định | Chỉnh glob logic theo Zsh và test rỗng |
| Đường dẫn dấu tab/newline trông bình thường | Terminal output làm mất chi tiết | Dùng escaped representation/byte view với dữ liệu giả |
| `bash -c` mất argument đầu | Đầu sau code là `$0` | Thêm nhãn `$0` rồi truyền `$1...` |
| `bash -c`/SSH có lỗi quote | Có nhiều parser, string ghép lại | Chuyển input qua argv/stdin; kiểm tra từng layer |
| Python `sys.argv[0]` không là tên script | Gọi với `-c` | Xem interpreter CLI semantics |
| Node argv index bất ngờ | `node -e` khác chạy file | Kiểm tra entry mode và array thật |
| PowerShell function nhận đúng, `.exe` nhận sai | Native argument serialization/runtime | Test bằng native receiver đúng version |
| PowerShell 5.1 khác PowerShell 7 | Native argument passing mode khác | Xác minh `$PSVersionTable`, `$PSNativeCommandArgumentPassing` khi có |
| CMD `%1` gồm dấu nháy còn `%~1` không | Batch parameter modifier | Xem `%1`, `%~1`, nhưng không coi `%*` là array |
| `%VAR%` trong CMD block cho giá trị cũ | Parse-time expansion | Xem block expansion và delayed expansion |
| Một `-filename` bị coi là option | App option parser | `--` nếu tool hỗ trợ, hoặc path rõ ràng |
| `printf "$value"` in sai | Value bị dùng làm format string | `printf '%s\n' "$value"` |
| Pipeline có output đúng nhưng exit `0` | Stage cuối che lỗi producer | Dùng `pipefail`/`PIPESTATUS` theo shell |
| `ps` hiển thị một chuỗi khó phân biệt | Formatter không giữ argv boundaries | Quan sát receiver với dummy values |
| Chỉ CI lỗi, local chạy đúng | Shell, working dir, quoting, launcher khác | Tạo probe trong chính CI job với giá trị giả |
| SSH in local HOME thay vì remote HOME | Local expansion đã xảy ra | Quote remote expression đúng shell |
| Lệnh được gọi là alias/function không phải executable | Command lookup hoặc startup files | `type`, `command -v`, `Get-Command` phù hợp |
| Một secret xuất hiện trong debug | Trace/probe đang in raw argv | Dừng dump, rotate nếu lộ, dùng redacted probe |

### 18.1. Không dùng một phương pháp quan sát để giải mọi vấn đề

Nếu lỗi ở **Bash expansion**, hàm `inspect_args` có thể đủ. Nếu lỗi ở **Windows native command-line parsing**, cần native receiver theo cùng runtime hoặc instrument application. Nếu lỗi ở **CLI option parsing**, `argc` đúng vẫn có thể dẫn đến option error; phải kiểm tra help, error code và semantics của tool.

### 18.2. Lệnh in có thể thay behavior khi thêm vào script

Việc thêm `printf` hoặc `echo` sau một command có thể làm `$?` bị ghi đè trước khi đo. `set -x` có thể làm lộ dữ liệu, và một probe thêm vòng lặp có thể làm thay timing của lỗi. Khi cần giữ status:

```bash
some-tool --version
rc=$?
printf 'exit_status=%s\n' "$rc"
```

Hãy kiểm tra `some-tool` thực sự là executable được phép và không in thông tin nhạy cảm. Nếu command có pipeline, `$?` mặc định có thể chỉ phản ánh stage cuối; đo từng stage bằng cơ chế riêng của shell.

### 18.3. Đừng dùng dấu phân cách không có escape trong log thật

Format `arg[0]=<...>` là **phép minh họa học tập**. Nếu argument chứa `>`, newline, terminal control sequences hoặc byte không hiển thị, output có thể nhập nhằng. Trong hệ thống thật, dùng **structured logging** với length, index và redacted field, không đưa toàn bộ argument không tin cậy qua terminal formatter.

## 19. Bài tập thực hành có lời giải

Mọi bài tập dùng dữ liệu giả. Với ví dụ không có Bash/PowerShell trên máy, giải thích bằng suy luận trước; nếu thử, chỉ chạy trên shell sandbox được phép. Các bài hỏi **đối số chương trình nhận** khác với câu hỏi **chương trình hiểu option thế nào**.

### Bài 1 — Quotes có được giữ trong argv?

**Câu hỏi:** `inspect_args "report final.txt"` có gửi ký tự `"` vào đối số không?

**Lời giải:** Không. Bash dùng quotes làm cú pháp grouping, rồi **quote removal** trước khi gọi function. `argc=1`, giá trị là `report final.txt`. Muốn ký tự quotes thật, dùng `inspect_args '"report final.txt"'`.

### Bài 2 — Không argument so với chuỗi rỗng

**Câu hỏi:** So `inspect_args` với `inspect_args ""`.

**Lời giải:** Lệnh đầu có `$#=0`; lệnh sau có `$#=1` với một argument length `0`. Quan sát chỉ bằng `printf '%s' "$1"` có thể không phân biệt hai trường hợp.

### Bài 3 — Hai đối số rỗng

```bash
inspect_args '' ''
```

**Lời giải:** `argc=2`, cả hai phần tử rỗng. Nếu dùng `"$*"`, ranh giới hai phần tử có thể mất vì chúng bị nối thành một chuỗi.

### Bài 4 — Path có khoảng trắng

```bash
path='report final.txt'
inspect_args $path
inspect_args "$path"
```

**Lời giải:** Với IFS Bash mặc định, dòng đầu có thể tạo hai args `report`, `final.txt`; dòng thứ hai giữ một arg `report final.txt`. Đây là lỗi shell expansion, không phải bug của function `inspect_args`.

### Bài 5 — `"$@"` khác `"$*"`

**Câu hỏi:** Function nhận `a b` (một argument có space) và `c` (một argument). Cách nào chuyển tiếp đúng sang child Bash?

**Lời giải:** Dùng `child "$@"` để giữ **2 arguments**. `child "$*"` thường đưa **1 chuỗi nối**; `child $*` còn có word splitting/globbing.

### Bài 6 — Biến unset và null

```bash
(
    value=''
    inspect_args "${value-x}"
    inspect_args "${value:-x}"
)
```

**Lời giải:** Expression đầu trả **một empty argument**, vì `value` đã được set dù rỗng. Expression sau trả `x`, vì `:-` xử lý cả null.

### Bài 7 — `IFS=:` thay đổi điều gì?

```bash
(
    value='a:b:c'
    IFS=:
    inspect_args $value
)
```

**Lời giải:** Với Bash và trường hợp đơn giản này, unquoted expansion có thể trở thành 3 args `a`, `b`, `c`. Quote `"${value}"` để giữ nguyên một chuỗi khi đó là ý định.

### Bài 8 — Wildcard có phải một argument?

```bash
inspect_args '*'
inspect_args *
```

**Lời giải:** Dòng đầu luôn truyền literal `*` làm một argument. Dòng sau chịu pathname expansion của shell ở **current directory**; có thể thành nhiều paths, giữ literal hoặc lỗi/empty theo shell/options và matches. Không chạy dòng sau ở thư mục chứa filenames nhạy cảm nếu không được phép in tên.

### Bài 9 — Brace expansion có cần file tồn tại?

```bash
inspect_args file-{a,b}.txt
```

**Lời giải:** Trong Bash, brace expansion có thể tạo **2 arguments** `file-a.txt`, `file-b.txt` ngay cả khi không tồn tại file. Đây không phải `glob` phải match filesystem.

### Bài 10 — Tilde được xử lý ở đâu?

```bash
inspect_args ~
inspect_args '~'
```

**Lời giải:** Tilde unquoted ở vị trí phù hợp thường được shell mở rộng thành home path. Tilde quoted được truyền literal `~`. Receiver không tự tìm HOME cho một argument `~`, trừ khi app có logic riêng.

### Bài 11 — Chuyển hướng có ở argv không?

```bash
# Chỉ phân tích trên giấy: nếu chạy sẽ tạo/truncate file.
# inspect_args 'hello' > output.txt
```

**Lời giải:** Function chỉ nhận argument `hello`; `>`/`output.txt` là **redirection syntax do Bash xử lý**. Không tính chúng như hai positional arguments.

### Bài 12 — `bash -c` và `$0`

```bash
bash -c 'printf "0=%s 1=%s argc=%s\n" "$0" "${1-UNSET}" "$#"' LABEL 'a b'
```

**Lời giải:** `$0=LABEL`, `$1='a b'`, `$#=1`. `LABEL` không phải `$1`, nên nếu dùng sai, script có thể bỏ mất argument thật.

### Bài 13 — Chẩn đoán CLI option

**Câu hỏi:** Program nhận chính xác `['--output', '']` nhưng vẫn báo `invalid output`. Lỗi chắc chắn ở shell quoting?

**Lời giải:** Không. Shell đã giữ value rỗng; **option parser/application validation** có thể từ chối empty path. Cần xem CLI contract; không tự thêm quotes vô ích.

### Bài 14 — Dấu `--` hoạt động ở đâu?

**Câu hỏi:** `--` là cấu trúc buộc **mọi shell** dừng parse options cho mọi chương trình?

**Lời giải:** Không. `--` là convention được **từng tool hoặc builtin** hỗ trợ. Shell có parser riêng; khi `--` trở thành argument của executable, chính executable quyết định nó có ý nghĩa kết thúc options hay không.

### Bài 15 — Vì sao `%*` không tương đương `"$@"`?

**Lời giải:** CMD batch `%*` là biểu diễn dạng text của arguments, không phải array có element boundaries giữ nguyên mọi escaping. Bash `"$@"` duy trì từng positional argument như phần tử riêng. Không dùng `%*`/`echo` để khẳng định chính xác argv đã nhận của một native Windows process.

### Bài 16 — PowerShell function và native command có cùng parser không?

**Lời giải:** Không. PowerShell function/cmdlet dùng parameter binding theo ngôn ngữ PowerShell; native executable nhận command-line/argv theo launcher, OS và runtime riêng. Một scriptblock probe thành công không chứng minh một `.exe` nhận quotes/empty arguments giống hệt, nhất là khi so Windows PowerShell 5.1 với PowerShell 7.3+.

### Bài 17 — `ps` có cho thấy 1 hay 2 args khi chứa spaces?

**Câu hỏi:** Process list hiện `some-tool alpha beta`. Điều đó có chứng minh chương trình có đúng 2 user arguments?

**Lời giải:** Không. `ps` có thể format các arguments thành một text line; không khôi phục chắc chắn ranh giới. Instrumented receiver với **dummy args** hoặc nguồn dữ liệu argv có structured boundaries sẽ đáng tin hơn. Không dump process arguments chứa secrets lên log.

### Bài 18 — Lỗi trong SSH hay ở local Bash?

```bash
ssh demo@host.example "printf '%s\n' '$HOME'"
```

**Lời giải:** Trong Bash local, `$HOME` bên trong outer double quotes được **local mở rộng trước** khi SSH nhận remote command string. Để remote shell POSIX-compatible xử lý `$HOME`, thường dùng single-quoted remote command ở local như `ssh host 'printf "%s\n" "$HOME"'`. Điều đó vẫn cần xem **remote shell thực tế** và policy; không chạy khi chưa có quyền SSH.

### Bài 19 — Tại sao `printf "$value"` không phải một probe tốt?

**Lời giải:** Vì `$value` trở thành **format string** của `printf`; ký tự `%` và backslash escapes có thể làm output sai hoặc bị xử lý không mong muốn. Dùng format cố định `printf '%s\n' "$value"`, chụp argc và từng phần tử; không in secret thật.

### Bài 20 — Thiết kế kiểm thử hồi quy cho đường dẫn phức tạp

**Tình huống:** Một CLI chạy được trên Bash local nhưng lỗi trong CI. Input có path chứa spaces, một optional argument có thể rỗng và tên file có thể bắt đầu bằng `-`. Làm sao chứng minh sửa đúng?

**Lời giải đề xuất:**

1. Xác định shell/launcher của CI và executable/runtime thật, không suy từ terminal developer.
2. Dùng dữ liệu giả như `'report final.txt'`, `''`, `'-file.txt'`; **không dùng production paths hoặc secrets**.
3. Tạo hàm/receiver probe in `argc`, từng argument index, length và escaped representation.
4. Thử lần lượt local Bash, CI shell và một launcher/wrapper trung gian nếu có; khoanh vùng **lớp đầu tiên thay đổi boundaries**.
5. Sửa ở đúng lớp: quote `"$path"`/dùng `"$@"`, array argv, thay string command bằng structured spawn API nếu phù hợp.
6. Nếu CLI hỗ trợ `--`, đặt đúng vị trí để phân biệt path bắt đầu `-` với flags; nếu không hỗ trợ, dùng cách chỉ rõ path theo API của tool.
7. Xác minh `''` được chuyển đúng thành empty argument khi đó là hợp đồng, hoặc để option **vắng mặt** nếu ứng dụng yêu cầu, không đánh đồng hai trường hợp.
8. Chạy test cho spaces, tabs, quotes literal, Unicode, glob characters, empty và no-argument; kiểm tra stderr/exit status.
9. Không dùng `set -x`/full argv dump khi bước thật có credentials; thay bằng probe redacted hoặc dummy values.
10. Lưu regression test trong hệ thống kiểm thử được phép và ghi rõ minimum shell/runtime versions.

**Tiêu chí đạt:** CLI thật nhận đúng các giá trị theo đặc tả; việc sửa giữ nguyên ranh giới đối số trong CI, và test không in dữ liệu nhạy cảm.

## 20. Ghi nhớ

- **Command text khác argv.** Shell diễn giải quotes, expansions, redirections và pipelines trước khi chương trình nhận arguments; option parser của chương trình xử lý một lớp khác sau đó.
- **Đếm trước, in từng phần tử sau.** Bash/POSIX `"$@"` giữ ranh giới; `$#` phân biệt không có argument và có empty argument. `"$*"` nối các phần tử nên không phải probe trung thực.
- **Quotes cú pháp thường biến mất.** `tool "a b"` truyền `a b` không có dấu quote; `tool '"a b"'` truyền dấu quote như dữ liệu.
- **`""` khác không truyền đối số.** Một empty argument có thể ảnh hưởng cách CLI parser chọn default và validate input.
- **Bash unquoted variables có thể bị splitting và globbing.** Với path/scalar muốn giữ nguyên, quote `"$var"`; `IFS` và shell options có thể thay kết quả.
- **Wildcard và braces không giống nhau.** Glob phụ thuộc filesystem/options; Bash brace expansion có thể sinh nhiều values mà không cần file tồn tại.
- **Đo đúng nơi.** Bash function giúp kiểm tra expansion; native receiver phù hợp cần thiết khi vấn đề ở PowerShell/Windows command-line parser hoặc CLI runtime.
- **`bash -c` thêm một parser và `$0` riêng.** Phần tử đầu sau script text là `$0`, không phải `$1`. Dùng `"$@"` để forward arguments.
- **PowerShell function/cmdlet và native `.exe` không đồng nhất.** Cần xét version/mode PowerShell và Windows program's own command-line parsing.
- **CMD, Zsh, Fish có cú pháp riêng.** `%1`/`%*`/`%~1`, Zsh splitting/glob options, Fish `$argv`/list không phải bản sao Bash `$@`.
- **`ps`, history, xtrace không giữ chính xác mọi argv boundaries.** Chúng có thể format, truncate, hoặc ghi secrets; probe là phép đo có giới hạn, không nên chạy với credential thật.
- **Dữ liệu binary/newline cần xem encoding và bytes.** `${#arg}` có thể đếm ký tự theo locale, không phải số bytes; argv POSIX không chứa NUL ở giữa một argument.
- **Đừng dùng dữ liệu làm format string hoặc shell code.** Chọn `printf '%s\n' "$value"`, structured argv APIs, không `eval` input không tin cậy.
- **Tính đúng đắn yêu cầu cả hai lớp:** argv đúng **và** option parser của tool hiểu đúng, cùng exit status phù hợp.
- **Một bản sửa đáng tin cần test edge cases trên launcher thật** bằng dữ liệu giả, không chỉ kiểm tra source text bằng mắt.

## Tài liệu tham khảo

Các tài liệu sau cung cấp quy tắc chính thức về shell parsing, process arguments và sự khác biệt theo phiên bản. Khi triển khai hãy đối chiếu **runtime thật**:

- [GNU Bash Reference Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): các bước expansion, word splitting, pathname expansion và quote removal.
- [GNU Bash Reference Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html): `$#`, `$*`, `$@`, `$?` và `$0`.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `set`, `shift`, `getopts` và các builtins.
- [The Open Group — Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): POSIX shell word expansion, `"$@"` và redirections.
- [The Open Group — exec family](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html): truyền argv và environment cho process.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell command/argument mode và escaping.
- [Microsoft Learn — about_Parameter_Binding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_binding): parameter binding của PowerShell functions/cmdlets.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `$PSNativeCommandArgumentPassing` khi runtime hỗ trợ.
- [Microsoft Learn — CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw): Windows process creation và command line.
- [Microsoft Learn — Parsing C Command-Line Arguments](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments): một tập quy tắc của C runtime trên Windows.
- [Microsoft Learn — CMD batch parameters](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): `call`, `%1`, `%*` và các modifiers.
- [Zsh Manual — Expansion](https://zsh.sourceforge.io/Doc/Release/Expansion.html): word splitting, arrays và glob patterns Zsh.
- [Fish Documentation — Fish for Bash users](https://fishshell.com/docs/current/fish_for_bash_users.html): Fish arguments, variables, lists và expansions.
- [Python Documentation — sys.argv](https://docs.python.org/3/library/sys.html#sys.argv): arguments trình bày cho Python interpreter.
- [Node.js Documentation — process.argv](https://nodejs.org/api/process.html#processargv): arguments trình bày cho Node.js runtime.

**Kết luận:** Khi nghi ngờ lệnh nhận sai tham số, hãy đo **“receiver thấy những phần tử nào?”** trước khi sửa dấu nháy. Phân biệt shell expansion, OS/runtime process invocation và application option parsing; dùng probe theo đúng shell/receiver, dữ liệu giả, kiểm tra edge cases và không đưa secrets vào logs. Đó là cách biến một lỗi “khó hiểu vì quoting” thành bài toán có thể lặp lại, đo đạc và sửa có bằng chứng.
