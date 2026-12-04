# Kiểm tra biến chưa gán và giới hạn tùy chọn nghiêm ngặt

Trong Bash, một lỗi rất khó phát hiện là viết sai tên biến rồi truyền **giá trị rỗng** cho chương trình khác:

~~~bash
report_dir='/srv/reports'
printf 'Đích: <%s>\n' "$reprot_dir"
~~~

Ở chế độ mặc định, nếu `reprot_dir` chưa từng được gán, Bash có thể in `Đích: <>` và tiếp tục. Một lệnh sao chép, ghi log hoặc xóa file nhận đường dẫn rỗng có thể thất bại ở bước sau — hoặc hành xử khác hoàn toàn với ý định ban đầu.

Bạn có thể yêu cầu Bash phát hiện nhiều lần đọc biến chưa gán bằng:

~~~bash
set -u
~~~

Tuy nhiên, `set -u` **không kiểm tra mọi loại dữ liệu sai**; nó không xem chuỗi rỗng là chưa gán, không xác thực kiểu/đường dẫn và không tự ngăn mọi lỗi ở chương trình ngoài. Tương tự, công thức thường gặp `set -euo pipefail` giúp phát hiện **một số** lỗi sớm hơn, nhưng không phải một “chế độ nghiêm ngặt” bảo đảm mọi thao tác thành công.

Bài học thuộc chương **Mã thoát và lỗi** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung kết nối cú pháp biến, biến môi trường, quoting, pipeline, mã thoát, Bash script và sự khác biệt với PowerShell để thiết kế quy trình tự động hóa **an toàn, dễ dự đoán và có thể kiểm tra**.

> **Lưu ý thực hành:** Các ví dụ có `set -u` và `set -e` đôi khi chủ động gây lỗi để minh họa. Hãy chạy chúng trong **một tiến trình Bash con** hoặc một script thử nghiệm, không bật các tùy chọn ấy bừa bãi trong terminal đang làm việc. Bài không yêu cầu chạy lệnh phá hủy hay sửa cấu hình máy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ba trạng thái **chưa gán (unset)**, **đã gán nhưng rỗng (set-empty)** và **đã gán giá trị khác rỗng**.
- Sử dụng `set -u` / `set -o nounset` để phát hiện nhiều lần đọc biến không tồn tại.
- Dùng đúng `${VAR-}`, `${VAR:-fallback}`, `${VAR?message}`, `${VAR:?message}` và kiểm tra sự tồn tại biến.
- Thiết kế giá trị bắt buộc, tùy chọn và mặc định theo **hợp đồng cấu hình** thay vì tự đoán nghĩa của chuỗi rỗng.
- Hiểu tác động của `set -e` / `errexit`, `set -o pipefail` và các ngữ cảnh ngoại lệ `if`, `&&`, `||`, `!`.
- Nhận ra lỗi bị che trong **pipeline**, **command substitution**, **hàm** và **process substitution**.
- Quản lý exit status bằng `$?`, `PIPESTATUS`, `if`/`case` và `trap` khi cần.
- Biết khi nào `set -x`, `IFS` hoặc tùy chọn Bash khác là công cụ hỗ trợ, chứ không phải bộ bảo đảm an toàn.
- Phân biệt cách Bash xử lý lỗi với PowerShell `Set-StrictMode`, `$ErrorActionPreference` và `$LASTEXITCODE`.
- Viết một script thực tế kiểm tra đầu vào, không che lỗi và không để dữ liệu động trở thành mã shell.

## 2. Ba trạng thái của một biến Bash

Một biến có thể **không tồn tại**, **tồn tại nhưng mang chuỗi rỗng**, hoặc **mang giá trị có nội dung**.

~~~bash
unset MODE
MODE=''
MODE='production'
~~~

Đây là ba thời điểm khác nhau. Để kiểm tra mà không làm script dừng trong chế độ nounset, dùng một tiến trình Bash con:

~~~bash
bash -c '
  set -u

  unset MODE
  printf "Unset: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"

  MODE=""
  printf "Empty: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"

  MODE="production"
  printf "Value: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"
'
~~~

Đầu ra:

~~~text
Unset: assigned=<>, value=<>
Empty: assigned=<x>, value=<>
Value: assigned=<x>, value=<production>
~~~

Giải thích:

- `${MODE+x}` trả chuỗi `x` khi `MODE` **đã được gán**, kể cả khi giá trị rỗng; trả rỗng khi unset.
- `${MODE-}` lấy giá trị `MODE` nếu có, và trả chuỗi rỗng khi unset.
- Cả hai biểu thức an toàn để dùng trong nhiều tình huống có `set -u`.

**Lưu ý:** Có giá trị rỗng không nhất thiết là lỗi. Với một cấu hình như `LOG_PREFIX=''`, chuỗi rỗng có thể có nghĩa “không dùng tiền tố log”. Với `DATABASE_URL` bắt buộc, rỗng thường lại là lỗi. Quy tắc phải đến từ **hợp đồng ứng dụng**.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Đọc cấu hình NAME"] --> B{"NAME đã được gán?"}
    B -->|Chưa| C["Unset"]
    B -->|Rồi| D{"Giá trị có rỗng?"}
    D -->|Có| E["Set-empty"]
    D -->|Không| F["Set-nonempty"]
    C --> G["Chọn fallback / báo lỗi theo hợp đồng"]
    E --> H["Cho phép rỗng hoặc báo lỗi?"]
    F --> I["Kiểm tra định dạng / đường dẫn / quyền"]
~~~

## 3. `set -u` / `nounset` thực sự làm gì?

Trong Bash, bạn có thể bật tùy chọn `nounset` bằng:

~~~bash
set -u
# Tương đương:
set -o nounset
~~~

Khi bật, nhiều phép **parameter expansion** đọc một biến hoặc tham số chưa gán sẽ bị coi là lỗi thay vì âm thầm trở thành chuỗi rỗng. Ví dụ cô lập:

~~~bash
bash -c '
  set -u
  unset REPORT_DIR
  printf "%s\n" "$REPORT_DIR"
'
~~~

Thông thường Bash báo lỗi dạng:

~~~text
bash: line ...: REPORT_DIR: unbound variable
~~~

Tiến trình Bash con kết thúc với trạng thái thất bại khi chạy non-interactive. Thông báo, số dòng và mã cụ thể có thể khác theo phiên bản và ngữ cảnh.

### Vì sao không bật trực tiếp trong terminal đang mở?

`set -u` thay đổi **tùy chọn của shell hiện tại**. Nếu sau đó bạn gõ một lệnh có biến unset, Bash tương tác có thể báo lỗi hoặc hành xử không như script non-interactive; việc bật/tắt tùy chọn có thể còn ảnh hưởng các lệnh sau.

Để thử an toàn:

~~~bash
(
  set -u
  value='ok'
  printf 'Trong subshell: %s\n' "$value"
)
~~~

Ngoặc tròn tạo **subshell environment**; thay đổi tùy chọn trong đó không được giữ lại ở shell cha. Tuy nhiên nếu cần minh họa lỗi nghiêm trọng, dùng `bash -c '...'` rõ ràng hơn vì không làm cả đoạn thử của shell cha bị thoát do cách xử lý lỗi.

### `set +u` là gì?

~~~bash
set +u
~~~

là cú pháp **tắt** nounset. Dấu `+` đứng ở vị trí này có nghĩa ngược với dấu `-` của lệnh `set`, không phải toán tử số học.

Đừng tự ý bật rồi tắt tùy chọn trong một thư viện script được `source` vào shell đang dùng nếu không có giao ước về trạng thái trước/sau. Phương án cô lập:

~~~bash
(
  set -u
  # Các lệnh chỉ cần strict nounset trong khối này.
  printf '%s\n' "${NAME-default}"
)
~~~

## 4. `unset` không phải chuỗi rỗng

So sánh hai đoạn:

~~~bash
bash -c '
  set -u
  MODE=""
  printf "<%s>\n" "$MODE"
'
~~~

và:

~~~bash
bash -c '
  set -u
  unset MODE
  printf "<%s>\n" "$MODE"
'
~~~

Đoạn đầu in `<>` và thành công vì `MODE` **đã được gán**. Đoạn sau bị nounset báo lỗi vì `MODE` **không được gán**.

| Trạng thái `MODE` | `"$MODE"` khi có `set -u` | `"${MODE-}"` | `"${MODE:-default}"` |
| --- | --- | --- | --- |
| Unset | Báo lỗi | Chuỗi rỗng | `default` |
| Set thành `''` | Chuỗi rỗng | Chuỗi rỗng | `default` |
| Set thành `'x'` | `x` | `x` | `x` |

Do đó **`set -u` không tự phát hiện cấu hình rỗng**. Nếu ứng dụng không cho phép rỗng, cần dùng kiểm tra riêng.

### Không nhầm với biến môi trường

Một biến Bash có thể tồn tại **chỉ trong shell**, hoặc được đánh dấu `export` để đưa vào môi trường của tiến trình con:

~~~bash
APP_MODE='staging'
export APP_MODE
~~~

`set -u` kiểm tra việc đọc **tham số trong Bash hiện tại**, không chứng minh rằng biến đã được export, không kiểm tra tiến trình con có nhận đúng cấu hình, và không đảm bảo môi trường ngoài chứa giá trị hợp lệ.

Ví dụ:

~~~bash
bash -c '
  set -u
  CONFIG_VALUE="inside-shell"
  printf "Current shell: %s\n" "$CONFIG_VALUE"
  bash -c '\''printf "New child: <%s>\n" "${CONFIG_VALUE-}"'\''
'
~~~

Trong tình huống thông thường, shell con mới không thấy `CONFIG_VALUE` nếu shell cha chưa export nó. **Subshell `( ... )`** và **Bash mới qua `bash -c`** không có cùng hợp đồng kế thừa biến nội bộ.

## 5. Bảng toán tử parameter expansion khi có nounset

Thay vì tắt `set -u` vì một biến tùy chọn, hãy dùng cú pháp phù hợp.

| Biểu thức Bash | Khi unset | Khi set-empty | Tác dụng thêm |
| --- | --- | --- | --- |
| `${x-DEFAULT}` | Dùng `DEFAULT` | Giữ rỗng | Không gán vào `x` |
| `${x:-DEFAULT}` | Dùng `DEFAULT` | Dùng `DEFAULT` | Không gán vào `x` |
| `${x=DEFAULT}` | Gán `DEFAULT` vào `x` | Giữ rỗng | Có thể sửa biến |
| `${x:=DEFAULT}` | Gán `DEFAULT` vào `x` | Gán `DEFAULT` vào `x` | Có thể sửa biến |
| `${x?MESSAGE}` | Báo lỗi | Giữ rỗng | Biến bắt buộc phải **đã gán** |
| `${x:?MESSAGE}` | Báo lỗi | Báo lỗi | Biến bắt buộc phải **khác rỗng** |
| `${x+WORD}` | Trả rỗng | Dùng `WORD` | Kiểm tra có gán hay chưa |
| `${x:+WORD}` | Trả rỗng | Trả rỗng | Kiểm tra có gán **và** khác rỗng |

Dấu hai chấm `:` ở nhóm toán tử này là khác biệt quan trọng: nó khiến phép kiểm tra xét cả trạng thái **unset hoặc null (chuỗi rỗng)**, không chỉ unset.

### Ví dụ: log prefix cho phép rỗng

~~~bash
bash -c '
  set -u

  unset LOG_PREFIX
  printf "Unset -> <%s>\n" "${LOG_PREFIX-app}"

  LOG_PREFIX=""
  printf "Empty -> <%s>\n" "${LOG_PREFIX-app}"
  printf "Empty with colon -> <%s>\n" "${LOG_PREFIX:-app}"
'
~~~

Kết quả:

~~~text
Unset -> <app>
Empty -> <>
Empty with colon -> <app>
~~~

Nếu rỗng có ý nghĩa đặc biệt, dùng `-` thay vì `:-`.

### Cẩn thận với toán tử có phép gán `:=`

~~~bash
: "${CACHE_DIR:=$HOME/.cache/my-app}"
~~~

Nó có thể **thay đổi biến `CACHE_DIR`** trong shell đang chạy. Điều này có thể đúng ý định khi thiết lập default, nhưng khác với:

~~~bash
cache_dir="${CACHE_DIR:-$HOME/.cache/my-app}"
~~~

Cách thứ hai đặt giá trị vào **biến mới `cache_dir`**, không bắt buộc sửa `CACHE_DIR`. Trong script có khả năng được `source` hoặc trong hàm được gọi nhiều lần, hãy chọn có chủ đích.

## 6. Biến bắt buộc: `?` và `:?`

Với biến thực sự bắt buộc, cách rõ nghĩa là:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT phải được đặt và không rỗng}"
~~~

Ở đây `:` là builtin không làm gì; **parameter expansion** `${...:?}` kiểm tra giá trị trước khi thực thi phần thân lệnh. Nếu biến unset hoặc rỗng, Bash báo lỗi.

Trong script non-interactive, một lỗi ở dạng expansion này thường khiến shell dừng ngay. Trong shell tương tác hoặc những ngữ cảnh đặc biệt, cách xử lý có thể khác; không dựa vào nó như **một cơ chế quản lý lỗi/rollback tổng quát**.

So sánh:

~~~bash
: "${PROJECT_ROOT?PROJECT_ROOT chưa được gán}"
~~~

Biểu thức chỉ báo lỗi khi unset, **cho phép giá trị rỗng**.

### Mục tiêu cấu hình phải tường minh

| Yêu cầu nghiệp vụ | Biểu thức gợi ý |
| --- | --- |
| Bắt buộc đã gán, chấp nhận rỗng | `${VAR?message}` |
| Bắt buộc khác rỗng | `${VAR:?message}` |
| Optional; thiếu thì dùng rỗng | `${VAR-}` |
| Optional; thiếu thì dùng default | `${VAR-default}` |
| Optional; thiếu **hoặc rỗng** thì dùng default | `${VAR:-default}` |

**Lưu ý bảo mật:** Không đưa giá trị của token, mật khẩu hay secret trực tiếp vào `message` lỗi. Thông báo nên nói **tên trường và yêu cầu hợp lệ**, không tiết lộ dữ liệu nhạy cảm.

## 7. Kiểm tra “đã gán” riêng với “khác rỗng”

Bash có hai nhu cầu kiểm tra khác nhau:

~~~bash
bash -c '
  set -u

  unset NAME
  if [[ -v NAME ]]; then
    printf "NAME đã gán\n"
  else
    printf "NAME chưa gán\n"
  fi

  NAME=""
  if [[ -v NAME ]]; then
    printf "NAME đã gán, có thể rỗng\n"
  fi

  if [[ -n "$NAME" ]]; then
    printf "NAME khác rỗng\n"
  else
    printf "NAME rỗng\n"
  fi
'
~~~

`[[ -v NAME ]]` là phép kiểm tra sự tồn tại của biến trong những bản Bash hỗ trợ; `[[ -n "$NAME" ]]` kiểm tra chuỗi có nội dung sau khi mở rộng.

Nếu muốn viết phần kiểm tra có thể dùng cho POSIX `sh`, một phương án dựa trên parameter expansion:

~~~sh
if [ "${NAME+x}" = x ]; then
  printf 'NAME đã được gán\n'
fi
~~~

Kiểm tra **khác rỗng** mà an toàn dưới nounset:

~~~bash
if [[ -n "${NAME-}" ]]; then
  printf 'NAME có nội dung\n'
fi
~~~

**Giới hạn:** Kiểm tra sự tồn tại **không đảm bảo định dạng hợp lệ**. Ví dụ `PORT='abc'` đã gán và khác rỗng nhưng không phải một cổng TCP hợp lệ.

## 8. Tham số vị trí `$1` và `$@` khi script thiếu đối số

Với `set -u`, đọc một tham số vị trí chưa được truyền có thể báo lỗi:

~~~bash
bash -c '
  set -u
  printf "%s\n" "$1"
'
~~~

Khi gọi mà không có tham số thứ nhất, đoạn trên không thể dựa vào `$1` như chuỗi rỗng.

### Dùng `$#` để kiểm tra số đối số

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 2 )); then
  printf 'Cách dùng: %s INPUT OUTPUT\n' "$0" >&2
  exit 2
fi

input=$1
output=$2
~~~

Trong ví dụ, sau khi `$#` được xác nhận bằng 2, `$1` và `$2` tồn tại. Nhưng một đối số có thể là **chuỗi rỗng**; nếu rỗng không hợp lệ, cần kiểm tra tiếp:

~~~bash
if [[ -z "$input" || -z "$output" ]]; then
  printf 'INPUT và OUTPUT phải khác rỗng\n' >&2
  exit 2
fi
~~~

### Dùng fallback trực tiếp

~~~bash
first="${1-default}"
second="${2:-default}"
~~~

`${1-default}` chỉ dùng fallback nếu tham số thứ nhất không được đặt; `${2:-default}` dùng fallback nếu vắng mặt **hoặc rỗng**.

### `"$@"` không giống `"$*"`

Trong script wrapper:

~~~bash
#!/usr/bin/env bash
set -u

printf 'Số đối số: %s\n' "$#"

for arg in "$@"; do
  printf 'arg=<%s>\n' "$arg"
done
~~~

`"$@"` bảo toàn **từng đối số riêng**, kể cả đối số rỗng; `"$*"` trong nháy kép ghép nhiều đối số thành một chuỗi theo quy tắc Bash.

Các trường hợp mảng rỗng và xử lý `"$@"` dưới `nounset` có một số khác biệt phiên bản Bash cũ; với script phải hỗ trợ Bash rất cũ, cần thử trực tiếp các trường hợp biên. Đừng dùng `"$*"` chỉ để “né lỗi” mà làm mất ranh giới argv.

## 9. Mảng Bash và những góc cạnh của `nounset`

Bash có indexed array và associative array. Ví dụ:

~~~bash
#!/usr/bin/env bash
set -u

files=('one.txt' 'two words.txt')

printf 'Số phần tử: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

Một **mảng rỗng** không giống một **mảng chưa khai báo**, và cách Bash áp dụng nounset lên những phép mở rộng mảng trong các phiên bản cũ có khác biệt lịch sử. Với code hỗ trợ nhiều bản Bash, cần thử trường hợp mảng rỗng, phần tử chưa gán và chỉ số không tồn tại.

### Một phần tử không tồn tại

~~~bash
bash -c '
  set -u
  items=(alpha beta)

  printf "first=%s\n" "${items[0]}"
  printf "third fallback=%s\n" "${items[2]-missing}"
'
~~~

Ở đây phần tử thứ ba chưa được gán; dùng `-missing` cho phép lấy fallback ở ngữ cảnh cần thiết.

**Không dựa vào nounset để kiểm tra chỉ số hợp lệ**, chẳng hạn một index từ người dùng có thể là số âm hoặc biểu thức index theo ngữ pháp Bash, với hành vi khác nhau theo loại mảng/phiên bản. Nếu đầu vào là dữ liệu không tin cậy, kiểm tra index rõ ràng và không dùng `eval`.

## 10. `set -euo pipefail` bao gồm những gì?

Một dòng quen thuộc:

~~~bash
set -euo pipefail
~~~

Trong Bash, đây là cách bật ba thiết lập:

~~~bash
set -e
set -u
set -o pipefail
~~~

Bảng:

| Tùy chọn | Mục đích gần đúng | Điều **không** bảo đảm |
| --- | --- | --- |
| `-e` / `errexit` | Dừng script trong **một số ngữ cảnh** khi lệnh/pipeline thất bại | Không phát hiện mọi lỗi; có nhiều ngữ cảnh bị loại trừ |
| `-u` / `nounset` | Báo lỗi khi mở rộng nhiều biến unset | Không báo lỗi vì chuỗi rỗng, định dạng sai hoặc secret thiếu quyền |
| `-o pipefail` | Tổng hợp mã thoát pipeline dựa trên thành phần thất bại | Không kiểm tra mọi tiến trình nền/process substitution |
| `-x` / `xtrace`, nếu bật thêm | In trace lệnh để gỡ lỗi | Không làm lệnh an toàn hơn; có nguy cơ lộ secrets |

**“Strict mode” không phải một chế độ đặc tả duy nhất của Bash.** Đây là **tập những tùy chọn** do tác giả script chọn, với hành vi và giới hạn riêng.

### Đặt ở đầu script hay dùng có chọn lọc?

Với script Bash thuần túy, `set -euo pipefail` có thể là mặc định hữu ích **nếu người viết hiểu các ngoại lệ** và đã thiết kế rõ status của những lệnh như `grep` hoặc `diff`.

Trong shell tương tác, một thư viện được `source` hoặc mã dùng nhiều command substitution, tự bật những tùy chọn này có thể đổi hành vi của caller và gây lỗi khó nhận diện. Khi đó nên:

- Dùng một **script riêng** được chạy bằng `bash script.sh`.
- Dùng **subshell `( ... )`** để giới hạn phạm vi tùy chọn.
- Hoặc kiểm tra lỗi **tường minh** tại những điểm bắt buộc.

Không copy mẫu `set -euo pipefail` rồi mặc định pipeline đã an toàn mà chưa xác định luồng dữ liệu và exit status từng bước.

## 11. `set -e` / `errexit` không có nghĩa “mọi lỗi đều dừng”

Trong một script Bash non-interactive, `set -e` thường khiến shell thoát khi một simple command thất bại trong **ngữ cảnh mà errexit có hiệu lực**.

Minh họa cô lập:

~~~bash
if bash -c '
  set -e
  printf "before\n"
  false
  printf "after\n"
'; then
  printf 'Child succeeded\n'
else
  printf 'Child failed\n'
fi
~~~

Trong trường hợp thông thường, `after` không được in và Bash con trả trạng thái thất bại.

Nhưng **errexit có những ngữ cảnh bị bỏ qua theo ngữ pháp shell**. Vì vậy “bật `-e`” không có nghĩa các câu lệnh `false` sau đây đều làm shell dừng.

### Những ngữ cảnh quan trọng

- Lệnh dùng làm **điều kiện** của `if`, `while` hoặc `until`.
- Phần tử trong danh sách `&&` hoặc `||` mà trạng thái đang được dùng để quyết định nhánh, trừ những vị trí mà errexit có thể áp dụng.
- Trạng thái được **đảo bằng `!`**.
- Các phần tử của **pipeline** không quyết định trực tiếp trạng thái cuối theo quy tắc đang dùng.
- **Hàm hoặc compound command** được gọi trong một ngữ cảnh Bash đang bỏ qua errexit.

Chi tiết chính xác có thể tinh vi khi kết hợp subshell, command substitution, POSIX mode và tùy chọn `inherit_errexit`. Thay vì cố thuộc mọi trường hợp rồi suy đoán, hãy viết nhánh xử lý lỗi tường minh ở các bước quan trọng.

## 12. Vì sao `if` không bị `set -e` cắt ngang?

Trong Bash:

~~~bash
#!/usr/bin/env bash
set -e

if grep -Fq 'READY' ./status.txt; then
  printf 'Sẵn sàng\n'
else
  printf 'Không có READY hoặc không đọc được file\n' >&2
fi
~~~

`grep` có thể trả khác 0 trong điều kiện `if`, nhưng mục tiêu của `if` là **kiểm tra trạng thái** để chọn nhánh, nên `errexit` không tự thoát shell tại chỗ đó.

Đây là hành vi hữu ích, không phải lỗ hổng của `set -e`. Tuy nhiên, ví dụ gộp **không khớp** và **lỗi đọc file** trong một nhánh. Nếu hai trường hợp có ý nghĩa khác nhau, cần phân loại mã thoát.

### Phân loại `grep` đúng cách

~~~bash
if grep -Fq -- 'READY' ./status.txt; then
  printf 'Có READY\n'
else
  rc=$?
  case $rc in
    1)
      printf 'Không tìm thấy READY\n'
      ;;
    *)
      printf 'Lỗi khi đọc/tìm trong file (mã %s)\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

Với nhiều triển khai `grep`, mã `0` nghĩa là có kết quả, `1` nghĩa là không khớp, mã lớn hơn nghĩa là lỗi. Để xử lý hệ thống quan trọng, đọc hợp đồng exit status của đúng công cụ/phiên bản, vì cờ `-q` có những tình huống chẩn đoán đặc biệt.

**Bài học:** “Lệnh trả khác 0” không luôn là lỗi hệ thống. Nó có thể là **một kết quả hợp lệ của phép kiểm tra**.

## 13. `&&` và `||` không thay thế phân loại lỗi

Các toán tử điều kiện:

~~~bash
step1 && step2
step1 || fallback
~~~

được Bash dùng để quyết định lệnh nào cần chạy. Chúng cũng tác động tới điều kiện áp dụng `errexit`.

Ví dụ dễ che lỗi:

~~~bash
important_check || true
~~~

Ngay cả khi `important_check` thất bại, `true` trả `0`; cả danh sách có thể được xem là thành công.

Cách đó **chỉ đúng** nếu hợp đồng cho phép mọi loại thất bại của `important_check` và bạn **chủ động muốn bỏ qua chúng**. Trong công việc có yêu cầu chính xác, nên dùng:

~~~bash
if important_check; then
  printf 'Check passed\n'
else
  rc=$?
  printf 'Check failed with %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Đừng dùng `|| true` theo thói quen chỉ để khiến script “đi tiếp”.

### Bẫy khi lấy `$?` sau dấu `!`

~~~bash
if ! important_check; then
  rc=$?
  printf 'status=%s\n' "$rc"
fi
~~~

Trong nhánh `then`, `$?` ở ví dụ này là trạng thái **sau khi bị đảo bởi `!`**, có thể là `0`; nó **không phải mã lỗi gốc** của `important_check`.

Nếu cần mã gốc, dùng:

~~~bash
if important_check; then
  printf 'Check passed\n'
else
  rc=$?
  printf 'Original status=%s\n' "$rc" >&2
fi
~~~

Đây là lỗi hay gặp ngay cả trong script đã bật `set -euo pipefail`.

## 14. Hàm trong `if` có thể khiến `-e` bị bỏ qua trong cả thân hàm

Xét một hàm cố tình có lệnh sai ở giữa:

~~~bash
bash -c '
  set -e

  my_task() {
    false
    printf "still-running\n"
  }

  if my_task; then
    printf "task-reported-success\n"
  fi
'
~~~

Trong ngữ cảnh này, Bash có thể **bỏ qua errexit đối với các lệnh bên trong hàm** vì **lời gọi hàm đang ở vị trí điều kiện của `if`**. `false` không buộc dừng; lệnh `printf` chạy tiếp và trả `0`; hàm có thể bị xem là thành công.

Đây là một trong những lý do quan trọng nhất để không thiết kế hàm dựa trên giả định “`set -e` sẽ luôn dừng ngay sau lệnh hỏng”.

### Viết hàm với kiểm tra tường minh

~~~bash
my_task() {
  if ! command -v git >/dev/null 2>&1; then
    printf 'Không tìm thấy Git\n' >&2
    return 127
  fi

  if git status --short; then
    return 0
  else
    rc=$?
    printf 'Git status thất bại: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Hàm này cố tình phân loại từng bước thiết yếu. Khi được gọi trong `if my_task; then ...`, nó vẫn trả kết quả đúng vì **không phụ thuộc ngầm** vào `errexit`.

**Lưu ý:** `return` chỉ hợp lệ trong hàm hoặc script được source ở ngữ cảnh cho phép; ở đầu script chạy trực tiếp, dùng `exit` để kết thúc tiến trình script.

## 15. Pipeline: vì sao `pipefail` quan trọng?

Theo mặc định, mã thoát của pipeline Bash thường là **mã của lệnh cuối**:

~~~bash
bash -c 'exit 7' | cat
rc=$?
printf 'pipeline rc=%s\n' "$rc"
~~~

`cat` đọc EOF rồi thường trả `0`, nên `rc` có thể là `0` mặc dù lệnh đầu trả `7`.

Khi bật:

~~~bash
set -o pipefail
~~~

Bash chọn **mã khác 0 của lệnh ngoài cùng bên phải bị lỗi** trong pipeline; nếu tất cả trả 0, pipeline trả 0.

~~~bash
(
  set -o pipefail
  bash -c 'exit 7' | cat
  rc=$?
  printf 'pipeline rc=%s\n' "$rc"
)
~~~

Trong ví dụ này, mã pipeline là `7`. Dùng subshell để không đổi tùy chọn của terminal cha.

### `pipefail` cũng có ngoại lệ nghiệp vụ

~~~bash
printf '%s\n' alpha beta | grep -F gamma | wc -l
~~~

`wc -l` thường in `0`, nhưng `grep` trả `1` vì **không tìm thấy dòng khớp**. Khi bật pipefail, pipeline có thể trả `1` dù “không tìm thấy” là một kết quả hợp lệ của ứng dụng.

Đừng đổi mọi “không khớp” thành lỗi nghiêm trọng. Phải thiết kế hợp đồng: **không có kết quả là thất bại hay là kết quả rỗng hợp lệ?**

## 16. `PIPESTATUS`: thấy mã thoát từng thành phần

Bash có mảng đặc biệt `PIPESTATUS` chứa exit status của các lệnh trong pipeline foreground vừa chạy, theo thứ tự trái sang phải.

~~~bash
bash -c 'exit 7' | cat
codes=("${PIPESTATUS[@]}")

printf 'Số phần tử: %s\n' "${#codes[@]}"
printf 'Các trạng thái: %s\n' "${codes[*]}"
~~~

Đầu ra dự kiến:

~~~text
Số phần tử: 2
Các trạng thái: 7 0
~~~

**Phải lưu ngay sau pipeline.** Ngay cả một phép gán, một `printf` hay một lệnh đơn khác có thể cập nhật `PIPESTATUS`.

Đúng:

~~~bash
producer | consumer
codes=("${PIPESTATUS[@]}")
~~~

Dễ sai:

~~~bash
producer | consumer
printf 'Tôi sắp xem trạng thái\n'
printf '%s\n' "${PIPESTATUS[*]}"
~~~

Vì dòng `printf` đầu đã là một lệnh mới, mảng trạng thái ở dòng cuối có thể không còn nói về pipeline cần xem.

### `pipefail` không lấy được mọi mã riêng

`pipefail` chỉ điều chỉnh **mã tổng hợp** của pipeline. Khi cần phân biệt producer thất bại với consumer thất bại, hoặc cần báo lỗi từng bước, `PIPESTATUS` hay việc chạy các bước tách riêng với mã trả rõ ràng sẽ phù hợp hơn.

## 17. `head`, SIGPIPE và trạng thái thất bại có chủ đích

Một consumer có thể ngừng đọc sớm:

~~~bash
seq 1 100000 | head -n 3
~~~

`head` thường chỉ cần ba dòng rồi đóng pipe. Khi producer tiếp tục ghi vào đầu đọc đã đóng, nó có thể gặp **SIGPIPE** hoặc lỗi broken pipe.

Khi có `pipefail`, pipeline có thể trả khác 0 vì producer bị kết thúc bởi SIGPIPE, dù consumer đã nhận đủ dữ liệu theo yêu cầu.

**Điều này có phải lỗi?** Phụ thuộc hợp đồng:

- Nếu mục tiêu là **lấy đúng vài dòng đầu**, việc consumer đóng sớm có thể bình thường.
- Nếu producer còn phải ghi dữ liệu bắt buộc hoặc thực hiện tác dụng phụ, đóng sớm có thể khiến công việc chưa hoàn tất.
- Nếu bạn muốn kiểm tra tất cả producer hoàn thành không lỗi, cần chọn pipeline khác hoặc tránh consumer dừng sớm.

Một số hệ thống Bash mã hóa việc chết do tín hiệu thành trạng thái `128 + signal number`; với SIGPIPE thường thấy `141`. Không gắn cứng con số ấy vào mọi hệ điều hành hay công cụ.

**Bài học:** `pipefail` làm lộ trạng thái, nhưng không tự phân biệt “lỗi thực sự” với “ngừng sớm có chủ đích”.

## 18. Command substitution có thể che lỗi

Command substitution đưa stdout của một lệnh vào chuỗi:

~~~bash
result=$(some-command)
~~~

Trong Bash, kết quả cuối cùng của một phép gán **chỉ có command substitution** có thể mang exit status của substitution. Nhưng một vài mẫu khác có thể che nó.

### Bẫy `local` với command substitution

~~~bash
demo() {
  local value=$(false)
  printf 'status sau local: %s\n' "$?"
}

demo
~~~

Bash thực thi builtin `local` và trạng thái mà bạn đọc sau dòng đó thường là **trạng thái của `local`**, không phải trạng thái thất bại của `false`.

Viết rõ thành hai bước:

~~~bash
demo() {
  local value

  if value=$(some-command); then
    printf 'Nhận được: <%s>\n' "$value"
  else
    rc=$?
    printf 'Lấy dữ liệu thất bại: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Cách này vừa giữ thông tin trạng thái, vừa tránh việc khai báo biến che lỗi.

### Errexit trong command substitution

Trong Bash thông thường, `-e` có thể bị **xóa trong môi trường thực thi command substitution**; cách xử lý chịu ảnh hưởng của POSIX mode và tùy chọn `inherit_errexit` trên những bản Bash hỗ trợ.

Ví dụ khái niệm:

~~~bash
output=$(false; printf 'continued\n')
~~~

Trong một số cấu hình, `printf` vẫn chạy, khiến substitution trả `0` mặc dù `false` thất bại. Không dựa vào tính kế thừa `errexit` nếu cần báo lỗi chắc chắn: **kiểm tra từng bước** hoặc dùng điều kiện tường minh trong chính command substitution.

### Newline cuối output bị loại

`$(...)` còn loại những ký tự newline **ở cuối stdout** theo quy tắc command substitution, nên nó không bảo toàn mọi dữ liệu byte như một pipe. Đừng dùng command substitution để giữ nguyên file nhị phân hoặc chuỗi có byte NUL; hãy chọn tệp hoặc giao thức dữ liệu phù hợp.

## 19. Process substitution và job nền nằm ngoài phép tổng hợp `pipefail`

Bash cho phép:

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
~~~

Hai `sort` chạy trong process substitution. Trạng thái `$?` sau lệnh thường phản ánh **`diff`**, không tự chứa mọi exit status từ hai `sort`. `pipefail` áp dụng cho pipeline Bash, **không biến mọi process substitution thành thành viên có mã thoát tổng hợp**.

Nếu `left.txt` không tồn tại, `sort` có thể báo lỗi nhưng `diff` vẫn thực hiện so sánh với luồng trống. Vì vậy kết quả cuối có thể gây hiểu nhầm.

### Khi bắt buộc xác nhận tất cả bước đều thành công

Một phương án dễ kiểm tra là:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

if ! LC_ALL=C sort left.txt > "$tmpdir/left.sorted"; then
  printf 'Không tạo được left.sorted\n' >&2
  exit 2
fi

if ! LC_ALL=C sort right.txt > "$tmpdir/right.sorted"; then
  printf 'Không tạo được right.sorted\n' >&2
  exit 2
fi

if diff -u "$tmpdir/left.sorted" "$tmpdir/right.sorted"; then
  printf 'Hai tệp giống nhau\n'
else
  rc=$?
  if (( rc == 1 )); then
    printf 'Hai tệp khác nhau\n'
    exit 1
  fi
  printf 'Lỗi diff: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Tệp tạm có chi phí I/O, nhưng cho phép **kiểm tra mã thoát từng bước**, lưu dữ liệu trung gian và xác định vòng đời. Dùng mẫu `rm -rf` **chỉ khi đường dẫn `tmpdir` do chính chương trình tạo ra và đã được xác thực**; không áp dụng lên đường dẫn tùy ý. Không chạy script này nếu tệp `left.txt`/`right.txt` chưa được chuẩn bị trong thư mục thực hành riêng.

### Background job cần `wait`

~~~bash
(
  sleep 1
  exit 7
) &
pid=$!

if wait "$pid"; then
  printf 'Job hoàn thành tốt\n'
else
  rc=$?
  printf 'Job thất bại: %s\n' "$rc" >&2
fi
~~~

Job chạy nền có trạng thái riêng; nếu bạn không `wait` hoặc không quản lý job, shell cha có thể tiếp tục và báo thành công trước khi biết job thất bại.

## 20. `IFS`, splitting và quoting không được “chữa” bằng strict options

Một số hướng dẫn gợi ý cấu hình:

~~~bash
IFS=$'\n\t'
~~~

để tránh tách từ tại dấu cách. Nhưng đổi `IFS` **không thay thế quoting đúng** và có thể làm các đoạn đọc dữ liệu hay xử lý tham số khác hoạt động bất ngờ.

Ví dụ:

~~~bash
path='/tmp/my reports/log.txt'

# Đúng:
printf '<%s>\n' "$path"

# Dễ sai:
printf '<%s>\n' $path
~~~

Khi `$path` không được quote, word splitting và pathname expansion có thể xảy ra. `set -u` chỉ giúp phát hiện biến unset; nó **không tự chèn dấu nháy**.

### Đọc từng dòng an toàn

~~~bash
while IFS= read -r line; do
  printf 'Dòng: <%s>\n' "$line"
done < input.txt
~~~

- `IFS=` tạm dùng IFS rỗng cho lệnh `read` để không cắt mất khoảng trắng đầu/cuối.
- `read -r` tránh diễn giải backslash như ký tự escape của input.
- `"$line"` giữ dữ liệu thành một đối số khi in.

Nếu dòng cuối không kết thúc bằng newline và ứng dụng muốn xử lý cả dòng ấy:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Dòng: <%s>\n' "$line"
done < input.txt
~~~

Bash `read` có thể trả khác 0 khi gặp EOF dù đã đọc nội dung dòng cuối. Biểu thức thứ hai xử lý trường hợp có nội dung chưa kết thúc bằng newline. Chọn cách đọc dựa trên định dạng dữ liệu thực tế.

### Tên file không nhất thiết phân tách bằng newline

Tên file Unix có thể chứa newline. Với Bash và `find` hỗ trợ `-print0`:

~~~bash
while IFS= read -r -d '' file; do
  printf 'File: %q\n' "$file"
done < <(find . -type f -print0)
~~~

Đây là ví dụ về dữ liệu phân tách bằng byte NUL. Tuy nhiên **mã thoát của `find` trong process substitution không tự truyền về vòng lặp**, nên nếu lỗi của producer quan trọng, cần cơ chế kiểm tra khác.

## 21. `set -x` và `trap`: hỗ trợ debug, không phải phép bảo đảm

### `set -x` / `xtrace`

~~~bash
set -x
~~~

yêu cầu Bash in các lệnh sau khi mở rộng (theo quy tắc tracing), thường qua stderr. Nó hữu ích để xem flow, nhưng **có thể làm lộ token, mật khẩu, đường dẫn nhạy cảm và nội dung biến** trong log.

Không bật xtrace mặc định trong job production chứa secrets. Nếu cần log lỗi, ưu tiên **thông điệp có chọn lọc** và trạng thái trả về, không in nguyên command line khi nó chứa thông tin bí mật.

### Trap `ERR`

Bash hỗ trợ:

~~~bash
trap 'printf "Một lệnh báo trạng thái thất bại\n" >&2' ERR
~~~

Nhưng `ERR` trap có những **điều kiện bị bỏ qua gần giống với `errexit`**, không tự kích hoạt cho mọi lỗi, và việc kế thừa trap vào hàm, command substitution, subshell có những quy tắc riêng (chẳng hạn `errtrace`).

Không dùng `trap ERR` như cách thay thế việc kiểm tra kết quả của từng thao tác bắt buộc.

### Trap `EXIT` và dọn tài nguyên

~~~bash
#!/usr/bin/env bash
set -euo pipefail

workdir=$(mktemp -d) || exit 1

cleanup() {
  rm -rf -- "$workdir"
}
trap cleanup EXIT

printf 'Thư mục thử: %s\n' "$workdir"
~~~

Khi script kết thúc bình thường hoặc qua một số đường lỗi, handler `EXIT` giúp dọn thư mục tạm. Nó **không thể đảm bảo chạy** khi tiến trình bị `SIGKILL`, mất điện hoặc hệ điều hành sập. Trong code thật, đường dẫn cần được tạo an toàn và không bị thay đổi ngoài ý muốn; không chạy lệnh xóa đệ quy trên đầu vào không tin cậy.

Nếu muốn giữ nguyên exit status gốc khi xử lý log/dọn dẹp, có thể thu `$?` ngay đầu handler rồi kiểm soát status cuối theo yêu cầu. Bản thân lệnh cleanup cũng có thể thất bại; đó là một lỗi cần quyết định cách báo và xử lý.

## 22. Kiểm tra exit status tường minh vẫn là nền tảng

Trong Bash, `$?` là exit status của **lệnh hoặc pipeline vừa hoàn thành** theo ngữ cảnh. Vì vậy:

~~~bash
some-command
status=$?
printf 'status=%s\n' "$status"
~~~

đúng hơn là:

~~~bash
some-command
printf 'đã chạy\n'
status=$?
~~~

Trong phiên bản thứ hai, `$?` thường là trạng thái của `printf`, không còn là trạng thái của `some-command`.

### Mẫu không phụ thuộc vào `-e`

~~~bash
if some-command --check; then
  printf 'Check thành công\n'
else
  rc=$?
  printf 'Check thất bại, mã %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Mẫu này kiểm tra trạng thái đúng nơi, dù `-e` bật hay tắt. Khi đặt trong hàm, dùng `return "$rc"` thay cho `exit "$rc"` nếu muốn caller quyết định có thoát script hay không.

### Trạng thái khác 0 không luôn có nghĩa “lỗi kỹ thuật”

Một số công cụ dùng mã thoát cho **kết quả nghiệp vụ**:

| Lệnh / phép kiểm tra | Mã thường gặp | Ý nghĩa |
| --- | --- | --- |
| `true` | `0` | Thành công |
| `false` | `1` | Thất bại có chủ đích |
| `grep -F pattern file` | `0` | Có kết quả |
| `grep -F pattern file` | `1` | Không khớp, có thể hợp lệ |
| `diff file1 file2` | `0` | Nội dung giống nhau |
| `diff file1 file2` | `1` | Nội dung khác nhau, có thể là kết quả mong đợi |
| `command -v name` | `0` nếu tìm được | Có lệnh theo cơ chế tìm lệnh |
| `command -v name` | Khác 0 nếu không tìm được | Điều kiện “chưa cài lệnh” |

Chính sách ứng dụng cần nói rõ **mã nào được chấp nhận**, mã nào cần retry, và mã nào cần dừng pipeline.

## 23. Trường hợp `nounset` không giải quyết được

Ngay cả khi không có biến unset, script vẫn có thể sai:

### A. Đường dẫn không tồn tại

~~~bash
input_file='/tmp/this-file-may-not-exist.txt'
~~~

Biến đã gán, `set -u` không báo lỗi. Cần kiểm tra file và xử lý trường hợp lỗi:

~~~bash
if [[ ! -f "$input_file" ]]; then
  printf 'Không có file: %s\n' "$input_file" >&2
  exit 2
fi
~~~

### B. Dữ liệu có kiểu hoặc định dạng sai

~~~bash
port='abc'
~~~

Biến đã gán và khác rỗng nhưng không phải số cổng. Cần kiểm tra định dạng, miền giá trị và hợp đồng ứng dụng.

Ví dụ kiểm tra số nguyên không âm trước khi tính:

~~~bash
if [[ ! $port =~ ^[0-9]+$ ]]; then
  printf 'PORT phải là số nguyên không âm\n' >&2
  exit 2
fi
~~~

Kiểm tra regex này chỉ là **bước đầu**; khi dùng làm số cổng thật, còn cần kiểm tra giới hạn `1..65535` hoặc phạm vi được quy định. Không dùng phép tính Bash với giá trị tùy ý khi chưa hiểu cú pháp số và giới hạn.

### C. Biến có khoảng trắng hoặc wildcard

~~~bash
folder='/tmp/my reports'
~~~

Giá trị hợp lệ nhưng dùng `$folder` không quote có thể làm Bash tách thành nhiều đối số hoặc globbing. `set -u` không ngăn điều đó.

### D. Biến không được export cho tiến trình con

~~~bash
MODE='staging'
~~~

Biến hợp lệ trong shell hiện tại nhưng chương trình ngoài cần environment có thể không nhận được nó. Dùng `export MODE` khi hợp đồng chương trình yêu cầu, đồng thời không xuất secrets tùy tiện.

### E. Lệnh tác động nhầm nơi

~~~bash
cd /tmp
~~~

Lệnh thành công nhưng có thể là sai thư mục nghiệp vụ. `-e` và `-u` không kiểm tra **ý định người vận hành**. Cần xác thực đầu vào/đường dẫn và thao tác có điều kiện rõ ràng.

## 24. Mẫu script kiểm tra biến bắt buộc và xử lý lỗi

Giả sử có một script đọc tệp log và tạo bản tóm tắt. Hợp đồng:

- `INPUT_LOG` (biến môi trường) **bắt buộc khác rỗng**.
- `OUTPUT_DIR` **bắt buộc khác rỗng**, phải là thư mục có sẵn.
- `SEARCH_TEXT` optional: khi unset thì dùng `ERROR`, còn chuỗi rỗng có nghĩa “không lọc” (ví dụ chỉ để kiểm tra cấu hình).
- Không tự ghi đè file nguồn, không trộn chẩn đoán vào stdout dữ liệu.
- Khi kết quả tìm kiếm không khớp, không coi đó là lỗi hệ thống.

Script minh họa:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${INPUT_LOG:?INPUT_LOG phải được đặt và khác rỗng}"
: "${OUTPUT_DIR:?OUTPUT_DIR phải được đặt và khác rỗng}"

search_text="${SEARCH_TEXT-ERROR}"

if [[ ! -f "$INPUT_LOG" ]]; then
  printf 'Không tìm thấy tệp input: %s\n' "$INPUT_LOG" >&2
  exit 2
fi

if [[ ! -d "$OUTPUT_DIR" ]]; then
  printf 'Không tìm thấy thư mục output: %s\n' "$OUTPUT_DIR" >&2
  exit 2
fi

output_file="$OUTPUT_DIR/summary.txt"

if [[ "$INPUT_LOG" == "$output_file" ]]; then
  printf 'Input và output không được cùng đường dẫn\n' >&2
  exit 2
fi

tmp=$(mktemp "$OUTPUT_DIR/.summary.XXXXXXXX") || exit 1
trap 'rm -f -- "$tmp"' EXIT

if [[ -z "$search_text" ]]; then
  # SEARCH_TEXT rỗng là chế độ không lọc.
  if ! cp -- "$INPUT_LOG" "$tmp"; then
    printf 'Không sao chép được tệp input\n' >&2
    exit 3
  fi
else
  if grep -F -- "$search_text" "$INPUT_LOG" > "$tmp"; then
    :
  else
    rc=$?
    case $rc in
      1) : ;;  # Không khớp là output rỗng hợp lệ.
      *)
        printf 'Lỗi grep khi đọc input: %s\n' "$rc" >&2
        exit "$rc"
        ;;
    esac
  fi
fi

# Đổi tên từ tệp tạm trong cùng thư mục output.
if ! mv -- "$tmp" "$output_file"; then
  printf 'Không lưu được báo cáo\n' >&2
  exit 4
fi

printf 'Đã tạo báo cáo: %s\n' "$output_file" >&2
~~~

### Những điểm script này cố ý làm rõ

1. **`set -u`** bắt lỗi biến chưa gán trong nhiều phép mở rộng.
2. **`${...:?}`** thêm yêu cầu **khác rỗng** cho biến bắt buộc.
3. **`${SEARCH_TEXT-ERROR}`** phân biệt unset với set-empty theo hợp đồng.
4. **`[[ -f ]]` và `[[ -d ]]`** kiểm tra sự tồn tại và loại đường dẫn ở mức cơ bản.
5. **`grep` mã 1** được xử lý như “không có kết quả” thay vì thất bại hệ thống.
6. **`if ...; then ... else ...`** kiểm tra mã thoát các bước có ý nghĩa nghiệp vụ.
7. Dùng tệp tạm đặt trong **cùng thư mục output** giảm nguy cơ phải copy xuyên filesystem trước khi đổi tên.
8. `trap` đảm nhận cleanup khi script rời khỏi phạm vi; stderr giữ thông báo.
9. Script cố ý dùng các công cụ thông dụng trên Unix-like như `mktemp`, `grep`, `cp` và `mv`; đây là ví dụ Bash, không phải script Windows native.

**Giới hạn:** Kiểm tra `"$INPUT_LOG" == "$output_file"` chỉ phát hiện đường dẫn bằng nhau về mặt chuỗi, **không phát hiện mọi trường hợp symlink/hard link/canonical path trùng nhau**. `mv` có thể thất bại, quyền/metadata tệp có thể đổi, và atomic rename còn phụ thuộc filesystem và tình trạng đích. Với dữ liệu quan trọng hoặc secrets, cần thêm kiểm tra pathname, chính sách quyền/backup và bảo vệ cạnh tranh.

## 25. Tính portable với POSIX `sh`

Các shell khác nhau không hỗ trợ đầy đủ tùy chọn Bash:

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `set -u` | Có | Có |
| `${VAR-}`, `${VAR:-x}`, `${VAR:?msg}` | Có | Có cho parameter expansion thông dụng |
| `set -e` | Có | Có, nhưng có những ngữ cảnh/hành vi cần thận trọng |
| `set -o pipefail` | Có | Không được bảo đảm |
| `[[ -v NAME ]]` | Có ở Bash phù hợp | Không |
| `[[ ... ]]` | Có | Không |
| Mảng `PIPESTATUS` | Có | Không |
| Bash array `("a" "b")` | Có | Không |
| `shopt -s inherit_errexit` | Có ở bản Bash hỗ trợ | Không |
| `trap ... ERR` | Có trong Bash | Không được POSIX bảo đảm |

Nếu script dùng tính năng Bash, hãy khai báo:

~~~bash
#!/usr/bin/env bash
~~~

và chạy bằng Bash. Nếu bạn gọi:

~~~bash
sh script.sh
~~~

thì chính `sh` diễn giải script; **shebang không khiến `sh` đổi thành Bash**.

### Cách viết kiểm tra biến unset có tính portable

~~~sh
: "${INPUT:?INPUT bắt buộc và không được rỗng}"
output="${OUTPUT-default.txt}"
~~~

Dạng parameter expansion này phổ biến trong POSIX `sh`. Tuy nhiên, khối điều kiện, lệnh ngoài, pipeline và cách tổ chức lỗi cần được kiểm tra theo đúng shell mục tiêu; đừng mang cả `set -euo pipefail` sang Dash rồi giả định hoạt động.

## 26. PowerShell: `Set-StrictMode` có mục tiêu tương tự nhưng khác quy tắc

Trong PowerShell:

~~~powershell
Set-StrictMode -Version 3.0
~~~

kích hoạt **một tập kiểm tra nghiêm ngặt của PowerShell**, bao gồm các lỗi khi truy cập biến chưa được khởi tạo và một số thao tác không hợp lệ khác theo phiên bản strict mode.

Ví dụ cô lập trong child scope:

~~~powershell
& {
    Set-StrictMode -Version 3.0

    $configured = 'staging'
    Write-Output $configured

    # Truy cập biến chưa được đặt có thể gây lỗi:
    # Write-Output $missingVariable
}
~~~

`& { ... }` thường tạo **child scope PowerShell trong cùng tiến trình**, giúp hạn chế việc thay đổi `Set-StrictMode` ở current scope của caller. Nhưng **child scope không phải child process**: thay đổi `$env:NAME` hoặc một trạng thái dùng chung ở tiến trình vẫn có thể có tác động bên ngoài script block.

### Vì sao không chỉ dùng `-Version Latest` ở mọi nơi?

~~~powershell
Set-StrictMode -Version Latest
~~~

`Latest` nghĩa là bộ hành vi strict mode mới nhất được **phiên PowerShell đang chạy** hỗ trợ. Khi nâng cấp PowerShell, tập kiểm tra có thể thay đổi, khiến một script trước đây chạy được bắt đầu phát hiện lỗi mới.

Với automation cần hành vi ổn định qua môi trường, việc chọn một **phiên bản strict mode xác định** và kiểm tra thử trên các phiên PowerShell mục tiêu thường dễ kiểm soát hơn; nếu dùng `Latest`, hãy xem đó là quyết định có chủ đích và có kiểm thử.

### Tương đương không hoàn toàn

| Vấn đề | Bash | PowerShell |
| --- | --- | --- |
| Đọc biến chưa gán | `set -u` có thể báo `unbound variable` | `Set-StrictMode` có thể báo lỗi biến chưa khởi tạo |
| Kiểm tra rỗng | `${VAR:?message}`, `[[ -n ... ]]` | `[string]::IsNullOrEmpty(...)` hoặc validation phù hợp |
| Bật kiểm tra | `set -u` trong shell | `Set-StrictMode -Version ...` trong scope |
| Truy cập biến môi trường | `$NAME` nếu được truyền/đặt | `$env:NAME` |
| Mã thoát native | `$?` ngay sau lệnh | `$LASTEXITCODE` |
| Dừng khi cmdlet báo lỗi | `set -e` không trực tiếp tương đương | `$ErrorActionPreference` hoặc `-ErrorAction Stop` cho lỗi thích hợp |
| Tổng hợp trạng thái pipeline | `pipefail` trong Bash | Quy tắc lỗi và pipeline riêng của PowerShell |

Không dịch máy móc `set -euo pipefail` thành một dòng duy nhất của PowerShell. Hai shell có **mô hình lỗi và pipeline khác nhau**.

## 27. PowerShell: lỗi cmdlet và mã thoát native là hai việc khác

PowerShell có thể phát các lỗi **terminating** hoặc **non-terminating** từ cmdlet/script. `$ErrorActionPreference` và `-ErrorAction` ảnh hưởng cách xử lý nhiều lỗi không kết thúc của lệnh PowerShell.

~~~powershell
try {
    Get-Item -LiteralPath './missing-file' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Error "Không đọc được file: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` giúp biến nhiều lỗi non-terminating của cmdlet thành terminating error để `catch` xử lý. Nó **không** đồng nghĩa với `set -e` ở mọi ngữ cảnh.

### Native executable cần kiểm tra `$LASTEXITCODE`

~~~powershell
& git --version *> $null

$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Git thất bại, exit code $rc"
}
~~~

Với native command trong PowerShell:

- `$?` là trạng thái thành công dạng **Boolean**.
- `$LASTEXITCODE` là exit code **số** của native executable gần nhất trong ngữ cảnh có cập nhật nó.
- Cơ chế chuyển native exit code thành lỗi PowerShell có các thay đổi và tùy chọn theo phiên bản, ví dụ ở PowerShell hiện đại; không giả định mọi bản PowerShell tự ném exception cho mã khác 0.
- `*> $null` chỉ chuyển hướng output, không khiến lệnh thất bại thành công.

**Tương tự Bash:** dù đã bật strict mode, bạn vẫn phải kiểm tra **hợp đồng thất bại của chương trình ngoài** và không nhầm im lặng với thành công.

## 28. Windows Command Prompt: thiếu biến và mã lỗi

Trong `cmd.exe`, biến môi trường dùng cú pháp `%NAME%`. Một biến không có có thể được mở rộng thành chuỗi rỗng trong nhiều ngữ cảnh, tương tự một số lỗi mặc định của Bash nếu thiếu kiểm tra.

Trong batch:

~~~bat
@echo off

if not defined APP_ROOT (
    >&2 echo APP_ROOT is required.
    exit /b 2
)

echo APP_ROOT=%APP_ROOT%
~~~

`if defined NAME` / `if not defined NAME` giúp kiểm tra biến môi trường theo quy tắc của Command Prompt. `cmd.exe` không có một bản sao trực tiếp của `set -u` và không dùng cú pháp `${NAME:?message}` của Bash.

### Lưu ý parse trong khối ngoặc

`%VAR%` trong một batch block `(...)` có thể được mở rộng **khi toàn khối được parse**, trước khi một lệnh `set` bên trong cập nhật biến. Đây là nguyên nhân khiến kiểm tra/gán có thể thấy giá trị cũ.

Nếu phải dùng delayed expansion `!VAR!`, hãy hiểu rủi ro khi dữ liệu thật có dấu `!`. Không nên đưa một script Bash sang batch chỉ bằng cách thay `$NAME` thành `%NAME%`.

### Exit status trong cmd.exe

`if errorlevel N` kiểm tra điều kiện theo quy tắc **mã lỗi lớn hơn hoặc bằng N**, không phải so sánh bằng đúng `N`. Với CLI có những mã trả khác nhau, kiểm tra hợp đồng cụ thể thay vì coi mọi mã khác 0 đều giống nhau.

## 29. Những hiểu lầm thường gặp

| Nhận định / triệu chứng | Lý do | Cách hiểu đúng |
| --- | --- | --- |
| “`set -u` sẽ chặn chuỗi rỗng.” | Nounset chỉ xử lý nhiều lần đọc biến **chưa gán** | Dùng `${VAR:?}` hoặc kiểm tra rỗng theo schema |
| “`set -e` dừng khi bất kỳ lệnh nào lỗi.” | Errexit có các ngoại lệ theo ngữ cảnh shell | Kiểm tra tường minh các bước quan trọng |
| “`pipefail` bắt mọi lỗi từ mọi tiến trình.” | Nó chỉ tổng hợp trạng thái của thành phần pipeline | Process substitution, background job cần giám sát riêng |
| “`|| true` là cách xử lý lỗi an toàn.” | Nó che mọi mã thất bại của lệnh trước | Phân loại mã và quyết định điều kiện được phép |
| “`if ! cmd; then rc=$?` lấy mã gốc.” | Dấu `!` đã đảo trạng thái | Dùng `if cmd; then ... else rc=$? ...` |
| “`local x=$(cmd)` truyền đúng exit code của cmd.” | Builtin `local` có thể che trạng thái command substitution | Khai báo và gán ở hai câu lệnh |
| “Có `set -u` thì PATH và file đều hợp lệ.” | Nounset không kiểm tra filesystem hoặc cấu hình nghiệp vụ | Kiểm tra đường dẫn, quyền, định dạng |
| “`set -x` là tăng an toàn.” | Xtrace có thể in secrets vào stderr | Chỉ bật trace có kiểm soát |
| “`PIPESTATUS` lúc nào cũng còn nguyên.” | Mỗi lệnh sau có thể cập nhật nó | Sao chép ngay sau pipeline |
| “Không có output nghĩa là thành công.” | Output có thể đã redirect hoặc bị ẩn | Kiểm tra exit status và log |
| “PowerShell StrictMode giống Bash nounset hoàn toàn.” | Mô hình scope, binder, đối tượng và lỗi khác nhau | Dùng `Set-StrictMode` và error handling theo PowerShell |
| “`set -euo pipefail` chạy mọi nơi.” | `pipefail` và nhiều cú pháp khác không thuộc POSIX `sh` | Chọn đúng interpreter |

## 30. Bài tập thực hành có đáp án

### Bài 1 — Unset hay empty?

Cho:

~~~bash
unset NAME
printf '<%s>\n' "${NAME-}"

NAME=''
printf '<%s>\n' "${NAME-}"
~~~

**Câu hỏi:** Hai lần in có phân biệt được unset và empty không?

**Đáp án:** Không. Cả hai đều in `<>`. Dùng `${NAME+x}` hoặc `[[ -v NAME ]]` trong Bash để kiểm tra biến có được gán hay không.

### Bài 2 — Chọn default đúng

Cấu hình `PREFIX`: unset thì dùng `app`; chuỗi rỗng có nghĩa không có tiền tố.

**Đáp án:**

~~~bash
prefix="${PREFIX-app}"
~~~

Không dùng `${PREFIX:-app}` vì biểu thức đó thay cả chuỗi rỗng thành `app`.

### Bài 3 — Biến bắt buộc khác rỗng

**Yêu cầu:** Dừng script Bash non-interactive với thông báo rõ nếu `DATA_DIR` unset hoặc empty.

**Đáp án:**

~~~bash
: "${DATA_DIR:?DATA_DIR không được thiếu hoặc rỗng}"
~~~

Và vẫn cần kiểm tra `DATA_DIR` trỏ tới thư mục phù hợp bằng `[[ -d "$DATA_DIR" ]]` nếu hợp đồng yêu cầu.

### Bài 4 — `set -u` có bắt lỗi chính tả không?

~~~bash
bash -c '
  set -u
  file="report.txt"
  printf "%s\n" "$fiel"
'
~~~

**Đáp án:** Có, trong trường hợp `fiel` unset. Bash báo lỗi `unbound variable` trong tiến trình con; không tự sửa lỗi chính tả thành `file`.

### Bài 5 — Nhầm trạng thái sau `!`

~~~bash
if ! bash -c 'exit 7'; then
  rc=$?
  printf '%s\n' "$rc"
fi
~~~

**Đáp án:** `rc` thường là `0` vì `!` đã đảo trạng thái thất bại thành thành công. Muốn nhận mã `7`, dùng `if bash -c 'exit 7'; then ... else rc=$?; ... fi`.

### Bài 6 — Mã pipeline khi không có pipefail

~~~bash
bash -c 'exit 5' | cat
printf '%s\n' "$?"
~~~

**Đáp án:** Thông thường in `0` vì `cat` là lệnh cuối và thành công. Với `pipefail` bật, mã của pipeline trở thành `5`.

### Bài 7 — Bảo toàn `PIPESTATUS`

**Yêu cầu:** Sau một pipeline hai bước, lưu mã thoát cả hai.

**Đáp án:**

~~~bash
bash -c 'exit 5' | cat
codes=("${PIPESTATUS[@]}")

printf '%s\n' "${codes[0]}" "${codes[1]}"
~~~

Giá trị thường là `5` và `0`. Phải copy mảng **ngay sau** pipeline.

### Bài 8 — Khi `grep` không khớp

~~~bash
if grep -Fq 'NEVER_FOUND' ./status.txt; then
  printf 'Found\n'
else
  rc=$?
  printf 'Status=%s\n' "$rc"
fi
~~~

**Đáp án:** Nếu file đọc được nhưng không có mẫu, `grep` thường trả `1`. Nếu file không đọc được hoặc có lỗi khác, có thể trả mã khác. Script cần phân loại theo hợp đồng, không tự coi mọi mã khác 0 là lỗi tương đương.

### Bài 9 — Lỗi bị che bởi `local`

~~~bash
f() {
  local output=$(false)
  printf '%s\n' "$?"
}
f
~~~

**Đáp án:** Thường in `0` vì phép khai báo `local` thành công. Dùng:

~~~bash
f() {
  local output
  if output=$(false); then
    printf 'OK\n'
  else
    rc=$?
    printf 'Lỗi: %s\n' "$rc"
  fi
}
~~~

### Bài 10 — Chạy trong subshell để không ảnh hưởng terminal

**Yêu cầu:** Bật nounset và pipefail khi thử một vài lệnh, nhưng không để tùy chọn ở lại shell hiện tại.

**Đáp án:**

~~~bash
(
  set -u
  set -o pipefail
  printf '%s\n' "${OPTIONAL-default}"
)
~~~

Thay đổi tùy chọn chỉ có hiệu lực trong subshell environment của nhóm.

### Bài 11 — PowerShell StrictMode

**Câu hỏi:** Khi nào dùng `Set-StrictMode -Version 3.0`, và vì sao không mặc định tương đương `set -euo pipefail`?

**Đáp án:** Nó giúp PowerShell phát hiện nhiều thao tác không hợp lệ như truy cập biến chưa được khởi tạo theo phiên bản strict mode được chọn. Nhưng nó không tự gom mọi lỗi của native executable hay mô phỏng quy tắc pipeline Bash; cần thêm error handling và kiểm tra `$LASTEXITCODE`.

### Bài 12 — Chọn chỗ kiểm tra lỗi rõ nhất

Bạn cần chạy `git status --short` và chỉ tiếp tục khi Git thành công. Cách nào đáng tin hơn: dựa ngầm `set -e`, hay dùng `if git status --short; then ... else rc=$?; ... fi`?

**Đáp án:** Dùng **`if` có xử lý trạng thái tường minh** khi hành động cần phân nhánh, chẩn đoán lỗi, phân loại mã hoặc trả lỗi cho caller. `set -e` vẫn có thể hữu ích ở script-level, nhưng không thay thế quyết định nghiệp vụ.

## 31. Checklist trước khi bật “strict options”

- [ ] Tôi biết script chạy bằng **Bash** hay POSIX `sh`/PowerShell.
- [ ] Tôi không bật `set -euo pipefail` trực tiếp vào shell tương tác hoặc thư viện `source` khi chưa có hợp đồng.
- [ ] Tôi đã phân biệt **unset**, **empty** và **giá trị không rỗng** cho mọi cấu hình.
- [ ] Tôi dùng `${VAR:?message}` cho biến thực sự bắt buộc không rỗng.
- [ ] Tôi dùng `${VAR-}`/`${VAR:-default}` đúng ý nghĩa của chuỗi rỗng.
- [ ] Tôi đã kiểm tra số tham số vị trí trước khi đọc `$1`, `$2`.
- [ ] Tôi đã quote các biến đường dẫn/đối số; không dựa vào `IFS` như giải pháp tổng quát.
- [ ] Tôi không tin rằng `set -u` tự kiểm tra schema, filesystem hoặc secret.
- [ ] Tôi biết `set -e` bị bỏ qua ở nhiều điều kiện và có thể bị ảnh hưởng bởi ngữ cảnh hàm.
- [ ] Tôi phân loại mã trả của `grep`, `diff` hoặc các lệnh “kiểm tra” khác.
- [ ] Tôi bật `pipefail` nếu cần tổng hợp lỗi pipeline và hiểu trường hợp SIGPIPE.
- [ ] Tôi sao chép `PIPESTATUS` ngay sau pipeline nếu cần trạng thái từng bước.
- [ ] Tôi không dùng `if ! cmd; then rc=$?` khi cần mã lỗi gốc.
- [ ] Tôi tránh `local x=$(cmd)` khi cần phản ánh trạng thái command substitution.
- [ ] Tôi quản lý background jobs/process substitution khi phải xác nhận kết quả của chúng.
- [ ] Tôi không bật xtrace trên secrets và không nuốt stderr chỉ để log “đẹp”.
- [ ] Tôi kiểm soát tác dụng phụ và dữ liệu tạm, không xem subshell hay strict mode như sandbox.
- [ ] Tôi có bài thử cho dữ liệu **unset, rỗng, lỗi định dạng, đường dẫn thiếu, không khớp và command thất bại**.

## 32. Ghi nhớ

**`set -u` / `nounset` giúp Bash phát hiện nhiều lần đọc biến chưa gán, nhưng không báo lỗi chỉ vì biến chứa chuỗi rỗng.** Dùng `${VAR-}` và `${VAR:-default}` cho giá trị tùy chọn; dùng `${VAR?message}` khi yêu cầu biến phải được gán, hoặc `${VAR:?message}` khi yêu cầu giá trị **khác rỗng**. Dù dùng nounset, vẫn phải kiểm tra **kiểu dữ liệu, đường dẫn, quyền, quoting và hợp đồng của chương trình ngoài**.

**`set -e` / `errexit` không bảo đảm mọi lỗi đều làm script dừng.** `if`, `&&`/`||`, `!`, hàm và command substitution có những quy tắc riêng. **`pipefail`** giúp phản ánh một số lỗi trong pipeline, nhưng không tự quản lý tất cả process substitution hoặc background job. Nếu một bước thực sự quan trọng, hãy **kiểm tra mã thoát ngay nơi thực hiện**, phân biệt điều kiện hợp lệ như “không khớp” với lỗi kỹ thuật, và xử lý dữ liệu một cách có chủ đích.

Trên **PowerShell**, `Set-StrictMode` giúp phát hiện những thao tác không hợp lệ của ngôn ngữ, còn lỗi cmdlet và exit code native cần cơ chế riêng. “Nghiêm ngặt” là một **công cụ hỗ trợ phát hiện lỗi**, không phải phép bảo đảm an toàn tuyệt đối. Viết Bash/PowerShell đáng tin cậy đòi hỏi **hợp đồng cấu hình rõ ràng, kiểm tra lỗi tường minh, giới hạn phạm vi thay đổi và khả năng quan sát kết quả**.
