# Kiểm tra cú pháp và phân tích tĩnh theo ngôn ngữ

> **Chương:** Kiểm thử
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script tự động sao lưu được viết bằng Bash có thể vượt qua `bash -n`, nhưng bị lỗi khi job runner gọi bằng `/bin/sh`. Một đoạn PowerShell parse thành công nhưng lại sử dụng một cmdlet không tồn tại trong phiên bản đích. Một batch file nhìn hợp lệ trong editor vẫn có thể mở rộng `%VARIABLE%` sai bên trong block ngoặc. ShellCheck có thể chỉ ra chỗ thiếu quote dẫn đến chia tách tên file, nhưng không thể chứng minh rằng `rm` sẽ xóa đúng thư mục hoặc rằng quyền của service account đã được cấu hình an toàn.

Đó là lý do **kiểm tra cú pháp** và **phân tích tĩnh** phải được dùng đúng phạm vi. Kiểm tra cú pháp hỏi: *ngôn ngữ/phiên bản parser được chọn có chấp nhận đoạn mã không?* Phân tích tĩnh hỏi: *trong source chưa thực thi, có những mẫu đáng nghi về biến, quoting, luồng điều khiển, tương thích hoặc quy ước không?* Không bước nào tự chứng minh script sẽ làm đúng nghiệp vụ trên dữ liệu thực.

Bài này xây dựng quy trình chọn đúng công cụ cho POSIX sh, Bash, Zsh, Fish, PowerShell, CMD/batch và những script Python/JavaScript thường được gọi từ shell. Ví dụ tập trung vào **kiểm tra không chạy lệnh phá dữ liệu**, kiểm soát interpreter/version, đọc exit status và tích hợp vào pre-commit/CI. Người học cũng sẽ biết khi nào công cụ chỉ kiểm source **mà không mở rộng biến, không chạy command substitution và không gọi API hệ thống**; khi nào tool tự load config/plugin và cần được coi là executable có quyền; cách xử lý false positives, suppressions, lệnh có `eval` và ranh giới phân tích tĩnh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **syntax check**, formatter, linter, static analyzer, type checker và runtime test.
2. Xác định đúng ngôn ngữ, dialect và phiên bản parser của script.
3. Giải thích vì sao shebang, extension file và cách launcher gọi script có thể mâu thuẫn.
4. Chạy `bash -n`, `sh -n`, `dash -n` hoặc shell target để kiểm cú pháp phù hợp.
5. Hiểu các giới hạn của kiểm tra `-n` khi chưa chạy script.
6. Dùng ShellCheck đúng shell dialect và diễn giải rule codes.
7. Sử dụng `shfmt` để kiểm format và hiểu nó **không thay thế** ShellCheck.
8. Nhận biết `checkbashisms` và các cách kiểm tính di động của POSIX sh.
9. Biết khi nào nên dùng `zsh -n`, `fish -n`, `fish_indent` và các giới hạn khác nhau.
10. Kiểm parser PowerShell qua API AST/ParseFile mà không chạy script.
11. Sử dụng PSScriptAnalyzer để phát hiện các quy tắc coding, compatibility và safety phổ biến.
12. Hiểu CMD/batch thiếu một chế độ parse-only chuẩn tương đương Bash/PowerShell.
13. Nhận diện bẫy `%VAR%`, `!VAR!`, `^`, `call` và parenthesized blocks của CMD.
14. Kiểm `python -m py_compile`/`ast.parse` và `node --check` khi toolchain có script tương ứng.
15. Phân biệt static validation với script thực thi thông qua một wrapper linter.
16. Nhận biết các static warnings điển hình: thiếu quote, word splitting, globbing, undefined variables.
17. Phân biệt lỗi parse, vi phạm style, compatibility warning và khả năng runtime failure.
18. Xây pipeline nhiều lớp theo từng ngôn ngữ chứ không gọi mọi file bằng Bash.
19. Kiểm các kịch bản shell-target matrix giữa Bash, dash, BusyBox ash, Zsh và PowerShell.
20. Giải thích vì sao `bash -n` PASS chưa đủ cho `#!/bin/sh`.
21. Phân biệt linter false positive với lỗi source cần sửa.
22. Dùng annotation/suppression có phạm vi và lý do, không tắt cả bộ rule một cách tùy tiện.
23. Kiểm exit status/standard error của static tools trong automation.
24. Bảo vệ script/repository khi chạy linter bên thứ ba, config/plugin không tin cậy.
25. Hiểu giới hạn phân tích code sinh động bởi `eval`, `source`, variable indirection.
26. Đặt quy tắc code review, baseline CI và quality gates hợp lý.
27. Thiết kế lab an toàn chứng minh syntax PASS vẫn có lỗi runtime.
28. Viết checklist và ma trận test cho nhiều ngôn ngữ mà không đánh đồng công cụ.

## 2. Các tầng kiểm tra trong một workflow

| Tầng | Câu hỏi chính | Ví dụ | Không chứng minh |
| --- | --- | --- | --- |
| **Nhận diện language** | Ai parse source này? | `#!/usr/bin/env bash`; `*.ps1`. | Launcher thật có chọn đúng interpreter. |
| **Syntax/parse** | Cú pháp được parser chấp nhận? | `bash -n file.sh`; `Parser.ParseFile`. | Hành vi, command tồn tại, permissions. |
| **Formatting** | Source có theo style đã thống nhất? | `shfmt -d`; `fish_indent --check`. | Quote và logic đúng. |
| **Lint/static rules** | Có pattern rủi ro trong source? | ShellCheck; PSScriptAnalyzer. | Không có lỗi nghiệp vụ nào. |
| **Portability/compatibility** | Syntax/option được target hỗ trợ? | `dash -n`, ShellCheck `-s sh`. | Mọi external utility cũng tương thích. |
| **Runtime smoke** | Với fixture nhỏ, script chạy được? | Unit test trong temp workspace. | Hệ thống production an toàn tuyệt đối. |
| **Integration/system** | Permissions, APIs, deployment đúng? | CI container, service account, staging. | Tất cả failure modes ngoài ma trận. |

**Đừng dùng PASS ở một tầng làm nhãn PASS cho tầng khác.** Một script an toàn cần nhiều bằng chứng độc lập.

## 3. Sơ đồ lựa chọn bộ công cụ

```mermaid
flowchart TD
    A["Nhận file và contract target"] --> B["Xác định interpreter thực\nvà phiên bản/dialect"]
    B --> C{"Ngôn ngữ?"}
    C -->|POSIX sh / Bash| D["sh hoặc bash -n\nShellCheck đúng dialect\nshfmt nếu dùng"]
    C -->|Zsh / Fish| E["zsh -n hoặc fish -n\nformatter/analysis tương ứng"]
    C -->|PowerShell| F["PowerShell Parser AST\nPSScriptAnalyzer nếu có"]
    C -->|CMD / batch| G["Review grammar / escaping\nsmoke test trong sandbox"]
    C -->|Python / JavaScript| H["ast/compile hoặc node --check\nlinter phù hợp"]
    D --> I["Phân loại errors / warnings"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Syntax và rule gate PASS?"}
    J -->|Không| K["Sửa đúng ngôn ngữ\nhoặc ghi suppression có lý do"]
    J -->|Có| L["Runtime tests cô lập\nđúng OS/shell/version"]
    L --> M["Review effect, secret, permissions\nvà deployment contract"]
```

Lưu ý: `shfmt` không phải static analyzer tổng quát. `CMD` không có parse-only checker chuẩn như Bash; trong workflow phải bù bằng review và runtime tests được cô lập. Thêm tools dựa vào bộ target thực của dự án, không lấy một ma trận mẫu làm yêu cầu bắt buộc cho mọi repository.

## 4. Xác định interpreter thực trước khi kiểm

Ví dụ ba tình huống:

```text
A. ./script.sh              → OS/shebang/launcher chọn interpreter
B. bash ./script.sh         → Bash được gọi, shebang không quyết định parser
C. sh ./script.sh           → sh được gọi, kể cả shebang ghi bash
```

Trong môi trường Windows:

```text
D. pwsh -File .\script.ps1  → PowerShell Core/7 process
E. powershell.exe -File ... → Windows PowerShell process
F. cmd.exe /c tool.cmd      → CMD parser
```

Cùng một source có thể PASS với Bash nhưng FAIL với dash. Một `.ps1` chứa script hợp lệ về grammar nhưng sử dụng `??` hoặc `?.` có thể fail trên Windows PowerShell 5.1 dù parse được trên PowerShell 7. Tương tự, script có `[[ ... ]]` và arrays không thuộc POSIX sh.

**Quy trình đúng:** chốt shell/interpreter hỗ trợ; kiểm đúng phiên bản thật được launcher/CI/service sử dụng; chỉ khi đó mới chọn rule set.

## 5. Shebang và extension là gợi ý, không phải phép kiểm

Các shebang ví dụ:

```sh
#!/bin/sh
```

```bash
#!/usr/bin/env bash
```

```python
#!/usr/bin/env python3
```

Shebang hữu ích với executable scripts trên hệ hỗ trợ, nhưng có giới hạn:

- Lệnh `sh file.sh` bỏ qua shebang trong việc chọn parser.
- `env bash` phụ thuộc PATH của process gọi, có thể chọn Bash version khác.
- Một script có CRLF ở shebang trên Unix có thể bị lỗi launcher, dù parser khi gọi trực tiếp không báo syntax error.
- `*.sh` có thể thực chất là Bash, dash hoặc tool-specific shell syntax.
- Trên Windows, file associations, task/IDE launcher và `PATHEXT` cũng ảnh hưởng thực thi.
- Một source `source`/dot-source chạy trong **shell hiện tại**; nó không tạo process dùng shebang riêng.
- Static checker cần được cấu hình theo **target contract**, không chỉ đoán từ suffix.

**Không nên đổi shebang sang Bash chỉ để một linter ngừng cảnh báo POSIX portability** nếu production thật chạy bằng sh.

## 6. Syntax error là gì?

Syntax error xuất hiện khi parser không chấp nhận cấu trúc câu lệnh. Ví dụ Bash:

```bash
if [[ -f config.yaml ]]; then
    printf 'Found\n'
# Thiếu fi
```

Chạy kiểm cú pháp:

```sh
bash -n example.sh
```

thường báo lỗi do `if` chưa được đóng. Đây là **kiểm source**, không nhằm gọi lệnh `printf` hay đọc `config.yaml`.

### Nhưng nhớ

- Một command name sai như `prnft` vẫn là cú pháp shell hợp lệ.
- Một path không tồn tại vẫn parse được.
- Một biến chưa khai báo vẫn có thể parse được.
- `set -e` không tạo bảo đảm bắt mọi runtime failure.
- Code được tạo sau này qua `eval` có thể không xuất hiện thành syntax rõ trong source.
- Parser có thể diễn giải syntax khác giữa các versions/dialects.

**Parser biết grammar, không biết tất cả ý nghĩa môi trường runtime.**

## 7. Kiểm Bash với `bash -n`

Dùng một file `.bash` hoặc `.sh` đã biết dành cho Bash:

```sh
bash -n ./scripts/build.bash
```

### Điều kiểm được

- Bash parser có thể đọc source theo phiên bản đang chạy.
- Nhiều lỗi token, quoting, compound commands, function definitions, here-doc boundaries.

### Điều chưa kiểm được

- File source khác được `source` trong runtime có tồn tại/parse đúng không (trừ phần được parser của linter đọc riêng).
- `PATH` chọn đúng `git`, `sed`, `python` không.
- Các commands trong branches có tồn tại không.
- Test operators có phản ánh permission/OS hiện tại không.
- Script có command injection, path traversal hay destructive effects không.
- Bash version **khác** trên target có parse được không.

**Cần chạy dưới đúng Bash minimum version** hoặc dùng target matrix. `bash -n` ở máy phát triển mới không tự xác minh phiên bản cũ trên CI.

## 8. `bash -n` không thực thi toàn bộ script

Ví dụ cố ý có một command gây side effect, nhưng dùng nó **chỉ để kiểm parser trên bản sao học tập**:

```bash
#!/usr/bin/env bash

printf 'Runtime output\n'
# Đây chỉ là comment minh họa, không có thao tác xóa:
# rm -rf -- "$UNTRUSTED_PATH"
```

`bash -n` đọc và parse source mà không chạy lệnh `printf`. Nó cũng không chạy một dòng `rm` nếu dòng ấy nằm trong source hợp lệ.

### Tuy nhiên

- Đọc source/file từ ổ đĩa và khởi chạy **Bash executable** vẫn có các tác động thông thường của process.
- Wrapper chạy trước Bash (ví dụ script CI tạo file, cài dependencies) **có thể có side effects**.
- Linter/formatter không nên được cấp đặc quyền hoặc secrets không cần thiết.
- Shell options, startup mechanisms hoặc tooling khác có quy tắc riêng; đừng đồng nhất parse-only command với một sandbox bảo mật.
- Tránh lệnh `bash -n -c "$user_input"` khi input chưa tin cậy; source input vẫn có thể gây tốn tài nguyên của parser và rủi ro nếu các lớp wrapper thực thi khác.

Phải phân biệt **“script không được thực thi”** với **“toàn pipeline kiểm tra không có side effects”**.

## 9. POSIX sh: kiểm đúng `/bin/sh` trong target

Đối với một script tuyên bố portable POSIX sh:

```sh
sh -n ./scripts/portable.sh
```

Nếu target có `dash`, kiểm thêm:

```sh
dash -n ./scripts/portable.sh
```

Trong BusyBox container có applet `sh`, có thể kiểm bằng shell **trong image đó**.

### Lý do dùng nhiều interpreter

`/bin/sh` có thể là dash, Bash invoked-as-sh, BusyBox ash hoặc shell khác. Một cú pháp được một parser chấp nhận không chắc thuộc POSIX chuẩn. Có shell nhận một extension nhưng không có trên target còn lại.

### Contract đầy đủ hơn

- Chỉ dùng POSIX grammar/features cho target POSIX sh.
- Dùng `shellcheck -s sh` để tìm vấn đề static theo dialect.
- Kiểm parser bằng các target shells nếu có.
- Kiểm utilities thực (GNU/BSD/BusyBox), env, paths và exit code trong runtime tests.
- Không tin `sh -n` của host đại diện mọi target shell.

## 10. Bash syntax có thể trượt vào script `#!/bin/sh`

Ví dụ:

```sh
#!/bin/sh

name=demo

if [[ "$name" == demo ]]; then
    echo "matched"
fi
```

Trong một số shell, `[[` có thể được parser xem như một command name hợp lệ và script **parse PASS nhưng runtime fail** khi không tìm được command `[[`; trong shell khác nó có thể được nhận là grammar extension. Do đó **`sh -n` PASS không bảo đảm portable sh behavior**.

### POSIX hướng thay thế

```sh
#!/bin/sh

name=demo

if [ "$name" = demo ]; then
    printf 'matched\n'
fi
```

Đối với Bash arrays và process substitution, nhiều POSIX parsers có thể báo syntax errors ngay. Nhưng không phải mọi bashism đều bị phát hiện bằng parse-only.

## 11. Phân biệt syntax của shell với syntax của external tool

Ví dụ:

```sh
grep -Pq 'a(?=b)' input.txt
```

Là một lệnh shell hợp lệ về grammar POSIX, nhưng `grep -P` không tồn tại hoặc không được build trên mọi hệ.

Tương tự:

```sh
date -d '@0' '+%F'
```

có thể hợp lệ ở mức shell syntax nhưng fail vì utility khác.

### Quy tắc

- Parser của shell kiểm **shell grammar**.
- Static analyzer có thể cảnh báo một số common pitfalls hoặc portability rules, nhưng không chứng minh mọi phiên bản external utility.
- Capability probes và runtime tests xác minh **external command behavior**.
- Nếu muốn portability, ghi rõ tập GNU/BSD/BusyBox tools được hỗ trợ.
- Không dùng `uname` như bằng chứng rằng utility có một option.
- Tính đúng của output (ví dụ sort version) cần kiểm **cả data và exit status**.

## 12. ShellCheck là gì?

ShellCheck là linter/static analysis tool phổ biến cho shell scripts. Nó phân tích source để tìm các vấn đề như:

- Word splitting và pathname expansion do thiếu quotes.
- Dùng sai biến trong assignment/command substitution.
- So sánh chuỗi và test expressions đáng nghi.
- `read` không dùng `-r` ở những ngữ cảnh có backslashes.
- Code unreachable hoặc misuse of return/exit.
- Một số bashisms/portability concerns theo dialect đã chọn.
- Quoting và arrays/loop issues.
- Trường hợp `sudo`, `find`, `xargs` hoặc pipelines dễ lỗi.
- SC rule codes để tham chiếu tài liệu.

Ví dụ:

```sh
shellcheck ./scripts/portable.sh
```

**Không nên suy ShellCheck là compiler, security scanner đầy đủ hoặc chứng nhận correctness.** Nó có phạm vi language models và rules; code động, external utilities, permission và nghiệp vụ nằm ngoài phần lớn khả năng của nó.

## 13. Chọn dialect cho ShellCheck

Một file có shebang:

```bash
#!/usr/bin/env bash
```

thường được ShellCheck phân tích theo Bash khi có thể nhận diện. Nhưng với source không shebang hoặc shebang không phản ánh launcher, cần cấu hình chính xác:

```sh
shellcheck -s bash ./scripts/build.sh
shellcheck -s sh ./scripts/portable.sh
```

### Tại sao quan trọng?

`-s bash` chấp nhận hoặc hiểu nhiều Bash-specific constructs mà `-s sh` có thể cảnh báo về portability. Đổi flag chỉ để làm warning biến mất có thể khiến static check **không còn phản ánh runtime thật**.

ShellCheck hỗ trợ một tập dialect cụ thể theo version (ví dụ sh, bash, dash, ksh trong các phiên bản phổ biến); không tự áp dụng nó cho PowerShell, CMD, Fish hoặc mọi Zsh extensions.

## 14. Phân loại ShellCheck diagnostics

Ví dụ output minh họa:

```text
In script.sh line 8:
for file in $files; do
            ^----^ SC2086: Double quote to prevent globbing and word splitting.
```

### Cách đọc

- `SC2086` là rule ID. Đây là dấu hiệu source có unquoted expansion, **không phải compile error**.
- Diễn giải code ở đúng context: nếu `$files` cố tình là word-list, có thể cần đổi dữ liệu thành array/arguments thay vì quote vô điều kiện.
- Khi filenames tùy ý, dùng `"$@"`, Bash arrays hoặc NUL-safe tools thay vì string chứa danh sách names.
- Không chỉ thêm quote rồi kết luận mọi pipeline đã đúng; ví dụ `for file in "$files"` đổi semantics nếu `$files` đang chứa nhiều paths phân tách bằng dấu cách.
- Xem tài liệu rule ở version ShellCheck đang dùng.
- Với rule có mức severity thấp, chọn policy warning/error phù hợp CI.

**Sửa ở mô hình dữ liệu trước, không “chữa linter” bằng cách đổi một ký tự nếu logic gốc sai.**

## 15. Ví dụ unquoted expansion

Mẫu dễ lỗi:

```sh
#!/bin/sh

path='report final.txt'
printf '%s\n' $path
```

`$path` không quote có thể bị word splitting và pathname expansion, khiến `printf` nhận nhiều arguments.

Sửa:

```sh
#!/bin/sh

path='report final.txt'
printf '%s\n' "$path"
```

### Nhưng phải phân biệt

- Trong assignment `name=$value`, một số contexts không bị word splitting như command arguments.
- Trong `case`/`[[ ]]`/arithmetic contexts, rules khác nhau theo shell.
- Double quotes không tự kiểm path root hoặc command authorization.
- `"$@"` giữ argument boundaries, còn `"$*"` thường nối arguments vào một string theo quy tắc shell.
- Nếu user data được đưa vào `eval`, quotes ở ngoài không đủ ngăn code execution.

Một static rule chỉ là lời nhắc xem lại **ngữ nghĩa thật**.

## 16. Ví dụ `read` và escaping

Trong POSIX-like shell:

```sh
IFS= read -r line
```

thường phù hợp để đọc nguyên một dòng, giữ backslashes literal và tránh trimming IFS không mong muốn.

So với:

```sh
read line
```

có thể diễn giải backslash escapes hoặc xử lý whitespace khác.

### Lưu ý

- `read` có thể trả nonzero khi EOF không có newline nhưng vẫn đặt biến chứa dữ liệu cuối.
- Một dòng không thể đại diện an toàn cho filename tùy ý trên Unix nếu tên chứa newline.
- Nếu đọc một protocol xác định, phải ghi rõ record separator và encoding.
- ShellCheck không biết toàn bộ input protocol của chương trình bạn.
- Nếu cần NUL-delimited filenames, xem shell/tool support và dùng interface phù hợp, không tự dùng vòng `read` theo dòng.

## 17. ShellCheck không thay type checker tổng quát

Shell có dynamic typing và expansion; nhiều lỗi chỉ xuất hiện ở runtime:

```sh
count=$((count + 1))
```

Có thể parse và static check, nhưng input `count` không phải integer, `set -u`, overflow hoặc differences giữa shells có thể tạo lỗi.

Tương tự:

```sh
cp "$source" "$destination"
```

có thể qua lint nhưng thiếu quyền, sai file kind, nguồn bị thay, destination overwrite hoặc disk full.

### Ranh giới

- Static analysis cảnh báo các **patterns có thể phát hiện từ source**.
- Runtime tests xác minh behavior trên fixtures và target OS/toolchain.
- Threat modeling/review cần xét trust boundary, permissions, path traversal và destructive operations.
- Production monitoring/rollback xử lý failures sau khi triển khai.

Không coi “ShellCheck không warning” như certificate an toàn để gọi lệnh xóa hàng loạt.

## 18. ShellCheck rule suppression: có thể, nhưng phải có lý do

Một số tình huống có intentional word splitting, sourcing dynamic file hoặc generated code. ShellCheck hỗ trợ **directives** dạng comment, ví dụ:

```sh
# shellcheck disable=SC2086
# Dòng kế tiếp cố tình dùng chuỗi token từ một nguồn đã được validate.
# Tuy nhiên, cần cân nhắc dùng array thay thế.
printf '%s\n' $word_list
```

Đây chỉ là ví dụ về cơ chế annotation; trong code production hãy thu hẹp phạm vi directive theo tài liệu ShellCheck và giải thích input contract.

### Chống lạm dụng

- Không `disable` toàn bộ rules để CI xanh.
- Không tắt `SC2086` trên toàn repository vì có vài false positives.
- Không suppression chỉ vì reviewer chưa hiểu warning.
- Không dùng một directive sai scope rồi nghĩ nó áp dụng chính xác một dòng.
- Nếu code generated, xem khả năng sửa generator thay vì che đầu ra.
- Kiểm rule ID/version và lý do được code review.

## 19. `source`/`.` và phân tích phụ thuộc

Trong POSIX sh:

```sh
. ./lib/helpers.sh
```

Trong Bash:

```bash
source ./lib/helpers.sh
```

`source` là Bash/Zsh-style builtin, không bắt buộc trong POSIX sh; `.` là cú pháp POSIX tương ứng nhưng path resolution có quy tắc riêng.

### Static limitations

- Nếu path được tạo động từ biến, analyzer có thể không biết file nào được nạp.
- Nếu file được source lúc runtime, code của nó có thể ảnh hưởng biến/functions/exit status hiện tại.
- ShellCheck có cơ chế annotation cho source path khi static resolver không tìm được, nhưng phải dùng đường dẫn tin cậy.
- `sh -n main.sh` không tự là bằng chứng library được source cũng parse đúng trong đúng shell.
- Nếu người dùng có thể thay sourced file, đó còn là **code execution trust boundary**.

**Hãy kiểm từng script/library nguồn trong target set**, ngoài việc kiểm file entrypoint.

## 20. Dynamic code: `eval` làm phân tích tĩnh khó hơn

Ví dụ nguy hiểm về mặt ý tưởng:

```sh
eval "$EXTERNAL_INPUT"
```

Nếu `EXTERNAL_INPUT` chưa tin cậy, nó có thể trở thành shell source thực thi với quyền của process.

### Static analysis có thể làm gì?

- Cảnh báo việc dùng `eval` hoặc những expansion đáng nghi.
- Không chứng minh mọi runtime value của `EXTERNAL_INPUT`.
- Không biết code được sinh từ remote API/templating nếu không có model cụ thể.
- Có thể không phân tích các chuỗi được xây ở runtime.

### Hướng an toàn

- Đưa **dữ liệu thành arguments**, không thành source.
- Dùng `case` mapping allowlist từ tên action sang command/function đã biết.
- Với POSIX/Bash, giữ `"$@"` và arrays khi có.
- Với PowerShell dùng `&` cùng arguments đúng nghĩa thay `Invoke-Expression`.
- Với Python/Node dùng spawn với argv list, không build `shell=True` command từ input.

**Không chạy `eval` như một phần của syntax checking.**

## 21. `shfmt`: formatter và parser, không thay linter

`shfmt` có thể format shell source và có chế độ diff/list/check tùy version. Ví dụ để **chỉ xem khác biệt**:

```sh
shfmt -d ./scripts/build.sh
```

Một project cũng có thể dùng:

```sh
shfmt -l ./scripts
```

để liệt kê files cần formatting theo options/version.

### Giới hạn

- `shfmt` không kiểm hết các cảnh báo quoting/logic ShellCheck.
- Formatter có thể dùng dialect options (`-ln bash`, `-ln posix`, ... theo version).
- Config/editor settings cần được chốt để CI không đổi format liên tục.
- Dùng `shfmt -w` sẽ **ghi lại file**; không gọi trong bước lint chỉ đọc nếu workflow không cho phép sửa.
- Những công cụ format không chứng minh command runtime tồn tại hoặc script làm đúng.
- Với source lẫn dialect, parser của formatter có thể không nhận cú pháp riêng của Zsh/Fish.

**Trong CI ưu tiên non-mutating check/diff**, khi cần autoformat hãy làm ở bước chỉnh sửa được phép và review diff.

## 22. `shfmt` và ShellCheck bổ sung nhau

Ví dụ một file có indentation lộn xộn nhưng mọi biến được quote đúng. `shfmt` có thể đề nghị căn lề, ShellCheck có thể không cảnh báo.

Ví dụ khác, file rất đẹp:

```sh
#!/bin/sh

for item in $files; do
    printf '%s\n' "$item"
done
```

`shfmt` có thể giữ format đẹp, nhưng `$files` vẫn có word splitting và pathname expansion.

### Pipeline hợp lý

1. Parse bằng interpreter target.
2. Chạy `shfmt` check nếu project áp style.
3. Chạy ShellCheck theo đúng dialect.
4. Chạy portability review/tests nếu target nhiều shells.
5. Chạy runtime unit/integration tests trong sandbox.

Không thay ShellCheck bằng formatter chỉ vì cả hai “có parse shell source”.

## 23. `checkbashisms` và kiểm tính di động POSIX

Một script có `#!/bin/sh` cần tránh Bash-only extensions nếu target POSIX sh. `checkbashisms` (thường đi cùng công cụ distro) có thể giúp phát hiện một số bashisms trong shell source.

### Một quy trình tham khảo

```sh
checkbashisms ./scripts/portable.sh
```

Nhưng:

- Tool có thể không được cài sẵn.
- Phạm vi rules phụ thuộc version.
- Không chứng minh mọi compatibility case.
- Một số extensions được shell target hỗ trợ dù không phải POSIX; cần contract rõ.
- Warnings không tự chứng minh behavior failure ở mọi shell.
- Phân tích external utilities (GNU/BSD/BusyBox) vẫn cần lớp riêng.

Dùng `checkbashisms` làm **tín hiệu bổ sung**, không thay parse matrix và runtime tests.

## 24. Kiểm POSIX sh bằng nhiều parser

Một ma trận đơn giản với toolchain có sẵn:

```text
sh -n portable.sh
dash -n portable.sh
bash --posix -n portable.sh
```

Lưu ý: Bash POSIX mode **không biến Bash parser thành validator tuyệt đối của POSIX**; nó vẫn có behavior và extensions riêng. `dash` có thể bắt một số Bash-specific parse constructs, nhưng cũng không chứng minh mọi POSIX compatibility issue.

### Khi nào cần BusyBox ash?

Nếu production chạy Alpine/BusyBox, kiểm parser trong đúng image và version. Có thể viết job CI với container đã pin, không nên suy `sh` ở laptop developer giống BusyBox shell.

### Câu hỏi về exit code

- Nếu một parser trả nonzero, cần giữ stderr, file path/line và failed command.
- Nếu parser executable không được cài trên runner, đó là **hạ tầng check thiếu**, không phải script PASS.
- Nếu target có shell option khác, chốt invocation/flags tương ứng.
- Nếu script `source` libraries, kiểm chúng trong đúng scope.

## 25. Đúng version parser quan trọng hơn tên shell

Hai bản Bash khác nhau có thể hỗ trợ syntax khác:

```text
Target A: Bash 3.x
Target B: Bash 5.x
```

Bash arrays cơ bản có từ lâu, nhưng các constructs mới hoặc shell options có thể không có ở phiên bản cũ. PowerShell 5.1 và 7+ cũng có grammar features khác nhau.

### Quy trình

- Ghi minimum supported version theo deployment.
- Kiểm trong container/VM/runner đại diện phiên bản tối thiểu.
- Không chỉ dùng `bash -n` hoặc `pwsh` mới nhất trên development host.
- Nếu cần một feature mới, cập nhật requirement/dependency contract rõ.
- Không ép source mới vào interpreter cũ bằng cách thêm conditional runtime nếu parser không hiểu syntax đó.
- Rà CI image updates để test không lặng lẽ chuyển phiên bản.

**Static analysis theo đúng dialect nhưng sai version vẫn có thể bỏ sót lỗi triển khai.**

## 26. Zsh: `zsh -n` cho chính ngôn ngữ Zsh

Một script có chủ đích dùng Zsh nên được kiểm bởi executable Zsh thực:

```sh
zsh -n ./scripts/setup.zsh
```

Khác với Bash và POSIX sh, Zsh có grammar, options, expansion và startup files riêng. `zsh -n` kiểm **parse** source theo Zsh version được gọi, không kiểm `PATH`, lệnh ngoài, user permissions hoặc trạng thái của interactive session. Một function được `source` trong interactive Zsh có thể phụ thuộc variables/options của shell hiện tại; parse từng file không tự dựng lại context đó.

**Không dùng `bash -n` để kết luận script Zsh hợp lệ.** Nếu target có nhiều Zsh versions, chạy parser và runtime tests trên các bản đó.

## 27. Fish: `fish -n` và `fish_indent`

Fish không phải một dialect của POSIX sh. Ví dụ:

```fish
set -gx APP_MODE test

if test -f config.fish
    echo "config exists"
end
```

Kiểm bằng Fish nếu đã cài:

```sh
fish -n ./scripts/setup.fish
```

Một số Fish versions hỗ trợ kiểm format:

```sh
fish_indent --check ./scripts/setup.fish
```

**Phân biệt:** `fish -n` nhằm kiểm syntax; `fish_indent` kiểm/căn format; cả hai không kiểm mọi logic, filesystem, external commands hoặc quyền. Một CI runner thiếu Fish là **tool unavailable**, không phải PASS. Không ép ShellCheck/Bash parser vào Fish source.

## 28. PowerShell là ngôn ngữ riêng, theo engine/version

PowerShell có cú pháp expressions, scriptblocks, pipelines và objects khác shell kiểu POSIX:

```powershell
$items = @('a.txt', 'b.txt')

foreach ($item in $items) {
    Write-Output $item
}
```

Các mục tiêu thường gặp:

- Windows PowerShell 5.1 chạy qua `powershell.exe`.
- PowerShell 7+ chạy qua `pwsh`.
- IDE/debugger PowerShell host có thể dùng engine và profiles riêng.

Một PowerShell 7 parser có thể chấp nhận syntax không có trong Windows PowerShell 5.1. **Kiểm trên minimum target engine**, không chỉ bản mới nhất trên máy dev. Một `.ps1` hợp lệ cũng chưa chứng minh cmdlet/parameter tồn tại.

## 29. PowerShell `Parser.ParseFile`: kiểm syntax không chạy script

Parser AST có thể đọc và parse file mà không gọi statements trong file:

```powershell
$path = '.\scripts\health-check.ps1'
$tokens = $null
$parseErrors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $path,
    [ref]$tokens,
    [ref]$parseErrors
)

if ($parseErrors.Count -gt 0) {
    foreach ($problem in $parseErrors) {
        Write-Error $problem.Message
    }

    exit 1
}

Write-Output 'PowerShell syntax PASS'
```

`ParseFile` tạo AST, tokens và parse errors **mà không thực thi code application trong file**. Nhưng lệnh wrapper đang được thực thi trong PowerShell, có thể đọc file, gặp IO exceptions hoặc bị startup/config ảnh hưởng.

**Không thay `ParseFile` bằng `& $path` hoặc `. $path`**: đó là thực thi script. Kết quả parse PASS vẫn chưa chứng minh module, command, permissions và runtime logic.

## 30. `Parser.ParseInput` không phải `Invoke-Expression`

Một phép thử chuỗi tĩnh:

```powershell
$source = 'Write-Output "Hello"'
$tokens = $null
$errors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$errors
)

Write-Output "Parser errors: $($errors.Count)"
```

Đây là parse-only. `Invoke-Expression` hoặc `&` với source động **có thể thực thi code**; không dùng chúng để kiểm script chưa tin cậy.

Nếu input được tạo động, phải giới hạn kích thước và nguồn tin cậy, nhưng **parse success không chứng minh an toàn**. Tránh ghép untrusted input thành PowerShell script; dùng parameter binding hoặc API process với argv tách biệt.

## 31. PSScriptAnalyzer: phân tích tĩnh cho PowerShell

PSScriptAnalyzer là module phân tích source dựa trên AST/rules và cung cấp diagnostics như unapproved verbs, alias/style, common semantic pitfalls, compatibility và một số patterns nhạy cảm theo version/config.

Ví dụ:

```powershell
Invoke-ScriptAnalyzer -Path '.\scripts\health-check.ps1'
```

**Điều kiện:** module phải được cài sẵn/được quản lý. Không giả định mọi Windows PowerShell hoặc `pwsh` đều có. Chốt module version và settings trong CI để tránh rule behavior thay đổi ngoài dự kiến. Một file không được analyzer phát warnings **không chứng minh** ứng dụng đúng và an toàn.

## 32. PSScriptAnalyzer: fail condition và severity

Một project có thể quyết định fail CI trên Error/Warning:

```powershell
$results = Invoke-ScriptAnalyzer -Path '.\scripts\health-check.ps1'

$blocking = @(
    $results | Where-Object {
        $_.Severity -in @('Error', 'Warning')
    }
)

if ($blocking.Count -gt 0) {
    $blocking | Format-Table -AutoSize
    exit 1
}
```

Đây là **policy mẫu**, không phải yêu cầu bắt mọi project xem mọi warning là lỗi. Một pipeline nghiêm túc phải tách *module không có/linter lỗi khởi chạy* với *tool chạy và không có violations*. Không dùng kết quả rỗng từ lệnh lỗi làm PASS; kiểm command availability/exception và runner status.

## 33. PSScriptAnalyzer settings là một phần toolchain

Một repo có thể dùng `PSScriptAnalyzerSettings.psd1` để chốt rules, severity, exclusions và policy tương ứng theo tool version.

### Khi review settings

- Có rules nào bị tắt trên diện rộng không?
- Rules/version có được pin không?
- CI/editor có dùng cùng settings không?
- Có file nào bị exclude khỏi phạm vi nguy hiểm không?
- Settings có đi kèm PR review khi thay đổi không?
- Parser/plugin/config có được tin cậy và kiểm soát quyền không?

Một static config thay đổi có thể làm gate yếu hơn dù source không đổi. **Đừng gọi “CI xanh” là đủ nếu rule set đã bị thay lặng lẽ.**

## 34. Suppression trong PowerShell cũng phải có lý do

Một diagnostics có thể là false positive do public API naming hoặc convention bên ngoài. PSScriptAnalyzer có cơ chế suppression/config theo version.

### Quy trình

1. Xác định rule và version.
2. Giải thích tại sao cảnh báo không áp dụng trong context.
3. Giới hạn suppression cho function/file nhỏ nhất.
4. Giữ rule chạy ở các nơi khác.
5. Review lại khi runtime hoặc analyzer version đổi.
6. Nếu cảnh báo liên quan dynamic code execution hoặc secret handling, ưu tiên giải quyết root cause.

Không tắt một bộ rule chỉ vì muốn “đỡ đỏ editor”.

## 35. PowerShell parse PASS nhưng command không tồn tại

Source như:

```powershell
NonExistent-Command -Mode Fast
```

vẫn có thể **hợp lệ về grammar**: parser không chứng minh command tồn tại.

Tương tự, script có thể dùng parameter chỉ có trên PowerShell 7, module chưa được import, API .NET thiếu, thiếu quyền filesystem, native executable không có trong PATH hoặc policy chặn execution.

### Các lớp bù đắp

- Chốt minimum PowerShell version/edition và module dependencies.
- Kiểm `Get-Command`/parameter metadata trong target session nếu cần.
- Dùng mocks, fixtures và runtime tests không phá dữ liệu.
- Dùng integration test với identity/sandbox/paths của job thật.

## 36. PowerShell execution policy khác syntax

PowerShell có execution policies và các controls khác tùy host/platform. Một `.ps1` có thể **parse PASS** nhưng thực thi bị chặn bởi policy, permission, signature hoặc application control.

### Phân loại

- Syntax error: parser không hiểu source.
- Static violation: rule báo source pattern đáng nghi.
- Execution policy: chính sách chạy script.
- Permission failure: principal không được truy cập.
- Runtime error: command/API/data không đạt điều kiện.

Không dùng bypass flags hoặc tắt policy làm mặc định chỉ để “pass test”. **Execution policy không thay security boundary hoàn chỉnh.**

## 37. CMD/batch không có parse-only checker chuẩn tương đương

CMD có grammar riêng cho `if`, `for`, `call`, `%VAR%`, `!VAR!`, `^`, ngoặc và pipeline. Không có một lệnh chuẩn như `cmd -n file.cmd` để đọc toàn bộ batch file, phân tích cú pháp nhưng chắc chắn không chạy hành động nào.

**Không nhầm:**

```cmd
cmd /c script.cmd
```

với parse-only — đó là **thực thi** file batch.

### Hướng kiểm thử

- Review parser/exansion behavior.
- Giới hạn code sử dụng dynamic command strings.
- Chạy smoke tests trên dữ liệu giả trong Windows sandbox/CI runner.
- Tách destructive operations sau explicit apply mode.
- Chọn PowerShell/runtime API cho logic phức tạp cần kiểm tĩnh tốt hơn.
- Không chạy batch production chỉ để “kiểm syntax”.

## 38. CMD parse-time expansion trong block ngoặc

Một ví dụ vô hại:

```bat
@echo off
set "count=1"
(
    set "count=2"
    echo %count%
)
```

Trong các ngữ cảnh CMD điển hình, `%count%` được mở rộng khi toàn parenthesized block được parse, nên echo có thể in `1`, không phải `2`.

`setlocal EnableDelayedExpansion` và `!count!` thay đổi thời điểm expansion nhưng có thể làm hỏng dữ liệu chứa dấu `!`.

**Static review cần xét dữ liệu, mode delayed expansion, `call` re-expansion và nested contexts**, không chỉ đếm dấu ngoặc.

## 39. `%F` trong CMD interactive khác `%%F` trong batch

Interactive CMD:

```cmd
for %F in (*.txt) do @echo %F
```

Batch file:

```bat
for %%F in (*.txt) do @echo %%F
```

### Bài học

- Copy một lệnh từ terminal vào `.cmd` có thể không hoạt động.
- `for /f` có line/token parsing, không phải safe filename iterator tổng quát.
- Quoting cho paths có spaces cần CMD-specific rules.
- Delayed expansion làm dấu `!` trong data có thể đổi nghĩa.
- Parser khác nhau nếu command được truyền qua `cmd /c` hoặc `call`.

Không dùng PowerShell/CMD syntax checker giả định là interchangeable.

## 40. Syntax hợp lệ vẫn có thể là command injection

Một ví dụ ý tưởng:

```text
userValue = "report & echo unexpected"
commandText = "cmd /c tool " + userValue
```

Chuỗi có thể được CMD parse như **nhiều commands**, dù yêu cầu nghiệp vụ chỉ là một filename.

### Điều static tools làm được

Chúng có thể báo những patterns dựng command strings hoặc dùng `Invoke-Expression`/`eval`, nhưng không thể suy tất cả user inputs ở runtime.

### Hướng sửa

- Validate IDs và phạm vi arguments.
- Dùng executable + argument array khi runtime API hỗ trợ.
- Không chuyển user data thành source qua `cmd /c`, `sh -c`, `eval`, `Invoke-Expression`.
- Kiểm shell/launcher thực tế parse arguments như thế nào.
- Không dùng parse success như security certification.

## 41. Python `ast.parse`: kiểm syntax trong bộ nhớ

Trong những dự án shell gọi Python helper scripts:

```python
import ast

source = 'name = "demo"\nprint(name)\n'
tree = ast.parse(source)
print(type(tree).__name__)
```

`ast.parse()` xây syntax tree **không chạy statements trong chuỗi**.

### Giới hạn

- Đúng grammar của Python version đang chạy, không đại diện mọi versions.
- Runtime imports, missing names, types, permissions và side effects chưa được kiểm.
- Parser có thể dùng tài nguyên đáng kể với source quá lớn/sâu; không dùng như sandbox cho input tùy ý.
- `exec`/`eval` trên source không tin cậy là khác hẳn `ast.parse`.
- Compiler/type checker có thể phát hiện thêm restrictions.

## 42. `python -m py_compile` có side effect ghi file

Một command:

```sh
python3 -m py_compile ./scripts/helper.py
```

có thể biên dịch source thành bytecode và ghi `.pyc` dưới `__pycache__` hoặc vị trí được cấu hình. Dù top-level logic của app không chạy, **lệnh không phải kiểm tra chỉ đọc tuyệt đối**.

### Quy tắc

- Nếu CI cho phép artifacts/cache, kiểm output location.
- Nếu yêu cầu không ghi, dùng `ast.parse` từ source được đọc trong test code.
- Chốt Python version theo deployment.
- Không cho phép tool ghi vào source tree ngoài quyền.
- Biên dịch thành công không chứng minh import dependencies hoặc runtime behavior.

## 43. Type checking Python khác syntax checking

Trong Python:

```python
name = "report"
count = 3
```

Đây có thể là syntax hợp lệ, nhưng type/flow bugs phức tạp cần các lớp khác.

### Phân loại

- `ast.parse`: grammar.
- Ruff/Flake8: lints/style theo rules đã cấu hình.
- mypy/Pyright: type consistency trong giới hạn type information.
- pytest/unittest: chạy code trên fixtures.
- Integration tests: dependencies, filesystems, services.

Không nhầm “type checker PASS” với “đúng nghiệp vụ/không có exceptions”. Plugins, config và dependencies của tools cũng cần tin cậy/version pinning.

## 44. JavaScript `node --check`: parse JS, không chạy app

Một helper `.js` có thể được kiểm:

```sh
node --check ./scripts/helper.js
```

Cần **Node version/module mode phù hợp** (CommonJS/ESM, package context, extension). `node --check` không load toàn bộ module dependencies như runtime application, không kiểm API permissions hay asynchronous logic.

Không dùng `node --check` để giả định type-check TypeScript: `.ts` source/toolchain có parser/compiler khác.

## 45. TypeScript `tsc`, ESLint và Node có mục đích khác

Với TypeScript:

```typescript
const count: number = 3;
```

Một Node JavaScript parser không phải TypeScript compiler. Các lớp:

- `tsc --noEmit` kiểm grammar/types theo TypeScript version/config, không xuất JS build artifacts theo intended noEmit mode.
- ESLint kiểm rules, dùng parser/plugins đã cài.
- Node `--check` kiểm JavaScript syntax.
- Runtime tests kiểm artifacts sau transpile/build và môi trường thực.

**Không chạy untrusted ESLint/TypeScript plugins với secrets hoặc quyền production.** Chốt dependency lockfile và kiểm ảnh hưởng cache/log.

## 46. Bash không parse syntax của Python/Node/PowerShell con

Một shell script:

```sh
python3 helper.py
node helper.js
pwsh -File helper.ps1
```

vẫn có thể `bash -n` PASS dù các helper source sai ngôn ngữ, vì Bash chỉ parse *dòng gọi lệnh*, không parse nội dung các files kia.

### Bắt buộc kiểm đúng tầng

1. Shell entrypoint → shell parser và ShellCheck.
2. Python helper → Python parser/lint/type rules nếu có.
3. JavaScript helper → Node parser/ESLint.
4. PowerShell helper → Parser/PSScriptAnalyzer.
5. Runtime integration → argument passing, environment, exit codes, encoding.

**Một quy trình đa ngôn ngữ cần nhiều parser, không phải một linter chung.**

## 47. Linters và formatters cũng là executable có quyền

Tool phân tích source có thể:

- Đọc configuration trong repo/home.
- Nạp plugin hoặc parser package.
- Ghi cache/report/temp files.
- Dùng network tùy tool/config.
- Chạy child processes.
- Tiêu tài nguyên lớn khi xử lý source.
- Đưa raw code/config hoặc paths vào logs.

### Ranh giới

- Pin version/dependencies từ nguồn tin cậy.
- Chạy CI pull requests chưa tin cậy trong isolation không có production secrets.
- Không bật autofix/write nếu chỉ cần inspect.
- Không cấp quyền cao chỉ để chạy linter.
- Đọc flags `--fix`, `--write`, `--cache` trước khi dùng.
- Kiểm config/plugin changes trong code review.

**Không thực thi script mục tiêu** khác với **không có code nào được thực thi trong toolchain**.

## 48. Tool chưa cài không phải source PASS

Một CI log:

```text
shellcheck: command not found
```

có nghĩa checker **không chạy**. Ba tình huống khác nhau:

1. Tool unavailable hoặc runner misconfigured.
2. Tool chạy và báo violations.
3. Tool chạy thành công, không có blocking violations.

Đừng viết:

```sh
shellcheck ./script.sh || true
```

trong quality gate, vì nó che cả thiếu tool và source errors.

**Kiểm command/tool dependency trước, rồi kiểm exit status của chính linter.**

## 49. `set -e` không thay capture status rõ ràng

Shell có những exceptions với `set -e` trong `if`, `while`, `&&`, `||`, pipelines và functions.

Một pattern minh bạch:

```sh
if ! command -v shellcheck >/dev/null 2>&1; then
    printf 'ERROR: shellcheck missing\n' >&2
    exit 127
fi

if shellcheck ./scripts/build.sh; then
    printf 'ShellCheck PASS\n'
else
    printf 'ShellCheck FAIL\n' >&2
    exit 1
fi
```

### Một bẫy

Sau `if ! tool; then`, `$?` thể hiện status **đã đảo** của `!`, không phải status tool ban đầu. Nếu phải phân biệt các loại nonzero, capture status ngay ở branch/assignment phù hợp.

## 50. Pipeline `tee` có thể che lỗi analyzer

Ví dụ:

```sh
shellcheck ./script.sh | tee shellcheck.log
```

Nếu shell không áp `pipefail`, status pipeline có thể là status của `tee`, khiến check false PASS.

### Đúng hơn

- Bash target có thể bật `set -o pipefail` và kiểm status.
- POSIX sh target không được mặc định có `pipefail`; chọn log mechanism khác.
- CI runner có thể capture linter status trước khi format/display output.
- Đừng để logger, filter hoặc `grep` làm mất status nguồn.
- Nếu linter là quality gate, bước cuối phải phản ánh đúng linter result.

**Ghi log cho đẹp không được làm mất tín hiệu thất bại.**

## 51. Không chỉ chọn ngôn ngữ: cần chọn đúng target contract

Một repository có thể có nhiều scripts:

| Tệp/nhóm | Runtime mục tiêu | Kiểm cú pháp | Phân tích tĩnh | Runtime tests |
| --- | --- | --- | --- | --- |
| `scripts/deploy.bash` | Bash >= bản project quy định | `bash -n` target version. | ShellCheck `-s bash`; shfmt. | Sandbox/mocks; không deploy thật. |
| `scripts/health.sh` | POSIX sh, dash, ash | `sh -n` + parser matrix. | ShellCheck `-s sh`; portability review. | Runner images đại diện. |
| `scripts/setup.zsh` | Zsh | `zsh -n`. | Zsh-aware rules/review. | Zsh target versions. |
| `scripts/config.fish` | Fish | `fish -n`. | `fish_indent` check + review. | Fish target versions. |
| `scripts/maintain.ps1` | PowerShell 5.1 hoặc 7+ | `Parser.ParseFile` trên target engine. | PSScriptAnalyzer theo policy. | Pester/mocks/sandbox. |
| `scripts/legacy.cmd` | Windows CMD | Không có parse-only chuẩn toàn cục. | Review parser/escaping conventions. | Windows sandbox fixtures. |
| `tools/helper.py` | Python phiên bản quy định | `ast.parse`/compile. | Ruff/mypy nếu áp dụng. | Python runtime tests. |
| `tools/helper.js` | Node.js runtime quy định | `node --check`. | ESLint/TypeScript tools. | Node tests. |

Đây là **ma trận ví dụ**, không phải khẳng định shell/tool được cài trong project thật. Đối với repository cụ thể, phải đọc contract do nhóm quản lý; chỉ kiểm các script nằm trong phạm vi quyền và bài được giao.

## 52. Phân biệt syntax, semantics và execution context

Một script có thể có:

```sh
#!/bin/sh

output=/srv/app/current
printf '%s\n' "$output"
```

Parser chấp nhận grammar, ShellCheck không nhất thiết cảnh báo. Nhưng trong application thật:

- `/srv/app/current` có tồn tại không?
- Script có được phép tạo/đọc output đó không?
- Script có nhầm file của user khác không?
- Config path có chứa symlink không?
- Process có chạy với cwd và permissions phù hợp không?
- Output có thuộc policy/retention không?

**Static PASS không cấp quyền thao tác.** Mọi hành động xóa, move, chmod, upload hoặc deploy vẫn phải có explicit scope, authorization, dry-run và runtime validation.

## 53. Tìm nhiều script: phân biệt “tìm file” và “gọi shell”

Một CI job có thể muốn kiểm mọi `.sh` trong `scripts/`, nhưng không nên:

```sh
for file in $(find scripts -name '*.sh'); do
    bash -n "$file"
done
```

Vì command substitution + word splitting không an toàn với filenames có spaces/newlines.

### Lựa chọn

- Dùng file manifest/version-controlled list với API giữ mỗi filename đúng một record.
- POSIX `find -exec bash -n {} +` khi tool hỗ trợ và tất cả files đúng Bash dialect.
- Các CI frameworks có cách lọc file từ VCS/structured lists.
- Dùng language-specific tooling nhận directory target nếu hỗ trợ.
- Khi cần NUL-delimited stream, kiểm cả producer/consumer và shell target.

Nếu một folder chứa cả POSIX sh và Bash, **không ép tất cả vào cùng một parser** chỉ vì extension `.sh`.

## 54. Paths và option parsing trong công cụ lint

Một filename có thể là:

```text
scripts/my script.sh
scripts/-test.sh
```

Khi gọi CLI, quote arguments:

```sh
bash -n "./scripts/my script.sh"
```

Với tên bắt đầu `-`, một số tools hỗ trợ `--` để kết thúc option parsing; có thể dùng path prefix rõ hoặc API argument list.

### Lưu ý

- Không mọi utility/đời version hỗ trợ `--`.
- Command string xây từ user input rồi gọi `sh -c` không tương đương direct argv.
- Quote đúng không bảo đảm path được phép đọc hoặc repo đáng tin.
- Không follow symlink vào private directories chỉ để “lint toàn bộ”.
- Khi linter nhận file từ untrusted PR, chạy với permissions/secret isolation.

**Quality pipeline cũng có path/trust boundary giống những chương trình shell khác.**

## 55. Syntax check phải thất bại khi parser không tồn tại

Một job CI như:

```sh
if command -v dash >/dev/null 2>&1; then
    dash -n ./scripts/portable.sh
fi
```

có thể **bỏ qua check** nếu dash không được cài và vẫn báo success.

Nếu dash là shell target bắt buộc, logic đúng cần fail:

```sh
if ! command -v dash >/dev/null 2>&1; then
    printf 'ERROR: dash required by test matrix\n' >&2
    exit 127
fi

if dash -n ./scripts/portable.sh; then
    printf 'dash syntax PASS\n'
else
    printf 'dash syntax FAIL\n' >&2
    exit 1
fi
```

Đây là **đoạn minh họa cho CI**, không chạy các scripts của người dùng trong phiên này. Tool missing là **infrastructure failure**, không phải script hợp lệ.

## 56. Kiểm source sinh tự động và generated files

Một project có thể có template/script generator tạo shell source:

```text
template → render variables → generated.sh → execute
```

### Phân biệt thời điểm kiểm

- Kiểm template grammar riêng, nhưng template không nhất thiết là shell source hợp lệ.
- Kiểm generated source **sau render** bằng target parser.
- Phân tích source generated bằng ShellCheck nếu phù hợp.
- Không cho user data trở thành code injection trong template.
- Nếu generator thay đổi, test đầu ra representative fixtures.
- Đảm bảo generated file được kiểm chính là file sẽ được execute.
- Không chỉ kiểm một bản generated cũ không tương ứng deployment.
- Không dùng generated source từ production secrets làm log.

Static analysis trên **template trước render** không bảo đảm output cuối parse được.

## 57. `eval`, dynamic `source` và command strings giới hạn độ bao phủ

Ví dụ:

```sh
config_file=$1
. "$config_file"
```

Parser của entrypoint có thể PASS, nhưng `config_file` có thể chứa **arbitrary shell code** do caller/attacker kiểm soát.

### Static analysis sẽ khó biết

- `config_file` được truyền như thế nào.
- Nội dung file ở runtime.
- File có bị thay trước khi source không.
- Code trong file có phụ thuộc global shell state hay không.
- `eval`/command substitutions có tạo commands mới không.

### Ranh giới an toàn

- Dữ liệu config phải được **parse như dữ liệu**, không source như code nếu chưa tin cậy.
- Nếu thực sự nạp code, xác minh provenance, ownership và least privilege.
- Kiểm toàn bộ sourced scripts đã được quản lý, không chỉ entrypoint.
- Bổ sung runtime/integration tests trong sandbox.
- Không chấp nhận “ShellCheck PASS” như bằng chứng không có code injection.

## 58. False positive và false negative của static analysis

**False positive:** Analyzer cảnh báo một pattern nhưng trong contract cụ thể, behavior là chủ đích và đã được chứng minh an toàn.

**False negative:** Analyzer không cảnh báo nhưng script vẫn có bug hoặc lỗ hổng.

### Ví dụ

- Linter cảnh báo một biến có vẻ chưa định nghĩa, thực tế do service launcher inject theo contract.
- Linter không biết symlink bị thay giữa lúc script `realpath` và `rm`, nên không cảnh báo TOCTOU.
- Linter nhận diện quote thiếu nhưng không biết danh sách paths cần preserving arguments.
- Linter không mô hình hóa external utility options và locale toàn bộ.
- Script đúng syntax nhưng không có quyền đọc input.

### Cách xử lý

Gắn rule warning với **giả thuyết có thể kiểm**, kiểm contract, sửa root cause hoặc suppression có lý do; không tối ưu bằng số lượng warnings bằng 0 bất kể semantics.

## 59. Severity và baseline legacy code

Một repository cũ có thể có hàng trăm lint findings. Nếu bật “all warnings are errors” ngay, pipeline có thể khó triển khai.

### Lộ trình hợp lý

1. Chọn parser checks bắt buộc cho mọi file: errors do syntax không được bỏ qua.
2. Chốt analyzer/tool versions và config.
3. Ghi baseline các warnings hiện có.
4. Chặn warnings mới trong code thay đổi theo chính sách.
5. Ưu tiên warnings về security, quoting, data loss hoặc portability.
6. Lên kế hoạch giảm legacy warnings theo ownership.
7. Khi nâng strictness, công bố/kiểm review impact.
8. Không dùng `|| true` để giả baseline mọi lỗi.

Baseline không nên là “tắt toàn bộ lint”. Nó là trạng thái minh bạch giúp cải thiện theo thời gian.

## 60. Kiểm format không nên tự ghi trong bước gate

Một bước CI chỉ đọc có thể chạy:

```sh
shfmt -d ./scripts/portable.sh
```

Nó có thể xuất diff để người viết sửa. Nhưng `shfmt -w` sẽ **sửa file trên disk**, có thể tạo thay đổi ngoài ý định hoặc làm khó biết source nào được kiểm.

### Tổ chức

- Local developer pre-commit: có thể autoformat nếu được policy cho phép.
- CI quality gate: chạy check/diff, không tự sửa source.
- PR automation: nếu muốn commit format fixes, đó là workflow riêng được cấp quyền.
- Linter outputs phải được archive trong CI khi cần, nhưng xem chúng có chứa paths/secrets không.
- Không dùng formatter của dialect khác để “fix syntax”.

## 61. Static analysis trên Windows/PowerShell còn cần execution context

Một PowerShell parser/linter chạy trong CI Windows:

```text
Engine: PowerShell 7
Target application: Windows PowerShell 5.1
```

có thể PASS những cú pháp mới mà target cũ không hiểu.

### Kiểm đúng

- Parse bằng engine 5.1 nếu target support 5.1.
- Dùng PSScriptAnalyzer rules có kiểm version/compatibility khi được cấu hình.
- Smoke test bằng target engine trong sandbox.
- Tách lỗi module/cmdlet version khỏi syntax.
- Nếu code chỉ dùng PowerShell 7+, khai báo đúng minimum version và ngừng quảng cáo compatibility 5.1.
- Code module/profile có thể có side effects khi Import-Module; static AST parse không import module target.

**Mỗi engine/version là một điểm của support matrix**, không phải chỉ hệ điều hành Windows.

## 62. Shell options và environment làm sai khác kết quả

Một script có thể parse với `bash -n` nhưng runtime khi bật:

```sh
set -u
set -e
```

thể hiện lỗi khác, hoặc không hoạt động như mong đợi ở compound command/pipeline contexts. `pipefail` chỉ tồn tại ở một tập shells/versions và cần được chốt trong contract.

### Ngoài parser

- `IFS`, `LC_ALL`, `PATH`, `HOME`, `TMPDIR` có thể ảnh hưởng behavior.
- Shell functions/aliases thay command resolution.
- `shopt`/Zsh options thay expansion.
- stdin/TTY khác giữa terminal và CI.
- CWD khác khiến relative paths đổi.
- Concurrency và filesystem thay đổi sau precheck.

**Kiểm syntax ở đúng shell chưa bảo đảm môi trường runtime đúng.** Cần fixtures và integration tests đại diện.

## 63. Kiểm `exit`/`return` và errors có ý nghĩa nghiệp vụ

Trong shell:

```sh
if grep -q 'needle' file.txt; then
    printf 'found\n'
else
    printf 'not found or an error\n'
fi
```

Đây là syntax hợp lệ, nhưng `grep` exit 1 vì không match và exit 2 hoặc status lỗi theo implementation có semantics khác. Cùng dòng “not found or error” có thể che permission/IO errors.

### Thêm test

- Fixture có match.
- Fixture không match.
- File không đọc được trong sandbox.
- Tool không có hoặc option unsupported.
- Lỗi parser/source.
- Exit code propagation khi lệnh nằm trong function, pipe hoặc `if`.

Static analyzers phát hiện **một số** lỗi dùng status, nhưng không thay test contract của external utility.

## 64. Không coi “parse-only” như kiểm xác thực dữ liệu

Một script chứa:

```sh
TARGET=/srv/jobs
```

có thể hợp lệ. Nhưng command sau:

```sh
# Không chạy trong bài lab:
# rm -rf -- "$TARGET"
```

có thể gây mất dữ liệu nếu root policy không bảo vệ.

### Sự phân biệt

- Parser: câu lệnh hợp lệ.
- Static analyzer: có thể cảnh báo patterns đáng nghi.
- Security review: path authorization, symlink/TOCTOU, least privilege.
- Unit/integration tests: side effects chỉ trong sandbox.
- Deployment: backup/approval/rollback.

**Không dùng kết quả linter để tự động cho phép thao tác dữ liệu thật.**

## 65. Lint bằng local hooks, nhưng không thay CI

Một pre-commit hook có thể chạy ShellCheck/shfmt cho các files được thay trước khi commit. Tuy nhiên:

- Người dùng có thể bỏ hook hoặc môi trường không cài tools.
- Local versions có thể lệch CI.
- Hook chỉ nhận files đã staged/changed, bỏ sót dependencies.
- Hook có thể sửa file khi autofix bật.
- Hook do repo cung cấp vẫn là code chạy với quyền local user; phải tin cậy.
- CI là quality gate được quản lý tập trung, cần pin tool versions.
- Runtime tests vẫn cần chạy độc lập.

**Local hooks giúp feedback nhanh; CI kiểm tính nhất quán.**

## 66. Nên pin linter/formatter versions

Ví dụ rủi ro:

```text
Developer A: ShellCheck version X
Developer B: ShellCheck version Y
CI:           latest image tự cập nhật
```

Rule set và syntax support có thể khác, dẫn tới warnings lúc có lúc không.

### Chính sách

- Chọn container/image hoặc package versions được quản lý.
- Ghi phiên bản trong CI logs vừa đủ.
- Review updates theo dependency upgrade PR.
- Kiểm compatibility với minimum target shell.
- Không dựa vào `latest` như một bản build reproducible.
- Khi cập nhật, xem suppressions/baseline và runtime test outputs.
- Các local scripts có thể cung cấp command để kiểm đúng version.

Không nên pin mãi một version có lỗ hổng; pin giúp quản lý quá trình nâng cấp an toàn.

## 67. Chạy analyzer trên PR chưa tin cậy: tối thiểu đặc quyền

Một attacker có thể gửi thay đổi vào repo, kể cả files cấu hình linter, package scripts hoặc code hooks.

### Bảo vệ pipeline

- Không inject production secrets vào job lint PR chưa được tin cậy.
- Dùng runner/container cô lập với quyền filesystem/network hạn chế.
- Pin analyzer executable/dependencies.
- Không chạy `npm install` với untrusted lifecycle scripts nếu policy không cho phép; dùng quy trình package management có threat model rõ.
- Không `source` file repo để lấy environment trước khi lint.
- Hạn chế checkout token có write privileges.
- Cẩn thận với caches/artifacts có thể bị poisoning.
- Không echo env/args/secret config vào logs.
- Review thay đổi rule config như code bảo mật.

**Static check không có nghĩa toàn job không chạy code chưa tin cậy** nếu plugin/config/setup scripts được thực thi.

## 68. Script generator, templates và interpolated CI YAML

Một số workflows có lệnh sinh từ templates:

```text
CI YAML → shell command string → shell -c
```

Ở đây có **hai parser**: CI templating language và shell parser. YAML hợp lệ không chứng minh string shell sau interpolation hợp lệ.

### Cần kiểm

- Cú pháp YAML/CI pipeline.
- Cú pháp shell source **sau khi interpolation** với fixture data.
- Quoting của variables được CI inject.
- Không dùng untrusted branch name/PR title thành shell code.
- Correct argument boundaries khi gọi subprocess.
- Runtime status propagation.
- Environment được runner cung cấp.

Một chuỗi shell được tạo bởi YAML pipeline nên được xem như code thực thi; static linter trên file `.sh` khác không kiểm nó.

## 69. Exit statuses và báo cáo failure đúng

Một pipeline có thể cần phân biệt:

| Tình huống | Kết quả report |
| --- | --- |
| Parser executable không có | **Infrastructure FAIL**. |
| Parser chạy, syntax error | **Syntax FAIL**. |
| Formatter diff không rỗng | **Style FAIL**, nếu style là gate. |
| Linter có blocking diagnostics | **Static FAIL**. |
| Tool crash/timeout | **Tool FAIL/UNKNOWN**, không tự PASS. |
| Runtime fixture assertion thất bại | **Behavior FAIL**. |
| Mọi checks theo scope đạt | **PASS trong phạm vi**, không phải security certificate. |

### Tránh

- `|| true` sau checker bắt buộc.
- Pipeline `tee` che status.
- Chỉ search text “error” trong stdout thay vì kiểm exit code/structured diagnostics.
- Coi tool không in output là PASS dù process crash.
- Coi severity info như lỗi bảo mật nghiêm trọng nếu policy không nói vậy.
- Tuyên bố unsupported target đã được kiểm.

## 70. Review static findings theo mức rủi ro

Một workflow review:

1. Đọc diagnostic ID/line và rule documentation.
2. Xác định source thuộc interpreter/version nào.
3. Xem expansion, quoting, input trust và effects.
4. Thử minimal reproduction an toàn nếu không rõ.
5. Phân loại bug thật, false positive, style issue hay policy mismatch.
6. Sửa source/contract; suppression nếu có lý do.
7. Kiểm parser/linter lại.
8. Chạy runtime tests trên fixtures.
9. Kiểm thay đổi không làm sai behavior khi paths có spaces/newlines.
10. Với lệnh có side effects, cần authorization/backup/restore review riêng.

**Mục tiêu không chỉ là không còn dấu đỏ; mục tiêu là tăng bằng chứng script chạy đúng và an toàn trong target environment.**

## 71. Lab 1 — Syntax PASS nhưng lệnh runtime không có

Tạo file lab (chỉ trong workspace học tập):

```sh
#!/bin/sh

nonexistent_command_name
```

Kiểm **parse-only**:

```sh
sh -n ./lab1.sh
```

### Dự đoán và đáp án

Parser có thể PASS vì `nonexistent_command_name` là command name hợp lệ. Nếu thực thi file thật (không cần thực thi trong bài lab), shell có thể báo command not found. **Parser không kiểm lệnh trên PATH hoặc quyền**. Đây là ví dụ đầu tiên cho thấy syntax PASS không đồng nghĩa runtime PASS.

## 72. Lab 2 — Bash array khác POSIX sh

File mẫu:

```bash
#!/usr/bin/env bash

names=("alpha" "beta")
printf '%s\n' "${names[@]}"
```

Chỉ kiểm cú pháp:

```sh
bash -n ./lab2.bash
dash -n ./lab2.bash
```

Dòng `dash -n` chỉ chạy khi máy lab có dash và parser target yêu cầu. Bash parser trên bản phù hợp thường PASS, dash parser thường FAIL với `(`. Không có lệnh `printf` nào trong source phải thực thi để quan sát kết quả.

**Câu hỏi:** `bash -n` PASS có cho phép CI chạy file bằng `sh lab2.bash` không?

**Đáp án:** Không. Interpreter thật phải là Bash hoặc source phải được viết lại theo POSIX sh.

## 73. Lab 3 — Bashism có thể qua parse-only

File mẫu:

```sh
#!/bin/sh

name=demo
if [[ "$name" == demo ]]; then
    printf 'matched\n'
fi
```

Thử:

```sh
sh -n ./lab3.sh
shellcheck -s sh ./lab3.sh
```

### Phân tích

Một số shells có thể coi `[[` như command name thông thường nên **parse PASS**, nhưng runtime fail khi command không tồn tại. ShellCheck có thể cảnh báo dùng Bash-only construct trong POSIX sh.

**Sửa portable:**

```sh
if [ "$name" = demo ]; then
    printf 'matched\n'
fi
```

### Bài học

Syntax checks và portability/static rules bổ sung nhau; không suy rằng mọi bashism đều bị parser bắt.

## 74. Lab 4 — ShellCheck và biến không quote

File lab:

```sh
#!/bin/sh

path='file with spaces.txt'
printf '%s\n' $path
```

Nếu có ShellCheck:

```sh
shellcheck -s sh ./lab4.sh
```

### Dự đoán

Có thể xuất hiện `SC2086` do unquoted expansion. Sửa cơ bản:

```sh
printf '%s\n' "$path"
```

### Câu hỏi

Nếu `$path` chứa **nhiều filenames**, có nên quote cả string rồi coi đã sửa?

**Đáp án:** Không tự động. Một string chứa danh sách tên file có thể là mô hình dữ liệu sai; cần positional parameters, Bash arrays hoặc record stream an toàn tùy contract.

## 75. Lab 5 — Formatter và analyzer phát hiện khác nhau

Tệp mẫu Bash:

```bash
#!/usr/bin/env bash

name="demo"

if [[ -n "$name" ]]; then
printf '%s\n' "$name"
fi
```

Chỉ chạy non-mutating checks:

```sh
bash -n ./lab5.bash
shellcheck -s bash ./lab5.bash
shfmt -d ./lab5.bash
```

### Quan sát

- Parser thường chấp nhận syntax.
- ShellCheck có thể không cảnh báo đáng kể cho logic đơn giản.
- `shfmt` có thể đề nghị indent `printf`.
- Style diff khác syntax error.
- **Không dùng `shfmt -w`** nếu workflow chỉ kiểm và chưa cho phép ghi file.

## 76. Lab 6 — PowerShell AST không chạy source

Đoạn PowerShell dùng here-string thiếu `}`:

```powershell
$source = @'
function Get-Demo {
    Write-Output "hello"
'@

$tokens = $null
$errors = $null

[void][System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$errors
)

Write-Output "Error count: $($errors.Count)"
foreach ($problem in $errors) {
    Write-Output $problem.Message
}
```

### Dự đoán

Parser báo thiếu đóng function block; `Write-Output "hello"` **bên trong source** không được gọi. Wrapper PowerShell đang chạy để gọi parser, nhưng nó không `Invoke-Expression` snippet.

### Giới hạn

Kết quả phụ thuộc phiên PowerShell đang dùng; Parser API không chứng minh các cmdlets/permissions của script runtime.

## 77. Lab 7 — Python AST parse trong bộ nhớ

```python
import ast

cases = {
    "valid": "name = 'demo'\nprint(name)\n",
    "invalid": "if True\n    print('oops')\n",
}

for label, source in cases.items():
    try:
        ast.parse(source)
    except SyntaxError as exc:
        print(label, "FAIL:", type(exc).__name__)
    else:
        print(label, "PASS")
```

### Kết quả

`valid` parse PASS; `invalid` lỗi vì thiếu dấu `:`. Code trong strings không được thực thi và không tạo `.pyc`.

**Câu hỏi:** Có kiểm được import `some_missing_package` bằng AST parser không?

**Đáp án:** Không. Đó là runtime/dependency concern, không phải grammar parser.

## 78. Lab 8 — Node.js và TypeScript là hai parser targets

JavaScript mẫu:

```javascript
const value = 3;
console.log(value);
```

Kiểm:

```sh
node --check ./lab8.js
```

Đoạn TypeScript:

```typescript
const value: number = 3;
```

cần toolchain TypeScript đúng version, không dùng `node --check` làm tiêu chí duy nhất. `tsc --noEmit` có thể phù hợp để kiểm types/compiler errors theo project config.

**Bài học:** Filename extension không quyết định mọi thứ, nhưng source language và runtime/build contract mới quyết định parser.

## 79. Lab 9 — Batch expansion không có parse-only mode chuẩn

Một `.cmd` mẫu:

```bat
@echo off
set "count=1"
(
    set "count=2"
    echo %count%
)
```

### Câu hỏi

1. Trong batch CMD thường gặp, `echo` có thể in `1` hay `2`?
2. `cmd /c lab9.cmd` có phải lệnh parse-only?
3. Có nên chạy một batch file xóa dữ liệu thật để “test syntax” không?

**Đáp án:** (1) Có thể in `1` vì percent expansion diễn ra khi block được parse. (2) Không; `/c` thực thi command. (3) Không; cần sandbox, fixtures và tách code nguy hiểm khỏi test mode.

## 80. Lab 10 — Thiết kế quality gate cho nhiều ngôn ngữ

Project giả lập:

```text
scripts/check.sh    → POSIX sh trên dash và BusyBox ash
scripts/repair.ps1  → PowerShell 7+
```

Thiết kế pipeline:

```text
1. Kiểm required tools đã cài và đúng versions.
2. Parse check.sh bằng sh/dash/ash targets.
3. ShellCheck -s sh và shfmt check.
4. Parse repair.ps1 qua PowerShell 7 Parser.ParseFile.
5. PSScriptAnalyzer theo policy.
6. Unit tests với temp workspace và mocked side effects.
7. Runtime matrix kiểm version/env/permissions.
8. Báo source errors tách biệt tool failures.
```

### Bài tập

- ShellCheck không có, pipeline có được PASS?
- PowerShell parse PASS, nhưng parameter runtime chỉ có ở PowerShell mới hơn target thì sao?
- Linter PASS nhưng script xóa nhầm root thì sao?

**Đáp án:** (1) Không nếu tool bắt buộc; đó là infrastructure FAIL. (2) Cần kiểm đúng minimum version/parameter và runtime tests. (3) Cần authorization, filesystem boundary, safe tests và review, vì lint không chứng minh an toàn nghiệp vụ.

## 81. Bảng chẩn đoán lỗi kiểm thử tĩnh

| Triệu chứng | Nguyên nhân có thể | Bước chẩn đoán tiếp theo |
| --- | --- | --- |
| `bash -n` PASS nhưng `sh` báo lỗi. | Dùng Bash-specific grammar hoặc shell version khác. | Xác định launcher thực; kiểm `sh -n`, ShellCheck `-s sh`, runtime test. |
| `sh -n` PASS nhưng `[[` báo not found. | Parser coi `[[` là command name, không kiểm behavior. | Viết lại POSIX `[ ]` hoặc chốt Bash target. |
| `dash -n` báo lỗi ở `(`. | Bash array syntax hoặc process substitution. | Đổi source sang POSIX hoặc chạy bằng Bash đã pin. |
| ShellCheck SC2086. | Unquoted expansion có word splitting/globbing. | Review data model; quote hoặc array/argv. |
| ShellCheck cảnh báo shell dialect. | Shebang/`-s` không khớp target. | Xác định runtime, không chỉnh flag để che cảnh báo. |
| ShellCheck không phân tích sourced file. | Path động hoặc file lookup khác. | Kiểm từng source, annotation đáng tin theo policy. |
| ShellCheck warning ở code generated. | Source có template/indirection. | Kiểm output sau render và generator. |
| `shfmt` đề nghị diff, ShellCheck PASS. | Style khác, không nhất thiết logic lỗi. | Format theo policy, kiểm semantic diff. |
| `shfmt` không parse Zsh/Fish. | Wrong language/parser. | Dùng `zsh -n`, `fish -n`, tools tương ứng. |
| `checkbashisms` không có. | Tool chưa được cài. | Fail infrastructure khi required hoặc sửa CI image. |
| Parser báo lỗi quote/here-doc cuối file. | Delimiter không đóng hoặc CRLF/line ending. | Kiểm exact lines/encoding/quoting. |
| Script chỉ fail Bash 3.x. | Dùng grammar/feature mới hơn. | Test minimum target version. |
| PowerShell Parser PASS, command not found. | AST không kiểm cmdlet/runtime. | Kiểm module/cmdlet/params trong target session. |
| PowerShell 7 PASS, 5.1 fail parse. | Syntax/version compatibility. | Parse trên 5.1 nếu hỗ trợ. |
| `Invoke-ScriptAnalyzer` không được nhận diện. | Module chưa cài/không load. | Xác minh dependency, không coi result rỗng là PASS. |
| PSScriptAnalyzer quá nhiều warnings. | Legacy code hoặc rule policy đổi. | Pin version, baseline, ưu tiên security issues. |
| PSScriptAnalyzer có false positive. | Analyzer thiếu context. | Review contract và suppression hẹp có lý do. |
| CMD `cmd /c` chạy nhầm action. | Tưởng `/c` là parse-only. | Dừng; chỉ smoke test trong sandbox. |
| Batch `echo %count%` in giá trị cũ. | Percent expansion khi parse block. | Xem delayed expansion và data chứa `!`. |
| Python AST parse PASS, import fail. | Runtime dependencies/venv khác. | Chạy unit tests đúng interpreter. |
| `py_compile` tạo `.pyc` không mong đợi. | Compiler ghi bytecode cache. | Dùng AST parse hoặc temp output được quản lý. |
| Node `--check` fail trên TypeScript. | Dùng sai parser cho `.ts`. | TypeScript compiler/checker đúng version. |
| ESLint job ghi cache. | Tool config/cache được bật. | Xem flags, output paths và CI isolation. |
| CI không dừng khi ShellCheck lỗi. | `|| true` hoặc pipeline che status. | Capture checker status, `pipefail` khi có. |
| CI báo PASS khi tool chưa cài. | Skip condition không fail. | Tool availability là gate bắt buộc. |
| Git hook PASS nhưng CI fail. | Tool versions/config khác. | Pin versions và chạy cùng policy. |
| Linter sạch nhưng delete sai root. | Static rules không biết path authorization. | Runtime sandbox, review security boundaries. |
| Script fail chỉ trên BusyBox. | External utility/shell options khác. | Test image thật, capability behavior. |
| Warning báo biến unset nhưng runtime có. | Biến được launcher inject. | Ghi contract và test `set/unset` trong process. |
| Syntax hợp lệ nhưng service crash. | Permissions, cwd, env, TTY, network. | Runtime/integration test đúng service account. |

**Bảng là bản đồ giả thuyết**, không phải cách kết luận tự động. Nên thu exit status, interpreter version, tool version và log đã redact trước khi sửa source.

## 82. Bài tập tự kiểm tra và đáp án

### Bài 1 — Syntax check

**Hỏi:** `bash -n` thành công chứng minh điều gì?

**Đáp án:** Bash parser của version đang gọi đọc được source theo grammar. Không chứng minh script chạy đúng, lệnh ngoài tồn tại hoặc an toàn dữ liệu.

### Bài 2 — Ngôn ngữ đích

**Hỏi:** File `#!/bin/sh` đã PASS `bash -n` có đủ để gọi POSIX portable không?

**Đáp án:** Không. Phải kiểm grammar/semantics theo POSIX sh target và parser matrix (dash/ash), static portability rules, runtime tests.

### Bài 3 — Shebang

**Hỏi:** Khi chạy `sh ./script.sh`, shebang `#!/usr/bin/env bash` có quyết định parser không?

**Đáp án:** Không. Caller đã gọi `sh`, nên parser là shell được `sh` chọn.

### Bài 4 — Static analysis

**Hỏi:** ShellCheck có thực thi toàn bộ script được kiểm để tìm lỗi không?

**Đáp án:** Không theo cách thông thường; nó phân tích source tĩnh. Linter program/plugins vẫn là code đang chạy và có quyền, cần tin cậy.

### Bài 5 — Bash array

**Hỏi:** Vì sao `names=(a b)` không nằm trong target POSIX sh?

**Đáp án:** Đây là Bash array assignment syntax, không được POSIX shell grammar yêu cầu.

### Bài 6 — `[[ ]]`

**Hỏi:** Vì sao có shell `sh -n` PASS file dùng `[[ ]]` nhưng runtime fail?

**Đáp án:** Parser có thể coi `[[` là simple command name. Parse-only không chứng minh builtin/command tồn tại.

### Bài 7 — `command -v`

**Hỏi:** Có command `grep` trên PATH có chứng minh `grep -P` hỗ trợ PCRE không?

**Đáp án:** Không. Cần behavior probe/runtime test theo implementation và input contract.

### Bài 8 — `shfmt`

**Hỏi:** `shfmt` và ShellCheck có cùng nhiệm vụ không?

**Đáp án:** Không. shfmt chủ yếu format/parse shell source, ShellCheck cảnh báo patterns coding/logic/portability.

### Bài 9 — `shfmt -w`

**Hỏi:** Vì sao không dùng `shfmt -w` trong CI gate chỉ đọc?

**Đáp án:** `-w` có thể sửa file. Chế độ diff/check không ghi phù hợp hơn cho validation.

### Bài 10 — `checkbashisms`

**Hỏi:** `checkbashisms` PASS có chứng minh mọi GNU/BSD utility options portable không?

**Đáp án:** Không. Nó hướng vào một số Bash-specific constructs, không kiểm hết external tools.

### Bài 11 — Shell version

**Hỏi:** Vì sao phải kiểm trên minimum Bash/PowerShell version thay vì chỉ latest?

**Đáp án:** Parser/grammar và APIs có thể đổi; source có thể parse ở bản mới nhưng không ở bản cũ.

### Bài 12 — PowerShell AST

**Hỏi:** `Parser.ParseFile` có thực thi command trong `.ps1` được đọc không?

**Đáp án:** Không. Nó tạo AST/tokens/errors; wrapper gọi API vẫn là process có thực thi.

### Bài 13 — `Invoke-Expression`

**Hỏi:** Có nên dùng `Invoke-Expression` để “chỉ kiểm syntax” không?

**Đáp án:** Không. Nó thực thi source; dùng PowerShell Parser API.

### Bài 14 — PSScriptAnalyzer

**Hỏi:** `Invoke-ScriptAnalyzer` có sẵn trong mọi PowerShell installation không?

**Đáp án:** Không. Module cần được quản lý/cài theo toolchain contract.

### Bài 15 — PowerShell command

**Hỏi:** `.ps1` parse PASS có chứng minh cmdlet mới được hỗ trợ ở Windows PowerShell 5.1?

**Đáp án:** Không. Cần target engine/module/parameter availability và runtime tests.

### Bài 16 — Severity

**Hỏi:** Có nên tự động fail trên mọi Information warning của mọi analyzer?

**Đáp án:** Tùy quality policy. Cần chốt severity, baseline và tool versions; không mặc định mọi rule ngang mức.

### Bài 17 — Suppression

**Hỏi:** Khi gặp false positive, bước đầu tiên là tắt toàn bộ rule?

**Đáp án:** Không. Hiểu rule/context, sửa code nếu cần, suppression phạm vi nhỏ với lý do được review.

### Bài 18 — CMD

**Hỏi:** `cmd /c myscript.cmd` là parse-only checker?

**Đáp án:** Không. Nó chạy script; batch cần review và safe runtime tests trong sandbox.

### Bài 19 — CMD percent

**Hỏi:** `%VAR%` trong parenthesized batch block có thể khác giá trị sau `set` vì sao?

**Đáp án:** Percent expansion có thể diễn ra lúc block được parse, trước khi các lệnh bên trong chạy.

### Bài 20 — Python AST

**Hỏi:** `ast.parse` có chạy `print` nằm trong source string không?

**Đáp án:** Không. Nó tạo syntax tree.

### Bài 21 — Bytecode

**Hỏi:** `python -m py_compile` có bảo đảm không ghi file không?

**Đáp án:** Không. Có thể tạo `.pyc`/`__pycache__`.

### Bài 22 — Node.js

**Hỏi:** `node --check` có kiểm TypeScript type errors không?

**Đáp án:** Không. Cần TypeScript parser/compiler/type checking phù hợp.

### Bài 23 — Mixed languages

**Hỏi:** Shell script gọi `python helper.py` và qua `bash -n`, Python helper có chắc đúng syntax không?

**Đáp án:** Không. Bash chỉ parse dòng gọi lệnh; helper cần kiểm bằng Python parser.

### Bài 24 — CI tool missing

**Hỏi:** ShellCheck không có trên runner nhưng step skip và success, có coi là đạt quality gate không?

**Đáp án:** Không nếu ShellCheck là required tool. Đó là infrastructure failure.

### Bài 25 — `|| true`

**Hỏi:** Vì sao không thêm `|| true` sau linter bắt buộc?

**Đáp án:** Nó có thể che violations, tool missing và tool crashes.

### Bài 26 — Pipelines

**Hỏi:** `shellcheck file | tee log` có thể báo pipeline status 0 dù ShellCheck fail không?

**Đáp án:** Có trên shell không áp `pipefail`, vì status thường từ command cuối; phải capture đúng analyzer status.

### Bài 27 — CI security

**Hỏi:** Static tool không thực thi application source có nghĩa job an toàn chạy với production secrets?

**Đáp án:** Không. Config/plugins/setup scripts có thể chạy code; cần isolation, pin dependencies và hạn chế secrets.

### Bài 28 — Generated script

**Hỏi:** Template parse PASS có chứng minh generated shell source sau interpolation parse PASS không?

**Đáp án:** Không. Kiểm source đã render với test data, đồng thời chống code injection khi render.

### Bài 29 — Runtime

**Hỏi:** Linter PASS có đủ cho phép chạy `rm -rf` trên production không?

**Đáp án:** Không. Cần path authorization, sandbox tests, review destructive effects, quyền và backup/rollback.

### Bài 30 — Quy trình tổng thể

**Hỏi:** Chuỗi kiểm chứng tốt cho một script tự động hóa là gì?

**Đáp án:** Chốt interpreter/version → parser check → static rules/format → portability matrix → runtime tests trên fixtures → integration/security review → triển khai có giám sát và recovery.

## 83. Checklist kiểm cú pháp và phân tích tĩnh

- [ ] Có xác định đúng **ngôn ngữ của mỗi file**?
- [ ] Có biết launcher thật gọi `sh`, `bash`, `pwsh`, `cmd` hay executable khác?
- [ ] Có phân biệt shebang với interpreter được caller gọi tường minh?
- [ ] Có chốt minimum shell/runtime version theo deployment?
- [ ] File POSIX sh có được kiểm bằng shell target (`dash`, BusyBox ash nếu áp dụng)?
- [ ] File Bash có được kiểm `bash -n` trên target versions?
- [ ] Không coi Bash POSIX mode là chứng nhận toàn bộ chuẩn POSIX?
- [ ] Có phân biệt syntax error với command not found/runtime error?
- [ ] Có áp ShellCheck với `-s` đúng dialect?
- [ ] Có xem đúng warning code/line và input contract trước khi sửa?
- [ ] Có tránh sửa warning bằng quote một string-list sai mô hình?
- [ ] Có kiểm word splitting, pathname expansion và `"$@"`/arrays?
- [ ] Có kiểm control-flow và exit status propagation?
- [ ] Có xét sourced files và generated code được chạy thật?
- [ ] Có tránh `eval` và dynamic execution từ untrusted input?
- [ ] Nếu shfmt là style gate, có dùng chế độ diff/check không ghi file?
- [ ] Có phân biệt formatter với analyzer?
- [ ] Có cần `checkbashisms` hoặc target portability review không?
- [ ] Zsh scripts có chạy `zsh -n` theo target?
- [ ] Fish scripts có `fish -n`/format checking theo version?
- [ ] PowerShell scripts có dùng Parser AST thay vì dot-source/Invoke-Expression?
- [ ] PowerShell 5.1 và 7+ được kiểm theo support policy?
- [ ] PSScriptAnalyzer module và version có được quản lý?
- [ ] PSScriptAnalyzer rules/severities/settings đã được review?
- [ ] CMD/batch có tránh gọi `cmd /c` như parse-only?
- [ ] Batch code được review `%VAR%`, `!VAR!`, `call`, `for`, escaping?
- [ ] Python helpers có dùng parser/compile đúng version?
- [ ] Nếu dùng `py_compile`, có kiểm `.pyc` output side effects?
- [ ] Node JS helpers có dùng `node --check` đúng module/version?
- [ ] TypeScript có compiler/type checker riêng, không ép Node JS parser?
- [ ] External command behavior được test độc lập khỏi shell syntax?
- [ ] Có xác minh tool chạy thành công, không chỉ log trống?
- [ ] Khi required checker thiếu, CI báo infrastructure FAIL?
- [ ] Có tránh `|| true` che checker nonzero?
- [ ] Có giữ đúng exit status khi dùng pipeline/`tee`?
- [ ] CI/local hooks có dùng pinned tool versions và cùng config?
- [ ] PR chưa tin cậy có chạy linter trong sandbox không có production secrets?
- [ ] Config/plugins/autofix/cache có được review và giới hạn tác dụng phụ?
- [ ] Có phân biệt false positive, false negative và code bug thật?
- [ ] Suppressions có ID, lý do, phạm vi hẹp và review?
- [ ] Có baseline/quality gate được quản lý khi code legacy nhiều warnings?
- [ ] Có runtime unit tests với fixtures và temp workspace riêng?
- [ ] Có test path chứa spaces, newline, Unicode và leading hyphen?
- [ ] Có kiểm permissions/cwd/PATH/locale trong target integration tests?
- [ ] Có thêm security review với path traversal, quoting và side effects?
- [ ] Không tuyên bố lint PASS là chứng minh xóa/move/deploy an toàn?
- [ ] Có báo errors theo lớp syntax/static/style/tool/runtime riêng?
- [ ] Có ghi phiên bản interpreter, tool và scope kiểm chứng vào CI report?
- [ ] Có chạy lại đúng entrypoint/service/runner từng fail sau khi sửa?

## 84. Tài liệu tham khảo

Đối chiếu theo **đúng phiên bản** các công cụ và target engines, vì flags/rules/grammar có thể thay theo thời gian:

1. [GNU Bash Manual — Invoking Bash](https://www.gnu.org/software/bash/manual/html_node/Invoking-Bash.html): options như `-n`, invocation mode.
2. [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): startup và môi trường khi kiểm/runtime.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell grammar, expansion, commands.
4. [ShellCheck documentation](https://www.shellcheck.net/): static analysis và rule codes.
5. [ShellCheck GitHub repository](https://github.com/koalaman/shellcheck): CLI options, directives và shell support.
6. [shfmt / mvdan/sh](https://github.com/mvdan/sh): parser, formatter và flags.
7. [checkbashisms manual](https://manpages.debian.org/testing/devscripts/checkbashisms.1.en.html): Bashism detection trong scripts.
8. [Zsh manual](https://zsh.sourceforge.io/Doc/Release/): grammar, invocation/options và startup.
9. [Fish shell documentation](https://fishshell.com/docs/current/): `fish -n`, `fish_indent`, syntax khác POSIX.
10. [Microsoft Learn — PowerShell Parser.ParseFile](https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parsefile): PowerShell AST parse.
11. [Microsoft Learn — PowerShell Parser.ParseInput](https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parseinput): parse source string.
12. [PSScriptAnalyzer repository](https://github.com/PowerShell/PSScriptAnalyzer): module, rules/settings.
13. [Microsoft Learn — `Invoke-ScriptAnalyzer`](https://learn.microsoft.com/en-us/powershell/module/psscriptanalyzer/invoke-scriptanalyzer): rule invocation và output.
14. [Microsoft Learn — Windows CMD](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): CMD parameters và startup rules.
15. [Microsoft Learn — `for`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for): `%` trong CMD interactive và batch.
16. [Python — `ast`](https://docs.python.org/3/library/ast.html): parsing và AST.
17. [Python — `py_compile`](https://docs.python.org/3/library/py_compile.html): compilation và output files.
18. [Python — `compileall`](https://docs.python.org/3/library/compileall.html): module compilation.
19. [Node.js CLI — `--check`](https://nodejs.org/api/cli.html#-c---check): syntax check theo Node version.
20. [TypeScript compiler options](https://www.typescriptlang.org/tsconfig/): compiler configuration và `noEmit`.
21. [ESLint documentation](https://eslint.org/docs/latest/): JavaScript lint rules/config/plugins.

**Giới hạn:** Parser và static analyzer kiểm theo mô hình language/rule set, không thể chứng minh toàn bộ correctness, security hoặc production behavior. Các lab chỉ minh họa trong workspace được phép; không dùng static tools như lý do để thực thi code không tin cậy với quyền cao. Script có `source`, `eval`, templates, dynamic command strings và external utilities cần các kiểm thử bổ sung và review riêng.

## 85. Tổng kết

**Kiểm tra cú pháp và phân tích tĩnh phải đúng ngôn ngữ, đúng phiên bản và đúng mục tiêu.** `bash -n`/`sh -n` kiểm grammar của shell được gọi; `dash -n` hoặc target shell khác giúp phát hiện một số lỗi portable. ShellCheck phân tích patterns coding/quoting/portability, `shfmt` chủ yếu kiểm format, còn Zsh/Fish có parser và tooling riêng. PowerShell AST ParseFile/ParseInput kiểm source mà không thực thi statements của script; PSScriptAnalyzer thêm quy tắc tĩnh. CMD/batch không có parse-only mode tổng quát tương đương, nên cần review và runtime tests trên dữ liệu giả. Python/Node/TypeScript helpers phải được kiểm bằng parser/toolchain của chính ngôn ngữ chúng.

**Parse PASS không chứng minh tool runtime tồn tại, quyền truy cập đúng, file path an toàn hoặc nghiệp vụ không lỗi.** Static PASS cũng không loại bỏ false negatives, code được tạo động, external command semantics, TOCTOU hay command injection. Chốt dialect/version, đọc rules có ý nghĩa và quản lý suppressions có lý do. Với CI, bảo đảm checker thực sự chạy, giữ exit code nguồn, pin tools và cô lập untrusted configs/plugins khỏi secrets.

Một pipeline đáng tin đi theo thứ tự **target contract → syntax checks → static analysis/style → portability matrix → runtime fixtures/integration → security review và deployment verification**. Khi thiếu checker bắt buộc phải báo lỗi hạ tầng; khi source cần sửa hãy sửa đúng semantics; khi thao tác có thể gây mất dữ liệu, luôn có authorization, sandbox, backup/rollback và quan sát hậu điều kiện. Đó là cách biến kiểm thử tĩnh từ một dấu tích xanh thành bằng chứng có giá trị cho automation an toàn, dễ kiểm tra và có thể bảo trì.
