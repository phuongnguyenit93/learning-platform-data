# Giữ đối số nguyên vẹn và xác định rõ chương trình đích

Giả sử một ứng dụng tự động hóa cần mở một file có tên `Báo cáo tháng 12; final.txt`. Nếu lập trình viên ghép tên file vào chuỗi lệnh rồi đưa chuỗi đó cho shell, dấu cách và dấu chấm phẩy có thể bị phân tích như **cú pháp điều khiển**, thay vì là một phần của **một đối số tên file**. Một nguy cơ khác xuất hiện khi ứng dụng gọi `converter` theo tên trần: nếu `PATH` hoặc thư mục làm việc bị thay đổi, chương trình được chạy **không nhất thiết là executable mà tác giả định gọi**.

Trong chương **Bảo mật** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào hai điều kiện nền tảng để gọi công cụ bên ngoài an toàn:

1. **Giữ nguyên ranh giới đối số:** dữ liệu được truyền dưới dạng danh sách argument (argv) có cấu trúc, không biến thành mã shell hoặc bị tách/gộp ngoài ý muốn.
2. **Xác định rõ chương trình đích:** executable được chọn bằng đường dẫn, nguồn gốc và môi trường tra cứu đáng tin, không chỉ bằng một tên có thể trỏ đến chương trình khác.

Những điều này liên quan trực tiếp tới Bash, PowerShell, CMD, đường dẫn, quoting, biến môi trường, `PATH`, luồng stdin/stdout/stderr và exit status. Một lời gọi đúng cú pháp nhưng chọn sai executable hoặc đưa input vào option sai vẫn có thể gây tác dụng phụ nghiêm trọng.

**Mục tiêu học tập**

- Phân biệt **command text**, **executable identity**, **argv**, **environment** và **working directory**.
- Hiểu khác biệt giữa gọi trực tiếp executable và gọi qua shell.
- Giữ một argument có dấu cách, quote, `$`, `&`, newline hoặc wildcard không bị phân tách hay nội suy lại.
- Nhận biết **shell injection**, **argument/option injection**, **PATH hijacking** và sai lệch do symlink hoặc tool wrapper.
- Xây lời gọi an toàn qua Bash, POSIX `sh`, PowerShell, CMD, Python `subprocess` và Node.js `child_process`.
- Áp dụng allowlist chương trình, kiểm tra đường dẫn, dùng `--` khi công cụ hỗ trợ, truyền stdin hoặc cấu trúc dữ liệu qua API.
- Tạo bộ kiểm thử cho filename bất thường, exit codes, stdout/stderr, Windows/Unix và môi trường CI.

> **Lưu ý an toàn:** Chỉ thử với lệnh vô hại, tệp giả và chương trình do bạn sở hữu. Bài này không yêu cầu chạy mã nhận từ nguồn không tin cậy, thay `PATH` toàn hệ thống, nâng quyền hoặc xóa/ghi đè dữ liệu thật.

## 1. Lời gọi process có nhiều thành phần khác nhau

Một ứng dụng gọi công cụ ngoài có thể được mô hình hóa như sau:

```text
process invocation
    executable   : chương trình cần chạy
    arguments    : danh sách chuỗi có ranh giới từng phần tử
    environment  : biến môi trường của process con
    cwd          : thư mục làm việc lúc tạo process
    stdin        : dữ liệu đầu vào hoặc EOF
    stdout       : dữ liệu đầu ra
    stderr       : thông báo chẩn đoán
    exit status  : kết quả process theo hợp đồng
```

**Không phải mọi thành phần đều là một command string.** Trên hệ POSIX, API thuộc họ `execve` nhận pathname executable, một mảng `argv` và environment. Trên Windows, `CreateProcess` có hợp đồng riêng về application name và command line; các runtime thường cung cấp API argument list để lập trình viên không phải tự ghép string.

Một lỗi thường gặp là gom toàn bộ phần trên thành chuỗi:

```text
"cd " + cwd + " && " + tool + " " + input + " > " + output
```

Đây không còn là dữ liệu có cấu trúc. Chuỗi ấy đòi shell phân tích cú pháp, mở rộng biến và áp các toán tử điều khiển. Khi `cwd`, `tool`, `input` hoặc `output` không hoàn toàn được kiểm soát, ranh giới code/data rất dễ bị phá vỡ.

## 2. “Một đối số” không đồng nghĩa “một từ có dấu cách”

Xét ba chuỗi tên file giả:

```text
report final.txt
data;review.csv
team[2026]*.txt
```

Trong một **argument vector**, mỗi chuỗi trên có thể là **chính xác một phần tử**. Trong một command string do shell đọc, dấu cách, `;`, `[` và `*` có thể mang ý nghĩa cú pháp hoặc kích hoạt expansion, tùy shell.

Ví dụ một chương trình nhận:

```text
argv[0] = "viewer"
argv[1] = "--input"
argv[2] = "report final.txt"
```

khác hoàn toàn với:

```text
argv[0] = "viewer"
argv[1] = "--input"
argv[2] = "report"
argv[3] = "final.txt"
```

Cùng các ký tự hiển thị nhưng **số lượng và ranh giới đối số khác**, khiến chương trình chọn input khác hoặc báo lỗi.

## 3. Command text là một ngôn ngữ, argv là dữ liệu

Trong Bash, chuỗi:

```bash
printf '%s\n' alpha beta
```

được shell parse thành executable/builtin `printf` và các arguments. Dấu quote trong `'%s\n'` là **cú pháp của shell**, không phải một phần của giá trị format string nhận được.

Trong API gọi trực tiếp:

```python
import subprocess

subprocess.run(
    ["python3", "--version"],
    check=True,
)
```

runtime nhận **hai phần tử** trong danh sách arguments và gọi chương trình theo giao diện process. Nó không cần phân tích thêm các ký tự shell do người dùng ghép vào một chuỗi; tuy nhiên **tên `python3` vẫn có thể được tra cứu theo `PATH`**. Giữ argv nguyên vẹn và chọn executable đáng tin là **hai nhiệm vụ riêng**.

Một process vẫn có thể nhận option có ý nghĩa nguy hiểm dù argv được giữ đúng. Vì vậy “không dùng shell” **giảm một lớp rủi ro**, không thay thế validation của ứng dụng đích.

## 4. Sơ đồ hai ranh giới tin cậy

```mermaid
flowchart TD
    A["Đầu vào người dùng / cấu hình / CI"] --> B["Validator / allowlist"]
    B --> C["Chọn executable đáng tin"]
    B --> D["Xây argv theo từng phần tử"]
    C --> E["Process creation API"]
    D --> E
    E --> F["Chương trình đích"]
    F --> G["Option parser của chương trình"]
    G --> H["File, network, dữ liệu"]
    B -. "Tránh ghép command string" .-> I["Shell parser"]
    I -. "Nếu dùng sai" .-> F
```

Cần kiểm lần lượt:

- **Ai được quyền chọn executable?** Người dùng có được đưa đường dẫn tùy ý không?
- **Ai xác định option?** Dữ liệu người dùng có thể trở thành cờ mới không?
- **Ai parse dữ liệu?** Bash, PowerShell, CMD, chương trình đích hay thư viện?
- **Process chạy dưới quyền nào?** Môi trường, `cwd`, `PATH`, credentials nào được thừa hưởng?

Không có một hàm quote đơn lẻ giải quyết tất cả bốn câu hỏi.

## 5. Shell injection và argument injection là hai lỗi khác nhau

**Shell injection** xảy ra khi dữ liệu ngoài ý muốn trở thành cú pháp shell. Ví dụ chuỗi chứa `;`, `|` hoặc `$(...)` được ghép vào `bash -c`.

**Argument/option injection** xảy ra khi giá trị dù được truyền nguyên vẹn như một argument vẫn bị **option parser của chương trình đích** hiểu là cờ hoặc hành động khác. Một filename tên `--output=/somewhere` có thể bị tool coi như option nếu đặt sai vị trí và thiếu delimiter.

| Tình huống | Rủi ro chính | Cách xử lý |
| --- | --- | --- |
| Dữ liệu nối vào `sh -c` | Shell injection | Không dùng shell; truyền argv |
| Filename bắt đầu bằng `-` | Option injection | `--` nếu tool hỗ trợ, hoặc path dạng `./...`/API phù hợp |
| Tên command tra qua `PATH` không tin cậy | PATH hijacking | Executable path đáng tin, kiểm môi trường tra cứu |
| Dữ liệu thành regex/SQL/URL của tool | Injection theo ngôn ngữ riêng của tool | Parser/schema/API chuyên biệt, không chỉ quote shell |
| Process chạy dưới quyền cao | Side effects lớn hơn | Least privilege, kiểm identity và phạm vi |

**Giữ argv nguyên vẹn là điều kiện cần nhưng chưa đủ** để an toàn cho một công cụ ngoài.

## 6. Không biến input thành shell code chỉ vì tiện nối chuỗi

Ví dụ Python **không nên dùng với dữ liệu tùy ý**:

```python
import subprocess

user_filename = "report final.txt"

# KHÔNG khuyến nghị: một chuỗi sẽ được shell phân tích.
# subprocess.run("viewer " + user_filename, shell=True)
```

Nếu giá trị đến từ request/config chưa tin cậy, việc ghép chuỗi có thể làm thay đổi số argument hoặc cho phép các ký tự shell tạo toán tử điều khiển. `shlex.quote` có thể hỗ trợ **một số ngữ cảnh POSIX shell cụ thể**, nhưng không chuyển thiết kế ghép command string thành một API đa nền tảng an toàn.

Thay vì thế:

```python
# Ví dụ chỉ trình bày cấu trúc, không thực thi "viewer" nếu chưa cài.
argv = ["/trusted/bin/viewer", "--input", user_filename]
```

Khi thực thi, cần bảo đảm đường dẫn executable **thực sự thuộc vùng tin cậy** và option `--input` được chương trình hỗ trợ.

## 7. Quoting của shell chỉ là một tầng bảo toàn argv

Trong Bash:

```bash
name='report final.txt'
printf '<%s>\n' "$name"
```

`"$name"` giữ nội dung biến thành **một đối số**, tránh word splitting và pathname expansion của Bash trong ngữ cảnh thông dụng. Trái lại:

```bash
# Chỉ mô tả phản ví dụ; không khuyến nghị:
# printf '<%s>\n' $name
```

`$name` không quote có thể bị tách thành nhiều words và glob tùy giá trị. Cần nhớ quote shell không thay **escaping của regex, URL, JSON, SQL hay option parser** của chương trình đích.

## 8. Bash: mảng argv thay vì một chuỗi chứa cả lệnh

Bash hỗ trợ indexed arrays. Khi nhiều options phụ thuộc điều kiện, có thể xây mảng:

```bash
#!/usr/bin/env bash
set -euo pipefail

input='report final.txt'
mode='summary'

# Lệnh demo chỉ in từng argument, không sửa file.
args=(--input "$input" --mode "$mode")
printf 'argument=<%s>\n' "${args[@]}"
```

`"${args[@]}"` mở rộng thành **mỗi phần tử mảng đúng một argument** (kể cả giá trị rỗng). Không thay bằng `${args[*]}` trong double quotes nếu mục tiêu là giữ ranh giới từng phần tử; `"${args[*]}"` thường ghép các phần tử thành **một chuỗi** theo ký tự phân cách của `IFS`.

Để gọi công cụ thật, chỉ làm sau khi đã chọn executable đáng tin:

```bash
# Cú pháp minh họa khi tool đã tồn tại và được kiểm:
# "$trusted_executable" "${args[@]}"
```

Không lưu cả câu lệnh trong `command="tool --input '$input'"` rồi chạy `$command` hoặc `eval "$command"`. Điều đó đánh mất ranh giới arguments và/hoặc tạo thêm vòng shell parsing.

## 9. Bash: `"$@"` khác `"$*"`

Trong một Bash function:

```bash
show_args() {
    local index=0
    for arg in "$@"; do
        printf 'argv[%d]=<%s>\n' "$index" "$arg"
        index=$((index + 1))
    done
}

show_args 'a b' '' '*.txt' 'semi;colon'
```

Kỳ vọng có **bốn phần tử**, trong đó một phần tử là chuỗi rỗng, và `*.txt` giữ nguyên dấu sao. `"$@"` truyền nguyên ranh giới positional parameters.

So sánh:

| Cú pháp Bash | Hành vi quan trọng |
| --- | --- |
| `"$@"` | Mỗi positional parameter là một argument |
| `"$*"` | Một argument ghép tất cả positional parameters |
| `$@` không quote | Có thể xảy ra word splitting và pathname expansion |
| `${array[@]}` không quote | Có thể phát sinh splitting/globbing tùy nội dung và context |
| `"${array[@]}"` | Mỗi phần tử mảng được giữ thành một argument |

`"$@"` là lựa chọn thường dùng khi **forward** arguments từ wrapper đến tool khác:

```bash
run_demo() {
    printf 'received: <%s>\n' "$@"
}
run_demo 'name with spaces' ''
```

POSIX `sh` có `"$@"` nhưng **không có mảng Bash**. Nếu shebang là `#!/bin/sh`, không viết `args=(...)`.

## 10. Dữ liệu rỗng cũng là một đối số hợp lệ

```bash
show_args 'before' '' 'after'
```

Ứng dụng có thể dùng một argument rỗng để biểu diễn “tham số đã được cung cấp nhưng giá trị là rỗng”. Nếu wrapper vô tình bỏ phần tử này, chương trình có thể nhận vị trí arguments sai.

Ví dụ trong Python:

```python
import sys

# Chương trình chạy với một argument rỗng nếu launcher truyền argv đúng.
for i, value in enumerate(sys.argv):
    print(f"arg[{i}]={value!r}")
```

**Đừng dùng truthiness để xóa mọi argument rỗng** nếu contract của tool phân biệt empty với missing. Việc loại bỏ chỉ nên dựa trên schema: flag nào không được gửi khi value không có, flag nào phải đi cùng value rỗng.

Trên hệ POSIX, không thể đưa byte NUL (`\0`) vào một phần tử argv vì các chuỗi ở giao diện exec được kết thúc bằng NUL; Windows cũng có các quy tắc biểu diễn chuỗi riêng. Nếu dữ liệu có binary/NUL, hãy truyền qua **stdin, file hoặc protocol** thay vì cố đưa nguyên bytes vào argv.

## 11. Dấu nháy nằm trong dữ liệu không phải lúc nào cũng là cú pháp

Một filename giả:

```text
She said "hello".txt
```

Trong Bash:

```bash
name='She said "hello".txt'
printf '<%s>\n' "$name"
```

Dấu nháy kép bên trong biến `name` là **ký tự dữ liệu**. Bash không tự parse lại giá trị biến thành một lớp quotes mới sau expansion đơn giản. Do đó đừng cố “bổ sung dấu nháy vào chuỗi dữ liệu” rồi dựa vào shell nhận ra chúng như cú pháp.

Một phản ví dụ:

```bash
# Sai thiết kế nếu muốn quote tạo ranh giới argv:
# name='"a b"'
# some_tool $name
```

Những dấu `"` nằm trong value không tự trở thành quoting syntax của bước parse ban đầu. Giải pháp đúng là **quote expansion** `"$name"` hoặc truyền element riêng trong argv.

## 12. Bash: command substitution và expansion cần được kiểm soát

Trước khi gọi executable, Bash có thể thực hiện:

- Parameter expansion `$VAR` và `${VAR}`.
- Command substitution `$(command)`.
- Arithmetic expansion `$((...))`.
- Filename expansion/globbing `*`, `?`, `[...]`.
- Word splitting ở những expansion không được quote.
- Process substitution trong Bash ở môi trường hỗ trợ.

Ví dụ vô hại:

```bash
pattern='*.txt'
printf 'literal=<%s>\n' "$pattern"
```

Sẽ in literal `*.txt`, không tự mở rộng danh sách file. Nhưng nếu bỏ quotes trong context có pathname expansion, kết quả có thể phụ thuộc **file đang có trong CWD**.

**Không dùng `eval` để “khôi phục quoting”**: nó đưa dữ liệu qua vòng parse shell mới, làm tăng nguy cơ dữ liệu trở thành code.

## 13. Không xây command từ text rồi gọi `eval`

Một thiết kế rủi ro:

```bash
# KHÔNG CHẠY với dữ liệu ngoài:
# cmd="some_tool --input $user_value"
# eval "$cmd"
```

`eval` buộc shell đọc dữ liệu thành **cú pháp mới**. Ký tự `;`, `|`, redirection, command substitution hoặc biến expansion có thể được thực thi trong shell ở vòng phân tích thứ hai.

Thay bằng:

```bash
# Chỉ kiểm tra cấu trúc argv bằng printf.
user_value='safe name; still data.txt'
args=(--input "$user_value")
printf '<%s>\n' "${args[@]}"
```

Nếu một workflow thật sự cần biểu diễn một pipeline, hãy **viết cấu trúc pipeline trong code đáng tin** hoặc dùng API nối các process với pipes. Không dùng input người dùng để xây một mini shell interpreter bằng `eval`.

## 14. POSIX `sh`: giữ arguments mà không có Bash arrays

POSIX `sh` hỗ trợ `set --` để xây lại positional parameters:

```sh
#!/bin/sh
set -eu

filename='a b; c.txt'
set -- --input "$filename" --mode summary

for arg do
    printf 'argument=<%s>\n' "$arg"
done
```

`set --` thay positional parameters hiện tại bằng danh sách mới. `"$@"` cũng giữ từng phần tử:

```sh
printf 'argument=<%s>\n' "$@"
```

Điểm cần cân nhắc: nếu gọi `set --` trong function/script wrapper, nó **ghi đè positional arguments đang có ở scope liên quan**. Khi cần thêm options, hãy chủ động lưu/forward đúng danh sách, không âm thầm làm mất arguments do caller truyền.

## 15. Shell globbing không thay thế danh sách file có cấu trúc

```bash
printf '<%s>\n' ./*.txt
```

Khi glob match nhiều files, shell có thể tạo nhiều arguments. Khi không match, tùy shell/options, pattern có thể được **giữ nguyên**, biến mất, hoặc làm command lỗi.

Ngoài ra, mỗi filename có thể chứa spaces/newline/Unicode. Nếu mục tiêu là xử lý file **do ứng dụng chọn tường minh**, truyền danh sách path trực tiếp thay vì dùng glob bên ngoài phạm vi cho phép.

Đối với file được tìm bằng `find`, tránh:

```bash
# KHÔNG dùng với filenames bất kỳ:
# for file in $(find . -type f); do ...
```

Command substitution cộng word splitting **làm mất ranh giới filename**. Dùng `find -exec ... {} +` hoặc một giao thức NUL-delimited khi các tools hỗ trợ, hay API filesystem của ngôn ngữ ứng dụng.

## 16. Chương trình đích là một file thực thi, không chỉ là tên lệnh

Một lệnh:

```bash
converter --input image.png
```

đòi shell tìm `converter`. Tên này có thể trỏ đến:

- Shell function hoặc alias tên `converter`.
- Builtin của shell (đối với một số tên lệnh khác).
- Executable đầu tiên phù hợp trong `PATH`.
- Wrapper script gọi một executable khác.
- Symlink đến một binary khác.

Một automation an toàn cần biết **chương trình nào thực sự được chọn**, ai có quyền sửa đường dẫn đó, và process chạy dưới quyền nào.

```mermaid
flowchart TD
    A["Tên tool: converter"] --> B["Tra cứu shell / PATH"]
    B --> C["Alias hoặc function?"]
    B --> D["Executable path"]
    D --> E["Symlink hoặc wrapper?"]
    E --> F["Chương trình đích thực tế"]
    F --> G["Arguments và environment"]
    F --> H["Tác dụng phụ trên file/network"]
```

**Đường dẫn absolute đáng tin thường tốt hơn tên trần**, nhưng chưa đủ nếu file hoặc thư mục chứa executable có thể bị người không tin cậy sửa.

## 17. `PATH` là một đầu vào có ảnh hưởng bảo mật

Trong Bash:

```bash
printf 'PATH entries (not for public logs): %s\n' "$PATH"
type -a python3
command -v python3
```

Đoạn này chỉ quan sát, nhưng **không in `PATH` vào logs công khai** nếu nó chứa thông tin nội bộ hoặc đường dẫn nhạy cảm. `PATH` quy định các thư mục tìm command, thường theo thứ tự; một executable cùng tên ở thư mục có độ ưu tiên cao hơn có thể được chạy.

Ví dụ:

```text
PATH=/workspace/bin:/usr/bin:/bin
       ^ nơi này có thể bị người khác sửa?
```

Nếu `/workspace/bin` thuộc repo do người dùng có thể thay đổi, một command tên `git` hoặc `converter` đặt ở đó có thể đứng trước binary được tin cậy. **Đây là PATH hijacking** ngay cả khi argv và quoting đều chính xác.

Giải pháp: chọn **executable có nguồn gốc kiểm soát**, tránh thư mục writable bởi đối tượng không tin cậy ở phía trước, hạn chế quyền sửa executable, và dùng path tuyệt đối khi cần.

## 18. Thư mục hiện tại trong lookup có thể là đường tấn công

Trên Unix, một entry `.` hoặc entry rỗng trong `PATH` có thể làm tra cứu command ở **current working directory** theo quy tắc môi trường/shell. Trên Windows, thứ tự tra cứu executable cũng có thể xét thư mục ứng dụng, thư mục hiện tại và những nguồn khác tùy API/launcher.

Nếu automation chạy trong thư mục source không tin cậy và gọi một tên command chung, attacker hoặc input có quyền ghi thư mục có thể tạo một executable cùng tên.

Thực hành:

- Không dựa vào CWD để chọn executable nhạy cảm.
- Dùng `./tool` **chỉ khi chính file trong CWD đã được kiểm soát/được chấp nhận**; `./` không tự làm executable an toàn.
- Không thêm `.` vào đầu `PATH` của task privileged.
- Khóa hoặc validate working directory, nhưng nhớ **CWD không thay thế quyền file**.
- Với môi trường CI, checkout repository có thể chứa files do pull request không tin cậy đưa vào; không chạy wrapper tên trùng utility từ repo dưới quyền có secrets.

## 19. Chỉ định path absolute giúp tránh nhầm nhưng cần kiểm quyền sửa

Ví dụ POSIX:

```bash
/usr/bin/env --version
```

Đường dẫn absolute giúp xác định **file path ban đầu** (trên một hệ có executable đó), không dùng `PATH` để tìm `env`. Tuy nhiên `env` có thể lại tìm tool tiếp theo qua PATH; và file có thể bị thay thế nếu thư mục/file được phép sửa.

Một hợp đồng mạnh hơn cần kiểm:

1. Path được lấy từ **cấu hình đáng tin**, không tùy ý từ request.
2. Parent directories, executable và symlink targets có **quyền ghi phù hợp**.
3. Binary được cài qua hệ package/release được tổ chức tin cậy.
4. Khi có yêu cầu chuỗi cung ứng phần mềm, áp **signature, hash/attestation** theo quy trình đáng tin.
5. Không có kênh thay executable giữa lúc kiểm và lúc chạy (hoặc dùng API/giải pháp hệ thống giảm TOCTOU khi cần).

Một path trông giống `/usr/bin/tool` không chứng minh mọi Linux distro đều có đúng binary ở đó. **Fail sớm** nếu thiếu dependency; đừng tự chuyển sang tìm tool theo tên khác mà không có policy.

## 20. `command -v` và `which` là công cụ chẩn đoán, không phải bảo đảm bảo mật

```bash
command -v python3
type -a python3
```

`command -v` có thể trả về tên function/builtin hoặc đường dẫn theo shell; `which` thường là executable/tool riêng với behavior khác, có thể không biết toàn bộ alias/function.

Ví dụ kiểm ở thời điểm T:

```text
T0: command -v converter -> /trusted/bin/converter
T1: file hoặc symlink bị thay
T2: app khởi chạy theo path đã lưu
```

Đây là **time-of-check/time-of-use (TOCTOU)**. Việc kiểm path trước khi chạy hữu ích để chẩn đoán nhưng không tự bảo đảm file không bị thay nếu adversary có quyền sửa.

Với môi trường cần mức tin cậy cao, kiểm soát **quyền sửa thư mục/executable, packaging, sandbox**, và xem xét API mở/thi hành theo handle/descriptor nếu OS hỗ trợ. Đừng thiết kế bảo mật chỉ bằng cách gọi `which`.

## 21. Symlink và wrapper có thể thay đích thực sự

```text
/opt/tools/converter
    -> symlink đến /opt/releases/converter-v2
         -> shell wrapper gọi chương trình khác
```

Nếu chỉ kiểm chuỗi path `/opt/tools/converter`, bạn có thể bỏ qua:

- Symlink đổi target sau khi triển khai.
- Wrapper script gọi `python`/`java` theo `PATH`.
- Wrapper đọc `.env`, shell profile hoặc plugin từ thư mục không tin cậy.
- Cơ chế plugin loading hoặc dynamic libraries của executable thật.

Giải pháp không phải “cấm mọi symlink” mà là **định nghĩa nguồn gốc và quyền sở hữu cho toàn bộ chain**. Một số workflow dùng symlink cập nhật atomically giữa các releases và hoàn toàn hợp lệ khi parent directories và quy trình triển khai được kiểm soát.

Không dùng `realpath` rồi coi xong kiểm bảo mật: kết quả có thể thay theo filesystem race và không chứng minh nội dung executable được xác thực.

## 22. Script interpreter là một tầng đích nữa

Một file có shebang:

```bash
#!/usr/bin/env python3
```

trên Unix thường dùng `/usr/bin/env` để **tìm `python3` theo environment/PATH phù hợp**, thay vì cố định interpreter ở `/usr/bin/python3`. Điều này hữu ích cho virtualenv, nhưng **thêm một lần tra cứu** phải được tin cậy.

Một shebang:

```bash
#!/bin/sh
```

chọn interpreter ở path khác, nhưng `/bin/sh` có thể là dash, Bash ở chế độ phù hợp, ash hoặc tool khác tùy hệ.

Khi security quan trọng, phải xác định **cả script lẫn interpreter** được chọn/được phép sửa bởi ai, và biến môi trường ảnh hưởng quá trình khởi động ra sao. Việc đặt shebang không làm script từ nguồn không tin cậy trở nên an toàn.

## 23. Wrapper script dễ vô tình mất ranh giới argv

Một wrapper nguy hiểm:

```bash
#!/usr/bin/env bash
# Không dùng:
# /trusted/bin/tool $*
```

`$*` không quote có thể gây splitting/globbing; `"$*"` có thể gộp thành một argument. Phương án phổ biến:

```bash
#!/usr/bin/env bash

# Chỉ minh họa cách forward, không gọi tool nếu chưa xác minh:
# exec /trusted/bin/tool "$@"
printf 'forwarded=<%s>\n' "$@"
```

`exec` ở đây (nếu bỏ comment và dùng với executable thật) **thay thế shell process bằng executable**, không spawn một shell mới, và nhận `"$@"` như các arguments riêng. Nhưng nếu tool path không tin cậy, `exec` cũng chỉ chạy sai đích nhanh hơn.

Một wrapper cần lưu exit code của child khi không dùng `exec`, đồng thời tránh in raw argv có thể chứa secrets.

## 24. Argument injection: filename bắt đầu bằng dấu gạch

Xét filename:

```text
-n
--version
--output=other.txt
```

Nếu tool nhận file như một positional argument nhưng parser vẫn nhận ra option, filename có thể gây thay đổi hành vi. Ví dụ `cat -n` không đọc tệp `-n` mà bật chế độ đánh số dòng.

Nhiều Unix utilities hỗ trợ `--` để kết thúc option parsing:

```bash
# Minh họa: lệnh chỉ đọc; yêu cầu các file tương ứng tồn tại.
cat -- ./-n
grep -F -- 'needle' ./--version
```

Với path tương đối, dạng `./-n` cũng giúp một tool không hiểu `--` nhận ra pathname không bắt đầu bằng `-`. Tuy nhiên **không phải mọi CLI hỗ trợ `--`**, và một tool có thể có subcommands/option parser lồng nhau.

Khi tool xử lý input không tin cậy, hãy đọc contract riêng: option nào cho phép, delimiter nằm ở đâu, và positional arguments có thực sự được coi là data không.

## 25. `--` không bảo vệ khi dữ liệu được đặt trước delimiter

Hai cấu trúc:

```text
tool --format json -- input-filename
tool --format input-filename -- other-data
```

có ý nghĩa khác nhau. Nếu `input-filename` được đặt ở vị trí value cho một option, dấu `--` phía sau **không thay ngữ nghĩa của option đã nhận**.

Hơn nữa, `--` chỉ ngăn **option parsing** trong những công cụ có hỗ trợ, không ngăn ứng dụng:

- Diễn giải giá trị thành expression/SQL/regex.
- Đi theo symbolic link tới file ngoài phạm vi.
- Dùng file path cho thao tác ghi/xóa có tác dụng phụ.
- Chọn plugin/URL không được phép.

Một API an toàn cần validate **ngữ nghĩa đối số** sau khi giữ nguyên ranh giới: file nào được truy cập, scheme nào được cho phép, parser nào xử lý data.

## 26. Option allowlist: người dùng chọn value, không chọn flag

Giả sử một ứng dụng cho phép chuyển đổi ảnh với các giá trị:

```text
format ∈ {png, webp}
quality ∈ {1..100}
input_file ∈ thư mục tải lên đã cấp
```

Thay vì ghép:

```text
"converter " + user_options
```

hãy ánh xạ field có schema thành danh sách arguments:

```python
def converter_args(format_name: str, quality: int, input_path: str):
    if format_name not in {"png", "webp"}:
        raise ValueError("Unsupported format")
    if not isinstance(quality, int) or isinstance(quality, bool):
        raise ValueError("Quality must be an integer")
    if not 1 <= quality <= 100:
        raise ValueError("Quality out of range")

    # Ví dụ cấu trúc, contract flags phụ thuộc công cụ thật.
    return ["--format", format_name, "--quality", str(quality),
            "--", input_path]
```

Không gọi một executable giả từ ví dụ. Công cụ thật cần có hợp đồng chấp nhận `--format`, `--quality` và `--`; **không tự giả định các flags tồn tại**.

Nếu một chức năng không cho phép người dùng chọn output path, đừng vô tình cấp một field `extra_args` rồi đưa thẳng vào argv; như vậy bạn đã mở lại quyền chọn options của tool.

## 27. Validate path theo phạm vi được phép, không chỉ regex ký tự

Tên file có dấu cách, dấu nháy hoặc Unicode **không mặc nhiên là nguy hiểm**. Một filename chỉ chứa `[A-Za-z0-9_]` vẫn có thể trỏ tới thư mục ngoài phạm vi nếu ứng dụng ghép path sai.

Khi tool chỉ được đọc dưới một thư mục:

1. Chọn base directory từ **cấu hình đáng tin**.
2. Phân tích user-supplied path theo quy tắc filesystem đích.
3. Không cho phép traversal hoặc absolute paths ngoài phạm vi theo policy.
4. Xử lý symlink, reparse point, mount points và race (TOCTOU).
5. Nếu có thể, mở file bằng **API dựa trên directory handle** và kiểm quyền thay vì chỉ so sánh strings.
6. Truyền file descriptor/handle hoặc đường dẫn đã được chọn cẩn thận cho child khi tool hỗ trợ.

`Path.resolve()` rồi `is_relative_to()` có thể giúp kiểm ở một thời điểm, nhưng **chưa loại bỏ thay đổi filesystem giữa lúc kiểm và lúc child mở file**. Không coi prefix-string check như `path.startswith(base)` là ranh giới bảo mật đáng tin.

## 28. Python: `subprocess.run` với danh sách argv và `shell=False`

Một ví dụ **thực thi an toàn, không tác dụng phụ**:

```python
import subprocess
import sys

values = ["report final.txt", "semi;colon", "*.txt", ""]

result = subprocess.run(
    [
        sys.executable, "-c",
        "import sys; print(repr(sys.argv[1:]))",
        *values,
    ],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    timeout=5,
)
print(result.stdout.strip())
```

Chương trình con in **một danh sách bốn phần tử**; không có Bash globbing hay lệnh bị tách bởi `;`. `sys.executable` giúp gọi interpreter Python của process hiện tại theo thông tin runtime, thay vì tra cứu tên `python` qua `PATH`.

**Lưu ý:** `shell=False` không chứng minh interpreter hiện tại là một binary được ký hoặc cài từ nguồn đáng tin; đó là trách nhiệm của môi trường chạy/chuỗi cung ứng. Ví dụ in arguments chỉ dùng dữ liệu giả; argv thật có thể chứa thông tin nhạy cảm và **không nên log raw**.

## 29. Python: `shlex.split` không phải cách “lọc sạch input”

Một số code nhận string:

```python
import shlex

text = "--format png --input 'a b.txt'"
parts = shlex.split(text)
print(parts)
```

`shlex.split` parse chuỗi theo **quy tắc kiểu shell POSIX**, có thể hữu ích khi chính contract là “user nhập một câu lệnh” trong một môi trường được kiểm soát. Nhưng:

- Kết quả là danh sách tokens; **không xác thực** token nào là option hợp lệ.
- Có thể gây hiểu sai khi chuỗi vốn thuộc CMD/PowerShell hoặc Windows native command-line syntax.
- Không biến executable path không tin cậy thành đáng tin.
- Nếu ứng dụng sau đó nối tokens thành `shell=True` string, rủi ro shell lại xuất hiện.

Đối với input từ form/API, tốt hơn **nhận JSON fields đã phân loại**, không bắt người dùng gõ một mini command language rồi cố làm sạch bằng `shlex`.

## 30. Python: explicit executable path, `cwd` và `env`

Một thiết kế:

```python
import os
import subprocess
import sys
from pathlib import Path

working_dir = Path.cwd()  # Chỉ demo; ứng dụng thật chọn thư mục tin cậy.

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

result = subprocess.run(
    [
        sys.executable, "-c",
        "import os; print(os.getcwd()); print(os.environ['APP_MODE'])",
    ],
    cwd=working_dir,
    env=child_env,
    stdin=subprocess.DEVNULL,
    timeout=5,
    check=True,
    text=True,
    capture_output=True,
)
print(result.stdout)
```

Ở đây:

- `sys.executable` chọn executable đã được Python runtime dùng, tránh tên trần `python`.
- `cwd` truyền theo API, không ghép `cd ... && command`.
- `env` truyền mapping, không ghép `export ...; command`.
- `stdin=DEVNULL` tránh child vô tình chờ input tương tác.
- `timeout` và `check` cung cấp cơ chế giám sát theo hợp đồng Python.

**Không copy nguyên `os.environ` vào mọi child trong production**: mapping có thể chứa secrets, preload variables hoặc PATH không cần thiết. Trong ví dụ chỉ minh họa; sản phẩm thật xây **allowlist env theo tool và OS**, giữ các biến hệ thống bắt buộc (như `SystemRoot` khi cần trên Windows).

## 31. Python: `executable=` khác `args[0]`

`subprocess.Popen` có tham số `executable` cho những trường hợp cần thay đường dẫn chương trình sẽ được tạo:

```python
# Mô tả API, không thực thi:
# subprocess.Popen(
#     args=["display-name", "--version"],
#     executable="/trusted/bin/actual-tool",
# )
```

Điều quan trọng là **file được chạy** và **argv[0] mà process quan sát** không nhất thiết là cùng một chuỗi (đặc biệt trên POSIX). Một số chương trình dựa vào `argv[0]` để chọn mode, nên phân tách hai thứ cần được làm có chủ đích.

Với hầu hết ứng dụng, cách đơn giản là đặt **executable path đã kiểm ở phần tử đầu danh sách argv** và không sử dụng `executable=` nếu không cần. Đây là mẫu dễ review và ít nguy cơ tạo ra hành vi bất ngờ hơn.

## 32. Windows: `CreateProcess` không nhận POSIX argv theo cùng cách

Trên POSIX, `execve` nhận **mảng argv** theo API của hệ điều hành. Trên Windows, `CreateProcessW` có những trường như `lpApplicationName` và `lpCommandLine`; process đích/runtime sau đó parse command line thành arguments theo quy tắc riêng.

Hệ quả:

- Windows không có một quy tắc kernel-level chung bắt buộc mọi executable parse command line giống nhau.
- Những chương trình C/C++ phổ biến có quy tắc runtime cho dấu quote/backslash.
- Một ứng dụng có custom parser có thể nhận đối số theo cách khác.
- `cmd.exe` và PowerShell có **ngôn ngữ cú pháp riêng**, không thể áp một hàm quote chung cho mọi đường thực thi.

Hãy ưu tiên **API argument list của ngôn ngữ/runtime**, chỉ định executable path rõ và **kiểm argv thực tế** trên Windows. Không tự viết hàm “quote Windows” bằng cách đặt dấu `"` quanh mọi chuỗi rồi tin mọi công cụ nhận đúng.

## 33. PowerShell: call operator `&` và danh sách arguments

Trong PowerShell, `&` là **call operator**. Nó có thể gọi một executable bằng path:

```powershell
# Mẫu cấu trúc: không chạy file giả.
$trustedExe = 'C:\Tools\Approved\viewer.exe'
$fileName = 'report final.txt'
$toolArgs = @('--input', $fileName)

# Khi executable đã được cài/duyệt:
# & $trustedExe @toolArgs
```

`@toolArgs` là **array splatting** dùng để chuyển các phần tử như arguments của lời gọi PowerShell. Không dùng:

```powershell
# Sai mục tiêu khi muốn & tự parse chuỗi có cả path và args:
# $command = 'C:\Tools\Approved\viewer.exe --input "report final.txt"'
# & $command
```

Call operator không tự biến một **chuỗi chứa path + arguments** thành một câu lệnh được parse lại. Đó là lý do phải tách **executable** với **arguments**.

**Giới hạn native argument passing:** PowerShell 7.3+ có `$PSNativeCommandArgumentPassing` với các chế độ hành vi; Windows PowerShell 5.1 sử dụng quy tắc legacy. Khi arguments chứa **embedded quotes, empty strings hoặc backslashes**, kết quả có thể khác. Hãy test qua executable nhận và in argv trong đúng phiên bản/runtime đích, chỉ dùng dữ liệu giả.

## 34. PowerShell `Invoke-Expression` là ranh giới nguy hiểm

`Invoke-Expression` và alias `iex` phân tích **chuỗi thành code PowerShell**. Ví dụ không nên dùng:

```powershell
# KHÔNG chạy khi có dữ liệu ngoài:
# $command = "viewer.exe --input $userFile"
# Invoke-Expression $command
```

Khi `$userFile` có ký tự điều khiển PowerShell như `;` hoặc expression, dữ liệu có thể trở thành code.

Phương án:

```powershell
$tool = 'C:\Tools\Approved\viewer.exe'
$userFile = 'semi;colon.txt'
$argsList = @('--input', $userFile)

# Khi tool được xác minh:
# & $tool @argsList
```

Ngay cả khi không gọi `Invoke-Expression`, một argument có thể bị **option parser của viewer** hiểu sai; phải tiếp tục áp schema và path policy.

## 35. PowerShell `Start-Process -ArgumentList` cần kiểm cách ghép

Một lỗi thường gặp là giả định:

```powershell
# Chỉ minh họa API, không chạy exe giả:
# Start-Process -FilePath $trustedExe -ArgumentList @('--input', 'report final.txt')
```

sẽ giữ mọi ranh giới native arguments như một POSIX argv array. Tùy phiên bản PowerShell và cách cmdlet gọi OS, `-ArgumentList` có thể **ghép các phần tử thành một command-line string**, cần quoting riêng cho dữ liệu chứa spaces/quotes.

Với runtime .NET hỗ trợ `System.Diagnostics.ProcessStartInfo.ArgumentList`, có thể thêm từng argument để framework xây command line thay vì tự ghép:

```powershell
# Mẫu cấu hình, KHÔNG Start process:
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\Approved\viewer.exe'
$psi.UseShellExecute = $false
# Cần runtime .NET có ArgumentList, không phải mọi PS 5.1:
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('report final.txt')
```

**Không gọi Start nếu executable path chưa được kiểm.** Với Windows PowerShell 5.1/.NET Framework, `ArgumentList` có thể thiếu; phải chọn thư viện/cách truyền đã được kiểm thay vì copy mẫu không tương thích.

## 36. PowerShell `--%` không phải giải pháp quoting đa nền tảng

PowerShell trên Windows có **stop-parsing token** `--%` cho một số lời gọi native commands. Nó giúp giảm việc PowerShell diễn giải phần còn lại của dòng theo các quy tắc đặc thù, nhưng:

- Không áp dụng như một API argument list tổng quát trên mọi nền tảng.
- Có quy tắc riêng cho environment expansion và giới hạn đoạn cần stop parsing.
- Không vô hiệu hóa parser của **chương trình đích**.
- Không loại bỏ nguy cơ command/option injection ở lớp khác.
- Không thể chuyển nguyên syntax sang Bash, CMD hoặc script PowerShell đa nền tảng.

Trong automation, ưu tiên executable/path và arguments tách biệt; nếu cần `--%` cho một tool Windows cụ thể, kiểm chính xác **version PowerShell và runtime target**.

## 37. CMD: `cmd.exe /c` thêm một lớp parser nữa

Trong CMD, các ký tự `&`, `|`, `<`, `>`, `^`, `%` và `!` có ý nghĩa đặc biệt tùy context, cách quote và trạng thái delayed expansion.

Ví dụ **mô tả rủi ro, không thực thi**:

```bat
rem KHÔNG dùng biến chưa tin cậy làm command string:
rem cmd.exe /c "viewer.exe %USER_FILENAME%"
```

Tên file chứa ký tự đặc biệt có thể bị `cmd.exe` phân tích thành cú pháp thay vì một argument. `set "VAR=value"` hữu ích để gán biến trong batch, nhưng không tự bảo đảm **mọi lần mở rộng `%VAR%`** sẽ giữ argv nguyên vẹn.

Trên Windows, hãy gọi **executable native trực tiếp từ runtime** nếu có thể. Khi phải chạy `.cmd` hoặc `.bat`, xem nó như **chương trình được thực thi bởi CMD interpreter**, không phải binary nhận argv theo cùng quy tắc với một `.exe`.

## 38. Batch files trên Windows là trường hợp đặc biệt

Một batch file `run.cmd` hoặc `run.bat` được **CMD diễn giải**. Trong một số đường gọi process, Windows có thể khởi chạy batch qua shell ngay cả khi caller không chủ động chọn `shell=True`; vì vậy không thể mặc định mọi argument của batch luôn được bảo toàn như gọi một `.exe` native.

Nếu một wrapper chỉ có `.cmd`:

1. Ưu tiên API hoặc executable native chính thức khác của tool, nếu có.
2. Xác minh batch file được cài từ **nguồn đáng tin**, không chọn qua `PATH` tùy ý.
3. Không chuyển input chưa tin cậy vào lệnh CMD nếu chưa hiểu và kiểm **quy tắc escaping của launcher lẫn batch script**.
4. Kiểm trong đúng Windows/runtime, không dùng kết quả Linux/WSL để suy đoán.
5. Ghi rõ những ký tự/tình huống mà wrapper **không thể hỗ trợ an toàn** và từ chối input thay vì chạy mơ hồ.

Tài liệu của các runtime có thể đưa hướng dẫn riêng cho batch invocation. Ví dụ, **Python lưu ý batch files có thể đi qua system shell trên Windows dù `shell=False`**. Không rút gọn thành lời khuyên “luôn dùng shell=True”; phải chọn đúng contract/phiên bản Python và thử với fixture. Nếu có thể, **tránh lớp batch trung gian** cho input không tin cậy.

## 39. CMD delayed expansion có thể làm thay đổi dữ liệu chứa `!`

Trong batch, `%VAR%` và `!VAR!` có cơ chế expansion khác, đặc biệt khi `EnableDelayedExpansion` đang bật.

```bat
@echo off
setlocal DisableDelayedExpansion
set "DEMO_VALUE=hello!world"
echo DEMO_VALUE is configured
endlocal
```

Ví dụ này **không in giá trị**, chỉ minh họa cách tránh dùng command echo để đưa dữ liệu vào log. Một script batch bật delayed expansion có thể xử lý ký tự `!` theo cách bất ngờ khi biến hoặc dòng lệnh được parse.

Đừng cho rằng thêm `"..."` quanh `%VAR%` sẽ giải quyết mọi metacharacters, percent expansion, newline hay nested `cmd /c`. Nếu nhu cầu là chuyển filenames tùy ý, dùng **native process API/argument list** của ngôn ngữ có hỗ trợ và kiểm với executable nhận argv trên Windows.

## 40. Windows lookup: `PATHEXT`, thư mục và tên trùng

Windows command resolution còn liên quan các yếu tố như `PATHEXT`, phần mở rộng file, command processor, PowerShell alias/function và các quy tắc tìm executable của API đang dùng.

Ví dụ chẩn đoán PowerShell:

```powershell
Get-Command python, git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Trong CMD có thể dùng:

```bat
where.exe python
where.exe git
```

Đây là **công cụ quan sát**, không phải cam kết mọi launcher sẽ áp cùng thứ tự lookup. `where.exe` tìm theo quy tắc của tiện ích, còn PowerShell có alias/cmdlet/function resolution; application API có thể có logic khác.

Để gọi một utility đáng tin trong automation Windows, dùng **đường dẫn native executable đã được quản lý**, và kiểm extension/path. Tránh chỉ dùng tên trần `tool` nếu CWD hoặc PATH có thể chứa file do người không tin cậy đặt vào.

## 41. Node.js: `spawn` với arguments array và `shell:false`

Node.js `child_process.spawn` có API nhận executable và arguments tách biệt:

```javascript
const { spawn } = require("node:child_process");

const values = ["a b", "semi;colon", "*.txt", ""];
const child = spawn(
  process.execPath,
  ["-e", "console.log(JSON.stringify(process.argv))", "--", ...values],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] },
);

let output = "";
child.stdout.setEncoding("utf8");
child.stdout.on("data", chunk => { output += chunk; });
child.stderr.resume();
child.on("error", err => console.error("spawn_error", err.code));
child.on("close", (code, signal) => {
  console.log({ code, signal, output: output.trim() });
});
```

Mẫu này tạo **Node child do cùng runtime đang dùng** và in argv với dữ liệu giả. `process.execPath` giúp không phải tìm một tên `node` qua PATH. Trong ví dụ output nhỏ; với child phát dữ liệu lớn, cần giới hạn bytes và xử lý stream/backpressure.

**`shell:false` không làm option parser của chương trình đích biến mất**; `-e` và `--` trong ví dụ là options của Node runtime, không phải các flags chung cho mọi executable.

## 42. Node.js `exec` và `execFile` khác nhau ở ranh giới shell

| API | Hợp đồng thường dùng | Rủi ro cần kiểm |
| --- | --- | --- |
| `exec(commandString)` | Thực hiện một chuỗi qua shell | Command/shell injection nếu nội dung bị ghép từ input ngoài |
| `execFile(file, args)` | Gọi một executable với arguments | Executable lookup, option injection, output buffer; platform-specific |
| `spawn(file, args, {shell:false})` | Child process với streams, argv | Stream/exit handling, lookup, option injection |
| `spawn(file, args, {shell:true})` | Gọi command qua shell | Các argument có thể đi qua shell parser; không phải giải pháp mặc định |

Đừng lấy một chuỗi sinh từ web request làm `exec(...)`. Với Windows `.cmd`/`.bat`, cần cơ chế riêng theo hướng dẫn Node.js và test ranh giới arguments; nếu có native `.exe` hoặc API thay thế, thường nên dùng chúng.

Tùy version/runtime, Node có thêm options như `windowsVerbatimArguments`. Bật tùy chọn này có thể **chuyển trách nhiệm escaping/quoting về caller**, không tự tăng độ an toàn. Chỉ sử dụng khi thật sự hiểu parser của executable đích.

## 43. File path cho dữ liệu và executable path cần policy khác nhau

Một chương trình xử lý file thường có hai đường dẫn:

```text
executable = /opt/approved/bin/analyzer
input      = /workspace/uploads/report final.txt
```

**Executable** cần được tin cậy về **nội dung code**, nguồn cài đặt và quyền sửa. **Input file** có thể do người dùng cung cấp, nhưng phải bị giới hạn theo **đường dẫn/quyền/schema**, không tự chuyển thành code.

Không dùng giá trị do người dùng nhập làm executable path chỉ vì nó kết thúc bằng `.exe` hoặc có executable bit. Điều đó tương đương cấp quyền chọn chương trình tùy ý. Nếu yêu cầu nghiệp vụ là chọn trong vài công cụ, dùng allowlist:

```python
TOOLS = {
    "analyze": "/opt/approved/bin/analyzer",
    "inspect": "/opt/approved/bin/inspector",
}

requested_tool = "analyze"
tool_path = TOOLS[requested_tool]
```

Đây là **ví dụ mapping**, không hàm xác minh file tồn tại; đường dẫn thật cần được provision, bảo vệ và kiểm. **Không tạo mapping từ file upload/repository chưa tin cậy** rồi cho phép sửa entries.

## 44. Không truyền secrets trong raw argv khi có kênh phù hợp hơn

Đối số rất tiện cho automation, nhưng tùy OS và quyền, **command-line arguments có thể xuất hiện trong process inspection, diagnostic logs, CI traces hoặc crash reports**.

Ví dụ không nên:

```text
approved-client --password=ACTUAL_SECRET
```

Thay bằng cơ chế được tool hỗ trợ như:

- Secret manager hoặc identity/token service của môi trường.
- Secret qua stdin/pipe riêng nếu protocol có hỗ trợ và không echo.
- File secret tạm có ACL/mode đúng, vòng đời ngắn, cleanup.
- Environment được cấp **chỉ cho process cần dùng**, nếu đã chấp nhận threat model.

Ngay cả khi argument list được giữ nguyên, **bí mật vẫn có thể bị lộ**. Bảo toàn argv không phải thay thế cho thiết kế secret handling và logging.

## 45. Environment có thể thay đổi hành vi executable đáng tin

Một executable path tuyệt đối có thể đúng nhưng chương trình vẫn chịu tác động bởi:

- `PATH` khi chính nó gọi utilities khác.
- Module/library search paths (ví dụ runtime plugin paths).
- Proxy, CA/trust-store settings, locale và timezone.
- Biến startup của shell/runtime.
- `HOME` hoặc thư mục cấu hình do process đọc.

Nếu parent truyền toàn bộ environment từ nguồn chưa tin cậy cho child privileged, một số giá trị có thể ảnh hưởng đến executable/dynamic loading/command lookup **sau khi spawn**.

Nguyên tắc: **least-privilege environment**; xây allowlist cho tool, loại bỏ biến nguy hiểm không cần thiết, chọn `cwd` đáng tin, bảo vệ các file cấu hình/plugin và dùng runtime isolation khi thích hợp. Đừng tự sửa `PATH` toàn hệ thống hoặc nâng quyền chỉ để “lệnh chạy được”.

## 46. Case study: filename có dấu chấm phẩy làm thay đổi command string

**Bối cảnh:** một web service nhận filename `report;final.txt`, rồi dựng lệnh `"converter " + filename` và gọi shell.

Nếu filename có các ký tự như `;`, `|` hoặc substitution syntax, shell có thể phân tách hoặc diễn giải lại chuỗi theo cú pháp của nó. Kể cả một tên lành tính như `report final.txt` cũng có thể bị tách thành **hai arguments**.

**Phân tích đúng:** lỗi nằm ở chỗ **dữ liệu đã bị đưa vào ngôn ngữ shell**. Chỉ đặt filename trong một regex “lọc ký tự đặc biệt” không giải quyết triệt để, nhất là với Unicode, quotes, whitespace và khác biệt giữa Bash/PowerShell/CMD.

**Sửa:**

1. Chọn executable path từ allowlist đáng tin.
2. Nhận filename dưới dạng field dữ liệu, validate đúng phạm vi file.
3. Truyền `["--input", file_name]` vào process API, không ghép command string.
4. Dùng delimiter `--` khi tool hỗ trợ và vị trí phù hợp.
5. Kiểm argv từ **child thử chỉ in arguments**, không dùng dữ liệu thật hoặc lệnh có side effects.

## 47. Case study: tên file bắt đầu `--output=` vẫn nguy hiểm dù argv đúng

**Bối cảnh:** một service gọi công cụ với:

```text
argv = ["viewer", "--open", "--output=other.txt"]
```

Nó muốn mở một file có tên `--output=other.txt`. Tuy nhiên tool có thể hiểu argument đó là **cờ output** thay vì filename nếu cách parse cho phép.

**Nguyên nhân:** đây là **option injection**, không nhất thiết là shell injection. Truyền đúng một phần tử argv không tự biến option thành data.

**Sửa:** dùng interface/flag nhận value rõ, delimiter `--` đúng vị trí nếu tool hỗ trợ, hoặc pathname tương đối bắt đầu `./` theo quy tắc tool. Tránh đưa raw options do client tự chọn nếu nghiệp vụ chỉ cho phép chọn một filename.

Nếu chương trình đích không có cơ chế phân biệt option và filename đủ an toàn, cân nhắc **đưa dữ liệu qua stdin hoặc file descriptor** được tool hỗ trợ.

## 48. Case study: `shell=False` nhưng chạy nhầm executable từ `PATH`

**Bối cảnh:** ứng dụng Python gọi:

```python
# Chỉ minh họa:
# subprocess.run(["report-tool", "--version"], shell=False)
```

Ứng dụng không bị shell injection, nhưng một thư mục nằm đầu `PATH` chứa một executable khác tên `report-tool`. Parent process đang chạy với quyền đọc credentials và child mới có thể kế thừa environment.

**Lỗi:** `shell=False` chỉ tránh một lớp command-string parsing; nó không bảo đảm tên trần được resolve tới executable tin cậy.

**Sửa:**

- Chọn executable path đã được provision và bảo vệ.
- Kiểm quyền sửa của executable và parent directories.
- Dùng environment tối thiểu cho child.
- Hạn chế quyền của service/job.
- Ghi log **identifier/tool version được phép** thay vì raw secrets.

Không sửa bằng cách chạy child elevated để “đảm bảo đúng tool”: quyền cao chỉ làm hậu quả của chọn sai executable lớn hơn.

## 49. Case study: PowerShell nhận một chuỗi có cả command và arguments

**Bối cảnh:** script:

```powershell
$command = 'C:\Tools\Approved\viewer.exe --input "report final.txt"'
# & $command
```

Người viết kỳ vọng `&` parse lại text và gọi `viewer.exe`. Nhưng PowerShell call operator **không phải `Invoke-Expression`**; nó không tự tách một chuỗi command có cả flags thành executable và argument list.

**Cách sửa:**

```powershell
$exe = 'C:\Tools\Approved\viewer.exe'
$argsList = @('--input', 'report final.txt')
# & $exe @argsList
```

Nếu cần kiểm Windows PowerShell 5.1 và PowerShell 7+, thêm một **argv-inspection executable** vào test matrix, bởi native quoting của embedded quotes/empty strings có thể khác theo version.

## 50. Case study: CMD làm hỏng filename chứa `!` hoặc `&`

**Bối cảnh:** một batch wrapper nhận filename từ command line, dùng `%1`/`%*` và xây tiếp một `cmd /c` string. Trên bộ test chỉ có tên `a.txt` mọi thứ chạy. Với tên `a&b!.txt`, CMD có thể xử lý metacharacters và delayed expansion khác mong đợi.

**Nguyên nhân:** input đi qua **nhiều lớp parser CMD**, không còn là dữ liệu nguyên vẹn. Thêm một lớp dấu nháy đôi theo cảm tính có thể không giải quyết khi string chứa quotes, percent hoặc delayed expansion.

**Sửa:** tránh batch wrapper khi có thể; dùng `.exe`/API native với explicit arguments và kiểm trên Windows. Nếu workflow bắt buộc là batch, giới hạn hợp đồng input và kiểm đầy đủ metacharacters/quoting theo đúng CMD version, không dùng raw input trong `cmd /c`.

Không coi CMD `@echo off` là biện pháp ngăn injection: nó chỉ ảnh hưởng command echo, không thay logic parsing.

## 51. Case study: CI checkout không tin cậy được đặt trước toolchain

**Bối cảnh:** một job CI xử lý pull request, thêm `./scripts` của repository vào đầu `PATH` rồi chạy `git`, `node` hoặc `validator` theo tên trần. Người tạo pull request có thể thêm một file executable cùng tên.

**Rủi ro:** process sẽ chọn executable dựa trên lookup hiện tại. Nếu job có secrets hoặc quyền publish, code không được tin cậy có thể chạy trong ngữ cảnh quá mạnh, dù phần args của lệnh được quote đúng.

**Thiết kế tốt hơn:**

1. Dùng runner/image/toolchain được chuẩn bị và tin cậy.
2. Không thêm các thư mục writable của pull request vào đầu PATH cho bước privileged.
3. Chạy code từ pull request trong môi trường **không có release secrets** và quyền tối thiểu.
4. Nếu job cần publish, tách giai đoạn trusted release và kiểm artifact/approval theo policy.
5. Kiểm tool path và nguồn package, không chỉ tên phiên bản in trên stdout.

Một repository script là **code được thực thi**, không phải dữ liệu vô hại; khóa `PATH` không thay thế sandbox và review khi chính script của PR được phép chạy.

## 52. Case study: symlink thay đích sau bước kiểm

**Bối cảnh:** ứng dụng kiểm `/srv/uploads/current` nằm dưới thư mục được phép, rồi truyền path cho một tool với quyền cao hơn. Giữa hai bước, một process khác thay symlink target.

**Nguyên nhân:** **TOCTOU**. Việc gọi `realpath` hoặc `resolve` trước không cố định đối tượng filesystem ở thời điểm child mở file.

**Hướng khắc phục theo mức độ yêu cầu:**

- Giảm/loại quyền sửa từ đối tượng không tin cậy đối với directory và symlinks liên quan.
- Tránh cho child có quyền cao hơn cần thiết.
- Dùng API mở theo directory handle, flag ngăn follow symlink hoặc file descriptors nếu platform/tool hỗ trợ.
- Chuyển file sang vùng staging có ownership và quyền riêng trước khi xử lý, bằng thao tác an toàn.
- Xác nhận output/artifacts và xử lý lỗi khi file biến mất hoặc đổi nội dung.

Không có phép so sánh string đơn giản nào thay thế được cơ chế quyền filesystem khi đối tượng có thể bị thay **đồng thời**.

## 53. Case study: Node `exec` nối query thành command

**Bối cảnh:** API Node nhận một chuỗi tên file rồi chạy:

```javascript
const { exec } = require("node:child_process");

// KHÔNG làm với input chưa tin cậy:
// exec("approved-tool --input " + userFilename, callback);
```

Lỗi nằm ở chỗ `exec` nhận **command string chạy qua shell**; dữ liệu từ request có thể bị parse thành syntax. Dùng `execFile(file, args)` hoặc `spawn(file, args, {shell:false})` thích hợp hơn cho native executable.

Với file đích có khoảng trắng, luôn test argv. Trên Windows, nếu tool chỉ có `.cmd` thì cần cơ chế khác đã được xác minh; không tự áp tất cả quy tắc của executable native cho batch.

## 54. Case study: tool đúng nhưng thông tin bí mật bị lộ qua arguments

**Bối cảnh:** automation gọi đúng executable path và đúng argv, nhưng đưa API token dưới dạng `--token=...`. Một process monitor, CI debug log hoặc exception/reporting tool có thể ghi raw arguments.

**Phân tích:** hai điều kiện chính của bài — đúng tool, đúng arguments — vẫn **không đủ để bảo vệ secrets**.

**Thiết kế đúng:**

1. Ưu tiên identity/secret injection chính thức của tool.
2. Nếu có, sử dụng stdin/pipe/secret file với permissions tối thiểu.
3. Chỉ cấp credentials cho process thực sự cần.
4. Không log raw argv, environment, command line, request headers.
5. Nếu token thật từng xuất hiện trong log, xử lý sự cố và rotate/revoke theo policy.

Đừng dùng output-masking làm biện pháp duy nhất: biến thể URL-escaped, split chunk hoặc log ngoài phạm vi collector có thể không được che.

## 55. Hợp đồng gọi chương trình an toàn: từ input đến kết quả

Một application-level API có thể được mô tả:

```text
run_approved_tool(
    tool_id: enum,
    options: validated fields,
    input_path: constrained path or open handle,
    cwd: approved directory,
    env: allowlisted mapping,
    stdin: explicit data / DEVNULL,
    timeout: bounded duration,
) -> {
    status,
    exit_code_if_exited,
    stdout_in_validated_format,
    stderr_summary_without_secrets,
    elapsed_ms,
}
```

Trình tự:

```mermaid
flowchart TD
    A["Request/config"] --> B["Validate schema và quyền"]
    B --> C["Map tool_id → approved executable"]
    C --> D["Định nghĩa cwd/env tối thiểu"]
    D --> E["Xây argv array theo từng field"]
    E --> F["Spawn không qua shell khi có thể"]
    F --> G["Đọc stdout/stderr với giới hạn"]
    G --> H["Wait/timeout/cancel/cleanup"]
    H --> I["Phân loại kết quả, validate output"]
```

**Không gộp** `tool_id`, options, filename, environment và output redirection thành một command string. Nếu cần tạo pipeline, điều phối các process qua API/pipe hoặc qua script **được kiểm soát**, không qua code sinh từ raw input.

## 56. Checklist kiểm tra trước khi gọi executable

1. **Mục đích:** chương trình nào được phép chạy và vì sao?
2. **Tool identity:** path nguồn đáng tin hay tên trần phải qua PATH?
3. **Ownership:** ai có quyền sửa binary, parent directories, symlink và wrapper?
4. **Interpreter:** shebang/launcher có tìm thêm một shell/runtime qua PATH không?
5. **Runtime:** chạy trên Linux/macOS/Windows/WSL/container nào?
6. **Shell:** có dùng `bash -c`, `sh -c`, `cmd /c`, PowerShell `-Command` hoặc `Invoke-Expression` không?
7. **argv:** tất cả arguments được xây thành phần tử riêng hay ghép command string?
8. **Empty values:** chuỗi rỗng có bị bỏ hoặc gộp ngoài ý muốn?
9. **Whitespace:** dấu cách, tab, newline có được giữ như data?
10. **Special characters:** quotes, `$`, `%`, `!`, `&`, `;`, `|` và wildcard có bị parse lại không?
11. **Options:** tool có hiểu `--` không; path bắt đầu `-` được xử lý thế nào?
12. **Allowlist:** user có thể chọn flag/option hoặc executable ngoài nghiệp vụ không?
13. **File scope:** base dir, path traversal, symlink, Windows reparse points và TOCTOU đã được cân nhắc chưa?
14. **CWD:** directory có được xác định rõ, có writable bởi đối tượng không tin cậy không?
15. **Environment:** có kế thừa secrets, PATH hoặc startup/plugin variables không cần thiết không?
16. **Privilege:** child có chạy dưới quyền cao hơn cần thiết không?
17. **Windows native:** API/CreateProcess/native arg parsing, PowerShell version và batch semantics đã được test chưa?
18. **Streams:** stdin, stdout, stderr có contract và giới hạn byte không?
19. **Status:** phân biệt spawn failure, exit nonzero, timeout, cancel, cleanup failure?
20. **Logging:** có in argv/env/secret vào CI, process monitor hoặc exception không?
21. **Dependency:** executable version, wrapper và package provenance được quản lý?
22. **CI:** code từ pull request/checkout chưa tin cậy có quyền ảnh hưởng PATH hoặc release credentials không?
23. **Tests:** có chạy argv-inspection trên OS/runtime đích với dữ liệu giả không?
24. **Failure policy:** nếu một lập luận bảo mật không được chứng minh, có fail closed thay vì fallback sang shell text không?

Một câu “đã quote đủ rồi” không phải kết luận bảo mật. **Cần xác nhận bằng test** rằng chính process dự kiến đã chạy, nhận đúng argv, dưới môi trường/quyền mong đợi, và kết quả được phân loại đúng.

## 57. Ma trận kiểm thử argv, executable và môi trường

Một bộ kiểm thử tốt nên tạo **child thử chỉ in argv và exit code**, không dùng công cụ có side effects. Các giá trị dưới đây là dữ liệu giả:

| Input giả | Tính chất | Kỳ vọng của argv |
| --- | --- | --- |
| `normal.txt` | Tên thông thường | Một argument |
| `report final.txt` | Có dấu cách | Một argument |
| `semi;colon.txt` | Dấu điều khiển shell | Một argument, không chạy lệnh khác |
| `pipe\|name.txt` | Có dấu pipe | Một argument |
| `literal*.txt` | Có wildcard | Một argument, không tự glob |
| `say"hi".txt` | Quote ở trong data | Giữ nguyên ký tự quote |
| `$HOME` | Dấu dollar | Giữ literal nếu input là literal |
| `empty=""` | Chuỗi rỗng | Không bị biến thành missing argument |
| `-n` | Tên bắt đầu dấu gạch | Không bị option parser hiểu nhầm |
| `--output=other.txt` | Trông giống option | Không mở quyền chọn output ngoài policy |
| `Tên tiếng Việt.txt` | Unicode | Giữ đúng ký tự và encoding |
| Tên chứa newline | Ký tự xuống dòng | Một argument hoặc bị schema từ chối rõ |
| Tên chứa tab | Whitespace bất thường | Một argument hoặc từ chối theo policy |
| Path symlink tới ngoài scope | Đổi vị trí file | Từ chối/kiểm theo filesystem policy |
| Executable cùng tên ở PATH ưu tiên cao | PATH hijacking | Không chạy tool ngoài allowlist |
| Executable bị thay sau kiểm | TOCTOU | Không được coi là đã bảo đảm bằng check string |
| `APP_MODE=test` | Environment được phép | Chỉ field đã chọn được truyền |
| Fake token trong environment | Secret propagation | Child không nhận nếu không cần |

**Test trên các tổ hợp thật**: POSIX `sh`, Bash, PowerShell 5.1/7+, CMD/batch, Python/Node runtime và hệ CI đích. Một test chỉ chạy trên Linux không chứng minh cách phân tách native arguments của Windows.

Ví dụ một child-inspection đơn giản trên Python:

```python
import json
import sys

# Lưu thành chương trình thử hoặc chạy với -c bằng argv list.
# Không dùng với arguments chứa secret thật.
print(json.dumps(sys.argv[1:], ensure_ascii=False))
```

**Không dùng output của child-inspection trong production với secrets**. Test chỉ so sánh **số lượng, thứ tự và nội dung arguments** bằng dữ liệu giả; tránh in raw filenames chứa dữ liệu cá nhân.

## 58. Bài tập thực hành

Các bài tập chỉ dùng **executables vô hại, file giả và môi trường thử do bạn sở hữu**. Đối với cú pháp có `eval`, `Invoke-Expression`, `cmd /c` hoặc command string không an toàn, chỉ **phân tích rủi ro trên giấy**, không chạy input chưa tin cậy. Đặc biệt không thử PATH hijacking bằng cách đặt executable giả vào thư mục hệ thống hoặc CI có secrets.

**Bài 1 — Phân rã invocation.** Một chương trình chạy tool ngoài có những thành phần nào: executable, argv, env, cwd, stdin, stdout, stderr và exit status? Vì sao không nên ghép tất cả thành một string?

**Bài 2 — Ranh giới argv.** Phân biệt ba arguments `--input`, `report final.txt`, `--mode` với bốn arguments khi filename bị tách bởi khoảng trắng. Cách nào thể hiện đúng data?

**Bài 3 — Hai loại injection.** Nêu sự khác nhau giữa shell injection và argument/option injection. Cho một ví dụ tên file có dấu `;` và một ví dụ tên file bắt đầu `--output=`.

**Bài 4 — Quoting Bash.** Dùng `printf '<%s>\n' "$name"` với `name='a b; c.txt'`. Vì sao bỏ quotes có thể đổi số arguments?

**Bài 5 — Bash arrays.** Tạo mảng `args=(--input "$input" --mode summary)` bằng dữ liệu giả. In từng phần tử với `"${args[@]}"` và giải thích vì sao `"${args[*]}"` khác.

**Bài 6 — Positional parameters.** Viết function nhận bốn arguments, gồm một string rỗng. Kiểm `"$@"` giữ bốn phần tử còn `"$*"` có thể gộp.

**Bài 7 — Empty values.** Một CLI nhận `--prefix ""` có ý nghĩa khác `--prefix` không có value. Thiết kế schema cho hai trường hợp và kiểm child argv.

**Bài 8 — Dấu quote trong data.** Chuyển tên file `She said "hello".txt` thành một argument Bash đúng, không tạo thêm vòng `eval`.

**Bài 9 — Wildcard.** Giải thích vì sao `*.txt` có thể mở rộng thành nhiều filename nếu không quote trong shell, nhưng là literal nếu được truyền đúng một argv element.

**Bài 10 — POSIX `sh`.** Dùng `set --` và `"$@"` để xây options không cần Bash arrays. Nhận diện nguy cơ ghi đè positional parameters đang có.

**Bài 11 — `eval`.** Phân tích tại sao `eval "$command"` cho chuỗi có user input vượt ranh giới data/code. Viết lại bằng Bash array hoặc POSIX positional args, không chạy phản ví dụ.

**Bài 12 — Option injection.** Một file tên `-n` được truyền cho `cat`. Sửa bằng `--` hoặc pathname `./-n` trong môi trường hỗ trợ, giải thích giới hạn của mỗi lựa chọn.

**Bài 13 — Flag allowlist.** Từ request JSON `{"format":"png","quality":50}`, ánh xạ sang argv với enum/range checks; không cho phép một field `extra_args` từ client.

**Bài 14 — Path traversal.** Một path có `..` hoặc symlink trỏ ra ngoài vùng upload. Vì sao kiểm prefix string chưa đủ? Mô tả chính sách open-by-directory-handle khi OS/API cho phép.

**Bài 15 — PATH lookup.** Dùng `type -a` và `command -v` trên Bash trong môi trường thử để quan sát nhiều executable cùng tên. Vì sao lệnh không có path rõ có thể chọn khác khi PATH thay đổi?

**Bài 16 — PATH hijacking.** Một CI step thêm thư mục của pull request vào đầu PATH trước khi publish release. Xác định trust boundary và đề xuất runner isolation/tool allowlist.

**Bài 17 — Absolute executable path.** Khi nào path tuyệt đối giúp tránh lookup mơ hồ? Vì sao vẫn phải kiểm quyền sửa, symlink, wrapper và package provenance?

**Bài 18 — TOCTOU.** Mô tả race khi symlink đổi target sau lúc gọi `realpath` nhưng trước lúc chương trình mở file. Nêu ít nhất hai cơ chế giảm thiểu ngoài string check.

**Bài 19 — Shebang.** Phân biệt `#!/usr/bin/env python3` và `#!/usr/bin/python3` theo interpreter lookup. Khi nào lựa chọn `env` tăng tính di động nhưng mở thêm phụ thuộc vào PATH?

**Bài 20 — Wrapper arguments.** Một wrapper dùng `tool $*`, một wrapper dùng `tool "$@"`. Với hai arguments `a b` và chuỗi rỗng, giải thích trường hợp nào giữ nguyên ranh giới.

**Bài 21 — Python subprocess.** Thử ví dụ `subprocess.run([sys.executable, "-c", ... , *values], shell=False)` với dữ liệu giả. Xác nhận child nhận đúng thứ tự, quotes, wildcard và chuỗi rỗng.

**Bài 22 — Python `shlex`.** Phân tích khi nào `shlex.split` hữu ích và vì sao nó không xác nhận executable, option allowlist hoặc ngữ nghĩa CMD/PowerShell.

**Bài 23 — Python env/cwd.** Chọn `cwd` tin cậy, `env` chỉ chứa các biến cần thiết và `stdin=DEVNULL`. Vì sao ghép `cd ... && export ...` thành shell string kém an toàn hơn?

**Bài 24 — `argv[0]`.** Giải thích vì sao chương trình được thực thi và chuỗi `argv[0]` mà nó nhận có thể khác trên POSIX. Khi nào nên tránh dùng `executable=` của `Popen`?

**Bài 25 — Windows CreateProcess.** Phân biệt `lpApplicationName` và `lpCommandLine`. Vì sao tự ghép quotes bằng một hàm không chứng minh mọi native executable sẽ nhận cùng argv?

**Bài 26 — PowerShell call operator.** So sánh `& $exe @argsList` với `& $commandString` và `Invoke-Expression $commandString`. Cách nào giữ tách biệt executable và dữ liệu?

**Bài 27 — PowerShell version.** Thiết kế test argv gồm `a b`, chuỗi rỗng và embedded quotes trên Windows PowerShell 5.1 và PowerShell 7.3+. Vì sao hai version có thể khác cách gọi native tools?

**Bài 28 — Start-Process.** Giải thích rủi ro khi `Start-Process -ArgumentList` nhận array nhưng command line vẫn được ghép. Trên runtime .NET nào có thể dùng `ProcessStartInfo.ArgumentList`?

**Bài 29 — CMD metacharacters.** Với filename giả chứa `!`, `%`, `&`, `^`, mô tả vì sao nested `cmd.exe /c` và delayed expansion làm test khó hơn, không chạy câu lệnh không tin cậy.

**Bài 30 — Batch invocation.** Một công cụ Windows chỉ cung cấp `tool.cmd`. Vì sao `shell=False` trong một caller không tự bảo đảm OS không đi qua command interpreter? Cách nào giảm rủi ro?

**Bài 31 — Node.js.** Dùng `spawn(process.execPath, args, {shell:false})` với child in JSON của arguments giả. So sánh `exec`, `execFile` và `spawn` theo ranh giới shell.

**Bài 32 — WSL và PATH.** Phân biệt một `python.exe` Windows được gọi từ WSL với `python3` Linux. Vì sao chọn đúng basename chưa bảo đảm đúng OS/process environment?

**Bài 33 — Secrets.** Một tool nhận token qua `--token` và wrapper ghi raw argv vào CI logs. Đề xuất kênh nhận credentials an toàn hơn và quy trình nếu token thật đã bị lộ.

**Bài 34 — Negative tests.** Xây matrix có filenames chứa dấu cách, newline, dấu `-`, wildcard, quote, Unicode và chuỗi rỗng; thêm trường hợp executable cùng tên ở một PATH entry không tin cậy. Những điều kiện nào phải fail closed?

**Bài 35 — Thiết kế tổng hợp.** Thiết kế `run_approved_tool(tool_id, options, input_file)` dùng tool allowlist, source-provenance, path policy, argv array, env allowlist, cwd rõ, timeout, stream limits và structured result. Kiểm Bash/POSIX sh, PowerShell 5.1/7+, CMD/native Windows, Python/Node và CI/WSL tùy phạm vi. Viết test chứng minh **đúng binary, đúng số lượng/thứ tự arguments, không shell injection, không option injection, không lộ secrets** và không tạo side effects trên dữ liệu thật.

## 59. Ghi nhớ

- **Hai câu hỏi bảo mật phải được trả lời độc lập:** executable nào thực sự chạy, và chương trình nhận chính xác những arguments nào?
- **Command string là mã cần shell parse**, trong khi argument list giữ từng phần tử dữ liệu. Không ghép input chưa tin cậy vào `sh -c`, `bash -c`, `cmd /c`, `Invoke-Expression` hoặc `exec(commandString)`.
- **Bash `"$@"` và `"${array[@]}"` giữ ranh giới**, còn `"$*"`, unquoted expansions và command substitution có thể làm dữ liệu bị ghép/tách không đúng.
- **POSIX `sh` có `"$@"` và `set --`**, không có Bash arrays. Cần khớp shebang với syntax thật.
- **Dấu quote là cú pháp ở lớp shell nơi nó được viết**, không phải magic characters mà executable nào cũng diễn giải lại từ argument text.
- **Không có một cách quote chung cho Bash, PowerShell, CMD và mọi native Windows executable.** Windows `CreateProcess` và runtime có ngữ nghĩa khác POSIX exec argv.
- **`subprocess.run([...], shell=False)` và `spawn(file, args, {shell:false})` giảm rủi ro shell injection**, nhưng không ngăn option injection, PATH hijacking, file traversal hoặc môi trường bị nhiễm độc.
- **PowerShell `& $exe @args` khác `Invoke-Expression`**, và `Start-Process -ArgumentList` không nên được coi là argv array tuyệt đối; kiểm PowerShell/.NET version.
- **Windows `.bat`/`.cmd` dùng CMD interpreter**, phải thử metacharacters/delayed expansion; ưu tiên native executable hoặc API phù hợp nếu cần nhận input ngoài.
- **Filename bắt đầu bằng `-` có thể bị hiểu là option**. Dùng `--` khi tool hỗ trợ và đúng vị trí, hoặc pathname/API thích hợp; validate ngữ nghĩa của options.
- **`PATH`, CWD, alias/function, symlink, wrapper và shebang có thể thay executable đích**. Path tuyệt đối hữu ích nhưng chỉ đáng tin khi file và cả chuỗi triển khai được bảo vệ.
- **`command -v`, `which`, `realpath` và hash là bằng chứng quan sát tại một thời điểm**, không tự ngăn TOCTOU hoặc thay thế kiểm soát quyền sửa.
- **Input file path và executable path có các chính sách khác nhau**: file có thể do người dùng cung cấp trong scope được phép, còn chương trình chạy phải từ allowlist đáng tin.
- **Environment và working directory là phần của biên bảo mật**. Hạn chế secrets, PATH và runtime/plugin variables không cần thiết; chọn quyền tối thiểu.
- **Giữ argv đúng không làm việc log argv trở nên an toàn**: passwords/tokens có thể lộ qua process inspection và CI; dùng secret channel phù hợp.
- **Đo bằng child argv-inspection và test trên đúng OS/runtime**, với input giả đa dạng, so khớp số lượng/thứ tự/bytes/Unicode, exit status và executable thực tế.

**Giữ đối số nguyên vẹn và xác định rõ chương trình đích** là nền tảng của automation có thể kiểm tra và bảo vệ. Khi bạn **không biến dữ liệu thành mã shell**, **không giao quyền chọn executable cho PATH hoặc input chưa tin cậy**, và **xác minh contract của chương trình đích**, lời gọi tool ngoài sẽ dễ dự đoán hơn giữa Bash, PowerShell, CMD, Windows, Linux, WSL và CI.
