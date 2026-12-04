# Nhánh if và lựa chọn theo mẫu bằng case

Trong Bash, để quyết định chạy lệnh nào, bạn thường gặp hai cấu trúc:

~~~bash
if test -f './config.json'; then
  printf 'Đã tìm thấy cấu hình\n'
else
  printf 'Chưa có cấu hình\n' >&2
fi
~~~

và:

~~~bash
case 'report.json' in
  *.json) printf 'Tệp JSON\n' ;;
  *.csv)  printf 'Tệp CSV\n' ;;
  *)      printf 'Định dạng khác\n' ;;
esac
~~~

Cả hai đều dùng để **rẽ nhánh**, nhưng chúng giải quyết hai câu hỏi khác nhau. **`if` quyết định dựa trên trạng thái thành công hoặc thất bại của một lệnh/chuỗi lệnh**. **`case` so khớp một chuỗi với các mẫu của shell**, sau đó chạy danh sách lệnh tương ứng.

Sự khác biệt trở nên quan trọng khi viết shell script tự động hóa: kiểm tra tệp có tồn tại, xác nhận lệnh đã chạy thành công, chọn chế độ vận hành, nhận diện phần mở rộng tệp, xử lý đối số hoặc quyết định có chạy các bước tiếp theo của pipeline. Nếu nhầm `0` với false, nhầm `case` với regex, hoặc quên quote đầu vào, script có thể chọn sai nhánh mà không báo lỗi cú pháp.

Bài học thuộc chương **Điều kiện và vòng lặp** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Chúng ta tập trung vào Bash, đồng thời phân biệt với POSIX `sh`, PowerShell và Command Prompt của Windows để viết các script an toàn, dễ đọc, dễ kiểm tra mã thoát và bảo toàn đối số.

> **Phạm vi:** Các ví dụ chính dùng Bash và tiện ích thông dụng trên Unix-like. `if`/`case` cơ bản thuộc POSIX shell, nhưng `[[ ... ]]`, `(( ... ))`, `=~`, `;&`, `;;&`, mảng và một số tùy chọn là mở rộng của Bash. Những ví dụ PowerShell/CMD là so sánh ngữ nghĩa, không phải bản dịch cú pháp từng ký tự.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc và viết cấu trúc `if ...; then ... elif ...; then ... else ... fi` trong Bash.
- Giải thích vì sao **exit status 0 nghĩa là thành công/true** đối với điều kiện shell, còn trạng thái khác 0 thường là false.
- Phân biệt `test`/`[ ... ]`, `[[ ... ]]` và `(( ... ))`, chọn cú pháp phù hợp tính portable.
- Kiểm tra chuỗi, số nguyên, trạng thái tệp/thư mục và sự thành công của lệnh với đúng quoting.
- Sử dụng `case WORD in PATTERN) ... ;; ... esac` với `*`, `?`, `[...]` và nhiều mẫu ngăn bằng `|`.
- Nhận biết **glob/shell pattern khác regex**, tránh những mẫu vô tình khớp quá rộng.
- Hiểu ý nghĩa `;;` so với hai kết thúc nhánh Bash-specific `;&` và `;;&`.
- Kết hợp nhánh với `&&`, `||`, pipeline, `pipefail`, hàm và kiểm tra mã thoát.
- Thiết kế parser tham số dòng lệnh bằng `case`, dùng `shift` và `--` một cách an toàn.
- So sánh với PowerShell `if`/`switch` và CMD `if`, đặc biệt về kiểu dữ liệu, so sánh và mã thoát.
- Viết ví dụ kiểm tra cấu hình, xử lý lỗi và thử các nhánh bằng dữ liệu nhỏ mà không thực hiện thao tác phá hủy.

## 2. Hai cơ chế rẽ nhánh của Bash

| Cấu trúc | Câu hỏi mà shell trả lời | Dữ liệu đầu vào |
| --- | --- | --- |
| `if COMMAND; then ... fi` | **COMMAND có trả exit status 0 không?** | Một lệnh, pipeline, compound command hoặc danh sách lệnh |
| `case WORD in PATTERN) ... esac` | **WORD khớp mẫu nào đầu tiên?** | Một chuỗi sau các phép mở rộng thích hợp của shell |
| `if [[ condition ]]; then ... fi` | **Biểu thức điều kiện của Bash có đúng không?** | Điều kiện được `[[ ... ]]` đánh giá rồi trả status |
| `if (( expression )); then ... fi` | **Giá trị biểu thức số học có khác 0 không?** | Biểu thức số học được Bash đánh giá rồi trả status |

Hai cấu trúc có thể phối hợp:

~~~bash
mode='staging'
input='./config.json'

if [[ -f "$input" ]]; then
  case "$mode" in
    staging) printf 'Dùng cấu hình staging\n' ;;
    prod)    printf 'Dùng cấu hình production\n' ;;
    *)       printf 'Mode không hợp lệ\n' >&2 ;;
  esac
else
  printf 'Không tìm thấy cấu hình: %s\n' "$input" >&2
fi
~~~

Ở đây `if` hỏi **tệp có phải regular file không**, còn `case` chọn **chế độ**.

~~~mermaid
flowchart TD
    A["Bắt đầu"] --> B{"if: phép kiểm tra trả status 0?"}
    B -->|Không| C["else: báo thiếu file"]
    B -->|Có| D["case: so khớp mode"]
    D -->|staging| E["Nhánh staging"]
    D -->|prod| F["Nhánh production"]
    D -->|khác| G["Nhánh mặc định"]
~~~

**Điểm phân biệt:** `case` không kiểm tra exit status của một command như `if`. Nó so khớp **giá trị đã được mở rộng** với một hoặc nhiều mẫu.

## 3. Mô hình điều kiện trong shell: 0 là true

Trong nhiều ngôn ngữ, bạn quen coi số `0` là false và số khác 0 là true. Đối với **trạng thái lệnh trong shell**, quy ước lại là:

- **Exit status `0`:** lệnh thành công; điều kiện `if` được coi là **true**.
- **Exit status khác `0`:** lệnh không thành công theo hợp đồng của nó; điều kiện được coi là **false**.

~~~bash
if true; then
  printf 'Chạy nhánh then\n'
fi

if false; then
  printf 'Không đến đây\n'
else
  printf 'Chạy nhánh else\n'
fi
~~~

`true` và `false` ở đây là những tiện ích/builtin được thiết kế để trả trạng thái ổn định: `true` trả 0, `false` trả khác 0.

### `if` kiểm tra trạng thái, không lấy text stdout làm Boolean

~~~bash
if printf '%s\n' false; then
  printf 'Nhánh then vẫn chạy\n'
fi
~~~

Lệnh `printf` có thể in chữ `false`, nhưng thường **trả exit status 0**. Vì vậy `if` chạy nhánh `then`. Shell không parse text `false` từ stdout thành một giá trị logic.

Ngược lại:

~~~bash
if bash -c 'exit 5'; then
  printf 'Không chạy nhánh này\n'
else
  printf 'Đã nhận trạng thái thất bại\n'
fi
~~~

Không cần lệnh phải in ra thông báo: chính **exit status** quyết định.

### Mã lỗi không có ý nghĩa chung cho mọi chương trình

`0` thường là thành công, nhưng **ý nghĩa từng mã khác 0** do chương trình quy định. Ví dụ `grep` thường dùng 1 khi **không tìm thấy chuỗi**, `diff` thường dùng 1 khi **hai tệp khác nhau**. Những kết quả đó có thể là nhánh nghiệp vụ bình thường, không nhất thiết là lỗi hệ thống.

## 4. Cú pháp đầy đủ của `if`

Cấu trúc Bash cơ bản:

~~~bash
if command_or_condition; then
  commands_when_true
elif another_command_or_condition; then
  commands_when_second_true
else
  commands_when_all_false
fi
~~~

Những từ khóa:

| Từ khóa | Vai trò |
| --- | --- |
| `if` | Bắt đầu lựa chọn và chạy điều kiện đầu |
| `then` | Bắt đầu danh sách lệnh của nhánh đúng |
| `elif` | Kiểm tra điều kiện tiếp theo nếu các điều kiện trước không đúng |
| `else` | Nhánh cuối nếu không có điều kiện nào đúng |
| `fi` | Kết thúc cấu trúc `if` |

`elif` và `else` có thể vắng mặt. Có thể có nhiều nhánh `elif`, nhưng chỉ có một `else` ở cuối.

### Dấu `;` trước `then` để làm gì?

Hai cách viết tương đương về cấu trúc:

~~~bash
if test -f './config.json'; then
  printf 'OK\n'
fi
~~~

và:

~~~bash
if test -f './config.json'
then
  printf 'OK\n'
fi
~~~

Dấu `;` ngăn cách lệnh điều kiện và từ khóa `then` khi viết **cùng dòng**. Nếu đã xuống dòng tại vị trí hợp lệ, không cần dấu `;`.

**Sai cú pháp thường gặp:**

~~~bash
# Thiếu dấu ; hoặc newline trước then:
# if test -f './config.json' then
#   echo OK
# fi
~~~

### Nhánh `else` không bắt buộc

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'Git đã có trong PATH\n'
fi
~~~

Điều này hữu ích khi bạn chỉ muốn chạy một hành động **nếu** điều kiện đúng. Nhưng nếu thiếu Git khiến automation không thể tiếp tục, nên có nhánh báo lỗi và exit status rõ ràng.

## 5. `if` nhận lệnh bất kỳ, không yêu cầu dấu ngoặc vuông

Một hiểu lầm phổ biến là điều kiện `if` “phải có dấu `[ ... ]`”. Thực tế `if` kiểm tra **exit status của danh sách lệnh**:

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'Có Git\n'
else
  printf 'Thiếu Git\n' >&2
fi
~~~

Không có `[` vì `command -v git` đã tự trả trạng thái thể hiện có tìm được lệnh hay không.

Tương tự:

~~~bash
if grep -Fq -- 'READY' './status.txt'; then
  printf 'Có READY\n'
fi
~~~

`grep -Fq` có trạng thái riêng cho “tìm thấy”/“không tìm thấy”/“lỗi”. Trong script thật cần phân biệt những trạng thái ấy nếu sự khác biệt quan trọng.

### `if` với một nhóm lệnh

~~~bash
if {
  test -r './config.json' &&
  test -s './config.json'
}; then
  printf 'Tệp đọc được và không rỗng\n'
else
  printf 'Tệp không đáp ứng kiểm tra\n' >&2
fi
~~~

`{ ...; }` nhóm các lệnh trong ngữ cảnh shell hiện tại. Điều kiện là **trạng thái của danh sách lệnh** trong nhóm, ở đây dùng `&&` để cả hai phép kiểm tra đều cần thành công.

**Chú ý:** Tác động của `set -e` có những ngoại lệ khi lệnh nằm trong `if`. Vì vậy không giả định nhóm trên sẽ tự dừng tại mọi lỗi nội bộ nếu bạn thêm các bước mà không kiểm tra.

## 6. `test` và `[ ... ]`: những công cụ điều kiện portable

`test` là tiện ích/builtin kiểm tra biểu thức rồi trả status. `[` là một dạng viết tương ứng, với **dấu `]` đóng bắt buộc**:

~~~bash
if test -f './config.json'; then
  printf 'Có file\n'
fi

if [ -f './config.json' ]; then
  printf 'Có file\n'
fi
~~~

Trong nhiều shell, `[` là một command (thường là builtin), **không phải dấu ngoặc cấu trúc tự do**. Vì thế khoảng trắng là bắt buộc:

~~~bash
# Đúng:
[ "$mode" = 'prod' ]

# Sai vì không tạo các token [ , biểu thức , ] riêng:
# ["$mode"='prod']
~~~

### Phép kiểm tra chuỗi cơ bản

~~~bash
mode='staging'

[ "$mode" = 'staging' ]    # So sánh bằng
[ "$mode" != 'prod' ]      # So sánh khác
[ -z "$mode" ]            # Chuỗi rỗng?
[ -n "$mode" ]            # Chuỗi khác rỗng?
~~~

Khi dùng `[ ... ]` hoặc `test`, hãy quote biến:

~~~bash
if [ "$mode" = 'staging' ]; then
  printf 'Staging\n'
fi
~~~

Điều này bảo vệ giá trị có khoảng trắng, ký tự wildcard và trường hợp chuỗi rỗng. Không viết `[ $mode = staging ]` rồi phụ thuộc việc input luôn “đẹp”.

### `=` và `==` có giống nhau không?

Trong POSIX `test`/`[`, toán tử so sánh chuỗi portable là **`=`**. Bash có hỗ trợ `==` trong nhiều ngữ cảnh, nhưng nếu viết script POSIX `sh`, dùng `=` để tránh phụ thuộc mở rộng của shell.

## 7. Kiểm tra số nguyên bằng `[ ... ]`

Với `test`/`[`, các toán tử số nguyên là:

| Toán tử | Nghĩa |
| --- | --- |
| `-eq` | Bằng |
| `-ne` | Khác |
| `-lt` | Nhỏ hơn |
| `-le` | Nhỏ hơn hoặc bằng |
| `-gt` | Lớn hơn |
| `-ge` | Lớn hơn hoặc bằng |

Ví dụ:

~~~bash
retry=3

if [ "$retry" -ge 1 ] && [ "$retry" -le 5 ]; then
  printf 'Số lần thử trong phạm vi\n'
else
  printf 'Ngoài phạm vi\n' >&2
fi
~~~

**Dữ liệu phải là số nguyên hợp lệ** theo quy tắc của công cụ. Nếu `retry='three'`, phép kiểm tra có thể báo lỗi cú pháp/số nguyên và trả trạng thái khác 0. Việc rơi vào nhánh `else` không đủ để kết luận “số ngoài phạm vi”, vì đó có thể là **dữ liệu sai định dạng**.

### Không dùng `<` và `>` cho số trong `[ ... ]`

~~~bash
# Không viết:
# [ "$retry" > 2 ]
~~~

Dấu `>` ngoài ngữ cảnh thích hợp có thể bị shell phân tích như **toán tử redirection**, không phải so sánh số. Dùng `-gt` cho `test`/`[`, hoặc dùng arithmetic evaluation của Bash.

### Cần validate input trước khi so sánh

~~~bash
retry='3'

case "$retry" in
  ''|*[!0-9]*)
    printf 'retry phải chứa toàn chữ số 0-9\n' >&2
    exit 2
    ;;
esac

if [ "$retry" -ge 1 ] && [ "$retry" -le 5 ]; then
  printf 'retry hợp lệ\n'
else
  printf 'retry ngoài khoảng 1..5\n' >&2
fi
~~~

Bộ lọc bằng `case` ngăn ký tự không phải chữ số trong ví dụ. Khi nhập số lớn, dấu cộng/trừ, số 0 đầu hoặc giới hạn số nguyên, script vẫn cần quy tắc kiểm tra riêng theo nghiệp vụ.

## 8. Kiểm tra tệp, thư mục và quyền

Một số toán tử phổ biến trong `test`/`[`:

| Toán tử | Điều kiện |
| --- | --- |
| `-e PATH` | Path tồn tại theo cơ chế test phù hợp |
| `-f PATH` | Path trỏ tới regular file |
| `-d PATH` | Path trỏ tới directory |
| `-r PATH` | Có thể đọc theo kiểm tra quyền của tiến trình |
| `-w PATH` | Có thể ghi theo kiểm tra quyền |
| `-x PATH` | Có thể execute/traverse theo ngữ nghĩa hệ |
| `-s PATH` | File tồn tại và có kích thước lớn hơn 0 |
| `-L PATH` / `-h PATH` | Path là symbolic link theo triển khai hỗ trợ |
| `-z STRING` | Chuỗi rỗng; không phải kiểm tra tệp |

Ví dụ:

~~~bash
input='./logs/app.log'

if [ -f "$input" ] && [ -r "$input" ]; then
  printf 'Có regular file và kiểm tra quyền đọc thành công\n'
else
  printf 'Không tìm thấy file đọc được: %s\n' "$input" >&2
fi
~~~

### Kiểm tra trước khi thao tác chưa phải bảo đảm

Giữa thời điểm `[ -f "$input" ]` và thời điểm `cat "$input"`, file có thể bị thay đổi, xóa hoặc thay bằng symlink. Đây là rủi ro **time-of-check to time-of-use (TOCTOU)**.

Vì vậy vẫn phải kiểm tra **kết quả thực tế** của thao tác:

~~~bash
if content=$(cat -- "$input"); then
  printf 'Đọc thành công, số byte ký tự chuỗi: %s\n' "${#content}"
else
  rc=$?
  printf 'Không đọc được input, mã %s\n' "$rc" >&2
fi
~~~

Ví dụ này dùng command substitution, có đặc điểm loại newline cuối và không bảo toàn dữ liệu nhị phân/NUL; nó chỉ minh họa cách **kiểm tra mã lỗi của phép đọc text**. Nếu cần giữ file nguyên vẹn, hãy xử lý bằng công cụ đọc/ghi phù hợp thay vì đưa toàn bộ vào một biến shell.

## 9. `[[ ... ]]`: biểu thức điều kiện mở rộng của Bash

Bash có từ khóa điều kiện `[[ ... ]]`:

~~~bash
filename='report final.json'

if [[ -f "$filename" ]]; then
  printf 'Đã có file\n'
fi
~~~

`[[ ... ]]` có những quy tắc parsing khác `[ ... ]`, hữu ích cho:

- So sánh chuỗi `==`, `!=`.
- So khớp **shell pattern** bằng `== PATTERN`.
- So khớp **regular expression mở rộng** bằng `=~ REGEX`.
- Kết hợp điều kiện bằng `&&` và `||` **bên trong** biểu thức.
- Tránh nhiều lỗi word splitting và pathname expansion của `[ ... ]` khi tham chiếu biến.

### So sánh với `[ ... ]`

| Trường hợp | `[ ... ]` | `[[ ... ]]` |
| --- | --- | --- |
| POSIX `sh` | Có | Không được bảo đảm |
| Phép so sánh bằng text | `=` | `==` hoặc `=` |
| Pattern matching trên chuỗi | Không theo kiểu `[[ x == pattern ]]` | Có |
| Regex matching `=~` | Không | Có trong Bash |
| `&&` / `||` trong biểu thức | Nên kết hợp bằng các lệnh riêng | Có thể dùng trực tiếp |
| Quoting RHS của `==` | So sánh literal theo test | **Ảnh hưởng việc coi RHS là literal hay pattern** |

**Lưu ý:** `[[ ... ]]` không phải phiên bản “thay thế tuyệt đối” của `[ ... ]`. Nó là cú pháp **Bash-specific** và có các quy tắc riêng khi RHS chứa wildcard hoặc regex.

## 10. Pattern trong `[[ STRING == PATTERN ]]`

Ví dụ:

~~~bash
file='backup-2026.json'

if [[ "$file" == *.json ]]; then
  printf 'Tên kết thúc bằng .json\n'
fi
~~~

Ở đây `*.json` là **shell pattern** của toán tử `==` trong `[[ ... ]]`. Dấu `*` có thể khớp chuỗi ký tự bất kỳ.

### Khi quote pattern, ý nghĩa có thể thay đổi

~~~bash
file='backup-2026.json'

[[ "$file" == *.json ]]     # So khớp pattern
[[ "$file" == "*.json" ]]   # So sánh với chuỗi literal "*.json"
~~~

Dạng thứ hai không khớp `backup-2026.json` vì dấu `*` được quote và không đóng vai trò wildcard.

### Biến chứa pattern

~~~bash
file='report.json'
pattern='*.json'

if [[ "$file" == $pattern ]]; then
  printf 'Khớp pattern động\n'
fi
~~~

Nếu viết `[[ "$file" == "$pattern" ]]`, phần pattern có thể được xem theo nghĩa literal, không phải wildcard, tùy cách quote. **Không “gỡ quote” dữ liệu không tin cậy một cách vô thức**: hãy quyết định input là **mẫu** hay **chuỗi literal**.

Bài học về quoting:

- Quote biến chứa **dữ liệu** để giữ nguyên giá trị.
- Với các vị trí được định nghĩa là **mẫu của shell**, việc quote hay không quote **có thể đổi hợp đồng so khớp**.
- Không dùng `eval` để “kích hoạt” wildcard hoặc regex từ user input.

## 11. Regex trong `[[ STRING =~ REGEX ]]` không phải glob

Bash hỗ trợ biểu thức điều kiện regex:

~~~bash
port='8080'

if [[ "$port" =~ ^[0-9]+$ ]]; then
  printf 'Chuỗi chỉ gồm chữ số\n'
else
  printf 'Đầu vào có ký tự không phải chữ số\n' >&2
fi
~~~

`=~` dùng cú pháp **extended regular expression** theo cơ chế Bash/regex library của hệ thống. Dấu `^` và `$` neo đầu/cuối; `+` lặp ít nhất một lần.

So sánh:

| Mục tiêu | Glob/shell pattern | Regex |
| --- | --- | --- |
| Bất kỳ chuỗi ký tự | `*` | `.*` |
| Một ký tự | `?` | `.` |
| Một chữ số ASCII | `[0-9]` | `[0-9]` |
| Một hoặc nhiều chữ số | Không có dạng `[0-9]+` như glob cơ bản | `[0-9]+` |
| Neo đầu/cuối | Pattern của `case`/`==` khớp toàn chuỗi theo ngữ nghĩa vị trí | `^...$` nếu cần neo |

**Ví dụ dễ sai:**

~~~bash
text='abc123xyz'

# Regex không neo có thể tìm một phần khớp:
if [[ "$text" =~ [0-9]+ ]]; then
  printf 'Có chữ số ở đâu đó\n'
fi
~~~

Nếu muốn **toàn bộ chuỗi** là số nguyên dương dạng chữ số, hãy dùng `^[0-9]+$` và tiếp tục kiểm tra miền giá trị.

### Regex trong biến

~~~bash
regex='^[a-z][a-z0-9_-]{2,15}$'
name='api_01'

if [[ "$name" =~ $regex ]]; then
  printf 'Tên phù hợp định dạng\n'
fi
~~~

Đưa regex vào biến giúp tránh một số nhầm lẫn ký tự khi quote. Việc quote toàn bộ regex ở RHS có thể khiến phần được quote bị so khớp literal theo quy tắc Bash; phải kiểm tra chính xác hợp đồng mình muốn.

Trong Bash, `BASH_REMATCH` có thể lưu những đoạn khớp regex khi phép so khớp thành công. Nếu dùng capturing groups, đừng vô tình ghi đè thông tin khớp bằng một lần so khớp `=~` khác trước khi đọc nó.

## 12. `(( ... ))`: điều kiện số học của Bash

Trong Bash, cấu trúc arithmetic evaluation:

~~~bash
count=3

if (( count > 0 )); then
  printf 'Có dữ liệu\n'
fi
~~~

đánh giá một biểu thức số học. Nó trả **exit status 0 khi giá trị biểu thức khác 0**, trả **exit status 1 khi giá trị biểu thức bằng 0**.

~~~bash
if (( 2 - 2 )); then
  printf 'Không đến đây\n'
else
  printf 'Biểu thức số học bằng 0\n'
fi
~~~

Ở đây phép tính ra số 0, nên `if` chọn `else`.

### Bẫy với `((count++))`

~~~bash
count=0

((count++))
status=$?

printf 'count=%s; status=%s\n' "$count" "$status"
~~~

`count` tăng thành 1, nhưng giá trị của biểu thức **post-increment** là **giá trị cũ 0**, nên lệnh `((count++))` trả status 1. Trong script bật `set -e`, trường hợp này có thể làm script kết thúc không như ý nếu dùng sai ngữ cảnh.

Nếu chỉ muốn tăng:

~~~bash
count=$((count + 1))
~~~

hoặc cân nhắc `((++count))` khi bạn thực sự hiểu trạng thái trả về. Cách gán tường minh thường dễ bảo trì hơn.

### Đừng đưa dữ liệu không tin cậy trực tiếp vào biểu thức số học

Các phép đánh giá số học của Bash có cú pháp biểu thức riêng, có thể gây hành vi bất ngờ khi đầu vào chứa ký tự lạ hoặc quá lớn. Trước khi dùng làm chỉ số, cổng mạng hay số lần retry:

1. Kiểm tra định dạng theo yêu cầu.
2. Kiểm tra giới hạn giá trị.
3. Xem cách Bash xử lý số có số 0 đầu.
4. Tránh dùng `eval` hoặc mở rộng số học trên dữ liệu chưa được xác thực.

## 13. Nhiều nhánh `elif`: thứ tự kiểm tra có ý nghĩa

Ví dụ phân loại thời gian chờ:

~~~bash
seconds=12

if (( seconds < 0 )); then
  printf 'Giá trị không hợp lệ\n'
elif (( seconds == 0 )); then
  printf 'Không phải chờ\n'
elif (( seconds <= 10 )); then
  printf 'Chờ ngắn\n'
else
  printf 'Chờ dài\n'
fi
~~~

Bash đánh giá điều kiện **theo thứ tự**; điều kiện đầu tiên đúng sẽ chọn nhánh tương ứng, các `elif` sau không được kiểm tra.

### Sắp xếp điều kiện từ cụ thể đến tổng quát

~~~bash
level=95

if (( level >= 90 )); then
  printf 'Xuất sắc\n'
elif (( level >= 70 )); then
  printf 'Tốt\n'
elif (( level >= 50 )); then
  printf 'Đạt\n'
else
  printf 'Chưa đạt\n'
fi
~~~

Nếu đặt điều kiện `level >= 50` trước `level >= 90`, nhánh tổng quát có thể **bắt mất** các trường hợp mà bạn định phân loại là “xuất sắc”.

### Có nên thay `elif` bằng `case`?

- Dùng `elif` khi kiểm tra **các điều kiện độc lập** như file, network check, so sánh số, mã thoát.
- Dùng `case` khi đang **phân loại một chuỗi theo mẫu** như extension, chế độ, tiền tố hoặc nhóm lựa chọn.
- Với những điều kiện vừa cần so sánh số, vừa cần status, `if/elif` thường tự nhiên hơn.

## 14. `case ... in ... esac`: lựa chọn theo mẫu

Cú pháp POSIX shell cơ bản:

~~~bash
case "$word" in
  pattern1)
    commands_for_first
    ;;
  pattern2|pattern3)
    commands_for_second_or_third
    ;;
  *)
    commands_for_default
    ;;
esac
~~~

Các thành phần:

| Thành phần | Ý nghĩa |
| --- | --- |
| `case` | Bắt đầu lựa chọn theo mẫu |
| `"$word"` | Giá trị sẽ được so khớp |
| `in` | Bắt đầu danh sách mẫu |
| `pattern)` | Một mẫu và nhánh lệnh tương ứng |
| `pattern1\|pattern2)` | Một nhánh nhận **một trong nhiều mẫu** |
| `;;` | Kết thúc nhánh theo cách thông dụng |
| `*` | Mẫu wildcard khớp **mọi chuỗi**, thường làm nhánh mặc định |
| `esac` | Kết thúc `case` |

Ví dụ:

~~~bash
mode='staging'

case "$mode" in
  dev|development)
    printf 'Môi trường phát triển\n'
    ;;
  staging|test)
    printf 'Môi trường thử nghiệm\n'
    ;;
  prod|production)
    printf 'Môi trường production\n'
    ;;
  *)
    printf 'Môi trường không hợp lệ: %s\n' "$mode" >&2
    ;;
esac
~~~

### `case` so khớp từ trên xuống

Khi sử dụng `;;`, Bash chọn **nhánh có mẫu khớp đầu tiên**, thực thi nhánh và không tự chạy những nhánh tiếp theo.

~~~bash
name='config.json'

case "$name" in
  *)
    printf 'Bắt mọi tên\n'
    ;;
  *.json)
    printf 'Nhánh này không được đến\n'
    ;;
esac
~~~

Đặt `*` trước khiến nó che mọi nhánh sau. Hãy đưa các mẫu **cụ thể lên trước**, nhánh mặc định `*` xuống cuối.

## 15. Mẫu `case` là glob/shell pattern, không phải regex

Các ký hiệu phổ biến:

| Mẫu shell | Ý nghĩa |
| --- | --- |
| `*` | Bất kỳ chuỗi ký tự nào, có thể rỗng |
| `?` | Một ký tự bất kỳ |
| `[abc]` | Một ký tự là `a`, `b` hoặc `c` |
| `[0-9]` | Một ký tự trong lớp `0` đến `9` theo cách diễn giải pattern/locale |
| `[!0-9]` | Một ký tự **không** thuộc `0` đến `9` |
| `*.json` | Tên kết thúc bằng `.json` |
| `log-*` | Tên bắt đầu bằng `log-` |

Ví dụ phân loại:

~~~bash
name='backup-2026.tar.gz'

case "$name" in
  *.tar.gz)
    printf 'Gói tar được nén gzip\n'
    ;;
  *.gz)
    printf 'Dữ liệu kết thúc bằng .gz\n'
    ;;
  *.json)
    printf 'JSON\n'
    ;;
  *)
    printf 'Định dạng khác\n'
    ;;
esac
~~~

Dù `*.tar.gz` và `*.gz` đều khớp tên mẫu, **nhánh đầu tiên** sẽ được chọn khi kết thúc bằng `;;`.

### Tránh suy luận cú pháp regex vào `case`

Trong regex, `[0-9]+` có nghĩa “một hoặc nhiều chữ số”. Với shell pattern cơ bản, dấu `+` **không tự mang nghĩa lặp** như trong regex.

~~~bash
word='123'

case "$word" in
  [0-9]+)
    printf 'Không phải cách kiểm tra toàn bộ số bằng glob cơ bản\n'
    ;;
  *)
    printf 'Không khớp mẫu trên\n'
    ;;
esac
~~~

Dùng **regex Bash `=~`** hoặc mẫu phủ định phù hợp nếu cần xác thực một chuỗi toàn chữ số.

## 16. Kiểm tra toàn chữ số bằng `case`

Một cách tương đối portable để kiểm tra chuỗi **khác rỗng và chỉ chứa chữ số 0–9**:

~~~bash
value='12345'

case "$value" in
  ''|*[!0-9]*)
    printf 'Dữ liệu không phải chuỗi toàn chữ số\n' >&2
    ;;
  *)
    printf 'Dữ liệu chỉ chứa chữ số\n'
    ;;
esac
~~~

Phân tích:

1. `''` khớp chuỗi rỗng.
2. `*[!0-9]*` khớp chuỗi **có ít nhất một ký tự không phải chữ số**.
3. Nhánh `*` còn lại nghĩa là chuỗi khác rỗng và không có ký tự nào ngoài tập `0-9`.

### Vì sao `[0-9]*` chưa đủ?

~~~bash
value='1abc'

case "$value" in
  [0-9]*)
    printf 'Mẫu vẫn có thể khớp 1abc\n'
    ;;
esac
~~~

`[0-9]*` nghĩa là **một ký tự đầu là chữ số, sau đó là bất kỳ chuỗi nào**. Nó không buộc tất cả ký tự đều là chữ số. Đây là lỗi logic thường gặp.

**Giới hạn:** Kiểm tra chỉ gồm chữ số không xác nhận miền giá trị. `00008`, `999999999999999999999` và `0` có thể cần xử lý khác tùy hợp đồng số học. Khi chuyển sang số nguyên, kiểm tra độ dài/phạm vi và quy tắc số có số 0 đầu.

## 17. Nhiều mẫu trong một nhánh: dấu `|` không phải pipeline

Trong `case`:

~~~bash
case "$action" in
  start|run|launch)
    printf 'Bắt đầu\n'
    ;;
  stop|halt)
    printf 'Dừng\n'
    ;;
  *)
    printf 'Không hiểu action\n' >&2
    ;;
esac
~~~

Dấu `|` bên trong danh sách pattern có nghĩa **“hoặc mẫu này, hoặc mẫu kia”** trong ngữ pháp `case`. Nó **không tạo pipe nối stdout với stdin** như:

~~~bash
printf '%s\n' data | wc -l
~~~

Cùng một ký tự có ý nghĩa khác vì **ngữ cảnh ngữ pháp** khác nhau.

### Có thể dùng chuỗi literal chứa khoảng trắng

~~~bash
case "$state" in
  'not ready')
    printf 'Chưa sẵn sàng\n'
    ;;
  'ready')
    printf 'Sẵn sàng\n'
    ;;
esac
~~~

Dấu nháy giúp mẫu chứa khoảng trắng được diễn giải là **một mẫu literal**. Không tự nối hoặc tách text từ user input thành nhiều pattern bằng `eval`.

### Các mẫu phân biệt hoa thường

Trong Bash thông thường, pattern matching của `case` có phân biệt hoa/thường. Do đó `READY` không mặc nhiên khớp `ready`. Bash có `shopt -s nocasematch` làm thay đổi hành vi so khớp trong các ngữ cảnh phù hợp, nhưng đây là tùy chọn không portable và có thể gây tác dụng rộng.

Nếu ứng dụng muốn nhận hai dạng, có thể liệt kê:

~~~bash
case "$state" in
  ready|READY)
    printf 'Ready\n'
    ;;
esac
~~~

Hoặc chuẩn hóa đầu vào có chủ đích và chú ý locale/Unicode.

## 18. `;;`, `;&` và `;;&`: ba cách kết thúc nhánh trong Bash

Bash có nhiều kiểu kết thúc nhánh `case`. Không phải tất cả đều thuộc POSIX `sh`.

| Kết thúc nhánh | Hành vi | Portable POSIX `sh`? |
| --- | --- | --- |
| `;;` | Dừng nhánh; không thực hiện các nhánh sau | **Có** |
| `;&` | Tiếp tục thực thi **danh sách lệnh của nhánh kế tiếp** mà không cần so khớp mẫu đó | Không |
| `;;&` | Tiếp tục **kiểm tra các pattern phía sau** và chạy nhánh tiếp theo khớp | Không |

### `;;`: trường hợp mặc định

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'A\n'
    ;;
  *)
    printf 'DEFAULT\n'
    ;;
esac
~~~

Kết quả:

~~~text
A
~~~

### `;&`: chạy tiếp phần thân nhánh kế tiếp

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'A\n'
    ;&
  z*)
    printf 'Z-BODY\n'
    ;;
esac
~~~

Kết quả:

~~~text
A
Z-BODY
~~~

Mặc dù `alpha` **không khớp `z*`**, `;&` yêu cầu thực thi phần thân nhánh kế tiếp mà không cần kiểm tra pattern của nhánh đó. Đây là kiểu *fall-through* về **lệnh**.

### `;;&`: kiểm tra mẫu tiếp theo

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'Bắt đầu bằng a\n'
    ;;&
  *a)
    printf 'Kết thúc bằng a\n'
    ;;
  *)
    printf 'Không chạy nếu đã dừng tại nhánh trước\n'
    ;;
esac
~~~

Kết quả thường là:

~~~text
Bắt đầu bằng a
Kết thúc bằng a
~~~

Nhánh thứ hai khớp nên được chạy. Vì nó kết thúc `;;`, Bash không xét tiếp mẫu `*`.

**Lưu ý:** Các kết thúc `;&` và `;;&` là mở rộng của Bash (có trong các phiên bản hiện đại, không dùng trong POSIX `sh`). Chúng hữu ích nhưng dễ làm luồng điều khiển khó đọc. Khi cần nhiều phép kiểm tra độc lập, đôi khi nhiều `if` rõ ràng hơn một `case` có nhiều fall-through.

## 19. Quoting trong `case` và mẫu động

Vế giá trị:

~~~bash
case "$filename" in
  *.json) printf 'JSON\n' ;;
  *)      printf 'Other\n' ;;
esac
~~~

Dùng `"$filename"` để thể hiện rõ đây là một giá trị duy nhất. Trong cấu trúc `case`, Bash có các quy tắc expansion đặc thù; quoting vẫn giúp người đọc nhận biết phần nào là **dữ liệu**.

### Pattern literal và wildcard

~~~bash
filename='*.json'

case "$filename" in
  '*.json')
    printf 'Tên literal gồm dấu sao và .json\n'
    ;;
esac
~~~

Mẫu được quote `'*.json'` mang dấu `*` **literal**, nên chỉ khớp chuỗi tương ứng; còn `*.json` không quote có thể khớp nhiều tên kết thúc bằng `.json`.

### Pattern lưu trong biến

~~~bash
filename='report.json'
suffix_pattern='*.json'

case "$filename" in
  $suffix_pattern)
    printf 'Khớp mẫu biến\n'
    ;;
  *)
    printf 'Không khớp\n'
    ;;
esac
~~~

Với ví dụ Bash này, biến ở vị trí pattern có thể đóng vai trò shell pattern. Nếu muốn tên **literal** mà user đã nhập, bạn cần thiết kế biểu thức kiểm tra literal (chẳng hạn `[ "$filename" = "$expected" ]`) thay vì vô tình dùng dữ liệu làm wildcard pattern.

**Không dùng `eval`** để dựng `case` động. Khi danh sách lựa chọn đến từ người dùng, ưu tiên một tập **nhánh đã khai báo** hoặc một cơ chế dữ liệu/parser có kiểm tra.

## 20. `case` cho chọn extension: chỉ là phân loại tên, không xác thực nội dung

Ví dụ:

~~~bash
input='backup.tar.gz'

case "$input" in
  *.tar.gz|*.tgz)
    format='tar-gzip'
    ;;
  *.json)
    format='json'
    ;;
  *.csv)
    format='csv'
    ;;
  *)
    format='unknown'
    ;;
esac

printf 'Định dạng suy đoán: %s\n' "$format"
~~~

Đây là **nhận diện theo tên tệp**, không phải kiểm tra byte nội dung. Một file tên `report.json` hoàn toàn có thể chứa text không hợp lệ hoặc dữ liệu nhị phân.

Khi làm việc với file quan trọng:

1. `case` dùng để chọn **parser dự kiến**.
2. Kiểm tra file tồn tại/có thể đọc được.
3. Parser kiểm tra **cú pháp/định dạng thật**.
4. Ứng dụng kiểm tra **schema** và các quy tắc nghiệp vụ.
5. Mọi lệnh kiểm tra cần có xử lý **exit status**.

Không tự coi extension đúng là chứng minh dữ liệu an toàn.

## 21. `case` dùng cho parser đối số CLI

Một trong những ứng dụng phổ biến nhất của `case` là **phân loại tùy chọn**:

~~~bash
#!/usr/bin/env bash
set -u

mode='staging'
dry_run=false

while (( $# > 0 )); do
  case "$1" in
    --mode)
      if (( $# < 2 )); then
        printf 'Thiếu giá trị cho --mode\n' >&2
        exit 2
      fi
      mode=$2
      shift 2
      ;;
    --mode=*)
      mode=${1#--mode=}
      shift
      ;;
    --dry-run)
      dry_run=true
      shift
      ;;
    -h|--help)
      printf 'Usage: %s [--mode staging|prod] [--dry-run]\n' "$0"
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      printf 'Tùy chọn không hợp lệ: %s\n' "$1" >&2
      exit 2
      ;;
    *)
      printf 'Đối số vị trí: <%s>\n' "$1"
      shift
      ;;
  esac
done

case "$mode" in
  staging|prod)
    printf 'mode=%s, dry_run=%s\n' "$mode" "$dry_run"
    ;;
  *)
    printf 'Mode không hợp lệ: %s\n' "$mode" >&2
    exit 2
    ;;
esac
~~~

### Các bước trong parser

- `while (( $# > 0 ))` lặp khi còn đối số.
- `case "$1"` chọn hành động theo token đang xét.
- `shift` bỏ một đối số đầu; `shift 2` bỏ tùy chọn `--mode` cùng giá trị đi theo.
- `--mode=*` hỗ trợ dạng `--mode=prod`.
- `--` thường được dùng làm **dấu kết thúc tùy chọn**; phần sau nên được xử lý như dữ liệu positional theo hợp đồng.
- Nhánh `-*` báo lỗi với các tùy chọn không được hỗ trợ.
- Bước `case "$mode"` cuối cùng kiểm tra lựa chọn thực sự thuộc tập cho phép.

**Giới hạn của ví dụ:** Đây là parser đơn giản cho mục đích học. Sau `--`, vòng lặp dừng và các đối số còn lại chưa được xử lý; nếu script cần hỗ trợ chúng, phải bổ sung code. Ngoài ra việc nhận giá trị theo sau `--mode` là chính sách riêng: ở đây giá trị bắt đầu bằng dấu `-` vẫn được đọc làm value rồi sẽ bị kiểm tra tập hợp `staging|prod` ở bước sau.

### Vì sao không dùng `eval` để xử lý tham số?

Mỗi đối số là **dữ liệu riêng**. `eval "$*"` hoặc `bash -c "$user_input"` yêu cầu shell parse dữ liệu thành lệnh mới, dễ dẫn tới command injection. Giữ đối số trong `"$@"`/biến/mảng và phân nhánh theo tập lựa chọn đã định nghĩa.

## 22. `if` và `case` trong một hàm kiểm tra cấu hình

Ví dụ một hàm muốn nhận `MODE` là một trong ba giá trị và bắt buộc có `CONFIG_FILE`:

~~~bash
validate_config() {
  local mode=$1
  local config=$2

  if [[ ! -f "$config" ]]; then
    printf 'Thiếu config file: %s\n' "$config" >&2
    return 2
  fi

  case "$mode" in
    dev|staging|prod)
      ;;
    *)
      printf 'MODE không hợp lệ: %s\n' "$mode" >&2
      return 2
      ;;
  esac

  if [[ ! -r "$config" ]]; then
    printf 'Không đọc được config: %s\n' "$config" >&2
    return 3
  fi

  return 0
}
~~~

Gọi hàm:

~~~bash
mode='staging'
config='./config.json'

if validate_config "$mode" "$config"; then
  printf 'Cấu hình qua kiểm tra cơ bản\n'
else
  rc=$?
  printf 'Không hợp lệ, mã %s\n' "$rc" >&2
fi
~~~

Hàm dùng:

- `if` để kiểm tra **đặc điểm filesystem**.
- `case` để kiểm tra **lựa chọn string**.
- `return N` để trả trạng thái cho caller.
- Quote mọi biến đường dẫn và giá trị.

**Giới hạn:** Hàm không xác minh nội dung JSON hay khả năng đọc trong mọi điều kiện sau thời điểm kiểm tra. Khi dùng cấu hình thật, bước parse bằng `jq`/PowerShell/Python vẫn phải kiểm tra lỗi; không dựa vào `-r` như bảo đảm suốt vòng đời.

## 23. Mã thoát của `if` và `case` khi không nhánh nào chạy

Hai cấu trúc là **compound commands** và có exit status riêng.

### `if`

Thông thường status của `if` là status của danh sách lệnh được thực thi trong nhánh được chọn; nếu **không có điều kiện nào đúng và không có nhánh `else`**, status của toàn `if` có thể là **0** theo quy tắc Bash/POSIX shell.

~~~bash
if false; then
  printf 'Không chạy\n'
fi

printf 'if status=%s\n' "$?"
~~~

Có thể in:

~~~text
if status=0
~~~

Điều này khác với status của điều kiện `false` vốn là 1. Vì vậy **không lấy status sau một `if` rỗng để suy ra điều kiện đã đúng**.

### `case`

Với các nhánh sử dụng `;;` thông thường, status của `case` phản ánh status của danh sách lệnh ở nhánh đã thực thi; nếu không có mẫu nào khớp, Bash thường trả **0**.

~~~bash
case 'unknown' in
  ready)
    false
    ;;
esac

printf 'case status=%s\n' "$?"
~~~

Thường in 0 vì **không nhánh nào khớp**. Nếu việc không khớp là thất bại nghiệp vụ, hãy có nhánh mặc định trả lỗi:

~~~bash
case "$mode" in
  dev|staging|prod)
    ;;
  *)
    printf 'Unknown mode\n' >&2
    exit 2
    ;;
esac
~~~

### Khi nhánh có nhiều lệnh

~~~bash
case "$mode" in
  staging)
    false
    printf 'Tiếp tục\n'
    ;;
esac
~~~

Nếu `printf` thành công, status của nhánh có thể là 0 mặc dù `false` thất bại. **Grouping và branching không tự tổng hợp mọi lỗi**; phải kiểm tra bước quan trọng.

## 24. `if`, `&&`, `||` và `set -e`

Một dòng Bash thường gặp:

~~~bash
set -e
~~~

Tên tùy chọn là `errexit`: có thể làm script non-interactive thoát khi gặp lỗi trong **những ngữ cảnh phù hợp**. Nhưng các điều kiện của `if`, những lệnh trong danh sách `&&`/`||` và những compound commands được gọi trong ngữ cảnh điều kiện có những ngoại lệ.

Ví dụ:

~~~bash
bash -c '
  set -e

  if false; then
    printf "Không đến đây\n"
  else
    printf "Điều kiện false được xử lý bình thường\n"
  fi

  printf "Script vẫn tiếp tục\n"
'
~~~

`false` trong điều kiện `if` **không buộc** shell thoát. Đó là điều cần thiết để `if` có thể kiểm tra status.

### Hàm được gọi trong điều kiện có ngoại lệ sâu hơn

~~~bash
bash -c '
  set -e

  demo() {
    false
    printf "Hàm tiếp tục\n"
  }

  if demo; then
    printf "Hàm được coi là thành công\n"
  fi
'
~~~

Trong Bash, khi gọi hàm trong ngữ cảnh mà `errexit` đang bị bỏ qua, các lệnh bên trong hàm cũng có thể không làm Bash thoát như bạn dự tính. `printf` cuối thành công nên hàm có thể trả 0.

**Cách tốt hơn:** trong hàm quan trọng, kiểm tra mã lỗi tường minh và dùng `return N`.

~~~bash
run_required_task() {
  if some-command --check; then
    return 0
  else
    rc=$?
    printf 'Check thất bại: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Không coi `set -e` là giải pháp thay thế việc xác định các trạng thái hợp lệ của `grep`, `diff` hoặc CLI nghiệp vụ.

## 25. Kiểm tra pipeline làm điều kiện

Một pipeline cũng trả exit status, nhưng trong Bash **mặc định** status của toàn pipeline là status của **lệnh cuối**:

~~~bash
if bash -c 'exit 7' | cat; then
  printf 'Pipeline được coi là thành công khi cat thành công\n'
fi
~~~

Mặc dù producer trả 7, `cat` thường đọc EOF rồi trả 0.

Nếu toàn pipeline chỉ thành công khi **mọi bước thành công**, Bash có:

~~~bash
set -o pipefail
~~~

Khi bật, pipeline trả status của **lệnh ngoài cùng bên phải có mã khác 0**, hoặc 0 nếu tất cả thành công.

~~~bash
(
  set -o pipefail

  if bash -c 'exit 7' | cat; then
    printf 'Không thành công\n'
  else
    rc=$?
    printf 'Lỗi pipeline: %s\n' "$rc" >&2
  fi
)
~~~

Dùng subshell để không đổi tùy chọn của phiên Bash cha.

### `PIPESTATUS` để biết thành phần nào hỏng

~~~bash
bash -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'Mã từng bước: %s\n' "${statuses[*]}"
~~~

Dự kiến:

~~~text
Mã từng bước: 7 0
~~~

**Lưu ngay** `PIPESTATUS` sau pipeline; một lệnh sau đó có thể cập nhật mảng. `pipefail` giúp tổng hợp trạng thái, không thay thế việc phân biệt **lỗi producer** và **lỗi consumer** khi ứng dụng cần báo chi tiết.

## 26. Phân loại status của `grep` và `diff` trong `if`

Không nên dùng:

~~~bash
if grep -Fq 'READY' config.txt; then
  printf 'Ready\n'
else
  printf 'Không có READY\n'
fi
~~~

nếu bạn cần biết liệu file có **đọc được** hay không. Vì nhánh `else` có thể xảy ra do **không khớp hoặc lỗi**.

### Mẫu phân loại `grep`

~~~bash
if grep -F -- 'READY' config.txt > /dev/null; then
  printf 'Có READY\n'
else
  rc=$?
  case "$rc" in
    1)
      printf 'Không tìm thấy READY\n'
      ;;
    *)
      printf 'grep thất bại, mã %s\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

Với các bản `grep` phổ biến, status 0 là có dòng khớp, 1 là không khớp, mã lớn hơn 1 là lỗi. Nếu dùng cờ `-q`, có những chi tiết khi vừa tìm thấy mẫu vừa xảy ra lỗi đọc; hãy xem hợp đồng `grep` của hệ mục tiêu.

### Mẫu phân loại `diff`

~~~bash
if diff -q -- left.txt right.txt > /dev/null; then
  printf 'Hai tệp giống nhau\n'
else
  rc=$?
  case "$rc" in
    1)
      printf 'Hai tệp khác nhau\n'
      ;;
    *)
      printf 'diff gặp lỗi, mã %s\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

Ở nhiều triển khai, `diff` dùng 0 khi giống nhau, 1 khi khác, lớn hơn 1 khi lỗi. Đừng chỉ dùng `if diff; then ... else "files differ"` nếu cần phân biệt **file khác** với **file không tồn tại/quyền bị từ chối**.

## 27. Bash, POSIX `sh` và khả năng di động

Cả `if` và `case` cơ bản đều thuộc POSIX shell, nên có thể xuất hiện trong script `#!/bin/sh`:

~~~sh
#!/bin/sh

mode=staging

if [ "$mode" = staging ]; then
  printf 'Staging\n'
fi

case "$mode" in
  dev|staging|prod)
    printf 'Allowed\n'
    ;;
  *)
    printf 'Invalid mode\n' >&2
    exit 2
    ;;
esac
~~~

Những tính năng **không được POSIX `sh` bảo đảm**:

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `if ... then ... elif ... fi` | Có | Có |
| `case ... in ... esac` với `;;` | Có | Có |
| `test` / `[ ... ]` | Có | Có |
| `[[ ... ]]` | Có | Không |
| `[[ STRING =~ REGEX ]]` | Có | Không |
| `(( expression ))` làm một command | Có | Không được bảo đảm |
| Arithmetic expansion `$((...))` | Có | Có |
| Kết thúc case `;&`, `;;&` | Có ở Bash hiện đại | Không |
| Mảng `PIPESTATUS` | Có | Không |
| `set -o pipefail` | Có | Không được POSIX `sh` bảo đảm |
| Mảng indexed `items=(...)` | Có | Không |

Nếu cần Bash-specific:

~~~bash
#!/usr/bin/env bash
~~~

và chạy bằng Bash. Đừng gọi `sh script.sh` rồi kỳ vọng shebang sẽ bắt `sh` chuyển thành Bash. Khi script cần chạy trên Dash hoặc `/bin/sh` của môi trường khác, tránh `[[ ]]` và các mở rộng riêng của Bash.

## 28. PowerShell `if`: điều kiện là biểu thức, không tự dựa trên exit status CLI như Bash

Trong PowerShell:

~~~powershell
$mode = 'staging'

if ($mode -eq 'staging') {
    Write-Output 'Staging'
}
elseif ($mode -eq 'prod') {
    Write-Output 'Production'
}
else {
    Write-Output 'Unknown mode'
}
~~~

PowerShell dùng:

- `if (...) { ... }`
- `elseif (...) { ... }`
- `else { ... }`

So sánh `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` là toán tử của PowerShell. Trong Bash `test`, toán tử số nguyên trông giống nhau nhưng cấu trúc parsing và kiểu dữ liệu **không giống**.

### Sự khác nhau về truthiness

~~~powershell
if (0) {
    'True'
}
else {
    'False'
}
~~~

Trong PowerShell, số `0` thường được chuyển thành Boolean false. Trong Bash, `if` đánh giá **status của command** và status 0 nghĩa là true.

Không chuyển máy móc:

~~~bash
if some-command; then
  ...
fi
~~~

thành một phép kiểm tra giá trị stdout trong PowerShell. Đối với **native executable** của PowerShell, muốn xác định thành công theo mã thoát, cần kiểm tra `$LASTEXITCODE` khi phù hợp.

### Ví dụ native CLI

~~~powershell
& git --version *> $null
$rc = $LASTEXITCODE

if ($rc -eq 0) {
    Write-Output 'Git command succeeded'
}
else {
    Write-Error "Git command failed: $rc"
}
~~~

`$?` trong PowerShell là **Boolean trạng thái thành công**, không phải exit status số như `$?` trong Bash.

## 29. PowerShell `switch`: nhiều chế độ so khớp khác `case`

PowerShell có cấu trúc `switch`:

~~~powershell
$mode = 'staging'

switch ($mode) {
    'dev'     { 'Development' }
    'staging' { 'Staging' }
    'prod'    { 'Production' }
    default   { 'Unknown mode' }
}
~~~

Mặc định, `switch` trong PowerShell thường thực hiện so sánh **không phân biệt hoa thường** cho dữ liệu chuỗi theo cơ chế của PowerShell, khác với `case` Bash thông thường.

### `switch -Wildcard`

~~~powershell
$file = 'report.json'

switch -Wildcard ($file) {
    '*.json' { 'JSON'; break }
    '*.csv'  { 'CSV'; break }
    default  { 'Other' }
}
~~~

`-Wildcard` yêu cầu dùng pattern wildcard của PowerShell. Tùy ngữ cảnh, những mẫu có thể tương tự về ý tưởng `*`/`?` nhưng **không nên coi mọi chi tiết cú pháp/trường hợp escape giống Bash glob**.

### `switch -Regex`

~~~powershell
$value = '12345'

switch -Regex ($value) {
    '^[0-9]+$' { 'Digits'; break }
    default    { 'Not digits' }
}
~~~

`-Regex` dùng regex theo cơ chế .NET của PowerShell, không phải shell glob của Bash.

### `-CaseSensitive`

Khi hợp đồng đòi phân biệt chữ hoa/chữ thường, dùng tùy chọn tương ứng của PowerShell và kiểm tra mẫu thực tế:

~~~powershell
switch -CaseSensitive ('READY') {
    'ready' { 'lowercase' }
    'READY' { 'uppercase' }
}
~~~

### Một khác biệt điều khiển luồng

PowerShell `switch` có thể thực thi **nhiều nhánh khớp**, không mặc định đồng nghĩa “chạy đúng một nhánh đầu như Bash `case` với `;;`”. Nếu chỉ muốn một lựa chọn, dùng `break` thích hợp, hoặc thiết kế những mẫu không chồng lấn nhau.

**Hãy chọn theo hợp đồng:** Bash `case` dùng shell patterns; PowerShell `switch` có các chế độ literal/wildcard/regex riêng, cơ chế case sensitivity và cách lặp/so khớp riêng.

## 30. CMD `if`: cú pháp và cơ chế hoàn toàn khác

Trong Windows Command Prompt:

~~~bat
@echo off

set "MODE=staging"

if /I "%MODE%"=="staging" (
    echo Staging
) else (
    echo Other mode
)
~~~

`/I` trong CMD cho phép so sánh không phân biệt hoa/thường trong những dạng kiểm tra phù hợp. Dấu ngoặc tròn dùng để nhóm lệnh batch; chúng **không tự tạo subshell Bash**.

### Kiểm tra file

~~~bat
@echo off

if exist "C:\Work\config.ini" (
    echo Config exists.
) else (
    >&2 echo Config missing.
)
~~~

### Kiểm tra exit status

~~~bat
@echo off

where.exe git >NUL 2>&1

if errorlevel 1 (
    >&2 echo Git was not found or lookup failed.
) else (
    echo Git was found.
)
~~~

`if errorlevel N` trong `cmd.exe` kiểm tra status **lớn hơn hoặc bằng N**, không phải so sánh bằng tuyệt đối.

### Bẫy percent expansion trong khối ngoặc

~~~bat
@echo off

set "NAME=before"

(
    set "NAME=after"
    echo %NAME%
)
~~~

Trong batch, `%NAME%` có thể được mở rộng **khi toàn khối `(...)` được parse**, nên câu lệnh `echo` vẫn in giá trị cũ. Nếu cần giá trị cập nhật, phải hiểu delayed expansion `!NAME!` và tác động với dữ liệu chứa `!`.

**Không sao chép nguyên xi** `case ... esac` hoặc `[[ ... ]]` Bash vào CMD. CMD có các lệnh/tập toán tử điều kiện riêng.

## 31. Đừng dùng `case` như một cơ chế bảo mật hoặc parser tổng quát

Ví dụ:

~~~bash
case "$filename" in
  *.json)
    printf 'Sẽ thử parse như JSON\n'
    ;;
esac
~~~

Chỉ kiểm tra tên tệp. Nó **không ngăn**:

- JSON hỏng hoặc schema sai.
- Symlink trỏ ra ngoài thư mục dự kiến.
- Một file bị thay sau khi kiểm tra.
- Input chứa thông tin nhạy cảm.
- Sai quyền khi mở file.
- Chương trình parser bị lỗi.
- Đầu vào có kích thước gây quá tải bộ nhớ.

Tương tự, `case "$mode" in prod|staging) ...` giúp kiểm tra mode thuộc tập được phép, nhưng bản thân nó **không bảo đảm script chạy ở đúng máy/tài khoản/tài nguyên**.

Với automation quan trọng, kết hợp:

1. **Validation kiểu/định dạng** của biến và đối số.
2. **Kiểm tra môi trường** và quyền thực thi.
3. **Quoting đúng** đối với đường dẫn và argv.
4. **Thực thi với quyền tối thiểu**.
5. **Kiểm tra mã thoát của từng thao tác quan trọng**.
6. **Ghi log có kiểm soát**, không rò rỉ secrets.
7. **Cơ chế rollback/tệp tạm** khi có tác dụng phụ cần bảo vệ.

## 32. Bài thực hành tổng hợp: bộ lọc cấu hình theo loại tệp

Mục tiêu: nhận **một đường dẫn tệp** và một tùy chọn `--mode`, chỉ thực hiện các thao tác **đọc/kiểm tra cơ bản**, không sửa tệp đầu vào.

Script Bash minh họa:

~~~bash
#!/usr/bin/env bash
set -u

usage() {
  printf 'Usage: %s --mode dev|staging|prod FILE\n' "$0" >&2
}

fail() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 2
}

mode=''
file=''

while (( $# > 0 )); do
  case "$1" in
    --mode)
      (( $# >= 2 )) || fail 'Thiếu giá trị sau --mode'
      mode=$2
      shift 2
      ;;
    --mode=*)
      mode=${1#--mode=}
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      fail "Tùy chọn không biết: $1"
      ;;
    *)
      if [[ -n "$file" ]]; then
        fail 'Chỉ nhận một đường dẫn file'
      fi
      file=$1
      shift
      ;;
  esac
done

# Nếu có dữ liệu sau -- thì chỉ nhận đúng một đường dẫn positional.
if (( $# > 0 )); then
  if [[ -n "$file" || $# -ne 1 ]]; then
    fail 'Sai số lượng đường dẫn'
  fi
  file=$1
fi

case "$mode" in
  dev|staging|prod)
    ;;
  *)
    usage
    fail "Mode không hợp lệ: $mode"
    ;;
esac

if [[ -z "$file" ]]; then
  usage
  fail 'Thiếu đường dẫn file'
fi

if [[ ! -f "$file" ]]; then
  fail "Không phải regular file: $file"
fi

if [[ ! -r "$file" ]]; then
  fail "Không đọc được file: $file"
fi

case "$file" in
  *.json)
    file_type='json'
    ;;
  *.csv)
    file_type='csv'
    ;;
  *.txt)
    file_type='text'
    ;;
  *)
    fail "Extension chưa được hỗ trợ: $file"
    ;;
esac

printf 'mode=%s\n' "$mode"
printf 'type=%s\n' "$file_type"
printf 'input=%s\n' "$file"

# Đây mới là kiểm tra về tên, tồn tại và quyền:
# khi xử lý dữ liệu thực, gọi parser phù hợp và kiểm tra mã thoát.
~~~

Ví dụ cách gọi sau khi lưu thành `check-file.sh`:

~~~bash
bash ./check-file.sh --mode staging ./config.json
bash ./check-file.sh --mode=prod './my reports/report.csv'
bash ./check-file.sh --help
~~~

Tệp phải tồn tại để kiểm tra thành công. Các ca sai sẽ in lỗi qua stderr rồi trả mã khác 0.

### Phân tích thiết kế

1. `while` duyệt đối số; `case` phân loại từng token.
2. Nhánh `--mode` bảo đảm có thêm đối số trước khi dùng `$2`, hữu ích với `set -u`.
3. `case "$mode"` giới hạn chế độ vào **tập cho phép**.
4. `if [[ -f ... ]]` và `[[ -r ... ]]` kiểm tra tệp/khả năng đọc.
5. `case "$file"` phân loại **extension**, không tự parser nội dung.
6. Mọi biến đường dẫn được quote khi dùng làm một đối số.
7. `fail` có một hợp đồng đơn giản: thông điệp qua stderr và mã lỗi `2`.
8. Parser không dùng `eval` hoặc dựng một command string từ user input.
9. `--` kết thúc phân loại tùy chọn; những đối số sau đó được xử lý riêng.
10. Không ghi, xóa hoặc thay đổi file; rất phù hợp để thử cấu trúc điều kiện trước khi thêm tác dụng phụ.

**Giới hạn:** Đường dẫn rỗng được coi là thiếu; vì thế script không phân biệt rõ trường hợp người dùng cố ý truyền một chuỗi rỗng làm file và không truyền file, nhưng hai trường hợp đều không hợp lệ theo hợp đồng này. Nếu CLI cần hỗ trợ nhiều file hoặc các đường dẫn bắt đầu bằng dấu trừ, parser cần mở rộng và có bài thử riêng.

## 33. Quy trình kiểm tra điều kiện và case khi kết quả sai

Khi Bash chọn sai nhánh, hãy kiểm tra:

1. **Shell nào đang chạy?** Bash, Dash/POSIX `sh`, PowerShell hay CMD?
2. **Điều kiện là command hay biểu thức?** `if` dựa trên exit status, không dựa trên text stdout.
3. **Mã thoát thật là gì?** Lưu `$?` ngay sau lệnh nếu cần, hoặc đặt lệnh trong `if` để phân nhánh trực tiếp.
4. **Có bị che lỗi bởi pipeline không?** Xem `pipefail` hoặc `PIPESTATUS` khi dùng Bash.
5. **Có dữ liệu unset/rỗng không?** Kiểm tra `${VAR+x}`, `${VAR-}` và số tham số `$#`.
6. **Quoting đúng chưa?** Đặc biệt với `[ ... ]` và đường dẫn chứa khoảng trắng.
7. **So sánh số hay chuỗi?** `[ "$x" -gt 3 ]` khác `[ "$x" = 3 ]`.
8. **Pattern hay regex?** `case` dùng shell pattern; `=~` của Bash dùng regex.
9. **Có mẫu `*` đặt quá sớm không?** Nhánh đầu khớp có thể che nhánh sau.
10. **Có dùng `;&`/`;;&` không?** Những kết thúc đó có thể chạy nhiều nhánh ngoài ý muốn.
11. **Bash đang bật tùy chọn so khớp nào?** `nocasematch` và locale có thể ảnh hưởng.
12. **Lệnh thực tế có thất bại không?** Kiểm tra kết quả thao tác thay vì chỉ test trước bằng `-f`/`-r`.
13. **Có dùng script trong `if` dưới `set -e` không?** Hiểu ngoại lệ của errexit trong hàm và compound command.
14. **Có in secrets trong trace không?** Chỉ dùng debug với dữ liệu phù hợp.

### Lệnh kiểm tra cú pháp và trace

~~~bash
bash -n ./check-file.sh
~~~

`bash -n` kiểm tra cú pháp mà không chạy phần lớn lệnh trong script. Nó không xác thực logic, dữ liệu hoặc chương trình bên ngoài.

~~~bash
bash -x ./check-file.sh --mode staging ./config.json
~~~

`bash -x` in dấu vết mở rộng lệnh, hữu ích khi chẩn đoán nhánh. Nhưng nó có thể lộ giá trị biến và đối số nhạy cảm trên stderr. Không bật xtrace bừa bãi trong CI chứa token hoặc mật khẩu.

## 34. Lỗi phổ biến và cách khắc phục

| Biểu hiện | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `if printf false` vẫn chạy `then` | `printf` trả 0 dù in chữ `false` | Kiểm tra status hoặc biểu thức phù hợp |
| `[... ]` bị báo “command not found” | Thiếu dấu cách tách `[`, `]` | Viết `[ "$x" = foo ]` |
| `[ "$n" > 2 ]` tạo file ngoài ý muốn | `>` bị shell hiểu là redirection | Dùng `-gt` hoặc `(( ... ))` |
| `[ $name = foo ]` sai với tên chứa khoảng trắng | Unquoted variable bị split/glob | Quote `"$name"` |
| `[[ "$file" == "*.json" ]]` không khớp report.json | Pattern được quote thành literal | Dùng `[[ "$file" == *.json ]]` |
| `case` mẫu `[0-9]*` chấp nhận `1abc` | Chỉ ký tự đầu buộc là digit | Loại `''|*[!0-9]*` trước |
| `case` luôn vào nhánh mặc định | `*` được đặt ở đầu | Đặt `*` cuối |
| `case` chạy thêm thân nhánh không khớp | Dùng `;&` | Dùng `;;` nếu muốn dừng |
| `case` tiếp tục xét nhiều mẫu | Dùng `;;&` | Dùng `;;` hoặc viết điều kiện rõ |
| Script trả 0 dù nhánh trước thất bại | Compound command lấy status của lệnh cuối | Kiểm tra từng bước hoặc `return N` |
| `if grep; then ... else ...` báo “không có kết quả” khi file bị lỗi | Không phân loại grep exit code | Dùng `case "$rc"` trong nhánh else |
| `if ! cmd; then rc=$?` nhận 0 | Dấu `!` đảo status | Dùng `if cmd; then ... else rc=$? ... fi` |
| `set -e` không dừng trong hàm gọi từ `if` | Quy tắc ngoại lệ của errexit | Kiểm tra status tường minh trong hàm |
| Script chạy bằng `sh` báo lỗi `[[` | `[[ ]]` là Bash-specific | Chạy Bash hoặc dùng POSIX `[ ]` |
| PowerShell `switch` chạy nhiều nhánh | Ngữ nghĩa switch không hoàn toàn giống Bash case | Dùng `break`/mẫu loại trừ |
| CMD `if` in giá trị cũ trong khối | Percent expansion trước khi chạy block | Hiểu delayed expansion |
| File tên `config.json` nhưng parser báo lỗi | Extension không bảo đảm nội dung JSON | Dùng parser dữ liệu thực và xử lý lỗi |

## 35. Bài tập thực hành có đáp án

### Bài 1 — Exit status hay text?

~~~bash
if printf 'false\n'; then
  printf 'THEN\n'
else
  printf 'ELSE\n'
fi
~~~

**Câu hỏi:** Nhánh nào chạy?

**Đáp án:** `THEN`, vì `printf` thành công nên trả status 0. Chữ `false` nó in ra không phải điều kiện Boolean của `if`.

### Bài 2 — Kiểm tra chuỗi rỗng

Viết điều kiện Bash/POSIX chỉ cho phép tiếp tục khi `NAME` khác rỗng, kể cả khi chưa được gán.

**Đáp án:**

~~~bash
if [ -n "${NAME-}" ]; then
  printf 'NAME có nội dung\n'
else
  printf 'NAME unset hoặc rỗng\n'
fi
~~~

`${NAME-}` tránh đọc trực tiếp biến unset dưới `set -u`.

### Bài 3 — Số nguyên trong khoảng

**Yêu cầu:** Kiểm tra `attempt=3` trong khoảng từ 1 đến 5 bằng `test`.

**Đáp án:**

~~~bash
attempt=3

if [ "$attempt" -ge 1 ] && [ "$attempt" -le 5 ]; then
  printf 'OK\n'
fi
~~~

Dữ liệu đầu vào động phải được kiểm tra định dạng số trước phép so sánh.

### Bài 4 — So sánh số học với 0

~~~bash
if (( 0 )); then
  printf 'A\n'
else
  printf 'B\n'
fi
~~~

**Đáp án:** `B`. Biểu thức số học ra giá trị 0, nên `(( ... ))` trả status 1 và nhánh `else` chạy.

### Bài 5 — Chọn định dạng với `case`

**Yêu cầu:** Nếu tên file kết thúc bằng `.json` hoặc `.jsonl`, in `JSON family`; còn lại in `OTHER`.

**Đáp án:**

~~~bash
case "$file" in
  *.json|*.jsonl)
    printf 'JSON family\n'
    ;;
  *)
    printf 'OTHER\n'
    ;;
esac
~~~

Dấu `|` giữa hai mẫu không phải pipeline.

### Bài 6 — Nhánh đầu tiên quyết định

~~~bash
file='backup.tar.gz'

case "$file" in
  *.gz)     printf 'GZIP\n' ;;
  *.tar.gz) printf 'TAR-GZIP\n' ;;
  *)        printf 'OTHER\n' ;;
esac
~~~

**Đáp án:** `GZIP` vì `*.gz` khớp trước. Muốn phân loại đặc biệt `.tar.gz`, đặt `*.tar.gz` trước `*.gz`.

### Bài 7 — Glob không phải regex

Vì sao `[0-9]*` khớp với `1abc`? Viết mẫu kiểm tra toàn chữ số.

**Đáp án:** `[0-9]` chỉ buộc ký tự đầu là số, còn `*` khớp phần còn lại bất kỳ. Dùng:

~~~bash
case "$value" in
  ''|*[!0-9]*) printf 'INVALID\n' ;;
  *)           printf 'DIGITS\n' ;;
esac
~~~

Sau đó vẫn cần kiểm tra giới hạn số.

### Bài 8 — `;&` khác `;;&`

~~~bash
value='alpha'

case "$value" in
  a*) printf 'A\n' ;&
  z*) printf 'Z\n' ;;
esac
~~~

**Đáp án:** In cả `A` và `Z` vì `;&` chạy tiếp phần thân nhánh kế tiếp **không cần so pattern**. Nếu thay bằng `;;&`, Bash sẽ kiểm tra `z*`, không khớp nên không in `Z`.

### Bài 9 — `if` không có else

~~~bash
if false; then
  printf 'NEVER\n'
fi
printf '%s\n' "$?"
~~~

**Đáp án:** Bash/POSIX shell thường in `0`, vì **không có nhánh nào chạy** và status của toàn `if` là 0. Đừng nhầm với status 1 của `false` đã dùng làm điều kiện.

### Bài 10 — Phân loại grep status

Một script cần coi “không khớp” là bình thường, nhưng lỗi đọc file phải làm script thất bại.

**Đáp án:**

~~~bash
if grep -F -- 'READY' input.txt > /dev/null; then
  printf 'FOUND\n'
else
  rc=$?
  case "$rc" in
    1) printf 'NOT FOUND\n' ;;
    *) printf 'grep ERROR: %s\n' "$rc" >&2; exit "$rc" ;;
  esac
fi
~~~

### Bài 11 — Quoting trong `[[ ]]`

~~~bash
filename='report.json'

if [[ "$filename" == "*.json" ]]; then
  printf 'MATCH\n'
fi
~~~

**Đáp án:** Không in `MATCH` vì `"*.json"` là mẫu literal có dấu sao. Đổi RHS thành `*.json` không quote nếu muốn so khớp phần mở rộng.

### Bài 12 — PowerShell `if`

Viết PowerShell tương đương việc kiểm tra một đường dẫn là file và in `Exists`.

**Đáp án:**

~~~powershell
$path = '.\config.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'Exists'
}
~~~

PowerShell dùng biểu thức/cmdlet trong dấu ngoặc tròn và khối `{ ... }`, không dùng `then`/`fi`.

### Bài 13 — PowerShell wildcard switch

**Yêu cầu:** Chọn nhánh cho `file='report.csv'` bằng wildcard trong PowerShell.

**Đáp án:**

~~~powershell
$file = 'report.csv'

switch -Wildcard ($file) {
    '*.json' { 'JSON'; break }
    '*.csv'  { 'CSV'; break }
    default  { 'OTHER' }
}
~~~

`-Wildcard` chọn chế độ wildcard, còn `break` giúp dừng sau nhánh tương ứng nếu chỉ muốn một kết quả.

### Bài 14 — CMD kiểm tra exit status

**Yêu cầu:** Nếu `where.exe git` không tìm thấy executable, báo lỗi từ batch.

**Đáp án:**

~~~bat
@echo off
where.exe git >NUL 2>&1

if errorlevel 1 (
    >&2 echo Git missing.
    exit /b 2
)

echo Git available.
exit /b 0
~~~

`if errorlevel 1` kiểm tra mã lớn hơn hoặc bằng 1 theo ngữ nghĩa CMD.

### Bài 15 — Hai điều kiện độc lập

**Câu hỏi:** Bạn cần file tồn tại **và** mode hợp lệ. Dùng `if` và `case` kết hợp thế nào?

**Đáp án:**

~~~bash
mode='staging'
file='./config.json'

if [[ ! -f "$file" ]]; then
  printf 'Missing file\n' >&2
  exit 2
fi

case "$mode" in
  dev|staging|prod) ;;
  *) printf 'Invalid mode\n' >&2; exit 2 ;;
esac

printf 'Basic validation passed\n'
~~~

`if` kiểm tra filesystem, `case` chọn tập mode. Đó là phân công rõ ràng giữa hai cấu trúc.

## 36. Checklist trước khi dùng trong automation

- [ ] Tôi đã xác định điều kiện cần kiểm tra là **exit status**, **giá trị số**, **chuỗi**, **tệp**, hay **mẫu**.
- [ ] Tôi biết quy ước của shell: **status 0 là thành công**.
- [ ] Tôi dùng đúng cú pháp `if / then / elif / else / fi` và dấu ngăn cách trước `then`.
- [ ] Tôi quote giá trị trong `[ ... ]` và đường dẫn động.
- [ ] Tôi không dùng `>` như phép so sánh số bên trong `[ ... ]`.
- [ ] Tôi phân biệt POSIX `[ ... ]` với Bash `[[ ... ]]` và `(( ... ))`.
- [ ] Tôi không nhầm glob `*` với regex `.*`, hoặc `[0-9]*` với “chỉ gồm chữ số”.
- [ ] Tôi sắp xếp các nhánh `case` cụ thể trước và `*` mặc định cuối.
- [ ] Tôi kiểm tra có vô tình dùng `;&`/`;;&` khiến nhiều nhánh chạy không.
- [ ] Tôi chỉ dùng pattern động khi hợp đồng cho phép **mẫu** thay vì string literal.
- [ ] Tôi đã kiểm tra dữ liệu rỗng, unset và giá trị không thuộc tập cho phép.
- [ ] Tôi giữ nguyên ranh giới đối số qua `"$@"`, không dựng lệnh bằng `eval`.
- [ ] Tôi xử lý riêng “không khớp” với lỗi kỹ thuật của `grep`/`diff` nếu cần.
- [ ] Tôi hiểu `set -e` không thay thế kiểm tra lỗi bên trong `if`/hàm.
- [ ] Tôi bật và hiểu `pipefail` khi điều kiện phụ thuộc nhiều bước pipeline.
- [ ] Tôi không dùng extension file làm bằng chứng nội dung file hợp lệ.
- [ ] Tôi đã xác định script cần Bash hay chỉ POSIX `sh`.
- [ ] Tôi không sao chép ngữ nghĩa `case` Bash sang PowerShell `switch` hoặc CMD `if`.
- [ ] Tôi dùng dữ liệu thử có các ca **đúng, sai, rỗng, mơ hồ, lỗi filesystem và lỗi command**.
- [ ] Tôi tránh in dữ liệu nhạy cảm vào log hoặc xtrace khi debug.

## 37. Ghi nhớ

**`if` trong Bash chọn nhánh theo exit status** của lệnh/biểu thức điều kiện: **0 nghĩa là true/thành công**, khác 0 nghĩa là false theo hợp đồng command. `test`/`[ ... ]` phù hợp với nhiều script POSIX; Bash bổ sung `[[ ... ]]` cho so sánh chuỗi, glob/regex và `(( ... ))` cho phép toán số học. Chọn đúng công cụ điều kiện, quote dữ liệu và kiểm tra mã thoát thực tế thay vì suy luận từ nội dung stdout.

**`case` chọn nhánh theo shell pattern**, rất phù hợp với mode, action, tên tệp và parser tham số. `*`, `?`, `[...]` là các ký hiệu glob cơ bản, **không phải regex**. Với `;;`, nhánh khớp đầu tiên sẽ được thực thi rồi dừng; `;&` và `;;&` là mở rộng Bash có thể tiếp tục sang những nhánh khác theo hai cách khác nhau. Hãy đặt mẫu cụ thể trước, mẫu mặc định cuối, và xác thực nội dung/kiểu dữ liệu nếu công việc yêu cầu.

Trong **PowerShell**, `if (...) { ... }` và `switch` có ngữ nghĩa kiểu dữ liệu, phân biệt hoa/thường và chế độ wildcard/regex riêng. Trong **CMD**, `if` và `errorlevel` dùng cú pháp batch khác Bash. Đối với tự động hóa đáng tin cậy, quan trọng nhất là **biết chính xác điều kiện đang đánh giá điều gì, bảo toàn dữ liệu đầu vào, xử lý lỗi rõ ràng và kiểm tra các nhánh bằng ví dụ nhỏ**.
