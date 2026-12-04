# Nhận diện phần mở rộng Bash không thuộc tập mục tiêu

> **Chương:** Tính di động
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chứa `#!/bin/sh` chạy bình thường trên laptop nhưng dừng ở CI với thông báo `Syntax error: "(" unexpected` hoặc `[[: not found`. Nguyên nhân thường không phải CI “thiếu tính năng shell” nói chung: tác giả đã viết **cú pháp Bash** trong tệp được công bố là **script `/bin/sh`**, còn môi trường chạy thực tế dùng `dash`, `ash` hoặc shell khác. Một script có thể chạy thành công dưới `bash script.sh` mà thất bại dưới `sh script.sh`, dù nội dung file hoàn toàn không đổi.

**Tính di động là quan hệ giữa mã nguồn và *tập môi trường mục tiêu*.** Cần hỏi “chương trình này phải chạy trên những shell, phiên bản và hệ điều hành nào?” trước khi kết luận một cú pháp là hợp lệ. `[[ ... ]]`, arrays, here-strings và process substitution có thể rất phù hợp khi hợp đồng là **Bash 4+**, nhưng nằm ngoài tập mục tiêu nếu hợp đồng là **POSIX sh trên Linux/macOS/BusyBox**. Ngược lại, việc viết bằng `#!/bin/bash` không tự giải quyết sự khác biệt giữa GNU và BSD utilities như `sed`, `date`, `stat` hoặc `readlink`.

Bài học hướng dẫn cách **nhận diện Bash-specific constructs**, so sánh với cú pháp đủ cho tập mục tiêu, chọn phương án thay thế khi thực sự cần portable sh, và thiết lập ma trận kiểm tra bằng parser, static analyzer và runtime. Ví dụ tập trung vào shell scripting có kiểm soát, quoting và xử lý mã thoát. Các lab là thao tác quan sát hoặc chạy code vô hại; không cần chỉnh shell mặc định, sửa symlink `/bin/sh`, dùng `sudo` hay thay cấu hình hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa rõ **target set**: POSIX sh, Bash với version tối thiểu, hoặc danh sách shell/OS cụ thể.
2. Phân biệt **cú pháp shell**, **builtin/options shell** và **tiện ích ngoài**.
3. Giải thích vì sao shebang `#!/bin/sh` không có nghĩa Bash.
4. Phân biệt `sh script.sh`, `bash script.sh`, `./script.sh` và `. ./script.sh`.
5. Nhận diện các cấu trúc `[[ ... ]]`, `(( ... ))`, `for ((...))`.
6. Nhận diện Bash indexed/associative arrays, `mapfile`, `readarray`.
7. Nhận diện `${var//x/y}`, `${var:offset}`, `${var,,}` và indirect expansion.
8. Nhận diện here-string `<<<` và process substitution `<(...)`, `>(...)`.
9. Nhận diện `source`, `function`, `local`, `declare`, `typeset`, `shopt`.
10. Nhận diện `=~`, `BASH_REMATCH`, extglob và `globstar`.
11. Phân biệt Bash arithmetic command `((...))` với POSIX arithmetic expansion `$((...))`.
12. Phân biệt Bash `read -a/-d/-n/-t` với POSIX `IFS= read -r`.
13. Phân biệt `echo -e`, Bash `printf %q` với các phép in portable hơn.
14. Nhận diện Bash-only variables như `BASH_SOURCE`, `PIPESTATUS`, `BASH_VERSINFO`.
15. Hiểu `pipefail`, pipelines/subshell và các giới hạn portability thực tế.
16. Giải thích vì sao `bash --posix` không tương đương kiểm tra dưới `dash`.
17. Chọn cú pháp `case`, `test`, positional parameters, `printf`, `getopts` khi phù hợp.
18. Biết khi nào **giữ Bash** là quyết định tốt hơn cố viết POSIX sh.
19. Phân biệt những yêu cầu GNU/BSD (`sed -i`, `readlink -f`...) với Bash extensions.
20. Sử dụng `sh -n`, `bash -n`, `dash -n` và ShellCheck theo mục đích.
21. Biết giới hạn của static analysis và kiểm tra cú pháp đơn thuần.
22. Xây test matrix với các shell/OS nằm trong phạm vi hỗ trợ.
23. Tránh script đổi nghĩa âm thầm khi chạy trên shell khác.
24. Truyền biến và đối số an toàn qua `"$@"`, `IFS= read -r`, `case`.
25. Phân biệt tính di động với bảo mật, idempotence và độ đúng nghiệp vụ.
26. Viết một quy trình review và checklist trước khi đưa script vào CI/production.

## 2. “Ngoài tập mục tiêu” là gì?

Không có một nhãn “portable” tuyệt đối. Xem ba hợp đồng:

| Hợp đồng | Cấu trúc có thể chấp nhận | Cấu trúc cần tránh/kiểm tra |
| --- | --- | --- |
| **A: POSIX sh baseline** trên shell được nhóm kiểm thử | `case`, `if`, `for name in`, `$(...)`, `$((...))`, `printf`, `test`. | Bash arrays, `[[...]]`, here-string, process substitution, `shopt`. |
| **B: Bash 4.4+** trên Linux | Indexed/associative arrays, `[[...]]`, `=~`, `mapfile`, Bash parameter operations được version hỗ trợ. | Tính năng ra đời sau 4.4; assumptions về GNU/BSD tools nếu deploy đa OS. |
| **C: Bash có sẵn trên macOS và Linux** | Cần kiểm tra version Bash thực trên từng OS. | Không giả định macOS cung cấp Bash 4+ theo mặc định hoặc hỗ trợ options của GNU utilities. |

**Ví dụ:** Bash associative arrays (`declare -A`) là hợp lệ cho B nếu version được chốt phù hợp, nhưng **không nằm trong A**. Còn `sed -i` là vấn đề **tiện ích ngoài/OS**, không phải một Bash syntax feature, nên ngay cả B cũng chưa đảm bảo cách dùng của nó portable sang macOS.

### Tập mục tiêu cần ghi thành văn bản

Ví dụ một contract rõ:

```text
Language: POSIX shell, target sh on Debian (dash) and Alpine (BusyBox ash)
Platforms: Linux amd64/arm64
External utilities: POSIX find, grep, sed, awk, sort, cut, printf
Inputs: UTF-8 text; arbitrary filenames handled through approved API
Tests: shellcheck -s sh; dash -n; BusyBox sh parse + runtime tests
```

Đây chỉ là **mẫu contract**, không bảo đảm các tool đã được cài. Nếu shell target gồm macOS `/bin/sh`, phải thêm vào test matrix và xác định version/behavior trên máy thật.

## 3. Sơ đồ lựa chọn trước khi sửa code

```mermaid
flowchart TD
    A["Script có cú pháp nghi ngờ"] --> B{"Tập mục tiêu được khai báo?"}
    B -->|"Chưa"| C["Xác định OS, shell, versions, utilities"]
    C --> D["Lập ma trận tính năng cần hỗ trợ"]
    B -->|"Đã có"| D
    D --> E{"Bash có trong target không?"}
    E -->|"Có, cố định version"| F["Giữ Bash có shebang đúng\nvà kiểm tra version/features"]
    E -->|"Không / POSIX sh"| G["Thay Bash extension bằng\ncú pháp/thiết kế phù hợp"]
    F --> H["Syntax + static analysis + runtime matrix"]
    G --> H
    H --> I{"Có khác biệt output/status?"}
    I -->|"Có"| J["Sửa hoặc thu hẹp target công khai"]
    I -->|"Không"| K["Review quoting, errors, security, CI"]
```

Tư duy quan trọng: **không biến mọi Bash construct thành lỗi**. Nó chỉ là lỗi hợp đồng khi target không hỗ trợ. Quyết định có thể là sửa code **hoặc** công bố Bash là runtime bắt buộc và kiểm tra nó hiện hữu.

## 4. Tính di động có nhiều lớp

| Lớp | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Shell grammar | `[[ ... ]]`, `for (( ... ))`. | Parser của shell mục tiêu, static analyzer. |
| Shell builtins | `read`, `printf`, `local`, `declare`. | Builtin options/behavior của từng shell. |
| Shell expansions | Arrays, brace expansion, `${x//a/b}`. | Parse và runtime test với dữ liệu biên. |
| External utilities | GNU `sed -i`, BSD `stat`, `readlink -f`. | Manual và test trên OS/utilities cụ thể. |
| Environment | `PATH`, locale, `$HOME`, `umask`, startup files. | Đo trong đúng process CI/service. |
| Filesystem | Newline trong filename, symlink, modes. | Test trên filesystem/permissions đích. |
| Process model | Pipelines, subshell, signal, exit status. | Runtime tests, không chỉ `-n`. |
| Policy/security | Executable path, quyền, dữ liệu tin cậy. | Code review và threat model. |

Một script có thể **parse được dưới `dash`** nhưng vẫn sai nếu dựa vào cách `echo -e` hoặc `readlink -f` hoạt động. Vì vậy, cú pháp chỉ là **một vòng kiểm tra**.

## 5. `/bin/sh` không phải tên khác của Bash

Trên các hệ khác nhau, `/bin/sh` có thể là shell như:

- `dash` trên nhiều hệ Debian/Ubuntu.
- `ash` của BusyBox ở các môi trường tối giản.
- Bash khi chạy theo chế độ tương thích được hệ điều hành cấu hình.
- Shell khác tuân một mức độ POSIX nhất định.

**Không sửa symlink `/bin/sh` để làm một script chạy được.** Nếu script yêu cầu Bash, hãy khai báo Bash rõ hoặc gọi Bash cụ thể. Đổi default shell của cả hệ thống có thể làm hỏng script của hệ thống và những ứng dụng khác.

### Hợp đồng tốt

Nếu script chỉ dùng POSIX sh:

```sh
#!/bin/sh
```

Nếu script cố ý cần Bash:

```bash
#!/usr/bin/env bash
```

`/usr/bin/env bash` phụ thuộc `env` và việc tìm Bash trên PATH; nó không cố định một version hay một executable đã được kiểm chứng. Trong môi trường yêu cầu provenance nghiêm ngặt, dùng interpreter path do deployment quản lý.

## 6. Shebang chỉ có tác dụng trong đường gọi phù hợp

Với một file:

```sh
#!/usr/bin/env bash
echo "Hello"
```

Cách gọi có thể thay đổi interpreter:

| Cách gọi | Interpreter thường quyết định bởi |
| --- | --- |
| `./script.sh` | Shebang, khi hệ điều hành áp dụng cơ chế script execution và file có quyền thực thi. |
| `bash script.sh` | **Bash do caller chọn**, không cần dựa vào shebang. |
| `sh script.sh` | **`sh` do caller chọn**, dù shebang ghi Bash. |
| `. ./script.sh` | **Shell hiện tại** đọc/nạp source, shebang chỉ là comment đối với cú pháp shell. |
| `source ./script.sh` | Cú pháp shell có hỗ trợ `source`, thường nạp vào shell hiện tại. |

Vì vậy, một job CI cấu hình:

```text
shell: sh
command: sh ./script.sh
```

có thể làm script Bash-only lỗi, bất chấp dòng đầu `#!/usr/bin/env bash`.

### Quy tắc review

Kiểm tra **đúng lời gọi ở production**, không chỉ nội dung shebang. Với script được `source`, yêu cầu dialect phải phù hợp shell đang nạp.

## 7. `bash --posix` không thay test bằng `dash`

Bash có POSIX mode để thay đổi một số hành vi gần POSIX hơn:

```sh
bash --posix script.sh
```

Nhưng **Bash vẫn là Bash**, với parser và nhiều extensions vẫn có thể tồn tại. Tương tự, khi Bash được gọi bằng tên `sh`, nó có thể thay đổi startup/behavior mà không biến thành `dash`.

### Kết luận

- `bash -n`: kiểm tra cú pháp Bash.
- `bash --posix -n`: kiểm tra cách Bash parse trong POSIX mode.
- `dash -n`: kiểm tra cú pháp bằng **dash**, nếu có.
- `busybox sh -n`: một phép kiểm tra trên BusyBox ash nếu build/phiên bản hỗ trợ.
- `sh -n`: chỉ kiểm tra shell tên `sh` trên **máy đang dùng**.

Không phép kiểm tra nào thay thế runtime tests trên **mọi shell trong target set**.

## 8. Phân biệt lỗi parse và lỗi lúc thực thi

Một số Bash extensions khiến shell khác **không parse được**, ví dụ:

```bash
items=("one" "two")
```

Trên `dash`, có thể báo lỗi cú pháp ở dấu `(`.

Cấu trúc khác có thể được shell khác parse như **tên command thông thường** nhưng thất bại lúc chạy:

```bash
[[ "$name" == "ready" ]]
```

Một shell không có builtin `[[` có thể báo `[[ : not found` hoặc lỗi tương ứng. Một số shell khác cũng hỗ trợ `[[` với ngữ nghĩa riêng.

### Hệ quả

- `sh -n` chỉ kiểm tra khả năng **parse**.
- Một script pass `sh -n` vẫn có thể gọi builtin/option không tồn tại.
- Static analysis kiểm tra pattern không thể biết mọi nhánh runtime.
- Phải chạy test với input đi qua các nhánh điều kiện thực sự.

## 9. Bảng nhận diện nhanh cú pháp ngoài POSIX sh baseline

| Cấu trúc trong script | Ý nghĩa thường gặp | Rủi ro khi target là POSIX sh |
| --- | --- | --- |
| `[[ expression ]]` | Conditional syntax mở rộng. | Không được giả định hỗ trợ. |
| `(( expression ))` | Arithmetic command. | Không phải cú pháp số học portable theo cách này. |
| `for ((init;test;step))` | C-style loop. | Parser shell khác có thể báo lỗi. |
| `array=(a b)` | Bash indexed array. | POSIX sh không có arrays kiểu Bash. |
| `declare -A map` | Bash associative array. | Không được giả định hỗ trợ. |
| `<<< "$value"` | Here-string. | Ngoài tập POSIX sh thông dụng. |
| `<(command)` | Process substitution. | Không được giả định hỗ trợ. |
| `${x//old/new}` | Global string replacement. | Không phải POSIX parameter expansion baseline. |
| `${x:2:3}` | Substring extraction. | Không được giả định hỗ trợ. |
| `${x,,}` | Case conversion. | Không được giả định hỗ trợ. |
| `source file` | Nạp script trong shell hiện tại. | Dùng `.` với POSIX sh. |
| `function name { ... }` | Function definition kiểu Bash/ksh. | Dùng `name() { ...; }`. |
| `mapfile -t a` | Read lines into array. | Bash builtin, không có POSIX tương đương trực tiếp. |
| `shopt -s nullglob` | Thay globbing policy của Bash. | Không phải POSIX builtin. |
| `[[ $x =~ regex ]]` | Regex match. | Không có POSIX `[[ =~ ]]`. |
| `$BASH_SOURCE` | Nguồn script trong Bash. | Không có POSIX var tương đương chung. |
| `${PIPESTATUS[@]}` | Status của stages pipeline trong Bash. | Không có array này trong POSIX sh baseline. |
| `read -d ''` | Đọc tới NUL trong Bash. | Không phải POSIX `read` option. |

**Không kết luận các tính năng này “chỉ có Bash trên mọi thế giới”**: ksh, zsh hoặc shell khác có thể có những extension tương tự. Kết luận chính xác là **chúng không thuộc hợp đồng POSIX sh đã nêu**, nên phải xem xét nếu target không bảo đảm hỗ trợ.

## 10. `[[ ... ]]` khác `[ ... ]`

Bash:

```bash
if [[ -f "$file" && -r "$file" ]]; then
    printf 'readable file\n'
fi
```

Một cách POSIX sh:

```sh
if [ -f "$file" ] && [ -r "$file" ]; then
    printf 'readable file\n'
fi
```

### Sự khác biệt quan trọng

- `[[ ... ]]` là conditional construct với quy tắc expansion riêng; không thay bằng cách **xóa một dấu `[`** rồi giữ mọi thứ bên trong.
- POSIX `[ ... ]` là lệnh `test` dạng có dấu bracket; khoảng trắng quanh `[` và `]` là bắt buộc.
- Dùng `-a` và `-o` bên trong một lệnh `[` cho biểu thức phức tạp có thể không portable/khó đọc; ghép các lệnh `[ ... ]` bằng `&&`/`||`.
- Luôn quote string expansions trong `[ ... ]`, nhất là khi có chuỗi rỗng hoặc spaces.
- `[[ $x == pattern ]]` có pattern matching semantics không tương đương `[ "$x" = "$y" ]`.

**Cách chuyển đúng phụ thuộc thao tác so sánh**, không chỉ hình thức dấu ngoặc.

## 11. So sánh chuỗi bằng `=` chứ không phụ thuộc `==`

Trong Bash thường thấy:

```bash
if [[ "$state" == "ready" ]]; then
    printf 'ready\n'
fi
```

POSIX sh:

```sh
if [ "$state" = "ready" ]; then
    printf 'ready\n'
fi
```

Dấu `=` là string-equality operator của POSIX `test`. `==` có thể được một số shell/test implementation chấp nhận như extension, nhưng **không nên dùng khi target yêu cầu cú pháp POSIX baseline**.

### Thứ tự và quote

```sh
[ "$state" = "ready" ]
```

đọc rõ dù `$state` rỗng hoặc chứa spaces. `[` có thể là builtin hoặc executable, nhưng phải tuân quy tắc argument của nó. Đừng dựa vào số lượng tokens sau **unquoted expansion**.

## 12. Phép so sánh số dùng `-eq`, `-lt`, `-ge`

Bash:

```bash
if (( count >= 3 )); then
    printf 'enough\n'
fi
```

POSIX sh:

```sh
if [ "$count" -ge 3 ]; then
    printf 'enough\n'
fi
```

### Cần kiểm tra dữ liệu

Nếu `count` có thể rỗng hoặc không phải số nguyên, `test` có thể trả lỗi. Ví dụ validate đơn giản:

```sh
case $count in
    '' | *[!0-9]*)
        printf 'count must be a nonnegative integer\n' >&2
        exit 2
        ;;
esac
```

Kiểm tra này không tự xử lý overflow hoặc mọi giới hạn integer của shell. Chọn contract numeric input rõ thay vì để biểu thức số học xử lý tùy ý.

## 13. Pattern matching: `case` thay cho `[[ x == glob ]]`

Trong Bash:

```bash
if [[ $file == *.csv ]]; then
    printf 'csv\n'
fi
```

Trong POSIX sh:

```sh
case $file in
    *.csv) printf 'csv\n' ;;
    *)     printf 'other\n' ;;
esac
```

`case` dùng shell pattern, **không phải regular expression**. Trong pattern, `*` khớp chuỗi ký tự theo luật shell globbing; đừng tự giả định `.` và `*` có nghĩa của regex.

### Giá trị của `case`

- Không cần shell ngoài.
- Giữ input là một giá trị để match.
- Hỗ trợ nhiều nhánh dễ đọc.
- Cho phép phân loại extension, prefix hoặc giá trị enum.
- Phù hợp cho nhiều tác vụ thay `[[ ... ]]` khi target POSIX sh.

Nếu cần regular expression thực sự, xem công cụ dữ liệu phù hợp và tính di động của `grep`, `awk` hoặc ngôn ngữ runtime.

## 14. `=~` và `BASH_REMATCH` không thuộc POSIX sh baseline

Trong Bash:

```bash
if [[ $version =~ ^[0-9]+\.[0-9]+$ ]]; then
    printf 'matches\n'
fi
```

Nếu muốn xử lý logic với POSIX sh, có thể dùng:

- `case` nếu đủ biểu đạt bằng glob.
- `grep -E` theo POSIX extended regular expressions khi cần pattern kiểu regex.
- `awk` theo regex rules đã xác minh.
- Parser của chương trình thay vì regex chuỗi khi dữ liệu có schema.

Ví dụ POSIX utility:

```sh
if printf '%s\n' "$version" |
   grep -Eq '^[0-9]+\.[0-9]+$'; then
    printf 'matches\n'
fi
```

### Giới hạn

- Đây là **pipeline dùng external utility**, không còn thuần builtin.
- Exit code `grep` cần phân biệt match/nomatch/error nếu dùng cho logic quan trọng.
- Với giá trị chứa newline, regex neo theo dòng có thể cho kết quả khác so với validation **toàn string**.
- Locale và regex dialect có thể ảnh hưởng pattern.
- `BASH_REMATCH` captures không có bản sao trực tiếp trong POSIX sh.

Không viết một regex “giống Bash” rồi suy mọi engine hiểu giống nhau.

## 15. `(( ... ))` và `$(( ... ))` là hai trường hợp khác nhau

Bash arithmetic command:

```bash
(( n += 1 ))
```

không phải cú pháp POSIX sh bắt buộc.

Trong POSIX sh, **arithmetic expansion** được hỗ trợ:

```sh
n=$((n + 1))
```

### Cẩn thận với exit status

Trong Bash, `(( expression ))` có exit status **0 khi biểu thức cho giá trị khác 0**, và **1 khi giá trị bằng 0**. Ví dụ:

```bash
n=0
(( n++ ))
```

có thể trả status 1 dù phép tăng đã diễn ra. Với `set -e`, dùng như một command đơn lẻ có thể khiến script thoát ngoài ý muốn.

Mẫu gán bằng `$((...))` giúp thể hiện rõ ý định cập nhật giá trị:

```sh
n=$((n + 1))
```

Nhưng vẫn cần xem miền giá trị/số nguyên và behavior overflow của shell đích.

## 16. `for ((...))` và vòng lặp `while`

Bash:

```bash
for ((i = 0; i < 3; i++)); do
    printf '%s\n' "$i"
done
```

POSIX sh:

```sh
i=0

while [ "$i" -lt 3 ]; do
    printf '%s\n' "$i"
    i=$((i + 1))
done
```

### Vì sao không dùng `{0..2}` để thay?

Brace expansion dạng sequence cũng **không được đảm bảo trong POSIX sh target**. Chuyển từ C-style loop sang brace expansion có thể chỉ đổi từ **một Bash extension sang extension khác**.

Tập mục tiêu và tính rõ ràng quan trọng hơn việc rút ngắn code một vài dòng.

## 17. Brace expansion khác pathname globbing

Bash:

```bash
printf '%s\n' file-{a,b}.txt
```

có thể tạo hai words `file-a.txt`, `file-b.txt` qua **brace expansion**, dù files tương ứng có tồn tại hay không.

POSIX sh không yêu cầu expansion này. Một shell khác có thể giữ nguyên literal `{a,b}`.

### Phương án rõ ràng

```sh
printf '%s\n' file-a.txt file-b.txt
```

Với danh sách được tính toán, dùng loop hoặc dữ liệu đầu vào có cấu trúc. Đừng nhầm:

- `{a,b}`: brace expansion trong Bash.
- `*.txt`: pathname globbing của shell.
- `case ... in *.txt)`: pattern match.
- `[ab]`: character class trong glob.

Chúng là **những loại cú pháp khác nhau** với thời điểm expansion khác nhau.

## 18. Indexed arrays: dấu hiệu Bash rõ nhất

Bash:

```bash
files=("a b.txt" "report.csv")
printf '%s\n' "${files[@]}"
```

POSIX sh không có indexed arrays kiểu này.

### Khi cần danh sách argument trong POSIX sh

Dùng **positional parameters**:

```sh
set -- "a b.txt" "report.csv"

for file do
    printf 'file=<%s>\n' "$file"
done
```

`for file do ... done` tương đương lặp qua positional parameters của shell/function; có thể viết rõ `for file in "$@"; do ...; done` để dễ đọc hơn.

### Giới hạn

- `set --` thay positional parameters của scope hiện hành.
- Không có thao tác truy cập ngẫu nhiên tương đương `${files[3]}`.
- Không phải cấu trúc map.
- Với dữ liệu lớn, argument length/size và memory cần xét.

**Đừng tự biến một danh sách arbitrary filenames thành chuỗi ngăn cách bằng space.** Việc đó phá ranh giới tên chứa spaces/newline.

## 19. Nối danh sách bằng positional parameters

Trong một function POSIX sh:

```sh
print_records() {
    set -- "first item"

    set -- "$@" "second item"
    set -- "$@" "third item"

    for item do
        printf 'item=%s\n' "$item"
    done
}

print_records
```

Giữ `"$@"` giúp bảo toàn **một argument cho mỗi phần tử**.

### Không thay `"$@"` bằng `$*` vô điều kiện

- `"$@"` mở rộng thành từng positional parameter riêng.
- `"$*"` trong double quotes thường nối chúng thành một word bằng ký tự phân cách.
- Unquoted `$@` và `$*` có thể chịu field splitting và pathname expansion.
- Trên shell script portable, `"$@"` là công cụ thiết yếu khi chuyển tiếp arguments.

Nếu cần data structure lớn hoặc random access, hãy cân nhắc **giữ Bash là dependency** hoặc dùng một ngôn ngữ lập trình khác.

## 20. Associative arrays và yêu cầu Bash version

Bash:

```bash
declare -A status_by_name=()
status_by_name[alpha]=ready
status_by_name[beta]=pending

printf '%s\n' "${status_by_name[alpha]}"
```

Khả năng associative array của Bash yêu cầu những Bash versions phù hợp (Bash 4 trở lên). Một môi trường có Bash **không bảo đảm** có tính năng nếu version cũ.

### Khi target là POSIX sh

- Với tập key nhỏ, sử dụng `case` rõ.
- Với dữ liệu cấu trúc lớn, dùng file định dạng chuẩn và parser phù hợp.
- Với map động, một ngôn ngữ có dictionary/hashmap chuẩn thường đơn giản hơn.
- Tránh viết code tự parse “key=value” không xác định escaping, newline và duplicate key.

**Không cố viết lại cả hashmap bằng shell nếu hợp đồng cho phép gọi Python/Go/Java**; tính di động gồm cả tính bảo trì.

## 21. `${var//old/new}` và các mở rộng thay thế chuỗi

Bash:

```bash
result=${text//-/_}
```

có thể thay mọi dấu `-` bằng `_` theo quy tắc pattern replacement của Bash. Cú pháp này **không thuộc POSIX parameter expansion baseline**.

### POSIX parameter operations gần gũi nhưng không tương đương

```sh
${name:-default}
${name:=default}
${name:+alternate}
${name:?message}
${name#pattern}
${name##pattern}
${name%pattern}
${name%%pattern}
```

Các phép cắt prefix/suffix theo pattern POSIX **không cung cấp global replace giống Bash**.

### Lựa chọn đúng

- Nếu thao tác đơn giản, có thể dùng `case` hoặc thay cấu trúc dữ liệu.
- Nếu cần thay ký tự trên text theo dòng, dùng `sed` với escaping đầy đủ hoặc API string chuyên dụng.
- Nếu dữ liệu có newline hoặc byte tùy ý, phải xác định encoding/protocol.
- Đừng chỉ thay `${x//...}` bằng một lệnh `sed` ghép dynamic regex từ input chưa tin cậy.

## 22. `${var:offset:length}` không phải substring portable

Bash:

```bash
part=${token:2:3}
```

không thuộc tập POSIX sh baseline.

Có thể cân nhắc trong POSIX sh:

- `${token#prefix}` / `${token%pattern}` khi ngữ nghĩa là bỏ prefix/suffix **có cấu trúc rõ**.
- `cut` nếu dữ liệu là dòng text và định nghĩa vị trí char/byte đã được chốt.
- `awk` hoặc runtime library nếu cần substring với Unicode.
- Giữ Bash khi offset/slicing là thành phần quan trọng và đã chốt version.

### Chú ý Unicode

Cắt substring theo **byte**, **code point** hay **ký tự người dùng nhìn thấy** là ba bài toán khác nhau. Shell parameter length và utility `cut` có thể phụ thuộc locale/implementation. Không dùng một snippet ASCII để chứng minh xử lý đúng mọi tiếng Việt có combining marks.

## 23. `${var,,}` và chuyển chữ hoa/thường

Bash:

```bash
lower=${name,,}
upper=${name^^}
```

là Bash parameter transformations, không phải POSIX sh baseline.

Một phương án thường có là external utility:

```sh
lower=$(printf '%s' "$name" | tr '[:upper:]' '[:lower:]')
```

### Giới hạn

- `tr` có behavior phụ thuộc locale và implementation.
- Không tự đảm bảo Unicode case folding đúng cho mọi ngôn ngữ.
- Command substitution thường bỏ trailing newlines khỏi output.
- Nếu input có NUL bytes, shell variable không giữ được.
- Với dữ liệu nghiệp vụ đa ngôn ngữ, dùng library Unicode phù hợp.

**Portable ở mức shell syntax chưa đủ để chứng minh correctness của xử lý văn bản.**

## 24. Indirect expansion và reflection

Bash có thể viết:

```bash
var_name=APP_MODE
value=${!var_name}
```

để lấy giá trị một biến có tên chứa trong `var_name`. Cú pháp này không thuộc POSIX sh baseline.

### Những lựa chọn

- Với một số ít trường, `case` mapping rõ.
- Truyền giá trị cần dùng trực tiếp thay vì tạo tên biến động.
- Dùng environment map của ngôn ngữ lập trình nếu cần dictionary.
- Nếu phải giữ Bash, giới hạn tên biến và đánh giá rủi ro khi input không tin cậy.

Không dùng:

```sh
eval "value=\$$var_name"
```

như một chuyển đổi portable “đơn giản”. `eval` biến string thành **shell source**, mở rộng bề mặt command injection và không phù hợp cho tên đến từ dữ liệu user.

## 25. Here-string `<<<` và việc truyền stdin

Bash:

```bash
read -r value <<< "$text"
```

dùng here-string, không phải POSIX sh baseline.

Một mẫu POSIX sh có thể là:

```sh
printf '%s\n' "$text" | some_program
```

**Nhưng không phải thay thế 1:1 cho mọi trường hợp**:

- Pipeline có thể chạy thành phần trong subshell, khiến biến thay đổi trong `read` không còn ở scope cha.
- `printf '%s\n'` thêm newline có chủ đích.
- `read` xử lý một dòng, có semantics của IFS/EOF.
- Here-string của Bash cũng có quy tắc cấp dữ liệu/newline riêng.
- Với arbitrary binary data, shell variables không phải kênh NUL-safe.

Nếu muốn đọc một dòng vào **biến của shell hiện tại** một cách portable, cần thiết kế nguồn file/redirection hoặc API khác, không thay máy móc here-string bằng pipe.

## 26. Process substitution `<(...)` và `>(...)`

Bash cho phép:

```bash
diff <(sort file-a.txt) <(sort file-b.txt)
```

Đây là **process substitution**, không phải POSIX sh baseline. Nó có thể dùng named pipes hoặc file-descriptor paths tùy nền tảng.

### Chọn phương án khác

- Nếu tool nhận stdin và chỉ có một stream, có thể dùng pipeline.
- Nếu cần hai input files, tạo **hai temp files có kiểm soát** rồi chạy tool.
- Nếu dữ liệu nhạy cảm, kiểm tra temp directory, permissions, cleanup và sự tồn tại của process producer.
- Với nhiều stages, xem exit status của **các producer**, không chỉ command cuối.
- Không hard-code một `/tmp/shared-name` dễ race hoặc symlink attack.

**Process substitution không chỉ là cách viết ngắn hơn; nó có lifecycle/I/O semantics**. Khi bỏ nó, phải xem thay đổi behavior.

## 27. Here-document là cú pháp shell portable theo mục tiêu phù hợp

Một POSIX here-document:

```sh
cat <<'END_TEXT'
Dấu $HOME ở đây là literal vì delimiter được quote.
A&B là dữ liệu của here-document.
END_TEXT
```

### Điểm cần phân biệt

- `<<'END_TEXT'` giữ nội dung here-document không chịu parameter/command/arithmetic expansion của shell theo cơ chế quote delimiter.
- `<<END_TEXT` có thể cho phép một số expansions trong body.
- `<<-` có tác dụng bỏ **tab đầu dòng** theo định nghĩa, không phải mọi spaces.
- Delimiter phải nằm đúng vị trí; một tên delimiter xuất hiện độc lập trong data có thể kết thúc input.
- Here-document vẫn là **source code nằm trong script**, không phải API bảo toàn dữ liệu arbitrary bytes.

Đây là giải pháp tốt cho **khối text/script tĩnh**, không phải lý do ghép dữ liệu user thành shell code.

## 28. `source` và toán tử dot `.`

Trong Bash:

```bash
source ./settings.sh
```

thường nạp file trong **shell hiện tại**.

POSIX sh hỗ trợ toán tử dot:

```sh
. ./settings.sh
```

### Điều phải nhớ

- `. ./settings.sh` có thể thay variables, functions, options và cwd của shell hiện tại.
- **Nội dung file được thực thi như code**, không chỉ parse như key/value data.
- Nếu đường dẫn không có `/`, cách tìm file qua PATH có thể khác theo shell.
- Dùng đường dẫn có slash rõ khi không muốn phụ thuộc search PATH.
- Không source file do user không tin cậy kiểm soát.
- File `.sh` được source phải dùng dialect mà **shell đang source** hỗ trợ.

Một file chứa Bash arrays không trở nên portable chỉ vì bạn đổi từ `source` sang `.`.

## 29. Định nghĩa function: tránh từ khóa `function`

Bash có thể viết:

```bash
function greet {
    printf 'Hello\n'
}
```

POSIX sh:

```sh
greet() {
    printf 'Hello\n'
}
```

### Những chú ý

- Function name phải tuân cú pháp shell target.
- Không dùng reserved word làm tên function.
- Hành vi variable scope và positional parameters khi gọi function cần được kiểm tra theo shell.
- `return` dùng trả status trong function hoặc file đang dot-source theo ngữ cảnh được hỗ trợ.
- Một function gọi external command có thể thay đổi `$?`; thu status đúng lúc.
- Không dùng `function` keyword nếu target không bảo đảm extension.

**Thay từ khóa `function` là bước dễ; xử lý variables bên trong mới thường khó.**

## 30. `local` rất phổ biến nhưng không nên coi là POSIX sh baseline

Bash:

```bash
greet() {
    local message=$1
    printf '%s\n' "$message"
}
```

Nhiều shell ngoài Bash cũng có `local`, nhưng **đừng mặc định mọi `/bin/sh` target đều hỗ trợ cùng semantics**.

### Phương án không dựa `local`

- Truyền arguments qua positional parameters trong function.
- Dùng subshell khi cần cô lập side effects:

```sh
show_value() (
    value=$1
    printf '%s\n' "$value"
)
```

Cú pháp function body subshell `name() ( ... )` có thể được hỗ trợ trong POSIX shells, nhưng khi cần tối đa tính rõ ràng, dùng braces rồi một subshell trong thân function:

```sh
show_value() {
    (
        value=$1
        printf '%s\n' "$value"
    )
}
```

**Giới hạn:** Subshell không trả lại variable changes cho caller; đây là khác biệt quan trọng, có thể đúng hoặc sai theo contract. Không chuyển mọi function sang subshell chỉ để tránh `local` nếu cần cập nhật trạng thái của shell cha.

## 31. `declare`, `typeset`, `readonly` và `export`

Bash:

```bash
declare -i count=0
declare -A map
typeset -a values
```

không phải tập lệnh khai báo chung của POSIX sh baseline.

Những cú pháp shell portable hơn cho trường hợp đơn giản:

```sh
name=example
readonly name
export APP_MODE=production
```

### Cẩn thận

- `readonly` và `export` là shell builtins, nhưng cách kết hợp assignment, scope và error behavior cần theo target.
- `declare -i` có arithmetic-assignment behavior riêng, không thể thay bằng `readonly`.
- `declare -A` không có POSIX map tương đương.
- `typeset` có ở nhiều shell nhưng options/semantics không thống nhất.
- Bash `declare` inside function có local-scoping behavior cần biết, không giống global assignment.

**Không sửa code bằng thay tên builtin 1:1 nếu bản chất dữ liệu khác nhau**.

## 32. `read` portable: dùng `IFS= read -r`

Một mẫu POSIX shell để đọc các dòng text:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=<%s>\n' "$line"
done < input.txt
```

### Vì sao mẫu này hữu ích?

- `IFS=` tránh loại bỏ leading/trailing whitespace theo cách tách field mặc định.
- `-r` ngăn `read` dùng backslash để escape ký tự tiếp theo.
- `|| [ -n "$line" ]` xử lý dòng cuối không có newline, tùy contract.
- Redirect ở **cả vòng while**, tránh pipeline subshell làm mất biến được cập nhật.

### Giới hạn

- `input.txt` là path tĩnh minh họa; khi là dữ liệu động, cần quote và validate path.
- Shell variable không thể giữ NUL byte.
- Newline dùng làm record delimiter nên không thể biểu diễn một record chứa newline mà không có framing khác.
- `read -r` không hỗ trợ mọi options của Bash `read`.

## 33. Các options `read` cần nhận diện

Bash hỗ trợ những options như:

```bash
read -p "Name: " name
read -t 5 answer
read -n 1 key
read -a fields
read -d '' item
```

Không được giả định chúng tồn tại hoặc giống semantics trong mọi POSIX sh target.

### Mẫu thay prompt đơn giản

```sh
printf 'Name: ' >&2

if IFS= read -r name; then
    printf 'Hello, %s\n' "$name"
else
    printf 'No input received\n' >&2
    exit 1
fi
```

### Không có bản thay thế chung cho mọi option

- Timeout input cần utility/API/runtime hỗ trợ, không phải mọi `read`.
- Đọc tới NUL byte khó thực hiện trong shell variable.
- Đọc một ký tự trong interactive terminal có thể cần terminal mode.
- Tách trường CSV/JSON không nên dựa trên `read -a` với IFS nếu format có escaping/quotes.

Khi nghiệp vụ phức tạp, ngôn ngữ xử lý dữ liệu chuyên dụng thường phù hợp hơn ép POSIX sh.

## 34. `mapfile`/`readarray` và vấn đề filenames

Bash:

```bash
mapfile -t lines < file.txt
```

đọc dòng vào array, không phải POSIX sh builtin.

### Nếu chỉ cần xử lý tuần tự

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < file.txt
```

Đây không tạo một danh sách truy cập ngẫu nhiên. Với những record chứa newline hoặc binary, cần một protocol khác.

### Không dùng `for f in $(find ...)`

Command substitution và word splitting phá filenames có space, tab, newline; pathname expansion có thể tiếp tục làm sai danh sách.

Đối với filenames bất kỳ, cân nhắc API filesystem trong Python/Go hoặc cơ chế NUL-delimited nếu **các công cụ mục tiêu đều hỗ trợ**. `find -print0`/`xargs -0` thường hữu ích nhưng không nên tự nhận là bắt buộc có trên mọi hệ POSIX cũ.

## 35. `echo -e` và `printf`: lỗi portability dễ gặp

Một số script viết:

```sh
echo -e "line1\nline2"
```

Cách xử lý `-e`, `-n` và backslash của `echo` khác nhau theo shell và implementation. Với output phải chính xác, ưu tiên:

```sh
printf 'line1\nline2\n'
```

Khi in dữ liệu tùy ý:

```sh
printf '%s\n' "$value"
```

**Không viết**:

```sh
printf "$value"
```

vì input bị dùng làm **format string**.

### Cẩn thận với Bash `%q`

Trong Bash:

```bash
printf '%q\n' "$value"
```

có thể in một cách quote theo cú pháp shell. `%q` không thuộc tập POSIX printf baseline. Thậm chí kết quả phù hợp Bash không có nghĩa phù hợp CMD/PowerShell hoặc một remote shell khác.

## 36. ANSI-C quoting `$'...'`

Bash hỗ trợ:

```bash
message=$'first\nsecond'
```

để diễn giải escape sequences trong string literal. Không mặc định cú pháp này được hỗ trợ bởi **mọi shell trong target set**, kể cả khi một số chuẩn/phiên bản shell mới có tính năng tương tự.

Phương án portable thường là:

```sh
message=$(printf 'first\nsecond')
```

nhưng **không hoàn toàn tương đương**: command substitution loại trailing newline; nếu cần giữ newline cuối, cần thiết kế khác.

### Bài học

Một phép chuyển cú pháp phải được kiểm tra **ngữ nghĩa đầu ra**. Đừng thay một extension bằng `$(...)` rồi bỏ qua mất newline, NUL hoặc exit status.

## 37. Globbing Bash: `nullglob`, `failglob`, `globstar`

Bash có:

```bash
shopt -s nullglob
shopt -s globstar
```

và những tính năng globbing như extended patterns khi bật `extglob`.

Các shell POSIX không bắt buộc có `shopt` hoặc cùng glob semantics.

### Khác biệt quan trọng

- Mặc định POSIX-style glob không match thường **giữ pattern literal**.
- `nullglob` có thể biến pattern không match thành **không có word**.
- `failglob` có thể làm không-match thành lỗi.
- `globstar` thay semantics của `**` theo cấu hình.
- Extended glob syntax có thể đòi bật option **trước khi shell parse** một cấu trúc function hoặc body; không chỉ trước khi chạy dòng.
- Shell khác có thể có glob features nhưng bật mặc định khác nhau.

**Đừng dựa vào kết quả của glob không match** mà chưa test target.

## 38. Xử lý glob không match khi dùng POSIX sh

Giả sử cần duyệt các file `.log` trong một directory:

```sh
for file in "$dir"/*.log; do
    [ -f "$file" ] || continue
    printf 'log=<%s>\n' "$file"
done
```

### Ý nghĩa

- `"$dir"` được quote để không tách phần directory.
- `*.log` để unquoted trong source vì cần pathname expansion có chủ đích.
- Nếu không match, nhiều POSIX shells giữ literal pattern; `[ -f "$file" ]` giúp skip.
- Nếu match một directory có tên `.log`, `-f` sẽ skip; nếu cần tất cả object thì chọn test khác.
- Không phải xử lý filenames tùy ý nếu directory khác có symlink/race/permission restrictions; phải xem policy.

Không dùng `ls "$dir"/*.log` rồi parse output để duyệt filenames có spaces/newline.

## 39. Extended glob và syntax có thể fail ngay khi parse

Trong Bash, các dạng pattern mở rộng như:

```text
@(red|blue)
!(tmp)
+(item)
```

có thể được dùng khi `extglob` hỗ trợ/bật.

Với target POSIX sh, các ký tự `(`, `)` hoặc `|` trong vị trí này có thể bị parser xem là **shell syntax**, không phải pattern.

### Lựa chọn portable

- Dùng `case` với các nhánh:

```sh
case $color in
    red | blue) printf 'accepted\n' ;;
    *)          printf 'rejected\n' ;;
esac
```

- Nếu logic quá phức tạp, dùng parser/pattern engine phù hợp.
- Không coi `extglob` và regular expression là một loại pattern giống nhau.

Đưa một extended glob vào shell không hỗ trợ có thể làm script fail ở **bước parse**, trước khi bất kỳ kiểm tra feature detection nào chạy.

## 40. `pipefail`: cần định nghĩa theo tập shell/version

Trong Bash:

```bash
set -o pipefail
```

thay cách xác định exit status tổng của pipeline khi stage trước stage cuối thất bại.

**Quan trọng:** Hỗ trợ và semantics của `pipefail` khác nhau giữa các shell/phiên bản/chuẩn. Một số shells hiện đại hỗ trợ, một số POSIX sh deployments không hỗ trợ hoặc chưa hỗ trợ. Vì vậy, nếu target là “chạy trên `/bin/sh` của các môi trường xác định”, **đừng mặc định `set -o pipefail` luôn hoạt động** chỉ vì Bash có nó.

### Hai cách tổ chức

1. Nếu **Bash được bảo đảm**: dùng `set -o pipefail` khi phù hợp và kiểm tra status đúng.
2. Nếu cần sh portable: tránh pipeline quan trọng chứa nhiều failure points; có thể chạy từng stage có kiểm tra và dùng file/temp được quản lý, hoặc thu status bằng cơ chế ứng dụng khác.

**Không bỏ qua lỗi của producer chỉ vì command cuối in ra output.**

## 41. Pipeline và subshell: biến có thể “biến mất”

Một pattern:

```sh
count=0
producer | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'count=%s\n' "$count"
```

Kết quả có thể khác theo shell/optimization: nhiều shells chạy loop ở **subshell**, nên `count` trong parent vẫn `0`.

Bash có options/điều kiện như `lastpipe` làm thay đổi một số trường hợp, nhưng **không nên dựa vào đó khi muốn portable sh**.

### Mẫu đọc file có redirect trực tiếp

```sh
count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < input.txt

printf 'count=%s\n' "$count"
```

Không có pipeline bọc loop, nên trong điều kiện bình thường biến có thể được cập nhật trong shell đang chạy loop.

### Với producer không phải file

Cần thiết kế giao thức và cách thu trạng thái producer. Dùng process substitution chỉ để giữ biến là quay lại Bash extension.

## 42. `PIPESTATUS` là Bash-specific state

Trong Bash:

```bash
producer | consumer
printf 'stage statuses: %s\n' "${PIPESTATUS[*]}"
```

**Đoạn trên có một lỗi logic tiềm ẩn:** `PIPESTATUS` được cập nhật sau mỗi foreground pipeline/command; nếu chạy `printf` trước khi lấy snapshot, thông tin về pipeline ban đầu có thể đã bị thay.

### Mẫu đúng trong Bash

```bash
producer | consumer
statuses=("${PIPESTATUS[@]}")

printf 'producer=%s consumer=%s\n' \
    "${statuses[0]}" "${statuses[1]}"
```

Đây là mã **Bash**, không phải POSIX sh.

Nếu target không có `PIPESTATUS`, không thể thay bằng `$?` rồi suy status của tất cả stages. `$?` là một số phản ánh pipeline theo rule của shell/options, không chứa mảng stage statuses.

## 43. Redirection shortcuts của Bash

Bash hỗ trợ các cách viết:

```bash
command &> combined.log
command &>> combined.log
command 2>&1 | consumer
```

Trong POSIX sh baseline, cách viết rõ khi redirect stdout và stderr vào cùng file:

```sh
command > combined.log 2>&1
```

Để append:

```sh
command >> combined.log 2>&1
```

### Vì sao thứ tự quan trọng?

```sh
command 2>&1 > output.txt
```

không đồng nghĩa:

```sh
command > output.txt 2>&1
```

Shell xử lý redirections theo thứ tự; stdout/stderr có thể đi tới đích khác. Đây là **vấn đề semantics**, không chỉ tương thích cú pháp.

Bash còn có `|&` để pipe cả stdout và stderr; trong POSIX shell, có thể dùng:

```sh
command 2>&1 | consumer
```

Nhưng cần kiểm tra status và semantics merge streams như một phần contract.

## 44. `select`, `coproc` và interactive helpers

Bash và một số shells khác hỗ trợ:

```bash
select choice in one two three; do
    printf 'selected=%s\n' "$choice"
    break
done
```

hoặc `coproc` để giao tiếp với background process bằng file descriptors.

Những tính năng này **không thuộc tập tối thiểu của POSIX sh baseline**.

### Khi chuyển code

- Với menu rất đơn giản, dùng `printf` + `read` + `case`.
- Với protocol tương tác, cân nhắc application runtime có I/O API.
- Với coprocess/IPC phức tạp, dùng pipe/socket/process APIs được target hỗ trợ.
- Không tự dựng FIFO cố định trong `/tmp` mà không có ownership, cleanup và lock.
- Không giả định terminal có sẵn trong CI.

**Giữ Bash hoặc chuyển sang ngôn ngữ phù hợp** có thể an toàn và dễ bảo trì hơn viết lại một coprocess bằng mẹo shell ít người hiểu.

## 45. `wait -n`, `read -t` và `timeout` là ba chuyện

Trong Bash, `wait -n` cho phép chờ một child phù hợp hoàn thành theo semantics của Bash version. `read -t` dùng timeout đọc input, không thuộc POSIX `read` baseline.

Còn:

```sh
timeout 10 command
```

thường là **external utility** (ví dụ GNU coreutils), không phải Bash syntax. Nó không mặc định tồn tại trên mọi macOS/BSD image.

### Bài học

Một lệnh nhìn giống “shell builtin” có thể thực ra là chương trình ngoài. Kiểm tra:

```sh
command -v timeout
```

chỉ cho biết cách command được phân giải trong shell hiện tại, không chứng minh portable hoặc trusted.

Khi timeout/parallel orchestration là yêu cầu quan trọng, dùng scheduler/runtime APIs phù hợp target set.

## 46. Traps và các sự kiện đặc thù Bash

POSIX sh có `trap` cho signals và những ngữ cảnh đặc biệt theo chuẩn. Bash còn có các traps/hành vi như `ERR`, `DEBUG`, `RETURN` với điều kiện riêng, và options ảnh hưởng inheritance.

### Không viết như thể mọi shell hiểu giống Bash

```bash
trap 'printf "failed\n" >&2' ERR
```

không thuộc hợp đồng portable POSIX sh chung cho mọi target.

Một POSIX-style cleanup:

```sh
cleanup() {
    rc=$?
    trap - 0
    printf 'cleanup (rc=%s)\n' "$rc" >&2
    exit "$rc"
}

trap 'cleanup' 0
```

Đây là **khung minh họa**, chưa dọn file thực. Với production, cleanup chỉ được xóa tài nguyên đã tạo trong vùng được kiểm soát; không xóa output đã publish và không chạm path chưa validate.

### Signal và crash

Không trap nào chạy khi process bị `SIGKILL` hoặc mất điện. Portability của traps còn là **vấn đề lifecycle**, không chỉ syntax.

## 47. `set -e` không phải giải pháp portable cho mọi lỗi

Cú pháp:

```sh
set -e
```

có trong POSIX shell, nhưng **hành vi `errexit` trong nhiều ngữ cảnh điều khiển luồng rất phức tạp** và có khác biệt giữa shells.

Ví dụ:

```sh
set -e
do_work
rc=$?
```

có thể không bao giờ chạy tới việc lấy `rc` khi `do_work` fail.

### Mẫu rõ ràng

```sh
if do_work; then
    rc=0
else
    rc=$?
fi
```

Hàm `do_work` ở đây là placeholder cho một tác vụ thực. Mẫu `if` cho phép xử lý status chủ đích, nhưng functions và substitutions **bên trong** `do_work` vẫn cần được thiết kế đúng.

Đừng nghĩ thêm `set -euo pipefail` vào `#!/bin/sh` là công thức universal: `pipefail` không có ở mọi target, còn `-e`/`-u` có semantics cần kiểm thử.

## 48. `$BASH_SOURCE` và cách tìm directory script

Trong Bash:

```bash
script_dir=${BASH_SOURCE[0]}
```

dựa vào **Bash array variable**, không có trong POSIX sh baseline.

Một pattern POSIX-style thường dùng khi script được **thực thi như file** là suy từ `$0`, nhưng `$0` có thể là:

- Path tương đối.
- Tên command được tìm trên PATH.
- Tên do caller đặt.
- Khác khi code được dot-source.
- Không phản ánh symlink target thực.

### Kết luận

Không có một công thức một dòng POSIX sh bảo đảm luôn tìm **real physical source file directory** dưới mọi cách gọi, symlink và shell sourcing. Hãy:

- Định nghĩa rõ script được **execute** hay **source**.
- Nếu file data là input của chương trình, cho caller cung cấp path.
- Nếu deployment quản lý script/data cùng nơi, cung cấp absolute directory từ launcher/config.
- Nếu cần resolve symlinks phức tạp, dùng API path của runtime.
- Không thay `$BASH_SOURCE` bằng `$0` rồi tự tuyên bố hoàn toàn tương đương.

## 49. Biến Bash-specific cần chú ý

Những tên thường báo hiệu phụ thuộc Bash hoặc tính năng ngoài POSIX sh baseline:

```text
BASH_VERSION
BASH_VERSINFO
BASH_SOURCE
BASH_LINENO
FUNCNAME
BASH_REMATCH
BASHPID
PIPESTATUS
BASHOPTS
SHELLOPTS
EPOCHSECONDS
```

### Cảnh báo quan trọng

- Không phải mọi biến có mặt trên mọi phiên bản Bash.
- Những shell khác có thể có biến tương tự nhưng khác ý nghĩa.
- `LINENO`, `RANDOM` hoặc một số tên quen thuộc có lịch sử/tiêu chuẩn hóa đa dạng; không phân loại tuyệt đối chỉ dựa vào tên.
- Sự tồn tại của `BASH_VERSION` trong environment không chứng minh script đang **được Bash thực thi** nếu biến bị kế thừa/gán tùy ý.
- `$0` không cho phép suy interpreter một cách hoàn toàn đáng tin.

Nếu yêu cầu Bash, **gọi Bash có chủ đích và kiểm tra tính năng cần thiết**, không dùng biến tên tương tự làm chứng nhận bảo mật.

## 50. Feature detection phải chạy trước cú pháp không hỗ trợ

Một script bắt đầu:

```sh
if command -v bash >/dev/null 2>&1; then
    # ...
fi
```

không làm những Bash-only syntax ở **bên ngoài** nhánh thành portable.

Nếu `/bin/sh` parser gặp:

```bash
files=("a" "b")
```

trước khi thực thi branch condition, nó có thể lỗi cú pháp, nên check “có Bash không” không giúp gì.

### Cách tổ chức đúng

1. **Launcher POSIX sh nhỏ**, chỉ có cú pháp target hỗ trợ.
2. Launcher chọn Bash nếu được phép và tìm thấy executable tin cậy.
3. Launcher **exec Bash script riêng** (được đóng gói như file riêng).
4. Bash script có shebang, version requirement, tests rõ.

Ví dụ conceptual:

```sh
#!/bin/sh

if ! command -v bash >/dev/null 2>&1; then
    printf 'Bash is required but not available\n' >&2
    exit 127
fi

exec bash /opt/myapp/run-bash.sh "$@"
```

`/opt/myapp/run-bash.sh` là **file dự án đã cài**, không phải file cần tạo trong lab. Với target không có Bash, lựa chọn khác là fail sớm và báo requirement thay vì cố parse Bash code trong `sh`.

## 51. External utilities: nhóm lỗi khác Bash extension

Một script `#!/bin/sh` vẫn có thể không portable do dùng các utilities không giống nhau:

| Lệnh/option | Vấn đề thường gặp | Cách xử lý |
| --- | --- | --- |
| `sed -i` | GNU/BSD khác cách khai báo backup suffix. | Dùng temp + transform + atomic publication theo policy. |
| `grep -P` | Perl-compatible regex không có ở mọi `grep`. | Dùng `grep -E` nếu đủ, hoặc runtime regex có contract. |
| `find -printf` | GNU find extension. | Dùng `find -exec`/API và format phù hợp. |
| `readlink -f` | Không mặc định cùng behavior trên macOS/BSD. | Dùng runtime path API hoặc test implementation. |
| `stat -c` | GNU/BSD dùng options/format khác. | Viết OS adapter có kiểm tra version. |
| `date -d` | GNU date option. | Dùng runtime date/time library. |
| `xargs -r` | Không phải option universally supported. | Chọn cách xử lý empty input có contract. |
| `sort -V` | Version sort là extension trên nhiều hệ. | Dùng version comparison library. |
| `mktemp -d` | Phổ biến nhưng không phải bảo đảm trong mọi tập POSIX sh cực tiểu. | Kiểm tra utility trong contract/deployment. |
| `timeout` | Có trên nhiều Linux, không mặc định trên mọi macOS. | Scheduler/runtime timeout phù hợp. |

**Đừng gộp mọi thứ thành “Bash-only”.** Phân loại chính xác giúp sửa đúng tầng: đổi shell grammar, thêm dependency GNU utility, hoặc viết adapter portable cho utility.

## 52. `sed -i`: ví dụ một câu lệnh parse được nhưng không portable

Một dòng:

```sh
sed -i 's/old/new/g' config.txt
```

có thể **parse hoàn hảo** trong `dash`, vì parser sh chỉ thấy một executable với arguments. Nhưng cách `-i` xử lý suffix và arguments khác nhau theo GNU/BSD implementations.

### Nếu cần chỉnh file quan trọng

- Đọc nội dung bằng API parser đúng định dạng.
- Tạo output mới trong temp file do chương trình sở hữu.
- Validate trước khi thay.
- Dùng publish/replace thích hợp với filesystem.
- Bảo toàn owner/mode/ACL nếu contract yêu cầu.
- Kiểm soát concurrency và rollback.
- Không xem `sed -i` là transaction an toàn.

`sh -n` không thể phát hiện sai khác này vì nó **không kiểm tra semantics của `sed`**.

## 53. `echo`, `test`, `printf` cũng cần test behavior

Ngay cả khi một tên utility/builtin thuộc tập POSIX, vẫn có điểm khác:

- `echo`: `-n`, backslash, cách xử lý option không nhất quán trong nhiều môi trường.
- `test`/`[`: lỗi khi arguments rỗng nếu unquoted, khác biệt với một số extensions như `==`.
- `printf`: cần cố định format, dùng `%s` cho data, kiểm tra `%b` và encoding theo contract.
- `command -v`: có thể trả alias/function/builtin, không chỉ binary file path.
- `read`: IFS, backslash, EOF và shell variable limitations.
- `trap`: signal names, EXIT behavior và cleanup lifecycle.

### Nguyên tắc

**Có tên trong chuẩn không có nghĩa mọi cách sử dụng là an toàn.** Kiểm tra cả options, operands, data shape và status trên target shells.

## 54. Một script POSIX sh tự chứa để làm mẫu

Ví dụ nhận một nhãn và đọc các dòng text từ stdin. Nó **không đụng file**, phù hợp lab:

```sh
#!/bin/sh
set -u

usage() {
    printf 'Usage: %s LABEL\n' "$0" >&2
    exit 2
}

[ "$#" -eq 1 ] || usage

label=$1

case $label in
    '' | *[!A-Za-z0-9_-]*)
        printf 'LABEL must contain only ASCII letters, digits, _ or -\n' >&2
        exit 2
        ;;
esac

count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
    printf '%s-%s: %s\n' "$label" "$count" "$line"
done

printf 'count=%s\n' "$count"
```

### Các lựa chọn có chủ đích

- Không dùng arrays, `[[ ... ]]`, `((...))`, here-string hoặc `mapfile`.
- `case` kiểm tra một **nhãn nghiệp vụ**; không phải bộ lọc bảo mật chung cho mọi text/filename.
- Dữ liệu text được nhận qua stdin, không được đưa vào shell source.
- `IFS= read -r` giữ spaces và backslashes.
- `$((...))` là POSIX arithmetic expansion.
- Chương trình hoạt động theo dòng; **không** hỗ trợ record chứa NUL hoặc framing khác.
- Với một input stream rất lớn, counter có thể gặp giới hạn số nguyên theo shell.

**Chưa kiểm thử là chưa chứng minh portable.** Dùng syntax checker và runtime matrix với chính các shells mục tiêu.

## 55. Khi nào cố ý dùng Bash là hợp lý?

Nếu workflow yêu cầu:

- Associative arrays.
- Regex captures trong `BASH_REMATCH`.
- `mapfile`/`readarray`.
- Process substitution và nhiều streams.
- `PIPESTATUS` từng stage.
- Nhiều thao tác string transformation.
- Bash-specific shell integration.
- Khả năng chạy đã được kiểm chứng trên một Bash version cụ thể.

thì **chọn Bash làm dependency** có thể rõ ràng và ít lỗi hơn ép mọi thứ vào POSIX sh.

### Contract Bash mẫu

```text
Interpreter: Bash >= 4.4
Invocation: execute using bash, not sh
Platform: Linux distributions validated in CI
Shell features: arrays, [[ ]], mapfile, pipefail
External programs: specified separately
Test matrix: Bash min supported version + newer maintained version
```

Không ghi `#!/bin/sh` chỉ vì extension file là `.sh`; phần mở rộng `.sh` **không xác định dialect**.

## 56. Một script Bash rõ ràng về dependency

Ví dụ dành cho Bash có arrays:

```bash
#!/usr/bin/env bash
set -u

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi

files=("a b.txt" "report.csv")

for file in "${files[@]}"; do
    printf 'file=<%s>\n' "$file"
done
```

### Điều nó làm đúng

- Shebang công bố Bash.
- Có version guard cho tính năng đang dùng.
- Array giữ từng argument riêng.
- Không tự nhận portable POSIX sh.

### Điều nó **chưa** bảo đảm

- Bash được tìm ở PATH có nguồn tin cậy.
- Bash 4+ được cài trên mọi host.
- `BASH_VERSINFO` có thể dùng để bảo vệ **cú pháp parse** khi script bị chạy bằng `sh` (không thể).
- Quyền đọc/ghi filesystem và các external utilities phù hợp.
- Hành vi security của toàn ứng dụng.

**Công bố dependency rõ ràng là một cách đạt portability trong tập mục tiêu đã chốt.**

## 57. `ShellCheck` giúp phát hiện vấn đề nhưng không thay runtime

ShellCheck có thể phân tích shell script theo dialect được khai báo:

```sh
shellcheck -s sh script.sh
```

khi mục tiêu là POSIX sh, hoặc:

```sh
shellcheck -s bash script.sh
```

khi Bash là interpreter được công bố.

### Cần biết

- ShellCheck phải được **cài và dùng phiên bản hỗ trợ phân tích mong muốn**.
- Nó dựa trên static analysis, không quan sát mọi execution path.
- Có thể báo những Bash extensions không hợp lệ trong `sh` và nhiều lỗi quoting.
- Một số cảnh báo là false positives hoặc cần giải thích thiết kế.
- `-s sh` không bảo đảm `sed`, `find`, `stat` là bản phù hợp OS.
- Mã exit của ShellCheck phản ánh kết quả analysis, không chứng minh script đã chạy đúng.

**Không tắt tất cả cảnh báo để CI xanh**. Nếu suppress, ghi lý do và phạm vi cụ thể.

## 58. `checkbashisms` và `shfmt`: dùng đúng mục đích

Có thể gặp những công cụ bổ sung:

- **`checkbashisms`** (thường đi cùng gói devscripts trên một số distro): tìm pattern ngoài POSIX sh.
- **`shfmt`**: format shell và có chế độ parser language như POSIX để hỗ trợ kiểm tra cú pháp.
- **`shellcheck`**: static analysis chú trọng dialect và lỗi script.
- **`dash -n` / shell `-n`**: syntax parser của shell target.

### Giới hạn

- `checkbashisms` dùng heuristic; không phải formal proof.
- `shfmt` parse thành công không chứng minh runtime behavior đúng trên mọi shell.
- Formatter có thể thay đổi style; không chạy autoformat toàn repo nếu không được giao quyền.
- Chạy checker theo shell target; Bash linter sẽ không tự cảnh báo rằng bạn muốn POSIX.
- Những code được tạo động qua `eval`/shell command strings khó được static tools kiểm tra đầy đủ.
- External utility options vẫn cần OS-level testing.

**Một checker là lớp phản hồi, không phải giấy chứng nhận portability toàn hệ thống.**

## 59. Kiểm tra syntax trên nhiều shell

Ví dụ các lệnh **chỉ parse, không chạy script** khi shell/tool đã có:

```sh
sh -n ./script.sh
bash -n ./script.sh
dash -n ./script.sh
```

### Phải diễn giải đúng kết quả

- `bash -n PASS` chứng minh Bash parser chấp nhận cú pháp ở phiên bản đó.
- `dash -n FAIL` có thể chỉ ra Bash-only syntax hoặc lỗi shell khác.
- `dash -n PASS` **không** chứng minh mọi builtin options, command lookup và external tools sẽ chạy.
- `sh -n` phụ thuộc hiện tại `/bin/sh` là shell nào.
- Một source file được `.`/`source` trong môi trường thật có thể được parse theo ngữ cảnh khác.

Nếu máy không cài `dash`, **không tự thay hệ thống**; dùng runner/container hỗ trợ theo project policy để kiểm tra target.

## 60. Runtime matrix cần kiểm tra output và status

Một ma trận ví dụ:

| Môi trường | Syntax | Runtime | Edge cases |
| --- | --- | --- | --- |
| Debian/Ubuntu `/bin/sh` = dash ở image đã xác minh | `dash -n` | Gọi script với dữ liệu mẫu. | Empty arguments, spaces, EOF. |
| Alpine BusyBox ash | Parser ash | Test trong Alpine image được pin. | Read behavior, utility limitations. |
| macOS shell target | Parser trên runner macOS | Test toolchain thực. | BSD utilities, PATH, encoding. |
| Bash minimum supported version | `bash -n` | Test Bash features và version guard. | Arrays, globs, status. |
| Bash newer maintained version | `bash -n` | Regression test. | Future behavior/change. |

### Mọi test phải kiểm tra

- Standard output và standard error.
- Exit code theo contract.
- Có tạo file sai hoặc side effect không.
- Working directory và environment.
- Empty string, spaces, quote, tab, newline.
- Non-ASCII/Unicode khi phù hợp.
- Path không tồn tại và permission errors.
- Pipelines, traps và cleanup khi lỗi.
- External utilities thực có trên target không.

Không kết luận từ **một lần chạy thành công** rằng script portable với mọi data shape.

## 61. Lab 1 — Quan sát interpreter, không sửa hệ thống

Trong terminal được phép:

```sh
printf 'SHELL=%s\n' "${SHELL-<unset>}"
printf 'PATH=%s\n' "${PATH-<unset>}"

command -v sh
command -v bash
command -v dash
```

### Phân tích

- `$SHELL` thường mô tả shell login/user preference, **không phải chứng nhận interpreter của process hiện tại**.
- `command -v` có thể tìm command/builtin/function theo shell, không chứng minh version/trust.
- Không có `dash` trên máy **không có nghĩa** target set không thể bao gồm dash.
- Không chạy `sudo`, đổi symlink hay cài package chỉ để hoàn thành lab.

**Mục tiêu:** hiểu target set phải được viết rõ, không suy từ cấu hình một laptop.

## 62. Lab 2 — Parse sự khác biệt `[[ ... ]]`

Một đoạn Bash:

```bash
[[ "ready" == "ready" ]] && printf 'OK\n'
```

Một đoạn POSIX sh:

```sh
[ "ready" = "ready" ] && printf 'OK\n'
```

### Câu hỏi

- Vì sao đoạn đầu có thể lỗi trên `/bin/sh`?
- Đoạn thứ hai có cần khoảng trắng quanh `[` và `]` không?
- Vì sao không thay `==` bằng `=` nếu bên trong `[[...]]` đang dùng glob pattern?

**Đáp án:** `[[ ]]` không phải POSIX sh baseline; `[`/`]` là arguments tách bằng whitespace; pattern matching của `[[...]]` cần chuyển bằng `case` hoặc logic phù hợp, không chỉ so string.

## 63. Lab 3 — So số học với exit code

Trong Bash:

```bash
n=0

if (( n++ )); then
    printf 'expression true\n'
else
    printf 'expression false (even though n changed)\n'
fi

printf 'n=%s\n' "$n"
```

Với POSIX sh:

```sh
n=0
n=$((n + 1))

if [ "$n" -eq 1 ]; then
    printf 'incremented\n'
fi
```

### Kết luận

`(( n++ ))` và `n=$((n + 1))` khác cả **syntax** lẫn **exit-status semantics**. Không “fix” bằng cách thay vài ký tự rồi bỏ qua `set -e` và logic rẽ nhánh.

## 64. Lab 4 — Dùng positional parameters thay array

Bash:

```bash
items=("one item" "two")
printf 'Bash item: <%s>\n' "${items[@]}"
```

POSIX sh:

```sh
set -- "one item" "two"

for item in "$@"; do
    printf 'sh item: <%s>\n' "$item"
done
```

### Quan sát

- Hai phần tử có ranh giới rõ.
- Không chia `"one item"` thành hai words.
- Nếu bạn muốn giữ positional parameters cũ, phải tổ chức scope/function hoặc lưu logic trước khi `set --`.
- Đây là thay thế cho **danh sách tuần tự**, không tương đương map hoặc random-access array.

## 65. Lab 5 — `case` thay pattern match Bash

Bash:

```bash
filename="report-final.csv"

if [[ $filename == *.csv ]]; then
    printf 'CSV\n'
fi
```

POSIX sh:

```sh
filename="report-final.csv"

case $filename in
    *.csv) printf 'CSV\n' ;;
    *)     printf 'NOT CSV\n' ;;
esac
```

### Bài tập thêm

Cho filename `report.csv.bak` và `.csv`, hãy dự đoán nhánh match.

**Đáp án:** `report.csv.bak` **không** kết thúc bằng `.csv`; `.csv` có suffix `.csv` nên có thể match theo shell pattern. Nếu muốn cấm filename trống hoặc hidden files, thêm **quy tắc nghiệp vụ riêng**.

## 66. Lab 6 — Đọc dòng cuối không có newline

Đoạn shell dùng một nguồn data vô hại, không tạo file:

```sh
printf '%s\n' 'one' 'two' |
    while IFS= read -r line; do
        printf 'line=<%s>\n' "$line"
    done
```

Mẫu này dùng pipeline, nên variable changes trong loop **không nên được kỳ vọng truyền ngược về shell cha** trên mọi target.

### Bài học

- `IFS= read -r` portable cho đọc dòng text.
- Mỗi command đọc dữ liệu; không cần Bash `mapfile`.
- Pipeline và shell variable scoping là hai vấn đề riêng.
- Nếu cần giữ `count` bên ngoài loop, dùng input file với `done < file` hoặc thiết kế khác.
- Không dùng bài lab để suy tính di động của mọi external command.

## 67. Lab 7 — Nhận diện Bash vs GNU/BSD

Phân loại:

| Cấu trúc | Nhóm vấn đề |
| --- | --- |
| `[[ "$x" == ready ]]` | Shell grammar/conditional extension. |
| `files=(a b)` | Bash array syntax. |
| `sed -i` | External utility options GNU/BSD. |
| `grep -P` | External regex utility feature. |
| `$(command)` | POSIX shell command substitution. |
| `readlink -f` | External utility behavior/availability. |
| `for ((i=0;i<3;i++))` | Bash arithmetic loop syntax. |
| `printf '%s\n' "$x"` | POSIX-compatible text output pattern. |
| `shopt -s globstar` | Bash builtin/option. |
| `date -d` | GNU-style date option, not Bash syntax. |

**Bài học:** Không chỉ hỏi “có lỗi khi chạy bằng sh không?”, mà hỏi **lỗi thuộc tầng nào** để sửa đúng.

## 68. Lab 8 — Thiết kế một refactor

Bạn gặp Bash snippet:

```bash
declare -a files=("first file.txt" "second.txt")

for file in "${files[@]}"; do
    [[ -f $file ]] && printf '%s\n' "$file"
done
```

Yêu cầu mới: chạy trên POSIX sh với **danh sách nhỏ cố định**.

Một đáp án:

```sh
set -- "first file.txt" "second.txt"

for file in "$@"; do
    if [ -f "$file" ]; then
        printf '%s\n' "$file"
    fi
done
```

### Điều không được bỏ qua

- Nếu danh sách được tạo động và cần truy cập ngẫu nhiên, positional parameters có thể không phù hợp.
- Nếu file không tồn tại, snippet skip; xem đây có phải lỗi cần báo không.
- Nếu tên file là input không tin cậy, vẫn cần quyền và validation.
- Không cần xóa Bash khỏi target nếu nhóm vẫn chấp nhận Bash và code có lợi ích rõ.

## 69. Lab 9 — Ma trận kiểm thử đề xuất

Chọn một snippet POSIX sh và ghi lại:

| Test | Shell A | Shell B | Shell C |
| --- | --- | --- | --- |
| Parser `-n` | Pass/Fail | Pass/Fail | Pass/Fail |
| Empty string input | Output/status | Output/status | Output/status |
| Spaces and quote | Output/status | Output/status | Output/status |
| Input thiếu newline | Output/status | Output/status | Output/status |
| Invalid number | Output/status | Output/status | Output/status |
| Missing external utility | Error branch | Error branch | Error branch |
| Cleanup after failure | State | State | State |

Điền kết quả **từ những shell thực có trong target**, không tự giả lập một target thành công. Trong bài học này chưa cần chạy lệnh nào thay file.

### Kết luận

Bộ test phải chứng minh **cả parse và behavior**. Một lệnh `sh -n` không kiểm tra output khi có spaces và không biết target có utility ngoài hay không.

## 70. Lab 10 — Quyết định giữ Bash hay chuyển POSIX sh

Ba tình huống:

**A.** Script 15 dòng chỉ dùng `[[ -f ]]` và `echo -e`, phải chạy trên BusyBox ash.

- Chuyển sang `[ -f ]` và `printf`, kiểm thử trong ash.

**B.** Script phức tạp dùng associative arrays, `mapfile`, regex captures, bắt buộc chạy trên Bash 5 đã được đóng gói.

- Giữ Bash, công bố version và shebang/launcher, linter target Bash; không hạ cấp vô ích.

**C.** Script `#!/bin/sh` gọi `sed -i` và `readlink -f`, chạy trên Linux/macOS.

- Sửa **external utility assumptions** theo OS, dù shell syntax có thể đã POSIX.

### Kết luận

Portability review là **quản lý ràng buộc và môi trường**, không phải chiến dịch loại bỏ tất cả Bash syntax.

## 71. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `Syntax error: "(" unexpected` ở `/bin/sh`. | Bash array/C-style loop/process substitution. | Xác định dialect, đổi script hoặc gọi Bash đúng. |
| `[[: not found`. | `[[ ]]` không được shell target hỗ trợ. | Dùng `test`/`case` phù hợp. |
| `source: not found`. | `source` không portable. | Dùng `. ./file` nếu file thực là code đúng dialect. |
| `Bad substitution` với `${x//a/b}`. | Bash parameter expansion. | Chọn operation POSIX hoặc Bash dependency. |
| `read: Illegal option -d`. | Bash `read -d` ngoài target. | Đổi data protocol/utility. |
| `shopt: not found`. | Bash glob option không có. | Bỏ phụ thuộc hoặc công bố Bash. |
| `set: Illegal option -o pipefail`. | Target shell/version không hỗ trợ. | Không giả định, chia stages và kiểm status. |
| Loop sau pipe không tăng counter. | Loop chạy trong subshell. | Redirection trực tiếp hoặc đổi thiết kế. |
| `BASH_SOURCE` rỗng/không có. | Script thực thi bởi shell khác. | Xác định invocation và dữ liệu path contract. |
| `declare: not found`. | Bash builtin không có. | Chọn cấu trúc dữ liệu khác hoặc dùng Bash. |
| `mapfile: not found`. | Không có Bash builtin. | Đọc tuần tự hoặc dùng parser khác. |
| `echo -e` in nguyên `-e`. | Khác semantics echo. | `printf` cố định format. |
| `for i in {1..3}` chỉ in literal. | Không có brace expansion. | Dùng `while` và `$((...))`. |
| `sed -i` lỗi chỉ trên macOS. | GNU/BSD option mismatch. | OS adapter/temp rewrite. |
| `grep -P` không được hỗ trợ. | External utility extension. | Chọn regex contract phù hợp. |
| `date -d` lỗi trên BSD/macOS. | GNU date extension. | Runtime date API. |
| `readlink -f` lỗi trên hệ đích. | Utility semantics khác. | Path API hoặc OS-specific adapter. |
| `bash -n` pass nhưng `dash` fail. | Cú pháp Bash-specific. | Lấy target set làm chuẩn. |
| `bash --posix` pass nhưng `dash` fail. | Bash vẫn cho một số extensions. | Test shell thực trong target. |
| CI chạy bằng `sh script.sh` dù shebang Bash. | Launcher override interpreter. | Sửa CI invocation. |
| Script parse được nhưng chọn `java` khác. | PATH/shim/profile khác. | Pin/kiểm tra executable và version. |
| Script lỗi trên filenames có space. | Unquoted expansion hoặc list dùng string. | `"$@"`, quote, API dữ liệu. |
| Script lỗi với newline trong filename. | Text-line protocol không phù hợp. | NUL-safe toolchain đã xác minh hoặc runtime filesystem API. |
| `set -e` kết thúc khi `(( n++ ))`. | Arithmetic command return status 1 ở giá trị 0. | Dùng gán `$((...))` và xử lý status rõ. |
| Script pass checker nhưng sai sản phẩm. | Static check không chứng minh business semantics. | Runtime test và review hợp đồng. |

## 72. Bài tập tự kiểm tra

### Bài 1 — Tập mục tiêu

**Hỏi:** Một cấu trúc có trong Bash có mặc nhiên sai khi script được công bố Bash 5 không?

**Đáp án:** Không. Nó chỉ sai với contract không hỗ trợ; Bash 5 đã chốt có thể dùng extension phù hợp.

### Bài 2 — `/bin/sh`

**Hỏi:** `#!/bin/sh` có bảo đảm interpreter Bash không?

**Đáp án:** Không. `/bin/sh` có thể là dash, ash hoặc shell khác theo OS.

### Bài 3 — Shebang

**Hỏi:** `sh script.sh` có bắt buộc tuân shebang `#!/usr/bin/env bash` của file không?

**Đáp án:** Không. Caller đã chọn `sh` làm interpreter.

### Bài 4 — Bash POSIX mode

**Hỏi:** `bash --posix -n` pass có chứng minh script chạy trên dash?

**Đáp án:** Không. Bash POSIX mode vẫn là Bash, không thay parser/runtime dash.

### Bài 5 — Conditional

**Hỏi:** `[[ -f "$file" ]]` thuộc POSIX sh baseline?

**Đáp án:** Không. Dùng `[ -f "$file" ]` hoặc `test -f "$file"` khi target yêu cầu.

### Bài 6 — Comparison

**Hỏi:** Operator equality portable trong POSIX `[ ... ]` là gì?

**Đáp án:** `=`, ví dụ `[ "$state" = ready ]`.

### Bài 7 — Pattern

**Hỏi:** `[[ $file == *.csv ]]` có thể chuyển sang construct POSIX nào?

**Đáp án:** Dùng `case $file in *.csv) ... ;; esac`.

### Bài 8 — Regex

**Hỏi:** `[[ $x =~ regex ]]` và `case` dùng cùng pattern language không?

**Đáp án:** Không. `=~` dùng regular expression theo Bash; `case` dùng shell pattern/glob.

### Bài 9 — Arithmetic

**Hỏi:** `$((x + 1))` có phải Bash-only như `((x++))` không?

**Đáp án:** Không. `$((...))` là POSIX arithmetic expansion; `((...))` command không thuộc POSIX sh baseline.

### Bài 10 — Increment

**Hỏi:** Vì sao `(( n++ ))` có thể làm `set -e` thoát khi n bắt đầu bằng 0?

**Đáp án:** Expression trả giá trị cũ 0 nên arithmetic command có thể trả status 1.

### Bài 11 — Brace

**Hỏi:** `{1..3}` có được POSIX sh yêu cầu expand thành `1 2 3` không?

**Đáp án:** Không. Dùng loop/arithmetic portable hoặc công bố Bash.

### Bài 12 — Indexed arrays

**Hỏi:** `files=("a b" c)` có chạy trên mọi POSIX sh không?

**Đáp án:** Không. Có thể dùng positional parameters với `set -- "a b" c` cho danh sách tuần tự.

### Bài 13 — Associative arrays

**Hỏi:** `declare -A` có thể yêu cầu Bash tối thiểu phiên bản nào theo quy ước phổ biến?

**Đáp án:** Bash 4 trở lên; phải chốt và kiểm tra version thực khi deployment.

### Bài 14 — `$@`

**Hỏi:** Vì sao `"$@"` hữu ích trong script portable?

**Đáp án:** Nó bảo toàn từng positional parameter như một argument riêng.

### Bài 15 — Parameter replacement

**Hỏi:** `${name//a/b}` có thuộc POSIX sh baseline không?

**Đáp án:** Không. Xác định thao tác dữ liệu tương đương hoặc giữ Bash.

### Bài 16 — Here-string

**Hỏi:** `command <<< "$text"` có portable POSIX sh không?

**Đáp án:** Không. Có thể dùng pipe/stdin, nhưng cần xem subshell và newline semantics.

### Bài 17 — Process substitution

**Hỏi:** `diff <(sort a) <(sort b)` thuộc tập POSIX sh baseline?

**Đáp án:** Không. Có thể dùng temp files được quản lý, pipeline/API khác hoặc giữ Bash.

### Bài 18 — Source

**Hỏi:** POSIX sh dùng lệnh nào để nạp source vào shell hiện tại?

**Đáp án:** Dùng `.` với đường dẫn rõ, ví dụ `. ./config.sh`, chỉ với source đáng tin.

### Bài 19 — Function

**Hỏi:** Cú pháp function POSIX-style là gì?

**Đáp án:** `name() { commands; }`, không cần keyword `function`.

### Bài 20 — `local`

**Hỏi:** Vì sao không mặc định `local` hỗ trợ giống nhau trên mọi `/bin/sh`?

**Đáp án:** Đây là feature/semantics không được bảo đảm trong target POSIX sh baseline của mọi implementation, dù nhiều shell có hỗ trợ.

### Bài 21 — `read`

**Hỏi:** Tại sao `IFS= read -r line` được ưu tiên khi đọc dòng text?

**Đáp án:** Nó tránh stripping whitespace bởi IFS và tránh backslash processing không mong muốn.

### Bài 22 — `mapfile`

**Hỏi:** Nếu chỉ cần xử lý tuần tự từng dòng mà target POSIX sh, thay `mapfile` bằng gì?

**Đáp án:** Vòng `while IFS= read -r line || [ -n "$line" ]; do ...; done < file`.

### Bài 23 — `echo`

**Hỏi:** Vì sao không dựa vào `echo -e` để xuất text chính xác?

**Đáp án:** `echo` xử lý `-e` và escapes khác nhau; dùng `printf` format cố định.

### Bài 24 — Globbing

**Hỏi:** `nullglob` có được POSIX sh baseline yêu cầu không?

**Đáp án:** Không. Thiết kế loop kiểm tra file/directory phù hợp hoặc giữ Bash.

### Bài 25 — Pipefail

**Hỏi:** Có được mặc định `set -o pipefail` hoạt động với mọi `#!/bin/sh` target không?

**Đáp án:** Không. Hỗ trợ phụ thuộc shell/version; xác định target và xử lý status của từng stage nếu cần.

### Bài 26 — Pipeline subshell

**Hỏi:** Vì sao counter sửa bên trong `producer | while read ...` có thể vẫn 0 bên ngoài?

**Đáp án:** Loop có thể chạy trong subshell; variable changes không quay lại parent.

### Bài 27 — Shell vs utility

**Hỏi:** `sed -i`, `date -d`, `readlink -f` là Bash extensions?

**Đáp án:** Không. Đây là **external utility/options** với portability GNU/BSD riêng.

### Bài 28 — Static check

**Hỏi:** `shellcheck -s sh` và `dash -n` pass có đủ chứng minh script portable không?

**Đáp án:** Không. Cần runtime tests, tool versions, environment và edge cases trên target shells.

### Bài 29 — BASH_SOURCE

**Hỏi:** Có thể thay `${BASH_SOURCE[0]}` bằng `$0` mà giữ đúng mọi tình huống source, symlink và PATH lookup không?

**Đáp án:** Không. `$0` có semantics khác; phải chọn path contract và cách gọi rõ.

### Bài 30 — Quyết định thiết kế

**Hỏi:** Khi một script dùng nhiều associative arrays và chỉ deploy trên Bash 5 do tổ chức quản lý, cách nào hợp lý?

**Đáp án:** Có thể giữ Bash, công bố interpreter/version và kiểm thử Bash; không cần ép POSIX sh nếu target không yêu cầu.

## 73. Checklist review tính di động

- [ ] Đã định nghĩa target shells, OS, architecture và minimum versions?
- [ ] Đã phân biệt **POSIX sh baseline** với “Bash đang có trên máy tôi”?
- [ ] Đã kiểm tra exact invocation: `sh`, `bash`, execute shebang hay source?
- [ ] Không thay symlink `/bin/sh` toàn hệ thống để chữa lỗi script?
- [ ] Nếu cần Bash, shebang/launcher và version guard rõ ràng?
- [ ] Nếu cần POSIX sh, không dùng `[[...]]`?
- [ ] Không dùng `((...))` command hoặc C-style loop ngoài contract?
- [ ] Dùng `$((...))` với integer validation phù hợp?
- [ ] Không dùng brace expansion `{1..3}` nếu target không hỗ trợ?
- [ ] Không dùng Bash indexed/associative arrays ngoài contract?
- [ ] Nếu dùng positional parameters, có giữ `"$@"`?
- [ ] Không dùng `${var//...}`, `${var:...}`, `${var,,}` ngoài contract?
- [ ] Không dùng indirect expansion `${!var}` rồi thay bằng `eval` không kiểm soát?
- [ ] Không dùng here-string `<<<` hoặc process substitution ngoài contract?
- [ ] Có phân biệt POSIX here-document với Bash-specific redirection?
- [ ] Có dùng `. ./file` thay `source` trong sh và chỉ source file tin cậy?
- [ ] Function definitions không phụ thuộc keyword `function`?
- [ ] Có kiểm tra `local`/`declare`/`typeset` theo target?
- [ ] Có dùng `IFS= read -r` và xử lý EOF khi cần?
- [ ] Không dùng `read -a/-d/-p/-n/-t` khi shell mục tiêu không hỗ trợ?
- [ ] Không dùng `mapfile`/`readarray` ở target POSIX sh?
- [ ] Không dựa vào `echo -e`/`echo -n` cho output chính xác?
- [ ] Có `printf '%s' "$data"` với format cố định?
- [ ] Không dùng Bash `%q` như encoder chung cho shell khác?
- [ ] Không dùng ANSI-C quoting `$'...'` khi target chưa xác nhận?
- [ ] Không dùng `shopt`, `extglob`, `nullglob`, `globstar` ngoài contract?
- [ ] Không dùng `[[ =~ ]]`/`BASH_REMATCH` ngoài Bash target?
- [ ] Đã kiểm tra `pipefail` theo shell/version thật?
- [ ] Có tránh dựa vào pipeline loop giữ variable trong shell cha?
- [ ] Không dùng `PIPESTATUS`, `coproc`, `select`, `wait -n` ngoài contract?
- [ ] Có tránh Bash-only `&>`/`&>>`/`|&` ở sh target?
- [ ] Có kiểm tra thứ tự stdout/stderr redirection?
- [ ] Có hiểu `set -e`/`set -u` và traps ở target?
- [ ] Không dùng Bash-specific `ERR`/`DEBUG`/`RETURN` traps ngoài contract?
- [ ] Không giả định `$BASH_SOURCE`/`BASH_VERSINFO` tồn tại trong sh?
- [ ] Đã kiểm tra external `sed`, `find`, `grep`, `date`, `stat`, `readlink` options?
- [ ] Có phân biệt GNU utility dependency với Bash dependency?
- [ ] Có kiểm tra `PATH`/runtime executable/version trong CI?
- [ ] Có xác định locale, encoding, timezone và `umask` khi ảnh hưởng output?
- [ ] Có bảo toàn spaces, quote, newline qua data protocol phù hợp?
- [ ] Không parse `ls` hoặc `for f in $(find ...)` để lấy arbitrary filenames?
- [ ] Có kiểm tra script bằng parser các shell target (`-n`)?
- [ ] Có chạy static analyzer với đúng dialect (`-s sh` hoặc `-s bash`)?
- [ ] Có chạy runtime tests trên mỗi shell/OS nằm trong target set?
- [ ] Tests có kiểm tra stdout, stderr, exit code và edge cases?
- [ ] Có test khi external utility không tồn tại hoặc trả nonzero?
- [ ] Có kiểm tra cleanup và permissions/side effects?
- [ ] Mọi suppress warning đều có lý do cụ thể?
- [ ] Khi không thể portable mà vẫn đúng nghiệp vụ, đã công bố dependency rõ?

## 74. Tài liệu tham khảo

Khi triển khai, đối chiếu tài liệu **đúng phiên bản của shell, OS và utilities**:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): tokenization, expansions, conditionals, functions, redirections và exit status.
2. [POSIX `test`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html): string/numeric comparisons.
3. [POSIX `read`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html): input fields, `-r` và IFS.
4. [POSIX `printf`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/printf.html): output format và escapes.
5. [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): `[[ ]]`, arrays, parameter expansion, `shopt`, pipelines và POSIX mode.
6. [ShellCheck](https://www.shellcheck.net/): lint shell dialects và cảnh báo quoting/portability.
7. [shfmt](https://github.com/mvdan/sh): shell parser/formatter và language modes.
8. [Debian `checkbashisms`](https://manpages.debian.org/testing/devscripts/checkbashisms.1.en.html): phát hiện các Bashisms trong script định hướng `/bin/sh`.
9. [Debian dash](https://manpages.debian.org/dash): syntax/builtins và behavior của dash.
10. [BusyBox ash](https://busybox.net/downloads/BusyBox.html): các applets/utilities và shell của BusyBox theo build.
11. [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/): external tools và những extensions của GNU utilities.
12. [The Open Group Base Specifications](https://pubs.opengroup.org/onlinepubs/9799919799/): phạm vi shell và utilities theo phiên bản chuẩn.

**Giới hạn:** Một số tính năng trước đây là shell extension có thể được hỗ trợ rộng hơn hoặc được chuẩn hóa trong phiên bản POSIX mới; điều này không tự khiến những deployment cũ hoặc shell builds hiện hữu hỗ trợ chúng. Khi nói “không thuộc POSIX sh baseline”, bài học nhắm đến **tập thực thi POSIX sh thực tế phải được kiểm thử**, không phủ nhận mọi đặc điểm của các phiên bản chuẩn mới. Quyết định cuối cùng phải dựa trên **target set cụ thể và kết quả trên shell/OS thật**, không chỉ nhãn Bash-only/POSIX.

## 75. Tổng kết

**Nhận diện phần mở rộng Bash là bước kiểm tra hợp đồng runtime, không phải bài tập cấm dùng Bash.** Nếu yêu cầu chạy trên POSIX sh của các môi trường như dash, ash hoặc shell hệ thống khác, phải rà soát `[[ ]]`, `(( ))`, arrays, here-strings, process substitution, `source`, `declare`, `mapfile`, `shopt`, `BASH_SOURCE`, `PIPESTATUS`, Bash parameter transformations và những options không được bảo đảm. Tùy tính năng, dùng `test`/`case`, `$((...))`, positional parameters, `printf`, `IFS= read -r` hoặc một API dữ liệu tốt hơn. Khi tính năng Bash thực sự cần thiết và môi trường bảo đảm đúng version, hãy **công bố Bash như dependency** thay vì ghi `#!/bin/sh` sai sự thật.

Đồng thời, phải phân biệt **ngôn ngữ shell** với **tiện ích ngoài**: `sed -i`, `grep -P`, `date -d`, `readlink -f` là vấn đề GNU/BSD/tools, không tự được giải quyết bằng việc đổi shebang. `bash --posix` cũng không thay cho parser/runtime thực của `dash` hoặc BusyBox ash. `sh -n` và ShellCheck giúp phát hiện lỗi sớm, nhưng không chứng minh script xử lý đúng file names, exit codes, PATH, locale, symlink hoặc những tác dụng phụ.

Một quy trình review hiệu quả là: **khai báo target set → phân loại phần mở rộng → chọn giữ dependency hay refactor → kiểm tra cú pháp/static analysis → chạy test matrix của shell và utilities thật → đối chiếu output/status và dữ liệu biên**. Khi tập mục tiêu được mô tả rõ và được kiểm chứng, script có thể được vận hành, sửa lỗi và tái sử dụng mà không phụ thuộc may rủi vào shell trên laptop người viết.
