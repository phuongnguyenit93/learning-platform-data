# Tổ chức hàm dùng chung và kiểm tra phụ thuộc

Khi viết script Bash, những thao tác như kiểm tra cấu hình, ghi log, tìm lệnh `git` hay `jq` trong `PATH` thường được dùng đi dùng lại. Nếu sao chép cùng một khối lệnh sang nhiều script, mỗi bản sao có thể dần xử lý tham số, đường dẫn và mã lỗi khác nhau. Giải pháp là **tách hàm dùng chung thành thư viện**, xác định rõ hợp đồng của từng hàm và kiểm tra phụ thuộc ở đúng chỗ.

Điều quan trọng là **thư viện shell không phải một package chạy trong sandbox**. Khi dùng `source`, toàn bộ tệp được thực thi trong **môi trường shell hiện tại**: không chỉ hàm được định nghĩa, mà các lệnh `cd`, `set -u`, `export` hoặc `exit` ở cấp cao nhất cũng có thể ảnh hưởng script đã nạp. Vì vậy tổ chức thư viện tốt không chỉ là “chuyển code sang file khác”, mà là kiểm soát **giao diện, phạm vi biến, đường dẫn, tác dụng phụ và lỗi**.

Bài **“Tổ chức hàm dùng chung và kiểm tra phụ thuộc”** thuộc chương **Hàm và thư viện** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung kết nối kỹ năng về shell, quoting, biến môi trường, PATH, pipeline, mã thoát, cấu trúc script và sự khác biệt Bash–PowerShell để xây automation an toàn, dễ thử nghiệm.

> **Phạm vi:** Ví dụ chính dùng Bash trên hệ Unix-like, WSL hoặc Git Bash với công cụ tương ứng. `BASH_SOURCE`, `local`, mảng và `type -P` là tính năng Bash, không phải tất cả đều thuộc POSIX `sh`. Đường dẫn và chương trình ở đây chỉ là ví dụ; đừng source mã không rõ nguồn hoặc thay đổi PATH hệ thống chỉ để chạy bài thực hành.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt hàm Bash, script chạy riêng, thư viện được `source` và chương trình ngoài.
- Tổ chức mã thành entry point, thư viện, kiểm tra phụ thuộc và bài thử.
- Khai báo hàm có hợp đồng tham số, dữ liệu stdout, chẩn đoán stderr và mã trả.
- Dùng `local` để giới hạn biến tạm, đồng thời hiểu dynamic scoping của Bash.
- Source đúng đường dẫn kể cả khi working directory khác vị trí script.
- Hạn chế tác dụng phụ khi import: không tự đổi `cd`, `IFS`, `PATH`, shell option hoặc `trap` của caller.
- Kiểm tra function bằng `declare -F` và command bằng `command -v`; tìm executable thực qua `type -P`.
- Phân biệt sự hiện diện công cụ với việc tool có đúng phiên bản, feature và quyền thực thi.
- Kiểm tra phụ thuộc bắt buộc và tùy chọn theo đường thực thi, không làm hỏng `--help`.
- Truyền đối số an toàn với `"$@"`, array và quoting, không dùng `eval` để ghép lệnh.
- Hiểu giới hạn của `set -e`, pipeline/subshell khi gọi hàm và command substitution.
- So sánh với POSIX `sh`, PowerShell dot-sourcing, module và `Get-Command`.
- Viết một CLI dùng thư viện, kèm bài kiểm tra và xử lý lỗi tường minh.

## 2. Khi nào nên tạo thư viện?

Một script ngắn có thể đặt tất cả trong một file:

~~~bash
#!/usr/bin/env bash

if ! command -v git > /dev/null 2>&1; then
  printf 'Không tìm thấy git\n' >&2
  exit 127
fi

printf 'Kiểm tra môi trường\n' >&2
git --version
~~~

Khi nhiều entry point cùng cần kiểm tra Git, ghi log hoặc phân tích cấu hình, việc sao chép sẽ gây **trùng lặp và sai lệch hành vi**.

Một cấu trúc hợp lý:

~~~text
project/
  bin/
    inspect.sh
    report.sh
  lib/
    logging.sh
    dependencies.sh
    paths.sh
  tests/
    smoke.sh
~~~

| Thành phần | Trách nhiệm chính |
| --- | --- |
| `bin/` | Nhận đối số, chọn workflow, quyết định exit code cuối |
| `lib/` | Định nghĩa hàm có thể tái sử dụng, ít tác dụng phụ |
| `tests/` | Xác nhận tham số, output, mã lỗi và điều kiện biên |
| Tệp cấu hình | Chứa **dữ liệu**, không tự được thực thi như shell code |

Không cần tạo nhiều file chỉ vì một script có vài chục dòng. Hãy tách khi **hàm có trách nhiệm riêng**, nhiều nơi dùng chung hoặc cần kiểm tra độc lập.

## 3. Định nghĩa hàm và gọi hàm Bash

Cú pháp thông dụng:

~~~bash
greet() {
  printf 'Xin chào %s\n' "$1"
}

greet 'Lan Nguyen'
~~~

Khi Bash đọc định nghĩa, nó đăng ký một hàm tên `greet`. Phần thân chỉ chạy khi gọi `greet ...`.

Hàm không tự tạo tiến trình con:

~~~bash
status='before'

change_status() {
  status='after'
}

change_status
printf '%s\n' "$status"
~~~

Kết quả:

~~~text
after
~~~

Hàm chạy trực tiếp có thể thay đổi biến của shell gọi. Nếu hàm được gọi trong **subshell** hoặc thành phần **pipeline**, việc sửa biến sẽ chịu quy tắc của ngữ cảnh đó.

### Một kiểu viết khác

~~~bash
function greet {
  printf 'Hello %s\n' "$1"
}
~~~

Đây là dạng Bash hỗ trợ. Nếu cần phần nào portable với POSIX `sh`, ưu tiên cú pháp `name() { ...; }` và tránh những tính năng khác chỉ có trong Bash.

## 4. Truyền tham số qua `$1`, `$#` và `"$@"`

Đối số được truyền tới hàm trở thành tham số vị trí trong lời gọi của hàm đó:

~~~bash
print_args() {
  printf 'argc=%s\n' "$#"

  local arg
  for arg in "$@"; do
    printf 'arg=<%s>\n' "$arg"
  done
}

print_args 'one argument' '' '*.json'
~~~

Kết quả:

~~~text
argc=3
arg=<one argument>
arg=<>
arg=<*.json>
~~~

- `$#` là số đối số.
- `$1`, `$2` là các đối số theo vị trí.
- `"$@"` bảo toàn **mỗi đối số riêng biệt**.
- `"$*"` trong nháy kép gộp nhiều đối số thành một chuỗi theo quy tắc `IFS`.
- Không quote `$@` hoặc `$*` có thể gây word splitting và pathname expansion.

### Kiểm tra số lượng trước khi đọc

~~~bash
require_pair() {
  if (( $# != 2 )); then
    printf 'Cần hai đối số\n' >&2
    return 2
  fi

  local key=$1
  local value=$2

  if [[ -z "$key" ]]; then
    printf 'Key không được rỗng\n' >&2
    return 2
  fi

  printf '%s=%s\n' "$key" "$value"
}
~~~

Nếu caller bật `set -u`, đọc một `$2` chưa được truyền có thể làm Bash báo lỗi biến chưa gán. **Kiểm tra `$#`** hoặc dùng parameter expansion có fallback.

## 5. `local` và phạm vi biến

~~~bash
mode='global'

example() {
  local mode='inside'
  printf 'Trong hàm: %s\n' "$mode"
}

example
printf 'Sau hàm: %s\n' "$mode"
~~~

Kết quả:

~~~text
Trong hàm: inside
Sau hàm: global
~~~

`local` giới hạn một biến trong phạm vi hàm Bash. Nếu bỏ `local`, phép gán `mode='inside'` thường có thể sửa biến bên ngoài.

### Dynamic scoping của Bash

Bash có **dynamic scoping** với biến local: một hàm con có thể nhìn thấy biến local từ hàm gọi nếu không có tên gần hơn che nó.

~~~bash
inner() {
  printf 'message=%s\n' "$message"
}

outer() {
  local message='from outer'
  inner
}

outer
~~~

Thông thường in `message=from outer`. Điều này khác lexical scoping trong nhiều ngôn ngữ. Để thư viện có hợp đồng rõ, nên **truyền dữ liệu cần thiết qua tham số**, thay vì dựa vào những biến local tình cờ tồn tại ở caller.

### `local` không có ở POSIX `sh` bắt buộc

`local` được Bash và nhiều shell khác hỗ trợ, nhưng POSIX `sh` không bắt buộc có nó. Nếu viết thư viện phải chạy với `dash` hoặc `/bin/sh` chung, cần thiết kế lại biến tạm và giới hạn phạm vi mà không dựa vào `local`.

## 6. Trả trạng thái bằng `return`, trả dữ liệu qua stdout

~~~bash
is_nonempty() {
  if (( $# != 1 )); then
    return 2
  fi

  [[ -n "$1" ]]
}
~~~

`return N` đặt **exit status của hàm**, không phải trả về một giá trị số bất kỳ kiểu JavaScript. Mã thoát thông thường nằm trong phạm vi biểu diễn 0–255; đừng dùng `return 1000` để truyền dữ liệu số.

Khi cần một string:

~~~bash
make_label() {
  (( $# == 1 )) || return 2
  printf 'label-%s\n' "$1"
}

if label=$(make_label 'alpha'); then
  printf 'Nhận: %s\n' "$label"
else
  rc=$?
  printf 'Không tạo được label: %s\n' "$rc" >&2
fi
~~~

Quy ước hữu ích:

| Kênh | Dùng để |
| --- | --- |
| Stdout | Dữ liệu mà caller hoặc công cụ phía sau cần đọc |
| Stderr | Thông báo lỗi, log, chẩn đoán |
| `return N` | Thành công/thất bại của hàm |
| `exit N` | Kết thúc script/tiến trình shell tương ứng |

**Không dùng `exit` trong một hàm thư viện** chỉ để báo lỗi cho caller: vì hàm có thể chạy trong shell hiện tại, `exit` có thể kết thúc cả script hoặc terminal đang dùng.

## 7. Bẫy `local x=$(command)` làm mất mã lỗi

~~~bash
demo() {
  local output=$(false)
  printf 'status=%s\n' "$?"
}

demo
~~~

Trong Bash, builtin `local` có thể trả trạng thái thành công, **che mã lỗi của command substitution**. Để giữ mã lỗi:

~~~bash
demo() {
  local output

  if output=$(some_command); then
    printf 'output=%s\n' "$output"
  else
    rc=$?
    printf 'Lệnh lấy dữ liệu lỗi: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Lệnh `some_command` là placeholder. Với thư viện thật, hãy truyền chương trình/đối số theo hợp đồng và kiểm tra exit status của nó.

**Cần nhớ:** `$(...)` loại newline ở cuối stdout; không dùng để truyền nguyên vẹn dữ liệu nhị phân hoặc byte NUL.

## 8. `source` và dấu chấm `.` nạp code vào shell hiện tại

Giả sử `lib/logging.sh` chỉ có:

~~~bash
app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}
~~~

Nạp thư viện:

~~~bash
source './lib/logging.sh'
app_log_info 'Bắt đầu'
~~~

Hoặc trong Bash:

~~~bash
. './lib/logging.sh'
~~~

Bash đọc và thực thi **toàn bộ nội dung tệp trong môi trường shell hiện tại**. Vì vậy sau khi source, hàm `app_log_info` có sẵn.

So sánh:

~~~bash
bash './lib/logging.sh'
~~~

lệnh này khởi chạy **Bash con**. Hàm được định nghĩa trong Bash con không tự xuất hiện ở Bash cha.

### Source là thực thi code, không phải đọc file dữ liệu

Nếu tệp được source chứa:

~~~bash
cd /tmp
set -u
export APP_MODE='test'
~~~

những thay đổi này có thể ảnh hưởng caller. **Không source file không tin cậy** hoặc cấu hình do người dùng đưa vào khi lẽ ra bạn chỉ muốn parse dữ liệu.

## 9. Cấu trúc thư viện ít tác dụng phụ

Một thư viện dùng chung tốt chủ yếu chứa **định nghĩa hàm**:

~~~bash
# lib/common.sh

app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}

app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}

app_is_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

Nó **không tự chạy** `git`, không tự in báo cáo và không `exit` ngay khi import.

Entry point:

~~~bash
#!/usr/bin/env bash

source './lib/common.sh'

main() {
  app_log_info 'Đang chạy'
  app_is_nonempty 'demo' || return 2
  printf 'ready\n'
}

main "$@"
~~~

Trong script sản xuất, đường dẫn `./lib/common.sh` phải được thay bằng **đường dẫn ổn định theo vị trí script**, vì working directory của caller có thể khác.

## 10. Working directory khác thư mục chứa script

Giả sử:

~~~text
project/
  bin/
    report.sh
  lib/
    common.sh
~~~

Nếu người dùng đứng ở `/tmp` rồi chạy:

~~~bash
bash '/home/lan/project/bin/report.sh'
~~~

dòng `source ./lib/common.sh` sẽ tìm trong `/tmp/lib` chứ không nhất thiết trong project.

### Dùng `BASH_SOURCE`

Trong `bin/report.sh`:

~~~bash
#!/usr/bin/env bash

script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/common.sh"

app_log_info 'Thư viện đã nạp'
~~~

- `${BASH_SOURCE[0]}` chỉ file Bash đang thực thi/được nạp theo ngữ cảnh.
- `dirname` lấy đường dẫn thư mục chứa file.
- `cd ... && pwd -P` xác định đường dẫn thư mục vật lý mà không đổi `PWD` của caller, vì `cd` nằm trong command substitution.
- `source "$script_dir/../lib/common.sh"` nạp library từ vị trí dự kiến.

**Giới hạn:** Không nên giả định cách này giải quyết mọi trường hợp symlink của **chính file script**, tìm script qua PATH hay các đường dẫn được đổi giữa lúc kiểm tra và sử dụng. Với ứng dụng phức tạp, cần quy ước triển khai và kiểm tra những trường hợp đó.

### Vì sao không dùng `$0` trong library?

Khi một file được source, `$0` thường vẫn chỉ tên shell hoặc entry point **đang gọi**. `BASH_SOURCE[0]` phù hợp hơn khi thư viện Bash cần xác định vị trí của **chính file đang được nạp**.

## 11. Chạy `main` chỉ khi script thực thi trực tiếp

Một file đôi khi muốn vừa cung cấp hàm, vừa có entry point. Mẫu Bash thường dùng:

~~~bash
main() {
  printf 'CLI executed\n'
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
~~~

Khi chạy `bash script.sh`, điều kiện thường đúng và `main` chạy. Khi source từ file khác, điều kiện thường sai, chỉ các định nghĩa hàm được nạp.

**Thực hành dễ bảo trì hơn:** Đối với dự án lớn, thường tách hẳn **file `lib/*.sh`** và **file `bin/*.sh`**, tránh cần guard trong mỗi file.

### Không nhầm guard với bảo mật

Guard chỉ kiểm soát đường chạy `main` trong những cách gọi thông thường. Nó không ngăn code top-level khác thực thi khi source, không bảo vệ trước library bị thay đổi và không phải sandbox.

## 12. Khi nào cần import guard?

Một library có thể bị source nhiều lần từ các file khác nhau. Nếu nó chỉ định nghĩa hàm, điều này có thể không gây vấn đề. Nhưng nếu import có bước khởi tạo, nạp lặp có thể:

- Định nghĩa lại function.
- Đặt lại state toàn cục.
- Đăng ký nhiều trap hoặc handler.
- Lặp thao tác nạp phụ thuộc.

Guard Bash đơn giản trong **file chỉ được source**:

~~~bash
if [[ -n "${__APP_COMMON_LOADED-}" ]]; then
  return 0
fi
__APP_COMMON_LOADED=1

app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}
~~~

**Giới hạn:**

- Biến guard là **global**, có thể bị trùng tên hoặc được đặt từ trước.
- `return` ở top-level chỉ thích hợp khi file được source trong ngữ cảnh phù hợp.
- Guard có thể che nhu cầu nạp lại cấu hình.
- Một import thất bại giữa chừng có thể để state nạp dở dang nếu đặt guard quá sớm.

Ưu tiên **import ít side effect**, sau đó chỉ thêm guard khi cần khởi tạo idempotent rõ ràng.

## 13. Đặt tên để tránh xung đột function

Nếu hai thư viện đều định nghĩa:

~~~bash
log() { printf 'A\n'; }
~~~

và:

~~~bash
log() { printf 'B\n'; }
~~~

thì file nạp sau có thể ghi đè function cùng tên trong shell hiện tại.

Quy ước tốt hơn:

~~~bash
app_log_info() { printf '[INFO] %s\n' "$*" >&2; }
deps_require_command() { command -v "$1" > /dev/null 2>&1; }
report_render_header() { printf 'Report: %s\n' "$1"; }
~~~

| Quy ước | Lợi ích |
| --- | --- |
| Prefix theo ứng dụng/library | Tránh `log`, `run`, `check` quá chung |
| `local` cho biến tạm | Giảm ghi đè biến caller |
| Biến global có prefix | Trạng thái chia sẻ có chủ đích |
| Hàm ít tham số ngầm | Dễ kiểm thử và dự đoán kết quả |

Bash có thể cho phép những tên đặc thù như `name::method`, nhưng đây không phải cách đặt tên hàm POSIX `sh` tổng quát. Prefix bằng dấu gạch dưới dễ hiểu và tương thích hơn.

## 14. Kiểm tra function đã tồn tại: `declare -F`

Bash có:

~~~bash
declare -F app_log_info
~~~

Để dùng trong điều kiện:

~~~bash
if declare -F app_log_info > /dev/null; then
  printf 'Đã có function app_log_info\n'
else
  printf 'Function chưa được nạp\n' >&2
fi
~~~

`declare -F` tìm **định nghĩa function trong Bash**. Đừng dùng nó để kiểm tra executable ngoài.

Nếu cần kiểm tra tên lệnh có thể gọi bất kể loại:

~~~bash
command -v app_log_info > /dev/null 2>&1
~~~

`command -v` có mục tiêu rộng hơn: nó có thể nhận diện alias, function, builtin hoặc executable theo cơ chế command lookup. Chọn đúng phép kiểm tra để tránh kết luận sai.

## 15. Kiểm tra phụ thuộc ngoài bằng `command -v`

Ví dụ một CLI cần `git` và `jq`:

~~~bash
if ! command -v git > /dev/null 2>&1; then
  printf 'Thiếu Git trong PATH\n' >&2
  exit 127
fi

if ! command -v jq > /dev/null 2>&1; then
  printf 'Thiếu jq trong PATH\n' >&2
  exit 127
fi
~~~

Một hàm dùng lại:

~~~bash
deps_require_command() {
  if (( $# != 1 )); then
    printf 'deps_require_command cần một tên\n' >&2
    return 2
  fi

  local name=$1

  if command -v "$name" > /dev/null 2>&1; then
    return 0
  fi

  printf 'Thiếu command: %s\n' "$name" >&2
  return 127
}
~~~

Gọi có xử lý lỗi:

~~~bash
if deps_require_command jq; then
  printf 'Có thể tìm thấy jq\n'
else
  rc=$?
  printf 'Dừng vì dependency: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

**Không suy luận quá mức:** Tìm được tên `jq` không chứng minh jq có đúng phiên bản, có quyền chạy, hiểu filter bạn cần hay output JSON của nó đáp ứng schema.

## 16. Phân biệt function/alias với executable thật

`command -v` có thể thành công vì một function trùng tên tool:

~~~bash
git() {
  printf 'Function giả lập git\n'
}
~~~

Nếu workflow yêu cầu một **executable file** từ PATH, Bash hỗ trợ:

~~~bash
if git_path=$(type -P git); then
  printf 'Git executable: %s\n' "$git_path"
else
  printf 'Không tìm thấy executable Git\n' >&2
fi
~~~

`type -P` buộc tra cứu executable theo PATH thay vì chỉ dùng function cùng tên, là tính năng của Bash.

Một số lệnh hữu ích:

~~~bash
type -a git
type -t git
type -P git
~~~

- `type -a` liệt kê các cách tìm có thể có.
- `type -t` báo kiểu command như `function`, `builtin`, `file`, `alias`.
- `type -P` tìm pathname executable.

Nếu bạn cần chạy đúng file vừa kiểm tra, có thể gọi:

~~~bash
"$git_path" --version
~~~

Thay vì gọi lại `git` khi tên có nguy cơ bị function/alias che. Dù vậy, file trên PATH vẫn có thể **bị thay thế hoặc không đáng tin**; kiểm tra tên/đường dẫn không phải xác thực chữ ký hay nguồn gốc.

## 17. Tìm phụ thuộc qua `PATH` và tránh path hijacking

Trên Unix-like, `PATH` thường chứa danh sách thư mục phân cách bởi `:`:

~~~bash
printf '%s\n' "$PATH"
~~~

Khi gọi `git`, shell tìm executable theo quy tắc command lookup của nó. Nếu một thư mục không kiểm soát nằm trước thư mục chứa Git tin cậy, bạn có nguy cơ chạy **executable cùng tên nhưng không mong muốn**.

Các thực hành tốt:

- Không thêm `.` hoặc thư mục tải file công khai vào đầu PATH để “tìm lệnh cho nhanh”.
- Đối với job quan trọng, dùng runtime và executable được xác định từ môi trường triển khai.
- Quan sát `type -a`, `type -P` hoặc `command -v` để chẩn đoán đường tìm.
- Không để thư viện tự sửa PATH toàn hệ thống hoặc tự cài package.
- Không biến file cấu hình hoặc giá trị người dùng thành lệnh shell.

### Hash table của Bash

Bash có thể nhớ vị trí lệnh đã tìm trong bảng hash:

~~~bash
hash
hash -r
~~~

`hash -r` xóa vị trí đã cache trong shell hiện tại, có thể hữu ích khi xác định executable vừa được di chuyển hoặc PATH thay đổi. Nhưng không dùng nó như biện pháp mặc định cho mọi lỗi; trước hết kiểm tra môi trường và đường dẫn thực tế.

## 18. Kiểm tra nhiều phụ thuộc trong một lần

~~~bash
deps_require_all() {
  local tool
  local missing=0

  for tool in "$@"; do
    if ! command -v "$tool" > /dev/null 2>&1; then
      printf 'Thiếu: %s\n' "$tool" >&2
      missing=1
    fi
  done

  return "$missing"
}
~~~

Gọi:

~~~bash
if deps_require_all git jq curl; then
  printf 'Các command name đều có thể tìm thấy\n'
else
  printf 'Môi trường chưa đáp ứng phụ thuộc\n' >&2
  exit 127
fi
~~~

Hàm kiểm tra **tất cả** thay vì dừng ở tool thiếu đầu tiên, giúp báo lỗi môi trường rõ hơn.

Tuy nhiên, không cần kiểm tra một tool optional nếu workflow hiện tại không dùng đến nó. Điều này dẫn tới hai kiểu preflight.

## 19. Phụ thuộc bắt buộc và phụ thuộc tùy chọn

Giả sử CLI có các chế độ:

| Chế độ | Phụ thuộc |
| --- | --- |
| `--help` | Chỉ cần shell đang chạy |
| `--format text` | Bash builtin |
| `--format json` | `jq` |
| `--publish` | `curl` hoặc client mạng phù hợp |
| `--git-info` | `git` |

Nếu bạn kiểm tra jq và curl **ngay khi mở CLI**, người chỉ muốn `--help` cũng có thể bị báo lỗi vì công cụ không liên quan.

Một cách rõ ràng:

~~~bash
main() {
  local format="${1-text}"

  case "$format" in
    text)
      printf 'service=demo\n'
      ;;
    json)
      deps_require_command jq || return $?
      jq -n --arg service 'demo' '{service: $service}'
      ;;
    *)
      printf 'Định dạng không hỗ trợ: %s\n' "$format" >&2
      return 2
      ;;
  esac
}
~~~

Đây là **lazy dependency check**: chỉ kiểm tra jq khi chọn JSON.

Kiểm tra toàn bộ từ startup vẫn hợp lý nếu **mọi** workflow cần các tool đó hoặc môi trường CI yêu cầu preflight chung. Quan trọng là **hợp đồng đã được quyết định rõ**, không chỉ thấy tool trong source code rồi bắt mọi người cài.

## 20. Có tên công cụ chưa chắc có đúng phiên bản/tính năng

Kiểm tra `command -v jq` chỉ cho biết command có thể được tìm. Workflow có thể yêu cầu một filter chỉ hoạt động ở phiên bản nhất định.

Ví dụ kiểm tra khả năng jq chạy một filter cụ thể bằng dữ liệu giả:

~~~bash
deps_jq_supports_basic_filter() {
  if ! command -v jq > /dev/null 2>&1; then
    printf 'Thiếu jq\n' >&2
    return 127
  fi

  if printf '%s\n' '{"items":[1,2]}' |
       jq -e '.items | length == 2' > /dev/null 2>&1
  then
    return 0
  fi

  printf 'jq không thực hiện được filter yêu cầu\n' >&2
  return 1
}
~~~

Kiểm tra này chứng minh jq có thể parse một JSON nhỏ và thực hiện đúng filter ấy, **không chứng minh** mọi feature khác có sẵn hoặc source binary đáng tin.

### Nếu phải so sánh phiên bản

~~~bash
git --version
jq --version
bash --version
~~~

Mỗi tool có định dạng version riêng; đừng so sánh thuần chuỗi như `"2.10"` và `"2.9"` rồi coi đó là thứ tự phiên bản chuẩn.

Quy trình tốt: xác định version constraint thật, đọc output đã kiểm tra, dùng parser/version comparator thích hợp hoặc thử tính năng cần dùng, rồi kiểm thử trên các máy mục tiêu.

## 21. Kiểm tra Bash version cho tính năng trong thư viện

Bash cung cấp mảng `BASH_VERSINFO`:

~~~bash
printf 'Bash %s.%s\n' \
  "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"
~~~

Nếu cần Bash 4 trở lên:

~~~bash
if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Cần Bash 4+\n' >&2
  exit 2
fi
~~~

Đây là kiểm tra **trong Bash**. Không thể dùng nó như một đoạn `sh` portable nếu interpreter hiện tại không phải Bash.

Khi thư viện chỉ cần một feature cụ thể, đôi khi **kiểm tra feature** tốt hơn kiểm tra version, đặc biệt nếu tính năng phụ thuộc cấu hình shell option hoặc cách build.

Ví dụ `lastpipe` không chỉ phụ thuộc Bash version mà còn job control; kiểm tra Bash đủ mới chưa chứng minh `lastpipe` đang hoạt động theo ngữ cảnh bạn muốn.

## 22. Thư viện không tự bật strict mode của caller

Một thư viện bị source mà chứa ở cấp cao nhất:

~~~bash
set -euo pipefail
IFS=:
cd /tmp
~~~

có thể gây các thay đổi nguy hiểm cho script gọi:

- `set -e` / `errexit` có ngoại lệ phức tạp.
- `set -u` / `nounset` làm nhiều biến unset phát lỗi.
- `pipefail` đổi cách tổng hợp mã pipeline.
- `IFS` đổi cách word splitting/read xử lý data.
- `cd` đổi thư mục làm việc của caller.

**Entry point** nên quyết định strict options dựa trên workflow; **library** nên đưa ra hàm có hợp đồng rõ và xử lý lỗi tường minh.

### Không xem `set -e` là cơ chế kiểm tra lỗi của hàm

Trong Bash, `errexit` có thể bị bỏ qua ở điều kiện `if` hoặc `&&`/`||`, và cả trong thân hàm được gọi trong những ngữ cảnh đó.

~~~bash
bash -c '
  set -e

  demo() {
    false
    printf "continued\n"
  }

  if demo; then
    printf "reported success\n"
  fi
'
~~~

Vì hàm được dùng làm điều kiện của `if`, `false` không nhất thiết dừng hàm. `printf` có thể chạy và trả 0.

Hàm quan trọng nên kiểm tra lỗi tại từng bước bắt buộc:

~~~bash
run_required() {
  if first_step; then
    :
  else
    rc=$?
    return "$rc"
  fi

  if second_step; then
    return 0
  else
    rc=$?
    return "$rc"
  fi
}
~~~

Hai tên `first_step`/`second_step` chỉ là placeholder cho tác vụ thật.

## 23. Quản lý `trap` và tài nguyên tạm

Thư viện không nên âm thầm đăng ký `trap EXIT` toàn cục khi source, vì có thể ghi đè trap của caller hoặc gây cleanup nhầm tài nguyên.

Một hàm có tài nguyên riêng có thể cô lập trạng thái bằng subshell:

~~~bash
make_temporary_report() (
  local tmp

  tmp=$(mktemp) || return 1
  trap 'rm -f -- "$tmp"' EXIT

  printf 'example\n' > "$tmp" || return 1
  cat -- "$tmp"
)
~~~

Thân hàm `( ... )` chạy trong **subshell environment**:

- Biến và trap thay đổi trong hàm không tự quay về parent.
- File tạm vẫn tồn tại ngoài môi trường shell cho đến khi được xóa; subshell không phải sandbox.
- `EXIT` trap giúp cleanup trong nhiều đường kết thúc, nhưng không đảm bảo chạy khi bị `SIGKILL` hoặc mất điện.
- Chỉ xóa **file do chương trình vừa tạo**; không sử dụng path từ nguồn không tin cậy để xóa.

Nếu tài nguyên cần sống qua nhiều lời gọi, nên để **entry point hoặc một lifecycle manager** sở hữu và dọn dẹp, thay vì nhiều thư viện cùng thay trap toàn cục.

## 24. Kiểm tra lỗi khi source thư viện

~~~bash
if source "$script_dir/../lib/dependencies.sh"; then
  :
else
  rc=$?
  printf 'Nạp dependencies.sh thất bại: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

`source` trả status theo quy tắc thực thi danh sách lệnh trong file. Tuy nhiên:

~~~bash
false
true
~~~

ở top-level của file được source có thể khiến kết quả import là 0 vì `true` cuối thành công, dù `false` trước đó đã lỗi. Vì vậy nên tránh **bước khởi tạo phức tạp ở thời điểm import**.

### Hàm init tường minh

~~~bash
# lib/config.sh
app_config_init() {
  (( $# == 1 )) || return 2

  local config=$1

  if [[ ! -r "$config" ]]; then
    printf 'Không đọc được cấu hình: %s\n' "$config" >&2
    return 2
  fi

  return 0
}
~~~

Caller tự gọi khi cần:

~~~bash
source "$script_dir/../lib/config.sh" || exit 1

if app_config_init "$config_path"; then
  printf 'Config ready\n'
else
  rc=$?
  exit "$rc"
fi
~~~

Việc chia **nạp định nghĩa** và **khởi tạo tài nguyên** giúp kiểm tra lỗi rõ hơn.

## 25. Phụ thuộc giữa các thư viện và vòng import

Giả sử `report_helpers.sh` cần hàm logging và dependency check:

~~~text
bin/inspect.sh
lib/logging.sh
lib/dependencies.sh
lib/report_helpers.sh
~~~

Có hai chiến lược:

1. **Entry point nạp các thư viện theo thứ tự rõ ràng.**
2. **Mỗi thư viện tự nạp dependency của nó** theo đường dẫn thư viện, kèm guard khi cần.

Mẫu entry point:

~~~bash
source "$script_dir/../lib/logging.sh" || exit 1
source "$script_dir/../lib/dependencies.sh" || exit 1
source "$script_dir/../lib/report_helpers.sh" || exit 1
~~~

Ưu điểm: nhìn thấy đồ thị dependency ở một chỗ. Nhược điểm: nhiều entry point phải lặp danh sách import.

Nếu hai thư viện source lẫn nhau, có thể tạo **cyclic dependency** và import lặp hoặc khởi tạo dở dang. Import guard đôi khi chặn vòng lặp, nhưng nên **thiết kế đồ thị phụ thuộc có hướng không vòng** ngay từ đầu.

~~~mermaid
flowchart TD
  E["bin/inspect.sh"] --> L["lib/logging.sh"]
  E --> D["lib/dependencies.sh"]
  E --> R["lib/report_helpers.sh"]
  R --> L
  R --> D
~~~

Hãy ghi rõ trong hợp đồng liệu một thư viện **tự nạp** dependency hay **yêu cầu caller nạp trước**.

## 26. Đừng làm bẩn stdout khi import library

Giả sử một thư viện có:

~~~bash
printf 'Loading common library...\n'
~~~

Script xuất JSON:

~~~bash
source './lib/common.sh'
printf '%s\n' '{"ok":true}'
~~~

có thể in:

~~~text
Loading common library...
{"ok":true}
~~~

Đây **không phải một JSON document đơn hợp lệ** cho một parser mong một value.

Quy tắc:

- Source chỉ định nghĩa hàm, không in tiến độ lên stdout.
- Log khi **gọi hàm**, ưu tiên stderr.
- Return non-zero khi init thất bại; không tự nuốt lỗi.
- Không in secret hoặc token vào log/xtrace.
- Nếu stdout là JSON/CSV/ID/path, giữ đúng contract định dạng.

Hàm nên dùng format string cố định:

~~~bash
app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}
~~~

Tránh `printf "$untrusted_text"` vì dữ liệu có thể chứa ký hiệu format như `%s`.

## 27. Kiểm tra PATH khác với kiểm tra file source

`PATH` thường dành cho **command discovery**, không phải “đường dẫn thư viện Bash” chung.

~~~bash
printf '%s\n' "$PATH"
~~~

Trong Bash, `source file_without_slash` có một số quy tắc tìm file liên quan PATH và shell option, nhưng phụ thuộc vào cách cấu hình có thể khó dự đoán. Với thư viện dùng chung, nên:

~~~bash
source "$script_dir/../lib/common.sh"
~~~

thay vì mặc định:

~~~bash
source common.sh
~~~

Tương tự, nếu library path đến từ người dùng, đừng source file ấy chỉ vì `-r` xác nhận có thể đọc. **Source thực thi mã tùy ý** với quyền hiện tại.

Không dùng `eval "source $path"`. Nếu phải chọn giữa một số thư viện, dùng `case` với danh sách đường dẫn đã xác định và xác minh nguồn gốc.

## 28. Truyền argv an toàn cho chương trình ngoài

Một hàm wrapper sai:

~~~bash
run_tool() {
  "$tool" $*
}
~~~

Với input có khoảng trắng hoặc wildcard, `$*` không quote có thể tách thành nhiều đối số và mở rộng tên file.

Hàm đúng hơn:

~~~bash
run_tool() {
  (( $# >= 1 )) || return 2

  local tool=$1
  shift

  "$tool" "$@"
}
~~~

Gọi:

~~~bash
run_tool printf '%s\n' 'two words' '*.json'
~~~

`"$@"` giữ đúng hai đối số dữ liệu, không làm `'*.json'` biến thành danh sách tên file.

### Array cho tùy chọn động

~~~bash
args=(--short)

if [[ "${SHOW_BRANCH-}" == yes ]]; then
  args+=(--branch)
fi

git status "${args[@]}"
~~~

Array Bash giữ từng phần argv riêng. Không dựng chuỗi `command="git status ..."` rồi `eval "$command"`.

## 29. Wrapper cho Git: phụ thuộc có thể có nhưng thao tác vẫn lỗi

~~~bash
app_git_status() {
  if (( $# != 1 )); then
    printf 'Cần một repo path\n' >&2
    return 2
  fi

  local repo=$1

  if ! command -v git > /dev/null 2>&1; then
    printf 'Thiếu git\n' >&2
    return 127
  fi

  if git -C "$repo" status --short; then
    return 0
  else
    local rc=$?
    printf 'git status thất bại: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Hàm kiểm tra hai tầng:

1. Có command Git được tìm thấy.
2. Git **thực sự hoạt động** với repository cụ thể.

Có Git trong PATH không chứng minh repo hợp lệ, đường dẫn đúng, quyền truy cập đủ hay trạng thái Git tốt.

### Tránh lấy mã lỗi sau `!`

~~~bash
if ! git status; then
  rc=$?
  # Đây là status đã bị đảo bởi !.
fi
~~~

Nếu cần mã gốc, dùng:

~~~bash
if git status; then
  :
else
  rc=$?
  printf 'rc=%s\n' "$rc" >&2
fi
~~~

Bởi vậy hàm dùng chung nên kiểm tra lệnh bắt buộc bằng cấu trúc `if cmd; then ... else rc=$? ... fi`.

## 30. Hàm trong pipeline vẫn có thể chạy ở subshell

Dù một hàm đã được source vào shell hiện tại, vị trí **lúc gọi** vẫn quyết định phạm vi biến:

~~~bash
counter=0

app_inc() {
  counter=$((counter + 1))
  printf '%s\n' "$counter"
}

printf '%s\n' one two |
  while IFS= read -r line; do
    app_inc
  done

printf 'counter=%s\n' "$counter"
~~~

Trong Bash thông dụng, vòng `while` đứng trong pipeline chạy ở **subshell environment**. `app_inc` in `1`, `2`, nhưng biến `counter` ở cha vẫn 0.

Nguồn gốc hàm (file nào đã source) **không loại bỏ** cơ chế subshell của pipeline.

Khi cần cập nhật biến shell cha:

~~~bash
counter=0

while IFS= read -r line; do
  app_inc > /dev/null
done < './data.txt'

printf 'counter=%s\n' "$counter"
~~~

Ở đây vòng nhận stdin từ file, không từ một phần tử pipeline. Nếu dữ liệu do command khác sinh qua `< <(producer)`, vòng có thể giữ scope nhưng **không tự nhận status lỗi producer**; với job quan trọng cần thiết kế thêm kiểm tra.

## 31. Kiểm tra cú pháp mà không chạy workflow

Bash có chế độ chỉ kiểm tra cú pháp:

~~~bash
bash -n './lib/common.sh'
bash -n './bin/inspect.sh'
~~~

Nó có thể phát hiện thiếu `fi`, `done`, dấu quote không đóng hoặc lỗi parsing khác. Nhưng **không kiểm tra logic, dependency, file input hoặc trạng thái nghiệp vụ**.

Nếu dùng ShellCheck được cài và được phép trong quy trình:

~~~bash
shellcheck './lib/common.sh' './bin/inspect.sh'
~~~

đây là công cụ phân tích tĩnh để hỗ trợ phát hiện nhiều rủi ro như quoting và lỗi shell script thường gặp. Nó không thay thế bài test chức năng và không phải builtin Bash.

Trong bài này, các lệnh chỉ là ví dụ; không cần cài thêm công cụ hoặc chạy test vào hệ thống của người học.

## 32. Smoke test cho library

Giả sử `lib/common.sh` có:

~~~bash
app_is_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

Một file thử trong thư mục bài tập:

~~~bash
#!/usr/bin/env bash

source './lib/common.sh' || exit 1

if app_is_nonempty 'yes'; then
  printf 'PASS: nonempty\n'
else
  printf 'FAIL: nonempty\n' >&2
  exit 1
fi

if app_is_nonempty ''; then
  printf 'FAIL: empty\n' >&2
  exit 1
else
  printf 'PASS: empty\n'
fi

if app_is_nonempty; then
  printf 'FAIL: thiếu argument\n' >&2
  exit 1
else
  rc=$?
  if (( rc == 2 )); then
    printf 'PASS: missing argument\n'
  else
    printf 'FAIL: missing argument rc=%s\n' "$rc" >&2
    exit 1
  fi
fi
~~~

**Điểm quan trọng:** Status khác 0 là **kết quả mong đợi** ở những test âm tính, không phải lỗi framework. Vì vậy cần đặt trong `if` và so sánh đúng mã, thay vì bật `set -e` rồi để test tự thoát.

Test nên bao gồm:

- Đối số đúng và sai số lượng.
- Chuỗi rỗng, khoảng trắng, wildcard.
- Output stdout/stderr.
- Lệnh ngoài không có.
- Mã lỗi thật của chương trình ngoài.
- Source lại thư viện.
- Môi trường có `set -u` hoặc được gọi từ `if`.
- Working directory khác thư mục script.

## 33. POSIX `sh`: thư viện portable cần tránh cú pháp riêng của Bash

Trong POSIX `sh`, dùng:

~~~sh
. ./lib/common.sh
~~~

`source` không thuộc bộ builtin POSIX bắt buộc.

| Tính năng | Bash | POSIX `sh` |
| --- | --- | --- |
| `name() { ...; }` | Có | Có |
| `. file` | Có | Có |
| `source file` | Có | Không bảo đảm |
| `local` | Có | Không bắt buộc |
| `BASH_SOURCE` | Có | Không |
| `[[ ... ]]` | Có | Không |
| Indexed array Bash | Có | Không |
| `declare -F` | Có | Không |
| `type -P` | Có | Không |
| `command -v` | Có | Có |
| `return N` trong hàm | Có | Có |

Một phép kiểm tra dependency portable:

~~~sh
require_command() {
  if [ "$#" -ne 1 ]; then
    printf 'Cần một tên command\n' >&2
    return 2
  fi

  if command -v "$1" > /dev/null 2>&1; then
    return 0
  fi

  printf 'Thiếu command: %s\n' "$1" >&2
  return 127
}
~~~

Nếu script dùng mảng, `BASH_SOURCE` hoặc `[[ ]]`, hãy khai báo interpreter Bash và **không chạy bằng `sh script.sh`**.

## 34. PowerShell: hàm trong file `.ps1` và dot-sourcing

Một file `helpers.ps1`:

~~~powershell
function Write-AppLog {
    param([Parameter(Mandatory)][string]$Message)
    [Console]::Error.WriteLine("[INFO] $Message")
}

function Test-AppCommand {
    param([Parameter(Mandatory)][string]$Name)
    $null -ne (Get-Command -Name $Name -ErrorAction SilentlyContinue)
}
~~~

Để nạp vào scope hiện tại:

~~~powershell
. .\helpers.ps1

Write-AppLog -Message 'Starting'
~~~

Dấu chấm đầu, có khoảng trắng trước đường dẫn, là **dot-sourcing** của PowerShell.

So sánh:

~~~powershell
& .\helpers.ps1
~~~

`&` là call operator, không có cùng hợp đồng “nạp định nghĩa vào current scope” như dot-sourcing.

Đường dẫn ổn định trong PowerShell:

~~~powershell
$helperPath = Join-Path -Path $PSScriptRoot -ChildPath 'helpers.ps1'
. $helperPath
~~~

`$PSScriptRoot` thường chỉ thư mục chứa script/module PowerShell đang thực thi. Không bê nguyên `BASH_SOURCE` hoặc `source` của Bash sang PowerShell.

## 35. PowerShell module dùng chung

PowerShell có module system, thích hợp khi nhiều dự án dùng chung hàm.

~~~text
MyTools/
  MyTools.psm1
  MyTools.psd1
~~~

Ví dụ `MyTools.psm1`:

~~~powershell
function Get-AppGreeting {
    param([string]$Name = 'team')
    "Hello $Name"
}

function Test-AppCommand {
    param([string]$Name)
    $null -ne (Get-Command -Name $Name -ErrorAction SilentlyContinue)
}

Export-ModuleMember -Function Get-AppGreeting, Test-AppCommand
~~~

Nạp:

~~~powershell
Import-Module '.\MyTools\MyTools.psm1' -ErrorAction Stop
Get-AppGreeting -Name 'Lan'
~~~

`.psm1` là script module; `.psd1` thường là module manifest dùng cho metadata, dependency và export theo quy tắc PowerShell. Đây **không phải** một bản sao trực tiếp của việc Bash source file.

### Kiểm tra module có thể tìm thấy

~~~powershell
Get-Module -ListAvailable -Name 'MyTools'
~~~

Khác với:

~~~powershell
Get-Module -Name 'MyTools'
~~~

là truy vấn module đã nạp theo quy tắc cmdlet.

## 36. Kiểm tra dependency trong PowerShell

PowerShell có command discovery riêng:

~~~powershell
Get-Command git -All
~~~

Nó có thể tìm alias, function, cmdlet, script và native application. Nếu cần executable ngoài:

~~~powershell
$gitExe = Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $gitExe) {
    throw 'Không tìm thấy Git executable'
}
~~~

Nếu cần một module:

~~~powershell
try {
    Import-Module -Name 'MyTools' -ErrorAction Stop
}
catch {
    throw "Không nạp được MyTools: $($_.Exception.Message)"
}
~~~

PowerShell hỗ trợ chỉ thị:

~~~powershell
#Requires -Version 7.0
#Requires -Modules MyTools
~~~

Nhưng `#Requires` không tự cài module, không kiểm tra mọi native executable và không đảm bảo chương trình chạy đúng nghiệp vụ.

### Đừng nhầm mã thoát native

Trong PowerShell, `$LASTEXITCODE` phản ánh mã số của native executable trong những ngữ cảnh có cập nhật nó; `$?` là trạng thái Boolean của PowerShell. Trong Bash, `$?` là exit status số của lệnh/pipeline vừa hoàn thành. Mỗi shell cần cách kiểm tra status riêng.

## 37. Ví dụ tổng hợp: CLI Bash có hai library

Cấu trúc dự kiến:

~~~text
demo-cli/
  bin/
    inspect.sh
  lib/
    logging.sh
    dependencies.sh
~~~

Hợp đồng:

- `--help` không cần jq.
- `--mode text` chỉ cần Bash.
- `--mode json` cần executable jq và kiểm tra status thực tế.
- Stdout chỉ chứa dữ liệu; log qua stderr.
- Không dùng `eval`; giữ đúng argv.
- Tệp lib chỉ khai báo hàm, không tự chạy workflow.

### `lib/logging.sh`

~~~bash
app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}

app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}
~~~

### `lib/dependencies.sh`

~~~bash
app_require_external() {
  if (( $# != 1 )); then
    printf 'Cần một tên executable\n' >&2
    return 2
  fi

  local name=$1
  local path

  if path=$(type -P "$name") && [[ -n "$path" ]]; then
    return 0
  fi

  printf 'Thiếu executable: %s\n' "$name" >&2
  return 127
}
~~~

### `bin/inspect.sh`

~~~bash
#!/usr/bin/env bash
set -u

script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/logging.sh" || exit 1
source "$script_dir/../lib/dependencies.sh" || exit 1

usage() {
  printf 'Usage: %s [--mode text|json] [--help]\n' "$0"
}

main() {
  local mode='text'

  while (( $# > 0 )); do
    case "$1" in
      --mode)
        if (( $# < 2 )); then
          app_log_error 'Thiếu giá trị sau --mode'
          return 2
        fi
        mode=$2
        shift 2
        ;;
      --mode=*)
        mode=${1#--mode=}
        shift
        ;;
      -h|--help)
        usage
        return 0
        ;;
      *)
        app_log_error "Không hỗ trợ đối số: $1"
        return 2
        ;;
    esac
  done

  case "$mode" in
    text)
      app_log_info 'Xuất text'
      printf 'service=demo\n'
      ;;
    json)
      if app_require_external jq; then
        :
      else
        return $?
      fi

      app_log_info 'Xuất JSON'
      if jq -n --arg service 'demo' '{service: $service}'; then
        return 0
      else
        local rc=$?
        app_log_error "jq thất bại: rc=$rc"
        return "$rc"
      fi
      ;;
    *)
      app_log_error "Mode không hợp lệ: $mode"
      return 2
      ;;
  esac
}

if main "$@"; then
  exit 0
else
  rc=$?
  exit "$rc"
fi
~~~

### Gọi script

~~~bash
bash ./bin/inspect.sh --help
bash ./bin/inspect.sh --mode text
bash ./bin/inspect.sh --mode=json
~~~

Nếu jq chưa cài, mode JSON báo lỗi nhưng help/text vẫn chạy.

### Đọc thiết kế

1. Entry point tìm thư viện theo vị trí script.
2. Library không tự chạy workflow lúc source.
3. `main` kiểm tra đối số, điều khiển logic và trả status.
4. Dependency chỉ được kiểm tra khi mode cần nó.
5. Kiểm tra sự hiện diện executable chưa thay thế kiểm tra mã của lệnh jq.
6. Stdout của mode JSON chỉ chứa JSON, log đi stderr.
7. Không ghép input thành command string rồi `eval`.
8. Exit status của `main` được truyền về tiến trình script.

**Giới hạn:** `type -P jq` không chứng minh phiên bản/cấu hình jq phù hợp và không xác minh nguồn gốc binary; workflow production cần thêm kiểm tra nếu đó là yêu cầu.

## 38. Kiểm tra CLI mẫu và mã thoát

| Lời gọi | Kỳ vọng |
| --- | --- |
| `bash ./bin/inspect.sh --help` | In usage, status 0 |
| `bash ./bin/inspect.sh --mode text` | In `service=demo`, status 0 |
| `bash ./bin/inspect.sh --mode=json` | In JSON nếu jq hoạt động |
| `bash ./bin/inspect.sh --mode xml` | Báo lỗi mode, status 2 |
| `bash ./bin/inspect.sh --mode` | Báo thiếu giá trị, status 2 |
| `bash ./bin/inspect.sh --unknown` | Báo option không được hỗ trợ |
| Source `lib/logging.sh` | Hàm được nạp; không chạy toàn bộ CLI |
| Gọi từ working directory khác | Vẫn nạp đúng file nếu bố trí đúng |

Thu status:

~~~bash
bash ./bin/inspect.sh --mode xml
rc=$?

printf 'Exit=%s\n' "$rc"
~~~

Đọc `$?` **ngay sau lệnh cần kiểm tra**. Một `printf` hoặc một phép gán/lệnh tiếp theo có thể cập nhật status.

Tách luồng:

~~~bash
bash ./bin/inspect.sh --mode text > './out.txt' 2> './err.txt'
rc=$?
~~~

Chỉ dùng tệp trong thư mục thực hành riêng: `>` có thể tạo hoặc ghi đè tệp cùng tên.

## 39. Checklist kiểm tra lỗi khi nạp thư viện

Khi script báo thiếu function hay dependency:

1. **Shell nào thực thi?** Bash, POSIX `sh`, Git Bash, PowerShell?
2. File thư viện có nằm ở **đường dẫn thực tế** mà lệnh source sử dụng?
3. Entry point đang ở working directory nào? Có nhầm `PWD` với script directory?
4. Thư viện có lỗi cú pháp, lệnh top-level thất bại hoặc return sớm?
5. Hàm được định nghĩa rồi có bị file khác ghi đè tên?
6. Hàm có thật là Bash function? Xem `declare -F`.
7. Tên command có thật là executable? Xem `type -a`, `type -P`.
8. PATH của CI có khác môi trường terminal không?
9. Function/alias có che executable cùng tên?
10. Binary có chạy được và đúng tính năng/phiên bản không?
11. Lệnh ngoài có lỗi do file, quyền, cấu hình, network hay dữ liệu chứ không phải PATH?
12. Hàm có đang ở pipeline/subshell nên biến không cập nhật caller?
13. Stdout có bị log khi import làm hỏng dữ liệu máy đọc?
14. Error code có bị `local x=$(cmd)` hoặc lệnh cuối thành công che?
15. Có bật `set -e` rồi giả định mọi lỗi nội bộ đều tự dừng?
16. Có dùng `eval` hoặc source dữ liệu không tin cậy?
17. Thư viện có tự ý đổi `IFS`, `PWD`, `PATH`, trap hoặc shell option?
18. Có lộ token/secret khi bật tracing hoặc ghi log?

## 40. Những hiểu lầm thường gặp

| Nhận định / triệu chứng | Thực tế |
| --- | --- |
| “Source chỉ import function.” | Source **thực thi toàn bộ file** ở môi trường hiện tại |
| “Chạy bash lib.sh là nạp hàm.” | Lệnh đó chạy Bash con, hàm không tự xuất hiện ở caller |
| “`local` luôn cô lập tất cả biến.” | Chỉ biến được khai báo theo ngữ nghĩa hàm; Bash có dynamic scoping |
| “`return 1234` trả một số nguyên tùy ý.” | `return` là exit status hữu hạn, không phải kênh dữ liệu |
| “`command -v git` chắc chắn có Git executable.” | Command name có thể là function/alias/builtin |
| “Thấy `git` trong PATH là Git sẽ chạy tốt.” | Còn version, quyền, repo, dependency runtime và dữ liệu |
| “Thư viện có thể bật `set -euo pipefail` thay caller.” | Source có thể thay đổi policy của cả caller |
| “Import guard luôn làm thư viện an toàn.” | Guard không ngăn side effect trước nó, collision và init dở dang |
| “Log ở stdout không sao.” | Có thể làm hỏng JSON/CSV/ID mà caller cần |
| “`local out=$(cmd)` giữ đúng mã lỗi cmd.” | Builtin `local` có thể che status của substitution |
| “`source` khiến hàm sửa được biến ngoài pipeline.” | Vị trí lời gọi vẫn chịu subshell của pipeline |
| “`type -P` kiểm tra binary đáng tin.” | Chỉ tìm path; không xác minh nguồn gốc/nội dung |
| “POSIX `sh` hỗ trợ `BASH_SOURCE` và mảng.” | Không |
| “PowerShell module giống Bash source.” | PowerShell có module scope/export/metadata khác biệt |
| “`Get-Module -ListAvailable` kiểm tra mọi phụ thuộc.” | Chỉ tìm module, không kiểm tra toàn bộ native tools |

## 41. Bài tập thực hành có đáp án

### Bài 1 — Nạp hay chạy?

Tệp `lib/common.sh` chỉ có:

~~~bash
hello() { printf 'hello\n'; }
~~~

So sánh:

~~~bash
bash ./lib/common.sh
source ./lib/common.sh
~~~

**Đáp án:** Cách đầu chạy Bash con; hàm không tự còn ở shell cha. Cách sau nạp hàm vào shell hiện tại để gọi `hello`.

### Bài 2 — Biến global và local

~~~bash
mode=outer

demo() {
  local mode=inner
  printf '%s\n' "$mode"
}

demo
printf '%s\n' "$mode"
~~~

**Đáp án:** In `inner` rồi `outer` vì `local` che biến của caller trong thời gian thực thi hàm.

### Bài 3 — Trả trạng thái kiểm tra

Viết hàm nhận đúng một tham số khác rỗng; trả 2 nếu sai số lượng và 1 nếu rỗng.

**Đáp án:**

~~~bash
require_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

### Bài 4 — Kiểm tra command name

**Yêu cầu:** Kiểm tra tên `git` có thể gọi theo command lookup không.

**Đáp án:**

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'found\n'
else
  printf 'missing\n' >&2
fi
~~~

### Bài 5 — Executable thay cho function

**Yêu cầu:** Tìm đường dẫn executable `git` trong Bash.

**Đáp án:**

~~~bash
if path=$(type -P git); then
  printf '%s\n' "$path"
else
  printf 'missing executable\n' >&2
fi
~~~

Kết quả chưa xác minh nguồn gốc file.

### Bài 6 — Giữ argv

Vì sao `"$@"` tốt hơn `$*` cho wrapper?

**Đáp án:** `"$@"` giữ ranh giới từng đối số, bao gồm khoảng trắng, wildcard và đối số rỗng; `$*` không quote có thể split/glob sai.

### Bài 7 — `local` che lỗi

~~~bash
f() {
  local output=$(false)
  printf '%s\n' "$?"
}
f
~~~

**Đáp án:** Thường in `0` do `local` thành công. Tách khai báo và gán rồi kiểm tra status của substitution.

### Bài 8 — Nạp từ thư mục khác

**Yêu cầu:** `bin/run.sh` cần nạp `lib/common.sh` cùng cấp với `bin`.

**Đáp án:**

~~~bash
script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/common.sh"
~~~

Cần quy ước rõ việc xử lý symlink nếu triển khai phức tạp.

### Bài 9 — Phụ thuộc tùy chọn

**Câu hỏi:** CLI có mode text và JSON. Có nên bắt buộc jq trước khi in `--help`?

**Đáp án:** Không cần nếu help/text không dùng jq. Kiểm tra jq **khi chạy mode JSON**, trừ khi quy trình preflight yêu cầu tất cả tools.

### Bài 10 — `set -e`

**Câu hỏi:** Có nên dựa vào `set -e` để mọi lệnh trong hàm tự dừng khi lời gọi hàm nằm trong `if`?

**Đáp án:** Không. `errexit` có ngoại lệ theo ngữ cảnh; hàm nên kiểm tra trạng thái của những bước bắt buộc một cách tường minh.

### Bài 11 — Hàm trong pipeline

~~~bash
counter=0
inc() { counter=$((counter + 1)); }

printf '%s\n' a b | while read -r line; do inc; done
printf '%s\n' "$counter"
~~~

**Đáp án:** Trong Bash mặc định thông dụng, in `0`; loop chạy ở subshell environment của pipeline. Source hàm không làm đổi quy tắc scope.

### Bài 12 — POSIX `sh`

**Yêu cầu:** Dùng cú pháp portable để nạp file thư viện.

**Đáp án:**

~~~sh
. ./lib/common.sh
~~~

Không mặc định POSIX `sh` có `source`, `local`, `BASH_SOURCE` hay `declare -F`.

### Bài 13 — PowerShell dot-sourcing

Hai cách:

~~~powershell
& .\helpers.ps1
. .\helpers.ps1
~~~

**Đáp án:** `&` gọi script; `.` với khoảng trắng **dot-source** vào current scope, giúp những định nghĩa hàm/biến tồn tại theo quy tắc PowerShell. Dot-source chỉ code đáng tin cậy.

### Bài 14 — PowerShell module discovery

**Yêu cầu:** Kiểm tra module `MyTools` có thể tìm thấy và import có xử lý lỗi.

**Đáp án:**

~~~powershell
$found = Get-Module -ListAvailable -Name 'MyTools'

if ($null -eq $found) {
    throw 'Module không tồn tại'
}

Import-Module 'MyTools' -ErrorAction Stop
~~~

### Bài 15 — Code ít trùng lặp hơn có luôn tốt hơn?

**Câu hỏi:** Một script 30 dòng có hai hàm nhỏ, chỉ chạy một lần và không được project khác dùng. Có cần tách ba library không?

**Đáp án:** Không. Việc tách nên phục vụ **rõ trách nhiệm, kiểm thử và tái sử dụng**, không phải một quy tắc “càng nhiều file càng chuyên nghiệp”.

## 42. Checklist trước khi dùng trong CI

- [ ] Mỗi hàm có **một trách nhiệm** và hợp đồng tham số rõ.
- [ ] Tôi phân biệt **source** với **chạy Bash con**.
- [ ] Library được nạp qua đường dẫn ổn định, không lệ thuộc current working directory.
- [ ] Tôi không dùng `$0` để xác định file library Bash đang source.
- [ ] Mọi đối số động được quote, dùng `"$@"` hoặc array.
- [ ] Biến tạm dùng `local` khi phù hợp, không dựa ngầm vào dynamic scoping.
- [ ] Tôi không dùng `return` để truyền dữ liệu tùy ý.
- [ ] Log và error ra stderr, stdout giữ đúng định dạng dữ liệu.
- [ ] Mã lỗi của command substitution và chương trình ngoài được kiểm tra ngay.
- [ ] Không dùng `local x=$(cmd)` khi cần status của cmd.
- [ ] Library không tự `exit`, `cd`, đổi `IFS`, `PATH`, strict mode hoặc global `trap` khi import.
- [ ] Tôi nắm rõ quy tắc import guard và xung đột tên hàm.
- [ ] Thư viện không có vòng source dependency không kiểm soát.
- [ ] Tôi phân biệt `command -v`, `declare -F` và `type -P`.
- [ ] Tôi chỉ kiểm tra tool **optional** khi feature cần dùng, nếu đó là hợp đồng.
- [ ] Tôi kiểm tra version/feature nếu sự hiện diện tên lệnh là chưa đủ.
- [ ] Tôi không chạy executable hoặc source library từ nơi không tin cậy.
- [ ] Tôi biết các hàm chạy trong pipeline có thể mất thay đổi biến ở shell cha.
- [ ] Tôi đã thử thiếu phụ thuộc, input rỗng, path có khoảng trắng và chương trình ngoài lỗi.
- [ ] Tôi biết rõ interpreter đích là Bash, POSIX sh hay PowerShell.
- [ ] Tôi không in secret trong log hoặc trace.

## 43. Ghi nhớ

**Hàm Bash là đơn vị tái sử dụng logic; thư viện Bash là tệp định nghĩa hàm được nạp qua `source` hoặc `.` vào môi trường shell hiện tại.** Source khác với `bash file.sh`: nó có thể thay đổi trực tiếp trạng thái caller. Vì vậy library nên **ít tác dụng phụ khi import**, tên hàm có prefix rõ, dùng `local` cho biến tạm, truyền tham số qua `"$@"` và phân biệt kết quả stdout với thông báo stderr.

**Kiểm tra phụ thuộc phải trả lời đúng câu hỏi.** `command -v` xác định command name có thể được shell tìm thấy, nhưng tên ấy có thể là alias/function/builtin. `declare -F` kiểm tra Bash function; `type -P` tìm executable trên PATH. Sự hiện diện của một tool không tự đảm bảo **phiên bản, khả năng chạy, quyền, nguồn gốc hay kết quả nghiệp vụ**. Hãy kiểm tra theo đúng tính năng được chọn và xử lý exit status của thao tác thật.

Tách **entry point**, **library** và **tests** giúp automation đáng tin hơn khi mỗi thành phần có trách nhiệm rõ. Bash `source`, POSIX `.`, PowerShell dot-sourcing và module PowerShell có những quy tắc scope khác nhau; không chép máy móc giữa các shell. Một thư viện được tổ chức tốt phải cho caller biết **cần phụ thuộc nào, nhận đối số gì, trả dữ liệu ra đâu, thay đổi trạng thái nào và thất bại như thế nào**.
