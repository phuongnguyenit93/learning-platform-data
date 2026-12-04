# Dịch tham số bằng shift và phân tích tùy chọn

> **Chương:** Tham số và đối số  
> **Mục tiêu:** Đọc được danh sách đối số mà shell/script nhận, sử dụng `shift` để lần lượt tiêu thụ tham số vị trí, và xây bộ phân tích tùy chọn dòng lệnh có thể kiểm tra. Bài tập trung vào **POSIX sh** (áp dụng cho nhiều trường hợp Bash) và đối chiếu với hệ thống `param` / parameter binding của **PowerShell**, để người học tự động hóa công việc mà không làm mất dữ liệu chứa khoảng trắng hay nhầm tùy chọn với tên file.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tham số** của script/function, **đối số** ở lời gọi, **tùy chọn** (option), **giá trị của tùy chọn** và **đối số vị trí** (positional argument).
2. Giải thích `$0`, `$1`, `$2`, `$#`, `"$@"`, `"$*"`, `$?` và `shift [n]` của POSIX shell.
3. Dự đoán tác động của `shift` lên tham số vị trí, biết khi nào không nên gọi `shift 2` và cách tránh vòng lặp vô hạn.
4. Viết parser `while` + `case` cho `-v`, `--verbose`, `--mode VALUE`, `--mode=VALUE`, `--help` và dấu phân cách `--`.
5. Dùng `getopts` trong POSIX sh để xử lý **tùy chọn ngắn**, tham số bắt buộc, tùy chọn không hợp lệ, `OPTARG`, `OPTIND` và dịch danh sách sau khi phân tích.
6. Phân biệt `getopts` với tiện ích `getopt` và với chức năng parameter binding của PowerShell.
7. Tạo thông báo usage/lỗi có mã thoát rõ ràng, kiểm tra trường hợp thiếu tham số, đường dẫn bắt đầu bằng dấu `-`, giá trị rỗng và đối số có khoảng trắng.
8. Tự kiểm tra bằng một CLI giả không thay đổi file thật, rồi áp dụng cách thiết kế vào script và CI.

**Điều kiện đầu vào:** Biết gọi shell script, viết `if`, `case`, `while`, quote biến trong Bash/POSIX và xác định mình đang chạy `sh` hay PowerShell. Những lab dưới đây không yêu cầu quyền quản trị.

## 2. Nhìn đúng cấu trúc lời gọi CLI

Giả sử chương trình `inspect.sh` được gọi bằng:

~~~sh
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
~~~

Ta có thể đọc như sau:

~~~text
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
|    |           |         |    |    |  |
|    |           |         |    |    |  +-- một đối số vị trí (tên file)
|    |           |         |    |    +----- dấu dừng phân tích tùy chọn
|    |           |         |    +---------- giá trị của --mode
|    |           |         +--------------- tùy chọn cần một giá trị
|    |           +------------------------- cờ Boolean
|    +------------------------------------- file script cần chạy
+------------------------------------------ shell được gọi
~~~

**Tham số** là tên/vị trí mà script dùng để nhận đầu vào. **Đối số** là giá trị người gọi thực sự cung cấp. **Option** thường là đối số có cú pháp do chương trình quy ước, ví dụ `--mode` hay `-v`. Shell giữ ranh giới đối số; chính chương trình/script **quyết định** `--mode` có nghĩa gì.

| Khái niệm | Ví dụ | Người quyết định ý nghĩa |
|---|---|---|
| Tên script | `./inspect.sh` | Shell/OS phân giải đường dẫn và interpreter. |
| Cờ không có giá trị | `--verbose` | Parser của `inspect.sh`. |
| Tùy chọn có giá trị | `--mode scan` | Parser phải đọc **hai** đối số liên tiếp. |
| Dạng gộp giá trị | `--mode=scan` | Parser phải tự hỗ trợ hoặc thư viện hỗ trợ. |
| Dấu dừng phân tích | `--` | Quy ước CLI; script cần xử lý đúng. |
| Đối số vị trí | `"my report.txt"` | Script định nghĩa vị trí này là file/đầu vào. |

Không phải mọi chương trình đều hỗ trợ `--`, `--long-option` hay `--key=value`; đây là các quy ước phổ biến, không phải luật do shell tự áp đặt lên mọi CLI.

## 3. Tham số vị trí của POSIX sh/Bash

Trong một shell script, **tham số vị trí** ban đầu chứa những đối số đã truyền khi gọi script. Ví dụ:

~~~sh
sh ./inspect.sh alpha "two words" ""
~~~

Nếu bên trong file `inspect.sh` có:

~~~sh
printf 'script=%s\n' "$0"
printf 'count=%s\n' "$#"
printf 'first=<%s>\n' "$1"
printf 'second=<%s>\n' "$2"
printf 'third=<%s>\n' "$3"
~~~

Kết quả về bản chất:

~~~text
script=./inspect.sh
count=3
first=<alpha>
second=<two words>
third=<>
~~~

Giá trị của `$0` phụ thuộc cách script được gọi; không nhất thiết luôn là một đường dẫn tuyệt đối. Chuỗi rỗng `""` vẫn là **một đối số**, nên `$#` bằng 3 chứ không phải 2.

### 3.1. Bảng các tham số cần nhớ

| Cú pháp | Ý nghĩa | Điểm cần chú ý |
|---|---|---|
| `$0` | Tên/cách gọi script hoặc tên shell trong ngữ cảnh phù hợp. | Không bị `shift` làm thay đổi. |
| `$1`, `$2`... | Tham số vị trí thứ nhất, thứ hai... | Luôn quote khi dùng như một đối số: `"$1"`. |
| `$#` | Số tham số vị trí hiện có. | Thay đổi sau `shift` hoặc `set --`. |
| `"$@"` | Mỗi tham số vị trí thành **một đối số riêng**, giữ cả giá trị rỗng. | Thường dùng khi chuyển tiếp toàn bộ danh sách. |
| `"$*"` | Ghép các tham số vị trí vào **một chuỗi**, cách ngăn phụ thuộc ký tự đầu của `IFS`. | Không dùng thay `"$@"` khi muốn giữ ranh giới. |
| `$?` | Trạng thái lệnh/pipeline gần nhất theo quy tắc shell. | Đọc ngay khi cần; không phải số tham số. |
| `set -- ...` | Đặt lại danh sách tham số vị trí trong phạm vi hiện tại. | Có thể dùng để tạo lab mà không cần file script. |

Trong POSIX shell, các tham số từ thứ 10 trở đi phải dùng ngoặc nhọn để tránh nhầm:

~~~sh
(
    set -- a b c d e f g h i j
    printf 'tenth=%s\n' "${10}"
)
~~~

Kết quả `tenth=j`. Viết `$10` thường được phân tích theo `$1` rồi ký tự `0`, **không** chỉ tham số thứ mười.

### 3.2. Bảo toàn số đối số bằng `"$@"`

~~~sh
(
    set -- "a b" "" "file [draft].txt"
    printf 'count=%s\n' "$#"
    printf '<%s>\n' "$@"
)
~~~

Kết quả:

~~~text
count=3
<a b>
<>
<file [draft].txt>
~~~

Nếu thay `"$@"` bằng `$*` hoặc `$@` không quote, shell có thể tách/gộp giá trị theo `IFS` và mở rộng tên file; khi đó bạn có thể đánh mất đối số rỗng hoặc thay đổi số lượng đối số. **Danh sách đối số là cấu trúc**, không phải một chuỗi để ghép rồi tách lại tùy tiện.

## 4. `shift`: tiêu thụ tham số ở đầu danh sách

### 4.1. Tác động của `shift`

Trong POSIX shell, `shift` là shell builtin. Nếu không cung cấp số, nó dịch một vị trí: bỏ tham số `$1` hiện tại, làm `$2` thành `$1`, và giảm `$#` một đơn vị. `shift n` dịch `n` vị trí khi hợp lệ.

~~~sh
(
    set -- alpha "two words" gamma

    printf 'before: count=%s first=<%s> second=<%s>\n' "$#" "$1" "$2"
    shift
    printf 'after 1: count=%s first=<%s> second=<%s>\n' "$#" "$1" "$2"
    shift 2
    printf 'after 2: count=%s\n' "$#"
)
~~~

Kết quả:

~~~text
before: count=3 first=<alpha> second=<two words>
after 1: count=2 first=<two words> second=<gamma>
after 2: count=0
~~~

Sơ đồ:

~~~text
Ban đầu:  $1=alpha      $2="two words"  $3=gamma  $#=3
                  |
                shift
                  v
Sau 1:    $1="two words"  $2=gamma                 $#=2
                  |
                shift 2
                  v
Sau 2:    (không còn tham số vị trí)               $#=0
~~~

`shift` **không đổi `$0`**, không xóa các file/đối tượng liên quan tới giá trị tham số, và không tự hiểu tham số nào là tùy chọn. Nó chỉ thay đổi danh sách tham số vị trí trong ngữ cảnh shell đang chạy.

### 4.2. Không dịch quá số tham số đang có

Nếu chỉ có một tham số mà bạn gọi `shift 2`, bạn đã vượt quá danh sách. Hành vi/lỗi ở các shell có thể khác nhau; đừng dựa vào việc một shell “im lặng” hay “bỏ qua”.

~~~sh
if [ "$#" -lt 2 ]; then
    printf '%s\n' 'ERROR: two arguments are required' >&2
    exit 2
fi

first=$1
second=$2
shift 2
~~~

Đoạn trên dùng trong **script**: chỉ `shift 2` khi đã có ít nhất hai đối số, và thông báo lỗi có mã thoát khác 0. Trong lab tương tác, nên bọc mã có `exit` trong subshell để không làm đóng shell đang mở.

### 4.3. `shift` trong hàm và script

Trong POSIX sh, khi gọi function có đối số, function nhận một **tập tham số vị trí tạm thời**; khi function trở về, tham số vị trí của caller được phục hồi:

~~~sh
(
    consume_one() {
        printf 'function before=<%s>\n' "$1"
        shift
        printf 'function after=<%s>\n' "$1"
    }

    set -- caller-first caller-second
    consume_one function-first function-second
    printf 'caller still=<%s>\n' "$1"
)
~~~

Kết quả:

~~~text
function before=<function-first>
function after=<function-second>
caller still=<caller-first>
~~~

Nếu function được gọi **không kèm đối số**, cần xét quy tắc và khả năng tương thích của shell mục tiêu; để rõ ràng, ví dụ parser trong bài truyền chính `"$@"` từ caller khi muốn function xử lý danh sách hiện tại.

Script được gọi bằng `sh script.sh` chạy trong tiến trình shell riêng nên thay đổi tham số bên trong script không sửa danh sách tham số của shell cha.

## 5. Mẫu đơn giản: đọc từng đối số bằng `while` + `shift`

Một vòng lặp tuần tự:

~~~sh
(
    set -- alpha "two words" ""

    while [ "$#" -gt 0 ]; do
        printf 'next=<%s>\n' "$1"
        shift
    done
)
~~~

Kết quả:

~~~text
next=<alpha>
next=<two words>
next=<>
~~~

Đọc theo tiến trình:

~~~text
Kiểm tra $# > 0 ?
      |
      +-- Không --> Kết thúc
      |
      +-- Có --> Xử lý "$1"
                      |
                      v
                    shift
                      |
                      +--------> Quay lại kiểm tra $#
~~~

### 5.1. Tránh vòng lặp vô hạn

Trong parser `while [ "$#" -gt 0 ]`, **mọi nhánh tiếp tục vòng** phải giảm số tham số hoặc chuyển sang thoát vòng/thoát script. Nếu một nhánh `case` quên `shift`, nó có thể xử lý đi xử lý lại cùng `$1` vô hạn.

Với tùy chọn không có giá trị như `-v`, thường dùng `shift`. Với tùy chọn yêu cầu một giá trị tiếp theo như `--mode scan`, cần kiểm tra đủ hai tham số rồi dùng `shift 2`.

### 5.2. Vì sao không dùng `for arg in $@`?

Ví dụ:

~~~sh
for arg in "$@"; do
    printf '<%s>\n' "$arg"
done
~~~

`for` rất phù hợp khi **chỉ cần duyệt** mà không phải tiêu thụ nhiều đối số cho một tùy chọn. Nhưng khi `--mode` phải lấy **giá trị trong tham số kế tiếp**, vòng `while` + `shift` thường dễ diễn đạt hơn.

Khi dùng `for arg in $@` không quote, giá trị chứa khoảng trắng và glob có thể bị xử lý sai. Dùng `"$@"` như ví dụ.

## 6. Tự viết parser `while` + `case`

Giả sử một CLI cho phép:

~~~text
inspect.sh [-v|--verbose] [--mode check|scan] [--] FILE
~~~

Hợp đồng:

- `-v` / `--verbose`: cờ Boolean, không nhận giá trị.
- `--mode check` hoặc `--mode=scan`: chọn một trong hai chế độ.
- `-h` / `--help`: in usage rồi thoát thành công.
- `--`: dừng nhận diện tùy chọn; mọi giá trị còn lại được coi là positional.
- `FILE`: chính xác **một** đối số vị trí, có thể chứa khoảng trắng hoặc bắt đầu bằng dấu `-`.
- Lỗi cú pháp/đầu vào: in thông báo tới stderr và trả mã thoát `2`.
- Script chỉ **in thông tin mô phỏng**, không đọc/ghi file người dùng.

### 6.1. Script POSIX sh hoàn chỉnh

~~~sh
#!/bin/sh
# inspect.sh: parse options for training; does not read the input file.

usage() {
    printf 'Usage: %s [-v|--verbose] [--mode check|scan] [--] FILE\n' "$0"
}

die() {
    printf 'ERROR: %s\n' "$1" >&2
    usage >&2
    exit 2
}

verbose=no
mode=check

while [ "$#" -gt 0 ]; do
    case $1 in
        -h|--help)
            usage
            exit 0
            ;;
        -v|--verbose)
            verbose=yes
            shift
            ;;
        --mode)
            [ "$#" -ge 2 ] || die 'missing value after --mode'
            mode=$2
            shift 2
            ;;
        --mode=*)
            mode=${1#--mode=}
            shift
            ;;
        --)
            shift
            break
            ;;
        -*)
            die 'unknown option (use -- before a filename starting with -)'
            ;;
        *)
            break
            ;;
    esac
done

case $mode in
    check|scan) ;;
    *) die 'mode must be check or scan' ;;
esac

[ "$#" -eq 1 ] || die 'exactly one FILE argument is required'
file=$1
[ -n "$file" ] || die 'FILE must not be empty'

printf 'mode=%s\n' "$mode"
printf 'verbose=%s\n' "$verbose"
printf 'file=<%s>\n' "$file"
exit 0
~~~

Trong ví dụ, `case $1 in` xem **word đầu tiên còn lại**; mỗi nhánh tự quyết định có tiêu thụ một hay hai tham số, hoặc kết thúc vòng. `--mode=*` là một mẫu của `case`; `${1#--mode=}` dùng **parameter expansion** để cắt tiền tố `--mode=` ra khỏi chính chuỗi đối số, không dùng `eval`.

### 6.2. Từng lần gọi và kết quả

~~~sh
sh ./inspect.sh --verbose --mode scan -- "my report.txt"
sh ./inspect.sh -v --mode=check -- "-draft.txt"
sh ./inspect.sh --help
~~~

Hai lần gọi đầu lần lượt tạo:

~~~text
mode=scan
verbose=yes
file=<my report.txt>
mode=check
verbose=yes
file=<-draft.txt>
~~~

Lệnh thứ ba in hướng dẫn sử dụng và thoát với mã `0`.

Script trên có chủ đích **dừng phân tích tùy chọn khi gặp positional đầu tiên**. Ví dụ `sh ./inspect.sh report.txt --verbose` sẽ bị từ chối vì còn hai đối số positional, không âm thầm coi `--verbose` là cờ. Nếu CLI muốn cho phép tùy chọn ở mọi vị trí, phải thiết kế thêm quy tắc rõ ràng chứ không chỉ chèn `shift` tùy tiện.

### 6.3. Tại sao giá trị `--mode=` vẫn bị từ chối?

Nhánh `--mode=*` nhận cả `--mode=` và cắt phần sau dấu bằng thành **chuỗi rỗng**. Sau khi phân tích, `case $mode in check|scan)` không khớp, nên script báo lỗi. Validation của từng giá trị là bước **khác** với việc đã đọc đủ token.

## 7. Dấu `--`, giá trị bắt đầu bằng `-` và lỗi thường gặp

### 7.1. Dấu `--` dừng phân tích tùy chọn

Trong ví dụ:

~~~sh
sh ./inspect.sh --mode scan -- "-report.txt"
~~~

Sau khi đọc `--`, parser thực hiện `shift` và `break`. Từ đó, `-report.txt` là **đối số vị trí FILE**, không phải tùy chọn lạ.

Sự cần thiết của `--` đến từ một nguyên nhân thực tế: hệ điều hành cho phép tên file bắt đầu bằng dấu trừ trên nhiều hệ thống, còn nhiều CLI dùng dấu trừ để mở đầu tùy chọn.

### 7.2. Giá trị tùy chọn cũng có thể bắt đầu bằng dấu trừ

Ví dụ `--limit -3` có thể là một tùy chọn `--limit` với giá trị `-3`. Với parser viết tay, sau khi nhận `--limit` và xác nhận còn tham số thứ hai, có thể **đọc nguyên `"$2"` làm giá trị**, không suy rằng mọi chuỗi bắt đầu `-` đều là một tùy chọn mới.

Tuy nhiên phải **kiểm tra giá trị** bằng quy tắc của chính tùy chọn đó. Nếu `--limit` chỉ chấp nhận số nguyên không âm thì `-3` phải bị từ chối theo ngữ nghĩa của `--limit`, không phải vì nhầm ranh giới token.

### 7.3. Cần phân biệt thiếu giá trị và giá trị rỗng

~~~sh
sh ./inspect.sh --mode
sh ./inspect.sh --mode ""
sh ./inspect.sh --mode=
~~~

- Lệnh đầu **thiếu đối số** sau `--mode`: parser phát hiện `$# < 2`.
- Hai lệnh sau **có giá trị nhưng rỗng**: parser vẫn đọc được đối số hoặc phần sau dấu bằng; validation `check|scan` từ chối nó.

Việc phân biệt này hữu ích cho thông báo lỗi, đặc biệt khi ứng dụng có những tùy chọn cho phép giá trị rỗng.

### 7.4. Dấu `--` của parser và `--` của chương trình con

Trong shell script, `--` không phải phép màu mà shell tự xử lý toàn bộ. Chính **parser của script** phải tiêu thụ nó. Nếu script sau đó gọi một chương trình khác, chương trình kia lại có quy tắc tùy chọn **riêng**; không thể giả định script đã dùng `--` thì các lệnh con cũng tự an toàn khi tên file bắt đầu bằng `-`.

Ví dụ: khi một công cụ hỗ trợ `--` như `grep`, có thể dùng `grep -F -- "$pattern" "$file"` để tách tùy chọn của `grep` khỏi dữ liệu. Nhưng không phải mọi công cụ đều hỗ trợ sentinel này.

## 8. `getopts`: parser tùy chọn ngắn theo POSIX

Khi CLI có các tùy chọn **ngắn** như `-v`, `-o FILE` và `-h`, POSIX shell cung cấp builtin `getopts` để giảm việc tự viết parser cho từng cờ.

### 8.1. Mẫu chương trình dùng `getopts`

~~~sh
#!/bin/sh
# short-options.sh

usage() {
    printf 'Usage: %s [-v] [-o OUTPUT] [--] INPUT\n' "$0"
}

verbose=no
output=
OPTIND=1

while getopts ':vo:h' option; do
    case $option in
        v)
            verbose=yes
            ;;
        o)
            output=$OPTARG
            ;;
        h)
            usage
            exit 0
            ;;
        :)
            printf 'ERROR: option -%s requires a value\n' "$OPTARG" >&2
            exit 2
            ;;
        \?)
            printf 'ERROR: unknown option -%s\n' "$OPTARG" >&2
            exit 2
            ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -ne 1 ]; then
    usage >&2
    exit 2
fi

input=$1
printf 'input=<%s>\n' "$input"
printf 'output=<%s>\n' "$output"
printf 'verbose=%s\n' "$verbose"
~~~

Ví dụ:

~~~sh
sh ./short-options.sh -v -o "results.txt" -- "my file.txt"
~~~

Kết quả:

~~~text
input=<my file.txt>
output=<results.txt>
verbose=yes
~~~

### 8.2. Đọc optstring `:vo:h`

| Phần | Nghĩa |
|---|---|
| `:` ở đầu | Chọn **silent error reporting mode** của POSIX `getopts`, để script tự thông báo lỗi. |
| `v` | Tùy chọn `-v` không cần đối số. |
| `o:` | Tùy chọn `-o` cần một đối số; `getopts` đặt giá trị vào `OPTARG`. |
| `h` | Tùy chọn `-h` không cần đối số. |

Trong silent mode, tùy chọn **không hợp lệ** thường đưa ký hiệu `?` vào biến `option` và ký tự tùy chọn vào `OPTARG`. Khi thiếu đối số của một tùy chọn yêu cầu giá trị, `option` là `:` và `OPTARG` chứa ký tự tùy chọn.

### 8.3. `OPTIND` dùng để loại bỏ phần đã parse

`OPTIND` là chỉ số (bắt đầu từ 1) do `getopts` duy trì. Sau vòng lặp, câu lệnh:

~~~sh
shift "$((OPTIND - 1))"
~~~

loại các đối số đã được `getopts` tiêu thụ khỏi đầu danh sách; phần còn lại là positional argument, bao gồm các giá trị sau `--` nếu có. Lúc này `$1` trong ví dụ được hiểu là `INPUT`.

Nếu parser cần chạy nhiều lần với các danh sách khác nhau trong một phiên, hãy hiểu quy tắc trạng thái `OPTIND` của shell; đặt `OPTIND=1` trước một lượt phân tích mới trong các tình huống POSIX phù hợp. Việc hỗ trợ reset bằng các giá trị khác hoặc dùng `getopts` trong function còn có chi tiết tùy shell.

### 8.4. `getopts` không phải `getopt`

`getopts` là **shell builtin chuẩn POSIX** để đọc các tùy chọn ngắn. `getopt` có thể là tiện ích ngoài với nhiều biến thể triển khai (ví dụ các phiên bản hỗ trợ long options), không có giao diện giống nhau trên mọi hệ thống.

Không dựa vào `getopts` POSIX để hiểu mặc định `--verbose` hay `--output=file`. Nếu CLI cần **long options**, hãy dùng parser `while`/`case` rõ ràng, hoặc thư viện parser phù hợp môi trường và được kiểm tra khả năng tương thích.

### 8.5. Phạm vi chức năng của `getopts`

`getopts` phù hợp cho `-v`, `-o file` và cả một số cách gộp tùy chọn ngắn như `-vofile` theo quy tắc của optstring. Nó không tự xác thực rằng tên file tồn tại, giá trị đầu ra hợp lệ, tên file không làm lộ bí mật, hay CLI đạt yêu cầu nghiệp vụ. Những kiểm tra đó vẫn thuộc về script.

## 9. Chọn parser viết tay hay `getopts`?

| Nhu cầu | `while` + `case` | POSIX `getopts` |
|---|---|---|
| Cờ ngắn `-v`, `-h` | Tự xử lý được. | Có hỗ trợ sẵn. |
| Tùy chọn ngắn nhận giá trị `-o FILE` | Cần kiểm tra `$2` và `shift 2`. | `getopts` đặt giá trị vào `OPTARG`. |
| Nhóm cờ ngắn `-abc` | Phải viết quy tắc riêng nếu muốn hỗ trợ. | Có thể xử lý theo optstring. |
| Tùy chọn dài `--verbose` | Dễ hỗ trợ bằng nhánh `case`. | Không có hỗ trợ long-option portable. |
| Dạng `--mode=value` | Dùng mẫu `--mode=*` và parameter expansion. | Không phải tính năng chuẩn của `getopts` POSIX. |
| Dấu `--` | Cần xử lý `shift; break`. | Được dùng để kết thúc phân tích tùy chọn. |
| Báo lỗi tự chọn | Hoàn toàn do script kiểm soát. | Có silent mode với dấu `:` ở đầu optstring. |
| Khả năng kiểm tra từng bước | Rõ từng `shift` và trường hợp. | Ngắn gọn, nhưng cần hiểu `OPTIND`. |
| Tính portable | Có thể giữ portable với cú pháp POSIX. | Bản thân builtin `getopts` thuộc POSIX. |

**Quy tắc lựa chọn:** CLI nhỏ với long options thường dễ hiểu hơn nếu dùng `while` + `case`. CLI portable chỉ có short options nên cân nhắc `getopts`. Với giao diện CLI lớn, nhiều tùy chọn lồng nhau hoặc subcommands, nên dùng thư viện parser có tài liệu và khả năng kiểm thử thay vì mở rộng parser thủ công vô hạn.

### 9.1. Không lẫn POSIX `getopts` với Bash-only convenience

Bash hỗ trợ một số cú pháp hữu ích như mảng và `[[ ... ]]`, nhưng các ví dụ chính của bài sử dụng `[ ... ]`, `case`, `shift` và `getopts` có thể dùng trong shell tuân POSIX. Nếu script có shebang `#!/bin/sh`, không tự thêm mảng `args=(...)` hoặc toán tử Bash-specific.

Một số môi trường cung cấp **tiện ích ngoài** `getopt` với khả năng xử lý long options, nhưng phiên bản GNU, BSD và các hệ khác có thể khác nhau. Muốn dùng tiện ích đó thì phải kiểm tra chính công cụ và nền tảng, không giả định `getopt` đồng nghĩa với builtin `getopts`.

### 9.2. Quy ước CLI phải nhất quán

Trước khi viết parser, quyết định:

1. Tùy chọn có được đặt sau đối số vị trí không?
2. Cờ có được viết gộp như `-vv` không?
3. Có hỗ trợ `--key=value` không?
4. Nếu một tùy chọn xuất hiện nhiều lần, **lấy giá trị cuối**, cộng dồn hay báo lỗi?
5. `--` có bắt buộc khi tên file bắt đầu bằng `-` không?
6. Tùy chọn nào bắt buộc, giá trị nào được rỗng, loại dữ liệu nào hợp lệ?
7. Lệnh có subcommands như `tool scan` và `tool check` không?

Script ví dụ ở mục 6 chọn cách đơn giản: nhận các cờ trước FILE, không hỗ trợ nhóm `-vv`, cho phép `--mode=VALUE` và lấy giá trị `--mode` cuối cùng nếu lặp. Đây là **hợp đồng của ví dụ**, không phải yêu cầu bắt buộc của mọi CLI.

## 10. Kiểm tra đầu vào sau khi phân tích

Parser thành công về mặt **cú pháp** chưa chứng minh giá trị đã hợp lệ về mặt **nghiệp vụ**.

### 10.1. Kiểm tra có đúng số đối số vị trí

~~~sh
if [ "$#" -ne 1 ]; then
    printf '%s\n' 'ERROR: exactly one input path is required' >&2
    exit 2
fi

input=$1
~~~

Trong ví dụ này, chỉ còn lại một positional argument sau khi xử lý tùy chọn. **Đừng dùng `"$1"` khi chưa biết `$#` có đúng số lượng cần thiết**, nhất là khi script bật kiểm tra biến chưa đặt như `set -u`.

### 10.2. Kiểm tra định dạng của giá trị

Nếu một tùy chọn `--retries` chỉ cho số nguyên không âm, có thể kiểm tra với POSIX shell:

~~~sh
case $retries in
    ''|*[!0-9]*)
        printf '%s\n' 'ERROR: retries must be a non-negative integer' >&2
        exit 2
        ;;
esac
~~~

Mẫu trên kiểm tra **các ký tự số thập phân**, chưa giới hạn giá trị tối đa, tràn số hoặc chính sách retry. Nếu cần chuyển sang phép tính số học, hãy kiểm tra cả phạm vi hợp lệ trước khi dùng; đừng cho rằng chuỗi toàn chữ số có thể dùng an toàn với mọi phép toán nếu quá dài.

### 10.3. Kiểm tra giá trị thuộc tập cho phép

~~~sh
case $mode in
    check|scan|report) ;;
    *)
        printf '%s\n' 'ERROR: unsupported mode' >&2
        exit 2
        ;;
esac
~~~

Với giá trị tự do từ người dùng, không nên in nguyên dữ liệu không đáng tin vào log công khai: nó có thể chứa newline, ký tự điều khiển hoặc thông tin nhạy cảm. Chỉ in thông báo đã được chuẩn hóa hoặc dữ liệu đã được kiểm soát.

### 10.4. Tên file bắt đầu bằng dấu trừ cần thêm một tầng bảo vệ

Parser có thể đã nhận chính xác tên `-report.txt` sau dấu `--`, nhưng khi script gọi chương trình khác, **chương trình con** vẫn có thể hiểu `-report.txt` là tùy chọn của nó.

Nếu công cụ đích hỗ trợ:

~~~sh
grep -F -- "$pattern" "$file"
~~~

`--` tại đây thuộc giao diện của **grep**, không tự kế thừa dấu `--` mà parser của script đã tiêu thụ. Với công cụ không hỗ trợ `--`, có thể cần chuẩn hóa thành đường dẫn an toàn phù hợp, chẳng hạn tiền tố `./` cho tên tương đối bắt đầu bằng dấu trừ, hoặc dùng một API thao tác file thay vì CLI.

### 10.5. Dữ liệu cấu hình nhạy cảm không nên ở argv

Nếu cần truyền token/mật khẩu, đưa giá trị thẳng vào `--password SECRET` có thể làm lộ nó qua lịch sử shell, danh sách đối số tiến trình hoặc log của launcher. Quoting đúng chỉ giữ ranh giới đối số, **không làm đối số trở thành kênh bí mật**. Ưu tiên cơ chế secret manager, credential store, stdin hoặc phương thức do công cụ hỗ trợ sau khi đánh giá quyền và giới hạn bảo mật.

## 11. PowerShell: dùng `param` và parameter binding thay vì `shift`

PowerShell không có cùng mô hình parser `shift` kiểu POSIX sh. Với script/function PowerShell, thông thường nên **khai báo tham số** và để PowerShell binder gắn giá trị, chuyển kiểu, xác thực và báo lỗi.

### 11.1. Script PowerShell có tham số có tên và vị trí

~~~powershell
# Inspect.ps1
param(
    [switch]$Help,
    [switch]$VerboseMode,

    [ValidateSet('check', 'scan')]
    [string]$Mode = 'check',

    [Parameter(Position = 0)]
    [string]$FilePath
)

if ($Help) {
    Write-Output 'Usage: ./Inspect.ps1 [-VerboseMode] [-Mode check|scan] -FilePath PATH'
    exit 0
}

if ([string]::IsNullOrWhiteSpace($FilePath)) {
    [Console]::Error.WriteLine('ERROR: FilePath is required')
    exit 2
}

Write-Output "mode=$Mode"
Write-Output "verbose=$([bool]$VerboseMode)"
Write-Output "file=<$FilePath>"
exit 0
~~~

Ví dụ lời gọi:

~~~powershell
& './Inspect.ps1' -VerboseMode -Mode scan -FilePath 'my report.txt'
& './Inspect.ps1' -Mode check 'my report.txt'
& './Inspect.ps1' -Help
~~~

Kết quả của lần gọi đầu:

~~~text
mode=scan
verbose=True
file=<my report.txt>
~~~

**Giải thích:**

- `[switch]$VerboseMode` là kiểu cờ Boolean, thông thường không cần thêm giá trị sau tên cờ.
- `[string]$Mode` là tham số chuỗi có mặc định `check`; `[ValidateSet(...)]` yêu cầu giá trị thuộc tập cho phép.
- `$FilePath` có thể được truyền bằng tên tham số hoặc vị trí `0`.
- `$Help` là tham số do script **tự khai báo**, không mặc định giống mọi lệnh PowerShell.

Khác ví dụ POSIX: PowerShell binder có thể từ chối tham số không tồn tại hoặc `Mode` ngoài `ValidateSet` **trước khi thân script chạy**, vì vậy mã lỗi/định dạng thông báo binding có thể khác nhánh `exit 2` do bạn tự viết.

### 11.2. `$args` không phải `"$@"` hoặc `$#`

Trong PowerShell, `$args` là biến tự động thường chứa các đối số **chưa được bind** trong ngữ cảnh cho phép. Nó không tương đương trực tiếp với danh sách tham số vị trí của POSIX sh. Nếu dùng `param`, các tham số được khai báo đã được binder xử lý và không nên cố phân tích lại toàn bộ đầu vào bằng cách tưởng `$args` chứa nguyên lời gọi.

Để biết tham số nào được caller cung cấp tường minh, PowerShell có `$PSBoundParameters` trong ngữ cảnh phù hợp. Đừng in nguyên bảng tham số khi có giá trị nhạy cảm.

### 11.3. Splatting giúp giữ cấu trúc tham số

~~~powershell
$options = @{
    Mode = 'scan'
    VerboseMode = $true
    FilePath = 'my report.txt'
}

& './Inspect.ps1' @options
~~~

`Splatting` bằng hashtable cung cấp **cặp tham số–giá trị** rõ ràng; không cần nối một chuỗi như `"-Mode scan -FilePath 'my report.txt'"` rồi dùng `Invoke-Expression`. Hashtable và cú pháp `@options` là của PowerShell, không phải POSIX sh.

### 11.4. Đối số native trong PowerShell là câu chuyện riêng

Khi PowerShell gọi chương trình ngoài:

~~~powershell
$argv = @('--mode', 'scan', '--', 'my report.txt')
& './tool.exe' @argv
~~~

Đây là **ví dụ cú pháp**, chỉ chạy nếu `./tool.exe` thật sự tồn tại và phù hợp nền tảng. PowerShell chuyển các giá trị sang giao diện đối số native theo phiên bản/nền tảng; PowerShell 7.3+ có cải tiến đáng kể so với một số phiên bản cũ về giữ dấu nháy và đối số rỗng. Không giả định cú pháp `--` hoặc `--%` có cùng ý nghĩa ở mọi cmdlet, script và chương trình native. Để kiểm tra, phải biết chính lệnh đích nhận gì.

### 11.5. Không trộn cơ chế của hai shell

| Nhiệm vụ | POSIX sh/Bash | PowerShell |
|---|---|---|
| Đếm tham số vị trí | `$#`. | Khai báo `param`; nếu cần, kiểm tra `$args.Count` trong ngữ cảnh phù hợp. |
| Lấy đối số đầu | `"$1"`. | Tham số có tên hoặc vị trí theo binder. |
| Bỏ đầu danh sách | `shift` hoặc `shift n`. | Thường không cần; binder cung cấp giá trị đúng tham số. |
| Phân tích cờ ngắn | `getopts` hoặc `case`. | `[switch]` và named parameters. |
| Kiểm tra tập giá trị | `case` hoặc logic kiểm tra. | `[ValidateSet(...)]` hoặc validation. |
| Tham số có dấu cách | `"$value"`, `"$@"`. | Chuỗi/array và splatting, chú ý gọi native. |
| In hướng dẫn | Hàm `usage` do script định nghĩa. | Có thể dùng comment-based help hoặc tham số `-Help` tự thiết kế. |
| Báo lỗi | stdout/stderr và exit status. | Error stream, exceptions và exit codes khi chạy script/process. |

## 12. Các lỗi phổ biến của parser và cách nhận biết

### 12.1. Quên `shift` trong một nhánh

~~~sh
# Ví dụ sai: vòng lặp không tiến về phía trước.
while [ "$#" -gt 0 ]; do
    case $1 in
        -v) verbose=yes ;;
    esac
done
~~~

Nếu `$1` là `-v`, vòng có thể chạy mãi. Mỗi nhánh xử lý cờ cần `shift`, `break` hoặc thoát, và phải có nhánh bắt lỗi khi nhận đầu vào khác dự kiến.

### 12.2. Dịch hai tham số khi chỉ còn một

~~~sh
# Không an toàn khi chưa kiểm tra số đối số:
# mode=$2
# shift 2
~~~

Hãy kiểm tra `[ "$#" -ge 2 ]` trước khi đọc `$2` như giá trị bắt buộc. Nếu giá trị rỗng không hợp lệ, kiểm tra thêm `[ -n "$2" ]` sau khi biết tham số tồn tại.

### 12.3. Quên `--` khi filename bắt đầu bằng dấu trừ

~~~sh
sh ./inspect.sh -- "-draft.txt"
~~~

Trong parser đã định nghĩa, cách này bảo đảm tên file không bị coi là tùy chọn không biết đến. Một đường dẫn kiểu `./-draft.txt` cũng có thể giúp diễn đạt tường minh ở các CLI phù hợp.

### 12.4. Dùng `$*` hoặc `$@` không quote khi chuyển tiếp

~~~sh
# Cách thường đúng để chuyển tiếp mỗi tham số vị trí:
some_command "$@"
~~~

Nếu thay bằng `some_command $*` hoặc `some_command $@`, shell có thể tách chuỗi có khoảng trắng thành nhiều đối số và mở rộng wildcard ngoài ý muốn. `"$*"` lại thường ghép thành **một** đối số, cũng không thay thế `"$@"`.

### 12.5. Nhầm `--mode=scan` với hai đối số

`--mode scan` gồm **hai** đối số. `--mode=scan` chỉ là **một** đối số, nên không thể gọi `shift 2` cho dạng gộp. Parser cần hai nhánh và lượng dịch tương ứng, như ví dụ mục 6.

### 12.6. Dùng `getopts` để parse long options

POSIX `getopts` xử lý tùy chọn ngắn theo optstring. Nếu CLI chấp nhận `--output`, `--verbose` hay `--mode=scan`, cần tự viết parser, dùng thư viện hoặc kiểm tra tiện ích khác phù hợp. Không giả định `getopt` của mọi nền tảng tương đương.

### 12.7. Không đặt lại `OPTIND` khi parse lần nữa

`OPTIND` là trạng thái của builtin `getopts`. Nếu thực hiện thêm lượt phân tích trong cùng shell mà không xét/reset trạng thái, parser có thể bắt đầu sai vị trí. Đặt `OPTIND=1` trước lượt mới theo quy tắc POSIX và cẩn trọng khi chuyển logic vào function.

### 12.8. Không phân biệt option-value và positional

`--mode scan` nghĩa là `scan` là **giá trị của option**; sau khi `shift 2`, parser mới tiếp tục xem các tham số còn lại. Nếu dùng `shift` chỉ một lần, `scan` có thể bị hiểu thành positional FILE.

### 12.9. Sử dụng `eval` để khôi phục đối số

~~~sh
# Không an toàn với dữ liệu không tin cậy:
# eval "set -- $raw_arguments"
~~~

Dấu nháy nằm trong chuỗi dữ liệu không tự bảo vệ ranh giới khi mở rộng thông thường. `eval` phân tích lại chuỗi như code và có nguy cơ thực thi cú pháp không mong đợi. Thay bằng danh sách tham số vị trí được truyền tường minh, Bash array hoặc API parser.

### 12.10. Tùy chọn bị lặp mà script im lặng chọn một giá trị

Ví dụ `--mode check --mode scan`. Parser hiện tại lấy giá trị cuối, nhưng một ứng dụng khác có thể cần **báo lỗi** khi tham số xuất hiện nhiều lần. Hãy ghi rõ chính sách này trong usage hoặc hợp đồng CLI; đừng để nó tình cờ phụ thuộc thứ tự lệnh.

## 13. Lab 1: quan sát `shift` không cần tạo file

**Mục tiêu:** tự nhìn thấy danh sách tham số ngắn đi mà vẫn giữ khoảng trắng và chuỗi rỗng. Lab chạy trong subshell, không đổi đối số vị trí của terminal.

~~~sh
(
    set -- alpha "two words" "" gamma
    printf 'begin count=%s\n' "$#"

    while [ "$#" -gt 0 ]; do
        printf 'take=<%s>; remaining-before=%s\n' "$1" "$#"
        shift
    done

    printf 'end count=%s\n' "$#"
)
~~~

Kết quả:

~~~text
begin count=4
take=<alpha>; remaining-before=4
take=<two words>; remaining-before=3
take=<>; remaining-before=2
take=<gamma>; remaining-before=1
end count=0
~~~

**Tự giải thích:** `shift` không cần xem nội dung của tham số, kể cả khi nó rỗng hoặc có khoảng trắng. Nó chỉ bỏ một phần tử đầu danh sách. Số lần lặp bằng số tham số ban đầu.

### 13.1. Thử nghiệm `shift 2`

~~~sh
(
    set -- --mode scan "my file.txt"
    printf 'option=%s value=%s\n' "$1" "$2"
    [ "$#" -ge 2 ] || exit 2
    shift 2
    printf 'remaining=%s FILE=<%s>\n' "$#" "$1"
)
~~~

Kết quả:

~~~text
option=--mode value=scan
remaining=1 FILE=<my file.txt>
~~~

## 14. Lab 2: tạo script POSIX `getopts` trong thư mục riêng

**Mục tiêu:** xử lý cờ ngắn `-v`, tùy chọn `-n NUMBER` và tên file bắt đầu bằng dấu trừ. **Chuẩn bị:** chọn workspace có quyền ghi, xác nhận chưa có thư mục con `argument-lab`. Chạy toàn khối trong POSIX shell/Bash; subshell bảo vệ CWD và biến của terminal cha.

~~~sh
(
    mkdir './argument-lab' || exit 1
    cd './argument-lab' || exit 1

    cat > './parse-lab.sh' <<'SH'
#!/bin/sh
verbose=no
limit=1
OPTIND=1

while getopts ':vn:' opt; do
    case $opt in
        v) verbose=yes ;;
        n) limit=$OPTARG ;;
        :) printf 'ERROR: missing argument for -%s\n' "$OPTARG" >&2; exit 2 ;;
        \?) printf 'ERROR: unknown option -%s\n' "$OPTARG" >&2; exit 2 ;;
    esac
done

shift "$((OPTIND - 1))"

case $limit in
    ''|*[!0-9]*) printf '%s\n' 'ERROR: limit must be digits' >&2; exit 2 ;;
esac

[ "$#" -eq 1 ] || {
    printf '%s\n' 'ERROR: exactly one FILE is required' >&2
    exit 2
}

printf 'verbose=%s\n' "$verbose"
printf 'limit=%s\n' "$limit"
printf 'file=<%s>\n' "$1"
SH

    printf '%s\n' '--- valid invocation ---'
    sh ./parse-lab.sh -v -n 3 -- "-report.txt"

    printf '%s\n' '--- missing FILE ---'
    sh ./parse-lab.sh -n 3
    code=$?
    printf 'exit=%s\n' "$code"

    printf '%s\n' '--- unknown option ---'
    sh ./parse-lab.sh -z -- sample.txt
    code=$?
    printf 'exit=%s\n' "$code"
)
~~~

### 14.1. Kết quả dự kiến

~~~text
--- valid invocation ---
verbose=yes
limit=3
file=<-report.txt>
--- missing FILE ---
ERROR: exactly one FILE is required
exit=2
--- unknown option ---
ERROR: unknown option -z
exit=2
~~~

Hai thông báo lỗi được ghi qua stderr; khi redirect hai luồng vào các nơi khác, thứ tự hiển thị có thể thay đổi. Lab không đọc/xóa các tên file được nêu; `FILE` chỉ là dữ liệu để kiểm tra parser. Thư mục `argument-lab` được để lại để bạn xem file script.

### 14.2. Bài tự đổi

1. Sửa câu lệnh hợp lệ thành `-n 0`. Parser hiện tại có chấp nhận không? Có, vì chỉ kiểm tra chữ số, không yêu cầu lớn hơn 0.
2. Dùng `-n abc`. Parser có báo lỗi không? Có, nhờ mẫu `*[!0-9]*`.
3. Dùng `-n 3 -v -- "file with spaces.txt"`. `$1` cuối cùng có giữ một tên file không? Có, vì caller đã quote đúng và parser không tách lại.
4. Dùng `-n` mà không kèm số. `getopts` trong silent mode trả nhánh lỗi thiếu argument với tên tùy chọn trong `OPTARG`.
5. Dùng `-v -v`. Parser hiện tại chỉ đặt `verbose=yes` hai lần; nếu cần đếm số lần `-v`, phải thay trạng thái Boolean bằng biến đếm và xác thực theo mục đích.

## 15. Lab 3: PowerShell binder so với parser thủ công

**Mục tiêu:** phân biệt một switch, một tham số có giá trị, một positional argument và cách PowerShell báo lỗi binding. **Chuẩn bị:** mở PowerShell tại workspace có quyền ghi, chắc chắn chưa có thư mục con `parameter-lab`; không đổi execution policy để chạy bài. Nếu policy không cho chạy file `.ps1`, có thể đọc code và dự đoán kết quả thay vì bỏ qua kiểm soát hệ thống.

~~~powershell
& {
    if (Test-Path -LiteralPath './parameter-lab') {
        throw 'parameter-lab already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path './parameter-lab' -ErrorAction Stop | Out-Null
    $scriptFile = Join-Path -Path (Resolve-Path -LiteralPath './parameter-lab').Path -ChildPath 'Inspect.ps1'

    $scriptBody = @'
param(
    [switch]$VerboseMode,
    [ValidateSet('check', 'scan')]
    [string]$Mode = 'check',
    [Parameter(Position = 0)]
    [string]$FilePath
)

if ([string]::IsNullOrWhiteSpace($FilePath)) {
    [Console]::Error.WriteLine('ERROR: FilePath is required')
    exit 2
}

Write-Output "mode=$Mode"
Write-Output "verbose=$([bool]$VerboseMode)"
Write-Output "file=<$FilePath>"
'@

    Set-Content -LiteralPath $scriptFile -Value $scriptBody -ErrorAction Stop
    & $scriptFile -VerboseMode -Mode scan -FilePath 'my report.txt'
}
~~~

Kết quả dự kiến:

~~~text
mode=scan
verbose=True
file=<my report.txt>
~~~

Trong lab này `FilePath` chứa dấu cách nhưng vẫn là **một giá trị**. PowerShell binder tự gắn giá trị theo tên tham số, không cần `shift`. Để thử nhánh binding error, gọi file đã tạo với `-Mode unexpected`; PowerShell báo giá trị ngoài `ValidateSet` trước khi script in kết quả.

**Giới hạn:** `exit` trong một script PowerShell có thể ảnh hưởng phiên/tiến trình tùy cơ chế gọi; ví dụ lab chỉ dùng nhánh hợp lệ. Khi thử lỗi, tránh cố ép script chạy bằng cách tắt policy. Nếu cần quản lý mã thoát, chạy script trong một tiến trình PowerShell riêng và theo dõi `$LASTEXITCODE` khi phù hợp.

## 16. Bảng ghi nhớ cho script và CI

| Câu hỏi | Cách làm thực tế |
|---|---|
| Script nhận bao nhiêu đối số? | POSIX sh/Bash: kiểm tra `$#`. |
| Muốn giữ nguyên danh sách đối số? | Dùng `"$@"`; không chuyển sang chuỗi rồi tách lại. |
| Muốn bỏ đối số đầu? | Dùng `shift` sau khi biết `$# > 0`. |
| Tùy chọn lấy giá trị kế tiếp? | Kiểm tra ít nhất hai tham số, lấy `"$2"`, rồi `shift 2`. |
| Tùy chọn dạng `--key=value`? | Dùng mẫu `case` và parameter expansion, rồi `shift` một lần. |
| Gặp `--`? | `shift` rồi `break` khỏi vòng đọc option. |
| CLI có short options chuẩn? | Cân nhắc POSIX `getopts`, kiểm tra `OPTARG` và `OPTIND`. |
| CLI có long options? | Dùng parser `while` + `case` hoặc thư viện tương thích; không coi `getopts` POSIX là parser long options. |
| Đối số rỗng hoặc có dấu cách? | Quote từ caller; truyền qua `"$@"`, không dùng `$*` trần. |
| Tên file bắt đầu bằng `-`? | Chấp nhận sau `--` hoặc đường dẫn rõ ràng; kiểm tra tiếp quy tắc của chương trình con. |
| PowerShell script? | Dùng `param`, `[switch]`, kiểu dữ liệu, `[ValidateSet]` và parameter binder. |
| Dữ liệu nhạy cảm? | Không đưa secret vào argv/log nếu có phương thức an toàn được hỗ trợ; không dùng `eval` hoặc `Invoke-Expression`. |
| Chạy trong CI? | Kiểm tra thiếu/không hợp lệ trước bước ghi file hoặc triển khai; thông báo lỗi rõ và exit nonzero. |

## 17. Câu hỏi tự kiểm tra

1. Với lời gọi `sh script.sh alpha "two words" ""`, `$#` bằng bao nhiêu và `$2` chứa gì?
2. `shift` làm gì với `$1`, `$2`, `$#` và `$0`?
3. Khi nào gọi `shift 2` là phù hợp?
4. Vì sao `while [ "$#" -gt 0 ]` thường được kết hợp với `shift` hoặc `break`?
5. `"$@"` và `"$*"` khác nhau ở đâu?
6. `--mode scan` là mấy đối số? `--mode=scan` là mấy đối số?
7. Dấu `--` trong parser viết tay dùng để làm gì?
8. Vì sao `-report.txt` có thể cần đứng sau `--`?
9. Nếu `--mode` là tham số cuối cùng, parser nên làm gì thay vì đọc ngay `$2`?
10. Với `getopts ':vo:h'`, tùy chọn nào cần giá trị và biến nào giữ giá trị đó?
11. `OPTIND` dùng để tính toán thao tác gì sau vòng `getopts`?
12. POSIX `getopts` có tự hiểu `--verbose` không?
13. Vì sao không nên coi `getopt` là `getopts`?
14. Trong PowerShell, `[switch]$VerboseMode` khác `[string]$Mode` thế nào?
15. Vì sao `$args` không tương đương trực tiếp với tham số vị trí của POSIX sh?
16. Tại sao `eval "set -- $raw_arguments"` là một giải pháp kém an toàn?
17. Có nên đưa mật khẩu vào `--password actual-secret` để tiện parse không? Vì sao?

### 17.1. Đáp án ngắn

1. `$#=3`; `$2` là chuỗi `two words`, còn đối số thứ ba là chuỗi rỗng.
2. Dịch danh sách tham số vị trí sang trái một phần tử; `$2` cũ thành `$1` mới, `$#` giảm một, `$0` không đổi.
3. Khi đã xác minh còn ít nhất hai tham số, ví dụ option và value.
4. Nếu không tiêu thụ/thoát, vòng có thể chạy vô hạn trên cùng `$1`.
5. `"$@"` giữ từng tham số thành một đối số; `"$*"` ghép chúng thành một chuỗi theo `IFS`.
6. Dạng có dấu cách là hai; dạng có dấu bằng là một đối số.
7. Dừng đọc option và coi phần còn lại là positional arguments.
8. Vì dấu `-` đầu tên file có thể bị parser nhầm thành tùy chọn.
9. Kiểm tra `$# >= 2`, nếu không có thì báo lỗi thiếu giá trị và dừng.
10. `-o` cần một giá trị, được đặt trong `OPTARG`.
11. Dịch số tham số đã được đọc bằng `shift "$((OPTIND - 1))"`.
12. Không; hỗ trợ long options không nằm trong `getopts` POSIX.
13. `getopts` là builtin POSIX; `getopt` có thể là tiện ích ngoài với biến thể giao diện tùy hệ.
14. `[switch]` biểu diễn cờ Boolean; `[string]` nhận một giá trị chuỗi và có thể xác thực theo `ValidateSet`.
15. `$args` thường chỉ chứa các đối số chưa bind trong ngữ cảnh PowerShell, còn tham số đã khai báo được binder gắn vào biến riêng.
16. Vì `eval` parse lại văn bản như mã shell, có thể biến dữ liệu thành cú pháp thực thi ngoài ý định và làm mất ranh giới đối số.
17. Không nên; đối số lệnh có thể bị ghi vào history, danh sách process và log. Dùng phương thức cấp secret phù hợp.

**Tiêu chí đạt:** người học giải thích đúng sự thay đổi của `$#` và `$1` qua từng `shift`; phân tích được cách parser tiêu thụ một hoặc hai đối số; xử lý được `--`, chuỗi rỗng, khoảng trắng và lỗi thiếu giá trị; viết được ví dụ POSIX `getopts`; và đối chiếu được với PowerShell parameter binding. Khi đó, bạn đã có nền tảng để viết CLI Bash/PowerShell rõ ràng, kiểm tra được đầu vào và an toàn hơn khi tự động hóa.
