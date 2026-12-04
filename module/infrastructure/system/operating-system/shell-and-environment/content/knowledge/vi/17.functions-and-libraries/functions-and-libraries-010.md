# Chọn hàm thay cho alias khi cần xử lý tham số

Trong Bash, một alias rất tiện để viết ngắn lệnh hay dùng:

```bash
alias ll='ls -l'
```

Sau khi alias được khai báo và mở rộng trong môi trường phù hợp, gõ `ll /tmp` thường tương đương với `ls -l /tmp`. Nhưng nếu bạn muốn tạo một lệnh có **tham số bắt buộc, giá trị mặc định, kiểm tra đầu vào, thông báo lỗi, nhiều nhánh và mã thoát rõ ràng**, alias nhanh chóng trở nên khó kiểm soát. Khi đó, **shell function (hàm shell)** là lựa chọn thích hợp hơn:

```bash
greet() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: greet NAME\n' >&2
    return 2
  fi
  printf 'Xin chào, %s!\n' "$1"
}

greet 'Minh An'
```

Ví dụ trên nhận đúng một đối số, giữ nguyên khoảng trắng trong tên và từ chối cách gọi thiếu/thừa tham số. Alias không có cơ chế đối số riêng tương đương với `$1`, `$2` và `"$@"` của một function.

Trong chương **Hàm và thư viện** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích khi nào nên giữ alias cho thao tác tương tác đơn giản, khi nào nên chuyển sang function, cách sử dụng đúng tham số và trạng thái trong Bash/POSIX `sh`, và cách đối chiếu với PowerShell, CMD. Kiến thức hỗ trợ mục tiêu làm chủ shell, PATH, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát để tự động hóa công việc an toàn, dễ kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả cơ chế **alias expansion** của Bash và phân biệt nó với một lời gọi function.
- Giải thích vì sao **alias không có danh sách tham số riêng** và vì sao `$1` trong một chuỗi alias không có nghĩa là “đối số đầu tiên của alias”.
- Chọn alias cho **viết tắt một lệnh cố định** và function cho **xử lý tham số, kiểm tra, nhánh điều kiện, trạng thái, tái sử dụng**.
- Viết function nhận `$#`, `$1`, `$2`, `"$@"`, dùng `shift` hoặc `case` khi cần.
- Giữ ranh giới đối số và giá trị chứa khoảng trắng, ký tự đặc biệt, chuỗi rỗng bằng quoting đúng.
- Dùng `local` trong Bash một cách có chủ đích và không vô tình làm mất exit status.
- Biết các giới hạn của alias trong Bash tương tác/script, cũng như phạm vi của function khi source hay thực thi script.
- Phân biệt alias/function trong PowerShell với `doskey` macro trong CMD.
- Tạo và kiểm thử một function có hợp đồng đầu vào/đầu ra rõ ràng mà không sửa dữ liệu thật.

## 2. Hai cơ chế khác nhau: thay thế từ và gọi hàm

Trong **Bash**, alias thường là một ánh xạ từ **tên lệnh** sang một chuỗi văn bản mà shell xem xét trong giai đoạn đọc/phân tích lệnh. Function lại là một **định nghĩa lệnh** với phần thân được thực thi khi gọi; ở mỗi lần gọi, shell gán một tập tham số vị trí mới cho function.

```text
ALIAS (trong Bash)

  Người dùng gõ:    ll -a /tmp
                         │
             Bash mở rộng tên ll
                         ▼
               ls -l -a /tmp
                 (lời gọi lệnh)


FUNCTION

  Người dùng gõ:    show /tmp
                         │
                  Gọi hàm show
                         ▼
               Trong hàm: $# = 1
                         $1 = /tmp
               Kiểm tra → xử lý → return
```

| Tiêu chí | Alias Bash | Function Bash |
| --- | --- | --- |
| Mục đích chính | Tên ngắn cho lệnh/cụm từ cố định | Tạo lệnh tái sử dụng có logic |
| Đối số riêng | **Không có** `$1`, `$2` riêng cho alias | Có `$#`, `$1`, `$2`, `"$@"` riêng tại mỗi lời gọi |
| Giá trị mặc định và kiểm tra | Khó diễn đạt, dễ thành mẹo phụ thuộc parse | Viết trực tiếp với `if`, `case`, `shift` |
| Nhiều lệnh/nhánh | Dễ khó đọc và khó quản lý | Định nghĩa rõ bằng `{ ...; }` |
| Mã thoát | Theo lệnh/danh sách sau mở rộng | Chủ động `return` mã; nếu không, theo trạng thái của lệnh cuối |
| Dùng trong script | Bash không tương tác **mặc định không mở rộng alias** | Function được định nghĩa trong script có thể được gọi bình thường |
| Phạm vi | Bảng alias của môi trường shell hiện tại | Bảng function của môi trường shell hiện tại |
| Debug và bảo trì | Chuỗi mở rộng dễ gây bất ngờ | Có thể xem định nghĩa, kiểm thử theo input/output |

**Cần phân biệt:** alias **vẫn có thể đứng trước các đối số người dùng gõ**. Trong `ll /tmp`, `/tmp` là đối số của `ls` sau khi alias được mở rộng. Điều alias thiếu là **một cơ chế nhận, đặt tên, kiểm tra và thay đổi vị trí các đối số theo từng lần gọi**.

## 3. Alias phù hợp với điều gì?

Các trường hợp hợp lý khi dùng Bash alias:

```bash
alias ll='ls -l'
alias la='ls -A'
alias gs='git status'
```

Trong shell tương tác có alias expansion, `ll .` gọi `ls -l .`; `gs --short` gọi `git status --short`. Những đối số thêm sau tên alias **tiếp tục thuộc lời gọi chương trình thực**. Đây là mẫu ngắn, dễ hiểu.

Alias đặc biệt hợp với:

- Tên ngắn cho một lệnh bạn **gõ thường xuyên** trong terminal.
- Bộ tùy chọn **cố định**, không cần xét giá trị từng đối số.
- Tùy chỉnh trải nghiệm cá nhân ở `.bashrc` hoặc cấu hình tương tác tương ứng.

Alias không phù hợp khi logic cần “nếu thiếu đối số thì dùng thư mục mặc định”, “nếu là đường dẫn thì kiểm tra tồn tại”, “đổi thứ tự tham số”, “in Usage nếu sai”, hoặc “trả mã lỗi nghiệp vụ riêng”.

### 3.1. Alias không có `$1` thuộc riêng mình

**Ví dụ không nên dùng:**

```bash
alias greeting='printf "Xin chào %s\n" "$1"'
```

Lệnh `greeting 'Minh An'` **không tạo phạm vi tham số của alias**. Biểu thức `$1` trong chuỗi thay thế, nếu được mở rộng khi thực thi, thuộc **ngữ cảnh shell hoặc hàm bao quanh**, không tự nhận giá trị `'Minh An'`. Trong một shell tương tác bình thường, `$1` có thể rỗng hoặc mang giá trị hoàn toàn khác; đối số `'Minh An'` vẫn có thể bị chuyển tiếp vào lệnh đã mở rộng theo cách không mong muốn.

Hãy viết function:

```bash
greeting() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: greeting NAME\n' >&2
    return 2
  fi

  printf 'Xin chào %s\n' "$1"
}

greeting 'Minh An'
```

Trong function, `$#` phản ánh số đối số **của lời gọi function**, còn `"$1"` là đối số đầu tiên, giữ nguyên chuỗi có khoảng trắng.

### 3.2. Alias dễ trở thành chuỗi mã khó đọc

Không nên biến một alias thành một đoạn script thu nhỏ:

```bash
# Khó bảo trì, phụ thuộc ngữ cảnh mở rộng alias:
alias complex='some_command | other_command; printf "done\n"'
```

Với yêu cầu có nhiều bước, cần kiểm tra kết quả từng bước và phát lỗi rõ, một function có tên mô tả mục đích là lựa chọn phù hợp:

```bash
run_report() {
  if ! command -v some_command >/dev/null 2>&1; then
    printf 'error: chưa có some_command\n' >&2
    return 127
  fi

  some_command "$@"
}
```

`some_command` là tên minh họa, không phải chương trình yêu cầu bạn chạy. Function trên cũng cho thấy **kiểm tra sự tồn tại là một bước**, còn `"$@"` giữ nguyên các đối số khi chuyển tiếp. Khi triển khai thật, cần xác định cách phát hiện lỗi thực thi/đầu ra của chương trình được gọi.

## 4. Alias expansion diễn ra khi Bash đọc cú pháp

Một bẫy trong Bash: alias được mở rộng **khi Bash đọc một lệnh**, không phải như gọi hàm tại thời điểm chạy.

```bash
alias demo='printf "alias demo\n"'
demo
```

Trong **Bash tương tác**, ví dụ trên thường hoạt động. Nhưng Bash **không tương tác** mặc định không mở rộng alias, trừ khi bật `shopt -s expand_aliases`. Ngay cả sau khi bật, alias phải được **định nghĩa trước thời điểm shell đọc lệnh sử dụng**.

```bash
shopt -s expand_aliases  # Chỉ Bash
alias demo='printf "alias demo\n"'
demo
```

Đoạn này minh họa cấu hình; trong script thực tế, **không nên phụ thuộc alias** để tạo API/logic chính, vì cách Bash đọc và phân tích các khối lệnh có thể khiến lời gọi nhìn thấy alias ở thời điểm khác bạn dự đoán.

### 4.1. Định nghĩa rồi dùng alias trong cùng một compound command

Ví dụ:

```bash
if true; then
  alias hello='printf "hello\n"'
  hello
fi
```

Khi Bash đọc toàn bộ compound command trước khi thực thi, dòng `hello` có thể **chưa được alias expansion nhận ra**, vì alias chỉ được tạo lúc phần thân bắt đầu chạy. Đây là lý do alias không phải cơ chế đáng tin cậy cho logic function hoặc script.

Với function được định nghĩa trước khi sử dụng trong quá trình thực thi:

```bash
hello() { printf 'hello\n'; }

if true; then
  hello
fi
```

Hàm được tra cứu và gọi như một lệnh lúc thực thi, không chịu cùng vấn đề “alias chưa tồn tại ở lúc parse”.

### 4.2. Alias không mở rộng mọi từ tùy ý

Bash chủ yếu xét alias ở **vị trí tên lệnh** trong cú pháp thích hợp, không phải tìm và thay toàn bộ những từ trùng tên trong một chuỗi văn bản hay trong dấu nháy. Có một số quy tắc bổ sung, như alias value kết thúc bằng khoảng trắng có thể khiến từ tiếp theo được xem xét alias expansion; đây là hành vi chuyên biệt, **không nên dùng làm API tham số**.

Tránh suy rằng:

```bash
printf '%s\n' ll
```

sẽ tự đổi chữ `ll` bên trong đối số thành `ls -l`. Đây là dữ liệu truyền cho `printf`, không phải một lệnh `ll` cần được phân giải.

## 5. Function: đối số vị trí thuộc lời gọi hàm

Cú pháp function tương thích POSIX `sh` và Bash là:

```sh
function_name() {
  # các lệnh thực thi
  :
}
```

Dấu `{ ...; }` chứa phần thân; dấu `:` là lệnh không làm gì, trả thành công. Dạng từ khóa `function name { ...; }` cũng tồn tại trong Bash nhưng **không phải cú pháp bắt buộc của POSIX `sh`**.

Các tham số đặc biệt trong function:

| Cú pháp | Ý nghĩa trong function |
| --- | --- |
| `$#` | Số đối số được truyền vào lời gọi function |
| `$1`, `$2`, ... | Đối số thứ nhất, thứ hai... |
| `"$@"` | Mỗi đối số được giữ **thành một phần tử riêng** |
| `"$*"` | Gộp tất cả đối số thành **một chuỗi**, thường nối bằng ký tự đầu của `IFS` |
| `$?` | Trạng thái của lệnh hoặc pipeline vừa hoàn thành gần nhất |
| `shift` | Bỏ đối số đầu, dịch các đối số còn lại về phía trước |

### 5.1. Kiểm tra số đối số trước khi đọc `$1`

```bash
repeat_twice() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: repeat_twice TEXT\n' >&2
    return 2
  fi

  printf '%s\n' "$1" "$1"
}

repeat_twice 'hai từ'
```

Kết quả:

```text
hai từ
hai từ
```

Nếu đang dùng `set -u` (*nounset*) và bạn đọc `$1` khi function không nhận đối số, Bash có thể báo biến chưa được gán. Vì thế **kiểm tra `$#` trước**, hoặc sử dụng `${1-}` khi muốn cung cấp giá trị mặc định rõ ràng.

### 5.2. Giá trị mặc định khi thiếu đối số

```bash
greet_default() {
  if [ "$#" -gt 1 ]; then
    printf 'Usage: greet_default [NAME]\n' >&2
    return 2
  fi

  name=${1-'bạn'}
  printf 'Xin chào, %s\n' "$name"
}

greet_default
greet_default 'Hà Nội'
```

Trong biểu thức `${1-'bạn'}`, giá trị mặc định dùng khi `$1` **không được đặt**. Nếu đối số được truyền là chuỗi rỗng (`''`), chuỗi rỗng vẫn được giữ. Nếu muốn cả chuỗi rỗng cũng lấy default, có thể dùng `${1:-bạn}`, nhưng đó là **hợp đồng khác** và cần được công bố rõ.

### 5.3. Function có thể trả dữ liệu và trạng thái riêng biệt

```bash
double_number() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: double_number INTEGER\n' >&2
    return 2
  fi

  case "$1" in
    ''|*[!0-9]*)
      printf 'error: chỉ nhận số nguyên không âm\n' >&2
      return 2
      ;;
  esac

  # Bash: 10# yêu cầu diễn giải chuỗi chữ số theo cơ số 10, kể cả 08.
  printf '%s\n' "$(( 2 * 10#$1 ))"
}
```

Hàm in kết quả trên **stdout** và dùng `return` để biểu thị **thành công/thất bại**. `10#` là cú pháp **riêng của Bash** giúp số như `08` không bị hiểu theo quy tắc cơ số tám. Ví dụ vẫn chỉ minh họa; khi xử lý số quá lớn, Bash arithmetic có thể bị tràn số, nên cần giới hạn miền giá trị hoặc dùng công cụ số học phù hợp trước khi đưa vào production.

**Không dùng `return 1234` để “trả giá trị tính toán 1234”**: mã thoát của shell có phạm vi/ý nghĩa khác với dữ liệu và trên nhiều hệ chỉ được lưu trong phạm vi 0–255. Dữ liệu số có thể lớn, chuỗi có thể chứa Unicode; hãy in dữ liệu trên stdout hoặc sử dụng cấu trúc dữ liệu/phạm vi thích hợp.

## 6. Quoting: lý do function hữu ích hơn một chuỗi alias

Khi làm việc với tham số tùy ý, **ranh giới của từng argument** là thông tin cần được giữ. Giả sử bạn nhận:

```text
Đối số 1:  "tệp có dấu cách.txt"
Đối số 2:  ""
Đối số 3:  "-n"
```

Trong Bash:

```bash
show_args() {
  local index=0
  local arg

  for arg in "$@"; do
    index=$((index + 1))
    printf 'arg[%d]=<%s>\n' "$index" "$arg"
  done
}

show_args 'tệp có dấu cách.txt' '' '-n'
```

Kết quả:

```text
arg[1]=<tệp có dấu cách.txt>
arg[2]=<>
arg[3]=<-n>
```

`"$@"` được mở rộng thành **một từ cho mỗi đối số**, giữ cả đối số rỗng. Ngược lại:

```bash
# KHÔNG an toàn để chuyển tiếp nguyên vẹn danh sách đối số:
some_program $@
some_program "$*"
```

Ở dạng không quote, `$@` có thể chịu **word splitting** và **pathname expansion**. Ở dạng `"$*"`, mọi đối số bị gộp thành một từ. Cả hai không thể thay thế cho `"$@"` nếu mục tiêu là giữ nguyên danh sách đối số.

### 6.1. Wrapper function chuyển tiếp argument

```bash
list_detailed() {
  command ls -l -- "$@"
}

list_detailed .
```

Đây là một ví dụ Bash trên hệ có `ls` hỗ trợ `--`; `command` là builtin giúp bỏ qua **function cùng tên** khi tra cứu lệnh thực. Tuy nhiên, `command ls` vẫn có thể tìm executable theo `PATH`: nó không khóa đường dẫn hay đảm bảo binary đáng tin. Trên môi trường BSD/GNU khác nhau, cần kiểm tra tùy chọn mà tiện ích hỗ trợ.

**Lưu ý:** nếu wrapper chỉ thêm `-l` và không cần validate, một alias `alias ll='ls -l'` có thể đã đủ cho thao tác cá nhân. Function trở nên cần thiết khi bạn muốn **chặn đối số nguy hiểm, biến đổi đầu vào, chọn nhánh hoặc trả mã lỗi riêng**.

### 6.2. Bẫy `eval`

Không nên tạo một chuỗi lệnh bằng cách nối đối số rồi gọi `eval`:

```bash
# KHÔNG LÀM với dữ liệu không đáng tin:
eval "grep -F $pattern $file"
```

`eval` khiến nội dung biến được shell **phân tích lại như cú pháp**, có thể biến dữ liệu thành lệnh, redirection hoặc command substitution. Function không cần `eval` để nhận tham số:

```bash
grep -F -n -e "$pattern" -- "$file"
```

Với tiện ích `grep` hỗ trợ `--` như GNU/BSD grep, `-e` giúp mẫu bắt đầu bằng `-` vẫn được xem là **mẫu tìm kiếm**, còn `--` giúp tên file bắt đầu bằng `-` không bị hiểu là option. Việc dùng `--` không được hỗ trợ giống nhau ở mọi tiện ích POSIX/BusyBox; hãy xác nhận nếu script chạy ở hệ tối giản.

## 7. Function có thể kiểm tra, chuẩn hóa và định tuyến tham số

Chọn function khi lời gọi cần đưa ra quyết định dựa trên **giá trị** hoặc **số lượng** tham số.

### 7.1. Kiểm tra tham số bắt buộc

```bash
print_prefix() {
  if [ "$#" -ne 2 ]; then
    printf 'Usage: print_prefix PREFIX VALUE\n' >&2
    return 2
  fi

  printf '%s: %s\n' "$1" "$2"
}

print_prefix 'service' 'api worker'
```

Kết quả: `service: api worker`.

Alias có thể thay một tên lệnh thành `printf`, nhưng không có nơi riêng để hỏi **“người gọi đã đưa đúng hai đối số chưa?”** rồi đưa ra thông báo Usage với trạng thái `2`.

### 7.2. Chấp nhận nhiều đối số và dùng `shift`

```bash
prefix_each() {
  if [ "$#" -lt 2 ]; then
    printf 'Usage: prefix_each PREFIX ITEM...\n' >&2
    return 2
  fi

  local prefix=$1
  shift

  local item
  for item in "$@"; do
    printf '%s: <%s>\n' "$prefix" "$item"
  done
}

prefix_each LOG 'mục một' '' '-flag'
```

Kết quả:

```text
LOG: <mục một>
LOG: <>
LOG: <-flag>
```

`shift` bỏ đối số đầu sau khi đã lưu thành `prefix`, để `"$@"` chỉ còn danh sách ITEM. Function có thể nhận một prefix và **số lượng ITEM tùy ý** mà vẫn giữ ranh giới đối số.

### 7.3. Nhận option bằng `case`

```bash
say() {
  local mode=normal

  case "${1-}" in
    -u|--upper)
      mode=upper
      shift
      ;;
    -h|--help)
      printf 'Usage: say [-u|--upper] TEXT\n'
      return 0
      ;;
  esac

  if [ "$#" -ne 1 ]; then
    printf 'Usage: say [-u|--upper] TEXT\n' >&2
    return 2
  fi

  if [[ $mode == upper ]]; then
    # Chỉ đổi a-z ASCII bằng tr; không phải Unicode uppercasing tổng quát.
    printf '%s\n' "$1" | LC_ALL=C tr 'abcdefghijklmnopqrstuvwxyz' 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  else
    printf '%s\n' "$1"
  fi
}

say 'hello world'
say -u 'hello world'
```

Function có thể **đọc option, thay đổi hành vi và kiểm tra số lượng đối số**. Aliases không có cơ chế parser này. Ví dụ chỉ nhận `-u`/`--upper` ở vị trí đầu; nếu cần nhiều option, thứ tự linh hoạt, `--` hoặc giá trị tùy chọn, phải thiết kế parser đầy đủ hơn.

### 7.4. `getopts` khi có nhiều option ngắn

Trong shell POSIX/Bash, `getopts` giúp phân tích **short options** của function hoặc script:

```bash
show_n_times() {
  local OPTIND=1
  local option count=1

  while getopts ':n:' option; do
    case "$option" in
      n) count=$OPTARG ;;
      :) printf 'error: -%s cần giá trị\n' "$OPTARG" >&2; return 2 ;;
      ?) printf 'error: option -%s không hợp lệ\n' "$OPTARG" >&2; return 2 ;;
    esac
  done
  shift "$((OPTIND - 1))"

  if [[ $count != 1 && $count != 2 ]] || (( $# != 1 )); then
    printf 'Usage: show_n_times [-n 1|2] TEXT\n' >&2
    return 2
  fi

  local i
  for ((i=0; i<count; i++)); do
    printf '%s\n' "$1"
  done
}

show_n_times -n 2 'xin chào'
```

`local OPTIND=1` là cách **riêng của Bash** để mỗi lần gọi function bắt đầu parse từ đầu, tránh chia sẻ trạng thái `OPTIND` với caller. `getopts` chủ yếu xử lý short options; nó **không tự hỗ trợ** cú pháp dài `--format` như một parser GNU đầy đủ. Ví dụ chấp nhận hai giá trị `1`/`2` và một TEXT, không phải hệ parser số nguyên tổng quát.

## 8. Ví dụ hoàn chỉnh: function tìm chuỗi trong tệp

Giả sử muốn định nghĩa một lệnh nhận đúng **hai tham số**:

```text
search_text PATTERN FILE
```

Yêu cầu:

- PATTERN không rỗng; tìm **chuỗi cố định**, không diễn giải như regex.
- FILE là đường dẫn một tệp văn bản đọc được; chấp nhận khoảng trắng và tên bắt đầu bằng dấu `-`.
- In các dòng khớp kèm số dòng trên **stdout**; không in “Đang tìm...” vào luồng kết quả.
- In Usage/lỗi trên **stderr**.
- Trả `0` khi có dòng khớp, `1` khi không có dòng khớp, `2` cho lỗi dùng sai đối số hoặc đầu vào không hợp lệ; lỗi `grep` khác phải được giữ lại để caller chẩn đoán.

### 8.1. Function Bash

```bash
search_text() {
  local pattern file status

  if (( $# != 2 )); then
    printf 'Usage: search_text PATTERN FILE\n' >&2
    return 2
  fi

  pattern=$1
  file=$2

  if [[ -z $pattern ]]; then
    printf 'error: PATTERN không được rỗng\n' >&2
    return 2
  fi

  if [[ ! -f $file ]]; then
    printf 'error: FILE không phải tệp hiện có: %s\n' "$file" >&2
    return 2
  fi

  # GNU/BSD grep: -e bảo vệ mẫu bắt đầu bằng -, -- kết thúc options.
  grep -F -n -e "$pattern" -- "$file"
  status=$?

  case "$status" in
    0|1) return "$status" ;;
    *)
      printf 'error: grep thất bại (mã %s)\n' "$status" >&2
      return "$status"
      ;;
  esac
}
```

**Điểm thiết kế quan trọng:**

1. `local` khai báo biến **trước khi chạy** `grep`, nên không che trạng thái từ chương trình ngoài.
2. `"$pattern"` và `"$file"` giữ nguyên khoảng trắng, wildcard và ký tự đặc biệt trong mỗi đối số.
3. `-F` tìm chuỗi cố định; `-e "$pattern"` cho phép PATTERN bắt đầu bằng dấu `-`.
4. `-- "$file"` bảo vệ đường dẫn bắt đầu bằng `-` khi bản `grep` hỗ trợ `--`.
5. `[[ -f $file ]]` chỉ là **kiểm tra sơ bộ**. File có thể thay đổi, biến mất hoặc không đọc được trước khi `grep` mở; vì vậy phải giữ và xử lý **mã lỗi thực của grep**.
6. Không “nuốt” `grep` exit `1`: **không có dòng khớp** là một trạng thái hữu ích cho caller.
7. Thông điệp lỗi ra stderr; stdout dành cho `N:line` của grep.

Khi cần chạy trên `sh`/grep POSIX tối giản, **không sao chép nguyên ví dụ**: `local`, `[[...]]`, `((...))` thuộc Bash, còn hỗ trợ `--` của công cụ ngoài phải kiểm tra. Chọn runtime theo hợp đồng thay vì giả vờ tất cả shell và grep tương đương.

### 8.2. Thực hành chỉ trên thư mục tạm

Ví dụ dưới đây giả sử `search_text` đã được định nghĩa trong Bash hiện tại. Nó tạo **tệp dữ liệu thử** trong thư mục mới:

```bash
(
  tmp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$tmp"' EXIT

  file="$tmp/log ví dụ.txt"
  printf '%s\n' \
    'INFO api ready' \
    'ERROR api timeout' \
    'ERROR worker disk' > "$file"

  printf '%s\n' '--- Có kết quả ---'
  search_text 'ERROR' "$file"

  printf '%s\n' '--- Không có kết quả ---'
  if search_text 'CRITICAL' "$file"; then
    printf 'Có dòng khớp\n'
  else
    status=$?
    if (( status == 1 )); then
      printf 'Không có dòng khớp\n'
    else
      printf 'Lỗi tìm kiếm: %s\n' "$status" >&2
    fi
  fi
)
```

Kết quả điển hình:

```text
--- Có kết quả ---
2:ERROR api timeout
3:ERROR worker disk
--- Không có kết quả ---
Không có dòng khớp
```

`mktemp -d` và `trap` dùng để **tránh sửa tệp dự án**; chỉ chạy ví dụ trong môi trường hỗ trợ lệnh tương ứng và sau khi đã kiểm tra đoạn code. `search_text` là **function được định nghĩa trong phiên shell**, nên nó có thể được gọi trong subshell `(...)` được tạo từ chính shell đó.

### 8.3. Bảo toàn exit status sau khi ghi log

Không viết:

```bash
search_text 'ERROR' "$file"
printf 'Đã tìm xong\n' >&2
status=$?  # Mã của printf, không còn là mã của search_text.
```

Hãy chụp mã ngay:

```bash
search_text 'ERROR' "$file"
status=$?
printf 'search_text trả mã %s\n' "$status" >&2
```

Trong script bật `set -e`, một lệnh trả `1` có thể làm script thoát nếu nằm ngoài ngữ cảnh xử lý lỗi; dùng mẫu `if search_text ...; then ... else status=$?; ... fi` khi `1` là một nhánh dữ liệu được dự kiến.

## 9. Phạm vi biến, tác dụng phụ và `local` trong Bash

Alias và function được lưu trong **môi trường shell** nhưng function còn có thể tạo biến, thay thư mục hiện tại, sửa `PATH` hoặc thay trạng thái shell:

```bash
change_here() {
  cd -- "$1" || return
}
```

Khi gọi function trong **shell hiện tại**, `cd` làm thay đổi working directory của chính shell gọi nó. Điều này có thể được mong muốn (ví dụ một shortcut chuyển thư mục), nhưng cần ghi rõ trong hợp đồng vì gọi một chương trình ngoài thông thường **không thể đổi thư mục làm việc của tiến trình cha**.

### 9.1. `local` để tránh ghi đè biến caller

Trong Bash:

```bash
name='outside'

show_local() {
  local name='inside'
  printf 'Trong hàm: %s\n' "$name"
}

show_local
printf 'Ngoài hàm: %s\n' "$name"
```

Kết quả:

```text
Trong hàm: inside
Ngoài hàm: outside
```

`local` trong Bash cho phép tên biến dùng trong function không vô tình ghi đè biến đồng tên của caller. Nhưng Bash có **dynamic scoping** đối với biến `local`: function được gọi lồng bên trong có thể nhìn thấy biến cục bộ của caller nếu không có biến che khuất. Vì vậy `local` không đồng nghĩa cơ chế lexical scope của mọi ngôn ngữ lập trình.

**Lưu ý portability:** POSIX `sh` không bắt buộc có `local`; nếu viết thư viện thực sự portable, tránh dựa vào `local` hoặc kiểm tra implementation của shell đích.

### 9.2. Cẩn thận với `local output=$(command)`

Một bẫy Bash:

```bash
bad() {
  local result=$(false)
  printf 'status=%s\n' "$?"
}
```

`false` thất bại trong command substitution, nhưng `local` là một builtin có thể trả thành công, **che mất exit status** của lệnh cần kiểm tra.

Sửa:

```bash
good() {
  local result status

  result=$(false)
  status=$?

  printf 'status=%s\n' "$status"
  return "$status"
}
```

Nếu caller có `set -e`, lệnh `result=$(false)` độc lập có thể làm script thoát trước khi lấy mã. Khi lỗi là tình huống dự kiến, đặt phép gán trong điều kiện `if result=$(some_command); then ... else status=$?; ... fi` để xử lý đúng ngữ cảnh.

### 9.3. Không trộn dữ liệu và thông báo debug

```bash
get_value() {
  printf 'debug: bắt đầu\n' >&2
  printf '%s\n' 'value'
}
```

Nếu caller dùng:

```bash
value=$(get_value)
```

thì `value` chỉ thu **stdout** (`value`), trong khi debug được gửi sang stderr. Nếu debug được in ra stdout, nó sẽ trở thành một phần giá trị trong command substitution, khiến những phép so sánh theo dữ liệu bị sai.

**Nguyên tắc:** function như một API nhỏ cần công bố rõ dữ liệu trả qua stdout, lỗi/chẩn đoán qua stderr và mã thoát qua `return`.

## 10. Function và tham số trong script không tương tác

Trong một Bash script, function được định nghĩa **trước khi sử dụng** là cách tái sử dụng ổn định, không cần dựa vào alias expansion:

```bash
#!/usr/bin/env bash

print_summary() {
  if (( $# != 1 )); then
    printf 'Usage: print_summary TEXT\n' >&2
    return 2
  fi
  printf 'summary=<%s>\n' "$1"
}

print_summary 'job completed'
```

Script chạy bằng:

```bash
bash ./summary.sh
```

thường có thể gọi function bình thường vì Bash đọc và thực thi định nghĩa function trong script. Với alias trong script, Bash **mặc định không mở rộng alias khi không tương tác**; ngay cả khi dùng `shopt -s expand_aliases`, hiệu ứng “đọc trước, chạy sau” có thể gây bất ngờ trong các block/hàm.

### 10.1. Định nghĩa function có tồn tại trong tiến trình con không?

Thông thường, function được khai báo trong một phiên Bash **không tự động xuất hiện** trong một tiến trình Bash mới không liên quan:

```bash
my_local_helper() {
  printf 'Trong shell hiện tại\n'
}
```

Chạy một script ngoài bằng `bash script.sh` là một tiến trình Bash khác; script đó cần **tự định nghĩa** hoặc **source thư viện** để dùng function. Bash có cơ chế `export -f` cho function, nhưng đó là tính năng riêng và có những rủi ro/bất ngờ về môi trường; **không dùng export function như phương án thư viện mặc định**.

### 10.2. Dùng thư viện function bằng `source`

Giả sử dự án có một file **đáng tin cậy** định nghĩa function (minh họa, không yêu cầu tạo file trong bài):

```bash
# lib.sh
log_error() {
  printf 'error: %s\n' "$1" >&2
}
```

Script gọi:

```bash
#!/usr/bin/env bash

# Dùng đúng đường dẫn thư viện đã được kiểm soát.
source ./lib.sh

log_error 'Thiếu cấu hình'
```

`source` là builtin của Bash; POSIX `sh` có lệnh `.`. Khi source, **mọi câu lệnh ở cấp cao nhất của thư viện cũng được thực thi trong shell hiện tại**, không chỉ “import tên hàm”. Vì thế:

- Chỉ source file đáng tin, có nguồn và quyền truy cập được kiểm soát.
- Tránh tự động sửa `PATH`, đổi thư mục, cài trap hoặc in stdout khi thư viện được nạp, trừ khi đó là hợp đồng rõ.
- Ưu tiên thư viện **chỉ khai báo các function**, không tạo side effects ở cấp cao nhất.
- Dùng đường dẫn thư viện được xác định theo cấu trúc project thực, không phụ thuộc working directory một cách tình cờ.
- Tránh đặt tên function quá chung làm che lệnh khác.

Ví dụ `source ./lib.sh` phụ thuộc **working directory hiện tại**, không tự dùng thư mục chứa script. Khi triển khai thực tế, bạn cần giải quyết đường dẫn tương đối, symlink và môi trường CI theo chính sách project.

### 10.3. Bật alias trong script không biến nó thành function

```bash
shopt -s expand_aliases
alias gg='grep -n'
```

Ngay cả khi expansion hoạt động, `gg` vẫn không có parser riêng, không có `"$@"` và không có một cơ chế cục bộ để đọc `$1` của “lời gọi gg”. Dùng alias cho API tái sử dụng trong script sẽ tăng phụ thuộc vào thời điểm parse và chính sách shell, trong khi function hỗ trợ truyền đối số một cách tự nhiên.

## 11. Phân biệt function, alias, builtin và executable khi debug

Trong Bash, nhiều dạng lệnh có thể cùng tên:

```bash
type -a ll
type -a grep
command -v grep
alias
```

Một số lệnh chỉ có ý nghĩa khi `ll` đã được alias hoặc function định nghĩa. Dùng `type -a` để xem các cách Bash tìm tên; `command -v` cũng có thể trả thông tin về alias/function/builtin, không nhất thiết luôn là đường dẫn file thực thi.

### 11.1. Xem định nghĩa

```bash
alias ll
declare -f search_text
```

`alias ll` giúp xem chuỗi thay thế (nếu alias tồn tại). `declare -f` là builtin Bash có thể hiển thị định nghĩa function đang có trong shell. Khi các tên chưa được khai báo, lệnh có thể báo mã khác `0`; không tự coi đó là lỗi môi trường.

### 11.2. Tránh che tên chương trình ngoài

Bạn có thể định nghĩa function tên `grep` nhưng điều đó dễ gây lỗi khó phát hiện:

```bash
# CHỈ MINH HỌA, KHÔNG KHUYẾN NGHỊ:
grep() {
  printf 'custom grep\n'
}
```

Từ đó, nhiều lời gọi `grep` trong cùng shell có thể chạy function thay vì executable thật. Nếu cần gọi executable mà bỏ qua function shell đồng tên, trong Bash có thể dùng:

```bash
command grep -F -e 'ERROR' -- ./demo.log
```

`command` giúp bỏ qua việc tra cứu **function** trong lần gọi đó, nhưng **không** đảm bảo đường dẫn executable, quyền hay tính toàn vẹn của công cụ. Khi cần độ tin cậy cao, kiểm soát cả `PATH` và nguồn executable.

### 11.3. Dọn alias/function trong phạm vi đã tạo

```bash
unalias ll
unset -f search_text
```

Hai lệnh trên **xóa định nghĩa trong môi trường shell hiện tại**. Không xóa alias/function của người khác hoặc thuộc cấu hình hệ thống chỉ để thử. Nếu muốn thử tên trùng, dùng một **subshell** `(...)` hoặc một phiên Bash tạm và đặt tên có tiền tố riêng để không ảnh hưởng shell đang dùng.

## 12. PowerShell: alias là tên khác của lệnh, không phải chuỗi Bash

Trong PowerShell, **alias** có mô hình khác Bash: một tên thay thế có thể trỏ đến **một command name** (cmdlet, function hoặc chương trình phù hợp), nhưng không phải một cơ chế thay thế chuỗi lệnh tùy ý như alias text của Bash.

Ví dụ:

```powershell
Get-Alias
Get-Alias -Name dir -ErrorAction SilentlyContinue
```

`Get-Alias` xem alias hiện có; tên và tập alias mặc định có thể thay đổi theo phiên bản và môi trường.

### 12.1. `Set-Alias` giúp viết tắt command name

```powershell
Set-Alias -Name listItems -Value Get-ChildItem -Scope Local
listItems -Path .
```

Alias `listItems` ánh xạ tới `Get-ChildItem`. Khi gọi với `-Path .`, các tham số được chuyển tới **cmdlet đích**. Nhưng `Set-Alias` **không tự gắn sẵn** một nhóm argument như `-Recurse -File` vào alias theo cách một Bash alias có thể thêm text.

Đừng viết kiểu:

```powershell
# KHÔNG PHẢI cách khai báo alias gắn sẵn option:
Set-Alias -Name onlyFiles -Value 'Get-ChildItem -File'
```

`-Value` của `Set-Alias` ở đây được hiểu là **tên command cần liên kết**, không phải một biểu thức dòng lệnh đã được parse để chạy với `-File`.

### 12.2. Function PowerShell nhận tham số có tên

```powershell
function Find-LogLine {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Pattern,

        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    Select-String -LiteralPath $Path -SimpleMatch -Pattern $Pattern
}

Find-LogLine -Pattern 'ERROR' -Path './app.log'
```

Function sử dụng **parameter binding** của PowerShell: người gọi có thể đặt tên tham số, PowerShell hỗ trợ type constraints, validation attributes, help, pipeline input và xử lý error record theo cơ chế riêng. `Select-String` mặc định trả **MatchInfo objects**, không phải byte stream tương đương `grep -n`.

Nếu chỉ muốn kết quả text, cần chọn thuộc tính rõ ràng:

```powershell
Find-LogLine -Pattern 'ERROR' -Path './app.log' |
    ForEach-Object { $_.Line }
```

`Select-String` trong PowerShell thường **không phân biệt hoa/thường mặc định**, khác với `grep` Unix thông thường; có `-CaseSensitive` nếu cần. Khi `Get-Item` hoặc `Select-String` gặp lỗi, cách thông báo và xử lý error stream không đồng nhất 1–1 với `$?`/exit code của Bash.

### 12.3. Nếu muốn tên ngắn cho function PowerShell

Bạn có thể tạo function có logic thực, sau đó đặt alias ngắn trỏ **tới tên function**:

```powershell
function Get-DemoValue {
    param([string]$Name = 'world')
    "Hello, $Name"
}

Set-Alias -Name gdv -Value Get-DemoValue -Scope Local
gdv -Name 'Minh An'
```

Ở đây **function** vẫn phụ trách xử lý tham số; **alias** chỉ cho người dùng gõ tên ngắn. Đây là sự kết hợp có thể hợp lý, miễn không che các tên lệnh đã tồn tại và scope được quản lý đúng.

### 12.4. PowerShell `$args` không phải Bash `"$@"`

Trong PowerShell, function có thể nhận tham số bằng khối `param(...)`, hoặc có `$args` cho những đối số chưa ràng buộc tùy kiểu khai báo. Điều này **khác cú pháp và quy tắc phân tích** so với `$1`, `$#`, `"$@"` của Bash.

Ưu tiên `param(...)` với tên và kiểu khi API function cần rõ ràng. Không dịch nguyên mẫu `for arg in "$@"` sang PowerShell.

## 13. CMD: DOSKEY macro không phải Bash alias hay function

Trong Command Prompt của Windows, có thể dùng `doskey` để tạo **macro nhập lệnh tương tác**:

```bat
doskey ll=dir /b $*
```

Tùy môi trường CMD và cách console xử lý macro, khi gõ `ll` kèm đối số, macro có thể mở rộng thành lệnh `dir /b` kèm phần đối số nhờ ký hiệu đặc biệt **`$*` của DOSKEY**.

**Khác biệt quan trọng:** DOSKEY macro có các placeholder như `$1` đến `$9` và `$*` để thay phần tham số. Vì vậy **không được nói DOSKEY macro hoàn toàn không thể tham chiếu đối số** như alias Bash. Nhưng macro DOSKEY vẫn **không phải một function với biến cục bộ, parameter binding, logic `return` và thư viện tái sử dụng trong script**.

### 13.1. Macro DOSKEY chủ yếu phục vụ CMD tương tác

Ví dụ:

```bat
doskey greet=echo Hello $1
```

Trong CMD tương tác có hỗ trợ DOSKEY, macro có thể nhận phần đối số ở vị trí `$1`. Nhưng DOSKEY macro thường được mở rộng trong **môi trường nhập lệnh tương tác**, không phải một cơ chế function được thực thi nhất quán trong mọi file `.bat`/`.cmd`.

Không nên đưa một macro chỉ tồn tại trong console tương tác vào **hợp đồng chạy batch, service hay CI**. Cách quản lý macro, encoding và console host có thể khác giữa các máy.

### 13.2. Batch dùng tham số `%1`, `%2`, `%*`

Một file `.cmd` có thể nhận đối số thông qua cơ chế batch:

```bat
@echo off

if "%~1"=="" goto missing
echo Hello, %~1
exit /b 0

:missing
echo Usage: greet.cmd NAME 1>&2
exit /b 2
```

Trong batch, `%1` là đối số đầu tiên; `%~1` bỏ dấu quote bọc ngoài theo quy tắc CMD; `%*` biểu diễn các đối số của batch theo cách CMD. **Không nhầm `%*` với Bash `"$@"`**: cách giữ ranh giới, escaping và xử lý các ký tự đặc biệt khác nhau đáng kể.

Đoạn batch trên chỉ minh họa với **tên đơn giản đã được tin cậy**. Việc chèn giá trị tùy ý qua `echo %~1` có thể không an toàn nếu chứa `&`, `|`, `>`, `<`, `%`, `!`, ký tự quote...; để xử lý input không tin cậy, cần thiết kế parser/escaping của CMD rất cẩn thận hoặc chọn PowerShell/chương trình chuyên dụng.

### 13.3. `call :label` gần với subroutine của batch

Trong một file `.cmd`:

```bat
@echo off
call :greet "Minh An"
exit /b %ERRORLEVEL%

:greet
if "%~1"=="" exit /b 2
echo Hello, %~1
exit /b 0
```

`call :greet` thực hiện một đoạn mã tại label và có thể truyền tham số; `exit /b` trở về điểm gọi và đặt mã thoát. Đây là **subroutine kiểu batch**, không tương đương hoàn toàn với shell function hoặc PowerShell function về biến cục bộ, quoting và xử lý lỗi.

Đối với script có nhiều tham số và dữ liệu Unicode/CSV/JSON phức tạp, không nên cưỡng ép toàn bộ logic vào DOSKEY hoặc một chuỗi macro.

## 14. Chọn alias, function hay script riêng?

Một quy tắc chọn theo mục đích:

| Nhu cầu | Lựa chọn ưu tiên | Lý do |
| --- | --- | --- |
| Viết tắt `git status` trong terminal cá nhân | **Alias Bash** | Không cần validate/reorder tham số |
| Mở thư mục dự án cố định bằng một lệnh gõ ngắn | Alias hoặc function | Function nếu cần kiểm tra đường dẫn/ghi lỗi |
| Nhận một PATTERN và một FILE, giữ khoảng trắng | **Function Bash** | Có `$1`, `$2`, quoting và kiểm tra |
| Nhận `--format`, `--output`, `--dry-run` | Function hoặc CLI script | Cần parser và hợp đồng lỗi |
| Tái sử dụng logic giữa nhiều file script | **Thư viện function** | Khai báo hàm rõ; source file đáng tin |
| Chạy độc lập từ CI/cron/service với phiên bản rõ | **Executable script riêng** | Có shebang, dependency, exit status và môi trường chạy |
| Chỉ đổi tên cmdlet PowerShell | **Set-Alias** | Alias PowerShell ánh xạ command name |
| Cần tham số có tên/type validation trong PowerShell | **Function có param** | Parameter binding, help và error streams |
| Gõ tắt lệnh trong CMD tương tác | **DOSKEY macro** | Phù hợp thói quen console, không phải API batch |
| Tái sử dụng thủ tục trong file `.cmd` | **Batch subroutine / script** | Dùng `call :label`, tham số `%1` và `exit /b` |

**Lưu ý về thiết kế:** function không phải lúc nào cũng tốt hơn alias. Nếu chỉ cần viết ngắn một lệnh không đổi, function có thể làm tăng code và rủi ro che tên executable. Chọn function khi thực sự cần **logic tham số hoặc hợp đồng gọi ổn định**.

### 14.1. Một cây quyết định nhanh

```text
Cần một tên ngắn cho lệnh cố định?
    |
    +-- Có, chỉ dùng tương tác, không có logic tham số
    |       |
    |       +--> Bash alias / PowerShell alias / DOSKEY theo hệ phù hợp
    |
    +-- Không, cần validate, default, phân nhánh, nhiều tham số
            |
            +--> Function trong shell tương ứng
                    |
                    +-- Phải gọi độc lập từ CI / service?
                           |
                           +--> Script/chương trình CLI riêng,
                                với function làm thành phần nội bộ
```

Một function trong script có thể là **API nội bộ**, còn script/chương trình ở bên ngoài là **API tiến trình** với shebang, quyền chạy, stdout/stderr và exit status. Cần phân biệt hai cấp hợp đồng.

## 15. Các bẫy về tham số và bảo trì

### 15.1. Tham số có khoảng trắng

```bash
inspect_path() {
  printf 'path=<%s>\n' "$1"
}

inspect_path 'thư mục có khoảng trắng'
```

Dùng `"$1"` giữ nguyên giá trị. Viết `$1` không quote có thể làm word splitting và pathname expansion khi dùng làm đối số cho lệnh khác. Trong Bash, khi xử lý danh sách, ưu tiên `"$@"`.

### 15.2. Tên bắt đầu bằng `-`

Nếu function chuyển PATH vào lệnh ngoài, `"$path"` **không ngăn chương trình đích coi chuỗi bắt đầu bằng dấu `-` là option**.

```bash
grep -F -e "$pattern" -- "$path"
```

Ở đây, `-e` bảo vệ pattern và `--` kết thúc options của `grep` khi được hỗ trợ. Quoting và end-of-options xử lý **hai lớp khác nhau**: shell splitting và parser của công cụ đích.

### 15.3. Function thay đổi biến caller

```bash
counter=5

bad_update() {
  counter=99
}

bad_update
printf '%s\n' "$counter"   # 99 trong cùng shell
```

Nếu biến chỉ dùng nội bộ, Bash function nên dùng `local counter` và tránh sửa global. Nhưng có những helper như `cd_project` được thiết kế để thay cwd/`PATH` của shell hiện tại; **trong trường hợp đó phải ghi rõ side effect**.

### 15.4. Hàm trả sai trạng thái vì in log cuối

```bash
bad_status() {
  false
  printf 'đã thử\n'
}
```

Nếu không `return`, trạng thái function thường là trạng thái của `printf` cuối, có thể bằng `0` dù `false` lỗi. Hãy lưu mã ngay:

```bash
good_status() {
  local local_status
  false
  local_status=$?
  printf 'tác vụ trả %s\n' "$local_status" >&2
  return "$local_status"
}
```

Đoạn thứ hai minh họa quy tắc khai báo biến cục bộ **trước** thao tác chính rồi chụp `$?` ngay sau khi `false` thất bại. Việc ghi log không làm mất mã đã lưu.

### 15.5. `source` nhầm một thư viện không đáng tin

Source một file thực thi **tất cả code ở cấp cao nhất của file đó trong shell hiện tại**. Không dùng `source` thay cho “đọc cấu hình văn bản” từ nguồn không tin cậy. Dữ liệu như CSV, JSON, `.env` hoặc file text cần parser phù hợp; chúng không tự nhiên trở thành shell code an toàn chỉ vì có dấu `KEY=value`.

### 15.6. Alias đè function hoặc ngược lại

Trong Bash tương tác, alias expansion xảy ra ở giai đoạn đọc lệnh và có thể làm tên được gõ biến thành một lệnh khác **trước khi cơ chế tra function có cơ hội chạy**. Ví dụ, một alias trùng tên một function có thể khiến bạn tưởng đang gọi function nhưng thực tế lại gọi chuỗi alias.

Dùng `type -a name`, `alias name` và `declare -f name` để kiểm tra rõ trong phiên tương tác. Đừng dựa vào một bảng thứ tự ưu tiên chung khi chưa xét **thời điểm alias expansion**.

## 16. Quy trình kiểm thử function như một API nhỏ

Một function có logic tham số nên được test bằng các nhóm đầu vào:

| Ca kiểm thử | Ví dụ | Kỳ vọng |
| --- | --- | --- |
| Đúng số đối số | `greeting 'Minh An'` | Stdout chào tên, mã `0` |
| Thiếu đối số | `greeting` | Usage stderr, mã `2` |
| Thừa đối số | `greeting a b` | Usage stderr, mã `2` |
| Chuỗi có khoảng trắng | `'một hai'` | Giữ nguyên một đối số |
| Chuỗi rỗng | `''` | Xử lý theo hợp đồng, không tự mất |
| Chuỗi bắt đầu `-` | `'-internal'` | Không bị biến thành option ngoài ý muốn |
| Có wildcard | `'*'` | Không tự mở rộng thành tên file |
| Không có kết quả tìm kiếm | `search_text 'NO_MATCH' FILE` | Mã `1`, stdout rỗng |
| Lỗi đường dẫn | `search_text x missing.txt` | Mã `2` hoặc mã lỗi đã định nghĩa, stderr |
| Mẫu literal có dấu `.` | `search_text 'api.v1' FILE` | Chỉ khớp dấu chấm thật |
| Mẫu bắt đầu dấu `-` | `search_text '-ERROR' FILE` | Được chuyển thành pattern, không phải option |
| Dùng trong script noninteractive | Định nghĩa function rồi gọi | Không cần bật alias expansion |

### 16.1. Chụp stdout, stderr và exit code

Để kiểm thử chính xác, tránh chỉ nhìn kết quả kết hợp trong terminal:

```bash
(
  temp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$temp"' EXIT

  if greeting 'Minh An' > "$temp/out" 2> "$temp/err"; then
    status=0
  else
    status=$?
  fi

  printf 'status=%s\n' "$status"
  printf 'stdout:\n'
  cat < "$temp/out"
  printf 'stderr bytes: '
  wc -c < "$temp/err"
)
```

Ví dụ chỉ thao tác với tệp **trong thư mục tạm vừa tạo**. Nếu function có side effects thật (ghi DB, đổi filesystem hoặc gọi mạng), cần dùng môi trường thử nghiệm cô lập và dữ liệu giả thay vì chạy trực tiếp trên tài nguyên quan trọng.

### 16.2. Test `"$@"` với đầu vào chứa ký tự đặc biệt

```bash
show_args() {
  local index=0
  local arg

  for arg in "$@"; do
    index=$((index + 1))
    printf '%s=<%s>\n' "$index" "$arg"
  done
}

show_args 'một hai' '' '*' '-n'
```

Kết quả cần có **bốn dòng**, lần lượt giữ nguyên khoảng trắng, chuỗi rỗng, dấu sao và `-n`. Nếu kết quả tăng/giảm số dòng hoặc nội dung `*` biến thành danh sách file, rất có thể code chuyển tiếp đã thiếu quoting.

## 17. Bài tập thực hành có lời giải

### Bài 1 — Khi nào alias là đủ?

Bạn chỉ muốn gõ `gs` thay cho `git status` trong terminal cá nhân; mọi argument gõ sau `gs` cần được chuyển tiếp cho `git status`.

**Đáp án:** Bash alias đơn giản:

```bash
alias gs='git status'
```

`gs --short` có thể trở thành `git status --short` trong môi trường alias expansion phù hợp. Không cần function nếu **không có logic bổ sung**, nhưng không dựa vào alias này trong script noninteractive.

### Bài 2 — Vì sao `$1` trong alias không hoạt động như kỳ vọng?

```bash
alias say_hi='printf "Hi %s\n" "$1"'
say_hi 'Lan Anh'
```

**Đáp án:** Alias Bash không tạo một frame tham số. `$1` thuộc ngữ cảnh shell/function đang chứa lời gọi, không được gán từ `'Lan Anh'` như đối số riêng của alias. Hãy viết:

```bash
say_hi() {
  if (( $# != 1 )); then
    printf 'Usage: say_hi NAME\n' >&2
    return 2
  fi
  printf 'Hi %s\n' "$1"
}
say_hi 'Lan Anh'
```

### Bài 3 — Alias trong Bash script có chắc được mở rộng?

```bash
#!/usr/bin/env bash
alias aa='printf "hello\n"'
aa
```

**Đáp án:** Không chắc; Bash **noninteractive mặc định không mở rộng aliases**. Có thể bật `shopt -s expand_aliases`, nhưng còn các khác biệt về thời điểm đọc compound command. Với script logic, dùng `aa() { printf 'hello\n'; }`.

### Bài 4 — Mỗi lời gọi function có những tham số nào?

```bash
show() {
  printf 'count=%s; first=<%s>\n' "$#" "${1-}"
}
show 'một hai' ''
```

**Đáp án:** `count=2; first=<một hai>`. Hai chuỗi được truyền là hai đối số riêng, dù đối số thứ nhất có khoảng trắng và đối số thứ hai rỗng.

### Bài 5 — Chuyển tiếp đối số không bị mất

**Yêu cầu:** Viết function in từng đối số trên một dòng, giữ đúng chuỗi rỗng và dấu `*` nguyên văn.

**Đáp án:**

```bash
show_each() {
  local item
  for item in "$@"; do
    printf 'item=<%s>\n' "$item"
  done
}

show_each 'hai từ' '' '*'
```

Vòng lặp chạy **ba lần**. Dùng `$@` không quote hoặc `"$*"` có thể làm mất ranh giới đối số.

### Bài 6 — Giá trị mặc định: `${1-}` khác `${1:-...}`

```bash
choose_name() {
  printf '<%s>\n' "${1-default}"
}
choose_name
choose_name ''
```

**Đáp án:** Lần thứ nhất in `<default>`, lần thứ hai in `<>`. Dấu `-` dùng default khi tham số **unset**, không thay thế giá trị đã được đặt nhưng rỗng. Với `${1:-default}`, cả unset và rỗng đều dùng default.

### Bài 7 — Cú pháp nào xử lý được giá trị bắt đầu bằng `-`?

Bạn muốn tìm literal `-ERROR` trong tên file `-log.txt` bằng GNU grep.

**Đáp án gợi ý:**

```bash
grep -F -n -e '-ERROR' -- ./-log.txt
```

`-e` làm rõ pattern, `--` kết thúc options, `./-log.txt` cũng bảo vệ tên file khỏi bị hiểu nhầm là option. Quoting là cần thiết với dữ liệu có khoảng trắng nhưng **không đủ** để tắt cách grep đọc options.

### Bài 8 — Function trả mã nào sau log?

```bash
task() {
  false
  printf 'đã chạy\n'
}
task
printf 'rc=%s\n' "$?"
```

**Đáp án:** Thường in `rc=0` vì lệnh cuối trong function là `printf` thành công. Để giữ thất bại:

```bash
task_fixed() {
  local rc
  false
  rc=$?
  printf 'đã chạy, mã %s\n' "$rc" >&2
  return "$rc"
}
```

### Bài 9 — `local output=$(false)` có phản ánh mã không?

```bash
bad() {
  local output=$(false)
  printf 'rc=%s\n' "$?"
}
```

**Đáp án:** Trong Bash, `local` có thể trả `0` và che mã lỗi của command substitution. Đúng hơn: `local output rc; output=$(false); rc=$?` — trong script có `set -e`, đặt phép gán vào `if` nếu thất bại là tình huống cần được xử lý.

### Bài 10 — Tại sao `search_text` cần ba nhóm mã thoát?

Function `search_text` trong bài trả `0`, `1` và các mã lỗi khác theo trường hợp.

**Đáp án:** `0` nghĩa có khớp; `1` là không có dòng nào khớp nhưng thao tác tìm đã diễn ra; `2` đại diện lỗi dùng sai đầu vào của wrapper. Khi grep thực tế trả mã lỗi khác, wrapper giữ mã đó. Người gọi có thể phân biệt **nhánh dữ liệu rỗng** và **lỗi thực thi** thay vì coi mọi mã khác `0` là tương đương.

### Bài 11 — Khi nào nên tách ra file script?

Một function đã có `--help`, `--format`, gọi mạng, ghi file, được CI và nhiều máy khác nhau gọi bằng tên lệnh.

**Đáp án:** Nên cân nhắc **một CLI script hoặc chương trình riêng** với interpreter và dependency rõ, parser được kiểm thử, stdout/stderr và mã thoát ổn định. Function có thể tiếp tục là phần xây dựng bên trong script; alias, nếu cần, chỉ là tên gõ tắt ở môi trường người dùng.

### Bài 12 — `source` có an toàn cho mọi file không?

Bạn nhận một file cấu hình từ nguồn không tin cậy, có các dòng giống `NAME=value` và muốn `source` cho tiện.

**Đáp án:** Không. Source cho shell **thực thi cả các lệnh** trong file, kể cả command substitution và side effects, không chỉ đọc dữ liệu. Cần parser phù hợp với định dạng, hạn chế quyền và xác minh nguồn trước khi coi file là shell code.

### Bài 13 — PowerShell alias có gắn sẵn `-Recurse` được không?

```powershell
Set-Alias -Name deep -Value 'Get-ChildItem -Recurse'
```

**Đáp án:** Đây không phải cách đúng để tạo alias gắn sẵn option trong PowerShell. `Set-Alias` trỏ tới **tên command**. Nếu cần cố định `-Recurse`, viết:

```powershell
function Get-DeepItems {
    param([string]$Path = '.')
    Get-ChildItem -LiteralPath $Path -Recurse
}
```

Cách này có tham số riêng và có thể phát triển kiểm tra/exception handling.

### Bài 14 — DOSKEY có giống Bash alias về `$1` không?

```bat
doskey greet=echo Hello $1
```

**Đáp án:** Không. DOSKEY macro **có placeholder `$1`** cho tham số nhập trong CMD tương tác, trong khi Bash alias **không có đối số `$1` riêng**. Nhưng DOSKEY macro vẫn không phải function/batch subroutine dùng chung nhất quán trong mọi file `.cmd` hoặc service.

### Bài 15 — Phân biệt side effect của function

```bash
move_here() {
  cd -- "$1" || return
}
```

**Câu hỏi:** Tại sao `move_here /tmp` có thể đổi working directory của terminal hiện tại, nhưng chạy một executable `./move_here` bên ngoài thường không thể?

**Đáp án:** Function được thực thi trong **ngữ cảnh shell gọi** (nếu không đưa vào subshell), nên `cd` tác động lên chính shell đó. Chương trình ngoài chạy trong tiến trình khác không thể trực tiếp đổi cwd của tiến trình shell cha. Đây là một **side effect cần được công bố** của function.

## 18. Ghi nhớ

- **Alias Bash là cơ chế thay thế tên/cụm lệnh** khi shell phân tích cú pháp, phù hợp với thao tác tắt trong terminal. Nó không có `"$@"`, `$#`, `$1` riêng để xây parser tham số.
- **Function là lựa chọn khi cần xử lý argument:** có tham số vị trí của từng lời gọi, dùng `if`, `case`, `shift`, `getopts` để kiểm tra và định tuyến.
- **Giữ nguyên ranh giới dữ liệu bằng `"$@"` và quoting.** Mẫu/đường dẫn bắt đầu bằng dấu `-` còn cần quy tắc end-of-options của chương trình đích; không dùng `eval` để ghép dữ liệu thành lệnh.
- **Định nghĩa rõ stdout, stderr và `return`.** Chụp `$?` ngay sau thao tác cần kiểm tra; phân biệt thành công, không có kết quả và lỗi thật.
- **`local` là tiện ích Bash, không phải bảo đảm POSIX `sh`.** Tránh `local output=$(command)` che trạng thái; nhớ function trong Bash có thể có side effects lên shell hiện tại.
- **Script noninteractive không nên dựa vào alias.** Dùng function và thư viện được source từ nguồn đáng tin; khi cần chạy độc lập trong CI/service, đóng gói thành CLI script với interpreter/dependencies rõ.
- **PowerShell alias là tên thay thế của command, function có `param(...)` và pipeline đối tượng.** DOSKEY macro trong CMD có `$1`/`$*` riêng nhưng không phải cơ chế function; batch có subroutine `call :label`.
- **Chọn mức trừu tượng nhỏ nhất đủ dùng:** alias cho viết tắt cố định, function cho logic tham số, script/chương trình riêng cho giao diện gọi độc lập; kiểm thử input biên và trạng thái thay vì chỉ nhìn output terminal.
