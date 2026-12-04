# Kiểm tra trích dẫn và ranh giới đối số

Một script sao chép file hoạt động tốt với `report.txt` nhưng thất bại với `Quarter 1.txt`. Một lệnh tìm kiếm làm thay đổi ý nghĩa khi input chứa `*`. Một đường dẫn bắt đầu bằng dấu `-` bị utility hiểu là option. Một hệ thống lấy giá trị từ YAML, truyền qua Bash, SSH rồi tới PowerShell; mỗi lớp lại có luật xử lý dấu nháy khác nhau. Không ít lỗi được gọi chung là “sai quoting” thực chất là **sai ranh giới đối số**: chương trình đích nhận số lượng, giá trị hoặc loại đối số khác với điều người viết script định truyền.

Bài **“Kiểm tra trích dẫn và ranh giới đối số”** thuộc chương **Đánh giá script** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Theo mục tiêu module, chúng ta kết nối shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát, Bash và PowerShell để review script có căn cứ. Trọng tâm không phải thuộc lòng ký tự escape mà là dự đoán **kết quả parsing qua từng lớp** và biết kiểm chứng bằng phép thử an toàn.

> **Nguyên tắc cốt lõi:** Ranh giới đối số được tạo khi shell hoặc process API chuyển một biểu thức thành danh sách arguments. Dấu nháy có thể ngăn word splitting/globbing ở Bash, nhưng không phải là ký tự literal luôn được chuyển cho chương trình. Mỗi shell, API và phiên bản có quy tắc riêng. Đừng “escape thêm một lớp” nếu chưa biết lớp nào đang parse.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt shell source text với các arguments mà command thực sự nhận.
- Đọc một dòng Bash theo các giai đoạn expansion, word splitting, pathname expansion và quote removal.
- Giải thích `"$var"`, `$var`, `'$var'`, `"\$var"` và `"${var}"` theo đúng context.
- Nhận biết khác biệt `$*`, `"$*"`, `$@`, `"$@"` và Bash arrays.
- Xử lý tên file có dấu cách, tab, newline, glob metacharacters, empty string, Unicode và leading dash.
- Phân biệt argument boundary với option parsing và pathname literal.
- Chọn `--`, absolute/relative path prefixes hoặc API literal-path khi utility hỗ trợ.
- Hiểu giới hạn `read`, `IFS`, command substitution, `xargs`, `find` và NUL delimiters.
- Review pipeline, redirection và subshell mà không làm mất status hoặc dữ liệu.
- Nhận diện command injection qua nối chuỗi rồi `eval`, `bash -c`, `sh -c` hoặc `Invoke-Expression`.
- So sánh quoting/interpolation và command invocation trong PowerShell.
- Hiểu PowerShell cmdlet parameters, wildcard `-Path`, `-LiteralPath`, arrays, splatting và native executables.
- Nắm khác biệt PowerShell 5.1/7.x khi truyền arguments tới native commands.
- Biết các bẫy CMD `%VAR%`, `!VAR!`, `^`, dấu nháy và batch blocks.
- Sử dụng Python `subprocess.run([...])` và Node.js `spawn(..., [...])` để giữ ranh giới đối số.
- Phân tích nhiều lớp YAML → shell → SSH/container → command.
- Thiết kế quy trình review: input provenance, tokenization, exact argv, errors, test cases và rollback.
- Thực hành bộ test không phá dữ liệu và giải thích các ví dụ có đáp án.

## 2. Một command có ít nhất ba lớp

~~~mermaid
flowchart LR
    A["Script source text"] --> B["Shell parser and expansions"]
    B --> C["Command and argument boundaries"]
    C --> D["Process launch / function / cmdlet binding"]
    D --> E["Application interprets options, paths and data"]
~~~

Ví dụ Bash:

~~~bash
name='Quarter 1.txt'
viewer "$name"
~~~

Ý định là truyền **một** argument mang giá trị `Quarter 1.txt` cho `viewer`. Nếu dùng `viewer $name`, Bash có thể tạo **hai words** vì unquoted parameter expansion đi qua word splitting. Nếu value chứa `*`, pathname expansion còn có thể thay words bằng filenames thực ở directory hiện hành.

### Bốn câu hỏi khi review

1. **Cú pháp nào được parse?** Bash, POSIX `sh`, PowerShell, CMD hay API?
2. **Value đến từ đâu?** Literal, user input, environment, file, command substitution?
3. **Sau parsing có bao nhiêu arguments?** Những bytes/strings nào vào từng argv entry?
4. **Application hiểu chúng ra sao?** Value hay option, glob hay literal path, một hay nhiều vị trí?

**Không dừng ở việc lệnh “trông có nháy”.** Dấu nháy có thể đúng với shell này nhưng sai với shell khác, hoặc bị lớp trước xử lý mất.

## 3. Trên Unix, argv có ranh giới cấu trúc

Nhiều chương trình native trên Unix-like được khởi chạy bằng `execve`-style APIs với executable path, array arguments và environment entries. Minh họa:

~~~text
source:     tool --input "Quarter 1.txt" --mode fast

argv[0] = "tool"
argv[1] = "--input"
argv[2] = "Quarter 1.txt"
argv[3] = "--mode"
argv[4] = "fast"
~~~

Shell parsing xảy ra trước khi process nhận arguments. Dấu `"` trong source thường **không nằm trong argv[2]**: chúng khiến space không chia argument.

### Tên file có newline không phải hai argv entries

Trên Unix argv entries được phân định bằng byte NUL, nên một entry không thể chứa NUL nhưng có thể chứa **space, tab, newline và nhiều ký tự khác**. Vì thế “mỗi dòng text là một filename” không phải protocol an toàn cho tên file bất kỳ.

### Windows khác ở lớp launch

Windows process creation theo Win32 thường truyền một **command-line string** và runtime/ứng dụng đích parse nó thành argv theo các luật riêng. Không áp nguyên xi mô hình Unix `execve(argv)` cho mọi Windows native program.

## 4. Bash expansion có thể thay số lượng arguments

Các bước liên quan trong Bash thường gồm parameter expansion, command substitution, arithmetic expansion, word splitting, pathname expansion và quote removal; có nhiều ngoại lệ theo ngữ cảnh như assignments hoặc `[[...]]`.

| Source trong Bash | Kết quả thông thường |
| --- | --- |
| `"$name"` | Một argument, giữ spaces và glob chars |
| `$name` | Có thể zero, một hoặc nhiều arguments sau splitting/globbing |
| `'$name'` | Literal string `$name` |
| `"\$name"` | Literal string `$name` |
| `"${name}"` | Một argument, ranh giới tên biến rõ |
| `"${items[@]}"` | Một argument cho mỗi Bash array element |
| `"${items[*]}"` | Một argument ghép elements bằng separator liên quan `IFS` |
| `$((2+3))` | Arithmetic expansion tạo numeric text |

**Không mọi vị trí đều hoạt động giống command arguments:** assignments, `case`, `[[...]]`, redirections và một số shell constructs có expansion rules riêng. Review phải xác định chính xác context.

## 5. Single quotes trong Bash bảo toàn literal text

~~~bash
printf '%s\n' '$HOME'
~~~

Bash truyền literal `$HOME`, không expand biến. Trong single-quoted span, không thể dùng backslash để escape trực tiếp một literal single quote ngay trong span đó.

### Ghép những quoted segments vào cùng một word

~~~bash
printf '%s\n' 'it'"'"'s ready'
~~~

Đây là một word ghép từ nhiều segments với value `it's ready`.

### PowerShell có quy tắc khác

Trong PowerShell, single-quoted strings cũng không expand `$var` như double quotes, nhưng escape một literal single quote bằng cách lặp `''`. Không copy Bash quote-joining syntax sang PowerShell như công thức chung.

## 6. Double quotes trong Bash giữ word boundary

~~~bash
path='Quarter 1.txt'
printf '<%s>\n' "$path"
~~~

Một argument được truyền có value `Quarter 1.txt`. Double quotes cho phép variable expansion nhưng ngăn word splitting/pathname expansion của value trong các command argument contexts thông thường.

### Không phải lá chắn cho mọi rủi ro

- `"$(command)"` trong Bash dùng cú pháp `$(command)` để thực thi **command substitution** rồi đưa stdout vào word đã quote; double quotes không ngăn chạy command bên trong.
- Quoting không loại bỏ command substitutions đã được viết trong script source.
- `"$untrusted"` giữ một argv entry nhưng ứng dụng đích vẫn có thể hiểu nó là option, path traversal hoặc dữ liệu sai schema.
- Chỉ quote không thể làm input tự thành trusted hay khiến script có quyền thấp hơn.

~~~bash
result="$(printf 'safe data')"
printf '%s\n' "$result"
~~~

Command substitution thực thi lệnh bên trong, thay stdout vào value. Trong trường hợp cụ thể `printf` là harmless, nhưng một substitution khác có thể có side effects dù expression được đặt trong double quotes.

## 7. Lab A — In số arguments và từng giá trị

Dùng Bash trong một subshell, chỉ in dữ liệu giả:

~~~bash
(
    name='Quarter 1.txt'
    show() {
        printf 'argc=%d\n' "$#"
        local i=0
        for arg in "$@"; do
            printf 'arg[%d]=<%s>\n' "$i" "$arg"
            i=$((i + 1))
        done
    }

    printf 'unquoted:\n'
    show $name

    printf 'quoted:\n'
    show "$name"
)
~~~

### Dự đoán và đáp án

Với `IFS` mặc định, unquoted tạo hai arguments `Quarter` và `1.txt`; quoted tạo **một argument** `Quarter 1.txt`. Vì `show` là Bash function, `"$@"` biểu diễn chính xác positional parameters của lần gọi.

Không lấy echo command từ CI làm nguồn duy nhất để suy argv: log được nối chuỗi có thể đánh mất ranh giới. Trong lab, hãy log số lượng arguments và từng value với dữ liệu giả.

## 8. Lab B — Unquoted value chứa glob

Ví dụ chỉ tạo file trong một directory tạm của người học:

~~~bash
(
    lab=$(mktemp -d) || exit 1
    trap 'rm -f -- "$lab/a.txt" "$lab/b.txt"; rmdir -- "$lab"' EXIT

    : > "$lab/a.txt"
    : > "$lab/b.txt"
    cd "$lab" || exit 1
    value='*.txt'

    printf 'unquoted:\n'
    printf '<%s>\n' $value

    printf 'quoted:\n'
    printf '<%s>\n' "$value"
)
~~~

### Kết quả

Unquoted `$value` có thể được pathname expansion thành `a.txt` và `b.txt`. Quoted `"$value"` giữ literal `*.txt` trong **một** argument. Nếu glob không match, các Bash options như `nullglob` và `failglob` có thể đổi hành vi; không dùng kết quả glob từ untrusted input như một protocol an toàn.

Lab chỉ tạo/xóa các file của chính nó. Trên hệ không có `mktemp` hoặc có filesystem policy đặc biệt, phân tích trên giấy; không sửa quyền hệ thống và không chạy `rm -rf`.

## 9. Empty string là một argument có thật

Bash có thể phân biệt “không truyền argument” với “truyền một argument rỗng”:

~~~bash
count_args() {
    printf 'argc=%d\n' "$#"
    for arg in "$@"; do printf 'value=<%s>\n' "$arg"; done
}
count_args
count_args ""
~~~

### Đáp án

Lần gọi đầu có `argc=0`; lần thứ hai có `argc=1` với value rỗng. Một unquoted expansion của empty variable ở vị trí command argument thông thường có thể biến mất hoàn toàn, khiến option/value bị lệch.

Nếu option của ứng dụng coi empty string là “xóa filter”, caller phải truyền một argument rỗng, không phải bỏ hẳn đối số.

## 10. `"$@"` giữ ranh giới positional parameters

Trong Bash và nhiều POSIX-like shells, `"$@"` là cách chuyển tiếp positional parameters, mỗi field giữ riêng:

~~~bash
forward() {
    target "$@"
}
forward 'first file.txt' '' '*.json'
~~~

`target` sẽ được gọi với ba arguments nếu nó tồn tại: tên file chứa space, empty string và literal `*.json`.

| Biểu thức trong command-argument context | Ý nghĩa thường gặp |
| --- | --- |
| `"$@"` | Mỗi positional parameter thành một argument |
| `"$*"` | Ghép toàn bộ thành **một** argument, dùng separator liên quan `IFS` |
| `$@` hoặc `$*` | Có thể split/glob, làm mất boundaries |
| `"${items[@]}"` | Mỗi Bash array element thành một argument |
| `"${items[*]}"` | Ghép array elements thành một argument |

### Không có arguments

Với `$#=0`, `"$@"` mở rộng thành **không arguments**, còn `"$*"` có thể tạo một argument rỗng theo Bash semantics. Reviewer cần kiểm tra edge case khi command bắt buộc có input.

## 11. Bash arrays giữ nhiều argument riêng biệt

**Không lưu cả danh sách arguments vào một string rồi hy vọng shell tách đúng.**

~~~bash
# Sai: không phân biệt chính xác boundary của filenames:
files='one.txt Quarter 1.txt'
tool $files

# Đúng cho Bash khi từng filename đã là dữ liệu riêng:
files=('one.txt' 'Quarter 1.txt')
tool "${files[@]}"
~~~

Với option names/value:

~~~bash
args=(--format json --output 'Quarter 1.json')
tool "${args[@]}"
~~~

### Đừng tự ghép dấu nháy vào string

Nếu có biến `files='"one.txt" "Quarter 1.txt"'`, `tool $files` không reparses các dấu nháy đến từ variable expansion thành quote syntax. Cố “chữa” bằng `eval` tạo một lớp parsing mới và mở nguy cơ command injection.

Mảng giữ **exact boundaries**, nhưng không biến dữ liệu thành trusted. Một element `--delete` có thể vẫn được ứng dụng đích hiểu là option nguy hiểm, vì đó là **lớp option parsing sau argv**.

## 12. Dấu nháy trong source khác literal quote trong dữ liệu

~~~bash
message="hello world"
tool "$message"
~~~

Thông thường ứng dụng nhận `hello world`, **không** nhận hai ký tự `"`. Nếu muốn hai ký tự quote là dữ liệu:

~~~bash
literal='"hello world"'
printf 'payload=%s\n' "$literal"
~~~

Cần phân biệt ba tầng: (1) quote trong shell source điều khiển parsing, (2) quote trong variable value là ký tự dữ liệu, (3) ứng dụng có thể parse lại dữ liệu theo JSON/SQL/regex/command language khác.

## 13. Một quoted argument vẫn có thể chứa ký tự đặc biệt

~~~bash
payload='a;b & c | *.txt'
printf '<%s>\n' "$payload"
~~~

Value trên không tự thành shell commands, pipeline hoặc glob sau variable expansion đã quote. Nó vẫn là **một argument**.

Nhưng nếu application đích parse value như regex, SQL, template, script hoặc path, chính ứng dụng có thể gán ý nghĩa đặc biệt. Đừng dừng review ở shell boundary mà bỏ qua các protocol tiếp theo.

## 14. Filename bắt đầu bằng `-`: quote chưa giải quyết option parsing

Giả sử input filename là `-report.txt`. Trong Bash:

~~~bash
filename='-report.txt'
tool "$filename"
~~~

Bash truyền **đúng một argument** `-report.txt`, nhưng utility có thể xem nó là option vì ký tự đầu là `-`.

### Hai cách phòng vệ tùy utility

~~~bash
tool -- "$filename"
~~~

Nhiều POSIX/GNU utilities hỗ trợ marker `--` để kết thúc options. **Không phải mọi ứng dụng đều hỗ trợ**: kiểm tra help/manual.

Với path tương đối đến file trong cwd:

~~~bash
filename='-report.txt'
tool "./$filename"
~~~

Ứng dụng sẽ nhận `./-report.txt` thay vì argument bắt đầu bằng `-`. Điều này hữu ích với các tools nhận paths, nhưng không tự xử lý path traversal hoặc bảo vệ ứng dụng khỏi các kiểu syntax khác.

### Sai lầm dễ gặp

`cp "$src" "$dst"` đã bảo toàn boundaries, nhưng `src` có thể bắt đầu `-` nếu được truyền trực tiếp. Với coreutils có thể dùng `cp -- "$src" "$dst"`; còn với utility khác, tìm cách tương đương được tài liệu hóa.

## 15. Glob, regex và literal path là ba ngôn ngữ khác nhau

Ví dụ:

~~~bash
pattern='*.txt'
search-tool "$pattern"
~~~

Bash chỉ bảo toàn literal `*.txt`; **search-tool** có thể diễn giải argument như glob hoặc regex tùy hợp đồng.

| Tầng | Ví dụ | Ai diễn giải? |
| --- | --- | --- |
| Bash pathname expansion | Unquoted `$pattern` | Shell có thể chuyển pattern thành filenames |
| Utility glob option | `tool --include '*.txt'` | Utility tự chọn những files khớp |
| Regex data | `grep -E 'a.*b' file` | `grep` parse pattern |
| Literal path | `cat -- './*.txt'` | OS/filesystem tra file thật có ký tự `*` nếu tồn tại |

Quoting chỉ kiểm soát **shell expansion**; nó không thể tự biến regex thành literal regex, cũng không tự ngăn đường dẫn chứa `..` hoặc symlink traversal.

### Dùng flags đúng

Nhiều utilities có flags phân biệt fixed-string pattern và regex/glob, ví dụ `grep -F` khác `grep -E`. Reviewer nên xác định command contract thay vì thêm quote tùy tiện.

## 16. Tabs, newlines và IFS tạo ranh giới khó thấy

Một variable có thể chứa newline:

~~~bash
(
    value=$(printf 'part one\npart two')
    printf 'quoted=<%s>\n' "$value"
)
~~~

Với default `IFS`, unquoted expansion thường split theo whitespace, làm mất ranh giới gốc.

### Vì sao `for file in $(ls)` không an toàn?

~~~bash
# Không dùng cho filenames tùy ý:
for file in $(ls); do
    printf '%s\n' "$file"
done
~~~

Output `ls` có định dạng cho người đọc, và command substitution + splitting không thể phân biệt tên file chứa space/newline khỏi nhiều names. File names có ký tự đặc biệt còn có thể được quote/escaped theo options/locale, gây parsing sai.

### Dùng filesystem enumeration phù hợp

Với Bash, nhiều trường hợp chỉ cần:

~~~bash
for file in ./*; do
    [[ -e "$file" || -L "$file" ]] || continue
    printf 'path=<%s>\n' "$file"
done
~~~

Globbing ở đây **cố ý** được thực hiện trên pattern literal `./*` trong source. Mỗi pathname expansion result được đưa như một word, và `"$file"` giữ trọn nó khi sử dụng. Cần xử lý dotfiles, symlinks và filesystem races theo mục tiêu.

## 17. NUL-delimited filenames khi cần truyền danh sách tùy ý

Tên file Unix có thể chứa newline nhưng không chứa NUL. Vì vậy `NUL` thường là separator an toàn khi chuyển danh sách filenames qua stream.

GNU/compatible tools:

~~~bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'file bytes represented safely by Bash variable: %q\n' "$file"
done
~~~

### Điều kiện

- `find -print0` được GNU/BSD và nhiều implementations hỗ trợ, nhưng không bắt buộc của mọi POSIX `find` cũ.
- `read -d ''` là Bash-specific; POSIX `read` không hỗ trợ đồng nhất.
- Pipeline while loop trong Bash thường chạy subshell, nên biến set trong loop không tự trở về caller.
- `printf '%q'` chỉ là Bash-oriented debug representation.
- NUL protocol giữ **record boundaries**, nhưng vẫn cần quote biến khi sử dụng.

### Nếu dùng `xargs -0`

~~~bash
find . -type f -print0 | xargs -0 -r command
~~~

`-0` và `-r` có portability differences (ví dụ `-r` không thống nhất trên BSD/macOS). `xargs` có thể gom nhiều paths vào một invocation, thay behavior của command. Đừng dùng khi bạn cần **chính xác một process trên mỗi file** trừ khi kiểm soát batching.

## 18. Đọc text lines bằng `read -r`, không dùng `for x in $(cat file)`

Với một text file được phép đọc:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
    printf 'line=<%s>\n' "$line"
done < input.txt
~~~

`IFS=` tránh trim leading/trailing IFS whitespace; `-r` ngăn backslash escapes bị xử lý theo cách `read` mặc định. Điều kiện `|| [[ -n "$line" ]]` hỗ trợ dòng cuối không có terminating newline.

### Không áp cho binary

Bash variables không lưu NUL bytes và `read` có encoding/locale limitations. Khi input là binary hoặc CSV/JSON có multiline records, dùng **parser phù hợp định dạng**, không xem mỗi line là một data record mặc định.

## 19. Command substitution làm mất trailing newlines

~~~bash
value=$(printf 'alpha\n\n')
printf '<%s>\n' "$value"
~~~

Bash command substitution thường bỏ **tất cả trailing newline characters** khỏi stdout captured. Nếu newline cuối là dữ liệu có ý nghĩa, đây là một chuyển đổi làm mất thông tin.

### Đừng dùng `$(cat binaryfile)`

Shell variables không chứa NUL, substitution còn có thể thay đổi dữ liệu. Với byte-exact files, dùng file descriptors/pipes hoặc application API nhận bytes trực tiếp.

### Ranh giới vẫn cần quotes

~~~bash
value=$(printf 'Quarter 1')
tool "$value"
~~~

Command substitution tạo string, nhưng double quotes ở **vị trí sử dụng** mới ngăn splitting/globbing thông thường cho string đó. “Command được đặt trong `$(...)`” không tự bảo đảm argument boundary khi sử dụng unquoted result.

## 20. Newline khi in debug và printf format string

Một reviewer thấy:

~~~bash
printf "$user_value"
~~~

Đây là mẫu xấu nếu input không tin cậy: `printf` sẽ parse **format string** từ dữ liệu, nên `%s`, `\n` và directives khác có thể thay cách in. Nó không nhất thiết thành command injection, nhưng có thể phá log/data integrity.

Tốt hơn:

~~~bash
printf '%s\n' "$user_value"
~~~

### Nguyên tắc

**Dữ liệu thuộc argument data**, không đặt dữ liệu vào vị trí format string, shell source, regex code hoặc option syntax trừ khi đúng mục đích và đã validate theo ngôn ngữ tương ứng.

## 21. `eval`: biến dữ liệu thành shell code mới

Một mẫu nguy hiểm:

~~~bash
# KHÔNG chạy với dữ liệu không tin cậy:
cmd="tool --input $user_input"
eval "$cmd"
~~~

`eval` khiến shell **parse lại** string như source code. Nếu `user_input` chứa shell metacharacters, substitutions hoặc redirects, chúng có thể trở thành cú pháp có tác dụng thay vì data.

### Vì sao chỉ thêm quotes cho `eval` chưa đủ?

~~~bash
eval "$cmd"
~~~

Double quotes ở vị trí `"$cmd"` chỉ làm string thành một argument cho built-in `eval`. Bản thân `eval` **chủ động parse argument đó như shell code**. Do đó quote không bảo vệ ranh giới tiếp theo.

### Thay bằng argv array

~~~bash
args=(--input "$user_input" --format json)
tool "${args[@]}"
~~~

Ở đây `user_input` vẫn là **một** argument; không có lớp reparsing bằng shell code. Điều đó không thay thế validation của `tool` nếu nó cho option names hoặc xử lý paths nhạy cảm.

### Quy tắc review

Khi thấy `eval`, `source`, `bash -c`, `sh -c`, `Invoke-Expression` hoặc template tạo shell script từ data, dừng và xác định: **input nào đi vào vị trí source code, ai kiểm soát nó, có thiết kế API dạng argv thay thế không?**

## 22. `bash -c` cần phân biệt script code và positional arguments

`bash -c` nhận một **script string**, rồi các arguments tiếp theo; argument đầu tiên sau script được dùng làm `$0`, các arguments còn lại thành `$1`, `$2` và `$@`.

### Mẫu giữ data nằm ngoài script source

~~~bash
path='Quarter 1.txt'

bash -c '
    printf "arg1=<%s>\n" "$1"
' _ "$path"
~~~

Kết quả trong child: một argument `Quarter 1.txt` là `$1`.

### So sánh cách làm kém an toàn

~~~bash
# KHÔNG sử dụng với untrusted value:
bash -c "printf '%s\n' $path"
~~~

Trong cách thứ hai, parent shell mở rộng `$path` vào script string trước khi child Bash parse. Input có thể làm thay đổi câu lệnh sau một lần parsing mới.

### Ý nghĩa của placeholder `_`

Trong mẫu đầu, `_` được dùng làm `$0` để `"$path"` trở thành `$1`. Nếu quên placeholder và chỉ truyền `bash -c '...' "$path"`, child có thể dùng path làm `$0`, còn `$1` trống.

## 23. `sh -c`/`sudo sh -c` làm thay đổi nơi redirection chạy

Xem ý tưởng:

~~~bash
sudo tool >output.txt
~~~

Shell **hiện tại** xử lý `>output.txt` trước/khi launch `sudo`. File output được mở theo quyền của shell caller, không tự bằng quyền của `tool`.

Nếu gói toàn bộ câu lệnh vào shell nâng quyền:

~~~bash
# Concept only; không chạy khi chưa được ủy quyền:
sudo sh -c 'tool > /protected/output.txt'
~~~

thì shell được gọi bên trong sẽ xử lý redirection theo identity mà nó thực chạy. Đây là **ranh giới privilege và shell parsing khác**.

### Lỗi bảo mật

Khi user input được nối vào `sh -c '...'`, dữ liệu có thể trở thành shell code ở privilege khác. Không dùng workaround “đưa tất cả vào sudo shell” để chữa lỗi quoting/permission.

### Cách tốt hơn

Tách quyền cho thao tác tối thiểu; dùng argv/IPC được validate và utility có API rõ ràng; không truyền untrusted text vào privileged shell parser.

## 24. Quoting cho đường dẫn khác kiểm tra đường dẫn

~~~bash
base='/srv/app/public'
relative='../secret.txt'
path="$base/$relative"
tool -- "$path"
~~~

Double quotes giữ một argv entry, `--` có thể ngăn option parsing; **nhưng** `../secret.txt` vẫn có ý nghĩa traversal với filesystem/application.

### Chỉ kiểm tra prefix string là chưa đủ

`"$path"` không tự chứng minh object nằm dưới base sau symlink resolution, bind mount, canonicalization hoặc rename race. Với paths không tin cậy, dùng validated resource identifiers và OS-level containment theo threat model.

### Phân biệt lexical và filesystem equality

Hai strings khác nhau có thể cùng trỏ tới một file qua symlink/hard links. Một chuỗi có dấu space hoặc Unicode normalization khác không thể được “sửa” bằng cách thêm hoặc bỏ quotes sau khi đã vào filesystem APIs.

## 25. Array không có nghĩa utility đích nhận an toàn

Ví dụ:

~~~bash
args=(--output "$output_file" --input "$user_file")
report-tool "${args[@]}"
~~~

Bash giữ đúng ranh giới fields. Nhưng reviewer còn cần:

- `report-tool` có hỗ trợ `--output`, `--input` không?
- Value `$user_file` có thể bắt đầu bằng `-` và bị hiểu nhầm theo option grammar?
- `$output_file` có thể trỏ tới path nhạy cảm hoặc symlink không?
- Có cần kiểm tra output parent directory, ownership và permissions?
- Application có tự parse string thành expressions/code/URL nữa không?
- Kết quả exit status và stderr có được giữ khi logging/pipeline không?

**Quoting là điều kiện cần thường gặp để bảo toàn arguments, không phải chứng nhận bảo mật cho toàn tác vụ.**

## 26. Đánh giá redirection trước khi nhìn arguments

~~~bash
command --input "$input" >"$output" 2>"$error_log"
~~~

Ở đây `"$input"` là **argument của command**, nhưng `"$output"` và `"$error_log"` là **redirection operands do shell mở file**, không phải values được truyền qua argv đến ứng dụng.

### Hệ quả

- Quyền tạo/ghi file phụ thuộc shell process identity.
- Một redirection failure có thể làm command **không được khởi chạy**.
- Output file có thể bị truncate trước khi command sinh data.
- Quote đúng không loại bỏ rủi ro symlink attacks, wrong cwd hoặc overwrite ngoài ý muốn.
- Status của command/wrapper và stderr cần được đọc riêng.

### Kiểm tra thêm

Nếu dùng `2>&1`, xem **thứ tự** các redirects; `command >all.log 2>&1` khác `command 2>&1 >out.log`. Trộn stdout/stderr vào một stream có thể phá JSON parser downstream và làm mất stream identity.

## 27. PowerShell có expression mode và argument mode

PowerShell không đơn giản là Bash với cú pháp biến khác. Nó có parser, object pipeline và command invocation model riêng. Ví dụ:

~~~powershell
$name = 'Quarter 1.txt'
Write-Output $name
~~~

`$name` là PowerShell variable. Khi truyền một string value tới PowerShell cmdlet, PowerShell có **parameter binding**; nó không tự áp chính xác các bước Bash `IFS` word splitting và globbing cho variable value.

### Dữ liệu không tự bị chia theo dấu cách

~~~powershell
$name = 'Quarter 1.txt'
Write-Output "<$name>"
~~~

Một string variable chứa space vẫn là một giá trị string theo PowerShell expression semantics, không tương đương unquoted Bash `$name`.

### Nhưng native executables cần phiên bản và host

Khi gọi native program, PowerShell chuyển argument values qua process creation. Trên Windows, command line encoding/parsing có khác biệt; không suy một string hiển thị trong PowerShell luôn biến thành cùng argv trên mọi native runtime.

### Review đúng ngữ cảnh

Trước khi sửa quoting, xác định command là **alias/function/cmdlet** hay **native executable**:

~~~powershell
Get-Command tool -All
~~~

Đây là lookup read-only nếu command tồn tại; nên xác định chính xác type và source.

## 28. Single và double quoted strings trong PowerShell

~~~powershell
$name = 'Lan'
Write-Output 'Hello $name'
Write-Output "Hello $name"
~~~

Single quoted string tạo literal `Hello $name`; double quoted string expand variable thành `Hello Lan`.

### Double quotes và subexpressions

~~~powershell
$item = [pscustomobject]@{ Name = 'demo' }
Write-Output "Name: $($item.Name)"
~~~

`$(expression)` là PowerShell subexpression syntax trong expandable strings. Không coi đây là Bash command substitution; expressions có thể gọi functions/methods nên vẫn có thể có side effects.

### Escape quotes

~~~powershell
Write-Output 'It''s ready'
Write-Output "He said ""hello"""
~~~

Trong PowerShell, ký tự escape của ngôn ngữ là backtick (U+0060), không phải backslash. Ví dụ này dùng cách lặp dấu nháy (doubling) để giữ ký tự quote trong string, không cần viết escape character; khi sửa, phải theo đúng PowerShell grammar.

### Không áp Bash backslash escaping

Trong PowerShell, backslash thường là directory separator hoặc ký tự literal string, không phải universal escape char giống Bash. Quoting một Windows path có spaces là một chuyện, còn parser wildcard/option trong cmdlet là chuyện tiếp theo.

## 29. PowerShell `-Path` và `-LiteralPath`

PowerShell FileSystem provider cmdlets thường có parameter `-Path` hỗ trợ wildcard patterns. Nếu filename thật là `[report].txt`, truyền nó như một string argument **chưa chắc** được coi là literal path.

~~~powershell
$name = '[report].txt'

# Có thể coi [report] là pattern theo provider semantics:
Get-Item -Path $name

# Yêu cầu literal path khi cmdlet hỗ trợ:
Get-Item -LiteralPath $name
~~~

### Vì sao điều này khác Bash quoting?

Ở đây wildcard interpretation nằm trong **PowerShell parameter/provider layer**, sau khi string argument đã được tạo đúng. Quoting chỉ bảo toàn string; `-LiteralPath` mới thay semantics của cmdlet.

### Review

- Cmdlet có hỗ trợ `-LiteralPath` hay không?
- Path có wildcard metacharacters `*`, `?`, `[ ]` không?
- Input có phải relative path, UNC, provider path hay URL?
- Application có cần resolve links và kiểm soát authorization/resource boundary?

Không thay mọi `-Path` thành `-LiteralPath` mù quáng: khi người dùng cố ý muốn wildcard enumeration, semantics phải được quy định rõ.

## 30. PowerShell invocation operator `&` không eval cả dòng string

~~~powershell
$tool = 'git'
& $tool --version
~~~

`&` gọi command từ một string/command expression chứa **tên hoặc path command**. Nhưng:

~~~powershell
$whole = 'git --version'
& $whole
~~~

không tương đương với shell parsing `git --version`: PowerShell cố tìm một command có tên/path bằng toàn string `git --version` (hoặc áp command discovery tương ứng), thay vì tự tách thành executable và option.

### Tốt hơn: giữ command và arguments riêng

~~~powershell
$tool = 'git'
$argv = @('--version')
& $tool @argv
~~~

Splatting array giúp chuyển mỗi element thành một argument đối với PowerShell invocation. Native program behavior vẫn cần kiểm tra PS version/runtime và launcher semantics.

### Không dùng `Invoke-Expression` để “biến string thành command”

`Invoke-Expression $whole` parse và execute string như PowerShell source code. Nếu string có untrusted data, một lớp injection xuất hiện. Thay bằng `&` với trusted command path và structured arguments; không cho caller tùy ý chọn executable privileged.

## 31. PowerShell arrays và splatting giữ đối số có chủ đích

~~~powershell
$paths = @('Quarter 1.txt', '[report].txt', '')
$tool = 'some-native-tool'
& $tool @paths
~~~

Ví dụ minh họa; tool giả định phải tồn tại và được cấp phép. Cần phân biệt:

- `@paths` là **splatting** các elements của array thành arguments cho invocation.
- `$paths` như một expression có thể được pipeline/parameter binding xử lý theo command type/position.
- Một array element rỗng có thể được truyền như empty argument trong PowerShell versions/native argument modes hỗ trợ; một số legacy native quoting behaviors có thể không bảo toàn như dự kiến.
- Splatting một hashtable cho cmdlet có thể bind **named parameters**.

### Named splatting trong cmdlet

~~~powershell
$options = @{
    LiteralPath = '.\Quarter 1.txt'
    ErrorAction = 'Stop'
}
Get-Item @options
~~~

Một hashtable splat không phải môi trường OS và không phải string command script; key/value binding được PowerShell xử lý theo cmdlet parameter contract.

### Lưu ý error handling

Một command không spawn được khác một native executable spawn thành công rồi trả nonzero. Khi review, thu đúng `$?`, `$LASTEXITCODE` hoặc terminating/non-terminating error records theo loại command.

## 32. PowerShell argument boundary với `--` và `--%`

PowerShell có **end-of-parameters** marker `--` trong các contexts nhất định, còn `--%` (stop-parsing token) là cơ chế đặc biệt cho native commands trên Windows.

### `--` không giống nhau ở mọi layer

- Với một số PowerShell cmdlets, `--` có thể chấm dứt parsing named parameters.
- Khi chạy native utility, chính utility cũng có thể hiểu `--` là end-of-options nếu được truyền qua.
- Không mọi command/tool hỗ trợ marker hay có semantics giống POSIX.
- Tên file bắt đầu `-` vẫn cần xem option parser của tool đích.

### `--%` không phải giải pháp portable

Token `--%` liên quan Windows native command invocation, có giới hạn với interpolation/redirection, không phải cơ chế dùng chung trên Linux/macOS PowerShell. Không đặt `--%` trong script cross-platform chỉ vì command có một dấu backslash.

**Review phải kiểm tra:** Shell nào parse token, phiên bản/OS nào, token có được chuyển tới target không, target có nhận empty quote và backslash đúng không.

## 33. PowerShell 5.1 và PowerShell 7.x: native argv không hoàn toàn đồng nhất

PowerShell 7.3+ có những cải tiến và lựa chọn cho cách truyền arguments tới native commands, trong đó biến `$PSNativeCommandArgumentPassing` có thể có các modes như `Standard`, `Windows` và `Legacy` tùy platform/version.

### Ý nghĩa

- Bảo toàn embedded quotes và empty string arguments có thể khác giữa legacy behavior và modes mới.
- Native command trên Windows có thể dùng C runtime argv parsing hoặc custom parsing.
- Batch/CMD invocation có thể được xử lý khác executables thông thường.
- `Start-Process -ArgumentList` có những quy tắc join/quote và không tự bảo đảm mỗi array element trở thành một argv entry riêng theo mọi tình huống.

### Cách review phù hợp

1. Ghi PowerShell version và platform.
2. Xác định native executable thực sự được gọi.
3. Chọn một **argv echo tool đáng tin trong lab** nếu ranh giới ảnh hưởng nghiệp vụ.
4. Test cases empty arguments, embedded quotes, trailing backslash và Unicode.
5. Ghi contract của deployment target thay vì dựa vào console echo trên máy phát triển.

### Khuyến nghị

Ưu tiên direct invocation với `&` và các argument values có cấu trúc, chứ không xây command line string rồi `Invoke-Expression`. Với native Windows app có quoting rules riêng, đọc tài liệu của chính app và test trên runtime đích.

## 34. CMD có luật expansion khác Bash/PowerShell

Trong Windows CMD, cú pháp:

~~~bat
@echo off
set "LAB_NAME=Quarter 1.txt"
echo %LAB_NAME%
~~~

dùng `%LAB_NAME%` để expand environment variable. CMD còn có **metacharacters** như `&`, `|`, `<`, `>` và parentheses trong batch blocks.

### Quote trong CMD

Double quotes có thể nhóm một path chứa spaces để native tool nhận một command-line fragment phù hợp, nhưng CMD và app đích đều có parsing rules riêng. Single quotes trong CMD **không** phải quote delimiter tương đương Bash.

### Đừng copy Bash code sang CMD

~~~bash
tool "$file"
~~~

không phải cách CMD truyền biến môi trường. Ngược lại:

~~~bat
tool "%LAB_FILE%"
~~~

không phải Bash variable syntax.

### Batch review

Trước khi cho người dùng nhập path chứa `&` hoặc `!`, phải kiểm tra cả CMD parse-time/delayed expansion và application argv parsing, không chỉ việc có hai dấu quote.

## 35. CMD percent expansion và parenthesized blocks

CMD có thể expand `%VAR%` khi parse **toàn bộ block** trong parentheses, trước khi một command `set` bên trong thực hiện.

~~~bat
@echo off
set "LAB_MODE=old"
(
    set "LAB_MODE=new"
    echo %LAB_MODE%
)
~~~

Trong nhiều trường hợp, `echo` vẫn in `old` vì expansion diễn ra khi block được parse. Đây là lỗi thời điểm expansion, **không chỉ thiếu dấu nháy**.

### Delayed expansion

CMD có thể dùng `setlocal EnableDelayedExpansion` rồi `!LAB_MODE!` để đọc value tại thời điểm command execution trong block.

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "LAB_MODE=old"
(
    set "LAB_MODE=new"
    echo !LAB_MODE!
)
endlocal
~~~

### Cạm bẫy

Delayed expansion có thể xử lý dấu `!` trong dữ liệu theo cách làm mất/đổi nội dung. Nếu file names/arguments có exclamation marks, không được tự bật delayed expansion rồi coi đã sửa xong mọi trường hợp. Phải thiết kế batch code theo đúng input contract hoặc chuyển nhiệm vụ phức tạp sang API có argv rõ.

## 36. CMD escaping và batch parameters

Trong CMD, dấu `^` có thể escape metacharacters ở những parsing contexts, nhưng khi command được parse thêm nhiều lần (batch, `call`, `cmd /c`, parentheses), mức escaping cần thiết thay đổi.

### Một số yếu tố cần xem khi review

- `%1` so với `%~1` trong batch: các biến thể có xử lý surrounding quotes khác.
- `%*` đại diện command-line parameters theo CMD/batch semantics, không có ý nghĩa giống Bash `"$@"`.
- Một variable chứa `&` hoặc `|` có thể tác động tới parser tùy vị trí và cách expansion.
- Paths với trailing backslash/double quotes có thể đi qua Windows argv parsing đặc thù.
- Batch có `setlocal/endlocal`, nhưng đó là environment scope chứ không phải argument tokenizer.

### Không khuyến nghị sửa bằng chuỗi escape tự chế

Nếu automation phải truyền untrusted arbitrary filenames, dùng Python/.NET/Node API được thiết kế để truyền arguments riêng và test với target, hoặc native tool có định dạng input rõ. Batch quoting có thể rất phức tạp khi lồng nhiều lớp.

## 37. Python `subprocess.run`: argument list thay vì shell string

Một ví dụ Python:

~~~python
import subprocess

path = "Quarter 1.txt"
completed = subprocess.run(
    ["some-tool", "--input", path],
    check=False,
    capture_output=True,
    text=True,
)
print("status:", completed.returncode)
~~~

Ở đây `path` là một entry trong list, không bị Python tự tách thành `Quarter` và `1.txt`.

### Không dùng nối chuỗi với `shell=True` cho dữ liệu không tin cậy

~~~python
# KHÔNG sử dụng cho dữ liệu không tin cậy:
subprocess.run("some-tool --input " + path, shell=True)
~~~

Shell có thể parse lại quotes, metacharacters và substitutions; input chuyển từ **data** sang một phần source command.

### Không quá lời về list

- Trên POSIX, Python list được dùng làm argv theo process creation APIs.
- Trên Windows, Python phải chuyển list sang command-line string theo Windows process creation; phần lớn apps dùng conventional parsing sẽ nhận arguments mong muốn, nhưng custom parsing vẫn có thể khác.
- Một argument bắt đầu `-` vẫn có thể là option của tool.
- Executable `some-tool` có thể resolve khác theo PATH/working directory/environment.
- `capture_output=True` có memory/secret/encoding concerns; không dump raw output vào logs vô điều kiện.

## 38. Python `shlex` không phải quote tool chung cho Windows

Python module `shlex` hữu ích khi phân tích kiểu shell POSIX, nhưng `shlex.quote` được thiết kế theo POSIX shell quoting conventions, **không phải** Windows CMD/PowerShell quoting.

### Trường hợp đúng mục đích

Nếu bắt buộc tạo một POSIX shell command string trong một môi trường đã kiểm soát, `shlex.quote` có thể hỗ trợ quote **một token** theo POSIX shell rules.

### Trường hợp cần tránh

- Gửi `shlex.quote` output cho PowerShell hoặc CMD.
- Ghép strings bằng tay thành nested SSH/`sh -c` rồi kỳ vọng một lần quote bảo vệ tất cả layers.
- Truyền regex/SQL/JSON values qua shlex rồi nghĩ ngôn ngữ đích đã an toàn.
- Sử dụng `shlex.split` cho Windows command line rồi coi tương đương target process argv.

**Tốt nhất:** Truyền danh sách arguments trực tiếp khi có API hỗ trợ; chỉ tạo shell source string khi task thực sự cần shell features.

## 39. Node.js `spawn` và `execFile` để giữ arguments

Node.js có API truyền command và argument list:

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn(
  "some-tool",
  ["--input", "Quarter 1.txt"],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);
child.on("error", err => console.error("spawn:", err.code));
child.on("close", (code, signal) => console.log({ code, signal }));
~~~

### Ý nghĩa

- `spawn(command, args, {shell:false})` không yêu cầu shell parse string như `tool --input ...`.
- `execFile` cũng chạy executable với arguments riêng và có callback/capture semantics; phù hợp khi cần thu output có giới hạn.
- `exec(commandString)` thường chạy qua shell; nếu commandString được nối từ untrusted input, cần xem nguy cơ injection.

### Không tuyệt đối hóa

Trên Windows, .bat/.cmd và một số native programs có invocation/parser khác; process launch có thể cần shell hoặc executable-specific handling, lúc ấy phải dùng input validation và safe API theo platform. Luôn xử lý `error` (spawn failure), `close` và exit status, không chỉ stdout.

## 40. Environment, working directory và executable lookup cũng là input

Ngay cả khi argv fields đúng, command vẫn có thể chạy sai vì:

- `PATH` trỏ tới executable khác (hoặc attacker-writable directory).
- `cwd` khác giữa interactive shell và CI runner.
- `HOME`, locale, timezone hoặc encoding làm parser/filenames khác.
- `IFS`/glob options trong Bash làm expansion khác.
- Interpreter trong shebang khác trên OS/runner.
- Process privilege/ACL làm file không đọc được.
- Tool version khác dùng option grammar khác.

### Mẫu review

Với command-sensitive automation, ghi rõ **trusted executable path, argv list, cwd, environment subset, timeout, allowed resources và expected exit statuses**. Chỉ nhìn một dòng có quote không đủ để chứng minh tính đúng hay an toàn.

## 41. CI YAML có thể tạo shell source ở lớp tiếp theo

Trong workflow CI, YAML được parse trước; template expressions của provider có thể được interpolate tiếp; rồi Bash/PowerShell mới parse `run` block.

~~~yaml
steps:
  - name: Run a fixed command
    shell: bash
    env:
      LAB_INPUT: "Quarter 1.txt"
    run: |
      printf 'input=<%s>\n' "$LAB_INPUT"
~~~

Runner inject environment entry theo provider semantics; Bash thấy `"$LAB_INPUT"` như một argument data và truyền nó cho `printf`.

### Lỗi: chèn user data trực tiếp vào shell source

~~~yaml
# KHÔNG làm với untrusted event input:
run: echo "${{ github.event.issue.title }}"
~~~

Ở ví dụ này, CI template engine có thể nhúng raw data vào script text **trước** khi shell parse. Nếu input chứa quotes, substitutions hoặc newlines, shell source có thể bị thay đổi. Dùng environment field hoặc data channel do provider cung cấp thay vì xây shell source từ user-controlled text.

### Không mọi dấu `$` do một parser xử lý

- `${{ ... }}` là ví dụ GitHub Actions expression syntax xử lý trước Bash.
- `$VAR` là Bash parameter expansion.
- `$env:VAR` là PowerShell environment access.
- `%VAR%` là CMD expansion.

Reviewer cần đánh dấu **chính xác từng lớp parser** và dữ liệu đi qua đâu.

## 42. SSH remote command bổ sung một lớp parsing

~~~bash
ssh user@host.example.invalid 'printf "%s\n" "$HOME"'
~~~

Local Bash xử lý single quotes để tạo một argument cho SSH client; remote side nhận command string và xử lý theo remote shell/command settings. `$HOME` không được local Bash expand nhưng có thể được remote shell expand.

### Điều cần tránh

~~~bash
# KHÔNG nối untrusted local input thành remote shell code:
ssh user@host.example.invalid "tool --path $user_path"
~~~

Local quoting có thể giữ một argument gửi SSH, nhưng remote shell **parse lại** string. Dữ liệu có thể thành remote shell syntax.

### Thiết kế

Nếu remote interface không có argv API, cân nhắc truyền data qua stdin/config file có schema hoặc remote service chuyên biệt; command text nên cố định. Áp validation ở target parser, kiểm soát authentication, host-key và permissions. Một lần `shlex.quote` không giải quyết được mọi nested shells.

Hostname `host.example.invalid` chỉ là placeholder; không chạy tới hệ thống chưa được cấp phép.

## 43. Docker `exec` và lớp `sh -c`

Với container đã tồn tại và được phép thao tác:

~~~bash
docker exec example-container some-tool --input 'Quarter 1.txt'
~~~

Docker CLI truyền command/arguments theo interface của nó tới runtime; không bắt buộc chạy `sh -c` để parse một script string.

So sánh:

~~~bash
docker exec example-container sh -c 'some-tool --input "Quarter 1.txt"'
~~~

Cách thứ hai cố ý chạy shell trong container nên có **một lớp quoting/parsing nữa**.

### Checklist

- Shell nào có trong image (BusyBox sh, Bash, hay không có shell)?
- `sh -c` nhận script string và `$0`/`$1` như thế nào?
- Input có space, Unicode, quotes, glob có đi qua host và container shell không?
- Runtime cwd, user identity, mounts, PATH có phù hợp?
- Có giới hạn allowed resources và log secrets?

Một string được quote đúng ở host chưa chắc giữ nguyên ranh giới khi shell trong container parse lại text với data mới.

## 44. Docker Compose/Kubernetes: list form và shell form khác nhau

Docker Compose và Kubernetes có các cấu hình command/args dưới dạng list. Trong nhiều trường hợp, list giữ **mỗi element** là một argument, không phải một command shell string.

Ví dụ Kubernetes Pod template:

~~~yaml
containers:
  - name: app
    image: example.invalid/app:demo
    command: ["/app/tool"]
    args: ["--input", "Quarter 1.txt"]
~~~

Đây chỉ là ví dụ YAML, không phải image cần tải. `args[1]` là một value chứa space. Không cần “Bash quote” mới để giữ một element của list.

### Khi có shell

Nếu `command` là `["/bin/sh", "-c"]` và argument của shell chứa script text, một **lớp shell parsing mới** xuất hiện. Khi ấy phải review script string, command substitution, variables và positional parameters theo shell target.

### Nguồn sự thật

Không chỉ nhìn YAML có dấu quotes: cần xác định API orchestration cuối cùng khởi chạy process bằng arguments hay shell source, cùng với launcher wrappers và image entrypoint.

## 45. Code review cần truy vết data flow

~~~mermaid
flowchart TD
    A["User/CI/file/env input"] --> B{"Data or source code?"}
    B -->|Data| C["Preserve structured argument values"]
    B -->|Code| D["Trusted code path and review"]
    C --> E{"Further parser/interpreter?"}
    E -->|Yes| F["Validate for target language"]
    E -->|No| G["Check option and path semantics"]
    F --> G
    G --> H["Test actual argv and exit result"]
    D --> H
~~~

### Các dấu hiệu nên kiểm tra kỹ

- Unquoted Bash expansion ở command argument context.
- `eval`, `source`, `sh -c` với data không tin cậy.
- `ssh ... "remote command ..."` mà input được nối vào command string.
- Python `subprocess(..., shell=True)` hoặc Node `exec(commandString)` với untrusted input.
- PowerShell `Invoke-Expression` với string ghép từ dữ liệu.
- CMD delayed expansion khi input filenames có `!`.
- `tool $list` thay vì Bash `"${list[@]}"`.
- Path có whitespace, Unicode, leading dash và wildcard.
- Exit status của producer bị `tee`/pipeline wrapper che.
- Shell profile/PATH làm command name trỏ sai executable.

### Không mọi “pattern đáng ngờ” đều là lỗi

Một unquoted glob có thể **cố ý** được dùng để lấy filenames. Cần hỏi “đây là literal data hay pattern language được thiết kế?” trước khi sửa cơ học, nếu không rất dễ thay đổi semantics.

## 46. Linters là trợ thủ, không thay việc kiểm tra argv

Với Bash, **ShellCheck** có thể phát hiện unquoted expansions, `for x in $(ls)`, mảng arguments và nhiều pattern dễ gây lỗi. Với PowerShell, **PSScriptAnalyzer** có rules về syntax, reliability, style và một số security practices.

### Workflow có linter

1. Xác định file/script, shebang và đúng interpreter/version.
2. Dùng tooling đã được phê duyệt trong CI.
3. Đọc warning trong context nghiệp vụ: có intentional splitting/globbing không?
4. Review rule suppressions với lý do.
5. Bổ sung argv echo/data fixtures và integration tests.
6. Kiểm tra process identity, PATH và command side effects.

**Giới hạn:** Một linter không tự chứng minh đúng ranh giới qua YAML → CI → SSH → container → nested shell, cũng không chứng minh ứng dụng đích xử lý value an toàn.

Bài này thuộc STEP 4 soạn nội dung, không chạy vòng Content QA hay linter trên workspace.

## 47. Mẫu checklist review một command

| Thành phần | Reviewer cần trả lời |
| --- | --- |
| Shell | Bash/POSIX sh/PowerShell/CMD và version nào parse? |
| Command name | Cmdlet/function/native executable nào? PATH có trusted? |
| Input | Literal, CLI input, environment, file, CI expression hay network? |
| Boundaries | Dự kiến argc và từng argument value thế nào? |
| Expansion | Có splitting/globbing, subexpression, command substitution không? |
| Data type | String, array, hashtable, path, regex, JSON hay shell code? |
| Options | Value có thể bắt đầu `-`? Marker `--` được hỗ trợ không? |
| Reparse | Có `eval`, `-c`, SSH, CMD hoặc template interpolation? |
| Filesystem | Cwd, symlink, permissions, path traversal? |
| Process | Environment, OS, identity, timeout, encoding? |
| Results | Status/stdout/stderr của đúng command được kiểm tra? |
| Security | Input được validate đúng **ngôn ngữ đích** chưa? |

### Review comment có ích

Không chỉ viết “thêm dấu nháy”. Hãy chỉ ra **input nào bị chia**, **argv thay đổi ra sao**, **đối số nào có thể bị nhận như option**, **bản sửa nào giữ intent**, và **fixture nào kiểm chứng điều ấy**.

## 48. Tình huống A — Tên file có dấu cách bị chia đôi

**Đoạn cần review:**

~~~bash
input='Quarter 1.csv'
csv-tool --input $input
~~~

**Nhận định:** Unquoted parameter expansion có thể split theo whitespace. Utility có thể nhận `--input`, `Quarter`, `1.csv` thay vì hai arguments `--input` và `Quarter 1.csv`.

**Bản sửa:**

~~~bash
csv-tool --input "$input"
~~~

**Test:** Với một fake argv printer, so `argc`/index/length của từng argument. Thử cả input rỗng và tab. Nếu `csv-tool` hỗ trợ option parsing đặc thù, kiểm tra `--input=...` hoặc `--input VALUE` theo tài liệu.

**Không suy:** Quotes không tự bảo đảm input path tồn tại hoặc được phép đọc.

## 49. Tình huống B — Wildcard trong dữ liệu thành danh sách files

**Đoạn cần review:**

~~~bash
filter='*.csv'
report-tool --filter $filter
~~~

**Nhận định:** Shell có thể expand `*.csv` thành filenames ở cwd. Lúc đó `report-tool` không nhận pattern gốc mà nhận nhiều arguments — tình huống khác với việc ứng dụng hỗ trợ `--filter` dạng glob.

**Bản sửa nếu pattern do ứng dụng xử lý:**

~~~bash
report-tool --filter "$filter"
~~~

**Test:** Tạo temp directory có hai dummy `.csv` files, thử quoted/unquoted với argv printer. Kiểm tra `nullglob`/`failglob` ở Bash và option grammar của `report-tool`.

## 50. Tình huống C — Filename bắt đầu `-`

**Đoạn cần review:**

~~~bash
filename='-notes.txt'
cat "$filename"
~~~

**Nhận định:** Shell giữ một argument chính xác nhưng utility có thể xem `-notes.txt` là option. Đây là lỗi **option boundary**, không phải word splitting.

**Bản sửa trong Unix-like với utility hỗ trợ marker:**

~~~bash
cat -- "$filename"
~~~

Hoặc với file thực ở cwd, dùng `"./$filename"` làm path không bắt đầu bằng `-`.

**Test:** Thử ordinary filename và leading-dash filename; đọc manual khi utility không hỗ trợ `--`.

## 51. Tình huống D — Empty string làm lệch positional arguments

**Đoạn cần review:**

~~~bash
optional=''
convert-tool --prefix $optional --output result.txt
~~~

**Nhận định:** Unquoted empty expansion có thể biến mất; command nhận `--prefix` rồi `--output`, khiến parser hiểu `--output` là value hoặc báo thiếu argument.

**Bản sửa nếu empty là value hợp lệ:**

~~~bash
convert-tool --prefix "$optional" --output result.txt
~~~

**Nếu empty có nghĩa bỏ option:** Xây Bash array có điều kiện thay vì truyền option và value rỗng.

~~~bash
args=(--output result.txt)
if [[ -n "$optional" ]]; then
    args=(--prefix "$optional" "${args[@]}")
fi
convert-tool "${args[@]}"
~~~

**Test:** Không có prefix, prefix empty hợp lệ và prefix chứa spaces; phân biệt business semantics.

## 52. Tình huống E — Một list string phá ranh giới input

**Đoạn cần review:**

~~~bash
files='a.txt Quarter 1.txt'
archive-tool $files
~~~

**Nhận định:** Script không thể biết `Quarter 1.txt` là một tên từ string list đơn thuần; splitting theo spaces làm thành ba arguments.

**Bản sửa khi biết từng filename:**

~~~bash
files=('a.txt' 'Quarter 1.txt')
archive-tool "${files[@]}"
~~~

**Nếu filenames đến từ filesystem:** Dùng glob array hoặc NUL-delimited enumeration, không parse `ls` output theo dòng.

**Test:** Thử tên có spaces, tab, newline, dấu `*`; xác định max argv count/size và batching contract khi có rất nhiều files.

## 53. Tình huống F — `eval` biến input thành code

**Đoạn cần review:**

~~~bash
# KHÔNG chạy với input chưa tin cậy:
command_text="tool --name $user_name"
eval "$command_text"
~~~

**Nhận định:** Dữ liệu không còn ở một argv entry; `eval` parse lại toàn string như Bash source. Input có thể thêm shell syntax, command substitutions hoặc redirections.

**Bản sửa:**

~~~bash
tool --name "$user_name"
~~~

Nếu có nhiều options động, xây Bash array; nếu phải lựa chọn command, dùng **allowlist command paths** và bảng mapping theo policy, không để input chọn arbitrary executable.

**Test:** Input dummy có spaces/quotes/semicolons; xác minh bằng argv printer, không chạy payload gây tác động.

## 54. Tình huống G — `bash -c` bị sai `$0`/`$1`

**Đoạn cần review:**

~~~bash
name='Quarter 1.txt'
bash -c 'printf "file=<%s>\n" "$1"' "$name"
~~~

**Nhận định:** Với `bash -c script firstArg...`, argument đầu sau script trở thành `$0`, vì vậy `$1` không có value mong muốn.

**Bản sửa:**

~~~bash
bash -c 'printf "file=<%s>\n" "$1"' _ "$name"
~~~

**Test:** Truyền một argument có space, empty và wildcard; child in `$0`, `$1`, `$#`. Không nhúng tên file trực tiếp vào script source.

## 55. Tình huống H — PowerShell `-Path` coi filename là wildcard

**Đoạn cần review:**

~~~powershell
$filename = '[report].txt'
Get-Item -Path $filename
~~~

**Nhận định:** Value có thể được FileSystem provider hiểu là wildcard pattern; file literal `[report].txt` không được chọn như người dùng định.

**Bản sửa khi input chắc chắn là literal path:**

~~~powershell
Get-Item -LiteralPath $filename
~~~

**Test:** Trong thư mục lab, đối chiếu file có literal bracket characters và những files có tên `r.txt`, `e.txt` ... có thể match wildcard pattern. Không dùng production paths; đọc help của cmdlet tương ứng.

**Ghi nhớ:** Đây là vấn đề **parameter/provider semantics sau khi argv/value đã hình thành**, không phải lỗi Bash word splitting.

## 56. Tình huống I — PowerShell string chứa cả executable và options

**Đoạn cần review:**

~~~powershell
$command = 'git --version'
& $command
~~~

**Nhận định:** `&` không parse whole string thành executable plus option; PowerShell có thể tìm một command mang toàn bộ tên `git --version`.

**Bản sửa:**

~~~powershell
$command = 'git'
$arguments = @('--version')
& $command @arguments
~~~

**Test:** Dùng đúng PowerShell version/cmdlet vs native tool; kiểm tra return code nếu `git` có sẵn, và thử path executable có space bằng `& 'C:\Path With Spaces\tool.exe' @arguments` trên môi trường được cấp phép.

**Không làm:** Dùng `Invoke-Expression` như bản sửa mặc định; việc đó tạo shell code parser mới và tăng rủi ro injection.

## 57. Tình huống J — CMD batch có dấu `!` bị biến dạng

**Bối cảnh:** Script bật `EnableDelayedExpansion` để đọc `!VAR!` trong một parenthesized block. User filename chứa ký tự `!`.

**Nhận định:** CMD có thể xem `!` là delimiter của delayed expansion, khiến data literal bị biến dạng tùy context.

**Cách review:**

- Xác định batch block, parsing phases và thời điểm mở/tắt delayed expansion.
- Không cho rằng `"%VAR%"` đã giải quyết tất cả vì percent expansion có parse-time behavior riêng.
- Dùng fixtures chứa `!`, `&`, spaces, parentheses và trailing backslashes.
- Nếu cần xử lý arbitrary user paths phức tạp, cân nhắc process API khác với argument list và test trên Windows target.

**Không có công thức một ký tự escape đúng trong mọi nested CMD parsing contexts.**

## 58. Tình huống K — CI template chèn raw input vào Bash

**Đoạn cần review:**

~~~yaml
# Ví dụ lỗi thiết kế — không dùng với untrusted input:
run: echo "${{ github.event.issue.title }}"
~~~

**Nhận định:** CI template có thể thay expression bằng raw issue title trước khi Bash parse script. Một title mang quotes/metacharacters có thể làm đổi shell source.

**Thiết kế data-channel tốt hơn (GitHub Actions minh họa):**

~~~yaml
env:
  ISSUE_TITLE: ${{ github.event.issue.title }}
run: |
  printf '%s\n' "$ISSUE_TITLE"
~~~

**Test:** Dùng fake event data có spaces, quote chars và `$(printf demo)` như literal text; kết quả mong đợi là in chính text đó, không chạy substitution. Kiểm tra từng lớp provider/runner theo docs và không in raw nội dung riêng tư lên CI log công khai.

## 59. Tình huống L — Python `subprocess(shell=True)` với path untrusted

**Đoạn cần review:**

~~~python
# KHÔNG nối dữ liệu không tin cậy thành shell source:
subprocess.run("tool --file " + path, shell=True)
~~~

**Nhận định:** Command string được shell parse; tên file có spaces mất boundary, metacharacters có thể thành syntax.

**Bản sửa:**

~~~python
subprocess.run(["tool", "--file", path], check=True)
~~~

**Test:** Một argv echo executable giả trong môi trường được phép; thử path empty, spaces, newline, leading dash. Cần validate option semantics của tool, không tự coi argv list là path sandbox.

## 60. Tình huống M — Node `exec` trộn data và command

**Đoạn cần review:**

~~~javascript
// Không làm với untrusted text:
exec("tool --name " + userName, callback);
~~~

**Nhận định:** `exec` chạy command string qua shell, nên input có thể bị parse lại.

**Bản sửa nếu tool có executable interface:**

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn("tool", ["--name", userName], { shell: false });
child.on("error", handleSpawnError);
child.on("close", handleExit);
~~~

`handleSpawnError`/`handleExit` là callbacks do ứng dụng cần triển khai, không phải globals có sẵn. Trong sản phẩm thật cần stream/backpressure, error capture và timeout. Với Windows batch/native targets, test runtime parsing trước khi tuyên bố ranh giới tuyệt đối.

## 61. Ma trận triệu chứng → giả thuyết → phép kiểm chứng

| Triệu chứng | Giả thuyết | Kiểm chứng an toàn |
| --- | --- | --- |
| File có space thành hai input | Bash unquoted expansion | Fake argv printer + `argc` |
| `*.txt` tự thành filenames | Unquoted glob | Temp dir có dummy files |
| Filename `-x` bị unknown option | Target option parsing | Test `--` nếu hỗ trợ, hoặc `./-x` |
| Empty value làm lệch option | Empty argument biến mất | So call có `""` và không arg |
| `"$*"` gộp nhiều paths | Sai forwarding positional params | So `"$@"` với argv printer |
| Filename newline làm mất record | Line-delimited protocol | NUL-delimited fixture |
| Quotes trong variable không còn tác dụng | Quote text không được reparsed | Bash array, argv echo |
| `eval` chạy cú pháp không dự kiến | Data bị parse thành code | Static review và mock |
| `bash -c` không thấy `$1` | Quên placeholder `$0` | In `$0`, `$1`, `$#` |
| PowerShell `-Path` nhầm brackets | Wildcard provider layer | `-LiteralPath` trên file giả |
| PowerShell `& $whole` không chạy option | Whole string là command name | Tách command và arguments |
| Windows native empty argument mất | PS/native version quoting | Test argv trên runtime thật |
| CMD filename `!` bị biến dạng | Delayed expansion | Batch fixture trong block |
| CI title làm script đổi ý nghĩa | Template đưa data vào source | Environment data channel |
| SSH remote khác local | Remote shell parse lại | Truy vết từng lớp parser |
| Container `sh -c` khác direct exec | Thêm lớp shell | So list-form args |
| Python `shell=True` gặp metacharacters | String bị shell parse | Subprocess argv list |
| Node `exec` có nguy cơ injection | Shell command string | `spawn`/`execFile` |
| Status 0 nhưng data sai | Application schema/contract | Validate artifacts |
| Chạy nhầm executable | PATH/cwd/launcher context | Kiểm tra executable provenance |

Bảng là **gợi ý đặt giả thuyết**, không phải quy tắc chứng minh nguyên nhân. Reviewer phải xét đúng OS/shell/version và target command.

## 62. Phòng lab tổng hợp — Xác nhận argv trong Bash

Lab chỉ in dữ liệu giả, không dùng mạng, không thay file:

~~~bash
(
    show_args() {
        printf 'argc=%d\n' "$#"
        local i=0
        for item in "$@"; do
            printf '[%d] <%q>\n' "$i" "$item"
            i=$((i + 1))
        done
    }

    printf '\nCase 1: spaces\n'
    file='Quarter 1.txt'
    show_args "$file"

    printf '\nCase 2: empty\n'
    empty=''
    show_args "$empty"
    show_args

    printf '\nCase 3: literal glob\n'
    pattern='*.csv'
    show_args "$pattern"

    printf '\nCase 4: leading dash\n'
    show_args '-notes.txt'

    printf '\nCase 5: array boundaries\n'
    files=('first file' '' 'third*.txt')
    show_args "${files[@]}"

    printf '\nCase 6: forward params\n'
    forward() { show_args "$@"; }
    forward 'one two' 'three' ''
)
~~~

### Dự đoán

| Trường hợp | Số arguments | Vì sao |
| --- | ---: | --- |
| 1 | 1 | Space là dữ liệu trong value |
| 2 — call có `""` | 1 | Empty string vẫn là argument |
| 2 — call không arg | 0 | Không có field |
| 3 | 1 | Wildcard được quote là literal |
| 4 | 1 | `-notes.txt` là một field; target có thể hiểu là option |
| 5 | 3 | Array giữ cả empty element |
| 6 | 3 | `"$@"` forward từng positional parameter |

### Giới hạn

Bash `printf '%q'` biểu diễn value theo Bash-oriented shell escaping. Nó không phải JSON, không portable sang CMD/PowerShell và có thể làm lộ data nếu log raw input. Kết quả lab chứng minh **Bash function nhận những positional parameters ấy**; không chứng minh mọi Windows native executable hoặc SSH remote command nhận hệt.

### Mở rộng

Dùng Bash `value=$'one\ntwo'` rồi `show_args "$value"` để chứng minh newline vẫn ở trong một field. Thử unquoted ở subshell lab để thấy splitting, không dùng filenames production.

## 63. Bài tập thực hành có đáp án

Các câu sau chỉ cần phân tích hoặc dùng dummy argv printer. Không chạy scripts chưa được tin cậy, không gọi SSH tới host lạ, không chỉnh quyền máy hoặc in secrets. Khi command giả định không có contract thực, hãy trả lời theo mô hình và nêu điều phải kiểm chứng.

### Bài 1 — Text source và argv

**Câu hỏi:** Shell source `tool "Quarter 1.txt"` thường truyền mấy arguments tới `tool` (không tính argv[0])?

**Đáp án:** Một argument value `Quarter 1.txt`. Dấu nháy trong source thường không thành hai ký tự literal trong argument.

### Bài 2 — Unquoted variable

**Câu hỏi:** Với `name='Quarter 1.txt'`, `tool $name` có thể truyền mấy arguments?

**Đáp án:** Thường hai khi `IFS` mặc định, nhưng glob options/context cũng ảnh hưởng. Dùng `tool "$name"` để bảo toàn một field.

### Bài 3 — Single quotes Bash

**Câu hỏi:** `printf '%s\n' '$HOME'` in biến HOME không?

**Đáp án:** Không; `$HOME` là literal text.

### Bài 4 — Double quotes Bash

**Câu hỏi:** `printf '%s\n' "$HOME"` có expand HOME không?

**Đáp án:** Có. Value vẫn là một argument trong command context.

### Bài 5 — Dấu quote trong variable

**Câu hỏi:** Value `'"Quarter 1.txt"'` lưu trong variable có khiến `tool $var` bảo toàn file như một argument không?

**Đáp án:** Không. Dấu quote phát sinh từ expansion là dữ liệu, không được Bash reparsed thành syntax. Dùng một value không chứa quotes dư và `tool "$var"`.

### Bài 6 — Globbing

**Câu hỏi:** `pattern='*.txt'`, khác nhau giữa `tool $pattern` và `tool "$pattern"` thế nào?

**Đáp án:** Unquoted có thể glob thành filenames; quoted truyền literal `*.txt`. Cần biết utility đích muốn glob pattern hay danh sách files.

### Bài 7 — Empty argument

**Câu hỏi:** `show_args ""` khác `show_args` thế nào?

**Đáp án:** Call đầu nhận một empty argument; call sau nhận zero arguments.

### Bài 8 — `"$@"`

**Câu hỏi:** Trong Bash wrapper, expression nào forward từng positional argument không làm mất boundaries?

**Đáp án:** `"$@"`, không phải `"$*"` hoặc unquoted `$@`.

### Bài 9 — `"$*"`

**Câu hỏi:** Với hai positional args `one two` và `three`, `"$*"` truyền bao nhiêu arguments?

**Đáp án:** Một argument ghép, dùng separator theo `IFS`; không bảo toàn hai boundaries.

### Bài 10 — Bash array

**Yêu cầu:** Truyền hai filenames `a.txt` và `Quarter 1.txt` dưới dạng hai arguments.

**Đáp án:**

~~~bash
files=('a.txt' 'Quarter 1.txt')
tool "${files[@]}"
~~~

Cần xác minh `tool` có hỗ trợ danh sách files và option grammar của nó.

### Bài 11 — Filename leading dash

**Câu hỏi:** Filename `-notes.txt` được quote nhưng utility vẫn báo invalid option. Vì sao?

**Đáp án:** Đây là option parsing sau shell. Nếu utility hỗ trợ, dùng `--`; với path ở cwd, dùng `./-notes.txt`.

### Bài 12 — `--` không phổ quát

**Câu hỏi:** Mọi application đều hỗ trợ `--` để kết thúc options không?

**Đáp án:** Không. Phải kiểm tra tài liệu và tests của target utility.

### Bài 13 — Newline filename

**Câu hỏi:** Vì sao không đọc filenames từ `ls` bằng `for f in $(ls)`?

**Đáp án:** Word splitting và line presentation làm mất record boundaries; names có spaces/newlines/glob chars không còn được phân biệt đúng.

### Bài 14 — NUL delimiter

**Câu hỏi:** Vì sao `find -print0` và `read -d ''` hữu ích trên Unix?

**Đáp án:** Filename không chứa NUL byte, nên NUL tách records an toàn hơn newline. Cần hỗ trợ phù hợp của tool/shell.

### Bài 15 — `read -r`

**Câu hỏi:** `IFS= read -r line` giúp giữ gì?

**Đáp án:** Tránh trim IFS whitespace đầu/cuối và giữ backslashes literal theo Bash `read` semantics, nhưng không phải binary parser.

### Bài 16 — Command substitution

**Câu hỏi:** `result=$(printf 'hi\n\n')` có bảo toàn cả hai newlines cuối không?

**Đáp án:** Không. Bash command substitution bỏ các trailing newlines khỏi stdout captured.

### Bài 17 — printf format

**Câu hỏi:** Tại sao `printf "$user_value"` có thể không phù hợp?

**Đáp án:** Input trở thành format string, các directives có thể thay output. Dùng `printf '%s\n' "$user_value"`.

### Bài 18 — Redirection

**Câu hỏi:** `tool "$input" >"$output"` có truyền `output` như argument cho tool không?

**Đáp án:** Không. Shell mở file output theo redirection; quyền, overwrite và symlink handling cần review riêng.

### Bài 19 — Path traversal

**Câu hỏi:** `tool -- "$base/$relative"` đã chắc bảo vệ khỏi `../secret` chưa?

**Đáp án:** Không. Quote/`--` giữ argument/option boundary, không ngăn filesystem traversal. Cần containment theo policy.

### Bài 20 — `eval`

**Câu hỏi:** `eval "$command_string"` có an toàn chỉ vì string được đặt trong double quotes?

**Đáp án:** Không. `eval` sẽ parse lại text như shell code. Ưu tiên argv array và trusted command paths.

### Bài 21 — `bash -c`

**Câu hỏi:** Vì sao `bash -c 'echo "$1"' "$path"` có thể in rỗng?

**Đáp án:** Argument sau script được dùng làm `$0`; `$1` chưa có. Dùng placeholder `_` trước `"$path"`.

### Bài 22 — PowerShell single quotes

**Câu hỏi:** PowerShell `'Hello $name'` có interpolate `$name` không?

**Đáp án:** Không. Single quoted strings giữ value literal theo PowerShell grammar.

### Bài 23 — PowerShell double quotes

**Câu hỏi:** PowerShell `"Hello $name"` có interpolate variable không?

**Đáp án:** Có. Với expression/property, dùng subexpression `$(expression)` khi cần.

### Bài 24 — PowerShell literal quote

**Câu hỏi:** Viết single-quoted PowerShell string chứa `It's ready` như thế nào?

**Đáp án:**

~~~powershell
'It''s ready'
~~~

### Bài 25 — `-LiteralPath`

**Câu hỏi:** Vì sao `Get-Item -Path '[report].txt'` có thể không tìm đúng file literal?

**Đáp án:** FileSystem provider `-Path` có wildcard semantics. Dùng `-LiteralPath` nếu cmdlet hỗ trợ và ý định là literal filename.

### Bài 26 — Invocation operator `&`

**Câu hỏi:** `& 'git --version'` có tương đương `& 'git' '--version'` không?

**Đáp án:** Không. String đầu chứa cả name/option có thể được tìm như một command name. Tách executable và arguments.

### Bài 27 — PowerShell splatting

**Yêu cầu:** Truyền hai values có spaces và empty string như hai argument elements.

**Đáp án:**

~~~powershell
$argv = @('Quarter 1.txt', '')
& $tool @argv
~~~

Việc giữ empty argv với native executable cần kiểm tra PS version và target runtime.

### Bài 28 — Windows native app

**Câu hỏi:** Vì sao PowerShell quoting có thể khác giữa 5.1 và 7.3+?

**Đáp án:** Native argument passing modes/Windows command-line parsing thay đổi; test embedded quotes, empty args và trailing backslashes trên target.

### Bài 29 — CMD single quotes

**Câu hỏi:** CMD có xem `'Quarter 1.txt'` như Bash single quote grouping không?

**Đáp án:** Không. CMD quoting khác Bash; dùng đúng cú pháp theo CMD/target program.

### Bài 30 — Delayed expansion

**Câu hỏi:** Vì sao filename có dấu `!` có thể hỏng khi CMD bật `EnableDelayedExpansion`?

**Đáp án:** Dấu `!` có thể tham gia variable expansion theo CMD parsing phases. Cần kiểm thử dữ liệu và chọn cơ chế truyền arguments phù hợp.

### Bài 31 — Python process argv

**Câu hỏi:** `subprocess.run(["tool","--file",path])` giữ path có spaces thế nào?

**Đáp án:** Path là một argument list element; Python không tự tách theo spaces như unquoted Bash expansion. Target tool/Windows parser còn cần kiểm chứng.

### Bài 32 — Python `shell=True`

**Câu hỏi:** Vì sao nối `"tool --name " + userInput` rồi gọi với `shell=True` nguy hiểm?

**Đáp án:** Input bị shell parse lại như command string, có thể đổi syntax hoặc tạo command injection.

### Bài 33 — `shlex.quote`

**Câu hỏi:** Output `shlex.quote` có dùng nguyên cho CMD hoặc PowerShell được không?

**Đáp án:** Không. Nó phục vụ POSIX shell quoting, không phải mọi shell/platform.

### Bài 34 — Node `spawn`

**Câu hỏi:** Khác nhau quan trọng giữa `spawn("tool", ["--name", userName], {shell:false})` và `exec("tool --name " + userName)`?

**Đáp án:** `spawn` có argument list; `exec` thường dùng shell parse command string, gây rủi ro splitting/injection.

### Bài 35 — GitHub Actions expression

**Câu hỏi:** Vì sao chèn raw `${{ github.event.issue.title }}` trực tiếp vào Bash `run` nguy hiểm?

**Đáp án:** Expression có thể bị provider thay thành raw shell source trước khi Bash parse. Truyền qua environment/data channel có kiểm soát.

### Bài 36 — SSH command string

**Câu hỏi:** Quoting local Bash có ngăn mọi remote shell parsing không?

**Đáp án:** Không. SSH remote command có thể được remote shell parse lại; cần xác định ranh giới và dùng data protocol thay vì nối input vào source.

### Bài 37 — Docker `sh -c`

**Câu hỏi:** Direct container executable invocation khác `docker exec ... sh -c '...'` gì?

**Đáp án:** `sh -c` tạo thêm một shell parser trong container; list args/direct exec có process argument semantics khác.

### Bài 38 — Log text của command

**Câu hỏi:** Log `tool a b` có chứng minh utility nhận chính xác hai arguments `a` và `b` không?

**Đáp án:** Không. Logger có thể ghép nhiều fields và mất quoting; test bằng argc/argv printer trong lab với dữ liệu giả.

### Bài 39 — Review comment có ích

**Yêu cầu:** Nêu các yếu tố cần có trong một comment sửa `tool $file`.

**Đáp án:** Input provenance, shell context, testcase có spaces/glob/empty, actual argv trước/sau, bản sửa `tool "$file"`, option/path semantics và cách xác minh bằng test.

### Bài 40 — Toàn bộ ranh giới

**Yêu cầu:** Liệt kê ít nhất sáu lớp/nguồn cần kiểm tra khi một user input đi từ CI đến remote command.

**Đáp án:** CI YAML parsing; provider template interpolation; runner shell; SSH client argv; remote server/shell command parsing; utility option/path parser; environment/PATH; filesystem privileges; stdout/stderr/status. Không chỉ thêm nháy ở một lớp rồi khẳng định toàn luồng an toàn.

## 64. Checklist kiểm tra quoting và argument boundaries

- [ ] Tôi biết command được parse bởi Bash, sh, PowerShell, CMD hay API nào.
- [ ] Tôi biết shell/PowerShell version và OS của target runner.
- [ ] Tôi phân biệt source quotes với literal quote characters trong argv.
- [ ] Tôi xác định input là dữ liệu, pattern, path hay shell source code.
- [ ] Tôi ghi rõ nguồn và độ tin cậy của từng input value.
- [ ] Tôi biết dự kiến argc và từng argument value ở target.
- [ ] Tôi không dựa vào một dòng log ghép arguments để suy boundaries.
- [ ] Tôi kiểm tra spaces, tabs, newlines và Unicode values.
- [ ] Tôi kiểm tra empty string so với không có argument.
- [ ] Tôi nhận diện unquoted parameter expansion trong Bash command context.
- [ ] Tôi phân biệt word splitting với pathname expansion.
- [ ] Tôi kiểm tra Bash IFS/glob options khi behavior phụ thuộc chúng.
- [ ] Tôi biết double quotes giữ một field cho scalar expansion.
- [ ] Tôi biết Bash single quotes ngăn variable interpolation.
- [ ] Tôi biết quotes trong variable không được reparsed thành shell quotes.
- [ ] Tôi không dùng một chuỗi string làm danh sách nhiều filenames.
- [ ] Tôi dùng Bash arrays và `"${array[@]}"` cho args có cấu trúc.
- [ ] Tôi dùng `"$@"` khi forward positional arguments.
- [ ] Tôi phân biệt `"$@"` với `"$*"` và unquoted `$@`.
- [ ] Tôi không dùng `for f in $(ls)` để parse filenames.
- [ ] Tôi biết NUL-delimited record protocol khi tên file có newline.
- [ ] Tôi hiểu command substitution bỏ trailing newlines.
- [ ] Tôi dùng `printf '%s'` với input data thay vì format tùy ý.
- [ ] Tôi phân biệt filename literal với glob/regex pattern input.
- [ ] Tôi kiểm tra path bắt đầu bằng `-` theo target option grammar.
- [ ] Tôi xác minh utility có hỗ trợ `--` trước khi dùng.
- [ ] Tôi biết quote không tự ngăn path traversal/symlink/permissions errors.
- [ ] Tôi phân biệt redirection operands với command arguments.
- [ ] Tôi không cho untrusted data trở thành `eval`/`sh -c` source.
- [ ] Tôi biết `bash -c` dùng argument đầu sau script làm `$0`.
- [ ] Tôi không coi một lần quoting là đủ khi có nhiều nested shells.
- [ ] Tôi đánh dấu process nào thực thi code dưới elevated privileges.
- [ ] Tôi kiểm soát PATH/command provenance khi gọi executable.
- [ ] Tôi không dùng `Invoke-Expression` để sửa quoting theo thói quen.
- [ ] Tôi phân biệt PowerShell expression, argument và native invocation modes.
- [ ] Tôi hiểu PowerShell variable string có thể chứa spaces mà không bị Bash IFS split.
- [ ] Tôi biết PowerShell single/double quoted string semantics.
- [ ] Tôi dùng `$()` khi cần subexpression trong expandable PowerShell string.
- [ ] Tôi dùng `-LiteralPath` với filename literal khi cmdlet hỗ trợ.
- [ ] Tôi không coi `-LiteralPath` thay mọi application input validation.
- [ ] Tôi biết `& $tool @args` khác `& 'tool --options'`.
- [ ] Tôi dùng arrays/hashtable splatting theo command parameter contract.
- [ ] Tôi kiểm tra empty arguments và embedded quotes trên PowerShell native target.
- [ ] Tôi không suy PS 5.1/7.x native argument behavior giống hệt.
- [ ] Tôi biết `$PSNativeCommandArgumentPassing` phụ thuộc version/platform.
- [ ] Tôi không lạm dụng `--%` cho script PowerShell cross-platform.
- [ ] Tôi biết CMD single quotes không nhóm text giống Bash.
- [ ] Tôi hiểu CMD percent expansion tại parse-time trong blocks.
- [ ] Tôi kiểm tra delayed expansion khi data chứa `!`.
- [ ] Tôi không tự chế một cách escape dùng cho mọi nested CMD parsers.
- [ ] Tôi ưu tiên Python subprocess argv list thay vì `shell=True` với data không tin cậy.
- [ ] Tôi không dùng `shlex.quote` như Windows PowerShell/CMD quoting tool.
- [ ] Tôi ưu tiên Node `spawn`/`execFile` khi cần args có cấu trúc.
- [ ] Tôi kiểm tra `error`, exit status và streams của child process đúng nguồn.
- [ ] Tôi phân biệt JSON/YAML quoting với shell quoting.
- [ ] Tôi không đưa trực tiếp untrusted CI expressions vào shell source.
- [ ] Tôi dùng provider environment/data channel khi truyền CI event values.
- [ ] Tôi nhận diện local-shell và remote-shell boundary qua SSH.
- [ ] Tôi không tin direct local quoting sẽ ngăn remote command reparsing.
- [ ] Tôi phân biệt Docker direct exec với `sh -c` trong container.
- [ ] Tôi phân biệt Kubernetes list-form args với shell script string.
- [ ] Tôi kiểm tra executable path/cwd/env và runner/OS version.
- [ ] Tôi biết PATH chứa user-writable directories có nguy cơ command hijacking.
- [ ] Tôi giữ stderr/stdout và exit status của đúng command khi debug.
- [ ] Tôi xác định tool option parser có thể hiểu dữ liệu như option.
- [ ] Tôi kiểm tra filesystem/path permissions và symlink risks riêng.
- [ ] Tôi dùng dữ liệu giả và temporary directories khi kiểm chứng argv.
- [ ] Tôi không chạy payload nguy hiểm để chứng minh nguy cơ injection.
- [ ] Tôi không in raw credentials, access tokens hoặc user-private filenames vào logs.
- [ ] Tôi xem ShellCheck/PSScriptAnalyzer là hỗ trợ, không thay review.
- [ ] Tôi mô tả root cause, bản sửa, test input và expected argv trong review comment.
- [ ] Tôi kiểm tra behavior sau khi sửa trên shell/OS/runtime thật của deployment.
- [ ] Tôi biết quoting đúng là điều kiện cần thường gặp, không phải bảo đảm end-to-end security.

## 65. Ghi nhớ

**Quoting đúng phải được đánh giá qua argv thực tế.** Trong Bash, dấu nháy trong source điều khiển shell parsing; quoted scalar expansion thường giữ một value, còn unquoted expansion có thể bị word splitting và pathname expansion. Một filename có spaces, empty string, wildcard hoặc newline không được chuyển thành nhiều arguments chỉ vì script dùng string list, `for x in $(ls)` hay `$variable` unquoted. Khi có nhiều arguments, dùng Bash array `"${array[@]}"` hoặc `"$@"` để giữ từng ranh giới. Với filenames tùy ý trên Unix, NUL-delimited protocol tránh mất records do newline.

**Giữ đúng argument boundary không tự giải quyết option parsing.** Dấu nháy có thể giúp utility nhận `-notes.txt` như một argument, nhưng target vẫn có thể hiểu nó là option; `--` chỉ có tác dụng ở tools hỗ trợ. Tương tự, một quoted path chứa `..` vẫn có thể traversal; symlinks/ACL, filesystem rules và cwd phải được review riêng. Regex, glob, JSON và shell code là **những ngôn ngữ khác nhau** sau khi argv được tạo. Input phải được validate ở parser cuối cùng.

**Bash, PowerShell, CMD và process APIs không dùng chung một quy tắc escape.** PowerShell có object/parameter binding, `-LiteralPath` và `&`/splatting; native executable trên Windows có thêm command-line parsing và version-dependent behavior. CMD có percent/delayed expansion, trong đó dấu `!` và parenthesized blocks dễ gây lỗi. Python `subprocess.run([...])` và Node `spawn(command, args, {shell:false})` thường giúp giữ structured arguments tốt hơn việc tạo shell command strings, nhưng cũng cần kiểm tra application/Windows target parser và process environment.

**Mỗi lớp parse bổ sung là một ranh giới mới.** CI template expression có thể được thay trước khi Bash chạy; SSH remote command có thể được remote shell parse lại; container `sh -c` tạo thêm interpreter. `eval`, `Invoke-Expression` và `shell=True` với untrusted strings đưa data vào source code, làm tăng nguy cơ command injection. Chọn argv/data-channel APIs có schema, trusted executable paths, least privilege và những assertions về expected arguments thay vì “thêm quotes” nhiều lần theo cảm tính.

**Quy trình review tốt nhất:** Định danh shell/OS/command version; truy vết input từ nguồn đến target; ghi expected `argc`/argv hoặc named parameters; kiểm tra splitting, globbing, empty values, leading dash, redirections, nested parsers và status; chạy fixture trong môi trường an toàn; so sánh actual arguments với contract; rồi sửa **đúng lớp gây lỗi**. Đừng log raw secrets hoặc dùng test có tác động để chứng minh một vấn đề quoting. Như vậy script Bash/PowerShell sẽ chính xác, portable và dễ chẩn đoán hơn.



