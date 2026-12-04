# Điều kiện phiên bản cho cú pháp và cách truyền đối số

## 1. Tại sao cùng một lệnh chạy đúng ở máy này nhưng sai ở máy khác?

Một script được kiểm tra trong Bash 5.x trên Linux có thể dùng mảng kết hợp, toán tử `[[ ... ]]` và `set -o pipefail`. Nhưng nếu được chạy qua `/bin/sh` trên một hệ dùng `dash`, ngay bước parse đầu tiên đã có thể thất bại. Tương tự, dòng PowerShell dùng `&&` có thể hoạt động ở PowerShell 7+ nhưng không phải cú pháp hợp lệ trong Windows PowerShell 5.1. Chưa kể dù lệnh đã parse, **cách đưa đối số tới executable native** có thể thay đổi giữa các phiên bản shell.

Ví dụ một tên tệp gồm khoảng trắng, dấu nháy và đối số rỗng:

```text
Mục đích của caller:
argv[0] = converter
argv[1] = --output
argv[2] = C:\Work Area\Report "final".json
argv[3] = --tag
argv[4] = ""       (một đối số có độ dài 0)
```

Nếu lớp gọi làm mất dấu nháy, tách đối số theo space hoặc loại bỏ `argv[4]`, chương trình con sẽ nhận **một hợp đồng đầu vào khác** dù người viết vẫn thấy cùng một câu lệnh.

Bài **“Điều kiện phiên bản cho cú pháp và cách truyền đối số”** thuộc chương **Tính di động**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Đây là phần nối kiến thức shell, quoting, biến môi trường, PATH, I/O, pipeline và exit code với yêu cầu viết script và ứng dụng gọi chương trình có thể kiểm chứng trên Bash, PowerShell, CMD và các nền tảng triển khai.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tính di động **theo ngôn ngữ shell**, **theo phiên bản** và **theo executable đích**.
2. Nhận biết phần nào là POSIX `sh`, phần nào là Bash extension hoặc PowerShell-specific.
3. Xác định cú pháp chỉ có ở Bash 4+, PowerShell 7+ hoặc cơ chế phiên bản mới hơn.
4. Hiểu vì sao `argv` trên POSIX khác cách Windows chuyển command line thành đối số.
5. Biết giới hạn của quoting, splatting, `Start-Process -ArgumentList` và process APIs.
6. Viết preflight kiểm tra shell/version/feature trước khi tác động vào dữ liệu.
7. Thử những ca khó: path có dấu cách, dấu quote, chuỗi rỗng, dấu `\`, Unicode và tên bắt đầu bằng `-`.
8. Chọn giải pháp hạ cấp tương thích hoặc ghi rõ minimum supported version.

## 3. Bốn loại tương thích cần đánh giá riêng

| Tầng | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| **Shell grammar** | Interpreter có parse cú pháp này không? | `[[ ... ]]` dưới `dash` |
| **Shell version/feature** | Đúng shell nhưng có feature cần thiết không? | Bash 3.x không có associative arrays |
| **Native command ABI/argv** | Argument từ caller tới chương trình đích có giữ nguyên không? | Empty argument biến mất ở legacy mode |
| **Utility/tool behavior** | Binary có hỗ trợ flag và protocol đó không? | GNU `sed -i` khác BSD `sed -i` |

Thêm các yếu tố không nên bỏ qua: OS, encoding, newline, filesystem path grammar, locale và identity. **Tương thích cú pháp không tự đảm bảo hành vi hoặc dữ liệu giống nhau.**

## 4. Cách lập “hợp đồng phiên bản” cho một automation

Trước khi triển khai, mô tả được ít nhất:

```text
Shell:        Bash >= 4.0, hoặc POSIX sh (chọn đúng một contract)
OS:           Linux/macOS/Windows với tập tính năng thực tế
CLI tools:    git, sed, find ... và những options được sử dụng
Runtime:      Python/Node/.NET/PowerShell version tối thiểu
Invocation:   gọi trực tiếp argv hay gọi qua shell?
Inputs:       những trường hợp quoting/encoding phải hỗ trợ
Exit/output:  mã lỗi, stdout/stderr, encoding và timeout
```

Giá trị phiên bản trong bảng chỉ là ví dụ về cách **ghi contract**, không phải yêu cầu chung cho mọi script trong module. Khi biết chính xác features cần dùng, kiểm tra feature/version theo bản chạy thực tế thay vì tin nhãn “Linux”, “Bash” hoặc “PowerShell” là đủ.

## 5. Shell nào thực sự đang chạy?

Trên Unix, đường dẫn `/bin/sh` thường là một interpreter đáp ứng POSIX `sh`; tùy hệ, nó có thể là `dash`, `bash` ở chế độ tương thích hoặc một shell khác. Một file có shebang:

```sh
#!/bin/sh
printf '%s\n' 'hello'
```

không nên dùng Bash-only syntax chỉ vì developer đang gõ lệnh trong Bash. Nếu người gọi chạy file qua `sh script.sh`, tên command `sh` được chọn sẽ parse file, kể cả file có shebang Bash.

**Lệnh chạy quyết định interpreter.** Shebang thường được OS dùng khi file script được thực thi trực tiếp theo cơ chế tương ứng; nó không ép một người dùng chạy `sh file` phải chuyển sang Bash.

## 6. Bash, POSIX sh, PowerShell và CMD là các ngôn ngữ khác nhau

| Khả năng | POSIX `sh` | Bash | PowerShell | CMD/batch |
|---|---|---|---|---|
| Biến shell | `name=value`, `"$name"` | Như sh và mở rộng riêng | `$name`, `$env:NAME` | `set "NAME=value"`, `%NAME%` |
| Điều kiện | `[ ... ]`, `case` | Thêm `[[ ... ]]` | `if (...)` | `if`/`if errorlevel` |
| Array tổng quát | Không có kiểu Bash array | Indexed, associative theo phiên bản | Arrays/objects | Không có native array tương đương |
| Quoting | Single/double quote theo shell | Tương tự sh, thêm feature | Single/double quote, backtick escape | `"..."` với parsing riêng |
| Pipeline | Text/bytes stream | Text/bytes stream, tùy chọn pipefail | Pipeline đối tượng, native boundary text/bytes theo mode | Pipe process text/bytes với quy tắc CMD |
| Mã trạng thái | `$?` số | `$?` số, `PIPESTATUS` riêng | `$?` Boolean; `$LASTEXITCODE` native | `%ERRORLEVEL%` |

**Không dịch tự động cú pháp bằng cách thay một ký tự.** Bash `$?` và PowerShell `$?` cùng tên nhưng không cùng kiểu/ý nghĩa, còn PowerShell pipeline truyền objects nên semantics khác ngay cả khi lệnh hiển thị trông tương tự.

## 7. Tính di động phải bắt đầu từ interpreter đã chọn

Một script ghi:

```sh
#!/bin/sh
if [ -f "./config.json" ]; then
    printf '%s\n' 'config available'
fi
```

dùng cú pháp POSIX sh cơ bản. Ngược lại:

```bash
#!/usr/bin/env bash
if [[ -f "./config.json" ]]; then
    printf '%s\n' 'config available'
fi
```

`[[ ... ]]` là Bash/ksh-style extension, **không phải POSIX sh**. Nếu mục tiêu là môi trường tối giản, POSIX sh có thể hợp lý hơn; nếu cần Bash arrays hoặc option riêng, khai báo Bash một cách thành thật và kiểm tra phiên bản.

**Một bản script hợp lệ cho Bash không nhất thiết hợp lệ cho mọi Bourne-like shell.**

## 8. Vì sao `#!/usr/bin/env bash` vẫn chưa pin phiên bản?

Shebang:

```bash
#!/usr/bin/env bash
```

yêu cầu tìm `bash` theo môi trường/`PATH` mà `env` dùng, **không khóa Bash 4/5**. Một máy macOS có thể cung cấp Bash 3.2 mặc định trong một số cấu hình, dù developer Linux dùng Bash mới hơn. Các bản Bash cài riêng cũng có thể đứng ở PATH khác.

Nếu script yêu cầu Bash 4+ nhưng chỉ ghi shebang này mà không kiểm tra runtime, nó có thể fail ở giữa quá trình. Giải pháp: môi trường triển khai pin interpreter path/version hoặc script preflight trước tác dụng phụ.

## 9. POSIX sh không có Bash arrays

Trong Bash, indexed array giúp giữ ranh giới đối số:

```bash
args=(--input 'My Reports/2026.csv' --tag '')
printf 'arg=<%s>\n' "${args[@]}"
```

Dạng `(...)` và `"${args[@]}"` **không thuộc POSIX sh**. Nếu chỉ hỗ trợ POSIX sh, có thể dùng positional parameters:

```sh
set -- --input 'My Reports/2026.csv' --tag ''
for arg do
    printf 'arg=<%s>\n' "$arg"
done
```

Với POSIX sh, `"$@"` giữ mỗi positional argument thành một đối số riêng, **kể cả chuỗi rỗng**. Đây là kỹ thuật phù hợp khi cần xây argv mà không có arrays, nhưng phải dùng trong function/subshell hoặc quản lý việc thay đổi positional parameters của caller.

## 10. Bash associative arrays yêu cầu Bash 4 trở lên

Ví dụ:

```bash
#!/usr/bin/env bash
# Chỉ chạy khi Bash hỗ trợ associative arrays.
declare -A opts
opts[format]=json
opts[mode]=batch
printf '%s\n' "${opts[format]}"
```

`declare -A` không được hỗ trợ trên Bash 3.2. **Phải phát hiện phiên bản trước khi Bash parse những feature không hợp lệ trong ngữ cảnh sớm**, hoặc tổ chức code sao cho branch fallback không buộc interpreter parse cú pháp không hỗ trợ.

Khi dữ liệu chỉ có vài khóa cố định, POSIX case/variables có thể dễ di động hơn việc yêu cầu associative array. Nếu bài toán thực sự cần map phức tạp, có thể chấp nhận Bash 4+ trong runtime contract hoặc chuyển logic sang ngôn ngữ dữ liệu phù hợp.

## 11. Kiểm tra Bash major version bằng biến nội bộ

Trong một file **được chạy bằng Bash**:

```bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4 or later is required\n' >&2
    exit 2
fi
```

`BASH_VERSINFO` là mảng chỉ đọc của Bash cung cấp thông tin phiên bản. Ví dụ yêu cầu Bash 4+ do tính năng cụ thể, không phải vì mọi script phải dùng Bash mới.

**Không chạy block này trong `/bin/sh` không phải Bash** rồi mong nó tự phát hiện Bash; grammar `(( ... ))` và `BASH_VERSINFO` không portable. Nếu cần kiểm tra interpreter từ một launcher khác, dùng command khởi chạy rõ ràng rồi kiểm tra trong process Bash đó.

## 12. So phiên bản bằng số, không so chuỗi văn bản

Một điều kiện sai về logic:

```text
"5.9" >= "5.10"  (so lexicographic có thể cho kết quả sai)
```

Phiên bản thường gồm major/minor/patch và đôi khi prerelease/build metadata; phải parse theo scheme cụ thể của tool. Với Bash, có thể so mảng `BASH_VERSINFO` theo major trước, minor sau:

```bash
# Kiểm tra Bash >= 4.3:
if (( BASH_VERSINFO[0] < 4 ||
      (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 3) )); then
    printf 'Bash >= 4.3 required\n' >&2
    exit 2
fi
```

Với PowerShell, `$PSVersionTable.PSVersion` là đối tượng version hỗ trợ so sánh theo phiên bản. **Không tự áp một parser giống nhau** cho tool dùng các scheme khác như semantic versioning, ngày phát hành hoặc vendor-specific build strings.

## 13. Capability check có lúc mạnh hơn kiểm tra version

Một tool có thể được backport feature, build với tùy chọn khác hoặc bị wrapper thay hành vi. Khi cần một flag, nên kiểm tra **tính năng thực sự** theo tài liệu:

```bash
# Ví dụ quan sát Bash shell option:
if shopt -q globstar; then
    printf 'globstar is currently enabled\n'
else
    printf 'globstar is off or unavailable\n'
fi
```

Ví dụ trên chỉ cho biết **trạng thái option** qua exit code khi option được nhận diện; nó không tự phân biệt “chưa bật” và “không có”. Chạy một phép thử cô lập với input kiểm soát (khi được phép) hoặc đọc capability/version contract của tool để biết hỗ trợ thật.

**Tránh dùng một test lệnh gây tác dụng phụ** như `rm`, deployment hoặc ghi database chỉ để phát hiện tính năng. Test phải read-only hoặc có vùng thử nghiệm riêng.

## 14. Chuỗi parse → expansion → argv → executable

```mermaid
flowchart LR
    A["Source code/script"] --> B["Parser của đúng shell/version"]
    B --> C["Variable expansion, quoting, globbing"]
    C --> D["Arguments của lời gọi"]
    D --> E["OS process creation ABI"]
    E --> F["Parser/argv bên executable đích"]
    F --> G["Tool option & data processing"]
```

Một script có thể **parse thành công** nhưng sai ở bước tạo argv. Ngược lại, một command có argv hoàn toàn đúng vẫn có thể fail vì tool version không hỗ trợ option.

Khi debug, phải đặt câu hỏi: lỗi ở **syntax**, **word splitting**, **argument escaping**, **native boundary** hay **tool semantics**? Không giải quyết tất cả bằng cách thêm dấu quote ngẫu nhiên.

## 15. POSIX `"$@"` bảo toàn ranh giới đối số

Trong một function POSIX sh, `"$@"` mở rộng từng positional parameter thành một argument riêng. `"$*"` thì khác: khi được quote, nó kết các tham số thành **một** chuỗi theo ký tự phân cách của `IFS`.

```sh
show_args() {
    printf 'argc=%s\n' "$#"
    for item do
        printf 'arg=<%s>\n' "$item"
    done
}
show_args 'one two' '' 'three'
```

Kỳ vọng có ba arguments, trong đó argument thứ hai rỗng. Dùng `show_args "$@"` để chuyển tiếp arguments. Không thay bằng `show_args $*`: dạng không quote có word splitting và pathname expansion, làm mất ranh giới.

## 16. Không quote biến trong Bash/POSIX sh có thể thay argv

Ví dụ:

```sh
file='My Reports/2026.csv'
printf '<%s>\n' "$file"
```

`"$file"` tạo một đối số. Ngược lại, dạng `$file` không quote ở vị trí command argument thông thường có thể trải qua **field splitting** theo `IFS` và globbing, tạo nhiều arguments.

Điểm quan trọng: quoting là một quy tắc của **shell đang parse command**; việc dùng command-line API với argv array không có cùng word-splitting step. Mọi code cần thiết kế ranh giới argument một lần, không tự ý nối lại rồi parse lần hai.

## 17. Empty argument là dữ liệu thực, không phải “không truyền”

So sánh trong POSIX shell:

```sh
set -- '--tag' '' 'tail'
printf 'count=%s\n' "$#"
for arg do printf 'arg=<%s>\n' "$arg"; done
```

Kỳ vọng `count=3` với argument rỗng ở vị trí thứ hai. Chương trình đích có thể phân biệt `--tag ""` với hoàn toàn không có đối số sau `--tag`; điều đó là hợp đồng CLI, không phải chi tiết trang trí.

Trong PowerShell và một số phiên bản native argument passing cũ, việc bảo toàn **empty string argument** từng là nguồn lỗi tương thích quan trọng. Vì vậy test phiên bản phải bao gồm cả độ dài argument, không chỉ giá trị hiển thị.

## 18. Single quotes, double quotes và chuỗi chứa dấu nháy

Trong POSIX-like shells:

```sh
literal='price $5 and "quote"'
printf '%s\n' "$literal"
```

Single quotes bảo vệ chuỗi literal khỏi shell expansion (nhưng không thể chứa một dấu single quote trực tiếp theo cách viết thông thường); double quotes giữ ranh giới một argument nhưng vẫn cho phép một số expansion như `$var`.

Khi input chứa dấu nháy kép hoặc dấu backslash, điều quan trọng là **giá trị chuỗi sau shell parse**. Không “escape cho chắc” nhiều lần: một chuỗi đã escape cho Bash chưa chắc phù hợp CMD, PowerShell hoặc JSON.

## 19. `eval` làm tăng số vòng parse và phá tính di động

Mẫu nguy hiểm:

```sh
# KHÔNG CHẠY với input từ người dùng:
# command_text="converter --input $filename"
# eval "$command_text"
```

`eval` parse lại chuỗi như source code shell, tạo cơ hội word splitting, variable expansion hoặc command substitution ngoài ý muốn. Nó còn phụ thuộc shell grammar, nên khác biệt giữa Bash, POSIX sh và PowerShell càng khó dự đoán.

**Thay thế:** giữ filename và các values trong arguments riêng; trên POSIX shell dùng positional parameters, trên Bash dùng array, trong Python/Node/.NET dùng argument list API. Không coi `eval` là công cụ chuyển quote giữa các shell.

## 20. Bash array và `"$@"` giúp xây argv động

Trong Bash, nếu cần thêm options có điều kiện:

```bash
#!/usr/bin/env bash
args=(--format json)
if [[ -n "${CONFIG_FILE-}" ]]; then
    args+=(--config "$CONFIG_FILE")
fi
args+=(--tag '')

for arg in "${args[@]}"; do
    printf 'arg=<%s>\n' "$arg"
done
# Khi tool đã được kiểm chứng:
# /path/to/converter "${args[@]}"
```

Mẫu này hỗ trợ Bash indexed arrays, không phải POSIX sh. Một phần tử array là **một argument**, kể cả chứa spaces hoặc rỗng. Không dùng `"${args[*]}"` như tương đương: dạng ấy kết các phần tử thành một chuỗi khi quote.

**Không bao giờ dựa vào `printf` làm bằng chứng mọi native executable nhận ranh giới hệt như vậy trên Windows**: còn có tầng Windows command-line serialization/parser.

## 21. Bash 3.2, 4.x và 5.x: ví dụ khác biệt feature

| Feature | Điều kiện tương thích | Ghi chú |
|---|---|---|
| Indexed arrays | Có trong Bash 3.2 | Không phải POSIX sh |
| Associative arrays, `declare -A` | Bash 4+ | Không có ở Bash 3.2 |
| `mapfile`/`readarray` | Bash 4+ | Có thể thay bằng `while IFS= read -r` |
| `globstar` option | Bash 4+ | Phải bật `shopt -s globstar` nếu dùng |
| `wait -n` | Bash 4.3+ | Kiểm tra khi dùng chờ job bất kỳ |
| `wait -p` | Các Bash mới hơn, phổ biến từ Bash 5.1 | Không dành cho script yêu cầu Bash 3 |
| `[[ ... ]]` | Bash extension | Không chạy trong POSIX `sh` |
| `PIPESTATUS` | Bash-specific | Không portable sang dash |

Bảng dùng để **chọn minimum requirement**, không mô tả mọi bug fix/patch release của từng vendor. Khi hỗ trợ nhiều OS, việc phân phối một bản Bash mới hơn có thể đơn giản hơn cố viết fallback phức tạp, nhưng cần bảo đảm interpreter thực được gọi.

## 22. POSIX sh không chuẩn hóa `pipefail`

Trong Bash:

```bash
set -o pipefail
producer | consumer
status=$?
printf 'pipeline status=%s\n' "$status"
```

`pipefail` có trong Bash và một số shells khác, nhưng **không phải yêu cầu chung của POSIX sh truyền thống**. Một script `#!/bin/sh` chạy dưới `dash` có thể báo lỗi ngay khi dùng `set -o pipefail`. Đừng bật option này trong một script tuyên bố tương thích mọi POSIX sh.

Nếu cần kiểm soát status của **từng** stage trong POSIX sh, có thể chạy các commands riêng có file trung gian an toàn hoặc quản lý pipeline/processes bằng một runtime hỗ trợ; không mặc định `$?` là status của mọi stage.

## 23. Bash `PIPESTATUS` dễ bị ghi đè bởi lệnh tiếp theo

Ngay sau một pipeline trong Bash, `PIPESTATUS` chứa status từng phần tử. Nếu gọi một lệnh khác trước khi chụp, mảng này có thể thay đổi.

```bash
# Cấu trúc mô tả, không tự chạy producer tùy ý:
# producer | consumer
# codes=( "${PIPESTATUS[@]}" )
# printf 'statuses: %s\n' "${codes[*]}"
```

Trong PowerShell, `$?` và `$LASTEXITCODE` là mô hình trạng thái khác; không có một `PIPESTATUS` tương đương hoàn toàn cho mọi stage native/object pipeline. Mã thoát còn chịu ảnh hưởng shell version, cách xử lý native commands và các command nối tiếp.

Đừng biến toàn bộ kết quả pipeline thành “thành công” chỉ bằng việc stage cuối in được dữ liệu.

## 24. Bash globbing và `nullglob` phụ thuộc option, không chỉ phiên bản

Ví dụ:

```bash
files=( ./*.txt )
for file in "${files[@]}"; do
    printf '%s\n' "$file"
done
```

Nếu không có file match, Bash mặc định có thể giữ nguyên literal pattern `./*.txt`. Bật `nullglob` có thể khiến pattern không khớp biến mất; bật `failglob` có thể báo lỗi.

Cả **shell option state** và version đều là dependencies của script. Nếu cần hành vi ổn định, đặt option trong scope hẹp và thiết kế xử lý no-match rõ ràng; không kế thừa ngầm từ interactive shell startup.

Trong POSIX sh, không có associative arrays hay `shopt` nên cần dùng giải pháp portable hoặc khai báo yêu cầu Bash.

## 25. Regex `=~` trong Bash không tương đương với `-match` PowerShell

Trong Bash:

```bash
value='report-2026'
if [[ "$value" =~ ^report-[0-9]+$ ]]; then
    printf 'matched\n'
fi
```

`=~` và cách quote biểu thức regex là cú pháp Bash, với chi tiết thay đổi theo phiên bản Bash từ rất sớm. Trong PowerShell, `-match` dùng .NET regular expression và đặt kết quả trong `$Matches` cho một số ngữ cảnh, có semantics khác.

Không copy một regex/escape rule từ Bash sang PowerShell rồi tin rằng ranh giới, backslash và quoting giống nhau. Test regex với input hợp lệ/không hợp lệ và trên phiên bản thực.

## 26. GNU/BSD `sed -i`: cùng tool name nhưng khác contract

Các phiên bản `sed` không hoàn toàn giống nhau ở cú pháp in-place edit. Ví dụ **chỉ minh họa, không chạy với file thật**:

```text
GNU sed:  sed -i 's/old/new/g' file.txt
BSD sed:  sed -i '' 's/old/new/g' file.txt
```

Việc truyền argument rỗng `''` có ý nghĩa trên một số `sed` BSD cho extension backup. Đây là lý do **bảo toàn empty argument** quan trọng trong shell lẫn process API.

Không chọn cú pháp chỉ từ nhãn Linux/macOS; kiểm tra `sed` implementation/version được phân phối. Với thay đổi file quan trọng, có thể chọn transform ra file mới trong vùng staging rồi validate/publish an toàn.

## 27. Các flags CLI không có cam kết portable phổ quát

| Công cụ | Tùy chọn dễ phụ thuộc implementation | Cách tiếp cận |
|---|---|---|
| `grep` | `-P` (PCRE) | Kiểm tra hỗ trợ hoặc dùng biểu thức portable |
| `sed` | `-i` format | Chọn cú pháp GNU/BSD phù hợp |
| `date` | `-d` và cách parse ngày | Dùng runtime date API hoặc branch theo tool |
| `find` | `-print0` ở nhiều implementations nhưng không thuộc POSIX cổ điển | Capability check nếu dùng dữ liệu tên file arbitrary |
| `xargs` | `-0` không có trong POSIX cổ điển | Ghép với `-print0` khi cả hai hỗ trợ |
| `readlink` | `-f` khác/thiếu trên nhiều BSD | Dùng `realpath` khi được hỗ trợ hoặc API đúng OS |
| `stat` | `-c` GNU vs `-f` BSD | Chọn implementation hoặc API filesystem |
| `cp` | `-a` không nhất thiết có cùng semantics | Cân nhắc `-pR` theo contract |

Có tool name giống nhau **không có nghĩa output, locale, status hay optional flags giống nhau**. Với chương trình triển khai đa nền tảng, nên pin toolchain hoặc tránh các flags không cần thiết.

## 28. `find ... -exec ... {} +` có thể thay một số pipeline kém an toàn

Đối với tên file có space/newline, không nên dựa vào output dòng của `find` rồi word-split:

```sh
# Mô hình minh họa; không tự sửa/xóa file:
# find . -type f -exec some-tool -- {} +
```

POSIX `find` hỗ trợ dạng `-exec utility_name [argument...] {} +` trên những triển khai theo tiêu chuẩn phù hợp, giúp truyền filename thành arguments mà không parse qua newline-separated text. Tuy nhiên mỗi tool đích có thể cần `--` hoặc có giới hạn options riêng.

Đây là một hướng để giảm phụ thuộc vào `find -print0`/`xargs -0` khi cần độ di động. Vẫn phải thiết kế xử lý paths bắt đầu bằng `-` và kiểm tra behavior của command đích.

## 29. Windows PowerShell 5.1 và PowerShell 7+ không phải cùng một runtime

**Windows PowerShell 5.1** là nhánh đi kèm Windows trong nhiều môi trường và dựa trên .NET Framework. **PowerShell 7+** là nhánh hiện đại, đa nền tảng, dựa trên .NET mới hơn.

Hai nhánh cùng dùng nhiều cú pháp, cmdlets và automatic variables, nhưng khác nhau ở:

- Một số **toán tử/cú pháp** mới chỉ có từ PowerShell 7.
- Cách truyền native arguments, đặc biệt từ PowerShell 7.3 trở đi.
- Default text encoding và handling native stdout/stderr trong các tình huống.
- Availability/behavior của cmdlets, parameters và modules.
- OS filesystems, path grammar, provider behavior và installed CLI tools.

Không lấy kết quả chạy trong PowerShell 7 trên macOS làm bằng chứng một script hoạt động giống hệt trong Windows PowerShell 5.1.

## 30. Kiểm tra PowerShell version bằng `$PSVersionTable`

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
```

`PSVersion` là đối tượng version, không phải một chuỗi text tùy tiện. `PSEdition` thường cho biết Core hoặc Desktop; `Platform` có thể không có sẵn theo cách giống nhau trên mọi phiên bản, vì vậy script hỗ trợ 5.1 nên kiểm tra availability nếu sử dụng field này.

Ví dụ preflight tương thích cú pháp cơ bản:

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'This script requires PowerShell 7 or later.'
}
```

**Lưu ý:** check này chỉ giúp nếu toàn bộ file đang chạy **đã parse được** bằng PowerShell cũ. Nếu cùng file chứa syntax 7-only ở chỗ khác, parser 5.1 có thể lỗi trước khi thực thi điều kiện trên.

## 31. Toán tử `&&` và `||` của PowerShell có điều kiện phiên bản

Trong PowerShell 7+, pipeline chain operators cho phép:

```powershell
# Chỉ chạy trong PowerShell 7+, minh họa không cần thay file:
Write-Output 'first' && Write-Output 'second'
```

Đây **không** là cú pháp hợp lệ của Windows PowerShell 5.1. Ngoài ra, chúng dựa trên semantics thành công/thất bại của PowerShell pipeline, không phải thay thế hoàn toàn cho shell `sh` và `set -e`.

Trong script cần hỗ trợ 5.1, dùng `if` tương thích:

```powershell
Write-Output 'first'
if ($?) {
    Write-Output 'second'
}
```

Phải đánh giá lệnh thực có thể trả nonzero native exit hoặc PowerShell non-terminating error như thế nào; đừng coi ví dụ `Write-Output` là kiểm tra đáng tin cho mọi executable.

## 32. `??`, `?.` và toán tử ba ngôi là cú pháp PowerShell 7+

Một số tính năng mới từ PowerShell 7:

- `$value ?? 'fallback'` cho giá trị fallback khi vế trái null.
- Null-conditional member access như `$obj?.Property` trong cú pháp phù hợp.
- Ternary `condition ? whenTrue : whenFalse`.

Những cú pháp này **không parse trong Windows PowerShell 5.1**. Đừng áp một operator Bash hoặc JavaScript vào PowerShell rồi cho rằng cú pháp/precedence tương tự.

Một fallback 5.1-compatible thường dùng `if`:

```powershell
if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

Đặc biệt, **null** không giống **chuỗi rỗng** và cũng không giống Boolean `$false`. Một script muốn “fallback nếu rỗng” phải nói rõ quy tắc của nó.

## 33. Parse-time compatibility: guard ở đầu file không luôn cứu được script

Giả sử một file có:

```powershell
# Ý tưởng SAI nếu phải chạy file này bằng PowerShell 5.1:
# if ($PSVersionTable.PSVersion.Major -lt 7) { exit 2 }
# Write-Output 'A' && Write-Output 'B'  # Parser 5.1 vẫn thấy cú pháp lạ
```

PowerShell thường parse script block/file trước khi thực thi, nên một lỗi cú pháp trong phần “không bao giờ chạy” vẫn có thể ngăn code guard được thực hiện.

Giải pháp có hai hướng:

1. **Pin shell tại launcher:** gọi `pwsh` 7+ rõ ràng, không gọi `powershell.exe` 5.1.
2. Dùng một **bootstrap script viết bằng cú pháp chung 5.1**, kiểm tra version rồi mới nạp file khác chứa syntax 7+.

Ví dụ bootstrap khái niệm:

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'PowerShell 7+ required to run the main script.'
}
$main = Join-Path $PSScriptRoot 'main-ps7.ps1'
& $main @args
```

Không cần tạo file đó trong bài lab; mục đích là hiểu **thời điểm parse** khi thiết kế fallback.

## 34. `$PSNativeCommandArgumentPassing` từ PowerShell 7.3+

PowerShell 7.3 đưa cơ chế native argument passing mới với biến cấu hình `$PSNativeCommandArgumentPassing`. Các chế độ quen thuộc:

| Chế độ | Ý nghĩa khái quát | Điểm cần chú ý |
|---|---|---|
| `Legacy` | Hành vi truyền native arguments kiểu cũ | Có thể làm mất empty args/embedded quotes trong một số tình huống |
| `Standard` | Hành vi truyền arguments mới, bảo toàn nhiều trường hợp hơn | Vẫn phụ thuộc parser executable đích |
| `Windows` | Hành vi mới với tương thích cho một số loại Windows commands/scripts | Có thể fallback Legacy với executable/extension cụ thể |

PowerShell 7.3+ thường dùng `Windows` làm default trên Windows và `Standard` trên hệ khác. **Không giả rằng cùng một cấu hình có ở Windows PowerShell 5.1 hoặc PowerShell 7.0**; trước khi đọc/đổi biến, phải kiểm tra version.

Không thay đổi mode global của máy/phiên người khác để “chữa” một lệnh chưa hiểu. Nếu cần chọn mode, đặt trong scope job đã được kiểm soát và ghi nhận giá trị của chính process thực.

## 35. Native argument passing mới sửa gì, và không sửa gì?

Hành vi mới của PowerShell 7.3+ hướng tới việc bảo toàn:

- **Đối số rỗng** khi caller cố tình truyền `''`.
- **Dấu nháy kép embedded** như một phần dữ liệu argument.
- Ranh giới argument trong những ca trước đây bị legacy serialization làm sai.

Nhưng nó **không bảo đảm** một ứng dụng Windows có custom command-line parser hiểu mọi chuỗi giống nhau. Nó cũng không đổi định dạng data truyền qua stdin, không thay cách CLI tự parse options và không biến một path Windows thành POSIX path.

Một ca quan trọng: chương trình `cmd.exe` hoặc tập tin `.bat/.cmd` có thể đi qua cơ chế tương thích/Legacy trên Windows mode, bởi chúng có parsing rules riêng. Vì vậy **test native executable thật**, đừng chỉ test một PowerShell function.

## 36. Splatting trong PowerShell giữ một danh sách values ở cấp shell

```powershell
$cliArgs = @('--output', 'C:\Work Area\report.json',
             '--tag', '', '--label', 'say "hello"')

foreach ($arg in $cliArgs) {
    Write-Output "argument=<$arg>"
}

# Chỉ chạy nếu executable thật đã được xác minh:
# & $tool @cliArgs
```

`@cliArgs` splat array vào một invocation, tránh tự ghép một string chứa khoảng trắng. Tuy nhiên ở **native boundary** trên Windows, phiên bản PowerShell và mode của `$PSNativeCommandArgumentPassing` có thể ảnh hưởng cách values được serialize.

Đối với PowerShell 5.1, không tự khẳng định `@cliArgs` bảo toàn empty string/embedded quotes giống PowerShell 7.3+ Standard. Việc dùng array là thiết kế hợp lý, nhưng cần **test argv phía đích**.

## 37. `Start-Process -ArgumentList` không phải một argv-array API hoàn hảo

`Start-Process` nhận `-ArgumentList` ở dạng chuỗi hoặc mảng chuỗi, nhưng tài liệu của cmdlet mô tả việc **ghép mảng thành một command-line string** trong nhiều trường hợp. Vì vậy:

```powershell
# Cấu trúc minh họa:
# Start-Process -FilePath $tool -ArgumentList @('--name', 'A B') -Wait
```

không nên được coi là bằng chứng hai arguments gốc được bảo toàn ở mọi phiên bản/runtime, nhất là với empty strings hoặc quotes.

Nếu cần ranh giới chính xác, dùng `System.Diagnostics.ProcessStartInfo`/`ArgumentList` khi runtime hỗ trợ và `UseShellExecute=false`, hoặc một API invocation đã được kiểm chứng. Với Windows PowerShell 5.1/.NET Framework cũ, `ArgumentList` chưa có trên `ProcessStartInfo` theo cách tương tự .NET hiện đại, nên vẫn phải xử lý `Arguments` string bằng đúng quy tắc target API hoặc nâng runtime.

## 38. `--%` (stop-parsing token) có phạm vi hạn chế

PowerShell trên Windows cung cấp cơ chế stop-parsing token `--%` trong những ngữ cảnh native invocation nhất định. Nó yêu cầu PowerShell không diễn giải phần command line phía sau theo một số quy tắc bình thường.

```powershell
# Ví dụ ý tưởng với một native Windows executable đã tin cậy:
# some.exe --% /literal:value "A B"
```

Nhưng `--%` **không phải một giao thức argv portable**:

- Có giới hạn OS và ngữ cảnh PowerShell.
- Phần đằng sau không còn hoạt động như biểu thức PowerShell thông thường.
- Windows-style environment expansion và dấu kết thúc dòng vẫn có các quy tắc riêng.
- Không giải quyết custom parsing của executable.
- Không thay thế safe API khi arguments lấy từ dữ liệu chưa tin cậy.

Đừng dùng `--%` để tránh hiểu đúng native quoting; nó có thể làm một script chạy được trên Windows nhưng thất bại ngay khi chuyển sang PowerShell trên Unix.

## 39. `--` kết thúc options của executable, không phải escape chung

Nhiều chương trình Unix chấp nhận `--` để đánh dấu hết command options:

```sh
# Nếu tool hỗ trợ:
# some-tool -- '-leading-dash.txt'
```

PowerShell cmdlets có cơ chế parsing riêng và một số hỗ trợ `-LiteralPath` để ngăn wildcard expansion. CMD/Windows CLIs lại có thể dùng `/option`.

**Không nhầm `--` với `--%`**: một cái thường được executable đích xử lý như end-of-options, cái kia liên quan PowerShell parser ở những ngữ cảnh hạn chế. Không có bảo đảm mọi tool đều hỗ trợ `--`.

## 40. Native stdout/stderr và status cần xét version PowerShell

Trong PowerShell:

- `$?` phản ánh trạng thái thành công theo PowerShell của thao tác gần nhất.
- `$LASTEXITCODE` giữ numeric exit code của native executable hoặc một số script invocations.
- Chính sách biến nonzero exit thành error records có thể khác theo PowerShell version và cấu hình `$PSNativeCommandUseErrorActionPreference` ở những phiên bản hỗ trợ.
- Encoding của dữ liệu pipeline vào native command và cách decode output cũng khác giữa Windows PowerShell 5.1 và các bản PowerShell 7+.

Một workflow nên kiểm tra status ngay sau native invocation và **ghi rõ PowerShell version/argument mode** trong môi trường test. Không dùng `$?` như bản sao hoàn toàn của `$LASTEXITCODE`, và không coi stderr có text là lỗi nghiệp vụ nếu tool trả 0.

## 41. Text pipeline của PowerShell có thể thay bytes được gửi cho native tool

PowerShell pipeline là pipeline đối tượng; ở ranh giới native, các objects có thể được chuyển thành dòng văn bản. Quy tắc encoding/định dạng chịu ảnh hưởng phiên bản và `$OutputEncoding`.

```powershell
# Nếu có tool tương thích ở PATH:
# @('alpha', 'beta') | native-tool
```

Đừng suy native tool nhận đúng hai buffers bytes `alpha`/`beta` không kèm newline. Nếu protocol yêu cầu binary hoặc chính xác từng byte, dùng stream/process API truyền bytes với encoding rõ, hoặc input file nhị phân.

**Version gate cho argument passing không đồng nghĩa version gate cho stdin conversion.** Đây là hai lớp khác nhau cần thử độc lập.

## 42. Windows PowerShell 5.1 và PowerShell 7+ có khác biệt default encoding

Trong những thiết lập phổ biến:

- Windows PowerShell 5.1 có nhiều default encoding phụ thuộc cmdlet/Windows code page, không đồng nhất UTF-8.
- PowerShell 7+ thường dùng UTF-8 không BOM cho nhiều thao tác text.
- Dữ liệu `Set-Content`, `Out-File` hoặc pipeline native có thể xuất ra bytes khác nếu không xác định encoding.

Với automation chuyển JSON/CSV/config hoặc stdin text, nên **khai báo encoding theo từng API và kiểm thử bytes**. Không sửa lỗi tràn encoding bằng cách thay argument quoting: hai vấn đề khác nhau.

## 43. Module/cmdlet availability khác cú pháp shell

Một command có thể parse hợp lệ nhưng không tồn tại ở host hiện tại:

```powershell
Get-Command ForEach-Object
Get-Command Get-FileHash -ErrorAction SilentlyContinue
```

`Get-Command` chỉ xác nhận command hiện có theo session, không tự chứng minh **parameter** nào được hỗ trợ. Một số cmdlets thay đổi parameters theo PowerShell edition, OS hoặc module version.

Nếu cần `ForEach-Object -Parallel`, phải yêu cầu phiên bản PowerShell hỗ trợ (PowerShell 7+) và kiểm tra cả runtime/module environment. Không suy `ForEach-Object` tồn tại là `-Parallel` chắc chắn tồn tại.

## 44. PowerShell preflight phiên bản và feature trước thao tác thật

Ví dụ script chỉ dùng syntax chung trong phần kiểm tra:

```powershell
$version = $PSVersionTable.PSVersion
if ($version.Major -lt 7) {
    throw "PowerShell 7+ required; current version: $version"
}
if (-not (Get-Command 'Get-FileHash' -ErrorAction SilentlyContinue)) {
    throw 'Required cmdlet Get-FileHash is unavailable.'
}
Write-Output 'Basic runtime preflight passed.'
```

Nếu script chính cần cú pháp chỉ có ở 7+, hãy đảm bảo nó **không bị parser cũ parse trước khi preflight** (chẳng hạn tổ chức bootstrap riêng hoặc gọi `pwsh` rõ từ launcher).

Đối với native argument passing, preflight còn phải kiểm tra mode thực tế và một **probe read-only** ở phía process đích khi yêu cầu bảo toàn chuỗi rỗng/quotes cực kỳ chính xác.

## 45. CMD/batch có một parser khác Bash và PowerShell

Trong CMD trên Windows, variable expansion với `%NAME%`, dấu `^`, dấu ngoặc, pipe, dấu `&` và double quotes có rules riêng. Ví dụ:

```bat
@echo off
setlocal DisableDelayedExpansion
set "FILE=C:\Work Area\report.csv"
echo "%FILE%"
endlocal
```

Đây là batch syntax, không phải mã PowerShell hoặc Bash. CMD không có cơ chế single quotes bảo vệ literal như POSIX shell; `'hello world'` thường chỉ là text chứa hai dấu nháy đơn chứ không có tác dụng nhóm arguments.

**Không chuyển script Bash sang CMD bằng cách đổi `$VAR` thành `%VAR%`** rồi giữ nguyên quotes/globbing. Phải viết lại theo parser và semantics của môi trường đích.

## 46. CMD: expansion ở parse-time của block ngoặc

Một mẫu dễ sai:

```bat
@echo off
setlocal DisableDelayedExpansion
set "MODE=before"
(
    set "MODE=after"
    echo Inside block: %MODE%
)
echo After block: %MODE%
endlocal
```

Trong CMD, nhiều biến `%MODE%` được mở rộng khi parser **đọc cả block**, nên dòng `echo Inside block` có thể in `before` dù `set MODE=after` đã xuất hiện ở trước về mặt thứ tự text.

Có thể bật delayed expansion dùng `!MODE!`, nhưng điều đó lại ảnh hưởng các giá trị chứa dấu `!`. Với filename tùy ý, không bật delayed expansion theo phản xạ; thiết kế xử lý input theo đúng phân đoạn parse hoặc dùng runtime API bảo toàn arguments.

## 47. CMD: `%*` không phải argv object có kiểu

Trong batch, `%1`, `%2` và `%*` liên quan arguments của script, còn `%~1` thường bỏ cặp double quotes bao ngoài argument thứ nhất theo CMD modifier.

```bat
@echo off
setlocal DisableDelayedExpansion
echo First raw argument: %1
echo First without outer quotes: %~1
echo All arguments as command text: %*
endlocal
```

Các lệnh `echo` trên **chỉ phù hợp làm minh họa với arguments được kiểm soát**: khi có metacharacters như `&`/`|` hoặc percent, việc dùng argument untrusted vào dòng command có thể gây thêm parse hoặc hành vi ngoài ý muốn.

Đừng lấy `%*` làm một JSON array rồi truyền qua shell khác; CMD command text và một mảng argv do process API cung cấp có ranh giới khác nhau.

## 48. CMD: `CALL` và `cmd /c` làm tăng lớp parse

Khi một automation chạy:

```text
PowerShell → cmd.exe /c → batch file → native executable
```

có thể có nhiều vòng expansion/quoting. `CALL` trong batch còn liên quan một lượt phân tích/expansion bổ sung trong các ngữ cảnh. Dấu `%`, `!`, `^`, `"` hoặc `&` có thể bị xử lý khác qua mỗi tầng.

Nếu mục tiêu chỉ là gọi một native executable, **đừng tự thêm `cmd /c`** chỉ để giải quyết đường dẫn có dấu cách. Hãy gọi binary trực tiếp bằng API argument list của parent khi có.

Nếu mục tiêu thực sự là chạy batch hoặc CMD built-in, phải ghi rõ **đã chủ đích dùng CMD syntax** và có chiến lược escaping/validation phù hợp với source dữ liệu.

## 49. Windows tạo process: command-line string không phải argv vector POSIX

Trên hệ POSIX, cơ chế như `execve` nhận một **mảng arguments** tách biệt. Trên Windows, API `CreateProcessW` truyền một command-line string tới process đích; phần mềm đích/runtime thường diễn giải chuỗi đó thành các arguments.

```text
POSIX:
caller argv[] → execve → child argv[]

Windows:
caller values → serialize command line → CreateProcessW
                                   → target parser/runtime → argv-like values
```

Các runtime Windows C/C++, `CommandLineToArgvW` và những ứng dụng có custom parser **không buộc phải dùng một bộ quy tắc trích dẫn giống hệt nhau**. Do đó có thể bảo toàn arguments trong API caller mà vẫn gặp khác biệt ở parser của executable đích.

Khi cần bảo toàn quote, trailing backslash hoặc empty argument, **thử argv ở chương trình đích thực tế** trên Windows, không chỉ nhìn dòng command được log.

## 50. Dấu backslash trước double quote trên Windows dễ gây lỗi

Trong nhiều quy tắc Windows CRT argument parsing, số lượng backslashes đứng trước dấu `"` có ý nghĩa đặc biệt: một số sequences biểu diễn dấu quote literal, số khác kết thúc phần quoted. Dấu `\` ở cuối một argument được đặt trong quotes cũng là ca dễ sai.

Không áp một phép thay thế `" → \\"` đơn giản cho mọi executable. Tốt hơn:

- Dùng process API có trách nhiệm serialize argv theo contract được tài liệu hóa.
- Tránh tự dựng command line string khi executable nhận args array.
- Nếu vẫn phải dùng `Arguments` string trên runtime cũ, kiểm tra escaping rules tương ứng **với parser của tool đích**.
- Viết tests cho `C:\Work Area\`, `say "hello"`, string rỗng và dấu `\` liên tiếp.

**Độ đúng của quoting phải được đo bằng values child nhận**, không phải bằng việc command line “nhìn cân dấu nháy”.

## 51. Python `subprocess.run([...], shell=False)` tránh thêm một shell parser

```python
import subprocess
import sys

payloads = ['one two', '', 'say "hello"', "C:\\Work Area\\"]
child = (
    "import sys, json; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

result = subprocess.run(
    [sys.executable, "-c", child, *payloads],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=True,
)
print(result.stdout.strip())
```

Bài tạo **một Python child** dùng cùng interpreter `sys.executable`, không truy cập mạng/file. Với công cụ Python chuẩn, kỳ vọng child báo đủ bốn đối số theo đúng thứ tự, kể cả argument rỗng.

Trên POSIX, `subprocess` truyền argv array qua cơ chế OS; trên Windows, Python vẫn phải serialize command line theo cách tương thích với runtime đích. Test dùng **Python child** không tự chứng minh mọi executable Windows khác dùng cùng parser.

## 52. Python `shell=True` có thêm lớp cú pháp và rủi ro

Trong Python, khi `shell=True`, command thường được giao cho shell phù hợp nền tảng; thay đổi:

- Cách quotes, expansion, wildcard và redirection được diễn giải.
- Cách exit status phản ánh lệnh con và shell.
- Cách tìm executable/builtins.
- Bề mặt command injection nếu chèn input chưa tin cậy.

```python
# KHÔNG xây chuỗi lệnh từ user input:
# subprocess.run("converter --path " + filename, shell=True)
```

Nếu không cần các tính năng shell, ưu tiên `shell=False` với args list. Nếu buộc chạy pipeline/redirect, dùng một script cố định đã kiểm soát và cung cấp dữ liệu theo arguments/stdin/environment đã được xác minh; không coi `shlex.quote` là bộ escape chung cho CMD/PowerShell.

## 53. `shlex.split` của Python không parse Windows command line đúng mọi trường hợp

`shlex` mô phỏng quy tắc kiểu POSIX shell ở những chế độ thích hợp. Nó **không phải** Windows CRT command-line parser và không được dùng để chứng minh cách Windows app chia `argv`.

```python
import shlex
print(shlex.split("tool --name 'A B'"))
```

Đây là bài phân tích một string cố định theo POSIX-like syntax, không chạy tool. Nếu input đến từ người dùng, **đừng parse string rồi tái tạo command một cách mù quáng**; giao diện tốt hơn là một array JSON/list có các phần tử riêng biệt, hoặc flags/fields có kiểu.

Ở mỗi hệ, shell quotes không nhất thiết còn là dữ liệu argument sau parse. Khi cần in debug, dùng `repr`/JSON để thấy chuỗi rỗng và quotes literal.

## 54. Node.js `spawn` và `execFile` khác `exec` ở ranh giới shell

Trong Node.js:

- `spawn(file, args, {shell: false})` gọi một process với args list, không yêu cầu thêm shell parser cho input.
- `execFile(file, args, ...)` cũng được thiết kế để gọi executable trực tiếp và thường buffer kết quả theo API.
- `exec(command, ...)` dùng shell để chạy command string.

```javascript
const { spawn } = require("node:child_process");
const args = ["-e", "console.log(JSON.stringify(process.argv.slice(1)))",
              "one two", "", 'say "hello"'];
const child = spawn(process.execPath, args, {
  shell: false,
  stdio: ["ignore", "pipe", "pipe"],
});
child.stdout.setEncoding("utf8");
child.stdout.on("data", s => process.stdout.write(s));
child.stderr.on("data", s => process.stderr.write(s));
child.on("error", e => console.error("spawn error:", e.message));
```

Ví dụ dùng Node interpreter được trỏ bằng `process.execPath`. Nó thể hiện ý tưởng **dùng list thay vì ghép chuỗi**; phiên bản Node và OS vẫn ảnh hưởng chi tiết process invocation và handling paths.

## 55. Windows `.bat/.cmd` không phải native executable thông thường

Trên Windows, một file `.bat` hoặc `.cmd` thường cần **CMD** làm interpreter. Một số process APIs không thể gọi trực tiếp batch file theo cách gọi `.exe`; wrapper có thể tự chọn CMD, và quoting/escaping khi đó thay đổi.

Với Node `spawn`/`execFile` và Python `subprocess` trên Windows, cần xác định **API/runtime/version** hỗ trợ chạy batch như thế nào trước khi triển khai. Đặc biệt, input chưa tin cậy đưa vào batch arguments có thể chịu parsing của `cmd.exe` dù application caller không muốn thêm shell.

**Không dùng `shell: true` hoặc `cmd /c` như “bản vá” mà không kiểm soát arguments và metacharacters**. Nếu có thể, dùng executable/programmatic API thay batch wrapper.

## 56. Node.js `windowsVerbatimArguments` là chế độ đặc biệt, không phải lối tắt an toàn

Node.js có tùy chọn `windowsVerbatimArguments` trong một số process invocation APIs: nó có thể yêu cầu Node **không thực hiện một số bước quote/escape arguments** trước khi giao cho Windows.

Đây là công cụ phục vụ các ca parser đặc thù, **không có nghĩa mọi arguments sẽ được bảo toàn tốt hơn**. Khi tự chịu trách nhiệm dựng command line, caller còn dễ tạo lỗi với quote/backslash/empty arguments.

Nếu không có yêu cầu đã được kiểm chứng về executable đích, để runtime xử lý với args array bình thường. Luôn test với chính binary đích và Windows version/Node version được hỗ trợ.

## 57. .NET `ProcessStartInfo.ArgumentList` và `Arguments`

Trong .NET hiện đại, `ProcessStartInfo.ArgumentList` cho phép thêm arguments dưới dạng list; `ProcessStartInfo.Arguments` là một chuỗi cần tuân parser/quoting rules khi dùng.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo {
    FileName = "example-tool",
    UseShellExecute = false,
    RedirectStandardOutput = true
};
info.ArgumentList.Add("--name");
info.ArgumentList.Add("one two");
info.ArgumentList.Add("--tag");
info.ArgumentList.Add("");
// Minh họa cấu hình; không khởi chạy executable giả định.
```

`ArgumentList` không có cùng availability trên tất cả .NET Framework cũ, đặc biệt môi trường Windows PowerShell 5.1. **Kiểm tra API của đúng runtime**; không tự trộn `Arguments` và `ArgumentList` vào một invocation.

Ngay cả khi dùng list, native program Windows đích vẫn có thể dùng custom parser, nên cần tests end-to-end.

## 58. Java `ProcessBuilder` sử dụng argument list trong code

```java
import java.util.List;

public class InvocationExample {
    public static void main(String[] args) throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "example-tool", "--name", "one two", "--tag", ""
        );
        List<String> command = builder.command();
        System.out.println(command);
        // Không gọi builder.start() trong ví dụ.
    }
}
```

API này giữ arguments tách biệt ở cấp Java, nhưng process đích/OS vẫn có behavior riêng. Trong ứng dụng thật, cần kiểm soát executable location, `directory()`, environment, redirect stdin/stdout/stderr và exit status.

Không dùng `String.join(" ", args)` rồi truyền thành command cho shell như tương đương an toàn của argument list.

## 59. Go `exec.Command` phân biệt file và args

```go
package main

import (
    "fmt"
    "os/exec"
)

func main() {
    cmd := exec.Command("example-tool", "--name", "one two", "--tag", "")
    fmt.Printf("args=%q\n", cmd.Args)
    // Chỉ quan sát cấu trúc, không cmd.Run().
}
```

`exec.Command(name, arg...)` xây một invocation, không tự yêu cầu shell parse chuỗi command. Trên Windows, process creation vẫn chịu OS/target parser semantics. Một số CLI thực cần option syntax/empty argument khác, nên test chương trình thật.

Khi cần dùng cwd riêng cho child, Go có `cmd.Dir`; environment có `cmd.Env`. Không copy toàn bộ environment chứa secrets sang child không tin cậy chỉ vì args đã được tách đúng.

## 60. Rust `std::process::Command` truyền arguments có cấu trúc

```rust
use std::process::Command;

fn main() {
    let mut command = Command::new("example-tool");
    command.arg("--name")
        .arg("one two")
        .arg("--tag")
        .arg("");
    println!("{command:?}");
    // Không spawn() vì executable trong ví dụ chỉ là placeholder.
}
```

Rust `Command` có các phương thức `arg`, `args`, `current_dir`, `env` và `stdin/stdout/stderr` theo API. Việc sử dụng builder API giúp giảm một lớp shell parsing so với tự ghép `sh -c`.

Nhưng **không có API nào tự xác nhận tool version, option support, file permission hoặc custom command-line parser**. Tính di động vẫn cần test end-to-end.

## 61. Remote SSH thêm một vòng shell parse độc lập

Một lệnh từ máy local qua SSH có thể đi qua:

```mermaid
flowchart TD
    A["Local Bash/PowerShell/CMD"] --> B["ssh client args"]
    B --> C["Remote command string"]
    C --> D["Remote shell grammar/version"]
    D --> E["Remote executable argv parser"]
    E --> F["Tool option/data semantics"]
```

Local quote giữ được một argument **ở local shell** chưa có nghĩa remote shell nhận đúng cùng một argument. Những ký tự `$`, `"`, `'`, `\` và dấu cách có thể được xử lý lần nữa.

Với path remote lấy từ input chưa tin cậy, không nối trực tiếp vào `ssh host "tool $path"`. Dùng SFTP/remote API với tham số path, hoặc một protocol truyền dữ liệu qua stdin có framing và validation được thiết kế rõ. Chỉ dùng remote shell command có quoting được kiểm chứng cho **đúng remote shell**, không tự suy từ shell local.

## 62. `$HOME` local khác `$HOME` trên remote

Xét từ Bash ở máy local (minh họa, không kết nối):

```bash
# Local mở rộng $HOME trước khi gửi command:
# ssh example-host "printf 'home=%s\n' '$HOME'"

# Local giữ $HOME để remote sh/Bash mở rộng:
# ssh example-host 'printf "home=%s\n" "$HOME"'
```

Hai dòng chỉ khác quotes bên local nhưng có thể dùng **hai giá trị HOME khác nhau**. Nếu remote server dùng PowerShell hoặc CMD làm default shell, cú pháp và interpolation có thể thay đổi tiếp.

Đừng coi `ssh` là chức năng “chạy đúng argv array trên remote” khi client/runtime đang gửi một command string. Một remote executable có thể nhận sai đối số rỗng hoặc quote ngay cả khi local process API dùng args list tốt.

## 63. WSL gọi Windows executable có thể cần path conversion riêng

Trong WSL Bash, một Windows file có thể có path WSL `/mnt/c/Work/Report.csv`, nhưng Windows executable đích có thể yêu cầu dạng `C:\Work\Report.csv`.

```bash
# Minh họa khi wslpath được cung cấp trong distro:
# win_file="$(wslpath -w '/mnt/c/Work/Report.csv')"
# windows-tool.exe --input "$win_file"
```

**`wslpath` là adapter cú pháp theo WSL mapping**, không phải một phần của Bash quoting. Một Linux CLI chạy trong chính WSL lại thường muốn path `/mnt/c/...`, không phải Windows form.

Vì vậy phải biết **executable nào đang nhận argv**, không chỉ shell nào thực thi command. Quoting và mapping cùng quan trọng nhưng giải quyết hai bài toán khác nhau.

## 64. Git Bash/MSYS2 có thể tự sửa path-like arguments

Khi Bash trong MSYS2/Git Bash gọi một executable Windows native, một lớp runtime có thể tự đổi các arguments trông giống Unix path thành Windows path. Điều này có thể vô tình đổi dữ liệu:

```text
Caller intended literal argument:  /API/v1/records
Native target could receive a path-like converted form
```

Hành vi phụ thuộc runtime, executable và configuration. Một số môi trường cung cấp `MSYS2_ARG_CONV_EXCL` hoặc `MSYS_NO_PATHCONV` với semantics riêng để điều chỉnh conversion.

**Không tắt conversion toàn cục nếu chưa xác định đúng lý do**, vì những lệnh khác trong script có thể đang dựa vào nó. Nên kiểm tra **argv ở Windows executable đích** với dữ liệu có slash/colon.

## 65. Docker/Kubernetes exec-form khác shell-form

Đối chiếu cấu trúc Dockerfile:

```dockerfile
# Exec form: arguments là các phần tử JSON.
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "batch", "--tag", ""]

# Shell form là dạng khác; chỉ để minh họa, không đặt cả hai cùng ý nghĩa:
# CMD /app/worker --mode batch
```

Exec form giúp tránh shell parse command string không cần thiết và làm rõ ranh giới args. Trong Kubernetes, `command` và `args` cũng thường được khai báo là danh sách strings đưa tới container process; không mặc định chạy qua `/bin/sh -c`.

Nếu developer cố tình viết `command: ["/bin/sh", "-c", "..."]`, shell parser và version **lại trở thành dependency**. Một image có `/bin/sh` là BusyBox `ash` không nên chạy cú pháp Bash arrays.

## 66. CI “shell: bash” chưa bảo đảm cùng Bash version

Một CI workflow có thể chỉ định:

```yaml
# Trích đoạn job/step minh họa, không phải deployment hoàn chỉnh:
- name: Print shell version
  shell: bash
  run: |
    printf 'Bash version: %s\n' "$BASH_VERSION"
    printf 'Path to bash: '
    command -v bash
```

Label `bash` xác định interpreter family, không pin interpreter build/version và không đảm bảo toàn bộ Unix tools là GNU. MacOS runner có thể có Bash 3.2 trong một số thiết lập; Linux image có thể cài Bash 5.x hoặc toolchain khác.

Trong môi trường đòi tính tái lập, dùng runner image/container và package versions đã kiểm soát, sau đó kiểm tra các features bắt buộc. Không suy version từ tên OS distribution.

## 67. Phân biệt runner shell với command trong container

CI có thể chạy một bước shell trên **host runner**, rồi gọi `docker run` chạy binary trong container. Đây là hai môi trường:

| Thành phần | Host runner | Container |
|---|---|---|
| Shell | Bash/PowerShell theo runner | Shell trong image, có thể vắng |
| Cwd | Workspace của job | `WORKDIR` hoặc runtime override |
| Executable | Toolchain host | Filesystem image |
| PATH | Runner environment | Container environment |
| Arguments | Được host shell parse trước | Được container process nhận sau runtime |
| Config/files | Runner workspace | Chỉ những gì image/mount cung cấp |

Nếu command đã được host Bash quote thành một argument, Docker CLI có thể chuyển nó vào process container; nhưng nếu bạn thêm `sh -c` trong container, lại có một vòng parser. Không lấy success của host `bash --version` làm bằng chứng container cũng có Bash đó.

## 68. OS, shell, runtime và CLI là bốn version numbers độc lập

Ví dụ một job Windows:

```text
OS:               Windows build/version
Parent shell:     PowerShell 7.4
Target executable: example-cli 3.x
Target runtime:   .NET or native C runtime
```

Đổi PowerShell version có thể đổi native argument passing; đổi example-cli version có thể đổi options/parser; đổi OS có thể đổi PATH/path permissions; đổi runtime đích có thể đổi việc tách command line.

Một câu “đã chạy trên Windows” là chưa đủ để mô tả tính di động. Hãy ghi version/feature ở **tầng có vai trò quyết định hành vi**.

## 69. Độ dài command line và kích thước arguments cũng có giới hạn

Ngay cả khi quoting đúng, một command rất dài có thể lỗi vì giới hạn OS/runtime, ví dụ POSIX `E2BIG` khi argv/environment vượt giới hạn hệ thống, hoặc giới hạn command-line length của Windows/process launcher.

Đừng đưa hàng megabyte JSON qua một đối số CLI chỉ vì argument list API hỗ trợ strings. Nếu tool hỗ trợ, dùng **stdin**, file input do job sở hữu, socket/protocol hoặc API truyền dữ liệu đúng mục đích.

Bảo đảm process gửi input xong rồi đóng stdin đúng thời điểm nếu chương trình con đọc tới EOF; đó là phần hợp đồng I/O, **độc lập với việc shell version hỗ trợ cú pháp argv**.

## 70. Empty argv khác với stdin rỗng và không có option

Ví dụ ba trường hợp:

```text
A: tool --tag ""        (một đối số rỗng đứng sau --tag)
B: tool --tag           (thiếu giá trị sau --tag)
C: tool                 (không dùng --tag)
```

Chương trình CLI có thể coi A là giá trị hợp lệ, B là lỗi và C là default. Ngược lại, `stdin` rỗng/EOF là một kênh khác hoàn toàn.

Version compatibility test phải kiểm tra **argument count, argument values và thứ tự**, không chỉ exit status. Một executable có thể trả 0 ngay cả khi tự bỏ qua đối số không hợp lệ; phải xác minh output/behavior theo contract.

## 71. Quoting đúng không thay option parsing của tool

Cùng một path `-archive.txt` có thể bị CLI xem là option nếu không đánh dấu hết options hoặc đặt path theo cú pháp được tool chấp nhận:

```sh
# Chỉ minh họa khi tool hỗ trợ:
# cat -- '-archive.txt'
```

Trên Windows, một số CLI dùng `/option`, PowerShell cmdlets có `-LiteralPath` và Git có parser options riêng. Version tool mới có thể thêm hoặc thay option.

**Tách chuỗi filename thành một argument không tự làm parser bên executable hiểu đó là filename.** Phải dùng hợp đồng option/path của đúng tool đích.

## 72. Tạo compatibility matrix bằng các tình huống quan sát được

Một bảng để định nghĩa test trước khi deploy:

| Nhóm ca | Ví dụ | Kết quả cần xác minh |
|---|---|---|
| Spaces | `"A B"` | Đúng một đối số |
| Empty | `""` | Một đối số độ dài 0 vẫn tồn tại |
| Double quote | `say "hello"` | Hai dấu quote là dữ liệu literal |
| Trailing backslash | `C:\Work Area\` | Không mất `\` cuối |
| Unicode | `Báo cáo mùa hè` | Giữ đúng ký tự/bytes theo encoding |
| Leading dash | `-result.txt` | Tool hiểu filename theo contract |
| Wildcard | `[final]*.csv` | Không vô tình glob khi cần literal |
| Newline | chuỗi chứa LF | Không tự tách thành nhiều arguments |
| Multiple shells | local → SSH remote | Không bị parser thứ hai thay đổi |
| Version | PS 5.1, 7.2, 7.3+ | Mode và compatibility được ghi nhận |
| Utility | GNU/BSD `sed` | Option semantics được kiểm chứng |
| Failure | Exit code khác 0 | Error được propagate đúng |

Mục tiêu là **biến “đáng lẽ phải chạy” thành các kết quả có thể đo**. Với các tool có tác dụng phụ, dùng bản giả lập/echo argv hoặc vùng thử nghiệm riêng, không probe trực tiếp bằng deployment thật.

## 73. Thực hành A — POSIX shell giữ đối số rỗng và dấu cách

Trong `sh` hoặc Bash:

```sh
set -- 'one two' '' 'say "hello"'
printf 'argc=%s\n' "$#"
for arg do
    printf 'arg=<%s>\n' "$arg"
done
```

**Kỳ vọng:** `argc=3` và ba dòng tương ứng, trong đó dòng thứ hai in `arg=<>`. Không tạo file, không gọi lệnh mạng.

Giải thích tại sao `"$@"` giữ được ba phần tử nhưng `"$*"` không thay thế được khi chuyển argv cho một command khác. Nếu script thật cần bảo toàn một filename có newline, có nên parse output `printf '%s\n'` để dựng lại argv không? **Không**, vì newline có thể là dữ liệu trong filename.

## 74. Thực hành B — tìm Bash version hiện tại mà không thay môi trường

Trong Bash:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Major: %s\n' "${BASH_VERSINFO[0]}"
printf 'Minor: %s\n' "${BASH_VERSINFO[1]}"
```

Quan sát khác biệt giữa Bash 3.2 và Bash 4+/5+ nếu bạn có sẵn nhiều môi trường. Không cần cài bản mới để làm bài.

**Câu hỏi:** nếu script dùng associative arrays, version tối thiểu thường cần là bao nhiêu? Bash 4+. Vì sao chỉ ghi `#!/usr/bin/env bash` chưa đủ? Vì nó không tự chỉ rõ major version.

## 75. Thực hành C — kiểm tra một feature Bash qua preflight

```bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] >= 4 )); then
    printf 'Associative-array feature is available in this Bash family\n'
else
    printf 'Associative arrays are not supported here\n'
fi
```

Bài chỉ kiểm tra version và in thông báo, không thay file/system. Trong hệ có vendor backport hoặc bản vá đặc biệt, **khả năng thực** còn phụ thuộc interpreter; đây là version gate thực dụng theo feature Bash tiêu chuẩn.

Không chèn lệnh dùng feature mới **trước** preflight nếu shell cũ có thể gặp lỗi parse/runtime.

## 76. Thực hành D — PowerShell version và mode native argument passing

Trong PowerShell:

```powershell
Write-Output "PowerShell version: $($PSVersionTable.PSVersion)"
Write-Output "Edition: $($PSVersionTable.PSEdition)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Argument mode: $PSNativeCommandArgumentPassing"
}
else {
    Write-Output 'New native argument mode unavailable on this version.'
}
```

Không gán giá trị mới cho `$PSNativeCommandArgumentPassing`. Trên Windows PowerShell 5.1, nhánh cũ sẽ được dùng; trên PowerShell 7.3+ có thể đọc mode thực của phiên.

**Nhiệm vụ:** nếu một bug chỉ xảy ra khi gọi `.cmd` ở Windows mode, vì sao cần ghi thêm **loại target executable** chứ không chỉ PS version? Vì mode có thể áp dụng cơ chế tương thích khác cho một số loại executable/script.

## 77. Thực hành E — phát hiện sự khác biệt parse-time PowerShell

Xem hai phiên bản chương trình (không cần chạy phiên bản không hỗ trợ):

```powershell
# Cú pháp tương thích Windows PowerShell 5.1:
Write-Output 'first'
if ($?) {
    Write-Output 'second'
}
```

```powershell
# Chỉ dùng trong PowerShell 7+:
Write-Output 'first' && Write-Output 'second'
```

Vì sao không thể chỉ bọc đoạn `&&` trong `if ($PSVersionTable.PSVersion.Major -ge 7)` bên trong cùng một file rồi tuyên bố toàn file parse được trên 5.1? Vì **parser 5.1 có thể từ chối syntax trước khi chạy điều kiện**.

Giải pháp: viết hoàn toàn theo syntax tương thích, hoặc pin `pwsh` 7+ tại launcher/bootstrap.

## 78. Thực hành F — Python child báo lại đúng arguments

Chạy bằng Python 3 trong môi trường học tập có Python:

```python
import json
import subprocess
import sys

values = ["A B", "", 'say "hello"', "Báo cáo", "C:\\Work Area\\"]
program = (
    "import sys,json;"
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

result = subprocess.run(
    [sys.executable, "-c", program, *values],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=True,
)

received = json.loads(result.stdout)
assert received == values
print("argv round-trip: PASS; argc =", len(received))
```

Bài chỉ chạy một child của chính Python interpreter và đối chiếu danh sách strings, không sửa file. Test có cả khoảng trắng, đối số rỗng, nháy kép, Unicode và backslash cuối.

**Giới hạn:** PASS cho Python child không bảo đảm một executable Windows legacy dùng custom parser nhận giống như vậy. Khi test ứng dụng thật, thay child bằng một **argv-dump tool được kiểm soát** có cùng native parsing assumptions hoặc test trực tiếp target.

## 79. Thực hành G — PowerShell quan sát danh sách trước khi gọi native tool

```powershell
$items = @('A B', '', 'say "hello"', 'Báo cáo')
Write-Output "Count: $($items.Count)"

for ($i = 0; $i -lt $items.Count; $i++) {
    Write-Output "arg[$i] length=$($items[$i].Length) value=<$($items[$i])>"
}
```

Đây chỉ là **danh sách trong PowerShell**, nên các phiên bản thường đều giữ đủ phần tử. Nó chưa có native boundary và **không thể chứng minh** PowerShell 5.1 hay 7.3+ gửi cùng arguments tới một `.exe`.

Nhiệm vụ: nêu thêm bước test để có bằng chứng về native boundary. Trả lời: gọi một **native executable read-only báo lại argv** và so result theo version/mode, không chỉ in biến trong PowerShell.

## 80. Thực hành H — CMD parse-time trong batch file

Nếu đang học CMD/batch trên Windows, ví dụ **chỉ in biến**:

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO=before"
(
  set "DEMO=after"
  echo Inside block = %DEMO%
)
echo Outside block = %DEMO%
endlocal
```

Trong các block của CMD, dấu `%VAR%` có thể được expand ở thời điểm parse cả block nên output “Inside” có thể vẫn là `before`. Nhánh cuối ngoài block thường in `after`.

Đừng nghĩ thêm quote vào `%DEMO%` sẽ tự sửa parse-time expansion; đây là cơ chế parser. Bật delayed expansion sẽ thay behavior, nhưng còn ảnh hưởng đến giá trị chứa `!`.

## 81. Thực hành I — phân loại lỗi theo tầng

Xét năm câu sau:

| Tình huống | Lỗi thuộc tầng nào trước tiên? |
|---|---|
| `[[ ... ]]` gây lỗi trong `dash` | Shell grammar/interpreter |
| Bash 3.2 báo không có `declare -A` | Feature/version |
| PowerShell 5.1 gọi native tool và mất `''` argument | Native argument passing |
| `sed -i ''` khác hành vi trên GNU/BSD | Tool option semantics |
| Python `subprocess.run` truyền đúng args nhưng tool không hiểu `--json` | Target CLI feature/version |

Giải thích vì sao **một nhãn “not portable” là chưa đủ** cho debug: mỗi nguyên nhân đòi giải pháp khác (đổi interpreter, yêu cầu minimum version, dùng API/mode, đổi option hoặc nâng công cụ).

## 82. Thực hành J — tạo một compatibility contract cho project mẫu

Hãy sửa mô tả thiếu thông tin:

```text
"Chạy bằng shell trên mọi máy, cần Python và sed."
```

thành một contract có thể xác minh, chẳng hạn:

```yaml
example_job:
  interpreter: /bin/sh
  required_syntax: POSIX-compatible shell constructs
  python:
    version: ">=3.10"
    argv_api: subprocess.run with shell=false and list arguments
  sed:
    required_features: "POSIX subset only"
  input_contract:
    supports_empty_argument: true
    supports_unicode_filename: true
    uses_shell_eval: false
  verification:
    - print actual interpreter/tool versions
    - use controlled argv round-trip test
    - test output status and encoding
```

Đây là **mẫu khai báo**, không tạo ra YAML thật và không tự pin executable. Trong dự án thực, chọn đúng minimum version theo source code và dependency lockfile của bạn.

Tự hỏi: ai bảo đảm `/bin/sh` trên runner đúng POSIX contract? Những flags `sed` nào được dùng thực tế? Input có bao giờ được đưa qua CMD/PowerShell/SSH thêm một parser nữa không? Đó là những điều cần bổ sung trước triển khai.

## 83. Tình huống 1 — Bash script chạy trên Linux nhưng lỗi ở macOS

Một script được viết trên CI Linux có Bash mới dùng:

```bash
declare -A mapping
mapping[prod]='production'
printf '%s\n' "${mapping[prod]}"
```

Trên Bash 3.2, `declare -A` không hỗ trợ. Lỗi thuộc **feature/version**, không phải vì quote. Hãy xác định interpreter bằng `BASH_VERSION`, ghi minimum Bash 4+, hoặc viết lại logic với cơ chế tương thích. Đặt version preflight trước tác dụng phụ và kiểm thử trên máy đích.

Nếu launcher thực sự gọi `sh script.sh`, nâng Bash trên máy **không tự giải quyết**: `sh` vẫn parse file. Đây là lỗi tầng interpreter riêng với version.

## 84. Tình huống 2 — PowerShell 5.1 làm mất đối số rỗng

Một CLI phân biệt `--tag ""` với không truyền tag. Caller PowerShell xây:

```powershell
$argsForTool = @('--tag', '')
# & $tool @argsForTool
```

Trong Windows PowerShell 5.1, native argument passing legacy có thể mất argument rỗng. PowerShell 7.3+ có các chế độ mới, nhưng Windows mode có trường hợp compatibility cho batch/CMD.

Cách xác minh là dùng **native executable test** báo lại `argc` và từng argument, rồi so trên 5.1/7.3+ cùng mode thực. Không dùng `$argsForTool.Count` như bằng chứng qua native boundary. Nếu đích là `.cmd`, phải kiểm tra CMD parsing riêng.

## 85. Tình huống 3 — dùng `&&` khiến script PowerShell 5.1 lỗi parse

Developer trên PowerShell 7 viết:

```powershell
# Chỉ hợp lệ trên PowerShell 7+:
# & $tool '--validate' && Write-Output 'PASS'
```

PowerShell 5.1 có thể báo parse error **trước khi** thực thi một guard version đặt đầu file nếu cùng file vẫn chứa cú pháp 7-only.

Hai lựa chọn đúng: viết trong tập cú pháp tương thích 5.1 (dùng `if`/`try`/`catch` và explicit status) **hoặc** pin `pwsh` 7+ tại launcher/bootstrap trước khi parse file mới.

Không dùng `Invoke-Expression` với source từ input chưa tin cậy để lách parser.

## 86. Tình huống 4 — `sed -i` khác giữa GNU và BSD

Một job trên GNU/Linux dùng `sed -i` sửa config; khi chuyển sang BSD/macOS, option yêu cầu cú pháp khác. Đây là lỗi **utility implementation**, không nhất thiết Bash version.

Giải pháp: pin một `sed` implementation, branch theo feature/OS có test an toàn hoặc dùng runtime xử lý file trong vùng staging rồi validate/replace theo policy. Việc thêm `bash -c` không biến BSD `sed` thành GNU `sed`.

Không thử trực tiếp trên file production khi chưa kiểm chứng version, backup và các flags có tác dụng phụ.

## 87. Tình huống 5 — SSH remote phân tách path dù local quoting đúng

Caller local có path `My Reports/2026.csv`, giữ nó thành một argument của `ssh`, nhưng SSH chuyển remote command thành **chuỗi** được remote shell parse thêm lần nữa. Path có thể bị chia thành hai arguments hoặc dấu quote bị hiểu sai.

Hãy phân biệt: (1) local shell/parser, (2) giao thức tạo remote command string và remote shell, (3) native program parser ở remote. Với filename chưa tin cậy, ưu tiên SFTP API hoặc protocol qua stdin/remote API rõ ràng. Nếu bắt buộc dùng remote shell, phải escape đúng cho shell thực và test cả quotes, spaces, newline, Unicode.

Một cách escape của Bash không tự áp dụng cho CMD hoặc PowerShell remote.

## 88. Ma trận chẩn đoán tính di động của cú pháp và đối số

| Triệu chứng | Tầng nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `[[: not found` | POSIX `sh` không hiểu Bash syntax | Chọn Bash hoặc dùng POSIX `[` |
| `declare: -A: invalid option` | Bash chưa hỗ trợ associative arrays | Yêu cầu Bash 4+ |
| `mapfile: command not found` | Bash cũ không có built-in | Bash 4+ hoặc vòng `read` |
| `wait -n` không được nhận | Feature/version Bash | Kiểm tra minimum version |
| `set -o pipefail` lỗi | Shell option không hỗ trợ | Tránh trong POSIX sh cổ điển |
| `sh script.sh` và `./script.sh` khác | Interpreter do cách gọi quyết định | Kiểm tra launcher/shebang |
| Bash glob không match như dự kiến | `nullglob`/`failglob` và file layout | Xác lập option scope |
| Regex Bash khác PowerShell | Engine/quoting khác | Test từng shell |
| `sed -i` fail trên macOS | GNU/BSD option semantics | Pin tool hoặc dùng cú pháp đúng |
| `grep -P` fail | `grep` không hỗ trợ PCRE flag | Feature probe/fallback |
| `date -d` không có | GNU-specific option | Dùng API/cách parse portable |
| `stat -c` fail | GNU/BSD khác option | Kiểm tra `stat` implementation |
| Tool có trên PATH nhưng output khác | Binary/version/shadowing khác | Xác minh path và version |
| Bash array bị tách words | Quên quotes khi expand | Dùng `"${args[@]}"` |
| Bash mất argument rỗng | Dùng `$*`/word splitting | Dùng `"$@"` hoặc arrays |
| Filename `-name` bị coi là option | Target CLI option parser | `--` nếu tool hỗ trợ |
| CMD in giá trị cũ trong block | `%VAR%` parse-time expansion | Thiết kế lại block |
| CMD path chứa `!` hỏng | Delayed expansion bật | Scope/parse input phù hợp |
| CMD `CALL` làm text đổi | Extra parse phase | Tránh lồng CMD không cần |
| PowerShell 5.1 lỗi với `&&` | Cú pháp 7+ | Bootstrap hoặc `if` |
| Version guard PS vẫn parse fail | File chứa syntax không hỗ trợ | Split bootstrap/main |
| PS 5.1 làm mất `''` argument | Legacy native serialization | Test target và upgrade/API |
| PS Windows mode khác khi gọi `.cmd` | Compatibility parsing | Xem target type/mode |
| `$PSNativeCommandArgumentPassing` trống | Phiên bản trước 7.3 hoặc mode khác | Gate version trước khi đọc |
| `--%` không portable sang Unix | Stop-parsing token phạm vi Windows | Dùng argument API thay |
| `Start-Process -ArgumentList` gộp args | Không phải exact argv API | `ProcessStartInfo.ArgumentList` khi có |
| `$?` khác ý nghĩa Bash | PowerShell Boolean status | Dùng đúng status native |
| `$LASTEXITCODE` là giá trị cũ | Không chụp ngay sau native command | Capture tức thời |
| PS pipeline đổi bytes input | Object-to-text conversion/encoding | Bytes API/encoding rõ |
| PowerShell text file có BOM lạ | Cmdlet/version default encoding | Chỉ định encoding |
| Python `shell=True` chia lại words | Shell parser bổ sung | `shell=False` + args list |
| Python `shlex` không parse đúng Windows | POSIX tokenizer ≠ Windows CRT | Test native process |
| Node `exec` diễn giải metacharacters | Shell command string | `spawn`/`execFile` |
| Node batch không chạy trực tiếp | `.cmd` cần CMD interpreter | Wrapper an toàn, explicit |
| .NET `ArgumentList` không có | .NET runtime cũ | Pin/nâng runtime hoặc API tương thích |
| Windows dấu quote/backslash bị đổi | Parser executable đích khác | Test argv round-trip |
| Java/Go/Rust list đúng mà target sai | Native custom parser | End-to-end target test |
| SSH path có space bị tách | Remote shell second parsing | SFTP/API hoặc escape đúng remote |
| MSYS biến `/API/v1` thành path | Argument conversion layer | Kiểm tra runtime conversion |
| Docker exec form chạy, shell form fail | Container shell khác version | Exec form hoặc đúng interpreter |
| CI chạy được trên runner này | Shell/utilities/runtime drift | Pin image/toolchain |
| Unicode filename lỗi trên target | Encoding/path grammar | Test bytes và filesystem |
| Child trả 0 nhưng arguments sai | Tool silent defaults/ignored option | Validate hành vi/output |
| Tool đã cập nhật, service chưa đổi | Process/runtime cũ còn chạy | Deploy/restart có kiểm soát |
| Mã lỗi không tới scheduler | Status bị lệnh khác lấn/nuốt | Capture và propagate |
| File tên đúng nhưng nội dung cũ | Version gate qua, publish fail | Verify output freshness/checksum |

**Thứ tự debug:** xác định process/interpreter thật → tìm lỗi grammar/version → so argv trước/sau native boundary → xác minh option của tool → kiểm tra encoding/path/locale → kiểm tra exit/output. Không thêm quotes khi file chưa parse được, cũng không nâng shell chỉ để sửa option chỉ có ở một `sed` implementation.

## 89. Checklist xây script và CLI invocation có điều kiện phiên bản rõ ràng

1. **Xác định interpreter** chạy source: POSIX sh, Bash, PowerShell hay CMD.
2. **Không nghĩ shebang sẽ được dùng** khi launcher gọi interpreter khác trực tiếp.
3. **Ghi minimum shell version** nếu dùng tính năng không portable.
4. **Pin interpreter path/version** trong runner/image khi cần tái lập.
5. **Kiểm tra shell version trước tác dụng phụ**, không phát hiện sau khi đã ghi file.
6. **Tránh syntax mới trong cùng file bootstrap** nếu parser cũ không thể đọc.
7. **Phân biệt grammar check và runtime capability check**.
8. **Đừng lấy nhãn OS làm Bash version**.
9. **Chỉ dùng associative arrays nếu có Bash 4+**.
10. **Kiểm tra sự hiện diện của `mapfile`/`readarray`/`wait -n` khi sử dụng**.
11. **Không dùng `[[ ... ]]` trong script tuyên bố POSIX sh portable**.
12. **Không dùng `set -o pipefail` trong POSIX sh cổ điển mà không có điều kiện**.
13. **Hiểu `set -e` có ngữ cảnh ngoại lệ**, kiểm tra lỗi quan trọng tường minh.
14. **Dùng `"$@"` cho positional arguments**, không dùng `$*` không quote.
15. **Dùng `"${args[@]}"` cho Bash argument array**.
16. **Bảo toàn đối số rỗng** khi CLI contract cần nó.
17. **Test spaces, quotes, trailing backslash, Unicode và newline trong arguments**.
18. **Không dùng `eval` để dựng command từ dữ liệu chưa tin cậy**.
19. **Không parse output filename bằng newline** nếu filenames có thể chứa newline.
20. **Chọn `--` chỉ khi native tool hỗ trợ end-of-options**.
21. **Phân biệt `-LiteralPath` của PowerShell với `--` của executable**.
22. **Phân biệt `--%` stop-parsing của PowerShell với argv APIs**.
23. **Kiểm tra GNU/BSD variant và flags của utility đích**.
24. **Không giả định `grep -P`, `sed -i`, `date -d` có mọi nơi**.
25. **Kiểm tra `find`/`xargs` hỗ trợ delimiter NUL nếu dùng**.
26. **Khai báo PowerShell edition/major/minor** cho các features mới.
27. **Không dùng `&&`/`??` 7-only trong script phải parse ở PowerShell 5.1**.
28. **Dùng `$PSVersionTable.PSVersion` để so phiên bản bằng kiểu version**.
29. **Kiểm tra `$PSNativeCommandArgumentPassing` chỉ trên version hỗ trợ**.
30. **Ghi mode Legacy/Standard/Windows khi debug native invocation**.
31. **Không coi PowerShell splatting tự sửa mọi lỗi Windows legacy native parsing**.
32. **Đặc biệt test `.bat/.cmd` với CMD parser**, không dùng kết quả `.exe` thay thế.
33. **Không coi `Start-Process -ArgumentList` là always-exact argv array**.
34. **Dùng `ProcessStartInfo.ArgumentList` trên runtime hỗ trợ**, hoặc giải pháp đã test.
35. **Chụp `$LASTEXITCODE` ngay sau native executable** khi cần numeric exit.
36. **Phân biệt `$?` của PowerShell với `$?` của Bash**.
37. **Khai báo encoding cho PowerShell-to-native text pipeline và files**.
38. **Không dùng CMD `CALL` hoặc `cmd /c` nếu có thể gọi binary trực tiếp**.
39. **Hiểu parse-time và delayed expansion trong CMD**, đặc biệt file path chứa `!`.
40. **Tách executable và args trong Python `subprocess`, Node `spawn`, Go `exec`, Rust/Java APIs**.
41. **Không dùng `shlex.split` làm Windows argv parser**.
42. **Không coi Windows `CreateProcessW` tự nhận POSIX argv vector**.
43. **Test ở executable đích nếu nó dùng custom argument parser**.
44. **Đừng để shell khác xuất hiện ngầm qua `shell=True`, `exec`, SSH hoặc container shell-form**.
45. **Phân biệt shell local và remote shell/version** khi dùng SSH.
46. **Xác minh WSL/MSYS path conversion ở đúng runtime**, không trộn với quoting.
47. **Trong Docker/K8s, ưu tiên exec-form argv rõ khi không cần shell**.
48. **Lưu test matrix theo OS/shell/runtime/tool versions**, không chỉ một log “PASS”.
49. **Truyền mã thoát, stdout/stderr và errors đúng hợp đồng**, có giới hạn timeout.
50. **Kiểm tra output/side effects thực** trước khi công bố automation portable và thành công.

### Tối thiểu cần ghi trong tài liệu triển khai

Một job dùng native executable nên có ít nhất bốn mẩu thông tin có thể xác minh:

```text
(1) Interpreter + version/mode
(2) Executable path + version + option contract
(3) Argument round-trip contract (gồm empty, quote, unicode khi cần)
(4) Expected stdout/stderr/exit status và artifact outcome
```

Ngoài ra, nếu qua remote/container phải ghi **shell/namespace của phía đích**, không lấy thông tin máy local thay thế.

## 90. Câu hỏi tự kiểm tra và gợi ý trả lời

1. Vì sao cùng source script có thể được parse bằng Bash hoặc `dash`? 
2. Shebang có bắt buộc được dùng khi gọi `sh script.sh` không?
3. `[[ ... ]]` có thuộc POSIX `sh` không?
4. Indexed array trong Bash có portable sang `dash` không?
5. Associative array `declare -A` thường cần Bash major version nào?
6. `BASH_VERSINFO` giúp kiểm tra điều gì?
7. Vì sao `#!/usr/bin/env bash` không tự pin major version?
8. Vì sao so `"3.9"` với `"3.10"` bằng text là sai cho version?
9. Version gate có thay kiểm tra capability thực không?
10. Bash `"$@"` khác `"$*"` như thế nào?
11. Một argument có độ dài 0 khác việc thiếu argument ra sao?
12. Vì sao không quote biến có thể tạo nhiều arguments?
13. Tại sao `eval` làm tăng rủi ro injection và lỗi portability?
14. Vì sao `"${args[@]}"` là cách gửi Bash array tới command?
15. `mapfile`, `globstar` và `wait -n` là features có điều kiện phiên bản nào?
16. `pipefail` có được bảo đảm ở mọi `/bin/sh` theo contract cổ điển không?
17. Vì sao `PIPESTATUS` của Bash phải chụp ngay?
18. `nullglob` và `failglob` làm gì khi không có glob match?
19. Bash `=~` và PowerShell `-match` có dùng cùng regex/quoting semantics không?
20. Tại sao `sed -i` có thể sai giữa GNU và BSD?
21. `grep -P` có là option portable bắt buộc không?
22. Vì sao `date -d` không nên được dùng mà không kiểm tra implementation?
23. Tên tool tồn tại trên PATH có chứng minh option được hỗ trợ không?
24. Windows PowerShell 5.1 khác PowerShell 7+ ở những lớp nào?
25. Làm sao xem PowerShell runtime version?
26. Vì sao `&&` của PowerShell 7+ không chạy trong Windows PowerShell 5.1?
27. Có thể cứu một file dùng cú pháp 7-only bằng guard 5.1 đặt đầu cùng file không?
28. `??` trong PowerShell là toán tử kiểu gì và thuộc nhánh phiên bản nào?
29. `$PSNativeCommandArgumentPassing` bắt đầu có trong nhánh PowerShell nào?
30. `Legacy`, `Standard` và `Windows` modes khác nhau về mục tiêu nào?
31. Vì sao `Windows` mode có thể khác khi gọi `.exe` và `.cmd`?
32. Splatting `@args` có tự chứng minh native child nhận empty argument không?
33. `Start-Process -ArgumentList` có bảo đảm preserve array boundaries mọi nơi không?
34. `--%` có phải API truyền args portable trên PowerShell Unix không?
35. `--` của một CLI và `--%` của PowerShell có giống nhau không?
36. `$?` trong Bash khác `$?` trong PowerShell ở loại kết quả nào?
37. Vì sao `$LASTEXITCODE` phải được capture gần native invocation?
38. PowerShell object pipeline có phải exact-byte stdin protocol mặc định không?
39. Tại sao cần khai báo text encoding khi chuyển PowerShell 5.1 ↔ 7+?
40. CMD `%VAR%` trong một parenthesized block có thể in giá trị cũ vì sao?
41. CMD delayed expansion với `!VAR!` có rủi ro gì cho filename?
42. Windows `CreateProcessW` nhận argv array kiểu POSIX hay command-line string?
43. Một Windows executable có thể dùng argument parser riêng không?
44. Vì sao thử Python child trên Windows chưa chứng minh native CLI legacy parse giống Python?
45. Python `subprocess.run` với args list, `shell=False` loại bỏ tầng nào?
46. `shlex.split` có nên dùng để parse command line Windows CRT không?
47. Node `spawn` với `shell:false` khác `exec` ở điều gì?
48. Vì sao một batch `.cmd` có thể cần CMD parser dù caller dùng list args?
49. Nếu local shell đã quote đúng, tại sao SSH remote command vẫn có thể tách filename?
50. Hãy mô tả trình tự xác minh một invocation portable trước khi chạy production.

**Gợi ý trả lời:**

1–5. Interpreter do launcher thực chọn; shebang không ép `sh` đổi sang Bash; `[[` và Bash arrays không POSIX; associative arrays cần Bash 4+.
6–10. `BASH_VERSINFO` cho version Bash; `env bash` theo PATH; phải so version bằng thành phần số; capability/version có thể khác khi backport; `"$@"` giữ từng argument, `"$*"` quote thành một chuỗi.
11–15. Empty string là một argument thật; unquoted expansion có word splitting/globbing; `eval` parse lại code; `"${args[@]}"` giữ các phần tử; mapfile/globstar Bash 4+, wait -n Bash 4.3+.
16–20. Không giả định `pipefail` trên mọi POSIX sh cổ điển; `PIPESTATUS` dễ bị thay; nullglob bỏ pattern không match, failglob báo lỗi; regex engines khác; GNU/BSD sed có option format khác.
21–25. `grep -P`/`date -d` không universal; tool lookup không chứng minh capabilities; PowerShell editions khác syntax/native args/encoding; kiểm tra `$PSVersionTable.PSVersion`.
26–30. `&&` và `??` chỉ có từ PowerShell 7; parser 5.1 có thể fail trước guard; native argument passing modes mới có từ PowerShell 7.3, với mục tiêu bảo toàn empty args/quotes và tương thích Windows.
31–35. Windows mode có fallback cho một số target; splatting chỉ bảo đảm cấu trúc trước native boundary; Start-Process ArgumentList có thể ghép mảng; `--%` có phạm vi Windows; `--` thường là end-of-options cho tool đích.
36–40. Bash `$?` là numeric exit, PowerShell `$?` là Boolean; `$LASTEXITCODE` có thể stale; PowerShell object-to-text không phải binary-transparent; encoding versions khác; CMD expand `%VAR%` trước khi thực hiện cả block.
41–45. Delayed expansion có thể thay giá trị chứa `!`; Windows CreateProcessW dùng command-line string; parser native có thể custom; Python child chỉ là một target; Python `shell=False` tránh thêm shell parser.
46–50. `shlex` không thay Windows CRT parser; `spawn` thường gọi trực tiếp còn `exec` qua shell; batch cần CMD semantics; SSH remote thêm parser; để xác minh: chốt interpreter/version → native args mode → executable/version → test argv khó → xác minh stdout/stderr/exit/outputs → triển khai có kiểm soát.

## 91. Kết luận

**Tính di động không phải chỉ là script “được viết bằng Bash” hoặc “chạy trong PowerShell”.** Nó là một hợp đồng gồm **interpreter thực, phiên bản và tính năng, cách mở rộng/quote arguments, API tạo process và parser của executable đích**.

Với POSIX sh và Bash, phải phân biệt extensions như `[[ ... ]]`, arrays, `declare -A`, `mapfile`, `globstar`, `pipefail` và phiên bản tối thiểu. Với PowerShell, cần tách Windows PowerShell 5.1 khỏi PowerShell 7/7.3+, đặc biệt native argument passing modes và cú pháp mới có thể lỗi **ngay khi parse**. Với CMD, hiểu parse-time expansion và nguy cơ khi lồng command string. Với GNU/BSD utilities, version của **tool đích** quan trọng không kém shell. Với Python, Node.js, Go, Java, Rust và .NET, chọn APIs có arguments riêng thay vì tạo shell command text khi không cần.

Quy tắc thực hành đáng nhớ: **định nghĩa và đo ranh giới arguments**, bao gồm khoảng trắng, đối số rỗng, dấu nháy, backslash, Unicode; xác định đúng tool version; kiểm tra exit/output; tránh extra parsing qua `eval`, `cmd /c` hoặc SSH command strings nếu không có nhu cầu. Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, cách suy nghĩ này giúp scripts và chương trình gọi process có thể kiểm tra, tái lập và tự động hóa an toàn qua nhiều nền tảng.
