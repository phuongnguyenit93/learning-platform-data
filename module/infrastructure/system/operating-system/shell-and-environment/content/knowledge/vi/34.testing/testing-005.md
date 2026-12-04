# Kiểm thử dữ liệu có xuống dòng và ranh giới đối số

## 1. Vì sao phải kiểm thử riêng newline và arguments?

Một script nhận file CSV, xử lý từng dòng rồi gọi một chương trình khác. Trên máy tác giả, file chỉ có các dòng ngắn, không có khoảng trắng đặc biệt; script chạy đúng. Khi đưa vào CI, input có dòng trống, dấu cách ở đầu/cuối, CRLF, ký tự Unicode và dòng cuối không có newline, kết quả lại sai. Một đường dẫn như `reports/final report.csv` còn bị tách thành hai arguments vì thiếu quote.

Đây là hai nhóm vấn đề liên quan nhưng khác nhau:

- **Dữ liệu có xuống dòng** là nội dung được truyền qua file, stdin, stdout hoặc một chuỗi. Ta cần biết chính xác byte nào là delimiter, dòng trống có ý nghĩa gì và có giữ được dòng cuối không có newline hay không.
- **Ranh giới đối số** là cách một command nhận nhiều giá trị riêng biệt qua process arguments. Một argument có thể chứa dấu cách, tab hoặc newline; những ký tự đó không tự tạo ra argument mới. Shell có thể vô tình tách một giá trị thành nhiều arguments nếu expansion không được quote.

Bài **“Kiểm thử dữ liệu có xuống dòng và ranh giới đối số”** thuộc chương **Kiểm thử** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module hướng tới việc làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, script, process và khác biệt giữa Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

1. Phân biệt byte stream, dòng văn bản, record delimiter và process arguments.
2. Tạo fixture chính xác cho LF, CRLF, dòng trống, whitespace, Unicode và file không có newline cuối.
3. Viết vòng đọc dòng trong POSIX sh/Bash không làm mất dấu cách hoặc dòng cuối.
4. Dùng `"$@"`, Bash arrays và argument lists để giữ nguyên ranh giới đối số.
5. Hiểu giới hạn của command substitution, shell variables, NUL byte và các cách đọc file theo dòng.
6. Kiểm thử PowerShell, CMD và native executables với input chứa whitespace/newline.
7. Thiết kế test harness kiểm tra số lượng, giá trị, byte, stdout/stderr và exit status.

**Tư duy cốt lõi:** một command line là cấu trúc gồm executable và các arguments riêng biệt; một file hoặc stream là chuỗi byte có quy tắc phân tách. Không được suy luận cấu trúc của cái này từ cách cái kia hiển thị trên terminal.

## 2. Ba tầng phải tách biệt: shell text, argv và byte streams

Khi gõ một lệnh, shell đọc **source text**, diễn giải quoting/expansion/redirection rồi tạo process với executable và danh sách arguments. Sau khi process chạy, stdin/stdout/stderr là các luồng byte hoặc dữ liệu do runtime quản lý. Newline trong một argument không trở thành delimiter của argv; dấu cách trong file không tự tạo ra process argument.

```mermaid
flowchart TD
    A["Command text trong shell"] --> B["Parsing + quoting + expansion"]
    B --> C["Executable + argv[0..n]"]
    C --> D["Process"]
    D <--> E["stdin: byte stream"]
    D --> F["stdout: byte stream"]
    D --> G["stderr: byte stream"]
    H["File: bytes + encoding + newline convention"] --> E
    F --> I["File / pipe / consumer"]
```

Ví dụ shell POSIX:

```sh
report='final report.csv'
some-tool --input "$report"
```

Ở đây shell tạo một argument có giá trị `final report.csv` cho option `--input` và một argument cho giá trị option. Nếu bỏ quote:

```sh
some-tool --input $report
```

shell có thể thực hiện **word splitting** rồi **pathname expansion**, khiến tên file bị tách hoặc wildcard được mở rộng. Cách diễn giải cụ thể còn phụ thuộc shell; đây là hành vi POSIX shell/Bash điển hình.

### 2.1. Newline trong data không phải newline trong command source

Giá trị biến có thể chứa newline:

```sh
message='first line
second line'
some-tool "$message"
```

Nếu quote đúng, process nhận **một argument** có newline bên trong. Terminal có thể hiển thị argument đó thành hai dòng, nhưng số arguments vẫn không đổi.

### 2.2. Một process không nhận “chuỗi lệnh” theo cách bạn nhìn trên màn hình

Trên POSIX, process nhận một mảng arguments, mỗi phần tử là một chuỗi byte theo quy ước hệ thống, kết thúc bằng NUL ở cấp API. Không có byte NUL bên trong một argument. Trên Windows, process creation thường truyền một command-line string và chương trình/runtime đích parse lại thành arguments; do đó phải kiểm thử cả caller và parser của executable.

### 2.3. Ba loại delimiter thường bị nhầm

| Delimiter | Thuộc tầng nào? | Ví dụ |
|---|---|---|
| Space/tab trong command source | Shell parser/word splitting | Tách words nếu không quote |
| LF/CRLF trong file | Text/record format | Phân tách dòng |
| NUL giữa tên file trong stream | Record framing | `find -print0` trên Unix |

Không dùng `cut -d ' '` để parse một command line đã được shell xử lý, và không dùng `read` theo newline để suy ra ranh giới argv.

## 3. Xác định contract dữ liệu trước khi viết test

Một test chỉ có ý nghĩa khi nói rõ input bytes được hiểu thế nào. Trước khi chọn công cụ, hãy ghi:

- Encoding: UTF-8, UTF-8 BOM, UTF-16 hay một encoding khác?
- Line ending: LF, CRLF, CR riêng lẻ hay cho phép nhiều kiểu?
- Dòng trống: bỏ qua, giữ lại hay coi là lỗi?
- Whitespace: leading/trailing spaces có được bảo toàn không?
- Dòng cuối: bắt buộc có delimiter hay chấp nhận EOF ngay sau ký tự cuối?
- Record format: plain text, CSV, JSON Lines, log hay binary?
- Arguments: số lượng, thứ tự, empty argument, newline trong argument và option terminator.
- Output: newline convention, encoding, stdout/stderr và exit codes.

### 3.1. Ví dụ contract cho một công cụ đếm dòng

Giả sử công cụ `count-records` nhận một file text và in số record hợp lệ:

```text
Encoding: UTF-8 without BOM
Line endings: LF or CRLF
Empty line: counts as one record
Whitespace: preserve; do not trim
Final newline: optional
Embedded NUL: rejected
Argument contract: exactly one input path
Success: stdout contains one decimal integer + LF, exit 0
Failure: stdout empty, diagnostic on stderr, exit nonzero
```

Đây là **contract ví dụ**, không phải hành vi mặc định của `wc`, `awk` hay mọi CLI. Nếu muốn bỏ dòng trống hoặc trim whitespace, phải ghi rõ và test điều đó.

### 3.2. Đừng để test tự đoán semantics

Nếu test gọi `wc -l` rồi coi kết quả là “số dòng”, bạn đã ngầm chọn quy tắc **đếm byte LF**. File bốn record nhưng record cuối không có LF có thể cho kết quả ba. Nếu contract đếm logical records, cần parser xử lý EOF cuối file.

### 3.3. Phân biệt empty file, empty record và empty argument

- **Empty file:** stream có 0 byte.
- **Empty record:** hai delimiter liên tiếp tạo record rỗng, hoặc record rỗng cuối tùy format.
- **Empty argument:** process nhận một argument có độ dài 0, ví dụ POSIX `tool ""`.

Ba trường hợp này không tương đương. Một test suite cần có ca riêng cho từng loại.

## 4. LF, CRLF, CR và dòng cuối không có newline

### 4.1. Byte nào biểu diễn newline?

| Quy ước | Bytes (hex) | Tên thường gặp |
|---|---|---|
| LF | `0A` | Unix/Linux, nhiều file text hiện đại |
| CRLF | `0D 0A` | Windows text files phổ biến |
| CR | `0D` | Một số định dạng/hệ thống cũ |

Đừng nhìn một file trong editor rồi kết luận bytes. Editor có thể tự normalize line endings khi mở hoặc lưu. Dùng công cụ xem bytes như `od`, `xxd` nếu có, hoặc API đọc bytes.

### 4.2. Ví dụ một fixture có nhiều trường hợp

```sh
printf 'alpha\n\nbeta\r\ngamma' > sample.txt
```

Bytes mong đợi:

```text
61 6c 70 68 61 0a 0a 62 65 74 61 0d 0a 67 61 6d
6d 61
```

Fixture có dòng `alpha` kết thúc LF, một dòng trống, `beta` kết thúc CRLF và `gamma` kết thúc EOF không có delimiter cuối.

### 4.3. `wc -l` đếm newline, không phải mọi định nghĩa “record”

```sh
printf 'alpha\n\nbeta\r\ngamma' > sample.txt
wc -l < sample.txt
```

Với fixture trên, `wc -l` đếm ba byte LF. File chứa bốn logical records nếu contract coi dòng cuối không có newline là một record. Không gọi đây là lỗi của `wc`: lệnh đang thực hiện đúng phép đếm delimiter.

### 4.4. CRLF khi đọc bằng POSIX shell

POSIX `read` tách theo newline LF. Nếu input dùng CRLF, ký tự CR trước LF có thể còn ở cuối biến. Khi so sánh chuỗi, `beta\r` khác `beta`. Chỉ loại CR nếu contract nói input chấp nhận CRLF; không trim toàn bộ whitespace để che sai lệch.

### 4.5. Dòng cuối không có newline là trường hợp phải test

Nhiều file text hợp lệ có dòng cuối không kết thúc bằng LF. Một vòng lặp chỉ viết:

```sh
while IFS= read -r line; do
    process "$line"
done < "$input"
```

có thể không xử lý nội dung cuối khi `read` trả nonzero vì EOF trước delimiter. Mẫu thường dùng để giữ cả phần cuối:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    process "$line"
done < "$input"
```

Điều kiện thứ hai cho phép xử lý giá trị còn lại sau EOF. Mẫu này phù hợp **line-oriented text**; không giải quyết NUL bytes, binary records hoặc mọi Unicode line separator.

### 4.6. Newline trong nội dung hay delimiter?

Một file log có thể định nghĩa mỗi LF là record boundary; một JSON string có thể chứa ký tự xuống dòng được escape thành hai bytes `\` và `n`, trong khi pretty-printed JSON có LF định dạng. Không parse structured data bằng cách tách newline nếu newline có thể nằm trong nội dung theo format. Dùng parser đúng định dạng (CSV/JSON/JSONL) và test multiline fields nếu format hỗ trợ.

## 5. Tạo fixture chính xác bằng `printf`, không dựa vào phím Enter

Để kiểm thử newline, phải biết bytes được ghi ra. `echo` không phải lựa chọn tốt cho fixture chính xác vì option handling và cách diễn giải escape có thể khác implementations. POSIX `printf` có format xác định hơn.

### 5.1. Fixture LF, blank line và final line không có LF

```sh
printf 'first\n\nlast' > fixture-lf.txt
```

Mẫu này tạo ba records theo contract line-oriented: `first`, một record rỗng, và `last` ở EOF. Có đúng hai byte LF trong file.

### 5.2. Fixture CRLF

```sh
printf 'first\r\nsecond\r\n' > fixture-crlf.txt
```

Đây là hai dòng kết thúc CRLF và file có delimiter cuối. Khi đọc bằng POSIX `read`, ký tự CR có thể còn ở cuối giá trị; test nên xác minh điều đó theo contract.

### 5.3. Fixture có spaces, tab và newline trong một argument

```sh
value='leading and trailing '
value=$(printf '%s%s' "$value" 'spaces')
value=$(printf '%s\t%s' "$value" 'first-tab')
value=$(printf '%s\n%s' "$value" 'second-line')

some-tool "$value"
```

Argument là **một giá trị duy nhất**, chứa dấu cách, tab và newline. Trong test tự động nên tạo tab bằng `printf '\t'` để tránh editor tự chuyển tab thành spaces.

### 5.4. Tạo file bytes và kiểm tra bằng `od`

```sh
printf 'A\nB\r\nC\tD' > fixture.txt
od -An -tx1 fixture.txt
```

`od` hiển thị hex để xác minh `0a`, `0d 0a` và `09`. Option/format của `od` có thể khác giữa implementations; nếu test phụ thuộc chính xác output của `od`, pin utility version hoặc dùng byte-inspection tool đã chọn.

### 5.5. Không để fixture phụ thuộc line endings của editor

Editor, Git checkout hoặc công cụ sinh dữ liệu có thể chuyển line endings. Tạo fixture bằng byte APIs/printf trong test setup, hoặc quản lý golden files với checksum/attributes. Kiểm tra bytes thực trước khi chạy parser.

## 6. Ranh giới đối số trong POSIX sh và Bash

### 6.1. Quote từng giá trị khi expansion

Trong POSIX sh/Bash, khi truyền biến làm argument:

```sh
input='reports/final report.csv'
pattern='two words'

some-tool --input "$input" --pattern "$pattern"
```

Shell giữ mỗi expansion được quote thành một word, bất kể có space, tab hoặc newline. Bỏ quote có thể kích hoạt word splitting và pathname expansion.

### 6.2. Khác biệt giữa `"$@"` và `"$*"`

```sh
show_args() {
    printf 'argc=%s\n' "$#"
    for arg do
        printf '<%s>\n' "$arg"
    done
}

set -- 'two words' '' 'line one
line two'
show_args "$@"
```

- `"$@"` mở rộng thành **mỗi positional parameter là một argument riêng**, giữ cả argument rỗng.
- `"$*"` gộp các positional parameters thành **một argument**, phân cách bởi ký tự đầu của `IFS`.
- `$@` không quote có thể bị splitting/globbing lại.
- `$*` không quote cũng không giữ được boundaries.

Khi viết wrapper chuyển tiếp toàn bộ đối số, dùng `some-tool "$@"`, không dùng `some-tool "$*"`.

### 6.3. Forward arguments trong function

```sh
run_report() {
    # Giữ nguyên mỗi argument caller truyền vào.
    report-tool "$@"
}

run_report --input 'final report.csv' --label ''
```

Function nhận lại positional parameters của chính nó. `"$@"` là cơ chế quan trọng để viết wrapper an toàn và kiểm thử empty arguments.

### 6.4. Bash arrays lưu nhiều arguments có cấu trúc

```bash
input='final report.csv'
label='nightly run'
args=(--input "$input" --label "$label" '')

report-tool "${args[@]}"
```

`"${args[@]}"` mở rộng mỗi phần tử thành một argument, bao gồm phần tử rỗng. `"${args[*]}"` tạo một word duy nhất trong double quotes. Indexed arrays là tính năng Bash, không phải POSIX sh; nếu cần portable sh, dùng positional parameters (`set --`) hoặc truyền arguments qua function.

### 6.5. Kiểm thử argument rỗng

Một command:

```sh
tool alpha "" omega
```

có **ba arguments** sau tên chương trình: `alpha`, empty string, `omega`. Không phải hai. Wrapper có thể vô tình bỏ empty argument khi dùng default expansion, unquoted expansion hoặc chuyển qua command string. Test cần xác minh count và length từng argument.

### 6.6. Dấu cách, tab và newline trong một argument

```sh
one='two words'
two='line A
line B'
three=$(printf 'tab\tinside')

tool "$one" "$two" "$three"
```

Process nhận ba arguments. Newline bên trong `"$two"` không chia argument; tab bên trong `"$three"` cũng không. Output `printf '%s\n'` có thể trông như nhiều dòng, vì vậy cần một **argv probe** để đếm và encode từng phần tử.

## 7. Tạo argv probe để kiểm tra chính xác process nhận gì

Không thể kết luận arguments đúng chỉ bằng cách in command line. Một probe nên báo **số arguments, byte length và bytes của từng argument**. Nhờ đó newline bên trong một argument không bị nhầm thành một argument mới.

### 7.1. Probe POSIX sh

Nội dung file `argv-probe.sh`:

```sh
#!/bin/sh
set -eu

printf 'argc=%s\n' "$#"
index=0
for arg do
    index=$((index + 1))
    printf 'arg[%s].bytes=' "$index"
    printf '%s' "$arg" | wc -c
    printf 'arg[%s].hex=' "$index"
    printf '%s' "$arg" | od -An -tx1
done
```

Ví dụ gọi:

```sh
probe='line one
line two'
sh ./argv-probe.sh 'two words' '' "$probe"
```

Kỳ vọng:

- `argc=3`.
- Argument thứ nhất có bytes của `two words`.
- Argument thứ hai có length 0.
- Argument thứ ba chứa một byte LF giữa hai phần.

Output hex từ `od` có format theo implementation và locale; trong CI, chuẩn hóa kết quả hoặc dùng byte probe do test suite kiểm soát.

### 7.2. Không dùng `echo` làm probe

`echo` có thể diễn giải option hoặc backslash escapes khác nhau giữa shell/utilities. Hơn nữa:

```sh
printf '<%s>\n' "$arg"
```

vẫn có thể hiển thị newline nằm trong argument như một dòng mới. Đó là output rendering, không phải ranh giới argv. Probe cần in **mỗi argument theo index** và encode nội dung.

### 7.3. Kiểm tra argument chứa wildcard

```sh
mkdir -p lab
touch lab/a.csv lab/b.csv
pattern='lab/*.csv'

sh ./argv-probe.sh "$pattern"
```

Khi quote, process nhận literal `lab/*.csv`. Nếu bỏ quote, shell có thể mở rộng thành hai path. Dùng directory test riêng như ví dụ; không tạo fixture trong thư mục dùng chung hoặc nơi đã có dữ liệu.

### 7.4. NUL delimiter để quan sát bytes không làm NUL thành argument

```sh
printf '%s\0' 'alpha' 'two words' '' | od -An -tx1
```

Đây là cách **mã hóa một danh sách arguments** thành byte stream để probe đọc lại: NUL phân tách các phần tử. Nó không chứng minh argument có thể chứa NUL; NUL chỉ là delimiter bên ngoài. Process arguments trên POSIX không thể chứa byte NUL bên trong một phần tử.

## 8. Đọc từng dòng trong POSIX sh/Bash mà không làm mất dữ liệu

### 8.1. `IFS= read -r` có hai nhiệm vụ

- `IFS=` ngăn `read` loại leading/trailing IFS whitespace hoặc chia nội dung theo IFS.
- `-r` ngăn `read` diễn giải backslash như escape/line continuation.

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'record: <%s>\n' "$line"
done < "$input"
```

Mẫu này giữ leading/trailing spaces và xử lý dòng cuối không có newline. Nó không tự xử lý CRLF normalization hoặc binary data.

### 8.2. Vì sao `read line` có thể làm mất whitespace?

Mặc định `read` dùng `IFS` để phân tách/trim dữ liệu. Nếu cần giữ nội dung text chính xác:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    process "$line"
done < "$input"
```

Không đặt `IFS` thành dấu cách để “tách CSV” rồi giả định quoted fields, dấu phẩy hoặc multiline field sẽ được parse đúng. CSV là một format có quy tắc quote riêng; dùng parser CSV.

### 8.3. Blank line và line cuối

Fixture:

```sh
printf 'A\n\nC' > input.txt
```

Vòng lặp `while IFS= read -r ... || [ -n "$line" ]` phải xử lý:

1. `A`
2. Chuỗi rỗng cho blank record.
3. `C` ở EOF không có LF cuối.

Một counter có thể tăng cho mỗi lần body chạy; expected count là 3 theo contract line-oriented đã định.

### 8.4. CRLF cần chính sách rõ

Nếu input chấp nhận CRLF, giá trị `line` có thể kết thúc bằng `\r`. Đừng xóa mọi whitespace bằng `sed 's/[[:space:]]*$//'` nếu spaces cuối dòng có ý nghĩa. Nếu contract yêu cầu loại **một CR ngay trước LF**, thực hiện chuẩn hóa có chủ đích và test cả dòng kết thúc CR đơn lẻ.

### 8.5. `read` không phải binary reader

Shell variables không thể lưu NUL byte; việc đọc stream có NUL bằng `read` có thể mất hoặc thay đổi dữ liệu tùy shell. Với binary payload, dùng công cụ/API xử lý bytes (Python, .NET, native tool), không đưa qua shell variables.

### 8.6. Không dùng pipeline nếu cần cập nhật biến của parent shell

Trong nhiều shell POSIX, lệnh bên trái pipeline chạy trong subshell:

```sh
count=0
printf 'A\nB\n' |
while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

Giá trị `count` bên ngoài có thể vẫn là 0 vì loop chạy trong subshell. Nếu cần giữ biến, redirect file vào loop như mục 8.1 hoặc chọn kỹ thuật phù hợp shell đích. Bash có một số options ảnh hưởng pipeline subshell, nhưng không nên dựa vào behavior không portable.

## 9. Command substitution, here-doc và here-string có quy tắc newline riêng

### 9.1. Command substitution loại bỏ newline ở cuối

```sh
value=$(printf 'alpha\n\n')
printf '%s' "$value" | od -An -tx1
```

Command substitution `$(...)` loại bỏ **tất cả newline liên tiếp ở cuối output**. Giá trị nhận được không giữ hai LF cuối như byte stream ban đầu. Newline ở giữa output thường vẫn còn.

Nếu cần giữ chính xác trailing newlines, đừng capture stream vào scalar bằng command substitution; hãy ghi file/pipe và xử lý byte stream, hoặc dùng API đọc file theo bytes.

### 9.2. Command substitution không thể giữ NUL

POSIX shell variables không biểu diễn được NUL. Command substitution vì vậy không phù hợp để capture arbitrary binary output. Nếu output có thể chứa NUL, giữ ở file/pipe và dùng tool xử lý binary.

### 9.3. Here-document luôn kết thúc bằng newline trước delimiter

```sh
some-tool <<'EOF'
first line

last line
EOF
```

Nội dung được gửi qua stdin; newline trước dòng delimiter là một phần input. Quote delimiter (`'EOF'`) ngăn parameter/command/arithmetic expansion trong nội dung. Nếu delimiter không quote, các expansion có thể diễn ra.

### 9.4. `<<-` chỉ loại tab đầu dòng

POSIX here-document `<<-EOF` có thể loại **tab** ở đầu dòng body và delimiter để hỗ trợ indent. Nó không tự loại spaces. Không dùng `<<-` khi dữ liệu có leading tabs mang ý nghĩa.

### 9.5. PowerShell here-string và here-string terminator

PowerShell here-string bắt đầu bằng `@'` hoặc `@"` và kết thúc bằng `'@` hoặc `"@` ở dòng riêng theo quy tắc cú pháp. Here-string giữ multiline text nhưng không nên dùng để chứng minh byte-for-byte newline của file; encoding/line endings khi ghi vẫn phụ thuộc API/cmdlet. Here-string double-quoted còn thực hiện variable/subexpression expansion.

### 9.6. PowerShell here-string không giống shell here-doc

PowerShell pipeline truyền objects giữa cmdlets; khi redirect/capture native text, encoding và conversion rules của host/runtime cũng tham gia. Nếu test yêu cầu bytes chính xác, dùng `[System.IO.File]::WriteAllBytes` hoặc stream APIs với byte array, không suy từ cách here-string hiển thị.

## 10. PowerShell: phân biệt object pipeline, text lines và byte arrays

PowerShell pipeline không đơn giản là một pipe byte giống POSIX shell. Cmdlets thường truyền **.NET objects**; native executables giao tiếp bằng stdin/stdout/stderr theo process/encoding rules. Khi test dữ liệu nhiều dòng, phải xác định đang làm việc với object, string hay byte array.

### 10.1. `Get-Content` mặc định trả nội dung theo dòng

```powershell
$lines = Get-Content -LiteralPath $path
$text  = Get-Content -LiteralPath $path -Raw
$bytes = [System.IO.File]::ReadAllBytes($path)
```

- `Get-Content` mặc định phát các dòng như các pipeline objects; delimiters đã được xử lý để tạo line values.
- `-Raw` trả nội dung file thành một string duy nhất (đối với text provider phù hợp), giữ newline bên trong string.
- `ReadAllBytes` đọc byte array, không decode text.

Nếu cần giữ đúng bytes, chọn `ReadAllBytes`. Nếu cần một string Unicode, chọn encoding tường minh khi đọc và hiểu rằng conversion bytes-to-string đã xảy ra.

### 10.2. Đếm dòng không giống đếm newline bytes

```powershell
$lines = @(Get-Content -LiteralPath $path)
"records=$($lines.Count)"
```

Đây là số line objects sau khi cmdlet phân tích nội dung; nó có thể khác `wc -l` trên file thiếu delimiter cuối, và khác byte count. Contract phải chọn **logical records** hay **LF delimiters**, không so hai phép đo như thể cùng nghĩa.

### 10.3. `-split` dùng regular expression

```powershell
$text = [System.IO.File]::ReadAllText($path)
$parts = $text -split "\r?\n"
```

`-split` nhận regex pattern; nó không phải delimiter string thuần. Nếu pattern đến từ input, phải escape/validate theo ý định. Test riêng file có CRLF, LF, dòng trống và final newline để xác định array elements cuối. Không dùng `-split '\s+'` nếu spaces/tabs bên trong record phải được bảo toàn.

### 10.4. `String.Split` với delimiter rõ

Nếu chỉ cần tách theo một ký tự literal, .NET `String.Split` có overloads dùng character/string separators và options. Chọn overload có chủ đích, đặc biệt `StringSplitOptions.None` vs `RemoveEmptyEntries`; lựa chọn thứ hai sẽ loại phần tử rỗng và làm mất blank records.

### 10.5. PowerShell array splatting giữ từng argument cho command invocation

```powershell
$nativeArgs = @(
    '--input'
    'final report.csv'
    '--label'
    ''
    'line one' + [char]10 + 'line two'
)

& $exe @nativeArgs
$exitCode = $LASTEXITCODE
```

`@nativeArgs` là splatting: từng phần tử của array được chuyển thành một argument cho invocation. Với native executables, cách encode command line cuối cùng còn phụ thuộc PowerShell version, OS và parser của chương trình đích. Không suy rằng mọi process nhận đúng chỉ vì array phía PowerShell có đúng giá trị.

### 10.6. PowerShell 7.3+ và native argument passing modes

PowerShell 7.3 giới thiệu `$PSNativeCommandArgumentPassing` với modes như `Legacy`, `Standard` và `Windows`. Khác biệt có thể tác động empty arguments, embedded quotes và các native executables Windows có parsing conventions riêng. Windows PowerShell 5.1 có legacy behavior.

Khi support nhiều phiên bản, ghi rõ version/mode trong test matrix; chạy một **native argv probe** trên từng runtime và kiểm tra kết quả do executable đích parse. Không dựa trên `Write-Output $nativeArgs` để kết luận child process nhận đúng.

### 10.7. Empty string, null và missing argument khác nhau

- `''`: chuỗi rỗng, một giá trị có độ dài 0.
- `$null`: không có object/string value theo ngữ nghĩa PowerShell.
- Không có phần tử array: không có argument được truyền.

Native argument passing có thể xử lý null/empty theo rules của runtime; nếu CLI cần phân biệt empty string với missing option, test riêng và xác định hành vi cho mỗi PowerShell version.

### 10.8. Encoding khi đọc và ghi PowerShell

`Get-Content`, `Set-Content`, `Out-File` và redirection có default encoding khác nhau giữa Windows PowerShell 5.1 và PowerShell 7. Khi contract cần UTF-8 không BOM hoặc bytes chính xác, dùng .NET APIs với encoding được chỉ định:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
[System.IO.File]::WriteAllBytes($path, [byte[]](0x41, 0x0A, 0x42))
```

Hai thao tác trên có mục đích khác nhau: `WriteAllText` encode string theo encoding đã chọn; `WriteAllBytes` ghi bytes y nguyên. Không dùng `WriteAllText` để chứng minh một file nhị phân được giữ nguyên.

## 11. CMD batch: `FOR /F` không phải bộ đọc file giữ nguyên mọi dòng

CMD batch có thể xử lý một số dòng text đơn giản, nhưng `FOR /F` thường **bỏ qua dòng trống**, tách tokens theo delimiters và có quy tắc `eol`. Nó không phù hợp để kiểm thử file text tùy ý hoặc binary.

### 11.1. Ví dụ cách `FOR /F` token hóa

```bat
@echo off
setlocal DisableDelayedExpansion
for /f "usebackq tokens=1,2 delims=," %%A in ("input.csv") do (
  echo first=%%A second=%%B
)
endlocal
```

Mẫu này chỉ phù hợp với fixture CSV rất đơn giản không có quoted comma, embedded newline, blank records có ý nghĩa hoặc dữ liệu cần bảo toàn chính xác. CSV thật cần parser CSV. Không dùng `FOR /F` như thể nó giữ mọi dòng, khoảng trắng và empty fields.

### 11.2. Blank lines và `eol`

`FOR /F` bỏ qua dòng trống; mặc định còn có ký tự đầu dòng dùng làm end-of-line marker. `delims` và `tokens` điều khiển việc tách trường. Đây là **line/token processing**, không phải giữ nguyên một byte stream.

### 11.3. Delayed expansion có thể làm hỏng dấu `!`

Nếu bật `EnableDelayedExpansion`, CMD mở rộng biến dạng `!VAR!` trong lúc xử lý command block. Dữ liệu có dấu chấm than có thể bị biến đổi. Với text arbitrary, tắt delayed expansion trong context đọc/ghi dữ liệu hoặc dùng công cụ khác có semantics rõ hơn.

### 11.4. Percent expansion và block parsing

Trong block `( ... )`, `%VAR%` thường được mở rộng khi CMD parse block, trước khi từng command trong block chạy. Vì vậy đọc `%ERRORLEVEL%` theo cách không đúng có thể lấy giá trị cũ. Delayed expansion lại có trade-off riêng và có thể phá dấu `!` trong dữ liệu. Đây là một lý do không dùng CMD làm parser chung cho nội dung nhiều dòng tùy ý.

### 11.5. Khi nào nên dùng PowerShell hoặc executable chuyên dụng?

Nếu cần giữ blank lines, Unicode, empty arguments, embedded newline hoặc CSV quoted fields, ưu tiên PowerShell/.NET APIs hoặc một CLI được thiết kế cho format đó. Batch có thể là launcher mỏng, nhưng không nên tự viết parser phức tạp cho dữ liệu không tin cậy.

## 12. NUL byte: giới hạn quan trọng của shell variables và process arguments

### 12.1. POSIX argv và environment không thể chứa byte NUL bên trong value

Ở cấp hệ điều hành POSIX, mỗi argument và mỗi environment string được kết thúc bằng NUL. Do đó một phần tử argv hoặc value environment **không thể chứa byte NUL nội tại**. Nó có thể chứa space, tab, LF, CR và các bytes khác theo encoding; NUL là trường hợp đặc biệt.

### 12.2. File và pipe có thể chứa NUL

```sh
printf 'A\000B\n' > binary-fixture.bin
od -An -tx1 binary-fixture.bin
```

File có thể chứa byte `00`. Một chương trình đọc binary bằng file descriptor/byte array có thể giữ nó; shell variable hoặc argv không phải container thích hợp để truyền nguyên bytes đó.

### 12.3. NUL delimiter khi truyền tên file

Tên file POSIX có thể chứa newline, vì vậy danh sách path phân tách bằng newline có thể nhập nhằng. Các công cụ như GNU/BSD `find` và `xargs` có hỗ trợ NUL-delimited modes trên các implementation phổ biến:

```sh
find "$lab_root/input" -type f -print0 |
    xargs -0 -n 1 printf 'path=<%s>\n'
```

**Đây là ví dụ phụ thuộc implementation**, không phải POSIX sh/utility portability guarantee. Kiểm tra `-print0` và `-0` trên đúng phiên bản `find`/`xargs` của môi trường đích. Trong Bash, có thể đọc NUL-delimited values với `read -r -d ''`; POSIX `read` không quy định option `-d`.

### 12.4. Windows native process cũng có giới hạn NUL

Windows CreateProcess truyền command line dạng string kết thúc NUL theo API; native arguments được chương trình con parse từ string này. Không thể truyền NUL bên trong command-line argument. .NET strings có thể biểu diễn U+0000 trong bộ nhớ, nhưng điều đó **không có nghĩa** có thể đưa ký tự đó qua process command line như một argument thông thường.

### 12.5. Test binary data bằng bytes, không bằng terminal

Nếu bài tập xử lý file nhị phân, test phải so byte count/checksum hoặc đọc lại byte array. Không in file lên terminal, không dùng `read` từng dòng, không dùng `Get-Content` text mode rồi kết luận dữ liệu được giữ nguyên.

## 13. Argument boundaries trên Windows: caller và executable parser

### 13.1. Khác POSIX argv array

Trên POSIX, process startup nhận một mảng strings tách riêng. Trên Windows, API tạo process phổ biến nhận một command-line string UTF-16; executable con hoặc runtime của nó tự parse string thành arguments. Các chương trình theo Microsoft C runtime thường có quy tắc quote/backslash riêng, nhưng không phải mọi executable đều dùng cùng parser.

Do đó PowerShell array, .NET `ProcessStartInfo` hoặc một wrapper không tự bảo đảm mọi Windows executable nhận cùng cách hiểu. **Probe ở phía executable đích** mới cho biết ranh giới cuối cùng.

### 13.2. PowerShell 7.3+ có modes native argument passing

`$PSNativeCommandArgumentPassing` ảnh hưởng cách PowerShell gọi native applications. Các mode `Legacy`, `Standard` và `Windows` có khác biệt; một số executable legacy trên Windows có thể được xử lý theo compatibility rules riêng. Ghi version và mode khi test, không mặc định mọi máy đang dùng cùng default.

### 13.3. Kiểm thử executable nhận empty argument và embedded quote

Bộ input mẫu:

```text
argc cases:
  ""
  "two words"
  "a\"b"
  "line one<LF>line two"
  "trailing-backslash\"
  "-looks-like-an-option"
```

Đây là danh sách **giá trị mong muốn**, không phải command line có thể copy nguyên vào mọi shell. Hãy tạo từng value bằng đúng API của caller, gọi probe executable, rồi so số arguments và byte/code units nhận được.

### 13.4. Không dùng `echo args` làm chứng cứ

Executable probe nên in:

- Số lượng arguments.
- Index từng argument.
- Length tính theo bytes/code units theo contract.
- Nội dung encode (ví dụ hex/base64) để không làm newline hiển thị như delimiter.

Tránh log toàn bộ input trong production; fixture chỉ chứa giá trị synthetic. Khi kiểm thử Windows Unicode, phải chọn encoding conversion và so code points/bytes phù hợp thay vì so font terminal.

### 13.5. CMD là một parser trung gian nữa

Nếu PowerShell gọi `cmd.exe /c`, command text có thể qua parsing của PowerShell, sau đó CMD, rồi parser của executable cuối. Mỗi tầng có metacharacters/escaping riêng. Cách dễ kiểm soát hơn thường là gọi executable trực tiếp với arguments, hoặc dùng API process có argument list được hỗ trợ bởi runtime/version. Nếu bắt buộc có CMD wrapper, test end-to-end qua đúng wrapper đó.

### 13.6. Không dùng `%*` như serialization format

Trong batch, `%*` có thể chuyển tiếp phần command-line text, nhưng không phải một format structured/escaped phổ quát cho mọi arguments. Nếu wrapper nhận input arbitrary có quotes, percent, bang, caret hoặc newline, cân nhắc viết wrapper bằng PowerShell hoặc executable chuyên dụng.

## 14. Newline trong environment variables và stdin

### 14.1. Environment variable có thể chứa newline

Trên POSIX, environment value là chuỗi bytes không chứa NUL; nó có thể chứa LF. Nếu quote khi expand:

```sh
MULTILINE='first line
second line'
some-tool "$MULTILINE"
```

process nhận một argument chứa newline. Nếu unquoted, shell word splitting theo `IFS` và pathname expansion có thể thay đổi nó.

### 14.2. Đừng dùng environment variable để truyền file lớn

Environment phù hợp với cấu hình nhỏ và không bí mật, không phải thay thế file/stream cho payload nhiều dòng hoặc binary. Một số OS có giới hạn tổng kích thước argv+environment; Windows cũng có giới hạn command line/process environment theo API/runtime. Giới hạn cụ thể phụ thuộc platform và launch mechanism.

### 14.3. Stdin là byte stream; newline chỉ là convention của consumer

```sh
printf 'first\nsecond\n' | some-tool
```

Producer ghi bytes vào pipe; consumer quyết định đọc byte, line hay records. Nếu consumer chỉ đọc một dòng, phần còn lại có thể chưa được tiêu thụ. Nếu consumer cần EOF để biết payload hoàn tất, producer phải đóng pipe/stream đúng lúc.

### 14.4. Test EOF và không có TTY

```sh
some-tool < fixture.txt
some-tool </dev/null
```

Hai ca này khác nhau: một ca có payload, một ca stdin đóng ngay. Automation không nên treo chờ người dùng nhập nếu contract yêu cầu noninteractive. Trên Windows, có thể dùng process redirection/stream APIs tương ứng; không giả định `/dev/null` tồn tại.

### 14.5. Interactive input và batch input là hai hợp đồng khác

Một công cụ có thể hiển thị prompt khi stdin là terminal, nhưng đọc stream khi stdin là pipe. Test cả hai chỉ khi sản phẩm cam kết cả hai chế độ; với CI/job automation, thường phải có chế độ noninteractive và xử lý rõ khi input bắt buộc bị thiếu.

### 14.6. Không gộp stdout/stderr nếu stdout là machine-readable

Nếu stdout phải là JSON hoặc một số đếm, diagnostic nên đi qua stderr. Redirect `2>&1` có thể làm log text lẫn vào payload và khiến consumer parse sai. Test cần xác minh riêng nội dung/encoding của cả hai kênh.

## 15. CSV, JSON và log: newline không phải lúc nào cũng là record boundary

### 15.1. CSV có thể chứa newline bên trong quoted field

Một CSV hợp lệ có thể có field nhiều dòng:

```csv
id,description,status
1,"first line
second line",ok
2,"single line",ok
```

Tách file bằng `while read` hoặc `Get-Content` rồi xử lý từng dòng sẽ tách một record thành nhiều phần. Dùng parser CSV hiểu quoted fields, delimiter và escaped quote.

### 15.2. JSON string và JSON Lines khác nhau

- **JSON document:** có thể pretty-print nhiều dòng; một document không nhất thiết là một record mỗi dòng.
- **JSON Lines/NDJSON:** quy ước mỗi dòng là một JSON value riêng; newline là record delimiter theo format.
- **JSON string:** newline bên trong string phải được biểu diễn theo JSON escaping; parser sẽ giải mã thành character.

Không áp dụng `split '\n'` cho mọi file có đuôi `.json`.

### 15.3. Log format cần quy định escaping

Nếu một record log chứa user message có newline, log writer phải escape/encode newline hoặc dùng framing khác để parser không nhầm thành record mới. Một test cần có payload synthetic chứa LF, CR và tab rồi xác minh parser chỉ nhận đúng số records.

### 15.4. Binary protocols không dùng newline tùy tiện

Nếu payload có thể chứa mọi byte, chọn framing rõ (length-prefix, delimiter được escape hoặc container format) và parser binary. Newline-delimited text chỉ phù hợp khi format định nghĩa rõ cách xử lý delimiter trong content.

## 16. Bộ fixture bắt buộc cho newline và arguments

Một bộ fixture tốt nhỏ nhưng phủ được ranh giới hay lỗi. Nên tạo bằng code trong test setup để tránh line ending tự đổi khi checkout.

| ID | Dữ liệu | Kỳ vọng |
|---|---|---|
| NL-01 | Empty file, 0 bytes | 0 records |
| NL-02 | `A\n` | 1 record theo LF contract |
| NL-03 | `A` (không LF cuối) | 1 record nếu chấp nhận EOF cuối |
| NL-04 | `A\n\nB` | 3 records, có blank record |
| NL-05 | `A\r\nB\r\n` | 2 records CRLF |
| NL-06 | `A\rB` | Chấp nhận/từ chối theo CR-only policy |
| NL-07 | Leading/trailing spaces | Giữ hoặc trim theo contract |
| NL-08 | Tab trong record | Không tự biến thành delimiter khác |
| NL-09 | UTF-8 tiếng Việt | Decode đúng theo encoding đã chọn |
| NL-10 | UTF-8 BOM | Xử lý BOM theo policy |
| NL-11 | NUL trong binary fixture | Reject hoặc xử lý bằng byte API |
| NL-12 | CSV quoted multiline field | Một record vẫn nguyên vẹn |
| ARG-01 | Không có argument | Count 0 |
| ARG-02 | Empty argument | Có một argument length 0 |
| ARG-03 | Argument chứa space | Một argument |
| ARG-04 | Argument chứa tab | Một argument |
| ARG-05 | Argument chứa LF | Một argument trên POSIX |
| ARG-06 | Wildcard literal | Không glob khi được quote |
| ARG-07 | Leading dash | Không bị parse nhầm option |
| ARG-08 | Backslash/quote | Được child nhận đúng theo parser contract |
| ARG-09 | Unicode | Giữ code points/bytes mong đợi |
| ARG-10 | Nhiều arguments qua wrapper | Count/order/value không đổi |

Đây là **bộ test mẫu**. Không phải mọi format/OS đều cho phép cùng loại input (ví dụ NUL trong argv không hợp lệ); các ca không áp dụng phải được đánh dấu unsupported với lý do, không silently skip.

### 16.1. Fixture text có thể tạo bằng POSIX printf

```sh
printf '' > empty.txt
printf 'A\n' > lf-final.txt
printf 'A' > no-final-newline.txt
printf 'A\n\nB' > blank-line.txt
printf 'A\r\nB\r\n' > crlf.txt
printf ' leading and trailing \n' > spaces.txt
printf 'Tiếng Việt\n' > unicode-utf8.txt
```

Encoding của terminal/source script cần phù hợp để literal tiếng Việt được encode đúng. Trong CI, tốt hơn dùng byte sequence hoặc runtime API với UTF-8 tường minh và kiểm tra checksum.

### 16.2. Tạo một bản fixture cho mỗi negative test

Không chỉnh cùng một file shared giữa các tests chạy song song. Mỗi test nên tạo directory riêng hoặc file tên riêng trong temporary workspace của job; như vậy không có race giữa tests và kết quả có thể tái lập.

## 17. Ví dụ test harness POSIX sh: xác minh records và arguments

Giả định test workspace đã được provision và có hai script do dự án quản lý: `count-records.sh` và `argv-probe.sh`. Đây là minh họa cho **contract test**, không phải lệnh để chạy trên thư mục dữ liệu bất kỳ.

### 17.1. Kiểm tra file có blank line và EOF không delimiter

```sh
#!/bin/sh
set -eu

: "${TEST_ROOT:?TEST_ROOT is required}"
: "${SCRIPT_ROOT:?SCRIPT_ROOT is required}"

fixture="$TEST_ROOT/records.txt"
printf 'A\n\nC' > "$fixture"

actual=$(sh "$SCRIPT_ROOT/count-records.sh" "$fixture")
if [ "$actual" != 3 ]; then
    printf 'FAIL: expected 3 records, got <%s>\n' "$actual" >&2
    exit 1
fi

printf 'PASS: blank line and final unterminated record\n'
```

`count-records.sh` cần dùng vòng đọc xử lý EOF cuối như mục 8.1. Command substitution ở đây phù hợp vì output contract là **một số không có trailing newline quan trọng**; nếu cần kiểm tra số newline cuối của output, hãy đọc bytes thay vì capture vào scalar.

### 17.2. Kiểm tra ranh giới arguments

```sh
set -- 'two words' '' 'line one
line two' '*.csv'

if [ "$#" -ne 4 ]; then
    printf 'FAIL: caller argument count changed\n' >&2
    exit 1
fi

sh "$SCRIPT_ROOT/argv-probe.sh" "$@"
```

Probe phải báo bốn arguments, gồm empty string, newline bên trong argument thứ ba và wildcard literal ở argument thứ tư. Người chấm so bytes/index, không chỉ nhìn các dòng hiển thị.

### 17.3. Kiểm tra wrapper chuyển tiếp nguyên vẹn

```sh
#!/bin/sh
exec sh "$SCRIPT_ROOT/argv-probe.sh" "$@"
```

Wrapper dùng `exec` để thay process shell và `"$@"` để giữ từng argument. Nếu thay bằng `"$*"` hoặc unquoted `$@`, test nên phát hiện thay đổi count/content.

### 17.4. Kiểm tra bytes của file

```sh
printf 'A\nB\r\nC' > "$TEST_ROOT/bytes.txt"
od -An -tx1 "$TEST_ROOT/bytes.txt" > "$TEST_ROOT/bytes.hex"

# Test thật phải so với expected bytes/checksum đã biết.
test -s "$TEST_ROOT/bytes.hex"
```

`test -s` chỉ xác nhận file hex không rỗng, chưa chứng minh bytes đúng. Đây là ví dụ bước thu bằng chứng; test thực phải so nội dung hex/checksum kỳ vọng.

### 17.5. Thu status trước khi chạy lệnh log

```sh
if output=$(sh "$SCRIPT_ROOT/count-records.sh" "$fixture"); then
    :
else
    rc=$?
    printf 'FAIL: count-records exited %s\n' "$rc" >&2
    exit 1
fi
```

Không thêm `| tee` rồi đọc status của `tee` thay cho process chính.

## 18. Test harness PowerShell: phân biệt text, bytes và native argv

### 18.1. Tạo fixture bytes tường minh

```powershell
$fixture = Join-Path $TestRoot 'mixed-newlines.txt'
[byte[]]$bytes = @(
    0x41, 0x0A,
    0x0A,
    0x42, 0x0D, 0x0A,
    0x43
)
[System.IO.File]::WriteAllBytes($fixture, $bytes)

$readBack = [System.IO.File]::ReadAllBytes($fixture)
$hex = [BitConverter]::ToString($readBack).Replace('-', '')
if ($hex -ne '410A0A420D0A43') {
    throw 'Fixture bytes differ from expected value'
}
```

Test xác minh bytes fixture được tạo đúng, không xác minh parser nghiệp vụ.

### 18.2. Đọc text với encoding xác định

```powershell
$text = [System.IO.File]::ReadAllText(
    $fixture,
    [System.Text.Encoding]::UTF8
)
$lineValues = $text -split "\r?\n"
```

Đoạn code decode UTF-8 thành .NET string rồi tách theo CRLF/LF. Cần test empty trailing element và final newline theo contract; không giả định `-split` và POSIX `read` có cùng semantics. Nếu bytes UTF-8 invalid, chọn decoder strict hoặc replacement fallback có chủ đích.

### 18.3. Ghi UTF-8 không BOM

```powershell
$outputPath = Join-Path $TestRoot 'summary.txt'
$utf8NoBom = [System.Text.UTF8Encoding]::new($false, $true)
$outputText = 'allowed=3 denied=1' + [char]10
[System.IO.File]::WriteAllText($outputPath, $outputText, $utf8NoBom)
$outputBytes = [System.IO.File]::ReadAllBytes($outputPath)
```

`UTF8Encoding($false, $true)` chọn không BOM và throw khi encode string có invalid surrogate sequence. `[char]10` tạo LF trên mọi OS; nếu contract cần native newline, dùng `[Environment]::NewLine` và ghi rõ khác biệt.

### 18.4. Kiểm tra native arguments bằng .NET ProcessStartInfo

Với PowerShell 7 và .NET có `ProcessStartInfo.ArgumentList`, có thể thêm từng argument mà không tự ghép command text:

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $probeExecutable
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.ArgumentList.Add('two words')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add(('line one' + [char]10 + 'line two'))

$process = [System.Diagnostics.Process]::Start($psi)
$stdoutTask = $process.StandardOutput.ReadToEndAsync()
$stderrTask = $process.StandardError.ReadToEndAsync()
$process.WaitForExit()
$stdout = $stdoutTask.GetAwaiter().GetResult()
$stderr = $stderrTask.GetAwaiter().GetResult()
$exitCode = $process.ExitCode
```

Đọc stdout/stderr bất đồng bộ giúp tránh deadlock khi một pipe đầy. Ví dụ này phù hợp probe nhỏ; production harness cần timeout, cancellation và dispose process/streams trong `finally`. `ArgumentList` thuộc .NET hiện đại; không copy nguyên mẫu vào Windows PowerShell 5.1/.NET Framework nếu property không có.

### 18.5. Kiểm thử native invocation qua PowerShell

```powershell
$nativeArgs = @(
    'two words'
    ''
    ('line one' + [char]10 + 'line two')
)
& $probeExecutable @nativeArgs
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    throw "Argument probe failed with exit code $exitCode"
}
```

Test này đi qua **PowerShell native argument passing**; test `ProcessStartInfo.ArgumentList` là một đường gọi khác. Nếu sản phẩm hỗ trợ cả hai callers, kiểm tra cả hai.

### 18.6. Kiểm tra PowerShell script exit code riêng

Với script được gọi trong cùng process bằng `& ./script.ps1`, exception handling và `exit` có thể ảnh hưởng luồng điều khiển caller. Nếu contract là process exit code, chạy process PowerShell riêng với `-NoProfile -NonInteractive -File` và thu `Process.ExitCode` hoặc `$LASTEXITCODE` của launcher một cách rõ ràng.

### 18.7. Empty array, empty string và multiline string

```powershell
$values = @('', 'two words', ('first' + [char]10 + 'second'))
if ($values.Count -ne 3) {
    throw 'Expected three values'
}
if ($values[0].Length -ne 0) {
    throw 'First value must be an empty string'
}
```

PowerShell pipeline có thể enumerate collections; khi lưu/return array, dùng `@(...)` hoặc API có semantics rõ để không nhầm một phần tử với scalar. Kiểm tra count và length từng value trước khi gọi native executable.

## 19. Ma trận kiểm thử theo shell, runtime và data boundary

Không cần mọi test chạy trên mọi OS nếu behavior không áp dụng, nhưng phải xác định **ô nào được cam kết** và vì sao.

| Cell | Runtime | Newline tests | Argument tests | Ghi chú |
|---|---|---|---|---|
| POSIX-SH-Linux | dash/ash hoặc sh được pin | LF, CRLF, EOF, blank | spaces, empty, LF, glob | Kiểm tra đúng `/bin/sh` implementation |
| Bash-Linux | Bash version tối thiểu + mới | Như POSIX + mapfile/read | arrays, `"$@"` | Bash-only tests tách riêng |
| macOS-sh | `/bin/sh` của OS | LF/CRLF/UTF-8 | path spaces, wildcard | BSD userland |
| PowerShell-Windows | PS 5.1 và/hoặc 7.x | Raw/lines/encoding | native argv modes | Windows native parser |
| PowerShell-Linux | pwsh version pin | UTF-8, LF, CRLF | native argv | POSIX filesystem/process |
| CMD-Windows | CMD host/version | FOR /F limitations | percent/bang/quote | Chỉ cam kết batch cases rõ |
| WSL | Distro + WSL version | Linux/Windows mount | path conversion | Hai filesystem contexts |
| Container | Image digest + shell/tool versions | bytes inside mount | entrypoint/argv | UID, mounts, read-only policy |

### 19.1. Dimensions cần ghi trong report

- OS release, kernel/runtime version và architecture.
- Shell executable, version, interactive/noninteractive mode.
- Caller: CI step, wrapper script, process API, SSH hay container entrypoint.
- Input encoding/newline bytes và fixture checksum.
- Argument count, order, lengths/encoded values từ probe.
- Locale, working directory, PATH và tool versions liên quan.
- stdout/stderr byte policy và process exit code.
- Test suite revision, timestamp và outcome.

Không ghi toàn bộ environment vào report vì có thể chứa secrets. Chỉ lưu **allowlisted non-sensitive fields**.

### 19.2. Pairwise không thay thế boundary tests

Một ma trận tổ hợp có thể chọn pairwise để giảm số job, nhưng newline trong argument có thể chỉ lỗi khi kết hợp **PowerShell version + Windows executable parser + empty argument**. Bổ sung tổ hợp đã biết nhạy cảm, không chỉ các cặp ngẫu nhiên.

### 19.3. Gating và skip policy

- Required test fail trên cell được hỗ trợ: block release hoặc có exception được review.
- Runner outage: `INCONCLUSIVE`, không phải pass.
- Unsupported input (ví dụ NUL trong argv): test xác minh hệ thống từ chối đúng, không skip âm thầm.
- Flaky test: điều tra và fix; không retry đến khi xanh.
- Evidence phải gắn đúng commit, runner và fixture revision.

## 20. Debugging: truy từ symptom về đúng tầng

| Triệu chứng | Tầng có thể lỗi | Kiểm tra đầu tiên |
|---|---|---|
| Argument count tăng | Shell word splitting/globbing | Probe `argc`, xem quote và `IFS` |
| Argument rỗng biến mất | Wrapper/default expansion | `"$@"`, arrays, caller native parser |
| Argument newline hiển thị thành nhiều dòng | Output rendering | Encode argument bytes theo index |
| Dòng cuối biến mất | EOF handling | `read` loop có nhánh xử lý EOF cuối |
| Blank line biến mất | Reader/parser policy | `FOR /F`, `RemoveEmptyEntries`, split rules |
| CR dính cuối record | CRLF parsing | Kiểm tra bytes `0D 0A` và normalization |
| Newline cuối file bị mất | Command substitution/write API | Trailing newline semantics, byte comparison |
| CSV record bị tách | Parse theo newline thay vì CSV | Dùng parser CSV |
| Unicode sai | Encoding/code page/decoder | Hex bytes, UTF-8 strict decode |
| Pipeline thành công dù tool lỗi | Exit status semantics | Thu status producer riêng |
| Windows nhận quote khác | Native argv parser/version | Probe executable thực |
| Test chỉ fail trong CI | Profile/cwd/PATH/TTY | So environment fingerprint |

### 20.1. Thu thập bằng chứng theo thứ tự

1. Xác minh bytes của input fixture.
2. Xác minh shell và version thực thi.
3. Chạy argv probe để kiểm tra arguments sau parser.
4. Kiểm tra stdin/stdout/stderr tách biệt.
5. Thu process exit code trước khi chạy command khác.
6. Kiểm tra hậu điều kiện và output bytes.

Đừng sửa parser trước khi biết bytes/argv thật là gì. Nếu chỉ nhìn text hiển thị, bạn có thể sửa sai tầng và che lỗi gốc.

## 21. Kiểm thử từ Python và CI: giữ input bytes riêng với arguments

Một test runner ngoài shell có thể giúp tách biệt **file bytes**, **stdin bytes** và **argv list**. Đây là lựa chọn hữu ích khi kiểm thử nhiều shell implementations.

### 21.1. Python `subprocess` với list arguments

```python
from pathlib import Path
import subprocess

input_path = Path("fixtures") / "mixed newlines.txt"
payload = b"A\n\nB\r\nC"

result = subprocess.run(
    ["./bin/record-probe", "--input", str(input_path), ""],
    input=payload,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=False,
    timeout=5,
    check=False,
)

if result.returncode != 0:
    raise RuntimeError(f"probe failed: {result.returncode}")
```

List arguments tách từng giá trị, không ghép command string; `text=False` giữ stdout/stderr dạng bytes, tránh tự decode/newline translation. Ví dụ giả định executable tồn tại, path được phép và runner có fixture. Không dùng input thật.

### 21.2. Không dùng `shell=True` nếu chỉ cần gọi executable

`subprocess.run([...])` mặc định không dùng shell. Khi bật `shell=True`, command có thể qua parser shell của platform và tạo thêm rủi ro quoting/injection. Nếu cần shell syntax, chọn interpreter đã xác định và tách arguments theo contract; không nội suy input vào command text.

### 21.3. Kiểm tra stdout/stderr ở dạng bytes

```python
expected_stdout = b"records=3\n"
if result.stdout != expected_stdout:
    raise AssertionError(f"stdout mismatch: {result.stdout.hex()}")

if result.stderr != b"":
    raise AssertionError("unexpected stderr on success")
```

Hex output hữu ích cho debugging fixture synthetic vì không diễn giải newline như layout. Với dữ liệu thật, không đưa raw bytes vào exception/log; chỉ ghi length, checksum hoặc mã lỗi được phép.

### 21.4. Python text mode có thể normalize newline

`text=True` hoặc `universal_newlines=True` decode bytes thành text và có thể áp dụng newline translation. Điều đó tiện cho test logic văn bản nhưng **không phù hợp** khi contract là byte-for-byte. Với test encoding/newline, dùng bytes; với test semantic text, bật text mode khi đã chọn encoding/errors rõ.

### 21.5. Timeout là một phần của contract

Test cần timeout hữu hạn để không treo khi consumer chờ newline/EOF hoặc producer bị block. Timeout không tự bảo đảm mọi child process đã kết thúc trên mọi OS; kiểm tra process-tree cleanup theo API/runtime nếu workload spawn descendants.

### 21.6. CI phải gọi đúng shell đích

Một CI step chạy Bash nhưng gọi `sh script.sh` là test `sh`; step chạy PowerShell gọi `bash script.sh` không chứng minh PowerShell implementation đúng. Ghi rõ **runner OS**, **step shell**, **target interpreter** và **native executable** trong mỗi job.

### 21.7. Ví dụ ma trận CI khái niệm

```yaml
jobs:
  posix-contract:
    matrix:
      runner: [linux, macos]
      shell: [sh, bash]
    steps:
      - setup synthetic workspace
      - generate byte fixtures
      - invoke target shell explicitly
      - run newline and argv probes
      - compare bytes, counts and exit codes

  windows-contract:
    matrix:
      runner: [windows]
      shell: [powershell, pwsh, cmd]
    steps:
      - setup synthetic workspace
      - generate UTF-8 and CRLF fixtures
      - invoke target interpreter explicitly
      - run native argv probe
      - compare arguments, output and exit codes
```

Đây là **pseudo-workflow**, không phải cú pháp YAML CI hoàn chỉnh. Thay labels bằng runner versions đã được pin, chỉ đưa shells thật sự cam kết hỗ trợ vào matrix và không đánh dấu PASS khi job skip.

### 21.8. Report phải lưu fingerprint nhưng không dump secrets

Report nên chứa OS release, shell/version, architecture, fixture checksum, tool versions liên quan, locale, test revision và outcome. Không lưu toàn bộ environment, command history hoặc raw input vào artifact công khai; chỉ ghi những trường non-sensitive đã allowlist.

## 22. Security và reliability khi test dữ liệu nhiều dòng

### 22.1. Newline có thể thay đổi cách log được diễn giải

Nếu một input field chứa LF, việc in thẳng field vào log có thể giả mạo thêm dòng hoặc che nguồn gốc record. Với logging structured, encode field (JSON escaping, length-prefix hoặc format đã quy định) thay vì ghép chuỗi tự do.

### 22.2. Quoting ngăn splitting, không cấp authorization

`"$path"` giữ một argument, nhưng không chứng minh path được phép đọc. Vẫn cần root/scope, filesystem permissions và validation theo contract. Đừng dùng quoting như cơ chế chống path traversal hay symlink.

### 22.3. Không ghép data thành shell source

Không đưa dữ liệu nhiều dòng hoặc arguments do user cung cấp vào `eval`, PowerShell `Invoke-Expression` hay `cmd /c` command string. Dùng parser dữ liệu và argument arrays. Input chứa newline có thể phá log, command group hoặc tạo lệnh mới nếu bị diễn giải sai tầng.

### 22.4. Giới hạn kích thước và số lượng

Fixture test nên có giới hạn bytes, số records, độ dài mỗi line và số arguments. Trên POSIX, tổng argv+environment chịu giới hạn hệ thống (ví dụ `ARG_MAX`); Windows có giới hạn command line của CreateProcess. Không tạo test vô hạn để tìm giới hạn trên máy chia sẻ; dùng boundary values đã biết và runner cô lập.

### 22.5. Không dùng file tạm cố định cho test chạy song song

Tên như `/tmp/input.txt` có thể bị job khác ghi đè hoặc đọc nhầm. Tạo workspace duy nhất theo job/test, giới hạn quyền, không dùng path do input tùy ý và cleanup theo manifest. Không xóa recursive root nếu chưa xác minh owner/path.

### 22.6. Kiểm tra symlink và race theo threat model

Test single-user có thể kiểm tra từ chối symlink tới fixture khác trong lab. Nó không chứng minh chống attacker có quyền thay parent directory hoặc object giữa check/open. Với service xử lý input không tin cậy, cần filesystem handles/APIs, authorization và sandbox; shell string checks không đủ.

### 22.7. Không để test thất bại làm lộ fixture

Khi assertion fail, in byte hex của **synthetic fixture** hoặc một đoạn đã giới hạn. Với data thật, chỉ ghi length, hash, record index và status theo policy. Đừng in toàn bộ stdin hoặc argv khi chúng có thể chứa credential.

### 22.8. Tách test status khỏi application exit status

Negative test có thể mong ứng dụng trả nonzero; nếu vậy test vẫn PASS. CI phải đánh giá **kết quả so với expected behavior**, không coi mọi nonzero là lỗi test hoặc mọi zero là thành công nghiệp vụ.

## 23. Các anti-pattern thường gặp và cách thay thế

| Anti-pattern | Lỗi có thể xảy ra | Cách phù hợp hơn |
|---|---|---|
| `for x in $list` | Splitting + globbing | Dùng `while read` với format rõ hoặc array |
| `for f in $(find ...)` | Path có space/newline bị tách | NUL-delimited API/tool khi hỗ trợ |
| `tool $value` | Argument boundary mất | `tool "$value"` |
| Wrapper gọi `tool "$*"` | Nhiều args gộp thành một | `tool "$@"` |
| `value=$(cat file)` để giữ bytes | Trailing LF bị loại, NUL không giữ được | File/pipe/byte API |
| `while read line` | Backslash/whitespace thay đổi | `while IFS= read -r line ...` |
| `cat file \| while read` rồi dùng counter ngoài loop | Subshell làm mất cập nhật biến | Redirect file vào loop hoặc dùng runtime phù hợp |
| `wc -l` làm logical record count | Bỏ record cuối không LF | Parser theo contract |
| `Get-Content` rồi so bytes | Đã decode/tách dòng | `ReadAllBytes` |
| `FOR /F` parse CSV tùy ý | Bỏ dòng trống/tách tokens | CSV parser |
| `echo "$value"` để probe | Escape/output khác biệt, newline mơ hồ | `printf` + byte/argv probe |
| `tool ... \| tee ...` rồi lấy status cuối | Producer failure bị che | Thu status producer riêng |
| `cmd /c "$input"` | Data thành command text | Native API + argument list |
| `Set-Content` mặc định cho golden bytes | Encoding/newline defaults đổi | .NET byte/text API tường minh |

### 23.1. Không parse danh sách path bằng command substitution

```sh
# ANTI-PATTERN: filenames có whitespace/newline sẽ bị tách.
for file in $(find "$root" -type f); do
    process "$file"
done
```

Nếu phải duyệt filenames POSIX có thể chứa newline, dùng NUL-delimited interface của utilities hỗ trợ hoặc API filesystem không qua text list. Đừng dùng newline-delimited output rồi hy vọng quote ở vòng lặp sẽ khôi phục boundary đã mất.

### 23.2. Không trim whitespace nếu contract phải giữ nguyên

```sh
# Có thể làm mất whitespace có ý nghĩa:
value=$(printf '%s' "$value" | sed 's/[[:space:]]*$//')
```

Chỉ normalize nếu contract định nghĩa rõ. Trim cuối dòng, xóa CR, bỏ blank records hay collapse spaces đều là **biến đổi dữ liệu** và cần test riêng.

### 23.3. Đừng để test “pass” vì đã loại hết dữ liệu khó

Nếu code tự xóa blank lines, trailing spaces, empty arguments hoặc Unicode trước khi so sánh, test có thể xanh nhưng không còn kiểm tra input thật. Test phải giữ fixture gốc và xác nhận **đúng semantics được yêu cầu**, không làm sạch dữ liệu để che bug.

## 24. Bài tập tình huống có đáp án

### Bài A — Một argument chứa newline có thành hai arguments?

**Tình huống:** Trong POSIX sh:

```sh
value='first line
second line'
probe "$value"
```

**Đáp án:** Không. Quote giữ expansion thành một argument. Nội dung argument có byte LF; terminal có thể hiển thị thành hai dòng. Dùng argv probe kiểm tra count và hex bytes.

### Bài B — Bỏ quote làm thay đổi gì?

**Tình huống:** `value='final report.csv'`; script gọi `tool $value`.

**Đáp án:** Shell có thể tách thành hai words theo IFS; sau đó pathname expansion có thể xử lý wildcard nếu có. Dùng `tool "$value"` để giữ một argument.

### Bài C — `"$@"` khác `"$*"` ở đâu?

**Đáp án:** `"$@"` giữ mỗi positional parameter thành một argument riêng, kể cả empty string. `"$*"` gộp tất cả thành một argument, phân cách bằng ký tự đầu của IFS. Wrapper forward arguments nên dùng `"$@"`.

### Bài D — Vì sao `wc -l` trả 2 cho file có ba records?

**Tình huống:** Bytes là `A LF B LF C EOF`.

**Đáp án:** File có hai byte LF. `wc -l` đếm newline delimiters, không tự đếm record cuối không có LF. Nếu contract coi EOF cuối là một record, parser phải xử lý trường hợp đó.

### Bài E — Vòng `while read` bỏ mất dòng cuối?

**Đáp án:** `read` trả nonzero nếu EOF đến trước delimiter cuối. Mẫu `while IFS= read -r line || [ -n "$line" ]` xử lý phần dữ liệu còn lại. Chỉ áp dụng cho line-oriented text, không phải binary.

### Bài F — Tại sao dùng cả `IFS=` và `-r`?

**Đáp án:** `IFS=` giữ leading/trailing IFS whitespace; `-r` ngăn backslash escape/continuation. Thiếu một trong hai có thể thay đổi nội dung record. Vẫn phải xử lý CRLF theo contract.

### Bài G — `value=$(cat file)` giữ nguyên trailing newline?

**Đáp án:** Không. Command substitution loại bỏ tất cả newline liên tiếp ở cuối output. Nó cũng không phải cách giữ NUL/binary. Dùng file/pipe hoặc API bytes nếu cần fidelity.

### Bài H — File CRLF được đọc bằng POSIX `read` ra gì?

**Đáp án:** `read` tách ở LF; CR trước LF có thể còn ở cuối biến. Nếu contract chấp nhận CRLF, loại đúng một CR ở vị trí đó bằng normalization có chủ đích, không trim mọi whitespace.

### Bài I — Empty file và một dòng trống có giống nhau?

**Đáp án:** Không. Empty file có 0 bytes. Một blank line kết thúc LF có ít nhất một byte `0A`. Record count tùy contract; fixture cần phân biệt hai trường hợp.

### Bài J — CSV quoted field có newline có thể parse bằng `while read`?

**Đáp án:** Không nếu format cho phép newline bên trong quoted field. Một logical CSV record có thể trải qua nhiều physical lines. Dùng CSV parser; line reader không hiểu quoting rules của CSV.

### Bài K — `Get-Content` và `Get-Content -Raw` khác gì?

**Đáp án:** Mặc định `Get-Content` phát nội dung theo line objects; `-Raw` trả một string duy nhất. Cả hai đều đã qua text decoding. Muốn so byte chính xác, dùng `[IO.File]::ReadAllBytes`.

### Bài L — `FOR /F` có giữ blank lines không?

**Đáp án:** Không theo semantics thông thường: `FOR /F` bỏ qua dòng trống và token hóa theo delimiters. Nó không phù hợp để đọc arbitrary text hoặc CSV multiline; dùng parser chuyên dụng.

### Bài M — Tại sao `$(cat file)` không giữ NUL?

**Đáp án:** POSIX shell variables không thể chứa NUL; command substitution cũng loại trailing LF. Binary data phải đi qua file descriptors/byte arrays và công cụ xử lý bytes.

### Bài N — Tên file có newline cần delimiter nào?

**Đáp án:** Newline-delimited list có thể nhập nhằng. Trên Unix, NUL-delimited interfaces như `find -print0`/`xargs -0` được hỗ trợ rộng rãi, nhưng là extension cần xác minh theo implementation. NUL không thể xuất hiện trong filename POSIX.

### Bài O — Empty argument và không có argument có giống nhau?

**Đáp án:** Không. `tool ""` truyền một argument độ dài 0; gọi `tool` không truyền argument nào. Test cần kiểm tra argc và length của từng value.

### Bài P — Vì sao PowerShell 7.3 native argv cần test riêng?

**Đáp án:** PowerShell 7.3 bổ sung native argument passing modes; empty arguments và embedded quotes có thể khác Legacy/Standard/Windows modes và Windows PowerShell 5.1. Dùng executable probe ở phía child, ghi runtime version/mode.

### Bài Q — Có thể dùng `shell=True` để tránh lỗi arguments?

**Đáp án:** Không. Nó thêm một tầng shell parser và có thể tạo splitting/injection. Nếu chỉ gọi executable, dùng list arguments và `shell=False` (mặc định trong Python `subprocess`). Chỉ gọi shell khi thật sự cần syntax shell và đã kiểm soát input.

### Bài R — Vì sao test stdout dưới dạng string có thể bỏ sót lỗi?

**Đáp án:** Text mode có thể decode bytes và normalize newline. Nếu contract là byte-for-byte, dùng bytes, so checksum/hex và chọn encoding rõ. Nếu contract là nội dung semantic, text mode vẫn dùng được nhưng phải xác định decoder.

### Bài S — Pipeline `tool | tee output` trả 0 có chứng minh tool thành công?

**Đáp án:** Không. POSIX sh thường lấy status của stage cuối; `tee` có thể thành công dù producer thất bại. Thu status producer riêng, hoặc dùng semantics `pipefail` của shell khi phù hợp và kiểm tra postcondition.

### Bài T — Thiết kế một test tối thiểu cho newline và argv

**Yêu cầu:** Đưa ra fixture, lời gọi và expected behavior để kiểm tra một file có blank line, final line không LF, cùng một argument có space/newline.

**Đáp án tham khảo:** Tạo file bằng `printf 'A\n\nC'` trong workspace test riêng; theo contract line-oriented có ba records. Dùng vòng `while IFS= read -r line || [ -n "$line" ]` để đếm cả phần cuối. Tạo biến bằng `value=$(printf 'line one\nline two')` rồi gọi argv probe bằng `probe "$value"`; expected argc là 1 cho biến đó, length/hex có LF ở giữa. Kiểm tra exit status và bytes, không chỉ nhìn terminal output.

## 25. Checklist trước khi phát hành test suite

### 25.1. Contract và fixtures

- [ ] Đã định nghĩa encoding, LF/CRLF/CR, blank lines và final newline.
- [ ] Đã phân biệt empty file, empty record và empty argument.
- [ ] Có fixtures bytes chính xác cho newline và Unicode.
- [ ] Có ca NUL/binary và ghi rõ giới hạn shell variables/argv.
- [ ] CSV/JSON/log được parse theo format, không tách dòng tùy tiện.
- [ ] Fixtures được tạo trong workspace riêng, không phụ thuộc file thật.

### 25.2. Arguments và process

- [ ] POSIX wrapper dùng quote và `"$@"` để forward arguments.
- [ ] Bash arrays dùng `"${args[@]}"` khi cần.
- [ ] Có test empty argument, space, tab, newline, wildcard, quote và leading dash.
- [ ] Native argv được kiểm tra bằng executable probe trên đúng OS/runtime.
- [ ] Không ghép data vào `eval`, `Invoke-Expression` hoặc `cmd /c`.
- [ ] Thu stdout/stderr riêng và kiểm tra process exit code.
- [ ] Có timeout, EOF/no-TTY và cancellation tests khi workflow cần.

### 25.3. PowerShell/CMD và portability

- [ ] Phân biệt `Get-Content`, `-Raw` và byte APIs.
- [ ] Encoding khi đọc/ghi PowerShell được chỉ định rõ.
- [ ] Native argument passing mode/version được ghi trong test report.
- [ ] CMD `FOR /F` không được dùng cho arbitrary multiline data.
- [ ] CI step shell được phân biệt với target interpreter.
- [ ] Runner OS, shell version, utility versions và architecture được ghi lại.

### 25.4. Bằng chứng và release

- [ ] Output được so theo bytes hoặc semantics đã định nghĩa.
- [ ] Negative test có expected status; test status không bị nhầm với app status.
- [ ] Không dùng pipeline làm mất status producer.
- [ ] Logs chỉ chứa thông tin được phép; không dump environment/argv nhạy cảm.
- [ ] Skip/inconclusive không bị tính thành pass.
- [ ] Evidence gắn đúng commit, runner và fixture revision.

### 25.5. Năm nguyên tắc cần nhớ

1. **Newline là dữ liệu:** xác định bytes và format trước khi parse.
2. **Arguments là các giá trị riêng:** quote/splat/forward đúng cách, không suy từ cách terminal hiển thị.
3. **Text khác bytes:** khi cần fidelity, đọc/ghi byte arrays hoặc streams.
4. **Shells khác nhau:** POSIX sh, Bash, PowerShell và CMD cần test theo parser thực.
5. **Kiểm tra kết quả thật:** count, byte, argv, stderr, exit code và hậu điều kiện.

**Kết luận:** Kiểm thử dữ liệu có xuống dòng và ranh giới đối số là cách xác nhận chương trình giữ nguyên ý nghĩa dữ liệu khi đi qua shell, process và stream. Một bộ test tốt phải kiểm tra cả **byte-level newline behavior** lẫn **argument-level boundaries**, có fixtures tái lập và chạy trên đúng interpreter/runtime mà sản phẩm cam kết hỗ trợ.

### Tài liệu tham khảo kỹ thuật

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — quoting, expansion, redirection, positional parameters và here-documents.
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html) — word splitting, pathname expansion và quoting.
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html) — `$@`, `$*` và positional parameters.
- [GNU Bash Manual — Bash Builtins](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html) — `read`, `mapfile` và builtins.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parser và native command arguments.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quoting/expansion trong PowerShell.
- [Microsoft Learn — Get-Content](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-content) — line-oriented và raw content reading.
- [Microsoft Learn — Import-Csv](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-csv) — CSV parser trong PowerShell.
- [Microsoft Learn — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist) — truyền từng native argument qua .NET.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html) — argv list, shell invocation, bytes/text, timeout và process status.
- [Python — io](https://docs.python.org/3/library/io.html) — text streams, binary streams và encoding.
- [The Open Group — exec](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html) — giới hạn và semantics của argv/environment strings.
- [GNU Findutils — Unusual Characters in File Names](https://www.gnu.org/software/findutils/manual/html_node/find_html/Unusual-Characters-in-File-Names.html) — xử lý filename chứa newline và NUL-delimited output.
- [GNU Coreutils — wc invocation](https://www.gnu.org/software/coreutils/manual/html_node/wc-invocation.html) — phân biệt line count và newline delimiters.

