# Phân biệt dữ liệu đầu vào và mã lệnh

Một chuỗi như `report 2026.csv` có thể chỉ là tên tệp. Nhưng khi lập trình viên nối chuỗi đó vào lệnh shell rồi yêu cầu shell phân tích lại, cùng một tập ký tự có thể bị coi là **cú pháp điều khiển** thay vì một giá trị dữ liệu. Ranh giới giữa **dữ liệu đầu vào** và **mã lệnh** vì vậy là nền tảng của việc viết script, gọi chương trình và tự động hóa an toàn.

Bài **“Phân biệt dữ liệu đầu vào và mã lệnh”** thuộc chương **Bảo mật** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script và tiến trình; đồng thời phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra. Bài tập trung vào **cách xác định dữ liệu và mã qua từng tầng parser**, đặc biệt khi sử dụng Bash, PowerShell, CMD hoặc chương trình khởi chạy tiến trình con. Không giả định một quy tắc escape dùng được cho tất cả shell và ngôn ngữ.

**Sau bài học, bạn có thể:**

- Giải thích thế nào là **code**, **data**, **parser**, **trust boundary** và **command injection**.
- Biết khi nào một string là dữ liệu literal, khi nào được coi là cú pháp do một parser cụ thể diễn giải.
- Truyền đường dẫn, tên tệp, pattern và chuỗi người dùng như **từng argument riêng**, không nối thành shell command string.
- Hiểu quoting và expansion trong Bash, PowerShell, CMD khác nhau; biết rõ giới hạn của escaping.
- Tránh `eval`, `source` không tin cậy, `Invoke-Expression`, `sh -c`, `cmd /c` hoặc API gọi shell bằng string khi không cần thiết.
- Phân biệt **shell injection**, **option injection**, **path traversal**, **logic abuse**, **configuration injection** và các rủi ro parser khác.
- Dùng array Bash, PowerShell argument arrays và Python `subprocess.run([...], shell=False)` để giữ ranh giới đối số.
- Thiết kế validation, allowlist, quyền tối thiểu, xử lý secrets, logs và exit codes đúng vị trí.
- Tự kiểm tra với chương trình inspector chỉ in `argv` thay vì chạy thao tác thay đổi dữ liệu.
- Nhận diện và sửa các anti-pattern thường gặp trong code review.

**Nguyên tắc xuyên suốt:** giữ input bên ngoài ở dạng **dữ liệu** lâu nhất có thể; sử dụng **API cấu trúc** để khai báo executable, arguments, paths và options; chỉ thực thi code từ nguồn **được tin cậy và kiểm soát**.

## 1. Dữ liệu khác mã lệnh ở điểm nào?

Một chương trình có thể xử lý cùng chuỗi text theo nhiều cách.

~~~text
Text: hello; echo world

Trường hợp A: dữ liệu tên tệp
  -> "hello; echo world" là một chuỗi

Trường hợp B: một argument gửi thẳng cho executable
  -> executable nhận một chuỗi chứa dấu chấm phẩy

Trường hợp C: nội dung nguồn đưa vào shell
  -> shell có thể hiểu ; là ranh giới giữa hai command
~~~

Điều quyết định không phải ký tự tự nó “nguy hiểm” mà là **parser nào được gọi, ở bước nào và text có trở thành source code của parser đó hay không**.

### 1.1. Code là gì trong phạm vi shell?

Code là cấu trúc mà shell có quyền diễn giải thành hành động: tên command, toán tử pipeline `|`, redirect `>`, command separator `;`, command substitution `$(...)`, điều kiện, vòng lặp, khai báo function, v.v.

### 1.2. Data là gì?

Data là những giá trị được chương trình xử lý như **đối số, tên tệp, nội dung file, giá trị cấu hình, chuỗi hiển thị hoặc payload**. Data có thể chứa các ký tự trông giống syntax nhưng vẫn chỉ là dữ liệu, nếu không được đưa qua parser diễn giải chúng như code.

### 1.3. Một dấu nháy không tự bảo vệ mọi ngữ cảnh

Dấu nháy đơn và đôi chỉ có ý nghĩa **trong một ngôn ngữ parser cụ thể**. Quote đúng trong Bash không bảo đảm đúng trong CMD, PowerShell, SQL, URL, YAML hay một command string được phân tích hai lần.

### 1.4. Code và data có thể chuyển vai trò khi đi qua tầng mới

Trong JSON, một field `{"name":"a;b"}` là dữ liệu. Nếu ứng dụng đọc field đó rồi nối vào `sh -c "... "`, nó đã **đưa data trở lại vị trí source code**. Đây là thời điểm ranh giới tin cậy cần được kiểm soát.

## 2. Parser và các tầng phân tích

Hãy xem một đường đi khả dĩ:

~~~text
User input
    |
    v
Application string construction
    |
    v
Shell parser (nếu có)  ----> commands, redirects, expansions
    |
    v
OS process creation
    |
    v
Executable's CLI parser ----> options, positionals
    |
    v
Business logic ----> file/network/database operations
~~~

Mỗi lớp có cú pháp và bảo đảm khác nhau. **Argument list** giúp loại bỏ việc shell phân tích dữ liệu thành cú pháp trong đường gọi trực tiếp, nhưng **không xóa** parser options của công cụ đích hoặc validation nghiệp vụ.

### 2.1. Các ví dụ cùng giá trị nhưng khác tầng

| Giá trị | Trong Bash source | Trong native argv | Trong file path logic |
| --- | --- | --- | --- |
| `a b` | Có thể tách thành hai word nếu không quote ở expansion thích hợp | Một argument nếu API giữ boundary | Có thể là một tên tệp |
| `a;b` | `;` có thể ngăn cách command nếu là shell source | Một argument literal | Tên tệp có `;` nếu OS hỗ trợ |
| `*.log` | Có thể pathname-expand | Một pattern literal khi shell không expand | Tool có thể tự glob nếu được thiết kế |
| `--delete` | Là một word | Một argument literal | CLI parser có thể hiểu là option |
| `$(date)` | Có thể là command substitution khi là source | Chỉ là text literal trong argv trực tiếp | Một tên tệp có ký tự đặc biệt nếu được phép |

### 2.2. Không có một bộ ký tự cấm chung là đủ

Chặn `;` vẫn để sót những cú pháp khác trong shell/logic; chặn mọi ký tự đặc biệt lại phá tên file hợp lệ và dữ liệu quốc tế. Nên thiết kế **ranh giới cấu trúc** rồi validate theo type và mục tiêu, không dựa vào một “blacklist ký tự nguy hiểm”.

### 2.3. Không cần shell để chạy executable

Hầu hết ứng dụng có API tạo process trực tiếp. Ví dụ Python `subprocess.run(["mytool", "--name", value], shell=False)` giữ `value` là một argument, không yêu cầu Bash hoặc CMD parse một string kết hợp.

### 2.4. Không gọi shell là “đã an toàn hoàn toàn”

Ngay cả khi không có shell parser, một tool có thể hỗ trợ options như `--output`, `--config`, `--plugin` hoặc positional path để mở file nhạy cảm. Cần xem **hợp đồng của tool** và quyền của child process.

## 3. Trust boundary: dữ liệu đến từ đâu?

**Trust boundary** là ranh giới giữa vùng/đối tượng có quyền và mức tin cậy khác nhau. Dữ liệu phải được đánh giá trước khi được dùng để quyết định hành động có quyền cao hơn.

### 3.1. Những nguồn dữ liệu không nên tự coi là code tin cậy

- Input HTTP, form, query string, đường dẫn upload và tên tệp do người dùng đặt.
- Tên branch, commit message, tag, issue title từ CI/VCS.
- Các file cấu hình lấy từ repository hoặc thư mục bên khác có quyền ghi.
- Biến môi trường do launcher/CI/user cấu hình.
- Output từ external commands, logs, SSH, clipboard, API hoặc một service khác.
- Nội dung JSON/YAML/CSV/INI được đọc từ nguồn có mức tin cậy khác.
- Tên thư mục/tệp trên filesystem chia sẻ, kể cả tên do attacker có thể tạo.

### 3.2. Dữ liệu nội bộ cũng có thể không đáng tin

Một biến đã nằm trong application memory **không tự đáng tin** nếu nó được tạo từ nguồn ngoài. “Không nhập trực tiếp từ user” không đủ; hãy xét **nguồn gốc/provenance**.

### 3.3. Ai có quyền gì?

Một web application chạy dưới service account có thể đọc/ghi nhiều tài nguyên hơn người dùng gửi request. Nếu input được chuyển thành lệnh của account đó, kẻ gửi input có thể khiến chương trình dùng **quyền của service** cho thao tác không được ủy quyền.

### 3.4. Giảm quyền làm giảm tác động, không sửa lỗi cú pháp

Chạy child bằng user ít quyền, container hạn chế quyền hoặc allowlist path giúp giới hạn hậu quả. Nhưng chúng không biến command injection thành đúng; vẫn cần **thiết kế API và validation**.

## 4. Shell injection xảy ra như thế nào?

Một anti-pattern phổ biến là ghép một giá trị bên ngoài vào **command source string**:

~~~python
# Mã minh họa thiết kế sai; KHÔNG gọi thực thi command này.
user_label = "alpha; echo SECOND"
command = "mytool --label " + user_label
# subprocess.run(command, shell=True)  # Không chạy.
~~~

Nếu command string được shell phân tích, dấu `;` có thể có ý nghĩa **ngăn cách command**; user_label không còn chỉ là một giá trị. Ở đây `echo SECOND` chỉ là ví dụ vô hại để thấy cách parser đổi nghĩa, không phải một payload cần chạy.

### 4.1. Sửa bằng API nhận danh sách đối số

~~~python
import subprocess

label = "alpha; echo SECOND"

# Chỉ chạy nếu executable mytool đã được kiểm chứng và được phép:
# subprocess.run(["mytool", "--label", label], shell=False, check=True)
~~~

`label` đến chương trình như một argument khi gọi executable trực tiếp. Dấu `;` không biến thành cú pháp của shell.

### 4.2. Không sửa bằng việc “nối thêm dấu nháy” thủ công

~~~python
# Không phải cơ chế quoting an toàn tổng quát:
# command = 'mytool --label "' + label + '"'
~~~

Giá trị có thể chứa dấu nháy, newline, expansion hoặc các ký tự có semantics khác. Với Windows, quy tắc command-line string/CRT/CMD còn khác POSIX. Tốt hơn là **đừng tạo command string** nếu chỉ cần gọi native executable.

### 4.3. Khi nào cần shell thật?

Có thể cần shell cho pipeline, redirection, compound commands, shell builtins hoặc script thuộc một ngôn ngữ shell. Khi đó **câu lệnh source nên là code tĩnh được review**, còn dữ liệu bên ngoài được truyền qua argument, stdin hoặc file và xử lý bằng parser/logic tin cậy.

### 4.4. Injection không chỉ từ form người dùng

Một CI step ghép branch name vào `bash -c`, một job lấy filename từ filesystem hoặc một script tin dữ liệu API trả về cũng có thể bị ảnh hưởng. Hãy tìm **đường đi từ source chưa tin cậy tới code execution sink**.

### 4.5. Điểm nguy hiểm là lần parse bổ sung

Một chuỗi từ lần parsing thứ nhất có thể được đưa qua `eval` hoặc `sh -c` để shell parse **lần nữa**. Ký tự trước đó chỉ là dữ liệu có thể trở thành code trong lần parse mới.

## 5. Bash quoting: giữ giá trị là một đối số

Trong Bash, ký tự đặc biệt có thể được phân tích ở hai thời điểm: khi shell đọc **source code**, và khi **expansion** tạo dữ liệu. Quoting giúp kiểm soát word splitting và pathname expansion.

### 5.1. Dấu nháy đơn

~~~bash
# Dấu nháy đơn giữ gần như mọi ký tự literal.
printf '%s\n' 'hello; $(date) *.txt'
~~~

Bash in đúng text `hello; $(date) *.txt`. Trong single quotes, `$`, `*` và dấu `;` không được shell xử lý như cú pháp điều khiển.

### 5.2. Dấu nháy đôi

~~~bash
name='Alice Smith'
printf '%s\n' "Hello, $name"
~~~

Double quotes **vẫn cho phép** parameter expansion và một số expansion khác nếu được viết trong chính source, nhưng giữ kết quả expansion như một word (trừ những trường hợp đặc biệt được tài liệu mô tả). Điều này khác single quotes, vốn không mở rộng `$name`.

### 5.3. Unquoted expansion có thể làm đổi số đối số

~~~bash
filename='Q1 Report.csv'

# Sai nếu muốn một argument:
# mytool --input $filename

# Đúng về mặt giữ ranh giới:
# mytool --input "$filename"
~~~

Trường hợp không quote có thể bị word splitting thành `Q1` và `Report.csv`, rồi pathname expansion. Điều này tạo lỗi dữ liệu hoặc option confusion, ngay cả khi không tạo thêm một command mới.

### 5.4. Dấu chấm phẩy sinh ra từ biến không tự thành dấu phân cách lệnh

~~~bash
value='a;b'
printf '%s\n' $value
~~~

Điểm cần nhớ: Bash **không tự parse lại** text `;` sinh ra từ parameter expansion thành command separator trong lần thực thi bình thường. Nó có thể tham gia word splitting/globbing, nhưng không tự tạo một lệnh thứ hai. Lớp nguy hiểm xuất hiện nếu dùng `eval`, `bash -c` hoặc cơ chế tương đương để **phân tích lại** text.

### 5.5. Cả quoted string cũng cần hợp đồng của ứng dụng đích

~~~bash
name='--delete'

# Đây là một argument, nhưng CLI parser của tool có thể coi là option.
# mytool --name "$name"
~~~

Nếu tool đòi giá trị sau `--name`, parser có thể xử lý đúng; nếu input là positional bắt đầu `-`, nó có thể bị hiểu là flag. Quoting chỉ giữ **ranh giới shell word**, không bảo đảm semantic của tool.

## 6. Bash arrays và positional parameters

Với nhiều argument tùy chọn, dùng array thay vì nối một command string.

### 6.1. Array an toàn về ranh giới

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool' # Đường dẫn minh họa.
file='reports/Quarter 1.csv'
label='a&b;c|d'
args=(--input "$file" --label "$label" --format json)

# Chỉ chạy nếu binary đã được xác minh:
# "$tool" "${args[@]}"
~~~

`"${args[@]}"` tạo **mỗi phần tử một argument**, kể cả phần tử chuỗi rỗng. Không cần quote riêng cả một command string.

### 6.2. Không dùng một string để giả làm array

~~~bash
args='--input "Quarter 1.csv" --format json'

# Anti-pattern: dấu nháy đã lưu là dữ liệu, không phải quoting gốc.
# mytool $args
~~~

Bash không diễn giải lại dấu nháy trong text của biến thành cú pháp quote ban đầu. Mở rộng không quote lại tạo word splitting và globbing. Dùng array thật.

### 6.3. Positional parameters và "$@"

~~~bash
#!/usr/bin/env bash

tool='/usr/local/bin/mytool'
# "$tool" "$@"
~~~

`"$@"` giữ từng argument được gọi vào script; khác `"$*"` vốn ghép thành một argument theo separator phù hợp. Với wrapper CLI, giữ `"$@"` thường là lựa chọn đúng.

### 6.4. Khi thêm flag tùy điều kiện

~~~bash
args=(--format json)

if [[ "${VERBOSE-0}" == 1 ]]; then
    args+=(--verbose)
fi

filename='a b.csv'
args+=(--input "$filename")

# Không in args khi nó có thể chứa secret; demo chỉ dùng dữ liệu giả.
# mytool "${args[@]}"
~~~

Đặt một flag vào một phần tử và value vào phần tử khác theo contract của tool. Không lưu `'--input "a b.csv"'` thành một array entry trừ khi đó thật sự là **một** argument được tool chấp nhận.

### 6.5. Đừng chọn executable bằng giá trị tùy ý từ input

Dù dùng array, nếu `tool` lấy từ request/filename không đáng tin và ứng dụng có quyền cao, bên ngoài có thể chọn chương trình khác. **Allowlist executable hoặc ánh xạ operation → trusted path**, sau đó mới gắn arguments đã validate.

## 7. Bash expansion: splitting, globbing và thay thế lệnh

Phân biệt **cú pháp đã được shell viết trong source** với **dữ liệu được expansion tạo ra** là chìa khóa.

### 7.1. Word splitting là thay đổi ranh giới dữ liệu

~~~bash
value='alpha beta'

# Hai words sau khi splitting theo IFS thông dụng:
# mytool $value

# Một argument:
# mytool "$value"
~~~

Chúng có thể tạo lỗi file không tìm thấy hoặc tool nhận sai số argument, dù không có command injection.

### 7.2. Pathname expansion (globbing) cũng là biến đổi dữ liệu

~~~bash
pattern='*.log'

# Không quote: có thể mở rộng thành tên file trong cwd.
# mytool $pattern

# Quote: gửi literal "*.log".
# mytool "$pattern"
~~~

Dùng globbing khi đó là **chức năng cần thiết**, không vô tình kích hoạt từ input ngoài. Nếu muốn tìm file theo pattern, hãy đặt hợp đồng giới hạn directory và loại file, cân nhắc filesystem API hoặc `find` được dùng đúng cách.

### 7.3. Command substitution trong code source

~~~bash
# Câu lệnh này chạy command "date" vì cú pháp $(...) có trong source:
today="$(date +%Y-%m-%d)"
printf '%s\n' "$today"
~~~

Nếu dữ liệu `literal='$(date)'` được truyền bằng `"$literal"`, Bash **không chạy** `date` chỉ vì chuỗi chứa ký hiệu đó. Cần một lần reparse như `eval` hoặc `bash -c` mới có thể biến text thành code.

### 7.4. Arithmetic expansion có parser riêng

Cú pháp `$(( ... ))` là một **ngữ cảnh biểu thức shell**. Không đưa input không đáng tin vào code arithmetic mà không validate kiểu/range; cùng tên biến có thể còn có ý nghĩa đặc biệt trong biểu thức. Khi cần xử lý số, dùng parser dạng số theo tiêu chuẩn được định nghĩa, thay vì nghĩ “chỉ là text nên không thể có rủi ro”.

### 7.5. Ký tự xuống dòng là dữ liệu hay cú pháp?

~~~bash
label=$'line1\nline2'
printf '%s\n' "$label"
~~~

Newline được tạo như **nội dung của một string** và được quote nên không phải lệnh shell mới. Nhưng nếu text này được nhúng lại thành Bash source bằng cách xây script string, newline có thể trở thành **dấu tách lệnh** ở lần parse sau.

## 8. Bash eval, bash -c và source: những điểm chuyển data thành code

### 8.1. eval phân tích lại text như shell source

~~~bash
# Chỉ minh họa anti-pattern, KHÔNG chạy:
user_text='echo hello'
# eval "$user_text"
~~~

`eval` yêu cầu Bash phân tích/thi hành text như code. Nếu text đến từ input không tin cậy, logic đã vượt ranh giới data/code. Đừng cố khắc phục bằng một blacklist dấu `;` hoặc vài lần thay dấu quote.

### 8.2. bash -c nhận một source string

~~~bash
# Anti-pattern nếu statement đến từ user:
# bash -c "$statement"
~~~

Nếu mục tiêu chỉ là chạy một executable với args, dùng command trực tiếp hoặc process API với argument list, không dùng `bash -c` chỉ để “cho dễ gọi”.

### 8.3. Truyền dữ liệu vào bash -c qua positional parameters

Khi **thật sự cần shell script tĩnh**, có thể đưa dữ liệu vào những argument riêng:

~~~bash
# Ví dụ chỉ in một chuỗi, không dùng giá trị để viết code:
value='a;b $(date)'
bash -c 'printf "%s\n" "$1"' _ "$value"
~~~

- Code `printf "%s\n" "$1"` là source literal được người viết kiểm soát.
- `_` là giá trị `$0` trong Bash được gọi.
- `"$value"` là đối số vị trí `$1`, không được thay vào text source để parse lại.
- Dấu `;` và `$(date)` trong input vẫn là **dữ liệu** do được quote khi sử dụng.

Không làm theo cách này nếu không cần shell; đây chỉ là cách giữ ranh giới khi dùng shell có chủ đích.

### 8.4. source hoặc dấu chấm thực thi file như code

~~~bash
# Chỉ dùng với script cấu hình tin cậy:
# source ./approved-setup.sh
# . ./approved-setup.sh
~~~

`source` **thực thi** nội dung file trong shell hiện tại, không phải parse một file key=value an toàn bất kỳ. Đừng `source .env` từ nơi không tin cậy với giả định nó chỉ chứa dữ liệu; file có thể chứa shell commands và expansions.

### 8.5. File .env phải được parse theo grammar phù hợp

Nếu công cụ sử dụng dotenv, chọn parser dotenv của ứng dụng hoặc thư viện được hỗ trợ, biết rõ quy tắc quotes/escape/newlines; đừng đánh đồng mọi file tên `.env` với Bash script. Đồng thời bảo vệ permissions và không commit secrets.

## 9. Tên tệp là dữ liệu: path, dấu gạch ngang và newline

Tên tệp đến từ người dùng hoặc directory scan có thể chứa whitespace, ký tự Unicode, newline, glob symbols và dấu `-` đầu tên, tùy OS/filesystem.

### 9.1. Quote tên tệp trong shell

~~~bash
file='Quarter 1.csv'
# cat -- "$file"   # Dùng khi cat hỗ trợ -- và file được phép đọc.
~~~

`"$file"` giữ tên là một word; `--` (nếu command hỗ trợ) kết thúc phần options để tránh positional filename bị coi là flag.

### 9.2. Option injection là một rủi ro khác shell injection

Giả sử filename là `-n`. Dù Bash truyền nguyên một argument, tool có thể hiểu `-n` là option nếu path được đưa vào vị trí positional. Biện pháp:

- Sử dụng `--` nếu **tool đích hỗ trợ**.
- Dùng path có tiền tố rõ như `./-n` khi phù hợp.
- Dùng API nhận file descriptor/path riêng hoặc flag nhận value theo contract.
- Validate thao tác được phép và quyền thực trên file.

### 9.3. Không parse filename từ output chia dòng khi cần an toàn

~~~bash
# Tránh xử lý list file từ "ls" rồi tách theo whitespace:
# for f in $(ls); do ...; done
~~~

Tên tệp có newline/spaces khiến vòng lặp này sai. Trên GNU/Linux và Bash, có thể dùng `find -print0` với `read -r -d ''` để truyền boundary bằng NUL khi cần:

~~~bash
# Ví dụ chỉ in tên, không sửa file:
find . -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'File: %q\n' "$file"
done
~~~

`%q` là định dạng Bash `printf` để hiển thị shell-escaped representation phục vụ quan sát; **không dùng chuỗi hiển thị đó làm code để eval trở lại**. `-print0` và `read -d` không có trên mọi POSIX shell/tool; kiểm tra môi trường.

### 9.4. Path traversal và symlink không thuộc cùng lớp với shell injection

Ngay cả với argument list đúng, một path `../private/data` hoặc symbolic link có thể trỏ tới tài nguyên ngoài phạm vi được phép. Cần kiểm tra root directory, canonicalization, access control và giải quyết race ở **operation thật**; không coi quoting là bảo vệ filesystem.

### 9.5. Quyền thực của process vẫn quyết định thao tác

Một process user khác có thể không đọc được file dù path hợp lệ. Không “sửa” bằng `chmod 777` hay `sudo` theo thói quen; hãy xác minh identity, group, ACL, mount policy và quyền tối thiểu.

## 10. PowerShell: biểu thức, string và command invocation

PowerShell có cú pháp riêng với Bash. Một string lưu trong biến **không tự trở thành script** chỉ vì chứa các ký tự giống code. Cách viết source và cmdlet được gọi quyết định có thực thi code hay không.

### 10.1. Single-quoted và double-quoted strings

~~~powershell
$name = 'Alice Smith'
$literal = '$name; Get-Date'
$expanded = "Hello, $name"

Write-Output $literal
Write-Output $expanded
~~~

Trong PowerShell, single-quoted string giữ ký tự literal (theo quy tắc escape dấu nháy đơn), double-quoted string hỗ trợ biến và subexpression expansion khi **cú pháp có trong source code**.

### 10.2. Subexpression ở source khác subexpression trong dữ liệu

~~~powershell
$sourceExpression = "Today: $(Get-Date -Format yyyy-MM-dd)"
$dataExpression = 'Today: $(Get-Date -Format yyyy-MM-dd)'

Write-Output $sourceExpression
Write-Output $dataExpression
~~~

Biểu thức `$(...)` trong double-quoted source thực thi `Get-Date`. Chuỗi trong single quotes chỉ chứa text. Nếu truyền chuỗi literal qua các API xử lý dữ liệu, PowerShell không tự thực thi phần text đó.

### 10.3. Parsing mode và quoting khác Bash

PowerShell phân biệt expression/argument mode và có cách xử lý dấu nháy, khoảng trắng, expandable strings riêng. CMD lại khác. Không dùng chung một `escapeForShell` tùy ý mà không xác định interpreter/version.

### 10.4. Call operator `&` không giống Invoke-Expression

~~~powershell
$exe = 'pwsh'
# Chỉ thực thi khi executable được kiểm chứng:
# & $exe --version
~~~

Call operator `&` gọi executable/command được xác định bằng expression. Nó **không parse toàn bộ một string chứa nhiều commands** như một script tùy ý. Nếu input ngoài được phép chọn `$exe` thì vẫn có rủi ro **arbitrary program selection**; cần allowlist executable.

### 10.5. Executable path có khoảng trắng

~~~powershell
$exe = 'C:\Program Files\TrustedTool\tool.exe'
$arguments = @('--input', 'Quarter 1.csv', '--format', 'json')

# Chỉ gọi nếu tool đã được xác minh:
# & $exe @arguments
~~~

`& $exe` giúp tách path executable khỏi arguments, không cần tạo một command string. Nhưng cơ chế truyền native arguments thay đổi theo PowerShell version, nhất là empty strings/embedded quotes trên Windows.

## 11. PowerShell: Invoke-Expression, ScriptBlock và dữ liệu ngoài

### 11.1. Invoke-Expression thực thi string như code

~~~powershell
$userInput = 'Write-Output "hello"'

# Anti-pattern: không thực thi dữ liệu bên ngoài!
# Invoke-Expression $userInput
# iex $userInput
~~~

`Invoke-Expression` phân tích string như PowerShell code. Đây là một sink rõ ràng của injection nếu text đến từ nguồn không tin cậy.

### 11.2. Tự nối dấu nháy không phải cách sửa an toàn

~~~powershell
# Anti-pattern:
# Invoke-Expression ('mytool --name "' + $name + '"')
~~~

Nếu `$name` chứa quote hoặc cú pháp đặc biệt, một parser tiếp theo có thể diễn giải sai. Chọn call operator + argument array cho native tool, hoặc dùng parameter binding cho cmdlet.

### 11.3. ScriptBlock cố định và data parameter

~~~powershell
# ScriptBlock được lập trình viên viết sẵn:
$trustedAction = { param($label) Write-Output $label }

# Input là dữ liệu:
& $trustedAction 'a; Get-Date'
~~~

`a; Get-Date` chỉ được in như string. Đừng tạo scriptblock bằng `[scriptblock]::Create($userInput)` từ dữ liệu không tin cậy: đó là hành động parse data thành code.

### 11.4. Splatting hashtable còn có nguy cơ parameter injection

~~~powershell
$opts = @{
    LiteralPath = '.\reports\Q1.csv'
    ErrorAction = 'Stop'
}

# Ví dụ gọi cmdlet đọc file, khi file được phép:
# Get-Item @opts
~~~

Nếu cho bên ngoài tự cung cấp toàn bộ tên key được splat vào cmdlet có option nguy hiểm, họ có thể thay đổi **ngữ nghĩa operation** mà không cần command injection. Validate **tên parameter** và **value** bằng allowlist/schema.

### 11.5. Write-Output không chạy string như code

~~~powershell
$inputValue = 'Get-Date; Write-Output EXTRA'
Write-Output $inputValue
~~~

Dữ liệu được in như text. `Get-Date` chỉ chạy nếu code thực thi từ source khác hoặc string bị đưa vào `Invoke-Expression`/cơ chế parse source tương tự.

## 12. PowerShell: path literal và native argument boundaries

### 12.1. `-Path` có thể xử lý wildcard

~~~powershell
$path = '.\reports\[draft].txt'

# Các cmdlet có -Path thường có thể hiểu wildcard:
# Get-Item -Path $path
~~~

Khi tên file chứa `[`, `]`, `*` hoặc `?`, wildcard matching có thể thay đổi lựa chọn tài nguyên. Nếu cmdlet hỗ trợ, dùng `-LiteralPath` với một đường dẫn cụ thể:

~~~powershell
# Chỉ khi file tồn tại và được phép đọc:
# Get-Item -LiteralPath $path
~~~

`-LiteralPath` giúp tránh wildcard interpretation ở parameter tương ứng; nó **không** tự chống symlink traversal, sửa filesystem permissions hay validate nghiệp vụ.

### 12.2. Native executable khác PowerShell cmdlet

Khi gọi native executable, PowerShell còn phải chuyển arguments sang API OS. Trên Windows có command-line string của `CreateProcess` và parser của chương trình đích. Không đồng nhất PowerShell array với POSIX argv ở mức kernel.

### 12.3. Chế độ native argument passing thay đổi theo phiên bản

PowerShell hiện đại (đặc biệt 7.3+) có `$PSNativeCommandArgumentPassing` theo platform/runtime với chế độ như `Standard`, `Windows`, `Legacy`. Windows PowerShell 5.1 xử lý một số empty arguments/embedded quotes khác. Phải test trên **đúng phiên bản triển khai**.

### 12.4. Start-Process -ArgumentList không phải argv bảo toàn tuyệt đối

~~~powershell
# Chỉ minh họa interface:
# Start-Process -FilePath $exe -ArgumentList @('--input', 'Quarter 1.csv')
~~~

Tùy runtime/version, `Start-Process -ArgumentList` có thể ghép các phần tử thành một command-line string. Vì thế không được suy array syntax tự động bảo toàn mọi empty argument/quote.

### 12.5. ProcessStartInfo.ArgumentList trên .NET hiện đại

~~~powershell
# Chỉ dựng ProcessStartInfo, không thực thi.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\trusted-tool.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Quarter 1.csv')
$psi.ArgumentList.Add('')
~~~

`ArgumentList` cho biết từng element đối số; runtime mã hóa theo OS. Không đồng thời dùng `Arguments` string và `ArgumentList` nếu API loại trừ nhau. Windows PowerShell 5.1 trên .NET Framework không nhất thiết có API này.

### 12.6. Stop-parsing token `--%` không là “lá chắn” đa nền tảng

PowerShell trên Windows có token `--%` cho một số native arguments; hành vi expansion và phạm vi rất riêng. Nó không thay validate/allowlist, không phải biện pháp chống injection tổng quát và không portable sang mọi OS/host.

### 12.7. Shell output khác exit status

`$LASTEXITCODE` lưu mã kết thúc native command gần nhất có cập nhật nó; `$?` là boolean, không phải con số. Lưu mã ngay sau command, kiểm tra stdout/stderr riêng và không suy “in OK” đồng nghĩa thành công.

## 13. CMD/batch: expansion và phân tích lệnh theo quy tắc khác

CMD có cú pháp như `%VAR%`, redirection `>`, pipeline `|`, separator `&`, escape `^` và delayed expansion `!VAR!`. Các quy tắc này không thể chuyển nguyên xi từ Bash hoặc PowerShell.

### 13.1. CMD syntax và command source

~~~bat
@echo off
rem Ví dụ tĩnh, chỉ in text:
echo FIRST
echo SECOND
~~~

Đây là code batch. Nếu một ứng dụng tạo string `cmd.exe /c ...` từ input bên ngoài, text mới có thể được CMD parse thành syntax. Không dùng cách này chỉ để chạy executable có argument.

### 13.2. Percent expansion thường diễn ra trước khi command chạy

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "NAME=Alice Smith"
echo %NAME%
endlocal
~~~

CMD mở rộng `%NAME%` theo quy tắc của nó. Trong block `(...)`, percent expansion có thể xảy ra **khi cả block được parse**, trước các lệnh `set` ở giữa block có hiệu lực như người mới mong đợi.

### 13.3. Delayed expansion có rủi ro khác

Nếu bật `EnableDelayedExpansion`, cú pháp `!VAR!` có thể được xử lý ở thời điểm khác. Dữ liệu chứa `!` có thể bị biến đổi/mất khi viết script xử lý filename và biến không cẩn thận. Không bật delayed expansion chỉ vì “giúp quote dễ hơn”.

### 13.4. CALL có thể thêm một tầng parsing

Trong batch, `CALL` thường dùng để chuyển điều khiển sang batch khác rồi quay lại, và ở một số tình huống có thể dẫn tới các bước expansion/reparse bổ sung. Không xây general escape logic bằng việc chèn thêm `CALL` và tin mọi dữ liệu sẽ giữ nguyên.

### 13.5. Windows batch không giống native .exe

`.bat`/`.cmd` được CMD xử lý; một API process launcher có thể đưa batch qua CMD theo cơ chế OS/runtime. `shell=False` với native binary không phải bảo đảm giống hệt cho batch. Khi input không tin cậy, ưu tiên executable thật hoặc API được kiểm soát; nếu bắt buộc chạy batch, phải xét CMD parser và test riêng.

### 13.6. Cẩn trọng với dấu nháy, percent và path

Trong CMD, dấu nháy chủ yếu ảnh hưởng grouping nhưng không “vô hiệu hóa toàn bộ” các kiểu expansion/reparse. Không dùng quy tắc escape của Windows C runtime để giả định đã bảo vệ một string đi qua `cmd /c`; đây là **hai parser khác nhau**.

### 13.7. Giữ status khi gọi native command

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Không chạy nếu chưa có executable đáng tin:
rem trusted-tool.exe --version
rem set "rc=%ERRORLEVEL%"

rem Sau khi thực thi thật, caller phải chuyển mã theo contract:
rem endlocal & exit /b %rc%
~~~

Với batch thực tế, cần chụp status ngay sau process cần kiểm tra; `if errorlevel N` là điều kiện **>= N**. Một biến environment tên `ERRORLEVEL` do người dùng tạo có thể che dynamic expansion. Mã thoát phục vụ điều khiển luồng, không xác nhận input được phân tích đúng nếu không kiểm tra thêm.

## 14. Nhiều shell và nhiều máy: dữ liệu có thể bị parse lại

Các automation không chỉ chạy một shell. Một chuỗi có thể đi qua shell local, SSH, shell remote, container runtime rồi đến CLI parser của ứng dụng.

~~~text
User input
  -> CI/YAML expression or application templating
  -> local Bash / PowerShell / CMD parser
  -> SSH client / Docker / Kubernetes CLI
  -> remote shell, if invoked
  -> native executable argument parser
  -> business operation
~~~

Mỗi parser thêm một cơ hội để dữ liệu bị **chuyển thành cú pháp** nếu thiết kế làm mất ranh giới.

### 14.1. SSH remote command có thể qua remote shell

~~~bash
# Không chạy lệnh production từ bài lab:
# ssh approved-host 'pwd'
~~~

Ở nhiều cấu hình SSH thông dụng, remote command text được remote user's shell xử lý. Một command trông an toàn trong single quotes của local Bash không tự an toàn nếu input lại được ghép vào **source string** cho remote shell.

### 14.2. Lời gọi SSH gồm nhiều arguments không mặc định bảo toàn như execve từ đầu tới cuối

SSH client có thể kết hợp remote command arguments thành string chuyển sang server; remote execution path có thêm shell parsing. Đừng suy `ssh remote mytool "$untrusted"` luôn cho cùng boundary như `subprocess.run([exe, arg])` trực tiếp. Với dữ liệu phức tạp, chọn giao thức truyền riêng được kiểm soát: stdin/JSON/file hoặc remote API có structured arguments.

### 14.3. Docker exec có thể gọi trực tiếp executable

~~~bash
# Mẫu cú pháp, không cần chạy trong lab:
# docker exec APPROVED_CONTAINER /usr/bin/mytool --name "$value"
~~~

Ở lớp container runtime, Docker exec thường tạo process mới bằng executable và arguments; nhưng **local shell vẫn parse dòng lệnh trước khi Docker CLI nhận argument**. Nếu thay bằng `sh -c` ở bên trong, sẽ xuất hiện thêm parser shell ở container.

### 14.4. Kubectl exec và dấu phân cách

~~~bash
# Mẫu cú pháp:
# kubectl exec POD -n NAMESPACE -c CONTAINER -- /app/mytool --name "$value"
~~~

`--` phân tách options của kubectl khỏi command muốn thực thi trong container, **không thay** dấu `--` của CLI parser thuộc `/app/mytool` nếu tool đó hỗ trợ. Đừng nhầm hai tầng options.

### 14.5. CI config interpolation trước khi shell chạy

Trong CI, expression engine có thể thay biến vào một script block **trước khi shell parser đọc source**. Nếu tên branch/PR title từ nguồn ngoài được cấy trực tiếp thành code trong block, rủi ro khác với việc truyền dữ liệu qua environment hoặc file được parse theo schema. Chọn kênh input được CI cung cấp có ranh giới rõ và không log secret.

### 14.6. Số tầng parser cần được ghi ra khi code review

Ví dụ ghi:

~~~text
Input source: API field user_label
Sink: Python subprocess shell=False
Executable: approved-tool (absolute path)
Argument: --label, user_label
Further parser: tool CLI parser
No shell between application and native executable
~~~

Hoặc nếu bắt buộc dùng remote shell, ghi rõ **tầng** và lý do, thay vì chỉ nói “đã escape string”.

## 15. Python: gọi chương trình bằng argument list, không ghép string

Python `subprocess` cung cấp API để truyền executable và args tách biệt.

### 15.1. Cách nên dùng với native executable

~~~python
import subprocess

file_name = "Quarter 1.csv"

# Chỉ chạy nếu tool được kiểm chứng và được phép:
# subprocess.run(
#     ["/usr/local/bin/trusted-tool", "--input", file_name],
#     shell=False,
#     check=True,
# )
~~~

Trong danh sách, `file_name` là **một argument**; không cần tự thêm dấu nháy literal, kể cả khi có khoảng trắng.

### 15.2. Cách có nguy cơ khi ghép command string

~~~python
file_name = "Quarter 1.csv"
command = "trusted-tool --input " + file_name

# Anti-pattern với dữ liệu ngoài:
# subprocess.run(command, shell=True)
~~~

Một chuỗi command mất ranh giới giữa options và values; việc chạy qua shell cho phép parser xử lý source string. Không dùng vì nghĩ “shell sẽ tự quote giúp”.

### 15.3. shell=False không thay tool-specific validation

~~~python
filename = "--output=/protected/path"

# Đây vẫn là argument; tool có thể coi là option nếu vị trí cho phép:
# subprocess.run(["trusted-tool", filename], shell=False)
~~~

Tool nhận argument đúng ranh giới nhưng có thể hiểu nó thành option hoặc path được phép/không được phép. Cần bảo đảm operation, positional args và allowlist paths phù hợp contract.

### 15.4. Executable path và env/cwd phải có nguồn rõ

~~~python
import os
import subprocess
from pathlib import Path

trusted = Path("/opt/company/tools/report-cli")
working_dir = Path("/srv/workspace")
env = os.environ.copy()
env["REPORT_MODE"] = "summary"

# Chỉ chạy trên hệ có path và quyền được xác minh:
# subprocess.run(
#     [str(trusted), "--format", "json"],
#     cwd=str(working_dir),
#     env=env,
#     shell=False,
#     check=True,
# )
~~~

`env` là môi trường child, `cwd` là working directory child; không phải những đoạn shell source. Copy toàn bộ environment có thể lộ secrets cho child, nên với ứng dụng thực cần xác định allowlist biến và những biến hệ thống bắt buộc.

### 15.5. Windows batch có ngoại lệ parser

Trên Windows, `.bat` và `.cmd` có thể được thực thi qua CMD theo API/OS behavior ngay khi application không ghi `shell=True`. Không coi argument list với batch file là bảo đảm không có CMD parser. Ưu tiên gọi executable thật/structured API; nếu phải gọi batch, xem hướng dẫn riêng về CMD arguments và input trust.

### 15.6. Không tìm thấy executable khác child trả mã lỗi

`FileNotFoundError` hoặc `PermissionError` có thể xảy ra **trước khi có child process**. `CalledProcessError` khi `check=True` thường nói child đã chạy và trả nonzero. Không gộp hai trường hợp rồi tự trả 0.

### 15.7. Timeout, stdout/stderr và process tree là ranh giới khác

`subprocess.run` có `timeout`, `capture_output` và `check`; timeout thường xử lý child trực tiếp, không bảo đảm dừng mọi grandchild. Stdout có thể là data, stderr là diagnostic. Đừng dựa vào chữ “Success” nếu exit code hoặc schema không phù hợp.

## 16. Node.js, Java, Go: API cấu trúc theo hệ sinh thái

### 16.1. Node.js: spawn/execFile vs exec

~~~javascript
const { spawn } = require('node:child_process');

const label = 'a; echo SECOND';

// Chỉ chạy khi native executable được xác minh:
// const child = spawn('/opt/company/bin/tool', ['--label', label], {
//   shell: false,
// });
~~~

`spawn(file, args, {shell:false})` và `execFile(file, args)` giúp truyền arguments mà không dùng shell theo mặc định cho native executable. Ngược lại, `exec(commandString)` là API chạy qua shell. Đừng ghép input ngoài vào `exec`.

### 16.2. Java ProcessBuilder

~~~java
// Chỉ là đoạn khởi tạo; không gọi start() trong lab.
ProcessBuilder builder = new ProcessBuilder(
    "/opt/company/bin/tool",
    "--label",
    "a; echo SECOND"
);
~~~

Mỗi string là một command list entry; không nên xây một string rồi `split(" ")` vì sai với quotes và whitespace. `ProcessBuilder` vẫn yêu cầu kiểm soát executable, environment, cwd, quyền và việc đọc stderr/stdout tránh deadlock.

### 16.3. Go exec.Command

~~~go
// Đoạn minh họa trong một function có import os/exec.
cmd := exec.Command("/opt/company/bin/tool", "--label", "a; echo SECOND")
// Chỉ gọi cmd.Run() khi executable được phê duyệt.
~~~

`os/exec.Command` không tự dùng shell để mở rộng dấu `;` hoặc `*`. `exec.CommandContext` có thể quản lý deadline/child cancellation, nhưng không là sandbox và không bảo đảm mọi descendant bị dừng.

### 16.4. Dữ liệu dạng argument có giới hạn

Trên POSIX, argument strings không chứa byte NUL và giới hạn tổng arguments/environment phụ thuộc hệ. Trên Windows, `CreateProcess` nhận command-line string giới hạn độ dài; từng runtime có cách mã hóa/parse riêng. Với binary data, dữ liệu dài hoặc phức tạp, hãy dùng stdin/file/IPC có format rõ, không cố nhét mọi thứ vào argv.

## 17. Dữ liệu cấu trúc: JSON, YAML, dotenv không phải script

Một file cấu trúc phải được đọc bằng **parser dữ liệu**. Nhưng parser an toàn chỉ giải quyết tầng cú pháp; phải validate schema và hành động dùng giá trị sau khi parse.

### 17.1. JSON string chỉ là dữ liệu

~~~json
{"user_label":"a; echo SECOND","format":"json","limit":10}
~~~

Với JSON parser, dấu `;` là ký tự của string; nó không tạo lệnh Bash. Nguy cơ phát sinh nếu ứng dụng **lấy field user_label ghép vào shell source**.

~~~python
import json

obj = json.loads('{"user_label":"a; echo SECOND","limit":10}')
print(obj["user_label"])
~~~

`json.loads` parse JSON, không thực hiện Python source text. Không dùng `eval(user_json)` hoặc `exec(user_json)`.

### 17.2. YAML cần parser được kiểm soát

Một số YAML libraries hỗ trợ tags/constructors có thể tạo objects có tác dụng phụ. Với Python PyYAML, ưu tiên `yaml.safe_load` cho dữ liệu thông thường thay vì loader không hạn chế từ input ngoài; vẫn cần schema validation, size limits và dependency policy.

### 17.3. Dotenv không tự là Bash source

~~~text
APP_MODE=summary
REPORT_TITLE=Quarter One
~~~

Dotenv parsers có grammar/escaping riêng. `source ./untrusted.env` là **thực thi file như shell code**, không đơn giản “đọc key=value”. Chọn parser đúng format, kiểm soát owner/permissions và không ghi secrets vào repository.

### 17.4. Dữ liệu config có thể chọn executable/plugin

~~~json
{"plugin_path":"/tmp/untrusted/plugin"}
~~~

JSON không tự chạy code, nhưng ứng dụng dùng field đó để nạp plugin có thể chạy code theo logic của app. Cần allowlist/provenance/authorization, không chỉ kiểm tra chuỗi là JSON hợp lệ.

### 17.5. Bảng parser và sink

| Input | Cách xử lý khi cần dữ liệu | Sink rủi ro cần tránh |
| --- | --- | --- |
| JSON | JSON parser + schema | `eval` nội dung |
| YAML | Safe loader + schema | Arbitrary object/tag loader |
| Dotenv | Dotenv parser được duyệt | `source` file không tin cậy |
| Arguments | Process argument list | Shell command string |
| CSV | CSV parser | Split thủ công bất chấp quoting |
| SQL value | Parameterized query | Nối SQL source |
| Path | Filesystem API + quyền | Ghép thành shell source |

## 18. Option injection khác command injection

- **Command injection:** input trở thành syntax/source code của interpreter.
- **Option injection:** một string argument vẫn được CLI parser của tool đích hiểu như flag/option thay vì data.

### 18.1. Tên file bắt đầu dấu trừ

~~~text
requested file: -report.txt
argument list: ["mytool", "-report.txt"]
~~~

Argument list giữ đúng một string, nhưng CLI parser có thể coi nó là option. Đây là lỗi **parser/operation** của tool đích, không phải shell tách thành hai lệnh.

### 18.2. Dấu `--` chỉ có tác dụng khi tool hỗ trợ

~~~text
["mytool", "--mode", "summary", "--", "-report.txt"]
~~~

Nhiều CLI hiểu `--` kết thúc options, nhưng có tool không hỗ trợ. Có thể dùng `./-report.txt` cho relative filename trong những trường hợp phù hợp. Luôn kiểm tra contract thực tế.

### 18.3. Flag/value ghép hay tách tùy parser

~~~text
["mytool", "--name", "-abc"]
["mytool", "--name=-abc"]
~~~

Không mặc định tương đương. Cần xác minh tool có cho value bắt đầu `-` hay không và parser có quy tắc riêng cho equals.

### 18.4. Không cho input ngoài tự chọn option name

~~~python
# Anti-pattern:
# arguments = ["mytool", "--" + untrusted_key, untrusted_value]
~~~

Nếu chọn được tên flag, input có thể yêu cầu đổi output directory, plugin hoặc action nhạy cảm. Map public options qua **allowlist cố định** và authorize operation.

### 18.5. Stdin cũng có contract riêng

Truyền JSON qua stdin có thể là kênh dữ liệu tốt hơn command string, nhưng một tool **cố ý đọc stdin như script source** lại có interpreter. Biết tool mong data hay code trước khi thiết kế.

## 19. Path traversal, symlink và TOCTOU

Một pathname được quote đúng vẫn có thể trỏ ra ngoài vùng được phép.

### 19.1. Path được phép và traversal

~~~text
Allowed root: /srv/uploads
User path:    ../../private/config
~~~

Nếu chỉ ghép và mở đường dẫn, dữ liệu có thể khiến app đọc sai tài nguyên. Chặn chữ `..` hoặc cấm `/` bằng một regex giản đơn có thể không đủ đối với symlink, drive/UNC paths hoặc canonicalization differences.

### 19.2. Canonicalize và race

`Path.resolve` hoặc `realpath` cho path ở thời điểm kiểm tra, không bảo đảm symlink/filesystem không đổi **trước khi open**. Với mục tiêu bảo vệ tài nguyên, dùng OS APIs mở file an toàn tương đối với trusted directory handle, xử lý symlink/race theo OS và bắt lỗi ở operation thật.

### 19.3. String prefix không tương đương path containment

`/srv/uploads-other` có cùng text prefix `/srv/uploads` nhưng không nằm trong directory đó. Hãy so sánh **path components**, xét filesystem semantics, ownership và khả năng đổi đường dẫn giữa các bước.

### 19.4. Windows và POSIX có quy tắc khác

Windows có drive letters, UNC, reparse points, case/normalization; Linux/Unix có mount/symlink riêng. Không dùng một regex path hoặc cơ chế quoting shell như giải pháp truy cập file an toàn đa nền tảng.

### 19.5. Permissions và least privilege vẫn cần

Một ứng dụng không nên có quyền đọc/ghi ngoài phạm vi công việc. Giảm đặc quyền giúp giảm tác động khi validation sai, nhưng **không thay** việc ngăn path traversal và thực hiện authorization.

## 20. Validation theo kiểu dữ liệu và ý nghĩa nghiệp vụ

Validation nên dựa trên **mục đích sử dụng**: ID, nhãn, path, timeout, loại thao tác hoặc executable. Một blacklist ký tự vừa bỏ sót parser semantics vừa phá dữ liệu hợp lệ.

| Field | Kiểu | Giá trị ví dụ | Rule |
| --- | --- | --- | --- |
| `operation` | Enum | `report`, `preview` | Allowlist + authorization |
| `format` | Enum | `json`, `csv` | Exact allowlist |
| `limit` | Integer | 0–1000 | Parse type/range |
| `timeout_ms` | Integer | 100–60000 | Resource bound |
| `filename` | Path | `Q1 Report.csv` | Root, file type, access |
| `label` | Unicode string | `Nguyễn An` | Length, control chars theo nhu cầu |
| `program_id` | Internal enum | `report` | Map tới executable đáng tin |

### 20.1. Parse số thay vì suy từ truthiness

~~~python
def parse_limit(raw: str) -> int:
    if not raw.isascii() or not raw.isdecimal():
        raise ValueError("limit must use ASCII decimal digits")
    value = int(raw)
    if value < 0 or value > 1000:
        raise ValueError("limit out of range")
    return value
~~~

String `"0"` khác integer `0`; Python `bool("false")` là `True`. Tách absent/empty/null/false/zero theo schema, không đoán bằng truthiness.

### 20.2. Ánh xạ operation sang executable

~~~python
APPROVED_TOOLS = {
    "report": "/opt/company/bin/report-cli",
    "preview": "/opt/company/bin/preview-cli",
}

def resolve_tool(name: str) -> str:
    try:
        return APPROVED_TOOLS[name]
    except KeyError as exc:
        raise ValueError("unsupported operation") from exc
~~~

Code chỉ trả path, không thực thi. Binary phải thuộc trusted directory/installation, đúng version, không bị bên không có quyền sửa; user còn cần được **authorize operation**.

### 20.3. Không cấm whitespace vì bug quoting

Tên tệp `Quarter 1.csv` có thể hợp lệ. Nếu shell script xử lý sai, sửa argument boundaries, không buộc người dùng đổi tên tệp để né bug.

### 20.4. Control characters và Unicode cần policy theo field

Một log label có thể cần giới hạn newline, ANSI escapes và length để tránh log forging. Nội dung file/JSON string lại có thể hợp lệ khi chứa newline. Không có một bộ lọc “loại hết ký tự đặc biệt” đúng cho mọi kênh.

### 20.5. Type validation khác authorization

`mode=delete` có thể là enum đúng cú pháp, nhưng user chưa chắc được quyền xóa. `/srv/uploads/a.txt` có thể nằm trong root mà process chưa được phép đọc. Kiểm tra quyền theo identity và operation thật.

### 20.6. Validate trước tác động, xử lý lỗi ở operation

Một path có mặt khi kiểm tra không bảo đảm sau đó mở được; filesystem có thể thay đổi. Hãy xử lý lỗi read/write/open, timeout và race, không chỉ thực hiện preflight.

## 21. Secrets, environment và logs

Dữ liệu nhạy cảm có thể lộ ngay cả khi không có command injection.

### 21.1. Arguments có thể bị quan sát

`--token secret` có thể hiển thị trong process listing, telemetry, crash reports hoặc CI logs tùy OS/permission. Argument list **không biến secrets thành bí mật**; dùng secret store/identity/FD/stdin theo contract được phê duyệt.

### 21.2. Environment có thể được child kế thừa

Nếu chuyển nguyên env của parent sang executable không tin cậy, child có thể nhận credentials. Chọn scope/allowlist, không in toàn bộ environment và giữ các biến OS/runtime cần thiết nếu ứng dụng dùng custom env.

### 21.3. stderr không phải kênh riêng tư mặc định

Một tool có thể in URL chứa key, stack trace, customer path hoặc request body lên stderr. Hệ thống CI/log aggregation có thể thu cả stdout/stderr. Redact tại nguồn và quản lý retention/access.

### 21.4. Log injection khác command injection

Một label chứa newline có thể giả mạo thêm dòng log khi được in thô. Dùng structured logging (JSON serializer), escape control characters, giới hạn size và correlation ID; không chạy `eval` từ log text.

### 21.5. String hiển thị command không phải file thực thi

Có thể log executable ID/version, option names, số arguments và status sau redaction. Một “command có quote” được xây để hiển thị không nên được lấy ngược làm shell source rồi chạy; dùng array/structured record được kiểm soát nếu cần tái hiện.

### 21.6. Khi lộ secrets cần xử lý riêng

Theo policy: thông báo sự cố, giới hạn quyền truy cập, revoke/rotate token/keys, xem audit và retention. Xóa một dòng log trong báo cáo mới không vô hiệu hóa credential đã lộ trước đó.

## 22. stdout, stderr và exit code cũng là ranh giới dữ liệu

Một automation nhận dữ liệu đúng argv nhưng đánh dấu success sai vẫn có thể gây tác động nghiêm trọng.

~~~text
Parent application
   +--> trusted executable + arguments
   +--> stdin data
   +<-- stdout (structured result)
   +<-- stderr (redacted diagnostics)
   +<-- exit status / termination reason
~~~

### 22.1. Mã thoát khác text “OK”

Một tool có thể in “OK” nhưng trả nonzero vì một bước thất bại; hoặc warning trên stderr với code 0. Caller cần đọc contract, không suy chỉ từ text.

### 22.2. Launch failure khác child failure

Trong Python, `FileNotFoundError`/`PermissionError` có thể xảy ra trước khi child được tạo; `CalledProcessError` với `check=True` thường là child đã chạy và trả nonzero. Chúng cần xử lý lỗi khác nhau.

### 22.3. Bash pipeline có thể che lỗi producer

~~~bash
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

`PIPESTATUS` cần chụp ngay sau pipeline. `set -o pipefail` thay pipeline status trong Bash nhưng không phải quy tắc POSIX `sh`. Một tool trả 1 cho “no match” có thể là kết quả nghiệp vụ, cần đọc manual trước khi diễn giải.

### 22.4. PowerShell/CMD có semantics riêng

PowerShell `$LASTEXITCODE` lưu mã native command gần nhất đã cập nhật, `$?` là boolean. CMD `%ERRORLEVEL%` có dynamic expansion và `if errorlevel N` kiểm tra `>= N`. Wrapper phải chụp status của **đúng process**, không để command log/cleanup ghi đè.

### 22.5. Validate output, không chỉ exit code

Process trả 0 nhưng JSON sai schema hoặc file kết quả rỗng có thể không đáp ứng nghiệp vụ. Parse structured stdout, kiểm tra count/types/completeness và artifact trước khi tự động thực hiện bước tiếp.

### 22.6. Timeout không phải rollback

Một child có thể đã thay dữ liệu rồi bị kill, hoặc còn grandchild đang chạy. Với workflow quan trọng, dùng staging/commit, idempotency/recovery, resource/time limits và process-tree management theo OS.

## 23. Lab an toàn: quan sát đối số của child

Lab dùng một chương trình Python **chỉ in JSON chứa arguments nó nhận được**, không truy cập network, không xóa/ghi file ngoài việc lưu script trong thư mục lab. Mục tiêu là chứng minh **dữ liệu giống shell code vẫn có thể được chuyển như string literal**.

### 23.1. Chương trình inspector

Lưu `inspect_argv.py`:

~~~python
#!/usr/bin/env python3
"""Print arguments as JSON without executing them."""

import json
import sys

record = {
    "count": len(sys.argv[1:]),
    "arguments": sys.argv[1:],
}
print(json.dumps(record, ensure_ascii=True, allow_nan=False))
~~~

`json.dumps` xử lý quotes/newlines/Unicode theo JSON grammar, không thực thi argument. `ensure_ascii=True` giúp quan sát escaped Unicode ở terminal khác encoding.

### 23.2. Caller Python không qua shell

Lưu `try_safe_args.py` cùng thư mục:

~~~python
#!/usr/bin/env python3

import json
import subprocess
import sys
from pathlib import Path

inspector = Path(__file__).with_name("inspect_argv.py").resolve(strict=True)

examples = [
    "Quarter 1.csv",
    "a; echo SECOND",
    '$(date)',
    "a&b|c",
    "",
    "--looks-like-option",
    "dòng 1\ndòng 2",
    "tiếng Việt",
]

result = subprocess.run(
    [sys.executable, str(inspector), *examples],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    check=True,
    timeout=5,
)

data = json.loads(result.stdout)
assert data["count"] == len(examples)
assert data["arguments"] == examples
print("Argument boundaries preserved")
~~~

Kỳ vọng `count=8` và tất cả values được giữ nguyên với Python/runtime phù hợp. `$(date)` và `a; echo SECOND` không thực thi Bash vì không có shell source parser trong lời gọi này.

### 23.3. Vì sao dùng JSON?

Một argument chứa newline, whitespace, dấu nháy hoặc empty string khó quan sát bằng một dòng echo. JSON array và count cho thấy **từng element** rõ ràng.

### 23.4. Lab không chứng minh mọi thứ đã an toàn

Inspector chỉ chứng minh argument transport trong một runtime/OS cụ thể. Nó không xác minh binary trust, authorization, CLI parser của tool khác, path traversal, file permissions hoặc child process tree.

### 23.5. Empty khác omitted

~~~text
["--label", ""] -> hai arguments; label có value rỗng
["--label"]     -> một argument; có thể thiếu value
[]              -> không truyền flag
~~~

PowerShell/Windows native argument passing có thể khác phiên bản khi truyền empty/embedded quotes; cần test trên bản runtime được triển khai.

### 23.6. NUL không thể nằm giữa argument thông thường

Trên POSIX, NUL kết thúc chuỗi arguments; không thể truyền NUL như một ký tự ở giữa. Với dữ liệu binary/dài, dùng stdin, file hoặc giao thức IPC có schema.

## 24. Lab Bash: arrays và ranh giới nguồn lệnh

### 24.1. Bash array giữ từng argument

~~~bash
#!/usr/bin/env bash

args=(
    'Quarter 1.csv'
    'a; echo SECOND'
    '$(date)'
    'a&b|c'
    ''
)

python3 ./inspect_argv.py "${args[@]}"
rc=$?
printf 'Inspector exit=%s\n' "$rc" >&2
exit "$rc"
~~~

`"${args[@]}"` giữ mỗi array element thành một argument. `$(date)` trong single-quoted Bash source chỉ là text.

### 24.2. Wrapper bằng positional arguments

~~~bash
#!/usr/bin/env bash

python3 ./inspect_argv.py "$@"
rc=$?
exit "$rc"
~~~

`"$@"` chuyển các arguments của script mà không cần `eval`. Với production, xác minh executable path và cwd, không tin cậy PATH do bên ngoài điều khiển.

### 24.3. printf phải có format literal

~~~bash
label='a%b\c'

printf '%s\n' "$label"

# Anti-pattern: lấy dữ liệu làm format parser source.
# printf "$label"
~~~

`printf` có mini-language định dạng (với `%`/escape). Format `'%s\n'` do lập trình viên kiểm soát; label chỉ là một value dữ liệu.

### 24.4. stdout dùng cho data, stderr dùng cho chẩn đoán

~~~bash
python3 ./inspect_argv.py 'hello world'
rc=$?
printf 'Exit=%s\n' "$rc" >&2
exit "$rc"
~~~

Output JSON từ inspector nằm stdout, diagnostic exit từ wrapper ra stderr. Consumer parse stdout không bị dòng “Starting...” chen vào.

### 24.5. Không dùng eval để “khôi phục” quotes

~~~bash
raw='--name "Alice Smith"'

# Không nên eval một command string từ input:
# eval "python3 inspect_argv.py $raw"
~~~

Dấu nháy chứa trong string không tự là quoting của lần shell parse ban đầu. Tạo array/từng positional argument ngay từ đầu.

### 24.6. Text có command substitution không tự được chạy

~~~bash
value='$(date)'
printf '%s\n' "$value"
~~~

In literal `$(date)`, không thực thi `date`. Rủi ro thay đổi nếu code sử dụng `eval`, `bash -c` hoặc cơ chế reparse khác.

## 25. Lab PowerShell: string là dữ liệu cho tới khi chọn thực thi

### 25.1. Không dùng Invoke-Expression để in input

~~~powershell
$label = 'Get-Date; Write-Output SECOND'
Write-Output $label
~~~

`Get-Date` không được gọi. Nếu thay bằng `Invoke-Expression $label` thì text sẽ được parse như code PowerShell. Lab không cần thực hiện bước nguy hiểm này.

### 25.2. Gọi inspector với argument array

~~~powershell
# Cần Python được cài và inspector script trong thư mục lab.
$python = (Get-Command python -CommandType Application -ErrorAction Stop).Source
$values = @(
    'Quarter 1.csv',
    'a; echo SECOND',
    '$(Get-Date)',
    'a&b|c'
)

& $python .\inspect_argv.py @values
$rc = $LASTEXITCODE
"Inspector exit: $rc"
~~~

Trong PowerShell hiện đại, argument array hỗ trợ giữ các value tách biệt theo native passing rules. Với Windows PowerShell 5.1, chú ý các trường hợp empty string/embedded quote có thể khác; **test trên runtime thực**.

### 25.3. ProcessStartInfo.ArgumentList khi có .NET phù hợp

~~~powershell
# Chỉ cấu hình, không gọi Start().
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\trusted-python.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('.\inspect_argv.py')
$psi.ArgumentList.Add('a; echo SECOND')
$psi.ArgumentList.Add('')
~~~

Đường dẫn `C:\Tools\trusted-python.exe` là minh họa, không khẳng định file có thật. Chọn executable đã được kiểm chứng và đừng trộn `Arguments` string với `ArgumentList`.

### 25.4. LiteralPath khác Path khi có wildcard

~~~powershell
$filename = '.\reports\[draft].txt'

# Khi file có thật và được phép đọc:
# Get-Item -LiteralPath $filename
~~~

`-LiteralPath` truyền một path literal cho cmdlet hỗ trợ, tránh wildcard interpretation của `-Path`. Nó không tự kiểm tra root/authorization.

### 25.5. Khi dùng PowerShell cmdlets, chú ý stream và lỗi

`Write-Error` có thể là non-terminating error; với native executable dùng `$LASTEXITCODE` cho numeric status. Không coi việc một dòng console màu đỏ xuất hiện là bằng chứng process trả mã khác 0.

## 26. Thiết kế một giao diện gọi lệnh an toàn

Một ứng dụng nên nhận **yêu cầu nghiệp vụ có schema**, không nhận source code shell tùy ý.

### 26.1. Interface nghiệp vụ

~~~json
{
  "operation": "report",
  "format": "json",
  "limit": 10,
  "label": "Quarter 1"
}
~~~

Caller validate fields, authorize operation rồi ánh xạ tới executable/args cố định. Hệ thống không nên yêu cầu user gửi `"command":"..."` nếu họ chỉ muốn tạo report.

### 26.2. Bản đồ xử lý

~~~text
Request data
  -> Parse JSON (no eval)
  -> Validate schema/type/size
  -> Authorize operation
  -> Resolve approved executable
  -> Build arguments as list
  -> Launch with shell disabled for native executable
  -> Capture stdout/stderr/exit
  -> Validate result schema/business invariant
  -> Return outcome
~~~

### 26.3. Tách ba loại danh tính

- **Caller identity:** ai yêu cầu hành động, có quyền gì?
- **Service/process identity:** ứng dụng và child đang chạy với OS credentials nào?
- **Resource identity:** tệp, endpoint, DB record, output path cụ thể nào được truy cập?

Một user được phép gọi `report` không tự được chọn arbitrary output path hoặc thực thi bất kỳ binary bằng quyền của service.

### 26.4. Dữ liệu rỗng và thiếu phải có nghĩa riêng

Một field `label=""` có thể hợp lệ, field không tồn tại có thể dùng default, `null` có thể báo lỗi. Nếu quy tắc không rõ, các wrapper có thể âm thầm biến giá trị dữ liệu thành option hoặc bỏ argument.

### 26.5. Tool output cũng là input từ một nguồn khác

Stdout của child không nên được ghép ngay vào shell code của bước kế tiếp. Parse JSON/line protocol đúng, validate kết quả, đừng `eval "$(tool)"` hoặc `Invoke-Expression $toolOutput` với text không được kiểm soát.

### 26.6. Không có quyền tạo process không đồng nghĩa an toàn tài nguyên

Một công cụ chỉ dùng thư viện nội bộ vẫn có thể bị path traversal/SQL injection hoặc excessive resource use. Data/code boundary áp dụng tại **mỗi parser**, không chỉ shell.

### 26.7. Kiểm thử success và failure theo contract

Bộ test cần gồm input bình thường, whitespace, quote, Unicode, empty, leading dash, newline, unknown operation, permission denied, tool không tồn tại, nonzero exit, timeout, output sai schema và redaction. Đây là ma trận kiểm thử, không phải lời hứa mọi trường hợp đã được chạy trong bài.

## 27. Mười tình huống thực tế về ranh giới data/code

### 27.1. Tình huống A — Lấy tên branch từ CI để tạo lệnh

Một pipeline ghép branch name vào script source của Bash, thay vì truyền qua environment/argument được quote.

**Phân tích:** Tên branch có thể đến từ nguồn không hoàn toàn tin cậy. Nếu nó được cấy vào source trước khi shell parse, các ký tự có thể thay đổi cú pháp. **Thiết kế:** truyền branch name như dữ liệu qua kênh được CI hỗ trợ, không template thành shell source, rồi validate policy đặt tên/operation.

### 27.2. Tình huống B — Bash mở rộng biến chứa dấu chấm phẩy

~~~bash
value='alpha; echo SECOND'
printf '%s\n' "$value"
~~~

**Phân tích:** Không có lệnh thứ hai; text được in literal. Ngay cả unquoted parameter expansion bình thường cũng **không reparse dấu `;` thành control operator**, dù có splitting/globbing. Rủi ro command injection xuất hiện nếu dùng `eval` hoặc `bash -c` với string từ input.

### 27.3. Tình huống C — Đường dẫn chứa khoảng trắng

Một script gọi `mytool --input $file` với `file='Quarter One.csv'` và tool báo thiếu file.

**Phân tích:** Shell có thể tách tên thành nhiều words. **Thiết kế:** `mytool --input "$file"` hoặc argument list ở process API. Không bắt người dùng đổi tên file hợp lệ.

### 27.4. Tình huống D — Tên file bắt đầu bằng dấu gạch ngang

User được phép tải file `-draft.csv`, tool nhận nó tại positional slot và báo “unknown option”.

**Phân tích:** CLI parser hiểu value như flag; đây là **option injection**, không nhất thiết là command injection. **Thiết kế:** dùng `--` nếu tool hỗ trợ, `./-draft.csv` khi thích hợp, hoặc API khác nhận path rõ.

### 27.5. Tình huống E — PowerShell dùng Invoke-Expression

Một script PowerShell ghép tên môi trường và một filename rồi chạy bằng `Invoke-Expression` để “dễ xử lý khoảng trắng”.

**Phân tích:** Script đã biến data thành PowerShell source. **Thiết kế:** dùng `& $exe @args` hoặc cmdlet với parameter binding/`-LiteralPath`; kiểm thử phiên bản khi có empty arguments.

### 27.6. Tình huống F — Ứng dụng Python gọi batch trên Windows

Một app dùng `subprocess.run([batch_path, user_name], shell=False)` và suy rằng không có parser shell nào.

**Phân tích:** `.bat`/`.cmd` là định dạng chạy qua CMD theo cơ chế Windows/runtime, khác native PE executable. **Thiết kế:** tránh batch khi input không tin cậy nếu có thể; nếu bắt buộc, kiểm soát command wrapper, input, quoting và test CMD behavior.

### 27.7. Tình huống G — source một file .env không được kiểm soát

Một pipeline lấy file `.env` do nhiều contributor sửa, rồi gọi `source .env` với quyền deploy.

**Phân tích:** `source` thực thi nội dung như shell source, không chỉ đọc config. **Thiết kế:** dùng parser dotenv/data + schema, bảo vệ file, tuyệt đối không cấp quyền deploy cho source không tin cậy.

### 27.8. Tình huống H — Path traversal dù đã quote đúng

API nhận `../../private/config`, sau đó dùng filesystem API mở path, không qua shell.

**Phân tích:** Không có command injection nhưng path vẫn có thể thoát root cho phép. **Thiết kế:** trusted root, canonicalization đúng, chống symlink/race, OS permissions và authorization.

### 27.9. Tình huống I — JSON output thành shell code

Một chương trình trả JSON hợp lệ, wrapper lại lấy field `script` trong JSON rồi gọi `eval`.

**Phân tích:** Dữ liệu đã được parse an toàn ở tầng JSON, nhưng được tái đưa vào shell code ở tầng sau. **Thiết kế:** dùng structured operation enum/parameters, không nhận arbitrary code khi nghiệp vụ chỉ đòi hành động đã biết.

### 27.10. Tình huống J — Logs chứa command string kèm token

Một ứng dụng in toàn bộ command line để debug, sau đó hệ thống CI lưu log dài hạn.

**Phân tích:** Không cần injection để gây lộ dữ liệu. **Thiết kế:** dùng redaction, chỉ ghi executable ID/option names/status, secret store và incident process nếu credential đã bị phơi bày.

## 28. Runbook chẩn đoán và bảng triệu chứng

### 28.1. Quy trình điều tra theo ranh giới

1. Xác định dữ liệu đến từ đâu, ai có thể tác động và user/service identity nào dùng nó.
2. Xác định hành động dự kiến: đọc file, tìm kiếm, tạo report hay chạy executable.
3. Ghi rõ **parser đầu tiên**: Bash, PowerShell, CMD, JSON, YAML, CLI parser hay filesystem API.
4. Tìm mọi bước **chuyển dữ liệu trở lại source** như `eval`, `bash -c`, `Invoke-Expression`, `cmd /c`, arbitrary script loader.
5. Xác định executable path có được chọn từ allowlist hay từ input ngoài.
6. Xác định dữ liệu là từng argv element hay một command string.
7. Với Bash, xem quoting, `"$@"`, array, splitting, globbing và `source`.
8. Với PowerShell, xem `-LiteralPath`, `&`, `Invoke-Expression`, parameter names, native argv version.
9. Với CMD, xem percent/delayed expansion, batch target và tầng `CALL`/`cmd /c`.
10. Với SSH/CI/container, đếm số parser local/remote và cách dữ liệu được truyền giữa chúng.
11. Phân biệt command injection với option injection và path traversal.
12. Kiểm tra input schema, allowlist, length/range và authorization.
13. Kiểm tra output/status, timeout và quyền của process thật.
14. Không in token hoặc dữ liệu nhạy cảm khi tái hiện; dùng data giả và inspector.
15. Sửa ở **ranh giới kiến trúc** (structured API), không chỉ vá một ký tự escaping.
16. Test lại success, empty, quotes, Unicode, leading dash, unexpected option và lỗi.
17. Ghi root cause cùng executable/version/shell/runtime, không chỉ “user input sai”.
18. Nếu có side effects, kiểm tra trạng thái tài nguyên, rollback/recovery và logs đã redacted.

### 28.2. Ma trận triệu chứng

| Triệu chứng | Ranh giới dễ sai | Điều cần kiểm tra |
| --- | --- | --- |
| Input có khoảng trắng bị tách | Bash word splitting | Quoting/array/argv inspector |
| Dấu `*` thành nhiều file | Pathname expansion | Quote variable hoặc dùng parser glob có chủ đích |
| Text `;` chỉ in nguyên | Chưa có reparse | Đừng gắn nhãn shell injection sai |
| Text `;` làm thêm command | Source string bị parse | `eval`/`sh -c`/command template |
| PowerShell chạy command từ text | PowerShell source parser | `Invoke-Expression`/ScriptBlock.Create |
| CMD nhận value sai | CMD expansion/reparse | `%VAR%`/`!VAR!`/batch quoting |
| Empty argument biến mất | Native argv runtime | PowerShell version/Windows API |
| Filename `-x` thành option | CLI parser | `--` nếu hỗ trợ, positional contract |
| Path hợp lệ nhưng đọc file ngoài root | Filesystem traversal | Canonicalization/dir handle/ACL |
| JSON parse đúng rồi chạy code | Ứng dụng nạp/exec value | Data-to-code sink sau parser |
| Lệnh chạy khác binary dự kiến | PATH shadowing | Trusted absolute executable |
| CLI trả code 0 nhưng output sai | Result validation | Schema/business invariant |
| Token xuất hiện trong logs | Observability boundary | Secrets/redaction/retention |
| stdout bị lẫn progress | Output protocol | Stderr/structured output |
| Container shell khác app env | Process boundary | Launcher/app effective config |
| CI gặp khác local | Runner/shell/version | Parser count và runtime provenance |

### 28.3. Đừng nhầm dấu hiệu với kết luận

Một ký tự lạ trong input **không chứng minh có injection**. Một lệnh bị lỗi **không chứng minh đã bị tấn công**. Cần xác minh parser nào đã chạy, text đã được xử lý như source hay data, và ảnh hưởng đến quyền/tài nguyên nào.

### 28.4. Sửa nguyên nhân gốc thay vì filter output

Nếu source code ghép user text vào shell string, đừng dùng `sed` xóa dấu `;` rồi giữ thiết kế cũ. Chuyển sang argument list/parameter binding, validate semantics và kiểm thử nhiều lớp parser.

## 29. Bài tập và đáp án

Các bài tập phân biệt **nguồn dữ liệu, parser và hành động được cấp quyền**. Chúng không yêu cầu chạy payload thực sự, sửa permission hay thao tác dữ liệu production.

### Bài tập A — Code hay data?

~~~text
User label: a; echo SECOND
~~~

**Hỏi:** Nếu được truyền như một argument vào `sys.argv`, dấu `;` có là command separator?

**Đáp án:** Không. Nó là ký tự trong một string argument. Nếu string bị nhúng thành shell source rồi parse, ý nghĩa có thể thay đổi.

### Bài tập B — Bash expansion có reparse không?

~~~bash
value='a;b'
printf '%s\n' $value
~~~

**Đáp án:** Dấu `;` phát sinh từ biến **không tự** được Bash diễn giải lại như command separator. Unquoted expansion vẫn có thể word splitting/globbing, nên nên quote `"$value"` để giữ ranh giới.

### Bài tập C — Single quotes và command substitution

~~~bash
printf '%s\n' '$(date)'
~~~

**Đáp án:** In literal `$(date)` vì phần text nằm trong single quotes tại source. Không thực thi date.

### Bài tập D — Double quotes và value có khoảng trắng

~~~bash
name='Nguyễn An'
printf '%s\n' "$name"
~~~

**Đáp án:** Giá trị vẫn là một argument; Bash không tách `Nguyễn` và `An` trong quoted expansion.

### Bài tập E — Array có empty argument

~~~bash
args=(--name 'a b' --label '')
# mytool "${args[@]}"
~~~

**Đáp án:** Bốn arguments: `--name`, `a b`, `--label` và chuỗi rỗng. Đây là cách giữ boundaries đúng khi tool chấp nhận contract này.

### Bài tập F — Nguy cơ của eval

User input được app gán vào string, sau đó gọi `eval "$input"`.

**Đáp án:** `eval` parse text thành Bash code. Đây là data-to-code sink; thay bằng operation schema + argument list hoặc trusted script cố định cùng data parameters.

### Bài tập G — source file .env

Một pipeline `source` file `.env` do bên ngoài có quyền sửa.

**Đáp án:** `source` thực thi Bash source, không chỉ đọc data. Dùng dotenv parser + schema và file provenance/permissions rõ.

### Bài tập H — PowerShell single quotes

~~~powershell
$input = '$(Get-Date)'
Write-Output $input
~~~

**Đáp án:** In literal `$(Get-Date)`. Không có PowerShell code execution khi chỉ Write-Output string.

### Bài tập I — Invoke-Expression với string không tin cậy

**Hỏi:** Vì sao `Invoke-Expression $requestBody` rủi ro?

**Đáp án:** Nó chuyển request text thành PowerShell source. Không có lý do dùng interpreter nếu ứng dụng chỉ cần một label/path/operation có schema.

### Bài tập J — LiteralPath

Tên file thật là `[draft].txt`, PowerShell cmdlet nhận `-Path`.

**Đáp án:** `-Path` có thể wildcard-match dấu ngoặc. Nếu cmdlet hỗ trợ, dùng `-LiteralPath` cho một path cụ thể; vẫn phải kiểm tra quyền/file scope.

### Bài tập K — CMD expansion

**Hỏi:** Có thể dùng hàm escape Bash cho `cmd /c` không?

**Đáp án:** Không. CMD có percent/delayed expansion, `^`, batch/control syntax khác; parser phải được xác định riêng, ưu tiên không qua CMD khi chỉ gọi native executable.

### Bài tập L — Windows batch với shell=False

**Hỏi:** `subprocess.run([batch, userArg], shell=False)` có bảo đảm không có CMD parsing?

**Đáp án:** Không nên giả định vậy cho `.bat/.cmd` trên Windows. Batch được CMD diễn giải theo cơ chế OS/runtime; chọn native executable nếu có thể hoặc thiết kế wrapper/input contract riêng.

### Bài tập M — CLI flag bắt đầu dấu trừ

Input tên file `-report.txt` được truyền đúng một argv element nhưng tool báo unknown option.

**Đáp án:** Đây thường là **option injection/parser confusion**, không nhất thiết command injection. Dùng `--` nếu tool hỗ trợ hoặc cơ chế path/positional an toàn khác.

### Bài tập N — Filename có dấu cách

App Python gọi `subprocess.run(["mytool", "--input", "Q1 Report.csv"], shell=False)`.

**Đáp án:** Filename là một argument riêng, không cần thêm dấu nháy literal. Tool còn phải có quyền đọc và chấp nhận `--input` theo contract.

### Bài tập O — Path traversal không có shell

User gửi `../../private/file`, app dùng filesystem API trực tiếp.

**Đáp án:** Không có shell injection nhưng path vẫn có thể thoát root cho phép. Cần containment theo path components, symlink/race handling, OS permissions và authorization.

### Bài tập P — String prefix sai

**Hỏi:** `"/srv/uploads-other".startswith("/srv/uploads")` có chứng minh path nằm trong uploads không?

**Đáp án:** Không. Hai directory khác nhau có chung text prefix; phải so path components và filesystem semantics.

### Bài tập Q — JSON như data, rồi eval

App parse JSON an toàn rồi lấy field `"script"` gọi `eval`.

**Đáp án:** Ranh giới bị vượt ở bước eval, không phải lúc parse JSON. Đừng nhận script tùy ý nếu yêu cầu nghiệp vụ có thể biểu diễn bằng enum/parameters.

### Bài tập R — YAML loader

**Hỏi:** Vì sao dữ liệu YAML không tin cậy nên dùng safe loader phù hợp và schema validation?

**Đáp án:** Một số loaders có tags/constructors cho object đặc biệt; parser an toàn giảm hành vi không mong muốn, còn schema ngăn options hoặc path sai.

### Bài tập S — String boolean

~~~python
bool("false")
~~~

**Đáp án:** Kết quả là `True` trong Python vì string không rỗng. Dùng parser boolean/enum rõ, không truthiness để diễn giải input.

### Bài tập T — Arbitrary executable

API chỉ dùng `shell=False` nhưng user được chọn `program` bất kỳ trong máy.

**Đáp án:** Chưa an toàn. Caller có thể cho chạy executable khác bằng quyền service. Map operation IDs sang trusted executable và kiểm soát authorization.

### Bài tập U — Credential trong argv

**Hỏi:** Nếu truyền token dưới dạng argument array thì token có tự được bảo mật không?

**Đáp án:** Không. Arguments có thể bị lưu/quan sát tùy OS và logging. Chọn kênh credentials được duyệt và redaction.

### Bài tập V — Dòng log chứa newline

Một user label chứa newline và text giống một dòng INFO được in raw vào log.

**Đáp án:** Có thể là **log injection/forgery**, không cần shell. Dùng structured logging/escaping và hạn chế kích thước/control characters.

### Bài tập W — Multi-parser qua SSH

**Hỏi:** Vì sao một quoted argument khi gọi SSH có thể không tương đương gọi native process trực tiếp?

**Đáp án:** SSH remote command thường là text được remote shell parse; có thể có nhiều lần parsing. Dùng data channel/protocol riêng hoặc wrapper được review khi cần.

### Bài tập X — Pipeline status

Bash producer trả 7, consumer cuối trả 0. Không bật pipefail.

**Đáp án:** Pipeline status thường theo consumer cuối và có thể là 0. Dùng `pipefail` hoặc chụp `PIPESTATUS` ngay sau pipeline nếu cần biết mỗi component.

### Bài tập Y — Readonly data nhưng high privileges

Service có quyền ghi filesystem quan trọng, user chỉ được yêu cầu tạo report, nhưng có thể chọn output path tùy ý.

**Đáp án:** Nguy cơ **authorization/path abuse** dù không có shell injection. Giới hạn output root, permissions, operation và audit/review các write side effects.

### Bài tập Z — Khi nào đã đủ điều kiện an toàn?

Một CLI chỉ nhận arguments tách riêng, executable từ allowlist, path hợp lệ nhưng output JSON không đúng schema.

**Đáp án:** Chưa thể đánh dấu success. Input/command boundary chỉ là một phần; consumer cần exit code, parse/validate output và business invariants.

### 29.1. Bảng Đúng/Sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Input chứa dấu `;` tự là command injection” | Sai | Phụ thuộc parser/source context |
| “Bash tự reparse dấu `;` sau parameter expansion thường” | Sai | Không tự thành control operator |
| “`eval` biến text thành shell code” | Đúng | Thêm tầng shell parsing |
| “Quote biến trong Bash giúp giữ một argument” | Đúng | Chống splitting/globbing tương ứng |
| “Dấu nháy bên trong biến tự hoạt động như quotes của source” | Sai | Là dữ liệu literal |
| “`"$@"` giữ từng positional argument của Bash” | Đúng | Khi được quote |
| “PowerShell Write-Output string thực thi string đó như code” | Sai | Chỉ in data |
| “Invoke-Expression được phép nhận dữ liệu bất kỳ mà vẫn an toàn” | Sai | Parse PowerShell source |
| “Start-Process -ArgumentList luôn giữ mỗi element tuyệt đối” | Sai | Phụ thuộc API/version |
| “PowerShell -LiteralPath bỏ wildcard interpretation khi hỗ trợ” | Đúng | Literal path parameter |
| “CMD và Bash có cùng quy tắc escape” | Sai | Parser khác nhau |
| “Windows batch có thể thêm parser CMD” | Đúng | Không giống native PE executable |
| “shell=False loại bỏ mọi nguy cơ trong CLI” | Sai | Option/path/logic abuse còn |
| “Một filename `-n` có thể bị tool hiểu thành option” | Đúng | Option injection |
| “Mọi tool đều hỗ trợ dấu `--`” | Sai | Phải kiểm tra contract |
| “JSON parser chuẩn tự thực thi Bash code trong string” | Sai | String là data |
| “source file không tin cậy chỉ đọc key=value” | Sai | Thực thi shell source |
| “Path traversal có thể xảy ra không cần shell” | Đúng | Filesystem API vẫn chịu tác động path |
| “String prefix check đủ chống symlink/path traversal” | Sai | Component/race issue |
| “User có quyền gọi report nên tự được chọn arbitrary executable” | Sai | Authorization khác nhau |
| “Env và argv có thể lộ secrets” | Đúng | Tùy runtime/logging/security |
| “stderr là nơi chứa thông tin riêng tư không cần redaction” | Sai | Logs có thể thu stderr |
| “Process trả 0 là chứng cứ JSON output chắc đúng” | Sai | Cần schema/business validation |
| “Thông tin từ tool output cũng phải được coi là input” | Đúng | Không eval stdout |
| “Quyền tối thiểu thay thế việc ngăn injection” | Sai | Defense in depth |
| “Structured API giúp giữ ranh giới data/code” | Đúng | Vẫn cần tool contract/validation |

## 30. Checklist trước khi dùng input bên ngoài trong script hoặc automation

- [ ] Tôi đã xác định input đến từ ai, qua hệ thống nào và mức tin cậy nào?
- [ ] Tôi biết thao tác thực sự cần làm, không nhận arbitrary shell source nếu chỉ cần một operation?
- [ ] Tôi phân biệt **text dữ liệu**, **source code**, **parser** và **quyền thực thi**?
- [ ] Tôi xác định mọi parser mà dữ liệu đi qua: Bash, PowerShell, CMD, CLI parser, JSON/YAML, file API?
- [ ] Tôi kiểm tra có lần **parse lại** nào như `eval`, `bash -c`, `Invoke-Expression`, `cmd /c` không?
- [ ] Tôi không dùng `eval` hoặc `Invoke-Expression` với input không tin cậy?
- [ ] Tôi không `source` file config từ nơi không đáng tin rồi tưởng đó chỉ là dữ liệu?
- [ ] Tôi dùng parser JSON/YAML/dotenv đúng ngữ pháp và loại bỏ loader không an toàn?
- [ ] Tôi không dùng Python `eval` để parse JSON hoặc dữ liệu được gửi từ client?
- [ ] Tôi không nối tên file, branch name hoặc label vào shell command string?
- [ ] Khi chỉ cần native executable, tôi dùng API argument list và không qua shell?
- [ ] Tôi biết `shell=False` không tự kiểm tra flags hoặc authorization của executable đích?
- [ ] Tôi dùng allowlist/mapping executable, không cho user chọn program path bất kỳ?
- [ ] Tôi đã xác minh binary/version/source và quyền ghi lên directory chứa binary?
- [ ] Tôi không dùng một hàm quote/escape chung cho Bash, CMD và PowerShell?
- [ ] Tôi phân biệt text sinh ra từ Bash parameter expansion với shell source ban đầu?
- [ ] Tôi biết dấu `;` từ một biến Bash thông thường không tự thành command separator?
- [ ] Tôi quote `"$var"` để tránh unwanted word splitting/pathname expansion?
- [ ] Khi có nhiều arguments trong Bash, tôi dùng `"${args[@]}"`?
- [ ] Trong Bash wrapper, tôi dùng `"$@"` khi muốn chuyển nguyên arguments?
- [ ] Tôi không lưu một command string có quote rồi mở rộng unquoted và kỳ vọng đúng?
- [ ] Tôi không dùng `eval` để “giải quyết” lỗi quote/tách từ?
- [ ] Tôi hiểu single/double quotes trong PowerShell khác Bash?
- [ ] Tôi không gọi `Invoke-Expression` khi chỉ cần `& $exe @args`?
- [ ] Tôi coi `[scriptblock]::Create` từ dữ liệu ngoài là code execution sink?
- [ ] Tôi kiểm soát parameter names khi splat PowerShell hashtable từ input?
- [ ] Tôi dùng `-LiteralPath` khi có pathname literal và cmdlet hỗ trợ?
- [ ] Tôi kiểm thử native argument passing theo PowerShell version triển khai?
- [ ] Tôi không coi `Start-Process -ArgumentList` là guarantee giữ mọi empty args/quotes?
- [ ] Với CMD/batch, tôi kiểm tra percent/delayed expansion và các lớp reparse?
- [ ] Tôi không áp quy tắc quoting POSIX vào `cmd /c`?
- [ ] Nếu dùng Windows batch, tôi không mặc định nó là native executable không qua CMD?
- [ ] Với SSH/remote shell, tôi xác định những lớp local/remote parsing khác nhau?
- [ ] Trong CI, tôi không cấy branch/PR title trực tiếp vào shell source template?
- [ ] Với Docker/kubectl exec, tôi phân biệt arguments của CLI và command bên trong?
- [ ] Tôi biết dấu `--` có thể thuộc parser kubectl hoặc parser tool đích ở hai tầng?
- [ ] Tôi kiểm tra CLI đích có hỗ trợ `--` kết thúc options không?
- [ ] Tôi không cho value tùy ý chọn flag names như `--config`, `--plugin` hoặc output paths?
- [ ] Tôi hiểu command injection khác option injection, path traversal và logic abuse?
- [ ] Tôi giới hạn pathname trong root được phép theo **path components**, không chỉ prefix string?
- [ ] Tôi đã xét symlink/reparse points, canonicalization và TOCTOU tại operation thật?
- [ ] Tôi kiểm tra OS ownership/ACL/capabilities và không nâng quyền vô cớ?
- [ ] Tôi dùng schema cho enum, boolean, integer, size, timeout, path, string?
- [ ] Tôi không dùng truthiness để parse chuỗi `"false"` hoặc `"0"`?
- [ ] Tôi giới hạn input size/control characters theo ngữ cảnh, không cấm ký tự hợp lệ vô cớ?
- [ ] Tôi validate authorization riêng với validation cú pháp?
- [ ] Tôi không dùng input string làm `printf` format hoặc template code?
- [ ] Tôi không lấy stdout của một tool rồi đưa qua `eval` hay `Invoke-Expression`?
- [ ] Tôi tách stdout data, stderr diagnostic và exit status?
- [ ] Tôi kiểm tra returncode, timeout, launch error và schema trước khi tiếp tục?
- [ ] Với pipeline Bash, tôi xét `pipefail`/`PIPESTATUS` để tránh mất lỗi upstream?
- [ ] Tôi không coi mã 0 tự chứng minh nghiệp vụ hoặc file output đúng?
- [ ] Tôi kiểm soát stdin/argv size, Unicode, empty arguments và embedded NUL limitations?
- [ ] Tôi biết arguments và environment có thể bị log/inspect nên không mặc nhiên phù hợp cho secrets?
- [ ] Tôi không dump token, private key, env đầy đủ hoặc raw argv vào logs?
- [ ] Tôi áp dụng redaction, log access control, retention và secret rotation theo policy?
- [ ] Tôi không đưa user-controlled newline/ANSI controls vào log thô không escape?
- [ ] Tôi kiểm thử bằng inspector/an toàn thay vì thực thi “payload tấn công” có tác động?
- [ ] Tôi có test case whitespace, quote, `;`, `*`, `&`, `-` đầu path và empty string?
- [ ] Tôi có test lỗi tool không tồn tại, không có quyền, timeout và nonzero exit?
- [ ] Tôi có kế hoạch rollback/recovery nếu một child đã tạo side effects một phần?
- [ ] Tôi có thể chỉ ra **tại dòng nào** dữ liệu trở thành source code nếu có rủi ro?
- [ ] Tôi có thể giải thích biện pháp sửa trong terms of parser/argument boundary, không chỉ “escape chuỗi”?
- [ ] Tôi không tự mở rộng quyền từ context học tập sang môi trường production?

### 30.1. Bảng quyết định ngắn

| Mục đích | Giao diện nên ưu tiên | Điều vẫn phải kiểm tra |
| --- | --- | --- |
| In chuỗi Bash | `printf '%s\n' "$value"` | Giữ format literal, tránh log injection |
| Chạy executable với input | Argument list / Bash array / `"$@"` | Executable trust, tool options, authorization |
| Đọc JSON | JSON parser | Schema, types, size, permissions |
| Đọc dotenv | Dotenv parser | File trust, config precedence, secrets |
| Đọc file theo tên | Filesystem API / `-LiteralPath` | Root, symlink/race, ACL |
| Gọi remote job | Structured API hoặc protocol stdin/file | Remote parser, identity, logging |
| Cần shell thật | Script source **tĩnh**, data arguments riêng | Shell type/version, security boundary |
| Ghi log về request | Structured logger, redaction | Newline/control chars, secret exposure |

### 30.2. Ba câu hỏi cốt lõi trước khi thực thi

1. **Ai kiểm soát dữ liệu này?** Nếu không phải code đã được review, đừng cho nó tự trở thành source command.
2. **Parser nào đọc nó tiếp theo?** Bash, PowerShell, CMD, CLI parser, JSON parser, pathname resolver và template engine có semantics khác nhau.
3. **Chương trình sẽ làm gì với quyền của nó?** Một value là argument literal vẫn có thể chỉ tới tệp nhạy cảm, chọn plugin hoặc thay operation; phải có validation, authorization và đặc quyền tối thiểu.

**Kết luận:** **dữ liệu đầu vào** không phải **mã lệnh** chỉ vì nó có ký tự giống shell syntax; rủi ro xuất hiện khi ứng dụng, shell hoặc một parser tiếp theo **diễn giải dữ liệu thành cú pháp điều khiển**. Trong Bash, hãy quote variable expansion, dùng arrays và tránh reparse bằng `eval`/`bash -c`; trong PowerShell, tách strings khỏi `Invoke-Expression`/scriptblocks động, dùng call operator/parameter binding và `-LiteralPath`; trong CMD, tôn trọng cơ chế expansion riêng; trong code Python/Node/Java/Go, ưu tiên APIs nhận **executable + từng argument**. Điều đó giảm nguy cơ **command injection**, nhưng không tự giải quyết **option injection, path traversal, config abuse hoặc quyền truy cập**. Kết hợp data schema, allowlist, authorization, quyền tối thiểu, quản lý secrets, kiểm tra mã thoát/output và các lab quan sát argument thực nhận sẽ giúp script và automation an toàn, có thể kiểm chứng và dễ bảo trì.
